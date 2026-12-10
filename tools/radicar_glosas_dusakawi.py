"""Radicador de DUSAKAWI EPS-I, en su plataforma SIE (09-12-2026, G-63).

Yesid, 09-12-2026, con la HUS0000566059 de la Asociación de Cabildos Indígenas del Cesar y
Guajira (DUSAKAWI EPS-I): «no, la idea es que se radique todo desde el motor como ya se
habia quedado claro en la bitacora». DUSAKAWI no tenía robot: la ventana de «Marcar
radicada» mandaba a subir la respuesta en su plataforma, y eso es lo que G-63 no deja.

Lo que hace sale de la grabación que hizo Yesid ese día en SIE (`playwright codegen`) y de
lo que dijo con ella: «la idea es ir colocando la observacion en todos los campos luego
darle enviar».

  1. Entra por la entrada de prestadores de SIE (`loginIps.xhtml`) con el NIT del hospital
     y el usuario y la clave guardados en el PC (DUSAKAWI_USER y DUSAKAWI_PASSWORD; el NIT
     es DUSAKAWI_NIT, o el del hospital si no se guardó otro). **El motor nunca los ve.**
     Siempre con la clave: `homeIps.xhtml` abre «Respuesta Glosa 1» sin pedirla y sin
     sesión, y ahí no sale ninguna factura (09-12-2026).
  2. «Respuesta Glosa 1» → «Limpiar» → la factura sin los ceros (HUS0000566059 →
     HUS566059) → «Buscar» → «Haga [clic] para editar». Si no sale, la busca otra vez con
     «Respondida = Sí». Antes de escribir mira la columna «Envio Respuesta» de la
     búsqueda: si ya tiene fecha, la respuesta ya salió y para.
  3. En cada renglón escoge la respuesta y escribe la observación: el escrito del motor,
     en un solo renglón. Hoy sabe una sola respuesta, la de la extemporánea, que fue la
     que escogió Yesid: RE9502 → «Glosa 996 (GI = 0)». Si el motor trae otro código,
     plata aceptada, escritos distintos por renglón o un número de renglones que no es el
     de SIE, no la radica: queda para una persona, con el motivo. Nada de eso se adivina.
  4. Avisa al motor y, en «Soportes Adicionales», sube el PDF radicable («Importar») con
     el tipo «Detalles de cargos», como en la grabación.
  5. Vuelve a «Cuentas Médica», revisa que cada observación siga escrita, oprime
     «Enviar» y toma el pantallazo. Lo que dice si quedó es la fecha de «Envio
     Respuesta» en la búsqueda (10-12-2026: «2026/12/10 00:00»). Si no la trae, la glosa
     queda dudosa y la mira una persona: «Sí quedó» o «No quedó» en la misma ventana.

EL PILOTO ES OBLIGATORIO. Primero el ensayo, que llena el primer renglón, no sube el PDF y
no oprime «Enviar»; después una factura:

    py tools/radicar_glosas_dusakawi.py --ensayo --factura HUS0000566059
    py tools/radicar_glosas_dusakawi.py                      (piloto de 1)

Los nombres de los campos (`j_idt…`) son los de la grabación. JSF los numera por su
lugar en la página: si SIE cambia la pantalla, cambian, y el ensayo lo dice antes de
radicar nada.
"""

from __future__ import annotations

import logging
import os
import re
import socket
import sys
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional

_AQUI = Path(__file__).resolve().parent
if str(_AQUI) not in sys.path:
    sys.path.insert(0, str(_AQUI))

from _dinero import a_numero  # noqa: E402  (el lector único de pesos)
from radicador_comun import (  # noqa: E402
    ColaMotor,
    RequierePersona,
    SesionNoDisponible,
    bajar_pdf_radicable,
    correr,
    parser_comun,
    variable_de_windows,
)

PORTAL = "DUSAKAWI"
#: La entrada de prestadores de SIE: NIT, usuario y clave (pantallazos de Yesid del
#: 09-12-2026, 3:14 p. m.). La dirección de la ficha de Cartera, `homeIps.xhtml`, abre
#: «Respuesta Glosa 1» sin pedir la clave y sin sesión: ahí toda búsqueda da «No existen
#: datos para mostrar» y «Error no manejado». Por eso los ensayos de ese día no encontraron
#: la HUS566059.
URL_SIE = "http://141.148.22.87:8080/sie_dusakawi/loginIps.xhtml"
#: «Salir»: cierra la sesión que haya y muestra «Sesión Cerrada», con un botón que lleva a
#: la entrada. Es lo que hizo Yesid en la grabación antes de escribir la clave.
URL_SALIR = "http://141.148.22.87:8080/sie_dusakawi/pages/logout.xhtml?entryIps=1"
#: La página de «Respuesta Glosa 1» (la dirección de los pantallazos de Yesid del 09-12-2026).
#: Con la sesión abierta muestra la búsqueda; sin ella, «Error no manejado».
URL_RESPUESTA = (
    "http://141.148.22.87:8080/sie_dusakawi/pages/ips/account_medical_conciliacion/"
    "account_medical_conciliacion.xhtml"
)
#: El NIT con que entra el hospital, si en el PC no se guardó otro (DUSAKAWI_NIT).
NIT_DEL_HOSPITAL = "900006037"

#: La respuesta de SIE para cada código del motor. Solo la que escogió Yesid en su
#: grabación del 09-12-2026, para la extemporánea (CO-04). Las demás no se adivinan.
OPCION_DEL_CODIGO = {"RE9502": "Glosa 996 (GI = 0)"}
#: El tipo del soporte que se sube, como en la grabación (escribió «det»).
TIPO_DEL_SOPORTE_BUSCA = "det"
TIPO_DEL_SOPORTE = "Detalles de cargos"

# Los campos de la grabación del 09-12-2026.
CAMPO_NIT = 'input[name="j_idt19:j_idt23"]'
CAMPO_USUARIO = 'input[name="j_idt19:j_idt28"]'
CAMPO_CLAVE = 'input[name="j_idt19:j_idt32"]'
CAMPO_FACTURA = "#j_idt80"
#: La observación de cada renglón: «tabInvoice:j_idt192:<i>:j_idt302:<j>:j_idt333».
OBSERVACIONES = 'input[name^="tabInvoice:"][name$=":j_idt333"]'
MENU_RESPUESTA = "Respuesta Glosa 1"

