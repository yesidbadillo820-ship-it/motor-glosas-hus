"""Subir el Excel de respuestas desde «Radicar en portales» (07-10-2026).

Yesid: «debería tener una opción donde se suba el Excel como se hace y desde
esas respuestas las suba al sistema». La cola de lotes (COOSALUD y SIMED)
existía desde julio, pero ninguna pantalla subía el Excel. Aquí queda sellado:

- el piloto de una factura (la regla del repo: nunca un cargue masivo sin
  piloto), y que un agente viejo, que no sabe de pilotos, nunca reciba uno;
- «Subir el resto» sin volver a subir el archivo;
- que el comando que arma el agente sea uno que los robots de verdad aceptan
  (el de SIMED paraba en el acto: «unrecognized arguments: --hoja»);
- que el lote de SIMED case con lo que reporta su robot;
- la cadena completa: la pantalla sube el Excel, el agente de bots lo toma,
  corre el robot y la pantalla ve cómo quedó cada factura.

Todo con datos armados para la prueba: ningún dato de pacientes.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import threading
from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import LoteRecord, UsuarioRecord
from app.services import lotes_service, perfiles_lote
from tests.asignaciones_de_prueba import asignar
from tests.test_services.test_lotes_service import excel_bytes

RAIZ = Path(__file__).resolve().parent.parent.parent
TOOLS = RAIZ / "tools"
TOKEN = "token-de-prueba-excel"
HTML = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")


def _cargar(nombre: str):
    """Un script de tools/ como módulo, sin dejar tools/ en sys.path."""
    if nombre in sys.modules:
        return sys.modules[nombre]
    spec = importlib.util.spec_from_file_location(nombre, TOOLS / f"{nombre}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nombre] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


@pytest.fixture
def cliente(db_session, monkeypatch):
    from app.api.deps import get_usuario_actual
    from app.api.routers.bots import OCUPADO
    from app.api.routers.lotes import ULTIMO_RECHAZO
    from app.core.config import get_settings
    from app.main import app

    monkeypatch.setattr(get_settings(), "agente_lotes_token", TOKEN, raising=False)
    ULTIMO_RECHAZO.clear()
    OCUPADO.clear()
    u = UsuarioRecord(id=1, email="auditor@hus.gov.co", nombre="A", rol="AUDITOR", activo=1)
    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: u
    # PN-65: el gestor sube las respuestas de SUS facturas (las de los Excel de prueba).
    asignar(db_session, u.email, ["HUS100", "HUS200", "HUS0000452150", "HUS0000460001"])
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    OCUPADO.clear()


def _subir(cliente, contenido: bytes | None = None, **data):
    payload = {"pagador": "COOSALUD", "hoja": "BASE", "incluir_calidad": "false"}
    payload.update(data)
    return cliente.post(
        "/lotes/",
        files={
            "archivo": ("respuestas.xlsx", contenido or excel_bytes(), "application/octet-stream")
        },
        data=payload,
    )


def _agente(cliente, ruta, cuerpo):
    return cliente.post(ruta, json=cuerpo, headers={"X-Agente-Token": TOKEN})


def _excel_simed() -> bytes:
    """El Excel de respuestas del Dispensario: una fila por objeción."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Respuestas Glosa"
    ws.append(["Factura", "# Objecion", "Valor Aceptado", "Detalle Respuesta"])
    ws.append(["HUS0000452150", 1, 0, "Se sustenta con la historia clínica."])
    ws.append(["HUS0000452150", 2, 0, "Tarifa pactada en el contrato."])
    ws.append(["HUS0000460001", 1, 0, "Soporte adjunto en el expediente."])
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ─── El piloto ───────────────────────────────────────────────────────────


