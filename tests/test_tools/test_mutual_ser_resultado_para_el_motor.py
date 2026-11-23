"""El robot de MUTUAL le dice al motor cómo quedó cada factura (06-11-2026, entrega 2).

Yesid, 06-11-2026: el sistema debe distinguir «Preparado, En revisión, Pendiente de
autorización, En ejecución, Enviado, Enviado parcialmente, Bloqueado por el
portal, Error, Pendiente de comprobación»; «No declares enviada una factura sin
evidencia verificable»; y la revisión previa desde la entidad única: «Cargar
archivos. Seleccionar facturas. Ejecutar la revisión previa. Identificar glosas
bloqueadas… códigos sin texto. Comparar con DGH».

Se prueba:
- cada desenlace del robot con su estado y su regla del buzón, con los mensajes
  de verdad del robot;
- la revisión previa con el libro de Cartera (la hoja I del export de DGH, sin
  textos), y la comparación con DGH por valor: el 06-11, con la HUS554729, el
  portal traía 49 glosas y DGH 67 renglones por el mismo $7.883.928;
- el envío contra la copia falsa del portal (la de
  `test_responder_glosas_mutual_ser.py`): enviada parcialmente con su evidencia,
  y la nota de ajuste sin autorización;
- y de punta a punta: el robot de verdad, contra la copia del portal, hablándole
  por HTTP al motor de verdad (rutas, cola, buzón) sobre una base en memoria.
"""

from __future__ import annotations

import json
import sys
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path

import openpyxl
import pytest

from tests.test_tools import test_responder_glosas_mutual_ser as _portal

bot = _portal.bot
TEXTOS = _portal.TEXTOS
# La copia falsa de la pantalla de respuesta inicial (HUS555612: TA2901 $129.000,
# TA0201 $31.000 y TA0601 $8.000), con su navegador.
pagina = _portal.pagina
FACTURA = "HUS0000555612"


@pytest.fixture(autouse=True)
def datos_limpios(monkeypatch):
    """Cada prueba empieza sin lo de la anterior, y sin motor (como en la consola)."""
    bot._DATOS.clear()
    bot._ULTIMO_LLENADO.clear()
    for v in ("MOTOR_URL", "MOTOR_GLOSAS_URL", "AGENTE_LOTES_TOKEN"):
        monkeypatch.delenv(v, raising=False)
    yield
    bot._DATOS.clear()


# ── Cada desenlace, uno de los 9 estados ───────────────────────────────────


