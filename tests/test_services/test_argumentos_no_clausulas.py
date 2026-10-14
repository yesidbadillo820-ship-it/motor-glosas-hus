"""La IA ya no recibe el pedido de «cláusulas anti-rebatimiento».

25-09-2026, GL-4643 (AU0602 de la HUS0000538275). La IA escribió «ESTA
RESPUESTA SE EMITE BAJO LA CLÁUSULA ANTI-REBATIMIENTO ESTABLECIDA EN EL
ARTÍCULO 12 DEL CONTRATO, PROHIBIENDO CUALQUIER INTENTO DE REABRIR LA PRESENTE
DECISIÓN.» Se la pedía el propio motor, en tres sitios:

- el rótulo con que el prompt le entrega los argumentos («[CLÁUSULAS
  ANTI-REBATIMIENTO — incorpora 1-2 en el párrafo 3…]»);
- la calibración por historial («Incluye OBLIGATORIAMENTE 2 cláusulas
  anti-rebatimiento»);
- el chequeo que usa la auto-crítica, que cuando falla le pide «Añade una
  cláusula anti-rebatimiento preventiva».

Cuál de los tres produjo la del GL-4643 no está comprobado. El borrador sin la
cláusula saca 78,3 con los datos del motor, por encima de 70, y ahí la
auto-crítica no corre. El rótulo del prompt, en cambio, la IA lo recibe desde
la primera llamada.

La IA tomaba «cláusula» al pie de la letra y se la inventaba al contrato; en un
papel de FAMISANAR del juego dorado escribió «ESTA DISPOSICIÓN ES PREVENTIVA Y
ANTI-REBATIMIENTO», casi el nombre del chequeo.

Decisión de Yesid (25-09): se les cambia el nombre a los tres. Son argumentos
del hospital que anticipan la réplica de la entidad, no cláusulas del
contrato. Es un dato, no una red nueva. Costo: cambia el prompt de las glosas
que reciben esos argumentos; cada una que se vuelva a analizar consulta la IA
de nuevo la primera vez.
"""

from __future__ import annotations

import re

import pytest

from app.services.glosa_ia_prompts import build_user_prompt
from app.services.validador_dictamen import check_anti_rebatimiento

_PIDE_CLAUSULA = re.compile(r"CL[ÁA]USULAS?\s+ANTI", re.IGNORECASE)

AU0602 = (
    "AU0602 - LOS DISPOSITIVOS MÉDICOS QUE VIENEN RELACIONADOS O JUSTIFICADOS EN LOS SOPORTES "
    "DE LA FACTURA DE VENTA EN SALUD NO CORRESPONDEN A LOS AUTORIZADOS, SIN LA DEBIDA "
    "JUSTIFICACIÓN - CUPS FMQ0429 - POLICLIOXANONA 3.0 CON AGUJA CURVA CORTANTE PS-1 REF "
    "PDP683G - VALOR OBJETADO: $ 85.000 - POLICLIOXANONA INCLUIDA DENTRO DE LOS MATERIALES "
    "DEL PROCEDIMIENTO LA SUTURA"
)
# El GL-4643 sin su cláusula inventada; el motor lo devuelve a la auto-crítica.
BORRADOR_4643 = (
    "ESE HUS NO ACEPTA LA GLOSA AU0602 POR CONCEPTO DE DISPOSITIVOS MÉDICOS NO AUTORIZADOS "
    "SOBRE EL CÓDIGO FMQ0429, INTERPUESTA POR DISPENSARIO MEDICO, RESPECTO DEL PROCEDIMIENTO "
    "DE IMPLANTE DE DISPOSITIVO FACTURADO POR $85.000, DADO QUE LA DOCUMENTACIÓN PRESENTADA "
    "CORROBORA LA LEGITIMIDAD DEL MATERIAL Y NO EXISTE VÍNCULO CON LOS ELEMENTOS RESTRINGIDOS "
    "POR EL CONTRATO. LA AFIRMACION DE LA AUDITORIA DE QUE EL DISPOSITIVO UTILIZADO NO ESTÁ "
    "AUTORIZADO NO SE AJUSTA A LA REALIDAD CLÍNICA, PUES LA HISTORIA CLÍNICA MUESTRA LA "
    "PRESCRIPCIÓN POR EL MÉDICO TRATANTE. ADEMÁS, LA RESOLUCIÓN 2284/2023 DEL MINISTERIO DE "
    "SALUD, ART. 1, DISPONE QUE SÓLO SE GLOSAN DISPOSITIVOS NO AUTORIZADOS. EN ESE ORDEN DE "
    "IDEAS, SE SOLICITA RESPETUOSAMENTE EL LEVANTAMIENTO DE LA GLOSA AU0602 Y EL "
    "RECONOCIMIENTO INTEGRAL."
)


