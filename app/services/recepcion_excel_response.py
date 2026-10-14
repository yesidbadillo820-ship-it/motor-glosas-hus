"""Generador del Excel-respuesta que se envía a los gestores tras la
importación de recepción.

Toma el Excel original que subió el equipo de recepción, anota cada
fila con la respuesta IA + estado + ID glosa + gestor asignado, y
resalta visualmente las filas asignadas al gestor destinatario.

El archivo resultante es lo que se adjunta al correo broadcast — el
gestor lo abre y ya tiene su tabla original más la columna nueva de
respuestas pre-generadas, sin necesidad de abrir la app para cada
glosa.

Diseño:
  • Re-usa los `COLUMN_ALIASES` y `_buscar_fila_encabezado` de
    `recepcion_service` para localizar dónde están factura, gestor,
    consecutivo y demás columnas en cualquier variante de Excel.
  • Lookup por clave (factura, consecutivo_dgh) para empatar la fila
    del Excel con la `GlosaRecord` persistida tras la importación.
  • Si una fila no tiene match (raro: solo si la importación falló
    parcialmente) se escribe "—" en RESPUESTA IA para que el gestor
    sepa que esa fila quedó sin procesar.
"""

from __future__ import annotations

import posixpath
import re
import shutil
import threading
import xml.etree.ElementTree as ET
import zipfile
from io import BytesIO
from typing import Optional
from xml.sax.saxutils import escape

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import column_index_from_string, get_column_letter

from app.core.logging_utils import logger
from app.services.recepcion_service import (
    COLUMN_ALIASES,
    _buscar_fila_encabezado,
    _mapear_cabeceras,
)
from app.utils.html_a_texto import dictamen_a_texto_plano


_NUEVA_COL_RESPUESTA = "RESPUESTA IA"
_NUEVA_COL_ESTADO = "ESTADO IA"
_NUEVA_COL_GLOSA_ID = "ID GLOSA"
_NUEVA_COL_GESTOR = "GESTOR ASIGNADO"

# Colores para resaltar al gestor destinatario y el estado IA.
_RESALTO_GESTOR_FILL = PatternFill("solid", fgColor="FEF3C7")  # amarillo suave
_RESALTO_GESTOR_FONT = Font(bold=True, color="92400E")
_RESPONDIDA_FILL = PatternFill("solid", fgColor="DCFCE7")  # verde claro
_REQUIERE_FILL = PatternFill("solid", fgColor="FEE2E2")  # rojo claro
_ERROR_FILL = PatternFill("solid", fgColor="E5E7EB")  # gris claro

_BORDE_FINO = Border(
    left=Side(border_style="thin", color="D1D5DB"),
    right=Side(border_style="thin", color="D1D5DB"),
    top=Side(border_style="thin", color="D1D5DB"),
    bottom=Side(border_style="thin", color="D1D5DB"),
)


def _normalizar_clave(valor) -> str:
    """Normaliza factura/consecutivo a string trimeado en mayúsculas
    para el match entre fila Excel y GlosaRecord."""
    if valor is None:
        return ""
    return str(valor).strip().upper()


def _truncar_para_celda(texto: str, max_chars: int = 32000) -> str:
    """Excel tiene un límite duro de 32767 caracteres por celda. Si el
    dictamen es más largo, lo cortamos avisando con sufijo."""
    if not texto:
        return ""
    if len(texto) <= max_chars:
        return texto
    return texto[: max_chars - 60] + "\n\n[... TRUNCADO — VER DICTAMEN COMPLETO EN LA APP]"


def _color_por_estado(estado: str) -> Optional[PatternFill]:
    estado = (estado or "").upper()
    if estado == "RESPONDIDA":
        return _RESPONDIDA_FILL
    if estado == "REQUIERE_SOPORTES":
        return _REQUIERE_FILL
    if estado in ("ERROR", "TEXTO_INSUFICIENTE", "NO_PROCESADA"):
        return _ERROR_FILL
    return None


def generar_excel_con_respuestas(
    contenido_original: bytes,
    respuestas_por_clave: dict[tuple[str, str], dict],
    gestor_destacar: Optional[str] = None,
) -> bytes:
    """Devuelve el Excel original anotado con las respuestas IA y el
    gestor destacado.

    Args:
      contenido_original: bytes del .xlsx original que subió recepción.
      respuestas_por_clave: dict {(factura_upper, consecutivo_upper):
        {"glosa_id", "estado", "dictamen", "modelo_ia"}}.
      gestor_destacar: si se da, las filas de ese gestor se pintan en
        amarillo suave para que el destinatario las identifique
        rápidamente.

    14-10-2026 (importaciones #11 a #13 de Yesid). El Excel de recepción
    trae, además de INICIAL, RATIFICADA y DEVOLUCIONES, el export entero
    del DGH: la hoja «i» del 13 de octubre tiene 38.417 renglones por 34
    columnas. Para anotar las tres hojas chicas, openpyxl abría y volvía a
    escribir ese export completo: 52 segundos y unos 900 MB de memoria por
    cada clic en «Excel-respuesta», con el motor sin atender a nadie más.
    Yesid lo vio así: «cada vez que le di descargar el archivo se cayó la
    página». Ahora se tocan solo las hojas que se anotan; el resto del
    archivo se copia tal como llegó (unos 2 segundos con ese mismo
    Excel). Si el archivo trae algo que ese camino no sabe tocar sin
    riesgo, se usa el de antes, uno a la vez.
    """
    try:
        return _anotar_en_sitio(contenido_original, respuestas_por_clave, gestor_destacar)
    except _NoSeAnotaEnSitio as e:
        logger.info(f"[excel-respuesta] se anota con openpyxl: {e}")
    except Exception as e:
        logger.warning(
            f"[excel-respuesta] el anotador en sitio falló ({type(e).__name__}: {e}); "
            "se anota con openpyxl",
            exc_info=True,
        )
    with _UNO_A_LA_VEZ:
        return _anotar_con_openpyxl(contenido_original, respuestas_por_clave, gestor_destacar)


