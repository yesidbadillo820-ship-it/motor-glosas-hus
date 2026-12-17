"""Radicador de FOMAG en Horus (V3, Pilar 1 · G-59, 27-11-2026).

QUÉ HACE. Contesta en Horus (horus2.horus-health.com, pestaña PENDIENTES) las
glosas de FOMAG que ya están listas en el motor, sin que nadie pegue nada a mano.
Yesid, 27-11-2026, con la HUS0000580849 abierta en Horus: «LA IDEA ES QUE DESDE
EL MOTOR LO HAGAMOS PARA QUE QUEDE DE UNA VEZ EN EL MOTOR» y «nunca dije que
ibamos a poner a mano le dije desde el motor hacer todo».

En el formulario «Respuesta» de Horus cada servicio glosado es un renglón. En
cada renglón el robot pone lo que dice el motor de ese concepto:

    Cod. rta1                        el código de respuesta (RE9901…)
    Detalle rta1 prestador (lápiz)   el escrito, igual al de «Copiar texto»
    Vr. inicial acepta prestador     lo aceptado (con MG-25, $ 0)
    Vr. inicial no acepta prestador  lo objetado menos lo aceptado
    ✓                                guarda el renglón: «Respuesta a glosa guardada con
                                     éxito!». Ahí nace la respuesta, el renglón queda
                                     bloqueado y el ✓ pasa a ser «Reiniciar glosa»
    Archivo                          el PDF radicable de la factura, DESPUÉS del ✓:
                                     «Adjunto cargado con éxito!»

y al final oprime GUARDAR RESPUESTA («Respuesta guardada con éxito.»): Horus vuelve a
la lista y la factura sale de PENDIENTES. El pantallazo del formulario lleno queda de
prueba, y el motor deja la glosa radicada con él.

EL ORDEN, COMO LO HIZO YESID (27-11-2026). El robot subía el PDF antes del ✓, como en
RATIFICADAS, y Horus contestaba «Aun no existe una respuesta!» y borraba lo escrito
(piloto, trabajo #51). Yesid radicó la HUS0000580849 con la grabadora de Playwright
abierta («que mire como lo hago yo paso a paso»): el ✓, después el PDF y al final
GUARDAR RESPUESTA. El robot nunca oprime «Reiniciar glosa».

ANTES DE TOCAR NADA, el robot comprueba:
  · que la factura esté en PENDIENTES;
  · que cada renglón de Horus sea uno del motor (código de glosa, valor y
    servicio), y que ninguno esté contestado ya;
  · que cada renglón tenga su escrito y su código, y que el escrito quepa.
Si algo no cuadra, no escribe nada: la glosa queda para una persona, con el
motivo. Al motor le avisa justo antes del primer ✓, que es lo primero que
guarda (`radicador_comun.correr(..., avisa_el_bot=True)`).

EL CAPTCHA. Horus pide «No soy un robot». El robot guarda la sesión en su
perfil (~/.fomag_horus_profile), así que suele pedirlo una vez al día. Desde el
17-12-2026 el robot trabaja SIN VENTANA mientras esa sesión sirve, como el del SIMED
(lo pidió Yesid). Cuando Horus pide entrar de nuevo, el robot abre la ventana con el
usuario y la clave ya escritos y espera 4 minutos a que una persona marque la casilla
y oprima INGRESAR. Si nadie lo hace, la glosa queda en «La radica una persona», con
el motivo. Con `--con-cabeza`, la ventana se ve desde el principio.

LA CLAVE. Sale del usuario de Windows del PC: FOMAG_USER y FOMAG_PASSWORD. El
robot la lee del entorno o, si el agente de bots se abrió antes de guardarla,
del registro de Windows. El motor nunca la ve. Cómo se guarda:
tools/README_radicar_glosas_fomag.md.

CÓMO SE USA. Lo lanza el motor desde «Radicar respuestas». A mano, en el PC:

    cd C:\\motor-glosas\\repo
    py tools\\radicar_glosas_fomag.py --ensayo --factura HUS0000580849
        ENSAYO: llena el formulario SIN guardar, toma el pantallazo y sale.
    py tools\\radicar_glosas_fomag.py
        PILOTO: una sola factura de la cola. Mírela en Horus.
    py tools\\radicar_glosas_fomag.py --limite 20 --piloto-ok
        Varias, solo después de revisar el piloto.

Arquitectura: docs/ARQUITECTURA_V3_PILAR1_RPA.md, §12.
"""

from __future__ import annotations

import contextlib
import logging
import os
import re
import socket
import sys
import time
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Optional
from urllib.parse import urlsplit

_AQUI = Path(__file__).resolve().parent
if str(_AQUI) not in sys.path:
    sys.path.insert(0, str(_AQUI))

from _dinero import a_numero, a_texto  # noqa: E402  (el lector único de pesos)
from radicador_comun import (  # noqa: E402
    ColaMotor,
    PilotoNoConfirmado,  # noqa: F401
    RequierePersona,
    SesionNoDisponible,
    correr,
    limite_efectivo,  # noqa: F401
    parser_comun,
    variable_de_windows,
)

PORTAL = "FOMAG"
PESTANA = "PENDIENTES"
#: Lo que el robot espera a que una persona marque «No soy un robot».
ESPERA_CAPTCHA_S = 240
#: Lo que se espera a que la grilla de Horus traiga la factura (es lenta).
ESPERA_GRILLA_S = 45
PERFIL_POR_DEFECTO = Path.home() / ".fomag_horus_profile"

logger = logging.getLogger("radicador.fomag")


# ─── La clave de FOMAG ──────────────────────────────────────────────────


#: El lector de la variable de Windows vive en `radicador_comun` desde el 09-12-2026
#: (lo usa también DUSAKAWI). Se conserva el nombre: las pruebas lo cambian aquí.
_variable_de_windows = variable_de_windows


def credenciales() -> tuple[str, str]:
    """(usuario, clave) de Horus. Nunca salen de este PC."""
    usuario = os.environ.get("FOMAG_USER", "").strip() or _variable_de_windows("FOMAG_USER")
    clave = os.environ.get("FOMAG_PASSWORD", "").strip() or _variable_de_windows("FOMAG_PASSWORD")
    if not usuario or not clave:
        raise SesionNoDisponible(
            "En este PC no está guardada la clave de FOMAG (FOMAG_USER y FOMAG_PASSWORD, "
            "en el usuario de Windows). Guárdela con el comando de "
            "tools/README_radicar_glosas_fomag.md (PowerShell normal, sin administrador) "
            "y vuelva a mandar la glosa."
        )
    return usuario, clave


# ─── Lo que se compara (sin navegador) ──────────────────────────────────


def _sin_tildes(s: Any) -> str:
    s = unicodedata.normalize("NFKD", str(s if s is not None else ""))
    return "".join(c for c in s if not unicodedata.combining(c))


def columna(texto: Any) -> str:
    """«Vr. inicial no acepta prestador» → «VRINICIALNOACEPTAPRESTADOR»."""
    return "".join(c for c in _sin_tildes(texto).upper() if c.isalnum())


def pesos(valor: Any) -> Optional[int]:
    """La plata como entero, con el lector único del repositorio (`tools/_dinero.py`).

    None si no trae ninguna cifra: así «no se pudo leer» no se confunde con «$ 0»."""
    if valor is None or isinstance(valor, bool):
        return None
    if not isinstance(valor, (int, float)) and not re.search(r"\d", str(valor)):
        return None
    return int(round(a_numero(valor)))


def codigo_de_glosa(texto: Any) -> str:
    """«TA0201…», «TA02 01 TARIFAS» → «TA0201». Vacío si no hay código."""
    limpio = re.sub(r"[^A-Z0-9]", "", _sin_tildes(texto).upper())
    m = re.search(r"[A-Z]{2}\d{4}", limpio)
    return m.group(0) if m else ""


def corta(factura: Any) -> str:
    """«HUS0000580849» → «HUS580849», como la escribe Horus."""
    f = re.sub(r"\s+", "", str(factura or "")).upper()
    m = re.match(r"^([A-Z]+)0*(\d+)$", f)
    return f"{m.group(1)}{m.group(2)}" if m else f


def mismo_servicio(a: Any, b: Any) -> bool:
    """«890282H» (el código del HUS) y «890282» (el CUPS que muestra Horus) son el
    mismo. Si falta uno de los dos, no hay con qué decir que no."""
    x = re.sub(r"[^A-Z0-9]", "", _sin_tildes(a).upper())
    y = re.sub(r"[^A-Z0-9]", "", _sin_tildes(b).upper())
    if not x or not y or x == y:
        return True
    menor, mayor = sorted((x, y), key=len)
    return len(menor) >= 5 and mayor.startswith(menor) and len(mayor) - len(menor) <= 3


def _palabras(texto: Any) -> set[str]:
    return {p for p in re.findall(r"[A-Z0-9]{3,}", _sin_tildes(texto).upper())}


def misma_descripcion(a: Any, b: Any) -> bool:
    """Las dos descripciones nombran el mismo servicio (la mitad de sus palabras)."""
    x, y = _palabras(a), _palabras(b)
    if not x or not y:
        return False
    return len(x & y) / min(len(x), len(y)) >= 0.5


@dataclass
class RenglonDeHorus:
    """Un renglón del formulario «Respuesta» de Horus, como se leyó."""

    posicion: int
    servicio: str
    descripcion: str
    codigo_glosa: str
    valor_objetado: Optional[int]
    #: Lo que ya trae «Cod. rta1». Vacío si nadie lo ha contestado.
    contestado: str = ""


def _que(h: RenglonDeHorus) -> str:
    valor = a_texto(h.valor_objetado) if h.valor_objetado is not None else "$?"
    return " ".join(x for x in (h.codigo_glosa or "?", h.servicio, valor) if x)


def _que_del_motor(m: dict) -> str:
    valor = a_texto(pesos(m.get("valor_objetado")) or 0)
    return " ".join(x for x in (m.get("codigo_glosa") or "?", m.get("servicio") or "", valor) if x)


def _es_el_mismo(h: RenglonDeHorus, m: dict) -> bool:
    return mismo_servicio(h.servicio, m.get("servicio")) or misma_descripcion(
        h.descripcion, m.get("descripcion")
    )


def _lo_que_se_escribe(m: dict) -> tuple:
    return (
        (m.get("codigo_respuesta") or "").upper(),
        m.get("texto") or "",
        pesos(m.get("valor_aceptado")) or 0,
    )