#: Lo que se espera a que SIE responda (es una IP en http, a veces lenta).
ESPERA_MS = 30_000
#: Lo que se espera a ver si SIE pregunta «¿Está seguro…?» después de «Enviar».
ESPERA_PREGUNTA_MS = 5_000
#: Lo que se espera a que un desplegable muestre sus opciones.
ESPERA_OPCIONES_MS = 5_000
#: Lo que se espera a ver dónde escribir la clave antes de probar con «Salir».
ESPERA_ENTRADA_MS = 10_000
#: Lo que se espera a que el menú «Respuesta Glosa 1» se deje oprimir antes de ir directo.
ESPERA_MENU_MS = 10_000

logger = logging.getLogger("radicador.dusakawi")


# ─── La clave, en el PC ─────────────────────────────────────────────────


def credenciales() -> tuple[str, str, str]:
    """(NIT, usuario, clave) de SIE. Nunca salen de este PC."""

    def _de(nombre: str) -> str:
        return os.environ.get(nombre, "").strip() or variable_de_windows(nombre)

    usuario, clave = _de("DUSAKAWI_USER"), _de("DUSAKAWI_PASSWORD")
    if not usuario or not clave:
        raise SesionNoDisponible(
            "En este PC no está guardada la clave de DUSAKAWI (DUSAKAWI_USER y "
            "DUSAKAWI_PASSWORD). Se guarda con el comando de "
            "tools/README_radicar_glosas_dusakawi.md."
        )
    return _de("DUSAKAWI_NIT") or NIT_DEL_HOSPITAL, usuario, clave


def factura_corta(factura: str) -> str:
    """«HUS0000566059» → «HUS566059»: SIE escribe la factura sin los ceros."""
    m = re.match(r"\s*([A-Za-z]*)0*(\d+)\s*$", str(factura or ""))
    if not m:
        return str(factura or "").strip().upper()
    return f"{m.group(1).upper()}{m.group(2)}"


def en_un_renglon(texto: str) -> str:
    """El escrito en un solo renglón: la observación de SIE es una casilla de una
    línea, y el navegador borra los saltos sin poner nada en su lugar."""
    return re.sub(r"\s+", " ", str(texto or "")).strip()


#: El párrafo de la extemporánea, tal como lo escribe el motor (`generar_texto_extemporanea`).
#: Es lo que Yesid pegó en SIE en su grabación del 09-12-2026, sin el título ni el cuadro
#: del renglón. Ese día pidió: «que sea solo con la observacion de la extemporanedad».
_RE_PARRAFO_EXTEMPORANEA = re.compile(
    r"ESE HUS NO ACEPTA GLOSA EXTEMPOR[ÁA]NEA\..*?GLOSASYDEVOLUCIONES@HUS\.GOV\.CO\.",
    re.DOTALL | re.IGNORECASE,
)
_RE_DIAS = re.compile(r"HAN TRANSCURRIDO (\d+) D[ÍI]AS H[ÁA]BILES", re.IGNORECASE)


def parrafo_de_la_extemporanea(texto: str) -> str:
    """Solo el párrafo de la extemporánea, en un renglón; "" si el escrito no lo trae."""
    m = _RE_PARRAFO_EXTEMPORANEA.search(str(texto or ""))
    return en_un_renglon(m.group(0)) if m else ""


def _sin_tildes(texto: str) -> str:
    t = unicodedata.normalize("NFD", str(texto or ""))
    return "".join(c for c in t if unicodedata.category(c) != "Mn").lower()


# ─── Los renglones del motor ────────────────────────────────────────────


def pesos(valor: Any) -> Optional[int]:
    """El valor en pesos enteros, o None si no se puede leer (como el robot del SIMED)."""
    if valor is None or valor == "":
        return None
    try:
        return int(round(float(valor)))
    except (TypeError, ValueError):
        numero = a_numero(str(valor))
        return int(round(numero)) if numero is not None else None


def _plata(valor: Any) -> str:
    n = pesos(valor) or 0
    return "$ " + f"{n:,}".replace(",", ".")


def _que_renglon(r: dict) -> str:
    return f"{r.get('codigo_glosa') or 'sin código'} de {_plata(r.get('valor_objetado'))}"


@dataclass
class Escrito:
    """Lo que va en cada renglón de SIE: la respuesta y la observación."""

    opcion: str
    observacion: str


def revisar_renglones(renglones: Optional[list[dict]]) -> Escrito:
    """Todo lo que impide radicar solo, ANTES de tocar SIE. Si algo falla, la glosa
    pasa a una persona con el motivo, y en SIE no se escribió nada.

    Devuelve la respuesta y la observación que llevan TODOS los renglones. Hoy el robot
    solo radica la extemporánea (CO-04), y la observación es solo su párrafo, el mismo en
    todos los renglones. Yesid, 09-12-2026: «que sea solo con la observacion de la
    extemporanedad»."""
    if renglones is None:
        raise RequierePersona(
            "El motor no mandó los renglones de la respuesta: el motor del PC es de antes "
            "del 09-12-2026. Actualícelo y vuelva a mandarla."
        )
    if not renglones:
        raise RequierePersona("El motor no tiene ningún renglón para contestar en esta glosa.")
    escritos: set[tuple[str, str]] = set()
    for r in renglones:
        if r.get("motivo"):
            raise RequierePersona(
                f"El renglón {_que_renglon(r)} no se puede radicar: {r['motivo']}."
            )
        texto = en_un_renglon(r.get("texto") or "")
        if not texto:
            raise RequierePersona(f"El renglón {_que_renglon(r)} no tiene escrito en el motor.")
        aceptado = pesos(r.get("valor_aceptado")) or 0
        if aceptado > 0:
            raise RequierePersona(
                f"El renglón {_que_renglon(r)} acepta {_plata(aceptado)}. El robot de "
                "DUSAKAWI todavía solo responde «Glosa 996 (GI = 0)», sin plata aceptada: la "
                "radica una persona."
            )
        codigo = str(r.get("codigo_respuesta") or "").strip().upper()
        opcion = OPCION_DEL_CODIGO.get(codigo)
        if not opcion:
            cual = codigo or "un código que el motor no tiene"
            raise RequierePersona(
                f"El renglón {_que_renglon(r)} va con {cual}, y el robot de DUSAKAWI todavía "
                "solo sabe la respuesta de la extemporánea (RE9502 → «Glosa 996 (GI = 0)»). "
                "Falta ver en SIE cuál opción es la de ese código: no se adivina."
            )
        # 09-12-2026, la HUS0000566059: cada concepto contestado en «Analizar» trae el
        # cuadro de su renglón (código, concepto y valor) además del párrafo, y por eso los
        # 13 escritos salían distintos aunque la respuesta era la misma en el PDF.
        parrafo = parrafo_de_la_extemporanea(texto)
        if not parrafo:
            raise RequierePersona(
                f"El renglón {_que_renglon(r)} va con RE9502, pero su escrito no trae el "
                "párrafo de la extemporánea del motor («ESE HUS NO ACEPTA GLOSA "
                "EXTEMPORÁNEA…»). Revise el escrito en «Analizar»."
            )
        escritos.add((opcion, parrafo))
    if len(escritos) > 1:
        dias = sorted({d for _, t in escritos for d in _RE_DIAS.findall(t)}, key=int)
        if len(dias) > 1:
            raise RequierePersona(
                "Los renglones del motor dicen días distintos de extemporaneidad "
                f"({' y '.join(dias)} días hábiles), y tienen que decir los del control de "
                "Cartera (CO-04). Corrija los escritos en «Analizar»."
            )
        raise RequierePersona(
            f"Los {len(renglones)} renglones del motor no traen el mismo párrafo de la "
            "extemporánea, y en SIE va la misma observación en todos: el robot no escoge uno "
            "a ojo. Revise los escritos en «Analizar»."
        )
    opcion, texto = escritos.pop()
    return Escrito(opcion=opcion, observacion=texto)


