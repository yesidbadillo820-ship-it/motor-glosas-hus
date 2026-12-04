"""La aseguradora del SOAT dice que ya agotó la póliza: Caso P (01-12-2026).

Caso real: HUS0000570942, SEGUROS DEL ESTADO S.A SOAT UVB, glosa #9448 del libro. La CO4601
va en los 136 renglones de la factura, por $ 12.654.362: «se ha cancelado a diferentes
instituciones hospitalarias y médicas, la totalidad del valor asegurado […] que para el año
2025 es de $ 13.103.611 […] objeta la reclamación […] por agotamiento del valor asegurado».

«⚡ Analizar todos» lo juntó en un análisis (MG-24) y el papel salió con cuatro errores:
- el plan de beneficios con cargo a la UPC (Res. 2718 de 2024, Ley 1751), que no es la plata
  del SOAT;
- el párrafo del motor para una EPS: «EL ORDEN DE COBERTURA […] AGOTADO ÉSTE RESPONDE EL
  ADRES […] SE SOLICITA […] PRECISAR EL TOPE Y EL VALOR QUE CONSIDERA NO AGOTADOS», que le daba
  la razón a la aseguradora y le pedía lo contrario de lo que ella dice;
- el párrafo de la barra de carbono del Anexo 9 a $ 422.600, porque «VALOR asegurado» contaba
  como discutir el precio;
- «Valor objetado: $ 5.000.000» en la pantalla: la «PENICILINA G SODICA AMP X 5 MILLONES
  U.I.» de la lista de servicios le ganaba al «Valor objetado: $ 12.654.362».
Además, la pantalla le decía al gestor que cambiara el código 13170 por un CUPS. Es el código
del manual SOAT con que se le factura a la aseguradora.

Los nombres de esta prueba no son de pacientes: la glosa no trae ninguno.
"""

from __future__ import annotations

import pytest

from app.services import reglas_casos_fno as R
from app.services.glosa_service import (
    GlosaService,
    _discute_el_precio,
    _neutralizar_cups_sin_respaldo,
    _parrafo_cobertura_soat,
)
from tests.test_services.test_casos_fno_contradicciones import (
    _data,
    _el_aviso_va_y_no_llega_al_papel,
    _preparar_entorno,
    _stub_ia,
)

ASEGURADORA = "SEGUROS DEL ESTADO S.A SOAT UVB"

# El texto del grupo como lo arma «⚡ Analizar todos» (MG-24), con menos servicios.
GLOSA = (
    "CO4601 - Se facturan servicios a la entidad responsable de pago sin agotar los topes "
    "cubiertos por la póliza de Seguro Obligatorio de Accidentes de Tránsito (SOAT), la ADRES o "
    "la entidad que haga sus veces - LA MISMA GLOSA EN 136 RENGLONES DE LA FACTURA: CUPS 13170 "
    "REDUCCION ABIERTA DE FRACTURA CON FIJACION INTERNA (DISPOSITIVOS DE FIJACION U "
    "OSTEOSINTESIS) DE CLAVICULA ($ 1.236.100); CUPS 13581 REDUCCION ABIERTA CON FIJACION DE "
    "LUXO FRACTURA O FRACTURA (UNI O BIMALEOLAR) DE TOBILLO ($ 3.405.500); CUPS 20046872-1 "
    "PENICILINA G SODICA AMP X 5 MILLONES U.I. ($ 110.400); CUPS 38134 INTERNACION COMPLEJIDAD "
    "ALTA CUATRO O MAS CAMAS ($ 3.954.500); CUPS FMO01150 BARRA DE CARBONO 11 X 350 "
    "($ 274.600) - Valor objetado: $ 12.654.362 - Una vez revisados nuestros registros, se pudo "
    "constatar que para el caso que nos ocupa y el tipo de vehículo asegurado, se ha cancelado a "
    "diferentes instituciones hospitalarias y médicas, la totalidad del valor asegurado por el "
    "amparo Gastos Médicos, Quirúrgicos, Farmacéuticos y Hospitalarios, que para el año 2025 es "
    "de $ 13.103.611 de acuerdo con el Decreto 2497 de 2022; los pagos realizados para afectar "
    "esta póliza y los cuales dieron lugar al agotamiento de cobertura fueron realizados de la "
    "siguiente forma: Con fundamento en las razones anteriormente expuestas, Seguros del Estado "
    "S.A., objetala reclamación por usted presentada, por agotamiento del valor asegurado de la "
    "póliza citada en el asunto, para lo cual enviamos la certificación de agotamiento de "
    "cobertura."
)
# El Caso 6 (02-09-2026): una EPS que glosa porque el hospital no agotó el SOAT.
CASO_6 = (
    "CO4601 | HUS1 | COOSALUD. NO ACREDITA EL AGOTAMIENTO DE LA COBERTURA DEL SOAT. "
    "GLOSA $2.000.000."
)
LO_DE_LA_EPS = ("PRECISAR EL TOPE", "AGOTADO ÉSTE RESPONDE EL ADRES", "QUE ESTA IPS GESTIONA")
LO_QUE_NO_ES_DEL_SOAT = ("PLAN DE BENEFICIOS", "UPC", "1751", "ANEXO NO. 9", "PONE A DISPOSICI")


