"""Las resoluciones del hospital que acompañan la respuesta de una glosa.

POR QUÉ EXISTE (03-11-2026, Fase 4 del plan de mejora). Yesid: «en la parte
donde dice soporte que necesita la glosa se deberian colocar esos soportes que
te digo que estan en la ruta […] y en su defecto colocar tambien el pdf con los
valores de estos materiales de osteosintesis». La carpeta es la de su listado
del 03-11 (515 archivos), en el servidor de cartera:

    \\\\Prime\\servidor_cartera_glosas\\SERVIDOR GLOSAS\\F\\COMPARTIDA_GLOSAS\\
      0-INFORMACION COORDINACION\\2. NORMATIVIDAD\\
      RESOLUCIONES HOSPITAL UNIVERSITARIO DE SANTANDER\\

QUÉ HAY. Un catálogo corto, escrito a mano a partir del listado: cada
resolución con su número, su vigencia y sus archivos (la resolución, el anexo
con los precios y el correo con que se le notificó a las entidades). Las
fechas NO se escriben acá: salen de `maos.RESOLUCIONES`, que es de donde el
motor saca los precios. Una resolución entra cuando se sabe desde cuándo rige;
la 288 de 2025 (insumos y medicamentos) espera a que se lea.

LOS CANDADOS, los mismos de la respuesta ya enviada: la ruta nunca viene de la
pantalla, solo se abre lo que está en este catálogo, y siempre dentro de la
carpeta (`ruta_del_archivo`).
"""

from __future__ import annotations

import os
import re
from datetime import date
from pathlib import Path
from typing import Any, Optional

from app.services import maos

#: La carpeta, tal como la dio Yesid el 03-11-2026. `RESOLUCIONES_HUS_RAIZ`
#: la cambia sin tocar el código.
RAIZ_POR_DEFECTO = (
    r"\\Prime\servidor_cartera_glosas\SERVIDOR GLOSAS\F\COMPARTIDA_GLOSAS"
    r"\0-INFORMACION COORDINACION\2. NORMATIVIDAD"
    r"\RESOLUCIONES HOSPITAL UNIVERSITARIO DE SANTANDER"
)

#: Qué es cada archivo, en palabras del gestor.
ETIQUETA = {
    "resolucion": "La resolución",
    "anexo": "El anexo con los precios",
    "correo": "El correo con que se notificó a las entidades",
}

_POR_NUMERO = {r["numero"]: r for r in maos.RESOLUCIONES}


def _norma(clave: str, numero: str, tema: str, archivos: tuple) -> dict[str, Any]:
    res = _POR_NUMERO[numero]
    return {
        "clave": clave,
        "numero": numero,
        "fecha": res["fecha"],
        "tema": tema,
        "desde": res["desde"],
        "hasta": res["hasta"],
        "archivos": archivos,
    }


CATALOGO: tuple[dict[str, Any], ...] = (
    _norma(
        "res100-2026",
        "Resolución No. 100 de 2026",
        "Material de osteosíntesis",
        (
            (
                "resolucion",
                r"HUS RESOLUCIONES 2026\RESOLUCION 100 DE 2026_0001_MATERIAL OSTEOSINTESIS"
                r"\RESOLUCION 100 DE 2026_0001.pdf",
            ),
            (
                "anexo",
                r"HUS RESOLUCIONES 2026\RESOLUCION 100 DE 2026_0001_MATERIAL OSTEOSINTESIS"
                r"\ANEXO 09 - MATERIAL DE OSTEOSINTESIS.pdf",
            ),
            (
                "correo",
                r"HUS RESOLUCIONES 2026\RESOLUCION 100 DE 2026_0001_MATERIAL OSTEOSINTESIS"
                r"\CORREO.pdf",
            ),
        ),
    ),
    _norma(
        "res194-2025",
        "Resolución No. 194 de 2025",
        "Material de osteosíntesis",
        (
            (
                "resolucion",
                r"HUS RESOLUCIONES 2025\RESOLUCION 194 DE 2025 MAOS"
                r"\RESOLUCION 194 DEL 2025_0001-MAOS.pdf",
            ),
            (
                "anexo",
                r"HUS RESOLUCIONES 2025\RESOLUCION 194 DE 2025 MAOS\MANUAL TARIFARIO MAOS-2025.pdf",
            ),
            (
                "correo",
                r"HUS RESOLUCIONES 2025\RESOLUCION 194 DE 2025 MAOS"
                r"\(432) Bandeja de entrada _ Correo _ SOGo.pdf",
            ),
        ),
    ),
)
_POR_CLAVE = {n["clave"]: n for n in CATALOGO}

