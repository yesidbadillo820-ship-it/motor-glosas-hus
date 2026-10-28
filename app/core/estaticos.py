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
"""

from __future__ import annotations

import os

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
