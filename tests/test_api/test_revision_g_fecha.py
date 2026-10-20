"""/analizar guarda la fecha de radicación de la factura (séptima revisión en
contra, 20-10-2026).

/analizar guardaba la fecha de recepción de la glosa pero no la de radicación
de la factura que el gestor escribe en «F. Radicación». Con las dos fechas el
motor cuenta los días hábiles y, si la entidad glosó tarde, contesta RE9502
(«ACEPTACIÓN TÁCITA, ART. 57 LEY 1438»). Pero «Re-analizar» y «Generar
respuestas en lote» arman la glosa con las fechas GUARDADAS (DS-15, 07-10:
«que use las fechas guardadas»), y sin la de radicación el motor ya no veía
la extemporaneidad: la glosa pasaba a RE9901 en la base, en el papel y en el
Excel del DGH. En el lote era peor: el papel perdía la extemporaneidad y el
código de la base se quedaba en RE9502, porque el lote solo lo escribe si está
vacío; papel y base decían cosas distintas.

El arreglo es un dato, sin redes nuevas sobre el papel: /analizar guarda
`fecha_radicacion_factura` al crear la fila. Si la fila ya existía (el
anti-duplicado), solo la llena cuando está vacía, para no pisar la que trajo
la importación de recepción. Sin fecha en el formulario no se inventa nada.

Corre el motor de verdad, con la IA reemplazada por un texto fijo.
"""

from __future__ import annotations

import re
import time
from datetime import date, datetime

from app.models.db import DictamenVersionRecord, GlosaRecord
from tests.test_api.test_revision_b_plata import (  # noqa: F401 — fixtures
    _analizar,
    _guardada,
    client,
    db_session,
    llamadas_ia,
)

# La factura se radicó el 02-01-2026 y la glosa llegó el 30-06-2026: muchos
# más de 20 días hábiles (art. 57 de la Ley 1438 de 2011).
RADICACION = "2026-01-02"
RECEPCION = "2026-06-30"


def _plano(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or "")).strip().upper()


def _dice_extemporanea(html) -> bool:
    papel = _plano(html)
    return "RE9502" in papel and "EXTEMPOR" in papel and "ACEPTACIÓN TÁCITA" in papel


def _la_glosa(db_session):  # noqa: F811
    db_session.expire_all()
    return db_session.query(GlosaRecord).one()


def _dia(valor):
    return valor.date() if isinstance(valor, datetime) else valor


def _codigo_del_papel(html) -> str:
    """El código RE del cuadro del papel (el primero que aparece)."""
    m = re.search(r"\bRE\d{4}\b", _plano(html))
    return m.group(0) if m else ""


def _analizar_extemporanea(client):  # noqa: F811
    r = _analizar(client, fecha_radicacion=RADICACION, fecha_recepcion=RECEPCION)
    assert r.status_code == 200, r.text
    return r


def test_analizar_guarda_la_fecha_de_radicacion(client, db_session):  # noqa: F811
    from app.services.exportar_dgh import codigo_respuesta_efectivo, generar_filas_dgh

    _analizar_extemporanea(client)
    g = _la_glosa(db_session)
    assert g.codigo_respuesta == "RE9502"
    assert _dice_extemporanea(g.dictamen)
    assert _dia(g.fecha_radicacion_factura) == date(2026, 1, 2)
    assert _dia(g.fecha_recepcion) == date(2026, 6, 30)
    assert codigo_respuesta_efectivo(g) == "RE9502"
    # Efecto en el Excel del DGH: la columna FacturaCartera.Fecha sale con la
    # fecha de radicación que escribió el gestor (antes salía `creado_en`).
    fila = generar_filas_dgh(db_session, [g])[0]
    assert fila["FacturaCartera.Fecha"].startswith("02/01/2026")
    assert fila["CODIGO RESPUESTA"] == "RE9502"


def test_analizar_async_tambien_la_guarda(client, db_session):  # noqa: F811
    """El camino de la pantalla (y de «⚡ Analizar todos»): /analizar/async."""
    from tests.test_api.test_revision_b_plata import _datos

    r = client.post(
        "/analizar/async",
        data=_datos(fecha_radicacion=RADICACION, fecha_recepcion=RECEPCION),
    )
    assert r.status_code == 202, r.text
    tid = r.json()["trace_id"]
    fin, ultimo = time.time() + 15, {}
    while time.time() < fin:
        ultimo = client.get(f"/analizar/resultado/{tid}").json()
        if ultimo.get("estado") != "en_curso":
            break
        time.sleep(0.05)
    assert ultimo.get("estado") == "listo", ultimo
    g = _la_glosa(db_session)
    assert _dia(g.fecha_radicacion_factura) == date(2026, 1, 2)
    assert g.codigo_respuesta == "RE9502"


