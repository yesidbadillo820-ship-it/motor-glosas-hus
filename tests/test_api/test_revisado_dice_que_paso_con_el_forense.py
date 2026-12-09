"""«Revisado» dice qué pasó con el auditor forense.

28-09-2026, sexta corrida de la HUS0000538275: el auditor forense falló en las
tres glosas (Anthropic sin conexión, Gemini sin saldo) y el escrito salió sin
el mapa de folios sin que la pantalla lo dijera. Decisión de Yesid: decirlo
en «Revisado», y decir también cuando el mapa lo armó Groq con el texto.

La prueba va por la ruta de verdad, sin tocar el share ni a los proveedores:
el lector de soportes y el pre-pass devuelven lo que pasó en el PC.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

ERROR_SEXTA_CORRIDA = (
    "Anthropic: Error red Anthropic: ConnectError: . "
    "Gemini-PDF: Gemini-PDF: Gemini HTTP 402: Your prepayment credits are depleted. "
    "RESOURCE_EXHAUSTED. Gemini-IMG: no intentado, la misma cuenta ya falló (sin saldo)."
)
CL0101 = (
    "CL0101 - El cargo por estancia sea en observación de urgencias o habitación, que viene "
    "relacionado en los soportes de la factura de venta en salud no es pertinente - CUPS "
    "129A02H - INTERNACION ADULTOS COMPLEJIDAD ALTA HABITACION MULTIPLE - Valor objetado: "
    "$ 438.400 - NO PERTIENENTE LA INTERNACION PROCEDIMIENTO AMBULATORIO"
)


_SERVICIO: dict = {}


def _analizar(client, monkeypatch, evidencia: dict) -> dict:
    from app.api.deps import get_usuario_actual
    from app.api.routers import analizar as ruta
    from app.main import app
    from app.models.db import UsuarioRecord
    from app.models.schemas import GlosaResult

    monkeypatch.delenv("GLOSA_AUDITOR_FORENSE_PREPASS", raising=False)

    async def _sin_share(*a, **k):
        return ""

    async def _cinco_pdf(numero_factura, req_id):
        return [("EPI_900006037_HUS538275.pdf", b"%PDF-1.4\n" + b"x" * 2048)]

    async def _pre_pass(**k):
        return evidencia

    monkeypatch.setattr(ruta, "_extraer_soportes_del_servidor", _sin_share)
    monkeypatch.setattr(ruta, "_pdfs_del_servidor_para_forense", _cinco_pdf)
    monkeypatch.setattr("app.services.auditor_forense.evidencia_para_dictamen", _pre_pass)
    servicio = MagicMock()
    _SERVICIO["ultimo"] = servicio
    servicio.analizar = AsyncMock(
        return_value=GlosaResult(
            tipo="RESPUESTA RE9901",
            resumen="Defensa técnica",
            dictamen="<div>Dictamen</div>",
            codigo_glosa="CL0101",
            valor_objetado="$ 438.400",
            paciente="N/A",
            mensaje_tiempo="EN TÉRMINOS",
            color_tiempo="green",
            score=80.0,
            dias_restantes=10,
            modelo_ia="mock/test",
            correcciones=["La fecha del servicio no venía en el formulario."],
        )
    )
    app.dependency_overrides[get_usuario_actual] = lambda: UsuarioRecord(
        id=1, email="auditor@hus.gov.co", nombre="Auditor", rol="AUDITOR", activo=1
    )
    app.dependency_overrides[ruta.get_glosa_service] = lambda: servicio
    try:
        resp = client.post(
            "/analizar",
            data={
                "eps": "DISPENSARIO MEDICO",
                "etapa": "RESPUESTA",
                "valor_aceptado": "0",
                "tabla_excel": CL0101,
                "numero_factura": "HUS0000538275",
            },
        )
    finally:
        app.dependency_overrides.pop(get_usuario_actual, None)
        app.dependency_overrides.pop(ruta.get_glosa_service, None)
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_sin_mapa_de_folios_se_dice_y_por_que(client, monkeypatch):
    # P-87: la lectura de pago del servidor es del caso difícil; esta prueba mira ese camino.
    monkeypatch.setattr("app.api.routers.analizar._se_ve_dificil", lambda *a, **k: True)
    datos = _analizar(client, monkeypatch, {"evidencia": "", "error": ERROR_SEXTA_CORRIDA})
    primera = datos["correcciones"][0]
    assert primera.startswith("El auditor forense no pudo leer los folios de los soportes")
    assert "(Anthropic: sin conexión; Gemini: sin saldo)" in primera
    assert "compruebe en los soportes los folios y las fechas" in primera
    # Lo que ya decía «Revisado» sigue ahí.
    assert "La fecha del servicio no venía en el formulario." in datos["correcciones"]


def test_con_el_mapa_de_groq_se_dice_que_no_incluye_escaneados(client, monkeypatch):
    # P-87: la lectura de pago del servidor es del caso difícil; esta prueba mira ese camino.
    monkeypatch.setattr("app.api.routers.analizar._se_ve_dificil", lambda *a, **k: True)
    evidencia = {
        "evidencia": "• EPI, PÁG 1: mamoplastia de reducción bilateral con drenes.",
        "error": ERROR_SEXTA_CORRIDA,
        "modelo": "groq/openai/gpt-oss-120b/forense-texto",
        "respaldo_texto": True,
    }
    datos = _analizar(client, monkeypatch, evidencia)
    assert datos["correcciones"][0] == (
        "El mapa de folios lo armó Groq con el texto de los PDF, porque no respondieron los "
        "que leen el PDF (Anthropic: sin conexión; Gemini: sin saldo). No incluye los "
        "documentos escaneados, y sus páginas son las del PDF, no folios: compruebe en los "
        "soportes las que cite antes de radicar."
    )
    # Al dictamen le llega con su propio encabezado, que el verificador de
    # folios aparta.
    from app.services.auditor_forense import ENCABEZADO_MAPA_CON_TEXTO

    contexto = _SERVICIO["ultimo"].analizar.call_args.args[1]
    assert contexto.startswith(ENCABEZADO_MAPA_CON_TEXTO)


@pytest.mark.parametrize("evidencia", [{"evidencia": "• EPI, PÁG 1: …", "error": None}])
def test_con_el_mapa_normal_no_se_agrega_nada(client, monkeypatch, evidencia):
    datos = _analizar(client, monkeypatch, evidencia)
    # El aviso de la fecha de recepción (PN-60, la glosa va sin ella) no es del forense.
    del_forense = [
        c
        for c in datos["correcciones"]
        if not c.startswith("La glosa queda sin fecha de recepción")
    ]
    assert del_forense == ["La fecha del servicio no venía en el formulario."]
