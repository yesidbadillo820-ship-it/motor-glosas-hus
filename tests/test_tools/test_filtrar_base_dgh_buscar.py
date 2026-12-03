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
    fila = ["HUS1", 10, 20, "dato sin encabezado"]
    # Mismo encabezado: la fila pasa entera, incluso lo que no tiene título.
    assert fb.acomodar(fila, fb.alinear(headers, headers)) == fila
    # Otro orden: la primera VALOR va con la primera, la segunda con la segunda.
    assert fb.acomodar([10, "HUS1", 20], fb.alinear(["VALOR", "FACTURA", "VALOR"], headers)) == [
        "HUS1",
        10,
        20,
    ]


def test_la_columna_de_factura_puede_llamarse_distinto(fb):
    mapa = fb.alinear(["NUMERO_FACTURA", "VR_SERVICIO"], ["FACTURA", "VR_SERVICIO"])
    assert fb.acomodar(["HUS1", 5], mapa) == ["HUS1", 5]


def test_dice_por_que_falta_cada_factura(fb, tmp_path, capsys):
    _base(
        tmp_path / "PC" / "DGReport2025coosalud.xlsx",
        [["HUS347108", "890201", 1, 1], ["HUS364813", "890201", 1, 1]],
    )

    # Ninguna está: no se deja un archivo vacío para subir.
    assert _correr(fb, tmp_path, "HUS356346,HUS365100,HUS369979") == 1

    salida = capsys.readouterr().out
    assert "HUS356346: debería estar en DGReport2025coosalud.xlsx" in salida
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


# --- Lo que encontró la revisión del 09-10-2026 --------------------------------

COLS_REALES = [
    "NIT",
    "FACTURA",
    "CONS_ORDER",
    "SLNSERPRO_SERVICIO",
    "CODIGO_MEDICAMENTO",
    "COD_MED_FACTURA",
    "VR_SERVICIO",
    "SALDO_FACT",
]


def test_a_mano_dos_exports_que_se_solapan_no_duplican_servicios(fb, tmp_path, capsys):
    # El caso real del 09-10: el export del 15-09 y el del 22-09 traen la misma
    # factura; DGH recodificó el insumo FMQ0463 a FMQ3370-1 entre uno y otro.
    # Antes salían los dos renglones y el OBJECIONES cruzó contra el viejo.
    viejo = [
        ["900226715", "HUS548741", 5779788, "FMQ0463", "FMQ0463", "FMQ3370", 244400, 9000000],
        ["900226715", "HUS548741", 5779790, "890201", None, None, 50000, 9000000],
    ]
    nuevo = [
        ["900226715", "HUS548741", 5779788, "FMQ3370-1", "FMQ3370-1", "FMQ3370", 244400, 8000000],
        ["900226715", "HUS548741", 5779790, "890201", None, None, 50000, 8000000],
    ]
    b15 = _base(tmp_path / "15SEP" / "DGReport.xlsx", viejo, COLS_REALES, mtime=1_757_900_000)
    b22 = _base(tmp_path / "Downloads" / "DGReport.xlsx", nuevo, COLS_REALES, mtime=1_758_500_000)
    salida = tmp_path / "salida.xlsx"

    assert fb.main([str(b15), str(b22), "--facturas", "HUS548741", "--salida", str(salida)]) == 0

    filas = _leer(salida)[1:]
    assert [f[3] for f in filas] == ["FMQ3370-1", "890201"]
    origen = _leer(salida, "ORIGEN")
    assert origen[1][5].startswith("DGReport.xlsx del ")
    assert origen[1][6] == "NO: REVISAR"
    assert "vienen DISTINTAS" in capsys.readouterr().out


def test_si_dos_bases_la_traen_igual_no_se_alarma(fb, tmp_path, capsys):
    # Solo cambió el saldo: los servicios son los mismos.
    pc = tmp_path / "PC"
    fila = ["900226715", "HUS548741", 1, "890201", None, None, 50000]
    _base(pc / "Downloads" / "DGReport.xlsx", [fila + [9000]], COLS_REALES, mtime=1_757_900_000)
    _base(pc / "Desktop" / "DGReport.xlsx", [fila + [8000]], COLS_REALES, mtime=1_758_500_000)

    assert _correr(fb, tmp_path, "HUS548741") == 0

    assert _leer(tmp_path / "salida.xlsx", "ORIGEN")[1][6] == "SÍ"
    assert "DISTINTAS" not in capsys.readouterr().out


def test_un_error_de_lectura_se_reintenta_en_la_siguiente_corrida(fb, tmp_path, monkeypatch):
    # Abierta en Excel, OneDrive sin conexión, .xlsb sin pyxlsb: no es para siempre.
    _base(tmp_path / "PC" / "DGReport.xlsx", [["HUS365100", "890201", 1000, 5000]])
    original = fb.leer_base

    def bloqueada(base, objetivo):
        raise PermissionError(13, "El proceso no tiene acceso al archivo")

    monkeypatch.setattr(fb, "leer_base", bloqueada)
    assert _correr(fb, tmp_path, "HUS365100") == 1

    monkeypatch.setattr(fb, "leer_base", original)
    assert _correr(fb, tmp_path, "HUS365100") == 0
    assert _leer(tmp_path / "salida.xlsx")[1:] == [["HUS365100", "890201", 1000, 5000]]


