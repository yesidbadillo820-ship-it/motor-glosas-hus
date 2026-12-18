"""Las fuentes de la defensa: plazo, contrato, tarifa, normas, precedentes y citas
(17-12-2026, Fase 2 del agente; secciones 7.3, 7.4 y 9 del prompt maestro).

Son herramientas de lectura, deterministas y sin IA, que reutilizan lo que el motor ya
sabe hacer:

- `revisar_oportunidad`: los días hábiles entre la radicación de la factura y la
  recepción de la glosa (`festivos_colombia`, `glosa_ratificada.radicacion_para_el_plazo`
  y el límite de `glosa_service`). A una aseguradora o una ARL no se le alega
  extemporaneidad (MG-30), y la recepción de una ratificación no mide el plazo (MC-24).
- `buscar_contrato`: el contrato de la malla que regía ese día para ESE pagador
  (`malla_contractual.vigente`): nunca el de otra entidad ni uno vencido.
- `buscar_tarifa`: solo en las glosas de tarifa (TA), con el pre-cálculo que ya usa el
  análisis (`tarifa_lookup_service.pre_lookup_tarifa`).
- `buscar_normativa`: las normas que el catálogo asocia a la causal, con su estado y si
  regían el día (`normativa_completa.estado_de_la_norma` y `rige_el_dia`). Una derogada,
  revocada, suspendida o que ese día no regía no sirve de argumento.
- `buscar_precedente`: qué decidió la misma entidad en glosas de la misma familia (solo
  cuentas; nunca se copia un escrito).
- `verificar_citas`: los artículos que el borrador cita y que no existen
  (`citation_verifier.articulos_que_no_existen`).

La fecha de la atención no está en la glosa: el contrato, las normas y la tarifa se miran
a la fecha de radicación de la factura, y el resultado dice cuál se usó (no se inventa).
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional

from app.services.agente.herramientas import Contexto, Herramienta, registrar


def _solo_fecha(valor: Any) -> Optional[date]:
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    if isinstance(valor, str) and valor.strip():
        try:
            return date.fromisoformat(valor.strip()[:10])
        except ValueError:
            return None
    return None


def fecha_de_referencia(glosa) -> tuple[Optional[date], str]:
    """La fecha con que se miran contrato, normas y tarifa, y de dónde salió. El motor
    no tiene la de la atención: la más cercana es la radicación de la factura."""
    radicacion = _solo_fecha(getattr(glosa, "fecha_radicacion_factura", None))
    if radicacion is not None:
        return radicacion, "la radicación de la factura"
    recepcion = _solo_fecha(getattr(glosa, "fecha_recepcion", None))
    if recepcion is not None:
        return recepcion, "la recepción de la glosa"
    return None, ""


# ─── El plazo de la glosa ────────────────────────────────────────────────────────


def revisar_oportunidad(ctx: Contexto) -> dict[str, Any]:
    from app.services.festivos_colombia import dias_habiles_entre
    from app.services.glosa_ratificada import radicacion_para_el_plazo
    from app.services.glosa_service import DIAS_HABILES_LIMITE_EXTEMPORANEA, es_aseguradora_o_arl

    g = ctx.glosa
    limite = DIAS_HABILES_LIMITE_EXTEMPORANEA
    base = {"limite": limite, "norma": "LEY 1438 DE 2011", "articulo": "57"}
    if es_aseguradora_o_arl(g.eps or "", getattr(g, "tercero_nombre", None) or ""):
        return {**base, "estado": "no_aplica", "motivo": "aseguradora_o_arl"}
    radicacion = _solo_fecha(radicacion_para_el_plazo(g))
    recepcion = _solo_fecha(g.fecha_recepcion)
    if radicacion is None or recepcion is None:
        faltan = [
            nombre
            for nombre, valor in (
                ("la radicación de la factura", radicacion),
                ("la recepción de la glosa", recepcion),
            )
            if valor is None
        ]
        return {**base, "estado": "sin_dato", "faltan": faltan}
    if recepcion < radicacion:
        return {
            **base,
            "estado": "fechas_al_reves",
            "radicacion": radicacion.isoformat(),
            "recepcion": recepcion.isoformat(),
        }
    dias = dias_habiles_entre(radicacion, recepcion)
    return {
        **base,
        "estado": "extemporanea" if dias > limite else "en_terminos",
        "dias_habiles": dias,
        "radicacion": radicacion.isoformat(),
        "recepcion": recepcion.isoformat(),
    }


# ─── El contrato y la tarifa ─────────────────────────────────────────────────────


def buscar_contrato(ctx: Contexto) -> dict[str, Any]:
    from app.services import malla_contractual

    g = ctx.glosa
    dia, de_que = fecha_de_referencia(g)
    if dia is None:
        return {"estado": "sin_fecha", "pagador": g.eps}
    contrato = malla_contractual.vigente(g.eps or "", dia)
    if contrato is None:
        return {
            "estado": "sin_contrato",
            "pagador": g.eps,
            "fecha": dia.isoformat(),
            "fecha_de": de_que,
        }
    return {
        "estado": "vigente",
        "pagador": contrato.pagador,
        "numero": contrato.numero,
        "desde": contrato.desde.isoformat(),
        "hasta": contrato.hasta.isoformat() if contrato.hasta else None,
        "tarifa": contrato.tarifa_texto,
        "base": contrato.base,
        "factor": contrato.factor,
        "fecha": dia.isoformat(),
        "fecha_de": de_que,
    }


def buscar_tarifa(ctx: Contexto) -> dict[str, Any]:
    from app.services.tarifa_lookup_service import pre_lookup_tarifa

    g = ctx.glosa
    if not (g.codigo_glosa or "").strip().upper().startswith("TA"):
        return {"estado": "no_aplica"}
    from app.services.agente.herramientas import _conceptos

    texto = "\n".join(
        p
        for p in [(g.texto_glosa_original or "").strip()]
        + [(c.observacion_eps or "").strip() for c in _conceptos(ctx)]
        if p
    )
    info = pre_lookup_tarifa(
        ctx.db,
        cod_pref=g.codigo_glosa or "",
        eps=g.eps or "",
        tabla_excel=texto,
        contexto_pdf="",
        req_id=f"agente-{g.id}",
    )
    if not info:
        return {"estado": "sin_tarifa"}
    recomendacion = info.get("recomendacion") or {}
    return {
        "estado": "encontrada",
        "accion": recomendacion.get("accion"),
        "titulo": recomendacion.get("titulo"),
        "razon": str(recomendacion.get("razon") or "")[:300],
        "valor_facturado": info.get("valor_facturado"),
        "valor_pactado": info.get("valor_pactado_calc"),
        "valor_reconocido": info.get("valor_reconocido"),
    }


# ─── Las normas ──────────────────────────────────────────────────────────────────

#: Estados de la ficha con que una norma sí sirve de argumento.
_ESTADOS_QUE_SIRVEN = ("vigente", "compilada", "sin_dato")


def _ficha(clave: str) -> Optional[dict]:
    from app.services import normativa_completa

    return getattr(normativa_completa, "_TODAS_LAS_NORMAS", {}).get(clave)


def buscar_normativa(ctx: Contexto, *, causales: Optional[list[str]] = None) -> dict[str, Any]:
    from app.services import normativa_completa

    g = ctx.glosa
    dia, de_que = fecha_de_referencia(g)
    claves: list[str] = []
    for causal in causales or [g.codigo_glosa or ""]:
        for clave in normativa_completa.normas_relevantes_para_codigo(causal) or []:
            if clave not in claves:
                claves.append(clave)
    normas = []
    for clave in claves[:12]:
        ficha = _ficha(clave)
        if ficha is None:
            normas.append({"clave": clave, "norma": clave, "estado": "sin_ficha", "sirve": False})
            continue
        estado = normativa_completa.estado_de_la_norma(ficha)
        rige = normativa_completa.rige_el_dia(ficha, dia)
        normas.append(
            {
                "clave": clave,
                "norma": str(ficha.get("nombre") or clave),
                "estado": estado.get("estado"),
                "rige_el_dia": rige,
                "sirve": estado.get("estado") in _ESTADOS_QUE_SIRVEN and bool(rige),
            }
        )
    return {
        "fecha": dia.isoformat() if dia else None,
        "fecha_de": de_que,
        "normas": normas,
    }


# ─── Los precedentes ─────────────────────────────────────────────────────────────


def buscar_precedente(ctx: Contexto) -> dict[str, Any]:
    """Qué decidió la misma entidad en glosas de la misma familia de causal. Solo cuentas
    (una consulta agrupada): el escrito de otra glosa nunca se copia sin verificarlo."""
    from sqlalchemy import func

    from app.models.db import GlosaRecord
    from app.services.catalogo_glosas import pertenece_a_tipo

    g = ctx.glosa
    familia = pertenece_a_tipo(g.codigo_glosa or "")
    if not familia or not (g.eps or "").strip():
        return {"familia": familia, "entidad": g.eps, "decisiones": {}, "total": 0}
    filas = (
        ctx.db.query(GlosaRecord.decision_eps, func.count(GlosaRecord.id))
        .filter(
            GlosaRecord.eps == g.eps,
            GlosaRecord.codigo_glosa.like(f"{familia}%"),
            GlosaRecord.id != g.id,
            GlosaRecord.decision_eps.isnot(None),
            GlosaRecord.decision_eps != "",
        )
        .group_by(GlosaRecord.decision_eps)
        .all()
    )
    decisiones = {str(d).strip().upper(): int(n) for d, n in filas if d}
    return {
        "familia": familia,
        "entidad": g.eps,
        "decisiones": decisiones,
        "total": sum(decisiones.values()),
    }


# ─── Las citas del borrador ──────────────────────────────────────────────────────


def verificar_citas(ctx: Contexto) -> dict[str, Any]:
    """Los artículos que cita el borrador (en la fila, sin guardar) y que no existen en
    su norma. Solo para las normas cuyo último artículo conoce el catálogo."""
    import re

    from app.services.citation_verifier import articulos_que_no_existen

    texto = re.sub(r"<[^>]+>", " ", ctx.glosa.dictamen or "")
    hallados = articulos_que_no_existen(texto) or []
    return {
        "no_existen": [
            {
                "articulo": str(h.get("articulo") or ""),
                "norma": str(h.get("norma") or h.get("clave") or "")[:120],
            }
            for h in hallados
        ][:20]
    }


for _h in (
    Herramienta(
        nombre="revisar_oportunidad",
        descripcion="Los días hábiles entre la radicación de la factura y la glosa.",
        funcion=revisar_oportunidad,
        resumir=lambda r: {
            "estado": r.get("estado"),
            "dias_habiles": r.get("dias_habiles"),
            "limite": r.get("limite"),
        },
    ),
    Herramienta(
        nombre="buscar_contrato",
        descripcion="El contrato de la malla que regía ese día para ese pagador.",
        funcion=buscar_contrato,
        resumir=lambda r: {"estado": r.get("estado"), "numero": r.get("numero")},
    ),
    Herramienta(
        nombre="buscar_tarifa",
        descripcion="La tarifa pactada u oficial de una glosa de tarifa (TA).",
        funcion=buscar_tarifa,
        resumir=lambda r: {"estado": r.get("estado"), "accion": r.get("accion")},
    ),
    Herramienta(
        nombre="buscar_normativa",
        descripcion="Las normas de la causal, con su estado y si regían ese día.",
        funcion=buscar_normativa,
        resumir=lambda r: {
            "normas": len(r.get("normas") or []),
            "sirven": sum(1 for n in r.get("normas") or [] if n.get("sirve")),
        },
    ),
    Herramienta(
        nombre="buscar_precedente",
        descripcion="Qué decidió la misma entidad en glosas de la misma familia.",
        funcion=buscar_precedente,
        resumir=lambda r: {"familia": r.get("familia"), "total": r.get("total")},
    ),
    Herramienta(
        nombre="verificar_citas",
        descripcion="Los artículos que cita el borrador y que no existen.",
        funcion=verificar_citas,
        resumir=lambda r: {"no_existen": len(r.get("no_existen") or [])},
    ),
):
    registrar(_h)
