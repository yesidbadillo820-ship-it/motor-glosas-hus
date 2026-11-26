"""El bot que da el permiso, una sola vez, para enviar desde el buzón (PN-86, 26-11-2026).

Yesid escogió no activar la verificación en dos pasos del buzón: «B. No activarla».
El motor envía con la autorización de Google, que se da con
`tools/AUTORIZAR_CORREO_GLOSAS.cmd` desde el PC del motor.

Se prueba contra un Google de mentiras (`tests/correo_falso.py`). El «navegador» de la
prueba hace lo que hace la página de Google: vuelve al bot con el código.
"""

from __future__ import annotations

import json
import threading
import urllib.parse
import urllib.request
from pathlib import Path

import pytest

from app.services import envio_de_la_respuesta as er
from tests.correo_falso import (
    CLIENTE_ID,
    CLIENTE_SECRETO,
    CODIGO,
    PERMISO_DE_UN_RATO,
    PERMISO_DURADERO,
    ServidorDeGoogleFalso,
)
from tools import autorizar_correo_glosas as bot

RAIZ = Path(__file__).resolve().parents[2]
CUENTA = "glosasydevoluciones@hus.gov.co"


@pytest.fixture
def google():
    with ServidorDeGoogleFalso() as g:
        yield g


@pytest.fixture
def cliente(tmp_path, google):
    ruta = tmp_path / "client_secret_prueba.json"
    ruta.write_text(
        json.dumps(
            {
                "installed": {
                    "client_id": CLIENTE_ID,
                    "client_secret": CLIENTE_SECRETO,
                    "auth_uri": google.url_autorizar,
                    "token_uri": google.url_token,
                }
            }
        ),
        encoding="utf-8",
    )
    return ruta


def _navegador(google, *, responder=None, registrar_reto=True, vistos=None):
    """La página de Google: mira la dirección y vuelve al bot con el código."""

    def abrir(url: str) -> None:
        q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlparse(url).query).items()}
        if vistos is not None:
            vistos.append(q)
        if registrar_reto:
            google.reto = q["code_challenge"]
        vuelta = responder(q) if responder else {"code": CODIGO, "state": q["state"]}
        if vuelta is None:
            return
        destino = q["redirect_uri"] + "?" + urllib.parse.urlencode(vuelta)
        threading.Thread(target=lambda: urllib.request.urlopen(destino, timeout=10).read()).start()

    return abrir


def _autorizar(cliente, salida, google, avisos, **kw):
    return bot.autorizar(
        cliente,
        CUENTA,
        salida,
        abrir=kw.pop("abrir", None) or _navegador(google),
        espera=kw.pop("espera", 20),
        avisar=avisos.append,
        url_revocar=google.url_revocar,
    )


def test_la_autorizacion_queda_guardada_y_el_motor_la_lee(tmp_path, google, cliente):
    salida = tmp_path / "gmail_glosas.json"
    avisos: list[str] = []
    vistos: list[dict] = []
    hecho = _autorizar(cliente, salida, google, avisos, abrir=_navegador(google, vistos=vistos))
    assert hecho == {"cuenta": CUENTA, "salida": str(salida)}
    datos = json.loads(salida.read_text(encoding="utf-8"))
    assert datos["cuenta"] == CUENTA
    assert datos["refresh_token"] == PERMISO_DURADERO
    assert (datos["client_id"], datos["client_secret"]) == (CLIENTE_ID, CLIENTE_SECRETO)
    assert datos["alcance"] == "https://www.googleapis.com/auth/gmail.send"
    # Lo que se le pidió a Google: solo enviar, con la cuenta del hospital sugerida.
    q = vistos[0]
    assert q["scope"].split() == ["openid", "email", "https://www.googleapis.com/auth/gmail.send"]
    assert (q["access_type"], q["prompt"], q["code_challenge_method"]) == (
        "offline",
        "consent",
        "S256",
    )
    assert q["login_hint"] == CUENTA and q["redirect_uri"].startswith("http://127.0.0.1:")
    # En pantalla no sale ningún secreto.
    pantalla = "\n".join(avisos)
    for secreto in (PERMISO_DURADERO, CLIENTE_SECRETO, PERMISO_DE_UN_RATO, CODIGO):
        assert secreto not in pantalla
    # El motor la toma tal cual.
    a = er.leer_la_autorizacion(salida)
    assert a.cuenta == CUENTA and a.token_uri == google.url_token


def test_otra_cuenta_no_queda_guardada_y_su_permiso_se_retira(tmp_path, google, cliente):
    google.cuenta_que_acepta = "otra.persona@gmail.com"
    salida = tmp_path / "gmail_glosas.json"
    with pytest.raises(bot.NoSeAutorizo) as e:
        _autorizar(cliente, salida, google, [])
    assert "otra.persona@gmail.com" in str(e.value) and CUENTA in str(e.value)
    assert not salida.exists()
    assert google.revocados == [PERMISO_DURADERO]


def test_sin_el_permiso_de_enviar_no_queda_nada(tmp_path, google, cliente):
    google.alcance_que_da = "openid https://www.googleapis.com/auth/userinfo.email"
    salida = tmp_path / "gmail_glosas.json"
    with pytest.raises(bot.NoSeAutorizo) as e:
        _autorizar(cliente, salida, google, [])
    assert "enviar" in str(e.value)
    assert not salida.exists() and google.revocados == [PERMISO_DURADERO]


def test_si_no_se_dio_el_permiso(tmp_path, google, cliente):
    salida = tmp_path / "gmail_glosas.json"
    abrir = _navegador(google, responder=lambda q: {"error": "access_denied", "state": q["state"]})
    with pytest.raises(bot.NoSeAutorizo) as e:
        _autorizar(cliente, salida, google, [], abrir=abrir)
    assert "access_denied" in str(e.value) and not salida.exists()


