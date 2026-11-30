"""La pantalla «Radicar en portales» (07-10-2026).

El libro de radicación y sus robots ya existían (V3, Pilar 1, con sus
pruebas en test_radicacion_eps.py). Faltaba la pantalla: ver lo que está
listo, mandarlo al libro y pedirle al robot que radique, primero uno de
piloto. Aquí se cuida lo que agrega la pantalla:

1. Lo que se ofrece para mandar al libro nunca es algo que ya pasó por él
   (radicar dos veces es el daño que todo este módulo existe para evitar).
2. La lista sale en dos consultas, sin traer el texto de los dictámenes.
3. De la pantalla al robot: mandar al libro y lanzar el piloto de 1.
"""

from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api import deps
from app.database import Base, get_db
from app.main import app
from app.models.db import (
    RAD_FALLIDA,
    RAD_HUMANO_REQUERIDO,
    RAD_PENDIENTE,
    RAD_RADICADA,
    GlosaRecord,
    RadicacionEpsRecord,
    TrabajoBotRecord,
)
from app.services import radicacion_eps as svc

RAIZ = Path(__file__).resolve().parents[2]
DICTAMEN = (
    "<div>ESE HUS NO ACEPTA LA GLOSA. La objeción fue notificada fuera del término "
    "legal y el expediente reposa completo en el archivo institucional. Se sostiene "
    "la defensa técnica en su integridad conforme a la normativa vigente.</div>"
)


@pytest.fixture
def motor():
    eng = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    yield eng
    eng.dispose()


@pytest.fixture
def db_session(motor):
    s = sessionmaker(bind=motor)()
    try:
        yield s
    finally:
        s.close()


def _como(db_session, rol: str):
    u = SimpleNamespace(email=f"{rol.lower()}@hus.gov.co", rol=rol, activo=1)
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[deps.get_usuario_actual] = lambda: u
    return TestClient(app)


@pytest.fixture
def limpiar():
    yield
    app.dependency_overrides.clear()


