"""organizar_objeciones_familiar.py — Objeciones de FAMILIAR → OBJECIONES (DGH).

Toma el consolidado de glosas de **FAMILIAR** y lo convierte al formato de
trabajo de 16 columnas (hoja `OBJECIONES`) que se importa en Dinámica
Gerencial, el mismo de FAMISANAR, SANITAS, MUTUAL, CAPITAL SALUD, CAJACOPI,
UT NORSALUD y el Dispensario.

CÓMO VIENE EL ARCHIVO DE FAMILIAR (una hoja, 6 columnas):

    FACTURA      → HUS0000445807 (ya viene completa, con prefijo)
    NOMBRE       → «<categoría>-<servicio>»: POS-CONSULTA DE URGENCIAS…,
                   Materiales e Insumos-CATETER INTRAVENOSO 22, Estancias-…
                   Los medicamentos traen sólo el genérico y un código de
                   FAMILIAR pegado: «POS-TRAMADOL-COLFF004-0-176».
    CANT         → 1, o con la unidad: «2 (UN: 176)»
    VALOR_GLOSA  → valor objetado
    COD_GLOSA    → SO4701 (ya viene limpio, de seis)
    CONCEPTO     → el texto de la glosa

FAMILIAR **no manda el código del servicio**, sólo el nombre. Para medicamentos
ni siquiera el nombre del DGH: «TRAMADOL» contra «TRAMADOL AMP X 50MG/ML».

LO QUE SÍ DEJA AMARRAR CADA GLOSA A SU RENGLÓN: EL PORCENTAJE. En el lote del
08-10-2026 FAMILIAR glosó el saldo entero de cada factura y lo repartió entre
TODOS los servicios: cada glosa es exactamente el **38 % del renglón** del DGH
(626 de 626, al peso). `porcentaje_de_la_factura()` lo detecta —no lo supone:
si el porcentaje no explica casi todos los renglones de la factura, no se usa—
y con él el renglón se identifica por estos caminos, de más firme a menos:

1. **El porcentaje señala un solo servicio.** Si de toda la factura sólo un
   servicio da ese valor, es ése. Es la propia cuenta de FAMILIAR, no una
   suposición. (389 de los 626 renglones del 08-10.)
2. **Varios servicios dan ese valor y el nombre desempata**, por el motor común
   de puntaje (`_cruce_dgh`), buscando sólo entre ésos.
3. **Sin porcentaje** (o la glosa no es el porcentaje de ningún renglón): el
   motor común con el nombre y el valor, contra toda la factura.

REGLAS FIJAS DEL FORMATO (ver CLAUDE.md, valen para todas las entidades):
    CTNCENCOS  → siempre vacía
    CROTIPOBJ  → por factura: 0 = ADMINISTRATIVA, 1 = MEDICA, 2 = MIXTA
    SLNSERPRO  → prohibido inventar, **y ninguna celda vacía** (DGH rechaza el
                 archivo entero si una viene en blanco): lo que los caminos no
                 resuelvan se completa con un servicio **de esa misma factura**
                 —si el porcentaje dejó varios candidatos, uno de ésos— y queda
                 marcado en `REVISAR`, diciendo entre cuáles se escogió.
    El archivo lleva el 100% de los renglones y **nunca se cambian los valores**.

USO:
    py tools\\organizar_objeciones_familiar.py ^
        --entrada       "D:\\...\\CONSOLIDADO_FAMILIAR.xlsx" ^
        --servicios-dgh "D:\\...\\SERVICIOS_FACTURADOS_DGH.xlsx" ^
        --salida        "D:\\...\\OBJECIONES_FAMILIAR_08102026.xlsx" --consolidado ^
        --reporte-cruce "D:\\...\\CRUCE_FAMILIAR_08102026.xlsx" ^
        --fecha 2026-10-08

INSTALACIÓN (una vez):  py -m pip install openpyxl
"""

from __future__ import annotations

import argparse
import datetime as _dt
import logging
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

# Motor del cruce y lector de pesos, comunes a todos los bots.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _cruce_dgh import (  # noqa: E402
    formas_descripcion,
    parecido_desc,
    AVISO_SOLO_VALOR,
    OMITIDO_SIN_FACTURA,
    OMITIDO_TOTAL,
    Cruce,
    LineaDgh,
    anotar_omitido,
    avisos_de_omitidos,
    avisos_de_valor,
    es_renglon_de_total,
    escribir_reporte_cruce,
    factura_larga,
    leer_servicios_dgh,
    norm_desc,
    norm_header,
    palabras_desc,
    resolver_servicio,
    traza,
    verificar_reglas,
)
from _dinero import a_entero, a_texto  # noqa: E402

logger = logging.getLogger("organizar_familiar")


# ─── Formato de salida: layout de 16 columnas (hoja OBJECIONES) ──────────────

COLUMNAS_OBJECIONES: tuple[str, ...] = (
    "CDCONSEC",
    "CDFECDOC",
    "CRNCXC",
    "CROFECOBJ",
    "CROREFERE",
    "CROOBSERV",
    "CROCLAOBJ",
    "CRNCLAOBJ",
    "GENUSUARIO4",
    "CRNCONOBJ",
    "SLNSERPRO",
    "IDRIPS",
    "CTNCENCOS",
    "CROVALOBJ",
    "CRDOBSERV",
    "CROTIPOBJ",
)

FORMATOS: dict[str, str] = {
    "CDCONSEC": "@",
    "CDFECDOC": "mm-dd-yy",
    "CRNCXC": "@",
    "CROFECOBJ": "mm-dd-yy",
    "CROREFERE": "@",
    "CROOBSERV": "@",
    "CROCLAOBJ": "General",
    "CRNCLAOBJ": "@",
    "GENUSUARIO4": "@",
    "CRNCONOBJ": "@",
    "SLNSERPRO": "@",
    "IDRIPS": "@",
    "CTNCENCOS": "@",
    "CROVALOBJ": '_-* #,##0_-;\\-* #,##0_-;_-* "-"_-;_-@_-',
    "CRDOBSERV": "@",
    "CROTIPOBJ": "0",
}

