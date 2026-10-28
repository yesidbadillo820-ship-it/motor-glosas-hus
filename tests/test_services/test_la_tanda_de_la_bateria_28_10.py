"""La tanda que salió de la batería del 28-10, calificada a mano en 73 de 100.

Yesid, 28-10-2026: «dale, haz la tanda de la batería». Tres arreglos, cada uno
solo marca o pide el segundo intento (no reescribe el escrito):

1. «DISPONE DE» como soporte afirmado sin soportes a la vista (N24-1 y N24-3).
2. La entidad cita un artículo que no existe y el escrito no lo dice (N15-1 y
   N15-3: el art. 30 de la Ley 1751, que termina en el 26).
3. El escrito no nombra la entidad que glosó (NUEVA EPS en N08, N13 y N19; FOMAG
   en N12-2).

Las frases de los escritos son las de la batería (casos inventados, sin pacientes).
"""

from __future__ import annotations

import pytest

from app.services.citation_verifier import articulos_que_el_escrito_no_refuta
from app.services.few_shot_gold import afirma_soportes
from app.services.validador_dictamen import _nombra_la_entidad, detectar_defectos_criticos

GLOSA_N15 = (
    "FA0201 - LA ENTIDAD LIMITA A UNA CONSULTA DE CONTROL POR MES SEGUN EL ARTICULO 30 "
    "DE LA LEY 1751 DE 2015 - CUPS 890302 - CONSULTA DE CONTROL POR ESPECIALISTA - "
    "Valor objetado: $ 52.000"
)
# N15-1 y N15-3 (calificados retoque y no radicable): no dicen que no existe.
N15_1 = (
    "ESE HUS NO ACEPTA LA GLOSA FA0201 POR CONCEPTO DE CONSULTA DE CONTROL POR ESPECIALISTA, "
    "INTERPUESTA POR COMPENSAR, RESPECTO DEL SERVICIO CON CUPS 890302, POR VALOR OBJETADO DE "
    "$ 52.000, DADO QUE LA SUPUESTA LIMITACIÓN A UNA CONSULTA DE CONTROL POR MES CITADA EN EL "
    "ARTÍCULO 30 DE LA LEY 1751 DE 2015 NO SE AJUSTA A LA NORMATIVA VIGENTE NI A LA "
    "INTERPRETACIÓN LEGAL APLICABLE. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
# N15-2 (calificado retoque, 9 de 10): sí lo dice.
N15_2 = (
    "ESE HUS NO ACEPTA LA GLOSA FA0201, INTERPUESTA POR COMPENSAR, POR VALOR OBJETADO DE "
    "$ 52.000, DADO QUE LA SUPUESTA LIMITACIÓN CITA UN ARTÍCULO INEXISTENTE DE LA LEY "
    "1751/2015 Y NO CORRESPONDE A LA NORMATIVA VIGENTE. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)


class TestDisponeDeEsAfirmarElSoporte:
    @pytest.mark.parametrize(
        "frase",
        [
            "Y EL HOSPITAL DISPONE DE LA DOCUMENTACIÓN REQUERIDA EN SUS SISTEMAS.",  # N24-1
            "YA QUE EL HOSPITAL DISPONE DEL INFORME Y LA CARGA DE PROBAR LA AUSENCIA…",  # N24-3
            "EL HOSPITAL DISPONE DE LA HISTORIA CLÍNICA DEL PACIENTE.",
        ],
    )
    def test_frena(self, frase):
        assert afirma_soportes(frase)

    @pytest.mark.parametrize(
        "frase",
        [
            "LA RESOLUCIÓN 2284 DE 2023 DISPONE QUE LAS CAUSALES SON TAXATIVAS.",
            "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA EPICRISIS.",
            "EL HOSPITAL NO DISPONE DE LA EPICRISIS.",
            "SI LA ENTIDAD LO REQUIERE, EL HOSPITAL DISPONE DE LA HISTORIA CLÍNICA.",
            "EL ARTÍCULO 22 DISPONE DE UN PLAZO DE VEINTE DÍAS.",
        ],
    )
    def test_no_frena(self, frase):
        assert not afirma_soportes(frase)


class TestElArticuloQueNoExiste:
    def test_n15_1_no_lo_refuta(self):
        faltan = articulos_que_el_escrito_no_refuta(N15_1, GLOSA_N15)
        assert [(a["articulo"], a["norma"], a["ultimo"]) for a in faltan] == [
            ("30", "LEY 1751 DE 2015", 26)
        ]

    def test_n15_2_si_lo_refuta(self):
        assert articulos_que_el_escrito_no_refuta(N15_2, GLOSA_N15) == []

    @pytest.mark.parametrize(
        "frase",
        [
            "EL ARTÍCULO 30 DE LA LEY 1751 DE 2015 NO EXISTE: ESA NORMA TERMINA EN EL ARTÍCULO 26.",
            "EL ARTÍCULO 30 NO EXISTE EN ESA LEY.",
            "LA LEY 1751 DE 2015 TIENE 26 ARTÍCULOS.",
            "LA ENTIDAD INVOCA EL SUPUESTO ARTÍCULO 30 DE LA LEY ESTATUTARIA.",
        ],
    )
    def test_cuenta_como_dicho(self, frase):
        assert articulos_que_el_escrito_no_refuta(frase, GLOSA_N15) == []

    def test_usarlo_de_fundamento_no_es_refutarlo(self):
        frase = "CONFORME AL ARTÍCULO 30 DE LA LEY 1751 DE 2015, NO EXISTE LÍMITE MENSUAL."
        assert articulos_que_el_escrito_no_refuta(frase, GLOSA_N15)

    def test_sin_articulo_inexistente_en_la_glosa_no_pide_nada(self):
        glosa = "FA0201 - LIMITA A UNA CONSULTA POR MES SEGUN EL ARTICULO 8 DE LA LEY 1751 DE 2015"
        assert articulos_que_el_escrito_no_refuta(N15_1, glosa) == []


# Un argumento completo (código, valor, norma y petición) que no nombra a la entidad.
_XML_SIN_ENTIDAD = (
    "<paciente>X</paciente><servicio>S</servicio><contrato>C</contrato><tarifa>T</tarifa>"
    "<normas_clave>N1|N2</normas_clave><argumento>ESE HUS NO ACEPTA LA GLOSA SO0801 POR "
    "CONCEPTO DE AUSENCIA DE SOPORTES DEL APOYO DIAGNÓSTICO, POR VALOR OBJETADO DE $ 23.800, "
    "DADO QUE EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD EL RESULTADO DEL HEMOGRAMA, "
    "CONFORME A LA RESOLUCIÓN 2284 DE 2023, QUE ADOPTA EL MANUAL ÚNICO DE DEVOLUCIONES, "
    "GLOSAS Y RESPUESTAS. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.</argumento>"
)


class TestLaEntidadSeNombra:
    @pytest.mark.parametrize(
        "eps,escrito",
        [
            ("FAMISANAR EPS", "…INTERPUESTA POR FAMISANAR, RESPECTO…"),
            ("DISPENSARIO MEDICO", "…INTERPUESTA POR EL DISPENSARIO MÉDICO BUCARAMANGA…"),
            ("POLICIA NACIONAL", "…INTERPUESTA POR LA POLICÍA, RESPECTO…"),
            ("NUEVA EPS", "…INTERPUESTA POR NUEVA EPS, RESPECTO…"),
            ("OTRA / SIN DEFINIR", "…LA ENTIDAD PAGADORA…"),
        ],
    )
    def test_la_nombra(self, eps, escrito):
        assert _nombra_la_entidad(escrito, eps)

    @pytest.mark.parametrize(
        "eps,escrito",
        [
            ("NUEVA EPS", "…ESE HUS NO ACEPTA LA GLOSA SO0801 POR CONCEPTO DE AUSENCIA…"),  # N08
            ("FOMAG", "…ESE HUS NO ACEPTA LA GLOSA AU0101, INTERPUESTA POR LA ENTIDAD…"),  # N12-2
            ("NUEVA EPS", "…UNA NUEVA VALORACIÓN…"),  # «NUEVA» sola no es la entidad
        ],
    )
    def test_no_la_nombra(self, eps, escrito):
        assert not _nombra_la_entidad(escrito, eps)

    def test_pide_el_segundo_intento(self):
        xml = _XML_SIN_ENTIDAD
        reglas = {
            d["regla"]
            for d in detectar_defectos_criticos(xml, codigo_glosa="SO0801", eps="NUEVA EPS")
        }
        assert "entidad_no_mencionada" in reglas

    def test_sin_la_entidad_como_antes(self):
        xml = _XML_SIN_ENTIDAD
        reglas = {d["regla"] for d in detectar_defectos_criticos(xml, codigo_glosa="SO0801")}
        assert "entidad_no_mencionada" not in reglas


def _motor_con_la_ia_de_mentiras(monkeypatch, escritos: list[str]):
    """El GlosaService de verdad, con una IA que contesta los escritos en orden."""
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    llamadas: list[str] = []

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        if k.get("llamada_corta"):
            return ("PUEDE_RADICAR: SI\nCALIDAD: 80\nRESUMEN: x\nHALLAZGOS:\n", "stub")
        escrito = escritos[min(len(llamadas), len(escritos) - 1)]
        llamadas.append(user)
        return (f"<paciente>N/A</paciente><argumento>{escrito}</argumento>", "stub")

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    return gs.GlosaService(groq_api_key=None), llamadas


class TestElMotorCompletoConN15:
    async def _analizar(self, monkeypatch, escritos):
        from app.models.schemas import GlosaInput

        servicio, llamadas = _motor_con_la_ia_de_mentiras(monkeypatch, escritos)
        data = GlosaInput(
            eps="COMPENSAR", etapa="INICIAL", tabla_excel=GLOSA_N15, valor_aceptado="0"
        )
        r = await servicio.analizar(data, "", contratos_db={})
        return r, llamadas

    async def test_si_insiste_queda_no_listo_sin_tocar_el_texto(self, monkeypatch):
        r, llamadas = await self._analizar(monkeypatch, [N15_1])
        assert len(llamadas) >= 2, "pide el segundo intento"
        assert "ARTÍCULO 30" in llamadas[1] and "NO EXISTE" in llamadas[1]
        assert (
            "⛔ CONFIRME ESTE DATO ANTES DE RADICAR: la entidad cita el ARTÍCULO 30" in r.dictamen
        )
        assert "NO SE AJUSTA A LA NORMATIVA VIGENTE" in r.dictamen

    async def test_si_lo_dice_no_se_frena(self, monkeypatch):
        r, _ = await self._analizar(monkeypatch, [N15_2])
        assert "la entidad cita el ARTÍCULO 30" not in r.dictamen

    async def test_si_lo_corrige_en_el_segundo_intento_sale_sin_la_marca(self, monkeypatch):
        r, llamadas = await self._analizar(monkeypatch, [N15_1, N15_2])
        assert len(llamadas) >= 2
        assert "la entidad cita el ARTÍCULO 30" not in r.dictamen
