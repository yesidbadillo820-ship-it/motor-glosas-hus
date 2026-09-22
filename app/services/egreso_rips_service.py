"""Los meses desde el egreso, para el Excel del consolidado y los envíos.

22-09-2026, pedido de Yesid: «que salga cuántos meses —solo meses, nada de
9 meses y 22 días— desde el egreso de la factura». El egreso es la fecha de
salida del paciente y vive en el RIPS del servidor de facturación
electrónica, no en el consolidado. Este servicio la consigue así:

  1. **Primero la memoria** (`preaud_egresos_rips`): lo ya leído sale gratis.
  2. **Lo que falte se lee del servidor**, pero con un presupuesto de tiempo:
     la conexión del motor corta las respuestas largas, así que cada export
     lee las que alcance y deja el resto anotado como pendiente. El export
     siguiente arranca donde quedó — la memoria se va llenando sola.
  3. **Las lecturas fallidas también se recuerdan** (sin RIPS, ilegible…)
     para no gastar cada export buscando lo mismo; a los 7 días se
     reintenta, por si facturación ya subió el archivo.

Si la ruta del servidor no está configurada, se dice — no se finge que las
facturas no tienen RIPS.
"""

from __future__ import annotations

import time
from datetime import UTC, date, datetime, timedelta
from typing import Iterable, Optional

from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.logging_utils import logger
from app.models.db import EgresoRipsRecord
from app.services.prescripcion_adres import meses_completos_entre
from app.services.rips_fechas_atencion import fechas_de_archivo
from app.services.rips_localizador import localizar, raiz_facturacion_electronica

# Tiempo máximo por corrida leyendo RIPS del servidor. La conexión del motor
# (el túnel) corta las respuestas que pasan de ~100 segundos: se deja margen
# para que el Excel alcance a armarse y bajar.
PRESUPUESTO_SEGUNDOS = 45.0

# Una lectura fallida se reintenta pasados estos días.
REINTENTO_FALLIDAS_DIAS = 7

NOTA_SIN_RUTA = "ruta del servidor sin configurar"
NOTA_PENDIENTE = "pendiente de leer (vuelva a exportar)"
NOTA_SIN_MEMORIA = "la memoria de egresos no está disponible (vuelva a exportar)"

# SQLite viejos aceptan máximo ~999 variables por consulta: la memoria se
# consulta por lotes para que un consolidado de miles de facturas no tumbe
# el export (caso real 22-09-2026: el Excel salió con error 500).
LOTE_CONSULTA = 500


def _memoria_de(db: Session, facturas: list[str]) -> Optional[dict[str, EgresoRipsRecord]]:
    """Lo ya aprendido de estas facturas, por lotes.

    Si la tabla no existe —el arranque del motor tolera una base bloqueada y
    sigue sin crearla (caso real 22-09-2026: el export contestó error 500 por
    «no such table»)— se crea aquí mismo y se sigue con la memoria vacía.
    Si ni eso se puede, devuelve `None`: sin memoria no se lee ni se guarda,
    pero el Excel sale igual, con su nota.
    """
    try:
        memoria: dict[str, EgresoRipsRecord] = {}
        for i in range(0, len(facturas), LOTE_CONSULTA):
            lote = facturas[i : i + LOTE_CONSULTA]
            for r in db.query(EgresoRipsRecord).filter(EgresoRipsRecord.factura.in_(lote)).all():
                memoria[r.factura] = r
        return memoria
    except OperationalError:
        db.rollback()
        try:
            EgresoRipsRecord.__table__.create(bind=db.get_bind(), checkfirst=True)
            logger.warning(
                "La tabla preaud_egresos_rips no existía (el arranque no pudo "
                "crearla): se creó ahora y la memoria arranca vacía."
            )
            return {}
        except Exception:
            db.rollback()
            logger.exception("No se pudo crear la tabla preaud_egresos_rips")
            return None


def _meses(egreso: Optional[datetime], hoy: date) -> Optional[int]:
    if egreso is None:
        return None
    return meses_completos_entre(egreso.date() if isinstance(egreso, datetime) else egreso, hoy)


def _dictamen(reg: EgresoRipsRecord, hoy: date) -> dict:
    if reg.fecha_egreso is not None:
        return {
            "fecha_egreso": reg.fecha_egreso,
            "meses": _meses(reg.fecha_egreso, hoy),
            "egreso_deducido": bool(reg.egreso_deducido),
            "nota": "",
        }
    return {
        "fecha_egreso": None,
        "meses": None,
        "egreso_deducido": False,
        "nota": reg.problema or "sin fecha de egreso en el RIPS",
    }