def emparejar(horus: list[RenglonDeHorus], motor: list[dict]) -> list[tuple[RenglonDeHorus, dict]]:
    """Cada renglón de Horus con el suyo del motor, uno a uno. Si no cuadra, no se adivina.

    Manda el código de glosa y el valor, que salen de la glosa de FOMAG en los dos
    lados. El servicio (o su descripción) confirma, y desempata cuando hay varios.
    Cualquier duda levanta `RequierePersona` con el renglón que no cuadró."""
    if not horus:
        raise RequierePersona("El formulario de Horus no muestra renglones para contestar.")
    libres = list(range(len(motor)))
    pares: list[tuple[RenglonDeHorus, dict]] = []
    for h in horus:
        if h.valor_objetado is None or not h.codigo_glosa:
            raise RequierePersona(
                f"No pude leer el código o el valor del renglón {_que(h)} en Horus."
            )
        cand = [
            i
            for i in libres
            if codigo_de_glosa(motor[i].get("codigo_glosa")) == h.codigo_glosa
            and pesos(motor[i].get("valor_objetado")) == h.valor_objetado
        ]
        if len(cand) > 1:
            # 27-11-2026 (auditoría): si ninguno es su servicio, no se toma el primero.
            # Antes, con escritos iguales, el renglón quedaba con el de otro servicio.
            mismos = [i for i in cand if _es_el_mismo(h, motor[i])]
            if not mismos:
                raise RequierePersona(
                    f"El renglón {_que(h)} de Horus tiene el código y el valor de "
                    f"{len(cand)} del motor, pero ninguno es su servicio."
                )
            cand = mismos
        if not cand:
            del_motor = "; ".join(_que_del_motor(motor[i]) for i in libres[:4]) or "ninguno"
            raise RequierePersona(
                f"El renglón {_que(h)} de Horus no está entre los del motor (quedan: {del_motor})."
            )
        if len(cand) == 1 and not _es_el_mismo(h, motor[cand[0]]):
            raise RequierePersona(
                f"El renglón {_que(h)} de Horus tiene el código y el valor de uno del motor, "
                f"pero es otro servicio ({_que_del_motor(motor[cand[0]])})."
            )
        if len({_lo_que_se_escribe(motor[i]) for i in cand}) > 1:
            raise RequierePersona(
                f"Varios conceptos del motor cuadran con el renglón {_que(h)} y tienen "
                "escritos distintos: no se sabe cuál va."
            )
        i = cand[0]
        libres.remove(i)
        pares.append((h, motor[i]))
    if libres:
        sobran = "; ".join(_que_del_motor(motor[i]) for i in libres[:4])
        raise RequierePersona(
            f"El motor tiene {len(libres)} renglón(es) que Horus no muestra ({sobran})."
        )
    for h, m in pares:
        if m.get("motivo") or not m.get("texto") or not m.get("codigo_respuesta"):
            raise RequierePersona(
                f"El renglón {_que(h)}: {m.get('motivo') or 'no tiene escrito o código en el motor'}."
            )
    # 16-12-2026, HUS0000585876: el ✓ guardó el renglón y el PDF no entró. Un renglón que
    # ya trae el código del motor puede ser ese, y el robot sigue desde ahí si lo guardado
    # es lo del motor (`_ya_guardado_con_lo_del_motor`). Con otro código, no se toca. Si la
    # casilla no deja leer ningún código (un número de Horus, o nada), aquí no se decide:
    # `_ya_guardado_con_lo_del_motor` compara el renglón completo.
    otros = [
        (h, m)
        for h, m in pares
        if _codigos_de_respuesta(h.contestado)
        and str(m.get("codigo_respuesta") or "").upper() not in _codigos_de_respuesta(h.contestado)
    ]
    if otros:
        h, m = otros[0]
        raise RequierePersona(
            f"Horus ya tiene {len(otros)} renglón(es) contestado(s) con otra respuesta en esta "
            f"factura (el {_que(h)} dice «{h.contestado}», y el motor tiene "
            f"{m.get('codigo_respuesta')}). El robot no escribe encima: mírela en Horus."
        )
    return pares


def valores_del_renglon(h: RenglonDeHorus, m: dict) -> tuple[int, int]:
    """(lo aceptado, lo no aceptado). Sale de la plata del motor y del objetado de Horus."""
    objetado = int(h.valor_objetado or 0)
    aceptado = pesos(m.get("valor_aceptado")) or 0
    if aceptado < 0 or aceptado > objetado:
        raise RequierePersona(
            f"El renglón {_que(h)}: el motor acepta {a_texto(aceptado)} de "
            f"{a_texto(objetado)}, y eso no cuadra."
        )
    return aceptado, objetado - aceptado


def mismo_texto(leido: Any, esperado: Any) -> bool:
    """El texto que quedó en el cuadro es el que se escribió (sin contar los «\\r»)."""

    def _n(s: Any) -> str:
        return str(s or "").replace("\r\n", "\n").replace("\r", "\n").strip()

    return _n(leido) == _n(esperado)


def radicado_de(numero_en_horus: Any, factura: Any) -> str:
    """El «radicado» que queda en el libro: el número de la cuenta en Horus."""
    n = re.sub(r"\D", "", str(numero_en_horus or ""))
    return f"FOMAG-{n}" if n else f"FOMAG-{corta(factura)}-{time.strftime('%Y%m%d')}"


# ─── El navegador ───────────────────────────────────────────────────────


def _abrir_el_perfil(pw, perfil: Path, args, *, con_ventana: bool):
    """El navegador con el perfil del robot (donde Horus guarda la sesión) y su pestaña."""
    ctx = pw.chromium.launch_persistent_context(
        user_data_dir=str(perfil),
        headless=not con_ventana,
        slow_mo=300 if getattr(args, "lento", False) else 0,
        accept_downloads=True,
        viewport={"width": 1600, "height": 900},
    )
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.set_default_navigation_timeout(120000)
    page.set_default_timeout(30000)
    page.on("dialog", lambda d: d.accept())
    return ctx, page


def _ya_tiene_la_sesion(page) -> bool:
    """¿Horus deja entrar con la sesión que guardó el perfil, sin pedir el captcha?
    Lo mismo que mira `login` antes de llenar el formulario, pero sin esperar a nadie."""
    from responder_glosas_fomag import PORTAL_LOGIN, _goto_tolerante, _logueado

    _goto_tolerante(page, PORTAL_LOGIN)
    page.wait_for_timeout(2500)
    return bool(_logueado(page))


def abrir_sesion(pw, args):
    """Abre Horus con el perfil del robot, sin ventana. Si Horus pide el captcha, abre la
    ventana y espera a la persona.

    17-12-2026, Yesid, mirando el robot del SIMED: «este bot no genera una pestaña de
    navegacion adicional esto se podria implementar para las demas entiidades». El de
    Horus abría siempre su ventana, porque el «No soy un robot» lo marca una persona. Pero
    Horus solo lo pide cuando la sesión guardada en el perfil se venció: con la sesión
    viva, el robot trabaja sin ventana, como el del SIMED. Si Horus pide entrar, se cierra
    ese navegador y se abre el mismo perfil con ventana, como antes. Con `--con-cabeza`,
    la ventana se ve desde el principio."""
    from responder_glosas_fomag import login

    usuario, clave = credenciales()
    perfil = Path(getattr(args, "perfil", "") or PERFIL_POR_DEFECTO)
    perfil.mkdir(parents=True, exist_ok=True)
    espera = int(getattr(args, "espera_captcha", ESPERA_CAPTCHA_S) or ESPERA_CAPTCHA_S)

    if not getattr(args, "con_cabeza", False):
        ctx = page = None
        adentro = False
        try:
            ctx, page = _abrir_el_perfil(pw, perfil, args, con_ventana=False)
        except Exception as e:  # noqa: BLE001 — con la ventana se intenta como siempre
            logger.info(f"  No pude abrir Horus sin ventana ({e}): sigo con la ventana.")
        if page is not None:
            try:
                adentro = _ya_tiene_la_sesion(page)
            except Exception as e:  # noqa: BLE001 — con la ventana se intenta como siempre
                logger.info(f"  No pude mirar la sesión de Horus sin ventana ({e}).")
        if adentro:
            logger.info("Horus tiene la sesión abierta: el robot sigue sin abrir ventana.")
            return page, ctx.close
        if ctx is not None:
            with contextlib.suppress(Exception):  # adorno: si ya se cerró, no queda nada
                ctx.close()
            logger.info(
                "Horus pide entrar de nuevo: abro su ventana para marcar «No soy un robot»."
            )

    ctx, page = _abrir_el_perfil(pw, perfil, args, con_ventana=True)

    def _cerrar() -> None:
        try:
            ctx.close()
        except Exception:  # noqa: BLE001  # adorno: cerrar el navegador al final; si ya se cerró, no queda nada que hacer
            pass

    try:
        login(page, usuario, clave, timeout_login_s=espera)
    except RuntimeError as e:
        # `login` levanta RuntimeError solo cuando venció la espera del captcha.
        _cerrar()
        raise SesionNoDisponible(
            "Horus pidió «No soy un robot» y nadie lo marcó a tiempo, o la clave no entró. "
            "Cuando vuelva a mandar el robot, marque la casilla en la ventana de Horus y "
            f"oprima INGRESAR (el robot espera {espera // 60} minutos). Detalle: {e}"
        ) from e
    except Exception:
        # La red o Horus caído: no es asunto de una persona. La glosa vuelve a la
        # cola (radicador_comun la rescata) y otro intento la toma.
        _cerrar()
        raise
    return page, ctx.close


def _a_la_grilla(page) -> None:
    """Auditoría → Facturas prestador → PENDIENTES. Si quedó un formulario abierto,
    se sale sin guardar: la navegación lo descarta."""
    from responder_glosas_fomag import ir_a_pestana

    ir_a_pestana(page, PESTANA)


_LEER_TABLAS = r"""() => {
    const out = [];
    for (const t of document.querySelectorAll('table, mat-table')) {
        if (!t.offsetParent) continue;
        let hs = t.querySelectorAll('thead th, thead td, mat-header-cell, [role=columnheader]');
        const headers = Array.from(hs).map(h => (h.innerText || '').trim());
        const filas = [];
        for (const tr of t.querySelectorAll('tbody tr, mat-row')) {
            if (!tr.offsetParent) continue;
            const celdas = Array.from(tr.querySelectorAll(':scope > td, :scope > mat-cell'))
                .map(td => (td.innerText || '').trim());
            if (celdas.join('').trim()) filas.push(celdas);
        }
        out.push({headers, filas});
    }
    return out;
}"""


def _fila_de_la_grilla(page, forma: str) -> Optional[dict]:
    """La fila de la factura en la grilla, si está. {"radicado": …, "valor": …}."""
    buscada = columna(forma)
    for tabla in page.evaluate(_LEER_TABLAS) or []:
        headers = [columna(h) for h in tabla.get("headers") or []]
        for celdas in tabla.get("filas") or []:
            if not any(columna(c) == buscada for c in celdas):
                continue

            def _de(*nombres: str) -> str:
                for nombre in nombres:
                    for i, h in enumerate(headers):
                        if h == nombre and i < len(celdas):
                            return celdas[i]
                return ""

            return {"radicado": _de("RADICADO"), "valor": _de("VALORFACTURA", "VALOR")}
    return None


def _buscar_factura(page, factura: str) -> dict:
    """Filtra la factura en PENDIENTES. Levanta RequierePersona si no está."""
    from responder_glosas_fomag import _formas_factura, filtrar_por_factura

    for forma in _formas_factura(factura):
        if not filtrar_por_factura(page, forma, timeout_s=ESPERA_GRILLA_S):
            continue
        fila = _fila_de_la_grilla(page, forma)
        if fila is not None:
            return {"forma": forma, **fila}
        if _boton_de_la_fila_exacta(page, forma) is not None:
            # La grilla no se dejó leer como tabla, pero la fila exacta está:
            # sin el número de la cuenta, que no es lo que se radica.
            logger.warning("  no pude leer el número de la cuenta en la grilla de Horus.")
            return {"forma": forma, "radicado": "", "valor": ""}
    raise RequierePersona(
        f"La factura {factura} no está en la pestaña PENDIENTES de Horus. Puede que ya esté "
        "contestada o que esté en RATIFICADAS: mírela en Horus."
    )


