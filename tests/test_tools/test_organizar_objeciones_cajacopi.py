"""Tests del bot de CAJACOPI (tools/organizar_objeciones_cajacopi.py).

CAJACOPI manda el CÓDIGO y el NOMBRE del servicio en columnas propias, que es
el mejor caso del cruce. Lo que hay que cuidar es el sufijo entre paréntesis
del código («441302 (I)») y las reglas fijas del archivo de OBJECIONES.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

_TOOLS = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS))

import organizar_objeciones_cajacopi as bot  # noqa: E402

openpyxl = pytest.importorskip("openpyxl")

_ENCABEZADOS = [
    "FACTURA",
    "CODIGO GLOSA",
    "CODIGO SERVICIO",
    "SERVICIO",
    "CANTIDAD DE SERVICIOS",
    "VALOR GLOSA",
]


def _crear(ruta: Path, filas: list[list], headers: list[str] | None = None) -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Servicios Glosados"
    ws.append(headers or _ENCABEZADOS)
    for f in filas:
        ws.append(f)
    wb.save(str(ruta))
    return ruta


class TestCodigoDeServicio:
    def test_quita_el_sufijo_entre_parentesis_para_buscar(self):
        crudo, buscar = bot.codigo_servicio("441302 (I)")
        assert crudo == "441302 (I)"
        assert buscar == "441302"

    def test_un_codigo_normal_queda_igual(self):
        assert bot.codigo_servicio("FMQ2304") == ("FMQ2304", "FMQ2304")

    def test_celda_vacia(self):
        assert bot.codigo_servicio(None) == ("", "")


class TestCodigoDeGlosa:
    def test_ya_viene_limpio(self):
        assert bot.codigo_glosa_limpio("AU5801") == "AU5801"

    def test_partido_y_con_texto_pegado(self):
        assert bot.codigo_glosa_limpio("TA08 01 TARIFAS-mayor valor cobrado") == "TA0801"

    def test_sin_codigo_reconocible_no_se_inventa(self):
        assert bot.codigo_glosa_limpio("NO AUTORIZADO") == ""
        assert bot.codigo_glosa_limpio(None) == ""


class TestCrotipobjPorFactura:
    def test_solo_administrativas_es_cero(self):
        assert bot.crotipobj_factura({"AU", "TA"}) == 0

    def test_solo_clinicas_es_uno(self):
        assert bot.crotipobj_factura({"CL"}) == 1

    def test_mezcladas_es_dos(self):
        assert bot.crotipobj_factura({"CL", "AU"}) == 2


class TestLectura:
    def test_lee_las_seis_columnas(self, tmp_path):
        ruta = _crear(
            tmp_path / "caja.xlsx",
            [["HUS0000548205", "AU5801", "441302", "Esofagogastroduodenoscopia", 6, 1246500]],
        )
        objeciones = bot.leer_cajacopi(ruta)
        assert len(objeciones) == 1
        o = objeciones[0]
        assert o["cxc"] == "HUS0000548205"
        assert o["codigo"] == "AU5801"
        assert o["cod_buscar"] == "441302"
        assert o["cantidad"] == 6
        assert o["valor"] == 1246500

    def test_si_falta_una_columna_obligatoria_se_para(self, tmp_path):
        ruta = _crear(
            tmp_path / "mala.xlsx",
            [["HUS0000548205", "441302", 6]],
            headers=["FACTURA", "CODIGO SERVICIO", "CANTIDAD DE SERVICIOS"],
        )
        with pytest.raises(ValueError, match="no trae las columnas"):
            bot.leer_cajacopi(ruta)


def _dgh(lineas):
    """{factura: [LineaDgh]} armado a mano, como lo devuelve el lector."""
    import _cruce_dgh as cd

    fuera: dict[str, list] = {}
    for factura, codigo, desc, cant, valor in lineas:
        fuera.setdefault(factura, []).append(
            cd.LineaDgh(
                codigo=codigo,
                descripcion=desc,
                desc_cups="",
                nombre_med="",
                cups="",
                cod_med="",
                centro="URGENCIAS",
                cant=cant,
                valor=valor,
            )
        )
    for ls in fuera.values():
        peso = cd.pesos_propios(ls)
        indice = cd.indice_palabras(ls)
        for linea in ls:
            linea.pesos, linea.indice = peso, indice
    return fuera


class TestArmadoDeRenglones:
    def _objeciones(self, tmp_path, filas):
        return bot.leer_cajacopi(_crear(tmp_path / "e.xlsx", filas))

    def test_las_reglas_fijas_se_cumplen(self, tmp_path):
        import datetime as dt

        objeciones = self._objeciones(
            tmp_path,
            [
                ["HUS0000548205", "AU5801", "441302", "Esofagogastroduodenoscopia", 1, 207750],
                ["HUS0000548205", "AU5801", "FMQ2304", "Catéter multipropósito 8FR", 1, 1387800],
            ],
        )
        dgh = _dgh(
            [
                ("HUS0000548205", "441302", "ESOFAGOGASTRODUODENOSCOPIA EGD", 1, 207750),
                ("HUS0000548205", "FMQ2304", "CATETER MULTIPROPOSITO 8FR X 25CM", 1, 1387800),
            ]
        )
        filas = bot.construir_filas(objeciones, dt.datetime(2026, 9, 10), dgh, [])
        assert len(filas) == 2
        assert all(f["CTNCENCOS"] is None for f in filas)  # regla 1
        assert {f["SLNSERPRO"] for f in filas} == {"441302", "FMQ2304"}  # regla 3
        assert all(f["CROTIPOBJ"] == 0 for f in filas)  # sólo AU → administrativa

    def test_el_parentesis_no_impide_encontrar_el_renglon_del_dgh(self, tmp_path):
        import datetime as dt

        objeciones = self._objeciones(
            tmp_path,
            [["HUS0000548205", "AU5801", "441302 (I)", "Esofagogastroduodenoscopia", 1, 1939900]],
        )
        dgh = _dgh(
            [
                ("HUS0000548205", "441302", "ESOFAGOGASTRODUODENOSCOPIA EGD", 1, 1246500),
                ("HUS0000548205", "441302H", "ESOFAGOGASTRODUODENOSCOPIA EGD", 1, 1939900),
            ]
        )
        filas = bot.construir_filas(objeciones, dt.datetime(2026, 9, 10), dgh, [])
        # El valor desempata cuál de los dos renglones es.
        assert filas[0]["SLNSERPRO"] == "441302H"

    def test_un_servicio_que_no_esta_en_la_factura_queda_vacio(self, tmp_path):
        import datetime as dt

        objeciones = self._objeciones(
            tmp_path, [["HUS0000548205", "AU5801", "999999", "Servicio inventado", 1, 50000]]
        )
        dgh = _dgh([("HUS0000548205", "441302", "ESOFAGOGASTRODUODENOSCOPIA EGD", 1, 207750)])
        filas = bot.construir_filas(objeciones, dt.datetime(2026, 9, 10), dgh, [])
        assert filas[0]["SLNSERPRO"] is None  # prohibido inventar
        assert filas[0]["CROVALOBJ"] == 50000  # pero el renglón NO se borra

    def test_todos_los_renglones_van_al_archivo(self, tmp_path):
        import datetime as dt

        # Dos renglones idénticos: CAJACOPI glosó dos veces el mismo servicio.
        objeciones = self._objeciones(
            tmp_path,
            [
                ["HUS0000548205", "AU5801", "389103", "Vía venosa central", 1, 1235900],
                ["HUS0000548205", "AU5801", "389103", "Vía venosa central", 1, 1235900],
            ],
        )
        dgh = _dgh([("HUS0000548205", "21604H", "VIA VENOSA CENTRAL BILUMEN", 1, 1235900)])
        filas = bot.construir_filas(objeciones, dt.datetime(2026, 9, 10), dgh, [])
        assert len(filas) == 2  # regla 5: no se borra ninguno
        assert sum(f["CROVALOBJ"] for f in filas) == 2471800


class TestAvisoDeGlosaDeMas:
    def test_avisa_cuando_objetan_mas_de_lo_facturado(self):
        import _cruce_dgh as cd

        dgh = _dgh([("HUS0000548205", "21604H", "VIA VENOSA CENTRAL BILUMEN", 1, 1235900)])
        renglones = [
            {"factura": "HUS0000548205", "slnserpro": "21604H", "valor": 1235900},
            {"factura": "HUS0000548205", "slnserpro": "21604H", "valor": 1235900},
        ]
        avisos = cd.avisos_de_valor(renglones, dgh)
        assert len(avisos) == 1
        assert "21604H" in avisos[0]
        assert "1,235,900 de más" in avisos[0]

    def test_no_avisa_cuando_cuadra(self):
        import _cruce_dgh as cd

        dgh = _dgh(
            [
                ("HUS0000548205", "912002", "TRANSFUSION GLOBULOS ROJOS", 1, 156300),
                ("HUS0000548205", "912002", "TRANSFUSION GLOBULOS ROJOS", 1, 156300),
            ]
        )
        renglones = [{"factura": "HUS0000548205", "slnserpro": "912002", "valor": 312600}]
        assert cd.avisos_de_valor(renglones, dgh) == []
