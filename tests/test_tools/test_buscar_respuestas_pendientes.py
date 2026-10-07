"""Armar el Excel de las glosas que faltan por responder en COOSALUD.

Lección del 15-09-2026: al cerrar el lote quedaron 253 facturas de cargues
viejos esperando respuesta en el portal, y sus respuestas ya estaban escritas
—repartidas en 153 consolidados, en decenas de carpetas del disco—. Revisarlos
a mano no es viable: este bot los lee todos, junta lo de las facturas
pendientes en un solo Excel y dice de cuáles no hay respuesta en ninguna parte.
"""

from __future__ import annotations

import importlib
import logging
import shutil
import sys
from pathlib import Path

import openpyxl
import pytest

_TOOLS = Path(__file__).resolve().parents[2] / "tools"


@pytest.fixture(scope="module")
def brp():
    sys.path.insert(0, str(_TOOLS))
    try:
        yield importlib.import_module("buscar_respuestas_pendientes")
    finally:
        sys.path.remove(str(_TOOLS))


def _consolidado(
    ruta: Path,
    filas: list[tuple],
    hoja: str = "BASE",
    cols: list[str] | None = None,
) -> Path:
    """Consolidado de respuestas: (factura, id_glosa, tipo, cod_rta, obs_rta)."""
    encabezados = cols or [
        "numero_factura",
        "id_glosa",
        "codigo_glosa",
        "tipo_glosa",
        "valor_total_glosa",
        "COD RESPUESTA GLOSA",
        "OBSERVACION RTA GLOSA",
    ]
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = hoja
    ws.append(encabezados)
    for factura, id_glosa, tipo, cod, obs in filas:
        ws.append([factura, id_glosa, "TA2901", tipo, 1000, cod, obs])
    ruta.parent.mkdir(parents=True, exist_ok=True)
    wb.save(ruta)
    wb.close()
    return ruta


def _pendientes(ruta: Path, facturas: list[str]) -> Path:
    ruta.write_text("\n".join(facturas) + "\n", encoding="utf-8")
    return ruta


def _correr(brp, monkeypatch, pendientes: Path, carpetas: list[Path], salida: Path) -> int:
    argv = ["buscar_respuestas_pendientes.py", "--pendientes", str(pendientes)]
    for c in carpetas:
        argv += ["--buscar", str(c)]
    argv += ["--salida", str(salida)]
    monkeypatch.setattr(sys, "argv", argv)
    return brp.main()


class TestNormalizacion:
    def test_la_factura_se_normaliza_venga_como_venga(self, brp):
        assert brp.norm_factura("HUS0000546717") == "HUS546717"
        assert brp.norm_factura("HUS546717") == "HUS546717"
        assert brp.norm_factura(" 546717 ") == "HUS546717"

    def test_lee_la_lista_sin_repetidas_ni_vacias(self, brp, tmp_path):
        ruta = tmp_path / "p.txt"
        ruta.write_text("HUS546717\n\nHUS0000546717\nHUS546718\n", encoding="utf-8")
        assert brp.leer_pendientes(ruta) == ["HUS546717", "HUS546718"]

    def test_una_lista_vacia_avisa(self, brp, tmp_path):
        ruta = tmp_path / "p.txt"
        ruta.write_text("\n\n", encoding="utf-8")
        with pytest.raises(ValueError, match="no tiene ninguna factura"):
            brp.leer_pendientes(ruta)


