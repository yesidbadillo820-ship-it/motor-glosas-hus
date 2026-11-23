"""Cada gestor ve y trabaja solo sus facturas en «Radicar respuestas a glosas» (PN-65).

Yesid, 20-11-2026, con capturas de un gestor: «La información que se cargue
mediante el Excel de asignaciones debe ser la fuente de referencia para
determinar qué facturas le corresponden a cada gestor», «La asignación no debe
hacerse simplemente mostrando las facturas de una EPS o entidad» y «El gestor
no debe poder visualizar las facturas de otro gestor manipulando filtros, URL,
solicitudes o parámetros».

Lo que se cuida aquí (Prueba C del encargo, y la parte del robot de la E):

- la regla: la glosa es del gestor por su correo o, si no tiene correo, por su
  nombre exacto; nunca por parecido, por equipo ni por la entidad;
- el libro de recepción (el Excel de asignaciones) reporta lo que no cuadra y no
  asigna a ciegas: sin gestor, gestor que no existe, gestor que se parece a
  varios, la misma factura con dos gestores; y el cambio de gestor queda anotado;
- las rutas de la radicación (listas, libro, verificar, mandar al libro, por
  entidad), del robot, del «Centro de robots» y de los lotes, con cada rol, y
  sin que un parámetro abra lo ajeno;
- el robot que lanza un gestor radica solo lo de ese gestor, y lo de los demás
  sigue en el libro sin perderse.
"""

from __future__ import annotations

import io
import json

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_usuario_actual
from app.database import Base, get_db
from app.models.db import (
    RAD_PENDIENTE,
    RAD_RECLAMADA,
    RAD_VERIFICAR_MANUAL,
    AuditLogRecord,
    GlosaRecord,
    LoteRecord,
    RadicacionEpsRecord,
    TrabajoBotRecord,
    UsuarioRecord,
)
from app.services import asignacion_de_facturas as asignacion
from app.services import radicacion_eps as svc
from tests.test_services.test_lotes_service import excel_bytes
from tests.test_services.test_reimportar_repara_el_texto_de_la_glosa import COLS_RECEPCION

DICTAMEN = (
    "<div>ESE HUS NO ACEPTA LA GLOSA. La objeción fue notificada fuera del término "
    "legal y el expediente reposa completo en el archivo institucional. Se sostiene "
    "la defensa técnica en su integridad conforme a la normativa vigente.</div>"
)

ANA = "ana.perez@hus.test"
BETO = "beto.ruiz@hus.test"
COORD = "coord@hus.test"
CONSULTA = "consulta@hus.test"


@pytest.fixture
def db():
    eng = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    s = sessionmaker(bind=eng)()
    for i, (correo, nombre, rol) in enumerate(
        [
            (ANA, "ANA PEREZ", "AUDITOR"),
            (BETO, "BETO RUIZ", "AUDITOR"),
            (COORD, "COORDINACION", "COORDINADOR"),
            (CONSULTA, "CONSULTA", "VIEWER"),
        ],
        start=1,
    ):
        s.add(UsuarioRecord(id=i, email=correo, nombre=nombre, rol=rol, activo=1))
    s.commit()
    yield s
    s.close()
    eng.dispose()


@pytest.fixture
def como(db):
    """`como(correo)` da el cliente con la sesión de esa persona. Solo se
    reemplaza quién entra: los permisos de cada ruta corren de verdad."""
    from app.main import app

    cliente = TestClient(app)

    def _como(correo: str) -> TestClient:
        usuario = db.query(UsuarioRecord).filter(UsuarioRecord.email == correo).one()
        app.dependency_overrides[get_db] = lambda: db
        app.dependency_overrides[get_usuario_actual] = lambda: usuario
        return cliente

    yield _como
    app.dependency_overrides.clear()


