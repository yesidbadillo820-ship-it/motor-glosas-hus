"""El catálogo único de los modelos de Groq que puede usar el motor.

19-10-2026. Groq retiró, para las claves gratis y Developer, tres de los cuatro
modelos de la cadena del motor: `qwen/qwen3-32b` el 17-07-2026 y
`llama-3.3-70b-versatile` y `llama-3.1-8b-instant` el 16-08-2026. El motor quedó
con UN solo modelo vivo. Cuando ese daba 429 (cupo del minuto agotado), probaba
los tres muertos uno tras otro, terminaba en «Ningún proveedor de IA respondió»
y el aviso mostraba el error del último muerto, no el 429 que de verdad pasó.
La pre-auditoría, que usaba uno de los retirados, devolvía ERROR siempre.

Es la cuarta vez que un modelo se muere en este motor sin que nadie se entere
(llama-4-scout el 05-08, gemini-2.0-flash el 19-08…). Por eso este archivo:

  · `PREFERENCIA` — los modelos vigentes, del mejor al de respaldo, con el
    nombre que ve una persona. Es lo que el motor usa si lo configurado no
    sirve. Solo modelos de producción del plan gratis: nada en vista previa
    (Groq avisa que esos se pueden retirar «con poco aviso»).
  · `RETIRADOS` — lo que Groq ya apagó, con la fecha. Lo que esté acá nunca
    entra a la cadena, aunque lo pida el `.env` del PC.
  · `cadena(...)` — la lista de modelos que se va a intentar, en orden.
  · La **comprobación en vivo**: cada 6 horas se le pregunta a Groq qué modelos
    tiene activos (`GET /openai/v1/models`). Si un modelo de la cadena ya no
    aparece, sale de la cadena sin esperar a que alguien actualice este
    archivo. Se pide en un hilo aparte: nunca hace esperar a un usuario.

Fuente (leída el 19-10-2026): https://console.groq.com/docs/deprecations y
https://console.groq.com/docs/models. Lo pidió Yesid el 19-10-2026: «mirar groq
sus modelos y siempre tener el mejor modelo de IA».
"""

from __future__ import annotations

import logging
import os
import sys
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Iterable, Optional

logger = logging.getLogger("motor_glosas")


@dataclass(frozen=True)
class ModeloGroq:
    """Un modelo vigente: su identificador exacto y el nombre para personas."""

    id: str
    nombre: str


# Del mejor al de respaldo. Los dos son razonadores (piensan antes de
# contestar) y aceptan `reasoning_effort` low / medium / high.
PREFERENCIA: tuple[ModeloGroq, ...] = (
    # El principal: el que venía escribiendo todos los dictámenes desde el
    # 05-08-2026. Es el que Groq indica como reemplazo de qwen3-32b y de
    # llama-3.3-70b.
    ModeloGroq("openai/gpt-oss-120b", "GPT-OSS 120B"),
    # El respaldo rápido: el reemplazo oficial que indica Groq para
    # llama-3.1-8b-instant. Tiene su propio cupo por minuto, así que un 429 del
    # principal no lo alcanza.
    ModeloGroq("openai/gpt-oss-20b", "GPT-OSS 20B"),
)
IDS_PREFERENCIA: tuple[str, ...] = tuple(m.id for m in PREFERENCIA)
# El más rápido del catálogo, para lo que se responde con alguien esperando
# frente a la pantalla (la pre-auditoría).
RAPIDO: str = "openai/gpt-oss-20b"

