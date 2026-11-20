"""La lectura por página del PDF de cada factura (auditoría Guane / Comparta, 19-11-2026).

Es la etapa 5 y contesta lo que pidió Yesid ese día: «si de las facturas glosadas
que son tantas si trae el soporte en el pdf tal con folio tal». La herramienta es
`tools/auditoria_documental/leer_soportes.py` y corre sobre la base de las etapas 1
y 2, con el cruce por nombre de `relacionar.py`.

Lo que se comprueba aquí, con carpetas inventadas (ninguna factura ni paciente de
verdad):
- cada página se clasifica por sus palabras, y manda el título;
- la página con texto digital se lee con ese texto, y la escaneada con el OCR;
- el texto del OCR queda en la base y en el buscador;
- un PDF repetido se lee una sola vez, y de cada factura se dice dónde están sus
  copias;
- se puede cortar y seguir, y si el OCR falla en todo, para;
- sin el idioma del OCR no sigue, y el idioma se baja con su huella comprobada;
- los originales no cambian, y el resumen para el chat solo trae cifras (GC-03).

El OCR de las pruebas es de mentira (lee lo que la página escaneada «dice» de los
datos del PDF), para que corran en cualquier parte. La de abajo del todo usa el OCR
de verdad, en dos procesos, y solo corre donde está el idioma español
(`AUDITORIA_TESSDATA` = la carpeta con `spa.traineddata`).
"""

from __future__ import annotations

import gzip
import hashlib
import io
import json
import os
import re
import sqlite3
import sys
import tarfile
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools" / "auditoria_documental"))
import leer_soportes as ls  # noqa: E402
import procesar as pr  # noqa: E402
import reconocimiento as rc  # noqa: E402

from .test_relacionar_auditoria import _PACIENTE, _csv, _foto, _sabana, _zip  # noqa: E402

pymupdf = pytest.importorskip("pymupdf")
openpyxl = pytest.importorskip("openpyxl")

_FACTURA_139632 = (
    "CLINICA DE PRUEBA S.A.S. NIT 804006936\nFACTURA ELECTRONICA DE VENTA No. 139632\n"
    "PACIENTE: JUAN PEREZ\nCONSULTA DE URGENCIAS\nTOTAL A PAGAR 51.500"
)
_HISTORIA = (
    "CLINICA DE PRUEBA\nHISTORIA CLINICA\nMOTIVO DE CONSULTA: DOLOR INVENTADO\n"
    "ENFERMEDAD ACTUAL: CUADRO DE PRUEBA\nDIAGNOSTICO: DE PRUEBA"
)
_AUTORIZACION = (
    "EPS DE PRUEBA\nAUTORIZACION DE SERVICIOS No. 777\nSERVICIO AUTORIZADO PARA LA FACTURA 139632"
)
_EPICRISIS = "EPICRISIS\nMOTIVO DE CONSULTA: PRUEBA\nENFERMEDAD ACTUAL: PRUEBA\nCONDICIONES DE EGRESO: BUENAS"
_FACTURA_CGU = (
    "FACTURA ELECTRONICA DE VENTA CGU 183132\nCLINICA DE PRUEBA\nTOTAL A PAGAR 43.471.170"
)


def _png() -> bytes:
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 20, 20), False)
    pix.clear_with(180)
    return pix.tobytes("png")


def _pdf_de_paginas(paginas: list[tuple[str, str]], segunda: dict | None = None) -> bytes:
    """Un PDF inventado. Cada página es ("digital", su texto) o ("escaneada", lo que
    leería el OCR). La escaneada solo trae una imagen; lo que «dice» va en los datos
    del PDF, para el OCR de mentira. `segunda` es lo que diría la segunda pasada de
    cada página (para la segunda pasada de mentira)."""
    doc = pymupdf.open()
    ocr = {}
    for n, (tipo, texto) in enumerate(paginas, 1):
        pagina = doc.new_page()
        if tipo == "digital":
            pagina.insert_textbox(pymupdf.Rect(50, 50, 550, 800), texto, fontsize=11)
        else:
            pagina.insert_image(pymupdf.Rect(50, 50, 250, 250), stream=_png())
            ocr[str(n)] = texto
    doc.set_metadata({"keywords": json.dumps(ocr), "subject": json.dumps(segunda or {})})
    return doc.tobytes()


def _escaneada_de_verdad(texto: str) -> bytes:
    """Una página que solo es imagen: el texto se dibuja y se fotografía."""
    fuente = pymupdf.open()
    p = fuente.new_page()
    p.insert_textbox(pymupdf.Rect(50, 50, 550, 800), texto, fontsize=16)
    pix = p.get_pixmap(dpi=150)
    doc = pymupdf.open()
    nueva = doc.new_page()
    nueva.insert_image(nueva.rect, pixmap=pix)
    return doc.tobytes()


_PDF_139632 = [
    ("digital", _FACTURA_139632),
    ("digital", _HISTORIA),
    ("escaneada", _AUTORIZACION),
    ("escaneada", ""),
]


def _armar(
    tmp_path: Path, pdf_139632: bytes, mas: dict[str, bytes] | None = None
) -> tuple[Path, Path, Path, Path]:
    """Las dos descargas del caso, inventadas y ya pasadas por las etapas 1 y 2.
    - 139632 (8.1): su PDF de 4 páginas, en la acreencia y, idéntico, en un ZIP de
      adentro del recurso;
    - 150000 (8.1): sin PDF;
    - 139700 y CGU-183132 (sin 8.1): un PDF cada una.
    `mas` son archivos de más en el ZIP de la acreencia, en la misma carpeta."""
    o1, o2 = tmp_path / "recurso", tmp_path / "acreencia"
    o1.mkdir()
    o2.mkdir()
    (o1 / "FUPRR__R07-000999.pdf").write_bytes(
        _pdf_de_paginas([("digital", "FORMULARIO DEL RECURSO, INVENTADO PARA LA PRUEBA")])
    )
    (o1 / "D07_804006936_carpeta_08-34-58.csv").write_bytes(_csv())
    _sabana(o1 / "Sabana Calificacion Acreencia -R07-000999.xlsx", "R07-000999", True)
    (o1 / "D07_804006936_RADICACION_CUENTAS (1).zip").write_bytes(
        _zip(
            {
                "D07_804006936_RADICACION_CUENTAS-2 (9).zip": _zip(
                    {"D07_804006936_139632.pdf": pdf_139632}
                ),
                f"HISTORIA {_PACIENTE}.pdf": _pdf_de_paginas(
                    [("digital", "UN DOCUMENTO SUELTO QUE NO ES DE NINGUNA FACTURA")]
                ),
            }
        )
    )
    (o2 / "FUPD_D07-000999.pdf").write_bytes(
        _pdf_de_paginas([("digital", "FORMULARIO DE LA ACREENCIA, INVENTADO PARA LA PRUEBA")])
    )
    (o2 / "D07_804006936_carpeta_08-33-05.csv").write_bytes(_csv())
    _sabana(o2 / "Sabana Calificacion Acreencia -D07-000999.xlsx", "D07-000999", False)
    carpeta = "DOCUMENTOS SOPORTE DE LA ACREENCIA/FACTURAS 2019"
    (o2 / "D07_804006936_SOPORTES.1.zip").write_bytes(
        _zip(
            {
                f"{carpeta}/D07_804006936_139632.pdf": pdf_139632,
                f"{carpeta}/D07_804006936_139700.pdf": _pdf_de_paginas([("escaneada", _EPICRISIS)]),
                f"{carpeta}/D07_804006936_CGU_183132.pdf": _pdf_de_paginas(
                    [("digital", _FACTURA_CGU)]
                ),
                **{f"{carpeta}/{nombre}": datos for nombre, datos in (mas or {}).items()},
            }
        )
    )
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
    assert pr.main(["--destino", str(destino), "--sin-excel"]) == 0
    tessdata = tmp_path / "tessdata"
    tessdata.mkdir()
    (tessdata / "spa.traineddata").write_bytes(b"idioma de mentira: el OCR de la prueba no lo lee")
    return o1, o2, destino, tessdata


@pytest.fixture
def caso(tmp_path):
    return _armar(tmp_path, _pdf_de_paginas(_PDF_139632))


@pytest.fixture
def ocr_falso(monkeypatch):
    """El OCR de mentira: devuelve lo que la página escaneada «dice» en los datos del
    PDF, y anota cada página que se le pidió."""
    llamadas: list[int] = []

    def ocr(pagina, tessdata, dpi=300):
        llamadas.append(pagina.number + 1)
        return json.loads(pagina.parent.metadata.get("keywords") or "{}").get(
            str(pagina.number + 1), ""
        )

    monkeypatch.setattr(ls, "ocr_de_la_pagina", ocr)
    return llamadas


def _correr(destino: Path, tessdata: Path, *mas: str) -> int:
    return ls.main(
        ["--destino", str(destino), "--tessdata", str(tessdata), "--procesos", "1", *mas]
    )


def _resumen(destino: Path) -> str:
    r = sorted((destino / "00_CONTROL_Y_BITACORA").glob("RESUMEN_PARA_EL_CHAT_FOLIOS_*.txt"))
    assert r
    return r[-1].read_text(encoding="utf-8")


def _hoja(destino: Path, nombre: str) -> list[dict]:
    excel = sorted(
        (destino / "08_CRUCE_DEMANDA_FACTURAS_SOPORTES").glob("FOLIOS_POR_FACTURA_*.xlsx")
    )
    assert excel
    wb = openpyxl.load_workbook(excel[-1], read_only=True)
    filas = list(wb[nombre].iter_rows(values_only=True))
    wb.close()
    return [dict(zip(filas[0], f)) for f in filas[1:]]