class TestCosecha:
    def test_trae_solo_las_facturas_pendientes(self, brp, tmp_path):
        ruta = _consolidado(
            tmp_path / "CONSOLIDADO RESPUESTAS GLOSAS LOTE 01.xlsx",
            [
                ("HUS0000546717", "111", "TARIFAS", "RE9901", "NO ACEPTA"),
                ("HUS0000999999", "222", "TARIFAS", "RE9901", "NO ACEPTA"),
            ],
        )
        filas, error = brp.cosechar(ruta, {"HUS546717"}, "BASE")
        assert error == ""
        assert len(filas) == 1
        assert filas[0]["numero_factura"] == "HUS546717"
        assert filas[0]["ORIGEN"] == ruta.name

    def test_un_excel_que_no_es_consolidado_se_descarta_sin_tumbar(self, brp, tmp_path):
        ruta = _consolidado(tmp_path / "otra cosa.xlsx", [], cols=["FACTURA", "VALOR"])
        filas, error = brp.cosechar(ruta, {"HUS546717"}, "BASE")
        assert filas == []
        assert "le falta la columna" in error

    def test_sin_la_hoja_pedida_lo_dice(self, brp, tmp_path):
        ruta = _consolidado(
            tmp_path / "CONSOLIDADO RESPUESTAS GLOSAS.xlsx",
            [("HUS0000546717", "111", "TARIFAS", "RE9901", "NO ACEPTA")],
            hoja="OTRA",
        )
        filas, error = brp.cosechar(ruta, {"HUS546717"}, "BASE")
        assert filas == []
        assert "no tiene la hoja" in error

    def test_la_hoja_con_espacio_igual_se_encuentra(self, brp, tmp_path):
        # Los Excel de Power Query suelen traer 'BASE ' con espacio al final.
        ruta = _consolidado(
            tmp_path / "CONSOLIDADO RESPUESTAS GLOSAS.xlsx",
            [("HUS0000546717", "111", "TARIFAS", "RE9901", "NO ACEPTA")],
            hoja="BASE ",
        )
        filas, error = brp.cosechar(ruta, {"HUS546717"}, "BASE")
        assert error == ""
        assert len(filas) == 1

    def test_un_archivo_danado_no_tumba_la_corrida(self, brp, tmp_path):
        roto = tmp_path / "CONSOLIDADO RESPUESTAS GLOSAS roto.xlsx"
        roto.write_bytes(b"esto no es un excel")
        filas, error = brp.cosechar(roto, {"HUS546717"}, "BASE")
        assert filas == []
        assert error


