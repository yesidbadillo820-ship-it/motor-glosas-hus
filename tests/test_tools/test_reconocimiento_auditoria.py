"""La herramienta de reconocimiento de la auditoría Guane / Comparta (18-11-2026).

Yesid pidió empezar solo con el reconocimiento: verificar el entorno y hacer un
inventario inicial sin tocar los originales (GC-01 a GC-06, sección 5.12 de
`docs/DECISIONES_DEL_AUDITOR.md`). La herramienta es
`tools/auditoria_documental/reconocimiento.py`.

Lo que se comprueba aquí, con carpetas inventadas (ningún paciente de verdad):
- los originales quedan idénticos, byte por byte y con la misma fecha;
- si el destino queda dentro de un origen, no se escribe nada;
- el inventario cuenta lo que hay y reconoce el tipo por el contenido;
- los ZIP se leen por dentro sin descomprimirlos;
- el resumen para el chat no trae nombres de archivo (GC-03);
- se puede cortar y seguir donde quedó, sin repetir;
- volver a correrlo no sobrescribe los informes anteriores.

Lo que se agregó el 19-11-2026, con la primera corrida real a la vista (4.454 ZIP
con 26.385 PDF adentro, y una muestra que solo había mirado los 35 PDF sueltos):
- la muestra mira también los PDF de adentro de los ZIP, leídos en memoria, sin
  dejar ninguna copia en el disco;
- los ZIP que vienen dentro de otro ZIP se listan, también en memoria;
- los nombres se describen por su forma, sin mostrar ninguno;
- una base de la versión anterior sigue sirviendo, y un tercer origen se agrega
  sin volver a leer los dos primeros (lo que va a pasar en el PC).
"""

from __future__ import annotations

import hashlib
import io
import os
import re
import sqlite3
import sys
import zipfile
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools" / "auditoria_documental"))
import reconocimiento as rc  # noqa: E402

pymupdf = pytest.importorskip("pymupdf")

_NOMBRE_DE_PACIENTE = "JUAN PEREZ HC.pdf"
# Lo que va dentro del ZIP de prueba. Nada de esto debe aparecer en el disco.
_ADENTRO = ("HC_PACIENTE_ADENTRO.pdf", "FEV_804006936_GUA123.pdf", "EPI_804006936_GUA123.pdf")


def _pdf_con_texto(texto: str) -> bytes:
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), texto, fontsize=11)
    return doc.tobytes()


def _pdf_escaneado() -> bytes:
    doc = pymupdf.open()
    pagina = doc.new_page()
    imagen = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 40, 40), 0)
    imagen.clear_with(200)
    pagina.insert_image(pagina.rect, pixmap=imagen)
    return doc.tobytes()


def _zip_de_adentro() -> bytes:
    datos = io.BytesIO()
    with zipfile.ZipFile(datos, "w") as z:
        z.writestr(
            "EPI_804006936_GUA123.pdf", _pdf_con_texto("EPICRISIS DE PRUEBA, PACIENTE INVENTADO")
        )
        z.writestr("nota.txt", "nota")
    return datos.getvalue()


def _foto(carpeta: Path) -> dict:
    """Cada cosa del origen con su tamaño, su fecha y su huella."""
    salida = {}
    for raiz, carpetas, archivos in os.walk(carpeta):
        for c in carpetas:
            salida[os.path.join(raiz, c)] = "carpeta"
        for a in archivos:
            p = os.path.join(raiz, a)
            st = os.stat(p)
            salida[p] = (
                st.st_size,
                st.st_mtime_ns,
                hashlib.sha256(Path(p).read_bytes()).hexdigest(),
            )
    return salida


