"""08-10-2026, tarde: la autocrítica le pedía a la IA una cita entre comillas.

La batería de verdad con el segundo intento de las citas (código 272c2759) no
bajó las citas inventadas: 35 de 63 escritos de la IA, antes 32. La revisión
encontró por qué, en el paso que corre DESPUÉS del segundo intento:

- **La autocrítica** (`glosa_service`, «AUTO-CRÍTICA»). Si la calificación de
  `evaluar_dictamen` da menos de 70, le devuelve el escrito a la IA con los
  problemas, y reemplaza el escrito por lo que conteste sin mirar si quedó
  mejor. Esa calificación tenía un punto «Cita literal de normativa entre
  comillas» que le decía a la IA «Ninguna cita textual detectada». La IA ponía
  una, y como en esa llamada no tiene el texto de las normas, la inventaba.
  Corre siempre en el PC (hay una IA configurada); en las pruebas no corría,
  porque el servicio se crea sin llaves.
- **El encabezado de cada llamada a Groq** decía «si tienes CLAUSULAS DEL
  CONTRATO en el prompt, CITALAS TEXTUALMENTE entre comillas», sin distinguir
  el bloque de cláusulas literales de la ficha del contrato.

Las dos cosas contradicen el D7 (Yesid, 08-10): entre comillas va solo lo que
el motor le entrega a la IA al pie de la letra.
"""

from __future__ import annotations

import inspect
import re

import pytest

# El mismo escrito de N03 de la batería, sin citas. Débil a propósito (sin
# normas ni conciliación), para que la calificación dé menos de 70 y corra la
# autocrítica.
DEBIL = (
    "ESE HUS NO ACEPTA LA GLOSA CO0801 POR CONCEPTO DE APOYOS DIAGNÓSTICOS NO INCLUIDOS EN "
    "LA COBERTURA, RESPECTO DEL ECOCARDIOGRAMA TRANSTORÁCICO CON CUPS 881202 POR $ 310.000. "
    "EL HOSPITAL NO COMPARTE LA OBJECIÓN. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
CITA_INVENTADA = "LA HISTORIA CLÍNICA CONSTITUYE DOCUMENTO DE PLENA PRUEBA MÉDICO-LEGAL"
CON_CITA = DEBIL.replace(
    " SE SOLICITA",
    f' LA RESOLUCIÓN 1995 DE 1999 DISPONE: "{CITA_INVENTADA}". SE SOLICITA',
)
# La versión mejorada que devolvería la autocrítica sin inventar nada.
MEJORADA = DEBIL.replace(
    " SE SOLICITA",
    " EL SERVICIO ESTÁ INCLUIDO EN EL PLAN DE BENEFICIOS CONFORME A LA RESOLUCIÓN 2765 DE "
    "2025 Y LA LEY 1751 DE 2015 GARANTIZA LA INTEGRALIDAD DE LA ATENCIÓN. SE SOLICITA",
)
GLOSA = (
    "CO0801 - Apoyos diagnósticos no incluidos en la cobertura - SE GLOSA POR SER UN "
    "SERVICIO NO INCLUIDO EN EL PLAN DE BENEFICIOS EN SALUD - CUPS 881202 - "
    "ECOCARDIOGRAMA TRANSTORACICO - Valor objetado: $ 310.000"
)
MARCA_AUTOCRITICA = "El dictamen que generaste tiene un score de calidad"


def _xml(argumento: str) -> str:
    return f"<paciente>N/A</paciente><argumento>{argumento}</argumento>"


# ── 1. La calificación ya no pide una cita entre comillas ─────────────────
def test_la_calificacion_no_pide_una_cita_entre_comillas():
    from app.services.validador_dictamen import evaluar_dictamen

    r = evaluar_dictamen(argumento_html=DEBIL, codigo_glosa="CO0801", valor_original="$ 310.000")
    assert "cita_literal" not in {c["id"] for c in r["checks"]}
    textos = " ".join(f"{c['mensaje']} {c.get('sugerencia', '')}" for c in r["checks"])
    assert "cita textual" not in textos.lower()
    assert "entre «" not in textos


def test_una_cita_entre_comillas_no_sube_la_calificacion():
    from app.services.validador_dictamen import evaluar_dictamen

    sin = evaluar_dictamen(argumento_html=DEBIL, codigo_glosa="CO0801")["score"]
    con = evaluar_dictamen(argumento_html=CON_CITA, codigo_glosa="CO0801")["score"]
    assert con <= sin


# ── 2. El encabezado de Groq dice lo mismo que el D7 ──────────────────────
def test_el_encabezado_de_groq_solo_deja_citar_las_clausulas_literales():
    import app.services.glosa_service as gs

    # Desde la Fase 2b (11-12-2026) el encabezado es una constante del módulo: la función lo
    # armaba igual en cada llamada. Se mira el texto mismo, y que la función lo use.
    fuente = inspect.getsource(gs.GlosaService._llamar_groq_con_retry)
    assert "_ANTI_COPIA_PREFIX" in fuente
    assert "CITALAS TEXTUALMENTE" not in gs._ANTI_COPIA_PREFIX
    assert "CLÁUSULAS LITERALES DEL CONTRATO" in gs._ANTI_COPIA_PREFIX


# ── 3. La autocrítica, con el motor completo ─────────────────────────────
class _Indice:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {"construyendo": False}


async def _motor(monkeypatch, *, primera: str, refinada: str):
    import app.services.dictamen_directo as dd
    import app.services.glosa_service as gs
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(sas, "get_indexer", lambda: _Indice())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    pedidos: list[str] = []

    async def fake(self, system, user, eps="", codigo="", **k):
        if MARCA_AUTOCRITICA in user:
            pedidos.append(user)
            return _xml(refinada), "groq/openai/gpt-oss-120b"
        return _xml(primera), "groq/openai/gpt-oss-120b"

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake)
    servicio = gs.GlosaService(groq_api_key=None)
    # Como en el PC: hay una IA configurada, así que la autocrítica corre.
    servicio.groq = object()
    data = GlosaInput(
        eps="SANITAS",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=GLOSA,
        valor_aceptado="0",
        numero_factura="HUS9950303000",
    )
    resultado = await servicio.analizar(data, contratos_db={})
    return resultado, pedidos


