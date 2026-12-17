"""«🤖 Radicar en Horus» desde la ventana de «Marcar radicada» (27-11-2026).

Yesid, 27-11-2026, después del robot de FOMAG: «pero es que la idea es que todas queden
como hicimos proteger que desde hay mismo el boton de marcar radicada se envie la
respuesta sin entrar a otros lados», y «no solo fomag quiere que todas las entidades
quden como proteger».

Se prueba lo que hace el motor (`app/services/robot_desde_la_ventana.py`):
1. la ventana de una glosa de FOMAG trae su robot, y la de las demás no;
2. pedir el robot manda la glosa al libro y deja la corrida con la glosa y el GI;
3. el robot, al reclamar, toma SOLO la glosa que pidió la ventana;
4. cuando Horus confirma, la glosa queda radicada con el GI y se arma la carpeta del
   GI con el pantallazo y el PDF (G-58);
5. el ensayo no toca el libro, y lo que no se puede (dos veces, ya radicada, a medias,
   dudosa, un GI mal escrito) no se pide;
6. las dos rutas de la ventana y la ficha de la Bandeja.

El robot de verdad (Horus) no corre aquí: lo que hace el PC se simula con las mismas
llamadas que hace el agente. Las glosas son inventadas, sin pacientes.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.database import get_db
from app.models.db import (
    RAD_HUMANO_REQUERIDO,
    RAD_PENDIENTE,
    RAD_VERIFICAR_MANUAL,
    AgentePCRecord,
    AuditLogRecord,
    GlosaRecord,
    RadicacionEpsRecord,
    TrabajoBotRecord,
    UsuarioRecord,
)
from app.services import bots_hus
from app.services import carpeta_del_gi as cg
from app.services import radicacion_eps as svc
from app.services import robot_desde_la_ventana as rv
from tests.test_api import test_robot_de_fomag_en_el_motor as _fomag
from tests.test_api.test_robot_de_fomag_en_el_motor import ESCRITO_TA, _concepto, _libro

# La misma base de las pruebas del robot de FOMAG.
db = _fomag.db

GI = "GI-33-5900-2026"
PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c63f8cfc0f01f0005000201a3e3b1d10000000049454e44ae426082"
)


@pytest.fixture
def gestor(db):
    u = UsuarioRecord(
        email="gestor@prueba.local", nombre="GESTOR DE PRUEBA", rol="AUDITOR", activo=1
    )
    db.add(u)
    db.commit()
    return u


@pytest.fixture
def carpetas(tmp_path, monkeypatch):
    raiz = tmp_path / "carpetas_gi"
    monkeypatch.setenv("CARPETA_DE_LOS_GI", str(raiz))
    return raiz


def _fomag_lista(db, factura="HUS0000580849", **kw) -> GlosaRecord:
    """Una glosa de FOMAG con su único concepto contestado: lista para el robot."""
    kw.setdefault("auditor_email", "gestor@prueba.local")
    libro = _libro(db, factura=factura, **kw)
    _concepto(
        db,
        libro,
        codigo="TA0201",
        cups="890282H",
        desc="CONSULTA DE PRIMERA VEZ POR ESPECIALISTA",
        valor=117300.0,
        escrito=ESCRITO_TA,
    )
    return libro


def _corrida(db, trabajo_id) -> TrabajoBotRecord:
    return db.get(TrabajoBotRecord, trabajo_id)


def _el_pc_la_toma(db, trabajo_id, equipo="PC-CARTERA") -> None:
    """Lo que hace el agente del PC al reclamar la corrida."""
    t = _corrida(db, trabajo_id)
    t.estado = "RECLAMADO"
    t.equipo = equipo
    t.reclamado_en = datetime.now(timezone.utc)
    db.commit()


def _acciones(db, glosa_id) -> list[str]:
    return [
        a.accion
        for a in db.query(AuditLogRecord)
        .filter(AuditLogRecord.tabla == "historial", AuditLogRecord.registro_id == glosa_id)
        .order_by(AuditLogRecord.id)
    ]


# ═══════════════════════════════════════════════════════════════════════
#  1 · Qué glosa trae robot en la ventana
# ═══════════════════════════════════════════════════════════════════════


class TestQueGlosaTraeRobot:
    def test_la_de_fomag_trae_el_de_horus(self, db):
        libro = _fomag_lista(db)
        r = rv.robot_de_la_glosa(db, libro)
        assert r["portal"] == "FOMAG" and r["bot_id"] == "fomag-radicar"
        assert r["nombre"] == "Horus (FOMAG)" and r["ensayo"] is True
        assert "No soy un robot" in r["persona"]
        assert r["como_va"]["corrida"] is None and r["como_va"]["libro"] is None

    @pytest.mark.parametrize("eps", ["COOSALUD EPS", "MUTUAL SER", "NUEVA EPS", "SANITAS", "DGH"])
    def test_las_demas_no(self, db, eps):
        """COOSALUD, SIMED y Mutual Ser: su robot cierra lo que cargó el bot de
        respuestas, en paquete. NUEVA EPS y DGH los radica una persona."""
        g = _libro(db, eps=eps)
        assert rv.robot_de_la_glosa(db, g) is None


class TestLoQueFaltaParaRadicar:
    """27-11-2026, el ensayo de la HUS0000580849: estaba en BORRADOR, y el libro solo
    radica lo RESPONDIDA. La ventana lo dice antes del clic."""

    def test_en_borrador_dice_que_falta_y_deja_marcarla(self, db):
        g = _fomag_lista(db, workflow_state="BORRADOR")
        r = rv.robot_de_la_glosa(db, g)
        assert r["estado"] == "BORRADOR" and r["puede_marcar_respondida"] is True
        assert "tiene que estar respondida" in r["falta"] and "El ensayo sí se puede" in r["falta"]

    @pytest.mark.parametrize("estado", ["RESPONDIDA", "RADICADA_EN_EPS"])
    def test_respondida_o_ya_radicada_no_falta_nada(self, db, estado):
        r = rv.robot_de_la_glosa(db, _fomag_lista(db, workflow_state=estado))
        assert r["falta"] == "" and r["puede_marcar_respondida"] is False

    def test_el_borrador_del_piloto_se_libera_no_se_marca(self, db):
        from app.services.auto_pilot_worker import ESTADO_CUARENTENA

        r = rv.robot_de_la_glosa(db, _fomag_lista(db, workflow_state=ESTADO_CUARENTENA))
        assert "Liberar" in r["falta"] and r["puede_marcar_respondida"] is False

    def test_marcada_respondida_el_robot_ya_se_puede_pedir(self, db, gestor):
        """La misma transición de «Marcar respondida»: después, el pedido pasa."""
        from app.services.workflow_service import WorkflowService

        g = _fomag_lista(db, workflow_state="BORRADOR")
        with pytest.raises(rv.NoSePuede) as e:
            rv.pedir_al_robot(db, g, gestor, GI)
        assert e.value.motivo == "NO_RADICABLE" and "BORRADOR" in e.value.mensaje
        ok, _ = WorkflowService.transicionar(
            glosa=g, nuevo_estado="RESPONDIDA", db=db, nota="prueba", responsable=gestor.email
        )
        assert ok
        assert rv.pedir_al_robot(db, g, gestor, GI)["gi"] == GI


# ═══════════════════════════════════════════════════════════════════════
#  2 · Pedir el robot
# ═══════════════════════════════════════════════════════════════════════


class TestPedirElRobot:
    def test_manda_la_glosa_al_libro_y_deja_la_corrida_con_la_glosa_y_el_gi(self, db, gestor):
        libro = _fomag_lista(db)
        r = rv.pedir_al_robot(db, libro, gestor, GI.lower())
        assert r["gi"] == GI and r["ensayo"] is False and r["portal"] == "FOMAG"
        fila = db.query(RadicacionEpsRecord).filter_by(glosa_id=libro.id).one()
        assert fila.estado == RAD_PENDIENTE and fila.portal == "FOMAG"
        t = _corrida(db, r["trabajo_id"])
        assert t.bot_id == "fomag-radicar" and t.estado == "PENDIENTE"
        assert json.loads(t.parametros) == {"limite": "1", "glosa_id": str(libro.id), "gi": GI}
        assert t.pedido_por == gestor.email
        # El robot corre con su bandera de siempre: los datos de más no van al PC.
        assert bots_hus.armar_argumentos(
            bots_hus.obtener("fomag-radicar"), json.loads(t.parametros)
        ) == [
            "--limite",
            "1",
        ]
        assert rv.ACCION_PEDIDO in _acciones(db, libro.id)
        assert r["como_va"]["corrida"]["estado"] == "PENDIENTE"
        assert r["como_va"]["libro"]["estado"] == RAD_PENDIENTE

    def test_el_ensayo_no_toca_el_libro(self, db, gestor):
        libro = _fomag_lista(db)
        r = rv.pedir_al_robot(db, libro, gestor, None, ensayo=True)
        assert r["ensayo"] is True and r["gi"] == ""
        assert db.query(RadicacionEpsRecord).count() == 0
        t = _corrida(db, r["trabajo_id"])
        datos = json.loads(t.parametros)
        assert datos == {"ensayo": "1", "factura": "HUS0000580849", "glosa_id": str(libro.id)}
        assert rv.glosa_que_pidio_la_ventana(t) is None
        assert bots_hus.armar_argumentos(bots_hus.obtener("fomag-radicar"), datos) == [
            "--ensayo",
            "--factura",
            "HUS0000580849",
        ]

    def test_no_se_pide_dos_veces_mientras_corre(self, db, gestor):
        libro = _fomag_lista(db)
        rv.pedir_al_robot(db, libro, gestor, GI)
        with pytest.raises(rv.NoSePuede) as e:
            rv.pedir_al_robot(db, libro, gestor, GI)
        assert e.value.motivo == "YA_CORRE"
        assert db.query(TrabajoBotRecord).count() == 1

    def test_la_ya_radicada_no(self, db, gestor):
        libro = _fomag_lista(
            db, workflow_state="RADICADA_EN_EPS", numero_radicado="GI-33-5000-2026"
        )
        with pytest.raises(rv.NoSePuede) as e:
            rv.pedir_al_robot(db, libro, gestor, GI)
        assert e.value.motivo == "YA_RADICADA"

    def test_un_gi_mal_escrito_no_pasa(self, db, gestor):
        libro = _fomag_lista(db)
        with pytest.raises(cg.DatoMalo):
            rv.pedir_al_robot(db, libro, gestor, "33-5900")
        assert db.query(TrabajoBotRecord).count() == 0

    def test_la_factura_a_medias_no_se_pide_y_dice_que_falta(self, db, gestor):
        libro = _fomag_lista(db)
        _concepto(db, libro, codigo="FA0105", cups="903883H", desc="GLUCOMETRIA", valor=4700.0)
        with pytest.raises(rv.NoSePuede) as e:
            rv.pedir_al_robot(db, libro, gestor, GI)
        assert e.value.motivo == "NO_RADICABLE" and "FA0105" in e.value.mensaje
        assert db.query(TrabajoBotRecord).count() == 0

    def test_la_dudosa_no_se_vuelve_a_mandar(self, db, gestor):
        libro = _fomag_lista(db)
        svc.encolar(db, [libro.id])
        fila = db.query(RadicacionEpsRecord).filter_by(glosa_id=libro.id).one()
        fila.estado = RAD_VERIFICAR_MANUAL
        db.commit()
        with pytest.raises(rv.NoSePuede) as e:
            rv.pedir_al_robot(db, libro, gestor, GI)
        assert e.value.motivo == "EN_EL_LIBRO" and "dudosas" in e.value.mensaje
        assert db.query(TrabajoBotRecord).count() == 0

    def test_la_que_quedo_para_una_persona_vuelve_al_robot(self, db, gestor):
        """27-11-2026 (auditoría): si nadie marcaba el captcha de Horus, la glosa quedaba
        «para una persona» y no había cómo volver a mandarla al robot. Pasaba lo mismo con
        las de FOMAG que entraron al libro antes del 27-11, cuando FOMAG no tenía robot."""
        libro = _fomag_lista(db)
        svc.encolar(db, [libro.id])
        fila = db.query(RadicacionEpsRecord).filter_by(glosa_id=libro.id).one()
        fila.estado = RAD_HUMANO_REQUERIDO
        fila.ultimo_error = "Horus pidió «No soy un robot» y nadie lo marcó a tiempo"
        db.commit()
        r = rv.pedir_al_robot(db, libro, gestor, GI)
        db.refresh(fila)
        assert fila.estado == "PENDIENTE"
        assert fila.ultimo_error.startswith("Se volvió a mandar al robot desde «Marcar radicada»")
        assert "nadie lo marcó a tiempo" in fila.ultimo_error and gestor.email in fila.ultimo_error
        assert rv.glosa_que_pidio_la_ventana(_corrida(db, r["trabajo_id"])) == libro.id

    def test_en_un_portal_sin_robot_no_vuelve_a_ninguna_cola(self, db):
        """Solo vuelve donde hay robot: en NUEVA EPS la sigue radicando una persona."""
        fila = RadicacionEpsRecord(
            glosa_id=1,
            clave_idempotencia="prueba-nueva-eps",
            portal="NUEVA_EPS",
            estado=RAD_HUMANO_REQUERIDO,
            intentos=0,
        )
        db.add(fila)
        db.commit()
        assert svc.volver_a_mandar_al_robot(db, fila, "gestor@prueba.local") is False
        assert fila.estado == RAD_HUMANO_REQUERIDO

    def test_la_de_otra_entidad_no_tiene_robot(self, db, gestor):
        g = _libro(db, eps="SEGUROS DEL ESTADO")
        with pytest.raises(rv.NoSePuede) as e:
            rv.pedir_al_robot(db, g, gestor, GI)
        assert e.value.motivo == "SIN_ROBOT"


# ═══════════════════════════════════════════════════════════════════════
#  3 · El robot toma solo la glosa que pidió la ventana
# ═══════════════════════════════════════════════════════════════════════


class TestElRobotTomaSoloLaDeLaVentana:
    def test_aunque_otra_este_antes_en_el_libro(self, db, gestor):
        primera = _fomag_lista(db, factura="HUS0000580001")
        svc.encolar(db, [primera.id])  # desde «Radicar respuestas»: espera en el libro
        de_la_ventana = _fomag_lista(db, factura="HUS0000580002")
        r = rv.pedir_al_robot(db, de_la_ventana, gestor, GI)
        _el_pc_la_toma(db, r["trabajo_id"])
        tomada = svc.reclamar_una(db, "FOMAG", equipo="PC-CARTERA")
        assert tomada["glosa_id"] == de_la_ventana.id
        # La otra sigue esperando, sin perderse.
        otra = db.query(RadicacionEpsRecord).filter_by(glosa_id=primera.id).one()
        assert otra.estado == RAD_PENDIENTE
        # Y una segunda vuelta de esa corrida no se lleva la otra.
        assert svc.reclamar_una(db, "FOMAG", equipo="PC-CARTERA") is None

    def test_la_corrida_de_radicar_respuestas_toma_en_orden_como_antes(self, db, gestor):
        primera = _fomag_lista(db, factura="HUS0000580001")
        segunda = _fomag_lista(db, factura="HUS0000580002")
        svc.encolar(db, [primera.id, segunda.id])
        t = TrabajoBotRecord(
            bot_id="fomag-radicar",
            parametros=json.dumps({"limite": "2", "piloto_ok": "1"}),
            pedido_por="coordinador@prueba.local",
            estado="RECLAMADO",
            equipo="PC-CARTERA",
        )
        db.add(t)
        db.commit()
        assert svc.reclamar_una(db, "FOMAG", equipo="PC-CARTERA")["glosa_id"] == primera.id


# ═══════════════════════════════════════════════════════════════════════
#  4 · Horus confirma: radicada con el GI y la carpeta del GI
# ═══════════════════════════════════════════════════════════════════════


def _radicar_de_mentira(db, gestor, tmp_path, *, con_pantallazo=True):
    """La glosa pedida desde la ventana, tomada por el PC y confirmada por el portal."""
    libro = _fomag_lista(db)
    r = rv.pedir_al_robot(db, libro, gestor, GI)
    _el_pc_la_toma(db, r["trabajo_id"])
    tomada = svc.reclamar_una(db, "FOMAG", equipo="PC-CARTERA")
    svc.marcar_en_portal(db, tomada["radicacion_id"])
    pantallazo = tmp_path / "evidencias" / "HUS580849_20261127_101500_guardado.png"
    if con_pantallazo:
        pantallazo.parent.mkdir(parents=True)
        pantallazo.write_bytes(PNG)
    svc.confirmar_radicada(
        db,
        tomada["radicacion_id"],
        "HORUS-CUENTA-98765",
        str(pantallazo),
        hashlib.sha256(PNG).hexdigest(),
    )
    db.refresh(libro)
    return libro, tomada, pantallazo


class TestAlConfirmarElPortal:
    def test_queda_radicada_con_el_gi_y_arma_la_carpeta(self, db, gestor, carpetas, tmp_path):
        libro, _, pantallazo = _radicar_de_mentira(db, gestor, tmp_path)
        assert libro.workflow_state == "RADICADA_EN_EPS"
        assert libro.numero_radicado == GI
        assert libro.radicado_por == gestor.email
        assert libro.radicado_observacion.startswith("Radicada por el robot en Horus (FOMAG) el ")
        assert "radicado HORUS-CUENTA-98765" in libro.radicado_observacion
        acciones = _acciones(db, libro.id)
        assert acciones[-2:] == ["MARCAR_RADICADA", "CARPETA_GI"]
        # La carpeta del GI: el pantallazo de Horus y el PDF que subió el robot.
        soportes = sorted(p.name for p in (carpetas / GI / "SOPORTES").iterdir())
        assert any(n.endswith(pantallazo.name) for n in soportes), soportes
        assert any(n.endswith("HUS0000580849.pdf") for n in soportes), soportes
        assert (carpetas / GI / f"{GI}.pdf").is_file()
        cv = rv.como_va(db, libro)
        assert cv["radicada"] is True and cv["numero_radicado"] == GI
        assert cv["libro"]["estado"] == "RADICADA"
        assert cv["libro"]["radicado_numero"] == "HORUS-CUENTA-98765"
        assert (
            cv["carpeta"]["gi"] == GI and "Del robot de Horus (FOMAG)" in cv["carpeta"]["detalle"]
        )

    def test_sin_el_pantallazo_en_este_pc_la_carpeta_lo_dice(self, db, gestor, carpetas, tmp_path):
        libro, _, pantallazo = _radicar_de_mentira(db, gestor, tmp_path, con_pantallazo=False)
        assert libro.numero_radicado == GI
        soportes = [p.name for p in (carpetas / GI / "SOPORTES").iterdir()]
        assert len(soportes) == 1 and soportes[0].endswith("HUS0000580849.pdf")
        cv = rv.como_va(db, libro)
        assert "El pantallazo quedó en el PC del robot" in cv["carpeta"]["detalle"]
        assert str(pantallazo) in cv["carpeta"]["detalle"]

    def test_un_comprobante_que_no_es_un_pantallazo_no_se_copia(
        self, db, gestor, carpetas, tmp_path
    ):
        """La ruta del comprobante la manda el PC. La carpeta del GI baja en un ZIP:
        no puede servir para sacar del equipo un archivo que no sea un pantallazo."""
        libro = _fomag_lista(db)
        r = rv.pedir_al_robot(db, libro, gestor, GI)
        _el_pc_la_toma(db, r["trabajo_id"])
        tomada = svc.reclamar_una(db, "FOMAG", equipo="PC-CARTERA")
        secreto = tmp_path / "claves.env"
        secreto.write_text("CLAVE=no-debe-salir", encoding="utf-8")
        svc.confirmar_radicada(db, tomada["radicacion_id"], "HORUS-2", str(secreto), "")
        soportes = list((carpetas / GI / "SOPORTES").iterdir())
        assert [p.name for p in soportes if p.name.endswith("HUS0000580849.pdf")]
        assert all(b"no-debe-salir" not in p.read_bytes() for p in soportes)
        cv = rv.como_va(db, libro)
        assert "no es un pantallazo de tamaño normal y no se copió" in cv["carpeta"]["detalle"]

    @pytest.mark.parametrize(
        "nombre,peso,sirve",
        [
            ("guardado.png", 10, True),
            ("guardado.JPG", 10, True),
            ("claves.env", 10, False),
            ("respuesta.pdf", 10, False),
            ("enorme.png", rv.PESO_MAXIMO_DEL_PANTALLAZO + 1, False),
        ],
    )
    def test_que_cuenta_como_pantallazo(self, tmp_path, nombre, peso, sirve):
        ruta = tmp_path / nombre
        ruta.write_bytes(b"\0" * peso)
        assert rv.es_un_pantallazo(ruta) is sirve

    def test_la_de_radicar_respuestas_no_toca_el_gi_ni_la_carpeta(self, db, gestor, carpetas):
        """La corrida de siempre no trae GI: la glosa queda como la dejaba el robot."""
        libro = _fomag_lista(db)
        svc.encolar(db, [libro.id])
        db.add(
            TrabajoBotRecord(
                bot_id="fomag-radicar",
                parametros=json.dumps({"limite": "1"}),
                pedido_por=gestor.email,
                estado="RECLAMADO",
                equipo="PC-CARTERA",
            )
        )
        db.commit()
        tomada = svc.reclamar_una(db, "FOMAG", equipo="PC-CARTERA")
        svc.confirmar_radicada(db, tomada["radicacion_id"], "HORUS-1", "", "")
        db.refresh(libro)
        assert libro.workflow_state == "RADICADA_EN_EPS" and libro.numero_radicado is None
        assert "CARPETA_GI" not in _acciones(db, libro.id)
        assert not carpetas.exists()

    def _dudosa(self, db, gestor):
        """El robot oprimió el ✓ y no pudo confirmar: la fila queda dudosa (VERIFICAR_MANUAL),
        como la HUS0000580849 el 27-11-2026 (trabajo #51)."""
        libro = _fomag_lista(db)
        r = rv.pedir_al_robot(db, libro, gestor, GI)
        _el_pc_la_toma(db, r["trabajo_id"])
        tomada = svc.reclamar_una(db, "FOMAG", equipo="PC-CARTERA")
        svc.marcar_en_portal(db, tomada["radicacion_id"])
        svc.marcar_fallida(db, tomada["radicacion_id"], "Se envió y no se pudo confirmar")
        return libro, tomada["radicacion_id"]

    def test_si_la_verifico_una_persona_no_dice_que_la_radico_el_robot(self, db, gestor, carpetas):
        """27-11-2026: el robot no la pudo radicar y Yesid la radicó él en Horus. Con «Sí
        quedó», la glosa dice que lo verificó él, no «Radicada por el robot»."""
        libro, rid = self._dudosa(db, gestor)
        svc.resolver_verificacion(db, rid, True, gestor.email, "FOMAG-17590465")
        db.refresh(libro)
        assert libro.workflow_state == "RADICADA_EN_EPS" and libro.numero_radicado == GI
        assert libro.radicado_observacion.startswith("Quedó radicada en Horus (FOMAG): lo verificó")
        assert gestor.email in libro.radicado_observacion
        assert "radicado FOMAG-17590465" in libro.radicado_observacion
        assert "Radicada por el robot" not in libro.radicado_observacion
        fila = db.query(AuditLogRecord).filter_by(accion="CARPETA_GI").one()
        assert "Lo verificó" in fila.detalle and "Del robot" not in fila.detalle

    def test_si_dijo_no_quedo_y_despues_la_radico_el_robot_dice_el_robot(
        self, db, gestor, carpetas, tmp_path
    ):
        """17-12-2026, HUS0000585876 (FOMAG): Yesid oprimió «No quedó», la glosa volvió a la
        cola y el robot la radicó (trabajo #73). El motor anotó «Lo verificó <Yesid>… el
        robot no la pudo confirmar», porque el «No quedó» lo dejó en `verificado_por`. La
        radicó el robot, y así se dice. Quien dijo que no quedó queda en el motivo."""
        libro, rid = self._dudosa(db, gestor)
        svc.resolver_verificacion(db, rid, False, gestor.email)
        fila = db.get(RadicacionEpsRecord, rid)
        assert fila.estado == RAD_PENDIENTE
        assert fila.verificado_por is None and fila.verificado_en is None
        assert fila.ultimo_error.startswith(
            "Verificado a mano: no quedó radicada. Vuelve a la cola. Lo dijo "
        )
        assert gestor.email in fila.ultimo_error
        # La corrida dudosa terminó en el PC; la ventana la vuelve a pedir, el PC la toma y
        # Horus confirma.
        for corrida in db.query(TrabajoBotRecord).all():
            corrida.estado = "TERMINADO"
        db.commit()
        r = rv.pedir_al_robot(db, libro, gestor, GI)
        _el_pc_la_toma(db, r["trabajo_id"])
        tomada = svc.reclamar_una(db, "FOMAG", equipo="PC-CARTERA")
        assert tomada["radicacion_id"] == rid
        svc.marcar_en_portal(db, rid)
        pantallazo = tmp_path / "evidencias" / "HUS580849_20261217_082101.png"
        pantallazo.parent.mkdir(parents=True)
        pantallazo.write_bytes(PNG)
        svc.confirmar_radicada(
            db, rid, "FOMAG-17803868", str(pantallazo), hashlib.sha256(PNG).hexdigest()
        )
        db.refresh(libro)
        assert libro.numero_radicado == GI
        assert libro.radicado_observacion.startswith("Radicada por el robot en Horus (FOMAG) el ")
        assert "Lo verificó" not in libro.radicado_observacion
        assert "radicado FOMAG-17803868" in libro.radicado_observacion
        carpeta = db.query(AuditLogRecord).filter_by(accion="CARPETA_GI").one()
        assert "Del robot de Horus (FOMAG)" in carpeta.detalle
        assert "Lo verificó" not in carpeta.detalle

    def test_si_ya_la_marco_radicada_con_su_gi_no_se_repite(
        self, db, gestor, carpetas, monkeypatch
    ):
        """Si la persona ya la marcó radicada y armó la carpeta de ese GI («¿La radicó usted
        a mano?»), «Sí quedó» deja el libro radicado sin volver a marcarla ni repetir la
        carpeta: lo que escribió la persona se queda."""
        libro, rid = self._dudosa(db, gestor)
        libro.workflow_state = "RADICADA_EN_EPS"
        libro.numero_radicado = "FOMAG-17590465"
        libro.radicado_observacion = f"Radicada a mano en Horus | {GI}"
        db.commit()

        def _no_se_llama(*_a, **_k):
            raise AssertionError("no se repite la carpeta del GI")

        monkeypatch.setattr(cg, "agregar_a_la_carpeta", _no_se_llama)
        svc.resolver_verificacion(db, rid, True, gestor.email, "FOMAG-17590465")
        db.refresh(libro)
        assert libro.radicado_observacion == f"Radicada a mano en Horus | {GI}"
        assert libro.numero_radicado == "FOMAG-17590465"
        assert _acciones(db, libro.id)[-1] == "CARPETA_GI_YA_ESTABA"
        assert db.get(RadicacionEpsRecord, rid).estado == "RADICADA"

    def test_si_la_carpeta_falla_la_confirmacion_del_robot_no_se_cae(
        self, db, gestor, carpetas, tmp_path, monkeypatch
    ):
        def _disco_lleno(*_a, **_k):
            raise OSError(28, "No space left on device")

        monkeypatch.setattr(cg, "agregar_a_la_carpeta", _disco_lleno)
        libro, _, _ = _radicar_de_mentira(db, gestor, tmp_path)
        assert libro.workflow_state == "RADICADA_EN_EPS" and libro.numero_radicado == GI
        assert _acciones(db, libro.id)[-1] == "CARPETA_GI_FALLIDA"
        fila = db.query(AuditLogRecord).filter_by(accion="CARPETA_GI_FALLIDA").one()
        assert "Carpeta del GI" in fila.detalle


# ═══════════════════════════════════════════════════════════════════════
#  5 · Si hay un PC escuchando
# ═══════════════════════════════════════════════════════════════════════


def test_el_umbral_del_pc_es_el_de_la_pantalla_de_bots():
    from app.api.routers import bots

    assert rv.SEGUNDOS_SIN_LATIDO == bots.SEGUNDOS_PARA_DARLO_POR_APAGADO


def test_dice_si_hay_un_pc_escuchando(db):
    assert rv.hay_un_pc(db) is False
    db.add(
        AgentePCRecord(
            equipo="PC-VIEJO", ultima_consulta=datetime.now(timezone.utc) - timedelta(minutes=5)
        )
    )
    db.commit()
    assert rv.hay_un_pc(db) is False
    db.add(AgentePCRecord(equipo="PC-CARTERA", ultima_consulta=datetime.now(timezone.utc)))
    db.commit()
    assert rv.hay_un_pc(db) is True


def test_la_glosa_12_no_encuentra_la_corrida_de_la_123(db):
    db.add(
        TrabajoBotRecord(
            bot_id="fomag-radicar",
            parametros=json.dumps({"limite": "1", "glosa_id": "123", "gi": GI}),
        )
    )
    db.commit()
    assert rv._corrida_de_la_glosa(db, "fomag-radicar", 12) is None
    assert rv._corrida_de_la_glosa(db, "fomag-radicar", 123) is not None


# ═══════════════════════════════════════════════════════════════════════
#  6 · Las rutas de la ventana y la ficha de la Bandeja
# ═══════════════════════════════════════════════════════════════════════


@pytest.fixture
def como(db):
    from app.api.deps import get_usuario_actual
    from app.main import app

    quien = {"u": None}
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_usuario_actual] = lambda: quien["u"]

    def _como(usuario):
        quien["u"] = usuario
        return TestClient(app)

    try:
        yield _como
    finally:
        app.dependency_overrides.clear()