class TestQuienDiceQueSeAgoto:
    def test_la_aseguradora_del_soat(self):
        assert R.la_aseguradora_del_soat_dice_que_lo_agoto(GLOSA, ASEGURADORA)
        assert R.la_aseguradora_del_soat_dice_que_lo_agoto(
            GLOSA, "COMPAÑIA MUNDIAL DE SEGUROS S.A. SOAT UVB"
        )

    def test_una_eps_no_es_la_aseguradora_aunque_su_plan_diga_soat(self):
        assert not R.la_aseguradora_del_soat_dice_que_lo_agoto(GLOSA, "COOSALUD EPS")
        assert not R.la_aseguradora_del_soat_dice_que_lo_agoto(GLOSA, "NUEVA EPS SOAT")

    def test_una_arl_tampoco(self):
        """POSITIVA es compañía de seguros (MG-30), pero su ramo no es el SOAT."""
        assert not R.la_aseguradora_del_soat_dice_que_lo_agoto(
            GLOSA, "POSITIVA COMPAÑIA DE SEGUROS S.A."
        )

    def test_no_basta_con_ser_la_aseguradora_la_glosa_tiene_que_decirlo(self):
        assert not R.la_aseguradora_del_soat_dice_que_lo_agoto(
            "CO4601 - FALTA LA FACTURA DEL SERVICIO. GLOSA $ 120.000.", ASEGURADORA
        )

    def test_lo_de_la_eps_dicho_al_reves_no_cuenta(self):
        """«NO ACREDITA EL AGOTAMIENTO» es el reclamo de una EPS (Caso 6), no un agotamiento."""
        assert not R.la_aseguradora_del_soat_dice_que_lo_agoto(CASO_6, ASEGURADORA)