def test_la_memoria_no_olvida_lo_que_esta_vez_no_se_busco(fb, tmp_path, monkeypatch):
    pc = tmp_path / "PC"
    _base(pc / "Downloads" / "DGReport.xlsx", [["HUS365100", "890201", 1000, 5000]])
    _base(pc / "Desktop" / "DGReport.xlsx", [["HUS520760", "890201", 1000, 5000]])
    assert _correr(fb, tmp_path, "HUS365100") == 0

    # Una corrida mirando solo Descargas (o con el disco D: sin conectar).
    memoria = str(tmp_path / "memoria.json")
    fb.main(["--ver-catalogo", "--raiz", str(pc / "Downloads"), "--catalogo", memoria])

    leidas: list[str] = []
    original = fb.leer_base
    monkeypatch.setattr(
        fb, "leer_base", lambda b, o: leidas.append(b.parent.name) or original(b, o)
    )
    fb.main(["--ver-catalogo", "--raiz", str(pc), "--catalogo", memoria])
    assert leidas == []


def test_solo_se_usan_las_bases_de_las_carpetas_revisadas(fb, tmp_path):
    pc = tmp_path / "PC"
    _base(
        pc / "Downloads" / "DGReport.xlsx",
        [["HUS365100", "890201", 1000, 5000]],
        mtime=1_700_000_000,
    )
    _base(pc / "Desktop" / "DGReport.xlsx", [["HUS365100", "903895", 1, 1]], mtime=1_700_500_000)
    assert _correr(fb, tmp_path, "HUS365100") == 0

    codigo = fb.main(
        [
            "--buscar",
            "--raiz",
            str(pc / "Downloads"),
            "--catalogo",
            str(tmp_path / "memoria.json"),
            "--facturas",
            "HUS365100",
            "--salida",
            str(tmp_path / "solo_descargas.xlsx"),
        ]
    )

    assert codigo == 0
    assert _leer(tmp_path / "solo_descargas.xlsx")[1:] == [["HUS365100", "890201", 1000, 5000]]


def test_si_el_archivo_de_salida_esta_abierto_lo_dice_y_no_lo_guarda_en_otro_lado(
    fb, tmp_path, monkeypatch, capsys
):
    _base(tmp_path / "PC" / "DGReport.xlsx", [["HUS365100", "890201", 1000, 5000]])
    monkeypatch.chdir(tmp_path)

    def abierto(self, ruta):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(openpyxl.Workbook, "save", abierto)

    assert _correr(fb, tmp_path, "HUS365100") == 2

    assert "está abierto" in capsys.readouterr().err
    assert not list(tmp_path.glob("*.xlsx"))


def test_las_facturas_de_un_tramo_que_la_base_no_trae_no_salen_como_anuladas(fb, tmp_path, capsys):
    # El caso real: la base salta de HUS364738 a HUS377597 (marzo y abril de
    # 2025). Lo que cae ahí no está anulado: falta bajar ese tramo.
    filas = [[f"HUS{n}", "890201", 1, 1] for n in range(364700, 364740)]
    filas += [[f"HUS{n}", "890201", 1, 1] for n in range(377597, 377640)]
    _base(tmp_path / "PC" / "DGReport.xlsx", filas)

    assert _correr(fb, tmp_path, "HUS364701,HUS365100,HUS369979") == 0

    salida = capsys.readouterr().out
    assert "salta de HUS364739 a HUS377597" in salida
    assert "debería estar" not in salida


def test_una_base_de_otra_entidad_no_cuenta_para_el_diagnostico(fb, tmp_path, capsys):
    pc = tmp_path / "PC"
    coosalud = [["900226715", f"HUS{n}", 1, "890201", None, None, 1, 1] for n in (520760, 520761)]
    otra = [
        ["830003564", f"HUS{n}", 1, "890201", None, None, 1, 1] for n in range(530000, 546000, 10)
    ]
    _base(pc / "Downloads" / "DGReport.xlsx", coosalud, COLS_REALES)
    _base(pc / "Desktop" / "DGReport (4).xlsx", otra, COLS_REALES)

    assert _correr(fb, tmp_path, "HUS520760,HUS545005") == 0

    salida = capsys.readouterr().out
    assert "DGReport (4).xlsx" not in salida.split("NO están en ninguna base")[1]
    assert "cubra de HUS545005 a HUS545005" in salida


def test_lo_que_ninguna_base_cubre_sale_por_tramos(fb, tmp_path, capsys):
    pc = tmp_path / "PC"
    _base(
        pc / "Downloads" / "DGReport.xlsx",
        [[f"HUS{n}", "890201", 1, 1] for n in range(400000, 400050)],
    )

    assert _correr(fb, tmp_path, "HUS400001,HUS300100,HUS560200") == 0

    salida = capsys.readouterr().out
    assert "cubra de HUS300100 a HUS300100" in salida
    assert "cubra de HUS560200 a HUS560200" in salida
    assert "HUS300100 a HUS560200" not in salida


