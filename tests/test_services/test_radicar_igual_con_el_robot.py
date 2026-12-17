"""G-79 en el robot: «🤖 Radicar igual en …» (17-12-2026, HUS0000582761).

El ensayo del SIMED de la HUS0000582761 salió con las 96 objeciones casadas, y al oprimir
«Radicar en SIMED (Dispensario)» la ventana dijo: «No se le pidió al robot: El motor la
dejó NO LISTO: Concepto 1 (CL0101): No se sabe a qué entidad se le responde». Esa misma
mañana Yesid había fijado la regla para el correo (G-79): «SI ESTAN MAL QUE ESTE MAL ESA
MERDA ASI LAS VOY A ENVIAR». El robot no tenía el «igual» del correo.

Se prueba que:
1. sin la decisión del gestor, el robot no se pide, y el motivo sale con el código NO_LISTO
   (así la ventana ofrece «Radicar igual»);
2. con la decisión, la glosa entra al libro y la corrida lleva la decisión y su motivo;
3. al reclamarla, el robot la toma (antes caía a «para una persona» en el segundo freno);
4. al confirmar el portal, queda radicada con el GI y anotado que fue decisión del gestor;
5. lo de fondo no se salta: el estado, y que cada renglón lleve su texto y su código;
6. la decisión es de esa glosa y de esa corrida, no de las demás;
7. la ruta, la ventana y el agente del PC que vuelve al motor de su propio PC.

Las glosas son inventadas, sin pacientes. El robot de verdad no corre aquí.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from app.models.db import (
    RAD_HUMANO_REQUERIDO,
    RAD_PENDIENTE,
    RAD_RECLAMADA,
    RadicacionEpsRecord,
    TrabajoBotRecord,
)
from app.services import bots_hus
from app.services import radicacion_eps as svc
from app.services import robot_desde_la_ventana as rv
from app.services.veredicto_guardado import huella
from tests.test_api.test_robot_de_fomag_en_el_motor import _concepto
from tests.test_services import test_el_robot_desde_la_ventana as _ventana
from tests.test_services.test_el_robot_desde_la_ventana import (
    GI,
    PNG,
    _acciones,
    _corrida,
    _el_pc_la_toma,
    _fomag_lista,
)

# La misma base, el mismo gestor y las mismas carpetas de las pruebas del robot desde la
# ventana.
db = _ventana.db
gestor = _ventana.gestor
carpetas = _ventana.carpetas
como = _ventana.como

MOTIVO = "Concepto 1 (CL0101): No se sabe a qué entidad se le responde"
RAIZ = Path(__file__).resolve().parents[2]


def _no_listo(db, libro):
    """El motor la dejó NO LISTO, como la HUS0000582761."""
    libro.veredicto_radicar = "NO_LISTO"
    libro.veredicto_huella = huella(libro.dictamen)
    libro.veredicto_motivos = json.dumps([MOTIVO], ensure_ascii=False)
    db.commit()
    return libro


# ═══════════════════════════════════════════════════════════════════════
#  1 y 2 · Pedirla al robot: sin la decisión se frena; con ella, va
# ═══════════════════════════════════════════════════════════════════════


class TestPedirla:
    def test_sin_la_decision_se_frena_con_el_codigo_no_listo(self, db, gestor):
        libro = _no_listo(db, _fomag_lista(db))
        with pytest.raises(rv.NoSePuede) as e:
            rv.pedir_al_robot(db, libro, gestor, GI)
        assert e.value.motivo == "NO_LISTO"
        assert "El motor la dejó NO LISTO" in e.value.mensaje and MOTIVO in e.value.mensaje
        assert db.query(RadicacionEpsRecord).count() == 0
        assert db.query(TrabajoBotRecord).count() == 0

    def test_con_la_decision_va_al_libro_y_la_corrida_la_lleva(self, db, gestor):
        libro = _no_listo(db, _fomag_lista(db))
        r = rv.pedir_al_robot(db, libro, gestor, GI, aunque_no_listo=True)
        fila = db.query(RadicacionEpsRecord).filter_by(glosa_id=libro.id).one()
        assert fila.estado == RAD_PENDIENTE
        datos = json.loads(_corrida(db, r["trabajo_id"]).parametros)
        assert datos["aunque_no_listo"] == "1"
        assert MOTIVO in datos["motivo_no_listo"]
        assert datos["glosa_id"] == str(libro.id) and datos["gi"] == GI
        # Al PC no le llega nada distinto: el robot corre con su bandera de siempre.
        assert bots_hus.armar_argumentos(bots_hus.obtener("fomag-radicar"), datos) == [
            "--limite",
            "1",
        ]
        assert rv.la_pidio_aunque_no_listo(_corrida(db, r["trabajo_id"]), libro.id)

    def test_la_auditoria_dice_que_fue_decision_del_gestor(self, db, gestor):
        from app.models.db import AuditLogRecord

        libro = _no_listo(db, _fomag_lista(db))
        rv.pedir_al_robot(db, libro, gestor, GI, aunque_no_listo=True)
        nota = (
            db.query(AuditLogRecord)
            .filter_by(accion=rv.ACCION_PEDIDO, registro_id=libro.id)
            .one()
            .detalle
        )
        assert "NO LISTO PARA RADICAR" in nota and "G-79" in nota
        assert gestor.email in nota and MOTIVO in nota

    def test_si_el_escrito_esta_listo_la_decision_no_deja_marca(self, db, gestor):
        """«Radicar igual» sobre una glosa LISTO es una radicación normal: nada que anotar."""
        libro = _fomag_lista(db)
        r = rv.pedir_al_robot(db, libro, gestor, GI, aunque_no_listo=True)
        datos = json.loads(_corrida(db, r["trabajo_id"]).parametros)
        assert "aunque_no_listo" not in datos and "motivo_no_listo" not in datos


# ═══════════════════════════════════════════════════════════════════════
#  3 · El robot la reclama: la decisión también vale en el segundo freno
# ═══════════════════════════════════════════════════════════════════════


class TestReclamarla:
    def test_con_la_decision_el_robot_la_toma(self, db, gestor):
        libro = _no_listo(db, _fomag_lista(db))
        r = rv.pedir_al_robot(db, libro, gestor, GI, aunque_no_listo=True)
        _el_pc_la_toma(db, r["trabajo_id"])
        tomada = svc.reclamar_una(db, "FOMAG", equipo="PC-CARTERA")
        assert tomada is not None and tomada["glosa_id"] == libro.id
        fila = db.query(RadicacionEpsRecord).filter_by(glosa_id=libro.id).one()
        assert fila.estado == RAD_RECLAMADA

    def test_sin_la_decision_el_segundo_freno_sigue_igual(self, db, gestor):
        """La pidió LISTO y antes de que el robot la tomara quedó NO LISTO: va a una persona,
        como siempre. La decisión no se supone."""
        libro = _fomag_lista(db)
        r = rv.pedir_al_robot(db, libro, gestor, GI)
        _no_listo(db, libro)
        _el_pc_la_toma(db, r["trabajo_id"])
        assert svc.reclamar_una(db, "FOMAG", equipo="PC-CARTERA") is None
        fila = db.query(RadicacionEpsRecord).filter_by(glosa_id=libro.id).one()
        assert fila.estado == RAD_HUMANO_REQUERIDO


# ═══════════════════════════════════════════════════════════════════════
#  4 · El portal confirma: radicada con el GI y la decisión anotada
# ═══════════════════════════════════════════════════════════════════════


def test_al_confirmar_queda_anotado_que_fue_decision_suya(db, gestor, carpetas, tmp_path):
    libro = _no_listo(db, _fomag_lista(db))
    r = rv.pedir_al_robot(db, libro, gestor, GI, aunque_no_listo=True)
    _el_pc_la_toma(db, r["trabajo_id"])
    tomada = svc.reclamar_una(db, "FOMAG", equipo="PC-CARTERA")
    svc.marcar_en_portal(db, tomada["radicacion_id"])
    pantallazo = tmp_path / "evidencias" / "HUS580849_20261217_150000_guardado.png"
    pantallazo.parent.mkdir(parents=True)
    pantallazo.write_bytes(PNG)
    svc.confirmar_radicada(
        db,
        tomada["radicacion_id"],
        "HORUS-CUENTA-12345",
        str(pantallazo),
        hashlib.sha256(PNG).hexdigest(),
    )
    db.refresh(libro)
    assert libro.workflow_state == "RADICADA_EN_EPS" and libro.numero_radicado == GI
    obs = libro.radicado_observacion
    assert "NO LISTO PARA RADICAR por decisión de gestor@prueba.local (G-79)" in obs
    assert MOTIVO in obs
    assert rv.ACCION_NO_LISTA in _acciones(db, libro.id)


def test_la_radicacion_normal_no_dice_nada_de_no_listo(db, gestor, carpetas, tmp_path):
    libro = _fomag_lista(db)
    r = rv.pedir_al_robot(db, libro, gestor, GI)
    _el_pc_la_toma(db, r["trabajo_id"])
    tomada = svc.reclamar_una(db, "FOMAG", equipo="PC-CARTERA")
    svc.marcar_en_portal(db, tomada["radicacion_id"])
    svc.confirmar_radicada(db, tomada["radicacion_id"], "HORUS-1", "", "")
    db.refresh(libro)
    assert "NO LISTO" not in (libro.radicado_observacion or "")
    assert rv.ACCION_NO_LISTA not in _acciones(db, libro.id)


# ═══════════════════════════════════════════════════════════════════════
#  5 · Lo de fondo no se salta
# ═══════════════════════════════════════════════════════════════════════


class TestLoDeFondoNoSeSalta:
    def test_la_que_no_esta_respondida(self, db, gestor):
        libro = _no_listo(db, _fomag_lista(db, workflow_state="BORRADOR"))
        with pytest.raises(rv.NoSePuede) as e:
            rv.pedir_al_robot(db, libro, gestor, GI, aunque_no_listo=True)
        assert e.value.motivo == "NO_RADICABLE" and "BORRADOR" in e.value.mensaje

    def test_el_renglon_sin_escrito(self, db, gestor):
        """El robot escribe renglón por renglón: sin texto no tiene qué poner."""
        libro = _no_listo(db, _fomag_lista(db))
        _concepto(db, libro, codigo="FA0105", cups="903883H", desc="GLUCOMETRIA", valor=4700.0)
        with pytest.raises(rv.NoSePuede) as e:
            rv.pedir_al_robot(db, libro, gestor, GI, aunque_no_listo=True)
        assert e.value.motivo == "NO_RADICABLE" and "FA0105" in e.value.mensaje
        assert db.query(TrabajoBotRecord).count() == 0

    def test_el_escudo_de_calidad_es_lo_unico_que_salta(self, db):
        libro = _no_listo(db, _fomag_lista(db))
        assert svc.motivo_no_radicable(db, libro).startswith("El motor la dejó NO LISTO")
        assert svc.motivo_no_radicable(db, libro, aunque_no_listo=True) is None


# ═══════════════════════════════════════════════════════════════════════
#  6 · La decisión es de una glosa y de una corrida
# ═══════════════════════════════════════════════════════════════════════


class TestLaDecisionEsDeUnaGlosa:
    def test_no_vale_para_otra_glosa_ni_sin_corrida(self, db, gestor):
        libro = _no_listo(db, _fomag_lista(db))
        r = rv.pedir_al_robot(db, libro, gestor, GI, aunque_no_listo=True)
        corrida = _corrida(db, r["trabajo_id"])
        assert rv.la_pidio_aunque_no_listo(corrida, libro.id) is True
        assert rv.la_pidio_aunque_no_listo(corrida, libro.id + 999) is False
        assert rv.la_pidio_aunque_no_listo(None, libro.id) is False

    def test_el_ensayo_no_lleva_decision(self):
        from types import SimpleNamespace

        ensayo = SimpleNamespace(
            parametros=json.dumps({"ensayo": "1", "glosa_id": "7", "aunque_no_listo": "1"})
        )
        assert rv.la_pidio_aunque_no_listo(ensayo, 7) is False


# ═══════════════════════════════════════════════════════════════════════
#  7 · La ruta, la ventana y el agente del PC
# ═══════════════════════════════════════════════════════════════════════


class TestLaRuta:
    def test_sin_la_decision_vuelve_409_con_no_listo(self, db, gestor, como):
        libro = _no_listo(db, _fomag_lista(db))
        r = como(gestor).post(f"/glosas/{libro.id}/radicar-con-el-robot", json={"consecutivo": GI})
        assert r.status_code == 409
        assert r.json()["detail"]["motivo"] == "NO_LISTO"

    def test_con_la_decision_se_pide(self, db, gestor, como):
        libro = _no_listo(db, _fomag_lista(db))
        r = como(gestor).post(
            f"/glosas/{libro.id}/radicar-con-el-robot",
            json={"consecutivo": GI, "aunque_no_listo": True},
        )
        assert r.status_code == 200, r.text
        assert r.json()["como_va"]["libro"]["estado"] == RAD_PENDIENTE


def test_la_ventana_tiene_el_boton_y_manda_la_decision():
    js = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")
    assert 'data-robot="radicar-igual"' in js and "Radicar igual en " in js
    assert 'data-robot="igual"' in js
    assert "cuerpo.aunque_no_listo = true" in js
    # Se abre sola cuando el motor la frena por la calidad del escrito.
    assert "det.motivo === 'NO_LISTO'" in js
    assert "Usted decide radicarlo así: queda anotado que fue decisión suya" in js


class TestElAgenteVuelveAlMotorDeSuPC:
    """14:13 del 17-12: el agente le hablaba al motor por internet y perdió la red
    («getaddrinfo failed») con el motor corriendo en el mismo PC."""

    @pytest.fixture
    def agente(self, monkeypatch):
        import importlib
        import sys

        sys.path.insert(0, str(RAIZ / "tools"))
        modulo = importlib.import_module("agente_bots_hus")
        return modulo

    def test_si_falla_y_el_motor_local_contesta_pasa_a_el(self, agente, monkeypatch):
        monkeypatch.setattr(agente, "_motor_en_este_pc", lambda *a, **k: True)
        url, cambio = agente.motor_al_que_hablar(
            "https://motor.ejemplo", True, fallo=True, toca_mirar=False
        )
        assert url == agente.MOTOR_LOCAL and "este mismo PC" in cambio

    def test_si_el_local_no_contesta_se_queda(self, agente, monkeypatch):
        monkeypatch.setattr(agente, "_motor_en_este_pc", lambda *a, **k: False)
        assert agente.motor_al_que_hablar(
            "https://motor.ejemplo", True, fallo=True, toca_mirar=True
        ) == ("https://motor.ejemplo", "")

    def test_una_direccion_dada_no_se_cambia(self, agente, monkeypatch):
        def _no(*a, **k):  # ni siquiera se mira
            raise AssertionError("no debía mirar el motor local")

        monkeypatch.setattr(agente, "_motor_en_este_pc", _no)
        assert agente.motor_al_que_hablar(
            "https://motor.ejemplo", False, fallo=True, toca_mirar=True
        ) == ("https://motor.ejemplo", "")

    def test_sin_falla_y_antes_de_tiempo_no_mira(self, agente, monkeypatch):
        def _no(*a, **k):
            raise AssertionError("no debía mirar el motor local")

        monkeypatch.setattr(agente, "_motor_en_este_pc", _no)
        assert agente.motor_al_que_hablar(
            "https://motor.ejemplo", True, fallo=False, toca_mirar=False
        ) == ("https://motor.ejemplo", "")

    def test_la_version_del_agente_es_la_del_motor(self, agente):
        assert agente.VERSION == bots_hus.VERSION_AGENTE
