"""Una carpeta por factura con lo que se encontró de ella en la acreencia, el recurso y el NAS
de Comparta (auditoría Guane / Comparta, 17-12-2026).

Yesid: «lo que sigue es todo lo que evidenciamos lo saquemos en carpetas, ejemplo si estan
soportes de la factura xxxx enfonces se hace una carpeta con estas para poder refutar lo que
llego en la acreencias». La herramienta es `tools/auditoria_documental/carpetas_de_evidencia.py`.

Lo que se comprueba aquí, con carpetas inventadas (ninguna factura ni paciente de verdad):
- cada glosada con algo en la acreencia, el recurso o el NAS tiene su carpeta, en la de su
  grupo, con la copia de sus PDF (una vez, aunque estén repetidos), sus otros archivos con
  su número y las páginas de otros PDF que la nombran;
- la copia es idéntica al original (la misma huella), y la ficha dice de dónde sale cada
  archivo, qué trae, lo que está en juego y los renglones de las hojas del NAS;
- los originales y la base no se tocan (GC-02);
- el índice tiene una fila por factura, y el resumen para el chat solo trae cifras (GC-03);
- --todas, --solo, --origen, --sin-copiar y --tope-mb.
"""

from __future__ import annotations

import hashlib
import json
import sys
import zipfile
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools" / "auditoria_documental"))
import carpetas_de_evidencia as ce  # noqa: E402
import leer_soportes as ls  # noqa: E402
import que_trae_el_origen as qo  # noqa: E402

from .test_leer_soportes_auditoria import _pdf_de_paginas, _png  # noqa: E402
from .test_que_trae_el_origen_auditoria import _con_el_nas, _correr  # noqa: E402
from .test_relacionar_auditoria import _foto  # noqa: E402

openpyxl = pytest.importorskip("openpyxl")
pymupdf = pytest.importorskip("pymupdf")

_ACTA = _pdf_de_paginas(
    [
        ("digital", "ACTA DE ENTREGA DE CUENTAS, INVENTADA PARA LA PRUEBA"),
        ("digital", "SE ENTREGA LA FACTURA 150000 CON SUS SOPORTES COMPLETOS"),
        ("digital", "FIN DEL ACTA"),
    ]
)


@pytest.fixture
def ocr(monkeypatch):
    """El OCR de mentira de las pruebas de la lectura."""

    def falso(pagina, tessdata, dpi=300):
        return json.loads(pagina.parent.metadata.get("keywords") or "{}").get(
            str(pagina.number + 1), ""
        )

    monkeypatch.setattr(ls, "ocr_de_la_pagina", falso)


@pytest.fixture
def auditoria(tmp_path, ocr):
    """Las carpetas inventadas de la acreencia (origen 2), el recurso (origen 1) y el NAS
    (origen 3), pasadas por las etapas 1, 2 y 5 y por el bloque 3. En el NAS van además un
    acta que nombra la 150000 en su segunda página, la imagen de una autorización con su
    número en el nombre y un PDF vacío con su número."""
    destino, tessdata, nas = _con_el_nas(
        tmp_path,
        {
            "ACTA_ENTREGA_CUENTAS.pdf": _ACTA,
            "AUTORIZACION 150000.png": _png(),
            "150000 vacio.pdf": b"",
        },
    )
    assert _correr(destino, tessdata, "--demas") == 0
    assert qo.main(["--destino", str(destino), "--procesos", "1", "--sin-excel"]) == 0
    return destino, tmp_path


def _carpetas(destino: Path, *mas: str) -> tuple[str, Path | None, list[dict]]:
    assert ce.main(["--destino", str(destino), *mas]) == 0
    r = sorted((destino / "00_CONTROL_Y_BITACORA").glob("RESUMEN_PARA_EL_CHAT_EVIDENCIA_*.txt"))
    texto = r[-1].read_text(encoding="utf-8")
    raices = sorted((destino / ce.CARPETA).glob("EVIDENCIA_POR_FACTURA_*"))
    indice = sorted((destino / ce.CARPETA).glob("INDICE_DE_EVIDENCIA_POR_FACTURA_*.xlsx"))
    wb = openpyxl.load_workbook(indice[-1], read_only=True)
    filas = list(wb["Facturas"].iter_rows(values_only=True))
    wb.close()
    return texto, (raices[-1] if raices else None), [dict(zip(filas[0], f)) for f in filas[1:]]


