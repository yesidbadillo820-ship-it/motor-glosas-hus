"""Lo facturado por debajo de lo pactado lo escribe el motor, sin IA (MG-28).

Yesid, 25-11-2026, a «Cuando lo facturado está POR DEBAJO de lo pactado (…),
escribe la IA, y por eso salió con errores. ¿Qué hace el motor en ese caso?»:
«Lo escribe el motor (Recomendado)».

El caso: el TA0201 de la HUS0000577566 (FAMISANAR), facturado $ 522.000 y
pactado $ 609.600 en el anexo del contrato S-13-1-03-1-04958. La IA lo escribió
con la cláusula de trámite del contrato y sus normas derogadas, un «documento
solicitado» que nadie pidió y un código SOAT que no salía de ninguna parte.

Las mismas condiciones de la plantilla de «coincide exacto» (01-10-2026,
`test_coincide_exactamente_solo_con_valor_fijo.py`): valor pactado leído del
anexo del contrato que regía el día del servicio y lo facturado leído, no
supuesto. Además la fecha del servicio sale del RIPS (P-45): el texto afirma la
vigencia del contrato. Sin el RIPS, sigue la IA, como antes.

Las glosas son inventadas, sin pacientes.

30-11-2026, la malla del 18-11-2026: los dos contratos de COOSALUD rigen en
septiembre, y el motor solo hace la cuenta con el del régimen que diga el nombre.
La tarifa de estas pruebas es del contributivo (68001C00060340-24), y por eso la glosa
va a «COOSALUD CONTRIBUTIVO». El «otro contrato» sigue siendo el del subsidiado.
"""

from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace

import pytest

GLOSA = (
    "TA0201 - DIFERENCIA ENTRE EL VALOR FACTURADO Y EL VALOR PACTADO EN EL CONTRATO - CUPS "
    "903895 - CREATININA EN SUERO - VALOR OBJETADO: $ 6.300"
)
ESCRITO_IA = (
    "ESE HUS NO ACEPTA LA GLOSA TA0201 POR CONCEPTO DE TARIFAS. LA ENTIDAD NO PRECISA LA "
    "CUENTA CON QUE OBTIENE LA DIFERENCIA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL "
    "PAGO ÍNTEGRO DE LO FACTURADO."
)
POR_DEBAJO = "NO EXISTE, POR TANTO, MAYOR VALOR COBRADO"
RIPS = SimpleNamespace(
    fecha_ingreso=datetime(2026, 9, 10), tipo_atencion="HOSPITALIZACION", archivo="RIPS.json"
)


def _info(facturado: float = 10700.0, reconocido: float = 4400.0, **cambios) -> dict:
    """Una tarifa de valor fijo del anexo vigente de COOSALUD, como la deja el lookup."""
    tarifa = {
        "eps": "COOSALUD",
        "codigo_cups": "903895",
        "descripcion": "CREATININA EN SUERO",
        "contrato_numero": "68001C00060340-24",
        "valor_pactado": 17000.0,
        "tipo_tarifa": "VALOR_FIJO",
        "factor_ajuste": 0.0,
        "modalidad": "VALOR FIJO",
        "fuente_archivo": "coosalud_anexo1.xlsx",
        "vigencia_desde": "2024-05-01",
        "vigencia_hasta": "2027-04-30",
    }
    tarifa.update(cambios.pop("tarifa", {}))
    info = {
        "encontrada": True,
        "tarifa_verificada": True,
        "facturado_asumido": False,
        "valor_facturado": facturado,
        "valor_objetado": 6300.0,
        "valor_reconocido": reconocido,
        "valor_pactado_calc": 17000.0,
        "recomendacion": {"accion": "DEFENDER_TOTAL"},
        "tarifa": tarifa,
    }
    info.update(cambios)
    return info


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


