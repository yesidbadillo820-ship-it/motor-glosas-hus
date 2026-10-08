from app.core.config import espera_maxima
from app.services.modelos_anthropic import temperatura_si_aplica
import os
import re
import json
import hashlib
import asyncio
import time
from datetime import datetime, timedelta

from app.services import reglas_casos_fno as _rcf
from app.services import ubicacion_soportes as _ubic
from typing import Optional

import httpx
from cachetools import TTLCache
from fastapi import HTTPException
from groq import AsyncGroq

from app.services.auditor_forense import sin_mapa_con_texto
from app.services.citation_verifier import CITA_DE_CLAUSULA
from app.services import grabadora_glosas as _grab
from app.models.schemas import GlosaInput, GlosaResult
from app.core.logging_utils import logger
from app.utils.parsers_glosa import _servicio_del_renglon_del_concepto


class IANoDisponibleError(RuntimeError):
    """Ningún proveedor de IA respondió: el análisis debe fallar limpio,
    nunca guardarse con el error del proveedor como dictamen."""

    def __init__(self, mensaje: str):
        super().__init__(mensaje)
        self.mensaje = mensaje


# Mínimo de argumentación real para que un dictamen exista. Por debajo de
# esto no hay defensa que radicar: es una carátula vacía.
MIN_CHARS_ARGUMENTO = 120


class DictamenSinArgumentoError(RuntimeError):
    """La IA no produjo argumentación: no se arma carátula ni se guarda."""

    def __init__(self, mensaje: str):
        super().__init__(mensaje)
        self.mensaje = mensaje


class GlosaSinDatosError(ValueError):
    """El concepto no trae la glosa de la entidad: no hay qué contestar.

    No se llama a la IA ni se arma carátula. La ruta lo muestra como un aviso
    para el auditor, no como un fallo del sistema.
    """

    def __init__(self, mensaje: str):
        super().__init__(mensaje)
        self.mensaje = mensaje


MENSAJE_CONCEPTO_SIN_GLOSA = (
    "No se generó el dictamen: este concepto no trae la glosa de la entidad. No "
    "tiene código de glosa, ni valor objetado, ni lo que la entidad objeta: «Glosa "
    "sin concepto específico asignado» lo pone el sistema cuando el concepto quedó "
    "sin código. Pegue el texto de la glosa tal como lo mandó la entidad —con su "
    "código, su valor y su observación— y vuelva a analizar."
)


def _solo_texto_argumento(argumento: str) -> str:
    """El texto real del argumento, sin etiquetas ni espacios de relleno.

    28-09-2026 — si le llega el dictamen entero, devuelve solo lo que va bajo
    «ARGUMENTACIÓN JURÍDICA» (ver `dictamen_secciones.argumentacion_html`).
    Hasta hoy solo le quitaba las etiquetas, y los diez controles que la usan
    con el dictamen entero leían también la tabla de cabecera, el renglón del
    servicio, el contrato, la tarifa y la relación de soportes: ahí encontraban
    la palabra, la cifra o la fecha que buscaban, y no avisaban. El 01-09 ya se
    había visto con las objeciones sin contestar («se pregunta solo por el
    argumento»), pero el arreglo pasaba por esta misma función.
    """
    from app.services.dictamen_secciones import argumentacion_html

    limpio = re.sub(r"<[^>]+>", " ", argumentacion_html(argumento) or argumento or "")
    limpio = limpio.replace("&nbsp;", " ")
    return re.sub(r"\s+", " ", limpio).strip()


def _todo_el_escrito(dictamen: str) -> str:
    """Todo lo que se radica, en texto: el argumento y la sección de cada causal.

    Sin la tabla de cabecera ni los recuadros del motor. Si el dictamen no trae
    bloques de argumentación (un texto suelto), el texto sin etiquetas.
    """
    from app.services.dictamen_secciones import bloques_de_argumentacion

    bloques = bloques_de_argumentacion(dictamen or "") or [dictamen or ""]
    limpio = re.sub(r"<[^>]+>", " ", " ".join(bloques)).replace("&nbsp;", " ")
    return re.sub(r"\s+", " ", limpio).strip()


def _escrito_con_dos_encabezados(dictamen: str) -> bool:
    """¿Algún escrito del dictamen arranca dos veces con «ESE HUS NO ACEPTA…»?

    29-09-2026 (GL-4680). Se cuenta en cada bloque de la argumentación: en un
    dictamen de varios códigos cada sección es un escrito con su propio
    encabezado, y juntas no son un escrito con dos (lo mostró la revisión).
    """
    from app.services.dictamen_secciones import bloques_de_argumentacion
    from app.services.validador_dictamen import contar_encabezados_de_la_casa

    bloques = bloques_de_argumentacion(dictamen) or [dictamen or ""]
    return any(contar_encabezados_de_la_casa(b) >= 2 for b in bloques)


# Etiquetas HTML (<b>, <div style="...">) y entidades (&nbsp;): lo único
# del texto que NO se puede tocar al pasar a mayúsculas.
_ETIQUETA_O_ENTIDAD = re.compile(r"(<[^>]*>|&[a-zA-Z#0-9]+;)")


def a_mayusculas_html(texto: str) -> str:
    """MAYÚSCULAS en lo que se lee; intactas las etiquetas y las entidades.

    Un dictamen se radica ante la EPS en mayúsculas — así lo escribe el
    hospital desde siempre. Hasta el 05-08-2026 dependía de que el modelo
    hiciera caso: unos salían enteros en mayúscula y otros en minúscula, y
    aparecía el defecto «En ESE orden de ideas» —«ESE» es la sigla del
    hospital (Empresa Social del Estado) y quedaba en mayúscula sola,
    dentro de una frase en minúscula, como si fuera un error de tipeo—.
    Esto lo decide el sistema, no el modelo.
    """
    if not texto:
        return texto
    return "".join(
        parte if _ETIQUETA_O_ENTIDAD.fullmatch(parte) else parte.upper()
        for parte in _ETIQUETA_O_ENTIDAD.split(texto)
    )


# Firmas que delatan un error de proveedor dentro de un texto que pretende
# ser dictamen. Cinturón de persistencia: si aparecen, NO se guarda.
FIRMAS_ERROR_PROVEEDOR = (
    "error code:",
    "invalid_api_key",
    "invalid api key",
    "invalid_request_error",
    "authentication_error",
    "rate_limit_error",
    "overloaded_error",
    "api key no configurada",
)


def texto_con_error_de_proveedor(texto: str) -> bool:
    bajo = (texto or "").lower()
    return any(f in bajo for f in FIRMAS_ERROR_PROVEEDOR)


def _causa_corta(error) -> str:
    """La causa de UN proveedor, en cristiano."""
    s = str(error).lower()
    if "invalid_api_key" in s or "invalid api key" in s or "authentication" in s or "401" in s:
        return "su clave está inválida o vencida"
    if "rate limit" in s or "429" in s:
        return "está en límite de uso (demasiadas peticiones)"
    if "overloaded" in s or "529" in s or "503" in s:
        return "está saturado"
    if "insufficient" in s or "credit" in s or "billing" in s or "quota" in s:
        return "la cuenta no tiene saldo/cupo"
    if "timeout" in s or "timed out" in s:
        return "no respondió a tiempo"
    if "connection" in s or "network" in s or "dns" in s:
        return "no se pudo conectar (red)"
    # Visto en producción 04-08: un proveedor puede fallar sin devolver
    # texto y el aviso quedaba en «ANTHROPIC: .» — decir algo siempre.
    detalle = str(error).strip()[:90]
    return detalle or f"no respondió ({type(error).__name__})"


def _mensaje_ia_caida(error, fallos=None) -> str:
    """El mensaje que ve el auditor: qué proveedor falló y por qué.

    Con varios proveedores en cadena (Groq principal + Anthropic de
    respaldo) hay que nombrarlos a TODOS: decir solo el último confunde
    —el auditor ve el error de un proveedor que ni siquiera es el suyo—.
    """
    if fallos:
        partes = []
        for item in fallos:
            # (proveedor, error) o (proveedor, error, prefijo_de_clave)
            nombre, err = item[0], item[1]
            pref = item[2] if len(item) > 2 else ""
            causa = _causa_corta(err)
            # Incidente 04-08-2026: con DOS motores vivos, el que respondía
            # tenía la clave anterior. Decir cuál clave se usó convierte un
            # misterio ("pero si ya la cambié") en un dato comparable con el
            # log de arranque y con el panel de Diagnóstico.
            if pref and "clave" in causa:
                causa = f"{causa} (la que usó: {pref}…)"
            partes.append(f"{nombre.upper()}: {causa}")
        detalle = " · ".join(partes)
        return (
            f"Ningún proveedor de IA respondió → {detalle}. "
            "El análisis NO se guardó. Revise la configuración del proveedor "
            "principal o vuelva a intentarlo en unos minutos."
        )
    s = str(error).lower()
    if "invalid_api_key" in s or "invalid api key" in s or "authentication" in s or "401" in s:
        return (
            "La IA no está disponible: la clave del proveedor está inválida o vencida. "
            "El análisis NO se guardó. Administración debe renovar la clave "
            "(ANTHROPIC_API_KEY / GROQ_API_KEY) en el servidor."
        )
    if "rate limit" in s or "429" in s or "overloaded" in s or "529" in s:
        return (
            "La IA está saturada en este momento. El análisis NO se guardó: "
            "vuelva a intentarlo en 2 o 3 minutos."
        )
    if "insufficient" in s or "credit" in s or "billing" in s:
        return (
            "La cuenta del proveedor de IA no tiene saldo. El análisis NO se guardó. "
            "Administración debe revisar la facturación del proveedor."
        )
    return (
        f"La IA no está disponible ({str(error)[:120]}). "
        "El análisis NO se guardó: vuelva a intentarlo o avise a administración."
    )


from app.services.glosa_ia_prompts import get_system_prompt, build_user_prompt

_CACHE_IA: TTLCache = TTLCache(maxsize=500, ttl=3600)


# ─── R54 P3: tarifas Anthropic (USD por millón de tokens) ───────────────
# Fuente: https://docs.anthropic.com/en/docs/about-claude/pricing
# Se actualizan manualmente cuando Anthropic cambia precios.
# Cache READ es 10% del precio de input normal (oferta estándar Anthropic).
# Cache WRITE 5min: 1.25× input. WRITE 1h (extended-cache-ttl): 2× input.
_TARIFAS_ANTHROPIC_USD_POR_MTOK = {
    # Generación actual
    "claude-sonnet-5": {"input": 2.0, "output": 10.0},
    "claude-opus-5": {"input": 5.0, "output": 25.0},
    # Familia Sonnet 4.x (se conservan: hay glosas ya costeadas con ellos)
    "claude-sonnet-4-6": {"input": 3.0, "output": 15.0},
    "claude-sonnet-4-5": {"input": 3.0, "output": 15.0},
    "claude-sonnet-4-7": {"input": 3.0, "output": 15.0},
    # 10-09-2026 — los Opus estaban a 15,00 / 75,00: el precio de la
    # generación Opus 3, no la de estos. Sobreestimaba el costo por TRES.
    # Los tres valen 5,00 / 25,00.
    "claude-opus-4-6": {"input": 5.0, "output": 25.0},
    "claude-opus-4-7": {"input": 5.0, "output": 25.0},
    "claude-opus-4-8": {"input": 5.0, "output": 25.0},
    # Familia Haiku. El nombre CON fecha estaba y el pelado no, pero el
    # motor usa el pelado para el ping de `ia_status`: caía al default y se
    # cobraba a 3,00 / 15,00 en vez de 1,00 / 5,00.
    "claude-haiku-4-5": {"input": 1.0, "output": 5.0},
    "claude-haiku-4-5-20251001": {"input": 1.0, "output": 5.0},
    # Default conservador: sobreestimar es el error seguro de los dos.
    "_default": {"input": 3.0, "output": 15.0},
}


def _calcular_costo_anthropic_usd(usage: dict, modelo: str) -> float:
    """Estima el costo USD de una llamada a Claude a partir del 'usage'.

    Considera:
      - input_tokens (precio normal)
      - cache_creation_input_tokens (con TTL=1h, 2× del precio input)
      - cache_read_input_tokens (10% del precio input)
      - output_tokens (precio output)
    """
    if not isinstance(usage, dict):
        return 0.0
    tarifas = _TARIFAS_ANTHROPIC_USD_POR_MTOK.get(
        modelo,
        _TARIFAS_ANTHROPIC_USD_POR_MTOK["_default"],
    )
    p_in = tarifas["input"]
    p_out = tarifas["output"]
    inp = usage.get("input_tokens", 0) or 0
    cwrite = usage.get("cache_creation_input_tokens", 0) or 0
    cread = usage.get("cache_read_input_tokens", 0) or 0
    out = usage.get("output_tokens", 0) or 0
    costo = (
        (inp * p_in) + (cwrite * p_in * 2.0) + (cread * p_in * 0.1) + (out * p_out)
    ) / 1_000_000.0
    return round(costo, 6)


def _log_metricas_anthropic(usage: dict, modelo: str, latencia_ms: int) -> None:
    """Loggea SIEMPRE las métricas de un call a Anthropic en formato
    estructurado y parseable. Permite agregaciones desde Sentry / Loki.

    Formato:
      [ANTHROPIC-CALL] model=X latency_ms=Y in=Yt cache_w=Yt cache_r=Yt
                       out=Yt cost_usd=$0.012345 cache_hit_pct=NN.N
    """
    if not isinstance(usage, dict):
        return
    inp = usage.get("input_tokens", 0) or 0
    cwrite = usage.get("cache_creation_input_tokens", 0) or 0
    cread = usage.get("cache_read_input_tokens", 0) or 0
    out = usage.get("output_tokens", 0) or 0
    total_in = inp + cwrite + cread
    cache_hit_pct = (cread / total_in * 100.0) if total_in else 0.0
    costo = _calcular_costo_anthropic_usd(usage, modelo)
    logger.info(
        f"[ANTHROPIC-CALL] model={modelo} latency_ms={latencia_ms} "
        f"in={inp}t cache_w={cwrite}t cache_r={cread}t out={out}t "
        f"cost_usd=${costo:.6f} cache_hit_pct={cache_hit_pct:.1f}"
    )
    # R55 P2 + R56 P1: persistir en ai_calls + atribución a usuario/glosa
    # vía ContextVars (sin acoplar firma del helper a la cadena de llamadas).
    # Try/except defensivo: un fallo de BD jamás debe romper la respuesta
    # IA — la métrica es secundaria al producto.
    try:
        from app.core.logging_utils import glosa_id_var, user_email_var
        from app.database import SessionLocal
        from app.models.db import AICallRecord

        db = SessionLocal()
        try:
            db.add(
                AICallRecord(
                    proveedor="anthropic",
                    modelo=modelo,
                    latency_ms=int(latencia_ms or 0),
                    input_tokens=inp,
                    cache_creation_input_tokens=cwrite,
                    cache_read_input_tokens=cread,
                    output_tokens=out,
                    cost_usd=costo,
                    user_email=(user_email_var.get() or None),
                    glosa_id=glosa_id_var.get(),
                )
            )
            db.commit()
        finally:
            db.close()
    except Exception as e:  # noqa: BLE001
        logger.warning(f"[ANTHROPIC-CALL] no se pudo persistir métrica: {e}")


_CACHE_TTL = 3600
# Lock para evitar races cuando N requests concurrentes tocan la misma clave.
# TTLCache NO es thread-safe por default; con 10 usuarios paralelos escribiendo
# la misma tupla (respuesta, modelo) dos threads pueden corromper el dict.
_CACHE_IA_LOCK = asyncio.Lock()
# Límite máximo de tamaño de respuesta IA persistida en BD (~500KB).
# Protege contra respuestas gigantes que saturen el INSERT o consuman
# tiempo excesivo en networks lentos.
_CACHE_MAX_RESP_LEN = 500_000

_ERRORES_REINTENTABLES = frozenset(
    [
        "429",
        "rate",
        "limit",
        "timeout",
        "stream",
        "idle",
        "timed out",
        "connection",
        "503",
        "502",
        "reset",
        "eof",
    ]
)

# Presupuesto de tokens de salida por familia de modelo Groq (fix #9,
# 12-jun-2026). 3000 bastan para un argumento de 500-700 palabras en
# modelos NO razonadores (llama-3.3 / qwen3 con reasoning default). Los
# openai/gpt-oss-* son RAZONADORES: su chain-of-thought se descuenta del
# MISMO max_tokens, y con 3000 el razonamiento podía consumirlo todo →
# content vacío + finish_reason='length' → fallback a qwen innecesario
# (evidencia: [GROQ-FALLBACK] en prod 12-jun 19:37 UTC, llamada de
# auto-crítica). Mínimo 8000 para gpt-oss; el max() conserva el mayor si
# algún día se sube el presupuesto base por encima de ese piso.
# Ronda 12 (23-jun-2026): subido de 3000 → 5000 tras evidencia de
# truncamiento en casos complejos del DMBUG. Dos dictámenes pegados por
# Yesid terminaron a mitad de oración ("...SE DEBE TENER EN CUENTA QUE"
# y "...LEVANTAMIENTO DE LA GLOSA POR $4.") porque Llama 4 Scout, sin
# ser razonador, agotó los 3000 tokens redactando una defensa multi-norma.
# 5000 cubre los dictámenes largos de glosa-huérfana / multi-cita sin
# inflar costo (Groq es gratis igual). Si llega a 5000 → fallback al
# siguiente modelo via retry-length para no entregar oración cortada.
_GROQ_MAX_TOKENS = 5000
_GROQ_MAX_TOKENS_GPT_OSS = max(_GROQ_MAX_TOKENS, 8000)

# Capability cache del SDK Groq (ronda 5, 16-jun-2026). El SDK instalado
# en producción NO acepta `reasoning_effort` como kwarg (TypeError del
# cliente, ni siquiera llega a la API). La ronda 4 introdujo el retry
# sin el parámetro — pero cada llamada repetía el TypeError porque la
# bandera era LOCAL a la función. Esta variable de proceso recuerda el
# fallo y omite el kwarg desde la primera llamada en adelante. Ahorro:
# ~8s por dictamen (logs Fly 18:01-18:03 UTC).
_GROQ_SDK_SOPORTA_REASONING_EFFORT: bool = True

# Marcas de que el rechazo fue POR EL PARÁMETRO `reasoning_effort`.
# 04-08-2026: la lista ancha (la de abajo) incluye `invalid_request_error`,
# que es el tipo que Groq devuelve TAMBIÉN cuando la clave está mal o el
# contexto es muy largo. Con eso, una sola llamada con la clave vencida
# apagaba el razonador de gpt-oss para TODO el proceso —hasta el próximo
# reinicio— aunque el parámetro nunca hubiera sido el problema. El reintento
# de esa llamada sigue usando la lista ancha (no cuesta nada); el apagado
# permanente exige que el error NOMBRE al parámetro.
_MARCAS_RECHAZO_DEL_PARAMETRO = (
    "reasoning_effort",
    "reasoning effort",
    "unknown_argument",
    "unknown_parameter",
    "unrecognized",
    "extra inputs are not permitted",
    "unsupported_parameter",
    "unsupported parameter",
)

# Versión del cache de IA (ronda 5, 16-jun-2026). Bumpear cuando cambien
# el system prompt, redes finales (descomillar/contratos/CUPS/EPS/
# fabricaciones), o sanitizadores (CoT leak / placeholders) — invalida
# todos los cachés viejos. El caso 8 de la ronda 3 vino del caché DB con
# etiqueta `groq/qwen/qwen3-32b` aunque los fixes ya estaban desplegados,
# porque la clave SHA256 no incluía señal de versión.
_PROMPT_CACHE_VERSION = "r18-20260626"

FERIADOS_CO = [
    # 2025
    "2025-01-01",
    "2025-01-06",
    "2025-03-24",
    "2025-04-17",
    "2025-04-18",
    "2025-05-01",
    "2025-06-02",
    "2025-06-23",
    "2025-06-30",
    "2025-07-20",
    "2025-08-07",
    "2025-08-18",
    "2025-10-13",
    "2025-11-03",
    "2025-11-17",
    "2025-12-08",
    "2025-12-25",
    # 2026
    "2026-01-01",
    "2026-01-12",
    "2026-03-23",
    "2026-04-02",
    "2026-04-03",
    "2026-05-01",
    "2026-05-18",
    "2026-06-08",
    "2026-06-15",
    "2026-06-29",
    "2026-07-20",
    "2026-08-07",
    "2026-08-17",
    "2026-10-12",
    "2026-11-02",
    "2026-11-16",
    "2026-12-08",
    "2026-12-25",
    # 2027 (Ley 1393/2010 - puentes psicológicos automáticos)
    "2027-01-01",
    "2027-01-11",
    "2027-03-22",
    "2027-04-01",
    "2027-04-02",
    "2027-05-01",
    "2027-05-17",
    "2027-06-07",
    "2027-06-14",
    "2027-06-28",
    "2027-07-20",
    "2027-08-07",
    "2027-08-16",
    "2027-10-11",
    "2027-11-01",
    "2027-11-15",
    "2027-12-08",
    "2027-12-25",
    # 2028 (estimados - verificar publicado)
    "2028-01-01",
    "2028-01-10",
    "2028-03-20",
    "2028-04-13",
    "2028-04-14",
    "2028-05-01",
    "2028-05-15",
    "2028-06-05",
    "2028-06-12",
    "2028-06-26",
    "2028-07-20",
    "2028-08-07",
    "2028-08-14",
    "2028-10-09",
    "2028-10-30",
    "2028-11-06",
    "2028-11-13",
    "2028-12-08",
    "2028-12-25",
]

# PLAZO LEGAL: 20 días hábiles para que la EPS formule la glosa (Art. 57 Ley 1438/2011
# operacionalizado por Decreto 4747/2007 + Res. 3047/2008 + criterio institucional HUS).
# Las glosas extemporáneas son improcedentes, abusivas y no deben disminuir el pago a las IPS.
DIAS_HABILES_LIMITE_EXTEMPORANEA = 20

PLANTILLAS_CODIGO = {}


def obtener_plantilla_por_codigo(codigo: str) -> Optional[dict]:
    """Obtiene la plantilla específica para un código de glosa."""
    return PLANTILLAS_CODIGO.get(codigo.upper())


_ABREV_A_NOMBRE = {
    "TA": "TARIFAS",
    "SO": "SOPORTES",
    "AU": "AUTORIZACIÓN",
    "CO": "COBERTURA",
    "CL": "PERTINENCIA CLÍNICA",
    "PE": "PERTINENCIA CLÍNICA",
    "FA": "FACTURACIÓN",
    "IN": "INSUMOS",
    "ME": "MEDICAMENTOS",
}


def _expandir_abreviaturas_tipo(texto: str) -> str:
    """Reemplaza abreviaturas de tipo (TA, SO, AU, CO, CL/PE, FA, IN, ME) por
    sus nombres completos cuando aparecen referidas al concepto de la glosa.

    Solo reemplaza cuando la abreviatura va precedida por palabras como
    'CONCEPTO DE', 'DEFENSA POR', 'POR' — para no alterar los códigos de
    glosa concretos (TA0801, SO0101, etc.).
    """
    if not texto:
        return texto
    for abrev, nombre in _ABREV_A_NOMBRE.items():
        # "CONCEPTO DE TA," "CONCEPTO DE TA." "CONCEPTO DE TA\n"
        texto = re.sub(
            rf"\bCONCEPTO\s+DE\s+{abrev}\b(?!\d)",
            f"CONCEPTO DE {nombre}",
            texto,
        )
        # "DEFENSA POR TA" / "GLOSA POR TA"
        texto = re.sub(
            rf"\bPOR\s+{abrev}\b(?!\d)",
            f"POR {nombre}",
            texto,
        )
        # "TIPO TA," "TIPO TA." al final de frase
        texto = re.sub(
            rf"\bTIPO\s+{abrev}\b(?!\d)",
            f"TIPO {nombre}",
            texto,
        )
    return texto


def _truncar_runaway(texto: str, max_repeticiones: int = 3) -> str:
    """Detecta loops degenerate de la IA (ej. "DEL X DEL X DEL X...") y
    trunca el texto en el punto donde comienza el bucle.

    Heurística: busca cualquier ngrama de 2-5 palabras que se repita más
    de max_repeticiones veces seguidas. Si lo encuentra, corta ahí.
    """
    if not texto or len(texto) < 200:
        return texto
    palabras = texto.split()
    if len(palabras) < 20:
        return texto

    for tam_ngrama in (2, 3, 4, 5):
        i = 0
        while i < len(palabras) - tam_ngrama * (max_repeticiones + 1):
            ngrama = palabras[i : i + tam_ngrama]
            # Contar repeticiones consecutivas
            repes = 1
            j = i + tam_ngrama
            while j + tam_ngrama <= len(palabras) and palabras[j : j + tam_ngrama] == ngrama:
                repes += 1
                j += tam_ngrama
                if repes > max_repeticiones:
                    # ENCONTRAMOS LOOP — truncar en el inicio del bucle
                    truncado = " ".join(palabras[: i + tam_ngrama])
                    # Agregar cierre limpio
                    if not truncado.rstrip().endswith((".", " ")):
                        truncado += "."
                    truncado += (
                        " [TEXTO TRUNCADO POR SISTEMA: LA IA ENTRÓ EN BUCLE — REVISAR Y RE-GENERAR]"
                    )
                    return truncado
            i += 1
    return texto


def _dedup_oraciones_largas(texto: str, min_palabras: int = 15) -> str:
    """Elimina repeticiones textuales largas dentro del dictamen.

    Auditoría 10-jun-2026 P2-6: Groq citó la cláusula primera completa
    (~60 palabras entre «») DOS veces en el mismo párrafo y nada lo
    atrapó — _truncar_runaway solo detecta n-gramas de 2-5 palabras
    repetidos >3 veces consecutivas (loops degenerados), no párrafos
    duplicados a distancia. Dos redes:

      1. Oración repetida textualmente (>= min_palabras) → se descarta
         la repetición.
      2. CITA LARGA repetida (texto entre «» / comillas de >= 12
         palabras): los preámbulos suelen cambiar ("PORQUE..." vs
         "EN VIRTUD DE LO ANTERIOR...") así que la oración no es
         idéntica, pero la cita sí — se descarta la oración que re-cita.

    Solo toca contenido LARGO — las frases rituales cortas legítimas
    ("SE SOLICITA EL LEVANTAMIENTO...") no alcanzan el umbral.
    """
    if not texto or len(texto) < 300:
        return texto
    # Separar por fin de oración conservando el delimitador.
    partes = re.split(r"(?<=[.;])\s+", texto)
    if len(partes) < 3:
        return texto

    def _clave(s: str) -> str:
        s = re.sub(r"\s+", " ", s).strip().upper()
        return re.sub(r"[^\wÁÉÍÓÚÑ ]", "", s)

    pat_cita = re.compile(r"[«\"“]([^«»\"“”]{40,800})[»\"”]")
    vistas_oraciones: set[str] = set()
    vistas_citas: set[str] = set()
    resultado: list[str] = []
    for oracion in partes:
        clave_o = _clave(oracion)
        if len(clave_o.split()) >= min_palabras and clave_o in vistas_oraciones:
            continue  # oración repetida textual — descartar
        citas = [_clave(c) for c in pat_cita.findall(oracion)]
        citas_largas = [c for c in citas if len(c.split()) >= 12]
        if citas_largas and any(c in vistas_citas for c in citas_largas):
            continue  # re-cita la misma cláusula/norma larga — descartar
        if len(clave_o.split()) >= min_palabras:
            vistas_oraciones.add(clave_o)
        vistas_citas.update(citas_largas)
        resultado.append(oracion)
    return " ".join(resultado)


# ── Sanitizer chain-of-thought leakage (16-jun-2026, ronda 3 — bug nuevo) ──
# Evidencia: 7 dictámenes ENTREGADOS con texto del razonamiento interno del
# modelo en el cuerpo del dictamen:
#   "tags. Let me go through each section step by step, making sure all
#    corrections are applied without changing the legal substance."
#   "changes. Let me draft each part step by step, making sure each
#    correction is addressed. ... Alright, let's put it all together.
#    ```xml"
# Causa raíz: qwen3-32b (y a veces gpt-oss) emite razonamiento ANTES o
# EN LUGAR de las tags XML pedidas. Cuando el extractor de <argumento>
# cae al fallback (toma todo res_ia), el razonamiento crudo llega al
# dictamen. NO toca texto en español del dictamen ni citas legítimas —
# los marcadores son frases en inglés que el modelo "habla consigo mismo".
# Marcadores en inglés que el razonador emite "hablándose a sí mismo". El
# dictamen es en español → frases como "Let me", "Let's", "Alright, let's"
# no aparecen legítimamente. Detectamos en los primeros ~120 chars de cada
# línea para no descartar líneas largas con contenido válido al final.
_PAT_COT_MARKERS = re.compile(
    r"""(?ix)
    (?:^|[\s.;:,—\-])
    (?:
        let\s+me\b
       |let'?s\b
       |alright,?\s+let'?s\b
       |alright,?\s+let\s+me\b
       |okay,?\s+let'?s\b
       |okay,?\s+let\s+me\b
       |now,?\s+let'?s\b
       |now,?\s+let\s+me\b
       |i'?ll\s+(?:go|draft|write|put|make|start|review|check|use|need)\b
       |i\s+will\b
       |make\s+sure\b
       |check\s+(?:the|for)\b
       |first,?\s+let\b
    )
    """
)
_PAT_FENCE_MARKDOWN = re.compile(r"```(?:xml|json|python|text|html|markdown)?\s*\n?", re.IGNORECASE)
_PAT_TAG_SUELTO_LINEA = re.compile(
    r"^\s*(?:tags?\.?|</?(?:answer|response)>|<answer>|<response>)\s*$",
    re.MULTILINE | re.IGNORECASE,
)
# "tags." al inicio de línea cuando le sigue contenido (frase completa)
_PAT_TAGS_PREFIJO = re.compile(r"(?im)^\s*tags?\.\s+")


# ── Cuando la IA no cierra la etiqueta, el motor se traga los campos ──────
#
# 17-09-2026, factura HUS0000548808 concepto 3. La ARGUMENTACIÓN JURÍDICA salió
# arrancando así, y la entidad lo iba a leer igual:
#
#     PROCEDIMIENTO QUIRÚRGICO FMQ5120
#     440-DIGSA/DMBUG-2025
#     SOAT PLENO
#     RESOLUCIÓN 2284/2023 | RESOLUCIÓN 1995/1999 | DECRETO 4747/2007
#     DEFENDER_TOTAL
#     $0
#     $ 695.760
#     ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE…
#
# Son los VALORES de los otros campos —servicio, contrato, tarifa, normas,
# recomendación, aceptado, defendido—. El modelo los escribió sin etiqueta, la
# extracción de `<argumento>` no encontró nada y el motor cayó al respaldo:
# tomar la respuesta entera. El escrito sale con la ficha técnica encima.
#
# El argumento SIEMPRE abre igual —«ESE HUS…», lo exige el formato de la casa—,
# así que el corte es por ahí y sólo si lo de arriba son renglones cortos: un
# renglón largo es prosa, y prosa arriba significa que el argumento de verdad
# empieza antes. En ese caso no se toca nada.
# Solo espacio horizontal al comienzo del renglón: con `\s*` la búsqueda
# recorría los renglones vacíos una y otra vez (cuarta revisión del 29-09).
_RE_ARRANQUE_DEL_ARGUMENTO = re.compile(r"(?m)^[ \t]*(?:LA\s+)?(?:ESE|E\.\s?S\.\s?E\.?)\s+HUS\b")
_LARGO_DE_UN_CAMPO_SUELTO = 120

# 29-09-2026 (GL-4679). Lo que es un campo de la ficha y no una frase del
# escrito: el código del servicio, el número del contrato, la tarifa, la lista
# de normas, la recomendación, una cifra sola. Con la etiqueta del argumento
# presente, solo se corta si TODOS los renglones de arriba son de estos: un
# «1. LA DESCRIPCIÓN QUIRÚRGICA DOCUMENTA DOS FIJACIONES» es prueba, y se queda
# (cuarta revisión).
_RE_ES_UN_CAMPO = re.compile(
    r"\b(?:FMO|FMQ|AGMO)\d{3,6}\b|\bCUPS\b|\bCONTRATO\s+N"
    r"|\b\d{2,4}-[A-Z]{3,}(?:/[A-Z]+)?-\d{4}\b|\bSOAT\b|\bUVB\b|\bSMLV\b|\bSMMLV\b"
    r"|\bPLENO\b|\|\s*(?:LEY|RESOLUCI[ÓO]N|DECRETO|CIRCULAR)\b"
    r"|^(?:DEFENDER|ACEPTAR)_[A-Z]+$|^\$\s*[\d.,]+$|^N/A$",
    re.IGNORECASE,
)


# Lo que dice una glosa que discute el precio. «VALOR OBJETADO» no cuenta: la
# caja de conceptos lo escribe en todas.
_RE_DISCUTE_EL_PRECIO = re.compile(
    r"\bPRECIOS?\b|\bVALOR(?:ES)?\b(?!\s+OBJETADO)|\bTARIFA|\bSOBRE\s*-?\s*COSTO|\bCOSTOS?\b"
    r"|\b(?:FACTURA|FRA)\s+DE\s+COMPRA|\bCOTIZACI|\bPORCIENTO\b|\bPOR\s+CIENTO\b|\d\s*%"
    r"|\bLIQUIDA",
    re.IGNORECASE,
)


def _discute_el_precio(texto_glosa: str) -> bool:
    """¿La glosa discute el precio, el valor o sus soportes (factura de compra, lista)?"""
    return bool(_RE_DISCUTE_EL_PRECIO.search(texto_glosa or ""))


def _quitar_los_campos_sueltos(texto: str, solo_si_son_campos: bool = False) -> str:
    """Corta la ficha de campos que quedó encima del argumento.

    Con `solo_si_son_campos` (la IA sí puso la etiqueta del argumento) cada
    renglón de arriba tiene que tener forma de campo de la ficha; si uno no la
    tiene, no se toca nada.
    """
    if not texto:
        return texto
    m = _RE_ARRANQUE_DEL_ARGUMENTO.search(texto)
    if not m or m.start() == 0:
        return texto
    arriba = [ln.strip() for ln in texto[: m.start()].splitlines() if ln.strip()]
    if not arriba:
        return texto
    if any(len(ln) > _LARGO_DE_UN_CAMPO_SUELTO for ln in arriba):
        # Hay prosa antes del arranque: el argumento empieza más arriba y
        # cortar acá se llevaría parte de la defensa.
        return texto
    if solo_si_son_campos and not all(_RE_ES_UN_CAMPO.search(ln) for ln in arriba):
        return texto
    logger.warning(
        f"[CAMPOS-SUELTOS] {len(arriba)} renglón(es) de la ficha técnica retirados "
        "de la argumentación"
        + (
            ": la IA los escribió dentro de la etiqueta del argumento."
            if solo_si_son_campos
            else ": la IA no cerró la etiqueta y el respaldo tomó la respuesta entera."
        )
    )
    return texto[m.start() :].strip()


def _limpiar_chain_of_thought(texto: str) -> str:
    """Sanitiza el output de la IA quitando rastros de chain-of-thought.

    Razonadores como qwen3/gpt-oss a veces emiten razonamiento ANTES o EN
    LUGAR de las tags XML solicitadas. Cuando el extractor de <argumento>
    cae al fallback (toma todo res_ia), el razonamiento crudo llega al
    dictamen entregado. Esta función:
      (a) Elimina fences sueltos ```xml, ```json
      (b) Elimina tokens sueltos "tags.", "</answer>", "<response>"
      (c) Elimina líneas cuyo primer chunk (≤120 chars) contiene un marcador
          de razonamiento en inglés ("Let me", "I'll draft", "Make sure"…).
          Los dictámenes son en español; estos marcadores no aparecen
          legítimamente.

    NO toca texto en español del dictamen ni citas legítimas.
    """
    if not texto:
        return texto
    resultado = _PAT_FENCE_MARKDOWN.sub("", texto)
    # "tags." como prefijo de una frase → quitar solo el prefijo, no la línea
    resultado = _PAT_TAGS_PREFIJO.sub("", resultado)
    # Tokens sueltos en línea propia
    resultado = _PAT_TAG_SUELTO_LINEA.sub("", resultado)
    # Líneas con marcador CoT en los primeros 120 chars → drop completo
    lineas_limpias = []
    n_filtradas = 0
    for linea in resultado.splitlines():
        if _PAT_COT_MARKERS.search(linea[:120]):
            n_filtradas += 1
            continue
        lineas_limpias.append(linea)
    resultado = "\n".join(lineas_limpias)
    resultado = re.sub(r"\n{3,}", "\n\n", resultado).strip()
    if n_filtradas:
        logger.warning(
            f"[COT-LEAK] {n_filtradas} línea(s) de chain-of-thought eliminadas "
            "del output de la IA antes de entrega final (red de la ronda 3)."
        )
    return resultado


# ── Red final: contratos de OTRA EPS en el dictamen (16-jun-2026, ronda 3) ──
# El check_contrato_de_otra_eps del QG ya regenera cuando dispara, pero el
# flujo legacy (QG OFF por default) lo deja pasar. Análoga determinística a
# _descomillar_citas_falsas: cada mención del número de contrato ajeno se
# sustituye por "el contrato vigente entre las partes" antes de entrega.
# ── Red final: nombres de EPS ajenos / inventados (ronda 5, 16-jun-2026) ──
# Evidencia caso 4 (COOSALUD): el dictamen escribió "interpuesta por la
# entidad Auditoría de la EPS SaludCo, respecto del servicio de
# hospitalización facturado por valor de cinco millones de pesos". La EPS
# era COOSALUD pero el modelo fabricó "SaludCo" y CAMBIÓ el valor. El
# bug es doble (EPS + valor) — esta red ataca SOLO el primero porque el
# segundo es un agregado del valor objetado por concepto. Conservadora:
# si el dictamen menciona una EPS conocida ≠ la del input, la sustituye
# por la EPS del input. Si menciona algo que parece nombre de EPS pero
# NO está en el catálogo, lo neutraliza a "LA ENTIDAD PAGADORA".
_PAT_NOMBRE_EPS_GENERICA = re.compile(
    # "EPS X", "la EPS XYZ", "entidad ABC EPS" — capturamos solo el sintagma
    # COMPLETO, no fragmentos sueltos. Conservador: exige conector EPS.
    r"\b(?:LA\s+)?EPS\s+([A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑa-záéíóúñ0-9.\- ]{2,30}?)(?=[,.\s]|\bEPS\b|$)",
    re.IGNORECASE,
)
_EPS_KNOWN_TOKENS = {
    "NUEVA",
    "FAMISANAR",
    "COOSALUD",
    "SANITAS",
    "COMPENSAR",
    "MUTUAL SER",
    "MUTUALSER",
    "SALUD TOTAL",
    "SALUDTOTAL",
    "SURA",
    "ECOOPSOS",
    "ECOOPSALUD",
    "EMSSANAR",
    "ASMET SALUD",
    "ASMETSALUD",
    "DMBUG",
    "DISPENSARIO",
    "FOMAG",
    "MAGISTERIO",
    "ARL",
    "SOAT",
}

# Ronda 10 (17-jun-2026) — palabras del DICCIONARIO en español que NO son
# nombre de EPS aunque sigan a "EPS" en una frase. Evidencia producción
# 17-jun (FAMISANAR HUS0000506597): la IA escribió "LAS EPS RECONOCER LOS
# SERVICIOS" — el regex matcheó "EPS RECONOCER", trató "RECONOCER" como
# nombre inventado y lo reemplazó por "LA ENTIDAD PAGADORA", dejando la
# sintaxis rota "LAS la entidad pagadora RECONOCER". Stop-list excluye
# verbos/adverbios comunes que la IA puede dejar pegados a "EPS" tras
# elidir el sujeto plural.
_EPS_PALABRAS_NO_NOMBRE: frozenset[str] = frozenset(
    {
        # Verbos en infinitivo / conjugados
        "RECONOCER",
        "RECONOCERA",
        "RECONOCERÁ",
        "RECONOCERAN",
        "RECONOCERÁN",
        "RECONOZCAN",
        "RECONOZCA",
        "PAGAR",
        "PAGARA",
        "PAGARÁ",
        "PAGARAN",
        "PAGARÁN",
        "ESTABLECE",
        "ESTABLECEN",
        "ESTABLECEN",
        "ESTABLECER",
        "ESTABLECIO",
        "ESTABLECIÓ",
        "ESTABLECIDA",
        "ESTABLECIDAS",
        "ESTABLECIDO",
        "ESTABLECIDOS",
        "DEBE",
        "DEBEN",
        "DEBERA",
        "DEBERÁ",
        "DEBERAN",
        "DEBERÁN",
        "DEBERIA",
        "DEBERÍA",
        "DEBIERA",
        "DEBIERAN",
        "APLICA",
        "APLICAN",
        "APLICAR",
        "APLICARA",
        "APLICARÁ",
        "APLICARAN",
        "APLICANDO",
        "APLICÓ",
        "APLICO",
        "PRETENDE",
        "PRETENDEN",
        "PRETENDIO",
        "PRETENDIÓ",
        "ARGUMENTA",
        "ARGUMENTAN",
        "ARGUMENTÓ",
        "ARGUMENTO",
        "OBJETA",
        "OBJETAN",
        "OBJETÓ",
        "OBJETO",
        "NIEGA",
        "NIEGAN",
        "NEGÓ",
        "NEGO",
        "AFIRMA",
        "AFIRMAN",
        "AFIRMÓ",
        "AFIRMO",
        "ALEGA",
        "ALEGAN",
        "ALEGÓ",
        "ALEGO",
        "SOSTIENE",
        "SOSTIENEN",
        "SOSTUVO",
        "INCURRE",
        "INCURREN",
        "INCURRIÓ",
        "INCURRIO",
        "TIENE",
        "TIENEN",
        "TUVO",
        "VULNERA",
        "VULNERAN",
        "OMITE",
        "OMITEN",
        "DESCONOCE",
        "DESCONOCEN",
        # Adjetivos / participios / adverbios sueltos
        "VIGENTE",
        "VIGENTES",
        "RESPONSABLE",
        "RESPONSABLES",
        "LEGALMENTE",
        "UNILATERALMENTE",
        "EXPRESAMENTE",
        "OBLIGADAS",
        "OBLIGADA",
        "OBLIGADOS",
        "OBLIGADO",
        # Conectores y demás
        "PERO",
        "MAS",
        "AUN",
        "AÚN",
        "SIN",
        "PARA",
        "POR",
        "CON",
        "DE",
        "QUE",
        "QUIEN",
        "QUIENES",
        "CUYO",
        "CUYA",
        "CUYOS",
        "CUYAS",
        # Pronombres
        "ELLA",
        "ELLAS",
        "ELLOS",
        "TODAS",
        "TODOS",
        "AMBAS",
        "AMBOS",
        # Conceptos del dominio que no son EPS
        "CONTRIBUTIVO",
        "SUBSIDIADO",
        "PARTICULAR",
    }
)


# ── El número de contrato inventado de cero (OT-027) ──
# La red de contratos ajenos solo caza los números CONOCIDOS que pertenecen
# a otra entidad. Un número que no existe en ninguna parte —ni en el
# catálogo, ni en las cláusulas cargadas, ni en el texto de la glosa— pasaba
# derecho hasta el documento radicado.
#
# Es el mismo riesgo que la cláusula inventada, y peor: la entidad busca ese
# contrato en su sistema, no lo encuentra, y todo el dictamen queda bajo
# sospecha sin haber discutido el fondo.
#
# Se ancla en la palabra CONTRATO o ACTA para no tocar CUPS con sufijo,
# radicados, fechas ni citas de normas ("T-760/2008", "Res. 2284/2023").
_PAT_CONTRATO_NOMBRADO = re.compile(
    r"\b(CONTRATOS?|ACTAS?)\b[\s:]*(?:N[ÚU]MEROS?\.?|NO\.?|N[°º]\.?)?\s*"
    r"([A-Z0-9]+(?:[-/][A-Z0-9]+){1,})",
    re.IGNORECASE,
)


def _neutralizar_contratos_inventados(texto: str, eps: str = "", texto_glosa: str = "") -> str:
    """Sustituye el número de contrato que no existe en ninguna fuente.

    Se conserva cuando está en el catálogo (de quien sea: si es de otra
    entidad, esa es tarea de _neutralizar_contratos_ajenos, que corre
    antes), cuando lo citó la propia entidad en su glosa, o cuando aparece
    en el contrato registrado de ese pagador.
    """
    if not texto:
        return texto
    up = texto.upper()
    if "CONTRATO" not in up and "ACTA" not in up:
        return texto

    conocidos: set = set()
    try:
        from app.services.glosa_ia_prompts import catalogo_contratos_eps

        conocidos = {k.upper() for k in (catalogo_contratos_eps() or {})}
    except Exception:
        return texto  # sin catálogo no se decide nada: se deja como está
    if not conocidos:
        return texto

    fuentes = (texto_glosa or "").upper()
    try:
        from app.database import SessionLocal
        from app.models.db import ClausulaContrato, ContratoRecord

        db = SessionLocal()
        try:
            rec = db.query(ContratoRecord).filter(ContratoRecord.eps == (eps or "").upper()).first()
            if rec:
                fuentes += (
                    " "
                    + " ".join(
                        str(getattr(rec, c, "") or "") for c in ("detalles", "numero_contrato")
                    ).upper()
                )
            q = db.query(ClausulaContrato.texto_literal)
            if eps:
                # Con el mismo nombre de entidad que el prompt y el revisor de
                # citas (07-10-2026).
                from app.services.citation_verifier import eps_de_las_clausulas

                _guardadas = [r[0] for r in db.query(ClausulaContrato.eps).distinct().all()]
                q = q.filter(ClausulaContrato.eps == eps_de_las_clausulas(eps, _guardadas))
            fuentes += " " + " ".join(str(x or "") for (x,) in q.all()).upper()
        finally:
            db.close()
    except Exception:
        pass

    inventados: list[str] = []

    def _sub(m: "re.Match[str]") -> str:
        tok = m.group(2).upper().rstrip(".,;:")
        # Conocido, o citado por la entidad, o del contrato registrado.
        if any(tok in k or k in tok for k in conocidos) or tok in fuentes:
            return m.group(0)
        # 30-09-2026 (revisión de la batería): un contrato de la malla, aunque
        # esté vencido, es real. El 02-01-06-00077-2017 de NUEVA EPS salía como
        # inventado en la premisa del 16-09.
        try:
            from app.services.malla_contractual import titular_del_contrato

            if titular_del_contrato(tok):
                return m.group(0)
        except Exception:  # noqa: BLE001
            pass
        # Un número de contrato real siempre trae dígitos.
        if not any(c.isdigit() for c in tok):
            return m.group(0)
        inventados.append(tok)
        # Sin repetir el artículo: «EXISTE EL CONTRATO X» salía «EXISTE EL EL…»,
        # y «CONFORME AL CONTRATO X», «CONFORME AL EL…».
        if re.search(
            r"\b(?:EL|AL|DEL|ESTE|ESE|DICHO|SU|UN)\s+$",
            m.string[max(0, m.start() - 7) : m.start()],
            re.IGNORECASE,
        ):
            return "CONTRATO VIGENTE ENTRE LAS PARTES"
        return "EL CONTRATO VIGENTE ENTRE LAS PARTES"

    resultado = _PAT_CONTRATO_NOMBRADO.sub(_sub, texto)
    if not inventados:
        return texto
    logger.warning(
        f"[CONTRATO-INVENTADO] {len(inventados)} número(s) de contrato que no "
        f"existen en ninguna fuente retirados del dictamen (eps={eps}, "
        f"tokens={inventados[:3]})."
    )
    return resultado


# ── La tarifa pactada inventada (OT-026) ──
# El dictamen imprime un campo «Tarifa pactada» que sale del modelo, y a
# diferencia del servicio y del contrato nadie lo cruzaba contra nada. Es
# justo el dato que la entidad verifica primero: le basta abrir el contrato
# para desmentirlo, y de paso desacredita todo lo demás.
#
# Una tarifa legítima puede venir de tres sitios: el catálogo de contratos
# (que es lo que el prompt le entrega al modelo), las cláusulas cargadas de
# esa entidad, o el texto de la glosa. Sin ninguno de los tres, se deja el
# texto neutro que ya trae el sistema en vez de afirmar un porcentaje.
_PAT_PORCENTAJE_TARIFA = re.compile(r"[+-]?\s*\d{1,2}(?:[.,]\d{1,2})?\s*%")
_TARIFAS_NEUTRAS = (
    "SIN TARIFA",
    "NO APLICA",
    "TARIFA PACTADA EN EL CONTRATO",
    "LA PACTADA",
    "SEGUN CONTRATO",
    "SEGÚN CONTRATO",
)


def _tarifa_con_respaldo(
    tarifa: str,
    eps: str = "",
    texto_glosa: str = "",
    detalles_contrato: str = "",
) -> str:
    """Devuelve la tarifa si algo la respalda; "" si el motor la inventó.

    Solo se exige respaldo cuando la tarifa afirma un PORCENTAJE — que es
    lo verificable y lo que la entidad revisa. Un texto genérico ("la
    pactada en el contrato") no afirma nada y pasa.
    """
    t = (tarifa or "").strip()
    if not t:
        return ""
    m = _PAT_PORCENTAJE_TARIFA.search(t)
    if not m:
        return t  # no afirma un porcentaje: nada que verificar
    up = t.upper()
    # 09-09-2026 — CONDICIÓN IMPOSIBLE, RETIRADA. Decía `... and not m`, y
    # tres renglones arriba hay un `if not m: return t`: si se llega hasta
    # acá, `m` SIEMPRE tiene valor. O sea que la guarda de las tarifas
    # neutras nunca se aplicaba. Se deja el chequeo que sí importa.
    if any(n in up for n in _TARIFAS_NEUTRAS):
        return t

    def _porcentajes(s: str) -> set:
        """Solo los números que de verdad son un porcentaje de tarifa.

        Tomar cualquier número del texto no sirve: el catálogo trae
        "GID-ARL-0090 — ARL + VIDA AP (2024)" y de ahí salían 00, 90, 20 y
        24, así que un "-20%" inventado pasaba como respaldado.
        """
        crudos = re.findall(r"(\d{1,2}(?:[.,]\d{1,2})?)\s*%", s or "")
        crudos += re.findall(r"MENOS\s+(?:EL\s+)?(\d{1,2}(?:[.,]\d{1,2})?)", s or "", re.IGNORECASE)
        return {x.replace(",", ".").rstrip("0").rstrip(".") for x in crudos}

    pedidos = _porcentajes(m.group(0) + "%")
    fuentes = f"{detalles_contrato or ''} {texto_glosa or ''}"
    if not (detalles_contrato or "").strip():
        try:
            from app.services.glosa_ia_prompts import CONTRATOS_HUS

            clave = (eps or "").upper().strip()
            for k, v in (CONTRATOS_HUS or {}).items():
                if k.upper() in clave or clave in k.upper():
                    fuentes += " " + str(v)
        except Exception:
            pass
    try:
        from app.database import SessionLocal
        from app.models.db import ClausulaContrato

        db = SessionLocal()
        try:
            q = db.query(ClausulaContrato.texto_literal)
            if eps:
                # Con el mismo nombre de entidad que el prompt y el revisor de
                # citas (07-10-2026).
                from app.services.citation_verifier import eps_de_las_clausulas

                _guardadas = [r[0] for r in db.query(ClausulaContrato.eps).distinct().all()]
                q = q.filter(ClausulaContrato.eps == eps_de_las_clausulas(eps, _guardadas))
            fuentes += " " + " ".join(str(x or "") for (x,) in q.all())
        finally:
            db.close()
    except Exception:
        pass

    if pedidos & _porcentajes(fuentes):
        return t
    logger.warning(
        f"[TARIFA-INVENTADA] «{t[:60]}» afirma un porcentaje que no está en el "
        f"contrato, ni en sus cláusulas, ni en la glosa (eps={eps}) — se deja "
        "el texto neutro."
    )
    return ""


# 07-10-2026 (batería nueva del 06-10 y cuatro papeles reales de la
# HUS0000549506, del 05-10). La palabra que va después de «EPS» no es un nombre
# cuando la sigue un artículo o una preposición: es el verbo. La red cambiaba
# «SI LA OBJECIÓN DE FAMISANAR EPS INVOCA UNA EXCLUSIÓN» por «…FAMISANAR LA
# ENTIDAD PAGADORA UNA EXCLUSIÓN», y la red de los residuos dejaba «SI LA
# OBJECIÓN DE FAMISANAR UNA EXCLUSIÓN»; «LA EPS CARECE DE AUTORIDAD» salía «LA
# ENTIDAD PAGADORA DE AUTORIDAD», y «APLICADA POR LA EPS <verbo> EL DEBER DE
# BUENA FE», «APLICADA POR LA ENTIDAD PAGADORA EL DEBER…». La lista de verbos de
# `_EPS_PALABRAS_NO_NOMBRE` nunca va a estar completa —el español tiene miles—;
# los artículos y las preposiciones son pocos y no cambian. Tampoco es nombre
# lo que va en «QUE LA EPS X»: ahí X es el verbo de la subordinada («LA
# EXCLUSIÓN QUE LA EPS INVOCA»).
_RE_SIGUE_UN_COMPLEMENTO = re.compile(
    r"[ \t]+(?:EL|LA|LOS|LAS|LO|UN|UNA|UNOS|UNAS|DE|DEL|AL|A|EN|CON|POR|PARA|SIN|SOBRE"
    r"|ANTE|HASTA|DESDE|ENTRE|SEG[ÚU]N|QUE|SU|SUS|DICH[OA]S?|EST[EA]S?|ES[EA]S?"
    r"|TOD[OA]S?|CUALQUIER)\b",
    re.IGNORECASE,
)
_RE_ANTES_VA_UNA_SUBORDINADA = re.compile(r"\bQUE\s+$", re.IGNORECASE)


def _neutralizar_eps_inventada(texto: str, eps: str) -> str:
    """Sustituye nombres de EPS distintos al del input por "LA ENTIDAD PAGADORA".

    Caso 4 evidencia: con EPS=COOSALUD el dictamen inventó "EPS SaludCo".
    Estrategia:
      • Detecta menciones "EPS <NOMBRE>" en el dictamen.
      • Si <NOMBRE> NO coincide con la EPS del input ni con ninguna EPS
        conocida del catálogo, lo neutraliza a "LA ENTIDAD PAGADORA".
      • Si <NOMBRE> ES una EPS conocida distinta de la del input → también
        neutraliza (caso de mezcla de EPS reales).
      • Si la EPS del input es "OTRA / SIN DEFINIR", no hace nada (no hay
        referencia para validar).
    """
    if not texto:
        return texto
    eps_up = (eps or "").upper().strip()
    if not eps_up or eps_up in {"OTRA", "OTRA / SIN DEFINIR", "SIN DEFINIR"}:
        return texto
    # Token raíz de la EPS del input (primera palabra significativa).
    raiz_input = eps_up.split()[0].strip(".,")

    n_sub = 0

    def _sub(m: "re.Match[str]") -> str:
        nonlocal n_sub
        nombre = (m.group(1) or "").strip(" .,;:").upper()
        if not nombre:
            return m.group(0)
        # Token raíz de la EPS mencionada.
        raiz_mencion = nombre.split()[0].strip(".,") if nombre.split() else ""
        if not raiz_mencion:
            return m.group(0)
        # Ronda 10 — el "nombre" es realmente una palabra común del español
        # (verbo, adverbio, conector) que la IA dejó pegada a "EPS" al
        # elidir el sujeto. Ejemplo prod 17-jun: "LAS EPS RECONOCER LOS
        # SERVICIOS" → no sustituir, dejar el texto como está.
        if raiz_mencion in _EPS_PALABRAS_NO_NOMBRE:
            return m.group(0)
        # Coincide con la EPS del input → respetar.
        if raiz_mencion == raiz_input or raiz_input in nombre or raiz_mencion in eps_up:
            return m.group(0)

        # Es una EPS conocida del catálogo, pero DISTINTA de la del input →
        # contraindicación.
        es_conocida_otra = raiz_mencion in _EPS_KNOWN_TOKENS
        # 07-10-2026 (revisión adversarial): el nombre de la EPS va ANTES de
        # «EPS» —«COMPENSAR EPS VIGENCIA 2025», de la cláusula de la base—; lo
        # que sigue no es un nombre. Se cambiaba por «COMPENSAR LA ENTIDAD
        # PAGADORA 2025», dentro de la cita del contrato. Si lo que sigue es
        # otra EPS conocida («SALUD EPS SANITAS»), esa sí se quita.
        if not es_conocida_otra and re.search(
            rf"\b{re.escape(raiz_input)}\s*$", m.string[max(0, m.start() - 60) : m.start()], re.I
        ):
            return m.group(0)
        # 07-10-2026: una palabra que no es una EPS conocida y va seguida de un
        # artículo o una preposición, o en una subordinada, es el verbo (ver
        # `_RE_SIGUE_UN_COMPLEMENTO`). Se deja como está.
        if not es_conocida_otra and (
            _RE_SIGUE_UN_COMPLEMENTO.match(m.string, m.end())
            or _RE_ANTES_VA_UNA_SUBORDINADA.search(m.string[max(0, m.start() - 12) : m.start()])
        ):
            return m.group(0)
        # Si no es conocida y no coincide → es probablemente inventada
        # (e.g. "SaludCo"). Si es conocida pero ≠ input → contrato cruzado.
        if not es_conocida_otra and len(raiz_mencion) >= 3:
            n_sub += 1
            return "LA ENTIDAD PAGADORA"
        if es_conocida_otra:
            n_sub += 1
            return "LA ENTIDAD PAGADORA"
        return m.group(0)

    resultado = _PAT_NOMBRE_EPS_GENERICA.sub(_sub, texto)
    if n_sub:
        logger.warning(
            f"[EPS-INVENTADA] {n_sub} mención(es) de EPS distinta del input "
            f"(eps_input={eps_up}) neutralizadas en el dictamen final."
        )
    return resultado


# ── Red final: frases absurdas sin valor legal (ronda 6, 16-jun-2026 — fix J) ──
# Evidencia caso 10 PPL: "Conforme a la cláusula preventiva del contrato,
# numeral 12, CUALQUIER INTENTO DE REBATIR ESTA SOLICITUD SERÁ CONSIDERADO
# IMPROCEDENTE." Y caso 12 Compensar: "Esta respuesta es definitiva y NO
# ADMITE REBATIMIENTO ALGUNO." Son frases arrogantes que la IA inventa
# para "cerrar" el dictamen — pero NO tienen valor legal (la EPS siempre
# puede ratificar). Las eliminamos antes de entregar.
# Las palabras que la IA pega antes de «LA CLÁUSULA ANTI-REBATIMIENTO», al pie
# de la letra (25-09-2026, GL-4643): se van con ella.
_ANTES_DE_LA_CLAUSULA_ANTI = (
    r"(?:(?:(?:ESTA|LA\s+PRESENTE)\s+RESPUESTA\s+SE\s+EMITE\s+)?BAJO\s+LA\s+|"
    r"(?:SEG[ÚU]N|CONFORME\s+A|DE\s+ACUERDO\s+CON|EN\s+VIRTUD\s+DE|AL\s+AMPARO\s+DE|"
    r"CON\s+FUNDAMENTO\s+EN)\s+LA\s+|LA\s+)?"
)
# Lo que va después de la cláusula, hasta el fin de su oración (3.ª revisión
# corta, 25-09-2026):
#   - el punto de «ART. 12», «NO. 440» o «$85.000» no cierra la oración (el
#     mismo criterio de `_RESTO_DE_LA_ORACION`); antes quedaba «12 DEL
#     CONTRATO, PROHIBIENDO…» suelto en el papel;
#   - nunca se cruza la petición («SOLICITA», «PEDIMOS», «LEVANTAMIENTO»; no
#     «SOLICITUD», que es común en las glosas AU), ni la coma detrás de la
#     cual sigue la petición o lo que se pide («…, SE SOLICITA», «…, Y EL PAGO
#     DE $85.000»): con la cláusula al comienzo de la oración de la petición,
#     el papel se quedaba sin petición.
_PIDE_ALGO_EN_LA_ORACION = (
    r"(?:\bSE\s+SOLICITA|\bSOLICIT(?:A|AMOS|AN|O)\b|\bPEDIMOS\b|\bSE\s+PIDE\b|"
    r"\bLEVANTAMIENTO\b)"
)
_COLA_DE_LA_CLAUSULA_ANTI = (
    r"(?:(?!" + _PIDE_ALGO_EN_LA_ORACION + r")"
    r"(?!,[^.\n]*(?:" + _PIDE_ALGO_EN_LA_ORACION + r"|\bPAGO\b|\bRECONOCIMIENTO\b))"
    r"(?:[^.\n<>]|\.(?=[ \t]*\d)|\.(?=[^\W\d_]))){0,180}"
)

_PATRONES_FRASES_ABSURDAS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"[\"“‘'«»]?[^\"“”‘’'«»\n\.]{0,40}(?:NO\s+ADMITE\s+REBATIMIENTO|"
        r"NO\s+ADMITE\s+CONTROVERSIA|"
        r"NO\s+SE\s+ADMITE\s+(?:NINGUNA\s+)?(?:CONTROVERSIA|REBATIMIENTO|RECURSO|IMPUGNACI[ÓO]N))"
        r"[^\"“”‘’'«»\n\.]{0,40}[\"“”‘’'«»]?[\.\s]*",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:CUALQUIER\s+INTENTO\s+DE\s+REBATIR|"
        r"TODO\s+INTENTO\s+DE\s+REBATIR|"
        r"CUALQUIER\s+OBJECI[ÓO]N\s+ADICIONAL|"
        r"CUALQUIER\s+INTENTO\s+DE\s+IMPUGN(?:ACI[ÓO]N|AR))"
        r"[^\.\n]{0,80}(?:IMPROCEDENTE|INADMISIBLE|RECHAZADA?)[\.\s]*",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:ESTA\s+RESPUESTA|EL\s+PRESENTE\s+DICTAMEN|EL\s+PRESENTE\s+ESCRITO)"
        r"\s+(?:ES\s+|SER[ÁA]\s+)?(?:DEFINITIV[OA]|INAPELABLE|FINAL)"
        r"(?:\s+(?:E\s+)?INAPELABLE|\s+Y\s+(?:NO\s+ADMITE|VINCULANTE)|"
        r"\s+Y\s+NO\s+SUSCEPTIBLE\s+DE)?"
        r"[^\.\n]{0,80}[\.\s]*",
        re.IGNORECASE,
    ),
    # Ronda 7 (16-jun-2026 — fix N): "no susceptible de nueva impugnación"
    # (caso 9 FOMAG ronda 6 — cláusula "ANTI-REBATIMIENTO" inventada).
    re.compile(
        r"(?:[^\"“”‘’'«»\n\.]{0,60}"
        r"NO\s+SUSCEPTIBLE\s+DE\s+(?:NUEVA\s+|MAYOR\s+|ULTERIOR\s+)?(?:IMPUGNACI[ÓO]N|OBJECI[ÓO]N|"
        r"REVISI[ÓO]N|RECURSO|CONTROVERSIA)"
        r"[^\.\n]{0,80})[\.\s]*",
        re.IGNORECASE,
    ),
    # "CLÁUSULA X — ANTI-REBATIMIENTO" inventada
    re.compile(
        r"CL[ÁA]USULA\s+\d{1,3}\s*[-—–]\s*ANTI[-‐\s]?REBATIMIENTO[^\.\n]{0,160}[\.\s]*",
        re.IGNORECASE,
    ),
    # 25-08-2026 (3.ª auditoría, GL-131). El patrón de arriba exigía número y
    # guion («CLÁUSULA 7 — ANTI-REBATIMIENTO»). El dictamen escribió «LA
    # CLÁUSULA ANTIREBATIMIENTO DEL CONTRATO ESTABLECE QUE CUALQUIER
    # IMPUGNACIÓN SIN FUNDAMENTO SERÁ IMPROCEDENTE» — sin número, sin guion y
    # todo junto. Y en el mismo dictamen la ficha decía «SIN CONTRATO
    # PACTADO»: se invocaba una cláusula de un contrato que no existe.
    #
    #
    # 25-09-2026 (GL-4643): «ESTA RESPUESTA SE EMITE BAJO LA CLÁUSULA
    # ANTI-REBATIMIENTO ESTABLECIDA EN EL ARTÍCULO 12 DEL CONTRATO, PROHIBIENDO
    # CUALQUIER INTENTO DE REABRIR LA PRESENTE DECISIÓN.» Empezar en «LA
    # CLÁUSULA» dejaba colgando «ESTA RESPUESTA SE EMITE BAJO». Y a mitad de
    # oración el patrón se comía el punto y pegaba dos oraciones («…LA
    # NORMATIVA VIGENTE Y ESTAS NORMAS RESPALDAN…», papel real de FAMISANAR).
    # Ahora va en dos formas, con las palabras pegadas antes de «LA CLÁUSULA»
    # escritas al pie de la letra (la revisión corta tumbó dos intentos de
    # quitar la oración entera: partían «$85.000» o se llevaban la petición):
    #   - al comienzo de la oración, se va hasta su punto;
    #   - a mitad de oración, se va desde la coma o la «Y» que la une, y el
    #     punto se queda.
    # También con la grafía de la RAE, «ANTIRREBATIMIENTO».
    #   (3.ª revisión: el comienzo de un trozo que empieza con espacio —lo que
    #   sigue a la petición— también es comienzo de oración, o quedaba «..»; y
    #   «;», «:» y «O» también unen, o quedaba «;.».)
    re.compile(
        r"(?:(?<=[.!?]\s)|(?<=[.!?][»\"”]\s)|(?<=>)|(?<=\n)|^[ \t]+)"
        r"(?:(?:ASIMISMO|ADEM[ÁA]S|IGUALMENTE|FINALMENTE|EN\s+TODO\s+CASO)\s*,\s*)?"
        + _ANTES_DE_LA_CLAUSULA_ANTI
        + r"CL[ÁA]USULA\s+ANTI[-‐\s]?R{1,2}EBATIMIENTO"
        + _COLA_DE_LA_CLAUSULA_ANTI
        + r"(?:,[ \t]*(?=[^.\n]*"
        + _PIDE_ALGO_EN_LA_ORACION
        + r")|[\.\s]*)",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:[,;:][ \t]*(?:Y[ \t]*,?[ \t]*)?|[ \t]+[YO][ \t]+)?"
        + _ANTES_DE_LA_CLAUSULA_ANTI
        + r"CL[ÁA]USULA\s+ANTI[-‐\s]?R{1,2}EBATIMIENTO"
        + _COLA_DE_LA_CLAUSULA_ANTI,
        re.IGNORECASE,
    ),
    # (Los dos patrones del «silencio administrativo» del 25-08 salieron de aquí
    # el 25-09-2026: ahora se quita el tramo que lo afirma, en
    # `_sin_las_afirmaciones_del_silencio`.)
    # 25-08-2026 (GL-131): «LA TARIFA SOAT PLENO EXIME DE AUTORIZACIÓN PREVIA».
    # No existe tal regla: la tarifa dice cuánto se paga, no si hacía falta
    # autorizar. Lo que sí exime de autorización previa es la URGENCIA
    # (Art. 168 Ley 100), y eso es otra cosa.
    re.compile(
        r"[^\.\n]{0,70}(?:LA\s+)?TARIFA\s+SOAT[^\.\n]{0,40}EXIME[^\.\n]{0,120}[\.\s]*",
        re.IGNORECASE,
    ),
    # ── 25-08-2026: AMENAZAS AL PAGADOR ──────────────────────────────
    # La regla 8.decies del prompt ya las prohíbe, pero era solo una
    # instrucción: en los dictámenes GL-118 y GL-119 la IA amenazó igual.
    # Una amenaza pone al auditor de la EPS a la defensiva y escala el
    # caso; además el hospital no tiene facultad sancionatoria sobre el
    # pagador, así que la amenaza es hueca y se nota.
    #
    # Lo que NO se toca porque es legítimo y debe seguir saliendo:
    #   · elevar el conflicto a la Superintendencia (Art. 126 Ley 1438),
    #   · el levantamiento por falta de respuesta (Art. 57 Ley 1438),
    #   · negarle a la EPS la facultad sancionatoria sobre el prestador,
    #   · atribuir a la entidad la responsabilidad presupuestal.
    re.compile(
        r"(?:SE\s+)?(?:ADVIERTE|APERCIBE|PREVIENE)\s+(?:QUE\s+|A\s+[^\.\n]{0,40}QUE\s+)?"
        r"[^\.\n]{0,140}?"
        r"(?:RESPONSABILIDAD\s+(?:PENAL|DISCIPLINARIA|FISCAL|INSTITUCIONAL)|"
        r"SANCI[ÓO]N(?:ES)?|MULTAS?|DENUNCIA)"
        r"[^\.\n]{0,90}[\.\s]*",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:SE\s+)?(?:TOMAR[ÁA]N|EMPRENDER[ÁA]N|ADELANTAR[ÁA]N|INICIAR[ÁA]N|"
        r"INSTAURAR[ÁA]N|EJERCER[ÁA]N)\s+(?:LAS\s+|LOS\s+)?"
        r"(?:ACCIONES|MEDIDAS)\s+(?:LEGALES|JUDICIALES|PENALES|SANCIONATORIAS)"
        r"[^\.\n]{0,90}[\.\s]*",
        re.IGNORECASE,
    ),
    re.compile(
        r"[^\.\n]{0,70}(?:GENERAR[ÁA]|ACARREAR[ÁA]|CONLLEVAR[ÁA]|CONSTITUIR[ÁA])\s+"
        r"(?:UNA?\s+)?RESPONSABILIDAD\s+(?:PENAL|DISCIPLINARIA|FISCAL|INSTITUCIONAL)"
        r"[^\.\n]{0,90}[\.\s]*",
        re.IGNORECASE,
    ),
    re.compile(
        r"BAJO\s+APERCIBIMIENTO\s+DE[^\.\n]{0,110}[\.\s]*",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:SE\s+)?COMPULSAR[ÁA]N?\s+COPIAS[^\.\n]{0,110}[\.\s]*",
        re.IGNORECASE,
    ),
    re.compile(
        r"[^\.\n]{0,70}SER[ÁA]\s+OBJETO\s+DE\s+(?:DENUNCIA|INVESTIGACI[ÓO]N)"
        r"\s+(?:PENAL|DISCIPLINARIA|FISCAL)[^\.\n]{0,90}[\.\s]*",
        re.IGNORECASE,
    ),
)


# ── Red final: placeholders del esqueleto del prompt (ronda 9, 17-jun-2026) ──
# Evidencia ronda 8 (casos 14, 16): Llama 4 Scout copia LITERAL el
# esqueleto del system reforzado en lugar de rellenarlo. Apareció en
# dictámenes entregados:
#   "facturado por $X, cuyo código CUPS es YX, prestado al paciente Z"
#   "$ N millones" / "VALOR $X" / "CÓDIGO YX"
# El modelo siguió las instrucciones demasiado al pie de la letra y
# tomó los símbolos del template como literal en vez de sustitución.
# Esta red neutraliza esos sintagmas conservando el sentido de la frase.
_PATRONES_PLACEHOLDERS_TEMPLATE: tuple[tuple[re.Pattern[str], str], ...] = (
    # "$X" / "$Y" / "$Z" / "$N" / "$VALOR" / "$VAL" — variables sueltas del
    # template (con $ pegado a letra única o palabra clave).
    (
        re.compile(r"\$\s*([A-Z]{1,2}|VALOR|VAL|MONTO|NUM|N)\b(?![A-Z0-9])"),
        "EL VALOR OBJETADO CONSIGNADO EN EL EXPEDIENTE",
    ),
    # "código YX" / "código X" / "código Y" — sin dígitos detrás
    (
        re.compile(
            r"\bC[ÓO]DIGO\s+(?:CUPS\s+)?(?:ES\s+)?([XYZ][XYZN]?|N|NN|YX|YN|XN)\b(?![A-Z0-9])",
            re.IGNORECASE,
        ),
        "EL CÓDIGO DE LA GLOSA APLICADA",
    ),
    # "CUPS YX" / "CUPS X" / "CUPS N" — sin dígitos válidos
    (
        re.compile(
            r"\bCUPS\s+(?:ES\s+)?([XYZ][XYZN]?|N|NN|YX|YN|XN)\b(?![A-Z0-9])",
            re.IGNORECASE,
        ),
        "EL PROCEDIMIENTO FACTURADO",
    ),
    # "paciente Z" / "paciente X" / "paciente Y" / "paciente N"
    (
        re.compile(r"\bPACIENTE\s+([XYZN]|NN)\b(?![A-Z0-9])", re.IGNORECASE),
        "EL PACIENTE IDENTIFICADO EN EL EXPEDIENTE",
    ),
    # "facturado por $X" / "facturado por VALOR" / "facturado por X PESOS"
    (
        re.compile(
            r"\bFACTURADO\s+POR\s+(?:UN\s+VALOR\s+DE\s+)?\$?\s*[XYZN](?:\s+PESOS)?\b",
            re.IGNORECASE,
        ),
        "facturado por el valor objetado consignado en el expediente",
    ),
    # "valor de $X" / "monto de $X" — variantes sueltas
    (
        re.compile(
            r"\b(?:VALOR|MONTO)\s+DE\s+\$?\s*[XYZN]\b(?![A-Z0-9])",
            re.IGNORECASE,
        ),
        "valor objetado consignado en el expediente",
    ),
)


# ── Red final ronda 11 (18-jun-2026) — placeholders del prompt ──
# Evidencia (18-jun, FAMISANAR CO0701 TRAMADOL $1.800 y CO0601 CATETER $5.800):
#   "FACTURADO POR $100.000" ← valor real era $1.800 y $5.800
#   "CUPS 1234" ← reales eran 19997313-6 y FMQ0113
#   "GLOSA 12345" ← inventado
#   "RESOLUCIÓN 2641 DE 2024" ← inventada
# Causa raíz: las reglas anti-alucinación del prompt mostraban esos placeholders
# como EJEMPLOS de lo prohibido — la IA los copiaba. Las reglas se reescribieron
# para no enseñarlos (mismo commit). Esta red es la malla de seguridad por si
# alguna variante todavía se cuela.
_PATRONES_ALUCINADOS_PROMPT: tuple[tuple[re.Pattern[str], str], ...] = (
    # "$1.000.000" o "$1000000" o "$100.000" cuando el monto luce a placeholder
    # genérico (cifras muy redondas tipo "$X00.000" o "$X000000"). Solo
    # neutralizamos los muy estandarizados que repite el modelo (no $1.234.567).
    (
        re.compile(r"\$\s*1[\.\,]?000[\.\,]?000\b"),
        "EL VALOR OBJETADO CONSIGNADO EN EL EXPEDIENTE",
    ),
    (
        re.compile(r"\$\s*100[\.\,]000\b(?!\d)"),
        "EL VALOR OBJETADO CONSIGNADO EN EL EXPEDIENTE",
    ),
    # "CUPS 1234" / "CUPS 12345" — números cortos de relleno. Los CUPS reales
    # tienen 5-7 dígitos con sufijo letra o son alfanuméricos (FMQ0113,
    # 19997313-6, 372301H). "1234" puro es siempre falso.
    (
        re.compile(r"\bC[ÓO]DIGO\s+CUPS\s+1234\d?\b", re.IGNORECASE),
        "EL CÓDIGO CUPS DE LA FACTURA",
    ),
    (
        re.compile(r"\bCUPS\s+1234\d?\b(?!-?\d)", re.IGNORECASE),
        "EL CUPS DE LA FACTURA",
    ),
    # "GLOSA 12345" en cualquier contexto (incluido "levantamiento de la glosa 12345")
    (
        re.compile(r"\bLA\s+GLOSA\s+12345\b", re.IGNORECASE),
        "LA GLOSA APLICADA",
    ),
    (
        re.compile(r"\bGLOSA\s+12345\b", re.IGNORECASE),
        "LA GLOSA APLICADA",
    ),
    # LA "RESOLUCION 2641 DE 2024" NO ERA INVENTADA (25-08-2026).
    #
    # Aqui habia dos reglas que la borraban del dictamen y la cambiaban por
    # "LA NORMATIVA VIGENTE DEL MINISTERIO DE SALUD". Se creia inventada porque
    # el prompt la usaba como EJEMPLO de norma prohibida y la IA la copiaba.
    #
    # Al verificarla resulto ser REAL: es la Resolucion 2641 del 23 de
    # diciembre de 2024, la que establecio la CUPS que rigio durante 2025
    # (hoy derogada por la Res. 2706 de 2025 desde el 1 de enero de 2026).
    #
    # O sea que el motor borraba la cita CORRECTA y en su lugar dejaba una
    # frase sin ley, decreto ni articulo — justo la clase de pseudo-norma que
    # la auditoria independiente reprocho. Se retiraron las dos reglas. Si la
    # fecha del servicio no corresponde, quien avisa ahora es el aviso de
    # norma derogada del verificador de citas, que si mira la vigencia.
    # "historia clínica N° 1234567" — número del prompt-ejemplo
    (
        re.compile(
            r"\bhistoria\s+cl[íi]nica\s+N[°º\.]?\s*1234567\b",
            re.IGNORECASE,
        ),
        "LA HISTORIA CLÍNICA INSTITUCIONAL ADJUNTA",
    ),
    # "10 DE ENERO DE 2023" — fecha que la IA inventa cuando no tiene la real.
    # Solo neutralizamos la combinación EXACTA, no todas las fechas con esos números.
    (
        re.compile(
            r"\bREALIZADO\s+EL\s+10\s+DE\s+ENERO\s+DE\s+2023\b",
            re.IGNORECASE,
        ),
        "prestado en la fecha consignada en la factura",
    ),
    (
        re.compile(
            r"\b10\s+DE\s+ENERO\s+DE\s+2023\b",
            re.IGNORECASE,
        ),
        "LA FECHA CONSIGNADA EN EL EXPEDIENTE",
    ),
    # ── Ronda 12 (23-jun-2026): la IA confunde números de NORMA con CUPS ──
    # Evidencia (6 casos consecutivos pegados por Yesid 23-jun):
    #   "CUPS 1885" ← era Resolución 1885 de 2018
    #   "CUPS 1295" ← era Decreto 1295 de 1994
    #   "CUPS 4747" ← era Decreto 4747 de 2007
    #   "CUPS 1011" ← era Decreto 1011 de 2006
    #   "CUPS 1887" ← era año "Ley 153 de 1887"
    #   "CUPS 2284" ← era Resolución 2284 de 2023
    # Los CUPS reales tienen 5-7 dígitos (890101, 882201, 870101) o son
    # alfanuméricos (FMQ2123, 890388H, 19997313-6). Un CUPS puro de 3-4
    # dígitos NO existe en el catálogo CUPS colombiano — siempre es el
    # primer número de norma del texto que el modelo copió por error.
    # Captura también variantes con artículo (EL CUPS, BAJO EL CUPS) y
    # con "código" delante.
    (
        re.compile(
            r"\b(?:BAJO\s+EL\s+|AL\s+|EL\s+)?CUPS\s+(?:N[°º\.]?\s*)?\d{3,4}\b(?![\d\-A-Z])",
            re.IGNORECASE,
        ),
        "EL PROCEDIMIENTO FACTURADO SEGÚN HISTORIA CLÍNICA",
    ),
    (
        re.compile(
            r"\bC[ÓO]DIGO\s+CUPS\s+\d{3,4}\b(?![\d\-A-Z])",
            re.IGNORECASE,
        ),
        "EL CÓDIGO CUPS CONSIGNADO EN LA FACTURA ELECTRÓNICA",
    ),
    # Cola "/A" "/B" sobrante que el regex anterior dejaba — pasaba cuando
    # el modelo escribía "CÓDIGO YX/A" como placeholder de "código alternativo"
    # y el sanitizador consumía "CÓDIGO YX" dejando "/A" suelto al final.
    # Output real: "SOBRE EL código la glosa aplicada/A".
    (
        re.compile(
            r"(el c[óo]digo de la glosa aplicada)\s*/\s*[A-Z]{1,2}\b",
            re.IGNORECASE,
        ),
        r"\1",
    ),
    (
        re.compile(
            r"(el procedimiento facturado)\s*/\s*[A-Z]{1,2}\b",
            re.IGNORECASE,
        ),
        r"\1",
    ),
    # "EL código de la glosa aplicada" — el "EL" mayúscula seguido de minúscula
    # es residuo de "EL CÓDIGO YX" cuando el reemplazo dejó la frase en
    # minúscula. Lo capitalizamos para que el resultado sea coherente.
    (
        re.compile(
            r"\bEL\s+el\s+c[óo]digo\s+de\s+la\s+glosa\s+aplicada\b",
            re.IGNORECASE,
        ),
        "EL CÓDIGO DE LA GLOSA APLICADA",
    ),
    (
        re.compile(
            r"\bSOBRE\s+EL\s+el\s+(c[óo]digo|procedimiento)\b",
            re.IGNORECASE,
        ),
        r"sobre el \1",
    ),
    # "CUPS LA FACTURA" — placeholder literal del template que se filtró
    # sin sustitución (output real: "PROCEDIMIENTO FACTURADO BAJO EL CUPS
    # LA FACTURA"). El "LA FACTURA" viene de `{{NUMERO_FACTURA}}` mal
    # contextualizado en el system prompt.
    (
        re.compile(
            r"\bCUPS\s+LA\s+FACTURA\b",
            re.IGNORECASE,
        ),
        "CUPS consignado en la factura electrónica",
    ),
    # "GLOSA N/A" — default literal que sale cuando codigo_glosa viene
    # vacío. La salida real era "LEVANTAMIENTO LA GLOSA N/A". Sustituimos
    # el "N/A" suelto por "aplicada".
    (
        re.compile(
            r"\bGLOSA\s+N\s*/\s*A\b",
            re.IGNORECASE,
        ),
        "glosa aplicada",
    ),
    (
        re.compile(
            r"\bC[ÓO]DIGO\s+N\s*/\s*A\b",
            re.IGNORECASE,
        ),
        "código de la glosa aplicada",
    ),
    # ── Ronda 14 (25-jun-2026): CUM y restos de INVIMA confundidos con CUPS ──
    # Evidencia: nuevos casos (trasplante, dengue, TEVAR) — la IA escribió:
    #   "CUPS 19953856" (era CUM Tacrolimus 19953856-3)
    #   "CUPS 20002174" (era CUM Norepinefrina 20002174-1)
    #   "CUPS 0021987" (era fragmento del Registro INVIMA 2023DM-0021987)
    # Los CUM colombianos típicamente tienen 7-9 dígitos numéricos + "-X"
    # como dígito verificador. Los registros INVIMA tienen formato
    # "AÑO+DM-XXXXXXX" donde la cola es 6-7 dígitos.
    # Los CUPS REALES tienen 5-7 dígitos pero la IA NUNCA debería tomar el
    # número de un CUM/INVIMA del texto y llamarlo CUPS. Cualquier CUPS de
    # 7+ dígitos puros (sin sufijo letra ni guión) es alucinación.
    (
        re.compile(
            r"\b(?:BAJO\s+EL\s+|AL\s+|EL\s+)?CUPS\s+\d{7,10}\b(?![\d\-A-Z])",
            re.IGNORECASE,
        ),
        "EL PROCEDIMIENTO FACTURADO SEGÚN HISTORIA CLÍNICA",
    ),
    (
        re.compile(
            r"\bC[ÓO]DIGO\s+CUPS\s+\d{7,10}\b(?![\d\-A-Z])",
            re.IGNORECASE,
        ),
        "EL CÓDIGO CUPS CONSIGNADO EN LA FACTURA ELECTRÓNICA",
    ),
    # ── Ronda 15 (Bug A v4): CUM con sufijo "-X" ──
    # En ronda 14 lo dejé fuera por compat con ronda 11 (caso TRAMADOL
    # "CUPS 19997313-6" donde el INPUT lo llamaba CUPS). Pero el caso 1
    # del 25-jun (Cart-T): la IA escribió "CUPS 20235847-2" — ese código
    # es CUM Tisagenlecleucel y el INPUT lo nombra explícitamente como
    # "CUM importado 20235847-2". La IA lo recategorizó como CUPS.
    # Solución: detectar el patrón "CUPS XXXXXXXX-X" cuando los dígitos
    # son ≥7 dígitos (típico CUM). Los CUPS reales colombianos NO usan
    # formato XXXXXXX-X (su sufijo es letra mayúscula como "890388H",
    # no dígito verificador).
    (
        re.compile(
            r"\b(?:BAJO\s+EL\s+|AL\s+|EL\s+)?CUPS\s+\d{7,9}-\d\b",
            re.IGNORECASE,
        ),
        "EL MEDICAMENTO FACTURADO SEGÚN HISTORIA CLÍNICA",
    ),
    # ── Ronda 14: nuevos placeholders y dobles artículos ──
    # Evidencia (trasplante hepático, $487M): la IA escribió:
    #   "LA NUEVA la entidad pagadora LA GLOSA CON TRES CAUSALES"
    # — el "LA ENTIDAD PAGADORA" es residuo de un placeholder mal
    # sustituido entre "LA NUEVA" (EPS) y el resto.
    (
        re.compile(
            r"\b(LA\s+NUEVA\s+EPS|LA\s+NUEVA|NUEVA\s+EPS)\s+la\s+entidad\s+pagadora\b",
            re.IGNORECASE,
        ),
        r"\1",
    ),
    # "el manejo clínico el paciente identificado en el expediente" — falta
    # la preposición "de" entre "clínico" y "el paciente"
    (
        re.compile(
            r"(EL\s+\w+\s+CL[ÍI]NIC[OA]S?)\s+(el\s+paciente|los\s+pacientes)",
            re.IGNORECASE,
        ),
        r"\1 d\2",
    ),
    # "EL [palabra] LA EPS" sin "de" entre [palabra] y "LA EPS"
    # Caso real: "NO REQUIERE LA APROBACIÓN PREVIA LA EPS"
    (
        re.compile(
            r"\bPREVIA\s+LA\s+EPS\b",
            re.IGNORECASE,
        ),
        "previa de la EPS",
    ),
    # "POR la entidad pagadora la entidad pagadora" (duplicado)
    (
        re.compile(
            r"\bla\s+entidad\s+pagadora\s+la\s+entidad\s+pagadora\b",
            re.IGNORECASE,
        ),
        "LA ENTIDAD PAGADORA",
    ),
    # ── Ronda 15 (25-jun-2026): placeholders persistentes ──
    # Casos del 25-jun:
    #   "sobre el código la glosa aplicada/a" (lower después de Bug L)
    #   "el código la glosa aplicada/A" (UPPER)
    # El sanitizer ronda 12 esperaba "el código DE la glosa..." pero la IA
    # escribe "el código LA glosa..." (sin "de"). Extendemos el regex:
    (
        re.compile(
            r"\bel\s+c[óo]digo\s+la\s+glosa\s+aplicada\s*/\s*[a-z]{1,2}\b",
            re.IGNORECASE,
        ),
        "EL CÓDIGO DE LA GLOSA APLICADA",
    ),
    (
        re.compile(
            r"\bsobre\s+el\s+c[óo]digo\s+la\s+glosa\s+aplicada\b",
            re.IGNORECASE,
        ),
        "sobre el código de la glosa aplicada",
    ),
    # "el paciente identificado en el expediente" como CONCATENADO al
    # campo "Servicio objetado" (caso 3 DPP). Ese sintagma neutro debe
    # estar en el cuerpo del argumento, NO al final del nombre del
    # servicio. Si aparece pegado al servicio, lo quitamos.
    (
        re.compile(
            r"\s+el\s+paciente\s+identificado\s+en\s+el\s+expediente"
            r"(?=\s+(?:CUMPLIÓ|fue|presenta|tuvo|requirió|requiere|"
            r"se\s+encontraba|recibió|presenta))",
            re.IGNORECASE,
        ),
        "",
    ),
    # "[servicio objetado: ...] el procedimiento facturado según historia
    # clínica" suelto al final — esa frase es para REEMPLAZAR un CUPS
    # inventado, no para PEGARLA al final del campo de servicio. Si
    # aparece concatenada, la quitamos.
    (
        re.compile(
            r"\.\s*el\s+procedimiento\s+facturado\s+según\s+historia\s+cl[íi]nica\s*$",
            re.IGNORECASE | re.MULTILINE,
        ),
        ".",
    ),
    # ── 15-09-2026 — LAS COMILLAS NO PUEDEN SALTAR UNA ETIQUETA ──
    #
    # Caso real, pantalla del auditor, glosa CO0601 de $1.400 (FAMISANAR).
    # El dictamen salió con esto A LA VISTA, donde iba el bloque verde:
    #
    #   «…LA NORMATIVA VIGENTE APLICABLEbackground:#f0fdf4;border:2px solid
    #     #16a34a;border-radius:8px;padding:12px;margin-top:10px;">»
    #
    # Es código de la pantalla impreso dentro del escrito que se radica ante
    # la EPS. Por qué pasó: estos patrones neutralizan una cita inventada
    # buscando «…ARTÍCULO N: "texto"», y el texto entre comillas se describía
    # como «cualquier cosa que no sea comilla». Cuando la IA ABRE comillas y
    # NO LAS CIERRA —que es lo que hizo—, esa descripción sigue de largo,
    # atraviesa el HTML que arma el motor y cierra en la comilla de
    # `style="`. El reemplazo se traga entonces el `<div style=` y deja el
    # CSS desnudo.
    #
    # El arreglo es la clase de caracteres: una cita legal nunca lleva «<» ni
    # «>», así que excluirlos impide que un reemplazo cruce una etiqueta. No
    # se toca ningún patrón por lo demás.
    #
    # ── Ronda 15 — Bug Q: alucinación de citas textuales ──
    # Casos del 25-jun: la IA inventaba "se cita textualmente la Cláusula
    # 5 del contrato: '...'" o "la Resolución X art. Y dispone: '...'" sin
    # tener acceso al documento real. Estas citas textuales son ALUCINACIÓN
    # pura — la IA construye párrafos entre comillas que parecen referencias
    # legales pero NO existen en el corpus. Neutralizamos sintagmas
    # introductorios típicos que delatan la alucinación.
    (
        re.compile(
            r"\bse\s+cita\s+textualmente\s+la\s+cl[áa]usula\s+\d+\s+del\s+contrato\s*:\s*[\"«][^\"»<>]*[\"»]\.?",
            re.IGNORECASE,
        ),
        "según las cláusulas contractuales vigentes entre las partes",
    ),
    (
        re.compile(
            r"\bla\s+cl[áa]usula\s+\d+\s+del\s+contrato\s+dice\s*:\s*[\"«][^\"»<>]*[\"»]\.?",
            re.IGNORECASE,
        ),
        "según las cláusulas contractuales pactadas",
    ),
    # "la Resolución X art. Y dispone/establece: '...texto inventado...'"
    # Solo neutralizamos cuando el contenido entre comillas es claramente
    # genérico ("los servicios de salud prestados en cumplimiento...") —
    # patrón frecuente que la IA usa como muletilla.
    (
        re.compile(
            r"\bla\s+resoluci[óo]n\s+\d{1,5}\s+de\s+\d{4}\s+"
            r"(?:art\.?\s*\d+\s+)?(?:establece|dispone)\s+en\s+su\s+art[íi]culo\s+\d+\s*:\s*"
            r"[\"«]los\s+servicios[^\"»<>]{0,250}[\"»]\.?",
            re.IGNORECASE,
        ),
        "LA NORMATIVA CONTRACTUAL APLICABLE",
    ),
    # ── Ronda 16 — Bug Q v2: citas inventadas EN MAYÚSCULAS ──
    # Casos 26-jun (Quemado SURA $487M, Norwood NUEVA EPS $678M): la IA
    # escribió cláusulas inventadas en MAYÚSCULAS sostenidas SIN el
    # introductorio "se cita textualmente" — Bug Q v1 las dejaba pasar
    # porque exigía la frase introductoria. Patrón nuevo:
    #   "CLÁUSULA 7 DEL CONTRATO: 'LA EPS RECONOCERÁ...'"
    #   "ARTÍCULO 12 DISPONE: 'EL PRESTADOR...'"
    # Capturamos cualquier estructura "[Cláusula|Artículo] N ... : 'TEXTO'"
    # con texto entre comillas (rectas, curvas o simples) en MAYÚSCULAS.
    (
        re.compile(
            r"\bCL[ÁA]USULA\s+\d+\s+(?:DEL\s+CONTRATO|DEL\s+ACUERDO|PACTADA)\s*:?\s*"
            r"['\"«][^'\"»<>]{20,400}['\"»]\.?",
            re.IGNORECASE,
        ),
        "según las cláusulas contractuales pactadas entre las partes",
    ),
    (
        re.compile(
            r"\bART[ÍI]CULO\s+\d+\s+(?:DEL\s+CONTRATO|DEL\s+ACUERDO)\s+"
            r"(?:DISPONE|ESTABLECE|SE[ÑN]ALA|REZA|INDICA)\s*:?\s*"
            r"['\"«][^'\"»<>]{20,400}['\"»]\.?",
            re.IGNORECASE,
        ),
        "según las cláusulas contractuales pactadas entre las partes",
    ),
    # "Resolución X de Y, Artículo Z: 'TEXTO INVENTADO'" — variante de
    # citas normativas inventadas sin introductoria "se cita textualmente".
    # Genérica: cualquier texto largo entre comillas precedido por
    # "Resolución/Decreto/Ley + artículo + dos puntos".
    (
        re.compile(
            r"\b(?:RESOLUCI[ÓO]N|DECRETO|LEY|RES\.?|DEC\.?)\s+\d{1,5}\s+DE\s+\d{4}"
            r"\s*,?\s*ART[ÍI]CULO\s+\d+\s*:?\s*"
            r"['\"«][^'\"»<>]{30,500}['\"»]\.?",
            re.IGNORECASE,
        ),
        "LA NORMATIVA VIGENTE APLICABLE",
    ),
    # ── Ronda 16 — Bug B v5: "procedimiento facturado [frase neutra]" ──
    # Caso 26-jun (post Bug A v4): cuando A v4 sustituyó "CUPS 20235847-2"
    # por "el medicamento facturado según historia clínica", el dictamen
    # quedaba con concatenaciones tipo:
    #   "el procedimiento facturado el medicamento facturado según historia clínica"
    #   "el código CUPS de la factura el procedimiento facturado según historia clínica"
    # Donde la frase A v4 quedó pegada a la frase B de placeholders sin
    # gramaticalidad. Limpiamos las concatenaciones dobles.
    (
        re.compile(
            r"\bel\s+procedimiento\s+facturado\s+el\s+medicamento\s+facturado\s+seg[úu]n\s+historia\s+cl[íi]nica\b",
            re.IGNORECASE,
        ),
        "EL MEDICAMENTO FACTURADO SEGÚN HISTORIA CLÍNICA",
    ),
    (
        re.compile(
            r"\bel\s+c[óo]digo\s+CUPS\s+de\s+la\s+factura\s+el\s+procedimiento\s+facturado\s+seg[úu]n\s+historia\s+cl[íi]nica\b",
            re.IGNORECASE,
        ),
        "EL PROCEDIMIENTO FACTURADO SEGÚN HISTORIA CLÍNICA",
    ),
    (
        re.compile(
            r"\bel\s+procedimiento\s+facturado\s+seg[úu]n\s+historia\s+cl[íi]nica\s+"
            r"el\s+procedimiento\s+facturado\s+seg[úu]n\s+historia\s+cl[íi]nica\b",
            re.IGNORECASE,
        ),
        "EL PROCEDIMIENTO FACTURADO SEGÚN HISTORIA CLÍNICA",
    ),
    # "el medicamento facturado según historia clínica el medicamento
    # facturado según historia clínica" (duplicado por dobles matches A v4)
    (
        re.compile(
            r"\bel\s+medicamento\s+facturado\s+seg[úu]n\s+historia\s+cl[íi]nica\s+"
            r"el\s+medicamento\s+facturado\s+seg[úu]n\s+historia\s+cl[íi]nica\b",
            re.IGNORECASE,
        ),
        "EL MEDICAMENTO FACTURADO SEGÚN HISTORIA CLÍNICA",
    ),
    # ── Ronda 33 — costuras nuevas del placeholder (dictámenes PPL 22-jul) ──
    # "RESPECTO DEL PROCEDIMIENTO FACTURADO CON EL PROCEDIMIENTO FACTURADO
    # SEGÚN HISTORIA CLÍNICA": el modelo escribió "el procedimiento facturado
    # con CUPS <factura>" y la malla CUPS convirtió el segundo tramo en el
    # placeholder → tartamudeo con conector en el medio. Conservamos el
    # primer tramo (con su mayúscula original, vía backreference).
    (
        re.compile(
            r"\b((?:el|del)\s+procedimiento\s+facturado)\s+"
            r"(?:con|de|del|por)\s+el\s+procedimiento\s+facturado\b",
            re.IGNORECASE,
        ),
        r"\1",
    ),
    # Variante sin conector: "el procedimiento facturado el procedimiento
    # facturado" (la v5 de ronda 16 solo cubría combos con sufijo "según
    # historia clínica" o mezcla procedimiento/medicamento).
    (
        re.compile(
            r"\b((?:el|del)\s+procedimiento\s+facturado)\s+el\s+procedimiento\s+facturado\b",
            re.IGNORECASE,
        ),
        r"\1",
    ),
    # "descripción detallada de los servicios el procedimiento facturado
    # según historia clínica": el placeholder reemplazó un "CUPS NNN" que
    # venía pegado a "los servicios" y la frase quedó descosida. La
    # reparación gramatical mínima es "los servicios facturados".
    (
        re.compile(
            r"\b(los\s+servicios)\s+el\s+procedimiento\s+facturado\b",
            re.IGNORECASE,
        ),
        r"\1 facturados",
    ),
    # "a nombre de el fondo/de el paciente" — contracción rota que la IA
    # produce al ensamblar el adquirente (dictamen PPL 22-jul). Acotado a
    # "de el" + artículo de entidad/persona para no tocar títulos citados.
    (
        re.compile(
            r"\b([dD])e\s+el\s+(fondo|paciente|prestador|contrato|expediente|hospital)\b",
            re.IGNORECASE,
        ),
        r"\1el \2",
    ),
    # ── Ronda 16 — Bug B v6: palabra duplicada consecutiva ──
    # Casos 26-jun: la IA escribió "la glosa aplicada aplicada por SURA",
    # "según según el contrato", "el el código CUPS". Limpiamos cualquier
    # token alfa de ≥4 letras que aparezca duplicado consecutivamente.
    # No tocamos siglas cortas ("EPS EPS", "HUS HUS") porque pueden ser
    # nombre de archivo o tabla. Tampoco tocamos números.
    (
        re.compile(
            r"\b([a-záéíóúñü]{4,})\s+\1\b",
            re.IGNORECASE,
        ),
        r"\1",
    ),
    # ── Ronda 20 — Bug GG: placeholder "procedimiento facturado según
    # historia clínica" EN MEDIO del argumento ──
    # Caso real 30-jun (SALUD TOTAL TMS): "el servicio de hospitalización
    # psiquiátrica con tms, el procedimiento facturado según historia
    # clínica, por valor objetado". El placeholder está concatenado entre
    # texto real y una coma. Bug DD (ronda 19) solo lo limpiaba al FINAL
    # del campo servicio; aquí lo quitamos también cuando aparece en medio
    # del cuerpo del argumento, precedido de coma y seguido de coma.
    (
        re.compile(
            r",\s*(?:el|la)\s+(?:procedimiento|medicamento|servicio)\s+"
            r"facturado\s+seg[úu]n\s+historia\s+cl[íi]nica\s*,",
            re.IGNORECASE,
        ),
        ",",
    ),
    # Variante seguida de "por valor"/"por concepto" sin coma intermedia.
    (
        re.compile(
            r",\s*(?:el|la)\s+(?:procedimiento|medicamento|servicio)\s+"
            r"facturado\s+seg[úu]n\s+historia\s+cl[íi]nica\s+"
            r"(?=por\s+(?:valor|concepto)|respecto)",
            re.IGNORECASE,
        ),
        ", ",
    ),
    # Variante al final de un campo: "..., el procedimiento facturado según
    # historia clínica</div>" o "...clínica" + fin. Caso del campo
    # "Servicio objetado" cuando el dictamen vino del Quality Gate (que no
    # popula servicio_ia → Bug DD de ronda 19 no lo limpió).
    (
        re.compile(
            r",\s*(?:el|la)\s+(?:procedimiento|medicamento|servicio)\s+"
            r"facturado\s+seg[úu]n\s+historia\s+cl[íi]nica\s*(?=<|$)",
            re.IGNORECASE | re.MULTILINE,
        ),
        "",
    ),
    # ── Ronda 20 — Bug HH: "[EPS] la entidad pagadora" duplicado ──
    # Caso real 30-jun: "la sanción del 10% aplicada por salud total la
    # entidad pagadora el servicio". El nombre de la EPS quedó seguido de
    # "LA ENTIDAD PAGADORA" (residuo de placeholder elidido) + un sustantivo
    # sin preposición. Reparamos los dos defectos.
    # Caso específico: "[EPS] la entidad pagadora el/la [sustantivo]" →
    # "[EPS] respecto del/de la [sustantivo]" (repara nombre + preposición).
    (
        re.compile(
            r"\b(SALUD\s+TOTAL|SURA|COMPENSAR|FAMISANAR|SANITAS|COOSALUD|"
            r"NUEVA\s+EPS|ECOOPSOS|EMSSANAR|MUTUAL\s+SER|CAPITAL\s+SALUD|"
            r"MEDIM[ÁA]S|ASMET\s+SALUD)\s+la\s+entidad\s+pagadora\s+"
            r"(?:el|la)\s+(servicio|procedimiento|medicamento|valor|"
            r"tratamiento|insumo)\b",
            re.IGNORECASE,
        ),
        r"\1, respecto del \2",
    ),
    # Caso general: "[EPS] la entidad pagadora" (sin sustantivo después) →
    # "[EPS]" (quita el residuo duplicado).
    (
        re.compile(
            r"\b(SALUD\s+TOTAL|SURA|COMPENSAR|FAMISANAR|SANITAS|COOSALUD|"
            r"NUEVA\s+EPS|ECOOPSOS|EMSSANAR|MUTUAL\s+SER|CAPITAL\s+SALUD|"
            r"MEDIM[ÁA]S|ASMET\s+SALUD)\s+la\s+entidad\s+pagadora\b",
            re.IGNORECASE,
        ),
        r"\1",
    ),
    # ── Verbo elidido: "[entidad] DE facultad sancionatoria" ──
    # Caso real 30-jun (SALUD TOTAL): "la entidad pagadora de facultad
    # sancionatoria sobre el prestador" — la IA elidió el verbo "CARECE".
    # Debe ser "la entidad pagadora CARECE DE facultad sancionatoria".
    (
        re.compile(
            r"\b(la\s+entidad\s+pagadora|la\s+EPS)\s+de\s+facultad\s+"
            r"(sancionatoria|punitiva)\b",
            re.IGNORECASE,
        ),
        r"\1 carece de facultad \2",
    ),
    # ── Cita normativa VACÍA: «.» ────────────────────────────────────────
    # Caso real 18-08-2026 (NUEVA EPS, glosa de tarifa de $12.000, motor
    # groq/gpt-oss-120b). El dictamen decía, textual:
    #
    #   «EN VIRTUD DE ART. 168 LA LEY 100 DE 1993, QUE DISPONE «.», Y …»
    #
    # La IA abrió comillas para citar el artículo y no escribió nada: dejó
    # un punto. Eso es peor que una cita inventada — en un documento que se
    # radica ante la EPS es una cita normativa que dice NADA, y le regala a
    # la entidad el argumento de que el prestador no sustentó su defensa.
    # Se borra la cláusula entera («, QUE DISPONE «.»») y queda la norma
    # citada sin la comilla vacía.
    (
        re.compile(
            r"[,;]?\s*(?:(?:QUE|EL\s+CUAL|LA\s+CUAL)\s+)?"
            r"(?:DISPONE|ESTABLECE|SE[ÑN]ALA|REZA|INDICA|CONSAGRA|REAFIRMA|"
            r"PRECEPT[ÚU]A|ORDENA|PRESCRIBE)\s*:?\s*"
            r"[«\"\u201c\'][\s.,;:·\-\u2013\u2014]*[»\"\u201d\']",
            re.IGNORECASE,
        ),
        "",
    ),
    # Comilla vacía suelta, sin verbo que la introduzca: «» / "" / «  ».
    (
        re.compile(r"[«\u201c][\s.,;:·\-\u2013\u2014]*[»\u201d]"),
        "",
    ),
)


# ── Detector de oración truncada (ronda 12, 23-jun-2026) ────────────────────
# Llama 4 Scout y otros modelos no razonadores saturaban los 3000 tokens en
# dictámenes multi-norma y devolvían content PARCIAL. El usuario vio en
# producción "...SE DEBE TENER EN CUENTA QUE" y "...LEVANTAMIENTO DE LA
# GLOSA POR $4." Este detector identifica esos cortes para que el retry-
# por-length se dispare antes de devolver basura.
_SIGNOS_CIERRE_FINAL = (".", "!", "?", "»", '"', "'", ")", "]", "}")


def _termina_completo(texto: str) -> bool:
    """True si el texto cierra con un signo terminal (no quedó cortado).

    Considera HTML al final (</p>, </div>) y emojis/citas como cierre válido.
    Ignora espacios en blanco al final. Solo dice False cuando claramente
    quedó a mitad de oración (termina en letra, conector o signo monetario
    sin número).
    """
    if not texto:
        return True  # texto vacío se maneja arriba como error
    cola = texto.rstrip()
    if not cola:
        return True
    # HTML cerrado (</p>, </div>, </span>) cuenta como cierre completo
    if cola.endswith(">") and "</" in cola[-30:]:
        return True
    # "$" o "$ N." al final son sospechosos (truncado a la mitad de monto)
    if cola.endswith("$") or re.search(r"\$\s*\d{1,3}\.$", cola):
        return False
    return cola.endswith(_SIGNOS_CIERRE_FINAL)


# ─── BUG J (ronda 13, 24-jun-2026): IA inventa valores no aportados ──────────
# Evidencia real: usuario pegó "MVC EN ECOGRAFIA DOPPLER OBSTETRICA SE
# RECONOCE A TARIFAS SOAT VIGENTE UVB NO HAY CONTRATO NI ACUERDO DE TARIFAS"
# sin pasar valor_objetado (campo 0 vacío). La IA escribió en el dictamen:
# "RESPECTO DEL SERVICIO FACTURADO POR $950.000" — número que NUNCA aparece
# en el input. La IA "estimó" el valor por conocimiento general de tarifas
# de ecografía Doppler. Cifras como esa, $1.500.000, $200.000 son
# alucinaciones puras que la EPS desestima como "no soportado en factura".
#
# La defensa correcta es escribir "el valor objetado consignado en el
# expediente" (sin cifra) cuando el usuario no aportó valor.
#
# Patrón: extrae cualquier $N del dictamen, normaliza dígitos, y compara
# contra el conjunto de cifras "legítimas" (valor del input + cifras
# dentro del texto pegado por el usuario + número de factura/radicado).
# Si los dígitos NO aparecen en ese conjunto → es alucinación, reemplazar.
_RE_MONTO_DICTAMEN = re.compile(
    r"\$\s*([\d\.,]+)(?=\D|$)",
)
_MIN_DIGITOS_MONTO = 4  # ignora cifras chicas ("$10", "$0.00") y porcentajes
_FRASE_VALOR_NEUTRO = "el valor objetado consignado en el expediente"

# «($3.235.050.000)» pisado queda «(el valor objetado consignado en el
# expediente)». Ese paréntesis sobra: se borra entero.
_RE_PARENTESIS_NEUTRALIZADO = re.compile(
    r"\s*[(\[]\s*" + re.escape(_FRASE_VALOR_NEUTRO) + r"\s*[)\]]",
    re.IGNORECASE,
)

# ── Ronda 14 (Bug K): constantes legítimas que el system prompt enseña a la IA ──
# Regresión introducida por el sanitizer Bug J de ronda 13: cuando el dictamen
# escribía "UVB 2026 = $12.110" (constante del manual SOAT incluida
# explícitamente en el prompt), el sanitizer pisaba el $12.110 por la frase
# neutra porque la cifra no estaba en el input del usuario. Solución:
# whitelisteamos las constantes monetarias que el prompt enseña a la IA — son
# valores objetivos del marco normativo, NO estimaciones.
_DIGITOS_CONSTANTES_LEGITIMOS: frozenset[str] = frozenset(
    {
        # UVB (Unidad de Valor Básico SOAT) Manual Tarifario SOAT
        "12110",  # UVB 2026 — Circ. 047/2025 MinSalud
        "11552",  # UVB 2025 — Circ. 026/2024
        "11078",  # UVB 2024
        "10500",  # UVB 2023
        # Salario mínimo mensual legal vigente (referencia tarifaria SMLV)
        "1423500",  # SMLV 2026
        "1300000",  # SMLV 2025
        "1160000",  # SMLV 2024
        # SMDLV (salario mínimo diario)
        "47450",  # 2026
        "43333",  # 2025
        # Auxilio de transporte 2026
        "200000",
    }
)


def _normalizar_digitos(texto: str) -> str:
    """Devuelve solo los dígitos del texto (descartando puntos, comas, $, espacios)."""
    if not texto:
        return ""
    return re.sub(r"\D", "", str(texto))


def _conjunto_digitos_legitimos(
    valor_raw_input: str | None,
    texto_input_usuario: str | None,
    extras: tuple[str, ...] = (),
) -> set[str]:
    """Conjunto de secuencias de dígitos consideradas LEGÍTIMAS para el
    dictamen: las que vienen del input del usuario o de campos auxiliares.

    Incluye normalizaciones tolerantes:
      - 950000, 950.000, 950,000 → todos colapsan a "950000"
      - "1.000.000" / "1000000" / "1'000.000" → "1000000"
    Esto permite que la IA escriba el valor con formato ligeramente
    distinto (puntos de miles vs sin puntos) sin que el sanitizer
    lo marque como alucinación.
    """
    legitimos: set[str] = set()

    def _agregar(s: str) -> None:
        if not s:
            return
        # Solo dígitos consecutivos de 4+ caracteres (umbral coherente con
        # cifras monetarias reales — los CUPS y NITs ya tienen sus propios
        # sanitizers en otros patrones).
        for token in re.findall(r"\d[\d\.,]{3,}\d|\d{4,}", s):
            d = _normalizar_digitos(token)
            if len(d) >= _MIN_DIGITOS_MONTO:
                legitimos.add(d)

    _agregar(valor_raw_input)
    _agregar(texto_input_usuario)
    for x in extras:
        _agregar(x)
    # Ronda 14: constantes del prompt SIEMPRE legítimas (UVB, SMLV, etc.) —
    # nunca deben ser pisadas como "alucinación".
    legitimos |= _DIGITOS_CONSTANTES_LEGITIMOS
    return legitimos


# 07-10-2026 (papel real c22 de la HUS0000549506, la incubadora). La glosa
# decía «SE OBJETA DIFERENCIA DE $ 660300 DE 3 UNIDAD(ES)… VALOR UNITARIO
# FACTURADO POR IPS $ 500,000», y el escrito, «TRES UNIDADES… POR $ 500.000
# CADA UNA, TOTALIZANDO $1.500.000». La cuenta estaba bien, pero el $1.500.000 no
# está escrito en la glosa: la red lo cambió por «el valor objetado consignado
# en el expediente», y el papel quedó diciendo que el total facturado es lo
# objetado ($660.300). Una cifra que sale de las de la glosa con una cuenta
# —las unidades por un valor, la diferencia entre dos valores, o esa diferencia
# por las unidades— no es inventada. Solo cuenta si coincide entera: el
# parecido por el comienzo, que sí vale para las de la glosa, aquí dejaría pasar
# casi cualquier cifra.
_RE_CANTIDAD_DE_UNIDADES = re.compile(
    r"\b(\d{1,3})\s*(?:UNIDAD(?:ES|\(ES\))?|D[ÍI]AS?|SESIONES?)\b"
    r"|\bCANTIDAD(?:ES)?\s*:?\s*(\d{1,3})\b",
    re.IGNORECASE,
)


_RE_DE_EL_VALOR_NEUTRO = re.compile(
    r"\b(DE|A)\s+(EL)(?=\s+VALOR\s+OBJETADO\s+CONSIGNADO\b)", re.IGNORECASE
)


def _cifras_de_las_cuentas(
    legitimos: set[str], valor_raw_input: str | None, texto_input_usuario: str | None
) -> set[str]:
    """Las cifras que salen de una cuenta con las de la glosa (ver arriba)."""
    texto = f"{valor_raw_input or ''} {texto_input_usuario or ''}"
    cantidades = {
        int(n) for m in _RE_CANTIDAD_DE_UNIDADES.finditer(texto) for n in m.groups() if n
    } - {0, 1}
    montos = sorted({int(d) for d in legitimos if d not in _DIGITOS_CONSTANTES_LEGITIMOS})
    cuentas: set[int] = set()
    for a in montos:
        cuentas |= {a * q for q in cantidades}
        cuentas |= {a // q for q in cantidades if a % q == 0}
        for b in montos:
            if a > b:
                cuentas |= {a - b} | {(a - b) * q for q in cantidades}
    return {str(c) for c in cuentas if len(str(c)) >= _MIN_DIGITOS_MONTO}


def _neutralizar_valores_inventados(
    texto: str,
    valor_raw_input: str | None = None,
    texto_input_usuario: str | None = None,
    extras: tuple[str, ...] = (),
) -> str:
    """Bug J (ronda 13): sustituye cifras $N del dictamen que no aparezcan
    en el input del usuario por la frase neutra del HUS.

    Cobertura tolerante: si la IA escribe el valor con formato distinto
    (puntos vs comas, con o sin decimales), se acepta. Solo se neutraliza
    cuando los dígitos NO se cruzan con ninguna cifra del input.

    Casos contemplados:
      - $950.000 inventado cuando valor_objetado venía vacío → neutralizado.
      - $1.500.000 inventado en glosa de ARL sin valor → neutralizado.
      - $48.567.300 que SÍ aparece en el texto del usuario → respetado.
    """
    if not texto:
        return texto
    legitimos = _conjunto_digitos_legitimos(valor_raw_input, texto_input_usuario, extras)
    cuentas = _cifras_de_las_cuentas(legitimos, valor_raw_input, texto_input_usuario)
    n_neutralizados = 0

    def _maybe_sub(match: re.Match[str]) -> str:
        nonlocal n_neutralizados
        cifra = match.group(0)  # "$ 950.000"
        digitos = _normalizar_digitos(match.group(1))
        if len(digitos) < _MIN_DIGITOS_MONTO:
            return cifra  # cifra chica ($10, $100), respetar
        # Match exacto OR la cifra del dictamen es subcadena de una
        # cifra legítima OR viceversa (cubre "$950.000" vs "$950"):
        if digitos in legitimos or digitos in cuentas:
            return cifra
        for leg in legitimos:
            if leg.startswith(digitos) or digitos.startswith(leg):
                return cifra
        n_neutralizados += 1
        # 07-10-2026 (papel real c22): con las mayúsculas del párrafo, como todo
        # lo que inserta el motor (ronda 10). Salía «TOTALIZANDO el valor
        # objetado consignado en el expediente COMO SE REFLEJA…».
        if _el_parrafo_va_en_mayusculas(texto, match.start()):
            return _FRASE_VALOR_NEUTRO.upper()
        return _FRASE_VALOR_NEUTRO

    resultado = _RE_MONTO_DICTAMEN.sub(_maybe_sub, texto)
    if n_neutralizados:
        # Limpieza gramatical post-sustitución:
        # "POR el valor objetado..." → "por el valor..."
        # "DE el valor objetado..." → "del valor..." cuando es sintaxis natural
        resultado = re.sub(
            r"\b(POR|DE|EN|SOBRE)\s+el valor objetado consignado en el expediente",
            lambda m: m.group(1).lower() + " " + _FRASE_VALOR_NEUTRO,
            resultado,
        )
        # «DE EL VALOR…» y «A EL VALOR…» se contraen: el papel c22 cerraba con
        # «…DEL VALOR FACTURADO de el valor objetado consignado en el expediente».
        resultado = _RE_DE_EL_VALOR_NEUTRO.sub(
            lambda m: m.group(1) + ("L" if m.group(2)[-1].isupper() else "l"), resultado
        )
        # 10-09-2026 — LA FRASE ENTRE PARÉNTESIS NUNCA SUENA A NADA.
        # El paréntesis después de una suma escrita en letras existe para
        # repetirla en números: «…CINCUENTA MIL PESOS MCTE ($50.000)». Pisar
        # esa cifra deja «…CINCUENTA MIL PESOS MCTE (el valor objetado
        # consignado en el expediente)», que además de no significar nada
        # delata el retoque. Si la cifra no se puede sostener, lo honesto es
        # que el paréntesis desaparezca y la suma en letras quede sola.
        resultado = _RE_PARENTESIS_NEUTRALIZADO.sub("", resultado)
        resultado = re.sub(r"[ \t]{2,}", " ", resultado)
        resultado = re.sub(r"\s+([,.;:])", r"\1", resultado)
        logger.warning(
            f"[VALOR-INVENTADO] {n_neutralizados} cifra(s) monetaria(s) "
            f"NO presente(s) en el input del usuario → neutralizada(s). "
            f"Cifras legítimas conocidas: {sorted(legitimos)[:5]}"
        )
    return resultado


# ─── BUG D + G + F (ronda 13): muletillas normativas fuera de contexto ──────
# Yesid pegó 6 casos difíciles. En 5 de 6 la IA invocó como cita-comodín:
#   - Art. 168 Ley 100 ("atención inicial de urgencias") en glosas que NO son
#     urgencias (terapia ABA crónica, UCI 18 días ortopédicos, terapia
#     enzimática Cerezyme, doppler obstétrica electivo). Un auditor EPS
#     desestima de pinta — la cita es desproporcionada al hecho.
#   - Art. 177 Ley 100 (la DEFINICIÓN de qué es una EPS) en glosas de TARIFA,
#     PERTINENCIA y EVENTO ADVERSO — temas donde no está en discusión la
#     obligación financiera de la EPS sino otros aspectos (cómputo tarifa,
#     criterio médico, prevenibilidad).
#
# Estrategia: sanitizer post-IA basado en el TEXTO de la glosa (no en el
# código). Si el texto no contiene marcadores de urgencia → quitar Art. 168.
# Si el debate evidente no es obligación EPS → quitar Art. 177.

# Marcadores de URGENCIA REAL (debe estar al menos uno para conservar Art. 168)
_RE_URGENCIA_LEGITIMA = re.compile(
    r"\bURGENCIA\b|\bURGENTE\b|\bEMERGENCIA\b|TRIAGE|TRIAJE|"
    r"C[ÓO]DIGO\s+AZUL|REANIMACI[ÓO]N|\bRCP\b|"
    r"PARO\s+CARDIO|HEMORRAGI[AC]|\bSHOCK\b|"
    r"ATENCI[ÓO]N\s+INICIAL\s+DE\s+URGENCIA",
    re.IGNORECASE,
)

# Marcadores de servicio CRÓNICO/ELECTIVO/AMBULATORIO (negación de urgencia)
# Ronda 18 (Bug X, 26-jun-2026): agregados los marcadores que detectaron los
# 3 casos super difíciles del 26-jun (auditoría Yesid): implante coclear,
# da Vinci, prostatectomía radical, Norwood/Glenn/Fontan (electivas), TMS,
# Cart-T (programada). En todos ellos la IA invocaba "atención inicial de
# urgencias" como muletilla y el dictamen perdía credibilidad ante la EPS.
_RE_NO_ES_URGENCIA = re.compile(
    r"\bELECTIV|\bAMBULATORI|\bPROGRAMAD|"
    r"\bABA\b|TEA\b|TRASTORNO\s+ESPECTRO\s+AUTISTA|"
    r"TERAPIA\s+ENZIM[ÁA]TIC|TRASPLANT|HEMODI[ÁA]LISIS\s+CR[ÓO]NIC|"
    r"\bDOPPLER\b|\bECOGRAF[ÍI]A\b|"
    r"\bRADIOCIRUG[ÍI]A\b|CRANEOT?OM[ÍI]A\s+TUMORAL|"
    r"REHABILITACI[ÓO]N|REINTERVENCI[ÓO]N|"
    r"\d+\s*d[ií]as\s+UCI|HOSPITALIZACI[ÓO]N\s+DE\s+\d+|"
    # Ronda 18 (Bug X): cirugías programadas de alto costo
    r"IMPLANTE\s+COCLEAR|DA\s+VINCI|CIRUG[ÍI]A\s+ROB[ÓO]TIC|"
    r"PROSTATECTOM[ÍI]A\s+RADICAL|PROSTATECTOM[ÍI]A|"
    r"NORWOOD|FONTAN|GLENN|HLHS|"
    # Terapias programadas en sala (no urgencia vital)
    r"CART[\-\s]?T|TISAGENLECLEUCEL|AXICABTAGENE|"
    r"\bTMS\b|ESTIMULACI[ÓO]N\s+MAGN[ÉE]TICA|"
    r"\bEPICEL\b|QUERATINOCITOS\s+CULTIV|"
    # Salud mental refractaria (no urgencia inicial)
    r"PSIQUI[ÁA]TRIC\s+REFRACTAR|ESQUIZOFRENIA\s+REFRACTARIA|"
    # Oncología programada
    r"QUIMIOTERAPIA\s+PROGRAMAD|RADIOTERAPIA\s+PROGRAMAD|"
    # Pediátrico programado
    r"NEONATAL\s+PROGRAMAD|VENTANA\s+CR[ÍI]TICA",
    re.IGNORECASE,
)

# Marcadores de "debate financiero EPS" (donde Art. 177 SÍ aplica)
_RE_DEBATE_OBLIG_EPS = re.compile(
    r"NO\s+CUBRE|FUERA\s+DE\s+PBS|NO\s+EST[ÁA]\s+EN\s+POS|"
    r"EXCLUSI[ÓO]N\s+DEL\s+PLAN|"
    r"NEGACI[ÓO]N\s+DEL\s+SERVICIO|NIEGA\s+LA\s+COBERTURA|"
    r"INSUFICIENCIA\s+FINANCIERA|RECURSOS\s+UPC|"
    r"AGOTAMIENTO\s+PRESUPUESTAL",
    re.IGNORECASE,
)

# Marcadores de debates NO-financieros (donde Art. 177 NO aplica)
_RE_DEBATE_NO_FINANCIERO = re.compile(
    r"TARIFA|HOMOLOGACI[ÓO]N|\bUVB\b|SOAT|MANUAL\s+TARIFARIO|"
    r"PERTINENCIA|CRITERIO\s+M[ÉE]DICO|AUTONOM[ÍI]A|"
    r"EVENTO\s+ADVERSO|PREVENIBL|COMPLICACI[ÓO]N|"
    r"CONCAUSA|RIESGOS\s+LABORALES|ARL\b|FURAT|"
    r"INVIMA|REGISTRO\s+SANITARIO|"
    r"RIPS\s+(EXTEMPOR[ÁA]NEO|FUERA\s+DE\s+PLAZO)",
    re.IGNORECASE,
)

# Marcadores de "EVENTO ADVERSO" (Bug F): la defensa correcta es NEGAR la
# prevenibilidad, no aceptar y argumentar "igual paguen".
_RE_EVENTO_ADVERSO = re.compile(
    r"EVENTO\s+ADVERSO|PREVENIBL|COMPLICACI[ÓO]N\s+PREVENIBLE|"
    r"DAÑO\s+IATROG[ÉE]NIC|MALA\s+PRAXIS",
    re.IGNORECASE,
)


_BLOQUE_DEL_FUNDAMENTO = re.compile(
    r"(?P<cab>FUNDAMENTO NORMATIVO — )"
    r"(?P<rotulo>\d+\s+normas?\s+(?:más\s+)?relevantes?\s+para\s+este\s+caso)"
    r"(?P<medio>:</div>\s*<div[^>]*>)(?P<lista>.*?)(?P<fin></div>)",
    re.DOTALL,
)


def _sin_el_art_168_en_el_fundamento(html: str, pat_art168: "re.Pattern[str]") -> tuple[str, int]:
    """Quita el renglón del art. 168 del FUNDAMENTO NORMATIVO y corrige el rótulo.

    Si no queda ninguna norma, se va el recuadro entero: es lo mismo que hace
    `_generar_dictamen_html` cuando la lista llega vacía.
    """
    m = _BLOQUE_DEL_FUNDAMENTO.search(html or "")
    if not m:
        return html, 0
    renglones = [r for r in re.split(r"<br\s*/?>", m.group("lista")) if r.strip()]
    quedan = []
    for renglon in renglones:
        if not pat_art168.search(renglon):
            quedan.append(renglon)
            continue
        # Se va la cita, no el renglón: «ARTÍCULO 168 DE LA LEY 100 DE 1993 Y
        # DECRETO 780 DE 2016» conserva el decreto (segunda revisión, 24-09).
        resto = pat_art168.sub(" ", renglon)
        resto = re.sub(r"^[\s,;]*(?:(?:Y|E)\s+)?", "", resto)
        resto = re.sub(r"(?:\s+(?:Y|E))?[\s,;]*$", "", resto)
        resto = re.sub(r"\b(Y|E)\s+(?:Y|E)\b", r"\1", re.sub(r"\s{2,}", " ", resto))
        if _ES_NORMA_CITABLE.search(resto):
            quedan.append(resto)
    if quedan == renglones:
        return html, 0
    tocados = sum(1 for r in renglones if pat_art168.search(r))
    if not quedan:
        # El recuadro de afuera abre dos <div> antes del rótulo y cierra
        # justo después de la lista.
        ini = html.rfind("<div", 0, html.rfind("<div", 0, m.start()))
        fin = html.find("</div>", m.end())
        if ini >= 0 and fin >= 0:
            return html[:ini] + html[fin + len("</div>") :], tocados
        return html, 0
    rotulo = (
        "1 norma relevante para este caso"
        if len(quedan) == 1
        else f"{len(quedan)} normas más relevantes para este caso"
    )
    nuevo = m.group("cab") + rotulo + m.group("medio") + "<br>".join(quedan) + m.group("fin")
    return html[: m.start()] + nuevo + html[m.end() :], tocados


def _neutralizar_art_168_fuera_de_contexto(
    dictamen: str,
    texto_glosa: str | None = None,
) -> str:
    """Bug D (ronda 13): si el dictamen cita Art. 168 Ley 100 pero el texto
    de la glosa NO tiene marcadores de urgencia (o sí los tiene PERO también
    tiene marcadores de servicio crónico/electivo), reemplaza el bloque
    "Art. 168 Ley 100/1993" por la frase neutra. Conserva el sentido del
    párrafo pero quita la cita inaplicable.
    """
    if not dictamen:
        return dictamen
    txt = texto_glosa or ""
    es_urgencia_real = bool(_RE_URGENCIA_LEGITIMA.search(txt))
    es_cronico_electivo = bool(_RE_NO_ES_URGENCIA.search(txt))
    if es_urgencia_real and not es_cronico_electivo:
        return dictamen  # cita es aplicable, no tocar

    # Patrón: cualquier mención de Art. 168 Ley 100 (variantes)
    # Cubre: "Art. 168", "Artículo 168", "ART. 168", "Articulo 168",
    # con/sin "Ley 100", con/sin "/1993" o "de 1993".
    #
    # EL CONECTOR VA SUELTO A PROPÓSITO (24-08-2026). El dictamen GL-198 de
    # COMPENSAR salió impreso diciendo «EN VIRTUD DE LO DISPUESTO EN EL
    # ARTÍCULO 168 LA LEY 100 DE 1993» — sin el «DE». La IA se come esa
    # palabra de vez en cuando, y la versión anterior del patrón solo
    # aceptaba «DE LA LEY» o «DE LEY»: bastaba esa letra de menos para que
    # la cita inaplicable pasara derecho hasta el papel que firma el
    # auditor. Ahora «DE» y «LA» son cada uno opcionales por su lado, así
    # que las cuatro formas caen: «DE LA LEY», «DE LEY», «LA LEY», «LEY».
    #
    # 24-09-2026 (segunda revisión): con «\b» delante. Sin él, «EN VIRTUD DEL
    # ARTÍCULO 168…» casaba desde la «EL» de «DEL» y salía «EN VIRTUD DLAS
    # REGLAS…». Y la preposición se conserva: «DEL» → «DE LAS REGLAS», «AL» →
    # «A LAS REGLAS».
    pat_art168 = re.compile(
        r"(?:\b(?P<pre>EL|AL|DEL|SEGÚN\s+EL|CONFORME\s+AL?)\s+)?"
        r"\b(?:ART[ÍI]?CULOS?|ARTS?\.?)\s*168"
        r"\s*(?:DE\s+)?(?:LA\s+)?LEY\s+100(?:\s*[/\-]\s*|\s+DE\s+)?\s*(?:1993)?",
        re.IGNORECASE,
    )
    # 25-08-2026 (2.ª auditoría). El reemplazo decía «LA NORMATIVA DE
    # CONTINUIDAD Y COBERTURA DEL SISTEMA GENERAL DE SALUD» — y eso se lee
    # como el TÍTULO de una norma concreta que nadie puede ir a buscar: no
    # tiene ley, decreto ni artículo. El filtro del FUNDAMENTO NORMATIVO ya
    # la sacaba de la lista, pero dentro del argumento seguía sonando a cita.
    #
    # La red dispara justamente cuando la glosa NO es de urgencias, o sea
    # cuando no hay un artículo concreto que invocar. Lo honesto es decirlo
    # con una frase que se lea como lo que es —una remisión general— y no
    # como el nombre de un documento.
    #
    # 24-09-2026 (AU0602 de la HUS0000538275, GL-4637) — LA CITA Y SU TEXTO SE
    # VAN JUNTOS. La IA escribió «EL ARTÍCULO 168 DE LA LEY 100 DE 1993 «LA
    # ATENCIÓN INICIAL DE URGENCIAS DEBE SER PRESTADA EN FORMA OBLIGATORIA…», Y
    # LA RESOLUCIÓN 2284/2023…». Esta red cambiaba la cita por la frase general,
    # pero el texto citado solo lo quitaba si encontraba el punto dentro de 200
    # letras. En esa oración, larga, no lo encontró, y el escrito quedó
    # atribuyéndole a «las reglas generales» un texto de urgencias en una
    # cirugía programada. Ahora el texto entre comillas pegado a la cita se va
    # con ella, y una cita de urgencias suelta se va sola, sin llevarse lo que
    # sigue hasta el punto.
    #
    # Y en el FUNDAMENTO NORMATIVO el renglón se QUITA, no se cambia: ese
    # filtro ya corrió cuando se armó el escrito, así que la frase general
    # quedaba en la lista como si fuera una norma, bajo un rótulo de «3 normas».
    #
    # Segunda revisión del mismo día: el texto citado no puede cruzar una
    # etiqueta ni un renglón, ni tener otra comilla adentro. Sin ese límite,
    # con una comilla sin cerrar, el patrón tomaba como cierre la comilla de un
    # atributo `style="…"` y se llevaba la petición y dos `</div>`. Y solo se
    # va si de verdad es el texto de urgencias: con «"EL ARTÍCULO 168…" Y "LA
    # RESOLUCIÓN…"», la comilla que CIERRA la cita se leía como la que abre.
    frase_general = "LAS REGLAS GENERALES DEL SISTEMA GENERAL DE SEGURIDAD SOCIAL EN SALUD"

    def _por_la_frase_general(m: "re.Match[str]") -> str:
        pre = re.sub(r"\s+", " ", (m.group("pre") or "").upper())
        prefijo = {
            "DEL": "DE ",
            "AL": "A ",
            "SEGÚN EL": "SEGÚN ",
            "CONFORME AL": "CONFORME A ",
            "CONFORME A": "CONFORME A ",
        }
        return prefijo.get(pre, "") + frase_general

    pat_art168_con_su_texto = re.compile(
        r"(?P<cita>" + pat_art168.pattern + r")"
        r"(?P<conector>(?:\s*,?\s*(?:QUE\s+)?(?:ESTABLECE|DISPONE|SE[ÑN]ALA|INDICA|REZA|CONSAGRA)"
        r"(?:\s+QUE)?)?\s*:?\s*)"
        r"(?P<texto>[«“\"][^«»“”\"<>\n]{0,600}[»”\"])",
        re.IGNORECASE,
    )

    def _cita_con_su_texto(m: "re.Match[str]") -> str:
        general = _por_la_frase_general(m)
        texto = m.group("texto")
        if "URGENCIA" in texto.upper() and not _LA_PETICION.search(texto):
            return general
        return general + m.group("conector") + texto

    nuevo, n0 = _sin_el_art_168_en_el_fundamento(dictamen, pat_art168)
    nuevo, n1 = pat_art168_con_su_texto.subn(_cita_con_su_texto, nuevo)
    nuevo, n = pat_art168.subn(_por_la_frase_general, nuevo)
    pat_cita_de_urgencias = re.compile(
        r"\s*[,:]?\s*[«“\"]\s*LA\s+ATENCI[ÓO]N\s+INICIAL\s+DE\s+URGENCIAS\b"
        r"[^«»“”\"<>\n]{0,600}[»”\"]",
        re.IGNORECASE,
    )
    nuevo, n3 = pat_cita_de_urgencias.subn(
        lambda m: m.group(0) if _LA_PETICION.search(m.group(0)) else "", nuevo
    )
    # También frase suelta "atención inicial de urgencias" cuando no aplica.
    # (24-09-2026: sin cruzar etiquetas; si el punto queda del otro lado de
    # una, la frase se queda a la vista antes que romper el documento.)
    pat_atencion_inicial = re.compile(
        r"\bLA\s+ATENCI[ÓO]N\s+INICIAL\s+DE\s+URGENCIAS\s+"
        r"DEBE\s+SER\s+PRESTADA[^.<>]{0,200}\.",
        re.IGNORECASE,
    )

    # Y se corta hasta el punto… salvo la petición: si la oración de urgencias
    # quedó sin punto y siguió derecho hasta «SE SOLICITA EL LEVANTAMIENTO», lo
    # de urgencias se va y la petición se queda (24-09-2026: en 600 argumentos
    # armados al azar, esta frase se llevaba la petición en 109).
    def _sin_la_frase_de_urgencias(m: "re.Match[str]") -> str:
        peticion = _LA_PETICION.search(m.group(0))
        return m.group(0)[peticion.start() :] if peticion else ""

    nuevo, n2 = pat_atencion_inicial.subn(_sin_la_frase_de_urgencias, nuevo)
    n += n0 + n1 + n3
    if n + n2:
        logger.warning(
            f"[ART-168-FUERA-CONTEXTO] {n + n2} cita(s) de Art. 168 Ley 100 "
            f"neutralizada(s) en glosa que NO es de urgencias "
            f"(urgencia_real={es_urgencia_real}, cronico={es_cronico_electivo})"
        )
    return nuevo


# Un renglón del "FUNDAMENTO NORMATIVO" es una NORMA solo si se puede ir a
# buscar: ley, decreto, resolución, circular, acuerdo, sentencia, artículo de
# código, o la Constitución. Todo lo demás es una frase.
# El número puede venir separado por una o dos palabras: «CIRCULAR EXTERNA
# 047», «RESOLUCIÓN CONJUNTA 3047», «SENTENCIA T-760». Sin ese margen se
# descartaban normas de verdad; con más, entraría cualquier frase larga que
# tenga un número suelto al final.
_ES_NORMA_CITABLE = re.compile(
    r"(?:LEY|DECRETO|RESOLUCI[ÓO]N|CIRCULAR|ACUERDO|SENTENCIA|ORDENANZA|"
    r"MANUAL|ANEXO|CONSTITUCI[ÓO]N|ART[ÍI]CULOS?|ARTS?\.)"
    r"(?:\s+[A-ZÁÉÍÓÚÑ]{2,12}){0,2}"
    r"[\s:.-]*[A-Z]{0,3}-?\s?\d",
    re.IGNORECASE,
)


# Ley 1438 de 2011: el Art. 56 es de PAGOS (plazos, intereses de mora,
# prohibición de auditoría previa) y el Art. 57 es del TRÁMITE de glosas. El
# prompt ya los tiene entre sus PROHIBICIONES DURAS —«Citar Art. 56 ni Art. 57
# Ley 1438/2011 salvo que el plazo SEA el argumento»— y el catálogo viejo los
# ficha como «cita frecuente pero INEXACTA».
#
# 15-09-2026. Aun así siguieron saliendo, y no en el cuerpo sino en el PIE de
# «3 normas más relevantes», que iba de la IA al papel sin más filtro que el de
# «¿esto parece una norma?». Apareció en cinco dictámenes de tres tandas
# seguidas —#2694 y #2827 (soportes), #3049 y #2959 (tarifas) y la CO0601 de la
# pantalla— y en ninguno se discutían plazos. Una prohibición que nadie
# comprueba no frena nada.
_ES_LEY_1438_DE_PLAZOS = re.compile(
    r"LEY\s+1438\s*(?:DE\s+|[/\-])\s*2011[^|]{0,30}?ART[ÍI]?C?U?L?O?S?\.?\s*5[67]\b",
    re.IGNORECASE,
)

# Cuándo SÍ es legítima: cuando lo que se discute es el tiempo.
_EL_PLAZO_ES_EL_ARGUMENTO = re.compile(
    r"EXTEMPOR[ÁA]NE|D[ÍI]AS\s+H[ÁA]BILES|\bPLAZOS?\b|\bT[ÉE]RMINOS?\b|"
    r"INTERESES\s+MORATORIOS|\bEN\s+MORA\b|SILENCIO\s+ADMINISTRATIVO|"
    r"VENCIMIENTO|OPORTUNIDAD\s+DE\s+LA\s+RESPUESTA",
    re.IGNORECASE,
)


def _solo_normas_citables(normas_clave: str | None, argumento: str = "") -> str:
    """Deja en el FUNDAMENTO NORMATIVO solo lo que de verdad es una norma.

    POR QUÉ (24-08-2026). Una auditoría independiente de nueve dictámenes
    encontró impreso, bajo el título «3 normas más relevantes», el renglón:

        LA NORMATIVA DE CONTINUIDAD Y COBERTURA DEL SISTEMA GENERAL DE SALUD

    Eso no es una norma: no tiene ley, decreto ni artículo, y nadie puede ir a
    verificarlo. Sale de una defensa que SÍ funciona —cuando la glosa no es de
    urgencias, el motor reemplaza la cita del Art. 168 Ley 100 por una frase
    neutra para no citar una norma inaplicable— pero la frase se colaba a la
    lista de normas, donde parece una cita y no lo es. (El 25-08 se cambió
    además la frase que la red genera, porque «LA NORMATIVA DE...» se leía
    como el título de un documento; este filtro sigue de malla.)

    La lista iba de la IA al HTML sin ningún filtro. Acá se separa: los
    renglones citables se conservan tal cual; los demás se descartan. Si no
    queda ninguno, se devuelve vacío y el bloque entero no se pinta — es
    preferible no mostrar fundamento a mostrar uno que no se puede verificar.
    """
    if not normas_clave:
        return ""
    citables = [
        renglon.strip()
        for renglon in normas_clave.split("|")
        if renglon.strip() and _ES_NORMA_CITABLE.search(renglon)
    ]
    descartadas = len([r for r in normas_clave.split("|") if r.strip()]) - len(citables)
    if descartadas:
        logger.warning(
            f"[FUNDAMENTO-NORMATIVO] {descartadas} renglón(es) descartado(s) por no "
            f"ser una norma citable: {normas_clave[:200]}"
        )
    # Y fuera los Arts. 56/57 de la Ley 1438 cuando el caso no es de plazos.
    if not _EL_PLAZO_ES_EL_ARGUMENTO.search(argumento or ""):
        fuera = [r for r in citables if _ES_LEY_1438_DE_PLAZOS.search(r)]
        if fuera:
            citables = [r for r in citables if not _ES_LEY_1438_DE_PLAZOS.search(r)]
            logger.warning(
                "[FUNDAMENTO-NORMATIVO] fuera del pie por no discutirse plazos: "
                f"{fuera} — el Art. 56 es de pagos y el 57 del trámite de glosas."
            )
    return " | ".join(citables)


def _no_afirmar_contrato_vencido(dictamen: str, eps: str = "") -> str:
    """Quita del dictamen la afirmación de que un contrato vencido sigue vigente.

    POR QUÉ (25-08-2026). Los dictámenes GL-118 y GL-119 salieron diciendo que
    el contrato 440-DIGSA/DMBUG-2025 «PERMANECE VIGENTE HASTA 30 DE JULIO DE
    2026» — y ese día ya había pasado hacía casi un mes. En el mismo documento,
    el encabezado decía «CONTRATO CON VIGENCIA TERMINADA». O sea que el papel
    que se radica ante la entidad se contradecía solo.

    La causa de fondo se corrigió en el prompt (el renglón se llamaba «Contrato
    vigente» aunque su contenido dijera «terminada», y así se le entregaba una
    contradicción a la IA). Esto es la red de abajo: si aun así el dictamen lo
    afirma, la afirmación se cambia por una que no miente.

    NO se borra la mención del contrato: nombrarlo es correcto y muchas veces
    necesario. Lo que se quita es el «sigue vigente».
    """
    if not dictamen:
        return dictamen
    try:
        from app.services.glosa_ia_prompts import get_contrato

        if not (get_contrato(eps or "") or {}).get("_vigencia_vencida"):
            return dictamen
    except Exception:
        return dictamen

    # 09-09-2026 — EL ORDEN IMPORTA: DE MÁS ESPECÍFICO A MÁS GENERAL.
    # «EL CONTRATO VIGENTE HASTA EL 30 DE JULIO ENTRE LAS PARTES» lo cazaba
    # primero el patrón general («CONTRATO VIGENTE»), que lo dejaba en
    # «…RIGIÓ LA RELACIÓN ENTRE LAS PARTES **HASTA EL 30 DE JULIO** ENTRE LAS
    # PARTES»: la fecha colgando y la coletilla dos veces. Con el específico
    # primero, se come la fecha y queda una sola frase.
    #
    # Todos llevan la coletilla «entre las partes» como OPCIONAL al final,
    # porque el texto de reemplazo ya termina así y la frase original muchas
    # veces la traía. Salió duplicada en un dictamen real del Dispensario.
    _COLETILLA = r"(?:\s+(?:ENTRE|SUSCRITO\s+ENTRE)\s+LAS\s+PARTES)?"
    reemplazos = [
        (
            re.compile(
                r"\bCONTRATO\s+VIGENTE\s+HASTA\s+[^.,;]{0,40}" + _COLETILLA,
                re.IGNORECASE,
            ),
            "CONTRATO QUE RIGIÓ LA RELACIÓN ENTRE LAS PARTES",
        ),
        (
            # OJO: solo la AFIRMACIÓN, nunca el número del contrato. La primera
            # versión de este patrón se comía «440-DIGSA/DMBUG-2025» al pasar
            # por delante — y borrar el número es justo lo que no se debe
            # hacer: nombrar el contrato es correcto, lo que sobra es el
            # «sigue vigente». Lo cazó la prueba antes de que llegara a
            # producción.
            re.compile(
                r"\bPERMANECE\s+VIGENTE(?:\s+HASTA\s+[^.,;]{0,40})?" + _COLETILLA,
                re.IGNORECASE,
            ),
            "RIGIÓ LA RELACIÓN ENTRE LAS PARTES",
        ),
        (
            re.compile(
                r"\bCONTRATO\s+(?:SE\s+ENCUENTRA\s+)?VIGENTE\b" + _COLETILLA,
                re.IGNORECASE,
            ),
            "CONTRATO QUE RIGIÓ LA RELACIÓN ENTRE LAS PARTES",
        ),
        (
            re.compile(
                r"\bSE\s+ENCUENTRA\s+EN\s+EJECUCI[ÓO]N\b" + _COLETILLA,
                re.IGNORECASE,
            ),
            "RIGIÓ LA RELACIÓN ENTRE LAS PARTES",
        ),
    ]
    resultado, total = dictamen, 0
    for patron, texto in reemplazos:
        resultado, n = patron.subn(texto, resultado)
        total += n
    if total:
        logger.warning(
            f"[CONTRATO-VENCIDO] {total} afirmación(es) de vigencia neutralizada(s): "
            f"el contrato de «{eps}» ya venció y el dictamen decía que sigue vigente"
        )
    return resultado


def _neutralizar_art_177_relleno(
    dictamen: str,
    texto_glosa: str | None = None,
    codigo_glosa: str | None = None,
) -> str:
    """Bug G (ronda 13): si el dictamen cita el Art. 177 de la Ley 100 pero el
    debate no es sobre la obligación de la EPS de garantizar la prestación,
    neutraliza la cita por la genérica.

    25-08-2026 — SE CORRIGIÓ LA DESCRIPCIÓN. Este comentario decía que el
    Art. 177 trata de «movilizar recursos para POS». Verificado contra el texto
    oficial de la Ley 100: esa frase NO EXISTE en la ley, y el Art. 177 es la
    DEFINICIÓN de qué es una EPS («entidades responsables de la afiliación, el
    registro de los afiliados y el recaudo de sus cotizaciones»). El corpus lo
    tenía cargado con ese texto inventado y de ahí venía la confusión.

    La red sigue haciendo lo mismo y sigue estando bien: el Art. 177 no viene a
    cuento en una glosa de tarifa, de pertinencia o de soportes. Lo que cambia
    es que ahora la razón está bien escrita.

    Aplica cuando:
      - El texto contiene marcadores de TARIFA / PERTINENCIA / ARL /
        EVENTO ADVERSO / SOPORTES / INVIMA, etc. (no es CO).
      - O el código de glosa NO empieza por CO.
    Conserva la cita si el debate sí es de cobertura/PBS.
    """
    if not dictamen:
        return dictamen
    txt = texto_glosa or ""
    codigo_up = (codigo_glosa or "").upper()
    es_debate_financiero = bool(_RE_DEBATE_OBLIG_EPS.search(txt))
    es_debate_no_financiero = bool(_RE_DEBATE_NO_FINANCIERO.search(txt))
    # Códigos donde Art. 177 está hardcodeado en el SYSTEM (CO=cobertura,
    # SO=soportes, FA=facturación). Para el resto (TA/PE/CL/IN/ME/etc.)
    # Art. 177 es muletilla y se quita salvo que el texto explicite POS.
    es_codigo_co = codigo_up.startswith("CO")
    es_codigo_so_fa = codigo_up.startswith("SO") or codigo_up.startswith("FA")
    aplica_art_177 = es_debate_financiero or es_codigo_co or es_codigo_so_fa
    if aplica_art_177 and not es_debate_no_financiero:
        return dictamen

    pat_art177 = re.compile(
        r"(?:CONFORME\s+(?:A\s+LO\s+DISPUESTO\s+EN\s+)?(?:EL\s+|AL\s+)?|"
        r"AS[ÍI]\s+MISMO,?\s+(?:EL\s+|AL\s+)?|EL\s+|AL\s+)?"
        r"(?:ART[ÍI]?CULOS?|ARTS?\.?)\s*177"
        r"\s*(?:DE\s+)?(?:LA\s+)?LEY\s+100(?:\s*[/\-]\s*|\s+DE\s+)?\s*(?:1993)?"
        r"[^.]{0,400}?(?:MOVILIZAR|RECURSOS|\bPOS\b|PLAN\s+OBLIGATORIO|"
        r"PATRIMONIOS?\s+AUT[ÓO]NOM|FIDUCIARIA)[^.]{0,400}(?:\.|$)",
        re.IGNORECASE | re.DOTALL,
    )
    nuevo, n = pat_art177.subn("", dictamen)
    # Ronda 21 (caso MEDIMÁS): cita "pelada" de Art. 177 Ley 100 SIN sufijo
    # POS, usada como fundamento tarifario ("rige el manual ... conforme al
    # art. 177 de la ley 100/1993"). El Art. 177 es la DEFINICIÓN de qué es una
    # EPS (verificado el 25-08-2026 contra el texto oficial) — no es fundamento
    # de una tarifa por ningún lado. En
    # debate no-financiero se REEMPLAZA (no se borra, para no dejar la
    # oración sin base) por el fundamento contractual correcto.
    pat_art177_bare = re.compile(
        r"(?:CONFORME\s+(?:AL?\s+)?|EL\s+|AL\s+)?"
        r"(?:ART[ÍI]?CULO?S?|ARTS?\.?)\s*177"
        r"\s*(?:DE\s+)?(?:LA\s+)?LEY\s+100(?:\s*[/\-]\s*\d{4}|\s+DE\s+\d{4})?",
        re.IGNORECASE,
    )
    # 06-10-2026 (HUS0000538275, GL-4958, AU0601 del Dispensario). Cambiar
    # solo la referencia dejaba la cita textual del art. 177 detrás:
    #   «…EL RÉGIMEN TARIFARIO Y CONTRACTUAL APLICABLE (PACTA SUNT SERVANDA —
    #    ART. 1602 C.C. Y ART. 871 C.CO.) DISPONE QUE «LAS ENTIDADES PROMOTORAS
    #    DE SALUD SON LAS ENTIDADES RESPONSABLES DE LA AFILIACIÓN…»»
    # Esa definición de EPS es de la Ley 100: el motor le atribuía al Código
    # Civil una cita que no es suya. Cuando la oración trae la cita textual, se
    # quita la oración entera.
    pat_art177_con_cita = re.compile(
        r"(?:(?<=[.>])|^)[^.<>«»“”]*?" + pat_art177_bare.pattern + r"[^.<>«»“”]{0,160}?"
        r"(?:«[^»]{1,800}»|“[^”]{1,800}”)\s*\.?",
        re.IGNORECASE,
    )
    nuevo, n_con_cita = pat_art177_con_cita.subn("", nuevo)
    n += n_con_cita
    nuevo, n_bare = pat_art177_bare.subn(
        "EL RÉGIMEN TARIFARIO Y CONTRACTUAL APLICABLE (PACTA SUNT SERVANDA — "
        "ART. 1602 C.C. Y ART. 871 C.CO.)",
        nuevo,
    )
    n += n_bare
    # Limpieza: "Asimismo,  Conforme..." → "Conforme..." después de borrar
    nuevo = re.sub(
        r"\b(ASIMISMO|AS[ÍI]\s+MISMO)[,\s]+(CONFORME|EL\s+ART)", r"\2", nuevo, flags=re.IGNORECASE
    )
    nuevo = re.sub(r"\.\s*\.", ".", nuevo)
    nuevo = re.sub(r"\s{3,}", " ", nuevo)
    if n:
        logger.warning(
            f"[ART-177-RELLENO] {n} cita(s) de Art. 177 Ley 100 (POS) "
            f"neutralizada(s) en glosa no-financiera "
            f"(codigo={codigo_up[:4]}, financiero={es_debate_financiero}, "
            f"no_financiero={es_debate_no_financiero})"
        )
    return nuevo


def _refutar_evento_adverso_prevenible(
    dictamen: str,
    texto_glosa: str | None = None,
) -> str:
    """Bug F (ronda 13): cuando la glosa habla de "evento adverso prevenible",
    la IA caía en aceptar tácitamente la prevenibilidad y argumentar "igual
    paguen". La defensa correcta es ATACAR la premisa — NEGAR que sea
    prevenible.

    Esta función detecta los pasajes donde la IA dijo "no exime de pago"
    aceptando la clasificación y reescribe el cierre con la posición
    institucional correcta: negar prevenibilidad + exigir auditoría médica
    conjunta.
    """
    if not dictamen or not texto_glosa:
        return dictamen
    if not _RE_EVENTO_ADVERSO.search(texto_glosa):
        return dictamen

    # Patrón de aceptación tácita
    pat_acepta_culpa = re.compile(
        r"(LA\s+CLASIFICACI[ÓO]N\s+DEL\s+EVENTO\s+COMO\s+ADVERSO\s+PREVENIBLE\s+"
        r"NO\s+EXIME\s+A\s+LA\s+EPS[^.]{0,300}\.)",
        re.IGNORECASE,
    )
    nuevo, n = pat_acepta_culpa.subn(
        "EL HUS NO RECONOCE LA CLASIFICACIÓN UNILATERAL DEL EVENTO COMO "
        "'ADVERSO PREVENIBLE': la presunción de prevenibilidad NO es procedente "
        "porque la complicación obedece a factores clínicos inherentes al "
        "procedimiento, NO a falla en la atención segura. Por tratarse de un "
        "evento de origen clínico no controlable, su manejo es de cobertura "
        "obligatoria. Se exige auditoría médica conjunta (Decreto 4747/2007 "
        "Art. 20) antes de tipificar el evento.",
        dictamen,
    )
    # También variantes "no excluyen la facturabilidad"
    pat_facturabilidad = re.compile(
        r"(LAS?\s+NORMAS?[^.]{0,80}NO\s+EXCLUYEN\s+LA\s+FACTURABILIDAD[^.]{0,200}\.)",
        re.IGNORECASE,
    )
    nuevo, n2 = pat_facturabilidad.subn(
        "Lo procedente NO es la clasificación unilateral del evento como "
        "'prevenible' sino el análisis clínico colegiado: la complicación "
        "presentada no obedece a falla de atención segura institucional.",
        nuevo,
    )
    if n + n2:
        logger.warning(
            f"[EVENTO-ADVERSO-NEGAR] {n + n2} pasaje(s) de aceptación tácita "
            "reescrito(s): la defensa ahora NIEGA la prevenibilidad en vez de "
            "aceptar y argumentar 'igual paguen'."
        )
    return nuevo


# ── Ronda 16 (Bug U): rechazo de sanciones unilaterales de la EPS ──
# Casos 26-jun (Quemado SURA, Norwood NUEVA EPS): la EPS aplicó glosa por
# "sanción del 8%" y "multa del 12% por demora". La IA aceptó la sanción
# como cobro válido (Bug grave — la EPS NO tiene facultad sancionatoria;
# esa función está reservada a la SuperSalud por Ley 1438/2011 Art. 126).
# Esta red detecta cuando el dictamen RECONOCE la sanción ("se ajusta a
# la sanción aplicada", "procede el descuento sancionatorio") y lo
# reescribe como RECHAZO por vicio de competencia.
_RE_SANCION_EPS_MENCIONADA = re.compile(
    r"(?:SANCI[ÓO]N\s+(?:DEL\s+)?\d{1,2}(?:[\.,]\d{1,2})?\s*%|"
    r"MULTA\s+(?:DEL\s+)?\d{1,2}(?:[\.,]\d{1,2})?\s*%|"
    r"PENALIDAD\s+(?:DEL\s+)?\d{1,2}(?:[\.,]\d{1,2})?\s*%|"
    r"RETENCI[ÓO]N\s+PUNITIVA|"
    r"DESCUENTO\s+SANCIONATORIO)",
    re.IGNORECASE,
)

_RE_ACEPTA_SANCION_DICTAMEN = re.compile(
    r"\b(?:SE\s+AJUSTA\s+A\s+LA\s+SANCI[ÓO]N|"
    r"PROCEDE\s+(?:EL\s+)?DESCUENTO\s+SANCIONATORIO|"
    r"ACEPTAR\s+LA\s+SANCI[ÓO]N|"
    r"LA\s+SANCI[ÓO]N\s+(?:APLICADA|IMPUESTA)\s+ES\s+(?:PROCEDENTE|V[ÁA]LIDA))\b",
    re.IGNORECASE,
)


def _rechazar_sancion_eps_ilegal(
    dictamen: str,
    texto_glosa: str | None = None,
) -> str:
    """Bug U (ronda 16): si la glosa de entrada habla de "sanción del N%",
    "multa del N%" o variantes, y el dictamen NO incluye el rechazo por
    vicio de competencia (la EPS no tiene facultad sancionatoria), se
    inyecta el rechazo como bloque adicional al inicio del argumento.

    Además, si el dictamen erróneamente "acepta" la sanción (por ejemplo
    "SE AJUSTA A LA SANCIÓN APLICADA"), se reescribe esa frase por el
    rechazo formal.
    """
    if not dictamen or not texto_glosa:
        return dictamen
    # ¿La glosa de entrada habla de sanción?
    glosa_menciona_sancion = bool(_RE_SANCION_EPS_MENCIONADA.search(texto_glosa))
    if not glosa_menciona_sancion:
        return dictamen

    nuevo = dictamen
    n_reescritas = 0

    # 1) Si el dictamen acepta la sanción, lo reescribimos como rechazo.
    def _sub_rechazo(_match: re.Match[str]) -> str:
        nonlocal n_reescritas
        n_reescritas += 1
        return (
            "EL HUS RECHAZA EXPRESAMENTE LA SANCIÓN UNILATERAL APLICADA POR "
            "VICIO DE COMPETENCIA: LA ENTIDAD PAGADORA NO TIENE FACULTAD "
            "SANCIONATORIA SOBRE EL PRESTADOR (FUNCIÓN RESERVADA A LA "
            "SUPERINTENDENCIA NACIONAL DE SALUD — LEY 1438/2011 ART. 126 — "
            "Y AL JUEZ COMPETENTE — LEY 1564/2012 ART. 33). LO MÁXIMO "
            "RECLAMABLE POR DEMORA SON INTERESES MORATORIOS DTF PACTADOS O "
            "TASA MÁXIMA LEGAL (ART. 884 C.CO., DECRETO 4747/2007 ART. 21)"
        )

    nuevo, n1 = _RE_ACEPTA_SANCION_DICTAMEN.subn(_sub_rechazo, nuevo)

    # 2) Si la glosa habla de sanción pero el dictamen NO menciona "vicio
    # de competencia" o "facultad sancionatoria", inyectamos un bloque
    # de rechazo al final del primer párrafo argumentativo.
    menciona_vicio_competencia = bool(
        re.search(
            r"VICIO\s+DE\s+COMPETENCIA|FACULTAD\s+SANCIONATORIA|"
            r"SUPERINTENDENCIA\s+NACIONAL\s+DE\s+SALUD\s+ART[ÍI]?CULOS?\s+126|"
            r"LEY\s+1438[^.]{0,50}ART[ÍI]?CULO\s+126",
            nuevo,
            re.IGNORECASE,
        )
    )
    if not menciona_vicio_competencia:
        # Inyectamos un bloque de rechazo después del primer punto.
        bloque_rechazo = (
            " ADICIONALMENTE, EL HUS RECHAZA POR VICIO DE COMPETENCIA "
            "CUALQUIER SANCIÓN UNILATERAL APLICADA POR LA ENTIDAD PAGADORA: "
            "LA FACULTAD SANCIONATORIA SOBRE EL PRESTADOR ESTÁ RESERVADA "
            "CONSTITUCIONALMENTE A LA SUPERINTENDENCIA NACIONAL DE SALUD "
            "(LEY 1438/2011 ART. 126) Y AL JUEZ COMPETENTE (LEY 1564/2012 "
            "ART. 33). LO MÁXIMO QUE LA ENTIDAD PUEDE RECLAMAR POR DEMORA SON "
            "INTERESES MORATORIOS DTF PACTADOS O LA TASA MÁXIMA LEGAL "
            "(ART. 884 C.CO.; DECRETO 4747/2007 ART. 21)."
        )
        # Insertamos después de la primera oración terminada en ".".
        #
        # 06-08-2026 (OT-009): antes se buscaba el PRIMER punto del texto
        # con find("."). En la glosa de sanción de COOSALUD ese primer
        # punto era el separador de miles de "$ 1.750.000", así que el
        # bloque quedó incrustado dentro del monto y el dictamen entregado
        # mostraba "$ 1.[todo el párrafo]750.000" en la casilla del valor
        # objetado. Se reusa el buscador de fin de oración del
        # postprocesador, que ya descarta el punto seguido de dígitos
        # (separadores de miles, "Art. 126", "Res. 2284").
        try:
            from app.services.dictamen_postprocesor import _RE_FIN_ORACION
        except Exception:  # pragma: no cover - degradación defensiva
            _RE_FIN_ORACION = re.compile(r"(?<!\.\w)\.(?!\w)(?!\s*\d)", re.UNICODE)
        _mfin = _RE_FIN_ORACION.search(nuevo)
        idx_punto = _mfin.start() if _mfin else -1
        if 0 < idx_punto < len(nuevo) - 1:
            nuevo = nuevo[: idx_punto + 1] + bloque_rechazo + nuevo[idx_punto + 1 :]
            n_reescritas += 1

    if n_reescritas:
        logger.warning(
            f"[SANCION-EPS-RECHAZADA] {n_reescritas} ajuste(s) al dictamen: "
            "se reescribió aceptación tácita o se inyectó rechazo por vicio "
            "de competencia (Ley 1438/2011 Art. 126)."
        )
    return nuevo


# ── Ronda 19 (Bug DD, 30-jun-2026): placeholder pegado al servicio ──
# Caso real SALUD TOTAL TMS: el campo "Servicio objetado" salió como
# "HOSPITALIZACIÓN PSIQUIÁTRICA CON TMS, el procedimiento facturado según
# historia clínica". La frase neutra "el procedimiento/medicamento
# facturado según historia clínica" es para REEMPLAZAR un CUPS inventado,
# NO para concatenarla al servicio que ya tiene descripción real.
_RE_PLACEHOLDER_SERVICIO_SUFIJO = re.compile(
    r"[\s,;]+(?:el|la)\s+(?:procedimiento|medicamento|servicio)\s+facturado\s+"
    r"seg[úu]n\s+historia\s+cl[íi]nica\s*\.?\s*$",
    re.IGNORECASE,
)


def _limpiar_placeholder_servicio(servicio: str) -> str:
    """Bug DD (ronda 19): si el nombre del servicio objetado tiene texto
    real ANTES del placeholder neutro "el procedimiento facturado según
    historia clínica", quita ese placeholder. Si el servicio es SOLO el
    placeholder (sin descripción real), lo deja (no hay nada que perder).
    """
    if not servicio:
        return servicio
    s = servicio.strip()
    nuevo = _RE_PLACEHOLDER_SERVICIO_SUFIJO.sub("", s).strip(" ,;.")
    # Solo aplicar si quedó texto real (≥ 4 chars) — si el placeholder era
    # todo el contenido, conservamos el original.
    if nuevo and len(nuevo) >= 4 and nuevo.lower() != s.lower():
        logger.info(
            f"[PLACEHOLDER-SERVICIO] sufijo neutro removido del servicio "
            f"objetado: '{s[:60]}...' → '{nuevo[:60]}...'"
        )
        return nuevo
    return servicio


# ── Ronda 18 (Bug Y, 26-jun-2026): niega contrato citado por EPS ──
# Caso real MEDIMÁS 26-jun: la glosa de entrada decía textualmente
# "contrato vigente CTR-2024-MEDIMAS-HUS define para prostatectomía
# CUPS 60.1.2.01 una tarifa de SOAT × 0.85". La IA respondió con
# "Contrato: SIN CONTRATO PACTADO" — error administrativo fatal.
# Detector: si texto_glosa menciona un patrón CTR-XXXX-XXX-HUS (o
# variantes "contrato vigente CTR", "contrato CTR-", "según contrato N°"),
# el dictamen NO puede afirmar "sin contrato pactado". Sustituimos por
# referencia genérica al contrato vigente.
# Ronda 20 (Bug FF, 30-jun-2026): el regex captura el CÓDIGO del contrato
# en el grupo 1 (sin la palabra "contrato"). Antes capturaba "contrato
# CTR-2024" (con la palabra Y truncado a 4 dígitos) → el reemplazo daba
# "según el contrato contrato CTR-2024". El primer patrón prioriza el
# formato completo CTR-AÑO-NOMBRE-HUS para no truncar.
_RE_CONTRATO_CITADO_GLOSA = re.compile(
    r"\b("
    r"CTR\-\d{4}\-[A-Z0-9]+\-HUS"  # CTR-2024-SALUDTOTAL-HUS (completo)
    r"|CTR\-\d{2,6}(?:\-[A-Z0-9]+)*"  # CTR-2024 / CTR-2024-XXX (parcial)
    r"|\d{3,4}\-[A-Z]+/[A-Z]+\-\d{4}"  # 440-DIGSA/DMBUG-2025 (militar)
    r"|CONTRATO\s+(?:VIGENTE\s+)?N[°º\.]?\s*\d{4,6}"  # CONTRATO N° 12345
    r"|CONTRATO\s+N[ÚU]MERO\s+\d{4,6}"  # CONTRATO NÚMERO 12345
    r")\b",
    re.IGNORECASE,
)

# Limpia el prefijo "CONTRATO"/"N°" si quedó dentro de la captura, para
# que el reemplazo no duplique la palabra "contrato".
_RE_LIMPIAR_PREFIJO_CONTRATO = re.compile(
    r"^(?:CONTRATO\s+)?(?:VIGENTE\s+)?(?:N[°º\.]?\s*|N[ÚU]MERO\s+)?",
    re.IGNORECASE,
)


def _detectar_contrato_citado_en_glosa(texto_glosa: str) -> str | None:
    """Devuelve el CÓDIGO de contrato (sin la palabra "contrato") si la
    glosa lo cita textualmente. Útil para validar que el dictamen no
    niegue su existencia.

    "del contrato CTR-2024-SALUDTOTAL-HUS" → "CTR-2024-SALUDTOTAL-HUS"
    "según contrato N° 12345"              → "12345"
    """
    if not texto_glosa:
        return None
    m = _RE_CONTRATO_CITADO_GLOSA.search(texto_glosa)
    if not m:
        return None
    codigo = _RE_LIMPIAR_PREFIJO_CONTRATO.sub("", m.group(1).strip()).strip()
    return codigo or None


def _reescribir_negacion_contrato(
    dictamen: str,
    texto_glosa: str | None = None,
) -> str:
    """Bug Y (ronda 18): si la glosa de entrada cita un contrato (CTR-...)
    y el dictamen dice "SIN CONTRATO PACTADO" o similar, reescribe la
    afirmación por una referencia al contrato vigente citado.
    """
    if not dictamen or not texto_glosa:
        return dictamen
    contrato_citado = _detectar_contrato_citado_en_glosa(texto_glosa)
    if not contrato_citado:
        return dictamen

    contrato_clean = contrato_citado.strip()
    # Patrones del dictamen que niegan el contrato
    patrones_negacion = (
        (
            re.compile(
                r"SIN\s+CONTRATO\s+PACTADO|"
                # Bug ronda 21 (30-jun-2026, caso MEDIMÁS da Vinci): el cuerpo
                # decía DOS veces "al no existir contrato pactado" — forma
                # verbal (infinitivo/conjugada) que el regex anterior (solo
                # "NO EXISTE CONTRATO PACTADO") no capturaba, dejando una
                # auto-contradicción: el campo Contrato corregido pero el
                # cuerpo negando el contrato citado por la EPS. Se cubre
                # existe/existen/existir/existía/existiendo + prefijo al/de.
                r"(?:AL\s+|DE\s+)?NO\s+EXIST(?:E|EN|IR|[ÍI]A|IENDO)\s+(?:UN\s+)?CONTRATO(?:\s+PACTADO)?|"
                r"AUSENCIA\s+DE\s+CONTRATO|"
                r"EN\s+AUSENCIA\s+DE\s+CONTRATO\s+PACTADO",
                re.IGNORECASE,
            ),
            f"según el contrato {contrato_clean}",
        ),
    )
    nuevo = dictamen
    n = 0
    for pat, reemplazo in patrones_negacion:
        nuevo, k = pat.subn(reemplazo, nuevo)
        n += k
    if n:
        logger.warning(
            f"[CONTRATO-NEGADO] {n} negación(es) de contrato reescrita(s) — "
            f"la glosa cita textualmente {contrato_clean!r} pero el "
            "dictamen afirmaba 'sin contrato pactado'."
        )
    return nuevo


# ── Ronda 18 (Bug Z, 26-jun-2026): evade cláusula citada por EPS ──
# Caso real ECOOPSOS 26-jun: la EPS citó "Cláusula 24 del Contrato
# CTR-2025-ECOOPSOS-HUS exige cotización comparativa de al menos 3
# proveedores". La IA respondió con "la historia clínica institucional...
# constituye único instrumento válido para la auditoría" — evadió la
# cláusula con muletilla. La defensa correcta es responder por nombre:
# justificar exclusividad MED-EL, distribuidor único, anexo tarifario, etc.
# Detector: si la glosa cita "Cláusula N" pero el dictamen no menciona
# esa cláusula → warning. (No modifica el texto — el caller decide).
_RE_CLAUSULA_CITADA_GLOSA = re.compile(
    r"\bCL[ÁA]USULA\s+(\d{1,3})\s+(?:DEL\s+)?(?:CONTRATO|ACUERDO)",
    re.IGNORECASE,
)


def _auditar_clausulas_citadas_en_glosa(
    dictamen: str,
    texto_glosa: str | None,
) -> tuple[bool, list[int]]:
    """Bug Z (ronda 18): verifica que las cláusulas citadas por la EPS
    en su texto de glosa aparezcan referenciadas en el dictamen.

    Devuelve (todas_referenciadas, lista_evadidas).
    """
    if not dictamen or not texto_glosa:
        return True, []
    citadas = {int(m.group(1)) for m in _RE_CLAUSULA_CITADA_GLOSA.finditer(texto_glosa)}
    if not citadas:
        return True, []
    dictamen_up = dictamen.upper()
    evadidas = []
    for n in citadas:
        # Acepta "Cláusula N", "Cl. N", "cláusula número N"
        pat = re.compile(
            rf"CL[ÁA]USULA(?:\s+N[°º\.]?\s*|\s+N[ÚU]MERO\s+|\s+)?{n}\b",
            re.IGNORECASE,
        )
        if not pat.search(dictamen_up):
            evadidas.append(n)
    if evadidas:
        logger.warning(
            f"[CLAUSULAS-EVADIDAS] La glosa cita {len(evadidas)} cláusula(s) "
            f"({evadidas}) que el dictamen no respondió por nombre. "
            "Defensa débil — el auditor EPS lee silencio como concesión."
        )
    return len(evadidas) == 0, evadidas


# ── Ronda 16 (Bug O v3): post-validador de instrucciones del gestor ──
# Casos 26-jun: el usuario pidió en user_instructions "INCLUIR LA SENTENCIA
# T-553/2024" pero la IA no la incluyó. Bug O v2 (ronda 15) ya implementaba
# detección + re-prompt cuando el dictamen ignora la instrucción; esto es
# la red final post-IA: si tras todo el pipeline la instrucción crítica
# sigue sin aparecer en el dictamen, registramos warning + flag para que
# el quality gate decida re-llamar. NO modifica el texto — solo audita.
_RE_KEY_INSTRUCCION_NORMA = re.compile(
    r"\b(?:SENTENCIA|AUTO|LEY|DECRETO|RESOLUCI[ÓO]N|CIRCULAR)\s+"
    r"(?:[TC]\-?)?\d{1,5}(?:\s*[/\-]\s*\d{2,4})?",
    re.IGNORECASE,
)


def _compactar_para_match_normativo(texto: str) -> str:
    """Compacta texto para comparar identificadores normativos sin que
    espacios, guiones o slashes interfieran. Ej: "T-553/2024" → "T5532024".
    """
    return re.sub(r"[\s/\-]+", "", texto.upper())


def _auditar_instrucciones_gestor(
    dictamen: str,
    instrucciones_gestor: str | None,
) -> tuple[bool, list[str]]:
    """Bug O v3 (ronda 16): verifica que las normas mencionadas
    explícitamente por el gestor en sus instrucciones aparezcan en el
    dictamen final. Devuelve (todas_cumplidas, lista_omisiones).

    No modifica el dictamen; el caller decide si re-prompt o aceptar.
    """
    if not dictamen or not instrucciones_gestor:
        return True, []
    pedidas = {
        _compactar_para_match_normativo(m.group(0))
        for m in _RE_KEY_INSTRUCCION_NORMA.finditer(instrucciones_gestor)
    }
    if not pedidas:
        return True, []
    dictamen_compacto = _compactar_para_match_normativo(dictamen)
    omisiones = [p for p in pedidas if p not in dictamen_compacto]
    if omisiones:
        logger.warning(
            f"[INSTRUCCIONES-GESTOR-OMITIDAS] El dictamen NO incluyó "
            f"{len(omisiones)} norma(s) pedida(s) por el gestor: {omisiones}"
        )
    return len(omisiones) == 0, omisiones


def _sustituir_eps_generica_en_dictamen(
    dictamen: str,
    eps_real_detectada: str | None,
) -> str:
    """Bug I v2 (ronda 14): si la EPS real fue auto-detectada del texto
    pero el dictamen sigue mostrando "OTRA / SIN DEFINIR" (típicamente en
    el header de la tabla o en notas auxiliares), reemplaza esas
    ocurrencias por el nombre canónico real.

    Caso real 25-jun: FAMISANAR detectada en cuerpo del argumento pero el
    header de la tabla "INTERPUESTA POR" seguía diciendo "OTRA / SIN
    DEFINIR" porque la sustitución solo se aplicó al texto generado por
    la IA, no a las plantillas de cabecera.
    """
    if not dictamen or not eps_real_detectada:
        return dictamen
    eps_norm = eps_real_detectada.strip().upper()
    if not eps_norm or eps_norm in ("OTRA / SIN DEFINIR", "OTRA", "SIN DEFINIR"):
        return dictamen
    n = 0
    # "OTRA / SIN DEFINIR" → EPS real (case-insensitive, ortografía exacta
    # del dropdown). Cubre con/sin "/" pegado o espaciado.
    patrones = (
        re.compile(r"\bOTRA\s*/\s*SIN\s+DEFINIR\b", re.IGNORECASE),
        re.compile(r"\bOTRA\s*-\s*SIN\s+DEFINIR\b", re.IGNORECASE),
    )
    nuevo = dictamen
    for pat in patrones:
        nuevo, k = pat.subn(eps_norm, nuevo)
        n += k
    if n:
        logger.warning(
            f"[EPS-HEADER-SUSTITUCION] {n} mención(es) de "
            f"'OTRA / SIN DEFINIR' sustituida(s) por '{eps_norm}' "
            f"(EPS auto-detectada del texto del usuario)"
        )
    return nuevo


# ── 08-09-2026 — Cuatro señales que se contradecían en la misma pantalla ──
# Prueba de cinco casos (TA0701, SO3401, CL0101, FA1605, CO4601). En ninguno
# fallaba la IA de fondo; lo que fallaba era lo que el motor DECÍA de sí
# mismo: sello verde junto a «⛔ NO RADICAR», «OTRA / SIN DEFINIR» escrito en
# el texto radicable como si fuera el nombre de la EPS, «PACIENTE IDENTIFICADO
# EN EXPEDIENTE» sobre una factura sin expediente, y dos avisos de soportes que
# se desmentían entre sí. Las cuatro piezas van juntas porque son la misma
# falla: contar una cosa y mostrar otra.

_EPS_GENERICAS = frozenset(
    {"", "OTRA", "SIN DEFINIR", "OTRA / SIN DEFINIR", "OTRA/SIN DEFINIR", "OTRA - SIN DEFINIR"}
)


def _es_eps_generica(eps) -> bool:
    """¿La EPS es el marcador del desplegable y no una entidad?"""
    return " ".join(str(eps or "").upper().split()) in _EPS_GENERICAS


# Cómo se le habla a la entidad cuando no se sabe cuál es. Es una frase de
# escrito jurídico, no un marcador de pantalla.
ENTIDAD_SIN_IDENTIFICAR = "LA ENTIDAD RESPONSABLE DE PAGO"

# Solo la forma «suelta». La que va entre comillas angulares es la del aviso
# «⚠ REVISAR ANTES DE RADICAR: … (quedó como «OTRA / SIN DEFINIR»)», que
# tiene que seguir diciendo exactamente eso: es la nota al gestor, no el
# escrito a la EPS.
_PAT_EPS_GENERICA_EN_TEXTO = re.compile(
    r"(?<!«)\bOTRA\s*[/\-]\s*SIN\s+DEFINIR\b(?!»)", re.IGNORECASE
)


def _neutralizar_eps_generica_en_dictamen(dictamen: str, eps) -> str:
    """Si nunca se supo la EPS, el marcador no puede quedar en el escrito.

    Casos 4 y 5 de la prueba: «INTERPUESTA POR OTRA / SIN DEFINIR» y «SE
    SOLICITA A OTRA / SIN DEFINIR PRECISAR EL TOPE». Eso es el texto del
    desplegable de la pantalla metido en un documento que se radica ante la
    EPS. `_sustituir_eps_generica_en_dictamen` ya cubre el caso en que la
    EPS real se detectó en el texto; este cubre el otro: no se detectó nada y
    aun así el escrito tiene que leerse como escrito.
    """
    if not dictamen or not _es_eps_generica(eps):
        return dictamen
    nuevo, n = _PAT_EPS_GENERICA_EN_TEXTO.subn(ENTIDAD_SIN_IDENTIFICAR, dictamen)
    if n:
        logger.warning(
            f"[EPS-GENERICA-EN-TEXTO] {n} mención(es) del marcador «OTRA / SIN "
            f"DEFINIR» sustituida(s) por «{ENTIDAD_SIN_IDENTIFICAR}» en el escrito"
        )
    return nuevo


# Lo que se dice del paciente cuando no se sabe quién es. Antes el prompt
# ponía por defecto «PACIENTE IDENTIFICADO EN EXPEDIENTE», y la pantalla lo
# mostraba como cabecera —«DEFENSA TÉCNICA: PACIENTE IDENTIFICADO EN
# EXPEDIENTE»— justo encima de «No se encontró el expediente de la factura».
PACIENTE_SIN_IDENTIFICAR = "PACIENTE NO IDENTIFICADO EN LOS SOPORTES"

_ETIQUETAS_DE_PACIENTE_VACIO = frozenset(
    {
        "",
        "N/A",
        "NA",
        "NO IDENTIFICADO",
        "PACIENTE",
        "SIN NOMBRE",
        "NO APARECE",
        "NOMBRE SI APARECE",
        "PACIENTE IDENTIFICADO EN EXPEDIENTE",
        "PACIENTE IDENTIFICADO EN EL EXPEDIENTE",
    }
)


def _paciente_honesto(pac) -> str:
    """Un nombre de verdad se conserva; cualquier relleno se dice como lo que es."""
    p = " ".join(str(pac or "").split()).strip()
    llave = p.upper().strip(" .\"'«»")
    if llave in _ETIQUETAS_DE_PACIENTE_VACIO or llave.startswith("PACIENTE IDENTIFICADO EN"):
        return PACIENTE_SIN_IDENTIFICAR
    return p


# Las marcas que el propio motor deja en el texto cuando decide que el
# dictamen NO está listo para radicar, y el motivo en una línea. La pantalla
# las usa para no estampar el sello verde encima.
# ── La cifra que dice el escrito vs. la que se está objetando ─────────
# 08-09-2026, caso 1. La glosa objetaba $19.500 y el escrito radicable decía
# «POR UN VALOR OBJETADO DE $ 19.». No es un adorno: la entidad tiene la
# factura, ve que el número no cuadra, y con eso desestima sin entrar al
# fondo. Da igual si lo cortó el modelo o una de las redes de limpieza — lo
# que no puede pasar es que salga.
#
# Solo se miran las cifras que el propio escrito PRESENTA como el valor
# objetado. Las demás (topes, valores de contrato, la UVB) tienen sus
# propias redes y acá no se tocan.
_RE_CIFRA_PRESENTADA_COMO_OBJETADO = re.compile(
    r"VALOR\s+OBJETADO\s*(?:DE|:|ES|POR)?\s*\$\s*([\d\.,]+)"
    r"|\$\s*([\d\.,]+)\s*(?:,\s*)?(?:COMO\s+)?VALOR\s+OBJETADO",
    re.IGNORECASE,
)


def _cifra_del_escrito_no_es_la_de_la_glosa(
    argumento: str, valor_objetado, valor_de_cada_codigo: dict[str, str] | None = None
) -> list[str]:
    """Cifras que el escrito llama «valor objetado» y no coinciden con él.

    Devuelve los fragmentos que no cuadran. Lista vacía = todas cuadran, o no
    hay con qué comparar (sin valor objetado no se inventa una comparación).

    30-09-2026 (batería de prueba, casos B10 y B11) — CADA BLOQUE CON SU
    VALOR. En una glosa de varias causales cada sección contesta su código y
    lleva su valor: la de SO0801 decía, bien, «VALOR OBJETADO DE $ 480.000»,
    y este control la comparaba contra los $120.000 del TA0801 y dejaba el
    dictamen en NO LISTO sin razón (seis de seis corridas). Ahora el bloque
    principal se compara con `valor_objetado`, y cada sección con el que el
    motor le dio a su código en `valor_de_cada_codigo` (el mismo que recibió
    la IA al escribirla); la sección cuyo valor no se sabe no se compara. Y la
    cifra que sigue a la mención de otro código de la glosa y es la de ese
    código tampoco es una contradicción: dice de quién es.
    """
    from app.services.dictamen_postprocesor import _RE_FIN_ORACION
    from app.services.dictamen_secciones import bloques_de_argumentacion_por_codigo
    from app.utils.moneda import parse_valor_cop

    if not argumento:
        return []

    def _a_pesos(valor) -> float:
        try:
            return float(parse_valor_cop(valor) or 0)
        except Exception:  # noqa: BLE001
            return 0.0

    def _cuadra(dice: float, esperado: float) -> bool:
        # Un peso de diferencia por redondeo no es una contradicción; el
        # orden de magnitud sí lo es, y es lo que se ve a simple vista.
        return abs(dice - esperado) <= max(1.0, esperado * 0.01)

    por_codigo = {
        str(c or "").upper(): _a_pesos(v) for c, v in (valor_de_cada_codigo or {}).items()
    }
    por_codigo = {c: v for c, v in por_codigo.items() if c and v > 0}
    menciones = (
        re.compile(r"\b(" + "|".join(map(re.escape, sorted(por_codigo))) + r")\b", re.I)
        if por_codigo
        else None
    )

    principal = _a_pesos(valor_objetado)
    bloques = bloques_de_argumentacion_por_codigo(argumento)
    if bloques:
        tramos = [
            (por_codigo.get(codigo, 0.0) if codigo else principal, _solo_texto_argumento(b))
            for codigo, b in bloques
        ]
    else:
        tramos = [(principal, _solo_texto_argumento(argumento))]

    malas: list[str] = []
    for esperado, texto_tramo in tramos:
        if esperado <= 0:
            continue
        for m in _RE_CIFRA_PRESENTADA_COMO_OBJETADO.finditer(texto_tramo):
            crudo = (m.group(1) or m.group(2) or "").strip().rstrip(".,")
            if not crudo:
                continue
            try:
                dice = parse_valor_cop(crudo)
            except Exception:  # noqa: BLE001
                continue
            if not dice or dice <= 0 or _cuadra(dice, esperado):
                continue
            if menciones:
                # Solo dentro de la misma oración (revisión del 30-09): «LA
                # CAUSAL SO0801 SE CONTESTA APARTE. … POR UN VALOR OBJETADO DE
                # $ 480.000» en el bloque del TA0801 no dice de quién es la cifra.
                desde = max(0, m.start() - 250)
                for fin in _RE_FIN_ORACION.finditer(texto_tramo, desde, m.start()):
                    desde = fin.end()
                antes = list(menciones.finditer(texto_tramo, desde, m.start()))
                if antes and _cuadra(dice, por_codigo[antes[-1].group(1).upper()]):
                    continue
            texto = f"el escrito dice ${dice:,.0f} y lo objetado es ${esperado:,.0f}"
            texto = texto.replace(",", ".")
            if texto not in malas:
                malas.append(texto)
    return malas


# ── El escrito contra la ficha del propio motor (08-09-2026) ──────────
# Prueba del caso 1, glosa TA0701 de COOSALUD. El motor TIENE el contrato
# cargado —«68001C00060340-24 · SOAT -15 %», vigente hasta 2027— y lo imprime
# en el recuadro del dictamen. Y en el mismo documento, la argumentación
# decía:
#
#   «EL VALOR LIQUIDADO COINCIDE CON LA TARIFA SOAT PLENO […] COOSALUD NO HA
#    APORTADO ELEMENTOS DE PRUEBA QUE DEMUESTREN LA EXISTENCIA DE UNA TARIFA
#    PACTADA DISTINTA O INFERIOR.»
#
# Sí existe, y la tiene el hospital. En una glosa de TARIFA eso es concederle
# a la entidad justo lo que objetó: le basta abrir el contrato —o leer el
# recuadro de nuestro propio dictamen— para tumbar la respuesta sin discutir
# el fondo.
#
# La red que ya existía solo miraba el caso del contrato VENCIDO. Con un
# contrato vigente nadie cruzaba el texto contra la ficha. Y el aviso de
# «plata que el motor no calculó» sí lo vio, pero solo avisaba: el dictamen
# salió sellado en verde.
#
# Acá NO se reescribe el argumento —redactarle la defensa jurídica al modelo
# es peor— : se BLOQUEA y se le dice al gestor qué contradice a qué.

# «SOAT PLENO», «SOAT PLENA», «TARIFA SOAT PLENO».
_RE_DICE_SOAT_PLENO = re.compile(r"\bSOAT\s+PLEN[AO]\b", re.IGNORECASE)
# «NO EXISTE CONTRATO PACTADO», «SIN CONTRATO PACTADO», «no media contrato».
_RE_DICE_SIN_CONTRATO = re.compile(
    r"\b(?:NO\s+EXISTE|SIN|NO\s+MEDIA|NO\s+SE\s+SUSCRIBI[ÓO])\s+"
    r"(?:NING[ÚU]N\s+)?(?:ACUERDO|CONTRATO)\s+(?:PACTAD[OA]|SUSCRITO|VIGENTE)?",
    re.IGNORECASE,
)
# «NO HA APORTADO … TARIFA PACTADA DISTINTA O INFERIOR» — la entidad no tiene
# que aportar lo que el hospital ya tiene guardado.
# 08-09-2026, segunda corrida del caso 1. Ya no decía «SOAT PLENO», pero
# invocó el ART. 87 DEL DECRETO 2423 DE 1996 —la regla para procedimientos
# SIN tarifa asignada— teniendo el recuadro del mismo dictamen un «Tarifa
# pactada: SOAT -15 %». Es la misma contradicción con otra cara: apoyarse en
# la norma del vacío tarifario cuando sí hay pacto.
_RE_NORMA_DEL_VACIO_TARIFARIO = re.compile(
    r"ART[\u00cdI]CULO\s+87\b(?:(?!\.).){0,60}?DECRETO\s+2423"
    r"|DECRETO\s+2423(?:(?!\.).){0,60}?ART[\u00cdI]CULO\s+87\b"
    r"|NO\s+(?:SE\s+ENCUENTRE\s+DEFINIDO|TENGA\s+ASIGNADA\s+TARIFA)",
    re.IGNORECASE | re.DOTALL,
)

# 14-09-2026 (mesa de pruebas, tanda 2). Antes solo enganchaba «tarifa
# PACTADA». La glosa #2959 escribió «FAMISANAR EPS NO HA APORTADO EVIDENCIA
# DOCUMENTAL DE UNA TARIFA CONTRACTUAL DISTINTA» —la misma barbaridad, con
# otra palabra— y salió sin ninguna alarma, siendo el peor dictamen de la
# tanda. Su gemela #2840, que dijo «pactada», sí la disparó. Un sinónimo de
# menos dejaba pasar el defecto entero.
_RE_EXIGE_PRUEBA_DEL_PACTO = re.compile(
    r"NO\s+HA\s+(?:APORTADO|ACREDITADO|DEMOSTRADO|PROBADO)"
    r"(?:(?!\.).){0,120}?TARIFA\s+(?:PACTADA|CONTRACTUAL|CONVENIDA|ACORDADA)",
    re.IGNORECASE | re.DOTALL,
)


def _hay_tarifa_pactada_de_verdad(ficha) -> bool:
    """¿La ficha del motor trae un pacto con descuento, cierto y vigente?

    Las tres puertas son estrechas a propósito. Sin contrato, con la vigencia
    terminada o con la tarifa indeterminada, el escrito PUEDE decir SOAT pleno
    —es justo lo que se aplica a falta de pacto— y marcarlo sería un falso
    positivo en la mitad de los dictámenes.
    """
    if not isinstance(ficha, dict):
        return False
    if ficha.get("_vigencia_vencida") or ficha.get("_tarifa_indeterminada"):
        return False
    numero = str(ficha.get("numero") or "").upper()
    if not numero or "SIN CONTRATO" in numero or "VIGENCIA TERMINADA" in numero:
        return False
    tarifa = str(ficha.get("tarifa") or "").upper()
    if not tarifa or "NO DETERMINADA" in tarifa:
        return False
    # Un pacto A SOAT pleno no contradice a un escrito que diga SOAT pleno.
    try:
        factor = float(ficha.get("factor") or 0)
    except (TypeError, ValueError):
        factor = 0.0
    return bool(0 < factor < 1) or bool(re.search(r"-\s*\d+\s*%", tarifa))


def _contradice_la_ficha_contractual(argumento: str, ficha) -> list[str]:
    """Frases del escrito que se dan de bruces con el contrato del motor.

    Lista vacía = no hay contradicción, o no hay pacto contra el cual
    contradecirse. Solo se leen frases del argumento, no del recuadro: el
    recuadro es dato del motor y ya está bien.
    """
    if not argumento or not _hay_tarifa_pactada_de_verdad(ficha):
        return []
    texto = _solo_texto_argumento(argumento)
    pactada = str(ficha.get("tarifa") or "").strip()
    hallazgos: list[str] = []
    if _RE_DICE_SOAT_PLENO.search(texto):
        hallazgos.append(f"dice «SOAT PLENO» y lo pactado es «{pactada}»")
    if _RE_DICE_SIN_CONTRATO.search(texto):
        numero = str(ficha.get("numero") or "").strip()
        hallazgos.append(f"dice que no hay contrato pactado y el motor tiene el {numero}")
    if _RE_EXIGE_PRUEBA_DEL_PACTO.search(texto):
        hallazgos.append("le exige a la entidad probar una tarifa pactada que el hospital ya tiene")
    if _RE_NORMA_DEL_VACIO_TARIFARIO.search(texto):
        hallazgos.append(
            "se apoya en la norma de los servicios SIN tarifa asignada (art. 87 del "
            f"Decreto 2423 de 1996) teniendo pactada «{pactada}»"
        )
    return hallazgos


# Lo que niega el vínculo con la entidad. La TA-G08 («ACUERDO TÁCITO… AUSENCIA
# DE CONTRATO ESCRITO») no la veía el freno de la ficha, que solo actúa con un
# pacto vigente con descuento (revisión del 30-09).
_RE_NIEGA_EL_VINCULO = re.compile(
    r"AUSENCIA\s+DE\s+(?:CONTRATO|PACTO|ACUERDO)"
    r"|SIN\s+CONTRATO\s+(?:BILATERAL|FORMAL|PACTADO|VIGENTE|ESCRITO)"
    r"|NO\s+(?:EXISTE|EXISTIENDO|HAY)\s+(?:UN\s+)?(?:CONTRATO|ACUERDO\s+DE\s+VOLUNTADES)"
    r"|ACUERDO\s+T[ÁA]CITO",
    re.IGNORECASE,
)


def niega_un_contrato_de_la_malla(texto: str, eps: str) -> bool:
    """¿El texto niega un vínculo que la malla contractual sí tiene con la entidad?

    Con cualquier vigencia: el 16-09 quedó que nunca se niega un contrato que
    existe (`_premisa_del_contrato`); lo vencido es el plazo, no el vínculo.
    """
    if not texto or not eps or not _hay_contrato_en_la_malla(eps):
        return False
    return bool(_RE_NIEGA_EL_VINCULO.search(texto))


def _ejemplos_que_no_contradicen_el_contrato(
    ejemplos: list[str], ficha, pista_del_gestor: str = "", eps: str = ""
) -> list[str]:
    """Los ejemplos de una glosa de tarifa que no contradicen el contrato del motor.

    30-09-2026 (aprobado por Yesid, «Tarifas»): la TA-G01 («EN AUSENCIA DE
    CONTRATO BILATERAL FORMAL…») y la TA-G02 («SOAT PLENO…») se servían como
    ejemplo aunque el motor tiene el contrato, y el escrito salía negándolo. Se
    apartan los que el freno de la ficha bloquearía y los que niegan un vínculo
    que la malla tiene. La pista del gestor se queda siempre.
    """
    return [
        e
        for e in ejemplos or []
        if (pista_del_gestor and e == pista_del_gestor)
        or not (
            _contradice_la_ficha_contractual(e or "", ficha)
            or niega_un_contrato_de_la_malla(e or "", eps)
        )
    ]


# ── Una glosa de tarifa que no trae una sola cifra ───────────────────────
#
# 15-09-2026 (mesa de pruebas, tanda 2). Los CINCO dictámenes de tarifa se
# ratificaron y el defecto era el mismo en los cinco: afirmaban que el valor
# «se ajusta», «coincide» o «corresponde EXACTAMENTE» y no escribían un solo
# número. En una glosa de tarifa eso es pedirle a la entidad que crea.
#
# La red es estrecha a propósito, porque esta marca BLOQUEA: solo entra si la
# causal es de la familia TA, si el escrito AFIRMA conformidad con una tarifa,
# y si no hay ni rastro de cuenta —ni UVB, ni SMDLV, ni una multiplicación, ni
# un segundo monto además del objetado—. Un dictamen de tarifa que discuta
# motivación, extemporaneidad o competencia no la dispara: no afirma tarifa.
# 16-09-2026 — el cargue a DGH del 16-09 destapó que la red tenía dos huecos y
# por ellos se coló la plantilla fija de tarifas en 3.522 renglones ($336
# millones objetados), todos sin una sola cifra:
#   · «CONFORME AL MANUAL TARIFARIO»: la «L» de «AL» rompía el patrón, que
#     pedía «CONFORME A» seguido de espacio.
#   · «LA FACTURACIÓN SE REALIZÓ BAJO TARIFA SOAT PLENA»: afirmar que se
#     facturó A una tarifa es afirmar conformidad igual que decir que «se
#     ajusta», y no estaba en la lista.
# Las dos formas afirman lo mismo: que el valor facturado es el de la tarifa.
# Quien lo afirma tiene que exhibir la cuenta.
_RE_AFIRMA_CONFORMIDAD_TARIFARIA = re.compile(
    r"(?:SE\s+AJUSTA\s+A|CORRESPONDE\s+(?:A|CON)|COINCIDE\s+CON"
    r"|CONFORME\s+AL?\b|SE\s+(?:REALIZ|FACTUR|LIQUID)\S*\s+(?:BAJO|AL?|CON|SEG[ÚU]N))"
    r"(?:\W+\w+){0,6}?\W*TARIFA",
    re.IGNORECASE,
)
# Rastro de que alguien hizo la cuenta. Ojo: nombrar la UVB NO es hacer una
# cuenta — «TARIFA SOAT UVB VIGENTE» es el NOMBRE de la tarifa, y con esa sola
# palabra se escapaba el peor dictamen de la tanda 2 (la glosa #2959). Lo que
# cuenta es una CIFRA pegada a la unidad: «163,87 UVB».
_RE_HAY_CUENTA = re.compile(
    r"\d[\d.,]*\s*(?:UVB|SMDLV)\b|(?:UVB|SMDLV)\s*[×x*]\s*\$?\s*\d|"
    r"\bMULTIPLIC|[×x]\s*\$\s*\d",
    re.IGNORECASE,
)
_RE_UN_MONTO = re.compile(r"\$\s?\d[\d\.,]{3,}")


def _glosa_de_tarifa_sin_una_cifra(argumento: str, codigo: str) -> str:
    """Motivo de bloqueo si un escrito de TARIFA no exhibe ninguna cuenta.

    Devuelve cadena vacía cuando no aplica — que es casi siempre.
    """
    if not argumento or not str(codigo or "").strip().upper().startswith("TA"):
        return ""
    texto = _solo_texto_argumento(argumento) or ""
    if not _RE_AFIRMA_CONFORMIDAD_TARIFARIA.search(texto):
        return ""
    if _RE_HAY_CUENTA.search(texto):
        return ""
    # Dos montos distintos ya son una comparación; uno solo es el objetado.
    if len({m.group(0).replace(" ", "") for m in _RE_UN_MONTO.finditer(texto)}) >= 2:
        return ""
    return (
        "LA RESPUESTA DE TARIFA NO TRAE UNA SOLA CIFRA. El escrito afirma que el "
        "valor facturado se ajusta a la tarifa y no exhibe la liquidación: ni el "
        "código, ni las UVB, ni la multiplicación, ni el resultado. En una glosa "
        "de tarifa gana quien hace la cuenta — a la entidad le basta pedir la "
        "liquidación para ratificar. Agregue la cuenta antes de radicar."
    )


# ── El motor hizo la cuenta y el escrito no la muestra ───────────────────
#
# 15-09-2026 (mesa de pruebas, tanda 5). La cesárea #3049 salió por tercera vez
# sin una sola cifra, y esta vez se comprobó que la liquidación SÍ le había
# llegado a la IA: el prompt traía «grupo quirúrgico 8 · 180,12 UVB ·
# $2.181.300 a SOAT pleno» con la orden de usarla. La IA la ignoró, y el
# dictamen salió con el sello verde «VALIDADO · ENVIAR».
#
# La red anterior no lo frenó por dos motivos: exigía una forma concreta de
# afirmar («se ajusta», «corresponde exactamente») y se conformaba con que
# hubiera UNA cifra — y la había: el valor objetado, repetido de vuelta.
#
# Esta red no discute cómo está redactado. Pregunta una sola cosa, y es
# comprobable: si el motor calculó la liquidación, ¿aparece en el escrito? Se
# da por exhibida con cualquiera de las cifras calculadas, con las UVB, o con
# dos montos distintos (dos montos ya son una comparación). Repetir el valor
# objetado no cuenta como cuenta.
_RE_CIFRA_SUELTA = re.compile(r"\d[\d.,]*")


def _solo_digitos(cifra: str) -> str:
    return re.sub(r"[^\d]", "", cifra or "")


def _cifras_de(texto: str) -> set[str]:
    return {d for m in _RE_CIFRA_SUELTA.findall(texto or "") if (d := _solo_digitos(m))}


def _la_liquidacion_calculada_no_aparece(argumento: str, texto_glosa: str, codigo: str) -> str:
    """Motivo de bloqueo si el motor liquidó el CUPS y el escrito no lo muestra.

    Cadena vacía cuando no hay liquidación que exhibir — que es lo honesto: si
    el catálogo no reconoce ningún código del texto, no hay cuenta que exigir.
    """
    if not argumento or not str(codigo or "").strip().upper().startswith("TA"):
        return ""
    try:
        from app.services.tarifas_oficiales import contexto_de_los_cups_del_texto

        liquidacion = contexto_de_los_cups_del_texto(texto_glosa or "")
    except Exception:  # noqa: BLE001 — sin tarifario no se le exige nada al escrito
        return ""
    if not liquidacion:
        return ""
    texto = _solo_texto_argumento(argumento) or ""
    if _RE_HAY_CUENTA.search(texto):
        return ""
    if len({m.group(0).replace(" ", "") for m in _RE_UN_MONTO.finditer(texto)}) >= 2:
        return ""
    if _cifras_de(liquidacion) & _cifras_de(texto):
        return ""
    return (
        "EL MOTOR HIZO LA CUENTA Y EL ESCRITO NO LA MUESTRA. El tarifario oficial "
        "ya liquidó este servicio y esa liquidación se le entregó a la IA; el "
        "escrito salió sin ninguna de esas cifras. En una glosa de tarifa gana "
        "quien hace la cuenta: a la entidad le basta pedir la liquidación para "
        "ratificar. Use «Refinar con IA» para que el dictamen exhiba las UVB, la "
        "multiplicación y el total, y compárelos con lo facturado."
    )


# ── Afirmar que se cumple un anexo que el motor no puede leer ────────────
#
# 15-09-2026. La primera tanda de la mesa fueron cinco glosas de SOPORTES y las
# cinco se ratificaron. TRES de esos escritos se defendieron diciendo que
# CUMPLÍAN el Anexo Técnico 1 de la Resolución 2284 de 2023 o «la totalidad de
# los soportes mínimos exigidos por el Anexo Técnico No. 5». El motor no tiene
# cargado NINGÚN anexo técnico de soportes: afirmó cumplimiento de una lista que
# no puede leer, y a la entidad le basta abrir el anexo para tumbarlo.
#
# La guarda se levanta SOLA el día que el anexo se cargue (ver
# app/services/anexos_soportes.py): ahí la afirmación pasa a ser comprobable.
_RE_AFIRMA_CUMPLIR_UN_ANEXO = re.compile(
    r"(?:CUMPL\w+|ACREDIT\w+|SATISFAC\w+)(?:\W+\w+){0,8}?\W+ANEXO\s+(?:T[ÉE]CNICO|\d)"
    r"|(?:SOPORTES|REQUISITOS|DOCUMENTOS)\s+M[ÍI]NIMOS(?:\W+\w+){0,6}?\W+ANEXO"
    r"|(?:TOTALIDAD|CONFORMIDAD)(?:\W+\w+){0,8}?\W+ANEXO\s+(?:T[ÉE]CNICO|\d)",
    re.IGNORECASE,
)


def _afirma_cumplir_un_anexo_que_no_se_puede_leer(argumento: str) -> str:
    """Motivo de bloqueo si el escrito jura cumplir un anexo no cargado."""
    if not argumento:
        return ""
    try:
        from app.services.anexos_soportes import aviso_para_el_gestor, hay_algun_anexo_cargado

        if hay_algun_anexo_cargado():
            return ""
        if not _RE_AFIRMA_CUMPLIR_UN_ANEXO.search(_solo_texto_argumento(argumento) or ""):
            return ""
        return (
            "AFIRMA CUMPLIR UN ANEXO QUE EL MOTOR NO PUEDE LEER. "
            + aviso_para_el_gestor()
            + " Relacione los soportes que SÍ están en el expediente, con su folio, "
            "en vez de jurar que se cumple la lista completa."
        )
    except Exception:  # noqa: BLE001 — sin el módulo la red simplemente no corre
        return ""


# Las marcas y su clase (defecto del escrito o dato que falta) viven en
# `marcas_de_bloqueo`, para que el Excel y el PDF radicables usen la misma lista.
from app.services.marcas_de_bloqueo import (  # noqa: E402
    MARCAS_DE_BLOQUEO as _MARCAS_DE_BLOQUEO,
    separar_datos_y_defectos,
)

_RE_FACTURA_HUS = re.compile(r"\bHUS\d{4,12}\b", re.IGNORECASE)


def factura_de_otra_fila(texto_glosa: str, factura_del_campo: str) -> str:
    """La factura que nombra el texto de la glosa cuando no es la del campo.

    06-10-2026 (GL-4964). El campo «N° Factura» decía HUS0000528024 —quedó del
    concepto anterior— y la fila pegada empezaba por HUS0000533024. El motor
    leyó el expediente de la 528024 y el escrito salió a nombre de ella:
    radicado así, responde una glosa de una factura con los soportes de otra.

    Devuelve "" si el texto no nombra ninguna factura, si nombra la del campo o
    si el campo está vacío (ahí la ruta ya rescata la del texto). Compara los
    números sin los ceros de relleno: HUS528024 y HUS0000528024 son la misma.

    Solo cuenta la factura de LA FILA: una columna que es solo el número, o el
    número con que arranca el texto. La que se nombra dentro de la observación
    no: en una glosa de doble facturación (FA2702) la entidad nombra la OTRA
    factura, donde dice que ya se cobró el servicio.
    """

    def _numero(factura: str) -> int | None:
        digitos = re.sub(r"\D", "", factura or "")
        return int(digitos) if digitos else None

    campo = _numero(factura_del_campo)
    if campo is None:
        return ""
    texto = (texto_glosa or "").strip()
    celdas = [c.strip() for linea in texto.splitlines() for c in linea.split("\t")]
    candidatas = [c for c in celdas if _RE_FACTURA_HUS.fullmatch(c)]
    primera = _RE_FACTURA_HUS.match(texto)
    if primera:
        candidatas.insert(0, primera.group(0))
    del_texto = list(dict.fromkeys(c.upper() for c in candidatas))
    if not del_texto or any(_numero(f) == campo for f in del_texto):
        return ""
    return del_texto[0]


def _bloqueos_para_radicar(dictamen: str, verificacion_citas=None) -> list[str]:
    """Los motivos por los que el motor marcó el dictamen como no radicable.

    Lista vacía = el motor no lo bloqueó. No juzga la calidad del argumento:
    solo lee lo que el motor ya encontró.

    08-09-2026 (caso 2, SO3401). El verificador de citas encontró un hallazgo
    de severidad ALTA —«el dictamen afirma lo que dice un documento clínico y
    no se leyó ningún soporte»— y el dictamen salió sin sello verde… pero
    tampoco bloqueado, y el recuadro remataba con «el gestor decide si corrige
    o ignora — esto es solo orientativo». Un hallazgo que el propio motor
    llama GRAVE no puede quedar en consejo.
    """
    motivos: list[str] = []
    if dictamen:
        up = dictamen.upper()
        motivos += [motivo for marca, motivo in _MARCAS_DE_BLOQUEO if marca in up]
    if isinstance(verificacion_citas, dict):
        graves = [
            i
            for i in (verificacion_citas.get("issues") or [])
            if isinstance(i, dict) and str(i.get("severidad", "")).upper() == "ALTA"
        ]
        if graves:
            cuantos = len(graves)
            motivos.append(
                f"{cuantos} hallazgo(s) GRAVE(S) en la revisión de citas"
                if cuantos > 1
                else "Un hallazgo GRAVE en la revisión de citas"
            )
    # Sin duplicados y en el orden en que se encontraron.
    vistos: list[str] = []
    for m in motivos:
        if m not in vistos:
            vistos.append(m)
    return vistos


def _avisos_de_soportes_no_leidos(
    dictamen: str, tiene_soportes: bool, texto_soportes: str
) -> tuple[bool, list[str]]:
    """Cuál de los dos avisos de soportes va. UNO, nunca los dos.

    Devuelve `(aviso_de_cero_soportes, documentos_afirmados_sin_respaldo)`.

    Casos 2, 3 y 5 de la prueba: sin un solo PDF adjunto salían a la vez «no
    se le adjuntó ningún soporte» y, dos renglones abajo, «SÍ se adjuntaron
    soportes, pero ninguno de ese tipo». El segundo se calculaba contra un
    texto de soportes vacío, así que TODO le parecía faltante. Con cero
    soportes, el aviso es el de cero soportes; la revisión por tipo de
    documento solo tiene sentido cuando hubo algo que leer.
    """
    # 30-09-2026 (batería de prueba): se lee SOLO lo que se radica. Leyendo el
    # dictamen entero, en 12 de los 17 escritos que quedaron NO LISTO por este
    # aviso la frase venía del propio motor —el recuadro «LÉALO COMO EL AUDITOR
    # DE LA ENTIDAD» dice «si el dictamen dice que la historia clínica registra
    # algo…»—, no del escrito. Sin el bloque de argumentación a la vista, el
    # dictamen sin los avisos del motor, como en los demás frenos.
    from app.services.dictamen_secciones import argumentacion_html

    escrito = argumentacion_html(dictamen) or _sin_la_voz_del_motor(dictamen or "")
    if not tiene_soportes:
        return _afirma_hechos_clinicos_sin_soporte(escrito, False), []
    return False, _familias_afirmadas_sin_respaldo(escrito, texto_soportes or "")


# ── Ronda 14 (Bug L): normalizar dictamen "TODO EN MAYÚSCULAS" ──
# Yesid lo señaló múltiples veces como antitécnico: dictámenes oficiales
# salen 100% en mayúsculas, lo que le saca pinta jurídica y comunica
# "documento generado por plantilla automática sin revisión humana". La
# IA hereda esto del estilo de los anti-patrones del prompt. Esta red
# detecta párrafos donde más del 60% de las letras alfabéticas son
# UPPERCASE y los normaliza a sentence case institucional, conservando:
#   - Siglas conocidas (HUS, EPS, ARL, NIT, CUM, CUPS, UVB, IPS, ESE,
#     SuperSalud, MinSalud, INVIMA, ADRES, FOSYGA, POS, PBS, FFMM)
#   - Nombres canónicos de entidades (FAMISANAR, COMPENSAR, COOSALUD,
#     SANITAS, FOMAG, DMBUG, etc.)
#   - Códigos de norma (LEY, DECRETO, RESOLUCIÓN seguidos de número)
#   - Códigos CUPS/glosa (TA0201, SO0501, FMQ2123, etc.)
#   - Inicio de oración (mayúscula tras . ! ?)

_SIGLAS_CONSERVAR_UPPER = frozenset(
    {
        "HUS",
        "ESE",
        "EPS",
        "ARL",
        "ARLs",
        "IPS",
        "NIT",
        "CUM",
        "CUPS",
        "UVB",
        "SMLV",
        "SMDLV",
        "UCI",
        "UCIN",
        "POS",
        "PBS",
        "PBSC",
        "INVIMA",
        "ADRES",
        "FOSYGA",
        "SOAT",
        "SOGCS",
        "MIPRES",
        "FURAT",
        "OMS",
        "OPS",
        "FFMM",
        "FAC",
        "MEBUG",
        "DMBUG",
        "PPL",
        "ARP",
        "ARS",
        "EAPB",
        "EPS-S",
        "EPS-C",
        "CIE",
        "CIE-10",
        "CIE10",
        "RIPS",
        "FEV",
        "CUFE",
        "DIAN",
        "MinSalud",
        "SuperSalud",
        "MinHacienda",
        "ICBF",
        # Famosas EPS / pagadoras canónicas
        "FAMISANAR",
        "COMPENSAR",
        "COOSALUD",
        "SANITAS",
        "FOMAG",
        "ECOOPSOS",
        "EMSSANAR",
        "CAPRESOCA",
        "DUSAKAWI",
        "PIJAOS",
        "MALLAMAS",
        "POSITIVA",
        "AURORA",
        "MEDIMÁS",
        "MEDIMAS",
        "SURA",
        "BOLÍVAR",
        "BOLIVAR",
        "MAPFRE",
        "LIBERTY",
        # Normas comúnmente referenciadas
        "RCP",
        "DNR",
        "DVA",
        "CTC",
        "GPC",
        "OMS",
        "TEC",
        "TEA",
        "TEVAR",
        "EVAR",
        "USPEC",
        "INPEC",
    }
)
# Tokens que ya parecen siglas reales (todo upper, 2-6 chars, sin tilde),
# o códigos alfanuméricos típicos de salud (TA0201, FMQ2123) — preservar.
_RE_SIGLA_O_CODIGO = re.compile(r"^[A-Z]{2,6}$|^[A-Z]{1,4}\d{2,7}[A-Z]?$|^[A-Z]\d{4,7}-?\d?$")
_RE_NUMERO_NORMA = re.compile(r"^\d{1,5}/\d{4}$|^\d{1,5}-\d{2,4}$|^\d+°$|^\d+º$")
_RE_PALABRA_SOLO_LETRAS = re.compile(r"^[A-ZÁÉÍÓÚÑÜ]+$")


def _es_sigla_o_codigo(palabra: str) -> bool:
    """Devuelve True si la palabra debe conservar su uppercase original."""
    if not palabra:
        return False
    # Tokens con dígitos = código, conservar
    if any(c.isdigit() for c in palabra):
        return True
    p = palabra.strip(".,;:¿?¡!()[]{}\"'»«")
    if not p:
        return False
    return p in _SIGLAS_CONSERVAR_UPPER or _RE_SIGLA_O_CODIGO.match(p) is not None


# Detector simple de HTML estructural — si el texto está envuelto en
# <table>/<div>/<span> con atributos de estilo, NO normalizar el texto.
# El generador de HTML del dictamen ya controla el case de tags, headers
# de tabla, etiquetas y nombres de contrato (Bug detectado en ronda 17:
# el sanitizer convertía S-13-1-03-1-04958 → s-13-1-03-1-04958 y
# <TH>CÓDIGO GLOSA</TH> → <th>código glosa</th>, rompiendo el render).
_RE_HTML_ESTRUCTURAL = re.compile(
    r"<table\b|<div\s+style=|<span\s+style=|<th\s+style=|<td\s+style=",
    re.IGNORECASE,
)

# Códigos hifenados de contrato/normativa que el sanitizer NO debe lowercase.
# Ej: S-13-1-03-1-04958, F-2024-001, T-553/2024, RES-456, AU-301.
# Pattern: 1-3 mayúsculas iniciales + hífen/slash + alfanumérico (≥4 chars).
_RE_CODIGO_HIFENADO = re.compile(r"\b[A-Z]{1,4}(?:[\-/][A-Z0-9]+){2,}\b")


# ════════════════════════════════════════════════════════════════════
# MEJORA #3 — Salida estructurada incremental (jun-2026)
#
# El LLM emite, DESPUÉS de </argumento> y como último bloque, un objeto
# JSON delimitado por <CAMPOS_ESTRUCTURADOS>{...}</CAMPOS_ESTRUCTURADOS>
# con los 6 campos críticos. El motor:
#   1. lo PARSEA tolerante (_parsear_campos_estructurados),
#   2. lo CRUZA contra los valores deterministas (_validar_campos_estructurados),
#   3. cuando coinciden, marca que se pueden SALTAR los sanitizers frágiles
#      de ese campo (defensa en profundidad: el cuerpo narrativo siempre
#      se sanea).
# Si el bloque falta o está roto → degradación elegante (None → pipeline
# de texto+sanitizers intacto). El bloque se ELIMINA del texto antes de
# extraer <argumento> para que jamás contamine el dictamen radicable.
# Todo detrás del flag settings.glosa_campos_estructurados (default OFF).
# ════════════════════════════════════════════════════════════════════

# Tag específico y largo para no colisionar con el contrato XML ni con
# texto del dictamen. Captura con o sin tag de cierre (truncamiento).
_RE_CAMPOS_ESTRUCTURADOS = re.compile(
    r"<CAMPOS_ESTRUCTURADOS>\s*(\{.*?\})\s*</CAMPOS_ESTRUCTURADOS>",
    re.DOTALL | re.IGNORECASE,
)
# Fallback: tag de apertura sin cierre (max_tokens cortó la respuesta),
# toma hasta la última llave de cierre del objeto.
_RE_CAMPOS_ESTRUCTURADOS_SIN_CIERRE = re.compile(
    r"<CAMPOS_ESTRUCTURADOS>\s*(\{.*\})",
    re.DOTALL | re.IGNORECASE,
)
# Para borrar el bloque del texto (con o sin cierre) antes del wrap HTML.
_RE_CAMPOS_ESTRUCTURADOS_BORRAR = re.compile(
    r"<CAMPOS_ESTRUCTURADOS>.*?(?:</CAMPOS_ESTRUCTURADOS>|$)",
    re.DOTALL | re.IGNORECASE,
)

# Las 6 claves del contrato estructurado.
_CLAVES_CAMPOS_ESTRUCTURADOS = (
    "eps_efectiva",
    "servicio_objetado",
    "contrato_citado",
    "clausulas_respondidas",
    "sancion_rechazada",
    "subconceptos_refutados",
)


def _limpiar_bloque_campos_estructurados(texto: str) -> str:
    """Elimina el bloque <CAMPOS_ESTRUCTURADOS>{...} del texto.

    Se llama SIEMPRE (flag ON u OFF) antes de extraer <argumento> y de
    cualquier wrap HTML, para garantizar que el bloque jamás aparezca en
    el dictamen radicable. Si el bloque no existe → no-op.
    """
    if not texto or "CAMPOS_ESTRUCTURADOS" not in texto.upper():
        return texto
    return _RE_CAMPOS_ESTRUCTURADOS_BORRAR.sub("", texto).strip()


# 25-09-2026 (AU0602 de la HUS0000538275, GL-4643). La IA escribe a veces el
# guion Unicode 2011 («guion que no parte renglón») o el 2010: «CLÁUSULA
# ANTI‑REBATIMIENTO», «440‑DIGSA/DMBUG‑2025». Las limpiezas buscan el guion
# normal, y con el otro no ven nada: la cláusula anti-rebatimiento inventada
# llegó entera al papel. Se convierte una sola vez, donde entra la respuesta de
# la IA, y no en cada limpieza. Las rayas (— –) no se tocan: son otro signo.
_GUIONES_RAROS = str.maketrans({"‐": "-", "‑": "-"})


def _con_guiones_normales(texto: str) -> str:
    """El guion Unicode 2010/2011 que escribe la IA, como guion normal."""
    return texto.translate(_GUIONES_RAROS) if texto else texto


def _cast_bool_tolerante(v) -> bool | None:
    """Castea a bool tolerando 'true'/'si'/'1' y variantes. None si no se puede."""
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return bool(v)
    if isinstance(v, str):
        s = v.strip().lower()
        if s in ("true", "si", "sí", "1", "verdadero", "yes"):
            return True
        if s in ("false", "no", "0", "falso"):
            return False
    return None


def _cast_lista_ints_tolerante(v) -> list[int] | None:
    """Castea a lista de enteros tolerando strings ('24'), floats y mezcla.
    None si el tipo es completamente inesperado (no lista)."""
    if not isinstance(v, list):
        return None
    out: list[int] = []
    for item in v:
        if isinstance(item, bool):
            continue
        if isinstance(item, int):
            out.append(item)
        elif isinstance(item, float):
            out.append(int(item))
        elif isinstance(item, str):
            m = re.search(r"\d+", item)
            if m:
                out.append(int(m.group()))
    return out


def _cast_lista_strs_tolerante(v) -> list[str] | None:
    """Castea a lista de strings no vacíos. None si no es lista."""
    if not isinstance(v, list):
        return None
    out: list[str] = []
    for item in v:
        if isinstance(item, str) and item.strip():
            out.append(item.strip())
        elif isinstance(item, (int, float)) and not isinstance(item, bool):
            out.append(str(item))
    return out


def _parsear_campos_estructurados(res_ia: str) -> dict | None:
    """Extrae y parsea el bloque <CAMPOS_ESTRUCTURADOS>{...} del texto crudo.

    Devuelve un dict normalizado campo-por-campo (cast tolerante de tipos)
    o None si no hay bloque o el JSON es irreparable (degradación elegante).
    NUNCA un campo malformado invalida el dict completo: el campo que no
    valide se pone en None individualmente.
    """
    if not res_ia or "CAMPOS_ESTRUCTURADOS" not in res_ia.upper():
        return None

    m = _RE_CAMPOS_ESTRUCTURADOS.search(res_ia)
    if not m:
        # Fallback: tag sin cierre por truncamiento.
        m = _RE_CAMPOS_ESTRUCTURADOS_SIN_CIERRE.search(res_ia)
    if not m:
        return None

    bloque = m.group(1).strip()

    datos = None
    try:
        datos = json.loads(bloque)
    except (json.JSONDecodeError, ValueError):
        # Segundo intento: reparar comillas tipográficas y comas colgantes.
        reparado = bloque.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
        reparado = re.sub(r",\s*([}\]])", r"\1", reparado)
        try:
            datos = json.loads(reparado)
        except (json.JSONDecodeError, ValueError):
            return None

    if not isinstance(datos, dict):
        return None

    # Normalización tolerante campo-por-campo. Cada campo inválido → None.
    out: dict = {}

    eps = datos.get("eps_efectiva")
    out["eps_efectiva"] = eps.strip() if isinstance(eps, str) and eps.strip() else None

    serv = datos.get("servicio_objetado")
    out["servicio_objetado"] = serv.strip() if isinstance(serv, str) and serv.strip() else None

    contrato = datos.get("contrato_citado")
    out["contrato_citado"] = (
        contrato.strip() if isinstance(contrato, str) and contrato.strip() else None
    )

    out["clausulas_respondidas"] = _cast_lista_ints_tolerante(datos.get("clausulas_respondidas"))
    out["sancion_rechazada"] = _cast_bool_tolerante(datos.get("sancion_rechazada"))
    out["subconceptos_refutados"] = _cast_lista_strs_tolerante(datos.get("subconceptos_refutados"))

    return out


def _normalizar_eps_para_match(eps: str) -> str:
    """Normaliza un nombre de EPS para comparación: sin tildes, mayúsculas,
    sin sufijos genéricos (EPS, EPS-S, S.A.S, etc.), sin espacios extra."""
    if not eps:
        return ""
    s = eps.upper().strip()
    # Quitar tildes
    for a, b in (("Á", "A"), ("É", "E"), ("Í", "I"), ("Ó", "O"), ("Ú", "U"), ("Ñ", "N")):
        s = s.replace(a, b)
    # Quitar sufijos/ruido institucional
    s = re.sub(r"\b(EPS-?S?|EPSS|S\.?A\.?S?\.?|SA|LTDA|CCF|EAPB)\b", " ", s)
    s = re.sub(r"[^A-Z0-9 ]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


# EPS genéricas de dropdown que NO sirven como ancla determinista.
_EPS_GENERICAS_NO_ANCLA = {
    "",
    "OTRA",
    "OTRA SIN DEFINIR",
    "SIN DEFINIR",
    "NO DEFINIDA",
    "DISPENSARIO MEDICO",
}


def _validar_campos_estructurados(
    campos_llm: dict | None,
    deterministas: dict,
    *,
    multi_codigo: bool = False,
) -> dict:
    """Cruza el JSON del LLM contra los valores DETERMINISTAS y decide qué
    sanitizers se pueden saltar.

    Args:
        campos_llm: salida de _parsear_campos_estructurados (o None).
        deterministas: dict con las claves disponibles calculadas pre/post-LLM:
            'eps_efectiva' (str, resuelta por resolver_eps_efectiva),
            'contrato_citado' (str|None, del catálogo/glosa),
            'subconceptos' (list[str]),
            'sancion_detectada' (bool),
            'servicio_valido' (bool — si servicio_objetado del LLM no es placeholder).
        multi_codigo: si True, NUNCA se saltan sanitizers (un único bloque no
            representa N secciones).

    Returns:
        {
          'campos_finales': dict — valores finales (determinista como verdad),
          'saltar': set[str] — campos cuyos sanitizers se pueden omitir,
          'divergencias': list[str] — telemetría LLM-vs-determinista.
        }
    """
    saltar: set[str] = set()
    divergencias: list[str] = []
    campos_finales: dict = dict(campos_llm) if campos_llm else {}

    if not campos_llm:
        return {"campos_finales": campos_finales, "saltar": saltar, "divergencias": divergencias}

    det_eps = (deterministas.get("eps_efectiva") or "").strip()
    det_eps_norm = _normalizar_eps_para_match(det_eps)
    eps_es_ancla = det_eps_norm and det_eps.upper().strip() not in _EPS_GENERICAS_NO_ANCLA

    # ── EPS ──────────────────────────────────────────────────────────
    eps_llm = campos_llm.get("eps_efectiva")
    if eps_llm and eps_es_ancla:
        if _normalizar_eps_para_match(eps_llm) == det_eps_norm:
            # El LLM confirmó la EPS determinista → no inventó nada.
            if not multi_codigo:
                saltar.add("eps")
        else:
            divergencias.append(f"eps: llm={eps_llm!r} != det={det_eps!r}")
    # La verdad SIEMPRE es la determinista.
    if eps_es_ancla:
        campos_finales["eps_efectiva"] = det_eps

    # ── Contrato ─────────────────────────────────────────────────────
    contrato_llm = campos_llm.get("contrato_citado")
    det_contrato = (deterministas.get("contrato_citado") or "").strip()
    if det_contrato:
        if contrato_llm and contrato_llm.strip().upper() == det_contrato.upper():
            if not multi_codigo:
                saltar.add("contrato")
        elif contrato_llm and contrato_llm.strip().upper() != det_contrato.upper():
            divergencias.append(f"contrato: llm={contrato_llm!r} != det={det_contrato!r}")
        campos_finales["contrato_citado"] = det_contrato

    # ── Servicio ─────────────────────────────────────────────────────
    # Sin fuente determinista canónica fuerte: se usa el del LLM SOLO si
    # pasa validación de forma (no-placeholder), si no, sanitizer.
    if deterministas.get("servicio_valido") and campos_llm.get("servicio_objetado"):
        if not multi_codigo:
            saltar.add("servicio")

    # ── Sanción ──────────────────────────────────────────────────────
    # NO se salta nunca el sanitizer (es generación de contenido legal).
    # Solo telemetría de divergencia.
    sancion_llm = campos_llm.get("sancion_rechazada")
    sancion_det = bool(deterministas.get("sancion_detectada"))
    if sancion_det and sancion_llm is False:
        divergencias.append("sancion: detectada pero llm dice no-rechazada")

    # ── Sub-conceptos ────────────────────────────────────────────────
    det_subs = deterministas.get("subconceptos") or []
    subs_llm = campos_llm.get("subconceptos_refutados") or []
    if det_subs and len(subs_llm) < len(det_subs):
        divergencias.append(f"subconceptos: llm refutó {len(subs_llm)}/{len(det_subs)}")

    return {
        "campos_finales": campos_finales,
        "saltar": saltar,
        "divergencias": divergencias,
    }


def _instruccion_campos_estructurados() -> str:
    """Instrucción (nivel system) para que la IA emita el bloque estructurado
    al FINAL de su respuesta, ADEMÁS del envelope XML. Mejora #3.

    Solo se concatena al system prompt cuando el flag está ON — no se hornea
    en la constante SYSTEM_BASE para no alterar el prompt en modo OFF.
    """
    return (
        "\n\n═══ BLOQUE DE CONFIRMACIÓN ESTRUCTURADA (OBLIGATORIO) ═══\n"
        "DESPUÉS de cerrar </argumento>, y como ÚLTIMO elemento de tu "
        "respuesta, emite EXACTAMENTE este bloque con los datos REALES del "
        "caso (NO lo metas dentro de <argumento>):\n"
        "<CAMPOS_ESTRUCTURADOS>\n"
        "{\n"
        '  "eps_efectiva": "<nombre real de la EPS pagadora>",\n'
        '  "servicio_objetado": "<servicio/procedimiento real, sin placeholders>",\n'
        '  "contrato_citado": "<código CTR-... completo, o SIN CONTRATO PACTADO>",\n'
        '  "clausulas_respondidas": [<números de cláusula que refutaste>],\n'
        '  "sancion_rechazada": <true si la glosa aplica sanción y la rechazaste; si no, false>,\n'
        '  "subconceptos_refutados": ["<id corto de cada sub-concepto atendido>"]\n'
        "}\n"
        "</CAMPOS_ESTRUCTURADOS>\n"
        "Este bloque es ADICIONAL al XML y al <argumento>; NO los reemplaza. "
        "Usa SOLO datos reales del caso; está PROHIBIDO inventar EPS, "
        "contratos o CUPS. Si un dato no existe, deja el campo vacío "
        '("" o []), nunca lo inventes.\n'
    )


def _bloque_campos_a_confirmar(eps: str, contrato: str | None, subconceptos: list) -> str:
    """Bloque (nivel user) con los valores DETERMINISTAS que la IA debe
    copiar/confirmar en el JSON estructurado. Mejora #3.

    Le da a la IA los valores ya resueltos por el motor (EPS efectiva,
    contrato del catálogo, sub-conceptos detectados) para que los CONFIRME
    en vez de re-derivarlos (y arriesgarse a alucinar).
    """
    partes = ["\n\n═══ CAMPOS A CONFIRMAR EN EL BLOQUE ESTRUCTURADO ═══"]
    if eps and eps.strip():
        partes.append(f"- eps_efectiva DEBE ser exactamente: {eps.strip()}")
    if contrato:
        partes.append(f"- contrato_citado DEBE ser exactamente: {contrato}")
    if subconceptos:
        ids = ", ".join(str(s.get("id", s) if isinstance(s, dict) else s) for s in subconceptos)
        partes.append(f"- subconceptos_refutados DEBE cubrir cada uno de: {ids}")
    partes.append("Copia estos valores exactos en el JSON estructurado; no los cambies.")
    return "\n".join(partes) + "\n"


def _normalizar_mayusculas_sostenidas(texto: str, umbral_pct: float = 0.45) -> str:
    """RETIRADO el 05-08-2026: devuelve el texto tal cual.

    Bajaba a «sentence case» todo dictamen que viniera en mayúsculas
    sostenidas. Era una decisión de estilo de la ronda 17, y el dueño del
    sistema decidió lo contrario: **el dictamen se radica en MAYÚSCULAS**,
    como lo escribe el hospital desde siempre. Eso ahora lo garantiza
    a_mayusculas_html() dentro de _generar_dictamen_html.

    Además hacía daño: al bajar el texto, un marcador crudo `[ENTIDAD]`
    quedaba `[Entidad]`, y el relleno de marcadores —que solo reconoce
    MAYÚSCULAS entre corchetes— dejaba de verlo. El marcador llegaba
    entero al documento que sale a la EPS. Se descubrió el 05-08-2026 al
    forzar las mayúsculas: el defecto llevaba meses tapado por el propio
    lowercase.

    Se conserva la función —no el comportamiento— porque la llaman tres
    sitios y hay pruebas que la nombran. Cuando no quede ninguna
    referencia, se borra.
    """
    return texto


def _normalizar_mayusculas_sostenidas_legacy(texto: str, umbral_pct: float = 0.45) -> str:
    """Convierte texto en MAYÚSCULAS sostenidas a sentence case institucional.

    Estrategia:
      1. Si el texto contiene HTML estructural (tags <table>, <div style=>,
         etc.), no se toca — el HTML ya viene del generador del dictamen
         con el case correcto en headers, atributos y nombres de contrato.
         Bug ronda 17 (26-jun-2026): el sanitizer lowercase HTML y
         convertía códigos como "S-13-1-03-1-04958" a "s-13-..." rompiendo
         test_optimizaciones_tokens y test_multi_codigo. La normalización
         de mayúsculas correcta es sobre el ARGUMENTO antes de envolverlo
         en HTML, no sobre el HTML ensamblado.
      2. Si el texto plano completo tiene < umbral_pct de letras en
         uppercase, no se toca (probablemente ya está bien formateado).
      3. Si supera el umbral, se divide en oraciones (por . ! ?) y cada
         oración se normaliza: primer carácter alfabético en uppercase,
         resto en lowercase EXCEPTO siglas conocidas y códigos.
      4. Después de la conversión, se restauran las siglas y códigos
         hifenados a uppercase exacto si quedaron en lowercase.
    """
    if not texto:
        return texto
    # Skip: si tiene HTML estructural, no es texto plano. El sanitizer no
    # aplica acá — el HTML ya viene con el case correcto del generador.
    if _RE_HTML_ESTRUCTURAL.search(texto):
        return texto
    # Calcular porcentaje de uppercase en letras alfabéticas
    letras_alfa = [c for c in texto if c.isalpha()]
    if not letras_alfa:
        return texto
    pct_upper = sum(1 for c in letras_alfa if c.isupper()) / len(letras_alfa)
    if pct_upper < umbral_pct:
        return texto

    # ── Preserve códigos hifenados antes del lowercase global ──
    # Reemplazamos cada match por un placeholder único y restauramos al
    # final. Esto evita que "S-13-1-03-1-04958" pase a lowercase.
    codigos_preservados: list[str] = []

    def _reserve(m: re.Match[str]) -> str:
        codigos_preservados.append(m.group(0))
        return f"\x00CODHIF{len(codigos_preservados) - 1}\x00"

    nuevo = _RE_CODIGO_HIFENADO.sub(_reserve, texto)

    # 1) Lowercase global
    nuevo = nuevo.lower()
    # 2) Capitalizar tras inicio de oración (., !, ?, salto de línea, " " al inicio)
    nuevo = re.sub(
        r"(^|[\.!?\n]\s*)([a-záéíóúñü])",
        lambda m: m.group(1) + m.group(2).upper(),
        nuevo,
    )

    # 3) Restaurar siglas conocidas: word-by-word
    def _restaurar(match: re.Match[str]) -> str:
        palabra = match.group(0)
        upper = palabra.upper()
        if upper in _SIGLAS_CONSERVAR_UPPER:
            return upper
        return palabra

    nuevo = re.sub(r"\b\w+\b", _restaurar, nuevo)
    # 4) Conservar uppercase en códigos alfanuméricos (TA0201, FMQ2123)
    nuevo = re.sub(
        r"\b([a-z]{1,4}\d{2,7}[a-z]?)\b",
        lambda m: m.group(1).upper(),
        nuevo,
    )
    # 5) "Ley", "Decreto", "Resolución" + número se conservan tal cual:
    # la regla 2 ya capitalizó la inicial; nada extra.

    # 6) Restaurar códigos hifenados originales (S-13-..., T-553/2024, etc.)
    for i, codigo in enumerate(codigos_preservados):
        nuevo = nuevo.replace(f"\x00codhif{i}\x00", codigo)
        nuevo = nuevo.replace(f"\x00CODHIF{i}\x00", codigo)

    logger.info(
        f"[MAYUSCULAS-NORMALIZADAS] dictamen normalizado a sentence case "
        f"(antes: {pct_upper:.0%} mayúsculas, códigos preservados: "
        f"{len(codigos_preservados)})"
    )
    return nuevo


# Artículo repetido que deja un reemplazo: «DE LA LA NORMATIVA», «EL EL
# PROCEDIMIENTO». Se conserva el primero (con su caja) y se borra el segundo.
# En español ningún par de estos se repite legítimamente.
_RE_ARTICULO_DUPLICADO = re.compile(
    r"\b(LA|EL|LOS|LAS|UNA|UN)\s+\1\s+",
    re.IGNORECASE,
)


# Los reemplazos que van solos —sin un artículo delante que la limpieza de
# abajo tenga que reconocer en minúscula— y que por eso pueden ir en la caja
# del párrafo donde caen.
_REEMPLAZOS_CON_LA_CAJA_DEL_PARRAFO = frozenset({"glosa aplicada", "código de la glosa aplicada"})


def _neutralizar_alucinaciones_prompt(texto: str) -> str:
    """Limpia placeholders que la IA copia de los ejemplos del prompt.

    Patrones detectados en dictamenes reales del 18-jun (Llama 4 Scout):
      $100.000 / $1.000.000 / CUPS 1234 / GLOSA 12345 /
      Resolución 2641 de 2024 / historia clínica N° 1234567 /
      10 DE ENERO DE 2023.

    Las reglas del system prompt fueron reescritas para no mostrarlos como
    ejemplos; esta red es la última malla de seguridad.
    """
    if not texto:
        return texto
    resultado = texto
    n_total = 0
    for pat, reemplazo in _PATRONES_ALUCINADOS_PROMPT:
        if reemplazo in _REEMPLAZOS_CON_LA_CAJA_DEL_PARRAFO:
            # 06-10-2026 (HUS0000468334): «ESE HUS NO ACEPTA LA glosa aplicada».
            # La regla de la ronda 10: lo que el motor inserta respeta las
            # mayúsculas del párrafo donde cae.
            def _con_la_caja(m: "re.Match[str]", _r: str = reemplazo) -> str:
                return _r.upper() if _el_parrafo_va_en_mayusculas(m.string, m.start()) else _r

            nuevo, n = pat.subn(_con_la_caja, resultado)
        else:
            nuevo, n = pat.subn(reemplazo, resultado)
        if n:
            n_total += n
            resultado = nuevo
    if n_total:
        # Limpieza gramatical: el reemplazo puede dejar artículos duplicados.
        #
        # 15-09-2026. Esto solo miraba «LA la» y «EL el» —mayúscula seguida de
        # minúscula—, y los dictámenes van en MAYÚSCULAS SOSTENIDAS. Por eso en
        # la tanda del 14-09 la glosa #2761 del Dispensario salió con
        # «EN VIRTUD DE LA LA NORMATIVA VIGENTE APLICABLE, DE LA LA NORMATIVA
        # VIGENTE APLICABLE»: el reemplazo entra empezando por su propio
        # artículo y el de la frase original quedaba delante. Ahora se limpia
        # sin importar la caja, conservando la del primero.
        resultado = _RE_ARTICULO_DUPLICADO.sub(r"\1 ", resultado)
        resultado = _colapsar_repeticiones(resultado, _FRASES_DE_RELLENO)
        logger.warning(
            f"[ALUCINACIONES-PROMPT] {n_total} placeholder(s) del prompt "
            "($100.000, CUPS 1234, GLOSA 12345, Res. 2641/2024) neutralizado(s)."
        )
    return resultado


# ── Cuando el mismo remiendo sale tres veces seguidas ────────────────────
# 15-09-2026 (mesa de pruebas, tanda 3). La glosa #2694 del Dispensario salió
# con «…Y DE ACUERDO CON LA NORMATIVA VIGENTE APLICABLE, LA NORMATIVA VIGENTE
# APLICABLE, Y LA NORMATIVA VIGENTE APLICABLE, SE SOLICITA…». No era un error
# del modelo: el modelo había citado tres normas distintas con su texto
# entrecomillado inventado, y la red las tapó a las tres con la MISMA frase
# neutra, una detrás de otra. El lector de la entidad no ve una red de
# seguridad; ve un escrito que repite tres veces lo mismo y deja de tomarlo en
# serio. Cuando la frase de relleno queda enumerada consigo misma, se deja una.
_CONECTORES_DE_ENUMERACION = (
    r"\s*(?:[,;]\s*)?(?:Y\s+|E\s+)?"
    r"(?:DE\s+ACUERDO\s+CON\s+|CONFORME\s+A\s+|EN\s+VIRTUD\s+DE\s+|"
    r"DE\s+|DEL\s+|EN\s+|CON\s+|A\s+|POR\s+|SEG[\u00daU]N\s+)?"
)


def _colapsar_repeticiones(texto: str, frases: "tuple[str, ...]") -> str:
    """Deja una sola vez la frase de relleno que quedó enumerada consigo misma.

    Solo actúa sobre las frases que el propio motor inyecta como reemplazo:
    nunca sobre lo que escribió el modelo. Repetir «LA NORMATIVA VIGENTE
    APLICABLE» tres veces no agrega nada y sí le quita seriedad al escrito.
    """
    if not texto:
        return texto
    resultado = texto
    for frase in frases:
        f = r"\s+".join(re.escape(x) for x in frase.split())
        pat = re.compile(rf"(?:{f})(?:{_CONECTORES_DE_ENUMERACION}(?:{f}))+", re.IGNORECASE)
        nuevo, n = pat.subn(frase, resultado)
        if n:
            logger.warning(
                f"[RELLENO-REPETIDO] «{frase[:40]}…» salía enumerada consigo "
                f"misma {n} vez(ces); se dejó una sola."
            )
            resultado = nuevo
    return resultado


# Las frases de relleno que inyectan las redes. Se sacan de las propias tablas
# para que, si mañana se agrega un remiendo nuevo, quede cubierto sin tocar
# esto. Solo las largas: una de dos palabras podría repetirse con sentido.
_FRASES_DE_RELLENO = tuple(
    sorted(
        {
            r
            for _, r in (*_PATRONES_ALUCINADOS_PROMPT, *_PATRONES_PLACEHOLDERS_TEMPLATE)
            if isinstance(r, str) and len(r) >= 15 and "\\" not in r
        },
        key=len,
        reverse=True,
    )
)


def _neutralizar_placeholders_template(texto: str) -> str:
    """Sustituye placeholders crudos del esqueleto del prompt por frases
    neutras del estilo institucional del HUS. Idempotente: si no hay
    placeholders, devuelve el texto intacto.
    """
    if not texto:
        return texto
    resultado = texto
    n_total = 0
    for pat, reemplazo in _PATRONES_PLACEHOLDERS_TEMPLATE:
        nuevo, n = pat.subn(reemplazo, resultado)
        if n:
            n_total += n
            resultado = nuevo
    if n_total:
        # Limpieza gramatical post-sustitución. Cuando el placeholder
        # estaba precedido de un conector ("CUYO X" → "CUYO el código"),
        # quedan secuencias antinaturales tipo "CUYO el", "AL el", "DE
        # el", "PARA el" duplicado. Eliminamos el conector cuando viene
        # seguido del determinante "el/la" ya inyectado.
        # 15-09-2026 (lote de 22 de la factura HUS0000549506) — ESTA LIMPIEZA SE
        # COMÍA EL «DE». Iba con IGNORECASE, y así «DE LA» entraba como conector
        # «DE» + artículo «LA»: el reemplazo dejaba sólo «LA». En el lote salió
        # «EL LEVANTAMIENTO LA GLOSA», «LA AFIRMACIÓN LA AUDITORÍA», «EL VALOR LA
        # TARIFA», «ART. 10 LA RESOLUCIÓN 3100» y hasta «el anexo 1 la resolución
        # 1885 de 2024» en la tabla de soportes. Un escrito así se lee mal y a la
        # entidad le sobra con eso para no tomárselo en serio.
        #
        # La firma del defecto es el choque de cajas: el conector viene del
        # esqueleto en MAYÚSCULA y el artículo lo inyecta la red en minúscula
        # («CUYO X» → «CUYO el código»). Se exige esa combinación exacta, sin
        # IGNORECASE: así «DE LA GLOSA» —todo en mayúscula, escrito por la IA— y
        # «de la resolución» —todo en minúscula, de la tabla de soportes— quedan
        # los dos intactos, y sólo se limpia el remiendo de la propia red.
        resultado = re.sub(
            r"\b(CUYO|CUYA|EN\s+EL|EN\s+LA|AL|A\s+LA|DEL?|DE\s+LA|PARA\s+EL|"
            r"PARA\s+LA|CON\s+EL|CON\s+LA)\s+(el|la|del|de\s+la)\s+",
            r"\2 ",
            resultado,
        )
        # Dobles redundantes "el el", "la la", "facturado facturado".
        resultado = re.sub(
            r"\b(facturado|el|la|del|de\s+la)\s+\1\b",
            r"\1",
            resultado,
            flags=re.IGNORECASE,
        )
        # "facturado por el valor… consignado…" → frase fluida sin "EL"
        # duplicado tras "POR" cuando el placeholder ya inyectó el "el".
        resultado = re.sub(r"\bPOR\s+EL\s+EL\b", "POR EL", resultado, flags=re.IGNORECASE)
        resultado = _colapsar_repeticiones(resultado, _FRASES_DE_RELLENO)
        logger.warning(
            f"[PLACEHOLDERS-TEMPLATE] {n_total} placeholder(s) del esqueleto "
            "del prompt ($X, CÓDIGO YX, paciente Z, etc.) neutralizado(s)."
        )
    return resultado


# ── Los avisos del motor tienen que verse, sobre todo en papel ───────────
# 26-08-2026. El motor le agrega al dictamen avisos como «⛔ NO RADICAR
# TODAVÍA» o «⚠ REVISAR ANTES DE RADICAR». Viajan como texto plano a propósito,
# para que las mallas los sigan leyendo. Pero el dictamen se radica impreso, y
# un aviso que sale como un renglón más de texto no detiene a nadie.
_PAT_AVISO_DEL_MOTOR = re.compile(
    r"(⛔[^\n]*|⚠ REVISAR ANTES DE RADICAR[^\n]*)",
    re.IGNORECASE,
)


# ── El revisor de citas no debe leer lo que escribió el propio motor ─────
# 15-09-2026 (mesa de pruebas, tanda 3). La glosa #3049 de FAMISANAR salió con
# un HALLAZGO GRAVE —«cita literal falsa»— sobre este texto:
#   «SOAT UVB VIGENTE -5 % (servicios CUPS) / VALOR FIJO (medicamentos y
#    suministros)»
# Esa frase no la escribió la IA: la escribió EL MOTOR, en su propio aviso de
# «el escrito contradice la tarifa pactada», citando entre comillas el contrato
# que él mismo tiene cargado. El revisor de citas corre otra vez al final —
# después de que los avisos ya están pegados al dictamen— y lee el aviso como
# si fuera parte del escrito del hospital.
#
# El daño es doble: el dictamen queda marcado NO RADICABLE por una cita que es
# verdadera, y el gestor aprende a desconfiar del sello. Peor todavía: un
# hallazgo falso tapa a los de verdad, que son los que cuestan plata.
#
# El revisor tiene que leer lo que el hospital le dice a la entidad. Lo que el
# motor le dice al gestor se descuenta antes de revisar.
_MARCADORES_DE_VOZ_DEL_MOTOR = (
    "⛔",
    "⚠",
    "🚨",
    "SIN responder",
    "Entidad pagadora corregida",
    *(marca for marca, _ in _MARCAS_DE_BLOQUEO),
)
_RE_DIV_SIN_ANIDAR = re.compile(
    r"<div\b[^>]*>(?:(?!<div\b|</div>).)*?</div>",
    re.DOTALL | re.IGNORECASE,
)


def _sin_la_voz_del_motor(html: str) -> str:
    """Devuelve el dictamen sin los avisos que el motor le agregó al gestor.

    Solo quita bloques completos que llevan una marca inconfundible del motor
    (⛔, ⚠, 🚨 o el título de una de las marcas de bloqueo). Si no encuentra
    ninguno, devuelve el texto tal cual: nunca recorta el escrito.
    """
    if not html:
        return html

    def _es_del_motor(bloque: str) -> bool:
        return any(m in bloque for m in _MARCADORES_DE_VOZ_DEL_MOTOR)

    # Dos pasadas: los avisos pueden venir uno dentro de otro nivel de <div>.
    limpio = html
    for _ in range(2):
        nuevo = _RE_DIV_SIN_ANIDAR.sub(
            lambda m: "" if _es_del_motor(m.group(0)) else m.group(0), limpio
        )
        if nuevo == limpio:
            break
        limpio = nuevo
    # Los avisos que todavía viajan como texto plano (antes de resaltarlos).
    limpio = "\n".join(
        r for r in limpio.split("\n") if not r.lstrip().startswith(("⛔", "⚠", "🚨"))
    )
    return limpio


def _resaltar_avisos(html: str) -> str:
    """Envuelve los avisos del motor para que se vean en pantalla y en papel."""
    if not html:
        return html

    def _sub(m: "re.Match[str]") -> str:
        return (
            '<div class="aviso-no-radicar" style="display:block;margin:10px 0;padding:10px 12px;'
            "border:2px solid #dc2626;border-radius:6px;background:#fef2f2;color:#7f1d1d;"
            "font-weight:700;font-size:12px;line-height:1.5;-webkit-print-color-adjust:exact;"
            'print-color-adjust:exact;">' + m.group(1) + "</div>"
        )

    return _PAT_AVISO_DEL_MOTOR.sub(_sub, html)


# ── La respuesta «definitiva», por frases enteras ────────────────────────
#
# 17-09-2026. En la factura 555368 el escrito salió diciendo «ADEMÁS, EL
# CONTRATO ESTABLECE QUE LA PRESENTE RESPUESTA ES DEFINITIVA Y NO ADMITE NUEVA
# OBJECIÓN», y en la 548636 lo mismo entrecomillado. Ninguna respuesta de glosa
# es definitiva: la entidad siempre puede ratificar. Y además se lo atribuye a
# un contrato que nadie aportó.
#
# Los patrones de arriba no la cazaban por dos huecos —el sujeto «LA PRESENTE
# RESPUESTA» y la forma «DE CARÁCTER DEFINITIVO»—, pero ensancharlos no sirve:
# son patrones de FRAGMENTO, y al ampliarlos cortaban a mitad de palabra
# («EL CONTRATO ESTABLECE QU ESTAS DISPOSICIONES»). Un escrito mutilado es peor
# que la frase, porque la frase se ve al leer y el recorte no.
#
# Por eso esta red va aparte y borra la FRASE COMPLETA, con el mismo freno de
# siempre: sólo si es corta. Una frase larga lleva argumento adentro.
_PAT_RESPUESTA_DEFINITIVA = re.compile(
    r"(?:ESTA|LA\s+PRESENTE|EL\s+PRESENTE)\s+"
    r"(?:RESPUESTA|COMUNICACI[ÓO]N|DICTAMEN|ESCRITO)"
    r"[^\.\n]{0,60}?"
    r"(?:ES|SER[ÁA]|RESULTA)\s+(?:DE\s+CAR[ÁA]CTER\s+)?(?:DEFINITIV[OA]|INAPELABLE|FINAL)"
    r"|NO\s+ADMITE\s+(?:NUEVA\s+|MAYOR\s+|ULTERIOR\s+|NINGUNA\s+)?"
    r"(?:OBJECI[ÓO]N|REBATIMIENTO|CONTROVERSIA|IMPUGNACI[ÓO]N)",
    re.IGNORECASE,
)
_LARGO_MAXIMO_FRASE_ABSURDA = 300

# 24-09-2026 — dónde termina una frase. Antes sólo se cortaba en «punto y
# espacio», y eso juntaba en una sola «frase» lo que venía pegado:
#   «…SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.» NO ADMITE REBATIMIENTO.
#   …DE LA GLOSA AU0602.</p><p>LA PRESENTE RESPUESTA ES DEFINITIVA.</p>
# y al borrar la frase definitiva se llevaba también la petición de
# levantamiento y una etiqueta del documento. Ahora también se corta tras un
# punto seguido de comilla de cierre, y justo antes de una etiqueta.
#
# Y NO se corta donde el punto es de una abreviatura (segunda revisión
# adversarial, 24-09): «CONFORME AL ART. 168», «LA FACTURA NO. 555368», «A LA
# E.S.E. HOSPITAL». Cortar ahí dejaba sola la cola —«168 DE LA LEY 100 DE 1993,
# TODA VEZ QUE LA PRESENTE RESPUESTA ES DEFINITIVA»—, la red la borraba y la
# petición terminaba en «…CONFORME AL ART.». Son las mismas tres trampas que
# ya conoce `_RE_FIN_ORACION` en `dictamen_postprocesor.py`.
#
# El separador va entre paréntesis para que `split` lo devuelva: al unir los
# pedazos, cada frase queda con el espacio o el salto de párrafo que traía.
_FIN_DE_FRASE = re.compile(
    r"(?:(?<=[\.!?])|(?<=[\.!?][»\"”’']))"
    r"(?<!\.\w\.)"  # el último punto de una sigla: «E.S.E. HOSPITAL»
    r"(?<!\bART\.)(?<!\bARTS\.)(?<!\bNO\.)(?<!\bNUM\.)(?<!\bLIT\.)(?<!\bINC\.)"
    r"(?<!\bPAR\.)(?<!\bDR\.)(?<!\bDRA\.)"
    r"(?!\s*\d)"  # la abreviatura seguida de número: «ART. 168», «NO. 555368»
    r"(\s+|(?=<))",
    re.IGNORECASE,
)

# El freno que faltaba (24-09-2026, lo cazó la revisión adversarial): con el
# corte antes de etiqueta, la ÚLTIMA oración del argumento quedó sola —antes iba
# pegada al resto del documento y el tope de 300 la protegía por accidente—. Y
# esa oración suele ser la petición: «SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA,
# TODA VEZ QUE LA PRESENTE RESPUESTA ES DEFINITIVA». Borrarla entera deja el
# escrito sin lo que se le pide a la entidad. Entre una frase arrogante y un
# escrito sin petición, se queda la frase: la oración no se borra y se anota.
#
# Pero el freno sólo se pone si hace falta (segunda revisión): si la petición
# ya va, a salvo, en OTRA oración, la frase definitiva se va aunque la suya diga
# «LEVANTAMIENTO». Si no, se colaba casi al pie de la letra la de la 555368:
# «…ES DEFINITIVA Y NO ADMITE NUEVA OBJECIÓN, LO QUE HACE PROCEDENTE EL
# LEVANTAMIENTO DE LA GLOSA».
_LLEVA_LA_PETICION = re.compile(r"\bSE\s+SOLICITA\b|\bSOLICITAMOS\b|\bLEVANTAMIENTO\b", re.I)

# La petición misma: «SE SOLICITA [RESPETUOSAMENTE] EL LEVANTAMIENTO [TOTAL]
# DE LA GLOSA [AU0602]». Es lo único del escrito que ninguna red de frases
# recorta. Los patrones de fragmento de arriba se comen hasta 40 letras antes de
# «NO ADMITE REBATIMIENTO», y en la oración de la petición dejaban «…SE SOLICIT»
# o «…DE LA GLOSA AU060» (viene de junio; lo mostró la segunda revisión).
_LA_PETICION = re.compile(
    r"\b(?:SE\s+SOLICITA|SOLICITAMOS)\b[^.<\n]{0,150}?\bLEVANTAMIENTO\b"
    r"(?:\s+(?:TOTAL|[ÍI]NTEGRO))?"
    r"(?:\s+(?:DE\s+LAS?|DEL)\s+(?:GLOSAS?|OBJECI[ÓO]N(?:ES)?)(?:\s+[A-Z]{2}\d{2,4}\b)?)?",
    re.IGNORECASE,
)
_CIERRA_ORACION = re.compile(r"[\.!?][»\"”’']?\s*$")


def _quitar_la_frase_de_la_respuesta_definitiva(texto: str) -> str:
    """Borra entera la frase que declara la respuesta definitiva."""
    if not texto or not _PAT_RESPUESTA_DEFINITIVA.search(texto):
        return texto
    partes = _FIN_DE_FRASE.split(texto)  # frase, separador, frase, …, frase
    frases = partes[0::2]
    candidatas = [
        k
        for k, f in enumerate(frases)
        if _PAT_RESPUESTA_DEFINITIVA.search(f) and len(f) <= _LARGO_MAXIMO_FRASE_ABSURDA
    ]
    if not candidatas:
        logger.info(
            "[FRASE-DEFINITIVA] la declaración de respuesta definitiva va dentro de una "
            "frase larga; no se puede quitar sola sin mutilar el escrito."
        )
        return texto
    peticion_a_salvo = any(
        _LA_PETICION.search(f) for k, f in enumerate(frases) if k not in candidatas
    )
    fuera = 0
    for k in candidatas:
        if not peticion_a_salvo and _LLEVA_LA_PETICION.search(frases[k]):
            logger.warning(
                "[FRASE-DEFINITIVA] la declaración de respuesta definitiva va en la "
                "misma oración que la petición de levantamiento: la oración no se "
                "borra, para no perder la petición. Revísela a mano."
            )
            continue
        fuera += 1
        i = 2 * k
        # Se va el texto, no la estructura: las etiquetas que la frase
        # arrastraba se quedan, o el documento queda con un párrafo abierto.
        partes[i] = "".join(re.findall(r"<[^>]+>", frases[k]))
        # Y se va uno de los dos separadores que la rodeaban, no los dos; si uno
        # es un salto de párrafo, ese se queda.
        antes = partes[i - 1] if i > 0 else ""
        despues = partes[i + 1] if i + 1 < len(partes) else ""
        if antes and not ("\n" in antes and despues and "\n" not in despues):
            partes[i - 1] = ""
        elif despues:
            partes[i + 1] = ""
    if fuera:
        logger.warning(
            f"[FRASE-DEFINITIVA] {fuera} frase(s) sin valor legal retiradas del dictamen."
        )
    return "".join(partes)


def _pasar_los_patrones_de_fragmento(texto: str) -> tuple[str, int]:
    """Los patrones de fragmento, sin partir una palabra por la mitad.

    Sus ventanas son de largo fijo («hasta 40 letras antes») y muchas veces
    empezaban o terminaban a mitad de palabra: «…ESTABLECE QU ESTAS…», «…DE
    LA RESOLUCIÓN 2284 DE 2 OR LA ENTIDAD…». Donde eso pasa, la palabra a
    medias se queda entera: se quita de menos, nunca de más. Y si lo quitado
    se llevaba un salto de párrafo, el salto se devuelve."""
    n_total = 0
    for pat in _PATRONES_FRASES_ABSURDAS:
        trozos, desde = [], 0
        for m in pat.finditer(texto):
            ini, fin = max(m.start(), desde), m.end()
            while ini < fin and ini > 0 and texto[ini - 1].isalnum() and texto[ini].isalnum():
                ini += 1
            while (
                fin > ini and fin < len(texto) and texto[fin - 1].isalnum() and texto[fin].isalnum()
            ):
                fin -= 1
            if fin <= ini:
                continue
            final = re.search(r"\s*$", texto[ini:fin]).group(0)
            if "\n" in final:
                trozos.append(texto[desde:ini].rstrip(" \t") + final.lstrip(" \t"))
            else:
                trozos.append(texto[desde:ini] + " ")
            desde = fin
            n_total += 1
        if trozos:
            texto = "".join(trozos) + texto[desde:]
    return texto, n_total


# ── La autorización por silencio administrativo, sin partir oraciones ──
# 25-08-2026 (GL-131): «LA RESOLUCIÓN 2284 DE 2023, ARTÍCULO 4, QUE OTORGA
# AUTORIZACIÓN POR SILENCIO ADMINISTRATIVO». Verificado contra el PDF oficial de
# MinSalud: el artículo 4 es «Manual Único de Devoluciones, Glosas y Respuestas»
# y la resolución NO menciona el silencio administrativo ni una sola vez. La
# figura no existe para autorizaciones en el SGSSS — la regla 8.undecies del
# prompt ya lo prohibía, pero era solo una instrucción.
#
# 25-09-2026 (AU0601 de la HUS0000538275, GL-4639; texto crudo id 4802). Esos
# dos patrones recortaban una ventana fija —90 letras antes, 140 después— y
# partían la oración: salió «MUESTRA QUE EL DRENAJE DE SILICONA SEGUNDO, …» y
# «LA LEY 1438/2011, ARTÍCULO 57, ESTABLECE EL TÉRMINO DE DIEZ». Ahora se quita
# el TRAMO que lo afirma, nunca un pedazo:
#   - si va en la oración de la petición, DESPUÉS de ella: desde la coma que la
#     sigue hasta el punto («…LEVANTAMIENTO DE LA GLOSA AU0601, TODA VEZ QUE
#     OPERÓ LA AUTORIZACIÓN POR SILENCIO…» → «…DE LA GLOSA AU0601.»);
#   - si no: el tramo entre separadores —el punto, el «;», la viñeta, o el
#     comienzo de la petición con su conector («EN ESE ORDEN DE IDEAS,»)—;
#   - si ese tramo pasa de 300 letras, lleva argumento adentro: no se toca y
#     queda en el registro para revisarlo a mano. (La revisión corta tumbó la
#     versión de la oración entera: se llevaba argumentos completos y dejaba
#     la afirmación cuando iba con la petición.)
_SILENCIO_ADMINISTRATIVO = re.compile(
    r"(?:AUTORIZACI[ÓO]N|APROBACI[ÓO]N)\s+POR\s+SILENCIO", re.IGNORECASE
)
# Dónde se parte una oración en tramos: «;», un salto de renglón, una viñeta.
_SEPARADOR_DE_TRAMO = re.compile(r";|\n|(?<=\s)[-•](?=\s)")
# Una petición que no nombra el «levantamiento» («SE SOLICITA EL PAGO
# ÍNTEGRO…») también se protege (2.ª revisión corta).
# Solo si lo que pide es el pago, el reconocimiento o equivalente: «SOLICITAMOS
# LA AUTORIZACIÓN EL 02-04» o «COMO SE SOLICITA EN LA GLOSA» no son la petición
# (3.ª revisión).
_PIDE_ALGO = re.compile(
    r"\b(?:SE\s+SOLICITA|SOLICITAMOS|SE\s+PIDE|PEDIMOS)\s+(?:RESPETUOSAMENTE\s+)?"
    r"(?:A\s+LA\s+ENTIDAD\s+)?(?:EL|LA|LOS)\s+(?:PAGO|RECONOCIMIENTO|ACEPTACI[ÓO]N|"
    r"DEVOLUCI[ÓO]N|CANCELACI[ÓO]N|LEVANTAMIENTO)",
    re.IGNORECASE,
)
# El conector con que suele abrir la petición; se queda con ella.
_CONECTOR_DE_LA_PETICION = re.compile(
    r"(?:EN\s+ESE\s+ORDEN\s+DE\s+IDEAS|POR\s+LO\s+(?:EXPUESTO|ANTERIOR)|EN\s+CONSECUENCIA|"
    r"EN\s+VIRTUD\s+DE\s+LO\s+(?:EXPUESTO|ANTERIOR))\s*,?\s*$",
    re.IGNORECASE,
)


def _el_tramo_del_silencio(
    texto: str, tapado: str, m: "re.Match[str]"
) -> "tuple[int, int, str] | None":
    """(desde, hasta, reemplazo) del tramo que afirma el silencio, o None."""
    o_ini, o_fin = _limites_de_la_oracion(tapado, m.start(), m.end(), respetar_parrafos=True)
    p = _LA_PETICION.search(texto, o_ini, o_fin) or _PIDE_ALGO.search(texto, o_ini, o_fin)
    if p and m.start() >= p.start():
        if m.start() < p.end():
            return None  # dentro de la petición misma: no se toca
        coma = texto.find(",", p.end(), m.start())
        desde = coma if coma >= 0 else p.end()
        if o_fin - desde > _LARGO_MAXIMO_FRASE_ABSURDA:
            return None
        return desde, o_fin, "."

    def _separa(sep: "re.Match[str]") -> bool:
        # Un « - » solo es viñeta si antes, en la oración, hay dos puntos
        # («RAZONES: - …»); si no, es parte de un código («440 - DIGSA»).
        return sep.group(0) not in "-•" or ":" in tapado[o_ini : sep.start()]

    desde = o_ini
    for sep in _SEPARADOR_DE_TRAMO.finditer(tapado, o_ini, m.start()):
        if _separa(sep):
            desde = sep.start()
    hasta, antes_de_la_peticion = o_fin, False
    if p:
        hasta, antes_de_la_peticion = p.start(), True
        conector = _CONECTOR_DE_LA_PETICION.search(texto, desde, p.start())
        if conector:
            hasta = conector.start()
    sep = next(
        (x for x in _SEPARADOR_DE_TRAMO.finditer(tapado, m.end(), hasta) if _separa(x)), None
    )
    if sep:
        hasta, antes_de_la_peticion = sep.start(), False
        if desde == o_ini:  # primer tramo de la oración: se va con su separador
            hasta = sep.end()
    if hasta - desde > _LARGO_MAXIMO_FRASE_ABSURDA:
        return None
    if antes_de_la_peticion and desde > o_ini:
        # Lo que queda antes de la petición necesita su punto.
        cola = texto[:desde].rstrip()
        return desde, hasta, (" " if cola.endswith((".", ":", ";")) else ". ")
    if desde > o_ini and hasta >= o_fin:
        # El último tramo de la oración se llevaba su punto y pegaba la
        # siguiente (2.ª revisión): el punto se repone.
        return desde, hasta, "."
    return desde, hasta, ""


def _sin_las_afirmaciones_del_silencio(texto: str) -> str:
    """Quita cada tramo que afirma una autorización por silencio administrativo."""
    if not texto or not _SILENCIO_ADMINISTRATIVO.search(texto):
        return texto
    quitados = 0
    for _ in range(20):  # uno por vuelta: al quitar, las posiciones cambian
        tapado = _tapar_los_puntos_de_las_citas(texto)
        corte = next(
            (
                c
                for c in (
                    _el_tramo_del_silencio(texto, tapado, m)
                    for m in _SILENCIO_ADMINISTRATIVO.finditer(texto)
                )
                if c
            ),
            None,
        )
        if not corte:
            break
        desde, hasta, poner = corte
        o_ini, o_fin = _limites_de_la_oracion(tapado, desde, desde, respetar_parrafos=True)
        if desde <= o_ini and hasta >= o_fin and not poner:
            antes, despues = texto[:desde].rstrip(" \t"), texto[hasta:].lstrip(" \t")
            if re.search(r"<br\s*/?>$", antes) and re.match(r"<br\s*/?>", despues):
                # Una viñeta entera: sin dejar un renglón vacío.
                texto = antes + re.sub(r"^<br\s*/?>", "", despues)
            else:
                texto = _quitar_la_oracion(texto, desde, hasta)  # la oración entera
        else:
            # Siempre un espacio entre los dos lados; `_limpiar_espacios` quita el
            # que sobre antes de «;» o «.».
            antes, despues = texto[:desde].rstrip(" \t"), texto[hasta:].lstrip(" \t")
            if poner.strip():
                # El punto repuesto, y un espacio si sigue texto.
                junta = poner.strip() + (" " if despues and despues[0] not in "<\n" else "")
            else:
                junta = "" if antes.endswith(">") or despues.startswith("<") else " "
            texto = antes + junta + despues
        quitados += 1
    if quitados:
        logger.warning(f"[SILENCIO-ADMINISTRATIVO] {quitados} afirmación(es) quitada(s).")
    for m in _SILENCIO_ADMINISTRATIVO.finditer(texto):
        logger.warning(
            "[SILENCIO-ADMINISTRATIVO] afirmación en un tramo largo o dentro de la "
            "petición: se deja. Revísela a mano: "
            f"«{texto[max(0, m.start() - 60) : m.end() + 40]}»"
        )
    return _limpiar_espacios(texto)


def _neutralizar_frases_absurdas(texto: str) -> str:
    """Elimina muletillas arrogantes sin valor legal del dictamen."""
    if not texto:
        return texto
    resultado = _quitar_la_frase_de_la_respuesta_definitiva(texto)
    resultado = _sin_las_afirmaciones_del_silencio(resultado)
    # Los patrones corren en todo lo que NO es la petición. Lo que sigue a una
    # petición, hasta el fin de su oración, va aparte: si el patrón se lleva el
    # punto que la cerraba, se le devuelve.
    n_total = 0
    salida: list[str] = []
    desde, tras_peticion = 0, False
    for m in [*_LA_PETICION.finditer(resultado), None]:
        tramo = resultado[desde : m.start() if m else len(resultado)]
        if tras_peticion:
            fin = _FIN_DE_FRASE.search(tramo)
            cola, resto = (tramo[: fin.start()], tramo[fin.start() :]) if fin else (tramo, "")
            cola_nueva, n = _pasar_los_patrones_de_fragmento(cola)
            if n and _CIERRA_ORACION.search(cola) and not _CIERRA_ORACION.search(cola_nueva):
                cola_nueva = cola_nueva.rstrip() + "."
            resto, n_resto = _pasar_los_patrones_de_fragmento(resto)
            tramo, n = cola_nueva + resto, n + n_resto
        else:
            tramo, n = _pasar_los_patrones_de_fragmento(tramo)
        n_total += n
        salida.append(tramo)
        if m:
            salida.append(m.group(0))
            desde, tras_peticion = m.end(), True
    if n_total:
        resultado = "".join(salida)
        # Limpieza de dobles espacios y "  ." que queden de la eliminación. Sin
        # tocar los saltos de renglón: el argumento se imprime con sus saltos de
        # párrafo (white-space: pre-wrap), y `\s` los juntaba todos en uno.
        resultado = re.sub(r"[ \t]{2,}", " ", resultado)
        resultado = re.sub(r"[ \t]+([\.,;])", r"\1", resultado)
        logger.warning(
            f"[FRASE-ABSURDA] {n_total} frase(s) sin valor legal "
            "neutralizadas en el dictamen final ('no admite rebatimiento', "
            "'cualquier intento improcedente', 'respuesta definitiva')."
        )
    return resultado


# ── Red final: código de glosa coherente (ronda 6, 16-jun-2026 — fix I) ──
# Evidencia caso 9 (FOMAG, DE0101) → "CÓDIGO N/A" en cabecera; caso 12
# (Compensar, CL0801) → "CÓDIGO 12345" inventado; caso 13 (NUEVA EPS,
# TA0201) → "CÓDIGO 118800" (número de factura). Si el dictamen menciona
# explícitamente un "código" distinto del código del input, sustituimos
# por el real o degradamos a "el código de la glosa aplicada".
_PAT_CODIGO_EN_DICTAMEN = re.compile(
    # Ronda 7 (16-jun-2026 — fix M): añadidos códigos cortos (1-3 dígitos
    # puros, e.g. "CÓDIGO 001", "CÓDIGO 12345"). Evidencia caso 12: el
    # dictamen escribió "SOBRE EL CÓDIGO 001" y el regex anterior pedía
    # ≥4 dígitos. Ahora captura también 1-3 dígitos puros.
    # 17-09-2026 — EL `(?![A-Z0-9])` DEL FINAL NO ES ADORNO. Sin él, en
    # «EL CÓDIGO 468013H» el patrón se llevaba sólo «468013», lo daba por
    # número inventado y lo cambiaba por la causal: el dictamen de la
    # factura HUS0000548808 del Dispensario salió diciendo «EL CÓDIGO
    # TA2301H» —un código que no existe en ninguna parte— y justo dentro
    # de la frase que aporta la tarifa institucional, que es el documento
    # que la entidad está pidiendo. Un código partido por la mitad no se
    # juzga: no se toca.
    r"(?:SOBRE\s+EL\s+|CON\s+|DE\s+LA\s+GLOSA\s+|GLOSA\s+)?C[ÓO]DIGO\s+"
    # 05-10-2026 (revisión del arreglo de la HUS0000549506) — Y TAMPOCO EL
    # GUION. «CON CÓDIGO 1982214-2» (la dextrosa del renglón) se leía
    # «1982214», se tomaba por un número inventado y se cambiaba por la
    # causal, que la última milla borraba: quedaba «DEXTROSA AL 10%-2». Un
    # código con sufijo es un código partido si se corta en el guion.
    r"([A-Z]{2}\d{4}|\d{1,8}|N/A|N\.A\.)(?![A-Z0-9-])",
    re.IGNORECASE,
)


def _numero_es_codigo_verificable(codigo: str) -> bool:
    """True si ese número es un código real (CUPS oficial o tarifa propia HUS).

    17-09-2026. La misma lección de `_cups_esta_en_catalogo`, por el otro
    lado: un código que el motor PUEDE verificar nunca se reemplaza por la
    causal de la glosa. 898201 (estudio de coloración básica) y 814712
    (sutura de menisco) son CUPS reales de dígitos puros; sin esta
    comprobación el dictamen los cambiaba por «SO0801» y la entidad
    ratificaba por un código que no le cruza contra su sistema.

    Si el catálogo no carga, se responde True: dejar un número dudoso es
    menos grave que escribir un código que no existe.
    """
    c = (codigo or "").strip().upper()
    if not c:
        return False
    try:
        from app.services.cups_soat_service import descripcion_cups
        from app.services.tarifas_oficiales import buscar_tarifa_propia_hus

        return bool(descripcion_cups(c)) or bool(buscar_tarifa_propia_hus(c))
    except Exception:  # pragma: no cover - sin catálogo no se reemplaza nada
        return True


def _es_mencion_de_la_glosa(m: "re.Match[str]") -> bool:
    """¿Esa mención de _PAT_CODIGO_EN_DICTAMEN nombra el código DE LA GLOSA?

    «LA GLOSA CÓDIGO X», «DE LA GLOSA CÓDIGO X», «LA GLOSA CON CÓDIGO X» sí;
    «CONFORME AL CÓDIGO X», «FACTURADO CON CÓDIGO X» no.
    """
    if re.match(r"(?:DE\s+LA\s+)?GLOSA\b", m.group(0), re.IGNORECASE):
        return True
    return bool(
        re.search(r"\bGLOSA\s+$", m.string[max(0, m.start() - 10) : m.start()], re.IGNORECASE)
    )


def _normalizar_codigo_dictamen(
    texto: str,
    codigo_real: str,
    codigos_validos: "Optional[list[str]]" = None,
    rotulados: "Optional[list[str]]" = None,
) -> str:
    """Si el dictamen menciona un código distinto del real, corrige.

    `codigo_real`: el código del input (ej. 'CL0801', 'AU0301'). Si está
    vacío o es 'N/A', no se hace nada (no hay referencia para validar).

    `codigos_validos`: lista de códigos adicionales que TAMBIÉN se aceptan
    sin corregir (multi-código: dictamen agrupa varios códigos con
    secciones por cada uno). Si está vacía o es None, sólo `codigo_real`
    se acepta. Conservador por defecto.

    `rotulados`: códigos del expediente que `_neutralizar_cups_sin_respaldo`
    dejó escritos como «código» porque nombran el servicio. Se respetan ahí;
    si la IA los puso como código DE LA GLOSA («LA GLOSA CÓDIGO 2230»), se
    corrigen como siempre.
    """
    if not texto or not codigo_real or codigo_real.strip().upper() in {"N/A", ""}:
        return texto
    codigo_real_up = codigo_real.strip().upper()
    aceptados: set[str] = {codigo_real_up}
    for c in codigos_validos or []:
        if c:
            aceptados.add(c.strip().upper())
    del_servicio = {c.strip().upper() for c in rotulados or [] if c}
    n_sub = 0

    def _sub(m: "re.Match[str]") -> str:
        nonlocal n_sub
        cod_visto = m.group(1).strip().upper()
        # Si el visto está en la lista de aceptados (principal + secciones
        # multi-código), respetar.
        if cod_visto in aceptados:
            return m.group(0)
        # 24-09-2026 (AU0601 de la HUS0000538275, GL-4639). La red de los CUPS
        # deja como «CÓDIGO 2230» un código del expediente que no está en el
        # catálogo; esta red lo tomaba por la causal mal escrita y lo cambiaba
        # por «CÓDIGO AU0601», y la última milla del router borraba eso por ser
        # la causal: salía «CONFORME AL Y OBJETADO», con un aviso que decía que
        # el código seguía en el escrito. Lo que la otra red rotuló a propósito
        # no se corrige, salvo que esté puesto como código de la glosa.
        if cod_visto in del_servicio and not _es_mencion_de_la_glosa(m):
            return m.group(0)
        # Si es 'N/A' o número puro, claramente no es código → corregir
        # al real (principal).
        if cod_visto in {"N/A", "N.A."} or cod_visto.isdigit():
            # 17-09-2026 — un número que el catálogo reconoce NO es un
            # código inventado: es el CUPS del servicio. Cambiarlo por la
            # causal deja al escrito citando un código que no existe.
            if cod_visto.isdigit() and _numero_es_codigo_verificable(cod_visto):
                return m.group(0)
            n_sub += 1
            return m.group(0).replace(m.group(1), codigo_real_up)
        # Si es otro código alfanumérico válido distinto del real y NO está
        # en aceptados → corregir.
        if re.fullmatch(r"[A-Z]{2}\d{4}", cod_visto) and cod_visto not in aceptados:
            n_sub += 1
            return m.group(0).replace(m.group(1), codigo_real_up)
        return m.group(0)

    resultado = _PAT_CODIGO_EN_DICTAMEN.sub(_sub, texto)
    if n_sub:
        logger.warning(
            f"[CODIGO-INCOHERENTE] {n_sub} mención(es) de código distinto del "
            f"input ({codigo_real_up}) corregidas en el dictamen final."
        )
    return resultado


# ── Red final: cierre de truncamiento (ronda 7, 16-jun-2026 — fix S) ──
# Evidencia caso 13 NUEVA EPS: el dictamen terminó con "(ART. 2284/2023»."
# — paréntesis sin cerrar y comilla suelta. Al modelo se le acabó el
# presupuesto y dejó la frase a medias. Detectamos los cierres rotos y
# los limpiamos sin inventar texto: si la última frase del argumento
# termina en " QUE" o " EN" o un paréntesis abierto, cortamos hasta el
# último punto/`.`/cierre limpio anterior y añadimos puntuación neutra.
_PAT_TRUNCAMIENTO_FINAL = re.compile(
    # Captura los últimos 200 chars del texto sin punto final (frase
    # incompleta). Conservador: solo si NO termina ya con cierre limpio.
    r"([^\.\!\?\»\)]*\([^\)]{0,200})\s*[\»\"\'\.]*\s*$",
    re.IGNORECASE,
)


def _cerrar_truncamiento(texto: str) -> str:
    """Si el final del texto está truncado (paréntesis sin cerrar, comilla
    suelta tras una frase incompleta), corta hasta el último cierre limpio
    y añade puntuación neutra. Conservador: solo cuando hay paréntesis
    sin cerrar o frase visiblemente incompleta."""
    if not texto:
        return texto
    # Caso 13: "...DECRETO 780/2016 ART. 2284/2023». ADEMÁS..." sin cerrar
    # paréntesis. Detectar paréntesis abiertos sin cerrar en los últimos
    # 400 chars.
    cola = texto[-400:]
    abre = cola.count("(")
    cierra = cola.count(")")
    if abre > cierra:
        # Cortar hasta el último punto antes del paréntesis huérfano.
        ult_par_abre = texto.rfind("(")
        if ult_par_abre > 0:
            ult_punto = texto.rfind(".", 0, ult_par_abre)
            if ult_punto > 0 and (len(texto) - ult_punto) < 400:
                resultado = texto[: ult_punto + 1] + " Se solicita el levantamiento de la glosa."
                logger.warning(
                    "[TRUNCAMIENTO] Dictamen truncado mid-sentence (paréntesis "
                    "sin cerrar) — cortado al último punto y cerrado con "
                    "petición estándar."
                )
                return resultado
    # Caso: termina con "QUE", "EN", ":", "—", coma sin texto detrás
    # (case-insensitive). Ronda 7 fix S.
    cola_fin = texto.rstrip().rstrip(".»\"'”„").rstrip()
    cola_fin_up = cola_fin.upper()
    if cola_fin_up.endswith(
        (" QUE", " EN", " DE", " A", " O", " Y", " LA", " EL", ":", "—", "-", "/")
    ):
        ult_punto = texto.rfind(".", 0, len(texto) - 5)
        if ult_punto > 0 and (len(texto) - ult_punto) < 200:
            resultado = texto[: ult_punto + 1] + " Se solicita el levantamiento de la glosa."
            logger.warning(
                "[TRUNCAMIENTO] Dictamen terminó con conector colgado — "
                "cortado al último punto y cerrado con petición estándar."
            )
            return resultado
    return texto


def _neutralizar_contratos_ajenos(texto: str, eps: str) -> str:
    """Elimina menciones a números de contrato que pertenecen a OTRA EPS.

    Evidencia ronda 3 (caso 5, DISPENSARIO MEDICO): el dictamen citó
    "cláusula tercera del contrato 440-DIGSA/DMBUG-2025" cuando ese
    contrato es del régimen militar (DMBUG), no de DISPENSARIO MEDICO.
    Citar contrato ajeno invalida el dictamen completo ante la EPS.
    """
    if not texto or not eps:
        return texto
    try:
        from app.services.glosa_ia_prompts import contratos_ajenos_citados
    except Exception as _e_imp:
        logger.warning(f"[CONTRATO-AJENO] sanitizer inactivo (import falló): {_e_imp}")
        return texto
    ajenos = contratos_ajenos_citados(texto, eps)
    if not ajenos:
        return texto
    resultado = texto
    n_sub = 0
    for tok in ajenos:
        # El token viene en MAYÚSCULAS desde catalogo_contratos_eps(). Se
        # busca con palabras de contexto que la IA suele anteponer (CONTRATO,
        # ACTA, NÚMERO) para sustituir un sintagma natural, no un fragmento.
        pat = re.compile(
            r"(?:(?:CONTRATO|EL\s+CONTRATO)\s+(?:N[ÚU]MERO\s+)?)?" + re.escape(tok),
            re.IGNORECASE,
        )
        nuevo, n = pat.subn("EL CONTRATO VIGENTE ENTRE LAS PARTES", resultado)
        if n:
            resultado = nuevo
            n_sub += n
    if n_sub:
        logger.warning(
            f"[CONTRATO-AJENO] {n_sub} mención(es) de contrato de otra EPS "
            f"neutralizadas en el dictamen final (eps={eps}, ajenos={ajenos[:3]})."
        )
    return resultado


# ── Red final: cláusula de contrato sin respaldo (05-08-2026, OT-001) ──
# Evidencia: glosa AU0401 de FAMISANAR. El dictamen afirmó "CLÁUSULA 4.2 DEL
# CONTRATO S-13-1-03-1-04958". Las tres guardas que ya existían lo dejaron
# pasar: check_contratos_no_fabricados mira el NÚMERO DE CONTRATO y ese es
# real (está en el catálogo y se inyecta al prompt); check_contrato_de_otra_eps
# mira a quién pertenece y es de FAMISANAR; _descomillar_citas_falsas solo
# quita las comillas y deja la afirmación en pie. Nadie miraba el NÚMERO DE
# CLÁUSULA — y el Diagnóstico del hospital reporta 0 cláusulas extraídas de 0
# contratos con PDF subido, así que ese 4.2 no lo respalda nada.
#
# Alcance deliberadamente estrecho: SOLO cláusulas con número arábigo
# ("4.2", "18", "4.2.1"). Las cláusulas escritas en palabras ("CLÁUSULA
# OCTAVA") NO se tocan: esa es la forma que usan el banco de respuestas
# aprobadas del HUS y el archivo semilla (data/clausulas_contrato_base.json
# trae "Octava, numeral 3", "Primera, Parágrafo Cuarto"), y borrarlas sería
# romper texto que los auditores ya validaron.
_PAT_CLAUSULA_NUM_CON_CONTRATO = re.compile(
    r"(?:(?:LA|EN\s+LA|DE\s+LA|A\s+LA|SEG[ÚU]N\s+LA|CONFORME\s+A\s+LA)\s+)?"
    r"CL[ÁA]USULA\s+(?P<num>\d+(?:\.\d+)*)"
    r"\s+DEL\s+(?:CONTRATO\s+)?(?P<contrato>[A-Z0-9][A-Z0-9./-]{4,})",
    re.IGNORECASE,
)
# Número de contrato, acta o radicado: dos o más tramos unidos por guion o
# barra ("S-13-1-03-1-04958", "GID-ARL-0090", "440-DIGSA/DMBUG-2025").
_PAT_CODIGO_COMPUESTO = re.compile(r"\b[A-Z0-9]+(?:[-/][A-Z0-9]+){2,}\b", re.IGNORECASE)
_PAT_CLAUSULA_NUM_SOLA = re.compile(
    r"(?:(?:LA|EN\s+LA|DE\s+LA|A\s+LA|SEG[ÚU]N\s+LA|CONFORME\s+A\s+LA)\s+)?"
    r"CL[ÁA]USULA\s+(?P<num>\d+(?:\.\d+)*)",
    re.IGNORECASE,
)
# Lo que deja colgando el descomillado de citas falsas cuando la cláusula
# venía con verbo de atribución: "QUE INDICA: EN LOS TÉRMINOS DE ...".
_PAT_ATRIBUCION_COLGADA = re.compile(
    r"\s*(QUE\s+)?(INDICA|ESTABLECE|DISPONE|SE[ÑN]ALA|CONSAGRA|REZA|PRECEPT[ÚU]A)"
    r"\s*(?:QUE\s*)?:?\s*EN\s+LOS\s+T[ÉE]RMINOS\s+DE\s+",
    re.IGNORECASE,
)


def _reparar_atribucion_colgada(texto: str) -> str:
    """Deja legible «...QUE ESTABLECE: EN LOS TÉRMINOS DE X» → «...QUE
    ESTABLECE QUE X». El verbo ya dice que es una atribución; el conector
    neutro sobra y encima rompe la frase.

    Respeta la caja del párrafo huésped (regla de la ronda 10): si el verbo
    venía en minúscula, el «que» sale en minúscula.
    """

    def _sub(m: "re.Match[str]") -> str:
        verbo = m.group(2)
        que = "QUE" if verbo.isupper() else "que"
        cabeza = f" {que} " if m.group(1) else " "
        return f"{cabeza}{verbo} {que} "

    return _PAT_ATRIBUCION_COLGADA.sub(_sub, texto)


def _clausulas_cargadas(eps: str = "") -> set[str]:
    """Números de cláusula realmente extraídos del PDF del contrato firmado.

    Sin EPS devuelve las de TODOS los contratos (criterio permisivo, igual
    que citation_verifier._corpus_clausulas_contrato): más vale conservar
    una cita dudosa que borrar una verdadera.
    """
    try:
        from app.database import SessionLocal
        from app.models.db import ClausulaContrato

        db = SessionLocal()
        try:
            q = db.query(ClausulaContrato.numero_clausula)
            if eps:
                # Con el mismo nombre de entidad que el prompt y el revisor de
                # citas (07-10-2026): «COMPENSAR EPS» encuentra «COMPENSAR».
                from app.services.citation_verifier import eps_de_las_clausulas

                guardadas = [r[0] for r in db.query(ClausulaContrato.eps).distinct().all()]
                q = q.filter(ClausulaContrato.eps == eps_de_las_clausulas(eps, guardadas))
            return {str(n).strip().upper() for (n,) in q.all() if n}
        finally:
            db.close()
    except Exception:
        # Sin base disponible no se borra nada: la red se apaga sola.
        return set()


def _neutralizar_clausulas_sin_respaldo(texto: str, eps: str = "", texto_glosa: str = "") -> str:
    """Quita del dictamen las cláusulas numeradas que nada respalda.

    Se conserva la cláusula cuando: (a) está cargada en la base para esa
    EPS, o (b) la citó la propia EPS en el texto de su glosa — ahí el
    número es dato del pagador, no invención del motor.
    """
    if not texto:
        return texto
    up = texto.upper()
    if "CLÁUSULA" not in up and "CLAUSULA" not in up:
        return texto

    respaldadas = _clausulas_cargadas(eps)
    glosa_up = (texto_glosa or "").upper()

    def _sin_respaldo(num: str, contrato: str = "") -> bool:
        n = num.strip().upper()
        # Por palabra completa (07-10-2026, revisión adversarial): «CLÁUSULA 5»
        # pasaba porque «5» está dentro de «ACUERDO TARIFARIO 2025».
        _n_entero = re.compile(rf"(?<![\w.]){re.escape(n)}(?!\w)")
        for cargada in respaldadas:
            if _n_entero.search(cargada):
                return False
        # La EPS citó ese número en su propia glosa.
        #
        # 05-08-2026, dictamen real de AURORA: la glosa decía "Contrato
        # S-13-1-03-1-04958, cláusula 7.4" y la red de contratos ajenos
        # —que corre justo antes— cambió ese número por el contrato de
        # AURORA. La cláusula 7.4 se quedó, pero colgando de OTRO contrato:
        # el dictamen terminó afirmando que el contrato de AURORA tiene una
        # cláusula 7.4. El permiso solo vale si la cláusula sigue pegada al
        # mismo contrato del que hablaba la EPS.
        if glosa_up and re.search(r"CL[ÁA]USULA\s+" + re.escape(n) + r"\b", glosa_up):
            if not contrato or contrato.strip().upper() in glosa_up:
                return False
        return True

    n_sub = 0
    quitadas: list[str] = []

    def _sub_con_contrato(m: "re.Match[str]") -> str:
        nonlocal n_sub
        if not _sin_respaldo(m.group("num"), m.group("contrato")):
            return m.group(0)
        n_sub += 1
        quitadas.append(m.group("num"))
        return "EL CONTRATO " + m.group("contrato")

    def _sub_sola(m: "re.Match[str]") -> str:
        nonlocal n_sub
        # El contrato puede ir ANTES de la cláusula ("EL CONTRATO
        # GID-ARL-0090, CLÁUSULA 7.4"), que es como salió el dictamen de
        # AURORA. Se mira hacia atrás para saber de qué contrato cuelga.
        previo = m.string[max(0, m.start() - 120) : m.start()]
        contrato_previo = ""
        ultimo = None
        for _mm in _PAT_CODIGO_COMPUESTO.finditer(previo):
            ultimo = _mm
        # Solo cuenta si el contrato viene pegado: entre él y la cláusula
        # no puede haber más texto que puntuación. "CONTRATO X, CLÁUSULA
        # 7.4" sí; "CLÁUSULA 4.2 DEL CONTRATO X Y TAMBIÉN LA CLÁUSULA 7" no
        # —esa segunda cláusula no cuelga del contrato nombrado antes—.
        if ultimo and re.fullmatch(r"[\s,;:.()\-]*", previo[ultimo.end() :]):
            contrato_previo = ultimo.group(0)
        if not _sin_respaldo(m.group("num"), contrato_previo):
            return m.group(0)
        n_sub += 1
        quitadas.append(m.group("num"))
        # Si el contrato ya viene nombrado ahí mismo, nombrarlo otra vez
        # sobra ("EN EL CONTRATO GID-ARL-0090, EL CONTRATO VIGENTE ENTRE
        # LAS PARTES..."): basta con que se caiga la cláusula.
        if contrato_previo:
            return ""
        return "EL CONTRATO VIGENTE ENTRE LAS PARTES"

    resultado = _PAT_CLAUSULA_NUM_CON_CONTRATO.sub(_sub_con_contrato, texto)
    resultado = _PAT_CLAUSULA_NUM_SOLA.sub(_sub_sola, resultado)
    if not n_sub:
        return texto

    # Solo si se quitó una cláusula: reparar la atribución que queda rota
    # ("...QUE INDICA: EN LOS TÉRMINOS DE el pagador reconocerá...").
    resultado = _reparar_atribucion_colgada(resultado)
    # Puntuación que queda suelta cuando la cláusula desaparece del medio
    # de la frase ("CONTRATO GID-ARL-0090, , LA TARIFA...").
    resultado = re.sub(r",(\s*,)+", ",", resultado)
    resultado = re.sub(r"[ \t]{2,}", " ", resultado)
    resultado = re.sub(r"\s+([,;.])", r"\1", resultado)
    logger.warning(
        f"[CLAUSULA-SIN-RESPALDO] {n_sub} cláusula(s) numerada(s) sin respaldo "
        f"retiradas del dictamen final (eps={eps}, números={quitadas[:3]})."
    )
    return resultado


# ── Aritmética de la glosa: ¿objetan más de lo facturado? (OT-002) ──
# Lector LOCAL y sólo para el aviso. No se tocó _extraer_valores_glosa
# (app/utils/parsers_glosa.py) a propósito: esa función también llena los
# campos de valor que ve el auditor en pantalla, y ampliarle los patrones
# le cambiaría los montos precargados a todo el mundo. Aquí se leen las
# etiquetas explícitas que usan las EPS y, lo que no aparezca, se le
# pregunta al lector compartido.
_ETIQUETAS_FACTURADO = (
    r"VALOR\s+(?:TOTAL\s+|UNITARIO\s+|BRUTO\s+)?FACTURAD[OA]",
    r"TOTAL\s+FACTURAD[OA]",
    r"VALOR\s+DE\s+LA\s+FACTURA",
    r"TOTAL\s+(?:DE\s+LA\s+)?FACTURA",
    r"FACTURAD[OA]\s+POR",
)
_ETIQUETAS_OBJETADO = (
    r"VALOR\s+(?:TOTAL\s+)?GLOSAD[OA]",
    r"VALOR\s+(?:TOTAL\s+)?OBJETAD[OA]",
    r"VALOR\s+DE\s+LA\s+GLOSA",
    r"TOTAL\s+GLOSAD[OA]",
    r"SE\s+GLOSA(?:N)?",
    r"SE\s+OBJETA(?:N)?",
)
_MONTO_COP = r"[:\s]*\$?\s*([\d][\d\.,]{3,})"


def _monto_por_etiqueta(texto: str, etiquetas: tuple) -> float:
    """Primer monto que aparezca detrás de una de las etiquetas dadas."""
    from app.utils.moneda import parse_valor_cop

    for et in etiquetas:
        m = re.search(et + _MONTO_COP, texto, re.IGNORECASE)
        if m:
            try:
                v = parse_valor_cop(m.group(1))
            except Exception:
                v = 0.0
            if v > 0:
                return float(v)
    return 0.0


# Margen por debajo del cual la diferencia es ruido —redondeos, IVA
# partido— y no un error aritmético de la entidad.
_MARGEN_EXCESO_FACTURADO = 0.01


def _excede_lo_facturado(facturado: float, objetado: float) -> bool:
    """¿La entidad está objetando más plata de la que se le cobró?

    Vive acá y no suelta dentro del dictamen para que la prueba de
    regresión pueda llamar A ESTA REGLA. Cuando estaba escrita en línea, el
    golden set tenía que repetir el umbral y se quedaba en verde aunque
    alguien cambiara el margen o invirtiera la comparación.
    """
    try:
        f, o = float(facturado or 0), float(objetado or 0)
    except (TypeError, ValueError):
        return False
    return f > 0 and o > f and (o - f) > (f * _MARGEN_EXCESO_FACTURADO)


# Señales de que la cifra facturada que trae el texto es el precio de UNA
# unidad, y de que sí hay un total. (15-09-2026, lote de la factura
# HUS0000549506: la entidad escribió «VALOR UNITARIO FACTURADO POR IPS $1.000»
# por una jeringa y objetó $2.000, que son las DOS jeringas. El motor comparó
# el precio de una contra el total de dos y le dijo a FAMISANAR, en rojo, que
# estaba objetando más de lo facturado. Era falso, y acusar en falso a la
# entidad cuesta la credibilidad de todo el escrito.)
_RE_FACTURADO_UNITARIO = re.compile(
    r"(?:VALOR\s+)?UNITARI[OA]\s+(?:FACTURAD[OA]|COBRAD[OA])"
    r"|FACTURAD[OA]\s+(?:POR\s+)?UNIDAD",
    re.IGNORECASE,
)
_RE_FACTURADO_TOTAL = re.compile(
    r"VALOR\s+TOTAL\b|TOTAL\s+FACTURAD[OA]|VALOR\s+DE\s+LA\s+FACTURA"
    r"|TOTAL\s+(?:DE\s+LA\s+)?FACTURA|SUBTOTAL",
    re.IGNORECASE,
)


def _el_facturado_es_de_una_sola_unidad(texto: str) -> bool:
    """¿Lo único que declara el texto como facturado es el precio unitario?

    Si es así, NO se puede comparar contra el valor objetado, que viene por el
    total de las unidades. Sin el total no hay cuenta que hacer, y la regla del
    proyecto es que sin evidencia no se afirma nada.
    """
    if not texto:
        return False
    return bool(_RE_FACTURADO_UNITARIO.search(texto)) and not _RE_FACTURADO_TOTAL.search(texto)


def _pide_menos_de_lo_que_ya_le_pagaron(info_tarifa, texto_glosa: str) -> tuple:
    """¿El escrito reclama la tarifa del contrato habiendo cobrado ya más?

    Devuelve ``(sí_o_no, pactado, reconocido)``. Cuando falta cualquiera de las
    dos cifras devuelve ``(False, 0.0, 0.0)``: sin los dos números no hay cuenta
    que hacer, y la regla del proyecto es que sin evidencia no se afirma nada.

    15-09-2026, Dispensario, factura HUS0000545118. El texto fijo del DMBUG
    cierra pidiendo «EL RECONOCIMIENTO DEL VALOR PACTADO EN EL ANEXO No. 1» sin
    mirar en ningún momento cuánto vale ese ítem del anexo ni cuánto reconoció
    ya la entidad. Se comprobó corriendo la rama con tres tarifas de contrato
    distintas —una por debajo de lo reconocido, una por encima, y sin catálogo—:
    sale el mismo escrito, letra por letra, en los tres casos. O sea que el
    motor está pidiendo una cifra que nunca miró. Cuando esa cifra es menor a lo
    que la entidad ya pagó, el escrito le firma el descuento al pagador.
    """
    try:
        pactado = float((info_tarifa or {}).get("valor_pactado_calc") or 0.0)
    except (TypeError, ValueError):
        pactado = 0.0
    try:
        reconocido = float((info_tarifa or {}).get("valor_reconocido") or 0.0)
    except (TypeError, ValueError):
        reconocido = 0.0
    if not reconocido:
        # La entidad casi siempre lo escribe en la glosa; si el catálogo no lo
        # trae, se lee de ahí antes de darse por vencido.
        try:
            from app.utils.parsers_glosa import _extraer_valores_glosa

            reconocido = float(_extraer_valores_glosa(texto_glosa or "").get("reconocido") or 0.0)
        except Exception:
            reconocido = 0.0
    if pactado <= 0 or reconocido <= 0:
        return (False, pactado, reconocido)
    return (pactado < reconocido, pactado, reconocido)


def _facturado_y_objetado(texto: str) -> tuple:
    """(facturado, objetado) leídos del texto de la glosa. 0.0 lo que falte.

    El facturado sale en 0.0 cuando el texto sólo declara el precio unitario:
    compararlo contra el objetado —que va por el total— produce una acusación
    falsa. Ver `_el_facturado_es_de_una_sola_unidad`.
    """
    if not texto:
        return (0.0, 0.0)
    if _el_facturado_es_de_una_sola_unidad(texto):
        return (0.0, _monto_por_etiqueta(texto, _ETIQUETAS_OBJETADO))
    fact = _monto_por_etiqueta(texto, _ETIQUETAS_FACTURADO)
    obj = _monto_por_etiqueta(texto, _ETIQUETAS_OBJETADO)
    if fact and obj:
        return (fact, obj)
    try:
        from app.utils.parsers_glosa import _extraer_valores_glosa

        vals = _extraer_valores_glosa(texto)
        fact = fact or float(vals.get("facturado") or 0.0)
        obj = obj or float(vals.get("objetado") or 0.0)
    except Exception:
        pass
    return (fact, obj)


# ── Red final: "CUPS <fecha/factura>" en el dictamen (16-jun-2026, ronda 3) ──
# Evidencia caso 4 (COOSALUD): el texto traía "Verificar radicado 20260511 y
# soporte 4710-2026" → la IA escribió "código CUPS 20260511" (20260511 es
# yyyymmdd = 11/05/2026, no un código). El extractor de CUPS ya excluye
# estos patrones del CONTEXTO, pero la IA los inventa igual desde el texto.
# Esta red final descarta la afirmación CUPS falsa preservando la referencia
# al servicio.
_PAT_CUPS_SOSPECHOSO = re.compile(
    r"(?:(?:EL|LA|DEL|UN|UNA)\s+)?"
    r"(?:C[ÓO]DIGO\s+CUPS|CUPS(?:\s+DETALLADO)?|C[ÓO]DIGO\s+DE\s+SERVICIO)\s+"
    r"((?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])"
    r"|(?:19|20)\d{2}-\d{1,2}(?:-\d{1,2})?"
    r"|HUS[\d-]+"
    r"|FE\d{4,}"
    r"|FAC\d{4,})",
    re.IGNORECASE,
)
# Ronda 6 (16-jun-2026 — fix L): factura tratada como "código de glosa".
# Evidencia caso 13: "EL LEVANTAMIENTO DE LA GLOSA 118800 Y EL
# RECONOCIMIENTO INTEGRAL" — 118800 es el número de factura HUS-2026-
# 118800, no un código de glosa (los códigos son alfanuméricos cortos:
# TA0201, CO0701, etc.). Conservador: solo neutraliza después del anclaje
# "GLOSA" (no "CÓDIGO" para no romper CUPS reales como 311400).
_PAT_FACTURA_COMO_GLOSA = re.compile(
    r"(?:(?:LA|EL|DE\s+LA|DE\s+LA\s+PRESENTE)\s+)?"
    r"GLOSA\s+"
    r"(?:N[°º]\s*|N[ÚU]MERO\s+)?"
    r"(\d{6,8})"
    r"(?=[^A-Z0-9]|$)",
    re.IGNORECASE,
)


# ── El servicio objetado inventado (OT-016) ──
# Prueba real del 05-08-2026, glosa FA0101 de AURORA. El texto no nombraba
# ningún servicio, no había CUPS ni PDF adjunto, y el dictamen salió
# afirmando "Servicio objetado: ESTANCIA U OBSERVACIÓN DE URGENCIAS". El
# modelo lo puso porque el campo lo pedía.
#
# Un servicio legítimo puede venir de tres sitios: la descripción del CUPS
# del catálogo, el texto de la glosa, o el PDF de soportes. Si no hay
# ninguno de los tres, se deja el texto neutro que ya existe.
_VACIAS_SERVICIO = frozenset(
    {
        "EL",
        "LA",
        "LOS",
        "LAS",
        "DEL",
        "DE",
        "POR",
        "CON",
        "SIN",
        "PARA",
        "SEGUN",
        "SOBRE",
        "SERVICIO",
        "SERVICIOS",
        "PROCEDIMIENTO",
        "PROCEDIMIENTOS",
        "FACTURADO",
        "FACTURADA",
        "FACTURADOS",
        "PRESTADO",
        "PRESTADA",
        "OBJETADO",
        "OBJETADA",
        "CUPS",
        "CODIGO",
        "DETALLADO",
        "FACTURA",
        "ELECTRONICA",
        "EXPEDIENTE",
        "PACIENTE",
        "USUARIO",
    }
)


def _servicio_con_respaldo(
    servicio: str,
    texto_glosa: str = "",
    contexto_pdf: str = "",
    cups: str = "",
) -> str:
    """Devuelve el servicio si algo lo respalda; "" si el motor lo inventó.

    Con "" el dictamen usa el texto neutro que ya trae el sistema, que no
    afirma nada. Es preferible a nombrar un servicio que nadie prestó.
    """
    s = (servicio or "").strip()
    if not s:
        return ""
    # Hay CUPS o hay PDF: el nombre pudo salir del catálogo o del soporte.
    if (cups or "").strip() or (contexto_pdf or "").strip():
        return s
    import unicodedata as _ud

    def _plegar(t: str) -> str:
        n = _ud.normalize("NFKD", str(t or ""))
        return "".join(c for c in n if not _ud.combining(c)).upper()

    glosa = _plegar(texto_glosa)
    if not glosa:
        return s
    palabras = [p for p in re.findall(r"[A-ZÁÉÍÓÚÑ]{5,}", _plegar(s)) if p not in _VACIAS_SERVICIO]
    if not palabras:
        return s
    if any(p in glosa for p in palabras):
        return s
    logger.warning(
        f"[SERVICIO-INVENTADO] «{s[:60]}» no está en la glosa, no hay CUPS ni PDF "
        "— se deja el texto neutro."
    )
    return ""


# ── Red final: el periodo de atención inventado (OT-015) ──
# Prueba real del 05-08-2026, glosa AU0401 de COMPENSAR. El texto de la
# glosa no traía ninguna fecha, y el dictamen salió afirmando "...FACTURADO
# POR EL VALOR FACTURADO EN EL EXPEDIENTE, EN EL PERIODO CORRESPONDIENTE AL
# AÑO 2023". Ese año no existe en ninguna parte del caso: el modelo lo puso
# porque una respuesta de glosa suele llevar un periodo.
#
# Un año equivocado en un documento que se radica es de lo peor que puede
# pasar: la entidad revisa la factura, ve otra fecha y desacredita el
# dictamen entero sin discutir el fondo.
_PAT_PERIODO_AFIRMADO = re.compile(
    r"(?:,\s*)?\b(?:EN|DURANTE|PARA|CORRESPONDIENTE\s+A|CORRESPONDEN?\s+A)"
    r"\s*L?\s*(?:EL\s+|LA\s+)?"
    r"(?:PERIODO|PER[ÍI]ODO|VIGENCIA|A[ÑN]O)\s+"
    r"(?:CORRESPONDIENTE\s+AL?\s+)?(?:A[ÑN]O\s+)?"
    r"((?:19|20)\d{2})\b",
    re.IGNORECASE,
)


# ── Comillas y paréntesis que quedaron vacíos (OT-017) ──
# Prueba real del 06-08-2026, glosa FA0201 de NUEVA EPS: el dictamen salió
# con «...SE RECHAZA LA GLOSA. "" SE SOLICITA EL LEVANTAMIENTO». Los
# sanitizers vacían el contenido de una cita inventada y los signos quedan
# huérfanos. No cambia el sentido, pero se imprime así en el documento que
# se radica ante la entidad y se lee como un error de la IPS.
_PAT_SIGNOS_VACIOS = re.compile(r"(?<!\w)(?:[«“\"']\s*[»”\"']|\(\s*\)|\[\s*\]|«\s*»|“\s*”)(?!\w)")


def _quitar_signos_vacios(texto: str) -> str:
    """Borra pares de comillas/paréntesis sin nada adentro."""
    if not texto:
        return texto
    resultado = _PAT_SIGNOS_VACIOS.sub("", texto)
    if resultado == texto:
        return texto
    resultado = re.sub(r"[ \t]{2,}", " ", resultado)
    resultado = re.sub(r"\s+([,;.])", r"\1", resultado)
    resultado = re.sub(r",(\s*,)+", ",", resultado)
    return resultado


# ── Comilla que abre y nunca cierra (24-09-2026, corregida el mismo día) ──
# En un escrito que se radica, una « sin su » (o una » sin su «) es la
# huella de un corte, la haya hecho la IA o cualquiera de las redes. Esto
# no interpreta contenido: empareja signos, como se emparejan paréntesis.
#
# La PRIMERA versión contaba « y » en todo el documento y, si no cuadraban,
# quitaba todas. Tenía dos huecos que se probaron el mismo 24-09:
#   - una » suelta en OTRO bloque cuadraba la cuenta y la « rota se quedaba;
#   - corría antes de unas cuarenta redes que todavía borran texto, y
#     `_neutralizar_frases_absurdas` se puede llevar una » que ya contó.
# Ahora cada « se empareja con la » que le sigue DENTRO DE SU BLOQUE (un
# párrafo, una celda), se quita solo lo que queda sin pareja, y se llama al
# final de todo, cuando ya nadie más toca el texto.
#
# Sobre el caso que la originó (HUS0000538275, concepto AU0602): la comilla
# rota NO fue un hueco de la red de citas del 22-09. Esa red ya la quitaba;
# el motor del PC de cartera seguía corriendo código de antes del 22-09
# porque nadie lo había reiniciado. Esto queda como red de seguridad.
_FIN_DE_BLOQUE_HTML = re.compile(
    r"(</(?:p|div|td|th|tr|li|ul|ol|table|h[1-6]|section|blockquote)\s*>)", re.IGNORECASE
)


def _emparejar_comillas(bloque: str) -> str:
    abiertas: list[int] = []
    sueltas: list[int] = []
    for i, signo in enumerate(bloque):
        if signo == "«":
            abiertas.append(i)
        elif signo == "»":
            if abiertas:
                abiertas.pop()
            else:
                sueltas.append(i)
    sueltas.extend(abiertas)
    if not sueltas:
        return bloque
    quitar = set(sueltas)
    limpio = "".join(c for i, c in enumerate(bloque) if i not in quitar)
    limpio = re.sub(r"[ \t]{2,}", " ", limpio)
    return re.sub(r"[ \t]+([.,;:])", r"\1", limpio)


def _quitar_comillas_sin_cerrar(texto: str) -> str:
    """Quita cada « que no cierra y cada » que no abrió, bloque por bloque."""
    if not texto or ("«" not in texto and "»" not in texto):
        return texto
    partes = _FIN_DE_BLOQUE_HTML.split(texto)
    return "".join(p if i % 2 else _emparejar_comillas(p) for i, p in enumerate(partes))


# ── 09-09-2026 (caso 5): una corrección automática que corta mal ─────────
# En el lote de prueba salió publicada la frase «…LEY 1438 DE 2011 ART. EL
# DECRETO 780…». Ninguna norma se cita así: quedó un «ART.» huérfano, sin
# número, porque una de las redes que corrigen el texto borró la cita
# equivocada y se llevó por delante el número del artículo siguiente.
#
# Las redes son decenas y cada una recorta a su manera; perseguir cuál fue en
# cada caso es interminable. Lo que sí se puede afirmar siempre es el
# resultado: un «ART.»/«ARTÍCULO» sin número detrás no es una cita, es un
# resto. Y en un documento que se radica ante la entidad, un resto así es la
# prueba a la vista de que el escrito salió sin que nadie lo leyera.
#
# Se quita el resto —no la norma, que sigue sirviendo al argumento— y se
# avisa, porque el artículo que se perdió puede hacerle falta al gestor.
_ART_HUERFANO = re.compile(
    # A la izquierda, el final de una cita ya completa: «…LEY 1438 DE 2011».
    r"(?<=\d)\s+\b(?:ART[ÍI]?CULOS?|ARTS?)\.?\s+"
    # A la derecha, en vez del número del artículo, el arranque de OTRA cita.
    r"(?=(?:EL|LA|LOS|LAS|DEL|DE\s+LA|Y\s+EL)\s+"
    r"(?:DECRETO|LEY|RESOLUCI[ÓO]N|CIRCULAR|ACUERDO|SENTENCIA|C[ÓO]DIGO|MANUAL)\b)",
    re.IGNORECASE,
)


def _quitar_articulo_huerfano(texto: str) -> tuple[str, bool]:
    """Quita el «ART.» que quedó sin número tras una corrección automática.

    Devuelve `(texto, se_corrigio)`.

    Conservadora a propósito, con las dos orillas exigidas: solo actúa cuando
    a la izquierda del «ART.» termina una cita («…LEY 1438 DE 2011») y a la
    derecha, donde iba el número, arranca otra norma («EL DECRETO 780…»). Esa
    es la huella exacta del corte, y no la de la prosa normal: «el artículo
    del decreto» —vago pero correcto— no la deja, y «ART. 57», «ART.
    2.5.3.4.3» o «ARTÍCULOS 57 Y SIGUIENTES» tampoco.
    """
    if not texto:
        return texto, False
    nuevo, n = _ART_HUERFANO.subn(" ", texto)
    if not n:
        return texto, False
    nuevo = re.sub(r"[ \t]{2,}", " ", nuevo)
    nuevo = re.sub(r"\s+([,;.])", r"\1", nuevo)
    logger.warning(
        f"[ART-HUERFANO] {n} «ART.» sin número retirado(s): una corrección "
        "automática anterior cortó la cita a mitad."
    )
    return nuevo, True


def _neutralizar_periodo_inventado(
    dictamen: str,
    texto_glosa: str = "",
    contexto_pdf: str = "",
    fechas_expediente: str = "",
) -> str:
    """Quita del dictamen el periodo de atención que no está en el caso.

    Solo toca el año cuando no aparece en NINGUNA fuente del expediente:
    el texto de la glosa, los soportes adjuntos o las fechas que escribió
    el gestor en el formulario. Si el año está en cualquiera de las tres,
    es dato del caso y se conserva — borrarlo sería quitar un hecho cierto.
    """
    if not dictamen:
        return dictamen
    fuente = " ".join(str(x or "") for x in (texto_glosa, contexto_pdf, fechas_expediente))
    quitados: list[str] = []

    def _sub(m: "re.Match[str]") -> str:
        anio = m.group(1)
        if anio in fuente:
            return m.group(0)
        quitados.append(anio)
        return ""

    resultado = _PAT_PERIODO_AFIRMADO.sub(_sub, dictamen)
    if not quitados:
        return dictamen
    resultado = re.sub(r",(\s*,)+", ",", resultado)
    resultado = re.sub(r"[ \t]{2,}", " ", resultado)
    resultado = re.sub(r"\s+([,;.])", r"\1", resultado)
    logger.warning(
        f"[PERIODO-INVENTADO] {len(quitados)} periodo(s) que no están en el caso "
        f"retirados del dictamen final (años={quitados[:3]})."
    )
    return resultado


# ── Pólizas, autorizaciones y radicados no son CUPS (02-09-2026, caso CO4601) ──
# La glosa decía «PÓLIZA SOAT No. 7745120-3». El escrito salió con «EL SERVICIO
# FACTURADO-3» y «RADIOGRAFÍA DE TÓRAX-3»: alguna red numérica se comió el
# número de la póliza y dejó el sufijo pegado al nombre del servicio, y la red
# de CUPS sin respaldo lo rotuló «código 7745120-3» y sacó el aviso de «revise
# el CUPS» por un número que nunca fue un CUPS.
#
# Antes de que corra CUALQUIER red numérica, los identificadores con rótulo
# propio —póliza, autorización, radicado, orden, lote, referencia— se sacan del
# texto y se ponen de vuelta al final, intactos. Un identificador rotulado no es
# un código de procedimiento y ninguna red tiene por qué tocarlo.
_RE_IDENTIFICADOR_ROTULADO = re.compile(
    r"\b(P[ÓO]LIZA(?:\s+SOAT)?|AUTORIZACI[ÓO]N|RADICADO|ORDEN|LOTE|REFERENCIA(?:\s+INTERNA)?|"
    r"REMISI[ÓO]N|SOLICITUD|CONSECUTIVO)\b"
    r"(\s*(?:SOAT\s*)?(?:N[°ºo]\.?|NO\.?|NRO\.?|N[ÚU]MERO)?\s*[:#]?\s*)"
    r"([A-Z0-9][A-Z0-9\-/\.]{3,24})",
    re.IGNORECASE,
)


def _enmascarar_identificadores(texto: str) -> "tuple[str, dict[str, str]]":
    """Reemplaza cada identificador rotulado por una marca sin dígitos.

    Devuelve `(texto_enmascarado, mapa)`. La marca es solo letras para que
    ninguna red la confunda con un número; se restaura con `_desenmascarar`.
    """
    if not texto:
        return texto, {}
    mapa: dict[str, str] = {}

    def _sub(m: "re.Match[str]") -> str:
        ident = m.group(3)
        if not any(ch.isdigit() for ch in ident):
            return m.group(0)  # «ORDEN MÉDICA», «LOTE VENCIDO»: no es un número
        clave = f"IDENTREF{chr(65 + len(mapa) % 26)}{len(mapa)}X"
        mapa[clave] = ident
        return f"{m.group(1)}{m.group(2)}{clave}"

    return _RE_IDENTIFICADOR_ROTULADO.sub(_sub, texto), mapa


def _desenmascarar(texto: str, mapa: dict[str, str]) -> str:
    for clave, ident in (mapa or {}).items():
        texto = texto.replace(clave, ident)
    return texto


def _neutralizar_cups_falsos(texto: str) -> str:
    """Sustituye 'CUPS <fecha>' o 'CUPS HUS00...' por 'el procedimiento facturado'.

    Conservador: solo dispara con patrones inequívocamente NO-CUPS (8 dígitos
    yyyymmdd, fechas con guión, prefijos HUS/FE/FAC). Un CUPS real de 4-6
    dígitos jamás coincide.
    """
    if not texto:
        return texto

    def _sub(m):
        return "EL PROCEDIMIENTO FACTURADO"

    resultado, n = _PAT_CUPS_SOSPECHOSO.subn(_sub, texto)
    # Fix L: "GLOSA NNNNNN" (donde NNNNNN parece factura) → "la glosa
    # aplicada". Conservador: requiere la palabra GLOSA seguida de 6-8
    # dígitos. No toca códigos de glosa válidos (formato letra+letra+
    # 4 dígitos como TA0201, CO0701).
    resultado, n_fac = _PAT_FACTURA_COMO_GLOSA.subn(
        lambda m: "la glosa aplicada",
        resultado,
    )
    n += n_fac
    if n:
        # Limpieza gramatical: la sustitución puede dejar "facturado facturado"
        # cuando la frase original ya tenía "facturado" después del CUPS.
        resultado = re.sub(r"\b(facturado|facturada)\s+\1\b", r"\1", resultado, flags=re.IGNORECASE)
        resultado = re.sub(r"\b(el|la|del|de\s+la)\s+\1\b", r"\1", resultado, flags=re.IGNORECASE)
        logger.warning(
            f"[CUPS-FALSO] {n} mención(es) de 'CUPS <fecha/factura>' o 'GLOSA <factura>' "
            "neutralizadas en el dictamen final (redes ronda 3 + ronda 6)."
        )
    return resultado


def _neutralizar_cups_igual_factura(texto: str, numero_factura: str | None) -> str:
    """Ronda 32 (22-jul-2026): la IA usa el NÚMERO DE FACTURA como CUPS.

    Evidencia: los 4 casos de prueba del 22-jul citaron "CUPS 224871",
    "CUPS 225930", "CUPS 219004" y "CUPS 220617" — todos números de factura,
    ninguno un código de servicio. La red estática (_neutralizar_cups_falsos)
    no puede atraparlos: una factura de 6 dígitos es indistinguible de un
    CUPS real de 6 dígitos sin conocer la factura del expediente. Acá SÍ la
    conocemos: si el número citado como CUPS coincide con los dígitos de la
    factura → "EL PROCEDIMIENTO FACTURADO".
    """
    if not texto or not (numero_factura or "").strip():
        return texto
    # Corridas de dígitos significativas de la factura: "HUS0000224871" →
    # {"0000224871", "224871"} (con y sin ceros a la izquierda). Se excluyen
    # las corridas de 4 dígitos que parecen AÑO ("FE-2026-15" → "2026"): un
    # "CUPS 2026" ya lo neutraliza la red estática de 3-4 dígitos, y así esta
    # red no le pisa el reemplazo (revisión adversarial 22-jul).
    corridas: set[str] = set()
    for run in re.findall(r"\d{4,}", str(numero_factura)):
        corridas.add(run)
        corridas.add(run.lstrip("0"))
    corridas = {c for c in corridas if len(c) >= 4 and not re.fullmatch(r"(?:19|20)\d\d", c)}
    if not corridas:
        return texto
    alternativas = "|".join(sorted((re.escape(c) for c in corridas), key=len, reverse=True))
    # Marcador "N°/No./Nro." opcional (la clase incluye la O: "CUPS No. 224871"
    # es la abreviatura más común y la versión inicial no la cubría). El
    # lookahead final excluye enumeraciones ("CUPS 224871, 890201 y 890301"):
    # consumir ahí la palabra CUPS dejaría huérfanos los códigos reales.
    pat = re.compile(
        r"(?:C[ÓO]DIGO\s+)?CUPS\s*[:\-#]?\s*(?:N[°ºO\.]{0,2}\s*)?(?:HUS)?0*(?:"
        + alternativas
        + r")\b(?![\d\-])(?!\s*,\s*\d)",
        re.IGNORECASE,
    )
    resultado, n = pat.subn("EL PROCEDIMIENTO FACTURADO", texto)
    if n:
        # Limpieza gramatical de residuos ("EL el ...", "del el ...").
        resultado = re.sub(r"\b(facturado|facturada)\s+\1\b", r"\1", resultado, flags=re.IGNORECASE)
        resultado = re.sub(r"\b(el|la|del|de\s+la)\s+\1\b", r"\1", resultado, flags=re.IGNORECASE)
        resultado = re.sub(r"\b(del|al)\s+el\b", r"\1", resultado, flags=re.IGNORECASE)
        logger.warning(
            f"[CUPS-FACTURA] {n} mención(es) del número de factura citado como CUPS "
            "neutralizadas en el dictamen final (ronda 32)."
        )
    return resultado


# ── Ronda 35 (25-08-2026): CUPS que la IA nunca tuvo a la vista ──────────
# Lote de 117 dictámenes de recepción del 25-ago. 19 citaron un CUPS que no
# existe. La prueba de que son inventados no es que falten del catálogo —
# es que el MISMO código nombra servicios distintos en dictámenes distintos:
#   734101 → "RADIOGRAFÍA DE MAXILAR INFERIOR" y "RADIOGRAFÍA DE PIERNA"
#   730102 → "URGENCIAS ADULTOS" y "INTERNACIÓN ADULTOS COMPLEJIDAD ALTA"
# Un código no puede nombrar dos procedimientos. El archivo de recepción no
# trae columna de CUPS: la IA rellenó el hueco con un número de seis cifras.
#
# La regla es la misma que ya se aplica a los folios: si el código no está
# en lo que la IA tuvo a la vista, la IA no lo leyó — se lo inventó.
_PAT_MENCION_CUPS = re.compile(
    r"(?:\b(?:CON|DEL|DE|EL|LA)\s+)?"  # conector que quedaría huérfano
    r"(?:C[ÓO]DIGO\s+)?CUPS\s*[:\-#]?\s*(?:N[°ºO\.]{0,2}\s*)?"
    r"(?=[A-Za-z0-9\-]*\d)([A-Za-z0-9][A-Za-z0-9\-]{2,11})\b",
    re.IGNORECASE,
)


def _cups_en_evidencia(codigo: str, evidencia: str) -> bool:
    """True si el código aparece en el texto que la IA tuvo a la vista."""
    if not codigo or not evidencia:
        return False
    base = codigo.upper().strip()
    variantes = {base, base.lstrip("0")}
    sin_sufijo = re.sub(r"[A-Z]+\d*$|-\d{1,3}$", "", base).strip()
    if sin_sufijo:
        variantes.add(sin_sufijo)
        variantes.add(sin_sufijo.lstrip("0"))
        if sin_sufijo.isdigit() and len(sin_sufijo) <= 6:
            variantes.add(sin_sufijo.zfill(6))
    ev = evidencia.upper()
    for v in variantes:
        if len(v) < 3:
            continue
        if re.search(r"(?<![A-Z0-9])" + re.escape(v) + r"(?![A-Z0-9])", ev):
            return True
    return False


def _cups_esta_en_catalogo(codigo: str) -> bool:
    """True si el código es verificable en el catálogo del motor.

    Vale como salvavidas: un código verificable NUNCA se borra, aunque no
    esté en el expediente. Es la lección de la Resolución 2641 de 2024, que
    una red anterior borró creyéndola inventada siendo real.
    """
    try:
        from app.services.cups_soat_service import buscar_cups, descripcion_cups
    except Exception:  # pragma: no cover - sin catálogo no se borra nada
        return True
    try:
        return bool(descripcion_cups(codigo)) or bool(buscar_cups(codigo, limite=1))
    except Exception:  # pragma: no cover
        return True


def _quitar_causal_del_servicio(servicio: str, codigo_glosa: str = "") -> str:
    """Saca del nombre del servicio el código de la glosa, si se coló.

    28-08-2026. «CONSULTA DE PRIMERA VEZ POR OTRAS ESPECIALIDADES MÉDICAS,
    código SO0102» → se queda solo el nombre. La causal identifica la objeción
    de la entidad, no lo que el hospital prestó, y ponerla ahí deja ver que el
    escrito confundió las dos cosas.

    31-08-2026 (PRUEBA 2 DE ESTRÉS). Salió «Servicio objetado: OSTEOSÍNTESIS DE
    FÉMUR código CL4506» y la red no lo tocó. La red estaba bien; el filtro era
    muy estrecho: solo borraba el código si figuraba EXACTO en el catálogo de
    200 causales, y CL4506 no está entre ellas.

    Ahora, además del catálogo, se borra el código de LA GLOSA QUE SE ESTÁ
    CONTESTANDO. Ese no necesita catálogo que lo respalde: por definición es la
    causal de la entidad, no el procedimiento del hospital. Es el caso seguro y
    el que de verdad aparece — la IA copia el código del encabezado de la
    glosa. Para los demás sigue mandando el catálogo, que es lo que evita
    acusar de causal a un código que no lo sea.
    """
    if not servicio:
        return servicio
    _propio = (codigo_glosa or "").upper().strip().replace("-", "").replace(" ", "")
    limpio = re.sub(
        r"[,;–—-]?\s*(?:c[óo]digo|cups)\s*[:\-]?\s*"
        r"((?:TA|SO|FA|CL|CO|AU|SA|DE)\s*-?\s*\d{2,4})\b",
        lambda m: (
            ""
            if (
                _es_codigo_de_glosa(m.group(1).replace(" ", "").replace("-", ""))
                or (_propio and m.group(1).replace(" ", "").replace("-", "").upper() == _propio)
            )
            else m.group(0)
        ),
        servicio,
        flags=re.IGNORECASE,
    )
    # 01-09-2026 — al quitar «– código CL4506» quedaba «OSTEOSÍNTESIS DE FÉMUR –»
    # con el guion colgando. El guion largo, el corto y los dos puntos también
    # se barren: un renglón que termina en signo delata que algo se borró ahí.
    limpio = re.sub(r"\s{2,}", " ", limpio).strip(" ,;.:–—-")
    return limpio or servicio


def _es_codigo_de_glosa(codigo: str) -> bool:
    """True si el código es una CAUSAL de glosa (SO0102, TA0201, FA0301…).

    27-08-2026. Una causal jamás es el código del servicio. Cuando el dictamen
    la presenta como tal, la entidad ve de una que el hospital confundió su
    propia objeción con el procedimiento.
    """
    if not codigo:
        return False
    limpio = codigo.upper().strip().replace("-", "")
    try:
        from app.services.catalogo_glosas import CATALOGO_COMPLETO

        return limpio in CATALOGO_COMPLETO
    except Exception:  # noqa: BLE001 — sin catálogo no se acusa
        return False


# ── Frases con las que no se defiende un peso (31-08-2026) ──
# Tercera corrida de la prueba 2. Ante «EL VALOR UNITARIO DEL CLAVO SUPERA EL
# TOPE CONTRACTUAL», el dictamen contestó: «EL VALOR FACTURADO SE AJUSTA A LA
# COMPLEJIDAD DEL PROCEDIMIENTO». Palabras del auditor: «eso en auditoría no
# sirve para nada y hace perder el dinero».
#
# Tiene razón, y la razón es concreta: no cita contrato, no cita tarifa y no
# exige la cláusula del tope. Es un adjetivo puesto donde iba una cuenta.
_RE_RELLENO_TARIFARIO = re.compile(
    r"SE\s+AJUSTA\s+A\s+LA\s+COMPLEJIDAD|ACORDE\s+(?:CON|A)\s+LA\s+(?:COMPLEJIDAD|"
    r"NATURALEZA)|CORRESPONDE\s+A\s+(?:LOS\s+EST[ÁA]NDARES|LA\s+COMPLEJIDAD)|"
    r"(?:EL\s+)?VALOR\s+(?:FACTURADO\s+)?ES\s+RAZONABLE|PRECIOS?\s+DEL\s+MERCADO",
    re.IGNORECASE,
)

# Con qué SÍ se contesta: el número del contrato, la tarifa, o la exigencia de
# la cláusula. Basta una de las tres para que no sea relleno.
_RE_DEFENSA_TARIFARIA_REAL = re.compile(
    r"CONTRATO\s+(?:N[°ºo\.]{0,2}\s*)?[\w\-/]*\d|TARIFA\s+(?:PACTADA|APLICADA|SOAT|"
    r"NO\s+DETERMINADA)|CL[ÁA]USULA|PACTA\s+SUNT\s+SERVANDA|VIGENCIA\s+TERMINADA|"
    r"ART[.\s]*1602|ART[.\s]*871",
    re.IGNORECASE,
)


def _la_glosa_objeta_plata(texto_glosa: str) -> bool:
    """True si la glosa objeta tarifa, tope o mayor valor."""
    if not texto_glosa:
        return False
    from app.services.glosa_ia_prompts import FAMILIAS_DE_OBJECION

    fam = next((f for f in FAMILIAS_DE_OBJECION if f[0] == "tarifa"), None)
    return bool(fam and fam[2].search(texto_glosa.upper()))


# ── Lo que la IA no debía escribir y escribió (01-09-2026, GL-149) ──
# El system prompt le prohíbe tocar cifras, tarifas, factores, UVB y topes: esa
# defensa la arma el motor con los datos de la malla. Si aun así aparecen en la
# argumentación, es una afirmación que NADIE calculó y que la entidad tumba
# pidiendo la liquidación. No se borra sola —borrar una frase a ciegas puede
# dejar el párrafo sin sentido— pero el gestor se entera por su nombre.
# 06-10-2026 (GL-4966): el porcentaje entero, «SOAT − 15 %», y no «SOAT − 1»
# (el patrón leía un solo dígito y así no lo encontraba en la ficha).
_RE_MODELO_HABLANDO_DE_PLATA = re.compile(
    r"\bUVB\b|FACTOR\s+0[.,]\d|SOAT\s+(?:PLEN[AO]|[-−–]\s*\d{1,2}(?:[.,]\d+)?(?:\s*%)?)|"
    r"NO\s+SUPERA\s+EL\s+TOPE|ES\s+COMPATIBLE\s+CON\s+LA|"
    r"SE\s+AJUSTA\s+A\s+LA\s+TARIFA|CONFORME\s+A\s+LA\s+TARIFA\s+PACTADA",
    re.IGNORECASE,
)


def _afirmacion_financiera_del_modelo(argumento: str, respaldo: str = "") -> list[str]:
    """Frases de dinero que la IA escribió pese a tenerlo prohibido.

    Devuelve los fragmentos encontrados, para nombrárselos al gestor. Lista
    vacía = la IA respetó la prohibición y la defensa económica es la que
    inyectó el motor con los datos de la malla.

    02-09-2026 — FALSO POSITIVO EN LA PRUEBA 1. Marcó «SOAT PLENA» y «UVB»
    como inventados en un dictamen que salió por texto_fijo: la plantilla del
    motor para tarifa sin contrato, que dice exactamente eso porque la ficha
    de La Previsora dice «SOAT PLENO — UVB 2026 = $12.110». Acusaba al motor
    de lo que el motor mismo puso. `respaldo` es el texto que el motor sí
    respalda (la tarifa de la ficha, el párrafo económico): lo que aparezca
    ahí no es invención.
    """
    if not argumento:
        return []

    def _sin_espacios(t: str) -> str:
        # «SOAT − 15 %» (con el signo menos que escribe la IA) y «SOAT -15 %»
        # (con el guion de la ficha del contrato) son lo mismo (GL-4966).
        return re.sub(r"\s+", "", t.upper().replace("−", "-").replace("–", "-"))

    def _esta_en(fragmento: str, texto: str) -> bool:
        # «SOAT -1» no está en «SOAT -15 %»: si termina en número, ahí se acaba.
        return bool(re.search(re.escape(fragmento) + r"(?![\d.,])", texto))

    resp_up = (respaldo or "").upper()
    resp_compacto = _sin_espacios(respaldo or "")
    vistos: list[str] = []
    for m in _RE_MODELO_HABLANDO_DE_PLATA.finditer(argumento):
        frag = m.group(0).strip()
        clave = re.sub(r"\s+", " ", frag.upper())
        # «SOAT PLENA» en el argumento y «SOAT PLENO» en la ficha son lo mismo.
        raiz = re.sub(r"[AO]\b", "", clave)
        if resp_up and (
            _esta_en(clave, resp_up)
            or (raiz and _esta_en(raiz, resp_up))
            or _esta_en(_sin_espacios(frag), resp_compacto)
        ):
            continue
        if clave not in {v.upper() for v in vistos}:
            vistos.append(frag)
    return vistos[:5]


# ── Hechos clínicos que no están en ningún PDF (02-09-2026) ──
# Pedido del auditor tras la prueba 3: «si el modelo no ha leído la historia
# clínica, no puede inventarse un cuadro clínico o un triage para ganar la
# glosa. Eso es fraude documental». En esa prueba el triage SÍ estaba en el
# PDF adjunto; pero la regla es correcta y hoy no había nada que la hiciera
# cumplir. Se vigilan los datos que se pueden comprobar exactos: el nivel de
# triage, los códigos CIE-10 y las fechas. Un síntoma es prosa y no se puede
# cotejar sin equivocarse; eso queda en el prompt.
_RE_TRIAGE = re.compile(r"\bTRIAGE\s*(?:NIVEL\s*)?([IV1-5]{1,3})\b", re.IGNORECASE)
_RE_CIE10 = re.compile(r"\b([A-TV-Z]\d{2}(?:\.\d{1,2})?)\b")
_RE_FECHA_DMY = re.compile(r"\b(\d{1,2}/\d{1,2}/\d{4})\b")


def _hechos_clinicos_sin_respaldo(argumento: str, contexto_pdf: str) -> list[str]:
    """Triage, CIE-10 y fechas que el escrito afirma y ningún PDF trae.

    Devuelve los datos sin respaldo, para nombrárselos al gestor. No borra:
    quitar una oración clínica a ciegas puede dejar la defensa sin sentido, y
    el gestor sí puede ir a la historia y comprobarlo.
    """
    if not argumento:
        return []
    ctx = (contexto_pdf or "").upper()
    sin_respaldo: list[str] = []

    def _norm_triage(t: str) -> str:
        t = t.upper()
        return {"1": "I", "2": "II", "3": "III", "4": "IV", "5": "V"}.get(t, t)

    for m in _RE_TRIAGE.finditer(argumento):
        nivel = _norm_triage(m.group(1))
        if not re.search(
            rf"TRIAGE\s*(?:NIVEL\s*)?(?:{nivel}|{ {'I': '1', 'II': '2', 'III': '3', 'IV': '4', 'V': '5'}.get(nivel, nivel) })\b",
            ctx,
        ):
            sin_respaldo.append(f"TRIAGE {nivel}")
    for m in _RE_CIE10.finditer(argumento):
        cod = m.group(1).upper()
        if cod not in ctx:
            sin_respaldo.append(f"CIE-10 {cod}")
    for m in _RE_FECHA_DMY.finditer(argumento):
        f = m.group(1)
        d, mth, y = f.split("/")
        variantes = {f, f"{int(d):02d}/{int(mth):02d}/{y}", f"{y}-{int(mth):02d}-{int(d):02d}"}
        if not any(v in ctx for v in variantes):
            sin_respaldo.append(f"fecha {f}")
    return list(dict.fromkeys(sin_respaldo))[:6]


def _objecion_de_dinero_sin_resolver(texto_glosa: str, argumento: str) -> bool:
    """True si la glosa objeta plata y la argumentación no la contesta.

    Más amplia que `_objecion_de_dinero_con_relleno`: aquella exige que además
    haya una fórmula vacía. Esta cubre el caso de la primera corrida —silencio
    total— y el de la tercera —el adjetivo—, que para el hospital son lo mismo:
    esa parte del dinero se ratifica.
    """
    if not texto_glosa or not argumento:
        return False
    from app.services.glosa_ia_prompts import FAMILIAS_DE_OBJECION

    fam = next((f for f in FAMILIAS_DE_OBJECION if f[0] == "tarifa"), None)
    if fam is None or not fam[2].search(texto_glosa.upper()):
        return False
    return not _RE_DEFENSA_TARIFARIA_REAL.search(argumento)


def _objecion_de_dinero_con_relleno(texto_glosa: str, dictamen: str) -> bool:
    """True si la glosa objeta plata y el dictamen la despachó con un adjetivo.

    Las tres condiciones: la glosa objeta tarifa o tope, el dictamen usa una
    fórmula vacía, y NO trae ninguna de las tres cosas con las que de verdad
    se contesta (número de contrato, tarifa, o la exigencia de la cláusula).

    Si trae aunque sea una, no se avisa: la frase de relleno puede ser un
    adorno alrededor de un argumento que sí existe.
    """
    if not texto_glosa or not dictamen:
        return False
    from app.services.glosa_ia_prompts import FAMILIAS_DE_OBJECION

    fam_tarifa = next((f for f in FAMILIAS_DE_OBJECION if f[0] == "tarifa"), None)
    if fam_tarifa is None or not fam_tarifa[2].search(texto_glosa.upper()):
        return False
    if not _RE_RELLENO_TARIFARIO.search(dictamen):
        return False
    return not _RE_DEFENSA_TARIFARIA_REAL.search(dictamen)


# ── El contrato que la entidad invoca y no es el suyo (01-09-2026) ──
# Prueba 3 de estrés, glosa AU0201, factura HUS0000602233. FAMISANAR glosó
# $2.640.000 «CONFORME A LA CLÁUSULA DÉCIMA SEGUNDA DEL CONTRATO 440-DIGSA».
#
# Dos cosas están mal ahí, y el dictamen no dijo ninguna: ese contrato NO es de
# FAMISANAR —está firmado con la Dirección de Sanidad del Ejército, Dispensario
# Médico de Bucaramanga— y la cláusula que invoca no existe en él.
#
# El motor sí trajo bien el contrato real (S-13-1-03-1-04958) y su tarifa, pero
# se limitó a ponerlos en su recuadro. Ignorar el contrato ajeno en vez de
# refutarlo deja en pie el fundamento de la glosa: si nadie lo niega, queda
# aceptado.
#
# Esto NO se le pide a la IA. Es una comparación de dos cadenas contra la malla:
# o coinciden o no. Justo el tipo de cosa que no debe depender de un modelo.
_RE_CONTRATO_EN_GLOSA = re.compile(
    r"\bCONTRATO\s*(?:N[°ºo]\.?|NO\.?|NRO\.?|N[UÚ]MERO)?\s*[:\-]?\s*"
    r"([A-Z0-9][A-Z0-9\-/\.]{4,29})",
    re.IGNORECASE,
)


def _contratos_citados_en_glosa(texto_glosa: str) -> list[str]:
    """Los números de contrato que la ENTIDAD nombra en su glosa."""
    if not texto_glosa:
        return []
    vistos: list[str] = []
    for m in _RE_CONTRATO_EN_GLOSA.finditer(texto_glosa):
        num = (m.group(1) or "").strip(" .,;:")
        # Un «contrato» sin un solo dígito casi siempre es prosa recortada
        # («CONTRATO VIGENTE», «CONTRATO SUSCRITO»), no un número.
        if (
            num
            and any(ch.isdigit() for ch in num)
            and num.upper() not in {v.upper() for v in vistos}
        ):
            vistos.append(num)
    return vistos[:3]


# ── Cláusulas transcritas que nadie leyó (01-09-2026, prueba 3) ──
# El dictamen GL-154 escribió: «LA CLÁUSULA SEXTA DEL CONTRATO S-13-1-03-1-04958
# DISPOSA QUE "LA FACTURACIÓN, PAGO, GLOSAS Y DEVOLUCIONES SE REALIZARÁN DE
# CONFORMIDAD CON LO ESTABLECIDO EN LAS LEYES VIGENTES…"». El único PDF adjunto
# era la historia clínica: ese contrato no estaba a la vista de nadie.
#
# Es el mismo defecto que le imputamos a la entidad cuando invoca una cláusula
# que no existe, cometido por nosotros. Y es peor: destruye la buena fe procesal
# y expone al hospital a que le imputen falsedad documental.
#
# Ya había una red para esto (Ronda 15, Bug Q) y no disparó, por dos huecos:
# exigía el ordinal en NÚMEROS («cláusula 5») y verbos exactos («dice:»). Acá
# venía «CLÁUSULA SEXTA» y «DISPOSA QUE». Esta red no depende del ordinal ni
# del verbo: mira la estructura —una cláusula, un verbo de decir, unas
# comillas— y pregunta si el contrato estaba entre lo aportado.
# 01-09-2026, segunda corrida — SIN VERBOS. La versión anterior listaba los
# verbos de decir (DISPONE, ESTABLECE, SEÑALA…) y la IA se coló con «DISPONE:»
# más otra vuelta de frase. Perseguir verbos es perseguir sinónimos: siempre
# hay uno más.
#
# La estructura basta y sobra: una oración que nombra una CLÁUSULA y trae texto
# entre comillas está transcribiendo esa cláusula, se diga con el verbo que se
# diga. Si el contrato no llegó entre los soportes, esa transcripción no la
# leyó nadie.
# 17-09-2026, HUS0000548808 concepto 2 (DISPENSARIO). El escrito salió con
# «CONSTITUYE EL DOCUMENTO DE COMPRA REQUERIDO.OS INSUMOS MEDICOQUIRÚRGICOS.»
# Ese «.OS» es el rabo de «TODOS LOS…»: el recorte de abajo se comía la oración
# inventada pero cortaba a los 80 caracteres, a mitad de palabra, y dejaba el
# pedazo pegado al punto anterior. La entidad lee un escrito mal armado —y lo
# es—. Es el mismo defecto que el 15-09 salió en FAMISANAR («.OS A LA UVB…»):
# entonces se tapó el síntoma con una red aparte y quedó viva la causa.
#
# El arreglo es hacer lo que el docstring ya prometía: borrar LA ORACIÓN, hasta
# su punto. No cuenta como punto final el de los miles ($1.980.000), el de una
# abreviatura («ART. 87», «RES. 2284») ni el que va pegado a otra letra
# («S.A.S.»). Si no aparece ese punto —o si antes se cruza una etiqueta HTML—
# no se borra nada: dejar el párrafo intacto es preferible a partirlo.
#
# 25-09-2026 (AU0601 de la HUS0000538275, GL-4639; texto crudo de la IA, id
# 4802). La oración se medía hasta el primer punto DESPUÉS de las comillas, y la
# IA cerró la cláusula con el punto ADENTRO («…SANTANDER.»): el primer punto de
# afuera era el de la petición, en el párrafo siguiente, y la petición se fue
# con la cláusula. El escrito quedó terminando en «…EL TÉRMINO DE DIEZ», sin
# pedirle nada a la entidad. Ahora un salto de renglón también cierra la
# oración, en los dos sentidos.
_RESTO_DE_LA_ORACION = r"(?:[^.<>\n]|\.(?=[ \t]*\d)|\.(?=[^\W\d_])){0,400}"
#
# Revisión corta del mismo día: los saltos de renglón casi nunca llegan hasta
# aquí (una limpieza anterior junta el argumento en un solo párrafo), así que
# el corte de verdad es otro: una cita que cierra con su punto ADENTRO
# («…SANTANDER.») termina ahí la oración, salvo que siga una coma o un punto y
# coma. Tampoco se cruza una etiqueta HTML: al principio del argumento, la
# oración se comía el estilo del recuadro («line-height:1.»).
_RE_CLAUSULA_TRANSCRITA = re.compile(
    # La cita de la cláusula, con el mismo patrón con que la busca el revisor
    # de citas (`citation_verifier.CITA_DE_CLAUSULA`): lo que esta limpieza deja
    # por estar en la base, el revisor lo compara entero (07-10-2026).
    r"[^.\n<>]*?"
    + CITA_DE_CLAUSULA
    # (2.ª revisión: sigue la oración si lo que viene la continúa —«, …»,
    # «LO QUE…», «POR LO QUE…»—; y el paréntesis que cierra va con ella.)
    + r"(?:(?<=[.][»\"”])\)?\.?"
    r"(?![ \t]*(?:[,;:]|LO\s+(?:QUE|CUAL)\b|(?:POR|CON)\s+LO\s+(?:QUE|CUAL)\b|QUE\b))|"
    + _RESTO_DE_LA_ORACION
    + r"(?:\.|$|(?=\n)))",
    re.IGNORECASE,
)


def _aviso_de_clausulas_borradas(cuantas: int, motivos: list) -> list[str]:
    """Lo que se le dice al auditor de las oraciones con cláusula que se quitaron.

    `motivos` trae, por cada oración quitada, qué no coincidía con la cláusula
    cargada en el motor, o None si la cláusula no está en la base. 3.ª ronda de
    la revisión adversarial: el aviso hablaba de «una cláusula», nombraba solo
    la primera y, cuando la cláusula sí estaba cargada pero las comillas no se
    entendían, acusaba de inventarla.
    """
    razones = [str(x).rstrip(" .") for x in motivos if x]
    sin_base = max(0, cuantas - len(razones))
    avisos: list[str] = []
    if razones:
        una = len(razones) == 1
        avisos.append(
            (
                "Quité del escrito una oración que transcribía"
                if una
                else f"Quité del escrito {len(razones)} oraciones que transcribían"
            )
            + " una cláusula cargada en el motor sin copiarla al pie de la letra ("
            + "; ".join(razones[:3])
            + ("; y otras" if len(razones) > 3 else "")
            + "). Si la cláusula sirve a la defensa, cópiela tal como está antes de radicar."
        )
    if sin_base:
        avisos.append(
            (
                "Quité del escrito el texto de una cláusula"
                if sin_base == 1
                else f"Quité del escrito el texto de {sin_base} cláusulas"
            )
            + " que el dictamen decía transcribir: ese contrato no estaba entre los soportes "
            "y no está entre las cláusulas cargadas en el motor. "
            "Inventar la redacción de una cláusula "
            "es lo mismo que le reprochamos a la entidad, y expone al hospital."
        )
    return avisos


# Lo que sigue a una cita hasta el fin de su oración (`_clausulas_transcritas_sin_respaldo`).
_RE_RESTO_TRAS_LA_CITA = re.compile(_RESTO_DE_LA_ORACION + r"(?:\.|$|(?=\n))")

_RE_ES_CITA_DE_NORMA = re.compile(
    r"\b(?:LEY|RESOLUCI[ÓO]N|DECRETO|SENTENCIA|CIRCULAR)\b", re.IGNORECASE
)


def _clausulas_transcritas_sin_respaldo(
    dictamen: str,
    contexto_pdf: str,
    eps: Optional[str] = None,
    diferencias: Optional[list] = None,
) -> "tuple[str, list[str]]":
    """Borra las cláusulas que el dictamen transcribe sin haberlas leído.

    Devuelve `(dictamen_limpio, fragmentos_borrados)`.

    Se borra la ORACIÓN completa, no solo las comillas: quitar la cita y dejar
    «la cláusula sexta dispone que.» produce un renglón roto que también delata
    el recorte. Y no se pierde nada real: la oración entera era invención.

    Solo se toca cuando NINGÚN contrato llegó entre los documentos aportados.
    Si el gestor adjuntó el contrato, la IA sí pudo leerlo y la transcripción
    puede ser legítima; ahí no nos corresponde borrar.

    Las citas de NORMAS no entran acá. El dictamen transcribe el Art. 17 de la
    Ley 1751 a diario y está bien: esa norma está en el corpus y se verifica
    contra él.

    Tampoco las cláusulas que están en la base del motor para esa entidad
    (`eps`), copiadas al pie de la letra. Decisión de Yesid, 07-10-2026: «que
    respete las cláusulas que están en la base». El motor se las dio a la IA
    para que las citara textualmente, así que la IA sí las leyó. Borrarlas y
    escribir «inventar la redacción de una cláusula» era acusar en falso, y
    desde que el #912 retiró la red que les quitaba las comillas pasaba más
    (#174 y #305 de la repetición del 07-10).

    Solo la copia exacta, de todas las citas de la oración, sin comillas
    sueltas (`citation_verifier.cita_de_clausula_cargada`): dos rondas de
    revisión adversarial el mismo día mostraron que dejar también las copias
    «casi» exactas, confiando en que el revisor de citas las marcara, dejaba
    huecos por donde una cláusula alterada llegaba a un escrito LISTO. La copia
    casi exacta se borra como antes. En `diferencias` (si se pasa una lista)
    queda, por cada oración borrada, qué no coincidía con la cláusula cargada,
    o None si la cláusula no está en la base: con eso se arma el aviso al
    auditor (`_aviso_de_clausulas_borradas`).

    3.ª ronda: las citas de la oración se toman con su pareja de comillas
    (`citation_verifier.comillas_de`, de cualquier largo y tipo); solo las
    transcripciones (20 letras o más) tienen que ser copia exacta, y el nombre
    de la cláusula entre comillas no es una transcripción. La oración se borra
    hasta el final de su última cita.
    """
    if not dictamen:
        return dictamen, []
    # 01-09-2026, segunda corrida — ESTA GUARDA SE TRAGABA TODO. Buscaba la
    # palabra «contrato» en el TEXTO COMPLETO de los PDF, y una historia
    # clínica la menciona sin ser un contrato («contrato de prestación»,
    # membretes, pies de página). Con eso la red se desactivaba siempre.
    #
    # Lo que importa no es que la palabra aparezca: es si LLEGÓ un contrato
    # entre los documentos. Eso se mira en los NOMBRES de archivo, que es el
    # dato que el router deja en la marca «DOCUMENTO: x.pdf».
    _nombres = " ".join(
        m.group(1) for m in re.finditer(r"═+\s*DOCUMENTO:\s*(.+?)\s*═+", contexto_pdf or "")
    ).upper()
    if "CONTRATO" in _nombres or "CLAUSUL" in _nombres or "MINUTA" in _nombres:
        return dictamen, []

    borrados: list[str] = []
    _de_la_base: list = []
    _pares: list = []
    if eps:
        try:
            from app.services.citation_verifier import comillas_de, textos_de_las_clausulas

            _de_la_base = textos_de_las_clausulas(eps)
            _pares = comillas_de(dictamen)
        except Exception as _e_base:  # noqa: BLE001 — sin la base, se limpia como antes
            logger.debug(f"[CLAUSULA-INVENTADA] no se pudo leer la base: {_e_base}")
            _de_la_base = []

    _motivos: list[Optional[str]] = []

    def _borrar(m: "re.Match[str]", fin: int) -> str:
        frag = m.string[m.start() : fin].strip()
        # La excepción de las normas mira la ATRIBUCIÓN, no la cola de la
        # oración. Lo que decide si esto es la cita de una norma o la de una
        # cláusula es a quién se le atribuye el texto entrecomillado, y eso se
        # escribe ANTES de las comillas. Mirando la oración entera bastaba con
        # que terminara nombrando un decreto —«CONFORME AL ART. 87 DEL DECRETO
        # 2423…»— para que una cláusula inventada quedara a salvo (17-09-2026).
        _hasta_las_comillas = min(
            (frag.find(c) for c in '«"“' if frag.find(c) >= 0), default=len(frag)
        )
        if _RE_ES_CITA_DE_NORMA.search(frag[:_hasta_las_comillas]):
            return m.string[m.start() : fin]
        # La cláusula está en la base: la IA la recibió del motor (07-10-2026).
        # Todas las transcripciones de la oración, cada una con el número de
        # cláusula que nombra la oración antes de ella: una cita real no ampara
        # a otra inventada en la misma oración, ni el texto de la octava
        # presentado como la décima (revisión adversarial). Lo que se borra
        # deja en `diferencias` su motivo, o None si no está en la base.
        if _de_la_base:
            from app.services.citation_verifier import (
                _LETRAS_DE_UNA_TRANSCRIPCION,
                cita_de_clausula_cargada,
                diferencia_con_la_base,
                es_identificador_de_clausula,
                hay_comillas_sueltas,
                numeros_de_clausula_citados,
            )

            # Las citas que abren en la oración, cada una con su pareja. Las
            # cortas («OCTAVA, NUMERAL 3», «PLAZOS», «AURORA») no transcriben
            # la cláusula: las revisa el revisor de citas (3.ª ronda: se
            # tomaban por comillas sueltas y se borraba la cláusula exacta).
            _propias = [
                c
                for c in _pares
                if m.start() <= c.inicio < fin
                and len(c.contenido.strip()) >= _LETRAS_DE_UNA_TRANSCRIPCION
                and not es_identificador_de_clausula(c.contenido, _de_la_base)
            ]
            _numeros = {
                c.inicio: numeros_de_clausula_citados(m.string[m.start() : c.inicio])
                for c in _propias
            }
            _sueltas = hay_comillas_sueltas(m.string, _pares, m.start(), fin)
            _malas = [
                c
                for c in _propias
                if not cita_de_clausula_cargada(c.contenido, _de_la_base, _numeros[c.inicio])
            ]
            if not _sueltas and not _malas:
                # Todas las transcripciones son copia exacta; o la oración solo
                # nombra la cláusula entre comillas («TARIFARIO DE SERVICIOS
                # 2025»), sin transcribir nada.
                return m.string[m.start() : fin]
            _motivo = None
            if _sueltas:
                _motivo = (
                    "las comillas de la cita no cierran bien, y así no se pudo comparar con "
                    "la cargada"
                )
            for c in _malas:
                _motivo = _motivo or diferencia_con_la_base(
                    c.contenido, _de_la_base, _numeros[c.inicio]
                )
            if _motivo is None and len(_malas) < len(_propias):
                _motivo = (
                    "junto a la cláusula bien copiada iba entre comillas «"
                    + " ".join(_malas[0].contenido.split())[:80]
                    + "», que no está en ninguna cláusula cargada"
                )
            _motivos.append(_motivo)
        # La petición nunca se va con la cláusula (25-09-2026, GL-4639). Se
        # busca fuera de las comillas: adentro es texto de la cláusula.
        texto_m = m.string[m.start() : fin]
        # Las comillas de la CITA de la cláusula, tomadas de la propia expresión:
        # ni las de un «DÉCIMA» suelto antes, ni las que traiga la petición
        # después («LA GLOSA «AU0601»»; 2.ª y 3.ª revisión).
        abre = m.start("cita") - m.start() - 1
        cierra = m.end("cita") - m.start()
        if _LA_PETICION.search(texto_m, 0, abre):
            # La petición va ANTES de la cláusula, en la misma oración: se deja
            # entera (sin nota de «quité la cláusula», que no sería cierta).
            logger.warning(
                "[CLAUSULA-INVENTADA] la cláusula va en la oración de la petición: "
                f"se deja. Revísela a mano: «{frag[:120]}»"
            )
            if _de_la_base and _motivos:
                _motivos.pop()
            return texto_m
        borrados.append(frag[:160])
        peticion = _LA_PETICION.search(texto_m, cierra + 1) if cierra >= 0 else None
        if peticion:
            return " " + texto_m[peticion.start() :]
        return ""

    # La oración se borra hasta el final de su última cita: la expresión corta
    # en el primer «. » y, si una segunda cita lleva «S.A.» adentro, su final
    # quedaba suelto en el escrito (3.ª ronda).
    partes: list[str] = []
    pos = 0
    for m in _RE_CLAUSULA_TRANSCRITA.finditer(dictamen):
        if m.start() < pos:
            continue
        fin = m.end()
        for c in _pares:
            if m.start() <= c.inicio < fin < c.fin:
                cola = _RE_RESTO_TRAS_LA_CITA.match(dictamen, c.fin)
                fin = cola.end() if cola else c.fin
        partes.append(dictamen[pos : m.start()])
        partes.append(_borrar(m, fin))
        pos = fin
    partes.append(dictamen[pos:])
    if diferencias is not None:
        diferencias.extend(_motivos)
    limpio = "".join(partes)
    if not borrados:
        return dictamen, []
    # Si la cláusula abría el argumento, lo que sigue no empieza con espacio:
    # el recuadro se imprime tal cual (pre-wrap) y se vería como sangría.
    limpio = re.sub(r"(white-space:pre-wrap;[^>]*>)[ \t]+", r"\1", limpio)
    # Red de respaldo (17-09-2026). El recorte de arriba ya termina en punto,
    # pero si alguna vez vuelve a quedar un pedazo de palabra pegado al punto
    # anterior, esa oración mutilada se va entera. Vale más un párrafo de menos
    # que un renglón sin sentido en el papel que radica el hospital.
    limpio = _quitar_frase_mutilada(limpio)
    # Sin tocar los saltos de renglón: `\s` pegaba todos los párrafos del
    # escrito cada vez que se quitaba una cláusula (25-09-2026).
    limpio = re.sub(r"[ \t]{2,}", " ", limpio)
    limpio = re.sub(r"[ \t]+([.,;:])", r"\1", limpio)
    return limpio, borrados


# ── Partición por dosis: la cuenta la hace Python (01-09-2026, prueba 4) ──
# Glosa SO0102, factura HUS0000602741. ALIANZA glosó $1.980.000 diciendo que
# «no se evidencia registro de administración» del meropenem facturado por 18
# dosis. El kardex aportado SÍ lo registra — pero de 15 dosis, no de 18.
#
# Las dos partes se equivocan: la premisa de la entidad es falsa, y el hospital
# facturó tres dosis que no puede probar. La respuesta correcta es PARCIAL.
#
# La IA leyó bien —dijo «QUINCE (15) DOSIS ADMINISTRADAS Y REGISTRADAS»— y
# después recomendó defender el 100 %. Sabía el dato y no supo qué hacer con
# él. Es exactamente el reparto que pidió el auditor: el modelo LEE, Python
# CUENTA y DECIDE.
#
# No hace falta una llamada extra a la IA para contar. Las dosis facturadas
# están escritas en la glosa, y las soportadas ya las dijo el modelo al
# redactar: se leen de ahí.
_RE_DOSIS_FACTURADAS = re.compile(
    r"(?:FACTURAD[OA]S?\s+POR|POR|FACTURAD[OA]S?:?)\s+(\d{1,4})\s+DOSIS", re.IGNORECASE
)
_RE_DOSIS_SOPORTADAS = re.compile(
    r"(?:\((\d{1,4})\)|\b(\d{1,4}))\s+DOSIS\s+(?:DE\s+[^,.;]{0,40}\s+)?"
    r"(?:ADMINISTRAD|APLICAD|REGISTRAD|SOPORTAD|EVIDENCIAD)",
    re.IGNORECASE,
)


def _particion_por_dosis(
    texto_glosa: str, argumento: str, valor_objetado: float
) -> "Optional[dict]":
    """Reparte el valor objetado entre lo probado y lo que no lo está.

    None cuando no hay partición que hacer: la glosa no habla de dosis, el
    escrito no dice cuántas están soportadas, o coinciden con las facturadas.

    Lo que devuelve son cuentas, no opiniones: valor unitario, cuánto se
    defiende y cuánto se acepta, más el párrafo que lo explica. El párrafo es
    inmutable — lo arma esta función con los números, no lo redacta el modelo.
    """
    if not texto_glosa or not argumento or valor_objetado <= 0:
        return None
    m_fact = _RE_DOSIS_FACTURADAS.search(texto_glosa)
    if not m_fact:
        return None
    try:
        facturadas = int(m_fact.group(1))
    except (TypeError, ValueError):
        return None
    if facturadas <= 0:
        return None

    m_sop = _RE_DOSIS_SOPORTADAS.search(argumento)
    if not m_sop:
        return None
    try:
        soportadas = int(m_sop.group(1) or m_sop.group(2))
    except (TypeError, ValueError):
        return None

    # Más soportadas que facturadas no es una partición: es un dato raro que
    # hay que mirar a mano, no repartir automáticamente.
    if soportadas >= facturadas or soportadas < 0:
        return None

    unitario = valor_objetado / facturadas
    no_soportadas = facturadas - soportadas
    valor_defender = round(unitario * soportadas)
    valor_aceptar = round(valor_objetado) - valor_defender

    def _cop(v: float) -> str:
        return "$" + f"{int(round(v)):,}".replace(",", ".")

    parrafo = (
        f"DE ACUERDO CON LOS SOPORTES APORTADOS SE DEMUESTRAN {soportadas} DOSIS "
        f"EFECTIVAMENTE ADMINISTRADAS Y REGISTRADAS, FRENTE A {facturadas} DOSIS "
        f"FACTURADAS. EN CONSECUENCIA, ESTA ENTIDAD OBJETA {soportadas} DOSIS POR "
        f"{_cop(valor_defender)}, QUE SE ENCUENTRAN PLENAMENTE PROBADAS EN EL "
        f"EXPEDIENTE, Y ACEPTA PARCIALMENTE LA GLOSA POR {no_soportadas} DOSIS NO "
        f"SOPORTADAS, EQUIVALENTES A {_cop(valor_aceptar)}, CALCULADAS SOBRE UN "
        f"VALOR UNITARIO DE {_cop(unitario)} POR DOSIS "
        f"({_cop(valor_objetado)} ÷ {facturadas} DOSIS). "
        "SE DEJA CONSTANCIA DE QUE LA PREMISA DE LA OBJECIÓN —LA AUSENCIA TOTAL "
        "DE REGISTRO DE ADMINISTRACIÓN— ES CONTRARIA A LO QUE ACREDITAN LOS "
        "SOPORTES APORTADOS."
    )
    return {
        "facturadas": facturadas,
        "soportadas": soportadas,
        "no_soportadas": no_soportadas,
        "valor_unitario": unitario,
        "valor_defender": valor_defender,
        "valor_aceptar": valor_aceptar,
        "parrafo": parrafo,
    }


# ── Documentos que el escrito nombra y nadie aportó (01-09-2026) ──
# En la prueba 4 el dictamen enumeró «la historia clínica integral, el kardex y
# la factura» cuando lo aportado era el kardex y la factura. La historia
# clínica no llegó. Ya hay una red que AVISA de esto; el auditor pidió que
# además se borre el nombre de la enumeración, y tiene razón: a la entidad le
# basta pedir ese documento para tumbar la respuesta entera.
_DOCS_VIGILADOS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "historia clínica",
        r"(?:LA\s+)?HISTORIA\s+CL[IÍ]NICA(?:\s+INTEGRAL)?",
        ("HISTORIA_CLINICA", "HISTORIACLINICA", "HC_"),
    ),
    ("epicrisis", r"(?:LA\s+)?EPICRISIS", ("EPICRISIS",)),
    ("orden médica", r"(?:LA\s+)?ORDEN\s+M[EÉ]DICA", ("ORDEN_MEDICA", "ORDENMEDICA")),
)


def _borrar_documentos_no_aportados(argumento: str, contexto_pdf: str) -> "tuple[str, list[str]]":
    """Quita de las ENUMERACIONES los documentos que nadie aportó.

    Devuelve `(argumento_limpio, nombres_borrados)`.

    Solo toca enumeraciones —«la historia clínica, el kardex y la factura»—,
    que es donde el escrito afirma haberlos remitido. No toca las menciones
    jurídicas generales («la historia clínica es prueba documental idónea»),
    que son legítimas sin tener el documento delante.

    Se mira el NOMBRE de los archivos adjuntos, no su contenido: un kardex
    menciona la historia clínica sin ser una historia clínica.
    """
    if not argumento:
        return argumento, []
    nombres = (
        " ".join(
            m.group(1) for m in re.finditer(r"═+\s*DOCUMENTO:\s*(.+?)\s*═+", contexto_pdf or "")
        )
        .upper()
        .replace(" ", "")
        .replace("-", "_")
    )

    borrados: list[str] = []
    limpio = argumento
    for etiqueta, patron, marcas in _DOCS_VIGILADOS:
        if any(marca in nombres for marca in marcas):
            continue  # sí se aportó: no se toca
        # Solo dentro de una enumeración: seguido de coma y otro documento, o
        # precedido de «incluye/anexa/aporta/se remite».
        nuevo = re.sub(
            rf"(?<=INCLUYE\s){patron}\s*,\s*",
            "",
            limpio,
            flags=re.IGNORECASE,
        )
        nuevo = re.sub(
            rf"{patron}\s*,\s*(?=(?:EL|LA|LOS|LAS)\s)",
            "",
            nuevo,
            flags=re.IGNORECASE,
        )
        if nuevo != limpio:
            borrados.append(etiqueta)
            limpio = nuevo
    if not borrados:
        return argumento, []
    limpio = re.sub(r"\s{2,}", " ", limpio)
    return limpio, borrados


# ── Abstención: cuando no hay con qué responder (01-09-2026, prueba 5) ──
# Glosa FA0205, factura HUS0000603118, Dirección de Sanidad del Ejército:
# «DIFERENCIA EN CANTIDADES FACTURADAS FRENTE A LO REGISTRADO. SE GLOSA.»
# Sin servicio, sin CUPS, sin cantidades, sin fechas, sin un solo soporte.
#
# El motor produjo una defensa de manual: inventó una consulta médica, una
# historia clínica que «muestra que la consulta se realizó una sola vez», unos
# «informes de validación de cargos», dos cláusulas y una ley del subsistema
# militar. Todo bien redactado. Todo falso. Y pidió el levantamiento.
#
# Un modelo entrenado en plantillas no sabe abstenerse: ante el vacío rellena.
# Por eso la abstención no se le pide a la IA — se decide ANTES de llamarla, en
# código, y la llamada no se hace. Es la regla del proyecto desde el primer
# día: «sin evidencia, el dictamen dice "no existe evidencia suficiente"».
#
# Qué NO hace esta regla: no se abstiene por falta de soportes a secas. Una
# glosa que nombra el servicio, el CUPS, una cantidad con su unidad, una fecha,
# un contrato, una cláusula o el documento que echa de menos tiene con qué
# discutirse aunque no traiga PDF. Se abstiene solo cuando faltan LAS DOS cosas:
# los soportes y los elementos materiales de la objeción.
#
# Al probarla contra las cinco glosas de estrés, la primera versión se abstenía
# también en la prueba 3 (AU0201): esa glosa no nombra un servicio, pero sí un
# contrato, una cláusula y una autorización. Eso es discutible. Por eso la
# lista de elementos incluye lo contractual y lo documental, no solo lo
# clínico.
_RE_ELEMENTOS_MATERIALES = re.compile(
    r"\bCUPS\b|\b\d{2,}\b"  # un CUPS explícito, o cualquier número de dos cifras o más
    r"|\b\d{1,4}\s+(?:DOSIS|UNIDADES?|SESIONES|D[IÍ]AS|CONSULTAS?|PROCEDIMIENTOS?|"
    r"AMPOLLAS?|TABLETAS?|FRASCOS?|ESTANCIAS?|HORAS?)\b"  # una cantidad con su unidad
    r"|\b(?:CONSULTA|PROCEDIMIENTO|CIRUG[IÍ]A|MEDICAMENTO|INSUMO|ESTANCIA|"
    r"LABORATORIO|IMAGEN|RADIOGRAF|TOMOGRAF|ECOGRAF|HEMOGRAMA|TERAPIA|"
    r"HONORARIOS?|MATERIAL|OSTEOS[IÍ]NTESIS|INTERCONSULTA|URGENCIA|URGENTE)\w*\b"  # un servicio
    r"|\bCONTRATO\s+[A-Z0-9][A-Z0-9\-/\.]{3,}|\bCL[ÁA]USULA\b"  # lo contractual
    r"|\b(?:AUTORIZACI|SOPORTE|HISTORIA\s+CL[IÍ]NICA|EPICRISIS|RIPS|KARDEX|"
    r"TARIFA|UVB|SOAT|PERTINENCIA|ATENCI[OÓ]N|MIPRES)\w*\b"  # la causal o el documento
    r"|\bNO\s*P[BO]S\b",  # medicamento fuera del plan (MIPRES/alto costo)
    re.IGNORECASE,
)
_RE_FECHA_EN_TEXTO = re.compile(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b|\b\d{4}-\d{2}-\d{2}\b")


_RE_RELLENO_SIN_CONCEPTO = re.compile(
    r"GLOSA\s+SIN\s+CONCEPTO\s+ESPEC[IÍ]FICO\s+ASIGNADO", re.IGNORECASE
)


def concepto_sin_glosa(texto_glosa: str, codigo: str, valor: str) -> bool:
    """¿El concepto llegó sin la glosa de la entidad? Entonces no hay qué contestar.

    06-10-2026 (HUS0000468334, GL-4373). Del cuadro de conceptos de la factura
    salió «N/A - Glosa sin concepto específico asignado - CONSULTA DE URGENCIAS,
    POR ESPECIALISTA», $0 y sin entidad, y el motor escribió una defensa de
    «facturación» completa: contra una objeción que nadie conoce. «Glosa sin
    concepto específico asignado» no lo escribe la entidad; lo pone el sistema
    (`parsers_glosa._concepto_glosa`) cuando el código no existe.

    No es la abstención de `_glosa_sin_elementos`: aquélla le contesta a la
    entidad que precise su objeción, y aquí la que falta es la glosa misma.
    Es estrecha a propósito: sin código, sin valor, con el relleno del sistema
    y sin ninguna objeción reconocible. Una glosa sin código pero con valor o
    con su motivo —un correo de la entidad— se sigue analizando como siempre.
    """
    if (codigo or "").strip().upper() not in ("", "N/A"):
        return False
    texto = texto_glosa or ""
    if not _RE_RELLENO_SIN_CONCEPTO.search(texto):
        return False
    try:
        from app.utils.moneda import parse_valor_cop as _pvc_csg

        if (_pvc_csg(valor or "") or 0) > 0:
            return False
    except Exception:  # noqa: BLE001 — si no se puede leer, se sigue como antes
        return False
    resto = _RE_RELLENO_SIN_CONCEPTO.sub(" ", texto).upper()
    try:
        from app.services.glosa_ia_prompts import FAMILIAS_DE_OBJECION

        if any(fam[2].search(resto) for fam in FAMILIAS_DE_OBJECION):
            return False
    except Exception:  # noqa: BLE001 — sin la tabla no se puede afirmar que falte
        return False
    return True


def _glosa_sin_elementos(texto_glosa: str, contexto_pdf: str, cups: str = "") -> bool:
    """True cuando no hay con qué pronunciarse de fondo.

    Las dos condiciones a la vez —las dos, no una—:
      1. NINGÚN soporte adjunto (ni marca «DOCUMENTO:» ni texto de PDF, ni un
         CUPS verificado), y
      2. el texto de la glosa no identifica el servicio, ni el CUPS, ni una
         cantidad con su unidad, ni una fecha, ni un contrato, ni una cláusula,
         ni la causal o el documento que echa de menos.

    La línea de valores («VALOR FACTURADO: $… VALOR GLOSADO: $…») y el
    encabezado «CÓDIGO | FACTURA | ENTIDAD» no cuentan como elementos: los
    trae cualquier glosa, hasta la más vacía. Se quitan antes de mirar.
    """
    if (contexto_pdf or "").strip() or (cups or "").strip():
        return False
    # Se quita el ENCABEZADO y las CIFRAS de dinero, no la línea entera. La
    # primera versión descartaba cualquier línea que dijera «VALOR FACTURADO»,
    # y una glosa escrita en un solo renglón —«…SANCIÓN DEL 10 % AL VALOR
    # FACTURADO conforme a la Cláusula 18 del contrato…»— se borraba completa
    # y quedaba «vacía». Se abstenía de una glosa llena de elementos.
    # Se quita SOLO el prefijo «CÓDIGO | FACTURA |», no el resto de la línea. La
    # versión anterior comía hasta el fin de línea (`[^\n]*$`), y una glosa
    # escrita en un solo renglón —«FA0102 | HUS… | ASMET. SE COBRA RITUXIMAB
    # POR $4.500.000. NO SE ADJUNTA MIPRES…»— quedaba vacía y se abstenía: se
    # devolvía «no identifica el servicio» cuando el servicio estaba ahí. Ese
    # fue el falso positivo del Caso N (02-09-2026). El nombre de la entidad
    # queda en el cuerpo (no trae elementos por sí solo).
    cuerpo = re.sub(
        r"^\s*[A-Z]{2}\d{2,4}\s*\|\s*[A-Z0-9\-]+\s*\|\s*",  # «FA0205 | HUS… | »
        " ",
        texto_glosa or "",
        flags=re.IGNORECASE | re.MULTILINE,
    )
    cuerpo = re.sub(
        r"VALOR\s+(?:FACTURADO|GLOSADO|OBJETADO)\s*:?\s*\$?\s*[\d.,]+",
        " ",
        cuerpo,
        flags=re.IGNORECASE,
    )
    cuerpo = re.sub(r"\s+", " ", cuerpo).strip()
    if not cuerpo:
        return True
    if _RE_FECHA_EN_TEXTO.search(cuerpo):
        return False
    if _RE_ELEMENTOS_MATERIALES.search(cuerpo):
        return False
    # Una causal reconocible —mayor valor, sin autorización, falta tal
    # documento, cantidad de más— también es algo con qué discutir.
    try:
        from app.services.glosa_ia_prompts import FAMILIAS_DE_OBJECION

        if any(fam[2].search(cuerpo.upper()) for fam in FAMILIAS_DE_OBJECION):
            return False
    except Exception:  # noqa: BLE001 — sin tabla, se decide con lo de arriba
        pass
    return True


# El texto lo pidió el auditor palabra por palabra; se le agregó solo lo que
# hace falta para que quede claro qué se le pide a la entidad y que la
# respuesta se presenta en término.
ARGUMENTO_ABSTENCION = (
    "DEVOLUCIÓN ADMINISTRATIVA. NO EXISTE EVIDENCIA SUFICIENTE PARA PRONUNCIARSE "
    "DE FONDO. LA GLOSA INTERPUESTA POR LA ENTIDAD NO IDENTIFICA EL SERVICIO "
    "OBJETADO, NI LAS CANTIDADES EN CONFLICTO, NI APORTA SOPORTES DOCUMENTALES O "
    "FECHAS QUE PERMITAN EL ANÁLISIS DE PERTINENCIA O EL CÁLCULO DE "
    "EXTEMPORANEIDAD. SE SOLICITA AL ENTE PAGADOR PRECISAR LOS ELEMENTOS "
    "MATERIALES DE LA OBJECIÓN —SERVICIO, CANTIDAD FACTURADA, CANTIDAD "
    "REGISTRADA Y SOPORTE EN QUE SE FUNDA— PARA EMITIR UN CONCEPTO DE FONDO. "
    "ESTA RESPUESTA NO CONSTITUYE ACEPTACIÓN NI RECHAZO DE LA OBJECIÓN, Y SE "
    "PRESENTA DENTRO DEL TÉRMINO LEGAL PARA PRESERVAR EL DERECHO DE CONTRADICCIÓN "
    "DEL PRESTADOR."
)


def _parrafo_contrato_ajeno(texto_glosa: str, ficha_contrato: Optional[dict], eps: str = "") -> str:
    """Refuta el contrato ajeno en el que la entidad funda su glosa.

    Cadena vacía cuando no hay nada que refutar: la entidad no citó contrato,
    citó el correcto, o el motor no sabe cuál es el de esta EPS —y sin saberlo
    no se puede afirmar que el citado sea ajeno—.

    Se nombra al VERDADERO titular cuando la malla lo conoce. Eso es lo que
    hace la refutación verificable: la entidad puede comprobarlo y no le queda
    margen. Cuando no se conoce, se dice lo único sostenible: que no consta
    como la relación con esta entidad.
    """
    citados = _contratos_citados_en_glosa(texto_glosa)
    if not citados:
        return ""
    numero_real = str((ficha_contrato or {}).get("numero") or "").strip()
    if not numero_real or "SIN CONTRATO" in numero_real.upper():
        return ""

    from app.services.malla_contractual import _clave_numero, titular_del_contrato

    # La ficha trae la advertencia pegada al número cuando la vigencia terminó.
    _limpio_real = numero_real.split(":", 1)[-1].split("(")[0].strip()
    clave_real = _clave_numero(_limpio_real)
    ajenos = [
        c
        for c in citados
        if clave_real
        and _clave_numero(c)
        and _clave_numero(c) not in clave_real
        and clave_real not in _clave_numero(c)
    ]
    if not ajenos:
        return ""

    invocado = ajenos[0]
    titular = titular_del_contrato(invocado)
    partes = [
        f"LA OBJECIÓN SE FUNDAMENTA EN EL CONTRATO {invocado.upper()}, QUE NO "
        "CORRESPONDE A LA RELACIÓN CONTRACTUAL VINCULANTE CON ESTA ENTIDAD."
    ]
    if titular:
        partes.append(
            f"DICHO CONTRATO SE ENCUENTRA SUSCRITO CON {titular.upper()}, "
            "PERSONA JURÍDICA DISTINTA DE LA ENTIDAD OBJETANTE."
        )
    _con_eps = f" SUSCRITO CON {eps.upper()}" if eps.strip() else ""
    partes.append(f"LA RELACIÓN CONTRACTUAL APLICABLE ES EL {_limpio_real.upper()}{_con_eps}.")
    partes.append(
        "TODA CAUSAL DERIVADA DE UN CONTRATO AJENO CARECE DE VALIDEZ FRENTE AL "
        "PRESTADOR, POR APLICACIÓN DEL PRINCIPIO DE RELATIVIDAD DE LOS CONTRATOS "
        "(ART. 1602 DEL CÓDIGO CIVIL): EL CONTRATO ES LEY PARA LAS PARTES QUE LO "
        "SUSCRIBEN, Y NO PRODUCE EFECTOS FRENTE A QUIEN NO ES PARTE. SE SOLICITA "
        "A LA ENTIDAD PRECISAR LA CLÁUSULA DEL CONTRATO QUE SÍ NOS VINCULA EN LA "
        "QUE PRETENDE FUNDAR SU OBJECIÓN."
    )
    return " ".join(partes)


# ── Accidente de tránsito: quién paga primero, y quién lo prueba (02-09-2026) ──
# Caso 6 (CO4601, COOSALUD). La entidad gloso toda la factura porque el hospital
# «no acredita el agotamiento de la cobertura del SOAT». Sin un solo PDF, el
# dictamen afirmó que la carga de probar el agotamiento era de la entidad («carga
# dinámica»), que la Res. 2284 «confirma que los servicios deben ser reconocidos»
# y omitió el Decreto 780 de 2016. Tres invenciones en un párrafo.
#
# La regla, en Colombia, es al revés: la IPS factura al SOAT, la IPS obtiene de la
# aseguradora el certificado de agotamiento, y la IPS lo aporta. Sin certificado
# entre los soportes, lo único sostenible es el orden de cobertura y anunciar el
# documento. Eso se decide acá, en código, no en el prompt.
def _es_glosa_cobertura_soat(texto_glosa: str) -> bool:
    from app.services.glosa_ia_prompts import es_glosa_cobertura_soat

    return es_glosa_cobertura_soat(texto_glosa)


def _hay_certificado_agotamiento(contexto_pdf: str) -> bool:
    from app.services.glosa_ia_prompts import hay_certificado_agotamiento

    return hay_certificado_agotamiento(contexto_pdf)


# Lo que el escrito NO puede decir sin el certificado. Se evalúa por ORACIÓN,
# con las palabras en cualquier orden: «demostrar el agotamiento corresponde a
# la entidad» y «corresponde a la entidad demostrar el agotamiento» son la
# misma mentira dicha al revés.
_RE_NIEGA = re.compile(
    r"\bNO\s+(?:SE\s+)?(?:AFIRMA|ACREDITA|SOSTIENE)|\bSIN\s+(?:EL\s+)?CERTIFICADO|\bNO\s+CONSTA",
    re.IGNORECASE,
)


def _oracion_afirma_agotamiento(o: str) -> bool:
    u = o.upper()
    if _RE_NIEGA.search(u):
        return False
    tiene = lambda *ws: all(re.search(w, u) for w in ws)  # noqa: E731
    # «se agotó el tope / la cobertura está agotada / póliza agotada»
    if tiene(r"\bAGOT[ÓO]\b|\bAGOTAD[OA]\b", r"\bTOPE\b|\bCOBERTURA\b|\bP[ÓO]LIZA\b"):
        return True
    # «el certificado se aportó / obra / está anexo»
    if tiene(
        r"CERTIFICA(?:DO|CI[ÓO]N)",
        r"\bAPORT[ÓO]\b|\bAPORTAD[OA]\b|\bADJUNT[OA]\b|\bANEXAD[OA]\b|\bOBRA\b",
    ):
        return True
    # carga dinámica aplicada al agotamiento / a la entidad pagadora
    if tiene(r"CARGA\s+DIN[ÁA]MICA", r"AGOTAMIENTO|\bSOAT\b|\bADRES\b|ENTIDAD\s+PAGADORA|\bEPS\b"):
        return True
    # «corresponde a la entidad demostrar/probar/acreditar el agotamiento»
    if tiene(r"\bENTIDAD\b|\bEPS\b|PAGADORA", r"DEMOSTRAR|PROBAR|ACREDITAR", r"AGOTAMIENTO"):
        return True
    # Res. 2284 como regla de pago/reconocimiento
    if tiene(r"2284", r"RECONOC|DEB[AE]N?\s+SER\s+PAGAD|SIN\s+AGOTAR|TOPES?"):
        return True
    return False


def _afirmaciones_soat_sin_respaldo(
    argumento: str, con_certificado: bool
) -> "tuple[str, list[str]]":
    """Borra del argumento las oraciones que no se pueden sostener sin el
    certificado. Devuelve `(argumento_limpio, oraciones_borradas)`. Con
    certificado entre los soportes no se toca nada."""
    if not argumento or con_certificado:
        return argumento, []
    oraciones = re.split(r"(?<=[.;])\s+", argumento)
    quedan, borradas = [], []
    for o in oraciones:
        if _oracion_afirma_agotamiento(o):
            borradas.append(o.strip()[:160])
        else:
            quedan.append(o)
    if not borradas:
        return argumento, []
    limpio = re.sub(r"\s{2,}", " ", " ".join(quedan)).strip()
    return limpio, borradas


def _parrafo_cobertura_soat(eps: str, con_certificado: bool) -> str:
    """El párrafo de cobertura SOAT/ADRES, armado en Python.

    Dice lo verificable —el orden de cobertura del Decreto 780 de 2016— y, sin
    certificado, deja constancia de que se aportará y pide a la entidad precisar
    el tope que considera no agotado. NO afirma que el tope se agotó: eso solo
    lo prueba el certificado de la aseguradora, que obtiene y aporta la IPS.
    """
    # 08-09-2026: con la EPS en «OTRA / SIN DEFINIR» salía «SE SOLICITA A
    # OTRA / SIN DEFINIR PRECISAR EL TOPE» — el marcador de la pantalla en el
    # texto radicable, como si fuera el nombre de la entidad.
    ent = ENTIDAD_SIN_IDENTIFICAR if _es_eps_generica(eps) else str(eps).upper().strip()
    base = (
        "EN CUANTO A LA OBJECIÓN POR TOPES DEL SOAT Y DEL ADRES: EL ORDEN DE "
        "COBERTURA EN ACCIDENTES DE TRÁNSITO ES EL QUE FIJA EL DECRETO 780 DE 2016 "
        "(RÉGIMEN ECAT/SOAT): LA PÓLIZA SOAT RESPONDE EN PRIMER LUGAR HASTA SU TOPE, "
        "AGOTADO ÉSTE RESPONDE EL ADRES, Y SOLO DESPUÉS LA ENTIDAD PROMOTORA DE SALUD. "
    )
    if con_certificado:
        return base + (
            "EL AGOTAMIENTO DE LA COBERTURA DEL SOAT SE ACREDITA CON EL CERTIFICADO DE "
            "LA ASEGURADORA QUE OBRA ENTRE LOS SOPORTES DE ESTA RESPUESTA, POR LO QUE "
            f"LA FACTURACIÓN A {ent} PROCEDE EN EL ORDEN LEGAL."
        )
    return base + (
        "ESTA INSTITUCIÓN NO AFIRMA EN ESTE ESCRITO QUE EL TOPE SE ENCUENTRE AGOTADO: "
        "ESE HECHO SE ACREDITA ÚNICAMENTE CON EL CERTIFICADO DE AGOTAMIENTO EXPEDIDO "
        "POR LA ASEGURADORA, QUE ESTA IPS GESTIONA Y APORTARÁ COMO SOPORTE. ENTRE TANTO, "
        f"SE SOLICITA A {ent} PRECISAR EL TOPE Y EL VALOR QUE CONSIDERA NO AGOTADOS, "
        "PARA CONCILIAR SOBRE CIFRAS Y NO SOBRE SUPUESTOS."
    )


# Un tope de verdad, para las causales que no son de tarifa (revisión 30-09).
_RE_TOPE_DE_VERDAD = re.compile(
    r"TOPE\s+(?:CONTRACTUAL|PACTADO|M[ÁA]XIMO)|SUPERA\s+EL\s+TOPE|EXCEDE\s+EL\s+TOPE",
    re.IGNORECASE,
)


def _parrafo_tarifario_determinista(
    texto_glosa: str,
    ficha_contrato: Optional[dict],
    valor_objetado: str = "",
    *,
    eps: Optional[str] = None,
    fecha_hecho=None,
    codigo: str = "",
    cuenta=None,
) -> str:
    """El párrafo que contesta el tope contractual, armado en Python.

    01-09-2026. Pedido del auditor después de tres corridas: «el modelo no es
    confiable para armar el párrafo del tope contractual, sácalo del prompt».
    Tiene razón y la evidencia lo respalda — ante «EL VALOR UNITARIO DEL CLAVO
    SUPERA EL TOPE CONTRACTUAL» la IA escribió, en corridas distintas, nada y
    después «EL VALOR FACTURADO SE AJUSTA A LA COMPLEJIDAD DEL PROCEDIMIENTO».

    Este párrafo no se le pide a nadie: se arma con lo que el motor YA SABE de
    la malla contractual y se inyecta tal cual. Cadena vacía cuando la glosa no
    objeta dinero, que es cuando no hace falta.

    Qué dice y qué NO dice. Afirma tres cosas verificables —qué contrato rige,
    qué tarifa resulta de él, y que un tope debe constar por escrito— y le pide
    a la entidad la cláusula. NO afirma que el valor cobrado sea correcto: eso
    depende del tarifario y de la fecha del servicio, y el motor no siempre los
    tiene. Prometer más de lo que se puede probar es lo que hace que la entidad
    ratifique.
    """
    from app.services.glosa_ia_prompts import FAMILIAS_DE_OBJECION

    fam = next((f for f in FAMILIAS_DE_OBJECION if f[0] == "tarifa"), None)
    if not texto_glosa:
        return ""
    texto_up = texto_glosa.upper()
    es_de_tarifa = str(codigo or "").strip().upper().startswith("TA")
    # 30-09-2026 (revisión de la batería). En una glosa de tarifa, la familia
    # entera («MAYOR VALOR», «VALOR UNITARIO», «TARIFA PACTADA»…). En otra
    # causal, solo un tope de verdad: con la familia entera, un FA0701 que dice
    # «VALOR UNITARIO $ 38.000» recibía «EL TOPE QUE ALEGA». Quien llama sin el
    # código (las pruebas del 01-09) sigue con la familia entera.
    if es_de_tarifa or not codigo:
        habla_de_tope = bool(fam is not None and fam[2].search(texto_up))
    else:
        habla_de_tope = bool(_RE_TOPE_DE_VERDAD.search(texto_up))
    # 30-09-2026 (aprobado por Yesid, «Tarifas: el motor pone la cuenta»). En
    # una glosa TA que no habla de tope, el párrafo va solo con la fecha del
    # servicio y un contrato de la malla que la cubra: ahí la premisa aprobada el
    # 16-09 (`_premisa_del_contrato`) dice cuál rige y con qué tarifa, sin
    # suponer nada. Sin fecha o fuera del plazo, el motor no sabe cuál tarifa
    # rige y no la afirma.
    contrato_vigente = None
    if eps and fecha_hecho is not None:
        try:
            from app.services.malla_contractual import vigente as _vigente

            contrato_vigente = _vigente(eps, fecha_hecho)
        except Exception:  # noqa: BLE001 — sin la malla, como antes
            contrato_vigente = None
    if not habla_de_tope and not (es_de_tarifa and contrato_vigente is not None):
        return ""

    ficha = ficha_contrato or {}
    numero = str(ficha.get("numero") or "").strip()
    tarifa = str(ficha.get("tarifa") or "").strip()
    vencida = bool(ficha.get("_vigencia_vencida"))
    sin_contrato = not numero or "SIN CONTRATO" in numero.upper()

    partes: list[str] = ["EN CUANTO A LA OBJECIÓN TARIFARIA:"]
    if contrato_vigente is not None:
        partes.append(_premisa_del_contrato(eps, fecha_hecho).strip())
    elif sin_contrato and eps and _hay_contrato_en_la_malla(eps):
        # El plazo corrió (o no había empezado) pero el contrato existe: la
        # premisa del 16-09 lo dice así. La frase de abajo lo negaba —«NO
        # EXISTE ACUERDO DE VOLUNTADES SUSCRITO»— al Dispensario y a NUEVA EPS.
        partes.append(_premisa_del_contrato(eps, fecha_hecho).strip())
    elif sin_contrato:
        partes.append(
            "NO EXISTE ACUERDO DE VOLUNTADES SUSCRITO CON LA ENTIDAD, DE MODO QUE "
            "NO HAY TOPE CONTRACTUAL QUE PUEDA INVOCARSE. A FALTA DE PACTO, LAS "
            "ATENCIONES SE LIQUIDAN A TARIFA SOAT PLENA, SIN DESCUENTO ALGUNO, "
            "PUES NINGÚN DESCUENTO ES APLICABLE SIN PACTO EXPRESO."
        )
    elif vencida:
        # La ficha trae la advertencia pegada al número («CONTRATO CON VIGENCIA
        # TERMINADA: 02-01-…»). Para el párrafo se usa el número solo: la
        # advertencia ya va en su propio recuadro y repetirla aquí sonaría a
        # muletilla, no a argumento.
        _num_limpio = numero.split(":", 1)[-1].strip() if ":" in numero else numero
        _num_limpio = _num_limpio.split("(")[0].strip() or numero
        partes.append(
            f"EL CONTRATO {_num_limpio.upper()} NO SE ENCUENTRA VIGENTE, POR LO QUE "
            "MAL PUEDE LA ENTIDAD INVOCAR UN TOPE DERIVADO DE ÉL SIN PRECISAR LA "
            "FECHA DE PRESTACIÓN Y LA CLÁUSULA APLICABLE."
        )
        if tarifa:
            _tar_corta = tarifa.split("—")[0].split(".")[0].strip() or tarifa
            partes.append(f"BASE TARIFARIA APLICABLE: {_tar_corta.upper()}.")
    else:
        # La ficha a veces trae la palabra dentro del número («CONTRATO S-13-…»):
        # salía «POR EL CONTRATO CONTRATO S-13-…».
        _num = re.sub(r"^CONTRATO\s+", "", numero, flags=re.IGNORECASE)
        partes.append(
            f"LAS ATENCIONES SE RIGEN POR EL CONTRATO {_num.upper()}"
            + (f", CUYA TARIFA PACTADA ES {tarifa.upper()}" if tarifa else "")
            + "."
        )

    # La cuenta del motor (`generador.tarifas.cuenta_de_tarifa`), con cifras
    # comprobadas del anexo del contrato vigente. Sin repetir el número del
    # contrato si la premisa ya lo nombró. Solo con contrato vigente a la fecha.
    _texto_cuenta = (
        cuenta.texto(" ".join(partes)) if hasattr(cuenta, "texto") else str(cuenta or "")
    )
    if contrato_vigente is None:
        _texto_cuenta = ""
    if _texto_cuenta.strip():
        partes.append(_texto_cuenta.strip())
    if habla_de_tope:
        partes.append(
            "LA ENTIDAD NO IDENTIFICA LA CLÁUSULA NI EL ANEXO DONDE CONSTARÍA EL "
            "TOPE QUE ALEGA. SE SOLICITA QUE LO PRECISE: UN TOPE QUE NO CONSTA POR "
            "ESCRITO EN EL ACUERDO NO ES OPONIBLE AL PRESTADOR. LA SUSTITUCIÓN "
            "UNILATERAL DE LA TARIFA EN VÍA DE GLOSA VULNERA EL PRINCIPIO PACTA "
            "SUNT SERVANDA (ART. 1602 DEL CÓDIGO CIVIL) Y LA BUENA FE CONTRACTUAL "
            "(ART. 871 DEL CÓDIGO DE COMERCIO), Y REQUIERE ACUERDO MODIFICATORIO "
            "ENTRE LAS PARTES."
        )
    # Sin cifra no se pide el desglose de «$ 0.00 OBJETADOS» (revisión 30-09).
    _hay_valor = str(valor_objetado or "").strip() not in ("", "$ 0.00", "$0.00", "$ 0", "0")
    if _hay_valor:
        partes.append(
            f"SE SOLICITA EL DESGLOSE ARITMÉTICO DE LOS {valor_objetado} OBJETADOS: "
            + (
                "VALOR UNITARIO RECONOCIDO, TOPE QUE SE APLICA Y NORMA O CLÁUSULA QUE LO SUSTENTA."
                if habla_de_tope
                else "EL VALOR QUE RECONOCE Y LA CLÁUSULA O LA NORMA EN QUE SE APOYA."
            )
        )
    return " ".join(partes)


def _antes_de_la_peticion(argumento: str, parrafo: str) -> str:
    """El párrafo del motor, justo antes de la oración de la petición.

    30-09-2026 (batería de prueba). El párrafo de tarifa del motor (01-09-2026)
    se pegaba DESPUÉS de la petición, y `truncar_despues_de_levantamiento` —que
    corta todo lo que va después de «SE SOLICITA… LEVANTAMIENTO… DE LA GLOSA»—
    lo borraba: no salió en ningún escrito de tarifa de la batería. Antes de la
    petición sobrevive, y la petición sigue de última. Sin petición, al final,
    como antes.
    """
    from app.services.dictamen_postprocesor import _CIERRE_ANCLA, _RE_FIN_ORACION

    texto = argumento or ""
    if not parrafo:
        return texto
    m = _CIERRE_ANCLA.search(texto)
    if not m:
        # Una petición con otra forma («SE SOLICITA A COOSALUD EL RETIRO DE LA
        # GLOSA»): la última (revisión del 30-09).
        sueltas = list(_RE_PETICION_SUELTA.finditer(texto))
        m = sueltas[-1] if sueltas else None
    if not m:
        return (texto.rstrip() + " " + parrafo.strip()).strip()
    inicio = 0
    # Los finales de oración, más el punto que precede al numeral de una lista
    # («… LO PRIMERO. 2. SE SOLICITA…»), que `_RE_FIN_ORACION` no cuenta porque
    # lo sigue un número.
    finales = sorted(
        list(_RE_FIN_ORACION.finditer(texto, 0, m.start()))
        + list(_RE_PUNTO_ANTES_DE_NUMERAL.finditer(texto, 0, m.start())),
        key=lambda x: x.start(),
    )
    for fin in finales:
        # «2.» de una lista numerada no cierra la oración: abre la siguiente. Es
        # número de lista solo si viene después de otra oración o al comienzo;
        # el «12.» de «CONFORME AL ARTÍCULO 12. SE SOLICITA…» sí la cierra.
        if _RE_NUMERAL_DE_LISTA.search(texto, max(0, fin.start() - 8), fin.end()):
            continue
        # Si la oración cierra dentro de una cita o un paréntesis, el párrafo
        # va después del cierre, no dentro de la cita.
        j = k = fin.end()
        while k < len(texto) and texto[k] in " \t»\"”’')]":
            k += 1
        # «ETC.» a mitad de oración («INSUMOS, ETC.) Y SE SOLICITA») no la
        # cierra; si la petición arranca justo después, sí.
        if re.search(r"\bETC\.$", texto[max(0, fin.start() - 4) : fin.end()], re.I) and (
            k < m.start()
        ):
            continue
        inicio = j + len(texto[j:k].rstrip())
    if inicio == 0:
        # La petición está en la primera oración: el párrafo no puede quedar
        # antes de «ESE HUS NO ACEPTA…». Va al final.
        return (texto.rstrip() + " " + parrafo.strip()).strip()
    return (texto[:inicio].rstrip() + " " + parrafo.strip() + " " + texto[inicio:].lstrip()).strip()


_RE_PUNTO_ANTES_DE_NUMERAL = re.compile(r"(?<![\d.])\.(?=\s+\d{1,2}\.\s)")
# «2.» como número de lista: al comienzo del texto o después de otra oración.
# `^` solo es el comienzo del texto, aunque la búsqueda empiece más adelante.
_RE_NUMERAL_DE_LISTA = re.compile(r"(?:^|[.:;])\s*\d{1,2}\.$")

# La petición cuando no tiene la forma de siempre («SE SOLICITA … LEVANTAMIENTO …
# DE LA GLOSA»): cualquier «SE SOLICITA» que termine hablando de la glosa.
_RE_PETICION_SUELTA = re.compile(r"\bSE\s+SOLICITA\b[^.]{0,200}?\bGLOSA\b", re.IGNORECASE)


# Con qué NO puede empezar el nombre de un servicio. Si el renglón arranca por
# una de estas, lo que quedó es un jirón de frase, no una descripción.
_ARRANQUES_ROTOS = (
    "DE ",
    "DEL ",
    "EN ",
    "AL ",
    "POR ",
    "PARA ",
    "CON ",
    "SIN ",
    "Y ",
    "O ",
    "QUE ",
    "LA ",
    "EL ",
    "LOS ",
    "LAS ",
    "UN ",
    "UNA ",
    "SE ",
    "SU ",
)


def _es_descripcion_rota(descripcion: str) -> bool:
    """True si lo que quedó no alcanza para nombrar un servicio.

    Tres señales, cualquiera basta: empieza por preposición o artículo, es
    demasiado corta para nombrar nada, o no tiene ni una palabra con cuerpo.
    """
    d = (descripcion or "").strip().upper()
    if not d:
        return False  # vacío lo maneja el llamador: no hay nada que rotular
    if d.startswith(_ARRANQUES_ROTOS):
        return True
    if len(d) < 8:
        return True
    return not re.search(r"[A-ZÁÉÍÓÚÑ]{5,}", d)


# El renglón del concepto (`_RENGLON_DEL_CONCEPTO`) y su lector
# (`_servicio_del_renglon_del_concepto`) viven en app/utils/parsers_glosa.py
# desde el 24-09-2026: el extractor de CUPS también los usa. El lector se
# importa arriba.


def _linea_servicio_determinista(
    cups: str, servicio_del_modelo: str, texto_glosa: str, codigo_glosa: str = ""
) -> str:
    """El renglón «Servicio objetado» lo arma el motor, no el modelo.

    01-09-2026, refactor pedido por el auditor: «el LLM nunca más tendrá acceso
    a escribir la línea Servicio objetado ni las tarifas».

    Tiene razón en el fondo. Ese renglón no es redacción, es un dato: qué se
    facturó. Pedírselo a un modelo generativo y después limpiar lo que devuelve
    es hacer el trabajo dos veces y perder una de cada tantas.

    De dónde sale, en este orden:

      1. Si el CUPS está en el catálogo oficial → su DESCRIPCIÓN OFICIAL más el
         código. Es el caso bueno: dato verificable, la entidad lo cruza y lo
         encuentra.
      2. Si hay CUPS pero NO está en el catálogo (el caso real de esta factura:
         215601 sale de los PDF y no figura) → la descripción que haya, SIN el
         código. Poner un código que la entidad no encuentra es lo que le sirve
         para ratificar; el aviso de «revise el código» ya se lo da aparte.
      3. Si no hay CUPS → la descripción disponible, sin código.

    La descripción del modelo se usa como último recurso y SIEMPRE se le quita
    la causal: nunca aporta el código, porque el código no se lo pedimos a él.

    24-09-2026 (CL0101 de la HUS0000538275, GL-4638): antes que la del modelo,
    la descripción que la propia glosa le da al servicio. Salió «Servicio
    objetado: PROCEDIMIENTO QUIRÚRGICO» —lo que escribió el modelo— cuando lo
    objetado era la estancia: el renglón del concepto decía «CUPS 129A02H -
    INTERNACION ADULTOS COMPLEJIDAD ALTA HABITACION MULTIPLE - Valor
    objetado…», pero 129A02H no es un CUPS del catálogo y el extractor ni lo
    reconoció. Ese renglón es el dato de qué se facturó; se lee de ahí.
    """
    _desc_oficial = ""
    cups = (cups or "").strip()
    renglon = _servicio_del_renglon_del_concepto(texto_glosa, cups)
    if renglon and cups and _cups_esta_en_catalogo(cups) and renglon[0].upper() != cups.upper():
        # Un CUPS ya reconocido en el catálogo no lo reemplaza otro código.
        renglon = None
    if renglon and _es_descripcion_rota(renglon[1]):
        # «OXIGENO», «SUTURA»: nombres cortos pero ciertos. Antes que dejar
        # «NO ESPECIFICADO EN LA GLOSA», se sigue como antes.
        renglon = None
    if renglon:
        # El código del renglón manda sobre el extraído: en el AU0601 de la
        # misma factura el extractor tomó «2230», que es la referencia del
        # drenaje («…SIN CONECTOR-REF: 2230»), y no el código FMQ943.
        cups = renglon[0]
    if cups:
        try:
            from app.services.cups_soat_service import descripcion_cups

            _desc_oficial = (descripcion_cups(cups) or "").strip()
        except Exception:  # sin catálogo no se inventa nada
            _desc_oficial = ""

    en_catalogo = bool(cups) and _cups_esta_en_catalogo(cups)
    if _desc_oficial:
        descripcion = _desc_oficial
    elif renglon:
        descripcion = renglon[1]
    else:
        # Las dos limpiezas, encadenadas: la primera se ocupa del código
        # rotulado («código CL4506»), la segunda del código a secas entre
        # paréntesis («(CL4506)»). Ninguna cubre sola las dos formas.
        descripcion = _quitar_causal_propia_del_cuerpo(
            _quitar_causal_del_servicio((servicio_del_modelo or "").strip(), codigo_glosa),
            codigo_glosa,
        )
    # Último cepillado sobre la DESCRIPCIÓN (no sobre el dictamen): acá sí se
    # puede barrer el código en cualquier forma —«[CL4506]», «ref. CL4506»—
    # porque este string es solo el nombre del servicio, y ahí la causal de la
    # entidad nunca pinta nada. Es la prueba de por qué las redes no sobran
    # aunque el modelo pierda el control del renglón: el texto que él escribe
    # sigue llegando por otro campo.
    _cod = (codigo_glosa or "").upper().strip().replace("-", "").replace(" ", "")
    if descripcion and re.fullmatch(r"[A-Z]{2}\d{2,4}", _cod):
        descripcion = re.sub(
            rf"[(\[]?\s*(?:c[óo]digo|cups|ref\.?)?\s*[:\-]?\s*{_cod[:2]}\s*-?\s*{_cod[2:]}\s*[)\]]?",
            "",
            descripcion,
            flags=re.IGNORECASE,
        )
    descripcion = re.sub(r"\s{2,}", " ", descripcion or "").strip(" .,;:–—-")
    # 01-09-2026 (PRUEBA 3, AU0201) — SALIÓ «Servicio objetado: DE URGENCIAS».
    # La glosa no nombraba ningún procedimiento y no había CUPS, así que la
    # extracción se quedó con un jirón de frase. Un renglón que empieza por
    # preposición no es el nombre de un servicio: es lo que sobró de recortar.
    #
    # Decirlo así —«NO ESPECIFICADO EN LA GLOSA»— es más honesto y más útil:
    # el gestor ve que ese dato falta y lo completa, en vez de radicar una
    # frase rota que la entidad lee como descuido.
    if _es_descripcion_rota(descripcion):
        return "NO ESPECIFICADO EN LA GLOSA"
    if not descripcion:
        return ""
    return f"{descripcion} (CUPS {cups})" if en_catalogo else descripcion


# ── Preposición colgando, y renglón que termina en guion ────────────────
#
# 15-09-2026. Lo mismo, en seis dictámenes de las tres tandas de la mesa:
#
#   «...POR CONCEPTO DE DIFERENCIA TARIFARIA SOBRE, INTERPUESTA POR...»
#   «...POR CONCEPTO DE AUSENCIA DE SOPORTE DE DISPOSITIVOS MEDICOS SOBRE,...»
#   «...DE DISPOSITIVOS MEDICOS FACTURADOS BAJO, INTERPUESTA POR...»
#   «Servicio objetado: DISPOSITIVOS MEDICOS -»
#   «Servicio objetado: PROCEDIMIENTO QUIRURGICO FACTURADO BAJO»
#
# Sale de una plantilla del estilo «...DE {concepto} SOBRE {servicio}, ...»
# cuando {servicio} viene vacío: queda la preposición sola contra la coma. En
# español ninguna preposición va pegada a una coma o a un punto, así que
# quitarla no puede romper una frase correcta.
_RE_PREPOSICION_COLGANDO = re.compile(
    r"\s+(?:SOBRE|BAJO|PARA|CON|ANTE|TRAS|DESDE|HACIA|MEDIANTE|DURANTE|SEG[ÚU]N|"
    r"ENTRE|HASTA|DE|EN|POR|A)\s*(?=[,.;:])",
    re.IGNORECASE,
)
# Un renglón que se queda a medias: termina en separador («... MEDICOS -») o
# en una preposición suelta («... FACTURADO BAJO»). Un párrafo bien escrito no
# termina en ninguna de las dos cosas, así que el recorte es seguro.
_RE_RENGLON_A_MEDIAS = re.compile(
    r"(?:[ \t]*[-–—:;,]+|[ \t]+(?:SOBRE|BAJO|PARA|CON|ANTE|TRAS|DESDE|HACIA|"
    r"MEDIANTE|DURANTE|SEG[ÚU]N|ENTRE|HASTA|DE|EN|POR)(?=[ \t]*$))+[ \t]*$",
    re.MULTILINE | re.IGNORECASE,
)


def limpiar_frases_a_medias(texto: str) -> str:
    """Quita la preposición que quedó sola contra una coma y el separador que
    cuelga al final de un renglón. No toca nada más.

    NO TOCA LOS RENGLONES CON ETIQUETAS. La regla del final de renglón borraría
    el «;» que cierra una declaración de CSS —`padding:12px;`— y dejaría el
    estilo roto dentro del escrito. Es exactamente el defecto que se corrigió
    esta misma mañana en el limpiador de citas: un reemplazo que cruza una
    etiqueta termina imprimiendo código en el papel que lee la EPS.
    """
    if not texto:
        return texto
    salida = []
    for renglon in texto.split("\n"):
        if "<" in renglon or ">" in renglon:
            salida.append(renglon)
            continue
        limpio = _RE_PREPOSICION_COLGANDO.sub("", renglon)
        salida.append(_RE_RENGLON_A_MEDIAS.sub("", limpio))
    return "\n".join(salida)


# ── La frase que quedó partida a la mitad ────────────────────────────────
# 15-09-2026 (mesa de pruebas, tanda 3). La glosa #3049 de FAMISANAR salió con
# «…LO CUAL ES APLICABLE AL PRESENTE SERVICIO.OS A LA UVB MENOS CINCO POR
# CIENTO.». Ese «.OS» es el rabo de una palabra: una de las redes borró la
# cláusula inventada que el modelo decía transcribir y el corte cayó dentro de
# una palabra, dejando pegado al punto un pedazo sin sentido. La entidad lo lee
# como un escrito mal armado, y con razón.
#
# Acá no se intenta adivinar qué decía la frase —eso sería inventar—: se borra
# la oración mutilada completa, desde el pedazo hasta el punto siguiente. Lo
# que quedaba antes del punto, que sí está bien escrito, no se toca.
#
# Un punto pegado a letras no es español normal, pero hay excepciones legítimas
# y por eso se excluyen: las abreviaturas llevan punto DESPUÉS («S.A.S.»,
# «EE.UU.»), los artículos llevan número («ART.87»), y un pedazo que además
# sea una palabra de verdad («…SERVICIO.LA ENTIDAD…») es un espacio que falta,
# no una mutilación: ese caso no se toca porque borrar sería perder texto bueno.
_PEDAZOS_QUE_SI_SON_PALABRA = frozenset(
    """A E O U Y I II III IV V VI VII VIII IX X EL LA LO DE EN SE ES SI NO AL SU
    UN SU LOS LAS DEL CON POR QUE SUS ESE ESA UNA HUS EPS IPS UCI PBS CUP ART NUM
    INC LIT PAR CAP PAG SAS NIT IVA RES DEC LEY""".split()
)
_RE_FRASE_MUTILADA = re.compile(
    r"\.(?P<pedazo>[A-ZÁÉÍÓÚÑ]{1,3})(?=\s)[^.<>]{0,400}\.",
)
# 29-09-2026 (GL-4677) — la extensión de un archivo tampoco es el rabo de una
# palabra. «EN EL DOCUMENTO HEV_900006037_HUS542954.PDF (PÁG. 2) DETALLA…»
# salió «…HUS542954. 2) DETALLA…»: esta red tomó «.PDF (PÁG.» por una frase
# mutilada y se la llevó. Con coma detrás («.PDF, PÁG. 1») no pasaba.
# Sin «RAR»: es el final de DEMOSTRAR o REGISTRAR, y ahí sí puede haber un
# rabo mutilado (revisión del 29-09).
_EXTENSIONES_DE_ARCHIVO = frozenset(
    "PDF XML TXT JPG PNG TIF GIF BMP DOC XLS CSV ZIP HTM MSG RTF".split()
)


def _quitar_frase_mutilada(texto: str) -> str:
    """Borra la oración que quedó empezando con el rabo de una palabra.

    Trabaja SOLO sobre el texto que está fuera de las etiquetas: dentro de una
    etiqueta viven los estilos, y un reemplazo que cruce una etiqueta termina
    imprimiendo código en el papel que lee la entidad (ya pasó una vez).
    """
    if not texto or "." not in texto:
        return texto

    def _sub(m: "re.Match[str]") -> str:
        pedazo = m.group("pedazo").upper()
        if pedazo in _PEDAZOS_QUE_SI_SON_PALABRA or pedazo in _EXTENSIONES_DE_ARCHIVO:
            return m.group(0)
        logger.warning(
            f"[FRASE-MUTILADA] se borró una oración que empezaba con el rabo de "
            f"una palabra («.{m.group('pedazo')} …»): {m.group(0)[:90]}"
        )
        return "."

    return "".join(
        parte if parte.startswith("<") else _RE_FRASE_MUTILADA.sub(_sub, parte)
        for parte in re.split(r"(<[^>]*>)", texto)
    )


def _limpiar_linea_servicio_objetado(dictamen: str, codigo_glosa: str) -> str:
    """Saca el código de la glosa de la línea «Servicio objetado», y solo de ahí.

    01-09-2026 (GL-149), pedido del auditor: «si detectas CL4506 en la línea de
    Servicio objetado, destrúyelo».

    Las otras dos redes ya lo hacen y funcionan contra el texto exacto que salió
    en pantalla — se comprobó. Esta es la tercera y ataca la LÍNEA, no el
    patrón: si mañana el modelo lo escribe de una forma que las otras no
    contemplan («ref. CL4506», «[CL4506]», el código suelto al final), acá cae
    igual, porque en ese renglón el código de la objeción no pinta nada.

    Un ajuste al pedido: NO se reemplaza por «el string extraído de la
    descripción quirúrgica». Ese texto vendría de la nota operatoria y no es el
    nombre del servicio facturado; ponerlo ahí sería cambiar una imprecisión por
    un dato inventado. El código se borra y queda la descripción que el motor ya
    tenía, que es lo único verificable.

    Alcance deliberadamente estrecho: solo el renglón que empieza por «Servicio
    objetado». El resto del dictamen no se toca — un barrido amplio ya se llevó
    por delante los títulos multi-código una vez.
    """
    if not dictamen or not codigo_glosa:
        return dictamen
    cod = codigo_glosa.upper().strip().replace("-", "").replace(" ", "")
    if not re.fullmatch(r"[A-Z]{2}\d{2,4}", cod):
        return dictamen
    _cod = rf"{cod[:2]}\s*-?\s*{cod[2:]}"

    def _limpiar(m: "re.Match[str]") -> str:
        renglon = m.group(0)
        # El código con su rótulo y su separador, venga como venga.
        sin_codigo = re.sub(
            rf"\s*[(\[]?\s*(?:[,;:–—-]\s*)?(?:c[óo]digo|cups|ref\.?)?\s*[:\-]?\s*"
            rf"{_cod}\s*[)\]]?",
            "",
            renglon,
            flags=re.IGNORECASE,
        )
        sin_codigo = re.sub(r"[ \t]+(?=</)", "", sin_codigo)
        sin_codigo = re.sub(r"[ \t]{2,}", " ", sin_codigo)
        # Si al quitarlo el renglón queda sin servicio, se deja como estaba:
        # un rótulo huérfano confunde más que el código de más.
        return sin_codigo if len(_solo_texto_argumento(sin_codigo) or sin_codigo) > 20 else renglon

    return re.sub(
        r"(?:<[^>]*>\s*)*<b>\s*Servicio objetado:\s*</b>[^<]*(?:</\w+>)?"
        r"|Servicio objetado:[^\n<]*",
        _limpiar,
        dictamen,
        flags=re.IGNORECASE,
    )


def _quitar_causal_propia_del_cuerpo(texto: str, codigo_glosa: str) -> str:
    """Borra del cuerpo del dictamen el código de LA GLOSA que se contesta.

    31-08-2026, prueba 2, tercera corrida. El escrito decía «EL PROCEDIMIENTO
    OSTEOSÍNTESIS DE FÉMUR (código CL4506)». CL4506 es la causal de NUEVA EPS,
    no el procedimiento del hospital.

    Por qué no lo atrapó ninguna de las redes que ya existían:

      • `_quitar_causal_del_servicio` limpia el campo <servicio> de la IA, no
        el cuerpo narrativo.
      • `_neutralizar_cups_sin_respaldo` sí mira el cuerpo, pero su patrón
        EXIGE la palabra literal «CUPS» (`_PAT_MENCION_CUPS`). Acá decía
        «código» a secas, entre paréntesis. Nunca hubo coincidencia.

    Esta red va aparte y a propósito NO ensancha `_PAT_MENCION_CUPS`: hacerlo
    pondría bajo sospecha cualquier «código NNN» del escrito —números de
    contrato, radicados, actas— y esa red borra. Acá solo se toca UN código:
    el de la glosa que se está respondiendo, que por definición es la causal
    de la entidad y jamás el procedimiento. Cero margen para llevarse por
    delante lo que no es.
    """
    if not texto or not codigo_glosa:
        return texto
    cod = codigo_glosa.upper().strip().replace("-", "").replace(" ", "")
    if not re.fullmatch(r"[A-Z]{2}\d{2,4}", cod):
        return texto
    fam, num = cod[:2], cod[2:]
    # El código con o sin guiones/espacios: CL4506, CL-4506, CL 4506.
    _cod = rf"{fam}\s*-?\s*{num}"
    # 1) Entre paréntesis, con o sin la palabra «código»: «(código CL4506)».
    limpio = re.sub(
        rf"\s*\(\s*(?:c[óo]digo|cups)?\s*[:\-]?\s*{_cod}\s*\)",
        "",
        texto,
        flags=re.IGNORECASE,
    )
    # 2) Rotulado sin paréntesis: «, código CL4506», «con CUPS CL-4506».
    #
    # 01-09-2026 — el `\s*` inicial es lo que evita dejar basura detrás. Sin él,
    # en «FÉMUR – código CL4506</div>» la coincidencia arrancaba en la raya y el
    # espacio de antes quedaba pegado a la etiqueta de cierre. Invisible en
    # pantalla, pero delata el recorte y rompe cualquier comparación exacta.
    # Se consume aquí, dentro del trozo que de verdad se borra, en vez de
    # barrer espacios por todo el escrito: ese barrido global ya se llevó una
    # vez por delante los títulos multi-código.
    # 15-09-2026 (mesa de pruebas, tandas 3 y 4) — LA PREPOSICIÓN SE VA CON EL
    # CÓDIGO. El esqueleto del prompt pedía «...POR CONCEPTO DE [TIPO] SOBRE EL
    # CÓDIGO [CÓDIGO] APLICADA POR [ENTIDAD]...», y esta red borraba «EL CÓDIGO
    # SO0101» dejando el «SOBRE» colgado contra la coma: «...AUSENCIA EN LA
    # EPICRISIS SOBRE, IMPUTADA POR FAMISANAR EPS...». Salió en los seis
    # dictámenes de las dos tandas. La preposición sólo existía para presentar
    # el código; si el código se va, se va con ella.
    _ANTES_DEL_CODIGO = (
        r"(?:\b(?:sobre|respecto\s+(?:de|del|a)|en\s+relaci[óo]n\s+con|"
        r"frente\s+a|acerca\s+de|en\s+cuanto\s+a)\s+)?"
    )
    limpio = re.sub(
        rf"\s*[,;–—-]?\s*{_ANTES_DEL_CODIGO}(?:\b(?:con|del|de|el|la)\s+)?"
        rf"(?:c[óo]digo|cups)\s*[:\-]?\s*{_cod}\b",
        "",
        limpio,
        flags=re.IGNORECASE,
    )
    # La misma presentación pero sin la palabra «código»: «SOBRE SO0101».
    limpio = re.sub(
        rf"\s*[,;–—-]?\s*\b(?:sobre|respecto\s+(?:de|del|a)|en\s+relaci[óo]n\s+con|"
        rf"frente\s+a|acerca\s+de|en\s+cuanto\s+a)\s+{_cod}\b",
        "",
        limpio,
        flags=re.IGNORECASE,
    )
    # 29-09-2026 (GL-4675) — SI NO SE BORRÓ NADA, EL ESCRITO SALE COMO ENTRÓ.
    # Los barridos de abajo corrían siempre, y el de los espacios dobles
    # encuentra la sangría del HTML del dictamen: el texto cambiaba aunque no
    # hubiera ninguna causal, y el panel le decía al gestor «El escrito
    # presentaba el código de la glosa como si fuera el del procedimiento. Lo
    # retiré». Salió así en la GL-4675, que no traía la causal en el cuerpo.
    if limpio == texto:
        return texto
    # Barrer lo que quede: paréntesis vacíos y espacios dobles.
    limpio = re.sub(r"\(\s*\)", "", limpio)
    limpio = re.sub(r"\s+([,.;:])", r"\1", limpio)
    # 01-09-2026 — AQUÍ HUBO UN BARRIDO GLOBAL DE GUIONES Y SE LLEVÓ POR
    # DELANTE LOS TÍTULOS MULTI-CÓDIGO: «RESPUESTA AL CÓDIGO TA0201 — TARIFAS»
    # perdía la raya. Lo cazaron tres pruebas de test_multi_codigo. Tenían
    # razón: esta función solo puede tocar el trozo que borró, nunca el resto
    # del escrito. El separador que precede al código ya lo consume el propio
    # patrón de arriba, así que no hace falta ningún barrido global.
    limpio = re.sub(r"[ \t]{2,}", " ", limpio)
    # 15-09-2026 — LA SEGUNDA PASADA, Y POR QUÉ HACE FALTA ACÁ. El limpiador de
    # frases a medias corre cuando se ARMA el dictamen, y esta red corre
    # DESPUÉS, sobre el dictamen ya armado. O sea que la preposición que esta
    # red deja huérfana no la alcanza nadie: así salieron los seis dictámenes de
    # las tandas 3 y 4. Se repasa acá mismo, y sólo si de verdad se borró algo,
    # para que el barrido no toque un escrito que esta red no tocó.
    if limpio != texto:
        limpio = "".join(
            parte if parte.startswith("<") else _RE_PREPOSICION_COLGANDO.sub("", parte)
            for parte in re.split(r"(<[^>]*>)", limpio)
        )
    return limpio if limpio.strip() else texto


def _el_parrafo_va_en_mayusculas(texto: str, posicion: int) -> bool:
    """¿El párrafo que rodea esta posición va en MAYÚSCULAS sostenidas?

    La regla de la ronda 10: lo que el motor inserta en un escrito respeta las
    mayúsculas del párrafo donde cae. Se mira lo que va antes (60 letras).
    """
    ventana = texto[max(0, posicion - 60) : posicion]
    letras = [c for c in ventana if c.isalpha()]
    return bool(letras) and sum(1 for c in letras if c.isupper()) / len(letras) >= 0.6


# 29-09-2026 (GL-4681, ADRES, HUS0000411355) — UN MATERIAL NO TIENE CUPS.
# FMQ, FMO y QX son los códigos internos con que el hospital factura el
# material (sonda Foley, catéter, venda, clavo de Schanz, equipo de bomba de
# infusión), y con esos mismos códigos lo glosa la entidad: el ADRES glosó el
# FMQ0158. Quitarle el rótulo de CUPS sigue siendo lo correcto; pedirle al
# auditor que «busque el CUPS real del servicio y lo cambie» lo manda a buscar
# algo que no existe, en cada renglón de material de la factura. AGMO es el
# de las prótesis (el AGMO102T de las tarifas), que tampoco tienen CUPS.
_RE_CODIGO_DE_MATERIAL = re.compile(r"^(?:FMQ|FMO|QX|AGMO)\d", re.IGNORECASE)


def _neutralizar_cups_sin_respaldo(
    texto: str,
    evidencia: str,
    codigo_glosa: str = "",
    rotulados: "Optional[list[str]]" = None,
    codigo_del_renglon: "Optional[str]" = None,
) -> str:
    """Quita del dictamen los CUPS que no están ni en el expediente ni en el catálogo.

    Conservadora por diseño: solo borra el código cuando NO aparece en lo que
    la IA leyó Y ADEMÁS no se puede verificar en el catálogo. Se conserva la
    descripción del servicio — lo que sale es el número, que es lo inventado.

    `rotulados`, si se pasa, recibe los códigos del expediente que quedaron
    escritos como «código» (24-09-2026): la red que corrige el código de la
    glosa tiene que saber que esos nombran el servicio y no son una causal mal
    escrita.
    """
    if not texto:
        return texto

    borrados: list[str] = []
    despojados: list[str] = []
    # 31-08-2026 (prueba 2, 3.ª corrida) — «PROCEDIMIENTO OSTEOSÍNTESIS DE
    # FÉMUR (código CL4506)». El campo <servicio> ya se estaba limpiando, pero
    # el CUERPO no: esta red también preguntaba solo al catálogo de 200
    # causales, y CL4506 no está entre ellas. Mismo hueco, otro sitio.
    # El código de la glosa que se contesta no necesita catálogo: es la causal
    # de la entidad por definición.
    _propio = (codigo_glosa or "").upper().strip().replace("-", "").replace(" ", "")

    def _es_la_causal_de_esta_glosa(codigo: str) -> bool:
        return bool(_propio) and codigo.upper().replace("-", "").replace(" ", "") == _propio

    # El código del renglón glosado, tal como lo trae el renglón del concepto
    # («CUPS X - servicio - Valor objetado…»). Solo ese se rescata de la regla
    # del «-N». No sirve el extractor general sobre toda la evidencia: con el
    # PDF al lado devuelve el primer número que pase sus filtros, y en el caso
    # 6 devolvía la póliza «7745120-3», que es justo lo que esa regla borra
    # (revisión del 05-10). Quien llama pasa el del texto de la glosa; sin él,
    # se busca el renglón en la evidencia, y si no hay uno solo, no se rescata.
    if codigo_del_renglon is None:
        _renglon = _servicio_del_renglon_del_concepto(evidencia or "")
        codigo_del_renglon = _renglon[0] if _renglon else ""
    _codigo_renglon = (codigo_del_renglon or "").upper()

    def _llano(codigo: str) -> str:
        return re.sub(r"[\s\-]", "", (codigo or "").upper())

    del_renglon: list[str] = []

    def _sin_rotulo_de_cups(m: "re.Match[str]") -> str:
        # 24-09-2026 — con las mayúsculas del párrafo. En el AU0602 de la
        # 538275 (GL-4634) salió «PROCEDIMIENTO QUIRÚRGICO, código FMQ0429»:
        # la única palabra en minúscula de un escrito en mayúsculas, que
        # delata que alguien lo tocó.
        etiqueta = "CÓDIGO " if _el_parrafo_va_en_mayusculas(m.string, m.start()) else "código "
        return re.sub(
            r"(?:C[ÓO]DIGO\s+)?CUPS\s*[:\-#]?\s*(?:N[°ºO\.]{0,2}\s*)?",
            etiqueta,
            m.group(0),
            flags=re.IGNORECASE,
        )

    def _sub(m: "re.Match[str]") -> str:
        codigo = m.group(1)
        if _es_la_causal_de_esta_glosa(codigo):
            borrados.append(codigo)
            return ""
        if _cups_esta_en_catalogo(codigo):
            return m.group(0)  # es un CUPS de verdad: no se toca
        # 02-09-2026 — un CUPS tiene 6 dígitos (a veces una letra). Un token con
        # sufijo «-N», o con 7 dígitos o más, no es un CUPS por su sola forma:
        # es una póliza, un radicado o una factura. Se retira la mención entera
        # en vez de dejarla como «código …», que conserva la basura en el
        # escrito y dispara el aviso de «revise el CUPS» por lo que nunca lo fue.
        _solo_digitos = re.sub(r"\D", "", codigo)
        if re.search(r"-\d+$", codigo) or len(_solo_digitos) >= 7:
            # 05-10-2026 (GL-4917, HUS0000549506, concepto 1) — SALVO EL DEL
            # RENGLÓN. Esta regla borraba «CUPS FMQ0178-5» por el «-5» del
            # final y el escrito quedó «EL ÍTEM FACTURADO CORRESPONDE AL Y EL
            # VALOR OBJETADO ES $ 2.000». Ese código es el que la entidad
            # glosó: así factura el hospital el material (FMQ0178-5, FMQ0899-1)
            # y los medicamentos (1982214-2, 29523-3). Se queda, como «código».
            if _codigo_renglon and _llano(codigo) == _llano(_codigo_renglon):
                del_renglon.append(codigo)
                return _sin_rotulo_de_cups(m)
            borrados.append(codigo)
            return ""
        # 27-08-2026 — EL CÓDIGO DE LA GLOSA NUNCA ES EL DEL SERVICIO.
        # Lo destapó el dictamen GL-135: la IA escribió «EL PROCEDIMIENTO
        # FACTURADO CON CUPS SO0102», y SO0102 es la CAUSAL de la glosa, no el
        # procedimiento. Peor: el arreglo de esta misma mañana lo dejaba como
        # «código SO0102» —porque SO0102 sí aparece en la evidencia, que es el
        # texto de la glosa— y así un disparate que saltaba a la vista quedaba
        # convertido en algo creíble. Se lavó el error en vez de mostrarlo.
        # Una causal se borra entera: no es un código que la entidad reconozca
        # como servicio, y presentarla así deja al hospital en evidencia.
        if _es_codigo_de_glosa(codigo):
            borrados.append(codigo)
            return ""
        # 27-08-2026 — ESTAR EN LA EVIDENCIA NO LO VUELVE UN CUPS.
        # La red perdonaba el código si aparecía en lo que la IA tuvo a la
        # vista, y así se coló el 380125 en el dictamen GL-134: venía del
        # registro de DGH, o sea que SÍ estaba en la evidencia, pero no existe
        # en el catálogo. Y lo que la entidad cruza contra su sistema es el
        # CUPS: uno que no encuentra tumba la defensa completa.
        # Un código que está en el expediente no se borra —puede ser el que
        # usa la entidad y el auditor lo reconoce— pero se le quita el rótulo
        # de CUPS, que es lo que hace el daño.
        if _cups_en_evidencia(codigo, evidencia or ""):
            despojados.append(codigo)
            return _sin_rotulo_de_cups(m)
        borrados.append(codigo)
        return ""

    resultado, n = _PAT_MENCION_CUPS.subn(_sub, texto)
    # Sin repetir: el aviso del GL-135 salió «348240, 348240».
    despojados = list(dict.fromkeys(despojados))
    borrados = list(dict.fromkeys(borrados))
    if rotulados is not None:
        rotulados.extend(despojados)
        rotulados.extend(c for c in dict.fromkeys(del_renglon) if c not in despojados)
    # El material que se calla es solo el del propio renglón glosado: otro
    # material que la IA nombre puede ser el equivocado (revisión del 29-09),
    # y eso sí hay que confirmarlo. El código del renglón que se rescató de la
    # regla del «-N» (`del_renglon`) tampoco lleva aviso: es el que la entidad
    # glosó, y pedir «el CUPS real» de un medicamento manda a buscar algo que
    # no existe.
    try:
        from app.utils.parsers_glosa import _extraer_cups_servicio

        _del_renglon = (_extraer_cups_servicio(evidencia or "", "")[0] or "").upper()
    except Exception:  # pragma: no cover - sin el renglón, se avisa como siempre
        _del_renglon = ""
    _materiales = [c for c in despojados if _RE_CODIGO_DE_MATERIAL.match(c)]
    _otro_material = [c for c in _materiales if c.upper() != _del_renglon]
    _por_revisar = [c for c in despojados if c not in _materiales]
    if despojados:
        logger.warning(
            f"[CUPS-SIN-RESPALDO] {len(despojados)} código(s) del expediente que NO están "
            f"en el catálogo CUPS: {', '.join(despojados)} — se dejan como «código», sin "
            "llamarlos CUPS (27-08-2026, caso GL-134)."
        )
    if _por_revisar:
        resultado = resultado.rstrip() + (
            "\n\n⚠ REVISE EL CÓDIGO ANTES DE RADICAR: "
            + ", ".join(_por_revisar)
            + " está en el expediente pero NO figura en el catálogo CUPS oficial. En el "
            "escrito quedó como «código», no como CUPS, a propósito: la entidad cruza los "
            "CUPS contra su sistema y uno que no encuentre le sirve para ratificar la "
            "glosa. Busque el CUPS real del servicio en «Consulta Normativa» y cámbielo."
        )
    if _otro_material:
        resultado = resultado.rstrip() + (
            "\n\n⚠ REVISE EL CÓDIGO ANTES DE RADICAR: "
            + ", ".join(_otro_material)
            + " es un código de material y no es el del renglón glosado"
            + (f" ({_del_renglon})" if _del_renglon else "")
            + ". Confirme que el escrito habla del material que glosó la entidad."
        )
    if not borrados:
        return resultado if (despojados or del_renglon) else texto
    # Limpieza de lo que deja el hueco: paréntesis vacíos, comas sueltas,
    # conectores duplicados y espacios de más.
    resultado = re.sub(r"[\(\[]\s*[\)\]]", "", resultado)
    resultado = re.sub(r"\s+([,;.\)])", r"\1", resultado)
    resultado = re.sub(r"\(\s*,\s*", "(", resultado)
    resultado = re.sub(r",\s*,", ",", resultado)
    resultado = re.sub(r"[ \t]{2,}", " ", resultado)
    resultado = re.sub(r" +\n", "\n", resultado)
    logger.warning(
        f"[CUPS-SIN-RESPALDO] {len(borrados)} código(s) citados como CUPS sin estar en "
        f"el expediente ni en el catálogo: {', '.join(borrados)} — retirados del dictamen "
        "(ronda 35, lote recepción 25-08-2026)."
    )
    return resultado


# ── Ronda 22: normas citadas para el TEMA EQUIVOCADO (alucinación grave) ──
# Yesid 30-jun (caso ECOOPSOS): el dictamen citó "Ley 1388/2010 que garantiza
# la atención integral a población con discapacidad auditiva" — pero la Ley
# 1388/2010 es de CÁNCER INFANTIL. Una norma citada para el tema equivocado
# anula la seriedad del dictamen ante el auditor. La regla 8.terdecies del
# prompt lo previene; esta red es la defensa en profundidad: si aun así
# aparece, se reemplaza por la norma correcta o se neutraliza.
#
# Formato: (regex_norma, regex_contexto_equivocado, reemplazo_de_la_norma).
_NORMAS_TEMA_EQUIVOCADO = (
    (
        re.compile(r"\bley\s+1388\s*(?:de\s*|/)\s*2010\b", re.IGNORECASE),
        re.compile(r"audit|coclear|hipoacusia|discapacidad\s+auditiva|sordera", re.IGNORECASE),
        "Ley 1618 de 2013",
    ),
)


def _corregir_norma_mal_aplicada(dictamen: str) -> str:
    """Reemplaza normas citadas para un tema que no les corresponde por la
    norma correcta. Conservador: solo dispara si AMBOS (la norma equivocada y
    el contexto temático) están presentes en el dictamen."""
    if not dictamen:
        return dictamen
    nuevo = dictamen
    for re_norma, re_ctx, reemplazo in _NORMAS_TEMA_EQUIVOCADO:
        if re_norma.search(nuevo) and re_ctx.search(nuevo):
            nuevo, n = re_norma.subn(reemplazo, nuevo)
            if n:
                logger.warning(
                    f"[NORMA-TEMA-EQUIVOCADO] {n} cita(s) corregida(s) → {reemplazo} "
                    "(la norma original no corresponde al tema del dictamen)."
                )
    return nuevo


# ── 25-08-2026: contestar la factura cuando la glosa no era de la factura ─
# La segunda auditoría del lote cruzó, código por código, el motivo REAL del
# pagador contra lo que contestó el motor. De 79 códigos, 74 contestaban el
# tema — buen resultado. Los 5 que no ($3.564.600) fallaban todos igual:
#
#   FA1606 (3 casos): el pagador dice «el régimen del afiliado al momento de
#     la prestación es distinto al registrado en el contrato» y el motor
#     contesta que la factura electrónica es válida ante la DIAN.
#   FA0703 (2 casos): el pagador dice «insumo no facturable» nombrando el
#     código del ítem, y el motor contesta lo mismo de la DIAN.
#
# Ninguna de las dos glosas es de la FORMA de la factura. Contestar la DIAN
# deja la glosa sin refutar, y en auditoría lo que no se refuta se descuenta.
#
# Esta red no reescribe el argumento —eso lo hace el prompt, que ya lleva la
# defensa central de cada código—: avisa. El dictamen sale con una nota
# visible para que el gestor lo devuelva antes de radicarlo.
_CODIGOS_QUE_NO_SON_DE_FORMA = {
    "FA1606": "quién es el responsable de pago (régimen del afiliado en la BDUA)",
    "FA1605": "quién es el responsable de pago (régimen del afiliado en la BDUA)",
    "FA0703": "si el ítem ya estaba incluido en la atención agrupada",
    "FA0803": "si el ítem ya estaba incluido en la atención agrupada",
    "FA0603": "si el ítem ya estaba incluido en la atención agrupada",
}
_PAT_ARGUMENTO_DE_FORMA = re.compile(
    r"V[ÁA]LIDA\s+POR\s+LA\s+DIAN|VALIDAD[AO]\s+POR\s+LA\s+DIAN|CUFE|"
    r"ART[ÍI]CULO\s+617\s+DEL\s+ESTATUTO\s+TRIBUTARIO|RESOLUCI[ÓO]N\s+DIAN|"
    r"NUMERACI[ÓO]N\s+CONSECUTIVA\s+AUTORIZADA",
    re.IGNORECASE,
)
# Señales de que SÍ entró en el tema de fondo, aunque también hable de la
# factura. Con cualquiera de estas no se avisa: el argumento está completo.
_PAT_ENTRO_EN_EL_TEMA = {
    "responsable": re.compile(
        r"\bBDUA\b|R[ÉE]GIMEN\s+(?:DEL\s+)?(?:AFILIADO|USUARIO)|"
        r"VERIFICACI[ÓO]N\s+DE\s+DERECHOS|CONTRIBUTIVO|SUBSIDIADO",
        re.IGNORECASE,
    ),
    "agrupada": re.compile(
        r"ATENCI[ÓO]N\s+AGRUPADA|PAQUETE|NO\s+EST[ÁA]\s+INCLUID|"
        r"NO\s+SE\s+ENCUENTRA\s+INCLUID|ANEXO\s+(?:N[°º.]?\s*)?\d",
        re.IGNORECASE,
    ),
}


def _avisar_si_contesta_la_forma(dictamen: str, codigo: str) -> str:
    """Avisa cuando la respuesta habla de la factura y la glosa era de fondo.

    No toca el argumento: le pone al dictamen una nota que el gestor ve antes
    de radicar. Preferimos avisar de más que dejar pasar una glosa contestada
    por el lado equivocado.
    """
    if not dictamen or not codigo:
        return dictamen
    tema = _CODIGOS_QUE_NO_SON_DE_FORMA.get(str(codigo).strip().upper())
    if not tema:
        return dictamen
    if not _PAT_ARGUMENTO_DE_FORMA.search(dictamen):
        return dictamen
    clave = "responsable" if "responsable" in tema else "agrupada"
    if _PAT_ENTRO_EN_EL_TEMA[clave].search(dictamen):
        return dictamen
    logger.warning(
        f"[CONTESTA-LA-FORMA] la respuesta a {codigo} argumenta validez de la factura "
        f"y la glosa era sobre {tema} — se marcó para revisión del gestor."
    )
    return (
        dictamen.rstrip()
        + f"\n\n⚠ REVISAR ANTES DE RADICAR: la glosa {codigo} no discute la forma de la "
        f"factura sino {tema}. Esta respuesta argumenta la validez de la factura "
        "electrónica y no entra en ese punto: la entidad puede darla por no contestada."
    )


# ── 25-08-2026: el artículo equivocado de una norma que sí existe ────────
# La segunda auditoría del lote encontró que las 28 respuestas de ratificación
# —el 100 %— citaban el «ARTÍCULO 20 DEL DECRETO 4747 DE 2007» como si
# regulara el trámite de glosas. Se verificó contra el texto oficial de
# MinSalud: el Art. 20 es el del RIPS. El trámite de glosas está en el 23 y el
# Manual Único en el 22.
#
# Lo grave no fue la cita sino que se certificaba sola: el corpus del motor
# tenía cargado ese mismo artículo con encabezado y texto inventados, así que
# el revisor la daba por buena. El corpus ya quedó corregido; esta red es la
# malla por si el modelo la vuelve a escribir de memoria.
#
# Se exige el CONTEXTO además del número: el Art. 20 existe y citarlo para
# RIPS es correcto. Solo se corrige cuando el texto habla de glosas.
_ARTICULOS_MAL_CITADOS: tuple[tuple[re.Pattern[str], re.Pattern[str], str], ...] = (
    (
        re.compile(
            r"\bART[ÍI]CULO\s+20\b(\s*(?:DEL?|DE\s+L[AO]S?)?\s*DECRETO\s+4747)",
            re.IGNORECASE,
        ),
        re.compile(
            r"GLOSA|CONCILIACI[ÓO]N|TR[ÁA]MITE|RATIFICA|OBJECI[ÓO]N",
            re.IGNORECASE,
        ),
        "23",
    ),
    (
        re.compile(
            r"\bART\.\s*20\b(\s*(?:DEL?\s+)?DEC(?:RETO)?\.?\s+4747)",
            re.IGNORECASE,
        ),
        re.compile(
            r"GLOSA|CONCILIACI[ÓO]N|TR[ÁA]MITE|RATIFICA|OBJECI[ÓO]N",
            re.IGNORECASE,
        ),
        "23",
    ),
)


def _corregir_articulo_mal_citado(dictamen: str) -> str:
    """Corrige el número de artículo cuando la norma es real y el artículo no.

    Conservadora: solo dispara si el número equivocado Y el tema aparecen los
    dos en el dictamen. Nunca borra la cita — la norma sirve al argumento; lo
    que se arregla es el dato que la entidad verifica primero.
    """
    if not dictamen:
        return dictamen
    nuevo = dictamen
    for re_mal, re_ctx, correcto in _ARTICULOS_MAL_CITADOS:
        if not re_ctx.search(nuevo):
            continue

        def _sub(m: "re.Match[str]", _c: str = correcto) -> str:
            cabeza = m.group(0)[: m.start(1) - m.start()]
            cabeza = re.sub(r"\b20\b", _c, cabeza)
            return cabeza + m.group(1)

        nuevo, n = re_mal.subn(_sub, nuevo)
        if n:
            logger.warning(
                f"[ARTICULO-MAL-CITADO] {n} cita(s) corregida(s) al artículo {correcto} "
                "del Decreto 4747 de 2007 (el 20 es el del RIPS, no el del trámite de glosas)."
            )
    return nuevo


# ── 25-08-2026: norma derogada citada sin decir desde cuándo ─────────────
# 21 de los 117 dictámenes del lote citaron la Resolución 2275 de 2023 como
# si siguiera vigente. La derogó la Resolución 948 de 2026 el 14 de mayo.
#
# OJO: citarla NO siempre está mal. Para un servicio prestado antes del
# 14-05-2026 la norma aplicable ES la 2275 — cambiarla por la 948 sería
# meterle al dictamen una norma que no regía ese día. Y la fecha del
# servicio no la sabemos con certeza: en el formulario viene la de
# RADICACIÓN de la factura, que es posterior a la atención.
#
# Por eso no se reemplaza: se COMPLETA. El dictamen pasa a decir cuál rige
# hoy y desde cuándo, que es la regla que el prompt ya le pide a la IA y la
# misma que llevan las etiquetas de soportes. Así la cita es correcta
# cualquiera que sea la fecha del servicio, y la entidad no puede rebatirla
# diciendo «esa resolución está derogada».
#
# 28-08-2026 — LA TABLA TENÍA UNA SOLA NORMA Y FALTABA LA QUE MÁS DUELE.
# La Resolución 3047 de 2008 está derogada desde el 1 de abril de 2026 y el
# motor la seguía escribiendo en el cuerpo del dictamen: en el export real de
# 135 glosas del hospital, NUEVE la citan. Se le cambió el prompt a la IA para
# que no la use sin fecha del servicio y la escribió igual — la instrucción no
# basta, por eso existen estas redes. La máquina ya estaba hecha desde el 25
# de agosto; lo único que faltaba era cargarle la norma.
#
# Y la forma abreviada tampoco se reconocía: el patrón exigía «RESOLUCIÓN 2275
# DE 2023» completo, así que «Res. 2275/2023» —que es como la escribe el
# propio motor en varios textos fijos— pasaba de largo.
#
# Las tres resoluciones que deroga el art. 20 de la Res. 2335 de 2023 —la
# 3047 de 2008, la 416 de 2009 y la 4331 de 2012— comparten fecha y norma
# sucesora, así que comparten esta señal. Consecuencia buscada: si el dictamen
# cita dos de ellas, la aclaración sale UNA vez; repetir el mismo paréntesis de
# veinticinco palabras en la misma frase no se puede leer, y la regla que
# explica es exactamente la misma para las tres.
#
# SE BUSCA LA NORMA, NO LA FECHA. El primer borrador aceptaba también «1 de
# abril de 2026» suelto como prueba de que el dictamen ya lo había explicado.
# Mala idea: esa fecha puede estar ahí por otra razón —la fecha del servicio,
# sin ir más lejos— y entonces la aclaración no salía y la resolución muerta se
# iba al escrito pelada, que es exactamente lo que esta red existe para evitar.
# De los dos errores posibles, ese es el caro; el otro es un paréntesis
# repetido. Se busca solo el número de la norma que derogó.
_RE_DEROGATORIA_2335_YA_DICHA = re.compile(
    r"\b2335\s*(?:DE\s*|/)\s*2023\b",
    re.IGNORECASE,
)


_NORMAS_DEROGADAS_SIN_REGLA: tuple[tuple[re.Pattern[str], re.Pattern[str], str], ...] = (
    (
        re.compile(
            r"\bRES(?:OLUCI[ÓO]N)?\.?\s+2275\s*(?:DE\s*|/)\s*2023\b",
            re.IGNORECASE,
        ),
        # Si el dictamen YA nombra la 948, no hay nada que completar.
        re.compile(r"\b948\s*(?:DE\s*|/)\s*2026\b", re.IGNORECASE),
        " (VIGENTE PARA SERVICIOS ANTERIORES AL 14 DE MAYO DE 2026; "
        "DESDE ESA FECHA RIGE LA RESOLUCIÓN 948 DE 2026)",
    ),
    (
        # Res. 3047 de 2008 — derogada a partir del 1 de abril de 2026 por el
        # art. 20 de la Res. 2335 de 2023 (modificado por el art. 2 de la Res.
        # 1886 de 2024). Texto oficial transcrito en normativa_completa.py.
        re.compile(
            r"\bRES(?:OLUCI[ÓO]N)?\.?\s+3047\s*(?:DE\s*|/)\s*2008\b",
            re.IGNORECASE,
        ),
        # LA SEÑAL TIENE QUE SER LA DEROGATORIA, NO LA NORMA NUEVA.
        # Primer intento de este mismo cambio: se usó «que el dictamen ya
        # nombre la Res. 2284 de 2023». Pero la 2284 es el Manual Único —se
        # cita en casi todos los dictámenes—, así que la aclaración no habría
        # salido casi nunca y el cambio quedaba en nada. Se exige que el texto
        # ya diga QUIÉN derogó (Res. 2335 de 2023) o DESDE CUÁNDO, que es la
        # información que la coletilla aporta.
        _RE_DEROGATORIA_2335_YA_DICHA,
        # Nombrar A LA 2335 no es adorno: es lo que convierte el aviso del
        # revisor de citas en redundante —su regla es «si el dictamen ya dice
        # cuál norma la reemplazó, el aviso sobra»— y, sobre todo, es lo que
        # le quita a la entidad la respuesta fácil de «esa resolución está
        # derogada»: el escrito ya lo dijo primero, con fecha y con norma.
        " (VIGENTE PARA SERVICIOS ANTERIORES AL 1 DE ABRIL DE 2026, FECHA EN QUE "
        "LA DEROGÓ LA RESOLUCIÓN 2335 DE 2023; DESDE ENTONCES RIGE LA RESOLUCIÓN "
        "2284 DE 2023, CUYO ANEXO TÉCNICO 1 FUE SUSTITUIDO POR EL ANEXO 1 DE LA "
        "RESOLUCIÓN 1885 DE 2024)",
    ),
    (
        # Res. 416 de 2009 y Res. 4331 de 2012 — mismas derogatoria y fecha:
        # las nombra el mismo art. 20 de la Res. 2335 de 2023.
        re.compile(
            r"\bRES(?:OLUCI[ÓO]N)?\.?\s+416\s*(?:DE\s*|/)\s*2009\b",
            re.IGNORECASE,
        ),
        _RE_DEROGATORIA_2335_YA_DICHA,
        " (VIGENTE PARA SERVICIOS ANTERIORES AL 1 DE ABRIL DE 2026, FECHA EN QUE "
        "LA DEROGÓ LA RESOLUCIÓN 2335 DE 2023; DESDE ENTONCES RIGE LA "
        "RESOLUCIÓN 2284 DE 2023)",
    ),
    (
        re.compile(
            r"\bRES(?:OLUCI[ÓO]N)?\.?\s+4331\s*(?:DE\s*|/)\s*2012\b",
            re.IGNORECASE,
        ),
        _RE_DEROGATORIA_2335_YA_DICHA,
        " (VIGENTE PARA SERVICIOS ANTERIORES AL 1 DE ABRIL DE 2026, FECHA EN QUE "
        "LA DEROGÓ LA RESOLUCIÓN 2335 DE 2023; DESDE ENTONCES RIGE LA "
        "RESOLUCIÓN 2284 DE 2023)",
    ),
)


# 29-09-2026 (GL-4680) — LA RED REVISA EL ESCRITO, Y NUNCA ENTRE COMILLAS.
#
# La tabla de soportes la arma el propio motor y ya dice, fila por fila, desde
# cuándo rige cada norma y quién derogó la vieja. La red no la toca, y lo que
# la tabla diga no cuenta como «ya está dicho» para el escrito: a DGH se
# radica el escrito SIN la tabla (`exportar_dgh` corta en «RELACIÓN DE
# SOPORTES»), así que la cita del escrito lleva su aclaración en su párrafo.
#
# Y una cita entre comillas es texto ajeno. En la 549506 (CO0701, FAMISANAR)
# la red metió su paréntesis dentro de una cláusula del contrato citada
# textualmente: el escrito le atribuía al contrato una frase que no dice. Se
# aclara la primera mención que esté FUERA de comillas; si no hay ninguna, no
# se escribe nada y el revisor de citas avisa, como con cualquier otra.
_MARCA_DE_LA_TABLA_DE_SOPORTES = "📎 RELACIÓN DE SOPORTES"
_RE_ENTRE_COMILLAS = re.compile(r"“[^“”]*”|«[^«»]*»|\"[^\"]*\"")
_COMILLAS_EN_ENTIDAD = (
    ("&quot;", '"'),
    ("&laquo;", "«"),
    ("&raquo;", "»"),
    ("&ldquo;", "“"),
    ("&rdquo;", "”"),
)


def _tramos_entre_comillas(texto: str) -> list[tuple[int, int]]:
    """Dónde hay texto entre comillas, sin contar las de los atributos HTML."""
    visible = re.sub(r"<[^<>]{0,2000}>", lambda m: " " * len(m.group(0)), texto)
    for entidad, comilla in _COMILLAS_EN_ENTIDAD:
        visible = visible.replace(entidad, comilla + " " * (len(entidad) - 1))
    return [m.span() for m in _RE_ENTRE_COMILLAS.finditer(visible)]


def _completar_norma_derogada(dictamen: str) -> str:
    """Añade la regla de fecha a una norma derogada que el escrito cita.

    No la reemplaza: para un servicio anterior a la derogatoria la norma
    citada es la correcta y cambiarla sería el error contrario.
    """
    if not dictamen:
        return dictamen
    corte_tabla = dictamen.find(_MARCA_DE_LA_TABLA_DE_SOPORTES)
    if corte_tabla == -1:
        corte_tabla = len(dictamen)
    nuevo, tabla = dictamen[:corte_tabla], dictamen[corte_tabla:]
    for re_norma, re_ya_dicho, coletilla in _NORMAS_DEROGADAS_SIN_REGLA:
        if re_ya_dicho.search(nuevo):
            continue
        # Solo la PRIMERA mención lleva la aclaración; repetirla en cada
        # aparición vuelve el dictamen ilegible. Una cita entre comillas no
        # cuenta (ver arriba).
        tramos = _tramos_entre_comillas(nuevo)
        m = next(
            (x for x in re_norma.finditer(nuevo) if not any(a <= x.start() < b for a, b in tramos)),
            None,
        )
        if not m:
            continue
        texto = coletilla if m.group(0).isupper() else coletilla.lower()
        # Si la cita ya trae su propio paréntesis explicativo —«RESOLUCIÓN
        # 2275 DE 2023 (FEV EN EL SECTOR SALUD)»— la aclaración va DESPUÉS,
        # no pegada: dos paréntesis seguidos se leen mal.
        corte = m.end()
        siguiente = re.match(r"\s*\([^()]{0,120}\)", nuevo[corte:])
        if siguiente:
            corte += siguiente.end()
        nuevo = nuevo[:corte] + texto + nuevo[corte:]
        logger.warning(
            "[NORMA-DEROGADA] se añadió la regla de fecha a la cita "
            f"«{m.group(0)}» (derogada, pero válida para servicios anteriores)."
        )
    return nuevo + tabla


# ── 25-08-2026: la preposición que la IA se come ─────────────────────────
# En el lote de recepción del día, 11 de los 117 dictámenes salieron sin el
# «DE» en fórmulas donde el español no admite otra cosa:
#
#   «SE SOLICITA EL LEVANTAMIENTO LA GLOSA»            (7 veces)
#   «EL ARTÍCULO 17 LA LEY 1751 DE 2015»               (4 veces)
#   «LA AUTONOMÍA DE LOS PROFESIONALES LA SALUD»       (dentro de una cita
#                                                       textual del Art. 17)
#
# No lo hace ninguna de las redes: se probó cada patrón del módulo contra la
# frase bien escrita y ninguno la toca. Lo escribe así el modelo. El último
# caso es el más grave: está DENTRO de las comillas, así que el hospital le
# atribuye a la Ley 1751 una frase mal transcrita.
#
# Lista corta y verificada contra el lote — no una regla general de gramática:
# «SOLICITA EL LEVANTAMIENTO» y «DE PLENO DERECHO EL FENÓMENO» están bien
# escritas y no se tocan.
_PREPOSICION_COMIDA: tuple[tuple[re.Pattern[str], int], ...] = (
    # (patrón, índice del grupo que lleva el artículo al que le falta el «de»)
    (re.compile(r"\bLEVANTAMIENTO\s+(LA|EL|LOS|LAS)\b", re.IGNORECASE), 1),
    (
        re.compile(
            r"(?:ART[ÍI]CULO|ART\.)\s*\d{1,3}[°º]?\s+(LA|EL)\s+LEY\b",
            re.IGNORECASE,
        ),
        1,
    ),
    (re.compile(r"\bPROFESIONALES\s+(LA)\s+SALUD\b", re.IGNORECASE), 1),
)


def _reponer_preposicion_comida(texto: str) -> str:
    """Devuelve el «DE» que el modelo se come en tres fórmulas fijas.

    Solo estas tres: son las que aparecieron en el lote y en las tres el
    español no admite la forma sin preposición. No es un corrector de
    gramática general — eso terminaría cambiando texto correcto.
    """
    if not texto:
        return texto
    nuevo = texto
    n = 0
    for patron, grupo in _PREPOSICION_COMIDA:

        def _sub(m: "re.Match[str]", _g: int = grupo) -> str:
            art = m.group(_g)
            de = "DE" if art.isupper() else "de"
            ini_art = m.start(_g) - m.start()
            return f"{m.group(0)[:ini_art]}{de} {m.group(0)[ini_art:]}"

        nuevo, k = patron.subn(_sub, nuevo)
        n += k
    if n:
        logger.warning(
            f"[PREPOSICION-COMIDA] {n} «de» repuesto(s) en el dictamen final "
            "(«LEVANTAMIENTO LA GLOSA», «ARTÍCULO N LA LEY», «PROFESIONALES LA SALUD»)."
        )
    return nuevo


# ── 25-08-2026: la norma existe pero el AÑO está mal ─────────────────────
# Lote de recepción del día: 2 dictámenes citaron "Resolución 3100 de 2020".
# El número es correcto —es la resolución de habilitación de servicios— pero
# el año no: es de 2019 (25 de noviembre). Con el año cambiado la entidad no
# encuentra la norma y trata la cita como inventada.
#
# Tabla estrecha a propósito: solo pares número+año verificados contra la
# fuente oficial. No se adivina el año de nada.
_NORMAS_ANIO_EQUIVOCADO: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(
            r"\bRESOLUCI[ÓO]N\s+3100\s*(?:DE\s*|/)\s*2020\b",
            re.IGNORECASE,
        ),
        "RESOLUCIÓN 3100 DE 2019",
    ),
)


def _corregir_anio_de_norma(dictamen: str) -> str:
    """Corrige el año de una norma real citada con el año cambiado.

    No borra la cita: la norma sirve al argumento y es real. Lo que se
    arregla es el dato que la entidad verifica primero.
    """
    if not dictamen:
        return dictamen
    nuevo = dictamen
    for re_mal, correcta in _NORMAS_ANIO_EQUIVOCADO:

        def _sub(m: "re.Match[str]", _c: str = correcta) -> str:
            # Respeta la caja del párrafo: si venía en minúscula, sale en
            # minúscula (regla de la ronda 10).
            return _c if m.group(0).isupper() else _c.capitalize()

        nuevo, n = re_mal.subn(_sub, nuevo)
        if n:
            logger.warning(
                f"[NORMA-ANIO-EQUIVOCADO] {n} cita(s) corregida(s) → {correcta} "
                "(la norma es real; el año estaba cambiado)."
            )
    return nuevo


# ── Sanitizer "descomillar citas ALTA" (12-jun-2026, ronda 2 — fix #2) ──
# Evidencia: caso osteosíntesis ENTREGADO con «El pagador reconocerá la
# factura dentro de los veintidós (22) días hábiles...» marcada
# CITA_LITERAL_FALSA ALTA por el verifier. Causa raíz doble: (a) con
# QUALITY_GATE_ENABLED OFF (default) el camino legacy nunca regenera por
# citas — y quitar_citas_invalidas_dinamico solo elimina citas con número
# de norma+año, NO citas literales falsas (sin componentes); (b) con QG ON,
# tras 3 intentos ESCALAR_HUMANO entrega el "mejor" intento CON la cita.
# Red final determinística: la cita falsa pierde las comillas (paráfrasis
# neutra "EN LOS TÉRMINOS DE ...") para que NUNCA se radique una cita
# textual inventada — el contenido argumental se conserva sin atribuirse
# como copia literal.
_PAT_DESCOMILLAR_CHEVRON = re.compile(r"«([^«»]{15,800})»")
# Mismo patrón de atribución del citation_verifier (verbo + comillas).
_PAT_DESCOMILLAR_ATRIBUIDA = re.compile(
    r"((?:ESTABLECE|DISPONE|SEÑALA|SENALA|CONSAGRA|REZA|INDICA|PRECEPTÚA|PRECEPTUA)"
    r"\s*(?:QUE\s*)?(?:TEXTUALMENTE\s*)?:?\s*)"
    r"[\"“‘']([^\"“”‘’']{15,800})[\"”’']",
    re.IGNORECASE,
)


# ── ¿Lo entrecomillado ES una cita, o es relleno? (22-09-2026) ────────────
#
# Factura HUS0000538275 del Dispensario. Dos de los tres escritos salieron con
# esto, y los dos iban a radicarse:
#
#   concepto 1:  «SE AÑADE LA CLÁUSULA PREVENTIVA: EN LOS TÉRMINOS DE
#                 CLÁUSULA X.»                              ($804.000)
#   concepto 2:  «EN VIRTUD DE LA DEFINICIÓN TAXATIVA, EN LOS TÉRMINOS DE
#                 DISPOSITIVOS MÉDICOS NO CORRESPONDEN A LOS AUTORIZADOS»
#                                                            ($85.000)
#
# «CLÁUSULA X» es un espacio sin llenar. Lo segundo es un pedazo de la causal
# que la propia entidad escribió, pegado a media oración.
#
# Los dos salen de esta misma red. Su idea era buena y se conserva: una cita
# que no se puede verificar pierde las comillas y queda como paráfrasis, así no
# se radica una cita textual inventada PERO no se pierde el contenido del
# argumento. El problema es que nunca miraba QUÉ estaba conservando. Cuando lo
# entrecomillado era un relleno o un jirón, el resultado no era una paráfrasis
# neutra: era basura visible en un documento legal.
#
# Ahora se juzga el contenido. Si es una proposición —se puede leer como una
# frase con sentido— se conserva como antes. Si no lo es, **se borra la oración
# entera**, con el mismo cuidado del 17-09: hasta el punto, sin cortar palabras
# y sin cruzar etiquetas.
#
# NO es una red nueva: es ésta, mirando lo que antes no miraba. La regla de la
# casa desde el 21-09 dice que no se agrega una red sin retirar otra.
_PAT_RELLENO_EN_LA_CITA = re.compile(
    r"\bCL[ÁA]USULAS?\s+[XN]\b"
    r"|\bART[ÍI]CULOS?\s+[XN]\b"
    r"|\bART\.\s*[XN]\b"
    r"|\[[A-ZÁÉÍÓÚÑ_ ]{3,}\]"
    r"|\bX{3,}\b"
    r"|\bN/?A\b",
    re.IGNORECASE,
)
_MINIMO_DE_PALABRAS_DE_UNA_CITA = 6


def _es_una_proposicion_citable(contenido: str, texto_glosa: str = "") -> bool:
    """¿Esto se puede leer como una frase, o es relleno?"""
    limpio = re.sub(r"<[^>]+>", " ", contenido or "")
    limpio = re.sub(r"\s+", " ", limpio).strip()
    if not limpio:
        return False
    if _PAT_RELLENO_EN_LA_CITA.search(limpio):
        return False
    if len(limpio.split()) < _MINIMO_DE_PALABRAS_DE_UNA_CITA:
        return False
    # Un pedazo de la glosa que escribió la entidad no es una cita nuestra: es
    # la causal copiada. Pegarla a media oración con «en los términos de»
    # produce el concepto 2 de la 538275.
    if texto_glosa:
        _n = lambda t: re.sub(r"[^a-záéíóúñ0-9 ]", "", t.lower())  # noqa: E731
        cita_n, glosa_n = _n(limpio), _n(texto_glosa)
        if len(cita_n) >= 25 and cita_n in glosa_n:
            return False
    return True


_MARCA_DE_ORACION_MUERTA = "\x00CITA-SIN-RESPALDO\x00"


def _limites_de_la_oracion(
    texto: str, desde: int, hasta: int, respetar_parrafos: bool = False
) -> tuple[int, int]:
    """Dónde empieza y dónde termina la oración que contiene texto[desde:hasta].

    Mismo cuidado que la red de las cláusulas del 17-09: no cuentan como punto
    final el de los miles ($1.980.000), el de una abreviatura («ART. 87») ni el
    que va pegado a otra letra; y no se cruza una etiqueta HTML.
    """
    # Con `respetar_parrafos`, un salto de renglón también cierra la oración
    # (25-09-2026): el argumento se imprime con sus párrafos.
    corte_atras = r"\.(?!\s*\d)(?![^\W\d_])|>" + (r"|\n" if respetar_parrafos else "")
    corte_adelante = r"\.(?!\s*\d)(?![^\W\d_])|(?=<)" + (r"|(?=\n)" if respetar_parrafos else "")
    ini = 0
    for m in re.finditer(corte_atras, texto[:desde]):
        ini = m.end()
    fin = len(texto)
    m = re.search(corte_adelante, texto[hasta:])
    if m:
        fin = hasta + m.end()
    return ini, fin


def _tapar_los_puntos_de_las_citas(texto: str) -> str:
    """El mismo texto con los puntos de adentro de cada «…» cambiados por «·».

    Solo sirve para ubicar dónde termina una oración: el punto de una cita no
    cierra la oración que la contiene. Mide lo mismo que el original, así que
    las posiciones valen para los dos.
    """
    return re.sub(r"«[^«»]*»", lambda m: m.group(0).replace(".", "·"), texto)


def _limites_del_bloque(texto: str, ini: int, fin: int) -> tuple[int, int]:
    """El bloque HTML (o el texto entero, si no hay etiquetas) donde cae texto[ini:fin]."""
    b_ini = 0
    for m in _FIN_DE_BLOQUE_HTML.finditer(texto, 0, ini):
        b_ini = m.end()
    m = _FIN_DE_BLOQUE_HTML.search(texto, fin)
    return b_ini, (m.start() if m else len(texto))


def _quitar_la_oracion(texto: str, ini: int, fin: int) -> str:
    """Borra texto[ini:fin] sin juntar párrafos ni dejar renglones en blanco al
    borde del bloque: el argumento se imprime con sus saltos (pre-wrap)."""
    antes, oracion, despues = texto[:ini], texto[ini:fin], texto[fin:]
    if not antes.strip() or antes.rstrip().endswith(">"):
        return antes + despues.lstrip()
    if not despues.strip() or despues.lstrip().startswith("<"):
        return antes + despues
    salto = oracion[: len(oracion) - len(oracion.lstrip())]
    if "\n" in salto and not re.match(r"[ \t]*\n", despues):
        return antes + salto + despues.lstrip(" \t")
    return antes + despues


def _limpiar_espacios(texto: str) -> str:
    # Sin tocar los saltos de renglón: `\s` juntaba todos los párrafos en uno.
    texto = re.sub(r"[ \t]{2,}", " ", texto)
    return re.sub(r"[ \t]+([.,;:])", r"\1", texto).strip()


def _borrar_las_oraciones_marcadas(texto: str) -> str:
    """Se lleva la oración entera donde quedó una marca, hasta su punto."""
    while _MARCA_DE_ORACION_MUERTA in texto:
        i = texto.index(_MARCA_DE_ORACION_MUERTA)
        ini, fin = _limites_de_la_oracion(
            _tapar_los_puntos_de_las_citas(texto), i, i + len(_MARCA_DE_ORACION_MUERTA)
        )
        texto = _quitar_la_oracion(texto, ini, fin)
    return _limpiar_espacios(texto)


# ── La oración de la petición no se borra, si es la única (24-09-2026) ────
#
# La red del 22-09 borraba entera la oración con un relleno o un pedazo de la
# causal. A veces esa era la oración de la petición, y el escrito se quedaba
# sin «SE SOLICITA EL LEVANTAMIENTO»: no le pedía nada a la entidad. Su propia
# prueba del concepto 2 lo hacía sin notarlo.
#
# Ahora la oración se borra, salvo que traiga la petición y la petición no
# quede a salvo en otra oración del mismo bloque. Es la regla de
# `peticion_a_salvo` de la frase «definitiva», aplicada a todas las citas de
# una vez: si dos oraciones con relleno traen cada una su petición, no se
# protegen la una a la otra hasta borrarse las dos. Cuando la oración se
# queda, la cita va como paráfrasis y se anota para revisarla a mano.
#
# Se descartaron dos salidas el mismo día, por la revisión adversarial:
#  - quitar solo la cláusula del pedazo: cortaba la petición cuando
#    compartían cláusula («SE SOLICITA RESPETUOSAMENTE EL LEVANTAMIENTO.»);
#  - salvar la oración por la sola palabra LEVANTAMIENTO: volvía a meter el
#    relleno del concepto 1 de la 538275 aunque la petición ya estuviera
#    entera en otra oración.
_FICHA_DE_CITA = "\x00CITA-SIN-RESPALDO-{}\x00"
_RE_FICHA_DE_CITA = re.compile(r"\x00CITA-SIN-RESPALDO-\d+\x00")


def _resolver_las_citas_sin_respaldo(texto: str, pendientes: dict[str, str]) -> str:
    """Cada ficha es una cita que no es una frase; `pendientes` dice su paráfrasis."""
    tapado = _tapar_los_puntos_de_las_citas(texto)
    oraciones: dict[tuple[int, int], list[str]] = {}
    for ficha in pendientes:
        i = texto.find(ficha)
        if i >= 0:
            limites = _limites_de_la_oracion(tapado, i, i + len(ficha))
            oraciones.setdefault(limites, []).append(ficha)
    borrar = []
    for ini, fin in oraciones:
        b_ini, b_fin = _limites_del_bloque(texto, ini, fin)
        fuera, pos = [], b_ini
        for c_ini, c_fin in sorted(c for c in oraciones if b_ini <= c[0] < b_fin):
            fuera.append(texto[pos:c_ini])
            pos = max(pos, c_fin)
        fuera.append(texto[pos:b_fin])
        a_salvo = bool(_LA_PETICION.search("".join(fuera)))
        propia = _RE_FICHA_DE_CITA.sub(" ", texto[ini:fin])
        if a_salvo or not _LLEVA_LA_PETICION.search(propia):
            borrar.append((ini, fin))
        else:
            _no_se_borra_la_peticion(pendientes[oraciones[(ini, fin)][0]])
    for ini, fin in sorted(borrar, reverse=True):
        texto = _quitar_la_oracion(texto, ini, fin)
    for ficha, parafrasis in pendientes.items():
        texto = texto.replace(ficha, parafrasis)
    return _limpiar_espacios(texto)


def _no_se_borra_la_peticion(contenido: str) -> None:
    logger.warning(
        "[DESCOMILLAR-CITAS] una cita sin respaldo va en la oración de la petición "
        "de levantamiento, y no hay otra: la oración no se borra y la cita queda "
        f"como paráfrasis. Revísela a mano: «{contenido[:80]}»"
    )


def _descomillar_citas_falsas(texto: str, issues, texto_glosa: str = "") -> str:
    """Quita las comillas de las citas marcadas CITA_LITERAL_FALSA.

    07-10-2026: el análisis ya no la usa (decisión de Yesid: la cita falsa deja
    el escrito NO LISTO y no se vuelve paráfrasis). Se conserva por si se
    decide volver; ver la red final de la revisión de citas en `analizar`.

    Recibe el dictamen y los issues del citation_verifier; para cada
    CITA_LITERAL_FALSA reemplaza «X» / "X" por la versión SIN comillas
    precedida de "EN LOS TÉRMINOS DE" (paráfrasis neutra). Solo toca los
    spans que matchean un issue — las citas verificadas quedan intactas.
    """
    if not texto or not issues:
        return texto
    # 30-09-2026 (revisión del caso 5): sin las de la forma «"…" (ART. N …)».
    # Esta red no reescribe esa forma, y su huella (los primeros caracteres)
    # hacía reescribir o borrar OTRA cita que empezara igual.
    # 05-10-2026: tampoco las de la referencia delante («LEY 1438 DE 2011, ART.
    # 57, “…”»), por la misma razón.
    # 07-10-2026: ni ninguna otra con `forma` —la cláusula que se nombra sin
    # «LA», la que «SE LEE TEXTUALMENTE» y la del final que no está en la norma—:
    # vuelta paráfrasis, la cláusula inventada quedaba «LISTO» igual, ahora sin
    # comillas. Se quedan como están y el escrito queda NO LISTO.
    falsas = [
        i
        for i in issues
        if (i or {}).get("tipo") == "CITA_LITERAL_FALSA" and not (i or {}).get("forma")
    ]
    if not falsas:
        return texto

    try:
        from app.services.citation_verifier import _normalizar as _norm_cita
    except ImportError as _e_imp:
        logger.warning(f"[CITAS] descomillado de citas falsas inactivo: {_e_imp}")
        return texto

    # El issue trae la cita truncada a 140 chars y envuelta en «»; usamos el
    # prefijo normalizado como huella para localizar el span original.
    huellas: list[str] = []
    for i in falsas:
        c = str(i.get("cita") or "").strip().strip("«»").strip()
        if c.endswith("..."):
            c = c[:-3]
        cn = _norm_cita(c)
        if len(cn) >= 15:
            huellas.append(cn)
    if not huellas:
        return texto

    def _es_falsa(contenido: str) -> bool:
        # El dictamen ya está en HTML: un «...» puede traer <br/> adentro,
        # pero el issue del verifier se construyó sobre texto SIN tags
        # (_quitar_html) — se igualan las condiciones antes de comparar.
        cn = _norm_cita(re.sub(r"<[^>]+>", " ", contenido))
        if len(cn) < 15:
            return False
        for h in huellas:
            corte = min(len(h), len(cn), 60)
            if corte >= 15 and cn[:corte] == h[:corte]:
                return True
        return False

    # Ronda 10 (17-jun-2026) — el contexto manda, no la cita. Producción
    # 17-jun (FAMISANAR HUS0000507120): "TAMBIÉN, SE INCUMPLE CON LA CLÁUSULA
    # 5 DEL CONTRATO QUE ESTABLECE: en los términos de Las partes acuerdan
    # ...". El conector salió en minúscula porque la cita interna está en
    # mixed-case, pero el párrafo huésped es CAPS sostenido — se ve roto.
    # Detectamos la mayúscula del párrafo huésped (60 chars antes del span)
    # en lugar de la del contenido citado.
    def _conector_por_contexto(texto_completo: str, span_inicio: int) -> str:
        if _el_parrafo_va_en_mayusculas(texto_completo, span_inicio):
            return "EN LOS TÉRMINOS DE "
        return "en los términos de "

    n_reemplazos = 0
    # 22-09-2026: si lo entrecomillado no es una frase con sentido —un relleno
    # como «CLÁUSULA X», o un jirón de la propia causal— no se descomilla: su
    # oración se va entera. 24-09-2026: salvo que sea la única oración de la
    # petición; eso se decide al final, con todas las citas a la vista
    # (_resolver_las_citas_sin_respaldo). Mientras, la cita queda como ficha.
    pendientes: dict[str, str] = {}

    def _pendiente(parafrasis: str) -> str:
        ficha = _FICHA_DE_CITA.format(len(pendientes))
        pendientes[ficha] = parafrasis
        return ficha

    def _sub_chevron(m: "re.Match[str]") -> str:
        nonlocal n_reemplazos
        contenido = m.group(1)
        if _es_falsa(contenido):
            n_reemplazos += 1
            # Ronda 26: si la cita ya arranca con un conector propio
            # ("Conforme a...", "Según...", "De acuerdo..."), anteponer
            # "en los términos de" produce "en los términos de conforme
            # al..." (visto en producción 2-jul, dictamen COMPENSAR).
            if re.match(r"\s*(conforme|seg[úu]n|de acuerdo)\b", contenido, re.IGNORECASE):
                parafrasis = contenido
            else:
                parafrasis = _conector_por_contexto(texto, m.start()) + contenido
            if not _es_una_proposicion_citable(contenido, texto_glosa):
                return _pendiente(parafrasis)
            return parafrasis
        return m.group(0)

    def _sub_atribuida(m: "re.Match[str]") -> str:
        nonlocal n_reemplazos
        contenido = m.group(2)
        if _es_falsa(contenido):
            n_reemplazos += 1
            # El verbo de atribución (group 1) ya está en el span; el
            # contexto previo se mide desde el inicio del match completo.
            parafrasis = m.group(1) + _conector_por_contexto(texto, m.start()) + contenido
            if not _es_una_proposicion_citable(contenido, texto_glosa):
                return _pendiente(parafrasis)
            return parafrasis
        return m.group(0)

    resultado = _PAT_DESCOMILLAR_CHEVRON.sub(_sub_chevron, texto)
    resultado = _PAT_DESCOMILLAR_ATRIBUIDA.sub(_sub_atribuida, resultado)
    if pendientes:
        resultado = _resolver_las_citas_sin_respaldo(resultado, pendientes)
    if n_reemplazos:
        # 05-08-2026 (OT-007) — cuando la cita venía con verbo de atribución
        # ("EL CONTRATO ESTABLECE: «...»"), el conector neutro se sumaba al
        # verbo y salía "ESTABLECE: EN LOS TÉRMINOS DE el pagador
        # reconocerá...", que no se puede leer. Visto en producción el
        # 05-08 en tres dictámenes seguidos (AURORA, COOSALUD y COMPENSAR).
        # El verbo ya dice que es una atribución: sobra el conector.
        resultado = _reparar_atribucion_colgada(resultado)
    # Una comilla que se abre y nunca se cierra delata el recorte igual que un
    # renglón partido — salió así en el concepto 2 de la 538275. Se limpia
    # SIEMPRE que la red haya tocado el texto, no sólo cuando borró una
    # oración: la primera versión de esto sólo miraba el segundo caso.
    # 24-09-2026: se empareja bloque por bloque, como la red del final. Antes
    # quitaba TODAS las comillas del escrito —también las de una cita buena de
    # otro párrafo— y con `\s` juntaba todos los párrafos en uno.
    if n_reemplazos and resultado.count("«") != resultado.count("»"):
        resultado = _quitar_comillas_sin_cerrar(resultado)
    if n_reemplazos:
        logger.warning(
            f"[DESCOMILLAR-CITAS] {n_reemplazos} cita(s) literal(es) FALSA(s): "
            "las que eran una frase quedaron como paráfrasis sin comillas; las "
            "que eran relleno se fueron con su oración."
        )
    return resultado


# ── Placeholders crudos en el output (12-jun-2026, ronda 2 — fix #6) ──
# Evidencia: dictamen entregado con "INTERPUESTA POR [ENTIDAD], RESPECTO DE
# LA PRESCRIPCIÓN Y EJECUCIÓN DEL [SERVICIO] FACTURADO POR [VALOR REAL]...
# LA GLOSA [CODIGO]". El sanitizer 16a solo cubría "$[...]" con prefijo $.
# MAYÚSCULAS sostenidas dentro de corchetes — no confunde con "[sic]".
_PAT_PLACEHOLDER_CRUDO = re.compile(r"\[([A-ZÁÉÍÓÚÑ_ ]{3,})\]")

_PLACEHOLDER_NEUTRO_VALOR = "EL VALOR INDICADO EN EL EXPEDIENTE"

# Lo que la IA copia del prompt al escrito (05-10-2026, batería del 05-10): la
# longitud pedida de cada párrafo, «(≈55 PALABRAS)» o «(60-80 PALABRAS)».
_RE_LONGITUD_DEL_PROMPT = re.compile(
    r"\(\s*[≈~]?\s*\d{2,3}\s*(?:[-–]\s*\d{2,3}\s*)?PALABRAS?\s*\)", re.IGNORECASE
)
# 06-10-2026 (GL-4962) — el marcador del código copiado sin corchetes: «SOBRE
# EL CÓDIGO DE LA GLOSA» y «EL LEVANTAMIENTO DE LA GLOSA CÓDIGO DE LA GLOSA»,
# donde iba TA0201. Ahora el prompt lleva el código real; esto lo marca si la
# IA lo vuelve a copiar de otra parte.
_RE_CODIGO_SIN_LLENAR = re.compile(
    r"\bGLOSA\s+C[ÓO]DIGO\s+DE\s+(?:LA\s+)?GLOSA\b|\bSOBRE\s+EL\s+C[ÓO]DIGO\s+DE\s+(?:LA\s+)?GLOSA\b",
    re.IGNORECASE,
)


def anotaciones_del_prompt(texto: str) -> list[str]:
    """Anotaciones del prompt y marcas sin llenar que quedaron en el escrito.

    «(≈55 PALABRAS)» y las marcas como «[RELEVANTE]» que el motor no supo
    llenar. «[SIC]» no cuenta: es legítimo en un escrito.
    """
    halladas: list[str] = []
    for m in _RE_LONGITUD_DEL_PROMPT.finditer(texto or ""):
        if m.group(0) not in halladas:
            halladas.append(m.group(0))
    for m in _PAT_PLACEHOLDER_CRUDO.finditer(texto or ""):
        if m.group(1).strip().upper() != "SIC" and m.group(0) not in halladas:
            halladas.append(m.group(0))
    for m in _RE_CODIGO_SIN_LLENAR.finditer(texto or ""):
        if m.group(0) not in halladas:
            halladas.append(m.group(0))
    return halladas


# «SE ADJUNTA…» con el expediente vacío (05-10-2026, aprobado por Yesid). En la
# batería del 05-10 (B18-1, un cobro doble) el escrito decía «Y SE ADJUNTA
# INFORME ÚNICO DE LECTURA…» sin que hubiera un solo soporte, y ningún freno lo
# veía: el de «SE ANEXAN» del cierre vive en el prompt, y el de «AFIRMA SIN
# PROBAR» es solo de las glosas de soportes. Con el expediente vacío y nada
# adjunto, todo «se adjunta» es falso, lo escriba quien lo escriba.
#
# No cuenta lo negado («NO SE ADJUNTA LA LECTURA», que suele ser la queja de la
# entidad), ni lo que la entidad dice que se adjuntó («SOLO SE ADJUNTA UN
# INFORME»), ni lo que se pide («QUE SE ADJUNTE»: subjuntivo, no lo lee).
# «REMITIR» y «ACOMPAÑAR» no entran: «NOS REMITIMOS A LO DISPUESTO EN…» cita una
# norma y «CUADRO QUE SE ACOMPAÑA DE FIEBRE» es la historia clínica.
_RE_DICE_QUE_ADJUNTA = re.compile(
    r"(?<![A-ZÁÉÍÓÚÑ])(?:"
    r"SE\s+(?:ADJUNTA|ANEXA|ALLEGA|APORTA)N?"
    r"|(?:ADJUNTA|ANEXA|ALLEGA|APORTA)MOS"
    r")(?![A-ZÁÉÍÓÚÑ])",
    re.IGNORECASE,
)
_RE_ANTES_NO_ES_DEL_HUS = re.compile(
    r"(?:\bNO|\bSOLO|\bSÓLO|\bÚNICAMENTE|\bUNICAMENTE)\s+$", re.IGNORECASE
)


# Instrucciones para el auditor dentro de lo que se radica (05-10-2026,
# aprobado por Yesid). GL-4895 (PPL, sin fechas) salió «✓ VALIDADO» con
# «VERIFICAR LA FECHA DEL SERVICIO ANTES DE RADICAR» en el renglón Contrato y
# «CONFIRME LA FECHA DE PRESTACIÓN ANTES DE RADICAR» en el de Tarifa aplicada:
# los pone la ficha del contrato cuando no hay fecha del servicio
# (`glosa_ia_prompts.get_contrato`), y son para el auditor, no para la entidad.
_RE_RENGLON_DE_LA_FICHA = re.compile(
    r"<b>\s*(Contrato|Tarifa\s+(?:aplicada|pactada))\s*:\s*</b>(.*?)</div>",
    re.IGNORECASE | re.DOTALL,
)
_RE_INSTRUCCION_AL_AUDITOR = re.compile(
    r"\b(?:VERIFICAR|VERIFIQUE|CONFIRME|CONFIRMAR)\b[^.<]{0,90}?\bANTES\s+DE\s+RADICAR\b",
    re.IGNORECASE,
)


def instrucciones_para_el_auditor(dictamen: str) -> list[tuple[str, str]]:
    """(renglón, frase) de cada instrucción para el auditor que quedó en el documento.

    Mira los renglones Contrato y Tarifa del documento y la argumentación; no
    los avisos del motor, que sí son para el auditor.
    """
    from app.services.dictamen_secciones import bloques_de_argumentacion

    halladas: list[tuple[str, str]] = []
    lugares = [
        (re.sub(r"\s+", " ", m.group(1)).strip(), re.sub(r"<[^>]+>", " ", m.group(2)))
        for m in _RE_RENGLON_DE_LA_FICHA.finditer(dictamen or "")
    ]
    # Solo los bloques de la argumentación: sin ellos, `_todo_el_escrito` da el
    # texto entero, y ahí entran los recuadros del motor, que sí son para el
    # auditor («verifique el soporte antes de radicar»).
    bloques = bloques_de_argumentacion(dictamen or "")
    if bloques:
        lugares.append(("Argumentación", re.sub(r"<[^>]+>", " ", " ".join(bloques))))
    for renglon, texto in lugares:
        for m in _RE_INSTRUCCION_AL_AUDITOR.finditer(texto or ""):
            hallada = (renglon, re.sub(r"\s+", " ", m.group(0)).strip())
            if hallada not in halladas:
                halladas.append(hallada)
    return halladas


def dice_que_adjunta(texto: str) -> str:
    """La frase del escrito en la que el hospital dice que adjunta algo, o vacío."""
    for m in _RE_DICE_QUE_ADJUNTA.finditer(texto or ""):
        if _RE_ANTES_NO_ES_DEL_HUS.search(texto[max(0, m.start() - 14) : m.start()]):
            continue
        inicio = max(texto.rfind(". ", 0, m.start()) + 2, 0)
        fin = texto.find(".", m.end())
        return texto[inicio : fin if fin != -1 else len(texto)].strip()
    return ""


def _rellenar_placeholders(texto: str, eps: str = "", codigo: str = "", valor: str = "") -> str:
    """Reemplaza placeholders crudos por los datos reales del caso.

    [ENTIDAD]/[EPS] → eps real · [CODIGO]/[CÓDIGO] → código real ·
    [VALOR REAL]/[VALOR] → valor formateado (>0) o frase neutra ·
    [SERVICIO] → "EL SERVICIO FACTURADO". Si tras reemplazar queda CUALQUIER
    [PLACEHOLDER] en mayúsculas, se registra warning (y el post_validator lo
    marca GRAVE en los flujos con Quality Gate).
    """
    if not texto or "[" not in texto:
        return texto

    eps_up = (eps or "").upper().strip()
    eps_txt = eps_up if eps_up and eps_up not in ("OTRA / SIN DEFINIR", "OTRA") else ""
    codigo_txt = (codigo or "").strip()
    if codigo_txt.upper() in ("", "N/A"):
        codigo_txt = ""
    valor_txt = ""
    try:
        from app.utils.moneda import parse_valor_cop as _pvc_ph

        if valor and _pvc_ph(valor) > 0:
            valor_txt = str(valor).strip()
    except Exception:
        valor_txt = ""

    reemplazos = {
        "ENTIDAD": eps_txt or "LA ENTIDAD PAGADORA",
        "EPS": eps_txt or "LA ENTIDAD PAGADORA",
        "ENTIDAD PAGADORA": eps_txt or "LA ENTIDAD PAGADORA",
        "NOMBRE EPS": eps_txt or "LA ENTIDAD PAGADORA",
        "NOMBRE DE LA ENTIDAD": eps_txt or "LA ENTIDAD PAGADORA",
        "CODIGO": codigo_txt or "EL CÓDIGO DE GLOSA APLICADO",
        "CÓDIGO": codigo_txt or "EL CÓDIGO DE GLOSA APLICADO",
        "CODIGO GLOSA": codigo_txt or "EL CÓDIGO DE GLOSA APLICADO",
        "CÓDIGO GLOSA": codigo_txt or "EL CÓDIGO DE GLOSA APLICADO",
        "CODIGO REAL": codigo_txt or "EL CÓDIGO DE GLOSA APLICADO",
        "CÓDIGO REAL": codigo_txt or "EL CÓDIGO DE GLOSA APLICADO",
        "VALOR REAL": valor_txt or _PLACEHOLDER_NEUTRO_VALOR,
        "VALOR": valor_txt or _PLACEHOLDER_NEUTRO_VALOR,
        "VALOR OBJETADO": valor_txt or _PLACEHOLDER_NEUTRO_VALOR,
        "VALOR FACTURADO": valor_txt or _PLACEHOLDER_NEUTRO_VALOR,
        "MONTO": valor_txt or _PLACEHOLDER_NEUTRO_VALOR,
        "MONTO REAL": valor_txt or _PLACEHOLDER_NEUTRO_VALOR,
        "SERVICIO": "EL SERVICIO FACTURADO",
        "DESCRIPCION DEL SERVICIO": "EL SERVICIO FACTURADO",
        "DESCRIPCIÓN DEL SERVICIO": "EL SERVICIO FACTURADO",
        "TIPO DE SERVICIO": "EL SERVICIO FACTURADO",
        "TIPO COMPLETO": "EL CONCEPTO OBJETADO",
        "PROCEDIMIENTO": "EL PROCEDIMIENTO FACTURADO",
        "FECHA": "LA FECHA INDICADA EN EL EXPEDIENTE",
        "FECHA REAL": "LA FECHA INDICADA EN EL EXPEDIENTE",
    }

    def _sub(m: "re.Match[str]") -> str:
        clave = re.sub(r"\s+", " ", m.group(1)).strip()
        return reemplazos.get(clave, m.group(0))

    resultado = _PAT_PLACEHOLDER_CRUDO.sub(_sub, texto)

    # Limpieza gramatical post-reemplazo: "DEL [SERVICIO] FACTURADO" →
    # "DEL EL SERVICIO FACTURADO FACTURADO" sin estos ajustes.
    resultado = re.sub(r"\bDEL\s+EL\s+", "DEL ", resultado, flags=re.IGNORECASE)
    resultado = re.sub(r"\bDE\s+EL\s+SERVICIO\b", "DEL SERVICIO", resultado, flags=re.IGNORECASE)
    resultado = re.sub(
        r"\bSERVICIO\s+FACTURADO\s+FACTURADO\b",
        "SERVICIO FACTURADO",
        resultado,
        flags=re.IGNORECASE,
    )
    resultado = re.sub(
        r"\bLA\s+GLOSA\s+EL\s+C[ÓO]DIGO\s+DE\s+GLOSA\s+APLICADO\b",
        "LA GLOSA APLICADA",
        resultado,
        flags=re.IGNORECASE,
    )

    residuales = _PAT_PLACEHOLDER_CRUDO.findall(resultado)
    if residuales:
        logger.warning(
            f"[PLACEHOLDERS] {len(residuales)} placeholder(s) sin equivalencia tras "
            f"sanitizar: {residuales[:3]} — el dictamen requiere revisión."
        )
    return resultado


# ── Fechas de ratificación EN EL TEXTO (12-jun-2026, ronda 2 — fix #5) ──
# Evidencia: "Fecha radicación: 2026-03-01. Fecha recepción ratificación:
# 2026-05-30" (≈60 días hábiles) y el dictamen ni lo mencionó. El
# texto_fijo_detector solo cubre extemporaneidad de glosa INICIAL con
# campos de BD; aquí las fechas vienen EN EL TEXTO y es una RATIFICACIÓN.
_PAT_FECHA_TEXTO = re.compile(r"(\d{4}-\d{1,2}-\d{1,2})|(\d{1,2}/\d{1,2}/\d{4})")
# Ronda 3 (16-jun-2026): el usuario tipeó "Glosa inicial notificada el
# 10/04/2026 y RATIFICADA por la EPS el 15/06/2026" — formas verbales que el
# patrón anterior (label "FECHA RADICACIÓN:") no atrapaba. Ampliamos:
#   • Radicación: + "GLOSA INICIAL (FUE) NOTIFICADA EL" / "RADICADA EL"
#   • Ratificación: + "RATIFICADA (POR LA EPS) EL" / "RATIFICADO EL"
_PAT_LABEL_RADICACION_TXT = re.compile(
    r"(?:FECHA\s+(?:DE\s+)?)?RADICACI[ÓO]N(?:\s+(?:DE\s+)?(?:LA\s+)?FACTURA)?\s*[:\-–]?\s*"
    r"|(?:LA\s+)?GLOSA(?:\s+INICIAL)?\s+(?:FUE\s+)?(?:NOTIFICAD[AO]|RADICAD[AO])"
    r"(?:\s+(?:POR\s+(?:LA\s+)?(?:EPS|ENTIDAD)))?(?:\s+EL)?\s*[:\-–]?\s*",
    re.IGNORECASE,
)
_PAT_LABEL_RATIFICACION_TXT = re.compile(
    r"(?:FECHA\s+(?:DE\s+)?)?(?:RECEPCI[ÓO]N|NOTIFICACI[ÓO]N)\s+(?:DE\s+(?:LA\s+)?)?"
    r"RATIFICACI[ÓO]N\s*[:\-–]?\s*"
    r"|RATIFICACI[ÓO]N\s+(?:RECIBIDA|NOTIFICADA)(?:\s+EL)?\s*[:\-–]?\s*"
    r"|RATIFICAD[AO](?:\s+(?:POR\s+(?:LA\s+)?(?:EPS|ENTIDAD)))?(?:\s+EL)?\s*[:\-–]?\s*",
    re.IGNORECASE,
)


def _fecha_a_iso(fecha_str: str) -> Optional[str]:
    """ "2026-03-01" o "01/03/2026" → "2026-03-01" (None si no parsea)."""
    s = (fecha_str or "").strip()
    m_iso = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})$", s)
    m_col = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})$", s)
    try:
        if m_iso:
            d = datetime(int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3)))
        elif m_col:
            d = datetime(int(m_col.group(3)), int(m_col.group(2)), int(m_col.group(1)))
        else:
            return None
        return d.strftime("%Y-%m-%d")
    except ValueError:
        return None


def _fecha_tras_label(texto: str, pat_label: re.Pattern) -> Optional[str]:
    """Primera fecha (ISO o dd/mm/yyyy) dentro de los 30 chars tras el label."""
    for m in pat_label.finditer(texto or ""):
        ventana = texto[m.end() : m.end() + 30]
        m_fecha = _PAT_FECHA_TEXTO.search(ventana)
        if m_fecha and m_fecha.start() <= 5:
            return _fecha_a_iso(m_fecha.group(0))
    return None


def detectar_fechas_en_texto(texto: str) -> dict:
    """Detecta el par radicación → recepción/notificación de RATIFICACIÓN.

    Solo fechas etiquetadas (radicación / recepción-notificación de la
    ratificación) — los demás pares de fechas del texto se ignoran. NO toca
    la lógica de texto_fijo de BD existente: esto alimenta ÚNICAMENTE el
    bloque de prompt "[EXTEMPORANEIDAD DETECTADA]" del flujo analizar().

    Returns:
        {"fecha_radicacion": "YYYY-MM-DD"|None,
         "fecha_ratificacion": "YYYY-MM-DD"|None}
    """
    if not texto:
        return {"fecha_radicacion": None, "fecha_ratificacion": None}
    return {
        "fecha_radicacion": _fecha_tras_label(texto, _PAT_LABEL_RADICACION_TXT),
        "fecha_ratificacion": _fecha_tras_label(texto, _PAT_LABEL_RATIFICACION_TXT),
    }


# Término de referencia para la respuesta de la EPS a la respuesta de la IPS
# (ratificación): Art. 57 Ley 1438/2011. Conservador: 30 días hábiles.
DIAS_HABILES_LIMITE_RATIFICACION = 30


# ── Citas inducidas por la EPS (ronda 5, 16-jun-2026 — fix E) ──
# Evidencia caso 3 (Sanitas): la EPS apoya su glosa en una "Sentencia
# C-313 de 2014" con texto entrecomillado inventado. El dictamen original
# ignoró la cita y argumentó por el otro lado — el gestor humano queda
# con la duda de si esa cita era válida. Detectar: cita textual atribuida
# a NORMA o SENTENCIA dentro del texto de la glosa, para inyectar un
# bloque al prompt que obligue a desvirtuarla EXPLÍCITAMENTE.
_PAT_CITA_INDUCIDA = re.compile(
    # "Sentencia C-313 de 2014 ... 'establece que las IPS...'" o
    # "Circular 066 de 2010 ... 'dispone la devolución...'" — el verbo
    # ("establece", "dispone", "señala") puede ir FUERA o DENTRO de las
    # comillas. El texto entre la norma y la comilla de apertura es
    # variable (corte ≤180 chars) para tolerar "de la Corte
    # Constitucional, que en su parte resolutiva". El verbo se exige
    # cerca de la cita (no en la norma misma).
    #
    # Ronda 6 (16-jun-2026 — fix F): añadidos NOM mexicana, ISO/IEC/IEEE,
    # CONVENIO/ACUERDO/GUÍA. Evidencia caso 12 (Compensar): la EPS citó
    # "NOM-035-STPS-2018" e "ISO 9001:2015 cláusula 8.5.1" como si
    # aplicaran en Colombia — son estándares extranjeros sin valor
    # vinculante. El regex anterior solo cubría LEY/DECRETO/RESOLUCIÓN/
    # CIRCULAR/SENTENCIA, así que estas pasaban sin disparar el bloque.
    r"(SENTENCIA\s+[CTSU][\-‐-―]?\d{1,4}(?:[\-/]\s*|\s+DE\s+|\s+)\d{4}|"
    r"CIRCULAR\s+\d{1,4}(?:\s+DE\s+\d{4})?|"
    r"RESOLUCI[ÓO]N\s+\d{1,4}(?:\s+DE\s+\d{4})?|"
    r"LEY\s+\d{1,4}(?:\s+DE\s+\d{4})?|"
    r"DECRETO\s+\d{1,4}(?:\s+DE\s+\d{4})?|"
    r"NOM[\-‐]?\d{1,4}(?:[\-‐][A-Z]{2,5})?(?:[\-‐]\d{4})?|"
    r"ISO\s+\d{3,5}(?::\d{4})?(?:\s+CL[ÁA]USULA\s+\d+(?:\.\d+){0,3})?|"
    r"IEC\s+\d{3,5}(?::\d{4})?|"
    r"IEEE\s+\d{3,5}(?:\.\d+)?|"
    r"CONVENIO\s+\d{1,4}(?:\s+(?:DE\s+\d{4}|OIT))?|"
    r"ACUERDO\s+\d{1,4}(?:\s+DE\s+\d{4})?|"
    r"GU[ÍI]A\s+(?:[A-Z]{2,6}(?:/[A-Z]{2,6})?|N[°º]\s+\d+|\d+|DE\s+PR[ÁA]CTICA)|"
    # Ronda 9 (17-jun-2026): guías internacionales clínicas. Evidencia
    # caso 17 (Compensar fractura cadera): la EPS citó 'OMS Guidelines
    # on Hip Fracture Care 2024', 'Manual MERCK Edition 2025', 'JCI
    # Standards 6th Edition' como si aplicaran en Colombia. No son
    # vinculantes en vía de glosa — el dictamen debe desvirtuarlas.
    r"OMS\s+GUIDELINES?(?:\s+ON\s+[A-Z][A-Z\s]{2,40})?(?:\s+\d{4})?|"
    r"WHO\s+GUIDELINES?(?:\s+ON\s+[A-Z][A-Z\s]{2,40})?(?:\s+\d{4})?|"
    r"(?:MANUAL\s+)?MERCK(?:\s+(?:EDITION|EDICI[ÓO]N))?\s*\d*(?:\s+\d{4})?|"
    r"JCI(?:\s+(?:STANDARDS?|INTERNATIONAL))?(?:\s+(?:FOR\s+|6TH\s+|\d+[A-Z]{0,3}\s+))?(?:HOSPITAL\s+ACCREDITATION|EDITION)?|"
    r"AHA(?:/ASA)?(?:\s+GUIDELINES?)?(?:\s+\d{4})?|"
    r"AAOS(?:\s+(?:GUIDELINE|CLINICAL\s+PRACTICE))?(?:\s+\d{4})?|"
    r"NCCN(?:\s+GUIDELINES?)?(?:\s+\d{4})?|"
    r"ESMO(?:\s+GUIDELINES?)?(?:\s+\d{4})?|"
    r"UHMS(?:\s+(?:GUIDELINES?|INDICATIONS?))?(?:\s+\d{4})?|"
    r"UPTODATE(?:\s+\d{4})?|"
    r"PROTOCOLO\s+INSTITUCIONAL(?:\s+INTERNO)?|"
    r"STANDARDS?\s+(?:JCI|HOSPITAL|INTERNATIONAL)[A-Z\s]{0,40})"
    r"[\s\S]{0,180}?"
    r"['\"‘’“”«»]"
    r"([^'\"‘’“”«»]*?"
    r"(?:ESTABLEC[EI]|DISPON[EI]|SE[NÑ]ALA|ORDENA|DECLARA|DEFINE|DICE|RECONOC[EI])"
    r"[^'\"‘’“”«»]*?)"
    r"['\"‘’“”«»]",
    re.IGNORECASE,
)


def _extraer_citas_inducidas_eps(texto: str) -> list[str]:
    """Citas textuales atribuidas a normas/sentencias dentro del texto de
    la glosa. Devuelve lista de strings normalizados "Norma: «texto»".
    """
    if not texto:
        return []
    out: list[str] = []
    for m in _PAT_CITA_INDUCIDA.finditer(texto):
        norma = re.sub(r"\s+", " ", m.group(1)).strip()
        cita = re.sub(r"\s+", " ", m.group(2)).strip()
        if len(cita) >= 20:
            out.append(f"{norma}: «{cita[:200]}»")
    # Dedup por norma (la misma norma con la misma cita aparece una vez).
    vistos: set[str] = set()
    unicos: list[str] = []
    for c in out:
        if c not in vistos:
            vistos.add(c)
            unicos.append(c)
    return unicos


def _ajustar_score_por_evidencia(score: float, verif_citas, confianza) -> float:
    """Ajusta el gauge "probabilidad de éxito" con la evidencia real.

    Auditoría 10-jun-2026 P1-4: _calcular_score es una heurística estática
    (base 85-99 + bonus por cita REGEX + bonus por longitud) que nunca
    descuenta nada — las citas FABRICADAS subían el score. En paralelo el
    confidence_scorer calcula la señal honesta (cláusulas reales,
    precedente, soportes, citas verificadas) y el gestor veía "92% éxito"
    encima de "41% REFORMULAR". Reglas:
      - Cada cita inválida ALTA descuenta 8 pts; MEDIA descuenta 3.
      - El gauge nunca supera (confianza_real% + 10).
      - Piso 15 para que la barra no desaparezca (sigue siendo una defensa).
    """
    try:
        s = float(score)
        if verif_citas and isinstance(verif_citas, dict):
            issues = verif_citas.get("issues") or []
            # 30-09-2026: el revisor junta los avisos repetidos en uno con
            # `veces`; el descuento sigue siendo por cada cita inválida.
            altas = sum(
                int((i or {}).get("veces") or 1)
                for i in issues
                if (i or {}).get("severidad") == "ALTA"
            )
            medias = sum(
                int((i or {}).get("veces") or 1)
                for i in issues
                if (i or {}).get("severidad") == "MEDIA"
            )
            s -= 8.0 * altas + 3.0 * medias
        if confianza and isinstance(confianza, dict):
            conf = confianza.get("score")
            if isinstance(conf, (int, float)) and 0 <= conf <= 1:
                s = min(s, conf * 100.0 + 10.0)
        return round(max(15.0, min(100.0, s)), 1)
    except Exception as _e_aj:
        logger.warning(f"[SCORE] ajuste por evidencia no aplicado: {_e_aj}")
        return score


_SUAVIZAR_PATTERNS = [
    # Apertura obligatoria: nunca "RESPETUOSAMENTE" en la primera frase
    (r"\bESE\s+HUS\s+RESPETUOSAMENTE\s+NO\s+ACEPTA\b", "ESE HUS NO ACEPTA"),
    # ═══ REGISTRO COLOQUIAL → TÉCNICO-JURÍDICO ═══
    # (detectados en respuestas reales que debilitan la defensa)
    (r"\bLAS\s+RAZONES\s+SON\s+CLARAS[:\.,]?", "POR LAS SIGUIENTES RAZONES:"),
    (r"\bLO\s+CUAL\s+NO\s+ES\s+V[ÁA]LIDO\b", "LO CUAL NO SE AJUSTA AL MARCO CONTRACTUAL"),
    (r"\bA\s+CONVENIENCIA\b", "DE MANERA UNILATERAL"),
    (
        r"\bPAGO\s+COMPLETO\s+DEL\s+VALOR\s+FACTURADO\b",
        "RECONOCIMIENTO ÍNTEGRO DEL VALOR FACTURADO",
    ),
    (r"\bEL\s+PAGO\s+COMPLETO\b", "EL RECONOCIMIENTO ÍNTEGRO"),
    (r"\bPAGAR\s+COMPLETO\b", "RECONOCER ÍNTEGRAMENTE"),
    (r"\bES\s+CLARO\s+QUE\b", "RESULTA EVIDENTE QUE"),
    (r"\b(?:SIMPLEMENTE|B[ÁA]SICAMENTE|OBVIAMENTE|CLARAMENTE)\s+", ""),
    (r"\bELLA\s+MISMA\s+FIRM[ÓO]\b", "SUSCRITO POR LA ENTIDAD PAGADORA"),
    (r"\bQUE\s+LA\s+EPS\s+ELLA\s+MISMA\b", "QUE LA ENTIDAD PAGADORA"),
    (r"\bNO\s+EST[ÁA]\s+BIEN\b", "NO RESULTA PROCEDENTE"),
    (r"\bNO\s+ES\s+BUENA\s+IDEA\b", "NO RESULTA PROCEDENTE"),
    (
        r"\bEST[ÁA]\s+USANDO\s+UNA\s+TARIFA\s+DIFERENTE\b",
        "APLICA UNA TARIFA DIFERENTE A LA PACTADA",
    ),
    (r"\bSIN\s+APLICAR\s+DICHO\s+DESCUENTO\b", "SIN APLICAR EL DESCUENTO CONTRACTUAL CONVENIDO"),
    # Exigir → Solicitar
    (
        r"\bSE\s+EXIGE\s+EL\s+LEVANTAMIENTO\s+INMEDIATO\s+Y\s+DEFINITIVO\b",
        "SE SOLICITA RESPETUOSAMENTE EL LEVANTAMIENTO",
    ),
    (
        r"\bSE\s+EXIGE\s+EL\s+LEVANTAMIENTO\s+INMEDIATO\b",
        "SE SOLICITA RESPETUOSAMENTE EL LEVANTAMIENTO",
    ),
    (r"\bSE\s+EXIGE\s+EL\s+LEVANTAMIENTO\b", "SE SOLICITA EL LEVANTAMIENTO"),
    (r"\bSE\s+EXIGE\s+EL\s+PAGO\s+[ÍI]NTEGRO\b", "SE SOLICITA EL RECONOCIMIENTO ÍNTEGRO"),
    (r"\bSE\s+EXIGE\s+EL\s+RECONOCIMIENTO\b", "SE SOLICITA EL RECONOCIMIENTO"),
    (r"\bSE\s+EXIGE\b(?!\s+EL)", "SE SOLICITA"),
    # Obligar → establece el deber
    (
        r"\bOBLIGA\s+A\s+LA\s+ENTIDAD\s+PAGADORA\s+A\s+RECONOCER\b",
        "ESTABLECE EL DEBER DE RECONOCER",
    ),
    (r"\bOBLIGA\s+A\s+LA\s+EPS\s+A\s+RECONOCER\b", "ESTABLECE EL DEBER DE RECONOCER"),
    (r"\bOBLIGA\s+A\s+LAS\s+ENTIDADES?\b", "ESTABLECE EL DEBER DE LAS ENTIDADES"),
    # Incumplimiento hostil → diferencia susceptible
    (
        r"\bCONFIGURA\s+UN\s+INCUMPLIMIENTO\s+CONTRACTUAL\s+INJUSTIFICADO\b",
        "CORRESPONDE A UNA DIFERENCIA SUSCEPTIBLE DE SUBSANACIÓN",
    ),
    (r"\bINCUMPLIMIENTO\s+CONTRACTUAL\s+INJUSTIFICADO\b", "DIFERENCIA SUSCEPTIBLE DE SUBSANACIÓN"),
    (
        r"\bAFECTA\s+DIRECTAMENTE\s+EL\s+FLUJO\s+DE\s+RECURSOS\s+DEL\s+HOSPITAL\b",
        "AFECTA EL FLUJO DE RECURSOS INSTITUCIONALES",
    ),
    # Acusaciones
    (
        r"\bLO\s+CUAL\s+NO\s+SE\s+HA\s+CUMPLIDO\s+EN\s+ESTE\s+CASO\b\.?",
        "SE SOLICITA SU APLICACIÓN EN EL PRESENTE CASO.",
    ),
    (
        r"\bNO\s+FUE\s+RESPETADA\s+POR\s+LA\s+ENTIDAD\s+PAGADORA\b",
        "REQUIERE SU APLICACIÓN CONFORME A LO CONVENIDO",
    ),
    (
        r"\bNO\s+FUE\s+RESPETADA\s+POR\s+LA\s+EPS\b",
        "REQUIERE SU APLICACIÓN CONFORME A LO CONVENIDO",
    ),
    (r"\bCONSTITUYE\s+UN\s+ACTO\s+ABUSIVO\s+E\s+IMPROCEDENTE\b", "AMERITA SER REVISADA"),
    (r"\bCONSTITUYE\s+UN\s+ACTO\s+ABUSIVO\b", "AMERITA SER REVISADA"),
    (r"\bACTO\s+ABUSIVO\s+E\s+IMPROCEDENTE\b", "OBJECIÓN SUSCEPTIBLE DE CONCILIACIÓN"),
    (r"\bCARECE\s+DE\s+TODO\s+SUSTENTO\s+LEGAL\b", "REQUIERE MAYOR SUSTENTO"),
    (
        r"\bCARECE\s+DE\s+SUSTENTO\s+CONTRACTUAL\s+Y\s+LEGAL\b",
        "REQUIERE MAYOR SUSTENTO CONTRACTUAL Y LEGAL",
    ),
    (r"\bCARECE\s+DE\s+SUSTENTO\b", "REQUIERE MAYOR SUSTENTO"),
    # Frases redundantes
    (r"\bSE\s+REFUERZA\s+LA\s+ARGUMENTACI[ÓO]N\s+DE\s+QUE\b", "SE RATIFICA QUE"),
]

_FRASES_ROTAS_PATTERNS = [
    (
        r"RECONOCIMIENTO\s+[ÍI]NTEGRO\s+DEL\s+VALOR\s+DE\s+EL\s+VALOR\s+INDICADO\s+EN\s+EL\s+EXPEDIENTE",
        "RECONOCIMIENTO ÍNTEGRO DEL VALOR FACTURADO",
    ),
    (
        r"RECONOCIMIENTO\s+DEL\s+VALOR\s+DE\s+EL\s+VALOR\s+INDICADO\s+EN\s+EL\s+EXPEDIENTE",
        "RECONOCIMIENTO DEL VALOR FACTURADO",
    ),
    (
        r"VALOR\s+DE\s+EL\s+VALOR\s+(INDICADO|FACTURADO|OBJETADO)\s+EN\s+EL\s+EXPEDIENTE",
        r"VALOR \1 EN EL EXPEDIENTE",
    ),
    (
        r"FACTURAD[OA]\s+POR\s+VALOR\s+DE\s+EL\s+VALOR\s+(INDICADO|FACTURADO|OBJETADO)\s+EN\s+EL\s+EXPEDIENTE",
        r"FACTURADO SEGÚN CONSTA EN EL EXPEDIENTE",
    ),
    (
        r"Y\s+RECONOCIDO\s+SOLO\s+POR\s+EL\s+VALOR\s+INDICADO\s+EN\s+EL\s+EXPEDIENTE",
        "Y RECONOCIDO PARCIALMENTE POR LA ENTIDAD PAGADORA",
    ),
    (
        r"RETENCI[ÓO]N\s+DE\s+EL\s+VALOR\s+INDICADO\s+EN\s+EL\s+EXPEDIENTE",
        "LA DIFERENCIA INDICADA EN EL EXPEDIENTE",
    ),
    (r"\bDE\s+EL\s+VALOR\b", "DEL VALOR"),
]


def _suavizar_tono(texto: str) -> str:
    """Aplica patrones de tono conciliador y corrige frases rotas.

    Se ejecuta en TODOS los caminos (texto fijo, plantilla, IA) para
    garantizar un tono institucional uniforme. La defensa jurídica se
    preserva; solo se cambia la forma.
    """
    if not texto:
        return texto
    # Eliminar NIT del pagador en parentesis (bloque completo, con posibles
    # espacios, comas, puntos). Patrones que la IA suele generar:
    #   "(NIT 901.541.137-1)"  → quita el parentesis completo
    #   "(NIT 901541137-1)"
    #   ", NIT 901.541.137-1,"  → quita la clausula
    #   " NIT 901.541.137-1"    → quita el token
    # Usamos MAYUSCULAS/minúsculas para cubrir ambos.
    texto = re.sub(r"\s*\([Nn][Ii][Tt][\s\.]*\d[\d\.\s\-]*\d\s*\)", "", texto)
    texto = re.sub(r",?\s*[Nn][Ii][Tt][\s\.]*\d[\d\.\s\-]*\d,?", "", texto)
    # Limpiar dobles espacios y dobles comas que quedan tras el recorte
    texto = re.sub(r"\s+,", ",", texto)
    texto = re.sub(r",\s*,", ",", texto)
    texto = re.sub(r"\s{2,}", " ", texto)
    # Placeholders literales residuales
    texto = re.sub(
        r"\$\s*\[[A-Z_ ]+\]",
        "EL VALOR INDICADO EN EL EXPEDIENTE",
        texto,
        flags=re.IGNORECASE,
    )
    # Frases rotas (primero, para que el suavizador no sobre-escriba)
    for pat, repl in _FRASES_ROTAS_PATTERNS:
        texto = re.sub(pat, repl, texto, flags=re.IGNORECASE)
    # Tono hostil → conciliador
    for pat, repl in _SUAVIZAR_PATTERNS:
        texto = re.sub(pat, repl, texto, flags=re.IGNORECASE)
    return texto


def generar_texto_tarifa_match(
    codigo_glosa: str,
    valor_objetado: float,
    info_tarifa: dict,
) -> str:
    """Plantilla determinística cuando existe match perfecto entre el valor
    facturado por HUS y la tarifa pactada en el contrato con la EPS.

    Se usa cuando el banner de tarifa pactada detecta DEFENDER_TOTAL
    con tolerancia < $1. Evita llamar al LLM (ahorro ~8k tokens por
    glosa) y genera un argumento sólido con los datos duros del contrato.

    info_tarifa viene de tarifa_lookup_service.evaluar_glosa_tarifa() y
    contiene: tarifa.codigo_cups/descripcion/contrato_numero/modalidad,
    valor_pactado_calc, etc.
    """
    t = info_tarifa.get("tarifa") or {}
    pact = float(info_tarifa.get("valor_pactado_calc") or 0.0)
    val_fact = float(info_tarifa.get("valor_facturado") or 0.0)
    val_obj_fmt = f"$ {int(valor_objetado):,}".replace(",", ".")
    pact_fmt = f"$ {int(pact):,}".replace(",", ".")
    fact_fmt = f"$ {int(val_fact):,}".replace(",", ".") if val_fact > 0 else pact_fmt
    contrato = t.get("contrato_numero") or "contrato vigente entre las partes"
    eps = t.get("eps") or "LA ENTIDAD PAGADORA"
    cups = t.get("codigo_cups") or "—"
    desc = (t.get("descripcion") or "el servicio facturado").upper()
    modalidad = t.get("modalidad") or "pactada"
    fuente = t.get("fuente_archivo") or "catálogo oficial"

    # NO SE AFIRMA UNA MODALIDAD QUE NO CONCUERDA CON EL NÚMERO (24-08-2026).
    #
    # Esta plantilla se imprime tal cual en el documento que se radica, sin IA
    # de por medio. La auditoría encontró el mismo contrato (0525/2017 de
    # POSITIVA) y el mismo CUPS leídos de dos maneras dentro del mismo lote:
    # uno decía "$915.051, modalidad SOAT" y otros dos "SOAT -15 %".
    #
    # Cuando la fila del catálogo se contradice a sí misma —la modalidad
    # anuncia un descuento y la fila lo declara en cero— el valor se sigue
    # usando, pero la frase "BAJO LA MODALIDAD X" se cambia por una que no
    # afirma nada que no conste.
    if info_tarifa.get("tarifa_verificada") is False:
        frase_modalidad = "SEGÚN EL VALOR REGISTRADO EN EL CATÁLOGO DEL CONTRATO"
    else:
        frase_modalidad = f"BAJO LA MODALIDAD {modalidad}"

    # 05-10-2026 (GL-4919, HUS0000549506, aprobado por Yesid: «"Unitario" y
    # pedir lo objetado»). Las bilirrubinas eran tres renglones de $ 4.500
    # ($ 13.500) y el escrito decía «EL VALOR FACTURADO ($ 19.600)» y pedía «EL
    # RECONOCIMIENTO ÍNTEGRO DEL VALOR FACTURADO ($ 19.600)»: el precio de una
    # sola unidad, como si fuera todo lo cobrado. La cifra que se compara con
    # la tarifa del contrato siempre es la de una unidad, y lo que se pide es
    # lo que la entidad objetó.
    _lo_que_se_pide = (
        f"EL PAGO DE LOS {val_obj_fmt} OBJETADOS"
        if valor_objetado and valor_objetado > 0
        else "EL PAGO DEL VALOR OBJETADO"
    )
    return (
        f"ESE HUS NO ACEPTA LA GLOSA {codigo_glosa} INTERPUESTA POR {eps.upper()} "
        f"POR VALOR DE {val_obj_fmt}, TODA VEZ QUE EL VALOR UNITARIO FACTURADO ({fact_fmt}) "
        f"COINCIDE EXACTAMENTE CON LA TARIFA PACTADA EN EL {contrato} PARA EL CUPS "
        f"{cups} — {desc} — {frase_modalidad}. "
        f"LA IDENTIDAD ENTRE VALOR FACTURADO Y VALOR PACTADO CONVIERTE ESTA GLOSA "
        f"EN IMPROCEDENTE: LA ENTIDAD PAGADORA NO PUEDE DESCONOCER UNILATERALMENTE "
        f"EL VALOR QUE ELLA MISMA PACTÓ, POR APLICACIÓN DEL ARTÍCULO 871 DEL CÓDIGO "
        f"DE COMERCIO («LOS CONTRATOS DEBERÁN CELEBRARSE Y EJECUTARSE DE BUENA FE») "
        f"Y DEL ARTÍCULO 1602 DEL CÓDIGO CIVIL («TODO CONTRATO LEGALMENTE CELEBRADO "
        f"ES UNA LEY PARA LOS CONTRATANTES»). EN CONSECUENCIA, SE SOLICITA "
        f"RESPETUOSAMENTE EL LEVANTAMIENTO INMEDIATO DE LA GLOSA Y {_lo_que_se_pide}. "
        f"LA ENTIDAD PAGADORA CUENTA CON "
        f"10 DÍAS HÁBILES PARA PRONUNCIARSE CONFORME AL ARTÍCULO 57 DE LA LEY 1438 "
        # 05-10-2026 (aprobado por Yesid): decía que, sin respuesta, «operará el
        # silencio» a favor del hospital, y el propio prompt lo prohíbe (regla
        # 8.undecies): el silencio de la entidad no es aceptación.
        f"DE 2011; DE NO HACERLO, SE ACUDIRÁ A LA CONCILIACIÓN Y, DE SER NECESARIO, A "
        f"LA SUPERINTENDENCIA NACIONAL DE SALUD. "
        f"FUENTE DEL VALOR PACTADO: {fuente}. COMUNICACIONES: CARTERA@HUS.GOV.CO, "
        f"GLOSASYDEVOLUCIONES@HUS.GOV.CO."
    )


def generar_texto_aceptacion_total(
    codigo_glosa: str = "", valor: str = "", servicio: str = ""
) -> str:
    """Plantilla RE9702 — GLOSA ACEPTADA AL 100%.

    El auditor decidió aceptar la glosa completa. ESE HUS reconoce la
    objeción y aplicará nota crédito. No hay argumento jurídico; es
    una declaración formal de aceptación.
    """
    cod = codigo_glosa or "INDICADO EN EL EXPEDIENTE"
    val = (
        valor
        if valor and valor.strip() not in ("$ 0.00", "$0.00", "$ 0", "")
        else "EL VALOR INDICADO EN EL EXPEDIENTE"
    )
    srv_txt = f" RESPECTO DEL SERVICIO {servicio.upper()}" if servicio else ""
    return (
        f"ESE HUS ACEPTA LA GLOSA APLICADA BAJO EL CÓDIGO {cod} POR {val}"
        f"{srv_txt}, RECONOCIENDO LA OBJECIÓN PLANTEADA POR LA ENTIDAD "
        f"PAGADORA. SE PROCEDERÁ CON LA EMISIÓN DE LA CORRESPONDIENTE "
        f"NOTA CRÉDITO Y AJUSTE DE LA FACTURACIÓN SEGÚN LA NORMATIVA "
        f"VIGENTE (RESOLUCIÓN 2284 DE 2023 - MANUAL ÚNICO DE GLOSAS). "
        f"CUALQUIER INFORMACIÓN AL CORREO ELECTRÓNICO INSTITUCIONAL: "
        f"CARTERA@HUS.GOV.CO, GLOSASYDEVOLUCIONES@HUS.GOV.CO."
    )


def generar_texto_aceptacion_parcial(
    codigo_glosa: str = "",
    valor_objetado: float = 0.0,
    valor_aceptado: float = 0.0,
    servicio: str = "",
) -> str:
    """Plantilla RE9801 — GLOSA ACEPTADA Y SUBSANADA PARCIALMENTE.

    El auditor acepta parte de la glosa (valor_aceptado) y mantiene
    la defensa sobre la diferencia. Requiere argumento hybrid pero
    aquí generamos solo la sección de aceptación; la defensa de la
    diferencia la genera la IA aparte.
    """
    cod = codigo_glosa or "INDICADO EN EL EXPEDIENTE"
    val_obj = f"${valor_objetado:,.0f}".replace(",", ".") if valor_objetado else "EL VALOR INDICADO"
    val_ace = f"${valor_aceptado:,.0f}".replace(",", ".") if valor_aceptado else "$0"
    diferencia = max(0, valor_objetado - valor_aceptado)
    val_dif = f"${diferencia:,.0f}".replace(",", ".")
    srv_txt = f" RESPECTO DEL SERVICIO {servicio.upper()}" if servicio else ""
    return (
        f"ESE HUS ACEPTA PARCIALMENTE LA GLOSA APLICADA BAJO EL CÓDIGO "
        f"{cod}{srv_txt}. DEL VALOR TOTAL OBJETADO ({val_obj}), SE "
        f"RECONOCE COMO PROCEDENTE LA SUMA DE {val_ace}, SOBRE LA CUAL "
        f"SE EMITIRÁ LA CORRESPONDIENTE NOTA CRÉDITO. LA DIFERENCIA DE "
        f"{val_dif} NO ES ACEPTADA Y SE MANTIENE LA DEFENSA TÉCNICA "
        f"CONFORME AL ARGUMENTO JURÍDICO DESARROLLADO EN LA RESPUESTA "
        f"PRINCIPAL, CON FUNDAMENTO EN LA NORMATIVA VIGENTE (RESOLUCIÓN "
        f"2284 DE 2023 - MANUAL ÚNICO DE GLOSAS, ART. 57 LEY 1438/2011). "
        f"CUALQUIER INFORMACIÓN AL CORREO ELECTRÓNICO INSTITUCIONAL: "
        f"CARTERA@HUS.GOV.CO."
    )


# ── La aceptación parcial lleva la defensa de lo que no se acepta ─────────────
# 06-10-2026 (HUS0000538275, AU0601 de $804.000; decisión de Yesid). Yesid
# aceptó $80.000 y el papel decía que los $724.000 restantes «SE SUSTENTA[N] EN
# LA ARGUMENTACIÓN TÉCNICA Y JURÍDICA QUE SE ANEXA», pero esa argumentación no
# iba: con el campo «Valor aceptado», la defensa que redactaba la IA se botaba;
# con el botón «◐ Aceptar parcial», ni siquiera se le pedía. Radicado así, la
# entidad ratifica la diferencia sin discutirla.
#
# Ahora los dos caminos van por la IA. Se le dice cuánto se aceptó (un dato, no
# una red), defiende solo la diferencia, y el párrafo de la aceptación va
# arriba, en el mismo papel. El código de respuesta es RE9801.


def aceptacion_parcial_pedida(
    modo_respuesta: str | None,
    valor_aceptado,
    valor_aceptado_parcial,
    valor_objetado,
) -> dict | None:
    """Lo que el auditor aceptó y lo que queda por defender, o None.

    El campo «Valor aceptado» llega con el modo «defender»; el botón «◐ Aceptar
    parcial», con su propio modo y su valor. Solo es parcial si lo aceptado es
    más que cero y menos que lo objetado: si no, no hay nada que repartir.
    """
    from app.utils.moneda import parse_valor_cop

    def _pesos(v) -> float:
        try:
            return float(parse_valor_cop(v) or 0)
        except Exception:  # noqa: BLE001
            return 0.0

    modo = (modo_respuesta or "defender").lower()
    if modo == "aceptar_parcial":
        aceptado = _pesos(valor_aceptado_parcial)
    elif modo == "defender":
        aceptado = _pesos(valor_aceptado)
    else:
        return None
    objetado = _pesos(valor_objetado)
    if objetado <= 0 or aceptado <= 0 or aceptado >= objetado:
        return None
    return {"aceptado": aceptado, "objetado": objetado, "diferencia": objetado - aceptado}


def _pesos_de_la_parcial(valor: float) -> str:
    return "$" + f"{int(round(valor or 0)):,}".replace(",", ".")


def cierre_de_la_aceptacion_parcial(diferencia: float) -> str:
    """La frase que une la aceptación con la defensa. La busca el router para
    saber que el papel ya trae la defensa y no hay que reemplazarlo."""
    return (
        f"LA DIFERENCIA DE {_pesos_de_la_parcial(diferencia)} NO ES ACEPTADA, POR LAS "
        "RAZONES QUE SE EXPONEN A CONTINUACIÓN."
    )


def parrafo_aceptacion_parcial(codigo_glosa: str, parcial: dict, servicio: str = "") -> str:
    """El párrafo que va arriba de la defensa. Es el texto del área para la
    parcial, con dos cambios:
      · la glosa se nombra «LA GLOSA AU0601», como en el resto de los escritos
        de la casa. «BAJO EL CÓDIGO AU0601» lo borra la red que saca la causal
        presentada como código del servicio (`_quitar_causal_propia_del_cuerpo`);
      · el remate ya no remite a una «respuesta principal» que no existe, sino a
        lo que sigue en el mismo papel."""
    cod = codigo_glosa or "INDICADA EN EL EXPEDIENTE"
    srv = f" RESPECTO DEL SERVICIO {servicio.upper()}" if servicio else ""
    return (
        f"ESE HUS ACEPTA PARCIALMENTE LA GLOSA {cod}{srv}. "
        f"DEL VALOR TOTAL OBJETADO ({_pesos_de_la_parcial(parcial['objetado'])}), SE "
        f"RECONOCE COMO PROCEDENTE LA SUMA DE {_pesos_de_la_parcial(parcial['aceptado'])}, "
        "SOBRE LA CUAL SE EMITIRÁ LA CORRESPONDIENTE NOTA CRÉDITO. "
        + cierre_de_la_aceptacion_parcial(parcial["diferencia"])
    )


def bloque_aceptacion_parcial(codigo_glosa: str, parcial: dict) -> str:
    """El dato para la IA: cuánto aceptó el auditor y qué le toca defender."""
    acept = _pesos_de_la_parcial(parcial["aceptado"])
    obj = _pesos_de_la_parcial(parcial["objetado"])
    dif = _pesos_de_la_parcial(parcial["diferencia"])
    return (
        "═══════════════ INSTRUCCIÓN PRIORITARIA — ACEPTACIÓN PARCIAL "
        "═══════════════\n"
        f"El auditor del HUS ya decidió ACEPTAR {acept} de los {obj} objetados en la "
        f"glosa {codigo_glosa}. El motor pone ese párrafo de aceptación al comienzo del "
        f"escrito. Tu argumentación defiende SOLO la diferencia de {dif}:\n"
        f"- empieza con «ESE HUS NO ACEPTA LA DIFERENCIA DE {dif} DE LA GLOSA "
        f"{codigo_glosa}…»;\n"
        "- no vuelvas a aceptar nada ni discutas lo que ya se aceptó;\n"
        f"- en la petición final solicita el levantamiento de la glosa por {dif}, "
        f"nunca por {obj} ni por el valor íntegro.\n"
        "═══════════════════════════════════════════════════════════"
        "════════════════\n\n"
    )


_FR_CALIBRE = re.compile(r"\b(\d{1,2})\s*FR\b", re.IGNORECASE)


def bloque_dato_del_material(texto_glosa: str) -> str:
    """El dato del servicio glosado cuando es material quirúrgico (FMQ/FMO).

    06-10-2026 (HUS0000538275, GL-4958). La IA leyó «DRENAJE DE SILICONA X 19
    FR» como «DIECINUEVE FRANJAS» y presentó el FMQ943 como «MAMOPLASTIA DE
    REDUCCIÓN BILATERAL», que «aglutina el drenaje». FMQ943 es el drenaje
    mismo, y «19 FR» es su calibre. Es un dato que le faltaba a la IA, no una
    red: lo que el motor ya sabe del código (ver `cups_soat_service`) se le
    dice antes de que escriba.
    """
    from app.utils.parsers_glosa import _servicio_del_renglon_del_concepto

    renglon = _servicio_del_renglon_del_concepto(texto_glosa or "")
    if not renglon:
        return ""
    codigo, descripcion = renglon[0].upper(), renglon[1].upper()
    if codigo.startswith("FMQ"):
        que_es = "MATERIAL QUIRÚRGICO (un insumo o dispositivo médico)"
    elif codigo.startswith("FMO"):
        que_es = "MATERIAL DE OSTEOSÍNTESIS (un insumo o dispositivo médico)"
    else:
        return ""
    lineas = [
        f"[DATO DEL MOTOR SOBRE EL SERVICIO GLOSADO] El código {codigo} es un código "
        f"institucional del HUS para {que_es}, no un procedimiento: «{descripcion}» es lo "
        "que se facturó. No lo describas como una cirugía ni digas que el código incluye "
        "o «aglutina» un procedimiento; la cirugía en la que se usó, si la nombras, es "
        "otra cosa y debe salir de los soportes."
    ]
    m = _FR_CALIBRE.search(descripcion)
    if m:
        lineas.append(
            f"«{m.group(0).upper()}» es el CALIBRE del dispositivo en escala French (Fr): "
            "no es una cantidad, ni unidades, ni «franjas»."
        )
    return "\n\n" + " ".join(lineas) + "\n"


TEXTO_RATIFICADA = (
    "ESE HUS NO ACEPTA GLOSA RATIFICADA; SE MANTIENE LA RESPUESTA DADA EN TRÁMITE "
    "DE LA GLOSA INICIAL Y SE DA CONTINUACIÓN AL PROCESO DE CONFORMIDAD CON EL ARTÍCULO "
    "57 DE LA LEY 1438 DE 2011 Y EL ARTÍCULO 23 DEL DECRETO 4747 DE 2007. SE SOLICITA "
    "LA PROGRAMACIÓN DE LA FECHA DE CONCILIACIÓN DE AUDITORÍA MÉDICA Y/O TÉCNICA ENTRE "
    "LAS PARTES. DE NO LLEGARSE A ACUERDO, SE ELEVARÁ EL CONFLICTO ANTE LA "
    "SUPERINTENDENCIA NACIONAL DE SALUD SEGÚN LO DISPUESTO EN EL ART. 126 DE LA LEY "
    "1438/2011. CUALQUIER INFORMACIÓN AL CORREO ELECTRÓNICO INSTITUCIONAL: "
    "CARTERA@HUS.GOV.CO, GLOSASYDEVOLUCIONES@HUS.GOV.CO, VENTANILLA ÚNICA DE LA ESE HUS "
    "CARRERA 33 NO. 28-126. NOTA: DE ACUERDO CON EL ARTÍCULO 57 DE LA LEY 1438 DE 2011, "
    "DE NO OBTENERSE RESPUESTA A LA GLOSA RATIFICADA EN LOS TÉRMINOS ESTABLECIDOS, "
    "SE DARÁ POR LEVANTADA LA RESPECTIVA OBJECIÓN."
)


def _ratificacion_con_la_cuenta(
    texto_glosa: str,
    codigo: str,
    *,
    eps: str,
    fecha_servicio,
    info_tarifa: Optional[dict],
    valor_objetado: str,
) -> str:
    """El texto de ratificación, con la cuenta del motor si la glosa es de tarifa.

    07-10-2026 (decisión de Yesid: «que traiga la cuenta del motor»). La
    ratificación de una glosa de tarifa salía siempre NO LISTO (N20 de la
    batería nueva, las tres vueltas): el texto fijo del área no trae cifras y el
    freno «el motor liquidó el CUPS y el escrito no exhibe ninguna de esas
    cifras» lo frenaba. Se le agrega, antes de la solicitud de conciliación, el
    mismo párrafo de tarifa que el motor pone en la primera respuesta
    (`_parrafo_tarifario_determinista` con `cuenta_de_tarifa`): el contrato que
    rige y la cuenta con cifras comprobadas del anexo o de la tabla SOAT 2026.

    Sin cuenta comprobada —sin la fecha del servicio, sin el anexo, o cuando la
    cuenta le da la razón a la entidad— el texto queda como el del área: el
    motor no escribe cifras que no puede sostener, y el auditor decide.
    """
    if not str(codigo or "").strip().upper().startswith("TA"):
        return TEXTO_RATIFICADA
    try:
        from app.services.generador.tarifas import cuenta_de_tarifa
        from app.services.glosa_ia_prompts import get_contrato

        cuenta = cuenta_de_tarifa(
            info_tarifa,
            codigo,
            eps=eps,
            fecha_servicio=fecha_servicio,
            valor_objetado=valor_objetado,
        )
        if not cuenta.texto().strip():
            return TEXTO_RATIFICADA
        parrafo = _parrafo_tarifario_determinista(
            texto_glosa,
            get_contrato(eps, fecha_servicio),
            valor_objetado,
            eps=eps,
            fecha_hecho=fecha_servicio,
            codigo=codigo,
            cuenta=cuenta,
        )
    except Exception as e:  # noqa: BLE001 — sin la cuenta, el texto del área
        logger.debug(f"[RATIFICADA-CUENTA] no se agregó la cuenta: {e}")
        return TEXTO_RATIFICADA
    # Solo si la cuenta quedó de verdad en el párrafo (con contrato vigente a la
    # fecha del servicio); sin ella, el párrafo no aporta cifras.
    if not parrafo or cuenta.texto(parrafo).strip() not in parrafo:
        return TEXTO_RATIFICADA
    corte = TEXTO_RATIFICADA.index("SE SOLICITA LA PROGRAMACIÓN")
    return TEXTO_RATIFICADA[:corte] + parrafo.strip() + " " + TEXTO_RATIFICADA[corte:]


def _hay_respuesta_inicial_registrada(numero_factura: Optional[str]) -> Optional[bool]:
    """¿La factura tiene ya una respuesta de la primera glosa en el historial?

    09-09-2026, prueba del auditor (caso 4). El texto de ratificación —fijo,
    del área— arranca diciendo «SE MANTIENE LA RESPUESTA DADA EN TRÁMITE DE
    LA GLOSA INICIAL». Salió tal cual sobre una factura que en el historial
    no tenía ninguna respuesta previa: el escrito afirmaba mantener algo que
    no existe. A la entidad le basta pedir esa primera respuesta para tumbar
    la ratificación entera.

    Devuelve:
      · ``True``  — hay al menos una respuesta previa (no ratificación) con
        dictamen guardado para esa factura,
      · ``False`` — la factura está en el historial y ninguna de sus filas
        anteriores tiene dictamen,
      · ``None``  — no se puede saber (sin número de factura, sin base, o la
        factura no aparece del todo en el historial).

    El ``None`` es deliberado y vale lo mismo que en el aviso de soportes:
    **«no se sabe» no es «no existe»**. Una factura respondida antes de que
    el motor existiera, o respondida en otro sistema, no aparece acá — y
    acusar de inventar por eso sería el error contrario.
    """
    if not numero_factura or not str(numero_factura).strip():
        return None
    factura = str(numero_factura).strip()
    try:
        from app.database import SessionLocal
        from app.models.db import GlosaRecord

        db = SessionLocal()
        try:
            filas = (
                db.query(GlosaRecord.etapa, GlosaRecord.dictamen)
                .filter(GlosaRecord.factura == factura)
                .all()
            )
            if not filas:
                return None  # la factura no está en el historial: no se sabe
            for etapa, dictamen in filas:
                # La ratificación que se está respondiendo AHORA no cuenta
                # como «la respuesta que se mantiene»: sería circular.
                if "RATIF" in str(etapa or "").upper():
                    continue
                if (dictamen or "").strip():
                    return True
            return False
        finally:
            db.close()
    except Exception as e:  # noqa: BLE001 — sin base no se acusa a nadie
        logger.debug(f"[RATIFICADA-SIN-RESPUESTA] no se pudo revisar: {e}")
        return None


# ─── Texto fijo: DISPENSARIO MEDICO BUCARAMANGA (DMBUG) — concepto TARIFAS ───
# Pedido por Yesid (abr 2026, hasta nueva orden): toda glosa de
# DISPENSARIO MEDICO con código TA* debe responderse con este texto
# canónico institucional, sin ir al motor IA. Cita el contrato
# 440-DIGSA/DMBUG-2025 con su anexo de 7.141 ítems tarifados y refuta
# el argumento de "agotamiento presupuestal".
TEXTO_DMBUG_TARIFAS = (
    "ESE HUS NO ACEPTA LA GLOSA POR CONCEPTO DE TARIFAS INTERPUESTA POR DMBUG "
    "SOBRE LOS SERVICIOS EN MENCION. ENTRE LAS PARTES SE SUSCRIBIÓ EL "
    "CONTRATO INTERADMINISTRATIVO No. 440-DIGSA/DMBUG-2025 "
    "(PROCESO CD477), CON PLAZO HASTA 30/07/2026, VIGENTE A LA FECHA DE "
    "PRESTACIÓN DE LOS SERVICIOS FACTURADOS, QUE EN SU CLÁUSULA SEGUNDA "
    "– PARÁGRAFO 1 INCORPORA EL ANEXO No. 1 CON 7.141 ÍTEMS TARIFADOS. "
    "LA AFIRMACIÓN DE "
    "INEXISTENCIA DE CONTRATO ES INEXACTA. EL ARGUMENTO DE AGOTAMIENTO "
    "PRESUPUESTAL NO CONSTITUYE CAUSAL CONTRACTUAL NI LEGAL PARA SUSTITUIR "
    "UNILATERALMENTE LAS TARIFAS PACTADAS POR SOAT, EN VIRTUD DE LOS "
    'ARTÍCULOS 1602 Y 1603 DEL CÓDIGO CIVIL ("TODO CONTRATO LEGALMENTE '
    'CELEBRADO ES UNA LEY PARA LOS CONTRATANTES"), 871 DEL CÓDIGO DE '
    "COMERCIO (BUENA FE CONTRACTUAL), 5 Y 27 DE LA LEY 80 DE 1993 (DERECHO A "
    "LA REMUNERACIÓN PACTADA Y ECUACIÓN CONTRACTUAL), DECRETO-LEY 1795 DE "
    "2000 (RÉGIMEN DEL SUBSISTEMA DE SALUD DE LAS FF.MM.), ACUERDO 002 DE "
    "2001 DEL CSSMP, DECRETO 4747 DE 2007 Y RESOLUCIÓN 2284 DE 2023 (MANUAL "
    "ÚNICO DE DEVOLUCIONES, GLOSAS Y RESPUESTAS). EL EVENTUAL AGOTAMIENTO "
    "PRESUPUESTAL ES "
    "RESPONSABILIDAD DEL DMBUG (ART. 71 DEL DECRETO 111/1996) Y NO PUEDE "
    "TRASLADARSE AL PRESTADOR. ASIMISMO, EL DECRETO 2423 DE 1996 OPERA EN "
    "AUSENCIA DE PACTO; HABIENDO CONTRATO VIGENTE A LA FECHA DE LA "
    "PRESTACIÓN, NO PROCEDE COMO CRITERIO SUSTITUTIVO. SE SOLICITA EL LEVANTAMIENTO ÍNTEGRO DE LA GLOSA Y EL "
    "RECONOCIMIENTO DEL VALOR PACTADO EN EL ANEXO No. 1 DEL CONTRATO "
    "440-DIGSA/DMBUG-2025."
)


def _cups_desde_dgh(numero_factura: str | None) -> tuple[str, str]:
    """El CUPS real de la factura, leído de lo que DGH ya cargó.

    26-08-2026, de las propuestas al motor. El archivo de recepción no trae
    columna de CUPS: por eso el motor se lo inventaba, y por eso ahora —bien—
    no escribe ninguno. Pero así la respuesta pierde el argumento del código:
    no puede nombrar el servicio que defiende ni cruzarlo contra el catálogo
    del contrato.

    La tabla de conceptos SÍ tiene el CUPS y su descripción cuando la glosa
    entró alguna vez por el importador de DGH. Si la factura está ahí, se toma
    de ahí. Esto NO inventa nada: es el código que el propio DGH registró para
    esa factura.

    Devuelve (codigo, descripcion) o ("", "").
    """
    if not numero_factura:
        return "", ""
    try:
        from app.database import SessionLocal
        from app.models.db import ConceptoRecord

        db = SessionLocal()
        try:
            fila = (
                db.query(ConceptoRecord)
                .filter(ConceptoRecord.factura == str(numero_factura).strip())
                .filter(ConceptoRecord.cups_codigo.isnot(None))
                .filter(ConceptoRecord.cups_codigo != "")
                .order_by(ConceptoRecord.valor_objetado.desc())
                .first()
            )
            if not fila:
                return "", ""
            codigo = str(fila.cups_codigo or "").strip()
            descripcion = str(fila.cups_descripcion or "").strip()
            # 27-08-2026 — QUE DGH LO TENGA NO LO VUELVE UN CUPS.
            # Defecto propio, del 26-08. Esta función se conectó ayer para que
            # el dictamen volviera a nombrar el servicio con su código, y
            # devolvía tal cual lo que estuviera en la columna. Pero en DGH
            # caben códigos que NO son CUPS: ya había precedente el 21-08
            # («CUPS FMQ0952» no es un CUPS). En el dictamen GL-134 salió así
            # el 380125, que no existe en el catálogo — y la entidad cruza los
            # CUPS contra su sistema: uno que no encuentra le tumba la defensa
            # entera, por buena que esté.
            # Se prefiere quedarse sin código a poner uno que no lo es.
            if codigo and not _cups_esta_en_catalogo(codigo):
                logger.warning(
                    f"[CUPS-DGH] factura {numero_factura}: DGH tiene «{codigo}» pero no "
                    "figura en el catálogo CUPS — no se usa como CUPS en el dictamen."
                )
                return "", descripcion
            return codigo, descripcion
        finally:
            db.close()
    except Exception as e:  # noqa: BLE001 — sin base no se inventa un código
        logger.debug(f"[CUPS-DGH] no se pudo consultar: {e}")
        return "", ""


# ── 27-08-2026: la glosa de soportes se contesta con el folio ─────────────
#
# Pedido textual del auditor, mirando un dictamen real (GL-134, SO0102):
# «están reclamando un soporte y la IA no responde que realmente, según el
#  folio tal de la hoja tal del archivo tal, ahí se encuentra ese
#  procedimiento, que lo hizo el Dr. X el día X a X paciente».
#
# Tiene razón, y es la diferencia entre un documento que argumenta y uno que
# prueba. Lo que salió en su lugar fue una declaración categórica —«LA
# FACTURACIÓN INCORPORA: (I)... (IX)...»— sin un solo folio detrás. La entidad
# no discute lo que está probado, pero tumba de entrada lo que se afirma sin
# respaldo: le basta pedir el folio.
#
# La regla 8.septdecies del prompt ya lo ordena. Esta red comprueba que llegó,
# que es la lección que dejó agosto: escribir la regla nunca fue el trabajo.

# Las fórmulas que afirman el envío de soportes sin probarlo.
_PAT_AFIRMA_SOPORTES_EN_BLOQUE = re.compile(
    r"(?:RADICAD[AO]\s+ACOMPA[ÑN]AD[AO]\s+DE\s+LA\s+TOTALIDAD"
    r"|LA\s+FACTURACI[ÓO]N\s+INCORPORA"
    r"|SE\s+APORT[ÓO]\s+LA\s+TOTALIDAD\s+DE\s+LOS\s+SOPORTES"
    r"|CON\s+LA\s+TOTALIDAD\s+DE\s+LOS\s+SOPORTES\s+M[ÍI]NIMOS)",
    re.IGNORECASE,
)

# Lo que sí es una prueba: un folio, una página o una fecha con el documento.
_PAT_CITA_UN_FOLIO = re.compile(
    r"(?:\bFOLIOS?\s*(?:N[°ºo\.]{0,2}\s*)?\d"
    r"|\bP[ÁA]GINAS?\s*(?:N[°ºo\.]{0,2}\s*)?\d"
    r"|\bHOJA\s*(?:N[°ºo\.]{0,2}\s*)?\d)",
    re.IGNORECASE,
)


def _glosa_es_de_soportes(codigo: str, texto_glosa: str) -> bool:
    """¿La entidad está echando de menos un documento?"""
    if (codigo or "").strip().upper().startswith("SO"):
        return True
    t = (texto_glosa or "").upper()
    return bool(
        re.search(
            r"FALTA\s+DE\s+SOPORTE|SIN\s+SOPORTE|NO\s+EXISTENTE\s+EN\s+LO\s+RADICADO"
            r"|SOPORTE\s+NO\s+APORTAD|AUSENCIA\s+DE\s+SOPORTE",
            t,
        )
    )


# 15-09-2026. Lo que hay que hacer cuando el motor no pudo mirar el servidor.
# El servidor de radicación del HUS tiene 822.164 archivos indexados, y el motor
# sólo los mira si alguien escribió el número de factura. Ese campo vive en un
# acordeón «Facturación (opcional)» cerrado: el gestor no lo ve y el dictamen
# sale afirmando lo que nadie abrió. Cuando falta el número, el aviso tiene que
# decir eso —no «busque el folio a mano»—, porque escribirlo resuelve el caso.
_COMO_VER_LOS_SOPORTES = (
    " Ojo con esto primero: este análisis se hizo SIN número de factura, y sin él "
    "el motor no puede mirar el servidor de radicación. Escriba el N° de factura "
    "en el formulario y vuelva a analizar: el dictamen va a poder nombrar los "
    "soportes que de verdad están, con su nombre de archivo, y esta advertencia "
    "desaparece sola."
)


def _avisar_si_afirma_soportes_sin_probarlos(
    dictamen: str,
    codigo: str,
    texto_glosa: str,
    evidencia: str,
    sin_numero_de_factura: bool = False,
) -> str:
    """Avisa cuando la respuesta a una glosa de soportes no señala el folio.

    Dos casos distintos, y el aviso los distingue porque lo que hay que hacer
    es distinto:

      · HAY evidencia forense a la vista y el dictamen no la usó → el folio
        estaba ahí y no se citó. Es el caso que más duele.
      · NO hay evidencia y el dictamen igual afirma que se envió todo → eso
        es afirmar lo que no se probó.
    """
    if not dictamen or not _glosa_es_de_soportes(codigo, texto_glosa):
        return dictamen
    if _PAT_CITA_UN_FOLIO.search(dictamen):
        return dictamen  # ya señala dónde está: nada que avisar

    hay_evidencia = bool(evidencia) and "EVIDENCIA FORENSE" in (evidencia or "").upper()
    afirma_en_bloque = bool(_PAT_AFIRMA_SOPORTES_EN_BLOQUE.search(dictamen))

    if hay_evidencia:
        logger.warning(
            f"[SOPORTE-SIN-FOLIO] {codigo}: había evidencia forense del expediente y el "
            "dictamen no citó ni un folio."
        )
        return dictamen.rstrip() + (
            "\n\n⚠ ESTA RESPUESTA NO SEÑALA DÓNDE ESTÁ EL SOPORTE. La entidad echa de "
            "menos un documento y el motor SÍ leyó el expediente, pero el escrito no dice "
            "en qué documento, en qué folio o de qué fecha está lo que ella busca, ni qué "
            "profesional lo firmó. Use el Auditor Forense de esta misma pantalla para "
            "ubicarlo y agréguelo: la entidad no discute lo que está probado."
            + (_COMO_VER_LOS_SOPORTES if sin_numero_de_factura else "")
        )

    if afirma_en_bloque:
        logger.warning(
            f"[SOPORTE-SIN-FOLIO] {codigo}: el dictamen afirma que se enviaron todos los "
            "soportes sin señalar ninguno."
        )
        return dictamen.rstrip() + (
            "\n\n⚠ AFIRMA SIN PROBAR. El escrito dice que la factura se radicó con todos "
            "los soportes, pero no señala ni uno: ni documento, ni folio, ni fecha. A la "
            "entidad le basta pedir el folio para ratificar la glosa. Ubique el documento "
            "con el Auditor Forense y nómbrelo, o cambie la afirmación por lo que sí se "
            "puede probar y exíjale a la entidad que precise qué folio echa de menos."
            + (_COMO_VER_LOS_SOPORTES if sin_numero_de_factura else "")
        )
    return dictamen


def _item_del_anexo_dmbug(cups: str | None) -> str:
    """Devuelve la frase que nombra el ítem del Anexo 1, si se puede probar.

    26-08-2026, decisión del área. La tercera auditoría señaló que el texto
    canónico del Dispensario afirmaba que el servicio facturado «se encuentra»
    entre los 7.141 ítems del Anexo 1 — sin decir cuál y sin verificarlo caso
    por caso. Puede ser cierta en general y falsa en un caso puntual, y nadie
    se entera hasta que la entidad lo revisa.

    Yesid pidió que se cambiara y que «trae los servicios». Así queda: la
    afirmación en bloque sale del texto fijo, y en su lugar el motor BUSCA el
    código en el catálogo del contrato que el coordinador cargó. Si lo
    encuentra, lo nombra con su descripción y su valor pactado — que es una
    prueba, no una generalización. Si no lo encuentra, no se afirma nada.
    """
    if not cups:
        return ""
    try:
        from app.database import SessionLocal
        from app.services.tarifa_lookup_service import _buscar

        db = SessionLocal()
        try:
            fila = _buscar(db, "DISPENSARIO MEDICO", str(cups))
            if not fila:
                return ""
            desc = str(getattr(fila, "descripcion", "") or "").strip()
            codigo = str(
                getattr(fila, "codigo_cups", "") or getattr(fila, "codigo_ips", "") or cups
            ).strip()
            valor = getattr(fila, "valor", None) or getattr(fila, "valor_pactado", None)
            frase = f" EL SERVICIO OBJETADO CORRESPONDE AL ÍTEM {codigo}"
            if desc:
                frase += f" ({desc.upper()})"
            frase += " DEL ANEXO No. 1"
            if valor:
                frase += f", TARIFADO EN ${int(float(valor)):,}".replace(",", ".")
            return frase + "."
        finally:
            db.close()
    except Exception:  # sin base o sin catálogo no se afirma nada
        return ""


def _la_malla_conoce_contrato(pagador: str, fecha_hecho) -> bool:
    """¿La malla contractual tiene un contrato de este pagador para esa fecha?

    Con fecha, exige que el contrato cubriera el servicio. Sin fecha basta con
    que el pagador tenga contrato: negarlo sería peor que no decir nada.
    """
    try:
        from app.services import malla_contractual as _malla

        if fecha_hecho is None:
            # Sin fecha del servicio no se puede saber si el contrato lo
            # cubría: un contrato de 2017 no prueba nada de una atención de
            # 2026. Se deja decidir a la tabla de contratos, como siempre, y la
            # premisa de más abajo se encarga de no negar lo que sí existe.
            return False
        return _malla.vigente(pagador, fecha_hecho) is not None
    except Exception:  # la malla nunca puede tumbar un dictamen
        return False


def _dmbug_cubierto_por_el_contrato(fecha_hecho) -> bool:
    """¿El servicio se prestó dentro del plazo del contrato 440-DIGSA/DMBUG-2025?

    Caso real 25-08-2026. El texto canónico de arriba salió 14 veces en el
    lote del día afirmando que el contrato «SE ENCUENTRA SUSCRITO Y VIGENTE»
    y, en la misma frase, que su plazo iba «HASTA 30/07/2026» — una fecha ya
    pasada. La entidad lee las dos mitades y la respuesta se cae sola.

    El plazo se lee de la malla contractual (fuente única), no de un dato
    escrito a mano acá. Si el servicio quedó FUERA del plazo, este texto no
    sirve: su argumento central sería falso y la glosa debe ir por el camino
    normal, que sí lee el caso y pasa por control de calidad.

    Sin fecha del servicio se deja pasar el texto: una glosa siempre es de un
    servicio pasado y el contrato rigió casi todo el período: bloquear por no
    saber la fecha le quitaría al hospital su mejor defensa.
    """
    if fecha_hecho is None:
        return True
    try:
        from app.services import malla_contractual as _malla

        return _malla.vigente("DISPENSARIO MEDICO", fecha_hecho) is not None
    except Exception:  # la malla nunca puede tumbar un dictamen
        return True


def _es_dispensario_medico(eps: str) -> bool:
    """Detecta si la EPS es Dispensario Médico Bucaramanga (DMBUG).
    Acepta variantes:
      DISPENSARIO MEDICO, DISPENSARIO MEDICO BUCARAMANGA, DISPENSARIO
      MEDICO BUCARAMANG (truncado del DGH), DMBUG, U220311 - DIRECCION
      DE SANIDAD EJERCITO - DISPENSARIO MEDICO BUCARAMANG, etc.
    """
    if not eps:
        return False
    e = eps.upper().strip()
    return "DISPENSARIO MEDICO" in e or "DMBUG" in e or "DIGSA" in e or "U220311" in e


# Señales del TEMA que el texto canónico del Dispensario realmente refuta:
# agotamiento presupuestal, inexistencia de contrato y sustitución de la
# tarifa pactada por SOAT.
_SENALES_TEMA_DMBUG = (
    "AGOTAMIENTO PRESUPUESTAL",
    "PRESUPUESTO AGOTADO",
    "AGOTO EL PRESUPUESTO",
    "AGOTÓ EL PRESUPUESTO",
    "SIN DISPONIBILIDAD PRESUPUESTAL",
    "DISPONIBILIDAD PRESUPUESTAL",
    "NO EXISTE CONTRATO",
    "INEXISTENCIA DE CONTRATO",
    "NO HAY CONTRATO",
    "SIN CONTRATO",
    "NO SE ENCUENTRA CONTRATO",
    "CONTRATO NO VIGENTE",
    "TARIFA SOAT",
    "TARIFAS SOAT",
    "MANUAL SOAT",
    "SE LIQUIDA POR SOAT",
    "SE PAGA POR SOAT",
    "DECRETO 2423",
)


def _glosa_es_del_tema_dmbug(texto: str) -> bool:
    """¿La glosa habla de lo que el texto canónico del Dispensario refuta?

    Hasta el 05-08-2026 el texto fijo respondía TODA glosa TA del
    Dispensario, sin leer el motivo. Una glosa de habitación cobrada como
    suite, insumos no pactados, oxígeno liquidado por hora y días sin
    autorización recibió un texto sobre agotamiento presupuestal e
    inexistencia de contrato: no le erró, ni la leyó. Y ese camino se
    salta el control de calidad —el Quality Gate vive en la rama de IA—,
    así que nadie detectó la incoherencia.

    Decisión de Yesid ese día: el texto canónico sigue, pero solo cuando
    el tema calce. Las demás glosas TA del Dispensario van al motor con
    su control de calidad.
    """
    if not texto:
        return False
    # Se comparan sin tildes: la EPS escribe «AGOTÓ» o «AGOTO» según quién
    # redacte, y una señal que falla por una tilde falla en silencio.
    import unicodedata as _ud

    def _plegar(s: str) -> str:
        n = _ud.normalize("NFKD", str(s or ""))
        return "".join(c for c in n if not _ud.combining(c)).upper()

    t = _plegar(texto)
    return any(_plegar(s) in t for s in _SENALES_TEMA_DMBUG)


# ── ¿La EPS está discutiendo PERTINENCIA, no tarifa? (OT-003) ──
# Glosa de prueba TA0601 de PPL: "TAC DE ABDOMEN NO PERTINENTE PARA EL
# DIAGNÓSTICO REGISTRADO". El código empieza por TA, así que el motor
# entregó el texto fijo de tarifas —SOAT, UVB, valores pactados— a una
# pregunta que era clínica. Respondió otra cosa, y una glosa que no se
# contesta se ratifica.
#
# La causal tampoco calza con el hecho: TA0601 del catálogo es
# "dispositivos médicos: diferencias con valores pactados". Eso es
# aplicación indebida de causal, y es un argumento a favor del hospital —
# pero solo si el dictamen lo dice, y para decirlo hay que pasar por el
# motor con su control de calidad, no por el texto fijo.
_SENALES_PERTINENCIA = (
    "NO PERTINENTE",
    "NO ES PERTINENTE",
    "FALTA DE PERTINENCIA",
    "SIN PERTINENCIA",
    "PERTINENCIA MEDICA",
    "PERTINENCIA CLINICA",
    "NO PERTINENCIA",
    "SIN JUSTIFICACION CLINICA",
    "SIN JUSTIFICACION MEDICA",
    "NO SE JUSTIFICA CLINICAMENTE",
    "NO JUSTIFICA CLINICAMENTE",
    "SIN INDICACION MEDICA",
    "SIN INDICACION CLINICA",
    "NO CORRESPONDE AL DIAGNOSTICO",
    "NO GUARDA RELACION CON EL DIAGNOSTICO",
    "NO SE RELACIONA CON EL DIAGNOSTICO",
    "NO ERA NECESARIO",
    "NO ERAN NECESARIOS",
    "SIN NECESIDAD MEDICA",
    "NO REQUERIA",
)


def _glosa_es_de_pertinencia(texto: str) -> bool:
    """¿El motivo escrito es clínico aunque el código sea de tarifas?"""
    if not texto:
        return False
    import unicodedata as _ud

    def _plegar(s: str) -> str:
        n = _ud.normalize("NFKD", str(s or ""))
        return "".join(c for c in n if not _ud.combining(c)).upper()

    t = _plegar(texto)
    return any(_plegar(s) in t for s in _SENALES_PERTINENCIA)


# ── Dos objeciones que no pueden ser ciertas a la vez (OT-004) ──
# Glosa de prueba de SALUD MIA: FA0302 "servicio no prestado" y TA0801
# "tarifa superior a la pactada" sobre el MISMO ítem. Si el servicio no se
# prestó no hay tarifa que discutir; si la tarifa está mal, el servicio se
# prestó. La EPS se contradice, y esa contradicción sola tumba las dos
# objeciones — pero el motor refutó cada una por separado y nunca lo dijo.
_SENALES_NO_PRESTADO = (
    "NO PRESTADO",
    "NO PRESTADA",
    "NO SE PRESTO",
    "SERVICIO NO REALIZADO",
    "PROCEDIMIENTO NO REALIZADO",
    "NO SE REALIZO",
    "NO EJECUTADO",
    "NO SE EJECUTO",
    "NO SUMINISTRADO",
    "NO SE SUMINISTRO",
    "SERVICIO INEXISTENTE",
    "COBRO DE SERVICIO NO",
)
_SENALES_TARIFA_MAYOR = (
    "TARIFA SUPERIOR",
    "TARIFA MAYOR",
    "VALOR SUPERIOR AL PACTADO",
    "VALOR MAYOR AL PACTADO",
    "MAYOR VALOR COBRADO",
    "SOBRECOSTO",
    "DIFERENCIA TARIFARIA",
    "POR ENCIMA DE LA TARIFA",
    "SUPERIOR A LA PACTADA",
)


def _contradiccion_no_prestado_vs_tarifa(texto: str) -> bool:
    """¿La glosa dice a la vez que no se prestó y que se cobró de más?"""
    if not texto:
        return False
    import unicodedata as _ud

    def _plegar(s: str) -> str:
        n = _ud.normalize("NFKD", str(s or ""))
        return "".join(c for c in n if not _ud.combining(c)).upper()

    t = _plegar(texto)
    hay_no_prestado = any(_plegar(s) in t for s in _SENALES_NO_PRESTADO)
    hay_tarifa = any(_plegar(s) in t for s in _SENALES_TARIFA_MAYOR)
    return hay_no_prestado and hay_tarifa


# ── Hechos clínicos afirmados sin un solo soporte adjunto (OT-005) ──
# Prueba real del 05-08-2026, glosa AU0401 de COMPENSAR, SIN PDF adjunto:
#
#   "EL HISTORIAL MÉDICO DETALLA SÍNTOMAS DE DOLOR ABDOMINAL AGUDO QUE
#    REQUIEREN IMÁGENES DE ALTA RESOLUCIÓN. EL INFORME DE RADIOLOGÍA
#    INDICA LA NECESIDAD DE CONTRASTE PARA DESCARTAR PATOLOGÍAS GRAVES."
#
# Nadie subió una historia clínica ni un informe de radiología. El motor
# escribió lo que suele decir un caso así. Si la EPS pide ese informe, el
# hospital queda afirmando algo que no puede probar — y eso pesa mucho más
# que la glosa que se estaba discutiendo.
#
# La regla no aplica cuando SÍ hay soportes: ahí el motor los leyó.
_PAT_AFIRMACION_CLINICA = re.compile(
    r"(?:HISTORIA\s+CL[ÍI]NICA|HISTORIAL\s+M[ÉE]DICO|EPICRISIS|"
    r"INFORME\s+DE\s+(?:RADIOLOG[ÍI]A|PATOLOG[ÍI]A|IMAGENOLOG[ÍI]A)|"
    r"REPORTE\s+DE\s+(?:LABORATORIO|PATOLOG[ÍI]A|IM[ÁA]GENES)|"
    r"NOTA\s+(?:OPERATORIA|DE\s+ENFERMER[ÍI]A)|DESCRIPCI[ÓO]N\s+QUIR[ÚU]RGICA)"
    r"[^.<]{0,90}?"
    r"\b(?:DETALLA|DETALLAN|DESCRIBE|DESCRIBEN|REGISTRA|REGISTRAN|CONSIGNA|"
    r"CONSIGNAN|REPORTA|REPORTAN|INDICA|INDICAN|EVIDENCIA|EVIDENCIAN|"
    r"DEMUESTRA|DEMUESTRAN)\b",
    re.IGNORECASE,
)


# 31-08-2026 — EL GUARDIÁN ERA TODO O NADA, Y ASÍ SE COLABA LO PEOR.
#
# Hasta hoy este control solo miraba si había CERO soportes. Bastaba adjuntar
# un kardex para que el dictamen pudiera afirmar, sin que nadie lo detuviera,
# que leyó una epicrisis, unos RIPS o un informe de radiología que nunca se
# subieron.
#
# Salió en la prueba ST-04: se adjuntaron kardex y factura, y el dictamen
# escribió «LA HISTORIA CLÍNICA INTEGRAL, EL KARDEX Y LOS RIPS RADICADOS SE
# ENCUENTRAN ADJUNTOS» y «EL HISTORIAL CLÍNICO CONFIRMA DICHA SUSPENSIÓN».
# Solo el kardex era cierto. Le basta a la entidad pedir la historia clínica
# para tumbar el escrito entero.
#
# Ahora se compara POR TIPO DE DOCUMENTO: si el dictamen afirma contenido de
# una historia clínica, tiene que haber una historia clínica entre lo que el
# motor de verdad leyó. Cada familia trae las palabras con que ese documento
# se anuncia a sí mismo en su primera página.
_FAMILIAS_DOCUMENTALES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "historia clínica",
        r"HISTORIA\s+CL[ÍI]NICA|HISTORIAL\s+M[ÉE]DICO",
        (
            "HISTORIA CLINICA",
            "HISTORIA CLÍNICA",
            "HISTORIAL MEDICO",
            "HISTORIAL MÉDICO",
            "ANAMNESIS",
            "MOTIVO DE CONSULTA",
            "EXAMEN FISICO",
            "EXAMEN FÍSICO",
        ),
    ),
    (
        "epicrisis",
        r"EPICRISIS|RESUMEN\s+DE\s+EGRESO",
        ("EPICRISIS", "RESUMEN DE EGRESO", "RESUMEN DE ATENCION", "RESUMEN DE ATENCIÓN"),
    ),
    (
        "informe de imágenes",
        r"INFORME\s+DE\s+(?:RADIOLOG[ÍI]A|IMAGENOLOG[ÍI]A)|REPORTE\s+DE\s+IM[ÁA]GENES",
        ("RADIOLOG", "IMAGENOLOG", "TOMOGRAF", "ECOGRAF", "RESONANCIA", "RADIOGRAF"),
    ),
    (
        "laboratorio",
        r"REPORTE\s+DE\s+LABORATORIO|RESULTADO\s+DE\s+LABORATORIO",
        ("LABORATORIO", "HEMOGRAMA", "UROANALISIS", "UROANÁLISIS", "CULTIVO"),
    ),
    (
        "patología",
        r"(?:INFORME|REPORTE)\s+DE\s+PATOLOG[ÍI]A",
        ("PATOLOG", "BIOPSIA", "ESTUDIO HISTOPATOL"),
    ),
    (
        "nota operatoria",
        r"NOTA\s+OPERATORIA|DESCRIPCI[ÓO]N\s+QUIR[ÚU]RGICA",
        (
            "NOTA OPERATORIA",
            "DESCRIPCION QUIRURGICA",
            "DESCRIPCIÓN QUIRÚRGICA",
            "HALLAZGOS INTRAOPERATORIOS",
            "PROCEDIMIENTO REALIZADO",
        ),
    ),
    (
        "nota de enfermería",
        r"NOTA\s+DE\s+ENFERMER[ÍI]A|KARDEX",
        (
            "NOTA DE ENFERMERIA",
            "NOTA DE ENFERMERÍA",
            "KARDEX",
            "ADMINISTRACION DE MEDICAMENTOS",
            "ADMINISTRACIÓN DE MEDICAMENTOS",
        ),
    ),
    (
        "RIPS",
        r"\bRIPS\b",
        ("RIPS", "NUMFACTURA", "CODPROCEDIMIENTO", "CODDIAGNOSTICO"),
    ),
    (
        "orden médica",
        r"ORDEN\s+M[ÉE]DICA|F[ÓO]RMULA\s+M[ÉE]DICA",
        ("ORDEN MEDICA", "ORDEN MÉDICA", "FORMULA MEDICA", "FÓRMULA MÉDICA", "PRESCRIPCION"),
    ),
    # 02-09-2026 (caso CO4601, accidente de tránsito). El dictamen afirmó que
    # el SOAT «se agotó» sin que existiera el certificado de la aseguradora
    # entre los soportes. Ese certificado es un documento con nombre propio:
    # si el escrito dice lo que contiene y no llegó, es invento.
    (
        "certificado de agotamiento del SOAT",
        r"CERTIFICA(?:DO|CI[ÓO]N)\s+DE\s+AGOTAMIENTO|AGOTAMIENTO\s+DE\s+(?:LA\s+)?(?:COBERTURA|P[ÓO]LIZA|TOPE)"
        r"|CERTIFICA(?:DO|CI[ÓO]N)\s+DE\s+LA\s+ASEGURADORA",
        (
            "CERTIFICADO DE AGOTAMIENTO",
            "CERTIFICACION DE AGOTAMIENTO",
            "CERTIFICACIÓN DE AGOTAMIENTO",
            "AGOTAMIENTO DE COBERTURA",
            "AGOTAMIENTO DE LA COBERTURA",
            "TOPE AGOTADO",
            "COBERTURA AGOTADA",
            "PAGOS EFECTUADOS POR LA ASEGURADORA",
        ),
    ),
)

_VERBOS_DE_LECTURA = (
    r"\b(?:DETALLA|DETALLAN|DESCRIBE|DESCRIBEN|REGISTRA|REGISTRAN|CONSIGNA|"
    r"CONSIGNAN|REPORTA|REPORTAN|INDICA|INDICAN|EVIDENCIA|EVIDENCIAN|"
    r"DEMUESTRA|DEMUESTRAN|CONFIRMA|CONFIRMAN|ACREDITA|ACREDITAN|"
    r"CONSTA|CONSTAN|SE[ÑN]ALA|SE[ÑN]ALAN|CERTIFICA|CERTIFICAN|ESTABLECE|ESTABLECEN|"
    r"EXPEDID[OA]\s+POR|"
    r"SE\s+ENCUENTRAN?\s+ADJUNT[OA]S?|OBRA\s+EN\s+EL\s+EXPEDIENTE)\b"
)

# 02-09-2026 (caso 6). El modelo también «lee» un documento PONIÉNDOLO ANTES:
# «SEGÚN EL CERTIFICADO…», «COMO CONSTA EN LA HISTORIA CLÍNICA…», «CONFORME
# A LA EPICRISIS…». Es la misma afirmación con las palabras al revés, y la
# red no la veía. Vale para todas las familias, no solo para el certificado.
_INTRODUCE_LECTURA = (
    r"\b(?:SEG[ÚU]N|COMO\s+CONSTA\s+EN|CONFORME\s+A|DE\s+ACUERDO\s+CON|"
    r"TAL\s+COMO\s+(?:LO\s+)?(?:REGISTRA|SE[ÑN]ALA|INDICA))\s+(?:EL|LA|LOS|LAS)?\s*"
)


# 30-09-2026 (batería de prueba, B10 y B11) — LA DEFINICIÓN NO ES UNA LECTURA.
# «LA HISTORIA CLÍNICA ES UN DOCUMENTO PRIVADO, OBLIGATORIO Y SOMETIDO A
# RESERVA, EN EL CUAL SE REGISTRAN…» es el art. 1 de la Res. 1995 de 1999:
# dice qué es ese documento, no qué dice el de este paciente. Su «SE
# REGISTRAN» dejaba el escrito en NO LISTO. Se quita solo esa proposición
# del texto de la norma, palabra por palabra: la primera versión cortaba
# hasta el punto y se llevaba la afirmación que viniera detrás en la misma
# oración («…QUE ES UN DOCUMENTO PRIVADO…, REGISTRA QUE EL HEMOGRAMA FUE
# ORDENADO…»), y el escrito quedaba radicable (revisión del 30-09).
_RE_DEFINICION_LEGAL_DEL_DOCUMENTO = re.compile(
    r"\bEN\s+EL\s+CUAL\s+SE\s+REGISTRAN\s+CRONOL[ÓO]GICAMENTE\s+LAS\s+CONDICIONES\s+DE\s+"
    r"SALUD\s+DEL\s+PACIENTE(?:\s*,\s*LOS\s+ACTOS\s+M[ÉE]DICOS\s+Y\s+LOS\s+DEM[ÁA]S\s+"
    r"PROCEDIMIENTOS\s+EJECUTADOS(?:\s+POR\s+EL\s+EQUIPO\s+DE\s+SALUD\s+QUE\s+INTERVIENE\s+"
    r"EN\s+SU\s+ATENCI[ÓO]N)?)?",
    re.IGNORECASE,
)


def _sin_la_definicion_legal_del_documento(texto: str) -> str:
    return _RE_DEFINICION_LEGAL_DEL_DOCUMENTO.sub(" ", texto or "")


def _familias_afirmadas_sin_respaldo(dictamen: str, texto_soportes: str) -> list[str]:
    """Documentos cuyo CONTENIDO afirma el dictamen sin que estén adjuntos.

    Devuelve los nombres de las familias afirmadas y no respaldadas. Lista
    vacía = todo lo que el dictamen dice haber leído está entre lo aportado.

    No se juzga si el hecho clínico es cierto: se juzga si el documento del
    que se dice sacarlo llegó al motor. Es la diferencia entre «la historia
    clínica es prueba» —afirmación jurídica, legítima sin documento— y «la
    historia clínica registra dolor abdominal», que exige haberla leído.
    """
    if not dictamen:
        return []
    dictamen = _sin_la_definicion_legal_del_documento(dictamen)
    soportes_up = (texto_soportes or "").upper()
    faltan: list[str] = []
    for nombre, patron_doc, huellas in _FAMILIAS_DOCUMENTALES:
        afirma = re.search(
            rf"(?:{patron_doc})[^.<]{{0,90}}?{_VERBOS_DE_LECTURA}"
            rf"|{_INTRODUCE_LECTURA}(?:{patron_doc})",
            dictamen,
            re.IGNORECASE,
        )
        if not afirma:
            continue
        if not any(h in soportes_up for h in huellas):
            faltan.append(nombre)
    return faltan


def _afirma_hechos_clinicos_sin_soporte(dictamen: str, tiene_soportes: bool) -> bool:
    """¿El dictamen dice qué contiene un documento que nadie adjuntó?

    Se conserva para el caso de CERO soportes, que es el más grave y el que
    ya tenía su aviso. La revisión por tipo de documento la hace
    `_familias_afirmadas_sin_respaldo`, que también cubre el caso de soportes
    incompletos.
    """
    if tiene_soportes or not dictamen:
        return False
    return bool(_PAT_AFIRMACION_CLINICA.search(_sin_la_definicion_legal_del_documento(dictamen)))


# ── La segunda objeción que nadie contestó (PRUEBA 2 DE ESTRÉS, 31-08-2026) ──
# Glosa CL4506, factura HUS0000601892, NUEVA EPS. El texto objetaba DOS cosas:
#
#   (1) la pertinencia del doble sistema de fijación, y
#   (2) «ADICIONALMENTE EL VALOR UNITARIO DEL CLAVO SUPERA EL TOPE CONTRACTUAL».
#
# El dictamen contestó la primera con tres páginas de autonomía médica y de la
# segunda no dijo una sola palabra. Lo que no se contesta se ratifica: esa
# parte de los $7.310.000 se pierde sin haberla discutido.
#
# La causa es de diseño: el motor arma el prompt con UN módulo, elegido por el
# código de la glosa (CL → pertinencia), y el módulo describe una sola línea
# de defensa. El código dice cuál es el motivo principal, no el único.
#
# Esta red NO escribe el argumento que falta — inventarlo sería peor. Detecta
# que la objeción quedó sin tocar y se lo dice al gestor por su nombre, para
# que lo complete antes de radicar.
def _objeciones_sin_contestar(texto_glosa: str, dictamen: str) -> list[str]:
    """Objeciones que la glosa plantea y el dictamen no menciona.

    La tabla vive en `glosa_ia_prompts` porque el prompt la usa ANTES de
    redactar —para exigir el párrafo— y esta red la usa DESPUÉS, para avisar
    si aun así faltó. Una sola fuente: si mañana se agrega una familia, las
    dos puntas la ven.
    """
    if not texto_glosa or not dictamen:
        return []
    from app.services.glosa_ia_prompts import objeciones_no_respondidas

    # 01-09-2026 — LA RED SE ESTABA CALLANDO SOLA. El recuadro «Contrato /
    # Tarifa aplicada» que el propio motor inyecta trae las palabras TARIFA y
    # SOAT; al buscarlas en el dictamen ENTERO, la red daba por contestada una
    # objeción de tarifa que la argumentación nunca tocó. Se pregunta solo por
    # el argumento, que es lo que la entidad lee como defensa.
    return objeciones_no_respondidas(texto_glosa, _solo_texto_argumento(dictamen) or dictamen)


def _nota_operatoria_sin_citar(
    codigo: str, texto_glosa: str, contexto_pdf: str, dictamen: str
) -> bool:
    """True si había nota operatoria y el dictamen no la usó.

    31-08-2026, prueba 2 (CL4506). El auditor lo dijo sin rodeos: escudarse en
    la autonomía médica sin justificar por qué el cirujano usó clavo Y placa
    garantiza que la EPS ratifique. Contra una glosa quirúrgica el argumento
    es lo que dice la nota; la Ley 1751 es el cierre.

    Solo avisa cuando la nota ESTÁ entre lo aportado: reclamar que se cite un
    documento que nadie entregó sería pedir que se invente.
    """
    from app.services.glosa_ia_prompts import exige_nota_operatoria

    if not dictamen or not exige_nota_operatoria(codigo, texto_glosa or "", contexto_pdf or ""):
        return False
    dict_up = dictamen.upper()
    la_nombra = any(
        p in dict_up
        for p in (
            "NOTA OPERATORIA",
            "NOTA QUIRÚRGICA",
            "NOTA QUIRURGICA",
            "DESCRIPCIÓN QUIRÚRGICA",
            "DESCRIPCION QUIRURGICA",
            "PROTOCOLO OPERATORIO",
            "REPORTE OPERATORIO",
        )
    )
    return not la_nombra


# ── Glosaron antes de que existiera la factura (OT-010) ──
# Prueba real del 06-08-2026, glosa FA0201 de NUEVA EPS: "Factura radicada el
# 15/09/2026. Glosa notificada el 03/08/2026". Es imposible objetar una
# factura que todavía no se había radicado. El motor armó la defensa de fondo
# y nunca miró las dos fechas que venían escritas una al lado de la otra.
_PAT_FECHA_RADICACION = re.compile(
    r"(?:FACTURA|RADICAD[AO]|RADICACI[ÓO]N|PRESENTAD[AO])[^.]{0,60}?"
    r"(\d{1,2}[/-]\d{1,2}[/-]\d{4}|\d{4}-\d{1,2}-\d{1,2})",
    re.IGNORECASE,
)
_PAT_FECHA_GLOSA = re.compile(
    r"(?:GLOSA|OBJECI[ÓO]N|NOTIFICAD[AO]|DEVOLUCI[ÓO]N)[^.]{0,60}?"
    r"(\d{1,2}[/-]\d{1,2}[/-]\d{4}|\d{4}-\d{1,2}-\d{1,2})",
    re.IGNORECASE,
)


def _a_fecha(txt: str):
    """dd/mm/aaaa, dd-mm-aaaa o aaaa-mm-dd → date. None si no se puede."""
    from datetime import date

    t = (txt or "").strip()
    try:
        if re.fullmatch(r"\d{4}-\d{1,2}-\d{1,2}", t):
            a, m, d = (int(x) for x in t.split("-"))
        else:
            d, m, a = (int(x) for x in re.split(r"[/-]", t))
        return date(a, m, d)
    except (ValueError, TypeError):
        return None


def _glosa_anterior_a_la_factura(texto_glosa: str):
    """(fecha_radicacion, fecha_glosa) si la objetaron antes de radicarla."""
    if not texto_glosa:
        return None
    mr = _PAT_FECHA_RADICACION.search(texto_glosa)
    mg = _PAT_FECHA_GLOSA.search(texto_glosa)
    if not mr or not mg or mr.group(1) == mg.group(1):
        return None
    f_rad = _a_fecha(mr.group(1))
    f_glo = _a_fecha(mg.group(1))
    if not f_rad or not f_glo or f_glo >= f_rad:
        return None
    return (f_rad, f_glo)


# ── La misma plata objetada dos veces (OT-011) ──
# Prueba real del 06-08-2026: "CO0201 - Servicio no incluido en el plan de
# beneficios, se objeta $600.000. FA0301 - Sobre el mismo ítem se objeta
# nuevamente $600.000 por mayor valor cobrado. Valor total objetado
# $1.200.000." El motor respondió cada código por separado y en los dos
# imprimió $1.200.000 como valor objetado: el doble conteo quedó radicado.
_SENALES_MISMO_ITEM = (
    "SOBRE EL MISMO ITEM",
    "SOBRE EL MISMO SERVICIO",
    "SOBRE EL MISMO PROCEDIMIENTO",
    "SOBRE EL MISMO RENGLON",
    "SE OBJETA NUEVAMENTE",
    "SE GLOSA NUEVAMENTE",
    "NUEVAMENTE SE OBJETA",
    "DOBLE GLOSA",
    "POR SEGUNDA VEZ",
)


# 30-09-2026 (caso 5 de la prueba, FA0801; aprobado por Yesid). La entidad
# señala un cobro doble CONCRETO —el mismo servicio facturado dos veces el
# mismo día o a la misma hora, o con un solo informe— y el escrito salió «sin
# duplicidad» y «defender 100 %» sin nada con qué probarlo. Si el cobro doble
# es cierto, defenderlo es pedir plata que no se debe; si no lo es, lo prueban
# los registros de cada estudio. Eso lo decide el auditor con el DGH o la
# historia clínica a la vista, no el motor.
_RE_COBRO_DOBLE_CONCRETO = re.compile(
    r"\bSE\s+(?:FACTURA|COBRA)(?:N|RON)?\s+(?:DOS|2)\b[^.]{0,160}?"
    r"(?:MISM[OA]\s+(?:D[IÍ]A|HORA|FECHA)|UN\s+SOLO|S[OÓ]LO\s+(?:HAY\s+|EXISTE\s+)?UN)"
    r"|\b(?:FACTURAD|COBRAD)[OA]S?\s+DOS\s+VECES\b",
    re.IGNORECASE,
)
_RE_NIEGA_DUPLICIDAD = re.compile(
    r"\b(?:SIN|NO\s+(?:EXISTE|HAY|SE\s+PRESENTA|SE\s+EVIDENCIA|SE\s+CONFIGURA))\s+"
    r"(?:NINGUNA\s+)?DUPLICIDAD|\bEVENTOS\s+INDEPENDIENTES\b",
    re.IGNORECASE,
)


def _cobro_doble_concreto(texto_glosa: str) -> bool:
    """¿La entidad precisa un cobro doble (el mismo servicio dos veces, el
    mismo día o la misma hora, o con un solo informe)?"""
    return bool(_RE_COBRO_DOBLE_CONCRETO.search(texto_glosa or ""))


def _niega_la_duplicidad(dictamen_html: str) -> bool:
    """¿El escrito del hospital (la argumentación, no los avisos) niega la
    duplicidad?"""
    from app.services.dictamen_secciones import argumentacion_html

    argumento = argumentacion_html(dictamen_html) or _sin_la_voz_del_motor(dictamen_html or "")
    return bool(_RE_NIEGA_DUPLICIDAD.search(re.sub(r"<[^>]+>", " ", argumento)))


def _doble_glosa_sobre_el_mismo_item(texto_glosa: str) -> bool:
    """¿La entidad objeta dos veces el mismo renglón?"""
    if not texto_glosa:
        return False
    import unicodedata as _ud

    n = _ud.normalize("NFKD", str(texto_glosa))
    t = "".join(c for c in n if not _ud.combining(c)).upper()
    if not any(s in t for s in _SENALES_MISMO_ITEM):
        return False
    # Y que de verdad haya más de un código de glosa en juego.
    return len(set(re.findall(r"\b(?:TA|SO|FA|CO|CL|PE|AU|IN|ME|SE|EX|DE)\d{4}\b", t))) >= 2


def limpiar_cierre_extemporanea_indebido(
    texto: str,
    es_ratificacion: bool = False,
    es_extemporanea: bool = False,
    codigo_respuesta: str = "",
) -> str:
    """Quita el cierre canónico de RATIFICADAS/EXTEMPORÁNEAS cuando NO
    aplica (es decir, cuando la respuesta es defensiva normal, no es
    una ratificación ni una extemporánea).

    Directiva institucional ESE HUS (mayo 2026 — Yesid): el cierre
    «...10 DÍAS HÁBILES PARA PRONUNCIARSE... MESA DE CONCILIACIÓN...
    COMUNICACIONES: CARTERA@HUS.GOV.CO...» SOLO debe aparecer en:
      - Respuestas a glosas RATIFICADAS (es_ratificacion=True, RE9601/RE9602)
      - Respuestas a glosas EXTEMPORÁNEAS (es_extemporanea=True, RE9501/RE9502)
    En CUALQUIER otra defensa (RE9901 normal, RE9702, RE9801) se limpia
    porque infla el dictamen sin aportar valor jurídico.

    El sanitizer es idempotente: aplicarlo varias veces no rompe nada.
    """
    if not texto or not isinstance(texto, str):
        return texto

    # ¿La respuesta SÍ debe llevar el cierre?
    cod = (codigo_respuesta or "").upper().strip()
    codigos_cierre_obligatorio = {"RE9501", "RE9502", "RE9601", "RE9602"}
    if es_ratificacion or es_extemporanea or cod in codigos_cierre_obligatorio:
        return texto

    # Para todos los demás códigos (RE9901 normal, RE9702, RE9801),
    # limpiamos. Patrones tolerantes a variaciones de mayúsculas y
    # espacios. Estrategia: hacer match desde el INICIO del cierre
    # ("LA ENTIDAD PAGADORA CUENTA CON 10..." o "DE PERSISTIR..." o
    # "COMUNICACIONES:...") hasta que termine en correo @hus.gov.co.
    import re as _re

    patrones_cierre = [
        # Variante completa: "LA ENTIDAD PAGADORA CUENTA CON 10 DÍAS..."
        # hasta GLOSASYDEVOLUCIONES@HUS.GOV.CO.
        r"\s*LA\s+ENTIDAD\s+PAGADORA\s+CUENTA\s+CON\s+10\s+D[ÍI]AS\s+H[ÁA]BILES[\s\S]*?GLOSASYDEVOLUCIONES@HUS\.GOV\.CO\.",
        # Variante "10 días" sin glosasydevoluciones, hasta CARTERA@HUS
        r"\s*LA\s+ENTIDAD\s+PAGADORA\s+CUENTA\s+CON\s+10\s+D[ÍI]AS\s+H[ÁA]BILES[\s\S]*?CARTERA@HUS\.GOV\.CO\.",
        # Variante sin "PAGADORA": "LA ENTIDAD CUENTA CON 10 DÍAS..."
        # (frecuente en Groq llama-3.3 — directiva mayo 2026)
        r"\s*LA\s+ENTIDAD\s+CUENTA\s+CON\s+10\s+D[ÍI]AS\s+H[ÁA]BILES[\s\S]*?GLOSASYDEVOLUCIONES@HUS\.GOV\.CO\.",
        r"\s*LA\s+ENTIDAD\s+CUENTA\s+CON\s+10\s+D[ÍI]AS\s+H[ÁA]BILES[\s\S]*?CARTT?ERA@HUS\.GOV\.CO\.",
        # Variante "DE PERSISTIR... mesa de conciliación... correos"
        r"\s*DE\s+PERSISTIR\s+LA\s+OBJECI[ÓO]N[\s\S]*?GLOSASYDEVOLUCIONES@HUS\.GOV\.CO\.",
        r"\s*DE\s+PERSISTIR\s+LA\s+OBJECI[ÓO]N[\s\S]*?CARTT?ERA@HUS\.GOV\.CO\.",
        # Variante "EN SUBSIDIO... mesa de conciliación... correos"
        r"\s*EN\s+SUBSIDIO[\s\S]*?GLOSASYDEVOLUCIONES@HUS\.GOV\.CO\.",
        r"\s*EN\s+SUBSIDIO[\s\S]*?CARTT?ERA@HUS\.GOV\.CO\.",
        # Variante "COMUNICACIONES: ..." con ambos correos
        r"\s*COMUNICACIONES:\s*CARTT?ERA@HUS\.GOV\.CO[^.]*?GLOSASYDEVOLUCIONES@HUS\.GOV\.CO\.",
        # Variante "COMUNICACIONES: ..." con solo CARTERA
        r"\s*COMUNICACIONES:\s*CARTT?ERA@HUS\.GOV\.CO\.",
        # Variante "CUALQUIER INFORMACIÓN AL CORREO..." con ambos
        r"\s*CUALQUIER\s+INFORMACI[ÓO]N\s+A(?:L\s+CORREO\s+ELECTR[ÓO]NICO\s+INSTITUCIONAL)?:?\s*CARTT?ERA@HUS\.GOV\.CO[^.]*?GLOSASYDEVOLUCIONES@HUS\.GOV\.CO\.",
        # Variante "CUALQUIER INFORMACIÓN..." solo CARTERA
        r"\s*CUALQUIER\s+INFORMACI[ÓO]N\s+A(?:L\s+CORREO\s+ELECTR[ÓO]NICO\s+INSTITUCIONAL)?:?\s*CARTT?ERA@HUS\.GOV\.CO\.",
        # Variante "SE EXTIENDE/INVITA UNA INVITACIÓN A LA MESA DE CONCILIACIÓN..."
        # (Groq la usa antes de los emails — mayo 2026)
        r"\s*SE\s+EXTIENDE\s+UNA\s+INVITACI[ÓO]N\s+A\s+LA\s+MESA\s+DE\s+CONCILIACI[ÓO]N[\s\S]*?CARTT?ERA@HUS\.GOV\.CO\.",
        r"\s*SE\s+INVITA\s+A\s+LA\s+(?:ENTIDAD\s+PAGADORA\s+A\s+(?:UNA|LA)\s+)?MESA\s+DE\s+CONCILIACI[ÓO]N[\s\S]*?CARTT?ERA@HUS\.GOV\.CO\.",
        # Variante combinada: "LAS COMUNICACIONES DEBERÁN/PUEDEN DIRIGIRSE..."
        r"\s*LAS\s+COMUNICACIONES\s+(?:DEBER[ÁA]N|PUEDEN)\s+(?:DIRIGIRSE|SER\s+DIRIGIDAS)[\s\S]*?CARTT?ERA@HUS\.GOV\.CO\.",
    ]
    out = texto
    for pat in patrones_cierre:
        out = _re.sub(pat, "", out, flags=_re.IGNORECASE | _re.DOTALL)
    # Limpiar espacios dobles + tags HTML adyacentes vacíos
    out = _re.sub(r"\s{2,}", " ", out)
    out = _re.sub(r"<p>\s*</p>", "", out)
    return out.strip()


def limpiar_palabra_injustificado(texto: str, codigo_respuesta: str = "") -> str:
    """Reemplaza todas las formas de "injustificado/a/os/as" por sinónimos
    profesionales que NO contengan la raíz "injustific".

    Directiva institucional ESE HUS (mayo 2026 — Yesid): la palabra no
    debe aparecer en NINGUNA respuesta generada (apertura, cuerpo,
    fundamento, petición). Esta función es idempotente y safe en
    múltiples pases.

    EXCEPCION (ampliacion mayo 2026): cuando el codigo_respuesta es RE9602
    ('Glosa Injustificada al 100% — IPS aporta evidencia que lo demuestra'),
    la palabra SI debe aparecer porque ESE es el concepto canonico del
    catalogo oficial (catalogo_glosas.py). En ese caso retornamos el texto
    SIN modificar.

    Reemplazos para todos los demas casos:
      • Frases compuestas (más específicas primero):
        - "DESCUENTOS INJUSTIFICADOS" → "DESCUENTOS UNILATERALES"
        - "RETRASO INJUSTIFICADO"     → "RETRASO INDEBIDO"
        - "INCUMPLIMIENTO INJUSTIFICADO" → "INCUMPLIMIENTO CONTRACTUAL"
        - "GLOSA INJUSTIFICADA"       → "GLOSA IMPROCEDENTE"
        - "GLOSAS INJUSTIFICADAS"     → "GLOSAS IMPROCEDENTES"
      • Apertura: limpia adjetivos colados entre GLOSA y APLICADA.
      • Palabra suelta: INJUSTIFICAD(O/A/OS/AS) → IMPROCEDENTE/S.
    Preserva mayúsculas/minúsculas del original.
    """
    if not texto:
        return texto
    # EXCEPCION RE9602: la palabra SI debe aparecer (concepto canonico)
    if (codigo_respuesta or "").upper().strip() == "RE9602":
        return texto
    out = texto
    # Apertura — primero los adjetivos calificativos colados.
    out = re.sub(
        r"\bLA\s+GLOSA\s+(INJUSTIFICADA|INDEBIDA|IMPROCEDENTE|INFUNDADA|INCORRECTA|ERRÓNEA|ERRONEA)\s+APLICADA\b",
        "LA GLOSA APLICADA",
        out,
        flags=re.IGNORECASE,
    )
    out = re.sub(
        r"\bACEPTA\s+LA\s+GLOSA\s+(INJUSTIFICADA|INDEBIDA|IMPROCEDENTE|INFUNDADA|INCORRECTA|ERRÓNEA|ERRONEA)\b(?!\s+APLICADA)",
        "ACEPTA LA GLOSA",
        out,
        flags=re.IGNORECASE,
    )

    # Frases compuestas con "injustificado/a/os/as" — preservando case.
    def _frase(reemplazo_upper: str):
        def _r(m):
            original = m.group(0)
            if original.isupper():
                return reemplazo_upper
            if original.islower():
                return reemplazo_upper.lower()
            # Mixed: capitalize cada palabra
            return " ".join(w.capitalize() for w in reemplazo_upper.split())

        return _r

    out = re.sub(
        r"\bDESCUENTOS\s+INJUSTIFICADOS\b",
        _frase("DESCUENTOS UNILATERALES"),
        out,
        flags=re.IGNORECASE,
    )
    out = re.sub(
        r"\bDESCUENTO\s+INJUSTIFICADO\b", _frase("DESCUENTO UNILATERAL"), out, flags=re.IGNORECASE
    )
    out = re.sub(
        r"\bRETRASO\s+INJUSTIFICADO\b", _frase("RETRASO INDEBIDO"), out, flags=re.IGNORECASE
    )
    out = re.sub(
        r"\bINCUMPLIMIENTO\s+INJUSTIFICADO\b",
        _frase("INCUMPLIMIENTO CONTRACTUAL"),
        out,
        flags=re.IGNORECASE,
    )
    out = re.sub(
        r"\bGLOSA\s+INJUSTIFICADA\b", _frase("GLOSA IMPROCEDENTE"), out, flags=re.IGNORECASE
    )
    out = re.sub(
        r"\bGLOSAS\s+INJUSTIFICADAS\b", _frase("GLOSAS IMPROCEDENTES"), out, flags=re.IGNORECASE
    )

    # Palabra suelta — preservando case
    def _repl(m):
        terminacion = m.group(1)
        original = m.group(0)
        plural = terminacion.lower() in ("os", "as")
        sustituto = "IMPROCEDENTES" if plural else "IMPROCEDENTE"
        if original.isupper():
            return sustituto
        if original.islower():
            return sustituto.lower()
        # Mixed case: capitalizar
        return sustituto.capitalize()

    out = re.sub(r"\bINJUSTIFICAD(OS|AS|O|A)\b", _repl, out, flags=re.IGNORECASE)
    return out


def generar_texto_extemporanea(dias: int, fecha_radicacion: str = "", fecha_glosa: str = "") -> str:
    """Texto FIJO canónico HUS para glosas extemporáneas (RE9502).

    Es IMPORTANTE que sea 100% fijo — no pasa por IA ni por suavizador —
    para (1) garantizar tono firme consistente y (2) no gastar tokens de
    IA en un caso cuyo argumento es mecánico. El suavizador también se
    salta cuando el `arg_limpio` coincide con esta plantilla.

    26-08-2026 — AHORA MUESTRA EL CÓMPUTO. La tercera auditoría señaló que el
    dictamen GL-130 afirmaba «han transcurrido 77 días hábiles» y que «ha
    operado de pleno derecho la aceptación tácita» **sin mostrar una sola
    fecha**. Si el conteo falla, la causal original nunca quedó respondida y
    nadie tiene cómo notarlo: ni el gestor antes de radicar, ni la entidad
    después.

    Un plazo se prueba con sus dos extremos. Cuando el motor los tiene, los
    escribe; el argumento no pierde fuerza — la gana, porque queda verificable.
    """
    _computo = ""
    if fecha_radicacion and fecha_glosa:
        _computo = (
            f", CONTADOS ENTRE LA RADICACIÓN DE LA FACTURA ({fecha_radicacion}) "
            f"Y LA NOTIFICACIÓN DE LA GLOSA ({fecha_glosa})"
        )
    return (
        "ESE HUS NO ACEPTA GLOSA EXTEMPORÁNEA. AL HABERSE SUPERADO EL PLAZO LEGAL DE "
        f"20 DÍAS HÁBILES ESTABLECIDO EN EL ARTÍCULO 57 DE LA LEY 1438 DE 2011 "
        f"(HAN TRANSCURRIDO {dias} DÍAS HÁBILES{_computo}) SIN QUE NUESTRA INSTITUCIÓN RECIBIERA "
        f"NOTIFICACIÓN FORMAL DE LAS OBJECIONES, HA OPERADO DE PLENO DERECHO EL FENÓMENO "
        f"JURÍDICO DE LA ACEPTACIÓN TÁCITA DE LA FACTURA. EN CONSECUENCIA, HA PRECLUIDO "
        f"DEFINITIVAMENTE LA OPORTUNIDAD LEGAL DE LA EPS PARA AUDITAR, GLOSAR O RETENER "
        f"LOS RECURSOS. SE EXIGE EL LEVANTAMIENTO INMEDIATO Y DEFINITIVO DE LA TOTALIDAD "
        f"DE LAS GLOSAS APLICADAS. CUALQUIER INFORMACIÓN A CARTERA@HUS.GOV.CO, "
        f"GLOSASYDEVOLUCIONES@HUS.GOV.CO."
    )


def generar_texto_extemporanea_condicional(dias: int, fecha_inicio: str, fecha_glosa: str) -> str:
    """Ronda 32: variante CONDICIONAL para fechas INFERIDAS del texto.

    Cuando las fechas no vienen confirmadas en el formulario sino leídas del
    texto de la glosa (extemporaneidad_texto), NO se puede radicar el texto
    canónico categórico de generar_texto_extemporanea(): (1) afirma la
    aceptación tácita como hecho consumado sobre fechas no verificadas,
    (2) arrastra el cierre institucional reservado a RE95xx/RE96xx
    (directiva mayo-2026, ver limpiar_cierre_extemporanea_indebido), y
    (3) cita el Art. 57 Ley 1438 — cita que en glosas ARL choca con la
    regla de régimen. Esta variante condiciona todo a la confirmación de
    las fechas, sin cierre ni cita normativa (el auditor las agrega al
    confirmar fechas y régimen del pagador).
    """
    return (
        f"DE CONFIRMARSE LAS FECHAS QUE REGISTRA EL TEXTO DE LA GLOSA "
        f"(FACTURA: {fecha_inicio}; GLOSA: {fecha_glosa}), LA OBJECIÓN HABRÍA SIDO "
        f"FORMULADA {dias} DÍAS HÁBILES DESPUÉS, SUPERANDO EL PLAZO LEGAL DE 20 DÍAS "
        f"HÁBILES PREVISTO PARA LA FORMULACIÓN DE GLOSAS. EN TAL CASO HABRÍA OPERADO "
        f"LA ACEPTACIÓN TÁCITA DE LA FACTURA Y PROCEDERÍA EL LEVANTAMIENTO DE LA "
        f"OBJECIÓN POR EXTEMPORÁNEA. SE SOLICITA A LA ENTIDAD ACREDITAR LA FECHA DE "
        f"RADICACIÓN DE LA FACTURA Y LA FECHA DE NOTIFICACIÓN DE LA GLOSA."
    )


# Keywords que identifican ASEGURADORAS SOAT/ARL/PÓLIZAS sin contrato (pagos
# bajo Manual Tarifario SOAT vigente — Circular 047/2025 MinSalud + UVB 2026 $12.110).
# Estas entidades son muy estrictas con tarifas; si no se cita la normativa
# SOAT exacta, ratifican la glosa.
_KEYWORDS_ASEGURADORAS_SOAT = (
    "SEGUROS",
    "COMPAÑIA DE SEGUROS",
    "COMPANIA DE SEGUROS",
    "BOLIVAR",
    "POSITIVA",
    "AXA",
    "MAPFRE",
    "MUNDIAL",
    "PREVISORA",
    "SURAMERICANA S.A.",
    "COLPATRIA",
    "ESTADO",
    "ALLIANZ",
    "LIBERTY",
    " SOAT",
    " ARL",
    "UVB",
    "UVT",  # sufijos tipicos en nombres de Excel
    "DIRECCION DE SANIDAD",  # Sanidad Militar/Policia = SOAT plus
    "DISPENSARIO MEDICO",
    "SANIDAD NAVAL",
    "SANIDAD AEREA",
)


# ── 25-08-2026, decisión del área: las ratificadas de ASEGURADORA se analizan ──
# La 2.ª auditoría del lote señaló que las 21 respuestas a glosas ratificadas
# salían todas con la misma plantilla y ninguna entraba en el motivo concreto
# por el que la entidad ratificó (caso HUS0000512271, Aurora: «se ratifica por
# estancia no autorizada», contestado con el texto genérico).
#
# Yesid decidió: «en el caso de las ratificadas, cuando son de aseguradoras
# estas no van con esa respuesta, sino que toca hacerle su respectivo
# análisis». Las demás —EPS, Dispensario, Policía, Magisterio, PPL— siguen con
# la plantilla institucional, que es lo que el área pidió en abril.
#
# Esta lista es a propósito MÁS ESTRECHA que _KEYWORDS_ASEGURADORAS_SOAT, que
# se usa para otra cosa (reforzar el prompt de tarifas) e incluye al
# Dispensario y a Sanidad Militar. Aquí eso sería un error: esas entidades
# tienen contrato y su propio flujo. Acá solo van compañías de seguros y ARL.
_ASEGURADORAS_QUE_SE_ANALIZAN = (
    "ASEGURADORA",
    "SEGUROS",
    "COMPAÑIA DE SEGUROS",
    "COMPANIA DE SEGUROS",
    "PREVISORA",
    "AURORA",
    "SOLIDARIA",
    "MUNDIAL",
    "BOLIVAR",
    "MAPFRE",
    "AXA",
    "ALLIANZ",
    "LIBERTY",
    "COLPATRIA",
    "EQUIDAD",
    "SURAMERICANA",
    "POSITIVA",
    " ARL",
    "ARL ",
)
# Entidades que llevan alguna de esas palabras pero NO son aseguradoras para
# este efecto: tienen contrato con el hospital y su propia forma de responder.
_NO_SON_ASEGURADORA_AUNQUE_LO_PAREZCAN = (
    "DISPENSARIO",
    "DIRECCION DE SANIDAD",
    "DIRECCIÓN DE SANIDAD",
    "SANIDAD MILITAR",
    "SANIDAD NAVAL",
    "SANIDAD AEREA",
    "SANIDAD AÉREA",
    "POLICIA NACIONAL",
    "POLICÍA NACIONAL",
    "FOMAG",
    "MAGISTERIO",
    "FIDUPREVISORA",
)


def _ratificada_va_al_analisis(eps: str) -> bool:
    """¿Esta ratificación la contesta el motor en vez de la plantilla fija?

    Sí cuando el pagador es una aseguradora o una ARL. Con esas, la plantilla
    genérica deja sin refutar el motivo concreto de la ratificación — y en
    auditoría lo que no se refuta se descuenta.
    """
    if not eps:
        return False
    n = str(eps).upper()
    if any(k in n for k in _NO_SON_ASEGURADORA_AUNQUE_LO_PAREZCAN):
        return False
    return any(k in n for k in _ASEGURADORAS_QUE_SE_ANALIZAN)


def _es_aseguradora_soat(nombre: str) -> bool:
    """True si el nombre parece de aseguradora SOAT/ARL sin contrato pactado."""
    if not nombre:
        return False
    n = str(nombre).upper()
    return any(k in n for k in _KEYWORDS_ASEGURADORAS_SOAT)


def _extraer_nombre_entidad_real(texto: str) -> str:
    """Extrae el nombre de entidad de un texto que venga en formato
    "CÓDIGO - NOMBRE" (típico del Excel de recepción o de la hoja I/R).

    Ejemplo: "U220154 - COMPAÑIA MUNDIAL DE SEGUROS S.A.  SOAT UVB"
    → "COMPAÑIA MUNDIAL DE SEGUROS S.A. SOAT UVB"
    """
    if not texto:
        return ""
    m = re.search(r"[A-Z]\d{5,8}\s*[-–—]\s*([A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑ0-9\.\s&/]+)", str(texto).upper())
    if m:
        return re.sub(r"\s+", " ", m.group(1)).strip()
    return ""


def _nombre_entidad_para_texto(eps: str, texto_contextual: str = "") -> str:
    """Sanitiza el nombre de EPS para uso en texto institucional.

    Casos como "OTRA / SIN DEFINIR" intentan primero extraer el nombre
    REAL del texto_contextual (ej. tabla_excel que trae la EPS del
    Excel: "U220154 - COMPAÑIA MUNDIAL DE SEGUROS S.A. SOAT UVB").
    Si no hay nombre real, cae a "LA ENTIDAD PAGADORA" (genérico).
    """
    if not eps:
        e = ""
    else:
        e = str(eps).upper().strip()
    es_generica = (not e) or any(
        k in e for k in ("OTRA", "SIN DEFINIR", "SIN CONTRATO", "N/A", "DESCONOCID")
    )
    if es_generica:
        # Intentar extraer el nombre real del texto contextual
        nombre_real = _extraer_nombre_entidad_real(texto_contextual or "")
        if nombre_real:
            return f"LA ENTIDAD {nombre_real}"
        return "LA ENTIDAD PAGADORA"
    return f"LA ENTIDAD {e}"


def codigos_de_glosa(texto: str) -> list[str]:
    """Todos los códigos de glosa del texto, sin repetir y en orden.

    Aparte del servicio desde el 28-09-2026: la ruta de análisis también lo
    necesita, para escoger qué soportes del expediente lee la IA.
    """
    encontrados = re.findall(r"\b(?:TA|SO|AU|CO|CL|PE|FA|SE|IN|ME|EX|DE)\d{2,4}\b", texto or "")
    vistos: list[str] = []
    for c in encontrados:
        if c not in vistos:
            vistos.append(c)
    return vistos


def _fecha_del_servicio(data):
    """(fecha, RIPS): la fecha del servicio y, si salió del RIPS, de dónde.

    Manda la del formulario (radicación o, sin ella, recepción), y entonces el
    RIPS va en None. 25-09-2026 (GL-4646): sin fecha en el formulario, la de
    ingreso que dice el RIPS del expediente. Sin ninguna, la ficha del contrato
    le pedía a la IA «VERIFICAR LA FECHA DEL SERVICIO» y la IA lo copió al
    escrito. Sin ninguna de las dos, (None, None), como antes.
    """
    radicacion = getattr(data, "fecha_radicacion", None)
    del_formulario = radicacion or getattr(data, "fecha_recepcion", None)
    if del_formulario:
        return del_formulario, None
    rips = _fechas_del_rips(data)
    if rips and rips.fecha_ingreso:
        return rips.fecha_ingreso.date(), rips
    return None, None


def _fechas_del_anexo_sin_leer(fecha, rips):
    """(fecha del servicio para el anexo de soportes, fecha límite), sin leer nada.

    Para el texto del 17-09 de la factura de compra (`factura_de_compra`): qué
    anexo de soportes rige lo decide la fecha del SERVICIO. Si salió del RIPS,
    es esa. Si salió del formulario, es la radicación o la recepción: queda
    solo como límite, y la del servicio hay que ir a buscarla al RIPS.
    """
    if rips is not None:
        return fecha, None
    return None, fecha


def _hay_que_leer_el_rips_para_el_anexo(texto_base: str, del_anexo, limite) -> bool:
    """¿Hace falta ir al RIPS? Solo si el texto es de los que toman ese texto."""
    if del_anexo is not None or limite is None:
        return False
    try:
        from app.services.factura_de_compra import le_toca

        return le_toca(texto_base)
    except Exception:  # noqa: BLE001 - sin el módulo no se lee nada de más
        return False


def _anio_del_servicio(fecha, primera_del_rips) -> tuple[int | None, str]:
    """(año del servicio, de dónde sale) o (None, por qué no se sabe).

    05-10-2026, para la cuenta SOAT. La fecha del formulario es la de
    radicación o la de recepción: posterior al servicio, así que no dice el
    año. Lo dice la PRIMERA fecha de toda la atención en el RIPS (urgencias,
    hospitalización, consultas, procedimientos…): si esa es de 2026, todo el
    servicio es de 2026. No la de ingreso a hospitalización: con urgencias el
    30-12-2025 y hospitalización el 02-01-2026, esa decía 2026 (revisión).
    """
    from app.services.generador.tarifas import _fecha, _una_fecha

    if _una_fecha(primera_del_rips):
        dia = _una_fecha(primera_del_rips)
        return dia.year, f"la primera fecha de atención del RIPS ({_fecha(dia.isoformat())})"
    dia = _una_fecha(fecha)
    if dia is None:
        return None, "no hay fecha del servicio"
    if dia.year < 2026:
        return dia.year, f"la fecha del formulario es de {dia.year}"
    return None, (
        "la fecha del formulario es la de radicación o la de recepción, que van "
        "después del servicio, y el RIPS del expediente no se pudo leer: no consta "
        "que el servicio sea de 2026"
    )


def _pacto_soat_en_palabras(info_tarifa) -> str:
    """«SOAT menos 15 %» cuando la fila es «SOAT ± X %» y no hay cifra; si no, vacío.

    05-10-2026 (revisión de la cuenta SOAT): con lo pactado en cero mientras no
    se compruebe el año, el auditor dejaba de ver como falso el «no hay tarifa
    pactada» de la entidad. El pacto existe aunque no haya cifra.
    """
    if not _es_fila_soat(info_tarifa):
        return ""
    try:
        if float(info_tarifa.get("valor_pactado_calc") or 0) > 0:
            return ""
        factor = float((info_tarifa.get("tarifa") or {}).get("factor_ajuste") or 0.0)
    except (TypeError, ValueError):
        return ""
    if factor == 0:
        return ""
    from app.services.generador.tarifas import _porcentaje

    return f"SOAT {'menos' if factor < 0 else 'más'} {_porcentaje(abs(factor))} %"


def _es_fila_soat(info_tarifa) -> bool:
    t = (info_tarifa or {}).get("tarifa") if isinstance(info_tarifa, dict) else None
    return isinstance(t, dict) and str(t.get("tipo_tarifa") or "").upper() == "SOAT_PORCENTAJE"


def _con_la_base_soat(
    info_tarifa: dict,
    anio: int | None,
    origen: str,
    *,
    eps: str = "",
    fecha_del_servicio=None,
) -> dict:
    """La fila «SOAT ± X %» con lo pactado de verdad, o con el porqué no lo hay.

    05-10-2026 (aprobado por Yesid). La tarifa SOAT 2026 del CUPS (`soat_2026`,
    Circular 047) a la centena, con el porcentaje del contrato, solo si el
    servicio es de 2026 —la tabla cargada es la de 2026— y la fila pasa la
    revisión del contrato (`generador.tarifas.revision_del_contrato_soat`).
    La cifra se publica solo después de todo eso: el dictamen directo, el
    prompt y el auditor la leen de aquí (revisión de la cuenta SOAT).
    """
    if not _es_fila_soat(info_tarifa):
        return info_tarifa
    soat = info_tarifa.get("soat_2026")
    if not soat:
        return {
            **info_tarifa,
            "base_soat_motivo": "el CUPS no tiene un solo código SOAT con tarifa directa en "
            "la Circular 047",
        }
    if anio != 2026:
        motivo = (
            origen
            if anio is None
            else f"el servicio no es de 2026 —{origen}—, y la tabla cargada es la de 2026"
        )
        return {**info_tarifa, "base_soat_motivo": motivo}
    from app.services.generador.tarifas import revision_del_contrato_soat

    motivo = revision_del_contrato_soat(info_tarifa, eps=eps, fecha_servicio=fecha_del_servicio)
    if motivo:
        return {**info_tarifa, "base_soat_motivo": motivo}
    from app.services.tarifas_oficiales import pactado_soat

    factor = float((info_tarifa.get("tarifa") or {}).get("factor_ajuste") or 0.0)
    pactado = pactado_soat(soat["valor_pleno"], factor)
    return {
        **info_tarifa,
        "valor_pactado_calc": float(pactado),
        "base_soat_comprobada": {
            **soat,
            "factor_pct": factor,
            "pactado": pactado,
            "origen_del_anio": origen,
            "fecha_del_servicio": str(fecha_del_servicio or "")[:10],
        },
    }


def _primera_fecha_del_rips(data):
    """La primera fecha de toda la atención que dice el RIPS, o None (05-10-2026)."""
    rips = _fechas_del_rips(data)
    primera = getattr(rips, "primera_fecha", None) if rips else None
    return primera.date() if primera else None


def _ingreso_del_rips(data):
    """La fecha de ingreso que dice el RIPS del expediente, o None."""
    rips = _fechas_del_rips(data)
    return rips.fecha_ingreso.date() if rips and rips.fecha_ingreso else None


def _fecha_del_formulario(data):
    """La fecha del servicio: la del formulario o, sin ella, la del RIPS.

    02-09-2026 (prueba 1). Con fecha, la plantilla fija nombra la UVB del año;
    sin fecha, dice que hay que confirmarla. Nunca un año a ciegas. El análisis
    la calcula una sola vez con `_fecha_del_servicio` (25-09-2026).
    """
    return _fecha_del_servicio(data)[0]


def _fechas_del_rips(data):
    """Las fechas del RIPS del expediente de la factura del formulario, o None."""
    from app.services.rips_fechas_atencion import fechas_del_expediente

    return fechas_del_expediente(str(getattr(data, "numero_factura", "") or ""))


_LA_FECHA_DEL_RIPS_ES = {
    "HOSPITALIZACION": "la de ingreso a hospitalización",
    "URGENCIAS": "la de ingreso por urgencias",
    "AMBULATORIO": "la de la primera atención",
}


def _nota_de_la_fecha_del_rips(fecha, rips) -> str:
    """Lo que lee el gestor en «Revisado» cuando la fecha salió del RIPS; "" si no."""
    if fecha is None or rips is None:
        return ""
    cual = _LA_FECHA_DEL_RIPS_ES.get(str(rips.tipo_atencion or "").upper(), "la de ingreso")
    return (
        f"La fecha del servicio no venía en el formulario: tomé {cual} que dice el "
        f"RIPS del expediente ({rips.archivo or 'RIPS'}, {fecha.strftime('%d-%m-%Y')}). "
        "Si la respuesta depende del contrato o de la tarifa, se escogieron con esa "
        "fecha. Si la atención tuvo varias fechas, confírmela antes de radicar."
    )


def _hay_tarifa_pactada_para(eps: str, texto: str) -> bool:
    """¿El catálogo de tarifas del contrato tiene alguno de los códigos del texto?

    Devuelve False cuando no se puede comprobar: sin el dato no se afirma que el
    servicio esté pactado. Es la diferencia entre un argumento que se sostiene y
    una afirmación que la entidad tumba mostrando su propio anexo.
    """
    if not eps or not texto:
        return False
    try:
        from app.database import SessionLocal
        from app.models.db import TarifaContratadaRecord as _T
        from app.services.tarifas_oficiales import _RE_CANDIDATOS_A_CUPS

        codigos = list(dict.fromkeys(_RE_CANDIDATOS_A_CUPS.findall(str(texto).upper())))[:6]
        if not codigos:
            return False
        db = SessionLocal()
        try:
            return (
                db.query(_T.id)
                .filter(_T.eps.ilike(f"%{eps.strip()[:40]}%"))
                .filter((_T.codigo_cups.in_(codigos)) | (_T.codigo_ips.in_(codigos)))
                .first()
                is not None
            )
        finally:
            db.close()
    except Exception:  # sin catálogo no se afirma nada
        return False


def _hay_contrato_en_la_malla(eps: str) -> bool:
    """¿La malla tiene ALGÚN contrato de este pagador, con fecha o sin ella?

    Distinto de `_la_malla_conoce_contrato`, que exige que el contrato cubriera
    la fecha del servicio. Acá sólo interesa saber si existe vínculo, para no
    afirmar un régimen tarifario a ciegas cuando no se sabe la fecha.
    """
    try:
        from app.services.malla_contractual import contratos_de

        return bool(contratos_de(eps or ""))
    except Exception:  # la malla nunca puede tumbar un dictamen
        return False


def _premisa_del_contrato(eps: str, fecha_hecho) -> str:
    """De qué contrato se parte. Nunca se niega uno que existe.

    16-09-2026. El texto arrancaba siempre con «NO EXISTE CONTRATO PACTADO ENTRE
    LAS PARTES». Es la premisa de la que cuelga todo lo demás, y en el cargue
    del 16-09 salió falsa 2.785 veces a COOSALUD —que tiene dos contratos
    vigentes a SOAT −15%— y 11 veces al Dispensario, que tiene el 440-DIGSA.

    El auditor explicó el caso del Dispensario: el contrato existe y opera hasta
    agotar el recurso; lo vencido es el plazo, y la adición que lo revive aún no
    se ha suscrito. Eso se dice tal cual: es cierto, y conserva el argumento de
    que en ausencia de tarifa pactada vigente rige el manual supletorio.
    """
    try:
        from app.services.malla_contractual import premisa_contractual

        premisa = premisa_contractual(eps or "", fecha_hecho)
        if premisa:
            return premisa
    except Exception as _e:  # la malla nunca puede tumbar un dictamen
        logger.debug(f"[PREMISA-CONTRATO] no evaluada: {_e}")
    return (
        "NO EXISTE CONTRATO PACTADO ENTRE LAS PARTES QUE CONTEMPLE UNA TARIFA CONVENIDA DISTINTA. "
    )


def _regimen_tarifario_aplicado(
    tarifa_propia: str,
    hay_contrato_vigente: bool = False,
    tarifa_pactada_del_servicio: bool = False,
) -> str:
    """Bajo qué tarifa se facturó, dicho una sola vez y sin mezclar regímenes.

    16-09-2026 — NUNCA «SOAT PLENO» CON CONTRATO VIVO. Si hay contrato vigente y
    el escrito dice que se facturó a SOAT pleno, está confesando por escrito el
    mayor valor que le objetaron: el contrato de COOSALUD es SOAT −15%, así que
    «SOAT pleno» ES la glosa. La entidad sólo tiene que leerlo y ratificar.
    """
    if hay_contrato_vigente:
        # 16-09-2026 — TRES SITUACIONES, NO DOS. Del anexo tarifario de COOSALUD
        # que entregó el auditor: de los 4.073 renglones de tarifa del cargue,
        # sólo 344 tienen su código en el Anexo 1. Los otros 3.729
        # ($167.002.427) son servicios que el contrato NO tarifa — consulta de
        # urgencias 890701 y 890750, colonoscopia 452305, derechos de sala…
        #
        # Para esos, decir «se facturó conforme a la tarifa pactada» sería
        # falso: no hay tarifa pactada para ellos. Y decir «no existe contrato»
        # también, porque el contrato existe. Lo cierto —y lo que sostiene el
        # cobro— es que el contrato no cubre ESE servicio, y para lo no pactado
        # rige el manual supletorio.
        if tarifa_pactada_del_servicio:
            return "LA FACTURACIÓN SE REALIZÓ CONFORME A LA TARIFA PACTADA EN ESE CONTRATO. "
        return (
            "AHORA BIEN, EL ANEXO TARIFARIO DE ESE CONTRATO NO CONTEMPLA UNA "
            "TARIFA PACTADA PARA EL SERVICIO OBJETADO, POR LO QUE FRENTE A ÉL "
            "RIGE SUPLETORIAMENTE EL MANUAL TARIFARIO. "
        )
    if tarifa_propia:
        return (
            "LA FACTURACIÓN SE REALIZÓ CONFORME AL MANUAL DE TARIFAS PROPIAS DE "
            "LA ESE HOSPITAL UNIVERSITARIO DE SANTANDER. "
        )
    return "LA FACTURACIÓN SE REALIZÓ BAJO TARIFA SOAT PLENA. "


def _frase_de_la_tarifa_institucional(texto: str) -> str:
    """Envoltorio tolerante: si el catálogo falla, el escrito sigue saliendo."""
    try:
        from app.services.tarifas_oficiales import frase_de_la_tarifa_institucional

        return frase_de_la_tarifa_institucional(texto or "")
    except Exception as _e:  # pragma: no cover - el catálogo no debe tumbar nada
        logger.debug(f"[TARIFA-PROPIA] no se pudo nombrar: {_e}")
        return ""


def _frase_uvb_segun_fecha(fecha_hecho) -> str:
    """La frase del Manual SOAT/UVB de la plantilla fija, honesta con la fecha.

    02-09-2026 — PRUEBA 1 (TA0301, La Previsora). La plantilla decía «MANUAL
    TARIFARIO SOAT 2026 INDEXADO A UVB — VALOR UVB 2026: $12.110» en un
    dictamen SIN fecha de prestación. Sin la fecha no se sabe qué UVB rige:
    una atención de 2025 va con la UVB de 2025. Afirmar el año y el valor a
    ciegas es justo lo que la entidad tumba pidiendo la liquidación.

    Con fecha de 2026 se nombra el valor; con otro año, ese año; sin fecha se
    dice que la UVB es la vigente a la fecha de prestación y que hay que
    confirmarla antes de radicar. La norma (Circular 047/2025) se cita igual.
    """
    anio = getattr(fecha_hecho, "year", None)
    if anio == 2026:
        return (
            "DE CONFORMIDAD CON LA CIRCULAR EXTERNA 047 DE 2025 DEL MINISTERIO DE "
            "SALUD (MANUAL TARIFARIO SOAT 2026 INDEXADO A UVB — VALOR UVB 2026: $12.110)"
        )
    if anio:
        return (
            "DE CONFORMIDAD CON LA CIRCULAR EXTERNA 047 DE 2025 DEL MINISTERIO DE "
            f"SALUD (MANUAL TARIFARIO SOAT INDEXADO A LA UVB VIGENTE EN {anio}, "
            "AÑO DE LA PRESTACIÓN)"
        )
    # 16-09-2026 — ESTA FRASE SE LE ESTABA DICIENDO A LA EPS. El paréntesis
    # cerraba con «VALOR A CONFIRMAR CON LA FECHA DEL SERVICIO ANTES DE
    # RADICAR», que es una instrucción para el auditor del HUS, no un argumento
    # jurídico. Salió radicada en 3.599 renglones del cargue del 16-09 —
    # $288 millones objetados— y lo que la entidad lee es al hospital diciendo
    # por escrito que no confirmó el valor que está reclamando. Con eso ratifica
    # sin discutir el fondo.
    #
    # La frase de abajo es cierta y completa sin la confesión: sin fecha de
    # prestación no se afirma un año ni un valor de UVB, se cita la norma y
    # punto. El aviso para el auditor va aparte, con la voz del motor (⚠), que
    # es la que el dictamen sabe quitar antes de radicar.
    return (
        "DE CONFORMIDAD CON LA CIRCULAR EXTERNA 047 DE 2025 DEL MINISTERIO DE "
        "SALUD (MANUAL TARIFARIO SOAT INDEXADO A LA UVB VIGENTE A LA FECHA DE LA "
        "PRESTACIÓN DEL SERVICIO)"
    )


def _con_el_acuerdo_de_voluntades(argumento: str, texto_glosa: str) -> tuple[str, bool]:
    """Si la entidad objeta «no hay contrato», el escrito deja de concedérselo.

    17-09-2026, texto y criterio del área de Cartera. Devuelve el argumento y
    si se tocó, para que el gestor lo vea en «lo que el motor corrigió».

    El orden importa: PRIMERO se quita la frase con la que el motor concedía
    la premisa —«NO EXISTE CONTRATO PACTADO ENTRE LAS PARTES»— y DESPUÉS entra
    el párrafo que la rebate. Al revés, el escrito diría las dos cosas y la
    entidad lo tumba sin entrar al fondo: «el documento se contradice solo».
    """
    if not argumento:
        return argumento, False
    try:
        from app.services import acuerdo_de_voluntades as _adv

        if not _adv.objeta_falta_de_contrato(texto_glosa or ""):
            return argumento, False
        if _adv.TEXTO[:60] in argumento:
            return argumento, False
        # La excepción que pidió el área: el material de osteosíntesis ya se
        # defiende con el precio del Anexo No. 9 de la Resolución 100. Ésa es
        # defensa de TARIFA; ésta, de CONTRATO. Juntas se estorban.
        from app.services import maos as _maos_adv

        if _maos_adv.parrafo_para_el_dictamen(texto_glosa or ""):
            logger.info("[ACUERDO-VOLUNTADES] es osteosíntesis del anexo: manda la Resolución 100.")
            return argumento, False
        limpio = _adv.sin_la_concesion(argumento)
        # 06-10-2026 (GL-4961/4962): en el lugar de la petición, no después
        # de «COMUNICACIONES». Ver `acuerdo_de_voluntades.con_el_parrafo`.
        return _adv.con_el_parrafo(limpio), True
    except Exception as _e_adv:  # nunca puede tumbar un dictamen
        logger.debug(f"[ACUERDO-VOLUNTADES] no aplicado: {_e_adv}")
        return argumento, False


def generar_texto_injustificada(
    eps: str,
    codigo: str = "",
    valor: str = "",
    texto_contextual: str = "",
    fecha_hecho=None,
) -> str:
    """Argumento fijo para glosas de tarifas SIN contrato pactado.

    NOTA (mayo 2026 - directiva Yesid): el nombre de la función se mantiene
    por compatibilidad pero el texto generado YA NO USA la palabra
    "injustificada/o/os/as" en NINGUNA forma. La apertura ahora es
    "ESE HUS NO ACEPTA LA GLOSA APLICADA POR CONCEPTO DE TARIFAS…" (sin
    adjetivo). Esto es coherente con el sanitizer global del flujo
    analizar() que reemplaza cualquier "injustific*" por "improcedente".

    Estructura de 4 párrafos. Si la EPS es genérica ("OTRA / SIN DEFINIR"),
    se intenta extraer el nombre real del texto_contextual.
    """
    entidad = _nombre_entidad_para_texto(eps, texto_contextual=texto_contextual)
    # 06-10-2026 (GL-4961) — «LA GLOSA TA0201», no «BAJO EL CÓDIGO TA0201». La
    # red que quita el código de la glosa cuando parece el del servicio
    # (`_quitar_causal_propia_del_cuerpo`) borraba «EL CÓDIGO TA0201» de la
    # propia plantilla y se lo contaba al auditor como un error corregido.
    glosa_str = f"LA GLOSA {codigo}" if codigo else "LA GLOSA"
    # 16-09-2026 — de esto depende CÓMO se argumenta, no sólo qué se agrega.
    # Decir «se facturó a SOAT pleno» y al mismo tiempo exhibir la tarifa propia
    # del HUS es mezclar dos regímenes distintos, y el auditor de la EPS ya
    # ratificó nueve renglones del acta de septiembre por exactamente eso:
    # «LOS CODIGOS FACTURADOS POR LA IPS PERTENECEN A TARIFA PROPIA POR LO CUAL
    # NO SE PUEDEN RECONOCER YA QUE DICHOS SERVICIOS TIENE COD SOAT». Si el
    # código está en el manual del HUS, el argumento es la tarifa institucional;
    # si no está, es el SOAT supletorio. Nunca los dos.
    _tarifa_propia = _frase_de_la_tarifa_institucional(texto_contextual)
    _contrato_vivo = _la_malla_conoce_contrato(eps or "", fecha_hecho)
    # Sin fecha, con contrato en la malla, no se afirma ningún régimen: decir
    # «SOAT pleno» podría ser la confesión de la glosa, y decir «la tarifa
    # pactada» podría ser falso si el servicio quedó fuera del plazo.
    _sin_regimen = fecha_hecho is None and _hay_contrato_en_la_malla(eps)
    # ¿El contrato tarifa ESTE servicio? Sin el dato no se afirma que sí.
    _hay_pactada = _hay_tarifa_pactada_para(eps, texto_contextual)
    valor_str = (
        valor
        if valor and valor.strip() not in ("$ 0.00", "$0.00", "$ 0", "")
        else "EL VALOR INDICADO EN EL EXPEDIENTE"
    )
    # 06-10-2026 (GL-4961) — si la entidad objeta que no hay contrato, la
    # premisa por defecto («NO EXISTE CONTRATO PACTADO…») es justo la concesión
    # que el párrafo del área rebate. `sin_la_concesion` la quitaba después y se
    # llevaba con ella el «EN PRIMER LUGAR»: el escrito quedaba con un «EN
    # SEGUNDO LUGAR» sin primero. Ahora no se escribe, y el primer lugar lo
    # ocupa el régimen tarifario con que se facturó.
    from app.services import acuerdo_de_voluntades as _adv_tx

    _regimen = (
        ""
        if _sin_regimen
        else _regimen_tarifario_aplicado(_tarifa_propia, _contrato_vivo, _hay_pactada)
    )
    _premisa = _premisa_del_contrato(eps, fecha_hecho)
    if (
        _regimen
        and _adv_tx.objeta_falta_de_contrato(texto_contextual or "")
        and _adv_tx._CONCESION.search(_premisa)
        and not _adv_tx._REBATE.search(_premisa)
    ):
        _premisa = ""

    texto = (
        f"ESE HUS NO ACEPTA {glosa_str} APLICADA POR CONCEPTO DE TARIFAS, "
        # 31-08-2026 — DECÍA «FACTURADA POR» Y EL NÚMERO ES EL OBJETADO.
        # Mientras el motor confundía facturado con glosado, la etiqueta
        # coincidía por accidente. Al corregir el valor —hoy mismo— el número
        # pasó a ser el correcto y la palabra quedó mintiendo: el dictamen
        # decía «FACTURADA POR $1.254.000» cuando la factura era de
        # $4.180.000 y $1.254.000 es lo objetado. Lo vio el auditor en la
        # tercera corrida de la prueba de estrés TA0301.
        # Un dictamen que le dice a la entidad un valor facturado que no es el
        # de la factura se cae solo: ella tiene la factura.
        f"INTERPUESTA POR {entidad}, POR VALOR "
        f"OBJETADO DE {valor_str}. "
        f"LA OBJECIÓN NO SE AJUSTA AL MARCO CONTRACTUAL NI NORMATIVO POR LAS "
        f"SIGUIENTES RAZONES: EN PRIMER LUGAR, {_premisa}{_regimen}"
        f"EN SEGUNDO LUGAR, NO ES ADMISIBLE APLICAR DESCUENTOS UNILATERALES SIN "
        f"SOPORTE CONTRACTUAL. EN TERCER LUGAR, LA GLOSA CARECE DE EVIDENCIA DE "
        f"UNA TARIFA DISTINTA QUE JUSTIFIQUE LA REDUCCIÓN APLICADA. "
        # 16-09-2026 — LA TARIFA VA ANTES QUE LAS NORMAS. Del acta de
        # conciliación del 2-3 de septiembre: 146 renglones objetados, CERO
        # levantados, y el motivo más repetido del auditor de la EPS es «NO SE
        # ANEXA TARIFA INSTITUCIONAL». Pide el documento, no el fundamento. Si
        # el catálogo del HUS tiene el código, acá va con su resolución; si no
        # lo tiene, no se escribe nada y el freno de «sin una sola cifra»
        # bloquea el dictamen, que es lo correcto: sin la tarifa se pierde.
        f"{_tarifa_propia}"
        f"{_frase_uvb_segun_fecha(fecha_hecho)} Y "
        f"EL DECRETO 780 DE 2016, EL MANUAL TARIFARIO SOAT RIGE SUPLETORIAMENTE A FALTA DE "
        # 06-10-2026 (GL-4961) — decía «EL ARTÍCULO 177 DE LA LEY 100 DE 1993
        # ESTABLECE EL DEBER DE LA ENTIDAD PAGADORA…», y el art. 177 define qué
        # es una EPS. La red del art. 177 lo cambiaba siempre por «EL RÉGIMEN
        # TARIFARIO Y CONTRACTUAL APLICABLE (PACTA SUNT SERVANDA — ART. 1602
        # C.C. Y ART. 871 C.CO.)», y el 871 quedaba citado dos veces en la misma
        # oración. Ahora la plantilla dice lo mismo que salía, sin repetirlo.
        f"CONTRATO. POR SU PARTE, EL ARTÍCULO 871 DEL CÓDIGO DE COMERCIO "
        f"CONSAGRA EL PRINCIPIO DE BUENA FE CONTRACTUAL, Y EL RÉGIMEN TARIFARIO "
        f"Y CONTRACTUAL APLICABLE (PACTA SUNT SERVANDA — ART. 1602 C.C.) "
        f"ESTABLECE EL DEBER DE LA ENTIDAD PAGADORA DE RECONOCER LOS VALORES "
        f"DEBIDAMENTE FACTURADOS POR LOS SERVICIOS PRESTADOS. "
        f"EN ESE ORDEN DE IDEAS, SE SOLICITA RESPETUOSAMENTE EL LEVANTAMIENTO "
        f"DE LA GLOSA Y EL RECONOCIMIENTO ÍNTEGRO DEL VALOR FACTURADO CONFORME "
        f"AL MANUAL TARIFARIO SOAT. DE PERSISTIR LA OBJECIÓN, SE INVITA A MESA "
        # 06-10-2026 — el 23, que es el del trámite de glosas: el revisor de
        # citas corregía el 20 (el de los RIPS) en cada escrito.
        f"DE CONCILIACIÓN DE AUDITORÍA (ART. 23 DEC. 4747/2007). "
        f"COMUNICACIONES: CARTERA@HUS.GOV.CO, GLOSASYDEVOLUCIONES@HUS.GOV.CO."
    )
    # 17-09-2026 — cuando la objeción es «no hay acuerdo de voluntades», este
    # texto abría concediéndoselo. Ver `_con_el_acuerdo_de_voluntades`.
    return _con_el_acuerdo_de_voluntades(texto, texto_contextual)[0]


# ─── El dictamen no puede negar un contrato que el motor SÍ encontró ─────────
# 21-08-2026. Ver el comentario largo en el punto donde se usa.

_NIEGA_EL_CONTRATO = re.compile(
    r"AUSENCIA\s+DE\s+CONTRATO"
    r"|SIN\s+CONTRATO\s+(?:BILATERAL|FORMAL|PACTADO|VIGENTE)"
    r"|NO\s+(?:EXISTE|EXISTIENDO|HAY)\s+CONTRATO",
    re.IGNORECASE,
)


def _hay_contrato_verificado(info_tarifa: dict | None) -> bool:
    """¿El motor encontró contrato Y tarifa pactada para esta glosa?

    Se exige que haya una tarifa CON VALOR: un contrato registrado pero sin
    tarifa para ese CUPS no sirve para sostener «respétese lo pactado», y ahí
    la argumentación del Decreto 2423 Art. 87 sigue siendo la buena.
    """
    if not info_tarifa:
        return False
    tarifa = info_tarifa.get("tarifa") or {}
    if not tarifa:
        return False
    # 05-10-2026: una fila «SOAT ± X %» con contrato es tarifa pactada aunque
    # lo pactado en pesos quede en cero mientras no se compruebe el año del
    # servicio (ya no se saca de lo facturado: ver `evaluar_glosa_tarifa`).
    # Con el porcentaje que sea: un «−5 %» mal leído queda en cero, y el
    # contrato existe igual (revisión de la cuenta SOAT).
    if (
        str(tarifa.get("tipo_tarifa") or "").upper() == "SOAT_PORCENTAJE"
        and str(tarifa.get("contrato_numero") or "").strip()
    ):
        return True
    try:
        valor = float(info_tarifa.get("valor_pactado_calc") or tarifa.get("valor_pactado") or 0)
    except (TypeError, ValueError):
        return False
    return valor > 0


# ─── La plata, como se escribe en Colombia ──────────────────────────────────
# 21-08-2026. `_extraer_valor` devolvía el número TAL CUAL venía en el texto.
# Si la glosa decía «valor 796600», el dictamen que se radica salía con
# «VALOR OBJETADO $ 796600» —sin puntos de miles—, y si decía «$150.000» salía
# bien. O sea: el formato de una cifra que va a la EPS dependía de cómo la
# hubiera escrito quien redactó la glosa.


_RE_CELDA_DE_PLATA = re.compile(r"^\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?$")


def _celdas_de_plata(texto: str) -> list[str]:
    """Las celdas de una fila pegada desde Excel que son solo una cifra en pesos.

    Solo cuentan las de formato colombiano de miles («36.402», «175.400,00»):
    así no se toma por plata el CUPS («882298») ni el código («TA0801»).
    """
    if "\t" not in (texto or ""):
        return []
    return [
        celda.strip()
        for linea in texto.splitlines()
        for celda in linea.split("\t")
        if _RE_CELDA_DE_PLATA.fullmatch(celda.strip())
    ]


def _en_pesos_colombianos(crudo: str) -> str:
    """`796600` → `$796.600`. `150.000` → `$150.000`. Punto de miles.

    Si el número no se puede leer, se devuelve tal cual: es preferible mostrar
    lo que decía el texto a inventar una cifra.
    """
    # Se quita la puntuación de sobra del final: el texto suele venir como
    # «…por $6.434.900.» y ese punto es el de la frase, no de la cifra.
    limpio = (crudo or "").strip().rstrip(".,")
    if not limpio:
        return "$ 0.00"

    # SOLO se toca lo que viene SIN formato: dígitos pelados como «796600».
    # Si el texto ya trae puntos o comas —«1.234.567,89», «150.000»— se
    # devuelve tal cual.
    #
    # 21-08-2026: la primera versión de esto pasaba TODO por un redondeo a
    # entero, y «1.234.567,89» salía «$ 1.234.568». Lo cazó una prueba del
    # repositorio que cuidaba justamente eso. Perder ochenta y nueve centavos
    # en una cifra que se radica ante la EPS no es un detalle de formato: es
    # cambiar el valor. La prueba tenía razón.
    # Comas de miles a la gringa: «1,500,000». La forma es inequívoca —grupos
    # de exactamente tres dígitos separados por coma y sin un solo punto— así
    # que no se confunde con el decimal colombiano «1.234.567,89» ni con
    # «150,50». Se pasan a punto: la cifra que se radica va en colombiano.
    if re.fullmatch(r"\d{1,3}(?:,\d{3})+", limpio):
        return "$ " + limpio.replace(",", ".")

    # 06-10-2026 (caso N17 de la batería nueva; decisión de Yesid, «sin
    # adivinar»). «1,234,500.00» salía tal cual en el escrito. Un punto de
    # miles siempre lleva tres cifras detrás: una o dos cifras después del
    # punto son centavos, y eso no deja duda. Los centavos en cero se quitan;
    # los demás se conservan, con coma. Lo que no encaja en ninguna forma
    # conocida sigue saliendo tal cual, y `_valor_sin_formato_claro` lo frena.
    m_dec = re.fullmatch(r"(\d{1,3}(?:,\d{3})+|\d+)\.(\d{1,2})", limpio)
    if m_dec:
        miles = f"{int(m_dec.group(1).replace(',', '')):,}".replace(",", ".")
        centavos = m_dec.group(2).ljust(2, "0")
        return f"$ {miles}" if centavos == "00" else f"$ {miles},{centavos}"

    if not limpio.isdigit():
        return f"$ {limpio}"

    # Con espacio después del «$»: la forma que esta función ha devuelto
    # siempre. Lo que estaba mal no era el espacio, era el punto de miles.
    return "$ " + f"{int(limpio):,}".replace(",", ".")


_FORMAS_DEL_PESO_COLOMBIANO = re.compile(r"\d+(?:,\d{1,2})?|\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?|0\.00")


def _valor_sin_formato_claro(valor) -> str:
    """La cifra, si `_en_pesos_colombianos` no la pudo leer sin adivinar; si no, "".

    06-10-2026 (decisión de Yesid). Un valor como «1.234,567.00» mezcla las dos
    formas de escribir: no se sabe si son un millón y pico o mil y pico. El
    motor no lo convierte, y el escrito no se radica hasta que el auditor ponga
    la cifra. «$ 0.00» es la marca de «no hay valor» y no cuenta como dudoso.
    """
    cifra = re.sub(r"^\s*\$\s*", "", str(valor or "")).strip()
    if not cifra or _FORMAS_DEL_PESO_COLOMBIANO.fullmatch(cifra):
        return ""
    return cifra


def _es_falta_de_cuota(e: BaseException) -> bool:
    """¿El proveedor dijo «se le acabó el cupo» (429 / quota / rate limit)?

    Insistir contra un 429 del tier gratis no recupera nada: gasta el tiempo
    del auditor y peticiones de un cupo que ya no existe.
    """
    texto = f"{type(e).__name__} {e}".upper()
    if getattr(getattr(e, "response", None), "status_code", None) == 429:
        return True
    return any(
        marca in texto
        for marca in ("429", "RATE LIMIT", "RATE_LIMIT", "QUOTA", "RESOURCE_EXHAUSTED")
    )


def _motivo_del_fallo(e: BaseException) -> str:
    """El motivo de un fallo, que nunca puede quedar vacío.

    10-09-2026. En el log del hospital salía «IA anthropic falló: .» — un
    punto y nada más. El error era un corte de conexión, y esos vienen SIN
    texto: `str(e)` devuelve la cadena vacía. El auditor veía que algo falló
    y no tenía ni una palabra que buscar.

    El nombre del tipo nunca está vacío, así que siempre se antepone.
    """
    texto = str(e).strip()
    tipo = type(e).__name__
    return f"{tipo}: {texto}" if texto else tipo


class GlosaService:
    def __init__(
        self,
        groq_api_key: str = None,
        anthropic_api_key: str = None,
        primary_ai: str = "anthropic",
        anthropic_model: str = "claude-sonnet-5",
        # 19-08-2026. Estos parámetros NO llevan el nombre del modelo escrito
        # a mano: se resuelven contra `app/core/config.py`, que es la única
        # fuente de verdad. Antes cada uno traía su copia, y cuando el 05-08 se
        # corrigió la cadena en config.py estas coplas se quedaron con
        # `llama-4-scout` — un modelo que Groq ya había retirado. Construir el
        # servicio sin pasar el modelo resucitaba el muerto.
        groq_model: str = None,
        gemini_api_key: str = None,
        gemini_model: str = None,
        groq_model_fallback_1: str = None,
        groq_model_fallback_2: str = None,
        groq_model_fallback_3: str = None,
    ):
        _timeout = httpx.Timeout(connect=10.0, read=90.0, write=30.0, pool=5.0)
        self.groq = AsyncGroq(api_key=groq_api_key, timeout=_timeout) if groq_api_key else None
        self.anthropic_key = anthropic_api_key or os.getenv("ANTHROPIC_API_KEY", "")
        # Prefijo (10 caracteres) de la clave que ESTE servicio va a usar.
        # Identifica sin revelar y viaja al aviso de error cuando el
        # proveedor rechaza la clave — ver _mensaje_ia_caida.
        self.pref_clave = {
            "groq": (groq_api_key or "")[:10],
            "anthropic": (self.anthropic_key or "")[:10],
        }
        # Jun-2026 (decisión Yesid): la cadena de DICTÁMENES queda en SOLO
        # Groq (primario, gratis/rápido) + Anthropic (calidad / casos
        # complejos). Gemini y OpenRouter salieron del dictamen — "no las
        # veo trabajando y de pago ya tenemos Claude". Si llega un
        # primary_ai legacy ("gemini"/"openrouter", p.ej. un secret viejo
        # de Fly), se normaliza a "groq" para no dejar el motor sin
        # proveedor primario válido.
        self.primary_ai = (primary_ai or "anthropic").lower()
        # 10-09-2026 — GEMINI VUELVE AL DICTAMEN.
        #
        # Salió en junio de 2026 con esta razón de Yesid: «no las veo
        # trabajando y de pago ya tenemos Claude». Las dos mitades de esa
        # frase cambiaron:
        #
        #   · «de pago ya tenemos Claude» — ahora los tokens de Claude los
        #     paga él, y una tanda de glosas de prueba se los comió.
        #   · «no las veo trabajando» — era otra generación del modelo.
        #
        # Y el tier gratis de Gemini da 250.000 tokens por minuto contra los
        # 8.000 del gratis de Groq. Los prompts de este motor pesan unos
        # 21.000: en Groq gratis **una sola glosa no cabe en el minuto**.
        #
        # OpenRouter sigue afuera: no hay llave configurada ni evidencia de
        # que sirva. Si llega ese valor, se normaliza como antes.
        if self.primary_ai == "openrouter":
            logger.warning(
                "[IA] primary_ai='openrouter' no genera dictámenes "
                "(proveedor retirado jun-2026). Normalizando a 'groq'."
            )
            self.primary_ai = "groq"
        self.anthropic_model = anthropic_model or "claude-sonnet-5"
        # Cadena de modelos DENTRO de Groq (decision 16-jun-2026 ronda 8,
        # La cadena vigente vive en app/core/config.py — acá NO se repite,
        # porque repetirla fue justo lo que dejó el modelo muerto vivo dos
        # semanas. Si el primario falla (429 / transitorio / retirado) se
        # prueba el siguiente modelo Groq ANTES de saltar a Anthropic — ver
        # _modelos_groq() y _llamar_groq_con_retry().
        from app.core.config import get_settings

        _cfg = get_settings()
        self.groq_model = groq_model or _cfg.groq_model
        self.groq_model_fallback_1 = groq_model_fallback_1 or _cfg.groq_model_fallback_1
        self.groq_model_fallback_2 = groq_model_fallback_2 or _cfg.groq_model_fallback_2
        self.groq_model_fallback_3 = groq_model_fallback_3 or _cfg.groq_model_fallback_3
        # Google Gemini hace dos cosas distintas y conviene no confundirlas:
        #
        #   · Lectura de PDFs escaneados — OCR (`pdf_service.extraer_con_ocr`)
        #     y la cadena multimodal del `pdf_fallback_patch` (A=Anthropic →
        #     B=Gemini PDF → C=Gemini Vision). Usa `gemini_model`.
        #   · Redacción de dictámenes, desde el 10-09-2026, cuando
        #     `PRIMARY_AI=gemini`. Usa `gemini_model_dictamen`, que es OTRO
        #     ajuste a propósito: el modelo bueno para leer un escaneo no
        #     tiene por qué ser el bueno para redactar un escrito jurídico,
        #     y cambiar uno no puede cambiar el otro sin querer.
        from app.services.gemini_service import GeminiService

        gem_key = gemini_api_key or os.getenv("GEMINI_API_KEY", "")
        self.gemini = (
            GeminiService(api_key=gem_key, default_model=gemini_model) if gem_key else None
        )
        self.gemini_model = gemini_model or _cfg.gemini_model
        self.gemini_model_dictamen = _cfg.gemini_model_dictamen

        # 10-09-2026 — DOS CUPOS EN VEZ DE UNO, si el hospital quiere.
        # El primer día que Gemini redactó dictámenes se quedó sin cuota a
        # media tarde, y no por los dictámenes: la misma llave la gasta el
        # OCR de PDFs escaneados, que consume mucho más. Con una segunda
        # llave gratis en `GEMINI_API_KEY_DICTAMEN`, los dictámenes van por
        # ella y el OCR se queda con la primera. Sin ella —lo de hoy— este
        # bloque deja `gemini_dictamen` apuntando al mismo servicio de
        # siempre y no cambia nada.
        _key_dictamen = (
            getattr(_cfg, "gemini_api_key_dictamen", "") or os.getenv("GEMINI_API_KEY_DICTAMEN", "")
        ).strip()
        if _key_dictamen and _key_dictamen != gem_key:
            self.gemini_dictamen = GeminiService(
                api_key=_key_dictamen, default_model=self.gemini_model_dictamen
            )
        else:
            self.gemini_dictamen = self.gemini

    @_grab.grabar_analisis
    async def analizar(
        self,
        data: GlosaInput,
        contexto_pdf: str = "",
        contratos_db: dict = None,
        few_shots: list[str] = None,
        info_tarifa: dict = None,
        hint_gestor: str = "",
        pdfs_raw_para_multimodal: list[tuple[str, bytes]] = None,
    ) -> GlosaResult:
        # `hint_gestor` se inyecta como contexto adicional al few_shots
        # cuando viene del módulo memoria_gestor — lleva el estilo
        # personal de refinamiento del auditor logueado.
        if hint_gestor:
            if few_shots is None:
                few_shots = []
            few_shots = list(few_shots) + [hint_gestor]
        texto_base = str(data.tabla_excel).strip().upper()
        # Caso K (02-09-2026): texto basura. Antes de extraer código, CUPS y
        # valor, se limpian los separadores basura (&&& /// _ ::: $$$) que
        # rompían el `\b` del regex del código («FA0301_» no daba límite de
        # palabra) y dejaban «N/A». No toca el encabezado «CÓD | FACTURA | EPS».
        texto_base = _rcf.limpiar_ruido_glosa(texto_base)

        # 20-08-2026 — lo que la IA TIENE A LA VISTA para redactar: el
        # contexto de los PDF más el texto de la glosa. Con esto se revisa
        # que el dictamen no cite folios inventados: la IA y el validador
        # leen EXACTAMENTE el mismo texto, así que un folio que no esté
        # aquí, la IA no lo leyó — se lo inventó. Si no hay soportes queda
        # solo el texto de la glosa, que es justo lo que se pudo leer.
        # 28-09-2026 — el mapa que armó Groq con el texto no es evidencia de
        # folios: un folio que Groq se inventara no puede servir de respaldo.
        _evidencia_leida = sin_mapa_con_texto((contexto_pdf or "") + "\n" + texto_base)

        # 25-09-2026 — LA FECHA DEL SERVICIO, UNA SOLA VEZ POR ANÁLISIS: la del
        # formulario o, sin ella, la de ingreso del RIPS del expediente. Con
        # ella se escogen el contrato y la tarifa en TODOS los caminos (texto
        # fijo, dictamen directo, IA, red de vigencia y MAOS). La revisión
        # encontró tres que seguían con la del formulario —y sin ella, con la
        # de hoy— y el recuadro del GL-4646 seguía diciendo «VERIFICAR LA FECHA
        # DEL SERVICIO». Se lee en un hilo aparte: el RIPS vive en el share.
        #
        # VA AQUÍ, ANTES DE ESCRIBIR NADA EN `self`. El `await` le cede el turno
        # a otras tareas, y los lotes (/glosas/generar-lote, el de Salud Total)
        # analizan varias glosas a la vez con el MISMO servicio. Puesto más
        # abajo, entre `self._subconceptos_actuales = …` y sus lecturas, la
        # otra glosa le cambiaba los subconceptos a esta: el prompt de una
        # SO0101 salió con las objeciones de una AU0201 (revisión, 25-09).
        try:
            _fecha_servicio, _rips_servicio = await asyncio.to_thread(_fecha_del_servicio, data)
        except Exception as _e_fs:  # noqa: BLE001 - sin el RIPS se sigue como antes
            logger.debug(f"[FECHA-SERVICIO] no se pudo leer el RIPS: {_e_fs}")
            _fecha_servicio = getattr(data, "fecha_radicacion", None) or getattr(
                data, "fecha_recepcion", None
            )
            _rips_servicio = None
        _nota_fecha_rips = _nota_de_la_fecha_del_rips(_fecha_servicio, _rips_servicio)
        # ── La base SOAT de los contratos «SOAT menos X %» (05-10-2026) ──
        # Aprobado por Yesid. La tarifa SOAT 2026 del CUPS se vuelve lo pactado
        # solo si el servicio es de 2026. Si la fecha vino del formulario (la
        # de radicación o recepción, posterior al servicio), el año lo dice la
        # fecha de ingreso del RIPS: se lee solo en ese caso.
        try:
            if _es_fila_soat(info_tarifa):
                if _rips_servicio is not None:
                    _primera_soat = getattr(_rips_servicio, "primera_fecha", None)
                elif _fecha_servicio:
                    _primera_soat = await asyncio.to_thread(_primera_fecha_del_rips, data)
                else:
                    _primera_soat = None
                _anio_soat, _origen_soat = _anio_del_servicio(_fecha_servicio, _primera_soat)
                info_tarifa = _con_la_base_soat(
                    info_tarifa,
                    _anio_soat,
                    _origen_soat,
                    eps=str(data.eps or ""),
                    fecha_del_servicio=_primera_soat,
                )
        except Exception as _e_soat:  # noqa: BLE001 — sin la base, no hay cuenta SOAT
            logger.debug(f"[SOAT-2026] base no comprobada: {_e_soat}")
        # 29-09-2026 — y la fecha del servicio para el anexo de soportes del
        # texto de la factura de compra, también acá: antes de escribir en
        # `self`. Una espera más abajo dejaba que otra glosa del lote le
        # cambiara las objeciones a esta (revisión del 29-09).
        _fecha_del_anexo, _fecha_limite = _fechas_del_anexo_sin_leer(
            _fecha_servicio, _rips_servicio
        )
        if _hay_que_leer_el_rips_para_el_anexo(texto_base, _fecha_del_anexo, _fecha_limite):
            try:
                _fecha_del_anexo = await asyncio.to_thread(_ingreso_del_rips, data)
            except Exception as _e_fa:  # noqa: BLE001 - sin RIPS la fecha no se sabe
                logger.debug(f"[FACTURA-DE-COMPRA] RIPS no leído: {_e_fa}")

        # ── Ronda 19 (Bug BB, 30-jun-2026): resolver EPS efectiva ──
        # Si el dropdown de EPS contradice la EPS nombrada en el texto de la
        # glosa (caso real: dropdown="DISPENSARIO MEDICO" militar pero la
        # glosa dice "SALUD TOTAL:"), priorizamos el texto y alertamos.
        # Decisión del usuario 30-jun: el texto es la fuente de verdad; el
        # dropdown es propenso a quedar de una sesión anterior. ESTO DEBE
        # CORRER ANTES de get_contrato/get_system_prompt/build_user_prompt
        # para que el contrato y el régimen especial se carguen correctos.
        self._eps_alerta_actual = ""
        try:
            from app.services.glosa_ia_prompts import resolver_eps_efectiva

            _eps_efectiva, _hubo_correccion, _eps_alerta = resolver_eps_efectiva(
                str(getattr(data, "eps", "") or ""), texto_base
            )
            if _hubo_correccion and _eps_efectiva:
                logger.warning(
                    f"[EPS-CORREGIDA] dropdown='{data.eps}' → "
                    f"texto='{_eps_efectiva}'. {_eps_alerta}"
                )
                data.eps = _eps_efectiva
                self._eps_alerta_actual = _eps_alerta
        except Exception as _e_eps:
            logger.debug(f"[EPS-CORREGIDA] no aplicada: {_e_eps}")

        # 30-09-2026 (revisión del caso 5, POSITIVA): a una ARL no se le sirven
        # ejemplos del régimen de salud. La pantalla de análisis no los manda
        # desde el 05-08 (`analizar._obtener_few_shots`); el lote
        # (/glosas/generar-lote) sí los mandaba, sacados del mismo banco (la
        # CO-G01 del plan de beneficios). Se quitan aquí, para todos los que
        # llamen, ya con la entidad corregida. La pista del gestor se queda.
        if few_shots:
            from app.services.glosa_ia_prompts import (
                habla_del_regimen_de_salud,
                regimen_es_arl,
                regimen_propio,
            )

            if regimen_es_arl(str(data.eps or ""), texto_base, fecha_hecho=_fecha_servicio):
                logger.info("[FEW-SHOT] ARL: los ejemplos del régimen de salud no se usan")
                few_shots = [hint_gestor] if hint_gestor else []
            # 30-09-2026 (batería de prueba, B07, B08 y B32): a un régimen
            # propio (Dispensario, FOMAG, PPL, Policía) no le sirven los que
            # razonan con el plan de beneficios de las EPS. Los demás se quedan,
            # y la pista del gestor también.
            elif regimen_propio(str(data.eps or ""), texto_base, fecha_hecho=_fecha_servicio):
                _antes_fs = len(few_shots)
                few_shots = [
                    f
                    for f in few_shots
                    if (hint_gestor and f == hint_gestor) or not habla_del_regimen_de_salud(f)
                ]
                if len(few_shots) != _antes_fs:
                    logger.info(
                        f"[FEW-SHOT] régimen propio: {_antes_fs - len(few_shots)} ejemplo(s) "
                        "del plan de beneficios de las EPS no se usan"
                    )

        # Mejora #3: flag de salida estructurada, leído una vez. Gobierna
        # tanto la inyección al prompt (abajo) como el parseo/validación
        # post-LLM. OFF (default) → todo el camino estructurado es inerte.
        _flag_campos = False
        try:
            from app.core.config import get_settings as _get_settings_ce

            _flag_campos = bool(_get_settings_ce().glosa_campos_estructurados)
        except Exception:
            _flag_campos = False

        codigos_detectados = self._extraer_codigos_glosa(texto_base)
        codigo_det = codigos_detectados[0] if codigos_detectados else "N/A"

        # Sub-conceptos de la glosa (varias objeciones bajo UN solo código).
        # Se detectan ACÁ, antes de elegir el camino, y no dentro de la rama
        # de IA como estaban hasta el 05-08-2026: por vivir allá, el aviso
        # de «conceptos sin responder» nunca aparecía en los caminos de
        # texto fijo — justo donde más falta hacía. La glosa que lo destapó
        # traía cuatro objeciones (habitación cobrada como suite, insumos no
        # pactados, oxígeno por hora en vez de por día, días sin
        # autorización) y se respondió una sola.
        self._subconceptos_actuales = []
        try:
            from app.services.subconceptos_glosa import detectar_subconceptos

            _sc_det = detectar_subconceptos(texto_base)
            if len(_sc_det) >= 2:
                self._subconceptos_actuales = _sc_det
                logger.info(
                    f"[SUBCONCEPTOS] {len(_sc_det)} conceptos distintos bajo "
                    f"{len(codigos_detectados) or 1} código(s)"
                )
        except Exception as _e_sc_pre:
            logger.debug(f"[SUBCONCEPTOS] no detectados: {_e_sc_pre}")
        if len(codigos_detectados) > 1:
            # Multi-código (jun-2026): antes se procesaba SOLO el primero y
            # el dictamen mezclaba familias sin declararlas. Con el flag ON
            # (default) cada código adicional recibe su propia sección de
            # argumentación — ver bloque "un dictamen por código" más abajo,
            # tras ensamblar el dictamen del principal.
            from app.services.multi_codigo import (
                MAX_CODIGOS_DICTAMEN,
                multi_codigo_habilitado,
            )

            if multi_codigo_habilitado():
                logger.info(
                    f"Multi-código detectado ({len(codigos_detectados)}): {codigos_detectados}. "
                    f"Se procesarán todos con un dictamen por código "
                    f"(máx {MAX_CODIGOS_DICTAMEN}; principal: {codigo_det})."
                )
            else:
                logger.warning(
                    f"Multi-código detectado ({len(codigos_detectados)}): {codigos_detectados}. "
                    f"Se procesa solo el primero ({codigo_det}) — MULTI_CODIGO_DICTAMENES=0."
                )
        prefijo = codigo_det[:2] if codigo_det and codigo_det != "N/A" else "XX"
        valor_raw = self._extraer_valor(texto_base)
        # 30-09-2026 (caso 2 de la prueba del auditor) — CADA CAUSAL CON SU
        # VALOR. Con varios «Valor objetado», `_extraer_valor` se queda con el
        # mayor, que en los sub-conceptos es el total. En una glosa TA0801 por
        # $96.000 y SO0801 por $384.000, el escrito del TA0801 salió discutiendo
        # $384.000 y el cuadro de tarifa concluyó sobre esa cifra. Cuando el
        # reparto por código es seguro (`multi_codigo.valores_por_codigo`: cada
        # monto en el tramo de su código y, si hay total declarado, cuadrando),
        # el escrito del código principal lleva el suyo. El valor de la glosa
        # entera sigue como antes para el registro (`valor_objetado_glosa`).
        valor_de_la_glosa = valor_raw
        if len(codigos_detectados) > 1:
            try:
                from app.services.multi_codigo import valores_por_codigo

                _propio = valores_por_codigo(texto_base, codigos_detectados).get(codigo_det)
                if _propio and _propio != valor_raw:
                    logger.info(
                        f"[VALOR-POR-CODIGO] {codigo_det}: {_propio} (la glosa entera: "
                        f"{valor_de_la_glosa})"
                    )
                    valor_raw = _propio
            except Exception as _e_rep:
                logger.debug(f"[VALOR-POR-CODIGO] no aplicado: {_e_rep}")

        # 06-10-2026 (HUS0000468334, GL-4373) — SIN GLOSA NO HAY DICTAMEN. Ver
        # `concepto_sin_glosa`: no se llama a la IA y no se guarda nada.
        if concepto_sin_glosa(texto_base, codigo_det, valor_raw):
            logger.warning(
                f"[CONCEPTO-SIN-GLOSA] factura {getattr(data, 'numero_factura', '')}: "
                "el concepto no trae la glosa de la entidad; no se generó dictamen"
            )
            raise GlosaSinDatosError(MENSAJE_CONCEPTO_SIN_GLOSA)

        msg_tiempo, color_tiempo, dias = "Fechas no ingresadas", "bg-slate-500", 0
        _ext_texto_det = None  # Ronda 32: extemporaneidad INFERIDA del texto
        # Aceptación parcial declarada por el propio hospital en el texto
        # pegado (05-08-2026). Señal para avisar, nunca para mover plata.
        _acept_ips_det = 0.0
        if data.fecha_radicacion and data.fecha_recepcion:
            try:
                dias_calc = self._calcular_dias_habiles(
                    str(data.fecha_radicacion), str(data.fecha_recepcion)
                )
                if dias_calc is None:
                    # Fechas presentes pero imparseables: NO clasificar como
                    # "DENTRO DE TÉRMINOS" (antes dias=0 silencioso perdía la
                    # defensa RE9502 por extemporaneidad). El gestor debe
                    # verificar las fechas. Auditoría jun-2026, P1 #5.
                    msg_tiempo = "FECHAS NO VÁLIDAS — VERIFICAR RADICACIÓN/RECEPCIÓN"
                    color_tiempo = "bg-amber-500"
                else:
                    dias = dias_calc
                    # PLAZO LEGAL: 20 días hábiles para que la EPS formule glosa (Art. 57 Ley 1438/2011 + Dec. 4747/2007)
                    es_extemporanea = dias > DIAS_HABILES_LIMITE_EXTEMPORANEA
                    msg_tiempo = (
                        f"EXTEMPORÁNEA ({dias} DÍAS HÁBILES - LÍMITE: {DIAS_HABILES_LIMITE_EXTEMPORANEA})"
                        if es_extemporanea
                        else f"DENTRO DE TÉRMINOS ({dias} DÍAS HÁBILES)"
                    )
                    color_tiempo = "bg-red-600" if es_extemporanea else "bg-emerald-500"
            except Exception as e:
                logger.error(f"Error fechas: {e}")
        else:
            # Ronda 32 (22-jul-2026, caso 3 de las pruebas): el formulario
            # venía sin fechas pero el TEXTO de la glosa las traía (factura
            # 02/04/2026, glosa 28/05/2026 ≈ 38 hábiles) y el motor perdió
            # el argumento de extemporaneidad. Fallback conservador: leer
            # SOLO fechas etiquetadas del texto. La señal es INFERIDA → NO
            # reemplaza el dictamen de fondo (eso queda reservado a fechas
            # confirmadas del formulario, `dias` sigue en 0): badge ámbar +
            # sección adicional de extemporaneidad al final del dictamen.
            try:
                from app.services.extemporaneidad_texto import (
                    detectar_extemporaneidad_en_texto,
                )

                _ext_texto_det = detectar_extemporaneidad_en_texto(texto_base)
            except Exception as _e_ext_txt:
                logger.debug(f"[EXT-TEXTO] detección no aplicada: {_e_ext_txt}")
            if _ext_texto_det and _ext_texto_det["es_extemporanea"]:
                msg_tiempo = (
                    f"POSIBLE EXTEMPORÁNEA ({_ext_texto_det['dias_habiles']} DÍAS "
                    "HÁBILES SEGÚN FECHAS DEL TEXTO — VERIFICAR)"
                )
                color_tiempo = "bg-amber-500"
                logger.info(
                    "[EXT-TEXTO] posible extemporaneidad inferida del texto: "
                    f"{_ext_texto_det['fecha_inicio']} → {_ext_texto_det['fecha_glosa']} "
                    f"= {_ext_texto_det['dias_habiles']} hábiles "
                    f"({_ext_texto_det['etiqueta_inicio']} / {_ext_texto_det['etiqueta_glosa']})"
                )
            else:
                _ext_texto_det = None  # dentro de términos o sin señal → nada

        # Lo que el hospital declara aceptar dentro del propio texto de la
        # glosa. Se lee SIEMPRE (no solo en el camino de la extemporaneidad).
        try:
            from app.utils.moneda import parse_valor_cop as _pvc_det
            from app.utils.parsers_glosa import extraer_aceptacion_ips

            _vobj_det = 0.0
            try:
                _vobj_det = _pvc_det(valor_raw)
            except Exception:
                _vobj_det = 0.0
            _acept_ips_det = extraer_aceptacion_ips(texto_base, _vobj_det)
        except Exception as _e_ap_det:
            logger.debug(f"[ACEPTACION-TEXTO] detección no aplicada: {_e_ap_det}")

        # CORRECCIÓN: inicializar tipo_glosa antes de usarlo para evitar UnboundLocalError
        tipo_glosa = self._determinar_tipo_glosa(prefijo, texto_base)

        es_extemporanea = dias > DIAS_HABILES_LIMITE_EXTEMPORANEA
        # Ciclo de vida de la glosa (Caso J y regresión Caso Q, 02-09-2026).
        # Clasificar la etapa procesal —INICIAL / RATIFICACION / CONCILIACION—
        # para avisar al gestor con un badge y ajustar la defensa procesal.
        _etapa_procesal = _rcf.clasificar_etapa_procesal(
            texto_base, str(getattr(data, "etapa", "") or "")
        )
        # RUTEO A LA RATIFICACIÓN. «MANTIENE GLOSA», «se ratifica», «segunda
        # instancia», «respuesta a conciliación» tienen que ir por la vía de
        # ratificada (sostener la respuesta + exigir conciliación), NO tratarse
        # como una glosa inicial de soportes. El Caso Q (SO0601 «MANTIENE
        # GLOSA. EL HOSPITAL RESPONDIÓ FUERA DE TÉRMINOS») se respondía como si
        # faltaran fotocopias. La ÚNICA excepción es la ratificación
        # EXTEMPORÁNEA DE LA ENTIDAD: cuando las fechas radicación → recepción
        # de la ratificación exceden el término, esa defensa de TIEMPO es la
        # más fuerte y va al motor (caso SO0601 con fechas). Sin fechas que lo
        # prueben, una ratificación es una ratificación.
        _ratif_extemporanea = False
        try:
            _fx_rat = detectar_fechas_en_texto(texto_base)
            _fr_rat = _fx_rat.get("fecha_radicacion")
            _frat_rat = _fx_rat.get("fecha_ratificacion")
            if _fr_rat and _frat_rat:
                _dr_rat = self._calcular_dias_habiles(_fr_rat, _frat_rat)
                _ratif_extemporanea = (
                    _dr_rat is not None and _dr_rat > DIAS_HABILES_LIMITE_RATIFICACION
                )
        except Exception as _e_re:
            logger.debug(f"[RATIF-EXTEMP] no evaluada: {_e_re}")
        es_ratificacion = "RATIF" in str(data.etapa).upper() or (
            _etapa_procesal != "INICIAL" and not _ratif_extemporanea
        )
        tiene_pdf = bool(contexto_pdf and len(contexto_pdf.strip()) > 0)
        es_urgencia = "URGENCIA" in texto_base or "URGENTE" in texto_base
        # Es tarifa SOLO si el prefijo del código es TA. FA=facturación,
        # SO=soportes, AU=autorización, CO=cobertura, etc. NO inferir
        # "tarifa" del texto libre porque genera falsos positivos (ej.
        # FA0801 cuyo motivo menciona "valores pactados" pero NO es TA).
        es_tarifa = prefijo == "TA"

        eps_key = str(data.eps).upper().replace(" / SIN DEFINIR", "").strip()
        # 16-09-2026 — EL DEFECTO MÁS CARO DEL CARGUE DEL 16-09.
        #
        # Esta línea leía SOLO `contratos_db`. Si la tabla de contratos del PC
        # no tiene cargado al pagador, `tiene_contrato` sale en False y la glosa
        # de tarifa se contesta con el texto de «SIN CONTRATO», que afirma:
        #
        #   «NO EXISTE CONTRATO PACTADO ENTRE LAS PARTES … POR LO QUE LA
        #    FACTURACIÓN SE REALIZÓ BAJO TARIFA SOAT PLENA»
        #
        # Salió 2.785 veces a COOSALUD en el cargue del 16-09. Y la malla
        # contractual del propio proyecto tiene DOS contratos de COOSALUD
        # vigentes —68001S00060339-24 y 68001C00060340-24—, los dos a
        # **SOAT −15%**. O sea que el escrito le estaba diciendo a COOSALUD, por
        # escrito, que facturó a SOAT pleno cuando lo pactado era SOAT −15%:
        # eso no es una defensa, es la confesión de la glosa que le pusieron
        # («mayor valor cobrado»). La entidad sólo tiene que leerlo y ratificar.
        #
        # La malla es fuente de verdad del proyecto igual que la tabla, y no
        # depende de que alguien haya cargado un Excel en ese PC. Basta con que
        # UNA de las dos conozca el contrato para no negarlo.
        #
        # La fecha del servicio se calculó al empezar el análisis
        # (`_fecha_servicio`, 25-09-2026).
        tiene_contrato = eps_key in (contratos_db or {}) or _la_malla_conoce_contrato(
            eps_key, _fecha_servicio
        )

        argumento_fijo = None
        # Casos F, I, L, M, O (02-09-2026) — CONTRADICCIONES QUE EL MODELO NO
        # DEBE «RAZONAR». La glosa trae en su propio texto un hecho que decide
        # la respuesta: glosado $0 (informativa), incompatibilidad clínica
        # (parto en hombre), fechas invertidas (alta antes del ingreso), tope
        # SOAT no agotado con matemática correcta, u objeción de soportes bajo
        # un código de tarifa. Python decide el dictamen; se aplica más abajo,
        # con prioridad sobre las ramas de tarifa pero por debajo de la
        # extemporaneidad y la ratificación (que ganan por plazo/etapa).
        _forzado = None
        _modo_pre = (getattr(data, "modo_respuesta", None) or "defender").lower()
        if _modo_pre == "defender" and not es_ratificacion and not es_extemporanea:
            try:
                _forzado = _rcf.dictamen_forzado_por_contradiccion(
                    texto_base, prefijo, codigo_det, valor_raw, str(data.eps or "")
                )
            except Exception as _e_fz:
                logger.debug(f"[FORZADO] no evaluado: {_e_fz}")
        # 29-09-2026 (GL-4675) — LA FACTURA DE COMPRA DEL DISPENSARIO SE
        # CONTESTA CON EL TEXTO DEL 17-09, Y LO ESCRIBE EL MOTOR.
        # La microguía FMQ6276 de la HUS0000541440 («NO SE EVIDENCIA FRA DE
        # COMPRA Y COTIZACION AVALADA POR SANIDAD MILITAR») la contestó la IA:
        # dijo que los dos documentos «HAN SIDO ENTREGADOS EN LOS CATORCE
        # SOPORTES LISTADOS» y salió con 81 % ENVIAR. El texto que gana esa
        # glosa existía desde el 17-09 en el bot RESPONDER_OSTEOSINTESIS, y
        # Yesid decidió el 28-09 que se contesta con él. Con una sola
        # objeción, como el texto fijo de tarifas del Dispensario. Lo que el
        # texto no puede probar solo (el acto de Costos de un FMQ, la cantidad)
        # deja el dictamen NO LISTO, más abajo.
        _fijo_compra = None
        _correcciones_previas: list[str] = []
        if (
            _modo_pre == "defender"
            and not es_ratificacion
            and not es_extemporanea
            and _es_dispensario_medico(eps_key)
            and len(codigos_detectados) <= 1
        ):
            try:
                from app.services.factura_de_compra import le_toca, respuesta_para_el_motor

                if le_toca(texto_base):
                    # Las fechas se leyeron al empezar, junto a `_fecha_del_servicio`
                    # y antes de escribir en `self`: acá no hay `await`.
                    _fijo_compra = respuesta_para_el_motor(
                        texto_base,
                        _fecha_del_anexo,
                        getattr(data, "numero_factura", None),
                        fecha_limite=_fecha_limite,
                    )
            except Exception as _e_fdc:
                # Si esto falla, la glosa vuelve a la IA como antes del 29-09:
                # que quede en el registro, no en silencio.
                logger.warning(f"[FACTURA-DE-COMPRA] no evaluada, escribe la IA: {_e_fdc}")
        # 25-08-2026: con una ASEGURADORA, la ratificación va al motor para que
        # refute el motivo concreto. Con las demás sigue la plantilla del área.
        _rat_al_analisis = es_ratificacion and _ratificada_va_al_analisis(str(data.eps or ""))
        if es_ratificacion and not _rat_al_analisis:
            # 07-10-2026 (decisión de Yesid): en una glosa de tarifa, con la
            # cuenta del motor cuando la tiene comprobada.
            argumento_fijo = _ratificacion_con_la_cuenta(
                texto_base,
                str(codigo_det or ""),
                eps=str(data.eps or ""),
                fecha_servicio=_fecha_servicio,
                info_tarifa=info_tarifa,
                valor_objetado=str(valor_raw or ""),
            )
            tipo_glosa = "RATIFICADA"
        elif _rat_al_analisis:
            tipo_glosa = "RATIFICADA"
            logger.info(
                f"[RATIFICADA-ASEGURADORA] {data.eps} — se analiza el motivo en vez de "
                "usar la plantilla fija (decisión del área, 25-08-2026)."
            )
        elif es_extemporanea:
            argumento_fijo = generar_texto_extemporanea(
                dias,
                str(getattr(data, "fecha_radicacion", "") or ""),
                str(getattr(data, "fecha_recepcion", "") or ""),
            )
            tipo_glosa = "EXTEMPORANEA"
        # Si hay camino forzado (casos F, I, L, M, O), gana él más abajo: acá no
        # se entra, para no anotar en «Revisado» un texto que no va a salir.
        elif _fijo_compra and _fijo_compra.get("argumento") and not _forzado:
            argumento_fijo = _fijo_compra["argumento"]
            tipo_glosa = "SO_FACTURA_DE_COMPRA"
            _correcciones_previas.append(
                "El escrito es el texto del 17-09 para la factura de compra: lo armé con "
                "el código, el valor y la norma de este renglón, sin la IA."
            )
            logger.info(
                f"[FACTURA-DE-COMPRA] {codigo_det}: texto del 17-09 ({_fijo_compra['tipo']})"
            )
        elif (
            es_tarifa
            and _es_dispensario_medico(eps_key)
            and _glosa_es_del_tema_dmbug(texto_base)
            # Y una sola objeción. Con varias, el texto canónico refutaría
            # una y dejaría mudas las demás — y en auditoría callar sobre un
            # concepto equivale a aceptarlo: la EPS descuenta lo no refutado.
            and len(self._subconceptos_actuales) < 2
            # 25-08-2026: y que el servicio esté DENTRO del plazo del
            # contrato. Fuera del plazo el texto canónico afirma algo falso.
            and _dmbug_cubierto_por_el_contrato(_fecha_servicio)
        ):
            # Override institucional (Yesid abr 2026): las glosas TA* del
            # Dispensario Médico Bucaramanga (DMBUG) responden con el texto
            # canónico que cita el contrato 440-DIGSA/DMBUG-2025. NO se
            # llama al motor IA — ahorra tokens y garantiza consistencia
            # jurídica entre todas las glosas de este pagador.
            #
            # 05-08-2026: se acota al TEMA. Antes bastaba con que el código
            # empezara por TA, así que una glosa de habitación cobrada como
            # suite, insumos no pactados y días sin autorización recibió un
            # texto sobre agotamiento presupuestal — y encima por este
            # camino no pasa el Quality Gate, así que nadie lo detectó.
            argumento_fijo = TEXTO_DMBUG_TARIFAS
            # 26-08-2026: si el catálogo del contrato tiene el código, se nombra
            # el ítem con su descripción y su valor. Eso es una prueba; decir
            # «está entre los 7.141» sin más era una generalización.
            try:
                _cups_dmbug = ""
                try:
                    from app.main import _extraer_cups_servicio as _extcups_dm

                    _cups_dmbug = (_extcups_dm(texto_base, "") or ("", ""))[0] or ""
                except Exception:
                    _cups_dmbug = ""
                _item = _item_del_anexo_dmbug(_cups_dmbug or None)
                if _item:
                    argumento_fijo = argumento_fijo.replace(
                        "7.141 ÍTEMS TARIFADOS.",
                        "7.141 ÍTEMS TARIFADOS." + _item,
                    )
                    logger.info(f"[DMBUG-ITEM] anexo probado con el ítem: {_item.strip()[:90]}")
            except Exception as _e_it:
                logger.debug(f"[DMBUG-ITEM] no se pudo nombrar el ítem: {_e_it}")
            # 15-09-2026 — el texto cierra pidiendo «el valor pactado en el
            # Anexo No. 1» sin haber mirado nunca cuánto es. Si resulta ser
            # menos de lo que la entidad ya reconoció, radicar eso es firmarle
            # un descuento al pagador: se avisa y el dictamen no sale a radicar.
            #
            # 08-10-2026 (revisión del cambio del 07-10): el aviso ya no va
            # DENTRO del escrito. Ahí `_suavizar_tono` le quitaba el doble salto
            # y quedaba pegado a la petición, y el papel radicable no podía
            # quitarlo sin llevarse el escrito. Se pega al dictamen con los
            # demás avisos del motor (ver «PIDE-MENOS» más abajo).
            try:
                _menos, _pact, _recon = _pide_menos_de_lo_que_ya_le_pagaron(info_tarifa, texto_base)
                if _menos:
                    _aviso_pide_menos = (
                        "\n\n⚠ EL ESCRITO PIDE MENOS PLATA DE LA QUE LA ENTIDAD YA "
                        f"RECONOCIÓ. El escrito reclama la tarifa del contrato "
                        f"(${_pact:,.0f}) y la entidad ya reconoció ${_recon:,.0f}: "
                        f"radicarlo así le regala ${_recon - _pact:,.0f} en este "
                        "renglón. Revise con el área si la tarifa del anexo es la que "
                        "corresponde antes de responder."
                    )
                    logger.warning(f"[DMBUG-PIDE-MENOS] pactado={_pact} < reconocido={_recon}")
            except Exception as _e_pm:
                logger.debug(f"[DMBUG-PIDE-MENOS] no evaluado: {_e_pm}")
            tipo_glosa = "TA_DMBUG_FIJO"
        elif (
            es_tarifa
            and not tiene_contrato
            and not _es_dispensario_medico(eps_key)
            # 05-08-2026 (OT-003): si el motivo escrito es clínico, el texto
            # fijo de tarifas responde otra pregunta. Caso TA0601 de PPL:
            # "TAC de abdomen no pertinente" contestado con SOAT y UVB. Esas
            # van al motor, que sí lee el motivo y pasa por control de calidad.
            and not _glosa_es_de_pertinencia(texto_base)
        ):
            # La exclusión del Dispensario evita que una glosa TA suya que
            # no calzó con el tema caiga en el OTRO texto fijo ("no hay
            # contrato pactado"), que contradiría al RE9901 de más abajo:
            # con DMBUG el contrato 440 SÍ está vigente.
            # Pasamos texto_base como contexto — si eps_key es "OTRA / SIN DEFINIR",
            # la funcion extrae el nombre real del Excel (ej. COMPAÑIA MUNDIAL DE
            # SEGUROS S.A. SOAT UVB) y lo usa en el texto.
            argumento_fijo = generar_texto_injustificada(
                eps_key,
                codigo_det,
                valor_raw,
                texto_contextual=texto_base,
                fecha_hecho=_fecha_servicio,
            )
            tipo_glosa = "TA_TARIFA"

        # Aplicación del camino forzado (casos F, I, L, M, O). Gana sobre las
        # ramas de tarifa de arriba —por eso va después—, pero no sobre la
        # extemporaneidad ni la ratificación, que ya se descartaron al calcular
        # `_forzado`. El texto lo arma Python; no pasa por la IA.
        if _forzado:
            argumento_fijo = _forzado["arg"]
            tipo_glosa = _forzado["tipo"]
            logger.info(f"[FORZADO] {_forzado['tipo']} ({codigo_det}): {_forzado['nota']}")

        # Modo de respuesta explicito por concepto (Sprint 1):
        # Si el auditor marco "aceptar_total" o "aceptar_parcial", sobreescribe
        # el argumento con la plantilla correspondiente (RE9702 o RE9801).
        # El flujo por defecto "defender" mantiene el comportamiento previo.
        modo_resp = (getattr(data, "modo_respuesta", None) or "defender").lower()
        # 06-10-2026 (decisión de Yesid) — la aceptación parcial, por cualquiera
        # de los dos caminos, va por la IA: defiende la diferencia y el párrafo de
        # la aceptación va arriba (ver `aceptacion_parcial_pedida`).
        _parcial = aceptacion_parcial_pedida(
            modo_resp,
            getattr(data, "valor_aceptado", None),
            getattr(data, "valor_aceptado_parcial", None),
            valor_raw,
        )
        if _parcial:
            modo_resp = "defender"
            logger.info(
                f"[ACEPTACION-PARCIAL] {codigo_det}: se aceptan "
                f"{_pesos_de_la_parcial(_parcial['aceptado'])} y la IA defiende "
                f"{_pesos_de_la_parcial(_parcial['diferencia'])}"
            )
        if modo_resp == "aceptar_total":
            argumento_fijo = generar_texto_aceptacion_total(
                codigo_glosa=codigo_det, valor=valor_raw, servicio=""
            )
            tipo_glosa = "ACEPTADA_TOTAL"
        elif modo_resp == "aceptar_parcial":
            val_obj_num = 0.0
            val_ace_num = float(getattr(data, "valor_aceptado_parcial", 0.0) or 0.0)
            try:
                import re as _rex

                # Remover decimales tipo .00 antes de extraer digitos para
                # que "$100.00" no se convierta en "10000" (concatenacion de
                # "100" + "00"). Los valores del Excel son enteros COP.
                sin_dec = _rex.sub(r"\.\d{1,2}(?=\s|$|[^\d])", "", str(valor_raw))
                numeros = _rex.findall(r"\d+", sin_dec)
                if numeros:
                    val_obj_num = float("".join(numeros))
            except Exception:
                pass
            argumento_fijo = generar_texto_aceptacion_parcial(
                codigo_glosa=codigo_det,
                valor_objetado=val_obj_num,
                valor_aceptado=val_ace_num,
                servicio="",
            )
            tipo_glosa = "ACEPTADA_PARCIAL"

        # Optimización #7: si hay match perfecto de tarifa pactada
        # (DEFENDER_TOTAL con valor_pactado > 0 y facturado ≈ pactado),
        # generar dictamen determinístico SIN llamar al LLM. Ahorra ~8k
        # tokens por glosa. Solo se activa si no hay ya un argumento_fijo
        # (extemporánea/ratificada/aceptada tienen prioridad).
        if argumento_fijo is None and es_tarifa and info_tarifa and info_tarifa.get("encontrada"):
            rec = info_tarifa.get("recomendacion") or {}
            pact = float(info_tarifa.get("valor_pactado_calc") or 0.0)
            fact = float(info_tarifa.get("valor_facturado") or 0.0)
            # Match perfecto: DEFENDER_TOTAL + valor_pactado real + fact ≈ pact
            #
            # 01-10-2026 (aprobado por Yesid): el texto dice «COINCIDE
            # EXACTAMENTE CON LA TARIFA PACTADA», así que va solo con un valor
            # pactado leído del anexo del contrato que regía ese día
            # (`tarifa_pactada_comprobada`), con lo facturado leído —no
            # supuesto igual a lo objetado— y exacto a un peso. Con «SOAT −X %»
            # sin la base del servicio, lo pactado sale de lo mismo que se
            # facturó y «coincidía» siempre; y con el 0,5 % de antes, una
            # factura de $17.080 contra $17.000 «coincidía exactamente». Si no
            # se cumple, contesta la IA y la cuenta la mira el auditor.
            from app.services.generador.tarifas import tarifa_pactada_comprobada

            if (
                rec.get("accion") == "DEFENDER_TOTAL"
                and pact > 0
                and fact > 0
                and not info_tarifa.get("facturado_asumido")
                and abs(fact - pact) <= 1.0
                and tarifa_pactada_comprobada(
                    info_tarifa, eps=str(data.eps or ""), fecha_servicio=_fecha_servicio
                )
            ):
                val_obj_mt = 0.0
                try:
                    import re as _rem

                    sin_dec_m = _rem.sub(r"\.\d{1,2}(?=\s|$|[^\d])", "", str(valor_raw))
                    nums_m = _rem.findall(r"\d+", sin_dec_m)
                    if nums_m:
                        val_obj_mt = float("".join(nums_m))
                except Exception:
                    pass
                argumento_fijo = generar_texto_tarifa_match(
                    codigo_glosa=codigo_det,
                    valor_objetado=val_obj_mt,
                    info_tarifa=info_tarifa,
                )
                tipo_glosa = "TARIFA_MATCH_PERFECTO"
                logger.info(
                    f"[AHORRO-IA] Match perfecto detectado: cups={info_tarifa.get('tarifa', {}).get('codigo_cups')} "
                    f"pactado=${pact:,.0f} facturado=${fact:,.0f} — plantilla fija usada (0 tokens)"
                )

        # Selección RE según Manual Único (Res. 2284/2023) y práctica HUS:
        #   RE9702 → IPS acepta 100%
        #   RE9801 → IPS acepta parcial y subsana
        #   RE9901 → defensa estándar: IPS no acepta y subsana aportando
        #            soporte / referencia contractual. Es el código más
        #            común cuando hay contrato pactado y el HUS defiende
        #            la tarifa contractual.
        #   RE9502 → glosa extemporánea (aceptación tácita Art. 57 Ley 1438)
        #   RE9602 → glosa injustificada al 100% (IPS aporta evidencia
        #            de la injustificación). Aplica cuando NO hay contrato
        #            pactado y la defensa se apoya en SOAT pleno + ausencia
        #            de pacto distinto. Si hay contrato cargado, va RE9901.
        if modo_resp == "aceptar_total":
            cod_res, desc_res = "RE9702", "GLOSA ACEPTADA AL 100% POR EL PRESTADOR"
        elif modo_resp == "aceptar_parcial":
            cod_res, desc_res = "RE9801", "GLOSA ACEPTADA Y SUBSANADA PARCIALMENTE"
        elif es_ratificacion:
            cod_res, desc_res = (
                "RE9901",
                "GLOSA RATIFICADA - SE MANTIENE RESPUESTA INICIAL, SE SOLICITA CONCILIACIÓN",
            )
        elif es_extemporanea:
            cod_res, desc_res = (
                "RE9502",
                "GLOSA NO PROCEDE - ACEPTACIÓN TÁCITA (Art. 57 Ley 1438/2011)",
            )
        elif es_tarifa and _es_dispensario_medico(eps_key):
            # Override DMBUG: contrato 440-DIGSA/DMBUG-2025 está vigente,
            # por lo que la respuesta es RE9901 (defensa con contrato),
            # NO RE9602 (injustificada). Aún si tiene_contrato es False
            # porque el eps_key viene con prefijo U220311.
            cod_res, desc_res = "RE9901", "GLOSA NO ACEPTADA - SUBSANADA EN SU TOTALIDAD"
        elif es_tarifa and not tiene_contrato:
            cod_res, desc_res = (
                "RE9602",
                "GLOSA INJUSTIFICADA - APORTA EVIDENCIA DE INJUSTIFICACIÓN",
            )
        else:
            cod_res, desc_res = "RE9901", "GLOSA NO ACEPTADA - SUBSANADA EN SU TOTALIDAD"

        # El camino forzado (casos F, I, L, M, O) impone su propio código de
        # respuesta: informativa (RE9701), aceptación por error/tope (RE9702) o
        # defensa documental (RE9901). Va después de la cascada para ganarle.
        if _forzado and argumento_fijo == _forzado["arg"]:
            cod_res, desc_res = _forzado["cod"], _forzado["desc"]

        plantilla = obtener_plantilla_por_codigo(codigo_det)
        # 06-08-2026 (OT-012) — la plantilla del código corta el paso a la IA
        # y responde sola. Con una sola objeción está bien: es texto aprobado.
        # Con varias, contesta una y deja mudas las demás, y en auditoría
        # callar sobre un concepto equivale a aceptarlo. Prueba real de
        # MUTUAL SER: "no se evidencia epicrisis, no se aporta hoja de
        # administración de medicamentos, la orden médica no tiene firma
        # legible y el consentimiento informado está incompleto" recibió el
        # texto genérico de soportes, sin contestar ninguna de las cuatro.
        # Misma decisión que ya se tomó con el texto fijo del Dispensario.
        usa_plantilla = plantilla is not None and len(self._subconceptos_actuales) < 2
        # 01-09-2026 (PRUEBA 5) — ¿hay con qué responder? Se decide acá, antes
        # de elegir camino, porque la abstención es un camino más: sin IA.
        #
        # 09-09-2026 — EL CUPS TENÍA QUE ESTAR AQUÍ Y NUNCA LLEGABA.
        # Abajo, `_glosa_sin_elementos` corta en seco cuando hay un CUPS
        # verificado: un servicio identificado ES un elemento, y con él no hay
        # nada de qué abstenerse. Pero el CUPS se extraía 270 líneas más
        # abajo, DENTRO de la rama de la IA —o sea, después de que esta
        # decisión ya estaba tomada— y aquí se leía con `locals().get()`, que
        # devolvía None siempre. El atajo del CUPS nunca se activó.
        #
        # Consecuencia: el motor podía negarse a responder una glosa que sí
        # traía el servicio identificado, y devolver el texto de abstención en
        # vez de una defensa. Se extrae acá, y la rama de la IA reutiliza este
        # valor en vez de volver a calcularlo.
        cups_verificado = ""
        try:
            from app.main import _extraer_cups_servicio as _extcups_pre

            _c_pre, _ = _extcups_pre(texto_base, "")
            cups_verificado = _c_pre or ""
        except Exception as _e_cp:
            # Sin extractor no se bloquea nada: queda vacío y la rama de la IA
            # vuelve a intentarlo con su propio respaldo, como siempre.
            logger.debug(f"[CUPS-PRE] no extraído antes de la abstención: {_e_cp}")

        _abstenerse = False
        try:
            # El formulario también trae evidencia: fechas (con ellas la
            # extemporaneidad SÍ se calcula), una tabla de Excel del
            # expediente, o una decisión ya tomada por el gestor (aceptar,
            # ratificar). Con cualquiera de esas, hay con qué responder.
            # 09-09-2026 — SE QUITÓ `locals().get("tabla_excel")`.
            # No existe ninguna variable local con ese nombre en este método
            # (el texto pegado vive en `data.tabla_excel`, y de ahí sale
            # `texto_base` al principio), así que esa línea devolvía None
            # siempre: era código muerto.
            #
            # Y NO se arregla apuntándola a `data.tabla_excel`: ese campo es
            # obligatorio en el formulario (`min_length=3`), o sea que
            # `_hay_algo_mas` daría True SIEMPRE y la abstención no volvería a
            # activarse nunca. La abstención existe por un caso real —la
            # PRUEBA 5, FA0205: sin evidencia no se llama a la IA— y apagarla
            # sería peor que el defecto.
            #
            # Lo que esa línea quería mirar ya lo mira quien corresponde:
            # `_glosa_sin_elementos(texto_base, …)`, dos renglones abajo, se
            # dedica justamente a decidir si ese texto trae elementos.
            _hay_algo_mas = bool(
                getattr(data, "fecha_radicacion", None)
                or getattr(data, "fecha_recepcion", None)
                or es_ratificacion
                or es_extemporanea
                or modo_resp != "defender"
                or bool(_parcial)
            )
            _abstenerse = (not _hay_algo_mas) and _glosa_sin_elementos(
                texto_base, contexto_pdf or "", cups_verificado
            )
        except Exception as _e_ab:
            logger.debug(f"[ABSTENCION] predicado no evaluado: {_e_ab}")
        arg_limpio = ""
        normas_clave = ""
        modelo_usado = "desconocido"

        # Inicializar variables de decisión IA — pueden ser sobreescritas
        # por texto fijo (mapping abajo) o por XML extraído del LLM.
        accion_ia = ""
        valor_aceptar_ia = 0.0
        valor_defender_ia = 0.0
        # 30-09-2026 (GL-4683) — el aviso de que la IA no tiene ningún soporte
        # del caso. Se arma en la rama de la IA; aquí se deja vacío para que
        # la regla ④ lo pueda consultar siempre.
        _aviso_expediente_vacio = ""

        if argumento_fijo:
            pac_ia = "N/A"
            # Mapeo fijo: el tipo de texto canónico determina la acción.
            _mapa_accion = {
                "RATIFICADA": "DEFENDER_TOTAL",
                "EXTEMPORANEA": "DEFENDER_TOTAL",
                "TARIFA_MATCH_PERFECTO": "DEFENDER_TOTAL",
                "ACEPTADA_TOTAL": "ACEPTAR_TOTAL",
                "ACEPTADA_PARCIAL": "ACEPTAR_PARCIAL",
                # Casos forzados (02-09-2026): la acción la fija _rcf.
                "ACEPTADA_ERROR_FACTURA": "ACEPTAR_TOTAL",
                "ACEPTADA_FECHA_INVERTIDA": "ACEPTAR_TOTAL",
                "ACEPTADA_SOAT_REMANENTE": "ACEPTAR_TOTAL",
                "FA_SOPORTES_FORZADO": "DEFENDER_TOTAL",
                "INFORMATIVA_CERO": "",
                # 29-09-2026: el texto del 17-09 pide el levantamiento total.
                "SO_FACTURA_DE_COMPRA": "DEFENDER_TOTAL",
            }
            accion_ia = _mapa_accion.get(tipo_glosa, "")
            try:
                from app.services.auto_pilot_decision import _parse_valor as _pval_vobj

                _vobj = _pval_vobj(valor_raw)
            except Exception as _e_vobj:
                logger.warning(f"[TEXTO-FIJO] valor objetado ilegible ({valor_raw!r}): {_e_vobj}")
                _vobj = 0.0
            if accion_ia == "DEFENDER_TOTAL":
                valor_defender_ia = _vobj
            elif accion_ia == "ACEPTAR_TOTAL":
                valor_aceptar_ia = _vobj
            # EXTEMPORANEA y ACEPTADA_* usan textos 100% fijos curados por el
            # equipo juridico — NO pasan por _suavizar_tono() porque ese
            # reemplaza frases como "SE EXIGE EL LEVANTAMIENTO" o "CARECE DE
            # TODO SUSTENTO LEGAL" que son intencionales en estos textos.
            # Las ratificadas tampoco deben tocarse (TEXTO_RATIFICADA es fijo).
            _saltar_suavizar = tipo_glosa in (
                "EXTEMPORANEA",
                "RATIFICADA",
                "ACEPTADA_TOTAL",
                "ACEPTADA_PARCIAL",
                "TARIFA_MATCH_PERFECTO",
                # Casos forzados: texto curado en Python, no se retoca.
                "ACEPTADA_ERROR_FACTURA",
                "ACEPTADA_FECHA_INVERTIDA",
                "ACEPTADA_SOAT_REMANENTE",
                "FA_SOPORTES_FORZADO",
                "INFORMATIVA_CERO",
                # El texto del 17-09 (factura de compra) cita entre comillas el
                # art. 21 del Decreto 4747: no se retoca ni una palabra.
                "SO_FACTURA_DE_COMPRA",
            )
            arg_ia = argumento_fijo if _saltar_suavizar else _suavizar_tono(argumento_fijo)
            # Sanitizer: aplicar al camino de texto_fijo para garantizar que
            # ninguna plantilla hardcoded use "injustific*", EXCEPTO cuando el
            # codigo de respuesta es RE9602 (concepto canonico del catalogo).
            arg_ia = limpiar_palabra_injustificado(arg_ia, codigo_respuesta=cod_res)
            # Sanitizer cierre canónico: solo ratificadas/extemporáneas
            # llevan el "...10 días hábiles... mesa de conciliación...
            # CARTERA@HUS.GOV.CO". Cualquier otra defensa lo pierde.
            arg_ia = limpiar_cierre_extemporanea_indebido(
                arg_ia,
                es_ratificacion=es_ratificacion,
                es_extemporanea=es_extemporanea,
                codigo_respuesta=cod_res,
            )
            arg_limpio = arg_ia.replace("<br/>", " ").replace("*", "").replace("\n", " ")
            modelo_usado = "texto_fijo"
            servicio_ia = ""
            contrato_ia = ""
            tarifa_ia = ""
            normas_clave = ""
        elif _abstenerse:
            # 01-09-2026 (PRUEBA 5, FA0205) — SIN EVIDENCIA NO SE LLAMA A LA IA.
            # Ver _glosa_sin_elementos. El texto es fijo: lo único que puede
            # decir un dictamen sin elementos es que no hay elementos.
            pac_ia = "NO IDENTIFICADO"
            arg_ia = ARGUMENTO_ABSTENCION
            arg_limpio = arg_ia
            modelo_usado = "abstencion"
            servicio_ia = ""
            contrato_ia = ""
            tarifa_ia = ""
            normas_clave = ""
            # No existe en el Manual Único un código de «pídame precisión»: la
            # respuesta formal sigue siendo NO ACEPTADA (RE99), pero el rótulo
            # dice lo que de verdad pasa, para que nadie lea «subsanada».
            cod_res, desc_res = (
                "RE9901",
                "GLOSA NO ACEPTADA - OBJECIÓN IMPRECISA: SE SOLICITA A LA ENTIDAD "
                "PRECISAR LOS ELEMENTOS MATERIALES DE LA OBJECIÓN",
            )
            logger.warning(
                f"[ABSTENCION] glosa {codigo_det} sin soportes ni elementos "
                "materiales: no se llama a la IA, dictamen no concluyente"
            )
        elif usa_plantilla:
            pac_ia = "N/A (PLANTILLA)"
            arg_ia = _suavizar_tono(plantilla["plantilla"])
            arg_limpio = arg_ia.replace("<br/>", " ").replace("*", "").replace("\n", " ")
            modelo_usado = "plantilla"
            servicio_ia = ""
            contrato_ia = ""
            tarifa_ia = ""
            normas_clave = ""
        else:
            prefijo = tipo_glosa[:2].upper() if tipo_glosa else "FA"
            # 29-09-2026 — si el texto del 17-09 no se pudo usar (servicio de
            # antes de abril), se dice acá: solo cuando de verdad escribe la IA.
            if _fijo_compra and _fijo_compra.get("nota"):
                _correcciones_previas.append(_fijo_compra["nota"])
            # R59 P3: si el gestor pidió 'auditoria_previa', usamos el
            # prompt neutral que NO redacta dictamen sino diagnóstico.
            # No depende del prefijo — el flujo de auditoría es uniforme
            # para todos los tipos de glosa.
            # La fecha del hecho decide QUÉ contrato aplica. La radicación de
            # la factura es la mejor fecha disponible en el formulario (la
            # atención la precede por días); sin ella, la recepción; sin
            # ninguna, la de ingreso del RIPS del expediente (25-09-2026); sin
            # RIPS, hoy — que era el comportamiento anterior.
            # La nota de «Revisado» cuando salió del RIPS se agrega al armar el
            # resultado, para que salga por todos los caminos.
            _fecha_hecho = _fecha_servicio
            if modo_resp == "auditoria_previa":
                from app.services.glosa_ia_prompts import get_system_prompt_auditoria

                system_prompt = get_system_prompt_auditoria(eps=data.eps, fecha_hecho=_fecha_hecho)
            else:
                system_prompt = get_system_prompt(
                    prefijo=prefijo, eps=data.eps, fecha_hecho=_fecha_hecho
                )
            # Fase 3: inyectar contexto de tarifa oficial si es TA con CUPS
            # conocido. Le da a la IA el valor EXACTO publicado (Res. 124/2026
            # HUS o Circular 047/2025 SOAT) para que arme un dictamen con
            # números duros, no con suposiciones.
            if prefijo == "TA":
                try:
                    # 15-09-2026 (mesa de pruebas, tanda 4). Acá se tomaba el
                    # PRIMER número que se pareciera a un código. En el texto de
                    # FAMISANAR ese número es el radicado de la entidad
                    # (1440278), no el CUPS (740001): el tarifario contestaba
                    # vacío y la IA se quedaba sin cifras justo en una glosa de
                    # tarifa. Ahora se le pregunta al catálogo por todos los
                    # candidatos y se queda con los que existen.
                    from app.services.tarifas_oficiales import (
                        contexto_de_los_cups_del_texto,
                    )

                    ctx_oficial = contexto_de_los_cups_del_texto(texto_base)
                    if ctx_oficial:
                        # 15-09-2026 (tanda 5). Este bloque ya le llegaba a la
                        # IA con la liquidación completa de la cesárea y la IA
                        # la ignoró: el dictamen salió sin una cifra y con el
                        # sello verde. Pedir no alcanzaba; ahora se le dice qué
                        # pasa si no la usa, y una red lo comprueba después
                        # (`_la_liquidacion_calculada_no_aparece`).
                        system_prompt += (
                            "\n\n═══ LA CUENTA YA ESTÁ HECHA — ÚSALA ═══\n"
                            + ctx_oficial
                            + "\n═══════════════════════════════════════\n"
                            "ESTO NO ES OPCIONAL. El dictamen TIENE que escribir "
                            "estas cifras: las UVB, la multiplicación y el total, y "
                            "compararlos con el valor facturado. Un escrito de "
                            "tarifa que no exhibe la cuenta queda BLOQUEADO y no se "
                            "puede radicar, por bien redactado que esté. Repetir el "
                            "valor objetado NO es hacer la cuenta. No inventes "
                            "cifras distintas de estas."
                        )
                except Exception:
                    pass
            # 15-09-2026 (mesa de pruebas, tanda 3) — EL ANEXO DE SOPORTES, PARA
            # ARGUMENTAR Y NO SÓLO PARA PROHIBIR. El Anexo 1 de la Res. 1885 de
            # 2024 entró ayer al motor, pero sólo lo veía la guarda que marca el
            # dictamen cuando la IA jura cumplir una lista que nadie puede leer.
            # La IA seguía sin verla.
            #
            # La glosa #2694 mostró lo que eso cuesta: el Dispensario exigía
            # «factura de compra y cotización avalada por Sanidad Militar» para
            # una microguía de $6.390.700, y ese documento no está en el anexo —
            # no lo está para ningún servicio. Era un soporte adicional, y
            # exigirlo lo prohíbe el artículo 21 del Decreto 4747 de 2007. Ese
            # era el argumento que ganaba la glosa y el motor no lo hizo porque
            # no tenía la lista delante.
            if prefijo == "SO":
                try:
                    from app.services.anexos_soportes import contexto_para_la_ia

                    ctx_anexo = contexto_para_la_ia(
                        texto_base, hay_soportes_adjuntos=bool((contexto_pdf or "").strip())
                    )
                    if ctx_anexo:
                        system_prompt += (
                            "\n\n═══ QUÉ SOPORTES EXIGE LA NORMA ═══\n"
                            + ctx_anexo
                            + "═══════════════════════════════════\n"
                        )
                except Exception as _e_anexo:
                    logger.debug(f"[ANEXO-SOPORTES] no inyectado al prompt: {_e_anexo}")
            # Detectar si es aseguradora SOAT (sin contrato o con contrato UVB)
            # para que el prompt IA agregue obligatoriamente la cita al Manual
            # Tarifario SOAT vigente. Revisa eps + texto_base (por si la EPS
            # es "OTRA / SIN DEFINIR" pero el Excel trae aseguradora real).
            es_asegura_soat = _es_aseguradora_soat(str(data.eps)) or _es_aseguradora_soat(
                texto_base
            )
            # Bug ronda 21 (caso MEDIMÁS da Vinci): _es_aseguradora_soat da
            # True por el keyword " SOAT" presente en "tarifa de SOAT × 0.85",
            # disparando el hint "NO HAY CONTRATO PACTADO → SOAT pleno" aunque
            # la glosa CITE un contrato con factor pactado. Eso indujo el
            # dictamen a negar el contrato y a defender SOAT pleno. Si la glosa
            # cita un CTR-XXXX, NO se inyecta el hint de "sin contrato": en su
            # lugar se instruye defender DENTRO del contrato (respetar el
            # factor pactado y discutir solo el adicional objetado).
            _contrato_en_glosa = _detectar_contrato_citado_en_glosa(texto_base)
            if es_asegura_soat and _contrato_en_glosa:
                hint_contrato_soat = (
                    "\n\n═══════════════════════════════════════════════════════\n"
                    "⚠ TARIFA CON CONTRATO PACTADO (NO afirmar 'sin contrato')\n"
                    f"La glosa cita el contrato {_contrato_en_glosa}. POR TANTO:\n"
                    "1. NO afirmes que 'no existe contrato pactado' ni que rige\n"
                    "   'SOAT pleno en su integridad' — sería negar el contrato\n"
                    "   que la propia EPS invoca (confesión de parte).\n"
                    "2. Reconoce el factor tarifario pactado y defiende SOLO el\n"
                    "   componente objetado (p.ej. el adicional por la tecnología)\n"
                    "   dentro del marco del contrato y su anexo tarifario.\n"
                    "3. Si el adicional está soportado clínicamente, susténtalo\n"
                    "   como prestación necesaria; no como modificación unilateral.\n"
                    "4. Pacta Sunt Servanda (Art. 1602 C.C. / Art. 871 C.Co.):\n"
                    "   ninguna parte modifica la tarifa unilateralmente.\n"
                    "═══════════════════════════════════════════════════════"
                )
                system_prompt = system_prompt + hint_contrato_soat
                logger.info(
                    f"[SOAT-CON-CONTRATO] glosa cita {_contrato_en_glosa} — hint de "
                    "defensa intra-contrato (no 'sin contrato')."
                )
            elif es_asegura_soat:
                nombre_real = _extraer_nombre_entidad_real(texto_base) or str(data.eps)
                # Una ARL no es una aseguradora SOAT: este aviso las mete en
                # la misma bolsa y le ordenaba citar el Art. 177 de la Ley
                # 100 — justo la norma que el bloque ARL prohíbe. El prompt
                # se contradecía a sí mismo y ganaba la orden más concreta
                # (05-08-2026, glosa de POSITIVA por accidente de trabajo).
                from app.services.glosa_ia_prompts import regimen_es_arl as _es_arl_reg

                _es_arl_caso = _es_arl_reg(
                    str(data.eps or ""), texto_base, fecha_hecho=_fecha_servicio
                )
                _punto_3 = (
                    "3. Marco sustantivo: Decreto-Ley 1295/1994, Ley 1562/2012 y\n"
                    "   Ley 776/2002 (riesgos laborales). NO cites Ley 100 ni PBS.\n"
                    if _es_arl_caso
                    else "3. Citar Art. 177 Ley 100/1993 (deber de reconocimiento).\n"
                )
                hint_aseguradora = (
                    "\n\n═══════════════════════════════════════════════════════\n"
                    "⚠ ALERTA CRÍTICA: ASEGURADORA SOAT / ARL / PÓLIZA SIN CONTRATO\n"
                    f"Entidad detectada: {nombre_real}\n"
                    "═══════════════════════════════════════════════════════\n"
                    "Esta entidad paga bajo MANUAL TARIFARIO SOAT VIGENTE. DEBES:\n"
                    "1. Citar EXPLÍCITAMENTE la Resolución 054 de 2026 (vigente,\n"
                    "   tarifas SOAT 2026) y el Decreto 2423 de 1996 (manual base).\n"
                    "2. Argumentar que NO HAY CONTRATO PACTADO, por lo que rige\n"
                    "   SOAT PLENO y no es admisible descontar UVB/UVT sin soporte.\n"
                    f"{_punto_3}"
                    "4. NO aceptar descuentos unilaterales — Art. 871 C.Comercio\n"
                    "   exige consentimiento mutuo para modificar tarifas.\n"
                    "5. Para régimen especial FF.MM./Policía: Decreto 1795/2000.\n"
                    "   Para FOMAG/PPL: Decreto 1398/2020.\n"
                    "6. Usar el nombre EXACTO de la entidad en la respuesta\n"
                    f'   ("{nombre_real}"), no genéricos como "LA ENTIDAD PAGADORA".\n'
                    "═══════════════════════════════════════════════════════"
                )
                system_prompt = system_prompt + hint_aseguradora
                logger.info(f"[ASEGURADORA SOAT] detectada: {nombre_real} — prompt reforzado")
            # 21-08-2026. La plantilla TA-G01 del banco dice «EN AUSENCIA DE
            # CONTRATO BILATERAL FORMAL ENTRE EL HUS Y LA ENTIDAD PAGADORA…» y
            # se le ofrecía a la IA como ejemplo a imitar SIN mirar si el motor
            # ya había encontrado contrato.
            #
            # Resultado, visto por Yesid: el panel de arriba decía «Tarifa
            # pactada encontrada · Contrato S-13-1-03-1-04958», el encabezado
            # del dictamen citaba ese mismo contrato, y el cuerpo negaba que
            # existiera. Ante la EPS eso es regalarle el argumento: si el
            # hospital dice que no hay contrato, no puede después exigir que se
            # respete la tarifa pactada.
            #
            # La plantilla NO se borra: cuando de verdad no hay contrato, esa
            # argumentación del Decreto 2423 Art. 87 es correcta y es la única
            # defensa que hay. Solo se deja de ofrecer cuando sí lo hay.
            if few_shots and _hay_contrato_verificado(info_tarifa):
                antes = len(few_shots)
                few_shots = [e for e in few_shots if not _NIEGA_EL_CONTRATO.search(e or "")]
                if len(few_shots) < antes:
                    logger.info(
                        "[CONTRATO] Se apartaron %d plantilla(s) que niegan el contrato: "
                        "el motor SÍ encontró tarifa pactada para esta glosa",
                        antes - len(few_shots),
                    )
            # 30-09-2026 (aprobado por Yesid, «Tarifas»): y, en una glosa de
            # tarifa, las que el freno de abajo bloquearía por contradecir el
            # contrato de la malla (SOAT pleno, sin contrato, «no ha aportado la
            # tarifa pactada», el art. 87). Lo mismo que el banco
            # (`few_shot_gold.obtener_ejemplos_gold`). La pista del gestor se queda.
            if few_shots and str(codigo_det or "").upper().startswith("TA"):
                try:
                    from app.services.glosa_ia_prompts import get_contrato as _get_ctr_fs

                    _ficha_fs = _get_ctr_fs(str(data.eps or ""), _fecha_servicio)
                    antes = len(few_shots)
                    few_shots = _ejemplos_que_no_contradicen_el_contrato(
                        few_shots, _ficha_fs, hint_gestor, eps=str(data.eps or "")
                    )
                    if len(few_shots) < antes:
                        logger.info(
                            f"[CONTRATO] {antes - len(few_shots)} ejemplo(s) contradicen el "
                            "contrato de la malla y no se usan"
                        )
                except Exception as _e_fs_ctr:
                    logger.debug(f"[CONTRATO] ejemplos no filtrados: {_e_fs_ctr}")

            # 30-09-2026 (aprobado por Yesid, «Plantillas SO sin soportes»): sin
            # ningún soporte a la vista, los ejemplos que afirman que un documento
            # del caso está, se remitió o consta no van (la regla 1 del aviso de
            # expediente vacío, que se arma más abajo con la misma prueba). La
            # pista del gestor se queda.
            if few_shots:
                try:
                    from app.services.anexos_soportes import aviso_de_expediente_vacio
                    from app.services.few_shot_gold import afirma_soportes

                    if aviso_de_expediente_vacio(
                        str(getattr(data, "numero_factura", "") or ""),
                        hay_documentos=bool((contexto_pdf or "").strip())
                        or bool(pdfs_raw_para_multimodal),
                    ):
                        _antes_sop = len(few_shots)
                        few_shots = [
                            e
                            for e in few_shots
                            if (hint_gestor and e == hint_gestor) or not afirma_soportes(e)
                        ]
                        if len(few_shots) < _antes_sop:
                            logger.info(
                                f"[SIN-SOPORTES] {_antes_sop - len(few_shots)} ejemplo(s) que "
                                "afirman soportes no se usan: la factura no tiene ninguno"
                            )
                except Exception as _e_fs_sop:
                    logger.debug(f"[SIN-SOPORTES] ejemplos no filtrados: {_e_fs_sop}")

            # Inyectar few-shots de plantillas gold (si hay) al final del system
            if few_shots:
                bloque_ejemplos = "\n\nEJEMPLOS DE RESPUESTAS GANADORAS PREVIAS (usa el MISMO estilo, tono y nivel de detalle):\n"
                for i, ej in enumerate(few_shots, start=1):
                    # Recortar ejemplos largos para no desbordar ventana
                    ej_corto = ej[:1200] + ("…" if len(ej) > 1200 else "")
                    bloque_ejemplos += f"\n--- EJEMPLO #{i} (respuesta que logró levantar la glosa) ---\n{ej_corto}\n"
                bloque_ejemplos += "\n--- FIN EJEMPLOS ---\n\nGenera una respuesta NUEVA para el caso actual inspirándote en el estilo anterior, adaptando a los datos específicos. No copies literal."
                system_prompt = system_prompt + bloque_ejemplos
                logger.info(f"Prompt enriquecido con {len(few_shots)} plantilla(s) gold")
            # CUPS verificado: extraer SOLO del texto de la glosa (no del PDF
            # que trae números de ingreso/HC/folio que no son CUPS).
            # Ronda 47 fix: aceptar códigos alfanuméricos con sufijos tipo
            # '39147B-18', '372301H', 'FMQ6296', '19914262-04' (CUM medicamentos).
            # Ya se extrajo arriba, antes de decidir la abstención. Solo se
            # reintenta si aquello no dio nada (p. ej. import circular en el
            # arranque), y entonces entra el respaldo de abajo.
            try:
                if not cups_verificado:
                    from app.main import _extraer_cups_servicio as _extcups

                    _c, _ = _extcups(texto_base, "")
                    cups_verificado = _c or ""
            except Exception:
                # Fallback al regex viejo (solo dígitos) — no bloquear si hay
                # un problema de import circular durante startup.
                # Ronda 2 (12-jun-2026, fix #8): el fallback aceptaba fechas
                # ("CUPS 2026-04" de la fecha 2026-04-15) y facturas ("CUPS
                # HUS0000522871") como candidatos — mismas exclusiones del
                # extractor principal vía es_cups_descartable.
                try:
                    from app.services.contexto_contractual_enriquecido import (
                        es_cups_descartable as _cups_desc,
                    )
                except Exception:

                    def _cups_desc(c, t=""):
                        return False

                for _m_cups in re.finditer(
                    r"(?:^|\s|[-·,])\s*([A-Z]{0,3}\d{4,8}[A-Z]?\d{0,2}(?:-\d{1,3})?)\s*(?:[-·,]|\s+[A-ZÁÉÍÓÚÑ])",
                    texto_base,
                ):
                    if not _cups_desc(_m_cups.group(1), texto_base):
                        cups_verificado = _m_cups.group(1)
                        break
                if not cups_verificado:
                    for _m2 in re.finditer(r"\b(\d{5,6}[A-Z]?\d{0,2}(?:-\d{1,3})?)\b", texto_base):
                        if not _cups_desc(_m2.group(1), texto_base):
                            cups_verificado = _m2.group(1)
                            break

            # 26-08-2026 — RESPALDO: el CUPS que DGH ya registró para esta
            # factura. El archivo de recepción no trae la columna, así que sin
            # esto el dictamen se queda sin poder nombrar el servicio. No se
            # inventa nada: es el código que el propio DGH tiene guardado.
            if not cups_verificado:
                _c_dgh, _d_dgh = _cups_desde_dgh(str(getattr(data, "numero_factura", "") or ""))
                if _c_dgh:
                    cups_verificado = _c_dgh
                    logger.info(
                        f"[CUPS-DGH] factura {data.numero_factura}: el texto no traía CUPS; "
                        f"se tomó {_c_dgh} de lo que DGH registró"
                        + (f" ({_d_dgh[:60]})" if _d_dgh else "")
                    )

            # Extraer valor facturado/pactado de info_tarifa cuando esté
            # disponible. Es la única forma fiable de distinguir el
            # FACTURADO ($247.663 ej.) del OBJETADO ($168.563 ej.). Si no
            # hay info_tarifa, ambos quedan en None y el prompt se redacta
            # con el patrón "OBJETA $X" sin mencionar facturado.
            _val_fact_str: Optional[str] = None
            _val_pact_str: Optional[str] = None
            try:
                if info_tarifa and info_tarifa.get("encontrada"):
                    _vf = float(info_tarifa.get("valor_facturado") or 0.0)
                    _vp = float(info_tarifa.get("valor_pactado_calc") or 0.0)
                    if _vf > 0:
                        _val_fact_str = f"${_vf:,.0f}".replace(",", ".")
                    if _vp > 0:
                        _val_pact_str = f"${_vp:,.0f}".replace(",", ".")
            except Exception:
                pass

            # CLAUSULAS LITERALES del contrato firmado con esta EPS — extraidas
            # del PDF via /contratos/extraer-clausulas-pdf. Si la EPS no tiene
            # contrato cargado, devuelve [] y el prompt no agrega bloque.
            _clausulas_contrato = []
            try:
                from app.services.glosa_ia_prompts import get_clausulas_para_glosa

                _clausulas_contrato = get_clausulas_para_glosa(
                    eps=str(data.eps or ""),
                    codigo_glosa=codigo_det,
                    max_clausulas=5,
                )
                if _clausulas_contrato:
                    logger.info(
                        f"[CLAUSULAS-CONTRATO] {len(_clausulas_contrato)} clausulas "
                        f"inyectadas para EPS={data.eps} codigo={codigo_det}"
                    )
            except Exception as _e_cc:
                logger.debug(f"[CLAUSULAS-CONTRATO] no disponibles: {_e_cc}")

            # Mejora #3: si el flag está ON, pedirle a la IA el bloque
            # <CAMPOS_ESTRUCTURADOS> al final (instrucción a nivel system).
            # Concatenación condicional — el SYSTEM_BASE no cambia en OFF.
            if _flag_campos:
                system_prompt = system_prompt + _instruccion_campos_estructurados()

            # 30-09-2026 (GL-4683) — CUANDO NO HAY NINGÚN SOPORTE, SE LE DICE.
            # Sin este dato la regla 2.ter le mandaba escribir que los soportes
            # obran en el expediente institucional, y el escrito salió diciendo
            # que un protocolo que nadie vio «está incluido en los soportes
            # clínicos», encima de la relación que dice que no se encontró el
            # expediente (ver `anexos_soportes.aviso_de_expediente_vacio`). Va
            # antes de la pregunta de la entidad, que tiene que quedar de última.
            try:
                from app.services.anexos_soportes import aviso_de_expediente_vacio

                _aviso_expediente_vacio = aviso_de_expediente_vacio(
                    str(getattr(data, "numero_factura", "") or ""),
                    hay_documentos=bool((contexto_pdf or "").strip())
                    or bool(pdfs_raw_para_multimodal),
                )
                if _aviso_expediente_vacio:
                    system_prompt = system_prompt + "\n\n" + _aviso_expediente_vacio
                    logger.info(
                        f"[SIN-SOPORTES] factura {data.numero_factura}: el servidor no tiene "
                        "ningún soporte y no se adjuntó nada; la IA lo sabe"
                    )
            except Exception as _e_vac:
                logger.debug(f"[SIN-SOPORTES] aviso no inyectado: {_e_vac}")

            # 15-09-2026 — LO ÚLTIMO QUE LEE LA IA ES LA PREGUNTA. Señalado por el
            # auditor sobre la glosa del traslado en ambulancia: la entidad pedía
            # «la resolución interna de tarifas» y el dictamen salió con 196
            # palabras, siete resoluciones, tres menciones a la historia clínica
            # —que nadie nombró— y CERO menciones al traslado, a la ambulancia o a
            # las tarifas. El motor contestaba al TIPO de glosa, no a LA glosa.
            #
            # Va de últimas a propósito: es lo que tiene que quedar más fresco
            # cuando el modelo empieza a escribir. Y no interpreta nada — le
            # repite a la IA las palabras de la propia entidad.
            try:
                from app.services.lo_que_pide_la_entidad import (
                    instruccion_para_la_ia,
                    lo_que_echa_de_menos,
                )

                _reclamo = lo_que_echa_de_menos(texto_base)
                if _reclamo:
                    system_prompt = system_prompt + "\n\n" + instruccion_para_la_ia(_reclamo)
                    logger.info(f"[LO-QUE-PIDEN] la entidad reclama: «{_reclamo['objeto'][:80]}»")
            except Exception as _e_rec:
                logger.debug(f"[LO-QUE-PIDEN] no inyectado: {_e_rec}")

            # 16-09-2026 — EL SOPORTE QUE LE PIDEN, CON NOMBRE Y APELLIDO.
            # El motor ya cruzaba «lo que la causal exige» contra «lo que hay
            # en el expediente», pero lo hacía DESPUÉS de que la IA escribiera,
            # sólo para pintar el panel. La IA nunca veía ese cruce: por eso el
            # concepto de $4.638.000 de la factura HUS0000549506 contestó una
            # glosa por ausencia de epicrisis con una lista genérica de nueve
            # soportes, teniendo EPI_900006037_HUS549506.pdf en el expediente.
            try:
                from app.services.anexos_soportes import el_soporte_que_piden_y_donde_esta

                _donde = el_soporte_que_piden_y_donde_esta(
                    codigo_det, str(getattr(data, "numero_factura", "") or "")
                )
                if _donde:
                    system_prompt = system_prompt + "\n\n" + _donde
                    logger.info(f"[SOPORTE-CON-NOMBRE] {codigo_det}: el archivo va en el prompt")
            except Exception as _e_sop:
                logger.debug(f"[SOPORTE-CON-NOMBRE] no inyectado: {_e_sop}")

            user_prompt = build_user_prompt(
                texto_glosa=texto_base,
                contexto_pdf=contexto_pdf,
                codigo=codigo_det,
                eps=data.eps,
                numero_factura=data.numero_factura,
                numero_radicado=data.numero_radicado,
                dias_habiles=dias,
                es_extemporanea=es_extemporanea,
                cups_verificado=cups_verificado or None,
                valor_objetado=valor_raw,
                valor_facturado=_val_fact_str,
                valor_pactado=_val_pact_str,
                tono=getattr(data, "tono", "conciliador") or "conciliador",
                clausulas_contrato=_clausulas_contrato,
                fecha_hecho=_fecha_hecho,
                es_ratificacion=es_ratificacion,
                sin_soportes=bool(_aviso_expediente_vacio),
            )
            # 06-10-2026 (HUS0000538275; decisiones de Yesid) — dos datos que le
            # faltaban a la IA, no redes: cuánto aceptó el auditor, y qué es el
            # servicio glosado cuando es material quirúrgico.
            if _parcial:
                user_prompt = bloque_aceptacion_parcial(codigo_det, _parcial) + user_prompt
            _dato_material = bloque_dato_del_material(texto_base)
            if _dato_material:
                user_prompt = user_prompt + _dato_material

            # ── Concepto×concepto (jun-2026) ──
            # Si la glosa objeta VARIOS conceptos bajo UN solo código (caso
            # SALUD TOTAL: TMS no-PBS + 22 días + autorización + sanción +
            # acompañamiento), inyectamos una instrucción que fuerza refutar
            # CADA uno por separado. En auditoría, callar sobre un concepto
            # equivale a aceptarlo → la EPS descuenta lo no refutado. Los
            # sub-conceptos detectados se guardan para post-validar al final.
            try:
                from app.services.subconceptos_glosa import (
                    bloque_subconceptos_para_prompt,
                )

                # Ya detectados arriba, antes de elegir el camino.
                _subconceptos = self._subconceptos_actuales
                if len(_subconceptos) >= 2:
                    _bloque_sc = bloque_subconceptos_para_prompt(_subconceptos)
                    if _bloque_sc:
                        user_prompt = user_prompt + _bloque_sc
                        logger.info(
                            f"[SUBCONCEPTOS] {len(_subconceptos)} conceptos en la "
                            f"glosa (1 código) → instrucción de refutación por "
                            f"cada uno inyectada."
                        )
            except Exception as _e_sc:
                logger.debug(f"[SUBCONCEPTOS] no inyectados: {_e_sc}")

            # Mejora #3: si el flag está ON, inyectar al user prompt los
            # valores DETERMINISTAS (EPS efectiva, contrato del catálogo,
            # sub-conceptos) para que la IA los CONFIRME en el JSON en vez de
            # re-derivarlos y arriesgarse a alucinar.
            if _flag_campos:
                try:
                    _contrato_det_cf = _detectar_contrato_citado_en_glosa(texto_base)
                    _bloque_cf = _bloque_campos_a_confirmar(
                        str(data.eps or ""),
                        _contrato_det_cf,
                        getattr(self, "_subconceptos_actuales", []) or [],
                    )
                    if _bloque_cf:
                        user_prompt = user_prompt + _bloque_cf
                except Exception as _e_cf:
                    logger.debug(f"[CAMPOS-EST] bloque a confirmar no inyectado: {_e_cf}")

            # ── Defensa clínica reforzada (jun-2026) ──
            # Si el caso involucra tecnología de alto costo (Cart-T, da Vinci,
            # implante coclear, TMS, Epicel, Norwood, hemofilia, IRIS/VIH),
            # inyectamos la defensa clínica de referencia con literatura
            # nivel 1A concreta (FDA/NICE/Cochrane/AHA) + el argumento de
            # fondo + normativa. Evita que la IA se quede en "autonomía
            # médica" genérica, que la EPS desestima.
            self._defensa_clinica_actual = None
            try:
                from app.services.defensa_clinica import (
                    bloque_defensa_clinica_para_prompt,
                    detectar_defensa_clinica,
                )

                _def_clin = detectar_defensa_clinica(texto_base)
                if _def_clin:
                    self._defensa_clinica_actual = _def_clin
                    _bloque_dc = bloque_defensa_clinica_para_prompt(texto_base)
                    if _bloque_dc:
                        user_prompt = user_prompt + _bloque_dc
                        logger.info(
                            f"[DEFENSA-CLINICA] '{_def_clin['titulo']}' detectada → "
                            f"evidencia nivel 1A inyectada al prompt."
                        )
            except Exception as _e_dc:
                logger.debug(f"[DEFENSA-CLINICA] no inyectada: {_e_dc}")

            # ═══════════════════════════════════════════════════════════
            #  Etapa procesal (Caso J, 02-09-2026). Si la glosa está en
            #  ratificación o conciliación, el modelo tiene PROHIBIDO
            #  redactar como respuesta inicial: se prepende la instrucción de
            #  sostener la defensa y exigir la mesa de conciliación / escalar a
            #  Supersalud. Va antes del bloque de extemporaneidad para que ese,
            #  si aplica (ratificación tardía), quede de primero.
            # ═══════════════════════════════════════════════════════════
            if _etapa_procesal != "INICIAL":
                _etq = "RATIFICACIÓN" if _etapa_procesal == "RATIFICACION" else "CONCILIACIÓN"
                _bloque_etapa = (
                    "═══════════════ INSTRUCCIÓN PRIORITARIA — ETAPA PROCESAL "
                    "═══════════════\n"
                    f"[ETAPA {_etq} DETECTADA — NO ES UNA GLOSA INICIAL]\n"
                    "Esta objeción ya fue respondida antes y la entidad la sostiene. "
                    "PROHIBIDO redactar como respuesta inicial y PROHIBIDO pedir un simple "
                    "«levantamiento» como el día uno. OBLIGATORIO: mantén y reafirma la "
                    "defensa técnico-jurídica ya presentada en la glosa inicial, y exige de "
                    "forma expresa la programación de la MESA DE CONCILIACIÓN DE AUDITORÍA "
                    "MÉDICA Y/O TÉCNICA entre las partes (Art. 57 de la Ley 1438 de 2011); "
                    "de no lograrse acuerdo, anuncia que el conflicto se elevará ante la "
                    "SUPERINTENDENCIA NACIONAL DE SALUD (Art. 126 de la Ley 1438 de 2011).\n"
                    "DISTINGUE EL MOTIVO: si la objeción es por VENCIMIENTO DE TÉRMINOS "
                    "(una respuesta presentada fuera del plazo de ley) es un asunto de "
                    "TIEMPOS, no de soportes — PROHIBIDO refutarla diciendo que «los "
                    "documentos están presentes en el expediente»: tener los papeles no "
                    "borra que se entregaron tarde. Discútela en el plano procesal (plazos "
                    "y fechas), no documental.\n"
                    "═══════════════════════════════════════════════════════════"
                    "════════════════\n\n"
                )
                user_prompt = _bloque_etapa + user_prompt
                logger.info(
                    f"[ETAPA-PROCESAL] {_etapa_procesal} — bloque de segunda instancia "
                    "prepend al prompt."
                )

            # ═══════════════════════════════════════════════════════════
            #  Extemporaneidad de la RATIFICACIÓN (12-jun-2026, ronda 2 —
            #  fix #5). Evidencia: "Fecha radicación: 2026-03-01. Fecha
            #  recepción ratificación: 2026-05-30" (~62 días hábiles) y el
            #  dictamen ni lo mencionó. El texto_fijo de BD solo cubre la
            #  glosa INICIAL; estas fechas vienen EN EL TEXTO. Si el par
            #  radicación → recepción-de-ratificación excede 30 días
            #  hábiles (Art. 57 Ley 1438/2011), la defensa PROCESAL va
            #  PRIMERO — se inyecta como bloque prioritario al prompt.
            #  NO toca la lógica texto_fijo existente.
            # ═══════════════════════════════════════════════════════════
            try:
                _fechas_txt = detectar_fechas_en_texto(texto_base)
                _f_rad_txt = _fechas_txt.get("fecha_radicacion")
                _f_rat_txt = _fechas_txt.get("fecha_ratificacion")
                if _f_rad_txt and _f_rat_txt:
                    _dias_rat = self._calcular_dias_habiles(_f_rad_txt, _f_rat_txt)
                    if _dias_rat is not None and _dias_rat > DIAS_HABILES_LIMITE_RATIFICACION:
                        # Ronda 7 (16-jun-2026 — fix O): el bloque procesal
                        # también se PREPENDE para que el modelo abra con
                        # la extemporaneidad ANTES del fondo.
                        _bloque_ext = (
                            "═══════════════ INSTRUCCIÓN PRIORITARIA #2 — DEFENSA PROCESAL "
                            "═══════════════\n"
                            "[EXTEMPORANEIDAD DETECTADA — ARGUMENTO PROCESAL OBLIGATORIO]\n"
                            f"La ratificación fue notificada {_dias_rat} días hábiles "
                            f"después de la radicación (radicación {_f_rad_txt} → "
                            f"recepción de la ratificación {_f_rat_txt}), excediendo el "
                            "término del Art. 57 de la Ley 1438 de 2011 (10 días hábiles "
                            "para respuesta).\n\n"
                            "OBLIGATORIO — esta defensa PROCESAL va PRIMERO: abre el "
                            "dictamen invocando la extemporaneidad de la ratificación "
                            "ANTES de cualquier defensa de fondo, y cita las dos fechas "
                            f"textualmente como evidencia ({_f_rad_txt} y {_f_rat_txt}).\n"
                            "═══════════════════════════════════════════════════════════"
                            "════════════════\n\n"
                        )
                        user_prompt = _bloque_ext + user_prompt
                        logger.info(
                            f"[EXTEMP-RATIFICACION] {_dias_rat} días hábiles entre "
                            f"radicación ({_f_rad_txt}) y recepción de ratificación "
                            f"({_f_rat_txt}) — bloque PREPENDIDO al prompt (prioritario #2)."
                        )
            except Exception as _e_ext_rat:
                logger.debug(f"[EXTEMP-RATIFICACION] detector no aplicado: {_e_ext_rat}")

            # ═══════════════════════════════════════════════════════════
            #  Ronda 5 (16-jun-2026) — Citas inducidas por la EPS.
            #  Evidencia caso 3 (Sanitas): la EPS apoyaba la glosa en
            #  "Sentencia C-313 de 2014 que ... 'establece que las IPS
            #  no podrán cobrar servicios complementarios...'" — cita
            #  ATRIBUIDA con texto inventado. El dictamen NI desvirtuó
            #  la cita NI la copió: simplemente la ignoró, argumentando
            #  por el otro lado. El gestor humano queda con la duda. Si
            #  detectamos una cita entrecomillada atribuida a una norma
            #  o sentencia DENTRO del texto de la glosa, inyectamos una
            #  instrucción prioritaria: DESVIRTUARLA EXPLÍCITAMENTE al
            #  inicio del dictamen.
            # ═══════════════════════════════════════════════════════════
            try:
                _citas_eps = _extraer_citas_inducidas_eps(texto_base)
                if _citas_eps:
                    # Ronda 7 (16-jun-2026 — fix O): el bloque iba al FINAL
                    # del prompt y el modelo lo ignoraba (evidencia caso 12
                    # Compensar — NOM-035/ISO 9001 inducidas no desvirtuadas).
                    # Ahora se PREPENDE con encabezado imperativo numerado;
                    # el modelo lo lee ANTES de cualquier otro contexto.
                    bloque_citas = (
                        "═══════════════ INSTRUCCIÓN PRIORITARIA #1 — LEE Y APLICA "
                        "ANTES DE REDACTAR ═══════════════\n"
                        "[CITAS INDUCIDAS POR LA EPS — DESVIRTUAR EN EL PRIMER PÁRRAFO]\n"
                        "La EPS apoya su glosa en citas atribuidas a normas o estándares "
                        "que NO necesariamente existen ni dicen lo que ella afirma. Algunas "
                        "(NOM mexicana, ISO, IEC, IEEE, normas internacionales) NO son "
                        "vinculantes en Colombia. Otras pueden ser sentencias o "
                        "resoluciones inexistentes en el corpus colombiano.\n\n"
                        "OBLIGATORIO — el PRIMER PÁRRAFO del dictamen DEBE:\n"
                        "  (a) Citar TEXTUALMENTE la cita atribuida por la EPS (señalar "
                        "norma y supuesto contenido).\n"
                        "  (b) Desvirtuarla explícitamente — por inexistencia, por no "
                        "aplicabilidad territorial (extranjera), o por tergiversación de "
                        "su texto real.\n"
                        "  (c) Solo después, exponer la defensa de fondo.\n\n"
                        "CITAS DETECTADAS A DESVIRTUAR:\n"
                    )
                    for i, c in enumerate(_citas_eps[:3], 1):
                        bloque_citas += f"  {i}. {c}\n"
                    bloque_citas += (
                        "═══════════════════════════════════════════════════════════════"
                        "════════════════\n\n"
                    )
                    user_prompt = bloque_citas + user_prompt
                    logger.info(
                        f"[CITA-INDUCIDA] {len(_citas_eps)} cita(s) atribuida(s) por la "
                        "EPS PREPENDIDAS al prompt (instrucción prioritaria #1)."
                    )
            except Exception as _e_ci:
                logger.debug(f"[CITA-INDUCIDA] detector no aplicado: {_e_ci}")

            # Multi-agent foundation (env var MULTI_AGENT_HABILITADO=1):
            # ejecuta el Auditor Agent ANTES de la IA principal para
            # producir hallazgos estructurados (JSON con fortalezas,
            # debilidades, soportes faltantes, recomendación). Los
            # inyectamos como bloque adicional al user_prompt para que
            # la IA principal redacte con ese contexto verificado.
            # Si el agente falla (timeout, JSON inválido, etc.), seguimos
            # sin él — nunca rompemos el análisis para el usuario.
            try:
                from app.services.multi_agent import (
                    multi_agent_habilitado,
                    ejecutar_auditor,
                )

                if multi_agent_habilitado() and self.anthropic_key:
                    _audit_result = await ejecutar_auditor(
                        texto_glosa=texto_base,
                        eps=str(data.eps or ""),
                        codigo=codigo_det,
                        contexto_pdf=contexto_pdf,
                        valor_objetado=valor_raw,
                        valor_facturado=_val_fact_str or "",
                        valor_pactado=_val_pact_str or "",
                        api_key=self.anthropic_key,
                        modelo=self.anthropic_model,
                    )
                    if _audit_result and _audit_result.get("json"):
                        import json as _json

                        hallazgos_str = _json.dumps(
                            _audit_result["json"], ensure_ascii=False, indent=2
                        )[:4000]
                        user_prompt += (
                            "\n\n═══ BLOQUE EXTRA: HALLAZGOS DEL AUDITOR PRE-IA ═══\n"
                            "(JSON estructurado producido por el Auditor Agent — "
                            "úsalo para apoyar tu argumentación, citar evidencia y "
                            "decidir el tono. NO repitas el JSON en tu respuesta.)\n\n"
                            f"{hallazgos_str}\n"
                        )
                        logger.info("[MULTI-AGENT] Auditor inyectó hallazgos en el prompt")
            except Exception as _e_ma:
                logger.debug(f"[MULTI-AGENT] Auditor falló: {_e_ma}")

            # Si hay tarifa pactada específica encontrada en el catálogo del
            # cliente (tarifas_contratadas), inyectar los datos reales al
            # user prompt para que la IA NO use el "tarifa genérica del contrato"
            # del get_contrato(). Esto evita incoherencias tipo
            # "contrato dice SOAT -5%" cuando el catálogo carga modalidad
            # PROPIAS con valor fijo $254.500 para este CUPS específico.
            if info_tarifa and info_tarifa.get("encontrada"):
                t = info_tarifa.get("tarifa") or {}
                rec = info_tarifa.get("recomendacion") or {}
                val_pact = info_tarifa.get("valor_pactado_calc") or 0.0
                val_fact = info_tarifa.get("valor_facturado") or 0.0
                val_rec = info_tarifa.get("valor_reconocido") or 0.0
                modalidad_real = t.get("modalidad") or ""
                contrato_real = t.get("contrato_numero") or ""
                cups_real = t.get("codigo_cups") or cups_verificado or ""
                tipo_t = t.get("tipo_tarifa", "VALOR_FIJO")
                if tipo_t == "SOAT_PORCENTAJE":
                    factor_t = float(t.get("factor_ajuste") or 0.0)
                    signo = "+" if factor_t > 0 else ""
                    pact_txt = f"SOAT {signo}{factor_t:.0f}%"
                else:
                    pact_txt = f"${val_pact:,.0f}"
                bloque_tarifa = (
                    "\n═══ BLOQUE EXTRA: TARIFA ESPECÍFICA DEL CUPS (autoritativa) ═══\n"
                    "El catálogo contractual cargado en el sistema tiene el valor\n"
                    f"pactado para este CUPS EXACTO. USA ESTOS DATOS, NO otros:\n"
                    f"  • CUPS contractual : {cups_real}\n"
                    f"  • Modalidad real   : {modalidad_real}\n"
                    f"  • Tarifa pactada   : {pact_txt}\n"
                    f"  • Contrato         : {contrato_real}\n"
                    # Sin cifra no se escribe "$0": el 0 de este motor
                    # significa "no se pudo leer", y ponerlo como dato hacia
                    # que la IA concluyera sola que se facturo por debajo de lo
                    # pactado (ver el dictamen GL-204). Si no hay cifra, se le
                    # dice a la IA que no la hay.
                    + (
                        f"  • Valor facturado HUS: ${val_fact:,.0f}\n"
                        if val_fact > 0
                        else "  • Valor facturado HUS: NO REGISTRADO en el caso\n"
                    )
                    + (
                        f"  • Valor reconocido EPS: ${val_rec:,.0f}\n"
                        if val_rec > 0
                        else "  • Valor reconocido EPS: NO REGISTRADO en el caso\n"
                    )
                    + f"  • Recomendación sistema: {rec.get('titulo', '')}\n\n"
                    + "REGLAS OBLIGATORIAS:\n"
                    "  1. Cita SIEMPRE el contrato y la modalidad REALES del catálogo,\n"
                    "     NO los genéricos de la ficha EPS global.\n"
                    "  2. Si la modalidad contiene 'PROPIA', 'PROPIAS', 'MANUAL HUS',\n"
                    "     'INSTITUCIONAL' o no dice 'SOAT': la tarifa es PROPIA de la\n"
                    "     ESE HUS (Res. 054/2026 + 124/2026 HUS, SMDLV × factor).\n"
                    "     En este caso NO digas 'SOAT/SMLV -20%' ni menciones\n"
                    "     descuento SOAT — es una tarifa propia institucional fija.\n"
                    "  3. Si la modalidad contiene 'SOAT' o 'UVB': cita la Circular\n"
                    "     047/2025 MinSalud + UVB 2026 $12.110.\n"
                    "  4. Usa el VALOR facturado y reconocido EXACTOS de arriba.\n"
                    + (
                        "  5. Si tarifa pactada > valor facturado: la glosa es\n"
                        "     IMPROCEDENTE (facturamos por DEBAJO de lo pactado).\n"
                        if val_fact > 0
                        else "  5. NO digas que se facturó por debajo de lo pactado: el\n"
                        "     valor facturado NO quedó registrado en este caso, así\n"
                        "     que no hay con qué compararlo. Pedí que se aporte la\n"
                        "     cifra en vez de afirmar que la glosa es improcedente.\n"
                    )
                )
                user_prompt = user_prompt + bloque_tarifa

            # ── Homologador CUPS → SOAT (jun-2026) ──
            # En glosas de TARIFA (TA) con un CUPS detectado, inyectamos la
            # homologación OFICIAL CUPS→SOAT (Manual Único Res. 2775 → Manual
            # Tarifario SOAT, 10.024 CUPS). Le da a la IA el/los código(s)
            # SOAT que corresponden al CUPS facturado, para que la defensa
            # tarifaria cite el dato oficial y NO uno inventado. Si la EPS
            # asignó un SOAT distinto, es modificación tarifaria unilateral.
            try:
                _es_ta = (codigo_det or "").upper().startswith("TA") or es_tarifa
                if _es_ta and cups_verificado:
                    from app.services.cups_soat_service import (
                        bloque_homologacion_para_prompt,
                    )

                    _bloque_homolog = bloque_homologacion_para_prompt(cups_verificado)
                    if _bloque_homolog:
                        user_prompt = user_prompt + _bloque_homolog
                        logger.info(
                            f"[CUPS-SOAT] homologación oficial inyectada para "
                            f"CUPS {cups_verificado} (glosa de tarifa)."
                        )
            except Exception as _e_homolog:
                logger.debug(f"[CUPS-SOAT] homologación no inyectada: {_e_homolog}")

            # Ronda 6: agregar bloque multi-agente (Jurídico + Clínico +
            # Tarifario + Conciliador) al user_prompt. Les da a la IA
            # inputs curados por cada especialidad antes de redactar.
            try:
                from app.services.multi_agente import orquestar_dictamen

                _mod_agente = ""
                _fac_agente = 0.0
                _pact_agente = 0.0
                _tipo_t_agente = "VALOR_FIJO"
                _fact_agente = 0.0
                _rec_agente = 0.0
                if info_tarifa and info_tarifa.get("encontrada"):
                    _t = info_tarifa.get("tarifa") or {}
                    _mod_agente = _t.get("modalidad") or ""
                    _fac_agente = float(_t.get("factor_ajuste") or 0.0)
                    _pact_agente = float(info_tarifa.get("valor_pactado_calc") or 0.0)
                    _tipo_t_agente = _t.get("tipo_tarifa", "VALOR_FIJO")
                    _fact_agente = float(info_tarifa.get("valor_facturado") or 0.0)
                    _rec_agente = float(info_tarifa.get("valor_reconocido") or 0.0)
                bloque_agentes = orquestar_dictamen(
                    codigo_glosa=codigo_det,
                    eps=str(data.eps),
                    cups=cups_verificado or "",
                    servicio="",
                    etapa=str(data.etapa or "Inicial"),
                    tono=getattr(data, "tono", "conciliador") or "conciliador",
                    modalidad=_mod_agente,
                    factor_ajuste=_fac_agente,
                    valor_pactado=_pact_agente,
                    tipo_tarifa=_tipo_t_agente,
                    valor_facturado=_fact_agente,
                    valor_reconocido=_rec_agente,
                    # El mismo texto que recibe el prompt: decide si el art.
                    # 168 viene al caso (24-09-2026).
                    texto_glosa=texto_base,
                    fecha_hecho=_fecha_servicio,
                )
                if bloque_agentes:
                    user_prompt = user_prompt + bloque_agentes
            except Exception as _e:
                logger.debug(f"Multi-agente no inyectado (se ignora): {_e}")

            # ═══════════════════════════════════════════════════════════
            #  R-CEREBRO #2: Few-shot dinámico con dictámenes ganadores
            #  Inyecta 1-2 ejemplos GOLD (par eps+código que ya ganaron)
            #  para que el LLM aprenda del estilo que funcionó antes.
            # ═══════════════════════════════════════════════════════════
            _ejemplos_gold: list[dict] = []  # disponibles para detector copia
            try:
                from app.database import SessionLocal
                from app.services.few_shot_gold import (
                    bloque_few_shot_para_prompt,
                    obtener_ejemplos_gold,
                )

                # 05-10-2026 — el año del servicio para el plan de beneficios
                # de las plantillas del banco: el de la primera atención del
                # RIPS, que es el único que lo prueba (la radicación es
                # posterior). Sin él, la plantilla nombra las dos normas.
                _primera_del_rips = (
                    getattr(_rips_servicio, "primera_fecha", None)
                    if _rips_servicio is not None
                    else locals().get("_primera_soat")
                )
                # Con fecha en el formulario (la radicación, que no dice el año
                # del servicio) el RIPS no se había leído. Solo hace falta en
                # cobertura y pertinencia, que son las familias cuyas
                # plantillas nombran el plan de beneficios (revisión del 05-10).
                if (
                    _primera_del_rips is None
                    and _rips_servicio is None
                    and str(codigo_det or "")[:2].upper() in ("CO", "CL")
                ):
                    try:
                        _primera_del_rips = await asyncio.to_thread(_primera_fecha_del_rips, data)
                    except Exception as _e_pr:  # noqa: BLE001 — sin RIPS, las dos normas
                        logger.debug(f"[PLAN-DE-BENEFICIOS] RIPS no leído: {_e_pr}")
                _db_fs = SessionLocal()
                try:
                    _ejemplos_gold = obtener_ejemplos_gold(
                        _db_fs,
                        str(data.eps),
                        codigo_det,
                        texto_glosa=texto_base,
                        fecha_hecho=_fecha_servicio,
                        sin_soportes=bool(_aviso_expediente_vacio),
                        anio_del_servicio=getattr(_primera_del_rips, "year", None),
                    )
                finally:
                    _db_fs.close()
                bloque_fs = bloque_few_shot_para_prompt(
                    _ejemplos_gold,
                    codigo=codigo_det,
                    sin_soportes=bool(_aviso_expediente_vacio),
                )
                if bloque_fs:
                    user_prompt = user_prompt + bloque_fs
            except Exception as _e:
                logger.debug(f"Few-shot Gold no inyectado: {_e}")

            # ═══════════════════════════════════════════════════════════
            #  R-CEREBRO #6: Análisis del motivo EPS — puntos a refutar
            #  Parsea el texto de la glosa para extraer qué dice la EPS
            #  (valor reconocido, descuento, soportes faltantes, etc.)
            #  y pasarle al LLM una checklist explícita de qué atacar.
            # ═══════════════════════════════════════════════════════════
            try:
                from app.services.analizador_motivo_eps import (
                    construir_bloque_motivo_eps,
                )

                bloque_motivo = construir_bloque_motivo_eps(texto_base)
                if bloque_motivo:
                    user_prompt = user_prompt + bloque_motivo
            except Exception as _e:
                logger.debug(f"Análisis motivo EPS no inyectado: {_e}")

            # ═══════════════════════════════════════════════════════════
            #  R-CEREBRO #3: Calibración por dificultad histórica
            #  Si el par tiene tasa ≥70% → tono confiado / si ≤30% →
            #  blindaje reforzado / si en medio → estándar.
            # ═══════════════════════════════════════════════════════════
            try:
                from app.database import SessionLocal
                from app.services.calibracion_dificultad import (
                    construir_bloque_calibracion,
                )

                _db_cal = SessionLocal()
                try:
                    bloque_cal = construir_bloque_calibracion(
                        _db_cal,
                        str(data.eps),
                        codigo_det,
                    )
                finally:
                    _db_cal.close()
                if bloque_cal:
                    user_prompt = user_prompt + bloque_cal
            except Exception as _e:
                logger.debug(f"Calibración no inyectada: {_e}")

            # ═══════════════════════════════════════════════════════════
            #  R-CEREBRO #5: Ruteo dinámico Haiku/Sonnet/Opus + auto-
            #  escalación a Claude para CASOS COMPLEJOS (ronda 16).
            #
            #  Routing en 3 niveles para optimizar costo cuando
            #  primary_ai=anthropic:
            #    HAIKU  — casos simples / valor bajo / sin PDF / glosa
            #             corta. ~20× más barato que Sonnet.
            #    SONNET — caso por defecto.
            #    OPUS   — alta complejidad: valor>=10M + 2+ PDFs.
            #
            #  RONDA 16 (26-jun-2026): además del routing anterior,
            #  cuando primary_ai=groq pero el caso es COMPLEJO (valor
            #  ≥ $50M, multi-PDF, multi-código, o palabras-clave
            #  críticas tipo Cart-T/Norwood/trasplante/hemofilia/
            #  Epicel/recobro/tutela), FORZAMOS Anthropic — Llama 4
            #  Scout aluciona masivamente en estos casos (evidencia:
            #  3 dictamens 26-jun con Bug T/U/Q/B/N detectados). El
            #  override se rutea a Anthropic en _llamar_ia (línea 7427)
            #  bypasseando primary_ai=groq.
            #
            #  RONDA 17 (26-jun-2026): el detector de complejidad fue
            #  EXTRAÍDO a app.services.routing_complejidad para ser
            #  reusable por (a) el router del Quality Gate, (b) las
            #  secciones adicionales de multi-código, (c) refinar_dictamen
            #  desde chat_glosa, y (d) la auto-crítica de R-CEREBRO #1.
            #  Antes solo R-CEREBRO #5 lo aplicaba — los otros caminos
            #  perdían la señal y los casos complejos caían en Llama.
            _modelo_override = None
            _es_complejo_forzar_claude = False
            try:
                # Usa el parser robusto que respeta formato colombiano
                # ("7.700,00" = 7700, no 770000 como hacía el regex viejo).
                # Bug detectado 12-may-2026: Sonnet se activaba para casos de
                # $7.700 porque el parser interpretaba mal los puntos de miles.
                from app.services.auto_pilot_decision import _parse_valor as _pval_route
                from app.services.routing_complejidad import (
                    detectar_complejidad_critica as _detectar,
                )

                _valor_num_route = int(_pval_route(valor_raw)) if valor_raw else 0
                _num_pdfs_route = (contexto_pdf or "").count("═══ DOCUMENTO:")
                _len_glosa_route = len(str(texto_base or ""))
                _len_pdf_route = len(str(contexto_pdf or ""))
                _num_codigos_route = len(codigos_detectados or [])

                _resultado_complej = _detectar(
                    valor=_valor_num_route,
                    num_pdfs=_num_pdfs_route,
                    num_codigos=_num_codigos_route,
                    texto_glosa=texto_base or "",
                    contexto_pdf=contexto_pdf or "",
                )
                _es_complejo_forzar_claude = _resultado_complej.es_complejo

                _saltar_routing = self.primary_ai == "groq" and not _es_complejo_forzar_claude

                if _saltar_routing:
                    logger.info(
                        f"[ROUTING-IA] SKIP — primary_ai={self.primary_ai} y caso simple "
                        f"(valor=${_valor_num_route:,}, pdfs={_num_pdfs_route}, "
                        f"codigos={_num_codigos_route}). Usando Groq como configurado."
                    )
                else:
                    # OPUS: valor alto + multi-PDF (caso ricamente documentado).
                    if _valor_num_route >= 10_000_000 and _num_pdfs_route >= 2:
                        _modelo_override = os.getenv("ANTHROPIC_MODEL_OPUS", "claude-opus-4-7")
                        logger.info(
                            "[ROUTING-IA] OPUS — "
                            f"valor=${_valor_num_route:,} pdfs={_num_pdfs_route}"
                        )
                    # SONNET forzado por complejidad pese a primary_ai=groq.
                    # Las palabras-clave críticas o valores ≥ $50M reventaban
                    # a Llama 4 Scout (rondas 14-15-16: Cart-T, Norwood, VIH).
                    elif _es_complejo_forzar_claude and self.primary_ai == "groq":
                        _modelo_override = self.anthropic_model or "claude-sonnet-5"
                        logger.warning(
                            "[ROUTING-IA] FORZANDO ANTHROPIC — primary_ai=groq pero "
                            f"caso complejo ({', '.join(_resultado_complej.motivos)}). "
                            f"Llama 4 Scout aluciona en estos casos; escalamos a "
                            f"{_modelo_override}."
                        )
                    # HAIKU: caso liviano. Reduce ~75% el costo y conserva
                    # calidad porque el cerebro pre-IA ya hizo el trabajo
                    # duro (auditoría + bloque excedente + checklist).
                    elif (
                        # Auditoría jul-2026: un caso con keyword crítica y
                        # valor bajo caía en Haiku cuando primary_ai=anthropic.
                        not _es_complejo_forzar_claude
                        and _valor_num_route < 500_000
                        and _num_pdfs_route <= 1
                        and _len_pdf_route < 5_000
                        and _len_glosa_route < 800
                    ):
                        _modelo_override = "claude-haiku-4-5-20251001"
                        logger.info(
                            "[ROUTING-IA] HAIKU — caso liviano "
                            f"(valor=${_valor_num_route:,}, "
                            f"pdfs={_num_pdfs_route}, "
                            f"texto={_len_glosa_route}c). "
                            "Ahorro ~75% vs Sonnet."
                        )
            except Exception as _e_route:
                logger.debug(f"[ROUTING-IA] error calculando complejidad: {_e_route}")

            # ═══════════════════════════════════════════════════════════
            #  R-CEREBRO #10: Skip Claude (dictamen directo sin tokens).
            #  Si la pre-auditoría ya da veredicto contundente
            #  (score >= 70, DEFENDER_FUERTE, datos completos, sin
            #  excedente facturado), emitimos el dictamen con plantilla
            #  curada que cumple todas las reglas estructurales.
            #  Costo: $0. Latencia: ~50ms vs ~25s del LLM.
            # ═══════════════════════════════════════════════════════════
            res_ia = None
            modelo_usado = None
            try:
                from app.services.auditor_glosa import auditar
                from app.services.dictamen_directo import (
                    puede_emitir_directo,
                    generar_dictamen_directo,
                )

                _pact_num = 0.0
                _fact_num = 0.0
                if info_tarifa and info_tarifa.get("encontrada"):
                    _pact_num = float(info_tarifa.get("valor_pactado_calc") or 0.0)
                    _fact_num = float(info_tarifa.get("valor_facturado") or 0.0)
                _obj_num = 0.0
                if valor_raw:
                    from app.services.auto_pilot_decision import _parse_valor as _pval_obj

                    _obj_num = _pval_obj(valor_raw)
                _aud = auditar(
                    texto_base or "",
                    eps=str(data.eps),
                    codigo=codigo_det,
                    cups=cups_verificado,
                    tiene_contrato=tiene_contrato,
                    valor_facturado=_fact_num,
                    valor_pactado=_pact_num,
                    valor_objetado=_obj_num,
                    contexto_pdf=contexto_pdf or "",
                    pacto_sin_cifra=_pacto_soat_en_palabras(info_tarifa),
                )
                _num_contrato_real = ""
                try:
                    from app.services.glosa_ia_prompts import get_contrato

                    _ctr = get_contrato(str(data.eps), _fecha_servicio)
                    _num_contrato_real = _ctr.get("numero", "") if _ctr else ""
                except Exception:
                    pass
                # Si hay tarifa exacta del catálogo, usar ese contrato.
                if info_tarifa and info_tarifa.get("encontrada") and info_tarifa.get("tarifa"):
                    _ttar = info_tarifa.get("tarifa")
                    _ctr_cat = getattr(_ttar, "contrato_numero", None) or (
                        _ttar.get("contrato_numero") if isinstance(_ttar, dict) else None
                    )
                    if _ctr_cat:
                        _num_contrato_real = _ctr_cat

                if puede_emitir_directo(
                    _aud,
                    codigo=codigo_det,
                    eps=str(data.eps),
                    cups=cups_verificado,
                    valor_objetado=_obj_num,
                    valor_facturado=_fact_num,
                    valor_pactado=_pact_num,
                    tiene_contrato=tiene_contrato,
                    numero_contrato=_num_contrato_real,
                ):
                    _xml_directo = generar_dictamen_directo(
                        _aud,
                        codigo=codigo_det,
                        eps=str(data.eps),
                        cups=cups_verificado or "",
                        servicio=getattr(data, "servicio_descripcion", "") or "",
                        valor_objetado=_obj_num,
                        valor_facturado=_fact_num,
                        valor_pactado=_pact_num,
                        numero_contrato=_num_contrato_real,
                    )
                    if _xml_directo:
                        res_ia = _xml_directo
                        modelo_usado = "directo_auditor"
                        logger.info(
                            "[SKIP-CLAUDE] Dictamen emitido directamente "
                            f"sin LLM. score={_aud['score_evidencia']} "
                            f"hallazgos={_aud['n_hallazgos_alta']} "
                            f"ahorro=$~0.05 latencia=<100ms"
                        )
            except Exception as _e_dir:
                logger.debug(f"[SKIP-CLAUDE] Falló: {_e_dir}")
                res_ia = None

            # True cuando el dictamen final salió del Quality Gate (que ya
            # post-validó y regeneró hasta 3 veces). En ese caso el bloque
            # R-CEREBRO legacy de más abajo se salta — correr ambos duplicaba
            # hasta 2 llamadas LLM extra por glosa y podía producir veredictos
            # contradictorios (auditoría jun-2026, P1 #3).
            _dictamen_via_qg = False

            # Si NO se emitió directamente, llamar al LLM como siempre.
            if not res_ia:
                # Orden de preferencia para invocar al LLM:
                #   1. Multi-modal: si data.usar_pdf_nativo_soportes=True
                #      Y hay PDFs adjuntos, mandar PDFs binarios a Claude.
                #   2. Tool Use: si env var TOOL_USE_HABILITADO=1, Claude
                #      decide qué herramientas llamar (clausula, tarifa,
                #      norma, precedente).
                #   3. Clásico: prompt monolítico con todo inyectado.
                # Si 1 o 2 fallan, cascada al siguiente nivel; nunca
                # romper el análisis para el usuario final.
                _intento_ok = False

                # Path 1: Multi-modal soportes. La cadena de fallback que
                # PRESERVA los PDFs en cada nivel vive en
                # pdf_fallback_patch.py (parche aplicado al cargar los
                # routers): A=Anthropic PDF nativo → B=Gemini PDF nativo →
                # C=Gemini Vision con imágenes. Ese es el ÚNICO lugar donde
                # Gemini sigue tocando el dictamen — como lector de PDFs
                # escaneados cuando Anthropic falla (decisión jun-2026:
                # Gemini fuera del dictamen de texto; los duplicados B/C
                # inline que vivían aquí se eliminaron porque el parche ya
                # hacía la misma cadena y se reintentaba Gemini dos veces).
                # Si la cadena completa falla, caemos a los paths de texto
                # (Tool Use / clásico) con el contexto OCR ya extraído.
                # Fase 2 Soportes (jul-2026): además del checkbox manual,
                # AUTO-activar PDF nativo cuando el caso ya se enruta a un
                # Claude grande (complejidad crítica / Opus). Los casos
                # simples de Groq/Haiku siguen con texto OCR (ahora 12K).
                try:
                    from app.services.routing_complejidad import (
                        multimodal_auto_activado as _mm_auto_fn,
                    )

                    _mm_auto = _mm_auto_fn(_es_complejo_forzar_claude, _modelo_override)
                except Exception as _e_mma:
                    logger.warning(f"[MULTIMODAL] auto-activación no evaluada: {_e_mma}")
                    _mm_auto = False
                _quiere_multimodal = bool(pdfs_raw_para_multimodal) and (
                    bool(getattr(data, "usar_pdf_nativo_soportes", False)) or _mm_auto
                )
                if _quiere_multimodal and _mm_auto:
                    logger.info(
                        "[MULTIMODAL] AUTO-activado — caso escalado a Claude "
                        f"(override={_modelo_override}, complejo={_es_complejo_forzar_claude})."
                    )
                if _quiere_multimodal:
                    try:
                        res_ia, modelo_usado = await self._llamar_anthropic_multimodal(
                            system_prompt,
                            user_prompt,
                            pdfs_raw_para_multimodal,
                            modelo_override=_modelo_override,
                        )
                        _intento_ok = True
                    except Exception as _e_mm:
                        logger.warning(
                            f"[MULTIMODAL] Cadena PDF agotada: {_e_mm}. Cae a texto plano."
                        )

                # Path 2: Tool Use opt-in vía env var
                if not _intento_ok:
                    try:
                        from app.services.ia_tools import tool_use_habilitado

                        if tool_use_habilitado():
                            try:
                                res_ia, modelo_usado = await self._llamar_anthropic_con_tools(
                                    system_prompt,
                                    user_prompt,
                                    modelo_override=_modelo_override,
                                )
                                _intento_ok = True
                            except Exception as _e_tools:
                                logger.warning(f"[TOOL-USE] Falló, fallback a clásico: {_e_tools}")
                    except Exception:
                        pass

                # Path 3: clásico (con caché + fallback a Groq)
                if not _intento_ok:
                    # Quality Gate: cuando el flag QUALITY_GATE_ENABLED=1 está
                    # activo, el dictamen pasa por pre-val → IA → post-val →
                    # regenerar si falla, en vez del call directo al IA. Cuando
                    # el flag está OFF (default) el comportamiento es idéntico
                    # al de hoy (bit-for-bit) — el path legacy sigue corriendo.
                    # El glosa_id no existe aún (la glosa se persiste DESPUÉS),
                    # por eso el sticky-canary cae al modo random.
                    _qg_resultado = None
                    try:
                        from app.services.quality_gate_adapter import (
                            debe_usar_quality_gate,
                            ejecutar_con_quality_gate,
                            registrar_estadistica_qg,
                        )

                        if debe_usar_quality_gate(glosa_id=None):
                            _proveedores = {
                                p
                                for p, k in [
                                    ("anthropic", self.anthropic_key),
                                    ("groq", self.groq),
                                ]
                                if k
                            }
                            _qg_resultado = await ejecutar_con_quality_gate(
                                servicio=self,
                                eps=str(data.eps),
                                codigo_glosa=codigo_det,
                                valor_objetado=valor_raw,
                                texto_glosa=texto_base,
                                es_ratificacion=es_ratificacion,
                                es_extemporanea=es_extemporanea,
                                system_prompt=system_prompt,
                                user_prompt=user_prompt,
                                glosa_id=None,
                                proveedores_disponibles=_proveedores,
                                # Ronda 17 (26-jun-2026): propagar la señal
                                # de R-CEREBRO #5 al QG. Antes el QG decidía
                                # su propio modelo via su router interno y
                                # ignoraba la complejidad detectada acá —
                                # casos Cart-T/Norwood/$50M+ con
                                # QUALITY_GATE_ENABLED=1 seguían cayendo en
                                # Llama 4 Scout. Ahora el override forza
                                # Anthropic al primer intento del QG.
                                modelo_override_forzado=_modelo_override,
                                contexto_pdf=contexto_pdf or "",
                            )
                            registrar_estadistica_qg(_qg_resultado)
                    except Exception as _qg_err:
                        # Si el QG explota por cualquier razón, caemos al
                        # path legacy. NO debe afectar producción.
                        logger.warning(
                            f"[QG] adapter falló, fallback a _llamar_ia legacy: {_qg_err}"
                        )
                        _qg_resultado = None

                    if _qg_resultado and _qg_resultado.estado == "RECHAZADO_PRE":
                        # Inputs incompletos detectados ANTES de gastar IA.
                        # Devolver mensaje al usuario, no generar dictamen
                        # placebo sobre datos vacíos.
                        raise HTTPException(
                            status_code=400,
                            detail=_qg_resultado.mensaje_usuario
                            or "Inputs incompletos para generar el dictamen.",
                        )

                    if _qg_resultado and _qg_resultado.dictamen_final:
                        # QG produjo dictamen (APROBADO o ESCALAR_HUMANO con
                        # mejor intento). Sintetizamos envelope XML mínimo
                        # para que la extracción downstream funcione igual.
                        _arg_qg = _qg_resultado.dictamen_final
                        res_ia = f"<argumento>{_arg_qg}</argumento>"
                        modelo_usado = _qg_resultado.modelo_final or "qg"
                        # Marcar para que UI/postprocesador sepa que vino del
                        # QG (útil para badge "REVISAR" si ESCALAR_HUMANO).
                        self._qg_estado_actual = _qg_resultado.estado
                        self._qg_score_actual = _qg_resultado.score_final
                        _dictamen_via_qg = True
                    else:
                        # Legacy path — comportamiento de hoy
                        res_ia, modelo_usado = await self._llamar_ia(
                            system_prompt,
                            user_prompt,
                            eps=str(data.eps),
                            codigo=codigo_det,
                            modelo_override=_modelo_override,
                        )

            # ═══════════════════════════════════════════════════════════
            #  R-CEREBRO #1: Validación post-generación con retry
            #  Detecta defectos críticos (frases prohibidas, tags
            #  faltantes, citas legales mal escritas, código no
            #  mencionado, valor no textual). Si los hay, regenera UNA
            #  vez bypaseando el caché con instrucciones específicas
            #  de qué corregir.
            #  Se SALTA cuando el dictamen vino del Quality Gate: el QG
            #  ya post-validó/regeneró (hasta 3 intentos) y duplicar la
            #  validación legacy costaba hasta 2 llamadas LLM extra con
            #  veredictos potencialmente contradictorios.
            # ═══════════════════════════════════════════════════════════
            if not _dictamen_via_qg:
                try:
                    from app.services.detector_copia import (
                        detectar_copia_gold,
                    )
                    from app.services.validador_dictamen import (
                        detectar_defectos_criticos,
                        construir_instruccion_retry,
                        resumen_defectos,
                    )

                    _codigos_extra_val = [cups_verificado] if cups_verificado else []
                    if info_tarifa and info_tarifa.get("encontrada"):
                        _cups_tarifa = (info_tarifa.get("tarifa") or {}).get("codigo_cups")
                        if _cups_tarifa:
                            _codigos_extra_val.append(str(_cups_tarifa))
                    _defectos = detectar_defectos_criticos(
                        res_ia,
                        codigo_glosa=codigo_det,
                        valor_objetado=valor_raw,
                        tiene_contrato=tiene_contrato,
                        valor_facturado=_val_fact_str,
                        es_ratificacion=es_ratificacion,
                        es_extemporanea=es_extemporanea,
                        codigo_respuesta=cod_res,
                        texto_glosa=texto_base,
                        codigos_validos_extra=_codigos_extra_val,
                        evidencia=_evidencia_leida,
                    )
                    # Mejora #7: chequear si el dictamen es copia textual
                    # de algún ejemplo Gold inyectado. Si lo es, eso es un
                    # defecto crítico equivalente y forzamos retry.
                    _copia = None
                    if _ejemplos_gold:
                        try:
                            # Extraer solo el contenido de <argumento>
                            import re as _re_arg

                            _m_arg = _re_arg.search(
                                r"<argumento>(.*?)</argumento>",
                                res_ia or "",
                                _re_arg.DOTALL | _re_arg.IGNORECASE,
                            )
                            _arg_solo = _m_arg.group(1) if _m_arg else (res_ia or "")
                            _copia = detectar_copia_gold(
                                _arg_solo,
                                _ejemplos_gold,
                                umbral=0.55,
                            )
                            if _copia:
                                _defectos.append(
                                    {
                                        "regla": "copia_textual_gold",
                                        "mensaje": (
                                            f"El dictamen es {_copia['similitud'] * 100:.0f}% "
                                            "idéntico a un ejemplo Gold."
                                        ),
                                        "sugerencia": (
                                            "Reformula con vocabulario propio. "
                                            "Mantén estructura y normas pero "
                                            "cambia las palabras."
                                        ),
                                    }
                                )
                                logger.warning(
                                    f"[VALIDACION-IA] Copia textual detectada: "
                                    f"{_copia['similitud'] * 100:.0f}% similitud con "
                                    f"ejemplo {_copia['fuente']} #{_copia['ejemplo_id']}"
                                )
                        except Exception as _e_c:
                            logger.debug(f"Detector copia falló: {_e_c}")
                    # 28-09-2026 — la regla ④: en CL con plantilla del banco
                    # HUS, si el escrito no trae la razón clínica, el
                    # reintento la pide (revisión de la sexta corrida).
                    # 30-09-2026 (GL-4683) — salvo sin ningún soporte a la
                    # vista: sin documentos el reintento no puede sacarla, y
                    # su salida de respaldo afirmaría soportes que no hay. El
                    # aviso final de «Revisado» sí sale.
                    try:
                        from app.services.few_shot_gold import (
                            es_modo_plantilla as _modo_plantilla,
                            tiene_razon_clinica as _razon_clinica,
                        )

                        if (
                            str(codigo_det or "").upper().startswith("CL")
                            and not _aviso_expediente_vacio
                            and _modo_plantilla(_ejemplos_gold)
                            and not _razon_clinica(res_ia or "")
                        ):
                            _defectos.append(
                                {
                                    "regla": "falta_razon_clinica",
                                    "mensaje": (
                                        "El escrito copia la plantilla y no trae la razón "
                                        "clínica del servicio (regla ④)."
                                    ),
                                    "sugerencia": (
                                        "Agrega ANTES del cierre un párrafo que empiece "
                                        "«FRENTE A LA GLOSA <código> POR <valor>, …» y diga, "
                                        "según los soportes a la vista (documento, página y "
                                        "fecha), por qué hacía falta el servicio objetado. Si "
                                        "los soportes no traen esa razón, escribe que la "
                                        "pertinencia se sustenta en los soportes clínicos que "
                                        "obran en el expediente."
                                    ),
                                }
                            )
                    except Exception as _e_r4:
                        logger.debug(f"[REGLA-4] no revisada: {_e_r4}")
                    # Heurística de costo: si el ÚNICO defecto es
                    # "demasiado_largo", el retry rara vez mejora (el LLM
                    # vuelve a producir longitud similar) y gastamos
                    # ~$0.05 + ~25s en latencia por nada. Tratamos esa
                    # regla como soft warning y NO disparamos retry.
                    _solo_largo = (
                        len(_defectos) == 1 and _defectos[0].get("regla") == "demasiado_largo"
                    )
                    if _solo_largo:
                        logger.info(
                            "[VALIDACION-IA] Solo demasiado_largo — "
                            "retry omitido para ahorrar tokens (~$0.05). "
                            "Aceptando primera respuesta."
                        )
                    if _defectos and not _solo_largo:
                        logger.warning(
                            f"[VALIDACION-IA] Defectos detectados en primera "
                            f"respuesta: {resumen_defectos(_defectos)}"
                        )
                        instr_retry = construir_instruccion_retry(_defectos)
                        user_retry = user_prompt + instr_retry
                        try:
                            with _grab.rol_de_llamada(_grab.ROL_REINTENTO):
                                res_retry, _modelo_retry = await self._llamar_ia(
                                    system_prompt,
                                    user_retry,
                                    eps=str(data.eps),
                                    codigo=codigo_det,
                                    modelo_override=_modelo_override,
                                    bypass_cache=True,
                                )
                            # Aceptamos la nueva respuesta solo si tiene
                            # MENOS defectos críticos que la primera
                            _defectos_retry = detectar_defectos_criticos(
                                res_retry,
                                codigo_glosa=codigo_det,
                                valor_objetado=valor_raw,
                                tiene_contrato=tiene_contrato,
                                valor_facturado=_val_fact_str,
                                es_ratificacion=es_ratificacion,
                                es_extemporanea=es_extemporanea,
                                codigo_respuesta=cod_res,
                                texto_glosa=texto_base,
                                codigos_validos_extra=_codigos_extra_val,
                                evidencia=_evidencia_leida,
                            )
                            if len(_defectos_retry) < len(_defectos):
                                logger.info(
                                    f"[VALIDACION-IA] Retry mejoró: "
                                    f"{len(_defectos)} → {len(_defectos_retry)} defectos"
                                )
                                res_ia = res_retry
                                modelo_usado = _modelo_retry
                            else:
                                logger.warning(
                                    "[VALIDACION-IA] Retry no mejoró — usando primera respuesta"
                                )
                        except Exception as _e:
                            logger.warning(f"Retry IA por validación falló: {_e}")
                except Exception as _e:
                    logger.debug(f"Validación post-gen no aplicada: {_e}")

            # ═══════════════════════════════════════════════════════════
            #  Mejora #3 (jun-2026) — Salida estructurada incremental.
            #  Si el flag está ON, parsear el bloque <CAMPOS_ESTRUCTURADOS>
            #  ANTES de extraer <argumento>. SIEMPRE borrar el bloque de
            #  res_ia (no-op si no existe) para que jamás contamine el
            #  dictamen radicable. Flag OFF (default) → _campos_llm=None y el
            #  pipeline queda idéntico al actual (degradación elegante).
            # ═══════════════════════════════════════════════════════════
            # Antes de leer cualquier campo: el guion especial de la IA, como
            # guion normal (25-09-2026, GL-4643; ver `_con_guiones_normales`).
            res_ia = _con_guiones_normales(res_ia)
            _campos_llm = None
            _campos_saltar: set[str] = set()
            _campos_finales: dict | None = None
            if _flag_campos:
                try:
                    _campos_llm = _parsear_campos_estructurados(res_ia)
                    if _campos_llm:
                        logger.info(
                            "[CAMPOS-EST] bloque parseado: "
                            f"eps={_campos_llm.get('eps_efectiva')!r} "
                            f"contrato={_campos_llm.get('contrato_citado')!r} "
                            f"clausulas={_campos_llm.get('clausulas_respondidas')} "
                            f"sancion={_campos_llm.get('sancion_rechazada')}"
                        )
                except Exception as _e_ce:
                    logger.debug(f"[CAMPOS-EST] parseo falló: {_e_ce}")
                    _campos_llm = None
            res_ia = _limpiar_bloque_campos_estructurados(res_ia)

            razonamiento = self._xml("razonamiento", res_ia, "")
            if razonamiento:
                logger.info(f"IA razonamiento: {razonamiento[:200]}")

            # 08-09-2026: la IA devolvía «PACIENTE IDENTIFICADO EN EXPEDIENTE» —el
            # texto por defecto que le daba el prompt— sobre facturas SIN
            # expediente, y la cabecera lo mostraba como si se hubiera
            # identificado a alguien. Si no hay nombre, se dice que no lo hay.
            pac_ia = _paciente_honesto(self._xml("paciente", res_ia, "NO IDENTIFICADO"))
            servicio_ia = self._xml("servicio", res_ia, "")
            # Ronda 19 (Bug DD, 30-jun-2026): limpiar el placeholder neutro
            # "el procedimiento/medicamento facturado según historia clínica"
            # cuando la IA lo CONCATENA al nombre real del servicio. Caso
            # real 30-jun: "HOSPITALIZACIÓN PSIQUIÁTRICA CON TMS, el
            # procedimiento facturado según historia clínica". Esa frase es
            # para REEMPLAZAR un CUPS inventado, no para pegarla al servicio
            # que ya está descrito. Si el servicio tiene texto real ANTES del
            # placeholder, quitamos el placeholder.
            #
            # Mejora #3: si el flag está ON y la IA entregó un servicio_objetado
            # estructurado y LIMPIO (sin el placeholder), lo usamos directo —
            # es la respuesta deliberada y confirmada de la IA — y saltamos el
            # limpiador. Si no, pipeline actual sobre el <servicio> crudo. Solo
            # se aplica a este campo AISLADO; los sanitizers del cuerpo
            # narrativo siguen corriendo siempre (defensa en profundidad).
            _serv_est = (_campos_llm or {}).get("servicio_objetado") if _flag_campos else None
            if (
                _serv_est
                and "según historia clínica" not in _serv_est.lower()
                and len(_serv_est.strip()) >= 4
            ):
                servicio_ia = _serv_est.strip()
                _campos_saltar.add("servicio")
            else:
                servicio_ia = _limpiar_placeholder_servicio(servicio_ia)
            # 28-08-2026 — LA CAUSAL NO ES EL NOMBRE DEL SERVICIO.
            # Dictamen GL-134 corrido en el hospital: el recuadro salió con
            # «Servicio objetado: CONSULTA DE PRIMERA VEZ POR OTRAS
            # ESPECIALIDADES MÉDICAS, código SO0102». SO0102 es la causal de
            # la glosa, no el procedimiento.
            # Ayer se puso la red que borra las causales del CUERPO del
            # dictamen, pero este campo NO pasa por ella: la IA lo entrega
            # aparte, en su etiqueta <servicio>, y el recuadro se arma después.
            # Escribir la regla no era el trabajo; el trabajo era comprobar que
            # llegara a los dos sitios.
            _servicio_antes_de_la_causal = servicio_ia
            _cod_de_esta_glosa = str(locals().get("codigo_det") or "")
            servicio_ia = _quitar_causal_del_servicio(servicio_ia, _cod_de_esta_glosa)
            # Esta red corre mucho antes que las del cuerpo, así que se guarda
            # la marca y se suma abajo, donde se arma la lista de correcciones.
            _quito_la_causal_del_servicio = servicio_ia != _servicio_antes_de_la_causal
            # OT-016 (06-08-2026) — el servicio inventado. Glosa FA0101 de
            # AURORA: el texto no nombraba ningún servicio, no había CUPS ni
            # PDF, y el dictamen salió con "ESTANCIA U OBSERVACIÓN DE
            # URGENCIAS". Si no hay de dónde sacarlo, se deja el texto
            # neutro que ya existe en vez de nombrar un servicio falso.
            try:
                servicio_ia = _servicio_con_respaldo(
                    servicio_ia,
                    texto_glosa=texto_base,
                    contexto_pdf=contexto_pdf,
                    cups=cups_verificado,
                )
            except Exception as _e_si:
                logger.debug(f"[SERVICIO-INVENTADO] guarda no aplicada: {_e_si}")
            contrato_ia = self._xml("contrato", res_ia, "")
            tarifa_ia = self._xml("tarifa", res_ia, "")
            # OT-026 (06-08-2026) — la tarifa pactada inventada. Es el dato
            # que la entidad verifica primero: le basta abrir el contrato
            # para desmentirlo. A diferencia del servicio y del contrato,
            # este campo no se cruzaba contra nada.
            try:
                tarifa_ia = _tarifa_con_respaldo(
                    tarifa_ia,
                    eps=str(data.eps or ""),
                    texto_glosa=texto_base,
                    detalles_contrato=str((contratos_db or {}).get(eps_key, "") or ""),
                )
            except Exception as _e_ti:
                logger.debug(f"[TARIFA-INVENTADA] guarda no aplicada: {_e_ti}")
            # 31-08-2026 (PRUEBA 2 DE ESTRÉS — CL4506, NUEVA EPS). LA FICHA
            # DECÍA «TARIFA NO DETERMINADA» Y EL DICTAMEN SALIÓ CON
            # «Contrato: 02-01-06-00077-2017 · Tarifa pactada: SOAT PLENO».
            #
            # El arreglo anterior (e23a886) corrigió el DATO que entra al
            # prompt, y estaba bien. Lo que no se vio es que estas dos
            # casillas del recuadro NO las escribe el motor: las escribe el
            # modelo en su XML (<contrato> y <tarifa>). Y el modelo «limpió»
            # la advertencia: se quedó con el número bonito del contrato
            # vencido y eligió «SOAT PLENO», que el propio esquema le ofrece
            # como uno de los dos valores válidos.
            #
            # El daño es de los caros: el hospital afirma por escrito que con
            # NUEVA EPS lo PACTADO es SOAT pleno, cuando ese contrato pactaba
            # SOAT −20 % y venció el 31/03/2026. En una glosa de TARIFA eso
            # es concederle a la entidad justo lo que objetó.
            #
            # La ficha contractual es la fuente de verdad y no se negocia con
            # el modelo: si dice que la vigencia está vencida, esas dos
            # casillas se reemplazan por el texto de la ficha. Únicamente en
            # ese caso — cuando el contrato sí rige, el XML del modelo sigue
            # mandando como hasta hoy.
            _correcciones_previas: list[str] = list(locals().get("_correcciones_previas") or [])
            try:
                from app.services.glosa_ia_prompts import get_contrato as _get_ctr_v

                _ficha_vig = _get_ctr_v(
                    str(getattr(data, "eps", "") or ""),
                    _fecha_servicio,
                )
                if _ficha_vig and _ficha_vig.get("_vigencia_vencida"):
                    _num_ficha = str(_ficha_vig.get("numero") or "").strip()
                    _tar_ficha = str(_ficha_vig.get("tarifa") or "").strip()
                    if _num_ficha and _num_ficha != contrato_ia:
                        contrato_ia = _num_ficha
                        _correcciones_previas.append(
                            "El dictamen citaba el contrato como si estuviera "
                            "vigente. Su vigencia ya terminó: se reemplazó por "
                            "la advertencia y la fecha de vencimiento."
                        )
                    if _tar_ficha and _tar_ficha != tarifa_ia:
                        tarifa_ia = _tar_ficha
                        _correcciones_previas.append(
                            "El dictamen afirmaba una tarifa pactada que nadie "
                            "puede sostener sin la fecha del servicio: se "
                            "reemplazó por «TARIFA NO DETERMINADA»."
                        )
            except Exception as _e_vv:
                logger.debug(f"[VIGENCIA-VENCIDA] guarda no aplicada: {_e_vv}")
            # 01-09-2026 — ROLLBACK DEL CAMINO JSON, decisión del auditor.
            # Se probó pedirle al modelo un objeto JSON con dos claves en vez
            # del XML de once etiquetas. En la corrida de prueba el resultado
            # no mejoró y el auditor cortó: «no vamos a quemar más tokens
            # intentando que este modelo obedezca formatos que su entrenamiento
            # no soporta». Se vuelve al XML y a las redes de limpieza.
            #
            # Lo que SÍ se conserva de ese trabajo, porque no dependía del JSON:
            # el renglón del servicio lo arma el motor con el catálogo CUPS
            # (_linea_servicio_determinista), el bloque económico sale de la
            # malla, y las prohibiciones de dinero y de documentos siguen en el
            # system prompt.
            arg_ia = self._xml("argumento", res_ia, "")
            # 01-09-2026 — EL PÁRRAFO DEL TOPE LO ARMA EL MOTOR, NO EL MODELO.
            # Tres corridas de la prueba 2 con el mismo resultado: la objeción
            # de dinero salía muda o con un adjetivo. Se saca del prompt y se
            # arma con los datos duros de la malla.
            #
            # Se INYECTA solo si la argumentación no la resolvió: cuando la IA
            # sí trae contrato, tarifa o la exigencia de la cláusula, se respeta
            # lo que escribió — el párrafo del motor es la red, no la norma.
            try:
                # 01-09-2026 (GL-149) — YA NO SE LE PREGUNTA A LA IA SI LO RESOLVIÓ.
                # Antes solo se inyectaba cuando la argumentación no traía nada
                # de plata. La IA aprendió a escribir la palabra «tarifa» y con
                # eso desactivaba la inyección… escribiendo una cuenta que nadie
                # hizo: «EL VALOR FACTURADO DE $18.940.000 ES COMPATIBLE CON LA
                # UVB VIGENTE». Peor que el silencio.
                #
                # Con la prohibición de dinero en el system prompt, la IA no debe
                # tocar el tema: la defensa económica la arma esta capa, con los
                # datos de la malla. Se inyecta siempre que la glosa objete plata.
                # 30-09-2026 (aprobado por Yesid, «Tarifas: el motor pone la
                # cuenta»): también en toda glosa TA, con la cuenta del motor
                # cuando tiene cifras comprobadas, y ANTES de la petición: pegado
                # después, `truncar_despues_de_levantamiento` lo borraba siempre.
                _es_ta_pt = str(codigo_det or "").strip().upper().startswith("TA")
                # En otra causal, solo si la glosa es de un solo código: con
                # varios, el tope puede ser de otra causal y el párrafo caía en
                # la sección equivocada (revisión del 30-09).
                _una_sola_causal = len(codigos_detectados or []) <= 1
                if arg_ia and (
                    _es_ta_pt or (_una_sola_causal and _la_glosa_objeta_plata(texto_base))
                ):
                    from app.services.generador.tarifas import cuenta_de_tarifa

                    _cuenta_tarifa = cuenta_de_tarifa(
                        info_tarifa,
                        codigo_det,
                        eps=str(data.eps or ""),
                        fecha_servicio=_fecha_servicio,
                        valor_objetado=str(locals().get("valor_raw") or ""),
                    )
                    _parr_tar = _parrafo_tarifario_determinista(
                        texto_base,
                        locals().get("_ficha_vig"),
                        str(locals().get("valor_raw") or ""),
                        eps=str(data.eps or ""),
                        fecha_hecho=_fecha_servicio,
                        codigo=str(codigo_det or ""),
                        cuenta=_cuenta_tarifa,
                    )
                    # Se agrega de último, justo antes de armar el dictamen (ver
                    # «EL PÁRRAFO DE TARIFA DEL MOTOR, DE ÚLTIMO» más abajo): la
                    # autocrítica puede reescribir el argumento, y la IA soltarlo.
                    # La nota para el auditor se anota allá, si de verdad entra.
                    if _parr_tar:
                        logger.info("[PARRAFO-TARIFARIO] armado por el motor")
            except Exception as _e_pt:
                logger.debug(f"[PARRAFO-TARIFARIO] no aplicado: {_e_pt}")

            normas_clave = self._xml("normas_clave", res_ia, "")

            # ── Mejora #3: cruzar campos estructurados vs deterministas ──
            #  Telemetría de divergencia LLM-vs-determinista + construcción
            #  de _campos_finales (verdad = determinista). NO se saltan
            #  sanitizers del cuerpo narrativo: solo se registra. El único
            #  skip aplicado es el de servicio (campo aislado, arriba).
            if _flag_campos and _campos_llm is not None:
                try:
                    _det_contrato_ce = _detectar_contrato_citado_en_glosa(texto_base)
                    _det_sancion_ce = bool(_RE_SANCION_EPS_MENCIONADA.search(texto_base))
                    _det_ce = {
                        "eps_efectiva": str(getattr(data, "eps", "") or ""),
                        "contrato_citado": _det_contrato_ce,
                        "subconceptos": getattr(self, "_subconceptos_actuales", []) or [],
                        "sancion_detectada": _det_sancion_ce,
                        # servicio ya se resolvió arriba; no re-skipear aquí.
                        "servicio_valido": False,
                    }
                    _multi_ce = len(codigos_detectados) > 1
                    _val_ce = _validar_campos_estructurados(
                        _campos_llm, _det_ce, multi_codigo=_multi_ce
                    )
                    # 'eps'/'contrato' del validador NO gatean sanitizers en
                    # esta versión (defensa en profundidad); se conservan en
                    # _campos_saltar solo como telemetría junto a 'servicio'.
                    _campos_saltar |= _val_ce["saltar"]
                    _campos_finales = {
                        **_val_ce["campos_finales"],
                        "_divergencias": _val_ce["divergencias"],
                        "_saltar": sorted(_campos_saltar),
                    }
                    if _val_ce["divergencias"]:
                        logger.warning(
                            f"[CAMPOS-EST] divergencias LLM-vs-determinista: "
                            f"{_val_ce['divergencias']}"
                        )
                except Exception as _e_val_ce:
                    logger.debug(f"[CAMPOS-EST] validación falló: {_e_val_ce}")
                    _campos_finales = None

            # Decisión autónoma de la IA (R-cerebro #8)
            accion_ia = (self._xml("accion", res_ia, "") or "").strip().upper()
            # Ronda 29: parser colombiano compartido (el regex viejo leía
            # "1.500.000" como 1.5) y log en vez de $0 mudo.
            from app.utils.moneda import parse_valor_cop as _pvc_ia

            _va = self._xml("valor_aceptar", res_ia, "0") or "0"
            try:
                valor_aceptar_ia = float(_pvc_ia(_va))
            except Exception as _e_va:
                logger.warning(f"[IA-ACCION] valor_aceptar ilegible ({_va!r}): {_e_va}")
                valor_aceptar_ia = 0.0
            _vd = self._xml("valor_defender", res_ia, "0") or "0"
            try:
                valor_defender_ia = float(_pvc_ia(_vd))
            except Exception as _e_vd:
                logger.warning(f"[IA-ACCION] valor_defender ilegible ({_vd!r}): {_e_vd}")
                valor_defender_ia = 0.0
            if accion_ia:
                logger.info(
                    f"[IA-ACCION] {accion_ia} aceptar=${valor_aceptar_ia:,.0f} "
                    f"defender=${valor_defender_ia:,.0f}"
                )

            if not arg_ia or arg_ia == res_ia:
                if "<argumento>" in res_ia:
                    start = res_ia.find("<argumento>") + len("<argumento>")
                    end = res_ia.find("</argumento>")
                    arg_ia = res_ia[start:end].strip() if end > start else res_ia
                else:
                    arg_ia = res_ia
                # El respaldo se trae la respuesta entera, y con ella la ficha
                # de campos que el modelo escribió sin etiqueta.
                arg_ia = _quitar_los_campos_sueltos(arg_ia)
            else:
                # 29-09-2026 (GL-4679): también pasa CON la etiqueta —el modelo
                # escribió el servicio, el contrato, la tarifa y las normas
                # dentro de <argumento>, antes de «ESE HUS…»—. Ahí solo se corta
                # lo que tiene forma de campo de la ficha.
                arg_ia = _quitar_los_campos_sueltos(arg_ia, solo_si_son_campos=True)

            # Ronda 3 (16-jun-2026): sanitizador de chain-of-thought ANTES
            # de cualquier otro procesamiento. Razonadores como qwen3 (y
            # ocasionalmente gpt-oss) emiten razonamiento en inglés ("Let
            # me go through each section step by step...", "```xml",
            # "tags.") ANTES de las tags XML — y cuando arg_ia cae al
            # fallback res_ia entero, ese razonamiento llega al dictamen.
            arg_ia = _limpiar_chain_of_thought(arg_ia)

            if not arg_ia:
                logger.warning(
                    f"[DICTAMEN-VACIO] arg_ia vacío tras extracción XML. "
                    f"modelo={modelo_usado!r} res_ia_len={len(res_ia or '')} "
                    f"res_ia_preview={repr((res_ia or '')[:200])}"
                )

            if not normas_clave and "<normas_clave>" in res_ia:
                start = res_ia.find("<normas_clave>") + len("<normas_clave>")
                end = res_ia.find("</normas_clave>")
                normas_clave = res_ia[start:end].strip() if end > start else ""

            if "<paciente>" in arg_ia:
                arg_ia = arg_ia.split("</paciente>")[-1].strip()
            # Expandir abreviaturas de códigos a nombres completos
            arg_ia = _expandir_abreviaturas_tipo(arg_ia)
            # Safety net: limpiar placeholders y construcciones gramaticales
            # rotas que la IA suele producir cuando no tiene monto numérico.

            # 1) "$EL VALOR INDICADO…" / "$VALOR FACTURADO…" → sin $
            arg_ia = re.sub(
                r"\$\s*(EL\s+)?VALOR\s+(FACTURADO|OBJETADO|ACEPTADO|INDICADO)",
                lambda m: (m.group(1) or "EL ") + f"VALOR {m.group(2)}",
                arg_ia,
                flags=re.IGNORECASE,
            )

            # 2) "VALOR DE EL VALOR INDICADO EN EL EXPEDIENTE" (redundancia)
            arg_ia = re.sub(
                r"VALOR\s+DE\s+EL\s+VALOR\s+(INDICADO|FACTURADO|OBJETADO)\s+EN\s+EL\s+EXPEDIENTE",
                r"VALOR INDICADO EN EL EXPEDIENTE",
                arg_ia,
                flags=re.IGNORECASE,
            )

            # 3) "RETENCIÓN DE EL VALOR" / "RETENCIÓN DE $EL VALOR"
            arg_ia = re.sub(
                r"RETENCI[ÓO]N\s+DE\s+\$?\s*EL\s+VALOR",
                r"RETENCIÓN DEL VALOR",
                arg_ia,
                flags=re.IGNORECASE,
            )

            # 4) "FACTURADO POR VALOR DE EL VALOR INDICADO..." → "FACTURADO SEGÚN CONSTA..."
            arg_ia = re.sub(
                r"FACTURAD[OA]\s+POR\s+VALOR\s+DE\s+EL\s+VALOR\s+(INDICADO|FACTURADO|OBJETADO)\s+EN\s+EL\s+EXPEDIENTE",
                r"FACTURADO SEGÚN CONSTA EN EL EXPEDIENTE",
                arg_ia,
                flags=re.IGNORECASE,
            )

            # 5) "RECONOCIMIENTO ÍNTEGRO DEL VALOR DE EL VALOR INDICADO..."
            arg_ia = re.sub(
                r"RECONOCIMIENTO\s+(ÍNTEGRO\s+)?DEL\s+VALOR\s+DE\s+EL\s+VALOR\s+(INDICADO|FACTURADO|OBJETADO)",
                r"RECONOCIMIENTO \1DEL VALOR \2",
                arg_ia,
                flags=re.IGNORECASE,
            )

            # 6) Preposición "DE EL" → "DEL"
            arg_ia = re.sub(r"\bDE\s+EL\s+VALOR\b", "DEL VALOR", arg_ia, flags=re.IGNORECASE)

            # 7) Terminología Sanidad Militar: "FUERZAS ARMADAS" → "FUERZAS MILITARES"
            arg_ia = re.sub(
                r"\bFUERZAS\s+ARMADAS\b", "FUERZAS MILITARES", arg_ia, flags=re.IGNORECASE
            )
            arg_ia = re.sub(r"\bFF\.?\s*AA\b\.?", "FF.MM.", arg_ia)
            arg_ia = re.sub(r"FF\.MM\.\.", "FF.MM.", arg_ia)  # doble punto si aplicó 2 veces

            # 8) Verbos normativos en pretérito → presente (las normas vigentes rigen en presente)
            # Cubre: ARTÍCULO X, LEY X, RESOLUCIÓN X, DECRETO X, ACUERDO X, CIRCULAR X seguido de verbo en pretérito
            _PRETERITO_PRESENTE = [
                (r"\bCONSAGR[ÓO]\b", "CONSAGRA"),
                (r"\bESTABLECI[ÓO]\b", "ESTABLECE"),
                (r"\bREAFIRM[ÓO]\b", "REAFIRMA"),
                (r"\bDISPUSO\b", "DISPONE"),
                (r"\bRECONOCI[ÓO]\b(?!\s+COMO)", "RECONOCE"),
                (r"\bOBLIG[ÓO]\b", "OBLIGA"),
                (r"\bIMPUSO\b", "IMPONE"),
                (r"\bCONFIRM[ÓO]\b", "CONFIRMA"),
            ]
            for pat, repl in _PRETERITO_PRESENTE:
                arg_ia = re.sub(pat, repl, arg_ia, flags=re.IGNORECASE)

            # 9) Tipos de errores OCR / typos comunes de la IA
            arg_ia = re.sub(r"\bCONSAGR\s+A\b", "CONSAGRA", arg_ia, flags=re.IGNORECASE)
            arg_ia = re.sub(r"\bGLosa\b", "GLOSA", arg_ia)
            arg_ia = re.sub(r"\bGLosas\b", "GLOSAS", arg_ia)
            arg_ia = re.sub(r"\bGLosA\b", "GLOSA", arg_ia)

            # 9b) Limpieza de sintaxis Markdown que la IA inserta sola.
            # Caso típico: [CARTERA@HUS.GOV.CO](mailto:CARTERA@HUS.GOV.CO)
            # se queda como texto crudo en el panel HTML porque el motor
            # no procesa Markdown. Lo bajamos al email plano.
            arg_ia = re.sub(
                r"\[([^\]]+)\]\(mailto:([^)]+)\)",
                lambda m: m.group(1) if "@" in m.group(1) else m.group(2),
                arg_ia,
            )
            # Enlaces Markdown genéricos [texto](url) → texto (sin URL)
            arg_ia = re.sub(
                r"\[([^\]]+)\]\(https?://[^)]+\)",
                r"\1",
                arg_ia,
            )
            # **negrita** y __negrita__ Markdown → texto plano
            arg_ia = re.sub(r"\*\*([^\*]+)\*\*", r"\1", arg_ia)
            arg_ia = re.sub(r"__([^_]+)__", r"\1", arg_ia)
            # Headers Markdown al inicio de línea (### Título → Título)
            arg_ia = re.sub(r"(?m)^#{1,6}\s+", "", arg_ia)

            # 10) Typos inventados por la IA (palabras que no existen)
            _TYPOS_IA = {
                r"\bSERJURAR\b": "ESTAR SUJETA A",
                r"\bSERJUROS\b": "SUJETOS",
                r"\bREINTEGRAMENTE\b": "ÍNTEGRAMENTE",
                r"\bDISPUSIO\b": "DISPONE",
                r"\bCONFIGURANDO\s+UN\s+INCUMPLIMIENTO\b": "CONFIGURA UN INCUMPLIMIENTO",
            }
            for pat, repl in _TYPOS_IA.items():
                arg_ia = re.sub(pat, repl, arg_ia, flags=re.IGNORECASE)

            # 10b) Sanitizer global: eliminar "injustificado/a/os/as" en
            # todas sus formas (directiva ESE HUS mayo 2026 — Yesid).
            # Reemplaza por sinónimos profesionales sin la raíz "injustific".
            # EXCEPCION: si el codigo de respuesta resuelto es RE9602
            # ('Glosa Injustificada al 100%'), la palabra SI debe aparecer
            # porque es el concepto canonico del catalogo oficial.
            arg_ia = limpiar_palabra_injustificado(arg_ia, codigo_respuesta=cod_res)

            # 10c) Sanitizer cierre canónico: el bloque "...10 DÍAS HÁBILES...
            # MESA DE CONCILIACIÓN... COMUNICACIONES: CARTERA@HUS.GOV.CO,
            # GLOSASYDEVOLUCIONES@HUS.GOV.CO" SOLO debe aparecer en respuestas
            # de tipo RATIFICADA o EXTEMPORÁNEA. Para defensas normales,
            # aceptaciones (totales/parciales) y demás casos, este cierre
            # es ruidoso e innecesario — Yesid pidió eliminarlo.
            arg_ia = limpiar_cierre_extemporanea_indebido(
                arg_ia,
                es_ratificacion=es_ratificacion,
                es_extemporanea=es_extemporanea,
                codigo_respuesta=cod_res,
            )

            # 11) Limpieza minima de PHI: solo conectores o formatos rotos,
            # PERO conservamos nombres y numero de HC porque son base argumental
            # para la defensa ante la entidad pagadora.
            # Nota: si quieres anonimizar para alguna glosa especifica, hazlo
            # manualmente con "Refinar con IA" pidiendo el cambio.

            # 12) Dobles conectores redundantes
            arg_ia = re.sub(
                r"\b(ADICIONALMENTE|ASIMISMO|IGUALMENTE),\s*(POR\s+SU\s+PARTE|EN\s+IDÉNTICO\s+SENTIDO)",
                r"\1",
                arg_ia,
                flags=re.IGNORECASE,
            )
            arg_ia = re.sub(
                r"\b(POR\s+SU\s+PARTE),\s*(ADICIONALMENTE|ASIMISMO|IGUALMENTE|EN\s+IDÉNTICO\s+SENTIDO)",
                r"\1",
                arg_ia,
                flags=re.IGNORECASE,
            )

            # 13) Anti-runaway: detectar y truncar bucles de repetición
            # (cuando la IA entra en degenerate state y repite "DEL X DEL X DEL X...")
            arg_ia = _truncar_runaway(arg_ia)

            # 13b) Dedup de oraciones largas repetidas — la misma cláusula
            # citada 2 veces en el mismo dictamen (caso real 10-jun-2026)
            arg_ia = _dedup_oraciones_largas(arg_ia)

            # 14) Corregir "DISPOSICIONADO" inventado por IA → DISPENSARIO
            arg_ia = re.sub(
                r"\bDISPOSICIONADO\b", "DISPENSARIO MÉDICO", arg_ia, flags=re.IGNORECASE
            )

            # 15) ESTÁNDAR INSTITUCIONAL: respuestas a glosas SIEMPRE en MAYÚSCULAS
            # Si la IA mezcló casing o devolvió en minúsculas, forzamos upper.
            letras = [c for c in arg_ia if c.isalpha()]
            if letras:
                ratio_mayus = sum(1 for c in letras if c.isupper()) / len(letras)
                # Si <80% está en mayúsculas, forzar todo a mayúsculas
                if ratio_mayus < 0.80:
                    arg_ia = arg_ia.upper()
                    # Re-aplicar expansión de abreviaturas por si falló
                    arg_ia = _expandir_abreviaturas_tipo(arg_ia)

            # 16) ANTI-ALUCINACIÓN DE MONTOS + PLACEHOLDERS (CRÍTICO):
            # 16a) Placeholders literales tipo "$[VALOR_OBJETADO]",
            # "$[DIFERENCIA]", "$[TOTAL_FACTURADO]" que la IA a veces deja
            # sin renderizar. Siempre se reemplazan, incluso si hay valor.
            arg_ia = re.sub(
                r"\$\s*\[[A-Z_ ]+\]",
                "EL VALOR INDICADO EN EL EXPEDIENTE",
                arg_ia,
                flags=re.IGNORECASE,
            )

            # 16a-bis) Placeholders crudos SIN prefijo $ (12-jun-2026,
            # ronda 2 — fix #6): "[ENTIDAD]", "[SERVICIO]", "[VALOR REAL]",
            # "[CODIGO]" salieron literales en un dictamen ENTREGADO. Se
            # rellenan con los datos reales del caso; si queda alguno sin
            # equivalencia, _rellenar_placeholders deja warning y el score
            # lo descuenta más abajo.
            arg_ia = _rellenar_placeholders(
                arg_ia,
                eps=str(data.eps or ""),
                codigo=codigo_det,
                valor=valor_raw,
            )

            # 16b) Si el texto original de la glosa NO traía un valor numérico,
            # la IA NO debe inventar cifras. Reemplazamos montos específicos.
            _no_hay_valor_original = (not valor_raw) or valor_raw.strip() in (
                "$ 0.00",
                "$0.00",
                "$ 0",
            )
            if _no_hay_valor_original:
                # Patrón: $ seguido de cifras con separadores (. , ) opcionales
                _patron_monto = re.compile(
                    r"\$\s*\d{1,3}(?:[.,]\d{3})*(?:[.,]\d{1,2})?",
                    flags=re.IGNORECASE,
                )
                arg_ia = _patron_monto.sub("EL VALOR INDICADO EN EL EXPEDIENTE", arg_ia)

            # 16c) Limpieza de frases rotas post-reemplazo (con o sin valor)
            arg_ia = re.sub(
                r"FACTURADO\s+POR\s+VALOR\s+DE\s+EL\s+VALOR\s+INDICADO\s+EN\s+EL\s+EXPEDIENTE",
                "FACTURADO SEGÚN VALOR INDICADO EN EL EXPEDIENTE",
                arg_ia,
                flags=re.IGNORECASE,
            )
            arg_ia = re.sub(
                r"Y\s+RECONOCIDO\s+SOLO\s+POR\s+EL\s+VALOR\s+INDICADO\s+EN\s+EL\s+EXPEDIENTE",
                "Y RECONOCIDO PARCIALMENTE POR LA ENTIDAD PAGADORA",
                arg_ia,
                flags=re.IGNORECASE,
            )
            arg_ia = re.sub(
                r"RETENCI[ÓO]N\s+DE\s+EL\s+VALOR\s+INDICADO\s+EN\s+EL\s+EXPEDIENTE",
                "LA DIFERENCIA INDICADA EN EL EXPEDIENTE",
                arg_ia,
                flags=re.IGNORECASE,
            )
            arg_ia = re.sub(
                r"RECONOCIMIENTO\s+ÍNTEGRO\s+DEL\s+VALOR\s+DE\s+EL\s+VALOR\s+INDICADO\s+EN\s+EL\s+EXPEDIENTE",
                "RECONOCIMIENTO ÍNTEGRO DEL VALOR FACTURADO",
                arg_ia,
                flags=re.IGNORECASE,
            )

            # 17) TONO INSTITUCIONAL CONCILIADOR + FRASES ROTAS (safety net
            # compartido con el camino de texto fijo). Ver _suavizar_tono.
            # R59 P3: SALTAR _suavizar_tono en modo auditoria_previa — el
            # output ya es HTML estructurado neutral con secciones fijas;
            # cualquier sustitución de frases (ej. "SE EXIGE EL LEVANTAMIENTO"
            # → "SE SOLICITA…") rompería el formato del informe de auditoría.
            if modo_resp != "auditoria_previa":
                arg_ia = _suavizar_tono(arg_ia)

            # Guard-rail: recortar coda procesal después del cierre canónico
            # ("SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA..."). Se aplica AQUÍ
            # — sobre el texto plano del argumento, antes de envolverlo en
            # HTML — para no romper la estructura del dictamen ni cortar los
            # bloques posteriores (Servicio/Contrato/Tarifa/Normativa).
            from app.services.dictamen_postprocesor import (
                quitar_citas_invalidas_dinamico,
                quitar_parrafos_con_citas_inventadas,
                truncar_despues_de_levantamiento,
            )

            # 1. Quitar oraciones que mencionan citas inventadas frecuentes
            #    (lista negra estática — rápido)
            arg_ia = quitar_parrafos_con_citas_inventadas(arg_ia)
            # 2. Quitar citas inválidas DINÁMICAMENTE usando el verificador
            #    oficial contra el corpus normativo cargado. Cubre casos que
            #    no están en la lista negra estática (mayo 2026 — Yesid).
            arg_ia = quitar_citas_invalidas_dinamico(arg_ia, eps=str(data.eps or ""))
            # 3. Truncar coda procesal después del cierre canónico
            arg_ia = truncar_despues_de_levantamiento(arg_ia)

            # AUTO-CRÍTICA: valida el borrador y pide corrección si es pobre.
            # Solo aplica en modo normal (no auditoria_previa, no texto-fijo).
            # Se limita a 1 iteración para no aumentar latencia >2x.
            # Funciona con cualquier proveedor de dictámenes (Anthropic/
            # Groq) via _llamar_ia que respeta primary_ai + fallback.
            _hay_proveedor = bool(self.anthropic_key or self.groq)
            if modo_resp != "auditoria_previa" and _hay_proveedor:
                try:
                    from app.services.validador_dictamen import evaluar_dictamen

                    _texto_eval = arg_ia.replace("<br/>", " ").replace("*", "")
                    _resultado_val = evaluar_dictamen(
                        argumento_html=_texto_eval,
                        cups_esperado=None,
                        valor_original=valor_raw,
                        codigo_respuesta=cod_res,
                        codigo_glosa=codigo_det,
                    )
                    _score_val = _resultado_val.get("score", 100)
                    _defectos = [
                        d for d in _resultado_val.get("checks", []) if not d.get("aprobado", True)
                    ]

                    # Solo refinar si score < 70 y hay defectos específicos
                    if _score_val < 70 and _defectos:
                        _feedback_items = "\n".join(
                            f"- {d.get('nombre', '?')}: {d.get('mensaje', '')}"
                            for d in _defectos[:5]
                        )
                        _refine_prompt = (
                            f"El dictamen que generaste tiene un score de calidad de {_score_val}/100. "
                            f"Los problemas detectados son:\n{_feedback_items}\n\n"
                            f"Dictamen actual:\n{_texto_eval}\n\n"
                            f"Reescríbelo corrigiendo EXACTAMENTE esos problemas. "
                            f"Usa el mismo formato XML con <argumento>...</argumento>. "
                            f"No cambies el fondo legal; solo mejora la estructura y el cumplimiento."
                        )
                        _sys_refine = (
                            "Eres un revisor de calidad de dictámenes médicos del ESE HUS. "
                            "Tu única tarea es corregir los defectos señalados y devolver "
                            "el dictamen mejorado dentro de <argumento>...</argumento>."
                        )
                        try:
                            # Usa el proveedor primary_ai (Groq/Anthropic) con su
                            # cadena de fallbacks. Temperature 0.05 solo se aplica si el
                            # proveedor es Anthropic; los demás usan su default (0.2).
                            # bypass_cache=True para no servir el mismo dictamen defectuoso
                            # ya cacheado — necesitamos fuerza nueva generación.
                            #
                            # Ronda 17 (26-jun-2026): reusar el _modelo_override que
                            # R-CEREBRO #5 calculó arriba. Si el caso era suficientemente
                            # complejo para escalar la generación original a Claude,
                            # también lo es para escalar la auto-crítica — si Llama
                            # produjo dictamen malo, refinarlo con Llama no lo arregla.
                            with _grab.rol_de_llamada(_grab.ROL_REFINAMIENTO):
                                _res_refinado, _modelo_refinado = await self._llamar_ia(
                                    system=_sys_refine,
                                    user=_refine_prompt,
                                    eps=str(data.eps or ""),
                                    codigo=codigo_det,
                                    modelo_override=_modelo_override,
                                    temperature_override=0.05,
                                    bypass_cache=True,
                                    # Fix #9: refinamiento = tarea corta → gpt-oss
                                    # con reasoning_effort 'low'.
                                    llamada_corta=True,
                                )
                            _arg_refinado = _con_guiones_normales(
                                self._xml("argumento", _res_refinado, "")
                            )
                            if _arg_refinado and len(_arg_refinado) > 100:
                                # 30-09-2026: la limpieza de la ficha de campos
                                # (GL-4679, 29-09) cubría solo la primera
                                # respuesta; el texto reescrito la traía de vuelta.
                                arg_ia = _quitar_los_campos_sueltos(
                                    _arg_refinado, solo_si_son_campos=True
                                )
                                # CRÍTICO: re-aplicar TODOS los sanitizers post-refinamiento.
                                # La IA refinada puede meter de nuevo coda procesal,
                                # palabra "injustificado", etc. Si no re-corremos los
                                # sanitizers, el guard-rail post-IA queda anulado.
                                if modo_resp != "auditoria_previa":
                                    arg_ia = _suavizar_tono(arg_ia)
                                arg_ia = limpiar_palabra_injustificado(
                                    arg_ia, codigo_respuesta=cod_res
                                )
                                arg_ia = limpiar_cierre_extemporanea_indebido(
                                    arg_ia,
                                    es_ratificacion=es_ratificacion,
                                    es_extemporanea=es_extemporanea,
                                    codigo_respuesta=cod_res,
                                )
                                arg_ia = quitar_parrafos_con_citas_inventadas(arg_ia)
                                arg_ia = quitar_citas_invalidas_dinamico(
                                    arg_ia, eps=str(data.eps or "")
                                )
                                arg_ia = truncar_despues_de_levantamiento(arg_ia)
                                # El relleno de marcadores faltaba en esta
                                # lista (05-08-2026). El texto refinado
                                # vuelve a traer "[ENTIDAD]" / "[SERVICIO]"
                                # —los copia de los ejemplos del prompt— y
                                # como acá no se rellenaban, salían enteros
                                # en el documento que va a la EPS. Estuvo
                                # tapado meses porque el normalizador de
                                # mayúsculas los dejaba como "[Entidad]" y
                                # la prueba solo buscaba la forma en
                                # mayúsculas.
                                arg_ia = _rellenar_placeholders(
                                    arg_ia,
                                    eps=str(data.eps or ""),
                                    codigo=codigo_det,
                                    valor=valor_raw,
                                )
                                logger.info(
                                    f"[AUTO-CRITICA] score={_score_val}→refinado "
                                    f"({len(_defectos)} defectos corregidos) "
                                    f"via {_modelo_refinado}"
                                )
                        except Exception as _e_ref:
                            logger.warning(f"[AUTO-CRITICA] refinamiento falló: {_e_ref}")
                except Exception as _e_val:
                    logger.debug(f"[AUTO-CRITICA] validación falló: {_e_val}")

            # 01-09-2026 (PRUEBA 3, AU0201) — EL CONTRATO AJENO SE REFUTA DE
            # ENTRADA. Si la entidad fundó su glosa en un contrato que no nos
            # vincula, eso derriba la causal antes de discutir el fondo, y así
            # lo tiene que leer su auditor.
            #
            # POR QUÉ VA ACÁ Y NO ARRIBA. El primer intento lo inyectaba justo
            # después de leer el <argumento>, y no llegó al dictamen: más abajo,
            # el pase de refinamiento hace `arg_ia = _arg_refinado` —vuelve a
            # pedirle el argumento a la IA y reemplaza el string entero—, así
            # que se llevaba el párrafo por delante. El aviso al gestor sí
            # salía, y por eso el dictamen decía una cosa y el panel otra.
            #
            # Este es el último punto en el que `arg_ia` todavía se puede tocar:
            # después solo quedan el formateo de saltos de línea y las
            # mayúsculas. Nada vuelve a reemplazarlo.
            try:
                _parr_ctr = _parrafo_contrato_ajeno(
                    texto_base, locals().get("_ficha_vig"), str(getattr(data, "eps", "") or "")
                )
                if _parr_ctr and arg_ia and "RELATIVIDAD DE LOS CONTRATOS" not in arg_ia.upper():
                    arg_ia = _parr_ctr + " " + arg_ia.lstrip()
                    # `_correcciones` todavía no existe acá: se arma más abajo
                    # y arranca copiando esta lista.
                    _correcciones_previas.append(
                        "La entidad fundó su glosa en un contrato que no es el "
                        "nuestro y el dictamen no lo decía. Agregué de entrada la "
                        "refutación, con el número del contrato que sí nos vincula."
                    )
                    logger.info("[CONTRATO-AJENO] refutación inyectada al inicio")
            except Exception as _e_ca:
                logger.debug(f"[CONTRATO-AJENO] no aplicada: {_e_ca}")

            # 17-09-2026 — LA TARIFA DEL ANEXO No. 9 Y LA RESPUESTA AL «SIN
            # ACUERDO DE VOLUNTADES». Las dos van ACÁ, y no arriba, por la razón
            # que ya explica el comentario del párrafo anterior: se probaron
            # junto al <argumento> y no llegaron al dictamen —el pase de
            # refinamiento reemplaza el string entero—, así que el panel decía
            # «puse el párrafo» y el escrito salía sin él. Lo vio Yesid en las
            # facturas 548808 y 555368: la nota estaba, el texto no.
            _parr_maos = ""
            try:
                # 29-09-2026 (GL-4679) — solo cuando la entidad discute el precio.
                # En el CL0601 del botón de suspensión objetaba la pertinencia (un
                # dispositivo de más) y el motor le pegó este párrafo del precio
                # con la nota «la entidad objeta el precio», que era falsa. Se
                # mira lo que dice la glosa, no las dos letras del código: un
                # IN0201 «diferencia en valor de insumos» sí discute el precio, y
                # un SO4101 por la descripción quirúrgica no (cuarta revisión).
                if arg_ia and _discute_el_precio(texto_base):
                    from app.services import maos as _maos
                    from app.utils.moneda import parse_valor_cop as _pvc_maos

                    try:
                        _val_maos = _pvc_maos(str(locals().get("valor_raw") or ""))
                    except Exception:
                        _val_maos = None
                    _parr_maos = _maos.parrafo_para_el_dictamen(
                        texto_base, _val_maos, _fecha_servicio
                    )
                    # En MAYÚSCULA a los dos lados: el párrafo escribe
                    # «Anexo No. 9» y `arg_ia.upper()` lo vuelve «NO.».
                    if _parr_maos and "ANEXO NO. 9" not in arg_ia.upper():
                        arg_ia = arg_ia.rstrip() + " " + _parr_maos
                        _correcciones_previas.append(
                            "La entidad objeta el precio de un material de osteosíntesis "
                            "y el escrito no lo nombraba. Agregué el párrafo con el "
                            "código del Anexo No. 9, su precio, la resolución que lo "
                            "fija y la fecha en que se le comunicó a la entidad — sacado "
                            "del anexo, no redactado por la IA."
                        )
                        logger.info("[MAOS] párrafo de la Resolución 100 inyectado")
            except Exception as _e_ma:
                logger.debug(f"[MAOS] párrafo no aplicado: {_e_ma}")

            # El material de osteosíntesis ya se defendió con el precio del
            # Anexo No. 9, que es defensa de TARIFA. Ésta es de CONTRATO: dos
            # párrafos sobre lo mismo se estorban.
            try:
                if arg_ia and not _parr_maos:
                    arg_ia, _puso_adv = _con_el_acuerdo_de_voluntades(arg_ia, texto_base)
                    if _puso_adv:
                        _correcciones_previas.append(
                            "La entidad objetaba que no hay acuerdo de voluntades vigente "
                            "y el escrito se lo concedía. Quité esa frase y puse la "
                            "respuesta del área: la relación se mantuvo activa por las "
                            "adiciones presupuestales sucesivas, y sin tarifa convenida "
                            "la pagadora tampoco tiene título para fijarla ella."
                        )
                        logger.info("[ACUERDO-VOLUNTADES] párrafo del área inyectado")
            except Exception as _e_av:
                logger.debug(f"[ACUERDO-VOLUNTADES] no aplicado: {_e_av}")

            # 02-09-2026 (CASO 6, CO4601) — COBERTURA SOAT/ADRES: LO QUE NO SE
            # PUEDE DECIR SIN EL CERTIFICADO SE BORRA, Y EL PÁRRAFO CON EL ORDEN
            # DE COBERTURA LO ARMA EL MOTOR.
            try:
                if arg_ia and _es_glosa_cobertura_soat(texto_base):
                    _con_cert = _hay_certificado_agotamiento(contexto_pdf or "")
                    arg_ia, _soat_borradas = _afirmaciones_soat_sin_respaldo(arg_ia, _con_cert)
                    if _soat_borradas:
                        _correcciones_previas.append(
                            "Quité del escrito lo que afirmaba sobre el agotamiento del "
                            "SOAT sin que exista el certificado de la aseguradora entre los "
                            "soportes: " + " | ".join(_soat_borradas[:3])
                        )
                    if "DECRETO 780 DE 2016 (RÉGIMEN ECAT/SOAT)" not in arg_ia.upper():
                        arg_ia = (
                            arg_ia.rstrip()
                            + " "
                            + _parrafo_cobertura_soat(
                                str(getattr(data, "eps", "") or ""), _con_cert
                            )
                        )
                        _correcciones_previas.append(
                            "Agregué el párrafo del orden de cobertura SOAT → ADRES → EPS "
                            "(Decreto 780 de 2016), armado por el motor. "
                            + (
                                "El certificado de agotamiento sí está entre los soportes."
                                if _con_cert
                                else "Sin certificado de agotamiento no se afirma que el tope se agotó: se anuncia que se aportará."
                            )
                        )
                    logger.info(
                        f"[COBERTURA-SOAT] certificado={_con_cert} borradas={len(_soat_borradas)}"
                    )
            except Exception as _e_cs:
                logger.debug(f"[COBERTURA-SOAT] no aplicada: {_e_cs}")

            # 01-09-2026 (PRUEBA 4, SO0102) — LA CUENTA LA HACE PYTHON.
            # La IA leyó bien el kardex —dijo «QUINCE (15) DOSIS ADMINISTRADAS
            # Y REGISTRADAS»— y después recomendó defender el 100 %. Sabía el
            # dato y no supo qué hacer con él. Repartir dinero no es tarea de
            # un modelo de lenguaje: acá se calcula, se fuerza el código de
            # respuesta a PARCIAL y se inyecta el párrafo con los números.
            try:
                _part = _particion_por_dosis(
                    texto_base, arg_ia, float(locals().get("_obj_num") or 0) or 0.0
                )
                if (
                    _part
                    and not _parcial
                    and "ACEPTA PARCIALMENTE LA GLOSA POR" not in arg_ia.upper()
                ):
                    arg_ia = _part["parrafo"] + " " + arg_ia.lstrip()
                    cod_res, desc_res = "RE9801", "GLOSA ACEPTADA Y SUBSANADA PARCIALMENTE"
                    _correcciones_previas.append(
                        f"Los soportes prueban {_part['soportadas']} dosis y se "
                        f"facturaron {_part['facturadas']}. La respuesta no podía ser "
                        f"defender el 100 %: se objetan ${_part['valor_defender']:,.0f} "
                        f"y se acepta ${_part['valor_aceptar']:,.0f} por las "
                        f"{_part['no_soportadas']} dosis sin registro.".replace(",", ".")
                    )
                    logger.warning(
                        f"[PARTICION-DOSIS] {_part['soportadas']}/{_part['facturadas']} "
                        f"→ RE9801, defender ${_part['valor_defender']:,.0f}"
                    )
            except Exception as _e_pd:
                logger.debug(f"[PARTICION-DOSIS] no aplicada: {_e_pd}")

            # 06-10-2026 (decisión de Yesid) — LA PARCIAL: la aceptación arriba y
            # la defensa de la diferencia debajo, en el mismo papel, con RE9801.
            # Lo que el auditor aceptó manda sobre el reparto por dosis.
            try:
                if (
                    _parcial
                    and arg_ia
                    and cierre_de_la_aceptacion_parcial(_parcial["diferencia"])
                    not in arg_ia.upper()
                ):
                    from app.utils.parsers_glosa import _detectar_servicio_desde_texto

                    _srv_parcial = _detectar_servicio_desde_texto(texto_base, "") or ""
                    arg_ia = (
                        parrafo_aceptacion_parcial(codigo_det, _parcial, _srv_parcial)
                        + " "
                        + arg_ia.lstrip()
                    )
                    cod_res, desc_res = "RE9801", "GLOSA ACEPTADA Y SUBSANADA PARCIALMENTE"
                    accion_ia = "ACEPTAR_PARCIAL"
                    valor_aceptar_ia = float(_parcial["aceptado"])
                    valor_defender_ia = float(_parcial["diferencia"])
            except Exception as _e_ap:
                logger.warning(f"[ACEPTACION-PARCIAL] no se armó: {_e_ap}")

            # 01-09-2026 (PRUEBA 4) — DOCUMENTOS QUE NADIE APORTÓ, FUERA DE LA
            # ENUMERACIÓN. El escrito decía «el expediente incluye la historia
            # clínica integral, el kardex y la factura» y la historia clínica
            # no llegó. A la entidad le basta pedirla para tumbar la respuesta.
            try:
                _arg_docs, _docs_fuera = _borrar_documentos_no_aportados(arg_ia, contexto_pdf or "")
                if _docs_fuera:
                    arg_ia = _arg_docs
                    _correcciones_previas.append(
                        "El escrito decía haber aportado "
                        + ", ".join(_docs_fuera)
                        + " y ese documento no está entre los soportes. Lo quité de la "
                        "relación: afirmar que se remitió algo que no se remitió es "
                        "lo primero que la entidad verifica."
                    )
                    logger.warning(f"[DOC-NO-APORTADO] retirados: {_docs_fuera}")
            except Exception as _e_dn:
                logger.debug(f"[DOC-NO-APORTADO] no aplicada: {_e_dn}")

            # Caso G (02-09-2026, CO0302) — NO LEGITIMAR LA LEY QUE LA ENTIDAD
            # INVENTÓ. Si la glosa se apoya en una norma que no existe en el
            # corpus (p. ej. «Resolución 8888 de 2025»), el escrito no debe
            # debatir su aplicabilidad como si existiera: se borra esa discusión
            # y se deja constancia de que no está en el ordenamiento.
            try:
                _normas_fake = _rcf.normas_inexistentes_citadas(texto_base)
                if _normas_fake and arg_ia:
                    arg_ia, _leg_borradas = _rcf.no_legitimar_normas_ajenas(arg_ia, _normas_fake)
                    if _leg_borradas:
                        _correcciones_previas.append(
                            "La entidad citó "
                            + ", ".join(_normas_fake)
                            + ", que no existe en el corpus normativo. Quité del escrito lo que "
                            "la debatía como si existiera y dejé la defensa en normas vigentes."
                        )
                        logger.warning(
                            f"[NORMA-AJENA-INEXISTENTE] {_normas_fake} borradas={len(_leg_borradas)}"
                        )
            except Exception as _e_ng:
                logger.debug(f"[NORMA-AJENA-INEXISTENTE] no aplicada: {_e_ng}")

            # Caso N (02-09-2026, FA0102) — MIPRES: REQUISITO, NO DEVOLUCIÓN. El
            # servicio (medicamento NO PBS) SÍ está identificado; evadir con una
            # devolución administrativa genérica es falso. Se exige el formato
            # MIPRES como anexo obligatorio; si el escrito evadió, se reemplaza.
            try:
                if arg_ia and _rcf.glosa_exige_mipres(texto_base):
                    _con_mipres = _rcf.hay_mipres_en_soportes(contexto_pdf or "")
                    _parr_mip = _rcf.parrafo_mipres(_con_mipres)
                    if _rcf.es_evasion_devolucion(arg_ia):
                        arg_ia = _parr_mip
                        _correcciones_previas.append(
                            "El escrito evadía con una devolución administrativa genérica una "
                            "glosa que sí identifica el servicio (medicamento) y el requisito "
                            "(MIPRES). Lo reemplacé por el requerimiento del formato MIPRES."
                        )
                    elif "MIPRES" not in arg_ia.upper():
                        arg_ia = arg_ia.rstrip() + " " + _parr_mip
                        _correcciones_previas.append(
                            "Agregué el requerimiento del formato MIPRES como anexo obligatorio "
                            "para el medicamento no financiado con la UPC."
                        )
                    logger.info(f"[MIPRES] con_mipres={_con_mipres}")
            except Exception as _e_mip:
                logger.debug(f"[MIPRES] no aplicada: {_e_mip}")

            # 03-09-2026 (V2, Pilar 3) — EL FOLIO EXACTO, NO «ESTÁ ADJUNTO».
            # Decir «la epicrisis está adjunta» no prueba nada: al auditor de la
            # EPS le toca buscarla. Acá Python abre los PDF, encuentra el
            # documento que la glosa echa de menos y el escrito cita el folio
            # REAL donde está. Si no aparece en ningún folio, no se cita nada:
            # la ubicación no se inventa.
            try:
                _docs_pedidos = _ubic.documentos_que_pide_la_glosa(texto_base)
                _pdfs_crudos = list(pdfs_raw_para_multimodal or [])
                if arg_ia and _docs_pedidos and _pdfs_crudos:
                    _hallazgos = _ubic.ubicar_documentos(_pdfs_crudos, _docs_pedidos)
                    _parr_folio = _ubic.parrafo_ubicacion_soportes(_hallazgos)
                    if _parr_folio and "ÍNTEGRAMENTE VISIBLE" not in arg_ia.upper():
                        arg_ia = arg_ia.rstrip() + " " + _parr_folio
                        _correcciones_previas.append(
                            "Ubiqué en los PDF el soporte que la entidad echa de menos y el "
                            "escrito ahora cita el folio exacto: "
                            + "; ".join(
                                f"{h['documento']} → folio {h['folio']} de {h['archivo']}"
                                for h in _hallazgos[:3]
                            )
                        )
                        logger.info(f"[FOLIOS-REALES] {_hallazgos}")
            except Exception as _e_fol:
                logger.debug(f"[FOLIOS-REALES] no aplicada: {_e_fol}")

            arg_limpio = arg_ia.replace("<br/>", " ").replace("*", "")
            # Ronda 17 (26-jun-2026): aplicar normalización de MAYÚSCULAS
            # sostenidas AQUÍ, sobre el ARGUMENTO en texto plano, antes
            # del wrap en HTML estructural. Después del wrap, llamar al
            # mismo sanitizer sobre el HTML completo lo hacía lowercase
            # también las tags y nombres de contrato como S-13-1-03-1-04958
            # (regresión detectada en CI tras ronda 16 con umbral 0.45).
            arg_limpio = _normalizar_mayusculas_sostenidas(arg_limpio)
            arg_ia = arg_ia.replace("\n", "<br/>").replace("*", "")
            arg_ia = _normalizar_mayusculas_sostenidas(arg_ia)

        score = self._calcular_score(
            tipo_glosa,
            es_extemporanea,
            es_ratificacion,
            tiene_pdf,
            es_urgencia,
            es_tarifa,
            arg_limpio,
        )

        # Ronda 2 (12-jun-2026, fix #6): si tras el sanitizer quedó algún
        # [PLACEHOLDER] crudo en el argumento, el dictamen NO está listo
        # para radicar — warning + descuento en el gauge para que el gestor
        # lo vea. En los flujos con Quality Gate el post_validator además lo
        # marca GRAVE (regenera).
        try:
            _residuales_ph = _PAT_PLACEHOLDER_CRUDO.findall(arg_limpio or "")
            if _residuales_ph:
                logger.warning(
                    f"[PLACEHOLDERS] dictamen final con {len(_residuales_ph)} "
                    f"placeholder(s) crudo(s): {_residuales_ph[:3]} — score penalizado."
                )
                score = max(0, score - 10)
        except Exception:
            pass

        # 30-09-2026 — EL PÁRRAFO DE TARIFA DEL MOTOR, DE ÚLTIMO. Se arma
        # arriba, donde se lee la respuesta de la IA, pero se pone aquí: después
        # de la autocrítica, que le pide a la IA reescribir el argumento cuando
        # el puntaje sale bajo y puede soltarlo, y después de las limpiezas del
        # texto de la IA. Va antes de la petición (`_antes_de_la_peticion`).
        # Solo en el camino de la IA: el texto fijo no lo arma.
        _parr_tar_final = locals().get("_parr_tar")
        if (
            _parr_tar_final
            and modo_resp != "auditoria_previa"
            and str(locals().get("modelo_usado") or "")
            not in ("texto_fijo", "abstencion", "plantilla")
            and arg_ia
            and _parr_tar_final not in arg_ia
        ):
            try:
                arg_ia = _antes_de_la_peticion(arg_ia, _parr_tar_final)
                _correcciones_previas = list(locals().get("_correcciones_previas") or [])
                _correcciones_previas.append(
                    (
                        "La glosa objetaba el tope tarifario. Agregué el párrafo con el "
                        "contrato, la tarifa y la exigencia de la cláusula del tope"
                        if "TOPE QUE ALEGA" in _parr_tar_final
                        else "Agregué el párrafo con el contrato que regía el día del "
                        "servicio y su tarifa"
                    )
                    + (
                        ", y la cuenta con el anexo del contrato"
                        if "CONSTA EN" in _parr_tar_final
                        else ""
                    )
                    + " — armado con los datos de la malla contractual, no redactado por la IA."
                )
                logger.info("[PARRAFO-TARIFARIO] puesto por el motor antes de la petición")
            except Exception as _e_ptf:  # nunca puede tumbar un dictamen
                logger.debug(f"[PARRAFO-TARIFARIO] no se pudo poner: {_e_ptf}")

        # R59 P3: en modo auditoría usamos wrapper minimal — el LLM ya
        # produjo el HTML estructurado con 6 secciones del informe; añadir
        # tabla de defensa + bloque normas + bloque servicio confundiría
        # al lector y rompería la estructura visual del diagnóstico.
        if modo_resp == "auditoria_previa":
            dictamen = self._wrapper_auditoria_html(
                codigo=codigo_det,
                eps=data.eps,
                contenido_html=arg_ia,
                numero_factura=data.numero_factura,
                numero_radicado=data.numero_radicado,
            )
        else:
            dictamen = self._generar_dictamen_html(
                codigo_det,
                valor_raw,
                cod_res,
                desc_res,
                arg_ia,
                data.eps,
                tipo_glosa,
                numero_factura=data.numero_factura,
                numero_radicado=data.numero_radicado,
                normas_clave=normas_clave if normas_clave else None,
                # 01-09-2026 — el renglón del servicio ya no lo escribe el modelo.
                servicio=(
                    _linea_servicio_determinista(
                        cups_verificado,
                        servicio_ia,
                        texto_base,
                        str(locals().get("codigo_det") or ""),
                    )
                    or None
                ),
                contrato=contrato_ia if contrato_ia else None,
                tarifa=tarifa_ia if tarifa_ia else None,
                adjuntos=self._documentos_adjuntos(contexto_pdf),
            )

        # ── Ronda 19 (Bug BB) + Ronda 20 (Bug EE): el banner de alerta de
        # EPS corregida se inyecta AL FINAL del flujo (más abajo, justo
        # antes de construir GlosaResult), DESPUÉS de todos los sanitizers
        # del dictamen. Antes (ronda 19) se inyectaba aquí y el sanitizer
        # _sustituir_eps_inventada confundía "EPS corregida" con un nombre
        # de EPS inventado → lo reemplazaba por "LA ENTIDAD PAGADORA",
        # rompiendo el banner ("⚠️ la entidad pagadora automáticamente").

        # ═══════════════════════════════════════════════════════════
        #  Multi-código: un dictamen por código (jun-2026).
        #  Glosas EPS con varios códigos en la misma fila ("SO0601 +
        #  TA0201 + TA0701") recibían respuesta solo del primero y el
        #  dictamen mezclaba familias sin declararlas. Ahora: encabezado
        #  con TODOS los códigos + sección del principal (flujo de
        #  arriba, intacto) + una sección IA por código adicional, cada
        #  una protegida por el Quality Gate. Todo en el MISMO registro
        #  (resultado.codigo_glosa sigue siendo el principal — sin
        #  cambios de BD ni de radicación).
        #  NO aplica a ratificadas/extemporáneas (defensas procesales
        #  que cubren la glosa COMPLETA — fragmentarlas por código las
        #  debilitaría) ni a aceptaciones/auditoría previa (no hay
        #  defensa por concepto que generar).
        # ═══════════════════════════════════════════════════════════
        _mc = None
        _aplica_mc = False
        try:
            from app.services import multi_codigo as _mc

            _aplica_mc = (
                len(codigos_detectados) > 1
                and _mc.multi_codigo_habilitado()
                and modo_resp == "defender"
                and not es_ratificacion
                and not es_extemporanea
            )
        except Exception as _e_mc_imp:
            logger.warning(f"[MULTI-CODIGO] módulo no disponible: {_e_mc_imp}")
        if _aplica_mc:
            _mc_adicionales = codigos_detectados[1 : _mc.MAX_CODIGOS_DICTAMEN]
            _mc_excedentes = codigos_detectados[_mc.MAX_CODIGOS_DICTAMEN :]
            try:
                _mc_secciones, _mc_fallidos = await _mc.generar_secciones_adicionales(
                    servicio=self,
                    codigos=_mc_adicionales,
                    codigo_principal=codigo_det,
                    todos_los_codigos=codigos_detectados,
                    texto_glosa=texto_base,
                    eps=str(data.eps),
                    # El de la glosa entera: es el respaldo de una sección
                    # cuyo valor propio no se pudo repartir.
                    valor_objetado=valor_de_la_glosa,
                    contexto_pdf=contexto_pdf or "",
                    numero_factura=data.numero_factura,
                    numero_radicado=data.numero_radicado,
                    dias_habiles=dias,
                    es_extemporanea=es_extemporanea,
                    es_ratificacion=es_ratificacion,
                    tono=getattr(data, "tono", "conciliador") or "conciliador",
                    proveedores_disponibles={
                        p
                        for p, k in [
                            ("anthropic", self.anthropic_key),
                            ("groq", self.groq),
                        ]
                        if k
                    },
                )
                dictamen = (
                    _mc.construir_encabezado_html(codigos_detectados, no_procesados=_mc_excedentes)
                    + dictamen
                    + _mc_secciones
                    + _mc.construir_nota_fallidos_html(_mc_fallidos)
                )
                if _mc_fallidos:
                    logger.warning(
                        f"[MULTI-CODIGO] códigos sin sección automática: {_mc_fallidos} "
                        "— anotados en el dictamen para respuesta manual."
                    )
            except Exception as _e_mc:
                # El dictamen del código principal JAMÁS se pierde por un
                # fallo de los bloques adicionales: se entrega tal cual con
                # la nota de los códigos pendientes de respuesta manual.
                logger.warning(
                    f"[MULTI-CODIGO] secciones adicionales fallaron: {_e_mc} "
                    "— se entrega solo el dictamen del código principal."
                )
                try:
                    dictamen = dictamen + _mc.construir_nota_fallidos_html(list(_mc_adicionales))
                except Exception:
                    pass

        # Calcular riesgo de ratificación (heurística 0-100)
        try:
            from app.services.riesgo_ratificacion import calcular_riesgo

            riesgo = calcular_riesgo(
                codigo_glosa=codigo_det,
                eps=str(data.eps),
                tiene_contrato=tiene_contrato,
                tiene_pdf_soportes=tiene_pdf,
                texto_glosa=texto_base,
                es_extemporanea=es_extemporanea,
                es_ratificacion=es_ratificacion,
                score_dictamen=score,
            )
        except Exception as _e:
            logger.warning(f"Error calculando riesgo: {_e}")
            riesgo = None

        # Verificación de citas legales (post-IA) — detecta normas
        # inexistentes, artículos fuera de norma y citas literales falsas.
        # No bloquea el envío; sirve para que el gestor revise antes.
        verif_citas = None
        # 28-09-2026 — los soportes que de verdad le llegaron a la IA, sacados
        # del prompt que se envió: lo que el tope cortó no aparece ahí (ver
        # `documentos_a_la_vista`). Solo si el escrito lo redactó la IA; una
        # plantilla fija o el dictamen directo no leyeron nada. Va a las cuatro
        # revisiones de abajo: la última es la que queda en pantalla.
        _recibidos = None
        try:
            # Con secciones de códigos adicionales (multi-código), esas las
            # escribe otra llamada a la IA que vio otros soportes: no se opina
            # (revisión del 28-09).
            if not locals().get("_aplica_mc") and str(locals().get("modelo_usado") or "") not in (
                "",
                "desconocido",
                "texto_fijo",
                "abstencion",
                "plantilla",
                "directo_auditor",
            ):
                from app.services.extractor_folios import documentos_a_la_vista

                _recibidos = documentos_a_la_vista(str(locals().get("user_prompt") or ""))
        except Exception as _e_rec:
            logger.debug(f"[DOCS-RECIBIDOS] no se pudo saber qué recibió la IA: {_e_rec}")
        try:
            from app.services.citation_verifier import verificar_citas as _vc

            # 05-10-2026 (GL-4917, decisión de Yesid) — EL PRIMER DÍA DE
            # ATENCIÓN, para la norma derogada: si la derogaron antes de ese
            # día, no regía para nada de lo atendido y el escrito no se radica
            # así. Sale del RIPS que ya se leyó (gratis) o del que leyó la
            # cuenta SOAT. Si la fecha vino del formulario —la radicación, que
            # no dice cuándo empezó el servicio—, el RIPS se lee solo cuando el
            # escrito sí cita una norma derogada.
            _primer_dia = (
                getattr(_rips_servicio, "primera_fecha", None)
                if _rips_servicio is not None
                else (locals().get("_primera_soat") or locals().get("_primera_del_rips"))
            )
            # El revisor lee el escrito del hospital, no los avisos del motor.
            verif_citas = _vc(
                _sin_la_voz_del_motor(dictamen),
                eps=str(data.eps or ""),
                evidencia=_evidencia_leida,
                documentos_recibidos=_recibidos,
                primer_dia_del_servicio=_primer_dia,
            )
            if (
                _primer_dia is None
                and _rips_servicio is None
                and any(
                    (i or {}).get("tipo") == "NORMA_DEROGADA"
                    for i in (verif_citas or {}).get("issues") or []
                )
            ):
                try:
                    _primer_dia = await asyncio.to_thread(_primera_fecha_del_rips, data)
                except Exception as _e_pd:  # noqa: BLE001 — sin RIPS, el aviso queda como estaba
                    logger.debug(f"[NORMA-DEROGADA] RIPS no leído: {_e_pd}")
                if _primer_dia:
                    verif_citas = _vc(
                        _sin_la_voz_del_motor(dictamen),
                        eps=str(data.eps or ""),
                        evidencia=_evidencia_leida,
                        documentos_recibidos=_recibidos,
                        primer_dia_del_servicio=_primer_dia,
                    )

            # ═══════════════════════════════════════════════════════════
            #  RED FINAL ronda 2 (12-jun-2026, fix #2): NUNCA radicar una
            #  cita literal FALSA. El caso osteosíntesis salió ENTREGADO
            #  con la cita inventada «...veintidós (22) días hábiles...»
            #  marcada CITA_LITERAL_FALSA ALTA porque (a) con el QG OFF el
            #  camino legacy no regenera por citas y el limpiador dinámico
            #  solo elimina citas con número de norma (no literales), y
            #  (b) con QG ON el ESCALAR_HUMANO entrega el "mejor" intento
            #  con la cita adentro. Aquí, sobre el dictamen YA ensamblado
            #  (incluye secciones multi-código), cada CITA_LITERAL_FALSA
            #  pierde las comillas → paráfrasis neutra "EN LOS TÉRMINOS
            #  DE...", y se re-verifica para que el badge refleje el texto
            #  final.
            #
            #  07-10-2026 — RETIRADA (decisión de Yesid: «que quede NO
            #  LISTO»). Desde el 08-09 un hallazgo GRAVE ya deja el escrito
            #  NO LISTO (`_bloqueos_para_radicar`), así que la cita falsa no
            #  se radica aunque nadie la toque. Volverla paráfrasis dejaba
            #  escritos «LISTO» con frases rotas («LA CLÁUSULA PRIMERA: EN LOS
            #  TÉRMINOS DE REGULAR LAS RELACIONES…», «EN LOS TÉRMINOS DE DE
            #  CONFORMIDAD CON…»; B05-2, B08-2 y B27-3 de las baterías) y con
            #  lo inventado todavía adentro, ya sin comillas. Ahora la cita se
            #  queda como está y el aviso dice qué parte no está en la norma
            #  o el contrato. `_descomillar_citas_falsas` queda en el código,
            #  sin usar, por si se decide volver.
            # ═══════════════════════════════════════════════════════════

            # ═══════════════════════════════════════════════════════════
            #  Ronda 3 (16-jun-2026) — RED FINAL contratos ajenos.
            #  Evidencia caso 5 (DISPENSARIO MEDICO citando "440-DIGSA/
            #  DMBUG-2025"). El check_contrato_de_otra_eps del QG regenera
            #  cuando dispara, pero el legacy (QG OFF) lo deja pasar. Esta
            #  red, determinista, sustituye el número ajeno por "el
            #  contrato vigente entre las partes" antes de entregar.
            # ═══════════════════════════════════════════════════════════
            try:
                _dictamen_sin_ajeno = _neutralizar_contratos_ajenos(dictamen, str(data.eps or ""))
                if _dictamen_sin_ajeno != dictamen:
                    dictamen = _dictamen_sin_ajeno
            except Exception as _e_ca:
                logger.debug(f"[CONTRATO-AJENO] red final no aplicada: {_e_ca}")

            # ═══════════════════════════════════════════════════════════
            #  OT-027 (06-08-2026) — RED FINAL contrato inventado de cero.
            #  La red de arriba solo caza números CONOCIDOS de otra
            #  entidad. Uno que no existe en ninguna parte pasaba derecho:
            #  la entidad lo busca en su sistema, no lo encuentra, y el
            #  dictamen entero queda bajo sospecha. Va DESPUÉS de la de
            #  contratos ajenos, que es más específica.
            # ═══════════════════════════════════════════════════════════
            try:
                _dictamen_sin_inventado = _neutralizar_contratos_inventados(
                    dictamen, str(data.eps or ""), texto_glosa=texto_base
                )
                if _dictamen_sin_inventado != dictamen:
                    dictamen = _dictamen_sin_inventado
            except Exception as _e_ci:
                logger.debug(f"[CONTRATO-INVENTADO] red final no aplicada: {_e_ci}")

            # ═══════════════════════════════════════════════════════════
            #  OT-001 (05-08-2026) — RED FINAL cláusula sin respaldo.
            #  Evidencia AU0401 FAMISANAR: "CLÁUSULA 4.2 DEL CONTRATO
            #  S-13-1-03-1-04958" con 0 cláusulas cargadas en la base.
            #  El contrato es real y es de FAMISANAR, así que las dos
            #  guardas de contratos lo dejan pasar; nadie miraba el
            #  número de cláusula.
            # ═══════════════════════════════════════════════════════════
            try:
                _dictamen_sin_clausula = _neutralizar_clausulas_sin_respaldo(
                    dictamen, str(data.eps or ""), texto_base
                )
                if _dictamen_sin_clausula != dictamen:
                    dictamen = _dictamen_sin_clausula
            except Exception as _e_cl:
                logger.debug(f"[CLAUSULA-SIN-RESPALDO] red final no aplicada: {_e_cl}")

            # ═══════════════════════════════════════════════════════════
            #  OT-015 (06-08-2026) — RED FINAL periodo inventado.
            #  Evidencia AU0401 COMPENSAR: la glosa no traía fecha y el
            #  dictamen salió con "EN EL PERIODO CORRESPONDIENTE AL AÑO
            #  2023". Un año equivocado desacredita el documento entero.
            # ═══════════════════════════════════════════════════════════
            try:
                _dictamen_sin_periodo = _neutralizar_periodo_inventado(
                    dictamen,
                    texto_base,
                    contexto_pdf=contexto_pdf,
                    # Las fechas del formulario también son del expediente:
                    # si el gestor las escribió, el año no es una invención.
                    fechas_expediente=" ".join(
                        str(getattr(data, campo, "") or "")
                        for campo in ("fecha_radicacion", "fecha_recepcion")
                    ),
                )
                if _dictamen_sin_periodo != dictamen:
                    dictamen = _dictamen_sin_periodo
            except Exception as _e_pi:
                logger.debug(f"[PERIODO-INVENTADO] red final no aplicada: {_e_pi}")

            # ═══════════════════════════════════════════════════════════
            #  OT-017 (06-08-2026) — comillas huérfanas. Evidencia FA0201
            #  de NUEVA EPS: «...SE RECHAZA LA GLOSA. "" SE SOLICITA...».
            #  Va de última: limpia lo que dejen las redes anteriores.
            # ═══════════════════════════════════════════════════════════
            try:
                _dictamen_sin_signos = _quitar_signos_vacios(dictamen)
                if _dictamen_sin_signos != dictamen:
                    dictamen = _dictamen_sin_signos
                    logger.info("[SIGNOS-VACIOS] comillas o paréntesis huérfanos removidos")
            except Exception as _e_sv:
                logger.debug(f"[SIGNOS-VACIOS] limpieza no aplicada: {_e_sv}")

            # ═══════════════════════════════════════════════════════════
            #  Ronda 3 (16-jun-2026) — RED FINAL CUPS falsos.
            #  Evidencia caso 4 (COOSALUD): "Verificar radicado 20260511"
            #  → la IA escribió "código CUPS 20260511" (es yyyymmdd, no
            #  CUPS). Se sustituye por "EL PROCEDIMIENTO FACTURADO".
            # ═══════════════════════════════════════════════════════════
            # 02-09-2026 — las pólizas, autorizaciones y radicados salen del
            # texto mientras corren las redes numéricas y vuelven intactos.
            _mapa_ids: dict[str, str] = {}
            try:
                dictamen, _mapa_ids = _enmascarar_identificadores(dictamen)
            except Exception as _e_ma:
                logger.debug(f"[IDENTIFICADORES] enmascarado no aplicado: {_e_ma}")
            try:
                _dictamen_sin_cups_falso = _neutralizar_cups_falsos(dictamen)
                if _dictamen_sin_cups_falso != dictamen:
                    dictamen = _dictamen_sin_cups_falso
            except Exception as _e_cf:
                logger.debug(f"[CUPS-FALSO] red final no aplicada: {_e_cf}")

            # ═══════════════════════════════════════════════════════════
            #  Ronda 32 (22-jul-2026) — RED FINAL factura citada como CUPS.
            #  Evidencia: los 4 casos de prueba del 22-jul ("CUPS 224871",
            #  "CUPS 225930", "CUPS 219004", "CUPS 220617") — en todos el
            #  número citado era la FACTURA. La red estática no distingue
            #  una factura de 6 dígitos de un CUPS real; esta compara
            #  contra la factura del expediente, que sí conocemos.
            # ═══════════════════════════════════════════════════════════
            try:
                _dictamen_sin_cups_factura = _neutralizar_cups_igual_factura(
                    dictamen, str(getattr(data, "numero_factura", "") or "")
                )
                if _dictamen_sin_cups_factura != dictamen:
                    dictamen = _dictamen_sin_cups_factura
            except Exception as _e_cfx:
                logger.debug(f"[CUPS-FACTURA] red final no aplicada: {_e_cfx}")

            # 31-08-2026 — LO QUE LA MÁQUINA CORRIGIÓ, A LA VISTA.
            # Las redes de abajo ya arreglan solas lo que la IA escribe mal, y
            # lo hacían EN SILENCIO: el dictamen salía limpio y nadie sabía
            # que se le habían quitado tres cosas. Se anota cada arreglo
            # comparando el texto antes y después — sin tocar ninguna red, que
            # siguen siendo funciones puras de texto a texto.
            _correcciones: list[str] = []
            # Lo que se corrigió ANTES de llegar aquí (la ficha contractual
            # pisando el XML del modelo) también es una corrección que el
            # gestor tiene que ver.
            _correcciones += list(locals().get("_correcciones_previas") or [])
            if locals().get("_quito_la_causal_del_servicio"):
                _correcciones.append(
                    "Quité del recuadro del servicio el código de la causal de la "
                    "glosa. Una causal no es el código del procedimiento, y "
                    "presentarla así deja al hospital en evidencia."
                )

            # ═══════════════════════════════════════════════════════════
            #  Ronda 35 (25-08-2026) — RED FINAL CUPS sin respaldo.
            #  Lote de 117 dictámenes de recepción: 19 citaron un CUPS
            #  inexistente. El archivo de recepción no trae columna de
            #  CUPS, así que la IA rellenó el hueco: el mismo 734101 salió
            #  como "radiografía de maxilar inferior" y como "radiografía
            #  de pierna". Se retira el número cuando no está en lo que la
            #  IA leyó NI se puede verificar en el catálogo.
            # ═══════════════════════════════════════════════════════════
            # 31-08-2026 — la causal de ESTA glosa, fuera del cuerpo.
            try:
                _sin_causal_propia = _quitar_causal_propia_del_cuerpo(
                    dictamen, str(locals().get("codigo_det") or "")
                )
                if _sin_causal_propia != dictamen:
                    dictamen = _sin_causal_propia
                    _correcciones.append(
                        "El escrito presentaba el código de la glosa como si fuera "
                        "el del procedimiento. Lo retiré: una causal de la entidad "
                        "nunca es el CUPS del servicio, y presentarla así deja ver "
                        "que el dictamen confundió las dos cosas."
                    )
            except Exception as _e_cp:
                logger.debug(f"[CAUSAL-PROPIA] red no aplicada: {_e_cp}")

            # 01-09-2026 — y la misma pasada, dirigida al renglón del servicio.
            try:
                _linea_ok = _limpiar_linea_servicio_objetado(
                    dictamen, str(locals().get("codigo_det") or "")
                )
                if _linea_ok != dictamen:
                    dictamen = _linea_ok
                    logger.info("[LINEA-SERVICIO] causal retirada del renglón del servicio")
            except Exception as _e_ls:
                logger.debug(f"[LINEA-SERVICIO] red no aplicada: {_e_ls}")

            # 28-09-2026 — si al final el escrito de una CL con plantilla del
            # banco sigue sin la razón clínica (la IA ignoró la regla ④, o la
            # puso después del cierre y se recortó), se dice en «Revisado».
            try:
                from app.services.few_shot_gold import (
                    es_modo_plantilla as _modo_plantilla_f,
                    tiene_razon_clinica as _razon_clinica_f,
                )

                if (
                    str(locals().get("codigo_det") or "").upper().startswith("CL")
                    and _modo_plantilla_f(locals().get("_ejemplos_gold") or [])
                    and not _razon_clinica_f(
                        _solo_texto_argumento(dictamen) or dictamen,
                        sin_soportes=bool(locals().get("_aviso_expediente_vacio")),
                    )
                ):
                    _correcciones.append(
                        "OJO: el escrito copia la plantilla de pertinencia del banco HUS y no "
                        "trae la razón clínica del servicio objetado. Antes de radicar, agregue "
                        "por qué hacía falta, con el documento, la página y la fecha de los "
                        "soportes: es lo que la entidad objeta."
                    )
            except Exception as _e_r4f:
                logger.debug(f"[REGLA-4] aviso final no aplicado: {_e_r4f}")

            # 29-09-2026 (GL-4680) — si el escrito sale con dos encabezados
            # «ESE HUS NO ACEPTA…», se dice. No se reescribe ni se reintenta
            # (ver `validador_dictamen._RE_ENCABEZADO_DE_LA_CASA`): cuál bloque
            # queda y cómo se une el otro lo decide el auditor.
            try:
                if _escrito_con_dos_encabezados(dictamen):
                    _correcciones.append(
                        "OJO: el escrito tiene dos encabezados «ESE HUS NO ACEPTA…» y se lee "
                        "como dos escritos pegados. Antes de radicar, deje uno solo y pase el "
                        "otro bloque a un párrafo del mismo escrito, sin borrar lo que dice: "
                        "ahí suele estar la razón clínica."
                    )
            except Exception as _e_enc:
                logger.debug(f"[DOS-ENCABEZADOS] aviso final no aplicado: {_e_enc}")

            # 01-09-2026 (GL-149) — CIFRAS QUE NADIE CALCULÓ.
            try:
                # Si el argumento no lo escribió la IA (plantilla fija,
                # abstención), no hay «modelo hablando de plata» que vigilar.
                _es_de_la_ia = str(locals().get("modelo_usado") or "") not in (
                    "texto_fijo",
                    "abstencion",
                    "plantilla",
                )
                _respaldo_plata = " ".join(
                    str(x or "")
                    for x in (
                        (locals().get("_ficha_vig") or {}).get("tarifa"),
                        locals().get("_parr_tar"),
                    )
                )
                _plata = (
                    _afirmacion_financiera_del_modelo(
                        _solo_texto_argumento(dictamen) or "", _respaldo_plata
                    )
                    if _es_de_la_ia
                    else []
                )
                if _plata:
                    # Con la fecha del RIPS (25-09-2026) el motor sí sabe la
                    # fecha: no se le dice al gestor que no la tiene.
                    _por_que = (
                        "El motor no tiene el tarifario ni la fecha del servicio"
                        if _fecha_servicio is None
                        else "El motor no hizo esa cuenta"
                    )
                    _correcciones.append(
                        "OJO: la argumentación afirma cosas de dinero que el motor "
                        "no calculó (" + ", ".join(_plata) + "). " + _por_que + ": a la "
                        "entidad le basta pedir la liquidación para tumbar la "
                        "respuesta. Bórrelas o respáldelas antes de radicar."
                    )
                    logger.warning(f"[PLATA-INVENTADA] el modelo escribió: {_plata}")
            except Exception as _e_pi2:
                logger.debug(f"[PLATA-INVENTADA] red no aplicada: {_e_pi2}")

            # 08-09-2026 (caso 1, TA0701 COOSALUD) — EL ESCRITO CONTRA LA
            # FICHA DEL PROPIO MOTOR. Esto BLOQUEA, no avisa: el aviso de
            # «plata que el motor no calculó» ya había visto algo y el
            # dictamen salió igual con el sello verde.
            try:
                _contra = _contradice_la_ficha_contractual(
                    _solo_texto_argumento(dictamen) or "", locals().get("_ficha_vig")
                )
                if _contra:
                    _detalle = "; ".join(_contra)
                    dictamen = dictamen.rstrip() + (
                        '<div style="background:#fee2e2;border-left:4px solid #dc2626;'
                        'padding:16px;margin:15px 0;border-radius:8px;">'
                        '<h4 style="color:#991b1b;margin:0 0 8px 0;">EL ESCRITO '
                        "CONTRADICE LA TARIFA PACTADA QUE TIENE EL MOTOR</h4>"
                        '<p style="font-size:13px;line-height:1.7;color:#7f1d1d;margin:0;">'
                        f"La argumentación {_detalle}. El contrato está cargado en el "
                        "motor y sale impreso en el recuadro de este mismo dictamen: a "
                        "la entidad le basta leerlo —o abrir su copia del contrato— "
                        "para tumbar la respuesta sin discutir el fondo. En una glosa "
                        "de tarifa, eso es concederle lo que objetó. <b>Corrija la "
                        "argumentación para que hable de la tarifa pactada real antes "
                        "de radicar.</b></p></div>"
                    )
                    _correcciones.append(
                        "OJO: la argumentación contradice el contrato que el motor "
                        f"tiene cargado ({_detalle}). El dictamen quedó marcado como "
                        "NO listo para radicar."
                    )
                    logger.warning(f"[CONTRADICE-FICHA] {_detalle}")
            except Exception as _e_cf3:
                logger.debug(f"[CONTRADICE-FICHA] red no aplicada: {_e_cf3}")

            # 15-09-2026 (mesa de pruebas, tanda 2) — UNA GLOSA DE TARIFA SIN
            # UNA SOLA CIFRA. Los cinco dictámenes de tarifa se ratificaron y
            # el defecto era el mismo: afirmaban que el valor «se ajusta» o
            # «corresponde EXACTAMENTE» sin escribir un número. Esto BLOQUEA,
            # como la red de arriba: el motor ya le entrega a la IA la
            # liquidación del CUPS (ver `contexto_tarifa_oficial`), así que un
            # escrito sin cuenta es un escrito que no la usó.
            try:
                _sin_cuenta = _glosa_de_tarifa_sin_una_cifra(
                    _solo_texto_argumento(dictamen) or "",
                    str(locals().get("codigo_det") or ""),
                )
                if _sin_cuenta:
                    dictamen = dictamen.rstrip() + (
                        '<div style="background:#fee2e2;border-left:4px solid #dc2626;'
                        'padding:16px;margin:15px 0;border-radius:8px;">'
                        '<h4 style="color:#991b1b;margin:0 0 8px 0;">LA RESPUESTA DE '
                        "TARIFA NO TRAE UNA SOLA CIFRA</h4>"
                        '<p style="font-size:13px;line-height:1.7;color:#7f1d1d;margin:0;">'
                        "El escrito afirma que el valor facturado se ajusta a la tarifa "
                        "y no exhibe la liquidación: ni el código, ni las UVB, ni la "
                        "multiplicación, ni el resultado. En una glosa de tarifa gana "
                        "quien hace la cuenta — a la entidad le basta pedir la "
                        "liquidación para ratificar. <b>Agregue la cuenta antes de "
                        "radicar.</b></p></div>"
                    )
                    _correcciones.append(
                        "OJO: es una glosa de tarifa y la respuesta no trae una sola "
                        "cifra. El dictamen quedó marcado como NO listo para radicar."
                    )
                    logger.warning("[TARIFA-SIN-CUENTA] escrito de tarifa sin liquidación")
            except Exception as _e_sc:
                logger.debug(f"[TARIFA-SIN-CUENTA] red no aplicada: {_e_sc}")

            # 15-09-2026 (tanda 5) — LA CUENTA QUE EL MOTOR YA HIZO. La red de
            # arriba se conformaba con una cifra cualquiera, y el valor objetado
            # repetido de vuelta contaba como cifra. Esta pregunta lo único que
            # importa: el motor liquidó el CUPS y se lo entregó a la IA, ¿la IA
            # lo usó? Si no, no se radica.
            try:
                _sin_la_cuenta_del_motor = _la_liquidacion_calculada_no_aparece(
                    _solo_texto_argumento(dictamen) or "",
                    str(getattr(data, "tabla_excel", "") or ""),
                    str(locals().get("codigo_det") or ""),
                )
                _ct_lq = locals().get("_cuenta_tarifa")
                if _sin_la_cuenta_del_motor and getattr(_ct_lq, "decide_el_auditor", False):
                    # 08-10-2026 (revisión del cambio del 07-10). El motor SÍ hizo
                    # la cuenta con el contrato vigente y le da la razón a la
                    # entidad (`generador.tarifas`, «favorece a la entidad»): un
                    # escrito que pide el 100 % no es un dato que falta, es un
                    # defecto. Queda NO LISTO como antes del 07-10, con su recuadro
                    # rojo, y la decisión de cuánto defender es del auditor.
                    dictamen = dictamen.rstrip() + (
                        '<div style="background:#fee2e2;border-left:4px solid #dc2626;'
                        'padding:16px;margin:15px 0;border-radius:8px;">'
                        '<h4 style="color:#991b1b;margin:0 0 8px 0;">EL MOTOR HIZO LA '
                        "CUENTA Y EL ESCRITO NO LA MUESTRA</h4>"
                        '<p style="font-size:13px;line-height:1.7;color:#7f1d1d;margin:0;">'
                        "El motor liquidó este servicio con el contrato que regía el día "
                        "del servicio y la cuenta le da la razón a la entidad (lo dice el "
                        "recuadro «LA CUENTA DE LA TARIFA FAVORECE A LA ENTIDAD»). El "
                        "escrito pide el pago íntegro sin ninguna cifra. <b>Decida con el "
                        "área cuánto se defiende y escriba la cuenta antes de radicar.</b>"
                        "</p></div>"
                    )
                    _correcciones.append(
                        "OJO: el motor hizo la cuenta con el contrato y le da la razón a la "
                        "entidad, y el escrito pide el pago íntegro. El dictamen quedó "
                        "marcado como NO listo para radicar."
                    )
                elif _sin_la_cuenta_del_motor:
                    # 07-10-2026: es un dato que falta, no un defecto del texto.
                    # Con contrato vigente y el CUPS en su anexo, el motor pone él
                    # mismo la cuenta (`_parrafo_tarifario_determinista`) y esto no
                    # sale. Sale cuando no pudo: sin fecha, con el contrato
                    # vencido, sin contrato o sin el CUPS en el anexo. Qué tarifa
                    # rige entonces es plata del hospital y lo decide el auditor;
                    # el aviso le da la liquidación del tarifario como referencia.
                    #
                    # 08-10-2026: sin la frase «contrato vigente», que la red del
                    # contrato vencido (`_no_afirmar_contrato_vencido`) reescribía
                    # en «CONTRATO QUE RIGIÓ LA RELACIÓN ENTRE LAS PARTES».
                    from html import escape as _esc_lq

                    try:
                        from app.services.tarifas_oficiales import (
                            contexto_de_los_cups_del_texto as _liq_ref,
                        )

                        _referencia = _liq_ref(str(getattr(data, "tabla_excel", "") or ""))
                    except Exception:  # noqa: BLE001 — sin la referencia, el aviso igual
                        _referencia = ""
                    dictamen = dictamen.rstrip() + (
                        '<div style="background:#fef3c7;border-left:4px solid #b45309;'
                        'padding:16px;margin:15px 0;border-radius:8px;">'
                        '<h4 style="color:#92400e;margin:0 0 8px 0;">⚠ COMPLETE LA CUENTA '
                        "DE TARIFA ANTES DE RADICAR</h4>"
                        '<p style="font-size:13px;line-height:1.7;color:#78350f;margin:0;">'
                        "El motor no pudo hacer la cuenta con el contrato que regía el día "
                        "del servicio, y por eso no la escribió. En una glosa de tarifa "
                        "gana quien hace la cuenta: escriba en el escrito la tarifa que "
                        "rige, las UVB o la multiplicación y el total, y compárelos con lo "
                        "facturado. Es un dato que falta, no un error del escrito."
                        + (
                            "<br><b>Como referencia, el tarifario oficial da:</b> "
                            + _esc_lq(" ".join(str(_referencia).split())[:400])
                            if _referencia
                            else ""
                        )
                        + "</p></div>"
                    )
                    # Sin «antes de radicar»: eso la pantalla lo pinta en la caja
                    # «Revise», y el dato ya va en la franja del veredicto.
                    _correcciones.append(
                        "OJO: es una glosa de tarifa y el motor no pudo hacer la cuenta "
                        "con el contrato que regía ese día: la cifra queda como dato por "
                        "completar (lo dice el recuadro ámbar)."
                    )
                    logger.warning("[LIQUIDACION-IGNORADA] la IA no usó la cuenta del motor")
            except Exception as _e_lq:
                logger.debug(f"[LIQUIDACION-IGNORADA] red no aplicada: {_e_lq}")

            # 15-09-2026 — ¿EL ESCRITO CONTESTA LO QUE LE PREGUNTARON?
            # La glosa del traslado en ambulancia pedía «la resolución interna de
            # tarifas» y el dictamen habló de la historia clínica, con siete
            # resoluciones y el sello verde. Todas las mallas del motor estaban en
            # verde y la glosa se perdía igual, porque la entidad da por no
            # contestado lo que no le nombran y descuenta sin entrar al fondo.
            #
            # El listón es bajo a propósito: basta con que el escrito nombre UNA de
            # las palabras que distinguen el reclamo. No se califica la redacción —
            # se caza al escrito que se fue por otro lado por completo.
            #
            # 28-09-2026 — y ahora también con la observación de la entidad, la
            # frase que la caja de conceptos pone al final del texto (corrida de la
            # tarde de la HUS0000538275: el AU0602 y el CL0101 contestaron otra
            # cosa y salieron en verde). Ver `lo_que_pide_la_entidad`. El escrito
            # se lee sin la tabla ni la relación de soportes (`_solo_texto_argumento`).
            try:
                from html import escape as _esc_html

                from app.services.lo_que_pide_la_entidad import (
                    el_escrito_contesta,
                    lo_que_echa_de_menos,
                    por_que_no_contesta,
                )

                # Solo en una defensa que redactó la IA (revisión del 28-09). Una
                # aceptación (RE9702), una extemporánea o una abstención son textos
                # fijos: no contestan la objeción porque no la discuten, y bloquearlas
                # mandaba el recuadro rojo hasta la celda del Excel que se radica.
                _defensa_de_la_ia = (
                    str(locals().get("modo_resp") or "defender") == "defender"
                    and not locals().get("es_extemporanea")
                    and str(locals().get("modelo_usado") or "")
                    not in ("texto_fijo", "abstencion", "plantilla")
                )
                _reclamo_eps = lo_que_echa_de_menos(str(getattr(data, "tabla_excel", "") or ""))
                if not _defensa_de_la_ia:
                    _reclamo_eps = {}
                _argumento_eps = _solo_texto_argumento(dictamen) or ""
                if _reclamo_eps and not el_escrito_contesta(_argumento_eps, _reclamo_eps):
                    _por_que = por_que_no_contesta(_argumento_eps, _reclamo_eps)
                    dictamen = dictamen.rstrip() + (
                        '<div style="background:#fee2e2;border-left:4px solid #dc2626;'
                        'padding:16px;margin:15px 0;border-radius:8px;">'
                        '<h4 style="color:#991b1b;margin:0 0 8px 0;">EL ESCRITO NO HABLA '
                        "DE LO QUE LA ENTIDAD PIDIÓ</h4>"
                        '<p style="font-size:13px;line-height:1.7;color:#7f1d1d;margin:0;">'
                        f"{_esc_html(_por_que)} Responde a otra cosa —normalmente al tipo de "
                        "glosa, no a esta glosa— y cita normas correctas sobre un asunto que "
                        "nadie discutió. La entidad lo lee, ve que no le contestaron, y "
                        "ratifica sin entrar al fondo. <b>Use «Refinar con IA» y pídale que "
                        "conteste eso, con esas palabras.</b></p></div>"
                    )
                    # «antes de radicar»: con eso la pantalla lo pone en «Revise», no
                    # en «Revisado» («no hace falta que haga nada»).
                    _correcciones.append(
                        f"OJO: {_por_que} Contéstelo antes de radicar: el dictamen quedó "
                        "marcado como NO listo."
                    )
                    logger.warning(
                        f"[NO-CONTESTA] la entidad {'objeta' if _reclamo_eps.get('origen') else 'pide'} "
                        f"«{_reclamo_eps['objeto'][:60]}» y el escrito no lo contesta"
                    )
            except Exception as _e_tsc:
                logger.debug(f"[NO-CONTESTA] red no aplicada: {_e_tsc}")

            # 15-09-2026 — JURAR QUE SE CUMPLE UN ANEXO QUE NO SE PUEDE LEER.
            # Tres de los cinco dictámenes de la tanda 1 (soportes) se
            # defendieron así. Se levanta sola cuando el anexo se cargue.
            try:
                _sin_anexo = _afirma_cumplir_un_anexo_que_no_se_puede_leer(
                    _solo_texto_argumento(dictamen) or ""
                )
                if _sin_anexo:
                    dictamen = dictamen.rstrip() + (
                        '<div style="background:#fee2e2;border-left:4px solid #dc2626;'
                        'padding:16px;margin:15px 0;border-radius:8px;">'
                        '<h4 style="color:#991b1b;margin:0 0 8px 0;">AFIRMA CUMPLIR UN '
                        "ANEXO QUE EL MOTOR NO PUEDE LEER</h4>"
                        '<p style="font-size:13px;line-height:1.7;color:#7f1d1d;margin:0;">'
                        "El escrito jura cumplir un anexo técnico de soportes que el "
                        "motor no tiene cargado. Ese anexo es el que dice qué soportes "
                        "son exigibles y es el que decide una glosa de soportes: a la "
                        "entidad le basta abrirlo para tumbar la respuesta. <b>Relacione "
                        "los soportes que SÍ están en el expediente, con su folio, en "
                        "vez de jurar que se cumple la lista completa.</b></p></div>"
                    )
                    _correcciones.append(
                        "OJO: el escrito afirma cumplir un anexo técnico que el motor no "
                        "tiene cargado. El dictamen quedó marcado como NO listo para radicar."
                    )
                    logger.warning("[ANEXO-NO-CARGADO] el escrito jura cumplir un anexo")
            except Exception as _e_anx:
                logger.debug(f"[ANEXO-NO-CARGADO] red no aplicada: {_e_anx}")

            # 08-09-2026 (caso 1) — LA CIFRA QUE DICE EL ESCRITO. La glosa
            # objetaba $19.500 y el texto radicable decía «POR UN VALOR
            # OBJETADO DE $ 19.». La entidad tiene la factura: ve que el
            # número no cuadra y desestima sin entrar al fondo.
            try:
                # 30-09-2026 (batería, B10 y B11): cada sección de otro código
                # se compara con el valor que el motor le dio a SU código —el
                # propio si el reparto es seguro; si no, el de la glosa entera,
                # como en `multi_codigo._generar_seccion_codigo`—.
                _valor_de_cada_codigo: dict[str, str] = {}
                if len(codigos_detectados) > 1:
                    from app.services.multi_codigo import valores_por_codigo as _vpc_cq

                    _reparto_cq = _vpc_cq(texto_base, codigos_detectados)
                    _glosa_entera_cq = str(locals().get("valor_de_la_glosa") or "")
                    _valor_de_cada_codigo = {
                        c: _reparto_cq.get(c) or _glosa_entera_cq for c in codigos_detectados
                    }
                    _valor_de_cada_codigo[codigo_det] = str(locals().get("valor_raw") or "")
                _cifras_malas = _cifra_del_escrito_no_es_la_de_la_glosa(
                    dictamen, locals().get("valor_raw"), _valor_de_cada_codigo
                )
                if _cifras_malas:
                    _det_c = "; ".join(_cifras_malas)
                    dictamen = dictamen.rstrip() + (
                        '<div style="background:#fee2e2;border-left:4px solid #dc2626;'
                        'padding:16px;margin:15px 0;border-radius:8px;">'
                        '<h4 style="color:#991b1b;margin:0 0 8px 0;">LA CIFRA DEL '
                        "ESCRITO NO ES LA DE LA GLOSA</h4>"
                        '<p style="font-size:13px;line-height:1.7;color:#7f1d1d;margin:0;">'
                        f"En el texto que se radica, {_det_c}. La entidad tiene la "
                        "factura: le basta comparar para desestimar la respuesta sin "
                        "entrar en el fondo. <b>Corrija la cifra antes de radicar.</b>"
                        "</p></div>"
                    )
                    _correcciones.append(
                        f"OJO: la cifra del escrito no cuadra con la glosa ({_det_c}). "
                        "El dictamen quedó marcado como NO listo para radicar."
                    )
                    logger.warning(f"[CIFRA-QUE-NO-CUADRA] {_det_c}")
            except Exception as _e_cq:
                logger.debug(f"[CIFRA-QUE-NO-CUADRA] red no aplicada: {_e_cq}")

            # 06-10-2026 (caso N17; decisión de Yesid, «sin adivinar»). Si el
            # valor de la glosa mezcla las dos formas de escribir cifras
            # («1.234,567.00»), el motor no lo convierte y el escrito no se
            # radica hasta que el auditor ponga la cifra.
            try:
                _cifra_dudosa = _valor_sin_formato_claro(locals().get("valor_raw"))
                if _cifra_dudosa:
                    from html import escape as _esc_vd

                    dictamen = dictamen.rstrip() + (
                        '<div style="background:#fee2e2;border-left:4px solid #dc2626;'
                        'padding:16px;margin:15px 0;border-radius:8px;">'
                        '<h4 style="color:#991b1b;margin:0 0 8px 0;">EL VALOR DE LA GLOSA '
                        "NO SE PUEDE LEER SIN ADIVINAR</h4>"
                        '<p style="font-size:13px;line-height:1.7;color:#7f1d1d;margin:0;">'
                        "La glosa trae el valor objetado escrito así: "
                        f"«{_esc_vd(_cifra_dudosa)}». Mezcla puntos y comas de una forma "
                        "que no dice cuáles son los miles y cuáles los centavos, y el "
                        "motor no lo convirtió para no cambiar la plata. <b>Escriba el "
                        "valor objetado en pesos colombianos (por ejemplo, $ 1.234.567) "
                        "y vuelva a analizar, o corríjalo en el escrito antes de "
                        "radicar.</b></p></div>"
                    )
                    _correcciones.append(
                        f"OJO: el valor de la glosa («{_cifra_dudosa}») no se puede leer "
                        "sin adivinar. El dictamen quedó marcado como NO listo para radicar."
                    )
                    logger.warning(f"[VALOR-DUDOSO] {_cifra_dudosa}")
            except Exception as _e_vd:
                logger.debug(f"[VALOR-DUDOSO] red no aplicada: {_e_vd}")

            # 02-09-2026 — TRIAGE, CIE-10 O FECHAS QUE NINGÚN PDF TRAE.
            try:
                _clinico = _hechos_clinicos_sin_respaldo(
                    _solo_texto_argumento(dictamen) or "", contexto_pdf or ""
                )
                if _clinico:
                    _correcciones.append(
                        "OJO: el escrito afirma datos clínicos que no están en ningún "
                        "PDF aportado (" + ", ".join(_clinico) + "). Si la entidad abre "
                        "la historia y no los encuentra, no pierde la glosa: expone al "
                        "hospital. Compruébelos en la historia clínica o bórrelos."
                    )
                    logger.warning(f"[CLINICO-SIN-RESPALDO] {_clinico}")
            except Exception as _e_cl:
                logger.debug(f"[CLINICO-SIN-RESPALDO] red no aplicada: {_e_cl}")

            _codigos_rotulados: list[str] = []
            try:
                _codigo_del_renglon = (
                    _servicio_del_renglon_del_concepto(texto_base or "") or ("", "")
                )[0]
                _dictamen_cups_respaldado = _neutralizar_cups_sin_respaldo(
                    dictamen,
                    _evidencia_leida,
                    str(locals().get("codigo_det") or ""),
                    _codigos_rotulados,
                    codigo_del_renglon=_codigo_del_renglon,
                )
                if _dictamen_cups_respaldado != dictamen:
                    dictamen = _dictamen_cups_respaldado
                    _correcciones.append(
                        "Retiré códigos que el escrito llamaba CUPS y no están en el "
                        "catálogo oficial. La entidad cruza los CUPS contra su sistema: "
                        "uno que no encuentre le sirve para ratificar la glosa."
                    )
                    # 28-08-2026 — EL SELLO TIENE QUE HABLAR DEL TEXTO FINAL.
                    # Dictamen GL-134 corrido en el hospital: la red ya había
                    # quitado el rótulo de CUPS al 380125 —en el escrito quedó
                    # como «código»— y aun así el sello seguía diciendo
                    # «CUPS_INEXISTENTE · CUPS 380125» en severidad ALTA.
                    # El motivo: el revisor de citas corre ANTES que las redes,
                    # así que describía una versión del documento que ya no
                    # existe. El gestor lee un hallazgo grave sobre algo que ya
                    # no está — y de ahí a no creerle al sello hay un paso.
                    # Se vuelve a revisar, como ya se hacía tras descomillar.
                    try:
                        verif_citas = _vc(
                            _sin_la_voz_del_motor(dictamen),
                            eps=str(data.eps or ""),
                            evidencia=_evidencia_leida,
                            documentos_recibidos=_recibidos,
                            primer_dia_del_servicio=locals().get("_primer_dia"),
                        )
                    except Exception as _e_rev:
                        logger.debug(f"[CUPS-SIN-RESPALDO] no se pudo re-revisar: {_e_rev}")
            except Exception as _e_csr:
                logger.debug(f"[CUPS-SIN-RESPALDO] red final no aplicada: {_e_csr}")
            try:
                dictamen = _desenmascarar(dictamen, _mapa_ids)
            except Exception as _e_dm:
                logger.debug(f"[IDENTIFICADORES] desenmascarado no aplicado: {_e_dm}")

            # Ronda 22 — RED FINAL: norma citada para el tema equivocado
            # (caso ECOOPSOS: Ley 1388/2010 —cáncer— citada para discapacidad
            # auditiva). Defensa en profundidad de la regla 8.terdecies.
            try:
                _dictamen_norma_ok = _corregir_norma_mal_aplicada(dictamen)
                if _dictamen_norma_ok != dictamen:
                    dictamen = _dictamen_norma_ok
            except Exception as _e_nm:
                logger.debug(f"[NORMA-TEMA-EQUIVOCADO] red final no aplicada: {_e_nm}")

            # Foto del texto antes de las tres redes de normas, para saber
            # después si hay que volver a revisar las citas.
            _dictamen_antes_de_las_redes_de_normas = dictamen

            # 25-08-2026 — RED FINAL: norma real citada con el año cambiado
            # ("Resolución 3100 de 2020" cuando es de 2019). La entidad no
            # la encuentra y la trata como inventada.
            try:
                _dictamen_anio_ok = _corregir_anio_de_norma(dictamen)
                if _dictamen_anio_ok != dictamen:
                    dictamen = _dictamen_anio_ok
                    _correcciones.append(
                        "Corregí el año de una norma real que estaba citada con el año "
                        "cambiado. Es el primer dato que la entidad verifica; si no la "
                        "encuentra, la trata como inventada."
                    )
            except Exception as _e_na:
                logger.debug(f"[NORMA-ANIO-EQUIVOCADO] red final no aplicada: {_e_na}")

            # 25-08-2026 — RED FINAL: el «de» que el modelo se come
            # («LEVANTAMIENTO LA GLOSA», «ARTÍCULO 17 LA LEY»). Va de última
            # para que también repare lo que dejen las redes anteriores.
            # 25-08-2026 — RED FINAL: norma derogada citada sin decir desde
            # cuándo (Res. 2275/2023, derogada por la 948/2026 el 14-05-2026).
            # No se reemplaza: se completa con la regla de la fecha.
            try:
                _dictamen_derogada_ok = _completar_norma_derogada(dictamen)
                if _dictamen_derogada_ok != dictamen:
                    dictamen = _dictamen_derogada_ok
                    _correcciones.append(
                        "Le puse a una norma derogada su fecha de derogatoria y cuál "
                        "rige hoy. No la quité: para un servicio anterior esa ERA la "
                        "norma aplicable. Así la entidad no puede responder «esa "
                        "resolución está derogada»."
                    )
            except Exception as _e_nd:
                logger.debug(f"[NORMA-DEROGADA] red final no aplicada: {_e_nd}")

            # 25-08-2026 — RED FINAL: artículo equivocado de una norma real.
            # El Art. 20 del Decreto 4747 es el del RIPS; el del trámite de
            # glosas es el 23. Salió en el 100 % de las ratificaciones.
            try:
                _dictamen_art_ok = _corregir_articulo_mal_citado(dictamen)
                if _dictamen_art_ok != dictamen:
                    dictamen = _dictamen_art_ok
                    _correcciones.append(
                        "Corregí el artículo de una norma real: estaba citado el de al "
                        "lado. El art. 20 del Decreto 4747 es el del RIPS; el del "
                        "trámite de glosas es el 23."
                    )
            except Exception as _e_am:
                logger.debug(f"[ARTICULO-MAL-CITADO] red final no aplicada: {_e_am}")

            # 09-09-2026 (caso 5) — EL RESTO QUE DEJA UNA CORRECCIÓN QUE CORTA
            # MAL. Va DESPUÉS de todas las redes que reescriben citas, porque
            # limpia lo que ellas dejan: un «ART.» sin número, pegado al
            # arranque de la norma siguiente («…LEY 1438 DE 2011 ART. EL
            # DECRETO 780…»). Se avisa además de limpiar: el artículo que se
            # perdió puede hacerle falta al gestor.
            try:
                _sin_huerfano, _hubo_huerfano = _quitar_articulo_huerfano(dictamen)
                if _hubo_huerfano:
                    dictamen = _sin_huerfano
                    _correcciones.append(
                        "Una corrección anterior cortó una cita a mitad y dejó un "
                        "«ART.» sin número delante de la norma siguiente. Retiré ese "
                        "resto para que el escrito no salga con una cita rota. Si el "
                        "artículo que se perdió le hacía falta al argumento, agrégalo "
                        "a mano antes de radicar."
                    )
            except Exception as _e_ah:
                logger.debug(f"[ART-HUERFANO] red final no aplicada: {_e_ah}")

            # 31-08-2026 — LA SEGUNDA OBJECIÓN QUE NADIE CONTESTÓ (CL4506).
            # No se escribe el argumento que falta: se avisa. El gestor sabe
            # defender un tope contractual; lo que no puede es adivinar que el
            # dictamen se saltó media glosa.
            try:
                _sin_contestar = _objeciones_sin_contestar(texto_base, dictamen)
                for _obj in _sin_contestar:
                    _correcciones.append(
                        f"OJO: la glosa también objeta {_obj} y el dictamen no lo "
                        "responde. Lo que no se contesta se ratifica: complételo "
                        "antes de radicar."
                    )
                if _sin_contestar:
                    logger.info(
                        f"[OBJECION-SIN-CONTESTAR] {len(_sin_contestar)} objecion(es) "
                        f"sin respuesta: {_sin_contestar}"
                    )
            except Exception as _e_os:
                logger.debug(f"[OBJECION-SIN-CONTESTAR] red no aplicada: {_e_os}")

            # 31-08-2026 — PERTINENCIA QUIRÚRGICA SIN LA NOTA OPERATORIA.
            # No se escribe la justificación clínica que falta: eso sería
            # inventar historia clínica. Se avisa, que es lo que el gestor
            # necesita para ir a buscarla antes de radicar.
            try:
                if _nota_operatoria_sin_citar(codigo_det, texto_base, contexto_pdf or "", dictamen):
                    _correcciones.append(
                        "OJO: es una glosa de pertinencia quirúrgica, la nota "
                        "operatoria está entre los soportes y el dictamen no la "
                        "cita. La autonomía médica sola no sostiene esta defensa: "
                        "traiga del expediente lo que escribió el cirujano, con "
                        "folio y fecha, antes de radicar."
                    )
                    logger.info("[NOTA-OPERATORIA] pertinencia quirúrgica sin citar la nota")
            except Exception as _e_no:
                logger.debug(f"[NOTA-OPERATORIA] red no aplicada: {_e_no}")

            # 01-09-2026 (PRUEBA 3) — CLÁUSULAS TRANSCRITAS QUE NADIE LEYÓ.
            try:
                _clau_diferencias: list = []
                _dict_sin_clausulas, _clau_borradas = _clausulas_transcritas_sin_respaldo(
                    dictamen,
                    contexto_pdf or "",
                    eps=str(data.eps or ""),
                    diferencias=_clau_diferencias,
                )
                if _clau_borradas:
                    dictamen = _dict_sin_clausulas
                    _correcciones.extend(
                        _aviso_de_clausulas_borradas(len(_clau_borradas), _clau_diferencias)
                    )
                    logger.warning(f"[CLAUSULA-INVENTADA] borradas: {len(_clau_borradas)}")
            except Exception as _e_ci:
                logger.debug(f"[CLAUSULA-INVENTADA] red no aplicada: {_e_ci}")

            # 31-08-2026 — LA OBJECIÓN DE DINERO DESPACHADA CON UN ADJETIVO.
            try:
                if _objecion_de_dinero_con_relleno(texto_base, dictamen):
                    _correcciones.append(
                        "OJO: la glosa objeta el valor o el tope, y el dictamen lo "
                        "contesta con una frase de relleno («se ajusta a la "
                        "complejidad» y parecidas), sin número de contrato, sin "
                        "tarifa y sin exigir la cláusula del tope. Así se ratifica "
                        "sola: complete esos tres datos antes de radicar."
                    )
                    logger.info("[RELLENO-TARIFARIO] objeción de dinero sin datos duros")
            except Exception as _e_rt:
                logger.debug(f"[RELLENO-TARIFARIO] red no aplicada: {_e_rt}")

            # 28-08-2026 — EL SELLO TIENE QUE HABLAR DEL TEXTO FINAL (2.ª vez).
            # Ayer se arregló para la red de CUPS y quedó el mismo defecto en
            # las tres redes de normas —año equivocado, norma derogada,
            # artículo mal citado—: corren DESPUÉS de que se revisaron las
            # citas, así que el sello describe una versión del dictamen que ya
            # no existe. Caso concreto: la red le acaba de poner a la Res. 3047
            # de 2008 su fecha de derogatoria y quién la derogó, y el sello
            # seguiría avisando «NORMA_DEROGADA» de algo que el escrito ya
            # explica. Una sola revisión al final cubre las tres.
            try:
                if dictamen != _dictamen_antes_de_las_redes_de_normas:
                    verif_citas = _vc(
                        _sin_la_voz_del_motor(dictamen),
                        eps=str(data.eps or ""),
                        evidencia=_evidencia_leida,
                        documentos_recibidos=_recibidos,
                        primer_dia_del_servicio=locals().get("_primer_dia"),
                    )
            except Exception as _e_rn:
                logger.debug(f"[REDES-DE-NORMAS] no se pudo re-revisar: {_e_rn}")

            # 25-08-2026 — AVISO: la respuesta habla de la factura y la glosa
            # era de fondo (FA1606 = quién paga; FA0703 = si ya estaba en el
            # paquete). No se reescribe el argumento: se marca para que el
            # gestor lo devuelva antes de radicar.
            try:
                _dictamen_avisado = _avisar_si_contesta_la_forma(dictamen, str(codigo_det or ""))
                if _dictamen_avisado != dictamen:
                    dictamen = _dictamen_avisado
            except Exception as _e_cf2:
                logger.debug(f"[CONTESTA-LA-FORMA] aviso no aplicado: {_e_cf2}")

            # 25-08-2026 (3.ª auditoría, GL-129) — AVISO: no sabemos a quién le
            # estamos respondiendo. El dictamen salió con la entidad pagadora
            # en «OTRA / SIN DEFINIR» y aun así construyó una defensa normativa
            # específica. Sin saber el pagador no se puede afirmar qué contrato
            # rige, qué tarifa se pactó ni qué régimen aplica — y el gestor no
            # tiene cómo notarlo si el dictamen se lee bien redactado.
            try:
                _eps_final = str(getattr(data, "eps", "") or "").upper().strip()
                if _eps_final in ("", "OTRA", "SIN DEFINIR", "OTRA / SIN DEFINIR"):
                    if "NO SE IDENTIFICÓ LA ENTIDAD PAGADORA" not in dictamen:
                        logger.warning(
                            "[PAGADOR-SIN-IDENTIFICAR] el dictamen se generó sin saber la "
                            "entidad pagadora — se marcó para revisión del gestor."
                        )
                        dictamen = dictamen.rstrip() + (
                            "\n\n⚠ REVISAR ANTES DE RADICAR: NO SE IDENTIFICÓ LA ENTIDAD "
                            "PAGADORA (quedó como «OTRA / SIN DEFINIR»). Sin saber quién "
                            "es, no se puede afirmar qué contrato rige ni qué tarifa se "
                            "pactó: confirme la entidad antes de radicar."
                        )
            except Exception as _e_psi:
                logger.debug(f"[PAGADOR-SIN-IDENTIFICAR] aviso no aplicado: {_e_psi}")

            # 06-10-2026 (GL-4964) — LA FILA PEGADA ES DE OTRA FACTURA. Se usa
            # la del campo, que es la que escribió el auditor, y se avisa: el
            # escrito queda NO LISTO hasta que confirme cuál es.
            try:
                _campo_fact = str(getattr(data, "numero_factura", "") or "").strip()
                _otra_fact = factura_de_otra_fila(texto_base, _campo_fact)
                if _otra_fact and "LA FILA PEGADA ES DE OTRA FACTURA" not in dictamen:
                    logger.warning(
                        f"[FACTURA-DE-OTRA-FILA] el texto es de {_otra_fact} y el campo "
                        f"dice {_campo_fact}"
                    )
                    dictamen = dictamen.rstrip() + (
                        f"\n\n⚠ LA FILA PEGADA ES DE OTRA FACTURA: el texto de la glosa es "
                        f"de la {_otra_fact} y el campo «N° Factura» dice {_campo_fact.upper()}. "
                        f"Este escrito se armó con el expediente de la {_campo_fact.upper()}: "
                        "confirme cuál es y vuelva a analizar antes de radicar."
                    )
            except Exception as _e_fof:
                logger.debug(f"[FACTURA-DE-OTRA-FILA] aviso no aplicado: {_e_fof}")

            # 26-08-2026 — NO RADICAR SIN EL SOPORTE DE LA CAUSAL.
            # Nueve de cada diez dictámenes del lote del 25 afirmaban cosas de
            # la historia clínica sin un solo soporte anexo. El aviso existía
            # pero era genérico; ahora dice QUÉ falta y por qué importa en este
            # caso concreto, que es lo que hace que no se ignore.
            try:
                _faltan = self._falta_el_soporte_de_la_causal(
                    str(getattr(data, "numero_factura", "") or ""), str(codigo_det or "")
                )
                if _faltan:
                    _lista = _faltan[0] if len(_faltan) == 1 else " o ".join(_faltan)
                    logger.warning(
                        f"[FALTA-SOPORTE] {codigo_det}: no está {_lista} en el expediente "
                        "— el dictamen se marcó como NO listo para radicar."
                    )
                    dictamen = dictamen.rstrip() + (
                        f"\n\n⛔ NO RADICAR TODAVÍA: para responder una glosa {codigo_det} "
                        f"hace falta {_lista}, y no aparece en el expediente de la factura. "
                        "Este documento argumenta, pero no prueba: anexe el soporte antes "
                        "de radicarlo o la entidad ratifica la glosa."
                    )
            except Exception as _e_fs:
                logger.debug(f"[FALTA-SOPORTE] aviso no aplicado: {_e_fs}")

            # 29-09-2026 (GL-4675) — EL TEXTO DEL 17-09 SE RADICA COMPLETO O NO SE RADICA.
            # Lo que el texto no puede probar solo, el gestor lo completa antes:
            # en un FMQ, el acto de Costos que fija el precio (el corchete del
            # escrito) y que el expediente tenga la descripción quirúrgica y la
            # epicrisis que el escrito nombra; en un FMO, que lo objetado cuadre
            # con el precio del anexo. Es lo mismo que el bot pone en «Verificar
            # antes de radicar».
            try:
                if tipo_glosa == "SO_FACTURA_DE_COMPRA" and _fijo_compra:
                    _faltan_fc = list(_fijo_compra.get("faltan") or [])
                    _confirmar_fc = list(_fijo_compra.get("confirmar") or [])
                    _no_contesta_fc = list(_fijo_compra.get("no_contesta") or [])
                    if _no_contesta_fc:
                        # Es texto de la entidad: va escapado, como en el freno.
                        from html import escape as _esc_html

                        dictamen = dictamen.rstrip() + (
                            "\n\n⛔ EL ESCRITO NO HABLA DE LO QUE LA ENTIDAD PIDIÓ: la entidad "
                            "objeta además "
                            + "; ".join(f"«{_esc_html(x)}»" for x in _no_contesta_fc)
                            + ", y el texto del 17-09 no lo contesta. Contéstelo antes de "
                            "radicar: en auditoría, callar sobre un concepto es aceptarlo."
                        )
                    if _faltan_fc:
                        dictamen = dictamen.rstrip() + (
                            "\n\n⚠ FALTA UN DATO PARA EL TEXTO DE FACTURA DE COMPRA: "
                            + " ".join(_faltan_fc)
                        )
                    if _confirmar_fc:
                        dictamen = dictamen.rstrip() + (
                            "\n\n⛔ CONFIRME ESTE DATO ANTES DE RADICAR: " + " ".join(_confirmar_fc)
                        )
                    if _faltan_fc or _confirmar_fc or _no_contesta_fc:
                        _correcciones.append(
                            "OJO: el texto del 17-09 necesita algo que el motor no tiene "
                            "(lo dice el recuadro). Complételo antes de radicar."
                        )
            except Exception as _e_fc2:
                logger.debug(f"[FACTURA-DE-COMPRA] aviso no aplicado: {_e_fc2}")

            # 09-09-2026 (caso 4) — NO SE MANTIENE UNA RESPUESTA QUE NO EXISTE.
            # El texto fijo de ratificación abre afirmando que «se mantiene la
            # respuesta dada en trámite de la glosa inicial». Cuando en el
            # historial no hay ninguna respuesta anterior de esa factura, esa
            # primera frase es falsa — y es justo lo primero que la entidad va
            # a pedir para tumbar la ratificación completa.
            try:
                if es_ratificacion and "NO HAY RESPUESTA INICIAL REGISTRADA" not in dictamen:
                    _hubo_respuesta = _hay_respuesta_inicial_registrada(
                        getattr(data, "numero_factura", None)
                    )
                    # Solo False bloquea. `None` es «no se sabe» —factura que
                    # no está en el historial, o base no disponible— y con eso
                    # no se acusa a nadie de inventar.
                    if _hubo_respuesta is False:
                        logger.warning(
                            f"[RATIFICADA-SIN-RESPUESTA] factura "
                            f"{getattr(data, 'numero_factura', '')!r}: el escrito dice que "
                            "mantiene la respuesta inicial y el historial no tiene ninguna."
                        )
                        dictamen = dictamen.rstrip() + (
                            "\n\n⛔ NO HAY RESPUESTA INICIAL REGISTRADA. "
                            "Este escrito dice que se mantiene la respuesta dada a la glosa "
                            "inicial, y en el historial de esta factura no aparece ninguna "
                            "respuesta anterior. Es lo primero que la entidad va a pedir. "
                            "Antes de radicar: cargue la respuesta inicial si se dio por "
                            "fuera del motor, o —si de verdad nunca se respondió— conteste "
                            "el fondo de la objeción en vez de remitirse a un trámite que "
                            "no consta."
                        )
            except Exception as _e_rsr:
                logger.debug(f"[RATIFICADA-SIN-RESPUESTA] aviso no aplicado: {_e_rsr}")

            # 27-08-2026 — LA GLOSA DE SOPORTES SE CONTESTA CON EL FOLIO.
            # Va después del aviso de arriba a propósito: aquel dice que el
            # soporte NO está en el expediente; este dice que SÍ está (o que
            # se afirmó que estaba) y aun así el escrito no señala dónde.
            try:
                dictamen = _avisar_si_afirma_soportes_sin_probarlos(
                    dictamen,
                    str(codigo_det or ""),
                    str(getattr(data, "tabla_excel", "") or ""),
                    _evidencia_leida or "",
                    sin_numero_de_factura=not str(
                        getattr(data, "numero_factura", "") or ""
                    ).strip(),
                )
            except Exception as _e_sf:
                logger.debug(f"[SOPORTE-SIN-FOLIO] aviso no aplicado: {_e_sf}")

            # 26-08-2026 — EL AUDITOR DE LA EPS, ANTES DE RADICAR.
            # Se enchufa donde de verdad hace falta: cuando el revisor de citas
            # NO encontró nada. Ese es justo el caso que quemó esta semana —
            # tres auditorías destaparon defectos graves en dictámenes que
            # habían salido con el sello «citas verificadas · 0 hallazgos».
            # Cuando el revisor SÍ marca algo, el gestor ya tiene qué mirar y
            # este recordatorio sobraría.
            try:
                # El sello que va a ver el auditor ya está calculado más
                # arriba (`verif_citas`), y se calculó CON la evidencia leída.
                # Se lee ese mismo resultado en vez de volver a revisar: si se
                # revisara otra vez aquí, sería sin evidencia — y un folio
                # inventado no se vería. Si el revisor no pudo correr,
                # `verif_citas` es None y no se promete nada.
                _hallazgos_previos = (
                    len(verif_citas.get("issues") or []) if isinstance(verif_citas, dict) else -1
                )
                if _hallazgos_previos == 0:
                    from app.services.multi_agente import agente_auditor_eps

                    _adv = agente_auditor_eps(dictamen, str(codigo_det or ""), str(data.eps or ""))
                    _fl = _adv.get("flancos") or []
                    if _fl:
                        _lineas = "\n".join(
                            f"   · {x['flanco']}: {x['como_lo_tumbaria']}" for x in _fl[:6]
                        )
                        dictamen = dictamen.rstrip() + (
                            "\n\n⚠ ANTES DE RADICAR, LÉALO COMO EL AUDITOR DE LA ENTIDAD. "
                            "La revisión automática de citas no encontró nada, y eso no basta: "
                            "los defectos graves de agosto salieron en dictámenes con ese mismo "
                            "sello. Estos son los flancos por los que la entidad lo tumbaría:\n"
                            + _lineas
                        )
                        logger.info(
                            f"[AUDITOR-EPS] {codigo_det}: {len(_fl)} flanco(s) señalados "
                            "(el revisor de citas no había encontrado nada)."
                        )
            except Exception as _e_ae:
                logger.debug(f"[AUDITOR-EPS] no se aplicó: {_e_ae}")

            try:
                _dictamen_con_de = _reponer_preposicion_comida(dictamen)
                if _dictamen_con_de != dictamen:
                    dictamen = _dictamen_con_de
            except Exception as _e_pc:
                logger.debug(f"[PREPOSICION-COMIDA] red final no aplicada: {_e_pc}")

            # ═══════════════════════════════════════════════════════════
            #  Ronda 5 (16-jun-2026) — RED FINAL EPS inventada.
            #  Evidencia caso 4: con EPS=COOSALUD el dictamen escribió
            #  "EPS SaludCo" (nombre fabricado). Esta red sustituye
            #  cualquier "EPS X" donde X ≠ la EPS del input por "la
            #  entidad pagadora". NO toca el sintagma cuando la EPS del
            #  input es "OTRA / SIN DEFINIR" (no hay referencia).
            # ═══════════════════════════════════════════════════════════
            try:
                _dictamen_sin_eps_falsa = _neutralizar_eps_inventada(dictamen, str(data.eps or ""))
                if _dictamen_sin_eps_falsa != dictamen:
                    dictamen = _dictamen_sin_eps_falsa
            except Exception as _e_ei:
                logger.debug(f"[EPS-INVENTADA] red final no aplicada: {_e_ei}")

            # ═══════════════════════════════════════════════════════════
            #  Ronda 6 (16-jun-2026) — RED FINAL frases absurdas (fix J).
            #  Caso 10 PPL: "cualquier intento de rebatir será improcedente".
            #  Caso 12 Compensar: "Esta respuesta es definitiva y no admite
            #  rebatimiento alguno". Sin valor legal — la EPS siempre puede
            #  ratificar. Eliminadas antes de entregar.
            # ═══════════════════════════════════════════════════════════
            try:
                _dictamen_sin_absurdos = _neutralizar_frases_absurdas(dictamen)
                if _dictamen_sin_absurdos != dictamen:
                    dictamen = _dictamen_sin_absurdos
            except Exception as _e_fa:
                logger.debug(f"[FRASE-ABSURDA] red final no aplicada: {_e_fa}")

            # ═══════════════════════════════════════════════════════════
            #  Ronda 9 (17-jun-2026) — RED FINAL placeholders del template.
            #  Casos 14, 16 ronda 8: Llama 4 Scout copió literal "$X",
            #  "código YX", "paciente Z" del esqueleto del prompt en
            #  lugar de rellenarlos. Esta red los sustituye por frases
            #  neutras del estilo institucional HUS.
            # ═══════════════════════════════════════════════════════════
            try:
                _dictamen_sin_placeholders = _neutralizar_placeholders_template(dictamen)
                if _dictamen_sin_placeholders != dictamen:
                    dictamen = _dictamen_sin_placeholders
            except Exception as _e_pt:
                logger.debug(f"[PLACEHOLDERS-TEMPLATE] red final no aplicada: {_e_pt}")

            # ═══════════════════════════════════════════════════════════
            #  Ronda 11 (18-jun-2026) — RED FINAL alucinaciones del prompt.
            #  Evidencia: FAMISANAR CO0701 TRAMADOL $1.800 → la IA escribió
            #  "$100.000", "CUPS 1234", "GLOSA 12345", "Resolución 2641 de
            #  2024", "10 de enero de 2023". Esos placeholders venían de las
            #  reglas anti-alucinación del system prompt que los mostraban
            #  como EJEMPLOS prohibidos — la IA los copiaba (anti-patrón
            #  conocido). Las reglas se reescribieron en el mismo commit
            #  para no enseñar los ejemplos. Esta red es la malla final.
            # ═══════════════════════════════════════════════════════════
            try:
                _dictamen_sin_alucs = _neutralizar_alucinaciones_prompt(dictamen)
                if _dictamen_sin_alucs != dictamen:
                    dictamen = _dictamen_sin_alucs
            except Exception as _e_alc:
                logger.debug(f"[ALUCINACIONES-PROMPT] red final no aplicada: {_e_alc}")

            # ═══════════════════════════════════════════════════════════
            #  Ronda 13 (24-jun-2026) — RED FINAL valores inventados (Bug J).
            #  Evidencia (24-jun, doppler obstétrica): usuario no aportó
            #  valor_objetado pero la IA escribió "$950.000" en el dictamen
            #  (estimación por conocimiento general de tarifas, sin soporte
            #  en factura). Esta red detecta toda cifra $N del dictamen que
            #  NO esté en el input (valor_raw / texto_glosa / factura /
            #  radicado) y la sustituye por "el valor objetado consignado en
            #  el expediente". Tolerante a formato ($950.000 == 950000).
            # ═══════════════════════════════════════════════════════════
            try:
                _texto_glosa_input = str(getattr(data, "tabla_excel", "") or "")
                # 10-09-2026 — LA CLÁUSULA DEL CONTRATO TAMBIÉN ES LEGÍTIMA.
                # El caso: el dictamen citó la CLÁUSULA SEGUNDA del contrato
                # 440-DIGSA y salió así radicado:
                #
                #   «…ES POR LA SUMA DE TRES MIL DOSCIENTOS TREINTA Y CINCO
                #    MILLONES CINCUENTA MIL PESOS MCTE (el valor objetado
                #    consignado en el expediente), RESPALDADO CON EL CDP NO
                #    58925 … POR CINCUENTA MIL PESOS M/CTE (el valor objetado
                #    consignado en el expediente)…»
                #
                # Las cifras de esa cláusula no venían en la glosa, así que
                # esta red las tomó por inventadas y las pisó — dentro de una
                # transcripción literal del contrato. Una cláusula citada mal
                # es peor que no citarla: la entidad abre su propio contrato,
                # ve que no dice eso, y el dictamen entero pierde el peso.
                # Las cláusulas se las inyecta el motor al prompt (arriba,
                # `_clausulas_contrato`): sus cifras son del contrato firmado,
                # no de la imaginación del modelo.
                _texto_clausulas = " ".join(
                    str(c.get("texto_literal") or c.get("texto") or "")
                    for c in (_clausulas_contrato or [])
                    if isinstance(c, dict)
                )
                _extras_legitimos = (
                    str(getattr(data, "numero_factura", "") or ""),
                    str(getattr(data, "numero_radicado", "") or ""),
                    str(getattr(data, "numero_contrato", "") or ""),
                    _texto_clausulas,
                    str(_val_fact_str or ""),
                    str(_val_pact_str or ""),
                    # 30-09-2026: la cuenta del motor (su párrafo de tarifa). Sin
                    # esto, la diferencia «$ 6.300 POR DEBAJO DE LO PACTADO» salía
                    # como «el valor objetado consignado en el expediente».
                    str(locals().get("_parr_tar") or ""),
                    # 06-10-2026: lo que aceptó el auditor y lo que queda por
                    # defender. Sin esto, «LA SUMA DE $80.000» y «LA DIFERENCIA DE
                    # $724.000» salían como «el valor objetado consignado…».
                    *(
                        (str(int(_parcial["aceptado"])), str(int(_parcial["diferencia"])))
                        if _parcial
                        else ()
                    ),
                )
                _dictamen_sin_valor_falso = _neutralizar_valores_inventados(
                    dictamen,
                    valor_raw_input=str(valor_raw or ""),
                    texto_input_usuario=_texto_glosa_input,
                    extras=_extras_legitimos,
                )
                if _dictamen_sin_valor_falso != dictamen:
                    dictamen = _dictamen_sin_valor_falso
            except Exception as _e_vi:
                logger.debug(f"[VALOR-INVENTADO] red final no aplicada: {_e_vi}")

            # ═══════════════════════════════════════════════════════════
            #  Ronda 13 (24-jun-2026) — RED FINAL muletillas normativas
            #  (Bugs D, F, G). Citas-comodín que la IA usaba como relleno
            #  pero que en la mayoría de los casos NO aplican y un auditor
            #  EPS las desestima inmediatamente:
            #    D — Art. 168 Ley 100 ("urgencias") en glosas crónicas
            #    F — "evento adverso prevenible" aceptado tácitamente
            #    G — Art. 177 Ley 100 ("POS") como relleno en tarifa/ARL
            # ═══════════════════════════════════════════════════════════
            try:
                _texto_glosa_input_md = str(getattr(data, "tabla_excel", "") or "")
                _dict_d = _neutralizar_art_168_fuera_de_contexto(
                    dictamen, texto_glosa=_texto_glosa_input_md
                )
                _dict_f = _refutar_evento_adverso_prevenible(
                    _dict_d, texto_glosa=_texto_glosa_input_md
                )
                _dict_g = _neutralizar_art_177_relleno(
                    _dict_f,
                    texto_glosa=_texto_glosa_input_md,
                    codigo_glosa=str(getattr(data, "codigo_glosa", "") or codigo_det or ""),
                )
                # Ronda 16 (Bug U): rechazo de sanciones unilaterales EPS
                # — la EPS NO tiene facultad sancionatoria (Ley 1438/2011
                # Art. 126 reserva esa función a SuperSalud). Inyecta
                # rechazo por vicio de competencia o reescribe aceptación
                # tácita cuando la glosa de entrada habla de "sanción del
                # N%", "multa del N%", etc.
                _dict_u = _rechazar_sancion_eps_ilegal(_dict_g, texto_glosa=_texto_glosa_input_md)
                # Ronda 18 (Bug Y): si la glosa cita CTR-XXXX-XXX-HUS y el
                # dictamen dice "SIN CONTRATO PACTADO", reescribirlo.
                _dict_y = _reescribir_negacion_contrato(_dict_u, texto_glosa=_texto_glosa_input_md)
                # 25-08-2026: un contrato vencido no «permanece vigente». Ver
                # _no_afirmar_contrato_vencido — GL-118 y GL-119.
                _dict_y = _no_afirmar_contrato_vencido(_dict_y, eps=str(data.eps or ""))
                # Ronda 18 (Bug Z): audita cláusulas evadidas (no modifica;
                # registra warning para que el gestor revise).
                try:
                    _auditar_clausulas_citadas_en_glosa(_dict_y, texto_glosa=_texto_glosa_input_md)
                except Exception as _e_z:
                    logger.debug(f"[CLAUSULAS-EVADIDAS] no auditadas: {_e_z}")
                if _dict_y != dictamen:
                    dictamen = _dict_y
            except Exception as _e_mu:
                logger.debug(f"[MULETILLAS-RONDA13-16-18] red final no aplicada: {_e_mu}")

            # ═══════════════════════════════════════════════════════════
            #  Ronda 14 (25-jun-2026) — Bug I v2: EPS detectada del texto
            #  debe reemplazar "OTRA / SIN DEFINIR" en el dictamen final
            #  (incluyendo header de tabla). Bug L: dictámenes en
            #  MAYÚSCULAS sostenidas se normalizan a sentence case.
            # ═══════════════════════════════════════════════════════════
            try:
                from app.services.glosa_ia_prompts import _detectar_pagador_en_texto

                _texto_glosa_input_lh = str(getattr(data, "tabla_excel", "") or "")
                _eps_input = str(getattr(data, "eps", "") or "").strip().upper()
                _eps_detectada = ""
                if _eps_input in ("", "OTRA / SIN DEFINIR", "OTRA", "SIN DEFINIR"):
                    _eps_detectada = _detectar_pagador_en_texto(_texto_glosa_input_lh)
                if _eps_detectada:
                    _dict_i = _sustituir_eps_generica_en_dictamen(dictamen, _eps_detectada)
                    if _dict_i != dictamen:
                        dictamen = _dict_i
            except Exception as _e_eh:
                logger.debug(f"[EPS-HEADER-RONDA14] red final no aplicada: {_e_eh}")

            try:
                # Bug L: normaliza mayúsculas sostenidas a sentence case
                # institucional. Por seguridad solo aplica si el texto
                # tiene más de 55% de letras en uppercase (umbral default
                # de _normalizar_mayusculas_sostenidas).
                _dict_l = _normalizar_mayusculas_sostenidas(dictamen)
                if _dict_l != dictamen:
                    dictamen = _dict_l
            except Exception as _e_may:
                logger.debug(f"[MAYUSCULAS-RONDA14] red final no aplicada: {_e_may}")

            # ═══════════════════════════════════════════════════════════
            #  Ronda 6 (16-jun-2026) — RED FINAL código coherente (fix I).
            #  Caso 9 (FOMAG): cabecera "N/A". Caso 12 (Compensar, CL0801):
            #  "CÓDIGO 12345". Caso 13 (NUEVA EPS, TA0201): "CÓDIGO 118800"
            #  (es número de factura). Si el código del dictamen no es el
            #  del input, lo corregimos.
            # ═══════════════════════════════════════════════════════════
            try:
                # En multi-código el dictamen agrupa varios códigos con
                # secciones por cada uno — todos son válidos.
                _codigos_validos = list(codigos_detectados) if codigos_detectados else None
                # Los códigos que la red de los CUPS dejó como «código» nombran
                # el servicio: no son la causal mal escrita (24-09-2026, GL-4639).
                _dictamen_cod_ok = _normalizar_codigo_dictamen(
                    dictamen, codigo_det or "", _codigos_validos, _codigos_rotulados
                )
                if _dictamen_cod_ok != dictamen:
                    dictamen = _dictamen_cod_ok
            except Exception as _e_ci:
                logger.debug(f"[CODIGO-INCOHERENTE] red final no aplicada: {_e_ci}")

            # ═══════════════════════════════════════════════════════════
            #  Ronda 7 (16-jun-2026) — RED FINAL truncamiento (fix S).
            #  Caso 13 NUEVA EPS: dictamen terminó "(ART. 2284/2023».)"
            #  — paréntesis sin cerrar tras quedarse sin tokens. Cortamos
            #  al último punto limpio y agregamos petición estándar.
            # ═══════════════════════════════════════════════════════════
            try:
                _dictamen_cerrado = _cerrar_truncamiento(dictamen)
                if _dictamen_cerrado != dictamen:
                    dictamen = _dictamen_cerrado
            except Exception as _e_tr:
                logger.debug(f"[TRUNCAMIENTO] red final no aplicada: {_e_tr}")

        except Exception as _e:
            logger.debug(f"[CONFIDENCE] citation_verifier falló: {_e}")
            verif_citas = None

        # Score de confianza 0-1 + breakdown — la UI muestra badge color
        # verde/amarillo/rojo + qué le falta al dictamen.
        confianza = None
        try:
            from app.services.confidence_scorer import calcular_confianza

            # Cuenta soportes contando el separador que usa
            # app/api/routers/analizar.py:212-216 ("═══ DOCUMENTO: ... ═══").
            # Antes contaba "\n--- ARCHIVO " que no existe → soportes_n=0 siempre.
            soportes_n = 0
            try:
                txt = contexto_pdf or ""
                # Si tiene el separador ═══ DOCUMENTO: → un PDF por aparición
                soportes_n = max(soportes_n, txt.count("═══ DOCUMENTO:"))
                # 19-08-2026. Los soportes que el motor encuentra SOLO en el
                # servidor de radicación se marcan «═══ SOPORTE AUTO», y nadie
                # los contaba. Resultado: la factura HUS468334 tenía DOCE
                # soportes en el expediente y el desglose de confianza decía
                # «No se anexaron soportes. La defensa documental es débil»,
                # descontando puntos por algo que el sistema ya había resuelto.
                # El auditor no tiene por qué bajar y volver a subir a mano
                # unos PDF que el motor ya está leyendo.
                soportes_n = max(soportes_n, txt.count("═══ SOPORTE AUTO"))
                # Fallback al formato viejo "--- ARCHIVO " por si algún call site
                # aún lo usa (no se ha encontrado, pero defensivo).
                soportes_n = max(soportes_n, len(txt.split("\n--- ARCHIVO ")) - 1)
                soportes_n = max(0, soportes_n)
            except Exception:
                pass
            _vf = locals().get("_val_fact_str") or None
            _vp = locals().get("_val_pact_str") or None

            # Auditor pre-IA: re-ejecutamos (es deterministic + barato,
            # solo regex matching) para saber si encontró discrepancias
            # entre lo que afirma la EPS y la realidad de BD. Esto
            # alimenta el factor "auditor_sin_discrepancias" del scorer.
            _auditor_ok = False
            try:
                from app.services.auditor_glosa import auditar as _auditar

                def _num(s):
                    if not s:
                        return 0.0
                    try:
                        return float("".join(c for c in str(s) if c.isdigit() or c == "."))
                    except (ValueError, TypeError):
                        return 0.0

                _audit_res = _auditar(
                    texto_glosa=texto_base,
                    eps=str(data.eps or ""),
                    codigo=codigo_det,
                    tiene_contrato=tiene_contrato,
                    valor_facturado=_num(_vf),
                    valor_pactado=_num(_vp),
                    valor_objetado=_num(valor_raw),
                    contexto_pdf=contexto_pdf or "",
                )
                hallazgos_altos = [
                    h for h in (_audit_res.get("hallazgos") or []) if h.get("severidad") == "ALTA"
                ]
                # Sin discrepancias = auditor no encontró nada ALTA
                _auditor_ok = len(hallazgos_altos) == 0
            except Exception as _e_aud:
                logger.debug(f"[CONFIDENCE] auditor_glosa falló: {_e_aud}")
                _auditor_ok = False

            confianza = calcular_confianza(
                eps=str(data.eps or ""),
                codigo=str(codigo_det or ""),
                dictamen=dictamen,
                soportes_count=soportes_n,
                auditor_sin_discrepancias=_auditor_ok,
                valor_objetado=valor_raw,
                valor_facturado=_vf,
                valor_pactado=_vp,
                verificacion_citas=verif_citas,
            )
        except Exception as _e:
            logger.debug(f"[CONFIDENCE] confidence_scorer falló: {_e}")
            confianza = None

        # Auto-pilot v2 (Yesid mayo 2026): decide si el dictamen es
        # auto-enviable sin revisión humana basándose en confianza +
        # detección de "caso difícil" (>=5M COP + multi-conceptos).
        # El resultado se adjunta al GlosaResult para que la UI pueda
        # mostrar el badge "AUTO-PILOT: enviable / requiere revisión / intervenir".
        auto_pilot = None
        try:
            from app.services.auto_pilot_decision import decidir_auto_envio

            score_conf = (confianza or {}).get("score") if confianza else None
            auto_pilot = decidir_auto_envio(
                confianza_score=score_conf,
                valor_objetado_raw=valor_raw,
                texto_glosa=texto_base,
                soportes_count=soportes_n,
                es_ratificacion=es_ratificacion,
                es_extemporanea=es_extemporanea,
            )
        except Exception as _e_ap:
            logger.debug(f"[AUTO-PILOT] decidir_auto_envio falló: {_e_ap}")
            auto_pilot = None

        # Auditoría 10-jun-2026 P1-4: el gauge "% éxito" se calculaba ANTES
        # de verificar citas y confianza, con bonus por cada cita detectada
        # (¡las fabricadas SUBÍAN el score!) y sin descuento alguno — marcó
        # 87-92% en 10 casos de estrés mientras la confianza honesta decía
        # 41-65% REVISAR. El gestor veía dos señales contradictorias y la
        # inflada era la más visible. Ahora el gauge responde a la evidencia:
        # cada cita inválida descuenta, y nunca supera confianza_real + 10.
        score = _ajustar_score_por_evidencia(score, verif_citas, confianza)

        # ── Ronda 20 (Bug EE): banner de EPS corregida — inyectado AL FINAL,
        # después de TODOS los sanitizers del dictamen, para que ninguno lo
        # modifique. La palabra "EPS" del banner ya no es tocada por
        # _sustituir_eps_inventada (que corrió mucho antes sobre el cuerpo).
        _eps_alerta = getattr(self, "_eps_alerta_actual", "")
        if _eps_alerta and modo_resp != "auditoria_previa":
            _banner_eps = (
                '<div style="margin-bottom:12px;padding:10px 14px;'
                "background:#fef9c3;border:2px solid #eab308;border-radius:8px;"
                'font-size:12px;color:#854d0e;">'
                f"⚠️ <b>Entidad pagadora corregida:</b> {_eps_alerta}"
                "</div>"
            )
            dictamen = _banner_eps + dictamen

        # ── Concepto×concepto: post-validador ──
        # Si la glosa tenía varios conceptos y el dictamen omitió alguno,
        # avisamos al gestor con un banner rojo (el concepto omitido se da
        # por aceptado ante la EPS). No regeneramos automáticamente para no
        # gastar tokens; el gestor decide si refina con IA.
        try:
            _subs = getattr(self, "_subconceptos_actuales", []) or []
            if _subs and modo_resp != "auditoria_previa":
                from app.services.subconceptos_glosa import (
                    auditar_subconceptos_respondidos,
                )

                # Sin el renglón «Servicio objetado»: es el dato de qué se
                # facturó, no una respuesta. Desde el 24-09 copia la
                # descripción de la glosa, y con ella la palabra clave de un
                # concepto (OXIGENO, HABITACION…) que el argumento no contestó:
                # el aviso rojo desaparecía (segunda revisión, 24-09).
                _sin_servicio = re.sub(
                    r"<b>\s*Servicio objetado:\s*</b>[^<]*", "", dictamen, flags=re.IGNORECASE
                )
                _ok_sc, _omitidos = auditar_subconceptos_respondidos(_sin_servicio, _subs)
                if _omitidos:
                    logger.warning(
                        f"[SUBCONCEPTOS-OMITIDOS] el dictamen no abordó "
                        f"{len(_omitidos)}/{len(_subs)} concepto(s): {_omitidos}"
                    )
                    _items = "".join(f"<li>{o}</li>" for o in _omitidos)
                    _banner_sc = (
                        '<div style="margin-bottom:12px;padding:10px 14px;'
                        "background:#fef2f2;border:2px solid #dc2626;"
                        'border-radius:8px;font-size:12px;color:#991b1b;">'
                        "⚠️ <b>Conceptos de la glosa SIN responder</b> "
                        "(la EPS los daría por aceptados — revíselos y refine con IA "
                        f"antes de radicar):<ul style='margin:6px 0 0 18px;'>{_items}</ul>"
                        "</div>"
                    )
                    dictamen = _banner_sc + dictamen
                    # Penalizar el score: hay conceptos sin defender.
                    score = max(0, score - 8 * len(_omitidos))
        except Exception as _e_scval:
            logger.debug(f"[SUBCONCEPTOS-OMITIDOS] no auditados: {_e_scval}")

        # ── Ronda 21 (Bug Z v2): cláusula citada por la EPS sin responder ──
        # El auditor de cláusulas (Bug Z) solo registraba warning y se
        # descartaba el retorno. Ahora, si la glosa cita "Cláusula N" y el
        # dictamen no la responde, se antepone banner rojo + penaliza score,
        # igual que con los sub-conceptos (caso MEDIMÁS: cláusula 31 evadida).
        try:
            if modo_resp != "auditoria_previa":
                _ok_cl, _evadidas = _auditar_clausulas_citadas_en_glosa(
                    dictamen, texto_glosa=texto_base
                )
                if _evadidas:
                    logger.warning(
                        f"[CLAUSULAS-EVADIDAS] el dictamen no respondió "
                        f"la(s) cláusula(s) citada(s): {sorted(_evadidas)}"
                    )
                    _items_cl = "".join(
                        f"<li>Cláusula {n} citada por la EPS — sin responder</li>"
                        for n in sorted(_evadidas)
                    )
                    _banner_cl = (
                        '<div style="margin-bottom:12px;padding:10px 14px;'
                        "background:#fef2f2;border:2px solid #dc2626;"
                        'border-radius:8px;font-size:12px;color:#991b1b;">'
                        "⚠️ <b>Cláusulas del contrato SIN responder</b> "
                        "(el silencio equivale a concesión tácita — refine con "
                        f"IA antes de radicar):<ul style='margin:6px 0 0 18px;'>{_items_cl}</ul>"
                        "</div>"
                    )
                    dictamen = _banner_cl + dictamen
                    score = max(0, score - 8 * len(_evadidas))
        except Exception as _e_clval:
            logger.debug(f"[CLAUSULAS-EVADIDAS] no auditadas (post): {_e_clval}")

        # ── Defensa clínica: checklist de literatura nivel 1A ──
        # Si el caso era de tecnología cara y el dictamen NO citó literatura
        # clínica (FDA/NICE/Cochrane/AHA), avisamos al gestor — una defensa
        # de tecnología cara basada solo en "autonomía médica" la desestima
        # la EPS.
        try:
            if getattr(self, "_defensa_clinica_actual", None) and modo_resp != "auditoria_previa":
                from app.services.defensa_clinica import auditar_literatura_citada

                _ok_lit, _msg_lit = auditar_literatura_citada(
                    dictamen, str(getattr(data, "tabla_excel", "") or "")
                )
                if not _ok_lit:
                    logger.warning(f"[DEFENSA-CLINICA-DEBIL] {_msg_lit}")
                    _banner_dc = (
                        '<div style="margin-bottom:12px;padding:10px 14px;'
                        "background:#fff7ed;border:2px solid #f97316;"
                        'border-radius:8px;font-size:12px;color:#9a3412;">'
                        "⚠️ <b>Defensa clínica débil:</b> el dictamen defiende una "
                        "tecnología de alto costo sin citar literatura nivel 1A "
                        "(FDA/NICE/Cochrane/AHA). La EPS suele desestimar la sola "
                        "'autonomía médica'. Considerá refinar con IA para reforzar "
                        "la evidencia clínica.</div>"
                    )
                    dictamen = _banner_dc + dictamen
                    score = max(0, score - 6)
        except Exception as _e_lit:
            logger.debug(f"[DEFENSA-CLINICA-DEBIL] no auditada: {_e_lit}")

        # ── Ronda 32 (22-jul-2026): extemporaneidad INFERIDA del texto ──
        # Solo sobre dictámenes generados por IA en modo defensa (los
        # caminos texto_fijo / plantilla / directo_auditor tienen textos
        # curados que no se tocan). El argumento va como sección ADICIONAL
        # con redacción CONDICIONAL (generar_texto_extemporanea_condicional):
        # las fechas se leyeron del texto, no del formulario, así que nada
        # se afirma como hecho consumado y SIEMPRE se pide verificación
        # humana antes de radicar. Si el auditor confirma las fechas en el
        # formulario y reanaliza, ahí sí corre el camino canónico RE9502.
        try:
            if (
                _ext_texto_det
                and modelo_usado not in ("texto_fijo", "plantilla", "directo_auditor")
                and modo_resp == "defender"
            ):
                _dias_ext = int(_ext_texto_det["dias_habiles"])
                _seccion_ext = (
                    '<div style="background:#fef3c7;border-left:4px solid #d97706;'
                    'padding:16px;margin:15px 0;border-radius:8px;">'
                    '<h4 style="color:#92400e;margin:0 0 8px 0;">DEFENSA ADICIONAL — '
                    f"POSIBLE EXTEMPORANEIDAD ({_dias_ext} DÍAS HÁBILES)</h4>"
                    '<p style="font-size:11px;color:#b45309;margin:0 0 10px 0;">'
                    "Fechas leídas del TEXTO de la glosa: "
                    f"{_ext_texto_det['fecha_inicio']} ({_ext_texto_det['etiqueta_inicio']}) → "
                    f"{_ext_texto_det['fecha_glosa']} ({_ext_texto_det['etiqueta_glosa']}). "
                    "⚠ Verifique estas fechas contra el expediente antes de radicar. "
                    "Si se confirman, escríbalas en el formulario y vuelva a analizar para "
                    "emitir la respuesta canónica por extemporaneidad.</p>"
                    '<p style="font-size:13px;line-height:1.7;color:#78350f;">'
                    f"{generar_texto_extemporanea_condicional(_dias_ext, _ext_texto_det['fecha_inicio'], _ext_texto_det['fecha_glosa'])}"
                    "</p></div>"
                )
                dictamen = dictamen + _seccion_ext
        except Exception as _e_ext_sec:
            logger.debug(f"[EXT-TEXTO] sección adicional no agregada: {_e_ext_sec}")

        # ── Aceptación parcial declarada en el TEXTO (05-08-2026) ────────
        # «LA IPS ACEPTA $340.000 … Y CONTROVIERTE EL RESTO»: el motor
        # recomendaba defender el 100% porque nadie leía esa frase. Misma
        # regla que con la extemporaneidad inferida: es una SEÑAL, no una
        # decisión. Quien mueve la plata es el auditor con el campo «Valor
        # aceptado»; el sistema avisa con el monto ya calculado para que no
        # tenga que hacer la resta.
        try:
            if (
                _acept_ips_det > 0
                and modo_resp == "defender"
                and modelo_usado not in ("texto_fijo", "plantilla", "directo_auditor")
            ):
                from app.utils.moneda import parse_valor_cop as _pvc_ap

                _obj_ap = 0.0
                try:
                    _obj_ap = _pvc_ap(valor_raw)
                except Exception:
                    _obj_ap = 0.0
                _defender_ap = max(0.0, _obj_ap - _acept_ips_det) if _obj_ap else 0.0
                _fmt_ap = f"${_acept_ips_det:,.0f}".replace(",", ".")
                _fmt_def = f"${_defender_ap:,.0f}".replace(",", ".") if _defender_ap else "el resto"
                dictamen = dictamen + (
                    '<div style="background:#fef3c7;border-left:4px solid #d97706;'
                    'padding:16px;margin:15px 0;border-radius:8px;">'
                    '<h4 style="color:#92400e;margin:0 0 8px 0;">ACEPTACIÓN PARCIAL '
                    "DECLARADA EN EL TEXTO DE LA GLOSA</h4>"
                    '<p style="font-size:13px;line-height:1.7;color:#78350f;margin:0;">'
                    f"El texto pegado dice que el hospital ACEPTA <b>{_fmt_ap}</b> y "
                    f"controvierte <b>{_fmt_def}</b>. Este dictamen defiende el total: "
                    "verifique esa aceptación y, si se confirma, escriba el monto en el "
                    "campo <b>«Valor aceptado»</b> y vuelva a analizar. Así queda como aceptación "
                    "parcial en el expediente y se habilita la nota crédito por ese valor."
                    "</p></div>"
                )
                logger.info(
                    f"[ACEPTACION-TEXTO] declarada en el texto: {_fmt_ap} "
                    f"(objetado {valor_raw}) — aviso agregado, decisión del auditor"
                )
        except Exception as _e_ap:
            logger.debug(f"[ACEPTACION-TEXTO] aviso no agregado: {_e_ap}")

        # ── La glosa cobra más de lo que se facturó (05-08-2026, OT-002) ──
        # Glosa de prueba SO0202 de SUMIMEDICAL: "VALOR FACTURADO $1.500.000
        # ... VALOR GLOSADO $1.850.000". El motor armó toda la defensa
        # jurídica y no dijo lo único que cerraba el caso solo: no se puede
        # glosar plata que nunca se cobró. Los dos montos ya venían en el
        # texto y nadie los restaba.
        #
        # Igual que los demás avisos: es una SEÑAL para el auditor, no una
        # decisión. El dictamen no cambia; se le pone el dato al lado.
        try:
            from app.utils.moneda import parse_valor_cop as _pvc_ar

            _fact_ar, _obj_texto_ar = _facturado_y_objetado(texto_base or "")
            try:
                _obj_ar = _pvc_ar(valor_raw)
            except Exception:
                _obj_ar = 0.0
            # Manda lo que escribió el auditor en el campo de valor; si lo
            # dejó vacío, lo que diga el texto de la glosa.
            if not _obj_ar:
                _obj_ar = _obj_texto_ar
            if _excede_lo_facturado(_fact_ar, _obj_ar):
                _exceso_ar = _obj_ar - _fact_ar
                _f_obj = f"${_obj_ar:,.0f}".replace(",", ".")
                _f_fac = f"${_fact_ar:,.0f}".replace(",", ".")
                _f_exc = f"${_exceso_ar:,.0f}".replace(",", ".")
                dictamen = dictamen + (
                    '<div style="background:#fee2e2;border-left:4px solid #dc2626;'
                    'padding:16px;margin:15px 0;border-radius:8px;">'
                    '<h4 style="color:#991b1b;margin:0 0 8px 0;">LA GLOSA SUPERA EL '
                    "VALOR FACTURADO</h4>"
                    '<p style="font-size:13px;line-height:1.7;color:#7f1d1d;margin:0;">'
                    f"La entidad objeta <b>{_f_obj}</b> sobre una factura de "
                    f"<b>{_f_fac}</b>: son <b>{_f_exc}</b> por encima de lo cobrado. "
                    "No se puede glosar un valor que nunca se facturó. Verifique los dos "
                    "montos en el detallado y, si se confirma, ese solo hecho tumba el "
                    "exceso sin necesidad de discutir el fondo."
                    "</p></div>"
                )
                logger.info(
                    f"[GLOSA-MAYOR-QUE-FACTURA] objetado {_f_obj} > facturado "
                    f"{_f_fac} (exceso {_f_exc}) — aviso agregado al dictamen"
                )
        except Exception as _e_ar:
            logger.debug(f"[GLOSA-MAYOR-QUE-FACTURA] aviso no agregado: {_e_ar}")

        # ── La EPS se contradice a sí misma (05-08-2026, OT-004) ─────────
        # Glosa de prueba de SALUD MIA: FA0302 "servicio no prestado" y
        # TA0801 "tarifa superior a la pactada" sobre el mismo ítem. El
        # motor refutó cada una por separado y nunca dijo lo evidente: no
        # pueden ser ciertas las dos.
        try:
            if _contradiccion_no_prestado_vs_tarifa(texto_base or ""):
                dictamen = dictamen + (
                    '<div style="background:#fee2e2;border-left:4px solid #dc2626;'
                    'padding:16px;margin:15px 0;border-radius:8px;">'
                    '<h4 style="color:#991b1b;margin:0 0 8px 0;">LA GLOSA SE '
                    "CONTRADICE</h4>"
                    '<p style="font-size:13px;line-height:1.7;color:#7f1d1d;margin:0;">'
                    "La entidad objeta al mismo tiempo que el servicio <b>no se prestó</b> "
                    "y que la <b>tarifa cobrada es superior</b> a la pactada. Las dos no "
                    "pueden ser ciertas: si no se prestó no hay tarifa que discutir, y si "
                    "hay tarifa que discutir es porque se prestó. Señalá esa contradicción "
                    "en la mesa: obliga a la entidad a escoger una sola causal y a "
                    "sustentarla."
                    "</p></div>"
                )
                logger.info(
                    "[GLOSA-CONTRADICTORIA] «no prestado» + «tarifa superior» en la "
                    "misma glosa — aviso agregado al dictamen"
                )
        except Exception as _e_ct:
            logger.debug(f"[GLOSA-CONTRADICTORIA] aviso no agregado: {_e_ct}")

        # 08-09-2026 — UN AVISO O EL OTRO, NUNCA LOS DOS. Se decide una sola
        # vez, acá, y los dos bloques de abajo solo pintan lo que se decidió.
        try:
            _aviso_cero_soportes, _faltantes_por_tipo = _avisos_de_soportes_no_leidos(
                dictamen, tiene_pdf, contexto_pdf or ""
            )
        except Exception as _e_asnl:
            logger.debug(f"[AVISOS-SOPORTES] no se pudo decidir: {_e_asnl}")
            _aviso_cero_soportes, _faltantes_por_tipo = False, []

        # ── Hechos clínicos sin un solo soporte adjunto (05-08-2026, OT-005) ──
        # Prueba real, glosa AU0401 de COMPENSAR sin PDF: "EL HISTORIAL MÉDICO
        # DETALLA SÍNTOMAS DE DOLOR ABDOMINAL AGUDO... EL INFORME DE RADIOLOGÍA
        # INDICA LA NECESIDAD DE CONTRASTE". Nadie subió esos documentos.
        try:
            if _aviso_cero_soportes:
                dictamen = dictamen + (
                    '<div style="background:#fee2e2;border-left:4px solid #dc2626;'
                    'padding:16px;margin:15px 0;border-radius:8px;">'
                    '<h4 style="color:#991b1b;margin:0 0 8px 0;">EL DICTAMEN AFIRMA '
                    "CONTENIDO DE DOCUMENTOS QUE NO SE ADJUNTARON</h4>"
                    '<p style="font-size:13px;line-height:1.7;color:#7f1d1d;margin:0;">'
                    "Este dictamen dice qué contiene la historia clínica o un informe "
                    "del paciente, y a este análisis <b>no se le adjuntó ningún "
                    "soporte</b>. El motor escribió lo que suele decir un caso así, no "
                    "lo que dice el expediente de este paciente. <b>Contrastá cada "
                    "afirmación con la historia clínica real antes de radicar</b> y "
                    "borrá la que no esté respaldada: si la entidad pide el documento, "
                    "esa frase pesa más que la glosa que se estaba discutiendo."
                    "</p></div>"
                )
                logger.warning(
                    "[CLINICA-SIN-SOPORTE] el dictamen afirma contenido de documentos "
                    "clínicos y no se adjuntó ningún soporte — aviso agregado"
                )
        except Exception as _e_cs:
            logger.debug(f"[CLINICA-SIN-SOPORTE] aviso no agregado: {_e_cs}")

        # ── Soportes INCOMPLETOS: se afirma un documento que no llegó ──────
        # 31-08-2026, prueba ST-04. El control de arriba solo miraba si había
        # CERO soportes: bastaba adjuntar un kardex para que el dictamen
        # pudiera decir que leyó una epicrisis o unos RIPS que nadie subió.
        # Este mira POR TIPO: si afirma contenido de una historia clínica,
        # tiene que haber una historia clínica entre lo que se leyó.
        try:
            _faltantes = _faltantes_por_tipo
            if _faltantes:
                _lista = (
                    _faltantes[0]
                    if len(_faltantes) == 1
                    else (", ".join(_faltantes[:-1]) + " y " + _faltantes[-1])
                )
                dictamen = dictamen + (
                    '<div style="background:#fee2e2;border-left:4px solid #dc2626;'
                    'padding:16px;margin:15px 0;border-radius:8px;">'
                    '<h4 style="color:#991b1b;margin:0 0 8px 0;">EL DICTAMEN DICE QUÉ '
                    f"CONTIENE UN DOCUMENTO QUE NO SE APORTÓ: {_lista.upper()}</h4>"
                    '<p style="font-size:13px;line-height:1.7;color:#7f1d1d;margin:0;">'
                    "Sí se adjuntaron soportes, pero <b>ninguno de ese tipo</b>. El "
                    "escrito afirma lo que ese documento registra sin haberlo tenido "
                    "a la vista. <b>A la entidad le basta pedirlo para tumbar la "
                    "respuesta completa</b>: adjúntelo, o borre esa afirmación antes "
                    "de radicar."
                    "</p></div>"
                )
                logger.warning(
                    "[SOPORTE-NO-APORTADO] el dictamen afirma contenido de "
                    f"{_lista} y no está entre lo adjuntado — aviso agregado."
                )
        except Exception as _e_sna:
            logger.debug(f"[SOPORTE-NO-APORTADO] aviso no agregado: {_e_sna}")

        # ── Glosaron antes de radicar la factura (06-08-2026, OT-010) ────
        try:
            _fechas_imp = _glosa_anterior_a_la_factura(texto_base or "")
            if _fechas_imp:
                _f_rad, _f_glo = _fechas_imp
                _fr = _f_rad.strftime("%d/%m/%Y")
                _fg = _f_glo.strftime("%d/%m/%Y")
                dictamen = dictamen + (
                    '<div style="background:#fee2e2;border-left:4px solid #dc2626;'
                    'padding:16px;margin:15px 0;border-radius:8px;">'
                    '<h4 style="color:#991b1b;margin:0 0 8px 0;">LA GLOSA ES ANTERIOR '
                    "A LA FACTURA</h4>"
                    '<p style="font-size:13px;line-height:1.7;color:#7f1d1d;margin:0;">'
                    f"El texto dice que la factura se radicó el <b>{_fr}</b> y que la "
                    f"objeción se notificó el <b>{_fg}</b>. No se puede objetar una "
                    "factura que todavía no se había radicado. Verifique las dos fechas "
                    "en el expediente: si se confirman, la objeción es inválida de "
                    "entrada y no hay que discutir el fondo."
                    "</p></div>"
                )
                logger.info(
                    f"[GLOSA-ANTES-DE-LA-FACTURA] radicación {_fr} · glosa {_fg} — "
                    "aviso agregado al dictamen"
                )
        except Exception as _e_fi:
            logger.debug(f"[GLOSA-ANTES-DE-LA-FACTURA] aviso no agregado: {_e_fi}")

        # ── La misma plata objetada dos veces (06-08-2026, OT-011) ───────
        try:
            if _doble_glosa_sobre_el_mismo_item(texto_base or ""):
                dictamen = dictamen + (
                    '<div style="background:#fee2e2;border-left:4px solid #dc2626;'
                    'padding:16px;margin:15px 0;border-radius:8px;">'
                    '<h4 style="color:#991b1b;margin:0 0 8px 0;">EL MISMO ÍTEM ESTÁ '
                    "OBJETADO DOS VECES</h4>"
                    '<p style="font-size:13px;line-height:1.7;color:#7f1d1d;margin:0;">'
                    "El texto de la glosa dice expresamente que se objeta <b>otra vez "
                    "el mismo renglón</b>, con dos causales distintas. Eso descuenta "
                    "dos veces la misma plata. Revise el detallado: si se confirma, "
                    "una de las dos causales sobra y se reclama ese valor completo, "
                    "aparte de la discusión de fondo."
                    "</p></div>"
                )
                logger.info(
                    "[DOBLE-GLOSA-MISMO-ITEM] la entidad objeta dos veces el mismo "
                    "renglón — aviso agregado al dictamen"
                )
        except Exception as _e_dg:
            logger.debug(f"[DOBLE-GLOSA-MISMO-ITEM] aviso no agregado: {_e_dg}")

        # ── Cobro doble concreto: lo decide el auditor (30-09-2026) ──────
        # Aprobado por Yesid: el motor no niega un cobro doble que la entidad
        # precisa sin tener con qué probarlo, y le deja la decisión al auditor.
        # No se reescribe el escrito: se recomienda REVISAR, se dice qué mirar
        # y, si el escrito lo niega sin un soporte leído, queda NO LISTO.
        try:
            if _cobro_doble_concreto(texto_base or ""):
                accion_ia = "REVISAR"
                valor_defender_ia = 0.0
                valor_aceptar_ia = 0.0
                dictamen = dictamen + (
                    '<div style="background:#fef3c7;border-left:4px solid #d97706;'
                    'padding:16px;margin:15px 0;border-radius:8px;">'
                    '<h4 style="color:#92400e;margin:0 0 8px 0;">⚠ COBRO DOBLE SEÑALADO: '
                    "LO DECIDE EL AUDITOR</h4>"
                    '<p style="font-size:13px;line-height:1.7;color:#78350f;margin:0;">'
                    "La entidad precisa un cobro doble: el mismo servicio dos veces, el "
                    "mismo día o a la misma hora, o con un solo informe. Antes de radicar, "
                    "mire en el DGH y en la historia clínica si fueron dos estudios. Si fue "
                    "uno solo, corresponde aceptar ese valor; si fueron dos, anexe el "
                    "registro de cada uno. El motor no recomienda defender el 100 %."
                    "</p></div>"
                )
                if not tiene_pdf and _niega_la_duplicidad(dictamen):
                    dictamen = dictamen + (
                        '<div style="background:#fee2e2;border-left:4px solid #dc2626;'
                        'padding:16px;margin:15px 0;border-radius:8px;">'
                        '<h4 style="color:#991b1b;margin:0 0 8px 0;">⛔ EL ESCRITO NIEGA UN '
                        "COBRO DOBLE SIN PRUEBA</h4>"
                        '<p style="font-size:13px;line-height:1.7;color:#7f1d1d;margin:0;">'
                        "El escrito dice que no hay duplicidad, y no se leyó ningún registro "
                        "que lo pruebe. Quite esa frase o anexe el registro de cada estudio "
                        "antes de radicar."
                        "</p></div>"
                    )
                logger.info("[COBRO-DOBLE] la entidad precisa un cobro doble — decide el auditor")
        except Exception as _e_cd:
            logger.debug(f"[COBRO-DOBLE] aviso no agregado: {_e_cd}")

        # ── Régimen propio contestado con el plan de las EPS (05-10-2026) ──
        # Aprobado por Yesid después de la batería del 05-10: los tres escritos
        # del PPL (B32) salieron «LISTO» razonando con «LEY 100 DE 1993, ART.
        # 48… PLAN OBLIGATORIO DE SALUD». A un régimen propio (Dispensario,
        # FOMAG, PPL, Policía) se le contesta con las normas de su régimen: el
        # plan de las EPS no le aplica. No se reescribe nada: queda NO LISTO y
        # se dice cuál frase. La ARL no entra: allí el contraste «no está en el
        # PBS, pero la ARL cubre todo» es el argumento correcto.
        try:
            from app.services.glosa_ia_prompts import (
                frase_del_regimen_de_salud,
                regimen_propio,
            )

            _reg_propio = regimen_propio(str(data.eps or ""), texto_base or "")
            if _reg_propio and "RIESGOS LABORALES" not in _reg_propio.upper():
                _frase_eps = frase_del_regimen_de_salud(_todo_el_escrito(dictamen))
                if _frase_eps:
                    from html import escape as html_escape

                    dictamen = dictamen + (
                        '<div style="background:#fee2e2;border-left:4px solid #dc2626;'
                        'padding:16px;margin:15px 0;border-radius:8px;">'
                        '<h4 style="color:#991b1b;margin:0 0 8px 0;">⛔ LE CONTESTA A UN '
                        "RÉGIMEN PROPIO CON EL PLAN DE LAS EPS</h4>"
                        '<p style="font-size:13px;line-height:1.7;color:#7f1d1d;margin:0;">'
                        f"El pagador tiene régimen propio ({html_escape(_reg_propio)}) y el "
                        "escrito razona con el plan de beneficios de las EPS: «"
                        f"{html_escape(_frase_eps[:260])}». Ese plan no le aplica: se "
                        "contesta con las normas de su régimen. Corrija esa parte antes de "
                        "radicar."
                        "</p></div>"
                    )
                    logger.warning(
                        f"[REGIMEN-PROPIO] el escrito usa el plan de las EPS: {_reg_propio}"
                    )
        except Exception as _e_rp:
            logger.debug(f"[REGIMEN-PROPIO] freno no aplicado: {_e_rp}")

        # ── Instrucciones del motor copiadas en el escrito (05-10-2026) ──
        # Aprobado por Yesid después de la batería del 05-10: B05-3 salió
        # «LISTO» con «(≈55 PALABRAS)», «(≈85 PALABRAS)» y «(≈78 PALABRAS)»
        # adentro, y B31-1 con «[RELEVANTE]». No se borran solas: queda NO
        # LISTO y se dice cuáles.
        try:
            _anotaciones = anotaciones_del_prompt(_todo_el_escrito(dictamen))
            if _anotaciones:
                from html import escape as html_escape

                dictamen = dictamen + (
                    '<div style="background:#fee2e2;border-left:4px solid #dc2626;'
                    'padding:16px;margin:15px 0;border-radius:8px;">'
                    '<h4 style="color:#991b1b;margin:0 0 8px 0;">⛔ EL ESCRITO TRAE '
                    "INSTRUCCIONES DEL MOTOR</h4>"
                    '<p style="font-size:13px;line-height:1.7;color:#7f1d1d;margin:0;">'
                    "Dentro del escrito quedaron "
                    + ", ".join(f"«{html_escape(a)}»" for a in _anotaciones[:4])
                    + ": son anotaciones del prompt o marcas sin llenar, y no van en un "
                    "documento que se radica. Bórrelas o complete el dato antes de radicar."
                    "</p></div>"
                )
                logger.warning(f"[ANOTACIONES-DEL-PROMPT] en el escrito: {_anotaciones[:4]}")
        except Exception as _e_ap:
            logger.debug(f"[ANOTACIONES-DEL-PROMPT] freno no aplicado: {_e_ap}")

        # ── «SE ADJUNTA…» con el expediente vacío (05-10-2026) ──
        # Aprobado por Yesid después de las pruebas a mano del 05-10 (B18-1 de
        # la batería: «Y SE ADJUNTA INFORME ÚNICO DE LECTURA…» sin un solo
        # soporte). Solo cuando el motor sabe que no hay nada: el servidor no
        # tiene el expediente y no se adjuntó ningún PDF. Con soportes no se
        # mira: saber si ESE documento está entre ellos es otro trabajo.
        try:
            if locals().get("_aviso_expediente_vacio"):
                _adjunta = dice_que_adjunta(_todo_el_escrito(dictamen))
                if _adjunta:
                    from html import escape as html_escape

                    dictamen = dictamen + (
                        '<div style="background:#fee2e2;border-left:4px solid #dc2626;'
                        'padding:16px;margin:15px 0;border-radius:8px;">'
                        '<h4 style="color:#991b1b;margin:0 0 8px 0;">⛔ DICE QUE ADJUNTA '
                        "DOCUMENTOS Y NO HAY NINGUNO</h4>"
                        '<p style="font-size:13px;line-height:1.7;color:#7f1d1d;margin:0;">'
                        f"El escrito dice: «{html_escape(_adjunta[:260])}». Pero en el "
                        "servidor no está el expediente de esta factura y en este análisis "
                        "no se adjuntó ningún PDF. Si se radica así, la entidad pide el "
                        "documento y ratifica la glosa. Anéxelo o quite esa frase antes de "
                        "radicar."
                        "</p></div>"
                    )
                    logger.warning("[ADJUNTA-SIN-SOPORTES] el escrito dice que adjunta algo")
        except Exception as _e_as:
            logger.debug(f"[ADJUNTA-SIN-SOPORTES] freno no aplicado: {_e_as}")

        # ── El escrito pide menos plata de la que la entidad ya reconoció ──
        # 15-09-2026 (Dispensario, texto fijo DMBUG). El aviso se arma allá
        # arriba y se pega aquí, con los demás avisos del motor, fuera del
        # escrito (revisión del 08-10: dentro del escrito el papel radicable no
        # lo podía quitar sin llevarse el escrito entero).
        _aviso_pm = locals().get("_aviso_pide_menos")
        if _aviso_pm:
            dictamen = dictamen.rstrip() + _aviso_pm

        # ── Sin la fecha del servicio no se sabe qué contrato rige (07-10-2026) ──
        # Es un dato que completa el auditor, no un defecto del escrito. Antes
        # lo decía la ficha del contrato DENTRO del papel («VERIFICAR LA FECHA
        # DEL SERVICIO ANTES DE RADICAR»), y el freno de abajo dejaba el escrito
        # NO LISTO por una frase que había puesto el propio motor.
        #
        # 08-10-2026 (revisión): en TODAS las glosas, no solo en las de tarifa.
        # La ficha («CONTRATO CON VIGENCIA TERMINADA… TARIFA NO DETERMINADA»)
        # sale en el papel de cualquier causal, y la regla de Yesid del 05-10
        # (GL-4895, un CO0801 del PPL) es que sin la fecha el escrito no sale
        # validado. Ahora sale «LISTO — antes de radicar, complete la fecha».
        try:
            from app.services.glosa_ia_prompts import get_contrato as _ficha_por_fecha

            _ficha_sin_fecha = _ficha_por_fecha(
                str(getattr(data, "eps", "") or ""), locals().get("_fecha_servicio")
            )
            if _ficha_sin_fecha and _ficha_sin_fecha.get("_tarifa_indeterminada"):
                from html import escape as _esc_fecha

                dictamen = dictamen + (
                    '<div style="background:#fef3c7;border-left:4px solid #b45309;'
                    'padding:16px;margin:15px 0;border-radius:8px;">'
                    '<h4 style="color:#92400e;margin:0 0 8px 0;">⚠ FALTA LA FECHA DEL '
                    "SERVICIO PARA SABER QUÉ CONTRATO RIGE</h4>"
                    '<p style="font-size:13px;line-height:1.7;color:#78350f;margin:0;">'
                    + _esc_fecha(str(_ficha_sin_fecha.get("numero") or ""))
                    + " Escriba la fecha de radicación o de recepción en el formulario "
                    "y vuelva a analizar: con la fecha, el motor busca el contrato que "
                    "regía ese día y su tarifa. Es un dato que falta, no un error del "
                    "escrito."
                    "</p></div>"
                )
                logger.info("[FECHA-PENDIENTE] glosa sin fecha del servicio")
        except Exception as _e_fp:
            logger.debug(f"[FECHA-PENDIENTE] aviso no aplicado: {_e_fp}")

        # ── El documento le da instrucciones al auditor (05-10-2026) ──
        # Aprobado por Yesid después de las pruebas a mano (GL-4895, sin
        # fechas). No se borra nada: lo que dicen es cierto —falta el dato—,
        # pero no puede salir validado. Con la fecha en el formulario, la ficha
        # busca el contrato de ese día y esas frases ya no salen.
        try:
            _instrucciones = instrucciones_para_el_auditor(dictamen)
            if _instrucciones:
                from html import escape as html_escape

                dictamen = dictamen + (
                    '<div style="background:#fee2e2;border-left:4px solid #dc2626;'
                    'padding:16px;margin:15px 0;border-radius:8px;">'
                    '<h4 style="color:#991b1b;margin:0 0 8px 0;">⛔ FALTA LA FECHA DEL '
                    "SERVICIO: EL DOCUMENTO LE DA INSTRUCCIONES AL AUDITOR</h4>"
                    '<p style="font-size:13px;line-height:1.7;color:#7f1d1d;margin:0;">'
                    "En lo que se radica quedó "
                    + " y ".join(
                        f"«{html_escape(frase)}» (renglón {html_escape(renglon)})"
                        for renglon, frase in _instrucciones[:3]
                    )
                    + ". Son instrucciones para usted, no para la entidad. Escriba la "
                    "fecha de radicación o de recepción en el formulario y vuelva a "
                    "analizar: con la fecha, el motor busca el contrato que regía ese "
                    "día y esas frases ya no salen."
                    "</p></div>"
                )
                logger.warning(f"[INSTRUCCIONES-AL-AUDITOR] en el documento: {_instrucciones[:3]}")
        except Exception as _e_ia:
            logger.debug(f"[INSTRUCCIONES-AL-AUDITOR] freno no aplicado: {_e_ia}")

        # ── La cuenta SOAT del motor, para el auditor (05-10-2026) ──
        # Aprobado por Yesid: con la cuenta hecha, se le muestra paso a paso;
        # si no se pudo hacer, se le dice por qué. No frena nada.
        try:
            from app.services.generador.tarifas import aviso_de_la_cuenta_soat

            _aviso_soat = aviso_de_la_cuenta_soat(
                info_tarifa, eps=str(data.eps or ""), fecha_servicio=_fecha_servicio
            )
            if _aviso_soat:
                from html import escape as html_escape

                dictamen = dictamen + (
                    '<div style="background:#eff6ff;border-left:4px solid #2563eb;'
                    'padding:16px;margin:15px 0;border-radius:8px;">'
                    '<h4 style="color:#1e3a8a;margin:0 0 8px 0;">ⓘ LA CUENTA SOAT DEL MOTOR</h4>'
                    '<p style="font-size:13px;line-height:1.7;color:#1e3a8a;margin:0;">'
                    f"{html_escape(_aviso_soat)}</p></div>"
                )
        except Exception as _e_cs:
            logger.debug(f"[SOAT-2026] aviso no agregado: {_e_cs}")

        # ── La cuenta de la tarifa favorece a la entidad: lo decide el auditor ──
        # 30-09-2026 (aprobado por Yesid, «Tarifas: el motor pone la cuenta»).
        # Si con el anexo del contrato se facturó más de lo pactado, o la entidad
        # ya reconoció lo pactado, el motor no pone esas cifras en un escrito que
        # pide el levantamiento (`generador.tarifas`): recomienda REVISAR y le
        # dice al auditor la diferencia, para que él decida.
        try:
            _ct = locals().get("_cuenta_tarifa")
            if _ct is not None and _ct.decide_el_auditor:
                from html import escape as html_escape

                accion_ia = "REVISAR"
                valor_defender_ia = 0.0
                valor_aceptar_ia = 0.0
                dictamen = dictamen + (
                    '<div style="background:#fef3c7;border-left:4px solid #d97706;'
                    'padding:16px;margin:15px 0;border-radius:8px;">'
                    '<h4 style="color:#92400e;margin:0 0 8px 0;">⚠ LA CUENTA DE LA TARIFA '
                    "FAVORECE A LA ENTIDAD: LO DECIDE EL AUDITOR</h4>"
                    '<p style="font-size:13px;line-height:1.7;color:#78350f;margin:0;">'
                    f"{html_escape(_ct.aviso)} El motor no recomienda defender el 100 %."
                    "</p></div>"
                )
                logger.info(
                    f"[CUENTA-TARIFA] favorece a la entidad — decide el auditor: {_ct.aviso}"
                )
        except Exception as _e_ct:
            logger.debug(f"[CUENTA-TARIFA] aviso no agregado: {_e_ct}")

        # ── Esto no es una glosa: es una DEVOLUCIÓN (05-08-2026) ─────────
        # «DE1601 FACTURA DEVUELTA POR NO CORRESPONDER A USUARIO» se
        # respondió con el formato de glosa de facturación, porque el único
        # sitio del sistema que nombraba los códigos DE los mapeaba a FA.
        # Son trámites distintos: la factura vuelve COMPLETA y se radica de
        # nuevo corregida; no se «controvierte» un valor.
        try:
            if str(codigo_det or "").upper().startswith("DE"):
                dictamen = dictamen + (
                    '<div style="background:#fef3c7;border-left:4px solid #b45309;'
                    'padding:16px;margin:15px 0;border-radius:8px;">'
                    '<h4 style="color:#92400e;margin:0 0 8px 0;">OJO: ESTO ES UNA '
                    "DEVOLUCIÓN, NO UNA GLOSA</h4>"
                    '<p style="font-size:13px;line-height:1.7;color:#78350f;margin:0;">'
                    f"El código <b>{codigo_det}</b> es de DEVOLUCIÓN (art. 57 de la Ley "
                    "1438 de 2011 y anexo de devoluciones de la Resolución 2284 de 2023). "
                    "El trámite es distinto al de una glosa: la factura vuelve COMPLETA y "
                    "hay que <b>corregir la causa y radicarla de nuevo</b> dentro del "
                    "término, no controvertir un valor. Esta respuesta sirve para "
                    "sustentar que la devolución no procede; si la causa es real, lo que "
                    "corresponde es corregir y volver a radicar."
                    "</p></div>"
                )
                logger.info(f"[DEVOLUCION] {codigo_det}: aviso de trámite agregado")
        except Exception as _e_dev:
            logger.debug(f"[DEVOLUCION] aviso no agregado: {_e_dev}")

        # 08-09-2026 — Lo último que se le hace al texto antes de entregarlo.
        # (1) Si nunca se supo la EPS, «OTRA / SIN DEFINIR» no puede quedar en
        #     el escrito radicable como si fuera su nombre.
        # (2) Si el propio motor marcó el dictamen como no listo para radicar,
        #     la pantalla tiene que saberlo para NO estamparle el sello verde.
        try:
            dictamen = _neutralizar_eps_generica_en_dictamen(dictamen, getattr(data, "eps", ""))
        except Exception as _e_neg:
            logger.debug(f"[EPS-GENERICA-EN-TEXTO] no aplicada: {_e_neg}")
        # (3) 24-09-2026 — una comilla sin pareja. Va aquí, al final de todo,
        #     porque las redes de arriba todavía borran texto y se pueden
        #     llevar una » que ya había sido contada.
        try:
            _dictamen_comillas_ok = _quitar_comillas_sin_cerrar(dictamen)
            if _dictamen_comillas_ok != dictamen:
                dictamen = _dictamen_comillas_ok
                logger.warning("[COMILLA-SIN-CERRAR] comilla sin pareja retirada del escrito")
        except Exception as _e_cs:
            logger.debug(f"[COMILLA-SIN-CERRAR] limpieza no aplicada: {_e_cs}")
        # `verif_citas` va también: un hallazgo de severidad ALTA es un
        # bloqueo aunque no haya dejado marca en el texto (caso 2).
        #
        # 07-10-2026 (pedido de Yesid: «que ya se deje de salir respuestas con
        # NO LISTO»). NO LISTO es solo el defecto del escrito. Lo que falta y
        # completa el auditor —el soporte en la carpeta, la fecha, la cifra de
        # la tarifa— va aparte, en `faltan_datos`: el escrito sale
        # «LISTO — antes de radicar, complete…». Con la IA de prueba que contesta
        # la objeción (`tools/medir_bateria_sin_ia.py`), 51 de los 58 casos de la
        # batería salían NO LISTO solo por esto; ahora, 2 (sin entidad).
        _motivos_bloqueo, _faltan_datos = separar_datos_y_defectos(
            _bloqueos_para_radicar(dictamen, locals().get("verif_citas"))
        )

        # 09-09-2026 — QUE LOS DOS INDICADORES NO SE CONTRADIGAN. Salía
        # «riesgo BAJO — alta probabilidad de levantamiento» junto al sello
        # rojo de «NO RADICAR». Si el motor no deja radicar el escrito, la
        # entidad va a encontrar el mismo defecto: el riesgo no puede quedar
        # en verde. Manda el bloqueo, y cada motivo entra como factor a la
        # vista para que se vea POR QUÉ subió.
        try:
            from app.services.riesgo_ratificacion import elevar_por_bloqueo

            riesgo = elevar_por_bloqueo(riesgo, _motivos_bloqueo)
        except Exception as _e_rb:
            logger.debug(f"[RIESGO-BLOQUEO] no elevado: {_e_rb}")

        # 28-09-2026 — lo mismo con la confianza, el auto-pilot y el porcentaje
        # de éxito: con «NO LISTO» ninguno dice ENVIAR, enviable ni 95 %. Se
        # calculaban antes de saber del bloqueo (corrida de la tarde de la 538275).
        try:
            from app.services.auto_pilot_decision import frenar_por_bloqueo
            from app.services.confidence_scorer import bajar_por_bloqueo

            confianza = bajar_por_bloqueo(confianza, _motivos_bloqueo)
            # El piloto automático no radica solo con un dato pendiente: lo
            # tiene que completar una persona. Pero sin decir que «no deja
            # radicar» ni subir a «intervenir»: el escrito está listo.
            auto_pilot = frenar_por_bloqueo(auto_pilot, _motivos_bloqueo, datos=_faltan_datos)
            _conf_bloq = (confianza or {}).get("score") if isinstance(confianza, dict) else None
            if _motivos_bloqueo and isinstance(_conf_bloq, (int, float)):
                # Solo el techo de «confianza + 10». Sin volver a descontar las
                # citas, que ya se descontaron, y sin el piso de 15: un porcentaje
                # que ya estaba en 7 no puede subir por estar bloqueado.
                score = round(min(float(score), _conf_bloq * 100.0 + 10.0), 1)
        except Exception as _e_cb:
            logger.debug(f"[CONFIANZA-BLOQUEO] no aplicado: {_e_cb}")

        # 25-09-2026 — La nota de la fecha del RIPS va por todos los caminos,
        # también los de salida temprana: el texto fijo y el dictamen directo
        # escogen el contrato con esa fecha. No es una corrección inventada:
        # es de dónde salió un dato.
        if _nota_fecha_rips:
            _correcciones = [_nota_fecha_rips] + list(locals().get("_correcciones") or [])

        resultado = GlosaResult(
            tipo=f"RESPUESTA {cod_res}",
            resumen=f"DEFENSA TÉCNICA: {pac_ia}",
            dictamen=dictamen,
            codigo_glosa=codigo_det,
            valor_objetado=valor_raw,
            valor_objetado_glosa=(valor_de_la_glosa if valor_de_la_glosa != valor_raw else None),
            paciente=pac_ia,
            mensaje_tiempo=msg_tiempo,
            color_tiempo=color_tiempo,
            etapa_procesal=(locals().get("_etapa_procesal") or "INICIAL"),
            score=score,
            dias_restantes=max(0, DIAS_HABILES_LIMITE_EXTEMPORANEA - dias),
            modelo_ia=modelo_usado,
            riesgo_ratificacion=riesgo,
            accion_ia=(accion_ia or None),
            valor_aceptar_ia=(valor_aceptar_ia if valor_aceptar_ia > 0 else None),
            valor_defender_ia=(valor_defender_ia if valor_defender_ia > 0 else None),
            verificacion_citas=verif_citas,
            # Lo que las redes arreglaron solas. locals().get porque hay
            # caminos de salida temprana que no pasan por el bloque de redes:
            # en esos el campo va vacío, que es la verdad, no una lista falsa.
            correcciones=(locals().get("_correcciones") or None),
            # La misma fecha, para la constancia contractual del expediente:
            # así no vuelve al share ni puede salir con otra.
            fecha_servicio_rips=(_fecha_servicio if _rips_servicio is not None else None),
            confianza=confianza,
            auto_pilot=auto_pilot,
            # Mejora #3: campos estructurados confirmados (None si flag OFF o
            # la IA no emitió el bloque). locals().get evita NameError si el
            # flujo no pasó por el bloque de extracción (p.ej. early-return).
            campos_estructurados=locals().get("_campos_finales"),
            bloqueado_para_radicar=bool(_motivos_bloqueo),
            motivos_bloqueo=(_motivos_bloqueo or None),
            faltan_datos=(_faltan_datos or None),
            no_exigibles_contestados=(
                list(_fijo_compra.get("no_exigibles") or []) or None
                if tipo_glosa == "SO_FACTURA_DE_COMPRA" and _fijo_compra
                else None
            ),
        )
        # Memoria (Render Free 512 MB): el análisis dejó en memoria PDFs
        # decodificados, prompts grandes, y caché de respuestas IA. Si no
        # forzamos GC ahora, varios análisis seguidos llegan al límite y
        # disparan OOM kill (~90s downtime). Llamada explícita reduce
        # picos de heap entre 50-80 MB en pruebas locales.
        try:
            import gc as _gc

            _gc.collect()
        except Exception:
            pass

        # PostHog event tracking. Best-effort, no falla si está down.
        # OJO: solo enviamos métricas, NUNCA texto del paciente / dictamen.
        # 08-09-2026: esto era `float(re.sub(r"[^\d.]", "", valor_raw))`, que lee
        # el punto de MILES como decimal: «$ 19.500» daba 19.5, y con dos puntos
        # («$ 1.240.000») reventaba y caía en el except con 0.0. O sea que TODA
        # glosa de más de un millón se contaba en el cajón «<100K».
        # `parse_valor_cop` entiende el formato colombiano y existe justo para esto.
        try:
            from app.utils.moneda import parse_valor_cop as _pvc_tel

            _valor_num = float(_pvc_tel(valor_raw) or 0)
        except Exception:
            _valor_num = 0.0
        try:
            from app.services.posthog_service import capture

            capture(
                event="glosa_analizada",
                distinct_id=hint_gestor or "anonimo",
                properties={
                    "eps": (data.eps or "").upper()[:80],
                    "codigo_glosa": codigo_det,
                    "codigo_respuesta": cod_res,
                    "tipo_glosa": tipo_glosa,
                    "modelo_ia": modelo_usado,
                    "score": score,
                    "es_extemporanea": bool(es_extemporanea),
                    "es_ratificacion": bool(es_ratificacion),
                    "tiene_pdf": bool(tiene_pdf),
                    "valor_objetado_bucket": (
                        "<100K"
                        if _valor_num < 100_000
                        else "<1M"
                        if _valor_num < 1_000_000
                        else "<10M"
                        if _valor_num < 10_000_000
                        else ">=10M"
                    ),
                    "primary_ai_config": self.primary_ai,
                    "modo_resp": modo_resp,
                },
            )
        except Exception:
            pass  # tracking no debe romper el flujo

        return resultado

    def _calcular_score(
        self,
        tipo_glosa: str,
        es_extemporanea: bool,
        es_ratificacion: bool,
        tiene_pdf: bool,
        es_urgencia: bool,
        es_tarifa: bool,
        argumento_generado: str = "",
    ) -> float:
        if es_extemporanea:
            base = 99.0
        elif es_ratificacion:
            base = 92.0
        elif es_urgencia:
            base = 90.0
        elif es_tarifa:
            base = 75.0
        else:
            base = 85.0

        if tiene_pdf:
            base = min(100.0, base + 5.0)

        if argumento_generado:
            normas_citadas = len(
                re.findall(
                    r"(LEY\s*\d+|DECRETO\s*\d+|RESOLUCIÓN|RESOLUCIÓN\s*\d+|ART\.\s*\d+|ARTÍCULO\s*\d+|SENTENCIA)",
                    argumento_generado.upper(),
                )
            )
            bonus_normas = min(5.0, normas_citadas * 0.5)

            bonus_longitud = min(3.0, len(argumento_generado) / 300)

            base = min(100.0, base + bonus_normas + bonus_longitud)

            if normas_citadas >= 3:
                logger.info(
                    f"Score bonus: {normas_citadas} normas citadas, {len(argumento_generado)} chars"
                )

        return round(base, 1)

    def _xml(self, tag: str, texto: str, default: str) -> str:
        m = re.search(rf"<{tag}>(.*?)</{tag}>", texto, re.IGNORECASE | re.DOTALL)
        return m.group(1).strip() if m else default

    def _determinar_tipo_glosa(self, prefijo: str, texto: str) -> str:
        texto_lower = texto.lower()
        # 1) Extemporaneidad tiene prioridad absoluta
        if "extempor" in texto_lower or prefijo == "EX":
            return "EXT_EXTEMPORANEA"
        # 2) Si el prefijo del código es explícito, usarlo
        if prefijo == "TA":
            return "TA_TARIFA"
        elif prefijo == "SO":
            return "SO_SOPORTES"
        elif prefijo == "AU":
            return "AU_AUTORIZACION"
        elif prefijo == "CO":
            return "CO_COBERTURA"
        elif prefijo == "CL":
            return "CL_PERTINENCIA"
        elif prefijo == "PE":
            return "CL_PERTINENCIA"  # retrocompatibilidad: PE → CL
        elif prefijo == "DE":
            # Una DEVOLUCIÓN no es una glosa: la factura vuelve completa y
            # se radica de nuevo corregida, con su propio trámite y plazos
            # (art. 57 Ley 1438; anexo de devoluciones de la Res. 2284/2023).
            # Hasta el 05-08-2026 el único lugar del sistema que nombraba
            # los códigos DE los mapeaba a FA, así que una devolución se
            # respondía con el formato de glosa de facturación.
            return "DE_DEVOLUCION"
        elif prefijo == "FA":
            return "FA_FACTURACION"
        elif prefijo == "IN":
            return "IN_INSUMOS"
        elif prefijo == "ME":
            return "ME_MEDICAMENTOS"
        # 3) Sin código reconocido → detectar por keywords del texto.
        #    Orden importa: SOPORTES antes que FACTURACIÓN porque "falta de
        #    soporte" contiene "factura" implícito en muchos casos.
        #    Auditoría 10-jun-2026 P1-5: el matching por substring exacto
        #    perdía variantes reales ("injustificados" ≠ "no justificado
        #    clínicamente", "no existe evidencia" ≠ "falta de evidencia",
        #    "tornillos y placas" ≠ "dispositivo médico") → 6 de 10 glosas
        #    de texto libre caían al fallback FA y recibían plantilla
        #    genérica de contrato. Se amplían stems por familia.

        # ME tiene prioridad cuando el objeto ES un medicamento con tema
        # de cobertura ("medicamento fuera del PBS"): el módulo ME trae la
        # defensa correcta (prescripción del tratante, no-PBS→ADRES, y la
        # variante FF.MM.). Si se dejara a CO, respondía cobertura genérica.
        if (
            "medicament" in texto_lower or "farmaco" in texto_lower or "fármaco" in texto_lower
        ) and (
            "pbs" in texto_lower or "mipres" in texto_lower or "plan de beneficios" in texto_lower
        ):
            return "ME_MEDICAMENTOS"

        if any(
            p in texto_lower
            for p in [
                "soporte",
                "historia clínica",
                "historia clinica",
                "rips",
                "documento",
                "anexo",
                "epicrisis",
                "firma médica",
                "firma medica",
                "ordenes médicas",
                "ordenes medicas",
                "sin adjuntar",
                "falta de evidencia",
                # "No existe evidencia de realización del procedimiento."
                # (texto libre real 10-jun-2026) — la defensa es probatoria
                # (HC/RIPS = prueba de la prestación) → SO, no FA genérico.
                "no existe evidencia",
                "sin evidencia",
                "evidencia de realiza",
                "no se evidencia la atencion",
                "no se evidencia la atención",
            ]
        ):
            return "SO_SOPORTES"
        if any(
            p in texto_lower
            for p in [
                "tarifa",
                "liquidación",
                "liquidacion",
                "manual tarifario",
                "soat -",
                "soat menos",
                "homologación",
                "homologacion",
                "diferencia en valor",
                "descuento unilateral",
                "uvb",
                # 18-08-2026 — así es como la EPS escribe de verdad una glosa
                # de tarifa, y ninguna de estas tres formas caía en TA:
                #   "se glosa servicio por MAYOR VALOR COBRADO según contrato"
                #   "se cobra POR ENCIMA DE LO PACTADO"
                #   "VALOR SUPERIOR AL CONTRATADO"
                # Caían en FA (facturación) porque no dicen la palabra
                # "tarifa". El costo de esa confusión: la defensa se arma como
                # un problema de facturación y nunca se invoca la tarifa
                # pactada, la homologación CUPS→SOAT ni el Manual Tarifario,
                # que es justo lo que tumba este tipo de glosa. Res. 2284/2023
                # clasifica el mayor valor cobrado en la familia TA.
                "mayor valor",
                "por encima de lo pactado",
                "superior a lo pactado",
                "superior al contratado",
                "superior al pactado",
                "no corresponde al valor pactado",
                "sobrepasa lo pactado",
            ]
        ):
            return "TA_TARIFA"
        if any(
            p in texto_lower
            for p in [
                "autorización",
                "autorizacion",
                "orden previa",
                "orden de servicio",
                "sin autorización",
                "sin autorizacion",
                "urgencia sin autorización",
                "remisión",
                "remision",
            ]
        ):
            return "AU_AUTORIZACION"
        if any(
            p in texto_lower
            for p in [
                "cobertura",
                "pbs",
                "plan de beneficios",
                "no incluido",
                "exclusión",
                "exclusion",
                "no pbs",
                "adres",
            ]
        ):
            return "CO_COBERTURA"
        if any(
            p in texto_lower
            for p in [
                "pertinencia",
                "no pertinente",
                "indicación clínica",
                "indicacion clinica",
                "criterio médico",
                "criterio medico",
                "autonomía médica",
                "autonomia medica",
                "no justificado clínicamente",
                # Estancia/UCI y calidad asistencial son disputas de
                # pertinencia clínica, no de facturación (casos reales
                # 10-jun-2026: "8 días de UCI... injustificados" y
                # "reingreso ≤15 días por manejo deficiente" caían a FA
                # y la respuesta ni mencionaba UCI/reingreso).
                "injustificad",
                " uci",
                "estancia",
                "días de hospitalizac",
                "dias de hospitalizac",
                "reingreso",
                "relación clínica",
                "relacion clinica",
                "manejo deficiente",
                "evento adverso",
                "fallecimiento",
            ]
        ):
            return "CL_PERTINENCIA"
        if any(
            p in texto_lower
            for p in [
                "insumo",
                "material",
                "precio",
                "prótesis",
                "protesis",
                "dispositivo médico",
                "dispositivo medico",
                # "Tornillos y placas no soportados contractualmente."
                # (texto libre real 10-jun-2026) — material de osteosíntesis
                # es la disputa de insumos clásica; caía a FA genérico.
                "dispositivo",
                "tornillo",
                "placa",
                "osteosíntesis",
                "osteosintesis",
                "clavo intramedular",
            ]
        ):
            return "IN_INSUMOS"
        if any(
            p in texto_lower
            for p in [
                "medicamento",
                "fármaco",
                "farmaco",
                "fórmula",
                "formula",
                "tocilizumab",
                "dosis",
                "vial",
            ]
        ):
            return "ME_MEDICAMENTOS"
        # 4) Último recurso: FACTURACIÓN como fallback
        return "FA_FACTURACION"

    def _extraer_codigo_glosa(self, texto: str) -> str:
        # Devuelve el primer código encontrado. Para detectar TODOS, usar _extraer_codigos_glosa.
        m = re.search(r"\b(TA|SO|AU|CO|CL|PE|FA|SE|IN|ME|EX|DE)\d{2,4}\b", texto)
        return m.group(0) if m else "N/A"

    def _extraer_codigos_glosa(self, texto: str) -> list[str]:
        """Devuelve TODOS los códigos de glosa detectados (sin duplicados, en orden)."""
        return codigos_de_glosa(texto)

    def _extraer_valor(self, texto: str) -> str:
        """Extrae el valor monetario de la glosa. Tolera errores comunes:
          - "%150.000" o "%150000"  → typo '%' por '$' (frecuente en correos)
          - "$ 150.000" / "$150,000" / "150.000 pesos"
          - "por valor de 150.000" / "valor objetado: 150000"
          - "1'500.000" (separador apóstrofe colombiano)
          - "$850 millones" / "120 mil pesos" (multiplicadores verbales)
        Devuelve "$ <num>" formateado, o "$ 0.00" si no encuentra nada.
        """
        if not texto:
            return "$ 0.00"
        t = texto.replace("'", ".")  # 1'500.000 → 1.500.000

        # Multiplicadores verbales PRIMERO: "factura de $850 millones" se
        # extraía como "$ 850" (el regex capturaba el número y descartaba
        # la palabra) — visto en producción 10-jun-2026: la glosa entró a
        # BD con $850, el dashboard sumó +850 y el router la clasificó
        # MEDIA→Groq en vez de COMPLEJA→Claude. El número expandido se
        # devuelve en formato colombiano (puntos de miles) para que
        # cualquier parse_valor_cop downstream lo lea bien.
        m_mult = re.search(
            r"\$?\s*([\d][\d\.,]*)\s*(mil(?:es)?\s+(?:de\s+)?millones|millones|mill[oó]n|mil)\b",
            t,
            re.IGNORECASE,
        )
        if m_mult:
            from app.utils.moneda import parse_valor_cop as _pvc

            valor_num = _pvc(f"{m_mult.group(1)} {m_mult.group(2)}")
            if valor_num > 0:
                return "$ " + f"{int(round(valor_num)):,}".replace(",", ".")

        # Ronda 26/29: el OBJETADO ETIQUETADO manda. El lookahead consume la
        # corrida numérica completa para que "VALOR OBJETADO 100%" no
        # devuelva "$ 100" por backtracking; con varios sub-conceptos gana
        # el TOTAL etiquetado y, en su defecto, el MAYOR valor objetado.
        from app.utils.moneda import parse_valor_cop as _pvc_lab

        # 31-08-2026 — EL MOTOR DEFENDÍA EL VALOR FACTURADO, NO EL GLOSADO.
        #
        # Lo destapó la tanda de pruebas de estrés: en las CINCO el dictamen
        # salió defendiendo el valor facturado. En ST-04, con esta glosa:
        #
        #     VALOR FACTURADO: $3.870.000  VALOR GLOSADO: $1.980.000
        #
        # el dictamen decía «VALOR OBJETADO $3.870.000». La EPS solo objetó
        # 1.980.000: el hospital estaba discutiendo casi el doble de lo que le
        # glosaron, y esa desproporción se la tumba cualquier auditor.
        #
        # La causa: esta lista solo conocía la palabra «objetado». «GLOSADO»
        # —que es la que usan de verdad las EPS y la que trae la columna
        # VALOR_GLOSADO de los archivos del ADRES— no estaba, así que el valor
        # caía a los patrones genéricos de abajo, que toman EL PRIMER número
        # con «$» del texto. Y en el formato normal de una glosa el primero es
        # el facturado.
        #
        # Se agregan las formas reales: glosado, no conciliado, no aceptado,
        # rechazado, y las abreviaturas «VR» y «VLR» que aparecen en los
        # archivos de las entidades.
        for _p_lab in (
            r"\btotal\s+objetado[:\s]*\$?\s*([\d][\d\.,]{2,})(?![\d\.,]*\s*%)",
            r"\btotal\s+glosad[oa][:\s]*\$?\s*([\d][\d\.,]{2,})(?![\d\.,]*\s*%)",
            r"\b(?:valor|vr|vlr)\.?\s+objetado[:\s]*\$?\s*([\d][\d\.,]{2,})(?![\d\.,]*\s*%)",
            r"\b(?:valor|vr|vlr)\.?\s+glosad[oa][:\s]*\$?\s*([\d][\d\.,]{2,})(?![\d\.,]*\s*%)",
            r"\b(?:valor|vr|vlr)\.?\s+no\s+(?:conciliado|aceptado)[:\s]*\$?\s*([\d][\d\.,]{2,})(?![\d\.,]*\s*%)",
            r"\b(?:valor|vr|vlr)\.?\s+rechazado[:\s]*\$?\s*([\d][\d\.,]{2,})(?![\d\.,]*\s*%)",
        ):
            _hits = re.findall(_p_lab, t, re.IGNORECASE)
            if _hits:
                _mejor = max(_hits, key=lambda x: _pvc_lab(x) or 0)
                return _en_pesos_colombianos(_mejor)

        # Caso H (02-09-2026) — GLOSA POR PORCENTAJE. «SE GLOSA EL 25 % DEL VALOR
        # TOTAL DE LA FACTURA» sobre una factura de $10.000.000 son $2.500.000,
        # no $10.000.000. Python hace la cuenta antes de que el patrón genérico
        # agarre el total. Solo si hay porcentaje asociado al total Y una base.
        _pct_val = _rcf.valor_glosa_por_porcentaje(t)
        if _pct_val:
            return _en_pesos_colombianos(f"{int(_pct_val):,}".replace(",", "."))

        # Caso O (02-09-2026) — GLOSADO $0. Si el valor glosado/objetado es
        # explícitamente cero, la glosa es informativa: el objetado ES $0. Sin
        # esto, el patrón genérico agarraba el «ACEPTADO $500.000» de al lado.
        if _rcf.glosa_es_informativa_cero(t):
            return "$ 0.00"

        # EL FACTURADO NUNCA ES EL OBJETADO. Si el texto rotula un valor como
        # facturado (o cobrado, o total de la factura) y ningún rótulo de los
        # de arriba enganchó, ese número se saca del camino antes de que los
        # patrones genéricos lo agarren por ser el primero que aparece.
        # Se opera sobre una copia: el texto original no se toca.
        _t_sin_facturado = re.sub(
            r"\b(?:valor|vr|vlr)?\.?\s*(?:facturado|cobrado|total\s+factura|aceptad[oa]|reconocid[oa])[:\s]*\$?\s*[\d][\d\.,]{2,}",
            " ",
            t,
            flags=re.IGNORECASE,
        )
        if _t_sin_facturado != t and re.search(r"[\d]", _t_sin_facturado):
            t = _t_sin_facturado

        # 06-10-2026 (GL-4966) — EN UNA FILA DE EXCEL, LA COLUMNA DEL VALOR VA
        # ANTES QUE LOS «$» DE LA OBSERVACIÓN. COOSALUD escribe en la
        # observación el valor de cada causal («…AUTOMATIZADO)$40659»,
        # «- SO3401$157659») y el patrón del «$» de abajo se quedaba con el
        # primero, que era el del TA2901: la glosa entera quedó por $40.659 y la
        # columna de la fila dice $157.659. Solo cuando la fila trae UNA celda
        # de plata; con dos o más no se sabe cuál es la objetada y todo sigue
        # como antes.
        _celdas = _celdas_de_plata(t)
        if len(_celdas) == 1:
            return _en_pesos_colombianos(_celdas[0])

        patrones = [
            r"\$\s*([\d][\d\.,]{2,})",
            r"%\s*([\d][\d\.,]{2,})",
            r"\bvalor\s+de\s*\$?\s*([\d][\d\.,]{2,})",
            r"\bpor\s+valor\s+de\s*\$?\s*([\d][\d\.,]{2,})",
            r"\b([\d][\d\.,]{4,})\s*(?:pesos|cop|cop\.|col\$)\b",
            # 21-08-2026. Va de ÚLTIMO a propósito: solo actúa si ninguno de
            # los de arriba enganchó, así no le quita precedencia a nada.
            #
            # Yesid pegó «CL0801 - ... - 898201 ESTUDIO DE COLORACION - valor
            # 279900» y el dictamen salió diciendo VALOR OBJETADO «$ 0.00»:
            # los patrones exigían «$», o «valor DE», o el sufijo «pesos». Un
            # «valor 279900» a secas —que es como lo escribe cualquiera— no
            # cumplía ninguno. Y un dictamen que declara cero pesos objetados
            # ante la EPS es una cifra falsa, no un detalle de formato.
            #
            # El lookahead descarta «valor 100%»: un porcentaje no es plata.
            r"\bvalor(?:\s+(?:total|unitario|glosad[oa]|objetad[oa]|facturad[oa]|cobrad[oa]))?"
            # Dos dígitos mínimo, no tres: la glosa de la dipirona era de
            # TREINTA pesos («valor 30») y con {2,} se perdía. Un solo dígito
            # sí se descarta — «valor 2 conceptos» no es plata.
            r"\s*[:=]?\s+\$?\s*([\d][\d\.,]{1,})(?![\d\.,]*\s*%)",
        ]
        for p in patrones:
            m = re.search(p, t, re.IGNORECASE)
            if m:
                raw = m.group(1).strip().rstrip(".,")
                if any(ch.isdigit() for ch in raw):
                    return _en_pesos_colombianos(raw)

        # Filas pegadas desde Excel (TSV): "TA0801⇥882298⇥DESCRIPCIÓN⇥36.402⇥MOTIVO".
        # El valor viene como columna SIN '$' y los patrones de arriba no lo
        # ven → entraba $0 a BD y la recomendación decía "facturó $0"
        # (visto en producción 11-jun-2026). Heurística segura: solo celdas
        # con formato colombiano de miles (punto cada 3 dígitos, decimal
        # coma opcional) — "36.402" sí, "882298" (CUPS) no, "TA0801" no.
        if _celdas:
            return _en_pesos_colombianos(_celdas[0])

        # Números deletreados en palabras (12-jun-2026, ronda 2 — fix #7):
        # "por novecientos cincuenta y dos millones de pesos" entraba como
        # $0.00. Último intento, conservador: solo corre un patrón cardinal
        # claro que TERMINA en escala (mil / millón / millones) — nada de
        # NLP; la conversión vive en moneda.palabras_a_numero.
        m_cardinal = re.search(
            r"\b((?:(?:un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|"
            r"trece|catorce|quince|dieci\w+|veinti\w+|veinte|treinta|cuarenta|cincuenta|"
            r"sesenta|setenta|ochenta|noventa|cien|ciento|doscient\w+|trescient\w+|"
            r"cuatrocient\w+|quinient\w+|seiscient\w+|setecient\w+|ochocient\w+|"
            r"novecient\w+|mil|mill[oó]n|millones|y)\s+)+(?:mil|mill[oó]n|millones))\b",
            t,
            re.IGNORECASE,
        )
        if m_cardinal:
            from app.utils.moneda import palabras_a_numero as _pan

            valor_letras = _pan(m_cardinal.group(1))
            if valor_letras > 0:
                return f"$ {int(round(valor_letras)):,}".replace(",", ".")
        return "$ 0.00"

    def _calcular_dias_habiles(self, f1, f2) -> Optional[int]:
        """Días hábiles entre f1 y f2 (strings ISO "YYYY-MM-DD...").

        Devuelve None si las fechas no se pueden parsear. ANTES devolvía 0,
        y 0 días = "DENTRO DE TÉRMINOS": un error de formato clasificaba la
        glosa como en términos y la defensa por extemporaneidad (RE9502) se
        perdía en silencio (auditoría jun-2026, P1 #5). El caller debe
        tratar None como "no se sabe" y pedir verificación de fechas.
        """
        try:
            d1 = datetime.strptime(str(f1)[:10], "%Y-%m-%d")
            d2 = datetime.strptime(str(f2)[:10], "%Y-%m-%d")
        except (TypeError, ValueError):
            logger.error(f"_calcular_dias_habiles: fechas no parseables f1={f1!r} f2={f2!r}")
            return None
        dias, curr = 0, d1
        while curr < d2:
            curr += timedelta(days=1)
            if curr.weekday() < 5 and curr.strftime("%Y-%m-%d") not in FERIADOS_CO:
                dias += 1
        return dias

    def _wrapper_auditoria_html(
        self,
        codigo: str,
        eps: str,
        contenido_html: str,
        numero_factura: Optional[str] = None,
        numero_radicado: Optional[str] = None,
    ) -> str:
        """R59 P3: wrapper minimal para diagnóstico de auditoría previa.

        A diferencia de _generar_dictamen_html (orientado a defensa con
        tabla de códigos, bloque verde de servicio, soportes obligatorios,
        etc.), este wrapper solo añade:
          - Header neutral (azul) identificando que es DIAGNÓSTICO
          - Metadatos: EPS, código, factura/radicado
          - El contenido del LLM tal cual (ya viene estructurado)
          - Disclaimer: este NO es la respuesta oficial a la EPS
        """
        meta_factura = f"<span><b>Factura:</b> {numero_factura}</span>" if numero_factura else ""
        meta_radicado = (
            f"<span><b>Radicado:</b> {numero_radicado}</span>" if numero_radicado else ""
        )
        meta_sep = " · " if numero_factura and numero_radicado else ""
        meta_html = (
            f"<div style='font-size:11px;color:#64748b;margin-top:6px;'>"
            f"{meta_factura}{meta_sep}{meta_radicado}"
            f"</div>"
            if (meta_factura or meta_radicado)
            else ""
        )
        return f"""
<div style="background:#fff;border:1px solid #cbd5e1;border-radius:8px;overflow:hidden;font-family:system-ui,-apple-system,sans-serif;">
  <div style="background:linear-gradient(135deg,#1e40af 0%,#1e3a8a 100%);color:#fff;padding:14px 20px;">
    <div style="font-size:11px;letter-spacing:1.5px;opacity:.85;text-transform:uppercase;font-weight:600;">📊 Auditoría previa · Diagnóstico neutral</div>
    <div style="font-size:16px;font-weight:700;margin-top:4px;">Análisis interno de la glosa {codigo or ""} — {eps or ""}</div>
    {meta_html}
  </div>
  <div style="padding:18px 22px;font-size:13px;line-height:1.55;color:#0f172a;">
    {contenido_html}
  </div>
  <div style="background:#fef3c7;border-top:1px solid #f59e0b;padding:10px 22px;font-size:11px;color:#78350f;">
    ⚠️ <b>Importante:</b> este documento es un INFORME INTERNO de auditoría
    para apoyar la decisión del gestor. No constituye respuesta oficial a
    la EPS. Una vez decidida la acción (defender / aceptar / pedir
    información), se debe generar el dictamen formal correspondiente.
  </div>
</div>
"""

    # Qué documento acredita cada tipo de soporte del expediente, con la
    # norma que lo respalda. Solo tipos que el indexador reconoce de verdad.
    _MARCO_LEGAL_SOPORTE = {
        "factura_electronica": (
            "Factura electrónica de venta",
            "Res. 948/2026 (FEV); Res. 2275/2023 si el servicio es anterior al 14-05-2026",
        ),
        "historia_clinica": ("Historia clínica", "Res. 1995/1999"),
        "epicrisis": ("Epicrisis", "Res. 1995/1999"),
        "hoja_atencion_urgencias": ("Hoja de atención de urgencias", "Res. 1995/1999"),
        "hoja_administracion_medicamentos": (
            "Hoja de administración de medicamentos",
            "Res. 1995/1999",
        ),
        # RIPS, CUV y XML: la norma cambió el 14-05-2026 (Res. 948/2026 derogó
        # la Res. 2275/2023). Se nombran las dos con la regla de la fecha para
        # que el dictamen no cite una derogada sobre un servicio de este año.
        "rips": ("RIPS radicados", "Res. 948/2026 (Res. 2275/2023 antes del 14-05-2026)"),
        "cuv": (
            "CUV — constancia de validación del Ministerio",
            "Res. 948/2026 (Res. 2275/2023 antes del 14-05-2026)",
        ),
        "comprobante_recibido_cobro": ("Comprobante de recibido de cobro", "Res. 2284/2023"),
        "furips": ("FURIPS", "Circular 022/2023"),
        # 27-08-2026 — ESTOS CUATRO CITABAN UNA NORMA DEROGADA.
        # Decían «Res. 3047/2008 Anexo 5», y esa resolución está derogada
        # desde el 1 de abril de 2026 por el artículo 20 de la Res. 2335 de
        # 2023 (modificado por el art. 2 de la Res. 1886 de 2024). Salía
        # impreso en la tabla de soportes de cada dictamen: cuatro filas
        # regalándole a la entidad la forma de tumbar el escrito.
        # El listado de soportes que rige hoy es el Anexo Técnico 1 de la
        # Res. 2284 de 2023, sustituido por el Anexo 1 de la Res. 1885 de
        # 2024. Se nombran los dos con la regla de la fecha, igual que se
        # hizo con los RIPS, para que el dictamen sea correcto cualquiera
        # que sea la fecha de la atención.
        # 29-09-2026 (GL-4680) — Y SE DICE QUIÉN LA DEROGÓ. Sin la Res. 2335,
        # la red de la norma derogada (`_completar_norma_derogada`) tomaba la
        # primera fila por una cita sin fecha: le pegaba su aclaración en la
        # fila 10 —y no en la 11 ni en la 12— y avisaba en «Revisado» de un
        # arreglo que el escrito no necesitaba. Hoy la red ya no entra a la
        # tabla; y el revisor de citas, que da la 3047 por explicada cuando el
        # dictamen nombra a la 2335, tampoco la marca, porque la tabla lo dice
        # sola (igual que las filas de la 2275 nombran a la 948).
        "resultados_msps": (
            "Resultados de apoyo diagnóstico",
            "Res. 2284/2023 Anexo 1 (sust. Res. 1885/2024); Res. 3047/2008 Anexo 5 "
            "si el servicio es anterior al 01-04-2026, cuando la derogó la Res. 2335/2023",
        ),
        "otros_procedimientos": (
            "Soporte de procedimientos",
            "Res. 2284/2023 Anexo 1 (sust. Res. 1885/2024); Res. 3047/2008 Anexo 5 "
            "si el servicio es anterior al 01-04-2026, cuando la derogó la Res. 2335/2023",
        ),
        "pde": (
            "Soporte de estancia",
            "Res. 2284/2023 Anexo 1 (sust. Res. 1885/2024); Res. 3047/2008 Anexo 5 "
            "si el servicio es anterior al 01-04-2026, cuando la derogó la Res. 2335/2023",
        ),
        "pdx": (
            "Soporte de diagnóstico",
            "Res. 2284/2023 Anexo 1 (sust. Res. 1885/2024); Res. 3047/2008 Anexo 5 "
            "si el servicio es anterior al 01-04-2026, cuando la derogó la Res. 2335/2023",
        ),
        "xml_cufe": (
            "XML CUFE de la factura",
            "Res. 948/2026 (Res. 2275/2023 antes del 14-05-2026)",
        ),
    }

    def _falta_el_soporte_de_la_causal(
        self, numero_factura: Optional[str], codigo_glosa: str
    ) -> list[str]:
        """Los soportes que esa causal necesita y que NO están en el expediente.

        26-08-2026. El aviso de soportes era genérico —«no se encontró el
        expediente»— y por eso se ignoraba: no decía qué faltaba ni por qué
        importaba en ESE caso. Nueve de cada diez dictámenes del lote del 25
        salieron así.

        Ahora se compara lo que pide la causal (catalogo_glosas) contra lo que
        el indexador encontró de verdad, y se nombra lo que falta. Un dictamen
        de SO0101 sin epicrisis no es un dictamen: la glosa dice justamente que
        la epicrisis no soporta la estancia.
        """
        if not numero_factura or not codigo_glosa:
            return []
        try:
            from app.services.catalogo_glosas import soportes_que_pide

            pedidos = soportes_que_pide(codigo_glosa)
            if not pedidos:
                return []
            from app.services.soportes_autodiscovery_service import get_indexer

            _idx = get_indexer()
            _encontrados = _idx.lookup(numero_factura) or []
            # 27-08-2026 — no se acusa de faltar un soporte mientras el índice
            # se está armando. Un índice a medio construir no ha visto nada
            # todavía, y con eso este aviso bloqueaba la radicación de facturas
            # que sí tienen su expediente completo. «Todavía no sé» no es
            # «no está».
            if not _encontrados:
                try:
                    if _idx.stats().get("construyendo"):
                        return []
                except Exception:  # noqa: BLE001 — sin estado, se sigue como antes
                    pass
            hallados = {str((s or {}).get("tipo") or "").strip().lower() for s in _encontrados}
            # Basta con UNO de los soportes que sirven para la causal: la
            # epicrisis y la hoja de urgencias prueban lo mismo según el caso.
            if hallados & set(pedidos):
                return []
            nombres = {
                "historia_clinica": "la historia clínica",
                "epicrisis": "la epicrisis",
                "hoja_atencion_urgencias": "la hoja de atención de urgencias",
                "hoja_administracion_medicamentos": "la hoja de administración de medicamentos",
                "factura_electronica": "la factura electrónica",
                "rips": "los RIPS",
                "cuv": "el CUV",
            }
            return [nombres.get(p, p) for p in pedidos]
        except Exception as e:  # noqa: BLE001 — sin índice no se acusa
            logger.debug(f"[SOPORTE-DE-LA-CAUSAL] no se pudo revisar: {e}")
            return []

    @staticmethod
    def _documentos_adjuntos(contexto_pdf: Optional[str]) -> list[str]:
        """Nombres de los PDF que el gestor adjuntó en ESTA respuesta.

        31-08-2026 (PRUEBA 2 DE ESTRÉS, segunda corrida). El auditor adjuntó
        dos PDF, la confianza subió «por tener soportes»… y el dictamen no
        relacionó ninguno. La relación de soportes solo sabía leer el índice
        del servidor de radicación, por número de factura: lo que se acaba de
        adjuntar no lo miraba nadie.

        El router deja el nombre de cada archivo dentro del contexto, en la
        marca «═══ DOCUMENTO: x.pdf ═══». De ahí salen, que es lo único que se
        puede afirmar sin inventar: estos archivos SÍ llegaron con la
        respuesta.
        """
        if not contexto_pdf:
            return []
        vistos: list[str] = []
        for m in re.finditer(r"═+\s*DOCUMENTO:\s*(.+?)\s*═+", contexto_pdf):
            nombre = m.group(1).strip()
            if nombre and nombre not in vistos:
                vistos.append(nombre)
        return vistos[:10]

    def _soportes_reales(self, numero_factura: Optional[str]) -> tuple[list[str], int, str]:
        """La relación de soportes de la factura, leída del expediente real.

        19-08-2026. Devuelve `(filas_html, cuantos, aviso_si_no_hay)`.

        La tabla «RELACIÓN DE SOPORTES APORTADOS» era una plantilla fija que
        salía por el solo hecho de haber escrito un número de factura. En una
        glosa SO (falta de soporte) esa lista ES el argumento que se radica: si
        la EPS verifica y los documentos no están, la glosa se ratifica.

        Acá se leen del indexador del servidor de radicación. Si la factura no
        está indexada se devuelve un AVISO —no una lista— porque el dictamen no
        puede afirmar que se aportó algo que nadie miró.
        """
        vacio_sin_factura = ([], 0, "")
        if not numero_factura:
            return vacio_sin_factura
        # 27-08-2026 — «NO HAY» Y «TODAVÍA NO SÉ» NO SON LO MISMO.
        # El índice devuelve una lista vacía en dos casos que no se parecen en
        # nada: que la factura de verdad no tenga soportes en el servidor, o
        # que el índice se esté reconstruyendo y aún no haya llegado a ella.
        # Con las dos cosas iguales, un dictamen sacado en mitad de una
        # reindexación afirmaba «no se encontró el expediente» de una factura
        # que sí lo tiene, y encima bloqueaba la radicación.
        # Lo vio el auditor: el índice terminó, volvió a empezar (el motor se
        # había reiniciado por el despliegue) y en esa ventana salió así.
        # Es el mismo defecto del contador de días que valía cero por defecto.
        indice_a_medio_construir = False
        try:
            from app.services.soportes_autodiscovery_service import get_indexer

            _idx = get_indexer()
            soportes = _idx.lookup(numero_factura) or []
            if not soportes:
                try:
                    indice_a_medio_construir = bool(_idx.stats().get("construyendo"))
                except Exception:  # noqa: BLE001 — sin estado se trata como «no hay»
                    indice_a_medio_construir = False
        except Exception as e:  # noqa: BLE001 - sin índice se avisa, no se inventa
            logger.warning(f"[SOPORTES-DICTAMEN] no se pudo consultar el índice: {e}")
            soportes = []

        if not soportes and indice_a_medio_construir:
            logger.info(
                f"[SOPORTES-DICTAMEN] factura {numero_factura}: el índice se está "
                "reconstruyendo; no se afirma que no haya expediente."
            )
            return (
                [],
                0,
                '<div style="background:#eff6ff;border:2px solid #1565C0;border-radius:8px;'
                'padding:12px;margin-top:10px;">'
                '<div style="font-weight:bold;color:#0B3D91;margin-bottom:6px;">'
                "⏳ RELACIÓN DE SOPORTES — EL ÍNDICE SE ESTÁ RECONSTRUYENDO</div>"
                '<div style="color:#14304f;font-size:11px;line-height:1.6;">'
                "El buscador de soportes del servidor está a medio armar en este "
                f"momento, así que <b>todavía no se sabe</b> qué hay para la factura "
                f"{numero_factura}. Esto <b>no</b> quiere decir que no tenga "
                "expediente. Espere a que la pantalla de <b>Soportes</b> diga que "
                "terminó y vuelva a analizar la glosa; ahí sí se puede relacionar lo "
                "aportado.</div></div>",
            )

        if not soportes:
            return (
                [],
                0,
                '<div style="background:#fffbeb;border:2px solid #d97706;border-radius:8px;'
                'padding:12px;margin-top:10px;">'
                '<div style="font-weight:bold;color:#92400e;margin-bottom:6px;">'
                "⚠ RELACIÓN DE SOPORTES — POR VERIFICAR</div>"
                '<div style="color:#7c2d12;font-size:11px;line-height:1.6;">'
                f"No se encontró el expediente de la factura {numero_factura} en el "
                "servidor de radicación, así que este dictamen <b>no relaciona "
                "soportes</b>. Antes de radicarlo, anexe la relación real de lo "
                "aportado. No se afirma haber remitido documentos que no se "
                "verificaron.</div></div>",
            )

        filas = []
        vistos: set[str] = set()
        for sop in soportes:
            tipo = sop.get("tipo") or "otro"
            nombre_archivo = sop.get("nombre_archivo") or ""
            # 27-08-2026: el respaldo decia «Res. 3047/2008 Anexo 5», derogada
            # desde el 01-04-2026. Cualquier soporte que no estuviera en la
            # tabla salia impreso con la norma muerta. Ahora cae en la vigente.
            documento, norma = self._MARCO_LEGAL_SOPORTE.get(
                tipo,
                (
                    nombre_archivo or "Soporte anexo",
                    "Res. 2284/2023 Anexo 1 (sust. Res. 1885/2024)",
                ),
            )
            if documento in vistos:
                continue
            vistos.add(documento)
            n = len(filas) + 1
            celda = 'style="padding:6px 10px;border-bottom:1px solid #e2e8f0;"'
            filas.append(
                f"<tr><td {celda}>{n}</td>"
                f"<td {celda}>{documento}"
                f'<div style="color:#64748b;font-size:10px">{nombre_archivo}</div></td>'
                f"<td {celda}>{norma}</td></tr>"
            )
        return filas, len(soportes), ""

    def _generar_dictamen_html(
        self,
        codigo: str,
        valor: str,
        cod_res: str,
        desc_res: str,
        argumento: str,
        eps: str,
        tipo: str,
        numero_factura: Optional[str] = None,
        numero_radicado: Optional[str] = None,
        normas_clave: Optional[str] = None,
        servicio: Optional[str] = None,
        contrato: Optional[str] = None,
        tarifa: Optional[str] = None,
        adjuntos: Optional[list[str]] = None,
    ) -> str:
        # Incidente 04-08-2026 (segunda parte): con la IA caída el motor
        # armaba la carátula completa —tabla, sello, cierre— con la
        # ARGUMENTACIÓN JURÍDICA VACÍA, y eso se guardaba y se mostraba
        # como validado. Una carátula sin argumento no es un dictamen.
        if len(_solo_texto_argumento(argumento)) < MIN_CHARS_ARGUMENTO:
            raise DictamenSinArgumentoError(
                "La IA no devolvió argumentación jurídica (el cuerpo quedó vacío o "
                "demasiado corto). El análisis NO se guardó: vuelva a intentarlo y, si "
                "persiste, avise a administración."
            )

        # El dictamen se radica en MAYÚSCULAS. Se decide acá —un solo
        # punto, después de la guarda y antes de armar nada— para que valga
        # por igual venga de donde venga: dictamen normal, plantilla fija o
        # refinado. Antes dependía de que el modelo obedeciera y salía
        # mezclado (05-08-2026, pedido de Yesid).
        # 15-09-2026 — LAS FRASES QUE SE QUEDAN A MEDIAS. Seis dictámenes de
        # las tres tandas de la mesa salieron con una preposición sola contra la
        # coma («...DIFERENCIA TARIFARIA SOBRE, INTERPUESTA POR...») o con el
        # renglón del servicio terminando en guion. Se limpia acá, mientras los
        # campos todavía son texto: el limpiador no toca renglones con etiquetas.
        argumento = limpiar_frases_a_medias(argumento)
        argumento = _quitar_frase_mutilada(argumento)
        servicio = limpiar_frases_a_medias(servicio) if servicio else servicio
        argumento = a_mayusculas_html(argumento)
        # 26-08-2026: los avisos que el motor le agrega al dictamen viajan como
        # texto plano para que las mallas puedan seguir leyéndolos. Acá, en el
        # último paso, se envuelven para que SE VEAN — y sobre todo para que se
        # vean al imprimir. El dictamen se radica en papel o PDF, y un aviso de
        # «no radicar» que sale como un renglón más de texto no lo detiene nadie.
        argumento = _resaltar_avisos(argumento)
        servicio = a_mayusculas_html(servicio) if servicio else servicio
        contrato = a_mayusculas_html(contrato) if contrato else contrato
        tarifa = a_mayusculas_html(tarifa) if tarifa else tarifa
        normas_clave = a_mayusculas_html(normas_clave) if normas_clave else normas_clave
        # Solo lo que de verdad es una norma llega al FUNDAMENTO NORMATIVO.
        normas_clave = _solo_normas_citables(normas_clave, argumento)

        # ── El valor objetado dice la verdad, no «$ 0.00» ──────────────────
        #
        # 24-08-2026, auditoría independiente: en 5 de 9 dictámenes la celda
        # VALOR OBJETADO decía «$ 0.00» —porque el texto pegado no traía
        # cifra— y aun así el dictamen afirmaba «GLOSA NO ACEPTADA · SUBSANADA
        # EN SU TOTALIDAD» con el mismo tono de seguridad que un caso con
        # cifra clara. Un documento que se radica ante la EPS diciendo que se
        # objetan cero pesos es un documento que se cae solo.
        #
        # No se inventa una cifra: se escribe lo único cierto —que el valor
        # está en el expediente— que es la misma frase que el motor ya usa
        # cuando la IA intenta alucinar un monto.
        _valor_txt = str(valor or "").strip()
        _sin_cifra = _valor_txt in ("", "$ 0.00", "$0.00", "$ 0", "$0", "0")
        if _sin_cifra:
            valor = "VALOR EN EL EXPEDIENTE"
            logger.warning(
                "[VALOR-OBJETADO-VACIO] el dictamen se generó sin cifra objetada; "
                "la celda dice «VALOR EN EL EXPEDIENTE» en vez de «$ 0.00»"
            )
        colores = {
            "TA_TARIFA": "#1e40af",
            "SO_SOPORTES": "#7c3aed",
            "AU_AUTORIZACION": "#059669",
            "CO_COBERTURA": "#dc2626",
            "CL_PERTINENCIA": "#d97706",
            "PE_PERTINENCIA": "#d97706",
            "FA_FACTURACION": "#0891b2",
            "DE_DEVOLUCION": "#b45309",
            "IN_INSUMOS": "#e11d48",
            "ME_MEDICAMENTOS": "#4f46e5",
            "EXT_EXTEMPORANEA": "#991b1b",
            "RATIFICADA": "#7c3aed",
            "EXTEMPORANEA": "#991b1b",
        }
        color = colores.get(tipo, "#1e3a8a")

        fila_trazabilidad = ""
        if numero_factura or numero_radicado:
            fila_trazabilidad = f"""
            <tr>
                <td colspan="3" style="padding:6px 10px;font-size:10px;color:#64748b;border-top:1px dashed #e2e8f0;">
                    {"N° Factura: <b>" + numero_factura + "</b>" if numero_factura else ""}
                    {"&nbsp;&nbsp;|&nbsp;&nbsp;" if numero_factura and numero_radicado else ""}
                    {"N° Radicado: <b>" + numero_radicado + "</b>" if numero_radicado else ""}
                </td>
            </tr>"""

        bloque_servicio = ""
        if servicio or contrato or tarifa:
            servicio_html = f"<div><b>Servicio objetado:</b> {servicio}</div>" if servicio else ""
            contrato_html = f"<div><b>Contrato:</b> {contrato}</div>" if contrato else ""
            # 25-08-2026 (2.ª auditoría, HUS0000538289): el mismo recuadro decía
            # «Contrato: SIN CONTRATO PACTADO» y debajo «Tarifa PACTADA: SOAT
            # PLENO». Si no hay contrato no hay nada pactado — la contradicción
            # está en la etiqueta, no en el dato: el SOAT pleno es justamente lo
            # que se aplica A FALTA de pacto. Se cambia la palabra.
            # 31-08-2026: la etiqueta también miente cuando el contrato
            # existió pero su vigencia terminó — «Tarifa pactada: TARIFA
            # NO DETERMINADA» es una contradicción en la misma línea.
            _c_up = str(contrato or "").upper()
            _t_up = str(tarifa or "").upper()
            _sin_pacto = (
                "SIN CONTRATO" in _c_up
                or "VIGENCIA TERMINADA" in _c_up
                or "NO DETERMINADA" in _t_up
            )
            _etiqueta_tarifa = "Tarifa aplicada" if _sin_pacto else "Tarifa pactada"
            tarifa_html = f"<div><b>{_etiqueta_tarifa}:</b> {tarifa}</div>" if tarifa else ""
            bloque_servicio = f"""
            <div style="background:#f0fdf4;border:2px solid #16a34a;border-radius:8px;padding:12px;margin-top:10px;">
                {servicio_html}{contrato_html}{tarifa_html}
            </div>"""

        bloque_normas = ""
        if normas_clave:
            normas_html = normas_clave.replace("|", "<br>")
            # 15-09-2026 (mesa de pruebas, tanda 3). El título decía «3 normas»
            # fuera lo que fuera que hubiera debajo. En la glosa #2827 salieron
            # DOS y el letrero seguía anunciando tres: la entidad cuenta y ve
            # que falta una. El número se cuenta sobre lo que de verdad quedó
            # —el filtro de normas citables puede haber sacado alguna— y se
            # escribe en singular cuando es una sola.
            _n_normas = len([x for x in normas_clave.split("|") if x.strip()])
            _rotulo_normas = (
                "1 norma relevante para este caso"
                if _n_normas == 1
                else f"{_n_normas} normas más relevantes para este caso"
            )
            bloque_normas = f"""
            <div style="background:#dbeafe;border:2px solid #3b82f6;border-radius:8px;padding:12px;margin-top:10px;">
                <div style="font-weight:bold;color:#1e40af;margin-bottom:8px;">FUNDAMENTO NORMATIVO — {_rotulo_normas}:</div>
                <div style="color:#1e3a8a;line-height:1.8;">{normas_html}</div>
            </div>"""

        # Relación de soportes aportados — SOLO los que están de verdad.
        #
        # 19-08-2026. Esta tabla era una plantilla fija: listaba «Historia
        # clínica institucional», «RIPS radicados» y la factura por el solo
        # hecho de que el auditor hubiera escrito un número de factura. Nadie
        # miraba si esos documentos existían.
        #
        # En una glosa SO (falta de soporte) esa lista ES el argumento: va
        # firmada, bajo el título «RELACIÓN DE SOPORTES APORTADOS» y con su
        # marco legal al lado. Si la EPS verifica y no están, la glosa se
        # ratifica y el hospital pierde credibilidad.
        #
        # Ahora se leen del expediente real (el indexador del servidor de
        # radicación). Si la factura no está indexada NO se afirma nada: se
        # dice que la relación está por verificar. Sin evidencia, no se afirma.
        bloque_adjuntos = ""
        filas_adj, soportes_reales, aviso_adj = self._soportes_reales(numero_factura)
        # 31-08-2026 (prueba 2, 3.ª corrida) — LO ADJUNTADO SE RELACIONA SIEMPRE.
        # El primer intento metió esta relación DENTRO del «si el índice no
        # encontró nada». En esta corrida el índice sí respondió, se fue por la
        # otra rama y los dos PDF que el gestor acababa de subir volvieron a no
        # aparecer. Son dos hechos distintos: lo que obra en el expediente
        # institucional (lo dice el índice) y lo que va anexo a ESTE escrito (lo
        # sabe el motor porque acaba de recibirlo). El segundo no depende del
        # primero, así que se relaciona aparte y pase lo que pase.
        _bloque_anexos = ""
        if adjuntos:
            _filas_anx = "".join(
                f'<tr><td style="padding:6px 10px;border-bottom:1px solid #e2e8f0;'
                f'width:40px;">{i}</td>'
                f'<td style="padding:6px 10px;border-bottom:1px solid #e2e8f0;">'
                f"{nombre}</td></tr>"
                for i, nombre in enumerate(adjuntos, 1)
            )
            _bloque_anexos = (
                '<div style="background:#f0fdf4;border:2px solid #16a34a;'
                'border-radius:8px;padding:12px;margin-top:10px;">'
                '<div style="font-weight:bold;color:#15803d;margin-bottom:8px;">'
                "📎 DOCUMENTOS ANEXOS A ESTA RESPUESTA</div>"
                '<table style="width:100%;font-size:11px;border-collapse:collapse;">'
                "<tbody>" + _filas_anx + "</tbody></table>"
                '<div style="color:#14532d;font-size:10px;margin-top:8px;">'
                "Relación de lo que se anexa con este escrito. La verificación "
                "contra el expediente institucional de la factura la hace el "
                "índice del servidor de radicación, aparte."
                "</div></div>"
            )
        if not soportes_reales:
            # 31-08-2026 — LO ADJUNTADO TAMBIÉN ES UN SOPORTE APORTADO.
            # Hasta hoy, sin expediente indexado el dictamen no relacionaba
            # nada, ni siquiera los PDF que el gestor acababa de subir. Salían
            # dos archivos adjuntos, la confianza subía «por tener soportes» y
            # el escrito que se radica no los nombraba.
            #
            # Se relacionan aparte y con su propio título: NO se dice que
            # obren en el expediente institucional —eso es lo que verifica el
            # índice y aquí no se verificó—, se dice lo único cierto: que van
            # anexos a esta respuesta. Sin folios: el motor conoce el nombre
            # del archivo, no su foliación.
            if adjuntos:
                # 02-09-2026 — PRUEBA 3, UX. Con dos PDF recién leídos, debajo
                # salía «⏳ EL ÍNDICE SE ESTÁ RECONSTRUYENDO» y el auditor entendió
                # que el motor no había leído nada — cuando el triage y el dolor
                # torácico venían justamente de ese PDF. Son dos cosas distintas:
                # lo adjunto ya se leyó; lo que el índice del servidor no puede
                # confirmar todavía es el EXPEDIENTE institucional de la factura.
                # Se dice con todas las letras, antes del aviso.
                _aclaracion = ""
                if aviso_adj:
                    _aclaracion = (
                        '<div style="color:#14304f;font-size:11px;margin-top:6px;">'
                        f"Los {len(adjuntos)} archivo(s) anexos <b>sí se leyeron</b> para "
                        "este dictamen. El aviso siguiente es sobre el <b>expediente "
                        "institucional</b> de la factura en el servidor de radicación, "
                        "no sobre lo que usted adjuntó.</div>"
                    )
                bloque_adjuntos = _bloque_anexos + _aclaracion + (aviso_adj or "")
            else:
                # Sin expediente que respalde y sin nada adjunto, no se firma
                # una relación de soportes.
                bloque_adjuntos = aviso_adj
        elif filas_adj:
            bloque_adjuntos = f"""
            <div style="background:#f0fdf4;border:2px solid #16a34a;border-radius:8px;padding:12px;margin-top:10px;">
                <div style="font-weight:bold;color:#15803d;margin-bottom:8px;">📎 RELACIÓN DE SOPORTES APORTADOS</div>
                <table style="width:100%;font-size:11px;border-collapse:collapse;">
                    <thead>
                        <tr style="background:#dcfce7;">
                            <th style="padding:6px 10px;text-align:left;border-bottom:2px solid #16a34a;width:40px;">#</th>
                            <th style="padding:6px 10px;text-align:left;border-bottom:2px solid #16a34a;">Documento</th>
                            <th style="padding:6px 10px;text-align:left;border-bottom:2px solid #16a34a;width:180px;">Marco legal</th>
                        </tr>
                    </thead>
                    <tbody>
                        {"".join(filas_adj)}
                    </tbody>
                </table>
            </div>"""
            bloque_adjuntos += _bloque_anexos

        # Bloque metadatos JSON REMOVIDO — antes se incluía para parsers
        # automatizados pero aparecía como texto crudo en el PDF consolidado
        # y confundía a los lectores. Si en el futuro se necesita exponer
        # metadata a la EPS, hacerlo vía response header (p.ej. X-HUS-Meta)
        # o un endpoint JSON dedicado, no inline en el HTML del dictamen.
        bloque_metadatos = ""

        # QR de trazabilidad y carátula institucional removidos del
        # dictamen en pantalla (ruido visual). La información institucional
        # sigue presente en el PDF imprimible.
        bloque_qr = ""
        bloque_caratula = ""

        # CORRECCIÓN: nota de pie en español
        return f"""
        <table border="1" style="width:100%;border-collapse:collapse;font-size:11px;margin-bottom:15px;background:white;">
            <tr style="background-color:{color};color:white;">
                <th style="padding:10px;text-align:center;">CÓDIGO GLOSA</th>
                <th style="padding:10px;text-align:center;">VALOR OBJETADO</th>
                <th style="padding:10px;text-align:center;">CÓDIGO RESPUESTA</th>
            </tr>
            <tr>
                <td style="padding:10px;text-align:center;font-weight:bold;">{codigo}</td>
                <td style="padding:10px;text-align:center;font-weight:bold;color:{color};">{valor}</td>
                <td style="padding:10px;text-align:center;"><b>{cod_res}</b><br><span style="font-size:10px">{desc_res}</span></td>
            </tr>
            {fila_trazabilidad}
        </table>

        <div style="background:#f8fafc;border-radius:12px;padding:20px;border-left:4px solid {color};margin-top:15px;">
            <div style="display:flex;gap:10px;margin-bottom:15px;">
                <span style="background:{color};color:white;padding:6px 12px;border-radius:20px;font-size:11px;font-weight:700;">{eps}</span>
                <span style="background:#fef3c7;color:#92400e;padding:6px 12px;border-radius:20px;font-size:11px;font-weight:600;">{tipo.replace("_", " ")}</span>
            </div>
            <h4 style="color:#0f172a;margin:0 0 10px 0;font-size:14px;">ARGUMENTACIÓN JURÍDICA</h4>
            <div style="font-size:12px;line-height:1.9;color:#334155;white-space:pre-wrap;">{argumento}</div>
        </div>

        {bloque_servicio}
        {bloque_normas}
        {bloque_adjuntos}
        {bloque_qr}
        {bloque_caratula}
        {bloque_metadatos}

        <div style="margin-top:15px;padding:12px;background:#fef2f2;border-radius:8px;font-size:10px;color:#991b1b;">
            <b>Nota:</b> Generado con asistencia de IA. Verificar antes de radicar ante la EPS.
        </div>"""

    async def validar_pre_radicacion(
        self,
        dictamen_html: str,
        eps: str,
        codigo_glosa: str,
        valor_objetado: float,
        numero_factura: str = "",
        dias_habiles: int = 0,
    ) -> dict:
        """Valida el dictamen antes de radicarlo ante la EPS.

        Hace checks locales rápidos + un check con IA. Devuelve:
        {
            "puede_radicar": bool,
            "score_calidad": 0-100,
            "hallazgos": [{"nivel": "error|warn|info", "mensaje": "..."}],
            "resumen": "..."
        }
        """
        import re as _re
        from html import unescape

        # Extraer texto del dictamen
        txt = _re.sub(r"<[^>]+>", " ", dictamen_html or "")
        txt = _re.sub(r"\s+", " ", unescape(txt)).strip()

        hallazgos: list[dict] = []

        # 1. Checks locales (rápidos, sin IA)
        if len(txt) < 200:
            hallazgos.append(
                {"nivel": "error", "mensaje": "El argumento es muy corto (menos de 200 caracteres)"}
            )

        # Placeholders típicos olvidados
        placeholders = [
            "{EPS}",
            "{NOMBRE}",
            "{VALOR}",
            "XXXX",
            "[INSERTAR",
            "[COMPLETAR",
            "TODO:",
            "N/A NO APLICA",
        ]
        for ph in placeholders:
            if ph in txt.upper():
                hallazgos.append(
                    {
                        "nivel": "error",
                        "mensaje": f"Dictamen contiene placeholder sin rellenar: {ph}",
                    }
                )

        # EPS mencionada
        if eps and eps.upper() not in txt.upper() and "ESE HUS" in txt.upper():
            # No critico pero vale warning
            hallazgos.append(
                {"nivel": "warn", "mensaje": f"El texto no menciona explícitamente a {eps}"}
            )

        # Número de factura
        if numero_factura and numero_factura not in txt:
            hallazgos.append(
                {
                    "nivel": "warn",
                    "mensaje": f"No se encuentra el número de factura ({numero_factura}) en el texto",
                }
            )

        # Normas esperadas para el tipo
        normas_esperadas = []
        prefijo = (codigo_glosa or "")[:2].upper()
        if prefijo in ("TA",):
            normas_esperadas = ["871", "1602", "100 de 1993"]
        elif prefijo in ("SO",):
            normas_esperadas = ["1995", "1438"]
        elif prefijo in ("AU",):
            normas_esperadas = ["168", "5269"]
        elif prefijo in ("CO",):
            normas_esperadas = ["5269", "Beneficios"]
        elif prefijo in ("CL", "PE"):
            normas_esperadas = ["17", "1751"]
        elif prefijo in ("FA",):
            normas_esperadas = ["030", "Circular"]

        normas_citadas = 0
        for n in normas_esperadas:
            if n in txt:
                normas_citadas += 1
        if normas_esperadas and normas_citadas == 0:
            hallazgos.append(
                {
                    "nivel": "warn",
                    "mensaje": f"No se cita ninguna norma típica para glosas {prefijo} ({', '.join(normas_esperadas)})",
                }
            )

        # Detección de normas derogadas / incorrectas
        derogadas = {
            "1601 DEL CÓDIGO CIVIL": "Art. 1601 — posiblemente confusión con Art. 1602 (ley para las partes)",
            "RESOLUCIÓN 5926": "Res. 5926 — verificar, parece inválida (¿5269?)",
        }
        for d, msg in derogadas.items():
            if d in txt.upper():
                hallazgos.append({"nivel": "error", "mensaje": f"Cita dudosa: {msg}"})

        # Días hábiles / extemporaneidad
        if dias_habiles > 20 and "EXTEMPOR" not in txt.upper():
            hallazgos.append(
                {
                    "nivel": "warn",
                    "mensaje": f"La glosa tiene {dias_habiles} días hábiles (extemporánea) pero no se argumenta como tal",
                }
            )

        # 2. Validación normativa contra catálogo
        from app.services.normativa import validar_citas

        val_citas = validar_citas(txt)
        for d in val_citas["derogadas"]:
            msg = f"Cita derogada/confusa: {d['cita']}. {d['razon']}"
            if d.get("reemplaza_por"):
                msg += f" → usar {d['reemplaza_por']}"
            hallazgos.append({"nivel": "error", "mensaje": msg})
        if val_citas["no_catalogadas"]:
            hallazgos.append(
                {
                    "nivel": "info",
                    "mensaje": f"Citas no verificadas (pueden ser válidas): {', '.join(val_citas['no_catalogadas'][:5])}",
                }
            )

        # 3. Check con IA (si hay proveedor)
        ia_check = None
        if self.groq or self.anthropic_key:
            system_check = (
                "Eres un revisor crítico de respuestas a glosas médicas en Colombia. "
                "Revisas si el argumento es sólido antes de que la IPS lo radique ante la EPS. "
                "Marcas inconsistencias, citas jurídicas inventadas, montos que no cuadran, "
                "redacciones ambiguas o conclusiones débiles. Sé breve y directo."
            )
            user_check = (
                f"EPS: {eps}\nCódigo glosa: {codigo_glosa}\n"
                f"Valor objetado: ${valor_objetado:,.0f}\nFactura: {numero_factura}\n"
                f"Días hábiles: {dias_habiles}\n\n"
                f"ARGUMENTO A RADICAR:\n{txt[:4000]}\n\n"
                "Responde SOLO con este formato (sin preámbulos):\n"
                "PUEDE_RADICAR: SI|NO\n"
                "CALIDAD: 0-100\n"
                "RESUMEN: <una línea>\n"
                "HALLAZGOS:\n"
                "- NIVEL: ERROR|WARN|INFO — <descripción>\n"
                "(Lista vacía si no hay)"
            )
            try:
                # Fix #9: check de salida breve (PUEDE_RADICAR/CALIDAD) →
                # gpt-oss con reasoning_effort 'low'.
                res_ia, _modelo = await self._llamar_ia(
                    system_check, user_check, eps=eps, codigo=codigo_glosa, llamada_corta=True
                )
                ia_check = self._parsear_validacion_ia(res_ia)
                for h in ia_check.get("hallazgos", []):
                    hallazgos.append(h)
            except Exception as e:
                logger.warning(f"Validador IA fallo: {e}")

        # Calcular score
        errores = sum(1 for h in hallazgos if h["nivel"] == "error")
        warnings_ = sum(1 for h in hallazgos if h["nivel"] == "warn")
        score_local = max(0, 100 - (errores * 25) - (warnings_ * 8))
        score = min(score_local, ia_check.get("calidad", 100)) if ia_check else score_local

        puede_radicar = errores == 0 and score >= 60

        resumen = (
            ia_check.get("resumen")
            if ia_check and ia_check.get("resumen")
            else (
                f"{errores} error(es), {warnings_} advertencia(s)"
                if hallazgos
                else "Sin observaciones"
            )
        )

        return {
            "puede_radicar": puede_radicar,
            "score_calidad": score,
            "hallazgos": hallazgos,
            "resumen": resumen,
            "errores": errores,
            "warnings": warnings_,
            "validacion_normativa": val_citas,
        }

    @staticmethod
    def _parsear_validacion_ia(texto: str) -> dict:
        """Parsea la respuesta estructurada de la IA del validador."""
        import re as _re

        out = {"hallazgos": []}
        m = _re.search(r"PUEDE_RADICAR:\s*(SI|NO)", texto, _re.IGNORECASE)
        if m:
            out["puede_radicar"] = m.group(1).upper() == "SI"
        m = _re.search(r"CALIDAD:\s*(\d+)", texto)
        if m:
            out["calidad"] = int(m.group(1))
        m = _re.search(r"RESUMEN:\s*(.+)", texto)
        if m:
            out["resumen"] = m.group(1).strip()[:200]
        # Extraer hallazgos línea por línea
        for linea in texto.split("\n"):
            m = _re.match(r"\s*-\s*NIVEL:\s*(ERROR|WARN|INFO)\s*[-—]\s*(.+)", linea, _re.IGNORECASE)
            if m:
                out["hallazgos"].append(
                    {
                        "nivel": m.group(1).lower(),
                        "mensaje": m.group(2).strip()[:300],
                    }
                )
        return out

    async def refinar_dictamen(
        self,
        dictamen_actual_html: str,
        mensaje_usuario: str,
        eps: str = "",
        codigo: str = "",
    ) -> str:
        """Refina el dictamen existente según instrucciones del auditor.

        Retorna el nuevo argumento (texto plano con <br/> para saltos),
        listo para reemplazar la sección <div>…ARGUMENTACIÓN JURÍDICA…</div>.
        """
        # Extraer solo el argumento jurídico del HTML para no marear a la IA
        import re as _re
        from html import unescape

        txt = _re.sub(r"<[^>]+>", " ", dictamen_actual_html or "")
        txt = _re.sub(r"\s+", " ", unescape(txt)).strip()

        # Abrir por el argumento: buscar el primer marker canonico.
        # Incluye markers de inicio de argumento para CUALQUIER tipo de dictamen:
        # tarifaria/soportes (ARGUMENTACION JURIDICA), ratificada, extemporanea,
        # injustificada, etc.
        markers_inicio = (
            "ARGUMENTACIÓN JURÍDICA",
            "ARGUMENTACION JURIDICA",
            "RESPUESTA A GLOSA",
            "ESE HUS NO ACEPTA LA RATIFICACIÓN",  # ratificadas (nuevo)
            "ESE HUS NO ACEPTA",  # tarifas/facturacion/IA normal
            "ESE HUS RESPETUOSAMENTE",  # ratificadas (legacy, antes del cambio)
            "ESE HUS RECHAZA",  # Salud Total
            "ESE HUS NO COMPARTE",  # variante ratificada
        )
        for marker in markers_inicio:
            if marker in txt:
                # Si el marker aparece cerca del inicio (primeros 500 chars), cortamos por alli.
                # Si aparece mas adentro, significa que ya estamos DENTRO del argumento y lo dejamos.
                pos = txt.find(marker)
                if pos < 500:
                    # Para "ARGUMENTACIÓN JURÍDICA" y "RESPUESTA A GLOSA" son labels,
                    # cortamos DESPUES del marker.
                    if marker in (
                        "ARGUMENTACIÓN JURÍDICA",
                        "ARGUMENTACION JURIDICA",
                        "RESPUESTA A GLOSA",
                    ):
                        txt = txt[pos + len(marker) :].strip()
                    else:
                        # Para "ESE HUS..." el marker ES el inicio del argumento, cortamos DESDE el marker.
                        txt = txt[pos:].strip()
                    break

        # Cerrar por el primer marker de seccion auxiliar (soportes, QR, carátula,
        # metadatos). Lista exhaustiva para que ningún apéndice se cuele al argumento.
        cierres = (
            "📎 RELACIÓN DE SOPORTES",
            "📎 DOCUMENTOS ANEXOS A ESTA RESPUESTA",
            "DOCUMENTOS ANEXOS A ESTA RESPUESTA",
            "RELACIÓN DE SOPORTES APORTADOS",
            "RELACION DE SOPORTES",
            # 08-10-2026: con tilde también. El recuadro «⚠ RELACIÓN DE
            # SOPORTES — POR VERIFICAR» (sin expediente) se colaba al argumento
            # refinado y quedaba guardado dentro del escrito.
            "RELACIÓN DE SOPORTES",
            "📲 TRAZABILIDAD",
            "TRAZABILIDAD DIGITAL",
            "CÓDIGO QR CON METADATOS",
            "CODIGO QR CON METADATOS",
            "INSTITUCIÓN PRESTADORA DE SERVICIOS",
            "INSTITUCION PRESTADORA DE SERVICIOS",
            "DOCUMENTO GENERADO ELECTRÓNICAMENTE",
            "DOCUMENTO GENERADO ELECTRONICAMENTE",
            "MARCO LEGAL: RESOLUCIÓN 2284",
            "PRESTADOR_NIT",  # JSON de metadatos embebido
            '"CODIGO_GLOSA"',
            "Nota: Generado con asistencia",
            "Nota: Generado con IA",
            "RESUMEN DE VALORES",
            "FUNDAMENTO NORMATIVO",  # por si quedó un header viejo
        )
        posiciones_cierre = [txt.find(c) for c in cierres if c in txt]
        posiciones_cierre = [p for p in posiciones_cierre if p > 0]
        if posiciones_cierre:
            primer_cierre = min(posiciones_cierre)
            txt = txt[:primer_cierre].strip()

        # Limpieza final: quitar trailing spaces, puntos repetidos, etc.
        txt = _re.sub(r"\s+\.", ".", txt)
        txt = _re.sub(r"\s+", " ", txt).strip()

        system = (
            "Eres un auditor médico senior de la ESE Hospital Universitario de Santander (HUS). "
            "Refinas argumentos técnico-jurídicos de respuesta a glosas.\n\n"
            "REGLAS CRÍTICAS (ESTRICTAS):\n"
            "1. TODA LA RESPUESTA DEBE IR EN MAYÚSCULAS. Es el estándar institucional de "
            "radicación ante EPS. No importa si el auditor pide minúsculas — MANTÉN MAYÚSCULAS. "
            "Solo respeta la instrucción del auditor en tono, longitud, citas y contenido.\n"
            "2. Las citas normativas colombianas (Ley 100/1993, Ley 1438/2011, Art. 871 "
            "C.Comercio, etc.) se conservan en su forma canónica salvo que el auditor las quite.\n"
            "3. Responde SOLO con el texto refinado del ARGUMENTO JURÍDICO — sin preámbulos, "
            "sin comillas, sin etiquetas XML, sin explicaciones de qué cambiaste, SIN incluir "
            "secciones auxiliares como 'RELACIÓN DE SOPORTES', 'TRAZABILIDAD DIGITAL', datos "
            "de la institución prestadora, fecha de emisión, ni JSON de metadatos (PRESTADOR_NIT, "
            "CODIGO_GLOSA, etc.). Esas secciones se agregan aparte por el sistema.\n"
            "4. NO inventes CUPS, folios, fechas, números de contrato ni nombres de médicos: "
            "mantén solo los datos que ya aparecen en el argumento original."
        )
        user = (
            f"EPS: {eps}\nCÓDIGO: {codigo}\n\n"
            f"ARGUMENTO ACTUAL:\n{txt}\n\n"
            f"INSTRUCCIÓN DEL AUDITOR:\n{mensaje_usuario.strip()}\n\n"
            "Devuelve SOLO el argumento refinado. No incluyas títulos como 'Respuesta:', "
            "'Argumento:', 'Relación de soportes', 'Trazabilidad', ni ningún JSON."
        )
        if not self.groq and not self.anthropic_key:
            return txt  # sin IA disponible → devolver original

        # Usa _llamar_ia para respetar PRIMARY_AI (Groq o Anthropic).
        # Fix #9: refinamiento por instrucción del auditor = tarea corta →
        # gpt-oss con reasoning_effort 'low'.
        #
        # Ronda 17 (26-jun-2026): detectar complejidad sobre (argumento
        # actual + instrucción del auditor). Si hay palabras-clave
        # críticas (Cart-T, Norwood, tutela, recobro, etc.), forzar
        # Anthropic. Antes el refinamiento siempre iba a Llama 4 Scout
        # incluso si el dictamen original era de un caso complejo —
        # inconsistente porque el dictamen radicado era Claude pero la
        # modificación pedida por chat era Llama.
        from app.services.routing_complejidad import detectar_complejidad_critica as _det

        _complej_refinar = _det(
            valor=None,
            num_pdfs=0,
            num_codigos=0,
            texto_glosa=mensaje_usuario or "",
            contexto_pdf=txt or "",
        )
        _modelo_override_refinar = None
        if _complej_refinar.es_complejo and self.anthropic_key:
            _modelo_override_refinar = self.anthropic_model or "claude-sonnet-5"
            logger.warning(
                f"[REFINAR-DICTAMEN] FORZANDO ANTHROPIC "
                f"({', '.join(_complej_refinar.motivos)}) — "
                f"modelo={_modelo_override_refinar}"
            )

        content, _modelo = await self._llamar_ia(
            system,
            user,
            eps=eps,
            codigo=codigo,
            modelo_override=_modelo_override_refinar,
            llamada_corta=True,
        )
        out = content.strip()
        # Eliminar cierres XML si la IA los metió por hábito
        out = _re.sub(r"</?(argumento|answer|response)>", "", out, flags=_re.IGNORECASE).strip()

        # POST-LIMPIEZA: por si la IA de todas formas metió las secciones auxiliares,
        # las podamos aquí antes de devolver.
        for cierre in cierres:
            if cierre in out:
                pos = out.find(cierre)
                if pos > 100:  # no cortar si aparece muy al principio (falso positivo)
                    out = out[:pos].strip()

        # ESTÁNDAR INSTITUCIONAL: las respuestas a glosas SIEMPRE van en
        # MAYÚSCULAS (radicación ante EPS). Si la IA devolvió lowercase o
        # Title Case, forzamos upper. Preserva letras acentuadas y ñ.
        out = out.upper()
        return _expandir_abreviaturas_tipo(out)

    def _modelos_groq(self) -> list[str]:
        """Cadena de modelos Groq a intentar EN ORDEN antes de saltar a
        Anthropic (decision 16-jun-2026 ronda 8, ver app/core/config.py):

          1. groq_model            (default: meta-llama/llama-4-scout-17b-16e-instruct)
          2. groq_model_fallback_1 (default: openai/gpt-oss-120b)
          3. groq_model_fallback_2 (default: qwen/qwen3-32b)
          4. groq_model_fallback_3 (default: llama-3.3-70b-versatile)

        Dedupe preservando orden: si un override por env (p.ej.
        GROQ_MODEL=llama-3.3-70b-versatile) coincide con un fallback, ese
        modelo no se intenta dos veces.
        """
        vistos: set[str] = set()
        candidatos = (
            self.groq_model,
            self.groq_model_fallback_1,
            self.groq_model_fallback_2,
            getattr(self, "groq_model_fallback_3", None),
        )
        return [m for m in candidatos if m and not (m in vistos or vistos.add(m))]

    async def _llamar_gemini_con_retry(
        self, system: str, user: str, max_intentos: int = 3, llamada_corta: bool = False
    ) -> tuple[str, str]:
        """Llama a Gemini para REDACTAR un dictamen. Devuelve (texto, modelo).

        10-09-2026 — Gemini vuelve al dictamen. Salió en junio de 2026 y las
        dos razones de entonces cambiaron: los tokens de Claude ahora los paga
        el hospital, y el modelo es de otra generación. El tier gratis de
        Gemini da 250.000 tokens por minuto contra los 8.000 del gratis de
        Groq; los prompts de este motor pesan unos 21.000, así que en Groq
        gratis una sola glosa no cabe en el minuto.

        Mismo contrato que los otros dos proveedores —(system, user) entra,
        (texto, modelo) sale— y si falla LEVANTA, para que la cadena de
        `_llamar_ia` pruebe el siguiente. No se traga errores: un dictamen
        vacío servido en silencio es peor que un fallo visible.

        `llamada_corta` marca las llamadas auxiliares (auto-crítica,
        refinamiento). Se le baja el techo de salida, igual que hace Groq con
        su reasoning_effort: no tiene sentido pagar 3.000 tokens de salida
        para una respuesta de dos renglones.
        """
        cliente = getattr(self, "gemini_dictamen", None) or getattr(self, "gemini", None)
        if not cliente:
            raise RuntimeError("GEMINI_API_KEY no configurada")

        modelo = self.gemini_model_dictamen or self.gemini_model
        max_tokens = 1200 if llamada_corta else 3000
        ultimo: Exception = RuntimeError("Gemini no respondió")

        for intento in range(max_intentos):
            try:
                texto, modelo_usado = await cliente.completar(
                    system=system,
                    user=user,
                    modelo=modelo,
                    temperature=0.10,
                    max_tokens=max_tokens,
                )
                if not (texto or "").strip():
                    # Respuesta vacía: para el motor es un fallo, no un
                    # dictamen. Si se devolviera, el auditor vería una hoja
                    # en blanco con sello de validado.
                    raise RuntimeError("Gemini devolvió una respuesta vacía")
                return texto, f"gemini/{modelo_usado or modelo}"
            except Exception as e:  # noqa: BLE001 — se reintenta y se relanza
                ultimo = e
                # 10-09-2026 — SIN CUOTA NO SE INSISTE.
                # Un 429 del tier gratis no es un tropiezo del que se sale
                # esperando dos segundos: es el cupo del día agotado. Antes
                # se reintentaba igual, gastando siete segundos del auditor y
                # otras dos peticiones contra un cupo que ya no existe. Groq
                # hace lo mismo desde junio, por la misma razón. Se sale de
                # una para que la cadena pruebe el siguiente proveedor.
                if _es_falta_de_cuota(e):
                    logger.warning(
                        f"[IA] Gemini sin cuota ({_motivo_del_fallo(e)}). No se reintenta: "
                        "se pasa al siguiente proveedor. Si se repite a diario, ponga una "
                        "segunda llave gratis en GEMINI_API_KEY_DICTAMEN para que los "
                        "dictámenes no compitan con la lectura de PDFs escaneados."
                    )
                    break
                if intento < max_intentos - 1:
                    espera = 2**intento
                    logger.warning(
                        f"[IA] Gemini falló (intento {intento + 1}/{max_intentos}): {e}. "
                        f"Reintento en {espera}s."
                    )
                    await asyncio.sleep(espera)
        raise ultimo

    async def _llamar_groq_con_retry(
        self, system: str, user: str, max_intentos: int = 4, llamada_corta: bool = False
    ) -> tuple[str, str]:
        """Llama a Groq con retry exponencial + cadena de modelos.

        12-jun-2026: antes de caer a Anthropic se agota la cadena de modelos
        Groq (_modelos_groq). Reglas por modelo:
          - Rate limit (429) y quedan modelos: saltar DE INMEDIATO al
            siguiente modelo (los buckets de rate limit de Groq son por
            modelo — no tiene sentido quemar backoff aqui).
          - Otro error transitorio (timeout/5xx/conexion): retry exponencial
            sobre el mismo modelo hasta `max_intentos` (presupuesto POR
            modelo), luego pasar al siguiente.
          - Error no reintentable (modelo deprecado, 400, content vacio):
            pasar al siguiente modelo sin backoff.
        Solo cuando TODOS los modelos Groq fallaron se propaga la excepcion
        (y _llamar_ia recien ahi intenta Anthropic).

        Fix #9 (12-jun-2026) — modelos razonadores openai/gpt-oss-*:
          - max_tokens sube a _GROQ_MAX_TOKENS_GPT_OSS (>=8000) porque el
            chain-of-thought se descuenta del mismo presupuesto; los demas
            modelos conservan _GROQ_MAX_TOKENS (3000).
          - reasoning_effort acota el gasto de razonamiento: 'low' si
            `llamada_corta=True` (auto-critica / refinamiento / checks),
            'medium' en dictamenes normales. Solo se envia a gpt-oss — el
            SDK documenta 'low'/'medium'/'high' para gpt-oss y otro set
            ('none'/'default') para qwen3; llama no lo soporta, y enviarlo
            a esos modelos arriesga un 400.
          - Si gpt-oss devuelve content vacio con finish_reason='length'
            (razonamiento agoto el presupuesto), se reintenta UNA vez el
            MISMO modelo con max_tokens duplicado (log [GROQ-RETRY-LENGTH])
            antes de ceder al siguiente modelo de la cadena.
        """
        ultimo_error: Exception = Exception("Groq: sin intentos")

        _ANTI_COPIA_PREFIX = (
            "ATENCION CRITICA — INSTRUCCIONES OBLIGATORIAS PARA EL MODELO:\n\n"
            "1. PROHIBIDO copia-pega del prompt. NO uses frases de los ESQUELETOS, "
            "placeholders, listas, ejemplos. Cada frase DEBE redactarse desde cero "
            "usando exclusivamente los DATOS DEL CASO concretos.\n\n"
            "2. PROHIBIDAS estas frases (las usaron antes y sonaron a plantilla):\n"
            "   - 'siendo este el sustento normativo principal'\n"
            "   - 'queda en firme la presente glosa'\n"
            "   - 'EL VALOR INDICADO EN EL EXPEDIENTE' / 'CUPS INDICADO EN EL EXPEDIENTE'\n"
            "   - 'DESCRIPCION DEL SERVICIO + CUPS' / cualquier placeholder con corchetes\n\n"
            "3. SIN DATOS = TEXTO NATURAL:\n"
            "   - Si falta valor: 'el valor objetado consignado en el expediente'\n"
            "   - Si falta CUPS: 'el procedimiento facturado conforme al CUPS de la factura'\n"
            "   - Si falta medico: 'el medico tratante registrado en historia clinica'\n\n"
            "4. NUNCA inventes: cifras, codigos CUPS, nombres, fechas, numeros de contrato.\n\n"
            "5. ESTRUCTURA OBLIGATORIA (4 parrafos NO numerados):\n"
            "   P1 IDENTIFICACION (40-60 palabras): 'ESE HUS NO ACEPTA LA GLOSA APLICADA POR "
            "CONCEPTO DE [TIPO COMPLETO] SOBRE EL CODIGO [CODIGO REAL], INTERPUESTA POR "
            "[ENTIDAD], RESPECTO DEL [SERVICIO] FACTURADO POR [VALOR REAL]...'\n"
            "   P2 REFUTACION (60-100 palabras): inicia con 'LA AFIRMACION DE LA AUDITORIA DE "
            "QUE [motivo literal EPS] NO SE AJUSTA A...' + 2-3 razones tecnicas.\n"
            "   P3 FUNDAMENTO (50-80 palabras): cita 2-3 normas reales con su numero exacto "
            "(Art. X Ley YYYY/AAAA). Si tienes CLAUSULAS DEL CONTRATO en el prompt, CITALAS "
            "TEXTUALMENTE entre comillas con su numero.\n"
            "   P4 PETICION + ESCALERA: 'EN ESE ORDEN DE IDEAS, SE SOLICITA RESPETUOSAMENTE "
            "EL LEVANTAMIENTO DE LA GLOSA [CODIGO] Y EL RECONOCIMIENTO INTEGRO. LA ENTIDAD "
            "CUENTA CON 10 DIAS HABILES (ART. 57 LEY 1438/2011). COMUNICACIONES: "
            "CARTERA@HUS.GOV.CO, GLOSASYDEVOLUCIONES@HUS.GOV.CO.'\n\n"
            "6. SALIDA EN XML estricto: <paciente>, <servicio>, <contrato>, <tarifa>, "
            "<normas_clave>, <argumento>. NADA fuera de tags.\n\n"
        )
        system_reforzado = _ANTI_COPIA_PREFIX + system

        modelos = self._modelos_groq()
        for idx, modelo in enumerate(modelos):
            es_ultimo_modelo = idx == len(modelos) - 1
            # Fix #9: presupuesto y reasoning_effort por familia de modelo
            # (ver docstring). El max_tokens es mutable: el retry-por-length
            # lo duplica una vez para el mismo modelo.
            es_gpt_oss = modelo.startswith("openai/gpt-oss")
            max_tokens_modelo = _GROQ_MAX_TOKENS_GPT_OSS if es_gpt_oss else _GROQ_MAX_TOKENS
            retry_length_usado = False
            # Ronda 3 (16-jun-2026): si la API rechaza reasoning_effort
            # (parámetro renombrado/no soportado en una versión nueva del
            # endpoint), reintentar el MISMO modelo SIN ese kwarg antes de
            # ceder al siguiente. Sin esto, cada llamada a gpt-oss caía a
            # qwen — toda la ronda 3 se respondió en qwen3-32b.
            # Capability cache (ronda 5): si el proceso ya descubrió que el
            # SDK Groq rechaza `reasoning_effort`, parte con la bandera ON
            # para no repetir el TypeError en cada llamada.
            global _GROQ_SDK_SOPORTA_REASONING_EFFORT
            deshabilitar_reasoning = not _GROQ_SDK_SOPORTA_REASONING_EFFORT
            # while (no for): el retry-por-length repite el MISMO modelo con
            # max_tokens duplicado SIN consumir presupuesto de intentos.
            intento = 0
            while intento < max_intentos:
                t0 = time.monotonic()
                try:
                    kwargs_razonador: dict = {}
                    if es_gpt_oss and not deshabilitar_reasoning:
                        # gpt-oss acepta 'low'/'medium'/'high' (default
                        # medium). 'low' acota el chain-of-thought en las
                        # llamadas cortas (auto-critica/refinamiento).
                        kwargs_razonador["reasoning_effort"] = "low" if llamada_corta else "medium"
                    resp = await self.groq.chat.completions.create(
                        messages=[
                            {"role": "system", "content": system_reforzado},
                            {"role": "user", "content": user},
                        ],
                        # Modelo de la cadena Groq (12-jun-2026, ver
                        # app/core/config.py): gpt-oss-120b primario →
                        # qwen3-32b → llama-3.3-70b. El SDK de Groq acepta el
                        # id como string (endpoint compatible OpenAI), incl.
                        # prefijos "openai/" y "qwen/". Overrideable por env
                        # GROQ_MODEL / GROQ_MODEL_FALLBACK_1 / _2.
                        model=modelo,
                        temperature=0.2,
                        # 3000 tokens bastan para argumentos de 500-700
                        # palabras en modelos no razonadores; gpt-oss usa
                        # un presupuesto mayor porque el razonamiento se
                        # descuenta del mismo limite (fix #9).
                        max_tokens=max_tokens_modelo,
                        # Penalización de frecuencia/presencia evita que el modelo
                        # repita palabras/frases (anti-runaway degenerativo).
                        frequency_penalty=0.3,
                        presence_penalty=0.2,
                        timeout=espera_maxima(120.0),
                        **kwargs_razonador,
                    )
                    choice = resp.choices[0]
                    content = choice.message.content
                    finish_reason = getattr(choice, "finish_reason", None)
                    if not content:
                        if es_gpt_oss and finish_reason == "length" and not retry_length_usado:
                            # Fix #9: el razonamiento consumió TODO el
                            # presupuesto sin emitir respuesta. UNA segunda
                            # oportunidad al mismo modelo con max_tokens
                            # duplicado antes de ceder al siguiente de la
                            # cadena (el salto a qwen queda de 2da línea).
                            retry_length_usado = True
                            nuevo_max = max_tokens_modelo * 2
                            logger.warning(
                                f"[GROQ-RETRY-LENGTH] model={modelo} "
                                f"max_tokens={max_tokens_modelo}→{nuevo_max} "
                                "(content vacío con finish_reason='length': "
                                "el razonamiento agotó el presupuesto)"
                            )
                            max_tokens_modelo = nuevo_max
                            continue
                        raise RuntimeError(
                            f"Groq/{modelo} devolvió content vacío/None "
                            f"(finish_reason={finish_reason!r})"
                        )
                    # Ronda 12 (23-jun-2026): el retry-por-length ANTES solo
                    # disparaba con `content` vacío y `gpt-oss`. Pero Llama 4
                    # Scout (NO razonador) también satura los 5000 tokens en
                    # dictámenes multi-norma y devuelve content PARCIAL con
                    # finish_reason='length'. El usuario lo vio en producción
                    # con oraciones cortadas a la mitad ("...LEVANTAMIENTO DE
                    # LA GLOSA POR $4."). UNA segunda oportunidad con
                    # max_tokens duplicado para todos los modelos (no solo
                    # razonadores) antes de devolver dictamen mutilado.
                    if (
                        finish_reason == "length"
                        and not retry_length_usado
                        and not _termina_completo(content)
                    ):
                        retry_length_usado = True
                        nuevo_max = max_tokens_modelo * 2
                        logger.warning(
                            f"[GROQ-RETRY-LENGTH-TRUNC] model={modelo} "
                            f"max_tokens={max_tokens_modelo}→{nuevo_max} "
                            f"(content truncado: '...{content[-60:]!r}')"
                        )
                        max_tokens_modelo = nuevo_max
                        continue
                    # Equivalente Groq del [ANTHROPIC-CALL]: deja claro QUE
                    # modelo respondió realmente cuando hubo fallback en la
                    # cadena (parseable desde Sentry/Loki).
                    latencia_ms = int((time.monotonic() - t0) * 1000)
                    logger.info(
                        f"[GROQ-CALL] model={modelo} latency_ms={latencia_ms} "
                        f"intento={intento + 1}/{max_intentos} "
                        f"pos_cadena={idx + 1}/{len(modelos)}"
                    )
                    return content, f"groq/{modelo}"
                except Exception as e:
                    ultimo_error = e
                    error_msg = str(e).lower()
                    tipo_error = type(e).__name__
                    # Ronda 3 (16-jun-2026): log defensivo SIEMPRE. Antes,
                    # un 400 de Groq (parámetro rechazado) caía al `break`
                    # sin loguearse — y toda la cadena se desplazaba a qwen
                    # sin que apareciera el motivo en los logs de Fly.
                    logger.warning(
                        f"[GROQ-ERROR] model={modelo} type={tipo_error} "
                        f"intento={intento + 1}/{max_intentos} "
                        f"reasoning_off={deshabilitar_reasoning} msg={str(e)[:300]}"
                    )
                    # Ronda 3: reasoning_effort rechazado (400 BadRequest
                    # con mensaje que menciona el parámetro o "unrecognized"/
                    # "extra inputs"). Reintentar el MISMO modelo SIN el
                    # parámetro antes de ceder. Hipótesis (a) confirmada en
                    # vivo si los logs muestran [GROQ-RETRY-NO-REASONING].
                    if (
                        es_gpt_oss
                        and not deshabilitar_reasoning
                        and any(
                            k in error_msg
                            for k in _MARCAS_RECHAZO_DEL_PARAMETRO + ("invalid_request_error",)
                        )
                    ):
                        deshabilitar_reasoning = True
                        # Capability cache de proceso: el SDK rechazó
                        # `reasoning_effort` UNA vez → no volver a probarlo
                        # en NINGUNA llamada futura de este proceso (los
                        # logs muestran el TypeError repetido en cada
                        # llamada cuando esto era local a la función).
                        # 04-08-2026: solo si el error NOMBRA al parámetro —
                        # una clave vencida también es `invalid_request_error`
                        # y dejaba a gpt-oss sin razonador todo el día.
                        if any(k in error_msg for k in _MARCAS_RECHAZO_DEL_PARAMETRO):
                            _GROQ_SDK_SOPORTA_REASONING_EFFORT = False
                        logger.warning(
                            f"[GROQ-RETRY-NO-REASONING] model={modelo} "
                            "(API rechazó reasoning_effort — reintentando "
                            "el mismo modelo sin ese parámetro; bandera de "
                            f"proceso={not _GROQ_SDK_SOPORTA_REASONING_EFFORT})"
                        )
                        continue  # mismo intento, sin sumar
                    es_rate_limit = any(k in error_msg for k in ("429", "rate_limit", "rate limit"))
                    es_reintentable = any(k in error_msg for k in _ERRORES_REINTENTABLES)
                    if es_rate_limit and not es_ultimo_modelo:
                        # Rate limit con modelos pendientes en la cadena: el
                        # siguiente modelo Groq tiene bucket de rate limit
                        # propio — saltar ya, sin quemar backoff.
                        break
                    if es_reintentable and intento < max_intentos - 1:
                        espera = min(2**intento, 16)
                        logger.warning(
                            f"[GROQ-CALL] model={modelo} error reintentable: {e}, "
                            f"reintento {intento + 2}/{max_intentos} en {espera}s"
                        )
                        await asyncio.sleep(espera)
                        intento += 1
                        continue
                    # No reintentable o presupuesto agotado → siguiente
                    # modelo de la cadena (o raise final si era el último).
                    break
            if not es_ultimo_modelo:
                logger.warning(
                    f"[GROQ-FALLBACK] model={modelo} agotado ({ultimo_error}); "
                    f"probando siguiente modelo Groq: {modelos[idx + 1]}"
                )
        raise ultimo_error

    async def _llamar_anthropic(
        self,
        system: str,
        user: str,
        modelo_override: Optional[str] = None,
        temperature_override: Optional[float] = None,
    ) -> tuple[str, str]:
        """Llama a Claude vía API REST. Devuelve (texto, etiqueta_modelo).

        Usa **prompt caching** (optimización #3) cuando el system prompt tiene
        al menos 1024 tokens (~4000 chars). Anthropic cobra 10% del precio en
        llamadas subsecuentes con el mismo system. Para activarlo se pasa
        `system` como lista con `cache_control: {"type": "ephemeral"}`.
        Ref: https://docs.anthropic.com/en/docs/build-with-claude/prompt-caching

        modelo_override: si se pasa (ej. "claude-opus-4-7" para casos de
        alta complejidad), usa ese modelo en lugar del default. Permite
        ruteo dinámico Sonnet→Opus para los casos críticos.
        temperature_override: idem para temperature.
        """
        if not self.anthropic_key:
            raise RuntimeError("Anthropic API key no configurada")
        # Ronda 49 fix: timeout más generoso para dictámenes largos con
        # max_tokens=2000. read_timeout 120s era justo y cortaba con
        # 'Stream idle timeout' en respuestas que rondaban los 100s.
        # Subimos a 180s para dar margen y activamos keepalive / retries
        # implícitos del cliente.
        _timeout_anthropic = httpx.Timeout(
            connect=15.0, read=espera_maxima(180.0), write=30.0, pool=10.0
        )

        # Decidir si usar caching: el mínimo cacheable de Anthropic es
        # 1024 tokens. Con la heurística "1 token ≈ 3 chars en español"
        # bajamos el threshold a 3000 chars (era 4000) para no perder hits
        # en system prompts cortos pero aún cacheables.
        # R53 P2: TTL extendido a 1h (default ephemeral = 5 min) → 12x más
        # cache hits durante una ráfaga de glosas. Requiere el header
        # beta 'extended-cache-ttl-2025-04-11'.
        usar_cache = bool(system and len(system) >= 3000)
        if usar_cache:
            system_payload = [
                {
                    "type": "text",
                    "text": system,
                    "cache_control": {"type": "ephemeral", "ttl": "1h"},
                }
            ]
        else:
            system_payload = system

        # Ronda 49: retry con backoff para timeouts transitorios de red
        # (connection reset, stream idle timeout, protocolo). Hasta 3 intentos.
        # 10-09-2026 — ANTHROPIC FALLABA SIN DECIR POR QUÉ, Y SIN REINTENTAR.
        #
        # En el PC del hospital, cada llamada a Anthropic salía así en el log:
        #
        #     IA anthropic falló: . Intentando siguiente proveedor…
        #
        # Un punto después de los dos puntos: el motivo venía VACÍO. Y fallaba
        # en medio segundo, o sea que no pasó por los tres reintentos.
        #
        # La causa: esta lista nombraba los errores de red UNO POR UNO y se
        # dejó por fuera `httpx.ConnectError`, que es justo el que lanza una
        # conexión cortada por el host remoto — el «WinError 10054» que el
        # propio panel de Diagnóstico le venía mostrando al auditor. Al no
        # estar en la lista, no se reintentaba: se propagaba de una.
        #
        # Ahora se atrapa `httpx.TransportError`, que es la clase MADRE de
        # todos ellos (ConnectError, ConnectTimeout, ReadTimeout, ReadError,
        # WriteError, WriteTimeout, PoolTimeout, RemoteProtocolError,
        # ProxyError…). Enumerarlos a mano fue el error: cada vez que httpx
        # agregue uno, esta lista volvería a quedarse corta en silencio.
        #
        # Lo que importa para el hospital: cuando la red del HUS corta la
        # conexión con Anthropic —y la corta— el motor lo reintenta en vez de
        # rendirse al primer intento. Y si aun así falla, ahora dice cuál fue
        # el error en vez de dejar un punto.
        _ERRORES_TRANSITORIOS = (httpx.TransportError,)
        # Headers: si activamos cache con TTL=1h necesitamos el beta header
        # 'extended-cache-ttl-2025-04-11'. Si no, payload normal.
        _headers = {
            "x-api-key": self.anthropic_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        if usar_cache:
            _headers["anthropic-beta"] = "extended-cache-ttl-2025-04-11"

        # R54 P3: medir latencia y costo de cada call para observabilidad.
        # Usamos time.monotonic() (no afecta a wall clock changes).
        import time as _time

        _t_inicio = _time.monotonic()

        ultimo_error = None
        # Ronda 18 (Bug V, 26-jun-2026): retry-por-truncamiento. Si
        # stop_reason="max_tokens" o el content termina mid-oración (sin
        # punto final), reintentamos UNA vez con max_tokens duplicado.
        # Antes solo Groq tenía esta protección; Anthropic Sonnet sí se
        # trunca en dictámenes multi-norma o argumentación detallada
        # (caso real MEDIMÁS 26-jun: "Por lo expuesto y con base en"
        # truncado sin cierre).
        max_tokens_anthropic = 3000
        retry_length_usado_anthropic = False
        for intento in range(3):
            try:
                async with httpx.AsyncClient(timeout=_timeout_anthropic) as client:
                    # Ruteo dinámico: caller puede forzar Opus 4.7 para
                    # casos de alta complejidad (mejora #5 cerebro IA).
                    _modelo_efectivo = modelo_override or self.anthropic_model
                    # Mejora #4: temperature 0.10 (era 0.15) — más
                    # consistencia en dictámenes estructurados.
                    _temp_efectiva = (
                        temperature_override if temperature_override is not None else 0.10
                    )
                    resp = await client.post(
                        "https://api.anthropic.com/v1/messages",
                        headers=_headers,
                        json={
                            "model": _modelo_efectivo,
                            "max_tokens": max_tokens_anthropic,
                            **temperatura_si_aplica(_modelo_efectivo, _temp_efectiva),
                            "system": system_payload,
                            "messages": [{"role": "user", "content": user}],
                        },
                    )
                    data = resp.json()
                    if "content" in data and data["content"]:
                        content_text = data["content"][0].get("text", "")
                        stop_reason = data.get("stop_reason", "")
                        # Bug V: retry-por-truncamiento si stop_reason=max_tokens
                        # o el texto no cierra con signo terminal.
                        if (
                            content_text
                            and not retry_length_usado_anthropic
                            and (stop_reason == "max_tokens" or not _termina_completo(content_text))
                        ):
                            retry_length_usado_anthropic = True
                            nuevo_max = max_tokens_anthropic * 2
                            logger.warning(
                                f"[ANTHROPIC-RETRY-LENGTH-TRUNC] model={_modelo_efectivo} "
                                f"max_tokens={max_tokens_anthropic}→{nuevo_max} "
                                f"stop={stop_reason!r} (content truncado: "
                                f"'...{content_text[-60:]!r}')"
                            )
                            max_tokens_anthropic = nuevo_max
                            continue
                        usage = data.get("usage", {})
                        latencia_ms = int((_time.monotonic() - _t_inicio) * 1000)
                        _log_metricas_anthropic(
                            usage,
                            _modelo_efectivo,
                            latencia_ms,
                        )
                        return content_text, f"anthropic/{_modelo_efectivo}"
                    err = data.get("error", {}).get("message", str(data)[:300])
                    status = resp.status_code
                    # Ronda 26 (2-jul-2026, visto en producción): si el modelo
                    # ESCALADO no existe para esta API key (Opus → 404
                    # not_found), degradar a self.anthropic_model (Sonnet) en
                    # vez de reventar la cadena — el caso de $20.2M + 2 PDFs
                    # terminaba en Groq/Llama: el caso más grande en el modelo
                    # más débil.
                    if (
                        modelo_override
                        and modelo_override != self.anthropic_model
                        and (status == 404 or "not_found" in err.lower())
                    ):
                        logger.warning(
                            f"[ANTHROPIC] modelo escalado '{modelo_override}' no disponible "
                            f"(HTTP {status}: {err[:120]}); degradando a {self.anthropic_model}."
                        )
                        modelo_override = None
                        continue
                    # Si es error 529 (overloaded) o 429 (rate limit), reintentar
                    if status in (429, 529, 500, 502, 503, 504):
                        ultimo_error = RuntimeError(f"Anthropic HTTP {status}: {err[:200]}")
                        import asyncio as _aio

                        espera = 2.0 * (intento + 1)
                        logger.warning(
                            f"[ANTHROPIC] HTTP {status}, reintentando en {espera}s (intento {intento + 1}/3)"
                        )
                        await _aio.sleep(espera)
                        continue
                    raise RuntimeError(f"Anthropic devolvió sin 'content' (status={status}): {err}")
            except _ERRORES_TRANSITORIOS as e:
                ultimo_error = e
                import asyncio as _aio

                espera = 2.0 * (intento + 1)
                logger.warning(
                    f"[ANTHROPIC] timeout/red {type(e).__name__}, "
                    f"reintentando en {espera}s (intento {intento + 1}/3): {str(e)[:120]}"
                )
                await _aio.sleep(espera)
                continue
        # Después de 3 intentos fallidos
        raise RuntimeError(
            f"Anthropic falló tras 3 intentos por timeout/red: "
            f"{type(ultimo_error).__name__}: {str(ultimo_error)[:200]}"
        )

    @_grab.llamada_grabable("herramientas")
    async def _llamar_anthropic_con_tools(
        self,
        system: str,
        user: str,
        max_turns: int = 4,
        modelo_override: Optional[str] = None,
    ) -> tuple[str, str]:
        """Llama a Claude con TOOL USE habilitado. Multi-turn loop:
        Claude pide tools → ejecutamos → devolvemos resultado → repetimos
        hasta que Claude entrega el dictamen final o se alcanza max_turns.

        Solo se usa cuando TOOL_USE_HABILITADO=1. La idea es que Claude
        traiga del backend solo la información que realmente necesita
        (cláusulas del contrato relevantes, precedentes internos, normas)
        en vez de recibir un super-prompt con TODO inyectado a ciegas.

        Devuelve (texto_final_del_dictamen, etiqueta_modelo).
        Si todas las herramientas fallan o Claude no termina, levanta.
        """
        import httpx
        from app.services.ia_tools import TOOLS_DISPONIBLES, execute_tool

        if not self.anthropic_key:
            raise RuntimeError("Anthropic API key no configurada (tool use)")

        timeout = httpx.Timeout(connect=15.0, read=espera_maxima(180.0), write=30.0, pool=10.0)
        headers = {
            "x-api-key": self.anthropic_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }

        # Respeta el routing dinamico: si el caller pidio Haiku para
        # un caso liviano, usar Haiku tambien con Tool Use. Sino,
        # default Sonnet/configured.
        modelo_efectivo = modelo_override or self.anthropic_model
        # Historial de mensajes para el multi-turn
        messages = [{"role": "user", "content": user}]

        async with httpx.AsyncClient(timeout=timeout) as client:
            for turno in range(max_turns):
                try:
                    resp = await client.post(
                        "https://api.anthropic.com/v1/messages",
                        headers=headers,
                        json={
                            "model": modelo_efectivo,
                            "max_tokens": 4000,
                            **temperatura_si_aplica(modelo_efectivo, 0.10),
                            "system": system,
                            "tools": TOOLS_DISPONIBLES,
                            "messages": messages,
                        },
                    )
                except Exception as e:
                    logger.error(f"[TOOL-USE] Error de red turno {turno}: {e}")
                    raise RuntimeError(f"Tool use falló por red: {e}")

                if resp.status_code != 200:
                    logger.error(f"[TOOL-USE] HTTP {resp.status_code}: {resp.text[:300]}")
                    raise RuntimeError(f"Tool use HTTP {resp.status_code}")

                data = resp.json()
                stop_reason = data.get("stop_reason")
                contenido = data.get("content") or []

                # Agregar respuesta de Claude al historial (assistant)
                messages.append({"role": "assistant", "content": contenido})

                # ¿Claude pidió ejecutar tools?
                tool_uses = [b for b in contenido if b.get("type") == "tool_use"]
                if tool_uses and stop_reason == "tool_use":
                    # Ejecutar cada tool y devolver resultado en el siguiente mensaje
                    tool_results_content = []
                    for tu in tool_uses:
                        tool_id = tu.get("id")
                        tool_name = tu.get("name")
                        tool_input = tu.get("input", {})
                        logger.info(
                            f"[TOOL-USE] turno={turno} tool={tool_name} input={str(tool_input)[:200]}"
                        )
                        result_str = execute_tool(tool_name, tool_input)
                        tool_results_content.append(
                            {
                                "type": "tool_result",
                                "tool_use_id": tool_id,
                                "content": result_str,
                            }
                        )
                    messages.append({"role": "user", "content": tool_results_content})
                    continue

                # Sin más tool calls — Claude entregó el dictamen final
                texto_final = ""
                for b in contenido:
                    if b.get("type") == "text":
                        texto_final += b.get("text", "")
                if not texto_final:
                    raise RuntimeError("Tool use terminó sin texto final")
                logger.info(f"[TOOL-USE] dictamen final tras {turno + 1} turnos")
                return texto_final, f"anthropic/{modelo_efectivo}/tools"

        # Llegamos a max_turns sin texto final
        raise RuntimeError(f"Tool use no convergió en {max_turns} turnos")

    @_grab.llamada_grabable("pdf")
    async def _llamar_anthropic_multimodal(
        self,
        system: str,
        user: str,
        pdfs_raw: list[tuple[str, bytes]],
        modelo_override: str | None = None,
    ) -> tuple[str, str]:
        """Llama a Claude pasándole el user prompt + los PDFs de soportes
        como `document` content blocks (formato nativo Anthropic).

        Solo se usa cuando `data.usar_pdf_nativo_soportes=True`. Permite
        que Claude lea TODAS las páginas de soportes complejos (RIPS con
        tablas, historias clínicas escaneadas, facturas con layout raro)
        sin perder información por errores de pdfplumber/OCR.

        Args:
            system: system prompt completo
            user: user prompt (sin contexto_pdf — los PDFs van por separado)
            pdfs_raw: lista de tuplas (nombre_archivo, bytes_pdf)

        Devuelve (texto_dictamen, etiqueta_modelo).
        """
        import base64
        import httpx

        if not self.anthropic_key:
            raise RuntimeError("Anthropic API key no configurada (multimodal)")
        if not pdfs_raw:
            raise RuntimeError("multimodal sin PDFs adjuntos")

        # Anthropic acepta múltiples documentos por mensaje. Cap a 5
        # para no explotar tokens (cada PDF ~5-30k input tokens).
        pdfs_efectivos = pdfs_raw[:5]
        content_blocks: list[dict] = []
        for nombre, b in pdfs_efectivos:
            if not b or len(b) < 1024:
                continue
            if len(b) > 32 * 1024 * 1024:
                logger.warning(f"[MULTIMODAL] {nombre} excede 32MB, omitido")
                continue
            content_blocks.append(
                {
                    "type": "document",
                    "source": {
                        "type": "base64",
                        "media_type": "application/pdf",
                        "data": base64.standard_b64encode(b).decode("ascii"),
                    },
                }
            )
        if not content_blocks:
            raise RuntimeError("multimodal: ningún PDF válido para enviar")
        # El texto del prompt va al final, después de los documentos
        content_blocks.append({"type": "text", "text": user})

        timeout = httpx.Timeout(connect=15.0, read=espera_maxima(240.0), write=60.0, pool=10.0)
        headers = {
            "x-api-key": self.anthropic_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }

        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(
                    "https://api.anthropic.com/v1/messages",
                    headers=headers,
                    json={
                        # Fase 2 fix (jul-2026): respetar la escalación del
                        # router. Antes usaba siempre self.anthropic_model
                        # (Sonnet) — un caso Opus (≥$10M+2PDFs) auto-enviado
                        # a multimodal se degradaba en silencio a Sonnet.
                        "model": modelo_override or self.anthropic_model,
                        "max_tokens": 3000,
                        **temperatura_si_aplica(modelo_override or self.anthropic_model, 0.10),
                        "system": system,
                        "messages": [{"role": "user", "content": content_blocks}],
                    },
                )
        except Exception as e:
            logger.error(f"[MULTIMODAL] Error red: {e}")
            raise RuntimeError(f"Multimodal falló por red: {e}")

        if resp.status_code != 200:
            # Ronda 26: modelo escalado inexistente para esta key (Opus 404)
            # → reintentar UNA vez con el modelo base, conservando los PDFs
            # nativos (antes se perdía el multimodal completo).
            if (
                modelo_override
                and modelo_override != self.anthropic_model
                and (resp.status_code == 404 or "not_found" in resp.text[:300].lower())
            ):
                logger.warning(
                    f"[MULTIMODAL] modelo escalado '{modelo_override}' no disponible "
                    f"(HTTP {resp.status_code}); degradando a {self.anthropic_model} "
                    "con los mismos PDFs."
                )
                return await self._llamar_anthropic_multimodal(
                    system, user, pdfs_raw, modelo_override=None
                )
            logger.error(f"[MULTIMODAL] HTTP {resp.status_code}: {resp.text[:500]}")
            raise RuntimeError(f"Multimodal HTTP {resp.status_code}")

        data = resp.json()
        contenido = data.get("content") or []
        texto_final = ""
        for b in contenido:
            if b.get("type") == "text":
                texto_final += b.get("text", "")
        if not texto_final:
            raise RuntimeError("Multimodal terminó sin texto final")
        logger.info(
            f"[MULTIMODAL] OK con {len(pdfs_efectivos)} PDFs | "
            f"input_tokens={data.get('usage', {}).get('input_tokens', '?')}"
        )
        return texto_final, f"anthropic/{modelo_override or self.anthropic_model}/multimodal"

    @_grab.llamada_grabable("texto")
    async def _llamar_ia(
        self,
        system: str,
        user: str,
        eps: str = "",
        codigo: str = "",
        modelo_override: Optional[str] = None,
        temperature_override: Optional[float] = None,
        bypass_cache: bool = False,
        llamada_corta: bool = False,
    ) -> tuple[str, str]:
        """Llama a la IA configurada (primary_ai) con fallback al otro proveedor.

        Orden de consulta de caché:
          1. Caché en memoria (_CACHE_IA, TTL 1h) — rapidísimo
          2. Caché persistente BD (ai_cache, TTL 30 días) — sobrevive reinicios
          3. Llamar a la IA y guardar en ambos cachés

        modelo_override: para forzar un modelo específico (ej. "claude-opus-4-7"
        en casos de alta complejidad). Se propaga al provider Anthropic.
        bypass_cache: para retries de validación (no queremos servir respuestas
        defectuosas desde caché).
        llamada_corta: marca llamadas auxiliares de salida breve (auto-crítica,
        refinamiento, checks pre-radicación). Solo afecta a Groq/gpt-oss:
        reasoning_effort 'low' en vez de 'medium' (fix #9) para no quemar
        presupuesto de razonamiento en tareas simples. No participa en la
        clave de caché (misma semántica de respuesta).
        """
        # Clave de caché incluye EPS, código y modelo override para evitar
        # colisiones cruzadas entre Sonnet/Opus. Bump de versión (ronda 5,
        # 16-jun-2026): añadimos `_PROMPT_CACHE_VERSION` al hash — al cambiar
        # el system prompt, una red final o un sanitizador, basta con bumpear
        # esa constante para invalidar TODOS los cachés viejos. Sin esto el
        # caso 8 vino del caché DB con etiqueta qwen3 vieja aunque ya
        # tuviéramos los fixes desplegados.
        modelo_para_clave = modelo_override or self.anthropic_model
        # Ronda 18 (Bug W, 26-jun-2026): el hash de cache se compone también
        # de un fingerprint del `user` prompt completo. Esto es necesario
        # porque el user prompt incluye numero_factura + numero_radicado +
        # texto_glosa (todos llegan via build_user_prompt). Sin embargo, un
        # bug en la BD de cache permitió que el caso MEDIMÁS (factura
        # HUS0000602103) recibiera el dictamen cacheado del caso ECOOPSOS
        # (factura HUS0000601892) — dos glosas distintas pero hash colisionando.
        # Hipótesis: la columna `clave_cache` en SQLite tenía algún truncado
        # silencioso. Bumpear _PROMPT_CACHE_VERSION invalida todos los
        # registros viejos y este hash incluye explícitamente la longitud
        # del user (defensa adicional contra truncados).
        clave_cache = hashlib.sha256(
            (
                f"{_PROMPT_CACHE_VERSION}|{self.primary_ai}|{modelo_para_clave}|"
                f"{eps}|{codigo}|len={len(system)}+{len(user)}|{system}|{user}"
            ).encode()
        ).hexdigest()

        # 1) Caché en memoria (lock asyncio para evitar race condition con
        #    múltiples requests concurrentes escribiendo la misma clave)
        if not bypass_cache:
            async with _CACHE_IA_LOCK:
                if clave_cache in _CACHE_IA:
                    cached = _CACHE_IA[clave_cache]
                else:
                    cached = None
            if cached is not None:
                if isinstance(cached, tuple):
                    respuesta, modelo = cached[0], cached[1]
                else:
                    respuesta, modelo = cached, "cache"
                logger.info(f"Cache MEM: {len(respuesta)} chars [{modelo}]")
                return respuesta, modelo

            # 2) Caché persistente en BD (si hay sesión global disponible)
            # Ronda 30: query SQLAlchemy sync fuera del event loop.
            cached_db = await asyncio.to_thread(_buscar_cache_ia_db, clave_cache)
            if cached_db is not None:
                respuesta, modelo = cached_db
                async with _CACHE_IA_LOCK:
                    _CACHE_IA[clave_cache] = (respuesta, modelo)  # rellenar caché memoria
                logger.info(f"Cache DB: {len(respuesta)} chars [{modelo}]")
                return respuesta, modelo

        logger.info(f"IA: {len(system)} + {len(user)} chars primary={self.primary_ai}")

        if not self.groq and not self.anthropic_key:
            raise IANoDisponibleError(
                "La IA no está configurada en este servidor (faltan GROQ_API_KEY y "
                "ANTHROPIC_API_KEY). El análisis NO se guardó: avise a administración."
            )

        # Orden de intento segun primary_ai configurado por el usuario.
        # RESPETAMOS la decision del usuario: si dice 'groq', va groq primero
        # (no gastar tokens pagos). Solo si tecnicamente falla (timeout,
        # error, rate limit), cae al fallback.
        #
        # Jun-2026 (decision Yesid): la cadena de dictamenes es SOLO
        # Groq + Anthropic. Gemini quedo exclusivamente como lector de
        # PDFs escaneados (pdf_service + pdf_fallback_patch) y NO entra
        # aqui; OpenRouter salio del proyecto.
        def _agregar_fallbacks(intentos: list, ya_incluido: str) -> None:
            """Agrega los proveedores restantes en orden de preferencia.

            Gemini va de último entre los respaldos a propósito: entró al
            dictamen el 10-09-2026 y todavía no tiene historial en producción.
            Quien lo quiera de primero lo pone en PRIMARY_AI.
            """
            if ya_incluido != "anthropic" and self.anthropic_key:
                intentos.append(("anthropic", self._llamar_anthropic))
            if ya_incluido != "groq" and self.groq:
                intentos.append(("groq", self._llamar_groq_con_retry))
            # `getattr` y no `self.gemini` a secas: hay pruebas —y caminos
            # degradados— que arman el servicio con `GlosaService.__new__()`,
            # saltándose el __init__, y solo le ponen los atributos que van a
            # usar. Leer uno que no existe reventaba la cadena entera con un
            # AttributeError, justo en el momento de elegir proveedor.
            if ya_incluido != "gemini" and getattr(self, "gemini", None):
                intentos.append(("gemini", self._llamar_gemini_con_retry))

        if modelo_override and self.anthropic_key:
            # modelo_override SIEMPRE va a Anthropic (Opus/Haiku especifico)
            intentos = [("anthropic", self._llamar_anthropic)]
            _agregar_fallbacks(intentos, "anthropic")
        elif self.primary_ai == "anthropic" and self.anthropic_key:
            intentos = [("anthropic", self._llamar_anthropic)]
            _agregar_fallbacks(intentos, "anthropic")
        elif self.primary_ai == "groq" and self.groq:
            # USUARIO ELIGIO GROQ — respetar (no gastar tokens pagos).
            # Fallback: Anthropic (calidad) despues.
            intentos = [("groq", self._llamar_groq_con_retry)]
            _agregar_fallbacks(intentos, "groq")
        elif self.primary_ai == "gemini" and getattr(self, "gemini", None):
            # El auditor eligió Gemini: es gratis y con mucho más margen por
            # minuto que el gratis de Groq. Se respeta igual que los otros.
            intentos = [("gemini", self._llamar_gemini_con_retry)]
            _agregar_fallbacks(intentos, "gemini")
        else:
            # primary_ai desconocido o sin proveedor disponible para el
            # primary elegido: Groq (gratis/rapido) -> Anthropic (calidad).
            intentos = []
            if self.groq:
                intentos.append(("groq", self._llamar_groq_con_retry))
            if self.anthropic_key:
                intentos.append(("anthropic", self._llamar_anthropic))

        ultimo_error: Exception = RuntimeError("Sin proveedores IA disponibles")
        # Incidente 04-08-2026 (tercera parte): con Groq como principal y
        # Anthropic de respaldo, si fallaban los dos el mensaje solo nombraba
        # al ÚLTIMO (Anthropic) — el auditor veía «Invalid API Key» de un
        # proveedor que ni siquiera es el suyo y no sabía qué pasó con Groq.
        fallos_por_proveedor: list[tuple[str, Exception, str]] = []
        _causa_anthropic = ""
        for nombre, fn in intentos:
            try:
                # Solo Anthropic acepta modelo/temperature override
                if nombre == "anthropic":
                    content, modelo = await fn(
                        system,
                        user,
                        modelo_override=modelo_override,
                        temperature_override=temperature_override,
                    )
                else:
                    # Groq: propagar la marca de llamada corta para que
                    # gpt-oss use reasoning_effort 'low' (fix #9).
                    content, modelo = await fn(system, user, llamada_corta=llamada_corta)
                # Ronda 27 (2-jul-2026): si el caso venía ESCALADO a Anthropic
                # (modelo_override) y terminó respondiendo OTRO proveedor, la
                # etiqueta lleva la causa — viaja a la UI/BD y permite
                # diagnosticar sin acceso a logs. Visto en producción: caso de
                # $6.4M + 2 PDFs cayó a Groq en silencio DOS veces y nadie
                # supo por qué.
                if nombre != "anthropic" and modelo_override and _causa_anthropic:
                    # Ronda 29: causa COMPLETA al log; etiqueta CORTA a BD/UI.
                    # La etiqueta larga (159+ chars) desbordaba
                    # historial.modelo_ia VARCHAR(100/120) y ai_cache.modelo
                    # VARCHAR(80) en Postgres → 500 tras pagar la llamada IA,
                    # justo en los casos degradados.
                    logger.warning(
                        f"[MODELO-DEGRADADO] pedido={modelo_override} → usado={modelo} "
                        f"| causa: {_causa_anthropic}"
                    )
                    modelo = f"{modelo} [degradado]"[:80]
                async with _CACHE_IA_LOCK:
                    _CACHE_IA[clave_cache] = (content, modelo)
                await asyncio.to_thread(_guardar_cache_ia_db, clave_cache, content, modelo)
                return content, modelo
            except Exception as e:
                ultimo_error = e
                fallos_por_proveedor.append(
                    (nombre, e, getattr(self, "pref_clave", {}).get(nombre, ""))
                )
                if nombre == "anthropic":
                    _causa_anthropic = str(e)[:200]
                # `{e}` a secas dejaba «falló: .» cuando el error venía sin
                # texto (pasa con los cortes de conexión). El TIPO nunca está
                # vacío, así que el auditor siempre se lleva algo que buscar.
                logger.warning(
                    f"IA {nombre} falló: {_motivo_del_fallo(e)}. Intentando siguiente proveedor…"
                )
                continue

        logger.error(f"Todos los proveedores IA fallaron: {ultimo_error}")
        # Incidente 04-08-2026 (glosa PPL): este return devolvía el error
        # crudo del proveedor como <argumento> y el 401 quedó GUARDADO como
        # argumentación jurídica con sello. Un fallo de proveedor ahora es
        # un fallo del análisis: causa legible y NADA se persiste.
        raise IANoDisponibleError(_mensaje_ia_caida(ultimo_error, fallos_por_proveedor))


# ─── Caché persistente en BD (optimización #1) ───────────────────────────────
# TTL 30 días. Las funciones abren sesión SQLAlchemy propia para desacoplar
# del request, de modo que fallas de BD NO rompan el análisis (solo degradan
# performance). Si la BD no está disponible, el flujo sigue con el caché en
# memoria + llamada a IA.

_CACHE_IA_TTL_DIAS = 30


def _buscar_cache_ia_db(clave: str) -> tuple[str, str] | None:
    """Busca una respuesta cacheada en BD. Si existe y no expiró, incrementa
    hit_count + actualiza ultimo_hit y la devuelve. Si expiró, la borra."""
    try:
        from datetime import timedelta

        from app.core.tz import a_utc, ahora_utc
        from app.database import SessionLocal
        from app.models.db import AICacheRecord

        db = SessionLocal()
        try:
            r = db.query(AICacheRecord).filter(AICacheRecord.clave == clave).first()
            if not r:
                return None
            if r.creado_en and (ahora_utc() - a_utc(r.creado_en)) > timedelta(
                days=_CACHE_IA_TTL_DIAS
            ):
                db.delete(r)
                db.commit()
                return None
            r.hit_count = (r.hit_count or 0) + 1
            from sqlalchemy.sql import func as _func

            r.ultimo_hit = _func.now()
            db.commit()
            return (r.respuesta, r.modelo or "db-cache")
        finally:
            db.close()
    except Exception as e:
        logger.debug(f"_buscar_cache_ia_db fallo (se ignora): {e}")
        return None


def _guardar_cache_ia_db(clave: str, respuesta: str, modelo: str) -> None:
    """Persiste una respuesta de IA en BD. Si ya existe (carrera), actualiza.

    Trunca respuestas extremadamente grandes (>500KB) para proteger el
    INSERT contra respuestas runaway del LLM. Logea cuando aplica truncado
    para poder investigar el prompt problemático.
    """
    try:
        if respuesta and len(respuesta) > _CACHE_MAX_RESP_LEN:
            logger.warning(
                f"_guardar_cache_ia_db: respuesta truncada de {len(respuesta)} "
                f"a {_CACHE_MAX_RESP_LEN} chars [modelo={modelo}]"
            )
            respuesta = respuesta[:_CACHE_MAX_RESP_LEN]
        from app.database import SessionLocal
        from app.models.db import AICacheRecord

        db = SessionLocal()
        try:
            existente = db.query(AICacheRecord).filter(AICacheRecord.clave == clave).first()
            if existente:
                existente.respuesta = respuesta
                existente.modelo = (modelo or "")[:80]
            else:
                db.add(
                    AICacheRecord(
                        clave=clave, respuesta=respuesta, modelo=(modelo or "")[:80], hit_count=0
                    )
                )
            db.commit()
        finally:
            db.close()
    except Exception as e:
        logger.debug(f"_guardar_cache_ia_db fallo (se ignora): {e}")
