"""Tests del bot de FAMILIAR (tools/organizar_objeciones_familiar.py).

FAMILIAR no manda el código del servicio, sólo el nombre, y en los
medicamentos apenas el genérico («POS-TRAMADOL-COLFF004-0-176»). En el lote
real del 08-10-2026 repartió el saldo de cada factura al 38 % de cada
renglón, y ese porcentaje es lo que amarra cada glosa a su renglón del DGH.
Lo que hay que cuidar: que el nombre y la cantidad se lean bien, que el
porcentaje se detecte (y no se suponga), que cada glosa quede en un renglón
distinto, que ninguna celda de `SLNSERPRO` salga vacía y que los valores de
la entidad no se toquen.
"""

from __future__ import annotations

import datetime as dt
import sys
from collections import Counter
from pathlib import Path

import pytest

_TOOLS = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS))

import _cruce_dgh as cd  # noqa: E402
import organizar_objeciones_familiar as bot  # noqa: E402

openpyxl = pytest.importorskip("openpyxl")

_ENCABEZADOS = ["FACTURA", "NOMBRE", "CANT", "VALOR_GLOSA", "COD_GLOSA", "CONCEPTO"]
_CONCEPTO = "En la revisión preliminar de la factura y sus anexos se identificaron inconsistencias"
_FECHA = dt.datetime(2026, 10, 8)


def _crear(ruta: Path, filas: list[list], headers: list[str] | None = None) -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Hoja1"
    ws.append(headers or _ENCABEZADOS)
    for f in filas:
        ws.append(f)
    wb.save(str(ruta))
    return ruta


def _dgh(lineas):
    """{factura: [LineaDgh]} con los pesos y el índice ya calculados."""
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
                centro="",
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


def _leer(tmp_path: Path, filas: list[list]) -> list[dict]:
    return bot.leer_familiar(_crear(tmp_path / "CONSOLIDADO_FAMILIAR.xlsx", filas))


def _fila(factura, nombre, valor, cant=1, codigo="SO4701"):
    return [factura, nombre, cant, valor, codigo, _CONCEPTO]


F = "HUS0000464497"


class TestElNombreComoLoMandaFamiliar:
    @pytest.mark.parametrize(
        ("crudo", "esperado"),
        [
            ("POS-TRAMADOL-COLFF004-0-176", ("POS", "TRAMADOL")),
            ("POS-SODIO CLORURO-COLFF004-0-176", ("POS", "SODIO CLORURO")),
            ("POS-CEFAZOLINA-COLFF003-0-62", ("POS", "CEFAZOLINA")),
            (
                "Materiales e Insumos-CATETER INTRAVENOSO 22",
                ("Materiales e Insumos", "CATETER INTRAVENOSO 22"),
            ),
            (
                "POS-CONSULTA DE URGENCIAS POR MEDICINA GENERAL",
                ("POS", "CONSULTA DE URGENCIAS POR MEDICINA GENERAL"),
            ),
            (
                "Estancias-INTERNACION ADULTOS COMPLEJIDAD ALTA HABITACION MULTIPLE",
                ("Estancias", "INTERNACION ADULTOS COMPLEJIDAD ALTA HABITACION MULTIPLE"),
            ),
        ],
    )
    def test_separa_la_categoria_y_quita_el_codigo_del_medicamento(self, crudo, esperado):
        assert bot.partir_nombre(crudo) == esperado

    def test_un_guion_entre_cifras_no_es_categoria(self):
        """«PRO-BNP» o «20107672-7» no se cortan: la categoría no lleva dígitos."""
        assert bot.partir_nombre("POS-PRO PEPTIDO ATRIAL NATRIURETICO [PRO-BNP]") == (
            "POS",
            "PRO PEPTIDO ATRIAL NATRIURETICO [PRO-BNP]",
        )

    def test_sin_categoria_queda_el_nombre_entero(self):
        assert bot.partir_nombre("JERINGA DESECHABLE 10 ML") == ("", "JERINGA DESECHABLE 10 ML")

    @pytest.mark.parametrize(
        ("crudo", "esperado"),
        [(1, 1), ("2 (UN: 176)", 2), ("1 (UN: 168)", 1), (None, 0), ("", 0), ("x", 0)],
    )
    def test_la_cantidad_es_el_numero_de_adelante(self, crudo, esperado):
        assert bot.cantidad(crudo) == esperado

    @pytest.mark.parametrize(
        ("crudo", "esperado"),
        [("SO4701", "SO4701"), ("SO47 01 SOPORTES", "SO4701"), ("so4701", "SO4701")],
    )
    def test_el_codigo_de_glosa_va_limpio(self, crudo, esperado):
        assert bot.codigo_glosa(crudo) == esperado


