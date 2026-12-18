"""Ver un trabajo del agente después de que corrió: su estado, su resultado, sus pasos y
su evidencia (17-12-2026, Fase 1 del agente; sección 16 del prompt maestro:
`GET /agente/trabajos/{id}` y `GET /agente/trabajos/{id}/evidencias`).

Fase 5: la lista de los trabajos para la pantalla del agente (`listar`, lo de cada quien
con la regla de «Las mías») y las diferencias entre el borrador que dejó el agente y el
escrito de ahora (`diferencias`), para mejorar las reglas con lo que la persona corrige.

La respuesta de «preparar» vive en la memoria del motor (`por_detras`) y se pierde con un
reinicio; el trabajo queda en la base. Aquí se lee, sin datos de pacientes: lo que se
guardó ya salió saneado (`orquestador._resumen`, `evidencia.Registro`, `ejecutor`).

Lo ve quien puede ver la glosa (`bandeja_glosas.es_de_quien`: su gestor y coordinación).
"""

from __future__ import annotations

import json
from typing import Any, Optional

from app.models.db import AgenteEvidenciaRecord, AgentePasoRecord, AgenteTrabajoRecord


class TrabajoNoEncontrado(LookupError):
    """No hay un trabajo con ese número."""


class SinPermiso(PermissionError):
    """El trabajo es de una glosa que no es de quien pregunta."""


def _json(texto: Optional[str], vacio: Any) -> Any:
    if not texto:
        return vacio
    try:
        return json.loads(texto)
    except (TypeError, ValueError):
        return vacio


def _fecha(valor) -> Optional[str]:
    """Con su zona. La base del PC la devuelve sin ella, y la pantalla leía la hora UTC
    como hora de Colombia (18-12-2026: «03:11 p. m.» para un trabajo de las 10:11 a. m.,
    el mismo caso que `veredicto_guardado.leer` arregló el 01-12-2026)."""
    from app.core.tz import a_utc

    return a_utc(valor).isoformat() if valor is not None else None


def _trabajo_visible(db, usuario, trabajo_id: int) -> AgenteTrabajoRecord:
    from app.services import bandeja_glosas

    trabajo = db.get(AgenteTrabajoRecord, trabajo_id)
    if trabajo is None:
        raise TrabajoNoEncontrado(trabajo_id)
    if not bandeja_glosas.es_de_quien(db, usuario, trabajo.glosa_id):
        raise SinPermiso(trabajo_id)
    return trabajo


def ver_trabajo(db, usuario, trabajo_id: int) -> dict[str, Any]:
    """El trabajo: estado, resultado resumido, cómo pasó de estado en estado y sus pasos."""
    trabajo = _trabajo_visible(db, usuario, trabajo_id)
    pasos = (
        db.query(AgentePasoRecord)
        .filter(AgentePasoRecord.trabajo_id == trabajo.id)
        .order_by(AgentePasoRecord.orden, AgentePasoRecord.id)
        .all()
    )
    evidencias = (
        db.query(AgenteEvidenciaRecord.id)
        .filter(AgenteEvidenciaRecord.trabajo_id == trabajo.id)
        .count()
    )
    return {
        "trabajo_id": trabajo.id,
        "glosa_id": trabajo.glosa_id,
        "estado": trabajo.estado,
        "activo": bool(trabajo.activo),
        "modo": trabajo.modo,
        "iniciado_en": _fecha(trabajo.iniciado_en),
        "terminado_en": _fecha(trabajo.terminado_en),
        "confianza": trabajo.confianza,
        "riesgo": trabajo.riesgo,
        "error_codigo": trabajo.error_codigo,
        "error_mensaje": trabajo.error_mensaje,
        "resultado": _json(trabajo.resultado_json, {}),
        "transiciones": _json(trabajo.plan_json, {}).get("pasos", []),
        "pasos": [
            {
                "orden": p.orden,
                "herramienta": p.herramienta,
                "estado": p.estado,
                "duracion_ms": p.duracion_ms,
                "resumen": _json(p.resultado_resumen, {}),
                "error_codigo": p.error_codigo,
                "error_mensaje": p.error_mensaje,
            }
            for p in pasos
        ],
        "evidencias": evidencias,
    }


def evidencias_del_trabajo(db, usuario, trabajo_id: int) -> dict[str, Any]:
    """La evidencia del trabajo, en el orden en que se encontró."""
    trabajo = _trabajo_visible(db, usuario, trabajo_id)
    filas = (
        db.query(AgenteEvidenciaRecord)
        .filter(AgenteEvidenciaRecord.trabajo_id == trabajo.id)
        .order_by(AgenteEvidenciaRecord.id)
        .all()
    )
    return {
        "trabajo_id": trabajo.id,
        "glosa_id": trabajo.glosa_id,
        "evidencias": [
            {
                "id": e.id,
                "tipo": e.tipo,
                "fuente": e.fuente,
                "referencia": e.referencia,
                "pagina": e.pagina,
                "articulo": e.articulo,
                "cita_textual": e.cita_textual,
                "afirmacion_que_sustenta": e.afirmacion_que_sustenta,
                "vigente_hasta": e.vigente_hasta.isoformat() if e.vigente_hasta else None,
                "verificada": bool(e.verificada),
            }
            for e in filas
        ],
    }


# ─── Fase 5: la lista y las diferencias ──────────────────────────────────────────