@pytest.fixture
def origenes(tmp_path):
    o1, o2 = tmp_path / "origen1", tmp_path / "origen2"
    (o1 / "DEMANDA" / "ANEXOS").mkdir(parents=True)
    (o1 / "FACTURAS").mkdir()
    (o2 / "HISTORIAS").mkdir(parents=True)
    (o1 / "FACTURAS" / "GUA123.pdf").write_bytes(
        _pdf_con_texto("FACTURA ELECTRONICA DE VENTA GUA123 VALOR $ 1.500.000 CONSULTA")
    )
    (o2 / "HISTORIAS" / _NOMBRE_DE_PACIENTE).write_bytes(_pdf_escaneado())  # sin texto
    (o1 / "FACTURAS" / "GUA123.xml").write_text(
        '<?xml version="1.0"?><AttachedDocument><cbc:ID>GUA123</cbc:ID></AttachedDocument>',
        encoding="utf-8",
    )
    (o1 / "FACTURAS" / "GUA123_rips.json").write_text(
        '{"numDocumentoIdObligado":"804006936","numFactura":"GUA123"}', encoding="utf-8"
    )
    (o1 / "DEMANDA" / "vacio.txt").write_bytes(b"")
    (o1 / "DEMANDA" / "no_es_pdf.pdf").write_text("esto no es un pdf", encoding="utf-8")
    (o1 / "DEMANDA" / "ANEXOS" / "foto.jpg").write_bytes(b"\xff\xd8\xff\xe0" + b"0" * 100)
    with zipfile.ZipFile(o1 / "DEMANDA" / "D07_804006936_SOPORTES.1.zip", "w") as z:
        z.writestr("SOPORTES/HC_PACIENTE_ADENTRO.pdf", _pdf_escaneado())
        z.writestr(
            "SOPORTES/FEV_804006936_GUA123.pdf",
            _pdf_con_texto("FACTURA GUA123 DE PRUEBA, CONSULTA"),
        )
        z.writestr("SOPORTES/roto.pdf", b"%PDF-1.4 de prueba")
        z.writestr("SOPORTES/otro.zip", _zip_de_adentro())
    return o1, o2


def _correr(o1, o2, destino, *mas) -> int:
    return rc.main(
        [
            "--origen",
            str(o1),
            "--origen",
            str(o2),
            "--destino",
            str(destino),
            "--muestra-lectura-mb",
            "1",
            *mas,
        ]
    )


def _base(destino: Path) -> sqlite3.Connection:
    return sqlite3.connect(destino / "14_BASE_DE_DATOS" / rc.NOMBRE_BASE)


def _resumen(destino: Path) -> str:
    resumenes = sorted((destino / "00_CONTROL_Y_BITACORA").glob("RESUMEN_PARA_EL_CHAT_*.txt"))
    assert resumenes
    return resumenes[-1].read_text(encoding="utf-8")


# ═══════════════════════════════════════════════════════════════════════
#  1 · Los originales no se tocan (GC-02)
# ═══════════════════════════════════════════════════════════════════════


def test_los_originales_quedan_identicos(origenes, tmp_path):
    o1, o2 = origenes
    antes = (_foto(o1), _foto(o2))
    assert _correr(o1, o2, tmp_path / "AUDITORIA") == 0
    assert (_foto(o1), _foto(o2)) == antes


def test_con_el_destino_dentro_de_un_origen_no_escribe_nada(origenes, capsys):
    o1, o2 = origenes
    antes = _foto(o1)
    assert _correr(o1, o2, o1 / "AUDITORIA") == 2
    assert _foto(o1) == antes
    assert "queda dentro del origen" in capsys.readouterr().out


def test_con_un_origen_dentro_del_destino_no_sigue(origenes, tmp_path):
    o1, o2 = origenes
    assert _correr(o1, o2, tmp_path) == 2


def test_un_origen_dentro_del_otro_no_se_cuenta_dos_veces(origenes, tmp_path):
    o1, _o2 = origenes
    assert _correr(o1, o1 / "FACTURAS", tmp_path / "AUDITORIA") == 2


