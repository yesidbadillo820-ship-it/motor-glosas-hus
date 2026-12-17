"""La carátula dice lo aceptado y lo no aceptado (MG-27, 25-11-2026).

Yesid, 25-11-2026: «la idea es que se vayan con el pdf del MOTOR DE GLOSAS para todas
las entidades hasta las de correo, al principio de la respuesta llevar como una
caratula con los valores aceptados y no, porque si tenemos una factura con 1000 items
y de igual el del GI al principio tenga en su caractula las facturas lo que se acepto
com un resumen pequeño contable del envio».

Son dos carátulas:

1. **La de la respuesta** (`dictamen_pdf._portada_del_consolidado`). La ficha dice lo
   aceptado y lo no aceptado. Con 25 conceptos o menos, los lista uno por renglón, con
   el total. Con más, los agrupa por código de glosa, para que una factura de 1.000
   renglones quepa en la carátula. El consolidado del lote ya no se corta en 50.
2. **La del GI** (`carpeta_del_gi` → `evidencias_a_pdf.consolidar_pdfs`). Trae las
   facturas del GI con lo objetado, lo aceptado y lo no aceptado, y el total. Lo que el
   motor no sabe sale «sin dato», no en cero.

Facturas, entidades y valores inventados: nada es de un paciente.
"""

from __future__ import annotations

import asyncio
import io
import re
import zipfile
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import unquote

import pdfplumber
import pytest

import app.models.db  # noqa: F401 — las tablas, antes de crear la base de la prueba
from app.services import carpeta_del_gi as cg
from app.services.dictamen_pdf import LIMITE_DEL_INDICE, _portada_del_consolidado

try:
    import pymupdf as fitz  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover
    import fitz  # type: ignore[no-redef]

RAIZ = Path(__file__).resolve().parents[2]
GI = "GI-33-9901-2026"
FACTURA = "HUS0000990077"
ENTIDAD = "EPS DE PRUEBA S.A.S."
ESCRITO = (
    "<p>ESE HUS NO ACEPTA LA GLOSA. EL SERVICIO SE PRESTÓ CONFORME A LA ORDEN MÉDICA "
    "Y SE FACTURÓ CON LA TARIFA PACTADA.</p>"
)
HORA = datetime(2026, 11, 25, 15, 40, 0)


def _hoja(i, codigo, objetado, aceptado=0.0, respuesta="RE9502", renglones=1):
    return SimpleNamespace(
        id=7000 + i,
        factura=FACTURA,
        eps=ENTIDAD,
        tercero_nombre=None,
        eps_codigo=None,
        codigo_glosa=codigo,
        valor_objetado=objetado,
        valor_aceptado=aceptado,
        codigo_respuesta=respuesta,
        renglones=renglones,
        paciente="",
        numero_radicado=None,
        dictamen=ESCRITO,
    )


def _paginas(pdf: bytes) -> list[str]:
    """El texto de cada hoja, con los espacios normalizados."""
    with pdfplumber.open(io.BytesIO(pdf)) as doc:
        return [re.sub(r"\s+", " ", p.extract_text() or "") for p in doc.pages]


def _portada(incluidos, faltantes=()) -> list[str]:
    return _paginas(
        _portada_del_consolidado(FACTURA, ENTIDAD, list(incluidos), list(faltantes), "GESTOR")
    )


# La factura de cuatro conceptos: uno aceptado en parte.
POCOS = [
    _hoja(1, "TA0801", 1_250_000),
    _hoja(2, "SO0101", 4_638_000),
    _hoja(3, "FA0201", 380_500, aceptado=80_500, respuesta="RE9702"),
    _hoja(4, "CL0301", 2_100_000),
]
CODIGOS = ["SO3601", "TA0201", "FA0101", "CO0701", "CL0201", "AU0201", "TA0801"]


def _muchos(n: int) -> list:
    """`n` hojas repartidas en los siete códigos; las AU0201 aceptan $ 10.000."""
    hojas = []
    for i in range(n):
        cod = CODIGOS[i % len(CODIGOS)]
        hojas.append(
            _hoja(
                i,
                cod,
                150_000 + 1_000 * i,
                aceptado=10_000 if cod == "AU0201" else 0.0,
                respuesta="RE9702" if cod == "AU0201" and i % 2 else "RE9502",
            )
        )
    return hojas


def _cop(v: float) -> str:
    return "$ " + f"{v:,.0f}".replace(",", ".")