class TestElPorcentaje:
    def test_se_detecta_el_reparto_parejo(self, tmp_path):
        objeciones = _leer(tmp_path, [_fila(F, "POS-A", 1520), _fila(F, "POS-B", 3800)])
        dgh = _dgh([(F, "A1", "AAA", 1, 4000), (F, "B1", "BBB", 1, 10000)])
        assert bot.porcentaje_de_la_factura(objeciones, dgh[F]) == pytest.approx(0.38)

    def test_el_porcentaje_limpio_cuadra_la_estancia_grande(self, tmp_path):
        """El cociente crudo (0,3800002…) descuadraba la estancia de
        $12.356.600 en $3; con el 38 % limpio cuadra al peso."""
        objeciones = _leer(
            tmp_path,
            [
                _fila(F, "Estancias-INTERNACION ADULTOS", 4695508, cant=31),
                _fila(F, "POS-GLUCOMETRIA", 1786),
                _fila(F, "POS-CONSULTA", 35492),
            ],
        )
        dgh = _dgh(
            [
                (F, "129A02", "INTERNACION ADULTOS", 31, 12356600),
                (F, "903883H", "GLUCOMETRIA", 1, 4700),
                (F, "890701", "CONSULTA", 1, 93400),
            ]
        )
        porcentaje = bot.porcentaje_de_la_factura(objeciones, dgh[F])
        assert porcentaje == 0.38
        assert bot._con_ese_porcentaje(dgh[F], porcentaje, 4695508)

    def test_glosa_en_parte_de_la_factura_tambien_se_detecta(self, tmp_path):
        """Si FAMILIAR glosa sólo algunos renglones al 38 %, el cociente total
        no sirve; el porcentaje que más se repite sí."""
        objeciones = _leer(
            tmp_path,
            [_fila(F, "POS-A", 1520), _fila(F, "POS-B", 3800), _fila(F, "POS-C", 760)],
        )
        dgh = _dgh(
            [
                (F, "A1", "AAA", 1, 4000),
                (F, "B1", "BBB", 1, 10000),
                (F, "C1", "CCC", 1, 2000),
                (F, "D1", "SIN GLOSA", 1, 90000),
            ]
        )
        assert bot.porcentaje_de_la_factura(objeciones, dgh[F]) == 0.38
        aviso = bot.avisos_del_lote(objeciones, dgh)[0]
        assert "3 de los 4 renglones" in aviso

    def test_con_una_sola_glosa_no_se_escoge_porcentaje_a_ciegas(self, tmp_path):
        """Una glosa contra dos renglones: cualquier cociente «explica» todo."""
        objeciones = _leer(tmp_path, [_fila(F, "POS-A", 1520)])
        dgh = _dgh([(F, "A1", "AAA", 1, 4000), (F, "B1", "BBB", 1, 3040)])
        assert bot.porcentaje_de_la_factura(objeciones, dgh[F]) is None

    def test_si_no_explica_la_factura_no_se_usa(self, tmp_path):
        """Glosas puntuales, sin reparto: no se inventa un porcentaje."""
        objeciones = _leer(tmp_path, [_fila(F, "POS-A", 4000), _fila(F, "POS-B", 777)])
        dgh = _dgh([(F, "A1", "AAA", 1, 4000), (F, "B1", "BBB", 1, 10000)])
        assert bot.porcentaje_de_la_factura(objeciones, dgh[F]) is None


