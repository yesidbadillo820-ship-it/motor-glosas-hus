"""Agente piloto de bandeja.

Toma una glosa abierta de la bandeja, revisa los soportes de su factura y
deja el escrito listo para revisión humana en el estado de cuarentena que ya
usa el piloto automático (`PENDIENTE_APROBACION_HUMANA`).

No envía correos, no radica respuestas y nunca deja la glosa en `RESPONDIDA`.
Cada decisión queda en la bitácora inmutable del piloto; la preparación exitosa
queda también en la auditoría. El agente no reemplaza un escrito real que ya
exista ni dos trabajos preparan la misma glosa a la vez.
"""

from __future__ import annotations

import json
import threading
from typing import Any, Optional

from app.core.logging_utils import logger
from app.models.db import AutoPilotBitacoraRecord, GlosaRecord, UsuarioRecord
from app.services.auto_pilot_worker import ESTADO_CUARENTENA

ACTOR_AGENTE = "agente-bandeja"

_PASO_TOMAR = "tomar_de_bandeja"
_PASO_SOPORTES = "revisar_soportes"
_PASO_ESCRITO = "preparar_respuesta"
_PASO_REVISION = "dejar_para_revision"


def _sin_dictamen_real(dictamen: Optional[str]) -> bool:
    from app.services.detector_requiere_soportes import sin_dictamen_real

    return bool(sin_dictamen_real(dictamen))


def _decision_ya_tomada(glosa: GlosaRecord) -> bool:
    from app.services.auto_responder_service import decision_ya_tomada

    return bool(decision_ya_tomada(glosa))


def _cerrada(glosa: GlosaRecord) -> bool:
    from app.services.mi_dia import ESTADOS_CERRADOS, WORKFLOW_CERRADOS

    estado = (glosa.estado or "").strip().upper()
    workflow = (glosa.workflow_state or "").strip().upper()
    return estado in ESTADOS_CERRADOS or workflow in WORKFLOW_CERRADOS


_ESTADOS_YA_RESPONDIDA = frozenset({"RESPONDIDA", "ENVIADA"})
_EN_CURSO: set[int] = set()
_EN_CURSO_CERROJO = threading.Lock()


def _ya_respondida(glosa: GlosaRecord) -> bool:
    return (glosa.estado or "").strip().upper() in _ESTADOS_YA_RESPONDIDA


def _estado_para_revision(estado_previo: Optional[str]) -> str:
    """El agente nunca deja la glosa como RESPONDIDA ni ENVIADA.

    El re-análisis del motor sí escribe `RESPONDIDA` como si un humano ya
    hubiera liberado el escrito. El piloto solo prepara el borrador: devuelve
    el estado abierto que tenía antes del análisis (o RADICADA si no había uno).
    """
    estado = (estado_previo or "").strip()
    if not estado or estado.upper() in _ESTADOS_YA_RESPONDIDA:
        return "RADICADA"
    return estado


def _reclamar_glosa(glosa_id: int) -> bool:
    """Marca la glosa como «preparándose» para que nadie más la tome a la vez."""
    with _EN_CURSO_CERROJO:
        if glosa_id in _EN_CURSO:
            return False
        _EN_CURSO.add(glosa_id)
        return True


def _soltar_glosa(glosa_id: int) -> None:
    with _EN_CURSO_CERROJO:
        _EN_CURSO.discard(glosa_id)


def _consulta_abierta(db, usuario: UsuarioRecord, alcance: str = "mias"):
    """Consulta de glosas abiertas que el usuario ve en su bandeja."""
    from sqlalchemy import func, or_

    from app.services import bandeja_glosas as svc
    from app.services.detector_requiere_soportes import PATRONES_PLACEHOLDER_SQL

    q = db.query(GlosaRecord).filter(
        or_(GlosaRecord.estado.is_(None), GlosaRecord.estado != "DUPLICADA_OCULTA")
    )
    q = q.filter(svc.en_juego())
    q, _alcance = svc._de_quien(db, usuario, q, (alcance or "mias").strip().lower())
    # Filtrar en la consulta los escritos reales para que el límite de filas
    # no esconda glosas pendientes detrás de muchas glosas ya respondidas.
    texto_dictamen = func.trim(func.coalesce(GlosaRecord.dictamen, ""))
    es_placeholder = or_(
        *[
            func.coalesce(GlosaRecord.dictamen, "").ilike(patron)
            for patron in PATRONES_PLACEHOLDER_SQL
        ]
    )
    q = q.filter(or_(texto_dictamen == "", es_placeholder))
    q = q.filter(
        or_(
            GlosaRecord.workflow_state.is_(None),
            GlosaRecord.workflow_state != ESTADO_CUARENTENA,
        )
    )
    return q.order_by(*svc._orden_de_la_bandeja())


