"""Marcar radicadas, con un GI, las respuestas LISTO de una entidad (01-12-2026, «la 3»).

Yesid pegó el 01-12-2026 la propuesta de procesar la cartera por EPS. Se le mostró lo que
el motor ya hacía y lo que faltaba. La tercera pieza era esta: «"Marcar radicada" se hace
glosa por glosa; solo el correo junta varias facturas en un envío por GI (PN-87). Falta
hacer lo mismo con todo lo LISTO de una entidad, en un solo paso». Él contestó: «dale,
hágalo primero y después la 3».

QUÉ HACE. El gestor ya radicó ante la entidad las respuestas de varias facturas: en el
portal sin robot, en físico, o mandó él mismo el correo. «Radicar respuestas por entidad»
las marca radicadas de una vez, con el mismo GI, como «Marcar radicada» una por una
(`radicacion_eps.dejar_radicada`). Y arma la carpeta del GI una sola vez, como el correo
de PN-87 (`envio_de_la_respuesta._enviar`):
- en SOPORTES, el PDF radicable de cada factura con su número por nombre, y con la
  primera lo que subió el gestor (el pantallazo del portal, el recibido, el correo…);
- el `<GI>.pdf`, con la carátula y el pie de cada hoja (G-53, MG-27), armado al final con
  todo.

LO QUE CUIDA, como el correo:
- todas son de la entidad que se abrió (y del gestor que las marca: PN-65, lo mira la
  ruta);
- cada escrito pasa los frenos: ni el borrador del piloto sin liberar, ni el NO LISTO, ni
  lo que frenan los de hoy (`envio_de_la_respuesta.lo_que_frena_el_escrito`);
- ninguna estaba ya radicada, y todas tienen su PDF;
- el GI tiene la forma de un GI, y va la evidencia;
- máximo `TOPE` facturas por vez, las mismas de un correo.

Si una no pasa, no se marca ninguna, y se dice cuál y por qué.

LO QUE NO HACE: no envía nada a la entidad. Deja anotado lo que el gestor ya hizo, con
el GI y la evidencia.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Iterable, Optional

from app.core.logging_utils import logger

#: Cuántas facturas se marcan por vez: las mismas que lleva un correo (PN-87). Cada una
#: arma su PDF radicable, y el túnel del PC corta a los 100 segundos.
TOPE = 30
ACCION = "RADICAR_POR_ENTIDAD"


class NoSeMarca(Exception):
    """Por qué no se marcó ninguna. `motivo` es la clave para la pantalla."""

    def __init__(self, mensaje: str, motivo: str, codigo_http: int = 409):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.motivo = motivo
        self.codigo_http = codigo_http


@dataclass
class Resultado:
    gi: str
    entidad: str
    radicadas: list[str] = field(default_factory=list)
    carpeta: Any = None  # carpeta_del_gi.CarpetaDelGI
    aviso_carpeta: str = ""
    zip: bytes = b""


def _factura(g: Any) -> str:
    return g.factura or f"glosa {g.id}"


def de_otra_entidad(db: Any, glosas: list[Any], entidad: str) -> list[Any]:
    """Las que no son de `entidad`, con el mismo filtro del lote de «Radicar respuestas
    por entidad» (`bandeja_glosas._de_la_entidad`)."""
    from app.models.db import GlosaRecord
    from app.services.bandeja_glosas import _de_la_entidad

    ids = [g.id for g in glosas]
    suyas = {
        gid
        for (gid,) in _de_la_entidad(
            db.query(GlosaRecord.id).filter(GlosaRecord.id.in_(ids)), entidad
        )
    }
    return [g for g in glosas if g.id not in suyas]


def lo_que_frena(db: Any, g: Any) -> Optional[str]:
    """Por qué esta glosa no se puede marcar radicada en el paso de la entidad, o None."""
    from app.services.envio_de_la_respuesta import lo_que_frena_el_escrito
    from app.services.radicacion_eps import esta_radicada_ante_la_entidad

    if esta_radicada_ante_la_entidad(g):
        return f"ya está radicada (N° {g.numero_radicado or 'sin número'})"
    return lo_que_frena_el_escrito(db, g)


def marcar_radicadas(
    db: Any,
    glosas: Iterable[Any],
    usuario: Any,
    consecutivo: str,
    *,
    entidad: str,
    evidencias: list[tuple[str, bytes]],
    fecha: Optional[date] = None,
    observacion: str = "",
) -> Resultado:
    """Marca radicadas con el GI `consecutivo` las glosas de `entidad` que el gestor ya
    radicó, y arma la carpeta del GI. Todo o nada: si una no pasa, `NoSeMarca`. Un GI mal
    escrito o una evidencia que no sirve: `carpeta_del_gi.DatoMalo`."""
    from app.services import carpeta_del_gi as cg
    from app.services.envio_de_la_respuesta import las_facturas, nombre_del_adjunto
    from app.services.pdf_radicable import pdf_radicable
    from app.services.radicacion_eps import dejar_radicada

    unicas = list({g.id: g for g in glosas}.values())
    entidad = (entidad or "").strip()
    if not unicas:
        raise NoSeMarca("No hay facturas que marcar.", "SIN_FACTURAS", 400)
    if not entidad:
        raise NoSeMarca("Falta la entidad.", "SIN_ENTIDAD", 400)
    if len(unicas) > TOPE:
        raise NoSeMarca(
            f"Son {len(unicas)} facturas y se marcan hasta {TOPE} por vez. No se marcó "
            "ninguna: márquelas en dos tandas, con el mismo GI.",
            "MUCHAS",
            400,
        )
    gi = cg.consecutivo_valido(consecutivo)
    cg.revisar_la_evidencia(evidencias)

    ajenas = de_otra_entidad(db, unicas, entidad)
    if ajenas:
        raise NoSeMarca(
            f"{las_facturas([_factura(g) for g in ajenas])} no "
            f"{'es' if len(ajenas) == 1 else 'son'} de {entidad}. No se marcó ninguna.",
            "ENTIDADES",
        )
    frenos = [(g, f) for g in unicas if (f := lo_que_frena(db, g))]
    if frenos:
        raise NoSeMarca(
            "No se marcó ninguna: "
            + "; ".join(f"{_factura(g)} {motivo}" for g, motivo in frenos)
            + ". Arregle eso en la Bandeja y vuelva a marcarlas.",
            "FRENOS",
        )
    elaborado = getattr(usuario, "nombre", None) or getattr(usuario, "email", "") or ""
    pdfs: list[tuple[str, bytes]] = []
    sin_pdf: list[str] = []
    for g in unicas:
        hecho = pdf_radicable(db, g, elaborado=elaborado)
        if hecho is None:
            sin_pdf.append(_factura(g))
        else:
            pdfs.append((nombre_del_adjunto(g), hecho[0]))
    if sin_pdf:
        raise NoSeMarca(
            f"{las_facturas(sin_pdf)} no {'tiene' if len(sin_pdf) == 1 else 'tienen'} "
            "respuesta en el motor: no hay PDF para la carpeta del GI. No se marcó ninguna.",
            "SIN_PDF",
        )

    nota = (
        f"Marcada en «Radicar respuestas por entidad» con {len(unicas)} factura(s) de "
        f"{entidad}, con el GI {gi}."
    )
    texto = " | ".join(t for t in (nota, (observacion or "").strip()) if t)
    resultado = Resultado(gi=gi, entidad=entidad)
    for g in unicas:
        dejar_radicada(db, g, usuario, gi, texto, fecha=fecha)
        resultado.radicadas.append(_factura(g))

    try:
        _armar_la_carpeta(db, gi, unicas, pdfs, evidencias, usuario, resultado)
    except Exception as e:  # noqa: BLE001 — ya quedaron radicadas: se dice qué faltó
        logger.warning(f"[{ACCION}] {gi}: la carpeta no se armó después de marcarlas: {e!r}")
        db.rollback()
        detalle = cg.explicar_error_de_disco(e) if isinstance(e, OSError) else type(e).__name__
        resultado.aviso_carpeta = (
            f"Quedaron radicadas con el {gi}, pero la carpeta del GI no se armó ({detalle}). "
            "Ármela con «Carpeta del GI» desde la Bandeja, con la misma evidencia."
        )
    return resultado


def _armar_la_carpeta(
    db: Any,
    gi: str,
    glosas: list[Any],
    pdfs: list[tuple[str, bytes]],
    evidencias: list[tuple[str, bytes]],
    usuario: Any,
    resultado: Resultado,
) -> None:
    """Lo de cada factura con su nombre en SOPORTES; la evidencia, con la primera. El PDF
    del GI se arma una vez al final, con todo, como el correo de PN-87."""
    from app.repositories.audit_repository import AuditRepository
    from app.services import carpeta_del_gi as cg

    try:
        filas = cg.filas_del_gi(db, gi, glosas[0])
    except Exception:  # noqa: BLE001 — la evidencia vale más que el resumen (MG-27)
        logger.exception(f"[{ACCION}] {gi}: el resumen de la carátula no se armó")
        db.rollback()
        filas = None
    guardados: list[str] = []
    ya_estaban: list[str] = []
    fuera: list[str] = []
    for i, (g, pdf) in enumerate(zip(glosas, pdfs)):
        # La evidencia va aparte: con el PDF podría pasar del máximo de archivos por vez.
        for archivos in [evidencias, [pdf]] if i == 0 else [[pdf]]:
            parte = cg.agregar_a_la_carpeta(gi, g.factura or "", archivos, armar_pdf=False)
            guardados += parte.guardados
            ya_estaban += parte.ya_estaban
            fuera += parte.fuera_del_pdf
    carpeta = cg.armar_la_carpeta(
        gi, resumen=filas, guardados=guardados, ya_estaban=ya_estaban, fuera_del_pdf=fuera
    )
    resultado.carpeta = carpeta
    resultado.zip = cg.zip_de_la_carpeta(carpeta.carpeta)
    for g in glosas:
        AuditRepository(db).registrar(
            usuario_email=usuario.email,
            usuario_rol=usuario.rol,
            accion="CARPETA_GI",
            tabla="historial",
            registro_id=g.id,
            campo="consecutivo_gi",
            valor_anterior=None,
            valor_nuevo=gi,
            detalle=(
                f"{gi}: {len(carpeta.guardados)} archivo(s) en {carpeta.carpeta}; {gi}.pdf con "
                f"{carpeta.hojas} hoja(s). Del paso de la entidad ({len(glosas)} facturas)."
            ),
        )
