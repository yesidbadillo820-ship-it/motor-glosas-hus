"""Adapter Quality Gate ↔ GlosaService.

Conecta el `_llamar_ia` del GlosaService con el orchestrator del Quality
Gate, permitiendo activarlo via feature flag QUALITY_GATE_ENABLED.

Filosofía:
  - El flujo legacy sigue funcionando sin cambios cuando el flag está OFF
  - Cuando QUALITY_GATE_ENABLED=1, el dictamen pasa por:
      pre-val → IA (con modelo del router) → post-val → regenerar si falla
  - Adopt incremental: probar con 10% del tráfico, luego 50%, luego 100%

Uso desde glosa_service.py (ejemplo, NO requerido aún):

    from app.services.quality_gate_adapter import (
        es_quality_gate_activo,
        ejecutar_con_quality_gate,
    )

    if es_quality_gate_activo():
        resultado = await ejecutar_con_quality_gate(
            servicio=self,
            data=data,
            modo_resp=modo_resp,
            cod_res=cod_res,
            ...
        )
        if resultado.aprobado:
            arg_ia = resultado.dictamen_final
        else:
            # Escalar o usar borrador con warning
            arg_ia = resultado.dictamen_final or texto_fallback
"""

from __future__ import annotations

import logging
import os
import re
import time
from pathlib import Path
from typing import Any

from app.services.ia_router import enrutar
from app.services.quality_gate import (
    QualityGateResult,
    ejecutar_quality_gate,
)
from app.utils.moneda import parse_valor_cop

logger = logging.getLogger("motor_glosas.quality_gate_adapter")

#: F6 (02-12-2026, PU-10: «con la bandera y su reversa a mano»). Si este archivo existe,
#: el quality gate queda apagado desde el siguiente análisis, sin reiniciar el motor ni
#: tocar el `.env`. En el PC el motor corre con otra cuenta, y reiniciarlo a mano puede
#: pedir permisos que la sesión del auditor no tiene. `data/` no la versiona git, y el
#: autodespliegue no la borra. Guía: `docs/QUALITY_GATE_F6.md`.
APAGADO_A_MANO = Path(__file__).resolve().parents[2] / "data" / "quality_gate_apagado.txt"


def apagado_a_mano() -> bool:
    """¿Alguien apagó el quality gate con el archivo de la reversa?"""
    try:
        return APAGADO_A_MANO.exists()
    except OSError:
        return False


def es_quality_gate_activo() -> bool:
    """True si la variable de entorno QUALITY_GATE_ENABLED está seteada.

    Por defecto OFF para no afectar producción. Activar con:
      QUALITY_GATE_ENABLED=1

    También permite activación parcial por % (canary):
      QUALITY_GATE_ROLLOUT_PCT=10  → 10% del tráfico usa quality gate

    F6 (02-12-2026): con la bandera encendida, el archivo `APAGADO_A_MANO` lo apaga
    igual, sin reiniciar el motor.
    """
    flag = os.environ.get("QUALITY_GATE_ENABLED", "").lower().strip()
    return flag in ("1", "true", "yes", "on") and not apagado_a_mano()


def porcentaje_rollout() -> int:
    """0-100. Si está seteado, se usa solo en ese % del tráfico.
    Útil para canary deploy."""
    try:
        return max(0, min(100, int(os.environ.get("QUALITY_GATE_ROLLOUT_PCT", "100"))))
    except ValueError:
        return 100


def debe_usar_quality_gate(*, glosa_id: int | None = None) -> bool:
    """Decide si la glosa actual debe procesarse con Quality Gate.

    Si el flag global está OFF → False siempre.
    Si está ON pero hay rollout < 100% → True solo para el % indicado
    (sticky por glosa_id si está disponible, sino random).
    """
    if not es_quality_gate_activo():
        return False
    pct = porcentaje_rollout()
    if pct >= 100:
        return True
    if pct <= 0:
        return False
    # Sticky por glosa_id para que la misma glosa siempre tome la misma decisión
    if glosa_id is not None:
        return (int(glosa_id) % 100) < pct
    # Random para casos sin id
    import random

    return random.randint(0, 99) < pct