def _por_factura(destino: Path) -> dict[str, dict]:
    return {str(f["factura"]): f for f in _hoja(destino, "Por_factura")}


def _base(destino: Path) -> sqlite3.Connection:
    return sqlite3.connect(destino / "14_BASE_DE_DATOS" / rc.NOMBRE_BASE)


# ═══════════════════════════════════════════════════════════════════════
#  1 · Qué es cada página
# ═══════════════════════════════════════════════════════════════════════


@pytest.mark.parametrize(
    "texto, clase",
    [
        (_FACTURA_139632, "factura"),
        (_HISTORIA, "historia clínica"),
        # Manda el título: la epicrisis trae también motivo de consulta y enfermedad actual.
        (_EPICRISIS, "epicrisis"),
        (_AUTORIZACION, "autorización"),
        (
            "LABORATORIO CLÍNICO DE PRUEBA\nHEMOGRAMA\nVALORES DE REFERENCIA 12 A 16",
            "resultado de apoyo diagnóstico",
        ),
        ("FÓRMULA MÉDICA\nACETAMINOFÉN 500 MG CADA 8 HORAS POR 3 DÍAS", "orden o fórmula médica"),
        (
            "CONSTANCIA DE ATENCIÓN DEL SERVICIO PRESTADO\nFIRMA DEL USUARIO ____",
            "recibido del usuario",
        ),
        (
            "RELACIÓN DE CUENTAS RADICADAS EN LA EPS DE PRUEBA, MES DE JULIO",
            "listado de radicación",
        ),
        ("CONSENTIMIENTO INFORMADO PARA EL PROCEDIMIENTO DE PRUEBA", "consentimiento informado"),
        # Una factura que nombra la autorización más abajo sigue siendo factura.
        (_FACTURA_139632 + "\nNUMERO DE AUTORIZACION 777", "factura"),
        ("hola", "ilegible o en blanco"),
        ("", "ilegible o en blanco"),
        ("UN TEXTO CUALQUIERA QUE NO DICE NADA DE NINGÚN SOPORTE CONOCIDO", "sin clase"),
        # Las frases que se sumaron en la versión 2 (19-11).
        (
            "SOLICITUD DE AUTORIZACIÓN DE SERVICIOS DE SALUD, EPS DE PRUEBA",
            "solicitud de autorización",
        ),
        ("HOJA DE REFERENCIA Y CONTRARREFERENCIA DEL PACIENTE DE PRUEBA", "referencia o traslado"),
        ("EVOLUCIÓN MÉDICA DEL DÍA, PACIENTE ESTABLE, SIN NOVEDAD DE PRUEBA", "historia clínica"),
        (
            "TOMOGRAFÍA DE CRÁNEO SIMPLE: SIN HALLAZGOS, INFORME DE PRUEBA",
            "resultado de apoyo diagnóstico",
        ),
        ("ÓRDENES MÉDICAS: LÍQUIDOS ENDOVENOSOS, CONTROL DE PRUEBA", "orden o fórmula médica"),
    ],
)
def test_clasifica_cada_pagina_por_sus_palabras(texto, clase):
    assert ls.clasificar_pagina(texto)[0] == clase


def test_la_frase_que_lo_muestra_sale_del_texto_de_la_pagina():
    clase, frase = ls.clasificar_pagina(_HISTORIA)
    assert clase == "historia clínica"
    assert "HISTORIA CLINICA" in frase
    assert frase in ls.normalizar(_HISTORIA)


def test_las_paginas_se_dicen_en_tramos():
    assert ls.rangos([5, 1, 2, 3]) == "1-3, 5"
    assert ls.paginas_texto([3]) == "pág. 3"
    assert ls.paginas_texto([2, 3, 4, 7]) == "págs. 2-4, 7"


def test_la_calidad_del_ocr_va_de_cero_a_uno():
    assert ls.calidad_del_texto("HISTORIA CLÍNICA DEL PACIENTE, MOTIVO DE CONSULTA") == 1.0
    assert ls.calidad_del_texto("a#1 b@2 c%3 ;;; 1x2 3y4 xx9") < 0.5
    assert ls.calidad_del_texto("") == 0.0


@pytest.mark.parametrize(
    "texto, esta",
    [
        ("FACTURA No. 139632", True),
        ("FE139632", True),
        ("0139632", True),
        ("1396320", False),
        ("", False),
    ],
)
def test_el_numero_de_la_factura_en_la_pagina(texto, esta):
    assert ls.numero_en_el_texto("139632", texto) is esta


def test_el_piloto_toma_pdf_repartidos_en_toda_la_lista():
    assert ls.repartidos(list(range(10)), 3) == [0, 3, 6]
    assert ls.repartidos([1, 2], 5) == [1, 2]


# ═══════════════════════════════════════════════════════════════════════
#  2 · La corrida
# ═══════════════════════════════════════════════════════════════════════


def test_dice_que_trae_el_pdf_de_cada_factura_glosada_y_en_que_pagina(caso, ocr_falso):
    _o1, _o2, destino, tessdata = caso
    assert _correr(destino, tessdata) == 0
    f = _por_factura(destino)
    assert set(f) == {"139632", "150000"}  # solo las de la 8.1
    a = f["139632"]
    assert a["qué trae y en qué página del PDF (preliminar)"] == (
        "factura: pág. 1 · historia clínica: pág. 2 · autorización: pág. 3"
    )
    assert a["páginas"] == 4
    assert a["páginas ilegibles (falta la segunda pasada)"] == 1
    assert a["trae factura"] == "sí"
    assert a["trae registros clínicos"] == "sí"
    assert a["trae autorización"] == "sí"
    assert a["trae orden o fórmula"] == "no"
    assert a["el número de la factura aparece en alguna página"] == "sí"
    assert a["lo que dijo Comparta en el recurso"] == (
        "listados de radicación, no los soportes del Anexo 5"
    )
    assert a["estado"].startswith("LEÍDO")
    b = f["150000"]
    assert b["estado"] == "PENDIENTE: no hay PDF con su número en ningún origen"
    assert not b["trae factura"]  # sin PDF: no se contesta


def test_cada_pagina_queda_con_su_clase_su_frase_y_como_se_leyo(caso, ocr_falso):
    _o1, _o2, destino, tessdata = caso
    assert _correr(destino, tessdata) == 0
    paginas = [p for p in _hoja(destino, "Paginas") if p["factura"] == "139632"]
    assert [
        (p["página del PDF"], p["qué es (preliminar)"], p["cómo se leyó"]) for p in paginas
    ] == [
        (1, "factura", "TEXTO_DIGITAL"),
        (2, "historia clínica", "TEXTO_DIGITAL"),
        (3, "autorización", "OCR"),
        (4, "ilegible o en blanco", "OCR"),
    ]
    assert "AUTORIZACION DE SERVICIOS" in paginas[2]["la frase que lo muestra"]
    assert paginas[2]["calidad del OCR (0 a 1)"] > 0.5
    assert paginas[2]["el número de la factura está en la página"] == "sí"


def test_el_texto_del_ocr_queda_en_la_base_y_en_el_buscador(caso, ocr_falso):
    _o1, _o2, destino, tessdata = caso
    assert _correr(destino, tessdata) == 0
    con = _base(destino)
    filas = con.execute(
        "SELECT pagina, caracteres, texto FROM paginas WHERE metodo='OCR' ORDER BY pagina"
    ).fetchall()
    assert [f[0] for f in filas] == [3, 4]
    assert "AUTORIZACION DE SERVICIOS" in filas[0][2]
    assert filas[1][1] == 0
    hallado = con.execute(
        "SELECT pagina FROM paginas_texto WHERE paginas_texto MATCH 'autorizacion'"
    ).fetchall()
    con.close()
    assert hallado == [(3,)]


def test_un_pdf_repetido_se_lee_una_sola_vez_y_se_dice_donde_estan_sus_copias(caso, ocr_falso):
    _o1, _o2, destino, tessdata = caso
    assert _correr(destino, tessdata) == 0
    assert ocr_falso == [3, 4]  # las dos escaneadas, una sola vez
    donde = _por_factura(destino)["139632"]["dónde está el PDF"]
    assert "origen 1: D07_804006936_RADICACION_CUENTAS (1).zip" in donde
    assert "origen 2: D07_804006936_SOPORTES.1.zip" in donde
    assert _por_factura(destino)["139632"]["PDF distintos"] == 1


def test_al_volver_a_correrlo_no_repite_lo_terminado(caso, ocr_falso):
    _o1, _o2, destino, tessdata = caso
    assert _correr(destino, tessdata) == 0
    ocr_falso.clear()
    assert _correr(destino, tessdata) == 0
    assert ocr_falso == []
    assert _por_factura(destino)["139632"]["trae autorización"] == "sí"


def test_con_todas_lee_tambien_las_que_no_tienen_la_81(caso, ocr_falso):
    _o1, _o2, destino, tessdata = caso
    assert _correr(destino, tessdata, "--todas") == 0
    f = _por_factura(destino)
    assert set(f) == {"139632", "150000", "139700", "CGU-183132"}
    assert f["139700"]["glosa 8.1"] == "no"
    assert f["139700"]["qué trae y en qué página del PDF (preliminar)"] == "epicrisis: pág. 1"
    assert f["139700"]["trae registros clínicos"] == "sí"
    assert f["CGU-183132"]["qué trae y en qué página del PDF (preliminar)"] == "factura: pág. 1"
    assert f["CGU-183132"]["trae registros clínicos"] == "no"


