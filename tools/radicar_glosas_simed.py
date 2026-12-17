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
     un renglón del motor por el valor. Si dos renglones valen lo mismo y tienen
     escritos distintos, cada uno va en su lugar, pero solo si toda la plata cuadra en
     el orden del motor (el del detalle del DGH, que es el del SIMED). Si no cuadran,
     no adivina.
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
import re
import socket
import sys
import time
import unicodedata
from dataclasses import dataclass, field, replace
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
    #: Lo que dice su renglón de la grilla, todas las columnas, y si hizo falta, su
    #: ventana. 17-12-2026, HUS0000582761: de ahí sale el servicio de la objeción.
    texto: str = field(default="", compare=False)


def _texto_de(elemento) -> str:
    """El texto que se ve en un renglón de la grilla, en una sola línea."""
    try:
        return re.sub(r"\s+", " ", elemento.inner_text(timeout=2000) or "").strip()
    except Exception:
        # adorno: si falla, no pasa nada (sin el texto no se sabe el servicio y no se adivina)
        return ""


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
                texto=_texto_de(fila),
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


def _en_su_lugar(
    objeciones: list[ObjecionDelSimed], escritos: list[Escrito]
) -> Optional[list[tuple[ObjecionDelSimed, Escrito]]]:
    """Cada objeción con el renglón de su mismo lugar, si toda la plata cuadra así: la
    primera objeción del SIMED vale lo del primer renglón del motor, la segunda lo del
    segundo, y así hasta la última. Si un solo valor no cuadra, None."""
    if len(objeciones) != len(escritos):
        return None
    ordenadas = sorted(objeciones, key=lambda o: o.num)
    if any(o.objetado is None or o.objetado != e.objetado for o, e in zip(ordenadas, escritos)):
        return None
    return list(zip(ordenadas, escritos))


# ─── Por el servicio ────────────────────────────────────────────────────
#
# 17-12-2026, HUS0000582761 (trabajo de las 11:4x): el SIMED mostró 96 objeciones y el
# motor tenía los 36 renglones del DGH. La plata cuadra por servicio y no por renglón: la
# terapia respiratoria (939403) son 47 objeciones de $ 8.549 en el SIMED ($ 401.803) y
# 12 renglones en el DGH (11 de $ 35.951 y 1 de $ 6.342). Ninguna suma de objeciones da
# $ 35.951, así que por la plata no se puede repartir, y tres terapias valen $ 8.549
# cada objeción. Lo que dice de qué servicio es cada objeción es el servicio mismo, que
# el SIMED muestra en su renglón o en su ventana. El 11-11 (HUS0000568589) ya había
# pasado lo mismo con dos hemocultivos: «cada objeción del SIMED lleva el texto de la
# del DGH de donde sale su valor».


def _sin_tildes(texto: Any) -> str:
    t = unicodedata.normalize("NFKD", str(texto or ""))
    return "".join(c for c in t if not unicodedata.combining(c)).upper()


def _codigo_base(codigo: Any) -> str:
    """«890444H» y «890444» son el mismo servicio: el HUS le pone una H a sus códigos
    propios. Sin puntos ni espacios, en mayúsculas."""
    c = re.sub(r"[^A-Z0-9]", "", _sin_tildes(codigo))
    if len(c) >= 6 and c.endswith("H") and any(ch.isdigit() for ch in c[:-1]):
        c = c[:-1]
    return c


def _codigos_en(texto: str) -> set[str]:
    """Las palabras de un texto que pueden ser un código de servicio: letras y números,
    con algún dígito y de 5 caracteres o más («939403», «890444H», «110A01»). Solo se
    comparan con los códigos del motor, así que una cifra suelta no estorba."""
    salida: set[str] = set()
    for palabra in re.findall(r"[A-Z0-9]+(?:[.\-][A-Z0-9]+)*", _sin_tildes(texto)):
        limpia = re.sub(r"[.\-]", "", palabra)
        if len(limpia) >= 5 and any(ch.isdigit() for ch in limpia):
            salida.add(_codigo_base(limpia))
    return salida


def _palabras(texto: Any) -> str:
    return " ".join(re.findall(r"[A-Z0-9]+", _sin_tildes(texto)))


#: Un nombre de servicio más corto no se busca en lo que muestra el SIMED («IONOGRAMA»
#: sí; «CONSULTA» no alcanza a decir cuál).
LETRAS_DEL_NOMBRE = 9


@dataclass
class _Servicio:
    """Los renglones del motor que llevan el mismo escrito, con sus códigos y nombres."""

    escritos: list[Escrito]
    codigos: set[str]
    nombres: set[str]
    #: Los códigos de glosa de sus renglones («CL0101», «TA0101»).
    glosas: set[str] = field(default_factory=set)

    @property
    def total(self) -> int:
        return sum(e.objetado or 0 for e in self.escritos)

    def nombre(self) -> str:
        r = self.escritos[0].renglon
        return str(r.get("servicio") or r.get("descripcion") or _que_renglon(r)).strip()


