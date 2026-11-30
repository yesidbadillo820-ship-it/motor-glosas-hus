"""La glosa de tarifa de FOMAG que no dice qué valor reconoce: el escrito lo arma el motor.

27-11-2026, FOMAG HUS0000580849 (TA0201, consulta 890282H, $ 117.300). Con la IA
salió un escrito que se contradecía: afirmaba que lo facturado «corresponde
exactamente» al Acta 012 con el −15 %, y en el mismo escrito citaba el −20 %. Los
$ 117.300 son la tarifa propia del HUS, y si FOMAG paga el −15 % o el −20 % no está
decidido (P-44). Yesid: «la idea es que todos estos arreglos por entidad queden
grabados en un buen pr donde se corrija todo porque los gestores que van a trabajar
como van a saber que efectivamente el escrito esta mal».

Se prueba con el motor completo (`GlosaService.analizar`) y la IA reemplazada:

1. la HUS0000580849 sale con el escrito del motor, sin llamar a la IA y LISTO;
2. el escrito defiende todo (MG-25) sin afirmar ninguna tarifa ni el −X %;
3. si FOMAG dice qué valor reconoce, escribe la IA, como antes;
4. otra entidad, con la misma frase, sigue como antes;
5. el generador solo, con sus casos borde.
"""

from __future__ import annotations

import asyncio

import pytest

from app.services import tarifa_sin_valor_reconocido as tsv

#: El texto que la pantalla le manda al motor por el renglón (`cargarConceptoDeFactura`).
GLOSA_FOMAG = (
    "TA0201 - Consulta, interconsulta o atención domiciliaria: el cargo presenta diferencias "
    "con los valores pactados o establecidos por la norma - CUPS 890282H - CONSULTA DE PRIMERA "
    "VEZ POR ESPECIALISTA EN OTORRINOLARINGOLOGIA - Valor objetado: $ 117.300 - El valor del "
    "servicio radicado 890282 con un valor de 117300 no corresponde con el acuerdo de "
    "voluntades 79206"
)

ESCRITO_DE_LA_IA = (
    "ESE HUS NO ACEPTA LA GLOSA TA0201. EL MONTO FACTURADO CORRESPONDE EXACTAMENTE A LA "
    "TARIFA DEL ACTA DE NEGOCIACIÓN TARIFARIA NO. 012, CON EL DESCUENTO DEL 15% SOBRE EL VALOR "
    "SOAT, RESULTANDO EN $ 117.300. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):  # noqa: ANN001, ARG002
        return []

    def stats(self):
        return {}


def _analizar(monkeypatch, glosa: str, *, eps: str = "FOMAG"):
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.multi_codigo as mc
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput
    from app.services.quality_gate.orchestrator import QualityGateResult

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    monkeypatch.setattr(mc, "registrar_estadistica_qg", lambda r: None)
    llamadas: list[str] = []

    async def fake_ia(self, system, user, eps="", codigo="", **k):  # noqa: ARG001
        llamadas.append(user)
        return (
            "<accion>DEFENDER_TOTAL</accion><contrato>CONTRATO 12076-359-2025</contrato>"
            f"<tarifa>SOAT -15%</tarifa><argumento>{ESCRITO_DE_LA_IA}</argumento>",
            "stub",
        )

    async def fake_qg(**kwargs):
        llamadas.append(kwargs.get("user_prompt", ""))
        return QualityGateResult(estado="APROBADO", dictamen_final=ESCRITO_DE_LA_IA, score_final=90)

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    data = GlosaInput(
        eps=eps,
        etapa="RESPUESTA A GLOSA",
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS0000580849",
        fecha_radicacion="2026-11-09",
    )
    r = asyncio.run(gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={}))
    return r, llamadas