# ─── SIE ────────────────────────────────────────────────────────────────


def _menu(page):
    return page.get_by_role("link", name=MENU_RESPUESTA)


def _hay_donde_poner_la_clave(page, espera_ms: int) -> bool:
    try:
        page.locator(CAMPO_CLAVE).first.wait_for(state="visible", timeout=espera_ms)
    except Exception as e:  # noqa: BLE001 — se dice, y se prueba con «Salir»
        logger.info(f"  (SIE no mostró dónde escribir la clave: {type(e).__name__})")
        return False
    return True


def entrar(page, nit: str, usuario: str, clave: str) -> None:
    """La entrada de prestadores de SIE: el NIT, el usuario, la clave e «Ingresar».

    Siempre con la clave. Si la entrada no muestra dónde escribirla, se cierra la sesión que
    haya con «Salir» y se vuelve a la entrada, como hizo Yesid en la grabación. Si tampoco,
    no se sigue: sin la clave, SIE muestra «Respuesta Glosa 1» y no encuentra nada."""
    page.goto(URL_SIE, wait_until="domcontentloaded", timeout=ESPERA_MS)
    if not _hay_donde_poner_la_clave(page, ESPERA_ENTRADA_MS):
        page.goto(URL_SALIR, wait_until="domcontentloaded", timeout=ESPERA_MS)
        volver = page.get_by_role("button", name=re.compile(r"ui-button"))
        try:  # el botón de la persona, en «Sesión Cerrada»
            volver.first.click(timeout=ESPERA_ENTRADA_MS)
        except Exception as e:  # noqa: BLE001 — sin el botón, se vuelve a la entrada
            logger.info(f"  («Sesión Cerrada» sin su botón: {type(e).__name__})")
            page.goto(URL_SIE, wait_until="domcontentloaded", timeout=ESPERA_MS)
        if not _hay_donde_poner_la_clave(page, ESPERA_MS):
            raise SesionNoDisponible(
                "SIE no mostró dónde escribir el usuario y la clave, ni después de «Salir», y "
                f"el robot no sigue sin ellos. Pruebe a entrar a mano por {URL_SIE}."
            )
    page.locator(CAMPO_NIT).fill(nit)
    page.locator(CAMPO_USUARIO).fill(usuario)
    page.locator(CAMPO_CLAVE).fill(clave)
    page.get_by_role("button", name=re.compile(r"Ingresar")).click()
    try:
        _menu(page).first.wait_for(state="visible", timeout=ESPERA_MS)
    except Exception as e:  # noqa: BLE001 — el porqué va en el mensaje
        raise SesionNoDisponible(
            "SIE no dejó entrar con el usuario y la clave guardados en el PC (no apareció "
            f"«{MENU_RESPUESTA}»). Revise DUSAKAWI_USER y DUSAKAWI_PASSWORD, o si cambió la "
            "clave."
        ) from e
    logger.info("  Entró a SIE con el usuario y la clave guardados en el PC.")


def ir_a_respuesta_glosa_1(page) -> None:
    """Abre «Respuesta Glosa 1» desde el menú. Si el menú no se deja oprimir, va directo a
    su página (`URL_RESPUESTA`), que con la sesión abierta muestra la búsqueda.

    09-12-2026, 3:55 p. m.: ya adentro con la clave, un clic se quedó esperando 30 s. Lo
    más probable, por el tiempo, es que fuera el del menú; desde ese día el fallo dice qué
    elemento era y por qué (`_que_paso`) y deja el pantallazo."""
    try:
        _menu(page).first.click(timeout=ESPERA_MENU_MS)
    except Exception as e:  # noqa: BLE001 — se dice y se va directo a la página
        logger.info(f"  (el menú «{MENU_RESPUESTA}» no se dejó oprimir: {_que_paso(e)})")
        page.goto(URL_RESPUESTA, wait_until="domcontentloaded", timeout=ESPERA_MS)
    page.locator(CAMPO_FACTURA).wait_for(state="visible", timeout=ESPERA_MS)
    logger.info(f"  Abrió «{MENU_RESPUESTA}».")


_RE_ESPERA = re.compile(r"^(waiting \d+\s*m?s|retrying .*|\d+ × .*)$")


def _que_paso(e: BaseException) -> str:
    """El error en un renglón: su clase, su primera línea y, si es de Playwright, a qué
    elemento le estaba haciendo y lo último que esperaba (del «Call log»): eso dice por qué
    no pudo («element is outside of the viewport», «… intercepts pointer events»…)."""
    renglones = [r.strip().lstrip("-").strip() for r in str(e).splitlines() if r.strip()]
    if not renglones:
        return type(e).__name__
    dice = renglones[0][:200]
    if "Call log:" in renglones:
        log = renglones[renglones.index("Call log:") + 1 :]
        cual = next((r for r in log if r.startswith("locator resolved to")), "")
        # El motivo es el último renglón que no es de esperar o reintentar («waiting 500ms»).
        motivo = next((r for r in reversed(log) if not _RE_ESPERA.match(r)), "")
        extra = [x[:160] for x in (cual, motivo) if x]
        if extra:
            dice += " — " + " · ".join(dict.fromkeys(extra))
    return f"{type(e).__name__}: {dice}"


