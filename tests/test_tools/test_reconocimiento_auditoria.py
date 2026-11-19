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
"""

from __future__ import annotations

import hashlib
import os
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
    doc = pymupdf.open()
    doc.new_page().insert_text(
        (72, 72), "FACTURA ELECTRONICA DE VENTA GUA123 VALOR $ 1.500.000 CONSULTA", fontsize=11
    )
    doc.save(o1 / "FACTURAS" / "GUA123.pdf")
    doc = pymupdf.open()
    pagina = doc.new_page()
    imagen = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 40, 40), 0)
    imagen.clear_with(200)
    pagina.insert_image(pagina.rect, pixmap=imagen)
    doc.save(o2 / "HISTORIAS" / _NOMBRE_DE_PACIENTE)  # escaneada: sin texto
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
        z.writestr("SOPORTES/HC_PACIENTE_ADENTRO.pdf", b"%PDF-1.4 de prueba")
        z.writestr("SOPORTES/otro.zip", b"PK\x05\x06" + b"\0" * 18)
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
    assert adentro == ["SOPORTES/HC_PACIENTE_ADENTRO.pdf", "SOPORTES/otro.zip"]
    for carpeta in (o1, o2, destino):
        assert not list(carpeta.rglob("HC_PACIENTE_ADENTRO.pdf"))


def test_la_muestra_de_pdf_separa_el_texto_digital_del_escaneado(origenes, tmp_path):
    o1, o2 = origenes
    destino = tmp_path / "AUDITORIA"
    assert _correr(o1, o2, destino) == 0
    con = _base(destino)
    muestra = dict(
        con.execute(
            "SELECT a.nombre, m.paginas_con_texto FROM muestra_pdf m JOIN archivos a ON a.id = m.archivo_id"
        )
    )
    assert muestra == {"GUA123.pdf": 1, _NOMBRE_DE_PACIENTE: 0}
    assert "escaneados (sin texto, necesitan OCR): 50 %" in _resumen(destino)


# ═══════════════════════════════════════════════════════════════════════
#  3 · Privacidad (GC-03): el resumen trae cifras, no nombres
# ═══════════════════════════════════════════════════════════════════════


def test_el_resumen_para_el_chat_no_trae_nombres_de_archivo(origenes, tmp_path, capsys):
    o1, o2 = origenes
    destino = tmp_path / "AUDITORIA"
    assert _correr(o1, o2, destino) == 0
    pantalla = capsys.readouterr().out
    for texto in (_resumen(destino), pantalla):
        for nombre in ("JUAN", "PEREZ", "HC_PACIENTE", "GUA123", "D07_804006936"):
            assert nombre not in texto, nombre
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
    assert con.execute("SELECT COUNT(*) FROM zip_miembros").fetchone()[0] == 2
    assert len(list((destino / "00_CONTROL_Y_BITACORA").glob("RESUMEN_PARA_EL_CHAT_*.txt"))) == 2
    assert len(list((destino / "01_INVENTARIO_DOCUMENTAL").glob("INVENTARIO_INICIAL_*.xlsx"))) == 2
    bitacora = (destino / "00_CONTROL_Y_BITACORA" / "BITACORA_PROCESAMIENTO.md").read_text(
        encoding="utf-8"
    )
    assert bitacora.count("Etapa 1: reconocimiento") == 2


def test_los_origenes_en_otro_orden_no_se_mezclan(origenes, tmp_path, capsys):
    o1, o2 = origenes
    destino = tmp_path / "AUDITORIA"
    assert _correr(o1, o2, destino) == 0
    assert _correr(o2, o1, destino) == 2
    assert "mismo orden de --origen" in capsys.readouterr().out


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
