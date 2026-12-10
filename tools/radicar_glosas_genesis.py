"""radicar_glosas_genesis.py — Radica en GENESIS (PROTEGER EPS) desde el motor (P-263).

POR QUÉ EXISTE. El robot de GENESIS (`responder_glosas_genesis.py`) radicó la NG-454-68001
el 25-11-2026, pero corría desde la consola del PC, con la NG, el CUV y el .json dados a
mano, y preguntaba en la consola antes de guardar. Yesid, 09-12-2026 (G-73, P-263): «Se
construye, como el de Horus». Este es ese robot: toma las glosas de la cola del motor
(«Radicar respuestas» o la ventana de «Marcar radicada») y hace lo mismo que el de la
consola, con las piezas del portal de aquel (los nombres internos del reconocimiento del
24-11-2026), sin pedir nada a mano:

1. **La NG.** El motor no la guarda. El robot abre el detalle de cada NG pendiente de
   «Notificación Glosa» y busca la factura. Si la factura sale en dos NG, o dos veces en
   la misma, o en ninguna, no escoge: la deja para una persona.
2. **El CUV y el .json.** Se los da el motor (`app/services/cuv_y_rips.py`): el resultado
   del validador (el CUV) y el RIPS de la factura, de la misma carpeta del servidor de
   radicación o del de facturación electrónica.
3. **El escrito y lo aceptado.** De los renglones del motor, como Horus. GENESIS tiene una
   casilla de Observaciones por servicio y la v1 llena glosas de un solo servicio: si la
   glosa trae escritos distintos, o GENESIS trae más de un servicio, va a una persona.
   Antes de escribir, el valor de la glosa en GENESIS tiene que ser el del motor.
4. **El GUARDAR.** Sin preguntar en la consola: la pregunta la hizo la ventana del motor
   al oprimir «🤖 Radicar en GENESIS (PROTEGER)». Con `--ensayo` se llena y no se guarda.
5. Contesta las ventanas de GENESIS (la del correo con «Cancelar», la de «¿Guardar gestion
   realizada?» con «Continuar»), comprueba que la NG ya no esté pendiente y deja las
   fotos: la de «_guardado» es la evidencia.

Si algo falla antes de guardar, el robot toma la foto y vuelve a cargar la página: el
formulario no queda lleno en el Chrome de la persona.

Se engancha al Chrome que abre `ABRIR_CHROME_GENESIS.cmd`, donde la persona entró a
GENESIS con su usuario y su clave: el robot nunca ve ni escribe la clave. Si ese Chrome no
está abierto, la glosa queda para una persona con el porqué.

USO (PowerShell, sesión normal, sin administrador):
    1) Doble clic en tools\\ABRIR_CHROME_GENESIS.cmd y entre a GENESIS con su usuario.
    2) En el motor, «Marcar radicada» de la glosa de PROTEGER → «🤖 Radicar en GENESIS
       (PROTEGER)», primero con «🧪 Ensayo sin guardar». O desde la consola:
         cd C:\\motor-glosas\\repo
         venv\\Scripts\\python.exe tools\\radicar_glosas_genesis.py --ensayo --factura HUS0000574344
    Las fotos quedan en data\\evidencias_radicacion (o en --evidencias).
"""

from __future__ import annotations

import contextlib
import logging
import os
import re
import socket
import sys
import time
from pathlib import Path
from typing import Any, Callable, Optional

_AQUI = Path(__file__).resolve().parent
if str(_AQUI) not in sys.path:
    sys.path.insert(0, str(_AQUI))

import responder_glosas_genesis as gen  # noqa: E402  (las piezas del portal)
from _dinero import a_entero, a_texto  # noqa: E402  (el lector único de pesos de tools/)
from radicador_comun import (  # noqa: E402
    ColaMotor,
    RequierePersona,
    SesionNoDisponible,
    bajar_pdf_radicable,
    correr,
    parser_comun,
)

