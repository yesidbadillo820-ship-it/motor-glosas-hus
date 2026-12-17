"""Radicación ante entidades, R1: preparar sin enviar nada (03-11-2026).

Yesid, 03-11-2026, con una pantalla de Stitch: «le podriamos implementar una
pagina para que se pueda radicar a las diferentes entidades asi nos toque ir
haciendo paso a paso como lo hemos echo con dispensario y coosalud», y luego
«dale, arranca con la R1».

QUÉ DICE, POR ENTIDAD:
- cuántas glosas tiene abiertas, cuántas están LISTAS para radicar (el
  veredicto guardado de la bandeja) y cuál vence primero;
- por dónde se radica: la ficha de entidades de la Suite Cartera
  (`tools/suite_cartera_hus/config/entidades.json`, sacada de
  RADICAR_FACTURAS_ENTIDADES.xlsx), cruzada con la matriz de portales del
  libro (`radicacion_eps`): portal con robot, portal con persona, correo o
  físico. NUNCA usuarios ni claves: de la ficha solo sale el medio, la
  dirección y el correo;
- cómo va su libro de radicación (V3 · Pilar 1, `RadicacionEpsRecord`).

QUÉ NO HACE: no envía, no encola, no abre ningún navegador. Para eso están el
libro (`/radicacion/encolar`: coordinación, y desde el 20-11-2026 también el
gestor con sus facturas, PN-65) y, después, la R2 (correo).
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Iterable, Optional
from urllib.parse import urlsplit, urlunsplit

from app.models.db import ConceptoGlosaRecord, GlosaRecord, RadicacionEpsRecord

FICHA = (
    Path(__file__).resolve().parents[2]
    / "tools"
    / "suite_cartera_hus"
    / "config"
    / "entidades.json"
)

#: Palabras que no distinguen una entidad de otra.
_COMUNES = frozenset(
    "ENTIDAD PROMOTORA DE SALUD EPS S A SAS SA LA EL LOS DEL Y EN INTERVENCION BAJO MEDIDA "
    "TOMA POSESION COMPANIA CIA SEGUROS ASOCIACION CAJA COMPENSACION FAMILIAR".split()
)


#: Con qué apellida DGH a la entidad según el régimen o la tarifa del plan («SOAT
#: UVB», «SUBSIDIADO»). No dicen quién es: con ellas solas no se escoge una
#: ficha, y solo desempatan entre fichas que ya comparten el nombre («AXA
#: COLPATRIA SEGUROS S.A. SOAT» y «AXA COLPATRIA SEGUROS DE VIDA S.A.»).
_DEL_PLAN = frozenset("SOAT UVB UVT ARL REGIMEN SUBSIDIADO CONTRIBUTIVO".split())

#: Con qué dice la ficha el canal después del nombre («FAMISANAR S A S - FTP
#: FILEZILLA», «SALUD TOTAL - Por filezilla»). El canal no es la entidad.
_DEL_CANAL = frozenset("FTP FILEZILLA PLATAFORMA POR".split())


def _palabras(nombre: str) -> set[str]:
    t = unicodedata.normalize("NFD", str(nombre or "").upper())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return {p for p in re.findall(r"[A-Z0-9]+", t) if p not in _COMUNES and len(p) > 2}


def _propias(nombre: str) -> set[str]:
    """Las palabras que dicen QUIÉN es la entidad: sin las del plan ni las del canal."""
    return _palabras(nombre) - _DEL_PLAN - _DEL_CANAL


def _del_nombre_de_dgh(nombre: str) -> str:
    """El nombre como lo trae DGH, sin el código del plan ni «DIRECCION DE SANIDAD
    EJERCITO -», y con la última palabra completa cuando DGH la corta
    («…DISPENSARIO MEDICO BUCARAMANG»): `pagador_normalizer.nombre_corto`."""
    from app.services.pagador_normalizer import nombre_corto

    return nombre_corto(nombre) or str(nombre or "")


_RE_DIRECCION = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)


_RE_CREDENCIAL = re.compile(
    r"usuario|\buser\b|clave|contrase[ñn]a|password|\bpass\b|\bpin\b|credencial",
    re.IGNORECASE,
)


def _limpiar_direccion(url: str) -> str:
    """Una dirección web sin lo que en ella puede ser una clave: el
    «usuario:clave@» antes del servidor, ni la consulta («?usuario=…») o el
    fragmento que la nombren."""
    partes = urlsplit(url.rstrip(".,;)"))
    servidor = partes.netloc.rsplit("@", 1)[-1]
    consulta = "" if _RE_CREDENCIAL.search(partes.query) else partes.query
    fragmento = "" if _RE_CREDENCIAL.search(partes.fragment) else partes.fragment
    return urlunsplit((partes.scheme, servidor, partes.path, consulta, fragmento))


def _limpiar_en_el_texto(m: re.Match) -> str:
    url = m.group(0)
    return _limpiar_direccion(url) + url[len(url.rstrip(".,;)")) :]


def _sin_credenciales(texto) -> str:
    """El texto sin los renglones que nombran un usuario o una clave.

    04-11-2026: las observaciones de glosas de la ficha traen, en 8 entidades,
    renglones como «USUARIO: …» y «CONTRASEÑA: …», y salían en
    `/radicacion/entidades` (R1). La palabra se busca fuera de las direcciones
    web: «…/user/login» es una dirección, no una clave. Las direcciones que
    quedan pasan por `_limpiar_direccion`."""
    salida = []
    for renglon in str(texto or "").splitlines():
        if _RE_CREDENCIAL.search(_RE_DIRECCION.sub(" ", renglon)):
            continue
        renglon = _RE_DIRECCION.sub(_limpiar_en_el_texto, renglon).strip()
        if renglon:
            salida.append(renglon)
    return "\n".join(salida)


def _solo_la_direccion(texto) -> str:
    """La primera dirección web del texto, sin nada más (y sin claves)."""
    m = _RE_DIRECCION.search(str(texto or ""))
    return _limpiar_direccion(m.group(0)) if m else ""


@lru_cache(maxsize=1)
def _ficha() -> tuple[dict[str, Any], ...]:
    try:
        datos = json.loads(FICHA.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ()
    salida = []
    for e in datos.get("entidades") or []:
        g = e.get("glosas") or {}
        r = e.get("radicacion") or {}
        # Solo lo que se puede mostrar: nada de usuario, contraseña ni credenciales.
        salida.append(
            {
                "nombre": str(e.get("nombre") or ""),
                # 04-11-2026 (paso 3 de «Radicar facturas»): por dónde se radica
                # la FACTURA. Del enlace, solo la dirección web; nunca el usuario
                # ni la clave, que pueden venir escritos en el mismo texto.
                "rad_link": _solo_la_direccion(r.get("link")),
                "rad_correo": _sin_credenciales(r.get("correo")),
                "rad_telefono": _sin_credenciales(r.get("telefono")),
                "rad_contacto": _sin_credenciales(r.get("contacto")),
                "estado_radicacion": str(e.get("estado_radicacion") or "").strip(),
                # 04-11-2026: para cruzar con el NIT del XML de la factura (net22).
                "nit": re.sub(r"\D", "", str(e.get("nit") or "")),
                "medio": str(g.get("medio") or "").strip().upper(),
                "direccion": _sin_credenciales(g.get("link_direccion")),
                "correo": _sin_credenciales(g.get("medio_contacto")),
                # 04-11-2026: en 8 entidades las observaciones traían renglones
                # con el usuario y la clave del portal, y salían en /radicacion/entidades.
                "observaciones": _sin_credenciales(g.get("observaciones")),
                "_palabras": _palabras(e.get("nombre") or ""),
                "_propias": _propias(e.get("nombre") or ""),
            }
        )
    return tuple(salida)


# ── Qué ficha es la de la entidad ──────────────────────────────────────────
#
# 17-11-2026, con las 15 facturas reales que Yesid escogió «una de cada entidad
# para probar todo el trabajo». La búsqueda contaba palabras en común y se
# quedaba con la primera fila del empate: «SOAT» mandaba a MUNDIAL y a SEGUROS
# DEL ESTADO a la ficha de AXA COLPATRIA, y «SUBSIDIADO» mandaba a PROTEGER y a
# SALUD TOTAL a la de CAPITAL SALUD. «Radicar respuestas» mostraba ese correo y
# ese portal sin avisar. Estaba anotado desde el 06-11 («se equivoca en 39 de
# 189 nombres reales»), sin arreglar.
#
# La causa: se buscaba por el nombre, teniendo el NIT. El export de DGH trae el
# NIT del pagador (`FacturaCartera.Tercero.Documento`), la glosa lo guarda
# (`tercero_nit`) y la ficha también lo tiene. Con el NIT, los 32 nombres reales
# de los libros del 26-10 y del 17-11 caen en su ficha. El nombre queda para
# cuando no hay NIT, con dos cuidados: las palabras del plan no escogen ficha, y
# la ficha cuyo nombre cabe entero en el de la entidad gana el empate.


# ── Lo que Cartera ya confirmó de dos fichas (OT-13, 18-11-2026) ───────────
#
# La ficha del NIT que se llama distinto de la glosa queda «por confirmar»
# (`buscar_ficha`). Con las 15 facturas del 17-11 quedaron así dos, y Yesid ya
# las contestó:
#
#   · «cajacopi era como se llamaba ahora se llama proteger entonces se le
#     contesta a proteger»: PROTEGER EPS es el nombre de hoy de la ficha
#     «CAJACOPI EPS S.A.S.». Es la misma entidad y el mismo canal.
#   · «ppl puede ser fomag o policia guiarse por el numero nit»: en una glosa
#     de PPL manda el NIT del pagador.
#
# Lo demás sigue igual: otra ficha que se llame distinto se confirma primero.

#: El NIT de la ficha que cambió de nombre → cómo se llama hoy la entidad.
_SE_LLAMA_HOY = {"901543211": "PROTEGER"}

#: Una palabra con que llega la entidad → la palabra con que la nombra su ficha.
#: 09-12-2026 (P-160, G-73: «Así, y se completa la ficha»). La ficha de UISALUD se llama
#: «UIS», y sus glosas llegan como «UNIVERSIDAD INDUSTRIAL DE SANTANDER UISALUD»: por el
#: nombre no se encontraba, y quedaba por confirmar entre la Cruz Roja, Foscal y el IDS
#: de Norte de Santander, por la palabra «SANTANDER».
_TAMBIEN_SE_LLAMA = {"UISALUD": "UIS"}
_RE_PPL = re.compile(r"\bPPL\b")


def _ya_confirmada(fila: dict[str, Any], nombres: Iterable[str]) -> str:
    """«» si la duda de la ficha del NIT sigue. Si Cartera ya la resolvió, la
    nota que se muestra en vez del «por confirmar»."""
    juntos = " ".join(str(n or "").upper() for n in nombres)
    for nit, hoy in _SE_LLAMA_HOY.items():
        if nit in fila["nit"] and re.search(rf"\b{hoy}\b", juntos):
            return f"{hoy} es el nombre de hoy de «{fila['nombre']}»: es la misma entidad."
    if _RE_PPL.search(juntos):
        return "En las glosas de PPL manda el NIT del pagador: esta es la ficha de ese NIT."
    return ""


def _fichas_del_nit(nit: str) -> list[dict[str, Any]]:
    """Las filas de la ficha con ese NIT. El NIT va sin dígito de verificación;
    en la ficha a veces hay más de uno en la celda («891700037 Y 830054904»)."""
    buscado = re.sub(r"\D", "", str(nit or ""))[:9]
    if len(buscado) < 6:
        return []
    return [f for f in _ficha() if f["nit"] and buscado in f["nit"]]


def _con_canal_de_glosas(fila: dict[str, Any]) -> bool:
    return bool(fila["medio"] or fila["direccion"] or fila["correo"])


def _con_canal_de_radicacion(fila: dict[str, Any]) -> bool:
    return bool(fila["rad_link"] or fila["rad_correo"])


def _entre_las_de_un_nit(
    filas: list[dict[str, Any]], con_canal: Callable[[dict[str, Any]], bool]
) -> tuple[dict[str, Any], list[str]]:
    """De las fichas de una misma entidad (un NIT, un canal por ficha), la que
    dice el canal que se busca. Si lo dicen varias, no se escoge: van todas como
    candidatas y queda la primera."""
    dicen = [f for f in filas if con_canal(f)]
    if len(dicen) == 1:
        return dicen[0], []
    varias = dicen or filas
    return varias[0], ([f["nombre"] for f in varias] if len(varias) > 1 else [])


def _las_de_un_nombre(nombre: str) -> list[dict[str, Any]]:
    """Las fichas que mejor casan con UN nombre; varias si empatan. Cuentan las
    palabras propias en común; las del plan solo desempatan, y entre las que
    siguen empatadas ganan las que caben enteras en el nombre («SEGUROS DEL
    ESTADO S.A.» y no «SEGUROS DE VIDA DEL ESTADO S.A.»)."""
    limpio = _del_nombre_de_dgh(nombre)
    suyas = _propias(limpio)
    suyas |= {_TAMBIEN_SE_LLAMA[p] for p in suyas if p in _TAMBIEN_SE_LLAMA}
    del_plan = _palabras(limpio) & _DEL_PLAN
    puntos: dict[int, tuple[int, int]] = {}
    for n, fila in enumerate(_ficha()):
        fuertes = len(suyas & fila["_propias"])
        if fuertes:
            puntos[n] = (fuertes, len(del_plan & fila["_palabras"]))
    if not puntos:
        return []
    tope = max(puntos.values())
    empatadas = [_ficha()[n] for n, p in puntos.items() if p == tope]
    enteras = [f for f in empatadas if f["_propias"] <= suyas]
    return enteras or empatadas


def _por_el_nombre(nombres: list[str]) -> list[dict[str, Any]]:
    """Las fichas del primer nombre que encuentre alguna. Si empata, los demás
    nombres solo sirven para desempatar: no se suman palabras de un nombre a
    otro, porque el plan de DGH trae apellidos («SERVICIOS AMBULATORIOS»,
    «POLICIA NACIONAL») que casan con fichas ajenas."""
    for n, nombre in enumerate(nombres):
        filas = _las_de_un_nombre(nombre)
        if not filas:
            continue
        for otro in nombres[n + 1 :]:
            if len(filas) == 1:
                break
            tambien = _las_de_un_nombre(otro)
            filas = [f for f in filas if f in tambien] or filas
        return filas
    return []


def buscar_ficha(
    entidad: str,
    nit: str = "",
    otros_nombres: Iterable[str] = (),
    *,
    para: str = "glosas",
) -> dict[str, Any]:
    """Qué fila de la ficha es la de la entidad, y qué tan seguro es.

    `nit` es el del pagador (el `tercero_nit` de la glosa). `otros_nombres`, los
    demás nombres con que el motor conoce a la misma entidad (el plan de DGH, el
    del tercero): sirven para buscar sin NIT y para ver si la ficha del NIT se
    llama distinto. `para`: «glosas» (por dónde se contesta) o «radicacion» (por
    dónde se radica la factura); solo cambia cuál de las fichas de un mismo NIT
    se toma.

    Devuelve `fila` (o None), `por` («NIT», «NOMBRE» o «»), `por_confirmar`,
    `candidatas` y `motivo`. Nunca adivina en silencio: si escoge con duda, lo dice.
    `nota`: lo que Cartera ya confirmó de esa ficha (OT-13), o «».
    """
    con_canal = _con_canal_de_radicacion if para == "radicacion" else _con_canal_de_glosas
    nombres = [n for n in dict.fromkeys([entidad, *otros_nombres]) if str(n or "").strip()]
    salida: dict[str, Any] = {
        "fila": None,
        "por": "",
        "por_confirmar": False,
        "candidatas": [],
        "motivo": "",
        "nota": "",
    }

    del_nit = _fichas_del_nit(nit)
    if del_nit:
        fila, candidatas = _entre_las_de_un_nit(del_nit, con_canal)
        salida.update(fila=fila, por="NIT", candidatas=candidatas)
        dichas: set[str] = set()
        for nombre in nombres:
            dichas |= _propias(_del_nombre_de_dgh(nombre))
        ajenas = sorted(fila["_propias"] - dichas)
        if candidatas:
            salida["por_confirmar"] = True
            salida["motivo"] = (
                "Ese NIT tiene varias fichas, cada una con su canal: "
                + "; ".join(candidatas)
                + f". Hoy se toma «{fila['nombre']}»."
            )
        elif ajenas and dichas - fila["_propias"]:
            # Cada nombre dice algo que el otro no: PROTEGER EPS trae el NIT de la
            # ficha «CAJACOPI EPS S.A.S.», y el plan «… LA PREVISORA S.A. PPL 2024»
            # el de la ficha «… - FOMAG». Si solo uno dice de más («NUEVA EPS» y
            # «NUEVA EMPRESA PROMOTORA DE SALUD»), es el mismo nombre, más corto.
            # Esas dos ya las contestó Cartera (`_ya_confirmada`): no se preguntan.
            salida["nota"] = _ya_confirmada(fila, nombres)
            if not salida["nota"]:
                salida["por_confirmar"] = True
                salida["candidatas"] = [fila["nombre"]]
                salida["motivo"] = (
                    f"La ficha con ese NIT es «{fila['nombre']}», y el nombre que trae la "
                    f"glosa no dice «{' '.join(ajenas)}»: confirme que es la misma entidad "
                    "y que se contesta por el mismo canal."
                )
        return salida

    filas = _por_el_nombre(nombres)
    if not filas:
        return salida
    nits = {f["nit"] for f in filas}
    if len(filas) > 1 and len(nits) == 1 and "" not in nits:
        fila, candidatas = _entre_las_de_un_nit(filas, con_canal)
    else:
        fila, candidatas = filas[0], ([f["nombre"] for f in filas] if len(filas) > 1 else [])
    salida.update(fila=fila, por="NOMBRE", candidatas=candidatas)
    if candidatas:
        salida["por_confirmar"] = True
        salida["motivo"] = (
            "Por el nombre no se distingue entre: "
            + "; ".join(candidatas)
            + f". Hoy se toma «{fila['nombre']}»."
        )
    return salida


def _de_la_ficha(entidad: str, nit: str = "", *, para: str = "glosas") -> Optional[dict[str, Any]]:
    """La fila de la ficha de la entidad (`buscar_ficha`), sin lo que dice de la duda."""
    return buscar_ficha(entidad, nit, para=para)["fila"]


def entidad_por_nit(nit: str) -> Optional[str]:
    """El nombre de la entidad de la ficha con ese NIT, o None.

    04-11-2026 (RF-01): «Extrae la entidad del XML, crúzala por NIT con nuestra
    base». El NIT del XML va sin dígito de verificación; en la ficha a veces trae
    más de un NIT en la celda («891700037 Y 830054904»). Si dos entidades de la
    ficha comparten el NIT (FAMISANAR PLATAFORMA y FTP), es la misma entidad: se
    devuelve el nombre sin la parte del canal («FAMISANAR S A S»).
    """
    nombres = sorted(f["nombre"] for f in _fichas_del_nit(nit))
    if not nombres:
        return None
    if len(nombres) > 1:
        # «FAMISANAR S A S - PLATAFORMA» y «- FTP FILEZILLA»: el canal no es la entidad.
        return nombres[0].split(" - ")[0].strip()
    return nombres[0]


def canal_de(
    entidad: str,
    nit: str = "",
    otros_nombres: Iterable[str] = (),
    *,
    con_el_correo: bool = True,
) -> dict[str, Any]:
    """Por dónde se radica la respuesta de glosa a esta entidad.

    Con el NIT del pagador, la ficha sale por el NIT (`buscar_ficha`). El portal
    se reconoce en cualquiera de los nombres: la glosa de FOMAG se llama «FOMAG»
    en `eps` y «FIDEICOMISOS … LA PREVISORA S.A.» en el tercero, que es el que
    muestra la bandeja.

    `con_el_correo=False`: sin armar el correo (la ventana de «Marcar radicada» ya lo
    trae de `bandeja_glosas.correo_de_la_glosa`, con las cifras del papel).
    """
    from app.services.radicacion_eps import (
        PORTALES_AUTOMATIZABLES,
        PORTALES_HUMANO_REQUERIDO,
        portal_de,
    )

    portal = next((p for p in map(portal_de, [entidad, *otros_nombres]) if p), "")
    hallada = buscar_ficha(entidad, nit, otros_nombres)
    fila = hallada["fila"]
    medio = fila["medio"] if fila else ""
    en_el_portal = se_contesta_en_el_portal(fila)
    direccion = fila["direccion"] if fila else ""
    aviso = ""
    if en_el_portal and portal in ("", en_el_portal["portal"]):
        # P-252: PROTEGER se contesta en GENESIS. Desde el 09-12-2026 (G-73: «B: confirmo
        # todas») la ficha ya lo dice («PLATAFORMA»); el aviso queda para una ficha que
        # diga otro medio. La dirección es la del portal, no la de la ficha.
        direccion = en_el_portal["link"]
        if "PLATAFORMA" not in medio:
            aviso = (
                f"La ficha dice «{medio}», pero se contesta en {en_el_portal['portal']} "
                f"({direccion}): lo muestran las fotos del 24-11-2026 (P-252)."
            )
    if portal in PORTALES_AUTOMATIZABLES:
        # Desde el 09-12-2026 (P-263) también GENESIS: PROTEGER tiene su robot.
        modo = "ROBOT"
    elif portal in PORTALES_HUMANO_REQUERIDO:
        modo = "PERSONA"
    elif en_el_portal:
        # La de PROTEGER cuyo nombre no dice PROTEGER (la ficha salió por el NIT): se
        # contesta en GENESIS, pero el robot no la toma (`radicacion_eps.portal_de`).
        modo = "PORTAL"
        portal = en_el_portal["portal"]
    elif "CORREO" in medio and se_envia_por_ftp(fila):
        modo = "CORREO"
        aviso = (
            f"La ficha dice «{medio}» y se llama «{fila['nombre']}»: lo que se radica va "
            "por FTP. El motor no le arma el correo."
        )
    elif "CORREO" in medio:
        modo = "CORREO"
    elif "PLATAFORMA" in medio:
        modo = "PORTAL"
    elif "FISICO" in medio or "FÍSICO" in medio:
        modo = "FISICO"
    else:
        modo = "SIN_DEFINIR"
    return {
        "modo": modo,
        "medio": medio,
        "direccion": direccion,
        "correo": fila["correo"] if fila else "",
        "observaciones": fila["observaciones"] if fila else "",
        "portal_rpa": portal,
        "ficha": fila["nombre"] if fila else None,
        "hallada_por": hallada["por"],
        "por_confirmar": hallada["por_confirmar"],
        "candidatas": hallada["candidatas"],
        "motivo": hallada["motivo"],
        "nota": hallada["nota"],
        # 27-11-2026: lo que el canal tiene distinto de lo que dice la ficha.
        "aviso": aviso,
        # 25-11-2026 (FAMISANAR, P-160): con el correo, cómo se manda.
        "correo_de_respuesta": (
            _correo_del_canal(modo, entidad, otros_nombres, nit) if con_el_correo else None
        ),
    }


def _correo_del_canal(
    modo: str, entidad: str, otros_nombres: Iterable[str], nit: str
) -> Optional[dict[str, Any]]:
    """El correo de la entidad en «Radicar respuestas por entidad»: el de las que se
    contestan por correo y, desde el 30-11-2026, el de las que se contestan en su
    plataforma y tienen un correo para cuando la plataforma no deja (SALUD MIA)."""
    if modo not in ("CORREO", "PORTAL"):
        return None
    cr = correo_de_respuesta([entidad, *otros_nombres], [nit])
    if modo == "PORTAL" and not (cr and cr.get("opcional")):
        return None
    return _con_el_motor(cr)


def _con_el_motor(cr: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    """26-11-2026 (PN-85, PN-87): si el motor puede enviar el correo desde el buzón del
    hospital, y en qué modo. Nunca la clave ni la autorización."""
    if cr is None:
        return None
    try:
        from app.services.envio_de_la_respuesta import lo_que_ve_la_pantalla

        cr["motor"] = lo_que_ve_la_pantalla()
    except Exception:  # noqa: BLE001 — sin eso, la pantalla de siempre
        cr["motor"] = None
    return cr


CORREOS_DE_RESPUESTA = (
    Path(__file__).resolve().parents[1] / "data" / "correo_de_respuesta_de_glosas.json"
)


@lru_cache(maxsize=1)
def _correos_de_respuesta() -> tuple[dict[str, Any], ...]:
    try:
        with CORREOS_DE_RESPUESTA.open(encoding="utf-8") as fh:
            return tuple(json.load(fh).get("entidades") or ())
    except (OSError, ValueError):
        return ()


#: P-252: la ficha de entidades dice «por correo», pero la respuesta se contesta en el
#: portal. PROTEGER EPS (antes CAJACOPI, NIT 901543211) se contesta en GENESIS: lo
#: muestran las fotos que mandó Yesid el 24-11-2026, y él pidió su robot (G-59). Al
#: correo de `cajacopieps.com` no se le manda la respuesta.
SE_CONTESTA_EN_EL_PORTAL = {
    "901543211": {"portal": "GENESIS", "link": "https://genesis.protegereps.com"},
}

_RE_UN_CORREO = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")

#: 27-11-2026. El correo de las entidades que se contestan por correo y no están en
#: la plantilla (`app/data/correo_de_respuesta_de_glosas.json`). Es el de FAMISANAR del
#: 06-11-2026 (GI-33-5678-2026), sin «iniciales»: la etapa no se sabe. «A las glosas de
#: {facturas}» vale para una factura y para varias. Lo propuso Claude.
ASUNTO_DE_LA_FICHA = "RESPUESTA GLOSA {entidad} {{gi}}"
TEXTO_DE_LA_FICHA = (
    "Cordial saludo,\n\nSeñores {entidad},\n\nDe acuerdo al asunto me permito remitir la "
    "respuesta de la E.S.E. Hospital Universitario de Santander a las glosas de {{facturas}} "
    "({{gi}}), con el trámite de objeción de cada factura.\n\nValor glosado: {{glosado}}. "
    "Valor aceptado: {{aceptado}}.\n\nQuedo atento."
)


def se_contesta_en_el_portal(fila: Optional[dict[str, Any]]) -> Optional[dict[str, str]]:
    """El portal donde se contesta la entidad de esa ficha, aunque la ficha diga
    «por correo» (P-252), o None."""
    if not fila:
        return None
    return next((p for nit, p in SE_CONTESTA_EN_EL_PORTAL.items() if nit in fila["nit"]), None)


_RE_FTP = re.compile(r"\b(?:FTP|FILEZILLA)\b", re.IGNORECASE)


def se_envia_por_ftp(fila: Optional[dict[str, Any]]) -> bool:
    """La ficha que se llama «… - Por filezilla» o «… - FTP FILEZILLA»: lo que se
    radica va por FTP. SALUD TOTAL, por ejemplo, dice «CORREO Y EN FISICO», y su
    instructivo dice que se radica por envío, con tres carpetas y un Excel (P-218): a
    esa no se le arma el correo con las direcciones de la ficha. FAMISANAR también se
    llama así, pero su correo está en la plantilla, confirmado con el del 06-11."""
    return bool(fila and _RE_FTP.search(fila["nombre"]))


def _correo_de_la_ficha(nombres: list[str], nits: list[str]) -> Optional[dict[str, Any]]:
    """27-11-2026. Yesid: «no solo fomag quiere que todas las entidades quden como
    proteger». El correo de una entidad que la ficha de Cartera tiene «por correo» y que
    no está en la plantilla: a las direcciones de su ficha (bloque de glosas), con el
    texto general. Va `por_confirmar`: ningún correo enviado las ha confirmado, y la
    ventana pide revisarlas antes de enviar.

    None si la ficha no se distingue (`por_confirmar` de `buscar_ficha`): con duda de
    cuál entidad es, no se le escribe a nadie. Tampoco si la entidad tiene robot o la
    radica una persona en su portal, ni si se contesta en el portal (P-252)."""
    from app.services.radicacion_eps import (
        PORTALES_AUTOMATIZABLES,
        PORTALES_HUMANO_REQUERIDO,
        portal_de,
    )

    if not nombres:
        return None
    if any(portal_de(n) in PORTALES_AUTOMATIZABLES | PORTALES_HUMANO_REQUERIDO for n in nombres):
        return None
    nit = next((d for d in (re.sub(r"\D", "", str(n or ""))[:9] for n in nits) if d), "")
    hallada = buscar_ficha(nombres[0], nit, nombres[1:])
    fila = hallada["fila"]
    if not fila or hallada["por_confirmar"] or "CORREO" not in fila["medio"]:
        return None
    if se_contesta_en_el_portal(fila) or se_envia_por_ftp(fila):
        return None
    # PRI-28 (Yesid, 26-11-2026): «hay glosas que son de arl osea aseguradoras esas vamos
    # analizarlas desde aca y damos respuesta desde aca ya qque esas no se van a mandar por
    # el motor». Hoy ninguna aseguradora de la ficha dice «por correo» (revisado el 27-11);
    # si alguna llega a decirlo, el motor igual no le arma el correo.
    from app.services.aseguradora_guardada_como_eps import es_aseguradora

    if any(es_aseguradora(n) for n in (fila["nombre"], *nombres)):
        return None
    para = list(
        dict.fromkeys(
            m.lower().rstrip(".")
            for m in _RE_UN_CORREO.findall(f"{fila['correo']}\n{fila['direccion']}")
        )
    )
    if not para:
        return None
    entidad = fila["nombre"].split(" - ")[0].strip() or nombres[0]
    fisico = "FISICO" in fila["medio"] or "FÍSICO" in fila["medio"]
    return {
        "entidad": entidad,
        "nombres": sorted(fila["_propias"]),
        "nit": fila["nit"][:9],
        "etapa": "",
        "desde": "",
        "para": para,
        "asunto": ASUNTO_DE_LA_FICHA.format(entidad=entidad.upper()),
        "texto": TEXTO_DE_LA_FICHA.format(entidad=entidad.upper()),
        "adjuntos": (
            "Un PDF por factura, con el número de la factura por nombre (HUS0000568718.pdf): "
            "el PDF radicable de la Bandeja."
            + (" La ficha dice que además va en físico." if fisico else "")
        ),
        "fuente": (
            f"la ficha de entidades de Cartera («{fila['nombre']}», medio {fila['medio']}). "
            "Ningún correo enviado ha confirmado esas direcciones: revíselas antes de enviar"
        ),
        "origen": "FICHA",
        "por_confirmar": True,
        "tambien_en_fisico": fisico,
    }


def correo_de_respuesta(
    nombres: Iterable[str], nits: Iterable[str] = ()
) -> Optional[dict[str, Any]]:
    """Cómo se manda por correo la respuesta de glosa a esta entidad, o None.

    25-11-2026 (FAMISANAR, HUS0000577566). Yesid: «famisanar es radicar ya y por
    correo… la IA que nos tiene que decir respecto a esto». La pantalla decía «Por
    correo» y nada más: la ficha de entidades no trae las direcciones. Lo que se
    manda sale de `app/data/correo_de_respuesta_de_glosas.json` (P-160): a quién, el
    asunto, el texto y los adjuntos. Por el NIT o por el nombre propio de la entidad.

    27-11-2026: si la entidad no está en la plantilla y su ficha dice «por correo», el
    correo se arma con las direcciones de la ficha (`_correo_de_la_ficha`). El de la
    plantilla va con `origen` «PLANTILLA»; el de la ficha, con «FICHA».
    """
    nombres = [str(n) for n in nombres if str(n or "").strip()]
    nits = [str(n) for n in nits if str(n or "").strip()]
    digitos = {re.sub(r"\D", "", n)[:9] for n in nits}
    propias: set[str] = set()
    for n in nombres:
        propias |= _propias(n)
    for e in _correos_de_respuesta():
        if (e.get("nit") and e["nit"] in digitos) or propias & set(e.get("nombres") or ()):
            # 30-11-2026 (SALUD MIA). Yesid: «enviar correo porque no deja responder por la
            # entidad colocar la opcion en el motor de glosas de envio por correo». La
            # entidad se contesta en su plataforma; este correo es para cuando no deja
            # (`solo_si_la_plataforma_no_deja`), y la ventana lo ofrece con un botón.
            plataforma = str(e.get("solo_si_la_plataforma_no_deja") or "")
            return {
                **e,
                "origen": "PLANTILLA",
                "por_confirmar": False,
                "opcional": bool(plataforma),
                "plataforma": plataforma,
            }
    return _correo_de_la_ficha(nombres, nits)


def canal_de_un_grupo(
    entidad: str, nits: Iterable[str], nombres: Iterable[str] = ()
) -> dict[str, Any]:
    """El canal de un grupo de glosas que el motor muestra con un mismo nombre.

    `nits`: el NIT de cada glosa del grupo (el que más se repite manda). Si el
    grupo trae NIT de fichas distintas, no es una sola entidad: queda por confirmar.
    """
    cuenta = Counter(n for n in (re.sub(r"\D", "", str(x or ""))[:9] for x in nits) if n)
    otros = [n for n in dict.fromkeys(nombres) if n and n != entidad]
    if not cuenta:
        return canal_de(entidad, "", otros)
    canales = [canal_de(entidad, nit, otros) for nit, _ in cuenta.most_common()]
    canal = canales[0]
    fichas = list(dict.fromkeys(c["ficha"] for c in canales if c["ficha"]))
    if len(fichas) > 1:
        canal["por_confirmar"] = True
        canal["candidatas"] = fichas
        canal["motivo"] = (
            f"Las glosas de «{entidad}» traen {len(cuenta)} NIT, de fichas distintas: "
            + "; ".join(fichas)
            + f". Hoy se toma «{canal['ficha']}»."
        )
    return canal


def canal_de_radicacion(entidad: str) -> dict[str, Any]:
    """Por dónde se radica la FACTURA ante esta entidad: el bloque «radicación»
    de la ficha (RADICAR FACTURAS ENTIDADES.xlsx). Sin usuario ni clave."""
    fila = _de_la_ficha(entidad, para="radicacion")
    if not fila:
        return {
            "ficha": None,
            "link": "",
            "correo": "",
            "telefono": "",
            "contacto": "",
            "estado": "",
        }
    return {
        "ficha": fila["nombre"],
        "link": fila["rad_link"],
        "correo": fila["rad_correo"],
        "telefono": fila["rad_telefono"],
        "contacto": fila["rad_contacto"],
        "estado": fila["estado_radicacion"],
    }


def _abiertas(db, usuario, alcance: str):
    """Las glosas abiertas que el usuario ve aquí.

    20-11-2026 (PN-65): el gestor ve solo las facturas que el libro de recepción
    le asignó a él, con la regla estricta de `asignacion_de_facturas`. Antes
    usaba la de «Mis glosas», que también trae las de su equipo y las que se le
    parecen por el nombre. Coordinación, administración y consulta, como antes.
    """
    from app.repositories.glosa_repository import _NO_OCULTA_POR_DUPLICADA
    from app.services import asignacion_de_facturas as asignacion
    from app.services.bandeja_glosas import _cerrada, _de_quien

    q = db.query(GlosaRecord).filter(_NO_OCULTA_POR_DUPLICADA).filter(~_cerrada())
    if asignacion.es_gestor(usuario):
        return asignacion.filtrar(q, usuario), "mias"
    return _de_quien(db, usuario, q, alcance)


def _de_la_lista(q, facturas: str):
    """E3 del lote (16-12-2026): solo las glosas de la lista de facturas pegada en la
    Bandeja (E1), con la misma lectura de la lista y el mismo filtro. Lo pegado que no
    trae ninguna factura no muestra nada: «todas» sería radicar lo que no se pidió."""
    from sqlalchemy import false

    from app.services.bandeja_glosas import _de_las_facturas, facturas_de_la_lista

    if not str(facturas or "").strip():
        return q
    lista = facturas_de_la_lista(facturas)
    return _de_las_facturas(q, lista) if lista else q.filter(false())


def _libro(db, ids: list[int]) -> dict[int, str]:
    if not ids:
        return {}
    filas = (
        db.query(RadicacionEpsRecord.glosa_id, RadicacionEpsRecord.estado)
        .filter(RadicacionEpsRecord.glosa_id.in_(ids))
        .order_by(RadicacionEpsRecord.id)
        .all()
    )
    return {gid: estado for gid, estado in filas}  # la última fila de cada glosa


def _iso(fecha) -> Optional[str]:
    return fecha.isoformat() if fecha else None


def resumen(db, usuario, alcance: str = "todas", facturas: str = "") -> list[dict[str, Any]]:
    """Por entidad: abiertas, listas, lo que vale lo listo, la que vence
    primero, su canal y su libro. Las que tienen algo listo van primero.
    Con `facturas` (la lista pegada en la Bandeja), solo lo de esas facturas."""
    from app.services import veredicto_guardado
    from app.services.bandeja_glosas import _entidad

    q, _ = _abiertas(db, usuario, alcance)
    q = _de_la_lista(q, facturas)
    filas = q.with_entities(
        GlosaRecord.id,
        GlosaRecord.eps,
        GlosaRecord.tercero_nombre,
        GlosaRecord.eps_codigo,
        GlosaRecord.veredicto_radicar,
        GlosaRecord.valor_objetado,
        GlosaRecord.fecha_vencimiento,
        GlosaRecord.tercero_nit,
    ).all()
    libro = _libro(db, [f[0] for f in filas])

    class _Fila:  # lo que necesita el resolvedor de la entidad de la bandeja
        def __init__(self, eps, tercero, codigo):
            self.eps, self.tercero_nombre, self.eps_codigo = eps, tercero, codigo

    grupos: dict[str, dict[str, Any]] = {}
    # El NIT y los nombres de las glosas de cada grupo: con ellos sale la ficha.
    nits: dict[str, list[str]] = {}
    nombres: dict[str, list[str]] = {}
    for gid, eps, tercero, codigo, veredicto, valor, vence, nit in filas:
        nombre = (_entidad(_Fila(eps, tercero, codigo)) or "").strip() or "Sin entidad"
        gr = grupos.setdefault(
            nombre,
            {
                "entidad": nombre,
                "abiertas": 0,
                "listas": 0,
                "valor_listas": 0.0,
                "vence_primero": None,
                "en_el_libro": {},
            },
        )
        nits.setdefault(nombre, []).append(nit or "")
        nombres.setdefault(nombre, []).extend(n for n in (eps, tercero) if n)
        gr["abiertas"] += 1
        if veredicto == veredicto_guardado.LISTO:
            gr["listas"] += 1
            gr["valor_listas"] += float(valor or 0)
        if vence and (gr["vence_primero"] is None or vence < gr["vence_primero"]):
            gr["vence_primero"] = vence
        if gid in libro:
            gr["en_el_libro"][libro[gid]] = gr["en_el_libro"].get(libro[gid], 0) + 1
    salida = []
    for gr in grupos.values():
        gr["vence_primero"] = _iso(gr["vence_primero"])
        gr["canal"] = canal_de_un_grupo(gr["entidad"], nits[gr["entidad"]], nombres[gr["entidad"]])
        salida.append(gr)
    salida.sort(key=lambda g: (-g["listas"], g["vence_primero"] or "9999"))
    return salida


#: Cuántas glosas trae el detalle de una entidad.
TOPE_DEL_LOTE = 500


def lote(db, usuario, entidad: str, alcance: str = "todas", facturas: str = "") -> dict[str, Any]:
    """Las glosas abiertas de una entidad, la que vence primero arriba.

    `glosas` trae las primeras TOPE_DEL_LOTE, para la tabla. `listas` trae TODAS
    las calificadas LISTO que no están en el libro, aunque pasen del tope: de ahí
    salen el paquete de PDF y «Mandar al libro». 10-11-2026: con más de 500
    glosas abiertas, lo LISTO de más abajo se quedaba por fuera (en la copia de
    prueba, 18 en el resumen y 10 en el paquete).

    Con `facturas` (la lista pegada en la Bandeja, E3 del lote), todo es solo de esas
    facturas: la tabla, el paquete, el correo, el libro y «Ya las radiqué».
    """
    from app.services import veredicto_guardado
    from app.services.bandeja_glosas import _de_la_entidad

    q, _ = _abiertas(db, usuario, alcance)
    q = _de_la_lista(q, facturas)
    por_vencimiento = (
        GlosaRecord.fecha_vencimiento.is_(None),
        GlosaRecord.fecha_vencimiento,
    )
    glosas = _de_la_entidad(q, entidad).order_by(*por_vencimiento).limit(TOPE_DEL_LOTE).all()
    calificadas = (
        _de_la_entidad(q, entidad)
        .filter(GlosaRecord.veredicto_radicar == veredicto_guardado.LISTO)
        .order_by(*por_vencimiento)
        .all()
    )
    libro = _libro(db, sorted({g.id for g in glosas} | {g.id for g in calificadas}))
    # El NIT y los nombres de TODAS las glosas de la entidad, no solo de las que caben.
    suyas = (
        _de_la_entidad(q, entidad)
        .with_entities(GlosaRecord.tercero_nit, GlosaRecord.eps, GlosaRecord.tercero_nombre)
        .all()
    )

    def _fila(g) -> dict[str, Any]:
        return {
            "id": g.id,
            "factura": g.factura,
            "codigo": g.codigo_glosa,
            "valor": float(g.valor_objetado or 0),
            # 25-11-2026: el texto del correo dice el valor aceptado.
            "aceptado": float(g.valor_aceptado or 0),
            "vence": _iso(g.fecha_vencimiento),
            "veredicto": g.veredicto_radicar,
            "en_el_libro": libro.get(g.id),
        }

    from app.services.gi_del_dia import gi_del_dia
    from app.services.radicacion_eps import esta_radicada_ante_la_entidad

    # 26-11-2026 (PN-87): una glosa que ya se radicó ante la entidad (por correo desde
    # el motor, por ejemplo) no vuelve al paquete.
    listas = [
        g for g in calificadas if not libro.get(g.id) and not esta_radicada_ante_la_entidad(g)
    ]
    nits = [nit or "" for nit, _, _ in suyas]
    return {
        "entidad": entidad,
        "canal": canal_de_un_grupo(
            entidad,
            nits,
            [n for _, eps, tercero in suyas for n in (eps, tercero) if n],
        ),
        "tope": TOPE_DEL_LOTE,
        "glosas": [_fila(g) for g in glosas],
        "listas": [dict(_fila(g), papel=papel) for g, papel in zip(listas, _papeles(db, listas))],
        # PN-87: el GI con que este usuario ya radicó hoy otra glosa de esta entidad.
        "gi_del_dia": gi_del_dia(db, entidad=entidad, usuario=usuario, nits=nits),
    }


def _papeles(db, glosas: list) -> list[dict[str, float]]:
    """Lo glosado y lo aceptado que dice la carátula del PDF de cada glosa del paquete
    (`respuesta_del_concepto.valores_del_papel`), para el correo.

    26-11-2026, Yesid: «arregle lo de radicar respuestas por entidad». El correo del
    paquete sumaba lo de la ficha de cada glosa. Los PDF del paquete suman concepto por
    concepto (MG-27), y si un concepto aceptaba plata, el correo decía otra cifra. La
    cuenta de los conceptos se hace solo para las glosas que los tienen: se averigua
    cuáles en una sola consulta, y las demás usan lo de su ficha sin consultar nada."""
    if not glosas:
        return []
    from app.services.respuesta_del_concepto import valores_del_papel

    con_conceptos = {
        gid
        for (gid,) in db.query(ConceptoGlosaRecord.glosa_id)
        .filter(ConceptoGlosaRecord.glosa_id.in_([g.id for g in glosas]))
        .distinct()
    }
    salida = []
    for g in glosas:
        if g.id in con_conceptos:
            v = valores_del_papel(db, g)
            salida.append({"glosado": v.objetado, "aceptado": v.aceptado})
        else:
            salida.append(
                {"glosado": float(g.valor_objetado or 0), "aceptado": float(g.valor_aceptado or 0)}
            )
    return salida
