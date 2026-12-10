"""Las facturas con la glosa 8.1, con y sin soportes (auditoría Guane / Comparta, 20-11-2026).

Lo pidió Yesid: «yo solo necesito las que me glosaron y de esas cuales tienen y cuales no
para buscarlas». La herramienta es `tools/auditoria_documental/glosadas_soportes.py`, y
corre sobre la base de las etapas 1, 2 y 5.

Lo que se comprueba aquí, con carpetas inventadas (ninguna factura ni paciente de
verdad):
- cada glosada cae en su grupo: A con soportes de la atención, B solo papeles
  administrativos, C solo la factura y D sin PDF;
- las facturas sin la 8.1 no entran;
- a las que no tienen PDF en la descarga de la acreencia se les suma lo que halló la
  búsqueda de las pendientes, con sus mismas reglas;
- sin la etapa 5 no sigue;
- el resumen para el chat trae la plata de cada grupo, solo cifras, y cabe en la pantalla
  del PC (GC-03);
- (09-12) el PDF del archivo de facturación de la Clínica, con solo el número de la
  factura por nombre, se dice aparte, con lo que trae y su plata, sin cambiar el grupo
  (GC-07).
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools" / "auditoria_documental"))
import glosadas_soportes as gs  # noqa: E402
import leer_soportes as ls  # noqa: E402

from .test_leer_soportes_auditoria import (  # noqa: E402
    _AFILIACION,
    _EPICRISIS,
    _FACTURA_139632,
    _FACTURA_150000,
    _LISTADO,
    _PDF_139632,
    _SIN_CLASE,
    _armar,
    _correr,
    _pdf_de_paginas,
    pr,
    rc,
)
from .test_relacionar_auditoria import _PACIENTE, _zip  # noqa: E402

openpyxl = pytest.importorskip("openpyxl")

_ACREENCIA = "¿el PDF está en la descarga de la acreencia?"
_BUSQUEDA = "lo que halló la búsqueda de las pendientes"
_QUE_TRAE = "qué trae y en qué página del PDF (preliminar)"


@pytest.fixture
def ocr(monkeypatch):
    """El OCR de mentira de las pruebas de la lectura: devuelve lo que la página escaneada
    «dice» en los datos del PDF."""

    def falso(pagina, tessdata, dpi=300):
        return json.loads(pagina.parent.metadata.get("keywords") or "{}").get(
            str(pagina.number + 1), ""
        )

    monkeypatch.setattr(ls, "ocr_de_la_pagina", falso)


def _glosadas(destino: Path) -> tuple[str, dict[str, list[dict]]]:
    """Corre la herramienta y devuelve (el resumen para el chat, las hojas del Excel)."""
    assert gs.main(["--destino", str(destino)]) == 0
    r = sorted((destino / "00_CONTROL_Y_BITACORA").glob("RESUMEN_PARA_EL_CHAT_GLOSADAS_*.txt"))
    texto = r[-1].read_text(encoding="utf-8")
    excel = sorted(
        (destino / "08_CRUCE_DEMANDA_FACTURAS_SOPORTES").glob("GLOSADAS_CON_Y_SIN_SOPORTES_*.xlsx")
    )
    wb = openpyxl.load_workbook(excel[-1], read_only=True)
    hojas = {}
    for ws in wb.worksheets:
        if ws.title == "Resumen":
            continue
        filas = list(ws.iter_rows(values_only=True))
        hojas[ws.title] = [dict(zip(filas[0], f)) for f in filas[1:]]
    wb.close()
    return texto, hojas


def _facturas(hoja: list[dict]) -> list[str]:
    return [str(f["factura"]) for f in hoja]


def test_cada_glosada_cae_en_su_grupo_y_las_demas_no_entran(tmp_path, ocr):
    """La 139632 trae historia clínica en su PDF (A); la 150000 no tiene PDF (D). La 139700
    y la CGU-183132 no tienen la 8.1: no entran."""
    _o1, _o2, destino, tessdata = _armar(tmp_path, _pdf_de_paginas(_PDF_139632))
    assert _correr(destino, tessdata, "--todas") == 0
    _texto, hojas = _glosadas(destino)
    assert _facturas(hojas["Todas"]) == ["139632", "150000"]
    a = hojas["A_Con_soportes"]
    assert _facturas(a) == ["139632"]
    assert a[0]["grupo"] == "A. con soportes de la atención"
    assert "historia clínica: pág. 2" in a[0][_QUE_TRAE]
    assert a[0][_ACREENCIA] == "sí"
    assert a[0]["dónde está el PDF"]
    assert a[0]["qué hacer para buscarla"] == gs.QUE_HACER["A"]
    assert a[0][_BUSQUEDA] is None  # tiene PDF en la acreencia: no es de las pendientes
    d = hojas["D_Sin_PDF"]
    assert _facturas(d) == ["150000"]
    assert d[0][_ACREENCIA] == "no"
    assert d[0][_QUE_TRAE] is None
    assert d[0][_BUSQUEDA].startswith("NADA CON SU NÚMERO")
    assert d[0]["qué hacer para buscarla"] == gs.QUE_HACER["D"]
    assert hojas["B_Solo_administrativos"] == []
    assert hojas["C_Solo_la_factura"] == []
    assert "E_Nada_que_se_reconozca" not in hojas and "F_Sin_leer" not in hojas


def test_la_de_solo_papeles_administrativos_va_al_b(tmp_path, ocr):
    administrativa = _pdf_de_paginas(
        [("digital", _FACTURA_150000), ("digital", _AFILIACION), ("digital", _SIN_CLASE)]
    )
    _o1, _o2, destino, tessdata = _armar(
        tmp_path, _pdf_de_paginas(_PDF_139632), {"D07_804006936_150000.pdf": administrativa}
    )
    assert _correr(destino, tessdata) == 0
    _texto, hojas = _glosadas(destino)
    b = hojas["B_Solo_administrativos"]
    assert _facturas(b) == ["150000"]
    assert b[0]["páginas del PDF"] == 3
    assert b[0]["páginas por mirar (sin clase, ilegibles, sin leer o con tinta sin texto)"] == 1
    assert b[0][_ACREENCIA] == "sí"
    assert hojas["D_Sin_PDF"] == []


def test_la_que_solo_trae_la_factura_va_al_c(tmp_path, ocr):
    cobro = _pdf_de_paginas([("digital", _FACTURA_150000)])
    _o1, _o2, destino, tessdata = _armar(
        tmp_path, _pdf_de_paginas(_PDF_139632), {"D07_804006936_150000.pdf": cobro}
    )
    assert _correr(destino, tessdata) == 0
    _texto, hojas = _glosadas(destino)
    c = hojas["C_Solo_la_factura"]
    assert _facturas(c) == ["150000"]
    assert c[0][_QUE_TRAE] == "factura: pág. 1"
    assert c[0]["qué hacer para buscarla"] == gs.QUE_HACER["C"]


def test_a_la_que_no_tiene_pdf_le_suma_lo_que_hallo_la_busqueda(tmp_path, ocr):
    """Un listado escaneado nombra la 150000. Leído con --demas, la búsqueda lo ve: es un
    documento que no es una lista (nombra menos de 20 facturas)."""
    listado = _pdf_de_paginas([("escaneada", _LISTADO)])
    _o1, _o2, destino, tessdata = _armar(
        tmp_path, _pdf_de_paginas(_PDF_139632), {"LISTADO DE RADICACION.pdf": listado}
    )
    assert _correr(destino, tessdata, "--demas") == 0
    texto, hojas = _glosadas(destino)
    d = hojas["D_Sin_PDF"]
    assert d[0][_BUSQUEDA] == "HAY ALGO CON SU NÚMERO: abrir y revisar"
    assert d[0]["listas que la nombran"] == 0
    assert "  HAY ALGO CON SU NÚMERO: 1" in texto.splitlines()


def test_el_resumen_trae_la_plata_de_cada_grupo(tmp_path, ocr):
    _o1, _o2, destino, tessdata = _armar(tmp_path, _pdf_de_paginas(_PDF_139632))
    assert _correr(destino, tessdata) == 0
    texto, _hojas = _glosadas(destino)
    lineas = texto.splitlines()
    assert "GLOSADAS CON LA 8.1: 2 · reclamado $81.500 · en juego $81.500" in lineas
    i = next(n for n, x in enumerate(lineas) if x.lstrip().startswith("grupo"))
    tabla = [x.split() for x in lineas[i + 1 : i + 5]]
    assert [x[0] for x in tabla] == ["A.", "B.", "C.", "D."]
    assert [x[-3:] for x in tabla] == [
        ["1", "$51.500", "$51.500"],
        ["0", "$0", "$0"],
        ["0", "$0", "$0"],
        ["1", "$30.000", "$30.000"],
    ]
    assert "  Para buscar (B, C y D): 1 facturas · en juego $30.000" in lineas


def test_el_resumen_solo_trae_cifras_y_cabe_en_la_pantalla(tmp_path, ocr):
    _o1, _o2, destino, tessdata = _armar(tmp_path, _pdf_de_paginas(_PDF_139632))
    assert _correr(destino, tessdata) == 0
    texto, _hojas = _glosadas(destino)
    for prohibido in ("139632", "150000", _PACIENTE, ".pdf", ".zip", "HISTORIA CLINICA"):
        assert prohibido not in texto, prohibido
    assert [x for x in texto.splitlines() if len(x) > 100] == []
    assert all(x == x.rstrip() for x in texto.splitlines())


def test_sin_la_etapa_5_no_sigue(tmp_path, capsys):
    _o1, _o2, destino, _tessdata = _armar(tmp_path, _pdf_de_paginas(_PDF_139632))
    assert gs.main(["--destino", str(destino)]) == 2
    assert "falta la etapa 5 (LEER_SOPORTES_AUDITORIA)" in capsys.readouterr().out


def test_no_escribe_en_la_base(tmp_path, ocr):
    _o1, _o2, destino, tessdata = _armar(tmp_path, _pdf_de_paginas(_PDF_139632))
    assert _correr(destino, tessdata) == 0
    base = destino / "14_BASE_DE_DATOS"
    antes = {p.name: p.read_bytes() for p in base.iterdir() if p.suffix == ".db"}
    _glosadas(destino)
    assert {p.name: p.read_bytes() for p in base.iterdir() if p.suffix == ".db"} == antes


def test_en_juego_es_el_menor_entre_lo_reclamado_y_el_saldo():
    """Con pagos, lo en juego es menos que lo reclamado: la regla con que Comparta aceptó en
    el recurso (la misma de `relacionar.en_juego`)."""
    f = {
        "numero": "1",
        "prefijo": "",
        "tal_cual": "1",
        "fecha": "1/01/2020",
        "fecha_iso": "2020-01-01",
        "reclamado": 100,
    }
    recurso = {"facturas": {"1": {"titulo": 100, "pagos": 40, "observacion": ""}}}
    filas = gs.armar_filas(
        [f], {"1"}, recurso, {"pdf_de": {}}, {2}, {"1": []}, {}, {}, {}, {}, set(), {}
    )
    assert filas[0]["letra"] == "D"
    assert filas[0]["valores"][4:6] == [100, 60]


# ── El archivo de facturación de la Clínica (09-12-2026) ─────────────────────
# Yesid sumó el ZIP «CONSOLIDADO FACTURACION» como un origen más. Trae un PDF por factura,
# con solo su número por nombre. Lo que trae ese PDF se dice aparte: el grupo de la factura
# no cambia, porque estar en el archivo de la Clínica no prueba que se haya enviado con la
# acreencia (GC-07).

_CLINICA = "¿PDF en el archivo de la Clínica?"
_QUE_TRAE_CLINICA = "qué trae el PDF de la Clínica (preliminar)"
_TIPO_CLINICA = "tipo del PDF de la Clínica"


def _con_la_clinica(tmp_path: Path, archivos: dict[str, bytes]) -> tuple[Path, Path]:
    """Las dos descargas inventadas y, como tercer origen, el archivo de la Clínica, sumado
    como en el PC: se vuelve a correr el reconocimiento con un origen más y la etapa 2."""
    o1, o2, destino, tessdata = _armar(tmp_path, _pdf_de_paginas(_PDF_139632))
    o3 = tmp_path / "clinica"
    o3.mkdir()
    (o3 / "CONSOLIDADO FACTURACION.zip").write_bytes(
        _zip({f"CONSOLIDADO FACTURACION/{nombre}": datos for nombre, datos in archivos.items()})
    )
    origenes = ["--origen", str(o1), "--origen", str(o2), "--origen", str(o3)]
    assert (
        rc.main([*origenes, "--destino", str(destino), "--muestra-lectura-mb", "1", "--sin-excel"])
        == 0
    )
    assert pr.main(["--destino", str(destino), "--sin-excel"]) == 0
    return destino, tessdata


_ARCHIVO = {
    # 150000 (8.1, sin PDF en la acreencia): su factura y la epicrisis, escaneadas.
    "150000.pdf": _pdf_de_paginas([("escaneada", _FACTURA_150000), ("escaneada", _EPICRISIS)]),
    # 139632 (8.1, grupo A en la acreencia): en la Clínica solo está la factura.
    "CGU139632.pdf": _pdf_de_paginas([("escaneada", _FACTURA_139632)]),
    # 139700 no tiene la 8.1: no entra.
    "139700.pdf": _pdf_de_paginas([("escaneada", _FACTURA_150000)]),
}


def test_dice_que_trae_el_pdf_de_la_clinica_sin_cambiar_el_grupo(tmp_path, ocr):
    destino, tessdata = _con_la_clinica(tmp_path, _ARCHIVO)
    assert _correr(destino, tessdata, "--demas") == 0
    texto, hojas = _glosadas(destino)
    todas = {str(f["factura"]): f for f in hojas["Todas"]}
    assert set(todas) == {"139632", "150000"}
    d = todas["150000"]
    assert d["grupo"] == "D. sin PDF con su número", "el grupo de la acreencia no cambia"
    assert d[_ACREENCIA] == "no"
    assert d[_CLINICA] == "sí"
    assert d[_TIPO_CLINICA] == "con soportes de la atención"
    assert "epicrisis: pág. 2" in d[_QUE_TRAE_CLINICA]
    assert "CONSOLIDADO FACTURACION/150000.pdf" in d["dónde está el PDF de la Clínica"]
    a = todas["139632"]
    assert a["grupo"] == "A. con soportes de la atención"
    assert a[_TIPO_CLINICA] == "solo la factura"
    assert a[_QUE_TRAE_CLINICA] == "factura: pág. 1"
    hoja = hojas["Archivo_de_la_Clinica"]
    assert _facturas(hoja) == ["150000", "139632"], "primero las que traen soportes"


def test_el_resumen_trae_la_plata_de_lo_que_hay_en_la_clinica(tmp_path, ocr):
    destino, tessdata = _con_la_clinica(tmp_path, _ARCHIVO)
    assert _correr(destino, tessdata, "--demas") == 0
    texto, _hojas = _glosadas(destino)
    lineas = texto.splitlines()
    i = next(n for n, x in enumerate(lineas) if x.startswith("EL ARCHIVO DE LA CLÍNICA"))
    assert lineas[i] == (
        "EL ARCHIVO DE LA CLÍNICA: PDF CON SOLO EL NÚMERO DE LA FACTURA (origen 3)"
    )
    assert "no prueba que se haya enviado con la acreencia (GC-07)" in lineas[i + 1]
    tabla = {}
    for x in lineas[i + 3 : i + 9]:
        nombre = x[2:].split("  ")[0].strip()
        tabla[nombre] = x.split()[-4:]
    assert tabla["con soportes de la atención"] == ["1", "$30.000", "1", "$30.000"]
    assert tabla["solo la factura"] == ["1", "$51.500", "0", "$0"]
    assert tabla["sin PDF en el archivo"] == ["0", "$0", "0", "$0"]
    for prohibido in ("139632", "150000", ".pdf", "CONSOLIDADO"):
        assert prohibido not in texto, prohibido
    assert [x for x in lineas if len(x) > 100] == []


def test_sin_leer_lo_dice_y_dice_como_leerlo(tmp_path, ocr):
    """Sin `--demas` la lectura no pasa por el archivo de la Clínica."""
    destino, tessdata = _con_la_clinica(tmp_path, _ARCHIVO)
    assert _correr(destino, tessdata) == 0
    texto, hojas = _glosadas(destino)
    d = next(f for f in hojas["Todas"] if str(f["factura"]) == "150000")
    assert d[_TIPO_CLINICA] == "todavía sin leer"
    assert d[_QUE_TRAE_CLINICA] == gs.SIN_LEER_EN_LA_CLINICA
    assert (
        "  Para leer las que faltan: LEER_SOPORTES_AUDITORIA.cmd con --demas." in texto.splitlines()
    )


def test_sin_archivo_de_la_clinica_no_sale_la_seccion(tmp_path, ocr):
    _o1, _o2, destino, tessdata = _armar(tmp_path, _pdf_de_paginas(_PDF_139632))
    assert _correr(destino, tessdata) == 0
    texto, hojas = _glosadas(destino)
    assert "EL ARCHIVO DE LA CLÍNICA" not in texto
    assert "Archivo_de_la_Clinica" not in hojas
    assert {f[_CLINICA] for f in hojas["Todas"]} == {"no"}


def test_un_pdf_con_solo_el_numero_en_la_acreencia_no_es_de_la_clinica(tmp_path, ocr):
    """Si el PDF con solo el número estuviera en la descarga de la acreencia, no sería del
    archivo de la Clínica: lo sigue buscando la búsqueda de las pendientes."""
    suelto = _pdf_de_paginas([("digital", _FACTURA_150000)])
    _o1, _o2, destino, tessdata = _armar(
        tmp_path, _pdf_de_paginas(_PDF_139632), {"150000.pdf": suelto}
    )
    assert _correr(destino, tessdata, "--demas") == 0
    _texto, hojas = _glosadas(destino)
    d = next(f for f in hojas["Todas"] if str(f["factura"]) == "150000")
    assert d[_CLINICA] == "no"
    assert d[_BUSQUEDA].startswith("HAY ALGO CON SU NÚMERO")


def test_la_lectura_pasa_primero_por_la_clinica_de_la_81(tmp_path, ocr, monkeypatch, capsys):
    """Con `--demas`, los PDF del archivo de la Clínica de las facturas con la 8.1 se leen
    antes que los demás: si la corrida se corta, lo que más importa ya quedó leído."""
    destino, tessdata = _con_la_clinica(tmp_path, _ARCHIVO)
    orden: list[list[int]] = []
    original = ls.leer_todo

    def anotar(con, raices, pendientes, *mas):
        orden.append(list(pendientes))
        return original(con, raices, pendientes, *mas)

    monkeypatch.setattr(ls, "leer_todo", anotar)
    assert _correr(destino, tessdata, "--demas") == 0
    con = sqlite3.connect(destino / "14_BASE_DE_DATOS" / rc.NOMBRE_BASE)
    nombres = dict(con.execute("SELECT id, ruta_interna FROM documentos"))
    con.close()
    leidos = [Path(nombres[d]).name for d in orden[0]]
    de_la_clinica = [n for n in leidos if n in _ARCHIVO]
    assert de_la_clinica[:2] == ["150000.pdf", "CGU139632.pdf"]
    assert de_la_clinica[2] == "139700.pdf", "la que no tiene la 8.1, después"
    salida = capsys.readouterr().out
    assert (
        "De ellos, 2 del archivo de la Clínica son de facturas con la 8.1: van primero." in salida
    )
    r = sorted((destino / "00_CONTROL_Y_BITACORA").glob("RESUMEN_PARA_EL_CHAT_FOLIOS_*.txt"))
    assert "    de ellos, del archivo de la Clínica y de facturas con la 8.1: 2" in (
        r[-1].read_text(encoding="utf-8").splitlines()
    )
