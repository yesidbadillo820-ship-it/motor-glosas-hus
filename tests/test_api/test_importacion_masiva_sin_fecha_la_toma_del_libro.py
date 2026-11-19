"""La «Importación masiva» ya no pide la fecha de recepción: la toma del libro (19-11-2026, PN-60).

Yesid: «quitar lo de las fechas mejor que no sea obligatorio colocarla en su
lugar como yo subo el excel ya deberia leer la fecha y traerla
automaticamente». Cambia PN-55, del mismo día, que no dejaba procesar un lote
sin la fecha del formulario.

Lo que se cuida aquí:
- la vista previa deja procesar y dice, antes, cuántas filas la encontraron en
  el libro de recepción y cuántas quedan sin fecha;
- al procesar, la fila sin fecha la toma del libro por su factura (y queda en
  «Auditoría»); la que no la encuentra se guarda sin fecha;
- con la fecha del formulario, todas van con ella, como antes;
- «Reintentar» una fila ya no se frena;
- en la entrada de CSV con ZIP (`/analizar/masivo`, sin botón) la fila sin fecha
  se analiza (y busca la suya en el libro, como «Analizar glosa»).

De paso (19-11-2026, PN-55): «Reintentar» le pasaba al proceso de la fila el
correo de quien subió el lote donde va la entidad. Sigue arreglado.
"""

from __future__ import annotations

from datetime import datetime

import pytest
from sqlalchemy.orm import sessionmaker

from app.models.db import AuditLogRecord, GlosaRecord, LoteImportacionRecord
from app.services import fecha_de_recepcion_del_libro as fr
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


@pytest.fixture
def fondo(db_session, monkeypatch):  # noqa: F811
    """La tarea de fondo de cada fila abre su propia sesión: la de la prueba."""
    import app.api.routers.glosas as rg

    monkeypatch.setattr(rg, "SessionLocal", sessionmaker(bind=db_session.get_bind()))


def _del_libro(db_session, factura="HUS0000538275", fecha=datetime(2026, 10, 3)):  # noqa: F811
    g = GlosaRecord(
        eps="COOSALUD",
        paciente="N/A",
        factura=factura,
        codigo_glosa="AU0601",
        valor_objetado=804_000,
        etapa="RESPUESTA A GLOSA",
        estado="RADICADA_EN_EPS",
        fecha_recepcion=fecha,
        consecutivo_dgh="88123",
        modelo_ia="importacion_recepcion",
    )
    db_session.add(g)
    db_session.commit()
    return g


class TestLaVistaPrevia:
    def test_sin_la_fecha_deja_procesar_y_cuenta_las_del_libro(self, client, db_session):  # noqa: F811
        _del_libro(db_session)

        r = client.post("/glosas/importar-masiva/preview", json={"texto_excel": DOS_FILAS})

        assert r.status_code == 200, r.text
        d = r.json()
        assert d["ok_para_procesar"] is True
        assert (d["filas_sin_fecha_recepcion"], d["filas_con_fecha_del_libro"]) == (2, 1)
        assert d["aviso_fecha_recepcion"] == (
            "Sin «Fecha recepción», el motor la busca en el libro de recepción: la encontró "
            "para 1 de 2 filas. La otra se guarda sin fecha y sin plazo. Si la sabe, "
            "escríbala en «Fecha recepción»."
        )

    def test_si_el_libro_las_trae_todas_no_dice_que_quedan(self, client, db_session):  # noqa: F811
        _del_libro(db_session)
        _del_libro(db_session, factura="HUS0000538276")

        d = client.post("/glosas/importar-masiva/preview", json={"texto_excel": DOS_FILAS}).json()

        assert d["aviso_fecha_recepcion"] == (
            "Sin «Fecha recepción», el motor la busca en el libro de recepción: la encontró "
            "para 2 de 2 filas."
        )

    def test_sin_libro_lo_dice_en_plural(self, client):  # noqa: F811
        d = client.post("/glosas/importar-masiva/preview", json={"texto_excel": DOS_FILAS}).json()
        assert d["aviso_fecha_recepcion"].endswith(
            "la encontró para 0 de 2 filas. Las otras 2 se guardan sin fecha y sin plazo. "
            "Si la sabe, escríbala en «Fecha recepción»."
        )

    def test_con_la_fecha_no_dice_nada(self, client):  # noqa: F811
        d = client.post(
            "/glosas/importar-masiva/preview",
            json={"texto_excel": DOS_FILAS, "fecha_recepcion": "2026-11-03"},
        ).json()
        assert (d["filas_sin_fecha_recepcion"], d["aviso_fecha_recepcion"]) == (0, "")
        assert d["ok_para_procesar"] is True
        assert "falta_fecha_recepcion" not in d


