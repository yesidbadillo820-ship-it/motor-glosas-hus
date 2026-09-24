"""El rescate decía «saltadas: 3» y no decía por qué.

QUÉ PASÓ (17-09-2026). Con el rescate ya arreglado —viendo por fin las 690
glosas importadas— se lanzó un piloto de tres y contestó:

    {"procesadas":0, "saltadas":3, "fallidas":0}

Tres vistas, tres dejadas, y ni una palabra del motivo. Averiguarlo costó
leer el código: las glosas **no tenían guardado el texto de la objeción**, así
que la IA no tenía qué analizar. El texto se compila desde la hoja de
CONCEPTOS del export del DGH, y esas glosas se importaron con una versión
anterior que aún no lo hacía.

DOS COSAS SE ARREGLAN ACÁ, Y NINGUNA ES EL IMPORTADOR —ése ya compila bien—:

1. **El rescate dice el motivo y qué hacer.** Un número sin salida manda a
   leer código; una frase manda a resolverlo.
2. **Queda probado que volver a subir el mismo archivo repara el dato**, que
   es la salida, y que hacerlo **no pisa lo ya contestado**: los renglones de
   recepción entran como duplicados exactos y no se tocan.

Es el mismo patrón que este motor ya conoce: un dato que no está, contado
como si fuera normal. «Al día» sin estar al día; «está el soporte» cuando no
prueba nada; «saltadas: 3» sin decir qué falta.
"""

from __future__ import annotations

import io

import pytest
from openpyxl import Workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import ConceptoGlosaRecord, GlosaRecord
from app.services import ia_auditora_proactiva as rescate
from app.services.recepcion_service import RecepcionService

# Las columnas tal como las escribe el export del DGH.
COLS_RECEPCION = [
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
    "TIPO GLOSA",
]
COLS_CONCEPTOS = [
    "FacturaCartera.Factura",
    "Consecutivo",
    "ListadoConceptos.ConceptoObjecion.Codigo",
    "ListadoConceptos.Oid",
    "ListadoConceptos.ConceptoObjecion.Nombre",
    "ListadoConceptos.ServicioProductoFactura.Codigo",
    "ListadoConceptos.ServicioProductoFactura.Descripcion",
    "ListadoConceptos.ValorObjecion",
    "ListadoConceptos.ServicioProductoFactura.CentroCosto.CodigoNombreCentro",
    "ListadoConceptos.Observaciones",
]

# Dos glosas de COOSALUD con la causal que domina el lote real.
GLOSAS = [
    ("HUS0000549078", "191682", 35136, "TA2901"),
    ("HUS0000549502", "191684", 35136, "TA2901"),
]
OBSERVACION = "TA2901 MAYOR VALOR COBRADO EN SERVICIO (890341H-CONSULTA DE CONTROL) $35.136"


def _excel_del_dgh() -> bytes:
    wb = Workbook()
    h1 = wb.active
    h1.title = "INICIAL"
    h1.append(COLS_RECEPCION)
    for factura, consecutivo, valor, _causal in GLOSAS:
        h1.append(
            [
                "YESID PEREZ",
                "16/09/2026",
                "28/08/2026",
                "08/09/2026",
                "08/09/2026",
                "C240031 - COOSALUD ENTIDAD PROMOTORA DE SALUD",
                factura,
                consecutivo,
                valor,
                "06/10/2026",
                "Administrativo",
            ]
        )
    h2 = wb.create_sheet("i")
    h2.append(COLS_CONCEPTOS)
    for i, (factura, consecutivo, valor, causal) in enumerate(GLOSAS, start=1):
        h2.append(
            [
                factura,
                consecutivo,
                causal,
                f"14782{i:02d}",
                "En la factura se adicionan cobros de recargos no pactados",
                "890341H",
                "CONSULTA DE CONTROL O DE SEGUIMIENTO",
                valor,
                "731101 - CONSULTA EXTERNA ESPECIALIZADA",
                OBSERVACION,
            ]
        )
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


