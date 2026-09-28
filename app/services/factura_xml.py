"""Lo que dice la factura electrónica en su XML, en pocas líneas para la IA.

28-09-2026. Decisión de Yesid: en una glosa de tarifas (TA), si en el
expediente no hay un PDF legible de la factura, la IA lee el XML de
respaldo. Pero el XML de la DIAN empieza con la firma digital y los datos de
quien emite: sus primeros 5.000 caracteres no dicen nada de lo facturado.
Aquí se sacan los renglones (código, descripción, cantidad y valor) y el
total a pagar. Sirve para el `ad….xml`, que trae la factura embebida, y para
la factura sola.

Si el archivo no se puede leer o no trae renglones, devuelve "" y el lector
sigue como si no estuviera: no se inventa una factura.
"""

from __future__ import annotations

import re
from pathlib import Path

from app.services.fechas_declaradas_factura import _texto_de

_RE_RENGLON = re.compile(r"<cac:InvoiceLine>(.*?)</cac:InvoiceLine>", re.IGNORECASE | re.DOTALL)
_RE_DESCRIPCION = re.compile(r"<cbc:Description>(.*?)</cbc:Description>", re.IGNORECASE | re.DOTALL)
_RE_CANTIDAD = re.compile(
    r"<cbc:InvoicedQuantity[^>]*>(.*?)</cbc:InvoicedQuantity>", re.IGNORECASE | re.DOTALL
)
_RE_VALOR = re.compile(
    r"<cbc:LineExtensionAmount[^>]*>(.*?)</cbc:LineExtensionAmount>", re.IGNORECASE | re.DOTALL
)
_RE_CODIGO = re.compile(
    r"<cac:(?:StandardItemIdentification|SellersItemIdentification)>\s*"
    r"<cbc:ID[^>]*>(.*?)</cbc:ID>",
    re.IGNORECASE | re.DOTALL,
)
_RE_TOTAL = re.compile(
    r"<cbc:PayableAmount[^>]*>(.*?)</cbc:PayableAmount>", re.IGNORECASE | re.DOTALL
)


def _limpio(texto: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<!\[CDATA\[|\]\]>", "", texto or "")).strip()


def resumen_de_la_factura_xml(ruta: str | Path, maximo: int = 5000) -> str:
    """Los renglones y el total de la factura del XML, o "" si no los trae."""
    texto, problema = _texto_de(Path(ruta))
    if problema or not texto:
        return ""
    renglones = []
    for bloque in _RE_RENGLON.findall(texto):
        partes = []
        for patron in (_RE_CODIGO, _RE_DESCRIPCION):
            m = patron.search(bloque)
            if m and _limpio(m.group(1)):
                partes.append(_limpio(m.group(1)))
        cantidad, valor = _RE_CANTIDAD.search(bloque), _RE_VALOR.search(bloque)
        if cantidad:
            partes.append(f"cantidad {_limpio(cantidad.group(1))}")
        if valor:
            partes.append(f"valor {_limpio(valor.group(1))}")
        if partes:
            renglones.append("- " + " · ".join(partes))
    if not renglones:
        return ""
    total = _RE_TOTAL.findall(texto)
    salida = "Renglones de la factura electrónica (del XML):\n" + "\n".join(renglones)
    if total:
        salida += f"\nTotal a pagar: {_limpio(total[-1])}"
    return salida[:maximo]
