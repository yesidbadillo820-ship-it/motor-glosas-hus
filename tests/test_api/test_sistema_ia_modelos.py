"""GET /sistema/ia-modelos — ¿está lista la redacción automática?

19-10-2026. La pantalla consume este contrato. Al gestor le dice si la IA está
lista, sin nombres de proveedor ni de modelo (decisión del 06-10-2026: qué
proveedor está activo es cosa del administrador). Al administrador
(SUPER_ADMIN, el mismo rol que ya ve el chip del proveedor) le da además el
detalle: la cadena de modelos de Groq, lo descartado y la comprobación en vivo.

Nada de esto llama a una IA ni sale a internet.
"""

from __future__ import annotations

import pytest

from app.api.deps import get_usuario_actual
from app.core.config import get_settings
from app.models.db import UsuarioRecord
from app.services import modelos_groq

PROHIBIDAS_PARA_EL_GESTOR = ("groq", "claude", "anthropic", "gemini", "token", "gpt", "llama")


@pytest.fixture(autouse=True)
def _memoria_limpia():
    modelos_groq._reiniciar_para_pruebas()
    yield
    modelos_groq._reiniciar_para_pruebas()


@pytest.fixture
def como(client):
    """Pide la ruta con la sesión iniciada de un usuario con ese rol."""
    from app.main import app

    def _pedir(rol: str):
        app.dependency_overrides[get_usuario_actual] = lambda: UsuarioRecord(
            id=990, email=f"{rol.lower()}@hus.gov.co", rol=rol, activo=1
        )
        try:
            return client.get("/sistema/ia-modelos")
        finally:
            app.dependency_overrides.pop(get_usuario_actual, None)

    return _pedir


@pytest.fixture
def con_clave_groq(monkeypatch):
    monkeypatch.setattr(get_settings(), "groq_api_key", "gsk_de_prueba")
    monkeypatch.setattr(modelos_groq, "_clave", lambda: "gsk_de_prueba")


def test_sin_sesion_no_responde(client):
    r = client.get("/sistema/ia-modelos")
    assert r.status_code in (401, 403)


def test_el_gestor_no_ve_el_detalle_ni_nombres(como, con_clave_groq):
    r = como("AUDITOR")
    assert r.status_code == 200
    d = r.json()
    assert d["automatico"] is True
    assert d["es_admin"] is False
    assert d["detalle"] is None
    assert "detalle" in d  # el campo viaja, en null
    assert d["estado"] == "LISTA"
    mensaje = d["mensaje"].lower()
    assert mensaje
    for palabra in PROHIBIDAS_PARA_EL_GESTOR:
        assert palabra not in mensaje, f"el mensaje del gestor nombra «{palabra}»"


@pytest.mark.parametrize("estado", ["LISTA", "CON_PROBLEMAS", "SIN_IA"])
def test_ningun_mensaje_nombra_proveedor_ni_modelo(estado):
    from app.services.estado_ia_modelos import MENSAJES

    for palabra in PROHIBIDAS_PARA_EL_GESTOR:
        assert palabra not in MENSAJES[estado].lower()


def test_el_coordinador_tampoco_ve_el_detalle(como, con_clave_groq):
    assert como("COORDINADOR").json()["detalle"] is None


def test_el_administrador_ve_el_detalle(como, con_clave_groq):
    d = como("SUPER_ADMIN").json()
    assert d["es_admin"] is True
    det = d["detalle"]
    assert det["proveedor"] == "Groq"
    assert det["escribe_hoy"] == {"id": "openai/gpt-oss-120b", "nombre": "GPT-OSS 120B"}
    assert [m["id"] for m in det["cadena"]] == ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]
    assert [m["rol"] for m in det["cadena"]] == ["principal", "respaldo"]
    assert det["cadena"][1]["nombre"] == "GPT-OSS 20B"
    # Sin consulta en vivo todavía: no se sabe, y se dice.
    assert det["verificacion"] == "SIN_VERIFICAR"
    assert det["verificado_en"] is None
    assert all(m["disponible"] is None for m in det["cadena"])
    assert det["descartados"] == []
    nombres = {p["nombre"] for p in det["de_pago"]}
    assert nombres == {"Claude (Anthropic)", "Gemini (Google)"}
    assert all(p["estado"] for p in det["de_pago"])
    assert set(det) == {
        "proveedor",
        "escribe_hoy",
        "cadena",
        "descartados",
        "verificacion",
        "verificado_en",
        "aviso",
        "de_pago",
        "pago_disponible",
    }


