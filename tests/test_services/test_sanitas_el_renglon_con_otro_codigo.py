"""SANITAS: el renglón que en la Bandeja quedó con otro código (17-12-2026, HUS0000581265).

La toracostomía cerrada ($ 944.800) llegó en el Excel de SANITAS como SO2103 y en DGH, y
por eso en la Bandeja, como SO0801. El cruce del Excel busca cada renglón por su código:
ese no tenía ninguno, el Excel no se llenaba y el correo no salía.

Ahora, solo para SANITAS y solo cuando el libro no tiene NINGÚN renglón con ese código, el
renglón se busca por el mismo servicio y el mismo valor. Si hay uno solo, va con su
respuesta y la ventana lo avisa; si hay dos iguales, o el valor no es el mismo, no se
escoge. El archivo de Salud Total sigue como antes.

Todo es inventado.
"""

from __future__ import annotations

from app.services import salud_total_desde_la_bandeja as st
from app.services import sanitas_desde_la_bandeja as sn
from tests.test_services import test_sanitas_desde_la_bandeja as _sanitas

db = _sanitas.db

ESCRITO_SO = "ESE HUS NO ACEPTA LA GLOSA: SE ADJUNTA EL SOPORTE DE LA REALIZACIÓN."


def _renglon(codigo: str, servicio: str, valor: float, n: int = 1) -> st.Renglon:
    return st.Renglon(
        concepto_id=n,
        codigo=codigo,
        observacion="GLOSA CALCULADA AFILIADO",
        servicio=st._servicio(servicio),
        valor=valor,
        aceptado=0.0,
        codigo_respuesta="RE9901",
        corta=ESCRITO_SO,
        entero=ESCRITO_SO,
    )


def _registro(codigo: str, servicio: str, valor: float) -> st.Registro:
    return st.Registro(
        fila={
            "NumeroFac": "990301",
            "NUMREG": "686037791",
            "CodMotvGlosaGeneral": codigo[:2],
            "CodMotvGlosaEspc": codigo,
            "Observaciones": "GLOSA CALCULADA AFILIADO SIN VALIDACION",
            "DescripcionMotivo": "",
            "NombreServicio": servicio,
            "ValorGlosaTotalxServ": valor,
        }
    )


LIBRO = [
    _renglon("SO0801", "TORACOSTOMIA CERRADA PARA DRENAJE", 944800, 1),
    _renglon("SO0801", "RADIOGRAFIA DE HUMERO", 127700, 2),
    _renglon("CL0801", "TOMOGRAFIA COMPUTADA DE TORAX", 1016100, 3),
]


class TestElRenglonConOtroCodigo:
    def test_el_del_mismo_servicio_y_valor_contesta_y_avisa(self):
        r = st.responder(
            _registro("SO2103", "TORACOSTOMIA CERRADA PARA DRENAJE", 944800),
            LIBRO,
            texto="entero",
            plantilla=False,
            por_el_servicio=True,
        )
        assert r.origen == st.DE_LA_BANDEJA
        assert r.observacion == ESCRITO_SO and r.conceptos == [1]
        assert "SO2103" in r.nota and "SO0801" in r.nota and "$ 944.800" in r.nota

    def test_salud_total_sigue_como_antes(self):
        r = st.responder(_registro("SO2103", "TORACOSTOMIA CERRADA PARA DRENAJE", 944800), LIBRO)
        assert r.origen == st.SIN_RESPUESTA and not r.nota

    def test_con_dos_iguales_no_escoge(self):
        libro = LIBRO + [_renglon("AU0101", "TORACOSTOMIA CERRADA PARA DRENAJE", 944800, 4)]
        r = st.responder(
            _registro("SO2103", "TORACOSTOMIA CERRADA PARA DRENAJE", 944800),
            libro,
            texto="entero",
            plantilla=False,
            por_el_servicio=True,
        )
        assert r.origen == st.SIN_RESPUESTA

    def test_con_otro_valor_no_cruza(self):
        r = st.responder(
            _registro("SO2103", "TORACOSTOMIA CERRADA PARA DRENAJE", 900000),
            LIBRO,
            texto="entero",
            plantilla=False,
            por_el_servicio=True,
        )
        assert r.origen == st.SIN_RESPUESTA

    def test_si_el_codigo_esta_manda_el_codigo(self):
        r = st.responder(
            _registro("SO0801", "RADIOGRAFIA DE HUMERO", 127700),
            LIBRO,
            texto="entero",
            plantilla=False,
            por_el_servicio=True,
        )
        assert r.origen == st.DE_LA_BANDEJA and not r.nota


# El Excel entero: la GLUCOMETRIA del Excel llega como SO2103 y en la Bandeja es SO3601.
OTRO_CODIGO = {1: {"CODIGO CONCEPTO ESPECIFICO": "21", "CODIGO CONCEPTO APLICACION": "03"}}


def test_el_excel_se_llena_y_la_ventana_lo_avisa(db):
    _sanitas._libro(db)
    salida = sn.armar(db, _sanitas._excel(ya=OTRO_CODIGO))
    assert salida["excel"] is not None
    ws, col = _sanitas._hoja(salida["excel"])
    primera = next(ws.iter_rows(min_row=2, max_row=2))
    assert primera[col["OBSERVACIONES_RESPUESTA_GLOSA"]].value == _sanitas.ESCRITO
    assert primera[col["NO_ACEPTA"]].value == 4700
    (aviso,) = salida["avisos"]
    assert aviso.startswith("HUS990301: el renglón SO2103 de la entidad (GLUCOMETRIA, $ 4.700)")
    assert "SO3601" in aviso


def test_con_otro_valor_el_excel_no_sale_a_medias(db):
    _sanitas._libro(db)
    ya = {1: {**OTRO_CODIGO[1], "VALOR GLOSADO GLOSA": "4800"}}
    salida = sn.armar(db, _sanitas._excel(ya=ya))
    assert salida["excel"] is None
    (factura,) = salida["facturas"]
    assert factura["cuantos_problemas"] == 1
