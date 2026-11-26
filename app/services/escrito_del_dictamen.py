"""El escrito dentro del dictamen: lo que «Refinar» cambia (26-11-2026).

El TA0201 de la HUS0000577566 (FAMISANAR) salió del «Refinar» con cuatro
renglones que nadie pidió antes de «ESE HUS NO ACEPTA…»: el nombre del
servicio, el número del contrato, el valor pactado y «ARTICULO 871 CODIGO DE
COMERCIO; ARTICULO 1602 CODIGO CIVIL». La instrucción de Yesid era reemplazar
el argumento «palabra por palabra, sin agregar ni quitar nada».

La causa: la IA no recibía el escrito, sino el dictamen entero pasado a texto.
`GlosaService.refinar_dictamen` cortaba por «ARGUMENTACIÓN JURÍDICA» solo si
estaba en los primeros 500 caracteres. En las glosas de tarifa va antes el
recuadro «Tarifa pactada encontrada», que es más largo: la IA leyó el servicio,
el contrato y el valor como parte del escrito y los devolvió como encabezado.

Ahora la IA recibe el mismo bloque que la ruta reemplaza, y nada más: el <div>
del escrito que arman `_generar_dictamen_html` y `multi_codigo`. Lo que se le
manda y lo que se cambia salen del mismo patrón.
"""

from __future__ import annotations

import re
from html import unescape

from app.services import nota_del_pie

# El <div> del escrito. En los dictámenes de varios códigos hay uno por código:
# «Refinar» cambia el primero, y la IA recibe ese mismo.
PATRON_DEL_ESCRITO = re.compile(
    r'(<div style="font-size:12px;line-height:1\.9;[^"]*">)(.*?)(</div>)',
    re.DOTALL,
)
_SALTO = re.compile(r"<br\s*/?>", re.IGNORECASE)
_ETIQUETA = re.compile(r"<[^>]+>")
_ESPACIOS = re.compile(r"[ \t\r\f\v]+")

# La nota del pie de un texto fijo que la IA reescribió. Empieza como la de
# texto fijo, así que los que la cortan antes de entregar el escrito
# (`nota_del_pie.INICIOS`, `PATRON_INICIO`, `quitar`) la siguen cortando.
NOTA_REFINADO_CON_IA = (
    "Texto fijo del área, refinado con IA. Verificar antes de radicar ante la EPS."
)


def escrito_del_dictamen(html: str | None) -> str | None:
    """El texto del escrito que «Refinar» va a reemplazar, o None si no está."""
    m = PATRON_DEL_ESCRITO.search(html or "")
    if not m:
        return None
    texto = unescape(_ETIQUETA.sub(" ", _SALTO.sub("\n", m.group(2))))
    renglones = [_ESPACIOS.sub(" ", r).strip() for r in texto.split("\n")]
    texto = re.sub(r"\n{3,}", "\n\n", "\n".join(renglones)).strip()
    return texto or None


def cambiar_el_escrito(html: str, nuevo: str) -> tuple[str, bool]:
    """El dictamen con `nuevo` en lugar del escrito, y si encontró dónde ponerlo.

    Cuando la IA reescribe un texto fijo del área, la nota del pie deja de decir
    «sin IA»: se cambia la primera que va después del escrito cambiado.
    """
    html = html or ""
    m = PATRON_DEL_ESCRITO.search(html)
    if not m:
        return html, False
    argumento_html = nuevo.replace("\n", "<br/>")
    inicio = m.start()
    cambiado = html[:inicio] + m.group(1) + argumento_html + m.group(3)
    resto = html[m.end() :]
    resto = resto.replace(nota_del_pie.SIN_IA, NOTA_REFINADO_CON_IA, 1)
    return cambiado + resto, True