def _pantallazo_del_fallo(page, corta: str, evidencias: Path) -> str:
    """«. Pantallazo: <ruta>» con lo que mostraba SIE cuando falló, o "" si no se pudo."""
    try:
        return f". Pantallazo: {pantallazo(page, corta, evidencias, 'FALLO')}"
    except Exception as e:  # noqa: BLE001 — sin pantallazo, el motivo sale igual
        logger.warning(f"  (no se pudo tomar el pantallazo del fallo: {type(e).__name__})")
        return ""


def abrir_sesion(pw, args):
    nit, usuario, clave = credenciales()
    navegador = pw.chromium.launch(headless=not args.con_cabeza, slow_mo=300 if args.lento else 0)
    page = navegador.new_page()
    try:
        entrar(page, nit, usuario, clave)
    except Exception:
        navegador.close()
        raise
    return page, navegador.close


def _opcion_del_menu(page, menu, nombre):
    """La opción del panel de ESE desplegable, por su nombre exacto o por una expresión.

    PrimeFaces deja en la página el panel de cada desplegable que se abrió («<id>_panel»,
    con sus opciones «<id>_0», «<id>_1»…). Con 13 renglones hay 13 «Glosa 996 (GI = 0)», y
    la primera de la página es la del renglón 1: el piloto del 09-12-2026, a las 4:43 p. m.,
    llenando el renglón 2 se quedó 30 s esperando esa («cmbTipoContrato_0» del renglón 0).
    Por eso se buscan las opciones cuyo id empieza por el del desplegable."""
    menu_id = menu.get_attribute("id") or ""
    if menu_id:
        opciones = page.locator(f'[role="option"][id^="{menu_id}_"]')
        if isinstance(nombre, str):
            nombre = re.compile(rf"^\s*{re.escape(nombre)}\s*$")
        return opciones.filter(has_text=nombre)
    if isinstance(nombre, str):
        return page.get_by_role("option", name=nombre, exact=True)
    return page.get_by_role("option", name=nombre)


def _escoger(page, menu, nombre) -> bool:
    """Abre un menú desplegable de SIE y escoge la opción. False si no la trae."""
    disparador = menu.locator(".ui-selectonemenu-trigger, .ui-selectonemenu-label").first
    (disparador if disparador.count() else menu).click()
    opcion = _opcion_del_menu(page, menu, nombre)
    try:
        opcion.first.wait_for(state="visible", timeout=ESPERA_OPCIONES_MS)
    except Exception:  # noqa: BLE001 — no la trae: se cierra y se dice
        page.keyboard.press("Escape")
        return False
    opcion.first.click()
    return True


#: El filtro «Respondida» de la búsqueda (#j_idt85 en la grabación del 09-12-2026).
FILTRO_RESPONDIDA = "#j_idt85"
#: Un error de SIE al buscar, como el «Error no manejado» que da sin sesión.
_RE_ERROR = re.compile(r"\berror\b", re.IGNORECASE)
_SI = re.compile(r"^\s*s[ií]\s*$", re.IGNORECASE)


def _buscar(page, corta: str, respondida=None) -> int:
    """Una búsqueda en «Respuesta Glosa 1»: «Limpiar», el filtro si se pide, la factura y
    «Buscar». Devuelve cuántos resultados para editar mostró SIE."""
    limpiar = page.get_by_role("button", name=re.compile(r"Limpiar"))
    if limpiar.count():
        limpiar.first.click()
        page.wait_for_timeout(800)  # SIE vuelve a pintar el formulario de búsqueda
    if respondida is not None:
        filtro = page.locator(FILTRO_RESPONDIDA)
        if not filtro.count() or not _escoger(page, filtro, respondida):
            return 0
    page.locator(CAMPO_FACTURA).fill(corta)
    antes = avisos_de_sie(page)
    page.get_by_role("button", name=re.compile(r"Buscar")).click()
    editar = page.get_by_role("button", name=re.compile(r"para editar"))
    hasta = datetime.now().timestamp() + ESPERA_MS / 1000
    while datetime.now().timestamp() < hasta:
        if editar.count() and editar.first.is_visible():
            return editar.count()
        error = next((a for a in avisos_de_sie(page) if a not in antes and _RE_ERROR.search(a)), "")
        if error:
            raise RuntimeError(
                f"SIE contestó «{error}» al buscar la factura {corta}: no buscó. Sin la sesión "
                "del hospital, SIE contesta así (09-12-2026). No se envió nada; se puede "
                "volver a mandar."
            )
        page.wait_for_timeout(500)
    return 0


def buscar_la_factura(
    page, corta: str, evidencias: Optional[Path] = None
) -> tuple[str, Optional[str]]:
    """«Respuesta Glosa 1» → «Limpiar» → la factura → «Buscar». Devuelve (como, envio): como
    es "" si SIE la tiene pendiente, o «respondida» si solo salió con «Respondida = Sí»; envio
    es la columna «Envio Respuesta» de su fila (`envio_respuesta`).

    09-12-2026: en los ensayos del PC el robot no la encontraba porque entraba sin la clave
    (ver `URL_SIE`). Con la sesión abierta, Yesid la encontró con el filtro en blanco. Por la
    tarde también la vio solo con «Respondida = Sí», y no se sabe si esa vez tenía la sesión
    abierta: por eso, si no sale pendiente, el robot la busca así. Que no se haya enviado lo
    dice «Envio Respuesta» (`por_que_no_se_envia`).

    Si SIE no la muestra, o muestra más de una, no se adivina: la mira una persona, con el
    pantallazo de la búsqueda."""
    ir_a_respuesta_glosa_1(page)
    como = ""
    hay = _buscar(page, corta)
    logger.info(f"  Búsqueda de {corta}: {hay} resultado(s).")
    if not hay:
        hay = _buscar(page, corta, _SI)
        logger.info(f"  Búsqueda de {corta} con «Respondida = Sí»: {hay} resultado(s).")
        como = "respondida" if hay else ""
    if not hay:
        ruta = pantallazo(page, corta, evidencias, "BUSQUEDA") if evidencias else ""
        raise RequierePersona(
            f"SIE no muestra la factura {corta} en «{MENU_RESPUESTA}», ni pendiente ni con "
            "«Respondida = Sí». Mírela en SIE."
            + (f" Pantallazo de la búsqueda: {ruta}" if ruta else "")
        )
    if hay != 1:
        raise RequierePersona(
            f"SIE muestra {hay} resultados para la factura {corta}: no se sabe cuál editar."
        )
    envio = envio_respuesta(page, corta)
    logger.info(
        f"  «Envio Respuesta» de {corta}: "
        + (envio if envio else ("vacía" if envio == "" else "no se pudo leer"))
        + "."
    )
    return como, envio