def test_un_origen_que_no_existe_no_crea_el_destino(origenes, tmp_path):
    o1, _o2 = origenes
    destino = tmp_path / "AUDITORIA"
    assert _correr(o1, tmp_path / "no_existe", destino) == 2
    assert not destino.exists()


# ═══════════════════════════════════════════════════════════════════════
#  2 · El destino y el inventario
# ═══════════════════════════════════════════════════════════════════════


def test_crea_las_15_carpetas_y_los_entregables_de_esta_etapa(origenes, tmp_path):
    o1, o2 = origenes
    destino = tmp_path / "AUDITORIA"
    assert _correr(o1, o2, destino) == 0
    assert {c.name for c in destino.iterdir()} == set(rc.CARPETAS_DESTINO)
    assert list((destino / "01_INVENTARIO_DOCUMENTAL").glob("INVENTARIO_INICIAL_*.xlsx"))
    assert (destino / "00_CONTROL_Y_BITACORA" / "BITACORA_PROCESAMIENTO.md").exists()
    copia = list((destino / "13_HERRAMIENTAS_Y_SCRIPTS").glob("reconocimiento_*.py"))
    assert len(copia) == 1
    assert copia[0].read_bytes() == Path(rc.__file__).read_bytes()


def test_el_inventario_cuenta_lo_que_hay_y_reconoce_el_tipo(origenes, tmp_path):
    o1, o2 = origenes
    destino = tmp_path / "AUDITORIA"
    assert _correr(o1, o2, destino) == 0
    con = _base(destino)
    por_origen = dict(con.execute("SELECT origen, COUNT(*) FROM archivos GROUP BY origen"))
    assert por_origen == {1: 7, 2: 1}
    tipos = dict(con.execute("SELECT nombre, tipo FROM archivos"))
    assert tipos["GUA123.pdf"] == "PDF"
    assert tipos["GUA123.xml"] == "XML_FACTURA_ELECTRONICA"
    assert tipos["GUA123_rips.json"] == "JSON_RIPS"
    assert tipos["vacio.txt"] == "VACIO"
    assert tipos["foto.jpg"] == "IMAGEN"
    assert tipos["D07_804006936_SOPORTES.1.zip"] == "ZIP"
    no_coinciden = [
        n for (n,) in con.execute("SELECT nombre FROM archivos WHERE extension_no_coincide=1")
    ]
    assert no_coinciden == ["no_es_pdf.pdf"]
    estados = {e for (e,) in con.execute("SELECT DISTINCT estado FROM archivos")}
    assert estados == {"INVENTARIADO"}


def test_los_zip_se_leen_por_dentro_sin_descomprimir(origenes, tmp_path):
    o1, o2 = origenes
    destino = tmp_path / "AUDITORIA"
    assert _correr(o1, o2, destino) == 0
    con = _base(destino)
    adentro = sorted(n for (n,) in con.execute("SELECT nombre_interno FROM zip_miembros"))
    assert adentro == [
        "SOPORTES/FEV_804006936_GUA123.pdf",
        "SOPORTES/HC_PACIENTE_ADENTRO.pdf",
        "SOPORTES/otro.zip",
        "SOPORTES/roto.pdf",
    ]
    for nombre in (*_ADENTRO, "nota.txt"):
        assert not list(tmp_path.rglob(nombre)), nombre


