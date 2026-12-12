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
        ("COMPARTA EPS-S RECEPCIÓN DE CUENTAS 15 FEB 2019", dt.date(2019, 2, 15), "RECEPCIÓN"),
        ("COMPARTA FACTURAS RECIBIDAS 15/02/2019", dt.date(2019, 2, 15), "RECIBIDO"),
        ("COMPARTA RECIBIDO FEB 15 2019", dt.date(2019, 2, 15), "RECIBIDO"),
        ("Bucaramanga, febrero 15 de 2019. Comparta: recibido", dt.date(2019, 2, 15), "RECIBIDO"),
        ("COMPARTA RECIBIDO 2019 FEB 15", dt.date(2019, 2, 15), "RECIBIDO"),
        # Lo que se parece al texto clínico, pero es del sello.
        (
            "RECIBIDO EN LA UNIDAD DE CUENTAS MÉDICAS 15/02/2019 COMPARTA",
            dt.date(2019, 2, 15),
            "RECIBIDO",
        ),
        ("COMPARTA RECIBIDO USUARIO: MGOMEZ 15/02/2019", dt.date(2019, 2, 15), "RECIBIDO"),
        ("COMPARTA RECIBIDO EN VENTANILLA 15/02/2019", dt.date(2019, 2, 15), "RECIBIDO"),
        ("COMPARTA EPS-S No. RADICADO 12345 15/02/2019", dt.date(2019, 2, 15), "RADICADO"),
    ],
)
def test_reconoce_el_sello_de_comparta(texto, fecha, palabra):
    s = sr.sello_en(texto)
    assert s is not None
    assert s["nivel"] == sr.SELLO
    assert s["fecha"] == fecha
    assert s["palabra"] == palabra
    assert s["alertas"] == []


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
        # El texto clínico de la atención, aunque la página diga COMPARTA.
        "ENTIDAD: COMPARTA EPS-S PACIENTE RECIBIDO EN URGENCIAS EL 15/02/2019",
        "COMPARTA NOTA: RECIBIDO EN URGENCIAS 15/02/2019",
        "COMPARTA RECIBIDO PACIENTE DE 45 AÑOS 15/02/2019",
        "COMPARTA RECEPCIÓN DE PACIENTES 15/02/2019",
        "COMPARTA LABORATORIO: MUESTRA RECIBIDA 15/02/2019",
        "COMPARTA SE DEJA RECIBIDO EN SALA DE PARTOS 15/02/2019",
    ],
)
def test_el_recibido_del_paciente_no_es_el_sello(texto):
    assert sr.sello_en(texto) is None


@pytest.mark.parametrize(
    "texto",
    [
        "RECIBIDO",  # sin fecha y sin nada del sello de Comparta
        "RECIBIDO 15/02/2030",  # un año fuera del caso
        "RECIBIDO 15/02/2017",
        "RECIBIDO 31/02/2019",  # un día que no existe
        "RECIBIDO 15/13/2019",
        "RECIBIDO " + "X" * 200 + " 15/02/2019",  # lejos de la palabra
        "RECIBIDO NIT 890.208.758-1 TOTAL 51.500.000",  # números que no son fechas
        "COMPARTA 15/02/2019",  # sin palabra de recibido
        # La plantilla de la factura, con «COMPARTA» lejos de la palabra: no es un sello.
        "SENORES COMPARTA EPS-S " + "X" * 60 + " RECIBIDO POR: ________ FECHA: ____",
    ],
)
def test_sin_fecha_valida_cerca_no_hay_sello(texto):
    assert sr.sello_en(texto) is None


@pytest.mark.parametrize(
    "texto, nivel",
    [
        ("COMPARTA RECIBIDO", sr.SELLO),
        ("COMPARTA RECIBIDO 15/02/2030", sr.SELLO),
        ("COMPARTA RECIBIDO 15/02/2017", sr.SELLO),
        ("COMPARTA RECIBIDO 31/02/2019", sr.SELLO),
        ("COMPARTA RECIBIDO 15/13/2019", sr.SELLO),
        ("COMPARTA RECIBIDO " + "X" * 200 + " 15/02/2019", sr.SELLO),
        ("COMPARTA RECIBIDO NIT 890.208.758-1 TOTAL 51.500.000", sr.SELLO),
        ("RADICADO CUENTAS MEDICAS", sr.POSIBLE),
        ("RADICADO: CUENTAS", sr.POSIBLE),
    ],
)
def test_el_sello_sin_fecha_legible_no_toma_una_fecha_que_no_vale(texto, nivel):
    """Con «COMPARTA» pegado a la palabra, o «CUENTAS MÉDICAS» después, es un sello aunque
    su fecha no se lea (versión 2026-12-10.4): queda sin fecha y con su aviso, nunca con una
    fecha imposible, de otro año o lejos de la palabra."""
    s = sr.sello_en(texto)
    assert (s["nivel"], s["fecha"], s["alertas"]) == (nivel, None, [sr.SIN_FECHA])


def test_el_año_de_dos_cifras_es_de_este_siglo():
    assert sr.fechas_en("15-02-20")[0][2] == dt.date(2020, 2, 15)