class TestCorridaCompleta:
    def test_arma_el_excel_con_lo_que_encuentra(self, brp, tmp_path, monkeypatch, caplog):
        _consolidado(
            tmp_path / "lote julio" / "CONSOLIDADO RESPUESTAS GLOSAS LOTE 01.xlsx",
            [
                ("HUS0000546717", "111", "TARIFAS", "RE9901", "NO ACEPTA TARIFAS"),
                ("HUS0000546717", "112", "TARIFAS", "RE9901", "NO ACEPTA TARIFAS"),
            ],
        )
        _consolidado(
            tmp_path / "lote junio" / "CONSOLIDADO RESPUESTAS GLOSAS LOTE 02.xlsx",
            [("HUS0000546718", "221", "AUTORIZACION", "RE9901", "NO ACEPTA AUTORIZACION")],
        )
        pend = _pendientes(tmp_path / "p.txt", ["HUS546717", "HUS546718", "HUS999999"])
        salida = tmp_path / "RESPUESTAS PENDIENTES.xlsx"

        with caplog.at_level(logging.INFO):
            assert _correr(brp, monkeypatch, pend, [tmp_path], salida) == 0

        wb = openpyxl.load_workbook(salida)
        ws = wb["BASE"]
        cabeceras = [c.value for c in ws[1]]
        filas = [list(f) for f in ws.iter_rows(min_row=2, values_only=True)]
        wb.close()

        assert cabeceras == list(brp.COLS_SALIDA)
        assert len(filas) == 3
        assert [f[1] for f in filas] == ["HUS546717", "HUS546717", "HUS546718"]
        assert "2 facturas · 3 glosas" in caplog.text
        assert "SIN respuesta en ninguna : 1 facturas" in caplog.text
        assert "HUS999999" in caplog.text

    def test_las_que_no_tienen_respuesta_quedan_en_un_txt(self, brp, tmp_path, monkeypatch):
        _consolidado(
            tmp_path / "CONSOLIDADO RESPUESTAS GLOSAS LOTE 01.xlsx",
            [("HUS0000546717", "111", "TARIFAS", "RE9901", "NO ACEPTA")],
        )
        pend = _pendientes(tmp_path / "p.txt", ["HUS546717", "HUS555848", "HUS550492"])
        salida = tmp_path / "RESPUESTAS PENDIENTES.xlsx"

        assert _correr(brp, monkeypatch, pend, [tmp_path], salida) == 0

        txt = salida.with_name("RESPUESTAS PENDIENTES - SIN RESPUESTA.txt")
        assert txt.read_text(encoding="utf-8").split() == ["HUS555848", "HUS550492"]

    def test_si_la_glosa_esta_en_dos_manda_el_archivo_mas_nuevo(self, brp, tmp_path, monkeypatch):
        import os

        viejo = _consolidado(
            tmp_path / "CONSOLIDADO RESPUESTAS GLOSAS viejo.xlsx",
            [("HUS0000546717", "111", "TARIFAS", "RE9901", "TEXTO VIEJO")],
        )
        nuevo = _consolidado(
            tmp_path / "CONSOLIDADO RESPUESTAS GLOSAS nuevo.xlsx",
            [("HUS0000546717", "111", "TARIFAS", "RE9901", "TEXTO NUEVO")],
        )
        os.utime(viejo, (1_600_000_000, 1_600_000_000))
        os.utime(nuevo, (1_800_000_000, 1_800_000_000))

        pend = _pendientes(tmp_path / "p.txt", ["HUS546717"])
        salida = tmp_path / "RESPUESTAS PENDIENTES.xlsx"
        assert _correr(brp, monkeypatch, pend, [tmp_path], salida) == 0

        wb = openpyxl.load_workbook(salida)
        filas = [list(f) for f in wb["BASE"].iter_rows(min_row=2, values_only=True)]
        wb.close()
        assert len(filas) == 1, "la glosa no se puede duplicar"
        assert filas[0][brp.COLS_SALIDA.index("OBSERVACION RTA GLOSA")] == "TEXTO NUEVO"
        assert filas[0][brp.COLS_SALIDA.index("ORIGEN")] == nuevo.name

    def test_si_no_hay_consolidados_avisa_y_sale_con_error(
        self, brp, tmp_path, monkeypatch, caplog
    ):
        pend = _pendientes(tmp_path / "p.txt", ["HUS546717"])
        vacia = tmp_path / "vacia"
        vacia.mkdir()
        with caplog.at_level(logging.ERROR):
            assert _correr(brp, monkeypatch, pend, [vacia], tmp_path / "s.xlsx") == 1
        assert "No encontré consolidados" in caplog.text

    def test_el_excel_que_sale_lo_lee_el_bot_del_portal(self, brp, tmp_path, monkeypatch):
        # La prueba que de verdad importa: el archivo tiene que servirle al
        # robot que responde en VCO, sin tocarle una sola columna.
        _consolidado(
            tmp_path / "CONSOLIDADO RESPUESTAS GLOSAS LOTE 01.xlsx",
            [
                ("HUS0000546717", "111", "TARIFAS", "RE9901", "NO ACEPTA TARIFAS"),
                ("HUS0000546717", "112", "TARIFAS", "RE9901", "NO ACEPTA TARIFAS"),
                ("HUS0000546718", "221", "CALIDAD", "RE9901", "PERTINENCIA"),
            ],
        )
        pend = _pendientes(tmp_path / "p.txt", ["HUS546717", "HUS546718"])
        salida = tmp_path / "RESPUESTAS PENDIENTES.xlsx"
        assert _correr(brp, monkeypatch, pend, [tmp_path], salida) == 0

        sys.path.insert(0, str(_TOOLS))
        try:
            rgc = importlib.import_module("responder_glosas_coosalud")
            facturas = rgc.leer_excel(salida, "BASE")
        finally:
            sys.path.remove(str(_TOOLS))

        assert set(facturas) == {"HUS546717", "HUS546718"}
        grupos = facturas["HUS546717"]["grupos"]
        assert len(grupos) == 1, "las dos glosas van en un solo grupo (mismo cod + texto)"
        assert grupos[0]["ids"] == ["111", "112"]
        # La de CALIDAD no se responde sin --incluir-calidad: queda para el médico.
        assert facturas["HUS546718"]["grupos"] == []
        assert facturas["HUS546718"]["calidad"] == 1


