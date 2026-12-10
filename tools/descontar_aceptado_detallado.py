"""descontar_aceptado_detallado.py — le quita al detallado lo que se aceptó.

Después de que el equipo responde las glosas en la macro, algunas quedan como
**SE ACEPTA** con un **VALOR ACEPTADO**: esa plata el hospital ya no la reclama.
Este bot la descuenta del detallado de la factura y vuelve a cuadrar los totales.

Ejemplo real (factura HUS352890 del paquete 31068):

    ANTES    39145 CONSULTA DE URGENCIAS   1,00   $85.800   →  VR ENT $85.800
             FMQ0046 VENDA DE GASA         5,00    $9.400   →  VR ENT $47.000
             SUBTOTAL $132.800

    En la macro, la consulta quedó SE ACEPTA con VALOR ACEPTADO $2.400.

    DESPUÉS  39145 CONSULTA DE URGENCIAS   1,00   $83.400   →  VR ENT $83.400
             FMQ0046 VENDA DE GASA         5,00    $9.400   →  VR ENT $47.000
             SUBTOTAL $130.400

Se recalculan el VR UNIT, el subtotal, el total de la orden y el total en
letras. El formato del detallado no se toca: celdas combinadas, anchos, bordes
y formato de moneda quedan igual.

**El cruce no es por código a secas.** El detallado usa el código del hospital
(`FMQ0046`) y la macro el del ADRES (`2016DM-0000315-R2`), así que se reusa el
mismo motor de rondas del ajustador: código → descripción → cantidad+valor →
valor, con emparejamiento único. Lo que no cruza se informa, no se adivina.

USO (Windows, desde C:\\motor-glosas\\repo):

    py tools\\descontar_aceptado_detallado.py ^
        --detallados "D:\\...\\EXCEL_POR_FACTURA" ^
        --macro      "D:\\...\\RTA GLOSA ADRES PAQ 31068 - ok ok.xlsx" ^
        --salida     "D:\\...\\POR_FACTURA_SIN_ACEPTADO" ^
        --bitacora   "D:\\...\\DESCUENTOS_31068.csv"

Requiere: py -m pip install openpyxl
"""

from __future__ import annotations

import argparse
import csv
import glob
import logging
import re
import sys
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _dinero import a_texto  # noqa: E402
from ajustar_detallado_glosas import (  # noqa: E402
    FilaGlosa,
    IndiceHoja,
    ItemReporte,
    _abrir_libro,
    _celdas_numericas,
    _norm,
    _norm_codigo,
    _norm_desc,
    hoja_de_la_macro,
    _parse_valor,
    detectar_estructura,
    emparejar,
    leer_bloques,
    normalizar_factura,
    recalcular_totales,
    segmentar_facturas,
)

logger = logging.getLogger("descontar_aceptado")

# Columnas de la macro (1-based), en el orden fijo que espera el VBA.
COL_FACTURA = 3
COL_CANT_RECLAMADA = 5
COL_VALOR_RECLAMADO = 6
COL_CANT_APROBADA = 7
COL_VALOR_APROBADO = 8
COL_VALOR_GLOSADO = 9
COL_TIPO_ELEMENTO = 12
COL_COD_ELEMENTO = 13
COL_DESC_ELEMENTO = 14
COL_DESC_GLOSA = 15
COL_DESC_ANOTACION = 16
COL_OBSERVACION = 19
COL_VALOR_ACEPTADO = 23


@dataclass
class Descuento:
    """Lo que se le quitó a un ítem del detallado."""

    factura: str
    codigo: str
    nombre: str
    vr_ent_antes: float
    aceptado: float
    vr_ent_despues: float
    cruce: str
    causales: str = ""


@dataclass
class ResultadoFactura:
    factura: str
    archivo: str
    estado: str  # AJUSTADA | SIN_ACEPTADO | SIN_ESTRUCTURA | SIN_MACRO
    subtotal_antes: float = 0.0
    subtotal_despues: float = 0.0
    aceptado_macro: float = 0.0
    descuentos: list[Descuento] = field(default_factory=list)
    # El ítem del detallado al que corresponde cada descuento, en el mismo
    # orden: hace falta para saber si cuenta o no para el subtotal.
    items_tocados: list = field(default_factory=list)
    sin_cruzar: list[str] = field(default_factory=list)
    observacion: str = ""

    @property
    def descontado(self) -> float:
        return round(self.subtotal_antes - self.subtotal_despues, 2)


# Qué tan parecidas tienen que ser dos descripciones para cruzarlas de última.
UMBRAL_PARECIDO = 0.92

# Lo que el equipo escribe en la columna OBSERVACION cuando NO acepta.
RESPUESTAS_QUE_NO_ACEPTAN = ("OBJETA", "SUBSANA")


