"""Agente universal de bots del HUS: reclama trabajos de la cola y los corre.

Corre en un PC del hospital (doble clic en AGENTE_BOTS.cmd, sesión normal,
sin administrador). Cada pocos segundos le pregunta a la plataforma si hay
trabajo encolado; si lo hay, corre el bot que corresponda con los datos que
se llenaron en el formulario, muestra lo que el bot va diciendo, y reporta
el resultado — la tarjeta del bot en la pantalla de Automatización se
actualiza sola.

Usa el MISMO token del agente de lotes (AGENTE_LOTES_TOKEN) y la misma
URL (MOTOR_GLOSAS_URL): si el agente de lotes ya está configurado en ese
PC, este no pide nada nuevo. En el PC donde corre el motor ni eso: lee la
llave del `.env` del motor y le habla directo, sin pasar por internet.

07-10-2026 — POR QUÉ NINGÚN BOT HABÍA CORRIDO NUNCA DESDE LA PLATAFORMA:
  1. Cloudflare (delante del dominio) corta con 403 «error code: 1010» a
     todo programa que se presenta como «Python-urllib». Al agente de lotes
     le pasó el 17-07-2026 y se arregló presentándose como navegador; a este
     nunca se le puso. Cada consulta rebotaba: el agente no llegaba a la app.
  2. Lo que se escribía en la pantalla viajaba como variables BOT_PARAM_*
     que ningún bot lee. Ahora viaja como la lista exacta de argumentos.
  3. Un bot que pedía algo por teclado se quedaba esperando para siempre.
     Ahora no tiene teclado: el `input()` termina de una vez.
  4. Si el servidor no contestaba (motor reiniciando, sin red), el agente
     se cerraba con un error técnico. Ahora espera y lo vuelve a intentar.
"""

from __future__ import annotations

import argparse
import collections
import json
import os
import re
import shlex
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

# La misma que `VERSION_AGENTE` de app/services/bots_hus.py (hay prueba).
VERSION = "2026-12-17.1"

RAIZ = Path(__file__).resolve().parent.parent
SEGUNDOS_ENTRE_CONSULTAS = 10
LIMITE_SEGUNDOS_BOT = 60 * 60  # si el servidor no dice otro tope
SEGUNDOS_ENTRE_AVANCES = 15  # cada cuánto se reporta lo que va diciendo el bot
SEGUNDOS_LATIDO_OCUPADO = 30  # mientras sube un lote de Excel, «sigo vivo»
MOTOR_LOCAL = "http://127.0.0.1:8080"  # el motor de producción en su propio PC
# 17-12-2026 (HUS0000582761, 14:13): el agente arrancó mientras el motor se reiniciaba
# (autodespliegue YA), no lo vio en este PC y se quedó con la dirección de internet.
# Cuando falló la red («getaddrinfo failed») perdió el motor, que seguía aquí mismo.
# Si nadie le dio una dirección, cada tanto vuelve a mirar si el motor está en este PC.
SEGUNDOS_ENTRE_VISTAS_AL_MOTOR_LOCAL = 120

# Lo mismo que hizo el agente de lotes (tools/agente_lotes.py, UA_AGENTE):
# con un nombre de navegador, Cloudflare deja pasar la consulta.
UA_AGENTE = f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AgenteBotsHUS/{VERSION}"


def _config_guardada() -> dict:
    """La misma configuración que guarda la ventana del agente de lotes."""
    base = os.environ.get("APPDATA") or str(Path.home())
    ruta = Path(base) / "MotorGlosasHUS" / "agente_lotes.json"
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _llave_del_env_del_motor(raiz: Path = RAIZ) -> str:
    """En el PC del motor, la llave ya está escrita en su `.env`.

    Se lee como la lee el motor (python-dotenv): admite «export », comillas y
    un comentario al final del renglón, y si aparece dos veces vale la última.
    """
    try:
        lineas = (raiz / ".env").read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        return ""
    llave = ""
    for linea in lineas:
        texto = linea.strip()
        if texto.startswith("export "):
            texto = texto[len("export ") :].lstrip()
        clave, igual, valor = texto.partition("=")
        if not igual or clave.strip() != "AGENTE_LOTES_TOKEN":
            continue
        valor = valor.strip()
        if valor[:1] in ("'", '"'):
            cierre = valor.find(valor[0], 1)
            valor = valor[1:cierre] if cierre > 0 else valor[1:]
        else:
            valor = re.split(r"\s+#", valor, maxsplit=1)[0].strip()
        llave = valor
    return llave


