"""Radicador de SIMED — Dispensario Médico (V3, Pilar 1).

Pide una glosa al motor, la radica en el portal y devuelve el comprobante. La
conversación con el motor vive en `radicador_comun.py`; aquí solo van los pasos
propios del portal, y esos se reutilizan de `responder_glosas_simed.py`, que ya
está probado en producción.

DESDE EL 03-12-2026 ESCRIBE LA RESPUESTA (G-59). Yesid, 01-12-2026, con la
HUS0000568991 del Dispensario: «no me mande a subir nada a mano o desde otra parte
que no sea en la bandeja del motor», y pidió conectar SIMED a «Marcar radicada»
«desde principio a fin», como FOMAG. El motor le manda, de cada glosa, un renglón
por objeción con su escrito (lo mismo que se lleva «Copiar texto»), su código de
respuesta y lo aceptado (`radicacion_eps.lo_que_lleva_el_robot`). El robot:

  1. Revisa los renglones ANTES de tocar el portal. Si un renglón no tiene escrito,
     acepta plata (en el SIMED lo aceptado pide la nota crédito, y la nota la carga
     una persona) o no cabe en las 4.000 letras del SIMED, no sigue: la glosa queda
     para una persona, con el motivo.
  2. Baja del motor el PDF radicable.
  3. Abre la factura en «Respuesta Glosa Rad. WEB» y lee de la grilla cada objeción:
     su número, su «Vl Glosa Inicial» y si ya está contestada. Empareja cada una con
     un renglón del motor por el valor. Si no cuadran uno a uno, no adivina.
  4. Avisa al motor y, objeción por objeción, escribe el escrito (limpio como lo
     pide el SIMED: solo letras y números) con aceptado 0, sube el PDF y confirma.
  5. Confirma el formulario, oprime el botón verde y espera el «Registro
     completado». El pantallazo es el comprobante: el motor deja la glosa radicada.

Si el motor no manda renglones (un motor anterior al 03-12-2026), hace lo de antes:
solo oprime el botón verde de una respuesta ya cargada con responder_glosas_simed.py.

EL PILOTO ES OBLIGATORIO. Por defecto radica UNA factura y se detiene:

    py tools/radicar_glosas_simed.py                      (piloto de 1)
    py tools/radicar_glosas_simed.py --limite 20 --piloto-ok

OJO CON EL CUV. Antes de cargar notas crédito al SIMED se valida el CUV
(`tools/verificar_cuv_notas.py`). Este bot radica RESPUESTAS DE GLOSA, no notas.

CREDENCIALES: del entorno del PC (SIMED_USER y SIMED_PASSWORD), igual que el bot
de respuestas. **El motor nunca las ve.**
"""

from __future__ import annotations

import contextlib
import logging
import os
import socket
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Optional

_AQUI = Path(__file__).resolve().parent
if str(_AQUI) not in sys.path:
    sys.path.insert(0, str(_AQUI))

from _dinero import a_numero  # noqa: E402  (el lector único de pesos)
from radicador_comun import (  # noqa: E402
    ColaMotor,
    PilotoNoConfirmado,  # noqa: F401
    RequierePersona,
    SesionNoDisponible,
    bajar_pdf_radicable,
    correr,
    limite_efectivo,  # noqa: F401
    parser_comun,
)

PORTAL = "SIMED"
#: Lo más que escribe el robot en «Detalle Respuesta» (`responder_glosas_simed.MAX_DETALLE`).
MAX_DETALLE = 4000

logger = logging.getLogger("radicador")


def abrir_sesion(pw, args):
    from responder_glosas_simed import cargar_credenciales, login

    # OJO: acá NO se vuelve a exigir playwright. `radicador_comun.correr()` ya
    # importó `sync_playwright` y abrió el contexto antes de llamar a esta
    # función. Si el portal no deja entrar, `SesionNoDisponible` manda la glosa a
    # manos de una persona.
    usuario, clave = cargar_credenciales()
    navegador = pw.chromium.launch(headless=not args.con_cabeza, slow_mo=300 if args.lento else 0)
    page = navegador.new_page()
    try:
        login(page, usuario, clave)
    except Exception as e:
        navegador.close()
        raise SesionNoDisponible(f"No se pudo entrar a SIMED: {e}") from e
    return page, navegador.close


# ─── Los renglones del motor ────────────────────────────────────────────


