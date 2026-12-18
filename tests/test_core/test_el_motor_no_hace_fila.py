"""El motor no hace fila detrás de unas pocas consultas lentas (18-12-2026).

Yesid, 18-12-2026: «tengo muy lento el motor y ese es uno de los problemas más grandes a
la fecha». El registro del PC de ese día dijo qué pasó a las 9:22 y a las 10:38: la
campanita de notificaciones y Pre-auditoría se quedaron con las 15 conexiones a la base,
los 40 hilos del motor hicieron fila detrás y hasta la página («GET /», 63 s) y la versión
(70 s) esperaron. Estas pruebas fijan lo que se cambió:

- 40 conexiones a la base y 100 puestos para atender (no 15 y 40);
- la página y la versión se contestan sin hilo y sin base;
- lo que se pregunta solo y seguido (la campanita, Pre-auditoría) se cuenta una vez y se
  guarda un rato, y si varios lo piden a la vez, se cuenta una sola vez;
- lo guardado se borra al confirmarse un cambio en las tablas que vigila;
- las rutas pesadas corren en hilos, no en el bucle;
- el vigía anota toda trabada de 5 s o más, con el renglón donde se quedó.
"""

from __future__ import annotations

import ast
import asyncio
import inspect
import logging
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

RAIZ = Path(__file__).resolve().parents[2]


# ── La memoria corta ─────────────────────────────────────────────────────────────
def _guardado(segundos=60.0, **kw):
    from app.core.memoria_corta import Guardado

    return Guardado("prueba", segundos, **kw)


def test_guarda_el_resultado_y_entrega_una_copia():
    g = _guardado()
    veces = []

    def contar():
        veces.append(1)
        return {"total": 3, "lista": [1, 2]}

    a = g.obtener("x", contar)
    a["lista"].append(99)  # quien recibe puede cambiar su copia
    b = g.obtener("x", contar)
    assert len(veces) == 1
    assert b == {"total": 3, "lista": [1, 2]}


def test_lo_guardado_vence():
    g = _guardado(segundos=0.05)
    veces = []
    g.obtener("x", lambda: veces.append(1) or len(veces))
    time.sleep(0.08)
    assert g.obtener("x", lambda: veces.append(1) or len(veces)) == 2


