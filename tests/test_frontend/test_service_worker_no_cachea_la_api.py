"""El service worker no sirve datos de la API desde el caché (07-10-2026).

`static/sw.js` tenía una lista de rutas «red-primero» (/glosas, /analizar…)
y todo lo demás caía en la regla de las imágenes: «del caché primero».
/bots, /radicacion, /lotes, /alertas/vencimientos y /autopilot mostraban la
respuesta ANTERIOR y se ponían al día por detrás: cada refresco iba un paso
atrás, y la primera vista del día traía la del día antes. Se notó al probar
en un navegador de verdad la pantalla de radicación: después de mandar dos
respuestas al libro, la tarjeta seguía diciendo cero.

Aquí se corre el sw.js REAL en node, con un navegador de mentira, y se
mira ruta por ruta quién responde.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

SW = Path(__file__).resolve().parents[2] / "static" / "sw.js"

_ARNES = r"""
const oyentes = {};
global.self = {
  addEventListener: (tipo, fn) => { oyentes[tipo] = fn; },
  location: { origin: 'http://motor' },
  skipWaiting: () => {}, clients: { claim: () => {} }, registration: {},
};
global.caches = {
  open: async () => ({ match: async () => undefined, put: async () => {}, addAll: async () => {} }),
  match: async () => undefined, keys: async () => [], delete: async () => true,
};
global.fetch = async () => ({ ok: true, clone() { return this; } });
global.Response = class {};
%s
function quien(url, metodo, modo, acepta) {
  let delCache = false;
  oyentes.fetch({
    request: { url, method: metodo || 'GET', mode: modo || 'cors',
               headers: { get: (h) => (h === 'accept' ? (acepta || 'application/json') : null) } },
    respondWith: () => { delCache = true; },
    waitUntil: () => {},
  });
  return delCache ? 'service-worker' : 'red';
}
console.log(JSON.stringify({
  bots: quien('http://motor/bots'),
  radicacion: quien('http://motor/radicacion/cola?limite=1000'),
  vencimientos: quien('http://motor/alertas/vencimientos'),
  lotes: quien('http://motor/lotes'),
  autopilot: quien('http://motor/autopilot/borradores?limite=200'),
  herramientas: quien('http://motor/herramientas-pdf'),
  glosas: quien('http://motor/glosas/12'),
  post: quien('http://motor/bots/x/ejecutar', 'POST'),
  css: quien('http://motor/static/sinac-ds.css'),
  icono: quien('http://motor/icon-192.png'),
  lista_blanca: quien('http://motor/usuarios/yo'),
  pagina: quien('http://motor/', 'GET', 'navigate', 'text/html'),
  cache: CACHE,
}));
"""


@pytest.fixture(scope="module")
def rutas():
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    guion = _ARNES % SW.read_text(encoding="utf-8")
    r = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=30, encoding="utf-8"
    )
    assert r.returncode == 0, r.stderr[:800]
    return json.loads(r.stdout.strip().splitlines()[-1])


@pytest.mark.parametrize(
    "ruta", ["bots", "radicacion", "vencimientos", "lotes", "autopilot", "herramientas", "glosas"]
)
def test_la_api_va_siempre_a_la_red(rutas, ruta):
    assert rutas[ruta] == "red", f"/{ruta} saldría del caché: datos un paso atrás"


def test_los_post_no_se_tocan(rutas):
    assert rutas["post"] == "red"


def test_lo_estatico_y_la_lista_blanca_siguen_en_el_service_worker(rutas):
    assert rutas["css"] == "service-worker"
    assert rutas["icono"] == "service-worker"
    assert rutas["lista_blanca"] == "service-worker"  # /usuarios/yo: a propósito
    assert rutas["pagina"] == "service-worker"  # red primero, caché si no hay red


def test_el_cache_viejo_se_descarta(rutas):
    """La v8 guardó respuestas de la API: cambiar el nombre las borra."""
    assert rutas["cache"] != "hus-glosas-v8"
