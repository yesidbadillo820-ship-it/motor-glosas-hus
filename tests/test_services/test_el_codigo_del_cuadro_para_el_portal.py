"""El robot que escribe la respuesta en el portal lee el código del cuadro del escrito.

27-11-2026, el primer ensayo de verdad desde «Marcar radicada» (FOMAG HUS0000580849,
corrida #47 del PC, 12:28). El robot entró a Horus, filtró la factura y paró:

    ✋ El robot no la radicaría solo: El renglón TA0201 890282 $117.300: el motor no
    tiene su código de respuesta (RE9901, RE9502…).

El escrito que iba a escribir traía en su cuadro «CÓDIGO RESPUESTA: RE9901», la
Bandeja lo mostraba «leído del escrito» (30-10-2026) y el PDF que se sube también. La
copia que contesta el concepto no tenía el código guardado: las respuestas que no
decide una persona (la importación) no lo guardan a propósito
(`codigo_de_respuesta`, 12-11-2026). El robot solo leía los dos textos fijos.

Desde ahora el robot toma el guardado; si no hay, el del texto fijo; si tampoco, el del
cuadro del escrito, y solo si es un código del manual. Nunca de las frases del
argumento. El escrito de abajo es el que arma el motor para la HUS0000580849, con el
motor completo y la IA reemplazada.
"""

from __future__ import annotations

import pytest

from app.services import codigo_de_respuesta as cr
from app.services import respuesta_del_concepto as rdc
from tests.test_api import test_robot_de_fomag_en_el_motor as _fomag
from tests.test_api.test_robot_de_fomag_en_el_motor import _concepto, _libro
from tests.test_services.test_la_tarifa_de_fomag_la_escribe_el_motor import GLOSA_FOMAG, _analizar

# La misma base de las pruebas del robot de FOMAG.
db = _fomag.db

CUADRO = (
    "<table><tr><th>CÓDIGO GLOSA</th><th>VALOR OBJETADO</th><th>CÓDIGO RESPUESTA</th></tr>"
    "<tr><td>TA0201</td><td>$ 117.300</td><td>{codigo} GLOSA NO ACEPTADA</td></tr></table>"
)


def _escrito(codigo: str, argumento: str = "") -> str:
    return (
        CUADRO.format(codigo=codigo)
        + "<p>ESE HUS NO ACEPTA LA GLOSA TA0201 INTERPUESTA POR LA ENTIDAD. "
        + argumento
        + "SE SOLICITA EL LEVANTAMIENTO TOTAL Y, EN SU DEFECTO, LA MESA DE CONCILIACIÓN.</p>"
    )


class TestElCodigoDelCuadro:
    def test_lee_el_del_cuadro(self):
        assert cr.del_cuadro_del_escrito(_escrito("RE9901")) == "RE9901"

    def test_el_argumento_no_cuenta_aunque_nombre_otro_codigo(self):
        """El argumento puede nombrar otro código: vale el de la celda del cuadro."""
        html = "<p>LA ENTIDAD PRETENDE UNA RESPUESTA RE9702.</p>" + _escrito("RE9901")
        assert cr.del_cuadro_del_escrito(html) == "RE9901"
        assert cr.del_cuadro_del_escrito("<p>SE RESPONDE CON RE9901 SIN CUADRO.</p>") == ""

    def test_un_codigo_que_no_es_del_manual_no_vale(self):
        assert cr.del_cuadro_del_escrito(_escrito("RE1234")) == ""

    @pytest.mark.parametrize("vacio", [None, "", "<p></p>"])
    def test_sin_escrito_no_hay_codigo(self, vacio):
        assert cr.del_cuadro_del_escrito(vacio) == ""

    def test_el_guardado_manda_y_despues_el_texto_fijo(self):
        assert cr.para_el_portal("re9602", _escrito("RE9901")) == "RE9602"
        assert cr.para_el_portal(None, _escrito("RE9901")) == "RE9901"
        assert cr.para_el_portal("", "<p>SIN CUADRO NI TEXTO FIJO</p>") == ""


class TestElCasoDeVerdad:
    def test_la_hus0000580849_sale_con_el_re9901_del_escrito_del_motor(self, db, monkeypatch):
        """El escrito que arma el motor para la HUS0000580849, en un concepto cuya copia
        no tiene el código guardado, como en el PC el 27-11."""
        r, _ = _analizar(monkeypatch, GLOSA_FOMAG)
        assert cr.del_cuadro_del_escrito(r.dictamen) == "RE9901"
        libro = _libro(db)
        _concepto(
            db,
            libro,
            codigo="TA0201",
            cups="890282H",
            desc="CONSULTA DE PRIMERA VEZ POR ESPECIALISTA EN OTORRINOLARINGOLOGIA",
            valor=117300.0,
            escrito=r.dictamen,
            respuesta=None,
        )
        (renglon,) = rdc.renglones_para_el_portal(db, libro)
        assert renglon["codigo_respuesta"] == "RE9901"
        assert renglon["motivo"] == ""
        assert rdc.motivo_de_los_renglones([renglon]) is None

    def test_sin_codigo_en_ningun_lado_el_robot_sigue_sin_adivinar(self, db):
        libro = _libro(db)
        _concepto(
            db,
            libro,
            codigo="TA0201",
            cups="890282H",
            desc="CONSULTA",
            valor=117300.0,
            escrito=_fomag.ESCRITO_TA,
            respuesta=None,
        )
        (renglon,) = rdc.renglones_para_el_portal(db, libro)
        assert renglon["codigo_respuesta"] == ""
        assert "no tiene su código de respuesta" in renglon["motivo"]

    def test_la_glosa_sin_conceptos_tambien(self, db):
        libro = _libro(db, dictamen=_escrito("RE9901"), codigo_respuesta=None)
        (renglon,) = rdc.renglones_para_el_portal(db, libro)
        assert renglon["codigo_respuesta"] == "RE9901" and renglon["motivo"] == ""
