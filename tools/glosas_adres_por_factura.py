"""glosas_adres_por_factura.py — un Excel por factura con lo que sigue glosado.

A diferencia de `dividir_detallado_por_factura.py`, este NO necesita el
detallado impreso del hospital: arma cada archivo **directamente del reporte
del ADRES**, que ya trae por ítem cuánto se reclamó, cuánto aprobaron y cuánto
quedó glosado.

Qué hace con cada factura:

  1. Deja **solo lo que sigue glosado**. Lo que el ADRES ya aprobó (glosado en
     cero) no va: eso ya está pago y no hay nada que responder.
  2. Junta los renglones repetidos. El reporte abre **una fila por cada causal**
     del mismo ítem, así que un ítem con tres causales sale tres veces. Se
     colapsa en una sola fila con las causales juntas — si no, la suma sale
     inflada al doble o al triple.
  3. **Verifica contra la cifra oficial del ADRES.** Con `--facturas` se le pasa
     el archivo de facturas del paquete (`FACTURAS PAQUETE NNNNN_NN
     FACTURAS.xlsx`) y cada archivo sale sellado con «CUADRA CON EL ADRES» o con
     el aviso de la diferencia exacta.

Lo tercero es lo importante. En el paquete 31078 el propio reporte del ADRES
**no cuadra consigo mismo en 27 de las 81 facturas** (repite renglones sin que
haya causales distintas que lo expliquen), y son justo las de más plata. Este
bot no inventa una regla para taparlo: lo dice en el archivo y en el resumen,
para que esas facturas se trabajen con el detalle bajado del portal
(Reclamaciones → Reportes Lupa al giro).

USO (Windows, desde C:\\motor-glosas\\repo):

    py tools\\glosas_adres_por_factura.py ^
        --reporte  "D:\\...\\ReporteGlosasReclamPAQUETE 31078.xlsx" ^
        --facturas "D:\\...\\FACTURAS PAQUETE 31078_81 FACTURAS.xlsx" ^
        --salida   "D:\\...\\POR_FACTURA_31078"

    REM Cada factura en su carpeta, para meterle los soportes al lado:
    ... --carpeta-por-factura

    REM Solo las que no cuadran, para revisarlas aparte:
    ... --solo-descuadradas

Después se pasan a PDF con `tools/excel_a_pdf.py`.

Requiere: py -m pip install openpyxl
"""

from __future__ import annotations

import argparse
import csv
import logging
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _dinero import a_numero  # noqa: E402
from ajustar_detallado_glosas import normalizar_factura  # noqa: E402
from preauditar_glosas_adres import (  # noqa: E402
    FilaMacro,
    _moneda,
    leer_reporte,
)

logger = logging.getLogger("glosas_adres_por_factura")

# Cuánto se permite de diferencia contra la cifra oficial antes de gritar. El
# ADRES maneja centavos, así que un peso es ruido de redondeo.
TOLERANCIA = 1.0

ENCABEZADOS = [
    "CONSECUTIVO",
    "TIPO",
    "CÓDIGO",
    "DESCRIPCIÓN DEL SERVICIO",
    "CANT. RECLAMADA",
    "VR. RECLAMADO",
    "CANT. APROBADA",
    "VR. APROBADO",
    "VR. GLOSADO",
    "CAUSAL(ES)",
    "OBSERVACIÓN DEL ADRES",
]


@dataclass
class ItemGlosado:
    """Un ítem de la factura que sigue glosado, con todas sus causales."""

    fila: FilaMacro
    causales: list[str] = field(default_factory=list)
    anotaciones: list[str] = field(default_factory=list)

    @property
    def valor_glosado(self) -> float:
        return self.fila.valor_glosado or 0.0


@dataclass
class ResultadoFactura:
    factura: str
    clave: str
    items: list[ItemGlosado]
    filas_reporte: int
    oficial: float | None = None

    @property
    def suma(self) -> float:
        return round(sum(i.valor_glosado for i in self.items), 2)

    @property
    def cuadra(self) -> bool | None:
        """None = no se pudo verificar (no se pasó el archivo oficial)."""
        if self.oficial is None:
            return None
        return abs(self.suma - self.oficial) < TOLERANCIA

    @property
    def diferencia(self) -> float:
        return round((self.oficial or 0) - self.suma, 2)


