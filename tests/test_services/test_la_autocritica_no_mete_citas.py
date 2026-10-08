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

    fuente = inspect.getsource(gs.GlosaService._llamar_groq_con_retry)
    # Las frases van partidas en varios renglones del código: se juntan.
    fuente = re.sub(r'"\s*\n\s*f?"', "", fuente)
    assert "CITALAS TEXTUALMENTE" not in fuente
    assert "CLÁUSULAS LITERALES DEL CONTRATO" in fuente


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
