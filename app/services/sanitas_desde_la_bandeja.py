"""SANITAS desde la Bandeja: el Excel de SANITAS se responde con lo contestado (PN-91).

Yesid, 30-11-2026, después de ver el archivo de Salud Total (PN-90): «este mismo
sistema se podria implementar con sanitas que es por correo y toca reponder el excel
que ellos envian voy a pasarle un excel de ejemplo». Ese día escogió que la columna
OBSERVACIONES_RESPUESTA_GLOSA lleve «El escrito entero» y, para ACEPTA y NO_ACEPTA,
«Le paso uno respondido». El que mandó (HUS557819, 70 renglones, SO36) dice cómo:

- ACEPTA: lo aceptado del renglón, como número (0 si no se acepta);
- NO_ACEPTA: lo glosado del renglón menos lo aceptado, como número;
- OBSERVACIONES_RESPUESTA_GLOSA: el escrito entero de su grupo, en un renglón (el
  mismo en los 70).

Cada renglón del Excel se busca en la glosa del libro de su factura con el mismo cruce
de Salud Total (`salud_total_desde_la_bandeja`): el código de glosa y la observación de
SANITAS, que llega sin espacios («SEOBJETAGLUCOSA…»).

Lo demás del Excel no se toca (PRI-26): ni un renglón, ni un valor, ni lo que ya esté
escrito en esas tres columnas. Y no sale a medias: si un renglón no tiene una respuesta
segura, el Excel no se llena y se dice cuál falta. No llama a la IA ni escribe en la
base.
"""

from __future__ import annotations

import io
import re
from typing import Any, Optional

from app.core.logging_utils import logger
from app.services import salud_total_desde_la_bandeja as base

#: Las columnas del Excel de SANITAS (hoja «Glosa», 66 columnas) que se leen o se llenan.
COLUMNAS = {
    "factura": "NUMERO DE FACTURA",
    "general": "CODIGO CONCEPTO GENERAL",
    "especifico": "CODIGO CONCEPTO ESPECIFICO",
    "aplicacion": "CODIGO CONCEPTO APLICACION",
    "valor": "VALOR GLOSADO GLOSA",
    "observacion": "OBSERVACIONES",
    "procedimiento": "NOMBRE PROCEDIMIENTO",
    "medicamento": "NOMBRE MEDICAMENTO",
    "insumo": "DESCRIPCION MEDICAMENTO E INSUMO IPS",
    "id": "ID GLOSA",
    "acepta": "ACEPTA",
    "no_acepta": "NO_ACEPTA",
    "respuesta": "OBSERVACIONES_RESPUESTA_GLOSA",
}
_OBLIGATORIAS = (
    "factura",
    "general",
    "especifico",
    "valor",
    "observacion",
    "acepta",
    "no_acepta",
    "respuesta",
)
#: El nombre con que SANITAS manda el Excel, y con el que vuelve.
NOMBRE_DEL_EXCEL = "900006037.xlsx"


class ExcelMalo(ValueError):
    """El archivo no es el Excel de glosas de SANITAS: se dice por qué."""


def es_de_sanitas(eps: Any) -> bool:
    """SANITAS EPS. COLSANITAS (medicina prepagada) es otra entidad."""
    t = str(eps or "").upper()
    return "SANITAS" in t and "COLSANITAS" not in t


def _normal(texto: Any) -> str:
    return " ".join(base._sin_tildes(str(texto or "")).upper().replace("_", " ").split())


def _la_hoja(wb):
    return next((ws for ws in wb.worksheets if _normal(ws.title) == "GLOSA"), wb.active)


def _columnas(ws) -> dict[str, int]:
    """Dónde está cada columna (1 = la A), por su nombre."""
    encabezado = {
        _normal(c.value): c.column for c in next(ws.iter_rows(min_row=1, max_row=1)) if c.value
    }
    col = {clave: encabezado.get(_normal(nombre)) for clave, nombre in COLUMNAS.items()}
    faltan = [COLUMNAS[k] for k in _OBLIGATORIAS if not col.get(k)]
    if faltan:
        raise ExcelMalo(
            "Ese Excel no es el de glosas de SANITAS (el 900006037.xlsx de la hoja «Glosa»): "
            "le faltan las columnas " + ", ".join(faltan) + "."
        )
    return col


def _codigo(general: Any, especifico: Any, aplicacion: Any) -> str:
    """«SO» + «36» (+ «01») → «SO36» o «SO3601»."""

    def parte(x: Any) -> str:
        t = str(x if x is not None else "").strip().upper()
        if re.fullmatch(r"\d+(\.0)?", t):
            t = str(int(float(t))).zfill(2)
        return t

    g, e, a = parte(general), parte(especifico), parte(aplicacion)
    return f"{g}{e}{a}" if g and e else ""