CROCLAOBJ_CONST = 0
GENUSUARIO4_CONST = "999"

ALIAS_COLUMNAS: dict[str, set[str]] = {
    "factura": {"FACTURA", "NUMERO FACTURA", "NUMERO DE FACTURA", "NRO FACTURA"},
    "nombre": {"NOMBRE", "NOMBRE SERVICIO", "NOMBRE DEL SERVICIO", "SERVICIO"},
    "cantidad": {"CANT", "CANTIDAD"},
    "valor": {"VALOR_GLOSA", "VALOR GLOSA", "VALOR GLOSADO", "VALOR OBJETADO"},
    "codigo": {"COD_GLOSA", "COD GLOSA", "CODIGO GLOSA", "CODIGO DE GLOSA"},
    "concepto": {"CONCEPTO", "OBSERVACION", "OBSERVACIONES", "MOTIVO"},
}

# Sin estas cuatro el archivo no sirve: se para antes de entregar algo malo.
COLUMNAS_OBLIGATORIAS = ("factura", "nombre", "valor", "codigo")

GRUPO_CLINICO = "CL"
# Los grupos del Manual Único (ver app/services/catalogo_glosas.py) más DE, el
# de las devoluciones. Sólo sirven para avisar de un código con forma rara: el
# tipo de la factura se decide igual que en verificar_reglas, por las dos
# primeras letras de cualquier código.
GRUPOS_MANUAL = ("FA", "TA", "SO", "AU", "CO", "CL", "SA", "DE")


# ─── El nombre, la cantidad y el código, como los manda FAMILIAR ─────────────

# «POS-», «Materiales e Insumos-», «Estancias-», «Honorarios-»: la categoría
# va pegada al nombre con un guion. Sin dígitos, para no cortar un nombre que
# lleve guion en medio de una cifra.
_RE_CATEGORIA = re.compile(r"^([^\d\-]{2,40}?)-(.+)$")
# El código de FAMILIAR que traen los medicamentos al final:
# «TRAMADOL-COLFF004-0-176» → «TRAMADOL».
_RE_COLA_MEDICAMENTO = re.compile(r"-[A-Z]{2,}[A-Z0-9]*-\d+-\d+$")
_RE_CODIGO_GLOSA = re.compile(r"^([A-Z]{2}\d{2})\s*(\d{2})")


def partir_nombre(nombre: object) -> tuple[str, str]:
    """(categoría, servicio) a partir del NOMBRE de FAMILIAR.

    >>> partir_nombre("POS-TRAMADOL-COLFF004-0-176")
    ('POS', 'TRAMADOL')
    >>> partir_nombre("Materiales e Insumos-CATETER INTRAVENOSO 22")
    ('Materiales e Insumos', 'CATETER INTRAVENOSO 22')
    """
    texto = _texto(nombre)
    m = _RE_CATEGORIA.match(texto)
    categoria, resto = (m.group(1).strip(), m.group(2).strip()) if m else ("", texto)
    return categoria, _RE_COLA_MEDICAMENTO.sub("", resto).strip()


def cantidad(valor: object) -> int:
    """El número de adelante: «2 (UN: 176)» → 2; 3 → 3; vacío → 0."""
    m = re.match(r"\s*(\d+)", str(valor if valor is not None else ""))
    return int(m.group(1)) if m else 0


def codigo_glosa(valor: object) -> str:
    """«SO4701», «SO47 01 …» → «SO4701». Lo que no tiene esa forma va tal cual
    (el bot avisa, no lo corrige por su cuenta)."""
    texto = norm_header(valor)
    m = _RE_CODIGO_GLOSA.match(texto)
    return f"{m.group(1)}{m.group(2)}" if m else texto.replace(" ", "")


def grupo_de_codigo(codigo: object) -> str:
    """El grupo del Manual Único que lleva el código: SO4701 → SO."""
    texto = norm_header(codigo).replace(" ", "")
    if len(texto) >= 3 and texto[:2] in GRUPOS_MANUAL and texto[2:].isdigit():
        return texto[:2]
    return ""


def crotipobj_factura(codigos: set[str]) -> int:
    """0 = ADMINISTRATIVA (sólo TA/FA/SO/AU/CO…), 1 = MEDICA (sólo CL),
    2 = MIXTA (CL junto con administrativas).

    Por las dos primeras letras de cada código, como `verificar_reglas`: si el
    bot decidiera con otra cuenta, la verificación lo marcaría como falla.
    """
    grupos = {str(c)[:2].upper() for c in codigos if c}
    clinicas = GRUPO_CLINICO in grupos
    administrativas = any(g != GRUPO_CLINICO for g in grupos)
    if clinicas and administrativas:
        return 2
    if clinicas:
        return 1
    return 0


def construir_crdobserv(codigo: str, nombre: str, concepto: str, valor: int) -> str:
    """CRDOBSERV = ``<código> <nombre>: <concepto>$<valor>``.

    El concepto de FAMILIAR es el mismo texto para todos los renglones, así que
    sin el nombre del servicio el renglón no se distinguiría en DGH.
    """
    partes = [p for p in (_texto(nombre), _texto(concepto)) if p]
    cuerpo = ": ".join(partes)
    prefijo = f"{codigo} " if codigo else ""
    return f"{prefijo}{cuerpo}${valor}"


# ─── Lectura del Excel de FAMILIAR ───────────────────────────────────────────


def _texto(v: object) -> str:
    return " ".join(str(v if v is not None else "").split())


