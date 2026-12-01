"""«¿Olvidó su clave?» en la entrada de la página nueva (01-12-2026, PN-96).

El enlace va debajo de «Ingresar», como el «¿Olvidó su contraseña?» de
Medifolios. Abre un formulario para pedir una clave nueva a administración
(las claves las pone administración con «Clave», PN-33). El motor contesta lo
mismo exista o no el correo (tests/test_api/test_olvide_mi_clave.py).

Aquí: que la página lo tenga, que la lista de Usuarios marque el pedido, que
administración vea la cifra en el menú, y en un navegador de verdad, el ir y
volver, el correo mal escrito, el pedido que llega, el límite de intentos y la
red caída.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

import pytest
from test_el_tema_de_halloween_se_nota import _modulos_de_node

RAIZ = Path(__file__).resolve().parents[2]
STATIC = RAIZ / "static"
HTML = (STATIC / "v2.html").read_text(encoding="utf-8")
BASE = (STATIC / "v2" / "v2-base.js").read_text(encoding="utf-8")
INDEX = (STATIC / "index.html").read_text(encoding="utf-8")


def _funcion(fuente: str, nombre: str) -> str:
    i = fuente.index(f"function {nombre}(")
    return (
        fuente[i : fuente.index("\n  }\n", i)]
        if fuente is BASE
        else fuente[i : fuente.index("\n}\n", i)]
    )


def test_el_enlace_va_debajo_de_ingresar():
    form = HTML[
        HTML.index('<form id="login-form"') : HTML.index(
            "</form>", HTML.index('<form id="login-form"')
        )
    ]
    assert form.index('id="btn-login"') < form.index('id="login-olvide"')
    assert (
        '<button type="button" class="v2-lb-enlace" id="login-olvide">¿Olvidó su clave?</button>'
        in form
    )


def test_el_formulario_para_pedirla_empieza_escondido():
    m = re.search(
        r'<form id="login-olvide-form" class="v2-lb-olvide oculto"[^>]*>(.*?)</form>', HTML, re.S
    )
    assert m, "falta el formulario de «Pedir una clave nueva»"
    cuerpo = m.group(1)
    for pieza in (
        'id="login-olvide-correo" type="email"',
        'id="login-olvide-msj"',
        'role="status"',
        'id="login-olvide-btn"',
        'id="login-olvide-volver"',
    ):
        assert pieza in cuerpo, pieza
    assert "Administración recibe el aviso" in cuerpo


def test_la_pagina_pide_la_clave_a_la_ruta_de_la_entrada():
    pedir = _funcion(BASE, "pedirClaveNueva")
    assert "fetch('/auth/olvide-mi-clave'" in pedir
    assert "r.status === 429" in pedir
    assert "ex instanceof ErrorV2" in pedir, "un error de red no sale en inglés («Failed to fetch»)"


def test_administracion_ve_la_cifra_en_configuracion():
    assert "'mi-cuenta': ['sn-badge-claves', 'rojo']" in BASE
    i = BASE.index("V2.actualizarInsignias = function")
    trozo = BASE[i : BASE.index("\n  };\n", i)]
    assert "if (sesion.rol === 'SUPER_ADMIN')" in trozo
    assert trozo.index("if (sesion.rol === 'SUPER_ADMIN')") < trozo.index(
        "api('/usuarios/pedidos-de-clave')"
    )


def test_la_lista_de_usuarios_marca_el_pedido_y_lo_quita_al_poner_la_clave():
    fila = _funcion(INDEX, "cuentaFila")
    assert "u.clave_pedida_en" in fila and "Pidió clave nueva" in fila
    assert "fmtFecha(u.clave_pedida_en)" in fila, "la fecha con el formato único"
    assert "escHtml(fmtFecha(u.clave_pedida_en))" in fila
    poner = _funcion(INDEX, "cambiarPass")
    assert "u.clave_pedida_en = null; cuentasPintar();" in poner
    assert ".cu-pide-clave{" in INDEX


# ─── En un navegador de verdad ─────────────────────────────────────────────

_NAVEGADOR = r"""
const path = require('path');
const fs = require('fs');
let playwright;
try { playwright = require('playwright'); } catch (e) { console.log(JSON.stringify({sin: 'playwright'})); process.exit(0); }
const STATIC = process.argv[2];
const TIPOS = { '.css': 'text/css', '.js': 'text/javascript', '.html': 'text/html; charset=utf-8',
  '.webp': 'image/webp', '.png': 'image/png', '.svg': 'image/svg+xml' };
