"""P-43 (Yesid, 09-12-2026, G-73: «E: de acuerdo con la propuesta de cada una»). Lo
propuesto: «Se frena (NO LISTO), para que el auditor lo mire. Un escrito que se
contradice en la cifra le da a la entidad el argumento para ratificar».

Salió de la batería 9c39ebc3 (13-10-2026, N17): el escrito reconocía que lo facturado
supera la tarifa de referencia (MG-06) y aun así pedía el pago íntegro, y salía LISTO.
Es un freno del escrito (`frenos_del_escrito`): no reescribe el texto, deja el escrito
NO LISTO con su motivo.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.services import frenos_del_escrito as F

RECONOCE_Y_PIDE_TODO = (
    "ESE HUS NO ACEPTA LA GLOSA TA0201. SI BIEN EL VALOR FACTURADO SUPERA LA TARIFA "
    "INSTITUCIONAL DE REFERENCIA, SE SOLICITA EL PAGO TOTAL DEL SERVICIO PRESTADO."
)


class TestElDetector:
    def test_reconoce_el_excedente_y_pide_todo(self):
        frase = F.reconoce_el_excedente_y_pide_todo(RECONOCE_Y_PIDE_TODO)
        assert "SUPERA LA TARIFA INSTITUCIONAL DE REFERENCIA" in frase

    @pytest.mark.parametrize(
        "escrito",
        [
            # Cuenta lo que afirma la entidad, para refutarlo.
            "ESE HUS NO ACEPTA LA GLOSA. LA ENTIDAD AFIRMA QUE EL VALOR FACTURADO SUPERA LA "
            "TARIFA DE REFERENCIA, LO CUAL NO ES CIERTO: SE LIQUIDÓ CON LA TARIFA PACTADA.",
            # Lo niega.
            "ESE HUS NO ACEPTA LA GLOSA: EL VALOR FACTURADO NO SUPERA LA TARIFA DE REFERENCIA.",
            # Acepta la diferencia: no pide todo.
            "EL VALOR FACTURADO SUPERA LA TARIFA DE REFERENCIA; ESE HUS ACEPTA LA DIFERENCIA "
            "Y SOLICITA EL PAGO DEL RESTO.",
            # Acepta una parte con su código.
            "EL VALOR FACTURADO SUPERA LA TARIFA DE REFERENCIA. RE9801: SE ACEPTA LA DIFERENCIA.",
            # No pide el pago completo ni dice que no acepta.
            "EL VALOR FACTURADO SUPERA LA TARIFA DE REFERENCIA, SEGÚN EL CUADRO ADJUNTO.",
            # Habla de la tarifa sin reconocer que lo facturado la supera.
            "ESE HUS NO ACEPTA LA GLOSA: SE FACTURÓ CON LA TARIFA INSTITUCIONAL DE REFERENCIA.",
        ],
    )
    def test_lo_que_no_cuenta(self, escrito):
        assert F.reconoce_el_excedente_y_pide_todo(escrito) == ""

    def test_sin_tildes_ni_mayusculas_tambien(self):
        assert F.reconoce_el_excedente_y_pide_todo(
            "Ese HUS no acepta la glosa. El valor facturado es superior a la tarifa de "
            "referencia y se pide el levantamiento total."
        )


class TestElRecuadro:
    def test_el_escrito_de_la_ia_queda_no_listo(self):
        import app.services.glosa_service as gs

        dictamen = f"<div><b>ARGUMENTACIÓN JURÍDICA</b><p>{RECONOCE_Y_PIDE_TODO}</p></div>"
        correcciones: list[str] = []
        salida = gs._con_los_frenos_del_escrito(
            dictamen,
            texto_glosa="TA0201 DIFERENCIA EN TARIFA",
            fuentes="TA0201",
            codigo="TA0201",
            filas_del_plan=[],
            correcciones=correcciones,
        )
        assert F.MARCA_EXCEDENTE_Y_PIDE_TODO in salida
        assert any("supera la tarifa de referencia" in c for c in correcciones)
        assert F.MOTIVO_EXCEDENTE_Y_PIDE_TODO in gs._bloqueos_para_radicar(salida, None)

    def test_el_escrito_coherente_no_se_frena(self):
        import app.services.glosa_service as gs

        dictamen = (
            "<div><b>ARGUMENTACIÓN JURÍDICA</b><p>ESE HUS NO ACEPTA LA GLOSA: EL VALOR "
            "FACTURADO CORRESPONDE A LA TARIFA PACTADA EN EL CONTRATO.</p></div>"
        )
        salida = gs._con_los_frenos_del_escrito(
            dictamen,
            texto_glosa="TA0201 DIFERENCIA EN TARIFA",
            fuentes="TA0201",
            codigo="TA0201",
            filas_del_plan=[],
            correcciones=[],
        )
        assert F.MARCA_EXCEDENTE_Y_PIDE_TODO not in salida


class TestCorregirAMano:
    def _glosa(self):
        return SimpleNamespace(
            texto_glosa_original="TA0201 DIFERENCIA EN TARIFA",
            codigo_glosa="TA0201",
            eps="NUEVA EPS",
            cups_servicio="890202",
            servicio_descripcion="",
            concepto_glosa="",
            valor_aceptado=0,
            estado="EN_REVISION",
            veredicto_soportes=None,
        )

    def test_lo_vuelve_a_mirar(self):
        from app.services.escrito_cambiado import revisar

        html = (
            '<div class="dictamen"><b>ARGUMENTACIÓN JURÍDICA</b><div style="white-space:'
            f'pre-wrap;">{RECONOCE_Y_PIDE_TODO}</div></div>'
        )
        assert F.MOTIVO_EXCEDENTE_Y_PIDE_TODO in revisar(self._glosa(), html).motivos

    def test_si_se_arregla_el_recuadro_se_va(self):
        from app.services.escrito_cambiado import revisar

        arreglado = (
            '<div class="dictamen"><b>ARGUMENTACIÓN JURÍDICA</b><div style="white-space:'
            'pre-wrap;">ESE HUS NO ACEPTA LA GLOSA TA0201: EL VALOR FACTURADO ES EL DE LA '
            "TARIFA PACTADA EN EL CONTRATO VIGENTE.</div></div>"
        )
        assert F.MOTIVO_EXCEDENTE_Y_PIDE_TODO not in revisar(self._glosa(), arreglado).motivos

    def test_esta_entre_las_marcas_que_se_vuelven_a_mirar(self):
        from app.services.escrito_cambiado import _marcas_que_se_vuelven_a_mirar

        assert F.MARCA_EXCEDENTE_Y_PIDE_TODO in _marcas_que_se_vuelven_a_mirar()