@pytest.mark.parametrize(
    "texto", ["15 FEB 2019", "15 DE FEBRERO DE 2019", "FEB 15 2019", "FEBRERO 15 DE 2019"]
)
def test_una_fecha_se_lee_una_sola_vez(texto):
    """El mes primero no parte el año: en «15 FEB 2019» no hay también un 20 de febrero."""
    assert [f for _d, _h, f in sr.fechas_en(texto)] == [dt.date(2019, 2, 15)]


def test_el_mes_y_el_año_sin_dia_no_son_una_fecha():
    assert sr.fechas_en("MAYO 2019") == []


def test_la_fecha_con_su_rotulo_no_es_la_del_sello():
    """La de vencimiento queda más cerca de la palabra, pero tiene su rótulo."""
    texto = "COMPARTA RECIBIDO FECHA DE VENCIMIENTO: 01/03/2019 Y MAS TEXTO 15/02/2019"
    assert sr.sello_en(texto)["fecha"] == dt.date(2019, 2, 15)
    for con_rotulo in (
        "COMPARTA FECHA DE EMISION 02/01/2019 RECIBIDO POR ____",
        "COMPARTA RECIBIDO VENCE: 01/03/2019",
        "COMPARTA RECIBIDO FECHA DE ATENCIÓN: 02/01/2019",
        "COMPARTA RECIBIDO FECHA DEL SERVICIO 02/01/2019",
    ):
        # Con «COMPARTA» pegado es un sello sin fecha legible (2026-12-10.4): la fecha con
        # rótulo no se le pone. Sin «COMPARTA», no hay sello.
        assert sr.sello_en(con_rotulo)["fecha"] is None
        assert sr.sello_en(con_rotulo.replace("COMPARTA ", "")) is None


@pytest.mark.parametrize(
    "texto, fecha",
    [
        # El encabezado de impresión del sistema de la Clínica, y el sello después.
        (
            "USUARIO: XXX — FECHA: 05/03/2020 HORA: 10:21 PAGINA: 17 COMPARTA 10 MAR 2020"
            " RADICADO CUENTAS MEDICAS",
            dt.date(2020, 3, 10),
        ),
        ("FECHA: 18/06/2020 HORA 08:00 PAGINA 414 RADICADO CUENTAS MEDICAS", None),
        ("USUARIO: XXX FECHA: 05/03/2020 COMPARTA RADICADO CUENTAS MEDICAS", None),
        # La factura electrónica: «DOCUMENTO GENERADO EL …».
        (
            "DOCUMENTO GENERADO EL 16/04/2021 10:00:01 POR EL PROVEEDOR TECNOLOGICO XXX SAS"
            " CON NIT 900123456 COMPARTA RADICADO CUENTAS MEDICAS",
            None,
        ),
        ("16/04/2021 POR EL PROVEEDOR TECNOLOGICO XXX COMPARTA RADICADO", None),
        # Un sello con sus propios campos FECHA y HORA sí se toma: no es el encabezado.
        ("COMPARTA RADICADO FECHA: 10/03/2020 HORA: 10:30", dt.date(2020, 3, 10)),
    ],
)
def test_la_fecha_que_imprime_el_sistema_no_es_la_del_sello(texto, fecha):
    """El Excel del 10-12 mostró que el detector tomaba la fecha del encabezado de impresión
    o la de la factura electrónica, no la del sello (versión 2026-12-10.4)."""
    s = sr.sello_en(texto)
    assert s["fecha"] == fecha
    assert (sr.SIN_FECHA in s["alertas"]) == (fecha is None)


def test_el_ano_del_fechador_que_el_ocr_lee_con_un_7():
    """El fechador pone «10 MAR 2020», y el OCR lee muchas veces «2070» (versión
    2026-12-10.4). Solo en la forma con el mes en letras: «10/03/2070» no se arregla."""
    assert [f for _d, _h, f in sr.fechas_en("10 MAR 2070")] == [dt.date(2020, 3, 10)]
    assert [f for _d, _h, f in sr.fechas_en("13 DE MAYO DE 2071")] == [dt.date(2021, 5, 13)]
    assert [f for _d, _h, f in sr.fechas_en("MAR 10 2070")] == [dt.date(2020, 3, 10)]
    assert sr.fechas_en("10/03/2070") == []
    assert sr.fechas_en("10 MAR 2080") == []
    assert sr.fechas_en("10 MAR 70") == [], "dos cifras: no se adivina"
    s = sr.sello_en("COMPARTA 10 MAR 2070 RADICADO CUENTAS MEDICAS")
    assert (s["nivel"], s["fecha"]) == (sr.SELLO, dt.date(2020, 3, 10))


@pytest.mark.parametrize(
    "texto",
    ["COMPARTA RECIBIDO OFICINA DE ATENCIÓN 15/02/2019", "COMPARTA SERVICIO 15/02/2019 RECIBIDO"],
)
def test_atencion_y_servicio_sin_fecha_delante_no_son_rotulo(texto):
    """Pueden ser parte del sello: solo «FECHA DE ATENCIÓN» y «FECHA DEL SERVICIO» son rótulo."""
    assert sr.sello_en(texto)["fecha"] == dt.date(2019, 2, 15)