# El camino de openpyxl gasta cientos de MB con un export grande del DGH.
# Si dos descargas lo necesitan a la vez, la segunda espera a la primera.
_UNO_A_LA_VEZ = threading.Lock()


def _primera_por_factura(
    respuestas_por_clave: dict[tuple[str, str], dict],
) -> dict[str, dict]:
    """Para el match degradado (solo por factura): la primera respuesta de
    cada factura, en el mismo orden en que antes se recorría el dict."""
    primera: dict[str, dict] = {}
    for k, v in respuestas_por_clave.items():
        primera.setdefault(k[0], v)
    return primera


def _respuesta_de_la_fila(
    factura_val,
    consec_val,
    respuestas_por_clave: dict[tuple[str, str], dict],
    primera_por_factura: dict[str, dict],
) -> Optional[tuple[str, str, object, str]]:
    """(respuesta, estado, id de la glosa, gestor asignado) de una fila.

    None si la fila no tiene factura: esa fila no se anota."""
    clave = (
        _normalizar_clave(factura_val),
        _normalizar_clave(consec_val),
    )
    if not clave[0]:
        return None
    resp = respuestas_por_clave.get(clave)
    if resp is None:
        # Match degradado: solo por factura (sin consecutivo)
        resp = primera_por_factura.get(clave[0])
    if resp:
        # El dictamen se guarda como HTML — a la celda va texto
        # plano legible (tabla de cabecera → "CÓDIGO GLOSA: ... |
        # VALOR OBJETADO: ..."), nunca tags crudos.
        # Lo que XML no admite (un carácter de control pegado de otro
        # programa) se quita: openpyxl se caía con eso y el anotador en
        # sitio escribiría un archivo que Excel no abre.
        texto = _NO_CABE_EN_XML.sub("", dictamen_a_texto_plano(resp.get("dictamen") or ""))
        return (
            _truncar_para_celda(texto),
            (resp.get("estado") or "").upper(),
            resp.get("glosa_id") or "",
            resp.get("gestor_asignado") or "",
        )
    return ("—", "NO_PROCESADA", "", "")


def _es_el_gestor(valor, gestor_norm: str) -> bool:
    gestor_val = _normalizar_clave(valor)
    return bool(
        gestor_norm
        and gestor_val
        and (gestor_val == gestor_norm or gestor_norm in gestor_val or gestor_val in gestor_norm)
    )


