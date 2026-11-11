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
libro (`/radicacion/encolar`, solo coordinación) y, después, la R2 (correo).
"""

from __future__ import annotations

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlsplit, urlunsplit

from app.models.db import GlosaRecord, RadicacionEpsRecord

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


def _palabras(nombre: str) -> set[str]:
    t = unicodedata.normalize("NFD", str(nombre or "").upper())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return {p for p in re.findall(r"[A-Z0-9]+", t) if p not in _COMUNES and len(p) > 2}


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
            }
        )
    return tuple(salida)


def _de_la_ficha(entidad: str) -> Optional[dict[str, Any]]:
    """La fila de la ficha que más palabras propias comparte con la entidad."""
    suyas = _palabras(entidad)
    mejor, puntos = None, 0
    for fila in _ficha():
        comunes = len(suyas & fila["_palabras"])
        if comunes > puntos:
            mejor, puntos = fila, comunes
    return mejor


def entidad_por_nit(nit: str) -> Optional[str]:
    """El nombre de la entidad de la ficha con ese NIT, o None.

    04-11-2026 (RF-01): «Extrae la entidad del XML, crúzala por NIT con nuestra
    base». El NIT del XML va sin dígito de verificación; en la ficha a veces trae
    más de un NIT en la celda («891700037 Y 830054904»). Si dos entidades de la
    ficha comparten el NIT (FAMISANAR PLATAFORMA y FTP), es la misma entidad: se
    devuelve el nombre sin la parte del canal («FAMISANAR S A S»).
    """
    buscado = re.sub(r"\D", "", str(nit or ""))[:9]
    if len(buscado) < 6:
        return None
    nombres = sorted(f["nombre"] for f in _ficha() if f["nit"] and buscado in f["nit"])
    if not nombres:
        return None
    if len(nombres) > 1:
        # «FAMISANAR S A S - PLATAFORMA» y «- FTP FILEZILLA»: el canal no es la entidad.
        return nombres[0].split(" - ")[0].strip()
    return nombres[0]


def canal_de(entidad: str) -> dict[str, Any]:
    """Por dónde se radica la respuesta de glosa a esta entidad."""
    from app.services.radicacion_eps import (
        PORTALES_AUTOMATIZABLES,
        PORTALES_HUMANO_REQUERIDO,
        portal_de,
    )

    portal = portal_de(entidad)
    fila = _de_la_ficha(entidad)
    medio = fila["medio"] if fila else ""
    if portal in PORTALES_AUTOMATIZABLES:
        modo = "ROBOT"
    elif portal in PORTALES_HUMANO_REQUERIDO:
        modo = "PERSONA"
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
        "direccion": fila["direccion"] if fila else "",
        "correo": fila["correo"] if fila else "",
        "observaciones": fila["observaciones"] if fila else "",
        "portal_rpa": portal,
        "ficha": fila["nombre"] if fila else None,
    }


def canal_de_radicacion(entidad: str) -> dict[str, Any]:
    """Por dónde se radica la FACTURA ante esta entidad: el bloque «radicación»
    de la ficha (RADICAR FACTURAS ENTIDADES.xlsx). Sin usuario ni clave."""
    fila = _de_la_ficha(entidad)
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
    from app.repositories.glosa_repository import _NO_OCULTA_POR_DUPLICADA
    from app.services.bandeja_glosas import _cerrada, _de_quien

    q = db.query(GlosaRecord).filter(_NO_OCULTA_POR_DUPLICADA).filter(~_cerrada())
    return _de_quien(db, usuario, q, alcance)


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


def resumen(db, usuario, alcance: str = "todas") -> list[dict[str, Any]]:
    """Por entidad: abiertas, listas, lo que vale lo listo, la que vence
    primero, su canal y su libro. Las que tienen algo listo van primero."""
    from app.services import veredicto_guardado
    from app.services.bandeja_glosas import _entidad

    q, _ = _abiertas(db, usuario, alcance)
    filas = q.with_entities(
        GlosaRecord.id,
        GlosaRecord.eps,
        GlosaRecord.tercero_nombre,
        GlosaRecord.eps_codigo,
        GlosaRecord.veredicto_radicar,
        GlosaRecord.valor_objetado,
        GlosaRecord.fecha_vencimiento,
    ).all()
    libro = _libro(db, [f[0] for f in filas])

    class _Fila:  # lo que necesita el resolvedor de la entidad de la bandeja
        def __init__(self, eps, tercero, codigo):
            self.eps, self.tercero_nombre, self.eps_codigo = eps, tercero, codigo

    grupos: dict[str, dict[str, Any]] = {}
    for gid, eps, tercero, codigo, veredicto, valor, vence in filas:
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
        gr["canal"] = canal_de(gr["entidad"])
        salida.append(gr)
    salida.sort(key=lambda g: (-g["listas"], g["vence_primero"] or "9999"))
    return salida


#: Cuántas glosas trae el detalle de una entidad.
TOPE_DEL_LOTE = 500


def lote(db, usuario, entidad: str, alcance: str = "todas") -> dict[str, Any]:
    """Las glosas abiertas de una entidad, la que vence primero arriba.

    `glosas` trae las primeras TOPE_DEL_LOTE, para la tabla. `listas` trae TODAS
    las calificadas LISTO que no están en el libro, aunque pasen del tope: de ahí
    salen el paquete de PDF y «Mandar al libro». 10-11-2026: con más de 500
    glosas abiertas, lo LISTO de más abajo se quedaba por fuera (en la copia de
    prueba, 18 en el resumen y 10 en el paquete).
    """
    from app.services import veredicto_guardado
    from app.services.bandeja_glosas import _de_la_entidad

    q, _ = _abiertas(db, usuario, alcance)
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

    def _fila(g) -> dict[str, Any]:
        return {
            "id": g.id,
            "factura": g.factura,
            "codigo": g.codigo_glosa,
            "valor": float(g.valor_objetado or 0),
            "vence": _iso(g.fecha_vencimiento),
            "veredicto": g.veredicto_radicar,
            "en_el_libro": libro.get(g.id),
        }

    return {
        "entidad": entidad,
        "canal": canal_de(entidad),
        "tope": TOPE_DEL_LOTE,
        "glosas": [_fila(g) for g in glosas],
        "listas": [_fila(g) for g in calificadas if not libro.get(g.id)],
    }
