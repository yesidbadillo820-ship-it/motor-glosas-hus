"""El bot que dice CUÁL base de DGH sirve para un cargue de COOSALUD.

Lección del lote del 15-09-2026: se consolidó con "SERVICIOS FACTURADOS DGH
(9).xlsx" —la base del lote anterior— y el bot avisó "0 de las 504 facturas
trabajadas". El OBJECIONES salió sin cruce y no se podía subir (la regla del
área prohíbe inventar códigos en SLNSERPRO). Probar base por base corriendo el
consolidado es lento, así que este bot mide la cobertura de cada candidata.
"""

from __future__ import annotations

import importlib
import logging
import sys
from pathlib import Path

import openpyxl
import pytest

_TOOLS = Path(__file__).resolve().parents[2] / "tools"


@pytest.fixture(scope="module")
def vb():
    sys.path.insert(0, str(_TOOLS))
    try:
        yield importlib.import_module("verificar_base_dgh")
    finally:
        sys.path.remove(str(_TOOLS))


def _cargue(raiz: Path, facturas: list[str], lote: str = "LOTE 01") -> Path:
    """Arma la carpeta que deja el organizador: CARGUE.../FACTURAS/LOTE 01/HUS….xlsx"""
    destino = raiz / "CARGUE MASIVO COOSALUD 15SEP" / "FACTURAS" / lote
    destino.mkdir(parents=True, exist_ok=True)
    for f in facturas:
        wb = openpyxl.Workbook()
        wb.active.append(["FACTURA"])
        wb.save(destino / f"{f}.xlsx")
        wb.close()
    return raiz / "CARGUE MASIVO COOSALUD 15SEP"


def _base(path: Path, facturas: list[str], columnas: list[str] | None = None) -> Path:
    """Crea una base DGH de mentira con las columnas del export real."""
    from consolidar_coosalud import COLS_SERVICIOS

    cols = columnas if columnas is not None else list(COLS_SERVICIOS)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(cols)
    for f in facturas:
        fila = [""] * len(cols)
        if "FACTURA" in cols:
            fila[cols.index("FACTURA")] = f
        ws.append(fila)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    wb.close()
    return path


class TestFacturasDelCargue:
    def test_lee_las_facturas_de_los_nombres(self, vb, tmp_path):
        carpeta = _cargue(tmp_path, ["HUS0000546717", "HUS0000546718"])
        assert vb.facturas_del_cargue(carpeta) == {"HUS546717", "HUS546718"}

    def test_junta_los_dos_lotes(self, vb, tmp_path):
        _cargue(tmp_path, ["HUS0000546717"], lote="LOTE 01")
        carpeta = _cargue(tmp_path, ["HUS0000556314"], lote="LOTE 02")
        assert vb.facturas_del_cargue(carpeta) == {"HUS546717", "HUS556314"}

    def test_sin_cabeceras_avisa_en_cristiano(self, vb, tmp_path):
        vacia = tmp_path / "NO ES EL CARGUE"
        vacia.mkdir()
        with pytest.raises(ValueError, match="No encontré cabeceras"):
            vb.facturas_del_cargue(vacia)


class TestCobertura:
    def test_la_base_del_lote_cubre_todo(self, vb, tmp_path):
        objetivo = {"HUS546717", "HUS546718"}
        base = _base(tmp_path / "SERVICIOS FACTURADOS DGH.xlsx", ["HUS0000546717", "HUS0000546718"])
        info = vb.cobertura(base, objetivo)
        assert info["error"] == ""
        assert info["cubre"] == 2
        assert info["filas"] == 2
        assert info["facturas"] == 2
        assert info["rango"] == "HUS546717 … HUS546718"

    def test_la_base_de_otro_lote_no_cubre_nada(self, vb, tmp_path):
        # El caso real: la base (9) traía 712 filas, pero de otro cargue.
        base = _base(tmp_path / "SERVICIOS FACTURADOS DGH (9).xlsx", ["HUS0000538766"])
        info = vb.cobertura(base, {"HUS546717"})
        assert info["error"] == ""
        assert info["cubre"] == 0
        assert info["facturas"] == 1

    def test_un_excel_sin_columna_factura_no_es_la_base(self, vb, tmp_path):
        base = _base(tmp_path / "otra cosa.xlsx", [], columnas=["CODIGO", "VALOR"])
        info = vb.cobertura(base, {"HUS546717"})
        assert "no tiene columna FACTURA" in info["error"]
        assert info["cubre"] == 0

    def test_un_listado_de_facturas_tampoco_es_la_base(self, vb, tmp_path):
        # Tiene FACTURA, pero le faltan casi todas las columnas del export DGH:
        # el consolidado lo rechazaría, así que acá no se recomienda.
        base = _base(tmp_path / "listado.xlsx", ["HUS0000546717"], columnas=["FACTURA", "VALOR"])
        info = vb.cobertura(base, {"HUS546717"})
        assert "no es la base DGH" in info["error"]

    def test_archivo_ilegible_no_tumba_la_corrida(self, vb, tmp_path):
        roto = tmp_path / "SERVICIOS FACTURADOS roto.xlsx"
        roto.write_bytes(b"esto no es un excel")
        info = vb.cobertura(roto, {"HUS546717"})
        assert info["error"]
        assert info["cubre"] == 0