def pesos(valor: Any) -> Optional[int]:
    """El valor en pesos enteros, o None si no se puede leer."""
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
    """Un renglón del motor, listo para el SIMED."""

    renglon: dict
    detalle: str  # el escrito limpio, como lo pide el SIMED

    @property
    def objetado(self) -> Optional[int]:
        return pesos(self.renglon.get("valor_objetado"))


def revisar_renglones(renglones: list[dict]) -> list[Escrito]:
    """Todo lo que impide radicar solo, ANTES de tocar el portal: si algo falla, la
    glosa pasa a una persona con el motivo, y en el SIMED no se escribió nada."""
    from responder_glosas_simed import sanitizar

    if not renglones:
        raise RequierePersona("El motor no tiene ningún renglón para contestar en esta glosa.")
    escritos: list[Escrito] = []
    for r in renglones:
        if r.get("motivo"):
            raise RequierePersona(
                f"El renglón {_que_renglon(r)} no se puede radicar: {r['motivo']}."
            )
        if not str(r.get("texto") or "").strip():
            raise RequierePersona(f"El renglón {_que_renglon(r)} no tiene escrito en el motor.")
        if (pesos(r.get("valor_aceptado")) or 0) > 0:
            raise RequierePersona(
                f"El renglón {_que_renglon(r)} acepta {_plata(r.get('valor_aceptado'))}. En el "
                "SIMED lo aceptado pide la nota crédito («Nota Credito Rta Glosa»), y esa la "
                "carga una persona: la radica una persona."
            )
        detalle = sanitizar(str(r["texto"]))
        if not detalle:
            raise RequierePersona(
                f"El escrito del renglón {_que_renglon(r)} queda vacío al quitarle lo que el "
                "SIMED no acepta (solo deja letras y números)."
            )
        if len(detalle) > MAX_DETALLE:
            raise RequierePersona(
                f"El escrito del renglón {_que_renglon(r)} tiene {len(detalle):,} letras y el "
                f"SIMED admite {MAX_DETALLE:,}: hay que acortarlo en el motor.".replace(",", ".")
            )
        if pesos(r.get("valor_objetado")) is None:
            raise RequierePersona(f"El renglón {_que_renglon(r)} no trae su valor objetado.")
        escritos.append(Escrito(renglon=r, detalle=detalle))
    return escritos


# ─── La grilla del SIMED ────────────────────────────────────────────────


@dataclass
class ObjecionDelSimed:
    num: int
    objetado: Optional[int]  # «Vl Glosa Inicial»; None si no se pudo leer
    contestada: bool


def leer_objeciones(page) -> list[ObjecionDelSimed]:
    """Las objeciones de la factura abierta, de todas las páginas de la grilla."""
    from responder_glosas_simed import (
        _fila_contestada,
        _ir_primera_pagina_grilla,
        _siguiente_pagina_grilla,
        objetado_de_fila,
    )

    vistas: dict[int, ObjecionDelSimed] = {}
    _ir_primera_pagina_grilla(page)
    for _ in range(12):  # hasta 12 páginas, como el bot de respuestas
        filas = page.locator("tr:has(span[id*='FCTOBJSEC'])")
        for i in range(filas.count()):
            fila = filas.nth(i)
            texto = (fila.locator("span[id*='FCTOBJSEC']").first.text_content() or "").strip()
            if not texto.isdigit() or int(texto) in vistas:
                continue
            vistas[int(texto)] = ObjecionDelSimed(
                num=int(texto),
                objetado=pesos(objetado_de_fila(fila)),
                contestada=_fila_contestada(fila),
            )
        if not _siguiente_pagina_grilla(page):
            break
    return [vistas[n] for n in sorted(vistas)]


def _lado_a_lado(objeciones: list[ObjecionDelSimed], escritos: list[Escrito]) -> str:
    """Las dos listas con su plata, para ver de un vistazo qué no cuadra."""
    simed = sum(o.objetado or 0 for o in objeciones)
    motor = sum(e.objetado or 0 for e in escritos)
    return (
        "En el SIMED: "
        + "; ".join(f"#{o.num} {_plata(o.objetado)}" for o in objeciones)
        + f" (total {_plata(simed)}). En el motor: "
        + "; ".join(_que_renglon(e.renglon) for e in escritos)
        + f" (total {_plata(motor)})."
    )