def _llaves_candidatas(token_orden: str, config: dict, raiz: Path = RAIZ) -> list[tuple[str, str]]:
    """Todas las llaves que hay en este PC, de la más explícita a la del motor."""
    vistas: set[str] = set()
    salida: list[tuple[str, str]] = []
    for origen, llave in (
        ("la orden --token", token_orden),
        ("la variable AGENTE_LOTES_TOKEN de Windows", os.environ.get("AGENTE_LOTES_TOKEN", "")),
        ("agente_lotes.json (la del agente de lotes)", str(config.get("token") or "")),
        ("el .env del motor", _llave_del_env_del_motor(raiz)),
    ):
        llave = (llave or "").strip()
        if llave and llave not in vistas:
            vistas.add(llave)
            salida.append((origen, llave))
    return salida


def _elegir_llave(url: str, candidatas: list[tuple[str, str]]) -> tuple[str, str, list[str]]:
    """Prueba las llaves del PC y se queda con la que el motor reconoce.

    07-10-2026: en PCSINAC07 el agente tomaba la primera que encontraba —la de
    agente_lotes.json o la de una variable de Windows— y el motor no la
    reconocía, aunque la buena estaba en su propio .env. La prueba no cambia
    nada: pide el avance de un trabajo que no existe. 404 = la llave pasó la
    puerta (y no encontró el trabajo); 401 = el motor no la reconoce. Con
    cualquier otra respuesta (sin red, motor sin llave) no se puede saber: se
    usa esa y el ciclo explica qué pasa. Devuelve (origen, llave, rechazadas).
    """
    rechazadas: list[str] = []
    for origen, llave in candidatas:
        estado, _ = _llamar(url, llave, "/bots/trabajos/0/progreso", {"mensaje": "prueba de llave"})
        if estado == 401:
            rechazadas.append(origen)
            continue
        return origen, llave, rechazadas
    return "", "", rechazadas


def _motor_en_este_pc(url: str = MOTOR_LOCAL) -> bool:
    """¿El motor de producción corre aquí mismo? Entonces se le habla directo."""
    peticion = urllib.request.Request(url + "/health", headers={"User-Agent": UA_AGENTE})
    try:
        with urllib.request.urlopen(peticion, timeout=3) as r:
            return r.status == 200 and json.loads(r.read() or b"{}").get("status") == "ok"
    except Exception:
        return False


def motor_al_que_hablar(
    url: str, puede_pasar_al_local: bool, *, fallo: bool, toca_mirar: bool
) -> tuple[str, str]:
    """La dirección del motor para la siguiente consulta, y qué se cambió ('' si nada).

    Si nadie le dio una dirección al agente (`puede_pasar_al_local`) y está hablándole
    al motor por internet, vuelve a mirar si el motor contesta en este mismo PC: cuando
    la última consulta falló, o cada `SEGUNDOS_ENTRE_VISTAS_AL_MOTOR_LOCAL`. Si contesta,
    se queda con él: no depende de la red ni de Cloudflare. Una dirección dada (la orden
    o MOTOR_GLOSAS_URL) no se cambia nunca."""
    if not puede_pasar_al_local or url == MOTOR_LOCAL or not (fallo or toca_mirar):
        return url, ""
    if not _motor_en_este_pc():
        return url, ""
    return MOTOR_LOCAL, (
        f"El motor contesta en este mismo PC: sigo con {MOTOR_LOCAL} en vez de {url} "
        "(así no dependo de la red ni de internet)."
    )