def _boton_de_la_fila_exacta(page, forma: str):
    """El «RESPUESTA GLOSA» de la fila cuya celda dice EXACTAMENTE la factura.

    Filtrar «HUS580849» también trae la «HUS5808490»: el botón de esa nunca sirve."""
    from responder_glosas_fomag import _primer_visible

    buscada = columna(forma)
    filas = page.locator("tr, [role=row], mat-row")
    for i in range(filas.count()):
        fila = filas.nth(i)
        try:
            if not fila.is_visible():
                continue
            celdas = fila.locator(":scope > td, :scope > mat-cell, :scope > [role=cell]")
            if not any(
                columna(celdas.nth(j).inner_text()) == buscada for j in range(celdas.count())
            ):
                continue
        except Exception:  # noqa: BLE001  # adorno: una fila que se cae mientras se lee se salta; si ninguna sirve, _abrir_formulario lo dice (RequierePersona)
            continue
        return _primer_visible(
            fila.locator("button:has-text('RESPUESTA'), a:has-text('RESPUESTA')")
        )
    return None


def _abrir_formulario(page, forma: str) -> None:
    """Oprime «RESPUESTA GLOSA» en la fila EXACTA de la factura (no en una que la contenga)."""
    boton = _boton_de_la_fila_exacta(page, forma)
    if boton is None:
        raise RequierePersona(
            f"La factura {forma} no tiene el botón «RESPUESTA GLOSA» en PENDIENTES."
        )
    boton.click()
    page.wait_for_selector("text=GUARDAR RESPUESTA", timeout=30000)
    page.wait_for_timeout(800)
    if columna(forma) not in columna(page.inner_text("body")[:4000]):
        raise RuntimeError(f"Se abrió un formulario que no dice «Factura # {forma}».")


#: Las columnas del formulario de respuesta inicial (pantallazo del 27-11-2026).
COLUMNAS = {
    "servicio": ("CODIGOSERVICIO", "CODSERVICIO"),
    "descripcion": ("DESCRIPCIONDELSERVICIO", "DESCRIPCIONSERVICIO"),
    "codigo_glosa": ("CODOBJECION", "CODIGOOBJECION"),
    "valor": ("VALORINICIALOBJETADO", "VRINICIALOBJETADO"),
    "cod_rta1": ("CODRTA1",),
    "detalle": ("DETALLERTA1PRESTADOR", "DETALLERTA1"),
    "acepta": ("VRINICIALACEPTAPRESTADOR", "VRINICIALACEPTA"),
    "no_acepta": ("VRINICIALNOACEPTAPRESTADOR", "VRINICIALNOACEPTA"),
    "archivo": ("ARCHIVO",),
    "guardar": ("GUARDAR",),
}


def indices_de_columnas(headers: list[str]) -> dict[str, int]:
    """Dónde está cada columna. Primero el nombre exacto, después el que lo contiene."""
    norm = [columna(h) for h in headers]
    idx: dict[str, int] = {}
    for clave, nombres in COLUMNAS.items():
        idx[clave] = next(
            (i for n in nombres for i, h in enumerate(norm) if h == n),
            next((i for n in nombres for i, h in enumerate(norm) if n in h), -1),
        )
    return idx


def _tabla_del_formulario(page):
    """La tabla visible que tiene «Cod. rta1» y «Detalle rta1 prestador»."""
    from responder_glosas_fomag import _headers_formulario

    for sel in ("table", "mat-table"):
        loc = page.locator(sel)
        for i in range(loc.count()):
            t = loc.nth(i)
            try:
                if not t.is_visible():
                    continue
            except Exception:  # noqa: BLE001  # adorno: una tabla que se cae mientras se mira se salta; si no queda ninguna, quien llama dice «No encontré la tabla del formulario»
                continue
            headers = _headers_formulario(t)
            idx = indices_de_columnas(headers)
            if idx["cod_rta1"] >= 0 and idx["detalle"] >= 0:
                return t, headers, idx
    return None, [], {}


def _valor_del_desplegable(celda) -> str:
    """Lo que ya muestra «Cod. rta1». Vacío si nada (el marcador de posición no cuenta)."""
    try:
        v = celda.evaluate(
            r"""(c) => {
                for (const el of c.querySelectorAll('select')) {
                    if (el.value) return (el.selectedOptions && el.selectedOptions[0])
                        ? el.selectedOptions[0].text : el.value;
                }
                for (const el of c.querySelectorAll('.mat-select-value-text, .mat-mdc-select-value-text')) {
                    const t = (el.innerText || '').trim();
                    if (t) return t;
                }
                for (const el of c.querySelectorAll('input')) { if (el.value) return el.value; }
                // Con una lista normal manda lo escogido: su texto trae TODAS las
                // opciones, «RE9901» incluida, aunque no haya nada escogido.
                if (c.querySelector('select')) return '';
                const t = (c.innerText || '').trim();
                return /\bRE\d{4}\b/i.test(t) ? t : '';
            }"""
        )
        return str(v or "").strip()
    except Exception:  # noqa: BLE001
        return ""


@dataclass
class Formulario:
    idx: dict
    filas: list  # los locators de los renglones visibles
    renglones: list[RenglonDeHorus]


def _leer_formulario(page) -> Formulario:
    """Lee el formulario abierto. Levanta si le falta una columna que el robot necesita."""
    from responder_glosas_fomag import _celda, _filas_formulario, _set_page_size_max

    _set_page_size_max(page)
    tabla, headers, idx = _tabla_del_formulario(page)
    if tabla is None:
        raise RuntimeError("No encontré la tabla del formulario de respuesta (Cod. rta1).")
    faltan = [c for c, i in idx.items() if i < 0 and c != "descripcion"]
    if faltan:
        raise RuntimeError(
            f"Al formulario de Horus le faltan columnas {faltan}. Encabezados: {headers}"
        )
    filas = _filas_formulario(tabla)
    renglones = []
    for n, f in enumerate(filas):

        def _texto(clave: str, f=f) -> str:
            c = _celda(f, idx.get(clave, -1))
            try:
                return (c.inner_text() or "").strip() if c is not None else ""
            except Exception:  # noqa: BLE001
                return ""

        renglones.append(
            RenglonDeHorus(
                posicion=n,
                servicio=_texto("servicio"),
                descripcion=_texto("descripcion"),
                codigo_glosa=codigo_de_glosa(_texto("codigo_glosa")),
                valor_objetado=pesos(_texto("valor")),
                contestado=_valor_del_desplegable(_celda(f, idx["cod_rta1"])),
            )
        )
    return Formulario(idx=idx, filas=filas, renglones=renglones)


def _boton_del_cuadro(campo, nombres: tuple[str, ...]):
    """El botón del cuadro donde está el campo (GUARDAR, CANCELAR…), nunca GUARDAR RESPUESTA.

    Primero el que dice exactamente eso; si no hay, el que lo contiene (un botón
    de Angular puede traer el nombre de su ícono pegado: «save GUARDAR»)."""
    try:
        cuadro = campo.locator("xpath=ancestor::*[.//button][1]")
        botones = cuadro.locator("button")
        visibles = []
        for i in range(botones.count()):
            b = botones.nth(i)
            if b.is_visible():
                visibles.append((b, columna(b.inner_text())))
        for b, texto in visibles:
            if texto in nombres:
                return b
        for b, texto in visibles:
            if "RESPUESTA" not in texto and any(n in texto for n in nombres):
                return b
    except Exception:  # noqa: BLE001  # adorno: sin botón devuelve None, y quien llama lo dice («No encontré el GUARDAR del cuadro del detalle»)
        pass
    return None


#: Lo que espera el clic de siempre en un botón del cuadro antes de oprimirlo de otra
#: forma (`_oprimir`, 27-11-2026). Las pruebas la bajan para no esperar.
ESPERA_DEL_CLIC_MS = 5000


def _oprimir(boton) -> None:
    """Oprime un botón del cuadro del detalle aunque haya quedado fuera de la pantalla.

    27-11-2026, 13:15, el ensayo de verdad de la HUS0000580849: el escrito largo estira
    el cuadro de «Detalle rta1 prestador», que está fijo en la pantalla, y su GUARDAR (un
    botón de Vuetify) quedó por debajo del borde. Playwright lo encontraba, pero no podía
    llevarlo a la vista, y el clic esperó 30 segundos («element is outside of the
    viewport»). Primero va el clic de siempre, con una espera corta. Si no se puede, se le
    pide al botón mismo que se oprima (su evento «click»), y eso no depende de la pantalla.
    Lo de después se comprueba igual: que el cuadro se cierre y el texto quede.

    Solo para los botones del cuadro: oprimir dos veces su GUARDAR o su CANCELAR no hace
    daño. El ✓ y GUARDAR RESPUESTA guardan en Horus y siguen con el clic de siempre."""
    try:
        boton.click(timeout=ESPERA_DEL_CLIC_MS)
        return
    except Exception:  # noqa: BLE001  # adorno: el clic de la pantalla no se pudo; va el del botón, y lo de después se comprueba igual
        pass
    boton.dispatch_event("click")


def _cerrar_cuadro(page, campo) -> None:
    b = _boton_del_cuadro(campo, ("CANCELAR", "CERRAR"))
    try:
        if b is not None:
            _oprimir(b)
        else:
            page.keyboard.press("Escape")
    except Exception:  # noqa: BLE001  # adorno: cerrar el cuadro es limpieza; el error que importa ya lo dijo quien lo llamó
        pass
    page.wait_for_timeout(400)


def _escribir_detalle(page, celda, texto: str) -> None:
    """El lápiz de «Detalle rta1 prestador»: escribe el escrito, comprueba que quedó
    entero y oprime el GUARDAR del cuadro (no el de la respuesta)."""
    from responder_glosas_fomag import _disparar_eventos, _primer_visible

    abiertos = _primer_visible(page.locator("textarea"))
    if abiertos is not None:  # un cuadro que quedó abierto de antes
        page.keyboard.press("Escape")
        page.wait_for_timeout(300)
    lapiz = (
        _primer_visible(
            celda.locator("button, [class*=edit i], [class*=pencil i], mat-icon, i, svg, a")
        )
        or celda
    )
    lapiz.click()
    campo = None
    fin = time.time() + 12
    while campo is None and time.time() < fin:
        campo = _primer_visible(page.locator("textarea"))
        if campo is None:
            page.wait_for_timeout(300)
    if campo is None:
        raise RuntimeError("No se abrió el cuadro de «Detalle rta1 prestador» con el lápiz.")
    tope = campo.get_attribute("maxlength")
    if tope and tope.strip().isdigit() and len(texto) > int(tope):
        _cerrar_cuadro(page, campo)
        raise RequierePersona(
            f"El escrito tiene {len(texto)} letras y Horus recibe {int(tope)} en «Detalle rta1 "
            "prestador». Hay que acortarlo en el motor, con «✍ Corregir a mano»."
        )
    campo.fill(texto)
    _disparar_eventos(campo, "input", "change")
    leido = campo.input_value()
    if not mismo_texto(leido, texto):
        _cerrar_cuadro(page, campo)
        raise RuntimeError(
            f"Horus no tomó el escrito entero: quedaron {len(leido)} de {len(texto)} letras."
        )
    guardar = _boton_del_cuadro(campo, ("GUARDAR", "ACEPTAR", "OK"))
    if guardar is None:
        _cerrar_cuadro(page, campo)
        raise RuntimeError("No encontré el GUARDAR del cuadro del detalle.")
    _oprimir(guardar)
    fin = time.time() + 8
    while time.time() < fin:
        try:
            if not campo.is_visible():
                return
        except Exception:  # noqa: BLE001
            return
        page.wait_for_timeout(250)
    raise RuntimeError("El cuadro del detalle no se cerró al oprimir su GUARDAR.")