@pytest.mark.asyncio
async def test_la_autocritica_no_le_pide_a_la_ia_una_cita(monkeypatch):
    _, pedidos = await _motor(monkeypatch, primera=DEBIL, refinada=MEJORADA)
    (pedido,) = pedidos  # la autocrítica sí corrió
    assert "Ninguna cita textual detectada" not in pedido
    assert "No agregues texto entre comillas" in pedido


@pytest.mark.asyncio
async def test_si_la_autocritica_mete_una_cita_inventada_se_queda_el_escrito_anterior(
    monkeypatch,
):
    resultado, pedidos = await _motor(monkeypatch, primera=DEBIL, refinada=CON_CITA)
    assert pedidos  # la autocrítica corrió
    assert CITA_INVENTADA not in (resultado.dictamen or "")
    assert not any("GRAVE" in m for m in (resultado.motivos_bloqueo or []))


@pytest.mark.asyncio
async def test_si_la_autocritica_mejora_sin_inventar_se_queda_la_nueva(monkeypatch):
    resultado, _ = await _motor(monkeypatch, primera=DEBIL, refinada=MEJORADA)
    assert "GARANTIZA LA INTEGRALIDAD DE LA ATENCIÓN" in (resultado.dictamen or "").upper()


def test_la_bateria_reconoce_la_autocritica_y_su_aviso():
    """`tools/probar_ia.py` reconoce la llamada de la autocrítica por la frase
    del pedido y el descarte por el aviso: deben seguir siendo los del motor."""
    import sys
    from pathlib import Path

    import app.services.glosa_service as gs

    herramientas = str(Path(__file__).resolve().parents[2] / "tools")
    if herramientas not in sys.path:
        sys.path.insert(0, herramientas)
    import probar_ia

    fuente = re.sub(r'"\s*\n\s*f?"', "", inspect.getsource(gs))
    assert probar_ia.MARCA_DE_LA_AUTOCRITICA in fuente
    assert "[AUTO-CRITICA] el refinamiento metió" in fuente
    assert "[AUTO-CRITICA] el refinamiento metió" in probar_ia.AVISOS_DEL_REINTENTO