#: El portal en el libro de radicación del motor (`radicacion_eps.portal_de`).
PORTAL = "GENESIS"

logger = logging.getLogger("radicador.genesis")

#: La lista de «Notificación Glosa» va por páginas («limitTo: pageSize»). Esto le pide a
#: la página que muestre todas en una: cambia solo la vista, y la recarga la deja igual.
#: Si GENESIS no deja ver su `scope`, devuelve None y el robot mira la página que se ve.
_TODA_LA_LISTA_JS = r"""
(selector) => {
  const fila = document.querySelector(selector);
  const ng = window.angular;
  if (!fila || !ng || !ng.element) return null;
  const el = ng.element(fila);
  let s = el && el.scope ? el.scope() : null;
  while (s && !Object.prototype.hasOwnProperty.call(s, 'pageSize')) s = s.$parent;
  if (!s) return null;
  const total = (s.listadoNotificacionesTemp || []).length;
  if (total && s.pageSize < total) {
    const poner = () => { s.currentPage = 0; s.pageSize = total; };
    try { s.$apply(poner); } catch (e) { poner(); }
  }
  return total;
}
"""


def pesos(valor: float) -> str:
    """1012500 → «$1.012.500», con el `a_texto` de `_dinero`, como el resto de tools/."""
    return a_texto(valor)


def valor_de_genesis(texto: str) -> Optional[int]:
    """«$1.012.500,00» → 1012500, con el lector único de pesos (`_dinero.a_entero`).

    None si la celda no trae ninguna cifra: el robot tiene que distinguir «no se pudo
    leer» de «la glosa vale $0» (`a_entero` da 0 en los dos casos)."""
    if not re.search(r"\d", texto or ""):
        return None
    return a_entero(texto)


# ─── Lo que el motor le da ──────────────────────────────────────────────


def escrito_y_aceptado(renglones: Optional[list[dict]]) -> tuple[str, int]:
    """El escrito para «Observaciones» y lo aceptado, de los renglones del motor.

    Como en Horus, el motor dice por renglón (concepto) el texto, el código y lo aceptado.
    GENESIS lleva una casilla de Observaciones por servicio y la v1 llena una sola: los
    renglones tienen que traer el mismo escrito. Lo que no cuadra va a una persona, con
    el porqué; nunca se escoge un escrito."""
    if not renglones:
        raise RequierePersona("El motor no le dio ningún renglón para contestar.")
    malos = [r for r in renglones if r.get("motivo")]
    if malos:
        raise RequierePersona(f"Un renglón no se puede contestar solo: {malos[0]['motivo']}.")
    textos = {" ".join(str(r.get("texto") or "").split()) for r in renglones}
    textos.discard("")
    if not textos:
        raise RequierePersona("El escrito de la glosa está vacío en el motor.")
    if len(textos) > 1:
        raise RequierePersona(
            f"La glosa trae {len(textos)} escritos distintos (uno por concepto) y la v1 del "
            "robot llena una sola casilla de Observaciones en GENESIS: va a mano por ahora."
        )
    original = next(
        str(r.get("texto") or "") for r in renglones if str(r.get("texto") or "").strip()
    )
    aceptado = sum(float(r.get("valor_aceptado") or 0) for r in renglones)
    return gen.texto_para_genesis(original.strip()), int(round(aceptado))


def objetado_del_motor(datos: dict) -> int:
    """Lo objetado de la glosa en el motor; si la glosa no lo trae, la suma de sus
    renglones."""
    valor = float(datos.get("valor_objetado") or 0)
    if not valor:
        valor = sum(float(r.get("valor_objetado") or 0) for r in datos.get("renglones") or [])
    return int(round(valor))


