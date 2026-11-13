"""Los avisos de la importación de recepción dicen la fila real del Excel.

LO QUE PASABA. El export del DGH trae una fila de título («ENTREGA GLOSA
INICIAL») encima de los encabezados, y a veces más filas de formato. La
importación busca el encabezado donde esté, pero contaba los datos como si
empezaran siempre en la fila 2. Con el título arriba, la primera glosa (fila 3
del Excel) salía en los avisos como «fila 2»: el auditor iba al archivo a la
fila que le decía el motor y encontraba otra glosa. Lo dejó anotado la nota del
24-10 («Visto de paso, sin tocar»).

LO QUE QUEDA. La cuenta empieza en la fila que sigue al encabezado, en las dos
clases de hoja (recepción y conceptos) y en todo lo que nombra una fila: el
aviso del valor, las fechas malas, las filas omitidas, las repetidas y los
conceptos sin glosa. Sin título arriba, la primera glosa sigue siendo la fila 2.
"""

from __future__ import annotations

import pytest
from openpyxl import Workbook

from app.services.recepcion_service import RecepcionService
from tests.test_services.test_recepcion_service import (
    _bytes_wb,
    _hoja_conceptos,
    _hoja_inicial,
)


@pytest.fixture
def db():
    """Base SQLite en memoria con todas las tablas, como la de las pruebas de recepción."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from app.database import Base

    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    sesion = sessionmaker(bind=engine)()
    try:
        yield sesion
    finally:
        sesion.close()


ENCABEZADOS = [
    "GESTOR",
    "FECHA DE ENTREGA",
    "FECHA RADICACION",
    "FECHA DOCUMENTO DGH",
    "FECHA RECEPCION",
    "ENTIDAD",
    "FACTURA",
    "CONSECUTIVO DGH",
    "VALOR GLOSA",
    "VENCE",
    "DEVOLUCION S/N",
    "DIAS RADICACION VS RECEPCION",
    "RADICADO",
    "REFERENCIA",
    "OBSERVACION TECNICO",
    "TECNICO QUE RECEPCIONO",
    "TIPO GLOSA",
    "PROFESIONAL(MEDICO)",
]


def _fila(factura: str, consecutivo: str, valor, vence="05/05/2026", recepcion="15/04/2026"):
    return [
        "GESTOR DE PRUEBA",
        "21/04/2026",
        "01/04/2026",
        "15/04/2026",
        recepcion,
        "U220181 - FAMISANAR EPS SUBSIDIADO",
        factura,
        consecutivo,
        valor,
        vence,
        "N",
        8,
        "",
        "",
        "",
        "TECNICO DE PRUEBA",
        "Administrativo",
        "",
    ]


def _libro_con_titulo(filas) -> bytes:
    """Como el export del DGH: fila 1 el título, fila 2 los encabezados."""
    wb = Workbook()
    ws = wb.active
    ws.title = "INICIAL"
    _hoja_inicial(ws, filas)
    return _bytes_wb(wb)


def _aviso_de(resumen, factura: str) -> str:
    hallados = [e for e in resumen.errores if f"(factura {factura})" in e]
    assert len(hallados) == 1, resumen.errores
    return hallados[0]


def test_con_titulo_arriba_el_aviso_del_valor_dice_la_fila_del_excel(db):
    contenido = _libro_con_titulo(
        [
            _fila("HUS0000700001", "300001", 125000),  # fila 3 del Excel
            _fila("HUS0000700002", "300002", 0),  # fila 4 del Excel
        ]
    )
    r = RecepcionService(db).procesar_excel(contenido)
    assert r.creadas == 2
    aviso = _aviso_de(r, "HUS0000700002")
    assert "fila 4 (factura HUS0000700002)" in aviso
    assert "fila 3 (factura" not in aviso


def test_la_fecha_mala_dice_la_fila_del_excel(db):
    contenido = _libro_con_titulo(
        [
            _fila("HUS0000700011", "300011", 90000),  # fila 3
            _fila("HUS0000700012", "300012", 90000, vence="no es fecha"),  # fila 4
        ]
    )
    r = RecepcionService(db).procesar_excel(contenido)
    assert "Fila 4: fechas VENCE/RECEPCION inválidas" in r.errores
    assert "Fila 3: fechas VENCE/RECEPCION inválidas" not in r.errores


def test_la_fila_sin_factura_dice_la_fila_del_excel(db):
    contenido = _libro_con_titulo(
        [
            _fila("HUS0000700021", "300021", 50000),  # fila 3
            _fila("", "300022", 50000),  # fila 4, sin factura
        ]
    )
    r = RecepcionService(db).procesar_excel(contenido)
    assert r.filas_omitidas == 1
    assert r.filas_omitidas_detalle == [{"fila": 4, "motivo": "sin FACTURA"}]


def test_la_repetida_dice_la_fila_del_excel(db):
    contenido = _libro_con_titulo([_fila("HUS0000700031", "300031", 70000)])  # fila 3
    RecepcionService(db).procesar_excel(contenido)
    r = RecepcionService(db).procesar_excel(contenido)
    assert r.duplicadas == 1
    assert r.duplicadas_detalle[0]["fila"] == 3


def test_con_varias_filas_de_titulo_cuenta_desde_el_encabezado(db):
    wb = Workbook()
    ws = wb.active
    ws.title = "INICIAL"
    ws.append(["ENTREGA GLOSA INICIAL"])
    ws.append(["Generado por el DGH el 13/11/2026"])
    ws.append([])
    ws.append(ENCABEZADOS)  # fila 4
    ws.append(_fila("HUS0000700041", "300041", 0))  # fila 5
    r = RecepcionService(db).procesar_excel(_bytes_wb(wb))
    assert r.creadas == 1
    assert "fila 5 (factura HUS0000700041)" in _aviso_de(r, "HUS0000700041")


def test_sin_titulo_la_primera_glosa_sigue_en_la_fila_2(db):
    wb = Workbook()
    ws = wb.active
    ws.title = "INICIAL"
    ws.append(ENCABEZADOS)  # fila 1
    ws.append(_fila("HUS0000700051", "300051", 0))  # fila 2
    r = RecepcionService(db).procesar_excel(_bytes_wb(wb))
    assert r.creadas == 1
    assert "fila 2 (factura HUS0000700051)" in _aviso_de(r, "HUS0000700051")


def _concepto_huerfano(factura: str) -> list:
    return [
        "Glosa_Inicial",
        "Administrativo",
        "",
        "FAMISANAR EPS",
        0,
        "USUARIO",
        "PRUEBA",
        "USUARIO",
        "PRUEBA",
        "U220181 - FAMISANAR EPS SUBSIDIADO",
        "EPS017",
        factura,
        "14/04/2026",
        "999999",
        "",
        "Confirmado",
        0,
        "14/04/2026",
        "830003564",
        "FAMISANAR",
        "14/04/2026",
        "",
        1,
        "",
        0,
        "FAMISANAR",
        "TA0801",
        "9001",
        "Concepto sin glosa",
        "906625",
        "GONADOTROPINA",
        22900,
        "734005 - LABORATORIO",
        "Observación",
    ]


def test_conceptos_con_titulo_el_huerfano_dice_la_fila_del_excel(db):
    wb = Workbook()
    wb.remove(wb.active)
    ws = wb.create_sheet("I")
    ws.append(["CONCEPTOS DE GLOSA INICIAL"])  # fila 1: título
    _hoja_conceptos(ws, [_concepto_huerfano("HUS9999999901")])  # encabezado 2, dato 3
    r = RecepcionService(db).procesar_excel(_bytes_wb(wb))
    assert len(r.conceptos_huerfanos) == 1
    assert r.conceptos_huerfanos[0]["fila"] == 3


def test_conceptos_sin_titulo_el_huerfano_sigue_en_la_fila_2(db):
    wb = Workbook()
    wb.remove(wb.active)
    ws = wb.create_sheet("I")
    _hoja_conceptos(ws, [_concepto_huerfano("HUS9999999902")])  # encabezado 1, dato 2
    r = RecepcionService(db).procesar_excel(_bytes_wb(wb))
    assert len(r.conceptos_huerfanos) == 1
    assert r.conceptos_huerfanos[0]["fila"] == 2
