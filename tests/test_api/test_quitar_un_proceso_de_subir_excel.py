"""«Subir Excel»: coordinación puede quitar un proceso de la lista (17-11-2026).

Yesid, con la lista «Procesos anteriores» y el mismo libro del 17-11 subido
cuatro veces: «quiero aca colocar la opcion de poder quitar lo que se ha subido
y que los gestores no puedan ver esta opcion porque como se ve un gestor subio
tres veces la misma informacion».

Lo que cuidan estas pruebas:
- quitar es de coordinación y administración; el gestor no puede, ni por la
  pantalla ni llamando la ruta, y tampoco ve los quitados;
- quitar NO borra: el proceso, su resultado y su historial siguen guardados, y
  se puede devolver; las glosas y el buzón no se tocan;
- el libro que ya se había subido lo dice (la causa de las tres subidas: nada
  le avisaba al gestor).
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

import pytest
from sqlalchemy import create_engine, inspect, text

from app.models.db import (
    AuditLogRecord,
    Base,
    EnvioFacturaRecord,
    ProcesoEntradaRecord,
    SugerenciaRecord,
)
from app.services import envios_factura, procesos_entrada
from tests.test_api.test_entrada_unica_api import (  # noqa: F401 — `base` y `como` son fixtures
    CONSULTA,
    COORD,
    GESTOR,
    _libro_de_prueba,
    _subir,
    _usuario,
    base,
    como,
)

ADMIN = _usuario("SUPER_ADMIN", "admin@hus.test")


def _tres_veces_el_mismo_libro(como):  # noqa: F811
    """Coordinación sube tres veces los mismos bytes, como en la pantalla del 17-11.
    Desde el 20-11-2026 (PN-63) el gestor ya no sube el libro."""
    libro = _libro_de_prueba()
    c = como(COORD)
    return [_subir(c, libro).json()["id"] for _ in range(3)]


def _lista(c, **params):
    return c.get("/entrada-unica/procesos", params=params).json()


class TestElGestorNoQuitaNiVeLaOpcion:
    """Desde el 20-11-2026 (PN-63) el gestor no tiene «Subir Excel»: ni la lista de
    procesos le responde."""

    def test_la_lista_no_le_responde(self, como):  # noqa: F811
        from app.api.deps import NO_ES_DEL_GESTOR

        _tres_veces_el_mismo_libro(como)
        r = como(GESTOR).get("/entrada-unica/procesos")
        assert r.status_code == 403 and r.json()["detail"] == NO_ES_DEL_GESTOR

    @pytest.mark.parametrize("quien", [GESTOR, CONSULTA], ids=["gestor", "consulta"])
    def test_la_ruta_no_lo_deja(self, como, base, quien):  # noqa: F811
        ids = _tres_veces_el_mismo_libro(como)
        c = como(quien)
        assert c.post(f"/entrada-unica/procesos/{ids[0]}/quitar", json={}).status_code == 403
        assert c.post(f"/entrada-unica/procesos/{ids[0]}/devolver").status_code == 403
        assert c.get("/entrada-unica/procesos", params={"quitados": True}).status_code == 403
        assert base.get(ProcesoEntradaRecord, ids[0]).quitado_en is None

    def test_tampoco_el_detalle(self, como, base):  # noqa: F811
        """Antes veía su proceso y no lo podía quitar; ahora no lo ve (PN-63)."""
        ids = _tres_veces_el_mismo_libro(como)
        c = como(GESTOR)
        assert c.get(f"/entrada-unica/procesos/{ids[0]}").status_code == 403
        assert c.post(f"/entrada-unica/procesos/{ids[0]}/quitar", json={}).status_code == 403

    def test_el_servicio_tampoco_aunque_alguien_se_salte_la_ruta(self, como, base):  # noqa: F811
        ids = _tres_veces_el_mismo_libro(como)
        p = base.get(ProcesoEntradaRecord, ids[0])
        with pytest.raises(procesos_entrada.NoSePuede, match="Solo coordinación"):
            procesos_entrada.quitar(base, p, GESTOR, "porque sí")
        assert p.quitado_en is None


class TestCoordinacionQuita:
    @pytest.mark.parametrize("quien", [COORD, ADMIN], ids=["coordinacion", "administracion"])
    def test_el_proceso_sale_de_la_lista_de_todos(self, como, quien):  # noqa: F811
        ids = _tres_veces_el_mismo_libro(como)
        c = como(quien)
        antes = _lista(c)
        assert antes["puede_quitar"] is True and antes["quitados"] == 0
        for pid in ids[1:]:
            r = c.post(
                f"/entrada-unica/procesos/{pid}/quitar", json={"motivo": "Se subió repetido"}
            )
            assert r.status_code == 200, r.text
        assert r.json()["quitados"] == 2
        assert [p["id"] for p in _lista(c)["procesos"]] == [ids[0]]
        # Y el otro rol de coordinación también deja de verlos.
        otro = como(ADMIN if quien is COORD else COORD)
        assert [p["id"] for p in _lista(otro)["procesos"]] == [ids[0]]

    def test_queda_quien_cuando_y_por_que(self, como, base):  # noqa: F811
        ids = _tres_veces_el_mismo_libro(como)
        c = como(COORD)
        c.post(
            f"/entrada-unica/procesos/{ids[2]}/quitar", json={"motivo": "  Se subió   repetido "}
        )
        quitados = _lista(c, quitados=True)["procesos"]
        assert [p["id"] for p in quitados] == [ids[2]]
        q = quitados[0]
        assert q["quitado_por"] == COORD.nombre and q["quitado_motivo"] == "Se subió repetido"
        cuando = datetime.fromisoformat(q["quitado_en"])
        assert cuando.tzinfo is not None, "la hora llega con su zona (10-11-2026)"
        assert abs((datetime.now(timezone.utc) - cuando).total_seconds()) < 120
        # Y en el historial del proceso, que es el registro de Auditoría del motor.
        evento = (
            base.query(AuditLogRecord)
            .filter_by(tabla=procesos_entrada.TABLA, registro_id=ids[2], accion="QUITADO")
            .one()
        )
        assert evento.usuario_email == COORD.email and evento.usuario_rol == "COORDINADOR"
        assert "Motivo: Se subió repetido" in evento.detalle

    def test_el_motivo_es_opcional(self, como, base):  # noqa: F811
        ids = _tres_veces_el_mismo_libro(como)
        c = como(COORD)
        assert c.post(f"/entrada-unica/procesos/{ids[0]}/quitar", json={}).status_code == 200
        assert base.get(ProcesoEntradaRecord, ids[0]).quitado_motivo is None
        evento = base.query(AuditLogRecord).filter_by(registro_id=ids[0], accion="QUITADO").one()
        assert "Sin motivo escrito" in evento.detalle
        largo = c.post(f"/entrada-unica/procesos/{ids[1]}/quitar", json={"motivo": "x" * 301})
        assert largo.status_code == 422

    def test_no_se_quita_dos_veces_ni_uno_que_no_existe(self, como):  # noqa: F811
        ids = _tres_veces_el_mismo_libro(como)
        c = como(COORD)
        c.post(f"/entrada-unica/procesos/{ids[0]}/quitar", json={})
        otra = c.post(f"/entrada-unica/procesos/{ids[0]}/quitar", json={})
        assert otra.status_code == 409 and "ya estaba quitado" in otra.json()["detail"]
        assert c.post("/entrada-unica/procesos/999999/quitar", json={}).status_code == 404


class TestQuitarNoBorraNada:
    def test_el_proceso_su_resultado_y_su_historial_siguen(self, como, base):  # noqa: F811
        ids = _tres_veces_el_mismo_libro(como)
        c = como(COORD)
        antes = c.get(f"/entrada-unica/procesos/{ids[1]}").json()
        c.post(f"/entrada-unica/procesos/{ids[1]}/quitar", json={"motivo": "repetido"})
        despues = c.get(f"/entrada-unica/procesos/{ids[1]}").json()
        assert despues["estado"] == "TERMINADO" and despues["quitado_en"]
        assert despues["resultado"]["resumen"] == antes["resultado"]["resumen"]
        acciones = [e["accion"] for e in despues["historial"]]
        assert acciones[: len(antes["historial"])] == [e["accion"] for e in antes["historial"]]
        assert acciones[-1] == "QUITADO"
        # El reporte en Excel de un proceso quitado se sigue pudiendo bajar.
        assert c.get(f"/entrada-unica/procesos/{ids[1]}/reporte").status_code == 200

    def test_el_buzon_y_los_demas_procesos_no_se_tocan(self, como, base):  # noqa: F811
        ids = _tres_veces_el_mismo_libro(como)
        incidencias = [(s.id, s.estado, s.ocurrencias) for s in base.query(SugerenciaRecord).all()]
        assert incidencias
        c = como(COORD)
        for pid in ids[1:]:
            c.post(f"/entrada-unica/procesos/{pid}/quitar", json={})
        base.expire_all()
        assert [
            (s.id, s.estado, s.ocurrencias) for s in base.query(SugerenciaRecord).all()
        ] == incidencias
        assert base.query(ProcesoEntradaRecord).count() == 3
        queda = base.get(ProcesoEntradaRecord, ids[0])
        assert queda.quitado_en is None and queda.estado == "TERMINADO"


class TestDevolver:
    def test_vuelve_a_la_lista_y_queda_anotado(self, como, base):  # noqa: F811
        ids = _tres_veces_el_mismo_libro(como)
        c = como(COORD)
        c.post(f"/entrada-unica/procesos/{ids[2]}/quitar", json={"motivo": "repetido"})
        r = c.post(f"/entrada-unica/procesos/{ids[2]}/devolver")
        assert r.status_code == 200 and r.json()["quitados"] == 0
        assert sorted(p["id"] for p in _lista(c)["procesos"]) == sorted(ids)
        assert _lista(c, quitados=True)["procesos"] == []
        p = base.get(ProcesoEntradaRecord, ids[2])
        base.refresh(p)
        assert (p.quitado_en, p.quitado_por, p.quitado_motivo) == (None, None, None)
        acciones = [
            e.accion
            for e in base.query(AuditLogRecord)
            .filter_by(tabla=procesos_entrada.TABLA, registro_id=ids[2])
            .order_by(AuditLogRecord.id)
        ]
        assert acciones[-2:] == ["QUITADO", "DEVUELTO"], "el rastro de las dos cosas queda"

    def test_no_se_devuelve_lo_que_no_esta_quitado(self, como):  # noqa: F811
        ids = _tres_veces_el_mismo_libro(como)
        r = como(COORD).post(f"/entrada-unica/procesos/{ids[0]}/devolver")
        assert r.status_code == 409 and "no está quitado" in r.json()["detail"]


class TestLoQueNoSeQuita:
    def test_el_que_todavia_esta_revisando_el_libro(self, como, base):  # noqa: F811
        ids = _tres_veces_el_mismo_libro(como)
        p = base.get(ProcesoEntradaRecord, ids[0])
        p.estado = procesos_entrada.EN_CURSO
        p.creado_en = datetime.now(timezone.utc)
        base.commit()
        r = como(COORD).post(f"/entrada-unica/procesos/{ids[0]}/quitar", json={})
        assert r.status_code == 409 and "todavía está revisando el libro" in r.json()["detail"]
        base.refresh(p)
        assert p.quitado_en is None

    def test_el_que_tiene_un_robot_trabajando(self, como, base, monkeypatch):  # noqa: F811
        ids = _tres_veces_el_mismo_libro(como)
        base.add(
            EnvioFacturaRecord(
                entidad="MUTUAL SER EPS",
                factura="HUS0000000001",
                estado="EN_REVISION",
                en_curso=1,
                proceso_id=ids[0],
                trabajo_id=77,
            )
        )
        base.commit()
        monkeypatch.setattr(envios_factura, "trabajos_abiertos", lambda db, lista: {77: "llenando"})
        c = como(COORD)
        r = c.post(f"/entrada-unica/procesos/{ids[0]}/quitar", json={})
        assert r.status_code == 409 and "robot está trabajando" in r.json()["detail"]
        # Cuando el robot termina, sí se puede.
        monkeypatch.setattr(envios_factura, "trabajos_abiertos", lambda db, lista: {})
        assert c.post(f"/entrada-unica/procesos/{ids[0]}/quitar", json={}).status_code == 200


class TestElLibroRepetidoLoDice:
    """La causa de las tres subidas: nada le decía al gestor que el libro ya estaba."""

    def test_el_resultado_y_la_lista_dicen_de_cual_es_copia(self, como, base):  # noqa: F811
        ids = _tres_veces_el_mismo_libro(como)
        c = como(COORD)
        primero = base.get(ProcesoEntradaRecord, ids[0])
        assert c.get(f"/entrada-unica/procesos/{ids[0]}").json()["mismo_libro_que"] is None
        for pid in ids[1:]:
            m = c.get(f"/entrada-unica/procesos/{pid}").json()["mismo_libro_que"]
            assert m["codigo"] == primero.codigo and m["id"] == ids[0]
            assert m["usuario_nombre"] == COORD.nombre and m["creado_en"]
        por_id = {p["id"]: p["mismo_libro_que"] for p in _lista(c)["procesos"]}
        assert por_id[ids[0]] is None
        assert por_id[ids[1]]["codigo"] == por_id[ids[2]]["codigo"] == primero.codigo

    def test_otro_libro_no_es_repetido(self, como):  # noqa: F811
        from tests.test_services.test_entrada_unica import _fila_inicial, _libro

        c = como(COORD)
        _subir(c, _libro_de_prueba())
        otro = _libro(inicial=[_fila_inicial("HUS0000000009", 109, 7000, datetime(2030, 1, 31))])
        pid = _subir(c, otro).json()["id"]
        assert c.get(f"/entrada-unica/procesos/{pid}").json()["mismo_libro_que"] is None

    def test_al_quitar_el_primero_el_que_queda_ya_no_es_copia(self, como):  # noqa: F811
        ids = _tres_veces_el_mismo_libro(como)
        c = como(COORD)
        c.post(f"/entrada-unica/procesos/{ids[0]}/quitar", json={})
        c.post(f"/entrada-unica/procesos/{ids[1]}/quitar", json={})
        (queda,) = _lista(c)["procesos"]
        assert queda["id"] == ids[2] and queda["mismo_libro_que"] is None


class TestLaBaseQueYaExisteEnElPc:
    """`create_all()` no le agrega columnas a una tabla que ya existe (incidente del
    23-09-2026). Las tres columnas nuevas van en la lista de `app/main.py`."""

    COLUMNAS = {
        "quitado_en": "TIMESTAMP WITH TIME ZONE",
        "quitado_por": "VARCHAR(200)",
        "quitado_motivo": "VARCHAR(300)",
    }

    def _de_la_lista_del_arranque(self) -> dict[str, str]:
        fuente = (Path(__file__).resolve().parents[2] / "app" / "main.py").read_text("utf-8")
        return dict(re.findall(r'\("procesos_entrada", "(\w+)", "([^"]+)"\)', fuente))

    def test_las_tres_estan_en_la_lista_del_arranque(self):
        assert self._de_la_lista_del_arranque() == self.COLUMNAS
        del_modelo = {c.name for c in ProcesoEntradaRecord.__table__.columns}
        assert set(self.COLUMNAS) <= del_modelo

    def test_con_esa_lista_una_base_vieja_queda_al_dia(self):
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine, tables=[ProcesoEntradaRecord.__table__])
        with engine.begin() as con:
            for columna in self.COLUMNAS:
                con.execute(text(f"ALTER TABLE procesos_entrada DROP COLUMN {columna}"))
            con.execute(
                text(
                    "INSERT INTO procesos_entrada (codigo, usuario_email, archivo_nombre, "
                    "archivo_sha256, estado) VALUES ('PRC-VIEJO', 'g@hus.test', 'a.xlsx', 'abc', "
                    "'TERMINADO')"
                )
            )
            # Lo mismo que hace el arranque con cada renglón de la lista.
            for columna, tipo in self._de_la_lista_del_arranque().items():
                tipo = tipo.replace("TIMESTAMP WITH TIME ZONE", "TIMESTAMP")
                con.execute(text(f"ALTER TABLE procesos_entrada ADD COLUMN {columna} {tipo}"))
        assert set(self.COLUMNAS) <= {
            c["name"] for c in inspect(engine).get_columns("procesos_entrada")
        }
        with engine.connect() as con:
            fila = con.execute(text("SELECT codigo, quitado_en FROM procesos_entrada")).one()
        assert tuple(fila) == ("PRC-VIEJO", None), "el proceso viejo sigue en la lista"


class TestElQuitadoNoLanzaElRobot:
    """Ni desde una pestaña que quedó abierta. Sin esto, «no se quita el proceso con
    un robot trabajando» se saltaba al revés: quitar primero y lanzar el robot
    después. El libro de prueba trae dos facturas de MUTUAL, que tiene robot."""

    F1 = "HUS0000000001"
    TEXTOS = r"D:\USUARIO CARTERA\Documents\RESPUESTAS MUTUAL SER.xlsx"

    def _trabajos(self, base):  # noqa: F811
        from app.models.db import TrabajoBotRecord

        return base.query(TrabajoBotRecord).count()

    def test_ni_la_revision_previa_ni_el_envio(self, como, base):  # noqa: F811
        ids = _tres_veces_el_mismo_libro(como)
        assert (
            como(COORD).post(f"/entrada-unica/procesos/{ids[1]}/quitar", json={}).status_code == 200
        )
        c = como(COORD)
        r = c.post(
            f"/entrada-unica/procesos/{ids[1]}/revision-previa", json={"facturas": [self.F1]}
        )
        assert r.status_code == 422, r.text
        assert "se quitó de la lista" in r.json()["detail"]
        assert "no se lanza el robot" in r.json()["detail"]
        r = c.post(
            f"/entrada-unica/procesos/{ids[1]}/enviar",
            json={"factura": self.F1, "autorizo": True, "excel": self.TEXTOS},
        )
        assert r.status_code == 422 and "se quitó de la lista" in r.json()["detail"]
        assert self._trabajos(base) == 0, "nada quedó en la cola del robot"
        assert base.query(EnvioFacturaRecord).count() == 0

    def test_desde_el_que_sigue_en_la_lista_si(self, como, base):  # noqa: F811
        ids = _tres_veces_el_mismo_libro(como)
        como(COORD).post(f"/entrada-unica/procesos/{ids[1]}/quitar", json={})
        r = como(COORD).post(
            f"/entrada-unica/procesos/{ids[0]}/revision-previa", json={"facturas": [self.F1]}
        )
        assert r.status_code == 202, r.text
        assert self._trabajos(base) == 1

    def test_devuelto_vuelve_a_poder(self, como, base):  # noqa: F811
        ids = _tres_veces_el_mismo_libro(como)
        c = como(COORD)
        c.post(f"/entrada-unica/procesos/{ids[1]}/quitar", json={})
        c.post(f"/entrada-unica/procesos/{ids[1]}/devolver")
        r = como(COORD).post(
            f"/entrada-unica/procesos/{ids[1]}/revision-previa", json={"facturas": [self.F1]}
        )
        assert r.status_code == 202, r.text

    def test_el_estado_de_las_facturas_se_sigue_viendo(self, como):  # noqa: F811
        """Quitar no esconde cómo va cada factura en el portal: va por factura."""
        ids = _tres_veces_el_mismo_libro(como)
        como(COORD).post(f"/entrada-unica/procesos/{ids[1]}/quitar", json={})
        r = como(COORD).get(f"/entrada-unica/procesos/{ids[1]}/envios")
        assert r.status_code == 200
        assert [e["bot"] for e in r.json()["entidades"]] == ["mutual-responder"]