def leer_aceptados(ruta: Path) -> tuple[dict[str, list[FilaGlosa]], dict[str, list[str]]]:
    """(filas con VALOR ACEPTADO por factura, filas descartadas por factura).

    Solo se descuentan las filas que el hospital de verdad dejó de reclamar.
    Se descarta —y se avisa— una fila cuando:

    * dice **SE OBJETA** o **SE SUBSANA** en la observación. Esas se siguen
      reclamando completas, así que no pueden tocar el detallado. Si además
      trae un valor aceptado, la macro se está contradiciendo y el auditor
      tiene que verlo.
    * el valor aceptado es **mayor que el valor reclamado** de esa misma fila.
      Eso es imposible: no se puede aceptar más de lo que se cobró. Pasa cuando
      la columna del Excel quedó corrida y el valor pertenece a otra fila.

    El caso que lo enseñó es la HUS396996 del paquete 31068: una fila marcada
    SE OBJETA traía $758.700 aceptados sobre un servicio de $73.500 —la columna
    estaba corrida un renglón— y el bot borró del detallado una radiografía que
    el hospital sigue reclamando.
    """
    wb = _abrir_libro(ruta, solo_datos=True, solo_lectura=True)
    try:
        ws = hoja_de_la_macro(wb, COL_FACTURA)
        salida: dict[str, list[FilaGlosa]] = {}
        descartes: dict[str, list[str]] = {}
        for n_fila, fila in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            if len(fila) < COL_VALOR_ACEPTADO:
                continue
            factura = str(fila[COL_FACTURA - 1] or "").strip()
            if not factura.upper().startswith("HUS"):
                continue
            aceptado = _parse_valor(fila[COL_VALOR_ACEPTADO - 1])
            if aceptado <= 0:
                continue
            clave = normalizar_factura(factura)
            codigo = str(fila[COL_COD_ELEMENTO - 1] or "").strip()
            descripcion = str(fila[COL_DESC_ELEMENTO - 1] or "").strip()
            reclamado = _parse_valor(fila[COL_VALOR_RECLAMADO - 1])
            observacion = _norm(str(fila[COL_OBSERVACION - 1] or ""))

            if any(m in observacion for m in RESPUESTAS_QUE_NO_ACEPTAN):
                descartes.setdefault(clave, []).append(
                    f"OJO CON LA MACRO (fila {n_fila}): {codigo} {descripcion[:40]} dice "
                    f'"{observacion[:20]}" y aun así trae ${aceptado:,.0f} aceptados. '
                    f"No se descontó: ese servicio se sigue reclamando."
                )
                continue
            if reclamado > 0 and aceptado > reclamado + 0.01:
                descartes.setdefault(clave, []).append(
                    f"OJO CON LA MACRO (fila {n_fila}): {codigo} {descripcion[:40]} tiene "
                    f"${aceptado:,.0f} aceptados sobre ${reclamado:,.0f} reclamados. "
                    f"No se puede aceptar más de lo cobrado; no se descontó."
                )
                continue

            salida.setdefault(clave, []).append(
                FilaGlosa(
                    factura=factura,
                    codigo=codigo,
                    descripcion=descripcion,
                    tipo_elemento=str(fila[COL_TIPO_ELEMENTO - 1] or "").strip(),
                    cant_reclamada=_parse_valor(fila[COL_CANT_RECLAMADA - 1]),
                    valor_reclamado=reclamado,
                    cant_aprobada=_parse_valor(fila[COL_CANT_APROBADA - 1]),
                    valor_aprobado=_parse_valor(fila[COL_VALOR_APROBADO - 1]),
                    # Acá va el ACEPTADO, no el glosado: es lo que se descuenta.
                    valor_glosado=aceptado,
                    descripcion_glosa=str(fila[COL_DESC_GLOSA - 1] or "").strip(),
                    anotacion=str(fila[COL_DESC_ANOTACION - 1] or "").strip(),
                )
            )
        return salida, descartes
    finally:
        wb.close()


def _subtotal_de_la_hoja(idx: IndiceHoja, est) -> float:
    """El VALOR SUBTOTAL que ya trae el archivo. Es el bueno: no se recalcula."""
    numeros = _celdas_numericas(idx.celdas(est.fila_subtotal))
    return round(_parse_valor(numeros[-1].valor), 2) if numeros else 0.0


def _contador_de_items(idx: IndiceHoja, est) -> int | None:
    """La casilla de 'cuántos servicios' de la fila del subtotal, si existe.

    En esa fila hay dos números: la cantidad de ítems y el importe. El importe
    es el último. Se devuelve el otro tal cual, para volver a escribirlo igual.
    """
    numeros = _celdas_numericas(idx.celdas(est.fila_subtotal))
    return int(_parse_valor(numeros[-2].valor)) if len(numeros) > 1 else None