def _servicios(escritos: list[Escrito]) -> list[_Servicio]:
    """Los renglones del motor juntados por escrito, en el orden del motor."""
    por_escrito: dict[str, _Servicio] = {}
    for e in escritos:
        s = por_escrito.setdefault(e.detalle, _Servicio([], set(), set()))
        s.escritos.append(e)
        glosa = _codigo_base(e.renglon.get("codigo_glosa") or "")
        if re.fullmatch(r"[A-Z]{2}\d{4}", glosa):
            s.glosas.add(glosa)
        codigo = _codigo_base(e.renglon.get("servicio") or "")
        if len(codigo) >= 5:
            s.codigos.add(codigo)
        nombre = _palabras(e.renglon.get("descripcion") or "")
        if len(nombre) >= LETRAS_DEL_NOMBRE:
            s.nombres.add(nombre)
    return list(por_escrito.values())


def _glosas_en(texto: str) -> set[str]:
    """Los códigos de glosa de un texto, juntos o separados: «CL0101», «CL01 01»."""
    return {
        f"{a}{b}{c}"
        for a, b, c in re.findall(r"\b([A-Z]{2})\s?(\d{2})\s?(\d{2})\b", _sin_tildes(texto))
    }


def _de_que_servicio(objecion: ObjecionDelSimed, servicios: list[_Servicio]) -> list[int]:
    """Los servicios del motor que nombra lo que el SIMED muestra de la objeción.

    - Por el código del servicio; si ningún código está, por el nombre completo.
    - Si el mismo servicio tiene dos glosas con escritos distintos (la HUS0000582761: la
      UCI 110A01 con una CL0101 y una TA0101), por el código de la glosa, y si no se ve,
      por el renglón del motor que vale lo mismo que la objeción. Que la plata de cada
      servicio cuadre al peso lo mira después `_por_servicio`."""
    codigos = _codigos_en(objecion.texto)
    cuales = [i for i, s in enumerate(servicios) if s.codigos & codigos]
    if not cuales:
        palabras = f" {_palabras(objecion.texto)} "
        cuales = [
            i for i, s in enumerate(servicios) if any(f" {n} " in palabras for n in s.nombres)
        ]
    if len(cuales) > 1:
        glosas = _glosas_en(objecion.texto)
        con_su_glosa = [i for i in cuales if servicios[i].glosas & glosas]
        if con_su_glosa:
            cuales = con_su_glosa
    if len(cuales) > 1 and objecion.objetado is not None:
        del_mismo_valor = [
            i for i in cuales if any(e.objetado == objecion.objetado for e in servicios[i].escritos)
        ]
        if len(del_mismo_valor) == 1:
            cuales = del_mismo_valor
    return cuales


#: Cuántas objeciones sin servicio se reparten por la plata que les falta a los servicios.
#: Con más, no se adivina.
MAXIMO_SIN_SERVICIO = 6


def _por_lo_que_falta(
    objeciones: list[ObjecionDelSimed],
    servicios: list[_Servicio],
    de: dict[int, int],
    sueltas: list[int],
) -> Optional[dict[int, int]]:
    """Las objeciones que no dejaron ver su servicio, cada una con el servicio al que le
    falta justo su plata. Solo si hay una sola manera de repartirlas y cada servicio queda
    al peso; si no, None.

    17-12-2026, HUS0000582761 (trabajo de las 13:10): el robot leyó las 96 ventanas y 95
    dijeron su servicio, con la plata de cada uno al peso. La #1 ($ 1.369.390) no lo dijo,
    y era justo lo que le faltaba a la CL0101 de la UCI ($ 1.369.390)."""
    if not sueltas or len(sueltas) > MAXIMO_SIN_SERVICIO:
        return None
    falta: dict[int, int] = {}
    for i, s in enumerate(servicios):
        puesto = sum(objeciones[j].objetado or 0 for j, k in de.items() if k == i)
        if puesto > s.total:
            return None  # a este servicio ya le sobra plata: algo no cuadra
        if puesto < s.total:
            falta[i] = s.total - puesto
    maneras: list[dict[int, int]] = []

    def repartir(n: int, asignado: dict[int, int]) -> None:
        if len(maneras) > 1:
            return
        if n == len(sueltas):
            if all(v == 0 for v in falta.values()):
                maneras.append(dict(asignado))
            return
        j = sueltas[n]
        valor = objeciones[j].objetado or 0
        for i in list(falta):
            if 0 < valor <= falta[i]:
                falta[i] -= valor
                asignado[j] = i
                repartir(n + 1, asignado)
                falta[i] += valor
                del asignado[j]

    repartir(0, {})
    return maneras[0] if len(maneras) == 1 else None