class TestElEscritoLoArmaElMotor:
    def _forzado(self, texto=GLOSA, eps=ASEGURADORA):
        return R.dictamen_forzado_por_contradiccion(texto, "CO", "CO4601", "$ 12.654.362", eps)

    def test_es_el_caso_p_y_no_acepta(self):
        d = self._forzado()
        assert d["tipo"] == "SOAT_AGOTADO_POR_VERIFICAR" and d["tipo"] in R.TIPOS_POR_VERIFICAR
        assert (d["cod"], d["accion"]) == ("RE9901", "REVISAR")

    def test_pide_la_relacion_de_los_pagos_y_el_certificado(self):
        arg = self._forzado()["arg"]
        assert "LA ASEGURADORA AFIRMA QUE YA PAGÓ A OTRAS INSTITUCIONES" in arg
        assert "QUE SEGÚN ELLA ES DE $13.103.611 PARA 2025" in arg
        assert "RELACIÓN DETALLADA DE LOS PAGOS QUE AFECTARON LA PÓLIZA" in arg
        assert "CERTIFICADO DE AGOTAMIENTO DE COBERTURA" in arg
        assert "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA" in arg
        assert "MESA DE CONCILIACIÓN" in arg
        # La frase con que el motor sabe que el párrafo del SOAT ya está.
        assert "DECRETO 780 DE 2016 (RÉGIMEN ECAT/SOAT)" in arg

    def test_no_le_da_la_razon_ni_le_ofrece_su_certificado_ni_acepta(self):
        arg = self._forzado()["arg"]
        for frase in (*LO_DE_LA_EPS, *LO_QUE_NO_ES_DEL_SOAT, "ACEPTA", "NOTA CRÉDITO"):
            assert frase not in arg, frase

    def test_el_aviso_dice_que_mirar_y_quien_decide(self):
        d = self._forzado()
        assert "YA AGOTÓ LA PÓLIZA SOAT" in d["aviso_titulo"]
        assert "$13.103.611" in d["aviso"] and "relación de los pagos" in d["aviso"]
        assert "ADRES" in d["aviso"] and "MG-25" in d["aviso"]

    def test_sin_la_cifra_no_inventa_una(self):
        texto = GLOSA.replace("que para el año 2025 es de $ 13.103.611 ", "")
        arg = self._forzado(texto)["arg"]
        assert "SEGÚN ELLA ES DE" not in arg and "PARA 2025" not in arg

    def test_el_caso_6_y_el_m_siguen_igual(self):
        assert self._forzado(CASO_6, "COOSALUD") is None
        caso_m = (
            "CO4601 | HUS0000608888 | EPS SURA. PACIENTE SOAT. SE COBRAN SERVICIOS A LA EPS POR "
            "$15.000.000. EL TOPE SOAT (800 SMDLV) SON $34.600.000. LA IPS SOLO DEMUESTRA GASTOS "
            "SOAT POR $10.000.000. FALTAN $24.600.000 PARA AGOTAR TOPE. GLOSA $15.000.000."
        )
        assert self._forzado(caso_m, "EPS SURA")["tipo"] == "SOAT_REMANENTE_POR_VERIFICAR"


class TestLoQueLeiaMal:
    def test_las_unidades_de_la_penicilina_no_son_plata(self):
        assert GlosaService._extraer_valor(GLOSA) == "$ 12.654.362"
        assert GlosaService._extraer_valor("PENICILINA AMP X 5 MILLONES UI") != "$ 5.000.000"

    def test_los_millones_de_pesos_siguen_contando(self):
        assert GlosaService._extraer_valor("factura de $850 millones") == "$ 850.000.000"
        assert GlosaService._extraer_valor("GLOSA $850 millones DE LA FACTURA") == "$ 850.000.000"

    def test_el_valor_asegurado_no_es_discutir_el_precio(self):
        assert not _discute_el_precio(GLOSA)
        assert _discute_el_precio("SE GLOSA MAYOR VALOR COBRADO DEL MATERIAL")
        assert not _discute_el_precio("VALORES OBJETADOS SEGÚN LA RELACIÓN ADJUNTA")

    def test_el_codigo_soat_de_un_renglon_del_grupo_no_lleva_el_cambielo(self):
        escrito = "ESE HUS NO ACEPTA LA GLOSA DE LA OSTEOSINTESIS DE CLAVICULA CUPS 13170."
        antes = _neutralizar_cups_sin_respaldo(escrito, GLOSA, "CO4601", codigo_del_renglon="")
        assert "NO figura en el catálogo CUPS" in antes, "así salía en el grupo"
        ahora = _neutralizar_cups_sin_respaldo(
            escrito,
            GLOSA,
            "CO4601",
            codigo_del_renglon="",
            codigos_de_la_glosa=["13170", "13581", "38134"],
        )
        assert "NO figura en el catálogo CUPS" not in ahora
        assert "CÓDIGO 13170" in ahora, "sigue sin llamarse CUPS"

    def test_un_codigo_que_no_es_del_manual_soat_sigue_con_el_aviso(self):
        escrito = "ESE HUS NO ACEPTA LA GLOSA DEL SERVICIO CUPS 380125."
        r = _neutralizar_cups_sin_respaldo(
            escrito,
            "DGH registra 380125 para la factura",
            "CO4601",
            codigo_del_renglon="",
            codigos_de_la_glosa=["380125"],
        )
        assert "NO figura en el catálogo CUPS" in r