def _cuentan_por_bloque(items: list) -> list[bool]:
    """Qué renglones suman al subtotal, decidido bloque por bloque.

    Una cirugía se imprime así: un renglón CON consecutivo (el procedimiento,
    con su valor total) y debajo, SIN consecutivo, el desglose de ese valor —
    cirujano, anestesiólogo, ayudantía, derechos de sala, materiales—. Ese
    desglose **no vuelve a sumar**: ya está dentro del procedimiento.

    Pero cuando al paciente le hicieron VARIAS cirugías, debajo del mismo
    procedimiento se imprimen los honorarios de todas, y los de la segunda en
    adelante **sí suman**, porque no están dentro de ningún renglón.

    Se resuelve acumulando: los primeros renglones sin consecutivo se van
    sumando hasta completar exactamente el valor del procedimiento que tienen
    encima —ese es su desglose y no cuenta—; lo que siga después es cirugía
    aparte y sí cuenta.

    El caso que lo enseñó es la HUS388262: dos osteosíntesis y cuatro tandas de
    honorarios. La regla anterior decidía de una sola vez para toda la factura
    y dejó el subtotal $1.400.050 por encima de lo que correspondía.
    """
    cuenta = [True] * len(items)
    i = 0
    while i < len(items):
        if not items[i].desglose:
            i += 1
            continue
        fin = i
        while fin < len(items) and items[fin].desglose:
            fin += 1
        padre = items[i - 1] if i > 0 and not items[i - 1].desglose else None
        if padre is not None:
            acumulado = 0.0
            for k in range(i, fin):
                acumulado = round(acumulado + items[k].vr_ent, 2)
                cuenta[k] = False
                if abs(acumulado - padre.vr_ent) < 0.01:
                    break  # acá se completó el desglose del procedimiento
            else:
                # Nunca cuadró con el padre: no es su desglose, sí cuenta.
                for k in range(i, fin):
                    cuenta[k] = True
        i = fin
    return cuenta


def _procedimiento_informativo(items: list) -> list[bool]:
    """El modelo contrario: el procedimiento no suma y su desglose sí.

    Hay facturas donde el sistema imprime el CUPS de la cirugía **como dato**,
    con su tarifa de referencia, y lo que de verdad cobra son los renglones de
    abajo —cirujano, anestesiólogo, ayudantía, derechos de sala, materiales—.
    Ahí el que no cuenta es el procedimiento, justo al revés que en el modelo
    de arriba, y se nota en que su valor no es la suma de lo que trae debajo.

    El caso que lo enseñó es la HUS411830 del paquete 31078: la osteosíntesis
    ($1.375.600) y la reducción cerrada ($1.045.200) son exactamente los
    $2.420.800 que le sobran a la suma de los renglones contra el subtotal que
    trae el archivo, y los honorarios de abajo suman $888.900 que sí están
    dentro de él.
    """
    cuenta = [True] * len(items)
    i = 0
    while i < len(items):
        if not items[i].desglose:
            i += 1
            continue
        if i > 0 and not items[i - 1].desglose:
            cuenta[i - 1] = False  # el procedimiento de encima es informativo
        while i < len(items) and items[i].desglose:
            i += 1
    return cuenta


def _reproduce(items: list, cuenta: list[bool], subtotal: float) -> bool:
    suma = sum(i.vr_ent for i, c in zip(items, cuenta, strict=True) if c)
    return abs(round(suma, 2) - subtotal) < 0.01


def filas_que_cuentan(items: list, subtotal: float) -> tuple[list[bool], bool]:
    """(qué renglones suman, ¿el modelo cuadra con el subtotal del archivo?)

    La comprobación de cierre del bot: el modelo elegido tiene que reproducir
    el subtotal que trae el archivo. Se prueban los dos que existen —el
    desglose está dentro del procedimiento, o el procedimiento es informativo y
    lo que cobra es el desglose— y gana el que dé el número exacto.

    Si ninguno lo da, esta factura no se entendió: solo se dan por seguros los
    renglones con consecutivo y queda marcada para que el auditor la revise.
    Nunca se escribe un subtotal que no se pueda justificar.

    En el paquete 31068 el primer modelo cuadra en 318 de las 320 facturas.
    """
    cuenta = _cuentan_por_bloque(items)
    if _reproduce(items, cuenta, subtotal):
        return cuenta, True
    otro = _procedimiento_informativo(items)
    if _reproduce(items, otro, subtotal):
        return otro, True
    return [not i.desglose for i in items], False


def padre_que_suma(items: list, cuenta: list[bool], i: int, cuadra: bool = True) -> int | None:
    """El procedimiento del que cuelga un renglón de desglose, si ese sí suma.

    Cuando el hospital acepta plata de un renglón que no suma —los honorarios
    del cirujano dentro de una cirugía—, bajarle el valor a ese renglón no basta:
    esa plata también está dentro del procedimiento que lo tiene encima, que es
    el que va al subtotal. Si no se le baja también al procedimiento, el
    detallado le sigue cobrando a la ADRES algo que el hospital ya aceptó.

    Solo se hace cuando el modelo de la factura **reproduce** el subtotal que
    trae el archivo: ahí se sabe con certeza cuál renglón es el procedimiento y
    que es el que suma. Si el subtotal no se pudo explicar, no se toca nada de
    esto y la factura queda con su aviso de revisar a mano: nunca se escribe un
    total que no se pueda justificar.

    El caso que lo enseñó es la HUS455655 del paquete 31078: $12.900 aceptados
    repartidos entre cirujano, anestesiólogo, ayudantía, derechos de sala y
    materiales de dos cirugías, que se le quitaron a los renglones y no bajaban
    de ninguna parte del total.
    """
    if not cuadra or not items[i].desglose or cuenta[i]:
        return None
    j = i - 1
    while j >= 0 and items[j].desglose:
        j -= 1
    if j < 0 or not cuenta[j]:
        return None
    return j


