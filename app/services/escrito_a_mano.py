"""«Corregir a mano», sin la pantalla: lo que guardan el botón y la herramienta.

P-256 (26-11-2026; Yesid: «haga las dos»): el gestor cambia el escrito él mismo, sin IA,
y el texto pasa por los frenos (`escrito_cambiado`). Los renglones del mismo grupo con
el escrito de antes reciben el nuevo (MG-24).

30-11-2026 (HUS0000566818, SALUD TOTAL). Yesid: «EN LUGAR DE YO COLOCARLE ESE ESCRITO A
MANO LO PUEDES COLOCAR DIRECTAMENTE EN EL MOTOR CON UN CODIGO DE UNA VEZ». La ruta de
«✍ Corregir a mano» y la herramienta `tools/pegar_escritos_en_el_motor.py` guardan con
este mismo código: los frenos, los renglones gemelos, «Auditoría» y la versión. Antes
todo esto vivía en la ruta, y la herramienta lo habría tenido que copiar.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Optional

logger = logging.getLogger(__name__)

#: El motivo de la ruta cuando el texto es el mismo (409). La herramienta lo reconoce
#: para volver a pasar el escrito por los frenos sin cambiarlo.
NO_CAMBIO = "El escrito no cambió: no se guardó nada."


class NoSeGuardo(Exception):
    """Lo que no se guardó, con el código que contesta la ruta (409) y el porqué."""

    def __init__(self, codigo: int, mensaje: str):
        super().__init__(mensaje)
        self.codigo = codigo
        self.mensaje = mensaje


def dictamen_con_el_escrito(
    dictamen: str, texto: str, normas: Optional[list[str]] = None
) -> tuple[str, str]:
    """El dictamen con el escrito nuevo y, si se dan, las normas del FUNDAMENTO
    NORMATIVO (ya revisadas), y qué cambió: «el escrito», «el fundamento normativo» o
    los dos. `normas` en None deja el recuadro como estaba.

    `NoSeGuardo` (409) si nada cambió, o si el dictamen no tiene dónde va el escrito
    o ya no trae el recuadro del fundamento."""
    from app.services.escrito_del_dictamen import (
        NOTA_CORREGIDO_A_MANO,
        cambiar_el_escrito,
        cambiar_el_fundamento,
        escrito_del_dictamen,
        normas_del_fundamento,
    )

    texto = (texto or "").replace("\r\n", "\n").strip()
    actual = escrito_del_dictamen(dictamen) or ""
    cambia_el_escrito = re.sub(r"\s+", " ", texto) != re.sub(r"\s+", " ", actual)
    # 28-11-2026: las normas del FUNDAMENTO NORMATIVO, como las dejó el gestor. Antes
    # el recuadro se quedaba con las que la IA escogió para el escrito de antes, y así
    # iba al PDF radicable (FAMISANAR HUS0000576192, 27-11).
    pidio_normas = normas is not None
    normas_de_antes = normas_del_fundamento(dictamen)
    if normas is not None:
        if normas_de_antes is None:
            if normas:
                raise NoSeGuardo(
                    409,
                    "Este dictamen ya no trae el recuadro del fundamento normativo: vuelva a "
                    "abrir «Corregir a mano». No se guardó nada.",
                )
            normas = None
        elif normas == normas_de_antes:
            normas = None
    if not cambia_el_escrito and normas is None:
        if pidio_normas and normas_de_antes is not None:
            raise NoSeGuardo(
                409, "Ni el escrito ni el fundamento normativo cambiaron: no se guardó nada."
            )
        raise NoSeGuardo(409, NO_CAMBIO)
    nuevo_html = dictamen
    if cambia_el_escrito:
        nuevo_html, encontrado = cambiar_el_escrito(
            nuevo_html, texto, nota=NOTA_CORREGIDO_A_MANO, escapar=True
        )
        if not encontrado:
            raise NoSeGuardo(
                409,
                "No se encontró dónde va el escrito en este dictamen. Vuelva a analizar el "
                "concepto y corríjalo después.",
            )
        # 10-12-2026 (HUS0000580254): el recuadro rojo del quality gate era del escrito
        # de la IA, que ya cambió una persona. Ver `sin_el_recuadro_no_aprobado`.
        from app.services.quality_gate_adapter import sin_el_recuadro_no_aprobado

        nuevo_html = sin_el_recuadro_no_aprobado(nuevo_html)
    if normas is not None:
        nuevo_html, _ = cambiar_el_fundamento(nuevo_html, normas)
    que_cambio = (
        "el escrito y el fundamento normativo"
        if cambia_el_escrito and normas is not None
        else ("el escrito" if cambia_el_escrito else "el fundamento normativo")
    )
    return nuevo_html, que_cambio


def guardar(db: Any, glosa: Any, nuevo_html: str, *, que_cambio: str, quien: str, rol: str = "", gemelos: bool = True) -> dict:  # fmt: skip
    """Guarda `nuevo_html` como lo guarda «Corregir a mano»: pasa por los frenos del
    escrito, queda LISTO o NO LISTO con su motivo (`veredicto_origen` A_MANO), pasa a
    los renglones gemelos que tenían el escrito de antes (MG-24), y deja su renglón en
    «Auditoría» y su versión. Hace commit. Devuelve lo que la pantalla necesita.

    Con `gemelos=False` no pasa a los gemelos: la respuesta de la médica del trámite de
    DGH es de un solo renglón, y cada gemelo trae la suya (MG-33)."""
    from app.core.tz import ahora_utc
    from app.repositories.audit_repository import AuditRepository
    from app.services import escrito_cambiado as _ec
    from app.services import respuesta_del_concepto as _rdc
    from app.services.escrito_del_dictamen import normas_del_fundamento

    revision = _ec.revisar(glosa, nuevo_html, dictamen_anterior=glosa.dictamen, de_una_persona=True)
    antes = glosa.dictamen
    glosa.dictamen = revision.dictamen
    glosa.dictamen_generado_en = ahora_utc()
    _ec.guardar_el_veredicto(glosa, revision, _ec.ORIGEN_A_MANO)
    db.commit()
    pasaron = 0
    if gemelos and getattr(glosa, "responde_concepto_id", None):
        try:
            pasaron = _rdc.pasar_el_cambio_a_los_gemelos(db, glosa, antes=antes, quien=quien)
        except Exception as _e_gem:  # noqa: BLE001 — la corrección ya quedó guardada
            db.rollback()
            logger.warning(f"[MG-24] la corrección a mano no pasó a los gemelos: {_e_gem}")
    AuditRepository(db).registrar(
        usuario_email=quien,
        usuario_rol=rol,
        accion="CORREGIR_A_MANO",
        tabla="historial",
        registro_id=glosa.id,
        campo="dictamen",
        detalle=(
            f"El gestor corrigió {que_cambio} a mano, sin IA. Quedó "
            + ("NO LISTO" if revision.bloqueado else "LISTO")
            + (f" ({'; '.join(revision.motivos[:3])})" if revision.motivos else "")
            + "."
        )[:500],
    )
    try:
        from app.api.routers.versiones import guardar_version

        guardar_version(
            db=db,
            glosa_id=glosa.id,
            dictamen_html=revision.dictamen,
            accion="A_MANO",
            autor_email=quien,
            mensaje_refinar=f"Corregido a mano, sin IA: {que_cambio}",
        )
    except Exception as _e_ver:  # noqa: BLE001 — la corrección ya quedó guardada
        logger.warning(f"[A-MANO] la versión no quedó guardada: {_e_ver}")
    return {
        "dictamen_html": revision.dictamen,
        "guardado": True,
        "gemelos": pasaron,
        "normas": normas_del_fundamento(revision.dictamen),
        # 28-11-2026: la pantalla dice que «Por qué este veredicto» es del análisis.
        "veredicto_origen": _ec.ORIGEN_A_MANO,
        **_ec.lo_que_dice(revision),
    }