def test_si_se_corta_sigue_donde_quedo(caso, ocr_falso, monkeypatch, capsys):
    _o1, _o2, destino, tessdata = caso
    bueno = ls.ocr_de_la_pagina

    def se_corta(pagina, tessdata, dpi=300):
        if "EPICRISIS" in (pagina.parent.metadata.get("keywords") or ""):
            raise KeyboardInterrupt
        return bueno(pagina, tessdata, dpi)

    monkeypatch.setattr(ls, "ocr_de_la_pagina", se_corta)
    assert _correr(destino, tessdata, "--todas") == 130
    assert "sigue donde quedó" in capsys.readouterr().out
    con = _base(destino)
    hechos = con.execute("SELECT COUNT(*) FROM folios_hechos").fetchone()[0]
    con.close()
    assert hechos >= 1  # el de la 139632, que va primero, quedó guardado
    monkeypatch.setattr(ls, "ocr_de_la_pagina", bueno)
    ocr_falso.clear()
    assert _correr(destino, tessdata, "--todas") == 0
    assert ocr_falso == [1]  # solo la epicrisis: lo de antes no se repite
    assert _por_factura(destino)["139700"]["qué trae y en qué página del PDF (preliminar)"] == (
        "epicrisis: pág. 1"
    )


def test_si_el_ocr_falla_en_todo_para_y_luego_lo_rehace(caso, ocr_falso, monkeypatch, capsys):
    _o1, _o2, destino, tessdata = caso
    bueno = ls.ocr_de_la_pagina

    def falla(pagina, tessdata, dpi=300):
        raise RuntimeError("no encuentra el idioma")

    monkeypatch.setattr(ls, "ERRORES_PARA_PARAR", 2)
    monkeypatch.setattr(ls, "ocr_de_la_pagina", falla)
    assert _correr(destino, tessdata) == 2
    assert "el OCR falla en todas las páginas: RuntimeError: no encuentra el idioma" in (
        capsys.readouterr().out
    )
    monkeypatch.setattr(ls, "ocr_de_la_pagina", bueno)
    assert _correr(destino, tessdata) == 0
    assert _por_factura(destino)["139632"]["trae autorización"] == "sí"
    con = _base(destino)
    en_el_buscador = con.execute(
        "SELECT COUNT(*) FROM paginas_texto WHERE paginas_texto MATCH 'autorizacion'"
    ).fetchone()[0]
    con.close()
    assert en_el_buscador == 1  # rehecho limpio, sin repetir


def test_el_piloto_lee_pocos_y_calcula_lo_que_falta(caso, ocr_falso):
    _o1, _o2, destino, tessdata = caso
    assert _correr(destino, tessdata, "--todas", "--piloto", "1") == 0
    texto = _resumen(destino)
    assert "PILOTO: en esta corrida se leyeron 1 PDF." in texto
    assert "faltan ≈" in texto
    con = _base(destino)
    assert con.execute("SELECT COUNT(*) FROM folios_hechos").fetchone()[0] == 1
    con.close()


def test_sin_el_idioma_del_ocr_no_sigue_y_dice_como_bajarlo(caso, ocr_falso, capsys):
    _o1, _o2, destino, _tessdata = caso
    assert ls.main(["--destino", str(destino), "--procesos", "1"]) == 2
    salida = capsys.readouterr().out
    assert "falta el idioma español del OCR" in salida
    assert "--bajar-idioma" in salida
    assert ocr_falso == []


def _paquete_npm(contenido: bytes, mejor: bytes | None = None) -> bytes:
    datos = io.BytesIO()
    with tarfile.open(fileobj=datos, mode="w:gz") as tar:
        for miembro, bytes_ in (
            (ls.MIEMBRO_DEL_IDIOMA, contenido),
            (ls.MIEMBRO_DEL_IDIOMA_MEJOR, mejor),
        ):
            if bytes_ is None:
                continue
            comprimido = gzip.compress(bytes_)
            info = tarfile.TarInfo(miembro)
            info.size = len(comprimido)
            tar.addfile(info, io.BytesIO(comprimido))
    return datos.getvalue()


def test_el_idioma_se_baja_solo_si_su_huella_es_la_del_archivo_probado(tmp_path, monkeypatch):
    paquete = tmp_path / "spa-1.0.0.tgz"
    paquete.write_bytes(_paquete_npm(b"un idioma que no es el probado"))
    carpeta = tmp_path / "tessdata"
    problema = ls.bajar_idioma(carpeta, paquete.as_uri())
    assert "no es el archivo probado" in problema
    assert not (carpeta / "spa.traineddata").exists()
    monkeypatch.setattr(
        ls, "HUELLA_DEL_IDIOMA", hashlib.sha256(b"un idioma que no es el probado").hexdigest()
    )
    assert ls.bajar_idioma(carpeta, paquete.as_uri()) is None
    assert (carpeta / "spa.traineddata").read_bytes() == b"un idioma que no es el probado"


def test_sin_internet_el_idioma_no_se_baja_y_lo_dice(tmp_path):
    problema = ls.bajar_idioma(tmp_path / "tessdata", (tmp_path / "no-existe.tgz").as_uri())
    assert problema.startswith("no se pudo bajar")


def test_no_toca_los_originales(caso, ocr_falso):
    o1, o2, destino, tessdata = caso
    antes = (_foto(o1), _foto(o2))
    assert _correr(destino, tessdata, "--todas") == 0
    assert (_foto(o1), _foto(o2)) == antes


def test_el_resumen_para_el_chat_solo_trae_cifras(caso, ocr_falso):
    _o1, _o2, destino, tessdata = caso
    assert _correr(destino, tessdata, "--todas") == 0
    texto = _resumen(destino)
    for prohibido in (
        _PACIENTE,
        ".pdf",
        ".zip",
        "MOTIVO DE CONSULTA",
        "AUTORIZACION DE SERVICIOS",
        "777",
    ):
        assert prohibido not in texto, prohibido


def test_el_resumen_cruza_lo_que_trae_el_pdf_con_lo_que_dijo_comparta(caso, ocr_falso):
    _o1, _o2, destino, tessdata = caso
    assert _correr(destino, tessdata) == 0
    texto = _resumen(destino)
    assert "FACTURAS CON LA GLOSA 8.1: 2" in texto
    assert "  sin PDF con su número: 1" in texto
    assert "PÁGINAS: 4 · con texto digital: 2 · con OCR: 2 · sin leer: 0" in texto
    assert "  trae registros clínicos: 1" in texto
    i = texto.index("LAS MISMAS, SEGÚN LO QUE DIJO COMPARTA EN EL RECURSO")
    assert texto[i:].splitlines()[1:4] == [
        "  listados de radicación, no los soportes del Anexo 5: 1 leídas",
        "      con soportes de la atención: 1 (reclamado $51.500; con registros clínicos: 1)",
        "      sin soportes de la atención: 0",
    ]


def test_deja_la_bitacora_y_la_copia_de_los_programas(caso, ocr_falso):
    _o1, _o2, destino, tessdata = caso
    assert _correr(destino, tessdata) == 0
    bitacora = (destino / "00_CONTROL_Y_BITACORA" / "BITACORA_PROCESAMIENTO.md").read_text(
        encoding="utf-8"
    )
    assert "Etapa 5: qué trae cada página del PDF de cada factura" in bitacora
    copias = {p.name.split("_")[0] for p in (destino / "13_HERRAMIENTAS_Y_SCRIPTS").glob("*.py")}
    assert {"leer", "relacionar", "reconocimiento"} <= copias


def test_sin_la_etapa_2_no_sigue(tmp_path, capsys):
    destino = tmp_path / "AUDITORIA"
    (destino / "14_BASE_DE_DATOS").mkdir(parents=True)
    sqlite3.connect(destino / "14_BASE_DE_DATOS" / rc.NOMBRE_BASE).close()
    assert ls.main(["--destino", str(destino), "--procesos", "1"]) == 2
    assert "falta la etapa 2" in capsys.readouterr().out


# ═══════════════════════════════════════════════════════════════════════
#  3 · Las piezas
# ═══════════════════════════════════════════════════════════════════════


def test_lee_un_documento_dentro_de_un_zip_de_adentro(tmp_path):
    adentro = _zip({"carpeta/D07_804006936_139632.pdf": b"%PDF de prueba"})
    (tmp_path / "afuera.zip").write_bytes(_zip({"otro.zip": adentro, "suelto.pdf": b"%PDF suelto"}))
    lector = ls.Lector({1: tmp_path})
    try:
        assert (
            lector.leer(1, "afuera.zip", "otro.zip!/carpeta/D07_804006936_139632.pdf")
            == b"%PDF de prueba"
        )
        assert lector.leer(1, "afuera.zip", "suelto.pdf") == b"%PDF suelto"
    finally:
        lector.cerrar()


def test_un_pdf_que_no_abre_o_con_clave_no_tumba_la_lectura():
    assert ls.ocr_del_documento(b"esto no es un PDF", None, "", 300)["error"].startswith("no abre")
    doc = pymupdf.open()
    doc.new_page()
    con_clave = doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="x", owner_pw="y")
    assert ls.ocr_del_documento(con_clave, None, "", 300)["error"] == "protegido con clave"


def test_el_bot_de_windows_busca_el_python_del_motor_y_conserva_crlf():
    crudo = (RAIZ / "tools" / "LEER_SOPORTES_AUDITORIA.cmd").read_bytes()
    assert not crudo.replace(b"\r\n", b"").count(b"\n")
    texto = crudo.decode("utf-8")
    assert "venv\\Scripts\\python.exe" in texto
    assert "tools\\auditoria_documental\\leer_soportes.py %*" in texto
    assert "sesion normal" in texto.lower()
    assert "--piloto" in texto
    assert "pause" in texto


