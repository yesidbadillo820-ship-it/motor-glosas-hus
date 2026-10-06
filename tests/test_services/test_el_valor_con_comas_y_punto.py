"""El valor escrito con comas de miles y punto decimal sale en pesos colombianos (06-10-2026).

Caso N17 de la batería nueva de la IA, en el ensayo del 06-10 en el PC, 3 de 3
vueltas: la glosa decía «Valor objetado: $1,234,500.00» y el escrito salió con
«$ 1,234,500.00». Lo correcto es $ 1.234.500. No dependía de la IA: la función que
pasa el valor a pesos colombianos (`_en_pesos_colombianos`) solo conocía las comas
de miles sin decimales («1,500,000») y devolvía tal cual todo lo demás.

Decisión de Yesid del 06-10 («Sí, sin adivinar»):

- Se convierte solo lo que no deja duda: comas de miles con punto decimal
  («1,234,500.00») y cifras con punto decimal («1234500.50»). Un punto de miles
  siempre lleva tres cifras detrás; una o dos cifras después del punto son
  centavos.
- Los centavos en cero se quitan. Los que no son cero se conservan, con coma: la
  lección del 21-08 es que perder centavos es cambiar el valor.
- Lo que no se puede leer sin adivinar («1.234,567.00», «1.500.00») no se toca, y
  el escrito queda NO LISTO con el motivo, para que el auditor ponga la cifra.
"""

from __future__ import annotations

import pytest

import app.services.glosa_service as gs

N17 = (
    "TA0801 - EL VALOR FACTURADO SUPERA LA TARIFA PACTADA - CUPS 883101 - "
    "RESONANCIA MAGNETICA DE CEREBRO - Valor objetado: $1,234,500.00"
)


class TestSeConvierteLoQueNoDejaDuda:
    @pytest.mark.parametrize(
        "crudo, esperado",
        [
            ("1,234,500.00", "$ 1.234.500"),
            ("1,234,500.0", "$ 1.234.500"),
            ("1,234,500.50", "$ 1.234.500,50"),
            ("1,234,500.5", "$ 1.234.500,50"),
            ("4,500.00", "$ 4.500"),
            ("1234500.00", "$ 1.234.500"),
            ("85000.5", "$ 85.000,50"),
        ],
    )
    def test_queda_en_pesos_colombianos(self, crudo, esperado):
        assert gs._en_pesos_colombianos(crudo) == esperado

    def test_el_caso_n17_de_la_bateria(self):
        assert gs.GlosaService(groq_api_key=None)._extraer_valor(N17) == "$ 1.234.500"


class TestLoQueYaSaliaBienNoCambia:
    @pytest.mark.parametrize(
        "crudo, esperado",
        [
            ("796600", "$ 796.600"),
            ("150.000", "$ 150.000"),
            ("6.434.900.", "$ 6.434.900"),
            ("1,500,000", "$ 1.500.000"),
            ("1.234.567,89", "$ 1.234.567,89"),
            ("150,50", "$ 150,50"),
            ("", "$ 0.00"),
        ],
    )
    def test_igual_que_antes(self, crudo, esperado):
        assert gs._en_pesos_colombianos(crudo) == esperado


class TestLoQueDejaDudaNoSeAdivina:
    @pytest.mark.parametrize("crudo", ["1.234,567.00", "1.500.00", "12,34,567", "1,2345.00"])
    def test_no_se_convierte_y_se_reconoce_como_dudoso(self, crudo):
        valor = gs._en_pesos_colombianos(crudo)
        assert valor == f"$ {crudo}"
        assert gs._valor_sin_formato_claro(valor) == crudo

    @pytest.mark.parametrize(
        "valor",
        [
            "$ 1.234.500",
            "$ 1.234.500,50",
            "$ 796.600",
            "$ 150,50",
            "$ 4.500",
            "$ 85",
            "$ 0.00",
            "",
            None,
        ],
    )
    def test_los_formatos_colombianos_no_son_dudosos(self, valor):
        assert gs._valor_sin_formato_claro(valor) == ""


# ── El motor completo, con la IA de mentiras ───────────────────────────
ESCRITO = (
    "LA E.S.E. HOSPITAL UNIVERSITARIO DE SANTANDER NO ACEPTA LA GLOSA. LA ENTIDAD NO "
    "SEÑALA CON QUÉ TARIFA CALCULA LA DIFERENCIA, COMO LO EXIGE EL MANUAL ÚNICO DE "
    "GLOSAS, DEVOLUCIONES Y RESPUESTAS. EN CONSECUENCIA, SE SOLICITA EL LEVANTAMIENTO "
    "DE LA GLOSA."
)


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


async def _motor(monkeypatch, glosa: str) -> dict:
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        return f"<paciente>N/A</paciente><argumento>{ESCRITO}</argumento>", "stub"

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    data = GlosaInput(
        eps="COMPENSAR",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS9950170000",
    )
    resultado = await gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={})
    return resultado if isinstance(resultado, dict) else resultado.model_dump()


_MOTIVO = "El valor de la glosa no se puede leer sin adivinar"


@pytest.mark.asyncio
async def test_el_n17_sale_con_la_cifra_en_pesos_colombianos(monkeypatch):
    r = await _motor(monkeypatch, N17)
    assert r["valor_objetado"] == "$ 1.234.500"
    assert "1,234,500" not in (r.get("dictamen") or "")
    assert _MOTIVO not in (r.get("motivos_bloqueo") or [])


@pytest.mark.asyncio
async def test_un_valor_que_no_se_puede_leer_deja_el_escrito_no_listo(monkeypatch):
    glosa = N17.replace("$1,234,500.00", "$1.234,567.00")
    r = await _motor(monkeypatch, glosa)
    assert r["valor_objetado"] == "$ 1.234,567.00"
    assert r["bloqueado_para_radicar"] is True
    assert _MOTIVO in (r.get("motivos_bloqueo") or [])
    assert "1.234,567.00" in r["dictamen"]
