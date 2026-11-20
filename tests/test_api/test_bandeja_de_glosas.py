"""La bandeja de glosas de la página nueva (29-10-2026, etapa 3 del plan).

Yesid, 29-10-2026: la bandeja de la maqueta «trae hasta el nombre del usuario
el tipo de procedimiento y hasta el pdf de soporte para volver a subirlo a la
entidad». Aquí se prueba:
· la lista: lo suyo pendiente para el gestor, todo para coordinación, el VIEWER
  sin el nombre de los pacientes; los filtros; y que traer la página cueste las
  mismas consultas con 3 glosas que con 30 (sin consultas dentro de bucles);
· la ficha: lo facturado solo si se leyó (nunca lo objetado pintado como
  facturado), el motivo de la entidad por concepto, las normas del escrito y el
  veredicto guardado, que no se muestra si el escrito cambió;
· los soportes de Y: sin la ruta del disco y con su auditoría;
· el documento del paciente, leído del RIPS solo para quien ve el paciente;
· la respuesta ya enviada, con los candados de siempre.
"""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_utc
from app.database import Base, get_db
from app.models.db import AuditLogRecord, ConceptoGlosaRecord, GlosaRecord, UsuarioRecord
from app.services import veredicto_guardado

GESTOR = dict(id=7, email="gestor.uno@hus.gov.co", nombre="Gestor Uno", rol="AUDITOR", activo=1)
OTRO = dict(id=8, email="gestora.dos@hus.gov.co", nombre="Gestora Dos", rol="AUDITOR", activo=1)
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
    s.motor_de_prueba = engine
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


@pytest.fixture
def como(db_session):
    """como(GESTOR) → un cliente con ese usuario."""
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


def _glosa(db, **kw) -> GlosaRecord:
    base = dict(
        eps="NUEVA EPS",
        paciente="PACIENTE DE PRUEBA",
        factura="HUS0000999101",
        codigo_glosa="TA0801",
        valor_objetado=150000,
        valor_aceptado=0,
        etapa="RESPUESTA",
        estado="PENDIENTE",
        creado_en=ahora_utc(),
        auditor_email=GESTOR["email"],
        gestor_nombre="Gestor Uno",
    )
    base.update(kw)
    g = GlosaRecord(**base)
    db.add(g)
    db.commit()
    db.refresh(g)
    return g


# ── La lista ─────────────────────────────────────────────────────────────


def test_el_gestor_ve_lo_suyo_abierto_con_la_regla_de_mi_dia(como, db_session):
    suya = _glosa(db_session, factura="HUS0000999101")
    # Analizada y sin radicar: sigue siendo trabajo (Mi día la pone en «revisar»).
    analizada = _glosa(
        db_session, factura="HUS0000999105", estado="RESPONDIDA", dictamen="<p>escrito</p>"
    )
    _glosa(
        db_session,
        factura="HUS0000999102",
        auditor_email=OTRO["email"],
        gestor_nombre="Gestora Dos",
    )
    _glosa(db_session, factura="HUS0000999103", estado="LEVANTADA")
    _glosa(db_session, factura="HUS0000999106", workflow_state="RESPONDIDA")
    _glosa(db_session, factura="HUS0000999104", estado="DUPLICADA_OCULTA")
    r = como(GESTOR).get("/bandeja-glosas")
    assert r.status_code == 200, r.text
    d = r.json()
    assert sorted(i["id"] for i in d["items"]) == sorted([suya.id, analizada.id])
    assert d["alcance"] == "mias" and d["puede_ver_todas"] is False
    # Aunque pida todas, el gestor sigue viendo lo suyo.
    assert d["total"] == como(GESTOR).get("/bandeja-glosas?alcance=todas").json()["total"]
    cerradas = como(GESTOR).get("/bandeja-glosas?vista=cerradas").json()["items"]
    assert sorted(i["factura"] for i in cerradas) == ["HUS0000999103", "HUS0000999106"]


def test_abiertas_es_lo_mismo_que_mi_dia(como, db_session):
    """Las dos pantallas no pueden decir cosas distintas de la misma glosa."""
    from app.services.mi_dia import _cerrada

    estados = [
        None,
        "PENDIENTE",
        "RESPONDIDA",
        "RATIFICADA",
        "LEVANTADA",
        "ACEPTADA",
        "CONCILIADA",
        "ARCHIVADA",
        "ANULADA",
        "REQUIERE_SOPORTES",
    ]
    flujos = [None, "RADICADA", "EN_REVISION", "APROBADA", "RESPONDIDA", "CONCILIADA"]
    k = 0
    esperadas = set()
    for e in estados:
        for w in flujos:
            k += 1
            g = _glosa(db_session, factura=f"HUS00009994{k:02d}", estado=e, workflow_state=w)
            if not _cerrada(g):
                esperadas.add(g.id)
    vistas = como(GESTOR).get("/bandeja-glosas?por_pagina=100").json()
    assert {i["id"] for i in vistas["items"]} == esperadas


def test_coordinacion_ve_todas_y_el_viewer_sin_pacientes(como, db_session):
    _glosa(db_session, factura="HUS0000999101")
    _glosa(
        db_session,
        factura="HUS0000999102",
        auditor_email=OTRO["email"],
        gestor_nombre="Gestora Dos",
    )
    _glosa(db_session, factura="HUS0000999104", estado="DUPLICADA_OCULTA")
    todas = como(COORDINACION).get("/bandeja-glosas?alcance=todas").json()
    assert todas["total"] == 2 and all(
        i["paciente"] == "PACIENTE DE PRUEBA" for i in todas["items"]
    )
    consulta = como(CONSULTA).get("/bandeja-glosas").json()
    assert consulta["total"] == 2
    assert all(
        i["paciente"] != "PACIENTE DE PRUEBA" and i["paciente_completo"] is False
        for i in consulta["items"]
    )


def test_el_viewer_no_busca_por_el_nombre_del_paciente(como, db_session):
    _glosa(db_session)
    assert como(COORDINACION).get("/bandeja-glosas?alcance=todas&q=PACIENTE").json()["total"] == 1
    assert como(CONSULTA).get("/bandeja-glosas?q=PACIENTE").json()["total"] == 0
    assert como(CONSULTA).get("/bandeja-glosas?q=999101").json()["total"] == 1


def test_el_gestor_no_busca_por_el_nombre_de_un_paciente_que_no_ve(como, db_session):
    """Ley 1581/2012: con el equipo, el gestor ve en la lista glosas de su
    compañera, pero con el paciente en iniciales. Buscar por ese nombre no
    puede encontrarlas: confirmaría quién es el paciente."""
    db_session.add_all(
        [
            UsuarioRecord(**{**GESTOR, "equipo": "CARTERA"}),
            UsuarioRecord(**{**OTRO, "equipo": "CARTERA"}),
        ]
    )
    db_session.commit()
    ajena = _glosa(
        db_session,
        factura="HUS0000999131",
        paciente="MARIA DE PRUEBA AJENA",
        auditor_email=OTRO["email"],
        gestor_nombre="Gestora Dos",
    )
    propia = _glosa(db_session, factura="HUS0000999132", paciente="MARIA DE PRUEBA PROPIA")
    gestor = como({**GESTOR, "equipo": "CARTERA"})
    lista = gestor.get("/bandeja-glosas").json()["items"]
    assert ajena.id in [i["id"] for i in lista], "la del equipo sí sale en la lista"
    assert [i["paciente"] for i in lista if i["id"] == ajena.id] == ["M. D. P. A."]
    por_nombre = {i["id"] for i in gestor.get("/bandeja-glosas?q=MARIA DE PRUEBA").json()["items"]}
    assert propia.id in por_nombre and ajena.id not in por_nombre
    # Por factura sí la encuentra: el número de factura no es dato del paciente.
    assert [i["id"] for i in gestor.get("/bandeja-glosas?q=999131").json()["items"]] == [ajena.id]
    todas = como(COORDINACION).get("/bandeja-glosas?alcance=todas&q=MARIA DE PRUEBA").json()
    assert {ajena.id, propia.id} <= {i["id"] for i in todas["items"]}


# ── F3 (revisión del 20-11-2026, 3.3): «No busca por código de glosa» ─────


def test_se_busca_por_el_numero_de_la_glosa_con_numeral(como, db_session):
    """«Acepta también #8814»: el número que sale en la ficha («Glosa #8814»)."""
    una = _glosa(db_session, factura="HUS0000999141")
    _glosa(db_session, factura="HUS0000999142")
    for q in (f"#{una.id}", f"# {una.id}"):
        r = como(GESTOR).get("/bandeja-glosas", params={"q": q}).json()
        assert [i["id"] for i in r["items"]] == [una.id], q


def test_el_numero_de_glosa_no_abre_lo_ajeno(como, db_session):
    """El numeral no se salta la regla de quién ve qué."""
    ajena = _glosa(
        db_session,
        factura="HUS0000999143",
        auditor_email=OTRO["email"],
        gestor_nombre="Gestora Dos",
    )
    assert como(GESTOR).get("/bandeja-glosas", params={"q": f"#{ajena.id}"}).json()["total"] == 0
    todas = (
        como(COORDINACION)
        .get("/bandeja-glosas", params={"alcance": "todas", "q": f"#{ajena.id}"})
        .json()
    )
    assert [i["id"] for i in todas["items"]] == [ajena.id]