# ── 1. La ficha de la respuesta ─────────────────────────────────────────────


class TestLaFichaDiceLoAceptado:
    def test_dice_lo_aceptado_y_lo_no_aceptado(self):
        tapa = _portada(POCOS)[0]
        assert "Valor que este documento responde $ 8.368.500" in tapa
        assert "Valor aceptado $ 80.500" in tapa
        assert "Valor no aceptado $ 8.288.000" in tapa

    def test_si_no_se_acepta_nada_lo_no_aceptado_es_todo(self):
        """MG-25: desde el motor no se acepta nada, ni parcial."""
        tapa = _portada([_hoja(1, "TA0801", 1_012_500)])[0]
        assert "Valor aceptado $ 0" in tapa
        assert "Valor no aceptado $ 1.012.500" in tapa

    def test_lo_no_aceptado_nunca_sale_negativo(self):
        tapa = _portada([_hoja(1, "TA0801", 100_000, aceptado=120_000)])[0]
        assert "Valor no aceptado $ 0" in tapa

    def test_una_hoja_vieja_sin_lo_aceptado_cuenta_cero(self):
        vieja = _hoja(1, "TA0801", 50_000)
        del vieja.valor_aceptado, vieja.renglones
        tapa = _portada([vieja])[0]
        assert "Valor aceptado $ 0" in tapa and "Valor no aceptado $ 50.000" in tapa

    def test_los_renglones_salen_solo_si_se_juntaron(self):
        """MG-24: los renglones con la misma respuesta van en una sola hoja."""
        assert "Renglones que responde" not in _portada(POCOS)[0]
        juntos = [_hoja(1, "CO0701", 75_000, renglones=3), _hoja(2, "CO0601", 20_000)]
        assert "Renglones que responde 4" in _portada(juntos)[0]

    def test_lo_que_falta_sigue_aparte(self):
        falta = {"codigo_glosa": "AU0101", "descripcion": "AUTORIZACION", "valor_objetado": 95_000}
        tapa = _portada(POCOS, [falta])[0]
        assert "Valor SIN responder $ 95.000" in tapa
        assert "Valor no aceptado $ 8.288.000" in tapa, "Lo que falta no es lo no aceptado."


# ── 2. Pocos conceptos: uno por renglón ─────────────────────────────────────


class TestPocosConceptos:
    def test_uno_por_renglon_con_lo_aceptado_y_lo_no_aceptado(self):
        tapa = _portada(POCOS)[0]
        assert "CONCEPTOS RESPONDIDOS EN ESTE DOCUMENTO" in tapa
        assert "# Código Objetado Aceptado No aceptado Respuesta Consecutivo" in tapa
        assert "3 FA0201 $ 380.500 $ 80.500 $ 300.000 RE9702 GL-7003" in tapa

    def test_el_total_cuadra_con_la_ficha(self):
        assert "TOTAL $ 8.368.500 $ 80.500 $ 8.288.000" in _portada(POCOS)[0]

    def test_hasta_el_limite_van_uno_por_uno(self):
        tapa = " ".join(_portada(_muchos(LIMITE_DEL_INDICE)))
        assert "CONCEPTOS RESPONDIDOS EN ESTE DOCUMENTO" in tapa
        assert "RESUMEN POR CÓDIGO DE GLOSA" not in tapa


# ── 3. Muchos conceptos: por código de glosa ────────────────────────────────