def archivos_del_motor(datos: dict) -> tuple[str, Path]:
    """El CUV (leído del resultado del validador) y el .json del RIPS que encontró el
    motor."""
    archivos = datos.get("archivos") or {}
    problema = str(archivos.get("problema") or "").strip()
    cuv_de = str(archivos.get("cuv") or "").strip()
    rips = str(archivos.get("rips") or "").strip()
    if not cuv_de or not rips:
        falta = " y ".join(
            n
            for n, v in (("el CUV (resultado del validador)", cuv_de), ("el RIPS (.json)", rips))
            if not v
        )
        raise RequierePersona(
            f"El motor no encontró {falta} de la factura" + (f". {problema}" if problema else ".")
        )
    try:
        cuv = gen.leer_cuv(gen.ruta_que_abre(Path(cuv_de)))
    except gen.DatoMalo as e:
        raise RequierePersona(str(e)) from None
    return cuv, gen.ruta_que_abre(Path(rips))


# ─── La NG de la factura ────────────────────────────────────────────────


def _lista_sin_filtro(page: Any) -> Optional[int]:
    """La lista de pendientes, sin el filtro que dejó la glosa anterior y, si se deja,
    en una sola página. Devuelve cuántas NG dice GENESIS que hay (None si no lo dice)."""
    gen.contestar_ventanas(page, [])
    if "#/notglosa" not in (page.url or ""):
        page.evaluate("location.hash = '#/notglosa'")
    with contextlib.suppress(Exception):
        volver = page.locator(gen.VOLVER_A_LA_LISTA).first
        if volver.is_visible():
            volver.click()
    with contextlib.suppress(Exception):
        filtro = page.locator(gen.LISTA_FILTRO).first
        if filtro.is_visible(timeout=2000) and filtro.input_value():
            filtro.fill("")
    if not gen._ir_a_la_lista(page):
        return 0
    total = None
    with contextlib.suppress(Exception):
        total = page.evaluate(_TODA_LA_LISTA_JS, gen.LISTA_FILAS)
        page.wait_for_timeout(300)
    return int(total) if isinstance(total, (int, float)) else None


def ngs_pendientes(page: Any) -> tuple[list[str], Optional[int]]:
    """Las NG que se ven en «Notificación Glosa», y cuántas dice GENESIS que hay."""
    total = _lista_sin_filtro(page)
    if total == 0:
        return [], 0
    filas = page.locator(gen.LISTA_FILAS)
    col = gen._columna(filas, "NUMERO NG")
    ngs: list[str] = []
    for n in range(filas.count()):
        fila = filas.nth(n)
        if not fila.is_visible():
            continue
        ng = fila.locator("td, th").nth(col).inner_text().strip()
        if ng and ng not in ngs:
            ngs.append(ng)
    return ngs, total


def _veces_en_el_detalle(page: Any, corta: str) -> int:
    """Cuántas glosas de la factura trae el detalle de la NG abierta."""
    filas = page.locator(gen.DETALLE_FILAS)
    try:
        filas.first.wait_for(state="visible", timeout=30000)
    except Exception:  # noqa: BLE001  # adorno: una NG sin detalle no trae la factura; se mira la siguiente
        return 0
    col = gen._columna(filas, "FACTURA")
    return sum(
        1
        for n in range(filas.count())
        if gen.factura_corta(filas.nth(n).locator("td, th").nth(col).inner_text()) == corta
    )