_FACTURA_DE_COMPRA = re.compile(
    r"(?:FACTURA|FRA)\.?\s+DE\s+COMPRA|LISTA\s+DE\s+PRECIOS|OSTEOS[ÍI]NTESIS", re.I
)


def raiz() -> Path:
    return Path(os.getenv("RESOLUCIONES_HUS_RAIZ", "").strip() or RAIZ_POR_DEFECTO)


def normas_para(
    servicios: list[str], observaciones: list[str], fecha_referencia: Optional[date]
) -> list[dict[str, Any]]:
    """Las resoluciones que van con esta glosa, la que más probablemente rige
    primero.

    Van las de osteosíntesis si la glosa tiene material de osteosíntesis (un
    código FMO). `fecha_referencia` es la de radicación de la factura: el
    servicio no pudo ser después. Si es anterior a la Resolución 100, solo
    puede regir la 194; si no, van las dos, porque sin la fecha del servicio no
    se sabe cuál (P-45: la radicación no es la fecha del servicio).
    """
    del observaciones  # reservado para la de insumos, cuando se lea
    if not any(str(s or "").strip().upper().startswith("FMO") for s in servicios):
        return []
    normas = sorted(CATALOGO, key=lambda n: n["desde"], reverse=True)
    if fecha_referencia is not None:
        normas = [n for n in normas if n["desde"] <= fecha_referencia]
    return normas


def ruta_del_archivo(clave: str, cual: str) -> Optional[Path]:
    """La ruta de un archivo del catálogo, si está en la carpeta. Nada más."""
    norma = _POR_CLAVE.get(clave)
    relativa = dict(norma["archivos"]).get(cual) if norma else None
    if not relativa:
        return None
    from app.services.respuestas_glosa_enviadas import ruta_larga

    # La ruta pasa de las 260 letras de Windows (el Anexo 09 dentro de \\Prime):
    # se abre con la forma larga, como las respuestas enviadas de Z:. La
    # relativa sale de este catálogo, que no trae «..» (lo prueba una prueba).
    ruta = Path(ruta_larga(raiz().joinpath(*relativa.split("\\"))))
    try:
        return ruta if ruta.is_file() else None
    except OSError:
        return None


def _vigencia(norma: dict[str, Any]) -> str:
    desde = norma["desde"].strftime("%d/%m/%Y")
    if norma["hasta"]:
        return f"Para servicios del {desde} al {norma['hasta'].strftime('%d/%m/%Y')}"
    return f"Para servicios desde el {desde}"


def para_la_ficha(
    servicios: list[str], observaciones: list[str], fecha_referencia: Optional[date]
) -> list[dict[str, Any]]:
    """Lo que muestra la ficha: cada resolución, su vigencia y sus archivos, y
    si cada archivo está en la carpeta (sin la ruta del disco)."""
    salida = []
    for norma in normas_para(servicios, observaciones, fecha_referencia):
        salida.append(
            {
                "clave": norma["clave"],
                "numero": norma["numero"],
                "fecha": norma["fecha"],
                "tema": norma["tema"],
                "vigencia": _vigencia(norma),
                "archivos": [
                    {
                        "cual": cual,
                        "etiqueta": ETIQUETA.get(cual, cual),
                        "nombre": relativa.rsplit("\\", 1)[-1],
                        "esta": ruta_del_archivo(norma["clave"], cual) is not None,
                    }
                    for cual, relativa in norma["archivos"]
                ],
            }
        )
    return salida