@pytest.mark.parametrize(
    "texto, fecha",
    [
        ("15/O2/2O19", dt.date(2019, 2, 15)),  # la O por el cero
        ("1I/02/20I9", dt.date(2019, 2, 11)),  # la I por el uno
        ("2O19-O2-15", dt.date(2019, 2, 15)),
        ("15OCT2019", dt.date(2019, 10, 15)),  # la O de OCT no se toca
    ],
)
def test_la_o_y_la_i_del_ocr_dentro_de_una_fecha(texto, fecha):
    assert [f for _d, _h, f in sr.fechas_en(texto)] == [fecha]


def test_la_fecha_es_la_mas_cercana_a_la_palabra():
    """Ninguna de estas fechas tiene rótulo: gana la más cercana, antes o después."""
    s = sr.sello_en("15/01/2019 Y ALGO MAS DE TEXTO RECIBIDO 15/02/2019 COMPARTA")
    assert s["fecha"] == dt.date(2019, 2, 15)
    s = sr.sello_en("01/01/2019 " + "Z" * 60 + " COMPARTA 14/02/2019 RECIBIDO Y LUEGO 01/03/2019")
    assert s["fecha"] == dt.date(2019, 2, 14)


def test_no_radicado_queda_como_posible_y_con_su_aviso():
    s = sr.sello_en("COMPARTA EPS-S NO RADICADO 15/02/2019 FALTAN SOPORTES")
    assert s["nivel"] == sr.POSIBLE
    assert s["alertas"] == [sr.CON_NO]


def test_la_devolucion_cerca_se_avisa():
    s = sr.sello_en("COMPARTA EPS-S DEVOLUCIÓN RADICADO 15/02/2019")
    assert s["nivel"] == sr.SELLO, "el sello sigue: el aviso es para revisarlo"
    assert s["alertas"] == [sr.DEVOLUCION]


def test_el_que_trae_fecha_gana_al_sin_fecha():
    """En la misma página, entre páginas y entre los dos lugares (versión 2026-12-10.4)."""
    sin, con = "COMPARTA RADICADO CUENTAS MEDICAS", "COMPARTA RECIBIDO 15/02/2019"
    assert sr.sello_en(sin + " " + "Z" * 200 + " " + con)["fecha"] == dt.date(2019, 2, 15)
    folios = {1: [_pagina(1, sin), _pagina(2, con)]}
    r = sr.sello_de_los_pdf([1], folios, {1})
    assert (r["pagina"], r["fecha"]) == (2, dt.date(2019, 2, 15))
    acreencia = sr.sello_de_los_pdf([1], {1: [_pagina(1, sin)]}, {1})
    clinica = sr.sello_de_los_pdf([2], {2: [_pagina(1, con)]}, {2})
    assert sr.resultado_de_factura(acreencia, clinica)[1] == sr.CLINICA
    assert sr.resultado_de_factura(clinica, acreencia)[1] == sr.ACREENCIA
    # El de Comparta sin fecha sigue ganándole al posible con fecha.
    posible = sr.sello_de_los_pdf([3], {3: [_pagina(1, "RECIBIDO 15/02/2019")]}, {3})
    assert sr.resultado_de_factura(posible, acreencia) == (acreencia, sr.CLINICA)
    assert sr._en(acreencia) == "SELLO DE COMPARTA (pág. 1, sin fecha legible)"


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
    assert r["alertas"] == []


def test_el_sello_en_una_pagina_de_la_atencion_se_avisa():
    folios = {1: [_pagina(4, "COMPARTA RECIBIDO 15/02/2019", "historia clínica")]}
    r = sr.sello_de_los_pdf([1], folios, {1})
    assert r["resultado"] == sr.SELLO
    assert r["alertas"] == [sr.DE_LA_ATENCION]
    assert (
        sr.sello_de_los_pdf([1], {1: [_pagina(1, "COMPARTA RECIBIDO 15/02/2019")]}, {1})["alertas"]
        == []
    ), "en la factura no hay aviso"


def test_los_lugares_de_los_dos_sitios_se_juntan_sin_pisarse():
    acreencia = {("1", 7): ["origen 2: A.zip → a.pdf"]}
    clinica = {("1", 7): ["origen 4: C.zip → 1.pdf", "origen 2: A.zip → a.pdf"], ("2", 8): ["x"]}
    juntos = sr.juntar_lugares(acreencia, clinica)
    assert juntos == {
        ("1", 7): ["origen 2: A.zip → a.pdf", "origen 4: C.zip → 1.pdf"],
        ("2", 8): ["x"],
    }
    assert acreencia == {("1", 7): ["origen 2: A.zip → a.pdf"]}, "no cambia lo que recibe"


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


