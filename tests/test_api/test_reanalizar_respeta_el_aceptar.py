"""Re-analizar una glosa de Mis glosas respeta el «Aceptar» (MP-08, 19-10-2026).

Yesid: «P-79 - debe respectar». Antes POST /glosas/{id}/reanalizar recibía solo
el tono, rehacía siempre una DEFENSA y no tocaba el valor aceptado, el estado
ni el código guardados. Ahora recibe el modo y el valor, y la plata sale con
la MISMA regla que /analizar (`_plata_del_escrito`).

Lo que no se adivina (se niega con un mensaje claro):
- aceptar en bloque una glosa con varios conceptos;
- una «Aceptar parcial» sin valor, o con un valor igual o mayor al objetado;
- cambiar lo aceptado de una glosa que ya tiene nota crédito.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_utc
from app.database import Base, get_db
from app.models.db import AuditLogRecord, ConceptoGlosaRecord, GlosaRecord, UsuarioRecord
from app.models.schemas import GlosaResult

OBJETADO = 804_000.0


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


@pytest.fixture
def glosa(db_session):
    g = GlosaRecord(
        eps="COOSALUD",
        codigo_glosa="AU0601",
        valor_objetado=OBJETADO,
        valor_aceptado=0,
        etapa="RESPUESTA",
        estado="RESPONDIDA",
        dictamen="<div>defensa v1</div>",
        texto_glosa_original="AU0601 - SERVICIO SIN AUTORIZACION - VALOR OBJETADO $ 804.000",
        factura="HUS0000538275",
        creado_en=ahora_utc(),
    )
    db_session.add(g)
    db_session.commit()
    db_session.refresh(g)
    return g


@pytest.fixture
def motor():
    """Lo que recibe el motor y lo que devuelve, para mirarlo en cada prueba."""
    return SimpleNamespace(recibido=None, dictamen="<div>DEFENSA DEL MOTOR</div>")


@pytest.fixture
def client(db_session, motor):
    from app.api.deps import get_auditor_o_superior, get_usuario_actual
    from app.main import app
    import app.api.routers.glosas as glosas_mod

    usuario = UsuarioRecord(id=1, email="gestor@hus.gov.co", nombre="G", rol="AUDITOR", activo=1)
    original = glosas_mod.GlosaService

    class _Motor:
        def __init__(self, **kw):
            pass

        async def analizar(self, glosa_input, contexto_pdf, contratos, **kw):
            motor.recibido = glosa_input
            return GlosaResult(
                tipo="RESPUESTA RE9901",
                resumen="ok",
                dictamen=motor.dictamen,
                codigo_glosa="AU0601",
                valor_objetado="$ 804.000",
                paciente="N/A",
                mensaje_tiempo="EN TÉRMINOS",
                color_tiempo="green",
                score=80.0,
                dias_restantes=10,
                modelo_ia="prueba/motor",
            )

    glosas_mod.GlosaService = _Motor
    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    app.dependency_overrides[get_auditor_o_superior] = lambda: usuario
    with TestClient(app) as c:
        yield c
    glosas_mod.GlosaService = original
    app.dependency_overrides.clear()


def _reanalizar(client, glosa, **cuerpo):
    return client.post(f"/glosas/{glosa.id}/reanalizar", json={"tono": "conciliador", **cuerpo})


class TestRespetaLoQueSeMarca:
    def test_aceptar_100_guarda_lo_que_dice_el_papel(self, client, glosa, db_session, motor):
        motor.dictamen = "<div>ESE HUS ACEPTA LA GLOSA AU0601 POR $804.000</div>"
        r = _reanalizar(client, glosa, modo_respuesta="aceptar_total")
        assert r.status_code == 200, r.text
        assert motor.recibido.modo_respuesta == "aceptar_total"
        db_session.refresh(glosa)
        assert glosa.valor_aceptado == OBJETADO
        assert glosa.estado == "ACEPTADA"
        assert glosa.codigo_respuesta == "RE9702"
        # El papel es el de la plantilla del motor (28-09), no una defensa.
        assert "ACEPTA" in glosa.dictamen

    def test_aceptar_una_parte(self, client, glosa, db_session, motor):
        r = _reanalizar(
            client, glosa, modo_respuesta="aceptar_parcial", valor_aceptado_parcial=200_000
        )
        assert r.status_code == 200, r.text
        assert motor.recibido.valor_aceptado_parcial == 200_000
        db_session.refresh(glosa)
        assert glosa.valor_aceptado == 200_000
        assert glosa.estado == "PARCIALMENTE_ACEPTADA"
        assert glosa.codigo_respuesta == "RE9801"

    def test_el_valor_aceptado_de_la_pastilla(self, client, glosa, db_session):
        """«Valor aceptado» igual al objetado es una aceptación total, como en /analizar."""
        r = _reanalizar(client, glosa, modo_respuesta="defender", valor_aceptado="804.000")
        assert r.status_code == 200, r.text
        db_session.refresh(glosa)
        assert glosa.valor_aceptado == OBJETADO
        assert glosa.estado == "ACEPTADA"
        assert "DEFENSA DEL MOTOR" not in glosa.dictamen, "el papel tiene que ser de aceptación"

    def test_sin_nada_sigue_siendo_una_defensa(self, client, glosa, db_session):
        r = client.post(f"/glosas/{glosa.id}/reanalizar", json={})
        assert r.status_code == 200, r.text
        db_session.refresh(glosa)
        assert glosa.valor_aceptado == 0
        assert glosa.estado == "RESPONDIDA"
        assert glosa.codigo_respuesta == "RE9901"
        assert "DEFENSA DEL MOTOR" in glosa.dictamen

    def test_volver_a_defender_una_aceptada(self, client, glosa, db_session):
        glosa.valor_aceptado = OBJETADO
        glosa.estado = "ACEPTADA"
        db_session.commit()
        r = _reanalizar(client, glosa, modo_respuesta="defender", valor_aceptado="0")
        assert r.status_code == 200, r.text
        db_session.refresh(glosa)
        assert glosa.valor_aceptado == 0
        assert glosa.estado == "RESPONDIDA"

    def test_queda_en_el_registro_de_auditoria(self, client, glosa, db_session):
        _reanalizar(client, glosa, modo_respuesta="aceptar_total")
        fila = (
            db_session.query(AuditLogRecord)
            .filter(AuditLogRecord.accion == "REANALIZAR_GLOSA")
            .order_by(AuditLogRecord.id.desc())
            .first()
        )
        assert fila.campo == "valor_aceptado"
        assert float(fila.valor_anterior) == 0
        assert float(fila.valor_nuevo) == OBJETADO

    def test_un_veredicto_de_la_eps_no_se_pisa(self, client, glosa, db_session):
        glosa.estado = "LEVANTADA"
        glosa.decision_eps = "LEVANTADA"
        db_session.commit()
        # Rehacer el papel con lo guardado, sí; el estado se queda.
        r = client.post(f"/glosas/{glosa.id}/reanalizar", json={})
        assert r.status_code == 200, r.text
        db_session.refresh(glosa)
        assert glosa.estado == "LEVANTADA"
        # Aceptar plata contra el veredicto, no.
        r = _reanalizar(client, glosa, modo_respuesta="aceptar_total")
        assert r.status_code == 422
        assert "LEVANTADA" in r.json()["detail"]
        db_session.refresh(glosa)
        assert glosa.valor_aceptado == 0


class TestLoQueNoSeAdivina:
    @pytest.mark.parametrize("parcial", [None, 0, OBJETADO, OBJETADO + 1])
    def test_la_parcial_tiene_que_cuadrar(self, client, glosa, parcial):
        r = _reanalizar(
            client, glosa, modo_respuesta="aceptar_parcial", valor_aceptado_parcial=parcial
        )
        assert r.status_code == 422

    def test_varios_conceptos_no_se_aceptan_en_bloque(self, client, glosa, db_session):
        for i, cod in enumerate(["AU0601", "TA0201"]):
            db_session.add(
                ConceptoGlosaRecord(glosa_id=glosa.id, codigo_glosa=cod, factura=glosa.factura)
            )
        db_session.commit()
        r = _reanalizar(client, glosa, modo_respuesta="aceptar_total")
        assert r.status_code == 422
        assert "conceptos" in r.json()["detail"]
        db_session.refresh(glosa)
        assert glosa.valor_aceptado == 0, "no se toca nada si se niega"

    def test_con_varios_conceptos_la_defensa_sigue(self, client, glosa, db_session):
        for cod in ["AU0601", "TA0201"]:
            db_session.add(
                ConceptoGlosaRecord(glosa_id=glosa.id, codigo_glosa=cod, factura=glosa.factura)
            )
        db_session.commit()
        assert client.post(f"/glosas/{glosa.id}/reanalizar", json={}).status_code == 200

    def test_con_nota_credito_no_se_cambia_lo_aceptado(self, client, glosa, db_session):
        glosa.valor_aceptado = 100_000
        glosa.numero_nota_credito = "NC-77"
        db_session.commit()
        r = _reanalizar(client, glosa, modo_respuesta="aceptar_total")
        assert r.status_code == 422
        assert "NC-77" in r.json()["detail"]
        # Re-analizar sin cambiar lo aceptado sí se puede.
        assert client.post(f"/glosas/{glosa.id}/reanalizar", json={}).status_code == 200


class TestAnalizarAceptarTotal:
    """El mismo arreglo vale para /analizar: «✓ Aceptar 100 %» dejaba la fila con
    «aceptado $0» y RE9702 aunque el papel aceptara $804.000."""

    def test_la_base_dice_lo_mismo_que_el_papel(self):
        from app.api.routers.analizar import _plata_del_escrito

        resultado = SimpleNamespace(
            valor_objetado="$ 804.000",
            dictamen="<div>ESE HUS ACEPTA LA GLOSA POR $804.000</div>",
            codigo_glosa="AU0601",
            tipo="RESPUESTA RE9702",
        )
        data = SimpleNamespace(modo_respuesta="aceptar_total", valor_aceptado_parcial=0)
        plata = _plata_del_escrito(
            resultado,
            data,
            eps="COOSALUD",
            valor_aceptado="0",
            tabla_excel="AU0601 $ 804.000",
            contexto_pdf="",
            req_id="prueba",
            con_banner_tarifa=False,
        )
        assert plata["val_ac"] == OBJETADO
        assert plata["estado"] == "ACEPTADA"
        assert plata["dictamen_final"] == resultado.dictamen, "se queda el papel del motor"

    def test_defender_sin_valor_no_cambia(self):
        from app.api.routers.analizar import _plata_del_escrito

        resultado = SimpleNamespace(
            valor_objetado="$ 804.000", dictamen="<div>defensa</div>", tipo="RESPUESTA RE9901"
        )
        data = SimpleNamespace(modo_respuesta="defender", valor_aceptado_parcial=0)
        plata = _plata_del_escrito(
            resultado,
            data,
            eps="X",
            valor_aceptado="0",
            tabla_excel="",
            contexto_pdf="",
            req_id="p",
            con_banner_tarifa=False,
        )
        assert plata["val_ac"] == 0 and plata["estado"] == "RADICADA"
        assert plata["dictamen_final"] == "<div>defensa</div>"
