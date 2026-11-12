"""Importar recepción sin mandar correo (11-11-2026).

Yesid, 11-11-2026, con el Excel del día ya escogido en «Importar recepción»:
«quiero subir un archivo pero no quiero que se envie a los gestores el correo».
No había cómo: subir era avisar. Salían siempre dos correos, el resumen
(«N glosas importadas desde recepción») y, al terminar la IA, el
Excel-respuesta a cada gestor.

Con la casilla «No enviar correos de esta importación»:
- las glosas se registran y la IA las contesta igual;
- no sale ninguno de los dos correos;
- la importación queda en un estado propio, que no es LISTO: así «Retomar la
  IA» tampoco manda el correo después (LISTO quiere decir «falta mandarlo»);
- queda anotado en el registro de actividad que fue sin correo.

Sin la casilla, todo sigue como antes.
"""

from __future__ import annotations

from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import (
    AuditLogRecord,
    GlosaRecord,
    ImportacionRecepcionRecord,
    UsuarioRecord,
)
from tests.test_api.test_recepcion_la_pagina_no_promete_lo_que_no_hace import (
    _glosa,
    _importacion,
    _letrero,
)


@pytest.fixture
def Session():
    eng = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    yield sessionmaker(bind=eng)
    eng.dispose()


@pytest.fixture(autouse=True)
def _registro_limpio():
    from app.services import lotes_recepcion

    lotes_recepcion._vaciar_para_pruebas()
    yield
    lotes_recepcion._vaciar_para_pruebas()


def _excel() -> bytes:
    libro = Workbook()
    hoja = libro.active
    hoja.title = "RECEPCION"
    hoja.append(
        [
            "GESTOR",
            "ENTIDAD",
            "FACTURA",
            "CONSECUTIVO DGH",
            "VALOR GLOSA",
            "FECHA RECEPCION",
            "VENCE",
        ]
    )
    hoja.append(
        ["GESTOR DE PRUEBA", "ENTIDAD DE PRUEBA", "HUS0000500077", "175108", "1.234,50"]
        + ["05/05/2026", "25/05/2026"]
    )
    salida = BytesIO()
    libro.save(salida)
    return salida.getvalue()


