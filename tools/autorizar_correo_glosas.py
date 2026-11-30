"""autorizar_correo_glosas.py — el permiso, una sola vez, para que el motor envíe la
respuesta de glosa desde glosasydevoluciones@hus.gov.co (PN-86, 26-11-2026).

Yesid escogió no activar la verificación en dos pasos del buzón: «B. No activarla».
Lo usan varios gestores y el celular registrado es de sistemas. Sin esa verificación,
Google no da contraseña de aplicación. Por eso el motor envía con la autorización de
Google, que se da una sola vez desde el PC del motor.

USO (en el PC del motor, sesión normal, sin administrador):

    tools\\AUTORIZAR_CORREO_GLOSAS.cmd          (doble clic)

o en PowerShell:

    cd C:\\motor-glosas\\repo
    venv\\Scripts\\python.exe tools\\autorizar_correo_glosas.py --cliente "D:\\USUARIO CARTERA\\Downloads\\client_secret_XXXX.json"

QUÉ HACE
1. Lee el archivo del «ID de cliente de OAuth», de tipo «App de escritorio», que se baja
   de Google Cloud (docs/ENVIO_DEL_CORREO_DESDE_EL_BUZON.md dice cómo).
2. Abre el navegador en la página de Google. Ahí se escoge la cuenta y se acepta que
   el Motor de Glosas envíe correos. Pide solo el permiso de ENVIAR (gmail.send): el
   motor no puede leer el buzón.
3. Guarda la autorización en C:\\motor-glosas\\gmail_glosas.json, fuera del repositorio,
   si quien aceptó es glosasydevoluciones@hus.gov.co. Si fue otra cuenta, no guarda nada
   y retira ese permiso.

El motor la toma solo, sin reiniciarse. No muestra en pantalla ninguna clave ni
ningún token. Si se cambia la clave del buzón, Google retira el permiso: se vuelve a
correr este bot.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import http.server
import json
import os
import secrets
import threading
import time
import urllib.parse
import webbrowser
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional

RAIZ = Path(__file__).resolve().parents[1]
CUENTA_POR_OMISION = "glosasydevoluciones@hus.gov.co"
ALCANCE_ENVIAR = "https://www.googleapis.com/auth/gmail.send"
ALCANCES = f"openid email {ALCANCE_ENVIAR}"
URL_AUTORIZAR = "https://accounts.google.com/o/oauth2/v2/auth"
URL_TOKEN = "https://oauth2.googleapis.com/token"
URL_REVOCAR = "https://oauth2.googleapis.com/revoke"
NOMBRE = "gmail_glosas.json"


class NoSeAutorizo(Exception):
    """No quedó la autorización. El mensaje dice por qué y qué hacer."""


def salida_por_omision() -> Path:
    """Donde la busca el motor (`envio_de_la_respuesta.ruta_de_la_autorizacion`): al
    lado del repositorio. En el PC de cartera, C:\\motor-glosas\\gmail_glosas.json."""
    propia = (os.environ.get("GLOSAS_CORREO_CREDENCIALES") or "").strip()
    return Path(propia) if propia else RAIZ.parent / NOMBRE


def ruta_limpia(texto: object) -> Path:
    """La ruta tal como llega al arrastrar el archivo a la ventana.

    26-11-2026, en el PC de cartera: PowerShell la pegó entre comillas SENCILLAS
    ('D:\\USUARIO CARTERA\\Downloads\\client_secret_….json'), y el bot solo quitaba las
    dobles. Dijo que no era el archivo, cuando sí lo era. Se quitan las dos, y el «& »
    que PowerShell a veces pone delante."""
    t = str(texto or "").strip()
    if t.startswith("& "):
        t = t[2:].strip()
    while len(t) >= 2 and t[0] == t[-1] and t[0] in "'\"":
        t = t[1:-1].strip()
    return Path(t.strip("'\""))


def leer_el_cliente(ruta: Path) -> dict:
    """El ID de cliente de Google (el .json que empieza por «client_secret»)."""
    ruta = ruta_limpia(ruta)
    try:
        texto = ruta.read_text(encoding="utf-8")
    except FileNotFoundError as e:
        raise NoSeAutorizo(f"No encontré el archivo {ruta}.") from e
    except OSError as e:
        raise NoSeAutorizo(
            f"No pude abrir {ruta} ({e.strerror or type(e).__name__}). Revise la ruta, o "
            "arrastre otra vez el archivo a la ventana."
        ) from e
    try:
        datos = json.loads(texto)
    except ValueError as e:
        raise NoSeAutorizo(
            f"{ruta.name} no es el archivo del ID de cliente de Google: es un .json que "
            "se baja de Google Cloud y su nombre empieza por «client_secret»."
        ) from e
    if isinstance(datos, dict) and "web" in datos and "installed" not in datos:
        raise NoSeAutorizo(
            "Ese ID de cliente es de tipo «Aplicación web». En Google Cloud cree uno de tipo "
            "«App de escritorio» y baje ese."
        )
    cliente = datos.get("installed") if isinstance(datos, dict) else None
    if (
        not isinstance(cliente, dict)
        or not cliente.get("client_id")
        or not cliente.get("client_secret")
    ):
        raise NoSeAutorizo(
            f"{ruta.name} no trae el ID de cliente completo. Bájelo otra vez de Google Cloud "
            "(Credenciales → el ID de cliente de tipo «App de escritorio» → Descargar JSON)."
        )
    return {
        "client_id": str(cliente["client_id"]),
        "client_secret": str(cliente["client_secret"]),
        "auth_uri": str(cliente.get("auth_uri") or URL_AUTORIZAR),
        "token_uri": str(cliente.get("token_uri") or URL_TOKEN),
    }


def _pkce() -> tuple[str, str]:
    """El par que asegura que solo este bot puede cambiar el código por el permiso."""
    verificador = secrets.token_urlsafe(64)
    reto = base64.urlsafe_b64encode(hashlib.sha256(verificador.encode("ascii")).digest())
    return verificador, reto.decode("ascii").rstrip("=")


def _correo_del_id_token(id_token: Optional[str]) -> str:
    """El correo de quien aceptó. Llega de Google por https, en la respuesta al bot."""
    try:
        cuerpo = str(id_token or "").split(".")[1]
        cuerpo += "=" * (-len(cuerpo) % 4)
        return str(json.loads(base64.urlsafe_b64decode(cuerpo)).get("email") or "")
    except (IndexError, ValueError):
        return ""


class _LoQueLlego:
    def __init__(self) -> None:
        self.consulta: Optional[dict] = None
        self.evento = threading.Event()


def _servidor_local(llego: _LoQueLlego) -> http.server.HTTPServer:
    """Recibe, en este mismo equipo, la vuelta de la página de Google."""

    class Manejador(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 — nombre del estándar
            consulta = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if "code" not in consulta and "error" not in consulta:
                self.send_response(404)
                self.end_headers()
                return
            llego.consulta = {k: v[0] for k, v in consulta.items()}
            texto = (
                "Listo. Ya puede cerrar esta pestaña y volver a la ventana del motor."
                if "code" in consulta
                else "No se dio el permiso. Puede cerrar esta pestaña."
            )
            cuerpo = (
                "<!doctype html><meta charset='utf-8'><title>Motor de Glosas HUS</title>"
                f"<body style='font-family:sans-serif;padding:40px'><h2>{texto}</h2></body>"
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)
            llego.evento.set()

        def log_message(self, *_: object) -> None:
            pass

    return http.server.HTTPServer(("127.0.0.1", 0), Manejador)


def _revocar(cliente_http, permiso: str, url: str = URL_REVOCAR) -> None:
    """Retira un permiso que no se va a usar (el de una cuenta equivocada)."""
    try:
        cliente_http.post(url, data={"token": permiso})
    except Exception as e:  # noqa: BLE001 — no guardarlo es lo que importa
        # Se dice (28-11-2026): el permiso sigue vivo en Google hasta que se retire a mano.
        print(
            f"  No se pudo retirar en Google el permiso de la cuenta equivocada ({e}). "
            "Retírelo a mano en https://myaccount.google.com/permissions"
        )


def guardar(salida: Path, datos: dict) -> None:
    """Escribe la autorización de una vez (sin dejar un archivo a medias)."""
    salida = Path(salida)
    salida.parent.mkdir(parents=True, exist_ok=True)
    temporal = salida.with_name(salida.name + ".tmp")
    temporal.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        os.chmod(temporal, 0o600)
    except OSError:
        pass  # adorno: en Windows el permiso 600 no aplica; la autorización se guarda igual
    os.replace(temporal, salida)


def autorizar(
    archivo_del_cliente: Path,
    cuenta: str,
    salida: Path,
    *,
    abrir: Optional[Callable[[str], object]] = None,
    espera: float = 300,
    avisar: Callable[[str], object] = print,
    url_revocar: str = URL_REVOCAR,
) -> dict:
    """La autorización completa. Devuelve {cuenta, salida} o levanta `NoSeAutorizo`."""
    import httpx

    cliente = leer_el_cliente(archivo_del_cliente)
    verificador, reto = _pkce()
    estado = secrets.token_urlsafe(24)
    llego = _LoQueLlego()
    servidor = _servidor_local(llego)
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    vuelta = f"http://127.0.0.1:{servidor.server_address[1]}/"
    try:
        url = (
            cliente["auth_uri"]
            + "?"
            + urllib.parse.urlencode(
                {
                    "client_id": cliente["client_id"],
                    "redirect_uri": vuelta,
                    "response_type": "code",
                    "scope": ALCANCES,
                    "access_type": "offline",
                    "prompt": "consent",
                    "login_hint": cuenta,
                    "state": estado,
                    "code_challenge": reto,
                    "code_challenge_method": "S256",
                }
            )
        )
        avisar(f"Se abre el navegador. Escoja la cuenta {cuenta} y pulse «Permitir».")
        avisar("Si el navegador no se abre, copie esta dirección en Chrome:\n  " + url)
        (abrir or webbrowser.open)(url)
        limite = time.monotonic() + espera
        ultimo = time.monotonic()
        while not llego.evento.wait(2):
            if time.monotonic() > limite:
                raise NoSeAutorizo(
                    f"Pasaron {int(espera // 60)} minutos sin respuesta del navegador. No se "
                    "guardó nada: vuelva a correr el bot."
                )
            if time.monotonic() - ultimo >= 30:
                avisar("  … sigo esperando que acepte en el navegador.")
                ultimo = time.monotonic()
    finally:
        servidor.shutdown()
        servidor.server_close()

    consulta = llego.consulta or {}
    if consulta.get("state") != estado:
        raise NoSeAutorizo(
            "La respuesta del navegador no es de esta autorización (puede ser una pestaña "
            "vieja). No se guardó nada: vuelva a correr el bot."
        )
    if consulta.get("error"):
        raise NoSeAutorizo(
            f"Google no dio el permiso ({consulta['error']}). Si fue por error, vuelva a "
            "correr el bot y pulse «Permitir». No se guardó nada."
        )
    with httpx.Client(timeout=30) as cliente_http:
        try:
            r = cliente_http.post(
                cliente["token_uri"],
                data={
                    "code": consulta.get("code", ""),
                    "client_id": cliente["client_id"],
                    "client_secret": cliente["client_secret"],
                    "redirect_uri": vuelta,
                    "grant_type": "authorization_code",
                    "code_verifier": verificador,
                },
            )
        except httpx.HTTPError as e:
            raise NoSeAutorizo(
                f"No se pudo hablar con Google ({type(e).__name__}): revise la red del PC y "
                "vuelva a correr el bot. No se guardó nada."
            ) from e
        if r.status_code != 200:
            try:
                motivo = r.json().get("error_description") or r.json().get("error") or ""
            except ValueError:
                motivo = ""
            raise NoSeAutorizo(
                f"Google no entregó la autorización ({r.status_code} {motivo}). Vuelva a "
                "correr el bot. No se guardó nada."
            )
        datos = r.json()
        permiso = str(datos.get("refresh_token") or "")
        quien = _correo_del_id_token(datos.get("id_token"))
        alcance = str(datos.get("scope") or "").split()
        if quien.lower() != cuenta.lower():
            if permiso:
                _revocar(cliente_http, permiso, url_revocar)
            raise NoSeAutorizo(
                f"Quien aceptó fue {quien or 'otra cuenta'}, no {cuenta}. No se guardó nada y "
                f"ese permiso se retiró. Vuelva a correr el bot y escoja {cuenta}."
            )
        if ALCANCE_ENVIAR not in alcance:
            if permiso:
                _revocar(cliente_http, permiso, url_revocar)
            raise NoSeAutorizo(
                "No quedó el permiso de enviar: en la página de Google tiene que quedar marcada "
                "la casilla de enviar correo en su nombre. Vuelva a correr el bot. No se guardó "
                "nada."
            )
        if not permiso:
            raise NoSeAutorizo(
                "Google no entregó el permiso duradero. En la cuenta de Google, en Seguridad → "
                "Conexiones con terceros, quite el Motor de Glosas y vuelva a correr el bot."
            )
    guardar(
        salida,
        {
            "cuenta": quien,
            "client_id": cliente["client_id"],
            "client_secret": cliente["client_secret"],
            "refresh_token": permiso,
            "token_uri": cliente["token_uri"],
            "alcance": ALCANCE_ENVIAR,
            "autorizado_en": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "nota": (
                "La escribió tools/autorizar_correo_glosas.py (PN-86). Es el permiso del "
                "motor para enviar desde el buzón: no se sube al repositorio ni se comparte."
            ),
        },
    )
    return {"cuenta": quien, "salida": str(salida)}


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="El permiso, una sola vez, para que el motor envíe desde el buzón (PN-86)."
    )
    ap.add_argument(
        "--cliente",
        type=Path,
        default=None,
        help="El .json del ID de cliente de Google (tipo «App de escritorio»).",
    )
    ap.add_argument(
        "--cuenta",
        default=(os.environ.get("GLOSAS_CORREO_USUARIO") or CUENTA_POR_OMISION).strip(),
        help=f"La cuenta que debe aceptar (por omisión {CUENTA_POR_OMISION}).",
    )
    ap.add_argument(
        "--salida",
        type=Path,
        default=None,
        help="Dónde guardar la autorización (por omisión, al lado del repositorio).",
    )
    ap.add_argument(
        "--sin-navegador",
        action="store_true",
        help="No abre el navegador: muestra la dirección para copiarla.",
    )
    ap.add_argument("--espera", type=int, default=300, help="Segundos para aceptar (300).")
    a = ap.parse_args(argv)

    cliente = a.cliente
    if cliente is None:
        print("Arrastre a esta ventana el archivo .json del ID de cliente de Google y pulse")
        cliente = ruta_limpia(input("Enter: "))
    salida = a.salida or salida_por_omision()
    if RAIZ in salida.resolve().parents:
        print(
            f"OJO: {salida} queda dentro del repositorio. Es mejor fuera ({RAIZ.parent / NOMBRE})."
        )
    try:
        hecho = autorizar(
            cliente,
            a.cuenta,
            salida,
            abrir=(lambda _url: None) if a.sin_navegador else None,
            espera=a.espera,
        )
    except NoSeAutorizo as e:
        print(f"\n[X] {e}")
        return 1
    print(f"\n[OK] Listo: el motor ya puede enviar desde {hecho['cuenta']}.")
    print(f"     La autorización quedó en {hecho['salida']}. No la comparta ni la suba.")
    print("     El motor la toma solo, sin reiniciar. Pruébelo en «Marcar radicada» con")
    print("     «Enviar una prueba al buzón».")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
