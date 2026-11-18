"""La IA de pago no se lanza si el motor no puede ver los soportes (18-11-2026, PN-44).

Yesid, al preguntarle si el motor frena la IA de pago cuando no alcanza el
servidor (P-225): «solo se debe aplicar el concepto de pago cuando sea un caso
super complicado o dicifil de analizar y se necesita que vea el soporte y saque
un buen concepto».

Ese día el PC del motor perdió la entrada al servidor de soportes y los
análisis siguieron saliendo sin leerlos. Con la IA de pago, la plata se habría
gastado antes de que saliera el aviso. Aquí se cuida lo que recibe la pantalla
por las dos rutas de «Analizar»; la regla por dentro está en
`tests/test_services/test_ia_de_pago_para_un_analisis.py`.
"""

from __future__ import annotations

import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import UsuarioRecord
from app.models.schemas import GlosaResult
from app.services import resultados_analisis as res
from tests._servidor_caido import MENSAJE, tumbar_el_servidor

DATOS = {
    "eps": "FAMISANAR",
    "etapa": "RESPUESTA",
    "valor_aceptado": "0",
    "tabla_excel": "TA0201 — Diferencia tarifa CUPS 890750 valor objetado $168.563.",
    "modo_ia": "pago",
}
NO_SE_LANZO = (
    "El análisis con la IA de pago no se lanzó y no se gastó nada. El motor no alcanza el "
    "servidor de soportes en este momento, y la IA de pago es para que lea los soportes del "
    f"caso. Windows contestó: {MENSAJE}. Adjunte los PDF del caso o espere a que el servidor "
    "conteste. Con «Automático» el análisis sale como siempre."
)
PDF = ("historia.pdf", b"%PDF-1.4\n% soporte adjunto a mano\n%%EOF\n", "application/pdf")


@pytest.fixture
def servicio():
    svc = MagicMock()
    svc.analizar = AsyncMock(
        return_value=GlosaResult(
            tipo="RESPUESTA RE9901",
            resumen="Defensa técnica generada",
            dictamen="<div>Dictamen de prueba</div>",
            codigo_glosa="TA0201",
            valor_objetado="$ 168,563",
            paciente="N/A",
            mensaje_tiempo="EN TÉRMINOS",
            color_tiempo="green",
            score=85.0,
            dias_restantes=10,
            modelo_ia="mock/test",
        )
    )
    return svc


@pytest.fixture
def motor(tmp_path, monkeypatch, servicio):
    """El motor con su carpeta de soportes en una temporal y la clave de la IA
    de pago puesta. Devuelve cómo entrar con un rol, y la carpeta."""
    import app.services.soportes_autodiscovery_service as sas
    from app.api.deps import get_usuario_actual
    from app.api.routers import analizar as ruta
    from app.api.routers.analizar import get_glosa_service
    from app.main import app

    soportes = tmp_path / "radicacion_2026"
    soportes.mkdir()
    monkeypatch.setattr(sas, "get_indexer", lambda: SimpleNamespace(raiz=soportes))
    monkeypatch.setattr(ruta.cfg, "anthropic_api_key", "sk-de-prueba", raising=False)
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    sesion = sessionmaker(bind=engine)()
    res._vaciar_para_pruebas()
    app.dependency_overrides[get_db] = lambda: iter([sesion]).__next__()
    app.dependency_overrides[get_glosa_service] = lambda: servicio

    def como(rol: str) -> TestClient:
        u = UsuarioRecord(id=1, email="x@hus.gov.co", nombre="Prueba", rol=rol, activo=1)
        app.dependency_overrides[get_usuario_actual] = lambda: u
        return TestClient(app)

    yield como, soportes
    app.dependency_overrides.clear()
    res._vaciar_para_pruebas()
    sesion.close()
    engine.dispose()


def _esperar(c: TestClient, tid: str) -> dict:
    fin = time.time() + 8
    while time.time() < fin:
        e = c.get(f"/analizar/resultado/{tid}").json()
        if e.get("estado") != "en_curso":
            return e
        time.sleep(0.1)
    return e


def test_sin_alcanzar_el_servidor_no_se_lanza_y_lo_dice(motor, servicio, monkeypatch):
    como, soportes = motor
    tumbar_el_servidor(monkeypatch, soportes)
    with como("SUPER_ADMIN") as c:
        r = c.post("/analizar/async", data={**DATOS, "trace_id": "pago-sin-servidor"})
        assert r.status_code == 424, r.text
        assert r.json()["detail"] == NO_SE_LANZO
        # El número del análisis no queda «en curso»: quedó cerrado con el porqué.
        e = c.get("/analizar/resultado/pago-sin-servidor").json()
        assert e["estado"] == "error" and e["detail"] == NO_SE_LANZO
    servicio.analizar.assert_not_awaited()


def test_tampoco_por_la_ruta_que_espera_el_dictamen(motor, servicio, monkeypatch):
    como, soportes = motor
    tumbar_el_servidor(monkeypatch, soportes)
    with como("SUPER_ADMIN") as c:
        r = c.post("/analizar", data=DATOS)
    assert r.status_code == 424 and r.json()["detail"] == NO_SE_LANZO
    servicio.analizar.assert_not_awaited()


def test_con_los_pdf_adjuntos_a_mano_si_se_lanza(motor, servicio, monkeypatch):
    """El soporte que va a leer la IA es el que adjuntó el gestor."""
    como, soportes = motor
    tumbar_el_servidor(monkeypatch, soportes)
    with como("SUPER_ADMIN") as c:
        r = c.post("/analizar/async", data=DATOS, files=[("archivos", PDF)])
        assert r.status_code == 202, r.text
        assert _esperar(c, r.json()["trace_id"])["estado"] == "listo"
    servicio.analizar.assert_awaited()


def test_con_el_servidor_bien_se_lanza_como_siempre(motor, servicio):
    como, _soportes = motor
    with como("SUPER_ADMIN") as c:
        r = c.post("/analizar/async", data=DATOS)
        assert r.status_code == 202, r.text
        assert _esperar(c, r.json()["trace_id"])["estado"] == "listo"
    servicio.analizar.assert_awaited()


def test_el_analisis_corriente_no_se_frena_sin_servidor(motor, servicio, monkeypatch):
    """El freno es de la IA de pago. Lo de siempre sigue saliendo, y dice en
    «Revisado» que no pudo abrir los soportes."""
    como, soportes = motor
    tumbar_el_servidor(monkeypatch, soportes)
    with como("SUPER_ADMIN") as c:
        r = c.post("/analizar/async", data={**DATOS, "modo_ia": "automatico"})
        assert r.status_code == 202, r.text
        assert _esperar(c, r.json()["trace_id"])["estado"] == "listo"
    servicio.analizar.assert_awaited()


def test_al_gestor_que_la_pide_no_se_le_frena_el_analisis(motor, servicio, monkeypatch):
    """La IA de pago es del administrador: pedida por un gestor no vale, y su
    análisis sale con la IA de siempre."""
    como, soportes = motor
    tumbar_el_servidor(monkeypatch, soportes)
    with como("AUDITOR") as c:
        r = c.post("/analizar/async", data=DATOS)
        assert r.status_code == 202, r.text
        assert _esperar(c, r.json()["trace_id"])["estado"] == "listo"
    servicio.analizar.assert_awaited()