def test_el_prompt_pide_argumentos_no_clausulas():
    user = build_user_prompt(
        texto_glosa=AU0602, contexto_pdf="", codigo="AU0602", eps="DISPENSARIO MEDICO"
    )
    assert "ARGUMENTOS QUE ANTICIPAN LA RÉPLICA DE LA ENTIDAD" in user
    assert "NO cláusulas del contrato" in user
    assert not _PIDE_CLAUSULA.search(user)


class TestElChequeoDeLaAutoCritica:
    def test_se_llama_por_lo_que_mide(self):
        r = check_anti_rebatimiento("EL SERVICIO SE PRESTÓ.")
        assert not r["aprobado"]
        for campo in ("nombre", "mensaje", "sugerencia"):
            assert not _PIDE_CLAUSULA.search(r[campo]), campo
        assert "no es una cláusula del contrato" in r["sugerencia"]

    def test_lo_que_aprueba_no_cambia(self):
        texto = "EL COBRO PROCEDE, SIN QUE SEA ADMISIBLE TRASLADAR EL RIESGO AL PRESTADOR."
        assert check_anti_rebatimiento(texto)["aprobado"]


@pytest.mark.asyncio
async def test_la_auto_critica_ya_no_pide_una_clausula(monkeypatch):
    """El motor completo con la auto-crítica de verdad (sin simular el chequeo):
    lo que se le manda a la IA para reescribir no le pide ninguna cláusula."""
    import app.services.dictamen_directo as dd
    import app.services.validador_dictamen as vd
    from app.models.schemas import GlosaInput
    from app.services.glosa_service import GlosaService

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(vd, "detectar_defectos_criticos", lambda *a, **k: [])
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    pedidos: list[str] = []

    async def fake(self, system, user, eps="", codigo="", **k):
        if k.get("llamada_corta"):
            pedidos.append(user)
        return (f"<argumento>{BORRADOR_4643}</argumento>", "groq/openai/gpt-oss-120b")

    monkeypatch.setattr(GlosaService, "_llamar_ia", fake)
    servicio = GlosaService(groq_api_key=None)
    monkeypatch.setattr(servicio, "groq", object())  # hay proveedor: corre la auto-crítica
    data = GlosaInput(
        eps="DISPENSARIO MEDICO",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=AU0602,
        valor_aceptado="0",
        numero_factura="HUS0000538275",
    )
    await servicio.analizar(data, contexto_pdf="", contratos_db={})
    assert pedidos, "la auto-crítica no corrió"
    # 09-10-2026 (batería 71cab92a, C03): en la respuesta inicial ya no se le
    # pide «anticipar la réplica»: la IA inventaba objeciones que la entidad no
    # hizo («ANTICIPAMOS QUE LA ENTIDAD…»). Sigue contando en la calificación.
    assert "Argumento que anticipa la réplica de la entidad" not in pedidos[0]
    assert not _PIDE_CLAUSULA.search(pedidos[0])