async def ejecutar_con_quality_gate(
    *,
    servicio: Any,  # GlosaService instance
    eps: str,
    codigo_glosa: str,
    valor_objetado: str | int | float | None,
    texto_glosa: str,
    es_ratificacion: bool = False,
    es_extemporanea: bool = False,
    system_prompt: str = "",
    user_prompt: str = "",
    glosa_id: int | None = None,
    proveedores_disponibles: set[str] | None = None,
    clausulas_contrato: list[dict] | None = None,
    modelo_override_forzado: str | None = None,
    contexto_pdf: str = "",
    origen: str = "",
) -> QualityGateResult:
    """Ejecuta el pipeline Quality Gate usando el `_llamar_ia` del servicio.

    F6 (02-12-2026): cada corrida queda guardada en `quality_gate_runs`, con `origen`
    (quién la pidió: «analizar» o «varios códigos») y lo que tardó. Ver
    `_guardar_la_corrida`.

    Args:
        servicio: instancia de GlosaService (para acceder a _llamar_ia)
        eps, codigo_glosa, valor_objetado, texto_glosa: inputs del caso
        es_ratificacion, es_extemporanea: para post-validación
        system_prompt: prompt del sistema (estructura/reglas)
        user_prompt: prompt del usuario (datos del caso)
        glosa_id: opcional, para sticky canary
        proveedores_disponibles: set de "groq"/"anthropic"
        modelo_override_forzado: cuando el caller ya detectó complejidad
            crítica (R-CEREBRO #5 en glosa_service o el detector
            compartido), pasa aquí el ID del modelo Anthropic
            ("claude-sonnet-4-6", "claude-opus-4-7", etc.) y el adapter
            antepone "anthropic" al orden de modelos y propaga ese ID al
            generador. RESPONDE el bug detectado en ronda 17 donde el
            R-CEREBRO #5 perdía su señal de complejidad al pasar por el QG.
        contexto_pdf: texto extraído de PDFs soporte. Se pasa al router
            para que también detecte palabras-clave críticas que solo
            estén en el contexto y no en el texto_glosa.

    Returns:
        QualityGateResult — ver app/services/quality_gate/orchestrator.py
    """
    # Decidir orden de modelos según router. parse_valor_cop en vez de
    # float(): los valores llegan como "$ 7.700,00" desde _extraer_valor y
    # float() crudo lanzaba ValueError → el adapter completo caía al path
    # legacy (QG muerto para toda glosa con valor monetario en el texto).
    decision = enrutar(
        eps=eps,
        valor=parse_valor_cop(valor_objetado) if valor_objetado else None,
        texto_glosa=texto_glosa,
        es_ratificacion=es_ratificacion,
        es_extemporanea=es_extemporanea,
        proveedores_disponibles=proveedores_disponibles,
        # Texto libre (sin código) → COMPLEJA → Claude. El router necesita
        # saber si el caller ya tiene un código válido aunque el texto no
        # lo repita (auditoría 10-jun-2026 P1-5).
        codigo_glosa=codigo_glosa or "",
        contexto_pdf=contexto_pdf,
    )
    modelos_orden = [decision.modelo_recomendado] + decision.modelos_fallback
    # Ronda 17 — si el caller forzó Anthropic, anteponer al orden para que
    # sea el primer intento. Garantiza que la señal de complejidad de
    # R-CEREBRO #5 (o de multi_codigo / refinar_dictamen / auto-crítica)
    # llegue al QG y no se pierda en la decisión interna del router.
    if modelo_override_forzado:
        modelos_orden = ["anthropic"] + [m for m in modelos_orden if m != "anthropic"]
    # Dedup preservando orden
    seen: set[str] = set()
    modelos_orden = [m for m in modelos_orden if not (m in seen or seen.add(m))]

    razon_log = decision.razon
    if modelo_override_forzado:
        razon_log = (
            f"FORZADO POR CALLER (modelo={modelo_override_forzado}) sobre "
            f"router={decision.complejidad}"
        )

    logger.info(
        f"[QG-Adapter] glosa_id={glosa_id} → router: {decision.complejidad} → "
        f"orden modelos: {modelos_orden} ({razon_log})"
    )

    # Generador adapta _llamar_ia al contrato del orchestrator.
    #
    # Bug auditoría jun-2026 (P1 #2): la versión anterior ignoraba `modelo`
    # y llamaba _llamar_ia sin bypass_cache. Como la clave de caché es
    # (primary|modelo|eps|codigo|system|user) y los prompts no cambian entre
    # intentos, los intentos 2 y 3 devolvían la MISMA respuesta cacheada que
    # el post-validador acababa de rechazar → la regeneración era un no-op.
    n_llamadas = 0

    async def generador(modelo: str, **contexto: Any) -> tuple[str, str]:
        nonlocal n_llamadas
        n_llamadas += 1
        es_regeneracion = n_llamadas > 1

        # `modelo` es un PROVEEDOR del router ("groq"/"anthropic").
        # _llamar_ia solo permite forzar proveedor vía
        # modelo_override (que siempre enruta a Anthropic con ese model id);
        # para el resto respeta primary_ai + su cadena de fallback.
        modelo_override = None
        if modelo == "anthropic" and getattr(servicio, "anthropic_key", None):
            # Ronda 17 — si el caller pasó modelo_override_forzado (típicamente
            # "claude-sonnet-4-6" cuando R-CEREBRO #5 detectó complejidad o
            # "claude-opus-4-7" en casos super-críticos), usamos ese modelo
            # específico; sino caemos al anthropic_model genérico del servicio.
            modelo_override = (
                modelo_override_forzado
                if modelo_override_forzado
                else getattr(servicio, "anthropic_model", None)
            )

        texto_resp, modelo_real = await servicio._llamar_ia(
            system=system_prompt,
            user=user_prompt,
            eps=eps,
            codigo=codigo_glosa,
            modelo_override=modelo_override,
            # Intento 1 puede servirse de caché (ahorro). Intentos 2+ existen
            # porque el post-validador rechazó el anterior: servir caché ahí
            # repetiría la respuesta defectuosa.
            bypass_cache=es_regeneracion,
        )
        # Extraer argumento del XML si aplica
        try:
            arg = servicio._xml("argumento", texto_resp, "") or texto_resp
        except Exception:
            arg = texto_resp
        return (arg, modelo_real or modelo)

    inicio = time.monotonic()
    resultado = await ejecutar_quality_gate(
        eps=eps,
        codigo_glosa=codigo_glosa,
        valor_objetado=valor_objetado,
        texto_glosa=texto_glosa,
        generador=generador,
        es_ratificacion=es_ratificacion,
        es_extemporanea=es_extemporanea,
        max_intentos=3,
        modelos_fallback=modelos_orden,
        clausulas_contrato=clausulas_contrato,
        # El prompt completo es la única lista fiel de lo que la IA de verdad
        # vio: la glosa, el contexto contractual y el texto de los soportes
        # que se hayan podido leer. Con esto, el check de cantidades solo
        # acusa lo que nadie le entregó.
        fuentes_adicionales=[user_prompt],
    )
    _guardar_la_corrida(
        resultado,
        eps=eps,
        codigo_glosa=codigo_glosa,
        origen=origen,
        tiempo_ms=int((time.monotonic() - inicio) * 1000),
    )
    return resultado


