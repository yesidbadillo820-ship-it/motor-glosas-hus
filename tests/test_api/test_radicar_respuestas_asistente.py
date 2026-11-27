"""«Radicar respuestas a glosas» como asistente por tareas (20-11-2026, PN-66).

Yesid: «Quiero una interfaz orientada a tareas», y que el estado del robot sea
real (disponible, ejecutando, esperando, desconectado, tareas pendientes, error
de ejecución, última ejecución) y en palabras, con lo técnico aparte. Pidió este
texto para cuando no hay servicio: «El servicio de radicación automática no está
disponible en este momento. Las respuestas que envíe a la cola permanecerán
pendientes hasta que el servicio se encuentre disponible. No es necesario volver a
cargar sus archivos.»

Lo que se cuida aquí:
- Prueba A (gestor): ve solo lo suyo, sus conteos y nada técnico;
- Prueba B (coordinación): ve todo y el detalle técnico aparte;
- Prueba E (robot y cola): los estados salen de la cola y del latido de verdad;
  sin conexión nada se pierde; reintentar no radica dos veces; queda el rastro;
- y que la pantalla esté conectada a esas mismas rutas (no es un botón suelto).
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pytest

from app.core.config import get_settings
from app.models.db import (
    RAD_EN_PORTAL_SIN_CONFIRMAR,
    RAD_FALLIDA,
    RAD_HUMANO_REQUERIDO,
    RAD_PENDIENTE,
    RAD_RADICADA,
    RAD_VERIFICAR_MANUAL,
    AgentePCRecord,
    AuditLogRecord,
    GlosaRecord,
    RadicacionEpsRecord,
    TrabajoBotRecord,
)
from app.services import radicacion_asistente as asistente
from app.services import radicacion_eps as svc
from tests.test_api import test_el_gestor_ve_solo_sus_facturas as _base
from tests.test_api.test_el_gestor_ve_solo_sus_facturas import ANA, BETO, CONSULTA, COORD, _glosa

# Los mismos usuarios, la misma base y las mismas glosas de la prueba de la
# asignación (PN-65). Se toman por asignación y no con «import», para que ruff no
# confunda cada prueba que los recibe con un nombre repetido.
db = _base.db
como = _base.como
glosas = _base.glosas

RAIZ = Path(__file__).resolve().parents[2]
TOKEN = "llave-de-prueba-del-asistente"


@pytest.fixture
def con_llave(monkeypatch):
    monkeypatch.setattr(get_settings(), "agente_lotes_token", TOKEN, raising=False)


@pytest.fixture
def pc_conectado(db, con_llave):
    db.add(
        AgentePCRecord(equipo="PC-CARTERA", version="x", ultima_consulta=datetime.now(timezone.utc))
    )
    db.commit()


def _asistente(como, correo):
    r = como(correo).get("/radicacion/asistente")
    assert r.status_code == 200, r.text
    return r.json()


def _robot(d, portal="COOSALUD"):
    return next(r for r in d["robots"] if r["portal"] == portal)


# ── A y B: quién ve qué ─────────────────────────────────────────────────


class TestQuienVeQue:
    def test_el_gestor_ve_lo_suyo_y_nada_tecnico(self, como, db, glosas):
        svc.encolar(db, [glosas["beto"].id])  # lo de Beto en la cola
        d = _asistente(como, ANA)
        assert d["quien"] == {"rol": "AUDITOR", "solo_lo_suyo": True, "ve_lo_tecnico": False}
        assert sorted(g["glosa_id"] for g in d["tareas"]["enviar"]) == sorted(
            [glosas["ana"].id, glosas["ana_nombre"].id]
        )
        assert d["resumen"]["listas_para_enviar"] == 2 and d["resumen"]["en_cola"] == 0
        assert d["tecnico"] is None
        texto = json.dumps(d, ensure_ascii=False)
        for tecnico in ("AGENTE_BOTS", "C:\\\\", ".cmd", "AGENTE_LOTES_TOKEN", "HUS0000200001"):
            assert tecnico not in texto, tecnico

    def test_coordinacion_ve_todo_y_lo_tecnico_aparte(self, como, db, glosas):
        d = _asistente(como, COORD)
        assert d["quien"]["solo_lo_suyo"] is False and d["quien"]["ve_lo_tecnico"] is True
        assert d["resumen"]["listas_para_enviar"] == len(glosas)
        assert "AGENTE_BOTS.cmd" in d["tecnico"]["como_encenderlo"]

    def test_consulta_no_tiene_el_asistente(self, como, glosas):
        assert como(CONSULTA).get("/radicacion/asistente").status_code == 403

    def test_cada_tarea_en_su_lugar(self, como, db, glosas):
        svc.encolar(db, [glosas["ana"].id])
        fila = db.query(RadicacionEpsRecord).one()
        for estado, tarea in (
            (RAD_VERIFICAR_MANUAL, "revisar_en_portal"),
            (RAD_EN_PORTAL_SIN_CONFIRMAR, "revisar_en_portal"),
            (RAD_FALLIDA, "corregir"),
            (RAD_HUMANO_REQUERIDO, "radicar_a_mano"),
            (RAD_PENDIENTE, "en_cola"),
        ):
            fila.estado = estado
            db.commit()
            d = _asistente(como, ANA)
            assert [x["id"] for x in d["tareas"][tarea]] == [fila.id], estado
            assert d["tareas"][tarea][0]["factura"] == "HUS0000100001"
            # La que falló tiene su tarea: no sale también en «listas para enviar».
            enviar = [g["glosa_id"] for g in d["tareas"]["enviar"]]
            assert (glosas["ana"].id in enviar) is False, estado
            assert d["resumen"]["listas_para_enviar"] == len(enviar) == 1, estado


# ── E: el robot y la cola ───────────────────────────────────────────────


class TestElEstadoDelRobot:
    def test_sin_pc_dice_el_texto_de_yesid(self, como, glosas, con_llave):
        d = _asistente(como, ANA)
        assert d["servicio"]["estado"] == "DESCONECTADO"
        assert d["servicio"]["mensaje"] == asistente.SERVICIO_NO_DISPONIBLE
        # El texto largo va una vez, arriba; cada robot lo dice corto.
        assert _robot(d)["estado"] == "DESCONECTADO" and _robot(d)["mensaje"] == "Sin conexión."

    def test_sin_llave_tampoco_hay_servicio(self, como, db, glosas, monkeypatch):
        monkeypatch.setattr(get_settings(), "agente_lotes_token", "", raising=False)
        db.add(AgentePCRecord(equipo="PC-1", ultima_consulta=datetime.now(timezone.utc)))
        db.commit()
        assert _asistente(como, ANA)["servicio"]["estado"] == "DESCONECTADO"

    def test_con_pc_conectado_esta_disponible(self, como, glosas, pc_conectado):
        d = _asistente(como, ANA)
        assert d["servicio"]["estado"] == "DISPONIBLE"
        assert _robot(d)["estado"] == "DISPONIBLE" and _robot(d)["ultima_ejecucion"] is None

    def test_ejecutando_dice_si_es_lo_suyo(self, como, db, glosas, pc_conectado):
        db.add(TrabajoBotRecord(bot_id="coosalud-radicar", estado="RECLAMADO", pedido_por=ANA))
        db.commit()
        assert _robot(_asistente(como, ANA))["mensaje"] == "Está radicando sus respuestas ahora."
        r = _robot(_asistente(como, BETO))
        assert r["estado"] == "EJECUTANDO" and "otra persona" in r["mensaje"]
        assert _asistente(como, BETO)["servicio"]["estado"] == "EJECUTANDO"

    def test_esperando_turno(self, como, db, glosas, pc_conectado):
        db.add(TrabajoBotRecord(bot_id="simed-radicar", estado="PENDIENTE", pedido_por=BETO))
        db.commit()
        d = _asistente(como, ANA)
        assert _robot(d, "SIMED")["estado"] == "ESPERANDO"
        assert d["servicio"]["estado"] == "ESPERANDO"

    def test_error_en_la_ultima_ejecucion_en_palabras(self, como, db, glosas, pc_conectado):
        db.add(
            TrabajoBotRecord(
                bot_id="coosalud-radicar",
                estado="ERROR",
                pedido_por=ANA,
                error="playwright._impl._errors.TimeoutError: Timeout 30000ms exceeded",
                terminado_en=datetime.now(timezone.utc),
            )
        )
        db.commit()
        r = _robot(_asistente(como, ANA))
        assert r["estado"] == "ERROR"
        assert "no alcanzó a enviar nada" in r["mensaje"] and "Timeout" not in r["mensaje"]
        assert r["mensaje"].count("Puede volver a") == 1, r["mensaje"]
        assert (
            r["ultima_ejecucion"]["resultado"] == "Terminó con error"
            and r["ultima_ejecucion"]["suya"]
        )
        # A Beto no se le cuenta el error de Ana, solo que falló.
        r = _robot(_asistente(como, BETO))
        assert r["mensaje"].startswith("La última vez no terminó bien.")

    def test_tareas_pendientes_suyas(self, como, db, glosas, pc_conectado):
        svc.encolar(db, [glosas["ana"].id, glosas["beto"].id])
        assert _robot(_asistente(como, ANA))["en_cola_suyas"] == 1
        assert _robot(_asistente(como, ANA))["puede_radicar"] is True
        assert _robot(_asistente(como, COORD))["en_cola_suyas"] == 2


class TestNadaSePierdeNiSeDuplica:
    def test_sin_conexion_lo_enviado_espera_en_la_cola(self, como, db, glosas, con_llave):
        r = como(ANA).post("/radicacion/encolar", json={"glosa_ids": [glosas["ana"].id]})
        assert r.json()["encoladas"] == 1
        r = como(ANA).post("/bots/coosalud-radicar/ejecutar", json={"parametros": {"limite": "1"}})
        assert r.status_code == 200 and r.json()["encolado"] is True
        d = _asistente(como, ANA)
        assert d["servicio"]["estado"] == "DESCONECTADO"
        assert d["resumen"]["en_cola"] == 1
        assert db.query(TrabajoBotRecord).one().estado == "PENDIENTE"  # el pedido espera

    def test_volver_a_enviar_la_que_fallo_reusa_su_fila(self, como, db, glosas):
        svc.encolar(db, [glosas["ana"].id])
        fila = db.query(RadicacionEpsRecord).one()
        svc.marcar_fallida(db, fila.id, "El portal no cargó la factura.")
        d = como(ANA).post("/radicacion/encolar", json={"glosa_ids": [glosas["ana"].id]}).json()
        assert d["encoladas"] == 1 and d["reintentadas"] == 1
        db.expire_all()
        filas = db.query(RadicacionEpsRecord).all()
        assert len(filas) == 1 and filas[0].estado == RAD_PENDIENTE
        assert "La vez anterior: El portal no cargó la factura." in filas[0].ultimo_error
        nota = db.query(AuditLogRecord).filter(AuditLogRecord.accion == "RADICACION_ENCOLADA").one()
        assert (nota.valor_anterior, nota.valor_nuevo, nota.usuario_email) == (
            RAD_FALLIDA,
            RAD_PENDIENTE,
            ANA,
        )

    @pytest.mark.parametrize(
        "estado", [RAD_EN_PORTAL_SIN_CONFIRMAR, RAD_VERIFICAR_MANUAL, RAD_RADICADA]
    )
    def test_la_dudosa_o_la_radicada_no_se_vuelven_a_enviar(self, como, db, glosas, estado):
        svc.encolar(db, [glosas["ana"].id])
        fila = db.query(RadicacionEpsRecord).one()
        fila.estado = estado
        db.commit()
        d = como(ANA).post("/radicacion/encolar", json={"glosa_ids": [glosas["ana"].id]}).json()
        assert d["ya_estaban"] == 1 and d["encoladas"] == 0
        db.expire_all()
        assert db.query(RadicacionEpsRecord).one().estado == estado

    def test_el_robot_no_toma_la_dudosa(self, db, glosas):
        svc.encolar(db, [glosas["ana"].id])
        fila = db.query(RadicacionEpsRecord).one()
        fila.estado = RAD_VERIFICAR_MANUAL
        db.commit()
        assert svc.reclamar_una(db, "COOSALUD", "PC-1") is None


class TestLaRadicadaAMano:
    # Con NUEVA EPS, que sigue sin robot: desde el 27-11-2026 FOMAG lo tiene (G-59).
    def test_ya_la_radique_queda_radicada_con_su_numero(self, como, db):
        g = _glosa(db, "HUS0000900001", eps="NUEVA EPS", auditor_email=ANA)
        svc.encolar(db, [g.id])
        fila = db.query(RadicacionEpsRecord).one()
        assert fila.estado == RAD_HUMANO_REQUERIDO
        r = como(ANA).post(
            f"/radicacion/{fila.id}/verificar",
            json={"quedo_radicada": True, "radicado_numero": "NEPS-2026-77"},
        )
        assert r.status_code == 200, r.text
        db.expire_all()
        fila = db.query(RadicacionEpsRecord).one()
        assert (fila.estado, fila.radicado_numero, fila.verificado_por) == (
            RAD_RADICADA,
            "NEPS-2026-77",
            ANA,
        )
        assert db.get(GlosaRecord, g.id).workflow_state == svc.ESTADO_GLOSA_RADICADA

    def test_si_no_la_radico_sigue_esperando_a_la_persona(self, como, db):
        g = _glosa(db, "HUS0000900002", eps="NUEVA EPS", auditor_email=ANA)
        svc.encolar(db, [g.id])
        fila = db.query(RadicacionEpsRecord).one()
        r = como(ANA).post(f"/radicacion/{fila.id}/verificar", json={"quedo_radicada": False})
        assert r.status_code == 200 and r.json()["estado"] == RAD_HUMANO_REQUERIDO
        db.expire_all()
        assert db.query(RadicacionEpsRecord).one().estado == RAD_HUMANO_REQUERIDO


class TestElErrorEnClaro:
    @pytest.mark.parametrize(
        "tecnico",
        [
            "Traceback (most recent call last): ...",
            "playwright._impl._errors.TimeoutError: Timeout 30000ms exceeded",
            "httpx.ConnectError: [WinError 10061]",
            "locator('#btnRadicar') not found",
        ],
    )
    def test_lo_tecnico_se_cuenta_en_palabras(self, tecnico):
        t = asistente.error_en_claro(tecnico)
        assert "no alcanzó a enviar nada" in t and "Puede volver a enviarla" in t

    def test_lo_que_escribe_el_motor_pasa_tal_cual(self):
        motivo = "No tiene dictamen: no hay nada que radicar."
        assert asistente.error_en_claro(motivo) == motivo
        assert asistente.error_en_claro("") == "" and asistente.error_en_claro(None) == ""


# ── La pantalla está conectada a esas rutas ─────────────────────────────


class TestLaPantalla:
    JS = (RAIZ / "static" / "v2" / "v2-radicar-tareas.js").read_text(encoding="utf-8")
    BASE = (RAIZ / "static" / "v2" / "v2-base.js").read_text(encoding="utf-8")
    INDEX = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")

    def test_se_carga_y_es_la_primera_de_su_familia(self):
        assert '<script src="/static/v2/v2-radicar-tareas.js"></script>' in (
            RAIZ / "static" / "v2.html"
        ).read_text(encoding="utf-8")
        renglon = re.search(r"\{ id: 'radicar-tareas'[^}]*\}", self.BASE).group(0)
        assert (
            "g: 'enviar'" in renglon
            and "gestor: true" in renglon
            and "sinConsulta: true" in renglon
        )
        assert (
            "ids: ['radicar-tareas', 'radicar', 'radicar-entidades', 'automatizacion']" in self.BASE
        )
        assert "V2.pantalla('radicar-tareas'" in self.JS

    def test_cada_boton_usa_la_ruta_de_siempre(self):
        for ruta in (
            "'/radicacion/asistente'",
            "'/radicacion/encolar'",
            "'/radicacion/' + id + '/verificar'",
            "'/bots/' + encodeURIComponent(r.bot_id) + '/ejecutar'",
        ):
            assert ruta in self.JS, ruta

    def test_el_piloto_va_primero(self):
        assert "{ limite: '1' }" in self.JS
        assert "{ limite: String(n), piloto_ok: '1' }" in self.JS
        assert "Primero el piloto" in self.JS

    def test_la_pantalla_no_trae_nada_tecnico_escrito(self):
        """Lo técnico lo manda el motor, y solo a coordinación."""
        codigo = re.sub(r"/\*[\s\S]*?\*/", "", self.JS)
        for tecnico in ("AGENTE_BOTS", "C:\\\\", ".cmd", "AGENTE_LOTES_TOKEN"):
            assert tecnico not in codigo, tecnico

    def test_el_letrero_viejo_le_habla_claro_al_gestor(self):
        assert (
            "var BOTS_SERVICIO_NO_DISPONIBLE = '" + asistente.SERVICIO_NO_DISPONIBLE + "';"
        ) in self.INDEX
        i = self.INDEX.index("function botsLetreroAgente(a){")
        cuerpo = self.INDEX[i : i + 2500]
        assert cuerpo.index("if(!botsVeLoTecnico()){") < cuerpo.index("AGENTE_LOTES_TOKEN")
