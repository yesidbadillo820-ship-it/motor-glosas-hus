"""Lo que la entidad levanta de verdad — 131 actas, 9.748 renglones.

16-09-2026. El auditor entregó dos paquetes de actas de conciliación diciendo:
«MIRA ESTAS ACTAS QUE SON NÚMEROS Y DATOS REALES DE COSAS QUE HAN GLOSADO Y
COSAS QUE HAN LEVANTADO Y NOSOTROS HEMOS ACEPTADO».

Es el mejor documento que existe en todo el proyecto, porque no es opinión de
nadie: es el resultado. $25.763.120.808 glosados, $8.426.048.201 levantados.

LO QUE ENSEÑA, Y CAMBIA CÓMO SE ESCRIBE UN DICTAMEN:

  1. Las glosas SÍ se ganan. Tarifas 51,1 %, soportes 69,4 %, autorizaciones
     73,2 %, cobertura 75,9 %. Un dictamen de tarifa no está perdido de entrada
     — está perdido si no trae la tarifa.

  2. La frase que la entidad escribe cuando LEVANTA aparece 459 veces y no cita
     siete normas. Cita dos cosas concretas:

        «EPS LEVANTA GLOSA SEGUN TARIFAS PRESENTADAS Y AJUSTADAS SEGUN
         DEC 2423/96 VIGENTE PARA LA PRESTACION DEL SERVICIO.
         SOPORTES PRESENTADOS Y JUSTIFICADOS»

     La tarifa, fechada a la prestación. Y los soportes. Nada más.

  3. Y cuando RATIFICA, del acta del 2 y 3 de septiembre: «NO SE ANEXA TARIFA
     INSTITUCIONAL». Pide el documento, no el fundamento.

Estas pruebas amarran el escrito del motor a esa fórmula, para que la lección no
se pierda en un chat como se perdió las veces anteriores. La evidencia vive en
`data/lo_que_levanta_la_entidad.json`.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.services.tarifas_oficiales import frase_de_la_tarifa_institucional

# ── LA EVIDENCIA NO VIAJÓ CON EL CÓDIGO (21-09-2026) ────────────────────────
#
# Este archivo decía, arriba, que guardaba la lección de las 131 actas «para
# que no se pierda en un chat como se perdió las veces anteriores». Se perdió
# igual, y por un renglon del .gitignore: `data/*` está ignorado, y a este
# archivo nunca se le puso la excepción `!data/...` que sí tienen los otros
# cuatro catálogos. O sea que nunca entró al repositorio: vivió sólo en la
# máquina donde se generó el 16-09, y cuando esa máquina se rehizo, se fue.
#
# Y de paso tumbaba TODO. La lectura estaba al importar el módulo, así que en
# un clon limpio pytest ni siquiera terminaba de recoger: «Interrupted: 1 error
# during collection», y las otras 13.729 pruebas no corrían. Un proyecto donde
# nadie puede correr una prueba en un equipo nuevo no tiene pruebas.
#
# Acá sólo se arregla lo segundo: si el archivo no está, estas ocho se saltan
# con el motivo escrito y el resto de la batería corre. Lo primero —recuperar
# el dato— necesita las actas del auditor: reconstruirlo desde lo que afirman
# estas mismas pruebas sería inventarlo, y además dejaría unas pruebas que se
# comprueban contra sí mismas. La excepción del .gitignore ya quedó puesta,
# para que el día que vuelva el archivo viaje con el código.
_RUTA_EVIDENCIA = Path(__file__).resolve().parents[2] / "data" / "lo_que_levanta_la_entidad.json"

# 21-09-2026, segunda vuelta. El salto era de TODO el archivo, y se llevaba
# por delante cuatro pruebas que no leen el JSON para nada: las que comprueban
# que el ESCRITO del motor use la fórmula con la que la entidad levanta. Esas
# valen igual sin la evidencia y ahora corren siempre. Sólo esperan el archivo
# las cuatro que lo custodian.
_HAY_EVIDENCIA = _RUTA_EVIDENCIA.exists()
_FALTA_LA_EVIDENCIA = (
    f"Falta {_RUTA_EVIDENCIA.name}: la evidencia de las 131 actas de conciliación no "
    "está en el repositorio. Hay que volver a generarla desde las actas del auditor "
    "y versionarla —la excepción del .gitignore ya está puesta—."
)
DATOS = json.loads(_RUTA_EVIDENCIA.read_text(encoding="utf-8")) if _HAY_EVIDENCIA else {}
# 876802H — MAMOGRAFÍA BILATERAL, $119.500 en el manual propio del HUS.
CON_TARIFA = "TA2901 MAYOR VALOR COBRADO (876802H-MAMOGRAFIA BILATERAL)$20300"


@pytest.mark.skipif(not _HAY_EVIDENCIA, reason=_FALTA_LA_EVIDENCIA)
class TestLaEvidenciaEstaGuardada:
    """Se perdió dos veces por vivir sólo en un chat. Y una tercera por un
    renglón del .gitignore: `data/*` está ignorado y a este archivo nunca se le
    puso la excepción, así que nunca viajó con el código."""

    def test_trae_las_familias_con_su_porcentaje_real(self):
        fam = DATOS["por_familia"]
        assert fam["TA"]["porcentaje_levantado"] == 51.1
        assert fam["AU"]["porcentaje_levantado"] == 73.2
        assert fam["SO"]["porcentaje_levantado"] == 69.4

    def test_trae_la_formula_con_la_que_la_entidad_levanta(self):
        f = DATOS["_la_formula_ganadora"].upper()
        assert "TARIFAS PRESENTADAS" in f
        assert "DEC 2423/96" in f
        assert "SOPORTES PRESENTADOS" in f

    def test_trae_lo_que_dice_al_ratificar(self):
        todo = " ".join(DATOS["_lo_que_dice_al_ratificar"]).upper()
        assert "NO SE ANEXA TARIFA INSTITUCIONAL" in todo
        assert "PARA LA FECHA DE LA ATENCION" in todo

    def test_dice_de_donde_salio(self):
        assert "actas" in DATOS["_fuente"].lower()
        assert DATOS["totales"]["renglones"] > 9000


class TestElEscritoUsaLaFormulaQueGana:
    """Las tres piezas que la entidad nombra cuando levanta."""

    def test_presenta_la_tarifa_con_su_valor(self):
        t = frase_de_la_tarifa_institucional(CON_TARIFA)
        assert "$119.500" in t

    def test_la_fecha_a_la_que_la_tarifa_estaba_vigente(self):
        """«VIGENTE PARA LA PRESTACION DEL SERVICIO» — y es lo que la EPS
        reclama al ratificar: «MAYOR VALOR FACTURADO PARA LA FECHA DE LA
        ATENCION»."""
        assert (
            "VIGENTES PARA LA FECHA DE PRESTACIÓN DEL SERVICIO"
            in frase_de_la_tarifa_institucional(CON_TARIFA)
        )

    def test_el_decreto_que_la_propia_entidad_cita_al_levantar(self):
        assert "DECRETO 2423 DE 1996" in frase_de_la_tarifa_institucional(CON_TARIFA)

    def test_y_la_resolucion_que_fija_la_tarifa(self):
        """Sin la resolución es un número suelto; con ella es un soporte."""
        assert "RESOLUCIONES 054, 124 Y 283 DE 2026" in frase_de_la_tarifa_institucional(CON_TARIFA)
