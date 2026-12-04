"""El Tablero cuenta como Gestión (11-11-2026).

En la prueba en vivo de «7 · Informes», para el mismo mes y los mismos datos:

    Gestión, «Este mes»            786 glosas   $ 1.606.715.238   recuperado $ 950.000.000
    Tablero, las cifras de arriba  1.007        $ 2.168.401.034   «recuperado» $ 2.168.401.034, «100 %»

El Tablero llamaba «recuperado» a lo glosado menos lo aceptado, sumaba las
duplicadas ocultas y las anuladas, contaba el mes por el día de la carga, y
metía las glosas «CL» en «OTROS». Y su «analítica predictiva» daba consejos
fijos con esos números.

Ahora todas sus rutas piden la cuenta a `app/services/tablero.py`, que usa las
reglas de `informe_gestion`. Estas pruebas comparan contra la pantalla Gestión.
"""

from __future__ import annotations

from datetime import datetime, time, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_bogota, ahora_utc
from app.database import Base, get_db
from app.models.db import GlosaRecord, UsuarioRecord

GESTOR = dict(id=7, email="gestor.uno@hus.gov.co", nombre="Gestor Uno", rol="AUDITOR", activo=1)
COORDINACION = dict(
    id=9, email="coordinacion@hus.gov.co", nombre="Coordinación", rol="COORDINADOR", activo=1
)
CONSULTA = dict(id=10, email="consulta@hus.gov.co", nombre="Consulta", rol="VIEWER", activo=1)


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    for u in (GESTOR, COORDINACION, CONSULTA):
        s.add(UsuarioRecord(**u))
    s.commit()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


@pytest.fixture
def como(db_session):
    from app.api.deps import get_usuario_actual
    from app.main import app

    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    cliente = TestClient(app, raise_server_exceptions=False)

    def _como(usuario: dict):
        app.dependency_overrides[get_usuario_actual] = lambda: UsuarioRecord(**usuario)
        return cliente

    yield _como
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_usuario_actual, None)


def _hoy():
    return ahora_bogota().date()


def _glosa(db, **kw) -> GlosaRecord:
    base = dict(
        eps="NUEVA EPS",
        paciente="PACIENTE DE PRUEBA",
        factura="HUS0000999101",
        codigo_glosa="TA0801",
        valor_objetado=100000,
        valor_aceptado=0,
        valor_recuperado=0,
        estado="PENDIENTE",
        workflow_state="RADICADA",
        creado_en=ahora_utc(),
        fecha_recepcion=datetime.combine(_hoy(), time.min),
        auditor_email=GESTOR["email"],
        gestor_nombre="Gestor Uno",
    )
    base.update(kw)
    g = GlosaRecord(**base)
    db.add(g)
    db.commit()
    return g


def _un_poco_de_todo(db):
    _glosa(db, factura="F1", valor_objetado=100000)
    _glosa(db, factura="F2", valor_objetado=200000, estado="RESPONDIDA")
    _glosa(
        db,
        factura="F3",
        valor_objetado=500000,
        estado="LEVANTADA",
        valor_recuperado=500000,
        codigo_glosa="CL0101",
    )
    _glosa(db, factura="F4", valor_objetado=300000, estado="ACEPTADA", valor_aceptado=300000)
    _glosa(db, factura="F5", valor_objetado=400000, estado="RATIFICADA", codigo_glosa="SO0201")
    _glosa(db, factura="F6", valor_objetado=70000, estado="ANULADA")
    _glosa(db, factura="F7", valor_objetado=9_999_999, estado="DUPLICADA_OCULTA")


def _gestion(como, consulta=""):
    hoy = _hoy()
    desde = hoy.replace(day=1)
    return como(COORDINACION).get(f"/informes/gestion?desde={desde}&hasta={hoy}{consulta}").json()


# ── Las tarjetas de arriba ───────────────────────────────────────────────


