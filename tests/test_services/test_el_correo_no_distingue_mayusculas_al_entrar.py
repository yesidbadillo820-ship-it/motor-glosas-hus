"""«Email o contraseña incorrectos» cuando la contraseña estaba bien.

QUÉ PASÓ (17-09-2026). Yesid fue a entrar al motor y le salió:

    {"detail":"Email o contraseña incorrectos"}

La contraseña no tenía nada malo. El motor buscaba la cuenta comparando el
correo **letra por letra**:

    .filter(UsuarioRecord.email == email)

Un correo guardado como «GlosasHUS09@sinacsc.com» no entra si uno lo escribe
en minúsculas. Y el mensaje manda a buscar el problema donde no está: uno
cambia la contraseña, la vuelve a escribir, la resetea… y el correo sigue sin
coincidir.

Ningún correo distingue mayúsculas —ni el servidor que lo entrega, ni la
libreta de direcciones— así que el motor tampoco debe hacerlo.

LO QUE NO SE PUEDE AFLOJAR. La columna es UNIQUE, pero en SQLite UNIQUE sobre
texto **sí** distingue mayúsculas: pueden convivir «A@x.com» y «a@x.com». Si
con dos candidatas el motor eligiera una, estaría dejando entrar a una cuenta
con el correo de otra. Por eso: coincidencia exacta primero, y sin mayúsculas
sólo cuando hay **una sola**.
"""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth import authenticate_user, get_password_hash
from app.database import Base
from app.models.db import ROL_AUDITOR, ROL_SUPER_ADMIN, UsuarioRecord

CLAVE = "Glosas2026Hus"
OTRA_CLAVE = "Distinta2026Hus"


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


def _usuario(db, email, clave=CLAVE, rol=ROL_AUDITOR):
    u = UsuarioRecord(
        nombre="Gestor de prueba",
        email=email,
        password_hash=get_password_hash(clave),
        rol=rol,
    )
    db.add(u)
    db.commit()
    return u


# ── Lo que arregla ───────────────────────────────────────────────────────


def test_el_correo_guardado_con_mayusculas_entra_escrito_en_minusculas(db):
    """El caso de Yesid, tal cual."""
    _usuario(db, "GlosasHUS09@sinacsc.com")
    u = authenticate_user(db, "glosashus09@sinacsc.com", CLAVE)
    assert u is not None, "La contraseña era correcta: lo que no coincidía era el correo"
    assert u.email == "GlosasHUS09@sinacsc.com"


def test_y_al_reves_tambien(db):
    _usuario(db, "glosashus09@sinacsc.com")
    assert authenticate_user(db, "GLOSASHUS09@SINACSC.COM", CLAVE) is not None


def test_los_espacios_de_mas_no_tumban_el_login(db):
    """Copiar y pegar un correo arrastra espacios."""
    _usuario(db, "glosashus09@sinacsc.com")
    assert authenticate_user(db, "  glosashus09@sinacsc.com  ", CLAVE) is not None


def test_la_coincidencia_exacta_sigue_funcionando(db):
    _usuario(db, "glosashus09@sinacsc.com")
    assert authenticate_user(db, "glosashus09@sinacsc.com", CLAVE) is not None


# ── Lo que NO se aflojó ──────────────────────────────────────────────────


def test_la_contrasena_equivocada_sigue_sin_entrar(db):
    _usuario(db, "GlosasHUS09@sinacsc.com")
    assert authenticate_user(db, "glosashus09@sinacsc.com", "otra-cosa") is None


def test_un_correo_que_no_existe_no_entra(db):
    _usuario(db, "glosashus09@sinacsc.com")
    assert authenticate_user(db, "nadie@sinacsc.com", CLAVE) is None


def test_con_dos_cuentas_que_solo_difieren_en_mayusculas_no_se_elige_ninguna(db):
    """Lo importante de todo esto.

    Si existieran las dos, adivinar sería dejar entrar a una cuenta con el
    correo de la otra. La exacta sí entra; la ambigua, no.
    """
    _usuario(db, "Admin@sinacsc.com", CLAVE, ROL_SUPER_ADMIN)
    _usuario(db, "admin@sinacsc.com", OTRA_CLAVE, ROL_AUDITOR)

    # Cada una con su correo escrito tal cual: entra la suya.
    a = authenticate_user(db, "Admin@sinacsc.com", CLAVE)
    b = authenticate_user(db, "admin@sinacsc.com", OTRA_CLAVE)
    assert a is not None and a.rol == ROL_SUPER_ADMIN
    assert b is not None and b.rol == ROL_AUDITOR

    # Escrito de una tercera forma, no se adivina — con ninguna de las claves.
    assert authenticate_user(db, "ADMIN@sinacsc.com", CLAVE) is None
    assert authenticate_user(db, "ADMIN@sinacsc.com", OTRA_CLAVE) is None


def test_un_correo_vacio_no_entra(db):
    _usuario(db, "glosashus09@sinacsc.com")
    assert authenticate_user(db, "", CLAVE) is None
    assert authenticate_user(db, "   ", CLAVE) is None
    assert authenticate_user(db, None, CLAVE) is None
