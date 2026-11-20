"""El robot de MUTUAL desde «Subir Excel» (06-11-2026, entrega 2).

Yesid, 06-11-2026, sobre la tarjeta de MUTUAL: «Cargar archivos. Seleccionar
facturas. Ejecutar la revisión previa. Identificar glosas bloqueadas… Comparar
con DGH. Preparar respuestas. Solicitar autorización. Ejecutar el envío
autorizado. Guardar evidencia. Generar reporte final», y «No declares enviada una
factura sin evidencia verificable».

Se prueba con el libro de prueba de `test_entrada_unica_api` (dos facturas de
MUTUAL) y la cola de bots de verdad: lo que encola la pantalla, lo que el agente
del PC recibe, lo que el robot le dice al motor y lo que la pantalla ve después.
Ningún robot corre aquí; su parte se prueba en
`tests/test_tools/test_responder_glosas_mutual_ser.py`.
"""

from __future__ import annotations

import hashlib
import json
from io import BytesIO

import pytest
from openpyxl import load_workbook

from app.models.db import (
    AuditLogRecord,
    EnvioFacturaRecord,
    ProcesoEntradaRecord,
    SugerenciaRecord,
    TrabajoBotRecord,
)
from app.services import bots_hus
from tests.test_api import test_entrada_unica_api as _api
from tests.test_api.test_entrada_unica_api import COORD, GESTOR, _subir

# Las piezas de prueba de las rutas de la entrada única (la base en memoria y el
# cliente con el usuario que se escoja), las mismas para estas pruebas.
base = _api.base
como = _api.como

TOKEN = "token-de-prueba-entrada-unica"
LLAVE = {"X-Agente-Token": TOKEN}
F1, F2 = "HUS0000000001", "HUS0000000002"
TEXTOS = r"D:\USUARIO CARTERA\Documents\MUTUAL SER 06-11-2026\RESPUESTAS MUTUAL SER.xlsx"


@pytest.fixture(autouse=True)
def llave_del_agente(monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "agente_lotes_token", TOKEN, raising=False)


@pytest.fixture
def proceso(como):
    c = como(COORD)
    pid = _subir(c).json()["id"]
    return c, pid


def _trabajos(base):
    return base.query(TrabajoBotRecord).order_by(TrabajoBotRecord.id).all()


def _historial(c, pid):
    return c.get(f"/entrada-unica/procesos/{pid}").json()["historial"]


def _facturas(c, pid):
    d = c.get(f"/entrada-unica/procesos/{pid}/envios").json()
    return {f["factura"]: f for e in d["entidades"] for f in e["facturas"]}


def test_las_facturas_de_mutual_del_proceso_con_su_estado(proceso):
    c, pid = proceso
    d = c.get(f"/entrada-unica/procesos/{pid}/envios").json()
    assert [e["bot"] for e in d["entidades"]] == ["mutual-responder"]
    facturas = {f["factura"]: f for f in d["entidades"][0]["facturas"]}
    assert set(facturas) == {F1, F2}
    assert facturas[F1]["glosas"] == 1 and facturas[F1]["conceptos"] == 2
    assert facturas[F1]["envio"] is None, "nada se ha revisado en el portal"
    assert d["libro_guardado"] is True
    assert d["sugeridos"]["cdp"] == "http://127.0.0.1:9222"
    assert set(d["estados"]) == {
        "PREPARADA",
        "EN_REVISION",
        "PENDIENTE_DE_AUTORIZACION",
        "EN_EJECUCION",
        "ENVIADA",
        "ENVIADA_PARCIALMENTE",
        "BLOQUEADA_POR_EL_PORTAL",
        "ERROR",
        "PENDIENTE_DE_COMPROBACION",
    }


