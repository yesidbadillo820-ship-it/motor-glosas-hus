"""Las rutas del contador de uso (09-11-2026, PN-26).

- POST /uso/pantalla: cualquier sesión avisa qué pantalla abrió; se anota su
  rol, no su nombre. Sin sesión, nada.
- GET /uso/pantallas: el resumen, solo para coordinación y administración
  (Diagnóstico lo muestra).
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.auth import create_access_token, get_password_hash
from app.database import SessionLocal, engine
from app.main import app
from app.models.db import Base, UsoPantallaRecord, UsuarioRecord
from app.services import uso_pantallas

CORREOS = {
    "AUDITOR": "uso.gestor@ejemplo.test",
    "COORDINADOR": "uso.coordinacion@ejemplo.test",
    "SUPER_ADMIN": "uso.admin@ejemplo.test",
}


@pytest.fixture
def cliente(monkeypatch):
    # La tanda se escribe por minuto (10-11-2026): aquí, solo cuando la prueba
    # lo pide, para que no dependa del reloj.
    monkeypatch.setattr(uso_pantallas, "VOLCAR_CADA_SEGUNDOS", 10**9)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    uso_pantallas.volcar(db)  # lo que haya quedado en memoria de otra prueba
    db.query(UsoPantallaRecord).delete()
    for rol, correo in CORREOS.items():
        db.query(UsuarioRecord).filter(UsuarioRecord.email == correo).delete()
        db.add(
            UsuarioRecord(
                nombre=f"Prueba de uso {rol}",
                email=correo,
                password_hash=get_password_hash("NoSeUsa-123"),
                rol=rol,
                activo=1,
                must_change_password=0,
            )
        )
    db.commit()
    db.close()
    with TestClient(app) as c:
        yield c
    db = SessionLocal()
    uso_pantallas.volcar(db)
    db.query(UsoPantallaRecord).delete()
    db.query(UsuarioRecord).filter(UsuarioRecord.email.in_(list(CORREOS.values()))).delete(
        synchronize_session=False
    )
    db.commit()
    db.close()


def _con(rol: str) -> dict:
    return {"Authorization": f"Bearer {create_access_token({'sub': CORREOS[rol]})}"}


def test_sin_sesion_no_se_anota_nada(cliente):
    assert cliente.post("/uso/pantalla", json={"pantalla": "bandeja"}).status_code == 401
    assert cliente.get("/uso/pantallas").status_code == 401


def test_el_gestor_anota_y_queda_su_rol_no_su_nombre(cliente):
    r = cliente.post("/uso/pantalla", json={"pantalla": "mis-glosas"}, headers=_con("AUDITOR"))
    assert r.status_code == 204
    db = SessionLocal()
    try:
        # 10-11-2026: se suma en memoria; la base se escribe por tandas.
        assert db.query(UsoPantallaRecord).count() == 0
        assert uso_pantallas.volcar(db) == 1
        f = db.query(UsoPantallaRecord).one()
        assert (f.pantalla, f.rol, f.veces) == ("mis-glosas", "AUDITOR", 1)
    finally:
        db.close()


def test_muchas_aperturas_se_escriben_solas_despues_de_contestar(cliente, monkeypatch):
    """Al juntar `VOLCAR_DESDE` aperturas, la tanda se escribe sola, después de
    contestar la petición: la página nunca espera a la base."""
    monkeypatch.setattr(uso_pantallas, "VOLCAR_DESDE", 3)
    for _ in range(3):
        r = cliente.post("/uso/pantalla", json={"pantalla": "bandeja"}, headers=_con("AUDITOR"))
        assert r.status_code == 204
    db = SessionLocal()
    try:
        f = db.query(UsoPantallaRecord).one()
        assert (f.pantalla, f.rol, f.veces) == ("bandeja", "AUDITOR", 3)
    finally:
        db.close()


def test_un_nombre_raro_no_da_error_ni_se_guarda(cliente):
    r = cliente.post("/uso/pantalla", json={"pantalla": "../clasica"}, headers=_con("AUDITOR"))
    assert r.status_code == 204
    assert (
        cliente.post("/uso/pantalla", json={"pantalla": ""}, headers=_con("AUDITOR")).status_code
        == 422
    )
    db = SessionLocal()
    try:
        assert db.query(UsoPantallaRecord).count() == 0
    finally:
        db.close()


def test_el_resumen_es_de_coordinacion_y_administracion(cliente):
    cliente.post("/uso/pantalla", json={"pantalla": "bandeja"}, headers=_con("AUDITOR"))
    cliente.post("/uso/pantalla", json={"pantalla": "bandeja"}, headers=_con("SUPER_ADMIN"))
    assert cliente.get("/uso/pantallas", headers=_con("AUDITOR")).status_code == 403
    for rol in ("COORDINADOR", "SUPER_ADMIN"):
        r = cliente.get("/uso/pantallas?dias=7", headers=_con(rol))
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["dias"] == 7 and d["total"] == 2
        assert d["por_pantalla"] == [
            {"pantalla": "bandeja", "total": 2, "por_rol": {"AUDITOR": 1, "SUPER_ADMIN": 1}}
        ]
    assert cliente.get("/uso/pantallas?dias=0", headers=_con("SUPER_ADMIN")).status_code == 422
