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
    uso_pantallas.volcar(s)  # lo que haya quedado en memoria de otra prueba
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


# ── Por tandas (10-11-2026) ─────────────────────────────────────────────────
#
# En el PC, «¿Qué está lento?» mostró el aviso de cada pantalla en 982 ms de
# promedio y 2,8 s en el peor caso: una escritura por cada pantalla abierta.
# Ahora se suma en memoria y se escribe por tandas.


def test_anotar_no_toca_la_base_y_volcar_escribe_la_suma(db):
    for _ in range(3):
        assert uso_pantallas.anotar("bandeja", "AUDITOR", hoy=HOY)
    assert uso_pantallas.anotar("inicio", "coordinador", hoy=HOY)
    assert uso_pantallas.anotar("../clasica", "AUDITOR", hoy=HOY) is False
    assert db.query(UsoPantallaRecord).count() == 0
    assert uso_pantallas.volcar(db) == 4
    filas = {(f.pantalla, f.rol): f.veces for f in db.query(UsoPantallaRecord)}
    assert filas == {("bandeja", "AUDITOR"): 3, ("inicio", "COORDINADOR"): 1}
    # Una segunda tanda suma en el mismo renglón.
    uso_pantallas.anotar("bandeja", "AUDITOR", hoy=HOY)
    assert uso_pantallas.volcar(db) == 1
    assert db.query(UsoPantallaRecord).filter_by(pantalla="bandeja").one().veces == 4


def test_cuando_toca_escribir(db, monkeypatch):
    monkeypatch.setattr(uso_pantallas, "VOLCAR_DESDE", 3)
    uso_pantallas.volcar(db)  # deja el reloj en cero
    # El reloj con que falló el gate del 18-11-2026: (970,83 + 60) - 970,83 da
    # 59,999999999999886 y no 60, así que mirar justo en el borde falla en uno de
    # cada cincuenta relojes. Se fija ese valor para que la prueba sea la misma
    # en cada corrida.
    monkeypatch.setattr(uso_pantallas, "_ultimo_volcado", [970.830138121])
    ahora = uso_pantallas._ultimo_volcado[0]
    assert uso_pantallas.toca_volcar(ahora + 1) is False  # no hay nada anotado
    uso_pantallas.anotar("bandeja", "AUDITOR", hoy=HOY)
    assert uso_pantallas.toca_volcar(ahora + 1) is False
    # Pasado el minuto, toca. Se mira un segundo después, no justo en el borde.
    assert uso_pantallas.toca_volcar(ahora + uso_pantallas.VOLCAR_CADA_SEGUNDOS + 1) is True
    uso_pantallas.anotar("bandeja", "AUDITOR", hoy=HOY)
    uso_pantallas.anotar("bandeja", "AUDITOR", hoy=HOY)
    assert uso_pantallas.toca_volcar(ahora + 1) is True  # ya se juntaron 3


def test_si_la_base_falla_la_cuenta_no_se_pierde(db, monkeypatch):
    uso_pantallas.anotar("bandeja", "AUDITOR", hoy=HOY)
    uso_pantallas.anotar("inicio", "AUDITOR", hoy=HOY)

    def _falla(*_a, **_k):
        raise RuntimeError("la base está ocupada")

    monkeypatch.setattr(uso_pantallas, "_sumar", _falla)
    assert uso_pantallas.volcar(db) == 0
    monkeypatch.undo()
    assert uso_pantallas.volcar(db) == 2
    assert db.query(UsoPantallaRecord).count() == 2
