"""Los avisos de la CSP en modo «solo avisar»: qué bloquearía, contado y sin datos.

**Qué es.** La Fase 3.2 del plan de la auditoría del motor de Yesid (07-12-2026,
`docs/AUDITORIA_DEL_MOTOR_07122026.md`): «CSP por nonce o hash, primero en modo “solo
avisar”». En ese modo el navegador no bloquea nada: solo le cuenta al motor qué habría
bloqueado. Con eso se sabe qué hay que mover antes de encenderla de verdad.

**Por qué está apagada por defecto.** La página de siempre trae casi mil manejadores
escritos en el HTML (`onclick="…"`, ver `tools/inventario_en_linea.py`): encendida, cada
uso de la página mandaría cientos de avisos al motor, que corre en un solo proceso. Se
enciende para una sesión de prueba con `CSP_SOLO_AVISAR=1` (`app/core/cabeceras_seguridad.py`).

**Lo que guarda.** Solo cuántas veces se vio cada aviso: la regla que se habría roto, el
origen de lo bloqueado (sin la dirección completa, que puede traer un número de factura)
y la página. Hasta `TOPE_DE_AVISOS` avisos distintos; lo demás se cuenta como «otros».
Vive en la memoria del proceso: se pierde al reiniciar, y está bien así.
"""

from __future__ import annotations

import json
import threading
from collections import Counter
from typing import Any, Optional
from urllib.parse import urlsplit

#: Cuántos avisos distintos se guardan. Lo demás va a «otros».
TOPE_DE_AVISOS = 500
#: El tamaño máximo de un aviso que se lee.
TAMANO_MAXIMO = 16_384
OTROS = ("(otros)", "", "")

_avisos: Counter = Counter()
_candado = threading.Lock()


def _origen(valor: Any) -> str:
    """Lo bloqueado, sin la dirección completa: el origen, o la palabra del navegador
    («inline», «eval»)."""
    texto = str(valor or "").strip()
    if not texto:
        return ""
    if "://" not in texto:
        return texto.split("?")[0][:40]
    partes = urlsplit(texto)
    return f"{partes.scheme}://{partes.netloc}"


def _pagina(valor: Any) -> str:
    """La página, solo el camino (sin lo que va después de «?» ni «#»)."""
    texto = str(valor or "").strip()
    if not texto:
        return ""
    return (urlsplit(texto).path or "/")[:120]


def _avisos_del_cuerpo(cuerpo: bytes) -> list[dict]:
    """Los avisos que trae el cuerpo: el formato viejo (`{"csp-report": {...}}`) o el
    nuevo (una lista con `type` y `body`)."""
    try:
        datos = json.loads(cuerpo.decode("utf-8", errors="replace"))
    except (ValueError, UnicodeDecodeError):
        return []
    if isinstance(datos, dict) and isinstance(datos.get("csp-report"), dict):
        return [datos["csp-report"]]
    if isinstance(datos, list):
        return [
            d.get("body") for d in datos if isinstance(d, dict) and isinstance(d.get("body"), dict)
        ]
    return []


def anotar(cuerpo: bytes) -> int:
    """Cuenta los avisos del cuerpo. Devuelve cuántos se contaron."""
    if not cuerpo or len(cuerpo) > TAMANO_MAXIMO:
        return 0
    contados = 0
    for aviso in _avisos_del_cuerpo(cuerpo):
        regla = str(
            aviso.get("effective-directive")
            or aviso.get("effectiveDirective")
            or aviso.get("violated-directive")
            or ""
        ).split(" ")[0][:40]
        bloqueado = _origen(aviso.get("blocked-uri") or aviso.get("blockedURL"))
        pagina = _pagina(aviso.get("document-uri") or aviso.get("documentURL"))
        if not regla:
            continue
        llave = (regla, bloqueado, pagina)
        with _candado:
            if llave not in _avisos and len(_avisos) >= TOPE_DE_AVISOS:
                llave = OTROS
            _avisos[llave] += 1
        contados += 1
    return contados


def resumen(primeros: Optional[int] = 100) -> dict:
    """Los avisos, del que más sale al que menos."""
    with _candado:
        total = sum(_avisos.values())
        filas = _avisos.most_common(primeros)
    return {
        "total": total,
        "distintos": len(filas),
        "avisos": [{"regla": r, "bloqueado": b, "pagina": p, "veces": n} for (r, b, p), n in filas],
    }


def olvidar() -> None:
    """Borra lo contado (para las pruebas)."""
    with _candado:
        _avisos.clear()
