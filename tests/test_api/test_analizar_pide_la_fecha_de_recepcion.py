"""«Analizar glosa» no guarda una glosa sin fecha de recepción (19-11-2026, PN-51).

Yesid, al preguntarle qué hacer de aquí en adelante con las glosas que se
contestan sin fecha (P-207, punto 1), escogió «Pedir la fecha antes de
guardar»: «"Analizar" no guarda la glosa hasta que tenga la fecha de
recepción».

Hasta ese día había 3.082 glosas contestadas con «Analizar» sin fechas
($ 890.241.866). Sin la de recepción no se les puede contar el plazo: no salían
ni vencidas ni por vencer.

Lo que se cuida aquí, por las dos rutas de la pantalla:
- sin la fecha no se llama a la IA, no se guarda nada y no queda un análisis
  «en curso»;
- con la fecha, todo sigue como antes;
- «Re-analizar» una glosa ya guardada no se frena: las 3.082 que ya están son el
  punto 2 de P-207, que sigue abierto.

Las pruebas de antes analizan sin fechas y la regla va apagada para ellas
(`tests/conftest.py`); aquí se enciende.
"""

from __future__ import annotations

import pytest

from app.api.routers.analizar import SIN_FECHA_DE_RECEPCION, falta_la_fecha_de_recepcion
from app.models.db import GlosaRecord
from app.services import resultados_analisis as res
from tests.test_api.test_revision_b_plata import (  # noqa: F401 — fixtures
    _datos,
    _guardada,
    client,
    db_session,
    llamadas_ia,
)


@pytest.fixture(autouse=True)
def _con_la_regla(monkeypatch):
    monkeypatch.setenv("ANALIZAR_PIDE_FECHA_DE_RECEPCION", "1")
    res._vaciar_para_pruebas()
    yield
    res._vaciar_para_pruebas()


def _glosas(db_session) -> int:  # noqa: F811
    db_session.expire_all()
    return db_session.query(GlosaRecord).count()


class TestLaRegla:
    @pytest.mark.parametrize("fecha", [None, "", "   "])
    def test_sin_la_fecha_dice_que_falta(self, fecha):
        assert falta_la_fecha_de_recepcion(fecha) == SIN_FECHA_DE_RECEPCION

    def test_con_la_fecha_no_dice_nada(self):
        assert falta_la_fecha_de_recepcion("2026-11-10") is None

    def test_el_aviso_dice_que_no_se_gasto_nada_y_que_hacer(self):
        assert "Falta la fecha de recepción de la glosa" in SIN_FECHA_DE_RECEPCION
        assert "Escríbala en «F. Recepción»" in SIN_FECHA_DE_RECEPCION
        assert "No se llamó a la IA." in SIN_FECHA_DE_RECEPCION

    def test_las_pruebas_viejas_la_pueden_apagar(self, monkeypatch):
        monkeypatch.setenv("ANALIZAR_PIDE_FECHA_DE_RECEPCION", "0")
        assert falta_la_fecha_de_recepcion("") is None


class TestLaRutaPorDetras:
    """La que usa la pantalla (`_enviarAnalisis` → /analizar/async)."""

    def test_sin_la_fecha_no_arranca_nada(self, client, db_session, llamadas_ia):  # noqa: F811
        antes = _glosas(db_session)

        r = client.post("/analizar/async", data=_datos(trace_id="sin-fecha-1"))

        assert r.status_code == 422, r.text
        assert r.json()["detail"] == SIN_FECHA_DE_RECEPCION
        assert llamadas_ia == []
        assert _glosas(db_session) == antes
        # El número no queda «en curso»: el autodespliegue no espera por él.
        assert res.en_curso() == 0 and res.consultar("sin-fecha-1") is None

    def test_con_la_fecha_arranca_como_siempre(self, client, db_session, llamadas_ia):  # noqa: F811
        r = client.post(
            "/analizar/async",
            data=_datos(trace_id="con-fecha-1", fecha_recepcion="2026-11-10"),
        )

        assert r.status_code == 202, r.text
        assert r.json()["trace_id"] == "con-fecha-1"


class TestLaRutaDeSiempre:
    def test_sin_la_fecha_no_llama_a_la_ia_ni_guarda(self, client, db_session, llamadas_ia):  # noqa: F811
        antes = _glosas(db_session)

        r = client.post("/analizar", data=_datos())

        assert r.status_code == 422, r.text
        assert r.json()["detail"] == SIN_FECHA_DE_RECEPCION
        assert llamadas_ia == []
        assert _glosas(db_session) == antes

    def test_con_la_fecha_guarda_la_glosa_con_su_fecha(self, client, db_session, llamadas_ia):  # noqa: F811
        antes = _glosas(db_session)

        r = client.post("/analizar", data=_datos(fecha_recepcion="2026-11-10"))

        assert r.status_code == 200, r.text
        assert llamadas_ia, "la IA no se llamó"
        db_session.expire_all()
        assert db_session.query(GlosaRecord).count() == antes + 1
        nueva = db_session.query(GlosaRecord).order_by(GlosaRecord.id.desc()).first()
        assert str(nueva.fecha_recepcion)[:10] == "2026-11-10"


class TestReanalizarNoSeFrena:
    def test_una_glosa_guardada_sin_fecha_se_puede_rehacer(self, client, db_session, llamadas_ia):  # noqa: F811
        """Las 3.082 que ya están sin fecha son el punto 2 de P-207, abierto."""
        g = _guardada(db_session, fecha_recepcion=None)

        r = client.post(f"/glosas/{g.id}/reanalizar", json={"tono": "conciliador"})

        assert r.status_code == 200, r.text
        assert llamadas_ia