class TestElParrafoDelMotorEnLaRatificada:
    """La ratificada de una aseguradora va por la IA (DS-13): el párrafo es el del Caso P."""

    def test_sin_certificado_pide_la_relacion(self):
        p = _parrafo_cobertura_soat(ASEGURADORA, False, agotado_por_la_aseguradora=True)
        assert "RELACIÓN DETALLADA DE LOS PAGOS" in p
        assert "DECRETO 780 DE 2016 (RÉGIMEN ECAT/SOAT)" in p
        for frase in LO_DE_LA_EPS:
            assert frase not in p, frase

    def test_con_certificado_no_lo_ofrece_lo_verifica(self):
        p = _parrafo_cobertura_soat(ASEGURADORA, True, agotado_por_la_aseguradora=True)
        assert "EL HOSPITAL VERIFICARÁ" in p and "PROCEDE EN EL ORDEN LEGAL" not in p

    def test_el_de_la_eps_no_cambia(self):
        p = _parrafo_cobertura_soat("COOSALUD", False)
        assert "PRECISAR EL TOPE" in p and "RELACIÓN DETALLADA DE LOS PAGOS" not in p

    def test_el_prompt_le_dice_a_la_ia_cual_es_cual(self):
        from app.services.glosa_ia_prompts import build_user_prompt

        p = build_user_prompt(texto_glosa=GLOSA, contexto_pdf="", codigo="CO4601", eps=ASEGURADORA)
        assert "LA GLOSA LA PONE LA PROPIA ASEGURADORA DEL SOAT" in p
        assert "NO HAY CERTIFICADO DE AGOTAMIENTO ENTRE LOS SOPORTES" not in p
        p6 = build_user_prompt(texto_glosa=CASO_6, contexto_pdf="", codigo="CO4601", eps="COOSALUD")
        assert "NO HAY CERTIFICADO DE AGOTAMIENTO ENTRE LOS SOPORTES" in p6
        assert "LA GLOSA LA PONE LA PROPIA ASEGURADORA DEL SOAT" not in p6