def test_las_cifras_del_mes_son_las_de_gestion(como, db_session):
    _un_poco_de_todo(db_session)
    a = como(COORDINACION).get("/analytics/").json()
    t = _gestion(como)["totales"]
    assert a["glosas_mes"] == t["glosas"] == 5
    assert a["valor_objetado_mes"] == t["glosado"] == 1_500_000
    assert a["valor_recuperado_mes"] == t["recuperado"] == 500000
    assert a["valor_aceptado_mes"] == t["aceptado"] == 300000
    assert a["efectividad_pct"] == t["efectividad_pct"] == 62.5
    # Con la cuenta de antes: «recuperado» 1.200.000 y «tasa de éxito» 80 %.
    assert a["valor_recuperado_mes"] != a["valor_objetado_mes"] - a["valor_aceptado_mes"]


def test_las_que_faltan_por_contestar_son_las_de_gestion(como, db_session):
    """«Pendientes» contaba un solo estado: el primero que encontrara entre
    PENDIENTE y RESPONDIDA."""
    _un_poco_de_todo(db_session)
    _glosa(db_session, factura="F8", estado="REQUIERE_SOPORTES")
    _glosa(db_session, factura="F9", estado="RADICADA", radicado_en=ahora_utc())  # ya se radicó
    m = como(COORDINACION).get("/analytics/metrics").json()
    filtro = como(COORDINACION).get("/informes/gestion?estado=sin_contestar").json()["totales"]
    assert m["sin_contestar"]["glosas"] == filtro["glosas"] == 2
    assert m["sin_contestar"]["valor"] == filtro["glosado"]


# ── Las gráficas ─────────────────────────────────────────────────────────


def test_los_repartos_no_traen_duplicadas_ni_anuladas(como, db_session):
    _un_poco_de_todo(db_session)
    m = como(COORDINACION).get("/analytics/metrics").json()
    estados = {e["estado"]: e for e in m["by_estado"]}
    assert "DUPLICADA_OCULTA" not in estados and "ANULADA" not in estados
    assert sum(e["count"] for e in m["by_estado"]) == 5
    assert sum(e["count"] for e in m["by_eps"]) == 5
    assert sum(t["count"] for t in m["by_tipo"]) == 5
    # Los estados van escritos para leerlos.
    assert estados["RESPONDIDA"]["nombre"] == "Respondida"


def test_cada_familia_lleva_el_nombre_del_catalogo(como, db_session):
    """Las «CL» caían en «OTROS», que por eso era la barra más larga."""
    from app.services import informe_gestion as gestion

    _un_poco_de_todo(db_session)
    _glosa(db_session, factura="F8", codigo_glosa=None)
    m = como(COORDINACION).get("/analytics/metrics").json()
    familias = {t["tipo"]: t for t in m["by_tipo"]}
    assert set(familias) == {"TA", "CL", "SO", ""}
    assert "OTROS" not in {t["nombre"].upper() for t in m["by_tipo"]}
    for codigo in ("TA", "CL", "SO"):
        assert familias[codigo]["nombre"] == gestion.nombre_de_la_familia(codigo)
    assert familias[""]["nombre"] == "Sin código"
    # Y son las mismas de «Por causal» de Gestión.
    causales = {c["familia"]: c["nombre"] for c in _gestion(como)["por_causal"]}
    for codigo in ("TA", "CL", "SO"):
        assert causales[codigo] == familias[codigo]["nombre"]


def test_la_misma_entidad_escrita_de_dos_maneras_es_un_solo_renglon(como, db_session):
    _glosa(db_session, factura="F1", eps="NUEVA EPS")
    _glosa(db_session, factura="F2", eps="nueva eps")
    m = como(COORDINACION).get("/analytics/metrics").json()
    gestion = como(COORDINACION).get("/informes/gestion").json()
    assert [(e["eps"], e["count"]) for e in m["by_eps"]] == [
        (e["entidad"], e["glosas"]) for e in gestion["por_entidad"]
    ]
    assert m["total_entidades"] == gestion["total_entidades"]