def _plata(valor: Any) -> float:
    if valor is None or valor == "":
        return 0.0
    if isinstance(valor, (int, float)):
        return float(valor)
    from app.utils.moneda import parse_valor_cop

    return float(parse_valor_cop(str(valor)) or 0)


def _numero(valor: float):
    """Como en el Excel respondido: entero si no tiene centavos."""
    redondo = round(valor)
    return int(redondo) if abs(valor - redondo) < 0.005 else round(valor, 2)


def _vacia(celda) -> bool:
    return celda.value is None or str(celda.value).strip() == ""


def facturas_del_excel(contenido: bytes) -> list[str]:
    """Los números de las facturas que trae el Excel de SANITAS («585496»), sin repetir y
    en el orden en que salen. Levanta `ExcelMalo` si no es el Excel de SANITAS.

    17-12-2026 (HUS0000585496): el 900006037.xlsx de ese día trae 56 renglones de dos
    facturas, 39 de la HUS585496 y 17 de la HUS581265. Las dos van en el mismo correo
    (`envio_de_la_respuesta.enviar_la_respuesta`)."""
    from openpyxl import load_workbook

    try:
        wb = load_workbook(io.BytesIO(contenido))
    except Exception as e:  # noqa: BLE001 — lo que no se abre se dice, no se tumba
        raise ExcelMalo(f"Ese archivo no se pudo abrir como Excel ({type(e).__name__}).") from e
    ws = _la_hoja(wb)
    col = _columnas(ws)["factura"]
    vistos: dict[str, None] = {}
    for (valor,) in ws.iter_rows(min_row=2, min_col=col, max_col=col, values_only=True):
        numero = base.numero_de_factura(str(valor or "").strip())
        if numero:
            vistos.setdefault(numero, None)
    return list(vistos)