def test_si_una_base_no_se_puede_releer_las_demas_igual_salen(fb, tmp_path, monkeypatch, capsys):
    pc = tmp_path / "PC"
    _base(pc / "Downloads" / "DGReport.xlsx", [["HUS365100", "890201", 1000, 5000]])
    _base(pc / "Desktop" / "DGReport.xlsx", [["HUS520760", "903895", 500, 500]])
    assert _correr(fb, tmp_path, "HUS365100,HUS520760") == 0

    original = fb.leer_base

    def falla_desktop(base, objetivo):
        if base.parent.name == "Desktop":
            raise PermissionError(13, "abierta en Excel")
        return original(base, objetivo)

    monkeypatch.setattr(fb, "leer_base", falla_desktop)
    assert _correr(fb, tmp_path, "HUS365100,HUS520760") == 0

    assert _leer(tmp_path / "salida.xlsx")[1:] == [["HUS365100", "890201", 1000, 5000]]
    assert "no salieron porque su base no se pudo abrir" in capsys.readouterr().out


# ── Desde el motor: --proceso (03-12-2026, CO-32, Parte 3) ──────────────────


def test_con_proceso_baja_la_lista_del_motor_y_le_sube_la_base(fb, tmp_path, monkeypatch):
    """El paquete de COOSALUD pide la base con «Buscar la base en el PC»: el robot baja
    la lista de facturas del motor, busca la base como siempre y se la sube al motor."""
    import http.server
    import threading

    recibido: dict = {}

    class Motor(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):  # silencio
            pass

        def do_GET(self):
            recibido["llave_get"] = self.headers.get("X-Agente-Token")
            recibido["ua"] = self.headers.get("User-Agent", "")
            assert self.path == "/entrada-unica/agente/procesos/5/facturas"
            cuerpo = b"HUS0000560001\r\nHUS0000560002\r\n"
            self.send_response(200)
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)

        def do_POST(self):
            recibido["ruta_post"] = self.path
            recibido["llave_post"] = self.headers.get("X-Agente-Token")
            n = int(self.headers.get("Content-Length", "0"))
            recibido["cuerpo"] = self.rfile.read(n)
            recibido["tipo"] = self.headers.get("Content-Type", "")
            self.send_response(202)
            self.send_header("Content-Length", "2")
            self.end_headers()
            self.wfile.write(b"{}")

    servidor = http.server.HTTPServer(("127.0.0.1", 0), Motor)
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    try:
        _base(
            tmp_path / "PC" / "Downloads" / "DGReport.xlsx",
            [
                ["HUS0000560001", "S1", 1000, 5000],
                ["HUS0000560002", "S3", 2000, 5000],
                ["HUS0000999999", "X9", 10, 10],
            ],
        )
        monkeypatch.setenv("MOTOR_URL", f"http://127.0.0.1:{servidor.server_port}")
        monkeypatch.setenv("AGENTE_LOTES_TOKEN", "llave")
        monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "LOCAL"))
        codigo = fb.main(
            [
                "--buscar",
                "--proceso",
                "5",
                "--raiz",
                str(tmp_path / "PC"),
                "--catalogo",
                str(tmp_path / "memoria.json"),
            ]
        )
    finally:
        servidor.shutdown()
    assert codigo == 0
    assert recibido["llave_get"] == "llave" and recibido["llave_post"] == "llave"
    # Se presenta como navegador: Cloudflare corta a «Python-urllib».
    assert recibido["ua"].startswith("Mozilla/5.0")
    assert recibido["ruta_post"] == "/entrada-unica/agente/procesos/5/base-dgh"
    assert recibido["tipo"].startswith("multipart/form-data; boundary=")
    # Lo que subió es la base recortada a las dos facturas del paquete.
    local = tmp_path / "LOCAL" / "MotorGlosas" / "paquetes" / "proceso 5"
    base = local / "BASE DGH DEL PROCESO 5.xlsx"
    assert base.read_bytes() in recibido["cuerpo"]
    assert [f[0] for f in _leer(base)[1:]] == ["HUS0000560001", "HUS0000560002"]


def test_proceso_va_solo_con_buscar(fb, tmp_path, capsys):
    assert fb.main(["--proceso", "5"]) == 2
    assert fb.main(["--buscar", "--proceso", "5", "--facturas", "HUS1"]) == 2
    assert "--proceso va solo con --buscar" in capsys.readouterr().err


def test_sin_el_agente_no_hay_motor_y_lo_dice(fb, monkeypatch, capsys):
    monkeypatch.delenv("MOTOR_URL", raising=False)
    monkeypatch.delenv("MOTOR_GLOSAS_URL", raising=False)
    monkeypatch.delenv("AGENTE_LOTES_TOKEN", raising=False)
    assert fb.main(["--buscar", "--proceso", "5"]) == 2
    assert "Desde la consola, use --lista" in capsys.readouterr().err
