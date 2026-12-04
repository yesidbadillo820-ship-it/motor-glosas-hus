"""F5 · los límites por función (plan único, 02-12-2026).

El plan: «una tabla de configuración con cada acción automática (adjuntar, dictar,
radicar, responder, enviar, cambiar código) en "se hace sola", "pregunta antes" o
"nunca". Un test falla si una acción nueva entra sin límite declarado.»

Lo que se cuida aquí:
  - la tabla declara las seis acciones del plan, cada una con su modo, qué es, sus
    límites y de dónde sale;
  - cada acción que el código consulta está en la tabla: una nueva sin declarar hace
    fallar la prueba;
  - cada tarea automática que arranca con el motor está declarada, como acción o como
    tarea que no toca glosas: una nueva sin declarar hace fallar la prueba;
  - cada lugar que nombra la tabla existe de verdad en el código;
  - con «dictar» fuera de «se hace sola», el lote de la recepción y el pre-análisis
    de las 6 a. m. no escriben nada y dicen por qué; sin tabla, tampoco (no se da por
    permitido lo que no se sabe).
"""

from __future__ import annotations

import importlib
import json
import re
from pathlib import Path

import pytest

from app.services import limites_por_funcion as lim

RAIZ = Path(__file__).resolve().parents[2]


@pytest.fixture(autouse=True)
def _tabla_limpia():
    lim.olvidar()
    yield
    lim.olvidar()


def _tabla_con(tmp_path: Path, **modos: str) -> Path:
    datos = json.loads(lim.ARCHIVO.read_text(encoding="utf-8"))
    for accion, modo in modos.items():
        datos["acciones"][accion]["modo"] = modo
    ruta = tmp_path / "limites.json"
    ruta.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    return ruta


# ── La tabla ─────────────────────────────────────────────────────────────


def test_declara_las_seis_acciones_del_plan():
    acciones = lim.tabla()
    assert set(acciones) == set(lim.ACCIONES_DEL_PLAN)
    for nombre, a in acciones.items():
        assert a.modo in lim.MODOS, nombre
        assert a.que_es and a.fuente and a.limites, nombre


def test_lo_que_el_motor_hace_hoy():
    """La tabla declara lo de hoy; cambiar un modo es una decisión de Yesid."""
    modos = {n: a.modo for n, a in lim.tabla().items()}
    assert modos == {
        "adjuntar": lim.SE_HACE_SOLA,
        "dictar": lim.SE_HACE_SOLA,
        "responder": lim.PREGUNTA_ANTES,
        "enviar": lim.PREGUNTA_ANTES,
        "radicar": lim.PREGUNTA_ANTES,
        "cambiar_codigo": lim.NUNCA,
    }


def _existe(lugar: str) -> bool:
    modulo, _, funcion = lugar.partition(":")
    return callable(getattr(importlib.import_module(modulo), funcion, None))


def test_cada_lugar_que_nombra_la_tabla_existe():
    lugares = [d for a in lim.tabla().values() for d in a.donde]
    lugares += list(lim.tareas_que_no_son_acciones())
    assert lugares
    for lugar in lugares:
        assert _existe(lugar), lugar


# ── Lo que hace fallar la prueba: una acción o una tarea nueva sin límite ─────


_CONSULTA = re.compile(r"""(?:puede_hacerse_sola|limite_de|por_que_no)\(\s*["']([a-z_]+)["']""")


def test_cada_accion_que_se_consulta_esta_declarada():
    declaradas = set(lim.tabla())
    consultadas = set()
    for carpeta in ("app", "tools"):
        for archivo in (RAIZ / carpeta).rglob("*.py"):
            consultadas |= set(_CONSULTA.findall(archivo.read_text(encoding="utf-8")))
    assert "dictar" in consultadas  # el lote y el pre-análisis la consultan
    sin_limite = consultadas - declaradas
    assert not sin_limite, f"Acciones sin límite declarado en la tabla: {sorted(sin_limite)}"


_ARRANQUE = (RAIZ / "app" / "arranque" / "ciclo.py").read_text(encoding="utf-8")


def _tareas_del_arranque() -> set[str]:
    tareas = {
        f"app.services.{m}:iniciar_scheduler"
        for m in re.findall(r"from app\.services\.(\w+) import \(?\s*iniciar_scheduler", _ARRANQUE)
    }
    tareas |= {
        f"app.services.{m}:{f}" for m, f in re.findall(r"\b(\w+)\.(programar_\w+)\(\)", _ARRANQUE)
    }
    return tareas


