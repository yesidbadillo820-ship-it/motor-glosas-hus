"""Pruebas del buscador de si una factura se subio completa, y en que GI.

30-09-2026. Doce facturas del Dispensario quedaron con el GI en #N/D y el
auditor pregunto si ya estaban contestadas y subidas, para ponerles GI. Lo
que se cuida aca: solo cuenta como SUBIDA la factura con pantallazo de
cierre; figurar en el Excel de un lote no prueba nada, y figurar en la hoja
PARA GESTION MEDICA prueba lo contrario (el robot no la respondio). Y nunca
se confunde un numero suelto con una factura.
"""

from __future__ import annotations

import csv
import sys
from datetime import datetime
from pathlib import Path

import openpyxl
import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import buscar_gi_facturas as bot  # noqa: E402

pytest.importorskip("PIL", reason="hace falta Pillow para fabricar los PNG de prueba")


def _png(ruta: Path) -> None:
    from PIL import Image

    ruta.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (40, 30), (240, 240, 250)).save(ruta)


def _reporte(ruta: Path, filas: list[tuple[str, int, str, str]]) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["factura", "objeciones", "estado", "detalle"])
        w.writerows(filas)


def _xlsx(ruta: Path, filas: list[list], hoja: str = "Hoja1", **otras: list[list]) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()
    wb.active.title = hoja
    for f in filas:
        wb.active.append(f)
    for nombre, filas_hoja in otras.items():
        ws = wb.create_sheet(nombre.replace("_", " "))
        for f in filas_hoja:
            ws.append(f)
    wb.save(ruta)


@pytest.fixture
def disco(tmp_path, monkeypatch):
    """El disco del auditor: dos paquetes GI, la carpeta del robot y un
    reporte suelto."""
    monkeypatch.setattr(bot, "EVIDENCIAS_ROBOT", [])
    docs = tmp_path / "Documents"
    g62 = docs / "GI-33-5462-2026"
    _png(g62 / "HUS549713_20260910_120000.png")
    _reporte(
        g62 / "reporte_GI-33-5462-2026.csv",
        [
            ("HUS0000549713", 3, "OK", ""),
            ("HUS0000551425", 3, "OK", "quedo 1 de 3"),
            ("HUS0000551822", 2, "OK", ""),
        ],
    )
    _xlsx(
        g62 / "respuestas_glosa_GI-33-5462-2026.xlsx",
        [
            ["FACTURA", "CODIGO", "VALOR"],
            ["HUS0000551425", "TA0201", 546722],  # un valor igual a otra factura
            ["HUS0000551425", "TA0801", 1000],
            ["HUS0000549713", "SO0101", 2000],
            ["HUS0000549861", "TA0201", 3000],
        ],
        PARA_GESTION_MEDICA=[
            ["Factura", "# Objecion", "Cod."],
            ["HUS0000549861", 4, "CL0601"],
            ["HUS0000549861", 5, "CL0601"],
        ],
    )
    _reporte(
        g62 / "reporte_parcial.csv",
        [("HUS0000549861", 3, "PENDIENTES: quedan 2 glosas por contestar", "")],
    )
    _png(g62 / "HUS551985_20260910_130000_sin_dialogo.png")
    g86 = docs / "GI-33-5486-2026"
    _reporte(g86 / "reporte_GI-33-5486-2026.csv", [("HUS0000548558", 1, "SIN_DIALOGO", "")])
    _reporte(
        docs / "GI-33-5500-2026" / "reporte_GI-33-5500-2026.csv",
        [("HUS0000551822", 1, "OK", "")],
    )
    _reporte(
        docs / "SIMED 31AGO" / "reporte_glosa_31ago.csv",
        [("HUS0000541223", 1, "NO_PENDIENTE", "Factura 541223 no esta en pendientes")],
    )
    robot = tmp_path / "evidencias_glosa"
    _png(robot / "HUS549713_20260915_101010.png")
    # Corrida manual con la receta: el reporte queda como rep_glosa.csv.
    _reporte(docs / "GLOSAS_2026" / "rep_glosa.csv", [("HUS0000547328", 2, "OK", "")])
    # El reporte de notas credito se parece de nombre pero no es de glosas.
    notas = docs / "NOTAS" / "reporte_carga_simed.csv"
    notas.parent.mkdir(parents=True)
    notas.write_text("nota,factura,cuv,resultado\nNC1,HUS0000548588,x,CARGADA\n", "utf-8")
    # La misma captura en la carpeta del cargue y en la SOPORTES del GI asignado.
    _png(docs / "GI-33-5486-2026" / "HUS548636_20260917_110000.png")
    _png(docs / "GI-33-5531-2026" / "SOPORTES" / "HUS548636_20260917_110000.png")
    return docs, robot