def _glosa(db, factura: str, **kw) -> GlosaRecord:
    base = dict(
        eps="COOSALUD EPS-S",
        factura=factura,
        codigo_glosa="SO0101",
        etapa="OBJECION",
        valor_objetado=180000.0,
        estado="PENDIENTE",
        workflow_state="RESPONDIDA",
        dictamen=DICTAMEN,
        modelo_ia="texto_fijo_extemporanea",
    )
    base.update(kw)
    g = GlosaRecord(**base)
    db.add(g)
    db.commit()
    return g


@pytest.fixture
def glosas(db):
    """Dos de Ana (una por correo y otra solo por su nombre), una de Beto, una sin
    dueño y una que solo se le «parece» a Ana."""
    return {
        "ana": _glosa(db, "HUS0000100001", auditor_email=ANA, gestor_nombre="ANA PEREZ"),
        "ana_nombre": _glosa(db, "HUS0000100002", auditor_email="", gestor_nombre="Ana  Perez"),
        "beto": _glosa(db, "HUS0000200001", auditor_email=BETO, gestor_nombre="BETO RUIZ"),
        "sin_dueno": _glosa(db, "HUS0000300001", auditor_email=None, gestor_nombre=None),
        "parecida": _glosa(db, "HUS0000400001", auditor_email="", gestor_nombre="ANA"),
    }


# ── 1. La regla ─────────────────────────────────────────────────────────


class TestLaRegla:
    def _u(self, db, correo):
        return db.query(UsuarioRecord).filter(UsuarioRecord.email == correo).one()

    def test_por_correo_o_por_nombre_exacto_y_nada_mas(self, db, glosas):
        ana = self._u(db, ANA)
        assert asignacion.es_suya(ana, glosas["ana"])
        assert asignacion.es_suya(ana, glosas["ana_nombre"])  # sin correo, nombre exacto
        assert not asignacion.es_suya(ana, glosas["beto"])
        assert not asignacion.es_suya(ana, glosas["sin_dueno"])
        assert not asignacion.es_suya(ana, glosas["parecida"])  # «ANA» no es «ANA PEREZ»

    def test_el_correo_manda_sobre_el_nombre(self, db):
        """Si la glosa ya tiene el correo de Beto, el nombre de Ana no la hace suya."""
        g = _glosa(db, "HUS0000500001", auditor_email=BETO, gestor_nombre="ANA PEREZ")
        assert not asignacion.es_suya(self._u(db, ANA), g)
        assert asignacion.es_suya(self._u(db, BETO), g)

    def test_la_consulta_sql_dice_lo_mismo_que_la_regla(self, db, glosas):
        for correo in (ANA, BETO):
            u = self._u(db, correo)
            por_sql = {g.id for g in asignacion.filtrar(db.query(GlosaRecord), u).all()}
            por_regla = {g.id for g in glosas.values() if asignacion.es_suya(u, g)}
            assert por_sql == por_regla, correo

    def test_con_tildes_y_enes_la_consulta_tambien_dice_lo_mismo(self, db):
        """20-11-2026 (PN-70): el lower() de SQLite deja «MARÍA» en «marÍa», y la
        consulta no reconocía ni el nombre idéntico de un gestor con tilde o eñe.
        El nombre se compara en Python, como en `es_suya`."""
        db.add(
            UsuarioRecord(
                id=20, email="maria@hus.test", nombre="MARÍA MUÑOZ", rol="AUDITOR", activo=1
            )
        )
        db.commit()
        maria = self._u(db, "maria@hus.test")
        identica = _glosa(db, "HUS0000600001", auditor_email="", gestor_nombre="MARÍA MUÑOZ")
        minusculas = _glosa(db, "HUS0000600002", auditor_email=None, gestor_nombre="maría  muñoz")
        sin_tildes = _glosa(db, "HUS0000600003", auditor_email="", gestor_nombre="MARIA MUNOZ")
        assert asignacion.es_suya(maria, identica) and asignacion.es_suya(maria, minusculas)
        assert not asignacion.es_suya(maria, sin_tildes)  # exacto: la tilde cuenta
        por_sql = {g.id for g in asignacion.filtrar(db.query(GlosaRecord), maria).all()}
        assert por_sql == {identica.id, minusculas.id}
        assert asignacion.ids_suyos(db, maria, [identica.id, minusculas.id, sin_tildes.id]) == {
            identica.id,
            minusculas.id,
        }

    def test_coordinacion_y_consulta_ven_todo(self, db, glosas):
        for correo in (COORD, CONSULTA):
            u = self._u(db, correo)
            assert asignacion.filtrar(db.query(GlosaRecord), u).count() == len(glosas)

    def test_la_factura_se_compara_completa(self, db, glosas):
        suyas, ajenas = asignacion.facturas_suyas(
            db, self._u(db, ANA), ["100001", "HUS100002", "HUS0000200001", "HUS0001000010"]
        )
        assert suyas == {"100001", "HUS100002"}
        assert ajenas == {"HUS0000200001", "HUS0001000010"}


