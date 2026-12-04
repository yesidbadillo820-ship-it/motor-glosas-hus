"""_topes_dgh.py — Lo que DGH no deja objetar: el copago y el servicio glosado de más.

Lo usa el bot de FAMISANAR (`organizar_objeciones_famisanar.py`), y por él la
pantalla «Objeciones DGH». Trabaja sobre los renglones ya cruzados: las 16
columnas del formato y, uno a uno, su traza del CRUCE. Hace tres cosas:

1. **Los dobles (DGH-19).** Yesid, 23-11-2026: «Si definitivamente el servicio
   esta doble vez cobrado y en el excel de servicios facturados dgh solo esta
   una vez, que se tenga en cuenta el item que esta por el valor total y dentro
   de la observacion se coloca una nota que diga que también esta glosado por
   otro codigo pero no se encuentra facturada la cantidad necesaria».
   Se cuenta por factura, servicio, glosa y valor: si hay más renglones con el
   valor completo de una línea que líneas de ese valor en el export, quedan
   tantos como líneas (los primeros del archivo), cada uno con la nota. Los
   demás salen del archivo y van a REVISAR, con «NO VA EN EL OBJECIONES».
   Solo con la MISMA glosa: con dos códigos distintos (CL0801 y SO0801 sobre
   el mismo estudio) DGH mide cada glosa por separado y caben las dos, y el
   archivo da el total de la entidad. Lo escogió Yesid el 23-11-2026 («Dejar
   las dos glosas», lote FAMISANAR_19_NOV).

2. **El copago.** Cuando el paciente pagó copago, el saldo de la factura
   (`SALDO_FACT` del export) es menor que lo facturado, y DGH no deja objetar
   más de lo que paga la EPS por cada servicio (DGH-14). Contesta «El VALOR
   OBJECION no puede ser mayor al valor del servicio (V)». Sin el archivo de
   errores de DGH solo se avisa. Con él (la hoja VALIDACIONIMPORTACION que
   devuelve DGH al grabar) se pone el tope (P-241):
   - DGH junta los renglones del mismo servicio con la misma glosa y los mide
     contra lo que paga la EPS por todas las líneas de ese código (P-82). El
     mensaje dice lo que se paga por la última línea;
   - de las demás líneas se toma lo mínimo que paga la EPS: lo que queda de
     cada unidad después del copago, hacia abajo;
   - cada renglón queda con lo que paga la EPS por su línea (la del mismo
     valor facturado).

   El porcentaje del copago de cada factura sale de los mensajes: es el que
   explica más mensajes con el redondeo de DGH (por unidad, al peso más
   cercano). En los dos lotes de FAMISANAR de noviembre de 2026 fue el 11,5 %.

3. **Lo que no cabe se completa (OT-11).** Yesid escogió «Completar en
   insumos» el 23-11-2026: lo que el tope baja va en medicamentos e insumos de
   la misma factura que la entidad no glosó, como en AXA (OT-06), y el archivo
   da el total de la entidad. Primero los de la misma clase del renglón topado
   y después el de más cupo. El cupo es lo mínimo que paga la EPS por sus
   líneas. Nunca va en un procedimiento. Cada uno lleva la glosa de su clase
   (06 dispositivos, 07 medicamentos) con el concepto del renglón topado que
   más plata le pasa. Si no alcanza, lo que falta se dice como NO CUADRA.
   Es para el copago: si la factura no lo muestra (ni en el saldo ni en los
   mensajes), el tope se pone pero lo que baja no se completa, y se avisa.

Nada de esto pisa una celda llena a mano: trabaja sobre lo que acaba de armar
el bot con el archivo de la entidad.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from decimal import ROUND_FLOOR, ROUND_HALF_UP, Decimal
from pathlib import Path

from _cruce_dgh import (
    COLUMNAS_DGH_SERVICIOS,
    LineaDgh,
    factura_larga,
    norm_desc,
    norm_header,
    variantes_codigo,
)
from _dinero import a_entero, a_texto

# El Manual Único (Res. 2284): con él se sabe si existe la glosa de la otra
# clase (CO0601 para un dispositivo, CO0701 para un medicamento). `_dinero` ya
# dejó la raíz del repositorio en el camino de Python.
try:
    from app.services.catalogo_glosas import CATALOGO_COMPLETO as MANUAL
except ImportError:  # pragma: no cover - el bot corre suelto, sin el paquete `app`
    # Sin el Manual, lo completado lleva la misma glosa del renglón topado:
    # escribir la de la otra clase a ciegas sería inventarla.
    MANUAL: dict[str, str] = {}

# Lo que paga la EPS de cada unidad cuando el paciente pagó copago. Se prueban
# el 11,5 %, el 17,3 %, el 23 %, el 10 % y el 5 % de copago; el de cada
# factura lo dicen los mensajes de DGH (`tasa_del_copago`).
TASAS_EPS: tuple[Decimal, ...] = (
    Decimal("0.885"),
    Decimal("0.827"),
    Decimal("0.77"),
    Decimal("0.90"),
    Decimal("0.95"),
)
# Si ningún mensaje deja saber el porcentaje, el más alto: así no se pasa.
TASA_SIN_SABER = min(TASAS_EPS)
# DGH redondea el copago de la factura a la centena y el residuo cae en una
# línea, que queda unos pesos por debajo de su parte de la EPS. En la
# HUS0000587914 (FAMISANAR 23-NOV, 27-11-2026) el copago es $291.400, las
# partes de la EPS suman $38 más que el saldo, y el mensaje de la RESECCION
# ($1.885.600) dice 1.668.718, no 1.668.756. Sin esta holgura el mensaje no
# tenía a qué servicio ir y no se usaba ninguno de la factura.
HOLGURA_COPAGO = 100

RE_TOPE_DGH = re.compile(
    r"no\s+puede\s+ser\s+mayor\s+al\s+valor\s+del\s+servicio\s*\(\s*([\d.,]+)\s*\)",
    re.IGNORECASE,
)
# «El TOTAL de conceptos objetados al servicio 031102H (9.488.680,00) es mayor
# que el valor del servicio(5.364.200,00).» DGH suma todos los códigos de glosa
# de un servicio (lote FAMISANAR del 20-NOV, 25-11-2026).
RE_TOTAL_DGH = re.compile(
    r"TOTAL\s+de\s+conceptos\s+objetados\s+al\s+servicio\s+(\S+)\s*\(\s*([\d.,]+)\s*\)"
    r"\s*es\s+mayor\s+que\s+el\s+valor\s+del\s+servicio\s*\(\s*([\d.,]+)\s*\)",
    re.IGNORECASE,
)
_RE_VALOR_FINAL = re.compile(r"\$\s*[\d.,]+\s*$")
_RE_CODIGO_GLOSA = re.compile(r"([A-Z]{2})(\d{2})(\d{2})")
_RE_CUM = re.compile(r"\d+-\d+")
_PREFIJOS_INSUMO = ("FMQ", "FMO", "OPF")
_SEPARADOR = " — "

# Los avisos de cada renglón, al principio de «Qué revisar».
AVISO_NO_VA = "NO VA EN EL OBJECIONES"
AVISO_DOS_VECES = "GLOSADO DOS VECES"
AVISO_AJUSTADO = "VALOR AJUSTADO POR EL COPAGO"
AVISO_COMPLETADO = "COMPLETADO POR EL COPAGO"
AVISO_COMPLETADO_DOBLE = "COMPLETADO POR LA GLOSA REPETIDA"
AVISO_TOPE = "VALOR AJUSTADO A LO FACTURADO"
AVISO_COMPLETADO_TOPE = "COMPLETADO POR EL TOPE DEL SERVICIO"
MARCA_COMPLETADO = "se completa en este servicio para cuadrar con la glosa"


def _pesos(valor: object) -> str:
    return a_texto(valor)


def _agregar_aviso(traza: dict, aviso: str) -> None:
    traza["aviso"] = _SEPARADOR.join(x for x in (traza.get("aviso") or "", aviso) if x)


def _poner_antes_del_valor(crdobserv: object, texto: str) -> str:
    """El texto, justo antes del «$valor» del final del CRDOBSERV."""
    t = str(crdobserv or "")
    m = _RE_VALOR_FINAL.search(t)
    if not m:
        return t.rstrip() + texto
    return t[: m.start()].rstrip() + texto + t[m.start() :]


def _cambiar_valor_final(crdobserv: object, valor: int) -> str:
    """El CRDOBSERV con el «$valor» del final cambiado por el nuevo."""
    t = str(crdobserv or "")
    if _RE_VALOR_FINAL.search(t):
        return _RE_VALOR_FINAL.sub(f"${valor}", t)
    return f"{t}${valor}"


# ─── Lo que paga la EPS de una línea con copago ─────────────────────────────


def _con_tasa(cantidad: int, valor: int, tasa: Decimal, modo: str) -> int:
    cantidad = max(int(cantidad or 0), 1)
    unidad = (Decimal(int(valor or 0)) / Decimal(cantidad) * tasa).quantize(
        Decimal(1), rounding=modo
    )
    return cantidad * int(unidad)


def lo_minimo(cantidad: int, valor: int, tasa: Decimal) -> int:
    """Lo mínimo que paga la EPS por la línea: la parte de la EPS de cada
    unidad, hacia abajo. Nunca pasa de lo que DGH acepta."""
    return _con_tasa(cantidad, valor, tasa, ROUND_FLOOR)


def como_dgh(cantidad: int, valor: int, tasa: Decimal) -> int:
    """La parte de la EPS como la redondea DGH: por unidad, al peso más
    cercano (2 × $300 al 88,5 % da 2 × $266 = $532)."""
    return _con_tasa(cantidad, valor, tasa, ROUND_HALF_UP)


def _porcentaje(tasa: Decimal) -> str:
    copago = (Decimal(1) - tasa) * 100
    return f"{copago.normalize():f}".replace(".", ",") + " %"


# ─── El saldo de cada factura ───────────────────────────────────────────────

_COLUMNAS_SALDO = {"SALDO FACT", "SALDO_FACT", "SALDO FACTURA", "SALDO_FACTURA"}


def leer_saldos(ruta: Path) -> dict[str, int]:
    """{factura: saldo} del export de servicios del DGH (columna SALDO_FACT).

    Si el export no trae la columna, sale vacío: no se puede saber si hay
    copago, y no se avisa nada.
    """
    from openpyxl import load_workbook

    wb = load_workbook(str(ruta), read_only=True, data_only=True)
    try:
        filas = wb.active.iter_rows(values_only=True)
        cab = [norm_header(h) for h in (next(filas, ()) or ())]
        i_fac = next((i for i, h in enumerate(cab) if h in COLUMNAS_DGH_SERVICIOS["factura"]), None)
        i_sal = next((i for i, h in enumerate(cab) if h in _COLUMNAS_SALDO), None)
        if i_fac is None or i_sal is None:
            return {}
        saldos: dict[str, int] = {}
        for f in filas:
            if not f or len(f) <= max(i_fac, i_sal):
                continue
            factura = str(f[i_fac] or "").strip()
            if factura and f[i_sal] not in (None, ""):
                saldos.setdefault(factura_larga(factura), a_entero(f[i_sal]))
        return saldos
    finally:
        wb.close()


def facturas_con_copago(
    facturas: Iterable[str], servicios: dict[str, list[LineaDgh]], saldos: dict[str, int]
) -> dict[str, tuple[int, int]]:
    """{factura: (lo facturado, el saldo)} de las que tienen un saldo menor que
    lo facturado: el paciente pagó copago (o hubo otro abono). Una factura con
    saldo $0 no entra: esa no admite objeción (DGH-12)."""
    salida: dict[str, tuple[int, int]] = {}
    for factura in dict.fromkeys(facturas):
        saldo = saldos.get(factura)
        facturado = sum(int(x.valor or 0) for x in servicios.get(factura) or [])
        if saldo is not None and 0 < saldo < facturado:
            salida[factura] = (facturado, saldo)
    return salida


# ─── El archivo de errores de DGH ───────────────────────────────────────────


def leer_errores_al_grabar(
    rutas: Iterable[Path],
) -> tuple[dict[str, list[int]], dict[str, list[str]]]:
    """({documento: [V de cada «no puede ser mayor al valor del servicio (V)»]},
    {documento: [los demás mensajes]}), en el orden de los archivos.

    Es la hoja VALIDACIONIMPORTACION que devuelve DGH cuando el cargue no
    graba: Documento (el CDCONSEC del archivo que se subió), Validacion,
    MensajeValidacion y FilaValidacion. No dice el servicio: lo dice el orden.
    """
    from openpyxl import load_workbook

    topes: dict[str, list[int]] = defaultdict(list)
    otros: dict[str, list[str]] = defaultdict(list)
    for ruta in rutas:
        wb = load_workbook(str(ruta), read_only=True, data_only=True)
        try:
            filas = wb.worksheets[0].iter_rows(values_only=True)
            cab = [norm_header(c) for c in (next(filas, ()) or ())]
            try:
                i_doc, i_msg = cab.index("DOCUMENTO"), cab.index("MENSAJEVALIDACION")
            except ValueError:
                raise ValueError(
                    f"{ruta.name} no parece la hoja VALIDACIONIMPORTACION de DGH: le falta "
                    "Documento o MensajeValidacion."
                ) from None
            for f in filas:
                if not f or len(f) <= max(i_doc, i_msg) or f[i_doc] is None:
                    continue
                documento = " ".join(str(f[i_doc]).split())
                if documento.endswith(".0") and documento[:-2].isdigit():
                    documento = documento[:-2]
                mensaje = " ".join(str(f[i_msg] or "").replace("_x000d_", " ").split())
                m = RE_TOPE_DGH.search(mensaje)
                if m:
                    topes[documento].append(a_entero(m.group(1)))
                elif mensaje:
                    otros[documento].append(mensaje)
        finally:
            wb.close()
    return dict(topes), dict(otros)


# ─── 1. Los dobles (DGH-19) ─────────────────────────────────────────────────


def aplicar_dobles(
    registros: list[dict],
    trazas: list[dict],
    servicios: dict[str, list[LineaDgh]],
    repetidos: list[tuple[dict, dict]] | None = None,
) -> list[dict]:
    """Saca los renglones de un servicio glosado más veces de las que está
    facturado, y deja la nota en los que quedan (DGH-19).

    1. Con la misma glosa: si hay más renglones con el valor completo de una
       línea que líneas de ese valor, quedan tantos como líneas.
    2. Con otro código por el mismo valor, si entre todos pasan lo facturado
       del servicio: queda el primero y los demás salen hasta que quepa. DGH
       suma los códigos de un servicio (lote FAMISANAR del 20-NOV).

    Cambia `registros` y `trazas` (uno a uno) en el sitio. Devuelve las trazas
    de los renglones que salieron, con su aviso, para la hoja REVISAR. En
    `repetidos` deja (renglón, traza) de los del paso 2, para que
    `completar_los_dobles` ponga lo suyo en otros servicios.
    """
    lineas: dict[tuple[str, str], Counter] = defaultdict(Counter)
    for factura, suyas in servicios.items():
        for x in suyas:
            lineas[(factura, str(x.codigo or "").strip())][int(x.valor or 0)] += 1
    # 0. El mismo servicio puede estar en el DGH con dos códigos: lo que sobra
    #    de uno pasa al otro antes de contar (DGH-19 cuenta por servicio).
    _repartir_entre_hermanos(registros, trazas, servicios, lineas)
    # 1. La misma glosa repetida.
    grupos: dict[tuple[str, str, str, int], list[int]] = defaultdict(list)
    for p, r in enumerate(registros):
        if r.get("SLNSERPRO") in (None, ""):
            continue
        clave = (
            str(r["CRNCXC"]),
            str(r["SLNSERPRO"]).strip(),
            str(r.get("CRNCONOBJ") or "").strip().upper(),
            int(r["CROVALOBJ"] or 0),
        )
        grupos[clave].append(p)
    sale: set[int] = set()
    salidas: list[dict] = []
    for (factura, codigo, _glosa, valor), posiciones in grupos.items():
        hay = lineas[(factura, codigo)].get(valor, 0)
        if valor <= 0 or not hay or len(posiciones) <= hay:
            continue
        quedan, sobran = posiciones[:hay], posiciones[hay:]
        otros = ", ".join(
            f"{registros[p]['CRNCONOBJ']} {_pesos(registros[p]['CROVALOBJ'])}" for p in sobran
        )
        veces = "vez" if hay == 1 else "veces"
        for p in quedan:
            registros[p]["CRDOBSERV"] = _poner_antes_del_valor(
                registros[p]["CRDOBSERV"],
                f" NOTA: también está glosado por otro código ({otros}), pero no se encuentra "
                "facturada la cantidad necesaria.",
            )
            _agregar_aviso(
                trazas[p],
                f"{AVISO_DOS_VECES}: la entidad glosó {len(posiciones)} veces este servicio por "
                f"{_pesos(valor)} y en el DGH está facturado {hay} {veces}. Queda este renglón, "
                "con la nota en la observación; los demás salen del archivo (regla de Yesid, "
                "23-11-2026, DGH-19).",
            )
        for p in sobran:
            sale.add(p)
            t = dict(trazas[p])
            t["aviso"] = _SEPARADOR.join(
                x
                for x in (
                    f"{AVISO_NO_VA}: es otra glosa del mismo servicio por {_pesos(valor)}, y en el "
                    f"DGH está facturado {hay} {veces}. El renglón que queda lleva la nota "
                    "(regla de Yesid, 23-11-2026, DGH-19).",
                    t.get("aviso") or "",
                )
                if x
            )
            salidas.append(t)
    salidas += _con_otro_codigo(registros, trazas, lineas, sale, repetidos)
    if sale:
        registros[:] = [r for p, r in enumerate(registros) if p not in sale]
        trazas[:] = [t for p, t in enumerate(trazas) if p not in sale]
    return salidas


def _glosa_de(registro: dict) -> str:
    return str(registro.get("CRNCONOBJ") or "").strip().upper()


def _repartir_entre_hermanos(
    registros: list[dict],
    trazas: list[dict],
    servicios: dict[str, list[LineaDgh]],
    lineas: dict[tuple[str, str], Counter],
) -> None:
    """El paso 0 de `aplicar_dobles`: lo que sobra de un código pasa a otro
    código de la misma factura con renglones libres de ese valor: primero el
    que nombra la entidad en su texto, y si no, el mismo servicio con otro
    código (el mismo nombre en el DGH).

    DGH-19 cuenta por servicio, y el DGH puede tener el mismo servicio con dos
    códigos. En la HUS0000580615 (FAMISANAR 23-NOV, 26-11-2026) la APLICACION
    DE CRIOPRECIPITADOS de $65.800 está dos veces con 912003S1 y una con
    912005S1. FAMISANAR la glosó seis veces y el cruce las puso todas en el
    912005S1, así que la regla sacaba cinco, cuando el servicio está facturado
    tres veces. Ahora quedan tres, una en cada renglón, y salen tres. En la
    HUS0000580254 FAMISANAR glosó tres DICLOFENACO con su código U19934768-18,
    que está tres veces en la factura, y el cruce las puso en el 32375-3 (el
    nombre se parecía más): ahora van a su código.

    Cambia el SLNSERPRO de los que pasan, y su traza lo dice.
    """
    nombre: dict[tuple[str, str], str] = {}
    por_nombre: dict[tuple[str, str], list[str]] = defaultdict(list)
    codigos: dict[str, list[tuple[str, set[str]]]] = defaultdict(list)
    for factura, suyas in servicios.items():
        for x in suyas:
            codigos[factura].append((str(x.codigo or "").strip(), x.codigos))
        for x in suyas:
            codigo = str(x.codigo or "").strip()
            if not codigo or (factura, codigo) in nombre:
                continue
            nombre[(factura, codigo)] = norm_desc(x.descripcion)
            por_nombre[(factura, nombre[(factura, codigo)])].append(codigo)
    grupos: dict[tuple[str, str, str, int], list[int]] = defaultdict(list)
    for p, r in enumerate(registros):
        codigo = str(r.get("SLNSERPRO") or "").strip()
        if codigo:
            grupos[(str(r["CRNCXC"]), codigo, _glosa_de(r), int(r["CROVALOBJ"] or 0))].append(p)
    usados = {clave: len(posiciones) for clave, posiciones in grupos.items()}
    for (factura, codigo, glosa, valor), posiciones in list(grupos.items()):
        hay = lineas[(factura, codigo)].get(valor, 0)
        servicio = nombre.get((factura, codigo), "")
        if valor <= 0 or not hay or len(posiciones) <= hay:
            continue
        sobran = posiciones[hay:]

        def mover(p: int, otro: str, porque: str) -> bool:
            if otro == codigo or lineas[(factura, otro)].get(valor, 0) <= usados.get(
                (factura, otro, glosa, valor), 0
            ):
                return False
            registros[p]["SLNSERPRO"] = otro
            trazas[p]["cod_dgh"] = otro
            _agregar_aviso(
                trazas[p],
                f"pasa al {otro}, {porque}: el {codigo} ya tiene {hay} glosa(s) {glosa} por "
                f"{_pesos(valor)}, una por renglón facturado (DGH-19 cuenta por servicio)",
            )
            usados[(factura, otro, glosa, valor)] = usados.get((factura, otro, glosa, valor), 0) + 1
            usados[(factura, codigo, glosa, valor)] -= 1
            return True

        for p in list(sobran):
            dicho = variantes_codigo(trazas[p].get("cod_entidad") if p < len(trazas) else "")
            for otro, suyos in codigos[factura] if dicho else ():
                if dicho & suyos and mover(p, otro, "el código que nombra la entidad"):
                    sobran.remove(p)
                    break
        for otro in por_nombre[(factura, servicio)] if servicio else ():
            for p in list(sobran):
                if not mover(
                    p, otro, "el mismo servicio con otro código en el DGH y por el mismo valor"
                ):
                    break
                sobran.remove(p)


def _con_otro_codigo(
    registros: list[dict],
    trazas: list[dict],
    lineas: dict[tuple[str, str], Counter],
    sale: set[int],
    repetidos: list[tuple[dict, dict]] | None = None,
) -> list[dict]:
    """El paso 2 de `aplicar_dobles`: la misma glosa con otro código.

    Lote FAMISANAR del 20-NOV (25-11-2026). FAMISANAR glosó la RIZOTOMIA de la
    HUS0000582643 ($5.364.200) dos veces por $4.744.340, con CL2301 y con
    SO2301, y DGH devolvió el cargue: «El TOTAL de conceptos objetados al
    servicio 031102H (9.488.680,00) es mayor que el valor del servicio
    (5.364.200,00)». El 23-11 se había dicho que DGH medía cada glosa por
    separado, y no es así. Yesid escogió «Una, con la nota»: queda la primera,
    con la nota del otro código, y la otra sale. Que valga para todo servicio
    glosado así lo propuso Claude. Con valores distintos no se adivina cuál
    bajar: lo avisa `avisos_de_valor`.

    Agrega a `sale` las posiciones que salen y devuelve sus trazas.
    """
    facturado = {clave: sum(v * n for v, n in c.items()) for clave, c in lineas.items()}
    por_servicio: dict[tuple[str, str], list[int]] = defaultdict(list)
    for p, r in enumerate(registros):
        if p not in sale and r.get("SLNSERPRO") not in (None, ""):
            por_servicio[(str(r["CRNCXC"]), str(r["SLNSERPRO"]).strip())].append(p)
    salidas: list[dict] = []
    for clave, posiciones in por_servicio.items():
        tope = facturado.get(clave, 0)
        total = sum(int(registros[p]["CROVALOBJ"] or 0) for p in posiciones)
        if tope <= 0 or total <= tope:
            continue
        por_valor: dict[int, list[int]] = defaultdict(list)
        for p in posiciones:
            por_valor[int(registros[p]["CROVALOBJ"] or 0)].append(p)
        for valor, iguales in por_valor.items():
            queda, sobran = iguales[0], []
            for p in iguales[1:]:
                if valor <= 0 or total <= tope:
                    break
                if _glosa_de(registros[p]) != _glosa_de(registros[queda]):
                    sobran.append(p)
                    total -= valor
            if not sobran:
                continue
            otros = ", ".join(f"{_glosa_de(registros[p])} {_pesos(valor)}" for p in sobran)
            registros[queda]["CRDOBSERV"] = _poner_antes_del_valor(
                registros[queda]["CRDOBSERV"],
                f" NOTA: también está glosado por otro código ({otros}), pero no se encuentra "
                "facturada la cantidad necesaria.",
            )
            _agregar_aviso(
                trazas[queda],
                f"{AVISO_DOS_VECES}: la entidad glosó este servicio por {_pesos(valor)} también "
                f"con otro código ({otros}), y entre todos pasan lo que tiene facturado en el "
                f"DGH ({_pesos(tope)}): DGH suma los códigos de un servicio. Queda este renglón, "
                "con la nota en la observación; el otro sale del archivo (Yesid, 25-11-2026, "
                "DGH-19).",
            )
            for p in sobran:
                sale.add(p)
                t = dict(trazas[p])
                t["aviso"] = _SEPARADOR.join(
                    x
                    for x in (
                        f"{AVISO_NO_VA}: es la misma glosa del servicio por {_pesos(valor)}, con "
                        f"otro código ({_glosa_de(registros[p])}). Con las dos, el servicio pasa "
                        f"lo que tiene facturado en el DGH ({_pesos(tope)}), y DGH suma los "
                        "códigos («El TOTAL de conceptos objetados al servicio…»). El renglón que "
                        "queda lleva la nota (Yesid, 25-11-2026, DGH-19).",
                        t.get("aviso") or "",
                    )
                    if x
                )
                salidas.append(t)
                if repetidos is not None:
                    repetidos.append((dict(registros[p]), t))
    return salidas


def completar_los_dobles(
    registros: list[dict],
    trazas: list[dict],
    servicios: dict[str, list[LineaDgh]],
    repetidos: list[tuple[dict, dict]],
    entidad: str,
    tasas: dict[str, Decimal] | None = None,
    con_copago: Iterable[str] = (),
) -> tuple[int, int]:
    """Pone lo que valía cada glosa repetida con otro código (`repetidos`, de
    `aplicar_dobles`) en servicios de la misma factura con cupo, para que el
    archivo dé lo que glosó la entidad. Devuelve (lo completado, lo que no
    cupo).

    Lote FAMISANAR del 20-NOV (25-11-2026). Con la regla de los dobles, la SO2301
    de la RIZOTOMIA salió y el archivo quedó en $15.199.228. Yesid: «la glosa es
    por 19 y me da un archivo por 15». Se hace como con el copago (OT-11): lo
    que DGH no deja en un servicio va a otros de la misma factura. Lo propuso
    Claude:
    - primero el mismo servicio, hasta lo que vale: DGH mide el total de los
      códigos contra el valor completo del servicio, también con copago («es
      mayor que el valor del servicio (5.364.200,00)»);
    - después los demás servicios de la factura, el de más cupo primero, para
      que salgan pocos renglones;
    - con copago, el cupo de esos otros es lo mínimo que paga la EPS por sus
      líneas (`tasas`, o la más baja si no se sabe), como en el copago: el
      renglón nuevo es el único de su código ahí, y DGH lo mide contra lo que
      paga la EPS;
    - cada renglón nuevo lleva el código de la glosa repetida, y va en BAJA a
      «Para revisar» («COMPLETADO POR LA GLOSA REPETIDA»).

    Los renglones nuevos quedan después del último de su factura, con el mismo
    CDCONSEC. Cambia `registros` y `trazas` en el sitio, y agrega a la traza de
    cada repetido a dónde fue lo suyo.
    """
    tasas = tasas or {}
    copago = set(con_copago)
    completado = falta = 0
    nuevos_por_factura: dict[str, list[tuple[dict, dict]]] = defaultdict(list)
    por_factura: dict[str, list[tuple[dict, dict]]] = defaultdict(list)
    for registro, traza in repetidos:
        por_factura[str(registro["CRNCXC"])].append((registro, traza))
    for factura, suyos in por_factura.items():
        lineas = servicios.get(factura) or []
        tasa = tasas.get(factura) or (TASA_SIN_SABER if factura in copago else None)
        vale: dict[str, int] = defaultdict(int)  # lo facturado
        cupo: dict[str, int] = defaultdict(int)  # lo que paga la EPS, con copago
        nombre: dict[str, str] = {}
        for x in lineas:
            codigo = str(x.codigo or "").strip()
            if not codigo:
                continue
            valor = int(x.valor or 0)
            cantidad = max(int(x.cantidad or 0), 1)
            vale[codigo] += valor
            cupo[codigo] += lo_minimo(cantidad, valor, tasa) if tasa else valor
            nombre.setdefault(codigo, x.descripcion)
        objetado: dict[str, int] = defaultdict(int)
        for r in registros:
            if str(r["CRNCXC"]) == factura:
                objetado[str(r.get("SLNSERPRO") or "").strip()] += int(r["CROVALOBJ"] or 0)
        # En el mismo servicio, hasta lo facturado (el total de los códigos);
        # en otro, hasta lo que paga la EPS (el renglón nuevo, solo).
        libre_total = {k: vale[k] - objetado[k] for k in vale}
        libre_eps = {k: cupo[k] - objetado[k] for k in cupo}
        puestos: dict[tuple[str, str, str], int] = defaultdict(int)
        origen: dict[tuple[str, str, str], list[tuple[str, int]]] = defaultdict(list)
        for registro, traza in suyos:
            servicio = str(registro["SLNSERPRO"]).strip()
            glosa = _glosa_de(registro)
            resto = int(registro["CROVALOBJ"] or 0)
            por = registro.get("_por") or "doble"
            etiqueta = AVISO_COMPLETADO_TOPE if por == "tope" else AVISO_COMPLETADO_DOBLE

            def libre(k: str, servicio: str = servicio) -> int:
                if k == servicio:
                    return libre_total.get(k, 0)
                return min(libre_eps.get(k, 0), libre_total.get(k, 0))

            candidatos = [servicio] + sorted(
                (k for k in libre_eps if k != servicio), key=lambda k: (-libre(k), k)
            )
            a_donde: list[tuple[str, int]] = []
            for k in candidatos:
                if resto <= 0:
                    break
                pone = min(libre(k), resto)
                if pone <= 0:
                    continue
                libre_total[k] = libre_total.get(k, 0) - pone
                libre_eps[k] = libre_eps.get(k, 0) - pone
                resto -= pone
                puestos[(k, glosa, por)] += pone
                origen[(k, glosa, por)].append((servicio, int(registro["CROVALOBJ"] or 0)))
                a_donde.append((k, pone))
            completado += int(registro["CROVALOBJ"] or 0) - resto
            falta += resto
            destino = (
                "lo suyo se completa en "
                + ", ".join(f"{k} ({_pesos(v)})" for k, v in a_donde)
                + f" («{etiqueta}»)"
                if a_donde
                else ""
            )
            if resto:
                destino += (
                    "; " if destino else ""
                ) + f"{_pesos(resto)} no caben en ningún servicio de la factura: NO CUADRA"
            _agregar_aviso(traza, destino[:1].upper() + destino[1:] + ".")
        origen_servicios = {str(r["SLNSERPRO"]).strip() for r, _ in suyos}
        plantilla = next(r for r in reversed(registros) if str(r["CRNCXC"]) == factura)
        for (k, glosa, por), valor in puestos.items():
            de_donde = ", ".join(dict.fromkeys(s for s, _ in origen[(k, glosa, por)]))
            registro = dict(plantilla)
            registro["CRNCONOBJ"] = glosa
            registro["SLNSERPRO"] = k
            registro["CROVALOBJ"] = valor
            registro["CRDOBSERV"] = (
                f"{glosa} {nombre.get(k, k)}: {entidad} glosó {de_donde} por más de lo que tiene "
                "facturado en el DGH, y DGH no deja que la glosa de un servicio pase lo que vale: "
                f"{MARCA_COMPLETADO}${valor}"
                if por == "tope"
                else f"{glosa} {nombre.get(k, k)}: {entidad} glosó {de_donde} también por {glosa}, "
                "y DGH no deja que los códigos de glosa de un servicio pasen lo que vale: se "
                f"completa en este servicio para cuadrar con la glosa${valor}"
            )
            nuevos_por_factura[factura].append(
                (
                    registro,
                    {
                        "factura": factura,
                        "codigo_objecion": glosa,
                        "valor": valor,
                        "cod_entidad": "",
                        "desc_entidad": "",
                        "unitario_entidad": "",
                        "cod_dgh": k,
                        "servicio_dgh": nombre.get(k, k),
                        "unitario_dgh": "",
                        "centro_costo": "",
                        "confianza": "BAJA",
                        "motivos": (
                            f"completado por el tope de {de_donde}"
                            if por == "tope"
                            else f"completado por la glosa repetida de {de_donde}"
                        ),
                        "puntaje": 0,
                        "aviso": (
                            f"{AVISO_COMPLETADO_TOPE}: aquí van {_pesos(valor)} de la {glosa} de "
                            f"{de_donde}, que {entidad} glosó por más de lo que ese servicio tiene "
                            "facturado en el DGH (DGH-09). Se completa aquí para que el archivo dé "
                            "el total de la glosa. Cupo: "
                            f"{_pesos(vale[k] if k in origen_servicios else cupo[k])}. Confirmar "
                            "antes de subir."
                            if por == "tope"
                            else f"{AVISO_COMPLETADO_DOBLE}: aquí van {_pesos(valor)} de la {glosa} "
                            f"de {de_donde}, que {entidad} glosó por el mismo valor con otro "
                            "código; con los dos, ese servicio pasa lo que vale, y DGH suma los "
                            "códigos. Se completa aquí para que el archivo dé el total de la "
                            "glosa. Cupo: "
                            f"{_pesos(vale[k] if k in origen_servicios else cupo[k])}. Confirmar "
                            "antes de subir."
                        ),
                        "observacion": "",
                    },
                )
            )
    if nuevos_por_factura:
        ultima: dict[str, int] = {}
        for p, r in enumerate(registros):
            ultima[str(r["CRNCXC"])] = p
        regs, trs = [], []
        for p, (r, t) in enumerate(zip(registros, trazas, strict=True)):
            regs.append(r)
            trs.append(t)
            if ultima.get(str(r["CRNCXC"])) == p:
                for nuevo, traza in nuevos_por_factura.get(str(r["CRNCXC"]), []):
                    regs.append(nuevo)
                    trs.append(traza)
        registros[:] = regs
        trazas[:] = trs
    return completado, falta


def topar_al_facturado(
    registros: list[dict],
    trazas: list[dict],
    servicios: dict[str, list[LineaDgh]],
) -> tuple[list[tuple[dict, dict]], list[dict]]:
    """Lo objetado de un servicio no pasa lo que tiene facturado en el DGH, ni
    en un renglón ni en la suma de sus códigos de glosa (DGH-09; DGH suma los
    códigos).

    Yesid lo repitió el 23-11-2026 con FAMISANAR: «El valor del servicio en el
    archivo objeciones no puede superar al estipulado en el excel llamado
    servicios facturados». Va después de los dobles y del copago, para lo que
    ellos no arreglan: valores distintos, o un solo código que pasa el servicio.
    En el lote FAMISANAR del 23-NOV (26-11-2026), la METILPREDNISOLONA de la
    HUS0000582560 ($538.288, 8 unidades) glosada por $564.869 con SO0701, y la
    sala de yesos de la HUS0000578870 ($100.300) glosada con CO0601 por $100.300
    y con TA0501 por $100.

    Lo que sobra se baja del último renglón del servicio hacia atrás. Un
    renglón que quedaría en cero sale entero: DGH no recibe una objeción en
    cero. Devuelve (lo bajado, las trazas de los que salieron): lo bajado va
    como (renglón con ese valor, su traza), marcado `_por="tope"`, para que
    `completar_los_dobles` lo ponga en otro servicio de la misma factura, como
    pidió Yesid al ver un archivo topado: «ya no me coincide el valor de lo
    glosado». Cambia `registros` y `trazas` (uno a uno) en el sitio.
    """
    facturado: dict[tuple[str, str], int] = defaultdict(int)
    for factura, suyas in servicios.items():
        for x in suyas:
            facturado[(factura, str(x.codigo or "").strip())] += int(x.valor or 0)
    por_servicio: dict[tuple[str, str], list[int]] = defaultdict(list)
    for p, r in enumerate(registros):
        codigo = str(r.get("SLNSERPRO") or "").strip()
        if codigo:
            por_servicio[(str(r["CRNCXC"]), codigo)].append(p)
    bajado: list[tuple[dict, dict]] = []
    salidas: list[dict] = []
    sale: set[int] = set()
    for clave, posiciones in por_servicio.items():
        tope = facturado.get(clave, 0)
        total = sum(int(registros[p]["CROVALOBJ"] or 0) for p in posiciones)
        if tope <= 0 or total <= tope:
            continue
        sobra = total - tope
        for p in reversed(posiciones):
            if sobra <= 0:
                break
            antes = int(registros[p]["CROVALOBJ"] or 0)
            baja = min(antes, sobra)
            if baja <= 0:
                continue
            sobra -= baja
            copia = dict(registros[p])
            copia["CROVALOBJ"] = baja
            copia["_por"] = "tope"
            if baja == antes:
                sale.add(p)
                t = dict(trazas[p])
                t["aviso"] = _SEPARADOR.join(
                    x
                    for x in (
                        f"{AVISO_NO_VA}: con este renglón, lo objetado del servicio "
                        f"({_pesos(total)}) pasa lo que tiene facturado en el DGH "
                        f"({_pesos(tope)}). Sale entero y lo suyo se completa en otro servicio "
                        "de la factura (DGH-09).",
                        t.get("aviso") or "",
                    )
                    if x
                )
                salidas.append(t)
                bajado.append((copia, t))
                continue
            despues = antes - baja
            registros[p]["CROVALOBJ"] = despues
            registros[p]["CRDOBSERV"] = _cambiar_valor_final(registros[p]["CRDOBSERV"], despues)
            trazas[p]["valor"] = despues
            _agregar_aviso(
                trazas[p],
                f"{AVISO_TOPE}: antes {_pesos(antes)}, ahora {_pesos(despues)}. Lo objetado del "
                f"servicio ({_pesos(total)}) pasaba lo que tiene facturado en el DGH "
                f"({_pesos(tope)}), y DGH lo devuelve; los {_pesos(baja)} que se bajaron se "
                "completan en otro servicio de la factura (DGH-09).",
            )
            bajado.append((copia, trazas[p]))
    if sale:
        registros[:] = [r for p, r in enumerate(registros) if p not in sale]
        trazas[:] = [t for p, t in enumerate(trazas) if p not in sale]
    return bajado, salidas


def aviso_del_tope(bajado: list[tuple[dict, dict]], entidad: str, no_cabe: int = 0) -> list[str]:
    """El aviso del lote para la pantalla: qué servicios se ajustaron a lo
    facturado, y lo que no cupo en ningún otro servicio de su factura."""
    if not bajado:
        return []
    servicios = {(str(r["CRNCXC"]), str(r["SLNSERPRO"]).strip()) for r, _ in bajado}
    total = sum(int(r["CROVALOBJ"] or 0) for r, _ in bajado)
    cuales = ", ".join(f"{f} {s}" for f, s in sorted(servicios)[:6])
    fin = (
        f" De eso, {_pesos(no_cabe)} no caben en ningún servicio de su factura: NO CUADRA."
        if no_cabe
        else ""
    )
    return [
        f"{len(servicios)} servicio(s) glosados por más de lo que tienen facturado en el DGH "
        f"({cuales}): {entidad} los glosó por {_pesos(total)} de más, y DGH no deja pasar lo que "
        "vale el servicio. Se ajustaron a lo facturado y esa plata se completa en otros servicios "
        f"de la misma factura («{AVISO_COMPLETADO_TOPE}», en «Para revisar») (DGH-09).{fin}"
    ]


# ─── 2. El tope por el copago ───────────────────────────────────────────────


@dataclass
class Ajuste:
    """Un renglón que se bajó a lo que paga la EPS."""

    posicion: int
    antes: int
    despues: int
    mensaje: int
    lineas: list[int]
    tope: int
    por_que: str


def tasa_del_copago(mensajes: list[int], lineas: list[tuple[int, int]]) -> Decimal | None:
    """La parte de la EPS que explica más mensajes de una factura: el mensaje
    vale lo que paga la EPS por una línea con copago, como lo redondea DGH.
    None si ningún mensaje lo deja saber."""
    cuenta: Counter = Counter()
    for v in mensajes:
        for tasa in TASAS_EPS:
            if any(v != valor and v == como_dgh(c, valor, tasa) for c, valor in lineas):
                cuenta[tasa] += 1
    if not cuenta:
        return None
    mejor = max(cuenta.values())
    return next(t for t in TASAS_EPS if cuenta[t] == mejor)


def topes_del_documento(
    posiciones: list[int],
    registros: list[dict],
    lineas_de: Callable[[str], list[tuple[int, int]]],
    mensajes: list[int],
    tasa: Decimal,
) -> tuple[list[Ajuste], int] | None:
    """(Los renglones de una factura que bajan, cuántos mensajes no cambiaron
    nada), por los mensajes de DGH.

    `posiciones` son los renglones de la factura, en el orden del archivo, y
    `lineas_de(código)` las líneas del export de ese código, (cantidad, valor).
    Cada mensaje va al siguiente servicio con glosa (en el orden en que DGH lo
    valida: el de su primer renglón) que pasa de V y en el que V es lo que paga
    la EPS por una línea: el 100 %, la parte de la EPS o, con una parte del
    copago, algo entre las dos. Se prefiere el que cuadra exacto: 4.515 es la
    DIPIRONA de 3 × 1.700 al 88,5 %, no una parte del copago de la DEXTROSA.

    Un mensaje cuyo servicio, con lo mínimo de cada línea, cabe entero no
    cambia nada: el export no alcanza para saber cuánto paga la EPS, y se
    cuenta para avisarlo.

    Devuelve None si algún mensaje no tiene a qué servicio ir: entonces no se
    usa ninguno de esa factura.
    """
    valor = {p: int(registros[p]["CROVALOBJ"] or 0) for p in posiciones}
    grupos: dict[tuple[str, str], list[int]] = {}
    for p in posiciones:
        r = registros[p]
        clave = (str(r.get("SLNSERPRO") or "").strip(), str(r.get("CRNCONOBJ") or "").strip())
        grupos.setdefault(clave, []).append(p)
    orden = list(grupos)

    def suma(g: tuple[str, str]) -> int:
        return sum(valor[p] for p in grupos[g])

    ajustes: list[Ajuste] = []
    sin_cambio = 0
    k = 0
    for v in mensajes:

        def exacto(g: tuple[str, str], v: int = v) -> bool:
            return any(v in (val, como_dgh(c, val, tasa)) for c, val in lineas_de(g[0]))

        def parcial(g: tuple[str, str], v: int = v) -> bool:
            return any(
                lo_minimo(c, val, tasa) - HOLGURA_COPAGO <= v <= val for c, val in lineas_de(g[0])
            )

        resto = [j for j in range(k, len(orden)) if suma(orden[j]) > v]
        elegido = next((j for j in resto if exacto(orden[j])), None)
        if elegido is None:
            elegido = next((j for j in resto if parcial(orden[j])), None)
        if elegido is None:
            return None
        k = elegido + 1
        codigo = orden[elegido][0]
        ls = lineas_de(codigo)
        s = suma(orden[elegido])
        # La línea del mensaje: la que vale V completa; si no, la que con
        # copago da V; si no, la que con una parte del copago puede dar V.
        idx = next(
            (i for i, (c, val) in enumerate(ls) if v == val),
            next(
                (i for i, (c, val) in enumerate(ls) if v == como_dgh(c, val, tasa)),
                next(
                    i
                    for i, (c, val) in enumerate(ls)
                    if lo_minimo(c, val, tasa) - HOLGURA_COPAGO <= v <= val
                ),
            ),
        )
        cant_m, val_m = ls[idx]
        al_100 = v == val_m
        exacto_tasa = v == como_dgh(cant_m, val_m, tasa)
        # Lo que paga la EPS por cada línea: V la del mensaje (y las iguales a
        # ella, si V es exacto con el copago), lo mínimo las demás.
        paga = [
            v
            if i == idx or (exacto_tasa and (c, val) == (cant_m, val_m))
            else lo_minimo(c, val, tasa)
            for i, (c, val) in enumerate(ls)
        ]
        tope = min(s, sum(paga))
        if tope >= s:
            # DGH lo rechazó y, con lo mínimo de cada línea, cabe: el export no
            # alcanza para saber cuánto paga la EPS. No se toca (y se avisa).
            sin_cambio += 1
            continue
        filas_g = grupos[orden[elegido]]
        libres = list(range(len(ls)))
        asignado: dict[int, int] = {}
        # La línea del mensaje, al último renglón de su valor.
        for p in reversed(filas_g):
            if valor[p] == val_m and idx in libres:
                asignado[p] = idx
                libres.remove(idx)
                break
        for p in filas_g:
            if p in asignado:
                continue
            j = next((x for x in libres if ls[x][1] == valor[p]), None)
            if j is not None:
                asignado[p] = j
                libres.remove(j)
        nuevos = {
            p: min(valor[p], paga[asignado[p]]) if p in asignado else valor[p] for p in filas_g
        }
        quitar = sum(nuevos.values()) - tope
        for p in sorted(filas_g, key=lambda p: (-nuevos[p], -p)):
            if quitar <= 0:
                break
            baja = min(quitar, nuevos[p])
            nuevos[p] -= baja
            quitar -= baja
        otras = len(ls) > 1
        por_que = (
            "una sola línea: el tope es el del mensaje de DGH"
            if not otras
            else "la línea del mensaje la paga completa; las demás, a lo mínimo"
            if al_100
            else "el mensaje es lo que paga la EPS de su línea; las demás, a lo mínimo"
            if exacto_tasa
            else "el mensaje es una parte del copago de su línea; las demás, a lo mínimo"
        )
        for p in filas_g:
            if nuevos[p] != valor[p]:
                ajustes.append(
                    Ajuste(p, valor[p], nuevos[p], v, [val for _, val in ls], tope, por_que)
                )
    return ajustes, sin_cambio


# ─── 3. Completar lo que el tope bajó ───────────────────────────────────────


def clase_del_servicio(linea: LineaDgh) -> str | None:
    """«insumo» (FMQ, FMO, OPF), «medicamento» (un CUM con su código de
    medicamento) o None: un procedimiento, o algo que no se sabe qué es. Solo
    los dos primeros reciben lo completado."""
    codigo = str(linea.codigo or "").strip().upper()
    if codigo.startswith(_PREFIJOS_INSUMO):
        return "insumo"
    if linea.cod_med and _RE_CUM.fullmatch(codigo):
        return "medicamento"
    return None


def codigo_para(codigo_origen: str, clase: str | None) -> str:
    """La glosa del servicio que se completa: el concepto del renglón topado
    con la causal de la clase del que recibe (06 dispositivos, 07
    medicamentos), si el Manual la tiene; si no, la misma del renglón topado."""
    codigo = str(codigo_origen or "").strip().upper()
    m = _RE_CODIGO_GLOSA.fullmatch(codigo)
    if not m or clase is None:
        return codigo
    causal = "06" if clase == "insumo" else "07"
    for candidato in (f"{m.group(1)}{causal}{m.group(3)}", f"{m.group(1)}{causal}01"):
        if candidato in MANUAL:
            return candidato
    return codigo


@dataclass
class Completado:
    """Un renglón nuevo, con lo que el tope bajó en otros servicios."""

    factura: str
    codigo: str
    nombre: str
    clase: str
    valor: int
    cupo: int
    origen: list[tuple[str, str, int]]  # (servicio topado, su glosa, cuánto)


def completar(
    factura: str,
    ajustes: list[Ajuste],
    registros: list[dict],
    lineas: list[LineaDgh],
    tasa: Decimal,
) -> tuple[list[Completado], int, dict[int, list[tuple[str, int]]]]:
    """([renglones nuevos], lo que no cupo, {renglón topado: [(a dónde, cuánto)]})
    de una factura.

    Lo que el tope bajó a cada renglón va, en el orden de los mensajes, a los
    medicamentos e insumos de la factura que la entidad no glosó: primero los
    de su misma clase, después el de más cupo libre. El cupo de cada uno es lo
    mínimo que paga la EPS por sus líneas.

    Si los insumos y medicamentos no alcanzan, lo que falta va a los demás
    servicios de la factura que la entidad no glosó (procedimientos,
    laboratorios, estancias), el de más cupo primero. Lo pidió Yesid el
    27-11-2026 con la HUS0000587914 (FAMISANAR 23-NOV), donde la RESECCION
    bajó $216.882 y los insumos solo recibían $16.195: «acomodar todo para que
    cuadre con los servicios».
    """
    glosados = {
        str(r.get("SLNSERPRO") or "").strip() for r in registros if str(r["CRNCXC"]) == factura
    }
    cupo: dict[str, int] = defaultdict(int)
    nombre: dict[str, str] = {}
    clase: dict[str, str] = {}
    clase_de_codigo: dict[str, str | None] = {}
    for x in lineas:
        codigo = str(x.codigo or "").strip()
        c = clase_del_servicio(x)
        clase_de_codigo.setdefault(codigo, c)
        if not codigo or codigo in glosados or c is None:
            continue
        cupo[codigo] += lo_minimo(x.cantidad, x.valor, tasa)
        nombre.setdefault(codigo, x.descripcion)
        clase[codigo] = c
    # Los demás servicios que la entidad no glosó, por si no alcanzan.
    cupo_otros: dict[str, int] = defaultdict(int)
    for x in lineas:
        codigo = str(x.codigo or "").strip()
        if not codigo or codigo in glosados or clase_del_servicio(x) is not None:
            continue
        cupo_otros[codigo] += lo_minimo(x.cantidad, x.valor, tasa)
        nombre.setdefault(codigo, x.descripcion)
        clase.setdefault(codigo, "servicio")
    usado: dict[str, int] = defaultdict(int)
    origen: dict[str, list[tuple[str, str, int]]] = defaultdict(list)
    destino: dict[int, list[tuple[str, int]]] = defaultdict(list)
    falta = 0
    for a in ajustes:
        r = registros[a.posicion]
        cod_t = str(r.get("SLNSERPRO") or "").strip()
        clase_t = clase_de_codigo.get(cod_t)
        resto = a.antes - a.despues
        candidatos = sorted(cupo, key=lambda k: (clase[k] != clase_t, -(cupo[k] - usado[k]), k))
        candidatos += sorted(cupo_otros, key=lambda k: (-(cupo_otros[k] - usado[k]), k))
        for k in candidatos:
            if resto <= 0:
                break
            libre = (cupo.get(k) or cupo_otros.get(k, 0)) - usado[k]
            if libre <= 0:
                continue
            pone = min(libre, resto)
            usado[k] += pone
            origen[k].append((cod_t, str(r.get("CRNCONOBJ") or ""), pone))
            destino[a.posicion].append((k, pone))
            resto -= pone
        falta += max(resto, 0)
    nuevos = [
        Completado(
            factura, k, nombre[k], clase[k], usado[k], cupo.get(k) or cupo_otros[k], origen[k]
        )
        for k in [*cupo, *cupo_otros]
        if usado[k] > 0
    ]
    nuevos.sort(key=lambda c: -c.valor)
    return nuevos, falta, dict(destino)


def _renglon_completado(c: Completado, plantilla: dict, entidad: str) -> tuple[dict, dict]:
    """(registro, traza) del renglón nuevo: copia la factura de `plantilla`."""
    por_glosa: dict[str, int] = defaultdict(int)
    por_servicio: dict[str, int] = defaultdict(int)
    for servicio, glosa, valor in c.origen:
        por_glosa[glosa] += valor
        por_servicio[servicio] += valor
    glosa_mayor = max(por_glosa, key=lambda g: (por_glosa[g], g))
    # Un procedimiento lleva la misma glosa del renglón topado.
    codigo = codigo_para(glosa_mayor, c.clase if c.clase in ("insumo", "medicamento") else None)
    de_donde = ", ".join(por_servicio)
    registro = dict(plantilla)
    registro["CRNCONOBJ"] = codigo
    registro["SLNSERPRO"] = c.codigo
    registro["CROVALOBJ"] = c.valor
    registro["CRDOBSERV"] = (
        f"{codigo} {c.nombre}: {entidad} glosó también el copago de {de_donde}, que DGH no deja "
        f"objetar allí: se completa en este servicio para cuadrar con la glosa${c.valor}"
    )
    detalle = ", ".join(f"{s} ({_pesos(v)})" for s, v in por_servicio.items())
    traza = {
        "factura": c.factura,
        "codigo_objecion": codigo,
        "valor": c.valor,
        "cod_entidad": "",
        "desc_entidad": "",
        "unitario_entidad": "",
        "cod_dgh": c.codigo,
        "servicio_dgh": c.nombre,
        "unitario_dgh": "",
        "centro_costo": "",
        "confianza": "BAJA",
        "motivos": f"completado por el copago: {entidad} no glosó este servicio",
        "puntaje": 0,
        "aviso": (
            f"{AVISO_COMPLETADO}: aquí van {_pesos(c.valor)} que {entidad} glosó de más en "
            f"{detalle}, donde DGH no deja objetar el copago del paciente. Se completa en este "
            f"servicio, que {entidad} no glosó, para que el archivo dé el total de la glosa. Cupo: "
            f"{_pesos(c.cupo)} (lo mínimo que paga {entidad} por sus líneas). Confirmar antes de "
            "subir."
        ),
        "observacion": "",
    }
    return registro, traza


# ─── Todo junto ─────────────────────────────────────────────────────────────


@dataclass
class ResultadoCopago:
    """Lo que pasó en una factura con los mensajes de DGH."""

    factura: str
    documento: str
    mensajes: int
    tasa: Decimal | None
    ajustados: int = 0
    bajado: int = 0
    completados: int = 0
    falta: int = 0
    sin_usar: bool = False
    sin_cambio: int = 0
    sin_copago: bool = False


def topar_y_completar(
    registros: list[dict],
    trazas: list[dict],
    servicios: dict[str, list[LineaDgh]],
    mensajes: dict[str, list[int]],
    entidad: str,
    con_copago: Iterable[str] = (),
) -> list[ResultadoCopago]:
    """Pone el tope de los mensajes de DGH y completa lo que bajó.

    Cambia `registros` y `trazas` (uno a uno) en el sitio: los renglones
    nuevos quedan después del último de su factura, con el mismo CDCONSEC.

    Lo que bajó se completa solo en las facturas con copago: las de
    `con_copago` (el saldo menor que lo facturado) y las que los mensajes
    muestran con copago (`tasa_del_copago`). Yesid lo decidió para el copago
    (OT-11); en otra factura, lo que baja queda como NO CUADRA, con su aviso.
    """
    copago = set(con_copago)
    por_documento: dict[str, list[int]] = defaultdict(list)
    for p, r in enumerate(registros):
        por_documento[" ".join(str(r.get("CDCONSEC") or "").split())].append(p)
    resultados: list[ResultadoCopago] = []
    nuevos_por_factura: dict[str, list[tuple[dict, dict]]] = {}
    for documento, topes in mensajes.items():
        posiciones = por_documento.get(documento)
        if not posiciones:
            continue
        factura = str(registros[posiciones[0]]["CRNCXC"])
        suyas = servicios.get(factura) or []

        def lineas_de(codigo: str, suyas: list[LineaDgh] = suyas) -> list[tuple[int, int]]:
            return [
                (max(int(x.cantidad or 0), 1), int(x.valor or 0))
                for x in suyas
                if str(x.codigo or "").strip() == codigo
            ]

        todas = [(max(int(x.cantidad or 0), 1), int(x.valor or 0)) for x in suyas]
        tasa = tasa_del_copago(topes, todas)
        res = ResultadoCopago(factura, documento, len(topes), tasa)
        resultados.append(res)
        hecho = topes_del_documento(posiciones, registros, lineas_de, topes, tasa or TASA_SIN_SABER)
        if hecho is None:
            res.sin_usar = True
            continue
        ajustes, res.sin_cambio = hecho
        for a in ajustes:
            r = registros[a.posicion]
            r["CROVALOBJ"] = a.despues
            r["CRDOBSERV"] = _cambiar_valor_final(r["CRDOBSERV"], a.despues)
            trazas[a.posicion]["valor"] = a.despues
            res.ajustados += 1
            res.bajado += a.antes - a.despues
        if factura in copago or tasa is not None:
            completados, falta, destino = completar(
                factura, ajustes, registros, suyas, tasa or TASA_SIN_SABER
            )
        else:
            res.sin_copago = True
            completados, falta, destino = [], sum(a.antes - a.despues for a in ajustes), {}
        res.falta = falta
        res.completados = len(completados)
        for a in ajustes:
            puestos = destino.get(a.posicion, [])
            cupo_bajado = a.antes - a.despues
            a_donde = (
                "se completan en " + " y ".join(f"{cod} ({_pesos(v)})" for cod, v in puestos)
                if puestos
                else "no se completan: la factura no muestra copago"
                if res.sin_copago
                else "no caben en ningún servicio de la factura"
            )
            if puestos and sum(v for _, v in puestos) < cupo_bajado:
                a_donde += (
                    f"; {_pesos(cupo_bajado - sum(v for _, v in puestos))} no caben en ningún "
                    "servicio de la factura"
                )
            porque = (
                f"DGH no deja objetar más de lo que vale el servicio en la cuenta de {entidad}"
                if res.sin_copago
                else f"el paciente pagó copago y DGH no deja objetar más de lo que paga {entidad} "
                "por el servicio"
            )
            _agregar_aviso(
                trazas[a.posicion],
                f"{AVISO_AJUSTADO}: {entidad} objetó {_pesos(a.antes)}, pero {porque} (dijo "
                f"{_pesos(a.mensaje)}). Queda en {_pesos(a.despues)}, y los "
                f"{_pesos(a.antes - a.despues)} {a_donde}. ({a.por_que}.)",
            )
        plantilla = registros[posiciones[-1]]
        nuevos_por_factura[factura] = [
            _renglon_completado(c, plantilla, entidad) for c in completados
        ]
    if nuevos_por_factura:
        ultima: dict[str, int] = {}
        for p, r in enumerate(registros):
            ultima[str(r["CRNCXC"])] = p
        regs, trs = [], []
        for p, (r, t) in enumerate(zip(registros, trazas, strict=True)):
            regs.append(r)
            trs.append(t)
            factura = str(r["CRNCXC"])
            if ultima.get(factura) == p:
                for nuevo, traza in nuevos_por_factura.get(factura, []):
                    regs.append(nuevo)
                    trs.append(traza)
        registros[:] = regs
        trazas[:] = trs
    return resultados


def avisos_del_copago(
    con_copago: dict[str, tuple[int, int]],
    resultados: list[ResultadoCopago],
    documentos_del_lote: set[str],
    mensajes: dict[str, list[int]],
    otros: dict[str, list[str]],
    entidad: str,
    hubo_errores: bool,
) -> list[str]:
    """Lo que la pantalla dice del copago y del archivo de errores."""
    avisos: list[str] = []
    por_factura = {r.factura: r for r in resultados}
    for factura, (facturado, saldo) in con_copago.items():
        if factura in por_factura:
            continue
        diferencia = facturado - saldo
        texto = (
            f"{factura} tiene copago: lo facturado es {_pesos(facturado)} y el saldo "
            f"{_pesos(saldo)} ({_pesos(diferencia)} los pagó el paciente o se abonaron). DGH no "
            f"deja objetar más de lo que paga {entidad} por cada servicio."
        )
        if hubo_errores:
            texto += " El archivo de errores no trae mensajes de valor de esta factura."
        else:
            texto += (
                " Si al subir el archivo DGH contesta «El VALOR OBJECION no puede ser mayor al "
                "valor del servicio», vuelva a armarlo con los mismos dos archivos y el de errores "
                "de DGH: el motor pone el tope y completa lo que no cabe."
            )
        avisos.append(texto)
    for r in resultados:
        if r.sin_usar:
            avisos.append(
                f"{r.factura} (documento {r.documento}): los {r.mensajes} mensajes de valor de DGH "
                "no se pudieron ubicar con certeza en sus servicios, y no se usaron. ¿El archivo "
                "de errores es el del cargue de este mismo lote, armado con estos mismos archivos?"
            )
            continue
        if r.sin_copago:
            texto = (
                f"{r.factura} (documento {r.documento}): DGH devolvió {r.mensajes} «El VALOR "
                "OBJECION no puede ser mayor al valor del servicio», y la factura no muestra "
                f"copago (el saldo no es menor que lo facturado). Se ajustaron {r.ajustados} "
                "renglón(es) a lo que dijo DGH. Lo que baja no se completó en otros servicios: "
                "eso se decidió para el copago (OT-11). NO CUADRA por "
                f"{_pesos(r.falta)}: mírelo con la factura de la entidad en DGH."
            )
            if r.sin_cambio:
                texto += f" En {r.sin_cambio} mensaje(s) no se le cambió nada al servicio."
            avisos.append(texto)
            continue
        porcentaje = (
            f"el paciente pagó el {_porcentaje(r.tasa)}"
            if r.tasa is not None
            else "no se pudo saber el porcentaje del copago: se tomó el "
            f"{_porcentaje(TASA_SIN_SABER)}, el más alto, para no pasarse"
        )
        texto = (
            f"{r.factura} (documento {r.documento}): DGH devolvió {r.mensajes} «El VALOR OBJECION "
            f"no puede ser mayor al valor del servicio» por el copago ({porcentaje}). Se ajustaron "
            f"{r.ajustados} renglón(es) a lo que paga {entidad}"
        )
        if r.completados:
            texto += (
                f", y los {_pesos(r.bajado - r.falta)} que no caben se completaron en "
                f"{r.completados} servicio(s) de la misma factura que {entidad} no glosó, primero "
                "insumos y medicamentos (COMPLETADO POR EL COPAGO, en «Para revisar»)"
            )
        texto += "."
        if r.falta:
            texto += (
                f" Faltan {_pesos(r.falta)} que no caben en ningún servicio de la factura: esa "
                f"plata queda por fuera, NO CUADRA por {_pesos(r.falta)}."
            )
        elif r.bajado:
            texto += f" La factura sigue dando lo que glosó {entidad}."
        if r.sin_cambio:
            texto += (
                f" En {r.sin_cambio} mensaje(s), con lo mínimo de cada línea el servicio cabe y no "
                "se le cambió nada: el export no alcanza para saber cuánto paga la EPS. Mírelo con "
                "la factura de la entidad en DGH (FCRPFacturaEntidad)."
            )
        avisos.append(texto)
    sueltos = sorted(set(mensajes) - documentos_del_lote, key=lambda d: (len(d), d))
    if sueltos:
        avisos.append(
            f"El archivo de errores trae el documento {', '.join(sueltos)}, que no está en este "
            "lote: ¿es el archivo de errores de este mismo lote? Esos mensajes no se usaron."
        )
    otros_mensajes = [m for d in otros.values() for m in d]
    if otros_mensajes:
        ejemplo = otros_mensajes[0]
        avisos.append(
            f"El archivo de errores trae además {len(otros_mensajes)} mensaje(s) que no son de "
            f"valor (por ejemplo «{ejemplo[:160]}»): el motor no los corrige; revíselos."
        )
    return avisos


def aviso_de_los_dobles(salidas: list[dict], entidad: str, completado: int = 0) -> list[str]:
    """El aviso del lote con lo que salió por la regla de los dobles, y lo que
    se completó en otros servicios (`completar_los_dobles`)."""
    if not salidas:
        return []
    total = sum(int(t.get("valor") or 0) for t in salidas)
    falta = total - completado
    facturas = list(dict.fromkeys(str(t.get("factura") or "") for t in salidas))
    cuales = ", ".join(facturas[:10]) + (
        f" y {len(facturas) - 10} más" if len(facturas) > 10 else ""
    )
    texto = (
        f"{len(salidas)} renglón(es) salen del archivo ({cuales}): {entidad} glosó el mismo "
        "servicio más veces de las que está facturado en el DGH, con el mismo código o con otro "
        "por el mismo valor (DGH suma los códigos de un servicio). Queda lo que cabe en lo "
        "facturado, con la nota en la observación (regla de Yesid, DGH-19)."
    )
    if completado:
        texto += (
            f" Lo de las glosas repetidas con otro código ({_pesos(completado)}) se completó en "
            f"otros servicios de la misma factura («{AVISO_COMPLETADO_DOBLE}», en «Para "
            "revisar»)."
        )
    if falta > 0:
        texto += f" El archivo queda {_pesos(falta)} por debajo de lo que glosó {entidad}."
    else:
        texto += f" El archivo da lo que glosó {entidad}."
    return [texto + f" Los que salen están en «Para revisar» como «{AVISO_NO_VA}»."]


def avisos_del_total(
    registros: list[dict], otros: dict[str, list[str]], entidad: str
) -> tuple[list[str], dict[str, list[str]]]:
    """Los «El TOTAL de conceptos objetados al servicio X (T) es mayor que el
    valor del servicio (V)» del archivo de errores: dice si con el archivo de
    ahora el servicio ya cabe. Devuelve esos avisos y los demás mensajes, que
    siguen sin corregirse."""
    factura_de = {" ".join(str(r["CDCONSEC"]).split()): str(r["CRNCXC"]) for r in registros}
    resto: dict[str, list[str]] = {}
    vistos: set[tuple[str, str]] = set()
    avisos: list[str] = []
    for documento, mensajes in otros.items():
        for mensaje in mensajes:
            m = RE_TOTAL_DGH.search(mensaje)
            if not m:
                resto.setdefault(documento, []).append(mensaje)
                continue
            servicio, antes, vale = m.group(1), a_entero(m.group(2)), a_entero(m.group(3))
            if (documento, servicio) in vistos:
                continue
            vistos.add((documento, servicio))
            factura = factura_de.get(documento, "")
            if not factura:
                avisos.append(
                    f"El archivo de errores trae el documento {documento} («El TOTAL de "
                    f"conceptos objetados al servicio {servicio}…»), que no está en este lote: "
                    "¿es el archivo de errores de este mismo lote? No se usó."
                )
                continue
            ahora = sum(
                int(r["CROVALOBJ"] or 0)
                for r in registros
                if str(r["CRNCXC"]) == factura and str(r["SLNSERPRO"] or "").strip() == servicio
            )
            texto = (
                f"{factura} (documento {documento}): DGH dijo que el servicio {servicio} pasaba lo que vale con todos sus "
                f"códigos de glosa ({_pesos(antes)} de {_pesos(vale)})."
            )
            if ahora <= vale:
                texto += f" Ahora va por {_pesos(ahora)}, dentro de lo que vale (DGH-19)."
            else:
                texto += (
                    f" Sigue en {_pesos(ahora)}: las glosas no son del mismo valor y el motor no "
                    "adivina cuál bajar. Revíselo antes de subirlo."
                )
            avisos.append(texto)
    return avisos, resto