def test_una_pestana_vieja_no_sirve(tmp_path, google, cliente):
    salida = tmp_path / "gmail_glosas.json"
    abrir = _navegador(google, responder=lambda q: {"code": CODIGO, "state": "otra-cosa"})
    with pytest.raises(bot.NoSeAutorizo) as e:
        _autorizar(cliente, salida, google, [], abrir=abrir)
    assert "pestaña vieja" in str(e.value) and not salida.exists()


def test_el_codigo_solo_lo_cambia_este_bot(tmp_path, google, cliente):
    """Con otra llave PKCE, Google no entrega el permiso."""
    salida = tmp_path / "gmail_glosas.json"

    def responder(q):
        google.reto = "un-reto-que-no-es-el-de-este-bot"
        return {"code": CODIGO, "state": q["state"]}

    abrir = _navegador(google, responder=responder, registrar_reto=False)
    with pytest.raises(bot.NoSeAutorizo) as e:
        _autorizar(cliente, salida, google, [], abrir=abrir)
    assert "no entregó la autorización" in str(e.value) and not salida.exists()


def test_si_google_no_entrega_el_permiso_duradero(tmp_path, google, cliente):
    google.permiso_que_da = ""
    salida = tmp_path / "gmail_glosas.json"
    with pytest.raises(bot.NoSeAutorizo) as e:
        _autorizar(cliente, salida, google, [])
    assert "Conexiones con terceros" in str(e.value) and not salida.exists()


def test_si_nadie_acepta_avisa_y_no_queda_colgado(tmp_path, google, cliente):
    salida = tmp_path / "gmail_glosas.json"
    abrir = _navegador(google, responder=lambda q: None)
    with pytest.raises(bot.NoSeAutorizo) as e:
        _autorizar(cliente, salida, google, [], abrir=abrir, espera=3)
    assert "sin respuesta" in str(e.value) and not salida.exists()


@pytest.mark.parametrize(
    "como_llega",
    ["'{r}'", '"{r}"', "& '{r}'", "  {r}  ", "{r}"],
    ids=[
        "comillas_sencillas_de_powershell",
        "comillas_dobles",
        "con_ampersand",
        "espacios",
        "limpia",
    ],
)
def test_la_ruta_arrastrada_a_la_ventana_se_lee(tmp_path, cliente, como_llega):
    """26-11-2026, en el PC de cartera: al arrastrar el archivo, PowerShell pegó la ruta
    entre comillas sencillas y el bot dijo que no era el archivo."""
    carpeta = tmp_path / "USUARIO CARTERA" / "Downloads"
    carpeta.mkdir(parents=True)
    destino = carpeta / "client_secret_88179664744-prueba.apps.googleusercontent.com.json"
    destino.write_text(cliente.read_text(encoding="utf-8"), encoding="utf-8")
    datos = bot.leer_el_cliente(como_llega.format(r=destino))
    assert datos["client_id"] == CLIENTE_ID


def test_una_carpeta_no_se_confunde_con_un_archivo_malo(tmp_path):
    with pytest.raises(bot.NoSeAutorizo) as e:
        bot.leer_el_cliente(tmp_path)
    assert "No pude abrir" in str(e.value) or "No encontré" in str(e.value)


def test_por_consola_acepta_lo_que_pega_powershell(tmp_path, cliente, google, monkeypatch, capsys):
    """El mismo caso, por la ventana: la ruta escrita con comillas sencillas."""
    monkeypatch.setattr("builtins.input", lambda _texto="": f"'{cliente}'")
    llamado = {}

    def autorizar_falso(archivo, cuenta, salida, **kw):
        llamado["archivo"] = archivo
        return {"cuenta": cuenta, "salida": str(salida)}

    monkeypatch.setattr(bot, "autorizar", autorizar_falso)
    assert bot.main(["--salida", str(tmp_path / "g.json")]) == 0
    assert llamado["archivo"] == cliente
    assert "[OK] Listo" in capsys.readouterr().out


def test_el_archivo_del_cliente_tiene_que_ser_de_escritorio(tmp_path):
    web = tmp_path / "client_secret_web.json"
    web.write_text(json.dumps({"web": {"client_id": "x", "client_secret": "y"}}), encoding="utf-8")
    with pytest.raises(bot.NoSeAutorizo) as e:
        bot.leer_el_cliente(web)
    assert "App de escritorio" in str(e.value)
    malo = tmp_path / "otra_cosa.json"
    malo.write_text("no es json", encoding="utf-8")
    with pytest.raises(bot.NoSeAutorizo):
        bot.leer_el_cliente(malo)
    with pytest.raises(bot.NoSeAutorizo) as e:
        bot.leer_el_cliente(tmp_path / "no_existe.json")
    assert "No encontré" in str(e.value)


def test_por_consola_un_error_se_dice_y_sale_con_1(tmp_path, capsys):
    codigo = bot.main(
        ["--cliente", str(tmp_path / "no_existe.json"), "--salida", str(tmp_path / "g.json")]
    )
    assert codigo == 1
    assert "[X] No encontré el archivo" in capsys.readouterr().out


def test_el_bot_de_doble_clic():
    cmd = (RAIZ / "tools" / "AUTORIZAR_CORREO_GLOSAS.cmd").read_bytes()
    assert b"\r\n" in cmd and b"\n" not in cmd.replace(b"\r\n", b"")
    texto = cmd.decode("ascii")
    assert 'cd /d "%~dp0.."' in texto
    assert "tools\\autorizar_correo_glosas.py" in texto
    assert "sesion normal (sin administrador)" in texto
    assert "venv\\Scripts\\python.exe" in texto and "where python" in texto