class TestCadaGlosaASuRenglon:
    def test_el_porcentaje_senala_un_solo_servicio(self, tmp_path):
        objeciones = _leer(
            tmp_path,
            [
                _fila(F, "POS-TRAMADOL-COLFF004-0-176", 4256),
                _fila(F, "Materiales e Insumos-JERINGA DESECHABLE 10 ML", 1900, cant=5),
            ],
        )
        dgh = _dgh(
            [
                (F, "TRAM1", "TRAMADOL AMP X 50MG/ML", 1, 11200),
                (F, "JER1", "JERINGA DESECHABLE 10 ML", 5, 5000),
            ]
        )
        trazas: list[dict] = []
        filas = bot.construir_filas(objeciones, _FECHA, dgh, trazas)
        assert filas[0]["SLNSERPRO"] == "TRAM1"
        assert trazas[0]["confianza"] == "ALTA"
        assert "38 %" in trazas[0]["motivos"]

    def test_varios_dan_el_valor_y_el_nombre_desempata(self, tmp_path):
        objeciones = _leer(
            tmp_path,
            [
                _fila(F, "Materiales e Insumos-JERINGA DESECHABLE 10 ML", 1520),
                _fila(F, "POS-CEFAZOLINA-COLFF003-0-62", 1520),
            ],
        )
        dgh = _dgh(
            [
                (F, "CEF1", "CEFAZOLINA AMP X 1 G", 1, 4000),
                (F, "JER1", "JERINGA DESECHABLE 10 ML", 1, 4000),
            ]
        )
        filas = bot.construir_filas(objeciones, _FECHA, dgh, [])
        assert [f["SLNSERPRO"] for f in filas] == ["JER1", "CEF1"]

    def test_el_mismo_servicio_en_dos_codigos_se_reparte(self, tmp_path):
        """POTASIO CLORURO del 08-10: una vez como 211363-3 y dos como
        19939225-1. Las tres glosas iban al primero; cada una es un renglón."""
        objeciones = _leer(
            tmp_path,
            [_fila(F, "POS-POTASIO CLORURO-COLFF004-0-176", 4332) for _ in range(3)]
            + [_fila(F, "Materiales e Insumos-EXTENSION MICRO", 4332)],
        )
        dgh = _dgh(
            [
                (F, "211363-3", "POTASIO CLORURO AMP X 2 MEQ/ML X 10 ML", 3, 11400),
                (F, "19939225-1", "POTASIO CLORURO AMP X 2 MEQ/ML X 10 ML", 3, 11400),
                (F, "19939225-1", "POTASIO CLORURO AMP X 2 MEQ/ML X 10 ML", 3, 11400),
                (F, "FMQ3605", "EXTENSION MICRO MONOLUMEN", 1, 11400),
            ]
        )
        filas = bot.construir_filas(objeciones, _FECHA, dgh, [])
        assert Counter(f["SLNSERPRO"] for f in filas) == {
            "211363-3": 1,
            "19939225-1": 2,
            "FMQ3605": 1,
        }

    def test_el_que_gano_por_valor_no_le_quita_el_renglon_a_uno_firme(self, tmp_path):
        """METAMIZOL del 08-10: el motor lo ponía en la CEFAZOLINA, que ya
        tenía su glosa; el libre era la DIPIRONA (el mismo medicamento)."""
        objeciones = _leer(
            tmp_path,
            [
                _fila(F, "POS-CEFAZOLINA-COLFF003-0-62", 1292),
                _fila(F, "POS-METAMIZOL-COLFF004-0-176", 1292, cant="2 (UN: 176)"),
            ],
        )
        dgh = _dgh(
            [
                (F, "20197845-3", "CEFAZOLINA AMP X 1 G", 1, 3400),
                (F, "20007276-2", "DIPIRONA SODICA AMP X 2.5 G/5 ML", 2, 3400),
            ]
        )
        trazas: list[dict] = []
        filas = bot.construir_filas(objeciones, _FECHA, dgh, trazas)
        assert [f["SLNSERPRO"] for f in filas] == ["20197845-3", "20007276-2"]
        assert trazas[1]["confianza"] == "BAJA"
        assert "estaba libre" in trazas[1]["aviso"]

    def test_un_empate_se_completa_entre_los_que_dan_el_valor(self, tmp_path):
        """SODIO CLORURO = SOLUCIÓN SALINA: el nombre no lo resuelve, y entre
        los que valen lo mismo se completa con un renglón libre, en REVISAR."""
        objeciones = _leer(
            tmp_path,
            [
                _fila(F, "Materiales e Insumos-JERINGA DESECHABLE 10 ML", 1520),
                _fila(F, "POS-SODIO CLORURO-COLFF004-0-176", 1520),
            ],
        )
        dgh = _dgh(
            [
                (F, "FMQ0178-2", "JERINGA DESECHABLE 10 ML", 1, 4000),
                (F, "29523-4", "SOLUCION SALINA NORMAL BOLSA X 250 ML", 1, 4000),
            ]
        )
        trazas: list[dict] = []
        filas = bot.construir_filas(objeciones, _FECHA, dgh, trazas)
        assert [f["SLNSERPRO"] for f in filas] == ["FMQ0178-2", "29523-4"]
        assert bot.AVISO_COMPLETADO in trazas[1]["aviso"]
        assert "empatan" not in trazas[1]["aviso"], "la pista del motor ya no aplica"

    def test_avisa_si_un_servicio_queda_con_mas_glosas_que_renglones(self, tmp_path):
        objeciones = _leer(tmp_path, [_fila(F, "POS-GLUCOMETRIA", 1786) for _ in range(2)])
        dgh = _dgh([(F, "903883H", "GLUCOMETRIA", 1, 4700)])
        trazas: list[dict] = []
        bot.construir_filas(objeciones, _FECHA, dgh, trazas)
        assert all("2 glosas" in t["aviso"] for t in trazas)