def _por_servicio(
    objeciones: list[ObjecionDelSimed], escritos: list[Escrito]
) -> tuple[Optional[list[tuple[ObjecionDelSimed, Escrito]]], str]:
    """Cada objeción con el escrito de su servicio, y por qué no si no se puede.

    Solo se empareja si no queda duda:
    - cada objeción nombra un solo servicio del motor (su código o su nombre completo);
    - en cada servicio, lo que suman sus objeciones en el SIMED es lo que suman sus
      renglones en el motor, al peso.
    Si no, (None, el motivo)."""
    if any(o.objetado is None for o in objeciones) or any(e.objetado is None for e in escritos):
        return None, ""
    servicios = _servicios(escritos)
    if not any(s.codigos or s.nombres for s in servicios):
        return None, "El motor no tiene el servicio de sus renglones."
    if not any(o.texto for o in objeciones):
        return None, "El robot no pudo leer lo que dice cada objeción en el SIMED."
    de: dict[int, int] = {}
    sin_servicio: list[int] = []
    for j, o in enumerate(objeciones):
        cuales = _de_que_servicio(o, servicios)
        if len(cuales) == 1:
            de[j] = cuales[0]
        elif not cuales:
            sin_servicio.append(o.num)
        else:
            nombres = ", ".join(servicios[i].nombre() for i in cuales)
            return None, f"La objeción #{o.num} nombra varios servicios del motor ({nombres})."
    if len(sin_servicio) == len(objeciones):
        return None, "El SIMED no deja ver de qué servicio es cada objeción."
    if sin_servicio:
        sueltas = [j for j, o in enumerate(objeciones) if o.num in sin_servicio]
        por_lo_que_falta = _por_lo_que_falta(objeciones, servicios, de, sueltas)
        if por_lo_que_falta is None:
            muestra = ", #".join(map(str, sin_servicio[:8]))
            return None, (
                f"De {len(sin_servicio)} objeción(es) no se ve el servicio (#{muestra}"
                + ("…" if len(sin_servicio) > 8 else "")
                + "), y la plata que les falta a los servicios no dice de cuál es."
            )
        de.update(por_lo_que_falta)
        logger.info(
            "  De "
            + ", ".join(
                f"la #{objeciones[j].num} ({_plata(objeciones[j].objetado)})"
                for j in sorted(por_lo_que_falta, key=lambda j: objeciones[j].num)
            )
            + " no se vio el servicio: es la plata que le faltaba, al peso, a "
            + ", ".join(sorted({servicios[i].nombre() for i in por_lo_que_falta.values()}))
            + "."
        )
    for i, s in enumerate(servicios):
        simed = sum(objeciones[j].objetado or 0 for j, k in de.items() if k == i)
        if simed != s.total:
            return None, (
                f"En el servicio {s.nombre()} el SIMED suma {_plata(simed)} y el motor "
                f"{_plata(s.total)}."
            )
    orden = sorted(de, key=lambda j: objeciones[j].num)
    return [(objeciones[j], servicios[de[j]].escritos[0]) for j in orden], ""


def emparejar(
    objeciones: list[ObjecionDelSimed], escritos: list[Escrito]
) -> list[tuple[ObjecionDelSimed, Escrito]]:
    """Cada objeción del SIMED con su renglón del motor, por el valor objetado. Si no
    cuadran uno a uno, no se adivina: `RequierePersona` con lo que no cuadró.

    17-12-2026 (lo propuso Claude, G-75): si dos renglones valen lo mismo y tienen
    escritos distintos, por la plata no se sabe cuál va en cada objeción. Si toda la plata
    cuadra en el orden del motor (la primera objeción vale lo del primer renglón, y así
    hasta la última), cada objeción va con el renglón de su lugar. Ese orden es el del
    detalle del DGH, el mismo del SIMED: lo usa el bot de respuestas, que compara cada
    valor antes de contestar (`responder_glosas_simed.comprobar_objetado`), y lo usa
    `_emparejar_partidas` desde el ensayo de la HUS0000583503. Si un solo valor no cuadra
    en su lugar, no se adivina."""
    if not objeciones:
        raise RequierePersona("La grilla del SIMED no muestra objeciones para esta factura.")
    # 17-12-2026, HUS0000582761: lo primero es el servicio que el SIMED muestra de cada
    # objeción. Si nombra uno solo del motor y la plata de cada servicio cuadra al peso,
    # no hay que adivinar nada (`_por_servicio`).
    por_servicio, por_que_no = _por_servicio(objeciones, escritos)
    if por_servicio is not None:
        logger.info(
            f"  Cada una de las {len(objeciones)} objeción(es) del SIMED va con el escrito de "
            "su servicio, y la plata de cada servicio cuadra al peso con el motor."
        )
        return por_servicio
    # 17-12-2026: las que el SIMED ya tiene contestadas también se emparejan. Al
    # abrirlas, el robot mira que tengan el escrito del motor (`_abrir_la_contestada`):
    # si tienen otro, no escribe encima.
    if len(objeciones) != len(escritos):
        partidas = _emparejar_partidas(objeciones, escritos)
        if partidas is not None:
            return partidas
        raise RequierePersona(
            f"El SIMED muestra {len(objeciones)} objeción(es) y el motor tiene "
            f"{len(escritos)} renglón(es) para esta factura: no se sabe qué va en cada una. "
            + (f"Por el servicio tampoco: {por_que_no} " if por_que_no else "")
            + "Puede ser que el Dispensario juntara objeciones, o que la factura tenga otra "
            "glosa en el motor. " + _lado_a_lado(objeciones, escritos)
        )
    for o in objeciones:
        if o.objetado is None:
            raise RequierePersona(f"No pude leer el valor de la objeción #{o.num} en el SIMED.")
    libres = list(range(len(escritos)))
    pares: list[tuple[ObjecionDelSimed, Escrito]] = []
    for o in objeciones:
        cand = [i for i in libres if escritos[i].objetado == o.objetado]
        if not cand:
            quedan = "; ".join(_que_renglon(escritos[i].renglon) for i in libres[:4])
            raise RequierePersona(
                f"La objeción #{o.num} del SIMED ({_plata(o.objetado)}) no está entre los "
                f"renglones del motor (quedan: {quedan})."
            )
        if len({escritos[i].detalle for i in cand}) > 1:
            en_su_lugar = _en_su_lugar(objeciones, escritos)
            if en_su_lugar is None:
                raise RequierePersona(
                    f"Varios renglones del motor valen lo mismo que la objeción #{o.num} "
                    f"({_plata(o.objetado)}) y tienen escritos distintos, y la plata no "
                    "cuadra en el orden del motor: no se sabe cuál va. "
                    + _lado_a_lado(objeciones, escritos)
                )
            # Hasta aquí cada objeción tomó el renglón de su lugar: con la plata en orden,
            # el primer renglón libre de ese valor es el de su lugar.
            logger.info(
                f"  Varios renglones del motor valen lo mismo que la objeción #{o.num} "
                f"({_plata(o.objetado)}) y tienen escritos distintos. Toda la plata cuadra "
                "en el orden del motor (el del detalle del DGH, que es el del SIMED): cada "
                "objeción va con el renglón de su lugar."
            )
            return en_su_lugar
        libres.remove(cand[0])
        pares.append((o, escritos[cand[0]]))
    return pares


