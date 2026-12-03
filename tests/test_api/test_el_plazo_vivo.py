"""Los días que quedan se cuentan HOY, en las pantallas y en los avisos (03-12-2026).

LO QUE SE VIO. El 01-12-2026, con la factura HUS0000573099 de POSITIVA, la Bandeja decía
«2 DÍAS», el asistente de «Analizar» decía «Vence en 10 días» y la hoja de Cartera decía
que vencía ese mismo día. Quedó anotado como pendiente dos veces (bitácoras del 01-12 y
del 03-12).

POR QUÉ. La Bandeja y Vencimientos cuentan los días cada vez que se abren
(`vencimiento_dinamico.dias_vivos`): 15 días hábiles desde que llegó la glosa (PN-24). El
asistente de «Analizar», el panel de alertas, la cifra «pendientes» de la cabecera, la
campana y el correo de alertas leían la columna guardada `dias_restantes`, que se escribe
una vez y no se vuelve a contar. Y lo que guarda cada uno es distinto:
- «Analizar» guarda lo que le quedaba a la ENTIDAD de sus 20 días cuando glosó
  (`glosa_service`: `max(0, 20 - dias)`). No es el plazo del hospital;
- la importación guarda los días hasta el VENCE del libro, el día en que se importó.

Lo peor era el aviso: `GlosaRepository.alertas_proximas` escogía con ese número. Una glosa
guardada con «10» no entraba nunca, aunque ya estuviera vencida. Es el modo de falla que
ya costó $20.054.751 (tres facturas de junio descubiertas 45 días tarde).

AHORA. Una sola cuenta:
- lo que se le dice a una persona de UNA glosa: `vencimiento_dinamico.dias_para_mostrar`;
- lo que escoge glosas por sus días: `bandeja_glosas.con_plazo_hasta`, la misma condición
  de «Vencidas» de la Bandeja.

Quedan otros sitios que leen la columna guardada (tableros y estadísticas de la página de
siempre). El candado del final los cuenta por archivo: pueden bajar, no subir.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_utc
from app.database import Base, get_db
from app.models.db import GlosaRecord, UsuarioRecord
from app.repositories.glosa_repository import GlosaRepository
from app.services import bandeja_glosas
from app.services import vencimiento_dinamico as vd
from app.services.motor_vencimientos import esta_en_juego

RAIZ = Path(__file__).resolve().parents[2]
CORREO = "coordinacion@hus.com"


def recibida_para_que_queden(dias: int) -> datetime:
    """La fecha de recepción con la que HOY quedan `dias` días hábiles del plazo."""
    dia = date.today()
    for _ in range(400):
        if vd.dias_restantes_hoy(dia) == dias:
            return datetime(dia.year, dia.month, dia.day, 9, 0)
        dia -= timedelta(days=1)
    raise AssertionError(f"no hay una fecha con {dias} días")  # pragma: no cover


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


@pytest.fixture
def cliente(db):
    from app.api.deps import get_usuario_actual
    from app.main import app

    usuario = UsuarioRecord(id=1, email=CORREO, rol="COORDINADOR", activo=1)
    app.dependency_overrides[get_db] = lambda: iter([db]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def glosa(db, gid: int, *, guardado, quedan=None, estado="PENDIENTE", flujo=None, **mas):
    """Una glosa con `guardado` en la columna y, si se dice, recibida para que HOY le
    queden `quedan` días hábiles."""
    datos = dict(
        id=gid,
        eps="POSITIVA COMPAÑIA DE SEGUROS",
        paciente="X",
        codigo_glosa="TA0101",
        factura=f"HUS{gid:010d}",
        valor_objetado=1_000_000,
        etapa="RESPUESTA A GLOSA",
        estado=estado,
        workflow_state=flujo,
        creado_en=ahora_utc(),
        auditor_email=CORREO,
        dias_restantes=guardado,
        fecha_recepcion=recibida_para_que_queden(quedan) if quedan is not None else None,
    )
    datos.update(mas)
    g = GlosaRecord(**datos)
    db.add(g)
    db.commit()
    if guardado is None:  # al insertar, la columna pone 0: el vacío se deja después
        g.dias_restantes = None
        db.commit()
    return g


# ─── 1. La regla: una sola cuenta para lo que lee una persona ──────────────


class TestLaRegla:
    def test_en_juego_manda_la_cuenta_de_hoy_no_el_numero_guardado(self, db):
        """El caso de POSITIVA: guardado «10», y hoy quedan 2."""
        g = glosa(db, 1, guardado=10, quedan=2)
        assert vd.dias_para_mostrar(g) == 2
        assert vd.dias_para_mostrar(g) == vd.dias_vivos(g) == bandeja_glosas._dias(g)
        assert g.dias_restantes == 10, "la columna no se toca: el tiempo no se guarda"

    def test_vencida_aunque_lo_guardado_diga_que_falta(self, db):
        assert vd.dias_para_mostrar(glosa(db, 1, guardado=10, quedan=-4)) == -4

    def test_sin_fechas_queda_el_numero_guardado(self, db):
        assert vd.dias_para_mostrar(glosa(db, 1, guardado=7)) == 7

    def test_sin_fechas_ni_numero_no_se_inventa(self, db):
        assert vd.dias_para_mostrar(glosa(db, 1, guardado=None)) is None

    @pytest.mark.parametrize(
        "estado, flujo",
        [
            ("LEVANTADA", None),
            ("ACEPTADA", None),
            ("RESPONDIDA", "RADICADA_EN_EPS"),
            ("ANULADA", None),
        ],
    )
    def test_a_una_glosa_que_ya_no_corre_no_se_le_pone_un_plazo(self, db, estado, flujo):
        """Con el plazo vivo, una levantada de hace meses saldría «vencida hace 60 días»."""
        g = glosa(db, 1, guardado=3, quedan=-60, estado=estado, flujo=flujo)
        assert vd.dias_para_mostrar(g) == 3

    def test_respondida_y_sin_radicar_sigue_corriendo(self, db):
        """La regla de Vencimientos (Yesid, 30-10-2026: «deben salir de una sola regla»)."""
        assert vd.dias_para_mostrar(glosa(db, 1, guardado=12, quedan=1, estado="RESPONDIDA")) == 1


# ─── 2. La condición de la consulta dice lo mismo que la cuenta ────────────


def _surtido(db) -> None:
    """Glosas de todas las clases: con cada número de días, sin fecha de la glosa, sin
    ninguna fecha, con fecha de mañana y fuera de juego."""
    gid = 0
    for quedan in range(-6, 16):  # de vencida hace 6 a recién llegada
        gid += 1
        glosa(db, gid, guardado=9, quedan=quedan)
    for quedan in (-2, 0, 4):  # sin fecha de la glosa: cuenta la radicación de la factura
        gid += 1
        glosa(db, gid, guardado=9, fecha_radicacion_factura=recibida_para_que_queden(quedan))
    for guardado in (-3, 0, 3, 9, None):  # sin ninguna fecha: el número guardado
        gid += 1
        glosa(db, gid, guardado=guardado)
    manana = datetime.combine(date.today() + timedelta(days=1), datetime.min.time())
    gid += 1
    glosa(db, gid, guardado=9, fecha_recepcion=manana)
    for estado, flujo in (("LEVANTADA", None), ("RESPONDIDA", "RADICADA_EN_EPS"), ("anulada", "")):
        gid += 1
        glosa(db, gid, guardado=-5, quedan=-9, estado=estado, flujo=flujo)


@pytest.mark.parametrize("limite", range(-8, 19))
def test_la_consulta_escoge_las_mismas_glosas_que_la_cuenta(db, limite):
    """`con_plazo_hasta` va a la base y `dias_vivos` cuenta glosa por glosa: si no dicen
    lo mismo, una pantalla cuenta una glosa que otra no muestra."""
    _surtido(db)
    por_la_base = {
        g.id for g in db.query(GlosaRecord).filter(bandeja_glosas.con_plazo_hasta(limite)).all()
    }
    por_la_cuenta = set()
    for g in db.query(GlosaRecord).all():
        dias = vd.dias_vivos(g)
        if esta_en_juego(g) and dias is not None and dias <= limite:
            por_la_cuenta.add(g.id)
    assert por_la_base == por_la_cuenta


def test_vencidas_de_la_bandeja_sale_de_la_misma_condicion(db):
    _surtido(db)
    vencidas = {g.id for g in db.query(GlosaRecord).filter(bandeja_glosas._vencidas()).all()}
    esperadas = {
        g.id
        for g in db.query(GlosaRecord).all()
        if esta_en_juego(g) and (vd.dias_vivos(g) or 0) < 0
    }
    assert vencidas == esperadas
    assert len(vencidas) == 8, "6 con fecha, 1 por la fecha de la factura y 1 guardada"


# ─── 3. A quién se le avisa ────────────────────────────────────────────────


class TestLoQueEstaContraElReloj:
    def test_la_vencida_guardada_con_10_entra_y_va_primero(self, db):
        """El modo de falla que costó plata: antes no entraba nunca."""
        glosa(db, 1, guardado=10, quedan=5)
        glosa(db, 2, guardado=10, quedan=2)
        glosa(db, 3, guardado=10, quedan=-3)
        ids = [g.id for g in GlosaRepository(db).alertas_proximas(dias_limite=5)]
        assert ids == [3, 2, 1], "de la más urgente a la menos, con los días de hoy"

    def test_la_que_tiene_tiempo_no_entra_aunque_lo_guardado_diga_1(self, db):
        glosa(db, 1, guardado=1, quedan=12)
        glosa(db, 2, guardado=0, quedan=15)
        assert GlosaRepository(db).alertas_proximas(dias_limite=5) == []

    def test_el_limite_se_mide_con_los_dias_de_hoy(self, db):
        glosa(db, 1, guardado=20, quedan=6)
        glosa(db, 2, guardado=20, quedan=5)
        repo = GlosaRepository(db)
        assert [g.id for g in repo.alertas_proximas(dias_limite=5)] == [2]
        assert [g.id for g in repo.alertas_proximas(dias_limite=10)] == [2, 1]

    def test_sin_fechas_se_mira_el_numero_guardado(self, db):
        glosa(db, 1, guardado=2)
        glosa(db, 2, guardado=9)
        glosa(db, 3, guardado=None)
        assert [g.id for g in GlosaRepository(db).alertas_proximas(dias_limite=5)] == [1]

    def test_sin_fecha_de_la_glosa_cuenta_la_radicacion_de_la_factura(self, db):
        glosa(db, 1, guardado=14, fecha_radicacion_factura=recibida_para_que_queden(-1))
        assert [g.id for g in GlosaRepository(db).alertas_proximas(dias_limite=5)] == [1]

    @pytest.mark.parametrize(
        "estado, flujo",
        [
            ("LEVANTADA", None),
            ("ACEPTADA", None),
            ("RESPONDIDA", "RADICADA_EN_EPS"),
            ("resuelta", None),
            ("DUPLICADA_OCULTA", None),  # la copia que el motor escondió por repetida
        ],
    )
    def test_lo_que_ya_no_corre_no_es_ruido_en_el_aviso(self, db, estado, flujo):
        glosa(db, 1, guardado=0, quedan=-30, estado=estado, flujo=flujo)
        assert GlosaRepository(db).alertas_proximas(dias_limite=5) == []

    def test_con_todo_el_plazo_de_limite_entran_todas_las_que_tienen_fecha(self, db):
        """`/alertas/proximas` deja pedir hasta 30 días: más que el plazo completo."""
        manana = datetime.combine(date.today() + timedelta(days=1), datetime.min.time())
        glosa(db, 1, guardado=99, fecha_recepcion=manana)
        glosa(db, 2, guardado=99, quedan=15)
        glosa(db, 3, guardado=99)
        assert [g.id for g in GlosaRepository(db).alertas_proximas(dias_limite=20)] == [1, 2]
        assert GlosaRepository(db).alertas_proximas(dias_limite=14) == []

    def test_no_se_traen_los_textos_largos_y_siguen_ahi_si_alguien_los_lee(self, db):
        """Aquí solo se cuentan días, y la lista puede tener miles de glosas."""
        glosa(db, 1, guardado=10, quedan=-3, dictamen="<p>El escrito</p>" * 50)
        db.expunge_all()
        (g,) = GlosaRepository(db).alertas_proximas(dias_limite=5)
        sin_traer = inspect(g).unloaded
        assert {"dictamen", "texto_glosa_original", "veredicto_motivos"} <= sin_traer
        assert not {"eps", "estado", "valor_objetado", "fecha_recepcion"} & sin_traer
        assert g.dictamen.startswith("<p>El escrito</p>")

    def test_el_panel_y_la_ruta_dicen_los_dias_de_hoy(self, db, cliente):
        glosa(db, 1, guardado=10, quedan=-3)
        glosa(db, 2, guardado=1, quedan=12)
        panel = cliente.get("/glosas/alertas?dias=5").json()
        assert [(a["id"], a["dias_restantes"]) for a in panel] == [(1, -3)]
        ruta = cliente.get("/alertas/proximas?dias=5").json()
        assert ruta["total"] == 1 and ruta["alertas"][0]["dias_restantes"] == -3

    def test_el_correo_escribe_los_dias_de_hoy(self, db):
        """Sirve también al correo de Vencimientos, que escogía con los días de hoy y
        escribía los guardados: «VENCIDA» con «10 días» al lado."""
        from app.services.alerta_service import EmailService

        vencida = glosa(db, 1, guardado=10, quedan=-3)
        por_vencer = glosa(db, 2, guardado=10, quedan=2)
        correo = EmailService()
        html = correo._generar_html_alerta([por_vencer, vencida], 5)
        dias_en_orden = re.findall(r"font-weight: bold;\">\s*(-?\d+) días", html)
        assert dias_en_orden == ["-3", "2"], "los de hoy, y la vencida primero"
        texto = correo._generar_texto_alerta([por_vencer, vencida], 5)
        assert re.findall(r"Días restantes: (-?\d+)", texto) == ["-3", "2"]

    def test_el_correo_no_se_cae_con_una_glosa_sin_ningun_plazo(self, db):
        from app.services.alerta_service import EmailService

        sin_plazo = glosa(db, 1, guardado=None)
        vencida = glosa(db, 2, guardado=10, quedan=-1)
        texto = EmailService()._generar_texto_alerta([sin_plazo, vencida], 5)
        assert re.findall(r"Días restantes: (-?\d+)", texto) == ["-1", "0"], "sin plazo, al final"


# ─── 4. Lo que lee la persona ──────────────────────────────────────────────


class TestLasPantallas:
    def test_el_asistente_de_analizar_dice_lo_mismo_que_la_bandeja(self, db, cliente):
        """HUS0000573099 (POSITIVA, 01-12-2026): decía «Vence en 10 días»."""
        g = glosa(db, 1, guardado=10, quedan=2)
        d = cliente.get("/glosas/1/asistente-ficha").json()
        assert d["urgencia"] == {"nivel": "CRITICA", "mensaje": "Vence en 2 días"}
        assert "Vence en 2d — atender hoy" in [a["mensaje"] for a in d["acciones_sugeridas"]]
        assert bandeja_glosas._dias(g) == 2

    def test_el_asistente_avisa_la_vencida(self, db, cliente):
        glosa(db, 1, guardado=10, quedan=-4)
        d = cliente.get("/glosas/1/asistente-ficha").json()
        assert d["urgencia"] == {"nivel": "VENCIDA", "mensaje": "Vencida hace 4 días"}
        assert d["acciones_sugeridas"][0]["tipo"] == "URGENTE"

    def test_el_asistente_no_le_pone_plazo_a_la_radicada_en_la_entidad(self, db, cliente):
        glosa(db, 1, guardado=10, quedan=-20, estado="RESPONDIDA", flujo="RADICADA_EN_EPS")
        d = cliente.get("/glosas/1/asistente-ficha").json()
        assert d["urgencia"] == {"nivel": "CERRADA", "mensaje": "El plazo del hospital ya no corre"}
        assert [(a["tipo"], a["mensaje"]) for a in d["acciones_sugeridas"]] == [
            ("INFO", "La respuesta ya está radicada en la entidad: se espera su decisión")
        ]

    def test_el_asistente_no_dice_radicada_de_una_anulada(self, db, cliente):
        glosa(db, 1, guardado=0, quedan=-20, estado="ANULADA")
        d = cliente.get("/glosas/1/asistente-ficha").json()
        assert d["urgencia"]["nivel"] == "CERRADA"
        assert [a["mensaje"] for a in d["acciones_sugeridas"]] == [
            "El plazo del hospital ya no corre para esta glosa"
        ]

    def test_la_pagina_le_da_color_al_nivel_cerrada(self):
        pagina = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
        colores = re.search(r"var ucol = \{(.*?)\};", pagina, re.S).group(1)
        assert "CERRADA:" in colores

    def test_el_playbook_dice_critico_con_los_dias_de_hoy(self, db, cliente):
        glosa(db, 1, guardado=10, quedan=2)
        d = cliente.get("/glosas/1/playbook").json()
        assert d["proximo_paso"].startswith("Crítico (≤3 días)")

    def test_el_playbook_no_llama_vencida_a_la_radicada_en_la_entidad(self, db, cliente):
        glosa(db, 1, guardado=-9, quedan=-20, estado="RADICADA", flujo="RADICADA_EN_EPS")
        d = cliente.get("/glosas/1/playbook").json()
        assert d["proximo_paso"] == "El plazo del hospital ya no corre para esta glosa."
        assert "vencida" not in d["riesgo"]["razones"]

    def test_la_glosa_y_el_historial_traen_los_dias_de_hoy(self, db, cliente):
        glosa(db, 1, guardado=10, quedan=2)
        glosa(db, 2, guardado=10, quedan=-60, estado="LEVANTADA")
        assert cliente.get("/glosas/1").json()["dias_restantes"] == 2
        assert cliente.get("/glosas/2").json()["dias_restantes"] == 10, "la cerrada, como estaba"
        por_id = {g["id"]: g["dias_restantes"] for g in cliente.get("/glosas/historial").json()}
        assert por_id == {1: 2, 2: 10}
        pagina = cliente.get("/glosas/historial-paginado").json()
        assert {g["id"]: g["dias_restantes"] for g in pagina["items"]} == {1: 2, 2: 10}

    def test_el_expediente_de_la_factura_trae_los_dias_de_hoy(self, db, cliente):
        g = glosa(db, 1, guardado=10, quedan=2)
        d = cliente.get(f"/glosas/expediente/factura?numero={g.factura}").json()
        assert [f["dias_restantes"] for f in d["glosas"]] == [2]

    def test_la_bandeja_del_autopilot_trae_los_dias_de_hoy(self, db, cliente):
        glosa(db, 1, guardado=10, quedan=2)
        d = cliente.get("/autopilot/mi-bandeja").json()
        assert [x["dias_restantes"] for x in d["glosas"]] == [2]


# ─── 5. La campana de la cabecera ──────────────────────────────────────────


class TestLaCampana:
    def test_cuenta_con_los_dias_de_hoy_y_no_con_los_guardados(self, db):
        from app.services.notificaciones_usuario import notificaciones_de

        glosa(db, 1, guardado=10, quedan=-3)  # vencida, guardada como si faltara
        glosa(db, 2, guardado=10, quedan=0)  # vence hoy: antes no salía en ninguna
        glosa(db, 3, guardado=10, quedan=3)  # en el umbral del área (PN-24)
        glosa(db, 4, guardado=1, quedan=4)  # ya no es crítica, aunque guarde «1»
        glosa(db, 5, guardado=-2, quedan=12)  # con tiempo, aunque guarde «-2»
        r = notificaciones_de(db, SimpleNamespace(email=CORREO))
        assert r["items"]["vencidas"]["conteo"] == 1
        assert r["items"]["criticas_48h"]["conteo"] == 2
        assert r["items"]["criticas_48h"]["umbral_dias"] == vd.umbral_critico() == 3

    def test_sigue_contando_solo_las_del_usuario(self, db):
        from app.services.notificaciones_usuario import notificaciones_de

        glosa(db, 1, guardado=10, quedan=-3, auditor_email="otra@hus.com")
        glosa(db, 2, guardado=10, quedan=1, auditor_email="otra@hus.com")
        r = notificaciones_de(db, SimpleNamespace(email=CORREO))
        assert (r["items"]["vencidas"]["conteo"], r["items"]["criticas_48h"]["conteo"]) == (0, 0)

    def test_la_pagina_dice_el_umbral_que_manda_el_motor(self):
        pagina = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
        assert "'⏰ Críticas (<48h)'" not in pagina, "el rótulo fijo de 48 horas ya no es la regla"
        assert "umbral_dias" in pagina


# ─── 6. El candado: lo que falta solo puede bajar ──────────────────────────

#: Cuántas veces aparece `.dias_restantes` en cada archivo de `app/`, el 03-12-2026,
#: después de este arreglo y del de «Validar» y «Mi día» (antes eran 190 en total). No todas son lecturas del número
#: guardado de una glosa —algunas son el número vivo de otro objeto, o el orden de una
#: consulta—, pero casi todas sí: tableros y estadísticas de la página de siempre, y rutas
#: que ninguna pantalla llama. Cada una se pasa a la cuenta de hoy, o se apaga, cuando el
#: mapa de uso de las rutas (F8) diga cuáles siguen vivas. Este número puede BAJAR.
#: Si sube, alguien volvió a leer el número congelado: lo que lee una persona sale de
#: `vencimiento_dinamico.dias_para_mostrar`, y lo que escoge glosas por sus días, de
#: `bandeja_glosas.con_plazo_hasta`.
APARECE_EL_NUMERO_GUARDADO: dict[str, int] = {
    "app/api/routers/admin.py": 29,
    "app/api/routers/alertas.py": 2,
    "app/api/routers/analizar.py": 3,
    "app/api/routers/glosas.py": 32,
    "app/api/routers/glosas_stats.py": 36,
    "app/api/routers/mi_desempeno.py": 4,
    "app/api/routers/sistema.py": 8,
    "app/api/routers/usuarios.py": 17,
    "app/repositories/glosa_repository.py": 1,
    "app/services/autopilot_service.py": 1,
    "app/services/email_service.py": 2,
    "app/services/health_monitor.py": 1,
    "app/services/mando_ejecutivo.py": 1,
    "app/services/notificaciones_usuario.py": 1,
    "app/services/prescripcion_adres.py": 2,
}
#: Los que hacen la cuenta: leen la columna a propósito, como respaldo de la glosa sin
#: fechas, o llevan en ese nombre el número ya contado.
_HACEN_LA_CUENTA = {
    "app/services/vencimiento_dinamico.py",
    "app/services/motor_vencimientos.py",
    "app/services/bandeja_glosas.py",
}
_APARICION = re.compile(r"\.dias_restantes\b(?!_)")


def _apariciones_por_archivo() -> dict[str, int]:
    cuenta = {}
    for p in sorted((RAIZ / "app").rglob("*.py")):
        rel = p.relative_to(RAIZ).as_posix()
        if rel in _HACEN_LA_CUENTA:
            continue
        n = len(_APARICION.findall(p.read_text(encoding="utf-8")))
        if n:
            cuenta[rel] = n
    return cuenta


def test_nadie_mas_empieza_a_leer_el_numero_congelado():
    hoy = _apariciones_por_archivo()
    subieron = {
        archivo: (APARECE_EL_NUMERO_GUARDADO.get(archivo, 0), n)
        for archivo, n in hoy.items()
        if n > APARECE_EL_NUMERO_GUARDADO.get(archivo, 0)
    }
    assert not subieron, (
        "Estos archivos nombran la columna guardada `dias_restantes` más veces que antes "
        f"(antes, ahora): {subieron}. Ese número se escribe al analizar o al importar y no "
        "se vuelve a contar. Lo que lee una persona sale de "
        "`vencimiento_dinamico.dias_para_mostrar(glosa)`; lo que escoge glosas por sus "
        "días, de `bandeja_glosas.con_plazo_hasta(dias)`."
    )


def test_la_lista_del_candado_esta_al_dia():
    """Cuando un archivo baja, se baja su número aquí: así no vuelve a subir callado."""
    hoy = _apariciones_por_archivo()
    bajaron = {
        archivo: (n, hoy.get(archivo, 0))
        for archivo, n in APARECE_EL_NUMERO_GUARDADO.items()
        if hoy.get(archivo, 0) < n
    }
    assert not bajaron, (
        f"Bajaron (en la lista, ahora): {bajaron}. Ponga el número nuevo en "
        "APARECE_EL_NUMERO_GUARDADO."
    )