#: Cuántas maneras de repartir se miran como mucho. Con más, no se adivina.
MAXIMO_DE_MANERAS = 64


def _en_el_orden_del_motor(objeciones: list[ObjecionDelSimed], asignado: dict[int, int]) -> bool:
    """¿Las objeciones del SIMED, de la primera a la última, van con los renglones del motor
    en su mismo orden? Cada renglón toma objeciones seguidas, y nunca vuelve atrás."""
    renglones = [asignado[j] for j in sorted(asignado, key=lambda j: objeciones[j].num)]
    return all(a <= b for a, b in zip(renglones, renglones[1:]))


def _emparejar_partidas(
    objeciones: list[ObjecionDelSimed], escritos: list[Escrito]
) -> Optional[list[tuple[ObjecionDelSimed, Escrito]]]:
    """El SIMED partió renglones del motor en varias objeciones: cada objeción va con el
    renglón cuyas partes suman su valor, y lleva su mismo escrito.

    16-12-2026, HUS0000583503: el SIMED mostró 16 objeciones y el motor tenía 13
    renglones (los 13 de DGH). Solo se reparte si no queda duda:
    - hay más objeciones que renglones y los dos totales son iguales;
    - cada renglón se arma con objeciones que suman exactamente su valor;
    - hay una sola manera de repartirlas (dos renglones del mismo valor con el mismo
      escrito cuentan como uno).
    Si no, None: lo mira una persona, con las dos listas a la vista.

    17-12-2026, el ensayo de la HUS0000583503 (trabajo #74): dos renglones valían lo mismo
    ($ 1.418.516) con escritos distintos (servicios distintos), y por la plata había dos
    maneras de repartir. El motor tiene los renglones en el orden del detalle del DGH, y el
    bot de respuestas del SIMED ya usa que ese es el orden del SIMED (se comprobó con la
    HUS557907 el 14-10-2026; `responder_glosas_simed.comprobar_objetado`). Si de las maneras
    que cuadran con la plata hay una sola en ese orden, esa es. Si hay ninguna o más de
    una, no se adivina."""
    if len(objeciones) <= len(escritos):
        return None
    if any(o.objetado is None for o in objeciones) or any(e.objetado is None for e in escritos):
        return None
    if sum(o.objetado for o in objeciones) != sum(e.objetado for e in escritos):
        return None
    orden = sorted(range(len(escritos)), key=lambda i: -(escritos[i].objetado or 0))
    # Cada manera, una vez: dos renglones del mismo valor con el mismo escrito son una.
    soluciones: dict[frozenset, dict[int, int]] = {}
    pasos = [0]  # tope de la búsqueda: si se pasa, no se adivina

    def demasiado() -> bool:
        pasos[0] += 1
        return pasos[0] > 200_000

    def subconjuntos(libres: list[int], meta: int, desde: int = 0):
        # Las combinaciones de objeciones libres que suman `meta`, sin repetir.
        if meta == 0:
            yield []
            return
        for k in range(desde, len(libres)):
            if demasiado():
                return
            v = objeciones[libres[k]].objetado
            if 0 < v <= meta:
                for resto in subconjuntos(libres, meta - v, k + 1):
                    yield [libres[k], *resto]

    def repartir(paso: int, libres: list[int], asignado: dict[int, int]) -> None:
        if len(soluciones) > MAXIMO_DE_MANERAS:
            return
        if paso == len(orden):
            if not libres:
                clave = frozenset((j, escritos[i].detalle) for j, i in asignado.items())
                soluciones.setdefault(clave, dict(asignado))
            return
        i = orden[paso]
        for grupo in subconjuntos(libres, escritos[i].objetado):
            quedan = [j for j in libres if j not in grupo]
            repartir(paso + 1, quedan, {**asignado, **{j: i for j in grupo}})
            if len(soluciones) > MAXIMO_DE_MANERAS:
                return

    repartir(0, list(range(len(objeciones))), {})
    if not soluciones or len(soluciones) > MAXIMO_DE_MANERAS or pasos[0] > 200_000:
        return None
    if len(soluciones) == 1:
        una = next(iter(soluciones.values()))
    else:
        en_orden = [s for s in soluciones.values() if _en_el_orden_del_motor(objeciones, s)]
        if len(en_orden) != 1:
            return None
        una = en_orden[0]
        logger.info(
            f"  Con la plata hay {len(soluciones)} maneras de repartir las objeciones del SIMED; "
            "una sola va en el orden del motor (el del detalle del DGH, que es el del SIMED): "
            "esa es la que se usa."
        )
    return [(objeciones[j], escritos[una[j]]) for j in sorted(una, key=lambda j: objeciones[j].num)]


