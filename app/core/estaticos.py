"""Los archivos de /static/: las hojas de estilo y el JavaScript se preguntan siempre.

POR QUÉ EXISTE (28-10-2026, MP-14, revisión del cambio «la página se recarga
sola al llegar una versión nueva»).

El motor servía /static/ sin decir nada de copias (sin `Cache-Control`). Por
el túnel (iaglosassinac.help) eso lo aprovecha Cloudflare: guarda su propia
copia de cada .css y .js hasta unas 2 horas y al navegador le dice que la
guarde 4 (`max-age=14400`). Se midió con curl ese día, de 16:42 a 17:02:
`/static/sinac-ds.css` y `/static/sinac-ux.js` salían `cf-cache-status: HIT`
con `age` de hasta 6.128 s, y seguían saliendo así aunque se pidieran con
`Cache-Control: no-cache` (lo que manda Ctrl+Shift+R y lo que manda el service
worker v14). En cambio `/sw.js` y `/`, que el motor sí marca, salían `BYPASS` y
`DYNAMIC`: Cloudflare respeta lo que dice el motor.

Así, la recarga a la fuerza caía justo cuando Cloudflare todavía tenía la
copia vieja: el PC que entra por el túnel recibía el HTML nuevo con los
estilos o el JavaScript viejos (la cabecera azul), y la página creía que ya
estaba al día.

Ahora el motor dice `Cache-Control: no-cache` en los .css, .js y .mjs: se
pueden guardar, pero antes de usarlos hay que preguntarle al motor. Si el
archivo no cambió, el motor contesta «304, sigue igual» (por el ETag que ya
mandaba), que es barato. Las imágenes y las letras quedan como estaban:
cambian poco y pesan más.

Lo comprueba tests/test_api/test_pwa_endpoints.py. Contra Cloudflare se
comprueba después de desplegar, con `curl -I` (ver la bitácora del 28-10).

LA HUELLA DE CADA ARCHIVO (30-10-2026). Aun así, el día que la página nueva
pasó a ser una sola (PR #1044), Yesid entró y la página se le quedó en
«Cargando…», con medio menú, hasta que le dio F5. Era la misma mezcla, al
revés de la cabecera azul: el HTML de una versión con el JavaScript de la
otra. El JavaScript buscaba un botón que en ese HTML no estaba, y se paraba.
Preguntar antes de usar la copia no alcanza: se midió con curl ese mismo día
(15:31 UTC, motor en 6e05b16). El motor manda `no-cache`, pero Cloudflare le
entrega al navegador `Cache-Control: max-age=14400` en /static/v2/v2-base.js,
/static/sinac-ds.css y /static/version-nueva.js (`cf-cache-status: MISS`).
Es la «caché del navegador» de 4 horas de Cloudflare, que reemplaza un
`no-cache` sin max-age. Así el navegador usa su copia de hasta 4 horas sin
preguntar. /sw.js (no-store, max-age=0) sí pasa tal cual.

Ahora las páginas salen con la huella de cada .css y .js en su dirección:
`/static/v2/v2-base.js?v=3f9a01c2d4`. La huella sale del contenido del
archivo, así que cambia solo cuando el archivo cambia. Una página nueva pide
direcciones nuevas, que no están guardadas en ningún lado: o llega el
archivo de su misma versión, o no llega ninguno. Nunca uno de antes. Las 4
horas de Cloudflare dejan de importar, porque solo valen para la misma
dirección, y un archivo que no cambió puede seguir guardado sin riesgo.
"""

from __future__ import annotations

import hashlib
import os
import re
from functools import lru_cache
from pathlib import Path

from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from starlette.types import Scope

# Las extensiones que se preguntan siempre: el código de la pantalla.
CODIGO = (".css", ".js", ".mjs")
SIEMPRE_PREGUNTAR = "no-cache"


