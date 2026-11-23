"""«Para aprobar» en la Bandeja: el paso 1 del agente de glosas (PN-80, 23-11-2026).

Yesid, 23-11-2026: «la idea es convertir este motor en un agente de código y
auditoria especializado y 100% practico y funcional». Escogió empezar por la
«Auditoría de glosas (Recomendado)».

El piloto automático (`auto_pilot_worker`) ya dejaba borradores: glosas con el
escrito listo que esperan el clic de una persona (`PENDIENTE_APROBACION_HUMANA`).
Solo se veían en el tablero viejo, y cualquiera liberaba los de cualquiera. Desde
el paso 1:
- la Bandeja tiene la pestaña «Para aprobar», con su cifra;
- la ficha dice lo que decidió el piloto (la regla, la confianza, el riesgo y el
  modelo);
- el gestor ve, libera y devuelve solo los suyos, con la regla de «Las mías»
  (PN-70); coordinación, cualquiera.

Y dos huecos que salieron al hacerlo:
- el corte del OCR deja glosas en el mismo estado, pero SIN escrito. «Liberar» las
  dejaba «respondidas» sin una palabra. Ya no: sin escrito no se libera (409), y la
  ficha lo dice;
- «Liberar» ponía la fecha de la decisión de la ENTIDAD (`fecha_decision_eps`), que
  no ha decidido nada, y la glosa salía en «Desde su última visita» como una
  decisión de la entidad, en blanco. Ya no la pone.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_usuario_actual
from app.core.tz import ahora_utc
from app.database import Base, get_db
from app.models.db import AutoPilotBitacoraRecord, GlosaRecord, UsuarioRecord
from app.services import auto_pilot_worker as W

YO = "gestor@prueba.local"
OTRA = "otra@prueba.local"
COORD = "coord@prueba.local"
ESCRITO = "<div>ESE HUS NO ACEPTA LA GLOSA: la tarifa es la del contrato vigente…</div>"


@pytest.fixture
def db():
    eng = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    s = sessionmaker(bind=eng)()
    for i, (correo, nombre, rol) in enumerate(
        [
            (YO, "Gestor De Prueba", "AUDITOR"),
            (OTRA, "OTRA GESTORA DE PRUEBA", "AUDITOR"),
            (COORD, "COORDINACION DE PRUEBA", "COORDINADOR"),
        ],
        start=1,
    ):
        s.add(UsuarioRecord(id=i, email=correo, nombre=nombre, rol=rol, activo=1))
    s.commit()
    yield s
    s.close()
    eng.dispose()


@pytest.fixture
def como(db):
    from app.main import app

    cliente = TestClient(app)

    def _como(correo: str) -> TestClient:
        usuario = db.query(UsuarioRecord).filter(UsuarioRecord.email == correo).one()
        app.dependency_overrides[get_db] = lambda: db
        app.dependency_overrides[get_usuario_actual] = lambda: usuario
        return cliente

    yield _como
    app.dependency_overrides.clear()


def _glosa(db, factura: str, correo: str, **kw) -> int:
    datos = dict(
        eps="NUEVA EPS",
        paciente="PACIENTE DE PRUEBA",
        factura=factura,
        codigo_glosa="TA0801",
        etapa="RESPUESTA",
        valor_objetado=100000,
        valor_aceptado=0,
        estado="PENDIENTE",
        workflow_state=W.ESTADO_CUARENTENA,
        dictamen=ESCRITO,
        modelo_ia="groq/llama-3.3-70b-versatile",
        creado_en=ahora_utc(),
        auditor_email=correo,
    )
    datos.update(kw)
    g = GlosaRecord(**datos)
    db.add(g)
    db.commit()
    return g.id


def _lo_que_decidio(db, glosa_id: int, confianza: float, riesgo: str, regla: str) -> None:
    db.add(
        AutoPilotBitacoraRecord(
            glosa_id=glosa_id,
            decision="CANDIDATA",
            regla_aplicada=regla,
            confianza=confianza,
            riesgo=riesgo,
            soportes_analizados="[]",
            actor="auto-pilot",
            modelo_utilizado="groq/llama-3.3-70b-versatile",
        )
    )
    db.commit()


@pytest.fixture
def glosas(db):
    ids = {
        "mio": _glosa(db, "HUS0000910001", YO, valor_objetado=250000),
        "de_otra": _glosa(db, "HUS0000910002", OTRA, valor_objetado=400000),
        # La detuvo el corte del OCR: sin escrito, con la etiqueta en la nota.
        "mio_ocr": _glosa(
            db,
            "HUS0000910003",
            YO,
            dictamen=None,
            nota_workflow="ERROR_OCR: el OCR se cortó en la página 3 de la epicrisis",
            valor_objetado=50000,
        ),
        # Una glosa mía cualquiera, que no es borrador.
        "mia_abierta": _glosa(db, "HUS0000910004", YO, workflow_state="RADICADA", dictamen=None),
    }
    # Dos decisiones: la ficha muestra la última.
    _lo_que_decidio(db, ids["mio"], 0.81, "MEDIO", "Confianza 81% · riesgo MEDIO")
    _lo_que_decidio(db, ids["mio"], 0.93, "BAJO", "Confianza 93% · valor bajo · riesgo BAJO")
    return ids


def _ids_de_la_lista(cliente: TestClient, consulta: str) -> set[int]:
    r = cliente.get("/bandeja-glosas?" + consulta)
    assert r.status_code == 200, r.text
    return {f["id"] for f in r.json()["items"]}


def _liberadas(db) -> list[AutoPilotBitacoraRecord]:
    return (
        db.query(AutoPilotBitacoraRecord)
        .filter(AutoPilotBitacoraRecord.decision == "LIBERADA_POR_HUMANO")
        .all()
    )


class TestLaPestana:
    def test_trae_solo_los_borradores_del_gestor(self, como, glosas):
        ids = _ids_de_la_lista(como(YO), "alcance=mias&vista=todas&para_aprobar=true")
        assert ids == {glosas["mio"], glosas["mio_ocr"]}

    def test_sin_el_filtro_sale_tambien_lo_demas(self, como, glosas):
        ids = _ids_de_la_lista(como(YO), "alcance=mias&vista=todas")
        assert glosas["mia_abierta"] in ids

    def test_coordinacion_ve_los_de_todos(self, como, glosas):
        ids = _ids_de_la_lista(como(COORD), "alcance=todas&vista=todas&para_aprobar=true")
        assert ids == {glosas["mio"], glosas["de_otra"], glosas["mio_ocr"]}

    def test_la_cifra_es_la_de_la_lista(self, como, glosas):
        r = como(YO).get("/bandeja-glosas/resumen?alcance=mias")
        assert r.status_code == 200, r.text
        assert r.json()["para_aprobar"] == {"glosas": 2, "valor": 300000.0}
        r = como(COORD).get("/bandeja-glosas/resumen?alcance=todas")
        assert r.json()["para_aprobar"] == {"glosas": 3, "valor": 700000.0}

    def test_sin_borradores_la_cifra_es_cero(self, como, db):
        _glosa(db, "HUS0000910009", YO, workflow_state="RADICADA")
        r = como(YO).get("/bandeja-glosas/resumen?alcance=mias")
        assert r.json()["para_aprobar"] == {"glosas": 0, "valor": 0.0}


class TestLaFicha:
    def test_dice_lo_ultimo_que_decidio_el_piloto(self, como, glosas):
        r = como(YO).get(f"/bandeja-glosas/{glosas['mio']}")
        assert r.status_code == 200, r.text
        p = r.json()["piloto"]
        assert p["confianza"] == 0.93
        assert p["riesgo"] == "BAJO"
        assert p["regla"] == "Confianza 93% · valor bajo · riesgo BAJO"
        assert p["modelo"] == "groq/llama-3.3-70b-versatile"
        assert p["cuando"]
        assert p["detenida_por_ocr"] is False
        assert p["se_puede_liberar"] is True

    def test_una_glosa_que_no_es_borrador_no_trae_piloto(self, como, glosas):
        r = como(YO).get(f"/bandeja-glosas/{glosas['mia_abierta']}")
        assert r.json()["piloto"] is None

    def test_la_detenida_por_el_ocr_lo_dice_y_no_inventa_confianza(self, como, glosas):
        p = como(YO).get(f"/bandeja-glosas/{glosas['mio_ocr']}").json()["piloto"]
        assert p["detenida_por_ocr"] is True
        assert p["confianza"] is None and p["regla"] == ""
        assert p["nota"].startswith("ERROR_OCR")
        assert p["se_puede_liberar"] is False

    def test_la_del_ocr_con_el_escrito_de_antes_si_se_libera(self, como, db, glosas):
        """El corte del OCR al volver a analizar una glosa deja el escrito que tenía:
        la ficha lo dice, y se puede liberar (lo revisa una persona)."""
        gid = _glosa(
            db,
            "HUS0000910011",
            YO,
            nota_workflow="ERROR_OCR: se cortó al volver a analizarla",
        )
        p = como(YO).get(f"/bandeja-glosas/{gid}").json()["piloto"]
        assert p["detenida_por_ocr"] is True and p["se_puede_liberar"] is True
        assert como(YO).post(f"/autopilot/liberar/{gid}").status_code == 200

    def test_el_escrito_de_los_conceptos_no_cuenta_para_liberar(self, como, db, glosas):
        """La ficha muestra el escrito de una versión guardada si la glosa no tiene,
        pero se libera el de la glosa: sin ese, no se ofrece «Liberar»."""
        from app.models.db import DictamenVersionRecord

        gid = _glosa(db, "HUS0000910012", YO, dictamen=None)
        db.add(DictamenVersionRecord(glosa_id=gid, dictamen_html=ESCRITO))
        db.commit()
        f = como(YO).get(f"/bandeja-glosas/{gid}").json()
        assert f["escrito"]["parrafos"]  # la ficha sí muestra un escrito
        assert f["piloto"]["se_puede_liberar"] is False
        assert como(YO).post(f"/autopilot/liberar/{gid}").status_code == 409


class TestCadaUnoLoSuyo:
    def test_el_gestor_no_libera_el_de_otra(self, como, db, glosas):
        r = como(YO).post(f"/autopilot/liberar/{glosas['de_otra']}")
        assert r.status_code == 403
        assert "de otra persona" in r.json()["detail"]
        assert db.get(GlosaRecord, glosas["de_otra"]).workflow_state == W.ESTADO_CUARENTENA
        assert _liberadas(db) == []

    def test_el_gestor_no_devuelve_el_de_otra(self, como, db, glosas):
        r = como(YO).post(f"/autopilot/devolver/{glosas['de_otra']}?motivo=no")
        assert r.status_code == 403
        assert db.get(GlosaRecord, glosas["de_otra"]).workflow_state == W.ESTADO_CUARENTENA

    def test_el_gestor_libera_el_suyo_y_queda_a_su_nombre(self, como, db, glosas):
        r = como(YO).post(f"/autopilot/liberar/{glosas['mio']}")
        assert r.status_code == 200, r.text
        assert r.json()["estado"] == "liberada"
        assert db.get(GlosaRecord, glosas["mio"]).workflow_state == "RESPONDIDA"
        assert [f.actor for f in _liberadas(db)] == [YO]

    def test_liberar_no_inventa_una_decision_de_la_entidad(self, como, db, glosas):
        from app.services import desde_la_ultima_visita

        assert como(YO).post(f"/autopilot/liberar/{glosas['mio']}").status_code == 200
        g = db.get(GlosaRecord, glosas["mio"])
        assert g.fecha_decision_eps is None and g.decision_eps is None
        yo = db.query(UsuarioRecord).filter(UsuarioRecord.email == YO).one()
        visita = desde_la_ultima_visita.resumen(db, yo)  # las últimas 24 horas
        assert visita["decisiones_eps"] == []
        assert visita["totales"]["decisiones_eps"] == 0

    def test_coordinacion_libera_el_de_cualquiera(self, como, db, glosas):
        r = como(COORD).post(f"/autopilot/liberar/{glosas['de_otra']}")
        assert r.status_code == 200, r.text
        assert db.get(GlosaRecord, glosas["de_otra"]).workflow_state == "RESPONDIDA"

    def test_la_que_no_existe_sigue_siendo_404(self, como, glosas):
        assert como(YO).post("/autopilot/liberar/999999").status_code == 404
        assert como(YO).post("/autopilot/devolver/999999").status_code == 404

    def test_el_tablero_viejo_tambien_le_muestra_solo_los_suyos(self, como, glosas):
        r = como(YO).get("/autopilot/borradores")
        assert r.status_code == 200, r.text
        assert {b["glosa_id"] for b in r.json()["borradores"]} == {glosas["mio"], glosas["mio_ocr"]}
        r = como(COORD).get("/autopilot/borradores")
        assert {b["glosa_id"] for b in r.json()["borradores"]} == {
            glosas["mio"],
            glosas["de_otra"],
            glosas["mio_ocr"],
        }


class TestSinEscritoNoSeLibera:
    def test_la_detenida_por_el_ocr_no_se_libera(self, como, db, glosas):
        r = como(YO).post(f"/autopilot/liberar/{glosas['mio_ocr']}")
        assert r.status_code == 409
        assert "no tiene escrito" in r.json()["detail"]
        g = db.get(GlosaRecord, glosas["mio_ocr"])
        assert g.workflow_state == W.ESTADO_CUARENTENA
        assert g.nota_workflow.startswith("ERROR_OCR")
        assert _liberadas(db) == []

    def test_coordinacion_tampoco(self, como, db, glosas):
        assert como(COORD).post(f"/autopilot/liberar/{glosas['mio_ocr']}").status_code == 409

    def test_la_detenida_por_el_ocr_si_se_devuelve(self, como, db, glosas):
        r = como(YO).post(f"/autopilot/devolver/{glosas['mio_ocr']}?motivo=se contesta a mano")
        assert r.status_code == 200, r.text
        assert db.get(GlosaRecord, glosas["mio_ocr"]).workflow_state == "RADICADA"

    @pytest.mark.parametrize(
        "dictamen",
        [
            "",
            "   ",
            "Glosa importada desde recepción. Pendiente de análisis por el auditor.",
            "GLOSA REQUIERE SOPORTES — pendiente de análisis con IA",
        ],
    )
    def test_el_letrero_cuenta_como_sin_escrito(self, db, dictamen):
        gid = _glosa(db, "HUS0000910010", YO, dictamen=dictamen)
        assert W.liberar(db, gid, YO) == {"estado": "sin_escrito", "glosa_id": gid}
        assert db.get(GlosaRecord, gid).workflow_state == W.ESTADO_CUARENTENA
