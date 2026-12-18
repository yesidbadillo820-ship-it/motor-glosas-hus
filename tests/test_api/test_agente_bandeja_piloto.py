"""Rutas del piloto del agente de bandeja: siempre por detrás y con alcance correcto.

Usan una base SQLite en disco, como el motor de verdad: el trabajo por detrás
corre en otro hilo y abre su propia sesión.
"""

from __future__ import annotations

import asyncio
import time
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from jose import jwt
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.database import Base, get_db, registrar_pragmas_sqlite
from app.main import app
from app.models.db import GlosaRecord, UsuarioRecord
from app.models.schemas import GlosaResult
from app.services import por_detras as registro
from app.services.auto_pilot_worker import ESTADO_CUARENTENA

CORREO = "auditor@hus.gov.co"
OTRO = "otro@hus.gov.co"
AUDITOR = "auditor.simple@hus.gov.co"
DEMORA_IA = 0.7


def _token(correo: str) -> dict:
    cfg = get_settings()
    return {
        "Authorization": "Bearer "
        + jwt.encode({"sub": correo}, cfg.secret_key, algorithm=cfg.algorithm)
    }


AUTH = _token(CORREO)
AUTH_AUDITOR = _token(AUDITOR)


def _crear_glosa(Sesion, **kw) -> int:
    campos = dict(
        eps="ENTIDAD FICTICIA",
        factura="HUS000123456",
        codigo_glosa="TA0201",
        valor_objetado=168_563,
        valor_aceptado=0,
        etapa="RESPUESTA A GLOSA",
        estado="RADICADA",
        workflow_state="RADICADA",
        dictamen=None,
        texto_glosa_original="TA0201 — diferencia tarifa CUPS 890750 valor $168.563",
        auditor_email=CORREO,
        gestor_nombre="Auditor de prueba",
        fecha_recepcion=datetime(2026, 1, 2, tzinfo=timezone.utc),
        creado_en=datetime(2026, 1, 2, tzinfo=timezone.utc),
    )
    campos.update(kw)
    s = Sesion()
    g = GlosaRecord(**campos)
    s.add(g)
    s.commit()
    gid = g.id
    s.close()
    return gid


