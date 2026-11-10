"""Qué pantalla abre cada rol (09-11-2026, PN-26).

Yesid vio la maqueta del menú por etapas y dijo: «dale, arranca con la fase 1,
me gusta y sigue con todas las demas implementaciones». Una de ellas era medir:
«el motor ya cuenta cuántas veces se llama cada pantalla (Diagnóstico → ¿Qué
está lento?), pero esa cuenta se borra cada vez que se reinicia». Esta se
guarda en la base, por día, pantalla y rol, y sirve para decidir con datos qué
pantalla nadie abre y puede bajar a «En prueba».

QUÉ GUARDA: la fecha, el nombre de la pantalla («bandeja», «mis-glosas»), el
rol de quien la abrió y cuántas veces. NO guarda quién: es para el menú, no
para medir a las personas.

La página avisa al abrir cada pantalla (static/v2/v2-base.js, `V2.contarUso`) y
Diagnóstico muestra el resumen (static/index.html, «¿Qué pantallas se usan?»).
"""

from __future__ import annotations

import re
import threading
import time
from collections import Counter
from datetime import date, timedelta
from typing import Optional

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.logging_utils import logger
from app.models.db import UsoPantallaRecord

ROLES = ("AUDITOR", "COORDINADOR", "SUPER_ADMIN", "VIEWER")
# El nombre de una pantalla de la página: «bandeja», «mis-glosas»,
# «consulta-normativa». Lo demás no se guarda.
_PANTALLA = re.compile(r"^[a-z][a-z0-9-]{0,59}$")
DIAS_POR_DEFECTO = 14

# 10-11-2026. En el PC, «¿Qué está lento?» mostró el aviso de cada pantalla
# (POST /uso/pantalla) en 982 ms de promedio y 2,8 s en el peor caso: era una
# escritura en la base por cada pantalla abierta, que esperaba su turno detrás
# de las consultas pesadas. Ahora se suma en memoria y se escribe por tandas: a
# lo sumo una vez por minuto, o antes si se juntan muchas. Si el motor se
# reinicia, se pierde a lo sumo lo del último minuto, y es una cuenta de uso.
VOLCAR_CADA_SEGUNDOS = 60
VOLCAR_DESDE = 50
_pendientes: Counter = Counter()  # (día, pantalla, rol) → veces, sin escribir
_lock = threading.Lock()
_ultimo_volcado = [time.monotonic()]


def nombre_valido(pantalla: str) -> Optional[str]:
    """El nombre limpio, o None si no parece una pantalla de la página."""
    p = (pantalla or "").strip().lower()
    return p if _PANTALLA.match(p) else None


def _rol(rol: str) -> str:
    rol = (rol or "").strip().upper()
    return rol if rol in ROLES else "OTRO"


def _sumar(db: Session, dia: date, nombre: str, rol: str, veces: int) -> None:
    """Suma `veces` al renglón del día, la pantalla y el rol, y lo guarda.

    Si dos sumas chocan en el mismo instante, la segunda encuentra el renglón
    recién creado: se vuelve a leer y se suma."""
    for _ in range(2):
        fila = (
            db.query(UsoPantallaRecord)
            .filter(
                UsoPantallaRecord.fecha == dia,
                UsoPantallaRecord.pantalla == nombre,
                UsoPantallaRecord.rol == rol,
            )
            .first()
        )
        if fila is not None:
            fila.veces = int(fila.veces or 0) + veces
            db.commit()
            return
        db.add(UsoPantallaRecord(fecha=dia, pantalla=nombre, rol=rol, veces=veces))
        try:
            db.commit()
            return
        except IntegrityError:
            db.rollback()
    raise RuntimeError(f"No se pudo sumar el uso de «{nombre}» ({rol}, {dia}).")