class TestElMotorCompleto:
    def test_la_hus0000580849_sale_sin_la_ia(self, monkeypatch):
        from app.utils.html_a_texto import escrito_para_la_entidad

        r, llamadas = _analizar(monkeypatch, GLOSA_FOMAG)
        assert not llamadas, "la IA no tenía que escribir esta glosa"
        texto = escrito_para_la_entidad(r.dictamen)
        assert "ESE HUS NO ACEPTA LA GLOSA TA0201 INTERPUESTA POR LA ENTIDAD FOMAG" in texto
        assert "LA ENTIDAD OBJETA EL 100 % DEL SERVICIO SIN INDICAR EL VALOR QUE RECONOCE" in texto
        assert "MESA DE CONCILIACIÓN" in texto
        # Ninguna tarifa afirmada, ningún −X % (P-44), ningún documento.
        for no_va in (
            "CORRESPONDE EXACTAMENTE",
            "15%",
            "15 %",
            "20 %",
            "PACTADA SOAT",
            "FACTURA ELECTRÓNICA",
        ):
            assert no_va not in texto, no_va
        assert "CÓDIGO RESPUESTA: RE9901" in texto

    def test_sale_listo_para_radicar(self, monkeypatch):
        """Ninguna marca que bloquee, y las dos normas en el «Fundamento normativo»."""
        import app.services.glosa_service as gs

        from app.services.marcas_de_bloqueo import separar_datos_y_defectos

        r, _ = _analizar(monkeypatch, GLOSA_FOMAG)
        # Sin defectos. Lo que falta es un dato (aquí no hay expediente; en el PC sí).
        defectos, _datos = separar_datos_y_defectos(gs._bloqueos_para_radicar(r.dictamen, None))
        assert defectos == []
        assert "2 normas" in r.dictamen or "2 NORMAS" in r.dictamen.upper()

    def test_si_fomag_dice_que_reconoce_escribe_la_ia(self, monkeypatch):
        glosa = GLOSA_FOMAG + ", se reconoce $ 93.800"
        _, llamadas = _analizar(monkeypatch, glosa)
        assert llamadas, "con lo que reconoce, la glosa tenía que pasar por la IA"

    def test_otra_entidad_sigue_como_antes(self, monkeypatch):
        """NUEVA EPS, con la misma frase, sigue con lo suyo (aquí, su texto de sin
        contrato vigente): el escrito de FOMAG es solo para FOMAG."""
        r, _ = _analizar(monkeypatch, GLOSA_FOMAG, eps="NUEVA EPS")
        assert "SIN INDICAR EL VALOR QUE RECONOCE" not in (r.dictamen or "")


class TestElGenerador:
    def _escrito(self, glosa=GLOSA_FOMAG, **kw):
        base = dict(
            codigo="TA0201", entidad="FOMAG", valor_objetado="$ 117.300", factura="HUS0000580849"
        )
        base.update(kw)
        return tsv.escrito(glosa, **base)

    def test_el_texto_que_paso_los_frenos_el_27_11(self):
        r = self._escrito()
        assert r["argumento"].startswith(
            "ESE HUS NO ACEPTA LA GLOSA TA0201 INTERPUESTA POR FOMAG A LA FACTURA HUS0000580849, "
            "POR VALOR OBJETADO DE $ 117.300, RESPECTO DEL SERVICIO CONSULTA DE PRIMERA VEZ POR "
            "ESPECIALISTA EN OTORRINOLARINGOLOGIA (CUPS 890282; CÓDIGO PROPIO DEL HUS 890282H)."
        )
        assert "NO CORRESPONDE CON EL ACUERDO DE VOLUNTADES 79206" in r["argumento"]
        assert r["normas"] == "CÓDIGO CIVIL ART. 1602|CÓDIGO DE COMERCIO ART. 871"

    def test_pasa_los_frenos_de_corregir_a_mano(self):
        from types import SimpleNamespace

        from app.services.escrito_cambiado import revisar

        html = (
            '<div class="dictamen"><b>ARGUMENTACIÓN JURÍDICA</b><div style="white-space:pre-wrap;">'
            f"{self._escrito()['argumento']}</div></div>"
        )
        glosa = SimpleNamespace(
            texto_glosa_original=GLOSA_FOMAG,
            codigo_glosa="TA0201",
            eps="FOMAG",
            cups_servicio="890282H",
            servicio_descripcion="CONSULTA DE PRIMERA VEZ POR ESPECIALISTA EN OTORRINOLARINGOLOGIA",
            concepto_glosa="",
            valor_aceptado=0,
            estado="EN_REVISION",
            veredicto_soportes=None,
        )
        assert revisar(glosa, html, dictamen_anterior=html).motivos == []

    def test_si_objeta_una_parte_no_habla_del_100(self):
        r = self._escrito(valor_objetado="$ 23.460")
        assert "EL 100 %" not in r["argumento"] and "LA ENTIDAD OBJETA $ 23.460" in r["argumento"]

    @pytest.mark.parametrize(
        "cambio",
        [
            lambda g: g.replace(
                "no corresponde con el acuerdo de voluntades 79206", "no es pertinente"
            ),
            lambda g: g.replace("CUPS 890282H - ", ""),
            lambda g: g + ", valor contratado $ 93.800",
            lambda g: g.replace("TA0201", "LA MISMA GLOSA EN 3 RENGLONES DE LA FACTURA TA0201", 1),
        ],
        ids=["otra-frase", "sin-cups", "dice-lo-pactado", "un-grupo"],
    )
    def test_si_no_es_el_caso_escribe_la_ia(self, cambio):
        assert self._escrito(cambio(GLOSA_FOMAG)) is None

    def test_sin_valor_o_sin_causal_de_tarifa_tampoco(self):
        assert self._escrito(valor_objetado="") is None
        assert self._escrito(codigo="FA0105") is None