# ── 2. El Excel de asignaciones (libro de recepción) ─────────────────────


def _indice(db):
    from app.services.recepcion_service import construir_indice_usuarios

    return construir_indice_usuarios(db)


class TestLaValidacionDelExcel:
    def test_reporta_cada_inconsistencia_sin_asignar_a_ciegas(self, db):
        db.add(UsuarioRecord(id=10, email="maria.lopez@hus.test", nombre="MARIA LOPEZ"))
        db.add(UsuarioRecord(id=11, email="maria.diaz@hus.test", nombre="MARIA DIAZ"))
        db.commit()
        filas = [
            {"fila": 2, "factura": "HUS0000100001", "gestor": "ANA PEREZ"},
            {"fila": 3, "factura": "", "gestor": "ANA PEREZ"},
            {"fila": 4, "factura": "HUS0000100003", "gestor": ""},
            {"fila": 5, "factura": "HUS0000100004", "gestor": "SIN ASIGNAR"},
            {"fila": 6, "factura": "HUS0000100005", "gestor": "PEDRO NADIE"},
            {"fila": 7, "factura": "HUS0000100006", "gestor": "MARIA"},
            {"fila": 8, "factura": "HUS0000100007", "gestor": "ANA PEREZ"},
            {"fila": 9, "factura": "100007", "gestor": "BETO RUIZ"},
        ]
        r = asignacion.validar_asignaciones(filas, _indice(db))
        assert r["hay_problemas"]
        assert r["sin_factura"] == [3]
        assert [x["fila"] for x in r["sin_gestor"]] == [4, 5]
        assert r["gestor_sin_usuario"] == {"PEDRO NADIE": [6]}
        assert r["gestor_ambiguo"] == {"MARIA": [7]}
        assert r["factura_con_varios_gestores"] == {
            "HUS0000100007": {"gestores": [ANA, BETO], "filas": [8, 9]}
        }
        assert r["facturas_asignadas"] == 1  # solo HUS0000100001 queda limpia

    def test_un_libro_limpio_no_tiene_problemas(self, db):
        filas = [
            {"fila": 2, "factura": "HUS0000100001", "gestor": "ANA PEREZ"},
            {"fila": 3, "factura": "HUS0000200001", "gestor": "BETO RUIZ"},
        ]
        r = asignacion.validar_asignaciones(filas, _indice(db))
        assert not r["hay_problemas"] and r["facturas_asignadas"] == 2


def _libro(*renglones) -> bytes:
    """Un libro de recepción (hoja INICIAL) con un renglón por (gestor, factura)."""
    wb = Workbook()
    h = wb.active
    h.title = "INICIAL"
    h.append(COLS_RECEPCION)
    for i, (gestor, factura) in enumerate(renglones):
        h.append(
            [
                gestor,
                "16/09/2026",
                "28/08/2026",
                "08/09/2026",
                "08/09/2026",
                "C240031 - COOSALUD ENTIDAD PROMOTORA DE SALUD",
                factura,
                str(191600 + i),
                35136,
                "06/10/2026",
                "Administrativo",
            ]
        )
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _importar(db, contenido: bytes):
    from app.services.recepcion_service import RecepcionService

    return RecepcionService(db).procesar_excel(contenido)


