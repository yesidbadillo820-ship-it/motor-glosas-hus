"""Regresión delta auditoría jun-2026: tolerancia de la importación de
recepción al formato REAL del Excel del DGH.

1. La hoja INICIAL trae fila 1 de título ("ENTREGA GLOSA INICIAL") y los
   encabezados en la fila 2 — el parser debe encontrarlos igual.
2. VALOR GLOSA se parsea con la semántica COP canónica de
   `parse_valor_cop` (app/utils/moneda.py): "36402" → 36402 y
   "1.234,56" → 1234.56 — NUNCA el parse ingenuo que multiplicaba ×100.
   (El parser interno `_a_float` ya implementa esa semántica; estos tests
   fijan el contrato contra `parse_valor_cop` para que no regrese.)
"""

from io import BytesIO

import pytest
from openpyxl import Workbook

from app.models.db import GlosaRecord
from app.services.recepcion_service import RecepcionService, _a_float
from app.utils.moneda import parse_valor_cop

_HEADERS_INICIAL = [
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
    "DEVOLUCION \nS/N",
    "DIAS \nRADICACION VS RECEPCION",
]


def _excel_con_titulo(filas) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "INICIAL"
    ws.append(["ENTREGA GLOSA INICIAL"] + [""] * (len(_HEADERS_INICIAL) - 1))
    ws.append(_HEADERS_INICIAL)
    for f in filas:
        ws.append(f)
    out = BytesIO()
    wb.save(out)
    return out.getvalue()


def _fila(factura, valor, consecutivo="100001"):
    return [
        "GESTOR PRUEBA",
        "10/06/2026",
        "21/05/2026",
        "05/06/2026",
        "05/06/2026",
        "U999999 - EPS DE PRUEBA",
        factura,
        consecutivo,
        valor,
        "26/06/2026",
        "S",
        "11",
    ]


@pytest.fixture
def db():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.database import Base

    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()


def test_header_en_fila_2_con_titulo_importa_todo(db):
    resumen = RecepcionService(db).procesar_excel(
        _excel_con_titulo([_fila("HUS0000000001", "36402")])
    )
    assert resumen.errores == []
    assert resumen.hojas_descartadas == []
    assert resumen.creadas == 1
    g = db.query(GlosaRecord).one()
    assert g.factura == "HUS0000000001"
    assert g.gestor_nombre == "GESTOR PRUEBA"


@pytest.mark.parametrize(
    "valor_celda,esperado",
    [
        ("36402", 36402.0),  # entero como texto (caso real GLOSAS_10_JUNIO)
        (36402, 36402.0),  # entero como número
        ("1.234,56", 1234.56),  # formato colombiano con decimales
        ("1.211.302", 1211302.0),  # miles con punto (caso real abril-2026)
        ("$ 500.000", 500000.0),  # con símbolo de moneda
    ],
)
def test_valor_glosa_semantica_parse_valor_cop(db, valor_celda, esperado):
    """El valor importado coincide con parse_valor_cop — sin el bug ×100."""
    assert abs(parse_valor_cop(valor_celda) - esperado) < 0.01, "premisa del contrato"
    resumen = RecepcionService(db).procesar_excel(
        _excel_con_titulo([_fila("HUS0000000010", valor_celda)])
    )
    assert resumen.creadas == 1
    g = db.query(GlosaRecord).one()
    assert abs(float(g.valor_objetado) - esperado) < 0.01
    assert abs(float(g.valor_objetado) - parse_valor_cop(valor_celda)) < 0.01


@pytest.mark.parametrize(
    "raw",
    ["36402", "7.700,00", "1.500.000", "$ 500.000", "1.234,56"],
)
def test_a_float_coincide_con_parse_valor_cop_en_formatos_cop(raw):
    """Contrato: para strings COP canónicos, el parser interno del
    importador (_a_float) y parse_valor_cop devuelven lo mismo."""
    assert abs(_a_float(raw) - parse_valor_cop(raw)) < 0.01


# ─── 24-10-2026: la hoja que no trae la columna del valor ───────────────────
# El importador reconoce la columna del valor solo si se llama «VALOR GLOSA» o
# «VALOR», y acepta la hoja con que traiga FACTURA y VENCE. Con un encabezado
# como «VALOR GLOSA INICIAL», «VR GLOSA» o «VALOR OBJETADO», TODAS las glosas
# entraban en $0, se mandaban a la IA (cada dictamen cuesta) y la pantalla
# decía «Importación completada» sin un solo aviso. Estas pruebas usan una
# base SQLite en disco, como la del PC de cartera.