def test_la_muestra_de_pdf_separa_el_texto_digital_del_escaneado(origenes, tmp_path):
    o1, o2 = origenes
    destino = tmp_path / "AUDITORIA"
    assert _correr(o1, o2, destino) == 0
    con = _base(destino)
    muestra = dict(
        con.execute(
            "SELECT a.nombre, m.paginas_con_texto FROM muestra_pdf_paginas m "
            "JOIN archivos a ON a.id = m.archivo_id WHERE m.nombre_interno = ''"
        )
    )
    assert muestra == {"GUA123.pdf": 1, _NOMBRE_DE_PACIENTE: 0}
    resumen = _resumen(destino)
    # Sueltos: 1 de 2 escaneado. Dentro del ZIP: 1 de 3 (otro tiene texto y el
    # tercero está dañado).
    assert re.search(r"escaneados \(ninguna página con texto\)\s+1 \(50 %\)\s+1 \(33 %\)", resumen)
    assert re.search(r"dañados o que no abren\s+0 \(0 %\)\s+1 \(33 %\)", resumen)
    # Los 2 sueltos se miraron todos: sus páginas están contadas. Del ZIP, uno está
    # dañado y sus páginas no se saben: el total es un estimado.
    assert re.search(r"páginas en total\s+2 \(contadas\)\s+≈ 3", resumen)


def test_la_muestra_mira_tambien_los_pdf_de_adentro_de_los_zip(origenes, tmp_path):
    """El caso real del 19-11: 35 PDF sueltos y 26.385 dentro de los ZIP. La muestra
    tiene que mirar los de adentro, leyéndolos en memoria, sin dejar copia."""
    o1, o2 = origenes
    antes = (_foto(o1), _foto(o2))
    destino = tmp_path / "AUDITORIA"
    assert _correr(o1, o2, destino) == 0
    con = _base(destino)
    adentro = {
        n: (pags, con_texto, error)
        for n, pags, con_texto, error in con.execute(
            "SELECT nombre_interno, paginas, paginas_con_texto, error FROM muestra_pdf_paginas "
            "WHERE nombre_interno <> ''"
        )
    }
    assert adentro["SOPORTES/FEV_804006936_GUA123.pdf"] == (1, 1, None)
    assert adentro["SOPORTES/HC_PACIENTE_ADENTRO.pdf"] == (1, 0, None)
    assert adentro["SOPORTES/roto.pdf"][2]  # dañado: queda el error, no se cae
    assert re.search(r"revisados\s+2 de 2\s+3 de 3", _resumen(destino))
    for nombre in (*_ADENTRO, "nota.txt"):
        assert not list(tmp_path.rglob(nombre)), nombre
    assert (_foto(o1), _foto(o2)) == antes


def test_los_zip_de_adentro_se_listan_en_memoria(origenes, tmp_path):
    o1, o2 = origenes
    destino = tmp_path / "AUDITORIA"
    assert _correr(o1, o2, destino) == 0
    con = _base(destino)
    filas = sorted(
        con.execute("SELECT zip_interno, nombre_interno, extension FROM zip_en_zip_miembros")
    )
    assert filas == [
        ("SOPORTES/otro.zip", "EPI_804006936_GUA123.pdf", "pdf"),
        ("SOPORTES/otro.zip", "nota.txt", "txt"),
    ]
    assert "ZIP de adentro, leídos en memoria: 1 · traen 2 archivos" in _resumen(destino)
    assert not list(tmp_path.rglob("EPI_804006936_GUA123.pdf"))


def test_el_resumen_cuenta_los_xml_de_factura_y_los_rips(origenes, tmp_path):
    o1, o2 = origenes
    destino = tmp_path / "AUDITORIA"
    assert _correr(o1, o2, destino) == 0
    assert (
        "FACTURAS ELECTRÓNICAS EN XML Y RIPS EN JSON: 2 sueltos (por su contenido)"
        " · 0 XML o JSON dentro de los ZIP" in _resumen(destino)
    )


# ═══════════════════════════════════════════════════════════════════════
#  3 · Privacidad (GC-03): el resumen trae cifras, no nombres
# ═══════════════════════════════════════════════════════════════════════