def _poner_pesos(page, celda, valor: int, nombre: str) -> None:
    """Escribe la plata en su casilla y comprueba que quedó. Si Horus la llena
    solo (no se deja escribir), comprueba que diga lo mismo."""
    from responder_glosas_fomag import _disparar_eventos, _primer_visible

    campo = _primer_visible(celda.locator("input")) if celda is not None else None
    if campo is None:
        actual = pesos(celda.inner_text() if celda is not None else "")
        if (actual or 0) == valor:
            return
        raise RuntimeError(f"No encontré dónde escribir «{nombre}» (dice {actual}).")
    if campo.is_editable():
        campo.fill(str(valor))
        _disparar_eventos(campo, "input", "change", "blur")
        page.wait_for_timeout(250)
    actual = pesos(campo.input_value())
    if (actual or 0) != valor:
        raise RuntimeError(f"«{nombre}» quedó en {actual} y debía quedar en {valor}.")


#: Un código de respuesta (RE9901, RE9602…) en el texto de una opción.
_CODIGO_RE = re.compile(r"\bRE\d{4}\b", re.IGNORECASE)

#: Las opciones de una lista que se abre aparte (Vuetify en Horus; Angular Material).
_OPCIONES = (
    ".v-menu__content [role=option], .v-menu__content .v-list-item, "
    "[role=listbox] [role=option], mat-option"
)


def _opciones_a_la_vista(page) -> list[str]:
    """El texto de las opciones que la lista abierta muestra, para decir qué ofreció."""
    try:
        textos = page.evaluate(
            """(sel) => Array.from(document.querySelectorAll(sel))
                .filter((e) => e.offsetParent !== null)
                .map((e) => (e.innerText || '').trim().replace(/\\s+/g, ' '))
                .filter(Boolean)""",
            _OPCIONES,
        )
    except Exception:  # noqa: BLE001  # adorno: es solo para el mensaje; sin él, el error dice que no vio opciones
        return []
    vistas: list[str] = []
    for t in textos or []:
        if t not in vistas:
            vistas.append(t[:60])
    return vistas[:12]


def _escoger_escribiendo(page, celda, codigo: str) -> tuple[bool, list[str]]:
    """Escribe el código en la casilla de la lista y escoge la opción que lo trae.

    16-12-2026, HUS0000585876: la «Cod. rta1» de Horus es un autocompletar de
    Vuetify. Al abrirse pinta solo los primeros códigos de la lista, y los demás
    salen al bajar o al escribir. El robot abría la lista, no veía RE9901 y se
    rendía. Escribiendo el código, la lista lo trae arriba.

    Devuelve si quedó escogido y, si no, las opciones que mostró la lista: con lo
    escrito, o sin nada escrito si con lo escrito no salió ninguna."""
    from responder_glosas_fomag import _primer_visible

    caja = _primer_visible(celda.locator("input:not([type=hidden]):not([type=checkbox])"))
    if caja is None:
        return False, []
    try:
        caja.click(timeout=3000)
        caja.fill("")
        caja.type(codigo, delay=40)
    except Exception:  # noqa: BLE001  # adorno: si no deja escribir, se prueba abrir la lista con un clic (lo de antes)
        return False, []
    opcion = None
    fin = time.time() + 8
    while time.time() < fin and opcion is None:
        opcion = _primer_visible(page.locator(_OPCIONES).filter(has_text=codigo))
        if opcion is None:
            page.wait_for_timeout(250)
    if opcion is None:
        vistas = _opciones_a_la_vista(page)
        if not any(_CODIGO_RE.search(v) for v in vistas):
            # Con lo escrito no salió nada («No data available»): sin escribir, la
            # lista dice qué códigos ofrece Horus para este renglón.
            try:
                caja.fill("")
                page.wait_for_timeout(600)
                vistas = _opciones_a_la_vista(page) or vistas
            except Exception:  # noqa: BLE001  # adorno: solo para decir qué ofrecía la lista
                pass
        try:
            page.keyboard.press("Escape")
        except Exception:  # noqa: BLE001  # adorno: cierra la lista antes de seguir
            pass
        return False, vistas
    for forzar in (False, True):
        try:
            opcion.click(timeout=3000, force=forzar)
            break
        except Exception:  # noqa: BLE001  # adorno: si el clic normal no entra, se prueba forzado; abajo se mira lo escogido
            continue
    page.wait_for_timeout(500)
    return codigo.upper() in _valor_del_desplegable(celda).upper(), []


#: Lo que se espera a que Horus llene la lista «Cod. rta1» después de abrirla (la
#: mitad, después de escribir). Las pruebas la bajan.
ESPERA_DE_LA_LISTA_S = 16

#: 16-12-2026, HUS0000585876, el ensayo de las 14:22: ni el clic ni lo escrito
#: hicieron que la lista «Cod. rta1» mostrara una opción. Esa lista es un componente
#: de Vuetify 2, y Vue deja el componente en `__vue__` de su elemento. De ahí se lee
#: qué códigos trae, sin depender de que el menú se pinte, y se escoge con
#: `selectItem`, que es lo mismo que hace el clic en una opción. Si Horus envuelve
#: la lista en un componente suyo, `__vue__` es el de afuera: se busca hacia adentro
#: el que tiene la lista.
_JS_LISTA_VUE = r"""(c, [cod, escoger]) => {
  const raiz = c.querySelector('.v-autocomplete, .v-select');
  if (!raiz) return {vue: false, razon: 'la casilla no tiene una lista de Vuetify'};
  const cola = raiz.__vue__ ? [raiz.__vue__] : [];
  let vm = null;
  for (let n = 0; cola.length && n < 300; n++) {
    const v = cola.shift();
    if (v && typeof v.selectItem === 'function' && v.$el === raiz) { vm = v; break; }
    if (v && v.$children) cola.push(...v.$children);
  }
  if (!vm) return {vue: false, razon: raiz.__vue__
    ? 'el componente de la casilla no es una lista de Vuetify'
    : 'la casilla no trae su componente de Vue'};
  const leer = (f) => { try { const x = f(); return x == null ? '' : String(x); } catch (e) { return ''; } };
  const texto = (it) => (it !== null && typeof it === 'object')
    ? (leer(() => vm.getText(it)) + ' ' + leer(() => vm.getValue(it))).replace(/\s+/g, ' ').trim()
    : String(it);
  const lista = (vm.computedItems && vm.computedItems.length ? vm.computedItems : vm.items) || [];
  const textos = lista.map(texto);
  const patron = new RegExp('\\b' + cod.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '\\b', 'i');
  const i = textos.findIndex((t) => patron.test(t));
  if (escoger && i >= 0) vm.selectItem(lista[i]);
  // 16-12-2026, el ensayo de las 14:57: Vuetify cambia el valor (`internalValue`) en el
  // acto, pero pasa lo escogido a `selectedItems` en el ciclo siguiente. Leído en el
  // mismo instante, `selectedItems` seguía vacío. Cuenta lo uno o lo otro, y el valor
  // puede ser el código o un número de Horus: se busca su código en la lista.
  const valor = vm.internalValue !== undefined ? vm.internalValue : vm.lazyValue;
  const valores = valor == null ? [] : (Array.isArray(valor) ? valor : [valor]);
  const esElCodigo = (v) => (v !== null && typeof v === 'object')
    ? patron.test(texto(v))
    : patron.test(String(v)) || lista.some((it) => patron.test(texto(it))
        && typeof it === 'object' && it !== null && leer(() => vm.getValue(it)) === String(v));
  return {
    vue: true, n: lista.length, esta: i >= 0,
    muestra: textos.slice(0, 8).map((t) => t.slice(0, 60)),
    cargando: !!vm.loading, apagada: !!vm.isDisabled, solo_lectura: !!vm.isReadonly,
    escogido: (vm.selectedItems || []).some((it) => patron.test(texto(it)))
      || valores.some(esElCodigo),
  };
}"""


def _lista_vue(celda, codigo: str, escoger: bool = False) -> dict:
    """Lo que trae la lista de Vuetify de la casilla, leído de su componente de Vue."""
    try:
        estado = celda.evaluate(_JS_LISTA_VUE, [codigo, escoger])
    except Exception as e:  # noqa: BLE001  # la casilla se redibujó o la página cambió: cuenta como «sin componente», y lo dice
        return {"vue": False, "razon": f"no se pudo leer la lista ({type(e).__name__})"}
    return estado if isinstance(estado, dict) else {"vue": False, "razon": "la lista no contestó"}


def _como_esta_la_lista(estado: dict) -> str:
    """La lista en pocas palabras: cuántos códigos trae y si está cargando o apagada."""
    if not estado.get("vue"):
        return str(estado.get("razon") or "sin componente de Vue")
    partes = [f"{estado.get('n', 0)} códigos"]
    for clave, dicho in (
        ("cargando", "cargando"),
        ("apagada", "apagada"),
        ("solo_lectura", "solo de lectura"),
    ):
        if estado.get(clave):
            partes.append(dicho)
    return ", ".join(partes)


class _LoQuePideHorus:
    """Las llamadas de Horus a su servidor mientras el robot abre la lista.

    Solo el método, la ruta (sin lo que va después del «?» y sin números largos) y la
    respuesta: dicen si la lista de códigos no llegó porque Horus falló al pedirla."""

    def __init__(self, page):
        self.page = page
        self.vistas: list[str] = []

    def __enter__(self):
        try:
            self.page.on("response", self._anotar)
        except Exception:  # noqa: BLE001  # adorno: sin esto el error solo no dice las llamadas
            pass
        return self

    def __exit__(self, *_):
        try:
            self.page.remove_listener("response", self._anotar)
        except Exception:  # noqa: BLE001  # adorno: la página pudo cerrarse
            pass

    def _anotar(self, respuesta) -> None:
        try:
            if respuesta.request.resource_type not in ("xhr", "fetch"):
                return
            ruta = re.sub(r"\d{5,}", "…", urlsplit(respuesta.url).path)[-70:]
            self.vistas.append(f"{respuesta.request.method} {ruta} → {respuesta.status}")
        except Exception:  # noqa: BLE001  # adorno: una respuesta rara no detiene el robot
            pass


