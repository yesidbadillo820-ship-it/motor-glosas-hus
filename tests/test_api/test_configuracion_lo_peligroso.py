"""Lo peligroso de «Configuración»: apagado, o con rastro (12-11-2026).

Prueba y error de «Configuración», puntos 2, 4, 5 y 6
(`bitacora/2026-11-11_1708_prueba-y-error-de-configuracion.md`):

- «Borrar todo» borró 7.910 glosas en 0,15 segundos, sin respaldo, y dejó la
  numeración empezando otra vez en 1;
- «Rellenar datos antiguos» escribió códigos deducidos del texto en 7.704;
- «Enviar alertas vencimiento» escogía por un color guardado y no por el reloj
  de Vencimientos;
- la llave de larga duración se generó para otro administrador y en el
  registro de actividad no quedó nada.

Yesid, 12-11-2026: «dale, arregle todos y siga con el siguiente botón».
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_utc
from app.database import Base, get_db
from app.models.db import AuditLogRecord, ConciliacionRecord, GlosaRecord, UsuarioRecord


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


def _cuenta(db, correo: str, rol: str, activo: int = 1) -> UsuarioRecord:
    u = UsuarioRecord(nombre=correo, email=correo, password_hash="x", rol=rol, activo=activo)
    db.add(u)
    db.commit()
    db.refresh(u)
    return u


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


@pytest.fixture
def admin(db):
    return _cuenta(db, "administracion@ejemplo.test", "SUPER_ADMIN")


@pytest.fixture
def glosa(db):
    g = GlosaRecord(
        eps="ENTIDAD FICTICIA A",
        paciente="N/A",
        codigo_glosa="TA0201",
        valor_objetado=25_000,
        etapa="RESPUESTA",
        estado="RADICADA",
        factura="HUS0000996003",
        dictamen="<p>CÓDIGO RESPUESTA RE9901. EL SERVICIO 890201 CONSULTA SE PRESTÓ.</p>",
        creado_en=ahora_utc(),
    )
    db.add(g)
    db.commit()
    return g


class TestBorrarTodoEstaApagado:
    def test_no_borra_nada_ni_con_la_frase_de_confirmacion(self, entrar, admin, glosa, db):
        db.add(ConciliacionRecord(glosa_id=glosa.id))
        db.commit()
        r = entrar(admin).post(
            "/admin/reset-datos",
            json={"confirmar": "CONFIRMAR-BORRADO-TOTAL", "borrar_historial": True},
        )
        assert r.status_code == 409, r.text
        assert "apagado" in r.json()["detail"] and "No se borró nada" in r.json()["detail"]
        db.expire_all()
        assert db.query(GlosaRecord).count() == 1
        assert db.query(ConciliacionRecord).count() == 1

    def test_sigue_siendo_solo_de_administracion(self, entrar, db):
        coord = _cuenta(db, "coordinacion@ejemplo.test", "COORDINADOR")
        assert entrar(coord).post("/admin/reset-datos").status_code == 403


class TestRellenarDatosAntiguosEstaApagado:
    def test_no_le_escribe_nada_a_las_glosas(self, entrar, admin, glosa, db):
        r = entrar(admin).post("/admin/backfill-historial")
        assert r.status_code == 409 and "No se cambió nada" in r.json()["detail"]
        db.expire_all()
        g = db.query(GlosaRecord).one()
        assert g.codigo_respuesta is None and g.cups_servicio is None
        assert db.query(AuditLogRecord).filter_by(accion="BACKFILL_HISTORIAL").count() == 0


class TestElEnvioViejoDeAlertasEstaApagado:
    def test_no_envia_y_dice_donde_estan_los_avisos(self, entrar, admin, monkeypatch):
        from app.services import email_service

        async def _no_debe_llamarse(db):  # pragma: no cover
            raise AssertionError("el correo masivo viejo no se debe llamar")

        monkeypatch.setattr(email_service, "enviar_alertas_vencimiento_masivo", _no_debe_llamarse)
        r = entrar(admin).post("/admin/enviar-alertas-vencimiento")
        assert r.status_code == 409
        assert "No se envió ningún correo" in r.json()["detail"]
        assert "Vencimientos" in r.json()["detail"]


class TestLaLlaveDeLargaDuracion:
    def _pedir(self, entrar, admin, correo: str, dias):
        return entrar(admin).post("/auth/token-integracion", data={"email": correo, "dias": dias})

    def test_no_se_genera_para_una_cuenta_de_administracion(self, entrar, admin, db):
        otra = _cuenta(db, "otra.admin@ejemplo.test", "SUPER_ADMIN")
        r = self._pedir(entrar, admin, otra.email, 30)
        assert r.status_code == 400, r.text
        assert "cuenta de administración" in r.json()["detail"]
        assert db.query(AuditLogRecord).filter_by(accion="LLAVE_DE_INTEGRACION").count() == 0

    def test_queda_anotado_quien_para_quien_y_por_cuanto(self, entrar, admin, db):
        servicio = _cuenta(db, "programa.soportes@ejemplo.test", "AUDITOR")
        r = self._pedir(entrar, admin, servicio.email, 90)
        assert r.status_code == 200, r.text
        rastro = db.query(AuditLogRecord).filter_by(accion="LLAVE_DE_INTEGRACION").one()
        assert rastro.usuario_email == admin.email and rastro.registro_id == servicio.id
        assert rastro.detalle == f"Llave de 90 días para {servicio.email} (rol AUDITOR)"
        # La llave no queda guardada en el registro.
        assert r.json()["access_token"] not in (rastro.detalle or "")

    def test_si_se_piden_mas_dias_del_tope_lo_dice(self, entrar, admin, db):
        servicio = _cuenta(db, "programa.soportes@ejemplo.test", "AUDITOR")
        d = self._pedir(entrar, admin, servicio.email, 5000).json()
        assert (d["expira_en_dias"], d["dias_pedidos"]) == (730, 5000)
        assert d["aviso"] == "Pidió 5000 días y el tope es 730: la llave quedó de 730 días."

    def test_dentro_del_tope_no_hay_aviso(self, entrar, admin, db):
        servicio = _cuenta(db, "programa.soportes@ejemplo.test", "AUDITOR")
        assert self._pedir(entrar, admin, servicio.email, 365).json()["aviso"] == ""

    @pytest.mark.parametrize("dias", [0, -5])
    def test_cero_dias_ya_no_son_365(self, entrar, admin, db, dias):
        servicio = _cuenta(db, "programa.soportes@ejemplo.test", "AUDITOR")
        r = self._pedir(entrar, admin, servicio.email, dias)
        assert r.status_code == 400 and "de 1 a 730" in r.json()["detail"]

    def test_los_textos_van_en_claro(self, entrar, admin, db):
        servicio = _cuenta(db, "programa.soportes@ejemplo.test", "AUDITOR")
        uso = self._pedir(entrar, admin, servicio.email, 30).json()["uso"]
        assert "Para anularla, desactive esa cuenta" in uso and "Pega este token" not in uso
