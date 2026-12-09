"""El nombre de una gestora guardado de dos formas en la pre-auditoría (P-271, 09-12-2026).

PA-03 (27-11-2026): VANESA OSPINA y VANESSA OSPINA son la misma gestora. En el
consolidado de la pre-auditoría salían como dos: los registros de julio y agosto
guardan «VANESSA OSPINA», que es como la importaba el consolidado histórico
(`tools/preauditoria_importar_consolidado.py`), y los de después «VANESA OSPINA», el
nombre de su usuario en el motor.

Yesid, 09-12-2026 (G-73: «B: confirmo todas»): «Corregir con una herramienta con
piloto». Aquí están las reglas; la herramienta es `tools/corregir_nombre_de_la_gestora.py`.

Se cambia solo la columna `auditor` de `preaud_facturas` y de `preaud_factura_eventos`.
Cada cambio queda en «Registro de actividad» (CORREGIR_NOMBRE_GESTORA), con el nombre de antes, y
`deshacer` lo devuelve, salvo que alguien lo haya cambiado después.
"""

from __future__ import annotations

from typing import Any

from app.models.db import AuditLogRecord, FacturaEventoRecord, FacturaPreauditoriaRecord

#: El nombre como quedó guardado → el nombre que queda (PA-03).
NOMBRES_QUE_SE_CORRIGEN = {"VANESSA OSPINA": "VANESA OSPINA"}

ACCION = "CORREGIR_NOMBRE_GESTORA"
ACCION_DESHECHA = "CORREGIR_NOMBRE_GESTORA_DESHECHO"

#: Las dos tablas, con el nombre que va en la nota de «Registro de actividad».
TABLAS = (
    (FacturaPreauditoriaRecord, "preaud_facturas"),
    (FacturaEventoRecord, "preaud_factura_eventos"),
)


def candidatas(db: Any) -> list[tuple[str, Any]]:
    """Los registros con el nombre que se corrige: (tabla, registro), del más viejo."""
    salida: list[tuple[str, Any]] = []
    for modelo, tabla in TABLAS:
        filas = (
            db.query(modelo)
            .filter(modelo.auditor.in_(tuple(NOMBRES_QUE_SE_CORRIGEN)))
            .order_by(modelo.id.asc())
            .all()
        )
        salida.extend((tabla, f) for f in filas)
    return salida


def diagnostico(db: Any) -> dict:
    """Cuántos registros tiene cada nombre, en cada tabla. Solo lee."""
    por_tabla: dict[str, dict[str, int]] = {}
    for modelo, tabla in TABLAS:
        cuenta: dict[str, int] = {}
        for viejo, nuevo in NOMBRES_QUE_SE_CORRIGEN.items():
            for nombre in (viejo, nuevo):
                cuenta[nombre] = db.query(modelo).filter(modelo.auditor == nombre).count()
        por_tabla[tabla] = cuenta
    return {"por_tabla": por_tabla, "por_corregir": len(candidatas(db))}


def _nota(*, accion: str, tabla: str, registro_id: int, antes: str, ahora: str, quien: str):
    return AuditLogRecord(
        usuario_email=(quien or "")[:200] or None,
        accion=accion,
        tabla=tabla,
        registro_id=registro_id,
        campo="auditor",
        valor_anterior=antes,
        valor_nuevo=ahora,
        detalle=(
            f"PA-03: «{antes}» y «{ahora}» son la misma gestora; queda «{ahora}» (P-271)."
            if accion == ACCION
            else f"Vuelve «{ahora}»: se deshizo la corrección del nombre (P-271)."
        ),
    )


def corregir(db: Any, *, quien: str, solo_uno: bool = False) -> dict:
    """Pone el nombre que queda. Con `solo_uno`, solo al registro más viejo (el piloto).
    Anota cada cambio. Hace commit."""
    pendientes = candidatas(db)
    if solo_uno:
        pendientes = pendientes[:1]
    hechos: list[tuple[str, int]] = []
    for tabla, fila in pendientes:
        antes = fila.auditor or ""
        ahora = NOMBRES_QUE_SE_CORRIGEN.get(antes)
        if not ahora:
            continue
        fila.auditor = ahora
        db.add(
            _nota(
                accion=ACCION,
                tabla=tabla,
                registro_id=fila.id,
                antes=antes,
                ahora=ahora,
                quien=quien,
            )
        )
        hechos.append((tabla, fila.id))
    db.commit()
    return {"corregidos": len(hechos), "registros": hechos, "quedan": len(candidatas(db))}


def deshacer(db: Any, *, quien: str) -> dict:
    """Devuelve el nombre de antes, salvo que alguien lo haya cambiado después."""
    A = AuditLogRecord
    ultimas: dict[tuple[str, int], Any] = {}
    for n in db.query(A).filter(A.accion == ACCION, A.campo == "auditor").order_by(A.id.asc()):
        if n.registro_id is not None:
            ultimas[(n.tabla, n.registro_id)] = n
    modelos = {tabla: modelo for modelo, tabla in TABLAS}
    devueltos = 0
    for (tabla, registro_id), nota in ultimas.items():
        modelo = modelos.get(tabla)
        fila = db.get(modelo, registro_id) if modelo else None
        if fila is None or (fila.auditor or "") != (nota.valor_nuevo or ""):
            continue
        fila.auditor = nota.valor_anterior or None
        db.add(
            _nota(
                accion=ACCION_DESHECHA,
                tabla=tabla,
                registro_id=registro_id,
                antes=nota.valor_nuevo or "",
                ahora=nota.valor_anterior or "",
                quien=quien,
            )
        )
        devueltos += 1
    db.commit()
    return {"devueltos": devueltos}