def test_la_revision_previa_encola_el_robot_con_el_libro_del_proceso(proceso, base):
    c, pid = proceso
    r = c.post(f"/entrada-unica/procesos/{pid}/revision-previa", json={"facturas": [F1, "HUS2"]})
    assert r.status_code == 202, r.text
    (t,) = _trabajos(base)
    parametros = json.loads(t.parametros)
    assert t.bot_id == "mutual-responder" and t.pedido_por == COORD.email
    assert parametros == {
        "revisar": True,
        "cdp": "http://127.0.0.1:9222",
        "facturas": f"{F1},{F2}",
        "proceso": pid,
    }
    # Lo que va a correr el agente del PC: la revisión previa, con el libro del motor.
    argumentos = bots_hus.armar_argumentos(bots_hus.obtener("mutual-responder"), parametros)
    assert "--revisar" in argumentos and argumentos[argumentos.index("--proceso") + 1] == str(pid)
    assert "--finalizar" not in argumentos and "--excel" not in argumentos
    facturas = _facturas(c, pid)
    assert facturas[F1]["envio"]["estado"] == "EN_REVISION"
    assert facturas[F1]["envio"]["en_curso"] is True
    assert facturas[F1]["envio"]["autorizado_por"] is None
    revision = [e for e in _historial(c, pid) if e["accion"] == "REVISION_PREVIA"]
    assert len(revision) == 1 and f"trabajo #{t.id}" in revision[0]["detalle"]
    assert "no trae los textos" in revision[0]["detalle"]
    # Otra vez la misma factura, con el trabajo todavía abierto: no se encola dos veces.
    r = c.post(f"/entrada-unica/procesos/{pid}/revision-previa", json={"facturas": [F1]})
    assert r.status_code == 422 and "en curso" in r.json()["detail"]
    assert len(_trabajos(base)) == 1


def test_lo_que_no_es_de_este_libro_no_se_pide(proceso, base):
    c, pid = proceso
    r = c.post(
        f"/entrada-unica/procesos/{pid}/revision-previa", json={"facturas": ["HUS0000999999"]}
    )
    assert r.status_code == 422 and "no es de una entidad con robot" in r.json()["detail"]
    r = c.post(
        f"/entrada-unica/procesos/{pid}/enviar",
        json={"factura": "HUS0000999999", "autorizo": True, "excel": TEXTOS},
    )
    assert r.status_code == 422
    assert _trabajos(base) == []


def test_enviar_necesita_la_casilla_de_autorizacion_y_los_textos(proceso, base):
    c, pid = proceso
    r = c.post(f"/entrada-unica/procesos/{pid}/enviar", json={"factura": F1, "excel": TEXTOS})
    assert r.status_code == 422 and "Autorizo el envío" in r.json()["detail"]
    r = c.post(f"/entrada-unica/procesos/{pid}/enviar", json={"factura": F1, "autorizo": True})
    assert r.status_code == 422 and "Excel con los textos" in r.json()["detail"]
    assert _trabajos(base) == [], "sin autorización no se encola nada"

    r = c.post(
        f"/entrada-unica/procesos/{pid}/enviar",
        json={
            "factura": F1,
            "autorizo": True,
            "excel": TEXTOS,
            "soportes": r"D:\USUARIO CARTERA\Downloads",
        },
    )
    assert r.status_code == 202, r.text
    (t,) = _trabajos(base)
    parametros = json.loads(t.parametros)
    assert parametros == {
        "excel": TEXTOS,
        "solo": F1,
        "finalizar": True,
        "cdp": "http://127.0.0.1:9222",
        "codigo": "RE9901",
        "soportes": r"D:\USUARIO CARTERA\Downloads",
    }
    argumentos = bots_hus.armar_argumentos(bots_hus.obtener("mutual-responder"), parametros)
    assert "--finalizar" in argumentos and "--sin-nota-de-ajuste" not in argumentos
    envio = _facturas(c, pid)[F1]["envio"]
    assert (envio["estado"], envio["autorizado_por"], envio["sin_nota_de_ajuste"]) == (
        "EN_EJECUCION",
        COORD.email,
        False,
    )
    autorizacion = [e for e in _historial(c, pid) if e["accion"] == "AUTORIZACION_ENVIO"]
    # «AUTORIZACION» a secas es la de cargar a la bandeja: la pantalla la busca así.
    assert not [e for e in _historial(c, pid) if e["accion"] == "AUTORIZACION"]
    assert len(autorizacion) == 1
    assert f"autorizó enviar la {F1}" in autorizacion[0]["detalle"]
    assert "el robot no la envía" in autorizacion[0]["detalle"]
    assert autorizacion[0]["usuario"] == COORD.email


