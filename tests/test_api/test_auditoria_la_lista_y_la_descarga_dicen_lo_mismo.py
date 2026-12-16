"""«Auditoría»: la lista y las descargas dicen lo mismo, y cada descarga queda anotada.

12-11-2026 (PN-34). En la prueba de la pantalla, con «gestor» en la casilla la
lista decía «Sin registros» y el archivo traía 20 renglones: filtraban con
reglas distintas. Y bajar el registro, o los datos del motor en JSON (todas las
glosas, con paciente), no dejaba rastro.

La regla, por dentro: `tests/test_services/test_el_registro_de_actividad_una_sola_regla.py`.
"""

from __future__ import annotations

import io
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import (
    ROL_AUDITOR,
    ROL_COORDINADOR,
    ROL_SUPER_ADMIN,
    ROL_VIEWER,
    AuditLogRecord,
    GlosaRecord,
    UsuarioRecord,
)

RUTAS_DEL_REGISTRO = ["/audit/", "/audit/filtros", "/audit/export.xlsx", "/audit/export.csv"]


@pytest.fixture
def db_session():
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


@pytest.fixture
def entrar(db_session):
    from app.api.deps import get_usuario_actual
    from app.main import app

    def _como(rol: str = ROL_COORDINADOR) -> TestClient:
        usuario = UsuarioRecord(
            id=1, email=f"{rol.lower()}@ejemplo.test", rol=rol, activo=1, nombre=rol.title()
        )
        app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
        # Solo se suplanta la identidad: el chequeo de rol corre de verdad.
        app.dependency_overrides[get_usuario_actual] = lambda: usuario
        return TestClient(app)

    try:
        yield _como
    finally:
        app.dependency_overrides.clear()


def _anotar(db, **campos):
    base = dict(
        usuario_email="gestor.uno@ejemplo.test",
        usuario_rol="AUDITOR",
        accion="ACTUALIZAR",
        tabla="usuarios",
        registro_id=1,
        timestamp=datetime(2026, 11, 10, 15, 0, tzinfo=timezone.utc),
    )
    base.update(campos)
    db.add(AuditLogRecord(**base))
    db.commit()


@pytest.fixture
def registro(db_session):
    """Un registro parecido al de la prueba: cambios, consultas, constancias y robots."""
    g = GlosaRecord(eps="ENTIDAD FICTICIA A", factura="HUS0000991234", estado="RESPONDIDA")
    db_session.add(g)
    db_session.add(
        UsuarioRecord(
            email="gestor.uno@ejemplo.test", nombre="Rosa Ficticia", rol="AUDITOR", activo=1
        )
    )
    db_session.commit()
    _anotar(db_session, accion="ASIGNAR", tabla="glosas", registro_id=g.id)
    _anotar(db_session, accion="BULK_ASIGNAR", tabla="glosas", registro_id=g.id)
    _anotar(db_session, accion="REFINAR_IA", tabla="historial", registro_id=g.id)
    _anotar(db_session, accion="VERIFICACION_CONTRACTUAL", tabla="historial", registro_id=g.id)
    _anotar(db_session, accion="LISTAR_SOPORTES_FACTURA", tabla="soportes_share", registro_id=None)
    _anotar(db_session, accion="BOT_ERROR", tabla="trabajos_bot", usuario_rol="AGENTE_PC")
    _anotar(db_session, usuario_email="gestor.dos@ejemplo.test")
    _anotar(db_session, usuario_email="coordinacion@ejemplo.test", usuario_rol="COORDINADOR")
    return g


FILTROS = [
    {},
    {"clase": "cambios"},
    {"clase": "consultas"},
    {"clase": "constancias"},
    {"clase": "robots"},
    {"clase": "todo", "usuario": "gestor"},
    {"clase": "todo", "usuario": "GESTOR.UNO@EJEMPLO.TEST"},
    {"clase": "todo", "usuario": "rosa"},
    {"clase": "todo", "accion": "ASIGNAR"},
    {"clase": "todo", "tabla": "glosas"},
    {"clase": "todo", "factura": "HUS0000991234"},
    {"clase": "todo", "desde": "2026-11-10", "hasta": "2026-11-10"},
    {"clase": "todo", "hasta": "2026-11-09"},
]


