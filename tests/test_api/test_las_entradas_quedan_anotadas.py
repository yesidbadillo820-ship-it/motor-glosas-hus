"""Quién entra al motor queda anotado, y el botón se llama «Registro de actividad».

P-198. La prueba de la pantalla del 12-11-2026 dejó tres preguntas para Yesid. Las
contestó el 09-12-2026 al confirmar el grupo B del informe de decisiones (G-73: «B:
confirmo todas»): «Se queda solo para administración, se anotan las entradas y el
botón se llama "Registro de actividad"».

- Cada entrada al motor queda anotada, y también cada intento que falla. Van en su
  propia clase, «Entradas al motor», para no tapar los cambios.
- Del intento con un correo que no es de ninguna cuenta no se guarda lo escrito:
  puede ser una clave puesta en la casilla del correo.
- El botón del menú, en las dos páginas, se llama «Registro de actividad».

Se entra por `/token` de verdad, sin reemplazar al usuario.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth import get_password_hash
from app.database import Base, get_db
from app.models.db import AuditLogRecord, UsuarioRecord
from app.services import registro_actividad as ra

RAIZ = Path(__file__).resolve().parents[2]
CLAVE = "Clave2026a"


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    s.add(
        UsuarioRecord(
            id=1,
            email="gestor@hus.gov.co",
            nombre="Gestor",
            rol="AUDITOR",
            activo=1,
            must_change_password=0,
            password_hash=get_password_hash(CLAVE),
        )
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

    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    try:
        with TestClient(app) as c:
            yield c
    finally:
        app.dependency_overrides.clear()


def _entradas(db) -> list[AuditLogRecord]:
    return (
        db.query(AuditLogRecord)
        .filter(AuditLogRecord.accion.in_(ra.ACCIONES_DE_ENTRADA))
        .order_by(AuditLogRecord.id)
        .all()
    )


class TestSeAnotanLasEntradas:
    def test_la_entrada_queda_anotada(self, client, db_session):
        r = client.post("/token", data={"username": "gestor@hus.gov.co", "password": CLAVE})
        assert r.status_code == 200, r.text
        (fila,) = _entradas(db_session)
        assert (fila.accion, fila.usuario_email, fila.usuario_rol, fila.registro_id) == (
            ra.ACCION_ENTRO,
            "gestor@hus.gov.co",
            "AUDITOR",
            1,
        )

    def test_la_clave_equivocada_queda_como_intento_fallido(self, client, db_session):
        r = client.post("/token", data={"username": "GESTOR@hus.gov.co", "password": "otra"})
        assert r.status_code == 401
        (fila,) = _entradas(db_session)
        assert fila.accion == ra.ACCION_ENTRADA_FALLIDA
        assert fila.usuario_email == "gestor@hus.gov.co", "la cuenta, no lo que se escribió"
        assert "La clave no es la de la cuenta" in fila.detalle

    def test_del_correo_que_no_es_de_nadie_no_se_guarda_lo_escrito(self, client, db_session):
        """Puede ser una clave escrita en la casilla del correo."""
        escrito = "MiClaveSecreta2026"
        r = client.post("/token", data={"username": escrito, "password": "x"})
        assert r.status_code == 401
        (fila,) = _entradas(db_session)
        assert fila.accion == ra.ACCION_ENTRADA_FALLIDA
        assert fila.registro_id is None
        for campo in (fila.usuario_email, fila.detalle, fila.valor_anterior, fila.valor_nuevo):
            assert escrito not in str(campo or "")

    def test_si_anotar_falla_se_entra_igual(self, client, db_session, monkeypatch):
        from app.repositories.audit_repository import AuditRepository

        def revienta(self, *a, **k):
            raise RuntimeError("la base no deja escribir")

        monkeypatch.setattr(AuditRepository, "registrar", revienta)
        r = client.post("/token", data={"username": "gestor@hus.gov.co", "password": CLAVE})
        assert r.status_code == 200, "entrar al motor no depende de anotarlo"


class TestVanEnSuPropiaClase:
    def test_la_clase_y_los_nombres(self):
        assert ra.CLASES[ra.CLASE_ENTRADAS] == "Entradas al motor"
        assert ra.clase_de(ra.ACCION_ENTRO) == ra.CLASE_ENTRADAS
        assert ra.clase_de(ra.ACCION_ENTRADA_FALLIDA) == ra.CLASE_ENTRADAS
        assert ra.NOMBRE_DE_LA_ACCION[ra.ACCION_ENTRO] == "Entró al motor"
        assert ra.NOMBRE_DE_LA_ACCION[ra.ACCION_ENTRADA_FALLIDA] == "Intento de entrada fallido"

    def test_no_tapan_los_cambios(self, db_session):
        db_session.add_all(
            [
                AuditLogRecord(
                    usuario_email="a@hus.gov.co", accion=ra.ACCION_ENTRO, tabla="usuarios"
                ),
                AuditLogRecord(
                    usuario_email="a@hus.gov.co", accion="ELIMINAR_GLOSA", tabla="glosas"
                ),
            ]
        )
        db_session.commit()
        cambios = ra.consulta(db_session, ra.Filtros(clase=ra.CLASE_CAMBIOS)).all()
        entradas = ra.consulta(db_session, ra.Filtros(clase=ra.CLASE_ENTRADAS)).all()
        assert [x.accion for x in cambios] == ["ELIMINAR_GLOSA"]
        assert [x.accion for x in entradas] == [ra.ACCION_ENTRO]


class TestElBotonSeLlamaRegistroDeActividad:
    def test_en_la_pagina(self):
        html = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
        assert ">Registro de actividad</button>" in html
        assert '<span class="sn-item-label">Registro de actividad</span>' in html
        assert ">Auditoría</button>" not in html
        assert '<span class="sn-item-label">Auditoría</span>' not in html

    def test_en_la_pagina_nueva(self):
        js = (RAIZ / "static" / "v2" / "v2-base.js").read_text(encoding="utf-8")
        assert "{ id: 'audit', g: 'admin', t: 'Registro de actividad'" in js