class TestMuchosConceptos:
    @pytest.fixture(scope="class")
    def sesenta_y_seis(self):
        """Como la FAMISANAR subsidiado del 27-11: 66 conceptos."""
        return _muchos(66)

    def test_pasado_el_limite_se_agrupan_por_codigo(self):
        tapa = " ".join(_portada(_muchos(LIMITE_DEL_INDICE + 1)))
        assert "RESUMEN POR CÓDIGO DE GLOSA" in tapa
        assert "CONCEPTOS RESPONDIDOS EN ESTE DOCUMENTO" not in tapa

    def test_cabe_en_una_hoja(self, sesenta_y_seis):
        assert len(_portada(sesenta_y_seis)) == 1

    def test_cada_codigo_una_vez_con_su_suma(self, sesenta_y_seis):
        tapa = _portada(sesenta_y_seis)[0]
        for cod in CODIGOS:
            grupo = [h for h in sesenta_y_seis if h.codigo_glosa == cod]
            objetado = sum(h.valor_objetado for h in grupo)
            aceptado = sum(h.valor_aceptado for h in grupo)
            assert (
                f"{cod} {len(grupo)} {_cop(objetado)} {_cop(aceptado)} {_cop(objetado - aceptado)}"
                in tapa
            ), f"{cod} no sale con su suma."
            assert tapa.count(f"{cod} ") == 1

    def test_dice_todas_las_respuestas_del_codigo(self, sesenta_y_seis):
        assert "RE9502, RE9702" in _portada(sesenta_y_seis)[0]

    def test_el_total_cuadra_con_la_ficha(self, sesenta_y_seis):
        tapa = _portada(sesenta_y_seis)[0]
        objetado = sum(h.valor_objetado for h in sesenta_y_seis)
        aceptado = sum(h.valor_aceptado for h in sesenta_y_seis)
        assert f"Valor que este documento responde {_cop(objetado)}" in tapa
        assert f"TOTAL 66 {_cop(objetado)} {_cop(aceptado)} {_cop(objetado - aceptado)}" in tapa

    def test_una_factura_de_mil_renglones_cabe_en_la_caratula(self):
        """«si tenemos una factura con 1000 items»."""
        mil = _muchos(1000)
        paginas = _portada(mil)
        assert len(paginas) == 1
        assert "Conceptos en este documento 1.000" in paginas[0]
        assert "Son 1.000 hojas de respuesta" in paginas[0]


# ── 4. El consolidado del lote ya no se corta en 50 ─────────────────────────


@pytest.fixture
def db_session():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from app.database import Base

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


@pytest.fixture
def client(db_session, monkeypatch, tmp_path):
    from fastapi.testclient import TestClient

    from app.api.deps import get_usuario_actual
    from app.database import get_db
    from app.main import app
    from app.models.db import UsuarioRecord

    monkeypatch.setenv("CARPETA_DE_LOS_GI", str(tmp_path))
    yo = UsuarioRecord(id=1, email="coord@prueba.local", rol="COORDINADOR", activo=1)
    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: yo
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _glosa(db, **kw):
    from app.core.tz import ahora_utc
    from app.models.db import GlosaRecord

    base = dict(
        eps="PROTEGER EPS S.A.S.",
        factura="HUS0000574344",
        codigo_glosa="TA0101",
        valor_objetado=1_012_500.0,
        valor_aceptado=0.0,
        etapa="OBJECION",
        estado="RESPONDIDA",
        # Como la deja «Marcar radicada» desde el 25-11-2026 (tarea 50).
        workflow_state="RADICADA_EN_EPS",
        numero_radicado="NG-454-68001",
        creado_en=ahora_utc(),
    )
    base.update(kw)
    g = GlosaRecord(**base)
    db.add(g)
    db.commit()
    db.refresh(g)
    return g


class TestElTopeDelConsolidado:
    def test_mas_de_50_conceptos_ya_se_arma(self, client, db_session):
        ids = [
            _glosa(
                db_session,
                factura=FACTURA,
                codigo_glosa=CODIGOS[i % len(CODIGOS)],
                valor_objetado=10_000.0 + i,
                dictamen=ESCRITO,
                codigo_respuesta="RE9502",
                workflow_state="APROBADA",
            ).id
            for i in range(60)
        ]
        r = client.get("/glosas/lote/consolidado.pdf?ids=" + ",".join(map(str, ids)))
        assert r.status_code == 200, r.text[:300]
        paginas = _paginas(r.content)
        assert len(paginas) >= 61, "La carátula y una hoja por concepto."
        assert "Conceptos en este documento 60" in paginas[0]
        assert "RESUMEN POR CÓDIGO DE GLOSA" in paginas[0]

    def test_pasado_el_tope_se_dice_en_una_frase(self, client):
        ids = ",".join(str(i) for i in range(1, 1502))
        r = client.get("/glosas/lote/consolidado.pdf?ids=" + ids)
        assert r.status_code == 400
        assert r.json()["detail"] == (
            "Son 1.501 conceptos y el consolidado se arma con máximo 1.500 por vez."
        )


# ── 5. El resumen del GI ────────────────────────────────────────────────────


def _png(tono: int = 210) -> bytes:
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 320, 180), 0)
    pix.clear_with(tono)
    return pix.tobytes("png")


