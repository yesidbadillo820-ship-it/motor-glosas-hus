"""leer_evidencias_adres.py — Lee de vuelta los PDF de evidencia radicados ante la ADRES.

El motor arma esos PDF en `app/services/evidencia_adres_pdf.py` (uno por
factura, `RTA_ADRES_HUS405724.pdf`) con una tabla de seis columnas:

    Número Factura | Valor Glosado | Tip- Num Doc Victima
    Descripción Elemento | RTA GLOSA COMPLETA | VALOR ACEPTADO

Este módulo hace el camino de vuelta: saca de esos PDF lo que el hospital le
contestó a cada glosa, para poder registrarlo después en el trámite de DGH
(ver `respuesta_tramites_dgh_adres.py`). Es la respuesta FIRMADA Y RADICADA:
cuando un renglón está aquí, manda sobre cualquier otra fuente.

La tabla se arma con `splitInRow`, así que un renglón largo se parte entre dos
páginas: las filas que llegan sin número de factura son la continuación de la
anterior y se le pegan al texto que venía formando. Sin eso, media respuesta se
perdería y el renglón quedaría sin sustento.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _dinero import a_entero  # noqa: E402

COLUMNAS = 6
FACTURA, GLOSADO, PACIENTE, SERVICIO, RESPUESTA, ACEPTADO = range(COLUMNAS)


def _filas_del_pdf(ruta: Path) -> list[list[str]]:
    import pdfplumber  # noqa: PLC0415 - solo se importa si de verdad hay PDF que leer

    fuera: list[list[str]] = []
    with pdfplumber.open(ruta) as pdf:
        for pagina in pdf.pages:
            for tabla in pagina.extract_tables() or []:
                for fila in tabla:
                    fuera.append([(celda or "").replace("\n", " ").strip() for celda in fila])
    return fuera


def leer_pdf(ruta: str | Path) -> list[dict]:
    """Las respuestas de un PDF de evidencia. Lista vacía si el PDF no trae tabla."""
    respuestas: list[dict] = []
    for fila in _filas_del_pdf(Path(ruta)):
        if len(fila) < COLUMNAS:
            continue
        factura = fila[FACTURA].strip()
        if factura.startswith("Número"):  # el encabezado de la tabla
            continue
        if not factura:  # continuación del renglón anterior
            if not respuestas:
                continue
            ultima = respuestas[-1]
            for i, campo in ((RESPUESTA, "respuesta"), (SERVICIO, "servicio")):
                if fila[i].strip():
                    ultima[campo] = (ultima[campo] + " " + fila[i].strip()).strip()
            if fila[ACEPTADO].strip() and not ultima["aceptado"]:
                ultima["aceptado"] = a_entero(fila[ACEPTADO])
            continue
        respuestas.append(
            {
                "factura": factura.upper(),
                "glosado": a_entero(fila[GLOSADO]),
                "paciente": fila[PACIENTE].strip(),
                "servicio": fila[SERVICIO].strip(),
                "respuesta": fila[RESPUESTA].strip(),
                "aceptado": a_entero(fila[ACEPTADO]),
            }
        )
    return respuestas


def leer_carpeta(carpeta: str | Path, patron: str = "*.pdf") -> list[dict]:
    """Todas las respuestas de una carpeta de evidencias, en orden de archivo."""
    ruta = Path(carpeta)
    if not ruta.is_dir():
        raise NotADirectoryError(f"no existe la carpeta de evidencias: {ruta}")
    fuera: list[dict] = []
    for pdf in sorted(ruta.glob(patron)):
        fuera.extend(leer_pdf(pdf))
    return fuera


def causal(respuesta: str) -> str:
    """`3209-SE OBJETA-…` → `3209`. Vacío si el texto no empieza por la causal."""
    m = re.match(r"\s*(\d{3,4})\s*-", str(respuesta or ""))
    return m.group(1) if m else ""


if __name__ == "__main__":
    import collections

    carpeta = sys.argv[1] if len(sys.argv) > 1 else "."
    todo = leer_carpeta(carpeta)
    print(f"respuestas leídas: {len(todo)}  ·  facturas: {len({x['factura'] for x in todo})}")
    aceptado = sum(x["aceptado"] for x in todo)
    print(
        f"con valor aceptado: {sum(1 for x in todo if x['aceptado'] > 0)}   ${aceptado:,}".replace(
            ",", "."
        )
    )
    cuenta = collections.Counter(causal(x["respuesta"]) or "(sin causal)" for x in todo)
    for cau, n in cuenta.most_common(10):
        print(f"   {cau:<12} {n}")
