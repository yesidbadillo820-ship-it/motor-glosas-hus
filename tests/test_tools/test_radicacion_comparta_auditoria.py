"""La fecha en que Comparta recibió y radicó cada factura, según sus propias hojas (auditoría
Guane / Comparta, 17-12-2026).

En el NAS de Comparta hay hojas con «NIT | … IPS | Factura | Fecha Recepción | Fecha
Radicación | Consecutivo de Rad». Yesid, el 17-12-2026: «Sí, haga el cruce». La herramienta
es `tools/auditoria_documental/radicacion_comparta.py`.

Lo que se comprueba aquí, con carpetas inventadas (ninguna factura ni paciente de verdad):
- escoge las hojas de radicación por los títulos de sus columnas, y no las demás;
- vuelve a leer el renglón entero en el archivo: las fechas (como número de Excel o
  escritas), el consecutivo y el NIT, también en un CSV;
- separa los renglones de la Clínica de los de otra IPS con el mismo número, y aparte los
  de una hoja sin NIT;
- de cada glosada dice si Comparta la radicó, cuándo, con qué consecutivo, y si tiene más
  de una fecha;
- con el libro de conciliación, si la hoja ESCANER dice la misma fecha;
- (17-12, con la revisión del cruce de verdad) una columna con casi todas sus fechas el día 1
  del mes es una fecha de corte: va aparte y no cuenta como radicación;
- el resumen para el chat solo trae cifras y cabe en la pantalla (GC-03);
- no escribe en la base ni en los orígenes, y sin el bloque 3 no sigue.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools" / "auditoria_documental"))
import leer_soportes as ls  # noqa: E402
import radicacion_comparta as rad  # noqa: E402
import que_trae_el_origen as qo  # noqa: E402
import relacionar as rl  # noqa: E402

from .test_leer_hojas_auditoria import _libro_como_excel  # noqa: E402
from .test_que_trae_el_origen_auditoria import _con_el_nas, _correr  # noqa: E402
from .test_relacionar_auditoria import _foto  # noqa: E402
from .test_sellos_radicacion_auditoria import _libro as _libro_de_conciliacion  # noqa: E402

openpyxl = pytest.importorskip("openpyxl")

TITULOS = [
    "NIT",
    "NOMBRE IPS",
    "Factura",
    "Fecha Recepción",
    "Fecha Radicación",
    "Consecutivo de Rad",
]
IPS = "IPS INVENTADA PARA LA PRUEBA"


def _radicacion() -> bytes:
    """Como la de Comparta: la 150000 de la Clínica y la misma de otra IPS; la 183132 dos
    veces, una con las fechas escritas y otra con fechas de Excel; la 139700; y una factura
    que no es reclamada, y otra vez la 139700 sin NIT en el renglón. La hoja ESTADOS no trae fechas: no es de radicación.

    En la carpeta ya está el Excel de Comparta de las pruebas del bloque 3, con su hoja
    RADICACION: «NIT | No. FACTURA | FECHA RADICACION | VALOR | ESTADO», con la 150000, la
    CGU183132 y la 139700 radicadas el 24/09/2021. También es una hoja de radicación."""
    return _libro_como_excel(
        {
            "RADICADAS": [
                TITULOS,
                [804006936, IPS, 150000, dt.date(2021, 9, 20), dt.date(2021, 9, 24), 1001],
                [900111222, "OTRA IPS", 150000, dt.date(2020, 1, 2), dt.date(2020, 1, 5), 1002],
                ["804.006.936-1", IPS, "CGU183132", "09/07/2020", "15/07/2020", "R-1003"],
                [8040069361, IPS, 183132, dt.date(2020, 7, 9), dt.date(2020, 8, 1), 1004],
                [804006936, IPS, 139700, dt.date(2019, 5, 1), dt.date(2019, 5, 3), 1005],
                [804006936, IPS, 777777, dt.date(2019, 5, 1), dt.date(2019, 5, 3), 1006],
                # Sin NIT en el renglón: puede ser de otra IPS, no cuenta para la Clínica.
                [None, IPS, 139700, dt.date(2019, 5, 1), dt.date(2019, 5, 4), 1008],
            ],
            "ESTADOS": [["NIT", "Factura", "ESTADO"], [804006936, 150000, "PAGADA"]],
        }
    )


def _sin_nit() -> bytes:
    """La 139632 solo está aquí, en una hoja sin NIT."""
    return _libro_como_excel(
        {"Hoja1": [["No. FACTURA", "FECHA RADICACION"], [139632, dt.date(2020, 3, 10)]]}
    )


# La 150000 otra vez, con otra fecha de radicación y otro consecutivo.
_CSV = (
    b"NIT;FACTURA;FECHA RECEPCION;FECHA RADICACION;CONSECUTIVO\r\n"
    b"804006936;150000;20/09/2021;30/09/2021;1007\r\n"
)


def _zip(archivos: dict[str, bytes]) -> bytes:
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w") as z:
        for nombre, datos in archivos.items():
            z.writestr(nombre, datos)
    return salida.getvalue()


def _informe_de_corte() -> bytes:
    """Como las 3 hojas de Comparta que mostró la revisión del 17-12: la columna «FECHA
    RADICA» trae el día 1 del mes en todos sus renglones (el mes del informe). La 150000 dos
    veces, la 139632 (que no está en otra hoja con el NIT de la Clínica), la 139700 y la
    CGU183132. La hoja POCAS trae el día 1 en solo dos renglones: con tan pocos no se
    decide, y cuentan como radicación. En la hoja RECIBIDAS_MES el corte está en la fecha de
    recepción, y la de radicación es de verdad."""
    return _libro_como_excel(
        {
            "CORTE": [
                ["NIT", "Factura", "FECHA RADICA"],
                [804006936, 150000, dt.date(2020, 1, 1)],
                [804006936, 150000, dt.date(2019, 12, 1)],
                [804006936, 139632, dt.date(2020, 1, 1)],
                [804006936, 139700, dt.date(2020, 1, 1)],
                [804006936, "CGU183132", dt.date(2019, 12, 1)],
            ],
            "POCAS": [
                ["NIT", "Factura", "FECHA RADICACION"],
                [804006936, 139700, dt.date(2019, 11, 1)],
                [804006936, "CGU183132", dt.date(2019, 11, 1)],
            ],
            "RECIBIDAS_MES": [
                ["NIT", "Factura", "FECHA RECEPCION", "FECHA RADICACION"],
                [804006936, 150000, dt.date(2021, 9, 1), dt.date(2021, 9, 24)],
                [804006936, 139632, dt.date(2021, 9, 1), None],
                [804006936, 139700, dt.date(2019, 5, 1), dt.date(2019, 5, 3)],
                [804006936, "CGU183132", dt.date(2020, 7, 1), dt.date(2020, 7, 15)],
                [804006936, 150000, dt.date(2021, 9, 1), dt.date(2021, 9, 30)],
            ],
        }
    )


def _con_la_radicacion(tmp_path: Path, mas: dict[str, bytes] | None = None) -> tuple[Path, Path]:
    """La carpeta inventada del NAS con las hojas de radicación, pasada por las etapas 1, 2
    y 5 y por el bloque 3 (QUE_TRAE_EL_ORIGEN). Con `mas`, otros archivos en el NAS."""
    destino, tessdata, nas = _con_el_nas(
        tmp_path,
        {
            "RADICACION_IPS_2021.xlsx": _radicacion(),
            "RADICADAS_SIN_NIT.xlsx": _sin_nit(),
            "radicacion_2021.zip": _zip({"radicacion_2021.csv": _CSV}),
            **(mas or {}),
        },
    )
    assert _correr(destino, tessdata, "--demas") == 0
    assert qo.main(["--destino", str(destino), "--procesos", "1", "--sin-excel"]) == 0
    return destino, nas


def _radicacion_de(destino: Path, *mas: str) -> tuple[str, dict[str, list[dict]]]:
    assert rad.main(["--destino", str(destino), *mas]) == 0
    r = sorted((destino / "00_CONTROL_Y_BITACORA").glob("RESUMEN_PARA_EL_CHAT_RADICACION_*.txt"))
    texto = r[-1].read_text(encoding="utf-8")
    excel = sorted((destino / rl.CARPETA_SALIDA).glob("RADICACION_DE_COMPARTA_*.xlsx"))
    wb = openpyxl.load_workbook(excel[-1], read_only=True)
    hojas = {}
    for ws in wb.worksheets:
        if ws.title == "Resumen":
            continue
        filas = list(ws.iter_rows(values_only=True))
        hojas[ws.title] = [dict(zip(filas[0], f)) for f in filas[1:]]
    wb.close()
    return texto, hojas


def _de(hojas: dict, hoja: str, factura: str) -> dict:
    return next(f for f in hojas[hoja] if str(f["factura"]) == factura)


@pytest.fixture
def ocr(monkeypatch):
    """El OCR de mentira de las pruebas de la lectura."""

    def falso(pagina, tessdata, dpi=300):
        return json.loads(pagina.parent.metadata.get("keywords") or "{}").get(
            str(pagina.number + 1), ""
        )

    monkeypatch.setattr(ls, "ocr_de_la_pagina", falso)


@pytest.fixture
def radicado(tmp_path, ocr):
    return _con_la_radicacion(tmp_path)


def test_dice_cuando_radico_comparta_cada_glosada(radicado):
    destino, _nas = radicado
    _texto, hojas = _radicacion_de(destino)
    g = _de(hojas, "Glosadas", "150000")
    assert g["lo que dicen las hojas de radicación"] == rad.RADICADA
    assert g["radicación de Comparta (la primera)"] == "24/09/2021"
    assert g["otras fechas de radicación"] == "30/09/2021"
    assert g["recepción de Comparta (la primera)"] == "20/09/2021"
    assert g["otras fechas de recepción"] in (None, "")
    assert g["consecutivo de radicación"] == "1001 · 1007"
    # En el Excel de Comparta, en el de radicación y en el CSV.
    assert (g["renglones de la Clínica"], g["en cuántos archivos distintos"]) == (3, 3)
    assert g["renglones con el NIT de otra IPS"] == 1
    assert g["grupo (sin este origen)"].startswith("D.")
    # La 139632 solo está en una hoja sin NIT: puede ser de otra IPS con el mismo número.
    p = _de(hojas, "Glosadas", "139632")
    assert p["lo que dicen las hojas de radicación"] == rad.SOLO_SIN_NIT
    assert p["radicación de Comparta (la primera)"] in (None, "")
    assert p["renglones sin NIT o sin volver a leer"] == 1
    assert p["grupo (sin este origen)"].startswith("A.")
    assert "RADICADAS_SIN_NIT.xlsx › Hoja1 › renglón 2" in p["dónde (hasta 3)"]
    assert p["lo que dice el renglón (el primero)"] == (
        "No. FACTURA: 139632 | FECHA RADICACION: 10/03/2020"
    )


def test_las_reclamadas_sin_la_81(radicado):
    destino, _nas = radicado
    _texto, hojas = _radicacion_de(destino)
    assert {str(f["factura"]) for f in hojas["Glosadas"]} == {"139632", "150000"}
    sin = {str(f["factura"]): f for f in hojas["Sin_la_81"]}
    # La 183132: escrita (09/07 y 15/07/2020), con fechas de Excel (01/08/2020) y en el
    # Excel de Comparta (24/09/2021).
    c = sin["CGU-183132"]
    assert c["lo que dicen las hojas de radicación"] == rad.RADICADA
    assert c["radicación de Comparta (la primera)"] == "15/07/2020"
    assert c["otras fechas de radicación"] == "01/08/2020 · 24/09/2021"
    assert c["recepción de Comparta (la primera)"] == "09/07/2020"
    assert c["consecutivo de radicación"] == "1004 · R-1003"
    assert "› RADICADAS › renglón 4" in c["dónde (hasta 3)"]
    assert "FECHA RADICACION: 24/09/2021" in c["lo que dice el renglón (el primero)"]
    assert sin["139700"]["radicación de Comparta (la primera)"] == "03/05/2019"
    assert sin["139700"]["otras fechas de radicación"] == "24/09/2021"
    assert sin["139700"]["renglones sin NIT o sin volver a leer"] == 1


def test_los_renglones_y_las_hojas_de_radicacion(radicado):
    destino, _nas = radicado
    _texto, hojas = _radicacion_de(destino)
    otra = [r for r in hojas["Renglones"] if r["de quién es el renglón"] == rad.DE_OTRA_IPS]
    assert [(str(r["factura reclamada"]), r["NIT en la hoja"]) for r in otra] == [
        ("150000", "900111222")
    ]
    assert otra[0]["fecha de radicación"] == "05/01/2020"
    escritas = [
        r for r in hojas["Renglones"] if r["lo que dice la celda de radicación"] == "15/07/2020"
    ]
    assert escritas and escritas[0]["NIT en la hoja"] == "804.006.936-1"
    assert escritas[0]["de quién es el renglón"] == rad.DE_LA_CLINICA
    assert escritas[0]["fecha de radicación"] == "15/07/2020"
    # La 777777 no es reclamada, y la 139632 que va en la columna VALOR no es la factura.
    numeros = [str(r["factura reclamada"]) for r in hojas["Renglones"]]
    assert "777777" not in numeros
    assert numeros.count("139632") == 1
    por_hoja = {(h["archivo"], h["hoja"]): h for h in hojas["Hojas_de_radicacion"]}
    assert set(por_hoja) == {
        ("121101ESSCOMPARTASALUDSubs.xlsx", "RADICACION"),
        ("RADICACION_IPS_2021.xlsx", "RADICADAS"),
        ("RADICADAS_SIN_NIT.xlsx", "Hoja1"),
        ("radicacion_2021.zip → radicacion_2021.csv", "(texto)"),
    }, "la hoja ESTADOS no trae fechas: no es de radicación"
    h = por_hoja[("RADICACION_IPS_2021.xlsx", "RADICADAS")]
    assert h["columna de la factura"] == "Factura (C)"
    assert h["columna de la fecha de radicación"] == "Fecha Radicación (E)"
    assert h["columna de la fecha de recepción"] == "Fecha Recepción (D)"
    assert h["columna del consecutivo"] == "Consecutivo de Rad (F)"
    assert h["columna del NIT"] == "NIT (A)"
    assert (h["de la Clínica"], h["de otra IPS"], h["sin NIT"]) == (4, 1, 1)
    assert h["cómo van las fechas"] == "día primero"
    b = por_hoja[("121101ESSCOMPARTASALUDSubs.xlsx", "RADICACION")]
    assert (b["columna de la factura"], b["columna de la fecha de recepción"]) == (
        "No. FACTURA (B)",
        None,
    )
    assert (b["de la Clínica"], b["cómo van las fechas"]) == (3, "número de serie de Excel")
    assert por_hoja[("RADICADAS_SIN_NIT.xlsx", "Hoja1")]["columna del NIT"] in (None, "")
    assert por_hoja[("radicacion_2021.zip → radicacion_2021.csv", "(texto)")]["de la Clínica"] == 1
    fechas = {
        f["fecha de radicación de Comparta (la primera de cada factura)"]: f
        for f in hojas["Por_fecha"]
    }
    assert set(fechas) == {"24/09/2021", "15/07/2020", "03/05/2019"}
    assert (fechas["24/09/2021"]["reclamadas"], fechas["24/09/2021"]["glosadas (8.1)"]) == (1, 1)


def test_el_resumen_trae_las_cifras_sin_nombres_y_cabe_en_la_pantalla(radicado):
    destino, _nas = radicado
    texto, _hojas = _radicacion_de(destino)
    lineas = texto.splitlines()
    assert "  hojas: 4, en 4 archivos distintos · renglones: 17" in lineas
    assert "    de la Clínica (NIT 804006936): 8 · de otra IPS: 1 · sin NIT: 2" in lineas
    fila = next(x for x in lineas if x.startswith(f"  {rad.RADICADA} "))
    assert fila.split()[-2:] == ["1", "$30.000"]
    fila = next(x for x in lineas if x.startswith(f"  {rad.SOLO_SIN_NIT} "))
    assert fila.split()[-2:] == ["1", "$51.500"]
    grupos = {x[2:38].strip(): x.split()[-4:] for x in lineas if x.startswith(("  A. ", "  D. "))}
    assert grupos == {
        "A. con soportes de la atención": ["1", "0", "$0", "0"],
        "D. sin PDF con su número": ["1", "1", "$30.000", "0"],
    }
    assert "  la primera radicación: 24/09/2021 · la última: 24/09/2021" in lineas
    assert "  por año: 2021: 1" in lineas
    assert "  con más de una fecha de radicación: 1 · con más de un consecutivo: 1" in lineas
    assert "  de la recepción a la radicación: de 1 a 30 días: 1" in lineas
    assert "  2 reclamadas: radicada por Comparta: 2" in lineas
    assert (
        "  No se dio el libro de conciliación: para compararlas, se corre con --conciliacion."
        in lineas
    )
    for prohibido in (
        "139632",
        "150000",
        "183132",
        "777777",
        "INVENTADA",
        "COMPARTASALUD",
        ".xlsx",
        ".csv",
        "1001",
    ):
        assert prohibido not in texto, prohibido
    assert [x for x in lineas if len(x) > 98 and not x.startswith("ORIGEN 3: ")] == []


def test_con_la_hoja_escaner_de_la_clinica(radicado, tmp_path):
    destino, _nas = radicado
    libro = _libro_de_conciliacion(
        tmp_path / "CONCILIACION GUANE.xlsx",
        [
            (150000, dt.datetime(2021, 9, 20), ""),  # el día de la recepción de Comparta
            ("CGU183132", "15/07/2020", "DEVOLUCION"),  # una de sus tres radicaciones
            (139700, "NO REPORTA", ""),
            ("CGU139632", "10/03/2020", ""),
        ],
    )
    texto, hojas = _radicacion_de(destino, "--conciliacion", str(libro))
    g = _de(hojas, "Glosadas", "150000")
    assert g["fecha de la hoja ESCANER (Clínica)"] == "20/09/2021"
    assert g["ESCANER frente a la recepción"] == rad.LA_MISMA
    assert g["ESCANER frente a la radicación"] == "4 días después"
    # La 139632 solo está sin NIT: no hay fecha de Comparta con qué compararla.
    p = _de(hojas, "Glosadas", "139632")
    assert p["ESCANER frente a la radicación"] == rad.SIN_COMPARTA
    sin = {str(f["factura"]): f for f in hojas["Sin_la_81"]}
    assert sin["CGU-183132"]["ESCANER frente a la radicación"] == rad.LA_MISMA
    assert sin["CGU-183132"]["ESCANER frente a la recepción"] == "6 días antes"
    assert sin["139700"]["ESCANER frente a la radicación"] == rad.SIN_FECHA_ESC
    lineas = texto.splitlines()
    i = lineas.index("4. FRENTE A LA HOJA ESCANER DE LA CLÍNICA")
    tabla = {x[2:42].strip(): x.split()[-2:] for x in lineas[i + 2 : i + 7]}
    assert tabla == {
        rad.LA_MISMA: ["1", "0"],
        rad.OTRA_FECHA: ["0", "1"],
        rad.SIN_FECHA_ESC: ["0", "0"],
        rad.NO_ESTA: ["0", "0"],
        rad.SIN_COMPARTA: ["1", "1"],
    }
    assert "  de las glosadas con otra fecha de radicación, a 3 días o menos: 0" in lineas
    assert "PACIENTE" not in texto


def test_no_escribe_en_la_base_ni_en_los_origenes(radicado):
    destino, nas = radicado
    base = destino / "14_BASE_DE_DATOS" / "auditoria.db"
    antes = hashlib.sha256(base.read_bytes()).hexdigest()
    originales = _foto(nas)
    _radicacion_de(destino)
    assert hashlib.sha256(base.read_bytes()).hexdigest() == antes
    assert _foto(nas) == originales


def test_lo_que_falta_leer_y_el_archivo_que_ya_no_se_deja_leer_se_dicen(radicado):
    destino, nas = radicado
    # El bloque 3 sin terminar: se quita lo anotado del CSV.
    guardadas = destino / "14_BASE_DE_DATOS" / qo.LEIDAS
    lineas = guardadas.read_text(encoding="utf-8").splitlines()
    sin_el_csv = [x for x in lineas if "CONSECUTIVO" not in x]
    assert len(sin_el_csv) == len(lineas) - 1
    guardadas.write_text("\n".join(sin_el_csv) + "\n", encoding="utf-8")
    # Y el Excel de radicación ya no se deja abrir.
    (nas / "RADICACION_IPS_2021.xlsx").write_bytes(b"ya no es un Excel")
    texto, hojas = _radicacion_de(destino)
    lineas = texto.splitlines()
    assert (
        "  OJO: faltan 1 hojas de cálculo por leer en QUE_TRAE_EL_ORIGEN: las cifras pueden subir."
        in lineas
    )
    assert "  archivos que no se dejaron leer otra vez: 1" in lineas
    assert (
        "    de la Clínica (NIT 804006936): 3 · de otra IPS: 0 · sin NIT: 1"
        " · no se volvieron a leer: 6"
    ) in lineas
    # La 150000 queda con lo del Excel de Comparta, y lo que no se pudo leer va aparte.
    g = _de(hojas, "Glosadas", "150000")
    assert g["lo que dicen las hojas de radicación"] == rad.RADICADA
    assert g["otras fechas de radicación"] in (None, "")
    assert g["renglones sin NIT o sin volver a leer"] == 2
    h = next(h for h in hojas["Hojas_de_radicacion"] if h["hoja"] == "RADICADAS")
    assert h["nota"].startswith("no se pudo leer otra vez: ")
    no_leidos = [r for r in hojas["Renglones"] if r["de quién es el renglón"] == rad.NO_LEIDO]
    assert len(no_leidos) == 6
    assert no_leidos[0]["lo que dice el renglón"].startswith("no se pudo leer el archivo: ")


def test_lo_de_adentro_de_un_zip_se_lee_igual_por_partes(radicado, monkeypatch):
    """En el PC, lo de adentro de un ZIP que pasa de 512 MB se lee por partes, sin cargarlo
    entero en la memoria. Da lo mismo que en memoria."""
    destino, _nas = radicado
    _texto, en_memoria = _radicacion_de(destino)
    monkeypatch.setattr(rad.rc, "TOPE_EN_MEMORIA", 0)
    _texto, por_partes = _radicacion_de(destino)
    assert por_partes["Glosadas"] == en_memoria["Glosadas"]
    assert _de(por_partes, "Glosadas", "150000")["otras fechas de radicación"] == "30/09/2021"


def test_sin_el_bloque_3_no_sigue(radicado, capsys):
    destino, _nas = radicado
    (destino / "14_BASE_DE_DATOS" / qo.LEIDAS).unlink()
    assert rad.main(["--destino", str(destino)]) == 2
    assert "falta el bloque 3 (QUE_TRAE_EL_ORIGEN_AUDITORIA)" in capsys.readouterr().out


# ═══════════════════════════════════════════════════════════════════════
#  Las piezas
# ═══════════════════════════════════════════════════════════════════════


@pytest.mark.parametrize(
    "titulo, clase",
    [
        ("Fecha Radicación", rad.RADICACION),
        ("FECHA DE RADICACION", rad.RADICACION),
        ("Fec. Radicado", rad.RADICACION),
        ("Fecha Recepción", rad.RECEPCION),
        ("FECHA RECIBIDO", rad.RECEPCION),
        ("Fecha Factura", None),
        ("Fecha de corte", None),
        ("Consecutivo de Rad", rad.CONSECUTIVO),
        ("No. Radicado", rad.CONSECUTIVO),
        ("Numero de Radicacion", rad.CONSECUTIVO),
        ("NIT", rad.NIT),
        ("Nit IPS", rad.NIT),
        ("NIT EPS", None),
        ("Factura", rad.FACTURA),
        ("No. FACTURA", rad.FACTURA),
        ("Valor Factura", None),
        ("Saldo factura", None),
        ("Nombre IPS", None),
        ("", None),
        (None, None),
    ],
)
def test_la_clase_de_cada_titulo(titulo, clase):
    assert rad.clase_del_titulo(titulo) == clase


def test_una_hoja_sin_fecha_o_sin_factura_no_es_de_radicacion():
    con = {"titulos": TITULOS, "columnas": {"2": {"clase": "de facturas", "distintas": 3}}}
    assert rad.columnas_de_radicacion(con) == {
        rad.FACTURA: 2,
        rad.RADICACION: 4,
        rad.RECEPCION: 3,
        rad.CONSECUTIVO: 5,
        rad.NIT: 0,
    }
    assert rad.columnas_de_radicacion({"titulos": ["NIT", "Factura", "ESTADO"]}) is None
    assert rad.columnas_de_radicacion({"titulos": ["NIT", "Fecha Radicación"]}) is None
    # Con solo la fecha de recepción también es de radicación.
    solo_recepcion = rad.columnas_de_radicacion({"titulos": ["Factura", "Fecha Recepción"]})
    assert (solo_recepcion[rad.RECEPCION], solo_recepcion[rad.RADICACION]) == (1, None)
    # Sin título de factura, la columna «de facturas» que vio el bloque 3.
    sin_titulo = {
        "titulos": ["Numero", "Fecha Radicación"],
        "columnas": {"0": {"clase": "de facturas", "distintas": 5}},
    }
    assert rad.columnas_de_radicacion(sin_titulo)[rad.FACTURA] == 0


@pytest.mark.parametrize(
    "valor, dia_primero, fecha",
    [
        ("44463", True, dt.date(2021, 9, 24)),
        ("44463.75", True, dt.date(2021, 9, 24)),  # con la hora
        ("24/09/2021", True, dt.date(2021, 9, 24)),
        ("24-09-21", True, dt.date(2021, 9, 24)),
        ("09/24/2021", False, dt.date(2021, 9, 24)),
        ("03/05/2019", True, dt.date(2019, 5, 3)),
        ("03/05/2019", False, dt.date(2019, 3, 5)),
        ("2021-09-24T00:00:00", True, dt.date(2021, 9, 24)),
        ("24-SEP-2021", True, dt.date(2021, 9, 24)),
        ("24 de septiembre de 2021", True, dt.date(2021, 9, 24)),
        ("24/09/2021 10:30:00", True, dt.date(2021, 9, 24)),
        ("12345", True, None),  # 1933: no es una fecha de radicación
        ("31/02/2021", True, None),
        ("NO REPORTA", True, None),
        ("", True, None),
        (None, True, None),
    ],
)
def test_la_fecha_de_una_celda(valor, dia_primero, fecha):
    assert rad.fecha_de_celda(valor, dia_primero) == fecha


def test_el_orden_de_las_fechas_lo_dice_la_columna_entera():
    assert rad.dia_primero(["03/05/2019", "24/09/2021"]) is True
    assert rad.dia_primero(["05/03/2019", "09/24/2021"]) is False
    assert rad.dia_primero(["03/05/2019"]) is True  # sin cómo saberlo, como se escribe aquí
    assert rad.dia_primero(["44463", ""]) is True


@pytest.mark.parametrize(
    "valor, es",
    [
        ("804006936", True),
        ("8040069361", True),
        ("804.006.936-1", True),
        ("8.04006936E8", True),
        ("804006936.0", True),
        ("900111222", False),
        ("80400693", False),
        ("80400693612", False),
        ("", None),
        (None, None),
    ],
)
def test_el_nit_de_la_clinica(valor, es):
    assert rad.es_de_la_clinica(valor, "804006936") is es


def test_los_renglones_de_un_texto_se_cuentan_como_en_el_bloque_3():
    datos = b"NIT;FACTURA;FECHA RADICACION\r\n804006936;150000;24/09/2021\r\n900;139632;01/01/2020"
    assert rad.renglones_del_texto(io.BytesIO(datos), {2, 3}) == {
        2: {0: "804006936", 1: "150000", 2: "24/09/2021"},
        3: {0: "900", 1: "139632", 2: "01/01/2020"},
    }
    assert rad.renglones_del_texto(io.BytesIO(datos), {9}) == {}


def test_un_renglon_sin_su_numero_se_toma_de_su_primera_celda():
    libro = io.BytesIO(_libro_como_excel({"H": [["Factura", "Fecha Radicación"], [150000, "x"]]}))
    with zipfile.ZipFile(libro) as z:
        partes = {n: z.read(n) for n in z.namelist()}
    hoja = next(n for n in partes if n.startswith("xl/worksheets/"))
    partes[hoja] = partes[hoja].replace(b'<row r="2" ', b"<row ")
    sin_numero = io.BytesIO()
    with zipfile.ZipFile(sin_numero, "w") as z:
        for n, d in partes.items():
            z.writestr(n, d)
    assert rad.renglones_del_libro(sin_numero, {"H": {2}}) == {"H": {2: {0: "150000", 1: "x"}}}


def test_frente_al_escaner():
    rec = [dt.date(2021, 9, 20)]
    con = [(dt.date(2021, 9, 20), "con fecha", "", "")]
    assert rad.frente_al_escaner(rec, con)["estado"] == rad.LA_MISMA
    c = rad.frente_al_escaner([dt.date(2021, 9, 24), dt.date(2021, 10, 30)], con)
    assert (c["estado"], c["dias"], rad._dias(c)) == (rad.OTRA_FECHA, 4, "4 días después")
    assert rad.frente_al_escaner(rec, None)["estado"] == rad.NO_ESTA
    assert rad.frente_al_escaner(rec, [(None, "NO REPORTA", "", "")])["estado"] == rad.SIN_FECHA_ESC
    assert rad.frente_al_escaner([], con)["estado"] == rad.SIN_COMPARTA


def test_lo_leido_solo_cuenta_con_la_misma_lista_y_la_misma_version(tmp_path):
    """Lo que el bloque 3 anotó con otra lista de facturas o con otro lector de hojas no se
    toma: QUE_TRAE_EL_ORIGEN lo vuelve a leer."""
    hoja = {"hoja": "H", "renglones": 3, "titulos": ["Factura", "Fecha Radicación"], "columnas": {}}
    bueno = {
        "clave": "a",
        "lista": "L",
        "version": rad.lh.VERSION,
        "hojas": [hoja],
        "hallados": [["150000", "H", 2, 0, "150000", ""], ["139632", "H", 3, 1, "x", ""]],
        "de_mas": 0,
    }
    otra_version = {**bueno, "clave": "b", "version": "vieja"}
    otra_lista = {**bueno, "clave": "c", "lista": "OTRA"}
    sin_radicacion = {**bueno, "clave": "d", "hojas": [{**hoja, "titulos": ["Factura"]}]}
    ruta = tmp_path / "leidas.jsonl"
    ruta.write_text(
        "\n".join(json.dumps(x) for x in (bueno, otra_version, otra_lista, sin_radicacion))
        + '\n{"clave": "cortado por un Ctrl+C\n',
        encoding="utf-8",
    )
    hojas, leidas = rad.leidas_de_radicacion(ruta, "L")
    assert leidas == {"a", "d"}
    assert list(hojas) == ["a"]
    # Solo el renglón con la factura en la columna de la factura.
    assert hojas["a"][0]["pedidos"] == {2: {"150000"}}
    assert rad.leidas_de_radicacion(tmp_path / "no_esta.jsonl", "L") == ({}, set())


def test_un_numero_de_excel_va_sin_decimales():
    assert rad._texto_de_celda("n", b"1001.0", {}) == "1001"
    assert rad._texto_de_celda("n", b"44463.75", {}) == "44463.75"  # una fecha con hora
    assert rad._texto_de_celda("s", b"0", {0: "CGU183132"}) == "CGU183132"
    assert rad._texto_de_celda("t", b"A &amp; B", {}) == "A & B"


# ═══════════════════════════════════════════════════════════════════════
#  Las fechas de corte (17-12-2026)
# ═══════════════════════════════════════════════════════════════════════


def test_una_columna_de_fechas_de_corte_no_cuenta_como_radicacion(tmp_path, ocr):
    """La revisión del cruce de verdad (17-12) mostró 92 glosadas con una primera
    «radicación» el día 1 del mes, de 3 hojas con «FECHA RADICA», y la hoja ESCANER con su
    otra fecha en 90. Esa columna es la fecha de corte de un informe: va aparte."""
    destino, _nas = _con_la_radicacion(tmp_path, {"INFORME_CORTE.xlsx": _informe_de_corte()})
    texto, hojas = _radicacion_de(destino)
    g = _de(hojas, "Glosadas", "150000")
    assert g["lo que dicen las hojas de radicación"] == rad.RADICADA
    assert g["radicación de Comparta (la primera)"] == "24/09/2021", "no el 01/12/2019"
    assert g["otras fechas de radicación"] == "30/09/2021"
    # La recepción del 01/09/2021 es de una columna de corte: no es su recepción.
    assert g["recepción de Comparta (la primera)"] == "20/09/2021"
    assert g["otras fechas de recepción"] in (None, "")
    corte = "fecha de corte de un informe (día 1 del mes; no es la radicación)"
    assert g[corte] == "01/12/2019 · 01/01/2020 · 01/09/2021"
    # La 139632 solo tenía un renglón sin NIT; ahora tiene uno de la Clínica, pero solo con
    # la fecha de corte: no es «radicada».
    p = _de(hojas, "Glosadas", "139632")
    assert p["lo que dicen las hojas de radicación"] == rad.SOLO_CORTE
    assert p["radicación de Comparta (la primera)"] in (None, "")
    assert p[corte] == "01/01/2020 · 01/09/2021"
    # En la hoja POCAS el día 1 sale solo dos veces: no se decide, y cuenta como radicación.
    sin = {str(f["factura"]): f for f in hojas["Sin_la_81"]}
    assert "01/11/2019" in sin["139700"]["otras fechas de radicación"]
    assert sin["139700"][corte] == "01/05/2019 · 01/01/2020"
    h = {x["hoja"]: x for x in hojas["Hojas_de_radicacion"]}
    assert h["CORTE"]["fecha de corte (día 1 del mes), no la del día"] == rad.RADICACION
    assert h["RECIBIDAS_MES"]["fecha de corte (día 1 del mes), no la del día"] == rad.RECEPCION
    assert h["POCAS"]["fecha de corte (día 1 del mes), no la del día"] in (None, "")
    del_informe = [
        r
        for r in hojas["Renglones"]
        if r["archivo"] == "INFORME_CORTE.xlsx" and r["hoja"] == "CORTE"
    ]
    assert len(del_informe) == 5
    assert all(r["fecha de radicación"] in (None, "") for r in del_informe)
    assert {r["fecha de corte (día 1 del mes; no es la radicación)"] for r in del_informe} == {
        "01/01/2020",
        "01/12/2019",
    }
    lineas = texto.splitlines()
    assert (
        "  fecha de corte (día 1 del mes), no la del día: la radicación en 1 hoja · la recepción"
        " en 1 hoja"
    ) in lineas
    assert "  con una fecha de corte además (no cuenta como radicación): 1" in lineas
    assert "  por año: 2021: 1" in lineas, "las fechas de corte no cuentan en los años"
    fila = next(x for x in lineas if x.startswith(f"  {rad.SOLO_CORTE}"))
    assert fila.split()[-2:] == ["1", "$51.500"]
    assert [x for x in lineas if len(x) > 98 and not x.startswith("ORIGEN 3: ")] == []


def test_una_fecha_de_corte():
    d = dt.date
    assert rad.es_fecha_de_corte([d(2020, 1, 1)] * 5)
    assert not rad.es_fecha_de_corte([d(2020, 1, 1)] * 4), "con tan pocas no se decide"
    assert rad.es_fecha_de_corte([d(2020, 1, 1)] * 4 + [d(2020, 1, 15)]), "el 80 %"
    assert not rad.es_fecha_de_corte([d(2020, 1, 1)] * 3 + [d(2020, 1, 15), d(2020, 2, 3)])
    assert not rad.es_fecha_de_corte([d(2020, 1, n) for n in range(2, 12)])
    assert not rad.es_fecha_de_corte([])


def test_lo_que_dicen_las_hojas_con_una_fecha_de_corte():
    d = dt.date(2020, 1, 1)

    def de(**fechas):
        renglon = {"radicacion": None, "recepcion": None, "corte": None, **fechas}
        return {"clinica": [renglon], "sin_nit": [], "otra": []}

    assert rad.estado_de(de(corte=d)) == rad.SOLO_CORTE
    assert rad.estado_de(de(corte=d, recepcion=d)) == rad.SOLO_RECIBIDA
    assert rad.estado_de(de(corte=d, radicacion=d)) == rad.RADICADA
    assert rad.estado_de(de()) == rad.SIN_FECHA