def buscar_la_ng(page: Any, factura: str) -> str:
    """La NG de «Notificación Glosa» que trae la factura (P-263: el motor no la guarda).

    La lista de pendientes no muestra la factura: se abre el detalle de cada NG y se busca
    ahí. Si la factura sale en más de una NG, dos veces en la misma, o en ninguna, no se
    escoge."""
    corta = gen.factura_corta(factura)
    ngs, total = ngs_pendientes(page)
    logger.info(f"  Busca la {corta} en las {len(ngs)} NG pendientes de GENESIS…")
    halladas: list[tuple[str, int]] = []
    for i, ng in enumerate(ngs, 1):
        if i % 10 == 0:
            logger.info(f"  … va en la NG {i} de {len(ngs)}")
        gen.fila_de_la_ng(page, ng).locator(gen.VER_DETALLE).first.click()
        veces = _veces_en_el_detalle(page, corta)
        if veces:
            halladas.append((ng, veces))
        gen._ir_a_la_lista(page)
    if not halladas:
        mas = (
            f" GENESIS dice que hay {total} y el robot solo vio {len(ngs)}: mírela usted."
            if total and total > len(ngs)
            else ""
        )
        raise RequierePersona(
            f"La {corta} no está en ninguna de las {len(ngs)} NG pendientes de «Notificación "
            f"Glosa» en GENESIS.{mas}"
        )
    if len(halladas) > 1:
        raise RequierePersona(
            f"La {corta} sale en {len(halladas)} NG pendientes "
            f"({', '.join(ng for ng, _ in halladas)}): el robot no escoge."
        )
    ng, veces = halladas[0]
    if veces > 1:
        raise RequierePersona(
            f"En la {ng} la {corta} trae {veces} glosas: el robot no escoge cuál contestar."
        )
    return ng


# ─── La sesión ──────────────────────────────────────────────────────────


def abrir_sesion(pw: Any, args: Any) -> tuple[Any, Callable[[], None]]:
    """El Chrome de GENESIS que abrió la persona (ABRIR_CHROME_GENESIS.cmd)."""
    try:
        browser = gen.conectar_a_genesis(pw, args.cdp)
    except gen.DatoMalo as e:
        raise SesionNoDisponible(str(e)) from None
    page = gen._pagina_de_genesis(browser)
    if gen.PORTAL not in (page.url or ""):
        raise SesionNoDisponible(
            f"La pestaña del Chrome de GENESIS no está en GENESIS ({page.url or 'vacía'}): "
            "entre a GENESIS con su usuario en ese Chrome y vuelva a oprimir el botón."
        )
    # El Chrome es de la persona: al terminar no se cierra.
    return page, lambda: None


# ─── Radicar una glosa ──────────────────────────────────────────────────


def _la_respuesta(page: Any, datos: dict, evidencias: Path, pdf: Path) -> gen.Respuesta:
    factura = str(datos.get("factura") or "")
    corta = gen.factura_corta(factura)
    texto, aceptado = escrito_y_aceptado(datos.get("renglones"))
    objetado = objetado_del_motor(datos)
    if aceptado > objetado:
        raise RequierePersona(
            f"Lo aceptado ({pesos(aceptado)}) pasa de lo objetado ({pesos(objetado)})."
        )
    cuv, rips = archivos_del_motor(datos)
    zip_ruta = gen.armar_zip(
        [pdf], evidencias / f"{corta}_RESPUESTA_{time.strftime('%Y%m%d_%H%M%S')}.zip"
    )
    r = gen.Respuesta(
        ng=buscar_la_ng(page, factura),
        factura=factura,
        observaciones=texto,
        cuv=cuv,
        zip=zip_ruta,
        json=rips,
        valor_aceptado=aceptado,
    )
    malos = gen.validar(r)
    if malos:
        raise RequierePersona("No se radica: " + "; ".join(malos))
    return r


def _el_valor_cuadra(page: Any, objetado: int) -> None:
    """Un solo servicio en GENESIS, y su VALOR GLOSA es lo objetado en el motor. Se mira
    antes de escribir nada en el formulario."""
    servicios = page.locator(gen.MODAL).locator(gen.FILAS_SERVICIO)
    servicios.first.wait_for(state="visible", timeout=30000)
    if servicios.count() != 1:
        raise RequierePersona(
            f"Esta glosa trae {servicios.count()} servicios en GENESIS. La v1 del robot "
            "radica las de un solo servicio; esta va a mano por ahora."
        )
    col = gen._columna(servicios, "VALOR GLOSA")
    valor = valor_de_genesis(servicios.first.locator("td, th").nth(col).inner_text())
    if valor is None:
        raise RequierePersona("No pude leer en GENESIS el valor de la glosa (VALOR GLOSA).")
    if abs(valor - objetado) > 1:
        raise RequierePersona(
            f"En GENESIS la glosa es de {pesos(valor)} y en el motor de {pesos(objetado)}: "
            "no cuadran, el robot no la radica."
        )


