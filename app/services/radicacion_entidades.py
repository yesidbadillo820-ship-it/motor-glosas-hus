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


@lru_cache(maxsize=1)
def _ficha() -> tuple[dict[str, Any], ...]:
    try:
        datos = json.loads(FICHA.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ()
    salida = []
    for e in datos.get("entidades") or []:
        g = e.get("glosas") or {}
        # Solo lo que se puede mostrar: nada de usuario, contraseña ni credenciales.
        salida.append(
            {
                "nombre": str(e.get("nombre") or ""),
                # 04-11-2026: para cruzar con el NIT del XML de la factura (net22).
                "nit": re.sub(r"\D", "", str(e.get("nit") or "")),
                "medio": str(g.get("medio") or "").strip().upper(),
                "direccion": str(g.get("link_direccion") or "").strip(),
                "correo": str(g.get("medio_contacto") or "").strip(),
                "observaciones": str(g.get("observaciones") or "").strip(),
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
    """Las glosas abiertas de una entidad, la que vence primero arriba."""
    from app.services.bandeja_glosas import _de_la_entidad

    q, _ = _abiertas(db, usuario, alcance)
    glosas = (
        _de_la_entidad(q, entidad)
        .order_by(GlosaRecord.fecha_vencimiento.is_(None), GlosaRecord.fecha_vencimiento)
        .limit(TOPE_DEL_LOTE)
        .all()
    )
    libro = _libro(db, [g.id for g in glosas])
    return {
        "entidad": entidad,
        "canal": canal_de(entidad),
        "tope": TOPE_DEL_LOTE,
        "glosas": [
            {
                "id": g.id,
                "factura": g.factura,
                "codigo": g.codigo_glosa,
                "valor": float(g.valor_objetado or 0),
                "vence": _iso(g.fecha_vencimiento),
                "veredicto": g.veredicto_radicar,
                "en_el_libro": libro.get(g.id),
            }
            for g in glosas
        ],
    }
