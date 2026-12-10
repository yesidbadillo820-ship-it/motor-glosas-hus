"""Los bots del PC corren de verdad (07-10-2026).

Hasta este día, los 31 bots que van por la cola del PC del HUS nunca habían
corrido desde la plataforma. Se encontraron cuatro causas, y cada una queda
sellada aquí:

1. Cloudflare cortaba al agente con 403 por presentarse como «Python-urllib».
2. Lo que se escribía en la pantalla viajaba en variables que ningún bot lee.
3. Un bot que pedía algo por teclado se quedaba esperando para siempre.
4. La pantalla no tenía cómo saber si había un PC escuchando la cola.

La última clase corre la cadena completa: la pantalla encola, el agente
reclama, corre un bot de verdad sobre carpetas de verdad y lo reporta.
"""

from __future__ import annotations

import ast
import http.server
import json
import sys
import textwrap
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.models.db import AgentePCRecord, TrabajoBotRecord, UsuarioRecord
from app.services import bots_hus

RAIZ = Path(__file__).resolve().parent.parent.parent
TOKEN = "token-de-prueba-bots"


def _agente_mod():
    sys.path.insert(0, str(RAIZ / "tools"))
    try:
        import agente_bots_hus

        return agente_bots_hus
    finally:
        sys.path.remove(str(RAIZ / "tools"))


@pytest.fixture
def db_session():
    from sqlalchemy.pool import StaticPool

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
    from app.core.config import get_settings
    from app.main import app

    from app.api.routers.lotes import ULTIMO_RECHAZO

    monkeypatch.setattr(get_settings(), "agente_lotes_token", TOKEN, raising=False)
    ULTIMO_RECHAZO.clear()  # memoria del proceso: que no se cuele de otra prueba
    u = UsuarioRecord(id=1, email="auditor@hus.gov.co", nombre="A", rol="AUDITOR", activo=1)
    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: u
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _agente(cliente, ruta, cuerpo):
    return cliente.post(ruta, json=cuerpo, headers={"X-Agente-Token": TOKEN})


# ══════════════════════════════════════════════════════════════════════════
#  1) El formulario de cada bot cuadra con lo que el bot de verdad pide
# ══════════════════════════════════════════════════════════════════════════


def _lo_que_pide_el_bot(archivo: str) -> tuple[set[str], int]:
    """(banderas, cuántos posicionales) leídos del argparse del propio bot."""
    fuentes = [RAIZ / archivo]
    texto = (RAIZ / archivo).read_text(encoding="utf-8")
    if "parser_comun" in texto:
        fuentes.append(RAIZ / "tools" / "radicador_comun.py")
    banderas: set[str] = set()
    posicionales = 0
    for ruta in fuentes:
        arbol = ast.parse(ruta.read_text(encoding="utf-8"))
        for nodo in ast.walk(arbol):
            if not (
                isinstance(nodo, ast.Call) and getattr(nodo.func, "attr", "") == "add_argument"
            ):
                continue
            nombres = [a.value for a in nodo.args if isinstance(a, ast.Constant)]
            if nombres and not str(nombres[0]).startswith("-"):
                posicionales += 1
            banderas.update(n for n in nombres if str(n).startswith("-"))
    return banderas, posicionales


BOTS_DE_COLA = [b for b in bots_hus.CATALOGO_BOTS if b.disparo == "cola"]