def _abrir_y_llenar(page: Any, r: gen.Respuesta, objetado: int) -> None:
    gen.fila_de_la_ng(page, r.ng).locator(gen.VER_DETALLE).first.click()
    try:
        fila = gen.fila_de_la_factura(page, r.factura, r.glosa)
    except gen.DatoMalo as e:
        raise RequierePersona(str(e)) from None
    fila.locator(gen.GESTIONAR).first.click()
    page.locator(gen.MODAL).first.wait_for(state="visible", timeout=30000)
    _el_valor_cuadra(page, objetado)
    try:
        gen.llenar(page, r)
    except (gen.DatoMalo, gen.PortalNoAcepto) as e:
        raise RequierePersona(str(e)) from None


def _sin_dejar_nada_lleno(page: Any, evidencias: Path, corta: str, etapa: str) -> str:
    """La foto de cómo quedó y la página recargada: el formulario lleno se pierde y
    GENESIS no guarda nada (nunca se oprimió «Guardar»)."""
    fotos: list[str] = []
    gen._foto(page, evidencias, corta, etapa, fotos)
    with contextlib.suppress(Exception):
        page.reload()
    return fotos[-1] if fotos else ""


def _la_cola() -> ColaMotor:
    token = os.environ.get("AGENTE_LOTES_TOKEN", "").strip()
    return ColaMotor(radicar.motor, token, portal=PORTAL, equipo=socket.gethostname())


def radicar(page: Any, fila: dict, avisar: Optional[Callable[[], None]] = None) -> tuple[str, str]:
    """Radica UNA glosa en GENESIS. Devuelve (la NG, la foto de lo guardado).

    Todo lo que puede fallar por los datos (la NG, el CUV, el escrito, el valor, los
    servicios) pasa antes de `avisar()`. Después de «Guardar», si la NG sigue pendiente,
    queda dudosa."""
    avisar = avisar or (lambda: None)
    factura = str(fila.get("factura") or "")
    corta = gen.factura_corta(factura)
    evidencias = Path(radicar.evidencias)
    evidencias.mkdir(parents=True, exist_ok=True)
    cola = _la_cola()
    try:
        pdf = bajar_pdf_radicable(cola, int(fila["glosa_id"]), factura, evidencias)
    finally:
        cola.cerrar()

    fotos: list[str] = []
    try:
        r = _la_respuesta(page, fila, evidencias, pdf)
        _abrir_y_llenar(page, r, objetado_del_motor(fila))
        gen._foto(page, evidencias, corta, "lleno", fotos)
    except Exception:
        foto = _sin_dejar_nada_lleno(page, evidencias, corta, "sin_guardar")
        if foto:
            logger.info(f"  Foto de cómo quedó (sin guardar): {foto}")
        raise

    avisar()  # ← desde aquí lo que pase puede quedar en GENESIS
    mensajes = gen.guardar(page)
    gen._foto(page, evidencias, corta, "guardado", fotos)
    for m in mensajes:
        logger.info(f"  GENESIS dijo: {m}")
    if gen.sigue_pendiente(page, r.ng):
        raise RuntimeError(
            f"Se le dio Guardar, pero la {r.ng} sigue en la lista de pendientes. Mírela en "
            "GENESIS antes de volver a intentarlo: radicar dos veces le hace daño al hospital."
        )
    guardado = next((f for f in fotos if f.endswith("_guardado.png")), fotos[-1] if fotos else "")
    return r.ng, guardado


radicar.evidencias = "data/evidencias_radicacion"
radicar.motor = os.environ.get("MOTOR_URL", "http://127.0.0.1:8080")


# ─── El ensayo: llena y NO guarda ───────────────────────────────────────