def test_el_administrador_ve_lo_descartado_del_env(como, con_clave_groq, monkeypatch):
    monkeypatch.setattr(get_settings(), "groq_model_fallback_1", "qwen/qwen3-32b")
    det = como("SUPER_ADMIN").json()["detalle"]
    assert det["descartados"] == [
        {"id": "qwen/qwen3-32b", "motivo": "Groq lo retiró el 17-07-2026."}
    ]
    assert [m["id"] for m in det["cadena"]] == ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]
    assert det["cadena"][1]["motivo"]  # lo puso el motor, y lo dice
    assert ".env" in det["aviso"]


def test_con_la_lista_en_vivo_se_marca_lo_disponible(como, con_clave_groq):
    modelos_groq.verificar_ahora(lambda clave: {"openai/gpt-oss-20b": True})
    d = como("SUPER_ADMIN").json()
    assert d["estado"] == "LISTA"
    det = d["detalle"]
    assert det["verificacion"] == "EN_VIVO"
    assert det["verificado_en"]
    assert det["escribe_hoy"]["id"] == "openai/gpt-oss-20b"
    assert det["cadena"][0]["disponible"] is True


def test_si_groq_no_tiene_ninguno_activo_hay_problemas(como, con_clave_groq):
    modelos_groq.verificar_ahora(lambda clave: {"whisper-large-v3": True})
    d = como("AUDITOR").json()
    assert d["estado"] == "CON_PROBLEMAS"
    det = como("SUPER_ADMIN").json()["detalle"]
    assert all(m["disponible"] is False for m in det["cadena"])


def test_si_la_consulta_falla_por_algo_raro_sigue_lista_con_aviso(como, con_clave_groq):
    def rara(clave):
        raise ValueError("respuesta sin la forma esperada")

    modelos_groq.verificar_ahora(rara)
    d = como("SUPER_ADMIN").json()
    assert d["estado"] == "LISTA"
    assert d["detalle"]["verificacion"] == "FALLO"
    assert "lista del código" in d["detalle"]["aviso"]


@pytest.mark.parametrize(
    "error",
    [
        ConnectionError("sin red"),
        RuntimeError("Error code: 401 - Invalid API Key"),
        TimeoutError("timed out"),
    ],
)
def test_sin_red_o_con_la_clave_rechazada_tiene_problemas(como, con_clave_groq, error):
    """19-10-2026 (revisión en contra): con la clave rechazada o sin conexión
    con Groq no sale ningún análisis; decir «lista» era mentirle al gestor."""

    def falla(clave):
        raise error

    modelos_groq.verificar_ahora(falla)
    assert como("AUDITOR").json()["estado"] == "CON_PROBLEMAS"


def test_sin_clave_de_groq_no_hay_ia(como, monkeypatch):
    monkeypatch.setattr(get_settings(), "groq_api_key", "")
    d = como("AUDITOR").json()
    assert d["estado"] == "SIN_IA"
    assert d["detalle"] is None
    det = como("SUPER_ADMIN").json()["detalle"]
    assert det["escribe_hoy"] is None
    assert "GROQ_API_KEY" in det["aviso"]


def test_no_cuenta_como_gente_trabajando():
    """La pantalla la va a pedir sola cada tanto: no puede frenar el
    autodespliegue como si alguien estuviera trabajando."""
    from app.services.actividad import RUTAS_QUE_SE_PIDEN_SOLAS

    assert "/sistema/ia-modelos" in RUTAS_QUE_SE_PIDEN_SOLAS