def _anotar_con_openpyxl(
    contenido_original: bytes,
    respuestas_por_clave: dict[tuple[str, str], dict],
    gestor_destacar: Optional[str] = None,
) -> bytes:
    """El camino de siempre: abre el libro entero, anota y lo reescribe.

    Sirve para cualquier archivo, pero con un export grande del DGH es
    lento y gasta mucha memoria (ver `generar_excel_con_respuestas`)."""
    wb = load_workbook(BytesIO(contenido_original), data_only=True)
    gestor_norm = (gestor_destacar or "").strip().upper()
    primera_por_factura = _primera_por_factura(respuestas_por_clave)

    for nombre_hoja in wb.sheetnames:
        ws = wb[nombre_hoja]
        # Localizar encabezados RECEPCION en esta hoja. Ventana de 20
        # filas, igual que el parser de importación: los export reales
        # del DGH traen fila título + filas de banner antes del header
        # (con 5 la hoja INICIAL podía quedar sin anotar).
        fila_h, idx = _buscar_fila_encabezado(
            ws,
            max_filas=20,
            mapa=COLUMN_ALIASES,
            min_aciertos=3,
        )
        if not idx or "factura" not in idx:
            # No es hoja de recepción — saltar (conceptos, vacías, etc.)
            continue

        col_factura_idx = idx["factura"]
        col_consec_idx = idx.get("consecutivo_dgh")
        col_gestor_idx = idx.get("gestor")

        # Determinar cuántas columnas tiene la hoja para añadir las
        # nuestras al final. Usamos ws.max_column que en modo writable
        # ya es preciso (a diferencia del read-only).
        col_existentes = ws.max_column
        col_resp = col_existentes + 1
        col_estado = col_existentes + 2
        col_id = col_existentes + 3
        col_gestor_asig = col_existentes + 4

        # Escribir encabezados en la misma fila del header detectado
        ws.cell(row=fila_h, column=col_resp, value=_NUEVA_COL_RESPUESTA)
        ws.cell(row=fila_h, column=col_estado, value=_NUEVA_COL_ESTADO)
        ws.cell(row=fila_h, column=col_id, value=_NUEVA_COL_GLOSA_ID)
        ws.cell(row=fila_h, column=col_gestor_asig, value=_NUEVA_COL_GESTOR)
        for c_idx in (col_resp, col_estado, col_id, col_gestor_asig):
            celda = ws.cell(row=fila_h, column=c_idx)
            celda.font = Font(bold=True, color="FFFFFF")
            celda.fill = PatternFill("solid", fgColor="1E40AF")
            celda.alignment = Alignment(horizontal="center", vertical="center")
            celda.border = _BORDE_FINO

        # Iterar las filas de datos a partir de fila_h+1
        for fila in ws.iter_rows(
            min_row=fila_h + 1,
            max_row=ws.max_row,
            min_col=1,
            max_col=col_existentes,
        ):
            # Skip filas completamente vacías
            if all(c.value is None for c in fila):
                continue
            num_fila = fila[0].row

            factura_val = fila[col_factura_idx].value if col_factura_idx < len(fila) else None
            consec_val = (
                fila[col_consec_idx].value
                if col_consec_idx is not None and col_consec_idx < len(fila)
                else None
            )
            anotacion = _respuesta_de_la_fila(
                factura_val, consec_val, respuestas_por_clave, primera_por_factura
            )
            if anotacion is None:
                continue  # fila sin factura, ignorar
            dictamen, estado, glosa_id, gestor_asignado = anotacion

            celda_resp = ws.cell(row=num_fila, column=col_resp, value=dictamen)
            celda_resp.alignment = Alignment(
                wrap_text=True,
                vertical="top",
                horizontal="left",
            )
            celda_resp.border = _BORDE_FINO
            celda_resp.font = Font(size=9)

            celda_estado = ws.cell(row=num_fila, column=col_estado, value=estado)
            celda_estado.alignment = Alignment(
                horizontal="center",
                vertical="center",
            )
            celda_estado.border = _BORDE_FINO
            celda_estado.font = Font(bold=True, size=9)
            fill_estado = _color_por_estado(estado)
            if fill_estado is not None:
                celda_estado.fill = fill_estado

            celda_id = ws.cell(row=num_fila, column=col_id, value=glosa_id)
            celda_id.alignment = Alignment(horizontal="center")
            celda_id.border = _BORDE_FINO
            celda_id.font = Font(size=9, color="6B7280")

            celda_gestor = ws.cell(
                row=num_fila,
                column=col_gestor_asig,
                value=gestor_asignado,
            )
            celda_gestor.alignment = Alignment(horizontal="left", vertical="center")
            celda_gestor.border = _BORDE_FINO
            celda_gestor.font = Font(size=9)

            # Resaltar columna gestor si coincide con el destinatario
            if (
                col_gestor_idx is not None
                and col_gestor_idx < len(fila)
                and _es_el_gestor(fila[col_gestor_idx].value, gestor_norm)
            ):
                fila[col_gestor_idx].fill = _RESALTO_GESTOR_FILL
                fila[col_gestor_idx].font = _RESALTO_GESTOR_FONT

        # Ajustar ancho de la columna respuesta (la más larga)
        ws.column_dimensions[get_column_letter(col_resp)].width = 80
        ws.column_dimensions[get_column_letter(col_estado)].width = 22
        ws.column_dimensions[get_column_letter(col_id)].width = 10
        ws.column_dimensions[get_column_letter(col_gestor_asig)].width = 30

    out = BytesIO()
    try:
        wb.save(out)
    finally:
        wb.close()
    return out.getvalue()


# ---------------------------------------------------------------------------
# Anotar en sitio: se tocan solo las hojas de recepción.
#
# Un .xlsx es un .zip con un XML por hoja. Las hojas de recepción se anotan
# agregando cuatro celdas al final de cada renglón (texto en la misma celda,
# «inlineStr», para no tocar la tabla de textos compartidos que usan las
# demás hojas) y cuatro estilos nuevos al final de styles.xml (los índices
# que ya usa el archivo no cambian). Todo lo demás se copia sin abrirlo.
# Lo que este camino no reconoce lo deja al de openpyxl.
# ---------------------------------------------------------------------------


class _NoSeAnotaEnSitio(Exception):
    """El archivo trae algo que el anotador en sitio no toca sin riesgo."""


_NS_PRINCIPAL = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_NS_REL_DOCUMENTO = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_NS_REL_PAQUETE = "http://schemas.openxmlformats.org/package/2006/relationships"
_TIPO_LIBRO_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"

# Lo que XML no admite dentro de un texto (openpyxl lo rechaza con
# IllegalCharacterError): controles, mitades de pares sustitutos y U+FFFE/F.
_NO_CABE_EN_XML = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff￾￿]")

_FUENTE = '<{p}name val="Calibri"/><{p}family val="2"/>'
_BORDE_FINO_XML = (
    "<{p}border>"
    + "".join(
        f'<{{p}}{lado} style="thin"><{{p}}color rgb="FFD1D5DB"/></{{p}}{lado}>'
        for lado in ("left", "right", "top", "bottom")
    )
    + "<{p}diagonal/></{p}border>"
)