def mapear_columnas(encabezados: tuple) -> dict[str, int]:
    """{campo: posición} a partir de la fila de encabezados.

    Si falta alguna indispensable se detiene diciendo cuál, en vez de entregar
    un archivo silenciosamente incompleto.
    """
    normalizados = [norm_header(h) for h in encabezados]
    indices: dict[str, int] = {}
    for campo, nombres in ALIAS_COLUMNAS.items():
        pos = next((i for i, h in enumerate(normalizados) if h in nombres), None)
        if pos is not None:
            indices[campo] = pos

    faltan = [c for c in COLUMNAS_OBLIGATORIAS if c not in indices]
    if faltan:
        raise ValueError(
            "El archivo de FAMILIAR no trae las columnas "
            f"{', '.join(faltan)}. Encabezados leídos: {[h for h in normalizados if h]}. "
            "Se esperaba el consolidado de FAMILIAR (FACTURA, NOMBRE, CANT, "
            "VALOR_GLOSA, COD_GLOSA, CONCEPTO)."
        )
    return indices


def leer_familiar(
    ruta: Path, hoja: str | None = None, omitidos: list[dict] | None = None
) -> list[dict]:
    """Lee el consolidado de FAMILIAR y devuelve una lista de objeciones.

    Lo que no es objeción (el renglón TOTAL del pie, una fila con valor pero
    sin factura) no entra, y se anota en `omitidos` para avisarlo.
    """
    from openpyxl import load_workbook

    wb = load_workbook(filename=str(ruta), data_only=True, read_only=True)
    try:
        if hoja:
            objetivo = _texto(hoja).upper()
            ws = next((x for x in wb.worksheets if _texto(x.title).upper() == objetivo), None)
            if ws is None:
                raise ValueError(f"La hoja '{hoja}' no existe en {ruta.name}.")
        else:
            ws = wb.active
        filas = list(ws.iter_rows(values_only=True))
        if not filas:
            raise ValueError(f"La hoja '{ws.title}' de {ruta.name} está vacía.")
        idx = mapear_columnas(filas[0])

        objeciones: list[dict] = []
        for n, fila in enumerate(filas[1:], start=2):
            if not any(fila):
                continue

            def dato(campo, f=fila):
                pos = idx.get(campo)
                return f[pos] if pos is not None and pos < len(f) else None

            factura = _texto(dato("factura"))
            if es_renglon_de_total(factura):
                anotar_omitido(omitidos, n, OMITIDO_TOTAL, dato("valor"), factura)
                continue
            if not factura:
                if a_entero(dato("valor")) or _texto(dato("codigo")):
                    anotar_omitido(omitidos, n, OMITIDO_SIN_FACTURA, dato("valor"))
                continue
            nombre = _texto(dato("nombre"))
            categoria, servicio = partir_nombre(nombre)
            objeciones.append(
                {
                    "fila_excel": n,
                    "cxc": factura_larga(factura),
                    "codigo": codigo_glosa(dato("codigo")),
                    "nombre": nombre,
                    "categoria": categoria,
                    "servicio": servicio,
                    "cantidad": cantidad(dato("cantidad")),
                    "valor": a_entero(dato("valor")),
                    "concepto": _texto(dato("concepto")),
                }
            )
        return objeciones
    finally:
        wb.close()


# ─── El porcentaje: la cuenta de FAMILIAR que amarra cada glosa a su renglón ─

# Qué tanto de la factura tiene que explicar el porcentaje para usarlo. Por
# debajo de esto no es un reparto parejo y se cruza por nombre y valor.
COBERTURA_MINIMA_PORCENTAJE = 0.9


def _con_ese_porcentaje(lineas: list[LineaDgh], porcentaje: float, glosa: int) -> list[LineaDgh]:
    """Los renglones cuyo `porcentaje` da la glosa, al peso."""
    return [x for x in lineas if abs(round(x.valor * porcentaje) - glosa) <= 1]


def _porcentajes_posibles(objeciones: list[dict], lineas: list[LineaDgh]) -> list[float]:
    """Los porcentajes que vale la pena probar, del más firme al menos.

    1. Total glosado ÷ total facturado: es el reparto del 08-10, donde FAMILIAR
       glosó TODOS los renglones. Si el cociente es un porcentaje limpio (0,38)
       se usa ése: el crudo arrastra decimales del redondeo y descuadraba la
       estancia de $12.356.600 en $3.
    2. Si glosó sólo una parte de la factura, el cociente no sirve: se prueba el
       porcentaje (en puntos enteros) que más se repite entre cada glosa y los
       renglones, siempre que no empate con otro —con una o dos glosas
       cualquier cociente «explica» todo y no se escoge a ciegas—.
    """
    posibles: list[float] = []
    facturado = sum(x.valor for x in lineas)
    glosado = sum(o["valor"] or 0 for o in objeciones)
    if facturado and glosado:
        crudo = glosado / facturado
        limpio = round(crudo, 4)
        posibles.append(limpio if abs(crudo - limpio) < 1e-5 else crudo)
    votos: Counter = Counter()
    for o in objeciones:
        votos.update(
            {
                round(o["valor"] / x.valor, 2)
                for x in lineas
                if x.valor > 0 and 0 < o["valor"] <= x.valor
            }
        )
    puntero = votos.most_common(2)
    if puntero and (len(puntero) == 1 or puntero[0][1] > puntero[1][1]):
        posibles.append(puntero[0][0])
    return posibles


def porcentaje_de_la_factura(objeciones: list[dict], lineas: list[LineaDgh]) -> float | None:
    """El porcentaje parejo con que FAMILIAR glosó la factura, si lo hay.

    Se mide, no se supone: se usa sólo si con él cada glosa es el porcentaje
    exacto (al peso) de algún renglón en al menos el 90 % de las glosas de la
    factura. Si ninguno lo logra, la factura se cruza por nombre y valor.
    """
    if not objeciones or not lineas:
        return None
    for porcentaje in _porcentajes_posibles(objeciones, lineas):
        cuadran = sum(1 for o in objeciones if _con_ese_porcentaje(lineas, porcentaje, o["valor"]))
        if cuadran >= COBERTURA_MINIMA_PORCENTAJE * len(objeciones):
            return porcentaje
    return None