class TestQuienPuede:
    @pytest.mark.parametrize("ruta", RUTAS_DEL_REGISTRO)
    @pytest.mark.parametrize("rol", [ROL_COORDINADOR, ROL_SUPER_ADMIN])
    def test_coordinacion_y_administracion(self, entrar, registro, ruta, rol):
        assert entrar(rol).get(ruta).status_code == 200

    @pytest.mark.parametrize("ruta", RUTAS_DEL_REGISTRO)
    @pytest.mark.parametrize("rol", [ROL_AUDITOR, ROL_VIEWER])
    def test_el_gestor_y_el_de_consulta_no(self, entrar, registro, ruta, rol):
        assert entrar(rol).get(ruta).status_code == 403


class TestLoMismoEnLaPantallaYEnElArchivo:
    @pytest.mark.parametrize("filtros", FILTROS)
    def test_el_excel_trae_lo_de_la_lista(self, entrar, registro, filtros):
        c = entrar()
        lista = c.get("/audit/", params=filtros)
        excel = c.get("/audit/export.xlsx", params=filtros)
        assert lista.status_code == excel.status_code == 200
        assert int(excel.headers["x-total"]) == lista.json()["total"]
        assert int(excel.headers["x-renglones"]) == lista.json()["total"]
        # Y por dentro: los mismos renglones, en el mismo orden.
        hoja = load_workbook(io.BytesIO(excel.content)).active
        codigos = [f[13] for f in list(hoja.iter_rows(values_only=True))[7:]]
        assert codigos == [r["accion"] for r in lista.json()["items"]]

    @pytest.mark.parametrize("filtros", FILTROS)
    def test_el_csv_tambien(self, entrar, registro, filtros):
        c = entrar()
        total = c.get("/audit/", params=filtros).json()["total"]
        csv = c.get("/audit/export.csv", params=filtros)
        assert int(csv.headers["x-total"]) == total
        assert len([ln for ln in csv.text.splitlines() if ln.strip()]) - 1 == total

    def test_lo_que_se_vio_en_la_prueba(self, entrar, registro):
        """Con «gestor» escrito: la pantalla, nada; el archivo, renglones."""
        c = entrar()
        en_pantalla = c.get("/audit/", params={"usuario": "gestor"}).json()["total"]
        assert en_pantalla == 7
        assert int(c.get("/audit/export.csv", params={"usuario": "gestor"}).headers["x-total"]) == 7
        # El nombre de antes del filtro sigue sirviendo.
        assert c.get("/audit/", params={"usuario_email": "gestor"}).json()["total"] == 7

    def test_asignar_no_trae_la_asignacion_en_lote(self, entrar, registro):
        c = entrar()
        assert [
            r["accion"] for r in c.get("/audit/", params={"accion": "ASIGNAR"}).json()["items"]
        ] == ["ASIGNAR"]
        assert "BULK_ASIGNAR" not in c.get("/audit/export.csv", params={"accion": "ASIGNAR"}).text

    @pytest.mark.parametrize("ruta", ["/audit/", "/audit/export.xlsx", "/audit/export.csv"])
    def test_las_fechas_al_reves_se_dicen(self, entrar, registro, ruta):
        r = entrar().get(ruta, params={"desde": "2026-11-12", "hasta": "2026-11-10"})
        assert r.status_code == 422
        assert "posterior" in r.json()["detail"]