class TestReglasFijas:
    def _lote(self, tmp_path):
        objeciones = _leer(
            tmp_path,
            [
                _fila(F, "POS-TRAMADOL-COLFF004-0-176", 4256),
                _fila(F, "POS-NO EXISTE EN EL DGH", 999),
                _fila("HUS0000445807", "POS-CONSULTA", 35492, codigo="CL0101"),
                _fila("HUS0000445807", "POS-OTRA", 1000),
            ],
        )
        dgh = _dgh(
            [
                (F, "TRAM1", "TRAMADOL AMP X 50MG/ML", 1, 11200),
                (F, "JER1", "JERINGA DESECHABLE 10 ML", 5, 5000),
                ("HUS0000445807", "890701", "CONSULTA DE URGENCIAS", 1, 93400),
            ]
        )
        return objeciones, dgh

    def test_ctncencos_vacia_y_valores_sin_tocar(self, tmp_path):
        objeciones, dgh = self._lote(tmp_path)
        filas = bot.construir_filas(objeciones, _FECHA, dgh, [])
        assert all(f["CTNCENCOS"] is None for f in filas)
        assert [f["CROVALOBJ"] for f in filas] == [4256, 999, 35492, 1000]

    def test_ninguna_celda_vacia_y_ningun_codigo_inventado(self, tmp_path):
        objeciones, dgh = self._lote(tmp_path)
        filas = bot.construir_filas(objeciones, _FECHA, dgh, [])
        for f in filas:
            assert f["SLNSERPRO"] in {x.codigo for x in dgh[f["CRNCXC"]]}

    def test_con_dejar_vacias_no_completa(self, tmp_path):
        objeciones, dgh = self._lote(tmp_path)
        filas = bot.construir_filas(objeciones, _FECHA, dgh, [], completar=False)
        assert filas[1]["SLNSERPRO"] is None

    def test_crotipobj_por_factura(self, tmp_path):
        objeciones, dgh = self._lote(tmp_path)
        filas = bot.construir_filas(objeciones, _FECHA, dgh, [])
        assert [f["CROTIPOBJ"] for f in filas] == [0, 0, 2, 2]

    def test_todos_los_renglones_en_su_orden(self, tmp_path):
        objeciones, dgh = self._lote(tmp_path)
        filas = bot.construir_filas(objeciones, _FECHA, dgh, [])
        assert [(f["CRNCXC"], f["CROVALOBJ"]) for f in filas] == [
            (o["cxc"], o["valor"]) for o in objeciones
        ]
        assert [f["CDCONSEC"] for f in filas] == ["1", "1", "2", "2"]

    def test_verificar_reglas_no_encuentra_fallas(self, tmp_path):
        objeciones, dgh = self._lote(tmp_path)
        filas = bot.construir_filas(objeciones, _FECHA, dgh, [])
        revision = [
            {
                "factura": f["CRNCXC"],
                "slnserpro": f["SLNSERPRO"],
                "ctncencos": f["CTNCENCOS"],
                "crotipobj": f["CROTIPOBJ"],
                "codigo_glosa": f["CRNCONOBJ"],
                "valor": f["CROVALOBJ"],
            }
            for f in filas
        ]
        assert cd.verificar_reglas(revision, dgh) == []

    def test_crdobserv_lleva_el_nombre_y_el_concepto(self, tmp_path):
        objeciones, dgh = self._lote(tmp_path)
        filas = bot.construir_filas(objeciones, _FECHA, dgh, [])
        assert filas[0]["CRDOBSERV"] == (f"SO4701 POS-TRAMADOL-COLFF004-0-176: {_CONCEPTO}$4256")


