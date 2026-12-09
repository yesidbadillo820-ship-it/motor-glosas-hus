"""Borrar una glosa queda anotado, y restaurarla la devuelve con todo lo suyo.

12-11-2026 (PN-34), de la prueba y error de «Auditoría»:

- borrar una glosa, una o varias de un golpe, no dejaba renglón en el registro;
- la papelera guardaba solo la glosa. La base borra con ella sus conceptos, las
  versiones del escrito, los comentarios y su conciliación con los adjuntos
  (`ON DELETE CASCADE`), y al restaurar volvía sin nada de eso. En el PC eran
  dos de cada tres glosas: 6.133 con conceptos (166.467 renglones);
- si la copia no se podía guardar, la glosa se borraba igual;
- a los 30 días el motor vacía la papelera cada noche, y no lo anotaba: de la
  glosa no quedaba ni quién la borró.

La base de estas pruebas tiene las llaves encendidas, como la del motor
(`registrar_pragmas_sqlite`): sin eso no borraría en cadena y no probarían nada.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, inspect
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import (
    ROL_AUDITOR,
    ROL_COORDINADOR,
    ROL_SUPER_ADMIN,
    AdjuntoConciliacionRecord,
    AuditLogRecord,
    ComentarioGlosaRecord,
    ConceptoGlosaRecord,
    ConciliacionRecord,
    DictamenVersionRecord,
    GlosaEliminadaRecord,
    GlosaRecord,
    UsuarioRecord,
)
from app.services import mantenimiento, papelera

CUANDO = datetime(2026, 11, 5, 15, 30, tzinfo=timezone.utc)
#: Desde la tarde del 12-11 (PN-35) ninguna glosa se borra sin decir por qué.
CON_RAZON = {"motivo": "duplicada en el Excel"}


def _base(con_llaves: bool):
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    if con_llaves:

        @event.listens_for(engine, "connect")
        def _llaves(conexion, _):
            conexion.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    return engine


@pytest.fixture
def db_session():
    engine = _base(con_llaves=True)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


@pytest.fixture
def db_sin_llaves():
    """Una base que no borra en cadena: lo que cuelga sobrevive al borrado."""
    engine = _base(con_llaves=False)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


QUIEN = UsuarioRecord(
    id=1, email="coordinacion@ejemplo.test", rol=ROL_COORDINADOR, activo=1, nombre="Coordinación"
)


@pytest.fixture
def cliente(db_session):
    from app.api.deps import get_usuario_actual
    from app.main import app

    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: QUIEN
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def _glosa_con_todo(db, factura="HUS0000990001") -> GlosaRecord:
    """Una glosa trabajada: dos conceptos, dos versiones del escrito, un
    comentario y una conciliación con un adjunto."""
    g = GlosaRecord(
        eps="ENTIDAD FICTICIA A",
        paciente="PACIENTE FICTICIO UNO",
        factura=factura,
        codigo_glosa="TA0201",
        valor_objetado=125000.0,
        estado="RESPONDIDA",
        dictamen="<p>ESE HUS NO ACEPTA GLOSA</p>",
        dictamen_generado_en=CUANDO,
        radicado_en=CUANDO,
    )
    db.add(g)
    db.flush()
    db.add_all(
        [
            ConceptoGlosaRecord(
                glosa_id=g.id,
                factura=factura,
                codigo_glosa="TA0201",
                valor_objetado=100000.0,
                dictamen_html="<p>concepto uno</p>",
                respondido_en=CUANDO,
            ),
            ConceptoGlosaRecord(
                glosa_id=g.id, factura=factura, codigo_glosa="SO0101", valor_objetado=25000.0
            ),
            DictamenVersionRecord(glosa_id=g.id, dictamen_html="<p>versión 1</p>", accion="CREAR"),
            DictamenVersionRecord(
                glosa_id=g.id, dictamen_html="<p>versión 2</p>", accion="REFINAR"
            ),
            ComentarioGlosaRecord(
                glosa_id=g.id, autor_email="gestor@ejemplo.test", texto="Falta la epicrisis"
            ),
        ]
    )
    conciliacion = ConciliacionRecord(
        glosa_id=g.id,
        creado_por="coordinacion@ejemplo.test",
        lugar="Sala 2",
        valor_conciliado=5000.0,
    )
    db.add(conciliacion)
    db.flush()
    db.add(
        AdjuntoConciliacionRecord(
            conciliacion_id=conciliacion.id, nombre="acta.pdf", contenido_b64="QUJD", tamano_bytes=3
        )
    )
    db.commit()
    db.refresh(g)
    return g


def _cuelga(db, glosa_id: int) -> dict[str, int]:
    db.expire_all()
    conciliaciones = [
        c.id for c in db.query(ConciliacionRecord).filter(ConciliacionRecord.glosa_id == glosa_id)
    ]
    return {
        "conceptos": db.query(ConceptoGlosaRecord).filter_by(glosa_id=glosa_id).count(),
        "versiones": db.query(DictamenVersionRecord).filter_by(glosa_id=glosa_id).count(),
        "comentarios": db.query(ComentarioGlosaRecord).filter_by(glosa_id=glosa_id).count(),
        "conciliaciones": len(conciliaciones),
        "adjuntos": db.query(AdjuntoConciliacionRecord)
        .filter(AdjuntoConciliacionRecord.conciliacion_id.in_(conciliaciones or [-1]))
        .count(),
    }


TODO = {"conceptos": 2, "versiones": 2, "comentarios": 1, "conciliaciones": 1, "adjuntos": 1}
NADA = {k: 0 for k in TODO}


def _rastro(db, accion: str) -> list[AuditLogRecord]:
    db.expire_all()
    return db.query(AuditLogRecord).filter(AuditLogRecord.accion == accion).all()


# ─── Qué cuelga de una glosa ───────────────────────────────────────────────


class TestLoQueCuelgaSeLeeDelModelo:
    def test_estan_las_cinco_tablas(self):
        assert set(papelera.tablas_que_cuelgan()) >= {
            "conceptos_glosa",
            "dictamen_versiones",
            "comentarios_glosa",
            "conciliaciones",
            "adjuntos_conciliacion",
        }

    def test_son_todas_las_que_la_base_borra_con_la_glosa(self):
        """Si mañana otra tabla cuelga de la glosa, entra sola: no hay lista a mano."""
        esperadas = set()
        pendientes = ["historial"]
        while pendientes:
            madre = pendientes.pop()
            for tabla in Base.metadata.sorted_tables:
                for llave in tabla.foreign_keys:
                    if (
                        llave.column.table.name == madre
                        and (llave.ondelete or "").upper() == "CASCADE"
                        and tabla.name not in esperadas
                    ):
                        esperadas.add(tabla.name)
                        pendientes.append(tabla.name)
        assert set(papelera.tablas_que_cuelgan()) == esperadas


# ─── Borrar ────────────────────────────────────────────────────────────────


class TestBorrarUnaGlosa:
    def test_la_base_se_lleva_lo_que_cuelga(self, db_session, cliente):
        """El punto de partida: sin copia, esto se pierde."""
        g = _glosa_con_todo(db_session)
        assert _cuelga(db_session, g.id) == TODO
        assert cliente.delete(f"/glosas/{g.id}", params=CON_RAZON).status_code == 200
        assert _cuelga(db_session, g.id) == NADA

    def test_queda_anotado_con_la_factura_y_con_quien(self, db_session, cliente):
        g = _glosa_con_todo(db_session)
        gid = g.id
        r = cliente.delete(f"/glosas/{gid}", params={"motivo": "duplicada"})
        assert r.status_code == 200
        (rastro,) = _rastro(db_session, "ELIMINAR_GLOSA")
        assert rastro.usuario_email == "coordinacion@ejemplo.test"
        assert (rastro.tabla, rastro.registro_id) == ("historial", gid)
        for parte in (
            "Factura HUS0000990001",
            "ENTIDAD FICTICIA A",
            "TA0201",
            "$ 125.000",
            "motivo: duplicada",
            f"papelera #{r.json()['papelera_id']}",
            "2 de conceptos_glosa",
        ):
            assert parte in rastro.detalle, parte
        # El paciente no va al registro.
        assert "PACIENTE" not in rastro.detalle

    def test_la_copia_lleva_lo_que_colgaba(self, db_session, cliente):
        g = _glosa_con_todo(db_session)
        pid = cliente.delete(f"/glosas/{g.id}", params=CON_RAZON).json()["papelera_id"]
        reg = db_session.get(GlosaEliminadaRecord, pid)
        bloques = {b["tabla"]: b for b in json.loads(reg.colgaba_json)}
        assert {t: len(b["filas"]) for t, b in bloques.items()} == {
            "conceptos_glosa": 2,
            "dictamen_versiones": 2,
            "comentarios_glosa": 1,
            "conciliaciones": 1,
            "adjuntos_conciliacion": 1,
        }
        assert bloques["adjuntos_conciliacion"]["madre"] == "conciliaciones"

    def test_si_la_copia_no_se_puede_guardar_no_se_borra(self, db_session, cliente, monkeypatch):
        """Antes avisaba en el registro del motor y borraba de todos modos."""
        g = _glosa_con_todo(db_session)
        gid = g.id

        def _falla(*a, **k):
            raise RuntimeError("disco lleno")

        monkeypatch.setattr(papelera, "guardar_copia", _falla)
        r = cliente.delete(f"/glosas/{gid}", params=CON_RAZON)
        assert r.status_code == 500
        assert r.json()["detail"] == papelera.MENSAJE_NO_SE_BORRO
        assert "disco lleno" not in r.text
        assert db_session.get(GlosaRecord, gid) is not None
        assert _cuelga(db_session, gid) == TODO
        assert _rastro(db_session, "ELIMINAR_GLOSA") == []

    def test_el_gestor_no_borra(self, db_session):
        from app.api.deps import get_usuario_actual
        from app.main import app

        g = _glosa_con_todo(db_session)
        gestor = UsuarioRecord(
            id=2, email="gestor@ejemplo.test", rol=ROL_AUDITOR, activo=1, nombre="G"
        )
        app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
        app.dependency_overrides[get_usuario_actual] = lambda: gestor
        try:
            assert TestClient(app).delete(f"/glosas/{g.id}").status_code == 403
        finally:
            app.dependency_overrides.clear()
        assert _rastro(db_session, "ELIMINAR_GLOSA") == []


class TestBorrarVariasDeUnGolpe:
    def test_un_renglon_por_glosa(self, db_session, cliente):
        a = _glosa_con_todo(db_session, "HUS0000990001")
        b = _glosa_con_todo(db_session, "HUS0000990002")
        r = cliente.post(
            "/glosas/bulk-mover-papelera",
            json={"glosa_ids": [a.id, b.id, 999999], "motivo": "Excel repetido"},
        )
        assert r.status_code == 200
        assert r.json()["movidas_a_papelera"] == 2 and r.json()["no_encontradas"] == [999999]
        rastros = _rastro(db_session, "ELIMINAR_GLOSA")
        assert len(rastros) == 2
        assert all(
            "borrada en lote" in x.detalle and "Excel repetido" in x.detalle for x in rastros
        )
        assert {x.detalle.split(" · ")[0] for x in rastros} == {
            "Factura HUS0000990001",
            "Factura HUS0000990002",
        }

    def test_la_que_falla_no_arrastra_a_las_demas(self, db_session, cliente, monkeypatch):
        a = _glosa_con_todo(db_session, "HUS0000990001")
        b = _glosa_con_todo(db_session, "HUS0000990002")
        ids = (a.id, b.id)
        de_verdad = papelera.guardar_copia

        def _falla_la_segunda(db, glosa, **k):
            if glosa.id == ids[1]:
                raise RuntimeError("no se pudo")
            return de_verdad(db, glosa, **k)

        monkeypatch.setattr(papelera, "guardar_copia", _falla_la_segunda)
        d = cliente.post(
            "/glosas/bulk-mover-papelera", json={"glosa_ids": list(ids), "motivo": "Excel repetido"}
        ).json()
        assert d["movidas_a_papelera"] == 1
        assert [f["id"] for f in d["fallidas"]] == [ids[1]]
        db_session.expire_all()
        assert db_session.get(GlosaRecord, ids[0]) is None
        assert db_session.get(GlosaRecord, ids[1]) is not None
        assert len(_rastro(db_session, "ELIMINAR_GLOSA")) == 1

    def test_el_ensayo_no_borra_ni_anota(self, db_session, cliente):
        g = _glosa_con_todo(db_session)
        d = cliente.post(
            "/glosas/bulk-mover-papelera", json={"glosa_ids": [g.id], "dry_run": True}
        ).json()
        assert d["dry_run"] is True and d["movidas_a_papelera"] == 1
        assert db_session.get(GlosaRecord, g.id) is not None
        assert _rastro(db_session, "ELIMINAR_GLOSA") == []


# ─── Restaurar ─────────────────────────────────────────────────────────────


class TestRestaurar:
    def test_vuelve_con_todo_lo_suyo_y_con_su_numero(self, db_session, cliente):
        g = _glosa_con_todo(db_session)
        gid = g.id
        pid = cliente.delete(f"/glosas/{gid}", params=CON_RAZON).json()["papelera_id"]
        r = cliente.post(f"/papelera/{pid}/restaurar")
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["nuevo_id"] == gid and d["mismo_numero"] is True
        assert d["volvieron"] == {
            "conceptos_glosa": 2,
            "dictamen_versiones": 2,
            "comentarios_glosa": 1,
            "conciliaciones": 1,
            "adjuntos_conciliacion": 1,
        }
        assert _cuelga(db_session, gid) == TODO
        vuelta = db_session.get(GlosaRecord, gid)
        assert (
            vuelta.factura == "HUS0000990001"
            and vuelta.dictamen == "<p>ESE HUS NO ACEPTA GLOSA</p>"
        )
        assert vuelta.radicado_en is not None
        # Y sale de la papelera: no queda en los dos lados.
        assert db_session.query(GlosaEliminadaRecord).count() == 0

    def test_lo_que_vuelve_es_lo_mismo_que_habia(self, db_session, cliente):
        g = _glosa_con_todo(db_session)
        gid = g.id
        pid = cliente.delete(f"/glosas/{gid}", params=CON_RAZON).json()["papelera_id"]
        cliente.post(f"/papelera/{pid}/restaurar")
        db_session.expire_all()
        conceptos = (
            db_session.query(ConceptoGlosaRecord)
            .filter_by(glosa_id=gid)
            .order_by(ConceptoGlosaRecord.valor_objetado.desc())
            .all()
        )
        assert [(c.codigo_glosa, c.valor_objetado) for c in conceptos] == [
            ("TA0201", 100000.0),
            ("SO0101", 25000.0),
        ]
        assert conceptos[0].dictamen_html == "<p>concepto uno</p>"
        assert conceptos[0].respondido_en is not None
        assert {
            v.dictamen_html for v in db_session.query(DictamenVersionRecord).filter_by(glosa_id=gid)
        } == {"<p>versión 1</p>", "<p>versión 2</p>"}
        (comentario,) = db_session.query(ComentarioGlosaRecord).filter_by(glosa_id=gid).all()
        assert comentario.texto == "Falta la epicrisis"
        (conciliacion,) = db_session.query(ConciliacionRecord).filter_by(glosa_id=gid).all()
        assert (conciliacion.lugar, conciliacion.valor_conciliado) == ("Sala 2", 5000.0)
        (adjunto,) = db_session.query(AdjuntoConciliacionRecord).all()
        assert (adjunto.conciliacion_id, adjunto.nombre, adjunto.contenido_b64) == (
            conciliacion.id,
            "acta.pdf",
            "QUJD",
        )

    def test_queda_anotado_con_la_factura_y_lo_que_volvio(self, db_session, cliente):
        g = _glosa_con_todo(db_session)
        gid = g.id
        pid = cliente.delete(f"/glosas/{gid}", params=CON_RAZON).json()["papelera_id"]
        cliente.post(f"/papelera/{pid}/restaurar")
        (rastro,) = _rastro(db_session, "RESTAURAR_GLOSA")
        assert rastro.registro_id == gid
        for parte in ("Factura HUS0000990001", f"papelera #{pid}", "2 de conceptos_glosa"):
            assert parte in rastro.detalle, parte

    def test_si_otro_tomo_su_numero_vuelve_con_uno_nuevo(self, db_session, cliente):
        """La base le da el número de la última glosa borrada a la siguiente que entra."""
        g = _glosa_con_todo(db_session)
        gid = g.id
        pid = cliente.delete(f"/glosas/{gid}", params=CON_RAZON).json()["papelera_id"]
        intrusa = GlosaRecord(id=gid, eps="OTRA", factura="HUS0000995555", estado="RADICADA")
        db_session.add(intrusa)
        db_session.commit()
        d = cliente.post(f"/papelera/{pid}/restaurar").json()
        assert d["mismo_numero"] is False and d["nuevo_id"] != gid
        assert _cuelga(db_session, d["nuevo_id"]) == TODO
        # A la que tomó el número no se le pega nada de la otra.
        assert _cuelga(db_session, gid) == NADA
        (rastro,) = _rastro(db_session, "RESTAURAR_GLOSA")
        assert f"número anterior {gid}" in rastro.detalle

    def test_una_copia_de_antes_del_arreglo_se_restaura_como_antes(self, db_session, cliente):
        """Las copias viejas no traen lo que colgaba: vuelve la glosa, y no falla."""
        db_session.add(
            GlosaEliminadaRecord(
                glosa_id_original=77,
                snapshot_json=json.dumps(
                    {"eps": "ENTIDAD FICTICIA A", "factura": "HUS0000990077", "id": 77}
                ),
                eliminado_por="coordinacion@ejemplo.test",
            )
        )
        db_session.commit()
        d = cliente.post("/papelera/1/restaurar").json()
        assert d["nuevo_id"] == 77 and d["volvieron"] == {}

    def test_lo_que_no_se_puede_restaurar_sigue_en_la_papelera(
        self, db_session, cliente, monkeypatch
    ):
        g = _glosa_con_todo(db_session)
        gid = g.id
        pid = cliente.delete(f"/glosas/{gid}", params=CON_RAZON).json()["papelera_id"]

        def _falla(*a, **k):
            raise RuntimeError("INSERT INTO conceptos_glosa … PACIENTE FICTICIO UNO")

        monkeypatch.setattr(papelera, "_devolver_lo_que_colgaba", _falla)
        r = cliente.post(f"/papelera/{pid}/restaurar")
        assert r.status_code == 500
        assert r.json()["detail"] == papelera.MENSAJE_NO_SE_PUDO_RESTAURAR
        assert "PACIENTE" not in r.text and "INSERT" not in r.text
        db_session.expire_all()
        assert db_session.get(GlosaEliminadaRecord, pid) is not None
        assert db_session.get(GlosaRecord, gid) is None
        assert _rastro(db_session, "RESTAURAR_GLOSA") == []

    def test_restaurar_dos_veces_la_misma(self, db_session, cliente):
        g = _glosa_con_todo(db_session)
        pid = cliente.delete(f"/glosas/{g.id}", params=CON_RAZON).json()["papelera_id"]
        assert cliente.post(f"/papelera/{pid}/restaurar").status_code == 200
        assert cliente.post(f"/papelera/{pid}/restaurar").status_code == 404


class TestSiLaBaseNoBorroEnCadena:
    def test_lo_que_sobrevivio_no_se_duplica(self, db_sin_llaves):
        """En una base sin las llaves encendidas lo que cuelga se queda: al
        restaurar no se vuelve a crear, solo se le deja su glosa."""
        db = db_sin_llaves
        g = _glosa_con_todo(db)
        gid = g.id
        pid = papelera.borrar_glosa(db, g, QUIEN, "prueba")
        assert _cuelga(db, gid) == TODO  # sobrevivió
        d = papelera.restaurar(db, pid, QUIEN)
        assert d["nuevo_id"] == gid
        assert _cuelga(db, gid) == TODO  # ni de más ni de menos


# ─── La lista no carga lo que colgaba ──────────────────────────────────────


class TestLaListaSigueLiviana:
    def test_lo_que_colgaba_solo_se_lee_al_restaurar(self, db_session, cliente):
        g = _glosa_con_todo(db_session)
        cliente.delete(f"/glosas/{g.id}", params=CON_RAZON)
        db_session.expire_all()
        reg = db_session.query(GlosaEliminadaRecord).first()
        assert "colgaba_json" in inspect(reg).unloaded

    def test_la_lista_trae_la_glosa_como_siempre(self, db_session, cliente):
        g = _glosa_con_todo(db_session)
        cliente.delete(f"/glosas/{g.id}", params={"motivo": "duplicada"})
        (fila,) = cliente.get("/papelera/").json()
        assert fila["factura"] == "HUS0000990001" and fila["motivo"] == "duplicada"
        assert fila["dias_restantes_restaurar"] == 30


# ─── Sacar de la papelera para siempre ─────────────────────────────────────


ADMINISTRACION = UsuarioRecord(
    id=3, email="admin@ejemplo.test", rol=ROL_SUPER_ADMIN, activo=1, nombre="Administración"
)


class TestPurgar:
    """«Borrar para siempre» es de administración (P-201, G-73); borra coordinación."""

    @staticmethod
    def _como_administracion():
        from app.api.deps import get_usuario_actual
        from app.main import app

        app.dependency_overrides[get_usuario_actual] = lambda: ADMINISTRACION

    def test_a_mano_queda_anotado_con_la_factura_y_quien_la_habia_borrado(
        self, db_session, cliente
    ):
        """Antes anotaba «PURGAR_PAPELERA» con un número interno y nada más."""
        g = _glosa_con_todo(db_session)
        pid = cliente.delete(f"/glosas/{g.id}", params={"motivo": "duplicada"}).json()[
            "papelera_id"
        ]
        self._como_administracion()
        assert cliente.delete(f"/papelera/{pid}").status_code == 200
        (rastro,) = _rastro(db_session, "PURGAR_PAPELERA")
        for parte in (
            "Factura HUS0000990001",
            "purgada a mano",
            "la había borrado coordinacion@ejemplo.test",
            "motivo: duplicada",
        ):
            assert parte in rastro.detalle, parte
        assert db_session.query(GlosaEliminadaRecord).count() == 0

    def test_purgar_lo_que_no_esta(self, cliente):
        self._como_administracion()
        assert cliente.delete("/papelera/12345").status_code == 404


class TestLaPurgaDeLaNoche:
    def _vieja(self, db, dias: int, factura: str):
        g = _glosa_con_todo(db, factura)
        pid = papelera.borrar_glosa(db, g, QUIEN, "limpieza")
        reg = db.get(GlosaEliminadaRecord, pid)
        reg.eliminado_en = datetime.now(timezone.utc) - timedelta(days=dias)
        db.commit()
        return pid

    def test_deja_un_renglon_por_glosa_a_nombre_del_motor(self, db_session):
        self._vieja(db_session, 45, "HUS0000990001")
        self._vieja(db_session, 31, "HUS0000990002")
        reciente = self._vieja(db_session, 5, "HUS0000990003")
        d = mantenimiento.purgar_papelera_caducada(db_session)
        assert (d["total_antes"], d["obsoletas"], d["purgadas"], d["dry_run"]) == (3, 2, 2, False)
        rastros = _rastro(db_session, "PURGAR_PAPELERA")
        assert {(x.usuario_email, x.usuario_rol) for x in rastros} == {("motor", "SISTEMA")}
        assert {x.detalle.split(" · ")[0] for x in rastros} == {
            "Factura HUS0000990001",
            "Factura HUS0000990002",
        }
        assert all(
            "pasaron 30 días" in x.detalle
            and "la había borrado coordinacion@ejemplo.test" in x.detalle
            for x in rastros
        )
        # La reciente sigue ahí, y se puede restaurar.
        assert [r.id for r in db_session.query(GlosaEliminadaRecord)] == [reciente]

    def test_el_ensayo_no_toca_ni_anota(self, db_session):
        self._vieja(db_session, 45, "HUS0000990001")
        d = mantenimiento.purgar_papelera_caducada(db_session, dry_run=True)
        assert (d["obsoletas"], d["purgadas"], d["dry_run"]) == (1, 0, True)
        assert db_session.query(GlosaEliminadaRecord).count() == 1
        assert _rastro(db_session, "PURGAR_PAPELERA") == []

    def test_sin_nada_que_purgar(self, db_session):
        d = mantenimiento.purgar_papelera_caducada(db_session)
        assert (d["total_antes"], d["obsoletas"], d["purgadas"]) == (0, 0, 0)

    def test_el_rastro_del_motor_sale_en_la_vista_de_entrada(self, db_session):
        """Es lo único que queda de quién borró la glosa: no va con los robots."""
        from app.services import registro_actividad

        self._vieja(db_session, 45, "HUS0000990001")
        mantenimiento.purgar_papelera_caducada(db_session)
        f = registro_actividad.leer(clase="cambios", factura="HUS0000990001")
        acciones = [r.accion for r in registro_actividad.consulta(db_session, f)]
        assert sorted(acciones) == ["ELIMINAR_GLOSA", "PURGAR_PAPELERA"]