def emparejar(
    objeciones: list[ObjecionDelSimed], escritos: list[Escrito]
) -> list[tuple[ObjecionDelSimed, Escrito]]:
    """Cada objeción del SIMED con su renglón del motor, por el valor objetado. Si no
    cuadran uno a uno, no se adivina: `RequierePersona` con lo que no cuadró."""
    if not objeciones:
        raise RequierePersona("La grilla del SIMED no muestra objeciones para esta factura.")
    ya = [o for o in objeciones if o.contestada]
    if ya:
        raise RequierePersona(
            f"El SIMED ya tiene {len(ya)} objeción(es) contestada(s) en esta factura (la "
            f"#{ya[0].num}). El robot no escribe encima: mírela en el SIMED."
        )
    if len(objeciones) != len(escritos):
        partidas = _emparejar_partidas(objeciones, escritos)
        if partidas is not None:
            return partidas
        raise RequierePersona(
            f"El SIMED muestra {len(objeciones)} objeción(es) y el motor tiene "
            f"{len(escritos)} renglón(es) para esta factura: no se sabe qué va en cada una. "
            "Puede ser que el Dispensario juntara objeciones, o que la factura tenga otra "
            "glosa en el motor. " + _lado_a_lado(objeciones, escritos)
        )
    libres = list(range(len(escritos)))
    pares: list[tuple[ObjecionDelSimed, Escrito]] = []
    for o in objeciones:
        if o.objetado is None:
            raise RequierePersona(f"No pude leer el valor de la objeción #{o.num} en el SIMED.")
        cand = [i for i in libres if escritos[i].objetado == o.objetado]
        if not cand:
            quedan = "; ".join(_que_renglon(escritos[i].renglon) for i in libres[:4])
            raise RequierePersona(
                f"La objeción #{o.num} del SIMED ({_plata(o.objetado)}) no está entre los "
                f"renglones del motor (quedan: {quedan})."
            )
        if len({escritos[i].detalle for i in cand}) > 1:
            raise RequierePersona(
                f"Varios renglones del motor valen lo mismo que la objeción #{o.num} "
                f"({_plata(o.objetado)}) y tienen escritos distintos: no se sabe cuál va."
            )
        libres.remove(cand[0])
        pares.append((o, escritos[cand[0]]))
    return pares


# ─── Radicar una glosa (desde la cola) ──────────────────────────────────


def _la_cola() -> ColaMotor:
    token = os.environ.get("AGENTE_LOTES_TOKEN", "").strip()
    return ColaMotor(radicar.motor, token, portal=PORTAL, equipo=socket.gethostname())


def _comprobante(evidencias: Path, corta: str) -> str:
    """El pantallazo más reciente de esta factura, el que dejó `enviar_finalizar`."""
    candidatos = sorted(
        evidencias.glob(f"*{corta}*.png"), key=lambda p: p.stat().st_mtime, reverse=True
    )
    return str(candidatos[0]) if candidatos else ""


def _enviar(page, corta: str, evidencias: Path) -> None:
    """El botón verde. Solo «OK» es el «Registro completado» del portal: lo demás deja
    la glosa dudosa, y la mira una persona (A2, 27-11-2026)."""
    from responder_glosas_simed import enviar_finalizar

    resultado = enviar_finalizar(page, corta, evidencias)
    if resultado != "OK":
        raise RuntimeError(f"El portal no confirmó el envío ({resultado}).")


def _abrir_la_factura(page, corta: str) -> None:
    """«Respuesta Glosa Rad. WEB» → la factura → su grilla de objeciones. Si el SIMED dice
    que no está pendiente, la radica una persona: puede que ya la hayan enviado."""
    from responder_glosas_simed import (
        FacturaNoPendiente,
        abrir_factura,
        filtrar_por_factura,
        ir_a_respuesta_glosa_web,
    )

    ir_a_respuesta_glosa_web(page)
    filtrar_por_factura(page, corta)
    try:
        abrir_factura(page, corta)
    except FacturaNoPendiente as e:
        raise RequierePersona(
            f"La factura no está pendiente en el SIMED ({e}). Puede que ya se haya enviado: "
            "mírela en el SIMED."
        ) from e