@pytest.fixture
def motor(Session, tmp_path, monkeypatch):
    """El motor con el correo y la IA de mentira: anota cada cosa que se intenta."""
    monkeypatch.setenv("SOPORTES_ROOT", str(tmp_path))

    import app.database as dbmod
    import app.services.auto_responder_service as ar
    import app.services.email_service as es
    import app.services.posthog_service as ph

    monkeypatch.setattr(dbmod, "SessionLocal", Session)
    hecho = {"lote_con_correo": [], "solo_ia": [], "resumen_por_correo": 0, "correos": []}

    async def _lote_con_correo(glosa_ids, *a, **k):
        hecho["lote_con_correo"].append(list(glosa_ids))
        return {"excel_emails": {"enviados": 1}}

    async def _solo_ia(glosa_ids, *a, **k):
        hecho["solo_ia"].append(list(glosa_ids))
        return {"total": len(glosa_ids)}

    async def _resumen(resumen, db=None):
        hecho["resumen_por_correo"] += 1
        return 1

    def _un_correo(destinatario, asunto, *a, **k):
        # Lo último antes de salir del motor: cualquier correo pasa por aquí.
        hecho["correos"].append((destinatario, asunto))
        return True

    monkeypatch.setattr(ar, "procesar_lote_y_enviar_excel", _lote_con_correo)
    monkeypatch.setattr(ar, "procesar_lote", _solo_ia)
    monkeypatch.setattr(es, "enviar_resumen_importacion_recepcion", _resumen)
    monkeypatch.setattr(es, "_enviar_sync", _un_correo)
    monkeypatch.setattr(ph, "capture", lambda *a, **k: None)

    from app.api.deps import get_usuario_actual
    from app.main import app

    quien = UsuarioRecord(
        id=1, email="a@hus.com", nombre="A", rol="COORDINADOR", activo=1, password_hash="x"
    )
    app.dependency_overrides[get_db] = lambda: iter([Session()]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: quien
    try:
        yield TestClient(app), hecho
    finally:
        app.dependency_overrides.clear()


def _subir(cliente, **campos):
    archivo = {
        "archivo": (
            "recepcion.xlsx",
            _excel(),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    }
    return cliente.post("/glosas/importar-recepcion", files=archivo, data=campos or None)


def test_con_la_casilla_no_sale_ningun_correo(motor, Session):
    from app.services import lotes_recepcion

    cliente, hecho = motor
    r = _subir(cliente, sin_correo="true")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["sin_correo"] is True
    assert "No se enviará ningún correo" in d["mensaje"]
    rec_id = d["recepcion_import_id"]

    # Ni el resumen, ni el lote que manda el Excel-respuesta, ni un correo suelto.
    assert hecho["resumen_por_correo"] == 0
    assert hecho["lote_con_correo"] == []
    assert hecho["correos"] == []

    # Lo demás se hizo: la glosa quedó registrada y fue a la IA.
    s = Session()
    ids = [g.id for g in s.query(GlosaRecord).all()]
    assert len(ids) == 1
    assert hecho["solo_ia"] == [ids]

    # La importación no queda en LISTO («falta mandar el correo»).
    rec = s.query(ImportacionRecepcionRecord).filter_by(id=rec_id).one()
    assert rec.estado == lotes_recepcion.SIN_CORREO
    assert len(rec.estado) <= 20  # lo que cabe en la columna

    # La pantalla lo sabe: por el resumen y por el historial.
    resumen = cliente.get(f"/glosas/importar-recepcion/{rec_id}/status").json()["resumen"]
    assert resumen["sin_correo"] is True
    assert resumen["correos_enviados"] == 0
    assert resumen["excel_respuesta_programado"] is False
    assert resumen["total"] == 1
    fila = next(
        i
        for i in cliente.get("/glosas/importar-recepcion/historial").json()["importaciones"]
        if i["id"] == rec_id
    )
    assert fila["estado"] == lotes_recepcion.SIN_CORREO
    assert fila["descargable"] is True  # el Excel-respuesta se baja de ahí

    # Y queda anotado quién subió sin correo.
    anotado = s.query(AuditLogRecord).filter_by(accion="IMPORTAR_RECEPCION").one()
    assert "correo=no" in anotado.detalle
    s.close()


@pytest.mark.parametrize("campos", [{}, {"sin_correo": "false"}])
def test_sin_la_casilla_todo_sigue_como_antes(motor, Session, campos):
    cliente, hecho = motor
    r = _subir(cliente, **campos)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["sin_correo"] is False
    assert "No se enviará" not in d["mensaje"]

    s = Session()
    ids = [g.id for g in s.query(GlosaRecord).all()]
    assert hecho["lote_con_correo"] == [ids]  # el lote que manda el Excel-respuesta
    assert hecho["resumen_por_correo"] == 1  # y el resumen a los gestores
    assert hecho["solo_ia"] == []

    rec = s.query(ImportacionRecepcionRecord).filter_by(id=d["recepcion_import_id"]).one()
    assert rec.estado == "LISTO"
    resumen = cliente.get(f"/glosas/importar-recepcion/{rec.id}/status").json()["resumen"]
    assert resumen["sin_correo"] is False
    assert resumen["correos_enviados"] == 1
    assert (
        "correo=no"
        not in s.query(AuditLogRecord).filter_by(accion="IMPORTAR_RECEPCION").one().detalle
    )
    s.close()


def test_retomar_la_ia_de_una_importacion_sin_correo_tampoco_manda(motor, Session, monkeypatch):
    """El motor se cayó a mitad del lote: quedan glosas sin respuesta. Al
    retomarlas la IA trabaja, pero el correo que se pidió no mandar no sale."""
    from app.services import lotes_recepcion

    lanzados = []
    monkeypatch.setattr(lotes_recepcion, "_lanzar", lambda **plan: lanzados.append(plan))
    s = Session()
    s.add_all(
        [
            _glosa(1, _letrero()),
            _glosa(2, _letrero()),
            _importacion([1, 2], estado=lotes_recepcion.SIN_CORREO),
        ]
    )
    s.commit()
    s.close()

    cliente, hecho = motor
    r = cliente.post("/glosas/importar-recepcion/11/retomar-ia")
    assert r.status_code == 200, r.text
    assert r.json()["relanzadas"] == 2
    assert r.json()["manda_correo"] is False
    (plan,) = lanzados
    assert plan["mandar_correo"] is False
    assert plan["excel_original"] == b"" and plan["resumen"] == {}
    assert hecho["correos"] == []


def test_la_misma_importacion_en_listo_si_lo_mandaria(motor, Session, monkeypatch):
    """La prueba de al lado, al revés: con LISTO «Retomar la IA» sí manda el
    correo al terminar. Por eso la importación sin correo no puede ser LISTO."""
    from app.services import lotes_recepcion

    lanzados = []
    monkeypatch.setattr(lotes_recepcion, "_lanzar", lambda **plan: lanzados.append(plan))
    s = Session()
    s.add_all([_glosa(1, _letrero()), _importacion([1], estado="LISTO")])
    s.commit()
    s.close()

    cliente, _ = motor
    r = cliente.post("/glosas/importar-recepcion/11/retomar-ia")
    assert r.status_code == 200, r.text
    assert r.json()["manda_correo"] is True
    assert lanzados[0]["mandar_correo"] is True


def test_el_correo_que_ya_salio_no_cambia_el_estado_sin_correo(Session, monkeypatch):
    """Nada vuelve a poner en LISTO, ENVIADO o PARCIAL una importación sin
    correo: el que actualiza el estado después de un envío no la toca."""
    import app.database as dbmod
    from app.services import lotes_recepcion
    from app.services.auto_responder_service import _actualizar_estado_recepcion

    monkeypatch.setattr(dbmod, "SessionLocal", Session)
    s = Session()
    s.add(_importacion([], estado=lotes_recepcion.SIN_CORREO))
    s.commit()
    s.close()

    _actualizar_estado_recepcion(11, {"enviados": 3, "gestores_sin_email": []})

    s = Session()
    assert s.query(ImportacionRecepcionRecord).one().estado == lotes_recepcion.SIN_CORREO
    s.close()