def _escoger_en_la_lista_vue(page, celda, codigo: str) -> tuple[bool, dict, list[str]]:
    """Escoge el código leyendo la lista «Cod. rta1» desde su componente de Vue.

    Hace lo de una persona, en orden, y después de cada paso lee la lista:
    1. abre la lista (si Horus la pide a su servidor al abrirla, ahí la pide) y espera;
    2. si no trae el código, lo escribe (por si Horus busca en su servidor lo escrito);
    3. si tampoco, escribe solo sus números (por si la lista los trae sin «RE»).
    Con el código en la lista, lo escoge como el clic en la opción. No oprime Escape:
    con la lista cerrada, en un cuadro de Vuetify Escape puede cerrar el formulario.
    Devuelve si quedó escogido, lo último que se leyó de la lista y las llamadas de
    Horus a su servidor."""
    from responder_glosas_fomag import _primer_visible

    estado = _lista_vue(celda, codigo)
    if not estado.get("vue"):
        return False, estado, []
    activador = _primer_visible(celda.locator("[role=combobox], .v-input__slot")) or celda
    caja = _primer_visible(celda.locator("input:not([type=hidden]):not([type=checkbox])"))
    numeros = re.sub(r"\D", "", codigo)
    pasos: list[tuple[str, str, float]] = [("abrir", "", ESPERA_DE_LA_LISTA_S)]
    if caja is not None:
        pasos.append(("escribir", codigo, ESPERA_DE_LA_LISTA_S / 2))
        if numeros and numeros != codigo:
            pasos.append(("escribir", numeros, ESPERA_DE_LA_LISTA_S / 2))
    with _LoQuePideHorus(page) as horus:
        for paso, texto, espera in pasos:
            try:
                if paso == "abrir":
                    activador.click(timeout=3000)
                else:
                    caja.fill("")
                    caja.type(texto, delay=40)
            except Exception:  # noqa: BLE001  # adorno: si el clic o lo escrito no entra, igual se lee la lista
                pass
            fin = time.time() + espera
            while True:
                estado = _lista_vue(celda, codigo)
                lista_llena = estado.get("n") and not estado.get("cargando")
                if estado.get("esta") or lista_llena or not estado.get("vue"):
                    break
                if time.time() >= fin:
                    break
                page.wait_for_timeout(400)
            if estado.get("esta") or not estado.get("vue"):
                break
        if estado.get("esta"):
            estado = _lista_vue(celda, codigo, escoger=True)
            # Lo escogido se pone al día en el ciclo siguiente de Vue: se vuelve a leer.
            fin = time.time() + 3
            while not estado.get("escogido") and time.time() < fin:
                page.wait_for_timeout(300)
                estado = _lista_vue(celda, codigo)
        elif caja is not None:
            try:
                caja.fill("")  # que no quede lo escrito en la casilla
            except Exception:  # noqa: BLE001  # adorno: el formulario no se guarda sin el código
                pass
        return bool(estado.get("escogido")), estado, list(horus.vistas)


def _elegir_codigo(page, celda, codigo: str) -> None:
    """El código en «Cod. rta1», y que se vea escogido.

    Con una lista normal (`<select>`) se escoge su opción. Con la de Horus (un
    autocompletar de Vuetify) se lee la lista desde su componente y se escoge ahí
    (`_escoger_en_la_lista_vue`). Si la casilla no trae componente de Vue, se
    escribe el código para que la lista lo traiga y se escoge; si así no sale, se
    usa la del robot de RATIFICADAS, que abre la lista y hace clic. Esa da por
    escogido el código si lo ve en el texto de la casilla, y en una lista normal
    ese texto trae todas las opciones: por eso la normal va aparte, y al final
    siempre se mira lo escogido."""
    from responder_glosas_fomag import _elegir_codigo_en_celda

    if celda is None:
        raise RuntimeError("El renglón no tiene la casilla «Cod. rta1».")
    vistas: list[str] = []
    escogido_en_vue = False
    lista = celda.locator("select")
    if lista.count() > 0:
        opciones = lista.first.locator("option")
        valor = next(
            (
                opciones.nth(i).get_attribute("value")
                for i in range(opciones.count())
                if codigo.upper() in (opciones.nth(i).inner_text() or "").upper()
            ),
            None,
        )
        if valor is None:
            raise RequierePersona(f"La lista «Cod. rta1» de Horus no tiene el código {codigo}.")
        lista.first.select_option(value=valor)
    else:
        escogido_en_vue, estado, llamadas = _escoger_en_la_lista_vue(page, celda, codigo)
        if estado.get("vue"):
            logger.info(
                f"    lista «Cod. rta1» de Horus: {_como_esta_la_lista(estado)}"
                + (f"; quedó {codigo}" if escogido_en_vue else "")
            )
            if not escogido_en_vue and estado.get("esta"):
                raise RuntimeError(
                    f"La lista «Cod. rta1» de Horus trae {codigo}, pero al escogerlo no "
                    f"quedó escogido ({_como_esta_la_lista(estado)})."
                )
            if not escogido_en_vue and estado.get("n"):
                raise RequierePersona(
                    f"La lista «Cod. rta1» de Horus no trae el código {codigo} para este "
                    f"renglón. Muestra: {'; '.join(estado.get('muestra') or [])}."
                )
            if not escogido_en_vue:
                pedidas = "; ".join(llamadas[-8:]) if llamadas else "ninguna"
                raise RuntimeError(
                    f"No pude dejar {codigo} en «Cod. rta1»: Horus no trajo ningún código en "
                    f"esa lista ({_como_esta_la_lista(estado)}). El robot abrió la lista, "
                    f"esperó y escribió el código. Lo que Horus le pidió a su servidor "
                    f"mientras tanto: {pedidas}."
                )
        else:
            escogido, vistas = _escoger_escribiendo(page, celda, codigo)
            if not escogido and not vistas:
                _elegir_codigo_en_celda(page, celda, codigo, nombre="Cod. rta1")
    if escogido_en_vue:
        if codigo.upper() not in _valor_del_desplegable(celda).upper():
            # Lo escogido lo guarda Horus en su componente; la casilla lo pinta aparte.
            logger.info(f"    «Cod. rta1»: la lista dice {codigo} y la casilla todavía no lo pinta")
        return
    if codigo.upper() not in _valor_del_desplegable(celda).upper():
        if any(_CODIGO_RE.search(v) for v in vistas):
            # La lista cargó y no trae el código: qué responder lo decide una persona.
            raise RequierePersona(
                f"La lista «Cod. rta1» de Horus no trae el código {codigo} para este "
                f"renglón. Muestra: {'; '.join(vistas)}."
            )
        if vistas:
            lo_que_ofrece = " La lista de Horus mostró: " + "; ".join(vistas) + "."
        else:
            lo_que_ofrece = " La lista de Horus no mostró ninguna opción."
        raise RuntimeError(f"No pude dejar {codigo} en «Cod. rta1».{lo_que_ofrece}")


def _llenar_renglon(page, form: Formulario, h: RenglonDeHorus, m: dict) -> None:
    """Código, plata y escrito del renglón. Todavía no guarda nada."""
    from responder_glosas_fomag import _celda

    fila = form.filas[h.posicion]
    aceptado, no_acepta = valores_del_renglon(h, m)
    _elegir_codigo(page, _celda(fila, form.idx["cod_rta1"]), m["codigo_respuesta"])
    _poner_pesos(page, _celda(fila, form.idx["acepta"]), aceptado, "Vr. inicial acepta prestador")
    _poner_pesos(
        page, _celda(fila, form.idx["no_acepta"]), no_acepta, "Vr. inicial no acepta prestador"
    )
    _escribir_detalle(page, _celda(fila, form.idx["detalle"]), m["texto"])


# ─── Lo que dice Horus cuando no sale lo esperado ───────────────────────
#
# 27-11-2026, 14:08, el piloto de la HUS0000580849 (trabajo #50): el robot no vio
# «Adjunto cargado», oprimió el ✓, no vio «Respuesta guardada con éxito» y la dejó
# dudosa. No tomó pantallazo ni copió lo que Horus tenía en la pantalla, y nadie pudo
# saber por qué. Ahora, mientras espera un aviso, el robot anota los que sí salen, y
# si falla deja el pantallazo y cómo quedó el renglón.

#: Dónde pone Horus sus avisos y sus cuadros: es Vuetify (los botones son «v-btn»). Van
#: también los de Angular, de cuando se hizo el robot de RATIFICADAS.
_DONDE_AVISA_HORUS = ", ".join(
    (
        ".v-snack__content",
        ".v-alert",
        ".v-dialog--active",
        ".v-messages__message",
        "[role=alert]",
        "[role=alertdialog]",
        "[role=status]",
        ".mat-snack-bar-container",
        ".mat-error",
        ".toast-message",
        ".swal2-popup",
    )
)
#: Un aviso es corto. Lo que pase de esto es un formulario o un cuadro con el escrito.
_LARGO_DE_UN_AVISO = 400
_AVISO_ADJUNTO = "text=/adjunto cargado|cargado con [eé]xito/i"
_AVISO_GUARDADA = "text=/guardad[ao] con [eé]xito/i"
#: Lo que dice Horus cuando el ✓ no guarda (27-11-2026: «Debe diligenciar los datos
#: obligatorios!»). Con eso no se espera más.
_NO_GUARDO = re.compile(r"debe\s|obligatori|error|no\s+se\s+pudo|inv[aá]lid", re.IGNORECASE)
#: Lo que pone Horus en «Guardar» cuando el renglón ya quedó guardado: el botón «Reiniciar
#: glosa», una flecha en círculo (pantallazo de Yesid, 27-11-2026). Oprimirlo borraría la
#: respuesta: el robot nunca lo hace.
_REINICIAR = re.compile(
    r"reiniciar|mdi-(?:refresh|restore|autorenew|reload|history|undo|sync)", re.IGNORECASE
)
#: Lo que se espera cada aviso. Las pruebas las bajan para no esperar.
ESPERA_DEL_ADJUNTO_S = 30
ESPERA_DEL_GUARDADO_S = 15
#: 16-12-2026, HUS0000585876: después del ✓, lo que se espera a que el renglón quede
#: guardado en la pantalla de Horus (el ✓ pasa a «Reiniciar glosa» y se va «Procesando
#: Información») antes de subir el PDF. Las pruebas la bajan.
ESPERA_DEL_RENGLON_S = 30
#: Lo que se espera, después de GUARDAR RESPUESTA, a que se cierre el formulario y salga
#: «Respuesta guardada con éxito.». Las pruebas la bajan.
ESPERA_DE_GUARDAR_RESPUESTA_S = 45
_RE_NO_EXISTE = re.compile(r"no\s+existe", re.IGNORECASE)
_RE_PROCESANDO = re.compile(r"procesando", re.IGNORECASE)
#: El aviso de GUARDAR RESPUESTA («Respuesta guardada con éxito.»). No es el del ✓, que dice
#: «Respuesta a glosa guardada con éxito!».
_RE_RESPUESTA_GUARDADA = re.compile(r"respuesta\s+guardada\s+con\s+[eé]xito", re.IGNORECASE)


def lo_que_dice_horus(page) -> list[str]:
    """Los avisos que Horus tiene a la vista ahora, cada uno en una línea."""
    try:
        textos = page.evaluate(
            r"""([sel, largo]) => {
                const vistos = [];
                for (const el of document.querySelectorAll(sel)) {
                    const r = el.getBoundingClientRect();
                    const st = getComputedStyle(el);
                    if (!r.width || !r.height || st.visibility === 'hidden') continue;
                    const t = (el.innerText || '').replace(/\s+/g, ' ').trim();
                    if (t && t.length <= largo && !vistos.includes(t)) vistos.push(t);
                }
                return vistos;
            }""",
            [_DONDE_AVISA_HORUS, _LARGO_DE_UN_AVISO],
        )
    except Exception:  # noqa: BLE001 — sin la página no hay avisos que leer
        return []
    return [str(t) for t in (textos or []) if str(t).strip()]