def test_diez_preguntas_iguales_a_la_vez_se_cuentan_una_sola_vez():
    g = _guardado()
    veces = []
    soltadas = []

    def contar():
        veces.append(1)
        time.sleep(0.3)
        return {"total": 7}

    resultados = []

    def preguntar():
        resultados.append(g.obtener("misma", contar, soltar=lambda: soltadas.append(1)))

    hilos = [threading.Thread(target=preguntar) for _ in range(10)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join(5)
    assert len(veces) == 1
    assert resultados == [{"total": 7}] * 10
    # Las nueve que esperaron soltaron su conexión mientras tanto.
    assert len(soltadas) == 9


def test_con_servir_viejo_no_espera_al_que_esta_contando():
    g = _guardado(segundos=0.05)
    g.obtener("x", lambda: {"total": 1})
    time.sleep(0.08)  # venció
    empezo = threading.Event()

    def contar_lento():
        empezo.set()
        time.sleep(0.5)
        return {"total": 2}

    h = threading.Thread(target=lambda: g.obtener("x", contar_lento))
    h.start()
    empezo.wait(2)
    t0 = time.monotonic()
    viejo = g.obtener("x", lambda: {"total": 99}, servir_viejo=True)
    assert viejo == {"total": 1}
    assert time.monotonic() - t0 < 0.3
    h.join(5)
    assert g.obtener("x", lambda: {"total": 99}) == {"total": 2}


def test_si_el_calculo_falla_el_siguiente_vuelve_a_contar():
    g = _guardado()

    def falla():
        raise RuntimeError("se cayó")

    with pytest.raises(RuntimeError):
        g.obtener("x", falla)
    assert g.obtener("x", lambda: {"ok": True}) == {"ok": True}


def test_un_cambio_confirmado_en_la_tabla_vigilada_borra_lo_guardado():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from app.database import Base
    from app.models.db import DgReportRecord

    motor = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(motor, tables=[DgReportRecord.__table__])
    db = sessionmaker(bind=motor)()
    fuentes = _guardado(tablas=("preaud_fuente_dgreport",))
    otra = _guardado(tablas=("glosas",))
    prefijo = _guardado(prefijos=("preaud_",))
    for g in (fuentes, otra, prefijo):
        g.obtener("x", lambda: {"v": 1})
    db.add(DgReportRecord(factura="HUS0000000001"))
    db.commit()
    assert fuentes.obtener("x", lambda: {"v": 2}) == {"v": 2}
    assert prefijo.obtener("x", lambda: {"v": 2}) == {"v": 2}
    assert otra.obtener("x", lambda: {"v": 2}) == {"v": 1}  # no vigila esa tabla
    # Lo que se deshace no borra nada.
    db.add(DgReportRecord(factura="HUS0000000002"))
    db.flush()
    db.rollback()
    assert fuentes.obtener("x", lambda: {"v": 3}) == {"v": 2}
    db.close()


# ── Conexiones y puestos ─────────────────────────────────────────────────────────
def test_cuarenta_conexiones_a_la_base_y_se_pueden_cambiar(monkeypatch):
    from app.database import conexiones_para_sqlite

    monkeypatch.delenv("MOTOR_CONEXIONES_BD", raising=False)
    c = conexiones_para_sqlite()
    assert c["pool_size"] + c["max_overflow"] == 40
    monkeypatch.setenv("MOTOR_CONEXIONES_BD", "60")
    c = conexiones_para_sqlite()
    assert c["pool_size"] + c["max_overflow"] == 60


def test_la_base_en_archivo_arranca_con_las_cuarenta(tmp_path):
    from sqlalchemy import create_engine

    from app.database import conexiones_para_sqlite

    motor = create_engine(f"sqlite:///{tmp_path / 'x.db'}", **conexiones_para_sqlite())
    assert motor.pool.size() + motor.pool._max_overflow == 40


def test_cien_puestos_para_atender_y_nunca_menos(monkeypatch):
    import anyio.to_thread

    from app.core.puestos import abrir_puestos

    monkeypatch.delenv("MOTOR_PUESTOS", raising=False)

    async def principal():
        limitador = anyio.to_thread.current_default_thread_limiter()
        limitador.total_tokens = 40
        assert abrir_puestos() == 100
        limitador.total_tokens = 150  # si ya había más, no se bajan
        assert abrir_puestos() == 150

    asyncio.run(principal())


def test_el_arranque_abre_los_puestos_antes_de_todo():
    texto = (RAIZ / "app/arranque/ciclo.py").read_text(encoding="utf-8")
    cuerpo = texto.split("async def lifespan(app: FastAPI):", 1)[1]
    assert cuerpo.index("abrir_puestos()") < cuerpo.index("_arranque_la_base_y_los_primeros_campos")


# ── La página y la versión, sin hilo ─────────────────────────────────────────────
@pytest.mark.parametrize(
    "nombre", ["root", "pagina_nueva", "pagina_de_siempre", "preauditoria_page"]
)
def test_las_paginas_se_contestan_sin_hilo(nombre):
    from app.api.routers import pwa

    assert inspect.iscoroutinefunction(getattr(pwa, nombre))


def test_la_pagina_se_arma_una_vez_y_sale_de_memoria(monkeypatch):
    from app.core import estaticos

    estaticos._paginas.clear()
    armadas = []
    original = estaticos.con_huellas
    monkeypatch.setattr(estaticos, "con_huellas", lambda h: armadas.append(1) or original(h))
    a = estaticos.html_en_memoria("static/v2.html")
    b = estaticos.html_en_memoria("static/v2.html")
    assert a == b and "?v=" in a
    assert len(armadas) == 1
    respuesta = asyncio.run(__import__("app.api.routers.pwa", fromlist=["root"]).root())
    assert respuesta.status_code == 200 and b"?v=" in respuesta.body


def test_la_version_se_contesta_sin_hilo_y_se_lee_cada_30_s(monkeypatch):
    from app.api.routers import sistema

    assert inspect.iscoroutinefunction(sistema.version_del_motor)
    leidas = []
    original = sistema.info_version
    monkeypatch.setattr(sistema, "info_version", lambda: leidas.append(1) or original())
    a = asyncio.run(sistema.version_del_motor())
    b = asyncio.run(sistema.version_del_motor())
    assert len(leidas) == 1
    assert a["commit"] == b["commit"] and "proceso_lleva_segundos" in b


# ── La campanita ─────────────────────────────────────────────────────────────────
class _BaseFalsa:
    def __init__(self):
        self.soltadas = 0

    def get_bind(self):
        return "base-de-prueba"

    def rollback(self):
        self.soltadas += 1


def test_la_campanita_cuenta_una_vez_por_persona_y_minuto(monkeypatch):
    from app.api.routers import notificaciones

    contadas = []

    def falsa(db, usuario):
        contadas.append(usuario.id)
        return {"total": 4, "generado_en": "ahora"}

    monkeypatch.setattr(notificaciones, "notificaciones_de", falsa)
    db = _BaseFalsa()
    ana = SimpleNamespace(id=1, email="ana@x", rol="AUDITOR")
    luis = SimpleNamespace(id=2, email="luis@x", rol="AUDITOR")
    for _ in range(3):
        assert notificaciones.badge(db=db, current_user=ana)["total"] == 4
    notificaciones.badge(db=db, current_user=luis)
    assert contadas == [1, 2]
    assert notificaciones.CAMPANITA_SEGUNDOS == 60.0


def test_la_pagina_de_siempre_no_amontona_la_campanita():
    html = (RAIZ / "static/index.html").read_text(encoding="utf-8")
    funcion = html.split("async function refrescarBadgeNotif(){", 1)[1].split("\n}\n", 1)[0]
    assert "if(_badgeNotifEnCurso || !_paginaALaVista()) return;" in funcion
    assert "finally{ _badgeNotifEnCurso = false; }" in funcion
    vista = html.split("function _paginaALaVista(){", 1)[1].split("\n}\n", 1)[0]
    assert "document.hidden" in vista and "frameElement" in vista


# ── Pre-auditoría ────────────────────────────────────────────────────────────────
def test_preauditoria_cuenta_una_vez_y_vuelve_a_contar_tras_un_cargue(monkeypatch):
    from app.api.routers import preauditoria
    from app.core.memoria_corta import olvidar_por_tablas

    contadas = []
    monkeypatch.setattr(
        preauditoria,
        "_resumen_fuentes_sin_guardar",
        lambda db, ve_aviso: contadas.append(ve_aviso) or {"radicacion_facturas": len(contadas)},
    )
    monkeypatch.setattr(preauditoria, "_es_admin_o_coordinador", lambda u: True)
    db = _BaseFalsa()
    yo = SimpleNamespace(id=1, email="y@x", rol="ADMIN")
    a = preauditoria.resumen_fuentes(db=db, current_user=yo)
    b = preauditoria.resumen_fuentes(db=db, current_user=yo)
    assert a == b and len(contadas) == 1
    # Un cargue nuevo de una fuente (commit en su tabla) la vuelve a contar.
    assert "pre-auditoría: resumen de fuentes" in olvidar_por_tablas(["preaud_fuente_radicacion"])
    preauditoria.resumen_fuentes(db=db, current_user=yo)
    assert len(contadas) == 2


def test_el_consolidado_se_guarda_por_filtros(monkeypatch):
    from app.api.routers import preauditoria

    pedidos = []
    monkeypatch.setattr(
        preauditoria,
        "_consolidado_sin_guardar",
        lambda db, **f: pedidos.append(f) or {"items": [], "total": 0, "page": f["page"]},
    )
    db = _BaseFalsa()
    yo = SimpleNamespace(id=1, email="y@x", rol="ADMIN")
    filtros = dict(
        q=None,
        oficio_id=None,
        envio=None,
        auditor=None,
        resultado=None,
        estado=None,
        solo_reincidentes=False,
        per_page=50,
    )
    preauditoria.consolidado(page=1, db=db, current_user=yo, **filtros)
    preauditoria.consolidado(page=1, db=db, current_user=yo, **filtros)
    preauditoria.consolidado(page=2, db=db, current_user=yo, **filtros)
    assert [p["page"] for p in pedidos] == [1, 2]


# ── Las rutas pesadas, en hilos ──────────────────────────────────────────────────
#: Las únicas rutas `async` sin `await`, con su porqué. Una ruta así corre en el bucle
#: que atiende a todos: solo se permite si es liviana o si necesita el bucle.
LIVIANAS_O_DEL_BUCLE = {
    ("app/api/routers/analizar.py", "masivo_estado"): "lee un estado en memoria",
    ("app/api/routers/analizar.py", "masivo_resultado"): "entrega un archivo ya hecho",
    ("app/api/routers/glosas.py", "rehacer_ia_recepcion"): "lanza su trabajo en el bucle",
    ("app/api/routers/glosas.py", "retomar_ia_recepcion"): "lanza su trabajo en el bucle",
    ("app/api/routers/pwa.py", "root"): "la página, de memoria",
    ("app/api/routers/pwa.py", "importar_recepcion_page"): "la página, de memoria",
    ("app/api/routers/pwa.py", "pagina_nueva"): "la página, de memoria",
    ("app/api/routers/pwa.py", "pagina_de_siempre"): "la página, de memoria",
    ("app/api/routers/pwa.py", "preauditoria_page"): "la página, de memoria",
    ("app/api/routers/sistema.py", "version_del_motor"): "la versión, de memoria",
}


def _rutas_async_sin_await() -> set[tuple[str, str]]:
    halladas = set()
    for archivo in sorted((RAIZ / "app").rglob("*.py")):
        arbol = ast.parse(archivo.read_text(encoding="utf-8"))
        for nodo in ast.walk(arbol):
            if not isinstance(nodo, ast.AsyncFunctionDef):
                continue
            es_ruta = any(
                isinstance(d, ast.Call)
                and isinstance(d.func, ast.Attribute)
                and d.func.attr in ("get", "post", "put", "patch", "delete", "api_route")
                for d in nodo.decorator_list
            )
            espera = any(
                isinstance(n, (ast.Await, ast.AsyncFor, ast.AsyncWith)) for n in ast.walk(nodo)
            )
            if es_ruta and not espera:
                halladas.add((archivo.relative_to(RAIZ).as_posix(), nodo.name))
    return halladas


def test_ninguna_ruta_pesada_ocupa_el_bucle():
    sobran = _rutas_async_sin_await() - set(LIVIANAS_O_DEL_BUCLE)
    assert not sobran, (
        "Estas rutas son `async` sin `await`: corren en el bucle que atiende a todos y, "
        f"mientras trabajan, nadie más es atendido. Pásenlas a `def`: {sorted(sobran)}"
    )


@pytest.mark.parametrize(
    "modulo, nombre",
    [
        ("app.api.routers.analizar", "preview_glosa"),
        ("app.api.routers.analizar", "score_breakdown"),
        ("app.api.routers.auth_router", "login_for_access_token"),
        ("app.api.routers.glosas", "importar_glosas_masiva"),
        ("app.api.routers.glosas", "preview_importar_masiva"),
        ("app.api.routers.validador_adres", "validar_soportes"),
    ],
)
def test_las_rutas_pesadas_corren_en_hilos(modulo, nombre):
    import importlib

    assert not inspect.iscoroutinefunction(getattr(importlib.import_module(modulo), nombre))


# ── El vigía de las trabadas cortas ──────────────────────────────────────────────
def _trabar_el_bucle_en_un_renglon_conocido(segundos):
    time.sleep(segundos)


def test_el_vigia_anota_la_trabada_corta_con_su_renglon(tmp_path, caplog):
    from app.services import vigia_del_bucle as vigia

    caplog.set_level(logging.WARNING, logger="motor_glosas")

    async def principal():
        vigia.arrancar(
            archivo=tmp_path / "bucle.log",
            trabado_s=600,
            latido_s=0.1,
            forzar=True,
            frenado_s=0.3,
            pulso_s=0.05,
        )
        try:
            await asyncio.sleep(0.2)
            _trabar_el_bucle_en_un_renglon_conocido(0.9)
            await asyncio.sleep(0.4)
        finally:
            vigia.detener()

    asyncio.run(principal())
    textos = [r.getMessage() for r in caplog.records if "[VIGIA]" in r.getMessage()]
    trabada = [t for t in textos if "sin atender" in t]
    assert len(trabada) == 1, textos
    assert "_trabar_el_bucle_en_un_renglon_conocido" in trabada[0]
    assert any("volvió a atender" in t for t in textos), textos


def test_el_vigia_no_dice_nada_si_el_bucle_atiende(tmp_path, caplog):
    from app.services import vigia_del_bucle as vigia

    caplog.set_level(logging.WARNING, logger="motor_glosas")

    async def principal():
        vigia.arrancar(
            archivo=tmp_path / "bucle.log",
            trabado_s=600,
            latido_s=0.1,
            forzar=True,
            frenado_s=0.3,
            pulso_s=0.05,
        )
        try:
            for _ in range(8):
                await asyncio.sleep(0.05)
        finally:
            vigia.detener()

    asyncio.run(principal())
    assert not [r for r in caplog.records if "sin atender" in r.getMessage()]


def test_el_renglon_no_lleva_carpetas_del_pc():
    from app.services.vigia_del_bucle import _renglon_corto

    assert (
        _renglon_corto(r"C:\motor-glosas\repo\app\api\routers\preauditoria.py")
        == "app/api/routers/preauditoria.py"
    )
