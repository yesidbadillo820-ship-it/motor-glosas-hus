"""La «Importación masiva» tampoco guarda glosas sin fecha de recepción (19-11-2026, PN-55).

Yesid, al preguntarle si la «Importación masiva» también debe pedir la fecha
de recepción (PN-51 la pidió en «Analizar glosa»), escogió «Sí, que también la
pida»: «La fila sin fecha de recepción no se analiza ni se guarda, y el resumen
dice cuáles fueron».

En la página, la fecha es UNA para todo el lote (la del formulario):
- la vista previa lo dice y no deja procesar;
- el motor también frena, antes de crear el lote y antes de la IA;
- «Reintentar» una fila que no trae la fecha tampoco la guarda.

En la entrada de CSV con ZIP (`/analizar/masivo`, sin botón) la fecha va en cada
fila: la que no la trae no se analiza, y el Excel del resultado dice por qué.

De paso (19-11-2026): «Reintentar» le pasaba al proceso de la fila el correo de
quien subió el lote donde va la entidad, y la glosa quedaba con ese correo como
EPS. Ahora toma la entidad de la propia fila.
"""

from __future__ import annotations

import pytest
from sqlalchemy.orm import sessionmaker

from app.models.db import GlosaRecord, LoteImportacionRecord
from tests.test_api.test_revision_b_plata import (  # noqa: F401 — fixtures
    client,
    db_session,
    llamadas_ia,
)

FILA = (
    "COOSALUD\tHUS0000538275\t804.000\tAU0601\tAUTORIZACION\t890201\t"
    "CONSULTA\tSIN AUTORIZACION DEL SERVICIO PRESTADO"
)
DOS_FILAS = FILA + "\n" + FILA.replace("HUS0000538275", "HUS0000538276")


@pytest.fixture(autouse=True)
def _pide_la_fecha(monkeypatch):
    """Las pruebas viejas la apagan en `tests/conftest.py`; aquí se prueba."""
    monkeypatch.setenv("ANALIZAR_PIDE_FECHA_DE_RECEPCION", "1")


@pytest.fixture
def fondo(db_session, monkeypatch):  # noqa: F811
    """La tarea de fondo de cada fila abre su propia sesión: la de la prueba."""
    import app.api.routers.glosas as rg

    monkeypatch.setattr(rg, "SessionLocal", sessionmaker(bind=db_session.get_bind()))


class TestLaVistaPrevia:
    def test_sin_la_fecha_lo_dice_y_no_deja_procesar(self, client):  # noqa: F811
        r = client.post("/glosas/importar-masiva/preview", json={"texto_excel": DOS_FILAS})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["filas_validas"] == 2
        assert d["falta_fecha_recepcion"] is True
        assert d["ok_para_procesar"] is False
        assert d["aviso_fecha_recepcion"] == (
            "Falta la fecha de recepción del lote (el día en que la entidad entregó estas "
            "glosas). Sin ella no se puede contar el plazo para contestar, y la Importación "
            "masiva no guarda glosas sin esa fecha. Escríbala en «Fecha recepción» y vuelva a "
            "previsualizar. No se analizó ninguna de las 2 filas y no se llamó a la IA."
        )

    def test_con_la_fecha_deja_procesar(self, client):  # noqa: F811
        r = client.post(
            "/glosas/importar-masiva/preview",
            json={"texto_excel": DOS_FILAS, "fecha_recepcion": "2026-11-03"},
        )
        d = r.json()
        assert (d["falta_fecha_recepcion"], d["aviso_fecha_recepcion"]) == (False, "")
        assert d["ok_para_procesar"] is True


class TestProcesar:
    def test_sin_la_fecha_no_se_analiza_ni_se_guarda_nada(
        self,
        client,  # noqa: F811
        db_session,  # noqa: F811
        llamadas_ia,  # noqa: F811
        fondo,
    ):
        r = client.post("/glosas/importar-masiva", json={"texto_excel": DOS_FILAS})

        assert r.status_code == 422
        assert r.json()["detail"].endswith(
            "No se analizó ninguna de las 2 filas y no se llamó a la IA."
        )
        assert db_session.query(LoteImportacionRecord).count() == 0
        assert db_session.query(GlosaRecord).count() == 0
        assert llamadas_ia == []

    def test_con_una_sola_fila_lo_dice_en_singular(self, client):  # noqa: F811
        r = client.post("/glosas/importar-masiva", json={"texto_excel": FILA})
        assert r.json()["detail"].endswith("No se analizó la fila y no se llamó a la IA.")

    def test_con_la_fecha_la_glosa_se_guarda_con_ella(self, client, db_session, fondo):  # noqa: F811
        r = client.post(
            "/glosas/importar-masiva",
            json={"texto_excel": FILA, "eps": "COOSALUD", "fecha_recepcion": "2026-11-03"},
        )

        assert r.status_code == 200, r.text
        db_session.expire_all()
        g = db_session.query(GlosaRecord).one()
        assert g.fecha_recepcion is not None and g.fecha_recepcion.date().isoformat() == (
            "2026-11-03"
        )

    def test_el_interruptor_de_las_pruebas_viejas_la_deja_pasar(
        self,
        client,  # noqa: F811
        db_session,  # noqa: F811
        fondo,
        monkeypatch,
    ):
        monkeypatch.setenv("ANALIZAR_PIDE_FECHA_DE_RECEPCION", "0")
        r = client.post("/glosas/importar-masiva", json={"texto_excel": FILA})
        assert r.status_code == 200, r.text