def test_enviar_sin_la_nota_de_ajuste_es_de_una_sola_factura(proceso, base):
    """Yesid, 06-11-2026: «registrada por factura, con usuario, fecha y hora. No debe
    heredarse automáticamente a otras facturas»."""
    c, pid = proceso
    r = c.post(
        f"/entrada-unica/procesos/{pid}/enviar",
        json={"factura": F1, "autorizo": True, "excel": TEXTOS, "sin_nota_de_ajuste": True},
    )
    assert r.status_code == 202, r.text
    parametros = json.loads(_trabajos(base)[0].parametros)
    assert parametros["sin_nota_de_ajuste"] is True and parametros["solo"] == F1
    argumentos = bots_hus.armar_argumentos(bots_hus.obtener("mutual-responder"), parametros)
    assert "--sin-nota-de-ajuste" in argumentos
    assert argumentos[argumentos.index("--solo") + 1] == F1
    facturas = _facturas(c, pid)
    assert facturas[F1]["envio"]["sin_nota_de_ajuste"] is True
    assert facturas[F2]["envio"] is None, "la otra factura no hereda nada"
    detalle = next(e for e in _historial(c, pid) if e["accion"] == "AUTORIZACION_ENVIO")["detalle"]
    assert "«Enviar sin Nota de Ajuste», solo para esta factura" in detalle


def test_las_rutas_del_robot_piden_la_llave_del_agente(proceso, base):
    c, pid = proceso
    assert c.get(f"/entrada-unica/agente/procesos/{pid}/libro").status_code == 401
    r = c.get(f"/entrada-unica/agente/procesos/{pid}/libro", headers=LLAVE)
    # Es el mismo archivo que se subió: su huella es la que el motor anotó al recibirlo
    # (no se compara con otro libro armado aparte: openpyxl le pone la hora).
    assert r.status_code == 200
    assert (
        hashlib.sha256(r.content).hexdigest() == base.get(ProcesoEntradaRecord, pid).archivo_sha256
    )
    assert c.get("/entrada-unica/agente/procesos/999/libro", headers=LLAVE).status_code == 404
    assert c.post("/entrada-unica/agente/resultados", json={}).status_code == 401
    r = c.post(
        "/entrada-unica/agente/evidencias",
        data={"factura": F1},
        files={"archivo": ("x.pdf", b"%PDF-1.4", "application/pdf")},
    )
    assert r.status_code == 401


def _resultado_de_la_revision():
    """Lo que diría el robot de la revisión previa de las dos facturas (la forma de
    `resultado_para_el_motor`)."""
    reglas = [
        "FACTURA_NO_ENCONTRADA",
        "PORTAL_BLOQUEA_AL_ROBOT",
        "CHROME_FUERA_DE_LA_LISTA",
        "ERROR_DEL_ROBOT",
        "GLOSAS_BLOQUEADAS",
        "DGH_DISTINTO_DEL_PORTAL",
    ]
    return {
        "bot": "mutual-responder",
        "version": 1,
        "entidad": "MUTUAL SER EPS",
        "modo": "revisar",
        "facturas": [
            {
                "factura": F1,
                "estado": "EN_REVISION",
                "estado_robot": "REVISADA",
                "explicacion": "Revisada: 1 glosa(s) se pueden contestar y 1 están bloqueadas.",
                "detalle": "2 glosas en el portal",
                "glosas": 2,
                "llenadas": 0,
                "bloqueadas": 1,
                "valor": 20000,
                "evidencia": [],
                "regla": None,
                "reglas": reglas,
            },
            {
                "factura": F2,
                "estado": "PENDIENTE_DE_COMPROBACION",
                "estado_robot": "ERROR",
                "explicacion": "No está en la lista de pendientes del portal.",
                "detalle": "no encontré HUS2 en la lista de facturas del portal",
                "glosas": 0,
                "regla": "FACTURA_NO_ENCONTRADA",
                "reglas": reglas[:4],
            },
        ],
        "incidencias": [
            {
                "regla": "GLOSAS_BLOQUEADAS",
                "titulo": "Glosas que el portal no deja contestar",
                "tipo": "PORTAL",
                "categoria": "HUMANA",
                "gravedad": "MEDIA",
                "recomendacion": "La nota la hace facturación.",
                "ocurrencias": [
                    {
                        "entidad": "MUTUAL SER EPS",
                        "factura": F1,
                        "detalle": "1 glosa(s) bloqueada(s)",
                        "evidencia": "Zona Ser",
                    }
                ],
            },
            {
                "regla": "FACTURA_NO_ENCONTRADA",
                "titulo": "Facturas que no están en la lista de pendientes del portal",
                "tipo": "PORTAL",
                "categoria": "HUMANA",
                "gravedad": "MEDIA",
                "recomendacion": "Compruébelo en Zona Ser.",
                "ocurrencias": [
                    {
                        "entidad": "MUTUAL SER EPS",
                        "factura": F2,
                        "detalle": "no encontré",
                        "evidencia": "Zona Ser",
                    }
                ],
            },
        ],
    }