class TestElFormularioCuadraConElBot:
    def test_los_bots_de_cola_tienen_formulario(self):
        # 31 el 07-10-2026; 32 desde el 08-10 (estado de reclamaciones del SIA);
        # 33 desde el 13-11 (la carpeta del GI o del GR, pasos 7 y 9 del recorrido);
        # 34 desde el 27-11 (el robot que radica en Horus, FOMAG, G-59);
        # 35 y 36 desde el 03-12 (la base de DGH y la carpeta del GI de un paquete de
        # COOSALUD, CO-32); 37 a 40 el mismo día, lo suelto de COOSALUD (el régimen, buscar
        # el GI y el índice de soportes, armar y revisar; CO-32, Parte 6), y 41 la copia
        # del paquete en Documentos (CO-02); 42 desde el 04-12, la Radiografía de cartera;
        # 43 desde el 09-12, el robot que radica en SIE (DUSAKAWI, G-63), y 44 el mismo día,
        # el que radica en GENESIS (PROTEGER, P-263).
        assert len(BOTS_DE_COLA) == 44
        sin = [b.id for b in BOTS_DE_COLA if not b.campos]
        assert not sin, f"bots de cola sin formulario: {sin}"

    @pytest.mark.parametrize("bot", BOTS_DE_COLA, ids=lambda b: b.id)
    def test_cada_bandera_existe_en_el_bot(self, bot):
        texto = (RAIZ / bot.archivo).read_text(encoding="utf-8")
        if "add_argument" not in texto and "parser_comun" not in texto:
            # Bot de sys.argv a mano (completar_tramite_glosas_aceptadas):
            # sus banderas se leen literales y toma hasta 4 posicionales.
            for c in bot.campos:
                if c.bandera:
                    assert f'"{c.bandera}"' in texto, f"{bot.id}: el bot no lee {c.bandera}"
            assert sum(1 for c in bot.campos if not c.bandera) <= 4
            return
        banderas, posicionales = _lo_que_pide_el_bot(bot.archivo)
        for c in bot.campos:
            if c.bandera:
                assert c.bandera in banderas, f"{bot.id}: {bot.archivo} no tiene {c.bandera}"
            elif c.tipo == "opcion":
                for valor, _ in c.opciones:
                    assert valor in banderas, f"{bot.id}: {bot.archivo} no tiene {valor}"
        declarados = sum(1 for c in bot.campos if not c.bandera and c.tipo != "opcion")
        assert declarados <= posicionales, (
            f"{bot.id}: el formulario manda {declarados} datos por posición y el bot "
            f"recibe {posicionales}"
        )

    @pytest.mark.parametrize("bot", BOTS_DE_COLA, ids=lambda b: b.id)
    def test_la_ficha_esta_bien_armada(self, bot):
        nombres = [c.nombre for c in bot.campos]
        assert len(nombres) == len(set(nombres)), f"{bot.id}: campo repetido"
        for c in bot.campos:
            assert c.tipo in bots_hus.TIPOS_CAMPO, f"{bot.id}.{c.nombre}: tipo {c.tipo}"
            assert c.varios in ("", "repetir", "juntos")
            if c.tipo == "casilla":
                assert c.bandera, f"{bot.id}.{c.nombre}: casilla sin bandera"
            if c.tipo == "opcion":
                assert c.opciones, f"{bot.id}.{c.nombre}: opción sin opciones"
        for grupo in bot.al_menos_uno + bot.excluyentes:
            for n in grupo:
                assert n in nombres, f"{bot.id}: el grupo nombra «{n}», que no existe"

    @pytest.mark.parametrize("bot", BOTS_DE_COLA, ids=lambda b: b.id)
    def test_con_lo_obligatorio_lleno_arma_la_orden(self, bot):
        """Llenando lo mínimo, cada bot recibe una orden válida."""
        datos = {}
        for c in bot.campos:
            if not c.obligatorio:
                continue
            if c.tipo == "opcion":
                datos[c.nombre] = c.opciones[0][0]
            elif c.tipo == "numero":
                datos[c.nombre] = "1"
            elif c.tipo == "fecha":
                datos[c.nombre] = "2026-10-07"
            else:
                datos[c.nombre] = r"D:\CARTERA\ENTRADA"
        for grupo in bot.al_menos_uno:
            if not any(datos.get(n) for n in grupo):
                primero = next(c for c in bot.campos if c.nombre == grupo[0])
                datos[primero.nombre] = "1" if primero.tipo == "casilla" else "HUS0000533470"
        argumentos = bots_hus.armar_argumentos(bot, datos)
        assert all(isinstance(a, str) and a for a in argumentos)


