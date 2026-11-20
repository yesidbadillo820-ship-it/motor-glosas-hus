"""La página del informe: un archivo que se abre sin internet, en el PC o el celular.

Todo lo que muestra **se calcula en Python** (la foto, la medición) y se
inyecta como datos; la página solo dibuja. Es la misma regla del módulo de
velas: una sola implementación de cada cuenta.

- ``escribir``: un solo archivo HTML, para guardar con el informe del día.
- ``exportar``: la carpeta completa para el celular (``static/oro``), con su
  manifiesto para instalarla en la pantalla de inicio y su copia sin internet.
"""

from __future__ import annotations

import json
from pathlib import Path

from ..exportar_web import _icono_png
from . import conocimiento, informe

PLANTILLA = Path(__file__).with_name("plantilla_oro.html")
MARCA_INICIO = "/*<DATOS>*/"
MARCA_FIN = "/*</DATOS>*/"

MANIFEST = {
    "name": "Oro — análisis del día",
    "short_name": "Oro",
    "start_url": "./index.html",
    "scope": "./",
    "display": "standalone",
    "orientation": "portrait",
    "background_color": "#16130c",
    "theme_color": "#16130c",
    "lang": "es",
    "icons": [
        {"src": "./icono-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
        {"src": "./icono-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
    ],
}

SERVICE_WORKER = """/* Service worker del bot del oro: guarda la página para abrirla sin internet.
   Primero intenta la red (para ver el informe nuevo) y si no hay, la copia. */
const CACHE = "oro-v1";
const ARCHIVOS = ["./index.html", "./manifest.webmanifest", "./icono-192.png", "./icono-512.png"];
self.addEventListener("install", ev => {
  ev.waitUntil(caches.open(CACHE).then(c => c.addAll(ARCHIVOS)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", ev => {
  ev.waitUntil(caches.keys()
    .then(ns => Promise.all(ns.filter(n => n !== CACHE).map(n => caches.delete(n))))
    .then(() => self.clients.claim()));
});
self.addEventListener("fetch", ev => {
  if (ev.request.method !== "GET") return;
  ev.respondWith(fetch(ev.request).then(r => {
    const copia = r.clone();
    caches.open(CACHE).then(c => c.put(ev.request, copia));
    return r;
  }).catch(() => caches.match(ev.request)));
});
"""


def construir_datos(foto: dict, lectura: dict | None, medicion: dict | None) -> dict:
    """Lo que se inyecta en la página: la foto, la lectura, la medición y las fichas."""
    return {
        "foto": {k: v for k, v in foto.items() if k not in ("grafico", "caida")},
        "lectura": lectura or {},
        "lectura_reglas": informe.lectura_por_reglas(foto),
        "medicion": medicion,
        "grafico": foto["grafico"],
        "caida": foto["caida"],
        "fichas": [
            {
                "id": f.id,
                "tema": f.tema,
                "afirmacion": f.afirmacion,
                "cita": f.cita,
                "tipo": f.tipo,
                "comprobacion": f.comprobacion,
            }
            for f in conocimiento.fichas()
        ],
        "tipos": conocimiento.cargar_todo()["tipos"],
        "documentos": conocimiento.documentos(),
    }


def armar_html(datos: dict) -> str:
    html = PLANTILLA.read_text(encoding="utf-8")
    inicio, fin = html.find(MARCA_INICIO), html.find(MARCA_FIN)
    if inicio < 0 or fin < 0:
        raise ValueError(f"La plantilla debe traer {MARCA_INICIO} … {MARCA_FIN}")
    # «</» dentro de un texto cerraría la etiqueta <script> antes de tiempo.
    crudo = json.dumps(datos, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return html[: inicio + len(MARCA_INICIO)] + crudo + html[fin:]


def escribir(ruta: Path, foto: dict, lectura: dict | None, medicion: dict | None) -> Path:
    """Un solo archivo HTML con todo adentro."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(armar_html(construir_datos(foto, lectura, medicion)), encoding="utf-8")
    return ruta


def exportar(destino: Path, foto: dict, lectura: dict | None, medicion: dict | None) -> Path:
    """La carpeta para el celular: la página, su manifiesto y su copia sin internet."""
    indice = escribir(destino / "index.html", foto, lectura, medicion)
    (destino / "manifest.webmanifest").write_text(
        json.dumps(MANIFEST, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    (destino / "sw.js").write_text(SERVICE_WORKER, encoding="utf-8")
    for lado in (192, 512):
        (destino / f"icono-{lado}.png").write_bytes(_icono_png(lado))
    return indice