# ═══════════════════════════════════════════════════════════════════════
#  4 · El OCR de verdad (solo donde está el idioma español)
# ═══════════════════════════════════════════════════════════════════════


@pytest.mark.skipif(
    not (Path(os.environ.get("AUDITORIA_TESSDATA", "-")) / "spa.traineddata").is_file(),
    reason="el OCR de verdad necesita AUDITORIA_TESSDATA con spa.traineddata",
)
def test_el_ocr_de_verdad_en_dos_procesos(tmp_path):
    doc = pymupdf.open(stream=_pdf_de_paginas([("digital", _FACTURA_139632)]), filetype="pdf")
    doc.insert_pdf(pymupdf.open(stream=_escaneada_de_verdad(_HISTORIA), filetype="pdf"))
    _o1, _o2, destino, _tessdata = _armar(tmp_path, doc.tobytes())
    tessdata = os.environ["AUDITORIA_TESSDATA"]
    assert ls.main(["--destino", str(destino), "--tessdata", tessdata, "--procesos", "2"]) == 0
    a = _por_factura(destino)["139632"]
    assert (
        a["qué trae y en qué página del PDF (preliminar)"]
        == "factura: pág. 1 · historia clínica: pág. 2"
    )
    pagina = [p for p in _hoja(destino, "Paginas") if p["factura"] == "139632"][1]
    assert pagina["cómo se leyó"] == "OCR"
    assert pagina["calidad del OCR (0 a 1)"] >= 0.8


# ═══════════════════════════════════════════════════════════════════════
#  5 · La versión 2 (19-11, después del piloto en el PC)
# ═══════════════════════════════════════════════════════════════════════


def test_las_clases_se_recalculan_con_el_texto_guardado_sin_repetir_el_ocr(
    caso, ocr_falso, monkeypatch, capsys
):
    _o1, _o2, destino, tessdata = caso
    assert _correr(destino, tessdata) == 0
    ocr_falso.clear()
    capsys.readouterr()
    # Otras reglas (como si se afinaran las clases): todo lo que trae texto es «contrato».
    monkeypatch.setattr(ls, "VERSION_DE_LAS_REGLAS", "reglas-nuevas")
    monkeypatch.setattr(
        ls,
        "clasificar_pagina",
        lambda texto: ("contrato", "") if texto.strip() else (ls.ILEGIBLE, ""),
    )
    assert _correr(destino, tessdata) == 0
    assert ocr_falso == []  # el OCR no se repite
    assert "sin repetir el OCR: 4 páginas." in capsys.readouterr().out
    paginas = [p for p in _hoja(destino, "Paginas") if p["factura"] == "139632"]
    assert [p["qué es (preliminar)"] for p in paginas] == [
        "contrato",
        "contrato",
        "contrato",
        "ilegible o en blanco",
    ]
    # Con las mismas reglas, la siguiente corrida no recalcula nada.
    assert _correr(destino, tessdata) == 0
    assert "sin repetir el OCR" not in capsys.readouterr().out


def test_la_huella_de_las_reglas_es_la_misma_en_cada_corrida():
    assert ls._huella_de_las_reglas() == ls.VERSION_DE_LAS_REGLAS
    assert ls.VERSION_DE_LAS_REGLAS.startswith("reglas-")


def test_la_calidad_no_castiga_los_numeros_ni_los_codigos_de_una_factura():
    # Así lee el OCR una factura sin un error: la primera medida le daba 0,54.
    leida = (
        "FACTURA ELECTRONICA DE VENTA No. FE139632 Fecha: 02/01/2019 10:35 CODIGO 890701"
        " CONSULTA DE URGENCIAS 1 35.000,00 TOTAL A PAGAR $51.500,00"
    )
    assert ls.calidad_del_texto(leida) >= 0.8
    # El ruido mezcla mayúsculas y minúsculas sin orden, y signos.
    assert ls.calidad_del_texto("oESE INTAFIELElric EENa aAE —-— == Tar E") < 0.5


def test_un_pdf_vacio_no_se_lee_y_se_anota_aparte(tmp_path, ocr_falso):
    _o1, _o2, destino, tessdata = _armar(
        tmp_path, _pdf_de_paginas(_PDF_139632), {"D07_804006936_150000.pdf.pdf": b""}
    )
    assert _correr(destino, tessdata) == 0
    assert ocr_falso == [3, 4]  # solo las escaneadas de la 139632
    b = _por_factura(destino)["150000"]
    assert b["estado"] == "NO SE PUEDE LEER: el PDF con su número está vacío (0 bytes)"
    assert "origen 2: D07_804006936_SOPORTES.1.zip" in b["PDF vacíos (0 bytes)"]
    texto = _resumen(destino)
    assert "  con PDF con su número, pero vacío (0 bytes), y ninguno con contenido: 1" in texto
    assert "  sin PDF con su número: 0" in texto
    assert "  además, PDF vacíos (0 bytes), que no se leen: 1, de 1 facturas" in texto


def test_el_cruce_cuenta_aparte_los_pdf_vacios(tmp_path):
    from .test_relacionar_auditoria import _hoja as hoja_del_cruce
    from .test_relacionar_auditoria import _resumen as resumen_del_cruce

    _o1, _o2, destino, _tessdata = _armar(
        tmp_path,
        _pdf_de_paginas(_PDF_139632),
        {"D07_804006936_150000.pdf.pdf": b"", "D07_804006936_139700.pdf.pdf": b""},
    )
    import relacionar as rl

    assert rl.main(["--destino", str(destino)]) == 0
    texto = resumen_del_cruce(destino)
    assert (
        "    vacíos (0 bytes): 2 PDF de 2 facturas reclamadas; fecha en el ZIP: 2022-11: 2" in texto
    )
    assert (
        "      de esas facturas, con otro PDF con contenido en este origen: 1"
        " (en las tablas de abajo, un PDF vacío no cuenta)"
    ) in texto
    # Dos vacíos tienen la misma huella sin ser el mismo PDF: no se cuentan como idénticos.
    assert "PDF idénticos bajo números de factura distintos: ninguno" in texto
    f = {str(x["factura"]): x for x in hoja_del_cruce(destino, "Facturas")}
    assert f["150000"]["estado"] == "PENDIENTE: el PDF con su número está vacío (0 bytes)"
    assert f["150000"]["PDF vacíos (0 bytes)"] == 1
    assert f["139700"]["estado"].startswith("RELACIONADO")


def test_un_pdf_con_clave_no_se_vuelve_a_intentar(tmp_path, ocr_falso, capsys):
    doc = pymupdf.open()
    doc.new_page()
    con_clave = doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="x", owner_pw="y")
    _o1, _o2, destino, tessdata = _armar(
        tmp_path, _pdf_de_paginas(_PDF_139632), {"D07_804006936_150000.pdf": con_clave}
    )
    assert _correr(destino, tessdata) == 0
    assert _por_factura(destino)["150000"]["estado"] == "NO SE PUDO LEER: protegido con clave"
    assert "con algún problema: protegidos con clave: 1" in _resumen(destino)
    capsys.readouterr()
    assert _correr(destino, tessdata) == 0
    assert "En esta corrida: 0 PDF" in capsys.readouterr().out


def test_los_avisos_del_ocr_no_salen_en_pantalla(capfd):
    with ls._sin_avisos_del_ocr():
        os.write(2, b"Image too small to scale!! (2x36 vs min width of 3)\n")
    os.write(2, b"esto si se ve\n")
    assert capfd.readouterr().err == "esto si se ve\n"


def test_el_excel_dice_como_empieza_cada_pagina(caso, ocr_falso):
    _o1, _o2, destino, tessdata = caso
    assert _correr(destino, tessdata) == 0
    paginas = [p for p in _hoja(destino, "Paginas") if p["factura"] == "139632"]
    assert paginas[0]["cómo empieza la página"].startswith("CLINICA DE PRUEBA S.A.S. NIT 804006936")
    assert "FACTURA ELECTRONICA DE VENTA" in paginas[0]["cómo empieza la página"]
    assert _hoja(destino, "Comienzos_sin_clase") == []  # en este caso todo tuvo clase


def test_los_formatos_sin_clase_se_juntan_con_los_numeros_como_9():
    folios = {
        1: [
            (1, ls.SIN_CLASE, "", "OCR", 0.9, "FORMATO DE PRUEBA NÚMERO 123 DEL 12/03/2020"),
            (2, "factura", "", "OCR", 0.9, "FACTURA ELECTRONICA DE VENTA"),
        ],
        2: [(1, ls.SIN_CLASE, "", "OCR", 0.9, "Formato de prueba número 456 del 15/04/2021")],
    }
    assert ls.comienzos_sin_clase(folios) == [("FORMATO DE PRUEBA NUMERO 999 DEL 99/99/9999", 2, 2)]


def test_el_resumen_no_deja_espacios_al_final_de_las_lineas(caso, ocr_falso):
    _o1, _o2, destino, tessdata = caso
    assert _correr(destino, tessdata, "--todas") == 0
    assert all(linea == linea.rstrip() for linea in _resumen(destino).splitlines())