def _guardar_la_corrida(
    resultado: QualityGateResult,
    *,
    eps: str,
    codigo_glosa: str,
    origen: str,
    tiempo_ms: int,
) -> None:
    """F6: cada corrida del quality gate queda en la tabla `quality_gate_runs`.

    Hasta el 02-12-2026 nadie la guardaba: `quality_gate_recorder.registrar_run`
    existía y ninguna parte la llamaba. Por eso la consulta E de la línea base y el
    tablero de estadísticas del gate daban cero, aunque en las glosas de varios códigos
    el gate corre siempre. Sin estos números, la semana de prueba de F6 no tendría con
    qué medirse.

    No se guardan las repeticiones de glosas grabadas (sin IA de verdad), y si la base
    no responde, el análisis sigue igual.
    """
    try:
        from app.services.grabadora_glosas import repitiendo_una_grabada

        if repitiendo_una_grabada():
            return
        from app.database import SessionLocal
        from app.services.quality_gate_recorder import registrar_run

        db = SessionLocal()
        try:
            registrar_run(
                db,
                resultado,
                eps=str(eps or ""),
                codigo_glosa=str(codigo_glosa or ""),
                # Quién la pidió: el análisis de la glosa o una sección de varios códigos.
                creado_por=str(origen or ""),
                tiempo_ms=tiempo_ms,
            )
        finally:
            db.close()
    except Exception as e:  # noqa: BLE001 — la corrida sin guardar no tumba el análisis
        logger.warning(f"[QG] no se pudo guardar la corrida: {type(e).__name__}: {e}")


# ─── F6: el escrito que el gate no aprobó sale NO LISTO, con el motivo ──────────

# El papel que se radica quita los recuadros del motor, salvo los que traen el escrito
# (`html_a_texto._SENALES_DEL_ESCRITO`). Lo que diga el gate se escribe sin esas palabras.
_SENALES_DEL_ESCRITO = (
    (re.compile(r"argumentaci[oó]n", re.IGNORECASE), "escrito"),
    (re.compile(r"c[oó]digo\s+glosa", re.IGNORECASE), "código de la glosa"),
)


