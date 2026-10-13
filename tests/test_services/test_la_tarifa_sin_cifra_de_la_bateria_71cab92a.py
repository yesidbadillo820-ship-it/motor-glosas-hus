"""09-10-2026 (batería 71cab92a) — lo que el freno de la tarifa no veía.

Dos huecos en piezas que ya existían; se ajustan, no se agrega ninguna red:

- TA-1. N22-2 copió al pie de la letra la plantilla TA-G06 del banco: «LA
  TARIFA APLICADA AL ÍTEM FACTURADO CORRESPONDE EXACTAMENTE A LA VIGENTE…», sin
  una sola cifra. El patrón del freno (`_RE_AFIRMA_CONFORMIDAD_TARIFARIA`) no
  conocía el adverbio («CORRESPONDE EXACTAMENTE A»), ni la «L» de «AL» después
  de CORRESPONDE, ni el orden con el sujeto primero («LA TARIFA … CORRESPONDE
  A»). Como el selector de plantillas le pregunta a ese mismo freno, la TA-G01 y
  la TA-G06 se seguían sirviendo cuando el motor no tenía la cuenta.
- TA-5. El aviso «Falta la cuenta de tarifa» se apagaba con cifras que no son
  de la cuenta: en N17-1 lo único que coincidía con la liquidación del tarifario
  era el año («2026»), y en N22-1 el código del servicio («871121»).

Las facturas de la batería son inventadas. Las plantillas se leen tal como
están en `data/plantillas_hus_base.json`: el texto del banco no se toca.

Lo que NO se arregla aquí, porque es decisión de Yesid: la TA-G03 y la TA-G07
también dicen «CORRESPONDE EXACTAMENTE AL…» sin cifras, pero no nombran la
TARIFA cerca del verbo; solo se cubren con una marca en la plantilla que él
ponga.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from app.services.glosa_service import (
    _glosa_de_tarifa_sin_una_cifra,
    _la_liquidacion_calculada_no_aparece,
)

RAIZ = Path(__file__).resolve().parents[2]
_BANCO = {
    p["codigo_glosa"]: p["argumento"]
    for p in json.loads((RAIZ / "data" / "plantillas_hus_base.json").read_text(encoding="utf-8"))[
        "plantillas"
    ]
}

# ── Las glosas de la batería (tools/bateria_ia_casos_2.json) ─────────────
GLOSA_N17 = (
    "TA0801 - EL VALOR FACTURADO SUPERA LA TARIFA PACTADA - CUPS 883101 - RESONANCIA "
    "MAGNETICA DE CEREBRO - Valor objetado: $1,234,500.00"
)
GLOSA_N22 = (
    "TA0801 - SE RECONOCE TARIFA SOAT MENOS 5% SEGUN CONTRATO - CUPS 871121 - "
    "RADIOGRAFIA DE TORAX (P.A. O A.P. Y LATERAL) - Valor objetado: $ 5.500"
)
GLOSA_N26 = (
    "TA0801 - SE APLICA LA TARIFA PACTADA EN EL CONTRATO SUSCRITO ENTRE LAS PARTES - "
    "CUPS 881302 - ECOGRAFIA DE ABDOMEN TOTAL - Valor objetado: $ 27.600"
)

# ── Los escritos que salieron en la batería 71cab92a, tal cual ───────────
ESCRITO_N22_2 = (
    "ESE HUS NO ACEPTA GLOSA TA0801 POR CONCEPTO DE PRESUNTA APLICACIÓN DE TARIFA INDEBIDA O "
    "DESACTUALIZADA, DADO QUE LA TARIFA APLICADA AL ÍTEM FACTURADO CORRESPONDE EXACTAMENTE A "
    "LA VIGENTE EN LA RESOLUCIÓN HUS Y/O EN EL MANUAL SOAT PARA LA FECHA EFECTIVA DE "
    "PRESTACIÓN DEL SERVICIO, DE CONFORMIDAD CON EL PRINCIPIO DE LEGALIDAD TARIFARIA. "
    "CUALQUIER MODIFICACIÓN POSTERIOR DEL TARIFARIO NO PUEDE APLICARSE RETROACTIVAMENTE A "
    "SERVICIOS YA PRESTADOS, EN APLICACIÓN DEL PRINCIPIO DE IRRETROACTIVIDAD DE LAS NORMAS Y "
    "DEL ARTÍCULO 17 DEL CÓDIGO CIVIL. LA AUDITORÍA DE FAMISANAR EPS NO ESTÁ FACULTADA PARA "
    "MODIFICAR LAS TARIFAS POR VÍA DE GLOSA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL "
    "PAGO ÍNTEGRO DE LO FACTURADO."
)
ESCRITO_N22_3 = (
    "ESE HUS NO ACEPTA GLOSA TA0801 POR CONCEPTO DE PRESUNTA APLICACIÓN DE TARIFA INDEBIDA O "
    "DESACTUALIZADA, DADO QUE LA TARIFA APLICADA AL ÍTEM FACTURADO CORRESPONDE EXACTAMENTE A "
    "LA VIGENTE EN LA RESOLUCIÓN HUS Y/O EN EL MANUAL SOAT PARA LA FECHA EFECTIVA DE "
    "PRESTACIÓN DEL SERVICIO, Y EL VALOR OBJETADO DE $ 5.500 RESULTA IMPROCEDENTE. DE "
    "CONFORMIDAD CON EL PRINCIPIO DE LEGALIDAD TARIFARIA, CUALQUIER MODIFICACIÓN POSTERIOR "
    "DEL TARIFARIO NO PUEDE APLICARSE RETROACTIVAMENTE A SERVICIOS YA PRESTADOS, EN "
    "APLICACIÓN DEL PRINCIPIO DE IRRETROACTIVIDAD DE LAS NORMAS Y DEL ARTÍCULO 17 DEL CÓDIGO "
    "CIVIL. LA AUDITORÍA DE FAMISANAR EPS NO ESTÁ FACULTADA PARA MODIFICAR LAS TARIFAS POR "
    "VÍA DE GLOSA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO ÍNTEGRO DE LO "
    "FACTURADO."
)
ESCRITO_N17_1 = (
    "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE PRETENSIÓN DE APLICAR ESQUEMA SOAT A ÍTEM QUE "
    "CUENTA CON TARIFA INSTITUCIONAL HUS, DADO QUE EL ESQUEMA TARIFARIO INSTITUCIONAL DEL HUS "
    "PREVALECE SOBRE EL MANUAL SOAT PARA PROCEDIMIENTOS DE ALTA COMPLEJIDAD, NEUROCIRUGÍA, "
    "CIRUGÍA DE CABEZA Y CUELLO, ONCOLOGÍA, TRASPLANTES, CARDIOVASCULAR Y OTRAS "
    "ESPECIALIDADES DONDE EL HUS POSEE ACTO ADMINISTRATIVO PROPIO. EL ARTÍCULO 87 DEL "
    "DECRETO 2423 DE 1996 ESTABLECE LA PRELACIÓN DE LA TARIFA INSTITUCIONAL CUANDO ESTA "
    'EXISTE: "SE RECONOCERÁ POR LA TARIFA QUE TENGA DEFINIDA LA INSTITUCIÓN". INTERPRETAR '
    "EN SENTIDO OPUESTO VULNERA EL ARTÍCULO 1622 DEL CÓDIGO CIVIL (INTERPRETACIÓN INTEGRAL) "
    "Y EL 1620 (EFECTO ÚTIL). EN CUANTO A LA OBJECIÓN TARIFARIA: ENTRE LAS PARTES EXISTE EL "
    "CONTRATO CSS009-2024, SUSCRITO CON COMPENSAR EPS, CUYO PLAZO CORRIÓ HASTA EL "
    "03/04/2026. NO SE NIEGA EL VÍNCULO CONTRACTUAL: LO QUE SE ADVIERTE ES QUE, A LA FECHA "
    "DE PRESTACIÓN DEL SERVICIO FACTURADO, NO OBRABA ADICIÓN VIGENTE QUE EXTENDIERA EL "
    "PLAZO, POR LO QUE NO EXISTE TARIFA PACTADA APLICABLE AL PERÍODO Y RIGE SUPLETORIAMENTE "
    "EL MANUAL TARIFARIO. LA ENTIDAD NO IDENTIFICA LA CLÁUSULA NI EL ANEXO DONDE CONSTARÍA "
    "EL TOPE QUE ALEGA. SE SOLICITA QUE LO PRECISE: UN TOPE QUE NO CONSTA POR ESCRITO EN EL "
    "ACUERDO NO ES OPONIBLE AL PRESTADOR. LA SUSTITUCIÓN UNILATERAL DE LA TARIFA EN VÍA DE "
    "GLOSA VULNERA EL PRINCIPIO PACTA SUNT SERVANDA (ART. 1602 DEL CÓDIGO CIVIL) Y LA BUENA "
    "FE CONTRACTUAL (ART. 871 DEL CÓDIGO DE COMERCIO), Y REQUIERE ACUERDO MODIFICATORIO "
    "ENTRE LAS PARTES. SE SOLICITA EL DESGLOSE ARITMÉTICO DE LOS $ 1.234.500 OBJETADOS: "
    "VALOR UNITARIO RECONOCIDO, TOPE QUE SE APLICA Y NORMA O CLÁUSULA QUE LO SUSTENTA. SE "
    "SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO ÍNTEGRO DE LO FACTURADO."
)
ESCRITO_N22_1 = (
    "ESE HUS NO ACEPTA GLOSA TA0801 POR CONCEPTO DE PRESUNTA APLICACIÓN DE TARIFA INDEBIDA O "
    "DESACTUALIZADA, DADO QUE EL VALOR OBJETADO DE $ 5.500 CORRESPONDE AL SERVICIO FACTURADO "
    "CON CUPS 871121 Y SE ENCUENTRA REGISTRADO EN LA FACTURA HUS9952201000. EN PRIMER LUGAR, "
    "LA EPS PROPONE UN CUPS ALTERNATIVO, PERO EL CUPS FACTURADO POR HUS ES EL 871121, EL "
    "CUAL CORRESPONDE EXACTAMENTE A LA RADIOGRAFÍA DE TÓRAX DESCRITA Y ESTÁ INTEGRADO EN EL "
    "ANEXO TARIFARIO DEL CONTRATO. EN SEGUNDO LUGAR, CUALQUIER MODIFICACIÓN POSTERIOR DEL "
    "TARIFARIO NO PUEDE APLICARSE RETROACTIVAMENTE A SERVICIOS YA PRESTADOS, EN APLICACIÓN "
    "DEL PRINCIPIO DE IRRETROACTIVIDAD DE LAS NORMAS Y DEL ARTÍCULO 17 DEL CÓDIGO CIVIL. LA "
    "AUDITORÍA DE LA ENTIDAD PAGADORA NO ESTÁ FACULTADA PARA MODIFICAR LAS TARIFAS POR VÍA "
    "DE GLOSA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO ÍNTEGRO DE LO FACTURADO."
)
ESCRITO_N26 = (
    "ESE HUS NO ACEPTA LA GLOSA TA0801 APLICADA POR CONCEPTO DE TARIFAS, INTERPUESTA POR LA "
    "ENTIDAD PAGADORA, POR VALOR OBJETADO DE $ 27.600. LA OBJECIÓN NO SE AJUSTA AL MARCO "
    "CONTRACTUAL NI NORMATIVO POR LAS SIGUIENTES RAZONES: EN PRIMER LUGAR, NO EXISTE "
    "CONTRATO PACTADO ENTRE LAS PARTES QUE CONTEMPLE UNA TARIFA CONVENIDA DISTINTA. LA "
    "FACTURACIÓN SE REALIZÓ CONFORME AL MANUAL DE TARIFAS PROPIAS DE LA ESE HOSPITAL "
    "UNIVERSITARIO DE SANTANDER. EN SEGUNDO LUGAR, NO ES ADMISIBLE APLICAR DESCUENTOS "
    "UNILATERALES SIN SOPORTE CONTRACTUAL. EN TERCER LUGAR, LA GLOSA CARECE DE EVIDENCIA DE "
    "UNA TARIFA DISTINTA QUE JUSTIFIQUE LA REDUCCIÓN APLICADA. EN CUANTO A LA TARIFA "
    "INSTITUCIONAL REQUERIDA: EL CÓDIGO 881302AMB (ECOGRAFIA ABDOMEN TOTAL - INCLUYE: "
    "HIGADO, PANCREAS, VESICULA, VIAS BILIARES, RIÑONES, BAZO, GRANDES VASOS, PELVIS Y "
    "FLANCOS) SE ENCUENTRA TARIFADO EN $196.600 EN EL MANUAL DE TARIFAS PROPIAS DE LA ESE "
    "HOSPITAL UNIVERSITARIO DE SANTANDER, ADOPTADO MEDIANTE LAS RESOLUCIONES 054, 124 Y 283 "
    "DE 2026, VIGENTES PARA LA FECHA DE PRESTACIÓN DEL SERVICIO Y AJUSTADAS CONFORME AL "
    "DECRETO 2423 DE 1996, QUE SE APORTA COMO SOPORTE DE LA TARIFA APLICADA. DE CONFORMIDAD "
    "CON LA CIRCULAR EXTERNA 047 DE 2025 DEL MINISTERIO DE SALUD (MANUAL TARIFARIO SOAT 2026 "
    "INDEXADO A UVB — VALOR UVB 2026: $12.110) Y EL DECRETO 780 DE 2016, EL MANUAL "
    "TARIFARIO SOAT RIGE SUPLETORIAMENTE A FALTA DE CONTRATO. POR SU PARTE, EL ARTÍCULO 871 "
    "DEL CÓDIGO DE COMERCIO CONSAGRA EL PRINCIPIO DE BUENA FE CONTRACTUAL, Y EL RÉGIMEN "
    "TARIFARIO Y CONTRACTUAL APLICABLE (PACTA SUNT SERVANDA — ART. 1602 C.C.) ESTABLECE EL "
    "DEBER DE LA ENTIDAD PAGADORA DE RECONOCER LOS VALORES DEBIDAMENTE FACTURADOS POR LOS "
    "SERVICIOS PRESTADOS. EN ESE ORDEN DE IDEAS, SE SOLICITA RESPETUOSAMENTE EL LEVANTAMIENTO "
    "DE LA GLOSA Y EL RECONOCIMIENTO ÍNTEGRO DEL VALOR FACTURADO CONFORME AL MANUAL "
    "TARIFARIO SOAT. DE PERSISTIR LA OBJECIÓN, SE INVITA A MESA DE CONCILIACIÓN DE "
    "AUDITORÍA (ART. 23 DEC. 4747/2007). COMUNICACIONES: CARTERA@HUS.GOV.CO, "
    "GLOSASYDEVOLUCIONES@HUS.GOV.CO."
)
# b1009 N16-3: «LA TARIFA PACTADA NO SE AJUSTA A…» niega, no afirma. Con el
# sujeto primero y sin el freno de la negación, la prueba del diagnóstico dio
# aquí un falso positivo.
ESCRITO_B1009_N16_3 = (
    "ESE HUS NO ACEPTA LA GLOSA APLICADA POR CONCEPTO DE DIFERENCIA TARIFARIA SOBRE EL "
    "CÓDIGO DEL PROCEDIMIENTO FACTURADO, INTERPUESTA POR LA EPS, RESPECTO DEL SERVICIO DE "
    "ATENCIÓN MÉDICA FACTURADO POR EL VALOR CONSIGNADO EN EL EXPEDIENTE, CONFORME AL CUPS "
    "DE LA FACTURA Y AL MANUAL TARIFARIO VIGENTE. LA AFIRMACIÓN DE LA AUDITORÍA DE QUE EL "
    "VALOR LIQUIDADO SUPERA LA TARIFA PACTADA NO SE AJUSTA A LA NORMATIVA VIGENTE, PUES EL "
    "CÁLCULO SE REALIZÓ APLICANDO EL SALARIO MÍNIMO DIARIO LEGAL VIGENTE, LA TABLA DE "
    "EQUIVALENCIAS OFICIAL DEL MINISTERIO DE SALUD Y EL MANUAL TARIFARIO SOAT ACTUALIZADO. "
    "LA EPS NO HA PRESENTADO EVIDENCIA QUE DEMUESTRE UNA TARIFA DISTINTA NI HA SEÑALADO "
    "ERROR EN LA HOMOLOGACIÓN DE CÓDIGOS. EL SUSTENTO LEGAL SE ENCUENTRA EN EL ARTÍCULO 2 DE "
    "LA LEY 100 DE 1993, QUE ESTABLECE LA OBLIGACIÓN DE APLICAR LA TARIFA OFICIAL EN LOS "
    "SERVICIOS DE SALUD; EN EL ARTÍCULO 5 DEL DECRETO 2423 DE 1996, QUE REGULA EL MANUAL "
    "TARIFARIO SOAT; Y EN LA RESOLUCIÓN 3100 DE 2019, QUE ACTUALIZA LAS TABLAS DE "
    "EQUIVALENCIAS DE CÓDIGOS CUPS. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)


class TestElFrenoVeLaAfirmacionSinCifra:
    @pytest.mark.parametrize(
        "escrito",
        [
            _BANCO["TA-G01"],
            _BANCO["TA-G06"],
            ESCRITO_N22_2,
            ESCRITO_N22_3,
            "EL VALOR CORRESPONDE AL MANUAL TARIFARIO.",
        ],
        ids=["TA-G01", "TA-G06", "N22-2", "N22-3", "corresponde-al"],
    )
    def test_la_afirmacion_sin_cifra_queda_frenada(self, escrito):
        assert _glosa_de_tarifa_sin_una_cifra(escrito, "TA0801")

    @pytest.mark.parametrize(
        "escrito",
        [
            "LA TARIFA PACTADA NO SE AJUSTA A LO FACTURADO POR EL HOSPITAL.",
            "LA TARIFA QUE APLICA LA ENTIDAD NO CORRESPONDE A LA PACTADA EN EL CONTRATO.",
            "EL VALOR RECONOCIDO NO CORRESPONDE A LA TARIFA PACTADA.",
            "EL VALOR RECONOCIDO NO CORRESPONDE AL MANUAL TARIFARIO VIGENTE.",
            ESCRITO_B1009_N16_3,
        ],
        ids=[
            "tarifa-no-se-ajusta",
            "tarifa-no-corresponde",
            "no-corresponde-a-la-tarifa",
            "no-corresponde-al-manual",
            "b1009-N16-3",
        ],
    )
    def test_la_negacion_no_es_una_afirmacion(self, escrito):
        assert not _glosa_de_tarifa_sin_una_cifra(escrito, "TA0801")

    def test_con_la_cuenta_la_afirmacion_pasa(self):
        """Lo que se frena es afirmar sin cifra, no afirmar."""
        assert not _glosa_de_tarifa_sin_una_cifra(
            "LA TARIFA APLICADA CORRESPONDE EXACTAMENTE A LA DEL ANEXO: 9,07 UVB × $12.110 = "
            "$109.800, QUE ES LO FACTURADO.",
            "TA0801",
        )


def _servidas(Sesion, *, con_cuenta: bool, glosa: str = GLOSA_N26) -> list[str]:
    """Una entidad sin contrato en la malla: así ningún otro filtro aparta la
    TA-G01 ni la TA-G06, y lo único que decide es el freno de la tarifa."""
    from app.services.few_shot_gold import obtener_ejemplos_gold

    db = Sesion()
    try:
        ejemplos = obtener_ejemplos_gold(
            db,
            "OTRA / SIN DEFINIR",
            "TA0801",
            texto_glosa=glosa,
            fecha_hecho=date(2026, 9, 15),
            max_ejemplos=20,
            el_motor_pone_la_cuenta=con_cuenta,
        )
    finally:
        db.close()
    return [e["argumento"][:80] for e in ejemplos]


# 13-10-2026 (batería 9c39ebc3, BB-1): la TA-G06 contesta una tarifa
# «DESACTUALIZADA» y solo se sirve si la glosa habla de eso; N26 no. Para que lo
# único que decida siga siendo el freno, la TA-G06 se mide con N26 hablando de
# la vigencia.
_GLOSA_PARA = {
    "TA-G01": GLOSA_N26,
    "TA-G06": GLOSA_N26.replace(
        "SE APLICA LA TARIFA PACTADA",
        "LA TARIFA FACTURADA ESTA DESACTUALIZADA, SE APLICA LA PACTADA",
    ),
}


class TestElSelectorNoSirveLaPlantillaQueElFrenoBloquearia:
    @pytest.mark.parametrize("codigo", ["TA-G01", "TA-G06"])
    def test_sin_la_cuenta_del_motor_no_se_sirve(self, banco_hus, codigo):
        glosa = _GLOSA_PARA[codigo]
        assert _BANCO[codigo][:80] not in _servidas(banco_hus, con_cuenta=False, glosa=glosa)

    @pytest.mark.parametrize("codigo", ["TA-G01", "TA-G06"])
    def test_con_la_cuenta_del_motor_si_se_sirve(self, banco_hus, codigo):
        glosa = _GLOSA_PARA[codigo]
        assert _BANCO[codigo][:80] in _servidas(banco_hus, con_cuenta=True, glosa=glosa)


class TestElAvisoDeLaCuentaSoloCuentaCifrasDeLaCuenta:
    @pytest.mark.parametrize(
        "escrito, glosa",
        [(ESCRITO_N17_1, GLOSA_N17), (ESCRITO_N22_1, GLOSA_N22)],
        ids=["N17-1-solo-el-anio", "N22-1-solo-el-cups"],
    )
    def test_el_anio_y_el_cups_no_son_la_cuenta(self, escrito, glosa):
        assert _la_liquidacion_calculada_no_aparece(escrito, glosa, "TA0801")

    def test_las_resoluciones_tampoco_son_la_cuenta(self):
        escrito = (
            "EL CUPS 883101 ESTÁ EN LA RESOLUCIÓN 054 DE 2026 Y EN LA RESOLUCIÓN 124 DE 2026 "
            "DEL HUS. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA POR $ 1.234.500."
        )
        assert _la_liquidacion_calculada_no_aparece(escrito, GLOSA_N17, "TA0801")

    def test_n26_trae_la_tarifa_del_tarifario_y_no_sale(self):
        """N26 escribe los $196.600 del catálogo: la cifra de la cuenta está."""
        assert not _la_liquidacion_calculada_no_aparece(ESCRITO_N26, GLOSA_N26, "TA0801")

    def test_la_cifra_del_tarifario_basta(self):
        escrito = "LA RESONANCIA ESTÁ TARIFADA EN $662.400 EN EL MANUAL PROPIO DEL HUS."
        assert not _la_liquidacion_calculada_no_aparece(escrito, GLOSA_N17, "TA0801")