def test_el_resumen_cabe_en_la_pantalla_del_pc(tmp_path, ocr_falso, releer_falso):
    """La pantalla del PC tiene unas 100 columnas: una línea más larga se parte (19-11)."""
    segunda = {
        "4": {"resultado": ls.CON_TINTA, "texto": "", "giro": 0, "modelo": "best", "tinta": 0.001}
    }
    administrativa = _pdf_de_paginas(
        [("digital", _FACTURA_150000), ("digital", _AFILIACION), ("digital", _SIN_CLASE)]
    )
    _o1, _o2, destino, tessdata = _armar(
        tmp_path,
        _pdf_de_paginas(_PDF_139632, segunda),
        {"D07_804006936_150000.pdf": administrativa},
    )
    _con_modelo_best(tessdata)
    assert _correr(destino, tessdata, "--releer") == 0
    largas = [x for x in _resumen(destino).splitlines() if len(x) > 100]
    assert largas == []


# ═══════════════════════════════════════════════════════════════════════
#  6 · La segunda pasada de las ilegibles (19-11, lo pidió Yesid)
# ═══════════════════════════════════════════════════════════════════════


@pytest.fixture
def releer_falso(monkeypatch):
    """La segunda pasada de mentira: devuelve lo que la página «diría» en los datos del
    PDF. Si no dice nada, la página está en blanco."""
    llamadas: list[int] = []

    def releer(pagina, fitz, tessdata, tessdata_mejor, dpi):
        llamadas.append(pagina.number + 1)
        datos = json.loads(pagina.parent.metadata.get("subject") or "{}")
        en_blanco = {
            "resultado": ls.EN_BLANCO,
            "texto": "",
            "giro": 0,
            "modelo": None,
            "tinta": 0.0,
        }
        return dict(datos.get(str(pagina.number + 1), en_blanco))

    monkeypatch.setattr(ls, "releer_pagina", releer)
    return llamadas


def _con_modelo_best(tessdata: Path) -> None:
    mejor = tessdata.parent / "tessdata_best"
    mejor.mkdir(exist_ok=True)
    (mejor / "spa.traineddata").write_bytes(b"modelo best de mentira")


_ORDEN = "ORDEN MEDICA: HEMOGRAMA Y PARCIAL DE ORINA, CONTROL EN OCHO DIAS"


def _pagina(destino: Path, factura: str, numero: int) -> dict:
    return [p for p in _hoja(destino, "Paginas") if p["factura"] == factura][numero - 1]


def test_la_segunda_pasada_rescata_una_pagina_ilegible(tmp_path, ocr_falso, releer_falso):
    segunda = {
        "4": {"resultado": ls.LEIDA, "texto": _ORDEN, "giro": 90, "modelo": "best", "tinta": 0.012}
    }
    _o1, _o2, destino, tessdata = _armar(tmp_path, _pdf_de_paginas(_PDF_139632, segunda))
    _con_modelo_best(tessdata)
    assert _correr(destino, tessdata, "--releer") == 0
    assert releer_falso == [4]  # solo la ilegible
    a = _por_factura(destino)["139632"]
    assert a["qué trae y en qué página del PDF (preliminar)"] == (
        "factura: pág. 1 · historia clínica: pág. 2 · autorización: pág. 3"
        " · orden o fórmula médica: pág. 4"
    )
    assert a["páginas ilegibles (falta la segunda pasada)"] == 0
    pagina = _pagina(destino, "139632", 4)
    assert pagina["cómo se leyó"] == "OCR2"
    assert pagina["segunda pasada"] == "con texto ahora: girada 90°, modelo best"
    texto = _resumen(destino)
    assert (
        "  páginas releídas: 1 · ahora con texto: 1 (girándolas: 1, con el modelo best: 1)" in texto
    )
    assert "con la segunda pasada: 1" in texto
    # La página releída entra en la calidad del OCR, con la que ya tenía texto.
    assert "  calidad del OCR, en las páginas con texto: buena 2 · regular 0 · mala 0" in texto
    con = _base(destino)
    hallado = con.execute(
        "SELECT pagina FROM paginas_texto WHERE paginas_texto MATCH 'hemograma'"
    ).fetchall()
    con.close()
    assert hallado == [(4,)]


def test_la_segunda_pasada_separa_las_paginas_en_blanco(caso, ocr_falso, releer_falso):
    _o1, _o2, destino, tessdata = caso
    _con_modelo_best(tessdata)
    assert _correr(destino, tessdata, "--releer") == 0
    a = _por_factura(destino)["139632"]
    assert a["páginas en blanco (sin tinta)"] == 1
    assert a["páginas ilegibles (falta la segunda pasada)"] == 0
    pagina = _pagina(destino, "139632", 4)
    assert pagina["qué es (preliminar)"] == "en blanco (sin tinta)"
    assert pagina["segunda pasada"] == "en blanco (tinta 0,00 %)"
    assert (
        "  quedaron sin texto: 1 · en blanco: 1 · casi en blanco: 0 · para mirar a mano: 0"
    ) in _resumen(destino)


def test_lo_que_tiene_tinta_y_no_se_lee_queda_para_mirar_a_mano(tmp_path, ocr_falso, releer_falso):
    segunda = {
        "4": {"resultado": ls.CON_TINTA, "texto": "", "giro": 0, "modelo": "best", "tinta": 0.006}
    }
    _o1, _o2, destino, tessdata = _armar(tmp_path, _pdf_de_paginas(_PDF_139632, segunda))
    _con_modelo_best(tessdata)
    assert _correr(destino, tessdata, "--releer") == 0
    a = _por_factura(destino)["139632"]
    assert a["páginas para mirar a mano (con tinta, sin texto legible)"] == 1
    assert a["páginas por mirar (sin clase, ilegibles, sin leer o con tinta sin texto)"] == 1
    assert _pagina(destino, "139632", 4)["segunda pasada"] == "para mirar a mano (tinta 0,60 %)"
    texto = _resumen(destino)
    assert "para mirar a mano: 1" in texto
    # La tabla de las clases no se descuadra con las etiquetas largas.
    lineas = texto.splitlines()
    i = next(n for n, ln in enumerate(lineas) if ln.startswith("QUÉ SON LAS PÁGINAS"))
    titulos, *filas = lineas[i + 1 : lineas.index("", i)]
    assert filas and all(len(f) in (len(titulos), len(titulos) - 10) for f in filas)
    assert (
        "    menos de 0,05 %: 0 · de 0,05 % a 0,2 %: 0 · de 0,2 % a 0,5 %: 0 · más de 0,5 %: 1"
    ) in texto.splitlines()


def test_la_segunda_pasada_no_se_repite_ni_se_pierde_al_reclasificar(
    caso, ocr_falso, releer_falso, monkeypatch
):
    _o1, _o2, destino, tessdata = caso
    _con_modelo_best(tessdata)
    assert _correr(destino, tessdata, "--releer") == 0
    assert releer_falso == [4]
    assert _correr(destino, tessdata, "--releer") == 0
    assert releer_falso == [4]  # no se volvió a releer
    monkeypatch.setattr(ls, "VERSION_DE_LAS_REGLAS", "reglas-nuevas")
    assert _correr(destino, tessdata) == 0
    assert _pagina(destino, "139632", 4)["qué es (preliminar)"] == "en blanco (sin tinta)"


_RUIDO = "a#b x%q z&9 q@w k~l p|o m^n b<v c>x d=s e+r g/h"


@pytest.mark.parametrize(
    "lo_que_dice, clase, metodo",
    [
        ("HISTORIA CLINICA DE URGENCIAS, MOTIVO DE CONSULTA: DOLOR", "historia clínica", "OCR2"),
        ("x%q a#b z&9 q@w k~l p|o m^n", "sin clase", "OCR"),  # no es mejor: se deja
    ],
)
def test_una_sin_clase_con_texto_malo_solo_cambia_si_la_relectura_es_mejor(
    tmp_path, ocr_falso, releer_falso, lo_que_dice, clase, metodo
):
    segunda = {
        "1": {
            "resultado": ls.LEIDA,
            "texto": lo_que_dice,
            "giro": 0,
            "modelo": "normal",
            "tinta": 0.02,
        }
    }
    mala = _pdf_de_paginas([("escaneada", _RUIDO)], segunda)
    _o1, _o2, destino, tessdata = _armar(
        tmp_path, _pdf_de_paginas(_PDF_139632), {"D07_804006936_150000.pdf": mala}
    )
    _con_modelo_best(tessdata)
    assert _correr(destino, tessdata, "--releer") == 0
    assert 1 in releer_falso  # la sin clase con texto malo sí pasó por la segunda pasada
    pagina = _pagina(destino, "150000", 1)
    assert pagina["qué es (preliminar)"] == clase
    assert pagina["cómo se leyó"] == metodo
    # Lo que ya pasó por la segunda pasada no se relee, aunque no haya mejorado.
    vistas = len(releer_falso)
    assert _correr(destino, tessdata, "--releer") == 0
    assert len(releer_falso) == vistas


def test_sin_el_modelo_best_la_segunda_pasada_no_sigue(caso, ocr_falso, releer_falso, capsys):
    _o1, _o2, destino, tessdata = caso
    assert _correr(destino, tessdata, "--releer") == 2
    salida = capsys.readouterr().out
    assert "falta el idioma del OCR para la segunda pasada" in salida
    assert "--bajar-idioma" in salida
    assert releer_falso == []


def test_sin_releer_el_resumen_dice_cuantas_faltan(caso, ocr_falso):
    _o1, _o2, destino, tessdata = caso
    assert _correr(destino, tessdata) == 0
    assert "  faltan por releer: 1 páginas (se releen con --releer)" in _resumen(destino)