class TestElPiloto:
    def test_el_piloto_lleva_una_sola_factura_la_mas_chica(self, cliente):
        r = _subir(cliente, piloto="true")
        assert r.status_code == 201, r.text
        lote = r.json()
        # HUS100 y HUS200 tienen 2 glosas para responder cada una (la de
        # calidad de HUS200 queda fuera): empatan y gana la primera.
        assert lote["solo_factura"] == "HUS100"
        assert lote["total_facturas"] == 1
        assert lote["total_glosas"] == 2
        detalle = cliente.get(f"/lotes/{lote['id']}").json()
        assert [f["factura"] for f in detalle["facturas"]] == ["HUS100"]

    def test_sin_la_casilla_van_todas(self, cliente):
        lote = _subir(cliente).json()
        assert lote["solo_factura"] is None
        assert lote["total_facturas"] == 2

    def test_una_factura_solo_de_calidad_no_sirve_de_piloto(self):
        """El robot deja abiertas las de calidad: con esa de piloto no haría
        nada en el portal, y el piloto no probaría nada."""
        F = perfiles_lote.FacturaLote
        facturas = {
            "HUS001": F(grupos=0, glosas=0, calidad=3, requiere_soporte=False),
            "HUS900": F(grupos=4, glosas=4, calidad=0, requiere_soporte=False),
            "HUS500": F(grupos=1, glosas=1, calidad=0, requiere_soporte=False),
        }
        assert lotes_service.factura_del_piloto(facturas) == "HUS500"

    def test_si_todas_son_de_calidad_igual_sale_una(self):
        F = perfiles_lote.FacturaLote
        facturas = {"HUS2": F(0, 0, 1, False), "HUS1": F(0, 0, 2, False)}
        assert lotes_service.factura_del_piloto(facturas) == "HUS1"

    def test_el_agente_recibe_la_factura_del_piloto(self, cliente):
        _subir(cliente, piloto="true")
        r = _agente(cliente, "/agente/lotes/tareas/reclamar", {"agente": "PC1", "piloto": True})
        assert r.status_code == 200, r.text
        assert r.json()["solo"] == "HUS100"

    def test_un_agente_viejo_nunca_recibe_un_piloto(self, cliente):
        """Un agente abierto antes del piloto no sabe leer `solo`: si lo
        recibiera, subiría TODAS las facturas del Excel."""
        _subir(cliente, piloto="true")
        r = _agente(cliente, "/agente/lotes/tareas/reclamar", {"agente": "PC-viejo"})
        assert r.status_code == 204
        # El piloto sigue ahí para el agente nuevo.
        r = _agente(cliente, "/agente/lotes/tareas/reclamar", {"agente": "PC1", "piloto": True})
        assert r.status_code == 200

    def test_un_agente_viejo_sigue_recibiendo_los_lotes_completos(self, cliente):
        _subir(cliente, piloto="true")
        completo = _subir(cliente).json()
        r = _agente(cliente, "/agente/lotes/tareas/reclamar", {"agente": "PC-viejo"})
        assert r.status_code == 200
        assert r.json()["lote_id"] == completo["id"]
        assert r.json()["solo"] is None

    def test_las_fechas_del_lote_llevan_su_zona(self, cliente):
        lote = _subir(cliente).json()
        assert lote["creado_en"].endswith("+00:00")