# ── El importador de hoy sí compila el texto ─────────────────────────────


def test_al_importar_el_texto_de_la_objecion_queda_guardado(db):
    RecepcionService(db).procesar_excel(_excel_del_dgh())
    glosas = db.query(GlosaRecord).all()
    assert len(glosas) == 2
    assert db.query(ConceptoGlosaRecord).count() == 2
    for g in glosas:
        assert g.texto_glosa_original, f"{g.factura} quedó sin texto"
        assert "TA2901" in g.texto_glosa_original
        assert OBSERVACION in g.texto_glosa_original


# ── Y volver a subirlo repara lo que quedó mal, sin pisar nada ───────────


def test_reimportar_devuelve_el_texto_y_respeta_lo_ya_contestado(db):
    """El escenario exacto del PC de cartera.

    Importado con código viejo: los conceptos están, el texto no. Y una glosa
    ya fue contestada. Subir el MISMO archivo tiene que devolver el texto y
    dejar la respuesta intacta.
    """
    excel = _excel_del_dgh()
    RecepcionService(db).procesar_excel(excel)

    # Se simula la versión anterior: sin texto compilado.
    db.query(GlosaRecord).update({GlosaRecord.texto_glosa_original: None})
    respondida = db.query(GlosaRecord).filter(GlosaRecord.factura == GLOSAS[0][0]).first()
    RESPUESTA = "<p>ARGUMENTACIÓN JURÍDICA</p><p>ESE HUS NO ACEPTA LA GLOSA. " + "x" * 300 + "</p>"
    respondida.dictamen = RESPUESTA
    respondida.estado = "RESPONDIDA"
    db.commit()

    resumen = RecepcionService(db).procesar_excel(excel).to_dict()

    # Ni una glosa creada ni actualizada: entran como duplicados exactos.
    assert resumen["creadas"] == 0
    assert resumen["actualizadas"] == 0
    assert resumen["duplicadas"] == 2
    # Los conceptos se actualizan, no se duplican.
    assert resumen["conceptos_creados"] == 0
    assert db.query(ConceptoGlosaRecord).count() == 2
    assert db.query(GlosaRecord).count() == 2

    # El texto volvió…
    for g in db.query(GlosaRecord).all():
        assert g.texto_glosa_original and len(g.texto_glosa_original) > 20

    # …y lo ya contestado NO se tocó.
    de_nuevo = db.query(GlosaRecord).filter(GlosaRecord.factura == GLOSAS[0][0]).first()
    assert de_nuevo.dictamen == RESPUESTA
    assert de_nuevo.estado == "RESPONDIDA"


# ── El rescate ahora dice por qué saltó y qué hacer ──────────────────────


@pytest.mark.asyncio
async def test_el_rescate_dice_que_le_falta_y_no_solo_cuantas(db, monkeypatch):
    RecepcionService(db).procesar_excel(_excel_del_dgh())
    db.query(GlosaRecord).update({GlosaRecord.texto_glosa_original: None})
    db.commit()

    monkeypatch.setattr(rescate, "SessionLocal", lambda: db)
    monkeypatch.setattr(db, "close", lambda: None)
    stats = await rescate._procesar_glosas_pendientes(limite=10)

    assert stats["procesadas"] == 0
    assert stats["saltadas"] == 2
    assert stats["saltadas_por"] == {"sin_texto_de_la_glosa": 2}
    consejo = " ".join(stats["que_hacer"])
    assert "Importar recepción" in consejo
    assert "no duplica" in consejo
    assert "2 glosas" in consejo


def test_cada_motivo_tiene_su_salida_escrita():
    """Un motivo sin consejo deja al auditor donde estaba."""
    for motivo in ("sin_texto_de_la_glosa", "para_analisis_manual"):
        assert motivo in rescate._QUE_HACER
        assert len(rescate._QUE_HACER[motivo]) > 40
    assert rescate._que_hacer_con({}) == []
    assert rescate._que_hacer_con({"motivo_que_no_existe": 1}) == []
