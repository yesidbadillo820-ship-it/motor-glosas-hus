"""Tests del PWA router (R79 P1).

Cubre los endpoints estáticos del shell de la app (icons, manifest,
service worker, reset-sw). No requieren auth — todos públicos por
diseño.
"""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_root_devuelve_html():
    from app.main import app

    with TestClient(app) as c:
        r = c.get("/")
        # 200 o 404 según existencia del archivo, pero NO 500
        assert r.status_code in (200, 404)


def test_manifest_es_publico():
    from app.main import app

    with TestClient(app) as c:
        r = c.get("/manifest.webmanifest")
        # 200 o 404 según existencia
        assert r.status_code in (200, 404)


def test_sw_js_no_store_headers():
    """REGRESIÓN R51 P6: el service worker DEBE servirse con no-store
    para que cambios en el SW lleguen tras un deploy."""
    from app.main import app

    with TestClient(app) as c:
        r = c.get("/sw.js")
        # Ronda 30: antes envuelto en `if r.status_code == 200:` — si /sw.js
        # dejaba de responder 200, el test pasaba SIN verificar nada.
        assert r.status_code == 200
        cc = r.headers.get("cache-control", "")
        assert "no-store" in cc.lower() or "no-cache" in cc.lower()


def test_icon_192_devuelve_png():
    """Genera icono PWA dinámicamente con Pillow."""
    from app.main import app

    with TestClient(app) as c:
        r = c.get("/icon-192.png")
        assert r.status_code == 200
        assert r.headers["content-type"] == "image/png"
        # PNG tiene signature 8 bytes \x89PNG\r\n\x1a\n
        assert r.content[:8] == b"\x89PNG\r\n\x1a\n"


def test_icon_512_devuelve_png():
    from app.main import app

    with TestClient(app) as c:
        r = c.get("/icon-512.png")
        assert r.status_code == 200
        assert r.headers["content-type"] == "image/png"


def test_reset_sw_devuelve_html_con_script():
    """La página de emergencia debe traer el JavaScript que limpia
    service workers + caches del navegador."""
    from app.main import app

    with TestClient(app) as c:
        r = c.get("/reset-sw.html")
        assert r.status_code == 200
        body = r.text
        assert "serviceWorker" in body
        assert "caches" in body
        assert "unregister" in body


def test_endpoints_sin_auth_son_publicos():
    """Confirma que los endpoints PWA NO requieren Bearer token."""
    from app.main import app

    publicos = [
        "/manifest.webmanifest",
        "/sw.js",
        "/icon-192.png",
        "/icon-512.png",
        "/reset-sw.html",
    ]
    with TestClient(app) as c:
        for path in publicos:
            r = c.get(path)
            # Cualquiera de 200 (file existe) o 404 (file no), NUNCA 401
            assert r.status_code != 401, f"REGRESIÓN: {path} requiere auth pero debería ser público"


# ─── MP-14, revisión del 28-10-2026: el CSS y el JS se preguntan siempre ─────
# Por el túnel, Cloudflare guardaba su copia de /static/*.css y *.js hasta 2
# horas (salían «cf-cache-status: HIT» aunque se pidieran con no-cache), y la
# recarga por versión nueva traía los estilos viejos. Cloudflare sí respeta lo
# que dice el motor (/sw.js sale BYPASS): ahora el motor dice «no-cache».
# Ver app/core/estaticos.py.


def test_el_css_y_el_js_de_static_salen_con_no_cache():
    from app.main import app

    with TestClient(app) as c:
        for ruta in ("/static/sinac-ds.css", "/static/sinac-ux.js", "/static/version-nueva.js"):
            r = c.get(ruta)
            assert r.status_code == 200, ruta
            assert r.headers.get("cache-control") == "no-cache", ruta
            # El ETag sigue: si no cambió, el motor contesta 304 y no se baja otra vez.
            etiqueta = r.headers.get("etag")
            assert etiqueta, ruta
            r2 = c.get(ruta, headers={"If-None-Match": etiqueta})
            assert r2.status_code == 304, ruta
            assert r2.headers.get("cache-control") == "no-cache", ruta


def test_las_imagenes_de_static_siguen_como_estaban():
    from app.main import app

    with TestClient(app) as c:
        r = c.get("/static/logo.png")
        assert r.status_code == 200
        assert "no-cache" not in r.headers.get("cache-control", "")


def test_la_pagina_nueva_y_la_clasica_abren_sin_cache():
    """La página nueva (/v2, plan del 29-10-2026) y la de siempre por su
    nombre nuevo (/clasica, lista para la etapa 5) salen sin caché, como /:
    así la recarga sola (version-nueva.js) siempre trae lo último."""
    from app.main import app

    with TestClient(app) as c:
        # Desde el 29-10-2026 (PN-17) / es la nueva y la de siempre vive en /clasica;
        # desde el 30-10 (PN-20), solo dentro de la nueva (?embebida=1).
        for ruta, marca in (
            ("/", "V2.arrancar()"),
            ("/v2", "V2.arrancar()"),
            ("/clasica?embebida=1", "doLogin"),
        ):
            r = c.get(ruta)
            assert r.status_code == 200, ruta
            assert marca in r.text, ruta
            assert "no-store" in r.headers.get("cache-control", "").lower(), ruta
