"""Los errores que el motor no traduce, dichos en palabras del auditor.

24-10-2026, inventario con evidencia (mensajes de error). Dos agujeros:

1. Cuando el motor rechazaba un dato (un texto más largo de lo permitido, un
   campo que faltaba), FastAPI contestaba 422 con el detalle como una LISTA en
   inglés («String should have at most 4000 characters…»). La pantalla espera
   un texto y mostraba «Error · [object Object]»: el auditor no sabía qué
   corregir ni si se había guardado (no se había guardado). Pasó en la
   respuesta en lote de ADRES con el texto largo de ADRES SIA.
2. Un error no previsto salía como «Internal Server Error» en texto plano, y la
   pantalla, que lee JSON, decía «Failed to execute 'json' on 'Response'…»: el
   auditor creía que era la red y repetía la acción.

Los manejadores de app/main.py usan estas funciones. El detalle técnico se queda
en el registro del motor; a la pantalla solo va lo que sirve para actuar.
"""

from __future__ import annotations

import re
from typing import Any

from app.core.tz import ahora_bogota

# Cómo se llaman en pantalla los campos que más se rechazan. Lo demás se
# muestra con su nombre, sin guiones bajos.
NOMBRE_DEL_CAMPO = {
    "eps": "EPS / Entidad pagadora",
    "etapa": "Etapa",
    "tabla_excel": "Texto de la glosa",
    "fecha_radicacion": "F. Radicación",
    "fecha_recepcion": "F. Recepción",
    "numero_factura": "N° Factura",
    "numero_radicado": "N° de radicado",
    "valor_aceptado": "Valor aceptado",
    "valor_objetado": "Valor objetado",
    "tono": "Tono",
    "observacion_tecnico": "Observación",
    "glosa_ids": "Glosas escogidas",
    # 11-11-2026: las casillas de «Tarifas y normas» y de la malla.
    "pct": "% contractual",
    "q": "Lo que se busca",
    "anio": "Año",
    "pregunta": "Pregunta",
    "fecha": "Fecha",
    "pagador": "Pagador",
    # 11-11-2026: el año y el mes del informe ejecutivo, y las ventanas de
    # los informes. «month» y «year» salían así, en inglés.
    "year": "Año",
    "month": "Mes",
    "meses": "Meses",
    "dias": "Días",
}

_RESPALDO = "El motor no aceptó los datos enviados. Revise los campos y vuelva a intentar."


def _campo(loc: Any) -> str:
    """El nombre del campo tal como lo conoce el motor («valor_objetado»)."""
    partes = [p for p in (loc or ()) if p not in ("body", "query", "path", "header", "form")]
    return next((str(p) for p in reversed(partes) if not isinstance(p, int)), "")


def _nombre(loc: Any) -> str:
    campo = _campo(loc)
    if not campo:
        return "un dato"
    return NOMBRE_DEL_CAMPO.get(campo, campo.replace("_", " "))


def _sin_decimales_de_sobra(valor: Any) -> str:
    """200.0 → «200». El tope de un porcentaje no se escribe «200.0»."""
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    return str(valor)


def texto_de_validacion(errores: list[dict]) -> str:
    """Los errores de validación de FastAPI/Pydantic, en un texto en español."""
    partes: list[str] = []
    for err in errores or []:
        tipo = str(err.get("type") or "")
        campo = _nombre(err.get("loc"))
        ctx = err.get("ctx") or {}
        if tipo == "missing":
            partes.append(f"Falta el dato «{campo}».")
        elif tipo == "string_too_long":
            partes.append(
                f"«{campo}» es muy largo: máximo {ctx.get('max_length', '?')} caracteres."
            )
        elif tipo == "string_too_short":
            partes.append(f"«{campo}» está vacío o es muy corto.")
        elif tipo == "too_long":
            partes.append(f"«{campo}» trae demasiados: máximo {ctx.get('max_length', '?')}.")
        elif tipo in ("float_parsing", "int_parsing", "decimal_parsing", "float_type", "int_type"):
            # 11-11-2026: «en pesos» solo en lo que es plata. Con el mes del
            # informe ejecutivo escrito en letras contestaba «Month debe ser un
            # número (en pesos, sin puntos de miles)».
            pista = (
                " (en pesos, sin puntos de miles)"
                if _campo(err.get("loc")).startswith("valor")
                else ""
            )
            partes.append(f"«{campo}» debe ser un número{pista}.")
        elif tipo in ("date_parsing", "date_from_datetime_parsing", "datetime_parsing"):
            partes.append(f"«{campo}» debe ser una fecha (AAAA-MM-DD).")
        elif tipo == "value_error":
            # Los que escribimos nosotros ya van en español.
            partes.append(re.sub(r"^Value error,\s*", "", str(err.get("msg") or "")).strip())
        # 11-11-2026. Un porcentaje de 5.000 en el liquidador contestaba
        # «Revise «pct»»: ni decía qué casilla ni cuál era el tope.
        elif tipo in ("greater_than_equal", "greater_than"):
            tope = _sin_decimales_de_sobra(ctx.get("ge", ctx.get("gt", "?")))
            partes.append(f"«{campo}» es muy bajo: lo mínimo es {tope}.")
        elif tipo in ("less_than_equal", "less_than"):
            tope = _sin_decimales_de_sobra(ctx.get("le", ctx.get("lt", "?")))
            partes.append(f"«{campo}» es muy alto: lo máximo es {tope}.")
        else:
            partes.append(f"Revise «{campo}».")
    return " ".join(dict.fromkeys(p for p in partes if p)) or _RESPALDO


def texto_de_error_inesperado(metodo: str, ruta: str) -> str:
    """Lo que ve el auditor cuando el motor falla sin explicación."""
    hora = ahora_bogota().strftime("%d-%m-%Y %H:%M:%S")
    return (
        "El motor tuvo un error inesperado y no terminó lo que pidió. Antes de "
        "repetirlo, revise si quedó hecho. Si vuelve a pasar, mande al chat un "
        f"pantallazo de este aviso (hora del error: {hora}, {metodo} {ruta})."
    )


# El servidor del hospital no contestó: el motor está bien, lo que falla es de
# lo que depende. Es un 4xx a propósito: con un 5xx la página nueva muestra un
# aviso genérico, y con 502/503 la vieja cree que el motor se está reiniciando
# y reintenta el análisis durante tres minutos.
CODIGO_SIN_SERVIDOR = 424


def respuesta_de_error_no_previsto(metodo: str, ruta: str, exc: BaseException) -> tuple[int, str]:
    """(código, texto para la pantalla) de un error que ninguna ruta atajó.

    18-11-2026. El PC del motor perdió la entrada a `\\\\Prime` y «Soportes»
    contestó «El motor tuvo un error inesperado»: nada le decía al auditor que
    el daño era del servidor de archivos y no de lo que él hizo. Si lo que
    falló es una carpeta o un archivo de un servidor de la red, se dice eso, con
    lo que contestó Windows. Todo lo demás sigue como «error inesperado».
    """
    from app.core.carpetas_del_servidor import aviso_de

    aviso = aviso_de(exc)
    if not aviso:
        return 500, texto_de_error_inesperado(metodo, ruta)
    hora = ahora_bogota().strftime("%d-%m-%Y %H:%M:%S")
    return CODIGO_SIN_SERVIDOR, f"{aviso} (Hora: {hora}, {metodo} {ruta}.)"