def _relleno_xml(color: str) -> str:
    return (
        '<{p}fill><{p}patternFill patternType="solid">'
        f'<{{p}}fgColor rgb="FF{color}"/><{{p}}bgColor indexed="64"/>'
        "</{p}patternFill></{p}fill>"
    )


# Fuentes y rellenos que usan las celdas nuevas: los mismos de openpyxl.
_FUENTES_NUEVAS = {
    "encabezado": '<{p}font><{p}b/><{p}sz val="11"/><{p}color rgb="FFFFFFFF"/>'
    + _FUENTE
    + "</{p}font>",
    "chica": '<{p}font><{p}sz val="9"/>' + _FUENTE + "</{p}font>",
    "estado": '<{p}font><{p}b/><{p}sz val="9"/>' + _FUENTE + "</{p}font>",
    "id": '<{p}font><{p}sz val="9"/><{p}color rgb="FF6B7280"/>' + _FUENTE + "</{p}font>",
    "resalto": '<{p}font><{p}b/><{p}sz val="11"/><{p}color rgb="FF92400E"/>'
    + _FUENTE
    + "</{p}font>",
}
_RELLENOS_NUEVOS = {
    "encabezado": "1E40AF",
    "RESPONDIDA": "DCFCE7",
    "REQUIERE_SOPORTES": "FEE2E2",
    "ERROR": "E5E7EB",
    "resalto": "FEF3C7",
}


def _relleno_del_estado(estado: str) -> Optional[str]:
    """La misma regla de `_color_por_estado`, como clave de `_RELLENOS_NUEVOS`."""
    estado = (estado or "").upper()
    if estado == "RESPONDIDA":
        return "RESPONDIDA"
    if estado == "REQUIERE_SOPORTES":
        return "REQUIERE_SOPORTES"
    if estado in ("ERROR", "TEXTO_INSUFICIENTE", "NO_PROCESADA"):
        return "ERROR"
    return None


def _prefijo(xml: str, raiz: str) -> str:
    """El prefijo con que el archivo escribe sus etiquetas («» o «x:»)."""
    m = re.search(rf"<(?:(\w+):)?{raiz}\b([^>]*)>", xml)
    if not m:
        raise _NoSeAnotaEnSitio(f"no se encontró <{raiz}>")
    pref = m.group(1)
    declaracion = f'xmlns:{pref}="{_NS_PRINCIPAL}"' if pref else f'xmlns="{_NS_PRINCIPAL}"'
    if declaracion not in m.group(2):
        raise _NoSeAnotaEnSitio(f"<{raiz}> con un espacio de nombres que no es el de siempre")
    return f"{pref}:" if pref else ""


def _texto_xml(datos: bytes, ruta: str) -> str:
    cabeza = datos[:200].lower()
    if (
        b"encoding=" in cabeza
        and b'encoding="utf-8"' not in cabeza
        and b"encoding='utf-8'" not in cabeza
    ):
        raise _NoSeAnotaEnSitio(f"{ruta} no está en UTF-8")
    return datos.decode("utf-8-sig")


def _partes_del_libro(zin: zipfile.ZipFile) -> tuple[dict[str, str], str]:
    """({nombre de cada hoja: ruta de su XML}, ruta de styles.xml)."""
    nombres = set(zin.namelist())
    tipos = zin.read("[Content_Types].xml").decode("utf-8", "replace")
    if _TIPO_LIBRO_XLSX not in tipos:
        # Con macros o plantilla: openpyxl lo guarda como .xlsx de verdad.
        raise _NoSeAnotaEnSitio("el libro no es un .xlsx común (macros o plantilla)")
    libro = None
    for rel in ET.fromstring(zin.read("_rels/.rels")).iter(f"{{{_NS_REL_PAQUETE}}}Relationship"):
        if rel.get("Type", "").endswith("/officeDocument"):
            libro = rel.get("Target", "").lstrip("/")
    if not libro or libro not in nombres:
        raise _NoSeAnotaEnSitio("no se encontró el libro dentro del archivo")
    carpeta = posixpath.dirname(libro)
    rels_libro = posixpath.join(carpeta, "_rels", posixpath.basename(libro) + ".rels")
    destinos: dict[str, str] = {}
    ruta_estilos = ""
    for rel in ET.fromstring(zin.read(rels_libro)).iter(f"{{{_NS_REL_PAQUETE}}}Relationship"):
        destino = rel.get("Target", "")
        destino = (
            destino.lstrip("/")
            if destino.startswith("/")
            else posixpath.normpath(posixpath.join(carpeta, destino))
        )
        destinos[rel.get("Id", "")] = destino
        if rel.get("Type", "").endswith("/styles"):
            ruta_estilos = destino
    if ruta_estilos not in nombres:
        raise _NoSeAnotaEnSitio("el archivo no trae styles.xml")
    hojas: dict[str, str] = {}
    for hoja in ET.fromstring(zin.read(libro)).iter(f"{{{_NS_PRINCIPAL}}}sheet"):
        ruta = destinos.get(hoja.get(f"{{{_NS_REL_DOCUMENTO}}}id", ""))
        if ruta in nombres:
            hojas[hoja.get("name", "")] = ruta
    return hojas, ruta_estilos