def editar_la_factura(page, corta: str) -> None:
    """Desde la búsqueda, «Haga [clic] para editar» (el lápiz de la fila)."""
    page.get_by_role("button", name=re.compile(r"para editar")).first.click()
    logger.info(f"  Abrió la factura {corta} para editarla.")
    try:
        page.locator(OBSERVACIONES).first.wait_for(state="visible", timeout=ESPERA_MS)
    except Exception as e:  # noqa: BLE001
        raise RequierePersona(
            f"Al editar la factura {corta}, SIE no mostró las casillas de observación de "
            "la grabación. Puede que SIE haya cambiado la pantalla: hay que volver a grabarla."
        ) from e


def abrir_la_factura(page, corta: str, evidencias: Optional[Path] = None) -> str:
    """Busca la factura y la abre para editarla. Devuelve `como` (`buscar_la_factura`)."""
    como, _ = buscar_la_factura(page, corta, evidencias)
    editar_la_factura(page, corta)
    return como


def campos_de_los_renglones(page, cuantos: int):
    """Las casillas de observación de la factura abierta. Tienen que ser tantas como los
    renglones del motor: si no, no se sabe qué renglón es cuál."""
    campos = page.locator(OBSERVACIONES)
    hay = campos.count()
    if hay != cuantos:
        raise RequierePersona(
            f"SIE muestra {hay} renglón(es) para contestar y el motor tiene {cuantos}: no "
            "cuadran. Puede que DUSAKAWI juntara renglones, o que la factura tenga otra glosa "
            "en el motor."
        )
    return [campos.nth(i) for i in range(hay)]


def _menus_del_renglon(campo) -> list:
    """Los desplegables de la fila de una observación, de la más cercana hacia afuera."""
    for nivel in (1, 2, 3):
        menus = campo.locator(
            f"xpath=ancestor::tr[{nivel}]//div[contains(concat(' ', normalize-space(@class), "
            "' '), ' ui-selectonemenu ')]"
        )
        if menus.count():
            return [menus.nth(i) for i in range(menus.count())]
    return []


def llenar_renglon(page, campo, escrito: Escrito, n: int) -> None:
    """Escoge la respuesta en el desplegable de la fila y escribe la observación. Si SIE
    corta el texto o no trae la opción, para: todavía no se ha guardado nada."""
    menus = _menus_del_renglon(campo)
    if not any(_escoger(page, m, escrito.opcion) for m in menus):
        raise RequierePersona(
            f"En el renglón {n} de SIE no encontré la respuesta «{escrito.opcion}». Puede "
            "que SIE haya cambiado la pantalla: hay que volver a grabarla."
        )
    campo.fill(escrito.observacion)
    revisar_observacion(campo, escrito, n)


def revisar_observacion(campo, escrito: Escrito, n: int) -> None:
    quedo = en_un_renglon(campo.input_value())
    if quedo != escrito.observacion:
        if quedo and escrito.observacion.startswith(quedo):
            raise RequierePersona(
                f"SIE cortó la observación del renglón {n}: el escrito tiene "
                f"{len(escrito.observacion)} letras y quedaron {len(quedo)}. Hay que "
                "acortarlo en el motor."
            )
        raise RequierePersona(
            f"La observación del renglón {n} no quedó como el escrito del motor: SIE la "
            "cambió o la borró."
        )


def el_seleccione(page):
    """Dónde se escoge el PDF: el «Seleccione» de la grabación del 09-12-2026
    (`get_by_role("button", name="Seleccione")`), solo el que se ve. Una entrada de archivo
    cualquiera no sirve: el piloto de ese día, a las 5:17 p. m., escogió el PDF con la
    primera de la página y «Importar» nunca salió."""
    return page.get_by_role("button", name="Seleccione", exact=True)


def subir_el_soporte(page, pdf: Path) -> None:
    """«Soportes Adicionales»: el PDF radicable en «Seleccione», «Importar» (que sale después
    de escogerlo) y el tipo «Detalles de cargos»."""
    page.get_by_role("link", name="Soportes Adicionales").first.click()
    seleccione = el_seleccione(page)
    seleccione.first.wait_for(state="visible", timeout=ESPERA_MS)
    try:  # como una persona: «Seleccione» abre el cuadro de escoger el archivo
        with page.expect_file_chooser(timeout=ESPERA_ENTRADA_MS) as cuadro:
            seleccione.first.click()
        cuadro.value.set_files(str(pdf))
    except Exception as e:  # noqa: BLE001 — sin el cuadro, el archivo va directo a su entrada
        logger.info(f"  («Seleccione» no abrió el cuadro de escoger archivo: {_que_paso(e)})")
        seleccione.first.set_input_files(str(pdf))
    logger.info(f"  Escogió el PDF {pdf.name} en «Soportes Adicionales».")
    importar = page.get_by_role("button", name=re.compile(r"Importar"))
    importar.first.wait_for(state="visible", timeout=ESPERA_MS)
    importar.first.click()
    logger.info("  Oprimió «Importar».")
    radio = page.locator(".ui-radiobutton-icon")
    radio.first.wait_for(state="visible", timeout=ESPERA_MS)
    radio.first.click()
    tipo = page.get_by_role("textbox").first
    tipo.click()
    tipo.fill("")
    # Letra por letra, como en la grabación: la lista de tipos sale al ir escribiendo.
    escribir = getattr(tipo, "press_sequentially", None) or tipo.type
    escribir(TIPO_DEL_SOPORTE_BUSCA, delay=120)
    opcion = page.get_by_role("option", name=re.compile(rf"^{re.escape(TIPO_DEL_SOPORTE)}"))
    opcion.first.wait_for(state="visible", timeout=ESPERA_MS)
    opcion.first.click()