# ─── El PDF en «Soportes» ───────────────────────────────────────────────
#
# 17-12-2026, HUS0000583503 (trabajo #76): en la objeción #1 el robot puso el PDF en el
# campo de archivos y oprimió «Iniciar subida» al segundo. El botón no se dejó oprimir
# en 5 segundos, y aun así el robot oprimió «Confirmar»: la objeción pudo quedar
# contestada sin el PDF. El robot de las notas (`cargar_soportes_simed.py`) sube bien en
# ese mismo cargador del SIMED (el de jQuery: «Agregar archivos… / Iniciar subida»)
# porque espera cada paso: que el cargador esté, que el archivo entre a la cola
# («template-upload») y que quede subido («template-download»). Aquí se hace igual. Si
# el PDF no sube, la objeción NO se confirma: la ventana se cierra sin guardar y el
# motivo dice lo que mostraba el cargador.

#: Segundos para que aparezca el cargador, para que el archivo entre a la cola y para
#: que termine de subir.
ESPERA_DEL_CARGADOR = 15
ESPERA_DE_LA_COLA = 15
ESPERA_DE_LA_SUBIDA = 90


class NoSubioElPdf(RuntimeError):
    """El PDF no quedó subido en «Soportes». El mensaje dice lo que mostró el cargador."""


def _el_cargador(page, ctx, segundos: float = ESPERA_DEL_CARGADOR):
    """El marco del cargador de soportes y su campo de archivos, o (None, None).

    El campo se busca en el MISMO marco de la barra «Agregar archivos… / Iniciar subida»,
    y solo cuando esa barra se ve: un campo de archivos de otra parte de la página no
    llega a la cola del cargador."""
    fin = time.monotonic() + segundos
    while True:
        for marco in [ctx] + [f for f in page.frames if f is not ctx]:
            try:
                barra = marco.locator(".fileupload-buttonbar")
                campo = marco.locator(".fileupload-buttonbar input[type='file']")
                if not campo.count():
                    campo = marco.locator("input[type='file']")
                if barra.count() and campo.count() and barra.first.is_visible():
                    return marco, campo.first
            except Exception:  # noqa: BLE001  # adorno: un marco que se cerró no tiene el cargador; se mira el siguiente
                continue
        if time.monotonic() >= fin:
            return None, None
        page.wait_for_timeout(500)


def _lo_que_muestra(marco) -> str:
    """El texto del cargador en un renglón, para el motivo (sin pasarse de largo)."""
    from cargar_soportes_simed import _texto_iframe

    texto = " ".join(_texto_iframe(marco).split())
    return texto[:300] + ("…" if len(texto) > 300 else "")


def _en_la_cola(marco, pdf: Path) -> tuple[bool, bool]:
    """(en la cola, ya subido) del PDF, según los renglones del cargador."""
    from cargar_soportes_simed import _filas_de_la_cola, estado_de_la_cola

    en_cola, subidos = estado_de_la_cola(_filas_de_la_cola(marco), [pdf])
    return bool(en_cola), bool(subidos)


def _el_error(marco, pdf: Path) -> str:
    """Lo que el cargador dice junto al PDF si no lo aceptó («Error…», «no permitido»…)."""
    from cargar_soportes_simed import _texto_iframe, errores_de_subida

    return errores_de_subida(_texto_iframe(marco), [pdf]).get(pdf.name, "")


def _ya_estaba(marco, pdf: Path) -> bool:
    """¿La objeción ya tiene el PDF «Activo» en la tabla de lo subido?"""
    from cargar_soportes_simed import _texto_iframe, soportes_que_faltan

    return not soportes_que_faltan(_texto_iframe(marco), [pdf])


