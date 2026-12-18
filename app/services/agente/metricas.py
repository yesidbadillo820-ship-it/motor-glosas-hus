"""Las métricas del agente, sin datos de pacientes (17-12-2026, Fase 5 del agente; secciones
20 y 22 del prompt maestro: «Métricas de tiempos, calidad, correcciones humanas y motivos de
bloqueo», y que «permitan comparar con el proceso manual»).

Qué cuenta, en un periodo (los últimos `dias`):

- **Trabajos**: cuántos, en qué estado quedaron y por qué se detuvieron (el código del
  motivo: sin soportes, sin escrito, rechazado por una persona…). Cuántos dejaron un borrador
  listo y cuántos con bloqueos del verificador.
- **Tiempos**: la mediana y el percentil 90 de lo que tarda un trabajo, y de cada herramienta.
- **Aprobaciones**: cuántas, de qué acción, cuántas con «Aprobar igual» (G-79), cuántos
  rechazos y cuántos borradores **corrigió la persona antes de aprobarlos** (la huella del
  escrito aprobado no es la del borrador que dejó el agente). Y cuánto pasa entre el borrador
  y la aprobación.
- **Radicación**: cuántas se le pidieron al robot y cuántas quedaron radicadas.
- **Comparación con el trabajo a mano**: los días entre la recepción de la glosa y su
  respuesta, con el agente (la liberación aprobada) y a mano (el cambio de estado a
  RESPONDIDA que deja el registro de actividad, `WORKFLOW`), en las glosas del periodo.

Solo cuentas, medianas y códigos: ningún texto del escrito, ningún motivo escrito por una
persona, ningún nombre, ninguna factura. Las reparaciones automáticas no existen (las decide
Yesid), así que no se cuentan.
"""

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timedelta, timezone
from statistics import median
from typing import Any, Iterable, Optional

from app.models.db import (
    AgenteAprobacionRecord,
    AgentePasoRecord,
    AgenteTrabajoRecord,
    AuditLogRecord,
    GlosaRecord,
)
from app.services.agente.estado import EstadoTrabajo

E = EstadoTrabajo

#: Lo más largo que se mira hacia atrás.
DIAS_MAXIMO = 366


def _con_zona(valor: Optional[datetime]) -> Optional[datetime]:
    if valor is not None and valor.tzinfo is None:
        return valor.replace(tzinfo=timezone.utc)
    return valor


def _segundos(desde: Optional[datetime], hasta: Optional[datetime]) -> Optional[float]:
    a, b = _con_zona(desde), _con_zona(hasta)
    if a is None or b is None or b < a:
        return None
    return (b - a).total_seconds()


def _percentil(valores: list[float], p: float) -> Optional[float]:
    if not valores:
        return None
    ordenados = sorted(valores)
    k = max(0, min(len(ordenados) - 1, round(p * (len(ordenados) - 1))))
    return ordenados[k]


def _tiempos(valores: Iterable[Optional[float]], *, escala: float = 1.0) -> dict[str, Any]:
    v = [x / escala for x in valores if x is not None]
    return {
        "n": len(v),
        "mediana": round(median(v), 1) if v else None,
        "p90": round(_percentil(v, 0.9), 1) if v else None,
    }


def _resultado(trabajo: AgenteTrabajoRecord) -> dict[str, Any]:
    try:
        datos = json.loads(trabajo.resultado_json or "{}")
    except (TypeError, ValueError):
        return {}
    return datos if isinstance(datos, dict) else {}