def _leer_glosa(Sesion, gid: int) -> GlosaRecord:
    s = Sesion()
    try:
        g = s.get(GlosaRecord, gid)
        s.expunge(g)
        return g
    finally:
        s.close()


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    eng = create_engine(
        f"sqlite:///{tmp_path / 'motor.db'}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )
    registrar_pragmas_sqlite(eng)
    Base.metadata.create_all(eng)
    Sesion = sessionmaker(bind=eng)

    s = Sesion()
    s.add_all(
        [
            UsuarioRecord(
                email=CORREO,
                nombre="Auditor de prueba",
                rol="COORDINADOR",
                activo=1,
                must_change_password=0,
            ),
            UsuarioRecord(
                email=OTRO,
                nombre="Otra persona",
                rol="COORDINADOR",
                activo=1,
                must_change_password=0,
            ),
            UsuarioRecord(
                email=AUDITOR,
                nombre="Auditor simple",
                rol="AUDITOR",
                activo=1,
                must_change_password=0,
            ),
        ]
    )
    s.commit()
    s.close()

    import app.api.routers.glosas as glosas_mod
    from app.api.routers import agente_bandeja as router_mod

    class _MockService:
        def __init__(self, **kw):
            pass

        async def analizar(self, glosa_input, contexto_pdf, contratos, **kw):
            await asyncio.sleep(DEMORA_IA)
            return GlosaResult(
                tipo="RESPUESTA RE9901",
                resumen="Análisis de prueba",
                dictamen="<p>"
                + "ESE HUS NO ACEPTA LA GLOSA Y SUSTENTA SU RESPUESTA. " * 8
                + "</p>",
                codigo_glosa="TA0201",
                valor_objetado="$ 168.563",
                paciente="N/A",
                mensaje_tiempo="EN TÉRMINOS",
                color_tiempo="green",
                score=88.0,
                dias_restantes=10,
                modelo_ia="mock/agente-bandeja",
                bloqueado_para_radicar=False,
                motivos_bloqueo=[],
                faltan_datos=[],
            )

    monkeypatch.setattr(glosas_mod, "GlosaService", _MockService)
    # 17-12-2026 (A3): el agente solo llama a la IA con el índice de soportes listo y con
    # algún soporte de la factura. Aquí no hay servidor de soportes: el índice se da por
    # listo, con dos, para probar la ruta por detrás con el análisis real del motor.
    from app.services.agente import orquestador

    monkeypatch.setattr(
        orquestador,
        "revisar_soportes",
        lambda _db, _g: {
            "estado": "listo",
            "total": 2,
            "exigidos": 1,
            "citados": 0,
            "exige": [],
            "tipos": ["historia_clinica", "rips"],
            "construyendo": False,
            "motivo": None,
            "sin_servidor": None,
        },
    )

    def _db():
        d = Sesion()
        try:
            yield d
        finally:
            d.close()

    registro.reiniciar_para_pruebas()
    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[router_mod.consumir_cupo_ia] = lambda: None
    try:
        with TestClient(app) as cliente:
            yield SimpleNamespace(cliente=cliente, Sesion=Sesion)
    finally:
        app.dependency_overrides.clear()
        registro.reiniciar_para_pruebas()
        eng.dispose()


def _esperar(cliente, trabajo_id: str, headers=None, tope: float = 30.0) -> dict:
    headers = headers or AUTH
    fin = time.monotonic() + tope
    while time.monotonic() < fin:
        e = cliente.get(f"/por-detras/{trabajo_id}", headers=headers)
        assert e.status_code == 200, e.text
        if e.json()["estado"] == "listo":
            return e.json()
        time.sleep(0.05)
    raise AssertionError("el trabajo por detrás no terminó")


def _resultado(cliente, trabajo_id: str, headers=None):
    headers = headers or AUTH
    _esperar(cliente, trabajo_id, headers=headers)
    return cliente.get(f"/por-detras/{trabajo_id}/respuesta", headers=headers)


def test_preparar_corre_por_detras_sin_esperar_a_la_ia(entorno):
    gid = _crear_glosa(entorno.Sesion)

    t0 = time.monotonic()
    r = entorno.cliente.post(f"/agente/bandeja/preparar/{gid}", headers=AUTH)
    transcurrido = time.monotonic() - t0

    assert r.status_code == 202, r.text
    assert r.json()["estado"] == "en_curso"
    assert transcurrido < DEMORA_IA / 2, "la ruta esperó a que terminara la IA"
    trabajo_id = r.headers["x-trabajo-id"]
    assert r.json()["trabajo_id"] == trabajo_id

    resp = _resultado(entorno.cliente, trabajo_id)
    assert resp.status_code == 200, resp.text
    assert resp.headers.get("x-por-detras-respuesta") == "1"
    data = resp.json()
    assert data["estado"] == "lista_para_revision"
    assert data["glosa_id"] == gid
    assert data["workflow_state"] == ESTADO_CUARENTENA

    g = _leer_glosa(entorno.Sesion, gid)
    assert g.workflow_state == ESTADO_CUARENTENA
    assert "revisión humana" in (g.nota_workflow or "")
    assert g.estado != "RESPONDIDA"


def test_siguiente_con_alcance_mias_para_coordinacion_elige_la_suya(entorno):
    ajena = _crear_glosa(
        entorno.Sesion,
        auditor_email=OTRO,
        gestor_nombre="Otra persona",
        fecha_recepcion=datetime(2026, 1, 2, tzinfo=timezone.utc),
    )
    propia = _crear_glosa(
        entorno.Sesion,
        auditor_email=CORREO,
        gestor_nombre="Auditor de prueba",
        fecha_recepcion=datetime(2026, 6, 2, tzinfo=timezone.utc),
    )

    r = entorno.cliente.post("/agente/bandeja/siguiente?alcance=mias", headers=AUTH)
    assert r.status_code == 202, r.text
    trabajo_id = r.headers["x-trabajo-id"]

    resp = _resultado(entorno.cliente, trabajo_id)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["estado"] == "lista_para_revision"
    assert data["glosa_id"] == propia
    assert data["glosa_id"] != ajena


def test_preparar_glosa_de_otro_responde_403_al_bajar_el_resultado(entorno):
    ajena = _crear_glosa(
        entorno.Sesion,
        auditor_email=OTRO,
        gestor_nombre="Otra persona",
    )

    r = entorno.cliente.post(f"/agente/bandeja/preparar/{ajena}", headers=AUTH_AUDITOR)
    assert r.status_code == 202, r.text
    resp = _resultado(entorno.cliente, r.headers["x-trabajo-id"], headers=AUTH_AUDITOR)
    assert resp.status_code == 403

    g = _leer_glosa(entorno.Sesion, ajena)
    assert g.workflow_state == "RADICADA"
    assert g.dictamen is None