DOS_FACTURAS = [
    cg.FilaDelGI("HUS0000574344", "PROTEGER EPS S.A.S.", 1_012_500.0, 0.0),
    cg.FilaDelGI("HUS0000570392", "PROTEGER EPS S.A.S.", 500_000.0, 100_000.0),
]


class TestElResumenDelEnvio:
    def test_el_cuadro_de_los_totales_y_una_fila_por_factura(self):
        r = cg.resumen_del_envio(DOS_FACTURAS, set())
        assert r.cifras == [
            ("Facturas", "2"),
            ("Objetado", "$ 1.512.500"),
            ("Aceptado", "$ 100.000"),
            ("No aceptado", "$ 1.412.500"),
        ]
        assert r.columnas == ["#", "Factura", "Objetado", "Aceptado", "No aceptado"]
        assert r.filas == [
            ["1", "HUS0000574344", "$ 1.012.500", "$ 0", "$ 1.012.500"],
            ["2", "HUS0000570392", "$ 500.000", "$ 100.000", "$ 400.000"],
        ]
        assert r.total == ["", "TOTAL", "$ 1.512.500", "$ 100.000", "$ 1.412.500"]
        assert r.encabezado == "Entidad: PROTEGER EPS S.A.S."

    def test_con_una_sola_factura_el_detalle_no_repite_el_total(self):
        r = cg.resumen_del_envio(DOS_FACTURAS[:1], set())
        assert r.cifras[0] == ("Facturas", "1")
        assert r.total == []

    def test_lo_respondido_por_fuera_del_motor_es_sin_dato_y_no_cero(self):
        filas = [*DOS_FACTURAS, cg.FilaDelGI("HUS0000561111", "PROTEGER EPS S.A.S.", 300_000.0)]
        r = cg.resumen_del_envio(filas, set())
        assert r.filas[2] == ["3", "HUS0000561111", "$ 300.000", "sin dato", "sin dato"]
        # Lo objetado sí suma; lo aceptado y lo no aceptado, solo lo que se sabe.
        assert r.total == ["", "TOTAL", "$ 1.812.500", "$ 100.000", "$ 1.412.500"]

    def test_una_factura_de_soportes_que_el_motor_no_tiene_tambien_sale(self):
        r = cg.resumen_del_envio(DOS_FACTURAS, {"HUS574344", "HUS570392", "HUS569000"})
        assert len(r.filas) == 3, "La HUS574344 es la HUS0000574344: no se repite."
        assert r.filas[2] == ["3", "HUS569000", "sin dato", "sin dato", "sin dato"]

    def test_lo_sin_responder_va_en_su_columna_solo_si_hay(self):
        assert "Sin responder" not in cg.resumen_del_envio(DOS_FACTURAS, set()).columnas
        con = [cg.FilaDelGI(FACTURA, ENTIDAD, 95_000.0, 0.0, sin_responder=20_000.0)]
        r = cg.resumen_del_envio(con, set())
        assert r.columnas[-1] == "Sin responder"
        assert r.filas[0] == ["1", FACTURA, "$ 95.000", "$ 0", "$ 75.000", "$ 20.000"]
        assert r.cifras[-1] == ("Sin responder", "$ 20.000")

    def test_varias_entidades_se_nombran_todas(self):
        filas = [*DOS_FACTURAS, cg.FilaDelGI("HUS0000561111", "OTRA EPS", 1.0, 0.0)]
        r = cg.resumen_del_envio(filas, set())
        assert r.encabezado == "Entidades: OTRA EPS, PROTEGER EPS S.A.S."