def test_el_resumen_para_el_chat_no_trae_nombres_de_archivo(origenes, tmp_path, capsys):
    o1, o2 = origenes
    destino = tmp_path / "AUDITORIA"
    assert _correr(o1, o2, destino) == 0
    pantalla = capsys.readouterr().out
    for texto in (_resumen(destino), pantalla):
        for nombre in (
            "JUAN",
            "PEREZ",
            "HC_PACIENTE",
            "ADENTRO",
            "GUA123",
            "804006936",
            "D07_",
            "nota",
            "roto",
        ):
            assert nombre not in texto, nombre
    # La forma de los nombres sí sale, y los códigos de soporte que el motor conoce.
    resumen = _resumen(destino)
    assert "FEV_999999999_AAA999.pdf" in resumen
    assert "A99_999999999_AAAAAAAA.9.zip" in resumen
    assert (
        "código de soporte al comienzo del nombre, dentro de los ZIP: EPI 1 · FEV 1 · HC 1"
        " · sin código conocido: 3" in resumen
    )
    # Lo detallado sí queda en la base, en el PC.
    con = _base(destino)
    assert (
        con.execute(
            "SELECT COUNT(*) FROM archivos WHERE nombre=?", (_NOMBRE_DE_PACIENTE,)
        ).fetchone()[0]
        == 1
    )


def test_buscar_lista_solo_lo_que_se_pide(origenes, tmp_path):
    o1, o2 = origenes
    destino = tmp_path / "AUDITORIA"
    assert _correr(o1, o2, destino, "--buscar", "*804006936_SOPORTES*") == 0
    resumen = _resumen(destino)
    assert "D07_804006936_SOPORTES.1.zip" in resumen
    assert "JUAN" not in resumen


# ═══════════════════════════════════════════════════════════════════════
#  4 · Se corta, sigue, y no sobrescribe
# ═══════════════════════════════════════════════════════════════════════


def test_se_puede_cortar_y_sigue_donde_quedo(origenes, tmp_path, monkeypatch):
    o1, o2 = origenes
    destino = tmp_path / "AUDITORIA"
    original = rc._fila_de_archivo
    llamadas = {"n": 0}

    def se_corta(*args, **kwargs):
        llamadas["n"] += 1
        if llamadas["n"] == 4:
            raise KeyboardInterrupt
        return original(*args, **kwargs)

    monkeypatch.setattr(rc, "_fila_de_archivo", se_corta)
    monkeypatch.setattr(rc, "LOTE", 1)  # que lo leído antes del corte ya esté guardado
    assert _correr(o1, o2, destino) == 130
    con = _base(destino)
    a_medias = con.execute("SELECT COUNT(*) FROM archivos").fetchone()[0]
    assert 0 < a_medias < 8
    assert con.execute("SELECT resultado FROM ejecuciones").fetchone()[0].startswith("cortado")
    monkeypatch.setattr(rc, "_fila_de_archivo", original)
    assert _correr(o1, o2, destino) == 0
    assert con.execute("SELECT COUNT(*) FROM archivos").fetchone()[0] == 8


def test_volver_a_correrlo_no_repite_ni_sobrescribe(origenes, tmp_path):
    o1, o2 = origenes
    destino = tmp_path / "AUDITORIA"
    assert _correr(o1, o2, destino) == 0
    assert _correr(o1, o2, destino) == 0
    con = _base(destino)
    assert con.execute("SELECT COUNT(*) FROM archivos").fetchone()[0] == 8
    assert con.execute("SELECT COUNT(*) FROM zip_miembros").fetchone()[0] == 4
    assert con.execute("SELECT COUNT(*) FROM zip_en_zip_miembros").fetchone()[0] == 2
    assert con.execute("SELECT COUNT(*) FROM muestra_pdf_paginas").fetchone()[0] == 5
    assert len(list((destino / "00_CONTROL_Y_BITACORA").glob("RESUMEN_PARA_EL_CHAT_*.txt"))) == 2
    assert len(list((destino / "01_INVENTARIO_DOCUMENTAL").glob("INVENTARIO_INICIAL_*.xlsx"))) == 2
    bitacora = (destino / "00_CONTROL_Y_BITACORA" / "BITACORA_PROCESAMIENTO.md").read_text(
        encoding="utf-8"
    )
    assert bitacora.count("Etapa 1: reconocimiento") == 2


