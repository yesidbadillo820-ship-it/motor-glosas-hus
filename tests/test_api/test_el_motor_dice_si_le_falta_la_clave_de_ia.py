"""Si al motor le falta la clave de IA, lo dice: con el nombre de la variable, nunca con la clave.

POR QUÉ EXISTE (C3 del plan del fin de semana, 27-11-2026). Sin ninguna clave de IA
(ni Anthropic, ni Groq, ni Gemini, ni Claude por Vertex), el motor arranca y todo se ve
normal hasta que alguien oprime «Analizar» y el análisis falla. Ahora:

- `GET /health/detail` dice qué NOMBRES de variables faltan y si el motor puede generar
  dictámenes. Nunca el valor de una clave, ni un pedazo de ella.
- Inicio, en la página nueva, muestra «Hoy el motor no puede generar dictámenes: falta la
  clave de IA» cuando no hay ningún proveedor, y no lo muestra cuando hay uno.

El motor nunca pide, muestra ni guarda una clave: solo mira si está.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.models.db import UsuarioRecord
from app.services import proveedores_de_ia as pia

RAIZ = Path(__file__).resolve().parents[2]
CLAVE_DE_PRUEBA = "sk-ant-prueba-0123456789abcdef"


class _Config:
    def __init__(self, **claves):
        self.anthropic_api_key = claves.get("anthropic", "")
        self.groq_api_key = claves.get("groq", "")
        self.gemini_api_key = claves.get("gemini", "")
        self.gemini_api_key_dictamen = ""
        self.ia_ruta_claude = claves.get("ruta", "directo")
        self.vertex_project_id = claves.get("vertex", "")
        self.google_application_credentials = claves.get("credenciales", "")
        self.primary_ai = "groq"


def test_sin_ninguna_clave_no_puede_generar_dictamenes():
    est = pia.estado_de_la_ia(_Config())
    assert est["puede_generar_dictamenes"] is False
    assert est["faltan"] == ["ANTHROPIC_API_KEY", "GROQ_API_KEY", "GEMINI_API_KEY"]


def test_con_una_clave_si_puede_y_no_aparece_la_clave():
    est = pia.estado_de_la_ia(_Config(anthropic=CLAVE_DE_PRUEBA))
    assert est["puede_generar_dictamenes"] is True
    assert "ANTHROPIC_API_KEY" not in est["faltan"]
    assert CLAVE_DE_PRUEBA not in repr(est) and CLAVE_DE_PRUEBA[:8] not in repr(est)


def test_claude_por_vertex_cuenta_como_proveedor():
    est = pia.estado_de_la_ia(
        _Config(ruta="vertex", vertex="mi-proyecto", credenciales="C:/x.json")
    )
    assert est["puede_generar_dictamenes"] is True


@pytest.fixture
def cliente():
    from app.api.deps import get_usuario_actual
    from app.main import app

    app.dependency_overrides[get_usuario_actual] = lambda: UsuarioRecord(
        id=1, email="admin@hus.gov.co", rol="SUPER_ADMIN", activo=1
    )
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def test_health_detail_dice_los_nombres_y_nunca_los_valores(cliente, monkeypatch):
    import app.api.routers.health as health

    for campo, valor in (
        ("groq_api_key", CLAVE_DE_PRUEBA),
        ("anthropic_api_key", ""),
        ("gemini_api_key", ""),
        ("gemini_api_key_dictamen", ""),
        ("ia_ruta_claude", "directo"),
    ):
        monkeypatch.setattr(health.cfg, campo, valor)
    r = cliente.get("/health/detail")
    assert r.status_code == 200
    ia = r.json()["ai"]
    assert ia["puede_generar_dictamenes"] is True
    assert "GROQ_API_KEY" not in ia["faltan"] and "ANTHROPIC_API_KEY" in ia["faltan"]
    assert CLAVE_DE_PRUEBA not in r.text and CLAVE_DE_PRUEBA[:8] not in r.text


def test_inicio_avisa_cuando_no_hay_clave_de_ia():
    js = (RAIZ / "static" / "v2" / "v2-inicio.js").read_text(encoding="utf-8")
    assert "Hoy el motor no puede generar dictámenes: falta la clave de IA" in js
    assert "/health/detail" in js
    assert "puede_generar_dictamenes === false" in js, "solo se avisa cuando de verdad no puede"