def test_el_modelo_best_se_baja_con_su_huella(tmp_path):
    paquete = tmp_path / "spa-1.0.0.tgz"
    paquete.write_bytes(_paquete_npm(b"modelo normal", b"modelo best"))
    carpeta = tmp_path / "tessdata_best"
    huella = hashlib.sha256(b"modelo best").hexdigest()
    assert ls.bajar_idioma(carpeta, paquete.as_uri(), ls.MIEMBRO_DEL_IDIOMA_MEJOR, huella) is None
    assert (carpeta / "spa.traineddata").read_bytes() == b"modelo best"
    otra = tmp_path / "otra"
    problema = ls.bajar_idioma(otra, paquete.as_uri(), ls.MIEMBRO_DEL_IDIOMA_MEJOR, "0" * 64)
    assert "no es el archivo probado" in problema
    assert not (otra / "spa.traineddata").exists()


def _pagina_dibujada(dibujar) -> "pymupdf.Page":
    doc = pymupdf.open()
    pagina = doc.new_page()
    dibujar(pagina)
    return doc, pagina


def test_la_tinta_separa_la_pagina_en_blanco_de_la_firma_y_del_texto():
    blanca = _pagina_dibujada(lambda p: None)
    texto = _pagina_dibujada(
        lambda p: p.insert_textbox(pymupdf.Rect(50, 50, 550, 800), _HISTORIA, fontsize=11)
    )
    desteñido = _pagina_dibujada(
        lambda p: p.insert_textbox(
            pymupdf.Rect(50, 50, 550, 800), _HISTORIA, fontsize=11, color=(0.85, 0.85, 0.85)
        )
    )
    firma = _pagina_dibujada(
        lambda p: p.draw_polyline(
            [pymupdf.Point(150 + i * 3, 600 + (i % 7) * 4) for i in range(60)], width=2
        )
    )
    assert ls.medir_tinta(blanca[1], pymupdf) < ls.UMBRAL_EN_BLANCO
    for _doc, pagina in (texto, desteñido, firma):
        assert ls.medir_tinta(pagina, pymupdf) > ls.UMBRAL_EN_BLANCO


def test_la_copia_del_programa_es_la_del_arranque(tmp_path):
    programa = tmp_path / "programa_de_prueba.py"
    programa.write_bytes(b"version uno")
    rc.recordar_este_programa(programa)
    programa.write_bytes(b"version dos")  # como si el autodespliegue lo cambiara a la mitad
    copia = rc.copiar_este_programa(tmp_path, programa, "x")
    assert copia.read_bytes() == b"version uno"


def _rutas_de_verdad() -> tuple[str, str] | None:
    normal = Path(os.environ.get("AUDITORIA_TESSDATA", "-"))
    mejor = Path(os.environ.get("AUDITORIA_TESSDATA_BEST", "-"))
    if (normal / "spa.traineddata").is_file() and (mejor / "spa.traineddata").is_file():
        return str(normal), str(mejor)
    return None


_URGENCIAS = (
    "HISTORIA CLINICA DE URGENCIAS\nMOTIVO DE CONSULTA: DOLOR ABDOMINAL\n"
    "ENFERMEDAD ACTUAL: PACIENTE REFIERE DOLOR EN EPIGASTRIO DE DOS DIAS\n"
    "EXAMEN FISICO: TA 120/80 FC 78 FR 18 T 36,5\nDIAGNOSTICO: GASTRITIS\nPLAN: OMEPRAZOL 20 MG"
)


def _fotocopia_clara(texto: str):
    """Una fotocopia muy clara: toda la imagen con lo negro pasado a gris claro, en una
    hoja carta. La primera pasada no le saca nada, y la segunda solo la lee con el
    contraste estirado (comprobado el 19-11 con el OCR de verdad: 23 palabras contra 0)."""
    imagen = pytest.importorskip("PIL.Image")
    fuente = pymupdf.open()
    p = fuente.new_page()
    p.insert_textbox(pymupdf.Rect(40, 40, 570, 760), texto, fontsize=11)
    pix = p.get_pixmap(dpi=150)
    img = imagen.frombytes("RGB", (pix.width, pix.height), pix.samples)
    img = img.point(lambda v: 255 - int((255 - v) * 0.15))
    salida = io.BytesIO()
    img.save(salida, "PNG")
    doc = pymupdf.open()
    pagina = doc.new_page(width=612, height=792)
    pagina.insert_image(pagina.rect, stream=salida.getvalue())
    return doc, pagina


def _como_imagen(texto: str, color=(0, 0, 0), giro: int = 0):
    """Una página que solo es imagen del texto (sin texto digital), girada si se pide."""
    fuente = pymupdf.open()
    p = fuente.new_page()
    p.insert_textbox(pymupdf.Rect(50, 50, 550, 800), texto, fontsize=14, color=color)
    pix = p.get_pixmap(dpi=150)
    doc = pymupdf.open()
    pagina = doc.new_page()
    pagina.insert_image(pagina.rect, pixmap=pix, rotate=giro)
    return doc, pagina


@pytest.mark.skipif(
    _rutas_de_verdad() is None,
    reason="necesita AUDITORIA_TESSDATA y AUDITORIA_TESSDATA_BEST con spa.traineddata",
)
def test_la_segunda_pasada_de_verdad_lee_la_girada_y_la_desteñida():
    normal, mejor = _rutas_de_verdad()
    for nombre, (doc, pagina) in {
        "girada": _como_imagen(_HISTORIA, giro=90),
        "desteñida": _como_imagen(_HISTORIA, color=(0.85, 0.85, 0.85)),
        "fotocopia clara": _fotocopia_clara(_URGENCIAS),
    }.items():
        r = ls.releer_pagina(pagina, pymupdf, normal, mejor, 300)
        assert r["resultado"] == ls.LEIDA, nombre
        assert "HISTORIA" in ls.normalizar(r["texto"]), nombre
        assert ls.clasificar_pagina(r["texto"])[0] == "historia clínica", nombre
    _doc, blanca = _pagina_dibujada(lambda p: None)
    assert ls.releer_pagina(blanca, pymupdf, normal, mejor, 300)["resultado"] == ls.EN_BLANCO


@pytest.mark.skipif(
    _rutas_de_verdad() is None
    or Path(_rutas_de_verdad()[1]) != Path(_rutas_de_verdad()[0]).parent / "tessdata_best",
    reason="necesita AUDITORIA_TESSDATA y, al lado, tessdata_best con spa.traineddata",
)
def test_la_segunda_pasada_de_verdad_en_dos_procesos(tmp_path):
    normal, _mejor = _rutas_de_verdad()
    doc = pymupdf.open(stream=_pdf_de_paginas([("digital", _FACTURA_139632)]), filetype="pdf")
    for extra, _pag in (
        _como_imagen(_HISTORIA, giro=90),  # la primera pasada la lee al revés
        _pagina_dibujada(lambda p: None),  # en blanco
    ):
        doc.insert_pdf(extra)
    _o1, _o2, destino, _t = _armar(tmp_path, doc.tobytes())
    argumentos = ["--destino", str(destino), "--tessdata", normal, "--procesos", "2"]
    assert ls.main(argumentos + ["--releer"]) == 0
    paginas = [p for p in _hoja(destino, "Paginas") if p["factura"] == "139632"]
    assert paginas[1]["qué es (preliminar)"] == "historia clínica"
    assert paginas[1]["cómo se leyó"] == "OCR2"
    assert paginas[1]["segunda pasada"].startswith("con texto ahora: girada")
    assert paginas[2]["qué es (preliminar)"] == "en blanco (sin tinta)"


def test_la_segunda_pasada_prueba_los_giros_y_el_modelo_best(monkeypatch):
    """El orden de la segunda pasada, con un OCR de mentira: solo lee la página
    acostada (girada), y entera solo con el modelo best."""
    _doc, pagina = _pagina_dibujada(
        lambda p: p.insert_textbox(pymupdf.Rect(50, 50, 550, 800), _HISTORIA, fontsize=11)
    )
    vistas = []

    def ocr(pix, fitz, tessdata):
        acostada = pix.width > pix.height
        vistas.append((tessdata, acostada))
        if not acostada:
            return ""
        return _HISTORIA if tessdata == "BEST" else "HISTORIA"

    monkeypatch.setattr(ls, "_ocr_de_imagen", ocr)
    r = ls.releer_pagina(pagina, pymupdf, "NORMAL", "BEST", 300)
    assert r["resultado"] == ls.LEIDA
    assert (r["giro"], r["modelo"]) == (90, "best")
    assert vistas[0] == ("NORMAL", False)  # primero, derecha y con el modelo normal
    # Sin texto, la tinta decide: esta página tiene tinta, la blanca no.
    monkeypatch.setattr(ls, "_ocr_de_imagen", lambda pix, fitz, tessdata: "")
    assert ls.releer_pagina(pagina, pymupdf, "NORMAL", "BEST", 300)["resultado"] == ls.CON_TINTA
    _doc2, blanca = _pagina_dibujada(lambda p: None)
    assert ls.releer_pagina(blanca, pymupdf, "NORMAL", "BEST", 300)["resultado"] == ls.EN_BLANCO


# ═══════════════════════════════════════════════════════════════════════
#  7 · La versión 4 (19-11, con lo que mostró la segunda pasada en el PC)
# ═══════════════════════════════════════════════════════════════════════


@pytest.mark.parametrize(
    "tinta, etiqueta",
    [
        (0.0, ls.EN_BLANCO),
        (0.00049, ls.EN_BLANCO),
        (0.0005, ls.CASI_EN_BLANCO),
        (0.0012, ls.CASI_EN_BLANCO),
        (0.002, ls.CON_TINTA),
        (0.006, ls.CON_TINTA),
        (None, ls.CON_TINTA),  # sin la medida, a mirar a mano: así no se esconde nada
    ],
)
def test_la_tinta_dice_si_la_pagina_sin_texto_esta_en_blanco_casi_o_para_mirar(tinta, etiqueta):
    assert ls.sin_texto_por_tinta(tinta) == etiqueta


