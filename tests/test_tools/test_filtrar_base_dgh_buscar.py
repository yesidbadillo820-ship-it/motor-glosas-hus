"""El PC recuerda qué base de DGH trae cada factura (filtrar_base_dgh.py --buscar).

Lo pidió Yesid el 09-10-2026, cansado de volver a subir las bases: los
archivos que se suben a un chat no quedan para el siguiente, y cada chat
volvía a preguntar cuál base usar. Ese día 11 de las 12 facturas «sin base»
estaban en una base del Escritorio que nadie había nombrado. Con --buscar, el
script halla solo los exports de DGH en el PC, guarda en un archivo propio qué
facturas trae cada uno y, de cada factura, toma la base más nueva.
"""

from __future__ import annotations

import importlib
import json
import os
import sys
from pathlib import Path

import openpyxl
import pytest

_TOOLS = Path(__file__).resolve().parents[2] / "tools"
COLS = ["FACTURA", "SLNSERPRO_SERVICIO", "VR_SERVICIO", "SALDO_FACT"]


@pytest.fixture(scope="module")
def fb():
    sys.path.insert(0, str(_TOOLS))
    try:
        yield importlib.import_module("filtrar_base_dgh")
    finally:
        sys.path.remove(str(_TOOLS))


def _base(
    ruta: Path, filas: list[list], cols: list[str] = COLS, mtime: float | None = None
) -> Path:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(cols)
    for f in filas:
        ws.append(f)
    wb.save(ruta)
    wb.close()
    if mtime is not None:
        os.utime(ruta, (mtime, mtime))
    return ruta


def _leer(ruta: Path, hoja: str = "BASE") -> list[list]:
    wb = openpyxl.load_workbook(ruta, read_only=True)
    filas = [list(r) for r in wb[hoja].iter_rows(values_only=True)]
    wb.close()
    return filas


def _correr(fb, tmp_path, facturas: str, *extra: str) -> int:
    return fb.main(
        [
            "--buscar",
            "--raiz",
            str(tmp_path / "PC"),
            "--catalogo",
            str(tmp_path / "memoria.json"),
            "--facturas",
            facturas,
            "--salida",
            str(tmp_path / "salida.xlsx"),
            *extra,
        ]
    )


def test_halla_las_bases_en_subcarpetas_y_no_las_copias_de_los_bots(fb, tmp_path):
    pc = tmp_path / "PC"
    buenas = [
        _base(pc / "Downloads" / "DGReport2025coosalud.xlsx", []),
        _base(
            pc
            / "Desktop"
            / "CARGUE MASIVO"
            / "SIN_CLASIFICAR"
            / "SERVICIOS FACTURADOS COOSALUD DGH.xlsx",
            [],
        ),
        _base(pc / "Documents" / "COOSALUD 15-09" / "CARGUE 15SEP" / "DGReport (1).xlsx", []),
    ]
    _base(pc / "Documents" / "X" / "CONSOLIDADOS" / "LOTE 01" / "DGReport.xlsx", [])
    _base(pc / "Documents" / "SERVICIOS FACTURADOS COOSALUD LOTE 01.xlsx", [])
    _base(pc / "Downloads" / "~$DGReport.xlsx", [])
    _base(pc / "Downloads" / "OBJECIONES.xlsx", [])

    halladas = fb.buscar_bases([pc])

    assert sorted(p.name for p in halladas) == sorted(p.name for p in buenas)


def test_la_memoria_no_vuelve_a_leer_lo_que_no_cambio(fb, tmp_path, monkeypatch):
    _base(tmp_path / "PC" / "DGReport.xlsx", [["HUS0000365100", "890201", 1000, 5000]])
    leidas: list[str] = []
    original = fb.leer_base

    def contar(base, objetivo):
        leidas.append(base.name)
        return original(base, objetivo)

    monkeypatch.setattr(fb, "leer_base", contar)

    assert _correr(fb, tmp_path, "HUS365100") == 0
    assert _correr(fb, tmp_path, "HUS365100") == 0

    # Primera corrida: una lectura para la memoria (que ya trae las filas del
    # lote). Segunda: solo la de sacar las filas, la memoria no se rehace.
    assert leidas == ["DGReport.xlsx", "DGReport.xlsx"]
    memoria = json.loads((tmp_path / "memoria.json").read_text(encoding="utf-8"))
    (entrada,) = memoria["bases"].values()
    assert entrada["facturas"] == [365100]


def test_si_la_base_cambia_se_vuelve_a_leer(fb, tmp_path):
    ruta = _base(
        tmp_path / "PC" / "DGReport.xlsx",
        [["HUS365100", "890201", 1000, 5000]],
        mtime=1_700_000_000,
    )
    assert _correr(fb, tmp_path, "HUS365100") == 0

    _base(
        ruta,
        [["HUS365100", "890201", 1000, 5000], ["HUS365639", "903895", 500, 500]],
        mtime=1_700_100_000,
    )
    assert _correr(fb, tmp_path, "HUS365639") == 0

    assert _leer(tmp_path / "salida.xlsx")[1:] == [["HUS365639", "903895", 500, 500]]