class TestSubirElResto:
    def _piloto_terminado(self, cliente, estado: str = "OK", exito: bool = True) -> dict:
        piloto = _subir(cliente, piloto="true").json()
        t = _agente(cliente, "/agente/lotes/tareas/reclamar", {"agente": "PC1", "piloto": True})
        tarea_id = t.json()["tarea_id"]
        r = _agente(
            cliente,
            f"/agente/lotes/tareas/{tarea_id}/completar",
            {
                "exito": exito,
                "resultados": [{"factura": "HUS100", "estado": estado, "detalle": "x"}],
                "error": None if exito else "El bot terminó con código 1",
            },
        )
        assert r.status_code == 200, r.text
        return piloto

    def test_el_resto_lleva_todo_el_excel_sin_volver_a_subirlo(self, cliente):
        piloto = self._piloto_terminado(cliente)
        r = cliente.post(f"/lotes/{piloto['id']}/resto")
        assert r.status_code == 201, r.text
        resto = r.json()
        assert resto["solo_factura"] is None
        assert resto["total_facturas"] == 2
        assert resto["nombre_archivo"] == "respuestas.xlsx"
        assert resto["estado"] == "EN_COLA"

    def test_no_se_manda_el_resto_antes_de_que_termine_el_piloto(self, cliente):
        piloto = _subir(cliente, piloto="true").json()
        r = cliente.post(f"/lotes/{piloto['id']}/resto")
        assert r.status_code == 409
        assert "no ha terminado" in r.json()["detail"]

    def test_un_piloto_fallido_no_deja_mandar_el_resto(self, cliente):
        piloto = self._piloto_terminado(cliente, estado="ERROR", exito=False)
        r = cliente.post(f"/lotes/{piloto['id']}/resto")
        assert r.status_code == 409
        assert "error" in r.json()["detail"]

    def test_un_piloto_con_pendientes_si_deja_seguir(self, cliente):
        """Terminó, pero la factura quedó por revisar: lo decide el auditor
        con la casilla «Ya revisé en el portal…»."""
        piloto = self._piloto_terminado(cliente, estado="PENDIENTE_PDX")
        assert cliente.get(f"/lotes/{piloto['id']}").json()["estado"] == "COMPLETADO_CON_PENDIENTES"
        assert cliente.post(f"/lotes/{piloto['id']}/resto").status_code == 201

    def test_dos_clics_no_encolan_dos_veces_el_resto(self, cliente):
        piloto = self._piloto_terminado(cliente)
        primero = cliente.post(f"/lotes/{piloto['id']}/resto").json()
        r = cliente.post(f"/lotes/{piloto['id']}/resto")
        assert r.status_code == 409
        assert f"#{primero['id']}" in r.json()["detail"]

    def test_un_lote_completo_no_tiene_resto(self, cliente):
        lote = _subir(cliente).json()
        r = cliente.post(f"/lotes/{lote['id']}/resto")
        assert r.status_code == 409
        assert "no es un piloto" in r.json()["detail"]

    def test_lote_que_no_existe(self, cliente):
        assert cliente.post("/lotes/9999/resto").status_code == 404


# ─── Lo que el agente le manda al robot ─────────────────────────────────


def _robot_acepta(bot: str, comando: list[str], tmp_path, monkeypatch) -> None:
    """Corre el `main()` real del robot con ese comando y lo detiene justo
    después de leer las opciones, antes de abrir el navegador. Si el robot no
    acepta alguna opción, argparse sale con código 2 y la prueba falla."""
    mod = _cargar(bot)

    class Acepto(Exception):
        pass

    def parar():
        raise Acepto

    monkeypatch.setattr(mod, "_exigir_playwright", parar)
    monkeypatch.setattr(sys, "argv", comando[1:])
    antes = list(mod.logger.handlers)
    try:
        with pytest.raises(Acepto):
            mod.main()
    finally:
        for h in mod.logger.handlers[:]:
            if h not in antes:
                h.close()
                mod.logger.removeHandler(h)


class TestElComandoQueRecibeElRobot:
    TAREA = {
        "tarea_id": 1,
        "lote_id": 7,
        "nombre_archivo": "respuestas.xlsx",
        "hoja": "BASE",
        "incluir_calidad": True,
        "total_facturas": 2,
    }

    def test_el_piloto_corre_con_solo_y_no_con_todas(self, tmp_path):
        ag = _cargar("agente_lotes")
        tarea = dict(self.TAREA, tipo="RESPONDER_COOSALUD", solo="HUS100")
        comando = ag.construir_comando(TOOLS / "responder_glosas_coosalud.py", tarea, tmp_path)
        assert comando[comando.index("--solo") + 1] == "HUS100"
        assert "--todas" not in comando

    @pytest.mark.parametrize("solo", [None, "HUS100"])
    def test_el_robot_de_coosalud_acepta_el_comando(self, solo, tmp_path, monkeypatch):
        ag = _cargar("agente_lotes")
        tarea = dict(self.TAREA, tipo="RESPONDER_COOSALUD", solo=solo)
        comando = ag.construir_comando(
            TOOLS / "responder_glosas_coosalud.py",
            tarea,
            tmp_path,
            indice=tmp_path / "indice.txt",
            cerrar_residuales=True,
            con_cabeza=True,
        )
        _robot_acepta("responder_glosas_coosalud", comando, tmp_path, monkeypatch)

    @pytest.mark.parametrize("solo", [None, "HUS0000452150"])
    def test_el_robot_de_simed_acepta_el_comando(self, solo, tmp_path, monkeypatch):
        """Hasta el 07-10-2026 el agente le mandaba las opciones de COOSALUD y
        el robot de SIMED paraba en el acto: un lote de SIMED nunca pudo
        correr."""
        ag = _cargar("agente_lotes")
        tarea = dict(self.TAREA, tipo="RESPONDER_SIMED", hoja="", solo=solo)
        comando = ag.construir_comando(
            TOOLS / "responder_glosas_simed.py",
            tarea,
            tmp_path,
            indice=tmp_path / "indice.txt",
            cerrar_residuales=True,
            con_cabeza=True,
        )
        assert "--hoja" not in comando
        assert "--incluir-calidad" not in comando
        assert "--sin-soportes" in comando  # por aquí no viajan los PDF
        assert comando[comando.index("--evidencias-dir") + 1] == str(tmp_path / "EVIDENCIA")
        _robot_acepta("responder_glosas_simed", comando, tmp_path, monkeypatch)

    def test_el_agente_dice_que_entiende_el_piloto(self):
        """Sin eso, el motor no le entrega pilotos (ver arriba)."""
        ag = _cargar("agente_lotes")
        enviado = {}

        class Api(ag.ApiLotes):
            def _request(self, metodo, ruta, payload=None):
                enviado.update(payload or {})
                return 204, b""

        assert Api("http://motor", "x", "PC1").reclamar() is None
        assert enviado == {"agente": "PC1", "piloto": True}


