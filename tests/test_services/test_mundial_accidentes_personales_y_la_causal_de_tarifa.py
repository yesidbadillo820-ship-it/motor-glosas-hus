"""Mundial: la glosa de accidentes personales y la definición de la causal de tarifa.

01-12-2026. El robot de las aseguradoras (MG-30) re-analizó 10 glosas de COMPAÑIA
MUNDIAL DE SEGUROS y 9 salieron NO LISTO. Yesid: «ARREGLA LO DE MUNDIAL». El
diagnóstico de la base del PC (DIAGNOSTICO_MUNDIAL_01122026_0838) mostró dos errores
del motor; lo demás eran fallas reales de los escritos, que el motor frenó bien.

1. GL-8041, «COMPAÑIA MUNDIAL DE SEGUROS S.A. ACCIDENTES PERSONALES». El alias
   «MUNDIAL» la llevaba al contrato «SEGUROS MUNDIAL ARL» (SOAT UVB −3 %). El escrito
   decía, con razón, que no hay contrato, y quedó NO LISTO por «contradecir el
   contrato cargado». Lo mismo le pasaba a AURORA, que tiene un contrato de ARL y otro
   de AP: la de accidentes personales salía con el número del de ARL.
2. GL-7552, TA0801. El escrito repetía la causal del Manual Único de Glosas, «LOS
   SOPORTES DE COBRO PRESENTAN DIFERENCIAS CON LOS VALORES PACTADOS O ESTABLECIDOS
   POR LA NORMA», y el freno lo tomó por «un contrato que el motor no conoce».
"""

from __future__ import annotations

from datetime import date

import pytest

from app.services import malla_contractual as mc
from app.services.contrato_sin_fecha import afirmaciones_de_un_contrato

MUNDIAL_AP = "COMPAÑIA MUNDIAL DE SEGUROS S.A. ACCIDENTES PERSONALES"
MUNDIAL_SOAT = "COMPAÑIA MUNDIAL DE SEGUROS S.A. SOAT UVB"
SEPTIEMBRE = date(2026, 9, 15)  # rige el de la ARL de Mundial (15-05-2026 a 14-05-2027)
MARZO = date(2026, 3, 15)  # rigen los dos de AURORA (01-09-2025 a 31-08-2026)


def _vigente(pagador: str, dia: date) -> str | None:
    c = mc.vigente(pagador, dia)
    return c.nombre_malla if c else None


