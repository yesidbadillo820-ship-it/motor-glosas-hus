"""Glosas asignadas a un gestor, para las pruebas que actúan como gestor.

20-11-2026 (PN-65): el gestor sube y mira en «Radicar respuestas a glosas» solo
las facturas que el libro de recepción le asignó (`app/services/
asignacion_de_facturas.py`). Las pruebas viejas que suben un Excel como gestor
ahora tienen que decir de quién es cada factura, como pasa en el PC: la factura
llega primero por el libro de recepción, con su GESTOR.
"""

from __future__ import annotations

from typing import Iterable

from app.models.db import GlosaRecord


def asignar(
    db,
    correo: str,
    facturas: Iterable[str],
    eps: str = "COOSALUD EPS-S",
    gestor_nombre: str = "",
) -> list[GlosaRecord]:
    """Una glosa por factura, asignada a `correo` (como la deja el libro de
    recepción cuando reconoce al gestor)."""
    glosas = []
    for factura in facturas:
        g = GlosaRecord(
            eps=eps,
            factura=factura,
            codigo_glosa="SO0101",
            etapa="OBJECION",
            valor_objetado=100000.0,
            estado="PENDIENTE",
            workflow_state="RESPONDIDA",
            auditor_email=correo,
            gestor_nombre=gestor_nombre or None,
        )
        db.add(g)
        glosas.append(g)
    db.commit()
    return glosas