class TestElLoteDeSimedCasaConSuRobot:
    def test_la_factura_va_como_la_reporta_el_robot(self, cliente):
        """El robot de SIMED reporta la factura como viene en el Excel
        (HUS0000452150). El lote la guardaba corta (452150): el reporte no
        casaba y la factura quedaba dos veces, una en PENDIENTE."""
        lote = _subir(cliente, _excel_simed(), pagador="SIMED", hoja="").json()
        assert lote["total_facturas"] == 2
        assert lote["total_glosas"] == 3
        t = _agente(cliente, "/agente/lotes/tareas/reclamar", {"agente": "PC1", "piloto": True})
        tarea_id = t.json()["tarea_id"]
        _agente(
            cliente,
            f"/agente/lotes/tareas/{tarea_id}/completar",
            {
                "exito": True,
                "resultados": [
                    {"factura": "HUS0000452150", "estado": "OK", "detalle": "2 respondidas"},
                    {"factura": "HUS0000460001", "estado": "OK", "detalle": "1 respondida"},
                ],
            },
        )
        detalle = cliente.get(f"/lotes/{lote['id']}").json()
        assert sorted((f["factura"], f["estado"]) for f in detalle["facturas"]) == [
            ("HUS0000452150", "OK"),
            ("HUS0000460001", "OK"),
        ]
        assert detalle["estado"] == "COMPLETADO"

    def test_la_pantalla_avisa_que_simed_va_sin_los_pdf(self, cliente):
        perfiles = {p["pagador"]: p for p in cliente.get("/lotes/pagadores").json()["pagadores"]}
        assert "NO adjunta los PDF" in perfiles["SIMED"]["ayuda"]
        # COOSALUD pide la hoja; SIMED lee la suya sola.
        assert perfiles["COOSALUD"]["hoja_por_defecto"] == "BASE"
        assert perfiles["SIMED"]["hoja_por_defecto"] == ""


# ─── El latido mientras sube un lote ─────────────────────────────────────


class TestElLetreroDiceEnQueEsta:
    def test_ocupado_se_ve_y_se_borra(self, cliente):
        r = _agente(
            cliente,
            "/bots/agentes/latido",
            {"equipo": "PCSINAC07", "version": "2026-10-07.3", "ocupado": "Subiendo el lote #4"},
        )
        assert r.status_code == 200, r.text
        equipos = cliente.get("/bots").json()["agente"]["equipos"]
        assert equipos[0]["equipo"] == "PCSINAC07"
        assert equipos[0]["conectado"] is True
        assert equipos[0]["ocupado"] == "Subiendo el lote #4"

        _agente(cliente, "/bots/agentes/latido", {"equipo": "PCSINAC07", "ocupado": ""})
        assert cliente.get("/bots").json()["agente"]["equipos"][0]["ocupado"] == ""

    def test_un_ocupado_viejo_no_se_muestra(self, cliente):
        """Si el agente se cerró a la mitad, el letrero no puede quedarse
        diciendo para siempre que está subiendo algo."""
        from app.api.routers.bots import OCUPADO

        _agente(cliente, "/bots/agentes/latido", {"equipo": "PC1", "ocupado": "Subiendo"})
        OCUPADO["PC1"] = ("Subiendo", datetime.now(timezone.utc) - timedelta(minutes=5))
        assert cliente.get("/bots").json()["agente"]["equipos"][0]["ocupado"] == ""

    def test_el_latido_pide_la_llave(self, cliente):
        r = cliente.post("/bots/agentes/latido", json={"equipo": "PC1"})
        assert r.status_code == 401