def subir_el_pdf(page, ctx, pdf: Path, *, solo_a_la_cola: bool = False) -> str:
    """Sube el PDF en «Soportes» de la objeción abierta y espera verlo subido.

    Devuelve «ya estaba» (la objeción ya lo tenía «Activo»), «subido» o, con
    `solo_a_la_cola` (el ensayo), «en la cola»: el cargador lo tomó y no se oprimió
    «Iniciar subida». Si no, `NoSubioElPdf` con lo que mostró el cargador. Nada de esto
    guarda la objeción: lo subido queda «Activo» solo con el «Confirmar» de la ventana."""
    from cargar_soportes_simed import _iniciar_subida
    from responder_glosas_simed import _clic_tab

    _clic_tab(ctx, page, "Soportes")
    marco, campo = _el_cargador(page, ctx)
    if marco is None:
        raise NoSubioElPdf(
            f"en «Soportes» no apareció el cargador de archivos en {ESPERA_DEL_CARGADOR} s"
        )
    if _ya_estaba(marco, pdf):
        logger.info(f"    El PDF {pdf.name} ya estaba «Activo» en Soportes: no se sube otra vez.")
        return "ya estaba"

    campo.set_input_files(str(pdf))
    logger.info(f"    PDF puesto en el cargador: {pdf.name}")
    puesto_otra_vez = False
    fin = time.monotonic() + ESPERA_DE_LA_COLA
    while True:
        en_cola, subido = _en_la_cola(marco, pdf)
        if en_cola or subido:
            break
        error = _el_error(marco, pdf)
        if error:
            raise NoSubioElPdf(f"el cargador no aceptó {pdf.name}: «{error}»")
        if time.monotonic() >= fin:
            if puesto_otra_vez:
                raise NoSubioElPdf(
                    f"el cargador no tomó {pdf.name} (no salió en su lista). Mostraba: "
                    f"«{_lo_que_muestra(marco)}»"
                )
            # El cargador de jQuery cambia su campo de archivos después de cada uno: se
            # vuelve a buscar. Y se vacía antes de ponerlo otra vez: el navegador no
            # avisa del cambio si se pone el mismo archivo que ya tiene (con Horus
            # pasó lo mismo el 17-12-2026), y el cargador no lo recibe.
            puesto_otra_vez = True
            _, campo = _el_cargador(page, ctx, segundos=3)
            if campo is not None:
                campo.set_input_files([])
                campo.set_input_files(str(pdf))
                logger.info(f"    El cargador no lo mostraba: puse {pdf.name} otra vez.")
            fin = time.monotonic() + ESPERA_DE_LA_COLA
        page.wait_for_timeout(500)
    if solo_a_la_cola:
        return "en la cola"

    fin = time.monotonic() + ESPERA_DE_LA_SUBIDA
    ultimo_clic = None
    while True:
        en_cola, subido = _en_la_cola(marco, pdf)
        if subido:
            logger.info(f"    PDF subido: {pdf.name}")
            return "subido"
        error = _el_error(marco, pdf)
        if error:
            raise NoSubioElPdf(f"el SIMED no aceptó {pdf.name}: «{error}»")
        ahora = time.monotonic()
        if en_cola and (ultimo_clic is None or ahora - ultimo_clic >= 10):
            # Como el robot de las notas: si al rato sigue en la cola, otro clic.
            _iniciar_subida(marco)
            ultimo_clic = ahora
        if ahora >= fin:
            raise NoSubioElPdf(
                f"{pdf.name} no terminó de subir en {ESPERA_DE_LA_SUBIDA} s. El cargador "
                f"mostraba: «{_lo_que_muestra(marco)}»"
            )
        page.wait_for_timeout(500)


# ─── Una objeción que el SIMED ya tiene contestada ──────────────────────


def _sin_espacios_de_mas(texto: str) -> str:
    return re.sub(r"\s+", " ", str(texto or "")).strip().upper()


def lo_que_tiene_el_simed(ctx, page) -> tuple[str, Optional[int]]:
    """(el escrito, lo aceptado) que el SIMED tiene guardados en la objeción abierta."""
    from responder_glosas_simed import _clic_tab, _primer_visible

    _clic_tab(ctx, page, "Información Glosa", marcador="textarea")
    texto = ""
    area = _primer_visible(ctx, "textarea[name*='DETALLE' i], textarea[id*='DETALLE' i], textarea")
    if area is not None:
        with contextlib.suppress(Exception):
            texto = area.input_value() or ""
    aceptado: Optional[int] = None
    campo = _primer_visible(ctx, "input[name*='ACEPTADO' i], input[id*='ACEPTADO' i]")
    if campo is not None:
        with contextlib.suppress(Exception):
            # «5.000,00» o «0,00»: el lector único de pesos, no float().
            numero = a_numero(str(campo.input_value() or "0"))
            aceptado = int(round(numero)) if numero is not None else None
    return texto, aceptado


def es_la_del_motor(texto: str, aceptado: Optional[int], escrito: Escrito) -> bool:
    """¿Lo que tiene el SIMED es el escrito del motor, con $ 0 aceptado?

    17-12-2026, HUS0000583503: el robot contestó la objeción #1 y se detuvo. Al volver,
    el robot retoma desde ahí, pero solo con las objeciones que tienen el escrito del
    motor. Una con otro escrito, o con plata aceptada, la contestó una persona: el robot
    no escribe encima."""
    return (aceptado or 0) == 0 and _sin_espacios_de_mas(texto) == _sin_espacios_de_mas(
        escrito.detalle
    )