def _lote(db_session, email="gestor@hus.gov.co") -> LoteImportacionRecord:  # noqa: F811
    lote = LoteImportacionRecord(
        batch_id="BATCH-prueba",
        usuario_email=email,
        total_filas=1,
        procesadas=1,
        exitosas=0,
        fallidas=1,
        estado="COMPLETO",
    )
    db_session.add(lote)
    db_session.commit()
    return lote


_FILA_GUARDADA = {
    "fila": 1,
    "eps": "COOSALUD",
    "factura": "HUS0000538275",
    "valor": "804.000",
    "codigo": "AU0601",
    "descripcion": "AUTORIZACION",
    "cups": "890201",
    "servicio": "CONSULTA",
    "motivo": "SIN AUTORIZACION DEL SERVICIO PRESTADO",
}


class TestReintentarUnaFila:
    def test_sin_la_fecha_no_se_reintenta(self, client, db_session, fondo):  # noqa: F811
        lote = _lote(db_session)

        r = client.post(
            f"/glosas/importar-masiva/lote/{lote.id}/retry-fila", json=dict(_FILA_GUARDADA)
        )

        assert r.status_code == 422
        assert r.json()["detail"].endswith("No se analizó la fila y no se llamó a la IA.")
        db_session.expire_all()
        assert db_session.query(GlosaRecord).count() == 0
        assert db_session.get(LoteImportacionRecord, lote.id).total_filas == 1

    def test_la_glosa_queda_con_la_entidad_de_la_fila_no_con_un_correo(
        self,
        client,  # noqa: F811
        db_session,  # noqa: F811
        fondo,
    ):
        lote = _lote(db_session)

        r = client.post(
            f"/glosas/importar-masiva/lote/{lote.id}/retry-fila",
            json={**_FILA_GUARDADA, "fecha_recepcion": "2026-11-03"},
        )

        assert r.status_code == 200, r.text
        db_session.expire_all()
        g = db_session.query(GlosaRecord).one()
        assert g.eps == "COOSALUD"
        assert "@" not in (g.eps or "")


class TestElLoteDeCsvConZip:
    """`/analizar/masivo`: la fecha va en cada fila."""

    def _correr(self, monkeypatch, fila):
        from app.api.routers import analizar as am
        from app.services import resultados_masivo as rm

        registradas, analizadas = [], []
        monkeypatch.setattr(
            rm, "registrar_fila", lambda job, fila, es_error=False: registradas.append(fila)
        )

        async def _no_debe_llamarse(**kw):
            analizadas.append(kw)
            raise AssertionError("se analizó una fila sin fecha de recepción")

        monkeypatch.setattr(am, "_analizar_impl", _no_debe_llamarse)
        am._procesar_una_masiva(
            job_id="J1",
            indice=0,
            fila=fila,
            zip_map={},
            defaults={},
            overrides={},
            current_user=None,
        )
        return registradas, analizadas

    def test_la_fila_sin_fecha_no_se_analiza_y_dice_por_que(self, monkeypatch):
        from app.api.routers.analizar import SIN_FECHA_EN_LA_FILA

        registradas, analizadas = self._correr(
            monkeypatch,
            {"numero_factura": "HUS0000538275", "tabla_excel": "AU0601 SIN AUTORIZACION $ 804.000"},
        )

        assert analizadas == []
        assert registradas == [
            {"numero_factura": "HUS0000538275", "estado": "error", "error": SIN_FECHA_EN_LA_FILA}
        ]
        assert SIN_FECHA_EN_LA_FILA == (
            "No se analizó ni se guardó: la fila no trae la fecha de recepción de la glosa "
            "(columna «fecha recepcion»). No se llamó a la IA."
        )