class TestDelFormularioALaOrden:
    def _bot(self, bot_id):
        b = bots_hus.obtener(bot_id)
        assert b is not None
        return b

    def test_dice_todo_lo_que_falta_de_una_vez(self):
        with pytest.raises(bots_hus.ParametrosInvalidos) as e:
            bots_hus.armar_argumentos(self._bot("buscar-factura"), {})
        msg = str(e.value)
        assert "Carpeta donde buscar" in msg
        assert "Carpeta donde dejar lo encontrado" in msg
        assert "Llene uno de estos" in msg

    def test_posicionales_primero_y_en_su_orden(self):
        argumentos = bots_hus.armar_argumentos(
            self._bot("glosas-aceptadas"),
            {
                "salida": r"D:\SALIDA.xlsx",
                "consolidado": r"D:\BD.xlsx",
                "circularizacion": r"D:\CIRC.xlsx",
                "rehacer": "1",
            },
        )
        assert argumentos == [r"D:\BD.xlsx", r"D:\CIRC.xlsx", r"D:\SALIDA.xlsx", "--rehacer"]

    def test_la_ruta_con_espacios_y_comillas_de_windows_llega_entera(self):
        argumentos = bots_hus.armar_argumentos(
            self._bot("buscar-factura"),
            {
                "carpeta": '"\\\\Prime\\radicacion 2026\\SOPORTES & ANEXOS"',
                "facturas": "HUS0000533470, 533471",
                "destino": r"D:\PAQUETE GLOSAS",
            },
        )
        assert argumentos[0] == "\\\\Prime\\radicacion 2026\\SOPORTES & ANEXOS"
        assert argumentos[1:] == [
            "--facturas",
            "HUS0000533470, 533471",
            "--destino",
            r"D:\PAQUETE GLOSAS",
        ]

    def test_casilla_solo_si_esta_marcada(self):
        b = self._bot("unir-pdfs")
        con = bots_hus.armar_argumentos(b, {"raiz": "D:\\X", "simulacro": "1"})
        sin = bots_hus.armar_argumentos(b, {"raiz": "D:\\X", "simulacro": ""})
        assert "--simulacro" in con and "--simulacro" not in sin

    def test_la_fecha_del_calendario_llega_como_la_pide_el_bot(self):
        b = self._bot("dgh-tramites")
        argumentos = bots_hus.armar_argumentos(
            b, {"plantilla": "T.xlsx", "carpeta": "C:\\M", "fecha_cargue": "2026-10-07"}
        )
        assert argumentos[argumentos.index("--fecha-cargue") + 1] == "07/10/2026"
        b2 = self._bot("semaforo")
        argumentos2 = bots_hus.armar_argumentos(b2, {"glosas": "G.xlsx", "hoy": "07/10/2026"})
        assert argumentos2[argumentos2.index("--hoy") + 1] == "2026-10-07"

    def test_fecha_y_numero_malos_se_rechazan(self):
        b = self._bot("semaforo")
        with pytest.raises(bots_hus.ParametrosInvalidos, match="no es una fecha"):
            bots_hus.armar_argumentos(b, {"glosas": "G.xlsx", "hoy": "31/02/2026"})
        with pytest.raises(bots_hus.ParametrosInvalidos, match="debe ser un número"):
            bots_hus.armar_argumentos(b, {"glosas": "G.xlsx", "plazo": "veinte"})
        with pytest.raises(bots_hus.ParametrosInvalidos, match="negativo"):
            bots_hus.armar_argumentos(b, {"glosas": "G.xlsx", "plazo": "-5"})

    def test_un_valor_no_se_puede_colar_como_bandera(self):
        """Escribir «--grabar» en un cuadro de texto no puede volverse una
        orden que el auditor no marcó (grabar de verdad en DGH)."""
        b = self._bot("dgh-responder")
        with pytest.raises(bots_hus.ParametrosInvalidos, match="empezar con"):
            bots_hus.armar_argumentos(b, {"excel": "--grabar", "solo": "HUS1"})
        with pytest.raises(bots_hus.ParametrosInvalidos, match="caracteres de control"):
            bots_hus.armar_argumentos(b, {"excel": "a.xlsx\n--grabar", "solo": "HUS1"})

    def test_opcion_fuera_de_la_lista_se_rechaza(self):
        b = self._bot("fomag-responder")
        with pytest.raises(bots_hus.ParametrosInvalidos, match="no es una de las opciones"):
            bots_hus.armar_argumentos(b, {"modo": "--borrar-todo"})
        assert bots_hus.armar_argumentos(b, {"modo": "--responder", "solo": "HUS1"}) == [
            "--responder",
            "--solo",
            "HUS1",
        ]

    def test_excluyentes_y_al_menos_uno(self):
        b = self._bot("dgh-responder")
        with pytest.raises(bots_hus.ParametrosInvalidos, match="Llene solo uno"):
            bots_hus.armar_argumentos(b, {"excel": "R.xlsx", "solo": "HUS1", "todas": "1"})
        with pytest.raises(bots_hus.ParametrosInvalidos, match="Llene uno de estos"):
            bots_hus.armar_argumentos(b, {"excel": "R.xlsx"})

    def test_varios_valores_repetidos_o_juntos(self):
        rep = bots_hus.armar_argumentos(
            self._bot("dgh-tramites"),
            {"plantilla": "T.xlsx", "carpeta": "C:\\A\n\nC:\\B  \n"},
        )
        assert rep == ["--plantilla", "T.xlsx", "--carpeta", "C:\\A", "--carpeta", "C:\\B"]
        jun = bots_hus.armar_argumentos(
            self._bot("tablero-cartera"), {"radicacion": "R1.csv\nR2.xlsx"}
        )
        assert jun == ["--radicacion", "R1.csv", "R2.xlsx"]


# ══════════════════════════════════════════════════════════════════════════
#  2) El servidor: valida al encolar, entrega la orden y anota el latido
# ══════════════════════════════════════════════════════════════════════════