def _abrir_y_llenar(page, objecion: ObjecionDelSimed, escrito: Escrito):
    """Abre la ventana de la objeción y escribe la respuesta, sin confirmar. Lo que el
    SIMED muestra distinto de lo esperado (otro valor, la objeción que no está, el texto
    que el portal corta) no se reintenta: la mira una persona, con el motivo."""
    from responder_glosas_simed import (
        ObjecionNoCuadra,
        ObjecionNoEnGrilla,
        TextoCortado,
        _cerrar_popup_forzado,
        abrir_modal_objecion,
        llenar_informacion_glosa,
    )

    try:
        ctx = abrir_modal_objecion(page, objecion.num, False, objetado=objecion.objetado)
        if ctx == "YA_CONTESTADA":
            raise RequierePersona(
                f"La objeción #{objecion.num} apareció contestada mientras el robot trabajaba."
            )
        llenar_informacion_glosa(ctx, page, 0, escrito.detalle)
    except (ObjecionNoCuadra, ObjecionNoEnGrilla, TextoCortado) as e:
        with contextlib.suppress(Exception):
            _cerrar_popup_forzado(page)  # sin «Confirmar»: lo escrito no queda
        raise RequierePersona(f"Objeción #{objecion.num}: {e}") from e
    return ctx


def radicar(page, fila: dict, avisar: Optional[Callable[[], None]] = None) -> tuple[str, str]:
    """Escribe y envía la respuesta de UNA glosa en el SIMED. Devuelve (radicado,
    pantallazo). Lo que puede fallar por los datos pasa antes de `avisar()`."""
    from responder_glosas_simed import (
        abrir_factura,
        confirmar_form_principal,
        confirmar_modal,
        normalizar_factura,
        subir_soportes_modal,
    )

    avisar = avisar or (lambda: None)
    factura = str(fila.get("factura") or "")
    corta = normalizar_factura(factura)
    evidencias = Path(radicar.evidencias)
    evidencias.mkdir(parents=True, exist_ok=True)

    renglones = fila.get("renglones")
    if renglones is None:
        # Un motor anterior al 03-12-2026: la respuesta ya la cargó el bot de
        # respuestas; aquí solo se cierra con el botón verde.
        abrir_factura(page, corta)
        avisar()
        _enviar(page, corta, evidencias)
        return f"SIMED-{corta}", _comprobante(evidencias, corta)

    escritos = revisar_renglones(renglones)
    cola = _la_cola()
    try:
        pdf = bajar_pdf_radicable(cola, int(fila["glosa_id"]), factura, evidencias)
    finally:
        cola.cerrar()

    _abrir_la_factura(page, corta)
    pares = emparejar(leer_objeciones(page), escritos)
    logger.info(f"  {len(pares)} objeción(es) del SIMED, todas con su respuesta en el motor.")

    for n, (objecion, escrito) in enumerate(pares, start=1):
        ctx = _abrir_y_llenar(page, objecion, escrito)
        avisar()  # ← lo siguiente ya queda en el SIMED
        motivo = subir_soportes_modal(ctx, page, [pdf])
        confirmar_modal(ctx, page)
        if motivo:
            raise RuntimeError(
                f"No se pudo confirmar que subiera el PDF de la objeción #{objecion.num} "
                f"({motivo}): mírela en el SIMED."
            )
        logger.info(f"    objeción {n}/{len(pares)} (#{objecion.num}) contestada")

    try:
        confirmar_form_principal(page)
    except Exception as e:  # noqa: BLE001 — igual que el bot de respuestas
        logger.warning(f"  (Confirmar del form principal no aplicó: {e})")
    _enviar(page, corta, evidencias)
    return f"SIMED-{corta}", _comprobante(evidencias, corta)


radicar.evidencias = "data/evidencias_radicacion"
radicar.motor = os.environ.get("MOTOR_URL", "http://127.0.0.1:8080")


# ─── El ensayo: llena y NO guarda ───────────────────────────────────────