def test_cada_desenlace_del_robot_es_uno_de_los_nueve_estados():
    e = bot.estado_envio
    assert e("OK", "", {})[0] == "ENVIADA"
    assert e("OK", "", {"saltadas": 2})[0] == "ENVIADA_PARCIALMENTE"
    assert e("LLENADO_SIN_ENVIAR", "", {})[0] == "PREPARADA"
    assert e("REVISADA", "", {"glosas": 3, "bloqueadas": 3})[0] == "BLOQUEADA_POR_EL_PORTAL"
    assert e("REVISADA", "", {"glosas": 3, "llenables": 2, "bloqueadas": 1})[:2] == (
        "EN_REVISION",
        "Revisada: 2 glosa(s) se pueden contestar y 1 están bloqueadas. Faltan los textos para enviar.",
    )
    assert e("REVISADA", "", {"glosas": 3, "hay_textos": True, "sin_texto": ["TA0601"]})[:2] == (
        "EN_REVISION",
        "Faltan los textos de: TA0601.",
    )
    assert e("REVISADA", "", {"glosas": 3, "hay_textos": True})[0] == "PENDIENTE_DE_AUTORIZACION"
    # Con los mensajes de verdad del robot.
    _, _, _, motivo = bot.plan_de_respuesta(
        {
            "grupos": [
                {"items": [{"aceptado": 0, "cod_glosa": "TA0201"}]},
                {"items": [{"aceptado": 500, "cod_glosa": "TA2901"}]},
            ]
        }
    )
    casos = {
        bot._MENSAJE_PAGINA_DE_ERROR: ("BLOQUEADA_POR_EL_PORTAL", "PORTAL_BLOQUEA_AL_ROBOT"),
        bot._MENSAJE_SIN_LISTA: ("ERROR", "CHROME_FUERA_DE_LA_LISTA"),
        "no encontré HUS572027 en la lista de facturas del portal, ni consultándola con el filtro": (
            "PENDIENTE_DE_COMPROBACION",
            "FACTURA_NO_ENCONTRADA",
        ),
        "el portal no mostró «Respuesta de glosa enviada»: no se da por enviada. Mírela": (
            "PENDIENTE_DE_COMPROBACION",
            "SIN_CONFIRMACION_DEL_PORTAL",
        ),
        "el portal pide la nota de ajuste para completar el envío": (
            "PENDIENTE_DE_AUTORIZACION",
            "PIDE_NOTA_DE_AJUSTE",
        ),
        "el portal no deja llenar ninguna glosa de esta factura (AU0201: 3": (
            "BLOQUEADA_POR_EL_PORTAL",
            "GLOSAS_BLOQUEADAS",
        ),
        "no está el PDF de soporte en D:\\x (debe llamarse HUS0000572027.pdf)": (
            "ERROR",
            "SIN_PDF_DE_SOPORTE",
        ),
        "El botón de enviar la respuesta inicial siguió DESHABILITADO tras elegir el código.": (
            "ERROR",
            "ENVIO_NO_SE_HABILITA",
        ),
        "la glosa 2 es «TA0601» y el Excel no trae texto para ese código en esta factura": (
            "EN_REVISION",
            "CODIGOS_SIN_TEXTO",
        ),
        motivo: ("ERROR", "EXCEL_NO_SIRVE_PARA_LA_FACTURA"),
        # «no encontré el input del soporte» es del robot, no de la factura.
        "no encontré el input de archivo del soporte (Timeout). Volqué el": (
            "ERROR",
            "ERROR_DEL_ROBOT",
        ),
        "Timeout 30000ms exceeded.": ("ERROR", "ERROR_DEL_ROBOT"),
    }
    for detalle, (estado, regla) in casos.items():
        obtenido = e("ERROR", detalle, {})
        assert (obtenido[0], obtenido[2]) == (estado, regla), detalle
    todos = [e("ERROR", d, {}) for d in casos] + [e("OK", "", {}), e("LLENADO_SIN_ENVIAR", "", {})]
    assert {t[0] for t in todos} <= set(bot.ESTADOS_ENVIO)
    assert {t[2] for t in todos if t[2]} <= set(bot.REGLAS_ROBOT)


def test_el_resultado_para_el_motor_va_en_la_estructura_comun_del_buzon():
    bot._dato("HUS0000572027").update(
        {
            "glosas": 58,
            "llenables": 44,
            "bloqueadas": 14,
            "avisos": ["Glosa por subsanar por nota de ajuste"],
            "hay_textos": True,
            "sin_texto": ["AU5801"],
            "dgh_vs_portal": ["AU0201: DGH 14 ($100) · portal 13 ($90)"],
            "con_dgh": True,
            "valor": 3986934,
            "valor_bloqueado": 1200000,
        }
    )
    resultados = [
        {"factura": "HUS0000572027", "estado": "REVISADA", "detalle": "58 glosas en el portal"},
        {
            "factura": "HUS0000572544",
            "estado": "ERROR",
            "detalle": "no encontré HUS572544 en la lista de facturas del portal, ni…",
        },
    ]
    r = bot.resultado_para_el_motor(resultados, "revisar")
    assert (r["bot"], r["entidad"], r["modo"]) == ("mutual-responder", "MUTUAL SER EPS", "revisar")
    f1, f2 = r["facturas"]
    assert (f1["estado"], f1["glosas"], f1["bloqueadas"], f1["valor"]) == (
        "EN_REVISION",
        58,
        14,
        3986934,
    )
    assert (f2["estado"], f2["regla"]) == ("PENDIENTE_DE_COMPROBACION", "FACTURA_NO_ENCONTRADA")
    # Las reglas que de verdad se miraron en cada una: la que no se abrió no prueba
    # nada sobre sus glosas.
    assert {"GLOSAS_BLOQUEADAS", "CODIGOS_SIN_TEXTO", "DGH_DISTINTO_DEL_PORTAL"} <= set(
        f1["reglas"]
    )
    assert "GLOSAS_BLOQUEADAS" not in f2["reglas"]
    assert "PIDE_NOTA_DE_AJUSTE" not in f1["reglas"], "la revisión no pulsa ENVIAR"
    incidencias = {i["regla"]: i for i in r["incidencias"]}
    assert set(incidencias) == {
        "GLOSAS_BLOQUEADAS",
        "CODIGOS_SIN_TEXTO",
        "DGH_DISTINTO_DEL_PORTAL",
        "FACTURA_NO_ENCONTRADA",
    }
    caso = incidencias["GLOSAS_BLOQUEADAS"]["ocurrencias"][0]
    assert caso["entidad"] == "MUTUAL SER EPS" and caso["factura"] == "HUS0000572027"
    assert caso["valor"] == 1200000 and "nota de ajuste" in caso["detalle"]
    assert incidencias["DGH_DISTINTO_DEL_PORTAL"]["categoria"] == "ARCHIVO"
    for i in r["incidencias"]:
        assert set(i) == {
            "regla",
            "titulo",
            "tipo",
            "categoria",
            "gravedad",
            "recomendacion",
            "ocurrencias",
        }
    json.dumps(r)  # va por HTTP y en una línea del registro