# ─── De punta a punta ────────────────────────────────────────────────────


ROBOT_DE_MENTIRAS = """
import argparse, csv, json, sys
p = argparse.ArgumentParser()
p.add_argument("--excel"); p.add_argument("--hoja"); p.add_argument("--reporte")
p.add_argument("--evidencias"); p.add_argument("--log")
g = p.add_mutually_exclusive_group(required=True)
g.add_argument("--solo"); g.add_argument("--todas", action="store_true")
a, _ = p.parse_known_args()
open(a.reporte + ".argv.json", "w").write(json.dumps(sys.argv[1:]))
with open(a.reporte, "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=["factura", "estado", "detalle"])
    w.writeheader()
    for f in ([a.solo] if a.solo else ["HUS100", "HUS200"]):
        w.writerow({"factura": f, "estado": "OK", "detalle": "respondida en el portal"})
"""


def _por_la_api(cliente, monkeypatch, ag, al=None) -> list:
    """El agente le habla al motor de la prueba en vez de por la red.

    El latido sale de otro hilo, y aquí todas las peticiones comparten una
    sola sesión de base de datos (en el motor real cada una tiene la suya):
    un candado las pone en fila. Devuelve las llamadas del agente.
    """
    candado = threading.Lock()
    llamadas: list = []

    def llamar(url, token, ruta, cuerpo):
        with candado:
            llamadas.append((ruta, dict(cuerpo or {})))
            resp = cliente.post(ruta, json=cuerpo, headers={"X-Agente-Token": token})
            return resp.status_code, (resp.json() if resp.content else {})

    def request(self, metodo, ruta, payload=None):
        h = {"X-Agente-Token": self.token}
        with candado:
            if metodo == "GET":
                resp = cliente.get(ruta, headers=h)
            else:
                resp = cliente.post(ruta, json=payload, headers=h)
            return resp.status_code, resp.content

    monkeypatch.setattr(ag, "_llamar", llamar)
    if al is not None:
        monkeypatch.setattr(al.ApiLotes, "_request", request)
    return llamadas


