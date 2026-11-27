"""Nada sale a la entidad con un escrito que hoy no pase los frenos (27-11-2026).

POR QUÉ EXISTE. El escrito de la FOMAG HUS0000580849 se calificó «LISTO» el 17-11 con
los frenos de ese día. Con los de hoy sale NO LISTO: dice que la entidad pidió un
documento que su glosa no pide (MG-29), y cita entre comillas una frase del Acta 012
que no está en el corpus. Además se contradice: afirma el −15 % y cita el −20 %. Pero
el veredicto guardado seguía diciendo LISTO, y lo leen la Bandeja, el envío por correo
y el robot. Yesid, 27-11-2026: «los gestores que van a trabajar como van a saber que
efectivamente el escrito esta mal ellos como yo confiamos en la IA en el motor».

QUÉ HACE. Antes de que una respuesta salga a la entidad (el robot del portal o el
correo), el escrito vuelve a pasar por los frenos de hoy. Son los mismos de «✍
Corregir a mano» (`escrito_cambiado.revisar`): sin IA, sin costo y sin tocar el texto.
Si no pasa, la respuesta no sale. Su veredicto queda NO LISTO con el motivo, y la
Bandeja ya no dice «Listo para radicar».

- La glosa del libro contestada por conceptos (PN-82) se revisa concepto por concepto:
  cada escrito con la glosa que lo contesta.
- La herramienta `tools/recalificar_con_los_frenos_de_hoy.py` hace lo mismo con todo
  lo que está LISTO y no ha salido, para que la Bandeja diga la verdad desde ya.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Optional

from app.core.logging_utils import logger

#: Con qué origen queda el veredicto que pone esta revisión.
ORIGEN = "FRENOS_DE_HOY"


@dataclass
class LoQueFrena:
    """Lo que los frenos de hoy le encontraron a la respuesta de una glosa."""

    #: (la glosa que guarda el veredicto, sus motivos). En la glosa contestada por
    #: conceptos, una por concepto que no pasa: la glosa que lo contesta.
    frenadas: list[tuple[Any, list[str]]] = field(default_factory=list)
    #: El motivo para la pantalla y el libro: el primero, con el concepto que es.
    motivo: str = ""

    @property
    def frena(self) -> bool:
        return bool(self.motivo)


def _revisar(glosa: Any, dictamen: str) -> list[str]:
    """Los motivos que los frenos de hoy le ponen a ese escrito ([] si pasa).

    El dictamen va también como «el de antes». Así lo que el motor ya había escrito con
    lo que leyó al analizar sigue contando como fuente de los códigos (MG-29). Los
    recuadros que el análisis puso con los soportes se quedan como estaban."""
    from app.services.escrito_cambiado import revisar

    return list(revisar(glosa, dictamen, dictamen_anterior=dictamen).motivos)


def lo_que_frena(db: Any, glosa: Any) -> LoQueFrena:
    """¿El escrito que saldría a la entidad pasa hoy los frenos? Sin IA y sin guardar nada."""
    from app.services import respuesta_del_concepto as rdc
    from app.services.detector_requiere_soportes import sin_dictamen_real

    salida = LoQueFrena()
    try:
        if rdc.lo_contestan_sus_conceptos(db, glosa):
            for n, (concepto, copia) in enumerate(rdc.conceptos_y_sus_respuestas(db, glosa), 1):
                html = concepto.dictamen_html or ""
                if copia is None or not rdc._es_escrito(html):
                    continue
                motivos = _revisar(copia, html)
                if motivos:
                    salida.frenadas.append((copia, motivos))
                    if not salida.motivo:
                        cual = (concepto.codigo_glosa or "sin código").strip()
                        salida.motivo = f"Concepto {n} ({cual}): {motivos[0]}"
            return salida
        dictamen = str(getattr(glosa, "dictamen", "") or "")
        if sin_dictamen_real(dictamen):
            return salida
        motivos = _revisar(glosa, dictamen)
        if motivos:
            salida.frenadas.append((glosa, motivos))
            salida.motivo = motivos[0]
    except Exception as e:  # noqa: BLE001 — si la revisión se cae, no se frena a ciegas
        logger.warning(
            f"[FRENOS-DE-HOY] no se pudo revisar la glosa {getattr(glosa, 'id', '?')}: {e}"
        )
        return LoQueFrena()
    return salida


def guardar_no_listo(db: Any, glosa: Any, encontrado: LoQueFrena) -> bool:
    """Deja NO LISTO, con sus motivos, cada escrito que no pasó, sin tocar el texto.

    La huella es la del escrito guardado: la Bandeja y la ficha dicen NO LISTO de ese
    mismo escrito. En la glosa contestada por conceptos, el veredicto de la glosa del
    libro se recalcula con el de sus conceptos (`poner_al_dia`). Devuelve True si
    cambió algo. Hace commit."""
    from app.core.tz import ahora_utc
    from app.services import respuesta_del_concepto as rdc
    from app.services import veredicto_guardado as vg

    if not encontrado.frena:
        return False
    cambio = False
    for frenada, motivos in encontrado.frenadas:
        huella = vg.huella(getattr(frenada, "dictamen", None))
        if frenada.veredicto_radicar == vg.NO_LISTO and frenada.veredicto_huella == huella:
            continue
        frenada.veredicto_radicar = vg.NO_LISTO
        frenada.veredicto_motivos = json.dumps(motivos[:30], ensure_ascii=False)
        frenada.veredicto_faltan = json.dumps([], ensure_ascii=False)
        frenada.veredicto_en = ahora_utc()
        frenada.veredicto_huella = huella
        frenada.veredicto_origen = ORIGEN
        cambio = True
    if any(f is not glosa for f, _ in encontrado.frenadas):
        cambio = rdc.poner_al_dia(db, glosa) or cambio
    if cambio:
        db.commit()
        logger.info(
            f"[FRENOS-DE-HOY] glosa {getattr(glosa, 'id', '?')} ({getattr(glosa, 'factura', '')}) "
            f"queda NO LISTO: {encontrado.motivo}"
        )
    return cambio


def motivo_para_no_enviar(db: Any, glosa: Any) -> Optional[str]:
    """El motivo por el que esta respuesta no sale hoy, y su veredicto NO LISTO guardado.

    None si pasa. Lo usan el libro de radicación (el robot del portal) y el envío por
    correo, justo antes de que la respuesta salga a la entidad."""
    encontrado = lo_que_frena(db, glosa)
    if not encontrado.frena:
        return None
    try:
        guardar_no_listo(db, glosa, encontrado)
    except Exception as e:  # noqa: BLE001 — el freno vale aunque no se pueda anotar
        logger.warning(f"[FRENOS-DE-HOY] no se pudo guardar el NO LISTO: {e}")
        db.rollback()
    return (
        f"El escrito no pasa los frenos de hoy: {encontrado.motivo}. Corríjalo con «✍ "
        "Corregir a mano» o vuelva a analizarlo."
    )


# ── Lo que ya estaba LISTO: que la Bandeja diga la verdad desde ya ─────────────

#: Quién queda en «Auditoría» cuando la herramienta cambia un veredicto.
QUIEN = "herramienta:recalificar_con_los_frenos_de_hoy"


def las_listo_que_no_pasan(
    db: Any, *, entidad: str = "", limite: int = 0, al_avanzar: Any = None
) -> list[tuple[Any, LoQueFrena]]:
    """Las glosas que la Bandeja tiene LISTO, que todavía no salieron, y que hoy no pasan
    los frenos. Solo lee.

    Son las glosas del libro y las que se contestaron solas (no las copias que contestan
    un concepto: esas se miran con su glosa del libro). `al_avanzar(n)` avisa cada 100
    revisadas, para que la herramienta no se quede muda (mandamiento 6)."""
    from app.models.db import GlosaRecord
    from app.services import veredicto_guardado as vg
    from app.services.radicacion_eps import ESTADO_GLOSA_RADICADA

    consulta = (
        db.query(GlosaRecord)
        .filter(GlosaRecord.veredicto_radicar == vg.LISTO)
        .filter(GlosaRecord.responde_concepto_id.is_(None))
        .filter(GlosaRecord.workflow_state != ESTADO_GLOSA_RADICADA)
        .filter(GlosaRecord.workflow_state != "DUPLICADA_OCULTA")
    )
    if entidad.strip():
        consulta = consulta.filter(GlosaRecord.eps.ilike(f"%{entidad.strip()}%"))
    salida: list[tuple[Any, LoQueFrena]] = []
    for n, glosa in enumerate(consulta.order_by(GlosaRecord.id).all(), start=1):
        if al_avanzar is not None and n % 100 == 0:
            al_avanzar(n)
        encontrado = lo_que_frena(db, glosa)
        if encontrado.frena:
            salida.append((glosa, encontrado))
            if limite and len(salida) >= limite:
                break
    return salida


def recalificar(db: Any, frenadas: list[tuple[Any, LoQueFrena]], *, quien: str = QUIEN) -> int:
    """Deja NO LISTO cada una, con su motivo y su renglón en «Auditoría». Devuelve
    cuántas cambiaron. El escrito no se toca: se quita corrigiéndolo o analizándolo."""
    from app.models.db import AuditLogRecord

    cambiadas = 0
    for glosa, encontrado in frenadas:
        if not guardar_no_listo(db, glosa, encontrado):
            continue
        db.add(
            AuditLogRecord(
                usuario_email=quien[:200],
                usuario_rol="herramienta",
                accion="RECALIFICAR_FRENOS_DE_HOY",
                tabla="historial",
                registro_id=glosa.id,
                campo="veredicto_radicar",
                valor_anterior="LISTO",
                valor_nuevo="NO_LISTO",
                detalle=(f"factura {getattr(glosa, 'factura', '') or '-'} · {encontrado.motivo}")[
                    :2000
                ],
            )
        )
        db.commit()
        cambiadas += 1
    return cambiadas
