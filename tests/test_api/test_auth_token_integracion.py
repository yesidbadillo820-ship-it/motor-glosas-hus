"""La llave de larga duración ya no existe (09-12-2026, P-199 punto 4; G-73).

Yesid, 09-12-2026: «quite el escritorio remoto y la llave de larga duración».

`POST /auth/token-integracion` daba, a quien fuera de administración, una llave de
hasta 730 días que entraba al motor como otra cuenta y sin clave. Era para
`tools/jumpbox_sync.py`, el programa que subía los soportes al motor de la nube.
Ahora:

- la ruta ya no está, y la pantalla de Diagnóstico ya no tiene la tarjeta;
- una llave que se haya dado antes ya no entra, aunque no haya vencido ni se haya
  desactivado su cuenta: la rechazan las dos puertas que leen el token
  (`app/api/deps.py` y `app/core/por_detras.py`, con `token_sigue_vigente`).

Aquí se usan tokens de verdad, sin reemplazar al usuario: la prueba es que el motor
los rechace él solo.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth import (
    TIPO_INTEGRACION,
    create_access_token,
    datos_del_token_de_sesion,
    get_password_hash,
    token_sigue_vigente,
)
from app.database import Base, get_db
from app.models.db import AuditLogRecord, UsuarioRecord

CLAVE_ADMIN = "Admin2026a"


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    s.add_all(
        [
            UsuarioRecord(
                id=1,
                email="admin@ejemplo.test",
                nombre="Administración",
                rol="SUPER_ADMIN",
                activo=1,
                must_change_password=0,
                password_hash=get_password_hash(CLAVE_ADMIN),
            ),
            UsuarioRecord(
                id=2,
                email="programa.soportes@ejemplo.test",
                nombre="Programa de soportes",
                rol="AUDITOR",
                activo=1,
                must_change_password=0,
                password_hash=get_password_hash("Programa2026a"),
            ),
        ]
    )
    s.commit()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


@pytest.fixture
def client(db_session):
    from app.main import app

    app.dependency_overrides[get_db] = lambda: db_session
    try:
        with TestClient(app) as c:
            yield c
    finally:
        app.dependency_overrides.clear()


def _admin(client) -> str:
    r = client.post("/token", data={"username": "admin@ejemplo.test", "password": CLAVE_ADMIN})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def _llave_de_antes(correo: str = "programa.soportes@ejemplo.test", dias: int = 365) -> str:
    """Una llave como las que daba la ruta: `tipo` «integracion», sin `ses`."""
    return create_access_token(
        data={"sub": correo, "tipo": TIPO_INTEGRACION}, expires_delta=timedelta(days=dias)
    )


class TestYaNoSeGenera:
    def test_la_ruta_ya_no_esta(self, client, db_session):
        r = client.post(
            "/auth/token-integracion",
            data={"email": "programa.soportes@ejemplo.test", "dias": "365"},
            headers={"Authorization": f"Bearer {_admin(client)}"},
        )
        assert r.status_code in (404, 405), r.text
        assert "access_token" not in r.text
        assert (
            db_session.query(AuditLogRecord).filter_by(accion="LLAVE_DE_INTEGRACION").count() == 0
        )

    def test_el_motor_no_la_publica(self, client):
        rutas = {getattr(r, "path", "") for r in client.app.routes}
        assert "/auth/token-integracion" not in rutas


class TestLaQueSeDioAntesYaNoEntra:
    def test_no_entra_aunque_no_haya_vencido(self, client):
        r = client.get("/usuarios/yo", headers={"Authorization": f"Bearer {_llave_de_antes()}"})
        assert r.status_code == 401, r.text

    def test_tampoco_con_la_cuenta_de_administracion(self, client):
        llave = _llave_de_antes("admin@ejemplo.test", dias=730)
        r = client.get("/usuarios/", headers={"Authorization": f"Bearer {llave}"})
        assert r.status_code == 401, r.text

    def test_la_de_una_persona_si_entra(self, client):
        """El cambio es solo para la llave: la sesión de siempre sigue igual."""
        r = client.get("/usuarios/yo", headers={"Authorization": f"Bearer {_admin(client)}"})
        assert r.status_code == 200, r.text

    def test_la_regla_esta_en_el_control_comun(self, db_session):
        """Las dos puertas que leen el token (`app/api/deps.py` y
        `app/core/por_detras.py`) preguntan a `token_sigue_vigente`."""
        admin = db_session.get(UsuarioRecord, 1)
        assert token_sigue_vigente({"sub": admin.email, "tipo": TIPO_INTEGRACION}, admin) is False
        assert token_sigue_vigente({"sub": admin.email, **datos_del_token_de_sesion(admin)}, admin)