class TestLaImportacionDelLibro:
    def test_asigna_por_el_gestor_del_libro(self, db):
        _importar(db, _libro(("ANA PEREZ", "HUS0000610001"), ("BETO RUIZ", "HUS0000610002")))
        por_factura = {g.factura: g for g in db.query(GlosaRecord).all()}
        assert por_factura["HUS0000610001"].auditor_email == ANA
        assert por_factura["HUS0000610002"].auditor_email == BETO

    def test_lo_que_no_cuadra_sale_en_el_resumen(self, db):
        db.add(UsuarioRecord(id=10, email="maria.lopez@hus.test", nombre="MARIA LOPEZ"))
        db.add(UsuarioRecord(id=11, email="maria.diaz@hus.test", nombre="MARIA DIAZ"))
        db.commit()
        r = _importar(
            db,
            _libro(
                ("MARIA", "HUS0000620001"),
                ("SIN ASIGNAR", "HUS0000620002"),
                ("PEDRO NADIE", "HUS0000620003"),
            ),
        ).to_dict()
        assert r["gestores_ambiguos"] == ["MARIA"]
        assert r["filas_sin_gestor"] == 1
        assert "PEDRO NADIE" in r["gestores_sin_usuario"]
        avisos = " ".join(r["advertencias"])
        assert "se parece a varios usuarios" in avisos
        assert "no traen GESTOR" in avisos
        # Ninguna quedó asignada a ciegas.
        assert {g.auditor_email for g in db.query(GlosaRecord).all()} <= {None, ""}

    def test_el_cambio_de_gestor_queda_anotado(self, db):
        _importar(db, _libro(("ANA PEREZ", "HUS0000630001")))
        g = db.query(GlosaRecord).filter(GlosaRecord.factura == "HUS0000630001").one()
        assert g.auditor_email == ANA
        r = _importar(db, _libro(("BETO RUIZ", "HUS0000630001"))).to_dict()
        db.expire_all()
        g = db.query(GlosaRecord).filter(GlosaRecord.factura == "HUS0000630001").one()
        assert g.auditor_email == BETO
        assert r["asignaciones_cambiadas"] == 1
        nota = (
            db.query(AuditLogRecord).filter(AuditLogRecord.accion == "ASIGNACION_DEL_LIBRO").one()
        )
        assert (nota.registro_id, nota.valor_anterior, nota.valor_nuevo) == (g.id, ANA, BETO)
        assert "HUS0000630001" in nota.detalle and "BETO RUIZ" in nota.detalle

    def test_la_misma_factura_con_dos_gestores_se_avisa(self, db):
        r = _importar(
            db, _libro(("ANA PEREZ", "HUS0000640001"), ("BETO RUIZ", "HUS0000640001"))
        ).to_dict()
        assert r["facturas_con_varios_gestores"] == [
            {"factura": "HUS0000640001", "gestores": ["ANA PEREZ", "BETO RUIZ"]}
        ]
        assert "gestores distintos" in " ".join(r["advertencias"])


# ── 3. Las rutas de «Radicar respuestas a glosas» ───────────────────────


def _ids(filas, clave="glosa_id"):
    return sorted(f[clave] for f in filas)


class TestLasListas:
    def test_cada_gestor_ve_lo_suyo_y_sus_conteos(self, como, glosas):
        d = como(ANA).get("/radicacion/listas").json()
        assert _ids(d["glosas"]) == sorted([glosas["ana"].id, glosas["ana_nombre"].id])
        assert d["total"] == 2 and d["por_portal"] == {"COOSALUD": 2}
        assert d["resumen"]["respondidas"] == 2
        d = como(BETO).get("/radicacion/listas").json()
        assert _ids(d["glosas"]) == [glosas["beto"].id] and d["resumen"]["respondidas"] == 1

    def test_coordinacion_ve_todas(self, como, glosas):
        d = como(COORD).get("/radicacion/listas").json()
        assert _ids(d["glosas"]) == sorted(g.id for g in glosas.values())

    def test_los_parametros_no_abren_lo_ajeno(self, como, glosas):
        for q in ("?portal=COOSALUD", "?limite=1000", "?portal=DESCONOCIDO", "?usuario=" + BETO):
            d = como(ANA).get("/radicacion/listas" + q).json()
            assert glosas["beto"].id not in _ids(d["glosas"]), q
            assert glosas["sin_dueno"].id not in _ids(d["glosas"]), q

    def test_consulta_sigue_sin_la_radicacion(self, como, glosas):
        assert como(CONSULTA).get("/radicacion/listas").status_code == 403