def test_una_base_de_la_version_anterior_sigue_sin_volver_a_abrir_los_archivos(
    origenes, tmp_path, monkeypatch
):
    """En el PC ya está la base del 19-11 (versión 2026-11-18). Volver a correr con
    la versión nueva no repite el inventario de 4.495 archivos (tardó 38 minutos):
    solo hace lo que falta."""
    o1, o2 = origenes
    destino = tmp_path / "AUDITORIA"
    assert _correr(o1, o2, destino) == 0
    con = _base(destino)
    con.executescript(
        "DROP TABLE muestra_pdf_paginas; DROP TABLE zip_en_zip_miembros; "
        "DROP TABLE zips_en_zip_listados; "
        "CREATE TABLE muestra_pdf (archivo_id INTEGER PRIMARY KEY, paginas INTEGER, "
        "paginas_revisadas INTEGER, paginas_con_texto INTEGER, protegido INTEGER, error TEXT); "
        "INSERT INTO muestra_pdf VALUES (1, 1, 1, 1, 0, NULL);"
    )
    con.commit()

    def no_se_vuelve_a_abrir(*args, **kwargs):
        raise AssertionError("se volvió a abrir un archivo ya inventariado")

    monkeypatch.setattr(rc, "_fila_de_archivo", no_se_vuelve_a_abrir)
    assert _correr(o1, o2, destino) == 0
    assert con.execute("SELECT COUNT(*) FROM archivos").fetchone()[0] == 8
    assert con.execute("SELECT COUNT(*) FROM muestra_pdf_paginas").fetchone()[0] == 5
    assert con.execute("SELECT COUNT(*) FROM zip_en_zip_miembros").fetchone()[0] == 2
    assert con.execute("SELECT * FROM muestra_pdf").fetchall() == [(1, 1, 1, 1, 0, None)]


def test_un_tercer_origen_se_agrega_sin_releer_los_otros(origenes, tmp_path, monkeypatch):
    """El 19-11 Yesid sumó una tercera carpeta, la del expediente digital. Se agrega
    al final de los --origen: los dos primeros conservan su número y no se releen."""
    o1, o2 = origenes
    o3 = tmp_path / "EXPEDIENTE DIGITAL 68001_PRUEBA"
    o3.mkdir()
    (o3 / "01Demanda.pdf").write_bytes(_pdf_con_texto("DEMANDA DE PRUEBA CONTRA UNA EPS INVENTADA"))
    destino = tmp_path / "AUDITORIA"
    assert _correr(o1, o2, destino) == 0
    original = rc._fila_de_archivo
    abiertos = []

    def contar(raiz_larga, rel, entrada, numero):
        abiertos.append(numero)
        return original(raiz_larga, rel, entrada, numero)

    monkeypatch.setattr(rc, "_fila_de_archivo", contar)
    assert _correr(o1, o2, destino, "--origen", str(o3)) == 0
    assert abiertos == [3]
    con = _base(destino)
    assert dict(con.execute("SELECT origen, COUNT(*) FROM archivos GROUP BY origen")) == {
        1: 7,
        2: 1,
        3: 1,
    }
    resumen = _resumen(destino)
    assert f"ORIGEN 3: {o3}" in resumen
    assert re.search(r"revisados\s+3 de 3", resumen)


def test_los_origenes_en_otro_orden_no_se_mezclan(origenes, tmp_path, capsys):
    o1, o2 = origenes
    destino = tmp_path / "AUDITORIA"
    assert _correr(o1, o2, destino) == 0
    assert _correr(o2, o1, destino) == 2
    assert "mismo orden de --origen" in capsys.readouterr().out