def test_la_columna_de_alerta_junta_todos_los_avisos_y_el_resumen_los_cuenta():
    """El sello está en una historia clínica, con «NO» antes, y su fecha es la de la
    factura: los tres avisos van juntos en la columna, y el resumen cuenta cada uno."""
    facturas = [_factura("111111", "15/02/2019", 1000)]
    folios = {1: [_pagina(2, "COMPARTA NO RADICADO 15/02/2019", "historia clínica")]}
    filas = sr.armar_filas(facturas, None, None, {"111111": [1]}, {}, {}, folios, {1})
    fila = dict(zip(sr.TITULOS, filas[0]["valores"]))
    assert fila["sello"] == sr.POSIBLE
    assert fila["alerta"] == "; ".join([sr.CON_NO, sr.DE_LA_ATENCION, sr.LA_MISMA])
    resumen = sr.armar_resumen(filas, None)
    renglon = _renglon(resumen, "con alerta")
    assert renglon == (
        "con alerta: fecha anterior a la factura: 0 · la misma fecha de la factura: 1 ·"
        " «NO» antes de la palabra: 1 · devolución o rechazo cerca: 0 · en una página de la"
        " atención: 1 · sin fecha legible: 0"
    )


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


def _sellos(destino: Path, *mas: str) -> tuple[str, dict[str, list[dict]]]:
    """Corre la herramienta y devuelve (el resumen para el chat, las hojas del Excel)."""
    assert sr.main(["--destino", str(destino), *mas]) == 0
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


def _renglon(texto: str, titulo: str) -> str:
    """Un renglón del resumen con sus continuaciones (los que la pantalla partió), unido."""
    lineas = texto.splitlines()
    i = next(n for n, x in enumerate(lineas) if x.startswith(f"  {titulo}:"))
    partes = [lineas[i].strip()]
    for x in lineas[i + 1 :]:
        if not x.startswith("    "):
            break
        partes.append(x.strip())
    return " ".join(partes)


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
    assert s["en el PDF del archivo de la Clínica"] == f"{sr.SELLO} (pág. 2, 10/05/2021)"
    assert s["alerta"] is None, "el sello es posterior a la factura (5/05/2021)"
    p = todas["139632"]
    assert p["sello"] == sr.POSIBLE
    assert (p["en qué PDF"], p["página"], p["qué es esa página (preliminar)"]) == (
        sr.CLINICA,
        1,
        "factura",
    )
    assert p["alerta"] == sr.LA_MISMA
    assert p["en el PDF del archivo de la Clínica"] == f"{sr.POSIBLE} (pág. 1, 02/01/2019)"
    assert p["en el PDF de la acreencia"] == sr.SIN_SELLO
    for n in ("139700", "CGU-183132"):
        assert todas[n]["sello"] == sr.SIN_SELLO
        assert todas[n]["en el PDF del archivo de la Clínica"] == sr.SIN_PDF
        assert todas[n]["dónde está ese PDF"] is None
    assert [str(f["factura"]) for f in hojas["Con_sello"]] == ["150000"]
    assert [str(f["factura"]) for f in hojas["Posible_sello"]] == ["139632"]
    # Sin el libro de conciliación no hay cruce: sus columnas van vacías y no hay lotes.
    assert all(f["radicación según el ESCANER"] is None for f in hojas["Todas"])
    assert "Por_lote_del_escaner" not in hojas
    assert "EL CRUCE CON LA HOJA ESCANER" not in _texto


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
    assert _renglon(texto, "con alerta") == (
        "con alerta: fecha anterior a la factura: 0 · la misma fecha de la factura: 1 ·"
        " «NO» antes de la palabra: 0 · devolución o rechazo cerca: 0 · en una página de la"
        " atención: 0 · sin fecha legible: 0"
    )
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


# ═══════════════════════════════════════════════════════════════════════
#  El cruce con la hoja ESCANER del libro de conciliación (versión 2026-12-10.2)
# ═══════════════════════════════════════════════════════════════════════

_NO_DEBE_SALIR = "PACIENTE DE PRUEBA QUE NO DEBE SALIR"