def _esperar_aviso(
    page,
    aviso: str,
    segundos: float,
    ya_estaban: tuple[str, ...] = (),
    para_si: Optional["re.Pattern[str]"] = None,
) -> tuple[bool, list[str]]:
    """Espera el aviso, y anota los demás que salgan mientras tanto (duran poco).

    Los que `ya_estaban` antes del clic no cuentan: el «Adjunto cargado» puede seguir a
    la vista cuando se oprime el ✓, y no es lo que contestó el ✓. Si sale uno que dice
    `para_si` (Horus dijo que no), deja de esperar."""
    from responder_glosas_fomag import _primer_visible

    vistos: list[str] = []
    fin = time.time() + segundos
    while True:
        if _primer_visible(page.locator(aviso)) is not None:
            return True, vistos
        for t in lo_que_dice_horus(page):
            if t not in vistos and t not in ya_estaban:
                vistos.append(t)
        if para_si is not None and any(para_si.search(t) for t in vistos):
            return False, vistos
        if time.time() >= fin:
            return False, vistos
        page.wait_for_timeout(250)


def lo_que_dijo(avisos: list[str]) -> str:
    """«Horus decía: «…».», o que no mostró nada, para el mensaje de una línea."""
    if not avisos:
        return "Horus no mostró ningún aviso."
    return "Horus decía: «" + " · ".join(a[:160] for a in avisos[:4]) + "»."


#: Lo que dice Horus cuando NO recibe el PDF. El 27-11-2026, antes del ✓: «Aun no existe
#: una respuesta!». «Procesando Información» no cuenta: es la espera.
_NO_RECIBIO_EL_PDF = re.compile(
    r"no\s+existe|error|no\s+se\s+pudo|debe\s|inv[aá]lid|no\s+permitid|rechaz", re.IGNORECASE
)
#: Lo que sale de subir el PDF (`_subir_el_pdf`).
CARGADO = "cargado"
NO_LO_RECIBIO = "Horus no lo recibió"
SIN_AVISO = "sin aviso de Horus"


def _subir_el_pdf(page, celda, pdf: Path) -> tuple[str, list[str]]:
    """El PDF en «Archivo» del renglón. Solo en SU celda: nunca en la de otro.

    Devuelve qué pasó (CARGADO, NO_LO_RECIBIO o SIN_AVISO) y lo que dijo Horus. El que
    llama decide si sigue."""
    from responder_glosas_fomag import _primer_visible

    if celda is None:
        raise RuntimeError("El renglón no tiene la casilla «Archivo».")
    antes = tuple(lo_que_dice_horus(page))
    entrada = celda.locator("input[type=file]")
    if entrada.count() > 0:
        entrada.first.set_input_files(str(pdf), timeout=20000)
    else:
        icono = _primer_visible(celda.locator("button, a, i, mat-icon, svg, img")) or celda
        with page.expect_file_chooser(timeout=9000) as elegir:
            icono.click()
        elegir.value.set_files(str(pdf), timeout=20000)
    cargado, avisos = _esperar_aviso(
        page, _AVISO_ADJUNTO, ESPERA_DEL_ADJUNTO_S, antes, para_si=_NO_RECIBIO_EL_PDF
    )
    if cargado:
        return CARGADO, avisos
    if any(_NO_RECIBIO_EL_PDF.search(a) for a in avisos):
        return NO_LO_RECIBIO, avisos
    try:
        casilla = " ".join((celda.inner_text() or "").split())[:120]
    except Exception:  # noqa: BLE001
        casilla = ""
    logger.warning(
        f"    no vi el aviso «Adjunto cargado». {lo_que_dijo(avisos)}"
        + (f" La casilla «Archivo» dice: «{casilla}»." if casilla else "")
    )
    return SIN_AVISO, avisos


def _renglon_guardado(fila, idx_guardar: int) -> bool:
    """¿El renglón ya está guardado en Horus? Guardado, el ✓ pasa a ser «Reiniciar glosa»
    (una flecha en círculo): pantallazos de Yesid del 27-11 y del 16-12-2026."""
    from responder_glosas_fomag import _celda

    celda = _celda(fila, idx_guardar)
    if celda is None:
        return False
    try:
        html = str(celda.evaluate("(c) => c.outerHTML") or "")
    except Exception:  # noqa: BLE001  # la celda se redibujó: se vuelve a mirar en la siguiente vuelta
        return False
    return bool(_REINICIAR.search(html)) and "check" not in html.lower()


def _esperar_que_quede_guardado(page, fila, idx_guardar: int) -> None:
    """Después del ✓, que Horus termine de guardar el renglón antes de subir el PDF.

    16-12-2026, HUS0000585876: Horus dijo «Respuesta a glosa guardada con exito!», y el
    robot subió el PDF enseguida, mientras Horus todavía decía «Procesando Información».
    Horus contestó «Aun no existe una respuesta!». El renglón sí quedó guardado (el ✓
    pasó a «Reiniciar glosa»), pero sin el PDF. Ahora se espera a que salga «Reiniciar
    glosa» y se vaya «Procesando», y un segundo más."""
    fin = time.time() + ESPERA_DEL_RENGLON_S
    while True:
        procesando = any(_RE_PROCESANDO.search(t) for t in lo_que_dice_horus(page))
        if _renglon_guardado(fila, idx_guardar) and not procesando:
            page.wait_for_timeout(1000)
            return
        if time.time() >= fin:
            raise RuntimeError(
                "Horus dijo que guardó el renglón, pero el ✓ no pasó a «Reiniciar glosa» en "
                f"{ESPERA_DEL_RENGLON_S} segundos: no se subió el PDF ni se oprimió GUARDAR "
                "RESPUESTA."
            )
        page.wait_for_timeout(400)


def _sin_tildes_ni_espacios(texto: Any) -> str:
    return " ".join(_sin_tildes(str(texto or "")).upper().split())


_RE_CODIGO_DE_RESPUESTA = re.compile(r"\bRE\d{4}\b", re.IGNORECASE)


def _codigos_de_respuesta(texto: Any) -> set[str]:
    """Los códigos de respuesta (RE9901, RE9602…) que trae un texto."""
    return {c.upper() for c in _RE_CODIGO_DE_RESPUESTA.findall(str(texto or ""))}


def el_escrito_dice_el_codigo(texto: Any, codigo: str) -> bool:
    """¿El cuadro del escrito dice «CÓDIGO RESPUESTA: <codigo>»? Se lee solo esa celda del
    cuadro, nunca las frases del argumento (como `codigo_de_respuesta.del_cuadro_del_escrito`)."""
    patron = r"\bCODIGO (?:DE )?RESPUESTA ?:? ?" + re.escape(str(codigo or "").upper()) + r"\b"
    return bool(codigo) and re.search(patron, _sin_tildes_ni_espacios(texto)) is not None


def mismo_escrito_guardado(leido: Any, esperado: Any) -> bool:
    """El escrito que muestra el renglón guardado es el del motor.

    Horus lo muestra en la celda sin los saltos de línea, y a veces en mayúsculas: se
    compara sin tildes, sin mayúsculas y con los espacios juntos. Si Horus lo corta, vale
    el comienzo, siempre que tenga 200 letras o más."""
    a = _sin_tildes_ni_espacios(leido).rstrip(".… ")
    b = _sin_tildes_ni_espacios(esperado)
    if not a:
        return False
    return a == b.rstrip(".… ") or (len(a) >= 200 and b.startswith(a))


def _pesos_de_la_casilla(celda) -> Optional[int]:
    """La plata que muestra la casilla: la de su campo, o su texto si no tiene campo."""
    if celda is None:
        return None
    try:
        campo = celda.locator("input")
        if campo.count() > 0:
            del_campo = pesos(campo.first.input_value())
            if del_campo is not None:
                return del_campo
        return pesos(celda.inner_text())
    except Exception:  # noqa: BLE001  # sin leerla, no se da por buena: quien llama lo dice
        return None


#: El escrito que muestra la casilla del renglón guardado. Se mira su texto sin el lápiz ni
#: otros botones o íconos, lo que tenga un campo (si Horus lo muestra en un cuadro de
#: texto apagado) y el letrero que sale al pasar el ratón (si lo muestra cortado).
_JS_ESCRITO_DE_LA_CASILLA = r"""(c) => {
  const k = c.cloneNode(true);
  k.querySelectorAll('button, i, svg, mat-icon, .v-icon, textarea, input, script, style')
    .forEach((e) => e.remove());
  const vistos = [k.textContent || ''];
  for (const e of c.querySelectorAll('textarea, input')) {
    if (e.type !== 'hidden' && e.type !== 'file' && e.value) vistos.push(e.value);
  }
  for (const e of [c, ...c.querySelectorAll('[title]')]) {
    const t = e.getAttribute && e.getAttribute('title');
    if (t) vistos.push(t);
  }
  return vistos;
}"""


def _ya_guardado_con_lo_del_motor(page, form: Formulario, h: RenglonDeHorus, m: dict) -> bool:
    """¿El renglón ya está guardado en Horus con la respuesta del motor?

    16-12-2026, HUS0000585876: el ✓ guardó el renglón y el PDF no entró. Al volver a
    mandarla, el robot paraba al ver «Reiniciar glosa». Ahora, si lo guardado es lo del
    motor (el código, la plata y el escrito), sigue desde ahí: el PDF y GUARDAR
    RESPUESTA. Si es otra cosa, para sin tocar nada: no escribe encima ni reinicia."""
    from responder_glosas_fomag import _celda

    fila = form.filas[h.posicion]
    if not _renglon_guardado(fila, form.idx["guardar"]):
        return False
    aceptado, no_acepta = valores_del_renglon(h, m)
    codigo = str(m["codigo_respuesta"])
    distinto: list[str] = []
    celda_codigo = _celda(fila, form.idx["cod_rta1"])
    leido = _valor_del_desplegable(celda_codigo)
    codigos = _codigos_de_respuesta(leido)
    sin_leer_el_codigo = False
    if codigo.upper() in codigos or _lista_vue(celda_codigo, codigo).get("escogido"):
        pass
    elif codigos:
        distinto.append(f"el código es {', '.join(sorted(codigos))} y no {codigo}")
    else:
        # 16-12-2026: en el pantallazo de Yesid (4:01 p. m.), la casilla «Cod. rta1» del
        # renglón guardado casi no se ve. Si no deja leer ningún código, se decide abajo.
        sin_leer_el_codigo = True
    for clave, valor, nombre in (
        ("acepta", aceptado, "lo aceptado"),
        ("no_acepta", no_acepta, "lo no aceptado"),
    ):
        if (_pesos_de_la_casilla(_celda(fila, form.idx[clave])) or 0) != valor:
            distinto.append(f"{nombre} no es {a_texto(valor)}")
    celda_detalle = _celda(fila, form.idx["detalle"])
    try:
        vistos = (
            celda_detalle.evaluate(_JS_ESCRITO_DE_LA_CASILLA) if celda_detalle is not None else []
        )
    except Exception:  # noqa: BLE001  # sin leerlo, no se da por bueno
        vistos = []
    if not any(mismo_escrito_guardado(v, m["texto"]) for v in (vistos or [])):
        distinto.append("el escrito no es el del motor")
    if sin_leer_el_codigo:
        # Horus no guarda un renglón sin «Cod. rta1», y el robot solo oprime el ✓ con el
        # código del motor escogido. Si lo guardado es el escrito del motor, con su plata, y
        # el cuadro del escrito dice el código, ese renglón lo guardó el robot con ese código.
        if not distinto and el_escrito_dice_el_codigo(m["texto"], codigo):
            logger.warning(
                f"    no pude leer el código de «Cod. rta1» del renglón {_que(h)} (la casilla "
                f"dice «{leido or 'nada'}»). Lo guardado es el escrito del motor, con su plata, "
                f"y el escrito dice CÓDIGO RESPUESTA: {codigo}."
            )
        else:
            distinto.append(f"no pude leer el código de «Cod. rta1» (dice «{leido or 'nada'}»)")
    if distinto:
        raise RequierePersona(
            f"El renglón {_que(h)} ya está guardado en Horus con otra respuesta "
            f"({'; '.join(distinto)}). El robot no escribe encima ni lo reinicia: mírelo "
            "en Horus."
        )
    return True


