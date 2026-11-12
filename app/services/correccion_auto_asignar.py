"""Corrige lo que dejó mal el botón «Auto-balancear» (P-193, 11-11-2026).

CASO REAL. El 28-09-2026 una cuenta de administración pulsó «Auto-balancear»
en el PC. El botón repartió 100 glosas que estaban a nombre de una sola cuenta
de administración. Las consultas que Yesid corrió el 11-11-2026 mostraron lo que
quedó mal:
- **en las 100, donde va el nombre del gestor quedó un correo** (el botón
  escribía el correo en los dos campos);
- **12 no quedaron en gestores:** 8 en dos cuentas de administración y 4 en un
  correo que hoy no tiene cuenta.

El botón se apagó ese mismo día (PN-31). Esto arregla lo que dejó, y nada más:
- `corregir_nombres` pone el nombre de la cuenta donde quedó el correo;
- `pasar_a_un_gestor` pasa las que no quedaron en gestores al gestor que diga
  Yesid. A quién, lo decide él: aquí no se escoge a nadie.

Lo que NO hace: no devuelve las glosas a quien las tenía (era la cuenta de
administración que las cargó), no toca las que alguien movió después del clic,
y no cambia el escrito, el estado ni la plata de ninguna.

Cada cambio queda en el registro de actividad (`CORREGIR_AUTO_ASIGNAR`), con lo
que había antes. Todo va en una sola transacción: o queda todo, o nada.
"""

from __future__ import annotations

from collections import Counter
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.db import AuditLogRecord, GlosaRecord, UsuarioRecord

#: Lo que anotaba el botón en el registro de actividad, una vez por glosa.
ACCION_DEL_BOTON = "AUTO_ASIGNAR"
#: Lo que anota esta corrección.
ACCION = "CORREGIR_AUTO_ASIGNAR"
#: El rol de los gestores.
ROL_DE_GESTOR = "AUDITOR"
SIN_CUENTA = "(sin cuenta)"
_DETALLE = "P-193: corrección de lo que dejó el botón «Auto-balancear»"


class NoSePuedeCorregir(ValueError):
    """La corrección no se puede hacer así; el mensaje dice por qué."""


def _norm(valor: Optional[str]) -> str:
    return (valor or "").strip().lower()


def _cuentas(db: Session) -> dict[str, UsuarioRecord]:
    return {_norm(u.email): u for u in db.query(UsuarioRecord).all() if _norm(u.email)}


def _es_gestor(cuenta: Optional[UsuarioRecord]) -> bool:
    return bool(
        cuenta is not None
        and int(cuenta.activo or 0) == 1
        and (cuenta.rol or "").strip().upper() == ROL_DE_GESTOR
    )


def _lo_que_movio_el_boton(db: Session) -> dict[int, str]:
    """{glosa: el correo en que la dejó el botón}. Si el botón movió una glosa
    más de una vez, vale la última."""
    ultimo: dict[int, str] = {}
    filas = (
        db.query(AuditLogRecord.registro_id, AuditLogRecord.valor_nuevo)
        .filter(AuditLogRecord.accion == ACCION_DEL_BOTON, AuditLogRecord.registro_id.isnot(None))
        .order_by(AuditLogRecord.id)
        .all()
    )
    for gid, nuevo in filas:
        ultimo[int(gid)] = _norm(nuevo)
    return ultimo


def _las_que_siguen_igual(db: Session) -> tuple[list[GlosaRecord], int, int, int]:
    """(las glosas que siguen con quien las dejó el botón, cuántas movió el
    botón, cuántas ya no están, cuántas movió alguien después).

    Las que alguien movió después del clic no se tocan: esa asignación ya es
    de una persona, no del botón."""
    del_boton = _lo_que_movio_el_boton(db)
    ids = sorted(del_boton)
    glosas: list[GlosaRecord] = []
    for i in range(0, len(ids), 500):
        glosas.extend(
            db.query(GlosaRecord)
            .filter(GlosaRecord.id.in_(ids[i : i + 500]))
            .order_by(GlosaRecord.id)
            .all()
        )
    ya_no_estan = len(ids) - len(glosas)
    iguales = [g for g in glosas if _norm(g.auditor_email) == del_boton[g.id]]
    return iguales, len(ids), ya_no_estan, len(glosas) - len(iguales)


def _nombre_por_corregir(g: GlosaRecord) -> bool:
    """¿El nombre del gestor es el correo que escribió el botón?"""
    return "@" in (g.gestor_nombre or "") and _norm(g.gestor_nombre) == _norm(g.auditor_email)