def _de(filas: list[dict], factura: str) -> dict:
    return next(f for f in filas if str(f["factura"]) == factura)


def test_cada_glosada_tiene_su_carpeta_con_sus_soportes(auditoria):
    destino, tmp_path = auditoria
    _texto, raiz, filas = _carpetas(destino)
    a = raiz / "A_Con_soportes"
    # La 139632: su PDF está en la acreencia, en un ZIP de adentro del recurso y en el NAS,
    # idéntico. Va una sola vez: el de la acreencia.
    assert sorted(p.name for p in (a / "139632").iterdir()) == [
        "00_FICHA_139632.txt",
        "01_ACREENCIA__D07_804006936_139632.pdf",
    ]
    copia = (a / "139632" / "01_ACREENCIA__D07_804006936_139632.pdf").read_bytes()
    nas = tmp_path / "download_NAS_COMPARTA_ENLACE_01" / "SOPORTES" / "139632.pdf"
    assert copia == nas.read_bytes(), "la copia es idéntica byte por byte"
    # La 150000 no tiene PDF en la acreencia; en el NAS tiene dos, la imagen de su
    # autorización y la página del acta que la nombra.
    assert sorted(p.name for p in (a / "150000").iterdir()) == [
        "00_FICHA_150000.txt",
        "01_NAS_COMPARTA__150000.pdf",
        "02_NAS_COMPARTA__D07_804006936_150000.pdf",
        "03_NAS_COMPARTA__AUTORIZACION 150000.png",
        "04_NAS_COMPARTA__PAGINAS_2__ACTA_ENTREGA_CUENTAS.pdf",
    ]
    suelto = tmp_path / "download_NAS_COMPARTA_ENLACE_01" / "SOPORTES" / "150000.pdf"
    assert (a / "150000" / "01_NAS_COMPARTA__150000.pdf").read_bytes() == suelto.read_bytes()
    with pymupdf.open(a / "150000" / "04_NAS_COMPARTA__PAGINAS_2__ACTA_ENTREGA_CUENTAS.pdf") as d:
        assert d.page_count == 1
        assert "LA FACTURA 150000" in d[0].get_text()
    # Las reclamadas sin la 8.1 no van sin --todas.
    assert {str(f["factura"]) for f in filas} == {"139632", "150000"}
    assert not list(raiz.rglob("139700"))


def test_la_ficha_dice_de_donde_sale_cada_archivo_y_que_trae(auditoria):
    destino, _tmp = auditoria
    _texto, raiz, _filas = _carpetas(destino)
    f = (raiz / "A_Con_soportes" / "139632" / "00_FICHA_139632.txt").read_text(encoding="utf-8-sig")
    huella = hashlib.sha256(
        (raiz / "A_Con_soportes" / "139632" / "01_ACREENCIA__D07_804006936_139632.pdf").read_bytes()
    ).hexdigest()
    assert f.startswith("FACTURA 139632 · CARPETA DE EVIDENCIA (versión ")
    assert "  con la glosa 8.1: sí" in f
    assert "  grupo en GLOSADAS_SOPORTES (sin el NAS): A. con soportes de la atención" in f
    assert "  lo que trae esta carpeta: A. con soportes de la atención" in f
    assert (
        "     de: origen 2 (la acreencia): D07_804006936_SOPORTES.1.zip → DOCUMENTOS SOPORTE DE"
        " LA ACREENCIA/FACTURAS 2019/D07_804006936_139632.pdf"
    ) in f
    assert "     la misma, idéntica, también en: origen 1 (el recurso): " in f
    assert "     la misma, idéntica, también en: origen 3 (el NAS de Comparta): " in f
    assert f"     huella SHA-256 de la copia: {huella}" in f
    assert "trae registros clínicos: sí" in f
    g = (raiz / "A_Con_soportes" / "150000" / "00_FICHA_150000.txt").read_text(encoding="utf-8-sig")
    # Sin el NAS no tenía PDF: el NAS le trae soportes.
    assert "  grupo en GLOSADAS_SOPORTES (sin el NAS): D. sin PDF con su número" in g
    assert "  lo que trae esta carpeta: A. con soportes de la atención" in g
    assert "     páginas que la nombran: 2" in g
    assert "«" in g.split("lo que dice cerca del número: ", 1)[1]
    assert "EN LAS HOJAS DE CÁLCULO Y LOS CORREOS" in g
    assert "121101ESSCOMPARTASALUDSubs.xlsx › RADICACION › renglón 3" in g
    assert "(un archivo png; " in g
    assert "  (vacío, 0 bytes: no se copió) origen 3: 150000 vacio.pdf" in g


