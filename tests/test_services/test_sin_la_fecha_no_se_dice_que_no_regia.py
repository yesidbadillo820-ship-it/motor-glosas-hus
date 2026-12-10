"""P-71 (G-73, 09-12-2026): sin la fecha del servicio, el párrafo no dice que el contrato no
regía.

Sin el RIPS, la fecha que escoge el contrato es la del formulario (la radicación). Con ella,
si el contrato ya había terminado, el motor escribía «…CUYO PLAZO CORRIÓ HASTA EL…; A LA FECHA
DE PRESTACIÓN DEL SERVICIO FACTURADO NO OBRABA ADICIÓN VIGENTE…» o «EL CONTRATO X NO SE
ENCUENTRA VIGENTE» (M128, M136, M144, M154, M196, M239, M253, M258, M295 y M300 de la batería
masiva). Si el servicio fue antes del vencimiento, eso es falso y va en contra del hospital.

Yesid, 09-12-2026: «R: de acuerdo con las 54». Quedó: «Sin la fecha del servicio, el párrafo
no dice que el contrato no regía: dice que falta la fecha. Con el RIPS del servidor de
facturación, el caso baja».

Las glosas son inventadas; los contratos, los de la malla del motor.
"""

from __future__ import annotations

from datetime import date

import pytest

from app.services import glosa_service as gs
from app.services.contrato_sin_fecha import afirmaciones_del_contrato
from app.services.malla_contractual import premisa_contractual

SIN_LA_FECHA = "SIN LA FECHA DE PRESTACIÓN DEL SERVICIO NO SE SABE"
LO_QUE_NO_SE_DICE = ("NO OBRABA", "NO EXISTÍA", "DESPUÉS DE LA FECHA", "NO SE ENCUENTRA VIGENTE")
GLOSA_TOPE = (
    "TA0801 - EL VALOR FACTURADO SUPERA LA TARIFA PACTADA - CUPS 890201 - VALOR OBJETADO: $ 45.600"
)

# (pagador, la fecha del formulario, lo que se decía con ella)
FUERA_DEL_PLAZO = [
    pytest.param(
        "POLICIA NACIONAL", date(2026, 9, 30), "CUYO PLAZO CORRIÓ HASTA EL 15/08/2026", id="vencido"
    ),
    pytest.param(
        "FAMISANAR EPS", date(2026, 3, 1), "CUYO PLAZO INICIÓ EL 15/04/2026", id="por-empezar"
    ),
]


class TestLaPremisaDeLaMalla:
    @pytest.mark.parametrize("eps, fecha, con_la_fecha", FUERA_DEL_PLAZO)
    def test_con_la_fecha_del_rips_sigue_igual(self, eps, fecha, con_la_fecha):
        assert con_la_fecha in premisa_contractual(eps, fecha)

    @pytest.mark.parametrize("eps, fecha, con_la_fecha", FUERA_DEL_PLAZO)
    def test_sin_ella_dice_que_falta_la_fecha(self, eps, fecha, con_la_fecha):
        sin = premisa_contractual(eps, fecha, fecha_cierta=False)
        assert SIN_LA_FECHA in sin
        assert "ENTRE LAS PARTES EXISTE EL CONTRATO" in sin
        for frase in LO_QUE_NO_SE_DICE:
            assert frase not in sin, frase
        # Y no le da al freno del contrato sin fecha (MG-12) nada que marcar.
        assert afirmaciones_del_contrato(sin, eps=eps) == []

    def test_el_dispensario_conserva_su_texto(self):
        """DS-09: no nombra el 440 ni dice que venció; con o sin la fecha cierta."""
        fecha = date(2026, 11, 1)
        con = premisa_contractual("DISPENSARIO MEDICO", fecha)
        assert premisa_contractual("DISPENSARIO MEDICO", fecha, fecha_cierta=False) == con
        assert "NO SE NIEGA EL VÍNCULO CONTRACTUAL" in con

    def test_el_contrato_que_cubre_la_fecha_no_cambia(self):
        """Ese caso lo cubre MG-12 (el párrafo lo calla y el freno lo marca)."""
        fecha = date(2026, 11, 1)
        con = premisa_contractual("NUEVA EPS", fecha)
        assert premisa_contractual("NUEVA EPS", fecha, fecha_cierta=False) == con


class TestElParrafoDeTarifa:
    def test_el_contrato_de_la_malla_fuera_de_plazo(self):
        p = gs._parrafo_tarifario_determinista(
            GLOSA_TOPE,
            {"numero": "", "tarifa": ""},
            "$ 45.600",
            eps="POLICIA NACIONAL",
            fecha_hecho=date(2026, 9, 30),
            codigo="TA0801",
            fecha_cierta=False,
        )
        assert SIN_LA_FECHA in p
        for frase in LO_QUE_NO_SE_DICE:
            assert frase not in p, frase

    def test_la_ficha_con_el_contrato_vencido(self):
        ficha = {"numero": "CSS009-2024", "tarifa": "SOAT -10%", "_vigencia_vencida": True}
        sin = gs._parrafo_tarifario_determinista(
            GLOSA_TOPE, ficha, "$ 45.600", codigo="TA0801", fecha_cierta=False
        )
        assert f"{SIN_LA_FECHA} SI EL CONTRATO CSS009-2024 LA CUBRÍA" in sin
        assert "NO SE ENCUENTRA VIGENTE" not in sin
        assert "BASE TARIFARIA APLICABLE" not in sin
        # Control: con la fecha del RIPS, como antes.
        con = gs._parrafo_tarifario_determinista(GLOSA_TOPE, ficha, "$ 45.600", codigo="TA0801")
        assert "EL CONTRATO CSS009-2024 NO SE ENCUENTRA VIGENTE" in con

    def test_la_nota_para_el_auditor_dice_que_falta_la_fecha(self):
        p = gs._parrafo_tarifario_determinista(
            GLOSA_TOPE,
            {"numero": "CSS009-2024", "_vigencia_vencida": True},
            "$ 45.600",
            codigo="TA0801",
            fecha_cierta=False,
        )
        nota = gs._nota_del_parrafo_tarifario(p)
        assert "el párrafo dice que falta la fecha" in nota
        assert "armado con los datos de la malla" not in nota


class TestElTextoFijoDeTarifa:
    def test_sin_la_fecha_del_rips(self):
        texto = gs.generar_texto_injustificada(
            "POLICIA NACIONAL",
            "TA0801",
            "$ 45.600",
            texto_contextual=GLOSA_TOPE,
            fecha_hecho=date(2026, 9, 30),
            fecha_cierta=False,
        )
        assert SIN_LA_FECHA in texto
        for frase in LO_QUE_NO_SE_DICE:
            assert frase not in texto, frase

    def test_control_con_la_fecha_del_rips(self):
        texto = gs.generar_texto_injustificada(
            "POLICIA NACIONAL",
            "TA0801",
            "$ 45.600",
            texto_contextual=GLOSA_TOPE,
            fecha_hecho=date(2026, 9, 30),
        )
        assert "NO OBRABA ADICIÓN VIGENTE" in texto
        assert SIN_LA_FECHA not in texto
