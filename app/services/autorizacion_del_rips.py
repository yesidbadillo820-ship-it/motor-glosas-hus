"""SO21: el número de autorización que trae el RIPS, buscado en los PDF radicados de la factura.

POR QUÉ EXISTE (16-12-2026, HUS0000585496, SANITAS).

Las SO21 objetan el número de autorización que el RIPS trae para un servicio: que no está
(SO2101), o que no corresponde al prestador (SO2102), al servicio (SO2103) o a la persona
(SO2104). En la HUS0000585496 hubo tres SO2103, y el motor buscó para ellas lo mismo que para
cualquier SO: el resultado, la descripción quirúrgica, la hoja de gasto y la hoja de
administración. El escrito nombró esas páginas, que nada dicen de la autorización, y la IA
agregó que el número «HA SIDO VALIDADO POR EL SISTEMA DE INTEROPERABILIDAD» sin que nadie lo
hubiera mirado.

Yesid, ese día: «la idea es que esos de soportes lea realmente los soportes que se tienen
identifique que efectivamente este eso que estan reclamando que no esta cuando no se
encuentre por ningun lado o archivo diga esta peticion de soporte no se encuentra por ningun
archivo».

QUÉ HACE. Python encuentra el hecho y la IA no lo inventa, como en `ubicacion_soportes`:
- lee del RIPS el número de autorización de cada servicio objetado, por su código
  (`rips_fechas_atencion.FechasAtencion.autorizaciones`);
- lo busca en el texto de los PDF radicados con la factura, los mismos que el motor ya leyó
  para la glosa (no se abre nada más);
- si está en un soporte de autorización (el PDE o el OPF: en el HUS la autorización viaja ahí,
  `tools/auditar_devoluciones_eps.py`), el escrito lo nombra con su archivo y su página (la
  oración de P-117), y la nota dice si esa página nombra también el código del servicio;
- si no está en ninguno, el escrito ofrece la autorización (MG-02) y la nota del gestor dice
  que no se halló, en cuántos PDF se buscó y, si el número sale en otro archivo, en cuál;
- si el RIPS no trae número para ese servicio, o el servicio no está en el RIPS, la nota lo
  dice, y la IA recibe el dato para no afirmar lo contrario.

LO QUE NO HACE.
- No decide si la autorización corresponde al servicio: eso lo ve el gestor con la
  autorización en la mano. El motor solo dice dónde está el número y qué más hay en esa página.
- No lee los PDF escaneados sin texto: la nota dice cuántos hubo.
- No sabe qué tiene registrado la entidad: eso no está en los archivos del HUS.

Lo propuso Claude (G-75); el pedido es de Yesid.
"""

from __future__ import annotations

import re
from typing import Any, Optional

from app.services import ubicacion_soportes as _ubic

#: Las causales del Manual Único que objetan el número de autorización del RIPS.
_SO21 = re.compile(r"^SO21(?:\d{2})?$")
#: Los soportes de autorización del HUS. Res. 2284 de 2023, Anexo Técnico 2: el PDE es la
#: evidencia del envío del trámite y el OPF la orden o prescripción facultativa. «AUT» es el
#: nombre de una autorización subida suelta (`extractor_folios._CLASE_POR_PREFIJO`).
PREFIJOS_DE_AUTORIZACION = ("PDE", "OPF", "AUT")
#: El tipo con que el índice de soportes clasifica cada uno (`TIPOS_SOPORTE`), para el panel.
_TIPO_DEL_PREFIJO = {"PDE": "pde", "OPF": "otros_procedimientos", "AUT": "autorizacion"}
#: Con menos cifras el número no se busca: saldría en cualquier página.
MIN_CIFRAS = 6
# Una corrida de cifras, que pueden venir partidas por un espacio o un guion.
_RE_CIFRAS = re.compile(r"\d(?:[ \-]?\d)*")