def _glosa(db, **kw):
    base = dict(
        eps="COOSALUD EPS-S",
        factura="HUS900001",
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


def _en_libro(db, glosa, estado):
    db.add(
        RadicacionEpsRecord(
            glosa_id=glosa.id,
            clave_idempotencia=f"clave-{glosa.id}-{estado}",
            eps=glosa.eps,
            portal=svc.portal_de(glosa.eps),
            estado=estado,
            intentos=0,
            actor="prueba",
        )
    )
    db.commit()


class TestLoQueSeOfrece:
    def test_solo_lo_respondido_con_dictamen_que_no_paso_por_el_libro(self, db_session):
        lista = _glosa(db_session, factura="HUS-LISTA")
        _glosa(db_session, factura="HUS-SIN-DICTAMEN", dictamen=None)
        _glosa(db_session, factura="HUS-DICTAMEN-VACIO", dictamen="   ")
        _glosa(db_session, factura="HUS-RADICADA-A-MANO", workflow_state="RADICADA")
        _glosa(db_session, factura="HUS-CUARENTENA", workflow_state="PENDIENTE_APROBACION_HUMANA")
        for estado in (RAD_PENDIENTE, RAD_RADICADA, RAD_HUMANO_REQUERIDO):
            _en_libro(db_session, _glosa(db_session, factura=f"HUS-LIBRO-{estado}"), estado)
        # Una que falló limpio (no alcanzó a enviar) sí se puede volver a ofrecer.
        fallida = _glosa(db_session, factura="HUS-FALLIDA")
        _en_libro(db_session, fallida, RAD_FALLIDA)

        d = svc.listas_para_radicar(db_session)
        facturas = sorted(g["factura"] for g in d["glosas"])
        assert facturas == ["HUS-FALLIDA", "HUS-LISTA"]
        assert d["total"] == 2 and d["por_portal"] == {"COOSALUD": 2}
        primera = next(g for g in d["glosas"] if g["glosa_id"] == lista.id)
        assert primera["automatizable"] is True and primera["valor_objetado"] == 180000.0

    def test_cada_una_dice_su_portal_y_si_hay_robot(self, db_session):
        _glosa(db_session, factura="F1", eps="COOSALUD EPS-S")
        _glosa(db_session, factura="F2", eps="DISPENSARIO MEDICO")
        _glosa(db_session, factura="F3", eps="NUEVA EPS")
        d = svc.listas_para_radicar(db_session)
        por = {g["factura"]: (g["portal"], g["automatizable"]) for g in d["glosas"]}
        assert por == {"F1": ("COOSALUD", True), "F2": ("SIMED", True), "F3": ("NUEVA_EPS", False)}
        assert d["bots"]["COOSALUD"] == "coosalud-radicar"
        # 27-11-2026 (G-59): FOMAG tiene su robot, que escribe la respuesta en Horus.
        assert d["bots"]["FOMAG"] == "fomag-radicar"
        solo_simed = svc.listas_para_radicar(db_session, portal="simed")
        assert [g["factura"] for g in solo_simed["glosas"]] == ["F2"]
        assert solo_simed["total"] == 3  # el conteo por portal sigue completo

    def _consultas(self, motor, db_session) -> tuple[dict, list[str]]:
        sentencias: list[str] = []

        def anotar(conn, cursor, sql, *a):
            sentencias.append(sql)

        event.listen(motor, "before_cursor_execute", anotar)
        try:
            d = svc.listas_para_radicar(db_session)
        finally:
            event.remove(motor, "before_cursor_execute", anotar)
        return d, [s for s in sentencias if s.lstrip().upper().startswith("SELECT")]

    def test_pocas_consultas_y_sin_traer_el_dictamen(self, motor, db_session):
        """Tres consultas fijas (el libro, el conteo y las glosas), sean 3 o 30
        glosas: sin una consulta por fila, y sin traer el texto del dictamen."""
        for i in range(3):
            _glosa(db_session, factura=f"HUS{i:04d}")
        _, con_tres = self._consultas(motor, db_session)
        for i in range(3, 30):
            _glosa(db_session, factura=f"HUS{i:04d}")
        d, con_treinta = self._consultas(motor, db_session)
        assert len(d["glosas"]) == 30
        assert len(con_treinta) == len(con_tres) <= 3, con_treinta
        consulta_glosas = next(s for s in con_treinta if "workflow_state" in s and "LIMIT" in s)
        columnas = consulta_glosas.split("FROM")[0]
        # El texto del dictamen solo se usa para filtrar en la base, no viaja.
        assert "dictamen," not in columnas and "historial.dictamen " not in columnas

    def test_una_lista_vacia_dice_por_que(self, db_session):
        """07-10-2026: la pantalla decía «todo lo RESPONDIDA ya pasó por el
        libro» sin saberlo. Ahora el servidor manda el conteo."""
        vacio = svc.listas_para_radicar(db_session)["resumen"]
        assert vacio == {"respondidas": 0, "sin_dictamen": 0, "ya_en_libro": 0}
        _en_libro(db_session, _glosa(db_session, factura="EN-LIBRO"), RAD_PENDIENTE)
        _glosa(db_session, factura="SIN-DICTAMEN", dictamen=None)
        _glosa(db_session, factura="RADICADA", workflow_state="RADICADA")  # no cuenta
        resumen = svc.listas_para_radicar(db_session)["resumen"]
        assert resumen == {"respondidas": 2, "sin_dictamen": 1, "ya_en_libro": 1}


class TestDeLaPantallaAlRobot:
    def test_el_gestor_ve_y_manda_al_libro_solo_lo_suyo(self, db_session, limpiar):
        """20-11-2026 (PN-65). Antes: el gestor veía TODO lo listo del hospital y
        no podía mandarlo al libro. Yesid pidió lo contrario: que cada gestor vea
        solo las facturas que le asignaron y que pueda «enviar las respuestas al
        proceso de radicación». La de otro no la ve, y si la pide igual, se la
        rechazan con el motivo."""
        from app.services.asignacion_de_facturas import NO_ES_SUYA

        suya = _glosa(db_session, auditor_email="auditor@hus.gov.co")
        ajena = _glosa(db_session, factura="HUS777002", auditor_email="otro@hus.gov.co")
        c = _como(db_session, "AUDITOR")
        r = c.get("/radicacion/listas")
        assert r.status_code == 200
        assert [x["glosa_id"] for x in r.json()["glosas"]] == [suya.id]
        d = c.post("/radicacion/encolar", json={"glosa_ids": [suya.id, ajena.id]}).json()
        assert d["encoladas"] == 1
        assert d["rechazadas"] == [{"glosa_id": ajena.id, "motivo": NO_ES_SUYA}]

    def test_un_dictamen_que_no_pasa_los_escudos_vuelve_con_su_motivo(self, db_session, limpiar):
        g = _glosa(db_session, dictamen="<div>No acepta.</div>")
        coord = _como(db_session, "COORDINADOR")
        d = coord.post("/radicacion/encolar", json={"glosa_ids": [g.id]}).json()
        assert d["encoladas"] == 0
        assert d["rechazadas"][0]["glosa_id"] == g.id and d["rechazadas"][0]["motivo"]
        # Sigue en la lista: no se perdió, espera a que la arreglen.
        assert [x["glosa_id"] for x in coord.get("/radicacion/listas").json()["glosas"]] == [g.id]

    def test_mandar_al_libro_y_lanzar_el_piloto_de_uno(self, db_session, limpiar):
        g = _glosa(db_session)
        coord = _como(db_session, "COORDINADOR")
        r = coord.post("/radicacion/encolar", json={"glosa_ids": [g.id]})
        assert r.status_code == 200 and r.json()["encoladas"] == 1
        # Ya no se ofrece: está en el libro.
        assert coord.get("/radicacion/listas").json()["glosas"] == []
        # «▶ Radicar 1 de piloto» = el bot de COOSALUD con limite 1.
        r2 = coord.post("/bots/coosalud-radicar/ejecutar", json={"parametros": {"limite": "1"}})
        assert r2.status_code == 200 and r2.json()["encolado"] is True
        trabajo = db_session.query(TrabajoBotRecord).one()
        assert trabajo.bot_id == "coosalud-radicar"
        from app.services import bots_hus

        argumentos = bots_hus.armar_argumentos(
            bots_hus.obtener("coosalud-radicar"), {"limite": "1"}
        )
        assert argumentos == ["--limite", "1"]  # sin --piloto-ok: radica UNA sola

    def test_el_masivo_lleva_la_confirmacion_del_piloto(self):
        from app.services import bots_hus

        argumentos = bots_hus.armar_argumentos(
            bots_hus.obtener("simed-radicar"), {"limite": "20", "piloto_ok": "1"}
        )
        assert argumentos == ["--limite", "20", "--piloto-ok"]


class TestPantalla:
    HTML = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")

    def test_el_apartado_esta_en_el_menu_y_lo_ve_el_gestor(self):
        assert 'id="p-radicar"' in self.HTML
        assert "sidebarTab(this,'radicar')" in self.HTML
        permitidas = re.search(r"var AUDITOR_TABS_PERMITIDAS = \{(.*?)\n\};", self.HTML, re.S)
        assert permitidas and "'radicar': true" in permitidas.group(1)
        assert "if(id==='radicar'){ radicarCargar(); radYCargar(); }" in self.HTML

    def test_la_lista_vacia_no_afirma_lo_que_no_sabe(self):
        assert "todo lo RESPONDIDA ya pasó por el libro" not in self.HTML
        assert "Hoy ninguna glosa está en estado RESPONDIDA" in self.HTML

    def test_las_fechas_del_libro_llevan_su_zona(self, db_session, limpiar):
        """Sin la zona, el navegador las tomaba como hora de Colombia: 5 horas
        corridas."""
        g = _glosa(db_session, auditor_email="auditor@hus.gov.co")  # la suya (PN-65)
        _en_libro(db_session, g, RAD_RADICADA)
        filas = _como(db_session, "AUDITOR").get("/radicacion/cola").json()["filas"]
        assert filas[0]["creado_en"].endswith("+00:00")

    def test_advierte_el_doble_radicado_antes_de_mandar(self):
        assert "radicar dos veces le hace daño al hospital" in self.HTML
        for fn in ("radicarCargar", "radicarLanzar", "radicarMandarAlLibro", "radicarPintarListas"):
            assert f"function {fn}(" in self.HTML, f"falta {fn}"
        # Nada viene marcado de entrada: cada glosa la marca una persona.
        assert 'class="rad-sel" value=' in self.HTML and 'rad-sel" checked' not in self.HTML

    def test_los_portales_del_robot_son_los_del_libro(self):
        for portal, bot in svc.BOT_DEL_PORTAL.items():
            assert portal in svc.PORTALES_AUTOMATIZABLES
            assert f"{{id: '{portal}'," in self.HTML
            from app.services import bots_hus

            assert bots_hus.obtener(bot) is not None