# ─── Lo que dice la ventana de cada objeción ────────────────────────────
#
# 17-12-2026, HUS0000582761: si la grilla no deja ver el servicio de cada objeción y
# por la plata no se puede repartir, el robot abre la ventana de cada una SIN escribir
# nada, lee lo que dice de la glosa y la cierra sin «Confirmar» (como hace con las ya
# contestadas, `_abrir_la_contestada`). Lo leído no incluye lo que hay en los campos
# para escribir: solo los rótulos y los datos de la glosa.

#: El texto de la ventana, sin lo escrito en los campos de respuesta (ni scripts).
_SOLO_LO_QUE_SE_LEE = """el => {
  const doc = el.ownerDocument;
  const salida = [];
  const w = doc.createTreeWalker(el, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = w.nextNode())) {
    const p = n.parentElement;
    if (p && p.closest('textarea,script,style,select,noscript')) continue;
    const t = (n.nodeValue || '').trim();
    if (t) salida.push(t);
  }
  el.querySelectorAll('input').forEach(i => {
    if ((i.readOnly || i.disabled) && i.type !== 'hidden' && (i.value || '').trim())
      salida.push(i.value.trim());
  });
  return salida.join(' ');
}"""


#: Cuántas veces se lee la ventana hasta que deja de crecer, y cada cuánto (segundos).
LECTURAS_DE_LA_VENTANA = 4
PAUSA_ENTRE_LECTURAS = 0.7


def _leer_la_ventana(ctx) -> str:
    try:
        texto = ctx.locator("body").first.evaluate(_SOLO_LO_QUE_SE_LEE, timeout=4000)
    except Exception as e:  # noqa: BLE001 — sin el texto no se sabe el servicio
        logger.warning(f"    (no se pudo leer la ventana: {type(e).__name__})")
        return ""
    return re.sub(r"\s+", " ", str(texto or "")).strip()


def lo_que_dice_la_ventana(ctx) -> str:
    """Lo que la ventana abierta de una objeción dice de la glosa, en una sola línea.

    17-12-2026, HUS0000582761: de las 96 ventanas, la primera no dijo su servicio. La
    ventana abre antes de terminar de cargar lo que muestra: se lee otra vez, hasta que
    deja de crecer."""
    texto = _leer_la_ventana(ctx)
    for _ in range(LECTURAS_DE_LA_VENTANA - 1):
        time.sleep(PAUSA_ENTRE_LECTURAS)
        otra = _leer_la_ventana(ctx)
        if texto and len(otra) <= len(texto):
            break  # ya no crece: terminó de cargar
        if len(otra) > len(texto):
            texto = otra
    return texto


def con_lo_que_dice_cada_ventana(
    page, objeciones: list[ObjecionDelSimed]
) -> list[ObjecionDelSimed]:
    """Las mismas objeciones, cada una con lo que dice su ventana. No escribe nada."""
    from responder_glosas_simed import _cerrar_popup_forzado, abrir_modal_objecion

    logger.info(
        f"  La grilla no deja ver el servicio de cada objeción: el robot abre las "
        f"{len(objeciones)} ventanas para leerlo, sin escribir nada."
    )
    salida: list[ObjecionDelSimed] = []
    for n, o in enumerate(objeciones, start=1):
        dice = ""
        try:
            ctx = abrir_modal_objecion(page, o.num, True, objetado=o.objetado)
            dice = lo_que_dice_la_ventana(ctx)
        except Exception as e:  # noqa: BLE001 — la que no se lee queda sin servicio
            logger.warning(f"    No se pudo leer la ventana de la objeción #{o.num}: {e}")
        finally:
            with contextlib.suppress(Exception):
                _cerrar_popup_forzado(page)  # sin «Confirmar»: no se guarda nada
        salida.append(replace(o, texto=f"{o.texto} {dice}".strip()))
        if n % 10 == 0 or n == len(objeciones):
            logger.info(f"    leídas {n} de {len(objeciones)}")
    return salida


def guardar_lo_leido(evidencias: Path, corta: str, objeciones: list[ObjecionDelSimed]) -> Path:
    """Lo que el robot leyó de cada objeción, en un archivo de la carpeta de evidencias,
    para ver por qué no se pudo emparejar."""
    ruta = evidencias / f"SIMED_{corta}_lo_que_dice_cada_objecion.txt"
    renglones = [
        f"#{o.num}\t{_plata(o.objetado)}\t{'contestada' if o.contestada else 'pendiente'}\t"
        f"{o.texto or '(no se leyó nada)'}"
        for o in objeciones
    ]
    with contextlib.suppress(OSError):
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text("\n".join(renglones), encoding="utf-8")
    return ruta


def _con_lo_leido(motivo: Exception, ruta: Path) -> str:
    """El motivo con el archivo de lo leído antes de las dos listas, que son largas: la
    ventana de «Marcar radicada» muestra el principio del motivo."""
    dice = str(motivo)
    archivo = f"Lo que el robot leyó de cada objeción quedó en {ruta}."
    if " En el SIMED: " in dice:
        antes, despues = dice.split(" En el SIMED: ", 1)
        return f"{antes} {archivo} En el SIMED: {despues}"
    return f"{dice} {archivo}"