def test_el_inventario_sale_en_orden_de_nombre_en_cualquier_disco(tmp_path, monkeypatch):
    """18-12-2026: cada disco entrega los archivos en su propio orden. NTFS, el del PC, los da
    por nombre; el ext4 del CI de GitHub, en uno que cambia de máquina en máquina. De ese
    orden dependían cuál de dos copias idénticas se lee y qué «3 primeros» renglones salen en
    el informe, y dos pruebas caían solo en GitHub (PR #1572). El reconocimiento los guarda
    siempre en orden de nombre, sin distinguir mayúsculas, como NTFS: aquí, con un disco que
    los entrega al revés."""
    o1, o2 = tmp_path / "origen1", tmp_path / "origen2"
    o1.mkdir()
    o2.mkdir()
    for nombre in ("b.txt", "A.txt", "c.txt", "Ñandú.txt", "10.txt", "2.txt"):
        (o1 / nombre).write_text("x", encoding="utf-8")
    (o2 / "solo.txt").write_text("x", encoding="utf-8")
    real = os.scandir

    class AlReves:
        """Un disco que entrega los archivos al revés del orden de nombre."""

        def __init__(self, ruta):
            with real(ruta) as it:
                self._entradas = iter(sorted(it, key=lambda e: e.name, reverse=True))

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def __iter__(self):
            return self

        def __next__(self):
            return next(self._entradas)

        def close(self):
            pass

    monkeypatch.setattr(rc.os, "scandir", AlReves)
    destino = tmp_path / "AUDITORIA"
    assert _correr(o1, o2, destino) == 0
    con = _base(destino)
    try:
        guardados = [
            n for (n,) in con.execute("SELECT nombre FROM archivos WHERE origen = 1 ORDER BY id")
        ]
    finally:
        con.close()
    assert guardados == ["10.txt", "2.txt", "A.txt", "b.txt", "c.txt", "Ñandú.txt"]


# ═══════════════════════════════════════════════════════════════════════
#  5 · Las piezas
# ═══════════════════════════════════════════════════════════════════════