class TestCandidatas:
    def test_expande_carpetas_y_respeta_archivos_sueltos(self, vb, tmp_path):
        descargas = tmp_path / "Downloads"
        _base(descargas / "SERVICIOS FACTURADOS DGH (9).xlsx", [])
        _base(descargas / "SERVICIOS FACTURADOS DGH (8).xlsx", [])
        suelta = _base(tmp_path / "Desktop" / "SERVICIOS FACTURADOS COOSALUD.xlsx", [])
        nombres = [p.name for p in vb._candidatas([str(descargas), str(suelta)])]
        assert nombres == [
            "SERVICIOS FACTURADOS DGH (8).xlsx",
            "SERVICIOS FACTURADOS DGH (9).xlsx",
            "SERVICIOS FACTURADOS COOSALUD.xlsx",
        ]

    def test_halla_el_export_crudo_del_dgh(self, vb, tmp_path):
        # La base se baja del DGH como "DGReport.xlsx"; si el auditor no la
        # renombra, el bot igual tiene que encontrarla en Descargas.
        descargas = tmp_path / "Downloads"
        _base(descargas / "DGReport.xlsx", [])
        _base(descargas / "DGReport (1).xlsx", [])
        _base(descargas / "DGREPORT VIEJO.xlsx", [])
        _base(descargas / "cuentas de cobro.xlsx", [])
        nombres = sorted(p.name for p in vb._candidatas([str(descargas)]))
        assert nombres == ["DGREPORT VIEJO.xlsx", "DGReport (1).xlsx", "DGReport.xlsx"]

    def test_ignora_bloqueos_de_excel_y_duplicados(self, vb, tmp_path):
        descargas = tmp_path / "Downloads"
        base = _base(descargas / "SERVICIOS FACTURADOS DGH.xlsx", [])
        (descargas / "~$SERVICIOS FACTURADOS DGH.xlsx").write_bytes(b"bloqueo")
        halladas = vb._candidatas([str(descargas), str(base)])
        assert [p.name for p in halladas] == ["SERVICIOS FACTURADOS DGH.xlsx"]

    def test_una_ruta_que_no_existe_no_tumba_nada(self, vb, tmp_path, caplog):
        descargas = tmp_path / "Downloads"
        _base(descargas / "SERVICIOS FACTURADOS DGH.xlsx", [])
        with caplog.at_level(logging.WARNING):
            halladas = vb._candidatas([str(tmp_path / "Z: no existe"), str(descargas)])
        assert len(halladas) == 1
        assert "no existe" in caplog.text


class TestCorridaCompleta:
    def _correr(self, vb, monkeypatch, carpeta: Path, bases: Path) -> int:
        monkeypatch.setattr(
            sys,
            "argv",
            ["verificar_base_dgh.py", "--carpeta", str(carpeta), "--bases", str(bases)],
        )
        return vb.main()

    def test_recomienda_la_base_que_cubre_el_cargue(self, vb, tmp_path, monkeypatch, caplog):
        carpeta = _cargue(tmp_path, ["HUS0000546717", "HUS0000546718"])
        descargas = tmp_path / "Downloads"
        _base(descargas / "SERVICIOS FACTURADOS DGH (9).xlsx", ["HUS0000538766"])
        buena = _base(
            descargas / "SERVICIOS FACTURADOS DGH (10).xlsx",
            ["HUS0000546717", "HUS0000546718"],
        )
        with caplog.at_level(logging.INFO):
            assert self._correr(vb, monkeypatch, carpeta, descargas) == 0
        assert "Usa esta en --servicios" in caplog.text
        assert str(buena) in caplog.text
        assert "cubre 2 de 2" in caplog.text
        assert "cubre 0 de 2" in caplog.text

    def test_si_ninguna_sirve_manda_a_descargar_del_dgh(self, vb, tmp_path, monkeypatch, caplog):
        carpeta = _cargue(tmp_path, ["HUS0000546717"])
        descargas = tmp_path / "Downloads"
        _base(descargas / "SERVICIOS FACTURADOS DGH (9).xlsx", ["HUS0000538766"])
        with caplog.at_level(logging.INFO):
            assert self._correr(vb, monkeypatch, carpeta, descargas) == 0
        assert "NINGUNA base sirve" in caplog.text
        assert "Usa esta en --servicios" not in caplog.text

    def test_cobertura_parcial_avisa_cuantas_quedan_a_mano(self, vb, tmp_path, monkeypatch, caplog):
        carpeta = _cargue(tmp_path, ["HUS0000546717", "HUS0000546718"])
        descargas = tmp_path / "Downloads"
        _base(descargas / "SERVICIOS FACTURADOS DGH.xlsx", ["HUS0000546717"])
        with caplog.at_level(logging.INFO):
            assert self._correr(vb, monkeypatch, carpeta, descargas) == 0
        assert "deja 1 facturas sin cruce" in caplog.text

    def test_sin_cargue_valido_sale_con_error(self, vb, tmp_path, monkeypatch, caplog):
        vacia = tmp_path / "NO ES EL CARGUE"
        vacia.mkdir()
        descargas = tmp_path / "Downloads"
        _base(descargas / "SERVICIOS FACTURADOS DGH.xlsx", [])
        with caplog.at_level(logging.ERROR):
            assert self._correr(vb, monkeypatch, vacia, descargas) == 1
        assert "No encontré cabeceras" in caplog.text
