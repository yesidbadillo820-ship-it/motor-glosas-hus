"""Lo que trae un origen, aparte de los demás (auditoría Guane / Comparta, 16-12-2026).

Yesid bajó del NAS de Comparta una carpeta de 6.515 archivos y 99 GB: «informacion que nos
ayude a verificar lo que sea un docuemnto lo que sea que nos ayude como prueba». Entra a la
base como un origen más. La herramienta es `tools/auditoria_documental/que_trae_el_origen.py`.

Lo que se comprueba aquí, con carpetas inventadas (ninguna factura ni paciente de verdad):
- dice cuánto del origen es copia de lo que ya estaba, y las descargas a medias;
- de cada glosada dice el grupo que tenía SIN el origen y lo que hay de ella en él: su PDF y
  qué trae, una celda de un Excel (no la de plata), un correo;
- el resumen para el chat solo trae cifras y cabe en la pantalla del PC (GC-03);
- no escribe en la base ni en los orígenes;
- lo leído de las hojas queda anotado: al volver a correrlo no las lee otra vez, y con
  `--minutos` saca el informe con lo que lleve;
- (16-12) lo del NAS de Comparta no cuenta como archivo de la Clínica en el informe de las
  glosadas, y en la lectura sus PDF de la 8.1 van primero;
- (16-12, con lo que trajo el NAS de verdad) la descarga que Chrome dejó «Sin confirmar
  123456.crdownload» y abre completa se lee como un solo Excel, no por partes, y el número
  de su nombre no es una factura; la que no abre se dice para volver a bajarla; lo muy
  grande de adentro de un ZIP se lee por partes, sin llenar la memoria.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import io
import json
import sqlite3
import sys
import tempfile
import zipfile
from email.message import EmailMessage
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools" / "auditoria_documental"))
import glosadas_soportes as gs  # noqa: E402
import leer_soportes as ls  # noqa: E402
import que_trae_el_origen as qo  # noqa: E402
import relacionar as rl  # noqa: E402

from .test_leer_soportes_auditoria import (  # noqa: E402
    _EPICRISIS,
    _FACTURA_150000,
    _PDF_139632,
    _armar,
    _correr,
    _pdf_de_paginas,
    pr,
    rc,
)
from .test_leer_hojas_auditoria import _libro_como_excel  # noqa: E402
from .test_relacionar_auditoria import _PACIENTE, _foto  # noqa: E402

openpyxl = pytest.importorskip("openpyxl")

NAS = "download_NAS_COMPARTA_ENLACE_01"


@pytest.fixture
def ocr(monkeypatch):
    """El OCR de mentira de las pruebas de la lectura."""

    def falso(pagina, tessdata, dpi=300):
        return json.loads(pagina.parent.metadata.get("keywords") or "{}").get(
            str(pagina.number + 1), ""
        )

    monkeypatch.setattr(ls, "ocr_de_la_pagina", falso)


def _excel_de_comparta() -> bytes:
    """Armado como lo guarda Excel, con los textos en la lista de textos compartidos."""
    return _libro_como_excel(
        {
            "RADICACION": [
                ["RELACION DE CUENTAS RADICADAS IPS"],
                ["NIT", "No. FACTURA", "FECHA RADICACION", "VALOR", "ESTADO"],
                [804006936, 150000, dt.date(2021, 9, 24), 30000, "RADICADA CON SOPORTES"],
                [804006936, "CGU183132", dt.date(2021, 9, 24), 139632, "RADICADA"],
                [804006936, 139700, dt.date(2021, 9, 24), 20000, "RADICADA"],
            ]
        }
    )


def _excel_sin_confirmar() -> bytes:
    """Un Excel completo, como los que Chrome dejó «sin confirmar» en el NAS: el número de su
    nombre lo pone Chrome; adentro trae la 150000 en la columna de facturas."""
    return _libro_como_excel(
        {
            "CUENTAS": [
                ["No. FACTURA", "ESTADO"],
                [150000, "AUDITADA"],
                [139700, "PAGADA"],
            ]
        }
    )


def _correo() -> bytes:
    m = EmailMessage()
    m["Subject"] = "Acuse de recibo de la acreencia"
    m["From"] = "radicacion@eps.example"
    m["To"] = "cartera@clinica.example"
    m["Date"] = "Fri, 24 Sep 2021 10:00:00 -0500"
    m.set_content(f"Se recibe la factura 150000 del paciente {_PACIENTE}.")
    m.add_attachment(
        b"%PDF-1.4 de prueba", maintype="application", subtype="pdf", filename="acuse.pdf"
    )
    return bytes(m)


def _con_el_nas(tmp_path: Path, mas: dict[str, bytes] | None = None) -> tuple[Path, Path, Path]:
    """Las dos descargas inventadas y, como tercer origen, lo que se bajó del NAS:
    - dos PDF de la 150000 (8.1, sin PDF en la acreencia): uno con su epicrisis y otro, con
      la forma de nombre de la acreencia, con solo la factura;
    - una copia idéntica del PDF de la 139632 que ya estaba en la acreencia;
    - un Excel de Comparta con la 150000 en la columna de facturas y la 139632 como valor;
    - un correo que nombra la 150000, con su adjunto;
    - un CSV, una descarga a medias y un .xls viejo.
    Se suma como en el PC: el reconocimiento con un origen más y la etapa 2."""
    pdf_139632 = _pdf_de_paginas(_PDF_139632)
    o1, o2, destino, tessdata = _armar(tmp_path, pdf_139632)
    nas = tmp_path / NAS
    (nas / "SOPORTES").mkdir(parents=True)
    (nas / "SOPORTES" / "150000.pdf").write_bytes(
        _pdf_de_paginas([("escaneada", _FACTURA_150000), ("escaneada", _EPICRISIS)])
    )
    (nas / "SOPORTES" / "139632.pdf").write_bytes(pdf_139632)
    # Con la forma de la acreencia: si contara para el grupo, la 150000 dejaría de ser D.
    (nas / "SOPORTES" / "D07_804006936_150000.pdf").write_bytes(
        _pdf_de_paginas([("escaneada", _FACTURA_150000)])
    )
    (nas / "121101ESSCOMPARTASALUDSubs.xlsx").write_bytes(_excel_de_comparta())
    (nas / "acuse.eml").write_bytes(_correo())
    (nas / "relacion.csv").write_bytes(b"FACTURA;ESTADO\r\n150000;RECIBIDA\r\n")
    (nas / "grande.xlsx.crdownload").write_bytes(_excel_de_comparta()[:300])
    (nas / "viejo.xls").write_bytes(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 600)
    for nombre, datos in (mas or {}).items():
        (nas / nombre).write_bytes(datos)
    origenes = ["--origen", str(o1), "--origen", str(o2), "--origen", str(nas)]
    assert (
        rc.main([*origenes, "--destino", str(destino), "--muestra-lectura-mb", "1", "--sin-excel"])
        == 0
    )
    assert pr.main(["--destino", str(destino), "--sin-excel"]) == 0
    return destino, tessdata, nas


def _que_trae(destino: Path, *mas: str) -> tuple[str, dict[str, list[dict]]]:
    assert qo.main(["--destino", str(destino), "--procesos", "1", *mas]) == 0
    r = sorted((destino / "00_CONTROL_Y_BITACORA").glob("RESUMEN_PARA_EL_CHAT_ORIGEN_3_*.txt"))
    texto = r[-1].read_text(encoding="utf-8")
    excel = sorted((destino / rl.CARPETA_SALIDA).glob("QUE_TRAE_EL_ORIGEN_3_*.xlsx"))
    wb = openpyxl.load_workbook(excel[-1], read_only=True)
    hojas = {}
    for ws in wb.worksheets:
        if ws.title == "Resumen":
            continue
        filas = list(ws.iter_rows(values_only=True))
        hojas[ws.title] = [dict(zip(filas[0], f)) for f in filas[1:]]
    wb.close()
    return texto, hojas


def _glosada(hojas: dict, numero: str) -> dict:
    return next(f for f in hojas["Glosadas"] if str(f["factura"]) == numero)


def test_dice_lo_que_hay_de_cada_glosada_con_el_grupo_que_tenia(tmp_path, ocr):
    destino, tessdata, _nas = _con_el_nas(tmp_path)
    assert _correr(destino, tessdata, "--demas") == 0
    _texto, hojas = _que_trae(destino)
    d = _glosada(hojas, "150000")
    assert d["grupo (sin este origen)"] == "D. sin PDF con su número"
    assert d["lo que hay en este origen"] == dict(qo.LO_QUE_HAY)["pdf_A"]
    assert d["¿nuevo o copia?"] == "hay algo nuevo"
    # Sus dos PDF: el de solo el número trae la epicrisis; el otro, solo la factura.
    assert "epicrisis: PDF 1, pág. 2" in d["qué trae su PDF (preliminar)"]
    assert "SOPORTES/150000.pdf (nuevo)" in d["dónde está su PDF"]
    assert "SOPORTES/D07_804006936_150000.pdf (nuevo)" in d["dónde está su PDF"]
    # El Excel de Comparta la trae en la columna de facturas, con todo su renglón.
    assert (
        "121101ESSCOMPARTASALUDSubs.xlsx › RADICACION › renglón 3 › No. FACTURA"
        in (d["hojas de cálculo, textos o correos que la traen"])
    )
    assert "FECHA RADICACION: 2021-09-24" in d["qué dicen esos renglones (los 3 primeros)"]
    assert "ESTADO: RADICADA CON SOPORTES" in d["qué dicen esos renglones (los 3 primeros)"]
    a = _glosada(hojas, "139632")
    assert a["grupo (sin este origen)"] == "A. con soportes de la atención"
    assert a["¿nuevo o copia?"] == "solo copias de otro origen"
    assert "copia del origen" in a["dónde está su PDF"]
    # La 139632 sale en el Excel solo como un VALOR: esa celda no la cuenta.
    assert "VALOR" not in (a["hojas de cálculo, textos o correos que la traen"] or "")
    celdas = hojas["En_las_hojas"]
    plata = [c for c in celdas if str(c["factura"]) == "139632" and c["columna"] == "VALOR"]
    assert plata and plata[0]["clase de columna"] == "de plata"
    # La 139700 y la CGU-183132 no tienen la 8.1: van en la hoja de las demás, de más
    # plata en juego a menos.
    assert [str(f["factura"]) for f in hojas["Sin_la_81_con_algo"]] == ["CGU-183132", "139700"]


def test_el_correo_y_las_descargas_a_medias(tmp_path, ocr):
    destino, tessdata, _nas = _con_el_nas(tmp_path)
    assert _correr(destino, tessdata, "--demas") == 0
    texto, hojas = _que_trae(destino)
    correo = hojas["Correos"]
    assert len(correo) == 1
    assert correo[0]["asunto"] == "Acuse de recibo de la acreencia"
    assert correo[0]["adjuntos"] == "acuse.pdf (18 bytes)"
    assert correo[0]["de ellas, con la 8.1"] == 1
    a_medias = hojas["Descargas_sin_confirmar"]
    assert [f["nombre sin la terminación de la descarga"] for f in a_medias] == ["grande.xlsx"]
    assert (a_medias[0]["qué es por dentro"], a_medias[0]["qué hacer"]) == (
        "no abre",
        "volver a bajarla del NAS",
    )
    lineas = texto.splitlines()
    assert "  DESCARGAS QUE CHROME NO TERMINÓ DE GUARDAR (.crdownload): 1 (0,00 GB)" in lineas
    assert "    no abren: 1" in lineas
    assert (
        "    HAY QUE VOLVER A BAJAR DEL NAS: 1 (0,00 GB; hoja Descargas_sin_confirmar)." in lineas
    )
    assert "correos: 1, con 1 adjuntos; nombran facturas reclamadas: 1 (hoja Correos)" in texto
    assert ".xls 1" in texto, "el .xls viejo se dice para abrirlo a mano"


def test_el_resumen_trae_las_cifras_sin_nombres_y_cabe_en_la_pantalla(tmp_path, ocr):
    destino, tessdata, _nas = _con_el_nas(tmp_path)
    assert _correr(destino, tessdata, "--demas") == 0
    texto, _hojas = _que_trae(destino)
    lineas = texto.splitlines()
    assert "  Es lo que se bajó del NAS de Comparta." in lineas
    assert any(x.startswith("  nuevos: ") and "copias de otro origen: 1" in x for x in lineas)
    i = lineas.index("3. LAS GLOSADAS (8.1) CON ALGO DE ESTE ORIGEN")
    tabla = {x[2:33].strip(): x.split() for x in lineas[i + 3 : i + 8]}
    assert tabla["A. con soportes de la atención"][-4:] == ["1", "$51.500", "1", "$51.500"]
    assert tabla["D. sin PDF con su número"][-4:] == ["1", "$30.000", "1", "$30.000"]
    j = next(n for n, x in enumerate(lineas) if x.startswith("  LAS POR BUSCAR"))
    assert (
        lineas[j] == "  LAS POR BUSCAR (B, C y D): 1 · en juego $30.000. Lo que hay de ellas aquí:"
    )
    fila = next(x for x in lineas if x.startswith("  su PDF, con soportes de la atención"))
    assert fila.split()[-2:] == ["1", "$30.000"]
    for prohibido in ("139632", "150000", "183132", "JUAN", "PEREZ", ".pdf", "COMPARTASALUD"):
        assert prohibido not in texto, prohibido
    # La ruta del origen es la de la carpeta de la prueba: su largo no depende del programa.
    assert [x for x in lineas if len(x) > 100 and not x.startswith("ORIGEN 3: ")] == []


def test_no_escribe_en_la_base_ni_en_los_origenes(tmp_path, ocr):
    destino, tessdata, nas = _con_el_nas(tmp_path)
    assert _correr(destino, tessdata, "--demas") == 0
    base = destino / "14_BASE_DE_DATOS" / rc.NOMBRE_BASE
    antes = hashlib.sha256(base.read_bytes()).hexdigest()
    originales = _foto(nas)
    _que_trae(destino)
    assert hashlib.sha256(base.read_bytes()).hexdigest() == antes
    assert _foto(nas) == originales


def test_lo_leido_queda_anotado_y_no_se_vuelve_a_leer(tmp_path, ocr, monkeypatch):
    destino, tessdata, _nas = _con_el_nas(tmp_path)
    assert _correr(destino, tessdata, "--demas") == 0
    leidos: list[str] = []
    original = qo.leer_un_archivo

    def contar(tarea):
        leidos.append(Path(tarea[1]).name)
        return original(tarea)

    monkeypatch.setattr(qo, "leer_un_archivo", contar)
    texto, _hojas = _que_trae(destino, "--minutos", "0")
    assert leidos == [], "con 0 minutos no lee ninguna hoja"
    assert "FALTAN POR LEER: 3" in texto
    _que_trae(destino)
    assert sorted(leidos) == ["121101ESSCOMPARTASALUDSubs.xlsx", "acuse.eml", "relacion.csv"]
    assert leidos[0] == "acuse.eml", "los correos van primero"
    leidos.clear()
    texto, hojas = _que_trae(destino)
    assert leidos == [], "la tercera vez lo toma de lo anotado"
    assert "FALTAN POR LEER" not in texto
    assert _glosada(hojas, "150000")["lo que hay en este origen"] == dict(qo.LO_QUE_HAY)["pdf_A"]


def test_con_varios_procesos_da_lo_mismo(tmp_path, ocr):
    destino, tessdata, _nas = _con_el_nas(tmp_path)
    assert _correr(destino, tessdata, "--demas") == 0
    assert qo.main(["--destino", str(destino), "--procesos", "2"]) == 0
    r = sorted((destino / "00_CONTROL_Y_BITACORA").glob("RESUMEN_PARA_EL_CHAT_ORIGEN_3_*.txt"))
    con_dos = r[-1].read_text(encoding="utf-8").splitlines()[2:]
    (destino / "14_BASE_DE_DATOS" / qo.LEIDAS).unlink()
    texto, _hojas = _que_trae(destino)
    assert texto.splitlines()[2:] == con_dos


def test_sin_la_etapa_5_no_sigue(tmp_path, capsys):
    destino, _tessdata, _nas = _con_el_nas(tmp_path)
    assert qo.main(["--destino", str(destino), "--procesos", "1"]) == 2
    assert "falta la etapa 5" in capsys.readouterr().out


def test_un_origen_que_no_existe(tmp_path, ocr, capsys):
    destino, tessdata, _nas = _con_el_nas(tmp_path)
    assert _correr(destino, tessdata) == 0
    assert qo.main(["--destino", str(destino), "--origen", "9"]) == 2
    assert "la base no tiene el origen 9" in capsys.readouterr().out


# ── Lo del NAS no es del archivo de la Clínica (16-12-2026) ────────────────


@pytest.mark.parametrize(
    "ruta, es",
    [
        (r"E:\NAS_COMPARTA\ENLACE_01", True),
        (r"D:\download_2026-12-16_NAS_COMPARTA_ENLACE_01", True),
        (r"D:\download_2026-12-09_CONSOLIDADO_FACTURACION", False),
        (r"D:\CANASTA\FACTURAS", False),
        ("/tmp/pytest-0/test_el_nas_0/recurso", False),
    ],
)
def test_que_origen_es_del_nas(ruta, es):
    assert rl.es_del_nas(ruta) is es


def test_en_las_glosadas_el_nas_no_es_el_archivo_de_la_clinica(tmp_path, ocr):
    destino, tessdata, _nas = _con_el_nas(tmp_path)
    assert _correr(destino, tessdata, "--demas") == 0
    assert gs.main(["--destino", str(destino)]) == 0
    texto = sorted((destino / "00_CONTROL_Y_BITACORA").glob("RESUMEN_PARA_EL_CHAT_GLOSADAS_*.txt"))
    assert "EL ARCHIVO DE LA CLÍNICA" not in texto[-1].read_text(encoding="utf-8")


def test_en_la_lectura_lo_del_nas_de_la_81_va_primero(tmp_path, ocr, monkeypatch, capsys):
    destino, tessdata, _nas = _con_el_nas(tmp_path)
    orden: list[list[int]] = []
    original = ls.leer_todo

    def anotar(con, raices, pendientes, *mas):
        orden.append(list(pendientes))
        return original(con, raices, pendientes, *mas)

    monkeypatch.setattr(ls, "leer_todo", anotar)
    assert _correr(destino, tessdata, "--demas") == 0
    con = sqlite3.connect(destino / "14_BASE_DE_DATOS" / rc.NOMBRE_BASE)
    nombres = dict(con.execute("SELECT id, nombre FROM documentos"))
    con.close()
    otros = [Path(nombres[d]).name for d in orden[0]]
    assert "150000.pdf" in otros
    salida = capsys.readouterr().out
    assert "del NAS de Comparta llevan por nombre el número de una factura con la 8.1" in salida
    assert "del archivo de la Clínica" not in salida


# ── Lo que trajo el NAS de verdad (16-12-2026) ────────────────────────────


def test_la_descarga_sin_confirmar_que_abre_completa_se_lee_como_un_excel(
    tmp_path, ocr, monkeypatch
):
    """Del NAS llegaron 301 «.crdownload», 281 con el nombre que pone Chrome a lo que nadie
    confirmó. Abren completas y son Excel: la etapa 2 las tomó por ZIP y contó cada parte de
    adentro como un documento. Se leen enteras, como un libro, y el número de su nombre (que
    aquí es el de una glosada, la 139632) no cuenta como factura."""
    chrome = "Sin confirmar 139632.crdownload"
    destino, tessdata, _nas = _con_el_nas(tmp_path, {chrome: _excel_sin_confirmar()})
    assert _correr(destino, tessdata, "--demas") == 0
    leidos: list[tuple[str, str]] = []
    original = qo.leer_un_archivo

    def contar(tarea):
        leidos.append((Path(tarea[1]).name, tarea[2]))
        return original(tarea)

    monkeypatch.setattr(qo, "leer_un_archivo", contar)
    texto, hojas = _que_trae(destino)
    assert (chrome, "") in leidos, "se lee entera, como un libro"
    assert [x for x in leidos if x[0] == chrome and x[1]] == [], "sus partes no se leen sueltas"
    docs = [d for d in hojas["Documentos_del_origen"] if d["archivo"] == chrome]
    assert [(d["tipo"], d["ruta adentro del ZIP"]) for d in docs] == [("xlsx", None)]
    d = _glosada(hojas, "150000")
    assert (
        f"{chrome} › CUENTAS › renglón 2 › No. FACTURA (de facturas)"
        in (d["hojas de cálculo, textos o correos que la traen"])
    )
    # 18-12-2026: lo que dice su renglón se mira en la hoja que trae todos los renglones.
    # «Los 3 primeros» de la hoja Glosadas son los de los primeros archivos en orden de
    # nombre, como en el PC: ahí esta descarga va cuarta, después de 121101…, acuse.eml y
    # relacion.csv, que también nombran la 150000. Antes esto pasaba aquí solo por el orden
    # del disco, y en el CI de GitHub caía (PR #1572).
    renglones = [
        (f["archivo"], f["hoja"], f["renglón"], f["lo que dice el renglón"])
        for f in hojas["En_las_hojas"]
        if f["archivo"] == chrome and f["factura"] == "150000"
    ]
    assert renglones == [(chrome, "CUENTAS", 2, "No. FACTURA: 150000 | ESTADO: AUDITADA")]
    a = _glosada(hojas, "139632")
    assert "Sin confirmar" not in (a["otros archivos con su número en el nombre"] or "")
    fila = next(f for f in hojas["Descargas_sin_confirmar"] if f["archivo"] == chrome)
    assert (fila["qué es por dentro"], fila["qué pasó"]) == ("un Excel completo", "se leyó entera")
    assert not fila["nombre sin la terminación de la descarga"], "Chrome no guardó el nombre"
    lineas = texto.splitlines()
    assert "  DESCARGAS QUE CHROME NO TERMINÓ DE GUARDAR (.crdownload): 2 (0,00 GB)" in lineas
    assert any(
        x.startswith("    abren completas como Excel o Word: 1 · se leyeron enteras: 1")
        for x in lineas
    )
    assert "    1 de las que abren se llaman «Sin confirmar …»: su nombre real se perdió," in lineas
    assert (
        "    HAY QUE VOLVER A BAJAR DEL NAS: 1 (0,00 GB; hoja Descargas_sin_confirmar)." in lineas
    )
    assert [x for x in lineas if len(x) > 100 and not x.startswith("ORIGEN 3: ")] == []
    assert "139632" not in texto


def test_la_que_abre_pero_le_falta_un_pedazo_se_dice_para_volver_a_bajarla(tmp_path, ocr):
    """Si Chrome bajaba por pedazos, el final puede estar y faltar uno del medio: el índice
    abre, pero la hoja no se deja leer. Esa se dice para volver a bajarla."""
    libro = bytearray(_excel_sin_confirmar())
    with zipfile.ZipFile(io.BytesIO(bytes(libro))) as z:
        hoja = z.getinfo("xl/worksheets/sheet1.xml")
    inicio = hoja.header_offset + 30 + len(hoja.filename.encode()) + len(hoja.extra)
    libro[inicio : inicio + hoja.compress_size] = b"\x00" * hoja.compress_size
    chrome = "Sin confirmar 482113.crdownload"
    destino, tessdata, _nas = _con_el_nas(tmp_path, {chrome: bytes(libro)})
    assert _correr(destino, tessdata, "--demas") == 0
    texto, hojas = _que_trae(destino)
    fila = next(f for f in hojas["Descargas_sin_confirmar"] if f["archivo"] == chrome)
    assert fila["qué es por dentro"] == "un Excel completo"
    assert fila["qué pasó"].startswith("no se dejó leer: ")
    assert fila["qué hacer"] == "volver a bajarla del NAS"
    assert "    HAY QUE VOLVER A BAJAR DEL NAS: 2 (0,00 GB; hoja Descargas_sin_confirmar)." in (
        texto.splitlines()
    )


def test_lo_muy_grande_de_adentro_de_un_zip_se_lee_por_partes(tmp_path, ocr, monkeypatch):
    """Lo de adentro de un ZIP que pasa del tope de la memoria no se carga entero: se lee por
    partes. En el PC hay 15,8 GB de memoria y varios procesos leyendo a la vez.

    18-12-2026: el CSV de adentro lleva un contenido propio. Antes era idéntico, byte por
    byte, a `relacion.csv` del NAS, y la herramienta lee una sola vez lo que es idéntico
    (los agrupa por su huella). Cuál de los dos se leía dependía del orden en que el disco
    listaba los archivos: aquí salía el del ZIP, y en el CI de GitHub el suelto, y la prueba
    caía sin que nada estuviera mal (PR #1572, corrida 50355881085)."""
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(
            "ANEXOS/relacion_grande.csv",
            "FACTURA;ESTADO\r\n150000;RECIBIDA EN EL ZIP DE ANEXOS\r\n",
        )
    destino, tessdata, _nas = _con_el_nas(tmp_path, {"anexos.zip": b.getvalue()})
    assert _correr(destino, tessdata, "--demas") == 0
    monkeypatch.setattr(qo.rc, "TOPE_EN_MEMORIA", 10)
    fuentes: list[str] = []
    original = qo.lh.leer

    def anotar(fuente, extension, *mas):
        fuentes.append(type(fuente).__name__)
        return original(fuente, extension, *mas)

    monkeypatch.setattr(qo.lh, "leer", anotar)
    _texto, hojas = _que_trae(destino)
    assert "ZipExtFile" in fuentes, "se leyó por partes, sin cargarlo entero"
    d = _glosada(hojas, "150000")
    assert (
        "anexos.zip → ANEXOS/relacion_grande.csv"
        in (d["hojas de cálculo, textos o correos que la traen"])
    )


def test_la_descarga_sin_confirmar_igual_a_otro_excel_es_copia_y_se_lee_una_vez(
    tmp_path, ocr, monkeypatch
):
    """En el NAS, de 4.218 Excel solo 1.860 son distintos. Una descarga sin confirmar que es
    el mismo libro que otro Excel lleva la huella del archivo entero: es copia de él y se lee
    una sola vez."""
    chrome = "Sin confirmar 139632.crdownload"
    libro = _excel_sin_confirmar()
    destino, tessdata, _nas = _con_el_nas(tmp_path, {chrome: libro, "CUENTAS.xlsx": libro})
    assert _correr(destino, tessdata, "--demas") == 0
    leidos: list[str] = []
    original = qo.leer_un_archivo

    def contar(tarea):
        leidos.append(Path(tarea[1]).name)
        return original(tarea)

    monkeypatch.setattr(qo, "leer_un_archivo", contar)
    _texto, hojas = _que_trae(destino)
    assert len([x for x in leidos if x in (chrome, "CUENTAS.xlsx")]) == 1, "se lee una vez"
    filas = {
        d["archivo"]: d["¿nuevo o copia?"]
        for d in hojas["Documentos_del_origen"]
        if d["archivo"] in (chrome, "CUENTAS.xlsx")
    }
    assert sorted(filas.values()) == ["copia de otro del mismo origen", "nuevo"]
    fila = next(f for f in hojas["Descargas_sin_confirmar"] if f["archivo"] == chrome)
    assert fila["qué pasó"] == "se leyó entera", "la copia se da por leída con su original"


def test_los_temporales_del_excel_van_al_disco_del_destino(tmp_path, ocr, monkeypatch):
    """En el PC de cartera, C: tenía 5,7 GB libres: los temporales del Excel van a D:, con la
    auditoría, y al terminar se borran."""
    destino, tessdata, _nas = _con_el_nas(tmp_path)
    assert _correr(destino, tessdata, "--demas") == 0
    donde: list[str] = []
    original = qo.exportar

    def anotar(*args, **kw):
        donde.append(tempfile.gettempdir())
        return original(*args, **kw)

    monkeypatch.setattr(qo, "exportar", anotar)
    antes = tempfile.gettempdir()
    _que_trae(destino)
    assert Path(donde[0]).is_relative_to(destino)
    assert tempfile.gettempdir() == antes, "al terminar vuelve a ser el de siempre"
    assert not (destino / "14_BASE_DE_DATOS" / "TEMPORALES_DEL_EXCEL").exists()
