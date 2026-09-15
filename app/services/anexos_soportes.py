"""Los anexos técnicos de soportes: lo que el motor SABE y lo que NO.

POR QUÉ EXISTE (15-09-2026). La primera tanda de la mesa de pruebas fueron
cinco glosas de SOPORTES y las cinco se ratificaron. Contra una glosa de
soportes solo gana el soporte, y el documento que dice **cuáles son exigibles**
es un anexo técnico — justamente el único que el motor no tiene cargado.

Peor: tres de esos cinco dictámenes se defendieron diciendo que **cumplían** el
Anexo Técnico 1 de la Resolución 2284 de 2023. El motor afirmó cumplimiento de
una lista que no puede leer. A la entidad le basta abrir el anexo para tumbarlo.

QUÉ HACE ESTE MÓDULO. Dos cosas, y ninguna es inventar el anexo:

1. Dice con honestidad si un anexo está cargado o no (`anexo_cargado`).
2. Cuando esté cargado, entrega qué soportes exige (`soportes_exigidos`).

Mientras no lo esté, el motor tiene PROHIBIDO afirmar que lo cumple — esa
guarda vive en `glosa_service` y consulta a este módulo.

CÓMO SE CARGA. Con el archivo `data/anexos_soportes.json`, que hoy no existe
porque nadie ha transcrito el anexo oficial. Su forma está en
`ESTRUCTURA_ESPERADA`, y `tools/cargar_anexo_soportes.py` lo arma a partir del
listado que entregue el área. No se siembra con contenido de ejemplo a
propósito: un anexo a medias es peor que ninguno, porque se vería cargado.
"""

from __future__ import annotations

import json
import logging
import os

logger = logging.getLogger(__name__)

_RUTA = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "data",
    "anexos_soportes.json",
)

# Los anexos que deciden una glosa de soportes. La vigencia es la que ya está
# verificada en `normativa_completa.py`; acá solo se registra cuál manda.
ANEXOS_QUE_DECIDEN: dict[str, dict] = {
    "2284-2023-A1": {
        "norma": "Resolución 2284 de 2023",
        "anexo": "Anexo Técnico No. 1",
        "que_contiene": "Los soportes exigibles para cobrar cada tipo de servicio.",
        "vigencia": "Desde el 1 de abril de 2026 (sustituido su anexo por el Anexo 1 de la Res. 1885 de 2024).",
    },
    "1885-2024-A1": {
        "norma": "Resolución 1885 de 2024",
        "anexo": "Anexo 1",
        "que_contiene": "Sustituye el Anexo Técnico 1 de la Resolución 2284 de 2023.",
        "vigencia": "El que rige hoy.",
    },
    "3047-2008-A5": {
        "norma": "Resolución 3047 de 2008",
        "anexo": "Anexo Técnico No. 5",
        "que_contiene": "Los soportes exigibles bajo la norma anterior.",
        "vigencia": "Sólo para servicios prestados ANTES del 1 de abril de 2026.",
    },
}

# La forma que debe tener data/anexos_soportes.json. Se documenta acá para que
# quien transcriba el anexo sepa exactamente qué se espera.
ESTRUCTURA_ESPERADA = {
    "_meta": {
        "fuente": "PDF oficial del anexo (ruta o URL) — de dónde se transcribió",
        "transcrito_por": "quién",
        "fecha": "AAAA-MM-DD",
    },
    "anexos": {
        "1885-2024-A1": {
            "servicios": {
                "<tipo de servicio, p. ej. 'internación'>": [
                    "<soporte exigible 1>",
                    "<soporte exigible 2>",
                ]
            }
        }
    },
}


def _cargar() -> dict:
    if not os.path.exists(_RUTA):
        return {}
    try:
        with open(_RUTA, encoding="utf-8") as f:
            return json.load(f) or {}
    except Exception as e:  # noqa: BLE001 — sin anexo el motor sigue, sólo que sin él
        logger.warning(f"[ANEXOS] {os.path.basename(_RUTA)} no se pudo leer: {e}")
        return {}


def anexo_cargado(clave: str = "1885-2024-A1") -> bool:
    """¿El motor puede leer ese anexo? Hoy, casi con seguridad, no."""
    datos = (_cargar().get("anexos") or {}).get(clave) or {}
    return bool((datos.get("servicios") or {}))


def hay_algun_anexo_cargado() -> bool:
    return any(anexo_cargado(k) for k in ANEXOS_QUE_DECIDEN)


def soportes_exigidos(tipo_servicio: str, clave: str = "1885-2024-A1") -> list[str]:
    """Los soportes que el anexo exige para ese servicio.

    Lista vacía si el anexo no está cargado o si no reconoce el servicio. NUNCA
    se devuelve una lista «probable»: sin el anexo no hay con qué responder.
    """
    if not tipo_servicio:
        return []
    servicios = ((_cargar().get("anexos") or {}).get(clave) or {}).get("servicios") or {}
    clave_norm = str(tipo_servicio).strip().lower()
    for nombre, lista in servicios.items():
        if str(nombre).strip().lower() == clave_norm:
            return [str(x) for x in (lista or [])]
    return []


def aviso_para_el_gestor() -> str:
    """Lo que hay que decirle al auditor mientras el anexo no esté cargado."""
    if hay_algun_anexo_cargado():
        return ""
    faltan = ", ".join(f"{v['norma']} {v['anexo']}" for v in ANEXOS_QUE_DECIDEN.values())
    return (
        "El motor NO tiene cargado ningún anexo técnico de soportes "
        f"({faltan}). Ese es el documento que dice qué soportes son exigibles y "
        "es el que decide una glosa de soportes: mientras no esté, el motor no "
        "puede afirmar que se cumple, sólo relacionar lo que de verdad está en "
        "el expediente."
    )