def test_se_busca_por_el_nit_de_la_entidad(como, db_session):
    """«Acepta también […] el NIT». NIT inventados."""
    con_nit = _glosa(db_session, factura="HUS0000999144", tercero_nit="900000001-1")
    _glosa(db_session, factura="HUS0000999145", tercero_nit="800000002-2")
    r = como(GESTOR).get("/bandeja-glosas", params={"q": "900000001"}).json()
    assert [i["id"] for i in r["items"]] == [con_nit.id]


@pytest.mark.parametrize("q", ["#", "#abc", "#12345678901234567890", "#²"])
def test_un_numeral_que_no_es_un_numero_busca_como_texto(como, db_session, q):
    """Sin reventar: un número larguísimo o raro no se le pasa a la base."""
    _glosa(db_session, factura="HUS0000999146")
    r = como(GESTOR).get("/bandeja-glosas", params={"q": q})
    assert r.status_code == 200, r.text
    assert r.json()["total"] == 0


def test_filtros_de_entidad_estado_y_veredicto(como, db_session):
    a = _glosa(db_session, factura="HUS0000999101", eps="SANITAS")
    b = _glosa(db_session, factura="HUS0000999102", veredicto_radicar="LISTO")
    c = _glosa(db_session, factura="HUS0000999103", estado="RATIFICADA")
    cli = como(GESTOR)
    assert [i["id"] for i in cli.get("/bandeja-glosas?entidad=sanitas").json()["items"]] == [a.id]
    # RATIFICADA está cerrada en Mi día: se busca en «Todas».
    assert [
        i["id"] for i in cli.get("/bandeja-glosas?vista=todas&estado=ratificada").json()["items"]
    ] == [c.id]
    assert [i["id"] for i in cli.get("/bandeja-glosas?veredicto=LISTO").json()["items"]] == [b.id]
    assert b.id not in [i["id"] for i in cli.get("/bandeja-glosas?veredicto=SIN").json()["items"]]
    assert cli.get("/bandeja-glosas?veredicto=QUIZAS").status_code == 422


def test_el_servicio_sale_de_los_conceptos_si_la_cabecera_no_lo_tiene(como, db_session):
    g = _glosa(db_session, codigo_glosa=None, cups_servicio=None, servicio_descripcion=None)
    db_session.add_all(
        [
            ConceptoGlosaRecord(
                glosa_id=g.id,
                codigo_glosa="SO0101",
                cups_codigo="890201",
                cups_descripcion="CONSULTA",
                valor_objetado=100000,
            ),
            ConceptoGlosaRecord(
                glosa_id=g.id,
                codigo_glosa="TA0801",
                cups_codigo="903809",
                cups_descripcion="GLUCOSA",
                valor_objetado=50000,
            ),
        ]
    )
    db_session.commit()
    item = como(GESTOR).get("/bandeja-glosas").json()["items"][0]
    assert (item["codigo"], item["cups"], item["servicio"], item["conceptos"]) == (
        "SO0101",
        "890201",
        "CONSULTA",
        2,
    )


def test_traer_la_pagina_no_cuesta_una_consulta_por_glosa(como, db_session):
    def contar(n: int) -> int:
        db_session.query(ConceptoGlosaRecord).delete()
        db_session.query(GlosaRecord).delete()
        db_session.commit()
        for k in range(n):
            g = _glosa(
                db_session,
                factura=f"HUS00009992{k:02d}",
                veredicto_radicar="LISTO",
                dictamen=f"<p>escrito {k}</p>",
            )
            db_session.add(
                ConceptoGlosaRecord(glosa_id=g.id, codigo_glosa="TA0801", valor_objetado=1)
            )
        db_session.commit()
        consultas = []

        def anotar(*_a, **_k):
            consultas.append(1)

        event.listen(db_session.motor_de_prueba, "before_cursor_execute", anotar)
        try:
            assert como(GESTOR).get("/bandeja-glosas?por_pagina=30").status_code == 200
        finally:
            event.remove(db_session.motor_de_prueba, "before_cursor_execute", anotar)
        return len(consultas)

    assert contar(3) == contar(30)


def test_lo_glosado_suma_todo_lo_filtrado_no_solo_la_pagina(como, db_session):
    """La tarjeta «Glosas abiertas» de Inicio (maqueta de Stitch) dice cuántas
    son y cuánto suman: la suma es de todas, aunque la página traiga cinco."""
    for k in range(7):
        _glosa(db_session, factura=f"HUS00009993{k:02d}", valor_objetado=100000 + k)
    _glosa(db_session, factura="HUS0000999399", valor_objetado=5000000, estado="LEVANTADA")
    _glosa(db_session, factura="HUS0000999398", valor_objetado=None)
    d = como(GESTOR).get("/bandeja-glosas?por_pagina=5").json()
    assert len(d["items"]) == 5 and d["total"] == 8
    assert d["valor_total"] == sum(100000 + k for k in range(7))  # sin la cerrada; vacío = 0
    assert como(GESTOR).get("/bandeja-glosas?entidad=nadie").json()["valor_total"] == 0


def test_la_lista_trae_el_nombre_de_la_causal_y_el_primer_motivo_del_no_listo(como, db_session):
    g = _glosa(db_session, codigo_glosa=None, dictamen="<p>escrito</p>")
    db_session.add(
        ConceptoGlosaRecord(
            glosa_id=g.id,
            codigo_glosa="SO0101",
            nombre_glosa="Ausencia del soporte",
            valor_objetado=1,
        )
    )
    veredicto_guardado.guardar(
        g, _Resultado(True, ["No contesta lo que la entidad objeta", "Otro"]), g.dictamen
    )
    listo = _glosa(db_session, factura="HUS0000999104", dictamen="<p>otro</p>")
    veredicto_guardado.guardar(listo, _Resultado(False, []), listo.dictamen)
    db_session.commit()
    items = {i["id"]: i for i in como(GESTOR).get("/bandeja-glosas").json()["items"]}
    assert items[g.id]["nombre_codigo"] == "Ausencia del soporte"
    assert items[g.id]["veredicto_motivo"] == "No contesta lo que la entidad objeta"
    assert items[listo.id]["veredicto"] == "LISTO" and items[listo.id]["veredicto_motivo"] is None
    # Si el escrito cambió, el motivo de antes ya no se muestra como vigente.
    g.dictamen = "<p>escrito editado</p>"
    db_session.commit()
    items = {i["id"]: i for i in como(GESTOR).get("/bandeja-glosas").json()["items"]}
    assert items[g.id]["veredicto"] == "ESCRITO_CAMBIO" and items[g.id]["veredicto_motivo"] is None


def test_lo_glosado_por_entidad_para_las_barras_de_inicio(como, db_session):
    # NUEVA EPS: una abierta con algo aceptado y una levantada con lo recuperado.
    _glosa(db_session, valor_objetado=1000, valor_aceptado=200)
    _glosa(
        db_session,
        factura="HUS0000999105",
        valor_objetado=500,
        valor_recuperado=500,
        estado="LEVANTADA",
    )
    # Una cerrada sin nada anotado: su plata va a «sin anotar», no se reparte.
    _glosa(db_session, factura="HUS0000999106", valor_objetado=300, estado="CONCILIADA")
    _glosa(db_session, factura="HUS0000999107", eps="SANITAS", valor_objetado=4000)
    # De otra gestora: el gestor no la cuenta; coordinación sí.
    _glosa(
        db_session,
        factura="HUS0000999108",
        eps="COOSALUD",
        valor_objetado=9000,
        auditor_email=OTRO["email"],
        gestor_nombre="Gestora Dos",
    )
    d = como(GESTOR).get("/bandeja-glosas/resumen").json()
    assert d["alcance"] == "mias" and d["total_entidades"] == 2
    assert d["entidades_con_abiertas"] == 2
    por = {e["entidad"].upper(): e for e in d["por_entidad"]}
    assert list(por) == ["SANITAS", "NUEVA EPS"]  # de más a menos glosado
    nueva = por["NUEVA EPS"]
    assert (nueva["glosas"], nueva["abiertas"], nueva["glosado"]) == (3, 1, 1800)
    assert (nueva["recuperado"], nueva["aceptado"], nueva["en_disputa"]) == (500, 200, 800)
    assert nueva["sin_anotar"] == 300
    todas = como(COORDINACION).get("/bandeja-glosas/resumen?alcance=todas").json()
    assert todas["total_entidades"] == 3
    assert todas["por_entidad"][0]["entidad"].upper() == "COOSALUD"
    # El gestor no puede pedir «todas».
    assert como(GESTOR).get("/bandeja-glosas/resumen?alcance=todas").json()["alcance"] == "mias"
    solo = como(COORDINACION).get("/bandeja-glosas/resumen?alcance=todas&entidad=sanit")
    assert [e["entidad"].upper() for e in solo.json()["por_entidad"]] == ["SANITAS"]


