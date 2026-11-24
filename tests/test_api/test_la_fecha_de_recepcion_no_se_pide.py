"""«Analizar glosa» ya no pide la fecha de recepción: la toma del libro (19-11-2026, PN-60).

Yesid, después del piloto de la fecha real (PN-53): «quitar lo de las fechas
mejor que no sea obligatorio colocarla en su lugar como yo subo el excel ya
deberia leer la fecha y traerla automaticamente». Cambia PN-51, del mismo día,
que no dejaba guardar una glosa sin esa fecha.

Lo que se cuida aquí, por las dos rutas de la pantalla:
- sin la fecha, la glosa se analiza y se guarda, como antes del 19-11;
- si el libro de recepción la trae, el motor la toma ANTES de armar el escrito,
  la glosa se guarda con ella, el gestor lo ve en «Revise» y queda en «Auditoría»;
- si el libro no la trae, la glosa queda sin fecha y el aviso dice por qué;
- la que se escribe a mano manda, y la del libro no pisa la que la fila tenía;
- «Re-analizar» sigue sin frenarse.

La búsqueda (las reglas de PN-53): `tests/test_services/test_la_fecha_de_recepcion_sale_del_libro.py`.
"""

from __future__ import annotations

from datetime import datetime

import pytest

from app.models.db import AuditLogRecord, GlosaRecord
from app.services import fecha_de_recepcion_del_libro as fr
from app.services import resultados_analisis as res
from tests.test_api.test_revision_b_plata import (  # noqa: F401 — fixtures
    FACTURA,
    _datos,
    _guardada,
    client,
    db_session,
    llamadas_ia,
)


@pytest.fixture(autouse=True)
def _limpio():
    res._vaciar_para_pruebas()
    yield
    res._vaciar_para_pruebas()


def _del_libro(db_session, factura=FACTURA, fecha=datetime(2026, 10, 3), **campos):  # noqa: F811
    """Una glosa que entró por el libro de recepción, con otro código: no se
    reutiliza en el análisis, solo presta su fecha."""
    base = dict(
        eps="COOSALUD",
        paciente="N/A",
        factura=factura,
        codigo_glosa="SO0101",
        valor_objetado=1.0,
        etapa="RESPUESTA A GLOSA",
        estado="RADICADA_EN_EPS",
        fecha_recepcion=fecha,
        consecutivo_dgh="88123",
        modelo_ia="importacion_recepcion",
    )
    base.update(campos)
    g = GlosaRecord(**base)
    db_session.add(g)
    db_session.commit()
    return g


def _la_nueva(db_session, libro=None) -> GlosaRecord:  # noqa: F811
    db_session.expire_all()
    q = db_session.query(GlosaRecord)
    if libro is not None:
        q = q.filter(GlosaRecord.id != libro.id)
    return q.order_by(GlosaRecord.id.desc()).first()


@pytest.fixture
def lo_que_vio_la_ia(monkeypatch):
    """La fecha de recepción con que se armó el escrito."""
    from app.services.glosa_service import GlosaService

    vistas = []
    original = GlosaService.analizar

    async def _mirar(self, data, *a, **k):
        vistas.append(getattr(data, "fecha_recepcion", None))
        return await original(self, data, *a, **k)

    monkeypatch.setattr(GlosaService, "analizar", _mirar)
    return vistas


class TestSinFechaYSinLibro:
    def test_se_analiza_se_guarda_y_dice_por_que_queda_sin_fecha(
        self,
        client,  # noqa: F811
        db_session,  # noqa: F811
        llamadas_ia,  # noqa: F811
    ):
        r = client.post("/analizar", data=_datos())

        assert r.status_code == 200, r.text
        assert llamadas_ia, "la IA no se llamó"
        g = _la_nueva(db_session)
        assert g.fecha_recepcion is None
        assert fr.QUEDA_SIN_FECHA.format(motivo=fr.SIN_LIBRO) in r.json()["correcciones"]
        assert db_session.query(AuditLogRecord).filter_by(accion=fr.ACCION).count() == 0

    def test_sin_numero_de_factura_tambien_y_lo_dice(self, client, db_session):  # noqa: F811
        r = client.post("/analizar", data=_datos(numero_factura=""))

        assert r.status_code == 200, r.text
        assert fr.QUEDA_SIN_FECHA.format(motivo=fr.SIN_FACTURA) in r.json()["correcciones"]

    def test_por_detras_tambien_arranca(self, client):  # noqa: F811
        r = client.post("/analizar/async", data=_datos(trace_id="sin-fecha-pn60"))
        assert r.status_code == 202, r.text
        assert r.json()["trace_id"] == "sin-fecha-pn60"


