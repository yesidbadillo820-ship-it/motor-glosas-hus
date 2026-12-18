"""Endpoints PWA y assets estáticos del shell de la app (Ronda 51 Paso 6).

Originalmente vivían dentro de app/main.py. Se extraen acá para:
  1. Reducir el tamaño de main.py (objetivo < 800 líneas)
  2. Consolidar el manejo del service worker (antes había dos handlers
     @app.get("/sw.js") duplicados — el segundo quedaba como dead code)
  3. Aislar la lógica de PWA (iconos generados dinámicamente, cache
     headers agresivos) de la lógica de negocio

Endpoints servidos aquí:
  - GET /                           → la página principal (static/v2.html desde
                                       el 29-10-2026; la de siempre, en /clasica)
  - GET /manifest.webmanifest       → manifiesto PWA
  - GET /sw.js                      → service worker (SIEMPRE no-store)
  - GET /icon-192.png / icon-512.png → iconos PWA generados con Pillow
  - GET /importar-masiva            → HTML importación masiva
  - GET /importar-recepcion         → HTML importación recepción (solo dentro
                                       de la principal; sola, lleva allá)
  - GET /reset-sw.html              → limpiador de SW colgado
  - GET /presentacion               → demo institucional

Notas:
  - El endpoint / NO incluye router.prefix porque FastAPI no soporta
    prefijos vacíos de forma limpia; por eso este router usa prefix="".
  - _NO_STORE_HEADERS fuerza no-store para evitar que navegadores o SW
    viejos sirvan HTML/JS cacheado tras un deploy.
  - Las páginas salen con la huella de cada .css y .js en su dirección
    (app/core/estaticos.py, 30-10-2026): el HTML de una versión nunca se
    junta con el JavaScript de otra.
"""

from __future__ import annotations

from io import BytesIO

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response

from app.core.estaticos import pagina_en_memoria


router = APIRouter(tags=["pwa"])


_NO_STORE_HEADERS = {
    "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
    "Pragma": "no-cache",
    "Expires": "0",
}

# 30-10-2026 (PN-18): la página nueva muestra DENTRO de ella la de siempre y
# la de la recepción («quiero una fusion, union todo en una sola pagina»,
# Yesid). Solo esas dos se dejan meter en un marco, y solo del mismo motor
# (SAMEORIGIN y frame-ancestors 'self'): otro sitio sigue sin poder, que es
# lo que cuida el DENY de app/core/cabeceras_seguridad.py. Las demás
# respuestas siguen con DENY.
_EN_MARCO_DEL_MOTOR = {
    **_NO_STORE_HEADERS,
    "X-Frame-Options": "SAMEORIGIN",
    "Content-Security-Policy": "frame-ancestors 'self'",
}


@router.get("/")
async def root():
    """La página principal. Desde el 29-10-2026 es la nueva (static/v2.html):
    Yesid, «EMPIEZA CON LA FUSION DE V2 A LA PAGINA PRINCIPAL» (PN-17). La de
    siempre sigue en /clasica, y la nueva lleva allá los enlaces viejos
    (/#analizar, /?tab=…, /?responder=…)."""
    return pagina_en_memoria("static/v2.html", _NO_STORE_HEADERS)


@router.get("/manifest.webmanifest")
def pwa_manifest():
    return FileResponse(
        "static/manifest.webmanifest",
        media_type="application/manifest+json",
    )


@router.get("/sw.js")
def pwa_service_worker():
    """Siempre no-store: si el navegador cachea sw.js viejo, los clientes
    quedan pegados en una versión anterior tras un deploy."""
    return FileResponse(
        "static/sw.js",
        media_type="application/javascript",
        headers=_NO_STORE_HEADERS,
    )