def test_las_cifras_de_inicio_salen_de_la_misma_regla_de_la_bandeja(como, db_session, monkeypatch):
    """Las tarjetas de Inicio: abiertas, por vencer (con el plazo vivo de
    Vencimientos), listas y no listas. Lo cerrado y lo ajeno no cuenta.

    04-11-2026: las vencidas van aparte, no dentro de «por vencer» (antes el
    plazo vivo no bajaba de 0 y una glosa con 0 días se contaba como vencida)."""
    from datetime import datetime

    monkeypatch.delenv("VENCIMIENTOS_DIAS_CRITICA", raising=False)
    sin_fechas = dict(fecha_recepcion=None, fecha_radicacion_factura=None)
    _glosa(  # vencida: recibida hace años
        db_session, valor_objetado=100, fecha_recepcion=datetime(2020, 1, 2), dias_restantes=0
    )
    _glosa(
        db_session,
        factura="HUS0000999111",
        valor_objetado=200,
        dias_restantes=2,
        veredicto_radicar="LISTO",
        **sin_fechas,
    )
    _glosa(
        db_session,
        factura="HUS0000999112",
        valor_objetado=400,
        dias_restantes=15,
        veredicto_radicar="NO_LISTO",
        **sin_fechas,
    )
    _glosa(  # con tiempo de sobra
        db_session, factura="HUS0000999113", valor_objetado=800, dias_restantes=12, **sin_fechas
    )
    _glosa(
        db_session,
        factura="HUS0000999114",
        valor_objetado=5000,
        dias_restantes=0,
        estado="LEVANTADA",
        veredicto_radicar="LISTO",
        **sin_fechas,
    )
    _glosa(
        db_session,
        factura="HUS0000999115",
        valor_objetado=7000,
        dias_restantes=1,
        auditor_email=OTRO["email"],
        gestor_nombre="Gestora Dos",
        **sin_fechas,
    )
    d = como(GESTOR).get("/bandeja-glosas/resumen").json()
    assert d["abiertas"] == {"glosas": 4, "valor": 1500}
    assert d["por_vencer"] == {
        "glosas": 1,
        "valor": 200,
        "vencidas": 1,
        "valor_vencidas": 100,
        # La tabla del área, la misma de Vencimientos (30-10-2026: una sola
        # regla). Desde el 04-11-2026, a 3 días (PN-24).
        "umbral_dias": 3,
    }
    assert d["listas"] == {"glosas": 1, "valor": 200}
    assert d["no_listas"] == {"glosas": 1, "valor": 400}
    # La tarjeta y la lista dicen lo mismo.
    lista = como(GESTOR).get("/bandeja-glosas").json()
    assert (lista["total"], lista["valor_total"]) == (4, 1500)
    todas = como(COORDINACION).get("/bandeja-glosas/resumen?alcance=todas").json()
    assert todas["abiertas"]["glosas"] == 5 and todas["por_vencer"]["glosas"] == 2
    assert todas["por_vencer"]["vencidas"] == 1


def test_las_ratificadas_para_lo_primero_de_hoy(como, db_session):
    """Inicio, «Lo primero de hoy» (Yesid, 29-10-2026: «que tenga cosas mas
    importantes»): las ratificadas del gestor esperan la mesa. No cuentan
    como abiertas, y la pestaña «Ratificadas» de la bandeja trae las mismas."""
    _glosa(db_session, valor_objetado=300, estado="RATIFICADA")
    _glosa(db_session, factura="HUS0000999121", valor_objetado=500, estado="RATIFICADA")
    _glosa(db_session, factura="HUS0000999122", valor_objetado=900)  # abierta
    _glosa(  # de otro gestor
        db_session,
        factura="HUS0000999123",
        valor_objetado=7000,
        estado="RATIFICADA",
        auditor_email=OTRO["email"],
        gestor_nombre="Gestora Dos",
    )
    d = como(GESTOR).get("/bandeja-glosas/resumen").json()
    assert d["ratificadas"] == {"glosas": 2, "valor": 800}
    assert d["abiertas"]["glosas"] == 1
    lista = como(GESTOR).get("/bandeja-glosas?vista=todas&estado=RATIFICADA").json()
    assert (lista["total"], lista["valor_total"]) == (2, 800)
    todas = como(COORDINACION).get("/bandeja-glosas/resumen?alcance=todas").json()
    assert todas["ratificadas"]["glosas"] == 3


def test_lo_que_vence_primero_va_arriba_aunque_no_tenga_recepcion(como, db_session):
    """El plazo corre desde la recepción y, sin ella, desde la radicación de la
    factura (`dias_restantes_de`): la lista ordena con esa misma fecha."""
    from datetime import datetime

    reciente = _glosa(db_session, fecha_recepcion=datetime(2026, 10, 20))
    vieja_sin_recepcion = _glosa(
        db_session,
        factura="HUS0000999121",
        fecha_recepcion=None,
        fecha_radicacion_factura=datetime(2026, 9, 1),
    )
    ids = [i["id"] for i in como(GESTOR).get("/bandeja-glosas").json()["items"]]
    assert ids.index(vieja_sin_recepcion.id) < ids.index(reciente.id)


# ── La ficha ─────────────────────────────────────────────────────────────


def test_lo_facturado_solo_si_se_leyo(como, db_session):
    sin = _glosa(db_session, factura="HUS0000999101", valor_factura=0)
    con = _glosa(db_session, factura="HUS0000999102", valor_factura=2_000_000)
    f = como(GESTOR).get(f"/bandeja-glosas/{sin.id}").json()
    assert f["valores"]["facturado"] is None, "lo objetado nunca se pinta como facturado"
    assert f["valores"]["objetado"] == 150000 and f["valores"]["en_disputa"] == 150000
    f = como(GESTOR).get(f"/bandeja-glosas/{con.id}").json()
    assert (
        f["valores"]["facturado"] == 2_000_000
        and "factura completa" in f["valores"]["fuente_facturado"]
    )


def test_la_ficha_trae_el_motivo_las_normas_y_la_fecha_con_su_fuente(como, db_session):
    g = _glosa(
        db_session,
        dictamen="<p>LA ESE HUS NO ACEPTA LA GLOSA CON FUNDAMENTO EN EL ARTÍCULO 57 DE LA LEY 1438 DE 2011.</p>",
        fecha_recepcion=ahora_utc(),
    )
    db_session.add(
        ConceptoGlosaRecord(
            glosa_id=g.id,
            codigo_glosa="TA0801",
            observacion_eps="LA TARIFA NO CORRESPONDE AL CONTRATO",
            valor_objetado=150000,
        )
    )
    db_session.commit()
    f = como(GESTOR).get(f"/bandeja-glosas/{g.id}").json()
    assert f["conceptos"][0]["motivo_entidad"] == "LA TARIFA NO CORRESPONDE AL CONTRATO"
    assert any("1438" in n for n in f["escrito"]["normas"])
    assert f["caso"]["fuente_fecha_glosa"] == "fecha de recepción de la glosa"
    assert f["caso"]["paciente"] == "PACIENTE DE PRUEBA" and f["caso"]["paciente_completo"] is True


def test_la_ficha_de_una_glosa_ajena_no_muestra_el_paciente(como, db_session):
    g = _glosa(db_session, auditor_email=OTRO["email"], gestor_nombre="Gestora Dos")
    f = como(GESTOR).get(f"/bandeja-glosas/{g.id}").json()
    assert f["caso"]["paciente"] != "PACIENTE DE PRUEBA" and f["caso"]["paciente_completo"] is False


@pytest.mark.parametrize(
    "datos,esperado",
    [
        (dict(dictamen=None), False),
        (dict(dictamen="<p>GLOSA REQUIERE SOPORTES: PENDIENTE DE ANÁLISIS.</p>"), False),
        (dict(dictamen="<p>LA ESE HUS NO ACEPTA LA GLOSA POR LA TARIFA PACTADA.</p>"), True),
        (dict(dictamen=None, estado="RESPONDIDA"), True),
        (dict(dictamen=None, workflow_state="APROBADA"), True),
    ],
)
def test_la_ficha_dice_si_la_glosa_tiene_respuesta(como, db_session, datos, esperado):
    """PN-69: sin respuesta en el motor (ni escrito ni la marca de respondida),
    «Marcar radicada» pide el motivo. La ficha lo dice con la misma regla del
    motor (`bandeja_glosas.tiene_respuesta`, que prueba test_marcar_radicada)."""
    g = _glosa(db_session, **datos)
    f = como(GESTOR).get(f"/bandeja-glosas/{g.id}").json()
    assert f["caso"]["con_respuesta"] is esperado


def test_la_ficha_que_no_existe(como, db_session):
    oculta = _glosa(db_session, estado="DUPLICADA_OCULTA")
    assert como(GESTOR).get(f"/bandeja-glosas/{oculta.id}").status_code == 404
    assert como(GESTOR).get("/bandeja-glosas/987654").status_code == 404


class _Resultado:
    def __init__(self, bloqueado, motivos=None, faltan=None):
        self.bloqueado_para_radicar = bloqueado
        self.motivos_bloqueo = motivos
        self.faltan_datos = faltan
        self.soportes_citados = None