class EstaticosQueSePreguntan(StaticFiles):
    """StaticFiles que marca el CSS y el JS con `Cache-Control: no-cache`."""

    def file_response(
        self,
        full_path: str | os.PathLike[str],
        stat_result: os.stat_result,
        scope: Scope,
        status_code: int = 200,
    ) -> Response:
        respuesta = super().file_response(full_path, stat_result, scope, status_code)
        if str(full_path).lower().endswith(CODIGO):
            respuesta.headers["Cache-Control"] = SIEMPRE_PREGUNTAR
        return respuesta


# ── La huella de cada archivo en la dirección (30-10-2026) ─────────────

CARPETA = Path("static")
# src="/static/…js" y href="/static/…css", sin huella todavía.
_REFERENCIA = re.compile(r"""(\b(?:src|href)=["'])(/static/[^"'?#\s]+\.(?:css|js|mjs))(?=["'])""")


@lru_cache(maxsize=512)
def _huella_del_contenido(ruta: str, cambiado_ns: int, tamano: int) -> str:
    """Los primeros 10 caracteres del SHA-256 del archivo. La fecha y el tamaño
    solo sirven para no volver a leerlo mientras no cambie."""
    return hashlib.sha256(Path(ruta).read_bytes()).hexdigest()[:10]


def huella(url: str) -> str | None:
    """La huella del archivo de /static/ que nombra `url`, o None si no está."""
    relativa = url[len("/static/") :]
    if ".." in Path(relativa).parts:
        return None
    archivo = CARPETA / relativa
    try:
        datos = archivo.stat()
    except OSError:
        return None
    return _huella_del_contenido(str(archivo), datos.st_mtime_ns, datos.st_size)


def con_huellas(html: str) -> str:
    """El HTML con la huella en cada .css y .js de /static/ que carga."""

    def poner(m: re.Match[str]) -> str:
        v = huella(m.group(2))
        return m.group(0) if v is None else f"{m.group(1)}{m.group(2)}?v={v}"

    return _REFERENCIA.sub(poner, html)


def pagina(ruta: str, cabeceras: dict[str, str]) -> Response:
    """Una página de static/ con las huellas puestas (ver arriba)."""
    html = Path(ruta).read_text(encoding="utf-8")
    return Response(con_huellas(html), media_type="text/html; charset=utf-8", headers=cabeceras)


# ── La página armada, en memoria (18-12-2026) ───────────────────────────────
#
# El 18-12-2026 la página principal («GET /») tardó hasta 63 s en el PC: la ruta corría
# en uno de los hilos del motor, y los hilos estaban todos esperando conexiones a la
# base. La página no necesita la base: se arma una vez (con sus huellas) y se guarda
# unos segundos. Las rutas que la sirven son `async` y no usan hilo: contestan aunque
# el motor esté ocupado, y la pantalla puede mostrar sus avisos de «cargando».
#
# Se vuelve a armar si cambia el archivo de la página o a los `PAGINA_SEGUNDOS`, para
# que las huellas de sus .js y .css sigan al día después de un despliegue.
PAGINA_SEGUNDOS = 30.0
_paginas: dict[str, tuple[float, int, int, str]] = {}


def html_en_memoria(ruta: str) -> str:
    """El HTML de `ruta` con sus huellas, armado como mucho cada `PAGINA_SEGUNDOS`."""
    import time

    datos = Path(ruta).stat()
    ahora = time.monotonic()
    guardada = _paginas.get(ruta)
    if (
        guardada is not None
        and guardada[1] == datos.st_mtime_ns
        and guardada[2] == datos.st_size
        and ahora - guardada[0] < PAGINA_SEGUNDOS
    ):
        return guardada[3]
    html = con_huellas(Path(ruta).read_text(encoding="utf-8"))
    _paginas[ruta] = (ahora, datos.st_mtime_ns, datos.st_size, html)
    return html


def pagina_en_memoria(ruta: str, cabeceras: dict[str, str]) -> Response:
    """Como `pagina`, pero armada una vez y servida de memoria (ver arriba)."""
    return Response(html_en_memoria(ruta), media_type="text/html; charset=utf-8", headers=cabeceras)
