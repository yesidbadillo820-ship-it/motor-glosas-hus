"""GENESIS (PROTEGER) desde la ventana de «Marcar radicada» (P-263, 09-12-2026).

El robot de GENESIS radicó la NG-454-68001 el 25-11-2026, pero corría desde la consola
del PC. Yesid, 09-12-2026 (G-73): «Se construye, como el de Horus». Se prueba lo que
hace el motor:
1. PROTEGER es GENESIS en el libro de radicación, con su robot (`genesis-radicar`);
2. la ventana de una glosa de PROTEGER trae el robot de GENESIS y dice qué hace la persona;
3. lo que recibe el robot lleva los renglones, y el CUV y el RIPS de la factura;
4. la que entró al libro sin portal, antes del 09-12, vuelve al robot si la pide la
   ventana, con su portal de hoy;
5. el catálogo: el robot de GENESIS, con su ensayo y sin «Mostrar el navegador» (el
   Chrome es el de la persona).

El robot de verdad no corre aquí (eso está en `test_radicar_glosas_genesis.py`). Las
glosas son inventadas, sin pacientes.
"""

from __future__ import annotations

import pytest

from app.models.db import RAD_HUMANO_REQUERIDO, RAD_PENDIENTE, RadicacionEpsRecord, UsuarioRecord
from app.services import bots_hus
from app.services import radicacion_eps as svc
from app.services import robot_desde_la_ventana as rv
from tests.test_api import test_robot_de_fomag_en_el_motor as _fomag
from tests.test_api.test_robot_de_fomag_en_el_motor import ESCRITO_TA, _concepto, _libro

# La misma base de las pruebas del robot de FOMAG.
db = _fomag.db

GI = "GI-33-5901-2026"


@pytest.fixture
def gestor(db):
    u = UsuarioRecord(
        email="gestor@prueba.local", nombre="GESTOR DE PRUEBA", rol="AUDITOR", activo=1
    )
    db.add(u)
    db.commit()
    return u


def _proteger(db, **kw):
    """Una glosa de PROTEGER con su único concepto contestado: lista para el robot."""
    kw.setdefault("eps", "PROTEGER EPS S.A.S. SUBSIDIADO")
    kw.setdefault("factura", "HUS0000574344")
    kw.setdefault("codigo_glosa", "TA0101")
    kw.setdefault("valor_objetado", 1012500.0)
    kw.setdefault("auditor_email", "gestor@prueba.local")
    libro = _libro(db, **kw)
    _concepto(
        db,
        libro,
        codigo="TA0101",
        cups="999",
        desc="INDEFINIDO",
        valor=1012500.0,
        escrito=ESCRITO_TA,
    )
    return libro


class TestProtegerEsGenesis:
    @pytest.mark.parametrize(
        "eps",
        [
            "PROTEGER EPS",
            "PROTEGER EPS S.A.S.",
            "PROTEGER EPS S.A.S. SUBSIDIADO",
            "U230061 - PROTEGER EPS S.A.S. SUBSIDIADO",
            "PROTEGER - CAJACOPI",
            "CAJACOPI_PROTEGER",
        ],
    )
    def test_los_nombres_de_proteger_van_a_genesis(self, eps):
        assert svc.portal_de(eps) == "GENESIS"

    def test_cajacopi_solo_no_se_toma(self):
        """Hay dos fichas que se llaman CAJACOPI, la EPS (hoy PROTEGER) y la caja de
        compensación: por el nombre solo no se sabe cuál es."""
        assert svc.portal_de("CAJACOPI EPS S.A.S.") == ""
        assert svc.portal_de("CAJA DE COMPENSACION FAMILIAR CAJACOPI") == ""

    def test_genesis_tiene_robot_que_escribe_la_respuesta(self):
        assert "GENESIS" in svc.PORTALES_AUTOMATIZABLES
        assert "GENESIS" in svc.PORTALES_QUE_ESCRIBEN_LA_RESPUESTA
        assert svc.PORTALES_QUE_PIDEN_CUV_Y_RIPS == {"GENESIS"}
        assert svc.BOT_DEL_PORTAL["GENESIS"] == "genesis-radicar"

    def test_en_el_libro_nace_para_el_robot(self, db):
        libro = _proteger(db)
        parte = svc.encolar(db, [libro.id])
        assert parte["encoladas"] == 1, parte
        fila = db.query(RadicacionEpsRecord).filter_by(glosa_id=libro.id).one()
        assert fila.portal == "GENESIS" and fila.estado == RAD_PENDIENTE