def resumen(db, *, dias: int = 30, ahora: Optional[datetime] = None) -> dict[str, Any]:
    """Las métricas del agente en los últimos `dias` (de 1 a 366)."""
    dias = max(1, min(int(30 if dias is None else dias), DIAS_MAXIMO))
    hasta = _con_zona(ahora) or datetime.now(timezone.utc)
    desde = hasta - timedelta(days=dias)

    trabajos = (
        db.query(AgenteTrabajoRecord)
        .filter(AgenteTrabajoRecord.iniciado_en >= desde)
        .order_by(AgenteTrabajoRecord.id)
        .all()
    )
    ids = [t.id for t in trabajos]
    por_id = {t.id: t for t in trabajos}
    resultados = {t.id: _resultado(t) for t in trabajos}

    por_estado = Counter(t.estado for t in trabajos)
    por_motivo = Counter(t.error_codigo for t in trabajos if t.error_codigo)
    con_bloqueos = sum(1 for r in resultados.values() if int(r.get("bloqueos") or 0) > 0)
    listos = sum(1 for r in resultados.values() if r.get("borrador_listo") is True)

    pasos = (
        db.query(
            AgentePasoRecord.herramienta,
            AgentePasoRecord.estado,
            AgentePasoRecord.duracion_ms,
            AgentePasoRecord.tokens_entrada,
            AgentePasoRecord.tokens_salida,
        )
        .filter(AgentePasoRecord.trabajo_id.in_(ids))
        .all()
        if ids
        else []
    )
    por_herramienta: dict[str, dict[str, Any]] = {}
    tokens = {"entrada": 0, "salida": 0}
    for herramienta, estado, duracion, t_in, t_out in pasos:
        h = por_herramienta.setdefault(herramienta, {"veces": 0, "errores": 0, "ms": []})
        h["veces"] += 1
        h["errores"] += 0 if estado == "ok" else 1
        if duracion is not None:
            h["ms"].append(float(duracion))
        tokens["entrada"] += int(t_in or 0)
        tokens["salida"] += int(t_out or 0)
    herramientas = sorted(
        (
            {
                "herramienta": nombre,
                "veces": h["veces"],
                "errores": h["errores"],
                "mediana_ms": round(median(h["ms"])) if h["ms"] else None,
            }
            for nombre, h in por_herramienta.items()
        ),
        key=lambda x: (-x["veces"], x["herramienta"]),
    )

    aprobaciones = (
        db.query(AgenteAprobacionRecord).filter(AgenteAprobacionRecord.trabajo_id.in_(ids)).all()
        if ids
        else []
    )
    aprobadas = [a for a in aprobaciones if a.estado in ("aprobada", "usada")]
    liberadas = [a for a in aprobadas if a.accion == "liberar_borrador"]
    con_huella = [a for a in liberadas if resultados.get(a.trabajo_id, {}).get("borrador_huella")]
    corregidas = [
        a for a in con_huella if a.payload_hash != resultados[a.trabajo_id].get("borrador_huella")
    ]
    hasta_aprobar = [_segundos(por_id[a.trabajo_id].terminado_en, a.aprobado_en) for a in liberadas]

    pedidas = sum(1 for r in resultados.values() if (r.get("radicacion") or {}).get("corrida"))

    return {
        "periodo": {"desde": desde.isoformat(), "hasta": hasta.isoformat(), "dias": dias},
        "trabajos": {
            "total": len(trabajos),
            "por_estado": dict(sorted(por_estado.items())),
            "por_motivo": dict(por_motivo.most_common()),
            "esperando_a_una_persona": por_estado.get(E.ESPERANDO_APROBACION.value, 0)
            + por_estado.get(E.LISTO_PARA_RADICAR.value, 0),
            "esperando_datos": por_estado.get(E.ESPERANDO_DATOS.value, 0),
            "con_borrador_listo": listos,
            "con_bloqueos": con_bloqueos,
            "reparaciones_automaticas": 0,
        },
        "tiempos": {
            "trabajo_segundos": _tiempos(
                _segundos(t.iniciado_en, t.terminado_en) for t in trabajos
            ),
            "hasta_aprobar_minutos": _tiempos(hasta_aprobar, escala=60.0),
        },
        "herramientas": herramientas,
        "tokens": tokens,
        "aprobaciones": {
            "aprobadas": len(aprobadas),
            "por_accion": dict(Counter(a.accion for a in aprobadas)),
            "usadas": sum(1 for a in aprobaciones if a.estado == "usada"),
            "rechazadas": sum(1 for a in aprobaciones if a.estado == "rechazada"),
            "aprobar_igual": sum(1 for a in aprobadas if a.igual),
            "corregidas_antes_de_aprobar": len(corregidas),
            "liberadas_con_huella_del_borrador": len(con_huella),
        },
        "radicacion": {
            "pedidas_al_robot": pedidas,
            "radicadas": por_estado.get(E.RADICADO.value, 0),
        },
        "comparacion": _comparacion(db, desde, hasta),
    }


def _comparacion(db, desde: datetime, hasta: datetime) -> dict[str, Any]:
    """Días de la recepción a la respuesta, con el agente y a mano, en el periodo."""
    con_agente = (
        db.query(AgenteAprobacionRecord.glosa_id, AgenteAprobacionRecord.usada_en)
        .filter(
            AgenteAprobacionRecord.accion == "liberar_borrador",
            AgenteAprobacionRecord.estado == "usada",
            AgenteAprobacionRecord.usada_en >= desde,
            AgenteAprobacionRecord.usada_en <= hasta,
        )
        .all()
    )
    del_agente = {g for g, _ in con_agente}
    recepcion = {
        g: f
        for g, f in (
            db.query(GlosaRecord.id, GlosaRecord.fecha_recepcion)
            .filter(GlosaRecord.id.in_(sorted(del_agente)))
            .all()
            if del_agente
            else []
        )
    }
    dias_agente = [_segundos(recepcion.get(g), cuando) for g, cuando in con_agente]

    a_mano = (
        db.query(AuditLogRecord.registro_id, AuditLogRecord.timestamp, GlosaRecord.fecha_recepcion)
        .join(GlosaRecord, GlosaRecord.id == AuditLogRecord.registro_id)
        .filter(
            AuditLogRecord.accion == "WORKFLOW",
            AuditLogRecord.tabla == "historial",
            AuditLogRecord.valor_nuevo == "RESPONDIDA",
            AuditLogRecord.timestamp >= desde,
            AuditLogRecord.timestamp <= hasta,
        )
        .all()
    )
    dias_mano = [
        _segundos(recibida, cuando)
        for glosa_id, cuando, recibida in a_mano
        if glosa_id not in del_agente
    ]
    dia = 86400.0
    return {
        "con_agente": {"glosas": len(del_agente), **_tiempos(dias_agente, escala=dia)},
        "a_mano": {
            "glosas": len({g for g, _, _ in a_mano if g not in del_agente}),
            **_tiempos(dias_mano, escala=dia),
        },
        "como_se_mide": (
            "Días entre la recepción de la glosa y su respuesta: con el agente, la liberación "
            "aprobada; a mano, el paso a RESPONDIDA del registro de actividad."
        ),
    }
