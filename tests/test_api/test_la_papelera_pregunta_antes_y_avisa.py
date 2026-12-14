"""La Papelera pregunta antes de borrar, pide la razón y avisa al restaurar.

12-11-2026 (PN-35), de la prueba y error de «Papelera». Yesid: «dale, arregle
todos y siga con el siguiente botón». Lo que se vio en la copia de prueba:

- **cualquier glosa se borraba sin freno y sin razón**: desde «Historial» la
  pregunta era «¿Enviar glosa #7913 a la papelera?», con el número interno;
- **restaurar podía dejar dos glosas de la misma factura**, sin avisar, si la
  factura se había vuelto a cargar;
- **la lista no decía por qué se borró ni dejaba buscar**, y le mandaba a la
  pantalla el nombre del paciente sin que nadie lo mostrara;
- la búsqueda por quien borró exigía el correo completo.

Ojo con «radicada»: el aviso es por la constancia de que la RESPUESTA se radicó
(`radicado_en`). El estado «RADICADA» es como nace la glosa al recibirla
(`recepcion_service`), y por él no se avisa. En la nota de la prueba se dijo
«se borraron radicadas» mirando ese estado: se corrige aquí.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import (
    ROL_AUDITOR,
    ROL_COORDINADOR,
    AuditLogRecord,
    ConciliacionRecord,
    GlosaEliminadaRecord,
    GlosaRecord,
    UsuarioRecord,
)
from app.services import papelera

CON_RAZON = {"motivo": "duplicada en el Excel"}
FACTURA = "HUS0000990001"


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )

    @event.listens_for(engine, "connect")
    def _llaves(conexion, _):
        conexion.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


QUIEN = UsuarioRecord(
    id=1, email="coordinacion@ejemplo.test", rol=ROL_COORDINADOR, activo=1, nombre="Coordinación"
)
GESTOR = UsuarioRecord(
    id=2, email="gestor@ejemplo.test", rol=ROL_AUDITOR, activo=1, nombre="Gestor Uno"
)


def _cliente_de(db, usuario):
    from app.api.deps import get_usuario_actual
    from app.main import app

    app.dependency_overrides[get_db] = lambda: iter([db]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    return TestClient(app)


@pytest.fixture
def cliente(db_session):
    from app.main import app

    try:
        yield _cliente_de(db_session, QUIEN)
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def cliente_gestor(db_session):
    from app.main import app

    try:
        yield _cliente_de(db_session, GESTOR)
    finally:
        app.dependency_overrides.clear()


def _glosa(db, factura=FACTURA, **campos) -> GlosaRecord:
    datos = dict(
        eps="ENTIDAD FICTICIA A",
        paciente="PACIENTE FICTICIO UNO",
        factura=factura,
        codigo_glosa="TA0201",
        valor_objetado=125000.0,
        estado="PENDIENTE",
    )
    datos.update(campos)
    g = GlosaRecord(**datos)
    db.add(g)
    db.commit()
    db.refresh(g)
    return g


def _rastro(db, accion: str) -> list[AuditLogRecord]:
    db.expire_all()
    return db.query(AuditLogRecord).filter(AuditLogRecord.accion == accion).all()


# ─── La razón es obligatoria ───────────────────────────────────────────────


class TestSinRazonNoSeBorra:
    @pytest.mark.parametrize("params", [{}, {"motivo": ""}, {"motivo": "   "}, {"motivo": "ab"}])
    def test_borrar_una(self, db_session, cliente, params):
        g = _glosa(db_session)
        r = cliente.delete(f"/glosas/{g.id}", params=params)
        assert r.status_code == 422
        assert r.json()["detail"] == papelera.MENSAJE_FALTA_EL_MOTIVO
        db_session.expire_all()
        assert db_session.get(GlosaRecord, g.id) is not None
        assert db_session.query(GlosaEliminadaRecord).count() == 0
        assert _rastro(db_session, "ELIMINAR_GLOSA") == []

    def test_el_mensaje_dice_que_hacer(self):
        assert "por qué se elimina" in papelera.MENSAJE_FALTA_EL_MOTIVO
        assert "3 letras" in papelera.MENSAJE_FALTA_EL_MOTIVO

    def test_con_razon_si_y_queda_limpia(self, db_session, cliente):
        g = _glosa(db_session)
        r = cliente.delete(f"/glosas/{g.id}", params={"motivo": "  duplicada   en el\tExcel "})
        assert r.status_code == 200
        reg = db_session.query(GlosaEliminadaRecord).one()
        assert reg.motivo == "duplicada en el Excel"
        (renglon,) = _rastro(db_session, "ELIMINAR_GLOSA")
        assert "motivo: duplicada en el Excel" in renglon.detalle

    def test_tres_letras_bastan(self, db_session, cliente):
        g = _glosa(db_session)
        assert cliente.delete(f"/glosas/{g.id}", params={"motivo": "dup"}).status_code == 200

    def test_en_lote_tampoco(self, db_session, cliente):
        a, b = _glosa(db_session), _glosa(db_session, "HUS0000990002")
        r = cliente.post("/glosas/bulk-mover-papelera", json={"glosa_ids": [a.id, b.id]})
        assert r.status_code == 422
        assert r.json()["detail"] == papelera.MENSAJE_FALTA_EL_MOTIVO
        assert db_session.query(GlosaRecord).count() == 2
        assert db_session.query(GlosaEliminadaRecord).count() == 0

    def test_en_lote_ya_no_se_pone_sola(self, db_session, cliente):
        """Antes, sin razón, el motor escribía «Bulk delete»."""
        g = _glosa(db_session)
        cliente.post(
            "/glosas/bulk-mover-papelera", json={"glosa_ids": [g.id], "motivo": "Excel repetido"}
        )
        assert db_session.query(GlosaEliminadaRecord).one().motivo == "Excel repetido"

    def test_el_ensayo_en_lote_no_la_pide(self, db_session, cliente):
        g = _glosa(db_session)
        r = cliente.post("/glosas/bulk-mover-papelera", json={"glosa_ids": [g.id], "dry_run": True})
        assert r.status_code == 200 and r.json()["movidas_a_papelera"] == 1
        assert db_session.get(GlosaRecord, g.id) is not None

    def test_por_cualquier_camino(self, db_session):
        """La regla está en el servicio: no depende de la ruta por la que se llegue."""
        g = _glosa(db_session)
        with pytest.raises(papelera.FaltaElMotivo):
            papelera.borrar_glosa(db_session, g, QUIEN, "")
        with pytest.raises(papelera.FaltaElMotivo):
            papelera.borrar_glosa(db_session, g, QUIEN, None)  # type: ignore[arg-type]
        assert db_session.get(GlosaRecord, g.id) is not None

    def test_la_razon_larga_se_recorta(self):
        assert len(papelera.motivo_en_limpio("x" * 900)) == 300


# ─── La pregunta antes de borrar ───────────────────────────────────────────


class TestAntesDeEliminar:
    def test_dice_cual_glosa_es(self, db_session, cliente):
        g = _glosa(db_session)
        d = cliente.get(f"/glosas/{g.id}/antes-de-eliminar").json()
        assert d["factura"] == FACTURA
        assert d["entidad"] == "ENTIDAD FICTICIA A"
        assert d["codigo_glosa"] == "TA0201"
        assert d["valor_objetado"] == 125000.0
        assert d["estado"] == "PENDIENTE"
        assert d["dias_para_restaurar"] == 30
        assert d["largo_minimo_del_motivo"] == 3
        assert d["avisos"] == []

    def test_no_manda_el_paciente(self, db_session, cliente):
        g = _glosa(db_session)
        assert "PACIENTE" not in cliente.get(f"/glosas/{g.id}/antes-de-eliminar").text

    def test_no_borra_nada(self, db_session, cliente):
        g = _glosa(db_session)
        cliente.get(f"/glosas/{g.id}/antes-de-eliminar")
        assert db_session.get(GlosaRecord, g.id) is not None
        assert db_session.query(GlosaEliminadaRecord).count() == 0

    def test_la_que_no_existe(self, cliente):
        assert cliente.get("/glosas/999999/antes-de-eliminar").status_code == 404

    def test_el_gestor_no_la_pide(self, db_session, cliente_gestor):
        """Solo coordinación y administración borran glosas."""
        g = _glosa(db_session)
        assert cliente_gestor.get(f"/glosas/{g.id}/antes-de-eliminar").status_code == 403

    def test_avisa_si_la_respuesta_ya_se_radico(self, db_session, cliente):
        # Las 2:00 a. m. del 6 en UTC son las 9:00 p. m. del 5 en Bogotá.
        g = _glosa(db_session, radicado_en=datetime(2026, 11, 6, 2, 0, tzinfo=timezone.utc))
        (aviso,) = cliente.get(f"/glosas/{g.id}/antes-de-eliminar").json()["avisos"]
        assert aviso == "La respuesta ya se radicó ante la entidad el 05/11/2026."

    def test_el_estado_radicada_no_es_que_ya_se_radico(self, db_session, cliente):
        """«RADICADA» es como nace la glosa al recibirla: no hay constancia de
        que la respuesta se haya radicado, y no se avisa."""
        g = _glosa(db_session, estado="RADICADA", workflow_state="RADICADA")
        assert cliente.get(f"/glosas/{g.id}/antes-de-eliminar").json()["avisos"] == []

    def test_avisa_si_la_entidad_ya_decidio(self, db_session, cliente):
        g = _glosa(
            db_session,
            decision_eps="LEVANTADA",
            fecha_decision_eps=datetime(2026, 11, 3, 15, 0, tzinfo=timezone.utc),
        )
        (aviso,) = cliente.get(f"/glosas/{g.id}/antes-de-eliminar").json()["avisos"]
        assert aviso == "Ya tiene la decisión de la entidad: levantada, el 03/11/2026."

    def test_la_decision_tambien_se_lee_del_estado(self, db_session, cliente):
        g = _glosa(db_session, estado="ACEPTADA")
        (aviso,) = cliente.get(f"/glosas/{g.id}/antes-de-eliminar").json()["avisos"]
        assert aviso == "Ya tiene la decisión de la entidad: aceptada."

    def test_pendiente_no_es_una_decision(self, db_session, cliente):
        g = _glosa(db_session, decision_eps="PENDIENTE")
        assert cliente.get(f"/glosas/{g.id}/antes-de-eliminar").json()["avisos"] == []

    @pytest.mark.parametrize(
        "cuantos, dice", [(1, "tiene un renglón en la mesa"), (3, "tiene 3 renglones en la mesa")]
    )
    def test_avisa_si_esta_en_conciliacion(self, db_session, cliente, cuantos, dice):
        g = _glosa(db_session)
        db_session.add_all([ConciliacionRecord(glosa_id=g.id) for _ in range(cuantos)])
        db_session.commit()
        (aviso,) = cliente.get(f"/glosas/{g.id}/antes-de-eliminar").json()["avisos"]
        assert aviso == f"Está en conciliación: {dice}."

    def test_avisa_si_tiene_nota_credito(self, db_session, cliente):
        g = _glosa(db_session, numero_nota_credito="NC-4471", valor_nota_credito=25000.0)
        (aviso,) = cliente.get(f"/glosas/{g.id}/antes-de-eliminar").json()["avisos"]
        assert aviso == "Tiene la nota crédito NC-4471 por $ 25.000."

    def test_todos_los_avisos_juntos(self, db_session, cliente):
        g = _glosa(
            db_session,
            radicado_en=datetime(2026, 11, 5, 15, 0, tzinfo=timezone.utc),
            decision_eps="RATIFICADA",
            numero_nota_credito="NC-1",
        )
        db_session.add(ConciliacionRecord(glosa_id=g.id))
        db_session.commit()
        avisos = cliente.get(f"/glosas/{g.id}/antes-de-eliminar").json()["avisos"]
        assert len(avisos) == 4
        assert avisos[0].startswith("La respuesta ya se radicó")
        assert "ratificada" in avisos[1]

    def test_es_aviso_y_no_bloqueo(self, db_session, cliente):
        """Si esas glosas no se deben dejar borrar lo decide Yesid (P-201)."""
        g = _glosa(
            db_session,
            radicado_en=datetime(2026, 11, 5, 15, 0, tzinfo=timezone.utc),
            decision_eps="LEVANTADA",
        )
        assert cliente.delete(f"/glosas/{g.id}", params=CON_RAZON).status_code == 200


# ─── Restaurar avisa si la factura ya tiene otra glosa ─────────────────────


def _borrada(db, cliente, factura=FACTURA, **campos) -> int:
    g = _glosa(db, factura, **campos)
    return cliente.delete(f"/glosas/{g.id}", params=CON_RAZON).json()["papelera_id"]


class TestRestaurarAvisaSiYaHayOtra:
    def test_no_restaura_y_dice_por_que(self, db_session, cliente):
        pid = _borrada(db_session, cliente)
        _glosa(db_session)  # la factura se volvió a cargar
        r = cliente.post(f"/papelera/{pid}/restaurar")
        assert r.status_code == 409
        assert r.json()["detail"] == (
            f"Ya hay una glosa de la factura {FACTURA} en la bandeja, con el mismo código "
            "(TA0201) y de la misma entidad. Si restaura esta, quedan 2."
        )
        db_session.expire_all()
        assert db_session.query(GlosaRecord).count() == 1
        assert db_session.get(GlosaEliminadaRecord, pid) is not None
        assert _rastro(db_session, "RESTAURAR_GLOSA") == []

    def test_si_insiste_restaura_y_queda_anotado(self, db_session, cliente):
        pid = _borrada(db_session, cliente)
        _glosa(db_session)
        r = cliente.post(f"/papelera/{pid}/restaurar", params={"aun_asi": "true"})
        assert r.status_code == 200
        assert r.json()["ya_habia"] == 1
        db_session.expire_all()
        assert db_session.query(GlosaRecord).count() == 2
        (renglon,) = _rastro(db_session, "RESTAURAR_GLOSA")
        assert "ya había 1 de esa factura con ese código" in renglon.detalle
        assert "se restauró de todos modos" in renglon.detalle

    def test_con_varias_lo_dice_en_plural(self, db_session, cliente):
        pid = _borrada(db_session, cliente)
        _glosa(db_session)
        _glosa(db_session)
        detalle = cliente.post(f"/papelera/{pid}/restaurar").json()["detail"]
        assert detalle.startswith("Ya hay 2 glosas de la factura")
        assert detalle.endswith("quedan 3.")

    def test_sin_otra_restaura_como_siempre(self, db_session, cliente):
        pid = _borrada(db_session, cliente)
        r = cliente.post(f"/papelera/{pid}/restaurar")
        assert r.status_code == 200 and r.json()["ya_habia"] == 0
        (renglon,) = _rastro(db_session, "RESTAURAR_GLOSA")
        assert "ya había" not in renglon.detalle

    @pytest.mark.parametrize(
        "otra",
        [
            {"codigo_glosa": "SO0101"},  # otro código: es otra glosa de la misma factura
            {"eps": "ENTIDAD FICTICIA B"},  # otra entidad
            {"factura": "HUS0000990002"},  # otra factura
        ],
    )
    def test_otra_glosa_distinta_no_estorba(self, db_session, cliente, otra):
        pid = _borrada(db_session, cliente)
        datos = {"factura": FACTURA, **otra}
        _glosa(db_session, datos.pop("factura"), **datos)
        assert cliente.post(f"/papelera/{pid}/restaurar").status_code == 200

    def test_la_factura_se_compara_sin_espacios_ni_mayusculas(self, db_session, cliente):
        pid = _borrada(db_session, cliente)
        _glosa(db_session, f"  {FACTURA.lower()} ")
        assert cliente.post(f"/papelera/{pid}/restaurar").status_code == 409

    @pytest.mark.parametrize("sin_factura", ["N/A", "", None])
    def test_sin_factura_no_hay_con_que_comparar(self, db_session, cliente, sin_factura):
        pid = _borrada(db_session, cliente, sin_factura)
        _glosa(db_session, sin_factura)
        assert cliente.post(f"/papelera/{pid}/restaurar").status_code == 200

    def test_el_gestor_sigue_sin_restaurar(self, db_session, cliente):
        from app.main import app

        pid = _borrada(db_session, cliente)
        app.dependency_overrides.clear()
        gestor = _cliente_de(db_session, GESTOR)  # desde aquí quien pide es el gestor
        assert (
            gestor.post(f"/papelera/{pid}/restaurar", params={"aun_asi": "true"}).status_code == 403
        )


# ─── La lista ──────────────────────────────────────────────────────────────


class TestLaLista:
    def test_trae_por_que_cuando_y_quien(self, db_session, cliente, monkeypatch):
        # La lista trae solo lo de los últimos 30 días, contados desde hoy. Con la
        # fecha fija de abajo, esta prueba empezó a fallar sola el 12-12-2026 a las
        # 18:05 (hora UTC), 30 días después, sin que nadie tocara la papelera. Por eso
        # «hoy», para la papelera, es el día siguiente al borrado.
        monkeypatch.setattr(
            papelera, "ahora_utc", lambda: datetime(2026, 11, 13, 12, 0, tzinfo=timezone.utc)
        )
        db_session.add(
            UsuarioRecord(
                email="Coordinacion@ejemplo.test",
                nombre="Coordinación Ficticia",
                rol=ROL_COORDINADOR,
                password_hash="x",
            )
        )
        db_session.commit()
        g = _glosa(db_session, estado="RESPONDIDA")
        cliente.delete(f"/glosas/{g.id}", params={"motivo": "duplicada en el Excel"})
        reg = db_session.query(GlosaEliminadaRecord).one()
        # Ayer a las 6:05:09 p. m. en UTC, que en Bogotá es la 1:05:09 p. m. del mismo día.
        # Decía el 12-11-2026, fijo, y la prueba se cayó sola el 12-12-2026: la lista solo
        # muestra lo borrado en los últimos 30 días (`DIAS_PARA_RESTAURAR`).
        ayer = datetime.now(timezone.utc) - timedelta(days=1)
        borrada = ayer.replace(hour=18, minute=5, second=9, microsecond=0)
        reg.eliminado_en = borrada
        db_session.commit()
        (fila,) = cliente.get("/papelera/").json()
        assert fila["motivo"] == "duplicada en el Excel"
        assert fila["cuando"] == f"{borrada:%d/%m/%Y} 13:05:09"  # hora de Bogotá
        assert fila["eliminado_en"].startswith(f"{borrada:%Y-%m-%d}T18:05:09")
        assert fila["eliminado_por"] == "coordinacion@ejemplo.test"
        assert fila["eliminado_por_nombre"] == "Coordinación Ficticia"
        assert fila["estado"] == "RESPONDIDA"
        assert fila["factura"] == FACTURA and fila["eps"] == "ENTIDAD FICTICIA A"
        assert fila["valor_objetado"] == 125000.0
        assert fila["ya_hay_otra"] == 0

    def test_no_manda_el_paciente(self, db_session, cliente):
        _borrada(db_session, cliente)
        r = cliente.get("/papelera/")
        assert "paciente" not in r.json()[0]
        assert "PACIENTE FICTICIO" not in r.text

    def test_dice_cuantas_hay(self, db_session, cliente):
        for n in range(3):
            _borrada(db_session, cliente, f"HUS000099000{n}")
        r = cliente.get("/papelera/")
        assert r.headers["X-Total"] == "3"
        assert r.headers["X-Tope"] == str(papelera.TOPE_DE_LA_LISTA)
        assert len(r.json()) == 3

    def test_vacia(self, cliente):
        r = cliente.get("/papelera/")
        assert r.json() == [] and r.headers["X-Total"] == "0"

    def test_dice_si_la_factura_ya_tiene_otra_glosa(self, db_session, cliente):
        _borrada(db_session, cliente)
        _borrada(db_session, cliente, "HUS0000990002")
        _glosa(db_session)
        filas = {f["factura"]: f["ya_hay_otra"] for f in cliente.get("/papelera/").json()}
        assert filas == {FACTURA: 1, "HUS0000990002": 0}

    def test_lo_que_paso_de_30_dias_no_sale(self, db_session, cliente):
        _borrada(db_session, cliente)
        _borrada(db_session, cliente, "HUS0000990002")
        vieja = db_session.query(GlosaEliminadaRecord).order_by(GlosaEliminadaRecord.id).first()
        vieja.eliminado_en = datetime.now(timezone.utc) - timedelta(days=31)
        db_session.commit()
        r = cliente.get("/papelera/")
        assert [f["factura"] for f in r.json()] == ["HUS0000990002"]
        assert r.headers["X-Total"] == "1"

    def test_los_dias_que_le_quedan(self, db_session, cliente):
        _borrada(db_session, cliente)
        reg = db_session.query(GlosaEliminadaRecord).one()
        reg.eliminado_en = datetime.now(timezone.utc) - timedelta(days=25, hours=1)
        db_session.commit()
        assert cliente.get("/papelera/").json()[0]["dias_restantes_restaurar"] == 5

    def test_el_gestor_la_mira(self, db_session, cliente):
        """31-08-2026, Yesid: «que los gestores tengan permisos para mirar»."""
        from app.main import app

        _borrada(db_session, cliente)
        app.dependency_overrides.clear()
        assert len(_cliente_de(db_session, GESTOR).get("/papelera/").json()) == 1

    def test_no_consulta_por_renglon(self, db_session, cliente):
        """Con 3 o con 40 renglones, la lista hace las mismas consultas."""
        consultas: list[str] = []
        motor = db_session.get_bind()

        def _cuenta(conn, cursor, sql, *resto):
            consultas.append(sql)

        def _medir() -> int:
            consultas.clear()
            event.listen(motor, "before_cursor_execute", _cuenta)
            try:
                papelera.listar(db_session)
            finally:
                event.remove(motor, "before_cursor_execute", _cuenta)
            return len(consultas)

        for n in range(3):
            _borrada(db_session, cliente, f"HUS00009901{n:02d}")
        con_tres = _medir()
        for n in range(3, 40):
            _borrada(db_session, cliente, f"HUS00009901{n:02d}")
        assert _medir() == con_tres


class TestBuscarEnLaLista:
    @pytest.fixture
    def tres(self, db_session, cliente):
        db_session.add(
            UsuarioRecord(
                email="coordinacion@ejemplo.test",
                nombre="Ángela Pérez",
                rol=ROL_COORDINADOR,
                password_hash="x",
            )
        )
        db_session.commit()
        a = _glosa(db_session, "HUS0000990001", eps="COMPAÑÍA FICTICIA DE SEGUROS")
        b = _glosa(db_session, "HUS0000990002", eps="ENTIDAD FICTICIA B", codigo_glosa="SO0101")
        c = _glosa(
            db_session,
            "FEHU7700",
            eps="ENTIDAD FICTICIA C",
            dictamen="<p>La compañía levantada duplicada</p>",
        )
        cliente.delete(f"/glosas/{a.id}", params={"motivo": "duplicada en el Excel"})
        cliente.delete(f"/glosas/{b.id}", params={"motivo": "se cargó a otra entidad"})
        cliente.delete(f"/glosas/{c.id}", params={"motivo": "prueba de carga"})
        return cliente

    def _facturas(self, cliente, texto) -> list[str]:
        r = cliente.get("/papelera/", params={"buscar": texto})
        assert r.status_code == 200
        assert r.headers["X-Total"] == str(len(r.json()))
        return sorted(f["factura"] for f in r.json())

    def test_por_una_parte_de_la_factura(self, tres):
        assert self._facturas(tres, "990002") == ["HUS0000990002"]
        assert self._facturas(tres, "hus0000") == ["HUS0000990001", "HUS0000990002"]
        assert self._facturas(tres, "fehu") == ["FEHU7700"]

    def test_por_la_entidad_sin_tildes_ni_mayusculas(self, tres):
        assert self._facturas(tres, "compania ficticia") == ["HUS0000990001"]
        assert self._facturas(tres, "COMPAÑÍA") == ["HUS0000990001"]

    def test_por_el_codigo(self, tres):
        assert self._facturas(tres, "so0101") == ["HUS0000990002"]

    def test_por_la_razon(self, tres):
        assert self._facturas(tres, "otra entidad") == ["HUS0000990002"]

    def test_por_quien_la_borro(self, tres):
        assert len(self._facturas(tres, "angela")) == 3
        assert len(self._facturas(tres, "coordinacion@")) == 3

    def test_no_busca_dentro_del_escrito(self, tres):
        """«levantada» está en el escrito de una; no es de lo que se busca."""
        assert self._facturas(tres, "levantada") == []

    def test_lo_que_no_esta(self, tres):
        assert self._facturas(tres, "no existe") == []

    def test_los_comodines_se_buscan_como_letras(self, tres):
        assert self._facturas(tres, "%") == []
        assert self._facturas(tres, "_") == []

    def test_sin_texto_trae_todo(self, tres):
        assert len(self._facturas(tres, "   ")) == 3


# ─── La búsqueda por quien borró (la ruta de antes) ────────────────────────


class TestBuscarPorQuienBorro:
    def test_basta_una_parte_del_correo(self, db_session, cliente):
        _borrada(db_session, cliente)
        for texto in ("coordinacion", "COORDINACION@EJEMPLO", "ejemplo.test"):
            d = cliente.get("/papelera/buscar", params={"eliminado_por": texto}).json()
            assert d["total"] == 1, texto

    def test_otro_no_sale(self, db_session, cliente):
        _borrada(db_session, cliente)
        assert (
            cliente.get("/papelera/buscar", params={"eliminado_por": "gestor"}).json()["total"] == 0
        )

    def test_el_guion_bajo_es_una_letra(self, db_session, cliente):
        _borrada(db_session, cliente)
        d = cliente.get("/papelera/buscar", params={"eliminado_por": "coordinacio_"}).json()
        assert d["total"] == 0