class TestElServidor:
    def test_encolar_sin_lo_obligatorio_dice_que_falta(self, cliente, db_session):
        r = cliente.post("/bots/buscar-factura/ejecutar", json={"parametros": {}})
        assert r.status_code == 422
        assert "Carpeta donde buscar" in r.json()["detail"]
        assert db_session.query(TrabajoBotRecord).count() == 0  # nada quedó en cola

    def test_datos_demasiado_largos_no_se_cortan_a_medias(self, cliente, db_session):
        datos = {
            "raiz": "D:\\X",
            "prefijo": "P" * 900,
            **{f"extra{i}": "x" * 900 for i in range(5)},
        }
        r = cliente.post("/bots/unir-pdfs/ejecutar", json={"parametros": datos})
        assert r.status_code == 422
        assert db_session.query(TrabajoBotRecord).count() == 0

    def test_reclamar_entrega_los_argumentos_y_el_tope(self, cliente):
        datos = {"carpeta": r"D:\SOPORTES", "facturas": "HUS1", "destino": r"D:\PAQ"}
        tid = cliente.post("/bots/buscar-factura/ejecutar", json={"parametros": datos}).json()[
            "trabajo_id"
        ]
        rec = _agente(
            cliente, "/bots/trabajos/reclamar", {"equipo": "PCSINAC07", "version": "2026-10-07"}
        ).json()
        assert rec["trabajo_id"] == tid
        assert rec["comando"] == "py tools/buscar_facturas.py"
        assert rec["argumentos"] == [r"D:\SOPORTES", "--facturas", "HUS1", "--destino", r"D:\PAQ"]
        assert rec["limite_segundos"] == 60 * 60

    def test_trabajo_que_ya_no_sirve_se_cierra_explicado(self, cliente, db_session):
        """Encolado antes de un cambio del catálogo: no se corre a medias."""
        db_session.add(
            TrabajoBotRecord(bot_id="buscar-factura", parametros="{}", pedido_por="a@hus.gov.co")
        )
        db_session.commit()
        r = _agente(cliente, "/bots/trabajos/reclamar", {"equipo": "PC-1", "version": "x"})
        assert r.status_code == 204
        t = db_session.query(TrabajoBotRecord).one()
        assert t.estado == "ERROR" and "ya no sirven" in t.error

    def test_sin_agente_nunca_el_letrero_lo_dice(self, cliente):
        a = cliente.get("/bots").json()["agente"]
        assert a["habilitado"] is True
        assert a["equipos"] == [] and a["conectados"] == 0

    def test_la_consulta_del_agente_deja_latido(self, cliente):
        assert (
            _agente(
                cliente,
                "/bots/trabajos/reclamar",
                {"equipo": "PCSINAC07", "version": bots_hus.VERSION_AGENTE},
            ).status_code
            == 204
        )
        a = cliente.get("/bots").json()["agente"]
        assert a["conectados"] == 1
        e = a["equipos"][0]
        assert e["equipo"] == "PCSINAC07" and e["conectado"] is True
        assert e["version_vieja"] is False

    def test_agente_viejo_se_reconoce(self, cliente):
        """El agente de antes no manda versión: la pantalla pide reabrirlo."""
        _agente(cliente, "/bots/trabajos/reclamar", {"equipo": "PC-VIEJO"})
        e = cliente.get("/bots").json()["agente"]["equipos"][0]
        assert e["version_vieja"] is True

    def test_sin_noticias_el_pc_se_da_por_apagado(self, cliente, db_session):
        _agente(cliente, "/bots/trabajos/reclamar", {"equipo": "PC-1", "version": "v"})
        fila = db_session.query(AgentePCRecord).one()
        fila.ultima_consulta = datetime.now(timezone.utc) - timedelta(minutes=5)
        db_session.commit()
        a = cliente.get("/bots").json()["agente"]
        assert a["conectados"] == 0
        assert a["equipos"][0]["conectado"] is False
        assert a["equipos"][0]["segundos_desde"] >= 290

    def test_el_avance_de_un_bot_tambien_es_latido(self, cliente, db_session):
        datos = {"raiz": r"D:\X"}
        tid = cliente.post("/bots/pdf-a-cmd/ejecutar", json={"parametros": datos}).json()[
            "trabajo_id"
        ]
        _agente(cliente, "/bots/trabajos/reclamar", {"equipo": "PC-1", "version": "v"})
        fila = db_session.query(AgentePCRecord).one()
        fila.ultima_consulta = datetime.now(timezone.utc) - timedelta(minutes=5)
        db_session.commit()
        _agente(cliente, f"/bots/trabajos/{tid}/progreso", {"mensaje": "carpeta 3 de 9"})
        assert cliente.get("/bots").json()["agente"]["conectados"] == 1

    def test_servidor_sin_llave_lo_dice(self, cliente, monkeypatch):
        from app.core.config import get_settings

        monkeypatch.setattr(get_settings(), "agente_lotes_token", "", raising=False)
        a = cliente.get("/bots").json()["agente"]
        assert a["habilitado"] is False

    def test_llave_de_ejemplo_se_avisa(self, cliente, monkeypatch):
        from app.api.routers.bots import LLAVE_DE_EJEMPLO
        from app.core.config import get_settings

        monkeypatch.setattr(get_settings(), "agente_lotes_token", LLAVE_DE_EJEMPLO, raising=False)
        assert cliente.get("/bots").json()["agente"]["llave_de_ejemplo"] is True
        assert LLAVE_DE_EJEMPLO in (RAIZ / ".env.example").read_text(encoding="utf-8")

    def test_un_agente_con_la_llave_equivocada_se_ve_en_el_letrero(self, cliente):
        """07-10-2026, PCSINAC07: el agente consultaba cada 10 s con otra llave
        y la pantalla decía «ningún PC ha conectado nunca»."""
        from app.api.routers.lotes import ULTIMO_RECHAZO

        assert cliente.get("/bots").json()["agente"]["rechazo_reciente"] is None
        r = cliente.post(
            "/bots/trabajos/reclamar",
            json={"equipo": "PCSINAC07", "version": "v"},
            headers={"X-Agente-Token": "llave-vieja-de-agente-lotes"},
        )
        assert r.status_code == 401
        a = cliente.get("/bots").json()["agente"]
        assert a["conectados"] == 0 and a["rechazo_reciente"]["segundos_desde"] <= 5
        # Se guarda cuándo y desde dónde; nunca la llave que llegó.
        assert set(ULTIMO_RECHAZO) == {"cuando", "desde"}
        assert "llave-vieja" not in str(ULTIMO_RECHAZO)

    def test_la_prueba_de_llave_del_agente_no_cambia_nada(self, cliente, db_session):
        """El agente prueba la llave pidiendo el avance de un trabajo que no
        existe: 404 si la llave sirve, 401 si no, y nada queda escrito."""
        buena = _agente(cliente, "/bots/trabajos/0/progreso", {"mensaje": "prueba de llave"})
        assert buena.status_code == 404
        mala = cliente.post(
            "/bots/trabajos/0/progreso",
            json={"mensaje": "prueba de llave"},
            headers={"X-Agente-Token": "otra"},
        )
        assert mala.status_code == 401
        assert db_session.query(TrabajoBotRecord).count() == 0
        assert db_session.query(AgentePCRecord).count() == 0

    def test_cancelar_desde_la_pantalla_detiene_al_agente(self, cliente):
        datos = {"raiz": r"D:\X"}
        tid = cliente.post("/bots/pdf-a-cmd/ejecutar", json={"parametros": datos}).json()[
            "trabajo_id"
        ]
        _agente(cliente, "/bots/trabajos/reclamar", {"equipo": "PC-1", "version": "v"})
        cliente.post("/bots/pdf-a-cmd/cancelar")
        # El agente lee este 409 como «suelte el trabajo».
        r = _agente(cliente, f"/bots/trabajos/{tid}/progreso", {"mensaje": "sigo"})
        assert r.status_code == 409


