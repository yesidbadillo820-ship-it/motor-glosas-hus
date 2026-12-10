"""P-50: en el Formato DGH, cada concepto con su propio aceptado (G-73, 09-12-2026).

Yesid: «E: de acuerdo con la propuesta de cada una». Queda: «Cada concepto con su propio
aceptado. Es lo que pide el DGH por renglón».

Antes, cuando los conceptos de una glosa no tenían respuesta propia, cada renglón repetía
lo aceptado de TODA la glosa, y el DGH lo sumaba tantas veces como renglones. Ahora:
1. si no se aceptó nada, cada renglón va en $ 0 (como antes);
2. si se aceptó todo, cada renglón va con su propio valor objetado;
3. si se aceptó una parte de la glosa entera, no hay de dónde saber cuánto le toca a
   cada concepto: la glosa no va, y la descarga dice de qué facturas son;
4. con un solo concepto, todo lo aceptado es de ese concepto (como antes);
5. el concepto contestado en «Analizar» (PN-82) sigue con lo suyo.

Las facturas y los valores son inventados.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import ConceptoGlosaRecord, GlosaRecord, UsuarioRecord
from app.services import exportar_dgh

# Como en el motor: al guardar un concepto contestado, la glosa del libro se pone al día
# (estado y veredicto). Los oyentes se ponen al importar el módulo; sin esto, la prueba
# pasaba o no según qué otra prueba lo hubiera importado antes.
from app.services import respuesta_del_concepto  # noqa: F401,E402

RAIZ = Path(__file__).resolve().parents[2]
ESCRITO = (
    "<h4>ARGUMENTACIÓN JURÍDICA</h4><p>ESE HUS NO ACEPTA LA GLOSA. La tarifa facturada es la "
    "pactada en el contrato vigente para la fecha del servicio.</p>"
)
# Más de 50 letras: con menos, el motor no lo cuenta como escrito y el concepto queda
# «todavía no tiene respuesta» (`respuesta_del_concepto.MINIMO_DEL_ESCRITO`).
ACEPTA_TODO = "<p>ESE HUS ACEPTA LA GLOSA EN SU TOTALIDAD, CONFORME A LOS SOPORTES.</p>"
ACEPTA_UNA_PARTE = "<p>ESE HUS ACEPTA GLOSA $ 300 DE LA FACTURA, CONFORME A LOS SOPORTES.</p>"
NO_ACEPTA = "<p>ESE HUS NO ACEPTA LA GLOSA FA0101: LA HISTORIA CLINICA SOPORTA LO FACTURADO.</p>"


def _utc(*partes) -> datetime:
    return datetime(*partes, tzinfo=timezone.utc)


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


def _libro(db, factura, **campos) -> GlosaRecord:
    datos = dict(
        eps="EPS DE PRUEBA",
        factura=factura,
        consecutivo_dgh="900001",
        codigo_glosa="TA0201",
        valor_objetado=1200.0,
        estado="RESPONDIDA",
        dictamen=ESCRITO,
        codigo_respuesta="RE9901",
        valor_aceptado=0.0,
        dictamen_generado_en=_utc(2026, 12, 9, 12),
    )
    datos.update(campos)
    g = GlosaRecord(**datos)
    db.add(g)
    db.commit()
    return g


def _concepto(db, libro, oid, codigo, valor) -> ConceptoGlosaRecord:
    c = ConceptoGlosaRecord(
        glosa_id=libro.id,
        factura=libro.factura,
        consecutivo_dgh=libro.consecutivo_dgh,
        codigo_glosa=codigo,
        oid_dgh=oid,
        valor_objetado=valor,
        observacion_eps=f"{codigo} OBSERVACION DE LA ENTIDAD",
    )
    db.add(c)
    db.commit()
    return c


def _contestado(db, c, escrito, codigo, aceptado=0.0) -> None:
    """Como lo deja «Analizar» (PN-82): la copia oculta con su código y lo aceptado."""
    db.add(
        GlosaRecord(
            eps="EPS DE PRUEBA",
            factura="N/A",
            codigo_glosa=c.codigo_glosa,
            valor_objetado=c.valor_objetado,
            estado="DUPLICADA_OCULTA",
            dictamen=escrito,
            responde_concepto_id=c.id,
            codigo_respuesta=codigo,
            valor_aceptado=aceptado,
        )
    )
    c.dictamen_html = escrito
    c.respondido_en = _utc(2026, 12, 9, 14)
    db.commit()


def _aceptado_por_oid(filas) -> dict:
    return {f["ListadoConceptos.Oid"]: f["VALOR ACEPTADO"] for f in filas}


def test_sin_nada_aceptado_cada_renglon_en_cero(db):
    libro = _libro(db, "HUS0000880001")
    _concepto(db, libro, "1", "TA0201", 500.0)
    _concepto(db, libro, "2", "TA0801", 700.0)
    assert _aceptado_por_oid(exportar_dgh.generar_filas_dgh(db, [libro])) == {"1": 0.0, "2": 0.0}


def test_con_todo_aceptado_cada_uno_con_su_objetado(db):
    libro = _libro(
        db,
        "HUS0000880002",
        dictamen=ACEPTA_TODO,
        codigo_respuesta="RE9702",
        valor_aceptado=1200.0,
        estado="ACEPTADA",
    )
    _concepto(db, libro, "3", "TA0201", 500.0)
    _concepto(db, libro, "4", "TA0801", 700.0)
    aceptado = _aceptado_por_oid(exportar_dgh.generar_filas_dgh(db, [libro]))
    # Antes: 1.200 en cada renglón (2.400 en el DGH).
    assert aceptado == {"3": 500.0, "4": 700.0}
    assert sum(aceptado.values()) == 1200.0


def test_con_una_parte_de_la_glosa_entera_no_va_y_se_dice(db):
    libro = _libro(
        db,
        "HUS0000880003",
        dictamen=ACEPTA_UNA_PARTE,
        codigo_respuesta="RE9801",
        valor_aceptado=300.0,
        estado="PARCIALMENTE_ACEPTADA",
    )
    _concepto(db, libro, "5", "TA0201", 500.0)
    _concepto(db, libro, "6", "TA0801", 700.0)
    fuera: list[dict] = []
    filas = exportar_dgh.generar_filas_dgh(db, [libro], fuera=fuera)
    assert filas == []
    assert fuera == [
        {
            "factura": "HUS0000880003",
            "glosa_id": libro.id,
            "marcas": [],
            "motivo": exportar_dgh.MOTIVO_ACEPTADO_SIN_REPARTIR,
        }
    ]


def test_con_un_solo_concepto_lo_aceptado_es_suyo(db):
    libro = _libro(
        db,
        "HUS0000880004",
        dictamen=ACEPTA_UNA_PARTE,
        codigo_respuesta="RE9801",
        valor_aceptado=300.0,
        estado="PARCIALMENTE_ACEPTADA",
    )
    _concepto(db, libro, "7", "TA0201", 1200.0)
    assert _aceptado_por_oid(exportar_dgh.generar_filas_dgh(db, [libro])) == {"7": 300.0}


def test_los_contestados_en_analizar_siguen_con_lo_suyo(db):
    libro = _libro(db, "HUS0000880005", valor_aceptado=300.0, codigo_respuesta="RE9801")
    fa = _concepto(db, libro, "8", "FA0101", 500.0)
    cl = _concepto(db, libro, "9", "CL0701", 700.0)
    _contestado(db, fa, NO_ACEPTA, "RE9901")
    _contestado(db, cl, ACEPTA_UNA_PARTE, "RE9801", aceptado=300.0)
    aceptado = _aceptado_por_oid(exportar_dgh.generar_filas_dgh(db, [libro]))
    assert aceptado == {"8": 0.0, "9": 300.0}


def test_la_descarga_los_cuenta_aparte_de_las_instrucciones(db):
    from app.api.deps import get_usuario_actual
    from app.main import app

    parcial = _libro(
        db,
        "HUS0000880006",
        dictamen=ACEPTA_UNA_PARTE,
        codigo_respuesta="RE9801",
        valor_aceptado=300.0,
    )
    _concepto(db, parcial, "10", "TA0201", 500.0)
    _concepto(db, parcial, "11", "TA0801", 700.0)
    completa = _libro(db, "HUS0000880007")
    _concepto(db, completa, "12", "TA0201", 500.0)
    usuario = UsuarioRecord(id=1, email="coord@hus.test", rol="COORDINADOR", activo=1)
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    try:
        r = TestClient(app).get("/exportar/dgh")
    finally:
        app.dependency_overrides.clear()
    assert r.status_code == 200, r.text
    assert r.headers["x-glosas-aceptado-sin-repartir"] == "1"
    assert "HUS0000880006" in unquote(r.headers["x-facturas-aceptado-sin-repartir"])
    assert r.headers["x-glosas-con-instrucciones"] == "0"
    assert r.headers["x-glosas-en-el-archivo"] == "1"


def test_la_pantalla_lo_avisa():
    html = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
    assert "r.headers.get('X-Glosas-Aceptado-Sin-Repartir')" in html
    assert "r.headers.get('X-Facturas-Aceptado-Sin-Repartir')" in html
    assert "Conteste cada concepto con su aceptado en «Analizar»" in html