def _libro(ruta: Path, renglones: list[tuple], hoja: str = "ESCANER ", titulos=None) -> Path:
    """Un libro de conciliación inventado, con la hoja ESCANER como la de la Clínica (con
    el espacio al final del nombre y la columna del paciente)."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = hoja
    ws.append(
        titulos
        or [
            "NRO FACTURA",
            "USUARIO",
            "VALOR",
            "FECHA EMISION",
            "FECHA RADICACION",
            "ANEXOS",
            "OBSERVACION",
        ]
    )
    for numero, radicacion, observacion in renglones:
        ws.append(
            [numero, _NO_DEBE_SALIR, 1000, dt.datetime(2019, 1, 1), radicacion, "NO", observacion]
        )
    wb.save(ruta)
    return ruta


@pytest.mark.parametrize(
    "valor, numero",
    [
        (183478, "183478"),
        (183478.0, "183478"),
        ("CGU183478", "183478"),
        (" cgu-0183478 ", "183478"),
        ("183478", "183478"),
        ("1}2149", None),  # no se adivina el número
        (183478.5, None),
        (True, None),
        (None, None),
    ],
)
def test_el_numero_de_la_hoja_escaner(valor, numero):
    assert sr._numero_del_escaner(valor) == numero


@pytest.mark.parametrize(
    "valor, fecha, estado, crudo",
    [
        (dt.datetime(2020, 1, 22, 0, 0), dt.date(2020, 1, 22), "con fecha", ""),
        (dt.date(2020, 1, 22), dt.date(2020, 1, 22), "con fecha", ""),
        ("22/01/2020", dt.date(2020, 1, 22), "con fecha", ""),
        ("NO REPORTA", None, sr.NO_REPORTA, "NO REPORTA"),
        (" no reporta ", None, sr.NO_REPORTA, "no reporta"),
        ("10-03-202", None, sr.MAL_ESCRITA, "10-03-202"),
        ("11/0/2019", None, sr.MAL_ESCRITA, "11/0/2019"),
        (None, None, sr.EN_BLANCO, ""),
        ("  ", None, sr.EN_BLANCO, ""),
    ],
)
def test_la_fecha_de_radicacion_de_la_hoja_escaner(valor, fecha, estado, crudo):
    assert sr._fecha_del_escaner(valor) == (fecha, estado, crudo)


def test_el_cruce_de_una_factura():
    d = dt.date
    con = [(d(2020, 1, 22), "con fecha", "", "")]
    assert sr.cruce_con_el_escaner(d(2020, 1, 22), con)["estado"] == sr.COINCIDE
    c = sr.cruce_con_el_escaner(d(2020, 1, 24), con)
    assert (c["estado"], c["dias"], sr._coincide(c)) == (
        sr.OTRA_FECHA,
        2,
        "no: el sello es 2 días después",
    )
    c = sr.cruce_con_el_escaner(d(2020, 1, 21), con)
    assert sr._coincide(c) == "no: el sello es 1 día antes"
    c = sr.cruce_con_el_escaner(None, con)
    assert (c["estado"], c["texto"], sr._coincide(c)) == (sr.SOLO_ESCANER, "22/01/2020", "")
    sin = [
        (None, sr.NO_REPORTA, "NO REPORTA", ""),
        (None, sr.MAL_ESCRITA, "10-03-202", "DEVOLUCION"),
    ]
    c = sr.cruce_con_el_escaner(d(2020, 1, 22), sin)
    assert (c["estado"], c["texto"], c["observacion"]) == (
        sr.SIN_FECHA_ESC,
        "NO REPORTA · mal escrita: 10-03-202",
        "DEVOLUCION",
    )
    c = sr.cruce_con_el_escaner(d(2020, 1, 22), [])
    assert (c["estado"], c["texto"]) == (sr.NO_ESTA, sr.NO_ESTA)
    # Con dos renglones del mismo número vale la fecha más cercana al sello.
    dos = [(d(2020, 1, 22), "con fecha", "", ""), (d(2020, 3, 10), "con fecha", "", "")]
    c = sr.cruce_con_el_escaner(d(2020, 3, 10), dos)
    assert (c["estado"], c["texto"]) == (sr.COINCIDE, "22/01/2020 · 10/03/2020")
    assert sr.cruce_con_el_escaner(d(2020, 3, 8), dos)["dias"] == -2
    assert sr.cruce_con_el_escaner(d(2020, 1, 23), dos)["dias"] == 1, "la más cercana, no la menor"


def test_leer_la_hoja_escaner_sin_tocar_la_del_paciente(tmp_path):
    ruta = _libro(
        tmp_path / "libro.xlsx",
        [
            (150000, dt.datetime(2021, 5, 10), None),
            ("CGU183132", "NO REPORTA", None),
            (150000, dt.datetime(2021, 5, 13), "DEVOLUCION"),
            ("1}2149", dt.datetime(2021, 5, 10), None),
        ],
    )
    e = sr.leer_escaner(ruta)
    assert set(e) == {"150000", "183132"}, "el número que no se entiende no se toma"
    assert e["150000"] == [
        (dt.date(2021, 5, 10), "con fecha", "", ""),
        (dt.date(2021, 5, 13), "con fecha", "", "DEVOLUCION"),
    ]
    assert e["183132"] == [(None, sr.NO_REPORTA, "NO REPORTA", "")]
    assert _NO_DEBE_SALIR not in repr(e)


def test_un_libro_que_no_sirve_se_dice(tmp_path):
    sin_hoja = _libro(tmp_path / "a.xlsx", [(1, None, None)], hoja="ACREENCIA")
    assert "no tiene la hoja ESCANER" in sr.leer_escaner(sin_hoja)
    sin_columna = _libro(tmp_path / "b.xlsx", [], titulos=["NRO FACTURA", "VALOR"])
    assert "no tiene las columnas" in sr.leer_escaner(sin_columna)
    no_es_excel = tmp_path / "c.xlsx"
    no_es_excel.write_text("esto no es un libro de Excel", encoding="utf-8")
    assert "no se pudo abrir" in sr.leer_escaner(no_es_excel)


@pytest.mark.parametrize(
    "ruta, aviso",
    [
        ("", "no se encontró el libro de conciliación: dé su ruta con --conciliacion"),
        ("  ", "no se encontró el libro de conciliación: dé su ruta con --conciliacion"),
        ("no_existe.xlsx", "no existe el libro de conciliación: no_existe.xlsx"),
    ],
)
def test_sin_el_libro_no_sigue(tmp_path, ruta, aviso, capsys):
    """Con la búsqueda del PC vacía llega «» y se dice que no se encontró, no un error."""
    assert sr.main(["--destino", str(tmp_path), "--conciliacion", ruta]) == 2
    assert f"[NO SE PUEDE SEGUIR] {aviso}" in capsys.readouterr().out


def _con_el_libro(tmp_path: Path) -> tuple[str, dict[str, list[dict]]]:
    """El caso de la Clínica, leído con --todas y --demas, cruzado con un libro inventado:
    - 150000: el sello del 10/05/2021 y el escáner dice lo mismo (coincide);
    - 139632: el posible sello del 02/01/2019 y el escáner dice 15/01/2019, con DEVOLUCION;
    - CGU-183132: el escáner dice NO REPORTA, con DEVOLUCION;
    - 139700: no está en el escáner. Un número de más (999999) y uno que no se entiende
      no cambian nada."""
    destino, tessdata = _con_la_clinica(tmp_path, _ARCHIVO)
    assert _correr(destino, tessdata, "--todas", "--demas") == 0
    libro = _libro(
        tmp_path / "CONCILIACION_GUANE.xlsx",
        [
            (150000, dt.datetime(2021, 5, 10), None),
            (139632, dt.datetime(2019, 1, 15), "DEVOLUCION"),
            ("CGU183132", "NO REPORTA", "DEVOLUCION"),
            (999999, dt.datetime(2020, 1, 22), None),
            ("1}2149", dt.datetime(2020, 1, 22), None),
        ],
    )
    return _sellos(destino, "--conciliacion", str(libro))


def test_el_cruce_con_el_escaner_en_el_excel(tmp_path, ocr):
    _texto, hojas = _con_el_libro(tmp_path)
    todas = {str(f["factura"]): f for f in hojas["Todas"]}
    assert todas["150000"]["radicación según el ESCANER"] == "10/05/2021"
    assert todas["150000"]["¿el sello coincide con el ESCANER?"] == "sí"
    p = todas["139632"]
    assert p["radicación según el ESCANER"] == "15/01/2019"
    assert p["¿el sello coincide con el ESCANER?"] == "no: el sello es 13 días antes"
    assert p["observación del ESCANER"] == "DEVOLUCION"
    assert todas["CGU-183132"]["radicación según el ESCANER"] == sr.NO_REPORTA
    assert todas["CGU-183132"]["¿el sello coincide con el ESCANER?"] is None
    assert todas["139700"]["radicación según el ESCANER"] == sr.NO_ESTA
    lotes = [
        (f["fecha de radicación (ESCANER)"], f["facturas reclamadas"])
        for f in hojas["Por_lote_del_escaner"]
    ]
    assert lotes == [("15/01/2019", 1), ("10/05/2021", 1)], "solo las reclamadas, por fecha"
    lote = hojas["Por_lote_del_escaner"][1]
    assert lote["con sello o posible que coincide"] == 1
    assert lote["valor reclamado"] == 30000


def test_el_cruce_con_el_escaner_en_el_resumen(tmp_path, ocr):
    texto, hojas = _con_el_libro(tmp_path)
    lineas = texto.splitlines()
    i = lineas.index("EL CRUCE CON LA HOJA ESCANER (la fecha de radicación que anotó la Clínica)")
    tabla = {}
    for x in lineas[i + 2 : i + 8]:
        nombre = x[2:].split("  ")[0].strip()
        tabla[nombre] = x[2 + len(nombre) :].split()
    assert tabla["sello de Comparta"] == ["1", "1", "1", "0", "0", "0", "0"]
    assert tabla["posible sello"] == ["1", "1", "0", "1", "0", "0", "0"]
    assert tabla["sin sello en el texto"] == ["2", "0", "-", "-", "-", "1", "1"]
    assert tabla["total"] == ["4", "2", "1", "1", "0", "1", "1"]
    assert _renglon(texto, "de los sellos con otra fecha") == (
        "de los sellos con otra fecha: a 3 días o menos: 0 · en la fecha de otro lote: 0 · el resto: 1"
    )
    assert _renglon(texto, "con «DEVOLUCION» en la observación del escáner") == (
        "con «DEVOLUCION» en la observación del escáner: facturas: 2 · de ellas con sello o posible: 1"
    )
    assert (
        "LOS LOTES DEL ESCÁNER: 2 FECHAS DE RADICACIÓN (en 1 hay al menos un sello que coincide)"
        in texto
    )
    j = next(n for n, x in enumerate(lineas) if x.startswith("LOS LOTES DEL ESCÁNER"))
    assert lineas[j + 2].split() == [
        "15/01/2019",
        "1",
        "0",
        "1",
        "0",
        "0",
        "$51.500",
        "1",
        "$51.500",
    ]
    assert lineas[j + 3].split() == [
        "10/05/2021",
        "1",
        "1",
        "0",
        "0",
        "0",
        "$30.000",
        "1",
        "$30.000",
    ]
    assert "La fecha del escáner la anotó la Clínica" in texto
    k = next(n for n, x in enumerate(lineas) if x.startswith("LA FECHA DE SELLO QUE MÁS SE REPITE"))
    assert lineas[k + 2].split() == ["15/01/2019", "1", "1", "02/01/2019", "1", "-13"]
    assert lineas[k + 3].split() == ["10/05/2021", "1", "1", "10/05/2021", "1", "+0"]
    # GC-03: ni el paciente del libro, ni números de factura, ni nombres de archivo.
    for prohibido in (_NO_DEBE_SALIR, "139632", "150000", "183132", "CONCILIACION_GUANE", ".xlsx"):
        assert prohibido not in texto
    assert all(len(x) <= 100 for x in lineas)
    assert _NO_DEBE_SALIR not in repr(hojas)


def test_los_lotes_y_los_sellos_con_otra_fecha():
    """Cinco facturas, con la del lote del 10/03/2020 primero en la lista:
    - A: sello dos días después del lote (cerca);
    - B: sello en la fecha de otro lote (el de C);
    - C: sello que coincide con su lote;
    - D: sello lejos de todo (el resto);
    - E: sin sello, con DEVOLUCION en el escáner."""
    sellos = {
        "A": "COMPARTA RECIBIDO 24/01/2020",
        "B": "COMPARTA RECIBIDO 10/03/2020",
        "C": "COMPARTA RECIBIDO 10/03/2020",
        "D": "COMPARTA RECIBIDO 01/06/2020",
        "E": "NADA",
    }
    orden = ["C", "A", "B", "D", "E"]
    numeros = {k: str(100000 + i) for i, k in enumerate(orden)}
    facturas = [_factura(numeros[k], "2/01/2020", 1000) for k in orden]
    folios = {i: [_pagina(1, sellos[k])] for i, k in enumerate(orden, 1)}
    de_la_acreencia = {numeros[k]: [i] for i, k in enumerate(orden, 1)}
    escaner = {
        numeros[k]: [
            (
                dt.date(2020, 3, 10) if k == "C" else dt.date(2020, 1, 22),
                "con fecha",
                "",
                "DEVOLUCION" if k == "E" else "",
            )
        ]
        for k in orden
    }
    filas = sr.armar_filas(
        facturas, None, None, de_la_acreencia, {}, {}, folios, set(folios), escaner
    )
    resumen = sr.armar_resumen(filas, None)
    assert _renglon(resumen, "de los sellos con otra fecha") == (
        "de los sellos con otra fecha: a 3 días o menos: 1 · en la fecha de otro lote: 1 · el resto: 1"
    )
    assert _renglon(resumen, "con «DEVOLUCION» en la observación del escáner") == (
        "con «DEVOLUCION» en la observación del escáner: facturas: 1 · de ellas con sello o posible: 0"
    )
    lotes = sr.lotes_del_escaner(filas)
    assert [lo[:6] for lo in lotes] == [
        ["22/01/2020", 4, 0, 3, 0, 1],
        ["10/03/2020", 1, 1, 0, 0, 0],
    ]
    assert [lo[6] for lo in lotes] == [4000, 1000]
    # El diagnóstico (2026-12-10.3): A +2, B +48, C 0 y D +131 días frente al escáner, y
    # +22, +68, +68 y +151 frente a la factura (del 2/01/2020).
    assert _renglon(resumen, "el sello frente al escáner") == (
        "el sello frente al escáner: más de un año antes: 0 · 1 a 12 meses antes: 0 · 8 a 30"
        " días antes: 0 · 1 a 7 días antes: 0 · el mismo día: 1 · 1 a 7 días después: 1 · 8 a"
        " 30 días después: 0 · 1 a 12 meses después: 2 · más de un año después: 0"
    )
    assert _renglon(resumen, "el sello frente a la factura") == (
        "el sello frente a la factura: más de un año antes: 0 · 1 a 12 meses antes: 0 · 8 a 30"
        " días antes: 0 · 1 a 7 días antes: 0 · el mismo día: 0 · 1 a 7 días después: 0 · 8 a"
        " 30 días después: 1 · 1 a 12 meses después: 3 · más de un año después: 0"
    )
    lineas = resumen.splitlines()
    j = next(n for n, x in enumerate(lineas) if x.startswith("LA FECHA DE SELLO QUE MÁS SE REPITE"))
    # En el lote del 22/01/2020 las tres fechas empatan: gana la primera, la del 24/01.
    assert lineas[j + 2].split() == ["22/01/2020", "3", "3", "24/01/2020", "1", "+2"]
    assert lineas[j + 3].split() == ["10/03/2020", "1", "1", "10/03/2020", "1", "+0"]


# ═══════════════════════════════════════════════════════════════════════
#  El diagnóstico de las fechas (versión 2026-12-10.3)
# ═══════════════════════════════════════════════════════════════════════


@pytest.mark.parametrize(
    "dias, nombre",
    [
        (-400, "más de un año antes"),
        (-366, "más de un año antes"),
        (-365, "1 a 12 meses antes"),
        (-31, "1 a 12 meses antes"),
        (-30, "8 a 30 días antes"),
        (-8, "8 a 30 días antes"),
        (-7, "1 a 7 días antes"),
        (-1, "1 a 7 días antes"),
        (0, "el mismo día"),
        (1, "1 a 7 días después"),
        (7, "1 a 7 días después"),
        (8, "8 a 30 días después"),
        (30, "8 a 30 días después"),
        (31, "1 a 12 meses después"),
        (365, "1 a 12 meses después"),
        (366, "más de un año después"),
    ],
)
def test_los_tramos_de_dias(dias, nombre):
    assert sr.tramo(dias) == nombre


@pytest.mark.parametrize(
    "texto, cuantas, del_final, forma",
    [
        ("PACIENTE: JUAN PEREZ GOMEZ FECHA: ", 6, True, "PACIENTE : … FECHA :"),
        ("Radicado No. 12345 del ", 4, True, "NO . # DEL"),
        ("RADICADO No. 12345 del 15/02/2019", 3, False, "RADICADO NO ."),
        ("C0MPARTA", 6, True, "… # …"),
        ("", 6, True, ""),
    ],
)
def test_la_forma_sin_nombres(texto, cuantas, del_final, forma):
    assert sr.forma_sin_nombres(texto, cuantas, del_final) == forma


def test_lo_que_rodea_al_sello_sale_sin_nombres():
    """Un nombre justo antes de la fecha y justo después de la palabra no sale en el resumen."""
    facturas = [_factura("111111", "1/02/2019", 1000)]
    folios = {1: [_pagina(1, "COMPARTA RECIBIDO MARIA FERNANDA OSORIO 15/02/2019")]}
    filas = sr.armar_filas(facturas, None, None, {"111111": [1]}, {}, {}, folios, {1})
    resumen = sr.armar_resumen(filas, None)
    assert "MARIA" not in resumen and "OSORIO" not in resumen and "FERNANDA" not in resumen
    lineas = resumen.splitlines()
    i = next(n for n, x in enumerate(lineas) if x.startswith("  justo antes de la fecha"))
    assert lineas[i + 1].split() == ["COMPARTA", "RECIBIDO", "…", "1"]
    i = next(n for n, x in enumerate(lineas) if x.startswith("  justo después de la palabra"))
    assert lineas[i + 1].split() == ["…", "#", "/", "#", "/", "#", "1"]


def test_el_sello_sin_fecha_en_el_cruce_los_lotes_y_el_resumen():
    """Una factura con el sello de Comparta sin fecha legible (versión 2026-12-10.4): no es
    «sin sello», no cuenta como «otra fecha» y no entra en la fecha más repetida."""
    facturas = [
        _factura("100001", "2/01/2020", 1000),
        _factura("100002", "2/01/2020", 2000),
    ]
    folios = {
        1: [_pagina(1, "DOCUMENTO GENERADO EL 05/03/2020 COMPARTA RADICADO CUENTAS MEDICAS")],
        2: [_pagina(1, "COMPARTA 10 MAR 2070 RADICADO CUENTAS MEDICAS")],
    }
    escaner = {
        "100001": [(dt.date(2020, 3, 10), "con fecha", "", "DEVOLUCION")],
        "100002": [(dt.date(2020, 3, 10), "con fecha", "", "")],
    }
    filas = sr.armar_filas(
        facturas, None, None, {"100001": [1], "100002": [2]}, {}, {}, folios, {1, 2}, escaner
    )
    sin, con = (dict(zip(sr.TITULOS, f["valores"])) for f in filas)
    assert (sin["sello"], sin["fecha del sello"]) == (sr.SELLO, "no se lee")
    assert sin["¿el sello coincide con el ESCANER?"] == "no se sabe: la fecha del sello no se lee"
    assert sin["alerta"] == sr.SIN_FECHA
    assert filas[0]["cruce"]["estado"] == sr.SELLO_SIN_FECHA
    assert (con["fecha del sello"], con["¿el sello coincide con el ESCANER?"]) == (
        "10/03/2020",
        "sí",
    )
    assert sr.lotes_del_escaner(filas) == [["10/03/2020", 2, 1, 0, 1, 0, 3000, 0, 0]]
    resumen = sr.armar_resumen(filas, None)
    assert _renglon(resumen, "la fecha del sello, por año") == (
        "la fecha del sello, por año: 2020: 1 · sin fecha legible: 1"
    )
    assert _renglon(resumen, "con «DEVOLUCION» en la observación del escáner") == (
        "con «DEVOLUCION» en la observación del escáner: facturas: 1 · de ellas con sello o posible: 1"
    )
    lineas = resumen.splitlines()
    i = lineas.index("EL CRUCE CON LA HOJA ESCANER (la fecha de radicación que anotó la Clínica)")
    assert lineas[i + 2].split()[-7:] == ["2", "2", "1", "0", "1", "0", "0"]
    k = next(n for n, x in enumerate(lineas) if x.startswith("LA FECHA DE SELLO QUE MÁS SE REPITE"))
    assert lineas[k + 2].split() == ["10/03/2020", "1", "1", "10/03/2020", "1", "+0"]
    assert "«ilegible»: hay sello, pero su fecha no se lee." in " ".join(resumen.split())
    # Lo de antes de la fecha sale solo de los sellos que la traen: el sin fecha no suma «(nada)».
    assert "(nada)" not in resumen
    assert all(len(x) <= 100 for x in lineas)