def test_el_veredicto_de_la_ficha_y_el_escrito_que_cambio(como, db_session):
    g = _glosa(db_session, dictamen="<p>escrito calificado</p>")
    f = como(GESTOR).get(f"/bandeja-glosas/{g.id}").json()
    assert f["veredicto"]["estado"] == "SIN_CALIFICAR"

    veredicto_guardado.guardar(g, _Resultado(True, ["Cita un artículo que no existe"]), g.dictamen)
    db_session.commit()
    f = como(GESTOR).get(f"/bandeja-glosas/{g.id}").json()
    assert f["veredicto"]["estado"] == "NO_LISTO" and f["veredicto"]["motivos"] == [
        "Cita un artículo que no existe"
    ]
    assert como(GESTOR).get("/bandeja-glosas").json()["items"][0]["veredicto"] == "NO_LISTO"

    g.dictamen = "<p>escrito calificado, y después editado a mano</p>"
    db_session.commit()
    f = como(GESTOR).get(f"/bandeja-glosas/{g.id}").json()
    assert (
        f["veredicto"]["estado"] == "ESCRITO_CAMBIO"
        and f["veredicto"]["veredicto_anterior"] == "NO_LISTO"
    )
    assert como(GESTOR).get("/bandeja-glosas").json()["items"][0]["veredicto"] == "ESCRITO_CAMBIO"


# ── Los soportes de Y: y el documento del RIPS ───────────────────────────


class _IndiceFalso:
    def __init__(self, filas, construyendo=False):
        self.filas = filas
        self.construyendo = construyendo

    def lookup(self, factura, auto_rebuild=True):
        assert auto_rebuild is False, (
            "la pantalla no reconstruye el índice mientras el gestor espera"
        )
        return self.filas

    def stats(self):
        return {"construyendo": self.construyendo}


def test_los_soportes_sin_la_ruta_del_disco_y_con_auditoria(
    como, db_session, monkeypatch, tmp_path
):
    from app.services import soportes_autodiscovery_service as sas

    g = _glosa(db_session)
    filas = [
        {
            "nombre_archivo": "EPI_900006037_HUS999101.pdf",
            "tipo": "epicrisis",
            "tipo_codigo": "EPI",
            "ruta": str(tmp_path / "x.pdf"),
            "tamano_kb": 120,
            "mes": "OCTUBRE",
            "anio": 2026,
        }
    ]
    monkeypatch.setattr(sas, "get_indexer", lambda: _IndiceFalso(filas))
    r = como(GESTOR).get(f"/bandeja-glosas/{g.id}/soportes")
    assert r.status_code == 200
    assert r.json()["soportes"][0]["nombre"] == "EPI_900006037_HUS999101.pdf"
    assert "ruta" not in json.dumps(r.json())
    assert db_session.query(AuditLogRecord).filter_by(accion="LISTAR_SOPORTES_FACTURA").count() == 1


def _fila(nombre, tipo, codigo, kb=100, mes="OCTUBRE"):
    return {
        "nombre_archivo": nombre,
        "tipo": tipo,
        "tipo_codigo": codigo,
        "ruta": "/no/se/manda/" + nombre,
        "tamano_kb": kb,
        "mes": mes,
        "anio": 2026,
    }


def test_primero_el_soporte_que_la_glosa_necesita_y_sin_repetidos(como, db_session, monkeypatch):
    """Yesid, 29-10-2026: la ficha «me saco todos pero todos los soportes […]
    solo saca el pdf que se necesita» (PN-05). Lo que cita el escrito va
    primero, con su página; después lo que pide la causal (SO0101 pide la
    epicrisis y la hoja de urgencias); lo demás va al final. El mismo archivo
    dos veces en el índice (dos carpetas) sale una sola vez."""
    from app.services import soportes_autodiscovery_service as sas

    g = _glosa(db_session, codigo_glosa="SO0101", dictamen="<p>escrito</p>")
    db_session.commit()
    resultado = _Resultado(False, [])
    resultado.soportes_citados = {
        "citas": [
            {
                "documento": "LA DESCRIPCIÓN QUIRÚRGICA",
                "hallado": True,
                "archivo": "DQX_900006037_HUS999101.PDF",
                "pagina": 3,
            },
            {"documento": "LA ORDEN MÉDICA", "hallado": False},
        ]
    }
    veredicto_guardado.guardar(g, resultado, g.dictamen)
    db_session.commit()
    filas = [
        _fila("FEV_900006037_HUS999101.pdf", "factura_electronica", "FEV"),
        _fila("FEV_900006037_HUS999101.pdf", "factura_electronica", "FEV", mes="NOVIEMBRE"),
        _fila("HAU_900006037_HUS999101.pdf", "hoja_atencion_urgencias", "HAU"),
        _fila("DQX_900006037_HUS999101.PDF", "descripcion_quirurgica", "DQX"),
        _fila("EPI_900006037_HUS999101.pdf", "epicrisis", "EPI"),
        _fila("EPI_900006037_HUS999101.pdf", "epicrisis", "EPI"),
    ]
    monkeypatch.setattr(sas, "get_indexer", lambda: _IndiceFalso(filas))
    d = como(GESTOR).get(f"/bandeja-glosas/{g.id}/soportes").json()
    nombres = [x["nombre"] for x in d["soportes"]]
    assert nombres == [
        "DQX_900006037_HUS999101.PDF",
        "EPI_900006037_HUS999101.pdf",
        "HAU_900006037_HUS999101.pdf",
        "FEV_900006037_HUS999101.pdf",
    ]
    assert d["repetidos"] == 2
    citado, epi, hau, fev = d["soportes"]
    assert (citado["citado"], citado["pagina"]) == (True, 3)
    assert "cita el escrito" in citado["por_que"]
    assert (epi["exigido"], hau["exigido"], fev["exigido"], fev["citado"]) == (
        True,
        True,
        False,
        False,
    )
    assert "SO0101" in epi["por_que"] and fev["por_que"] is None
    assert d["exige"] == ["la epicrisis", "la hoja de atención de urgencias"]


def test_si_el_escrito_cambio_no_se_usan_las_paginas_de_antes(como, db_session, monkeypatch):
    from app.services import soportes_autodiscovery_service as sas

    g = _glosa(db_session, codigo_glosa="TA0201", dictamen="<p>escrito</p>")
    resultado = _Resultado(False, [])
    resultado.soportes_citados = {
        "citas": [
            {"documento": "X", "hallado": True, "archivo": "EPI_1_HUS999101.pdf", "pagina": 2}
        ]
    }
    veredicto_guardado.guardar(g, resultado, g.dictamen)
    g.dictamen = "<p>escrito editado</p>"
    db_session.commit()
    filas = [
        _fila("EPI_1_HUS999101.pdf", "epicrisis", "EPI"),
        _fila("FEV_1_HUS999101.pdf", "factura_electronica", "FEV"),
    ]
    monkeypatch.setattr(sas, "get_indexer", lambda: _IndiceFalso(filas))
    d = como(GESTOR).get(f"/bandeja-glosas/{g.id}/soportes").json()
    # Sin citas vigentes, manda lo que pide la causal (TA pide la factura).
    assert [x["nombre"] for x in d["soportes"]] == ["FEV_1_HUS999101.pdf", "EPI_1_HUS999101.pdf"]
    assert not any(x["citado"] for x in d["soportes"])


def test_la_lista_filtra_por_causal_y_por_lo_que_vence(como, db_session, monkeypatch):
    """«Vencen en ≤ N días» cuenta igual que la tarjeta de Inicio: la tabla del
    área, como Vencimientos (30-10-2026). N es 3 desde el 04-11-2026 (PN-24)."""
    from datetime import datetime

    monkeypatch.delenv("VENCIMIENTOS_DIAS_CRITICA", raising=False)
    ta = _glosa(db_session, codigo_glosa="TA0201", fecha_recepcion=datetime(2020, 1, 2))
    so = _glosa(
        db_session, factura="HUS0000999141", codigo_glosa=None, fecha_recepcion=datetime.now()
    )
    db_session.add(ConceptoGlosaRecord(glosa_id=so.id, codigo_glosa="SO0101", valor_objetado=1))
    sin_fecha = _glosa(
        db_session,
        factura="HUS0000999142",
        fecha_recepcion=None,
        fecha_radicacion_factura=None,
        dias_restantes=1,
    )
    db_session.commit()
    cli = como(GESTOR)
    assert [i["id"] for i in cli.get("/bandeja-glosas?causal=so").json()["items"]] == [so.id]
    assert ta.id in [i["id"] for i in cli.get("/bandeja-glosas?causal=TA").json()["items"]]
    assert cli.get("/bandeja-glosas?causal=TA0201").status_code == 422
    # 04-11-2026: la recibida en 2020 ya venció; va en «Vencidas», no en
    # «Vencen en ≤ 2 días» (antes el plazo vivo no bajaba de 0 y caían juntas).
    vencen = {i["id"] for i in cli.get("/bandeja-glosas?vence=true").json()["items"]}
    assert vencen == {sin_fecha.id}
    vencidas = {i["id"] for i in cli.get("/bandeja-glosas?vencidas=true").json()["items"]}
    assert vencidas == {ta.id}
    resumen = cli.get("/bandeja-glosas/resumen").json()
    assert resumen["por_vencer"]["glosas"] == len(vencen)
    assert resumen["por_vencer"]["vencidas"] == len(vencidas)


def test_lo_que_esta_en_disputa_en_una_glosa_ya_decidida(como, db_session):
    levantada = _glosa(db_session, estado="LEVANTADA", valor_objetado=1000)
    ratificada = _glosa(
        db_session, factura="HUS0000999151", estado="RATIFICADA", valor_objetado=800
    )
    assert como(GESTOR).get(f"/bandeja-glosas/{levantada.id}").json()["valores"]["en_disputa"] == 0
    assert (
        como(GESTOR).get(f"/bandeja-glosas/{ratificada.id}").json()["valores"]["en_disputa"] == 800
    )