class TestCandidatos:
    """Lección de la primera corrida real: 58 consolidados, uno con 12.334
    glosas. El auditor cortó con Ctrl+C porque la ventana se quedó muda varios
    minutos y parecía colgada — y además el mismo archivo estaba copiado en
    Desktop, en Downloads y en ORGANIZADO, o sea que se leía tres veces."""

    def test_no_lee_tres_veces_la_misma_copia(self, brp, tmp_path):
        filas = [("HUS0000546717", "111", "TARIFAS", "RE9901", "NO ACEPTA")]
        original = _consolidado(
            tmp_path / "Desktop" / "CONSOLIDADO RESPUESTAS GLOSAS LOTE 01.xlsx", filas
        )
        # 07-10-2026: una copia de verdad, como la del auditor. Generado dos
        # veces, el Excel guarda la hora de creación, y si las dos caen en
        # segundos distintos el comprimido puede cambiar de tamaño: la prueba
        # fallaba de vez en cuando con la máquina cargada.
        copia = tmp_path / "Downloads" / original.name
        copia.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(original, copia)
        _consolidado(tmp_path / "Otra" / "CONSOLIDADO RESPUESTAS GLOSAS LOTE 02.xlsx", filas)

        archivos, copias = brp.candidatos([tmp_path], brp.PATRONES_DEFECTO)

        assert copias == 1, "la copia repetida se cuenta una sola vez"
        assert sorted(p.name for p in archivos) == [
            "CONSOLIDADO RESPUESTAS GLOSAS LOTE 01.xlsx",
            "CONSOLIDADO RESPUESTAS GLOSAS LOTE 02.xlsx",
        ]

    def test_dos_archivos_del_mismo_nombre_pero_distintos_se_leen_los_dos(self, brp, tmp_path):
        # Mismo nombre, distinto contenido: son lotes distintos, no una copia.
        _consolidado(
            tmp_path / "A" / "CONSOLIDADO RESPUESTAS GLOSAS LOTE 01.xlsx",
            [("HUS0000546717", "111", "TARIFAS", "RE9901", "NO ACEPTA")],
        )
        _consolidado(
            tmp_path / "B" / "CONSOLIDADO RESPUESTAS GLOSAS LOTE 01.xlsx",
            [("HUS0000546718", "221", "TARIFAS", "RE9901", "NO ACEPTA")] * 30,
        )
        archivos, copias = brp.candidatos([tmp_path], brp.PATRONES_DEFECTO)
        assert copias == 0
        assert len(archivos) == 2

    def test_una_carpeta_que_no_existe_no_tumba_nada(self, brp, tmp_path):
        _consolidado(
            tmp_path / "CONSOLIDADO RESPUESTAS GLOSAS.xlsx",
            [("HUS0000546717", "111", "TARIFAS", "RE9901", "NO ACEPTA")],
        )
        archivos, _copias = brp.candidatos(
            [tmp_path / "Z no existe", tmp_path], brp.PATRONES_DEFECTO
        )
        assert len(archivos) == 1

    def test_avisa_que_archivo_esta_leyendo_antes_de_leerlo(
        self, brp, tmp_path, monkeypatch, caplog
    ):
        _consolidado(
            tmp_path / "CONSOLIDADO RESPUESTAS GLOSAS LOTE 01.xlsx",
            [("HUS0000546717", "111", "TARIFAS", "RE9901", "NO ACEPTA")],
        )
        pend = _pendientes(tmp_path / "p.txt", ["HUS546717"])
        with caplog.at_level(logging.INFO):
            assert _correr(brp, monkeypatch, pend, [tmp_path], tmp_path / "s.xlsx") == 0
        assert "[1/1] leyendo CONSOLIDADO RESPUESTAS GLOSAS LOTE 01.xlsx" in caplog.text
        assert "NO está colgada" in caplog.text
        assert "van 1 de 1 facturas" in caplog.text
