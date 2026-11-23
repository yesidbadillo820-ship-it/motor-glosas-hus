"""La etapa 2 de la auditoría Guane / Comparta: huellas, páginas y texto (19-11-2026).

Yesid la aprobó el 19-11-2026: «te autorizo para todo arranca con todo» (GC-08,
sección 5.12 de `docs/DECISIONES_DEL_AUDITOR.md`). La herramienta es
`tools/auditoria_documental/procesar.py` y corre sobre la base del reconocimiento.

Lo que se comprueba aquí, con carpetas inventadas (ningún paciente de verdad):
- los originales quedan idénticos y nada de adentro de los ZIP llega al disco;
- la huella SHA-256 de cada archivo y de cada documento de adentro es la de verdad;
- de cada PDF distinto se revisan todas las páginas, y su texto va a la base;
- una copia (misma huella) queda anotada como copia y no se revisa dos veces;
- la clase sale del nombre o de la carpeta, con las reglas del motor;
- el piloto procesa un solo ZIP y el resto sigue después, sin repetirlo;
- cortar a la mitad de un archivo no deja nada a medias;
- el resumen para el chat no trae nombres ni texto (GC-03);
- la huella de cada documento del expediente se compara con la que publica el
  índice de SAMAI.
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
import procesar as pr  # noqa: E402
import reconocimiento as rc  # noqa: E402

pymupdf = pytest.importorskip("pymupdf")

_PACIENTE = "JUAN PEREZ"
_TEXTO_FACTURA = "FACTURA ELECTRONICA DE VENTA GUA123 VALOR TOTAL 1.548.300 CONSULTA"


def _pdf(textos: list[str | None]) -> bytes:
    """Un PDF con una página por texto; None es una página escaneada (solo imagen)."""
    doc = pymupdf.open()
    for texto in textos:
        pagina = doc.new_page()
        if texto is None:
            imagen = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 40, 40), 0)
            imagen.clear_with(200)
            pagina.insert_image(pagina.rect, pixmap=imagen)
        else:
            pagina.insert_text((72, 72), texto, fontsize=11)
    return doc.tobytes()


def _pdf_con_clave() -> bytes:
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), "DOCUMENTO CON CLAVE DE PRUEBA", fontsize=11)
    return doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="dueno", user_pw="clave")


def _zip(miembros: dict[str, bytes]) -> bytes:
    datos = io.BytesIO()
    with zipfile.ZipFile(datos, "w") as z:
        for nombre, contenido in miembros.items():
            z.writestr(zipfile.ZipInfo(nombre, date_time=(2021, 9, 20, 10, 30, 0)), contenido)
    return datos.getvalue()


_SOPORTES = _pdf(["EPICRISIS DE PRUEBA DEL PACIENTE INVENTADO, INGRESO Y EGRESO", None, None])


@pytest.fixture
def auditoria(tmp_path):
    """Dos orígenes inventados, ya pasados por el reconocimiento."""
    o1, o2 = tmp_path / "origen1", tmp_path / "origen2"
    (o1 / "SoportesDetalle").mkdir(parents=True)
    (o2 / "Documentos").mkdir(parents=True)
    # Dos ZIP con el mismo PDF de soportes adentro (una copia), como en el caso real.
    (o1 / "D07_804006936_RADICACION_CUENTAS (1).zip").write_bytes(
        _zip(
            {
                "RADICACION CUENTAS_1.pdf": _SOPORTES,
                "FEV_804006936_GUA123.pdf": _pdf([_TEXTO_FACTURA]),
                f"HISTORIA {_PACIENTE}.pdf": _pdf([None, None]),
                "roto.pdf": b"%PDF-1.4 de prueba",
                "con_clave.pdf": _pdf_con_clave(),
                "otro.zip": _zip(
                    {
                        "EPICRISIS/EPI_804006936_GUA124.pdf": _pdf(
                            ["EPICRISIS GUA124 PRUEBA INVENTADA"]
                        )
                    }
                ),
            }
        )
    )
    (o1 / "D07_804006936_RADICACION_CUENTAS (2).zip").write_bytes(
        _zip({"RADICACION CUENTAS_1.pdf": _SOPORTES, "AUTORIZACION 7.pdf": _pdf([None])})
    )
    (o1 / "SoportesDetalle" / "D07_804006936_162962.pdf").write_bytes(
        _pdf([None, "HOJA 2 CON TEXTO DIGITAL DE PRUEBA, MAS DE TREINTA"])
    )
    (o2 / "Documentos" / "Resolucion_RCG_PRUEBA.pdf").write_bytes(
        _pdf(
            [
                "RESOLUCION DE PRUEBA QUE CALIFICA LA ACREENCIA INVENTADA",
                "SEGUNDA HOJA DE LA RESOLUCION DE PRUEBA",
            ]
        )
    )
    (o2 / "D07_804006936.csv").write_text("factura;valor\nGUA123;1548300\n", encoding="utf-8")
    destino = tmp_path / "AUDITORIA"
    assert (
        rc.main(
            [
                "--origen",
                str(o1),
                "--origen",
                str(o2),
                "--destino",
                str(destino),
                "--muestra-lectura-mb",
                "1",
                "--sin-excel",
            ]
        )
        == 0
    )
    return o1, o2, destino


def _foto(carpeta: Path) -> dict:
    salida = {}
    for raiz, _carpetas, archivos in os.walk(carpeta):
        for a in archivos:
            p = os.path.join(raiz, a)
            st = os.stat(p)
            salida[p] = (
                st.st_size,
                st.st_mtime_ns,
                hashlib.sha256(Path(p).read_bytes()).hexdigest(),
            )
    return salida


def _base(destino: Path) -> sqlite3.Connection:
    return sqlite3.connect(destino / "14_BASE_DE_DATOS" / rc.NOMBRE_BASE)


def _resumen(destino: Path) -> str:
    r = sorted((destino / "00_CONTROL_Y_BITACORA").glob("RESUMEN_PARA_EL_CHAT_ETAPA2_*.txt"))
    assert r
    return r[-1].read_text(encoding="utf-8")


# ═══════════════════════════════════════════════════════════════════════
#  1 · Los originales no se tocan y nada se descomprime al disco
# ═══════════════════════════════════════════════════════════════════════


def test_los_originales_quedan_identicos_y_nada_sale_de_los_zip(auditoria, tmp_path):
    o1, o2, destino = auditoria
    antes = (_foto(o1), _foto(o2))
    assert pr.main(["--destino", str(destino)]) == 0
    assert (_foto(o1), _foto(o2)) == antes
    for nombre in (
        "RADICACION CUENTAS_1.pdf",
        "FEV_804006936_GUA123.pdf",
        "EPI_804006936_GUA124.pdf",
    ):
        assert not list(tmp_path.rglob(nombre)), nombre


def test_sin_la_base_del_reconocimiento_no_hace_nada(tmp_path, capsys):
    destino = tmp_path / "VACIO"
    destino.mkdir()
    assert pr.main(["--destino", str(destino)]) == 2
    assert "Primero se corre RECONOCIMIENTO_AUDITORIA" in capsys.readouterr().out
    assert list(destino.iterdir()) == []


def test_si_falta_un_origen_no_sigue(auditoria, capsys):
    o1, _o2, destino = auditoria
    o1.rename(o1.with_name("movido"))
    assert pr.main(["--destino", str(destino)]) == 2
    assert "no se encuentra el origen 1" in capsys.readouterr().out


# ═══════════════════════════════════════════════════════════════════════
#  2 · Las huellas, las páginas y el texto
# ═══════════════════════════════════════════════════════════════════════


def test_la_huella_de_cada_archivo_y_de_cada_documento_es_la_de_verdad(auditoria):
    o1, o2, destino = auditoria
    assert pr.main(["--destino", str(destino)]) == 0
    con = _base(destino)
    for nombre, sha, estado in con.execute("SELECT nombre, sha256, estado FROM archivos"):
        ruta = next(p for p in [*o1.rglob(nombre), *o2.rglob(nombre)])
        assert sha == hashlib.sha256(ruta.read_bytes()).hexdigest(), nombre
        assert estado == "PROCESADO"
    sha_fev = con.execute(
        "SELECT sha256 FROM documentos WHERE nombre='FEV_804006936_GUA123.pdf'"
    ).fetchone()[0]
    with zipfile.ZipFile(o1 / "D07_804006936_RADICACION_CUENTAS (1).zip") as z:
        assert sha_fev == hashlib.sha256(z.read("FEV_804006936_GUA123.pdf")).hexdigest()


def test_cada_pagina_queda_con_su_texto_o_para_ocr(auditoria):
    _o1, _o2, destino = auditoria
    assert pr.main(["--destino", str(destino)]) == 0
    con = _base(destino)
    paginas = con.execute(
        "SELECT p.pagina, p.con_texto, p.con_imagen, p.texto, p.metodo FROM paginas p "
        "JOIN documentos d ON d.id = p.documento_id WHERE d.nombre = 'RADICACION CUENTAS_1.pdf' "
        "ORDER BY p.pagina"
    ).fetchall()
    assert [(p, t, i) for p, t, i, _x, _m in paginas] == [(1, 1, 0), (2, 0, 1), (3, 0, 1)]
    assert "EPICRISIS DE PRUEBA" in paginas[0][3]
    assert {m for *_, m in paginas} == {"TEXTO_DIGITAL"}
    pags, con_texto = con.execute(
        "SELECT paginas, paginas_con_texto FROM documentos WHERE nombre = 'RADICACION CUENTAS_1.pdf' "
        "AND igual_a IS NULL"
    ).fetchone()
    assert (pags, con_texto) == (3, 1)


def test_el_buscador_encuentra_el_texto_de_las_paginas(auditoria):
    _o1, _o2, destino = auditoria
    assert pr.main(["--destino", str(destino)]) == 0
    con = _base(destino)
    hallados = con.execute(
        "SELECT d.nombre, t.pagina FROM paginas_texto t JOIN documentos d ON d.id = t.documento_id "
        "WHERE paginas_texto MATCH 'resolucion'"
    ).fetchall()
    assert ("Resolucion_RCG_PRUEBA.pdf", 1) in hallados


def test_una_copia_queda_anotada_y_no_se_revisa_dos_veces(auditoria):
    _o1, _o2, destino = auditoria
    assert pr.main(["--destino", str(destino)]) == 0
    con = _base(destino)
    filas = con.execute(
        "SELECT id, igual_a, paginas FROM documentos WHERE nombre = 'RADICACION CUENTAS_1.pdf' ORDER BY id"
    ).fetchall()
    assert len(filas) == 2
    (primero, igual_1, pags_1), (copia, igual_2, pags_2) = filas
    assert igual_1 is None and igual_2 == primero
    assert pags_1 == pags_2 == 3
    assert (
        con.execute("SELECT COUNT(*) FROM paginas WHERE documento_id=?", (copia,)).fetchone()[0]
        == 0
    )
    resumen = _resumen(destino)
    assert "copias de otro: 1" in resumen
    assert re.search(r"documentos: 1 grupos con el mismo contenido, 1 copias de más", resumen)


def test_lo_que_trae_problemas_queda_anotado_y_va_a_pendientes(auditoria):
    _o1, _o2, destino = auditoria
    assert pr.main(["--destino", str(destino)]) == 0
    con = _base(destino)
    roto = con.execute("SELECT error FROM documentos WHERE nombre='roto.pdf'").fetchone()[0]
    assert roto
    assert (
        con.execute("SELECT protegido FROM documentos WHERE nombre='con_clave.pdf'").fetchone()[0]
        == 1
    )
    pendientes = list(
        (destino / "12_PENDIENTES_DE_REVISION").glob("DOCUMENTOS_PENDIENTES_DE_REVISION_*.xlsx")
    )
    assert len(pendientes) == 1
    import openpyxl

    hoja = openpyxl.load_workbook(pendientes[0], read_only=True)["Pendientes"]
    que = {fila[0]: fila[5] for fila in hoja.iter_rows(min_row=2, values_only=True)}
    assert que["dañado o no abre"] == "roto.pdf"
    assert que["protegido con clave"] == "con_clave.pdf"


def test_los_zip_de_adentro_se_abren_en_memoria(auditoria):
    _o1, _o2, destino = auditoria
    assert pr.main(["--destino", str(destino)]) == 0
    con = _base(destino)
    nivel, ruta, clase, por = con.execute(
        "SELECT nivel, ruta_interna, clase, clase_por FROM documentos WHERE nombre='EPI_804006936_GUA124.pdf'"
    ).fetchone()
    assert nivel == 2
    assert ruta == "otro.zip!/EPICRISIS/EPI_804006936_GUA124.pdf"
    assert (clase, por) == ("epicrisis", "nombre")


def test_la_fecha_que_trae_cada_archivo_dentro_del_zip(auditoria):
    _o1, _o2, destino = auditoria
    assert pr.main(["--destino", str(destino)]) == 0
    con = _base(destino)
    fecha = con.execute(
        "SELECT fecha_en_zip FROM documentos WHERE nombre='FEV_804006936_GUA123.pdf'"
    ).fetchone()[0]
    assert fecha == "2021-09-20 10:30:00"
    assert re.search(r"2021-09\s+\d+", _resumen(destino))


# ═══════════════════════════════════════════════════════════════════════
#  3 · La clase, con las reglas del motor
# ═══════════════════════════════════════════════════════════════════════


def test_la_clase_sale_del_nombre_de_la_carpeta_o_del_texto(auditoria):
    _o1, _o2, destino = auditoria
    assert pr.main(["--destino", str(destino)]) == 0
    con = _base(destino)
    clases = {
        n: (c, p) for n, c, p in con.execute("SELECT nombre, clase, clase_por FROM documentos")
    }
    assert clases["FEV_804006936_GUA123.pdf"] == ("factura", "nombre")
    assert clases["AUTORIZACION 7.pdf"] == ("autorizacion", "nombre")
    assert clases[f"HISTORIA {_PACIENTE}.pdf"] == ("historia_clinica", "nombre")
    # «RADICACION CUENTAS_1.pdf» no dice qué es; su primera página empieza con EPICRISIS.
    assert clases["RADICACION CUENTAS_1.pdf"] == ("epicrisis", "comienzo de la primera página")


def test_la_clase_es_la_del_motor():
    from app.services.extractor_folios import _clase_del_soporte

    assert pr.el_clasificador() is _clase_del_soporte


# ═══════════════════════════════════════════════════════════════════════
#  4 · Piloto, cortar y seguir, y no repetir
# ═══════════════════════════════════════════════════════════════════════


def test_el_piloto_procesa_un_zip_y_estima_el_resto(auditoria):
    _o1, _o2, destino = auditoria
    assert pr.main(["--destino", str(destino), "--piloto", "1"]) == 0
    con = _base(destino)
    hechos = con.execute(
        "SELECT a.tipo FROM archivos_procesados p JOIN archivos a ON a.id = p.archivo_id"
    ).fetchall()
    assert hechos == [("ZIP",)]
    resumen = _resumen(destino)
    assert "PILOTO: 1 archivo(s)" in resumen
    assert "lo que falta" in resumen
    # Después, la corrida completa sigue con el resto y no repite el del piloto.
    assert pr.main(["--destino", str(destino)]) == 0
    assert con.execute("SELECT COUNT(*) FROM archivos_procesados").fetchone()[0] == 5
    assert (
        con.execute(
            "SELECT COUNT(*) FROM (SELECT archivo_id, ruta_interna, COUNT(*) n FROM documentos "
            "GROUP BY 1, 2 HAVING n > 1)"
        ).fetchone()[0]
        == 0
    )


def test_cortar_a_la_mitad_de_un_archivo_no_deja_nada_a_medias(auditoria, monkeypatch):
    _o1, _o2, destino = auditoria
    original = pr.leer_pdf
    llamadas = {"n": 0}

    def se_corta(*args, **kwargs):
        llamadas["n"] += 1
        if llamadas["n"] == 2:
            raise KeyboardInterrupt
        return original(*args, **kwargs)

    monkeypatch.setattr(pr, "leer_pdf", se_corta)
    assert pr.main(["--destino", str(destino)]) == 130
    con = _base(destino)
    # El archivo que se estaba procesando no dejó documentos ni páginas.
    sueltos = con.execute(
        "SELECT COUNT(*) FROM documentos d LEFT JOIN archivos_procesados p ON p.archivo_id = d.archivo_id "
        "WHERE p.archivo_id IS NULL"
    ).fetchone()[0]
    assert sueltos == 0
    monkeypatch.setattr(pr, "leer_pdf", original)
    assert pr.main(["--destino", str(destino)]) == 0
    assert con.execute("SELECT COUNT(*) FROM archivos_procesados").fetchone()[0] == 5
    # 7 del primer ZIP (con el de su ZIP de adentro), 2 del segundo, 2 PDF sueltos y el CSV.
    assert con.execute("SELECT COUNT(*) FROM documentos").fetchone()[0] == 12


def test_volver_a_correrlo_no_repite_ni_sobrescribe(auditoria):
    _o1, _o2, destino = auditoria
    assert pr.main(["--destino", str(destino)]) == 0
    con = _base(destino)
    documentos = con.execute("SELECT COUNT(*) FROM documentos").fetchone()[0]
    paginas = con.execute("SELECT COUNT(*) FROM paginas").fetchone()[0]
    assert pr.main(["--destino", str(destino)]) == 0
    assert con.execute("SELECT COUNT(*) FROM documentos").fetchone()[0] == documentos
    assert con.execute("SELECT COUNT(*) FROM paginas").fetchone()[0] == paginas
    inventarios = list((destino / "01_INVENTARIO_DOCUMENTAL").glob("INVENTARIO_DOCUMENTAL_*.xlsx"))
    assert len(inventarios) == 2
    bitacora = (destino / "00_CONTROL_Y_BITACORA" / "BITACORA_PROCESAMIENTO.md").read_text(
        encoding="utf-8"
    )
    assert bitacora.count("Etapa 2: huellas, páginas y texto digital") == 2


def test_un_archivo_grande_se_lee_por_partes_y_da_la_misma_huella(auditoria, monkeypatch):
    o1, _o2, destino = auditoria
    monkeypatch.setattr(rc, "TOPE_EN_MEMORIA", 10)  # todo pasa de 10 bytes
    assert pr.main(["--destino", str(destino)]) == 0
    con = _base(destino)
    nombre = "D07_804006936_RADICACION_CUENTAS (2).zip"
    sha = con.execute("SELECT sha256 FROM archivos WHERE nombre=?", (nombre,)).fetchone()[0]
    assert sha == hashlib.sha256((o1 / nombre).read_bytes()).hexdigest()
    # Lo de adentro que pasa del tope no se lee en memoria: queda anotado, no se cae.
    assert (
        con.execute(
            "SELECT COUNT(*) FROM documentos WHERE error='muy grande para leerlo en memoria'"
        ).fetchone()[0]
        > 0
    )


# ═══════════════════════════════════════════════════════════════════════
#  5 · Privacidad y entregables
# ═══════════════════════════════════════════════════════════════════════


def test_el_resumen_para_el_chat_no_trae_nombres_ni_texto(auditoria, capsys):
    _o1, _o2, destino = auditoria
    assert pr.main(["--destino", str(destino)]) == 0
    pantalla = capsys.readouterr().out
    for texto in (_resumen(destino), pantalla):
        for prohibido in (
            "JUAN",
            "PEREZ",
            "GUA123",
            "804006936",
            "RADICACION",
            "EPICRISIS DE PRUEBA",
            "Resolucion",
        ):
            assert prohibido not in texto, prohibido


def test_entrega_el_inventario_documental_con_sus_hojas(auditoria):
    _o1, _o2, destino = auditoria
    assert pr.main(["--destino", str(destino)]) == 0
    import openpyxl

    inventario = list((destino / "01_INVENTARIO_DOCUMENTAL").glob("INVENTARIO_DOCUMENTAL_*.xlsx"))
    assert len(inventario) == 1
    libro = openpyxl.load_workbook(inventario[0], read_only=True)
    assert libro.sheetnames == ["Resumen", "Archivos", "Documentos", "Huellas_SAMAI", "Duplicados"]
    copias = list(libro["Duplicados"].iter_rows(min_row=2, values_only=True))
    assert len(copias) == 2
    copia = list((destino / "13_HERRAMIENTAS_Y_SCRIPTS").glob("procesar_*.py"))
    assert len(copia) == 1
    assert copia[0].read_bytes() == Path(pr.__file__).read_bytes()


def test_el_bot_de_windows_corre_en_sesion_normal_y_conserva_crlf():
    cmd = RAIZ / "tools" / "PROCESAR_AUDITORIA.cmd"
    contenido = cmd.read_bytes()
    assert b"\r\n" in contenido and b"\n" not in contenido.replace(b"\r\n", b"")
    texto = contenido.decode("utf-8", errors="replace")
    assert "venv\\Scripts\\python.exe" in texto
    assert "tools\\auditoria_documental\\procesar.py" in texto
    assert "sesion normal" in texto.lower()
    assert "pause" in texto.lower()


def test_las_huellas_del_indice_del_expediente(tmp_path):
    """El índice de SAMAI (`Listado_*.xlsx`) trae una huella por documento, en la
    columna «Certificado». Se compara con la que saca el PC."""
    import openpyxl

    o = tmp_path / "EXPEDIENTE DIGITAL PRUEBA"
    (o / "Cuaderno principal").mkdir(parents=True)
    auto = _pdf(["AUTO QUE ADMITE LA DEMANDA DE PRUEBA, INVENTADO"])
    (o / "Cuaderno principal" / "006_AUTO.pdf").write_bytes(auto)
    (o / "Cuaderno principal" / "010_CONTESTACION.pdf").write_bytes(
        _pdf(["CONTESTACION DE PRUEBA, INVENTADA PARA LA PRUEBA"])
    )
    libro = openpyxl.Workbook()
    hoja = libro.active
    hoja.title = "Índice"
    hoja.append(["Nombre Archivo", "Certificado", "CantidadFirmantes"])
    hoja.append(["Cuaderno principal/006_AUTO.pdf", hashlib.sha256(auto).hexdigest().upper(), 1])
    hoja.append(["Cuaderno principal/010_CONTESTACION.pdf", "0" * 64, 1])
    hoja.append(["Cuaderno principal/001_DEMANDA.pdf", "1" * 64, 1])
    libro.save(o / "Listado_PRUEBA.xlsx")
    destino = tmp_path / "AUDITORIA"
    argumentos = ["--origen", str(o), "--destino", str(destino), "--muestra-lectura-mb", "1"]
    assert rc.main([*argumentos, "--sin-excel"]) == 0
    assert pr.main(["--destino", str(destino)]) == 0
    con = _base(destino)
    assert dict(con.execute("SELECT nombre_en_indice, coincide FROM huellas_oficiales")) == {
        "Cuaderno principal/006_AUTO.pdf": 1,
        "Cuaderno principal/010_CONTESTACION.pdf": 0,
        "Cuaderno principal/001_DEMANDA.pdf": None,
    }
    assert (
        "3 documentos en el índice · coinciden: 1 · no coinciden: 1 · no están en la carpeta: 1"
        in _resumen(destino)
    )
