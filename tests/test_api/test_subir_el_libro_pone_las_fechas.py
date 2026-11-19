"""Al subir un libro de recepción, las glosas sin fecha la reciben solas (19-11-2026, PN-60).

Yesid: «como yo subo el excel ya deberia leer la fecha y traerla
automaticamente». Cada vez que termina la carga de un libro de recepción, el
motor les pone la fecha a las glosas que seguían sin ella y ya la encuentran
en los libros subidos (las reglas de PN-53), sin que nadie corra la
herramienta. El resultado de la carga dice cuántas.
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from app.models.db import AuditLogRecord, GlosaRecord
from app.services import fecha_de_recepcion_del_libro as fr
from tests.test_api.test_recepcion_la_pagina_no_promete_lo_que_no_hace import (  # noqa: F401
    Session,
    _importacion,
    _registro_limpio,
)


@pytest.fixture
def carga(Session, monkeypatch, tmp_path):  # noqa: F811
    """Corre la carga del libro por detrás, sin correos, con la base de la prueba."""
    import app.database as dbmod
    import app.services.email_service as es
    from app.api.routers import glosas as router_glosas

    monkeypatch.setenv("SOPORTES_ROOT", str(tmp_path))
    monkeypatch.setattr(dbmod, "SessionLocal", Session)

    async def _sin_correo(*a, **k):
        return 0

    monkeypatch.setattr(es, "enviar_resumen_importacion_recepcion", _sin_correo)

    def correr(rec_id=50):
        s = Session()
        s.add(_importacion([], rec_id=rec_id, estado="PROCESANDO"))
        s.commit()
        s.close()
        asyncio.run(
            router_glosas._procesar_recepcion_bg(
                rec_id, b"no importa", "a@hus.com", "AUDITOR", 1, "r"
            )
        )
        ruta = Path(router_glosas._recepcion_base_dir()) / f"{rec_id}.resumen.json"
        return json.loads(ruta.read_text(encoding="utf-8"))

    return correr


def _sembrar(Session):  # noqa: F811
    s = Session()
    libro = GlosaRecord(
        eps="MUTUAL SER",
        paciente="N/A",
        factura="HUS548170",
        valor_objetado=300_000,
        etapa="RESPUESTA A GLOSA",
        estado="PENDIENTE",
        fecha_recepcion=datetime(2026, 10, 3),
        consecutivo_dgh="88123",
        etapa_recepcion="INICIAL",
        modelo_ia="importacion_recepcion",
    )
    sin_fecha = GlosaRecord(
        eps="MUTUAL SER",
        paciente="P",
        factura="HUS0000548170",
        codigo_glosa="TA0201",
        valor_objetado=300_000,
        etapa="RESPUESTA A GLOSA",
        estado="RESPONDIDA",
        dictamen="<p>escrito</p>",
        dictamen_generado_en=datetime(2026, 10, 10, 15, tzinfo=timezone.utc),
        modelo_ia="groq/llama",
    )
    otra = GlosaRecord(
        eps="MUTUAL SER",
        paciente="P",
        factura="",
        codigo_glosa="TA0201",
        valor_objetado=300_000,
        etapa="RESPUESTA A GLOSA",
        estado="RESPONDIDA",
        dictamen="<p>escrito</p>",
        modelo_ia="groq/llama",
    )
    s.add_all([libro, sin_fecha, otra])
    s.commit()
    ids = (libro.id, sin_fecha.id, otra.id)
    s.close()
    return ids


def test_las_glosas_sin_fecha_la_reciben_y_el_resultado_lo_dice(Session, carga):  # noqa: F811
    libro_id, sin_fecha_id, otra_id = _sembrar(Session)

    resumen = carga()

    assert resumen["fechas_de_recepcion_puestas"] == 1
    s = Session()
    try:
        assert s.get(GlosaRecord, sin_fecha_id).fecha_recepcion == datetime(2026, 10, 3)
        assert s.get(GlosaRecord, otra_id).fecha_recepcion is None, "sin factura no se toca"
        (nota,) = s.query(AuditLogRecord).filter_by(accion=fr.ACCION).all()
        assert (nota.registro_id, nota.usuario_email) == (sin_fecha_id, "a@hus.com")
        assert nota.detalle == (
            f"Tomada del libro de recepción, por la factura: la glosa GL-{libro_id} entró "
            "por ese libro con esa fecha (PN-60)."
        )
    finally:
        s.close()


def test_sin_nada_que_poner_dice_cero(Session, carga):  # noqa: F811
    assert carga()["fechas_de_recepcion_puestas"] == 0


def test_la_pantalla_lo_muestra():
    html = (Path(__file__).resolve().parents[2] / "static" / "importar-recepcion.html").read_text(
        encoding="utf-8"
    )
    assert "var nFechas = Number(d.fechas_de_recepcion_puestas || 0);" in html
    assert "' glosas que no tenían fecha de recepción la tomaron'" in html
    assert "cajaFechas.textContent" in html, "se escribe como texto, no como HTML"