def _pct(porcentaje: float) -> str:
    return f"{porcentaje * 100:.4g}".replace(".", ",")


# ─── Armado de los renglones ─────────────────────────────────────────────────

MOTIVO_PORCENTAJE = (
    "la glosa es el {pct} % de este renglón y ningún otro servicio de la factura da ese valor"
)
MOTIVO_CON_ESA_CANTIDAD = " con esa cantidad"
MOTIVO_NOMBRE_DISTINTO = "el nombre de FAMILIAR es otro (sinónimo o abreviado)"
AVISO_NOMBRE_APUNTA_A_OTRO = (
    "el nombre de FAMILIAR se parece más a {otro}, pero el {pct} % sólo cuadra con este "
    "renglón: confirmar"
)
AVISO_NOMBRE_MANDA = (
    "el nombre es exacto y único en la factura y manda (regla 6), aunque el {pct} % "
    "señalaba {otro}: confirmar"
)
AVISO_CANTIDAD = "FAMILIAR dice {suya} unidad(es) y el renglón del DGH tiene {dgh}: confirmar"
MOTIVO_PORCENTAJE_Y_NOMBRE = "la glosa es el {pct} % de este renglón"
AVISO_FUERA_DEL_PORCENTAJE = (
    "la glosa no es el {pct} % de ningún renglón de la factura: se cruzó por nombre"
)
AVISO_COMPLETADO = "lo completó el bot con un servicio de esta factura: confirmar antes de subir"
AVISO_MAS_GLOSAS_QUE_RENGLONES = (
    "este servicio quedó con {n} glosas y el DGH lo tiene en {m} renglón(es): confirmar"
)
MOTIVO_OTRO_RENGLON = "el mismo servicio, en otro renglón del DGH todavía sin glosa"
AVISO_RENGLON_LIBRE = (
    "el nombre no identificó el servicio y el renglón que señalaba el valor ya tenía su "
    "glosa: se puso {servicio}, que da ese valor y estaba libre — confirmar"
)


def _lo_que_dice_el_nombre(
    lineas: list[LineaDgh], servicio: str, cant: int
) -> tuple[LineaDgh, bool] | None:
    """Adónde apunta el nombre de FAMILIAR solo, sin el valor: (renglón, exacto).

    Lo pregunta al motor común contra toda la factura, sin cambiarle a ningún
    renglón el uso que lleva: es sólo una consulta. None si el nombre no apunta con
    confianza a ningún servicio (un sinónimo, como PARACETAMOL contra
    ACETAMINOFEN, no apunta a nada).
    """
    if not servicio:
        return None
    # El motor le descuenta a los renglones que ya tienen glosa; adónde apunta
    # el nombre no depende de eso (la resonancia de columna del 08-10 ya tenía
    # la suya y la consulta salía BAJA). Se pregunta con todo libre y se deja
    # cada renglón como estaba.
    guardados = [x.usos for x in lineas]
    for x in lineas:
        x.usos = 0
    try:
        cruce = resolver_servicio(lineas, descripcion=servicio, cantidad=cant)
    finally:
        for x, usos in zip(lineas, guardados):
            x.usos = usos
    if cruce.linea is None:
        return None
    if cruce.confianza not in ("ALTA", "MEDIA"):
        return None
    exacto = any(
        parecido_desc(f, d) >= 0.99
        for f in formas_descripcion(servicio)
        for d in cruce.linea.descripciones
    )
    return cruce.linea, exacto


def _renglon_libre(elegido: LineaDgh, candidatos: list[LineaDgh]) -> LineaDgh | None:
    """Con el reparto parejo cada glosa es UN renglón del DGH. Si el motor
    escogió uno que ya tiene glosa, otro renglón libre del MISMO servicio
    —mismo código, o mismo nombre bajo otro código, como el POTASIO CLORURO
    que el DGH del 08-10 tiene una vez como 211363-3 y dos como 19939225-1—."""
    if elegido.usos <= 1:  # el motor ya le sumó el uso de esta glosa
        return None
    libres = [x for x in candidatos if x.usos == 0]
    mismo_codigo = [x for x in libres if x.codigo == elegido.codigo]
    if mismo_codigo:
        return mismo_codigo[0]
    nombre = norm_desc(elegido.descripcion)
    return next((x for x in libres if norm_desc(x.descripcion) == nombre), None)


def _mejor_renglon(lineas: list[LineaDgh], descripcion: str, libres_primero: bool) -> LineaDgh:
    """Para completar (regla 3): el renglón que más palabras comparte con el
    nombre de FAMILIAR; entre iguales, el menos usado y luego el de más valor.

    Con el reparto parejo (`libres_primero`) manda que el renglón esté libre:
    cada glosa es un renglón del DGH y dos no caen en el mismo mientras quede
    otro sin glosa.
    """
    mias = palabras_desc(norm_desc(descripcion))

    def puntos(linea: LineaDgh) -> int:
        return len(mias & palabras_desc(norm_desc(linea.descripcion)))

    if libres_primero:
        return max(lineas, key=lambda x: (x.usos == 0, puntos(x), -x.usos, x.valor))
    return max(lineas, key=lambda x: (puntos(x), -x.usos, x.valor))