def test_de_punta_a_punta_la_cola_el_robot_y_la_pantalla(proceso, base):
    """La pantalla pide la revisión; el agente del PC la reclama; el robot le dice al
    motor cómo quedó cada factura; el agente cierra el trabajo; la pantalla y el buzón
    lo ven."""
    c, pid = proceso
    c.post(f"/entrada-unica/procesos/{pid}/revision-previa", json={"facturas": [F1, F2]})
    reclamo = c.post("/bots/trabajos/reclamar", json={"equipo": "PC-CARTERA"}, headers=LLAVE)
    assert reclamo.status_code == 200
    trabajo = reclamo.json()
    assert "--proceso" in trabajo["argumentos"] and "--revisar" in trabajo["argumentos"]
    # El robot baja el libro y, al terminar, avisa.
    assert c.get(f"/entrada-unica/agente/procesos/{pid}/libro", headers=LLAVE).status_code == 200
    r = c.post("/entrada-unica/agente/resultados", json=_resultado_de_la_revision(), headers=LLAVE)
    assert r.status_code == 200, r.text
    assert r.json()["estados"] == {"EN_REVISION": 1, "PENDIENTE_DE_COMPROBACION": 1}
    facturas = _facturas(c, pid)
    assert facturas[F1]["envio"]["en_curso"] is False, "el robot ya dijo cómo le fue"
    assert (facturas[F1]["envio"]["glosas"], facturas[F1]["envio"]["bloqueadas"]) == (2, 1)
    assert facturas[F2]["envio"]["nombre"] == "Pendiente de comprobación"
    # El agente cierra el trabajo (sin la línea: el robot ya avisó directo).
    r = c.post(
        f"/bots/trabajos/{trabajo['trabajo_id']}/finalizar",
        json={"exito": True, "registro": "[1/2] …\nTerminado"},
        headers=LLAVE,
    )
    assert r.status_code == 200
    assert _facturas(c, pid)[F1]["envio"]["estado"] == "EN_REVISION", "no se pisa con nada"
    incidencias = {s.regla for s in base.query(SugerenciaRecord).filter_by(bot="mutual-responder")}
    assert incidencias == {"GLOSAS_BLOQUEADAS", "FACTURA_NO_ENCONTRADA"}
    robot = [e for e in _historial(c, pid) if e["accion"] == "ROBOT"]
    assert robot and f"{F1} → En revisión" in robot[0]["detalle"]
    # El reporte del proceso trae cómo quedó cada factura.
    wb = load_workbook(BytesIO(c.get(f"/entrada-unica/procesos/{pid}/reporte").content))
    filas = {row[1].value: row[5].value for row in wb["ENVIOS"].iter_rows(min_row=2)}
    assert filas == {F1: "En revisión", F2: "Pendiente de comprobación"}


def test_la_tarjeta_de_bots_tambien_anota_y_el_registro_sirve_de_respaldo(como, base):
    """Lanzado desde la pantalla de Bots, sin proceso: el estado se anota igual, y si
    el robot no pudo avisar directo, la línea RESULTADO_BOT del registro alcanza."""
    c = como(COORD)
    r = c.post(
        "/bots/mutual-responder/ejecutar",
        json={
            "parametros": {
                "excel": TEXTOS,
                "solo": "HUS572027",
                "cdp": "http://127.0.0.1:9222",
                "revisar": True,
            }
        },
    )
    assert r.status_code == 200 and r.json()["encolado"] is True
    fila = base.query(EnvioFacturaRecord).one()
    assert (fila.factura, fila.estado, fila.en_curso) == ("HUS0000572027", "EN_REVISION", 1)
    tid = c.post("/bots/trabajos/reclamar", json={"equipo": "PC-CARTERA"}, headers=LLAVE).json()[
        "trabajo_id"
    ]
    resultado = {
        "bot": "mutual-responder",
        "modo": "revisar",
        "facturas": [
            {
                "factura": "HUS0000572027",
                "estado": "PENDIENTE_DE_AUTORIZACION",
                "explicacion": "Revisada y lista: falta su autorización para enviarla.",
                "glosas": 58,
                "reglas": ["ERROR_DEL_ROBOT"],
            }
        ],
        "incidencias": [],
    }
    registro = "Facturas a procesar: 1\nRESULTADO_BOT " + json.dumps(resultado) + "\n"
    c.post(
        f"/bots/trabajos/{tid}/finalizar", json={"exito": True, "registro": registro}, headers=LLAVE
    )
    base.expire_all()
    fila = base.query(EnvioFacturaRecord).one()
    assert (fila.estado, fila.en_curso, fila.glosas) == ("PENDIENTE_DE_AUTORIZACION", 0, 58)