def hay_donde_subir_el_soporte(page) -> bool:
    """Para el ensayo: «Soportes Adicionales» tiene dónde escoger el PDF («Seleccione»). No
    escoge nada: vuelve a «Cuentas Médica».

    «Importar» no se busca aquí: en SIE sale después de escoger el archivo. El 09-12-2026 la
    pestaña solo traía «Seleccione» y «Ningún archivo seleccionado» (lo que pegó Yesid), y en
    su grabación oprimió «Importar» después de escogerlo. `subir_el_soporte` lo espera."""
    page.get_by_role("link", name="Soportes Adicionales").first.click()
    try:
        el_seleccione(page).first.wait_for(state="visible", timeout=ESPERA_ENTRADA_MS)
        hay = True
    except Exception as e:  # noqa: BLE001 — se dice en el aviso del ensayo
        logger.info(f"  (no se vio «Seleccione» en «Soportes Adicionales»: {_que_paso(e)})")
        hay = False
    page.get_by_role("link", name="Cuentas Médica").first.click()
    return hay


def volver_y_revisar(page, campos: list, escrito: Escrito) -> None:
    """De vuelta en «Cuentas Médica», cada observación tiene que seguir escrita. Si al
    cambiar de pestaña se borró alguna, se vuelve a escribir (escribir no guarda nada);
    si tampoco queda, no se envía."""
    page.get_by_role("link", name="Cuentas Médica").first.click()
    for n, campo in enumerate(campos, start=1):
        if en_un_renglon(campo.input_value()) != escrito.observacion:
            campo.fill(escrito.observacion)
            revisar_observacion(campo, escrito, n)


_RE_QUEDO = re.compile(
    r"\b(exito|exitos[ao]|correctamente|guardad[ao]s?|enviad[ao]s?|registrad[ao]s?|"
    r"radicad[ao]s?)\b"
)
_RE_NO_QUEDO = re.compile(
    r"\b(error|debe|deben|obligatori[ao]s?|no se pudo|fallo|invalid[ao]s?|no fue posible)\b"
)
#: El número que SIE da al radicar, si lo dice («Radicado No. 12345»): lleva un dígito.
_RE_RADICADO = re.compile(
    r"(?:radicad[oa]|n[uú]mero|consecutivo)\s*(?:n[o°º]\.?)?\s*[:#]?\s*"
    r"((?=[A-Z0-9-]*\d)[A-Z0-9][A-Z0-9-]{2,})",
    re.IGNORECASE,
)


def dice_que_quedo(mensaje: str) -> bool:
    """Lo que SIE contestó al «Enviar» dice que quedó. Lo que no se entienda deja la glosa
    dudosa: la mira una persona (A2, 27-11-2026)."""
    t = _sin_tildes(mensaje)
    return bool(_RE_QUEDO.search(t)) and not _RE_NO_QUEDO.search(t)


def radicado_de(mensaje: str, corta: str) -> str:
    m = _RE_RADICADO.search(mensaje or "")
    return m.group(1) if m else f"DUSAKAWI-{corta}"


#: Donde SIE pinta lo que contesta: el globo, los mensajes y la pregunta de confirmar.
AVISOS = ".ui-growl-message, .ui-messages, .ui-message, .ui-confirm-dialog-message"


def avisos_de_sie(page) -> list[str]:
    """Los avisos que SIE tiene a la vista ahora."""
    avisos = page.locator(AVISOS)
    textos = []
    for i in range(avisos.count()):
        a = avisos.nth(i)
        if a.is_visible():
            t = re.sub(r"\s+", " ", a.inner_text() or "").strip()
            if t:
                textos.append(t)
    return textos


def _aviso_nuevo(page, antes: list[str]) -> str:
    """El aviso que SIE pinta después del clic: el que no estaba antes."""
    hasta = datetime.now().timestamp() + ESPERA_MS / 1000
    while datetime.now().timestamp() < hasta:
        nuevos = [t for t in avisos_de_sie(page) if t not in antes]
        if nuevos:
            return " · ".join(nuevos)
        page.wait_for_timeout(500)
    return ""


#: El «sí» de un cuadro de SIE: «Sí», «Si», «Aceptar» o «Confirmar».
_RE_SI_DEL_CUADRO = re.compile(r"^\s*(s[ií]|aceptar|confirmar)\s*$", re.IGNORECASE)


def _si_pregunta_se_confirma(page, corta: str = "", evidencias: Optional[Path] = None) -> str:
    """Si SIE pregunta «¿Está seguro…?» después de «Enviar», se dice que sí («Sí», «Aceptar»
    o «Confirmar»). Sirve el cuadro de confirmar de PrimeFaces o cualquier cuadro que se vea
    con ese botón: el envío de SIE no se ha visto todavía (P-313). Antes de contestar queda
    el pantallazo «PREGUNTA». Devuelve lo que decía el cuadro, o "" si no preguntó."""
    cuadro = page.locator(".ui-confirm-dialog:visible, .ui-dialog:visible").filter(
        has=page.get_by_role("button", name=_RE_SI_DEL_CUADRO)
    )
    try:
        cuadro.first.wait_for(state="visible", timeout=ESPERA_PREGUNTA_MS)
    except Exception:  # noqa: BLE001 — no preguntó
        return ""
    dice = en_un_renglon(cuadro.first.inner_text())[:300]
    if evidencias is not None and corta:
        pantallazo(page, corta, evidencias, "PREGUNTA")
    logger.info(f"  SIE preguntó: «{dice}». Se dijo que sí.")
    cuadro.first.get_by_role("button", name=_RE_SI_DEL_CUADRO).first.click()
    return dice


def pantallazo(page, corta: str, evidencias: Path, etapa: str) -> str:
    evidencias.mkdir(parents=True, exist_ok=True)
    ruta = evidencias / f"DUSAKAWI_{corta}_{etapa}_{datetime.now():%Y%m%d_%H%M%S}.png"
    page.screenshot(path=str(ruta), full_page=True)
    return str(ruta)