def registrar(db: Session, pantalla: str, rol: str, hoy: Optional[date] = None) -> bool:
    """Suma una vez a la pantalla, en el día y el rol, y lo guarda ya. False si
    el nombre no sirve. La página usa `anotar`, que no espera a la base."""
    nombre = nombre_valido(pantalla)
    if nombre is None:
        return False
    try:
        _sumar(db, hoy or date.today(), nombre, _rol(rol), 1)
    except RuntimeError:
        return False
    return True


def anotar(pantalla: str, rol: str, hoy: Optional[date] = None) -> bool:
    """Suma una vez en memoria, sin tocar la base. False si el nombre no sirve."""
    nombre = nombre_valido(pantalla)
    if nombre is None:
        return False
    with _lock:
        _pendientes[(hoy or date.today(), nombre, _rol(rol))] += 1
    return True


def toca_volcar(ahora: Optional[float] = None) -> bool:
    """¿Ya hay que escribir lo anotado? Al minuto, o antes si se juntaron muchas."""
    ahora = time.monotonic() if ahora is None else ahora
    with _lock:
        if not _pendientes:
            return False
        return (
            sum(_pendientes.values()) >= VOLCAR_DESDE
            or ahora - _ultimo_volcado[0] >= VOLCAR_CADA_SEGUNDOS
        )


def volcar(db: Session) -> int:
    """Escribe en la base lo anotado en memoria y devuelve cuántas aperturas.

    Lo que no se pudo escribir vuelve a la memoria para la próxima tanda: un
    error de la base no borra cuentas, y nunca le llega a la página."""
    with _lock:
        lote = dict(_pendientes)
        _pendientes.clear()
        _ultimo_volcado[0] = time.monotonic()
    escritas = 0
    for i, ((dia, nombre, rol), veces) in enumerate(lote.items()):
        try:
            _sumar(db, dia, nombre, rol, veces)
            escritas += veces
        except Exception as e:  # noqa: BLE001 — la cuenta vuelve, no se pierde
            db.rollback()
            with _lock:
                for clave, n in list(lote.items())[i:]:
                    _pendientes[clave] += n
            logger.warning(f"[USO] No se pudo guardar el uso de las pantallas: {e}")
            break
    return escritas


def resumen(db: Session, dias: int = DIAS_POR_DEFECTO, hoy: Optional[date] = None) -> dict:
    """Cuántas veces se abrió cada pantalla en los últimos `dias` días, por rol.

    `midiendo_desde` es el primer día con algo anotado: antes de ese día no se
    medía, así que un cero de antes no quiere decir que nadie la abrió.
    """
    dias = max(1, min(int(dias or DIAS_POR_DEFECTO), 365))
    hasta = hoy or date.today()
    desde = hasta - timedelta(days=dias - 1)
    filas = (
        db.query(
            UsoPantallaRecord.pantalla,
            UsoPantallaRecord.rol,
            func.sum(UsoPantallaRecord.veces),
        )
        .filter(UsoPantallaRecord.fecha >= desde, UsoPantallaRecord.fecha <= hasta)
        .group_by(UsoPantallaRecord.pantalla, UsoPantallaRecord.rol)
        .all()
    )
    por_pantalla: dict[str, dict] = {}
    for pantalla, rol, veces in filas:
        d = por_pantalla.setdefault(pantalla, {"pantalla": pantalla, "total": 0, "por_rol": {}})
        d["por_rol"][rol] = int(veces or 0)
        d["total"] += int(veces or 0)
    lista = sorted(por_pantalla.values(), key=lambda x: (-x["total"], x["pantalla"]))
    primero = db.query(func.min(UsoPantallaRecord.fecha)).scalar()
    if primero is not None and not isinstance(primero, str):
        primero = primero.isoformat()
    return {
        "desde": desde.isoformat(),
        "hasta": hasta.isoformat(),
        "dias": dias,
        "midiendo_desde": primero,
        "total": sum(x["total"] for x in lista),
        "por_pantalla": lista,
    }