class TestElFrenoDelDescuentoDeFomag:
    """P-44: si FOMAG paga el SOAT −15 % o el −20 % no está decidido. El escrito que
    afirma alguno de los dos queda NO LISTO (`descuento_de_fomag_que_afirma`)."""

    @pytest.mark.parametrize(
        "frase",
        [
            "ESE HUS NO ACEPTA LA GLOSA, DE ACUERDO CON LA TARIFA PACTADA SOAT -15%, TARIFAS INSTITUCIONALES.",
            "EL MONTO CORRESPONDE A LA TARIFA DEL ACTA DE NEGOCIACIÓN TARIFARIA NO. 012, QUE APLICABA UN "
            "DESCUENTO DEL 15% SOBRE EL VALOR SOAT.",
            "LA MODALIDAD DE CONTRATACIÓN ES POR TARIFAS SOAT SMDLV MENOS VEINTE POR CIENTO (SOAT SMDLV − 20%).",
        ],
        ids=["pactada-15", "acta-012-descuento", "menos-veinte"],
    )
    def test_las_frases_del_escrito_del_17_11(self, frase):
        from app.services.frenos_del_escrito import descuento_de_fomag_que_afirma

        assert descuento_de_fomag_que_afirma(frase, "FOMAG")
        assert not descuento_de_fomag_que_afirma(frase, "NUEVA EPS")  # solo FOMAG

    @pytest.mark.parametrize(
        "frase",
        [
            "LA ENTIDAD OBJETA EL 100 % DEL SERVICIO SIN INDICAR EL VALOR QUE RECONOCE, NI LA TARIFA.",
            "LA ENTIDAD LIQUIDÓ CON EL SOAT −20 % SIN DECIR QUÉ CLÁUSULA DEL CONTRATO APLICA.",
        ],
        ids=["el-100", "lo-que-hizo-la-entidad"],
    )
    def test_lo_que_no_afirma_el_descuento_pasa(self, frase):
        from app.services.frenos_del_escrito import descuento_de_fomag_que_afirma

        assert not descuento_de_fomag_que_afirma(frase, "FOMAG")

    def test_con_la_ia_el_escrito_que_lo_afirma_queda_no_listo(self, monkeypatch):
        import app.services.glosa_service as gs
        from app.services.frenos_del_escrito import MOTIVO_DESCUENTO_DE_FOMAG

        # FOMAG dice lo que reconoce: no es el caso del escrito del motor, escribe la IA.
        r, llamadas = _analizar(monkeypatch, GLOSA_FOMAG + ", se reconoce $ 93.800")
        assert llamadas
        assert MOTIVO_DESCUENTO_DE_FOMAG in gs._bloqueos_para_radicar(r.dictamen, None)

    def test_corregir_a_mano_tambien_lo_vuelve_a_mirar(self):
        from types import SimpleNamespace

        from app.services.escrito_cambiado import revisar
        from app.services.frenos_del_escrito import MOTIVO_DESCUENTO_DE_FOMAG

        html = (
            '<div class="dictamen"><b>ARGUMENTACIÓN JURÍDICA</b><div style="white-space:pre-wrap;">'
            f"{ESCRITO_DE_LA_IA}</div></div>"
        )
        glosa = SimpleNamespace(
            texto_glosa_original=GLOSA_FOMAG,
            codigo_glosa="TA0201",
            eps="FOMAG",
            cups_servicio="890282H",
            servicio_descripcion="",
            concepto_glosa="",
            valor_aceptado=0,
            estado="EN_REVISION",
            veredicto_soportes=None,
        )
        assert MOTIVO_DESCUENTO_DE_FOMAG in revisar(glosa, html).motivos