def _agrupar(glosas: list[FilaGlosa]) -> list[ItemReporte]:
    """Junta las filas de la macro que son el mismo ítem, sumando lo aceptado."""
    items: dict[tuple[str, str], ItemReporte] = {}
    for g in glosas:
        clave = (_norm(g.codigo), _norm(g.descripcion))
        item = items.get(clave)
        if item is None:
            item = ItemReporte(codigo=g.codigo, descripcion=g.descripcion, tipo=g.tipo_elemento)
            items[clave] = item
        item.filas.append(g)
    return list(items.values())


def ya_venia_descontado(item, rep) -> bool:
    """¿Este renglón ya trae puesto el descuento de lo aceptado?

    Algunos detallados llegan con el trabajo hecho a mano: el gestor ya le bajó
    al renglón lo que el hospital aceptó. Volver a bajárselo lo dejaría cobrando
    de menos, y eso es plata del hospital que se pierde sin que nadie lo note.

    Se reconoce por el **valor unitario**: cuando alguien descuenta a mano, le
    baja el unitario del renglón, y lo que le bajó —por la cantidad del
    renglón— da exactamente lo aceptado. Si el unitario del detallado sigue
    siendo la tarifa que la ADRES reclama, el renglón está intacto y se
    descuenta normal.

    Mirar solo el total no sirve: la HUS413200 trae una sola ampolla de
    IOBITRIDOL ($103.000) de las dos que la ADRES reclama ($206.000) y acepta
    una. Ahí "lo que tiene más lo aceptado" también da el reclamado, y el
    renglón no estaba tocado: hay que descontarlo.

    El caso que lo enseñó es la HUS407676 del paquete 31078, que llegó con la
    consulta de urgencias en $79.500 —ya sin los $1.900 aceptados— y las dos
    hemoclasificaciones en cero.
    """
    aceptado = round(rep.valor_glosado, 2)
    cantidad = item.cantidad or 0
    if aceptado <= 0 or cantidad <= 0 or rep.cant_reclamada <= 0:
        return False
    if abs(round(cantidad * item.vr_unit, 2) - round(item.vr_ent, 2)) >= 0.01:
        # Cantidad por unitario no da el valor del renglón: nadie lo descontó a
        # mano —quien descuenta deja los tres números cuadrados—, es el sistema
        # el que imprime un unitario que no corresponde. Se descuenta normal.
        return False
    tarifa = rep.valor_reclamado / rep.cant_reclamada
    if tarifa <= item.vr_unit:
        return False
    return abs(round((tarifa - item.vr_unit) * cantidad, 2) - aceptado) < 0.01