class TestLaTomaDelLibro:
    def test_antes_del_escrito_se_guarda_con_ella_y_queda_anotada(
        self,
        client,  # noqa: F811
        db_session,  # noqa: F811
        lo_que_vio_la_ia,
    ):
        libro = _del_libro(db_session)

        r = client.post("/analizar", data=_datos())

        assert r.status_code == 200, r.text
        assert [str(v) for v in lo_que_vio_la_ia] == ["2026-10-03"]
        g = _la_nueva(db_session, libro)
        assert g.fecha_recepcion.date().isoformat() == "2026-10-03"
        assert (
            fr.TOMADA_DEL_LIBRO.format(fecha="03/10/2026", de_la_glosa=libro.id)
            in r.json()["correcciones"]
        )
        (nota,) = db_session.query(AuditLogRecord).filter_by(accion=fr.ACCION).all()
        assert (nota.registro_id, nota.valor_nuevo) == (g.id, "2026-10-03")
        assert nota.detalle == (
            f"Tomada del libro de recepción, por la factura: la glosa GL-{libro.id} entró "
            "por ese libro con esa fecha (PN-60)."
        )

    def test_la_escrita_a_mano_manda(self, client, db_session, lo_que_vio_la_ia):  # noqa: F811
        libro = _del_libro(db_session)

        r = client.post("/analizar", data=_datos(fecha_recepcion="2026-11-10"))

        assert r.status_code == 200, r.text
        assert [str(v) for v in lo_que_vio_la_ia] == ["2026-11-10"]
        assert _la_nueva(db_session, libro).fecha_recepcion.date().isoformat() == "2026-11-10"
        assert not any("libro de recepción" in c for c in r.json().get("correcciones") or [])
        assert db_session.query(AuditLogRecord).filter_by(accion=fr.ACCION).count() == 0

    def test_la_del_libro_no_pisa_la_que_la_fila_ya_tenia(
        self,
        client,  # noqa: F811
        db_session,  # noqa: F811
    ):
        """Volver a analizar la misma glosa (se reutiliza su fila): conserva la suya."""
        _del_libro(db_session)
        r1 = client.post("/analizar", data=_datos(fecha_recepcion="2026-11-10"))
        assert r1.status_code == 200, r1.text
        primera = r1.json()["glosa_id"]

        r2 = client.post("/analizar", data=_datos())

        assert r2.status_code == 200, r2.text
        assert r2.json()["glosa_id"] == primera, "no reutilizó la fila: la prueba no sirve"
        db_session.expire_all()
        assert db_session.get(GlosaRecord, primera).fecha_recepcion.date().isoformat() == (
            "2026-11-10"
        )
        assert not any("libro de recepción" in c for c in r2.json().get("correcciones") or [])
        assert db_session.query(AuditLogRecord).filter_by(accion=fr.ACCION).count() == 0


class TestReanalizarNoSeFrena:
    def test_una_glosa_guardada_sin_fecha_se_puede_rehacer(self, client, db_session, llamadas_ia):  # noqa: F811
        g = _guardada(db_session, fecha_recepcion=None)

        r = client.post(f"/glosas/{g.id}/reanalizar", json={"tono": "conciliador"})

        assert r.status_code == 200, r.text
        assert llamadas_ia


def test_el_freno_de_pn51_ya_no_existe():
    from app.api.routers import analizar as am

    for nombre in ("falta_la_fecha_de_recepcion", "se_pide_la_fecha_de_recepcion"):
        assert not hasattr(am, nombre), nombre


class TestLaBusquedaEnAnalizar:
    """`buscar_la_fecha_en_el_libro`: con qué factura busca y cuándo no usa la fecha."""

    def _data(self, **campos):
        from types import SimpleNamespace

        base = dict(
            fecha_recepcion=None,
            fecha_radicacion=None,
            numero_factura=FACTURA,
            factura_por_confirmar=False,
            etapa="RESPUESTA",
        )
        base.update(campos)
        return SimpleNamespace(**base)

    def test_con_la_factura_confirmada_la_encuentra(self, db_session):  # noqa: F811
        from app.api.routers.analizar import buscar_la_fecha_en_el_libro

        libro = _del_libro(db_session)
        h, motivo = buscar_la_fecha_en_el_libro(db_session, self._data(), "AU0601")
        assert (h.fecha, h.de_la_glosa, motivo) == ("2026-10-03", libro.id, "")

    def test_una_factura_sin_confirmar_no_se_usa(self, db_session):  # noqa: F811
        """La que el motor leyó de un rótulo puede ser la OTRA (la de una FA2702)."""
        from app.api.routers.analizar import (
            FACTURA_SIN_CONFIRMAR_PARA_LA_FECHA,
            buscar_la_fecha_en_el_libro,
        )

        _del_libro(db_session)
        r = buscar_la_fecha_en_el_libro(
            db_session, self._data(factura_por_confirmar=True), "AU0601"
        )
        assert r == (None, FACTURA_SIN_CONFIRMAR_PARA_LA_FECHA)

    def test_una_fecha_anterior_a_la_radicacion_no_se_usa(self, db_session):  # noqa: F811
        from datetime import date

        from app.api.routers.analizar import buscar_la_fecha_en_el_libro

        _del_libro(db_session)
        h, motivo = buscar_la_fecha_en_el_libro(
            db_session, self._data(fecha_radicacion=date(2026, 10, 20)), "AU0601"
        )
        assert h is None
        assert motivo == (
            "La fecha del libro (03/10/2026) es anterior a la radicación de la factura "
            "(20/10/2026): no se usó."
        )

    def test_con_la_fecha_escrita_no_busca(self, db_session):  # noqa: F811
        from datetime import date

        from app.api.routers.analizar import buscar_la_fecha_en_el_libro

        _del_libro(db_session)
        r = buscar_la_fecha_en_el_libro(
            db_session, self._data(fecha_recepcion=date(2026, 11, 10)), "AU0601"
        )
        assert r == (None, "")