def test_sin_soportes_dice_por_que(como, db_session, monkeypatch):
    from app.services import soportes_autodiscovery_service as sas

    g = _glosa(db_session)
    monkeypatch.setattr(sas, "get_indexer", lambda: _IndiceFalso([], construyendo=True))
    assert "armando" in como(GESTOR).get(f"/bandeja-glosas/{g.id}/soportes").json()["motivo"]
    monkeypatch.setattr(sas, "get_indexer", lambda: _IndiceFalso([]))
    assert (
        "No hay soportes" in como(GESTOR).get(f"/bandeja-glosas/{g.id}/soportes").json()["motivo"]
    )


def _rips(tmp_path, factura="HUS0000999101", documento="1098765432"):
    ruta = tmp_path / f"RIPS_{factura}.json"
    ruta.write_text(
        json.dumps(
            {
                "numFactura": factura,
                "usuarios": [
                    {"tipoDocumentoIdentificacion": "CC", "numDocumentoIdentificacion": documento}
                ],
            }
        ),
        encoding="utf-8",
    )
    return [{"nombre_archivo": ruta.name, "tipo": "rips", "ruta": str(ruta)}]


def test_el_documento_del_paciente_sale_del_rips(como, db_session, monkeypatch, tmp_path):
    from app.services import soportes_autodiscovery_service as sas

    g = _glosa(db_session)
    monkeypatch.setattr(sas, "get_indexer", lambda: _IndiceFalso(_rips(tmp_path)))
    d = como(GESTOR).get(f"/bandeja-glosas/{g.id}/documento").json()
    # Tapado, con los últimos 4 dígitos (Yesid, 30-10-2026; Ley 1581/2012).
    assert d["documento"] == "CC ••••5432" and d["fuente"].startswith("RIPS_")
    assert "1098765432" not in str(d)
    assert db_session.query(AuditLogRecord).filter_by(accion="VER_DOCUMENTO_PACIENTE").count() == 1
    assert como(CONSULTA).get(f"/bandeja-glosas/{g.id}/documento").status_code == 403
    ajena = _glosa(
        db_session,
        factura="HUS0000999101",
        auditor_email=OTRO["email"],
        gestor_nombre="Gestora Dos",
    )
    assert como(GESTOR).get(f"/bandeja-glosas/{ajena.id}/documento").status_code == 403


def test_el_rips_de_otra_factura_no_se_usa(como, db_session, monkeypatch, tmp_path):
    from app.services import soportes_autodiscovery_service as sas

    g = _glosa(db_session)
    monkeypatch.setattr(
        sas, "get_indexer", lambda: _IndiceFalso(_rips(tmp_path, factura="HUS0000555555"))
    )
    d = como(GESTOR).get(f"/bandeja-glosas/{g.id}/documento").json()
    assert d["documento"] is None and "HUS0000555555" in d["problema"]
    monkeypatch.setattr(sas, "get_indexer", lambda: _IndiceFalso([]))
    assert "No hay RIPS" in como(GESTOR).get(f"/bandeja-glosas/{g.id}/documento").json()["problema"]


# ── La respuesta ya enviada (Z:) ─────────────────────────────────────────


def test_la_respuesta_enviada_con_sus_candados(como, db_session, monkeypatch, tmp_path):
    from app.services import respuestas_glosa_enviadas as enviadas

    g = _glosa(db_session)
    archivo = tmp_path / "RGI_HUS999101.pdf"
    archivo.write_bytes(b"%PDF-1.4 prueba")
    monkeypatch.setattr(
        enviadas, "ruta_del_archivo", lambda f, a: archivo if a == "0123456789abcdef" else None
    )
    assert (
        como(GESTOR).get(f"/bandeja-glosas/{g.id}/respuesta-enviada?archivo=../../etc").status_code
        == 422
    )
    assert (
        como(GESTOR)
        .get(f"/bandeja-glosas/{g.id}/respuesta-enviada?archivo=ffffffffffffffff")
        .status_code
        == 404
    )
    r = como(GESTOR).get(f"/bandeja-glosas/{g.id}/respuesta-enviada?archivo=0123456789abcdef")
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    assert (
        db_session.query(AuditLogRecord).filter_by(accion="VER_RESPUESTA_GLOSA_ENVIADA").count()
        == 1
    )
    assert (
        como(CONSULTA)
        .get(f"/bandeja-glosas/{g.id}/respuesta-enviada?archivo=0123456789abcdef")
        .status_code
        == 403
    )


# ── El paciente leído de la factura (punto 2 del 29-10-2026) ─────────────

# La factura del DGH con capa de texto, como en la corrida real del 06-10-2026
# (`tests/test_tools/test_auditar_dev_eps.py`). Datos inventados.
_FEV_TEXTO = [
    "NIT 900.006.037-4",
    "FACTURA ELECTRONICA DE VENTA HUS0000999101",
    "CLIENTE NUEVA EPS",
    "NIT 900156264",
    "Paciente 63000222",
    "CARMEN ROSA VILLAMIZAR DURAN",
    "Tipo Subsidiado",
    "Tipo Doc",
    "Fecha Nac 01/01/1980",
    "CédulaCiudadanía",
    "CODIGO NOMBRE CANTIDAD VALOR",
]


def _fev(tmp_path, renglones=_FEV_TEXTO):
    import fitz

    ruta = tmp_path / "FEV_900006037_HUS0000999101.pdf"
    doc = fitz.open()
    pagina = doc.new_page()
    for i, r in enumerate(renglones):
        pagina.insert_text((50, 60 + 16 * i), r, fontsize=10)
    doc.save(str(ruta))
    doc.close()
    return [{"nombre_archivo": ruta.name, "tipo": "factura_electronica", "ruta": str(ruta)}]


def test_el_paciente_que_no_trae_la_hoja_sale_de_la_factura(
    como, db_session, monkeypatch, tmp_path
):
    """Yesid, 29-10-2026: «el nombre del paciente y el servicio sigue sin
    traerlos». La hoja de recepción deja «N/A»: se lee de la factura (FEV) en
    Y:, se guarda en la glosa y la lista ya lo trae."""
    from app.services import soportes_autodiscovery_service as sas

    g = _glosa(db_session, paciente="N/A")
    monkeypatch.setattr(sas, "get_indexer", lambda: _IndiceFalso(_fev(tmp_path)))
    d = como(GESTOR).get(f"/bandeja-glosas/{g.id}/paciente").json()
    assert d["nombre"] == "CARMEN ROSA VILLAMIZAR DURAN"
    assert d["documentos"] == ["CC ••••0222"] and d["guardado"] is True
    assert d["fuente"] == "FEV_900006037_HUS0000999101.pdf"
    db_session.refresh(g)
    assert g.paciente == "CARMEN ROSA VILLAMIZAR DURAN"
    assert db_session.query(AuditLogRecord).filter_by(accion="VER_PACIENTE_FEV").count() == 1
    assert como(GESTOR).get("/bandeja-glosas?q=VILLAMIZAR").json()["total"] == 1
    # El VIEWER y el gestor de otra glosa no lo piden.
    assert como(CONSULTA).get(f"/bandeja-glosas/{g.id}/paciente").status_code == 403


def test_el_nombre_que_ya_esta_no_se_cambia(como, db_session, monkeypatch, tmp_path):
    from app.services import soportes_autodiscovery_service as sas

    g = _glosa(db_session, paciente="PACIENTE DE PRUEBA")
    monkeypatch.setattr(sas, "get_indexer", lambda: _IndiceFalso(_fev(tmp_path)))
    d = como(GESTOR).get(f"/bandeja-glosas/{g.id}/paciente").json()
    assert d["nombre"] == "PACIENTE DE PRUEBA" and d["guardado"] is False
    db_session.refresh(g)
    assert g.paciente == "PACIENTE DE PRUEBA"


def test_sin_factura_en_y_o_sin_el_nombre_lo_dice(como, db_session, monkeypatch, tmp_path):
    from app.services import soportes_autodiscovery_service as sas

    g = _glosa(db_session, paciente="")
    monkeypatch.setattr(sas, "get_indexer", lambda: _IndiceFalso([]))
    d = como(GESTOR).get(f"/bandeja-glosas/{g.id}/paciente").json()
    assert d["nombre"] is None and "No hay factura" in d["problema"]
    # Una factura sin el bloque del paciente: no se inventa (ni «Tipo Subsidiado»).
    sin_paciente = _fev(tmp_path, ["FACTURA ELECTRONICA DE VENTA", "Tipo Subsidiado"])
    monkeypatch.setattr(sas, "get_indexer", lambda: _IndiceFalso(sin_paciente))
    d = como(GESTOR).get(f"/bandeja-glosas/{g.id}/paciente").json()
    assert d["nombre"] is None and d["guardado"] is False
    db_session.refresh(g)
    assert g.paciente == ""


# ── El servidor de facturación electrónica (Yesid, 03-11-2026) ───────────
# Al ver la bandeja con casi todos los pacientes en «Sin dato — la factura está
# escaneada»: «\\172.16.32.83\factura_electronica_net22 - serian que escaneara
# los rips de esta ruta». En el servidor de radicación está el paquete que se
# radicó (muchas veces escaneado); la factura que expide el hospital, con su
# texto, y el RIPS están en la carpeta de la factura de ese otro servidor.