# ══════════════════════════════════════════════════════════════════════════
#  3) El agente del PC
# ══════════════════════════════════════════════════════════════════════════


class _Capturador(http.server.BaseHTTPRequestHandler):
    vistos: list[dict] = []

    def do_POST(self):  # noqa: N802 — nombre que exige http.server
        largo = int(self.headers.get("Content-Length") or 0)
        cuerpo = self.rfile.read(largo)
        _Capturador.vistos.append({"ua": self.headers.get("User-Agent"), "cuerpo": cuerpo})
        if "python" in (self.headers.get("User-Agent") or "").lower():
            # Así contesta Cloudflare con «Bot Fight Mode».
            self.send_response(403)
            self.end_headers()
            self.wfile.write(b"error code: 1010")
            return
        self.send_response(204)
        self.end_headers()

    def log_message(self, *a):  # silencio en la salida de pytest
        pass


class _MotorConLlave(http.server.BaseHTTPRequestHandler):
    """Contesta como el motor: 401 con otra llave; con la buena, 404 a la
    prueba de llave y 204 (sin trabajo) al reclamar."""

    LLAVE = "la-del-env-del-motor"

    def do_POST(self):  # noqa: N802 — nombre que exige http.server
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if self.headers.get("X-Agente-Token") != self.LLAVE:
            self.send_response(401)
        elif self.path.endswith("/progreso"):
            self.send_response(404)
        else:
            self.send_response(204)
        self.end_headers()

    def log_message(self, *a):
        pass


