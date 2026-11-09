"""Qué pantalla abre cada rol, guardado (09-11-2026, PN-26).

Yesid aprobó el menú por etapas y «todas las demas implementaciones». Una de
ellas era medir, con un contador que no se borre al reiniciar, qué pantalla
abre cada rol: lo que nadie abre puede bajar a «En prueba». Se guarda el rol,
nunca quién.
"""

from __future__ import annotations

from datetime import date

import pytest

from app.database import SessionLocal, engine
from app.models.db import Base, UsoPantallaRecord
from app.services import uso_pantallas

HOY = date(2026, 11, 9)


@pytest.fixture
def db():
    Base.metadata.create_all(bind=engine)
    s = SessionLocal()
    s.query(UsoPantallaRecord).delete()
    s.commit()
    try:
        yield s
    finally:
        s.query(UsoPantallaRecord).delete()
        s.commit()
        s.close()


def test_abrir_otra_vez_suma_en_el_mismo_renglon(db):
    assert uso_pantallas.registrar(db, "bandeja", "AUDITOR", hoy=HOY)
    assert uso_pantallas.registrar(db, "bandeja", "AUDITOR", hoy=HOY)
    assert uso_pantallas.registrar(db, "bandeja", "COORDINADOR", hoy=HOY)
    filas = db.query(UsoPantallaRecord).order_by(UsoPantallaRecord.rol).all()
    assert [(f.pantalla, f.rol, f.veces) for f in filas] == [
        ("bandeja", "AUDITOR", 2),
        ("bandeja", "COORDINADOR", 1),
    ]


def test_no_guarda_quien_la_abrio():
    """Es para decidir el menú, no para medir a las personas."""
    columnas = set(UsoPantallaRecord.__table__.columns.keys())
    assert columnas == {"id", "fecha", "pantalla", "rol", "veces"}


@pytest.mark.parametrize(
    "nombre", ["", "   ", "Bandeja; DROP", "../clasica", "x" * 61, "1bandeja", "bandeja glosas"]
)
def test_lo_que_no_es_una_pantalla_no_se_guarda(db, nombre):
    assert uso_pantallas.registrar(db, nombre, "AUDITOR", hoy=HOY) is False
    assert db.query(UsoPantallaRecord).count() == 0


def test_el_nombre_se_guarda_limpio_y_un_rol_raro_va_como_otro(db):
    assert uso_pantallas.registrar(db, "  Mis-Glosas ", "", hoy=HOY)
    f = db.query(UsoPantallaRecord).one()
    assert (f.pantalla, f.rol, f.veces) == ("mis-glosas", "OTRO", 1)


def test_el_resumen_cuenta_por_rol_solo_en_los_dias_pedidos(db):
    uso_pantallas.registrar(db, "bandeja", "AUDITOR", hoy=date(2026, 11, 9))
    uso_pantallas.registrar(db, "bandeja", "AUDITOR", hoy=date(2026, 11, 3))
    uso_pantallas.registrar(db, "bandeja", "VIEWER", hoy=date(2026, 11, 3))
    uso_pantallas.registrar(db, "informes", "SUPER_ADMIN", hoy=date(2026, 11, 8))
    # Hace más de 7 días: no entra en una semana, sí en dos.
    uso_pantallas.registrar(db, "salud-total", "AUDITOR", hoy=date(2026, 10, 30))

    semana = uso_pantallas.resumen(db, dias=7, hoy=HOY)
    assert (semana["desde"], semana["hasta"], semana["dias"]) == ("2026-11-03", "2026-11-09", 7)
    assert semana["total"] == 4
    assert semana["por_pantalla"] == [
        {"pantalla": "bandeja", "total": 3, "por_rol": {"AUDITOR": 2, "VIEWER": 1}},
        {"pantalla": "informes", "total": 1, "por_rol": {"SUPER_ADMIN": 1}},
    ]
    assert semana["midiendo_desde"] == "2026-10-30"

    dos = uso_pantallas.resumen(db, dias=14, hoy=HOY)
    assert [p["pantalla"] for p in dos["por_pantalla"]] == ["bandeja", "informes", "salud-total"]


def test_sin_nada_anotado_el_resumen_lo_dice(db):
    r = uso_pantallas.resumen(db, hoy=HOY)
    assert r["total"] == 0 and r["por_pantalla"] == [] and r["midiendo_desde"] is None
    assert r["dias"] == uso_pantallas.DIAS_POR_DEFECTO == 14


@pytest.mark.parametrize("pedidos,quedan", [(0, 14), (-3, 1), (5000, 365)])
def test_los_dias_se_quedan_entre_1_y_365(db, pedidos, quedan):
    assert uso_pantallas.resumen(db, dias=pedidos, hoy=HOY)["dias"] == quedan
