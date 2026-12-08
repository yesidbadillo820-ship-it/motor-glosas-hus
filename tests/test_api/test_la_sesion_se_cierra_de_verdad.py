"""Cerrar sesión y cambiar la clave anulan los tokens de verdad (07-12-2026).

Fase 3.3 del plan de la auditoría del motor de Yesid (07-12-2026,
`docs/AUDITORIA_DEL_MOTOR_07122026.md`, hallazgo 4.2): «no hay logout del lado del
servidor: el token sigue sirviendo hasta que vence», y al cambiar la clave «nada lo
mira al validar el token, así que cambiar la clave no bota las sesiones abiertas».

Ahora el token de entrada lleva la vuelta de sesiones de la cuenta (`ses`). Cerrar
sesión, cambiar la clave o que administración la cambie sube la vuelta, y los tokens
anteriores dejan de servir en cualquier equipo. No cambia:

- la duración de la sesión (480 minutos), que decide Yesid (P-311, punto 3);
- las llaves de integración de los programas, que se anulan desactivando la cuenta;
- los tokens de antes de este cambio, que siguen sirviendo hasta vencer.

Aquí se usan tokens de verdad: se entra por `/token`, sin reemplazar al usuario.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from jose import jwt
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth import create_access_token, get_password_hash
from app.core.config import get_settings
from app.database import Base, get_db
from app.models.db import UsuarioRecord

RAIZ = Path(__file__).resolve().parents[2]
CLAVE = "Clave2026a"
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
                email="gestor@hus.gov.co",
                nombre="Gestor",
                rol="AUDITOR",
                activo=1,
                must_change_password=0,
                password_hash=get_password_hash(CLAVE),
            ),
            UsuarioRecord(
                id=2,
                email="admin@hus.gov.co",
                nombre="Admin",
                rol="SUPER_ADMIN",
                activo=1,
                must_change_password=0,
                password_hash=get_password_hash(CLAVE_ADMIN),
            ),
            UsuarioRecord(
                id=3,
                email="sincronizador@hus.gov.co",
                nombre="Programa de soportes",
                rol="AUDITOR",
                activo=1,
                must_change_password=0,
                password_hash=get_password_hash(CLAVE),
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

    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    try:
        with TestClient(app) as c:
            yield c
    finally:
        app.dependency_overrides.clear()


def _entrar(client, correo="gestor@hus.gov.co", clave=CLAVE) -> str:
    r = client.post("/token", data={"username": correo, "password": clave})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def _yo(client, token):
    return client.get("/usuarios/yo", headers={"Authorization": f"Bearer {token}"})


def _datos(token) -> dict:
    cfg = get_settings()
    return jwt.decode(token, cfg.secret_key, algorithms=[cfg.algorithm])


class TestCerrarSesion:
    def test_entrar_da_un_token_con_la_vuelta(self, client):
        token = _entrar(client)
        assert _datos(token)["ses"] == 0
        assert _yo(client, token).status_code == 200

    def test_cerrar_sesion_anula_el_token(self, client):
        from app.api.deps import SESION_CERRADA

        token = _entrar(client)
        r = client.post("/auth/logout", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200, r.text
        despues = _yo(client, token)
        assert despues.status_code == 401
        assert despues.json()["detail"] == SESION_CERRADA
        otro = _entrar(client)
        assert _datos(otro)["ses"] == 1
        assert _yo(client, otro).status_code == 200, "volver a entrar sí sirve"

    def test_cierra_tambien_las_de_los_otros_equipos(self, client):
        en_la_oficina = _entrar(client)
        en_la_casa = _entrar(client)
        client.post("/auth/logout", headers={"Authorization": f"Bearer {en_la_oficina}"})
        assert _yo(client, en_la_casa).status_code == 401

    def test_no_toca_las_sesiones_de_otra_cuenta(self, client):
        gestor = _entrar(client)
        admin = _entrar(client, "admin@hus.gov.co", CLAVE_ADMIN)
        client.post("/auth/logout", headers={"Authorization": f"Bearer {gestor}"})
        assert _yo(client, admin).status_code == 200


class TestCambiarLaClave:
    def test_bota_las_viejas_y_deja_seguir_con_la_nueva(self, client):
        aqui = _entrar(client)
        en_otro_equipo = _entrar(client)
        r = client.post(
            "/auth/cambiar-password",
            json={
                "password_actual": CLAVE,
                "password_nueva": "Nueva2026b",
                "password_nueva_confirmacion": "Nueva2026b",
            },
            headers={"Authorization": f"Bearer {aqui}"},
        )
        assert r.status_code == 200, r.text
        nuevo = r.json()["access_token"]
        assert r.json()["token_type"] == "bearer"
        assert _yo(client, aqui).status_code == 401
        assert _yo(client, en_otro_equipo).status_code == 401
        assert _yo(client, nuevo).status_code == 200, "la pantalla sigue con el token nuevo"

    def test_la_que_pone_administracion_tambien(self, client):
        gestor = _entrar(client)
        admin = _entrar(client, "admin@hus.gov.co", CLAVE_ADMIN)
        r = client.patch(
            "/usuarios/1/password",
            json={"nueva_password": "Puesta2026c"},
            headers={"Authorization": f"Bearer {admin}"},
        )
        assert r.status_code == 200, r.text
        assert _yo(client, gestor).status_code == 401
        assert _yo(client, admin).status_code == 200, "la de quien la puso sigue"


class TestLoQueNoSeToca:
    def test_la_llave_de_integracion_no_se_anula_al_cerrar_sesion(self, client):
        admin = _entrar(client, "admin@hus.gov.co", CLAVE_ADMIN)
        r = client.post(
            "/auth/token-integracion",
            data={"email": "sincronizador@hus.gov.co", "dias": "30"},
            headers={"Authorization": f"Bearer {admin}"},
        )
        assert r.status_code == 200, r.text
        llave = r.json()["access_token"]
        datos = _datos(llave)
        assert datos.get("tipo") == "integracion" and "ses" not in datos
        humano = _entrar(client, "sincronizador@hus.gov.co")
        client.post("/auth/logout", headers={"Authorization": f"Bearer {humano}"})
        assert _yo(client, humano).status_code == 401
        assert _yo(client, llave).status_code == 200, (
            "el programa que sincroniza los soportes no se cae porque alguien cerró sesión"
        )

    def test_un_token_de_antes_sigue_sirviendo_hasta_vencer(self, client, db_session):
        viejo = create_access_token({"sub": "gestor@hus.gov.co"})  # sin «ses»
        db_session.query(UsuarioRecord).filter_by(id=1).update({"version_de_sesion": 3})
        db_session.commit()
        assert _yo(client, viejo).status_code == 200

    def test_una_vuelta_que_no_es_numero_no_sirve(self, client):
        raro = create_access_token({"sub": "gestor@hus.gov.co", "ses": "x"})
        assert _yo(client, raro).status_code == 401

    def test_la_duracion_no_cambio(self):
        """480 minutos: acortarla la decide Yesid (P-311, punto 3)."""
        assert get_settings().access_token_expire_minutes == 480


class TestPorDetras:
    """Lo que corre por detrás (`app/core/por_detras.py`) aparta cupo antes de que la
    ruta mire el usuario. Un token anulado no debe alcanzar a apartarlo."""

    def _scope(self, token):
        from app.main import app

        return {
            "type": "http",
            "headers": [(b"authorization", f"Bearer {token}".encode())],
            "app": app,
        }

    def test_un_token_anulado_no_aparta_cupo(self, client):
        from app.core import por_detras

        token = _entrar(client)
        assert por_detras.usuario_que_puede(self._scope(token)) == "gestor@hus.gov.co"
        client.post("/auth/logout", headers={"Authorization": f"Bearer {token}"})
        assert por_detras.usuario_que_puede(self._scope(token)) is None


class TestLaBaseVieja:
    def test_la_columna_se_agrega_en_cero(self):
        """Una base de antes, sin la columna: la misma orden que corre el arranque la
        agrega, y las cuentas que ya estaban quedan en la vuelta 0 (sus sesiones
        abiertas siguen sirviendo)."""
        # Se lee con el árbol de Python, no con el texto: el formateador puede partir la
        # cadena en dos o juntarla, y la orden es la misma (así se cayó esta prueba el
        # 08-12, cuando `ruff format` la juntó).
        fuente = (RAIZ / "app" / "arranque" / "ciclo.py").read_text(encoding="utf-8")
        ordenes = [
            n.value
            for n in ast.walk(ast.parse(fuente))
            if isinstance(n, ast.Constant)
            and isinstance(n.value, str)
            and n.value.startswith("ALTER TABLE usuarios ADD COLUMN version_de_sesion")
        ]
        assert ordenes, "el arranque ya no agrega la columna version_de_sesion"
        engine = create_engine("sqlite:///:memory:")
        with engine.begin() as c:
            c.execute(text("CREATE TABLE usuarios (id INTEGER PRIMARY KEY, email TEXT)"))
            c.execute(text("INSERT INTO usuarios (id, email) VALUES (1, 'viejo@hus.gov.co')"))
            c.execute(text(ordenes[0]))
            assert c.execute(text("SELECT version_de_sesion FROM usuarios")).scalar() == 0


class TestLaPantalla:
    """La pantalla le avisa al motor cuando la persona cierra sesión, y sigue con el token
    nuevo después de cambiar la clave. Cuando la sesión ya se cayó (un 401), solo limpia
    el navegador: no hay nada que anular, y anularla ahí botaría también la página que la
    tiene abierta afuera (así se cayeron las pruebas del navegador en el primer intento)."""

    def _texto(self, ruta):
        return (RAIZ / ruta).read_text(encoding="utf-8")

    def _cuerpo(self, texto, inicio, fin):
        i = texto.index(inicio)
        return texto[i : texto.index(fin, i)]

    def test_la_pagina_de_siempre(self):
        html = self._texto("static/index.html")
        cerrar = self._cuerpo(html, "function cerrarSesion(){", "\n}")
        assert "fetch('/auth/logout',{method:'POST'" in cerrar
        assert cerrar.index("/auth/logout") < cerrar.index("logout();"), (
            "el aviso va antes de borrar el token"
        )
        assert 'onclick="cerrarSesion()" title="Cerrar sesión"' in html, "el botón «Salir»"
        assert "cerrarCommandPalette();cerrarSesion()" in html, "la paleta de la página"
        assert "if(d && d.access_token){ TOKEN = d.access_token;" in html

    def test_un_401_solo_limpia_el_navegador(self):
        html = self._texto("static/index.html")
        local = self._cuerpo(html, "function logout(){", "\n}")
        assert "/auth/logout" not in local
        assert "if(r.status===401){logout();return;}" in html, "los 401 siguen con logout()"
        js = self._texto("static/v2/v2-base.js")
        assert "/auth/logout" not in self._cuerpo(
            js, "function salir(mensaje) {", "V2.salir = salir;"
        )

    def test_la_pagina_nueva(self):
        js = self._texto("static/v2/v2-base.js")
        cerrar = self._cuerpo(js, "function cerrarSesion() {", "V2.cerrarSesion = cerrarSesion;")
        assert "fetch('/auth/logout'" in cerrar
        assert "api('/auth/logout'" not in cerrar, "con api(), un 401 volvería a llamar a salir()"
        assert (
            "document.getElementById('v2-salir').onclick = function () {\n      cerrarSesion();"
            in js
        )
        assert "sesion.token = d.access_token;" in js

    def test_la_paleta_ya_no_va_a_una_direccion_que_no_existe(self):
        js = self._texto("static/sinac-ux.js")
        assert "location.href = '/auth/logout'" not in js
        assert "window.V2.cerrarSesion()" in js and "window.cerrarSesion()" in js

    def test_las_paginas_sueltas(self):
        pre = self._texto("static/preauditoria.html")
        assert "fetch('/auth/logout',{method:'POST'" in self._cuerpo(
            pre, "function cerrarSesion(){", "\n"
        )
        assert '<button onclick="cerrarSesion()">Cerrar sesión</button>' in pre
        assert "if (r.status === 401){ salir();" in pre, "el 401 solo limpia"
        masiva = self._texto("static/importar-masiva.html")
        assert "fetch('/auth/logout',{method:'POST'" in self._cuerpo(
            masiva, "function logout() {", "}"
        )