def _contenido(f: FilaMacro) -> tuple:
    """Lo que identifica al ítem, sin la causal ni la anotación."""
    return (
        str(f.consecutivo or ""),
        (f.tipo_elemento or "").strip(),
        (f.codigo or "").strip(),
        (f.descripcion or "").strip(),
        round(f.cant_reclamada or 0, 4),
        round(f.valor_reclamado or 0, 2),
        round(f.cant_aprobada or 0, 4),
        round(f.valor_aprobado or 0, 2),
        round(f.valor_glosado or 0, 2),
    )


def bloques_de_item(filas: list[FilaMacro]):
    """Recorre el reporte agrupando los renglones que son el MISMO ítem.

    El reporte del ADRES abre **una fila por cada causal**. Renglones seguidos
    con el mismo contenido pero causal distinta son un solo ítem; si repiten la
    misma causal son ítems de verdad (una factura puede traer el mismo
    medicamento cargado varias veces) y se respetan.

    Devuelve, por cada bloque: `(filas del bloque, cuántos ítems reales son,
    causales distintas, anotaciones distintas)`.
    """
    i = 0
    while i < len(filas):
        j = i
        while j < len(filas) and _contenido(filas[j]) == _contenido(filas[i]):
            j += 1
        bloque = filas[i:j]
        causales: list[str] = []
        anotaciones: list[str] = []
        for f in bloque:
            texto = (f.descripcion_glosa or "").strip()
            if texto and texto not in causales:
                causales.append(texto)
            nota = (f.anotacion or "").strip()
            if nota and nota not in anotaciones:
                anotaciones.append(nota)
        distintas = len(causales) or 1
        # Tantos ítems reales como veces se repite el ciclo completo de causales.
        reales = len(bloque) // distintas if len(bloque) % distintas == 0 else len(bloque)
        yield bloque, max(reales, 1), causales, anotaciones
        i = j


def marcar_conteo(filas: list[FilaMacro]) -> list[bool]:
    """Para cada renglón, si su valor **cuenta** o ya lo contó otro.

    Sirve para quien necesita conservar todos los renglones (la pantalla los
    muestra uno por causal, porque el gestor decide causal por causal) pero
    **no puede sumar dos veces la misma plata**.
    """
    marcas: list[bool] = []
    for bloque, reales, _causales, _anotaciones in bloques_de_item(filas):
        marcas.extend([True] * reales + [False] * (len(bloque) - reales))
    return marcas


def items_reales(causales) -> int:
    """Cuántos servicios de verdad hay detrás de unos renglones repetidos.

    El reporte del ADRES abre **un renglón por cada causal** del mismo
    servicio. Si un servicio aparece 4 veces con 2 causales —cada causal dos
    veces— son 2 servicios glosados por dos motivos cada uno.

    Es la misma cuenta que hace `bloques_de_item`, pero mirando el grupo entero
    y **sin depender de que los renglones vengan pegados uno debajo del otro**.
    Esa diferencia es todo el asunto: en el reporte del paquete 31078, factura
    HUS405985, los dos renglones del CUPS 19399 (FACTOR RH ANTI D, causales
    4308 y 3209) llegan separados por cuatro filas, así que por contigüidad no
    se detectan y el servicio —facturado una sola vez— quedaba con un tope del
    doble de lo que vale.

    **Solo se juntan renglones cuando el ciclo de causales está completo**, o
    sea cuando TODAS las causales aparecen el mismo número de veces. Si no, se
    cuentan todos los renglones y no se junta nada.

    Esto último no es un detalle. Con causales 4302, 4302, 4302 y 4308 la
    división da 4 // 2 = 2, pero la causal 4302 sola ya aparece tres veces: son
    por lo menos TRES servicios. Contar dos le recortaría al hospital la mitad
    de la plata que tiene derecho a reconocer, y sin decírselo a nadie. Ante la
    duda se cuentan todos: el tope queda más alto, nunca más bajo.
    """
    causales = [str(c or "").strip() for c in causales]
    if not causales:
        return 1
    veces: dict[str, int] = {}
    for c in causales:
        if c:
            veces[c] = veces.get(c, 0) + 1
    if not veces:  # ningún renglón trae causal: no hay con qué juntar
        return len(causales)
    repeticiones = set(veces.values())
    if len(repeticiones) != 1 or sum(veces.values()) != len(causales):
        return len(causales)  # ciclo incompleto: no se junta nada
    return max(repeticiones.pop(), 1)