def _por_el_porcentaje(
    candidatos: list[LineaDgh],
    lineas: list[LineaDgh],
    o: dict,
    porcentaje: float,
    por_cantidad: str = "",
) -> Cruce:
    """El porcentaje (y, si hizo falta, la cantidad) dejan UN solo servicio.

    Es la cuenta de FAMILIAR, así que el renglón queda. Pero la regla 6 manda
    sobre el nombre: si no coincide, el cruce baja a MEDIA; si el nombre apunta
    a OTRO servicio de la factura, va a REVISAR; y si ese otro nombre es exacto
    y único, manda el nombre.
    """
    elegido = min(candidatos, key=lambda x: x.usos)
    motivo = MOTIVO_PORCENTAJE.format(pct=_pct(porcentaje)) + por_cantidad
    cruce = Cruce(linea=elegido, confianza="ALTA", motivos=motivo)
    mias = palabras_desc(norm_desc(o["servicio"]))
    if not any(mias & palabras_desc(norm_desc(d)) for d in elegido.descripciones):
        cruce.confianza = "MEDIA"
        cruce.motivos = f"{motivo}, {MOTIVO_NOMBRE_DISTINTO}"
        nombre = _lo_que_dice_el_nombre(lineas, o["servicio"], o["cantidad"])
        if nombre is not None and nombre[0].codigo != elegido.codigo:
            otra, exacto = nombre
            if exacto:
                cruce.aviso = AVISO_NOMBRE_MANDA.format(
                    pct=_pct(porcentaje), otro=elegido.descripcion
                )
                cruce.motivos = "nombre exacto y único en la factura"
                elegido = next((x for x in lineas if x.codigo == otra.codigo and x.usos == 0), otra)
                cruce.linea = elegido
            else:
                # RESONANCIA MAGNETICA DE CEREBRO del 08-10: el 38 % sólo cuadra
                # con el contraste (GADOLINIO), y el nombre se parece más a la
                # resonancia de columna.
                cruce.aviso = AVISO_NOMBRE_APUNTA_A_OTRO.format(
                    otro=otra.descripcion, pct=_pct(porcentaje)
                )
    elegido.usos += 1
    return cruce


