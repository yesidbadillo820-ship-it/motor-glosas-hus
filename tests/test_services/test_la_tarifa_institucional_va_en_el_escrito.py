"""Lo que la EPS pide 146 veces por escrito, y el motor nunca le dio.

16-09-2026. El auditor entregó el acta de conciliación del 2 y 3 de septiembre.
Es el único documento de todos los que ha pasado que trae el resultado REAL:

    146 renglones · $211.374.401 objetados · $0 levantados · 100 % ratificadas

Y trae algo que vale más que el resultado: la razón, escrita por el auditor de
la EPS, renglón por renglón. Las tres más repetidas:

    «SE MANTIENE GLOSA NO SE ANEXA TARIFA INSTITUCIONAL PARA MEDICAMENTO
     E INSUMOS»                                                   42 veces
    «SE RATITIFA GLOSA POR MAYOR VALOR FACTURADO PARA LA FECHA DE LA
     ATENCION»                                                    40 veces
    «SE RATIFICA GLOSA NO SE ANEXA SOPORTE DE PATOLOGIA PARA VERIFICAR Y
     SUBSANAR OBJECION — ANEXAN OTROS DOCUMENTOS QUE NO SE ESTAN
     SOLICITANDO EN LA GLOSA INICIAL»                             31 veces

Ninguna pide una norma. Piden el DOCUMENTO. Y la tercera dice, con las palabras
de ellos, el defecto de fondo que el auditor del HUS venía señalando: que el
hospital manda otra cosa en vez de lo que le piden.

El motor tiene 2.594 códigos tarifados del HUS con su resolución cargados desde
agosto, y no los nombraba en ningún escrito. De los 4.305 renglones de tarifa
del cargue del 16-09, 1.991 ($103.096.186) tienen su código en ese catálogo.

Una cosa más, y por eso el régimen no se mezcla: el mismo auditor ratificó nueve
renglones diciendo «LOS CODIGOS FACTURADOS POR LA IPS PERTENECEN A TARIFA PROPIA
POR LO CUAL NO SE PUEDEN RECONOCER YA QUE DICHOS SERVICIOS TIENE COD SOAT». Un
escrito que dice «facturé a SOAT pleno» y a la vez exhibe la tarifa propia del
HUS se está ratificando solo.
"""

from __future__ import annotations

from app.services.glosa_service import (
    _glosa_de_tarifa_sin_una_cifra,
    _quitar_causal_propia_del_cuerpo,
    generar_texto_injustificada,
)
from app.services.tarifas_oficiales import frase_de_la_tarifa_institucional

# 876802H — MAMOGRAFÍA BILATERAL, $119.500 en el manual propio del HUS.
CON_TARIFA = "TA2901 MAYOR VALOR COBRADO EN SERVICIO (876802H-MAMOGRAFIA BILATERAL)$20300"
# 890701 — CONSULTA DE URGENCIAS: no está en el catálogo del HUS.
SIN_TARIFA = "TA2901 MAYOR VALOR COBRADO EN SERVICIO (890701-CONSULTA DE URGENCIAS)$97671"


def _escrito(glosa):
    return _quitar_causal_propia_del_cuerpo(
        generar_texto_injustificada("COOSALUD", "TA2901", "$ 20.300", texto_contextual=glosa),
        "TA2901",
    )


class TestElEscritoAportaLaTarifaQueLePiden:
    def test_nombra_el_codigo_y_su_valor(self):
        t = _escrito(CON_TARIFA)
        assert "876802H" in t
        assert "$119.500" in t

    def test_nombra_la_resolucion_que_la_fija(self):
        """Sin la resolución es un número suelto; con ella es un soporte."""
        assert "RESOLUCIONES 054, 124 Y 283 DE 2026" in _escrito(CON_TARIFA)

    def test_usa_las_palabras_de_la_entidad(self):
        """La EPS escribe «no se anexa tarifa institucional»."""
        assert "TARIFA INSTITUCIONAL" in _escrito(CON_TARIFA)

    def test_la_tarifa_va_antes_que_las_normas(self):
        t = _escrito(CON_TARIFA)
        assert t.index("876802H") < t.index("CIRCULAR EXTERNA 047")


class TestNoSeMezclanLosDosRegimenes:
    def test_con_tarifa_propia_no_dice_soat_pleno(self):
        t = _escrito(CON_TARIFA)
        assert "TARIFA SOAT PLENA" not in t
        assert "MANUAL DE TARIFAS PROPIAS" in t

    def test_sin_tarifa_propia_mantiene_el_soat_supletorio(self):
        """Con un pagador SIN contrato, que es donde el SOAT supletorio aplica.

        16-09-2026: esta prueba usaba COOSALUD y por eso empezó a fallar. Bien
        que fallara: COOSALUD tiene contrato a SOAT −15 %, así que afirmarle
        «SOAT pleno» es confesarle el mayor valor que objetó.
        """
        t = _quitar_causal_propia_del_cuerpo(
            generar_texto_injustificada(
                "ASEGURADORA SIN CONTRATO", "TA2901", "$ 97.671", texto_contextual=SIN_TARIFA
            ),
            "TA2901",
        )
        assert "TARIFA SOAT PLENA" in t
        assert "TARIFAS PROPIAS" not in t

    def test_a_coosalud_no_se_le_afirma_soat_pleno(self):
        assert "TARIFA SOAT PLENA" not in _escrito(SIN_TARIFA)

    def test_la_norma_del_soat_se_cita_en_los_dos_casos(self):
        for g in (CON_TARIFA, SIN_TARIFA):
            assert "CIRCULAR EXTERNA 047 DE 2025" in _escrito(g)


class TestLoQueNoSePuedeProbarSigueBloqueado:
    def test_el_que_trae_la_tarifa_ya_no_se_bloquea(self):
        assert not _glosa_de_tarifa_sin_una_cifra(_escrito(CON_TARIFA), "TA2901")

    def test_el_que_no_la_tiene_sigue_sin_salir_a_radicar(self):
        """Mejor bloqueado que perdido: sin la tarifa la EPS ratifica."""
        assert _glosa_de_tarifa_sin_una_cifra(_escrito(SIN_TARIFA), "TA2901")


class TestNoSeInventaNada:
    def test_sin_codigo_reconocido_no_escribe_nada(self):
        assert frase_de_la_tarifa_institucional("GLOSA SIN NINGUN CODIGO") == ""

    def test_con_texto_vacio_no_revienta(self):
        assert frase_de_la_tarifa_institucional("") == ""
        assert frase_de_la_tarifa_institucional(None) == ""

    def test_no_afirma_que_ese_valor_sea_el_facturado(self):
        """El catálogo no sabe qué se facturó. Aporta la tarifa, no la cuenta."""
        t = frase_de_la_tarifa_institucional(CON_TARIFA)
        assert "VALOR FACTURADO" not in t
        assert "EXACTAMENTE" not in t