def tope_del_item(glosados, causales) -> float:
    """Lo máximo que se puede aceptar de un servicio, aunque venga repetido.

    Es el valor del servicio por cuántas veces se prestó de verdad. El valor
    del servicio se toma del renglón más alto del grupo: todos los renglones
    del mismo ítem traen el mismo glosado, y si alguno viniera distinto, el
    mayor es el prudente.
    """
    glosados = [g or 0 for g in glosados]
    if not glosados:
        return 0.0
    return round(items_reales(causales) * max(glosados), 2)


def marcar_conteo_por_servicio(claves, causales) -> list[bool]:
    """Como `marcar_conteo`, pero el servicio se reconoce aunque venga salteado.

    25-11-2026. Factura HUS314460, paquete 31142: el ADRES le glosó
    $1.126.808,50 y la pantalla decía $1.168.742. El reporte trae cuatro CLENOX
    de $13.978, cada uno dos veces (causales 3107 y 4307), y los ocho renglones
    llegan regados entre las filas 31 y 72. `marcar_conteo` solo junta los
    renglones que vienen seguidos: encontró una de las cuatro parejas y contó
    tres CLENOX de más ($41.934).

    Acá el grupo es el servicio entero, con la cuenta de `items_reales`, que es
    la misma que desde el 15-09-2026 pone el tope de lo aceptado. Así el
    glosado y el aceptado salen de una sola regla.

    `claves[i]` dice de qué servicio es el renglón i y `causales[i]` cuál es su
    causal. En cada servicio cuentan los renglones de UNA causal, la del primer
    renglón que trae el reporte: son tantos como servicios de verdad. Si el
    ciclo de causales no está completo cuentan todos, como en `items_reales`:
    ante la duda el glosado queda alto, nunca bajo, y la cifra del ADRES lo
    dice.
    """
    if len(claves) != len(causales):
        raise ValueError("Cada renglón necesita su clave y su causal.")
    grupos: dict = {}
    for i, clave in enumerate(claves):
        grupos.setdefault(clave, []).append(i)
    marcas = [True] * len(claves)
    for indices in grupos.values():
        propias = [str(causales[i] or "").strip() for i in indices]
        if items_reales(propias) >= len(indices):
            continue  # cada renglón es un servicio: cuentan todos
        primera = propias[0]
        for i, causal in zip(indices, propias, strict=True):
            marcas[i] = causal == primera
    return marcas


def aceptado_sin_duplicar(renglones) -> float:
    """La plata aceptada de una factura, sin declararla dos veces al ADRES.

    **Ésta es la regla VIEJA, y se conserva a propósito**: es la que se usó
    para responder los paquetes que ya están cerrados y radicados. Volver a
    calcularlos con otra regla les cambiaría la cifra a facturas que el ADRES
    ya recibió, y el hospital quedaría con un papel que no coincide con su
    propio sistema. Para lo que todavía se está trabajando se usa
    `aceptado_topado_por_servicio`.

    `renglones` son cuádruples `(clave_item, valor_glosado, valor_aceptado,
    cuenta_valor)`. La `clave_item` junta los renglones que el reporte del
    ADRES abre por causal sobre un mismo servicio.

    Se suma lo aceptado de cada ítem y se le pone tope en lo que ese ítem
    tiene GLOSADO de verdad (la suma de sus renglones que cuentan). Con eso:

      · aceptar todo en las dos causales   → el valor del ítem, una sola vez;
      · repartir 300 y 400 entre causales  → 700, la suma;
      · aceptar solo en la que no cuenta   → 700, y no cero;
      · dos ítems iguales de verdad        → los dos, y no uno.
    """
    grupos: dict = {}
    for clave, glosado, aceptado, cuenta in renglones:
        grupos.setdefault(clave, []).append((glosado or 0, aceptado or 0, bool(cuenta)))
    total = 0.0
    for filas in grupos.values():
        aceptado = sum(a for _g, a, _c in filas)
        tope = sum(g for g, _a, c in filas if c)
        if tope <= 0:  # ningún renglón marcado: no se castiga al gestor
            tope = max(g for g, _a, _c in filas)
        total += min(aceptado, tope)
    return round(total, 2)


