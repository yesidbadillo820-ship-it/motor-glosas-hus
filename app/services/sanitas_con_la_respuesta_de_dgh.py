"""SANITAS con la respuesta de DGH: el Excel de SANITAS se llena con lo contestado en DGH.

17-12-2026 (HUS0000585496). El 900006037.xlsx que mandó SANITAS ese día trae 56
renglones: 39 de la HUS585496, contestada en el motor, y 17 de la HUS581265, que no se
contestó en el motor sino en Dinámica Gerencial (trámite de objeción 198582, confirmado
el 04-12-2026). Yesid mandó el reporte de ese trámite (CRRPTRAMITEOBJECION) y dijo:
«esta es la respuesta que debe llevar esa factura».

Cada renglón del Excel se busca entre los conceptos del trámite de su factura, por el
servicio y, si el servicio no alcanza, por el código de la glosa y el valor. Se llenan
las mismas tres columnas que llena el motor con la Bandeja (`sanitas_desde_la_bandeja`):

- ACEPTA: lo aceptado en DGH (0 si no se aceptó nada);
- NO_ACEPTA: lo glosado del renglón menos lo aceptado;
- OBSERVACIONES_RESPUESTA_GLOSA: el texto de la respuesta en DGH, en un renglón.

DGH junta a veces varios renglones de SANITAS en un concepto (dos glucometrías de
$ 2.350 en uno de $ 4.700). Si todos los conceptos de ese servicio dicen lo mismo, el
renglón lleva esa respuesta. Si dicen cosas distintas y ni el valor ni el código dicen
cuál es, no se adivina: el Excel no se llena y se dice qué renglón falta. Lo aceptado
de un concepto que junta varios renglones no se reparte: si no es cero ni el total, ese
renglón queda sin llenar.

Lo que no cuadra (el código de la glosa o la plata de un servicio) no frena: se dice en
la nota del renglón, para que el gestor lo vea antes de enviar.

Lo que ya traía respuesta no se toca (PRI-26), ni las facturas que el trámite no trae.
No llama a la IA ni escribe en la base.
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass
from typing import Any, Optional

from app.services import salud_total_desde_la_bandeja as base
from app.services import sanitas_desde_la_bandeja as sn

#: Las columnas del reporte del trámite de objeción de DGH (CRRPTRAMITEOBJECION).
COLUMNAS_DGH = {
    "factura": "RecepcionObjecion.FacturaCartera.Factura",
    "codigo": "ListadoConceptos.DetalleRecepcionObjecion.ConceptoObjecion.Codigo",
    "respuesta": "ListadoConceptos.ConceptoObjecion.Codigo",
    "servicio": "ListadoConceptos.DetalleRecepcionObjecion.ServicioProductoFactura.Descripcion",
    "valor": "ListadoConceptos.DetalleRecepcionObjecion.ValorObjecion",
    "aceptado": "ListadoConceptos.ValorAceptado",
    "texto": "ListadoConceptos.Observaciones",
    "tramite": "Consecutivo",
    "estado": "EstadoActual",
}
_OBLIGATORIAS_DGH = ("factura", "codigo", "respuesta", "servicio", "valor", "aceptado", "texto")
#: Diferencia de plata que se da por igual (centavos de redondeo).
_CENTAVOS = 0.5


class TramiteMalo(ValueError):
    """El archivo no es el reporte del trámite de objeción de DGH: se dice por qué."""


@dataclass
class Concepto:
    """Un concepto del trámite de objeción de DGH, con su respuesta."""

    factura: str
    numero: str
    codigo: str
    respuesta: str
    servicio: str
    valor: float
    aceptado: float
    texto: str
    tramite: str = ""
    estado: str = ""

    @property
    def lo_que_dice(self) -> tuple:
        return (self.respuesta, self.texto)


def _limpio(texto: Any) -> str:
    """El texto de DGH en un renglón: sin el «_x000d_» que deja el Excel ni espacios de
    más (lo mismo que el PDF radicable, trabajo #127)."""
    t = re.sub(r"_x000[dDaA]_", " ", str(texto or ""))
    return " ".join(t.split())


def _codigo_dgh(valor: Any) -> str:
    return re.sub(r"[^A-Z0-9]", "", str(valor or "").upper())


def _palabras(servicio: Any) -> frozenset:
    return frozenset(re.findall(r"[A-Z0-9]+", sn._normal(servicio)))


def leer_el_tramite(contenido: bytes) -> list[Concepto]:
    """Los conceptos del reporte del trámite de objeción de DGH, con su respuesta.
    Levanta `TramiteMalo` si el archivo no es ese reporte."""
    from openpyxl import load_workbook

    try:
        wb = load_workbook(io.BytesIO(contenido), read_only=True, data_only=True)
    except Exception as e:  # noqa: BLE001 — lo que no se abre se dice, no se tumba
        raise TramiteMalo(f"Ese archivo no se pudo abrir como Excel ({type(e).__name__}).") from e
    try:
        filas = wb.worksheets[0].iter_rows(values_only=True)
        encabezado = [str(v or "").strip() for v in next(filas, ())]
        col = {clave: nombre for clave, nombre in COLUMNAS_DGH.items() if nombre in encabezado}
        faltan = [COLUMNAS_DGH[k] for k in _OBLIGATORIAS_DGH if k not in col]
        if faltan:
            raise TramiteMalo(
                "Ese archivo no es el reporte del trámite de objeción de DGH "
                "(CRRPTRAMITEOBJECION): le faltan las columnas " + ", ".join(faltan) + "."
            )
        donde = {clave: encabezado.index(nombre) for clave, nombre in col.items()}
        conceptos = []
        for fila in filas:

            def dato(clave: str, fila=fila):
                i = donde.get(clave)
                return fila[i] if i is not None and i < len(fila) else None

            factura = str(dato("factura") or "").strip()
            numero = base.numero_de_factura(factura)
            if not numero or not (dato("codigo") or dato("servicio")):
                continue
            conceptos.append(
                Concepto(
                    factura=factura,
                    numero=numero,
                    codigo=_codigo_dgh(dato("codigo")),
                    respuesta=_codigo_dgh(dato("respuesta")),
                    servicio=str(dato("servicio") or "").strip(),
                    valor=sn._plata(dato("valor")),
                    aceptado=sn._plata(dato("aceptado")),
                    texto=_limpio(dato("texto")),
                    tramite=str(dato("tramite") or "").strip(),
                    estado=str(dato("estado") or "").strip(),
                )
            )
    finally:
        wb.close()
    if not conceptos:
        raise TramiteMalo("Ese reporte de DGH no trae ningún concepto con su factura.")
    return conceptos


def _del_servicio(servicio: str, conceptos: list[Concepto]) -> list[Concepto]:
    """Los conceptos del mismo servicio: las mismas palabras («GLUCOSA SEMIAUTOMATIZADA
    [GLUCOMETRIA]» y «GLUCOMETRIA GLUCOSA SEMIAUTOMATIZADA»). Si ninguno las tiene todas,
    los que contienen las palabras del otro (un nombre cortado), con tres o más."""
    propias = _palabras(servicio)
    if not propias:
        return []
    iguales = [c for c in conceptos if _palabras(c.servicio) == propias]
    if iguales:
        return iguales
    return [
        c
        for c in conceptos
        if min(len(propias), len(_palabras(c.servicio))) >= 3
        and (propias <= _palabras(c.servicio) or _palabras(c.servicio) <= propias)
    ]


def _una_respuesta(candidatos: list[Concepto], valor: float, codigo: str) -> list[Concepto]:
    """Los conceptos que dan la respuesta del renglón, si dicen todos lo mismo. Si no,
    los del mismo valor y, después, los del mismo código; si aun así no, ninguno."""
    if len({c.lo_que_dice for c in candidatos}) == 1:
        return candidatos
    for criterio in (
        lambda c: abs(c.valor - valor) <= _CENTAVOS,
        lambda c: c.codigo[:4] == codigo[:4],
    ):
        filtrados = [c for c in candidatos if criterio(c)]
        if filtrados and len({c.lo_que_dice for c in filtrados}) == 1:
            return filtrados
    return []


def _lo_aceptado(elegidos: list[Concepto], valor: float) -> Optional[float]:
    """Lo aceptado del renglón según DGH, o None si no se puede saber sin repartir."""
    if all(c.aceptado <= _CENTAVOS for c in elegidos):
        return 0.0
    if all(c.aceptado >= c.valor - _CENTAVOS for c in elegidos):
        return valor  # DGH aceptó todo lo de esos conceptos
    if len(elegidos) == 1 and abs(elegidos[0].valor - valor) <= _CENTAVOS:
        return min(elegidos[0].aceptado, valor)
    return None


def _plata_de(valor: float) -> str:
    return "$ " + f"{valor:,.0f}".replace(",", ".")


def llenar(excel: bytes, tramites: list[bytes]) -> dict:
    """Llena los renglones del Excel de SANITAS de las facturas que traen los reportes del
    trámite de DGH.

    Devuelve el resumen por factura, el detalle de cada renglón (sin datos del paciente),
    los avisos y el Excel lleno (`excel`), o None si algún renglón de esas facturas quedó
    sin una respuesta segura: no sale a medias. Levanta `sn.ExcelMalo` o `TramiteMalo`
    si un archivo no es el que debe ser."""
    from openpyxl import load_workbook

    conceptos: list[Concepto] = []
    for contenido in tramites:
        conceptos.extend(leer_el_tramite(contenido))
    por_factura: dict[str, list[Concepto]] = {}
    for c in conceptos:
        por_factura.setdefault(c.numero, []).append(c)

    try:
        wb = load_workbook(io.BytesIO(excel))
    except Exception as e:  # noqa: BLE001 — lo que no se abre se dice, no se tumba
        raise sn.ExcelMalo(f"Ese archivo no se pudo abrir como Excel ({type(e).__name__}).") from e
    ws = sn._la_hoja(wb)
    col = sn._columnas(ws)

    def dato(fila, clave: str):
        c = col.get(clave)
        return fila[c - 1].value if c else None

    renglones: list[dict] = []
    por_llenar: list[tuple[Any, float, float, str]] = []
    vistas: dict[str, dict] = {}
    for fila in ws.iter_rows(min_row=2):
        numero = base.numero_de_factura(str(dato(fila, "factura") or "").strip())
        del_tramite = por_factura.get(numero)
        if not numero or not del_tramite:
            continue
        resumen = vistas.setdefault(
            numero,
            {
                "factura": del_tramite[0].factura,
                "numero": numero,
                "tramite": del_tramite[0].tramite,
                "estado": del_tramite[0].estado,
                "renglones": 0,
                "ya_traian_respuesta": 0,
                "llenados": 0,
                "glosado": 0.0,
                "aceptado": 0.0,
                "no_aceptado": 0.0,
                "valor_en_dgh": sum(c.valor for c in del_tramite),
            },
        )
        valor = sn._plata(dato(fila, "valor"))
        resumen["renglones"] += 1
        resumen["glosado"] += valor
        if any(not sn._vacia(fila[col[k] - 1]) for k in ("acepta", "no_acepta", "respuesta")):
            resumen["ya_traian_respuesta"] += 1
            continue
        procedimiento = str(dato(fila, "procedimiento") or "").strip()
        insumo = str(dato(fila, "medicamento") or dato(fila, "insumo") or "").strip()
        servicio = (
            insumo
            if insumo and "INSUMOS Y MEDICAMENTOS" in procedimiento.upper()
            else (procedimiento or insumo)
        )
        codigo = sn._codigo(
            dato(fila, "general"), dato(fila, "especifico"), dato(fila, "aplicacion")
        )
        renglon = {
            "fila": fila[0].row,
            "id_glosa": str(dato(fila, "id") or ""),
            "factura": numero,
            "codigo": codigo,
            "servicio": servicio,
            "valor": valor,
            "codigo_dgh": "",
            "respuesta": "",
            "aceptado": None,
            "nota": "",
            "problema": "",
        }
        renglones.append(renglon)
        candidatos = _del_servicio(servicio, del_tramite)
        por_servicio = bool(candidatos)
        if not candidatos:
            candidatos = [
                c
                for c in del_tramite
                if c.codigo[:4] == codigo[:4] and abs(c.valor - valor) <= _CENTAVOS
            ]
        elegidos = _una_respuesta(candidatos, valor, codigo) if candidatos else []
        if not elegidos:
            renglon["problema"] = (
                f"el servicio sale {len(candidatos)} veces en DGH con respuestas distintas, "
                "y ni el valor ni el código dicen cuál es"
                if candidatos
                else "no está en el trámite de DGH (ni por el servicio ni por el código y el valor)"
            )
            continue
        aceptado = _lo_aceptado(elegidos, valor)
        if aceptado is None:
            renglon["problema"] = (
                "DGH aceptó una parte de un concepto que junta varios renglones: no se sabe "
                "cuánto le toca a este"
            )
            continue
        notas = []
        if not por_servicio:
            notas.append(
                f"el servicio no coincide; se tomó por el código y el valor ({elegidos[0].servicio[:60]})"
            )
        if codigo[:4] and all(c.codigo[:4] != codigo[:4] for c in elegidos):
            notas.append(
                f"el código de la glosa no coincide: SANITAS {codigo}, DGH {elegidos[0].codigo}"
            )
        renglon.update(
            codigo_dgh=elegidos[0].codigo,
            respuesta=elegidos[0].respuesta,
            aceptado=aceptado,
            nota="; ".join(notas),
        )
        por_llenar.append((fila, aceptado, valor, elegidos[0].texto))
        resumen["aceptado"] += aceptado
        resumen["no_aceptado"] += valor - aceptado

    # La plata de cada servicio: lo glosado por SANITAS contra lo objetado en DGH.
    for numero, resumen in vistas.items():
        del_tramite = por_factura[numero]
        por_servicio: dict[frozenset, list[dict]] = {}
        for r in renglones:
            if r["factura"] == numero and not r["problema"]:
                por_servicio.setdefault(_palabras(r["servicio"]), []).append(r)
        for palabras, suyos in por_servicio.items():
            en_dgh = _del_servicio(suyos[0]["servicio"], del_tramite)
            glosado = sum(r["valor"] for r in suyos)
            objetado = sum(c.valor for c in en_dgh)
            if en_dgh and abs(glosado - objetado) > _CENTAVOS:
                for r in suyos:
                    nota = (
                        f"la plata no cuadra: SANITAS glosó {_plata_de(glosado)} en este "
                        f"servicio y DGH tiene {_plata_de(objetado)}"
                    )
                    r["nota"] = f"{r['nota']}; {nota}" if r["nota"] else nota

    problemas = [r for r in renglones if r["problema"]]
    avisos = []
    for numero, del_tramite in por_factura.items():
        if numero not in vistas:
            avisos.append(
                f"El trámite de DGH de la {del_tramite[0].factura} no tiene renglones en este "
                "Excel: no se tocó nada de esa factura."
            )
    for resumen in vistas.values():
        if resumen["estado"] and resumen["estado"].upper() != "CONFIRMADO":
            avisos.append(
                f"El trámite {resumen['tramite']} de la {resumen['factura']} está "
                f"«{resumen['estado']}» en DGH, no «Confirmado»."
            )
        if abs(resumen["glosado"] - resumen["valor_en_dgh"]) > _CENTAVOS:
            avisos.append(
                f"La {resumen['factura']}: SANITAS glosó {_plata_de(resumen['glosado'])} en "
                f"este Excel y el trámite de DGH tiene {_plata_de(resumen['valor_en_dgh'])}. "
                "NO_ACEPTA lleva lo glosado de cada renglón del Excel."
            )

    salida: Optional[bytes] = None
    if por_llenar and not problemas:
        for fila, aceptado, valor, texto in por_llenar:
            fila[col["acepta"] - 1].value = sn._numero(aceptado)
            fila[col["no_acepta"] - 1].value = sn._numero(valor - aceptado)
            fila[col["respuesta"] - 1].value = texto
            vistas[base.numero_de_factura(str(dato(fila, "factura") or ""))]["llenados"] += 1
        bolsa = io.BytesIO()
        wb.save(bolsa)
        salida = bolsa.getvalue()
    return {
        "facturas": list(vistas.values()),
        "renglones": renglones,
        "problemas": problemas,
        "avisos": avisos,
        "llenados": len(por_llenar) if salida is not None else 0,
        "excel": salida,
    }