def lo_que_fallo_en_el_ensayo(error: BaseException, foto: str = "") -> str:
    """Una sola línea para la ventana: qué falló, sin el registro de Playwright, y que
    GENESIS no guardó nada (el ensayo nunca oprime «Guardar»)."""
    primera = next((r.strip() for r in str(error).splitlines() if r.strip()), "")
    detalle = f"{type(error).__name__}: {primera}" if primera else type(error).__name__
    return (
        f"El ensayo no terminó ({detalle[:240]}). GENESIS no guardó nada: el ensayo nunca "
        "oprime «Guardar»." + (f" Foto: {foto}" if foto else "")
    )


def ensayar(page: Any, datos: dict, evidencias: Path, pdf: Path) -> int:
    """Busca la NG, abre «Gestionar», llena el formulario, toma la foto y sale sin guardar.

    Al salir vuelve a cargar la página: el formulario lleno se pierde y GENESIS no guardó
    nada (nunca se oprime «Guardar»)."""
    corta = gen.factura_corta(str(datos.get("factura") or ""))
    try:
        r = _la_respuesta(page, datos, evidencias, pdf)
        _abrir_y_llenar(page, r, objetado_del_motor(datos))
    except RequierePersona as e:
        _sin_dejar_nada_lleno(page, evidencias, corta, "ENSAYO_no")
        logger.warning(f"\n  ✋ El robot no la radicaría solo: {e}")
        return 1
    except Exception as e:  # noqa: BLE001 — el último renglón es lo que ve la ventana
        foto = _sin_dejar_nada_lleno(page, evidencias, corta, "ENSAYO_fallo")
        logger.warning(f"\n  ✋ {lo_que_fallo_en_el_ensayo(e, foto)}")
        return 1
    foto = _sin_dejar_nada_lleno(page, evidencias, corta, "ENSAYO")
    logger.info("\n── ENSAYO TERMINADO (no se guardó nada) ──")
    logger.info(f"  Factura {corta}: {r.ng} en «Notificación Glosa».")
    logger.info(
        f"  Observaciones: {len(r.observaciones)} letras · aceptado {pesos(r.valor_aceptado)}"
    )
    logger.info(f"  CUV {r.cuv} · .json {Path(r.json).name} · .zip {Path(r.zip).name}")
    if foto:
        logger.info(f"  Así quedaría: {foto}")
    logger.info("  Listo para el piloto.")
    return 0


def correr_el_ensayo(args: Any) -> int:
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
            logger.error(f"El motor no tiene una glosa de PROTEGER con la factura {args.factura}.")
            return 1
        if datos.get("motivo"):
            logger.warning(f"  ⚠ Hoy el motor no la mandaría a radicar: {datos['motivo']}")
        pdf = bajar_pdf_radicable(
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
        finally:
            cerrar()


def main(argv: Optional[list[str]] = None) -> int:
    p = parser_comun(
        "Radicador de GENESIS (PROTEGER): busca la NG, llena «Gestionar» y guarda (piloto de 1)",
        "data/evidencias_radicacion",
    )
    p.add_argument(
        "--cdp",
        default=gen.CDP_POR_DEFECTO,
        help="El Chrome de GENESIS que abre ABRIR_CHROME_GENESIS.cmd.",
    )
    p.add_argument(
        "--ensayo",
        action="store_true",
        help="Llena «Gestionar» de UNA factura SIN guardar, toma la foto y sale.",
    )
    p.add_argument("--factura", default="", help="La factura del ensayo (ej. HUS0000574344).")
    args = p.parse_args(argv)
    radicar.evidencias = args.evidencias
    radicar.motor = args.motor
    if args.ensayo:
        if not args.factura.strip():
            sys.stderr.write("\n  [!] El ensayo necesita la factura: --factura HUS0000574344\n\n")
            return 2
        return correr_el_ensayo(args)
    return correr(PORTAL, args, abrir_sesion, radicar, avisa_el_bot=True)


if __name__ == "__main__":
    raise SystemExit(main())