def ensayar(page, datos: dict, evidencias: Path) -> int:
    """Hace lo mismo que el robot hasta antes de guardar y sale sin confirmar nada.

    Revisa los renglones, abre la factura, empareja las objeciones y llena la primera
    en su ventana. Toma el pantallazo, la cierra sin «Confirmar» y vuelve a leer la
    grilla para comprobar que el SIMED no guardó nada."""
    from responder_glosas_simed import (
        _cerrar_popup_forzado,
        _screenshot_evidencia,
        normalizar_factura,
    )

    factura = str(datos.get("factura") or "")
    corta = normalizar_factura(factura)
    evidencias.mkdir(parents=True, exist_ok=True)
    escritos = revisar_renglones(datos.get("renglones") or [])
    _abrir_la_factura(page, corta)
    pares = emparejar(leer_objeciones(page), escritos)
    lo_que_va = [
        f"ENSAYO del robot de SIMED · factura {factura}",
        "Esto es lo que el robot escribiría en el SIMED, con aceptado 0 y el PDF radicable. "
        "No se guardó nada.",
        "",
    ]
    for objecion, escrito in pares:
        lo_que_va += [
            f"── Objeción #{objecion.num} ({_plata(objecion.objetado)}) ← renglón "
            f"{_que_renglon(escrito.renglon)} · {len(escrito.detalle)} letras",
            escrito.detalle,
            "",
        ]
    primera, escrito = pares[0]
    _abrir_y_llenar(page, primera, escrito)
    lleno = _screenshot_evidencia(page, corta, evidencias, "ENSAYO")
    _cerrar_popup_forzado(page)  # sin «Confirmar»: no se guarda
    page.wait_for_timeout(800)
    textos = evidencias / f"ENSAYO_SIMED_{corta}_lo_que_va.txt"
    textos.parent.mkdir(parents=True, exist_ok=True)
    textos.write_text("\n".join(lo_que_va), encoding="utf-8")

    _abrir_la_factura(page, corta)
    quedo = [o for o in leer_objeciones(page) if o.contestada]

    logger.info("\n── ENSAYO TERMINADO (no se guardó nada) ──")
    logger.info(f"  Factura {factura}: {len(pares)} objeción(es), todas con su respuesta.")
    if lleno:
        logger.info(f"  Así quedaría la objeción #{primera.num}: {lleno}")
    logger.info(f"  Lo que va en cada objeción, con el escrito entero: {textos}")
    if quedo:
        logger.warning(
            f"  ⚠ OJO: al volver, el SIMED muestra {len(quedo)} objeción(es) contestada(s) sin "
            "haber oprimido «Confirmar». Avísele a Claude antes del piloto."
        )
        return 1
    logger.info("  Al volver a abrirla, el SIMED no tenía nada guardado. Listo para el piloto.")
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
            logger.error(
                f"El motor no tiene una glosa del Dispensario con la factura {args.factura}."
            )
            return 1
        if datos.get("motivo"):
            logger.warning(f"  ⚠ Hoy el motor no la mandaría a radicar: {datos['motivo']}")
        pdf = bajar_pdf_radicable(
            cola, int(datos["glosa_id"]), str(datos.get("factura") or ""), evidencias
        )
        logger.info(f"  El PDF que se subiría: {pdf}")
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
            primera = next((r.strip() for r in str(e).splitlines() if r.strip()), "")
            logger.warning(
                f"\n  ✋ El ensayo no terminó ({type(e).__name__}: {primera[:240]}). El SIMED no "
                "guardó nada: el ensayo nunca oprime «Confirmar» ni el botón verde."
            )
            return 1
        finally:
            cerrar()


def main(argv=None) -> int:
    p = parser_comun(
        "Radicador de SIMED / Dispensario: escribe la respuesta y la envía (piloto de 1)",
        "data/evidencias_radicacion",
    )
    p.add_argument(
        "--ensayo",
        action="store_true",
        help="Llena la primera objeción de UNA factura SIN guardar, toma el pantallazo y sale.",
    )
    p.add_argument("--factura", default="", help="La factura del ensayo (ej. HUS0000568991).")
    args = p.parse_args(argv)
    radicar.evidencias = args.evidencias
    radicar.motor = args.motor
    if args.ensayo:
        if not args.factura.strip():
            sys.stderr.write("\n  [!] El ensayo necesita la factura: --factura HUS0000568991\n\n")
            return 2
        return correr_el_ensayo(args)
    return correr(PORTAL, args, abrir_sesion, radicar, avisa_el_bot=True)


if __name__ == "__main__":
    raise SystemExit(main())