def test_el_indice_y_el_resumen(auditoria):
    destino, _tmp = auditoria
    texto, _raiz, filas = _carpetas(destino)
    p = _de(filas, "139632")
    assert (p["lo que trae la carpeta"], p["PDF copiados"], p["páginas sueltas de otros PDF"]) == (
        "A. con soportes de la atención",
        1,
        0,
    )
    assert p["carpeta"].endswith("A_Con_soportes\\139632") or p["carpeta"].endswith(
        "A_Con_soportes/139632"
    )
    assert p["trae registros clínicos"] == "sí"
    g = _de(filas, "150000")
    assert (g["PDF copiados"], g["páginas sueltas de otros PDF"], g["otros archivos copiados"]) == (
        2,
        1,
        1,
    )
    assert g["grupo en GLOSADAS_SOPORTES (sin el NAS)"] == "D. sin PDF con su número"
    assert g["renglones de hojas de cálculo y correos que la nombran"] >= 2
    lineas = texto.splitlines()
    assert "ORÍGENES: 1 (el recurso) · 2 (la acreencia) · 3 (el NAS de Comparta)" in lineas
    assert "LAS GLOSADAS (8.1): 2" in lineas
    fila = next(x for x in lineas if x.startswith("  A. con soportes de la atención"))
    assert fila.split()[-2:] == ["2", "$81.500"]
    assert any(
        x.startswith("ARCHIVOS COPIADOS: 3 PDF enteros · 1 PDF con páginas sueltas · 1 otros")
        for x in lineas
    )
    assert "  archivos vacíos (0 bytes), que no se copian: 1" in lineas
    for prohibido in ("139632", "150000", "JUAN", "PEREZ", ".pdf", "ACTA", "D07_"):
        assert prohibido not in texto, prohibido
    assert [x for x in lineas if len(x) > 98] == []


def test_no_toca_los_originales_ni_la_base(auditoria):
    destino, tmp_path = auditoria
    base = destino / "14_BASE_DE_DATOS" / "auditoria.db"
    antes = hashlib.sha256(base.read_bytes()).hexdigest()
    originales = {
        o: _foto(tmp_path / o) for o in ("recurso", "acreencia", "download_NAS_COMPARTA_ENLACE_01")
    }
    _carpetas(destino)
    assert hashlib.sha256(base.read_bytes()).hexdigest() == antes
    for o, foto in originales.items():
        assert _foto(tmp_path / o) == foto, o


def test_con_todas_con_solo_y_con_otros_origenes(auditoria):
    destino, _tmp = auditoria
    _texto, raiz, filas = _carpetas(destino, "--todas")
    assert {str(f["factura"]) for f in filas} == {"139632", "150000", "139700", "CGU-183132"}
    # Aquí la etapa 5 no leyó los PDF de las reclamadas sin la 8.1 (corrió sin --todas): van
    # aparte, y la ficha dice que falta leerlos.
    sin_leer = raiz / "F_Sin_leer" / "CGU-183132"
    assert (sin_leer / "01_ACREENCIA__D07_804006936_CGU_183132.pdf").exists()
    ficha = (sin_leer / "00_FICHA_CGU-183132.txt").read_text(encoding="utf-8-sig")
    assert "  Sus PDF no se han leído: se corre LEER_SOPORTES_AUDITORIA.cmd." in ficha
    assert "  con la glosa 8.1: no" in ficha
    # El piloto: solo la que se pide.
    _texto, raiz, filas = _carpetas(destino, "--solo", "139632")
    assert [str(f["factura"]) for f in filas] == ["139632"]
    assert [p.name for p in raiz.iterdir()] == ["A_Con_soportes"]
    assert ce.main(["--destino", str(destino), "--solo", "999999"]) == 2
    # Solo con el recurso: allí está la 139632 (en un ZIP de adentro); las demás, nada.
    _texto, raiz, filas = _carpetas(destino, "--todas", "--origen", "1")
    con = {str(f["factura"]): f for f in filas}
    assert con["139632"]["PDF copiados"] == 1
    assert con["139700"]["lo que trae la carpeta"] == "sin carpeta: no hay nada"
    assert con["139700"]["carpeta"] in (None, "")
    copia = raiz / "A_Con_soportes" / "139632"
    assert [p.name for p in sorted(copia.iterdir())] == [
        "00_FICHA_139632.txt",
        "01_RECURSO__D07_804006936_139632.pdf",
    ]


