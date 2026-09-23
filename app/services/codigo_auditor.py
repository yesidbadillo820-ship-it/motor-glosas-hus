"""El código interno de un usuario, para mostrar en vez de su nombre.

23-09-2026, pedido de Yesid sobre el PDF del oficio de devolución (el que se
entrega a Facturación): que en vez de "ELIAS CARVAJAL" salga su código
interno, ejemplo "glosashus15" — el mismo prefijo que ya usa como usuario y
como contraseña inicial (ver el sembrado de `USUARIOS_CORPORATIVOS` en
`app/main.py`). En el resto de pantallas el nombre real sigue igual: esto
es solo para lo que se le entrega a otra área.

El código no se inventa ni se guarda en una tabla aparte: es el prefijo del
correo corporativo (`glosashus15@sinacsc.com` → `glosashus15`), que ya es
único por usuario y ya vive en `UsuarioRecord.email`.
"""

from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from app.models.db import UsuarioRecord


def codigo_de_usuario(u: UsuarioRecord) -> str:
    """El código del usuario que está actuando (para guardarlo al momento).

    Si por lo que sea el correo no trae prefijo, se cae al nombre — nunca
    una celda vacía.
    """
    correo = (u.email or "").strip()
    prefijo = correo.split("@", 1)[0].strip()
    return prefijo or (u.nombre or "").strip() or "SIN CODIGO"


def codigo_desde_nombre(db: Session, nombre: str) -> Optional[str]:
    """Reconstruye el código a partir del NOMBRE, para oficios de antes de
    este cambio (que no guardaron el código al crearse).

    Busca en `UsuarioRecord` por nombre exacto (sin mayúsculas ni espacios de
    más). Si el nombre le pertenece a varios usuarios a la vez —el caso real
    del "EQUIPO ASEGURADORAS", que comparte nombre entre 4 correos— no hay
    forma de saber cuál de ellos lo generó: se devuelve `None` y quien llama
    decide el respaldo (mostrar el nombre tal cual, nunca adivinar un código
    que puede ser el de otra persona).
    """
    buscado = (nombre or "").strip()
    if not buscado:
        return None
    candidatos = (
        db.query(UsuarioRecord)
        .filter(UsuarioRecord.nombre.isnot(None))
        .filter(UsuarioRecord.nombre.ilike(buscado))
        .all()
    )
    if len(candidatos) != 1:
        return None
    return codigo_de_usuario(candidatos[0])