def _llamar(url: str, token: str, ruta: str, cuerpo: dict | None) -> tuple[int, dict]:
    """POST al motor. Nunca revienta: si no hay respuesta devuelve (0, …)."""
    datos = json.dumps(cuerpo or {}).encode("utf-8")
    peticion = urllib.request.Request(
        url.rstrip("/") + ruta,
        data=datos,
        headers={
            "Content-Type": "application/json",
            "X-Agente-Token": token,
            "User-Agent": UA_AGENTE,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(peticion, timeout=30) as r:
            if r.status == 204:
                return 204, {}
            return r.status, json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        try:
            crudo = e.read().decode("utf-8", errors="replace")
        except Exception:
            crudo = ""
        try:
            return e.code, json.loads(crudo or "{}")
        except Exception:
            return e.code, {"_cuerpo": crudo[:300]}
    except Exception as e:  # sin red, motor reiniciando, DNS…
        return 0, {"_error": f"{type(e).__name__}: {e}"}


def explicar(estado: int, respuesta: dict) -> str:
    """Qué quiere decir la respuesta del servidor, para quien mira la ventana."""
    if estado == 0:
        return (
            "No hay respuesta del motor ("
            + str(respuesta.get("_error", ""))[:120]
            + "). ¿Está prendido y hay red? Se reintenta solo."
        )
    if estado == 401:
        return (
            "El motor no reconoce la llave (AGENTE_LOTES_TOKEN). Debe ser la "
            "misma que usa el motor: la de su .env, o la de las variables de la "
            "cuenta de Windows con la que arranca el motor."
        )
    if estado == 403:
        cuerpo = str(respuesta.get("_cuerpo", ""))
        if "1010" in cuerpo or "cloudflare" in cuerpo.lower():
            return (
                "Cloudflare está bloqueando al agente (error 1010), no el motor. "
                "En Cloudflare: Security → Bots → apagar Bot Fight Mode, o una "
                "regla WAF que deje pasar /bots/trabajos/*."
            )
        return "El servidor respondió 403 (prohibido): " + (cuerpo[:150] or "sin detalle")
    if estado == 404:
        return "Esa URL no es la del motor (404). Revise MOTOR_GLOSAS_URL."
    if estado == 503:
        return (
            "El motor no tiene llave para agentes: falta AGENTE_LOTES_TOKEN en "
            "su .env (después de agregarla, reinicie el motor)."
        )
    return f"El servidor respondió {estado}."


def _armar_orden(comando: str, argumentos: list[str]) -> list[str]:
    """El comando del catálogo + los argumentos del formulario, como lista.

    «py» se cambia por el mismo Python que corre este agente (el que tiene
    instaladas las librerías), y la ruta del bot se vuelve absoluta.
    """
    piezas = shlex.split(comando, posix=(os.name != "nt"))
    if piezas and piezas[0].lower() in ("py", "py.exe", "python", "python.exe", "python3"):
        piezas[0] = sys.executable
        if len(piezas) > 1 and piezas[1].endswith(".py") and not Path(piezas[1]).is_absolute():
            piezas[1] = str(RAIZ / piezas[1])
    return piezas + [str(a) for a in (argumentos or [])]


def _entorno(parametros: dict, url: str = "", token: str = "") -> dict:
    entorno = dict(os.environ)
    # Compatibilidad: los parámetros también van como BOT_PARAM_<NOMBRE>.
    for clave, valor in (parametros or {}).items():
        entorno[f"BOT_PARAM_{str(clave).upper()}"] = str(valor)
    # Sin esto, en Windows un bot que imprime «✓» con la salida capturada
    # se cae con UnicodeEncodeError (la consola capturada no es UTF-8).
    entorno["PYTHONIOENCODING"] = "utf-8"
    entorno["PYTHONUTF8"] = "1"
    entorno["PYTHONUNBUFFERED"] = "1"
    # Los radicadores le hablan al motor con la misma URL y la misma llave que
    # el agente ya comprobó. Se pisan a propósito: si en el PC hay una
    # variable con una llave vieja, el bot heredaría esa y el motor lo
    # rechazaría.
    if url:
        entorno["MOTOR_URL"] = url
        entorno["MOTOR_GLOSAS_URL"] = url
    if token:
        entorno["AGENTE_LOTES_TOKEN"] = token
    return entorno


def _matar(proceso: subprocess.Popen) -> None:
    """Detiene el bot y lo que haya abierto (el navegador, por ejemplo)."""
    try:
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(proceso.pid)],
                capture_output=True,
                timeout=30,
            )
        else:
            proceso.kill()
    except Exception:
        pass  # adorno: matar el bot que se pasó de tiempo: si ya había terminado, no hay qué matar
    try:
        proceso.wait(timeout=10)
    except Exception:
        pass  # adorno: esperar a que cierre: el bot ya se mandó a matar