def construir_filas(
    objeciones: list[dict],
    fecha: _dt.datetime,
    servicios_dgh: dict | None = None,
    trazas: list[dict] | None = None,
    completar: bool = True,
) -> list[dict]:
    """Los renglones del formato OBJECIONES, uno por objeción."""
    consec: dict[str, int] = {}
    codigos_factura: dict[str, set[str]] = defaultdict(set)
    por_factura: dict[str, list[dict]] = defaultdict(list)
    for o in objeciones:
        codigos_factura[o["cxc"]].add(o["codigo"])
        por_factura[o["cxc"]].append(o)

    porcentajes: dict[str, float | None] = {}
    if servicios_dgh is not None:
        for cxc, suyas in por_factura.items():
            porcentajes[cxc] = porcentaje_de_la_factura(suyas, servicios_dgh.get(cxc, []))

    filas: list[dict] = []
    propias: list[dict] = []
    for o in objeciones:
        if o["cxc"] not in consec:
            consec[o["cxc"]] = len(consec) + 1

        extra: dict = {"o": o, "cruce": None, "aviso": "", "candidatos": []}
        slnserpro = ""
        if servicios_dgh is not None:
            lineas = servicios_dgh.get(o["cxc"], [])
            porcentaje = porcentajes.get(o["cxc"])
            candidatos = _con_ese_porcentaje(lineas, porcentaje, o["valor"]) if porcentaje else []
            # El mismo servicio bajo varios códigos (mismo nombre en el DGH)
            # sigue siendo UN servicio.
            servicios = {norm_desc(x.descripcion) for x in candidatos}
            if len(servicios) == 1:
                # 1) El porcentaje señala un solo servicio: es la cuenta de FAMILIAR.
                extra["cruce"] = _por_el_porcentaje(candidatos, lineas, o, porcentaje)
            elif candidatos:
                # 2) Varios dan ese valor: desempata el nombre, sólo entre ésos.
                valores = {x.valor for x in candidatos}
                cruce = resolver_servicio(
                    candidatos,
                    descripcion=o["servicio"],
                    valor=valores.pop() if len(valores) == 1 else 0,
                    cantidad=o["cantidad"],
                )
                firme = cruce.linea is not None and not (
                    cruce.confianza == "BAJA" or AVISO_SOLO_VALOR in cruce.aviso
                )
                if firme:
                    motivo = MOTIVO_PORCENTAJE_Y_NOMBRE.format(pct=_pct(porcentaje))
                    otro = _renglon_libre(cruce.linea, candidatos)
                    if otro is not None:
                        cruce.linea.usos -= 1
                        otro.usos += 1
                        cruce.linea = otro
                        motivo = f"{motivo}, {MOTIVO_OTRO_RENGLON}"
                    cruce.motivos = f"{motivo}, {cruce.motivos}" if cruce.motivos else motivo
                else:
                    # El nombre no decidió (o ganó sólo por la plata): espera a
                    # que los firmes tomen sus renglones, y ahí desempata la
                    # cantidad.
                    if cruce.linea is not None:
                        cruce.linea.usos -= 1
                    extra["diferida"] = True
                extra["cruce"] = cruce
                extra["candidatos"] = candidatos
            else:
                # 3) Sin porcentaje: el motor común contra toda la factura.
                extra["cruce"] = resolver_servicio(
                    lineas,
                    descripcion=o["servicio"],
                    valor=o["valor"],
                    cantidad=o["cantidad"],
                )
                if porcentaje:
                    extra["aviso"] = AVISO_FUERA_DEL_PORCENTAJE.format(pct=_pct(porcentaje))
            if extra["cruce"].linea is not None and not extra.get("diferida"):
                slnserpro = extra["cruce"].linea.codigo

        filas.append(
            {
                "CDCONSEC": str(consec[o["cxc"]]),
                "CDFECDOC": fecha,
                "CRNCXC": o["cxc"],
                "CROFECOBJ": fecha,
                "CROREFERE": None,
                "CROOBSERV": None,
                "CROCLAOBJ": CROCLAOBJ_CONST,
                "CRNCLAOBJ": None,
                "GENUSUARIO4": GENUSUARIO4_CONST,
                "CRNCONOBJ": o["codigo"] or None,
                "SLNSERPRO": slnserpro or None,
                "IDRIPS": None,
                # CTNCENCOS va SIEMPRE vacía (regla del área).
                "CTNCENCOS": None,
                "CROVALOBJ": o["valor"],
                "CRDOBSERV": construir_crdobserv(
                    o["codigo"], o["nombre"], o["concepto"], o["valor"]
                ),
                "CROTIPOBJ": crotipobj_factura(codigos_factura[o["cxc"]]),
            }
        )
        propias.append(extra)

    # Los que el nombre no decidió, ya con los firmes en su sitio. Primero la
    # cantidad: si entre los que dan el valor sólo un servicio tiene la misma
    # cantidad, es ése (PARACETAMOL x6 del 08-10: el único de 6 unidades es el
    # ACETAMINOFEN). Si no, el renglón que señaló el valor, si sigue libre; si
    # ya tiene glosa, el que da ese valor y está libre (METAMIZOL: el motor lo
    # ponía en la CEFAZOLINA, que ya tenía la suya). Y si no hay ninguno, lo
    # completa la regla 3 entre los que empatan.
    for fila, extra in zip(filas, propias):
        if not extra.get("diferida"):
            continue
        o, cruce = extra["o"], extra["cruce"]
        lineas = servicios_dgh.get(o["cxc"], []) if servicios_dgh else []
        candidatos = extra["candidatos"]
        # Sólo entre los libres: si FAMILIAR anotó mal una cantidad, que no
        # amontone dos glosas en un renglón que ya tiene la suya.
        misma = [
            x for x in candidatos if o["cantidad"] and x.cantidad == o["cantidad"] and x.usos == 0
        ]
        if misma and len({norm_desc(x.descripcion) for x in misma}) == 1:
            cruce = _por_el_porcentaje(
                misma, lineas, o, porcentajes[o["cxc"]], MOTIVO_CON_ESA_CANTIDAD
            )
        elif cruce.linea is not None and cruce.linea in (misma or candidatos):
            libres = [x for x in (misma or candidatos) if x.usos == 0]
            if cruce.linea.usos > 0 and libres:
                nuevo = _mejor_renglon(libres, o["servicio"], libres_primero=True)
                cruce.linea = nuevo
                cruce.confianza = "BAJA"
                cruce.aviso = AVISO_RENGLON_LIBRE.format(servicio=nuevo.descripcion)
            cruce.linea.usos += 1
        else:
            extra["candidatos"] = misma or candidatos
            cruce.linea = None
            continue
        extra["cruce"] = cruce
        fila["SLNSERPRO"] = cruce.linea.codigo

    # Regla 3: ninguna celda de SLNSERPRO puede salir vacía. Lo que no se
    # resolvió se completa con un servicio DE ESA MISMA FACTURA —si el
    # porcentaje dejó candidatos, uno de ésos— y queda marcado en REVISAR.
    if servicios_dgh is not None and completar:
        for fila, extra in zip(filas, propias):
            if fila["SLNSERPRO"]:
                continue
            lineas = extra["candidatos"] or servicios_dgh.get(str(fila["CRNCXC"]), [])
            if not lineas:
                continue
            elegido = _mejor_renglon(
                lineas, extra["o"]["servicio"], libres_primero=bool(extra["candidatos"])
            )
            elegido.usos += 1
            fila["SLNSERPRO"] = elegido.codigo
            extra["linea_completada"] = elegido
            entre = sorted({x.descripcion for x in extra["candidatos"]})
            detalle = (
                f" (entre {len(entre)} que valen lo mismo: {' / '.join(entre[:4])})"
                if len(entre) > 1
                else ""
            )
            extra["aviso"] = f"{AVISO_COMPLETADO}{detalle}"

    # Con el reparto parejo, cada glosa es un renglón del DGH: un servicio no
    # puede quedar con más glosas que renglones tiene. Y si la cantidad de
    # FAMILIAR no es la del renglón, se dice (08-10: un CUIDADO
    # INTRAHOSPITALARIO de 18 días que FAMILIAR reporta como 1).
    if servicios_dgh is not None:
        for fila, extra in zip(filas, propias):
            linea = extra.get("linea_completada") or (
                extra["cruce"].linea if extra["cruce"] is not None else None
            )
            suya = extra["o"]["cantidad"]
            if linea is not None and suya and linea.cantidad and suya != linea.cantidad:
                aviso = AVISO_CANTIDAD.format(suya=suya, dgh=linea.cantidad)
                extra["aviso"] = f"{extra['aviso']} — {aviso}" if extra["aviso"] else aviso
        cuantas = Counter((f["CRNCXC"], f["SLNSERPRO"]) for f in filas if f["SLNSERPRO"])
        for fila, extra in zip(filas, propias):
            cxc = fila["CRNCXC"]
            if not fila["SLNSERPRO"] or not porcentajes.get(cxc):
                continue
            renglones = sum(1 for x in servicios_dgh.get(cxc, []) if x.codigo == fila["SLNSERPRO"])
            n = cuantas[(cxc, fila["SLNSERPRO"])]
            if n > renglones:
                aviso = AVISO_MAS_GLOSAS_QUE_RENGLONES.format(n=n, m=renglones)
                extra["aviso"] = f"{extra['aviso']} — {aviso}" if extra["aviso"] else aviso

    if trazas is not None and servicios_dgh is not None:
        for fila, extra in zip(filas, propias):
            o, cruce = extra["o"], extra["cruce"] or Cruce()
            tz = traza(
                factura=o["cxc"],
                codigo_objecion=o["codigo"],
                valor=o["valor"],
                cod_entidad="",
                desc_entidad=o["nombre"],
                unitario_entidad=0,
                observacion=o["concepto"],
                cruce=cruce,
            )
            escogido = extra.get("linea_completada")
            if escogido is not None:
                # El reporte muestra el renglón que de verdad quedó en el archivo.
                tz["cod_dgh"] = escogido.codigo
                tz["servicio_dgh"] = escogido.descripcion
                tz["unitario_dgh"] = escogido.unitario
                tz["centro_costo"] = escogido.centro_costo
                if tz["confianza"] == "SIN CRUCE":
                    tz["confianza"] = "BAJA"
                # La pista del motor («empatan…») era para completar a mano, y
                # mira toda la factura: ya se completó, así que manda el aviso
                # de lo que se hizo y entre cuáles se escogió.
                tz["aviso"] = ""
            if extra["aviso"]:
                tz["aviso"] = f"{tz['aviso']} — {extra['aviso']}" if tz["aviso"] else extra["aviso"]
            trazas.append(tz)
    return filas