class TestMandarAlLibro:
    def test_el_gestor_manda_lo_suyo_y_lo_ajeno_vuelve_con_su_motivo(self, como, db, glosas):
        ids = [glosas["ana"].id, glosas["beto"].id, glosas["sin_dueno"].id]
        d = como(ANA).post("/radicacion/encolar", json={"glosa_ids": ids}).json()
        assert d["encoladas"] == 1
        motivos = {x["glosa_id"]: x["motivo"] for x in d["rechazadas"]}
        assert motivos == {
            glosas["beto"].id: asignacion.NO_ES_SUYA,
            glosas["sin_dueno"].id: asignacion.NO_ES_SUYA,
        }
        libro = db.query(RadicacionEpsRecord).all()
        assert [f.glosa_id for f in libro] == [glosas["ana"].id]

    def test_queda_anotado_quien_la_mando(self, como, db, glosas):
        como(ANA).post("/radicacion/encolar", json={"glosa_ids": [glosas["ana"].id]})
        fila = db.query(RadicacionEpsRecord).one()
        nota = db.query(AuditLogRecord).filter(AuditLogRecord.accion == "RADICACION_ENCOLADA").one()
        assert (nota.usuario_email, nota.usuario_rol) == (ANA, "AUDITOR")
        assert nota.registro_id == fila.id and nota.valor_nuevo == RAD_PENDIENTE
        assert "HUS0000100001" in nota.detalle and "COOSALUD" in nota.detalle

    def test_mandar_dos_veces_no_duplica(self, como, db, glosas):
        for _ in range(2):
            como(ANA).post("/radicacion/encolar", json={"glosa_ids": [glosas["ana"].id]})
        assert db.query(RadicacionEpsRecord).count() == 1

    def test_coordinacion_manda_cualquiera(self, como, db, glosas):
        d = como(COORD).post("/radicacion/encolar", json={"glosa_ids": [glosas["beto"].id]})
        assert d.json()["encoladas"] == 1

    def test_consulta_no_manda(self, como, glosas):
        r = como(CONSULTA).post("/radicacion/encolar", json={"glosa_ids": [glosas["ana"].id]})
        assert r.status_code == 403


class TestElLibroYVerificar:
    @pytest.fixture
    def libro(self, db, glosas):
        svc.encolar(db, [glosas["ana"].id, glosas["beto"].id])
        return {f.glosa_id: f for f in db.query(RadicacionEpsRecord).all()}

    def test_cada_gestor_ve_su_parte_del_libro(self, como, glosas, libro):
        d = como(ANA).get("/radicacion/cola").json()
        assert _ids(d["filas"]) == [glosas["ana"].id] and d["total"] == 1
        d = como(ANA).get("/radicacion/cola?estado=PENDIENTE&portal=COOSALUD&limite=1000").json()
        assert _ids(d["filas"]) == [glosas["ana"].id]
        assert _ids(como(COORD).get("/radicacion/cola").json()["filas"]) == sorted(libro)

    def test_no_resuelve_la_dudosa_de_otro(self, como, db, glosas, libro):
        fila = libro[glosas["beto"].id]
        fila.estado = RAD_VERIFICAR_MANUAL
        db.commit()
        r = como(ANA).post(f"/radicacion/{fila.id}/verificar", json={"quedo_radicada": False})
        assert r.status_code == 403 and r.json()["detail"] == asignacion.NO_ES_SUYA
        r = como(BETO).post(f"/radicacion/{fila.id}/verificar", json={"quedo_radicada": False})
        assert r.status_code == 200