#: Los grupos de la pantalla: qué estados entran en cada uno.
GRUPOS = {
    "por_aprobar": ("ESPERANDO_APROBACION", "LISTO_PARA_RADICAR"),
    "esperando_datos": ("ESPERANDO_DATOS",),
    "aprobados": ("APROBADO_PARA_RADICAR",),
    "corriendo": (
        "RECIBIDO",
        "VALIDANDO",
        "PLANIFICANDO",
        "RECOPILANDO",
        "ANALIZANDO",
        "REDACTANDO",
        "VERIFICANDO",
    ),
    "cerrados": ("RADICADO", "OMITIDO", "BLOQUEADO", "ERROR"),
}


def listar(db, usuario, *, grupo: Optional[str] = None, limite: int = 50) -> dict[str, Any]:
    """Los trabajos más nuevos primero, con su glosa (factura, entidad, causal y valor),
    sin el paciente. El gestor ve los de sus glosas («Las mías», PN-70); coordinación, todos.
    Una sola consulta para todas las filas."""
    from app.models.db import GlosaRecord
    from app.services import bandeja_glosas

    limite = max(1, min(int(limite or 50), 200))
    q = db.query(
        AgenteTrabajoRecord,
        GlosaRecord.factura,
        GlosaRecord.eps,
        GlosaRecord.codigo_glosa,
        GlosaRecord.valor_objetado,
    ).join(GlosaRecord, GlosaRecord.id == AgenteTrabajoRecord.glosa_id)
    if grupo:
        if grupo not in GRUPOS:
            raise ValueError(grupo)
        q = q.filter(AgenteTrabajoRecord.estado.in_(GRUPOS[grupo]))
    if not bandeja_glosas.es_coordinacion(usuario):
        q = q.filter(bandeja_glosas._filtro_de_quien(db, usuario))
    filas = q.order_by(AgenteTrabajoRecord.id.desc()).limit(limite).all()
    trabajos = []
    for t, factura, entidad, codigo, valor in filas:
        resultado = _json(t.resultado_json, {})
        trabajos.append(
            {
                "trabajo_id": t.id,
                "glosa_id": t.glosa_id,
                "factura": factura,
                "entidad": entidad,
                "codigo_glosa": codigo,
                "valor_objetado": valor,
                "estado": t.estado,
                "activo": bool(t.activo),
                "riesgo": t.riesgo,
                "confianza": t.confianza,
                "iniciado_en": _fecha(t.iniciado_en),
                "terminado_en": _fecha(t.terminado_en),
                "error_codigo": t.error_codigo,
                "resumen": resultado.get("resumen", "") if isinstance(resultado, dict) else "",
                "bloqueos": int(resultado.get("bloqueos") or 0)
                if isinstance(resultado, dict)
                else 0,
            }
        )
    return {"grupo": grupo, "total": len(trabajos), "trabajos": trabajos}


def _palabras(html: Optional[str]) -> list[str]:
    import re

    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or "")).strip().split()


def diferencias(db, usuario, trabajo_id: int) -> dict[str, Any]:
    """Lo que cambió entre el borrador que dejó el agente (su versión del escrito,
    `AGENTE_BORRADOR`) y el escrito de ahora: cuántas palabras se quitaron y se agregaron, y
    los tramos cambiados. Si el escrito de ahora es el que se aprobó, lo dice."""
    import difflib

    from app.models.db import AgenteAprobacionRecord, DictamenVersionRecord, GlosaRecord
    from app.services.agente import huella

    trabajo = _trabajo_visible(db, usuario, trabajo_id)
    glosa = db.get(GlosaRecord, trabajo.glosa_id)
    q = db.query(DictamenVersionRecord).filter(
        DictamenVersionRecord.glosa_id == trabajo.glosa_id,
        DictamenVersionRecord.accion == "AGENTE_BORRADOR",
    )
    if trabajo.iniciado_en is not None:
        q = q.filter(DictamenVersionRecord.creado_en >= trabajo.iniciado_en)
    version = q.order_by(DictamenVersionRecord.id).first()
    base = {"trabajo_id": trabajo.id, "glosa_id": trabajo.glosa_id}
    if version is None or glosa is None:
        return {**base, "hay_borrador": False, "cambios": []}
    antes, ahora = _palabras(version.dictamen_html), _palabras(glosa.dictamen)
    quitadas = agregadas = 0
    cambios = []
    comparador = difflib.SequenceMatcher(a=antes, b=ahora, autojunk=False)
    for op, a1, a2, b1, b2 in comparador.get_opcodes():
        if op == "equal":
            continue
        quitadas += a2 - a1
        agregadas += b2 - b1
        if len(cambios) < 40:
            cambios.append(
                {
                    "tipo": {"replace": "cambio", "delete": "quitado", "insert": "agregado"}[op],
                    "antes": " ".join(antes[a1:a2])[:600],
                    "ahora": " ".join(ahora[b1:b2])[:600],
                }
            )
    aprobada = (
        db.query(AgenteAprobacionRecord.payload_hash)
        .filter(
            AgenteAprobacionRecord.trabajo_id == trabajo.id,
            AgenteAprobacionRecord.accion == "liberar_borrador",
            AgenteAprobacionRecord.estado == "usada",
        )
        .order_by(AgenteAprobacionRecord.id.desc())
        .first()
    )
    return {
        **base,
        "hay_borrador": True,
        "igual": quitadas == 0 and agregadas == 0,
        "palabras_del_borrador": len(antes),
        "palabras_de_ahora": len(ahora),
        "quitadas": quitadas,
        "agregadas": agregadas,
        "cambios": cambios,
        "es_el_aprobado": bool(aprobada and aprobada[0] == huella.del_contenido(glosa)),
    }