class TestAvisosDelLote:
    def test_dice_que_fue_un_reparto_parejo(self, tmp_path):
        objeciones = _leer(tmp_path, [_fila(F, "POS-A", 1520), _fila(F, "POS-B", 3800)])
        dgh = _dgh([(F, "A1", "AAA", 1, 4000), (F, "B1", "BBB", 1, 10000)])
        avisos = bot.avisos_del_lote(objeciones, dgh)
        assert len(avisos) == 1
        assert "38 %" in avisos[0] and "cada uno de los 2 renglones" in avisos[0]
        assert "($5.320; la factura suma $14.000)" in avisos[0]

    def test_codigo_de_glosa_invalido(self, tmp_path):
        objeciones = _leer(tmp_path, [_fila(F, "POS-A", 1520, codigo="S04701")])
        assert any("no tiene forma válida" in a for a in bot.avisos_del_lote(objeciones))


class TestLectura:
    def test_lee_los_renglones(self, tmp_path):
        objeciones = _leer(tmp_path, [_fila(F, "POS-TRAMADOL-COLFF004-0-176", 4256, "3 (UN: 176)")])
        o = objeciones[0]
        assert (o["cxc"], o["servicio"], o["cantidad"], o["valor"], o["codigo"]) == (
            F,
            "TRAMADOL",
            3,
            4256,
            "SO4701",
        )

    def test_si_falta_una_columna_obligatoria_se_para(self, tmp_path):
        ruta = _crear(tmp_path / "mala.xlsx", [[F, 1520]], headers=["FACTURA", "VALOR_GLOSA"])
        with pytest.raises(ValueError, match="no trae las columnas"):
            bot.leer_familiar(ruta)

    def test_renglon_sin_factura_se_omite(self, tmp_path):
        objeciones = _leer(
            tmp_path, [_fila(F, "POS-A", 1520), [None, None, None, None, None, None]]
        )
        assert len(objeciones) == 1