def _leer_hojas_de_recepcion(contenido: bytes) -> list[dict]:
    """Las hojas que se anotan, con su encabezado y sus filas de datos.

    Se leen en modo de solo lectura: el export del DGH no se carga, solo
    sus primeros 20 renglones para ver que no es una hoja de recepción."""
    wb = load_workbook(BytesIO(contenido), read_only=True, data_only=True)
    hojas: list[dict] = []
    try:
        for nombre in wb.sheetnames:
            ws = wb[nombre]
            if not hasattr(ws, "reset_dimensions"):
                continue  # hoja de gráfico
            # Las dimensiones que trae el archivo pueden estar mal: se leen
            # las celdas que de verdad hay.
            ws.reset_dimensions()
            fila_h, idx, filas = 0, {}, []
            for fila in ws.iter_rows():
                num = next((c.row for c in fila if getattr(c, "row", None)), None)
                if num is None:
                    continue
                valores = tuple(c.value for c in fila)
                if not fila_h:
                    # Igual que `_buscar_fila_encabezado`: ventana de 20.
                    if num > 20:
                        break
                    if all(v is None or str(v).strip() == "" for v in valores):
                        continue
                    indices = _mapear_cabeceras(valores, COLUMN_ALIASES)
                    if len(indices) >= 3:
                        fila_h, idx = num, indices
                        if "factura" not in idx:
                            break
                    continue
                if all(v is None for v in valores):
                    continue
                filas.append((num, valores))
            if fila_h and "factura" in idx:
                hojas.append({"nombre": nombre, "fila_h": fila_h, "idx": idx, "filas": filas})
    finally:
        wb.close()
    return hojas


def _celda_texto(p: str, ref: str, estilo: int, texto) -> str:
    texto = _NO_CABE_EN_XML.sub("", str(texto) if texto not in (None, "") else "")
    if not texto:
        return f'<{p}c r="{ref}" s="{estilo}"/>'
    return (
        f'<{p}c r="{ref}" s="{estilo}" t="inlineStr"><{p}is>'
        f'<{p}t xml:space="preserve">{escape(texto)}</{p}t></{p}is></{p}c>'
    )


def _celda_valor(p: str, ref: str, estilo: int, valor) -> str:
    if isinstance(valor, int) and not isinstance(valor, bool):
        return f'<{p}c r="{ref}" s="{estilo}"><{p}v>{valor}</{p}v></{p}c>'
    return _celda_texto(p, ref, estilo, valor)


def _agregar_al_final(
    xml: str, p: str, contenedor: str, hijo: str, nuevos: list[str]
) -> tuple[str, int]:
    """Agrega `nuevos` al final de <contenedor>; devuelve el XML y el índice
    que le tocó al primero (los que ya estaban conservan el suyo)."""
    m = re.search(rf"<{p}{contenedor}\b([^>]*)>(.*?)</{p}{contenedor}>", xml, re.S)
    if not m or m.group(1).rstrip().endswith("/"):
        raise _NoSeAnotaEnSitio(f"styles.xml sin <{contenedor}>")
    ya = len(re.findall(rf"<{p}{hijo}\b", m.group(2)))
    atributos = re.sub(r'\bcount="\d+"', f'count="{ya + len(nuevos)}"', m.group(1))
    nuevo = f"<{p}{contenedor}{atributos}>{m.group(2)}{''.join(nuevos)}</{p}{contenedor}>"
    return xml[: m.start()] + nuevo + xml[m.end() :], ya


def _con_atributos(etiqueta: str, cambios: dict[str, str]) -> str:
    """La etiqueta de apertura con esos atributos puestos o cambiados."""
    for nombre, valor in cambios.items():
        if re.search(rf'\s{nombre}="[^"]*"', etiqueta):
            etiqueta = re.sub(rf'(\s){nombre}="[^"]*"', rf'\g<1>{nombre}="{valor}"', etiqueta)
        else:
            cierre = 2 if etiqueta.endswith("/>") else 1
            etiqueta = f'{etiqueta[:-cierre]} {nombre}="{valor}"{etiqueta[-cierre:]}'
    return etiqueta


