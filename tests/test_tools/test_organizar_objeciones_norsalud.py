"""Tests del bot de UT NORSALUD (tools/organizar_objeciones_norsalud.py).

UT NORSALUD no manda el servicio en ninguna columna: va dentro del texto del
motivo, junto con la tarifa SOAT que reconoce. Lo que hay que cuidar es que el
nombre se lea bien, que la resta de la UT identifique el renglón, que ninguna
celda de `SLNSERPRO` salga vacía y que los valores de la entidad no se toquen.
"""

from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import pytest

_TOOLS = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS))

import _cruce_dgh as cd  # noqa: E402
import organizar_objeciones_norsalud as bot  # noqa: E402

openpyxl = pytest.importorskip("openpyxl")

_ENCABEZADOS = ["Factura", "Cód. glosa", "Valor glosa", "Motivo de la glosa (texto UT NORSALUD)"]


def _crear(ruta: Path, filas: list[list], headers: list[str] | None = None) -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "DETALLE_GLOSA"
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


class TestLeerElServicioDentroDelTexto:
    def test_la_forma_normal(self):
        txt = (
            "SE GLOSA MAYOR VALOR COBRADO EN CONSULTA DE PRIMERA VEZ POR ESPECIALISTA "
            "EN UROLOGÍA. SE RECONOCE A TARIFA SOAT UVB 2026 $79.100 VALOR GLOSA $52.100"
        )
        servicio, varios = bot.servicio_del_motivo(txt)
        assert servicio == "CONSULTA DE PRIMERA VEZ POR ESPECIALISTA EN UROLOGÍA"
        assert varios is False

    def test_cuando_la_glosa_es_por_falta_de_autorizacion(self):
        txt = "SE GLOSA LOGOAUDIOMETRÍA, NO SE EVIDENCIA SU AUTORIZACIÓN. VALOR GLOSA $70.600"
        assert bot.servicio_del_motivo(txt)[0] == "LOGOAUDIOMETRÍA"

    def test_con_cantidad_adelante(self):
        txt = (
            "SE GLOSA MAYOR VALOR COBRADO EN 4 CONSULTAS DE PARTICIPACIÓN EN JUNTA "
            "MÉDICA O EQUIPO INTERDISCIPLINARIO, SE RECONOCE A TARIFA SOAT UVB 2025 "
            "$607.600 VALOR GLOSA $54.400"
        )
        servicio, _ = bot.servicio_del_motivo(txt)
        assert servicio == "PARTICIPACIÓN EN JUNTA MÉDICA O EQUIPO INTERDISCIPLINARIO"

    def test_cuando_el_motivo_nombra_varios_lo_avisa(self):
        txt = (
            "SE GLOSA MAYOR VALOR COBRADO EN: AUDIOMETRÍA TONAL $55.200, "
            "LOGOAUDIOMETRÍA $55.200, INMITANCIA ACÚSTICA $57.800; SE RECONOCE A "
            "TARIFA SOAT UVB 2026. VALOR GLOSA $55.200"
        )
        servicio, varios = bot.servicio_del_motivo(txt)
        assert servicio == "AUDIOMETRÍA TONAL"
        assert varios is True

    def test_un_texto_sin_la_forma_esperada_no_inventa_nombre(self):
        assert bot.servicio_del_motivo("PENDIENTE DE REVISIÓN")[0] != ""  # queda el texto
        assert bot.servicio_del_motivo(None) == ("", False)
        assert bot.servicio_del_motivo("") == ("", False)


class TestLaTarifaYElValorQueDeclaraElTexto:
    def test_saca_la_tarifa_reconocida(self):
        txt = "… SE RECONOCE A TARIFA SOAT UVB 2026 $79.100 VALOR GLOSA $52.100"
        assert bot.tarifa_reconocida(txt) == 79100

    def test_saca_el_valor_glosa_del_texto(self):
        txt = "… SE RECONOCE A TARIFA SOAT UVB 2026 $79.100 VALOR GLOSA $52.100"
        assert bot.valor_del_texto(txt) == 52100

    def test_sin_esas_frases_devuelve_cero(self):
        assert bot.tarifa_reconocida("SE GLOSA ALGO") == 0
        assert bot.valor_del_texto("SE GLOSA ALGO") == 0