def avisos_del_lote(objeciones: list[dict], servicios_dgh: dict | None = None) -> list[str]:
    """Lo que el auditor tiene que ver del lote, sin cambiar nada (regla 5)."""
    avisos: list[str] = []
    for o in objeciones:
        if not grupo_de_codigo(o["codigo"]):
            avisos.append(
                f"fila {o['fila_excel']} · {o['cxc']}: el código de glosa «{o['codigo']}» "
                "no tiene forma válida del Manual Único (dos letras + cuatro dígitos). "
                f"DGH puede rechazarlo. Valor {a_texto(o['valor'])}."
            )
    if servicios_dgh is not None:
        por_factura: dict[str, list[dict]] = defaultdict(list)
        for o in objeciones:
            por_factura[o["cxc"]].append(o)
        for cxc, suyas in sorted(por_factura.items()):
            lineas = servicios_dgh.get(cxc, [])
            porcentaje = porcentaje_de_la_factura(suyas, lineas)
            if porcentaje is None:
                continue
            if porcentaje >= 0.9999:
                # Glosar el valor completo de cada servicio es lo normal: no hay
                # nada que contarle al auditor.
                continue
            glosado = sum(o["valor"] or 0 for o in suyas)
            facturado = sum(x.valor for x in lineas)
            cuadran = sum(1 for o in suyas if _con_ese_porcentaje(lineas, porcentaje, o["valor"]))
            todas = cuadran == len(suyas) == len(lineas)
            cuales = (
                f"cada uno de los {len(lineas)} renglones de la factura"
                if todas
                else f"{cuadran} de los {len(lineas)} renglones de la factura"
            )
            texto = (
                f"{cxc}: FAMILIAR glosó el {_pct(porcentaje)} % de {cuales} "
                f"({a_texto(glosado)}; la factura suma {a_texto(facturado)}), con "
                f"{', '.join(sorted({o['codigo'] for o in suyas}))}."
            )
            if todas:
                texto += " Es un porcentaje parejo sobre toda la cuenta, no una glosa servicio por servicio."
            elif cuadran < len(suyas):
                texto += f" Las otras {len(suyas) - cuadran} glosas no son ese porcentaje de ningún renglón."
            avisos.append(texto)
    return avisos


# ─── Escritura ───────────────────────────────────────────────────────────────