class TestDePuntaAPunta:
    def test_pantalla_agente_de_bots_y_robot(self, cliente, tmp_path, monkeypatch, capsys):
        """El auditor sube el Excel con la casilla de piloto; el agente de bots
        —la misma ventana de siempre— lo toma, baja el Excel, corre el robot
        con `--solo`, y la pantalla ve la factura en verde y «Subir el resto»."""
        # El mismo contenido, guardado: el Excel lleva adentro la hora en que
        # se armó, y uno armado de nuevo un segundo después ya no es igual.
        contenido = excel_bytes()
        lote = _subir(cliente, contenido, piloto="true").json()

        ag = _cargar("agente_bots_hus")
        al = _cargar("agente_lotes")
        llamadas = _por_la_api(cliente, monkeypatch, ag, al)

        robot = tmp_path / "robot_de_mentiras.py"
        robot.write_text(ROBOT_DE_MENTIRAS, encoding="utf-8")
        monkeypatch.setattr(al, "BOTS_POR_TIPO", {"RESPONDER_COOSALUD": robot})
        monkeypatch.setattr(al, "INTERVALO_PROGRESO", 0.05)
        # La configuración que guardó la ventana del Agente de Lotes.
        monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
        trabajo = tmp_path / "lotes del agente"
        conf = tmp_path / "appdata" / "MotorGlosasHUS" / "agente_lotes.json"
        conf.parent.mkdir(parents=True)
        conf.write_text(json.dumps({"workdir": str(trabajo)}), encoding="utf-8")

        assert ag.main(["--una-vez", "--url", "http://motor", "--token", TOKEN]) == 0

        carpeta = trabajo / f"lote_{lote['id']}"
        assert (carpeta / "respuestas.xlsx").read_bytes() == contenido
        argv = json.loads((carpeta / "reporte.csv.argv.json").read_text(encoding="utf-8"))
        assert argv[argv.index("--solo") + 1] == "HUS100"
        assert "--todas" not in argv

        detalle = cliente.get(f"/lotes/{lote['id']}").json()
        assert detalle["estado"] == "COMPLETADO"
        assert [(f["factura"], f["estado"]) for f in detalle["facturas"]] == [("HUS100", "OK")]

        # La tarjeta de «Radicar en portales» ve el último lote.
        ficha = cliente.get("/bots/coosalud-responder").json()
        assert ficha["lotes"][0]["id"] == lote["id"]
        assert ficha["lotes"][0]["solo_factura"] == "HUS100"

        # Mientras subía, el letrero decía en qué estaba; al terminar, nada.
        latidos = [c for r, c in llamadas if r == "/bots/agentes/latido"]
        assert latidos and "Piloto" in latidos[0]["ocupado"] and "HUS100" in latidos[0]["ocupado"]
        assert latidos[-1]["ocupado"] == ""
        assert cliente.get("/bots").json()["agente"]["equipos"][0]["ocupado"] == ""

        salida = capsys.readouterr().out
        assert "Piloto: subiendo al portal solo la factura HUS100" in salida
        assert "terminado" in salida

        # Y después del piloto, el resto: el mismo Excel, todo.
        assert cliente.post(f"/lotes/{lote['id']}/resto").status_code == 201

    def test_un_lote_roto_no_tumba_al_agente(self, cliente, tmp_path, monkeypatch, capsys):
        _subir(cliente)
        ag = _cargar("agente_bots_hus")
        al = _cargar("agente_lotes")
        _por_la_api(cliente, monkeypatch, ag, al)

        def revienta(api, tarea, args):
            raise OSError("disco lleno")

        monkeypatch.setattr(al, "procesar_tarea", revienta)
        monkeypatch.setenv("APPDATA", str(tmp_path))

        assert ag.main(["--una-vez", "--url", "http://motor", "--token", TOKEN]) == 0
        lote = cliente.get("/lotes/").json()[0]
        assert lote["estado"] == "ERROR"
        assert "disco lleno" in cliente.get(f"/lotes/{lote['id']}").json()["tareas"][0]["error"]
        assert "disco lleno" in capsys.readouterr().out

    def test_si_el_robot_falla_la_pantalla_dice_por_que(
        self, cliente, tmp_path, monkeypatch, capsys
    ):
        """Antes la pantalla decía «código 2 (ver bot.log)» y el bot.log quedaba
        vacío: el robot escribe el motivo («falta playwright», «faltan
        credenciales») en su salida de errores. Así pasó en la primera corrida
        de verdad del agente contra el motor."""
        _subir(cliente, piloto="true")
        ag = _cargar("agente_bots_hus")
        al = _cargar("agente_lotes")
        _por_la_api(cliente, monkeypatch, ag, al)
        robot = tmp_path / "robot_sin_claves.py"
        robot.write_text(
            "import sys\n"
            "sys.stderr.write('ERROR: faltan credenciales. Setealas con:\\n')\n"
            "sys.stderr.write('    setx COOSALUD_USER <usuario>\\n')\n"
            "sys.exit(2)\n",
            encoding="utf-8",
        )
        monkeypatch.setattr(al, "BOTS_POR_TIPO", {"RESPONDER_COOSALUD": robot})
        monkeypatch.setattr(al, "INTERVALO_PROGRESO", 0.05)
        monkeypatch.setenv("APPDATA", str(tmp_path))

        assert ag.main(["--una-vez", "--url", "http://motor", "--token", TOKEN]) == 0
        lote = cliente.get("/lotes/").json()[0]
        assert lote["estado"] == "ERROR"
        error = cliente.get("/bots/coosalud-responder").json()["lotes"][0]["tarea_error"]
        assert error.startswith("El bot terminó con código 2: ERROR: faltan credenciales")
        salida = capsys.readouterr()
        assert "el robot terminó con error" in salida.out
        assert "✓ lote" not in salida.out
        assert "faltan credenciales" in salida.err  # y la ventana lo sigue mostrando

    def test_si_la_cola_de_lotes_falla_la_ventana_lo_dice(self, monkeypatch, capsys):
        """Callarlo dejaba la pantalla en «En cola» sin explicación."""
        ag = _cargar("agente_bots_hus")
        al = _cargar("agente_lotes")

        def cae(self, metodo, ruta, payload=None):
            return 500, b"Internal Server Error"

        monkeypatch.setattr(al.ApiLotes, "_request", cae)
        monkeypatch.setattr(ag, "_ULTIMO_AVISO_LOTES", [])
        assert ag._reclamar_lote("http://motor", TOKEN, "PC1") == (None, None)
        assert ag._reclamar_lote("http://motor", TOKEN, "PC1") == (None, None)
        salida = capsys.readouterr().out
        assert salida.count("No pude mirar los Excel en cola") == 1  # una vez, no cada 10 s
        assert "500" in salida

    def test_motivo_del_fallo(self):
        al = _cargar("agente_lotes")
        assert al.motivo_del_fallo(1, []) == "El bot terminó con código 1 (ver bot.log)."
        assert al.motivo_del_fallo(
            2, ["ERROR: falta playwright.", "  py -m pip install playwright"]
        ) == (
            "El bot terminó con código 2: ERROR: falta playwright. · py -m pip install playwright"
        )

    def test_con_sin_lotes_no_toca_la_cola_de_lotes(self, cliente, monkeypatch):
        _subir(cliente)
        ag = _cargar("agente_bots_hus")
        _por_la_api(cliente, monkeypatch, ag)
        monkeypatch.setattr(ag, "_reclamar_lote", lambda *a: pytest.fail("no debía mirar lotes"))
        assert ag.main(["--una-vez", "--sin-lotes", "--url", "http://motor", "--token", TOKEN]) == 0
        assert cliente.get("/lotes/").json()[0]["estado"] == "EN_COLA"


