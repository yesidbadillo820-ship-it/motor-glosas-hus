"""La tabla de trabajos del agente y la bitácora del piloto (17-12-2026, Fase 0).

- `reclamar`: la reclamación atómica de la glosa (hallazgo A10). Inserta el trabajo con
  `activo = 1`; el índice único parcial `ux_agente_trabajos_glosa_activa` no deja otro
  activo para la misma glosa, ni desde otro proceso. Antes de reclamar, cierra como
  ERROR el trabajo de esa glosa que quedó activo más de `config.MINUTOS_DE_UN_TRABAJO`
  (el motor se reinició a mitad): nunca queda colgado.
- `cerrar`: deja el trabajo en su estado final, con sus pasos y su resultado resumidos.
  No guarda: el orquestador confirma el trabajo, la glosa y la bitácora en una sola
  transacción.
- `registrar_bitacora`: la fila de `auto_pilot_bitacora`, con un JSON de soportes que
  siempre es válido aunque haya muchos (hallazgo A8).

Sin datos de pacientes: ids, conteos y tipos de soporte.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy.exc import IntegrityError

from app.models.db import AgenteTrabajoRecord, AutoPilotBitacoraRecord, GlosaRecord
from app.services.agente import config
from app.services.agente.estado import ACTIVOS, EstadoTrabajo, transicion

ACTOR_AGENTE = "agente-bandeja"


def _ahora() -> datetime:
    return datetime.now(timezone.utc)


def _cerrar_los_que_se_cayeron(db, glosa_id: int) -> int:
    """Cierra como ERROR los trabajos de la glosa que siguen activos después del tope."""
    limite = _ahora() - config.vence_un_trabajo()
    caidos = (
        db.query(AgenteTrabajoRecord)
        .filter(AgenteTrabajoRecord.glosa_id == glosa_id, AgenteTrabajoRecord.activo == 1)
        .all()
    )
    cerrados = 0
    for t in caidos:
        inicio = t.iniciado_en
        if inicio is not None and inicio.tzinfo is None:
            inicio = inicio.replace(tzinfo=timezone.utc)
        if inicio is not None and inicio > limite:
            continue
        t.activo = 0
        t.estado = EstadoTrabajo.ERROR.value
        t.error_codigo = "SE_CAYO"
        t.error_mensaje = (
            "El trabajo quedó a medias (el motor se reinició o se cortó). El agente no "
            "guarda nada a mitad de camino: la glosa quedó como estaba."
        )
        t.terminado_en = _ahora()
        t.actualizado_en = _ahora()
        cerrados += 1
    if cerrados:
        db.commit()
    return cerrados


def reclamar(
    db, glosa: GlosaRecord, usuario, *, modo: str, clave: Optional[str] = None
) -> Optional[AgenteTrabajoRecord]:
    """El trabajo nuevo de la glosa, ya guardado y activo, o None si otro trabajo activo
    la tiene reclamada (o si esa persona ya usó esa clave). Guarda aquí, ANTES de tocar
    la glosa: la reclamación tiene que verse desde los otros procesos."""
    _cerrar_los_que_se_cayeron(db, glosa.id)
    trabajo = AgenteTrabajoRecord(
        glosa_id=glosa.id,
        usuario_id=getattr(usuario, "id", None),
        usuario_email=(getattr(usuario, "email", None) or "")[:200] or None,
        clave_idempotencia=clave or None,
        modo=modo,
        estado=EstadoTrabajo.RECIBIDO.value,
        activo=1,
        iniciado_en=_ahora(),
        actualizado_en=_ahora(),
    )
    db.add(trabajo)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return None
    return trabajo


def el_de_la_clave(db, usuario, clave: Optional[str]) -> Optional[AgenteTrabajoRecord]:
    """El trabajo que esa persona ya pidió con esa clave (Fase 7, sección 18 del prompt
    maestro), o None. La clave de otra persona no le devuelve nada a esta."""
    if not clave:
        return None
    return (
        db.query(AgenteTrabajoRecord)
        .filter(
            AgenteTrabajoRecord.usuario_id == getattr(usuario, "id", None),
            AgenteTrabajoRecord.clave_idempotencia == clave,
        )
        .first()
    )


def pasar(trabajo: AgenteTrabajoRecord, nuevo: EstadoTrabajo, pasos: list[dict]) -> None:
    """Cambia el estado del trabajo (validado por `estado.transicion`) y lo anota en los
    pasos. No guarda."""
    anterior = EstadoTrabajo(trabajo.estado)
    trabajo.estado = transicion(anterior, nuevo).value
    trabajo.actualizado_en = _ahora()
    pasos.append({"paso": "estado_del_trabajo", "de": anterior.value, "a": nuevo.value})


def cerrar(
    trabajo: AgenteTrabajoRecord,
    *,
    pasos: list[dict],
    resultado: dict[str, Any],
    error_codigo: Optional[str] = None,
    error_mensaje: Optional[str] = None,
    confianza: Optional[float] = None,
    riesgo: str = "",
) -> None:
    """Deja el trabajo terminado (ya no reclama la glosa). No guarda."""
    if EstadoTrabajo(trabajo.estado) in ACTIVOS:
        # Un trabajo no termina corriendo: si el orquestador no lo cerró, fue un error.
        pasar(trabajo, EstadoTrabajo.ERROR, pasos)
        error_codigo = error_codigo or "SIN_CERRAR"
    trabajo.activo = 0
    trabajo.terminado_en = _ahora()
    trabajo.actualizado_en = _ahora()
    trabajo.plan_json = _json_acotado({"pasos": pasos}, 20000)
    trabajo.resultado_json = _json_acotado(resultado, 20000)
    trabajo.error_codigo = (error_codigo or None) and error_codigo[:60]
    trabajo.error_mensaje = (error_mensaje or None) and error_mensaje[:500]
    trabajo.confianza = confianza
    trabajo.riesgo = (riesgo or "")[:10] or None


def soportes_para_la_bitacora(tipos: list[str], tope: int = config.TOPE_BITACORA) -> str:
    """El JSON de `soportes_analizados`: siempre válido y nunca más largo que `tope`.

    Hallazgo A8: antes se cortaba el texto ya armado (`json.dumps(...)[:4000]`), y con
    muchos tipos quedaba un JSON roto que nadie podía leer. Ahora se quitan elementos
    enteros y se dice cuántos no cupieron."""
    lista = [f"soporte:{t}" for t in tipos]
    texto = json.dumps(lista, ensure_ascii=False)
    while len(texto) > tope and lista:
        lista = lista[:-1]
        sobran = len(tipos) - len(lista)
        texto = json.dumps(lista + [f"…y {sobran} más"], ensure_ascii=False)
    return texto if len(texto) <= tope else "[]"


def registrar_bitacora(
    db,
    glosa: GlosaRecord,
    *,
    decision: str,
    regla: str,
    actor: str,
    tipos: Optional[list[str]] = None,
    confianza: Optional[float] = None,
    riesgo: str = "",
    modelo: str = "",
) -> None:
    """Una fila nueva de la bitácora inmutable del piloto. No guarda.

    `modelo`: solo el que escribió en ESTE trabajo. En OMITIDA o ERROR no hubo IA y va
    vacío, no el modelo de un análisis viejo de la glosa (observación de la auditoría)."""
    db.add(
        AutoPilotBitacoraRecord(
            glosa_id=glosa.id,
            decision=(decision or "")[:40],
            regla_aplicada=(regla or "")[:2000],
            confianza=confianza,
            riesgo=(riesgo or "")[:20],
            soportes_analizados=soportes_para_la_bitacora(list(tipos or [])),
            actor=(actor or ACTOR_AGENTE)[:120],
            modelo_utilizado=(modelo or "")[:100],
        )
    )


def _json_acotado(datos: Any, tope: int) -> str:
    """JSON válido de `datos`; si pasa de `tope`, un JSON corto que lo dice."""
    texto = json.dumps(datos, ensure_ascii=False, default=str)
    if len(texto) <= tope:
        return texto
    return json.dumps({"recortado": True, "largo": len(texto)})