class TestElAgente:
    def test_la_version_es_la_que_espera_el_servidor(self):
        assert _agente_mod().VERSION == bots_hus.VERSION_AGENTE

    def test_se_presenta_como_navegador_y_cloudflare_lo_deja_pasar(self):
        """La causa del 403 del 07-10-2026 en PCSINAC07."""
        ag = _agente_mod()
        servidor = http.server.HTTPServer(("127.0.0.1", 0), _Capturador)
        hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
        hilo.start()
        try:
            url = f"http://127.0.0.1:{servidor.server_port}"
            estado, _ = ag._llamar(url, "llave", "/bots/trabajos/reclamar", {"equipo": "PC"})
        finally:
            servidor.shutdown()
        assert estado == 204
        ua = _Capturador.vistos[-1]["ua"]
        assert ua.startswith("Mozilla/5.0") and "python" not in ua.lower()

    def test_el_403_de_cloudflare_se_explica(self):
        ag = _agente_mod()
        texto = ag.explicar(403, {"_cuerpo": "error code: 1010"})
        assert "Cloudflare" in texto and "Bot Fight Mode" in texto
        assert "AGENTE_LOTES_TOKEN" in ag.explicar(401, {})
        assert "AGENTE_LOTES_TOKEN" in ag.explicar(503, {})

    def test_sin_servidor_no_se_cae(self):
        """Antes, «connection refused» tumbaba el agente con un traceback."""
        ag = _agente_mod()
        estado, respuesta = ag._llamar("http://127.0.0.1:9", "llave", "/bots/x", {})
        assert estado == 0 and respuesta.get("_error")
        assert "Se reintenta solo" in ag.explicar(estado, respuesta)

    def test_los_radicadores_tambien_pasan_cloudflare(self):
        sys.path.insert(0, str(RAIZ / "tools"))
        try:
            import radicador_comun
        finally:
            sys.path.remove(str(RAIZ / "tools"))
        cola = radicador_comun.ColaMotor("http://127.0.0.1:9", "llave", "COOSALUD", "PC")
        try:
            ua = cola._c.headers["User-Agent"]
        finally:
            cola.cerrar()
        assert ua.startswith("Mozilla/5.0") and "httpx" not in ua.lower()

    def test_py_se_cambia_por_el_mismo_python_y_la_ruta_queda_absoluta(self):
        ag = _agente_mod()
        orden = ag._armar_orden("py tools/buscar_facturas.py", ["D:\\A B", "--facturas", "1"])
        assert orden[0] == sys.executable
        assert Path(orden[1]) == RAIZ / "tools" / "buscar_facturas.py"
        assert orden[2:] == ["D:\\A B", "--facturas", "1"]

    def test_la_llave_se_lee_del_env_del_motor(self, tmp_path):
        ag = _agente_mod()
        (tmp_path / ".env").write_text(
            'OTRA=1\nAGENTE_LOTES_TOKEN="llave-del-motor"\n', encoding="utf-8"
        )
        assert ag._llave_del_env_del_motor(tmp_path) == "llave-del-motor"
        assert ag._llave_del_env_del_motor(tmp_path / "no-existe") == ""

    def test_el_env_se_lee_como_lo_lee_el_motor(self, tmp_path):
        ag = _agente_mod()
        env = tmp_path / ".env"
        env.write_text(
            "AGENTE_LOTES_TOKEN=primera\n"
            "export AGENTE_LOTES_TOKEN=la-buena  # la que dejó el administrador\n",
            encoding="utf-8",
        )
        assert ag._llave_del_env_del_motor(tmp_path) == "la-buena"  # vale la última
        env.write_text("AGENTE_LOTES_TOKEN='con#numeral'\n", encoding="utf-8")
        assert ag._llave_del_env_del_motor(tmp_path) == "con#numeral"

    def test_las_llaves_del_pc_sin_repetir_y_en_orden(self, monkeypatch):
        ag = _agente_mod()
        monkeypatch.setenv("AGENTE_LOTES_TOKEN", "de-la-variable")
        monkeypatch.setattr(ag, "_llave_del_env_del_motor", lambda raiz=None: "del-env")
        candidatas = ag._llaves_candidatas("", {"token": "de-la-variable"})
        assert [o for o, _ in candidatas] == [
            "la variable AGENTE_LOTES_TOKEN de Windows",
            "el .env del motor",
        ]

    def test_se_queda_con_la_llave_que_el_motor_reconoce(self, monkeypatch, capsys):
        """Lo de PCSINAC07: la variable y agente_lotes.json traen una llave que
        el motor no reconoce; la buena está en el .env del motor."""
        ag = _agente_mod()
        servidor = http.server.HTTPServer(("127.0.0.1", 0), _MotorConLlave)
        hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
        hilo.start()
        url = f"http://127.0.0.1:{servidor.server_port}"
        try:
            origen, llave, rechazadas = ag._elegir_llave(
                url,
                [
                    ("la variable", "vieja"),
                    ("agente_lotes.json", "otra"),
                    ("el .env del motor", _MotorConLlave.LLAVE),
                ],
            )
            assert (origen, llave) == ("el .env del motor", _MotorConLlave.LLAVE)
            assert rechazadas == ["la variable", "agente_lotes.json"]
            assert ag._elegir_llave(url, [("x", "mala")]) == ("", "", ["x"])

            # Y de punta a punta: el agente arranca, elige sola la buena y conecta.
            monkeypatch.setenv("AGENTE_LOTES_TOKEN", "vieja")
            monkeypatch.setattr(ag, "_config_guardada", lambda: {"token": "otra"})
            monkeypatch.setattr(
                ag, "_llave_del_env_del_motor", lambda raiz=None: _MotorConLlave.LLAVE
            )
            assert ag.main(["--una-vez", "--url", url]) == 0
        finally:
            servidor.shutdown()
        salida = capsys.readouterr().out
        assert "Llave tomada de: el .env del motor" in salida
        assert "no reconoce la llave de: la variable AGENTE_LOTES_TOKEN de Windows" in salida
        assert "✓ Conectado" in salida

    def test_sin_red_no_se_descarta_ninguna_llave(self):
        """Sin respuesta no se puede saber si la llave sirve: no se tacha."""
        ag = _agente_mod()
        assert ag._elegir_llave("http://127.0.0.1:9", [("a", "x"), ("b", "y")]) == ("a", "x", [])

    def _bot(self, tmp_path, codigo: str) -> str:
        script = tmp_path / "bot.py"
        script.write_text(textwrap.dedent(codigo), encoding="utf-8")
        return f"{sys.executable} {script}"

    def test_el_bot_recibe_los_argumentos_tal_cual(self, tmp_path):
        ag = _agente_mod()
        cmd = self._bot(tmp_path, "import sys, json; print(json.dumps(sys.argv[1:]))")
        exito, registro, error = ag._correr_bot(cmd, {}, ["D:\\RUTA CON ESPACIOS", "--x", "a&b"])
        assert exito and error == ""
        assert json.loads(registro.strip().splitlines()[-1]) == [
            "D:\\RUTA CON ESPACIOS",
            "--x",
            "a&b",
        ]

    def test_un_bot_que_pide_teclado_no_se_queda_colgado(self, tmp_path):
        ag = _agente_mod()
        cmd = self._bot(tmp_path, 'r = input("Arrastre aqui el archivo: ")\nprint("nunca")')
        inicio = time.monotonic()
        exito, registro, error = ag._correr_bot(cmd, {}, [], limite_segundos=60)
        assert time.monotonic() - inicio < 30
        assert not exito and "EOFError" in registro and "código 1" in error

    def test_el_error_dice_la_ultima_linea_del_bot(self, tmp_path):
        ag = _agente_mod()
        cmd = self._bot(
            tmp_path,
            'import sys\nprint("ERROR: no existe la carpeta: D:\\\\X")\nsys.exit(2)',
        )
        exito, _, error = ag._correr_bot(cmd, {}, [])
        assert (
            not exito and error == "El bot terminó con código 2: ERROR: no existe la carpeta: D:\\X"
        )

    def test_acentos_y_simbolos_no_tumban_al_bot(self, tmp_path):
        ag = _agente_mod()
        cmd = self._bot(tmp_path, 'print("✓ facturación lista — 3 de 3 ❌ ninguna")')
        exito, registro, _ = ag._correr_bot(cmd, {}, [])
        assert exito and "✓ facturación lista" in registro

    def test_el_bot_recibe_la_url_y_la_llave_del_motor(self, tmp_path, monkeypatch):
        ag = _agente_mod()
        # Una llave vieja en las variables del PC no puede llegarle al radicador.
        monkeypatch.setenv("AGENTE_LOTES_TOKEN", "llave-vieja")
        monkeypatch.setenv("MOTOR_URL", "https://otro-lado")
        cmd = self._bot(
            tmp_path,
            'import os\nprint(os.environ["MOTOR_URL"], os.environ["AGENTE_LOTES_TOKEN"],'
            ' os.environ["BOT_PARAM_FACTURA"])',
        )
        exito, registro, _ = ag._correr_bot(
            cmd, {"factura": "HUS1"}, [], url="http://motor", token="llave-x"
        )
        assert exito and "http://motor llave-x HUS1" in registro

    def test_avisa_que_sigue_vivo_y_se_detiene_si_lo_cancelan(self, tmp_path, monkeypatch):
        ag = _agente_mod()
        monkeypatch.setattr(ag, "SEGUNDOS_ENTRE_AVANCES", 1)
        cmd = self._bot(
            tmp_path,
            "import time\nfor i in range(60):\n    print(f'factura {i}', flush=True)\n"
            "    time.sleep(0.5)",
        )
        avisos = []

        def avisar(mensaje):
            avisos.append(mensaje)
            return len(avisos) < 3  # al tercer aviso, «lo cancelaron»

        inicio = time.monotonic()
        exito, registro, error = ag._correr_bot(cmd, {}, [], avisar=avisar)
        assert time.monotonic() - inicio < 20
        assert not exito and error == "Cancelado desde la plataforma"
        assert any("factura" in a for a in avisos)
        assert "factura 0" in registro

    def test_el_tope_de_tiempo_detiene_al_bot(self, tmp_path):
        ag = _agente_mod()
        cmd = self._bot(tmp_path, "import time\ntime.sleep(60)")
        exito, _, error = ag._correr_bot(cmd, {}, [], limite_segundos=2)
        assert not exito and "límite" in error

    def test_el_aviso_llega_antes_de_que_el_servidor_lo_de_por_apagado(self):
        from app.api.routers.bots import SEGUNDOS_PARA_DARLO_POR_APAGADO

        ag = _agente_mod()
        assert ag.SEGUNDOS_ENTRE_AVANCES * 2 < SEGUNDOS_PARA_DARLO_POR_APAGADO
        assert ag.SEGUNDOS_ENTRE_CONSULTAS * 3 < SEGUNDOS_PARA_DARLO_POR_APAGADO