def _estilos_nuevos(xml: str, para_resaltar: set[int]) -> tuple[str, dict, dict[int, int]]:
    """styles.xml con los estilos de las celdas nuevas agregados al final.

    Devuelve (xml, {nombre: índice de estilo}, {estilo original: estilo
    resaltado}) — el resaltado del gestor conserva todo lo demás de la
    celda original y le cambia solo la fuente y el relleno."""
    p = _prefijo(xml, "styleSheet")
    nombres_f = list(_FUENTES_NUEVAS)
    xml, f0 = _agregar_al_final(
        xml, p, "fonts", "font", [_FUENTES_NUEVAS[n].format(p=p) for n in nombres_f]
    )
    fuente = {n: f0 + i for i, n in enumerate(nombres_f)}
    nombres_r = list(_RELLENOS_NUEVOS)
    xml, r0 = _agregar_al_final(
        xml, p, "fills", "fill", [_relleno_xml(_RELLENOS_NUEVOS[n]).format(p=p) for n in nombres_r]
    )
    relleno = {n: r0 + i for i, n in enumerate(nombres_r)}
    xml, borde = _agregar_al_final(xml, p, "borders", "border", [_BORDE_FINO_XML.format(p=p)])

    m = re.search(rf"<{p}cellXfs\b[^>]*>(.*?)</{p}cellXfs>", xml, re.S)
    if not m:
        raise _NoSeAnotaEnSitio("styles.xml sin <cellXfs>")
    originales = re.findall(rf"<{p}xf\b[^>]*?(?:/>|>.*?</{p}xf>)", m.group(1), re.S)
    hay_estilo_base = bool(re.search(rf"<{p}cellStyleXfs\b[^>]*>\s*<{p}xf\b", xml))
    base = ' xfId="0"' if hay_estilo_base else ""

    def xf(fuente_id: int, relleno_id: int, alineacion: str) -> str:
        return (
            f'<{p}xf numFmtId="0" fontId="{fuente_id}" fillId="{relleno_id}" '
            f'borderId="{borde}"{base} applyFont="1" applyFill="1" applyBorder="1" '
            f'applyAlignment="1"><{p}alignment {alineacion}/></{p}xf>'
        )

    centro = 'horizontal="center" vertical="center"'
    nuevos = {
        "encabezado": xf(fuente["encabezado"], relleno["encabezado"], centro),
        "respuesta": xf(fuente["chica"], 0, 'horizontal="left" vertical="top" wrapText="1"'),
        "estado": xf(fuente["estado"], 0, centro),
        "estado_RESPONDIDA": xf(fuente["estado"], relleno["RESPONDIDA"], centro),
        "estado_REQUIERE_SOPORTES": xf(fuente["estado"], relleno["REQUIERE_SOPORTES"], centro),
        "estado_ERROR": xf(fuente["estado"], relleno["ERROR"], centro),
        "id": xf(fuente["id"], 0, 'horizontal="center"'),
        "gestor": xf(fuente["chica"], 0, 'horizontal="left" vertical="center"'),
    }
    clones: list[str] = []
    resaltado: dict[int, int] = {}
    for s in sorted(para_resaltar):
        if s >= len(originales):
            raise _NoSeAnotaEnSitio(
                f"una celda usa el estilo {s} y el archivo trae {len(originales)}"
            )
        original = originales[s]
        apertura = re.match(rf"<{p}xf\b[^>]*>", original).group(0)
        nueva = _con_atributos(
            apertura,
            {
                "fontId": str(fuente["resalto"]),
                "fillId": str(relleno["resalto"]),
                "applyFont": "1",
                "applyFill": "1",
            },
        )
        resaltado[s] = len(originales) + len(nuevos) + len(clones)
        clones.append(nueva + original[len(apertura) :])
    xml, x0 = _agregar_al_final(xml, p, "cellXfs", "xf", list(nuevos.values()) + clones)
    if x0 != len(originales):
        raise _NoSeAnotaEnSitio("no cuadran los estilos de celda de styles.xml")
    estilo = {n: x0 + i for i, n in enumerate(nuevos)}
    return xml, estilo, resaltado


def _ultima_columna(sheet_data: str, xml: str, p: str) -> int:
    """La última columna con algo, como la cuenta openpyxl (max_column):
    celdas y celdas combinadas."""
    refs = re.findall(rf'<{p}c\b[^>]*?\br="([A-Z]{{1,3}})\d+"', sheet_data)
    if len(refs) != len(re.findall(rf"<{p}c\b", sheet_data)):
        raise _NoSeAnotaEnSitio("hay celdas sin referencia (r=…)")
    columnas = {column_index_from_string(c) for c in set(refs)}
    for _ini, fin in re.findall(rf'<{p}mergeCell\b[^>]*\bref="([A-Z]+\d+):([A-Z]+)\d+"', xml):
        columnas.add(column_index_from_string(fin))
    return max(columnas) if columnas else 1


def _estilo_de_la_celda(fila_xml: str, p: str, ref: str) -> int:
    m = re.search(rf'<{p}c\b[^>]*?\br="{ref}"[^>]*?/?>', fila_xml)
    if not m:
        return -1
    s = re.search(r'\ss="(\d+)"', m.group(0))
    return int(s.group(1)) if s else 0


def _con_anchos(xml: str, p: str, anchos: dict[int, float]) -> str:
    """Los anchos de las columnas nuevas, sin pisar los que ya define el archivo."""
    m = re.search(rf"<{p}cols\b[^>]*>(.*?)</{p}cols>", xml, re.S)
    if m is None and re.search(rf"<{p}cols\b", xml):
        raise _NoSeAnotaEnSitio("<cols> vacío")
    actuales = []
    if m:
        piezas = re.findall(rf"<{p}col\b[^>]*?(?:/>|>.*?</{p}col>)", m.group(1), re.S)
        if re.sub(rf"<{p}col\b[^>]*?(?:/>|>.*?</{p}col>)", "", m.group(1), flags=re.S).strip():
            raise _NoSeAnotaEnSitio("<cols> con algo que no es <col>")
        for pieza in piezas:
            mi = re.search(r'\smin="(\d+)"', pieza)
            ma = re.search(r'\smax="(\d+)"', pieza)
            if not mi or not ma:
                raise _NoSeAnotaEnSitio("<col> sin min o max")
            actuales.append((int(mi.group(1)), int(ma.group(1)), pieza))
    nuevas = [
        (c, c, f'<{p}col min="{c}" max="{c}" width="{w}" customWidth="1"/>')
        for c, w in sorted(anchos.items())
        if not any(a <= c <= b for a, b, _ in actuales)
    ]
    if not nuevas:
        return xml
    todas = "".join(pieza for *_, pieza in sorted(actuales + nuevas, key=lambda t: t[0]))
    if m:
        return xml[: m.start(1)] + todas + xml[m.end(1) :]
    i = xml.find(f"<{p}sheetData")
    return xml[:i] + f"<{p}cols>{todas}</{p}cols>" + xml[i:]