def diagnostico(db: Session) -> dict:
    """Cuentas de lo que dejó el botón. Solo lee, y no trae nombres ni correos."""
    iguales, movidas, ya_no_estan, movidas_despues = _las_que_siguen_igual(db)
    cuentas = _cuentas(db)
    por_rol: Counter = Counter()
    fuera_de_gestores = 0
    con_correo = corregibles = sin_nombre = 0
    for g in iguales:
        cuenta = cuentas.get(_norm(g.auditor_email))
        rol = (cuenta.rol or "").strip().upper() if cuenta is not None else SIN_CUENTA
        if cuenta is not None and int(cuenta.activo or 0) != 1:
            rol += " (inactiva)"
        por_rol[rol] += 1
        if not _es_gestor(cuenta):
            fuera_de_gestores += 1
        if _nombre_por_corregir(g):
            con_correo += 1
            if cuenta is not None and (cuenta.nombre or "").strip():
                corregibles += 1
            else:
                sin_nombre += 1
    return {
        "movidas_por_el_boton": movidas,
        "ya_no_estan": ya_no_estan,
        "las_movio_alguien_despues": movidas_despues,
        "siguen_como_las_dejo": len(iguales),
        "por_rol": dict(sorted(por_rol.items())),
        "no_estan_en_gestores": fuera_de_gestores,
        "nombre_es_un_correo": con_correo,
        "nombre_se_puede_corregir": corregibles,
        "nombre_sin_cuenta_de_donde_sacarlo": sin_nombre,
    }


def _anotar(db: Session, quien: str, glosa_id: int, campo: str, antes, despues) -> None:
    db.add(
        AuditLogRecord(
            usuario_email=quien,
            usuario_rol="HERRAMIENTA",
            accion=ACCION,
            tabla="glosas",
            registro_id=glosa_id,
            campo=campo,
            valor_anterior=str(antes)[:500] if antes else None,
            valor_nuevo=str(despues)[:500] if despues else None,
            detalle=_DETALLE,
        )
    )


def corregir_nombres(db: Session, *, quien: str, solo_una: bool = False) -> dict:
    """Pone el nombre de la cuenta donde el botón dejó el correo.

    Si el correo no tiene cuenta, o la cuenta no tiene nombre, no se sabe cómo
    se llama la persona: esa glosa se deja y se cuenta aparte. No se inventa.
    `solo_una` cambia una sola glosa (el piloto) y dice cuál."""
    iguales, *_ = _las_que_siguen_igual(db)
    cuentas = _cuentas(db)
    corregidas: list[int] = []
    sin_nombre = quedan = 0
    try:
        for g in iguales:
            if not _nombre_por_corregir(g):
                continue
            cuenta = cuentas.get(_norm(g.auditor_email))
            nombre = (cuenta.nombre or "").strip() if cuenta is not None else ""
            if not nombre:
                sin_nombre += 1
                continue
            if solo_una and corregidas:
                quedan += 1
                continue
            _anotar(db, quien, g.id, "gestor_nombre", g.gestor_nombre, nombre)
            g.gestor_nombre = nombre
            corregidas.append(g.id)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return {
        "corregidas": len(corregidas),
        "glosas": corregidas if solo_una else [],
        "quedan_por_corregir": quedan,
        "sin_cuenta_de_donde_sacar_el_nombre": sin_nombre,
    }


def pasar_a_un_gestor(db: Session, destino: str, *, quien: str, solo_una: bool = False) -> dict:
    """Pasa a `destino` las glosas del botón que no quedaron en gestores.

    `destino` es el correo de una cuenta activa de gestor: lo escoge Yesid. Con
    cualquier otra cosa no se mueve nada y se dice por qué."""
    correo = _norm(destino)
    if not correo:
        raise NoSePuedeCorregir("Falta el correo del gestor que las recibe. No se movió nada.")
    cuenta = (
        db.query(UsuarioRecord).filter(func.lower(func.trim(UsuarioRecord.email)) == correo).first()
    )
    if cuenta is None:
        raise NoSePuedeCorregir("No hay ninguna cuenta con ese correo. No se movió nada.")
    if int(cuenta.activo or 0) != 1:
        raise NoSePuedeCorregir("Esa cuenta está inactiva. No se movió nada.")
    if (cuenta.rol or "").strip().upper() != ROL_DE_GESTOR:
        raise NoSePuedeCorregir(
            "Esa cuenta no es de un gestor: se trata justamente de sacarlas de las "
            "cuentas que no son de gestores. No se movió nada."
        )
    nombre = (cuenta.nombre or "").strip() or cuenta.email
    iguales, *_ = _las_que_siguen_igual(db)
    cuentas = _cuentas(db)
    pasadas: list[int] = []
    quedan = 0
    valor = 0.0
    try:
        for g in iguales:
            if _es_gestor(cuentas.get(_norm(g.auditor_email))):
                continue
            if solo_una and pasadas:
                quedan += 1
                continue
            _anotar(db, quien, g.id, "auditor_email", g.auditor_email, cuenta.email)
            g.auditor_email = cuenta.email
            g.gestor_nombre = nombre
            valor += float(g.valor_objetado or 0)
            pasadas.append(g.id)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return {
        "pasadas": len(pasadas),
        "glosas": pasadas if solo_una else [],
        "quedan_por_pasar": quedan,
        "valor_objetado": valor,
    }