def tomar_de_la_bandeja(
    db, usuario: UsuarioRecord, *, alcance: str = "mias", limite: int = 80
) -> Optional[GlosaRecord]:
    """La siguiente glosa abierta que el agente puede preparar, o None.

    Se salta las que ya están en aprobación humana, las que la entidad ya
    decidió y las que ya tienen un escrito real. Así el piloto no reescribe
    lo que ya está listo y trabaja sobre glosas que todavía esperan respuesta.
    """
    for glosa in _consulta_abierta(db, usuario, alcance).limit(max(1, int(limite))).all():
        if _cerrada(glosa) or _ya_respondida(glosa) or _decision_ya_tomada(glosa):
            continue
        if not _sin_dictamen_real(glosa.dictamen):
            continue
        return glosa
    return None


def revisar_soportes(db, glosa: GlosaRecord) -> dict[str, Any]:
    """Resumen de los soportes de la factura, sin datos de pacientes."""
    from app.services import bandeja_glosas as svc

    try:
        info = svc.soportes_de_la_glosa(db, glosa) or {}
    except Exception as exc:  # noqa: BLE001 - sin índice se informa, no se tumba el piloto
        logger.warning(f"[AGENTE-BANDEJA] glosa={getattr(glosa, 'id', '?')} sin soportes: {exc}")
        return {
            "total": 0,
            "exigidos": 0,
            "citados": 0,
            "exige": [],
            "tipos": [],
            "construyendo": False,
            "motivo": "No se pudo consultar el índice de soportes.",
            "sin_servidor": None,
        }
    soportes = info.get("soportes") or []
    tipos = sorted({str(s.get("tipo") or "") for s in soportes if s.get("tipo")})
    return {
        "total": len(soportes),
        "exigidos": sum(1 for s in soportes if s.get("exigido")),
        "citados": sum(1 for s in soportes if s.get("citado")),
        "exige": list(info.get("exige") or []),
        "tipos": tipos,
        "construyendo": bool(info.get("construyendo")),
        "motivo": info.get("motivo"),
        "sin_servidor": info.get("sin_servidor"),
    }


def _registrar_bitacora(
    db,
    glosa: GlosaRecord,
    *,
    decision: str,
    regla: str,
    actor: str,
    confianza: Optional[float] = None,
    riesgo: str = "",
    soportes: Optional[list[str]] = None,
    modelo: str = "",
) -> None:
    db.add(
        AutoPilotBitacoraRecord(
            glosa_id=glosa.id,
            decision=(decision or "")[:40],
            regla_aplicada=(regla or "")[:2000],
            confianza=confianza,
            riesgo=(riesgo or "")[:20],
            soportes_analizados=json.dumps(soportes or [], ensure_ascii=False)[:4000],
            actor=(actor or ACTOR_AGENTE)[:120],
            modelo_utilizado=(modelo or (glosa.modelo_ia or ""))[:100],
        )
    )


def _resultado_base(glosa: GlosaRecord, pasos: list[dict]) -> dict[str, Any]:
    return {
        "glosa_id": glosa.id,
        "factura": glosa.factura,
        "entidad": glosa.eps,
        "pasos": pasos,
    }