def _motas(pagina) -> None:
    """Treinta puntos sueltos, como las motas de un escáner: 0,12 % de tinta."""
    for i in range(30):
        pagina.draw_circle(
            pymupdf.Point(90 + (i * 53) % 430, 120 + (i * 97) % 600),
            1.5,
            color=(0, 0, 0),
            fill=(0, 0, 0),
        )


def test_una_pagina_con_motas_y_sin_texto_queda_casi_en_blanco(monkeypatch):
    _doc, pagina = _pagina_dibujada(_motas)
    assert ls.UMBRAL_EN_BLANCO <= ls.medir_tinta(pagina, pymupdf) < ls.UMBRAL_CASI_EN_BLANCO
    monkeypatch.setattr(ls, "_ocr_de_imagen", lambda pix, fitz, tessdata: "")
    r = ls.releer_pagina(pagina, pymupdf, "NORMAL", "BEST", 300)
    assert r["resultado"] == ls.CASI_EN_BLANCO


def test_lo_ya_releido_se_vuelve_a_etiquetar_por_su_tinta_sin_releerlo(
    tmp_path, ocr_falso, releer_falso
):
    """Lo que pasa en el PC al pasar a la versión 4: la segunda pasada de la versión 3
    dejó «para mirar a mano» una página con 0,1 % de tinta. Ahora queda casi en blanco,
    con la tinta que ya estaba guardada y sin volver a leerla."""
    segunda = {
        "4": {"resultado": ls.CON_TINTA, "texto": "", "giro": 0, "modelo": "best", "tinta": 0.001}
    }
    _o1, _o2, destino, tessdata = _armar(tmp_path, _pdf_de_paginas(_PDF_139632, segunda))
    _con_modelo_best(tessdata)
    assert _correr(destino, tessdata, "--releer") == 0
    assert releer_falso == [4]
    con = _base(destino)  # así quedó con la versión 3: otra huella de las reglas
    con.execute("UPDATE folios SET version = 'reglas-de-la-version-3'")
    con.commit()
    con.close()
    assert _correr(destino, tessdata) == 0
    assert releer_falso == [4]  # no se volvió a leer
    pagina = _pagina(destino, "139632", 4)
    assert pagina["qué es (preliminar)"] == ls.CASI_EN_BLANCO
    assert pagina["segunda pasada"] == "casi en blanco (tinta 0,10 %)"
    a = _por_factura(destino)["139632"]
    assert a["páginas casi en blanco (motas o una marca pequeña)"] == 1
    assert a["páginas para mirar a mano (con tinta, sin texto legible)"] == 0
    assert a["páginas por mirar (sin clase, ilegibles, sin leer o con tinta sin texto)"] == 0
    con = _base(destino)
    assert con.execute("SELECT resultado FROM relectura").fetchall() == [(ls.CASI_EN_BLANCO,)]
    con.close()
    texto = _resumen(destino)
    assert "casi en blanco: 1 · para mirar a mano: 0" in texto
    assert "    menos de 0,05 %: 0 · de 0,05 % a 0,2 %: 1" in texto


def test_si_cambia_un_umbral_de_la_tinta_las_paginas_cambian_solas(
    tmp_path, ocr_falso, releer_falso, monkeypatch
):
    segunda = {
        "4": {
            "resultado": ls.CASI_EN_BLANCO,
            "texto": "",
            "giro": 0,
            "modelo": "best",
            "tinta": 0.001,
        }
    }
    _o1, _o2, destino, tessdata = _armar(tmp_path, _pdf_de_paginas(_PDF_139632, segunda))
    _con_modelo_best(tessdata)
    assert _correr(destino, tessdata, "--releer") == 0
    assert _pagina(destino, "139632", 4)["qué es (preliminar)"] == ls.CASI_EN_BLANCO
    # Como si Yesid viera firmas en las de 0,1 %: el umbral baja y la huella cambia sola.
    monkeypatch.setattr(ls, "UMBRAL_CASI_EN_BLANCO", 0.0008)
    monkeypatch.setattr(ls, "VERSION_DE_LAS_REGLAS", ls._huella_de_las_reglas())
    assert _correr(destino, tessdata) == 0
    assert releer_falso == [4]
    assert _pagina(destino, "139632", 4)["qué es (preliminar)"] == ls.CON_TINTA


def test_cada_clase_va_en_un_solo_grupo_del_tipo_de_pdf():
    clases = {c for c, _fuertes, _debiles in ls._CLASES}
    grupos = (ls.COBRO, ls.ATENCION, ls.ADMINISTRATIVAS)
    for clase in clases:
        assert sum(clase in g for g in grupos) == 1, clase
    assert set().union(*grupos) == clases


@pytest.mark.parametrize(
    "clases, tipo",
    [
        ({"factura", "historia clínica", "autorización"}, ls.CON_SOPORTES),
        ({"factura", "recibido del usuario"}, ls.CON_SOPORTES),
        ({"orden o fórmula médica"}, ls.CON_SOPORTES),
        ({"factura", "afiliación", "documento de identidad"}, ls.SOLO_ADMINISTRATIVOS),
        ({"autorización"}, ls.SOLO_ADMINISTRATIVOS),
        ({"factura"}, ls.SOLO_COBRO),
        ({"factura", "detalle de cargos"}, ls.SOLO_COBRO),
        (set(), ls.NADA),
    ],
)
def test_el_tipo_de_pdf_sale_de_las_clases_de_sus_paginas(clases, tipo):
    assert ls.tipo_de_pdf(clases) == tipo


_FACTURA_150000 = "FACTURA ELECTRONICA DE VENTA No. 150000\nCLINICA DE PRUEBA\nTOTAL A PAGAR 30.000"
_AFILIACION = "CERTIFICADO DE AFILIACION\nEPS DE PRUEBA\nESTADO DEL AFILIADO: ACTIVO"
_SIN_CLASE = "UN TEXTO CUALQUIERA QUE NO DICE NADA DE NINGÚN SOPORTE CONOCIDO"


def _tabla_del_resumen(texto: str, titulo: str) -> list[list[str]]:
    """Las filas de una tabla del resumen, hasta la línea en blanco o la leyenda."""
    lineas = texto.splitlines()
    i = next(n for n, ln in enumerate(lineas) if ln.startswith(titulo))
    filas = []
    for ln in lineas[i + 1 :]:
        if not ln.strip() or ln.startswith("  - "):
            break
        filas.append(re.split(r"\s{2,}", ln.strip()))
    return filas


def test_dice_el_tipo_de_pdf_de_cada_factura_y_cuantas_tienen_paginas_por_mirar(
    tmp_path, ocr_falso
):
    administrativa = _pdf_de_paginas(
        [("digital", _FACTURA_150000), ("digital", _AFILIACION), ("digital", _SIN_CLASE)]
    )
    _o1, _o2, destino, tessdata = _armar(
        tmp_path, _pdf_de_paginas(_PDF_139632), {"D07_804006936_150000.pdf": administrativa}
    )
    assert _correr(destino, tessdata) == 0
    f = _por_factura(destino)
    assert f["139632"]["tipo de PDF (preliminar)"] == ls.CON_SOPORTES
    assert f["150000"]["tipo de PDF (preliminar)"] == ls.SOLO_ADMINISTRATIVOS
    por_mirar = "páginas por mirar (sin clase, ilegibles, sin leer o con tinta sin texto)"
    assert f["139632"][por_mirar] == 1  # la ilegible, que todavía no se ha releído
    assert f["150000"][por_mirar] == 1  # la sin clase
    texto = _resumen(destino)
    assert _tabla_del_resumen(texto, "EL TIPO DE PDF DE ESAS FACTURAS") == [
        ["tipo", "facturas", "con páginas por mirar", "con casi en blanco"],
        ["con soportes de la atención", "1", "1", "0"],
        ["solo papeles administrativos", "1", "1", "0"],
        ["solo el cobro", "0", "0", "0"],
        ["nada que se reconozca", "0", "0", "0"],
    ]
    i = texto.index("LAS MISMAS, SEGÚN LO QUE DIJO COMPARTA EN EL RECURSO")
    assert texto[i:].splitlines()[1:8] == [
        "  listados de radicación, no los soportes del Anexo 5: 1 leídas",
        "      con soportes de la atención: 1 (reclamado $51.500; con registros clínicos: 1)",
        "      sin soportes de la atención: 0",
        "  no se aportó nada para esta factura: 1 leídas",
        "      con soportes de la atención: 0 (reclamado $0; con registros clínicos: 0)",
        "      solo papeles administrativos: 1",
        # Solo cuenta las que no traen soportes: la 139632 tiene una por mirar, y no va aquí.
        "      de las que no traen soportes de la atención, con páginas por mirar: 1",
    ]


def test_la_calidad_del_ocr_solo_cuenta_las_paginas_con_texto(caso, ocr_falso):
    _o1, _o2, destino, tessdata = caso
    assert _correr(destino, tessdata) == 0
    # La página 4 está en blanco: no es un OCR malo, y no cuenta.
    lineas = _resumen(destino).splitlines()
    assert "  calidad del OCR, en las páginas con texto: buena 1 · regular 0 · mala 0" in lineas


# Un PDF que abre bien y no tiene páginas: PyMuPDF no deja guardar uno así, va a mano.
_PDF_SIN_PAGINAS = (
    b"%PDF-1.4\n1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
    b"2 0 obj << /Type /Pages /Kids [] /Count 0 >> endobj\n"
    b"trailer << /Root 1 0 R >>\n%%EOF\n"
)