def aceptado_topado_por_servicio(renglones) -> float:
    """Lo mismo, pero sacando el tope de las CAUSALES en vez de la marca.

    15-09-2026. `aceptado_sin_duplicar` saca el tope de la marca `cuenta_valor`,
    que se calcula en el cargue mirando renglones **seguidos**. Cuando el
    reporte los trae salteados —el caso de la factura HUS405985— esa marca
    queda en «sí» en todas las filas, el tope sale al doble y el hospital le
    declara al ADRES un servicio que facturó una sola vez.

    Acá el tope sale de las causales del propio grupo (`tope_del_item`), que no
    dependen del orden en que el ADRES imprimió el archivo.

    `renglones` son cuádruples `(clave_item, causal, valor_glosado,
    valor_aceptado)`.

    **Solo se usa en las facturas que siguen abiertas.** Las que ya están
    cerradas conservan su cifra, que es la que se radicó.
    """
    grupos: dict = {}
    for clave, causal, glosado, aceptado in renglones:
        grupos.setdefault(clave, []).append((causal, glosado or 0, aceptado or 0))
    total = 0.0
    for filas in grupos.values():
        aceptado = sum(a for _c, _g, a in filas)
        tope = tope_del_item([g for _c, g, _a in filas], [c for c, _g, _a in filas])
        total += min(aceptado, tope) if tope > 0 else aceptado
    return round(total, 2)


def agrupar_items(filas: list[FilaMacro]) -> list[ItemGlosado]:
    """Los ítems de la factura, ya sin los renglones repetidos por causal."""
    salida: list[ItemGlosado] = []
    for bloque, reales, causales, anotaciones in bloques_de_item(filas):
        for _ in range(reales):
            salida.append(
                ItemGlosado(fila=bloque[0], causales=list(causales), anotaciones=list(anotaciones))
            )
    return salida


def leer_oficiales(ruta: Path) -> dict[str, float]:
    """Valor glosado oficial por factura, del archivo de facturas del paquete.

    Es la única cifra que manda: el reporte por ítem repite renglones y suma de
    más. Se busca la columna del glosado por su nombre, no por su posición.
    """
    import openpyxl

    wb = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
    try:
        salida: dict[str, float] = {}
        for ws in wb.worksheets:
            col_factura = col_glosado = None
            for fila in ws.iter_rows(min_row=1, max_row=12, values_only=True):
                for n, celda in enumerate(fila):
                    texto = str(celda or "").strip().upper()
                    if "GLOSADO" in texto:
                        col_glosado = n
                    elif texto in (
                        "ETIQUETAS DE FILA",
                        "NÚMERO FACTURA",
                        "NUMERO FACTURA",
                        "FACTURA",
                    ):
                        col_factura = n
                if col_factura is not None and col_glosado is not None:
                    break
            if col_factura is None or col_glosado is None:
                continue
            for fila in ws.iter_rows(values_only=True):
                if col_factura >= len(fila) or col_glosado >= len(fila):
                    continue
                nombre = str(fila[col_factura] or "").strip()
                if not nombre.upper().startswith("HUS") or nombre.upper().startswith("TOTAL"):
                    continue
                salida[normalizar_factura(nombre)] = round(a_numero(fila[col_glosado]), 2)
            if salida:
                return salida
        return salida
    finally:
        wb.close()