@pytest.mark.parametrize(
    ("cabeza", "ext", "tipo"),
    [
        (b"%PDF-1.7", "pdf", "PDF"),
        (b"PK\x03\x04", "xlsx", "EXCEL"),
        (b"PK\x03\x04", "zip", "ZIP"),
        (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1", "msg", "CORREO"),
        (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1", "doc", "WORD"),
        (b"\x89PNG\r\n", "png", "IMAGEN"),
        (b"II*\x00", "tif", "IMAGEN"),
        (b"Rar!\x1a\x07", "rar", "RAR"),
        (b'<?xml version="1.0"?><AttachedDocument>', "xml", "XML_FACTURA_ELECTRONICA"),
        (b'<?xml version="1.0"?><ApplicationResponse>', "xml", "XML_RESPUESTA_DIAN"),
        (b"<html><body>", "xls", "HTML"),
        (b'{"numFactura": "1"}', "json", "JSON_RIPS"),
        (b"", "pdf", "VACIO"),
        (b"hola", "txt", "TEXTO"),
        (b"\x00\x01", "bin", "DESCONOCIDO"),
    ],
)
def test_tipo_por_contenido(cabeza, ext, tipo):
    assert rc.tipo_por_contenido(cabeza, ext) == tipo


@pytest.mark.parametrize(
    ("tipo", "ext", "no_coincide"),
    [
        ("PDF", "pdf", False),
        ("DESCONOCIDO", "pdf", True),
        ("HTML", "xls", True),
        ("EXCEL", "xlsx", False),
        ("ZIP", "pdf", True),
        ("VACIO", "pdf", False),
        ("XML", "xml", False),
        ("TEXTO", "csv", False),
    ],
)
def test_extension_no_coincide(tipo, ext, no_coincide):
    assert rc.extension_no_coincide(tipo, ext) is no_coincide


def test_esta_dentro(tmp_path):
    assert rc.esta_dentro(tmp_path / "a" / "b", tmp_path / "a")
    assert rc.esta_dentro(tmp_path / "a", tmp_path / "a")
    assert not rc.esta_dentro(tmp_path / "ab", tmp_path / "a")


def test_las_herramientas_no_revientan_sin_programas(monkeypatch):
    monkeypatch.setattr(rc.shutil, "which", lambda *_a, **_k: None)
    ambiente = rc.herramientas()
    assert set(ambiente["externos"]) >= {"Tesseract (OCR)", "Ghostscript", "7-Zip"}
    assert all(v is None for v in ambiente["externos"].values())
    assert "PyMuPDF" in ambiente["modulos"]


def test_el_bot_de_windows_busca_el_python_del_motor_y_conserva_crlf():
    crudo = (RAIZ / "tools" / "RECONOCIMIENTO_AUDITORIA.cmd").read_bytes()
    assert not crudo.replace(b"\r\n", b"").count(b"\n")
    texto = crudo.decode("utf-8")
    assert "venv\\Scripts\\python.exe" in texto
    assert "tools\\auditoria_documental\\reconocimiento.py %*" in texto
    assert "sesion normal" in texto.lower()


@pytest.mark.parametrize(
    "nombre, forma",
    [
        ("D07_804006936_SOPORTES.1.zip", "A99_999999999_AAAAAAAA.9.zip"),
        ("SOPORTES/FEV_804006936_GUA123.pdf", "FEV_999999999_AAA999.pdf"),
        (_NOMBRE_DE_PACIENTE, "AAAA AAAAA HC.pdf"),
        ("hev-1.PDF", "HEV-9.pdf"),
        ("Epicrisis Ñoño.pdf", "AAAAAAAAA AAAA.pdf"),
        ("sin_extension", "AAA_AAAAAAAAA"),
        ("FEVX_1.pdf", "AAAA_9.pdf"),
        ("CARPETA\\HAM_1.pdf", "HAM_9.pdf"),
    ],
)
def test_la_forma_del_nombre_no_dice_el_nombre(nombre, forma):
    assert rc.forma_del_nombre(nombre) == forma


@pytest.mark.parametrize(
    "nombre, codigo",
    [
        ("SOPORTES/FEV_804006936_GUA123.pdf", "FEV"),
        ("HC_538275.pdf", "HC"),
        ("hev 1.pdf", "HEV"),
        ("JUAN_PEREZ.pdf", None),
        ("FEVX_1.pdf", None),
    ],
)
def test_el_codigo_de_soporte_del_comienzo(nombre, codigo):
    assert rc.codigo_del_comienzo(nombre) == codigo


def test_los_codigos_de_soporte_son_los_que_el_motor_conoce():
    """La herramienta no importa el motor (se copia sola al destino), así que lleva
    su propia lista. Tiene que ser la misma de extractor_folios."""
    sys.path.insert(0, str(RAIZ))
    from app.services.extractor_folios import _CLASE_POR_PREFIJO

    assert set(rc._CODIGOS_DE_SOPORTE) == set(_CLASE_POR_PREFIJO)


@pytest.mark.parametrize(
    "total, paginas",
    [(0, []), (1, [0]), (3, [0, 1, 2]), (6, [0, 1, 2, 3, 4, 5]), (100, [0, 20, 40, 59, 79, 99])],
)
def test_las_paginas_que_se_miran_van_repartidas(total, paginas):
    assert rc.paginas_a_mirar(total) == paginas


def test_el_total_estimado_y_su_rango():
    assert rc.total_estimado([], 10) is None
    assert rc.total_estimado([10, 20], 2) == (30, 30, 30)  # toda la población: exacto
    assert rc.total_estimado([5], 10) == (50, None, None)  # un dato: sin rango
    total, bajo, alto = rc.total_estimado([10, 20, 30, 40], 100)
    assert total == 2500
    assert bajo == pytest.approx(1254.1, abs=0.5)
    assert alto == pytest.approx(3745.9, abs=0.5)