# ── La revisión previa con el libro de Cartera ─────────────────────────────

CAB_DGH = [
    "EstadoCxCObjecion",
    "FacturaCartera.PlanBeneficio.Contrato.Entidad.NombreEntidad",
    "FacturaCartera.Factura",
    "Consecutivo",
    "ValorObjecion",
    "ListadoConceptos.ConceptoObjecion.Codigo",
    "ListadoConceptos.Oid",
    "ListadoConceptos.ServicioProductoFactura.Codigo",
    "ListadoConceptos.ValorObjecion",
    "ListadoConceptos.Observaciones",
]


def _libro_de_cartera(ruta: Path, conceptos: list[tuple]) -> Path:
    """Como el de verdad: INICIAL con un título encima, la hoja I con el export de
    DGH (ValorObjecion en 0 y el valor en ListadoConceptos.ValorObjecion) y la D de
    devoluciones, que no son glosas."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "INICIAL"
    ws.append(["ENTREGA GLOSA INICIAL"])
    ws.append(["GESTOR", "ENTIDAD", "FACTURA", "CONSECUTIVO DGH", "VALOR GLOSA", "VENCE"])
    ws.append(["G1", "U220251 - MUTUAL SER EPS", FACTURA, 1, 168000, datetime(2026, 11, 20)])
    d = wb.create_sheet("D")
    d.append(CAB_DGH)
    d.append(
        ["Confirmado", "MUTUAL SER EPS", "HUS0000999001", 9, 0, "DE1601", "D1", None, 5000, "x"]
    )
    i = wb.create_sheet("I")
    i.append(CAB_DGH)
    for codigo, oid, valor in conceptos:
        i.append(
            [
                "Confirmado",
                "MUTUAL SER EPS",
                FACTURA,
                1,
                0,
                codigo,
                oid,
                "890450",
                valor,
                "La tarifa…",
            ]
        )
    wb.save(ruta)
    return ruta


def test_el_robot_lee_el_libro_de_cartera_para_la_revision_previa(tmp_path):
    ruta = _libro_de_cartera(
        tmp_path / "GLOSAS_Y_DEVOLUCIONES_06_NOVIEMBRE.xlsx",
        [("TA2901", "A1", 100000), ("TA2901", "A2", 29000), ("TA0201", "B1", 31000)],
    )
    por_factura = bot.leer_excel_respuestas(ruta, para_revisar=True)
    assert set(por_factura) == {FACTURA}, "la hoja D (devoluciones) no son glosas"
    datos = por_factura[FACTURA]
    assert [(it["cod_glosa"], it["objetado"], it["detalle"]) for it in datos["items"]] == [
        ("TA2901", 100000, ""),
        ("TA2901", 29000, ""),
        ("TA0201", 31000, ""),
    ]
    assert datos["textos_por_codigo"] == {}, "un texto vacío no es un texto"
    valor, texto_unico, textos, _ = bot.plan_de_respuesta(datos)
    assert (texto_unico, textos) == ("", {})
    # Para llenar o enviar, ese libro no sirve: no trae los textos.
    with pytest.raises(SystemExit):
        bot.leer_excel_respuestas(ruta)


def test_la_revision_previa_compara_con_dgh_por_valor(pagina, tmp_path):
    """La HUS554729 (06-11): 49 glosas en el portal y 67 renglones en DGH por el mismo
    valor. Partir un concepto en dos renglones no es una diferencia; un código que
    DGH no tiene, sí."""
    pagina.evaluate("window.__bloqueadas = ['TA0201']")
    ruta = _libro_de_cartera(
        tmp_path / "libro.xlsx",
        [("TA2901", "A1", 100000), ("TA2901", "A2", 29000), ("TA0201", "B1", 31000)],
    )
    datos = bot.leer_excel_respuestas(ruta, para_revisar=True)[FACTURA]
    r = bot.revisar_factura(pagina, FACTURA, datos, tmp_path / "ev")
    assert r["estado"] == "REVISADA"
    assert "DGH contra el portal: TA0601: DGH 0 ($0) · portal 1 ($8.000)" in r["detalle"]
    assert "TA2901" not in r["detalle"].split("DGH contra el portal:")[1].split(" · mismo valor")[0]
    assert (
        "mismo valor en distinto número de renglones (DGH parte conceptos): TA2901 DGH 2 · portal 1"
        in r["detalle"]
    )
    dato = bot._DATOS[FACTURA]
    assert (dato["glosas"], dato["llenables"], dato["bloqueadas"], dato["hay_textos"]) == (
        3,
        2,
        1,
        False,
    )
    assert dato["valor"] == 168000 and dato["valor_bloqueado"] == 31000
    resultado = bot.resultado_para_el_motor([r], "revisar")
    (f,) = resultado["facturas"]
    assert f["estado"] == "EN_REVISION" and "Faltan los textos" in f["explicacion"]
    incidencias = {i["regla"]: i for i in resultado["incidencias"]}
    assert set(incidencias) == {"GLOSAS_BLOQUEADAS", "DGH_DISTINTO_DEL_PORTAL"}
    assert "CODIGOS_SIN_TEXTO" not in f["reglas"], "sin textos no se mira qué código no tiene"
    assert pagina.evaluate("window.__enviado") is None, "la revisión no envía nada"


# ── El envío, contra la copia del portal ───────────────────────────────────


def _excel_de_textos(tmp_path: Path) -> dict:
    ruta = _portal._masivo(
        tmp_path / "MASIVO MUTUAL SER.xlsx",
        [
            (FACTURA, "TA2901", 1, 129000, 0, TEXTOS["TA2901"]),
            (FACTURA, "TA0201", 2, 31000, 0, TEXTOS["TA0201"]),
            (FACTURA, "TA0601", 3, 8000, 0, TEXTOS["TA0601"]),
        ],
    )
    return bot.leer_excel_respuestas(ruta)[FACTURA]


def _soportes(tmp_path: Path) -> Path:
    carpeta = tmp_path / "soportes"
    carpeta.mkdir()
    (carpeta / f"{FACTURA}.pdf").write_bytes(b"%PDF-1.4 tramite de objecion de prueba")
    return carpeta


def test_enviada_con_glosas_bloqueadas_es_enviada_parcialmente_con_su_evidencia(pagina, tmp_path):
    pagina.evaluate("window.__bloqueadas = ['TA0201']")
    reg = bot.procesar_factura(
        pagina,
        FACTURA,
        _excel_de_textos(tmp_path),
        tmp_path / "ev",
        finalizar=True,
        soportes_dir=_soportes(tmp_path),
    )
    assert reg["estado"] == "OK", reg["detalle"]
    resultado = bot.resultado_para_el_motor([reg], "enviar")
    (f,) = resultado["facturas"]
    assert f["estado"] == "ENVIADA_PARCIALMENTE"
    assert (f["glosas"], f["llenadas"], f["bloqueadas"]) == (3, 2, 1)
    assert [Path(e).name for e in f["evidencia"]] == [
        f"{FACTURA}_cierre.pdf",
        f"{FACTURA}_cierre.png",
    ]
    assert f["evidencia_en_el_motor"] is False, "desde la consola no hay motor"
    assert {"PIDE_NOTA_DE_AJUSTE", "SIN_CONFIRMACION_DEL_PORTAL", "GLOSAS_BLOQUEADAS"} <= set(
        f["reglas"]
    )
    assert [i["regla"] for i in resultado["incidencias"]] == ["GLOSAS_BLOQUEADAS"]


def test_si_pide_la_nota_sin_autorizacion_queda_pendiente_de_autorizacion(pagina, tmp_path):
    pagina.evaluate("window.__pide_nota = true")
    reg = bot.procesar_factura(
        pagina,
        FACTURA,
        _excel_de_textos(tmp_path),
        tmp_path / "ev",
        finalizar=True,
        soportes_dir=_soportes(tmp_path),
    )
    assert reg["estado"] == "ERROR"
    (f,) = bot.resultado_para_el_motor([reg], "enviar")["facturas"]
    assert (f["estado"], f["regla"]) == ("PENDIENTE_DE_AUTORIZACION", "PIDE_NOTA_DE_AJUSTE")
    assert f["evidencia"] == [] and f["sin_nota_de_ajuste"] is None


def test_con_su_autorizacion_queda_quien_y_cuando_escogio_sin_nota(pagina, tmp_path, monkeypatch):
    monkeypatch.setenv("USERNAME", "CARTERA")
    pagina.evaluate("window.__pide_nota = true")
    reg = bot.procesar_factura(
        pagina,
        FACTURA,
        _excel_de_textos(tmp_path),
        tmp_path / "ev",
        finalizar=True,
        soportes_dir=_soportes(tmp_path),
        sin_nota_de_ajuste=True,
    )
    assert reg["estado"] == "OK", reg["detalle"]
    (f,) = bot.resultado_para_el_motor([reg], "enviar")["facturas"]
    assert f["estado"] == "ENVIADA"
    assert f["sin_nota_de_ajuste"]["usuario"] == "CARTERA"
    assert datetime.strptime(f["sin_nota_de_ajuste"]["hora"], "%d/%m/%Y %H:%M:%S")


# ── Hablarle al motor ──────────────────────────────────────────────────────


class _Recibe(BaseHTTPRequestHandler):
    """Un motor de mentiras que anota lo que le llega."""

    llegadas: list = []

    def _contestar(self, estado: int, cuerpo: bytes, tipo: str = "application/json") -> None:
        self.send_response(estado)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def do_GET(self):  # noqa: N802
        self.llegadas.append(("GET", self.path, self.headers.get("X-Agente-Token"), b""))
        self._contestar(200, b"PK libro", "application/octet-stream")

    def do_POST(self):  # noqa: N802
        largo = int(self.headers.get("Content-Length") or 0)
        cuerpo = self.rfile.read(largo)
        self.llegadas.append(("POST", self.path, self.headers.get("X-Agente-Token"), cuerpo))
        self._contestar(200, b'{"ok": true}')

    def log_message(self, *args):
        pass


@pytest.fixture
def motor_de_mentiras(monkeypatch):
    _Recibe.llegadas = []
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), _Recibe)
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    monkeypatch.setenv("MOTOR_URL", f"http://127.0.0.1:{servidor.server_address[1]}/")
    monkeypatch.setenv("AGENTE_LOTES_TOKEN", "llave-de-prueba")
    yield _Recibe.llegadas
    servidor.shutdown()
    servidor.server_close()


def test_el_robot_baja_el_libro_sube_la_evidencia_y_avisa(motor_de_mentiras, tmp_path, capsys):
    ruta = bot.libro_del_motor(7, tmp_path / "ev")
    assert ruta.name == "libro_del_proceso_7.xlsx" and ruta.read_bytes() == b"PK libro"
    pdf = tmp_path / f"{FACTURA}_cierre.pdf"
    pdf.write_bytes(b"%PDF-1.4 aviso")
    assert bot.subir_evidencia(FACTURA, pdf) is True
    resultado = {"bot": "mutual-responder", "facturas": [{"factura": FACTURA}], "incidencias": []}
    assert bot.informar_al_motor(resultado) is True
    (libro, evidencia, aviso) = motor_de_mentiras
    assert libro[:3] == ("GET", "/entrada-unica/agente/procesos/7/libro", "llave-de-prueba")
    assert evidencia[1] == "/entrada-unica/agente/evidencias" and evidencia[2] == "llave-de-prueba"
    assert (
        b'name="factura"\r\n\r\nHUS0000555612' in evidencia[3] and b"%PDF-1.4 aviso" in evidencia[3]
    )
    assert aviso[1] == "/entrada-unica/agente/resultados" and json.loads(aviso[3]) == resultado
    # Y deja la línea en el registro, por si la llamada no llegó.
    linea = [x for x in capsys.readouterr().out.splitlines() if x.startswith("RESULTADO_BOT ")]
    assert len(linea) == 1 and json.loads(linea[0][len("RESULTADO_BOT ") :]) == resultado


def test_desde_la_consola_no_hay_motor_y_se_dice(tmp_path, capsys):
    assert bot.informar_al_motor({"facturas": []}) is False
    assert "RESULTADO_BOT" not in capsys.readouterr().out
    with pytest.raises(RuntimeError, match="use --excel"):
        bot.libro_del_motor(7, tmp_path)
    pdf = tmp_path / "x.pdf"
    pdf.write_bytes(b"%PDF-1.4")
    assert bot.subir_evidencia(FACTURA, pdf) is False


def test_el_libro_del_proceso_es_solo_para_revisar(monkeypatch):
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "responder_glosas_mutual_ser.py",
            "--proceso",
            "7",
            "--solo",
            FACTURA,
            "--cdp",
            "http://127.0.0.1:9222",
        ],
    )
    monkeypatch.setattr(bot, "_exigir_playwright", lambda: None)
    with pytest.raises(SystemExit) as e:
        bot.main()
    assert e.value.code == 2


def test_la_tarjeta_pide_el_excel_o_el_proceso_y_el_proceso_solo_para_revisar():
    from app.services import bots_hus

    robot = bots_hus.obtener("mutual-responder")
    base = {"solo": FACTURA, "cdp": "http://127.0.0.1:9222"}
    with pytest.raises(bots_hus.ParametrosInvalidos, match="Excel de respuestas"):
        bots_hus.armar_argumentos(robot, base)
    with pytest.raises(bots_hus.ParametrosInvalidos, match="Llene solo uno"):
        bots_hus.armar_argumentos(
            robot, {**base, "excel": "D:\\x.xlsx", "proceso": 7, "revisar": True}
        )
    with pytest.raises(bots_hus.ParametrosInvalidos, match="marque «Solo revisar antes"):
        bots_hus.armar_argumentos(robot, {**base, "proceso": 7, "finalizar": True})
    argumentos = bots_hus.armar_argumentos(robot, {**base, "proceso": 7, "revisar": True})
    assert argumentos[argumentos.index("--proceso") + 1] == "7" and "--revisar" in argumentos


# ── De punta a punta: el robot de verdad y el motor de verdad ───────────────


@pytest.fixture
def motor_de_verdad(monkeypatch):
    """El motor (rutas, cola de bots y buzón) sobre una base en memoria, atendiendo
    por HTTP en un puerto de esta máquina, como lo ve el robot en el PC."""
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from app.api.deps import get_usuario_actual
    from app.core.config import get_settings
    from app.database import Base, get_db
    from app.main import app
    from app.models.db import UsuarioRecord
    from app.services import procesos_entrada

    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    fabrica = sessionmaker(bind=engine)
    db = fabrica()
    monkeypatch.setattr(procesos_entrada, "fabrica_sesion", fabrica)
    monkeypatch.setattr(
        procesos_entrada, "lanzar", lambda pid, contenido: procesos_entrada.correr(pid, contenido)
    )
    monkeypatch.setattr(get_settings(), "agente_lotes_token", "llave-del-agente", raising=False)
    # 20-11-2026 (PN-63), Yesid: «Opciones que deben ocultarse al Gestor: Subir
    # Excel». El libro de Cartera y la revisión previa son de «Subir Excel»: los
    # hace coordinación, y al gestor el motor le contesta 403.
    coordinacion = UsuarioRecord(
        id=5, email="coord@hus.test", nombre="Coordinación", rol="COORDINADOR", activo=1
    )
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_usuario_actual] = lambda: coordinacion
    cliente = TestClient(app)

    class _Puente(BaseHTTPRequestHandler):
        def _pasar(self, metodo: str) -> None:
            largo = int(self.headers.get("Content-Length") or 0)
            cuerpo = self.rfile.read(largo) if largo else None
            r = cliente.request(
                metodo,
                self.path,
                content=cuerpo,
                headers={k: v for k, v in self.headers.items() if k.lower() != "host"},
            )
            self.send_response(r.status_code)
            self.send_header("Content-Type", r.headers.get("content-type", "application/json"))
            self.send_header("Content-Length", str(len(r.content)))
            self.end_headers()
            self.wfile.write(r.content)

        def do_GET(self):  # noqa: N802
            self._pasar("GET")

        def do_POST(self):  # noqa: N802
            self._pasar("POST")

        def log_message(self, *args):
            pass

    servidor = ThreadingHTTPServer(("127.0.0.1", 0), _Puente)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    yield cliente, db, f"http://127.0.0.1:{servidor.server_address[1]}"
    servidor.shutdown()
    servidor.server_close()
    app.dependency_overrides.clear()
    db.close()
    engine.dispose()


def test_de_punta_a_punta_subir_el_excel_revisar_en_el_portal_y_ver_el_buzon(
    pagina, motor_de_verdad, tmp_path, monkeypatch
):
    cliente, db, url = motor_de_verdad
    from app.models.db import SugerenciaRecord

    # 1. Coordinación sube el libro de Cartera (PN-63: el gestor ya no lo sube).
    libro = _libro_de_cartera(
        tmp_path / "GLOSAS_Y_DEVOLUCIONES_06_NOVIEMBRE.xlsx",
        [("TA2901", "A1", 100000), ("TA2901", "A2", 29000), ("TA0201", "B1", 31000)],
    )
    r = cliente.post(
        "/entrada-unica/procesos",
        files={
            "archivo": (
                libro.name,
                libro.read_bytes(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    pid = r.json()["id"]
    envios = cliente.get(f"/entrada-unica/procesos/{pid}/envios").json()
    assert [f["factura"] for f in envios["entidades"][0]["facturas"]] == [FACTURA]
    # 2. Pide la revisión previa de la factura de MUTUAL.
    r = cliente.post(f"/entrada-unica/procesos/{pid}/revision-previa", json={"facturas": [FACTURA]})
    assert r.status_code == 202, r.text
    # 3. El agente del PC la reclama y le pasa al robot la dirección y la llave.
    llave = {"X-Agente-Token": "llave-del-agente"}
    trabajo = cliente.post(
        "/bots/trabajos/reclamar", json={"equipo": "PC-CARTERA"}, headers=llave
    ).json()
    assert trabajo["argumentos"][trabajo["argumentos"].index("--proceso") + 1] == str(pid)
    monkeypatch.setenv("MOTOR_URL", url)
    monkeypatch.setenv("AGENTE_LOTES_TOKEN", "llave-del-agente")
    # 4. El robot: baja el libro del motor, revisa la factura en el portal (la copia,
    #    con la TA0201 bloqueada) y le dice al motor cómo quedó.
    pagina.evaluate("window.__bloqueadas = ['TA0201']")
    ruta = bot.libro_del_motor(pid, tmp_path / "ev")
    datos = bot.leer_excel_respuestas(ruta, para_revisar=True)
    revisada = bot.revisar_factura(pagina, FACTURA, datos[FACTURA], tmp_path / "ev")
    assert bot.informar_al_motor(bot.resultado_para_el_motor([revisada], "revisar")) is True
    # 5. El agente cierra el trabajo.
    cliente.post(
        f"/bots/trabajos/{trabajo['trabajo_id']}/finalizar",
        json={"exito": True, "registro": "Terminado"},
        headers=llave,
    )
    # 6. La pantalla y el buzón lo ven.
    envio = cliente.get(f"/entrada-unica/procesos/{pid}/envios").json()["entidades"][0]["facturas"][
        0
    ]["envio"]
    assert (envio["estado"], envio["nombre"], envio["en_curso"]) == (
        "EN_REVISION",
        "En revisión",
        False,
    )
    assert (envio["glosas"], envio["bloqueadas"]) == (3, 1)
    assert "Faltan los textos" in envio["explicacion"]
    db.expire_all()
    incidencias = {s.regla: s for s in db.query(SugerenciaRecord).filter_by(bot="mutual-responder")}
    assert set(incidencias) == {"GLOSAS_BLOQUEADAS", "DGH_DISTINTO_DEL_PORTAL"}
    assert incidencias["DGH_DISTINTO_DEL_PORTAL"].factura == FACTURA
    assert (
        "TA0601"
        in json.loads(incidencias["DGH_DISTINTO_DEL_PORTAL"].detalle_json)["ocurrencias"][0][
            "detalle"
        ]
    )
    historial = cliente.get(f"/entrada-unica/procesos/{pid}").json()["historial"]
    assert [e["accion"] for e in historial][-2:] == ["REVISION_PREVIA", "ROBOT"]
    # El reporte del proceso lo trae.
    from openpyxl import load_workbook

    wb = load_workbook(BytesIO(cliente.get(f"/entrada-unica/procesos/{pid}/reporte").content))
    assert [c.value for c in wb["ENVIOS"][2]][1:6:4] == [FACTURA, "En revisión"]
