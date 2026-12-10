"""El PDF radicable de una glosa: el que baja la Bandeja y el que se le manda a la entidad.

Uno solo para:
- el botón «PDF radicable» de la Bandeja (`/glosas/{id}/dictamen.pdf`);
- el paquete de «Radicar respuestas por entidad» (`/glosas/lote/pdf-zip`);
- el correo que envía el motor desde el buzón del hospital (P-258,
  `app/services/envio_de_la_respuesta.py`).

Vivía en el router de glosas como `_pdf_radicable`. Se pasó aquí el 26-11-2026 para
que el envío del correo use exactamente el mismo papel, sin copiar la lógica.
"""

from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session


def pdf_radicable(
    db: Session, glosa, elaborado: str = "", paciente_visible: Optional[str] = None
) -> Optional[tuple[bytes, str]]:
    """(el PDF radicable de la glosa, su nombre), o None si no tiene dictamen.

    23-11-2026 (PN-82): la glosa del libro cuyos conceptos se contestaron en
    «Analizar» sale con un PDF de todos sus conceptos, como el consolidado del
    lote, con lo último que se respondió en cada uno. 25-11-2026 (HUS0000577566,
    FAMISANAR): el paquete no lo sabía y metía el dictamen viejo de la glosa del
    libro (el del 17-11, con todos los códigos en $ 435.000).
    """
    from app.services import respuesta_del_concepto as _rdc
    from app.services.detector_requiere_soportes import sin_dictamen_real
    from app.services.dictamen_pdf import (
        generar_pdf_consolidado,
        generar_pdf_dictamen,
        nombre_archivo_consolidado,
        nombre_archivo_pdf,
    )

    papel = _rdc.papel_de_la_glosa_del_libro(db, glosa)
    if papel is not None and papel[0]:
        hojas, faltan = papel
        return (
            generar_pdf_consolidado(hojas, faltan, elaborado=elaborado),
            nombre_archivo_consolidado(glosa.factura or ""),
        )
    if sin_dictamen_real(glosa.dictamen):
        return None
    # P-158: `paciente_visible` son las iniciales para quien no ve al paciente. El
    # consolidado de la factura no imprime el paciente.
    return generar_pdf_dictamen(glosa, paciente_visible), nombre_archivo_pdf(glosa)