# ─── La pantalla ─────────────────────────────────────────────────────────


class TestLaPantalla:
    def test_radicar_tiene_la_subida_del_excel(self):
        assert 'id="rad-excel"' in HTML
        assert "fetch('/lotes/pagadores'" in HTML
        assert "fetch('/lotes/', {method: 'POST'" in HTML
        assert "'/resto'" in HTML
        assert "fd.append('piloto'" in HTML
        # El piloto viene marcado: lo masivo exige quitar la casilla y confirmar.
        assert "id=\"rad-x-piloto-' + k + '\" checked" in HTML

    def test_la_lista_vacia_lleva_al_excel(self):
        assert "radicarIrAlExcel();return false" in HTML

    def test_el_letrero_dice_en_que_esta_el_agente(self):
        assert "e.ocupado" in HTML

    def test_ir_a_lotes_lleva_a_radicar(self):
        """El botón llamaba a una pantalla de Lotes que nunca subió un Excel,
        con una función que no existía."""
        assert "intelIrA(\\'importacion-masiva\\')" not in HTML
        assert 'onclick="radicarIrAlExcel()"' in HTML

    def test_intel_ir_a_existe(self):
        """Los botones del Centro de Inteligencia la llaman: el clic no hacía
        nada porque la función nunca se definió."""
        assert "function intelIrA(" in HTML

    def test_el_formulario_no_se_borra_al_refrescar(self):
        """La pantalla se pone al día sola cada 8–60 s: el formulario se pinta
        una sola vez para no borrar el archivo que el auditor ya escogió."""
        assert "cont.dataset.firma !== firma" in HTML


def test_el_lote_guarda_la_factura_del_piloto(db_session):
    lote = lotes_service.crear_lote(
        db_session,
        contenido=excel_bytes(),
        nombre_archivo="r.xlsx",
        pagador="COOSALUD",
        hoja="BASE",
        incluir_calidad=False,
        creado_por="a@hus",
        piloto=True,
    )
    assert db_session.get(LoteRecord, lote.id).solo_factura == "HUS100"