class TestLaCaratulaDelPDFDelGI:
    def test_trae_el_resumen_del_envio(self, tmp_path):
        hecho = cg.agregar_a_la_carpeta(
            GI,
            "HUS0000574344",
            [("genesis.png", _png())],
            raiz=tmp_path,
            ahora=HORA,
            resumen=DOS_FACTURAS[:1],
        )
        paginas = _paginas(hecho.pdf.read_bytes())
        assert len(paginas) == hecho.hojas + 1, "La carátula cabe en una hoja."
        tapa = paginas[0]
        assert GI in tapa and "EVIDENCIAS DE LA RADICACIÓN ANTE LA ENTIDAD" in tapa
        assert "1 factura, 1 folio" in tapa
        assert "RESUMEN DEL ENVÍO" in tapa
        assert "Entidad: PROTEGER EPS S.A.S." in tapa
        assert "Facturas Objetado Aceptado No aceptado 1 $ 1.012.500 $ 0 $ 1.012.500" in tapa, (
            "El cuadro de los totales."
        )
        assert "DETALLE POR FACTURA" in tapa
        assert "1 HUS0000574344 $ 1.012.500 $ 0 $ 1.012.500" in tapa
        assert "TOTAL" not in tapa, "Con una factura, el cuadro ya dice el total."
        assert "Cada folio lleva el código del paquete" in tapa
        assert f"{GI} · HUS574344" in paginas[1]

    def test_debajo_del_cuadro_no_va_el_parrafo_de_notas(self, tmp_path):
        """Yesid, 25-11-2026, con la muestra de la carátula: «quitale este parrafo»
        (las notas de debajo del cuadro: de dónde salen los valores, qué es «sin
        responder» y qué es «sin dato»)."""
        filas = [
            *DOS_FACTURAS,
            cg.FilaDelGI("HUS0000561111", "PROTEGER EPS S.A.S.", 300_000.0),
            cg.FilaDelGI(FACTURA, ENTIDAD, 95_000.0, 0.0, sin_responder=20_000.0),
        ]
        hecho = cg.agregar_a_la_carpeta(
            GI,
            "HUS0000574344",
            [("genesis.png", _png())],
            raiz=tmp_path,
            ahora=HORA,
            resumen=filas,
        )
        tapa = _paginas(hecho.pdf.read_bytes())[0]
        # El cuadro, las cuatro facturas y su «sin dato» sí van.
        assert "RESUMEN DEL ENVÍO" in tapa and "DETALLE POR FACTURA" in tapa
        assert "HUS0000561111 $ 300.000 sin dato sin dato" in tapa
        for frase in (
            "Valores del motor de glosas",
            "No aceptado es lo que el hospital no acepta",
            "conceptos que no llevan respuesta en el motor",
            "lo da por aceptado",
            "«sin dato» en lo aceptado",
            "«sin dato» en lo objetado",
        ):
            assert frase not in tapa, f"Volvió el párrafo: «{frase}»."
        # El texto de abajo de la hoja es el de siempre en todos los GI, no es ese párrafo.
        assert "Cada folio lleva el código del paquete" in tapa

    def test_sin_resumen_la_caratula_es_la_de_siempre(self, tmp_path):
        """Los demás GI (`tools/carpeta_gi_gr.py`, el robot del Dispensario) no cambian."""
        hecho = cg.agregar_a_la_carpeta(
            GI, "HUS0000574344", [("genesis.png", _png())], raiz=tmp_path, ahora=HORA
        )
        tapa = _paginas(hecho.pdf.read_bytes())[0]
        assert "RESUMEN DEL ENVÍO" not in tapa
        assert "1 factura, 1 folio" in tapa

    def test_muchas_facturas_siguen_en_otra_hoja_y_no_corren_la_numeracion(self, tmp_path):
        filas = [
            cg.FilaDelGI(f"HUS00005{i:05d}", "PROTEGER EPS S.A.S.", 10_000.0 * i, 0.0)
            for i in range(1, 61)
        ]
        hecho = cg.agregar_a_la_carpeta(
            GI, "HUS0000500001", [("genesis.png", _png())], raiz=tmp_path, ahora=HORA, resumen=filas
        )
        paginas = _paginas(hecho.pdf.read_bytes())
        tapas = len(paginas) - hecho.hojas
        assert tapas >= 2, "60 facturas no caben en la primera hoja."
        # El total del envío va en la primera hoja, aunque el detalle siga.
        assert (
            "Facturas Objetado Aceptado No aceptado 60 $ 18.300.000 $ 0 $ 18.300.000"
            in (paginas[0])
        )
        for continuacion in paginas[1:tapas]:
            assert f"{GI} · resumen del envío (continuación)" in continuacion
            assert "# Factura Objetado Aceptado No aceptado" in continuacion
        assert "HUS0000500060 $ 600.000 $ 0 $ 600.000" in paginas[tapas - 1]
        assert "TOTAL $ 18.300.000 $ 0 $ 18.300.000" in paginas[tapas - 1]
        # Las hojas del trámite se numeran sin contar la carátula.
        assert "Página 1 de 1" in paginas[tapas]


# ── 6. Las filas del GI salen de la base ────────────────────────────────────