class TestLaRestaDeLaUtIdentificaElRenglon:
    def test_el_renglon_donde_la_resta_cuadra(self):
        lineas = _dgh(
            [
                ("HUS0000497402", "39147A-15", "CONSULTA DE CONTROL", 1, 131400),
                ("HUS0000497402", "OTRO", "OTRA COSA", 1, 500000),
            ]
        )["HUS0000497402"]
        # 131.400 − 79.100 = 52.300
        elegido = bot.renglon_por_la_resta(lineas, 79100, 52300)
        assert elegido is not None and elegido.codigo == "39147A-15"

    def test_si_dos_renglones_cumplen_la_resta_no_adivina(self):
        lineas = _dgh(
            [
                ("HUS1111111111", "A", "UNO", 1, 131400),
                ("HUS1111111111", "B", "DOS", 1, 131400),
            ]
        )["HUS1111111111"]
        assert bot.renglon_por_la_resta(lineas, 79100, 52300) is None

    def test_sin_tarifa_en_el_texto_no_aplica(self):
        lineas = _dgh([("HUS1111111111", "A", "UNO", 1, 131400)])["HUS1111111111"]
        assert bot.renglon_por_la_resta(lineas, 0, 52300) is None


class TestCrotipobjPorFactura:
    def test_solo_administrativas_es_cero(self):
        assert bot.crotipobj_factura({"TA0201", "FA0602"}) == 0

    def test_solo_clinicas_es_uno(self):
        assert bot.crotipobj_factura({"CL0601"}) == 1

    def test_mezcladas_es_dos(self):
        assert bot.crotipobj_factura({"CL0601", "TA0801"}) == 2

    def test_un_codigo_con_cero_en_vez_de_la_O_no_es_grupo(self):
        # La UT escribió «S05801» (cero) donde va «SO5801» (la O de SOPORTES).
        assert bot.grupo_de_codigo("S05801") == ""
        assert bot.grupo_de_codigo("SO5801") == "SO"


