"""El sello de la evidencia se guarda por ítem (F2 del plan único, PU-32).

Lo que se cuida:
  · `veredicto_guardado.guardar` deja el sello en la glosa del análisis, con lo que
    trajo el análisis; si no se puede armar, la glosa queda sin sello;
  · `pasar_al_concepto` lo pasa al ítem con la huella del escrito calificado;
  · si el escrito cambia después, el sello del ítem dice «el escrito cambió»;
  · un re-análisis que deja el mismo escrito pone el sello nuevo;
  · el oyente de la sesión lo pasa cuando solo cambia el veredicto;
  · los ítems sin sello (los de antes de F2) y sin escrito lo dicen.

Las facturas, los escritos y los archivos son de juguete.
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_utc
from app.database import Base
from app.models.db import ConceptoGlosaRecord, GlosaRecord
from app.services import respuesta_del_concepto as rc
from app.services import veredicto_guardado as vg

ESCRITO = (
    "<p>Se responde la glosa SO0101 con lo que consta en la epicrisis, folio 3 del PDF "
    "radicado: el servicio se prestó como se facturó. Resolución 2284 de 2023.</p>" * 3
)


def _resultado(*, refutado=False, hallado=True):
    hallazgos = (
        [{"tipo": "FOLIO_INVENTADO", "severidad": "ALTA", "cita": "FOLIO 99"}] if refutado else []
    )
    return SimpleNamespace(
        bloqueado_para_radicar=False,
        motivos_bloqueo=[],
        faltan_datos=[],
        verificacion_citas={"total_citas": 2, "ok": 2, "issues": hallazgos, "verificado": True},
        soportes_citados={
            "pdf_en_el_servidor": 1,
            "pdf_leidos": 1,
            "citas": [
                {
                    "documento": "LA EPICRISIS",
                    "hallado": hallado,
                    "archivo": "FACTURA_PRUEBA_EPI.pdf" if hallado else None,
                    "pagina": 3 if hallado else None,
                    "oracion": "Según la epicrisis, folio 3…",
                }
            ],
        },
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


def _libro_y_concepto(db):
    libro = GlosaRecord(
        eps="EPS DE PRUEBA",
        factura="HUS0000990501",
        codigo_glosa="SO0101",
        valor_objetado=100000,
        estado="RADICADA",
        creado_en=ahora_utc(),
    )
    db.add(libro)
    db.flush()
    concepto = ConceptoGlosaRecord(
        glosa_id=libro.id, factura=libro.factura, codigo_glosa="SO0101", valor_objetado=100000
    )
    db.add(concepto)
    db.commit()
    return libro, concepto


def _analisis(concepto, resultado, escrito=ESCRITO) -> GlosaRecord:
    g = GlosaRecord(
        eps="EPS DE PRUEBA",
        factura=concepto.factura,
        codigo_glosa="SO0101",
        valor_objetado=100000,
        estado="RESPONDIDA",
        dictamen=escrito,
        creado_en=ahora_utc(),
    )
    vg.guardar(g, resultado, escrito)
    return g


class TestElSelloEnLaGlosaDelAnalisis:
    def test_guardar_deja_el_sello_con_lo_que_trajo_el_analisis(self, db):
        _, concepto = _libro_y_concepto(db)
        g = _analisis(concepto, _resultado())
        sello = json.loads(g.veredicto_sello)
        assert sello["estado"] == vg.VERIFICADO
        assert sello["soportes"][0]["archivo"] == "FACTURA_PRUEBA_EPI.pdf"

    def test_sin_veredicto_del_analisis_no_hay_sello(self):
        g = SimpleNamespace(codigo_glosa="SO0101", veredicto_sello=None)
        vg.guardar(g, SimpleNamespace(bloqueado_para_radicar=None), ESCRITO)
        assert g.veredicto_sello is None

    def test_si_el_sello_no_se_puede_armar_la_glosa_queda_sin_sello(self, monkeypatch, caplog):
        def revienta(*_a, **_k):
            raise RuntimeError("regla de prueba rota")

        monkeypatch.setattr(vg, "sello_de_la_evidencia", revienta)
        g = SimpleNamespace(id=7, codigo_glosa="SO0101", veredicto_sello="{}")
        vg.guardar(g, _resultado(), ESCRITO)
        assert g.veredicto_sello is None
        assert g.veredicto_radicar == vg.LISTO  # el veredicto de siempre no se toca


class TestElSelloPasaAlItem:
    def test_pasar_al_concepto_lleva_el_sello_con_su_huella(self, db):
        _, concepto = _libro_y_concepto(db)
        g = _analisis(concepto, _resultado())
        assert rc.pasar_al_concepto(g, concepto) is True
        assert concepto.sello_evidencia == vg.VERIFICADO
        assert concepto.sello_huella == vg.huella(ESCRITO)
        leido = vg.leer_sello(concepto)
        assert leido["estado"] == vg.VERIFICADO
        assert leido["soportes"] == [
            {"documento": "LA EPICRISIS", "archivo": "FACTURA_PRUEBA_EPI.pdf", "pagina": 3}
        ]
        assert leido["sellado_en"]

    def test_el_refutado_pasa_tal_cual(self, db):
        _, concepto = _libro_y_concepto(db)
        g = _analisis(concepto, _resultado(refutado=True))
        rc.pasar_al_concepto(g, concepto)
        leido = vg.leer_sello(concepto)
        assert leido["estado"] == vg.REFUTADO
        assert "«FOLIO 99»" in leido["motivo"]

    def test_si_el_escrito_cambia_despues_el_sello_ya_no_vale(self, db):
        _, concepto = _libro_y_concepto(db)
        g = _analisis(concepto, _resultado())
        rc.pasar_al_concepto(g, concepto)
        g.dictamen = ESCRITO.replace("folio 3", "folio 4")  # editado a mano, sin re-analizar
        rc.pasar_al_concepto(g, concepto)
        leido = vg.leer_sello(concepto)
        assert leido["estado"] == vg.ESCRITO_CAMBIO
        assert leido["sello_anterior"] == vg.VERIFICADO
        assert "cambió" in leido["motivo"]

    def test_el_mismo_escrito_calificado_otra_vez_lleva_el_sello_nuevo(self, db):
        _, concepto = _libro_y_concepto(db)
        g = _analisis(concepto, _resultado(hallado=False))
        rc.pasar_al_concepto(g, concepto)
        assert vg.leer_sello(concepto)["estado"] == vg.NO_VERIFICADO
        vg.guardar(g, _resultado(), ESCRITO)  # re-análisis: el mismo escrito, ya con el PDF
        assert rc.pasar_al_concepto(g, concepto) is True
        assert vg.leer_sello(concepto)["estado"] == vg.VERIFICADO
        assert rc.pasar_al_concepto(g, concepto) is False  # nada más que cambiar

    def test_el_oyente_pasa_el_sello_cuando_solo_cambia_el_veredicto(self, db):
        _, concepto = _libro_y_concepto(db)
        g = _analisis(concepto, _resultado(hallado=False))
        g.responde_concepto_id = concepto.id
        db.add(g)
        db.commit()
        db.refresh(concepto)
        assert vg.leer_sello(concepto)["estado"] == vg.NO_VERIFICADO
        vg.guardar(g, _resultado(), ESCRITO)  # mismo escrito: solo cambia el veredicto
        db.commit()
        db.refresh(concepto)
        assert vg.leer_sello(concepto)["estado"] == vg.VERIFICADO


class TestLosItemsSinSello:
    def test_el_item_de_antes_de_f2_dice_sin_sello(self):
        concepto = SimpleNamespace(dictamen_html=ESCRITO, sello_evidencia=None, sello_en=None)
        leido = vg.leer_sello(concepto)
        assert leido["estado"] == vg.SIN_SELLO
        assert "antes del 02-12-2026" in leido["motivo"]

    def test_el_item_sin_escrito_dice_que_no_lo_tiene(self):
        concepto = SimpleNamespace(dictamen_html="", sello_evidencia=vg.VERIFICADO, sello_en=None)
        leido = vg.leer_sello(concepto)
        assert leido["estado"] == vg.SIN_SELLO
        assert leido["motivo"] == "Todavía no tiene escrito."

    def test_la_glosa_sin_sello_no_toca_el_del_item(self):
        concepto = SimpleNamespace(
            sello_evidencia=vg.VERIFICADO,
            sello_motivo="m",
            sello_soportes=None,
            sello_huella="h",
        )
        glosa = SimpleNamespace(veredicto_sello=None, veredicto_huella="otra")
        assert vg.sellar_el_concepto(concepto, glosa) is False
        assert concepto.sello_evidencia == vg.VERIFICADO