def _sin_senales_del_escrito(texto: str) -> str:
    for patron, cambio in _SENALES_DEL_ESCRITO:
        texto = patron.sub(cambio, texto)
    return texto


def errores_del_escrito_entregado(resultado: QualityGateResult) -> list[str]:
    """Las revisiones del gate que no pasó el escrito que entregó (el mejor intento).

    Son las de severidad ERROR, que son las que impiden aprobarlo, en las palabras del
    propio gate. Sin intento revisado, la lista sale vacía.
    """
    intentos = [i for i in resultado.intentos if i.post_validation is not None]
    entregado = next((i for i in intentos if i.texto == resultado.dictamen_final), None)
    if entregado is None and intentos:
        entregado = intentos[-1]
    if entregado is None:
        return []
    errores = [
        str(r.razon or "").strip()
        for r in entregado.post_validation.checks.values()
        if not r.ok and r.severidad == "ERROR"
    ]
    return [_sin_senales_del_escrito(e) for e in errores if e]


def recuadro_no_aprobado(resultado: QualityGateResult) -> str:
    """El recuadro rojo del freno cuando el gate no aprobó el escrito principal.

    Lleva en el título la marca de `marcas_de_bloqueo`: el escrito queda NO LISTO con
    su motivo, y el papel que se radica no lo lleva. No toca el escrito.
    """
    from html import escape

    from app.services.marcas_de_bloqueo import MARCA_QUALITY_GATE_NO_APROBO

    n = len(resultado.intentos)
    errores = errores_del_escrito_entregado(resultado)[:3]
    lo_que = "".join(f"<br/>• {escape(e)}" for e in errores) or (
        "<br/>• El gate no dijo qué revisión falló."
    )
    return (
        '<div style="background:#fee2e2;border-left:4px solid #dc2626;'
        'padding:16px;margin:15px 0;border-radius:8px;">'
        f'<h4 style="color:#991b1b;margin:0 0 8px 0;">⛔ {MARCA_QUALITY_GATE_NO_APROBO}</h4>'
        '<p style="font-size:13px;line-height:1.7;color:#7f1d1d;margin:0;">'
        f"La IA lo escribió {n} {'vez' if n == 1 else 'veces'} y ninguna versión pasó las "
        f"revisiones del quality gate. Este es el mejor intento, con "
        f"{resultado.score_final} de 100 puntos. Lo que no pasó:{lo_que}"
        "<br/><b>Revíselo antes de radicar, o vuelva a analizar.</b></p></div>"
    )


def nota_de_seccion_no_aprobada(codigo: str, resultado: QualityGateResult) -> str:
    """El aviso de una sección de varios códigos que el gate no aprobó, con la bandera.

    Lleva la marca de `marcas_de_bloqueo`: todo el escrito queda NO LISTO. Sin la
    bandera, la sección sigue con el aviso de siempre («REVISAR ESTE BLOQUE»), que no
    frena.
    """
    from html import escape

    from app.services.marcas_de_bloqueo import MARCA_QUALITY_GATE_NO_APROBO

    errores = errores_del_escrito_entregado(resultado)[:2]
    lo_que = (" Lo que no pasó: " + "; ".join(escape(e) for e in errores) + ".") if errores else ""
    return (
        '<div style="margin-bottom:10px;padding:8px 10px;background:#fef2f2;'
        "border:1px solid #dc2626;border-radius:6px;font-size:11px;"
        'color:#991b1b;font-weight:700;">'
        f"⚠ {MARCA_QUALITY_GATE_NO_APROBO} — sección del {escape(codigo)}, "
        f"{resultado.score_final} de 100 puntos.{lo_que} Revísela antes de radicar.</div>"
    )


def registrar_estadistica_qg(resultado: QualityGateResult) -> None:
    """Loguea estadísticas del Quality Gate para análisis posterior.

    Compatible con el sistema PostHog si está configurado.
    """
    try:
        from app.services.posthog_service import track_event

        track_event(
            "quality_gate_executed",
            properties={
                "estado": resultado.estado,
                "score_final": resultado.score_final,
                "n_intentos": len(resultado.intentos),
                "n_regeneraciones": resultado.n_regeneraciones,
                "modelo_final": resultado.modelo_final,
            },
        )
    except Exception:
        pass  # adorno: PostHog es opcional

    logger.info(
        f"[QG] {resultado.estado} | score={resultado.score_final} | "
        f"intentos={len(resultado.intentos)} | modelo_final={resultado.modelo_final}"
    )
