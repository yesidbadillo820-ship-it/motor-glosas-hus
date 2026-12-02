"""El robot de FOMAG, del lado del motor (G-59, 27-11-2026).

Yesid, con la HUS0000580849 abierta en Horus: «LA IDEA ES QUE DESDE EL MOTOR LO
HAGAMOS PARA QUE QUEDE DE UNA VEZ EN EL MOTOR» y «nunca dije que ibamos a poner a
mano le dije desde el motor hacer todo».

En Horus el robot ESCRIBE la respuesta: cada servicio glosado es un renglón con su
código de respuesta, su escrito, lo aceptado, lo no aceptado y el PDF. Aquí se
prueba lo que el motor le entrega:

1. un renglón por concepto, con lo último que se respondió en él, en texto y sin
   los avisos internos (lo mismo que «Copiar texto»);
2. lo que no se manda a medias: el renglón sin escrito o sin código, y el escrito
   de la factura que junta varios códigos o acepta plata sin decir de qué renglón;
3. la cola: FOMAG entra PENDIENTE y el reclamo lleva los renglones;
4. las dos puertas del agente: el ensayo (no toca el libro) y el PDF radicable.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings
from app.database import Base, get_db
from app.models.db import (
    RAD_PENDIENTE,
    ConceptoGlosaRecord,
    GlosaRecord,
    RadicacionEpsRecord,
)
from app.services import radicacion_eps as svc
from app.services import respuesta_del_concepto as rdc
from app.utils.html_a_texto import escrito_para_la_entidad

TOKEN_AGENTE = "token-del-agente-para-pruebas-0123456789"

ESCRITO_TA = (
    "<div><p>ESE HUS NO ACEPTA LA GLOSA TA0201 por $ 117.300. El servicio se prestó y "
    "la entidad no dice qué valor reconoce ni cómo lo calculó; una glosa de tarifa "
    "solo puede recaer sobre la diferencia.</p><p>Se solicita el levantamiento total "
    "y, en su defecto, la mesa de conciliación.</p></div>"
)
#: Un recuadro de trabajo del motor: es para el gestor y no sale del hospital.
RECUADRO_INTERNO = (
    '<div style="border:1px solid #b45309">⚠ Tarifa pactada encontrada: revise el '
    "anexo antes de radicar.</div>"
)
ESCRITO_FA = (
    "<div><p>ESE HUS NO ACEPTA LA GLOSA FA0105 por $ 4.700. La glucometría se ordenó "
    "y se registró en la hoja de enfermería; no es una actividad de la estancia.</p></div>"
)


@pytest.fixture
def db():
    eng = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    s = sessionmaker(bind=eng)()
    try:
        yield s
    finally:
        s.close()
        eng.dispose()


@pytest.fixture
def cliente(db, monkeypatch):
    from app.main import app

    monkeypatch.setenv("AGENTE_LOTES_TOKEN", TOKEN_AGENTE)
    get_settings.cache_clear()
    app.dependency_overrides[get_db] = lambda: db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()
        get_settings.cache_clear()


AGENTE = {"X-Agente-Token": TOKEN_AGENTE}


def _libro(db, **kw) -> GlosaRecord:
    """La glosa del libro de una factura de FOMAG (como la deja la importación)."""
    base = dict(
        eps="FOMAG",
        factura="HUS0000580849",
        codigo_glosa="TA0201",
        etapa="INICIAL",
        valor_objetado=117300.0,
        estado="PENDIENTE",
        workflow_state="RESPONDIDA",
        dictamen=None,
    )
    base.update(kw)
    g = GlosaRecord(**base)
    db.add(g)
    db.commit()
    return g


def _concepto(
    db, libro, *, codigo, cups, desc, valor, escrito=None, respuesta="RE9901", aceptado=0.0
):
    """Un concepto (renglón del DGH) y, si se contestó, la glosa que lo contesta."""
    c = ConceptoGlosaRecord(
        glosa_id=libro.id,
        factura=libro.factura,
        codigo_glosa=codigo,
        cups_codigo=cups,
        cups_descripcion=desc,
        valor_objetado=valor,
        dictamen_html=escrito,
        respondido_en=datetime.now(timezone.utc) if escrito else None,
    )
    db.add(c)
    db.commit()
    if escrito:
        db.add(
            GlosaRecord(
                eps=libro.eps,
                factura=libro.factura,
                codigo_glosa=codigo,
                valor_objetado=valor,
                valor_aceptado=aceptado,
                codigo_respuesta=respuesta,
                dictamen=escrito,
                workflow_state="DUPLICADA_OCULTA",
                responde_concepto_id=c.id,
            )
        )
        db.commit()
    return c


# ══════════════════════════════════════════════════════════════════════════
#  1) Un renglón por concepto, con lo último que se respondió
# ══════════════════════════════════════════════════════════════════════════


class TestLosRenglonesDelPortal:
    def test_la_hus0000580849_un_renglon_con_su_escrito_y_su_codigo(self, db):
        libro = _libro(db)
        _concepto(
            db,
            libro,
            codigo="TA0201",
            cups="890282H",
            desc="CONSULTA DE PRIMERA VEZ POR ESPECIALISTA EN OTORRINOLARINGOLOGIA",
            valor=117300.0,
            escrito=ESCRITO_TA + RECUADRO_INTERNO,
        )
        (r,) = rdc.renglones_para_el_portal(db, libro)
        assert r["codigo_glosa"] == "TA0201" and r["servicio"] == "890282H"
        assert r["valor_objetado"] == 117300.0 and r["valor_aceptado"] == 0.0
        assert r["codigo_respuesta"] == "RE9901" and r["motivo"] == ""
        # Lo mismo que se lleva «Copiar texto»: sin el recuadro de trabajo.
        assert r["texto"] == escrito_para_la_entidad(ESCRITO_TA + RECUADRO_INTERNO)
        assert "NO ACEPTA LA GLOSA TA0201" in r["texto"]
        assert "Tarifa pactada encontrada" not in r["texto"]
        assert rdc.motivo_de_los_renglones([r]) is None

    def test_varios_conceptos_cada_uno_con_lo_suyo_y_en_su_orden(self, db):
        libro = _libro(db, valor_objetado=122000.0)
        _concepto(
            db,
            libro,
            codigo="TA0201",
            cups="890282H",
            desc="CONSULTA",
            valor=117300.0,
            escrito=ESCRITO_TA,
        )
        _concepto(
            db,
            libro,
            codigo="FA0105",
            cups="903883H",
            desc="GLUCOSA SEMIAUTOMATIZADA [GLUCOMETRÍA]",
            valor=4700.0,
            escrito=ESCRITO_FA,
            respuesta="RE9602",
        )
        r1, r2 = rdc.renglones_para_el_portal(db, libro)
        assert (r1["codigo_glosa"], r1["codigo_respuesta"]) == ("TA0201", "RE9901")
        assert (r2["codigo_glosa"], r2["codigo_respuesta"]) == ("FA0105", "RE9602")
        assert "TA0201" in r1["texto"] and "FA0105" in r2["texto"]

    def test_el_concepto_sin_respuesta_frena_la_factura_y_dice_cual(self, db):
        libro = _libro(db)
        _concepto(
            db,
            libro,
            codigo="TA0201",
            cups="890282H",
            desc="CONSULTA",
            valor=117300.0,
            escrito=ESCRITO_TA,
        )
        _concepto(db, libro, codigo="FA0105", cups="903883H", desc="GLUCOMETRIA", valor=4700.0)
        renglones = rdc.renglones_para_el_portal(db, libro)
        assert renglones[1]["texto"] == "" and "no tiene respuesta" in renglones[1]["motivo"]
        motivo = rdc.motivo_de_los_renglones(renglones)
        assert "FA0105 903883H $ 4.700" in motivo and "a medias" in motivo

    def test_sin_codigo_de_respuesta_no_se_adivina(self, db):
        libro = _libro(db)
        _concepto(
            db,
            libro,
            codigo="TA0201",
            cups="890282H",
            desc="CONSULTA",
            valor=117300.0,
            escrito=ESCRITO_TA,
            respuesta=None,
        )
        (r,) = rdc.renglones_para_el_portal(db, libro)
        assert r["codigo_respuesta"] == "" and "código de respuesta" in r["motivo"]

    def test_la_glosa_sin_conceptos_es_un_solo_renglon_con_su_escrito(self, db):
        libro = _libro(db, dictamen=ESCRITO_TA, codigo_respuesta="RE9901", cups_servicio="890282H")
        (r,) = rdc.renglones_para_el_portal(db, libro)
        assert r["concepto_id"] is None and r["servicio"] == "890282H"
        assert r["codigo_respuesta"] == "RE9901" and "TA0201" in r["texto"]

    def test_el_escrito_de_la_factura_va_a_sus_conceptos_si_son_de_un_codigo(self, db):
        libro = _libro(
            db,
            dictamen=ESCRITO_TA,
            codigo_respuesta="RE9901",
            dictamen_generado_en=datetime.now(timezone.utc),
        )
        _concepto(db, libro, codigo="TA0201", cups="890282H", desc="CONSULTA", valor=58650.0)
        _concepto(
            db, libro, codigo="TA0201", cups="890283H", desc="CONSULTA PEDIATRIA", valor=58650.0
        )
        renglones = rdc.renglones_para_el_portal(db, libro)
        assert [r["servicio"] for r in renglones] == ["890282H", "890283H"]
        assert all(r["texto"] and r["codigo_respuesta"] == "RE9901" for r in renglones)

    def test_el_escrito_de_la_factura_con_varios_codigos_no_se_parte_a_ojo(self, db):
        libro = _libro(db, dictamen=ESCRITO_TA, codigo_respuesta="RE9901")
        _concepto(db, libro, codigo="TA0201", cups="890282H", desc="CONSULTA", valor=117300.0)
        _concepto(db, libro, codigo="FA0105", cups="903883H", desc="GLUCOMETRIA", valor=4700.0)
        renglones = rdc.renglones_para_el_portal(db, libro)
        assert all(r["texto"] == "" for r in renglones)
        assert "junta varios códigos" in rdc.motivo_de_los_renglones(renglones)

    def test_el_escrito_de_la_factura_que_acepta_plata_no_se_reparte(self, db):
        libro = _libro(db, dictamen=ESCRITO_TA, codigo_respuesta="RE9801", valor_aceptado=5000.0)
        _concepto(db, libro, codigo="TA0201", cups="890282H", desc="CONSULTA", valor=58650.0)
        _concepto(db, libro, codigo="TA0201", cups="890283H", desc="CONSULTA", valor=58650.0)
        motivo = rdc.motivo_de_los_renglones(rdc.renglones_para_el_portal(db, libro))
        assert "acepta plata" in motivo

    def test_el_escrito_mas_nuevo_del_concepto_manda_sobre_el_de_la_factura(self, db):
        """«siempre dejar el concepto mas reciente» (PN-82)."""
        antes = datetime.now(timezone.utc) - timedelta(days=10)
        libro = _libro(
            db, dictamen=ESCRITO_FA, codigo_respuesta="RE9602", dictamen_generado_en=antes
        )
        _concepto(
            db,
            libro,
            codigo="TA0201",
            cups="890282H",
            desc="CONSULTA",
            valor=117300.0,
            escrito=ESCRITO_TA,
        )
        (r,) = rdc.renglones_para_el_portal(db, libro)
        assert "TA0201" in r["texto"] and r["codigo_respuesta"] == "RE9901"


# ══════════════════════════════════════════════════════════════════════════
#  2) La cola: FOMAG entra, y a medias no
# ══════════════════════════════════════════════════════════════════════════


class TestLaColaDeFomag:
    def test_fomag_completa_entra_pendiente_y_el_reclamo_lleva_los_renglones(self, db):
        libro = _libro(db)
        _concepto(
            db,
            libro,
            codigo="TA0201",
            cups="890282H",
            desc="CONSULTA",
            valor=117300.0,
            escrito=ESCRITO_TA,
        )
        parte = svc.encolar(db, [libro.id])
        assert parte["encoladas"] == 1 and not parte["rechazadas"]
        fila = svc.reclamar_una(db, "FOMAG", equipo="PC-CARTERA")
        assert fila["portal"] == "FOMAG" and fila["glosa_id"] == libro.id
        (r,) = fila["renglones"]
        assert r["codigo_respuesta"] == "RE9901" and "TA0201" in r["texto"]

    def test_a_medias_no_entra_y_dice_que_renglon_falta(self, db):
        libro = _libro(db)
        _concepto(
            db,
            libro,
            codigo="TA0201",
            cups="890282H",
            desc="CONSULTA",
            valor=117300.0,
            escrito=ESCRITO_TA,
        )
        _concepto(db, libro, codigo="FA0105", cups="903883H", desc="GLUCOMETRIA", valor=4700.0)
        parte = svc.encolar(db, [libro.id])
        assert parte["encoladas"] == 0
        assert "FA0105" in parte["rechazadas"][0]["motivo"]
        assert db.query(RadicacionEpsRecord).count() == 0

    def test_los_demas_portales_no_cambian_lo_que_reciben(self, db):
        g = _libro(
            db,
            eps="COOSALUD EPS-S",
            factura="HUS940001",
            dictamen=ESCRITO_TA,
            codigo_respuesta="RE9901",
        )
        svc.encolar(db, [g.id])
        fila = svc.reclamar_una(db, "COOSALUD", equipo="PC")
        assert "renglones" not in fila and fila["codigo_respuesta"] == "RE9901"


# ══════════════════════════════════════════════════════════════════════════
#  3) Las dos puertas del agente
# ══════════════════════════════════════════════════════════════════════════


class TestLasPuertasDelAgente:
    def test_el_ensayo_trae_los_renglones_y_no_toca_el_libro(self, cliente, db):
        libro = _libro(db)
        _concepto(
            db,
            libro,
            codigo="TA0201",
            cups="890282H",
            desc="CONSULTA",
            valor=117300.0,
            escrito=ESCRITO_TA,
        )
        # Horus escribe la factura sin los ceros: el motor la reconoce igual.
        r = cliente.get(
            "/radicacion/portal/ensayo",
            params={"factura": "HUS580849", "portal": "FOMAG"},
            headers=AGENTE,
        )
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["glosa_id"] == libro.id and d["motivo"] == "" and d["estado"] == "RESPONDIDA"
        assert d["renglones"][0]["codigo_respuesta"] == "RE9901"
        # No reclamó nada ni contó un intento.
        assert db.query(RadicacionEpsRecord).count() == 0
        db.expire_all()
        assert db.get(GlosaRecord, libro.id).workflow_state == "RESPONDIDA"

    def test_el_ensayo_dice_por_que_hoy_no_se_radicaria(self, cliente, db):
        params = {"factura": "HUS0000580849", "portal": "FOMAG"}
        libro = _libro(db)
        sin_nada = _concepto(
            db, libro, codigo="TA0201", cups="890282H", desc="CONSULTA", valor=117300.0
        )
        d = cliente.get("/radicacion/portal/ensayo", params=params, headers=AGENTE).json()
        assert d["motivo"] == "No tiene dictamen: no hay nada que radicar."
        # Contestado uno de dos: dice cuál falta.
        _concepto(
            db,
            libro,
            codigo="FA0105",
            cups="903883H",
            desc="GLUCOMETRIA",
            valor=4700.0,
            escrito=ESCRITO_FA,
        )
        d = cliente.get("/radicacion/portal/ensayo", params=params, headers=AGENTE).json()
        # Lo dice como la Bandeja: el veredicto de la factura es el de sus conceptos.
        assert "Concepto 1 (TA0201)" in d["motivo"] and "no tiene respuesta" in d["motivo"]
        assert sin_nada.dictamen_html is None


class TestLaPantallaOfreceLaDeFomagContestadaPorConceptos:
    """PN-82 deja el escrito en los conceptos y el letrero de la importación en la
    glosa del libro. La pantalla de radicar no la ofrecía, y al mandarla decía «No
    tiene dictamen». Donde el robot escribe la respuesta (FOMAG) ya sale; en los
    demás portales sigue como estaba, porque ahí el robot solo cierra."""

    def test_fomag_sale_y_coosalud_no(self, db):
        fomag = _libro(db, dictamen="Glosa importada desde recepción. Pendiente de análisis.")
        _concepto(
            db,
            fomag,
            codigo="TA0201",
            cups="890282H",
            desc="CONSULTA",
            valor=117300.0,
            escrito=ESCRITO_TA,
        )
        coosalud = _libro(
            db,
            eps="COOSALUD EPS-S",
            factura="HUS0000580850",
            dictamen="Glosa importada desde recepción. Pendiente de análisis.",
        )
        _concepto(
            db,
            coosalud,
            codigo="TA0201",
            cups="890282H",
            desc="CONSULTA",
            valor=117300.0,
            escrito=ESCRITO_TA,
        )
        d = svc.listas_para_radicar(db)
        assert [g["glosa_id"] for g in d["glosas"]] == [fomag.id]
        assert d["glosas"][0]["portal"] == "FOMAG" and d["glosas"][0]["automatizable"] is True
        assert svc.motivo_no_radicable(db, fomag) is None
        assert (
            svc.motivo_no_radicable(db, coosalud) == "No tiene dictamen: no hay nada que radicar."
        )

    def test_el_veredicto_no_listo_de_sus_conceptos_la_frena(self, db):
        from app.services import veredicto_guardado

        libro = _libro(db)
        _concepto(
            db,
            libro,
            codigo="TA0201",
            cups="890282H",
            desc="CONSULTA",
            valor=117300.0,
            escrito=ESCRITO_TA,
        )
        libro.veredicto_radicar = veredicto_guardado.NO_LISTO
        libro.veredicto_motivos = (
            '["Concepto 1 (TA0201): el escrito acepta lo que la glosa objeta."]'
        )
        libro.veredicto_huella = veredicto_guardado.huella(libro.dictamen)
        db.commit()
        motivo = svc.motivo_no_radicable(db, libro)
        assert motivo.startswith("El motor la dejó NO LISTO: Concepto 1 (TA0201)")

    def test_el_ensayo_no_toma_la_copia_que_contesta_un_concepto(self, cliente, db):
        libro = _libro(db)
        _concepto(
            db,
            libro,
            codigo="TA0201",
            cups="890282H",
            desc="CONSULTA",
            valor=117300.0,
            escrito=ESCRITO_TA,
        )
        d = cliente.get(
            "/radicacion/portal/ensayo",
            params={"factura": "HUS580849", "portal": "FOMAG"},
            headers=AGENTE,
        ).json()
        assert d["glosa_id"] == libro.id  # la del libro, no la copia oculta

    def test_el_ensayo_de_una_factura_que_no_existe_es_404(self, cliente, db):
        r = cliente.get(
            "/radicacion/portal/ensayo",
            params={"factura": "HUS999999", "portal": "FOMAG"},
            headers=AGENTE,
        )
        assert r.status_code == 404

    def test_sin_la_llave_del_agente_no_se_entra(self, cliente, db):
        libro = _libro(db, dictamen=ESCRITO_TA, codigo_respuesta="RE9901")
        assert cliente.get(
            "/radicacion/portal/ensayo", params={"factura": "HUS580849", "portal": "FOMAG"}
        ).status_code in (401, 403)
        assert cliente.get(f"/radicacion/portal/{libro.id}/pdf").status_code in (401, 403)
        malo = {"X-Agente-Token": "otra-llave-que-no-es-la-del-motor-000000"}
        assert cliente.get(f"/radicacion/portal/{libro.id}/pdf", headers=malo).status_code in (
            401,
            403,
        )

    def test_el_pdf_es_el_radicable_de_la_bandeja(self, cliente, db):
        libro = _libro(db, dictamen=ESCRITO_TA, codigo_respuesta="RE9901")
        r = cliente.get(f"/radicacion/portal/{libro.id}/pdf", headers=AGENTE)
        assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
        assert r.content.startswith(b"%PDF")
        assert "filename=" in r.headers["content-disposition"]

    def test_sin_escrito_no_hay_pdf_que_subir(self, cliente, db):
        libro = _libro(db)
        assert cliente.get(f"/radicacion/portal/{libro.id}/pdf", headers=AGENTE).status_code == 409

    def test_fomag_sale_con_su_robot_en_la_pantalla(self):
        from app.services import bots_hus

        assert svc.BOT_DEL_PORTAL["FOMAG"] == "fomag-radicar"
        assert (
            "FOMAG" in svc.PORTALES_AUTOMATIZABLES and "FOMAG" not in svc.PORTALES_HUMANO_REQUERIDO
        )
        b = bots_hus.obtener("fomag-radicar")
        assert b is not None and b.donde_corre == "pc_hus" and b.disparo == "cola"
        assert (
            "reCAPTCHA" in b.riesgo
            and "PILOTO" in b.riesgo.upper()
            and "ensayo" in b.riesgo.lower()
        )


def test_fila_pendiente_es_la_de_fomag(db):
    """El reclamo del robot de FOMAG no se lleva filas de otro portal."""
    coosalud = _libro(
        db,
        eps="COOSALUD EPS-S",
        factura="HUS940001",
        dictamen=ESCRITO_TA,
        codigo_respuesta="RE9901",
    )
    svc.encolar(db, [coosalud.id])
    assert svc.reclamar_una(db, "FOMAG", equipo="PC") is None
    assert db.query(RadicacionEpsRecord).one().estado == RAD_PENDIENTE