class TestArmadoDeRenglones:
    def _leer(self, tmp_path, filas):
        return bot.leer_norsalud(_crear(tmp_path / "e.xlsx", filas))

    def test_las_reglas_fijas_se_cumplen(self, tmp_path):
        objeciones = self._leer(
            tmp_path,
            [
                [
                    "HUS0000497402",
                    "TA0201",
                    52300,
                    "SE GLOSA MAYOR VALOR COBRADO EN CONSULTA DE CONTROL O DE SEGUIMIENTO "
                    "POR ESPECIALISTA EN UROLOGÍA. SE RECONOCE A TARIFA SOAT UVB 2026 "
                    "$79.100 VALOR GLOSA $52.300",
                ]
            ],
        )
        dgh = _dgh(
            [("HUS0000497402", "39147A-15", "CONSULTA DE CONTROL O DE SEGUIMIENTO", 1, 131400)]
        )
        filas = bot.construir_filas(objeciones, dt.datetime(2026, 10, 1), dgh, [])
        assert len(filas) == 1
        assert filas[0]["CTNCENCOS"] is None  # regla 1
        assert filas[0]["SLNSERPRO"] == "39147A-15"  # regla 3: sale del DGH
        assert filas[0]["CROTIPOBJ"] == 0  # sólo TA → administrativa
        assert filas[0]["CROVALOBJ"] == 52300  # regla 5: el valor no se cambia

    def test_ninguna_celda_de_slnserpro_sale_vacia(self, tmp_path):
        # El motivo nombra algo que la factura no tiene con ese nombre: la celda
        # se completa con un servicio DE ESA MISMA FACTURA (regla 3).
        objeciones = self._leer(
            tmp_path,
            [["HUS0000505135", "FA0602", 3200, "SE GLOSAN 4 COSAS RARAS. VALOR GLOSA $3.200"]],
        )
        dgh = _dgh([("HUS0000505135", "FMQ0952", "ELECTRODO ECG ADULTO REF 302A", 1, 2400)])
        filas = bot.construir_filas(objeciones, dt.datetime(2026, 10, 1), dgh, [])
        assert filas[0]["SLNSERPRO"] == "FMQ0952"

    def test_con_dejar_vacias_no_completa(self, tmp_path):
        objeciones = self._leer(
            tmp_path,
            [["HUS0000505135", "FA0602", 3200, "SE GLOSAN 4 COSAS RARAS. VALOR GLOSA $3.200"]],
        )
        # La factura tiene DOS servicios y el motivo no nombra ninguno: sin el
        # escalón de completar, la celda queda en blanco (así DGH la rechaza,
        # pero sirve para revisar qué resolvió el cruce y qué no).
        dgh = _dgh(
            [
                ("HUS0000505135", "FMQ0952", "ELECTRODO ECG ADULTO REF 302A", 1, 2400),
                ("HUS0000505135", "FMQ0158", "EQUIPO DE BOMBA DE INFUSION", 1, 85600),
            ]
        )
        filas = bot.construir_filas(objeciones, dt.datetime(2026, 10, 1), dgh, [], completar=False)
        assert filas[0]["SLNSERPRO"] is None
        # Y con el escalón puesto (lo normal), sale con código de esa factura.
        completadas = bot.construir_filas(objeciones, dt.datetime(2026, 10, 1), dgh, [])
        assert completadas[0]["SLNSERPRO"] in {"FMQ0952", "FMQ0158"}

    def test_la_factura_de_un_solo_servicio_no_necesita_adivinar(self, tmp_path):
        objeciones = self._leer(
            tmp_path,
            [["HUS0000499008", "AU0801", 70600, "SE GLOSA ALGO SIN NOMBRE RECONOCIBLE"]],
        )
        dgh = _dgh([("HUS0000499008", "954301", "LOGOAUDIOMETRIA", 1, 70600)])
        filas = bot.construir_filas(objeciones, dt.datetime(2026, 10, 1), dgh, [])
        assert filas[0]["SLNSERPRO"] == "954301"

    def test_todos_los_renglones_van_al_archivo(self, tmp_path):
        objeciones = self._leer(
            tmp_path,
            [
                ["HUS0000505135", "TA5801", 169700, "SE GLOSA MAYOR VALOR EN HERNIORRAFIA"],
                ["HUS0000505135", "FA0602", 3200, "SE GLOSAN 4 ELECTRODOS"],
                ["HUS0000505135", "CL0601", 1902, "SE GLOSA EQUIPO BOMBA DE INFUSIÓN"],
            ],
        )
        dgh = _dgh(
            [
                ("HUS0000505135", "530401", "HERNIORRAFIA INGUINAL", 1, 500000),
                ("HUS0000505135", "FMQ0952", "ELECTRODO ECG ADULTO", 1, 3200),
                ("HUS0000505135", "FMQ0158", "EQUIPO DE BOMBA DE INFUSION", 1, 1902),
            ]
        )
        filas = bot.construir_filas(objeciones, dt.datetime(2026, 10, 1), dgh, [])
        assert len(filas) == 3  # regla 5: no se borra ninguno
        assert all(f["SLNSERPRO"] for f in filas)  # regla 3: ninguna vacía
        assert {f["CROTIPOBJ"] for f in filas} == {2}  # CL junto con TA/FA → mixta


class TestAvisosDelLote:
    def _leer(self, tmp_path, filas):
        return bot.leer_norsalud(_crear(tmp_path / "e.xlsx", filas))

    def test_avisa_el_codigo_de_glosa_invalido(self, tmp_path):
        objeciones = self._leer(
            tmp_path,
            [["HUS0000505307", "S05801", 4517520, "SE GLOSA ALGO. VALOR GLOSA $4.517.520"]],
        )
        avisos = bot.avisos_del_lote(objeciones)
        assert any("S05801" in a and "no tiene forma válida" in a for a in avisos)

    def test_avisa_cuando_el_texto_y_la_columna_no_coinciden(self, tmp_path):
        objeciones = self._leer(
            tmp_path, [["HUS0000508910", "TA0801", 94400, "SE GLOSA ALGO. VALOR GLOSA $94.900"]]
        )
        avisos = bot.avisos_del_lote(objeciones)
        assert any("94,400" in a and "94,900" in a for a in avisos)

    def test_un_lote_limpio_no_genera_avisos(self, tmp_path):
        objeciones = self._leer(
            tmp_path, [["HUS0000497402", "TA0201", 52300, "SE GLOSA ALGO. VALOR GLOSA $52.300"]]
        )
        assert bot.avisos_del_lote(objeciones) == []


class TestLectura:
    def test_si_falta_una_columna_obligatoria_se_para(self, tmp_path):
        ruta = _crear(
            tmp_path / "mala.xlsx",
            [["HUS0000497402", 52300]],
            headers=["Factura", "Valor glosa"],
        )
        with pytest.raises(ValueError, match="no trae las columnas"):
            bot.leer_norsalud(ruta)