async def preparar_glosa(db, glosa: GlosaRecord, usuario: UsuarioRecord) -> dict[str, Any]:
    """Toma una glosa, revisa soportes y deja el escrito para revisión humana."""
    pasos: list[dict] = [
        {
            "paso": _PASO_TOMAR,
            "glosa_id": glosa.id,
            "factura": glosa.factura,
            "entidad": glosa.eps,
            "workflow_state": glosa.workflow_state,
        }
    ]
    base = _resultado_base(glosa, pasos)
    actor = (getattr(usuario, "email", None) or ACTOR_AGENTE).strip()

    if _cerrada(glosa):
        return {
            **base,
            "estado": "cerrada",
            "mensaje": "La glosa ya está cerrada; no se prepara respuesta.",
        }
    if glosa.workflow_state == ESTADO_CUARENTENA and not _sin_dictamen_real(glosa.dictamen):
        return {
            **base,
            "estado": "ya_lista_para_revision",
            "workflow_state": glosa.workflow_state,
            "mensaje": "La glosa ya está en la bandeja de aprobación humana.",
        }
    if _ya_respondida(glosa):
        return {
            **base,
            "estado": "cerrada",
            "mensaje": "La glosa ya está marcada como respondida o enviada; no se toca.",
        }
    if _decision_ya_tomada(glosa):
        return {
            **base,
            "estado": "con_decision_de_la_entidad",
            "mensaje": "La glosa ya tiene una decisión de la entidad; no se toca.",
        }
    if not _sin_dictamen_real(glosa.dictamen):
        return {
            **base,
            "estado": "ya_tiene_respuesta",
            "mensaje": "La glosa ya tiene un escrito real; el agente no lo reemplaza.",
        }
    if not _reclamar_glosa(glosa.id):
        return {
            **base,
            "estado": "en_curso",
            "mensaje": "Ya hay un trabajo preparando esta glosa. Espere a que termine.",
        }
    try:
        return await _preparar_glosa_en_curso(db, glosa, usuario, pasos, base, actor)
    finally:
        _soltar_glosa(glosa.id)