class TestProcesar:
    def test_sin_la_fecha_la_toma_del_libro_y_la_otra_queda_sin_fecha(
        self,
        client,  # noqa: F811
        db_session,  # noqa: F811
        fondo,
    ):
        libro = _del_libro(db_session)

        r = client.post(
            "/glosas/importar-masiva", json={"texto_excel": DOS_FILAS, "eps": "COOSALUD"}
        )

        assert r.status_code == 200, r.text
        db_session.expire_all()
        nuevas = {
            g.factura: g
            for g in db_session.query(GlosaRecord).filter(GlosaRecord.id != libro.id).all()
        }
        assert nuevas["HUS0000538275"].fecha_recepcion.date().isoformat() == "2026-10-03"
        assert nuevas["HUS0000538276"].fecha_recepcion is None
        (nota,) = db_session.query(AuditLogRecord).filter_by(accion=fr.ACCION).all()
        assert (nota.registro_id, nota.valor_nuevo, nota.usuario_email) == (
            nuevas["HUS0000538275"].id,
            "2026-10-03",
            "motor:importacion_masiva",
        )
        assert nota.detalle.endswith("(PN-60).")

    def test_con_la_fecha_del_formulario_todas_van_con_ella(
        self,
        client,  # noqa: F811
        db_session,  # noqa: F811
        fondo,
    ):
        _del_libro(db_session)

        r = client.post(
            "/glosas/importar-masiva",
            json={"texto_excel": FILA, "eps": "COOSALUD", "fecha_recepcion": "2026-11-03"},
        )

        assert r.status_code == 200, r.text
        db_session.expire_all()
        g = db_session.query(GlosaRecord).filter(GlosaRecord.consecutivo_dgh.is_(None)).one()
        assert g.fecha_recepcion.date().isoformat() == "2026-11-03"
        assert db_session.query(AuditLogRecord).filter_by(accion=fr.ACCION).count() == 0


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
    def test_sin_la_fecha_ya_se_reintenta(self, client, db_session, fondo):  # noqa: F811
        lote = _lote(db_session)

        r = client.post(
            f"/glosas/importar-masiva/lote/{lote.id}/retry-fila", json=dict(_FILA_GUARDADA)
        )

        assert r.status_code == 200, r.text
        db_session.expire_all()
        assert db_session.query(GlosaRecord).count() == 1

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
    """`/analizar/masivo`: la fila sin fecha ya se analiza."""

    def test_la_fila_sin_fecha_se_analiza(self, monkeypatch):
        from app.api.routers import analizar as am
        from app.services import resultados_masivo as rm

        registradas, analizadas = [], []
        monkeypatch.setattr(
            rm, "registrar_fila", lambda job, fila, es_error=False: registradas.append(fila)
        )

        async def _analizar(**kw):
            analizadas.append(kw)
            return None

        monkeypatch.setattr(am, "_analizar_impl", _analizar)
        am._procesar_una_masiva(
            job_id="J1",
            indice=0,
            fila={
                "numero_factura": "HUS0000538275",
                "tabla_excel": "AU0601 SIN AUTORIZACION $ 804.000",
            },
            zip_map={},
            defaults={},
            overrides={},
            current_user=None,
        )

        assert len(analizadas) == 1 and analizadas[0]["fecha_recepcion"] is None
        assert [f["estado"] for f in registradas] == ["ok"]
