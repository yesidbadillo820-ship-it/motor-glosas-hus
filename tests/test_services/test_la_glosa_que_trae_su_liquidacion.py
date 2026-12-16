"""P-59: el párrafo de tarifa cuando la glosa ya trae su liquidación (G-73, 09-12-2026).

Yesid: «R: de acuerdo con las 54». Quedó: «Quitar esas dos frases cuando la glosa trae su
liquidación: dicen algo que no es cierto. La de pacta sunt servanda se queda».

El caso es N06 de la batería del 14-10: FAMISANAR escribe el valor unitario que reconoce
(279.900), las unidades (3) y la tarifa que aplicó (SOAT UVB −5 %). Aun así el párrafo del
motor decía «LA ENTIDAD NO IDENTIFICA LA CLÁUSULA NI EL ANEXO» y pedía «EL DESGLOSE
ARITMÉTICO». Vale también para la ratificación de tarifa (usa el mismo párrafo).
"""

from __future__ import annotations

from app.services.glosa_service import (
    _la_glosa_trae_su_liquidacion,
    _parrafo_tarifario_determinista,
    generar_texto_tarifa_por_debajo,
)

#: El texto real de N06 (tools/bateria_ia_casos_2.json), con sus cifras.
N06 = (
    "TA5801 - Los cargos por procedimientos quirúrgicos o intervencionistas que vienen "
    "relacionados o justificados en los soportes de cobro presentan diferencias con los valores "
    "pactados o establecidos por la norma - CUPS 120B01 - SALA ESPECIAL (INCUBADORA III NIVEL) - "
    "Valor objetado: $ 660.300 - SE REALIZA OBJECIÓN POR MAYOR VALOR COBRADO DE ACUERDO A "
    "TARIFA CONTRATADA CON EPS FAMISANAR PARA EL SERVICIO INTERNACION EN UNIDAD DE CUIDADO "
    "BASICO NEONATAL (CUNA O INCUBADORA) CÓDIGO 120B01 SE RECONOCE LO AUTORIZADO; SE OBJETA "
    "DIFERENCIA DE $ 660300 DE 3 UNIDAD(ES), VALOR UNITARIO CONTRATADO PARA LA FECHA DE "
    "PRESTACIÓN DEL SERVICIO CON EPS FAMISANAR 279,900 EQUIVALENTE A TARIFA SOAT_UVB-2026 + "
    "-5%VALOR UNITARIO FACTURADO POR IPS $ 500,000$660300"
)
#: Una glosa de tope sin liquidación: no dice cuánto reconoce ni de dónde sale.
SIN_LIQUIDACION = (
    "TA0801 - EL VALOR UNITARIO DEL CLAVO SUPERA EL TOPE CONTRACTUAL. Valor objetado: $ 7.310.000"
)
FICHA = {"numero": "CONTRATO S13103104958", "tarifa": "SOAT UVB -5%"}


class TestElDetector:
    def test_n06_trae_su_liquidacion(self):
        assert _la_glosa_trae_su_liquidacion(N06)

    def test_sin_la_cifra_no(self):
        assert not _la_glosa_trae_su_liquidacion(SIN_LIQUIDACION)
        assert not _la_glosa_trae_su_liquidacion("VALOR UNITARIO RECONOCIDO SEGÚN EL CONTRATO.")
        assert not _la_glosa_trae_su_liquidacion("")


class TestElParrafoDeTarifa:
    def test_con_la_liquidacion_no_dice_lo_que_no_es_cierto(self):
        p = _parrafo_tarifario_determinista(N06, FICHA, "$ 660.300").upper()
        assert "NO IDENTIFICA LA CLÁUSULA NI EL ANEXO" not in p
        assert "DESGLOSE ARITMÉTICO" not in p

    def test_sin_la_liquidacion_sigue_como_antes(self):
        p = _parrafo_tarifario_determinista(SIN_LIQUIDACION, FICHA, "$ 7.310.000").upper()
        assert "NO IDENTIFICA LA CLÁUSULA NI EL ANEXO" in p
        assert "DESGLOSE ARITMÉTICO" in p
        assert "PACTA SUNT SERVANDA" in p

    def test_la_de_pacta_sunt_servanda_se_queda(self):
        tope = N06 + " SUPERA EL TOPE CONTRACTUAL."
        p = _parrafo_tarifario_determinista(tope, FICHA, "$ 660.300").upper()
        assert "NO IDENTIFICA LA CLÁUSULA NI EL ANEXO" not in p
        if "TOPE" in p:  # solo cuando el párrafo contesta un tope
            assert "PACTA SUNT SERVANDA" in p
            assert "ACUERDO MODIFICATORIO" in p


class TestLoFacturadoPorDebajo:
    INFO = {
        "tarifa": {"eps": "FAMISANAR EPS"},
        "valor_reconocido": 279_900.0,
        "unidades": 3,
    }

    def test_con_el_unitario_reconocido_no_pide_el_desglose(self):
        info = {**self.INFO, "reconocido_es_unitario": True}
        t = generar_texto_tarifa_por_debajo("TA5801", 660_300.0, info, "LA CUENTA DEL MOTOR.")
        assert "DESGLOSE ARITMÉTICO" not in t

    def test_sin_el_unitario_lo_sigue_pidiendo(self):
        info = {**self.INFO, "reconocido_es_unitario": False}
        t = generar_texto_tarifa_por_debajo("TA5801", 660_300.0, info, "LA CUENTA DEL MOTOR.")
        assert "DESGLOSE ARITMÉTICO" in t


class TestLaNotaParaElAuditor:
    def test_sin_fecha_y_con_liquidacion_dice_lo_que_puso(self):
        from app.services.glosa_service import _nota_del_parrafo_tarifario

        parrafo = (
            "EN CUANTO A LA OBJECIÓN TARIFARIA: LA SUSTITUCIÓN UNILATERAL DE LA TARIFA EN VÍA "
            "DE GLOSA VULNERA EL PRINCIPIO PACTA SUNT SERVANDA (ART. 1602 DEL CÓDIGO CIVIL)."
        )
        nota = _nota_del_parrafo_tarifario(parrafo)
        assert "pacta sunt servanda" in nota and "ya traía su liquidación" in nota
        assert "desglose" not in nota.lower()
