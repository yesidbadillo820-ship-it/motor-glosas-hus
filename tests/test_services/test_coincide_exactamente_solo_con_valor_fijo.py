"""«COINCIDE EXACTAMENTE CON LA TARIFA PACTADA», solo cuando es verdad (01-10-2026).

Aprobado por Yesid después de la batería de la IA. El texto fijo de tarifas
(`generar_texto_tarifa_match`) se escribe sin IA cuando lo facturado es igual a
lo pactado. Pero:

- con un contrato «SOAT −X %» sin la base SOAT del servicio,
  `evaluar_glosa_tarifa` saca la base de lo facturado, y «lo pactado» sale
  igual a lo facturado por construcción: «coincidía» siempre;
- cuando la glosa no trae lo facturado, el motor lo supone igual a lo objetado,
  y el texto afirmaba «EL VALOR FACTURADO ($ X) COINCIDE EXACTAMENTE» con un
  número que nadie leyó;
- con el 0,5 % de tolerancia, $16.950 contra $17.000 «coincidía exactamente».

Ahora el texto va solo con un valor fijo leído del anexo del contrato que regía
el día del servicio (`generador.tarifas.tarifa_pactada_comprobada`, la misma
regla de la cuenta de tarifa), con lo facturado leído y exacto a un peso. Si
no, contesta la IA y la cuenta la mira el auditor.

Las glosas son inventadas, sin pacientes.

30-11-2026, la malla del 18-11-2026: los dos contratos de COOSALUD rigen en
septiembre, y el motor solo hace la cuenta con el del régimen que diga el nombre.
La tarifa de estas pruebas es del contributivo (68001C00060340-24), y por eso la glosa
va a «COOSALUD CONTRIBUTIVO». El «otro contrato» sigue siendo el del subsidiado.
"""

from __future__ import annotations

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
COINCIDE = "COINCIDE EXACTAMENTE CON LA TARIFA PACTADA"


def _info(facturado: float = 17000.0, **cambios) -> dict:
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
        "valor_reconocido": 0.0,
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


async def _motor(monkeypatch, info_tarifa: dict) -> tuple[str, int]:
    """(el dictamen, cuántas veces se llamó a la IA)."""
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
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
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
    return r.dictamen or "", len(llamadas)


@pytest.mark.asyncio
async def test_valor_fijo_del_contrato_vigente_sigue_saliendo_sin_ia(monkeypatch):
    """El caso para el que existe: lo facturado leído es lo pactado del anexo."""
    dictamen, llamadas = await _motor(monkeypatch, _info())
    assert COINCIDE in dictamen
    assert llamadas == 0


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "info",
    [
        # «SOAT −15 %» sin la base del servicio: lo pactado sale de lo facturado.
        _info(tarifa={"tipo_tarifa": "SOAT_PORCENTAJE", "factor_ajuste": -15.0}),
        # Lo facturado no se leyó: se supuso igual a lo objetado.
        _info(facturado=6300.0, facturado_asumido=True, valor_pactado_calc=6300.0),
        # $50 de menos no es «exactamente».
        _info(facturado=16950.0),
        # El anexo venció antes del servicio (15-09-2026).
        _info(tarifa={"vigencia_hasta": "2026-04-30"}),
        # El anexo es de otro contrato del mismo pagador.
        _info(tarifa={"contrato_numero": "68001S00060339-24"}),
        # El catálogo oficial no es un valor pactado.
        _info(tarifa={"fuente_archivo": "Catálogo oficial HUS"}),
    ],
    ids=[
        "soat_porcentaje",
        "facturado_supuesto",
        "50_pesos_menos",
        "anexo_vencido",
        "otro_contrato",
        "catalogo",
    ],
)
async def test_sin_valor_comprobado_contesta_la_ia(monkeypatch, info):
    dictamen, llamadas = await _motor(monkeypatch, info)
    assert COINCIDE not in dictamen
    assert llamadas, "la glosa la contesta la IA"


def test_la_regla_es_la_misma_de_la_cuenta():
    """Una sola regla para «la tarifa pactada es $ X», no dos."""
    from datetime import date

    from app.services.generador.tarifas import cuenta_de_tarifa, tarifa_pactada_comprobada

    dia = date(2026, 9, 15)
    for info in (
        _info(),
        _info(tarifa={"tipo_tarifa": "SOAT_PORCENTAJE"}),
        _info(tarifa={"vigencia_hasta": "2026-04-30"}),
    ):
        comprobada = tarifa_pactada_comprobada(
            info, eps="COOSALUD CONTRIBUTIVO", fecha_servicio=dia
        )
        cuenta = cuenta_de_tarifa(info, "TA0201", eps="COOSALUD CONTRIBUTIVO", fecha_servicio=dia)
        assert comprobada is (cuenta is not None)
    # Sin la fecha del servicio no se sabe qué contrato regía.
    assert (
        tarifa_pactada_comprobada(_info(), eps="COOSALUD CONTRIBUTIVO", fecha_servicio=None)
        is False
    )
