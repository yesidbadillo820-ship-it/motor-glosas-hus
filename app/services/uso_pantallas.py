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
from datetime import date, timedelta
from typing import Optional

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.db import UsoPantallaRecord

ROLES = ("AUDITOR", "COORDINADOR", "SUPER_ADMIN", "VIEWER")
# El nombre de una pantalla de la página: «bandeja», «mis-glosas»,
# «consulta-normativa». Lo demás no se guarda.
_PANTALLA = re.compile(r"^[a-z][a-z0-9-]{0,59}$")
DIAS_POR_DEFECTO = 14


def nombre_valido(pantalla: str) -> Optional[str]:
    """El nombre limpio, o None si no parece una pantalla de la página."""
    p = (pantalla or "").strip().lower()
    return p if _PANTALLA.match(p) else None


def registrar(db: Session, pantalla: str, rol: str, hoy: Optional[date] = None) -> bool:
    """Suma una vez a la pantalla, en el día y el rol. False si el nombre no sirve.

    Si dos personas del mismo rol abren la misma pantalla en el mismo instante,
    la segunda choca con el renglón recién creado: se vuelve a leer y se suma.
    """
    nombre = nombre_valido(pantalla)
    if nombre is None:
        return False
    rol = (rol or "").strip().upper()
    if rol not in ROLES:
        rol = "OTRO"
    dia = hoy or date.today()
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
            fila.veces = int(fila.veces or 0) + 1
            db.commit()
            return True
        db.add(UsoPantallaRecord(fecha=dia, pantalla=nombre, rol=rol, veces=1))
        try:
            db.commit()
            return True
        except IntegrityError:
            db.rollback()
    return False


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