def _parecido(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


def emparejar_por_parecido(items, pares, huerfanos):
    """Última oportunidad para lo que solo se diferencia en una letra.

    La descripción de la ADRES y la del hospital son la misma con un error de
    dedo: `HUMIFICADOR DE BAJO FLUJO` contra `HUMIDIFICADOR DE BAJO FLUJO`. Las
    rondas por código, descripción y valor no las juntan, y esa plata aceptada
    se quedaba sin descontar de ninguna parte.

    Solo se acepta cuando el parecido es casi total y la pareja es única de los
    dos lados, para no cruzar por descarte dos servicios distintos.
    """
    libres = [(i, d) for i, d in enumerate(items) if i not in pares]
    nuevos: dict[int, tuple] = {}
    quedan = []
    for rep in huerfanos:
        objetivo = _norm_desc(rep.descripcion)
        if not objetivo:
            quedan.append(rep)
            continue
        cand = [
            (i, d)
            for i, d in libres
            if _parecido(_norm_desc(d.nombre), objetivo) >= UMBRAL_PARECIDO
        ]
        otros = [
            r
            for r in huerfanos
            if r is not rep and _parecido(_norm_desc(r.descripcion), objetivo) >= UMBRAL_PARECIDO
        ]
        if len(cand) == 1 and not otros:
            i, d = cand[0]
            nuevos[i] = (rep, "descripcion-parecida")
            libres = [(k, x) for k, x in libres if k != i]
        else:
            quedan.append(rep)
    return nuevos, quedan


def es_variante(codigo_detallado: str, codigo_reporte: str) -> bool:
    """¿El código del detallado es el del reporte con letras al final?

    El laboratorio del hospital cobra con el mismo código SOAT dos servicios
    distintos: el sodio (`19891`) y el sodio arterial (`19891G`). El ADRES
    reclama los dos como «19891 - Sodio». Un sufijo con números o con guion
    (`FMQ0891-1`) no cuenta: eso es otro código.
    """
    det, rep = _norm_codigo(codigo_detallado), _norm_codigo(codigo_reporte)
    return bool(rep) and det != rep and det.startswith(rep) and det[len(rep) :].isalpha()


def _reclamado_de_una_fila(rep) -> tuple[float, float] | None:
    """(cantidad, valor) que reclama UNA fila del ítem, si todas dicen lo mismo.

    Cuando el reporte repite el servicio por causal, el ítem suma las filas; lo
    que reclama el servicio es lo de una sola.
    """
    vistos = {(round(f.cant_reclamada, 2), round(f.valor_reclamado, 2)) for f in rep.filas}
    return vistos.pop() if len(vistos) == 1 else None


def preferir_la_variante_con_su_valor(items, pares) -> None:
    """Corrige el cruce por código cuando el valor delata al renglón equivocado.

    El cruce por código une la fila «19891 - Sodio» del ADRES con el renglón
    `19891 SODIO` del detallado, aunque la fila reclama $41.900 y ese renglón
    vale $40.500. El que vale $41.900 es el `19891G SODIO ARTERIAL`: es el que el
    ADRES glosó por mayor valor («se reconoce el valor de 40500») y al que el
    hospital le aceptó los $1.400. Dejar el cruce por código le quitaba la plata
    al renglón equivocado, o peor, como el sodio normal ya vale la tarifa, el bot
    lo daba por «ya descontado» y no le quitaba nada a ninguno.

    Se mueve el cruce solo cuando hay **un único** renglón libre con el mismo
    código más una letra que trae exactos la cantidad y el valor que reclama la
    fila. Si hay dos, no se adivina.

    El caso que lo enseñó es la HUS463165 del paquete 31112 (13-11-2026): sodio,
    potasio, cloruro y calcio arteriales, $5.300 que se quedaban sin descontar.
    """
    for i, (rep, criterio) in sorted(pares.items()):
        if criterio != "codigo":
            continue
        reclamado = _reclamado_de_una_fila(rep)
        if reclamado is None:
            continue
        cantidad, valor = reclamado
        if abs(items[i].vr_ent - valor) < 1:
            continue
        candidatos = [
            j
            for j, d in enumerate(items)
            if j not in pares
            and es_variante(d.codigo, rep.codigo)
            and abs(d.vr_ent - valor) < 1
            and (not cantidad or abs((d.cantidad or 0) - cantidad) < 0.01)
        ]
        if len(candidatos) == 1:
            del pares[i]
            pares[candidatos[0]] = (rep, "codigo-variante")


# «LOS HONORARIOS MÉDICOS DE (HONORARIOS CIRUJANO GRUPO 12 - 1503 - BLOQUEOS
# SIMPÁTICOS POR REGIONES) NO ESTÁN JUSTIFICADOS»: el número entre guiones,
# dentro del paréntesis, es el procedimiento del que es ese componente.
_PROCEDIMIENTO_EN_LA_ANOTACION = re.compile(r"\([^()]*?\s-\s*(\d{3,6})\s*-\s*[^()]*\)")


def procedimiento_de_la_anotacion(anotacion: str) -> str:
    """El código del procedimiento que la anotación del ADRES nombra, o ""."""
    m = _PROCEDIMIENTO_EN_LA_ANOTACION.search(anotacion or "")
    return _norm_codigo(m.group(1)) if m else ""


def _procedimiento_de(items, i: int) -> int | None:
    """El renglón numerado del que cuelga el renglón de desglose `i`."""
    if not items[i].desglose:
        return None
    j = i - 1
    while j >= 0 and items[j].desglose:
        j -= 1
    return j if j >= 0 else None


def _cuelga_de(items, i: int, procedimiento: str) -> bool:
    j = _procedimiento_de(items, i)
    return j is not None and _norm_codigo(items[j].codigo) == procedimiento


def preferir_el_procedimiento_de_la_anotacion(items, pares) -> None:
    """Pone lo aceptado en el componente de la cirugía que nombra el ADRES.

    Los componentes de una cirugía (cirujano, sala, materiales) valen lo mismo
    en todas las del mismo grupo. En la HUS462534 del paquete 31112
    (13-11-2026) había una rizotomía (1501) y dos bloqueos simpáticos (1503),
    todos del grupo 12: $607.800 de cirujano, $649.500 de sala y $486.800 de
    materiales. El hospital aceptó los de uno de los bloqueos, y el cruce por
    cantidad y valor se los quitó a la rizotomía, que era la única con una
    unidad de cada uno. El total daba igual, pero el detallado mostraba quitada
    la cirugía que no era.

    El ADRES lo dice en la anotación: «(HONORARIOS CIRUJANO GRUPO 12 - 1503 -
    BLOQUEOS SIMPÁTICOS POR REGIONES)». Si el renglón cruzado no cuelga de ese
    procedimiento, se pasa al **único** componente libre con el mismo código
    que sí cuelga de él y alcanza a cubrir lo aceptado. Si hay dos, no se
    adivina.
    """
    for i, (rep, criterio) in sorted(pares.items()):
        if criterio == "varios-a-uno":
            continue  # la fila ya se repartió entre varios renglones: no se parte más
        nombrados = {procedimiento_de_la_anotacion(f.anotacion) for f in rep.filas}
        if len(nombrados) != 1:
            continue
        procedimiento = nombrados.pop()
        codigo = _norm_codigo(rep.codigo)
        if not procedimiento or not codigo or _cuelga_de(items, i, procedimiento):
            continue
        aceptado = rep.valor_glosado
        candidatos = [
            j
            for j, d in enumerate(items)
            if j not in pares
            and _norm_codigo(d.codigo) == codigo
            and _cuelga_de(items, j, procedimiento)
            and d.vr_ent + 0.01 >= aceptado
        ]
        if len(candidatos) == 1:
            del pares[i]
            pares[candidatos[0]] = (rep, "procedimiento-de-la-anotacion")


def bajar_item(idx, item, nuevo: float) -> None:
    """Le escribe al renglón su nuevo valor, por cantidad o por unitario.

    Cuando lo aceptado son **unidades enteras** y queda al menos una, se le baja
    la CANTIDAD y el precio unitario se deja como está. Es lo que de verdad
    pasó: el hospital deja de cobrar tantas unidades de ese insumo, y el
    unitario —que es justo lo que la ADRES audita— sigue siendo la tarifa.

    Repartir el descuento en el unitario imprimía tarifas que no existen: en la
    HUS407819, de 19 Ensure a $13.700 se aceptaron 5, y el detallado salía con
    "19 x $10.094,74" en vez de "14 x $13.700". Eso se presta para una glosa
    nueva por tarifa sobre un renglón que estaba bien.

    Si lo aceptado no son unidades enteras, o si el renglón queda en cero, se
    conserva la cantidad y se recalcula el unitario, como siempre.
    """
    quitado = round(item.vr_ent - nuevo, 2)
    unidades = quitado / item.vr_unit if item.vr_unit else 0.0
    enteras = bool(item.vr_unit) and abs(unidades - round(unidades)) < 1e-6
    quedan = item.cantidad - round(unidades) if enteras and item.cantidad else 0
    if item.celda_vr_ent is not None:
        idx.escribir(item.celda_vr_ent, nuevo)
    if enteras and quedan >= 1 and item.celda_cantidad is not None:
        idx.escribir(item.celda_cantidad, quedan)
        item.cantidad = quedan
    elif item.cantidad:
        unit = round(nuevo / item.cantidad, 2)
        for celda in idx.celdas(item.fila):
            if celda is item.celda_vr_ent or celda is item.celda_cantidad:
                continue
            if _parse_valor(celda.valor) == item.vr_unit and item.vr_unit:
                idx.escribir(celda, unit)
                break
    item.vr_ent = nuevo


def procesar_archivo(
    ruta: Path,
    aceptados: dict[str, list[FilaGlosa]],
    destino: Path,
    descartes: dict[str, list[str]] | None = None,
) -> ResultadoFactura:
    """Descuenta lo aceptado en un detallado de una sola factura."""
    wb = _abrir_libro(ruta, solo_datos=False)
    try:
        ws = wb.worksheets[0]
        idx = IndiceHoja(ws)
        facturas = segmentar_facturas(idx)
        if not facturas:
            return ResultadoFactura(
                factura=ruta.stem,
                archivo=ruta.name,
                estado="SIN_ESTRUCTURA",
                observacion="No se encontró la cabecera de la factura en la hoja.",
            )
        fac = facturas[0]
        est = detectar_estructura(idx, fac)
        if est is None:
            return ResultadoFactura(
                factura=fac.factura or ruta.stem,
                archivo=ruta.name,
                estado="SIN_ESTRUCTURA",
                observacion="No se encontró la tabla de servicios (CÓDIGO/CANT/VR ENT).",
            )

        numero = fac.factura or ruta.stem
        clave = normalizar_factura(numero)
        bloques = leer_bloques(idx, est)
        # Se cruzan TODOS los ítems, incluidos los que el lector marca como
        # desglose: los honorarios de cirujano y de ayudantía vienen sin
        # consecutivo y aun así son servicios de verdad que se pueden aceptar.
        items = [it for b in bloques for it in b.items]
        # El subtotal NO se recalcula desde cero. Se toma el que ya trae el
        # archivo —que es el bueno, lo dejó el ajustador— y solo se le resta lo
        # que este bot descuente. Recalcularlo daba $106 millones de menos en
        # 50 facturas, porque en ellas los renglones de desglose SÍ cuentan.
        subtotal_antes = _subtotal_de_la_hoja(idx, est)
        cuenta_fila, cuadra = filas_que_cuentan(items, subtotal_antes)
        cuentan = {id(it): c for it, c in zip(items, cuenta_fila, strict=True)}
        # El contador de ítems de la fila del subtotal se conserva tal como lo
        # dejó el sistema del hospital: este bot cambia valores, nunca borra
        # servicios, así que no tiene por qué moverlo.
        n_items_original = _contador_de_items(idx, est)

        filas_macro = aceptados.get(clave, [])
        avisos_macro = (descartes or {}).get(clave, [])
        res = ResultadoFactura(
            factura=numero,
            archivo=ruta.name,
            estado="SIN_ACEPTADO",
            subtotal_antes=subtotal_antes,
            subtotal_despues=subtotal_antes,
            aceptado_macro=round(sum(f.valor_glosado for f in filas_macro), 2),
        )
        res.sin_cruzar.extend(avisos_macro)
        if not filas_macro:
            res.observacion = (
                "La macro no trae ningún VALOR ACEPTADO utilizable para esta factura."
                if avisos_macro
                else "La macro no trae ningún VALOR ACEPTADO para esta factura."
            )
            destino.parent.mkdir(parents=True, exist_ok=True)
            wb.save(destino)
            return res

        reporte = _agrupar(filas_macro)
        pares, huerfanos = emparejar(items, reporte)
        preferir_la_variante_con_su_valor(items, pares)
        preferir_el_procedimiento_de_la_anotacion(items, pares)
        if huerfanos:
            extra, huerfanos = emparejar_por_parecido(items, pares, huerfanos)
            pares.update(extra)

        # Lo que se le quita a un renglón de desglose hay que quitárselo también
        # al procedimiento que lo tiene encima: es el que va al subtotal.
        en_el_procedimiento: dict[int, float] = {}

        for i, (rep, criterio) in sorted(pares.items()):
            item = items[i]
            aceptado = round(rep.valor_glosado, 2)  # acá vive el ACEPTADO
            if aceptado <= 0:
                continue
            if ya_venia_descontado(item, rep):
                res.sin_cruzar.append(
                    f"{item.codigo} {item.nombre[:40]}: el detallado ya venía con los "
                    f"${aceptado:,.0f} aceptados descontados (quedó en ${item.vr_ent:,.0f} "
                    f"de ${rep.valor_reclamado:,.0f}); no se volvió a descontar"
                )
                continue
            nuevo = round(item.vr_ent - aceptado, 2)
            if nuevo < 0:
                # Nunca dejar un servicio en negativo: se descuenta hasta cero y
                # se avisa, porque significa que el cruce o la macro no cuadran.
                res.sin_cruzar.append(
                    f"{item.codigo} {item.nombre[:40]}: aceptado ${aceptado:,.0f} "
                    f"es mayor que el valor del servicio ${item.vr_ent:,.0f}"
                )
                nuevo = 0.0
            res.items_tocados.append(item)
            res.descuentos.append(
                Descuento(
                    factura=numero,
                    codigo=item.codigo,
                    nombre=item.nombre,
                    vr_ent_antes=item.vr_ent,
                    aceptado=aceptado,
                    vr_ent_despues=nuevo,
                    cruce=criterio,
                    causales=rep.causales,
                )
            )
            padre = padre_que_suma(items, cuenta_fila, i, cuadra)
            if padre is not None:
                en_el_procedimiento[padre] = round(
                    en_el_procedimiento.get(padre, 0.0) + (item.vr_ent - nuevo), 2
                )
            bajar_item(idx, item, nuevo)

        for j, plata in sorted(en_el_procedimiento.items()):
            padre = items[j]
            nuevo = round(max(0.0, padre.vr_ent - plata), 2)
            res.items_tocados.append(padre)
            res.descuentos.append(
                Descuento(
                    factura=numero,
                    codigo=padre.codigo,
                    nombre=padre.nombre,
                    vr_ent_antes=padre.vr_ent,
                    aceptado=round(padre.vr_ent - nuevo, 2),
                    vr_ent_despues=nuevo,
                    cruce="reflejo-en-el-procedimiento",
                    causales="lo aceptado en su desglose (cirujano, anestesia, sala…)",
                )
            )
            bajar_item(idx, padre, nuevo)

        for rep in huerfanos:
            res.sin_cruzar.append(
                f"{rep.codigo} {rep.descripcion[:40]}: aceptado "
                f"${rep.valor_glosado:,.0f} sin ítem en el detallado"
            )

        # Solo se le resta al subtotal lo que se descontó en ítems que cuentan.
        descontado = round(
            sum(
                d.vr_ent_antes - d.vr_ent_despues
                for d, it in zip(res.descuentos, res.items_tocados, strict=True)
                if cuentan[id(it)]
            ),
            2,
        )
        subtotal_despues = round(subtotal_antes - descontado, 2)
        res.subtotal_despues = subtotal_despues
        res.estado = "AJUSTADA" if res.descuentos else "SIN_ACEPTADO"
        if not cuadra:
            res.sin_cruzar.append(
                "REVISAR A MANO: no se pudo reproducir el subtotal del archivo "
                f"(${subtotal_antes:,.0f}) con los renglones de la factura, así que "
                "solo se descontaron los servicios numerados"
            )
        if res.descuentos:
            recalcular_totales(idx, fac, est, subtotal_despues, n_items_original)

        destino.parent.mkdir(parents=True, exist_ok=True)
        wb.save(destino)
        return res
    finally:
        wb.close()


def escribir_bitacora(ruta: Path, resultados: list[ResultadoFactura]) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(
            [
                "FACTURA",
                "ESTADO",
                "SUBTOTAL_ANTES",
                "SUBTOTAL_DESPUES",
                "DESCONTADO",
                "ACEPTADO_EN_LA_MACRO",
                "CUADRA",
                "CODIGO",
                "SERVICIO",
                "VR_ENT_ANTES",
                "ACEPTADO",
                "VR_ENT_DESPUES",
                "CRUCE_POR",
                "CAUSALES",
                "AVISOS",
            ]
        )
        for r in sorted(resultados, key=lambda x: x.factura):
            cuadra = "SI" if abs(r.descontado - r.aceptado_macro) < 1 else "NO"
            avisos = " | ".join(r.sin_cruzar) or r.observacion
            if not r.descuentos:
                w.writerow(
                    [
                        r.factura,
                        r.estado,
                        f"{r.subtotal_antes:.2f}",
                        f"{r.subtotal_despues:.2f}",
                        "0.00",
                        f"{r.aceptado_macro:.2f}",
                        cuadra,
                        "",
                        "",
                        "",
                        "",
                        "",
                        "",
                        "",
                        avisos,
                    ]
                )
                continue
            for d in r.descuentos:
                w.writerow(
                    [
                        r.factura,
                        r.estado,
                        f"{r.subtotal_antes:.2f}",
                        f"{r.subtotal_despues:.2f}",
                        f"{r.descontado:.2f}",
                        f"{r.aceptado_macro:.2f}",
                        cuadra,
                        d.codigo,
                        d.nombre,
                        f"{d.vr_ent_antes:.2f}",
                        f"{d.aceptado:.2f}",
                        f"{d.vr_ent_despues:.2f}",
                        d.cruce,
                        d.causales,
                        avisos,
                    ]
                )


def _archivos(patron: str) -> list[Path]:
    p = Path(patron)
    if p.is_dir():
        return sorted(x for x in p.glob("*.xlsx") if not x.name.startswith("~$"))
    return sorted(Path(x) for x in glob.glob(patron) if not Path(x).name.startswith("~$"))


def procesar(
    detallados: str, macro: Path, salida: Path, bitacora: Path | None = None
) -> list[ResultadoFactura]:
    archivos = _archivos(detallados)
    if not archivos:
        raise ValueError(f"No se encontró ningún Excel en {detallados!r}")
    aceptados, descartes = leer_aceptados(macro)
    logger.info(
        "Macro: %d factura(s) con VALOR ACEPTADO, por $%s",
        len(aceptados),
        f"{sum(f.valor_glosado for v in aceptados.values() for f in v):,.0f}".replace(",", "."),
    )
    if descartes:
        logger.warning(
            "  OJO: %d fila(s) de la macro no se pudieron usar (ver la bitácora).",
            sum(len(v) for v in descartes.values()),
        )
    resultados = []
    vistas: set[str] = set()
    for n, ruta in enumerate(archivos, 1):
        try:
            res = procesar_archivo(ruta, aceptados, salida / ruta.name, descartes)
        except Exception as e:  # noqa: BLE001 - una factura mala no tumba el lote
            logger.warning("  %s: %s", ruta.name, e)
            res = ResultadoFactura(
                factura=ruta.stem, archivo=ruta.name, estado="ERROR", observacion=str(e)
            )
        resultados.append(res)
        vistas.add(normalizar_factura(res.factura))
        if n % 50 == 0:
            logger.info("  %d/%d…", n, len(archivos))

    # Una factura que la macro aceptó pero que no tiene detallado en la carpeta
    # no puede desaparecer del control: esa plata se seguiría reclamando sin que
    # nadie se entere. Queda en la bitácora con su valor y su motivo.
    for clave, filas in sorted(aceptados.items()):
        if clave in vistas:
            continue
        resultados.append(
            ResultadoFactura(
                factura=filas[0].factura,
                archivo="",
                estado="SIN_DETALLADO",
                aceptado_macro=round(sum(f.valor_glosado for f in filas), 2),
                observacion=(
                    "La macro le acepta plata a esta factura, pero no hay ningún "
                    "detallado suyo en la carpeta: no se pudo descontar de ninguna parte."
                ),
            )
        )
    if bitacora:
        escribir_bitacora(bitacora, resultados)
    return resultados


def construir_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Le descuenta al detallado de cada factura el VALOR ACEPTADO de la macro."
    )
    p.add_argument("--detallados", required=True, help="Carpeta o patrón de los Excel por factura")
    p.add_argument("--macro", required=True, type=Path, help="Excel de la macro con las respuestas")
    p.add_argument("--salida", required=True, type=Path, help="Carpeta donde dejar los ajustados")
    p.add_argument("--bitacora", type=Path, help="CSV con el detalle de lo descontado")
    return p


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    args = construir_parser().parse_args(argv)
    try:
        resultados = procesar(args.detallados, args.macro, args.salida, args.bitacora)
    except Exception as e:  # noqa: BLE001 - mensaje claro para el auditor
        logger.error("No se pudo procesar: %s", e)
        return 1

    ajustadas = [r for r in resultados if r.estado == "AJUSTADA"]
    con_avisos = [r for r in resultados if r.sin_cruzar]
    errores = [r for r in resultados if r.estado == "ERROR"]
    descuadradas = [r for r in resultados if abs(r.descontado - r.aceptado_macro) >= 1]

    print()
    print(f"Facturas procesadas   : {len(resultados)}")
    print(f"  con descuento        : {len(ajustadas)}")
    print(f"  sin nada que aceptar : {len(resultados) - len(ajustadas) - len(errores)}")
    print(f"Total antes           : {a_texto(sum(r.subtotal_antes for r in resultados))}")
    print(f"Total descontado      : {a_texto(sum(r.descontado for r in resultados))}")
    print(f"TOTAL FINAL           : {a_texto(sum(r.subtotal_despues for r in resultados))}")
    if descuadradas:
        print(f"\nOJO — {len(descuadradas)} factura(s) donde lo descontado NO cuadra con la macro:")
        for r in sorted(descuadradas, key=lambda x: -abs(x.descontado - x.aceptado_macro))[:10]:
            print(
                f"   {r.factura:<12} descontado {a_texto(r.descontado):>14}  "
                f"macro {a_texto(r.aceptado_macro):>14}"
            )
    if con_avisos:
        print(f"\n{len(con_avisos)} factura(s) con avisos de cruce (ver la bitácora).")
    if errores:
        print(f"\n{len(errores)} factura(s) con error:")
        for r in errores[:5]:
            print(f"   {r.factura}: {r.observacion[:70]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
