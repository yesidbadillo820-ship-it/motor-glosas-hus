"""«Corregir a mano» y «Refinar» con frenos (P-256, 26-11-2026).

Yesid, 26-11-2026: «ya vimos que el boton refinar empeora el escrito en vez de
mejorarlo». Y sobre las dos propuestas de P-256: «haga las dos».

1. `GET/POST /glosas/{id}/escrito-a-mano`: el gestor corrige el escrito él mismo, sin
   IA. Se guarda tal cual, con su versión («A_MANO») y su renglón en Auditoría.
2. Lo que devuelve «Refinar» pasa por los mismos frenos antes de quedar LISTO. Antes
   se guardaba con el veredicto del escrito de antes.

Corre el motor de verdad (`/analizar`), con la IA reemplazada por un texto fijo.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import AuditLogRecord, DictamenVersionRecord, GlosaRecord, UsuarioRecord
from app.services import veredicto_guardado as vg
from app.services.glosa_service import TITULO_ESCRITO_QUE_ACEPTA

FACTURA = "HUS0000990256"
TEXTO = (
    "AU0601 - AUTORIZACION - CUPS 890201 - CONSULTA - Valor objetado: $ 804.000 - SIN AUTORIZACION"
)
ARGUMENTO = (
    "LA ESE HUS NO ACEPTA LA GLOSA AU0601 PORQUE EL SERVICIO SE PRESTÓ CON LA "
    "AUTORIZACIÓN NÚMERO 123 VIGENTE. SE SOLICITA EL LEVANTAMIENTO TOTAL."
)
CORREGIDO = (
    "ESE HUS NO ACEPTA LA GLOSA AU0601. EL SERVICIO SE PRESTÓ CON LA AUTORIZACIÓN "
    "NÚMERO 123, VIGENTE EL DÍA DE LA ATENCIÓN. SE SOLICITA EL LEVANTAMIENTO TOTAL."
)
ACEPTA = (
    "LA ESE HUS ACEPTA LA GLOSA AU0601 POR EL VALOR DE $ 804.000 PORQUE NO SE ENCONTRÓ "
    "LA AUTORIZACIÓN DEL SERVICIO."
)


@pytest.fixture
def db_session():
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
def cliente(db_session, monkeypatch):
    """El cliente con la sesión de un gestor y la IA reemplazada por un texto fijo."""
    from app.api.deps import get_auditor_o_superior, get_usuario_actual
    from app.api.routers import analizar as am
    import app.api.routers.glosas as glosas_mod
    from app.main import app
    from app.services import resultados_analisis as res
    from app.services.glosa_service import GlosaService

    async def _ia(self, system, user, eps="", codigo="", **kw):
        return (f"<argumento>{ARGUMENTO}</argumento>", "prueba/fija")

    async def _sin_cupo():
        return None

    monkeypatch.setattr(GlosaService, "_llamar_ia", _ia)
    res._vaciar_para_pruebas()
    usuario = UsuarioRecord(
        id=7, email="gestor.prueba@ejemplo.test", nombre="Gestor De Prueba", rol="AUDITOR", activo=1
    )
    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    app.dependency_overrides[get_auditor_o_superior] = lambda: usuario
    app.dependency_overrides[glosas_mod._consumir_cupo_ia] = _sin_cupo
    app.dependency_overrides[am.get_glosa_service] = lambda: GlosaService(
        groq_api_key=None, anthropic_api_key=None
    )
    c = TestClient(app)
    c.__enter__()
    try:
        yield c
    finally:
        c.__exit__(None, None, None)
        app.dependency_overrides.clear()
        res._vaciar_para_pruebas()


def _analizada(cliente, db_session) -> GlosaRecord:
    datos = dict(
        eps="COOSALUD",
        etapa="RESPUESTA",
        valor_aceptado="0",
        tabla_excel=TEXTO,
        numero_factura=FACTURA,
        modo_respuesta="defender",
    )
    assert cliente.post("/analizar", data=datos).status_code == 200
    db_session.expire_all()
    (g,) = db_session.query(GlosaRecord).order_by(GlosaRecord.id).all()
    return g


def _rastro(db_session, gid: int, accion: str) -> tuple[int, int]:
    db_session.expire_all()
    versiones = (
        db_session.query(DictamenVersionRecord)
        .filter(DictamenVersionRecord.glosa_id == gid)
        .count()
    )
    notas = (
        db_session.query(AuditLogRecord)
        .filter(AuditLogRecord.registro_id == gid, AuditLogRecord.accion == accion)
        .count()
    )
    return versiones, notas


def _fresca(db_session, gid: int) -> GlosaRecord:
    db_session.expire_all()
    return db_session.get(GlosaRecord, gid)


class TestCorregirAMano:
    def test_trae_el_escrito_guardado_para_corregirlo(self, cliente, db_session):
        g = _analizada(cliente, db_session)
        r = cliente.get(f"/glosas/{g.id}/escrito-a-mano")
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["se_puede_corregir"] is True
        assert d["escritos"] == 1
        assert "AUTORIZACIÓN NÚMERO 123" in d["texto"]
        assert "<" not in d["texto"], "llega como texto, sin el HTML del dictamen"

    def test_guarda_tal_cual_sin_llamar_a_la_ia(self, cliente, db_session, monkeypatch):
        from app.services.glosa_service import GlosaService

        g = _analizada(cliente, db_session)

        async def _no_debe(self, *a, **k):
            raise AssertionError("«Corregir a mano» no llama a la IA")

        monkeypatch.setattr(GlosaService, "_llamar_ia", _no_debe)
        monkeypatch.setattr(GlosaService, "refinar_dictamen", _no_debe)
        r = cliente.post(f"/glosas/{g.id}/escrito-a-mano", json={"texto": CORREGIDO})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["guardado"] is True
        assert d["bloqueado_para_radicar"] is False, d["motivos_bloqueo"]
        g2 = _fresca(db_session, g.id)
        assert "VIGENTE EL DÍA DE LA ATENCIÓN" in g2.dictamen
        assert d["dictamen_html"] == g2.dictamen
        texto = cliente.get(f"/glosas/{g.id}/escrito-a-mano").json()["texto"]
        assert texto == CORREGIDO

    def test_queda_la_version_y_el_renglon_de_auditoria(self, cliente, db_session):
        g = _analizada(cliente, db_session)
        versiones, notas = _rastro(db_session, g.id, "CORREGIR_A_MANO")
        assert (
            cliente.post(f"/glosas/{g.id}/escrito-a-mano", json={"texto": CORREGIDO}).status_code
            == 200
        )
        assert _rastro(db_session, g.id, "CORREGIR_A_MANO") == (versiones + 1, notas + 1)
        ultima = (
            db_session.query(DictamenVersionRecord)
            .filter(DictamenVersionRecord.glosa_id == g.id)
            .order_by(DictamenVersionRecord.id.desc())
            .first()
        )
        assert ultima.accion == "A_MANO"
        assert "sin IA" in (ultima.mensaje_refinar or "")

    def test_el_veredicto_es_el_del_escrito_nuevo(self, cliente, db_session):
        g = _analizada(cliente, db_session)
        assert (
            cliente.post(f"/glosas/{g.id}/escrito-a-mano", json={"texto": CORREGIDO}).status_code
            == 200
        )
        g2 = _fresca(db_session, g.id)
        assert g2.veredicto_origen == "A_MANO"
        assert g2.veredicto_huella == vg.huella(g2.dictamen)
        assert vg.leer(g2)["estado"] == vg.LISTO

    def test_el_escrito_que_acepta_queda_no_listo_y_lo_dice(self, cliente, db_session):
        g = _analizada(cliente, db_session)
        r = cliente.post(f"/glosas/{g.id}/escrito-a-mano", json={"texto": ACEPTA})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["bloqueado_para_radicar"] is True
        assert d["motivos_bloqueo"]
        g2 = _fresca(db_session, g.id)
        assert TITULO_ESCRITO_QUE_ACEPTA in g2.dictamen
        assert vg.leer(g2)["estado"] == vg.NO_LISTO
        nota = (
            db_session.query(AuditLogRecord)
            .filter(AuditLogRecord.registro_id == g.id, AuditLogRecord.accion == "CORREGIR_A_MANO")
            .first()
        )
        assert "NO LISTO" in nota.detalle

    def test_al_corregirlo_otra_vez_el_recuadro_viejo_se_va(self, cliente, db_session):
        g = _analizada(cliente, db_session)
        assert (
            cliente.post(f"/glosas/{g.id}/escrito-a-mano", json={"texto": ACEPTA}).status_code
            == 200
        )
        r = cliente.post(f"/glosas/{g.id}/escrito-a-mano", json={"texto": CORREGIDO})
        assert r.json()["bloqueado_para_radicar"] is False
        g2 = _fresca(db_session, g.id)
        assert TITULO_ESCRITO_QUE_ACEPTA not in g2.dictamen
        assert vg.leer(g2)["estado"] == vg.LISTO

    def test_lo_que_escribe_no_se_vuelve_html(self, cliente, db_session):
        g = _analizada(cliente, db_session)
        texto = CORREGIDO + ' <img src=x onerror="alert(1)"> & <b>FIN</b>'
        assert (
            cliente.post(f"/glosas/{g.id}/escrito-a-mano", json={"texto": texto}).status_code == 200
        )
        g2 = _fresca(db_session, g.id)
        assert "<img" not in g2.dictamen and "<b>FIN</b>" not in g2.dictamen
        assert "&lt;img" in g2.dictamen
        assert cliente.get(f"/glosas/{g.id}/escrito-a-mano").json()["texto"] == texto

    def test_si_no_cambio_no_guarda_nada(self, cliente, db_session):
        g = _analizada(cliente, db_session)
        texto = cliente.get(f"/glosas/{g.id}/escrito-a-mano").json()["texto"]
        antes = _rastro(db_session, g.id, "CORREGIR_A_MANO")
        r = cliente.post(f"/glosas/{g.id}/escrito-a-mano", json={"texto": "  " + texto + "\n"})
        assert r.status_code == 409, r.text
        assert "no cambió" in r.json()["detail"]
        assert _rastro(db_session, g.id, "CORREGIR_A_MANO") == antes

    @pytest.mark.parametrize("texto", ["", "corto", "x" * 40_001])
    def test_un_texto_vacio_corto_o_enorme_no_pasa(self, cliente, db_session, texto):
        g = _analizada(cliente, db_session)
        r = cliente.post(f"/glosas/{g.id}/escrito-a-mano", json={"texto": texto})
        assert r.status_code == 422, r.text

    def test_la_glosa_que_no_existe(self, cliente):
        assert cliente.get("/glosas/987654/escrito-a-mano").status_code == 404
        r = cliente.post("/glosas/987654/escrito-a-mano", json={"texto": CORREGIDO})
        assert r.status_code == 404

    def test_sin_escrito_no_hay_que_corregir(self, cliente, db_session):
        g = GlosaRecord(
            eps="COOSALUD",
            factura=FACTURA,
            codigo_glosa="AU0601",
            valor_objetado=804000,
            dictamen="GLOSA IMPORTADA DESDE RECEPCIÓN — PENDIENTE DE ANÁLISIS",
            estado="RADICADA",
        )
        db_session.add(g)
        db_session.commit()
        d = cliente.get(f"/glosas/{g.id}/escrito-a-mano").json()
        assert d["se_puede_corregir"] is False and d["texto"] == ""
        r = cliente.post(f"/glosas/{g.id}/escrito-a-mano", json={"texto": CORREGIDO})
        assert r.status_code == 400, r.text


class TestRefinarConFrenos:
    def _refinar(self, cliente, monkeypatch, gid, devuelve, guardar=True):
        from app.services.glosa_service import GlosaService

        async def _ia(self, dictamen_actual_html, mensaje_usuario, eps="", codigo=""):
            return devuelve

        monkeypatch.setattr(GlosaService, "refinar_dictamen", _ia)
        return cliente.post(
            f"/glosas/{gid}/refinar",
            json={"mensaje": "deje el escrito más corto", "guardar": guardar},
        )

    def test_lo_que_devuelve_la_ia_pasa_por_los_frenos(self, cliente, db_session, monkeypatch):
        """El 26-11 la IA reescribió el escrito y siguió LISTO. Ya no."""
        g = _analizada(cliente, db_session)
        r = self._refinar(cliente, monkeypatch, g.id, ACEPTA)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["bloqueado_para_radicar"] is True
        assert TITULO_ESCRITO_QUE_ACEPTA in d["dictamen_html"]
        g2 = _fresca(db_session, g.id)
        assert g2.veredicto_origen == "REFINAR"
        assert g2.veredicto_huella == vg.huella(g2.dictamen)
        assert vg.leer(g2)["estado"] == vg.NO_LISTO

    def test_un_refinado_limpio_queda_listo_con_su_huella(self, cliente, db_session, monkeypatch):
        g = _analizada(cliente, db_session)
        r = self._refinar(cliente, monkeypatch, g.id, CORREGIDO)
        assert r.status_code == 200, r.text
        assert r.json()["bloqueado_para_radicar"] is False
        g2 = _fresca(db_session, g.id)
        assert vg.leer(g2)["estado"] == vg.LISTO
        assert g2.veredicto_huella == vg.huella(g2.dictamen)

    def test_sin_guardar_dice_el_veredicto_y_no_toca_nada(self, cliente, db_session, monkeypatch):
        g = _analizada(cliente, db_session)
        antes = (g.dictamen, g.veredicto_huella, g.veredicto_origen)
        r = self._refinar(cliente, monkeypatch, g.id, ACEPTA, guardar=False)
        assert r.status_code == 200, r.text
        assert r.json()["bloqueado_para_radicar"] is True
        g2 = _fresca(db_session, g.id)
        assert (g2.dictamen, g2.veredicto_huella, g2.veredicto_origen) == antes

    def test_la_respuesta_trae_la_revision_de_citas_del_escrito_nuevo(
        self, cliente, db_session, monkeypatch
    ):
        g = _analizada(cliente, db_session)
        d = self._refinar(cliente, monkeypatch, g.id, CORREGIDO).json()
        assert isinstance(d["verificacion_citas"], dict)
        assert {"faltan_datos", "sin_revisar", "motivos_bloqueo"} <= set(d)