def _limpio(codigo: Any) -> str:
    return re.sub(r"[^0-9A-Z]", "", str(codigo or "").upper())


def le_toca(codigo: Any) -> bool:
    """¿Es una SO21 (SO2101 a SO2104)?"""
    return bool(_SO21.match(_limpio(codigo)))


def _cifras(texto: Any) -> str:
    return re.sub(r"\D", "", str(texto or ""))


def se_puede_buscar(numero: str) -> bool:
    """Seis cifras o más, y no todas cero («0», «000000» no son un número)."""
    cifras = _cifras(numero)
    return len(cifras) >= MIN_CIFRAS and bool(cifras.strip("0"))


def esta_en(pagina: str, numero: str) -> bool:
    """¿La página trae ese número de autorización?

    Con nueve cifras o más se comparan las últimas nueve, como el cruce de autorizaciones
    del HUS (`tools/auditar_devoluciones_eps.py`): «5251-313608762» y «313608762» son la
    misma. Con menos, el número entero. Las cifras pueden venir partidas por un espacio o un
    guion («313 608 762»), y el número puede ir pegado a otro con un espacio
    («313608762 584103»): tiene que terminar donde termina un pedazo, nunca a la mitad."""
    cifras = _cifras(numero)
    if not se_puede_buscar(numero):
        return False
    for m in _RE_CIFRAS.finditer(pagina or ""):
        pedazos = re.split(r"[ \-]", m.group())
        for fin in range(1, len(pedazos) + 1):
            if len(cifras) >= 9:
                if "".join(pedazos[:fin]).endswith(cifras[-9:]):
                    return True
            elif any("".join(pedazos[ini:fin]) == cifras for ini in range(fin)):
                return True
    return False


def nombra_el_codigo(pagina: str, codigo: str) -> bool:
    """¿La página nombra el código del servicio, como palabra suelta?"""
    texto = str(pagina or "").upper()
    for forma in {str(codigo or "").strip().upper(), _limpio(codigo)}:
        if forma and re.search(rf"(?<![0-9A-Z]){re.escape(forma)}(?![0-9A-Z])", texto):
            return True
    return False


def es_de_autorizacion(nombre: str) -> bool:
    """¿El archivo es un soporte de autorización (PDE, OPF o AUT)?"""
    return _ubic.es_del_tipo(nombre, PREFIJOS_DE_AUTORIZACION)


def _servicios(texto_glosa: str, cups: str) -> list[dict[str, str]]:
    """[{codigo, descripcion}] de los renglones SO21 de la glosa: el de la caja o los de un
    grupo de «Analizar todos». Sin renglones legibles, el código que trae la glosa."""
    from app.services.factura_de_compra import renglones_de_la_glosa

    servicios: list[dict[str, str]] = []
    for r in renglones_de_la_glosa(texto_glosa or ""):
        codigo = str(r.get("codigo") or "").strip()
        if le_toca(r.get("causal")) and codigo and all(s["codigo"] != codigo for s in servicios):
            servicios.append({"codigo": codigo, "descripcion": str(r.get("descripcion") or "")})
    if not servicios and str(cups or "").strip():
        servicios.append({"codigo": str(cups).strip(), "descripcion": ""})
    return servicios


def _numeros_del_rips(rips: Any, codigo: str) -> Optional[list[str]]:
    """Los números de autorización que el RIPS trae para ese código ("" si no trae), o None
    si el código no está en el RIPS."""
    numeros: list[str] = []
    encontrado = False
    for cod, numero in getattr(rips, "autorizaciones", None) or ():
        if _limpio(cod) == _limpio(codigo):
            encontrado = True
            if numero not in numeros:
                numeros.append(numero)
    return numeros if encontrado else None