def _servidor_fe(tmp_path, monkeypatch, periodo="202609", factura="HUS0000999101"):
    """`<raíz>\\<AAAAMM>\\FACTURAS_SALUD\\<factura>`, como en el servidor."""
    from app.services import rips_localizador

    raiz = tmp_path / "factura_electronica_net22"
    carpeta = raiz / periodo / "FACTURAS_SALUD" / factura
    carpeta.mkdir(parents=True)
    monkeypatch.setattr(rips_localizador, "raiz_facturacion_electronica", lambda: str(raiz))
    return carpeta


def test_el_paciente_sale_de_la_factura_del_servidor_de_facturacion(
    como, db_session, monkeypatch, tmp_path
):
    from datetime import datetime

    from app.services import soportes_autodiscovery_service as sas

    _fev(_servidor_fe(tmp_path, monkeypatch))
    radicada = tmp_path / "radicacion"
    radicada.mkdir()
    # La del servidor de radicación es escaneada: sola, no daría el nombre.
    monkeypatch.setattr(sas, "get_indexer", lambda: _IndiceFalso(_fev(radicada, [])))
    # Factura de septiembre, radicada en octubre: se busca hacia atrás.
    g = _glosa(db_session, paciente="N/A", fecha_radicacion_factura=datetime(2026, 10, 2))
    d = como(GESTOR).get(f"/bandeja-glosas/{g.id}/paciente").json()
    assert d["nombre"] == "CARMEN ROSA VILLAMIZAR DURAN" and d["guardado"] is True
    assert d["fuente"] == "FEV_900006037_HUS0000999101.pdf"


def test_sin_la_del_servidor_de_facturacion_dice_por_que(como, db_session, monkeypatch, tmp_path):
    """Si en el servidor de facturación no está, se lee la del de radicación y,
    si esa es escaneada, se dice también por qué no salió de la otra."""
    from app.services import soportes_autodiscovery_service as sas

    _servidor_fe(tmp_path, monkeypatch)
    radicada = tmp_path / "radicacion"
    radicada.mkdir()
    monkeypatch.setattr(sas, "get_indexer", lambda: _IndiceFalso(_fev(radicada, [])))
    g = _glosa(db_session, paciente="N/A", fecha_radicacion_factura=None, fecha_recepcion=None)
    d = como(GESTOR).get(f"/bandeja-glosas/{g.id}/paciente").json()
    assert d["nombre"] is None and "escaneada" in d["problema"]
    assert "no tiene fecha" in d["problema"]


def test_el_documento_sale_del_rips_del_servidor_de_facturacion(
    como, db_session, monkeypatch, tmp_path
):
    from datetime import datetime

    from app.services import soportes_autodiscovery_service as sas

    rips = _servidor_fe(tmp_path, monkeypatch) / "RIPS"
    rips.mkdir()
    _rips(rips)
    monkeypatch.setattr(sas, "get_indexer", lambda: _IndiceFalso([]))
    # Solo con la fecha en que llegó la glosa (dos meses después de la factura).
    g = _glosa(db_session, fecha_radicacion_factura=None, fecha_recepcion=datetime(2026, 11, 20))
    d = como(GESTOR).get(f"/bandeja-glosas/{g.id}/documento").json()
    assert d["documento"] == "CC ••••5432" and d["fuente"] == "RIPS_HUS0000999101.json"


def test_las_carpetas_que_se_miran_salen_de_las_fechas_de_la_glosa():
    from datetime import datetime
    from types import SimpleNamespace

    from app.services.bandeja_glosas import periodos_de_la_glosa

    g = SimpleNamespace(
        fecha_radicacion_factura=datetime(2026, 1, 15), fecha_recepcion=datetime(2026, 3, 2)
    )
    assert periodos_de_la_glosa(g) == ["202601", "202512", "202511", "202602", "202603"]
    assert periodos_de_la_glosa(SimpleNamespace()) == []


def test_el_aviso_del_escrito_que_no_dice_donde_esta_la_prueba(como, db_session):
    """«no es lo mismo decir segun ley se anexa soporte a decir segun el folio
    x de la pagina x el servicio x fue realizado por el doct@r x». En tarifas
    y cobertura no aplica."""
    generico = "<p>SE ANEXA LA HISTORIA CLÍNICA. SE SOLICITA EL LEVANTAMIENTO.</p>"
    con_folio = "<p>SEGÚN LA EPICRISIS, FOLIO 3, EL SERVICIO LO REALIZÓ EL DR. PÉREZ.</p>"
    con_pagina = "<p>LA DESCRIPCIÓN QUIRÚRGICA, PÁGINA 12 DEL ARCHIVO, LO REGISTRA.</p>"
    clinica = _glosa(db_session, codigo_glosa="CL0101", dictamen=generico)
    citada = _glosa(db_session, factura="HUS0000999131", codigo_glosa="SO0101", dictamen=con_folio)
    pagina = _glosa(db_session, factura="HUS0000999132", codigo_glosa="AU0101", dictamen=con_pagina)
    tarifa = _glosa(db_session, factura="HUS0000999133", codigo_glosa="TA0201", dictamen=generico)
    sin_escrito = _glosa(db_session, factura="HUS0000999134", codigo_glosa="CL0101")

    def prueba(g):
        return como(GESTOR).get(f"/bandeja-glosas/{g.id}").json()["escrito"]["prueba"]

    assert prueba(clinica) == {"aplica": True, "cita": False}
    assert prueba(citada) == {"aplica": True, "cita": True}
    assert prueba(pagina) == {"aplica": True, "cita": True}
    assert prueba(tarifa) == {"aplica": False, "cita": None}
    assert prueba(sin_escrito) == {"aplica": False, "cita": None}


# ── La revisión de Yesid del 30-10-2026, punto por punto ─────────────────
# «Revisé la bandeja. Corrige: (1) el documento del paciente va oculto, menos
# los últimos 4 dígitos, en la lista y en la ficha; (2) […] agrega una forma de
# calificar en lote las que ya tienen escrito, sin llamar a la IA, y que «Sin
# calificar» muestre su número; (3) «Vencen en ≤ 3 días» (1.972), las
# «críticas» del Inicio (3151) y Vencimientos (3778) deben salir de una sola
# regla; (4) «El escrito» aparece vacío: muestra el escrito guardado; (5)
# «Código de respuesta: Sin dato»: muéstralo o di dónde se escoge; (6) en la
# lista, el nombre corto de la entidad.»


def test_1_el_documento_del_paciente_sale_tapado_en_la_lista_y_en_la_ficha(como, db_session):
    g = _glosa(db_session, paciente="ANA MATEUS DE DIAZ CC 28203834")
    fila = como(GESTOR).get("/bandeja-glosas").json()["items"][0]
    assert fila["paciente"] == "ANA MATEUS DE DIAZ CC ••••3834"
    caso = como(GESTOR).get(f"/bandeja-glosas/{g.id}").json()["caso"]
    assert caso["paciente"] == "ANA MATEUS DE DIAZ CC ••••3834"
    # La factura y el NIT no son documentos del paciente: no se tapan.
    from app.services.bandeja_glosas import ocultar_documento

    assert ocultar_documento("HUS0000549506 NIT 900.006.037-4") == "HUS0000549506 NIT 900.006.037-4"
    assert ocultar_documento("CC 1.098.765.432") == "CC ••••5432"


def test_2_sin_calificar_muestra_su_numero(como, db_session):
    _glosa(db_session, factura="HUS0000999201", dictamen="<p>Escrito guardado.</p>")
    _glosa(db_session, factura="HUS0000999202")  # sin escrito
    _glosa(
        db_session,
        factura="HUS0000999203",
        dictamen="<p>x</p>",
        veredicto_radicar="LISTO",
        veredicto_huella=veredicto_guardado.huella("<p>x</p>"),
    )
    d = como(GESTOR).get("/bandeja-glosas/resumen").json()
    assert d["sin_calificar"] == {"glosas": 2, "valor": 300000, "con_escrito": 1}


