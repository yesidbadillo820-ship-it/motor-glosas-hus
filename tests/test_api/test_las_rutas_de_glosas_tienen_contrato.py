"""Las rutas de glosas más usadas tienen contrato de respuesta (Fase 5, 08-12-2026).

La auditoría del 07-12-2026 (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, plan, Fase 5) pidió
«añadir response_model a las rutas de glosas más usadas». La Bandeja ya lo tenía en sus
once rutas de datos, menos una: «respuestas enviadas». Y de las rutas por glosa que más
llama la página de siempre, tres no tenían: «Refinar», «Corregir a mano» (leer el escrito)
y la nota crédito.

Un contrato de respuesta tiene un riesgo: si declara menos llaves de las que manda el
servicio, FastAPI bota las demás sin avisar, y la pantalla deja de recibirlas. Aquí se
cuida que cada ruta conteste exactamente lo mismo que antes, llave por llave, con los
datos de verdad de cada caso.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_utc
from app.database import Base, get_db
from app.models.db import GlosaRecord, UsuarioRecord

DICTAMEN = (
    "<div><p><b>RESPUESTA A LA GLOSA</b></p>"
    "<p>ESE HUS NO ACEPTA LA GLOSA. El servicio se prestó como consta en la historia "
    "clínica y en los soportes que se adjuntan a la cuenta, con la tarifa pactada.</p></div>"
)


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
def client(db_session):
    from app.api.deps import get_usuario_actual
    from app.api.routers import glosas as glosas_router
    from app.main import app

    usuario = UsuarioRecord(id=1, email="auditor@hus.com", rol="AUDITOR", activo=1)
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    app.dependency_overrides[glosas_router._consumir_cupo_ia] = lambda: None
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def _glosa(db, **campos) -> GlosaRecord:
    base = dict(
        eps="EPS DE PRUEBA",
        paciente="X",
        codigo_glosa="TA0201",
        factura="HUS0000000001",
        valor_objetado=100_000,
        etapa="RESPUESTA",
        estado="RADICADA",
        creado_en=ahora_utc(),
    )
    base.update(campos)
    g = GlosaRecord(**base)
    db.add(g)
    db.commit()
    db.refresh(g)
    return g


def _ruta(metodo: str, camino: str):
    from fastapi.routing import APIRoute

    from app.main import app

    for r in app.routes:
        if isinstance(r, APIRoute) and r.path == camino and metodo in r.methods:
            return r
    raise AssertionError(f"no está la ruta {metodo} {camino}")


def test_las_cuatro_rutas_declaran_su_contrato():
    from app.api.routers import bandeja_glosas as bandeja
    from app.api.routers import glosas

    esperado = {
        ("GET", "/bandeja-glosas/{glosa_id:int}/respuestas-enviadas"): (
            bandeja.RespuestasEnviadasOut
        ),
        ("POST", "/glosas/{glosa_id}/refinar"): glosas.RefinarOut,
        ("GET", "/glosas/{glosa_id}/escrito-a-mano"): glosas.EscritoAManoOut,
        ("GET", "/glosas/{glosa_id}/nota-credito"): glosas.NotaCreditoOut,
    }
    for (metodo, camino), modelo in esperado.items():
        assert _ruta(metodo, camino).response_model is modelo, (metodo, camino)


def test_la_nota_credito_contesta_lo_mismo(client, db_session):
    from datetime import datetime, timezone

    g = _glosa(
        db_session,
        numero_nota_credito="NC-0001",
        fecha_nota_credito=datetime(2026, 12, 1, tzinfo=timezone.utc),
        valor_nota_credito=25_000.5,
        nota_credito_observacion="aceptada en parte",
    )
    r = client.get(f"/glosas/{g.id}/nota-credito")
    assert r.status_code == 200, r.text
    assert r.json() == {
        "glosa_id": g.id,
        "numero_nota_credito": "NC-0001",
        "fecha_nota_credito": g.fecha_nota_credito.isoformat(),
        "valor_nota_credito": 25_000.5,
        "observacion": "aceptada en parte",
    }
    vacia = _glosa(db_session)
    assert client.get(f"/glosas/{vacia.id}/nota-credito").json() == {
        "glosa_id": vacia.id,
        "numero_nota_credito": None,
        "fecha_nota_credito": None,
        "valor_nota_credito": 0.0,
        "observacion": None,
    }


def test_corregir_a_mano_contesta_lo_mismo(client, db_session):
    con = _glosa(db_session, dictamen=DICTAMEN)
    d = client.get(f"/glosas/{con.id}/escrito-a-mano").json()
    assert set(d) == {"glosa_id", "texto", "se_puede_corregir", "escritos", "normas"}
    assert d["glosa_id"] == con.id
    assert isinstance(d["texto"], str) and isinstance(d["escritos"], int)
    sin = _glosa(db_session, dictamen="")
    assert client.get(f"/glosas/{sin.id}/escrito-a-mano").json() == {
        "glosa_id": sin.id,
        "texto": "",
        "se_puede_corregir": False,
        "escritos": 0,
        "normas": None,
    }


@pytest.mark.parametrize(
    "contestado",
    [
        {
            "estado": "CON_RESPUESTA",
            "cuantos": 2,
            "propios": 1,
            "archivos": [
                {
                    "id": "0123456789abcdef",
                    "nombre": "GI-33-5738-2026 HUS0000000001.pdf",
                    "kb": 120,
                    "mes": "NOVIEMBRE",
                    "anio": 2026,
                    "entidad": "EPS DE PRUEBA",
                    "consecutivo": "GI-33-5738-2026",
                    "por": "factura",
                },
                {
                    "id": "fedcba9876543210",
                    "nombre": "OFICIO GENERAL.pdf",
                    "kb": 40.5,
                    "mes": "",
                    "anio": "",
                    "entidad": "",
                    "consecutivo": "GI-33-5738-2026",
                    "por": "consecutivo",
                    "una_llave_nueva": "también llega",
                },
            ],
            "consecutivos": ["GI-33-5738-2026"],
            "indice_de": 1765200000.25,
            "detalle": "",
        },
        {
            "estado": "SIN_RESPUESTA",
            "cuantos": 0,
            "archivos": [],
            "consecutivos": [],
            "indice_de": None,
            "detalle": "En las carpetas de las respuestas enviadas no hay nada de esta factura.",
        },
    ],
    ids=["con-respuesta", "sin-respuesta"],
)
def test_respuestas_enviadas_contesta_lo_mismo_que_el_servicio(
    client, db_session, monkeypatch, contestado
):
    from app.services import respuestas_glosa_enviadas

    g = _glosa(db_session)
    monkeypatch.setattr(respuestas_glosa_enviadas, "de_la_factura", lambda factura: contestado)
    r = client.get(f"/bandeja-glosas/{g.id}/respuestas-enviadas")
    assert r.status_code == 200, r.text
    assert r.json() == contestado, "ni una llave de más ni una de menos"


def test_respuestas_enviadas_sin_factura(client, db_session):
    # Sin factura, la ruta contesta tres llaves (sin `cuantos` ni `consecutivos`): el
    # contrato no le agrega las demás con su valor por defecto.
    g = _glosa(db_session, factura="")
    assert client.get(f"/bandeja-glosas/{g.id}/respuestas-enviadas").json() == {
        "estado": "SIN_RESPUESTA",
        "archivos": [],
        "detalle": "La glosa no tiene factura.",
    }


def test_refinar_contesta_lo_mismo_que_antes(client, db_session, monkeypatch):
    """Lo que devuelve la función de la ruta (lo de siempre) y lo que llega por la red
    (con el contrato) son lo mismo."""
    import asyncio

    from starlette.requests import Request

    from app.api.routers import glosas as glosas_router
    from app.services.glosa_service import GlosaService

    async def _refinado(self, dictamen_actual_html, mensaje_usuario, eps="", codigo=""):
        return "ESE HUS NO ACEPTA LA GLOSA. ARGUMENTO REFINADO: más corto y con la norma."

    monkeypatch.setattr(GlosaService, "refinar_dictamen", _refinado)
    g = _glosa(db_session, dictamen=DICTAMEN)

    por_la_red = client.post(
        f"/glosas/{g.id}/refinar", json={"mensaje": "más corto", "guardar": False}
    )
    assert por_la_red.status_code == 200, por_la_red.text

    peticion = Request(
        {
            "type": "http",
            "method": "POST",
            "path": f"/glosas/{g.id}/refinar",
            "headers": [],
            "client": ("127.0.0.1", 0),
            "query_string": b"",
        }
    )
    directo = asyncio.run(
        glosas_router.refinar_dictamen_endpoint(
            request=peticion,
            glosa_id=g.id,
            data=glosas_router.RefinarRequest(mensaje="más corto", guardar=False),
            db=db_session,
            current_user=UsuarioRecord(id=1, email="auditor@hus.com", rol="AUDITOR", activo=1),
            _cupo_ia=None,
        )
    )
    assert por_la_red.json() == directo
    assert {"bloqueado_para_radicar", "verificacion_citas", "veredicto_origen"} <= set(directo)


def test_los_contratos_salen_en_la_documentacion_de_la_api():
    """La documentación de la API está apagada en el motor (`docs_publicos`); se lee
    directo de la aplicación."""
    from app.main import app

    esquemas = app.openapi()["components"]["schemas"]
    for nombre in ("RespuestasEnviadasOut", "RefinarOut", "EscritoAManoOut", "NotaCreditoOut"):
        assert nombre in esquemas, nombre