def _generar_icono_pwa(size: int) -> bytes:
    """Genera un icono PWA cuadrado con el azul institucional y 'HUS'."""
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGB", (size, size), "#0b5d8a")
    draw = ImageDraw.Draw(img)
    pad = int(size * 0.08)
    draw.ellipse(
        [pad, pad, size - pad, size - pad],
        outline="#ffffff",
        width=max(2, size // 80),
    )
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", int(size * 0.42))
    except Exception:
        font = ImageFont.load_default()
    texto = "HUS"
    bbox = draw.textbbox((0, 0), texto, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    draw.text(
        ((size - tw) // 2, (size - th) // 2 - int(size * 0.03)),
        texto,
        fill="#ffffff",
        font=font,
    )
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@router.get("/icon-192.png")
def icon_192():
    return Response(
        content=_generar_icono_pwa(192),
        media_type="image/png",
        headers={"Cache-Control": "public, max-age=86400"},
    )


@router.get("/icon-512.png")
def icon_512():
    return Response(
        content=_generar_icono_pwa(512),
        media_type="image/png",
        headers={"Cache-Control": "public, max-age=86400"},
    )


@router.get("/importar-masiva")
def importar_masiva():
    """LEGACY: la página standalone fue migrada al SPA principal en
    el panel `p-importacion-masiva`. Para no romper bookmarks viejos,
    redirigimos al SPA con un hash que el cliente lee y abre el panel
    correcto. Desde el 30-10-2026 (PN-18) ese panel se abre dentro de la página
    principal.
    """
    return RedirectResponse(url="/#/importacion-masiva", status_code=302)


def _dentro_de_la_principal(request: Request) -> bool:
    """La página nueva pide la de siempre y la de la recepción con
    ?embebida=1, para su marco (static/v2/v2-embebidas.js)."""
    return request.query_params.get("embebida") == "1"


@router.get("/importar-recepcion")
async def importar_recepcion_page(request: Request):
    """La importación de la recepción. Desde el 30-10-2026 (PN-18) la página
    nueva la muestra dentro de ella (/#/importar-recepcion). Sola ya no se
    abre (PN-20): un marcador viejo lleva a la principal, a esa pantalla."""
    if not _dentro_de_la_principal(request):
        return RedirectResponse(url="/#/importar-recepcion", status_code=302)
    return pagina_en_memoria("static/importar-recepcion.html", _EN_MARCO_DEL_MOTOR)


@router.get("/v2")
async def pagina_nueva():
    """La página nueva del motor (29-10-2026, docs/PLAN_NUEVO_ESQUEMA_PAGINA.md).
    Desde PN-17 es también la de /; esta dirección sigue sirviéndola para los
    marcadores que ya la tenían."""
    return pagina_en_memoria("static/v2.html", _NO_STORE_HEADERS)


@router.get("/clasica")
async def pagina_de_siempre(request: Request):
    """La página de siempre (static/index.html). Desde el 29-10-2026 (PN-17)
    / es la nueva, y esta sigue aquí con todas sus pantallas: el menú de la
    nueva la abre para lo que todavía no trae; desde el 30-10-2026 (PN-18), dentro
    de ella, en un marco (static/v2/v2-embebidas.js).

    PN-20 (30-10-2026), Yesid: «AUN SALEN LAS DOS PAGINAS Y LA IDEA ES QUE
    SALGA SOLO UNA». Sola ya no se abre: /clasica lleva a /, con lo que
    traiga (/clasica?tab=analizar, /clasica#vencimientos), y la principal abre
    esa pantalla dentro de ella. El navegador conserva el #… al seguir la
    redirección."""
    if not _dentro_de_la_principal(request):
        consulta = request.url.query
        return RedirectResponse(url="/" + ("?" + consulta if consulta else ""), status_code=302)
    return pagina_en_memoria("static/index.html", _EN_MARCO_DEL_MOTOR)


@router.get("/preauditoria")
async def preauditoria_page():
    """Módulo de Pre-auditoría SINAC: oficios recibidos, semáforo de plazo,
    auditoría de facturas, oficios de devolución en PDF y estadísticas."""
    return pagina_en_memoria("static/preauditoria.html", _NO_STORE_HEADERS)


@router.get("/reset-sw.html")
def reset_sw():
    """Página de emergencia que desregistra cualquier service worker viejo y
    limpia el cache del navegador. Útil cuando un usuario queda pegado con
    una UI vieja. Uso: abrir https://.../reset-sw.html y esperar 3 seg."""
    html = """<!DOCTYPE html><html lang="es"><head><meta charset="UTF-8">
<title>Limpiando cache…</title>
<style>body{font-family:sans-serif;max-width:600px;margin:80px auto;padding:20px;
text-align:center;color:#1f2937}h1{color:#059669}.ok{color:#059669;font-size:48px}</style>
</head><body>
<h1>🧹 Limpiando caché del navegador…</h1>
<p id="status">Procesando…</p>
<script>
(async () => {
  const log = (msg) => document.getElementById('status').innerHTML += '<br>' + msg;
  try {
    if ('serviceWorker' in navigator) {
      const regs = await navigator.serviceWorker.getRegistrations();
      for (const r of regs) { await r.unregister(); log('✓ SW desregistrado'); }
    }
    if ('caches' in window) {
      const keys = await caches.keys();
      for (const k of keys) { await caches.delete(k); log('✓ Cache borrado: ' + k); }
    }
    log('<br><span class="ok">✅ Listo</span>');
    log('<p>Redirigiendo a la aplicación en 2 segundos…</p>');
    setTimeout(() => { location.href = '/'; }, 2000);
  } catch (e) {
    log('⚠ Error: ' + e.message);
  }
})();
</script></body></html>"""
    return HTMLResponse(content=html, headers=_NO_STORE_HEADERS)


@router.get("/presentacion")
def presentacion_ia():
    """Presentación institucional del sistema IA (pública, sin login)."""
    return FileResponse("static/presentacion-ia.html")
