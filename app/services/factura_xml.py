"""Lo que dice la factura electrónica en su XML, en pocas líneas para la IA.

28-09-2026. Decisión de Yesid: en una glosa de tarifas (TA), si en el
expediente no hay un PDF legible de la factura, la IA lee el XML de
respaldo. Pero el XML de la DIAN empieza con la firma digital y los datos de
quien emite: sus primeros 5.000 caracteres no dicen nada de lo facturado.
Aquí se sacan los renglones (código, descripción, cantidad y valor) y el
total a pagar. Sirve para el `ad….xml`, que trae la factura embebida, y para
la factura sola.

Lo que ajustó la revisión del 28-09:
- El índice le pega a una factura los `ad….xml` sueltos de su carpeta, y en
  una carpeta con varias facturas pueden ser de otra. El número se comprueba
  por dentro del XML (`ParentDocumentID`, o el `ID` de la factura), como ya
  lo hace el bot ADRES desde el 23-07, y va en la primera línea.
- El número y el total van primero, el corte es por renglones y dice cuántos
  faltaron: antes se perdía el total y un valor podía quedar partido.
- La factura escapada dentro del documento (`&lt;cac:InvoiceLine&gt;`), sin
  prefijo o con otro prefijo (`ns2:`) también se lee, como en
  `tools/adres/factura_lectura.py`.

Si el archivo no se puede leer, no trae renglones o es de otra factura,
devuelve "" y el lector sigue como si no estuviera: no se inventa una
factura.
"""

from __future__ import annotations

import html
import re
from pathlib import Path

from app.services.fechas_declaradas_factura import _texto_de
from app.services.soportes_autodiscovery_service import normalizar_factura

# El prefijo del espacio de nombres, si lo trae: cac:, cbc:, ns2: o ninguno.
_P = r"(?:\w+:)?"


def _etiqueta(nombre: str) -> re.Pattern:
    return re.compile(rf"<{_P}{nombre}\b[^>]*>(.*?)</{_P}{nombre}>", re.IGNORECASE | re.DOTALL)


_RE_RENGLON = _etiqueta("InvoiceLine")
_RE_DESCRIPCION = _etiqueta("Description")
_RE_CANTIDAD = _etiqueta("InvoicedQuantity")
_RE_VALOR = _etiqueta("LineExtensionAmount")
_RE_TOTAL = _etiqueta("PayableAmount")
_RE_PADRE = _etiqueta("ParentDocumentID")
_RE_CODIGO = re.compile(
    rf"<{_P}(?:StandardItemIdentification|SellersItemIdentification)\b[^>]*>\s*"
    rf"<{_P}ID\b[^>]*>(.*?)</{_P}ID>",
    re.IGNORECASE | re.DOTALL,
)
# El `ID` de la factura es el primero después de abrirla, sin contar las
# extensiones de la DIAN (firma, software), que van antes.
_RE_ID_DE_LA_FACTURA = re.compile(
    rf"<{_P}Invoice\b[^>]*>.*?<{_P}ID\b[^>]*>(.*?)</{_P}ID>", re.IGNORECASE | re.DOTALL
)
_RE_EXTENSIONES = re.compile(
    rf"<{_P}UBLExtensions\b.*?</{_P}UBLExtensions>", re.IGNORECASE | re.DOTALL
)
# Lo que se aparta para el aviso de los renglones que no cupieron.
_RESERVA_AVISO = 200


def _limpio(texto: str) -> str:
    return html.unescape(re.sub(r"\s+", " ", texto or "")).strip()


def _numero_de_la_factura(texto: str) -> str:
    m = _RE_PADRE.search(texto)
    if m and _limpio(m.group(1)):
        return _limpio(m.group(1))
    m = _RE_ID_DE_LA_FACTURA.search(_RE_EXTENSIONES.sub("", texto))
    return _limpio(m.group(1)) if m else ""


def _renglon(bloque: str) -> str:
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
    return ("- " + " · ".join(partes)) if partes else ""


def resumen_de_la_factura_xml(ruta: str | Path, maximo: int = 5000, factura: str = "") -> str:
    """El número, el total y los renglones de la factura del XML, o "".

    Con `factura`, devuelve "" si el XML es de otra o no trae número con qué
    comprobarlo.
    """
    texto, problema = _texto_de(Path(ruta))
    if problema or not texto:
        return ""
    texto = texto.replace("<![CDATA[", "").replace("]]>", "")
    if not _RE_RENGLON.search(texto) and "&lt;" in texto:
        # La factura va escapada dentro del documento: se des-escapa una vez.
        texto = html.unescape(texto)
    numero = _numero_de_la_factura(texto)
    if factura and normalizar_factura(numero) != normalizar_factura(factura):
        return ""
    renglones = [r for r in (_renglon(b) for b in _RE_RENGLON.findall(texto)) if r]
    if not renglones:
        return ""

    cabeza = f"Factura electrónica {numero}, leída de su XML." if numero else ""
    total = _RE_TOTAL.findall(texto)
    if total:
        cabeza += f"\nTotal a pagar: {_limpio(total[-1])}"
    cabeza += f"\nRenglones de la factura electrónica (del XML), {len(renglones)} en total:"
    salida = cabeza.strip()
    caben = 0
    for renglon in renglones:
        if len(salida) + 1 + len(renglon) > maximo - _RESERVA_AVISO:
            break
        salida += "\n" + renglon
        caben += 1
    if caben < len(renglones):
        salida += (
            f"\n(Faltan {len(renglones) - caben} de los {len(renglones)} renglones: no cupieron. "
            "Que un servicio no aparezca aquí no quiere decir que no esté facturado.)"
        )
    return salida