class TestLaVentana:
    def test_la_de_proteger_trae_el_robot_de_genesis(self, db):
        r = rv.robot_de_la_glosa(db, _proteger(db))
        assert r["portal"] == "GENESIS" and r["bot_id"] == "genesis-radicar"
        assert r["nombre"] == "GENESIS (PROTEGER)" and r["ensayo"] is True
        assert "ABRIR_CHROME_GENESIS.cmd" in r["persona"]
        assert "nunca ve la clave" in r["persona"]

    def test_la_que_entro_al_libro_sin_portal_vuelve_al_robot(self, db, gestor):
        """Antes del 09-12-2026 el motor no sabía que PROTEGER es GENESIS: su fila quedó
        sin portal y «para una persona». Al pedirla la ventana, toma el portal de hoy."""
        libro = _proteger(db)
        fila = RadicacionEpsRecord(
            glosa_id=libro.id,
            clave_idempotencia=svc.clave_idempotencia(libro),
            portal="",
            estado=RAD_HUMANO_REQUERIDO,
            intentos=0,
            ultimo_error="Portal desconocido: lo radica una persona",
        )
        db.add(fila)
        db.commit()
        r = rv.pedir_al_robot(db, libro, gestor, GI)
        db.refresh(fila)
        assert fila.portal == "GENESIS" and fila.estado == RAD_PENDIENTE
        assert "Portal desconocido" in fila.ultimo_error
        assert r["portal"] == "GENESIS" and r["nombre"] == "GENESIS (PROTEGER)"

    def test_sin_la_glosa_la_fila_sin_portal_no_vuelve(self, db):
        """Sin la glosa no se sabe el portal de hoy: como antes, no vuelve a ninguna cola."""
        fila = RadicacionEpsRecord(
            glosa_id=1,
            clave_idempotencia="prueba-sin-portal",
            portal="",
            estado=RAD_HUMANO_REQUERIDO,
            intentos=0,
        )
        db.add(fila)
        db.commit()
        assert svc.volver_a_mandar_al_robot(db, fila, "gestor@prueba.local") is False
        assert fila.estado == RAD_HUMANO_REQUERIDO and fila.portal == ""


class TestLoQueRecibeElRobot:
    def test_lleva_los_renglones_y_el_cuv_y_el_rips(self, db, monkeypatch):
        from app.services import cuv_y_rips

        hallado = {
            "cuv": r"Z:\PROTEGER\ResultadosDoker_HUS574344_1.json",
            "rips": r"Z:\PROTEGER\Rips_HUS574344.json",
            "fuente": cuv_y_rips.DE_RADICACION,
            "problema": "",
        }
        pedidas = []
        monkeypatch.setattr(cuv_y_rips, "de_la_glosa", lambda g: pedidas.append(g.id) or hallado)
        libro = _proteger(db)
        datos = svc.lo_que_lleva_el_robot(db, libro, "GENESIS")
        assert datos["archivos"] == hallado and pedidas == [libro.id]
        assert len(datos["renglones"]) == 1
        assert datos["renglones"][0]["codigo_glosa"] == "TA0101"
        assert datos["valor_objetado"] == 1012500.0

    def test_los_demas_portales_no_buscan_el_cuv(self, db, monkeypatch):
        from app.services import cuv_y_rips

        monkeypatch.setattr(
            cuv_y_rips, "de_la_glosa", lambda g: pytest.fail("FOMAG no pide el CUV")
        )
        datos = svc.lo_que_lleva_el_robot(db, _libro(db), "FOMAG")
        assert "archivos" not in datos

    def test_el_ensayo_tambien_los_lleva(self, db, monkeypatch):
        from app.services import cuv_y_rips

        monkeypatch.setattr(cuv_y_rips, "de_la_glosa", lambda g: {"problema": "no están"})
        _proteger(db)
        datos = svc.para_el_ensayo(db, "HUS574344", "GENESIS")
        assert datos["archivos"] == {"problema": "no están"}
        assert datos["factura"] == "HUS0000574344"


class TestElCatalogo:
    def test_el_robot_de_genesis_con_su_ensayo(self):
        bot = bots_hus.obtener("genesis-radicar")
        assert bot is not None and bot.archivo == "tools/radicar_glosas_genesis.py"
        assert bot.disparo == "cola" and bot.donde_corre == "pc_hus"
        banderas = [c.bandera for c in bot.campos]
        assert banderas == ["--limite", "--piloto-ok", "--ensayo", "--factura"]
        assert "ABRIR_CHROME_GENESIS.cmd" in bot.riesgo and "PILOTO" in bot.riesgo

    def test_los_demas_radicadores_siguen_con_el_navegador(self):
        """«Mostrar el navegador» no aplica en GENESIS (el Chrome es el de la persona),
        pero los demás lo siguen teniendo."""
        for bot_id in ("fomag-radicar", "dusakawi-radicar", "simed-radicar"):
            banderas = [c.bandera for c in bots_hus.obtener(bot_id).campos]
            assert "--con-cabeza" in banderas, bot_id
