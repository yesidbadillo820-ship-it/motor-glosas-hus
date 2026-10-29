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
    assert d["documento"] == "CC 1098765432" and d["fuente"].startswith("RIPS_")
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