@pytest.fixture
def db_disco(tmp_path):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.database import Base

    engine = create_engine(
        f"sqlite:///{tmp_path / 'recepcion.db'}", connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(bind=engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


def _excel_con_encabezado_de_valor(filas, encabezado_valor: str) -> bytes:
    """El mismo Excel real del DGH, con otro nombre en la columna del valor."""
    headers = list(_HEADERS_INICIAL)
    headers[headers.index("VALOR GLOSA")] = encabezado_valor
    wb = Workbook()
    ws = wb.active
    ws.title = "INICIAL"
    ws.append(["ENTREGA GLOSA INICIAL"] + [""] * (len(headers) - 1))
    ws.append(headers)
    for f in filas:
        ws.append(f)
    out = BytesIO()
    wb.save(out)
    return out.getvalue()


def _avisos_de_columna(resumen) -> list[str]:
    return [e for e in resumen.errores if "no encontré la columna VALOR GLOSA" in e]


@pytest.mark.parametrize("encabezado", ["VALOR GLOSA INICIAL", "VR GLOSA", "VALOR OBJETADO"])
def test_hoja_sin_columna_valor_avisa_y_no_manda_nada_a_la_ia(db_disco, encabezado):
    contenido = _excel_con_encabezado_de_valor(
        [_fila("HUS0000000101", "36402", "200001"), _fila("HUS0000000102", "50000", "200002")],
        encabezado,
    )
    resumen = RecepcionService(db_disco).procesar_excel(contenido)

    avisos = _avisos_de_columna(resumen)
    assert len(avisos) == 1, resumen.errores
    aviso = avisos[0]
    assert "Hoja 'INICIAL'" in aviso
    # Dice qué encabezados leyó, para que el auditor vea cuál está mal escrito.
    assert encabezado in aviso
    assert "Las 2 glosas quedaron en $0" in aviso
    assert "vuelva a subir el archivo" in aviso
    # No se manda nada a la IA: cada dictamen cuesta y saldría sobre $0.
    assert resumen.glosas_ids_para_auto_responder == []
    # Las filas no se borran: entran, y el Excel-respuesta las sigue llevando.
    assert resumen.creadas == 2
    assert len(resumen.glosas_ids_todas) == 2
    assert {float(g.valor_objetado) for g in db_disco.query(GlosaRecord).all()} == {0.0}
    # Un solo aviso para la hoja, no uno por fila.
    assert len(resumen.errores) == 1, resumen.errores


def test_hoja_sin_columna_valor_no_borra_el_valor_ya_guardado(db_disco):
    """Volver a subir con el encabezado mal escrito no deja en $0 una glosa que
    ya tenía su valor: el archivo no lo trae, así que no hay con qué pisarlo."""
    RecepcionService(db_disco).procesar_excel(
        _excel_con_titulo([_fila("HUS0000000201", "36402", "300001")])
    )
    g = db_disco.query(GlosaRecord).one()
    assert abs(float(g.valor_objetado) - 36402) < 0.01, "premisa"

    contenido = _excel_con_encabezado_de_valor(
        [_fila("HUS0000000201", "36402", "300001")], "VALOR GLOSA INICIAL"
    )
    resumen = RecepcionService(db_disco).procesar_excel(contenido)
    db_disco.expire_all()
    g = db_disco.query(GlosaRecord).one()
    assert abs(float(g.valor_objetado) - 36402) < 0.01
    assert resumen.glosas_ids_para_auto_responder == []
    avisos = _avisos_de_columna(resumen)
    assert len(avisos) == 1, resumen.errores
    assert "conservó el valor que ya tenía" in avisos[0]


def test_glosa_contestada_sin_columna_valor_no_dice_que_la_entidad_cambio_el_valor(
    db_disco,
):
    """El archivo no trae valor: no es que la entidad lo haya cambiado a $0."""
    RecepcionService(db_disco).procesar_excel(
        _excel_con_titulo([_fila("HUS0000000301", "36402", "400001")])
    )
    g = db_disco.query(GlosaRecord).one()
    g.estado = "RESPONDIDA"
    g.workflow_state = "RESPONDIDA"
    g.codigo_respuesta = "RE9702"
    db_disco.commit()

    contenido = _excel_con_encabezado_de_valor(
        [_fila("HUS0000000301", "36402", "400001")], "VR GLOSA"
    )
    resumen = RecepcionService(db_disco).procesar_excel(contenido)
    assert not [a for a in resumen.advertencias if "cambió el valor" in a], resumen.advertencias
    assert resumen.contestadas_para_revisar == []
    assert len(_avisos_de_columna(resumen)) == 1, resumen.errores


@pytest.mark.parametrize(
    "valor_celda,esperado,texto",
    [
        ("-50.000", -50000.0, "-$50.000"),
        (-50000, -50000.0, "-$50.000"),
    ],
)
def test_fila_con_valor_negativo_deja_un_renglon_que_la_nombra(
    db_disco, valor_celda, esperado, texto
):
    resumen = RecepcionService(db_disco).procesar_excel(
        _excel_con_titulo(
            [
                _fila("HUS0000000401", "36402", "500001"),
                _fila("HUS0000000402", valor_celda, "500002"),
            ]
        )
    )
    renglones = [e for e in resumen.errores if "HUS0000000402" in e]
    assert len(renglones) == 1, resumen.errores
    assert "negativo" in renglones[0]
    assert texto in renglones[0]
    assert "Hoja 'INICIAL'" in renglones[0]
    # Solo se avisa: la fila entra con el valor que trae, sin tocarlo.
    assert resumen.creadas == 2
    g = db_disco.query(GlosaRecord).filter(GlosaRecord.factura == "HUS0000000402").one()
    assert abs(float(g.valor_objetado) - esperado) < 0.01
    # La fila buena no lleva aviso.
    assert not [e for e in resumen.errores if "HUS0000000401" in e]


@pytest.mark.parametrize("valor_celda", [0, "0", "", None])
def test_fila_con_valor_en_cero_deja_un_renglon_que_la_nombra(db_disco, valor_celda):
    resumen = RecepcionService(db_disco).procesar_excel(
        _excel_con_titulo([_fila("HUS0000000501", valor_celda, "600001")])
    )
    renglones = [e for e in resumen.errores if "HUS0000000501" in e]
    assert len(renglones) == 1, resumen.errores
    assert "$0" in renglones[0]
    assert resumen.creadas == 1
    g = db_disco.query(GlosaRecord).one()
    assert float(g.valor_objetado) == 0.0


@pytest.mark.parametrize("celda", ["", 0])
def test_la_contestada_que_conservo_su_valor_no_dice_que_entro_en_cero(db_disco, celda):
    """Revisión en contra del 24-10-2026 (arreglo 15). Una glosa ya contestada
    con $36.402 vuelve a llegar con la columna del valor pero la celda vacía o en
    0. Se deja el valor guardado, y el aviso de la fila decía «la glosa entró en
    $0»: dos frases que se contradecían sobre la misma plata."""
    RecepcionService(db_disco).procesar_excel(
        _excel_con_titulo([_fila("HUS0000000701", "36402", "800001")])
    )
    g = db_disco.query(GlosaRecord).one()
    g.estado = "RESPONDIDA"
    g.workflow_state = "RESPONDIDA"
    g.codigo_respuesta = "RE9702"
    db_disco.commit()

    resumen = RecepcionService(db_disco).procesar_excel(
        _excel_con_titulo([_fila("HUS0000000701", celda, "800001")])
    )
    db_disco.refresh(g)
    assert abs(float(g.valor_objetado) - 36402) < 0.01
    assert not [e for e in resumen.errores if "HUS0000000701" in e and "$0" in e], resumen.errores


def test_excel_normal_sigue_igual_que_hoy(db_disco):
    """Con el encabezado de siempre y valores buenos: sin avisos nuevos y todas
    las glosas pendientes siguen yendo a la IA."""
    resumen = RecepcionService(db_disco).procesar_excel(
        _excel_con_titulo(
            [_fila("HUS0000000601", "36402", "700001"), _fila("HUS0000000602", 125000, "700002")]
        )
    )
    assert resumen.errores == []
    assert resumen.creadas == 2
    ids = sorted(g.id for g in db_disco.query(GlosaRecord).all())
    assert sorted(resumen.glosas_ids_para_auto_responder) == ids
    assert sorted(resumen.glosas_ids_todas) == ids


def test_la_pantalla_escapa_los_avisos():
    """Los avisos copian encabezados y celdas del Excel de la entidad."""
    from pathlib import Path

    pagina = (Path(__file__).resolve().parents[2] / "static" / "importar-recepcion.html").read_text(
        encoding="utf-8"
    )
    assert '<div class="err">${esc(e)}</div>' in pagina
    assert '<div class="err">${e}</div>' not in pagina