def test_la_grafica_por_mes_usa_lo_recuperado_de_verdad(como, db_session):
    _un_poco_de_todo(db_session)
    puntos = como(COORDINACION).get("/analytics/tendencias?meses=6").json()
    assert len(puntos) == 6  # trae también los meses en cero
    este = puntos[-1]
    assert este["mes"] == _hoy().strftime("%Y-%m")
    assert (este["count"], este["objetado"]) == (5, 1_500_000)
    assert este["recuperado"] == 500000 and este["aceptado"] == 300000
    assert all(p["count"] == 0 for p in puntos[:-1])


# ── «Los últimos días» (antes «analítica predictiva») ────────────────────


def test_los_ultimos_dias_cuentan_como_gestion_y_no_aconsejan(como, db_session):
    _un_poco_de_todo(db_session)
    d = como(COORDINACION).get("/glosas/analitica-predictiva?ventana_dias=30").json()
    assert "recomendaciones" not in d
    t = d["totales"]
    assert (t["glosas"], t["objetado"], t["recuperado"], t["aceptado"]) == (
        5,
        1_500_000,
        500000,
        300000,
    )
    assert t["efectividad_pct"] == 62.5
    assert "tasa_exito" not in t
    (entidad,) = d["top_eps"]
    assert entidad["glosas"] == 5 and entidad["recuperado"] == 500000
    familias = {f["tipo"]: f for f in d["por_tipo"]}
    assert familias["CL"]["efectividad_pct"] == 100.0  # una levantada, nada aceptado
    assert familias["SO"]["efectividad_pct"] is None  # ratificada: no hay nada decidido en plata
    assert familias["TA"]["efectividad_pct"] == 0.0  # lo único decidido se aceptó
    assert sum(d["por_dia_semana"]["counts"]) == 5
    assert d["por_dia_semana"]["counts"][_hoy().weekday()] == 5


def test_los_ultimos_dias_van_por_la_fecha_de_llegada(como, db_session):
    hace_40 = datetime.combine(_hoy() - timedelta(days=40), time.min)
    _glosa(db_session, factura="F1", fecha_recepcion=hace_40)  # se cargó hoy, llegó hace 40 días
    _glosa(db_session, factura="F2")
    assert (
        como(COORDINACION)
        .get("/glosas/analitica-predictiva?ventana_dias=30")
        .json()["totales"]["glosas"]
        == 1
    )
    assert (
        como(COORDINACION)
        .get("/glosas/analitica-predictiva?ventana_dias=90")
        .json()["totales"]["glosas"]
        == 2
    )


def test_sin_glosas_los_ultimos_dias_salen_en_cero(como):
    d = como(COORDINACION).get("/glosas/analitica-predictiva").json()
    assert d["totales"]["glosas"] == 0 and d["totales"]["efectividad_pct"] is None
    assert d["top_eps"] == [] and d["por_codigo"] == [] and d["por_tipo"] == []
    assert d["por_dia_semana"]["counts"] == [0] * 7


# ── «Plata recuperada» ───────────────────────────────────────────────────


def test_la_plata_recuperada_cuadra_con_gestion(como, db_session):
    _un_poco_de_todo(db_session)
    hoy = _hoy()
    d = (
        como(COORDINACION)
        .get(f"/glosas/dashboard-plata-recuperada?desde={hoy.replace(day=1)}&hasta={hoy}")
        .json()
    )
    t, g = d["totales"], _gestion(como)["totales"]
    assert t["n_glosas"] == g["glosas"]
    assert t["valor_objetado"] == g["glosado"]
    assert t["valor_recuperado"] == g["recuperado"]
    assert t["valor_aceptado"] == g["aceptado"]
    assert t["efectividad_pct"] == g["efectividad_pct"]
    assert (t["n_levantadas"], t["n_ratificadas"], t["n_sin_contestar"]) == (1, 1, 1)
    (mes,) = d["por_mes"]
    assert mes["mes"] == hoy.strftime("%Y-%m") and mes["valor_recuperado"] == 500000
    assert d["por_eps"][0]["valor_recuperado"] == 500000
    assert d["por_codigo"][0] == {
        "codigo_glosa": "CL0101",
        "n_glosas": 1,
        "valor_objetado": 500000,
        "valor_recuperado": 500000,
    }