def _responder_con_conceptos(db):
    """Una glosa del libro con dos conceptos: uno contestado por el camino de verdad
    (`/analizar`) y otro sin respuesta."""
    from app.api.routers import analizar as router
    from app.models.db import ConceptoGlosaRecord, GlosaRecord
    from app.models.schemas import GlosaInput, GlosaResult

    libro = _glosa(
        db,
        eps=ENTIDAD,
        tercero_nombre=ENTIDAD,
        factura=FACTURA,
        codigo_glosa="CO0701",
        valor_objetado=70_000.0,
        etapa="INICIAL",
        numero_radicado="199000",
    )
    for cod, valor in (("CO0701", 50_000.0), ("CO0601", 20_000.0)):
        db.add(
            ConceptoGlosaRecord(
                glosa_id=libro.id,
                factura=FACTURA,
                codigo_glosa=cod,
                nombre_glosa="Cobertura",
                cups_codigo="890201",
                cups_descripcion="CONSULTA DE PRIMERA VEZ POR MEDICINA GENERAL",
                valor_objetado=valor,
                observacion_eps="SERVICIO NO CUBIERTO",
            )
        )
    db.commit()
    primero = (
        db.query(ConceptoGlosaRecord)
        .filter(ConceptoGlosaRecord.glosa_id == libro.id)
        .order_by(ConceptoGlosaRecord.id)
        .first()
    )
    resultado = GlosaResult(
        tipo="RESPUESTA RE9502",
        resumen="defensa",
        dictamen=ESCRITO,
        codigo_glosa="CO0701",
        valor_objetado="$ 50.000",
        paciente="",
        mensaje_tiempo="",
        color_tiempo="",
        verificacion_citas={"verificado": True, "total_citas": 0, "issues": []},
    )
    data = GlosaInput(
        eps=ENTIDAD, etapa="INICIAL", tabla_excel="CO0701 - X", numero_factura=FACTURA,
        valor_aceptado="0",
    )  # fmt: skip
    usuario = SimpleNamespace(id=7, email="gestor@prueba.local", nombre="GESTOR", rol="AUDITOR")
    asyncio.run(
        router._persistir_y_responder(
            db, resultado, ENTIDAD, "INICIAL", "0", "CO0701 - X", "", FACTURA, None, data,
            usuario, "prueba-mg27", concepto_id=str(primero.id),
        )
    )  # fmt: skip
    return db.get(GlosaRecord, libro.id)


class TestLasFilasDelGI:
    def test_la_glosa_de_ahora_y_las_que_ya_llevan_el_gi(self, db_session):
        ahora = _glosa(db_session)
        _glosa(
            db_session,
            factura="HUS0000570392",
            valor_objetado=500_000.0,
            valor_aceptado=100_000.0,
            radicado_observacion=f"Radicada por correo | {GI}",
        )
        _glosa(db_session, factura="HUS0000560000", radicado_observacion="GI-33-9902-2026")
        filas = cg.filas_del_gi(db_session, GI, ahora)
        assert [(f.factura, f.objetado, f.aceptado) for f in filas] == [
            ("HUS0000570392", 500_000.0, 100_000.0),
            ("HUS0000574344", 1_012_500.0, 0.0),
        ]
        assert {f.entidad for f in filas} == {"PROTEGER EPS S.A.S."}

    def test_la_que_paso_a_otro_gi_no_entra_aunque_su_observacion_nombre_este(self, db_session):
        """17-12-2026, GI-33-5881-2026: la HUS0000585876 de FOMAG pasó al GI-33-5883-2026
        con `corregir_el_gi.py`, y su observación quedó diciendo «la ventana tenía el
        GI-33-5881-2026». La carátula del 5881 la contaba: «2 facturas, 77 folios» y un
        resumen de 3. Manda el GI con que quedó radicada."""
        ahora = _glosa(db_session)
        _glosa(
            db_session,
            eps="FIDEICOMISOS PATRIMONIOS AUTONOMOS FIDUCIARIA LA PREVISORA S.A.",
            factura="HUS0000585876",
            valor_objetado=89_900.0,
            numero_radicado="GI-33-9905-2026",
            radicado_observacion=f"GI corregido el 17-12-2026: la ventana tenía el {GI}.",
        )
        filas = cg.filas_del_gi(db_session, GI, ahora)
        assert [f.factura for f in filas] == ["HUS0000574344"]
        # En la carátula de su GI sí sale.
        otro = cg.filas_del_gi(db_session, "GI-33-9905-2026", ahora)
        assert "HUS0000585876" in [f.factura for f in otro]

    @pytest.mark.parametrize(
        "numero,gi,de_otro",
        [
            ("GI-33-5883-2026", "GI-33-5881-2026", True),
            ("GR-19-2236-2026", "GI-33-5881-2026", True),
            ("GI-33-5881-2026", "GI-33-5881-2026", False),
            ("gi-33-5881-2026 ", "GI-33-5881-2026", False),
            ("SIMED-582761", "GI-33-5881-2026", False),
            ("NG-454-68001", "GI-33-5881-2026", False),
            (None, "GI-33-5881-2026", False),
            ("", "GI-33-5881-2026", False),
        ],
    )
    def test_que_es_ser_de_otro_gi(self, numero, gi, de_otro):
        """Un número de portal (SIMED, Horus, NG) no es un GI: esa glosa sí puede ser del
        GI que nombra su observación, que es donde lo anota «Carpeta del GI»."""
        assert cg.es_de_otro_gi(numero, gi) is de_otro

    def test_la_radicada_sin_respuesta_en_el_motor_no_dice_cero(self, db_session):
        """P-238: se marcó radicada con el motivo, sin escrito en el motor."""
        g = _glosa(
            db_session,
            radicado_observacion="Sin respuesta en el motor. Motivo: se respondió por fuera",
        )
        (fila,) = cg.filas_del_gi(db_session, GI, g)
        assert fila.objetado == 1_012_500.0 and fila.aceptado is None

    def test_la_glosa_del_libro_suma_sus_conceptos(self, db_session):
        libro = _responder_con_conceptos(db_session)
        (fila,) = cg.filas_del_gi(db_session, GI, libro)
        assert fila.factura == FACTURA and fila.entidad == ENTIDAD
        assert fila.objetado == 70_000.0, "Lo respondido y lo que falta."
        assert fila.aceptado == 0.0
        assert fila.sin_responder == 20_000.0