def _donde(numero: str, codigo: str, leidos: list) -> tuple[Optional[dict], Optional[dict]]:
    """(la mejor página en un soporte de autorización, la primera en cualquier otro PDF).

    En los de autorización gana la página que nombra también el código del servicio."""
    en_autorizacion: Optional[dict] = None
    en_otro: Optional[dict] = None
    for nombre, paginas in leidos or []:
        de_autorizacion = es_de_autorizacion(nombre)
        for i, pagina in enumerate(paginas or []):
            if not esta_en(pagina, numero):
                continue
            hallazgo = {
                "archivo": nombre,
                "pagina": i + 1,
                "con_el_codigo": nombra_el_codigo(pagina, codigo),
            }
            if not de_autorizacion:
                en_otro = en_otro or hallazgo
            elif en_autorizacion is None or (
                hallazgo["con_el_codigo"] and not en_autorizacion["con_el_codigo"]
            ):
                en_autorizacion = hallazgo
    return en_autorizacion, en_otro


def documento(numero: str) -> str:
    """Cómo se nombra en el escrito: «LA AUTORIZACIÓN NÚMERO 313608762»."""
    return f"LA AUTORIZACIÓN NÚMERO {str(numero).strip().upper()}"


def _cita(numero: str, hallazgo: Optional[dict], codigo: str) -> dict:
    """La cita con la forma de `ubicacion_soportes` (`schemas.SoportesCitados`)."""
    doc = documento(numero)
    if hallazgo:
        prefijo = _ubic.prefijo_del_archivo(hallazgo["archivo"])
        return {
            "documento": doc,
            "tipo": _TIPO_DEL_PREFIJO.get(prefijo),
            "hallado": True,
            "archivo": hallazgo["archivo"],
            "pagina": int(hallazgo["pagina"]),
            "como_se_hallo": (
                "El número de autorización del RIPS está en esa página"
                + (
                    f", junto al código {codigo} del servicio"
                    if hallazgo["con_el_codigo"]
                    else ", sin el código del servicio"
                )
            ),
            "oracion": _ubic.oracion_de_un_hallazgo(doc, hallazgo),
            "pista": None,
        }
    return {
        "documento": doc,
        "tipo": None,
        "hallado": False,
        "archivo": None,
        "pagina": None,
        "como_se_hallo": None,
        "oracion": _ubic.oracion_que_ofrece([doc]),
        "pista": None,
    }


def _el_servicio(s: dict[str, str]) -> str:
    descripcion = " ".join(str(s.get("descripcion") or "").split())
    return f"el servicio {s['codigo']}" + (f" ({descripcion})" if descripcion else "")


