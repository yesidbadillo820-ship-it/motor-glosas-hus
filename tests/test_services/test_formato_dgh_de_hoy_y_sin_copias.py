"""«Historial» y el «Formato DGH» para el masivo del Ing. (01-12-2026).

Yesid, con tres fotos de «Historial» del Dispensario: «RECUERDA LO QUE HEMOS ECHO
CUANDO TENEMOS QUE ENVIAR EL MASIVO A EL ING DE TRAMITE CON LA RESPUESTA AL DIA DE
HOY LA IA ME SACA ESTO SE QUEDA HAY PENSANDO Y NO SACA NADA NO SE PUEDE VER».

Lo que pasaba, y lo que cuida cada prueba:
1. «Historial» mostraba de primeras las copias que «Analizar» deja ocultas cuando
   contesta un concepto (PN-82, DUPLICADA_OCULTA), sin factura. La misma consulta
   arma el Excel radicable. Ahora no salen, como en la Bandeja.
2. El «Formato DGH» limpiaba el escrito de la glosa una vez por cada concepto sin
   escrito propio (1.328 veces en la HUS0000566818). Ahora una vez por texto, y el
   archivo sale igual.
3. Sin fechas, el «Formato DGH» bajaba todo lo respondido desde siempre y no
   alcanzaba a salir. Ahora la pantalla pide lo respondido hoy: por el día en que
   se respondió (`respondidas_entre`), no por el día en que la glosa entró.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import ConceptoGlosaRecord, GlosaRecord, UsuarioRecord
from app.repositories.glosa_repository import GlosaRepository
from app.services import exportar_dgh

RAIZ = Path(__file__).resolve().parents[2]
ESCRITO = (
    "<h4>ARGUMENTACIÓN JURÍDICA</h4><p>La tarifa facturada es la pactada en el contrato "
    "vigente para la fecha del servicio, según su anexo tarifario.</p>"
)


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


def _utc(*partes) -> datetime:
    return datetime(*partes, tzinfo=timezone.utc)


def _glosa(db, **campos) -> GlosaRecord:
    datos = dict(
        eps="DISPENSARIO MEDICO",
        factura="HUS0000000001",
        codigo_glosa="TA0801",
        valor_objetado=1000.0,
        estado="RESPONDIDA",
        dictamen=ESCRITO,
        creado_en=_utc(2026, 11, 20, 15),
    )
    datos.update(campos)
    g = GlosaRecord(**datos)
    db.add(g)
    db.commit()
    db.refresh(g)
    return g


def _concepto(db, g, n, **campos) -> ConceptoGlosaRecord:
    c = ConceptoGlosaRecord(
        glosa_id=g.id,
        factura=g.factura,
        codigo_glosa="TA0801",
        oid_dgh=str(1600000 + n),
        valor_objetado=100.0,
        observacion_eps=f"EL CARGO {n} PRESENTA DIFERENCIA CON LA TARIFA PACTADA",
        **campos,
    )
    db.add(c)
    db.commit()
    return c


# ── 1. Las copias ocultas no salen en «Historial» ni en el Excel radicable ──


def test_historial_y_el_excel_radicable_no_traen_las_copias_ocultas(db):
    libro = _glosa(db, factura="HUS0000000010")
    _glosa(db, factura=None, estado="DUPLICADA_OCULTA", creado_en=_utc(2026, 12, 1, 15))
    repo = GlosaRepository(db)
    assert [g.id for g in repo.listar_paginado()["items"]] == [libro.id]
    assert [g.id for g in repo.listar_para_export()] == [libro.id]
    # Pedidas por su estado, sí salen: para quien las quiera revisar.
    ocultas = repo.listar_paginado(estado="DUPLICADA_OCULTA")["items"]
    # Sin factura, el motor la guarda como «N/A» (el «—» de la foto).
    assert len(ocultas) == 1 and ocultas[0].factura in (None, "N/A")


def test_la_ruta_de_historial_tampoco_las_trae(db):
    from app.api.deps import get_usuario_actual
    from app.main import app

    _glosa(db, factura="HUS0000000011")
    _glosa(db, factura=None, estado="DUPLICADA_OCULTA", creado_en=_utc(2026, 12, 1, 15))
    usuario = UsuarioRecord(id=1, email="coord@hus.test", rol="COORDINADOR", activo=1)
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    try:
        d = TestClient(app).get("/glosas/historial-paginado").json()
    finally:
        app.dependency_overrides.clear()
    assert d["total"] == 1 and d["items"][0]["factura"] == "HUS0000000011"
    assert all(i["estado"] != "DUPLICADA_OCULTA" for i in d["items"])


# ── 2. El escrito de la glosa se limpia una vez, y el archivo sale igual ────


def test_el_escrito_de_la_glosa_se_limpia_una_vez_y_sale_igual(db, monkeypatch):
    g = _glosa(db)
    for n in range(40):
        _concepto(db, g, n)
    propio = "<p>Respuesta propia del concepto 40, con su propia razón y su soporte.</p>"
    # Como lo deja «Analizar» (PN-82): con la hora de la respuesta, después del escrito de
    # la glosa. Sin esa hora manda el escrito de la glosa, como en el PDF (01-12-2026).
    g.dictamen_generado_en = _utc(2026, 11, 30, 15)
    _concepto(db, g, 40, dictamen_html=propio, respondido_en=_utc(2026, 12, 1, 14))
    original = exportar_dgh.limpiar_dictamen_para_dgh
    llamadas: list[str] = []

    def contar(html, glosa):
        llamadas.append(html)
        return original(html, glosa)

    monkeypatch.setattr(exportar_dgh, "limpiar_dictamen_para_dgh", contar)
    filas = exportar_dgh.generar_filas_dgh(db, [g])
    assert len(filas) == 41
    # Dos textos distintos (el de la glosa y el propio): dos limpiezas, no 41.
    assert sorted(llamadas) == sorted([ESCRITO, propio])
    assert {f["OBSERVACION"] for f in filas[:40]} == {original(ESCRITO, g)}
    assert filas[40]["OBSERVACION"] == original(propio, g)
    assert [f["ListadoConceptos.Oid"] for f in filas] == [str(1600000 + n) for n in range(41)]


def test_las_instrucciones_se_revisan_una_vez_por_texto(db, monkeypatch):
    g = _glosa(db)
    for n in range(25):
        _concepto(db, g, n)
    llamadas: list[str] = []
    original = exportar_dgh.instrucciones_del_motor

    def contar(obs, textos=""):
        llamadas.append(obs)
        return original(obs, textos)

    monkeypatch.setattr(exportar_dgh, "instrucciones_del_motor", contar)
    exportar_dgh.generar_filas_dgh(db, [g])
    assert len(llamadas) == 1


def test_una_glosa_con_instrucciones_sigue_quedando_por_fuera(db):
    """Lo de antes no cambia: el escrito con instrucciones del motor no va. La marca
    es la que llegó al DGH el 19-11 (`test_la_marca_sin_fecha_no_llega_al_dgh.py`)."""
    marca = (
        "<argumento>ESE HUS NO ACEPTA LA GLOSA TA0201. EL CONTRATO Y LA TARIFA SE DECLARAN "
        "NO AFIRMAR (FALTA LA FECHA DEL SERVICIO). LA AFIRMACION DE LA AUDITORIA NO SE "
        "AJUSTA A LA NORMATIVA VIGENTE.</argumento>"
    )
    g = _glosa(db, dictamen=marca)
    for n in range(3):
        _concepto(db, g, n)
    fuera: list[dict] = []
    assert exportar_dgh.generar_filas_dgh(db, [g], fuera=fuera) == []
    assert fuera and fuera[0]["glosa_id"] == g.id


# ── 3. Lo respondido hoy, por el día en que se respondió ───────────────────


def _ids(db, desde, hasta) -> set[int]:
    q = db.query(GlosaRecord).filter(exportar_dgh.respondidas_entre(desde, hasta))
    return {g.id for g in q}


def test_respondidas_entre_cuenta_el_dia_de_bogota(db):
    # 23:30 del 01-12 en Bogotá son las 04:30 del 02-12 en UTC: es del 01-12.
    tarde = _glosa(db, dictamen_generado_en=_utc(2026, 12, 2, 4, 30))
    # 00:10 del 02-12 en Bogotá: ya es del 02-12.
    madrugada = _glosa(db, dictamen_generado_en=_utc(2026, 12, 2, 5, 10))
    ayer = _glosa(db, dictamen_generado_en=_utc(2026, 11, 30, 18))
    hoy = date(2026, 12, 1)
    assert _ids(db, hoy, hoy) == {tarde.id}
    assert _ids(db, date(2026, 12, 2), date(2026, 12, 2)) == {madrugada.id}
    assert _ids(db, date(2026, 11, 30), hoy) == {tarde.id, ayer.id}
    # Las fechas al revés se toman en orden.
    assert _ids(db, hoy, date(2026, 11, 30)) == {tarde.id, ayer.id}


def test_cuenta_el_concepto_que_se_respondio_ese_dia(db):
    """PN-82: la glosa del libro guarda la respuesta en sus conceptos; su escrito
    propio es el de la importación, de otro día."""
    libro = _glosa(db, dictamen_generado_en=_utc(2026, 11, 20, 15))
    _concepto(db, libro, 1, respondido_en=_utc(2026, 12, 1, 16))
    otra = _glosa(db, factura="HUS0000000002", dictamen_generado_en=None)
    _concepto(db, otra, 2, respondido_en=_utc(2026, 11, 28, 16))
    assert _ids(db, date(2026, 12, 1), date(2026, 12, 1)) == {libro.id}


def _bajar(db, consulta):
    from app.api.deps import get_usuario_actual
    from app.main import app

    usuario = UsuarioRecord(id=1, email="coord@hus.test", rol="COORDINADOR", activo=1)
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    try:
        return TestClient(app).get("/exportar/dgh" + consulta)
    finally:
        app.dependency_overrides.clear()


def test_el_formato_dgh_de_lo_respondido_ese_dia(db):
    hoy = _glosa(db, factura="HUS0000000020", dictamen_generado_en=_utc(2026, 12, 1, 16))
    _concepto(db, hoy, 1)
    _glosa(db, factura="HUS0000000021", dictamen_generado_en=_utc(2026, 11, 25, 16))
    # Respondida hoy pero sin terminar (no está RESPONDIDA): no va, como siempre.
    _glosa(
        db, factura="HUS0000000022", estado="RADICADA", dictamen_generado_en=_utc(2026, 12, 1, 16)
    )
    r = _bajar(
        db, "?respondidas_desde=2026-12-01&respondidas_hasta=2026-12-01&solo_respondidas=true"
    )
    assert r.status_code == 200
    assert r.headers["X-Glosas-En-El-Archivo"] == "1"
    ws = load_workbook(BytesIO(r.content)).active
    facturas = {fila[2] for fila in ws.iter_rows(min_row=2, values_only=True)}
    assert facturas == {"HUS0000000020"}


def test_una_fecha_de_respuesta_mal_escrita_se_dice(db):
    r = _bajar(db, "?respondidas_desde=01/12/2026")
    assert r.status_code == 400 and "AAAA-MM-DD" in r.json()["detail"]


def test_sin_filtro_de_respuesta_sigue_como_antes(db):
    _glosa(db, factura="HUS0000000030", dictamen_generado_en=_utc(2026, 11, 2, 16))
    r = _bajar(db, "?solo_respondidas=true")
    assert r.status_code == 200 and r.headers["X-Glosas-En-El-Archivo"] == "1"


# ── El botón de «Historial» ─────────────────────────────────────────────────


def test_el_boton_sin_fechas_pide_lo_respondido_hoy_y_lo_dice():
    html = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
    i = html.index("async function exportarFormatoDGH(")
    boton = html[i : html.index("\nvar estadoBadge", i)]
    assert "var soloHoy = !desde && !hasta;" in boton
    assert "parts.push('respondidas_desde=' + hoy, 'respondidas_hasta=' + hoy);" in boton
    assert "r.headers.get('X-Glosas-En-El-Archivo')" in boton
    assert "no hay glosas respondidas para el DGH" in boton
    assert "Para otras fechas, use «Filtros avanzados»." in boton
    # El error se lee del motor, no como un texto crudo.
    assert "JSON.parse(txt).detail" in boton