# ── 7. La ruta y la pantalla ────────────────────────────────────────────────


def _subir(client, glosa_id):
    return client.post(
        f"/glosas/{glosa_id}/carpeta-gi",
        data={"consecutivo": GI},
        files=[("archivos", ("genesis.png", _png(), "image/png"))],
    )


def _pdf_del_zip(r) -> list[str]:
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        return _paginas(z.read(f"{GI}/{GI}.pdf"))


class TestLaRuta:
    def test_la_caratula_del_gi_trae_sus_facturas(self, client, db_session):
        _glosa(
            db_session,
            factura="HUS0000570392",
            valor_objetado=500_000.0,
            valor_aceptado=100_000.0,
            radicado_observacion=GI,
        )
        g = _glosa(db_session)
        r = _subir(client, g.id)
        assert r.status_code == 200, r.text[:300]
        assert r.headers["x-sin-resumen-gi"] == ""
        tapa = _pdf_del_zip(r)[0]
        assert "RESUMEN DEL ENVÍO" in tapa
        assert "2 $ 1.512.500 $ 100.000 $ 1.412.500" in tapa, "El cuadro de los totales."
        assert "HUS0000570392 $ 500.000 $ 100.000 $ 400.000" in tapa
        assert "HUS0000574344 $ 1.012.500 $ 0 $ 1.012.500" in tapa
        assert "TOTAL $ 1.512.500 $ 100.000 $ 1.412.500" in tapa

    def test_si_el_resumen_falla_la_carpeta_igual_se_arma_y_se_dice(
        self, client, db_session, monkeypatch
    ):
        def falla(*a, **k):
            raise RuntimeError("prueba")

        monkeypatch.setattr(cg, "filas_del_gi", falla)
        g = _glosa(db_session)
        r = _subir(client, g.id)
        assert r.status_code == 200, r.text[:300]
        aviso = unquote(r.headers["x-sin-resumen-gi"])
        assert "salió sin el resumen de valores" in aviso and "RuntimeError" in aviso
        assert "RESUMEN DEL ENVÍO" not in _pdf_del_zip(r)[0]
        db_session.refresh(g)
        assert GI in (g.radicado_observacion or "")


class TestLaBandeja:
    def test_dice_si_la_caratula_salio_sin_el_resumen(self):
        bandeja = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")
        bloque = bandeja[bandeja.index("function armarCarpetaDelGI(") :][:2500]
        assert "X-Sin-Resumen-GI" in bloque
        assert "decodeURIComponent(sinResumen)" in bloque