class TestLaLista:
    def test_cada_renglon_viene_en_claro(self, entrar, registro):
        d = entrar().get("/audit/", params={"clase": "cambios", "accion": "REFINAR_IA"}).json()
        (r,) = d["items"]
        assert r["cuando"] == "10/11/2026 10:00:00"
        assert r["timestamp"].endswith("+00:00")
        assert r["usuario_nombre"] == "Rosa Ficticia" and r["rol"] == "Gestor"
        assert r["que_hizo"] == "Refinó el escrito con IA"
        assert (r["sobre_que"], r["factura"]) == ("Glosa", "HUS0000991234")
        assert d["filtros"] and d["pages"] == 1

    def test_sin_nada_en_la_clase_dice_cuanto_hay_en_todo(self, entrar, registro):
        d = entrar().get("/audit/", params={"clase": "cambios", "accion": "BOT_ERROR"}).json()
        assert d["items"] == [] and d["total_en_todo"] == 1

    def test_las_listas_de_la_pantalla(self, entrar, registro):
        d = entrar().get("/audit/filtros").json()
        # P-198 (G-73): las entradas al motor van en su propia clase.
        assert [c["valor"] for c in d["clases"]] == [
            "cambios",
            "consultas",
            "entradas",
            "constancias",
            "robots",
            "todo",
        ]
        assert {t["valor"] for t in d["tablas"]} == {
            "glosas",
            "usuarios",
            "soportes_share",
            "trabajos_bot",
        }
        glosas = next(t for t in d["tablas"] if t["valor"] == "glosas")
        assert glosas["nombre"] == "Glosa" and glosas["renglones"] == 4
        assert d["total"] == 8

    def test_la_historia_de_una_glosa_mira_los_dos_nombres(self, entrar, registro):
        """`/audit/glosa/{id}` miraba solo «glosas»: se perdía lo anotado como «historial»."""
        acciones = {r["accion"] for r in entrar().get(f"/audit/glosa/{registro.id}").json()}
        assert acciones == {"ASIGNAR", "BULK_ASIGNAR", "REFINAR_IA", "VERIFICACION_CONTRACTUAL"}


class TestCadaDescargaQuedaAnotada:
    def _rastro(self, db, accion="DESCARGAR_REGISTRO"):
        db.expire_all()
        return db.query(AuditLogRecord).filter(AuditLogRecord.accion == accion).all()

    @pytest.mark.parametrize(
        "ruta,que", [("/audit/export.xlsx", "Excel"), ("/audit/export.csv", "CSV")]
    )
    def test_bajar_el_registro(self, entrar, registro, db_session, ruta, que):
        r = entrar(ROL_COORDINADOR).get(ruta, params={"clase": "cambios", "usuario": "gestor"})
        assert r.status_code == 200
        (rastro,) = self._rastro(db_session)
        assert rastro.usuario_email == "coordinador@ejemplo.test"
        assert rastro.campo == que
        assert "4 de 4 renglones" in rastro.detalle and "quién: gestor" in rastro.detalle

    def test_el_archivo_no_se_lleva_su_propio_rastro(self, entrar, registro):
        """El renglón de la descarga se anota después de armar el archivo."""
        assert "DESCARGAR_REGISTRO" not in entrar().get("/audit/export.csv").text

    def test_el_nombre_del_excel(self, entrar, registro):
        cd = entrar().get("/audit/export.xlsx").headers["content-disposition"]
        assert 'filename="registro-de-actividad-' in cd and cd.endswith('.xlsx"')

    def test_bajar_los_datos_del_motor(self, entrar, registro, db_session):
        r = entrar(ROL_SUPER_ADMIN).get("/admin/backup-db.json")
        assert r.status_code == 200
        (rastro,) = self._rastro(db_session, "DESCARGAR_DATOS")
        assert rastro.usuario_email == "super_admin@ejemplo.test"
        assert "glosas=1" in rastro.detalle and "MB" in rastro.detalle
        # No es la copia de seguridad, y el nombre ya no lo dice.
        cd = r.headers["content-disposition"]
        assert "backup" not in cd.lower() and 'filename="datos-del-motor-' in cd

    def test_coordinacion_no_baja_los_datos(self, entrar, registro, db_session):
        assert entrar(ROL_COORDINADOR).get("/admin/backup-db.json").status_code == 403
        assert self._rastro(db_session, "DESCARGAR_DATOS") == []