def test_2_calificar_en_lote_sin_ia(como, db_session, monkeypatch):
    """LISTO / NO LISTO con las marcas del escrito y la revisión de citas, sin
    IA. Queda marcado como calificado en lote, y la ficha lo dice."""
    import app.services.citation_verifier as cv

    monkeypatch.setattr(
        cv, "verificar_citas", lambda d, eps=None, **k: {"issues": [], "verificado": True}
    )

    def _no_hay_ia(*a, **k):
        raise AssertionError("calificar en lote no llama a la IA")

    import app.services.glosa_service as gs

    monkeypatch.setattr(gs, "llamar_ia", _no_hay_ia, raising=False)
    limpio = _glosa(db_session, factura="HUS0000999211", dictamen="<p>El escrito defiende.</p>")
    bloqueado = _glosa(
        db_session,
        factura="HUS0000999212",
        dictamen="<p>NO SE IDENTIFICÓ LA ENTIDAD PAGADORA. Escrito.</p>",
    )
    vacio = _glosa(db_session, factura="HUS0000999213", dictamen="<p>&nbsp;</p>")
    sin_escrito = _glosa(db_session, factura="HUS0000999214")
    ajena = _glosa(
        db_session,
        factura="HUS0000999215",
        dictamen="<p>De otra gestora.</p>",
        auditor_email=OTRO["email"],
        gestor_nombre="Gestora Dos",
    )
    assert como(CONSULTA).post("/bandeja-glosas/calificar-sin-ia").status_code == 403
    r = como(GESTOR).post("/bandeja-glosas/calificar-sin-ia")
    assert r.status_code == 200, r.text
    d = r.json()
    assert (d["revisadas"], d["listas"], d["no_listas"], d["sin_calificar"]) == (3, 1, 1, 1)
    assert d["quedan"] == 0 and d["alcance"] == "mias"
    for g in (limpio, bloqueado, vacio, sin_escrito, ajena):
        db_session.refresh(g)
    assert limpio.veredicto_radicar == "LISTO" and limpio.veredicto_origen == "LOTE_SIN_IA"
    assert bloqueado.veredicto_radicar == "NO_LISTO"
    assert vacio.veredicto_radicar is None and sin_escrito.veredicto_radicar is None
    assert ajena.veredicto_radicar is None, "el gestor califica solo lo suyo"
    ficha = como(GESTOR).get(f"/bandeja-glosas/{limpio.id}").json()
    assert ficha["veredicto"]["estado"] == "LISTO"
    assert ficha["veredicto"]["origen"] == "LOTE_SIN_IA"
    auditoria = db_session.query(AuditLogRecord).filter_by(accion="CALIFICAR_SIN_IA").all()
    assert len(auditoria) == 1 and "listas=1" in auditoria[0].detalle
    # La que no se pudo calificar no vuelve a salir: la vuelta siguiente sigue
    # desde donde quedó.
    otra = como(GESTOR).post(f"/bandeja-glosas/calificar-sin-ia?despues_de={d['ultimo_id']}")
    assert otra.json()["revisadas"] == 0


def test_2_sin_la_revision_de_citas_no_se_califica(como, db_session, monkeypatch):
    """Un LISTO adivinado es peor que un «sin calificar»."""
    import app.services.citation_verifier as cv

    monkeypatch.setattr(cv, "verificar_citas", lambda d, eps=None, **k: {"verificado": False})
    g = _glosa(db_session, dictamen="<p>El escrito defiende.</p>")
    d = como(GESTOR).post("/bandeja-glosas/calificar-sin-ia").json()
    assert d["sin_calificar"] == 1 and d["listas"] == 0
    db_session.refresh(g)
    assert g.veredicto_radicar is None


def test_3_vencen_pronto_inicio_y_vencimientos_salen_de_una_sola_regla(
    como, db_session, monkeypatch
):
    """La tabla del área (crítica a 3 días desde el 04-11-2026, PN-24; antes a
    2) y lo que está en juego: también la respondida sin radicar; no la
    radicada en la EPS, ni la resuelta, ni la duplicada oculta."""
    monkeypatch.delenv("VENCIMIENTOS_DIAS_CRITICA", raising=False)
    sin_fechas = dict(fecha_recepcion=None, fecha_radicacion_factura=None)
    _glosa(db_session, factura="HUS0000999221", dias_restantes=0, **sin_fechas)
    _glosa(db_session, factura="HUS0000999222", dias_restantes=3, **sin_fechas)
    _glosa(db_session, factura="HUS0000999223", dias_restantes=4, **sin_fechas)  # no
    _glosa(  # respondida y sin radicar: el plazo sigue corriendo
        db_session,
        factura="HUS0000999224",
        dias_restantes=1,
        workflow_state="RESPONDIDA",
        estado="RESPONDIDA",
        **sin_fechas,
    )
    _glosa(  # ya en el portal de la EPS: el reloj del hospital se detuvo
        db_session,
        factura="HUS0000999225",
        dias_restantes=1,
        workflow_state="RADICADA_EN_EPS",
        **sin_fechas,
    )
    _glosa(db_session, factura="HUS0000999226", dias_restantes=1, estado="LEVANTADA", **sin_fechas)
    _glosa(
        db_session,
        factura="HUS0000999227",
        dias_restantes=1,
        estado="DUPLICADA_OCULTA",
        **sin_fechas,
    )
    from datetime import datetime

    _glosa(  # 04-11-2026: una vencida de verdad, con su fecha de recepción
        db_session, factura="HUS0000999228", fecha_recepcion=datetime(2020, 1, 2)
    )
    resumen = como(COORDINACION).get("/bandeja-glosas/resumen?alcance=todas").json()
    assert resumen["por_vencer"]["glosas"] == 3 and resumen["por_vencer"]["umbral_dias"] == 3
    assert resumen["por_vencer"]["vencidas"] == 1
    lista = como(COORDINACION).get("/bandeja-glosas?alcance=todas&vista=todas&vence=true").json()
    assert lista["total"] == 3
    vencidas = como(COORDINACION).get("/bandeja-glosas?alcance=todas&vista=todas&vencidas=true")
    assert vencidas.json()["total"] == 1
    # Las mismas cifras de Vencimientos, nivel por nivel: lo vencido ya no se
    # suma a las críticas.
    tablero = como(COORDINACION).get("/alertas/vencimientos").json()
    conteos = tablero["conteos"]
    assert (conteos["VENCIDA"], conteos["CRITICA"]) == (1, 3), tablero


def test_4_el_escrito_guardado_se_lee_en_la_ficha(como, db_session):
    from app.models.db import DictamenVersionRecord

    g = _glosa(
        db_session, dictamen="<div><p>Primer párrafo.</p><p>Segundo <b>párrafo</b>.</p></div>"
    )
    escrito = como(GESTOR).get(f"/bandeja-glosas/{g.id}").json()["escrito"]
    assert escrito["parrafos"] == ["Primer párrafo.", "Segundo párrafo ."]
    assert escrito["fuente"] is None
    # La glosa sin escrito guardado: el de la última versión, diciendo cuál.
    vacia = _glosa(db_session, factura="HUS0000999231", dictamen="<p></p>")
    db_session.add(
        DictamenVersionRecord(
            glosa_id=vacia.id, dictamen_html="<p>Versión guardada.</p>", accion="CREAR"
        )
    )
    db_session.commit()
    escrito = como(GESTOR).get(f"/bandeja-glosas/{vacia.id}").json()["escrito"]
    assert escrito["parrafos"] == ["Versión guardada."]
    assert escrito["fuente"].startswith("la versión guardada del")
    # Sin nada guardado en ninguna parte: vacío, sin inventar.
    nada = _glosa(db_session, factura="HUS0000999232")
    escrito = como(GESTOR).get(f"/bandeja-glosas/{nada.id}").json()["escrito"]
    assert escrito["parrafos"] == [] and escrito["html"] == ""


def test_5_el_codigo_de_respuesta_dice_de_donde_sale(como, db_session):
    guardado = _glosa(db_session, codigo_respuesta="RE9502", dictamen="<p>Escrito RE9901.</p>")
    caso = como(GESTOR).get(f"/bandeja-glosas/{guardado.id}").json()["caso"]
    assert caso["codigo_respuesta"] == "RE9502"
    assert caso["codigo_respuesta_fuente"] == "guardado con la glosa"
    assert "extemporánea" in caso["codigo_respuesta_significado"]
    del_escrito = _glosa(
        db_session, factura="HUS0000999241", dictamen="<p>ESTADO: RESPUESTA RE9901</p>"
    )
    caso = como(GESTOR).get(f"/bandeja-glosas/{del_escrito.id}").json()["caso"]
    assert (caso["codigo_respuesta"], caso["codigo_respuesta_fuente"]) == (
        "RE9901",
        "leído del escrito",
    )
    # Un «RE» que no es del manual no se toma por código.
    nada = _glosa(db_session, factura="HUS0000999242", dictamen="<p>Ver RE2284 y RE0000.</p>")
    caso = como(GESTOR).get(f"/bandeja-glosas/{nada.id}").json()["caso"]
    assert caso["codigo_respuesta"] is None and caso["codigo_respuesta_fuente"] is None


def test_6_la_lista_trae_el_nombre_corto_de_la_entidad(como, db_session):
    _glosa(db_session, eps="DIRECCION DE SANIDAD EJERCITO - DISPENSARIO MEDICO BUCARAMANGA")
    fila = como(GESTOR).get("/bandeja-glosas").json()["items"][0]
    assert fila["entidad_corta"] == "DISPENSARIO MEDICO BUCARAMANGA"
    assert fila["entidad"].startswith("DIRECCION DE SANIDAD")


# ── Fase 3 del plan del 03-11-2026: la glosa de muchos conceptos ─────────
# Yesid, 03-11-2026, con la HUS0000569920 (49 conceptos, FAMISANAR): la ficha
# decía «Este escrito no dice dónde está la prueba» sobre el letrero «GLOSA
# REQUIERE SOPORTES — pendiente de análisis con IA», los soportes salían solo
# de la primera causal (CL0101) y cada motivo traía pegados los de los demás
# renglones, que el DGH copia en la columna de cada uno.