def _subir_el_pdf_del_renglon(page, form: Formulario, h: RenglonDeHorus, pdf: Path):
    """El PDF del renglón ya guardado, una sola vez.

    17-12-2026, HUS0000585876 (trabajo #73): con el renglón guardado, Horus contestó «Aun no
    existe una respuesta!» al PDF. El robot siguió con GUARDAR RESPUESTA, y la respuesta
    quedó en Horus con ese PDF (lo miró Yesid: «el pdf es el mismo que enviamos del
    motor»). Con el renglón guardado, ese aviso no quiere decir que el PDF no entró, y
    subirlo otra vez lo podría dejar dos veces. Antes (16-12, #1543) se reintentaba, pero
    con el mismo archivo, y el navegador no lo contaba como un cambio: no hacía nada."""
    from responder_glosas_fomag import _celda

    return _subir_el_pdf(page, _celda(form.filas[h.posicion], form.idx["archivo"]), pdf)


def _sigue_en_pendientes(page, forma: str) -> bool:
    """¿La factura sigue en PENDIENTES? Contestada con GUARDAR RESPUESTA, Horus la saca de
    ahí (lo vio Yesid el 27-11-2026, cuando la radicó con la grabadora abierta)."""
    from responder_glosas_fomag import filtrar_por_factura

    _a_la_grilla(page)
    if not filtrar_por_factura(page, forma, timeout_s=ESPERA_GRILLA_S):
        return False
    return (
        _fila_de_la_grilla(page, forma) is not None
        or _boton_de_la_fila_exacta(page, forma) is not None
    )


def _guardar_el_renglon(page, fila, idx_guardar: int) -> None:
    """El ✓ del renglón. Tiene que salir «Respuesta guardada con éxito»."""
    from responder_glosas_fomag import _celda, _primer_visible

    # Que no quede el aviso del renglón anterior y se confunda con el de este.
    fin = time.time() + 10
    while time.time() < fin and _primer_visible(page.locator(_AVISO_GUARDADA)) is not None:
        page.wait_for_timeout(300)
    celda = _celda(fila, idx_guardar)
    if celda is None:
        raise RuntimeError("No encontré el ✓ de Guardar del renglón.")
    if _renglon_guardado(fila, idx_guardar):
        raise RequierePersona(
            "El renglón ya está guardado en Horus: en vez del ✓ está «Reiniciar glosa», y el "
            "robot no lo oprime nunca. Mírela en Horus."
        )
    boton = _primer_visible(celda.locator("[class*=check i]")) or _primer_visible(
        celda.locator("button, mat-icon, i, svg, a")
    )
    if boton is None:
        raise RuntimeError("No encontré el ✓ de Guardar del renglón.")
    antes = tuple(lo_que_dice_horus(page))
    boton.click()
    guardada, avisos = _esperar_aviso(
        page, _AVISO_GUARDADA, ESPERA_DEL_GUARDADO_S, antes, para_si=_NO_GUARDO
    )
    if not guardada:
        raise RuntimeError(
            "Horus no dijo «Respuesta guardada con éxito» después del ✓. " + lo_que_dijo(avisos)
        )
    page.wait_for_timeout(500)


def como_quedo_el_renglon(form: "Formulario", h: "RenglonDeHorus") -> str:
    """Lo que muestra el renglón ahora: el código, y si el ✓ y «Archivo» se apagaron.

    En RATIFICADAS, un renglón guardado queda bloqueado y su «Archivo» se apaga
    (`responder_glosas_fomag`): es la pista de si el ✓ guardó."""
    from responder_glosas_fomag import _celda

    fila = form.filas[h.posicion]

    def _apagado(clave: str) -> str:
        celda = _celda(fila, form.idx.get(clave, -1))
        if celda is None:
            return "no se ve"
        try:
            b = celda.locator("button, input").first
            if b.count() == 0:
                return "no se ve"
            return "apagado" if b.is_disabled() else "activo"
        except Exception:  # noqa: BLE001
            return "no se ve"

    codigo = _valor_del_desplegable(_celda(fila, form.idx["cod_rta1"]))[:40]
    return (
        f"Cod. rta1 «{codigo or 'vacío'}» · el ✓ {_apagado('guardar')} · "
        f"«Archivo» {_apagado('archivo')}"
    )


def _guardar_la_respuesta(page) -> None:
    """GUARDAR RESPUESTA: que el formulario se cierre y que Horus diga «Respuesta guardada
    con éxito.».

    16-12-2026: antes bastaba con que el formulario se cerrara. Ahora también tiene que
    salir el aviso, nuevo (no uno que ya estuviera), y quien llama mira después que la
    factura haya salido de PENDIENTES."""
    from responder_glosas_fomag import _primer_visible

    sel = "button:has-text('GUARDAR RESPUESTA'), button:has-text('Guardar Respuesta')"
    boton = _primer_visible(page.locator(sel))
    if boton is None:
        raise RuntimeError("No encontré el botón GUARDAR RESPUESTA.")
    antes = tuple(lo_que_dice_horus(page))
    boton.click()
    vistos: list[str] = []
    cerrado = False
    fin = time.time() + ESPERA_DE_GUARDAR_RESPUESTA_S
    while time.time() < fin:
        for t in lo_que_dice_horus(page):
            if t not in vistos and t not in antes:
                vistos.append(t)
        cerrado = _primer_visible(page.locator(sel)) is None
        if cerrado and any(_RE_RESPUESTA_GUARDADA.search(t) for t in vistos):
            return
        page.wait_for_timeout(250)
    if not cerrado:
        raise RuntimeError(
            "Oprimí GUARDAR RESPUESTA y el formulario no se cerró. " + lo_que_dijo(vistos)
        )
    raise RuntimeError(
        "Oprimí GUARDAR RESPUESTA y el formulario se cerró, pero Horus no dijo «Respuesta "
        "guardada con éxito.». " + lo_que_dijo(vistos)
    )


def _pantallazo(page, carpeta: Path, nombre: str) -> Optional[Path]:
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / f"{nombre}_{time.strftime('%Y%m%d_%H%M%S')}.png"
    try:
        page.screenshot(path=str(ruta), full_page=True)
        logger.info(f"  📸 {ruta}")
        return ruta
    except Exception as e:  # noqa: BLE001
        logger.warning(f"  no pude tomar el pantallazo: {e}")
        return None


def _bajar_el_pdf(cola: ColaMotor, glosa_id: int, factura: str, carpeta: Path) -> Path:
    """El PDF radicable del motor, con el nombre de la factura (HUS0000580849.pdf).
    Desde el 03-12-2026 vive en `radicador_comun`, porque también lo sube SIMED."""
    from radicador_comun import bajar_pdf_radicable

    return bajar_pdf_radicable(cola, glosa_id, factura, carpeta)


def _la_cola() -> ColaMotor:
    token = os.environ.get("AGENTE_LOTES_TOKEN", "").strip()
    return ColaMotor(radicar.motor, token, portal=PORTAL, equipo=socket.gethostname())


# ─── Radicar una glosa (desde la cola) ──────────────────────────────────


def radicar(page, fila: dict, avisar: Callable[[], None]) -> tuple[str, str]:
    """Escribe y guarda la respuesta de UNA glosa en Horus. Devuelve (radicado, pantallazo).

    Todo lo que puede fallar por los datos pasa antes de `avisar()`. Desde ahí,
    un fallo deja la glosa dudosa, y la mira una persona."""
    factura = str(fila.get("factura") or "")
    renglones = fila.get("renglones")
    if not renglones:
        raise RequierePersona(
            "El motor no mandó los renglones de esta glosa: hay que poner el motor al día."
        )
    evidencias = Path(radicar.evidencias)
    cola = _la_cola()
    try:
        pdf = _bajar_el_pdf(cola, int(fila["glosa_id"]), factura, evidencias)
    finally:
        cola.cerrar()

    _a_la_grilla(page)
    en_horus = _buscar_factura(page, factura)
    _abrir_formulario(page, en_horus["forma"])
    form = _leer_formulario(page)
    pares = emparejar(form.renglones, renglones)
    logger.info(f"  {len(pares)} renglón(es) de Horus, todos con su respuesta en el motor.")

    try:
        for n, (h, m) in enumerate(pares, start=1):
            fila_de_horus = form.filas[h.posicion]
            venia_guardado = _ya_guardado_con_lo_del_motor(page, form, h, m)
            if venia_guardado:
                # 16-12-2026, HUS0000585876: el ✓ ya lo guardó una corrida anterior, y le
                # faltó el PDF. Se sigue desde ahí, sin reiniciar ni escribir encima.
                logger.info(
                    f"    el renglón {_que(h)} ya está guardado en Horus con la respuesta del "
                    "motor: sigo con el PDF."
                )
                avisar()  # ← lo siguiente ya guarda en Horus
            else:
                _llenar_renglon(page, form, h, m)
                avisar()  # ← lo siguiente ya guarda en Horus
                try:
                    _guardar_el_renglon(page, fila_de_horus, form.idx["guardar"])
                    _esperar_que_quede_guardado(page, fila_de_horus, form.idx["guardar"])
                except Exception:
                    logger.warning(f"    después del ✓: {como_quedo_el_renglon(form, h)}")
                    raise
            # 27-11-2026, la HUS0000580849. En el piloto (trabajo #51, 14:59) el robot subía
            # el PDF antes del ✓, como en RATIFICADAS: Horus contestó «Aun no existe una
            # respuesta!», volvió a pintar el renglón y se perdió lo escrito. Después Yesid
            # la radicó con la grabadora abierta («que mire como lo hago yo paso a paso»), y
            # lo que funcionó fue: el ✓ («Respuesta a glosa guardada con éxito!»), el PDF
            # («Adjunto cargado con éxito!») y GUARDAR RESPUESTA. En PENDIENTES la respuesta
            # nace con el ✓; en RATIFICADAS ya existe, y allá el PDF va antes.
            subido, dijo = _subir_el_pdf_del_renglon(page, form, h, pdf)
            aun_no_existe = any(_RE_NO_EXISTE.search(a) for a in dijo)
            if subido == NO_LO_RECIBIO and aun_no_existe:
                # El renglón ya está guardado (lo espera `_esperar_que_quede_guardado`, o
                # venía guardado): el 17-12-2026 este aviso salió y la respuesta quedó con
                # su PDF (`_subir_el_pdf_del_renglon`).
                logger.warning(
                    f"    Horus dijo «Aun no existe una respuesta!» al subir el PDF del renglón "
                    f"{_que(h)}{', que ya venía guardado' if venia_guardado else ''}. Con la "
                    "HUS0000585876 (17-12-2026) dijo lo mismo y la respuesta quedó con su PDF: "
                    "sigo."
                )
                _pantallazo(page, evidencias, f"FOMAG_{corta(factura)}_aun_no_existe")
            elif subido == NO_LO_RECIBIO:
                raise RuntimeError(
                    "Horus no recibió el PDF del renglón después del ✓, y no se oprimió "
                    f"GUARDAR RESPUESTA. {lo_que_dijo(dijo)}"
                )
            elif subido == SIN_AVISO:
                _pantallazo(page, evidencias, f"FOMAG_{corta(factura)}_sin_adjunto")
            logger.info(
                f"    renglón {n}/{len(pares)} guardado ({_que(h)}, {m['codigo_respuesta']})"
            )

        prueba = _pantallazo(page, evidencias, f"FOMAG_{corta(factura)}")
        _guardar_la_respuesta(page)
        # 16-12-2026: solo queda radicada si Horus la sacó de PENDIENTES.
        if _sigue_en_pendientes(page, en_horus["forma"]):
            raise RuntimeError(
                "Oprimí GUARDAR RESPUESTA y Horus dijo «Respuesta guardada con éxito.», pero "
                f"la factura {en_horus['forma']} sigue en PENDIENTES."
            )
    except (RequierePersona, SesionNoDisponible):
        _pantallazo(page, evidencias, f"FOMAG_{corta(factura)}_fallo")
        raise
    except Exception as e:
        # 27-11-2026, el piloto: la dudosa quedó sin pantallazo. Lo que vea la persona
        # que la revise tiene que estar en la carpeta, y la ruta en el motivo.
        foto = _pantallazo(page, evidencias, f"FOMAG_{corta(factura)}_fallo")
        raise RuntimeError(en_una_linea(e) + (f" Pantallazo: {foto}" if foto else "")) from e
    page.wait_for_timeout(1500)
    _pantallazo(page, evidencias, f"FOMAG_{corta(factura)}_despues")
    return radicado_de(en_horus.get("radicado"), factura), str(prueba or "")