class TestPorEntidad:
    """«Por entidad» cuenta lo ABIERTO (lo que todavía no está respondido)."""

    @pytest.fixture
    def abiertas(self, db):
        return {
            "ana": _glosa(db, "HUS0000700001", workflow_state=None, auditor_email=ANA),
            "ana_nombre": _glosa(
                db,
                "HUS0000700002",
                workflow_state=None,
                auditor_email="",
                gestor_nombre="ANA PEREZ",
            ),
            "beto": _glosa(db, "HUS0000700003", workflow_state=None, auditor_email=BETO),
            "sin_dueno": _glosa(db, "HUS0000700004", workflow_state=None, auditor_email=None),
        }

    def test_el_gestor_ve_solo_lo_suyo_aunque_pida_todas(self, como, abiertas):
        for q in ("", "?alcance=todas", "?alcance=mias"):
            ents = como(ANA).get("/radicacion/entidades" + q).json()["entidades"]
            assert sum(e["abiertas"] for e in ents) == 2, q
        d = como(ANA).get("/radicacion/entidades/lote?entidad=COOSALUD&alcance=todas").json()
        assert _ids(d["glosas"], "id") == sorted([abiertas["ana"].id, abiertas["ana_nombre"].id])

    def test_coordinacion_ve_todas(self, como, abiertas):
        ents = como(COORD).get("/radicacion/entidades").json()["entidades"]
        assert sum(e["abiertas"] for e in ents) == len(abiertas)


# ── 4. El robot que lanza un gestor ─────────────────────────────────────


class TestElRobotDelGestor:
    @pytest.fixture
    def en_el_libro(self, db, glosas):
        svc.encolar(db, [glosas["ana"].id, glosas["beto"].id])

    def _corrida(self, db, pedido_por):
        t = TrabajoBotRecord(
            bot_id="coosalud-radicar", estado="RECLAMADO", pedido_por=pedido_por, equipo="PC-1"
        )
        db.add(t)
        db.commit()
        return t

    def test_radica_solo_lo_de_quien_lo_lanzo(self, db, glosas, en_el_libro):
        corrida = self._corrida(db, ANA)
        tomada = svc.reclamar_una(db, "COOSALUD", "PC-1")
        assert tomada and tomada["glosa_id"] == glosas["ana"].id
        assert svc.reclamar_una(db, "COOSALUD", "PC-1") is None  # lo de Beto no se toca
        db.expire_all()
        estados = {f.glosa_id: f for f in db.query(RadicacionEpsRecord).all()}
        assert estados[glosas["ana"].id].estado == RAD_RECLAMADA
        assert estados[glosas["ana"].id].trabajo_bot_id == corrida.id  # trazabilidad
        assert estados[glosas["beto"].id].estado == RAD_PENDIENTE  # sigue, no se pierde

    def test_lo_de_beto_lo_radica_su_corrida_o_la_de_coordinacion(self, db, glosas, en_el_libro):
        self._corrida(db, COORD)
        tomadas = {svc.reclamar_una(db, "COOSALUD", "PC-1")["glosa_id"] for _ in range(2)}
        assert tomadas == {glosas["ana"].id, glosas["beto"].id}

    def test_sin_corrida_de_la_pantalla_trabaja_como_antes(self, db, glosas, en_el_libro):
        """El robot abierto a mano en el PC (sin trabajo de la cola) toma todo."""
        assert svc.reclamar_una(db, "COOSALUD", "PC-1")["glosa_id"] == glosas["ana"].id
        assert svc.reclamar_una(db, "COOSALUD", "PC-1")["glosa_id"] == glosas["beto"].id


# ── 5. El «Centro de robots» y los lotes ────────────────────────────────