# Lo que Groq ya retiró, con la fecha de apagado (AAAA-MM-DD), copiado de
# https://console.groq.com/docs/deprecations el 19-10-2026. Las de 2026 aplican
# a las claves gratis y Developer (el hospital usa una gratis): para contratos
# Enterprise algunos siguen vivos, pero eso no es lo del hospital.
RETIRADOS: dict[str, str] = {
    "groq/compound": "2026-09-21",
    "groq/compound-mini": "2026-09-21",
    "qwen/qwen3.6-27b": "2026-09-14",
    "llama-3.3-70b-versatile": "2026-08-16",
    "llama-3.1-8b-instant": "2026-08-16",
    "qwen/qwen3-32b": "2026-07-17",
    "meta-llama/llama-4-scout-17b-16e-instruct": "2026-07-17",
    "moonshotai/kimi-k2-instruct-0905": "2026-04-15",
    "meta-llama/llama-4-maverick-17b-128e-instruct": "2026-03-09",
    "meta-llama/llama-guard-4-12b": "2026-03-05",
    "moonshotai/kimi-k2-instruct": "2025-10-10",
    "gemma2-9b-it": "2025-10-08",
    "deepseek-r1-distill-llama-70b": "2025-10-02",
    "llama3-70b-8192": "2025-08-30",
    "llama3-8b-8192": "2025-08-30",
    "mistral-saba-24b": "2025-07-30",
    "qwen-qwq-32b": "2025-07-14",
    "mixtral-8x7b-32768": "2025-03-20",
    "llama-3.1-70b-versatile": "2025-01-24",
    "gemma-7b-it": "2024-12-18",
}

URL_MODELOS = "https://api.groq.com/openai/v1/models"
# Techo de la consulta en vivo. Va en un hilo aparte: nadie la espera, pero
# tampoco puede quedarse colgada.
TECHO_S = 8.0
# Cada cuánto se vuelve a preguntar si salió bien, y si falló.
CADA_S = 6 * 3600
REINTENTO_S = 30 * 60


def nombre_de(modelo: str) -> str:
    """El nombre para personas; si el modelo no es del catálogo, su id tal cual."""
    for m in PREFERENCIA:
        if m.id == modelo:
            return m.nombre
    return modelo


def _fecha_legible(iso: str) -> str:
    """'2026-08-16' → '16-08-2026', como se escriben las fechas en el hospital."""
    try:
        return datetime.strptime(iso, "%Y-%m-%d").strftime("%d-%m-%Y")
    except ValueError:
        return iso


# ─── Lo que se sabe de la consulta en vivo (memoria del proceso) ────────────


@dataclass
class _EstadoVivo:
    verificacion: str = "SIN_VERIFICAR"  # "EN_VIVO" | "SIN_VERIFICAR" | "FALLO"
    verificado_en: Optional[str] = None  # hora del último intento, ISO
    activos: Optional[dict[str, bool]] = None  # id → activo, solo si EN_VIVO
    error: Optional[str] = None
    en_curso: bool = False
    proxima: float = 0.0  # time.monotonic() desde la cual toca volver a preguntar


_CANDADO = threading.Lock()
_VIVO = _EstadoVivo()
# Lo que ya se avisó en el registro: cada descarte se anota una sola vez por
# proceso, no en cada dictamen.
_AVISADOS: set[tuple[str, str]] = set()


def _clave() -> str:
    from app.core.config import get_settings

    return (getattr(get_settings(), "groq_api_key", "") or "").strip()


def _automatico_permitido() -> bool:
    """La consulta automática solo corre en el servidor de verdad.

    Igual que el vigía del bucle: no en las pruebas ni con DISABLE_SCHEDULERS
    (arneses, batería). Así la batería nunca sale a internet.
    """
    if os.getenv("DISABLE_SCHEDULERS", "").strip().lower() in ("1", "true", "yes"):
        return False
    return "pytest" not in sys.modules


def _consultar_en_vivo(clave: str) -> dict[str, bool]:
    """Le pregunta a Groq qué modelos tiene. Devuelve id → activo.

    Es el mismo `GET /openai/v1/models` que hace `Groq(...).models.list()`, con
    httpx directo para fijar el techo de 8 s sin los reintentos del SDK.
    """
    import httpx

    resp = httpx.get(
        URL_MODELOS,
        headers={"Authorization": f"Bearer {clave}"},
        timeout=httpx.Timeout(TECHO_S),
    )
    if resp.status_code != 200:
        raise RuntimeError(f"Groq HTTP {resp.status_code}: {resp.text[:150]}")
    datos = resp.json().get("data") or []
    activos = {
        str(m["id"]): bool(m.get("active", True))
        for m in datos
        if isinstance(m, dict) and m.get("id")
    }
    if not activos:
        # Una lista vacía no quiere decir que todo murió: es una respuesta rara.
        # Se trata como fallo, para no vaciar la cadena por un error de Groq.
        raise RuntimeError("Groq devolvió la lista de modelos vacía")
    return activos