def en_una_linea(error: BaseException) -> str:
    """El error en un renglón, sin el registro de Playwright: el agente y la ventana
    muestran el último renglón, y el motor lo guarda como el motivo."""
    primera = next((r.strip() for r in str(error).splitlines() if r.strip()), "")
    if isinstance(error, RuntimeError) and primera:
        return primera[:600]
    return (f"{type(error).__name__}: {primera}" if primera else type(error).__name__)[:600]


radicar.evidencias = "data/evidencias_radicacion"
radicar.motor = os.environ.get("MOTOR_URL", "http://127.0.0.1:8080")


# ─── El ensayo: llena y NO guarda ───────────────────────────────────────


def ensayar(page, datos: dict, evidencias: Path, pdf: Optional[Path]) -> int:
    """Llena el formulario de la factura como lo haría el robot y sale SIN guardar.

    Después vuelve a abrir el formulario para comprobar que Horus no guardó nada
    sin el ✓: si guardara, el aviso de «antes de pulsar» iría en otro sitio."""
    factura = str(datos.get("factura") or "")
    _a_la_grilla(page)
    en_horus = _buscar_factura(page, factura)
    _abrir_formulario(page, en_horus["forma"])
    form = _leer_formulario(page)
    pares = emparejar(form.renglones, datos.get("renglones") or [])
    lo_que_va: list[str] = [
        f"ENSAYO del robot de FOMAG · factura {factura} · {time.strftime('%d-%m-%Y %H:%M')}",
        "Esto es lo que el robot escribiría en Horus. No se guardó nada.",
        "",
    ]
    ya_guardados: set[int] = set()
    for n, (h, m) in enumerate(pares, start=1):
        aceptado, no_acepta = valores_del_renglon(h, m)
        renglon = (
            f"{_que(h)} → {m['codigo_respuesta']} · acepta {a_texto(aceptado)} · no acepta "
            f"{a_texto(no_acepta)}"
        )
        if _ya_guardado_con_lo_del_motor(page, form, h, m):
            # 16-12-2026: guardado por una corrida anterior, con lo del motor.
            ya_guardados.add(h.posicion)
            logger.info(
                f"  · {renglon} · ya está guardado en Horus con la respuesta del motor: el "
                "robot subirá el PDF y oprimirá GUARDAR RESPUESTA."
            )
            lo_que_va += [f"── Renglón {n} (ya guardado en Horus): {renglon}", m["texto"], ""]
            continue
        _llenar_renglon(page, form, h, m)
        logger.info(f"  · {renglon} · escrito de {len(m['texto'])} letras")
        lo_que_va += [f"── Renglón {n}: {renglon}", m["texto"], ""]
    lleno = _pantallazo(page, evidencias, f"ENSAYO_FOMAG_{corta(factura)}")
    textos = evidencias / f"ENSAYO_FOMAG_{corta(factura)}_lo_que_va.txt"
    textos.write_text("\n".join(lo_que_va), encoding="utf-8")

    # Salir sin guardar y mirar que nada quedó.
    _a_la_grilla(page)
    _buscar_factura(page, factura)
    _abrir_formulario(page, en_horus["forma"])
    despues = _leer_formulario(page)
    # Los que ya estaban guardados antes del ensayo no cuentan: el ensayo no los tocó.
    quedo = [h for h in despues.renglones if h.contestado and h.posicion not in ya_guardados]
    _pantallazo(page, evidencias, f"ENSAYO_FOMAG_{corta(factura)}_al_volver")
    _a_la_grilla(page)

    logger.info("\n── ENSAYO TERMINADO (no se guardó nada) ──")
    logger.info(f"  Factura {factura} · cuenta {en_horus.get('radicado') or '?'} en Horus")
    if lleno:
        logger.info(f"  Así quedaría: {lleno}")
    logger.info(f"  Lo que va en cada renglón, con el escrito entero: {textos}")
    if pdf:
        logger.info(f"  El PDF que se subiría: {pdf}")
    if quedo:
        logger.warning(
            f"  ⚠ OJO: al volver, Horus muestra {len(quedo)} renglón(es) con código sin haber "
            "oprimido el ✓. Avísele a Claude antes del piloto."
        )
        return 1
    if ya_guardados:
        # 17-12-2026, el ensayo de la HUS0000585876 (trabajo #72) decía «Horus no tenía nada
        # guardado», y el renglón venía guardado del día anterior.
        logger.info(
            f"  Al volver a abrirla, el ensayo no había guardado nada: los {len(ya_guardados)} "
            "renglón(es) que ya estaban guardados siguen como estaban. Listo para el piloto."
        )
        return 0
    logger.info("  Al volver a abrirla, Horus no tenía nada guardado. Listo para el piloto.")
    return 0


def correr_el_ensayo(args) -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    token = os.environ.get("AGENTE_LOTES_TOKEN", "").strip()
    if not token:
        sys.stderr.write(
            "\n  [!] Falta AGENTE_LOTES_TOKEN: es la llave con la que este bot\n"
            "      habla con el motor. Es la MISMA del .env del servidor.\n\n"
        )
        return 2
    evidencias = Path(args.evidencias)
    cola = ColaMotor(args.motor, token, portal=PORTAL, equipo=socket.gethostname())
    try:
        datos = cola.ensayo(args.factura)
        if datos is None:
            logger.error(f"El motor no tiene una glosa de FOMAG con la factura {args.factura}.")
            return 1
        if datos.get("motivo"):
            logger.warning(f"  ⚠ Hoy el motor no la mandaría a radicar: {datos['motivo']}")
        pdf = _bajar_el_pdf(
            cola, int(datos["glosa_id"]), str(datos.get("factura") or ""), evidencias
        )
    finally:
        cola.cerrar()

    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        try:
            page, cerrar = abrir_sesion(pw, args)
        except SesionNoDisponible as e:
            sys.stderr.write(f"\n  [!] {e}\n\n")
            return 3
        try:
            return ensayar(page, datos, evidencias, pdf)
        except RequierePersona as e:
            logger.warning(f"\n  ✋ El robot no la radicaría solo: {e}")
            return 1
        except Exception as e:  # noqa: BLE001 — el último renglón es lo que ve la ventana
            # 27-11-2026, 13:15: el ensayo se cayó con el traceback de Playwright, y la
            # ventana de «Marcar radicada» mostró su último renglón («- waiting 500ms»). El
            # agente toma ese renglón como el error: tiene que decir qué pasó.
            foto = _pantallazo(
                page, evidencias, f"ENSAYO_FOMAG_{corta(datos.get('factura'))}_fallo"
            )
            logger.warning(f"\n  ✋ {lo_que_fallo_en_el_ensayo(e, foto)}")
            return 1
        finally:
            cerrar()


def lo_que_fallo_en_el_ensayo(error: BaseException, foto: Optional[Path] = None) -> str:
    """Una sola línea para la ventana: qué falló, sin el registro de Playwright, y que
    Horus no guardó nada (el ensayo nunca oprime el ✓ ni GUARDAR RESPUESTA)."""
    primera = next((r.strip() for r in str(error).splitlines() if r.strip()), "")
    detalle = f"{type(error).__name__}: {primera}" if primera else type(error).__name__
    return (
        f"El ensayo no terminó ({detalle[:240]}). Horus no guardó nada: el ensayo nunca "
        "oprime el ✓ ni GUARDAR RESPUESTA." + (f" Pantallazo: {foto}" if foto else "")
    )


def main(argv=None) -> int:
    p = parser_comun("Radicador de FOMAG en Horus (piloto de 1)", "data/evidencias_radicacion")
    p.add_argument(
        "--ensayo",
        action="store_true",
        help="Llena el formulario de UNA factura SIN guardar, toma el pantallazo y sale.",
    )
    p.add_argument("--factura", default="", help="La factura del ensayo (ej. HUS0000580849).")
    p.add_argument(
        "--perfil",
        default=str(PERFIL_POR_DEFECTO),
        help="Carpeta del perfil del navegador (guarda la sesión de Horus).",
    )
    p.add_argument(
        "--espera-captcha",
        type=int,
        default=ESPERA_CAPTCHA_S,
        help="Segundos que se espera a que una persona marque «No soy un robot».",
    )
    args = p.parse_args(argv)
    radicar.evidencias = args.evidencias
    radicar.motor = args.motor
    if args.ensayo:
        if not args.factura.strip():
            sys.stderr.write("\n  [!] El ensayo necesita la factura: --factura HUS0000580849\n\n")
            return 2
        return correr_el_ensayo(args)
    return correr(PORTAL, args, abrir_sesion, radicar, avisa_el_bot=True)


if __name__ == "__main__":
    raise SystemExit(main())