class TestElCentroDeRobots:
    @pytest.fixture
    def trabajos(self, db):
        de_beto = TrabajoBotRecord(
            bot_id="coosalud-radicar",
            estado="ERROR",
            pedido_por=BETO,
            parametros=json.dumps({"solo": "HUS0000200001"}),
            registro="Radicada HUS0000200001",
            error="El portal rechazó HUS0000200001",
            progreso="factura 1 de 1 (HUS0000200001)",
        )
        de_ana = TrabajoBotRecord(
            bot_id="simed-radicar",
            estado="TERMINADO",
            pedido_por=ANA,
            registro="Radicada HUS0000100001",
        )
        db.add_all([de_beto, de_ana])
        db.commit()
        return {"beto": de_beto, "ana": de_ana}

    def test_de_lo_ajeno_ve_el_estado_y_no_las_facturas(self, como, trabajos):
        d = como(ANA).get("/bots/trabajos").json()
        por_id = {t["id"]: t for t in d["recientes"]}
        ajeno = por_id[trabajos["beto"].id]
        assert ajeno["estado"] == "ERROR" and ajeno["error"] == "Falló"
        assert ajeno["registro"] is None and ajeno["parametros"] == {}
        assert "HUS0000200001" not in json.dumps(d)
        assert por_id[trabajos["ana"].id]["registro"] == "Radicada HUS0000100001"

    def test_tampoco_por_la_direccion_del_trabajo_ni_la_del_robot(self, como, trabajos):
        tid = trabajos["beto"].id
        for ruta in (
            f"/bots/trabajos/{tid}",
            "/bots/coosalud-radicar",
            "/bots/coosalud-radicar/historial",
            "/bots",
        ):
            r = como(ANA).get(ruta)
            assert r.status_code == 200 and "HUS0000200001" not in r.text, ruta

    def test_coordinacion_ve_el_detalle(self, como, trabajos):
        r = como(COORD).get(f"/bots/trabajos/{trabajos['beto'].id}").json()
        assert "HUS0000200001" in r["registro"]

    def test_no_reintenta_ni_cancela_lo_de_otro(self, como, db, trabajos):
        r = como(ANA).post("/bots/coosalud-radicar/reintentar")
        assert r.status_code == 409
        db.add(TrabajoBotRecord(bot_id="coosalud-radicar", estado="PENDIENTE", pedido_por=BETO))
        db.commit()
        r = como(ANA).post("/bots/coosalud-radicar/cancelar")
        assert r.status_code == 409 and "otra persona" in r.json()["detail"]
        assert como(BETO).post("/bots/coosalud-radicar/cancelar").json()["cancelados"] == 1
        assert como(BETO).post("/bots/coosalud-radicar/reintentar").status_code == 200


class TestLosLotes:
    def _subir(self, cliente, contenido=None):
        return cliente.post(
            "/lotes/",
            files={"archivo": ("r.xlsx", contenido or excel_bytes(), "application/octet-stream")},
            data={"pagador": "COOSALUD", "hoja": "BASE", "incluir_calidad": "false"},
        )

    def test_no_sube_un_excel_con_facturas_ajenas(self, como, db):
        _glosa(db, "HUS100", auditor_email=ANA)
        _glosa(db, "HUS200", auditor_email=BETO)
        r = self._subir(como(ANA))
        assert r.status_code == 403
        # La factura sale como está escrita en el Excel, para encontrarla ahí.
        assert "HUS200" in r.json()["detail"] and "HUS100" not in r.json()["detail"]
        assert "No se subió nada" in r.json()["detail"]
        assert db.query(LoteRecord).count() == 0

    def test_sube_el_suyo_y_cada_uno_ve_sus_lotes(self, como, db):
        _glosa(db, "HUS100", auditor_email=ANA)
        _glosa(db, "HUS200", auditor_email=ANA)
        lote = self._subir(como(ANA)).json()
        assert [x["id"] for x in como(ANA).get("/lotes/").json()] == [lote["id"]]
        assert como(BETO).get("/lotes/").json() == []
        r = como(BETO).get(f"/lotes/{lote['id']}")
        assert r.status_code == 403 and r.json()["detail"] == asignacion.LO_PIDIO_OTRA_PERSONA
        assert como(BETO).post(f"/lotes/{lote['id']}/resto").status_code == 403
        assert [x["id"] for x in como(COORD).get("/lotes/").json()] == [lote["id"]]