(async () => {
  let nav;
  try { nav = await playwright.chromium.launch(); }
  catch (e) { console.log(JSON.stringify({sin: 'chromium'})); return; }
  const page = await (await nav.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
  const errores = [];
  page.on('pageerror', (e) => errores.push(String(e)));
  let modo = 'ok';
  const pedidos = [];
  await page.route('**/*', (route) => {
    const req = route.request();
    const u = new URL(req.url());
    if (u.hostname !== 'motor.prueba') return route.abort();
    if (u.pathname === '/auth/olvide-mi-clave') {
      pedidos.push(req.postDataJSON());
      if (modo === 'red') return route.abort();
      if (modo === 'muchos') return route.fulfill({ status: 429, contentType: 'application/json', body: '{"detail":"Rate limit exceeded"}' });
      return route.fulfill({ status: 200, contentType: 'application/json',
        body: JSON.stringify({ mensaje: 'Listo. Si el correo tiene una cuenta activa en el motor, administración ya tiene el aviso.' }) });
    }
    const archivo = path.join(STATIC, u.pathname.replace(/^\/static\//, ''));
    if (!u.pathname.startsWith('/static/') || !fs.existsSync(archivo)) return route.fulfill({ status: 404, body: '' });
    return route.fulfill({ status: 200, contentType: TIPOS[path.extname(archivo)] || 'application/octet-stream', body: fs.readFileSync(archivo) });
  });
  await page.goto('http://motor.prueba/static/v2.html?festivo=off', { waitUntil: 'load' });
  await page.waitForTimeout(600);
  const ver = () => page.evaluate(() => {
    const oculto = (id) => document.getElementById(id).classList.contains('oculto');
    const msj = document.getElementById('login-olvide-msj');
    return {
      login: !oculto('login-form'),
      info: !document.querySelector('#login-screen .v2-lb-info').classList.contains('oculto'),
      panel: !oculto('login-olvide-form'),
      correo: document.getElementById('login-olvide-correo').value,
      foco: document.activeElement ? document.activeElement.id : '',
      msj: msj.classList.contains('oculto') ? null : { texto: msj.textContent, clase: msj.className },
      boton: document.getElementById('login-olvide-btn').textContent,
      boton_activo: !document.getElementById('login-olvide-btn').disabled,
    };
  });
  const salida = {};
  salida.al_abrir = await ver();
  await page.fill('#login-email', 'gestora@hus.gov.co');
  await page.click('#login-olvide');
  salida.al_pedir = await ver();
  await page.fill('#login-olvide-correo', 'gestora');
  await page.click('#login-olvide-btn');
  salida.correo_malo = await ver();
  salida.pedidos_con_correo_malo = pedidos.length;
  await page.fill('#login-olvide-correo', 'gestora@hus.gov.co');
  await page.click('#login-olvide-btn');
  await page.waitForTimeout(300);
  salida.pedido_ok = await ver();
  salida.lo_que_se_mando = pedidos[pedidos.length - 1];
  modo = 'muchos';
  await page.click('#login-olvide-btn');
  await page.waitForTimeout(300);
  salida.muchos = await ver();
  modo = 'red';
  await page.click('#login-olvide-btn');
  await page.waitForTimeout(300);
  salida.sin_red = await ver();
  await page.click('#login-olvide-volver');
  salida.al_volver = await ver();
  salida.errores = errores;
  await nav.close();
  console.log(JSON.stringify(salida));
})();
"""


@pytest.fixture(scope="module")
def en_el_navegador(tmp_path_factory):
    modulos = _modulos_de_node()
    if not modulos:
        pytest.skip("no hay node con Playwright en este equipo")
    archivo = tmp_path_factory.mktemp("clave") / "clave.js"
    archivo.write_text(_NAVEGADOR, encoding="utf-8")
    r = subprocess.run(
        ["node", str(archivo), str(STATIC)],
        capture_output=True,
        text=True,
        timeout=300,
        encoding="utf-8",
        env={**os.environ, "NODE_PATH": modulos},
    )
    assert r.returncode == 0, r.stderr[-2000:]
    datos = json.loads(r.stdout.strip().splitlines()[-1])
    if "sin" in datos:
        pytest.skip(f"no se pudo abrir el navegador ({datos['sin']})")
    return datos


def test_sin_errores(en_el_navegador):
    assert en_el_navegador["errores"] == []


def test_al_abrir_se_ve_la_entrada_de_siempre(en_el_navegador):
    d = en_el_navegador["al_abrir"]
    assert d["login"] and d["info"] and not d["panel"]


def test_el_enlace_cambia_al_formulario_con_el_correo_ya_escrito(en_el_navegador):
    d = en_el_navegador["al_pedir"]
    assert not d["login"] and not d["info"] and d["panel"]
    assert d["correo"] == "gestora@hus.gov.co", "el correo de la entrada pasa solo"
    assert d["foco"] == "login-olvide-correo"
    assert d["msj"] is None


def test_un_correo_incompleto_se_dice_y_no_se_manda(en_el_navegador):
    d = en_el_navegador["correo_malo"]
    assert d["msj"]["clase"] == "v2-error" and "correo completo" in d["msj"]["texto"]
    assert en_el_navegador["pedidos_con_correo_malo"] == 0


def test_el_pedido_llega_y_se_dice_que_llego(en_el_navegador):
    d = en_el_navegador["pedido_ok"]
    assert d["msj"]["clase"] == "v2-lb-olvide-ok"
    assert d["msj"]["texto"].startswith("Listo.")
    assert en_el_navegador["lo_que_se_mando"] == {"correo": "gestora@hus.gov.co"}
    assert d["boton"] == "Pedir clave nueva" and d["boton_activo"]


def test_muchos_pedidos_seguidos_y_la_red_caida_se_dicen_en_claro(en_el_navegador):
    m = en_el_navegador["muchos"]["msj"]
    assert m["clase"] == "v2-error" and "varios pedidos seguidos" in m["texto"]
    r = en_el_navegador["sin_red"]["msj"]
    assert r["clase"] == "v2-error" and r["texto"].startswith("No hay conexión con el motor")


def test_volver_a_ingresar_deja_la_entrada_como_estaba(en_el_navegador):
    d = en_el_navegador["al_volver"]
    assert d["login"] and d["info"] and not d["panel"]
    assert d["foco"] == "login-email"