#: «Envio Respuesta», la columna de la búsqueda de «Respuesta Glosa 1», dice si la respuesta
#: salió: el 10-12-2026, después de «Enviar», la fila de la HUS566059 decía «2026/12/10
#: 00:00», y antes estaba vacía (pantallazos de Yesid). «Trazabilidad» no sirve para esto:
#: trae vacíos todos sus campos, hasta la fecha de radicación.
_JS_ENVIO_RESPUESTA = r"""(corta) => {
  const limpio = (t) => (t || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '')
    .replace(/\s+/g, ' ').trim().toLowerCase();
  let i = -1;
  for (const fila of document.querySelectorAll('thead tr')) {
    const j = [...fila.children].findIndex((th) => limpio(th.innerText) === 'envio respuesta');
    if (j >= 0) { i = j; break; }
  }
  if (i < 0) return null;
  for (const tr of document.querySelectorAll('tbody tr')) {
    const tds = [...tr.children];
    if (tds.some((td) => (td.innerText || '').trim() === corta)) {
      return tds[i] ? (tds[i].innerText || '').trim() : null;
    }
  }
  return null;
}"""


def envio_respuesta(page, corta: str) -> Optional[str]:
    """La columna «Envio Respuesta» de la fila de la factura en la búsqueda: la fecha en que
    SIE registró el envío, "" si está vacía, o None si no se ve la columna o la fila."""
    valor = page.evaluate(_JS_ENVIO_RESPUESTA, corta)
    return None if valor is None else en_un_renglon(valor)


def _tiene_fecha(valor: Optional[str]) -> bool:
    return bool(valor and re.search(r"\d", valor))


def por_que_no_se_envia(corta: str, como: str, envio: Optional[str]) -> str:
    """Por qué el robot no envía la factura, o "" si puede seguir.

    Manda «Envio Respuesta»: con fecha, la respuesta ya salió. Si la factura solo salió con
    «Respondida = Sí» y no se pudo leer esa columna, no se sabe si ya se envió, y no se
    adivina."""
    if _tiene_fecha(envio):
        return (
            f"SIE dice que la respuesta de {corta} ya se envió («Envio Respuesta»: {envio}): "
            "no se envía otra vez. Mírela en SIE."
        )
    if como and envio is None:
        return (
            f"SIE muestra la factura {corta} como «Respondida = Sí» y no se pudo leer «Envio "
            "Respuesta» para saber si ya se envió: no se envía. Mírela en SIE."
        )
    return ""


_RESPONDIDA_SIN_ENVIAR = (
    "  SIE la muestra como «Respondida = Sí», y «Envio Respuesta» está vacía: se sigue."
)


def enviar(page, corta: str, evidencias: Path) -> tuple[str, str]:
    """«Enviar», el aviso de SIE, «Envio Respuesta» y el pantallazo.

    Lo que manda es «Envio Respuesta»: el 10-12-2026, después de «Enviar», SIE volvió a la
    búsqueda sin ningún aviso, y la fila decía «2026/12/10 00:00». Con fecha, quedó, y el
    pantallazo de la búsqueda es el comprobante. Vacía, no quedó, diga lo que diga el aviso.
    Solo si no se puede leer, manda el aviso. Si nada dice que quedó, levanta: la glosa
    queda dudosa y la mira una persona."""
    antes = avisos_de_sie(page)
    page.get_by_role("button", name=re.compile(r"Enviar")).first.click()
    logger.info("  Oprimió «Enviar».")
    pregunta = _si_pregunta_se_confirma(page, corta, evidencias)
    mensaje = _aviso_nuevo(page, antes)
    ruta = pantallazo(page, corta, evidencias, "ENVIO")
    try:
        envio = envio_respuesta(page, corta)  # SIE vuelve a la búsqueda, con la fila
        if envio is None:  # la fila no está a la vista: se busca otra vez
            _, envio = buscar_la_factura(page, corta)
            ruta = pantallazo(page, corta, evidencias, "ENVIO")
    except Exception as e:  # noqa: BLE001 — sin la columna, manda el aviso
        logger.warning(f"  (no se pudo leer «Envio Respuesta» después de enviar: {_que_paso(e)})")
        envio = None
    if _tiene_fecha(envio):
        logger.info(f"  «Envio Respuesta» de {corta}: {envio}. Quedó enviada.")
        return radicado_de(mensaje, corta), ruta
    if envio is None and dice_que_quedo(mensaje):
        return radicado_de(mensaje, corta), ruta
    raise RuntimeError(
        f"SIE no confirmó el envío: «Envio Respuesta» de {corta} "
        + ("está vacía" if envio == "" else "no se pudo leer")
        + f" (aviso: {mensaje or 'ninguno'}"
        + (f"; había preguntado: {pregunta}" if pregunta else "")
        + f"). Mírela en SIE y diga en la ventana si quedó. Pantallazo: {ruta}"
    )


# ─── Radicar una glosa (desde la cola) ──────────────────────────────────


def _la_cola() -> ColaMotor:
    token = os.environ.get("AGENTE_LOTES_TOKEN", "").strip()
    return ColaMotor(radicar.motor, token, portal=PORTAL, equipo=socket.gethostname())


def radicar(page, fila: dict, avisar: Optional[Callable[[], None]] = None) -> tuple[str, str]:
    """Escribe y envía la respuesta de UNA glosa en SIE. Devuelve (radicado, pantallazo).
    Lo que puede fallar por los datos pasa antes de `avisar()`."""
    avisar = avisar or (lambda: None)
    factura = str(fila.get("factura") or "")
    corta = factura_corta(factura)
    evidencias = Path(radicar.evidencias)
    evidencias.mkdir(parents=True, exist_ok=True)

    escrito = revisar_renglones(fila.get("renglones"))
    cuantos = len(fila["renglones"])
    cola = _la_cola()
    try:
        pdf = bajar_pdf_radicable(cola, int(fila["glosa_id"]), factura, evidencias)
    finally:
        cola.cerrar()

    try:
        return _radicar_en_sie(page, corta, escrito, cuantos, pdf, evidencias, avisar)
    except RuntimeError:
        raise  # los del robot ya dicen qué pasó (RequierePersona, SesionNoDisponible…)
    except Exception as e:  # noqa: BLE001 — Playwright: en qué elemento y por qué, y el pantallazo
        raise RuntimeError(f"{_que_paso(e)}{_pantallazo_del_fallo(page, corta, evidencias)}") from e