def emparejar_en_el_simed(
    page, corta: str, evidencias: Path, objeciones: list[ObjecionDelSimed], escritos
) -> list[tuple[ObjecionDelSimed, Escrito]]:
    """`emparejar`, y si la grilla no basta, con lo que dice la ventana de cada objeción.

    Si aun así no se sabe qué va en cada una, lo leído queda en un archivo de la carpeta
    de evidencias y el motivo lo dice."""
    try:
        return emparejar(objeciones, escritos)
    except RequierePersona as primero:
        servicios = _servicios(escritos)
        hay_servicio = any(s.codigos or s.nombres for s in servicios)
        # Si la grilla ya dejó ver el servicio de todas, abrir las ventanas no agrega nada.
        ya_se_ven = all(_de_que_servicio(o, servicios) for o in objeciones)
        if len(objeciones) == len(escritos) or not hay_servicio or ya_se_ven:
            ruta = guardar_lo_leido(evidencias, corta, objeciones)
            raise RequierePersona(_con_lo_leido(primero, ruta)) from primero
    objeciones = con_lo_que_dice_cada_ventana(page, objeciones)
    try:
        return emparejar(objeciones, escritos)
    except RequierePersona as e:
        ruta = guardar_lo_leido(evidencias, corta, objeciones)
        raise RequierePersona(_con_lo_leido(e, ruta)) from e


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


def _abrir_la_contestada(page, objecion: ObjecionDelSimed, escrito: Escrito):
    """Abre una objeción que el SIMED ya tiene contestada y mira que sea la del motor
    (`es_la_del_motor`). Si es otra cosa, la cierra sin guardar y la mira una persona."""
    from responder_glosas_simed import (
        ObjecionNoCuadra,
        ObjecionNoEnGrilla,
        _cerrar_popup_forzado,
        abrir_modal_objecion,
    )

    try:
        ctx = abrir_modal_objecion(page, objecion.num, True, objetado=objecion.objetado)
    except (ObjecionNoCuadra, ObjecionNoEnGrilla) as e:
        with contextlib.suppress(Exception):
            _cerrar_popup_forzado(page)
        raise RequierePersona(f"Objeción #{objecion.num}: {e}") from e
    texto, aceptado = lo_que_tiene_el_simed(ctx, page)
    if not es_la_del_motor(texto, aceptado, escrito):
        with contextlib.suppress(Exception):
            _cerrar_popup_forzado(page)  # sin «Confirmar»: no se toca lo que tiene
        raise RequierePersona(
            f"La objeción #{objecion.num} ya está contestada en el SIMED con otro escrito"
            + (f" y {_plata(aceptado)} aceptados" if aceptado else "")
            + ", no con el del motor: el robot no escribe encima. Mírela en el SIMED."
        )
    logger.info(
        f"    La objeción #{objecion.num} ya estaba contestada con el escrito del motor: "
        "el robot mira que tenga el PDF."
    )
    return ctx


def _sin_el_pdf(page, corta: str, evidencias: Path, objecion: ObjecionDelSimed, e) -> str:
    """Cierra la ventana de la objeción SIN «Confirmar» y deja el pantallazo. Devuelve el
    motivo para la ventana de «Marcar radicada»."""
    from responder_glosas_simed import _cerrar_popup_forzado, _screenshot_evidencia

    foto = None
    with contextlib.suppress(Exception):
        foto = _screenshot_evidencia(page, corta, evidencias, f"SIN_PDF_{objecion.num}")
    with contextlib.suppress(Exception):
        _cerrar_popup_forzado(page)  # sin «Confirmar»: esta objeción no se guarda
    return f"El PDF de la objeción #{objecion.num} no subió ({e}). No se confirmó esa objeción." + (
        f" Pantallazo: {foto}" if foto else ""
    )