def test_la_plata_recuperada_con_las_fechas_al_reves_las_voltea_y_lo_dice(como, db_session):
    _un_poco_de_todo(db_session)
    hoy = _hoy()
    inicio = hoy.replace(day=1)
    # El día 1 del mes, «hoy» y «el 1» son la misma fecha y no hay nada que voltear
    # (así falló el 01-12-2026): se pide hasta mañana, que también cubre lo de hoy.
    fin = hoy if hoy > inicio else hoy + timedelta(days=1)
    d = (
        como(COORDINACION)
        .get(f"/glosas/dashboard-plata-recuperada?desde={fin}&hasta={inicio}")
        .json()
    )
    assert d["fechas_volteadas"] is True
    assert d["desde"] == str(inicio) and d["hasta"] == str(fin)
    assert d["totales"]["n_glosas"] == 5


def test_la_plata_recuperada_con_una_fecha_mal_escrita_lo_dice(como):
    r = como(COORDINACION).get("/glosas/dashboard-plata-recuperada?desde=noviembre")
    assert r.status_code == 422
    assert "«desde» debe ser una fecha" in r.json()["detail"]


# ── «Glosas contra el reloj» sin bajar la lista ──────────────────────────


def test_la_tarjeta_de_vencimientos_no_baja_la_lista(como, db_session):
    for n in range(3):
        _glosa(db_session, factura=f"V{n}", fecha_recepcion=None, dias_restantes=-2 + n)
    completa = como(COORDINACION).get("/alertas/vencimientos").json()
    cifras = como(COORDINACION).get("/alertas/vencimientos?solo_cifras=1").json()
    assert len(completa["glosas"]) == 3 and cifras["glosas"] == []
    for llave in (
        "conteos",
        "total_en_riesgo",
        "valor_en_riesgo",
        "valor_por_urgencia",
        "sin_plazo",
    ):
        assert cifras[llave] == completa[llave], llave
    assert sum(cifras["valor_por_urgencia"].values()) == cifras["valor_en_riesgo"] == 300000
    assert cifras["valor_por_urgencia"]["VENCIDA"] == 200000


def test_el_de_solo_consulta_sigue_sin_ver_el_mapa_de_vencimientos(como):
    assert como(CONSULTA).get("/alertas/vencimientos?solo_cifras=1").status_code == 403


# ── Que no cueste más con más glosas ─────────────────────────────────────


@pytest.mark.parametrize(
    "ruta",
    [
        "/analytics/",
        "/analytics/metrics",
        "/analytics/tendencias?meses=6",
        "/glosas/analitica-predictiva",
        "/glosas/dashboard-plata-recuperada",
        "/alertas/vencimientos?solo_cifras=1",
    ],
)
def test_cada_ruta_cuesta_lo_mismo_con_pocas_que_con_muchas(como, db_session, ruta):
    def contar():
        n = []
        motor = db_session.get_bind()

        def escucha(*a, **k):
            n.append(1)

        event.listen(motor, "before_cursor_execute", escucha)
        try:
            assert como(COORDINACION).get(ruta).status_code == 200
        finally:
            event.remove(motor, "before_cursor_execute", escucha)
        return len(n)

    _glosa(db_session, factura="F1")
    pocas = contar()
    for n in range(40):
        _glosa(db_session, factura=f"M{n}", eps=f"ENTIDAD {n}", codigo_glosa=f"TA{n:04d}")
    assert contar() == pocas