def _correr(capsys, disco, *facturas, extra=()):
    docs, robot = disco
    args = [*facturas, "--raiz", str(docs), "--buscar-tambien", str(robot), *extra]
    assert bot.main(args) == 0
    return capsys.readouterr().out


def _bloque(salida: str, factura: str) -> str:
    """El pedazo de la salida que habla de una factura."""
    trozo = salida.split(factura, 1)[1]
    return trozo.split("=" * 78, 1)[0]


class TestLoQueMuestra:
    def test_pantallazos_reporte_y_respuestas_de_un_paquete(self, capsys, disco):
        salida = _correr(capsys, disco, "HUS0000549713")
        b = _bloque(salida, "HUS0000549713")
        assert "10/09/2026  GI-33-5462-2026" in b
        assert "15/09/2026  (fuera de carpeta GI)" in b
        assert "reporte_GI-33-5462-2026.csv: OK (3 objeciones)" in b
        assert "respuestas_glosa_GI-33-5462-2026.xlsx [Hoja1]: 1 renglones" in b
        assert "=> SUBIDA: pantallazo de cierre del 10/09/2026 (GI-33-5462-2026)" in b

    def test_el_detalle_del_robot_sale_tal_cual(self, capsys, disco):
        b = _bloque(_correr(capsys, disco, "551425"), "HUS0000551425")
        assert "OK (3 objeciones) quedo 1 de 3" in b
        assert "[Hoja1]: 2 renglones, preparada en ese lote" in b
        assert "=> SIN CONFIRMAR" in b, "sin pantallazo de cierre no se da por subida"

    def test_en_varios_paquetes_los_muestra_todos(self, capsys, disco):
        b = _bloque(_correr(capsys, disco, "HUS551822"), "HUS0000551822")
        assert "figura en: GI-33-5462-2026, GI-33-5500-2026" in b
        assert "=> SIN CONFIRMAR" in b

    def test_un_reporte_fuera_de_carpeta_gi_no_inventa_paquete(self, capsys, disco):
        b = _bloque(_correr(capsys, disco, "HUS0000541223"), "HUS0000541223")
        assert "NO_PENDIENTE" in b
        assert "figura en" not in b
        assert "=> SIN CONFIRMAR" in b


class TestSubidaOSoloPreparada:
    def test_la_hoja_de_gestion_medica_no_es_una_respuesta(self, capsys, disco):
        """La mixta figura en el Excel del 5462, pero sus CL estan en la hoja
        PARA GESTION MEDICA: el robot no las respondio."""
        b = _bloque(_correr(capsys, disco, "549861"), "HUS0000549861")
        assert "[PARA GESTION MEDICA]: 2 renglones, sacada para los medicos" in b
        assert "=> NO ESTA COMPLETA" in b

    def test_el_robot_reporta_pendientes(self, capsys, disco):
        b = _bloque(_correr(capsys, disco, "549861"), "HUS0000549861")
        assert "PENDIENTES: quedan 2 glosas por contestar" in b

    def test_un_pantallazo_sin_mensaje_del_portal_no_confirma(self, capsys, disco):
        b = _bloque(_correr(capsys, disco, "551985"), "HUS0000551985")
        assert "pantallazo SIN mensaje del portal:" in b
        assert "=> SIN CONFIRMAR" in b