def escribir_factura(res: ResultadoFactura, destino: Path, paquete: str) -> None:
    """El Excel de una factura, listo para imprimir y anexar."""
    import openpyxl
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "GLOSAS"

    borde = Border(*[Side(style="thin")] * 4)
    negrilla = Font(bold=True)

    ws["A1"] = "DETALLADO DE FACTURA — GLOSAS DEL ADRES"
    ws["A1"].font = Font(bold=True, size=13)
    ws["A2"] = f"Factura: {res.factura}"
    ws["A3"] = f"Paquete: {paquete}"
    primera = res.items[0].fila if res.items else None
    if primera is not None:
        ws["A4"] = f"Radicación: {primera.radicacion or '—'}"
        ws["A5"] = f"Documento del paciente: {primera.doc_victima or '—'}"
    ws["A6"] = "Solo aparece lo que SIGUE GLOSADO. Lo que el ADRES ya aprobó no se incluye."
    ws["A6"].font = Font(italic=True, size=9)
    for celda in ("A2", "A3", "A4", "A5"):
        ws[celda].font = negrilla

    inicio = 8
    for n, titulo in enumerate(ENCABEZADOS, start=1):
        c = ws.cell(row=inicio, column=n, value=titulo)
        c.font = Font(bold=True, size=9)
        c.fill = PatternFill("solid", fgColor="D9D9D9")
        c.border = borde
        c.alignment = Alignment(wrap_text=True, vertical="center")

    fila_actual = inicio
    for item in res.items:
        fila_actual += 1
        f = item.fila
        valores = [
            f.consecutivo or "",
            f.tipo_elemento or "",
            f.codigo or "",
            f.descripcion or "",
            f.cant_reclamada or 0,
            f.valor_reclamado or 0,
            f.cant_aprobada or 0,
            f.valor_aprobado or 0,
            f.valor_glosado or 0,
            " | ".join(item.causales) or "(el reporte no dice la causal)",
            " | ".join(item.anotaciones),
        ]
        for n, valor in enumerate(valores, start=1):
            c = ws.cell(row=fila_actual, column=n, value=valor)
            c.border = borde
            c.alignment = Alignment(wrap_text=n in (4, 10, 11), vertical="top")
            if n in (6, 7, 8, 9) or (n == 5):
                c.number_format = "#,##0" if n != 5 else "0.##"

    # Total
    fila_actual += 1
    ws.cell(row=fila_actual, column=8, value="TOTAL GLOSADO").font = negrilla
    total = ws.cell(row=fila_actual, column=9, value=res.suma)
    total.font = negrilla
    total.number_format = "#,##0"
    total.border = borde

    # El sello de verificación: qué tan confiable es este archivo.
    fila_actual += 2
    if res.cuadra is True:
        ws.cell(
            row=fila_actual,
            column=1,
            value=f"VERIFICADO: cuadra con la cifra oficial del ADRES ({_moneda(res.oficial)}).",
        ).font = Font(bold=True, color="15803D")
    elif res.cuadra is False:
        ws.cell(
            row=fila_actual,
            column=1,
            value=(
                f"OJO — NO CUADRA. El ADRES dice que esta factura tiene glosado "
                f"{_moneda(res.oficial)}, pero el detalle del reporte suma {_moneda(res.suma)} "
                f"(diferencia {_moneda(abs(res.diferencia))}). El reporte repite renglones. "
                f"Baje el detalle del portal (Reclamaciones → Reportes Lupa al giro) antes de "
                f"responder esta factura."
            ),
        ).font = Font(bold=True, color="B45309")
    else:
        ws.cell(
            row=fila_actual,
            column=1,
            value="Sin verificar: no se pasó el archivo de facturas del paquete (--facturas).",
        ).font = Font(italic=True)

    sin_causal = sum(1 for i in res.items if not i.causales)
    if sin_causal:
        fila_actual += 1
        ws.cell(
            row=fila_actual,
            column=1,
            value=(
                f"{sin_causal} de {len(res.items)} renglones vienen SIN causal escrita en el "
                f"reporte. Sin la causal no se puede objetar ítem por ítem: hay que bajar el "
                f"detalle del portal."
            ),
        ).font = Font(bold=True, color="B45309")

    anchos = [11, 16, 14, 46, 9, 14, 9, 14, 14, 42, 46]
    for n, ancho in enumerate(anchos, start=1):
        ws.column_dimensions[get_column_letter(n)].width = ancho

    ws.print_area = f"A1:{get_column_letter(len(ENCABEZADOS))}{fila_actual}"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = f"{inicio}:{inicio}"

    destino.parent.mkdir(parents=True, exist_ok=True)
    wb.save(destino)


def procesar(
    reporte: Path,
    salida: Path,
    *,
    facturas: Path | None = None,
    paquete: str | None = None,
    carpeta_por_factura: bool = False,
    solo_descuadradas: bool = False,
) -> list[ResultadoFactura]:
    filas = leer_reporte(reporte, paquete=paquete)
    if not filas:
        raise ValueError("El reporte no trajo ninguna fila glosada.")
    numero = paquete or (filas[0].paquete or "").strip()

    oficiales = leer_oficiales(facturas) if facturas else {}
    if facturas and not oficiales:
        logger.warning("No se pudo leer ninguna cifra oficial de %s", facturas.name)

    por_factura: dict[str, list[FilaMacro]] = {}
    for f in filas:
        por_factura.setdefault(normalizar_factura(f.factura), []).append(f)

    resultados: list[ResultadoFactura] = []
    for clave, grupo in sorted(por_factura.items()):
        items = agrupar_items(grupo)
        res = ResultadoFactura(
            factura=grupo[0].factura,
            clave=clave,
            items=items,
            filas_reporte=len(grupo),
            oficial=oficiales.get(clave),
        )
        resultados.append(res)

    escritos = 0
    for res in resultados:
        if solo_descuadradas and res.cuadra is not False:
            continue
        nombre = f"{res.factura.strip().replace('/', '-')}.xlsx"
        destino = salida / res.factura.strip() / nombre if carpeta_por_factura else salida / nombre
        escribir_factura(res, destino, numero)
        escritos += 1

    _escribir_resumen(resultados, salida / f"RESUMEN_{numero or 'PAQUETE'}.csv")
    logger.info("%d archivo(s) escrito(s) en %s", escritos, salida)
    return resultados