def test_si_el_robot_se_cae_enviando_queda_por_comprobar(como, base):
    c = como(COORD)
    c.post(
        "/bots/mutual-responder/ejecutar",
        json={
            "parametros": {
                "excel": TEXTOS,
                "solo": "HUS572027",
                "cdp": "http://127.0.0.1:9222",
                "finalizar": True,
            }
        },
    )
    tid = c.post("/bots/trabajos/reclamar", json={"equipo": "PC-CARTERA"}, headers=LLAVE).json()[
        "trabajo_id"
    ]
    c.post(
        f"/bots/trabajos/{tid}/finalizar",
        json={"exito": False, "registro": "Traceback…", "error": "El bot terminó con código 1"},
        headers=LLAVE,
    )
    base.expire_all()
    fila = base.query(EnvioFacturaRecord).one()
    assert fila.estado == "PENDIENTE_DE_COMPROBACION" and "no se sabe si salió" in fila.explicacion
    assert fila.autorizado_por == COORD.email
    error = base.query(SugerenciaRecord).filter_by(regla="ERROR_DEL_ROBOT").one()
    assert error.categoria == "CODIGO" and error.factura == "HUS0000572027"


def test_cancelar_desde_bots_devuelve_la_revision_a_como_estaba(como, base):
    c = como(COORD)
    c.post(
        "/bots/mutual-responder/ejecutar",
        json={
            "parametros": {
                "excel": TEXTOS,
                "solo": "HUS572027",
                "cdp": "http://127.0.0.1:9222",
                "revisar": True,
            }
        },
    )
    assert base.query(EnvioFacturaRecord).count() == 1
    assert c.post("/bots/mutual-responder/cancelar").status_code == 200
    base.expire_all()
    assert base.query(EnvioFacturaRecord).count() == 0, "nunca se revisó: no queda un estado falso"
    cancelado = (
        base.query(AuditLogRecord).filter_by(tabla="envios_factura", accion="CANCELADO").one()
    )
    assert "se canceló antes de empezar: no se tocó nada en el portal" in cancelado.detalle


def test_la_evidencia_del_envio_queda_en_el_motor_y_se_baja(proceso, base):
    c, pid = proceso
    c.post(
        f"/entrada-unica/procesos/{pid}/enviar",
        json={"factura": F1, "autorizo": True, "excel": TEXTOS},
    )
    pdf = b"%PDF-1.4 aviso: Respuesta de glosa enviada a mutualser"
    r = c.post(
        "/entrada-unica/agente/evidencias",
        data={"factura": F1},
        files={"archivo": (f"{F1}_cierre.pdf", pdf, "application/pdf")},
        headers=LLAVE,
    )
    assert r.status_code == 200, r.text
    r = c.post(
        "/entrada-unica/agente/evidencias",
        data={"factura": F1},
        files={"archivo": ("foto.png", b"\x89PNG", "image/png")},
        headers=LLAVE,
    )
    assert r.status_code == 422, "solo el PDF del aviso"
    envio = _facturas(c, pid)[F1]["envio"]
    assert envio["evidencia_en_el_motor"] is True
    r = c.get(f"/entrada-unica/envios/{envio['id']}/evidencia")
    assert r.status_code == 200 and r.content == pdf
    assert r.headers["content-type"] == "application/pdf"
    historia = c.get(f"/entrada-unica/envios/{envio['id']}").json()["historial"]
    assert [h["accion"] for h in historia][:2] == ["EVIDENCIA", "AUTORIZADO"]


def test_el_gestor_no_ve_ni_pide_en_los_procesos(proceso, como):
    """20-11-2026 (PN-63): «Subir Excel» ya no es del gestor, ni lo de sus procesos."""
    from app.api.deps import NO_ES_DEL_GESTOR

    _, pid = proceso
    gestor = como(GESTOR)
    r = gestor.get(f"/entrada-unica/procesos/{pid}/envios")
    assert r.status_code == 403 and r.json()["detail"] == NO_ES_DEL_GESTOR
    r = gestor.post(f"/entrada-unica/procesos/{pid}/revision-previa", json={"facturas": [F1]})
    assert r.status_code == 403
    assert como(COORD).get(f"/entrada-unica/procesos/{pid}/envios").status_code == 200