def radicar(page, fila: dict, avisar: Optional[Callable[[], None]] = None) -> tuple[str, str]:
    """Escribe y envía la respuesta de UNA glosa en el SIMED. Devuelve (radicado,
    pantallazo). Lo que puede fallar por los datos pasa antes de `avisar()`."""
    from responder_glosas_simed import (
        _cerrar_popup_forzado,
        abrir_factura,
        confirmar_form_principal,
        confirmar_modal,
        normalizar_factura,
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
    pares = emparejar_en_el_simed(page, corta, evidencias, leer_objeciones(page), escritos)
    logger.info(f"  {len(pares)} objeción(es) del SIMED, todas con su respuesta en el motor.")
    ya = [o.num for o, _ in pares if o.contestada]
    if ya:
        logger.info(
            f"  El SIMED ya tiene contestada(s) la(s) #{', #'.join(map(str, ya))}: el robot "
            "retoma desde ahí si tienen el escrito del motor."
        )

    for n, (objecion, escrito) in enumerate(pares, start=1):
        if objecion.contestada:
            ctx = _abrir_la_contestada(page, objecion, escrito)
        else:
            ctx = _abrir_y_llenar(page, objecion, escrito)
        try:
            como = subir_el_pdf(page, ctx, pdf)
        except NoSubioElPdf as e:
            raise RuntimeError(_sin_el_pdf(page, corta, evidencias, objecion, e)) from e
        if objecion.contestada and como == "ya estaba":
            # Ya tiene el escrito del motor y el PDF: no hay nada que guardar.
            with contextlib.suppress(Exception):
                _cerrar_popup_forzado(page)
            logger.info(f"    objeción {n}/{len(pares)} (#{objecion.num}) ya estaba completa")
            continue
        # 17-12-2026: el aviso va aquí y no antes de subir el PDF. Lo primero que queda
        # guardado en el SIMED es el «Confirmar» de la ventana: lo subido queda «Activo»
        # solo con él. Si el PDF no sube en la primera objeción, no se guardó nada y la
        # glosa vuelve a la cola, en vez de quedar «dudosa».
        avisar()
        confirmar_modal(ctx, page)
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


def ensayar(page, datos: dict, evidencias: Path, pdf: Optional[Path] = None) -> int:
    """Hace lo mismo que el robot hasta antes de guardar y sale sin confirmar nada.

    Revisa los renglones, abre la factura y empareja las objeciones. Las que el SIMED
    ya tiene contestadas las abre para ver que tengan el escrito del motor. Llena la
    primera que falta y, con `pdf`, pone el PDF en «Soportes» hasta verlo en la lista
    del cargador, sin oprimir «Iniciar subida» (17-12-2026: el ensayo de la HUS0000583503
    salió bien y la radicación se detuvo en la subida, que el ensayo no tocaba). Toma
    los pantallazos, cierra sin «Confirmar» y vuelve a leer la grilla para comprobar que
    el SIMED no guardó nada."""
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
    objeciones = leer_objeciones(page)
    antes = {o.num for o in objeciones if o.contestada}
    pares = emparejar_en_el_simed(page, corta, evidencias, objeciones, escritos)
    lo_que_va = [
        f"ENSAYO del robot de SIMED · factura {factura}",
        "Esto es lo que el robot escribiría en el SIMED, con aceptado 0 y el PDF radicable. "
        "No se guardó nada.",
        "",
    ]
    for objecion, escrito in pares:
        servicio = str(escrito.renglon.get("servicio") or "").strip()
        lo_que_va += [
            f"── Objeción #{objecion.num} ({_plata(objecion.objetado)}) ← renglón "
            f"{_que_renglon(escrito.renglon)}"
            + (f" · servicio {servicio}" if servicio else "")
            + f" · {len(escrito.detalle)} letras"
            + (" · ya contestada en el SIMED con este escrito" if objecion.contestada else ""),
            escrito.detalle,
            "",
        ]
    for objecion, escrito in pares:
        if objecion.contestada:
            _abrir_la_contestada(page, objecion, escrito)  # con otro escrito, para aquí
            _cerrar_popup_forzado(page)  # sin «Confirmar»: no se toca
            page.wait_for_timeout(600)
    faltan = [(o, e) for o, e in pares if not o.contestada]
    lleno, foto_pdf, el_pdf = None, None, ""
    if faltan:
        primera, escrito = faltan[0]
        ctx = _abrir_y_llenar(page, primera, escrito)
        lleno = _screenshot_evidencia(page, corta, evidencias, "ENSAYO")
        if pdf is not None:
            try:
                subir_el_pdf(page, ctx, pdf, solo_a_la_cola=True)
                el_pdf = "bien"
            except NoSubioElPdf as e:
                el_pdf = str(e)
            foto_pdf = _screenshot_evidencia(page, corta, evidencias, "ENSAYO_PDF")
        _cerrar_popup_forzado(page)  # sin «Confirmar»: no se guarda
        page.wait_for_timeout(800)
    textos = evidencias / f"ENSAYO_SIMED_{corta}_lo_que_va.txt"
    textos.parent.mkdir(parents=True, exist_ok=True)
    textos.write_text("\n".join(lo_que_va), encoding="utf-8")

    _abrir_la_factura(page, corta)
    quedo = [o for o in leer_objeciones(page) if o.contestada and o.num not in antes]

    logger.info("\n── ENSAYO TERMINADO (no se guardó nada) ──")
    logger.info(f"  Factura {factura}: {len(pares)} objeción(es), todas con su respuesta.")
    if antes:
        logger.info(
            f"  Ya contestada(s) en el SIMED con el escrito del motor: #{', #'.join(map(str, sorted(antes)))}. "
            "El robot les sube el PDF si les falta y sigue con las demás."
        )
    if faltan and lleno:
        logger.info(f"  Así quedaría la objeción #{faltan[0][0].num}: {lleno}")
    logger.info(f"  Lo que va en cada objeción, con el escrito entero: {textos}")
    if el_pdf == "bien":
        logger.info(f"  El cargador de «Soportes» tomó el PDF (sin «Iniciar subida»): {foto_pdf}")
    elif el_pdf:
        logger.warning(
            f"  ⚠ El PDF no entró al cargador de «Soportes»: {el_pdf}. Pantallazo: {foto_pdf}. "
            "Avísele a Claude antes de radicar."
        )
        return 1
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
            return ensayar(page, datos, evidencias, pdf)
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