def ubicar_la_autorizacion(
    texto_glosa: str, codigo: str, radicados: Optional[dict], rips: Any, cups: str = ""
) -> Optional[dict]:
    """Lo que el motor halló del número de autorización de una SO21, o None si no le toca.

    `{"ubicacion": dict | None, "datos": [str], "notas": [str]}`:
    - `ubicacion`, con la forma de `ubicacion_soportes.ubicar_para_la_pantalla`, para que el
      escrito nombre lo hallado y ofrezca lo que no (P-117 y MG-02), y el freno juzgue las
      ubicaciones que escriba la IA; None si no hay número que buscar o no se leyó Y:;
    - `datos`, los renglones del dato para la IA;
    - `notas`, lo que va a la lista del gestor y no dice ya la nota de lo no hallado.
    """
    if not le_toca(codigo):
        return None
    servicios = _servicios(texto_glosa, cups)
    datos: list[str] = []
    notas: list[str] = []
    citas: list[dict] = []
    if not servicios:
        return None
    if rips is None or not getattr(rips, "autorizaciones", None):
        problema = str(getattr(rips, "problema", "") or "").strip()
        notas.append(
            "No se leyeron los números de autorización del RIPS de la factura"
            + (f" ({problema})" if problema else "")
            + ": el motor no pudo buscar en los soportes la autorización que objeta la glosa. "
            "Revísela antes de radicar."
        )
        return {"ubicacion": None, "datos": datos, "notas": notas}

    leidos = list((radicados or {}).get("leidos") or [])
    se_busco = bool(leidos)
    archivo_rips = str(getattr(rips, "archivo", "") or "").strip()
    for s in servicios:
        numeros = _numeros_del_rips(rips, s["codigo"])
        if numeros is None:
            datos.append(f"{_el_servicio(s)}: no está en el RIPS de la factura.")
            notas.append(
                f"{_el_servicio(s)[0].upper()}{_el_servicio(s)[1:]} no está en el RIPS de la "
                f"factura{f' ({archivo_rips})' if archivo_rips else ''}: no se sabe qué número "
                "de autorización le reportó el hospital. Revíselo antes de radicar."
            )
            continue
        for numero in numeros:
            if not numero:
                datos.append(f"{_el_servicio(s)}: el RIPS NO trae número de autorización.")
                notas.append(
                    f"El RIPS de la factura no trae número de autorización para "
                    f"{_el_servicio(s)}. Revise la glosa antes de radicar."
                )
                continue
            if not se_puede_buscar(numero):
                datos.append(
                    f"{_el_servicio(s)}: el RIPS trae «{numero}» como número de autorización."
                )
                notas.append(
                    f"El RIPS trae «{numero}» como número de autorización de {_el_servicio(s)}: "
                    "es muy corto para buscarlo en los soportes. Revíselo antes de radicar."
                )
                continue
            en_autorizacion, en_otro = _donde(numero, s["codigo"], leidos)
            citas.append(_cita(numero, en_autorizacion, s["codigo"]))
            if en_autorizacion:
                datos.append(
                    f"{_el_servicio(s)}: el RIPS trae la autorización número {numero}, y está en "
                    f"el archivo {en_autorizacion['archivo']}, página {en_autorizacion['pagina']}"
                    + (
                        ", en la misma página que el código del servicio."
                        if en_autorizacion["con_el_codigo"]
                        else "; esa página no nombra el código del servicio."
                    )
                )
                if not en_autorizacion["con_el_codigo"]:
                    notas.append(
                        f"La autorización número {numero} que trae el RIPS para "
                        f"{_el_servicio(s)} está en {en_autorizacion['archivo']}, página "
                        f"{en_autorizacion['pagina']}, pero esa página no nombra el código "
                        f"{s['codigo']}: confirme antes de radicar que es la de ese servicio."
                    )
                continue
            datos.append(
                f"{_el_servicio(s)}: el RIPS trae la autorización número {numero}, y el motor "
                + (
                    "NO la halló en los soportes de autorización radicados con la factura."
                    if se_busco
                    else "no pudo buscarla en los PDF radicados con la factura."
                )
            )
            if en_otro:
                notas.append(
                    f"El número de autorización {numero} que trae el RIPS para "
                    f"{_el_servicio(s)} no está en un soporte de autorización (PDE u OPF): "
                    f"solo aparece en {en_otro['archivo']}, página {en_otro['pagina']}."
                )
    ubicacion = _ubic.ubicacion_con(citas, radicados) if citas and radicados else None
    return {"ubicacion": ubicacion, "datos": datos, "notas": notas}


def dato_para_la_ia(resultado: Optional[dict]) -> str:
    """El bloque del prompt: lo que el motor leyó en el RIPS y halló en los PDF."""
    datos = (resultado or {}).get("datos") or []
    if not datos:
        return ""
    return "\n".join(
        [
            "═══ EL NÚMERO DE AUTORIZACIÓN QUE OBJETA LA GLOSA (lo leyó el motor en el RIPS de "
            "la factura y lo buscó en los PDF radicados) ═══",
            *[f"  · {d[0].upper()}{d[1:]}" for d in datos],
            "Use solo estos números. No escriba que un número de autorización fue validado, "
            "verificado o aprobado por un sistema, ni que está en los soportes o que corresponde "
            "al servicio, si este bloque no lo dice.",
            "═══",
        ]
    )