def guardar_egreso(
    db: Session, factura: str, fechas, archivo: str = "", problema: str = ""
) -> None:
    """Anota en la memoria lo que se acaba de leer del servidor.

    `fechas` es el `FechasAtencion` del lector oficial (o `None` si ni
    siquiera se encontró el RIPS). La escribe también la revisión de atención
    del ADRES: cada factura que un gestor audita queda aprendida y el Excel
    sale más completo sin costo extra.
    """
    factura = (factura or "").strip()
    if not factura:
        return
    reg = db.query(EgresoRipsRecord).filter(EgresoRipsRecord.factura == factura).one_or_none()
    if reg is None:
        reg = EgresoRipsRecord(factura=factura)
        db.add(reg)
    if fechas is not None and fechas.fecha_egreso is not None:
        reg.fecha_egreso = fechas.fecha_egreso
        reg.egreso_deducido = bool(fechas.egreso_deducido)
        reg.archivo = fechas.archivo or archivo or None
        reg.problema = None
    else:
        # Un fallo nuevo no borra un egreso ya aprendido: saber es mejor que
        # olvidar por un tropiezo de red.
        if reg.fecha_egreso is None:
            reg.problema = (
                (fechas.problema if fechas is not None else "") or problema or "sin RIPS"
            )[:300]
            reg.archivo = (fechas.archivo if fechas is not None else archivo) or reg.archivo
    reg.leido_en = datetime.now(UTC)


def egresos_de(
    db: Session,
    filas: Iterable[tuple[str, object]],
    presupuesto_segundos: float = PRESUPUESTO_SEGUNDOS,
    hoy: Optional[date] = None,
) -> dict[str, dict]:
    """El egreso (y los meses) de cada factura, memoria primero.

    `filas` son parejas `(factura, fecha_factura)` — la fecha decide en qué
    carpeta del servidor se busca el RIPS. Devuelve, por factura:
    `{"fecha_egreso", "meses", "egreso_deducido", "nota"}`; cuando `meses` es
    `None`, `nota` dice por qué (sin RIPS, pendiente, ruta sin configurar…).
    """
    hoy = hoy or date.today()
    pedidas: list[tuple[str, object]] = []
    vistas: set[str] = set()
    for factura, f_factura in filas:
        f = (factura or "").strip()
        if f and f not in vistas:
            vistas.add(f)
            pedidas.append((f, f_factura))

    salida: dict[str, dict] = {}
    if not pedidas:
        return salida

    en_memoria = _memoria_de(db, [f for f, _ in pedidas])
    sin_dato = {"fecha_egreso": None, "meses": None, "egreso_deducido": False}
    if en_memoria is None:
        # Sin memoria no se lee ni se guarda: leer sin poder anotar gastaría
        # el presupuesto de cada export en lo mismo. El estado se cura solo
        # (el próximo export o el próximo arranque crean la tabla).
        return {factura: dict(sin_dato, nota=NOTA_SIN_MEMORIA) for factura, _ in pedidas}

    raiz = raiz_facturacion_electronica()
    limite = time.monotonic() + max(presupuesto_segundos, 0.0)
    tope_reintento = datetime.now(UTC) - timedelta(days=REINTENTO_FALLIDAS_DIAS)
    hubo_lecturas = False

    for factura, f_factura in pedidas:
        reg = en_memoria.get(factura)
        if reg is not None and reg.fecha_egreso is not None:
            salida[factura] = _dictamen(reg, hoy)
            continue
        fallo_fresco = (
            reg is not None
            and reg.fecha_egreso is None
            and reg.leido_en is not None
            and reg.leido_en.replace(tzinfo=reg.leido_en.tzinfo or UTC) > tope_reintento
        )
        if fallo_fresco:
            salida[factura] = _dictamen(reg, hoy)
            continue
        if not raiz:
            salida[factura] = dict(sin_dato, nota=NOTA_SIN_RUTA)
            continue
        if time.monotonic() > limite:
            salida[factura] = dict(sin_dato, nota=NOTA_PENDIENTE)
            continue
        # Lectura de verdad, dentro del presupuesto. Un tropiezo con UNA
        # factura (el share que se cae a mitad de camino, un archivo raro)
        # anota su nota y sigue: nunca tumba el Excel completo.
        try:
            ubicado = localizar(factura, f_factura, raiz=raiz)
            fechas = fechas_de_archivo(ubicado.ruta) if ubicado.encontrado else None
            guardar_egreso(
                db,
                factura,
                fechas,
                problema=ubicado.problema or "no se encontró el RIPS en el servidor",
            )
            hubo_lecturas = True
            reg = db.query(EgresoRipsRecord).filter(EgresoRipsRecord.factura == factura).one()
            salida[factura] = _dictamen(reg, hoy)
        except Exception:
            db.rollback()
            logger.exception("No se pudo leer/guardar el egreso de %s", factura)
            salida[factura] = dict(sin_dato, nota=NOTA_PENDIENTE)

    if hubo_lecturas:
        try:
            db.commit()
        except Exception:
            db.rollback()
            logger.exception("No se pudo guardar la memoria de egresos de esta corrida")
    return salida
