"""Las cuentas: no vuelven solas, no dejan glosas sin dueño y tienen una regla.

Prueba y error de «Configuración», puntos 1, 3, 9, 10 y 13
(`bitacora/2026-11-11_1708_prueba-y-error-de-configuracion.md`):

- una cuenta del equipo que se borraba volvía sola en el siguiente reinicio,
  activa y con una clave que se deducía del correo;
- borrar una cuenta con 949 glosas, o cambiarle el correo a una con 953, las
  dejaba a nombre de alguien que ya no existía;
- la clave que ponía administración podía ser «123456», y «a@b» pasaba por
  correo;
- las vacaciones se podían delegar en el usuario de solo consulta.

Yesid, 12-11-2026: «dale, arregle todos y siga con el siguiente botón».
Todos los nombres y correos de aquí son inventados.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_utc
from app.database import Base, get_db
from app.models.db import AuditLogRecord, GlosaRecord, UsuarioRecord
from app.services import cuentas

RAIZ = Path(__file__).resolve().parents[2]


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


def _cuenta(db, correo: str, rol: str = "AUDITOR", **campos) -> UsuarioRecord:
    datos = dict(
        nombre=correo.split("@")[0].replace(".", " ").title(),
        email=correo,
        password_hash="x",
        rol=rol,
        activo=1,
    )
    datos.update(campos)
    u = UsuarioRecord(**datos)
    db.add(u)
    db.commit()
    db.refresh(u)
    return u


def _glosa(db, correo: str | None, **campos) -> GlosaRecord:
    datos = dict(
        eps="ENTIDAD FICTICIA A",
        paciente="N/A",
        codigo_glosa="TA0201",
        valor_objetado=10_000,
        etapa="RESPUESTA",
        estado="RADICADA",
        factura=f"HUS{len(db.query(GlosaRecord).all()) + 1:010d}",
        auditor_email=correo,
        creado_en=ahora_utc(),
    )
    datos.update(campos)
    g = GlosaRecord(**datos)
    db.add(g)
    db.commit()
    return g


@pytest.fixture
def mundo(db):
    """Una administradora, una coordinadora, dos gestores y uno de consulta."""
    return {
        "admin": _cuenta(db, "administracion@ejemplo.test", "SUPER_ADMIN"),
        "coord": _cuenta(db, "coordinacion@ejemplo.test", "COORDINADOR"),
        "ana": _cuenta(db, "ana.gestora@ejemplo.test"),
        "beto": _cuenta(db, "beto.gestor@ejemplo.test"),
        "consulta": _cuenta(db, "consulta@ejemplo.test", "VIEWER"),
    }


@pytest.fixture
def entrar(db):
    from app.api.deps import get_usuario_actual
    from app.main import app

    clientes = []

    def _entrar(usuario: UsuarioRecord) -> TestClient:
        app.dependency_overrides[get_db] = lambda: iter([db]).__next__()
        app.dependency_overrides[get_usuario_actual] = lambda: usuario
        c = TestClient(app)
        c.__enter__()
        clientes.append(c)
        return c

    yield _entrar
    for c in clientes:
        c.__exit__(None, None, None)
    app.dependency_overrides.clear()


# ─── 10 · Las reglas de los datos ─────────────────────────────────────────


class TestLasReglasDeLosDatos:
    @pytest.mark.parametrize("clave", ["123456", "abcdefgh", "12345678", "abc123", "", "ab1"])
    def test_claves_que_no_sirven(self, clave):
        assert cuentas.lo_que_le_falta_a_la_clave(clave)

    @pytest.mark.parametrize("clave", ["abc12345", "Glosas2026x", "una clave larga 1"])
    def test_claves_que_si(self, clave):
        assert cuentas.lo_que_le_falta_a_la_clave(clave) is None

    def test_la_que_escoge_la_persona_usa_la_misma_regla(self):
        from app.api.routers.auth_router import _validar_password_fuerte

        for clave in ("123456", "abcdefgh", "abc12345"):
            assert _validar_password_fuerte(clave) == cuentas.lo_que_le_falta_a_la_clave(clave)

    @pytest.mark.parametrize(
        "correo",
        ["a@b", "con espacio@ejemplo.test", "sinarroba.test", "@ejemplo.test", "", "a@.co"],
    )
    def test_correos_que_no_tienen_forma_de_correo(self, correo):
        with pytest.raises(cuentas.NoSePuede):
            cuentas.correo_en_regla(correo)

    def test_el_correo_queda_en_minusculas_y_sin_espacios_a_los_lados(self):
        assert (
            cuentas.correo_en_regla("  Nombre.Apellido@HUS.gov.co ") == "nombre.apellido@hus.gov.co"
        )

    def test_el_nombre_tiene_tope(self):
        assert cuentas.nombre_en_regla("  Ana   Gestora ") == "Ana Gestora"
        with pytest.raises(cuentas.NoSePuede, match="muy largo"):
            cuentas.nombre_en_regla("A" * 600)
        with pytest.raises(cuentas.NoSePuede):
            cuentas.nombre_en_regla("   ")

    def test_el_rol(self):
        assert cuentas.rol_en_regla("coordinador") == "COORDINADOR"
        with pytest.raises(cuentas.NoSePuede, match="Gestor, Coordinación"):
            cuentas.rol_en_regla("gestor")


class TestCrearUnaCuenta:
    def _crear(self, entrar, mundo, **campos):
        cuerpo = dict(nombre="Carla Nueva", email="carla.nueva@ejemplo.test", password="abc12345")
        cuerpo.update(campos)
        return entrar(mundo["admin"]).post("/usuarios/", json=cuerpo)

    def test_nace_con_el_rol_escogido_y_debe_cambiar_la_clave(self, entrar, mundo, db):
        r = self._crear(entrar, mundo, rol="COORDINADOR")
        assert r.status_code == 201, r.text
        assert r.json()["rol"] == "COORDINADOR"
        assert "cambiar la clave al entrar" in r.json()["message"]
        nueva = db.query(UsuarioRecord).filter_by(email="carla.nueva@ejemplo.test").one()
        assert (nueva.rol, nueva.activo, nueva.must_change_password) == ("COORDINADOR", 1, 1)

    def test_sin_rol_nace_como_gestor(self, entrar, mundo):
        assert self._crear(entrar, mundo).json()["rol"] == "AUDITOR"

    @pytest.mark.parametrize(
        "campos,dice",
        [
            ({"password": "123456"}, "al menos 8"),
            ({"email": "a@b"}, "forma de correo"),
            ({"email": "con espacio@ejemplo.test"}, "forma de correo"),
            ({"nombre": "N" * 600}, "muy largo"),
            ({"rol": "JEFE"}, "Ese rol no existe"),
            ({"email": "ana.gestora@ejemplo.test"}, "Ya hay una cuenta"),
        ],
    )
    def test_lo_que_no_pasa(self, entrar, mundo, db, campos, dice):
        antes = db.query(UsuarioRecord).count()
        r = self._crear(entrar, mundo, **campos)
        assert r.status_code == 400, r.text
        assert dice in r.json()["detail"]
        assert db.query(UsuarioRecord).count() == antes

    def test_solo_administracion(self, entrar, mundo):
        r = entrar(mundo["coord"]).post(
            "/usuarios/", json={"nombre": "X", "email": "x@ejemplo.test", "password": "abc12345"}
        )
        assert r.status_code == 403


class TestLaClaveQuePoneAdministracion:
    def test_ya_no_puede_ser_123456(self, entrar, mundo):
        r = entrar(mundo["admin"]).patch(
            f"/usuarios/{mundo['ana'].id}/password", json={"nueva_password": "123456"}
        )
        assert r.status_code == 400 and "al menos 8" in r.json()["detail"]

    def test_dice_que_la_persona_tendra_que_cambiarla(self, entrar, mundo, db):
        r = entrar(mundo["admin"]).patch(
            f"/usuarios/{mundo['ana'].id}/password", json={"nueva_password": "abc12345"}
        )
        assert r.status_code == 200, r.text
        assert r.json()["debe_cambiarla"] is True
        assert "propia al entrar" in r.json()["message"]
        db.refresh(mundo["ana"])
        assert mundo["ana"].must_change_password == 1


# ─── 3 · Las glosas no se quedan sin dueño ────────────────────────────────


class TestCambiarElCorreo:
    def test_las_glosas_pasan_al_correo_nuevo(self, entrar, mundo, db):
        viejo = mundo["ana"].email
        _glosa(db, viejo)
        _glosa(db, viejo.upper(), gestor_nombre=viejo)
        _glosa(db, mundo["beto"].email)
        mundo["beto"].delega_a_email = viejo
        db.commit()

        r = entrar(mundo["admin"]).patch(
            f"/usuarios/{mundo['ana'].id}", json={"email": "ana.nueva@ejemplo.test"}
        )
        assert r.status_code == 200, r.text
        assert r.json()["glosas_movidas"] == 2
        db.expire_all()
        de_ana = db.query(GlosaRecord).filter_by(auditor_email="ana.nueva@ejemplo.test").count()
        assert de_ana == 2
        assert db.query(GlosaRecord).filter(GlosaRecord.auditor_email.ilike(viejo)).count() == 0
        assert db.query(GlosaRecord).filter_by(gestor_nombre="ana.nueva@ejemplo.test").count() == 1
        assert db.get(UsuarioRecord, mundo["beto"].id).delega_a_email == "ana.nueva@ejemplo.test"
        rastro = db.query(AuditLogRecord).filter_by(tabla="usuarios", campo="email").one().detalle
        assert "2 glosa(s) pasaron al correo nuevo" in rastro

    def test_cambiar_solo_el_nombre_no_mueve_nada(self, entrar, mundo, db):
        _glosa(db, mundo["ana"].email)
        r = entrar(mundo["admin"]).patch(
            f"/usuarios/{mundo['ana'].id}", json={"nombre": "Ana María Gestora"}
        )
        assert r.status_code == 200 and r.json()["glosas_movidas"] == 0

    def test_un_correo_mal_escrito_no_cambia_nada(self, entrar, mundo, db):
        _glosa(db, mundo["ana"].email)
        r = entrar(mundo["admin"]).patch(f"/usuarios/{mundo['ana'].id}", json={"email": "a@b"})
        assert r.status_code == 400
        db.expire_all()
        assert (
            db.query(GlosaRecord).filter_by(auditor_email="ana.gestora@ejemplo.test").count() == 1
        )


class TestCuantasGlosasTiene:
    def test_dice_cuantas_y_cuantas_sin_contestar(self, entrar, mundo, db):
        correo = mundo["ana"].email
        _glosa(db, correo, valor_objetado=30_000)
        _glosa(db, correo, valor_objetado=20_000)
        _glosa(db, correo, estado="LEVANTADA")
        _glosa(db, None, gestor_nombre=mundo["ana"].nombre)  # solo el nombre, del Excel
        _glosa(db, mundo["beto"].email)
        r = entrar(mundo["coord"]).get(f"/usuarios/{mundo['ana'].id}/glosas")
        assert r.status_code == 200, r.text
        assert r.json() == {
            "usuario_id": mundo["ana"].id,
            "email": correo,
            "activo": True,
            "total": 4,
            "sin_contestar": 3,
            "valor_sin_contestar": 60_000.0,
        }

    def test_el_gestor_no_lo_puede_preguntar(self, entrar, mundo):
        assert entrar(mundo["beto"]).get(f"/usuarios/{mundo['ana'].id}/glosas").status_code == 403


class TestDesactivar:
    def test_pasa_las_que_faltan_por_contestar_y_deja_la_cuenta_inactiva(self, entrar, mundo, db):
        correo = mundo["ana"].email
        for _ in range(3):
            _glosa(db, correo)
        _glosa(db, correo, estado="LEVANTADA")
        r = entrar(mundo["coord"]).patch(
            f"/usuarios/{mundo['ana'].id}/activar",
            json={"activo": False, "pasar_a": mundo["beto"].email},
        )
        assert r.status_code == 200, r.text
        d = r.json()
        assert (d["activo"], d["pasadas"], d["pasadas_a"]) == (0, 3, mundo["beto"].email)
        assert (d["le_quedan"], d["le_quedan_sin_contestar"]) == (1, 0)
        db.expire_all()
        assert db.get(UsuarioRecord, mundo["ana"].id).activo == 0
        assert db.query(GlosaRecord).filter_by(auditor_email=mundo["beto"].email).count() == 3
        # Cada glosa pasada deja su renglón, con de quién era.
        assert db.query(AuditLogRecord).filter_by(accion="REASIGNAR_DE_GESTOR").count() == 3

    def test_sin_decir_a_quien_se_quedan_a_su_nombre_y_lo_dice(self, entrar, mundo, db):
        _glosa(db, mundo["ana"].email)
        r = entrar(mundo["admin"]).patch(
            f"/usuarios/{mundo['ana'].id}/activar", json={"activo": False}
        )
        assert r.status_code == 200, r.text
        assert (r.json()["pasadas"], r.json()["le_quedan_sin_contestar"]) == (0, 1)

    def test_a_un_correo_sin_cuenta_no_se_pasa_ni_se_desactiva(self, entrar, mundo, db):
        _glosa(db, mundo["ana"].email)
        r = entrar(mundo["admin"]).patch(
            f"/usuarios/{mundo['ana'].id}/activar",
            json={"activo": False, "pasar_a": "nadie@ejemplo.test"},
        )
        assert r.status_code == 400 and "No hay una cuenta activa" in r.json()["detail"]
        db.expire_all()
        assert db.get(UsuarioRecord, mundo["ana"].id).activo == 1

    def test_nadie_se_desactiva_a_si_mismo(self, entrar, mundo):
        r = entrar(mundo["admin"]).patch(
            f"/usuarios/{mundo['admin'].id}/activar", json={"activo": False}
        )
        assert r.status_code == 400 and "su propia cuenta" in r.json()["detail"]

    def test_coordinacion_no_desactiva_a_administracion(self, entrar, mundo, db):
        _cuenta(db, "otra.admin@ejemplo.test", "SUPER_ADMIN")
        r = entrar(mundo["coord"]).patch(
            f"/usuarios/{mundo['admin'].id}/activar", json={"activo": False}
        )
        assert r.status_code == 400 and "solo la desactiva administración" in r.json()["detail"]

    def test_no_se_queda_el_motor_sin_administracion(self, entrar, mundo, db):
        otra = _cuenta(db, "otra.admin@ejemplo.test", "SUPER_ADMIN", activo=0)
        r = entrar(otra).patch(f"/usuarios/{mundo['admin'].id}/activar", json={"activo": False})
        assert r.status_code == 400 and "única cuenta de administración" in r.json()["detail"]

    def test_se_vuelve_a_activar(self, entrar, mundo, db):
        mundo["ana"].activo = 0
        db.commit()
        r = entrar(mundo["coord"]).patch(f"/usuarios/{mundo['ana'].id}/activar")
        assert r.status_code == 200 and r.json()["activo"] == 1

    def test_sin_cuerpo_sigue_cambiando_el_estado(self, entrar, mundo):
        r = entrar(mundo["coord"]).patch(f"/usuarios/{mundo['ana'].id}/activar")
        assert r.status_code == 200 and r.json()["activo"] == 0


class TestLaEquisYaNoBorra:
    def test_la_cuenta_queda_inactiva_y_sus_glosas_con_dueno(self, entrar, mundo, db):
        correo = mundo["ana"].email
        _glosa(db, correo)
        r = entrar(mundo["admin"]).delete(f"/usuarios/{mundo['ana'].id}")
        assert r.status_code == 200, r.text
        assert "No se borra" in r.json()["message"]
        db.expire_all()
        sigue = db.get(UsuarioRecord, mundo["ana"].id)
        assert sigue is not None and sigue.activo == 0 and sigue.email == correo
        assert db.query(GlosaRecord).filter_by(auditor_email=correo).count() == 1

    def test_tambien_puede_pasar_las_glosas(self, entrar, mundo, db):
        _glosa(db, mundo["ana"].email)
        r = entrar(mundo["admin"]).delete(
            f"/usuarios/{mundo['ana'].id}", params={"pasar_a": mundo["beto"].email}
        )
        assert r.status_code == 200 and r.json()["pasadas"] == 1

    def test_solo_administracion(self, entrar, mundo):
        assert entrar(mundo["coord"]).delete(f"/usuarios/{mundo['ana'].id}").status_code == 403


# ─── 1 · La siembra del arranque ──────────────────────────────────────────


class TestLaSiembraDelArranque:
    def test_solo_en_una_base_nueva_o_a_la_fuerza(self):
        assert cuentas.se_siembra(la_base_es_nueva=True, forzado=False)
        assert cuentas.se_siembra(la_base_es_nueva=False, forzado=True)
        assert not cuentas.se_siembra(la_base_es_nueva=False, forzado=False)

    def test_la_clave_inicial_no_se_puede_deducir(self):
        una, otra = cuentas.clave_al_azar(), cuentas.clave_al_azar()
        assert una != otra and len(una) >= 24

    def test_el_arranque_usa_esas_dos_reglas(self):
        from tests.codigo_del_arranque import codigo_del_arranque

        arranque = codigo_del_arranque()
        siembra = arranque[arranque.index("for email, rol, nombre in USUARIOS_CORPORATIVOS:") :][
            :2600
        ]
        assert "if not _sembrar:" in siembra
        assert siembra.count("get_password_hash(_cuentas.clave_al_azar())") == 2
        assert "_la_base_es_nueva = db.query(UsuarioRecord).count() == 0" in arranque
        # La clave ya no sale del correo.
        assert 'email.split("@")[0]' not in arranque and "password_inicial" not in arranque


# ─── 9 · Las vacaciones ───────────────────────────────────────────────────


def _dia(dias: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=dias)).date().isoformat()


class TestLasVacaciones:
    def _anotar(self, entrar, mundo, **campos):
        cuerpo = dict(desde=_dia(2), hasta=_dia(10))
        cuerpo.update(campos)
        return entrar(mundo["ana"]).post("/usuarios/yo/vacaciones", json=cuerpo)

    def test_se_delega_en_un_gestor_activo(self, entrar, mundo, db):
        r = self._anotar(entrar, mundo, delega_a_email=" Beto.Gestor@ejemplo.test ")
        assert r.status_code == 200, r.text
        assert r.json()["vacaciones"]["delega_a_email"] == "beto.gestor@ejemplo.test"

    def test_sin_delegar_tambien_se_anotan(self, entrar, mundo):
        r = self._anotar(entrar, mundo)
        assert r.status_code == 200 and r.json()["vacaciones"]["delega_a_email"] is None

    @pytest.mark.parametrize(
        "quien,dice",
        [
            ("consulta", "no es una cuenta de gestor"),
            ("coord", "no es una cuenta de gestor"),
            ("ana", "en usted mismo"),
        ],
    )
    def test_en_quien_no_se_puede_delegar(self, entrar, mundo, quien, dice):
        r = self._anotar(entrar, mundo, delega_a_email=mundo[quien].email)
        assert r.status_code == 400 and dice in r.json()["detail"], r.text

    def test_ni_en_una_cuenta_inactiva_o_que_no_existe(self, entrar, mundo, db):
        mundo["beto"].activo = 0
        db.commit()
        for correo in (mundo["beto"].email, "nadie@ejemplo.test"):
            r = self._anotar(entrar, mundo, delega_a_email=correo)
            assert r.status_code == 400 and "No hay una cuenta activa" in r.json()["detail"]

    def test_un_periodo_que_ya_paso_no_se_anota(self, entrar, mundo):
        r = self._anotar(entrar, mundo, desde=_dia(-20), hasta=_dia(-15))
        assert r.status_code == 400 and "ya pasó" in r.json()["detail"]

    def test_el_que_ya_empezo_y_no_ha_terminado_si(self, entrar, mundo):
        assert self._anotar(entrar, mundo, desde=_dia(-2), hasta=_dia(3)).status_code == 200

    @pytest.mark.parametrize(
        "campos,dice",
        [
            ({"desde": _dia(10), "hasta": _dia(2)}, "anterior"),
            ({"hasta": _dia(200)}, "90 días"),
            ({"desde": "pronto"}, "no se entiende"),
        ],
    )
    def test_las_fechas(self, entrar, mundo, campos, dice):
        r = self._anotar(entrar, mundo, **campos)
        assert r.status_code == 400 and dice in r.json()["detail"], r.text

    def test_los_avisos_ya_no_hablan_de_vos(self):
        rutas = (RAIZ / "app" / "api" / "routers" / "usuarios.py").read_text(encoding="utf-8")
        for viejo in (
            "No te podes delegar a vos mismo",
            "Fecha invalida",
            "delega_a_email no existe",
        ):
            assert viejo not in rutas, viejo


# ─── 13 · Menores ─────────────────────────────────────────────────────────


class TestMenores:
    def test_la_doble_clave_cuenta_a_quien_la_activo(self, entrar, mundo, db):
        """Contaba a quien tenía el código guardado, aunque no la hubiera activado."""
        mundo["ana"].totp_secret = "A" * 16  # empezó a configurarla y no terminó
        mundo["beto"].totp_secret, mundo["beto"].totp_activo = "B" * 16, 1
        db.commit()
        r = entrar(mundo["coord"]).get("/usuarios/stats")
        assert r.status_code == 200 and r.json()["con_2fa"] == 1

    def test_el_escritorio_remoto_ya_no_esta(self, entrar, mundo, db):
        """09-12-2026 (P-199, punto 4; G-73). Yesid: «quite el escritorio remoto y la
        llave de larga duración». Antes cada quien anotaba aquí el número de su PC y
        coordinación pedía el enlace para entrar a él."""
        r = entrar(mundo["ana"]).post("/usuarios/yo/rustdesk", json={"rustdesk_id": "123456789"})
        assert r.status_code in (404, 405), r.text
        db.refresh(mundo["ana"])
        assert mundo["ana"].rustdesk_id is None, "no se guardó nada"
        mundo["ana"].rustdesk_id = "123456789"  # uno que hubiera quedado de antes
        db.commit()
        r = entrar(mundo["coord"]).get(f"/usuarios/{mundo['ana'].id}/rustdesk-link")
        assert "rustdesk://" not in r.text and "123456789" not in r.text
        assert db.query(AuditLogRecord).filter_by(accion="RUSTDESK_CONNECT").count() == 0
        for quien in ("ana", "coord"):
            assert "rustdesk_id" not in entrar(mundo[quien]).get("/usuarios/yo").json()
        for u in entrar(mundo["coord"]).get("/usuarios/").json():
            assert "rustdesk_id" not in u and "rustdesk_etiqueta" not in u
