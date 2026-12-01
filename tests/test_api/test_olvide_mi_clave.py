"""«¿Olvidó su clave?» en la entrada (01-12-2026, PN-96).

Yesid, 01-12-2026, sobre la lista de lo que se le podría copiar a Medifolios:
«sigue con el 2» (el 2 era «"¿Olvidó su clave?" en la entrada: hoy no está»).

Las claves las pone administración con «Clave» (PN-33), así que la entrada no
manda un enlace por correo: anota el pedido, administración lo ve y le pone una
clave, y la página le pide cambiarla al entrar. Se comprueba:

- el servicio (app/services/clave_olvidada.py): qué anota, qué no, cada cuánto;
- la ruta pública POST /auth/olvide-mi-clave: contesta lo mismo exista o no el
  correo, y tiene límite de intentos;
- lo de administración: GET /usuarios/pedidos-de-clave, la marca en la lista de
  Usuarios, y que el pedido se quita al poner o cambiar la clave.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_usuario_actual
from app.auth import get_password_hash, verify_password
from app.database import Base, get_db
from app.models.db import AuditLogRecord, UsuarioRecord
from app.services import clave_olvidada

RAIZ = Path(__file__).resolve().parents[2]


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    vieja = get_password_hash("Vieja1234")
    s.add_all(
        [
            UsuarioRecord(
                id=1,
                nombre="Administración",
                email="admin@hus.gov.co",
                rol="SUPER_ADMIN",
                activo=1,
                password_hash=vieja,
            ),
            UsuarioRecord(
                id=2,
                nombre="Gestora",
                email="gestora@hus.gov.co",
                rol="AUDITOR",
                activo=1,
                password_hash=vieja,
            ),
            UsuarioRecord(
                id=3,
                nombre="Retirada",
                email="retirada@hus.gov.co",
                rol="AUDITOR",
                activo=0,
                password_hash=vieja,
            ),
            UsuarioRecord(
                id=4,
                nombre="Coordinación",
                email="coord@hus.gov.co",
                rol="COORDINADOR",
                activo=1,
                password_hash=vieja,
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
def cliente(db):
    from app.core.rate_limit import limiter
    from app.main import app

    limiter.reset()
    app.dependency_overrides[get_db] = lambda: db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()
        limiter.reset()


def _como(db, usuario_id: int) -> None:
    from app.main import app

    usuario = db.get(UsuarioRecord, usuario_id)
    app.dependency_overrides[get_usuario_actual] = lambda: usuario


# ─── El servicio ───────────────────────────────────────────────────────────


def test_anota_el_pedido_de_una_cuenta_activa_y_queda_en_auditoria(db):
    assert clave_olvidada.pedir_clave_nueva(db, "  Gestora@HUS.gov.co ", ip="10.1.2.3") is True
    u = db.get(UsuarioRecord, 2)
    assert u.clave_pedida_en is not None
    registro = db.query(AuditLogRecord).filter(AuditLogRecord.accion == "PEDIR_CLAVE").one()
    assert registro.usuario_email == "gestora@hus.gov.co"
    assert registro.registro_id == 2
    assert registro.ip == "10.1.2.3"
    assert "¿Olvidó su clave?" in registro.detalle


@pytest.mark.parametrize(
    "correo",
    ["nadie@hus.gov.co", "retirada@hus.gov.co", "", "   ", "sin-arroba", "x" * 190 + "@hus.gov.co"],
)
def test_sin_cuenta_activa_no_anota_nada(db, correo):
    assert clave_olvidada.pedir_clave_nueva(db, correo) is False
    assert db.query(UsuarioRecord).filter(UsuarioRecord.clave_pedida_en.isnot(None)).count() == 0
    assert db.query(AuditLogRecord).count() == 0


def test_el_mismo_pedido_no_se_repite_antes_de_30_minutos(db):
    t0 = datetime(2026, 12, 1, 15, 0, tzinfo=timezone.utc)
    assert clave_olvidada.pedir_clave_nueva(db, "gestora@hus.gov.co", ahora=t0) is True
    assert (
        clave_olvidada.pedir_clave_nueva(db, "gestora@hus.gov.co", ahora=t0 + timedelta(minutes=10))
        is False
    )
    u = db.get(UsuarioRecord, 2)
    assert u.clave_pedida_en.replace(tzinfo=timezone.utc) == t0, "el segundo clic no movió la fecha"
    assert (
        clave_olvidada.pedir_clave_nueva(db, "gestora@hus.gov.co", ahora=t0 + timedelta(minutes=31))
        is True
    )
    assert db.query(AuditLogRecord).filter(AuditLogRecord.accion == "PEDIR_CLAVE").count() == 2


def test_pendientes_solo_cuenta_las_activas_y_atendido_lo_quita(db):
    clave_olvidada.pedir_clave_nueva(db, "gestora@hus.gov.co")
    retirada = db.get(UsuarioRecord, 3)
    retirada.clave_pedida_en = datetime(
        2026, 11, 30, tzinfo=timezone.utc
    )  # la pidió antes de salir
    db.commit()
    assert [p["email"] for p in clave_olvidada.pendientes(db)] == ["gestora@hus.gov.co"]
    clave_olvidada.atendido(db.get(UsuarioRecord, 2))
    db.commit()
    assert clave_olvidada.pendientes(db) == []


# ─── La ruta de la entrada ─────────────────────────────────────────────────


@pytest.mark.parametrize(
    "correo", ["gestora@hus.gov.co", "nadie@hus.gov.co", "retirada@hus.gov.co"]
)
def test_la_entrada_contesta_lo_mismo_exista_o_no_el_correo(cliente, correo):
    """Sin sesión, y sin decir qué correos tienen cuenta."""
    r = cliente.post("/auth/olvide-mi-clave", json={"correo": correo})
    assert r.status_code == 200
    assert r.json() == {"mensaje": clave_olvidada.RESPUESTA}


def test_la_entrada_anota_el_pedido_de_verdad(cliente, db):
    cliente.post("/auth/olvide-mi-clave", json={"correo": "gestora@hus.gov.co"})
    db.expire_all()
    assert db.get(UsuarioRecord, 2).clave_pedida_en is not None


@pytest.mark.parametrize("cuerpo", [{"correo": ""}, {"correo": "a" * 201}, {}])
def test_un_correo_vacio_o_larguisimo_no_se_procesa(cliente, cuerpo):
    assert cliente.post("/auth/olvide-mi-clave", json=cuerpo).status_code == 422


def test_tiene_limite_de_intentos(cliente):
    estados = [
        cliente.post("/auth/olvide-mi-clave", json={"correo": f"prueba{i}@hus.gov.co"}).status_code
        for i in range(7)
    ]
    assert estados[:5] == [200] * 5
    assert 429 in estados[5:], estados


# ─── Lo de administración ──────────────────────────────────────────────────


def test_administracion_ve_el_pedido_y_al_poner_la_clave_se_quita(cliente, db):
    cliente.post("/auth/olvide-mi-clave", json={"correo": "gestora@hus.gov.co"})
    _como(db, 1)
    pendientes = cliente.get("/usuarios/pedidos-de-clave").json()["pendientes"]
    assert [p["email"] for p in pendientes] == ["gestora@hus.gov.co"]
    assert pendientes[0]["nombre"] == "Gestora" and pendientes[0]["pedida_en"]
    lista = {u["email"]: u for u in cliente.get("/usuarios/").json()}
    assert lista["gestora@hus.gov.co"]["clave_pedida_en"]
    assert lista["coord@hus.gov.co"]["clave_pedida_en"] is None

    r = cliente.patch("/usuarios/2/password", json={"nueva_password": "Nueva1234"})
    assert r.status_code == 200, r.text
    assert cliente.get("/usuarios/pedidos-de-clave").json()["pendientes"] == []
    db.expire_all()
    gestora = db.get(UsuarioRecord, 2)
    assert gestora.clave_pedida_en is None
    assert gestora.must_change_password == 1, "al entrar con ella, la página le pide cambiarla"
    assert verify_password("Nueva1234", gestora.password_hash)


@pytest.mark.parametrize("quien", [4, 2], ids=["coordinacion", "gestor"])
def test_solo_administracion_ve_los_pedidos(cliente, db, quien):
    """Las claves solo las pone administración (PATCH /usuarios/{id}/password)."""
    _como(db, quien)
    assert cliente.get("/usuarios/pedidos-de-clave").status_code == 403


def test_si_la_persona_se_acuerda_y_cambia_su_clave_el_pedido_se_quita(cliente, db):
    cliente.post("/auth/olvide-mi-clave", json={"correo": "gestora@hus.gov.co"})
    _como(db, 2)
    r = cliente.post(
        "/auth/cambiar-password",
        json={
            "password_actual": "Vieja1234",
            "password_nueva": "Nueva5678",
            "password_nueva_confirmacion": "Nueva5678",
        },
    )
    assert r.status_code == 200, r.text
    db.expire_all()
    assert db.get(UsuarioRecord, 2).clave_pedida_en is None


def test_la_base_del_pc_recibe_la_columna_nueva():
    """La base del PC ya existe: la columna se agrega al arrancar, sin borrar nada."""
    ciclo = (RAIZ / "app" / "arranque" / "ciclo.py").read_text(encoding="utf-8")
    assert 'not _tiene_columna("usuarios", "clave_pedida_en")' in ciclo
    assert "ALTER TABLE usuarios ADD COLUMN clave_pedida_en {_TS_TIPO}" in ciclo
