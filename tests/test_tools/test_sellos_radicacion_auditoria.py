"""El sello de recibido de Comparta en el PDF de cada factura (auditoría Guane / Comparta,
10-12-2026).

Lo propuso Claude («buscar en las facturas escaneadas el sello de recibido de Comparta»)
y Yesid contestó: «si hazlo». La herramienta es
`tools/auditoria_documental/sellos_radicacion.py`, y corre sobre la base de las etapas 1, 2
y 5, sin repetir el OCR.

Lo que se comprueba aquí, con textos y carpetas inventados (ninguna factura ni paciente de
verdad):
- el detector reconoce el sello de Comparta, también con el cero y el uno del OCR, y deja
  como «posible» el que no trae el nombre de Comparta;
- no cuentan el recibido del paciente, las fechas imposibles, las de otros años ni las que
  quedan lejos de la palabra;
- de cada factura sale el mejor sello de sus dos PDF (la acreencia y el archivo de la
  Clínica), con la página, qué es esa página y dónde está el PDF;
- avisa cuando la fecha del sello es anterior a la factura o la misma;
- distingue la factura sin PDF de la que tiene PDF sin leer;
- el resumen para el chat trae solo cifras, cuadra con el Excel y cabe en la pantalla
  (GC-03);
- no escribe en la base.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools" / "auditoria_documental"))
import leer_soportes as ls  # noqa: E402
import sellos_radicacion as sr  # noqa: E402

from .test_glosadas_soportes_auditoria import _con_la_clinica  # noqa: E402
from .test_leer_soportes_auditoria import (  # noqa: E402
    _FACTURA_139632,
    _FACTURA_150000,
    _PDF_139632,
    _armar,
    _correr,
    _pdf_de_paginas,
)
from .test_relacionar_auditoria import _PACIENTE  # noqa: E402

openpyxl = pytest.importorskip("openpyxl")


# ═══════════════════════════════════════════════════════════════════════
#  El detector, con textos armados
# ═══════════════════════════════════════════════════════════════════════


@pytest.mark.parametrize(
    "texto, fecha, palabra",
    [
        ("COMPARTA EPS-S\nRECIBIDO\n15 FEB 2019\nHORA 10:30", dt.date(2019, 2, 15), "RECIBIDO"),
        ("C0MPARTA EPS\nRECIBID0 15/02/19", dt.date(2019, 2, 15), "RECIBIDO"),
        ("RAD1CADO 2019-02-15 COMP4RTA", dt.date(2019, 2, 15), "RADICADO"),
        ("Comparta EPS-S · Radicación 3 de marzo de 2020", dt.date(2020, 3, 3), "RADICACIÓN"),
        ("VENTANILLA ÚNICA COMPARTA 15-SEPT-2019", dt.date(2019, 9, 15), "VENTANILLA"),
        ("COMPARTA RECIBIDO 15 SET 2019", dt.date(2019, 9, 15), "RECIBIDO"),
    ],
)
def test_reconoce_el_sello_de_comparta(texto, fecha, palabra):
    s = sr.sello_en(texto)
    assert s is not None
    assert s["nivel"] == sr.SELLO
    assert s["fecha"] == fecha
    assert s["palabra"] == palabra


def test_sin_el_nombre_de_comparta_es_un_posible_sello():
    s = sr.sello_en("RECIBIDO 15/02/2019 FIRMA ____")
    assert s is not None and s["nivel"] == sr.POSIBLE
    assert s["fecha"] == dt.date(2019, 2, 15)


@pytest.mark.parametrize(
    "texto",
    [
        "RECIBI A SATISFACCION 15/02/2019 COMPARTA",
        "RECIBIDO A SATISFACCIÓN 15/02/2019",
        "COMPROBANTE DE RECIBIDO 15/02/2019 COMPARTA",
        "RECIBIDO 15/02/2019 FIRMA DEL USUARIO",
    ],
)
def test_el_recibido_del_paciente_no_es_el_sello(texto):
    assert sr.sello_en(texto) is None


@pytest.mark.parametrize(
    "texto",
    [
        "COMPARTA RECIBIDO",  # sin fecha
        "COMPARTA RECIBIDO 15/02/2030",  # un año fuera del caso
        "COMPARTA RECIBIDO 15/02/2017",
        "COMPARTA RECIBIDO 31/02/2019",  # un día que no existe
        "COMPARTA RECIBIDO 15/13/2019",
        "COMPARTA RECIBIDO " + "X" * 200 + " 15/02/2019",  # lejos de la palabra
        "COMPARTA RECIBIDO NIT 890.208.758-1 TOTAL 51.500.000",  # números que no son fechas
        "COMPARTA 15/02/2019",  # sin palabra de recibido
    ],
)
def test_sin_fecha_valida_cerca_no_hay_sello(texto):
    assert sr.sello_en(texto) is None


def test_el_año_de_dos_cifras_es_de_este_siglo():
    assert sr.fechas_en("15-02-20")[0][2] == dt.date(2020, 2, 15)


def test_la_fecha_es_la_mas_cercana_a_la_palabra():
    s = sr.sello_en("FECHA DE LA FACTURA 02/01/2019 Y ALGO MAS RECIBIDO 15/02/2019 COMPARTA")
    assert s["fecha"] == dt.date(2019, 2, 15)


def test_el_de_comparta_gana_al_posible_de_la_misma_pagina():
    texto = "RADICADO 01/01/2019 " + "Y" * 300 + " COMPARTA RECIBIDO 15/02/2019"
    s = sr.sello_en(texto)
    assert s["nivel"] == sr.SELLO
    assert s["fecha"] == dt.date(2019, 2, 15)


def _pagina(n: int, texto: str, clase: str = "factura") -> tuple:
    return (n, clase, "", ls.METODO_OCR, 0.9, texto)


def test_de_los_pdf_de_un_lugar_sale_el_mejor_sello():
    folios = {
        1: [_pagina(1, "RECIBIDO 01/02/2019")],
        2: [_pagina(1, "NADA"), _pagina(3, "COMPARTA RECIBIDO 15/02/2019", "sin clase")],
    }
    r = sr.sello_de_los_pdf([1, 2], folios, {1, 2})
    assert r["resultado"] == sr.SELLO
    assert (r["documento"], r["pagina"], r["clase"]) == (2, 3, "sin clase")
    assert sr.sello_de_los_pdf([], folios, set())["resultado"] == sr.SIN_PDF
    assert sr.sello_de_los_pdf([9], folios, set())["resultado"] == sr.SIN_LEER
    assert sr.sello_de_los_pdf([9], folios, {9})["resultado"] == sr.SIN_SELLO, (
        "leído y sin páginas: sin sello"
    )
    assert sr.sello_de_los_pdf([1], {1: [_pagina(1, "NADA")]}, {1})["resultado"] == sr.SIN_SELLO


@pytest.mark.parametrize(
    "acreencia, clinica, esperado, lugar",
    [
        (sr.POSIBLE, sr.SELLO, sr.SELLO, sr.CLINICA),
        (sr.SELLO, sr.SELLO, sr.SELLO, sr.ACREENCIA),
        (sr.POSIBLE, sr.POSIBLE, sr.POSIBLE, sr.ACREENCIA),
        (sr.SIN_PDF, sr.POSIBLE, sr.POSIBLE, sr.CLINICA),
        (sr.SIN_LEER, sr.SIN_SELLO, sr.SIN_SELLO, ""),
        (sr.SIN_PDF, sr.SIN_LEER, sr.SIN_LEER, ""),
        (sr.SIN_PDF, sr.SIN_PDF, sr.SIN_PDF, ""),
    ],
)
def test_el_resultado_de_la_factura(acreencia, clinica, esperado, lugar):
    r, de_donde = sr.resultado_de_factura({"resultado": acreencia}, {"resultado": clinica})
    assert (r["resultado"], de_donde) == (esperado, lugar)


def test_la_alerta_de_la_fecha():
    assert sr.alerta_de_la_fecha(dt.date(2019, 1, 1), "2019-01-02") == sr.ANTERIOR
    assert sr.alerta_de_la_fecha(dt.date(2019, 1, 2), "2019-01-02") == sr.LA_MISMA
    assert sr.alerta_de_la_fecha(dt.date(2019, 1, 3), "2019-01-02") == ""
    assert sr.alerta_de_la_fecha(None, "2019-01-02") == ""
    assert sr.alerta_de_la_fecha(dt.date(2019, 1, 3), None) == ""


def _factura(numero: str, fecha: str, reclamado: int) -> dict:
    d, m, a = fecha.split("/")
    return {
        "numero": numero,
        "prefijo": "",
        "tal_cual": numero,
        "fecha": fecha,
        "fecha_iso": f"{a}-{int(m):02d}-{int(d):02d}",
        "reclamado": reclamado,
    }


def test_sin_la_sabana_el_resumen_no_habla_de_la_81():
    facturas = [_factura("111111", "1/02/2019", 1000), _factura("222222", "1/02/2019", 500)]
    folios = {1: [_pagina(1, "COMPARTA RECIBIDO 15/02/2019")]}
    filas = sr.armar_filas(
        facturas,
        None,
        None,
        {"111111": [1]},
        {},
        {("111111", 1): ["origen 2: A.zip → a.pdf", "origen 1: B.zip → a.pdf"]},
        folios,
        {1},
    )
    uno, dos = (dict(zip(sr.TITULOS, f["valores"])) for f in filas)
    assert uno["sello"] == sr.SELLO
    assert uno["¿glosa 8.1?"] == ""
    assert uno["dónde está ese PDF"] == "origen 2: A.zip → a.pdf (y 1 copia más)"
    assert dos["sello"] == sr.SIN_PDF
    assert dos["dónde está ese PDF"] == ""
    resumen = sr.armar_resumen(filas, None)
    assert "(sin la sábana del recurso no se sabe cuáles tienen la 8.1)" in resumen
    assert "con la 8.1" not in resumen


def test_los_renglones_largos_se_parten_para_la_pantalla():
    renglones = sr._renglones("qué es esa página", [("una clase de nombre largo", 1000)] * 9)
    assert len(renglones) > 1
    assert all(len(x) <= 100 for x in renglones)
    assert " ".join(x.strip() for x in renglones).count("1.000") == 9


# ═══════════════════════════════════════════════════════════════════════
#  La corrida completa, con carpetas inventadas
# ═══════════════════════════════════════════════════════════════════════


@pytest.fixture
def ocr(monkeypatch):
    """El OCR de mentira de las pruebas de la lectura: devuelve lo que la página escaneada
    «dice» en los datos del PDF."""

    def falso(pagina, tessdata, dpi=300):
        return json.loads(pagina.parent.metadata.get("keywords") or "{}").get(
            str(pagina.number + 1), ""
        )

    monkeypatch.setattr(ls, "ocr_de_la_pagina", falso)


_SELLO_150000 = "COMPARTA EPS-S\nRECIBIDO\n10 MAY 2021\nHORA 10:30 FOLIOS 2"
_ARCHIVO = {
    # 150000 (8.1, sin PDF en la acreencia): la factura y, en la página 2, el sello.
    "150000.pdf": _pdf_de_paginas([("escaneada", _FACTURA_150000), ("escaneada", _SELLO_150000)]),
    # 139632 (8.1): la factura con un «RADICADO» y la misma fecha de la factura, sin el
    # nombre de Comparta: posible sello, con alerta.
    "CGU139632.pdf": _pdf_de_paginas([("escaneada", _FACTURA_139632 + "\nRADICADO 2/01/2019")]),
}
_EXCEL = "SELLOS_DE_RADICACION_*.xlsx"


def _sellos(destino: Path) -> tuple[str, dict[str, list[dict]]]:
    """Corre la herramienta y devuelve (el resumen para el chat, las hojas del Excel)."""
    assert sr.main(["--destino", str(destino)]) == 0
    r = sorted((destino / "00_CONTROL_Y_BITACORA").glob("RESUMEN_PARA_EL_CHAT_SELLOS_*.txt"))
    texto = r[-1].read_text(encoding="utf-8")
    excel = sorted((destino / "08_CRUCE_DEMANDA_FACTURAS_SOPORTES").glob(_EXCEL))
    wb = openpyxl.load_workbook(excel[-1], read_only=True)
    hojas = {}
    for ws in wb.worksheets:
        if ws.title == "Resumen":
            continue
        filas = list(ws.iter_rows(values_only=True))
        hojas[ws.title] = [dict(zip(filas[0], f)) for f in filas[1:]]
    wb.close()
    return texto, hojas


def _tabla(texto: str) -> dict[str, list[str]]:
    """La tabla del resumen: de cada fila, sus cifras."""
    lineas = texto.splitlines()
    i = next(n for n, x in enumerate(lineas) if x.strip().startswith("sello  "))
    tabla = {}
    for x in lineas[i + 1 :]:
        if not x.strip() or x.startswith("  ("):
            break
        nombre = x[2:].split("  ")[0].strip()
        tabla[nombre] = x[2 + len(nombre) :].split()
    return tabla


def test_cada_factura_con_su_sello_su_pagina_y_su_pdf(tmp_path, ocr):
    destino, tessdata = _con_la_clinica(tmp_path, _ARCHIVO)
    assert _correr(destino, tessdata, "--todas", "--demas") == 0
    _texto, hojas = _sellos(destino)
    todas = {str(f["factura"]): f for f in hojas["Todas"]}
    assert list(todas) == ["139632", "139700", "CGU-183132", "150000"], "el orden del CSV"
    s = todas["150000"]
    assert s["sello"] == sr.SELLO
    assert s["fecha del sello"] == "10/05/2021"
    assert (s["en qué PDF"], s["página"]) == (sr.CLINICA, 2)
    assert s["palabra que lo marcó"] == "RECIBIDO"
    assert "10 MAY 2021" in s["frase donde se vio (preliminar)"]
    assert "CONSOLIDADO FACTURACION/150000.pdf" in s["dónde está ese PDF"]
    assert s["en el PDF de la acreencia"] == sr.SIN_PDF
    assert s["en el PDF del archivo de la Clínica"] == f"{sr.SELLO} (pág. 2)"
    assert s["alerta"] is None, "el sello es posterior a la factura (5/05/2021)"
    p = todas["139632"]
    assert p["sello"] == sr.POSIBLE
    assert (p["en qué PDF"], p["página"], p["qué es esa página (preliminar)"]) == (
        sr.CLINICA,
        1,
        "factura",
    )
    assert p["alerta"] == sr.LA_MISMA
    assert p["en el PDF de la acreencia"] == sr.SIN_SELLO
    for n in ("139700", "CGU-183132"):
        assert todas[n]["sello"] == sr.SIN_SELLO
        assert todas[n]["en el PDF del archivo de la Clínica"] == sr.SIN_PDF
        assert todas[n]["dónde está ese PDF"] is None
    assert [str(f["factura"]) for f in hojas["Con_sello"]] == ["150000"]
    assert [str(f["factura"]) for f in hojas["Posible_sello"]] == ["139632"]


def test_el_pdf_de_la_clinica_sin_leer_no_es_sin_pdf(tmp_path, ocr):
    """Sin `--demas`, la etapa 5 no leyó el archivo de la Clínica: la 150000 tiene PDF, pero
    sin leer, y no se confunde con la que no tiene."""
    destino, tessdata = _con_la_clinica(tmp_path, _ARCHIVO)
    assert _correr(destino, tessdata, "--todas") == 0
    texto, hojas = _sellos(destino)
    todas = {str(f["factura"]): f for f in hojas["Todas"]}
    assert todas["150000"]["sello"] == sr.SIN_LEER
    assert todas["150000"]["en el PDF del archivo de la Clínica"] == sr.SIN_LEER
    assert _tabla(texto)["PDF sin leer"][:2] == ["1", "$30.000"]


def test_el_resumen_trae_solo_cifras_y_cuadra_con_el_excel(tmp_path, ocr):
    destino, tessdata = _con_la_clinica(tmp_path, _ARCHIVO)
    assert _correr(destino, tessdata, "--todas", "--demas") == 0
    texto, hojas = _sellos(destino)
    tabla = _tabla(texto)
    assert tabla["sello de Comparta"][:3] == ["1", "$30.000", "1"]
    assert tabla["posible sello"][:3] == ["1", "$51.500", "1"]
    assert tabla["sin sello en el texto"] == ["2", "$2.433.535", "0", "$0"]
    assert tabla["PDF sin leer"] == tabla["sin PDF"] == ["0", "$0", "0", "$0"]
    todas = hojas["Todas"]
    total = sum(f["valor reclamado"] for f in todas)
    assert tabla["total"][:2] == ["4", sr.ls._plata(total)]
    en_juego_81 = sum(f["en juego"] for f in todas if f["¿glosa 8.1?"] == "sí")
    assert tabla["total"][2:] == ["2", sr.ls._plata(en_juego_81)]
    assert "DE LAS 2 CON SELLO O POSIBLE SELLO" in texto
    assert "la fecha del sello, por año: 2019: 1 · 2021: 1" in texto
    assert "en qué PDF: archivo de la Clínica: 2" in texto
    assert "con alerta: fecha anterior a la factura: 0 · la misma fecha de la factura: 1" in texto
    # GC-03: ni números de factura, ni nombres de archivo, ni pacientes.
    for prohibido in ("139632", "150000", "183132", "139700", ".pdf", _PACIENTE, "CONSOLIDADO"):
        assert prohibido not in texto
    assert all(len(x) <= 100 for x in texto.splitlines())


def test_no_escribe_en_la_base(tmp_path, ocr):
    destino, tessdata = _con_la_clinica(tmp_path, _ARCHIVO)
    assert _correr(destino, tessdata, "--todas", "--demas") == 0
    base = destino / "14_BASE_DE_DATOS" / "auditoria.db"
    antes = hashlib.sha256(base.read_bytes()).hexdigest()
    _sellos(destino)
    assert hashlib.sha256(base.read_bytes()).hexdigest() == antes


def test_sin_la_etapa_5_no_sigue(tmp_path, capsys):
    _o1, _o2, destino, _tessdata = _armar(tmp_path, _pdf_de_paginas(_PDF_139632))
    assert sr.main(["--destino", str(destino)]) == 2
    assert "falta la etapa 5" in capsys.readouterr().out
    assert not list((destino / "08_CRUCE_DEMANDA_FACTURAS_SOPORTES").glob(_EXCEL))