def escribir_objeciones(filas: list[dict], salida: Path) -> None:
    """Un .xlsx con hoja OBJECIONES y las 16 columnas del formato."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = "OBJECIONES"
    fill_hdr = PatternFill("solid", fgColor="1F4E78")
    font_hdr = Font(bold=True, color="FFFFFF")
    for col, nombre in enumerate(COLUMNAS_OBJECIONES, start=1):
        c = ws.cell(row=1, column=col, value=nombre)
        c.fill = fill_hdr
        c.font = font_hdr

    for i, fila in enumerate(filas, start=2):
        for col, nombre in enumerate(COLUMNAS_OBJECIONES, start=1):
            celda = ws.cell(row=i, column=col, value=fila.get(nombre))
            celda.number_format = FORMATOS[nombre]

    ws.freeze_panes = "A2"
    salida.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(salida))


def escribir_por_factura(filas: list[dict], carpeta: Path, prefijo: str) -> list[Path]:
    """Un archivo por factura; cada uno reinicia su CDCONSEC en 1."""
    por_factura: dict[str, list[dict]] = defaultdict(list)
    for fila in filas:
        por_factura[fila["CRNCXC"]].append(fila)
    generados = []
    for cxc, grupo in sorted(por_factura.items()):
        destino = carpeta / f"{prefijo}_{cxc}.xlsx"
        escribir_objeciones([{**f, "CDCONSEC": "1"} for f in grupo], destino)
        generados.append(destino)
    logger.info("  %d archivo(s) por factura.", len(generados))
    return generados


# ─── CLI ─────────────────────────────────────────────────────────────────────


def _parse_fecha(texto: str | None) -> _dt.datetime:
    if not texto:
        hoy = _dt.date.today()
        return _dt.datetime(hoy.year, hoy.month, hoy.day)
    try:
        return _dt.datetime.strptime(texto.strip(), "%Y-%m-%d")
    except ValueError:
        logger.error("--fecha inválida: %r (usá YYYY-MM-DD, p. ej. 2026-10-08)", texto)
        sys.exit(2)


PREFIJO_DEFAULT = "OBJECIONES_FAMILIAR"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--entrada", type=Path, required=True, help="Consolidado de glosas de FAMILIAR")
    ap.add_argument("--hoja", default=None, help="Hoja del archivo (por defecto la activa)")
    ap.add_argument(
        "--salida",
        type=Path,
        required=True,
        help="Carpeta destino, o archivo .xlsx si se usa --consolidado",
    )
    ap.add_argument("--consolidado", action="store_true", help="Un solo Excel con todo")
    ap.add_argument(
        "--prefijo", default=PREFIJO_DEFAULT, help="Prefijo de los archivos por factura"
    )
    ap.add_argument(
        "--servicios-dgh",
        type=Path,
        default=None,
        help="Export de servicios facturados del DGH: FAMILIAR no manda el código del "
        "servicio, así que sin esto SLNSERPRO sale vacío en todo el archivo",
    )
    ap.add_argument(
        "--reporte-cruce",
        type=Path,
        default=None,
        help="Excel de trabajo con el detalle del cruce (hojas CRUCE, REVISAR y RESUMEN). "
        "Requiere --servicios-dgh",
    )
    ap.add_argument(
        "--dejar-vacias",
        action="store_true",
        help="Entrega el archivo tal como salió del cruce, sin completar las celdas que "
        "no resolvió. DGH rechaza el archivo así: es sólo para revisar el cruce",
    )
    ap.add_argument("--fecha", default=None, help="Fecha de la objeción (YYYY-MM-DD)")
    ap.add_argument("--log", type=Path, default=None, help="Guarda un log adicional a archivo")
    args = ap.parse_args(argv)

    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
    if args.log is not None:
        args.log.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(args.log, encoding="utf-8"))
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", handlers=handlers
    )

    if not args.entrada.is_file():
        logger.error("No existe el archivo de entrada: %s", args.entrada)
        return 1
    if args.reporte_cruce is not None and args.servicios_dgh is None:
        logger.error("--reporte-cruce necesita --servicios-dgh (es el detalle de ese cruce).")
        return 1

    servicios_dgh = None
    if args.servicios_dgh is not None:
        if not args.servicios_dgh.is_file():
            logger.error("No existe el export del DGH: %s", args.servicios_dgh)
            return 1
        logger.info("Leyendo servicios facturados del DGH: %s", args.servicios_dgh.name)
        try:
            servicios_dgh = leer_servicios_dgh(args.servicios_dgh, avisar=logger.warning)
        except ValueError as e:
            logger.error(str(e))
            return 1
        logger.info(
            "  %d renglones de servicio en %d factura(s).",
            sum(len(v) for v in servicios_dgh.values()),
            len(servicios_dgh),
        )
    else:
        logger.warning(
            "Sin --servicios-dgh no hay de dónde sacar el servicio: FAMILIAR no manda su "
            "código. El archivo saldrá con SLNSERPRO vacío y DGH lo rechaza."
        )

    logger.info("Leyendo glosas de FAMILIAR: %s", args.entrada.name)
    omitidos: list[dict] = []
    try:
        objeciones = leer_familiar(args.entrada, args.hoja, omitidos)
    except ValueError as e:
        logger.error(str(e))
        return 1
    if not objeciones:
        logger.error("No se encontró ninguna objeción en %s", args.entrada.name)
        return 1
    for aviso in avisos_de_omitidos(omitidos, sum(o["valor"] for o in objeciones)):
        logger.warning("  ⚠ %s", aviso)

    faltan_factura = [o for o in objeciones if o["cxc"] not in (servicios_dgh or {})]
    if servicios_dgh is not None and faltan_factura:
        logger.warning(
            "  ⚠ %d objeción(es) de facturas que NO están en el export del DGH: su "
            "SLNSERPRO no se puede llenar (facturas %s).",
            len(faltan_factura),
            ", ".join(sorted({o["cxc"] for o in faltan_factura})[:8]),
        )

    trazas: list[dict] = []
    filas = construir_filas(
        objeciones, _parse_fecha(args.fecha), servicios_dgh, trazas, completar=not args.dejar_vacias
    )

    if servicios_dgh is not None:
        cuenta = {
            k: sum(1 for t in trazas if t["confianza"] == k)
            for k in ("ALTA", "MEDIA", "BAJA", "SIN CRUCE")
        }
        logger.info(
            "    ALTA=%d  MEDIA=%d  BAJA=%d  SIN CRUCE=%d",
            cuenta["ALTA"],
            cuenta["MEDIA"],
            cuenta["BAJA"],
            cuenta["SIN CRUCE"],
        )
        vacias = sum(1 for f in filas if not f["SLNSERPRO"])
        logger.info(
            "  SLNSERPRO: %d de %d con código%s",
            len(filas) - vacias,
            len(filas),
            f"  ⚠ {vacias} EN BLANCO: DGH rechaza el archivo así" if vacias else " (ninguna vacía)",
        )

    revision = [
        {
            "factura": f["CRNCXC"],
            "slnserpro": f["SLNSERPRO"],
            "ctncencos": f["CTNCENCOS"],
            "crotipobj": f["CROTIPOBJ"],
            "codigo_glosa": f["CRNCONOBJ"],
            "valor": f["CROVALOBJ"],
        }
        for f in filas
    ]
    verificar_reglas(revision, servicios_dgh, avisar=logger.info)
    for aviso in avisos_de_valor(revision, servicios_dgh):
        logger.warning("  ⚠ %s", aviso)
    for aviso in avisos_del_lote(objeciones, servicios_dgh):
        logger.warning("  ⚠ %s", aviso)

    facturas = sorted({o["cxc"] for o in objeciones})
    if args.consolidado:
        escribir_objeciones(filas, args.salida)
        logger.info(
            "\nConsolidado: %d objeciones de %d factura(s) → %s",
            len(filas),
            len(facturas),
            args.salida,
        )
    else:
        escribir_por_factura(filas, args.salida, args.prefijo)
        logger.info("\nArchivos de FAMILIAR en: %s", args.salida)

    if args.reporte_cruce is not None:
        escribir_reporte_cruce(trazas, args.reporte_cruce, entidad="FAMILIAR")
        pendientes = sum(1 for t in trazas if t["aviso"] or t["confianza"] in ("BAJA", "SIN CRUCE"))
        logger.info(
            "Detalle del cruce: %s (%d renglón(es) en la hoja REVISAR).",
            args.reporte_cruce,
            pendientes,
        )

    logger.info(
        "  Facturas: %d  |  Objeciones: %d  |  Valor glosado total: $%s",
        len(facturas),
        len(filas),
        f"{sum(o['valor'] or 0 for o in objeciones):,}",
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