def _anotar_hoja(
    xml: str,
    p: str,
    hoja: dict,
    estilo: dict,
    resaltado: dict[int, int],
    respuestas_por_clave: dict[tuple[str, str], dict],
    primera_por_factura: dict[str, dict],
    gestor_norm: str,
) -> str:
    """El XML de una hoja de recepción con las cuatro columnas nuevas."""
    ini = xml.find(f"<{p}sheetData>")
    fin = xml.find(f"</{p}sheetData>")
    if ini < 0 or fin < ini:
        raise _NoSeAnotaEnSitio(f"la hoja {hoja['nombre']} no tiene renglones")
    ini += len(f"<{p}sheetData>")
    datos = xml[ini:fin]

    col_existentes = _ultima_columna(datos, xml, p)
    cols = [col_existentes + i for i in range(1, 5)]
    letras = [get_column_letter(c) for c in cols]

    idx = hoja["idx"]
    col_factura_idx = idx["factura"]
    col_consec_idx = idx.get("consecutivo_dgh")
    col_gestor_idx = idx.get("gestor")

    nuevas: dict[int, str] = {
        hoja["fila_h"]: "".join(
            _celda_texto(p, f"{letra}{hoja['fila_h']}", estilo["encabezado"], titulo)
            for letra, titulo in zip(
                letras,
                (_NUEVA_COL_RESPUESTA, _NUEVA_COL_ESTADO, _NUEVA_COL_GLOSA_ID, _NUEVA_COL_GESTOR),
            )
        )
    }
    resaltar: dict[int, str] = {}
    for num, valores in hoja["filas"]:
        valores = valores[:col_existentes]
        factura_val = valores[col_factura_idx] if col_factura_idx < len(valores) else None
        consec_val = (
            valores[col_consec_idx]
            if col_consec_idx is not None and col_consec_idx < len(valores)
            else None
        )
        anotacion = _respuesta_de_la_fila(
            factura_val, consec_val, respuestas_por_clave, primera_por_factura
        )
        if anotacion is None:
            continue
        dictamen, estado, glosa_id, gestor_asignado = anotacion
        clave_relleno = _relleno_del_estado(estado)
        nuevas[num] = (
            _celda_texto(p, f"{letras[0]}{num}", estilo["respuesta"], dictamen)
            + _celda_texto(
                p,
                f"{letras[1]}{num}",
                estilo[f"estado_{clave_relleno}" if clave_relleno else "estado"],
                estado,
            )
            + _celda_valor(p, f"{letras[2]}{num}", estilo["id"], glosa_id)
            + _celda_texto(p, f"{letras[3]}{num}", estilo["gestor"], gestor_asignado)
        )
        if (
            col_gestor_idx is not None
            and col_gestor_idx < len(valores)
            and _es_el_gestor(valores[col_gestor_idx], gestor_norm)
        ):
            resaltar[num] = f"{get_column_letter(col_gestor_idx + 1)}{num}"

    vistas: set[int] = set()

    def _fila(m: re.Match) -> str:
        atributos = m.group(1)
        r = re.search(r'\sr="(\d+)"', atributos)
        if not r:
            raise _NoSeAnotaEnSitio("hay renglones sin número (r=…)")
        num = int(r.group(1))
        if num not in nuevas and num not in resaltar:
            return m.group(0)
        vistas.add(num)
        contenido = m.group(3) or ""
        ref = resaltar.get(num)
        if ref:
            s = _estilo_de_la_celda(contenido, p, ref)
            contenido = re.sub(
                rf'<{p}c\b[^>]*?\br="{ref}"[^>]*?/?>',
                lambda c: _con_atributos(c.group(0), {"s": str(resaltado[s])}),
                contenido,
                count=1,
            )
        # «spans» es solo una pista de qué columnas usa el renglón; con
        # columnas nuevas quedaría corta, y es opcional: se quita.
        atributos = re.sub(r'\sspans="[^"]*"', "", atributos)
        return f"<{p}row{atributos}>{contenido}{nuevas.get(num, '')}</{p}row>"

    datos = re.sub(rf"<{p}row\b([^>]*?)(/>|>(.*?)</{p}row>)", _fila, datos, flags=re.S)
    if vistas != set(nuevas) | set(resaltar):
        raise _NoSeAnotaEnSitio(f"la hoja {hoja['nombre']} no trae todos sus renglones en el XML")
    xml = xml[:ini] + datos + xml[fin:]

    ultima = letras[-1]
    xml = re.sub(
        rf'(<{p}dimension\b[^>]*\bref="[A-Z]+\d+:)([A-Z]+)(\d+")',
        lambda d: (
            d.group(1)
            + (ultima if column_index_from_string(d.group(2)) < cols[-1] else d.group(2))
            + d.group(3)
        ),
        xml,
        count=1,
    )
    return _con_anchos(xml, p, dict(zip(cols, (80, 22, 10, 30))))


