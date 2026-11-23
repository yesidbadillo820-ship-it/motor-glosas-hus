"""La Importación masiva por encima del tope de costo: con confirmación (19-11-2026, PN-56).

Yesid, sobre P-231 (por encima del tope de costo de la IA, el aviso pedía
oprimir el botón rojo pero el botón salía apagado), escogió «Dejar procesar con
confirmación»: «El botón rojo sale encendido y, antes de procesar, pregunta si
acepta ese costo en dólares».

Lo que se cuida aquí:
- la vista previa ya no apaga el botón por el costo: pide confirmarlo;
- el motor no procesa un lote por encima del tope sin esa confirmación (nadie
  se la salta llamando la ruta directo);
- por debajo del tope, todo sigue como antes;
- la cuenta del costo es una sola para la vista previa y para procesar.
"""

from __future__ import annotations

import pytest
from sqlalchemy.orm import sessionmaker

from app.models.db import GlosaRecord, LoteImportacionRecord
from tests.test_api.test_importacion_masiva_sin_fecha_la_toma_del_libro import DOS_FILAS
from tests.test_api.test_revision_b_plata import (  # noqa: F401 — fixtures
    client,
    db_session,
    llamadas_ia,
)

FECHA = "2026-11-03"


@pytest.fixture
def tope_bajo(monkeypatch):
    """Dos filas cuestan $0,10 de dólar; con el tope en $0,05 pasan."""
    monkeypatch.setenv("IMPORT_MASIVO_COST_LIMIT_USD", "0.05")


@pytest.fixture
def fondo(db_session, monkeypatch):  # noqa: F811
    import app.api.routers.glosas as rg

    monkeypatch.setattr(rg, "SessionLocal", sessionmaker(bind=db_session.get_bind()))


class TestLaCuenta:
    def test_una_sola_cuenta(self, monkeypatch):
        from app.api.routers.glosas import costo_del_lote

        monkeypatch.setenv("IMPORT_MASIVO_COST_LIMIT_USD", "20")
        c = costo_del_lote(10)
        assert (c["costo_estimado_usd"], c["umbral_alerta_usd"], c["pasa_del_tope"]) == (
            0.5,
            20.0,
            False,
        )
        assert costo_del_lote(401)["pasa_del_tope"] is True


class TestLaVistaPrevia:
    def test_por_encima_del_tope_deja_procesar_pidiendo_confirmar(self, client, tope_bajo):  # noqa: F811
        r = client.post(
            "/glosas/importar-masiva/preview",
            json={"texto_excel": DOS_FILAS, "fecha_recepcion": FECHA},
        )
        d = r.json()
        assert (d["bloquear"], d["pide_confirmar_costo"], d["ok_para_procesar"]) == (
            True,
            True,
            True,
        )
        assert d["costo_estimado_usd"] == 0.1 and d["umbral_alerta_usd"] == 0.05

    def test_por_debajo_del_tope_no_pide_nada(self, client):  # noqa: F811
        r = client.post(
            "/glosas/importar-masiva/preview",
            json={"texto_excel": DOS_FILAS, "fecha_recepcion": FECHA},
        )
        d = r.json()
        assert (d["bloquear"], d["pide_confirmar_costo"], d["ok_para_procesar"]) == (
            False,
            False,
            True,
        )


class TestProcesar:
    def test_sin_confirmar_el_costo_no_se_procesa_nada(
        self,
        client,  # noqa: F811
        db_session,  # noqa: F811
        llamadas_ia,  # noqa: F811
        tope_bajo,
        fondo,
    ):
        r = client.post(
            "/glosas/importar-masiva",
            json={"texto_excel": DOS_FILAS, "fecha_recepcion": FECHA},
        )

        assert r.status_code == 422
        assert r.json()["detail"] == (
            "El costo estimado de la IA para este lote es $0.10 de dólar, más que el tope de "
            "$0.05. Para procesarlo hay que confirmar ese costo con el botón rojo de la vista "
            "previa. No se analizó ninguna fila."
        )
        assert db_session.query(LoteImportacionRecord).count() == 0
        assert db_session.query(GlosaRecord).count() == 0
        assert llamadas_ia == []

    def test_con_el_costo_confirmado_se_procesa(
        self,
        client,  # noqa: F811
        db_session,  # noqa: F811
        tope_bajo,
        fondo,
    ):
        r = client.post(
            "/glosas/importar-masiva",
            json={
                "texto_excel": DOS_FILAS,
                "eps": "COOSALUD",
                "fecha_recepcion": FECHA,
                "confirmar_costo": True,
            },
        )

        assert r.status_code == 200, r.text
        db_session.expire_all()
        assert db_session.query(GlosaRecord).count() == 2

    def test_por_debajo_del_tope_no_hace_falta_confirmar(
        self,
        client,  # noqa: F811
        db_session,  # noqa: F811
        fondo,
    ):
        r = client.post(
            "/glosas/importar-masiva",
            json={"texto_excel": DOS_FILAS, "eps": "COOSALUD", "fecha_recepcion": FECHA},
        )
        assert r.status_code == 200, r.text