def test_reanalizar_sigue_extemporanea(client, db_session):  # noqa: F811
    from app.services.exportar_dgh import codigo_respuesta_efectivo

    _analizar_extemporanea(client)
    g = _la_glosa(db_session)
    r = client.post(f"/glosas/{g.id}/reanalizar", json={"tono": "conciliador"})
    assert r.status_code == 200, r.text
    g = _la_glosa(db_session)
    assert (g.estado, float(g.valor_aceptado or 0), g.codigo_respuesta) == (
        "RESPONDIDA",
        0.0,
        "RE9502",
    )
    assert _dice_extemporanea(g.dictamen)
    assert codigo_respuesta_efectivo(g) == "RE9502"
    # Y la versión que creó /analizar se puede restaurar: dice la misma plata.
    crear = (
        db_session.query(DictamenVersionRecord)
        .filter(DictamenVersionRecord.glosa_id == g.id)
        .order_by(DictamenVersionRecord.id.asc())
        .first()
    )
    r = client.post(f"/glosas/{g.id}/versiones/{crear.id}/restaurar")
    assert r.status_code == 200, r.text


def test_el_lote_con_regenerar_sigue_extemporanea(client, db_session):  # noqa: F811
    _analizar_extemporanea(client)
    g = _la_glosa(db_session)
    r = client.post("/glosas/generar-lote", json={"glosa_ids": [g.id], "sobrescribir": True})
    assert r.status_code == 200, r.text
    assert r.json()["procesadas"] == 1, r.json()
    g = _la_glosa(db_session)
    assert g.codigo_respuesta == "RE9502"
    assert _dice_extemporanea(g.dictamen)
    # Papel y base dicen lo mismo.
    assert _codigo_del_papel(g.dictamen) == g.codigo_respuesta


def test_la_fecha_de_la_importacion_no_se_pisa(client, db_session, caplog):  # noqa: F811
    """La glosa importada trae su fecha de radicación. El gestor la analiza con
    otra fecha en el formulario: la base conserva la de la importación, y el
    registro del servidor deja la constancia de las dos fechas."""
    g = _guardada(
        db_session,
        estado="RADICADA",
        dictamen="",
        fecha_radicacion_factura=datetime(2026, 1, 2, 0, 1),
        modelo_ia="importacion_recepcion",
    )
    r = _analizar(client, fecha_radicacion="2026-06-01", fecha_recepcion=RECEPCION)
    assert r.status_code == 200, r.text
    filas = db_session.query(GlosaRecord).all()
    assert [f.id for f in filas] == [g.id], "el anti-duplicado debía reutilizar la fila"
    db_session.refresh(g)
    assert g.fecha_radicacion_factura == datetime(2026, 1, 2, 0, 1)
    avisos = [r.getMessage() for r in caplog.records if "[FECHA-RADICACION]" in r.getMessage()]
    assert avisos and "2026-06-01" in avisos[0] and "2026-01-02" in avisos[0], avisos


def test_la_fila_sin_fecha_la_recibe_del_formulario(client, db_session):  # noqa: F811
    """Una fila ya guardada sin fecha de radicación la toma del formulario."""
    g = _guardada(db_session)
    assert g.fecha_radicacion_factura is None
    r = _analizar_extemporanea(client)
    assert r.status_code == 200, r.text
    assert [f.id for f in db_session.query(GlosaRecord).all()] == [g.id]
    db_session.refresh(g)
    assert _dia(g.fecha_radicacion_factura) == date(2026, 1, 2)
    assert g.codigo_respuesta == "RE9502"


def test_sin_fecha_en_el_formulario_no_se_inventa(client, db_session):  # noqa: F811
    r = _analizar(client)
    assert r.status_code == 200, r.text
    g = _la_glosa(db_session)
    assert g.fecha_radicacion_factura is None


def test_sin_fecha_en_el_formulario_la_fila_guardada_queda_igual(client, db_session):  # noqa: F811
    g = _guardada(db_session, fecha_radicacion_factura=datetime(2026, 1, 2, 0, 1))
    r = _analizar(client)
    assert r.status_code == 200, r.text
    db_session.refresh(g)
    assert g.fecha_radicacion_factura == datetime(2026, 1, 2, 0, 1)
    g2 = _guardada(db_session, factura="HUS0000538276")
    r = _analizar(client, numero_factura="HUS0000538276")
    assert r.status_code == 200, r.text
    db_session.refresh(g2)
    assert g2.fecha_radicacion_factura is None
