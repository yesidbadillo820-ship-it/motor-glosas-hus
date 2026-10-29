"""El LISTO / NO LISTO queda guardado con la glosa (29-10-2026, paso 3.1 del plan).

Hasta hoy el veredicto del motor solo existía mientras se analizaba. La bitácora
del 06-10 lo dejó escrito: «el motor no guarda si el escrito salió NO LISTO», y
por eso no se pudo usar ni en Mis glosas ni en el tablero. La bandeja de la
página nueva lo necesita en la lista y en la ficha.

Se prueba con el motor de verdad y la IA reemplazada por un texto fijo:
· /analizar guarda el veredicto que le devuelve a la pantalla, con la huella
  del escrito que se guardó;
· «Re-analizar» lo vuelve a calificar;
· si el escrito cambia después por otro camino, el veredicto viejo no se
  muestra como el de hoy;
· guardar el veredicto no cambia el escrito (es un dato, no una red).
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import GlosaRecord, UsuarioRecord
from app.services import veredicto_guardado

FACTURA = "HUS0000999301"
TEXTO = "AU0601 - AUTORIZACION - CUPS 890201 - CONSULTA - Valor objetado: $ 804.000"


@pytest.fixture
def db_session():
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
def client(db_session, monkeypatch):
    from app.api.deps import get_auditor_o_superior, get_usuario_actual
    from app.api.routers import analizar as am
    import app.api.routers.glosas as glosas_mod
    from app.main import app
    from app.services import resultados_analisis as res
    from app.services.glosa_service import GlosaService

    async def _ia(self, system, user, eps="", codigo="", **kw):
        return (
            "<argumento>LA ESE HUS NO ACEPTA LA GLOSA AU0601 PORQUE EL SERVICIO SE PRESTÓ "
            "CON LA AUTORIZACIÓN NÚMERO 123 VIGENTE. SE SOLICITA EL LEVANTAMIENTO TOTAL."
            "</argumento>",
            "prueba/fija",
        )

    async def _sin_cupo():
        return None

    monkeypatch.setattr(GlosaService, "_llamar_ia", _ia)
    usuario = UsuarioRecord(
        id=1, email="gestor@hus.gov.co", nombre="G", rol="SUPER_ADMIN", activo=1
    )
    res._vaciar_para_pruebas()
    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    app.dependency_overrides[get_auditor_o_superior] = lambda: usuario
    app.dependency_overrides[glosas_mod._consumir_cupo_ia] = _sin_cupo
    app.dependency_overrides[am.get_glosa_service] = lambda: GlosaService(
        groq_api_key=None, anthropic_api_key=None
    )
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    res._vaciar_para_pruebas()


def _analizar(client):
    return client.post(
        "/analizar",
        data=dict(
            eps="COOSALUD",
            etapa="RESPUESTA",
            valor_aceptado="0",
            tabla_excel=TEXTO + " - SIN AUTORIZACION",
            numero_factura=FACTURA,
            modo_respuesta="defender",
        ),
    )


def test_analizar_guarda_el_veredicto_que_muestra(client, db_session):
    r = _analizar(client)
    assert r.status_code == 200, r.text[:400]
    d = r.json()
    g = db_session.query(GlosaRecord).filter_by(factura=FACTURA).one()
    db_session.refresh(g)
    assert d.get("bloqueado_para_radicar") is not None, "el análisis tiene que traer su veredicto"
    esperado = (
        veredicto_guardado.NO_LISTO if d["bloqueado_para_radicar"] else veredicto_guardado.LISTO
    )
    assert g.veredicto_radicar == esperado
    assert g.veredicto_huella == veredicto_guardado.huella(g.dictamen)
    leido = veredicto_guardado.leer(g)
    assert leido["estado"] == esperado
    assert leido["motivos"] == (d.get("motivos_bloqueo") or [])


def test_reanalizar_lo_vuelve_a_calificar(client, db_session):
    assert _analizar(client).status_code == 200
    g = db_session.query(GlosaRecord).filter_by(factura=FACTURA).one()
    g.veredicto_radicar = None
    g.veredicto_huella = None
    db_session.commit()
    r = client.post(f"/glosas/{g.id}/reanalizar", json={"tono": "firme"})
    assert r.status_code == 200, r.text[:400]
    db_session.refresh(g)
    assert g.veredicto_radicar in (veredicto_guardado.LISTO, veredicto_guardado.NO_LISTO)
    assert g.veredicto_huella == veredicto_guardado.huella(g.dictamen)


def test_el_escrito_que_cambia_despues_no_hereda_el_veredicto(client, db_session):
    assert _analizar(client).status_code == 200
    g = db_session.query(GlosaRecord).filter_by(factura=FACTURA).one()
    antes = g.veredicto_radicar
    g.dictamen = g.dictamen + "<p>UN PÁRRAFO AGREGADO A MANO</p>"
    db_session.commit()
    leido = veredicto_guardado.leer(g)
    assert leido["estado"] == veredicto_guardado.ESCRITO_CAMBIO
    assert leido["veredicto_anterior"] == antes


class _R:
    bloqueado_para_radicar = False
    motivos_bloqueo = None
    faltan_datos = ["La fecha del servicio"]
    soportes_citados = None


def test_guardar_no_toca_el_escrito_y_la_huella_ignora_espacios():
    g = GlosaRecord(dictamen="<p>EL  ESCRITO</p>\n")
    veredicto_guardado.guardar(g, _R(), g.dictamen)
    assert g.dictamen == "<p>EL  ESCRITO</p>\n"
    assert veredicto_guardado.huella("<p>EL ESCRITO</p>") == g.veredicto_huella
    leido = veredicto_guardado.leer(g)
    assert leido["estado"] == "LISTO" and leido["faltan"] == ["La fecha del servicio"]


def test_sin_veredicto_en_el_resultado_no_se_escribe_nada():
    class _Sin:
        bloqueado_para_radicar = None

    g = GlosaRecord(dictamen="<p>x</p>")
    veredicto_guardado.guardar(g, _Sin(), g.dictamen)
    assert g.veredicto_radicar is None and veredicto_guardado.leer(g)["estado"] == "SIN_CALIFICAR"