class TestLaLineaDelPagador:
    def test_la_de_accidentes_personales_de_mundial_no_toma_el_contrato_de_la_arl(self):
        assert mc.contratos_de(MUNDIAL_AP) == []
        assert _vigente(MUNDIAL_AP, SEPTIEMBRE) is None

    def test_la_ficha_que_recibe_la_ia_dice_sin_contrato(self):
        from app.services.glosa_ia_prompts import get_contrato

        ficha = get_contrato(MUNDIAL_AP, SEPTIEMBRE)
        assert ficha["numero"] == "SIN CONTRATO PACTADO"
        assert "SOAT PLENO" in ficha["tarifa"]

    def test_el_motor_la_trata_como_entidad_sin_contrato(self):
        """Es lo que lee el freno del «contrato que el motor no conoce»."""
        from app.services.glosa_service import _hay_contrato_en_la_malla

        assert not _hay_contrato_en_la_malla(MUNDIAL_AP)

    @pytest.mark.parametrize(
        "pagador, esperado",
        [
            # La ARL de Mundial sigue con su contrato.
            ("SEGUROS MUNDIAL ARL", "SEGUROS MUNDIAL ARL"),
            ("COMPAÑIA MUNDIAL DE SEGUROS S.A. RIESGOS LABORALES", "SEGUROS MUNDIAL ARL"),
            # Sin la línea en el nombre, como antes: el único contrato de Mundial.
            ("COMPAÑIA MUNDIAL DE SEGUROS S.A.", "SEGUROS MUNDIAL ARL"),
            # El SOAT ya tenía su regla (31-08-2026): sin contrato.
            (MUNDIAL_SOAT, None),
        ],
    )
    def test_lo_demas_de_mundial_no_cambia(self, pagador, esperado):
        assert _vigente(pagador, SEPTIEMBRE) == esperado

    def test_aurora_cada_linea_con_su_contrato(self):
        assert _vigente("SEGUROS AURORA ACCIDENTES PERSONALES", MARZO) == "SEGUROS AURORA / AP"
        assert mc.vigente("SEGUROS AURORA ACCIDENTES PERSONALES", MARZO).numero == "GID AP 0090"
        assert _vigente("SEGUROS AURORA ARL", MARZO) == "SEGUROS AURORA / ARL"
        # Sin la línea en el nombre, como antes.
        assert len(mc.contratos_de("SEGUROS AURORA")) == 2

    def test_un_contrato_que_dice_cubrir_las_dos_sirve_para_las_dos(self):
        """POSITIVA: «ARL: accidente de trabajo, enfermedad profesional y accidentes
        personales»."""
        assert _vigente("POSITIVA COMPAÑIA DE SEGUROS ACCIDENTES PERSONALES", SEPTIEMBRE) == (
            "POSITIVA"
        )

    def test_hdi_solo_tiene_contrato_de_arl(self):
        assert _vigente("HDI SEGUROS ACCIDENTES PERSONALES", SEPTIEMBRE) is None
        assert _vigente("HDI SEGUROS ARL", SEPTIEMBRE) == "HDI SEGUROS ARL"

    @pytest.mark.parametrize(
        "nombre, linea",
        [
            (MUNDIAL_AP, "AP"),
            ("SEGUROS AURORA ARL", "ARL"),
            ("POSITIVA RIESGOS PROFESIONALES", "ARL"),
            ("COMPAÑIA MUNDIAL DE SEGUROS S.A.", ""),
            # Las dos a la vez no dicen cuál: como antes.
            ("ARL Y ACCIDENTES PERSONALES", ""),
            # «AP» suelto en el nombre del pagador no basta.
            ("CAPRESOCA EPS", ""),
            ("NUEVA EPS AP", ""),
        ],
    )
    def test_la_linea_del_nombre(self, nombre, linea):
        assert mc._linea(nombre) == linea


# La frase real de la GL-7552, entera, y la misma atribuida a la glosa.
CAUSAL_REPETIDA = [
    "LOS SOPORTES DE COBRO PRESENTAN DIFERENCIAS CON LOS VALORES PACTADOS O ESTABLECIDOS "
    "POR LA NORMA, SIN EMBARGO EL HOSPITAL FACTURÓ A TARIFA SOAT PLENA.",
    "LA GLOSA TA0801 SEÑALA QUE LOS SOPORTES DE COBRO PRESENTAN DIFERENCIAS CON LOS "
    "VALORES PACTADOS O ESTABLECIDOS POR LA NORMA, SIN EMBARGO EL VALOR ES EL DEL MANUAL.",
    "EL CARGO PRESENTA DIFERENCIAS CON LA TARIFA PACTADA O ESTABLECIDA POR LA NORMA.",
]
# Estas sí afirman un contrato, y siguen frenadas. La última es la de la GL-7071.
AFIRMAN_UN_CONTRATO = [
    "EL SERVICIO SE COBRÓ AL VALOR PACTADO EN EL CONTRATO.",
    "EL HOSPITAL COBRÓ LOS VALORES PACTADOS CON LA ENTIDAD.",
    "EL SERVICIO FUE FACTURADO CONFORME A LA TARIFA SOAT PLENO, DE ACUERDO CON EL CONTRATO "
    "SIN CONTRATO PACTADO VIGENTE.",
]


class TestLaCausalDeTarifaNoEsUnContrato:
    @pytest.mark.parametrize("frase", CAUSAL_REPETIDA)
    def test_repetir_la_causal_no_es_afirmar_un_contrato(self, frase):
        assert afirmaciones_de_un_contrato(frase, eps=MUNDIAL_SOAT) == []

    @pytest.mark.parametrize("frase", AFIRMAN_UN_CONTRATO)
    def test_lo_que_si_afirma_un_contrato_sigue_frenado(self, frase):
        assert afirmaciones_de_un_contrato(frase, eps=MUNDIAL_SOAT)