def verificar_ahora(
    consultar: Optional[Callable[[str], dict[str, bool]]] = None,
) -> str:
    """Hace la consulta en vivo y guarda lo que contestó. Devuelve la verificación.

    Es síncrona: la usa el hilo de `programar_verificacion` (y las pruebas, con
    una consulta falsa). Sin GROQ_API_KEY no se intenta.
    """
    clave = _clave()
    if not clave:
        with _CANDADO:
            _VIVO.en_curso = False
        return _VIVO.verificacion
    consultar = consultar or _consultar_en_vivo
    ahora = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        activos = consultar(clave)
    except Exception as e:
        motivo = f"{type(e).__name__}: {str(e)[:150]}"
        logger.warning(
            f"[GROQ-MODELOS] No se pudo consultar la lista en vivo ({motivo}). "
            f"Se usa la lista del código; se reintenta en {REINTENTO_S // 60} min."
        )
        with _CANDADO:
            _VIVO.verificacion = "FALLO"
            _VIVO.activos = None
            _VIVO.error = motivo
            _VIVO.verificado_en = ahora
            _VIVO.proxima = time.monotonic() + REINTENTO_S
            _VIVO.en_curso = False
        return "FALLO"
    with _CANDADO:
        _VIVO.verificacion = "EN_VIVO"
        _VIVO.activos = dict(activos)
        _VIVO.error = None
        _VIVO.verificado_en = ahora
        _VIVO.proxima = time.monotonic() + CADA_S
        _VIVO.en_curso = False
    logger.info(f"[GROQ-MODELOS] Lista en vivo: {len(activos)} modelo(s) de Groq.")
    return "EN_VIVO"


def programar_verificacion() -> bool:
    """Si toca, lanza la consulta en vivo en un hilo aparte. Nunca espera.

    Toca cuando nunca se ha hecho, a las 6 h de la última buena o a los 30 min
    de la última fallida. Devuelve True si lanzó una.
    """
    if not _automatico_permitido() or not _clave():
        return False
    with _CANDADO:
        if _VIVO.en_curso or time.monotonic() < _VIVO.proxima:
            return False
        _VIVO.en_curso = True
    try:
        threading.Thread(target=verificar_ahora, name="groq-modelos", daemon=True).start()
    except Exception as e:  # pragma: no cover - sin hilos no hay nada que hacer
        logger.warning(f"[GROQ-MODELOS] No se pudo lanzar la consulta en vivo: {e}")
        with _CANDADO:
            _VIVO.en_curso = False
            _VIVO.proxima = time.monotonic() + REINTENTO_S
        return False
    return True


def estado() -> dict[str, Any]:
    """Lo que se sabe hoy de la consulta en vivo, para la pantalla y el panel."""
    programar_verificacion()
    with _CANDADO:
        return {
            "clave": bool(_clave()),
            "verificacion": _VIVO.verificacion,
            "verificado_en": _VIVO.verificado_en,
            "activos": dict(_VIVO.activos) if _VIVO.activos is not None else None,
            "error": _VIVO.error,
            "en_curso": _VIVO.en_curso,
        }


def disponible(modelo: str, activos: Optional[dict[str, bool]]) -> Optional[bool]:
    """True/False según la lista en vivo; None si no hay lista en vivo."""
    if activos is None:
        return None
    return bool(activos.get(modelo, False))


def _reiniciar_para_pruebas() -> None:
    """Deja la memoria como al arrancar el proceso. Solo para pruebas."""
    global _VIVO
    with _CANDADO:
        _VIVO = _EstadoVivo()
        _AVISADOS.clear()