# ── 4. Lo que encontró la revisión en contra ─────────────────────────────
def test_un_escrito_vacio_califica_cero():
    """Al retirar el punto de la cita literal, un escrito vacío llegó a 53,3:
    varios puntos pasan solos cuando no hay nada que revisar."""
    from app.services.validador_dictamen import evaluar_dictamen

    assert evaluar_dictamen("", codigo_glosa="TA0201")["score"] == 0


def test_las_instrucciones_del_gestor_no_piden_citar_textualmente():
    """El bloque de instrucciones del gestor decía «DEBES citar TEXTUALMENTE las
    normas/sentencias que el gestor pidió», aunque su texto no viene en el
    prompt (D7)."""
    from app.services.glosa_ia_prompts import build_user_prompt

    gestor = (
        "TA0201 - Tarifa - Valor objetado: $ 100.000. Solicitamos defensa que cite "
        "expresamente la Sentencia T-760 de 2008 sobre el acceso a los servicios."
    )
    prompt = build_user_prompt(gestor, "", "TA0201", "NUEVA EPS")
    assert "INSTRUCCIONES ESPECÍFICAS DEL GESTOR" in prompt  # la instrucción sigue
    assert "citar TEXTUALMENTE" not in prompt
    assert "SIN comillas" in prompt


def test_lo_que_la_eps_le_exige_a_la_ips_no_es_una_orden_del_gestor():
    from app.services.glosa_ia_prompts import build_user_prompt

    eps = (
        "SO0101 - NO SE EVIDENCIA EPICRISIS. LA IPS DEBE INCLUIR LA HISTORIA CLÍNICA Y LA "
        "EPICRISIS CONFORME A LA RESOLUCIÓN 2284 DE 2023. - Valor objetado: $ 200.000"
    )
    assert "INSTRUCCIONES ESPECÍFICAS DEL GESTOR" not in build_user_prompt(
        eps, "", "SO0101", "NUEVA EPS"
    )
    gestor = eps + " La respuesta debe citar la Ley 1438 de 2011 y el Decreto 4747 de 2007."
    assert "INSTRUCCIONES ESPECÍFICAS DEL GESTOR" in build_user_prompt(
        gestor, "", "SO0101", "NUEVA EPS"
    )


@pytest.mark.asyncio
async def test_la_guarda_recibe_el_pedido_que_se_le_hizo_a_la_ia(monkeypatch):
    """Dentro de una expresión generadora, locals() es el de la expresión: la
    guarda recibía un pedido vacío y no sabía qué soportes vio la IA.

    09-12-2026 (P-66, G-73): la guarda recibe también el texto de la glosa, para
    que copiar la glosa entre comillas no cuente como cita falsa. El espía pasa
    lo que llegue de más, para no volver a quedar atrás de la firma."""
    import app.services.glosa_service as gs

    pedidos_a_la_guarda: list[str] = []
    glosas_a_la_guarda: list[str] = []
    original = gs._cuantas_citas_graves

    def _espia(texto, *, eps, evidencia, user_prompt, **resto):
        pedidos_a_la_guarda.append(user_prompt)
        glosas_a_la_guarda.append(resto.get("texto_glosa") or "")
        return original(texto, eps=eps, evidencia=evidencia, user_prompt=user_prompt, **resto)

    monkeypatch.setattr(gs, "_cuantas_citas_graves", _espia)
    await _motor(monkeypatch, primera=DEBIL, refinada=MEJORADA)
    assert pedidos_a_la_guarda and all("CO0801" in p for p in pedidos_a_la_guarda)
    assert glosas_a_la_guarda and all("ECOCARDIOGRAMA" in g.upper() for g in glosas_a_la_guarda)


@pytest.mark.asyncio
async def test_una_respuesta_inutil_de_la_autocritica_se_descarta_con_aviso(monkeypatch, caplog):
    import logging

    caplog.set_level(logging.WARNING, logger="motor_glosas")
    resultado, pedidos = await _motor(monkeypatch, primera=DEBIL, refinada="OK")
    assert pedidos
    assert "EL HOSPITAL NO COMPARTE LA OBJECIÓN" in (resultado.dictamen or "").upper()
    assert any("respuesta sin <argumento> utilizable" in r.getMessage() for r in caplog.records)