def _anotar_en_sitio(
    contenido_original: bytes,
    respuestas_por_clave: dict[tuple[str, str], dict],
    gestor_destacar: Optional[str] = None,
) -> bytes:
    """Anota las hojas de recepción sin abrir ni reescribir las demás."""
    try:
        zin = zipfile.ZipFile(BytesIO(contenido_original))
    except zipfile.BadZipFile as e:
        raise _NoSeAnotaEnSitio(f"no es un .xlsx: {e}")
    with zin:
        partes, ruta_estilos = _partes_del_libro(zin)
        hojas = _leer_hojas_de_recepcion(contenido_original)
        gestor_norm = (gestor_destacar or "").strip().upper()
        primera_por_factura = _primera_por_factura(respuestas_por_clave)

        # Primero se mira qué estilos tienen las celdas del gestor que se
        # resaltan: el resaltado se arma a partir de cada uno.
        xml_hojas: dict[str, tuple[str, str]] = {}
        para_resaltar: set[int] = set()
        for hoja in hojas:
            ruta = partes.get(hoja["nombre"])
            if not ruta:
                raise _NoSeAnotaEnSitio(f"no se encontró el XML de la hoja {hoja['nombre']}")
            xml = _texto_xml(zin.read(ruta), ruta)
            p = _prefijo(xml, "worksheet")
            xml_hojas[hoja["nombre"]] = (xml, p)
            col_gestor_idx = hoja["idx"].get("gestor")
            if gestor_norm and col_gestor_idx is not None:
                letra = get_column_letter(col_gestor_idx + 1)
                for num, valores in hoja["filas"]:
                    if col_gestor_idx < len(valores) and _es_el_gestor(
                        valores[col_gestor_idx], gestor_norm
                    ):
                        fila = re.search(
                            rf'<{p}row\b[^>]*\sr="{num}"[^>]*>(.*?)</{p}row>', xml, re.S
                        )
                        s = _estilo_de_la_celda(fila.group(1), p, f"{letra}{num}") if fila else -1
                        if s >= 0:
                            para_resaltar.add(s)

        xml_estilos, estilo, resaltado = _estilos_nuevos(
            _texto_xml(zin.read(ruta_estilos), ruta_estilos), para_resaltar
        )
        cambiados: dict[str, bytes] = {ruta_estilos: xml_estilos.encode("utf-8")}
        for hoja in hojas:
            xml, p = xml_hojas[hoja["nombre"]]
            cambiados[partes[hoja["nombre"]]] = _anotar_hoja(
                xml,
                p,
                hoja,
                estilo,
                resaltado,
                respuestas_por_clave,
                primera_por_factura,
                gestor_norm,
            ).encode("utf-8")
        for ruta, datos in cambiados.items():
            ET.fromstring(datos)  # que lo que se escribió sea XML bien formado

        out = BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
            for info in zin.infolist():
                nueva = zipfile.ZipInfo(info.filename, info.date_time)
                nueva.compress_type = zipfile.ZIP_DEFLATED
                nueva.external_attr = info.external_attr
                if info.filename in cambiados:
                    zout.writestr(nueva, cambiados[info.filename])
                    continue
                nueva.file_size = info.file_size
                with zin.open(info) as origen, zout.open(nueva, "w") as destino:
                    shutil.copyfileobj(origen, destino, 1 << 20)
    logger.info(
        f"[excel-respuesta] anotado en sitio: {len(hojas)} hoja(s) de recepción, "
        f"{len(contenido_original)} bytes"
    )
    return out.getvalue()


def construir_respuestas_por_clave(db, glosa_ids: list[int]) -> dict[tuple[str, str], dict]:
    """Consulta `GlosaRecord` por IDs y devuelve el diccionario que
    consume `generar_excel_con_respuestas`.

    Clave: (factura_upper, consecutivo_dgh_upper).
    """
    if not glosa_ids:
        return {}
    from app.models.db import GlosaRecord

    glosas = db.query(GlosaRecord).filter(GlosaRecord.id.in_(glosa_ids)).all()
    fuera: dict[tuple[str, str], dict] = {}
    for g in glosas:
        clave = (
            _normalizar_clave(g.factura),
            _normalizar_clave(g.consecutivo_dgh),
        )
        fuera[clave] = {
            "glosa_id": g.id,
            "estado": g.estado or "",
            "dictamen": g.dictamen or "",
            "modelo_ia": g.modelo_ia or "",
            # Email del usuario asignado por la importación (o el nombre
            # crudo del Excel si no hubo match) — columna GESTOR ASIGNADO.
            "gestor_asignado": g.auditor_email or g.gestor_nombre or "",
        }
    if len(fuera) < len(glosa_ids):
        logger.warning(
            f"[excel-respuesta] {len(glosa_ids) - len(fuera)} glosas de "
            f"{len(glosa_ids)} no se encontraron al construir respuestas"
        )
    return fuera