async def _preparar_glosa_en_curso(
    db, glosa: GlosaRecord, usuario: UsuarioRecord, pasos: list[dict], base: dict, actor: str
) -> dict[str, Any]:
    revision = revisar_soportes(db, glosa)
    pasos.append({"paso": _PASO_SOPORTES, **revision})

    if revision.get("construyendo"):
        _registrar_bitacora(
            db,
            glosa,
            decision="OMITIDA",
            regla=(
                "El índice de soportes se está armando: el agente no decide con "
                "un expediente incompleto."
            ),
            actor=actor,
            soportes=[f"soporte:{t}" for t in revision.get("tipos", [])],
        )
        db.commit()
        return {
            **base,
            "estado": "soportes_en_construccion",
            "mensaje": "El índice de soportes se está armando. Vuelva a intentarlo cuando termine.",
        }

    # El análisis completo del motor trabaja sobre la MISMA fila: lee los
    # soportes del servidor, aplica contratos/tarifas/normas, guarda el escrito
    # y deja el veredicto calificado. El piloto solo lo orquesta.
    estado_previo = glosa.estado
    try:
        from app.api.routers.glosas import ReanalizarRequest, _reanalizar_impl

        peticion = ReanalizarRequest(tono="conciliador", modo_respuesta="defender")
        resultado = await _reanalizar_impl(glosa.id, peticion, db, usuario)
    except Exception as exc:  # noqa: BLE001 - se registra y se dice al auditor
        db.rollback()
        try:
            from fastapi import HTTPException

            if isinstance(exc, HTTPException):
                mensaje = str(exc.detail)
                status = int(exc.status_code)
            else:
                logger.exception(f"[AGENTE-BANDEJA] glosa={glosa.id} falló el análisis")
                mensaje = "No se pudo preparar la respuesta de la glosa."
                status = 500
        except Exception:
            mensaje = "No se pudo preparar la respuesta de la glosa."
            status = 500
        _registrar_bitacora(
            db,
            glosa,
            decision="ERROR",
            regla=f"El agente no pudo preparar la respuesta: {mensaje}"[:1800],
            actor=actor,
            soportes=[f"soporte:{t}" for t in revision.get("tipos", [])],
        )
        db.commit()
        return {
            **base,
            "estado": "error",
            "status": status,
            "mensaje": mensaje,
        }

    db.refresh(glosa)
    leidos = resultado.get("soportes_leidos") if isinstance(resultado, dict) else None
    en_indice = resultado.get("soportes_en_el_indice") if isinstance(resultado, dict) else None
    avisos = list(resultado.get("avisos") or []) if isinstance(resultado, dict) else []
    pasos.append(
        {
            "paso": _PASO_ESCRITO,
            "soportes_leidos": leidos,
            "soportes_en_el_indice": en_indice,
            "modelo": glosa.modelo_ia or (resultado or {}).get("modelo_ia") or "",
            "caracteres": len((glosa.dictamen or "").strip()),
            "avisos": avisos,
        }
    )

    # El re-análisis deja `estado = RESPONDIDA`; el agente solo prepara el
    # borrador y no puede dejar la glosa marcada como respondida.
    glosa.estado = _estado_para_revision(estado_previo)

    if _sin_dictamen_real(glosa.dictamen):
        _registrar_bitacora(
            db,
            glosa,
            decision="SIN_RESPUESTA",
            regla=(
                "El motor no dejó un escrito real (quedó pendiente de soportes o "
                "un letrero). El agente no la pasa a aprobación humana."
            ),
            actor=actor,
            soportes=[f"soporte:{t}" for t in revision.get("tipos", [])],
        )
        db.commit()
        return {
            **base,
            "estado": "sin_respuesta",
            "mensaje": "El motor no produjo un escrito real; la glosa sigue para revisión manual.",
        }

    glosa.workflow_state = ESTADO_CUARENTENA
    glosa.nota_workflow = (
        "Agente de bandeja: respuesta preparada para revisión humana "
        f"(soportes: {revision.get('total', 0)} en el índice; leídos: {leidos if leidos is not None else 'n/d'})."
    )[:500]

    confianza = glosa.confianza_score
    if confianza is not None:
        try:
            confianza = round(float(confianza) / 100.0, 4)
        except (TypeError, ValueError):
            confianza = None
    regla = (
        "Agente de bandeja: revisó "
        f"{revision.get('total', 0)} soportes ({revision.get('exigidos', 0)} exigidos por la causal; "
        f"el motor leyó {leidos if leidos is not None else 'n/d'}) y dejó el escrito listo para "
        "revisión humana. No se envió ni se radicó."
    )
    _registrar_bitacora(
        db,
        glosa,
        decision="CANDIDATA",
        regla=regla,
        actor=actor,
        confianza=confianza,
        riesgo="",
        soportes=[f"soporte:{t}" for t in revision.get("tipos", [])],
        modelo=glosa.modelo_ia or "",
    )
    db.commit()
    db.refresh(glosa)

    try:
        from app.repositories.audit_repository import AuditRepository

        AuditRepository(db).registrar(
            usuario_email=actor,
            usuario_rol=str(getattr(usuario, "rol", "") or ""),
            accion="AGENTE_BANDEJA_PREPARAR",
            tabla="historial",
            registro_id=glosa.id,
            campo="workflow_state",
            valor_nuevo=ESTADO_CUARENTENA,
            detalle=(
                f"glosa={glosa.id} soportes={revision.get('total', 0)} "
                f"exigidos={revision.get('exigidos', 0)} leidos={leidos} "
                f"modelo={glosa.modelo_ia or ''}"
            ),
        )
    except Exception as exc:  # noqa: BLE001 - la auditoría no tumba el borrador ya guardado
        logger.warning(f"[AGENTE-BANDEJA] glosa={glosa.id} no se pudo auditar: {exc}")

    pasos.append(
        {
            "paso": _PASO_REVISION,
            "workflow_state": ESTADO_CUARENTENA,
            "nota": glosa.nota_workflow,
            "puede_liberar": True,
        }
    )
    return {
        **base,
        "estado": "lista_para_revision",
        "workflow_state": ESTADO_CUARENTENA,
        "modelo": glosa.modelo_ia or "",
        "confianza": confianza,
        "soportes": revision,
        "soportes_leidos": leidos,
        "soportes_en_el_indice": en_indice,
        "avisos": avisos,
        "mensaje": "La respuesta quedó lista para revisión humana en la bandeja de aprobación.",
    }


async def preparar_siguiente(
    db, usuario: UsuarioRecord, *, alcance: str = "mias"
) -> dict[str, Any]:
    """Toma la siguiente glosa abierta de la bandeja y la prepara."""
    glosa = tomar_de_la_bandeja(db, usuario, alcance=alcance)
    if glosa is None:
        return {
            "estado": "sin_glosas",
            "mensaje": "No hay glosas abiertas para preparar en su bandeja.",
            "pasos": [],
        }
    return await preparar_glosa(db, glosa, usuario)