@pytest.mark.asyncio
class TestElMotorCompleto:
    async def test_la_primera_respuesta_sale_sin_la_ia(self, monkeypatch):
        _preparar_entorno(monkeypatch)
        reg: list = []
        _stub_ia(monkeypatch, reg, "NO DEBERIA USARSE")
        r = await GlosaService(groq_api_key=None).analizar(
            _data(GLOSA, ASEGURADORA), contratos_db={}
        )
        assert reg == [], "el escrito lo arma el motor"
        assert "RE9901" in r.tipo and r.accion_ia == "REVISAR"
        assert float(r.valor_aceptar_ia or 0) == 0.0
        assert r.valor_objetado == "$ 12.654.362"
        up = r.dictamen.upper()
        assert "RELACIÓN DETALLADA DE LOS PAGOS" in up
        for frase in (*LO_DE_LA_EPS, *LO_QUE_NO_ES_DEL_SOAT):
            assert frase not in up, frase
        _el_aviso_va_y_no_llega_al_papel(r.dictamen, "YA AGOTÓ LA PÓLIZA SOAT")

    async def test_la_ratificada_va_por_la_ia_con_el_parrafo_del_caso_p(self, monkeypatch):
        from app.models.schemas import GlosaInput

        _preparar_entorno(monkeypatch)
        reg: list = []
        _stub_ia(
            monkeypatch,
            reg,
            "ESE HUS NO ACEPTA LA GLOSA CO4601. LA ENTIDAD RATIFICA SIN CONTROVERTIR LOS "
            "ARGUMENTOS. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.",
        )
        data = GlosaInput(
            eps=ASEGURADORA, etapa="RATIFICACIÓN", tabla_excel=GLOSA, valor_aceptado="0"
        )
        r = await GlosaService(groq_api_key=None).analizar(data, contratos_db={})
        assert reg, "la ratificada de una aseguradora se analiza (DS-13)"
        up = r.dictamen.upper()
        assert "QUE ALEGA LA ASEGURADORA" in up and "RELACIÓN DETALLADA DE LOS PAGOS" in up
        for frase in (*LO_DE_LA_EPS, "ANEXO NO. 9"):
            assert frase not in up, frase
        assert r.valor_objetado == "$ 12.654.362"

    async def test_en_la_ratificada_no_se_le_ofrece_su_propio_certificado(self, monkeypatch):
        """La búsqueda de soportes (MP-13) le dictaba a la IA «EL HOSPITAL PONE A DISPOSICIÓN
        DE LA ENTIDAD EL CERTIFICADO DE AGOTAMIENTO DEL SOAT» (MG-02), tal cual: así salió
        en el papel del 01-12. A la aseguradora del SOAT ese certificado se le pide."""
        import app.services.glosa_service as gs
        from app.models.schemas import GlosaInput

        _preparar_entorno(monkeypatch)
        prompts: list = []

        async def fake(self, system, user, eps="", codigo="", **_k):
            prompts.append(system)
            return (
                "<paciente>NO IDENTIFICADO</paciente><argumento>ESE HUS NO ACEPTA LA GLOSA "
                "CO4601. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.</argumento>",
                "stub-test",
            )

        async def _leidos(_factura):
            # Como el 01-12: un PDF en el servidor, sin leer (más de 15 MB).
            return {"leidos": [], "en_el_servidor": 1, "sin_leer": 1, "nombres": ["HUS1.pdf"]}

        monkeypatch.setattr(GlosaService, "_llamar_ia", fake)
        monkeypatch.setattr(gs._ubic, "esta_prendido", lambda: True)
        monkeypatch.setattr(gs._ubic, "leer_sin_estorbar", _leidos)
        data = GlosaInput(
            eps=ASEGURADORA,
            etapa="RATIFICACIÓN",
            tabla_excel=GLOSA,
            valor_aceptado="0",
            numero_factura="HUS0000570942",
        )
        r = await GlosaService(groq_api_key=None).analizar(data, contratos_db={})
        assert prompts, "la ratificada va por la IA"
        assert not any("PONE A DISPOSICIÓN DE LA ENTIDAD EL CERTIFICADO" in p for p in prompts)
        assert "PONE A DISPOSICI" not in r.dictamen.upper()


class TestLaUbicacionSinOfrecer:
    def test_quita_solo_el_documento_que_no_se_hallo(self):
        from app.services.ubicacion_soportes import sin_ofrecer

        cert = "EL CERTIFICADO DE AGOTAMIENTO DEL SOAT"
        u = {
            "pdf_en_el_servidor": 1,
            "citas": [
                {"documento": cert, "hallado": False},
                {"documento": "LA EPICRISIS", "hallado": False},
            ],
        }
        r = sin_ofrecer(u, cert)
        assert [c["documento"] for c in r["citas"]] == ["LA EPICRISIS"]
        assert r["pdf_en_el_servidor"] == 1 and len(u["citas"]) == 2, "no toca el original"

    def test_el_que_se_hallo_se_nombra_igual(self):
        from app.services.ubicacion_soportes import sin_ofrecer

        cert = "EL CERTIFICADO DE AGOTAMIENTO DEL SOAT"
        u = {"citas": [{"documento": cert, "hallado": True, "archivo": "CERT.pdf", "pagina": 1}]}
        assert sin_ofrecer(u, cert)["citas"] == u["citas"]
        assert sin_ofrecer(None, cert) is None