def test_sin_copiar_y_lo_muy_grande(auditoria):
    destino, _tmp = auditoria
    texto, raiz, filas = _carpetas(destino, "--sin-copiar")
    assert raiz is None, "con --sin-copiar no se crea ninguna carpeta"
    assert "  CON --sin-copiar: no se copió nada; las cifras dicen lo que se copiaría." in texto
    assert _de(filas, "150000")["bytes copiados"] > 0
    texto, raiz, filas = _carpetas(destino, "--tope-mb", "0")
    g = _de(filas, "150000")
    assert g["PDF copiados"] == 0 and g["páginas sueltas de otros PDF"] == 1
    assert "no se copió: pesa " in g["no se copiaron"]
    ficha = (raiz / "A_Con_soportes" / "150000" / "00_FICHA_150000.txt").read_text(
        encoding="utf-8-sig"
    )
    assert "no se copió: pesa " in ficha
    assert not (raiz / "A_Con_soportes" / "150000" / "01_NAS_COMPARTA__150000.pdf").exists()


# ═══════════════════════════════════════════════════════════════════════
#  Las piezas
# ═══════════════════════════════════════════════════════════════════════


@pytest.mark.parametrize(
    "paginas, rango",
    [([2], "2"), ([3, 4, 5, 8], "3-5_8"), ([8, 3, 4, 4], "3-4_8"), ([1, 3, 5], "1_3_5"), ([], "")],
)
def test_el_rango_de_paginas(paginas, rango):
    assert ce._rango(paginas) == rango


def test_un_nombre_que_windows_acepta():
    assert ce._nombre_para_la_carpeta('01_NAS__HC: "JUAN"/A?.pdf') == "01_NAS__HC_ _JUAN_A_.pdf"
    largo = ce._nombre_para_la_carpeta("A" * 200 + ".pdf")
    assert len(largo) == ce.LARGO_DEL_NOMBRE and largo.endswith(".pdf")
    assert ce._nombre_para_la_carpeta("  .  ") == "archivo"


def test_sacar_paginas():
    datos, puestas = ce.sacar_paginas(_ACTA, [2, 9])
    assert puestas == [2]
    with pymupdf.open(stream=datos, filetype="pdf") as d:
        assert d.page_count == 1 and "150000" in d[0].get_text()
    assert ce.sacar_paginas(_ACTA, [9]) == (b"", [])


def test_la_huella_es_la_de_la_copia_en_el_disco(tmp_path):
    """La huella que dice la ficha es la del archivo copiado, leído otra vez del disco."""
    origen = tmp_path / "origen"
    origen.mkdir()
    (origen / "suelto.pdf").write_bytes(b"%PDF-1.4 un pdf de prueba")
    with zipfile.ZipFile(origen / "lote.zip", "w") as z:
        z.writestr("CARPETA/adentro.pdf", b"%PDF-1.4 otro pdf de prueba")
    raices = {1: origen}
    suelto = {"origen": 1, "archivo": "suelto.pdf", "ruta_interna": ""}
    adentro = {"origen": 1, "archivo": "lote.zip", "ruta_interna": "CARPETA/adentro.pdf"}
    for d, datos in (
        (suelto, b"%PDF-1.4 un pdf de prueba"),
        (adentro, b"%PDF-1.4 otro pdf de prueba"),
    ):
        destino = tmp_path / f"copia_{d['archivo']}.pdf"
        assert ce.copiar_entero(raices, d, destino) == (
            len(datos),
            hashlib.sha256(datos).hexdigest(),
        )
        assert destino.read_bytes() == datos
        with pytest.raises(FileExistsError):
            ce.copiar_entero(raices, d, destino)  # nunca pisa lo que ya está


def test_una_copia_que_no_es_igual_al_original_se_dice(auditoria, monkeypatch):
    destino, _tmp = auditoria
    monkeypatch.setattr(ce, "_huella_del_archivo", lambda ruta: (1, "0" * 64))
    _texto, _raiz, filas = _carpetas(destino, "--solo", "139632")
    p = _de(filas, "139632")
    assert p["PDF copiados"] == 0
    assert "la copia no tiene la misma huella del original: revisar" in p["no se copiaron"]
