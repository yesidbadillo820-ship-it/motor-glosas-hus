"""Lo que destapó el archivo de 5.104 respuestas cargado a DGH el 16-09-2026.

El auditor entregó el export del DGH con TODAS las respuestas que el motor le
había generado: 5.104 renglones, $531.381.636 objetados. Leídas como las leería
la EPS, sólo 190 renglones estaban limpios.

Dos defectos del motor se arreglan acá. Los dos son de la plantilla fija de
tarifas, que es la que contestó la mayor parte del archivo.

────────────────────────────────────────────────────────────────────────────
1. UNA NOTA INTERNA RADICADA A LA EPS — 3.599 renglones, $288.137.707

   El escrito citaba la norma así:

     «...(MANUAL TARIFARIO SOAT INDEXADO A LA UVB VIGENTE A LA FECHA DE LA
      PRESTACIÓN — VALOR A CONFIRMAR CON LA FECHA DEL SERVICIO ANTES DE
      RADICAR)»

   Ese paréntesis es una instrucción para el auditor del HUS, no un argumento
   jurídico. Lo que la entidad lee es al hospital diciéndole por escrito que no
   confirmó el valor que está reclamando. Con eso ratifica sin discutir el
   fondo — y con razón.

────────────────────────────────────────────────────────────────────────────
2. EL FRENO DE «SIN UNA SOLA CIFRA» NO VEÍA ESTA PLANTILLA — 3.522 renglones,
   $336.634.627

   La entidad objetó «MAYOR VALOR COBRADO EN SERVICIO (890701-CONSULTA DE
   URGENCIAS POR MEDICINA GENERAL) $97.671». Toda la discusión es la cifra.
   El escrito contestó con siete normas y no escribió un solo número más que
   el que la propia entidad había puesto.

   El freno que bloquea eso existía desde el 15-09 y no se disparó, por dos
   huecos de redacción:
     · «CONFORME AL MANUAL TARIFARIO» — la «L» de «AL» rompía el patrón.
     · «LA FACTURACIÓN SE REALIZÓ BAJO TARIFA SOAT PLENA» — afirmar que se
       facturó A una tarifa no estaba en la lista de formas de afirmar
       conformidad, aunque dice exactamente lo mismo.
"""

from __future__ import annotations

from app.services.glosa_service import (
    _glosa_de_tarifa_sin_una_cifra,
    _quitar_causal_propia_del_cuerpo,
    generar_texto_injustificada,
)


def _el_escrito(codigo="TA2901", valor="$ 97.671", fecha=None):
    return _quitar_causal_propia_del_cuerpo(
        generar_texto_injustificada("COOSALUD", codigo=codigo, valor=valor, fecha_hecho=fecha),
        codigo,
    )


class TestLaNotaInternaNoSaleARadicar:
    def test_el_escrito_no_le_dice_a_la_eps_antes_de_radicar(self):
        assert "ANTES DE RADICAR" not in _el_escrito().upper()

    def test_tampoco_confiesa_que_el_valor_esta_por_confirmar(self):
        assert "A CONFIRMAR" not in _el_escrito().upper()

    def test_la_norma_se_sigue_citando_completa(self):
        t = _el_escrito().upper()
        assert "CIRCULAR EXTERNA 047 DE 2025" in t
        assert "UVB VIGENTE A LA FECHA DE LA PRESTACIÓN DEL SERVICIO" in t

    def test_con_fecha_de_2026_sigue_nombrando_la_uvb(self):
        from datetime import date

        assert "12.110" in _el_escrito(fecha=date(2026, 3, 1))


class TestElFrenoYaVeLaPlantillaFija:
    def test_bloquea_la_plantilla_de_tarifas_sin_cifras(self):
        assert _glosa_de_tarifa_sin_una_cifra(_el_escrito(), "TA2901")

    def test_el_motivo_le_dice_al_auditor_que_hacer(self):
        motivo = _glosa_de_tarifa_sin_una_cifra(_el_escrito(), "TA2901")
        assert "Agregue la cuenta antes de radicar" in motivo

    def test_conforme_al_manual_tarifario_ya_cuenta(self):
        t = "EL VALOR SE RECONOCE CONFORME AL MANUAL TARIFARIO SOAT. $ 97.671"
        assert _glosa_de_tarifa_sin_una_cifra(t, "TA0701")

    def test_se_realizo_bajo_tarifa_ya_cuenta(self):
        t = "LA FACTURACIÓN SE REALIZÓ BAJO TARIFA SOAT PLENA. $ 97.671"
        assert _glosa_de_tarifa_sin_una_cifra(t, "TA2901")


class TestNoBloqueaLoQueSiEstaBien:
    """Una red que bloquea de más es peor que no tenerla."""

    def test_deja_pasar_el_escrito_que_si_hace_la_cuenta(self):
        bueno = _el_escrito().replace(
            "TARIFA SOAT PLENA.",
            "TARIFA SOAT PLENA: EL CUPS 890701 ESTÁ TARIFADO EN 8,07 UVB × "
            "$12.110 = $97.728, QUE ES EL VALOR FACTURADO.",
        )
        assert not _glosa_de_tarifa_sin_una_cifra(bueno, "TA2901")

    def test_no_toca_las_glosas_que_no_son_de_tarifa(self):
        assert not _glosa_de_tarifa_sin_una_cifra(_el_escrito(), "SO0101")
        assert not _glosa_de_tarifa_sin_una_cifra(_el_escrito(), "CO0601")

    def test_no_toca_un_escrito_que_no_afirma_tarifa(self):
        t = (
            "ESE HUS NO ACEPTA LA GLOSA POR EXTEMPORÁNEA: TRANSCURRIERON 33 DÍAS "
            "HÁBILES Y OPERÓ LA ACEPTACIÓN TÁCITA. $ 97.671"
        )
        assert not _glosa_de_tarifa_sin_una_cifra(t, "TA2901")

    def test_dos_montos_distintos_ya_son_una_comparacion(self):
        t = "SE FACTURÓ CONFORME AL MANUAL TARIFARIO: $ 97.671 CONTRA $ 80.000."
        assert not _glosa_de_tarifa_sin_una_cifra(t, "TA2901")
