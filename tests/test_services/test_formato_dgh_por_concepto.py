"""El Formato DGH lleva lo de cada concepto, y avisa los renglones sin Oid (01-12-2026).

Yesid mandó el Excel del Formato DGH de lo respondido hoy: «asi sale el excel». Tenía:
- la fila de la HUS0000577180 (SALUD MIA), CL0701, con el texto «ESE HUS ACEPTA GLOSA
  $ 12.940…» y CODIGO RESPUESTA RE9901 con VALOR ACEPTADO 0. El concepto se contestó en
  «Analizar» (PN-82) con RE9801 y $ 12.940, como dice su PDF, pero el Formato DGH le ponía
  el código y lo aceptado de la glosa entera;
- cuatro renglones sin el Oid de DGH, que DGH no puede cargar (CO-26).

Lo que cuida cada prueba:
1. cada concepto contestado lleva su código y lo aceptado, como el PDF radicable
   (`respuesta_del_concepto.escritos_de_los_renglones`);
2. su escrito se limpia con la glosa que lo contestó: el texto fijo de una glosa del libro
   que entró ratificada ya no tapa la respuesta del concepto;
3. la glosa con el escrito de la factura sigue como antes;
4. las glosas con renglones sin Oid se cuentan, y la descarga lo dice (el renglón sigue en
   el archivo).

Las facturas y los valores son los del caso, sin datos del paciente.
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
from app.services.glosa_service import TEXTO_RATIFICADA

RAIZ = Path(__file__).resolve().parents[2]
ESCRITO = (
    "<h4>ARGUMENTACIÓN JURÍDICA</h4><p>ESE HUS NO ACEPTA LA GLOSA. La tarifa facturada es la "
    "pactada en el contrato vigente para la fecha del servicio.</p>"
)
ACEPTA_LA_MEDICA = (
    "<p>ESE HUS ACEPTA GLOSA $ 12.940 HEPARINA DE BAJO PESO 40MG, SOBREFACTURACION DE "
    "MEDICAMENTO. ORDEN MEDICA INDICA 1 AMPOLLA CADA DIA; SE ADMINISTRAN DOS.</p>"
)
NO_ACEPTA = (
    "<p>ESE HUS NO ACEPTA LA GLOSA FA0101 POR CONCEPTO DE ESTANCIA: LA HISTORIA CLINICA "
    "SOPORTA LOS DIAS FACTURADOS Y LA ORDEN DE HOSPITALIZACION.</p>"
)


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


def _libro(db, factura="HUS0000577180", **campos) -> GlosaRecord:
    datos = dict(
        eps="FUNDACION SALUD MIA EPS",
        factura=factura,
        consecutivo_dgh="198350",
        codigo_glosa="FA0101",
        valor_objetado=464280.0,
        estado="RESPONDIDA",
        dictamen="Pendiente de análisis",
        codigo_respuesta="RE9901",
        valor_aceptado=0.0,
        dictamen_generado_en=_utc(2026, 11, 28, 12),
    )
    datos.update(campos)
    g = GlosaRecord(**datos)
    db.add(g)
    db.commit()
    return g


def _concepto(db, libro, oid, codigo, valor, **campos) -> ConceptoGlosaRecord:
    c = ConceptoGlosaRecord(
        glosa_id=libro.id,
        factura=libro.factura,
        consecutivo_dgh=libro.consecutivo_dgh,
        codigo_glosa=codigo,
        oid_dgh=oid,
        valor_objetado=valor,
        observacion_eps=f"{codigo} OBSERVACION DE LA ENTIDAD",
        **campos,
    )
    db.add(c)
    db.commit()
    return c


def _contestado(db, c, escrito, codigo, aceptado=0.0, **campos) -> GlosaRecord:
    """Como lo deja «Analizar» (PN-82): la copia oculta con su código y lo aceptado, y el
    escrito en el concepto con la hora de la respuesta."""
    copia = GlosaRecord(
        eps="FUNDACION SALUD MIA EPS",
        factura="N/A",
        codigo_glosa=c.codigo_glosa,
        valor_objetado=c.valor_objetado,
        estado="DUPLICADA_OCULTA",
        dictamen=escrito,
        responde_concepto_id=c.id,
        codigo_respuesta=codigo,
        valor_aceptado=aceptado,
        **campos,
    )
    db.add(copia)
    c.dictamen_html = escrito
    c.respondido_en = _utc(2026, 12, 1, 14)
    db.commit()
    return copia


def _por_oid(filas) -> dict:
    return {f["ListadoConceptos.Oid"]: f for f in filas}


def test_cada_concepto_lleva_su_codigo_y_lo_aceptado(db):
    libro = _libro(db)
    fa = _concepto(db, libro, "1604669", "FA0101", 438400.0)
    cl = _concepto(db, libro, "1604677", "CL0701", 25880.0)
    _contestado(db, fa, NO_ACEPTA, "RE9901")
    _contestado(db, cl, ACEPTA_LA_MEDICA, "RE9801", aceptado=12940.0)

    filas = _por_oid(exportar_dgh.generar_filas_dgh(db, [libro]))
    assert filas["1604677"]["CODIGO RESPUESTA"] == "RE9801"
    assert filas["1604677"]["VALOR ACEPTADO"] == 12940.0
    assert "ESE HUS ACEPTA GLOSA $ 12.940" in filas["1604677"]["OBSERVACION"]
    assert filas["1604669"]["CODIGO RESPUESTA"] == "RE9901"
    assert filas["1604669"]["VALOR ACEPTADO"] == 0.0
    assert "NO ACEPTA LA GLOSA FA0101" in filas["1604669"]["OBSERVACION"]


def test_el_texto_fijo_de_la_glosa_no_tapa_la_respuesta_del_concepto(db):
    libro = _libro(
        db,
        factura="HUS0000990011",
        estado="RATIFICADA",
        dictamen=TEXTO_RATIFICADA,
        modelo_ia="texto_fijo/ratificada",
        dictamen_generado_en=_utc(2026, 11, 20, 12),
    )
    c = _concepto(db, libro, "1700001", "FA0101", 1000.0)
    _contestado(db, c, NO_ACEPTA, "RE9901", modelo_ia="claude")
    (fila,) = exportar_dgh.generar_filas_dgh(db, [libro])
    assert "NO ACEPTA LA GLOSA FA0101" in fila["OBSERVACION"]
    assert fila["OBSERVACION"] != TEXTO_RATIFICADA


def test_el_escrito_de_la_factura_sigue_como_antes(db):
    libro = _libro(db, factura="HUS0000990012", dictamen=ESCRITO, valor_aceptado=0.0)
    _concepto(db, libro, "1700002", "TA0201", 500.0)
    _concepto(db, libro, "1700003", "TA0801", 700.0)
    filas = exportar_dgh.generar_filas_dgh(db, [libro])
    assert [f["CODIGO RESPUESTA"] for f in filas] == ["RE9901", "RE9901"]
    assert len({f["OBSERVACION"] for f in filas}) == 1
    assert "tarifa facturada es la pactada" in filas[0]["OBSERVACION"]


def test_la_ratificada_por_la_factura_sigue_con_su_texto_fijo(db):
    libro = _libro(
        db,
        factura="HUS0000990013",
        estado="RATIFICADA",
        dictamen=TEXTO_RATIFICADA,
        codigo_respuesta=None,
        modelo_ia="texto_fijo/ratificada",
    )
    _concepto(db, libro, "1700004", "TA0201", 500.0)
    (fila,) = exportar_dgh.generar_filas_dgh(db, [libro])
    assert fila["OBSERVACION"] == TEXTO_RATIFICADA
    assert fila["CODIGO RESPUESTA"] == "RE9901"


def test_las_glosas_con_renglones_sin_oid_se_cuentan_y_siguen_en_el_archivo(db):
    sin_conceptos = _libro(db, factura="hus", dictamen=ESCRITO)
    con_uno_sin_oid = _libro(db, factura="HUS0000990014", dictamen=ESCRITO)
    _concepto(db, con_uno_sin_oid, "1700005", "TA0201", 500.0)
    _concepto(db, con_uno_sin_oid, None, "TA0801", 700.0)
    completa = _libro(db, factura="HUS0000990015", dictamen=ESCRITO)
    _concepto(db, completa, "1700006", "TA0201", 500.0)
    sin_oid: list[dict] = []
    filas = exportar_dgh.generar_filas_dgh(
        db, [sin_conceptos, con_uno_sin_oid, completa], sin_oid=sin_oid
    )
    assert len(filas) == 4, "los renglones sin Oid siguen en el archivo"
    assert [s["factura"] for s in sin_oid] == ["hus", "HUS0000990014"]


def test_la_descarga_dice_cuantas_van_sin_oid(db):
    from app.api.deps import get_usuario_actual
    from app.main import app

    _libro(db, factura="hus", dictamen=ESCRITO)
    _libro(db, factura=None, dictamen=ESCRITO)
    completa = _libro(db, factura="HUS0000990016", dictamen=ESCRITO)
    _concepto(db, completa, "1700007", "TA0201", 500.0)
    usuario = UsuarioRecord(id=1, email="coord@hus.test", rol="COORDINADOR", activo=1)
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    try:
        r = TestClient(app).get("/exportar/dgh")
    finally:
        app.dependency_overrides.clear()
    assert r.status_code == 200, r.text
    assert r.headers["x-glosas-sin-oid"] == "2"
    facturas = unquote(r.headers["x-facturas-sin-oid"])
    assert '"hus"' in facturas and "sin factura" in facturas
    assert "HUS0000990016" not in facturas


def test_la_pantalla_avisa_los_renglones_sin_oid():
    html = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
    assert "r.headers.get('X-Glosas-Sin-Oid')" in html
    assert "r.headers.get('X-Facturas-Sin-Oid')" in html
    assert "DGH no los puede cargar" in html
    assert "«⬇ MASIVO para el Ing.» en «Subir Excel»" in html