_LETRERO = (
    "📄 GLOSA REQUIERE SOPORTES — pendiente de análisis con IA Código: — Motivo: Glosa de "
    "alta cuantía ($4,524,840, >$2M) — regla del coordinador: requiere verificación manual "
    "del gestor con expediente completo antes de radicar respuesta a la EPS. Soportes que el "
    "gestor debe aportar: • Expediente completo del paciente • Factura electrónica de la "
    "atención • Soportes específicos según tipo de glosa • Verificación por parte del gestor "
    "antes de enviar 👉 Acción del gestor: abrí esta glosa, adjuntá los soportes PDF arriba "
    "indicados y volvé a darle 'Re-analizar con IA' para generar el dictamen completo."
)
_CL0701 = (
    "CL0701 AUD EXTRA - AUDITORIA MEDICA, 607 SE GENERA OBJECION MANEJO MEDICAMENTO POR "
    "INDICACION INVIMA.$25900 SO0701 AUD EXTRA - AUDITORIA MEDICA, 607 SE GENERA OBJECION "
    "MANEJO MEDICAMENTO POR INDICACION INVIMA.$25900 CL0701 AUD EXTRA - AUDITORIA MEDICA, 607 "
    "SE GENERA OBJECION MANEJO MEDICAMENTO POR INDICACION INVIMA.$51800 SO0701 AUD EXTRA - "
    "AUDITORIA MEDICA, 607 SE GENERA OBJECION MANEJO MEDICAMENTO POR INDICACION INVIMA.$51800"
)
_CO0601 = (
    "CO0601 SERVICIO SIN COBERTURA FMQ0177-1 JERINGA DESECHABLES 5ML CÓDIGO VALOR UNITARIO "
    "FACTURADO POR IPS$700 CO0601 SERVICIO SIN COBERTURA FMQ0177-1 JERINGA DESECHABLES 5ML "
    "CÓDIGO VALOR UNITARIO FACTURADO POR IPS $ 700$2100"
)


def test_sin_escrito_la_ficha_no_dice_que_falta_la_prueba(como, db_session):
    g = _glosa(db_session, codigo_glosa="CL0101", dictamen=_LETRERO, estado="REQUIERE_SOPORTES")
    f = como(GESTOR).get(f"/bandeja-glosas/{g.id}").json()
    assert f["escrito"]["pendiente"]
    assert not f["escrito"]["prueba"]["aplica"]


def test_con_escrito_no_hay_pendiente(como, db_session):
    g = _glosa(
        db_session, codigo_glosa="CL0101", dictamen="<p>" + "ESE HUS NO ACEPTA. " * 20 + "</p>"
    )
    f = como(GESTOR).get(f"/bandeja-glosas/{g.id}").json()
    assert f["escrito"]["pendiente"] is None


def test_los_soportes_salen_de_todas_las_causales(como, db_session, monkeypatch):
    from app.services import soportes_autodiscovery_service as sas

    g = _glosa(db_session, codigo_glosa="CL0101", dictamen=_LETRERO)
    db_session.add_all(
        [
            ConceptoGlosaRecord(glosa_id=g.id, codigo_glosa="CL0101", valor_objetado=1315200),
            ConceptoGlosaRecord(glosa_id=g.id, codigo_glosa="SO0701", valor_objetado=4000),
            ConceptoGlosaRecord(glosa_id=g.id, codigo_glosa="CO0601", valor_objetado=200),
        ]
    )
    db_session.commit()
    filas = [
        _fila("HEV_900006037_HUS999101.pdf", "historia_clinica", "HEV"),
        _fila("HAM_900006037_HUS999101.pdf", "hoja_administracion_medicamentos", "HAM"),
        _fila("FEV_900006037_HUS999101.pdf", "factura_electronica", "FEV"),
    ]
    monkeypatch.setattr(sas, "get_indexer", lambda: _IndiceFalso(filas))
    d = como(GESTOR).get(f"/bandeja-glosas/{g.id}/soportes").json()
    por_nombre = {s["nombre"]: s for s in d["soportes"]}
    hoja = por_nombre["HAM_900006037_HUS999101.pdf"]
    assert hoja["exigido"] and "SO0701" in hoja["por_que"]
    assert por_nombre["HEV_900006037_HUS999101.pdf"]["exigido"]
    assert not por_nombre["FEV_900006037_HUS999101.pdf"]["exigido"]
    assert [s["nombre"] for s in d["soportes"]][-1] == "FEV_900006037_HUS999101.pdf"


class TestElMotivoDeCadaConcepto:
    def test_el_del_dgh_con_los_renglones_pegados(self):
        from app.services.recepcion_service import observacion_propia

        assert observacion_propia(_CL0701, "CL0701", 51800) == (
            "CL0701 AUD EXTRA - AUDITORIA MEDICA, 607 SE GENERA OBJECION MANEJO MEDICAMENTO "
            "POR INDICACION INVIMA.$51800"
        )
        assert observacion_propia(_CO0601, "CO0601", 2100).endswith("IPS $ 700$2100")
        assert observacion_propia(_CO0601, "CO0601", 700).endswith("POR IPS$700")

    def test_si_no_se_sabe_cual_es_queda_entera(self):
        from app.services.recepcion_service import observacion_propia

        assert observacion_propia(_CL0701, "CL0701", 99999) == _CL0701
        uno = "TA0601 SE OBJETA DIFERENCIA DE $ 4340 DE 1 UNIDAD$4340"
        assert observacion_propia(uno, "TA0601", 4340) == uno

    def test_la_ficha_y_el_texto_de_la_ia_traen_solo_el_suyo(self, como, db_session):
        from app.services.recepcion_service import componer_texto_desde_conceptos

        g = _glosa(db_session, codigo_glosa="CL0701")
        db_session.add(
            ConceptoGlosaRecord(
                glosa_id=g.id, codigo_glosa="CL0701", valor_objetado=51800, observacion_eps=_CL0701
            )
        )
        db_session.commit()
        f = como(GESTOR).get(f"/bandeja-glosas/{g.id}").json()
        assert f["conceptos"][0]["motivo_entidad"].count("$") == 1
        assert componer_texto_desde_conceptos(db_session, g).count("SO0701") == 0


# ── Fase 4 del plan del 03-11-2026: las resoluciones del hospital ─────────
def _resolucion_en(tmp_path, monkeypatch, clave="res100-2026", cual="anexo"):
    from app.services import resoluciones_hus as rh

    monkeypatch.setenv("RESOLUCIONES_HUS_RAIZ", str(tmp_path))
    relativa = dict(next(n for n in rh.CATALOGO if n["clave"] == clave)["archivos"])[cual]
    ruta = tmp_path.joinpath(*relativa.split("\\"))
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(b"%PDF-1.4 anexo 09")
    return ruta


def _glosa_de_tornillos(db_session, **kw):
    from datetime import datetime

    g = _glosa(
        db_session, codigo_glosa="SO0601", fecha_radicacion_factura=datetime(2026, 9, 30), **kw
    )
    db_session.add(
        ConceptoGlosaRecord(
            glosa_id=g.id,
            codigo_glosa="SO0601",
            cups_codigo="FMO00487",
            cups_descripcion="TORNILLO CORTICAL AUTORROSCANTE DE 2.7 MM",
            valor_objetado=87250,
        )
    )
    db_session.commit()
    return g


def test_la_ficha_trae_la_resolucion_de_osteosintesis(como, db_session, monkeypatch, tmp_path):
    """Yesid, 03-11-2026: «en la parte donde dice soporte que necesita la glosa se
    deberian colocar esos soportes… y… el pdf con los valores de estos materiales»."""
    from app.services import soportes_autodiscovery_service as sas

    _resolucion_en(tmp_path, monkeypatch)
    monkeypatch.setattr(sas, "get_indexer", lambda: _IndiceFalso([]))
    g = _glosa_de_tornillos(db_session)
    d = como(GESTOR).get(f"/bandeja-glosas/{g.id}/soportes").json()
    normas = d["normas_del_hospital"]
    assert [n["clave"] for n in normas] == ["res100-2026", "res194-2025"]
    anexo = next(a for a in normas[0]["archivos"] if a["cual"] == "anexo")
    assert anexo["esta"] and anexo["nombre"] == "ANEXO 09 - MATERIAL DE OSTEOSINTESIS.pdf"
    assert "\\\\Prime" not in str(d) and str(tmp_path) not in str(d)


def test_la_resolucion_se_abre_con_sus_candados(como, db_session, monkeypatch, tmp_path):
    _resolucion_en(tmp_path, monkeypatch)
    g = _glosa_de_tornillos(db_session)
    r = como(GESTOR).get(f"/bandeja-glosas/{g.id}/norma?clave=res100-2026&cual=anexo")
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    assert db_session.query(AuditLogRecord).filter_by(accion="VER_RESOLUCION_HUS").count() == 1
    # Una glosa sin material de osteosíntesis no la abre.
    otra = _glosa(db_session, factura="HUS0000999102", codigo_glosa="CL0101")
    assert (
        como(GESTOR)
        .get(f"/bandeja-glosas/{otra.id}/norma?clave=res100-2026&cual=anexo")
        .status_code
        == 404
    )
    # Ni lo que no está en el catálogo.
    assert (
        como(GESTOR).get(f"/bandeja-glosas/{g.id}/norma?clave=res100-2026&cual=otro").status_code
        == 422
    )
    assert (
        como(CONSULTA).get(f"/bandeja-glosas/{g.id}/norma?clave=res100-2026&cual=anexo").status_code
        == 403
    )
