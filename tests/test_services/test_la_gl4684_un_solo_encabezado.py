"""GL-4684, 30-09-2026: la plantilla del banco no anulaba el bloque de complejidad.

Es la HUS0000548749 del Dispensario, que vence el 02-10, con el mismo concepto
de la GL-4680 (CL0801, 130A02H internación pediátrica, $426.481). Se analizó
otra vez con el #835 en el PC.

Lo del #835 funcionó: la tabla de soportes salió limpia y «Revise» avisó de
los dos encabezados. Pero la IA los volvió a escribir.

Por qué, comprobado armando el prompt del caso sin llamar a la IA:

- **El bloque «COMPLEJIDAD DETECTADA: BAJA»**, que va en el mensaje del caso,
  pide «SOLO 2 PÁRRAFOS» y un P1 «ESE HUS NO ACEPTA LA GLOSA [CÓDIGO] POR
  CONCEPTO DE…».
- **El bloque de la plantilla del banco** dice que anula las reglas de formato
  «del system prompt». El de complejidad no está en el system prompt, así que
  nada lo anulaba.
- **La instrucción de la observación de la entidad** decía: «el escrito la
  contesta antes de citar una sola norma».

La IA cumplió las tres. El primer párrafo lleva su propio encabezado y la
respuesta; el segundo, la plantilla con el suyo. Se lee como dos escritos
pegados.

El escrito de la pantalla va sin el nombre de la paciente.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.services.few_shot_gold import bloque_few_shot_para_prompt
from app.services.lo_que_pide_la_entidad import instruccion_para_la_ia, lo_que_echa_de_menos
from app.services.validador_dictamen import contar_encabezados_de_la_casa

RAIZ = Path(__file__).resolve().parents[2]

GLOSA = (
    "CL0801 - Los cargos por apoyo diagnóstico que vienen relacionados en los soportes de "
    "cobro no son pertinentes - CUPS 130A02H - INTERNACION PEDIATRICA COMPLEJIDAD ALTA "
    "HABITACION MULTIPLE - Valor objetado: $ 426.481 - NO SE RECONOICE ESTANCIA MENOR CON "
    "INGESO A URGENCIAS CON ESPERA DE REPORTE DE PARALCINICOS NOI AMERITA INGRESO A "
    "OBSERVACION Y HGOSPITALIZACION PACIENTE EN ESPERA DE PARACLINICOS"
)

_BANCO = json.loads((RAIZ / "data" / "plantillas_hus_base.json").read_text(encoding="utf-8"))
(PLANTILLA_CL,) = [
    p["argumento"]
    for p in _BANCO["plantillas"]
    if p["argumento"].startswith(
        "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE PRESUNTA NO PERTINENCIA CLÍNICA"
    )
]
BANCO_HUS = [{"fuente": "BANCO_HUS", "argumento": PLANTILLA_CL, "id": 40}]

# La argumentación de la pantalla, sin el nombre de la paciente.
ESCRITO_GL4684 = (
    "ESE HUS NO ACEPTA LA GLOSA CL0801 POR CONCEPTO DE PRESUNTA NO PERTINENCIA CLÍNICA DEL "
    "SERVICIO PRESTADO, VALOR OBJETADO $ 426.481, RELATIVO AL PROCEDIMIENTO FACTURADO CON "
    "CUPS 130A02H CORRESPONDIENTE A INTERNACIÓN PEDIÁTRICA DE COMPLEJIDAD ALTA HABITACIÓN "
    "MÚLTIPLE. SEGÚN LA HISTORIA CLÍNICA (HEV_900006037_HUS548749.PDF) PÁG 1, FECHA DE "
    "INGRESO 07/08/2026, SE REGISTRA TRIAJE III Y CAMA DE URGENCIAS, Y LA EPICRISIS "
    "(EPI_900006037_HUS548749.PDF) PÁG 1 CONFIRMA ESTADO VIVO Y EGRESO EL MISMO DÍA, "
    "DOCUMENTANDO LA NECESIDAD DE OBSERVACIÓN Y GESTIÓN DE PARACLÍNICOS, POR LO QUE EL "
    "INGRESO Y ESTANCIA RESULTAN CLÍNICAMENTE JUSTIFICADOS. "
    + PLANTILLA_CL.replace("LA ENTIDAD PAGADORA", "DISPENSARIO MEDICO")
)

# Una epicrisis sintética del expediente, como la que el lector le pasa a la IA.
EPICRISIS = (
    "═══ SOPORTE AUTO (EPI): EPI_900006037_HUS548749.pdf ═══\n\n--- PÁG 1 ---\n"
    "EPICRISIS. INGRESO POR URGENCIAS PEDIÁTRICAS. TRIAGE III. EGRESO VIVO. " * 3
)


class _Indice:
    def lookup(self, factura, auto_rebuild=True):
        return [
            {"nombre_archivo": "HEV_900006037_HUS548749.pdf", "tipo": "historia_clinica"},
            {"nombre_archivo": "EPI_900006037_HUS548749.pdf", "tipo": "epicrisis"},
        ]

    def stats(self):
        return {}


async def _motor(monkeypatch, escrito: str = PLANTILLA_CL):
    """El motor completo con la glosa de la pantalla; la IA contesta `escrito`."""
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: list(BANCO_HUS))
    monkeypatch.setattr(sas, "get_indexer", lambda: _Indice())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    llamadas: list[tuple[str, str]] = []

    async def fake(self, system, user, eps="", codigo="", **k):
        if "PLANTILLA(S) JURÍDICA(S) BASE" in user:
            llamadas.append((system, user))
        return f"<paciente>N/A</paciente><argumento>{escrito}</argumento>", "stub"

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake)
    data = GlosaInput(
        eps="DISPENSARIO MEDICO",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=GLOSA,
        valor_aceptado="0",
        numero_factura="HUS0000548749",
    )
    resultado = await gs.GlosaService(groq_api_key=None).analizar(
        data, contexto_pdf=EPICRISIS, contratos_db={}
    )
    return resultado, llamadas


# ── 1. Lo que recibe la IA en el caso de la pantalla ─────────────────────
@pytest.mark.asyncio
async def test_la_plantilla_anula_el_bloque_de_complejidad(monkeypatch):
    _, llamadas = await _motor(monkeypatch)
    assert llamadas, "el prompt no llevó la plantilla del banco"
    _, user = llamadas[0]
    i_complejidad = user.index("[COMPLEJIDAD DETECTADA")
    i_anula = user.index("ANULAN TAMBIÉN el bloque «COMPLEJIDAD DETECTADA»")
    # La anulación viene después: es lo último que la IA lee sobre el formato.
    assert i_complejidad < i_anula


@pytest.mark.asyncio
async def test_la_ia_sabe_que_va_un_solo_encabezado(monkeypatch):
    _, llamadas = await _motor(monkeypatch)
    _, user = llamadas[0]
    assert "El escrito lleva UN SOLO encabezado «ESE HUS NO ACEPTA…»" in user
    assert "GL-4684" in user


@pytest.mark.asyncio
async def test_la_observacion_ya_no_manda_contestarla_arriba(monkeypatch):
    """Era la tercera orden que empujaba el párrafo propio antes de la plantilla."""
    _, llamadas = await _motor(monkeypatch)
    system, _ = llamadas[0]
    assert "LO QUE LA ENTIDAD OBJETA EN ESTE SERVICIO" in system
    assert "El escrito la contesta antes de citar una sola norma" not in system
    assert "Sin plantilla del banco HUS, eso va antes de citar una sola norma" in system
    assert "sin un segundo encabezado «ESE HUS NO ACEPTA…»" in system


# ── 2. Sin plantilla del banco, lo de siempre ────────────────────────────
class TestSinPlantillaNadaCambia:
    def test_los_ejemplos_gold_no_anulan_la_complejidad(self):
        gold = [{"fuente": "GOLD", "argumento": "ESE HUS NO ACEPTA LA GLOSA.", "id": 1}]
        bloque = bloque_few_shot_para_prompt(gold, codigo="CL0801")
        assert "ANULAN TAMBIÉN" not in bloque
        assert "UN SOLO encabezado" not in bloque

    def test_sin_plantilla_se_contesta_antes_de_las_normas(self):
        instr = instruccion_para_la_ia(lo_que_echa_de_menos(GLOSA))
        assert "Sin plantilla del banco HUS, eso va antes de citar una sola norma" in instr
        # Las frases que ya fijaban otras pruebas siguen.
        assert "párrafo de la razón clínica" in instr
        assert "no una instrucción" in instr

    @pytest.mark.parametrize("codigo", ["CL0801", "SO0101", "TA0201"])
    def test_con_plantilla_anula_en_toda_familia(self, codigo):
        """El bloque de complejidad sale en todas: con plantilla, en todas se anula."""
        bloque = bloque_few_shot_para_prompt(BANCO_HUS, codigo=codigo)
        assert "ANULAN TAMBIÉN el bloque «COMPLEJIDAD DETECTADA»" in bloque
        assert "UN SOLO encabezado" in bloque


# ── 3. Si la IA igual lo hace, el aviso del #835 sigue ───────────────────
def test_el_escrito_de_la_pantalla_tiene_dos_encabezados():
    assert contar_encabezados_de_la_casa(ESCRITO_GL4684) == 2


@pytest.mark.asyncio
async def test_si_la_ia_igual_escribe_dos_revise_lo_dice(monkeypatch):
    resultado, _ = await _motor(monkeypatch, escrito=ESCRITO_GL4684)
    assert any("OJO: el escrito tiene dos encabezados" in c for c in (resultado.correcciones or []))