class TestLosArchivosDeVerdad:
    """Lo que encontro la revision del 30-09 al leer los bots."""

    def test_lee_el_rep_glosa_de_las_corridas_manuales(self, capsys, disco):
        b = _bloque(_correr(capsys, disco, "547328"), "HUS0000547328")
        assert "rep_glosa.csv: OK (2 objeciones)" in b

    def test_el_reporte_de_notas_credito_no_es_de_glosas(self, capsys, disco):
        b = _bloque(_correr(capsys, disco, "548588"), "HUS0000548588")
        assert "reporte_carga_simed" not in b
        assert "=> SIN RASTRO" in b

    def test_la_misma_captura_en_dos_carpetas_nombra_las_dos(self, capsys, disco):
        b = _bloque(_correr(capsys, disco, "548636"), "HUS0000548636")
        assert (
            "=> SUBIDA: pantallazo de cierre del 17/09/2026 (GI-33-5486-2026, GI-33-5531-2026)" in b
        )


class TestNoInventa:
    def test_sin_nada_dice_sin_rastro(self, capsys, disco):
        b = _bloque(_correr(capsys, disco, "HUS0000548749"), "HUS0000548749")
        assert "=> SIN RASTRO" in b

    def test_un_numero_suelto_no_es_una_factura(self, capsys, disco):
        """En el Excel de respuestas, 546722 es un VALOR, no la factura."""
        b = _bloque(_correr(capsys, disco, "HUS0000546722"), "HUS0000546722")
        assert "SIN RASTRO" in b

    def test_un_numero_no_se_confunde_con_otro_mas_largo(self):
        assert bot.numeros_en("HUS0000549713 y HUS5497130") == {"549713", "5497130"}
        assert bot.numeros_en("Factura 541223 no esta") == {"541223"}
        assert bot.numeros_en("valor 549713") == set()


class TestDesdeElExcel:
    def _consolidado(self, tmp_path) -> Path:
        ruta = tmp_path / "09 SEPTIEMBRE.xlsx"
        _xlsx(
            ruta,
            [
                [
                    "RESPONSABLE",
                    "FECHA NOTIFICACION OBJECIÓN",
                    "NUMERO DE FACTURA",
                    "CONSECUTIVO GI",
                ],
                ["YESID PEREZ", datetime(2026, 9, 11), "HUS0000549713", "#N/A"],
                ["YESID PEREZ", datetime(2026, 9, 7), "HUS0000551425", "#N/D"],
                ["YESID PEREZ", datetime(2026, 9, 7), "HUS0000500001", None],
                ["YESID PEREZ", datetime(2026, 9, 7), "HUS0000500002", "GI-33-5462-2026"],
                ["ZULAY GONZALEZ", datetime(2026, 9, 7), "HUS0000500003", "#N/A"],
            ],
            hoja="INICIAL",
        )
        return ruta

    def test_toma_solo_las_del_responsable_con_el_gi_en_error(self, tmp_path):
        pedidas = bot.filas_con_gi_pendiente(self._consolidado(tmp_path), "YESID")
        assert [f for f, _ in pedidas] == ["HUS0000549713", "HUS0000551425"]

    def test_avisa_el_pantallazo_anterior_a_la_glosa(self, capsys, disco, tmp_path):
        salida = _correr(capsys, disco, extra=["--excel", str(self._consolidado(tmp_path))])
        b = _bloque(salida, "HUS0000549713")
        assert "(glosa notificada el 11/09/2026)" in b
        assert "10/09/2026  GI-33-5462-2026" in b and "<- ANTES de la glosa" in b
        assert "Facturas a buscar: 2" in salida

    def test_sin_hoja_inicial_se_niega(self, tmp_path):
        ruta = tmp_path / "otro.xlsx"
        _xlsx(ruta, [["NUMERO DE FACTURA"]])
        with pytest.raises(SystemExit):
            bot.filas_con_gi_pendiente(ruta, "YESID")

    def test_sin_facturas_se_niega(self, disco):
        docs, _ = disco
        with pytest.raises(SystemExit):
            bot.main(["--raiz", str(docs)])