def _escribir_resumen(resultados: list[ResultadoFactura], destino: Path) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    with open(destino, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(
            [
                "FACTURA",
                "FILAS_REPORTE",
                "ITEMS_GLOSADOS",
                "SUMA_DETALLE",
                "OFICIAL_ADRES",
                "DIFERENCIA",
                "CUADRA",
                "RENGLONES_SIN_CAUSAL",
            ]
        )
        for r in sorted(resultados, key=lambda x: x.factura):
            sin_causal = sum(1 for i in r.items if not i.causales)
            w.writerow(
                [
                    r.factura,
                    r.filas_reporte,
                    len(r.items),
                    f"{r.suma:.2f}",
                    "" if r.oficial is None else f"{r.oficial:.2f}",
                    "" if r.oficial is None else f"{r.diferencia:.2f}",
                    {True: "SI", False: "NO", None: "SIN VERIFICAR"}[r.cuadra],
                    sin_causal,
                ]
            )


def construir_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Un Excel por factura con lo que sigue glosado, sacado del reporte del ADRES.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("--reporte", required=True, type=Path, help="ReporteGlosasReclamPAQUETE N.xlsx")
    p.add_argument(
        "--facturas",
        type=Path,
        help="FACTURAS PAQUETE N_NN FACTURAS.xlsx — para verificar contra la cifra oficial",
    )
    p.add_argument("--salida", required=True, type=Path, help="Carpeta donde dejar los archivos")
    p.add_argument("--paquete", help="Número de paquete, si el reporte trae varios")
    p.add_argument(
        "--carpeta-por-factura",
        action="store_true",
        help="Cada factura en su propia carpeta",
    )
    p.add_argument(
        "--solo-descuadradas",
        action="store_true",
        help="Escribir solo las facturas que NO cuadran con el ADRES",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    args = construir_parser().parse_args(argv)
    try:
        resultados = procesar(
            args.reporte,
            args.salida,
            facturas=args.facturas,
            paquete=args.paquete,
            carpeta_por_factura=args.carpeta_por_factura,
            solo_descuadradas=args.solo_descuadradas,
        )
    except Exception as e:  # noqa: BLE001 - mensaje claro para el auditor
        logger.error("No se pudo procesar: %s", e)
        return 1

    cuadran = [r for r in resultados if r.cuadra is True]
    no_cuadran = [r for r in resultados if r.cuadra is False]
    sin_verificar = [r for r in resultados if r.cuadra is None]
    total_oficial = sum(r.oficial or 0 for r in resultados)

    print()
    print(f"Facturas procesadas : {len(resultados)}")
    print(f"Ítems glosados      : {sum(len(r.items) for r in resultados)}")
    if total_oficial:
        print(f"Glosado oficial     : {_moneda(total_oficial)}")
    print(f"  cuadran con el ADRES : {len(cuadran)}")
    if no_cuadran:
        print(f"  NO cuadran           : {len(no_cuadran)}  <- revisar con el detalle del portal")
        for r in sorted(no_cuadran, key=lambda x: -abs(x.diferencia))[:10]:
            print(
                f"     {r.factura:<12} oficial {_moneda(r.oficial):>14}  "
                f"detalle {_moneda(r.suma):>14}"
            )
    if sin_verificar:
        print(f"  sin verificar        : {len(sin_verificar)} (falta --facturas)")
    sin_causal = sum(1 for r in resultados for i in r.items if not i.causales)
    if sin_causal:
        print(f"Renglones sin causal escrita: {sin_causal}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
