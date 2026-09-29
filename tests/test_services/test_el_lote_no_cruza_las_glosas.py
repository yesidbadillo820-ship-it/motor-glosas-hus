"""Un lote que analiza varias glosas a la vez con el mismo servicio no las cruza.

25-09-2026, segunda pasada de la revisión de la fecha del RIPS. Para leer el
RIPS sin congelar el motor, la fecha del servicio se lee con `await` en un hilo
aparte. Puesto a mitad del análisis, ese `await` le cedía el turno a otra glosa
del mismo lote, porque /glosas/generar-lote y el lote de Salud Total usan un
solo GlosaService para todas. La otra glosa le cambiaba a esta los
subconceptos que el servicio guarda mientras analiza:

- el prompt de una SO0101 salió con las objeciones de una AU0201
  («HABITACION COBRADA COMO SUITE», «OXIGENO»);
- una glosa del Dispensario con tres objeciones, que va por la IA, salió con
  el texto canónico, que refuta una y calla las otras dos.

Ahora la fecha se lee al empezar, antes de escribir nada en el servicio.
"""

from __future__ import annotations

import asyncio
from datetime import date

import pytest

ARGUMENTO = (
    "ESE HUS NO ACEPTA LA GLOSA. EL SERVICIO SE PRESTÓ CONFORME A LA ORDEN MÉDICA Y ESTÁ "
    "DEBIDAMENTE SOPORTADO EN LA HISTORIA CLÍNICA DEL PACIENTE, QUE REGISTRA LA INDICACIÓN Y "
    "LA EVOLUCIÓN. EN ESE ORDEN DE IDEAS, SE SOLICITA RESPETUOSAMENTE EL LEVANTAMIENTO DE LA "
    "GLOSA."
)
SIMPLE = "SO0101 - NO SE ANEXA LA HISTORIA CLINICA DEL SERVICIO - Valor objetado: $ 20.000"
TRES_OBJECIONES = (
    "AU0201 - 1) AUTORIZACION: DIAS DE ESTANCIA SIN AUTORIZACION PREVIA. 2) HABITACION "
    "COBRADA COMO SUITE. 3) OXIGENO LIQUIDADO POR HORA - Valor objetado: $ 90.000"
)
DISPENSARIO_TRES = (
    "TA0201 - SE LIQUIDA POR TARIFA SOAT POR AGOTAMIENTO PRESUPUESTAL. 1) TARIFA: SE LIQUIDA "
    "POR SOAT. 2) AUTORIZACION: DIAS DE ESTANCIA SIN AUTORIZACION PREVIA. 3) INSUMOS NO "
    "PACTADOS - Valor objetado: $ 50.000"
)
MODELO = "groq/openai/gpt-oss-120b"


@pytest.fixture
def lote(monkeypatch):
    """(servicio compartido, prompts por código): como /glosas/generar-lote."""
    import app.services.dictamen_directo as dd
    import app.services.validador_dictamen as vd
    from app.services.glosa_service import GlosaService

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(vd, "detectar_defectos_criticos", lambda *a, **k: [])
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    prompts: dict[str, str] = {}

    async def fake(self, system, user, eps="", codigo="", **k):
        if "BLOQUE 1: DATOS DEL CASO" in user:
            prompts["SO0101" if "SO0101" in user else "OTRA"] = user
        return (f"<argumento>{ARGUMENTO}</argumento>", MODELO)

    monkeypatch.setattr(GlosaService, "_llamar_ia", fake)
    return GlosaService(groq_api_key=None), prompts


def _glosa(texto: str, eps: str, radicacion: date, recepcion: date):
    from app.models.schemas import GlosaInput

    return GlosaInput(
        eps=eps,
        etapa="RESPUESTA A GLOSA",
        tabla_excel=texto,
        valor_aceptado="0",
        numero_factura="HUS0000538275",
        fecha_radicacion=radicacion,
        fecha_recepcion=recepcion,
    )


@pytest.mark.asyncio
async def test_una_glosa_no_se_lleva_las_objeciones_de_otra(lote):
    servicio, prompts = lote
    fechas = (date(2026, 3, 2), date(2026, 3, 20))
    await asyncio.gather(
        servicio.analizar(_glosa(SIMPLE, "NUEVA EPS", *fechas), contexto_pdf="", contratos_db={}),
        servicio.analizar(
            _glosa(TRES_OBJECIONES, "NUEVA EPS", *fechas), contexto_pdf="", contratos_db={}
        ),
    )
    so = prompts["SO0101"].upper()
    assert "HABITACION COBRADA COMO SUITE" not in so
    assert "OXIGENO" not in so
    # La otra conserva las suyas.
    assert "HABITACION COBRADA COMO SUITE" in prompts["OTRA"].upper()


@pytest.mark.asyncio
async def test_la_del_dispensario_con_tres_objeciones_sigue_yendo_a_la_ia(lote):
    servicio, _ = lote
    fechas = (date(2026, 4, 2), date(2026, 4, 20))
    tres, _ = await asyncio.gather(
        servicio.analizar(
            _glosa(DISPENSARIO_TRES, "DISPENSARIO MEDICO", *fechas),
            contexto_pdf="",
            contratos_db={},
        ),
        servicio.analizar(
            _glosa(SIMPLE, "DISPENSARIO MEDICO", *fechas), contexto_pdf="", contratos_db={}
        ),
    )
    assert tres.modelo_ia == MODELO  # sola también va por la IA
    assert "7.141 ÍTEMS TARIFADOS" not in (tres.dictamen or "")


@pytest.mark.asyncio
async def test_la_factura_de_compra_no_abre_otra_espera_a_mitad_del_analisis(lote, monkeypatch):
    """29-09-2026, revisión del texto del 17-09 (factura de compra).

    Para saber qué anexo de soportes rige, el motor lee la fecha de ingreso del
    RIPS aunque el formulario traiga fechas. La primera versión la leía con un
    `await` a mitad del análisis, y la otra glosa del lote le cambiaba a esta
    los subconceptos: el escrito del Dispensario salía con «Conceptos SIN
    responder» de otra glosa. Ahora se lee al empezar, con la otra fecha.
    """
    from datetime import datetime

    import app.services.glosa_service as gs
    from app.services.rips_fechas_atencion import FechasAtencion
    from tests.test_services.test_la_factura_de_compra_del_17_09 import FMO01718

    rips = FechasAtencion(
        factura="HUS0000548636",
        fecha_ingreso=datetime(2026, 8, 11),
        tipo_atencion="HOSPITALIZACION",
        archivo="RIPS_900006037_HUS548636.json",
    )
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: rips)
    servicio, prompts = lote
    fechas = (date(2026, 8, 20), date(2026, 9, 9))
    fmo, _ = await asyncio.gather(
        servicio.analizar(
            _glosa(FMO01718, "DISPENSARIO MEDICO", *fechas), contexto_pdf="", contratos_db={}
        ),
        servicio.analizar(
            _glosa(TRES_OBJECIONES, "NUEVA EPS", *fechas), contexto_pdf="", contratos_db={}
        ),
    )
    assert fmo.modelo_ia == "texto_fijo"
    assert "HABITACION COBRADA COMO SUITE" not in (fmo.dictamen or "").upper()
    assert "SIN responder" not in (fmo.dictamen or "")
    # Y la otra conserva las suyas.
    assert "HABITACION COBRADA COMO SUITE" in prompts["OTRA"].upper()