def test_cada_tarea_automatica_del_arranque_esta_declarada():
    tareas = _tareas_del_arranque()
    assert "app.services.ia_auditora_proactiva:iniciar_scheduler" in tareas
    assert len(tareas) >= 5, tareas
    declaradas = set(lim.tareas_que_no_son_acciones()) | {
        d for a in lim.tabla().values() for d in a.donde
    }
    sin_declarar = tareas - declaradas
    assert not sin_declarar, (
        "Tareas automáticas que arrancan con el motor sin estar en la tabla de límites: "
        f"{sorted(sin_declarar)}"
    )


def test_la_prueba_de_verdad_atrapa_una_tarea_nueva(monkeypatch):
    """Si alguien agrega una tarea al arranque, la lista la ve."""
    monkeypatch.setattr(
        __import__(__name__, fromlist=["_ARRANQUE"]),
        "_ARRANQUE",
        _ARRANQUE + "\n    from app.services.robot_nocturno import iniciar_scheduler\n",
    )
    assert "app.services.robot_nocturno:iniciar_scheduler" in _tareas_del_arranque()


# ── Las consultas ────────────────────────────────────────────────────────


def test_una_accion_sin_declarar_no_se_hace_sola():
    with pytest.raises(lim.AccionSinLimite):
        lim.limite_de("borrar_facturas")
    assert lim.puede_hacerse_sola("borrar_facturas") is False


def test_sin_tabla_nada_se_hace_solo(tmp_path):
    ruta = tmp_path / "no_existe.json"
    assert lim.puede_hacerse_sola("dictar", ruta) is False
    assert "No se pudo leer" in lim.por_que_no("dictar", ruta)


def test_un_modo_que_no_existe_no_se_acepta(tmp_path):
    ruta = _tabla_con(tmp_path, dictar="A_VECES")
    assert lim.puede_hacerse_sola("dictar", ruta) is False


def test_lo_que_dice_cuando_no_actua(tmp_path):
    ruta = _tabla_con(tmp_path, dictar=lim.PREGUNTA_ANTES)
    assert lim.por_que_no("dictar", ruta) == (
        "No se hizo: «dictar» está en «pregunta antes» en la tabla de límites "
        "(limites_por_funcion.json)."
    )


# ── Las tareas automáticas lo respetan ───────────────────────────────────


async def test_el_lote_de_la_recepcion_no_escribe_si_dictar_no_se_hace_sola(tmp_path, monkeypatch):
    from app.services import auto_responder_service as ars

    monkeypatch.setattr(lim, "ARCHIVO", _tabla_con(tmp_path, dictar=lim.NUNCA))
    llamadas = []

    async def _no_deberia(gid, rehacer=False):
        llamadas.append(gid)
        return {"glosa_id": gid, "estado": "RESPONDIDA"}

    monkeypatch.setattr(ars, "procesar_glosa_id", _no_deberia)
    r = await ars.procesar_lote([1, 2, 3])
    assert llamadas == []
    assert r["sin_escribir_por_el_limite"] == 3
    assert "«nunca»" in r["motivo"]


async def test_el_lote_escribe_como_siempre_con_la_tabla_de_hoy(monkeypatch):
    from app.services import auto_responder_service as ars

    llamadas = []

    async def _escribe(gid, rehacer=False):
        llamadas.append(gid)
        return {"glosa_id": gid, "estado": "RESPONDIDA"}

    monkeypatch.setattr(ars, "procesar_glosa_id", _escribe)
    r = await ars.procesar_lote([7, 8])
    assert sorted(llamadas) == [7, 8]
    assert r["respondidas"] == 2


async def test_el_pre_analisis_de_las_6_no_escribe_si_dictar_no_se_hace_sola(tmp_path, monkeypatch):
    from app.services import ia_auditora_proactiva as iap

    monkeypatch.setattr(lim, "ARCHIVO", _tabla_con(tmp_path, dictar=lim.PREGUNTA_ANTES))

    async def _no_deberia(limite=20):
        raise AssertionError("el pre-análisis no debía escribir")

    monkeypatch.setattr(iap, "_procesar_glosas_pendientes", _no_deberia)
    r = await iap.ejecutar_pre_analisis_background()
    assert "«pregunta antes»" in r["skip"]


# ── La guía ──────────────────────────────────────────────────────────────


def test_la_guia_dice_cada_accion_con_su_modo():
    guia = (RAIZ / "docs" / "LIMITES_POR_FUNCION.md").read_text(encoding="utf-8")
    for nombre, a in lim.tabla().items():
        assert f"**{nombre}**" in guia, nombre
        assert a.en_palabras in guia, (nombre, a.en_palabras)
