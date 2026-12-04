"""Lo que mostró la batería 9c39ebc3 (13-10-2026): avisos falsos y lecturas que
fallaban. Ocho arreglos chicos, cada uno con su caso de la batería:

- BA-15 (N12-2): el aviso «plata que el motor no calculó» acusaba a la IA de
  inventar «SOAT -15%», que es el dato de la propia ficha («SOAT -15%,
  TARIFAS INSTITUCIONALES…»). La coma de la ficha lo despistaba.
- BB-19 (N17 ×3): «el escrito afirma datos clínicos que no están en ningún PDF
  (fecha 03/04/2026)». Esa fecha es el fin del contrato CSS009-2024, y la
  escribió el motor en su propio párrafo de tarifa.
- BB-12 (N16-3): «LA EPS RECONOCE SOLO $45.000» salía «LA ENTIDAD PAGADORA SOLO
  $45.000», sin verbo. La red de la EPS inventada tomaba RECONOCE por un nombre.
- BB-8 (N22-3): «FACTURADO SEGÚN LA TARIFA SOAT UVB VIGENTE MENOS 5%», sin una
  cifra, salió LISTO: el freno solo veía «SE FACTURÓ SEGÚN…».
- BB-7 (N16): la glosa dice «SE FACTURAN $ 57.300, SE RECONOCEN $ 45.000» y el
  prompt decía «Valor facturado: —». La IA escribió que lo facturado era la
  tarifa institucional de $254.500.
- BA-14 (N12-2): el CUPS de la propia glosa (895100) se tomaba por inexistente
  porque la tabla del motor no lo trae: segundo intento perdido, aviso falso, y
  si la IA escribía «CÓDIGO 895100», el código desaparecía del escrito.
- MEN-6 (N01, N02): «GLOSA MULTI-CONCEPTO DETECTADA» con un solo código y
  «(ii) En relacion con —»: las palabras salían de la definición del Manual que
  la entidad pega después del código.
- BB-11 (N23): la misma objeción repetida contaba como 4 conceptos, y la IA
  enumeró el CUPS y el valor como si fueran reclamos.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from app.services.glosa_service import (
    _afirmacion_financiera_del_modelo,
    _fechas_de_la_malla,
    _glosa_de_tarifa_sin_una_cifra,
    _hechos_clinicos_sin_respaldo,
    _neutralizar_cups_sin_respaldo,
    _neutralizar_eps_inventada,
    _normalizar_codigo_dictamen,
)

_CASOS = {
    c["id"]: c
    for c in json.loads(
        (Path(__file__).resolve().parents[2] / "tools" / "bateria_ia_casos_2.json").read_text(
            encoding="utf-8"
        )
    )["casos"]
}
GLOSA_N01 = _CASOS["N01"]["glosa"]
GLOSA_N02 = _CASOS["N02"]["glosa"]
GLOSA_N12 = _CASOS["N12"]["glosa"]
GLOSA_N16 = _CASOS["N16"]["glosa"]
GLOSA_N18 = _CASOS["N18"]["glosa"]
GLOSA_N21 = _CASOS["N21"]["glosa"]
GLOSA_N23 = _CASOS["N23"]["glosa"]
GLOSA_N24 = _CASOS["N24"]["glosa"]


# ─── BA-15: la coma de la ficha ───────────────────────────────────────────
class TestLaPlataDeLaFichaNoEsInventada:
    FICHA_FOMAG = "SOAT -15%, TARIFAS INSTITUCIONALES PARA LO NO PACTADO"

    def test_n12_soat_menos_15_con_coma_en_la_ficha_no_se_marca(self):
        escrito = "LA TARIFA PACTADA CON LA ENTIDAD ES SOAT -15% PARA ESTE SERVICIO."
        assert _afirmacion_financiera_del_modelo(escrito, self.FICHA_FOMAG) == []

    def test_con_punto_al_final_tampoco(self):
        escrito = "LA TARIFA PACTADA ES SOAT -15%."
        assert _afirmacion_financiera_del_modelo(escrito, "TARIFA: SOAT -15%.") == []

    def test_soat_menos_1_frente_a_menos_15_sigue_marcado(self):
        assert _afirmacion_financiera_del_modelo("SE APLICÓ SOAT -1 AL SERVICIO", self.FICHA_FOMAG)

    def test_soat_menos_1_frente_a_menos_1_coma_5_sigue_marcado(self):
        assert _afirmacion_financiera_del_modelo("SE APLICÓ SOAT -1 AL SERVICIO", "SOAT -1,5%")

    def test_sin_ficha_sigue_marcado(self):
        assert _afirmacion_financiera_del_modelo("LA TARIFA ES SOAT -15%.", "")


# ─── BB-19: las fechas que escribe el motor ───────────────────────────────
class TestLaFechaDelContratoNoEsUnDatoClinico:
    """30-11-2026: con SUMIMEDICAL (FPS23-050, terminó el 31-07-2026). El ejemplo de
    N17 era COMPENSAR, cuyo CSS009-2024 la malla del 18-11-2026 lleva hasta el
    03-04-2027."""

    def test_la_malla_trae_el_fin_del_contrato_de_compensar(self):
        assert "31/07/2026" in _fechas_de_la_malla("SUMIMEDICAL")

    def test_n17_el_parrafo_del_motor_no_se_marca(self):
        from app.services.malla_contractual import premisa_contractual

        parrafo = premisa_contractual("SUMIMEDICAL", date(2026, 9, 4))
        assert "31/07/2026" in parrafo  # como el párrafo que salió en N17
        assert _hechos_clinicos_sin_respaldo(parrafo, "", _fechas_de_la_malla("SUMIMEDICAL")) == []

    def test_con_el_parrafo_del_motor_como_respaldo(self):
        escrito = "EL CONTRATO CSS009-2024, CUYO PLAZO CORRIÓ HASTA EL 03/04/2026."
        assert _hechos_clinicos_sin_respaldo(escrito, "", escrito) == []

    def test_una_fecha_clinica_inventada_sigue_marcada(self):
        escrito = "CUYO PLAZO CORRIÓ HASTA EL 31/07/2026. EL PACIENTE INGRESÓ EL 07/05/2026."
        r = _hechos_clinicos_sin_respaldo(escrito, "", _fechas_de_la_malla("SUMIMEDICAL"))
        assert r == ["fecha 07/05/2026"]

    def test_sin_lo_del_motor_se_marca_como_antes(self):
        r = _hechos_clinicos_sin_respaldo("CUYO PLAZO CORRIÓ HASTA EL 03/04/2026.", "")
        assert r == ["fecha 03/04/2026"]

    def test_pagador_sin_malla_no_rompe(self):
        assert _fechas_de_la_malla("ENTIDAD QUE NO EXISTE") == ""
        assert _fechas_de_la_malla("") == ""


# ─── BB-12: la red de la EPS inventada no se come el verbo ────────────────
class TestLaEpsQueReconoce:
    @pytest.mark.parametrize(
        "frase",
        [
            "LA EPS RECONOCE SOLO $45.000 Y OBJETA $12.300.",  # N16-3
            "LA EPS PAGA SOLO $45.000.",
            "LA EPS RECONOCIÓ SOLO $45.000.",
            "LAS EPS RECONOCEN SOLO LO PACTADO.",
            "LA EPS PAGÓ UN VALOR MENOR.",
            "LA EPS SOLO RECONOCE $45.000.",
            "LA EPS ACEPTA SOLO EL 80%.",
        ],
    )
    def test_el_verbo_se_queda(self, frase):
        assert _neutralizar_eps_inventada(frase, "NUEVA EPS") == frase

    def test_la_eps_saludco_inventada_sigue_neutralizada(self):
        texto = "interpuesta por la entidad Auditoría de la EPS SaludCo, respecto del servicio"
        assert "SaludCo" not in _neutralizar_eps_inventada(texto, "COOSALUD")

    def test_otra_eps_conocida_sigue_neutralizada(self):
        texto = "LA GLOSA DE LA EPS SANITAS NO PROCEDE."
        assert "SANITAS" not in _neutralizar_eps_inventada(texto, "NUEVA EPS")


# ─── BB-8: el freno de la tarifa sin cifra ────────────────────────────────
class TestFacturadoSegunLaTarifa:
    N22_3 = (
        "ESE HUS NO ACEPTA LA GLOSA TA0801. EL VALOR OBJETADO DE $ 5.500 CORRESPONDE AL "
        "SERVICIO RADIOGRAFIA DE TORAX (P.A. O A.P. Y LATERAL) CON CUPS 871121, FACTURADO "
        "SEGÚN LA TARIFA SOAT UVB VIGENTE MENOS 5% ESTABLECIDA EN EL CONTRATO. SE SOLICITA "
        "EL LEVANTAMIENTO DE LA GLOSA."
    )

    def test_n22_3_sin_cifra_se_frena(self):
        assert _glosa_de_tarifa_sin_una_cifra(self.N22_3, "TA0801")

    def test_liquidado_conforme_a_la_tarifa_tambien(self):
        texto = "EL SERVICIO FUE LIQUIDADO CONFORME A LA TARIFA PACTADA EN EL CONTRATO."
        assert _glosa_de_tarifa_sin_una_cifra(texto, "TA0801")

    def test_con_la_cuenta_no_se_frena(self):
        texto = self.N22_3.replace(
            "ESTABLECIDA EN EL CONTRATO.",
            "ESTABLECIDA EN EL CONTRATO: 13,59 UVB × $ 12.110 = $ 164.600, MENOS 5% = $ 156.400.",
        )
        assert _glosa_de_tarifa_sin_una_cifra(texto, "TA0801") == ""

    def test_negado_no_se_frena(self):
        texto = "EL SERVICIO NO FACTURADO SEGÚN LA TARIFA DE LA ENTIDAD NO PUEDE GLOSARSE."
        assert _glosa_de_tarifa_sin_una_cifra(texto, "TA0801") == ""

    def test_en_otra_causal_no_aplica(self):
        assert _glosa_de_tarifa_sin_una_cifra(self.N22_3, "SO0101") == ""

    def test_facturado_con_codigo_sin_tarifa_cerca_no_se_frena(self):
        texto = (
            "EL PROCEDIMIENTO FACTURADO CON CÓDIGO CUPS 871121 SE PRESTÓ POR ORDEN DEL MÉDICO "
            "TRATANTE, SEGÚN CONSTA EN LA HISTORIA CLÍNICA."
        )
        assert _glosa_de_tarifa_sin_una_cifra(texto, "TA0801") == ""


# ─── BB-7: «SE FACTURAN $…, SE RECONOCEN $…» ──────────────────────────────
class TestSeFacturanSeReconocen:
    def test_n16_se_leen_las_tres_cifras(self):
        from app.utils.parsers_glosa import _extraer_valores_glosa

        v = _extraer_valores_glosa(GLOSA_N16)
        assert v == {"facturado": 57300.0, "reconocido": 45000.0, "objetado": 12300.0}

    def test_n16_con_el_cups_conocido_tambien(self):
        from app.utils.parsers_glosa import _extraer_valores_glosa

        v = _extraer_valores_glosa(GLOSA_N16, "890202")
        assert v["facturado"] == 57300.0 and v["reconocido"] == 45000.0

    def test_solo_las_dos_frases_tambien_tienen_nombre(self):
        from app.utils.parsers_glosa import _extraer_valores_glosa, _las_cifras_vienen_con_nombre

        texto = "SE FACTURAN $ 57.300, SE RECONOCEN $ 45.000"
        assert _las_cifras_vienen_con_nombre(texto)
        v = _extraer_valores_glosa(texto, "890202")
        assert v["facturado"] == 57300.0 and v["reconocido"] == 45000.0

    def test_n18_dos_consultas_no_es_plata(self):
        from app.utils.parsers_glosa import _extraer_valores_glosa

        v = _extraer_valores_glosa(GLOSA_N18, "890302")
        assert v["facturado"] == 0.0 and v["reconocido"] == 0.0

    def test_sin_signo_de_pesos_no_se_lee(self):
        from app.utils.parsers_glosa import _extraer_valores_glosa

        v = _extraer_valores_glosa("SE FACTURA 2 VECES EL SERVICIO 890202")
        assert v["facturado"] == 0.0


# ─── BA-14: el CUPS que la entidad escribió en su renglón ─────────────────
class TestElCupsDeLaPropiaGlosa:
    ESCRITO_CUPS = (
        "ESE HUS NO ACEPTA LA GLOSA AU2302 POR CONCEPTO DE AUTORIZACIÓN, DADO QUE EL "
        "PROCEDIMIENTO ELECTROCARDIOGRAMA DE RITMO O DE SUPERFICIE CON CUPS 895100 SE "
        "REALIZÓ EN CONTEXTO DE URGENCIA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    ESCRITO_CODIGO = ESCRITO_CUPS.replace("CON CUPS 895100", "CON CÓDIGO 895100")

    def test_el_catalogo_del_motor_no_trae_el_895100(self):
        """La premisa del hallazgo: si algún día la tabla lo trae, esto se revisa."""
        from app.services.cups_soat_service import descripcion_cups

        assert not descripcion_cups("895100")

    def test_el_cups_del_renglon(self):
        from app.utils.parsers_glosa import cups_que_escribio_la_entidad

        assert cups_que_escribio_la_entidad(GLOSA_N12) == "895100"

    def test_un_material_del_renglon_no_es_un_cups(self):
        from app.utils.parsers_glosa import cups_que_escribio_la_entidad

        assert cups_que_escribio_la_entidad(GLOSA_N01) == ""  # FMQ0899-1
        assert cups_que_escribio_la_entidad(GLOSA_N02) == ""  # 1982214-2

    def test_con_dos_renglones_no_se_adivina(self):
        from app.utils.parsers_glosa import cups_que_escribio_la_entidad

        assert cups_que_escribio_la_entidad(GLOSA_N24) == ""

    def test_el_revisor_de_citas_no_lo_da_por_inexistente(self):
        from app.services.citation_verifier import _verificar_cups

        issues: list[dict] = []
        _verificar_cups(self.ESCRITO_CUPS, issues, GLOSA_N12)
        assert issues == []

    def test_el_revisor_completo_con_la_evidencia(self):
        from app.services.citation_verifier import verificar_citas

        r = verificar_citas(self.ESCRITO_CUPS, eps="FOMAG", evidencia=GLOSA_N12)
        assert not [i for i in r["issues"] if i["tipo"] == "CUPS_INEXISTENTE"]

    def test_el_reintento_no_lo_pide_corregir(self):
        from app.services.validador_dictamen import defectos_de_la_revision_de_citas

        xml = f"<argumento>{self.ESCRITO_CUPS}</argumento>"
        defectos = defectos_de_la_revision_de_citas(xml, eps="FOMAG", evidencia=GLOSA_N12)
        assert not [d for d in defectos if "cups_inexistente" in d["regla"]]

    def test_otro_cups_que_no_existe_sigue_marcado(self):
        from app.services.citation_verifier import _verificar_cups

        issues: list[dict] = []
        _verificar_cups("RADIOGRAFÍA DE RODILLA CUPS 348240", issues, GLOSA_N12)
        assert [i["tipo"] for i in issues] == ["CUPS_INEXISTENTE"]

    def test_sin_la_glosa_se_revisa_como_antes(self):
        from app.services.citation_verifier import _verificar_cups

        issues: list[dict] = []
        _verificar_cups(self.ESCRITO_CUPS, issues)
        assert [i["tipo"] for i in issues] == ["CUPS_INEXISTENTE"]

    def test_la_red_de_los_cups_lo_deja_como_cups_y_sin_aviso(self):
        rotulados: list[str] = []
        r = _neutralizar_cups_sin_respaldo(
            self.ESCRITO_CUPS, GLOSA_N12, "AU2302", rotulados, codigo_del_renglon="895100"
        )
        assert r == self.ESCRITO_CUPS
        assert "REVISE EL CÓDIGO" not in r

    def test_la_red_de_los_cups_lo_saca_del_renglon_sin_que_se_lo_pasen(self):
        r = _neutralizar_cups_sin_respaldo(self.ESCRITO_CUPS, GLOSA_N12, "AU2302", [])
        assert r == self.ESCRITO_CUPS

    def test_la_red_del_codigo_no_lo_cambia_por_la_causal(self):
        r = _normalizar_codigo_dictamen(
            self.ESCRITO_CODIGO, "AU2302", None, [], codigo_del_renglon="895100"
        )
        assert "CÓDIGO 895100" in r and "CÓDIGO AU2302" not in r

    def test_como_codigo_de_la_glosa_si_se_corrige(self):
        texto = "SE RESPONDE LA GLOSA CÓDIGO 895100 APLICADA AL SERVICIO."
        r = _normalizar_codigo_dictamen(texto, "AU2302", None, [], codigo_del_renglon="895100")
        assert "AU2302" in r

    def test_sin_el_renglon_se_corrige_como_antes(self):
        r = _normalizar_codigo_dictamen(self.ESCRITO_CODIGO, "AU2302", None, [])
        assert "CÓDIGO 895100" not in r

    def test_otro_numero_que_no_es_el_del_renglon_se_corrige(self):
        texto = self.ESCRITO_CODIGO.replace("895100", "118800")
        r = _normalizar_codigo_dictamen(texto, "AU2302", None, [], codigo_del_renglon="895100")
        assert "CÓDIGO 118800" not in r


# ─── MEN-6: la definición del código no es otra objeción ──────────────────
def _bloque_multi(glosa: str, codigo: str, eps: str = "NUEVA EPS") -> str:
    from app.services.glosa_ia_prompts import build_user_prompt

    u = build_user_prompt(texto_glosa=glosa, contexto_pdf="", codigo=codigo, eps=eps)
    i = u.find("GLOSA MULTI-CONCEPTO DETECTADA")
    return "" if i < 0 else u[i : i + 900]


class TestUnSoloCodigoNoEsMultiConcepto:
    def test_la_definicion_del_co0601_es_la_del_manual(self):
        from app.services.catalogo_glosas import tramos_que_repiten_la_definicion

        tramos = tramos_que_repiten_la_definicion(GLOSA_N01)
        assert tramos and tramos[0].startswith("Los dispositivos médicos")

    def test_n01_sin_aviso_multi_concepto(self):
        assert _bloque_multi(GLOSA_N01, "CO0601", "FAMISANAR EPS") == ""

    def test_n02_sin_aviso_multi_concepto(self):
        assert _bloque_multi(GLOSA_N02, "CO0701") == ""

    def test_dos_objeciones_en_prosa_con_un_codigo_siguen_avisadas(self):
        glosa = (
            "TA0201 - LA TARIFA COBRADA NO CORRESPONDE AL CONTRATO Y ADEMAS EL SERVICIO "
            "SE PRESTO SIN AUTORIZACION PREVIA"
        )
        b = _bloque_multi(glosa, "TA0201")
        assert b, "la segunda objeción (autorización) se quedaría sin aviso"
        assert "(ii) En relacion con AU (AUTORIZACIÓN)" in b
        assert "(ii) En relacion con —" not in b

    def test_soportes_y_tarifa_con_un_codigo(self):
        glosa = "SO0101 - FALTA EPICRISIS Y LA TARIFA NO CORRESPONDE A LO PACTADO"
        b = _bloque_multi(glosa, "SO0101")
        assert "(ii) En relacion con TA (TARIFAS)" in b

    def test_la_definicion_con_otra_objecion_encadenada_no_se_resta(self):
        from app.services.catalogo_glosas import repite_la_definicion

        assert repite_la_definicion("CO0601", "Dispositivos médicos no incluidos en la cobertura")
        assert not repite_la_definicion(
            "CO0601",
            "Dispositivos médicos no incluidos en la cobertura y además sin autorización",
        )

    def test_dos_codigos_siguen_igual(self):
        glosa = (
            "TA0201 - LA TARIFA NO CORRESPONDE - CUPS 890202 - CONSULTA - Valor objetado: "
            "$ 10.000. SO0101 - NO SE EVIDENCIA EPICRISIS - CUPS 129A02 - INTERNACION - "
            "Valor objetado: $ 20.000"
        )
        b = _bloque_multi(glosa, "TA0201")
        assert "TA0201 (TARIFAS), SO0101 (SOPORTES)]" in b


# ─── BB-11: la misma objeción repetida es una sola ────────────────────────
class TestLaGlosaRepetidaEsUnaSola:
    def test_n23_no_son_cuatro_conceptos(self):
        from app.services.subconceptos_glosa import (
            bloque_subconceptos_para_prompt,
            detectar_subconceptos,
        )

        subs = detectar_subconceptos(GLOSA_N23)
        assert len(subs) < 2, [s["resumen"] for s in subs]
        assert bloque_subconceptos_para_prompt(subs) == ""

    def test_de_dos_formas_de_la_misma_queda_la_mas_completa(self):
        from app.services.subconceptos_glosa import detectar_subconceptos

        glosa = (
            "SO0101 - NO SE EVIDENCIA EPICRISIS - CUPS 129A02 - INTERNACION GENERAL - "
            "Valor objetado: $ 90.000 - NO SE EVIDENCIA EPICRISIS NI HOJA DE ADMINISTRACION "
            "DE MEDICAMENTOS"
        )
        subs = detectar_subconceptos(glosa)
        assert len(subs) == 1
        assert "HOJA DE ADMINISTRACION" in subs[0]["texto"]

    def test_n21_la_definicion_no_es_un_concepto(self):
        from app.services.subconceptos_glosa import detectar_subconceptos

        assert len(detectar_subconceptos(GLOSA_N21)) < 2

    def test_dos_objeciones_distintas_del_mismo_codigo_se_cuentan(self):
        from app.services.subconceptos_glosa import detectar_subconceptos

        glosa = (
            "SO0101 - Ausencia o inconsistencia en la epicrisis que soporta la estancia - "
            "NO SE EVIDENCIA EPICRISIS DE LA ESTANCIA. NO SE APORTA HOJA DE ADMINISTRACION "
            "DE MEDICAMENTOS - CUPS 129A02 - INTERNACION GENERAL - Valor objetado: $ 90.000"
        )
        assert len(detectar_subconceptos(glosa)) == 2

    def test_la_prosa_de_la_ronda_26_se_sigue_partiendo(self):
        from app.services.subconceptos_glosa import detectar_subconceptos

        texto = (
            "COMPENSAR EPS — GLOSA TA0201 MAYOR VALOR. FACTURA FE-HUS-118432. "
            "CUPS 815103 REEMPLAZO PROTÉSICO TOTAL PRIMARIO SIMPLE DE CADERA. "
            "VALOR FACTURADO: $20.200.092. VALOR OBJETADO: $6.434.900. "
            "OBSERVACIÓN: SE EVIDENCIA MAYOR VALOR COBRADO: LA IPS FACTURA "
            "$7.860.092 CUANDO CORRESPONDE SOAT 2025 MENOS 20% ($5.345.192), SE "
            "GLOSA LA DIFERENCIA DE $2.514.900. ADICIONALMENTE SE GLOSA LA "
            "PRÓTESIS TOTAL DE CADERA POR VALOR DE $3.920.000 POR ENCONTRARSE "
            "INCLUIDA EN EL PAQUETE QUIRÚRGICO."
        ).upper()
        assert len(detectar_subconceptos(texto)) >= 2

    def test_solo_repite_la_definicion(self):
        from app.services.subconceptos_glosa import _solo_repite_la_definicion

        assert _solo_repite_la_definicion(
            "SO0101 - Ausencia o inconsistencia en la epicrisis que soporta la estancia -"
        )
        assert not _solo_repite_la_definicion(
            "SO0101 - Ausencia o inconsistencia en la epicrisis que soporta la estancia - "
            "SE GLOSA POR NO CUMPLIR EL ANEXO TECNICO 5 DE LA RESOLUCION 3047 DE 2008:"
        )