async def _motor(monkeypatch, info_tarifa: dict, rips=RIPS) -> tuple[str, int, object]:
    """(el dictamen, cuántas veces se llamó a la IA, el resultado)."""
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: rips)
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    llamadas: list[str] = []

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        llamadas.append(codigo)
        return (
            "<paciente>N/A</paciente><accion>DEFENDER_TOTAL</accion>"
            f"<argumento>{ESCRITO_IA}</argumento>",
            "stub",
        )

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    data = GlosaInput(
        eps="COOSALUD CONTRIBUTIVO",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=GLOSA,
        valor_aceptado="0",
        numero_factura="HUS0000999931",
        fecha_radicacion="2026-09-15",
    )
    r = await gs.GlosaService(groq_api_key=None).analizar(
        data, contratos_db={}, info_tarifa=info_tarifa
    )
    return r.dictamen or "", len(llamadas), r


@pytest.mark.asyncio
async def test_por_debajo_de_lo_pactado_lo_escribe_el_motor(monkeypatch):
    dictamen, llamadas, r = await _motor(monkeypatch, _info())
    assert llamadas == 0, "con lo facturado por debajo de lo pactado no se llama a la IA"
    assert POR_DEBAJO in dictamen
    # La cuenta comprobada del motor: lo pactado, lo facturado y lo reconocido.
    assert "$ 17.000" in dictamen
    assert "$ 10.700, ES INFERIOR AL PACTADO" in dictamen
    assert "LA ENTIDAD RECONOCIÓ $ 4.400, $ 12.600 POR DEBAJO DE LO PACTADO" in dictamen
    assert "SE SOLICITA EL DESGLOSE ARITMÉTICO DE LOS $ 6.300 OBJETADOS" in dictamen
    assert "EL PAGO DE LOS $ 6.300 OBJETADOS" in dictamen
    assert "COINCIDE EXACTAMENTE" not in dictamen
    assert "TARIFA POR DEBAJO DE LO PACTADO" in dictamen


@pytest.mark.asyncio
async def test_el_escrito_no_lleva_lo_que_tumbo_al_de_la_ia(monkeypatch):
    """Lo que traía el TA0201 de FAMISANAR que escribió la IA."""
    dictamen, _, r = await _motor(monkeypatch, _info())
    for frase in ("3047", "4331", "2275", "DOCUMENTO SOLICITADO", "CÓDIGO SOAT"):
        assert frase not in dictamen, frase
    assert not getattr(r, "bloqueado_para_radicar", False), getattr(r, "motivos_bloqueo", None)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "info,rips",
    [
        # Sin el RIPS la fecha es la del formulario: no se afirma la vigencia (P-45).
        (_info(), None),
        # Lo facturado no se leyó: se supuso igual a lo objetado.
        (_info(facturado=6300.0, facturado_asumido=True), RIPS),
        # El anexo venció antes del servicio.
        (_info(tarifa={"vigencia_hasta": "2026-04-30"}), RIPS),
        # El anexo es de otro contrato del mismo pagador.
        (_info(tarifa={"contrato_numero": "68001S00060339-24"}), RIPS),
        # Lo facturado pasa lo pactado: eso lo decide el auditor.
        (_info(facturado=18000.0, reconocido=0.0), RIPS),
    ],
    ids=["sin_rips", "facturado_supuesto", "anexo_vencido", "otro_contrato", "por_encima"],
)
async def test_sin_cuenta_comprobada_sigue_la_ia(monkeypatch, info, rips):
    dictamen, llamadas, _ = await _motor(monkeypatch, info, rips=rips)
    assert POR_DEBAJO not in dictamen
    assert llamadas, "la glosa la contesta la IA"


@pytest.mark.asyncio
async def test_lo_exacto_sigue_con_su_texto(monkeypatch):
    """«Coincide exacto» (01-10-2026) no cambia."""
    dictamen, llamadas, _ = await _motor(monkeypatch, _info(facturado=17000.0, reconocido=0.0))
    assert llamadas == 0
    assert "COINCIDE EXACTAMENTE CON LA TARIFA PACTADA" in dictamen
    assert POR_DEBAJO not in dictamen