def test_cada_factura_sale_de_una_sola_base_la_mas_nueva(fb, tmp_path):
    # La misma factura en dos exports de fechas distintas: el saldo cambió.
    # Juntar las dos duplicaría el servicio; se toma solo la más nueva.
    pc = tmp_path / "PC"
    _base(
        pc / "Downloads" / "DGReport.xlsx",
        [["HUS365100", "890201", 1000, 5000]],
        mtime=1_700_000_000,
    )
    _base(
        pc / "Desktop" / "SERVICIOS FACTURADOS DGH.xlsx",
        [["HUS365100", "890201", 1000, 3000]],
        mtime=1_700_500_000,
    )

    assert _correr(fb, tmp_path, "HUS365100") == 0

    assert _leer(tmp_path / "salida.xlsx")[1:] == [["HUS365100", "890201", 1000, 3000]]
    origen = _leer(tmp_path / "salida.xlsx", "ORIGEN")
    assert origen[1][:2] == ["HUS365100", "SERVICIOS FACTURADOS DGH.xlsx"]
    assert origen[1][4] == 1


def test_las_filas_repetidas_de_una_misma_base_se_conservan(fb, tmp_path):
    # El mismo medicamento dispensado dos veces son dos servicios.
    fila = ["HUS365100", "141001", 19600, 99999]
    _base(tmp_path / "PC" / "DGReport.xlsx", [fila, fila])

    assert _correr(fb, tmp_path, "HUS365100") == 0

    assert _leer(tmp_path / "salida.xlsx")[1:] == [fila, fila]


def test_la_factura_partida_por_el_recorte_se_toma_de_otra_base(fb, tmp_path, monkeypatch):
    # La base más nueva llegó al tope de Excel y su última factura quedó a medias.
    monkeypatch.setattr(fb, "CERCA_DEL_TOPE", 3)
    pc = tmp_path / "PC"
    _base(
        pc / "Desktop" / "SERVICIOS FACTURADOS COOSALUD DGH.xlsx",
        [
            ["HUS365100", "890201", 1000, 9000],
            ["HUS365100", "903895", 500, 9000],
            ["HUS369979", "890201", 1000, 9000],
        ],
        mtime=1_700_500_000,
    )
    _base(
        pc / "Downloads" / "DGReport.xlsx",
        [["HUS369979", "890201", 1000, 9000], ["HUS369979", "903883", 800, 9000]],
        mtime=1_700_000_000,
    )

    assert _correr(fb, tmp_path, "HUS365100,HUS369979") == 0

    filas = _leer(tmp_path / "salida.xlsx")[1:]
    assert [f for f in filas if f[0] == "HUS369979"] == [
        ["HUS369979", "890201", 1000, 9000],
        ["HUS369979", "903883", 800, 9000],
    ]
    assert len([f for f in filas if f[0] == "HUS365100"]) == 2