def _radicar_en_sie(page, corta, escrito, cuantos, pdf, evidencias, avisar) -> tuple[str, str]:
    """En SIE: busca la factura, mira «Envio Respuesta», la abre, llena, avisa, sube el PDF
    y envía."""
    como, envio = buscar_la_factura(page, corta, evidencias)
    motivo = por_que_no_se_envia(corta, como, envio)
    if motivo:
        raise RequierePersona(motivo)
    if como:
        logger.info(_RESPONDIDA_SIN_ENVIAR)
    editar_la_factura(page, corta)
    campos = campos_de_los_renglones(page, cuantos)
    for n, campo in enumerate(campos, start=1):
        llenar_renglon(page, campo, escrito, n)
    logger.info(f"  {len(campos)} renglón(es) de SIE con «{escrito.opcion}» y su observación.")

    avisar()  # ← lo que sigue ya puede quedar en SIE
    subir_el_soporte(page, pdf)
    volver_y_revisar(page, campos, escrito)
    return enviar(page, corta, evidencias)


radicar.evidencias = "data/evidencias_radicacion"
radicar.motor = os.environ.get("MOTOR_URL", "http://127.0.0.1:8080")


# ─── El ensayo: llena y NO envía ────────────────────────────────────────


def ensayar(page, datos: dict, evidencias: Path) -> int:
    """Hace lo mismo que el robot hasta antes de subir el PDF, y sale sin «Enviar».

    Revisa los renglones, abre la factura, cuenta las casillas y llena la primera. Toma el
    pantallazo, deja escrito lo que iría en cada renglón y vuelve a abrir la factura para
    comprobar que SIE no guardó nada."""
    factura = str(datos.get("factura") or "")
    corta = factura_corta(factura)
    escrito = revisar_renglones(datos.get("renglones"))
    cuantos = len(datos["renglones"])
    como, envio = buscar_la_factura(page, corta, evidencias)
    motivo = por_que_no_se_envia(corta, como, envio)
    if motivo:
        logger.warning(f"\n  ✋ {motivo}")
        return 1
    if como:
        logger.info(_RESPONDIDA_SIN_ENVIAR)
    editar_la_factura(page, corta)
    campos = campos_de_los_renglones(page, cuantos)
    antes = en_un_renglon(campos[0].input_value())
    llenar_renglon(page, campos[0], escrito, 1)
    lleno = pantallazo(page, corta, evidencias, "ENSAYO")
    soportes = hay_donde_subir_el_soporte(page)
    textos = evidencias / f"ENSAYO_DUSAKAWI_{corta}_lo_que_va.txt"
    textos.write_text(
        "\n".join(
            [
                f"ENSAYO del robot de DUSAKAWI (SIE) · factura {factura} ({corta})",
                f"En cada uno de los {cuantos} renglones iría la respuesta «{escrito.opcion}» y "
                f"esta observación ({len(escrito.observacion)} letras), y en «Soportes "
                f"Adicionales» el PDF radicable con el tipo «{TIPO_DEL_SOPORTE}». No se subió "
                "nada ni se oprimió «Enviar».",
                "",
                escrito.observacion,
            ]
        ),
        encoding="utf-8",
    )

    abrir_la_factura(page, corta, evidencias)  # salir sin «Enviar» y volver a abrirla
    queda = en_un_renglon(page.locator(OBSERVACIONES).first.input_value())

    logger.info("\n── ENSAYO TERMINADO (no se envió nada) ──")
    logger.info(f"  Factura {factura}: {cuantos} renglón(es), todos con su casilla en SIE.")
    logger.info(f"  Así quedaría el primero: {lleno}")
    logger.info(f"  Lo que va en cada renglón, con la observación entera: {textos}")
    if not soportes:
        logger.warning(
            "  ⚠ OJO: en «Soportes Adicionales» no encontré dónde escoger el PDF («Seleccione» "
            "en la grabación). Avísele a Claude antes del piloto."
        )
        return 1
    if queda != antes:
        logger.warning(
            "  ⚠ OJO: al volver a abrirla, SIE muestra la observación que escribió el ensayo, "
            "sin haber oprimido «Enviar». Avísele a Claude antes del piloto."
        )
        return 1
    logger.info("  Al volver a abrirla, SIE no tenía nada guardado. Listo para el piloto.")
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
    evidencias.mkdir(parents=True, exist_ok=True)
    cola = ColaMotor(args.motor, token, portal=PORTAL, equipo=socket.gethostname())
    try:
        datos = cola.ensayo(args.factura)
        if datos is None:
            logger.error(f"El motor no tiene una glosa de DUSAKAWI con la factura {args.factura}.")
            return 1
        if datos.get("motivo"):
            logger.warning(f"  ⚠ Hoy el motor no la mandaría a radicar: {datos['motivo']}")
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
            return ensayar(page, datos, evidencias)
        except RequierePersona as e:
            logger.warning(f"\n  ✋ El robot no la radicaría solo: {e}")
            return 1
        except Exception as e:  # noqa: BLE001 — el último renglón es lo que ve la ventana
            ruta = _pantallazo_del_fallo(page, factura_corta(args.factura), evidencias)
            logger.warning(
                f"\n  ✋ El ensayo no terminó ({_que_paso(e)}){ruta}. SIE no guardó nada: el "
                "ensayo nunca sube el PDF ni oprime «Enviar»."
            )
            return 1
        finally:
            cerrar()


def main(argv=None) -> int:
    p = parser_comun(
        "Radicador de DUSAKAWI (SIE): escribe la respuesta y la envía (piloto de 1)",
        "data/evidencias_radicacion",
    )
    p.add_argument(
        "--ensayo",
        action="store_true",
        help="Llena el primer renglón de UNA factura SIN enviar, toma el pantallazo y sale.",
    )
    p.add_argument("--factura", default="", help="La factura del ensayo (ej. HUS0000566059).")
    args = p.parse_args(argv)
    radicar.evidencias = args.evidencias
    radicar.motor = args.motor
    if args.ensayo:
        if not args.factura.strip():
            sys.stderr.write("\n  [!] El ensayo necesita la factura: --factura HUS0000566059\n\n")
            return 2
        return correr_el_ensayo(args)
    return correr(PORTAL, args, abrir_sesion, radicar, avisa_el_bot=True)


if __name__ == "__main__":
    raise SystemExit(main())