# ══════════════════════════════════════════════════════════════════════════
#  4) La cadena completa, con un bot de verdad
# ══════════════════════════════════════════════════════════════════════════


class TestDePuntaAPunta:
    def test_pantalla_agente_y_bot_de_verdad(self, cliente, tmp_path, monkeypatch, capsys):
        """El auditor llena el formulario de «Buscar factura en el share», el
        agente lo reclama, corre buscar_facturas.py sobre carpetas reales y la
        tarjeta del bot termina en verde con lo que el bot dijo."""
        compartida = tmp_path / "share radicacion"
        (compartida / "OCTUBRE").mkdir(parents=True)
        (compartida / "OCTUBRE" / "HUS0000533470_FEV.pdf").write_bytes(b"%PDF-1.4")
        (compartida / "HUS0000533470_HC.pdf").write_bytes(b"%PDF-1.4")
        (compartida / "HUS0000777777_FEV.pdf").write_bytes(b"%PDF-1.4")
        destino = tmp_path / "PAQUETE GLOSAS"

        r = cliente.post(
            "/bots/buscar-factura/ejecutar",
            json={
                "parametros": {
                    "carpeta": f'"{compartida}"',  # pegada con «Copiar como ruta»
                    "facturas": "HUS533470, 999999",
                    "destino": str(destino),
                }
            },
        )
        assert r.status_code == 200, r.text

        ag = _agente_mod()

        def por_la_api(url, token, ruta, cuerpo):
            resp = cliente.post(ruta, json=cuerpo, headers={"X-Agente-Token": token})
            return resp.status_code, (resp.json() if resp.content else {})

        monkeypatch.setattr(ag, "_llamar", por_la_api)
        assert ag.main(["--una-vez", "--url", "http://motor", "--token", TOKEN]) == 0

        copiados = sorted(p.name for p in (destino / "HUS533470").iterdir())
        assert copiados == ["HUS0000533470_FEV.pdf", "HUS0000533470_HC.pdf"]
        assert not (destino / "HUS0000777777").exists()

        ficha = cliente.get("/bots/buscar-factura").json()
        assert ficha["estado"] == "DISPONIBLE"
        ultima = ficha["ultima_ejecucion"]
        assert ultima["estado"] == "TERMINADO"
        # Con su zona: sin ella la tarjeta mostraba la corrida 5 horas después.
        assert ultima["terminado_en"].endswith("+00:00")
        assert ultima["creado_en"].endswith("+00:00")
        assert "Facturas con soportes: 1" in ultima["registro"]
        assert "999999" in (destino / "RESUMEN_BUSQUEDA.txt").read_text(encoding="utf-8")
        assert cliente.get("/bots").json()["agente"]["conectados"] == 1
        assert "Trabajo #" in capsys.readouterr().out  # la ventana del agente lo cuenta