# ─── La cadena ──────────────────────────────────────────────────────────────


@dataclass
class Resolucion:
    """La cadena que se va a usar y lo que se dejó por fuera, con el porqué."""

    cadena: list[str]
    descartados: list[tuple[str, str]] = field(default_factory=list)
    # Los modelos del catálogo que el motor puso en lugar de los descartados.
    agregados: list[str] = field(default_factory=list)


def _filtrar(
    candidatos: Iterable[Optional[str]], activos: Optional[dict[str, bool]]
) -> tuple[list[str], list[tuple[str, str]]]:
    vistos: set[str] = set()
    quedan: list[str] = []
    fuera: list[tuple[str, str]] = []
    for crudo in candidatos:
        modelo = (crudo or "").strip()
        if not modelo or modelo in vistos:
            continue
        vistos.add(modelo)
        if modelo in RETIRADOS:
            fuera.append((modelo, f"Groq lo retiró el {_fecha_legible(RETIRADOS[modelo])}."))
        elif activos is not None and not activos.get(modelo, False):
            fuera.append((modelo, "Groq no lo tiene activo en la lista en vivo."))
        else:
            quedan.append(modelo)
    return quedan, fuera


def resolver(configurados: Iterable[Optional[str]]) -> Resolucion:
    """Arma la cadena sin efectos: ni registro ni consulta en vivo.

    Lo configurado se respeta tal cual mientras sirva. Si algo se tuvo que
    descartar (retirado o apagado en Groq), los modelos de `PREFERENCIA` que
    falten entran detrás, en lugar de los descartados: el `.env` de un PC
    montado con el ejemplo de agosto trae tres retirados detrás del principal,
    y sin esto el motor se quedaba con un solo modelo — el problema de origen.
    """
    with _CANDADO:
        activos = dict(_VIVO.activos) if _VIVO.activos is not None else None
    quedan, fuera = _filtrar(configurados, activos)
    if quedan and not fuera:
        return Resolucion(quedan, fuera)
    catalogo, _ = _filtrar(IDS_PREFERENCIA, activos)
    agregados = [m for m in catalogo if m not in quedan]
    if quedan or agregados:
        return Resolucion(quedan + agregados, fuera, agregados)
    # Ni lo configurado ni el catálogo aparecen activos en Groq: se intenta el
    # catálogo tal cual (algo hay que intentar) y la pantalla lo muestra como
    # CON_PROBLEMAS.
    return Resolucion(list(IDS_PREFERENCIA), fuera, list(IDS_PREFERENCIA))


def cadena(configurados: Iterable[Optional[str]]) -> list[str]:
    """Los modelos de Groq que se van a intentar, en orden.

    Parte de lo configurado (config.py o el `.env` del PC) y quita los vacíos,
    los repetidos, los retirados y los que la lista en vivo de Groq ya no tiene
    activos. Si quitó alguno, o si no queda ninguno, completa con
    `PREFERENCIA`. Nunca agrega un modelo que no esté en lo configurado o en
    `PREFERENCIA`. Cada descarte se anota en el registro una sola vez.
    """
    programar_verificacion()
    res = resolver(configurados)
    with _CANDADO:
        nuevos = [d for d in res.descartados if d not in _AVISADOS]
        _AVISADOS.update(nuevos)
        clave_agregados = ("+", ",".join(res.agregados))
        avisar_agregados = bool(res.agregados) and clave_agregados not in _AVISADOS
        if avisar_agregados:
            _AVISADOS.add(clave_agregados)
    for modelo, motivo in nuevos:
        logger.warning(
            f"[GROQ-MODELOS] {modelo} queda fuera de la cadena: {motivo} "
            "Si está en el .env del PC, se puede borrar ese renglón."
        )
    if avisar_agregados:
        logger.warning(
            "[GROQ-MODELOS] La cadena se completa con el catálogo del código: "
            f"{', '.join(res.agregados)}. Queda: {' → '.join(res.cadena)}."
        )
    return res.cadena