def test_si_solo_la_base_recortada_la_trae_se_usa_y_se_avisa(fb, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(fb, "CERCA_DEL_TOPE", 2)
    _base(
        tmp_path / "PC" / "DGReport.xlsx",
        [["HUS365100", "890201", 1000, 9000], ["HUS369979", "890201", 1000, 9000]],
    )

    assert _correr(fb, tmp_path, "HUS369979") == 0

    assert len(_leer(tmp_path / "salida.xlsx")) == 2
    assert "pueden venir incompletas" in capsys.readouterr().out


def test_columnas_en_otro_orden_se_acomodan_por_nombre(fb, tmp_path):
    pc = tmp_path / "PC"
    _base(
        pc / "Downloads" / "DGReport.xlsx",
        [["HUS365100", "890201", 1000, 5000]],
        mtime=1_700_000_000,
    )
    _base(
        pc / "Desktop" / "SERVICIOS FACTURADOS DGH.xlsx",
        [[3000, 777, "903895", "HUS356346"]],
        cols=list(reversed(COLS)),
        mtime=1_700_500_000,
    )

    assert _correr(fb, tmp_path, "HUS365100,HUS356346") == 0

    filas = _leer(tmp_path / "salida.xlsx")
    encabezado = filas[0]
    por_factura = {f[encabezado.index("FACTURA")]: dict(zip(encabezado, f)) for f in filas[1:]}
    assert por_factura["HUS356346"]["SLNSERPRO_SERVICIO"] == "903895"
    assert por_factura["HUS356346"]["VR_SERVICIO"] == 777
    assert por_factura["HUS365100"]["SALDO_FACT"] == 5000


def test_con_bases_a_mano_tambien_se_acomodan_las_columnas(fb, tmp_path):
    # Antes, las filas de la segunda tanda se pegaban tal cual debajo del
    # encabezado de la primera y los datos quedaban corridos de columna.
    b1 = _base(tmp_path / "B1.xlsx", [["HUS365100", "890201", 1000, 5000]])
    b2 = _base(
        tmp_path / "B2.xlsx", [[3000, 777, "903895", "HUS356346"]], cols=list(reversed(COLS))
    )
    salida = tmp_path / "salida.xlsx"

    assert (
        fb.main([str(b1), str(b2), "--facturas", "HUS365100,HUS356346", "--salida", str(salida)])
        == 0
    )

    assert _leer(salida)[1:] == [
        ["HUS365100", "890201", 1000, 5000],
        ["HUS356346", "903895", 777, 3000],
    ]


def test_columnas_con_el_mismo_nombre_no_se_pisan(fb):
    headers = ["FACTURA", "VALOR", "VALOR"]
    assert fb.alinear(headers, headers) == [0, 1, 2]


def test_dice_por_que_falta_cada_factura(fb, tmp_path, capsys):
    _base(
        tmp_path / "PC" / "DGReport2025coosalud.xlsx",
        [["HUS347108", "890201", 1, 1], ["HUS364813", "890201", 1, 1]],
    )

    # Ninguna está: no se deja un archivo vacío para subir.
    assert _correr(fb, tmp_path, "HUS356346,HUS365100,HUS369979") == 1

    salida = capsys.readouterr().out
    assert "HUS356346: dentro de DGReport2025coosalud.xlsx" in salida
    assert "Ninguna base del PC llega a estas 2 facturas" in salida
    assert "de HUS365100 a HUS369979" in salida


def test_un_reporte_que_no_es_de_servicios_no_se_usa(fb, tmp_path, capsys):
    _base(tmp_path / "PC" / "DGReport.xlsx", [["HUS365100", "X"]], cols=["FACTURA", "OTRA"])

    assert _correr(fb, tmp_path, "HUS365100") == 1

    assert not (tmp_path / "salida.xlsx").exists()
    salida = capsys.readouterr().out
    assert "no es la base de servicios" in salida
    assert "No se generó archivo" in salida


def test_una_base_daniada_no_tumba_la_corrida(fb, tmp_path):
    pc = tmp_path / "PC"
    (pc / "Downloads").mkdir(parents=True)
    (pc / "Downloads" / "DGReport (2).xlsx").write_bytes(b"no soy un excel")
    _base(pc / "Desktop" / "DGReport.xlsx", [["HUS365100", "890201", 1000, 5000]])

    assert _correr(fb, tmp_path, "HUS365100") == 0

    assert _leer(tmp_path / "salida.xlsx")[1:] == [["HUS365100", "890201", 1000, 5000]]


def test_la_memoria_olvida_las_bases_que_ya_no_estan(fb, tmp_path):
    ruta = _base(tmp_path / "PC" / "DGReport.xlsx", [["HUS365100", "890201", 1000, 5000]])
    assert _correr(fb, tmp_path, "HUS365100") == 0
    ruta.unlink()

    assert _correr(fb, tmp_path, "HUS365100") == 1

    memoria = json.loads((tmp_path / "memoria.json").read_text(encoding="utf-8"))
    assert memoria["bases"] == {}


def test_ver_catalogo_no_pide_facturas(fb, tmp_path, capsys):
    _base(tmp_path / "PC" / "DGReport.xlsx", [["HUS365100", "890201", 1000, 5000]])

    codigo = fb.main(
        ["--ver-catalogo", "--raiz", str(tmp_path / "PC"), "--catalogo", str(tmp_path / "m.json")]
    )

    assert codigo == 0
    assert "va de HUS365100 a HUS365100" in capsys.readouterr().out


def test_sin_bases_ni_buscar_explica_que_hacer(fb, capsys):
    assert fb.main(["--facturas", "HUS365100"]) == 2
    assert "--buscar" in capsys.readouterr().err


def test_buscar_con_bases_escritas_es_un_error(fb, tmp_path, capsys):
    assert fb.main(["x.xlsx", "--buscar", "--facturas", "HUS1"]) == 2
    assert "halla solo" in capsys.readouterr().err


def test_con_lista_la_salida_queda_junto_a_la_lista(fb, tmp_path):
    _base(tmp_path / "PC" / "DGReport.xlsx", [["HUS365100", "890201", 1000, 5000]])
    lista = tmp_path / "lote" / "FACTURAS_12_SIN_BASE_DGH.txt"
    lista.parent.mkdir()
    lista.write_text("HUS0000365100\n")

    codigo = fb.main(
        [
            "--buscar",
            "--raiz",
            str(tmp_path / "PC"),
            "--catalogo",
            str(tmp_path / "m.json"),
            "--lista",
            str(lista),
        ]
    )

    assert codigo == 0
    assert (lista.parent / "BASE_DGH_FACTURAS_12_SIN_BASE_DGH.xlsx").is_file()