def armar(db: Any, contenido: bytes, *, usuario: Any = None, frenar: bool = True) -> dict:
    """Llena el Excel de SANITAS con lo contestado en la Bandeja.

    Devuelve el resumen por factura (como el de Salud Total), cuántos renglones se
    llenaron y cuántos ya traían respuesta, y el Excel lleno (`excel`) si todos los
    renglones sin respuesta tienen una segura; si no, `excel` es None.

    `frenar`: un escrito que no puede salir a la entidad (NO LISTO, borrador del piloto,
    frenos de hoy) no se pone en el Excel (PN-92). Solo la prueba del correo al mismo
    buzón lo deja pasar, como el resto del envío."""
    from openpyxl import load_workbook

    from app.services import asignacion_de_facturas

    try:
        wb = load_workbook(io.BytesIO(contenido))
    except Exception as e:  # noqa: BLE001 — lo que no se abre se dice, no se tumba
        raise ExcelMalo(f"Ese archivo no se pudo abrir como Excel ({type(e).__name__}).") from e
    ws = _la_hoja(wb)
    col = _columnas(ws)

    def dato(fila, clave: str):
        c = col.get(clave)
        return fila[c - 1].value if c else None

    renglones: list[tuple[Any, base.Registro, bool]] = []
    sin_factura = 0
    for fila in ws.iter_rows(min_row=2):
        factura = str(dato(fila, "factura") or "").strip()
        valor = _plata(dato(fila, "valor"))
        if not factura:
            sin_factura += 1 if valor else 0
            continue
        procedimiento = str(dato(fila, "procedimiento") or "").strip()
        insumo = str(dato(fila, "medicamento") or dato(fila, "insumo") or "").strip()
        servicio = (
            insumo
            if insumo and "INSUMOS Y MEDICAMENTOS" in procedimiento.upper()
            else (procedimiento or insumo)
        )
        registro = base.Registro(
            fila={
                "NumeroFac": base.numero_de_factura(factura),
                "PrefijoFac": "",
                "NUMREG": str(dato(fila, "id") or ""),
                "CodMotvGlosaGeneral": str(dato(fila, "general") or "").strip().upper(),
                "CodMotvGlosaEspc": _codigo(
                    dato(fila, "general"), dato(fila, "especifico"), dato(fila, "aplicacion")
                ),
                "Observaciones": str(dato(fila, "observacion") or ""),
                "DescripcionMotivo": "",
                "NombreServicio": servicio,
                "ValorGlosaTotalxServ": valor,
            }
        )
        ya = any(not _vacia(fila[col[k] - 1]) for k in ("acepta", "no_acepta", "respuesta"))
        renglones.append((fila, registro, ya))

    por_factura: dict[str, list[tuple[Any, base.Registro, bool]]] = {}
    for item in renglones:
        por_factura.setdefault(item[1].fila["NumeroFac"], []).append(item)

    resumen: list[dict] = []
    for numero, items in por_factura.items():
        libro = base.glosa_del_libro(db, numero, es_de_sanitas)
        ajena = (
            libro is not None
            and usuario is not None
            and not asignacion_de_facturas.es_suya(usuario, libro)
        )
        por_responder = [r for _, r, ya in items if not ya]
        if libro is None or ajena:
            for r in por_responder:
                r.origen = base.SIN_RESPUESTA
                r.motivo = (
                    "la factura está asignada a otro gestor"
                    if ajena
                    else "la factura no está en la Bandeja"
                )
        else:
            try:
                del_libro = base.renglones_de_la_bandeja(db, libro)
            except Exception:  # noqa: BLE001 — una factura rota no tumba el Excel
                logger.exception(f"SANITAS: los renglones de la glosa {libro.id}")
                db.rollback()
                del_libro = []
            for r in por_responder:
                # 17-12-2026 (HUS0000581265): el renglón que en el libro quedó con otro
                # código (SO2103 en el Excel, SO0801 en DGH) se busca por el servicio y el
                # valor, y se avisa (`base._el_del_mismo_servicio_y_valor`).
                base.responder(r, del_libro, texto="entero", plantilla=False, por_el_servicio=True)
            # PN-92: con todo contestado, el escrito todavía tiene que poder salir.
            # Lo que falta renglón por renglón se dice primero, porque es más preciso.
            sin_problemas = not any(
                r.origen in (base.SIN_RESPUESTA, base.SIN_DECIDIR) for r in por_responder
            )
            if frenar and por_responder and sin_problemas:
                freno = base.el_escrito_no_sale(db, libro)
                for r in por_responder if freno else ():
                    r.origen = base.SIN_RESPUESTA
                    r.motivo = freno
        problemas = [r for r in por_responder if r.origen in (base.SIN_RESPUESTA, base.SIN_DECIDIR)]
        prefijo = str(items[0][0][col["factura"] - 1].value or "").strip()
        resumen.append(
            {
                "factura": getattr(libro, "factura", None) or prefijo,
                "numero": numero,
                "glosa_id": getattr(libro, "id", None),
                "registros": len(items),
                "valor": sum(r.valor for _, r, _ in items),
                "de_la_bandeja": sum(1 for r in por_responder if r.origen == base.DE_LA_BANDEJA),
                "ya_traian_respuesta": sum(1 for _, _, ya in items if ya),
                "aceptado": sum(r.aceptado for r in por_responder),
                # 17-12-2026 (HUS0000581265): la factura que ya trae todos sus renglones
                # respondidos (por ejemplo, con lo de DGH) está completa aunque no esté en
                # la Bandeja: va tal como vino. La que tiene algo por responder y no está
                # en la Bandeja, o es de otro gestor, ya tiene sus problemas arriba.
                "completa": not problemas,
                "problemas": [
                    {
                        "numreg": r.fila.get("NUMREG") or "",
                        "codigo": r.fila.get("CodMotvGlosaEspc") or "",
                        "servicio": (r.fila.get("NombreServicio") or "")[:120],
                        "valor": r.valor,
                        "motivo": r.motivo,
                    }
                    for r in problemas[:50]
                ],
                "cuantos_problemas": len(problemas),
                "grupos": base._grupos(por_responder),
            }
        )

    completo = bool(renglones) and all(f["completa"] for f in resumen)
    llenados = 0
    if completo:
        for fila, r, ya in renglones:
            if ya:
                continue
            fila[col["acepta"] - 1].value = _numero(r.aceptado)
            fila[col["no_acepta"] - 1].value = _numero(r.valor - r.aceptado)
            fila[col["respuesta"] - 1].value = r.observacion
            llenados += 1
    for f in resumen:
        f["incluida"] = completo and f["completa"]
    avisos = []
    if sin_factura:
        avisos.append(
            f"{sin_factura} renglón(es) con valor y sin número de factura no se tocaron "
            "(por ejemplo, un renglón de totales)."
        )
    # Lo que el gestor tiene que ver aunque el renglón tenga respuesta: el código que no es
    # el mismo en el Excel y en la Bandeja.
    for fila, r, ya in renglones:
        if r.nota and not ya:
            avisos.append(f"{str(fila[col['factura'] - 1].value or '').strip()}: {r.nota}.")
    excel: Optional[bytes] = None
    if completo:
        salida = io.BytesIO()
        wb.save(salida)
        excel = salida.getvalue()
    return {
        "facturas": resumen,
        "renglones": len(renglones),
        "llenados": llenados,
        "ya_traian_respuesta": sum(1 for _, _, ya in renglones if ya),
        "excel": excel,
        "avisos": avisos,
    }