class TestLasRutas:
    def test_pedir_y_ver_como_va(self, db, gestor, como):
        libro = _fomag_lista(db)
        c = como(gestor)
        r = c.post(f"/glosas/{libro.id}/radicar-con-el-robot", json={"consecutivo": GI})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["gi"] == GI and d["como_va"]["corrida"]["estado"] == "PENDIENTE"
        v = c.get(f"/glosas/{libro.id}/robot")
        assert v.status_code == 200 and v.json()["como_va"]["corrida"]["id"] == d["trabajo_id"]

    def test_el_ensayo_por_la_ruta(self, db, gestor, como):
        libro = _fomag_lista(db)
        r = como(gestor).post(f"/glosas/{libro.id}/radicar-con-el-robot", json={"ensayo": True})
        assert r.status_code == 200 and r.json()["ensayo"] is True

    def test_lo_que_no_se_puede_vuelve_con_su_motivo(self, db, gestor, como):
        libro = _fomag_lista(db)
        c = como(gestor)
        assert (
            c.post(
                f"/glosas/{libro.id}/radicar-con-el-robot", json={"consecutivo": "33"}
            ).status_code
            == 400
        )
        c.post(f"/glosas/{libro.id}/radicar-con-el-robot", json={"consecutivo": GI})
        r = c.post(f"/glosas/{libro.id}/radicar-con-el-robot", json={"consecutivo": GI})
        assert r.status_code == 409 and r.json()["detail"]["motivo"] == "YA_CORRE"

    def test_sin_robot_no_hay_como_va(self, db, gestor, como):
        g = _libro(db, eps="COOSALUD EPS", auditor_email=gestor.email)
        assert como(gestor).get(f"/glosas/{g.id}/robot").status_code == 404

    def test_la_glosa_de_otro_gestor_no(self, db, gestor, como):
        libro = _fomag_lista(db, auditor_email="otro@prueba.local")
        r = como(gestor).post(f"/glosas/{libro.id}/radicar-con-el-robot", json={"consecutivo": GI})
        assert r.status_code == 403
        assert db.query(TrabajoBotRecord).count() == 0

    def test_la_ficha_de_la_bandeja_trae_el_robot(self, db, gestor, como):
        libro = _fomag_lista(db)
        f = como(gestor).get(f"/bandeja-glosas/{libro.id}").json()
        assert f["canal"]["modo"] == "ROBOT" and f["canal"]["portal"] == "FOMAG"
        assert f["canal"]["robot"]["bot_id"] == "fomag-radicar"
        assert f["canal"]["texto"] == "" and f["correo_de_respuesta"] is None