def test_un_pdf_sin_paginas_cuenta_como_leido(tmp_path, ocr_falso, capsys):
    _o1, _o2, destino, tessdata = _armar(
        tmp_path, _pdf_de_paginas(_PDF_139632), {"D07_804006936_150000.pdf": _PDF_SIN_PAGINAS}
    )
    assert _correr(destino, tessdata) == 0
    assert _por_factura(destino)["150000"]["estado"] == ls.SIN_PAGINAS
    lineas = _resumen(destino).splitlines()
    assert "  con su PDF leído, pero sin páginas: 1" in lineas
    assert "  leídos: 2 (sin páginas: 1) · faltan: 0" in lineas
    capsys.readouterr()
    assert _correr(destino, tessdata) == 0
    assert "En esta corrida: 0 PDF" in capsys.readouterr().out


# ═══════════════════════════════════════════════════════════════════════
#  8 · La versión 2026-11-20 (con la corrida con --todas del PC, el 20-11 a las 09:55)
# ═══════════════════════════════════════════════════════════════════════

_LISTADO = (
    "RELACION DE CUENTAS RADICADAS EN LA EPS DE PRUEBA\nFACTURA 150000 DEL MES DE JULIO\n"
    "RECIBIDO PARA REVISION"
)


def _bloque(texto: str, titulo: str) -> list[str]:
    """Las líneas de una sección del resumen, desde su título hasta la línea en blanco."""
    lineas = texto.splitlines()
    i = next(n for n, x in enumerate(lineas) if x.startswith(titulo))
    fin = next((n for n in range(i + 1, len(lineas)) if not lineas[n]), len(lineas))
    return lineas[i:fin]


def test_la_corrida_con_todas_dice_que_leyo_de_las_facturas_sin_la_81(caso, ocr_falso):
    """Lo del PC el 20-11: las de la 8.1 ya estaban leídas, y `--todas` leyó las demás.
    Sus páginas salían debajo de las de la 8.1, como si fueran de ellas."""
    _o1, _o2, destino, tessdata = caso
    assert _correr(destino, tessdata) == 0
    ocr_falso.clear()
    assert _correr(destino, tessdata, "--todas") == 0
    assert ocr_falso == [1]  # solo la epicrisis escaneada de la 139700
    texto = _resumen(destino)
    corrida = _bloque(texto, "ESTA CORRIDA")
    assert corrida[:3] == [
        "ESTA CORRIDA: 2 PDF leídos",
        "  de las facturas con la 8.1: 0",
        "  de las facturas sin la 8.1 (--todas): 2",
    ]
    assert corrida[3].startswith("  páginas con OCR: 1 en ")
    # Las páginas de la 8.1 son las mismas de antes: nada de esta corrida va debajo.
    assert "en esta corrida" not in "\n".join(_bloque(texto, "PÁGINAS: 4"))
    assert _bloque(texto, "LAS FACTURAS SIN LA 8.1") == [
        "LAS FACTURAS SIN LA 8.1 (leídas con --todas): 2",
        "  con PDF con su número: 2 · sin él: 0 · con su PDF ya leído: 2",
        "  PDF distintos de esas facturas: 2 · leídos: 2 · faltan: 0",
        "  páginas: 2 · con texto digital: 1 · con OCR: 1 · sin texto: 0",
        "  el tipo de su PDF (preliminar):",
        "    con soportes de la atención: 1",
        "    solo papeles administrativos: 0",
        "    solo el cobro: 1",
        "    nada que se reconozca: 0",
        "  el detalle está en el Excel: hoja Por_factura, con «glosa 8.1» = no",
    ]


def test_sin_todas_la_corrida_solo_trae_la_81(caso, ocr_falso):
    _o1, _o2, destino, tessdata = caso
    assert _correr(destino, tessdata) == 0
    texto = _resumen(destino)
    corrida = _bloque(texto, "ESTA CORRIDA")
    assert corrida[:2] == ["ESTA CORRIDA: 1 PDF leídos", "  de las facturas con la 8.1: 1"]
    assert corrida[2].startswith("  páginas con OCR: 2 en ")
    assert "--todas" not in texto
    assert "--demas" not in texto
    assert "LAS FACTURAS SIN LA 8.1" not in texto


def test_una_corrida_sin_nada_por_leer_lo_dice(caso, ocr_falso):
    _o1, _o2, destino, tessdata = caso
    assert _correr(destino, tessdata, "--todas") == 0
    assert _correr(destino, tessdata, "--todas") == 0
    assert _bloque(_resumen(destino), "ESTA CORRIDA") == [
        "ESTA CORRIDA: no quedaba ningún PDF por leer; las cifras son de lo ya leído"
    ]


def test_con_demas_lee_los_otros_pdf_escaneados_y_la_busqueda_los_ve(tmp_path, ocr_falso):
    """Un listado escaneado, que no es el PDF de ninguna factura, nombra la 150000, que
    no tiene PDF. Con --demas pasa por el OCR, y la búsqueda de las pendientes lo ve.
    El PDF escaneado de la 139700 (sin la 8.1) es de una factura: --demas no lo lee."""
    import buscar_pendientes as bp

    listado = _pdf_de_paginas([("escaneada", _LISTADO), ("escaneada", "")])  # y una en blanco
    _o1, _o2, destino, tessdata = _armar(
        tmp_path, _pdf_de_paginas(_PDF_139632), {"LISTADO DE RADICACION.pdf": listado}
    )
    assert _correr(destino, tessdata, "--demas") == 0
    assert ocr_falso == [3, 4, 1, 2]  # las dos escaneadas de la 139632, y después el listado
    con = _base(destino)
    hechos = con.execute("SELECT COUNT(*) FROM folios_hechos").fetchone()[0]
    leido = con.execute(
        "SELECT COUNT(*) FROM paginas WHERE metodo = 'OCR' AND texto LIKE '%FACTURA 150000%'"
    ).fetchone()[0]
    con.close()
    assert (hechos, leido) == (2, 1)
    texto = _resumen(destino)
    assert _bloque(texto, "ESTA CORRIDA")[:3] == [
        "ESTA CORRIDA: 2 PDF leídos",
        "  de las facturas con la 8.1: 1",
        "  de los demás PDF escaneados (--demas): 1",
    ]
    assert _bloque(texto, "LOS DEMÁS PDF ESCANEADOS") == [
        "LOS DEMÁS PDF ESCANEADOS (--demas): 1",
        "  son los que no son el PDF de una factura: listados, expediente, anexos",
        "  leídos: 1 · faltan: 0",
        "  páginas: 2 · con texto: 1 · sin texto: 1",
        "  su texto quedó en la base: BUSCAR_PENDIENTES_AUDITORIA.cmd ya busca ahí",
    ]
    assert "LISTADO" not in texto  # GC-03: ni el nombre del archivo
    assert bp.main(["--destino", str(destino), "--sin-excel"]) == 0
    r = sorted((destino / "00_CONTROL_Y_BITACORA").glob("RESUMEN_PARA_EL_CHAT_PENDIENTES_*.txt"))
    pendientes = r[-1].read_text(encoding="utf-8")
    assert "facturas pendientes nombradas en un documento que no es una lista: 1" in pendientes


def test_con_todas_y_demas_el_resumen_cabe_en_la_pantalla(tmp_path, ocr_falso):
    listado = _pdf_de_paginas([("escaneada", _LISTADO)])
    _o1, _o2, destino, tessdata = _armar(
        tmp_path, _pdf_de_paginas(_PDF_139632), {"LISTADO DE RADICACION.pdf": listado}
    )
    assert _correr(destino, tessdata, "--todas", "--demas") == 0
    texto = _resumen(destino)
    assert _bloque(texto, "ESTA CORRIDA")[:4] == [
        "ESTA CORRIDA: 4 PDF leídos",
        "  de las facturas con la 8.1: 1",
        "  de las facturas sin la 8.1 (--todas): 2",  # la 139700 y la CGU, con texto digital
        "  de los demás PDF escaneados (--demas): 1",
    ]
    assert [x for x in texto.splitlines() if len(x) > 100] == []
    assert all(x == x.rstrip() for x in texto.splitlines())


def test_los_otros_escaneados_no_traen_pdf_de_facturas_ni_copias(tmp_path, ocr_falso):
    """Solo los PDF distintos con páginas sin texto digital que no son de ninguna factura
    reclamada: ni la copia de la 139632 en el recurso, ni el PDF de la 139700 (sin la
    8.1), ni los formularios con texto digital."""
    listado = _pdf_de_paginas([("escaneada", _LISTADO)])
    _o1, _o2, destino, _tessdata = _armar(
        tmp_path, _pdf_de_paginas(_PDF_139632), {"LISTADO DE RADICACION.pdf": listado}
    )
    con = ls.rl.abrir_para_consultar(destino)
    raices = {n: Path(r) for n, r in con.execute("SELECT numero, ruta FROM origenes")}
    facturas, _a, _f = ls.rl.buscar_lista_de_facturas(con, raices, None)
    rel = ls.rl.relacionar(facturas, ls.rl.documentos_de_los_origenes(con), "804006936")
    otros = ls.otros_escaneados(con, rel)
    nombres = [
        con.execute("SELECT nombre FROM documentos WHERE id=?", (d,)).fetchone()[0] for d in otros
    ]
    con.close()
    assert [n.rsplit("/", 1)[-1] for n in nombres] == ["LISTADO DE RADICACION.pdf"]