def _correr_bot(
    comando: str,
    parametros: dict,
    argumentos: list[str] | None = None,
    limite_segundos: int = LIMITE_SEGUNDOS_BOT,
    avisar=None,
    url: str = "",
    token: str = "",
    eco: bool = False,
) -> tuple[bool, str, str]:
    """Corre el bot y devuelve (salió bien, lo que dijo, el error).

    `avisar(mensaje)` se llama cada tanto con lo último que dijo el bot; si
    devuelve False, el trabajo fue cancelado desde la pantalla y el bot se
    detiene. El bot NO tiene teclado: un `input()` termina de una vez en vez
    de dejarlo esperando para siempre.
    """
    orden = _armar_orden(comando, argumentos or [])
    ultimas: collections.deque[str] = collections.deque(maxlen=400)

    try:
        proceso = subprocess.Popen(
            orden,
            cwd=str(RAIZ),
            env=_entorno(parametros, url, token),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
    except FileNotFoundError:
        return False, "", f"No se encontró el comando: {comando}"
    except Exception as e:  # el agente nunca se cae por un bot roto
        return False, "", f"{type(e).__name__}: {e}"

    def _leer() -> None:
        for linea in proceso.stdout:
            linea = linea.rstrip()
            ultimas.append(linea)
            if eco:
                print("   │ " + linea, flush=True)

    lector = threading.Thread(target=_leer, daemon=True)
    lector.start()

    inicio = time.monotonic()
    ultimo_aviso = inicio
    cancelado = vencido = False
    while proceso.poll() is None:
        time.sleep(1)
        ahora = time.monotonic()
        if ahora - inicio > limite_segundos:
            vencido = True
            _matar(proceso)
            break
        if avisar and ahora - ultimo_aviso >= SEGUNDOS_ENTRE_AVANCES:
            ultimo_aviso = ahora
            minutos = int((ahora - inicio) // 60)
            dicho = next((x for x in reversed(ultimas) if x.strip()), "")
            mensaje = f"[{minutos} min] {dicho}"[:900] if dicho else f"Corriendo ({minutos} min)…"
            if avisar(mensaje) is False:
                cancelado = True
                _matar(proceso)
                break
    lector.join(timeout=10)

    registro = "\n".join(ultimas)[-18000:]
    if cancelado:
        return False, registro, "Cancelado desde la plataforma"
    if vencido:
        return False, registro, f"El bot superó el límite de {limite_segundos // 60} minutos"
    codigo = proceso.returncode
    if codigo == 0:
        return True, registro, ""
    ultima = next((x.strip() for x in reversed(ultimas) if x.strip()), "")
    return (
        False,
        registro,
        f"El bot terminó con código {codigo}" + (f": {ultima}" if ultima else ""),
    )


def _hora() -> str:
    return datetime.now().strftime("%H:%M:%S")


# ─── La cola de lotes de Excel (la del Agente de Lotes) ─────────────────
# 07-10-2026: Yesid pidió subir el Excel de respuestas desde «Radicar en
# portales» y que de ahí las suba al portal. Esa cola ya existía (COOSALUD y
# SIMED) pero la atendía otra ventana, AgenteLotes.pyw. Este agente la
# atiende también, con la misma función de agente_lotes.py —sin copiarla—,
# para que una sola ventana haga todo. Uno a la vez: mientras sube un lote no
# toma trabajos de la cola, así dos robots nunca abren el mismo portal.


def _modulo_lotes():
    """tools/agente_lotes.py: el mismo módulo que usa la ventana de lotes."""
    if "agente_lotes" in sys.modules:
        return sys.modules["agente_lotes"]
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "agente_lotes", Path(__file__).resolve().parent / "agente_lotes.py"
    )
    modulo = importlib.util.module_from_spec(spec)
    sys.modules["agente_lotes"] = modulo
    spec.loader.exec_module(modulo)
    return modulo


_ULTIMO_AVISO_LOTES: list[float] = []  # cuándo se dijo el último error de la cola


def _reclamar_lote(url: str, llave: str, equipo: str):
    """(api, tarea) si hay un lote de Excel esperando; (None, None) si no.

    Si la cola de lotes falla, se dice en la ventana (una vez cada 5 min):
    callarlo dejaría la pantalla diciendo «En cola» sin que nadie sepa por qué.
    """
    try:
        api = _modulo_lotes().ApiLotes(url, llave, equipo)
        tarea = api.reclamar()
    except Exception as e:  # el agente nunca se cae por esto
        if not _ULTIMO_AVISO_LOTES or time.monotonic() - _ULTIMO_AVISO_LOTES[-1] > 300:
            _ULTIMO_AVISO_LOTES[:] = [time.monotonic()]
            print(f"[{_hora()}] ⚠ No pude mirar los Excel en cola: {type(e).__name__}: {e}")
        return None, None
    return (api, tarea) if tarea else (None, None)


def _opciones_lotes() -> argparse.Namespace:
    """Las mismas opciones que guarda la ventana del Agente de Lotes."""
    config = _config_guardada()
    return argparse.Namespace(
        workdir=Path(config.get("workdir") or (Path.home() / "lotes_agente")),
        indice=Path(config["indice"]) if config.get("indice") else None,
        cerrar_residuales=bool(config.get("cerrar_residuales")),
        con_cabeza=bool(config.get("con_cabeza")),
    )


def _atender_lote(url: str, llave: str, equipo: str, api, tarea: dict) -> None:
    """Sube un lote de Excel al portal y avisa que sigue vivo mientras tanto."""
    portal = tarea.get("pagador") or tarea.get("tipo")
    if tarea.get("solo"):
        que = (
            f"Piloto: subiendo al portal solo la factura {tarea['solo']} "
            f"(lote #{tarea.get('lote_id')} de {portal})"
        )
    else:
        que = (
            f"Subiendo al portal el lote #{tarea.get('lote_id')} de {portal} "
            f"({tarea.get('total_facturas', '?')} facturas)"
        )
    opciones = _opciones_lotes()
    print(f"\n[{_hora()}] → {que}")
    print(f"   Carpeta de trabajo: {opciones.workdir / ('lote_' + str(tarea.get('lote_id')))}")
    parar = threading.Event()

    def latir() -> None:
        while True:
            _llamar(
                url,
                llave,
                "/bots/agentes/latido",
                {"equipo": equipo, "version": VERSION, "ocupado": que},
            )
            if parar.wait(SEGUNDOS_LATIDO_OCUPADO):
                return

    hilo = threading.Thread(target=latir, daemon=True)
    hilo.start()
    try:
        if _modulo_lotes().procesar_tarea(api, tarea, opciones) is False:
            print(
                f"[{_hora()}]   ❌ lote #{tarea.get('lote_id')}: el robot terminó con error "
                "(arriba dice por qué). La pantalla «Radicar en portales» también lo dice."
            )
        else:
            print(
                f"[{_hora()}]   ✓ lote #{tarea.get('lote_id')} terminado: el detalle por "
                "factura está en «Radicar en portales»."
            )
    except Exception as e:  # el agente nunca se cae por un lote roto
        print(f"[{_hora()}]   ❌ lote #{tarea.get('lote_id')}: {type(e).__name__}: {e}")
        try:
            api.completar(
                tarea["tarea_id"],
                False,
                [],
                f"El agente no pudo con el lote: {type(e).__name__}: {e}"[:3900],
            )
        except Exception as e_aviso:  # noqa: BLE001
            # Se dice (28-11-2026): si no, el motor seguía mostrando el lote «en curso».
            print(f"[{_hora()}] ⚠ No se pudo avisarle al motor que el lote falló: {e_aviso}")
    finally:
        parar.set()
        hilo.join(timeout=5)
        _llamar(
            url,
            llave,
            "/bots/agentes/latido",
            {"equipo": equipo, "version": VERSION, "ocupado": ""},
        )


def _atender(url: str, token: str, equipo: str, trabajo: dict) -> None:
    """Corre un trabajo reclamado, de principio a fin."""
    tid = trabajo["trabajo_id"]
    comando = trabajo.get("comando") or ""
    argumentos = trabajo.get("argumentos") or []
    print(f"\n[{_hora()}] → Trabajo #{tid}: {trabajo.get('bot_id')}")
    if not comando:
        _llamar(
            url,
            token,
            f"/bots/trabajos/{tid}/finalizar",
            {"exito": False, "error": "El bot no tiene comando configurado"},
        )
        print("   ❌ el bot no tiene comando configurado")
        return
    print("   " + " ".join(shlex.quote(p) for p in _armar_orden(comando, argumentos)))

    def avisar(mensaje: str) -> bool:
        estado, _ = _llamar(url, token, f"/bots/trabajos/{tid}/progreso", {"mensaje": mensaje})
        return estado != 409  # 409 = lo cancelaron desde la pantalla

    if not avisar(f"Corriendo en {equipo}…"):
        print(f"[{_hora()}]   ⛔ el trabajo #{tid} se canceló antes de empezar")
        return
    exito, registro, error = _correr_bot(
        comando,
        trabajo.get("parametros") or {},
        argumentos,
        int(trabajo.get("limite_segundos") or LIMITE_SEGUNDOS_BOT),
        avisar=avisar,
        url=url,
        token=token,
        eco=True,
    )
    estado, _ = _llamar(
        url,
        token,
        f"/bots/trabajos/{tid}/finalizar",
        {"exito": exito, "registro": registro, "error": error},
    )
    if estado == 409:
        print(f"[{_hora()}]   ⛔ el trabajo #{tid} se canceló desde la plataforma")
    else:
        print(f"[{_hora()}]   {'✓ terminado' if exito else '❌ ' + error}")


def main(argv=None) -> int:
    config = _config_guardada()
    parser = argparse.ArgumentParser(description="Agente universal de bots del HUS")
    parser.add_argument("--url", default="", help="URL del motor (si no, se busca sola).")
    parser.add_argument("--token", default="", help="Llave AGENTE_LOTES_TOKEN.")
    parser.add_argument("--una-vez", action="store_true", help="Atiende un trabajo y sale")
    parser.add_argument(
        "--sin-lotes",
        action="store_true",
        help="No atender los lotes de Excel (si en este PC sigue abierto el Agente de Lotes).",
    )
    args = parser.parse_args(argv)

    url = args.url or os.environ.get("MOTOR_GLOSAS_URL", "")
    origen_url = "la orden o MOTOR_GLOSAS_URL"
    # Sin dirección dada, el motor de este PC manda siempre que conteste.
    puede_pasar_al_local = not url
    if not url and _motor_en_este_pc():
        url, origen_url = MOTOR_LOCAL, "el motor corre en este mismo PC"
    if not url:
        url, origen_url = config.get("url", ""), "la configuración del agente de lotes"
    if not url:
        print(
            "ERROR: no sé a qué motor hablarle.\n"
            "  · URL: MOTOR_GLOSAS_URL (ej. https://iaglosassinac.help)\n"
            "Es la misma del agente de lotes: si ya lo configuró en este PC "
            "(AgenteLotes.pyw), este la toma sola."
        )
        return 2
    if not _llaves_candidatas(args.token, config):
        print(
            "ERROR: en este PC no hay ninguna llave del motor (AGENTE_LOTES_TOKEN).\n"
            "Es la misma del .env del servidor y la del agente de lotes: si ya lo "
            "configuró en este PC (AgenteLotes.pyw), este la toma sola."
        )
        return 2

    equipo = socket.gethostname()
    print(f"Agente de bots v{VERSION} en {equipo}")
    print(f"Motor: {url}  ({origen_url})")
    print(
        f"Consulto cada {SEGUNDOS_ENTRE_CONSULTAS} s. Deje esta ventana abierta mientras use los bots."
    )
    if not args.sin_lotes:
        print("También subo a los portales los lotes de Excel de «Radicar en portales».")
    llave = ""
    ultimo_estado = None
    ultimo_aviso = 0.0
    ultima_vista_local = time.monotonic()
    while True:
        toca_mirar = time.monotonic() - ultima_vista_local > SEGUNDOS_ENTRE_VISTAS_AL_MOTOR_LOCAL
        if toca_mirar or ultimo_estado == 0:
            url, cambio = motor_al_que_hablar(
                url, puede_pasar_al_local, fallo=ultimo_estado == 0, toca_mirar=toca_mirar
            )
            ultima_vista_local = time.monotonic()
            if cambio:
                print(f"[{_hora()}] ✓ {cambio}")
                ultimo_estado = None
        if not llave:
            origen, llave, rechazadas = _elegir_llave(
                url, _llaves_candidatas(args.token, _config_guardada())
            )
            if rechazadas and llave:
                print(
                    f"[{_hora()}] ⚠ El motor no reconoce la llave de: {'; '.join(rechazadas)}. "
                    "Si el agente de lotes usa esa, actualícela: es la misma."
                )
            if llave:
                print(f"[{_hora()}] ✓ Llave tomada de: {origen}.")
            else:
                if ultimo_estado != "sin llave" or time.monotonic() - ultimo_aviso > 300:
                    print(
                        f"[{_hora()}] ⚠ El motor no reconoce ninguna de las llaves de este PC "
                        f"({'; '.join(rechazadas)}). La que usa el motor está en AGENTE_LOTES_TOKEN "
                        "de su .env, o en las variables de la cuenta de Windows con la que arranca. "
                        "Vuelvo a probar cada minuto."
                    )
                    ultimo_aviso = time.monotonic()
                ultimo_estado = "sin llave"
                if args.una_vez:
                    return 1
                time.sleep(60)
                continue
        estado, respuesta = _llamar(
            url, llave, "/bots/trabajos/reclamar", {"equipo": equipo, "version": VERSION}
        )
        if estado == 200 and respuesta.get("trabajo_id"):
            _atender(url, llave, equipo, respuesta)
            ultimo_estado = None  # que vuelva a decir «conectado»
            if args.una_vez:
                return 0
            continue  # puede haber más en cola: se pregunta de una vez
        if estado == 401:
            llave = ""  # el motor cambió la llave: se vuelven a probar las del PC
            ultimo_estado = None
            continue
        if estado == 204 and not args.sin_lotes:
            api_lotes, tarea = _reclamar_lote(url, llave, equipo)
            if tarea:
                _atender_lote(url, llave, equipo, api_lotes, tarea)
                ultimo_estado = None
                if args.una_vez:
                    return 0
                continue  # puede haber más: se pregunta de una vez
        if estado in (200, 204):
            if ultimo_estado not in (200, 204):
                print(f"[{_hora()}] ✓ Conectado. Esperando trabajos…")
        elif estado != ultimo_estado or time.monotonic() - ultimo_aviso > 300:
            print(f"[{_hora()}] ⚠ {explicar(estado, respuesta)}")
            ultimo_aviso = time.monotonic()
        ultimo_estado = estado
        if args.una_vez:
            return 0 if estado in (200, 204) else 1
        time.sleep(SEGUNDOS_ENTRE_CONSULTAS)


if __name__ == "__main__":
    sys.exit(main())
