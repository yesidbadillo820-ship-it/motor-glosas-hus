"""Adapter Quality Gate ↔ GlosaService.

Conecta el `_llamar_ia` del GlosaService con el orchestrator del Quality
Gate, permitiendo activarlo via feature flag QUALITY_GATE_ENABLED.

Filosofía:
  - El flujo legacy sigue funcionando sin cambios cuando el flag está OFF
  - Cuando QUALITY_GATE_ENABLED=1, el dictamen pasa por:
      pre-val → IA → post-val → regenerar si falla
  - 09-12-2026 (P-295 c): la IA es la de siempre (Groq). A Claude, la IA de pago, solo va
    lo que ya iba sin la bandera: lo que el análisis marcó como caso difícil o lo que el
    administrador pidió con «IA de pago» (`modelo_override_forzado`). Ver `modelos_del_gate`.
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

#: El nombre con que el gate pide «la cadena de siempre»: el generador no fuerza ningún
#: modelo y `_llamar_ia` usa la IA principal del motor con su respaldo, como sin la bandera.
CADENA_DE_SIEMPRE = "groq"


def modelos_del_gate(modelo_override_forzado: str | None, router: list[str]) -> list[str]:
    """El orden de las IA que prueba el gate en sus intentos (P-295 c, 09-12-2026).

    Yesid: «El gate sigue revisando y solo el caso de verdad difícil va a Claude (PN-44)».
    Hasta ese día el gate seguía a su propio enrutador (`ia_router.enrutar`), que mandaba a
    Claude primero toda glosa de FAMISANAR, POSITIVA, FOMAG, SUMIMEDICAL, la PPL, la
    Policía y las Fuerzas Militares, y la de las demás desde $ 1 millón, ratificada o
    extemporánea, con dos códigos o más, sin código o larga. Y en el segundo intento
    también iba a Claude lo que el primero no pasó. En la semana de prueba fueron 73
    llamadas y US$ 7, donde antes no había ninguna.

    Ahora va a Claude solo lo que ya iba sin la bandera: lo que el análisis marcó como caso
    difícil (`routing_complejidad`) o lo que el administrador pidió con «IA de pago». Eso
    llega como `modelo_override_forzado`. Todo lo demás lo escribe la cadena de siempre en
    los tres intentos, y el gate lo revisa igual.
    """
    if not modelo_override_forzado:
        return [CADENA_DE_SIEMPRE]
    orden = ["anthropic"] + [m for m in router if m != "anthropic"]
    seen: set[str] = set()
    return [m for m in orden if not (m in seen or seen.add(m))]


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
    # Ronda 17 — si el caller forzó Anthropic, va primero: la señal de complejidad de
    # R-CEREBRO #5 (o de multi_codigo / refinar_dictamen / auto-crítica) no se pierde.
    # 09-12-2026 (P-295 c): si nadie lo forzó, el enrutador ya no manda a Claude.
    modelos_orden = modelos_del_gate(
        modelo_override_forzado, [decision.modelo_recomendado] + decision.modelos_fallback
    )

    razon_log = (
        f"sin Claude: nadie lo pidió (router={decision.complejidad}; P-295)"
        if not modelo_override_forzado
        else (
            f"FORZADO POR CALLER (modelo={modelo_override_forzado}) sobre "
            f"router={decision.complejidad}"
        )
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
        from app.services.grabadora_glosas import anotar_corrida_del_gate, repitiendo_una_grabada

        if repitiendo_una_grabada():
            return
        from app.database import SessionLocal
        from app.services.quality_gate_recorder import razones_del_resultado, registrar_run

        # 09-12-2026 (P-295): también en la grabación del análisis, que sí tiene la factura.
        anotar_corrida_del_gate(resultado.estado, razones_del_resultado(resultado))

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


def _escrito_entregado(resultado: QualityGateResult):
    """El intento que el gate entregó (el mejor), o el último revisado; None sin revisión."""
    intentos = [i for i in resultado.intentos if i.post_validation is not None]
    entregado = next((i for i in intentos if i.texto == resultado.dictamen_final), None)
    if entregado is None and intentos:
        entregado = intentos[-1]
    return entregado


def _errores_del_entregado(resultado: QualityGateResult) -> list[dict]:
    """Las revisiones de severidad ERROR que no pasó el escrito entregado.

    Cada una: {"revision", "razon"} y, la de las citas, también «citas»: todas las citas
    graves que la frenaron, como las nombra el revisor («CUPS 730102», «Resolución
    2284/2023»). Con ellas se mira al final si el texto que se entrega todavía las trae.
    """
    entregado = _escrito_entregado(resultado)
    if entregado is None:
        return []
    from app.services.quality_gate.post_validator import es_cita_grave

    revision = entregado.post_validation
    errores: list[dict] = []
    for nombre, r in revision.checks.items():
        razon = str(r.razon or "").strip()
        if r.ok or r.severidad != "ERROR" or not razon:
            continue
        error: dict = {"revision": str(nombre), "razon": _sin_senales_del_escrito(razon)}
        if nombre == "citas":
            error["citas"] = [
                str(i.get("cita") or "") for i in revision.citas_problematicas if es_cita_grave(i)
            ]
        errores.append(error)
    return errores


def errores_del_escrito_entregado(resultado: QualityGateResult) -> list[str]:
    """Las revisiones del gate que no pasó el escrito que entregó (el mejor intento).

    Son las de severidad ERROR, que son las que impiden aprobarlo, en las palabras del
    propio gate. Sin intento revisado, la lista sale vacía.
    """
    return [e["razon"] for e in _errores_del_entregado(resultado)]


# 10-12-2026 (la medición del gate en el PC, del 02-12 al 07-12). El freno se ponía
# apenas el gate se rendía, y DESPUÉS corrían las redes del motor sobre el escrito. Una
# de ellas le quita el rótulo de CUPS a un código que no está en el catálogo
# (`glosa_service._neutralizar_cups_sin_respaldo`): «CUPS 730102» queda «código
# 730102». El gate había frenado justo por ese «CUPS 730102», así que el escrito salía
# NO LISTO por algo que ya no tenía, y la misma red le cambiaba el texto al recuadro
# («cita(s) GRAVE(s) inválida(s): código 730102»). En 23 de los 104 NO LISTO del gate
# de esa semana el recuadro nombraba un código así. Es lo de siempre: EL SELLO TIENE QUE
# HABLAR DEL TEXTO FINAL. Por eso cada freno lleva escondido lo que no pasó, y
# `frenos_sobre_el_texto_final` lo vuelve a mirar sobre el escrito que de verdad se
# entrega. El atributo va en base64: las redes cambian palabras del texto y ahí no hay
# ninguna que cambiar.
ATRIBUTO_DEL_FRENO = "data-freno-del-gate"
_PAT_FRENO = re.compile(
    r"<div\b[^>]*\b" + ATRIBUTO_DEL_FRENO + r'="([A-Za-z0-9_=\-]*)"[^>]*>'
    r"(?:(?!<div\b|</div>).)*?</div>",
    re.DOTALL | re.IGNORECASE,
)


def _empacar(datos: dict) -> str:
    import base64
    import json

    crudo = json.dumps(datos, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(crudo).decode("ascii")


def _desempacar(valor: str) -> dict | None:
    import base64
    import binascii
    import json

    try:
        datos = json.loads(base64.urlsafe_b64decode(valor.encode("ascii")).decode("utf-8"))
    except (binascii.Error, ValueError, UnicodeError):
        return None
    return datos if isinstance(datos, dict) else None


def _datos_del_freno(resultado: QualityGateResult, codigo: str = "") -> dict:
    return {
        "codigo": str(codigo or ""),
        "intentos": len(resultado.intentos),
        "puntaje": resultado.score_final,
        "errores": _errores_del_entregado(resultado),
    }


def _recuadro_del_freno(datos: dict) -> str:
    from html import escape

    from app.services.marcas_de_bloqueo import MARCA_QUALITY_GATE_NO_APROBO

    n = int(datos.get("intentos") or 0)
    errores = [str(e.get("razon") or "") for e in datos.get("errores") or []][:3]
    lo_que = "".join(f"<br/>• {escape(e)}" for e in errores) or (
        "<br/>• El gate no dijo qué revisión falló."
    )
    return (
        '<div style="background:#fee2e2;border-left:4px solid #dc2626;'
        f'padding:16px;margin:15px 0;border-radius:8px;" {ATRIBUTO_DEL_FRENO}="{_empacar(datos)}">'
        f'<h4 style="color:#991b1b;margin:0 0 8px 0;">⛔ {MARCA_QUALITY_GATE_NO_APROBO}</h4>'
        '<p style="font-size:13px;line-height:1.7;color:#7f1d1d;margin:0;">'
        f"La IA lo escribió {n} {'vez' if n == 1 else 'veces'} y ninguna versión pasó las "
        f"revisiones del quality gate. Este es el mejor intento, con "
        f"{datos.get('puntaje')} de 100 puntos. Lo que no pasó:{lo_que}"
        "<br/><b>Revíselo antes de radicar, o vuelva a analizar.</b></p></div>"
    )


def _nota_del_freno(datos: dict) -> str:
    from html import escape

    from app.services.marcas_de_bloqueo import MARCA_QUALITY_GATE_NO_APROBO

    errores = [str(e.get("razon") or "") for e in datos.get("errores") or []][:2]
    lo_que = (" Lo que no pasó: " + "; ".join(escape(e) for e in errores) + ".") if errores else ""
    return (
        '<div style="margin-bottom:10px;padding:8px 10px;background:#fef2f2;'
        "border:1px solid #dc2626;border-radius:6px;font-size:11px;"
        f'color:#991b1b;font-weight:700;" {ATRIBUTO_DEL_FRENO}="{_empacar(datos)}">'
        f"⚠ {MARCA_QUALITY_GATE_NO_APROBO} — sección del {escape(str(datos.get('codigo')))}, "
        f"{datos.get('puntaje')} de 100 puntos.{lo_que} Revísela antes de radicar.</div>"
    )


def recuadro_no_aprobado(resultado: QualityGateResult) -> str:
    """El recuadro rojo del freno cuando el gate no aprobó el escrito principal.

    Lleva en el título la marca de `marcas_de_bloqueo`: el escrito queda NO LISTO con
    su motivo, y el papel que se radica no lo lleva. No toca el escrito. Al final del
    análisis se vuelve a mirar sobre el texto final (`frenos_sobre_el_texto_final`).
    """
    return _recuadro_del_freno(_datos_del_freno(resultado))


def sin_el_recuadro_no_aprobado(html: str) -> str:
    """El dictamen sin el recuadro rojo de `recuadro_no_aprobado`.

    10-12-2026 (HUS0000580254, FAMISANAR). El recuadro dice que el gate no aprobó el
    escrito que escribió la IA. Cuando una persona cambia ese escrito («✍ Corregir a
    mano», la respuesta de la médica del trámite de DGH o
    `tools/pegar_escritos_en_el_motor.py`), el recuadro habla de un texto que ya no
    está, y su marca dejaba el renglón NO LISTO aunque el escrito nuevo estuviera bien.
    El escrito nuevo pasa por los frenos de «Corregir a mano» (`escrito_cambiado`). El
    gate no lo vuelve a mirar: revisa lo que escribe la IA, y el texto de una persona va
    tal cual (MG-26). El aviso de una sección de varios códigos
    (`nota_de_seccion_no_aprobada`) no se toca: puede ser de otra sección."""
    from app.services.marcas_de_bloqueo import MARCA_QUALITY_GATE_NO_APROBO

    if not html or MARCA_QUALITY_GATE_NO_APROBO not in html:
        return html
    patron = re.compile(
        r"<div[^>]*>\s*<h4[^>]*>\s*⛔\s*"
        + re.escape(MARCA_QUALITY_GATE_NO_APROBO)
        + r"\s*</h4>.*?</div>",
        re.DOTALL,
    )
    return patron.sub("", html)


def nota_de_seccion_no_aprobada(codigo: str, resultado: QualityGateResult) -> str:
    """El aviso de una sección de varios códigos que el gate no aprobó, con la bandera.

    Lleva la marca de `marcas_de_bloqueo`: todo el escrito queda NO LISTO. Sin la
    bandera, la sección sigue con el aviso de siempre («REVISAR ESTE BLOQUE»), que no
    frena. Al final del análisis se vuelve a mirar, como el del código principal.
    """
    return _nota_del_freno(_datos_del_freno(resultado, codigo))


#: Lo que se le dice al auditor cuando el gate no aprobó el escrito principal.
AVISO_DEL_FRENO = (
    "OJO: el quality gate no aprobó el escrito (ninguna versión pasó sus revisiones). El "
    "dictamen quedó marcado como NO listo para radicar."
)


def frenos_sobre_el_texto_final(
    dictamen: str, *, eps: str | None, texto_del_escrito, texto_glosa: str | None = None
) -> tuple[str, list[str]]:
    """Vuelve a mirar cada freno del gate sobre el escrito que de verdad se entrega.

    Una cita grave que el gate objetó y que el texto final ya no trae (la quitó o la
    corrigió una red del motor) deja de frenar. Si no queda nada de lo que el gate
    objetó, el freno se quita; si queda algo, se vuelve a escribir con lo que queda. Las
    demás revisiones se quedan como las dejó el gate: ninguna red conocida las arregla, y
    repetirlas sobre el dictamen armado no mide lo mismo que midió el gate.

    `texto_del_escrito` saca el escrito del dictamen, sin la voz del motor
    (`glosa_service._sin_la_voz_del_motor`); `texto_glosa` es el de la glosa, como en el
    gate (P-66: citarla tal cual no es inventar). Devuelve el dictamen y, por cada freno que
    cambió, una frase para el auditor. Un freno que no se puede leer se queda igual.
    """
    if ATRIBUTO_DEL_FRENO not in (dictamen or ""):
        return dictamen, []
    from app.services.quality_gate.post_validator import citas_graves, razon_de_citas_graves

    graves_del_final: list[set[str]] = []

    def _graves() -> set[str]:
        if not graves_del_final:
            # El escrito final, sin los frenos mismos: ellos nombran las citas objetadas.
            escrito = texto_del_escrito(_PAT_FRENO.sub("", dictamen))
            graves_del_final.append(set(citas_graves(escrito, eps=eps, texto_glosa=texto_glosa)))
        return graves_del_final[0]

    avisos: list[str] = []

    def _al_dia(m: "re.Match[str]") -> str:
        datos = _desempacar(m.group(1))
        if not datos or not datos.get("errores"):
            return m.group(0)
        quedan: list[dict] = []
        corregidas: list[str] = []
        for error in datos["errores"]:
            citas = [str(c) for c in error.get("citas") or []]
            if error.get("revision") != "citas" or not citas or "" in citas:
                quedan.append(error)  # sin las citas, no hay con qué volver a mirarla
                continue
            siguen = [c for c in citas if c in _graves()]
            corregidas += [c for c in citas if c not in siguen]
            if siguen == citas:
                quedan.append(error)
            elif siguen:
                quedan.append({**error, "citas": siguen, "razon": razon_de_citas_graves(siguen)})
        if not corregidas:
            return m.group(0)
        donde = f"La sección del {datos.get('codigo')}" if datos.get("codigo") else "El escrito"
        cuales = ", ".join(f"«{c}»" for c in corregidas[:3])
        if not quedan:
            avisos.append(
                f"{donde} no había pasado el quality gate por {cuales}, y el texto final ya no "
                "lo trae: el motor lo corrigió después del gate. Eso ya no lo deja NO LISTO."
            )
            return ""
        avisos.append(
            f"{donde} no había pasado el quality gate. El motor ya corrigió {cuales} en el "
            "texto final; lo demás que encontró el gate sigue frenándolo."
        )
        nuevos = {**datos, "errores": quedan}
        return _nota_del_freno(nuevos) if datos.get("codigo") else _recuadro_del_freno(nuevos)

    return _PAT_FRENO.sub(_al_dia, dictamen), avisos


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
