"""Completa RESPUESTA/NO/FECHA DE TRAMITE Y/O ACTA en el consolidado de glosas aceptadas.

Cruza el archivo mensual de glosas aceptadas contra la hoja GENERAL de la
CIRCULARIZACION DE GLOSAS y llena, en las filas que les falte la respuesta:

  - RESPUESTA TRAMITE GLOSA Y/O ACTA  (conceptos de conciliacion unificados)
  - NO DE TRAMITE Y/O ACTA            (numero de acta; solo si viene vacio)
  - FECHA DE TRAMITE Y/O ACTA         (fecha de firma; solo si viene vacio)

El formato del consolidado cambia de un mes a otro (nombre de la hoja, fila de
encabezados y posicion de las columnas), asi que TODO se detecta por el texto
del encabezado, nunca por posicion fija. Los meses vistos hasta hoy:

  jun-2026  hoja "BD"              encabezados fila 4   respuesta en col W
  jul-2026  hoja "BD VLR ACEPTADO" encabezados fila 3   respuesta en col X
  sep-2026  hoja "BD A TRABAJAR SEPT 2026"  fila 5      respuesta en col U
            (la observacion de la nota se llama "OBSREV NOTA")
  oct-2026  formato oficial GFI-CAR-FO-18, hoja "FORMATO": encabezado en dos
            renglones (6 y 7), respuesta en col W ("RESPUESTA A LA GLOSA
            INICIAL Y/O ACTA"), sin columna de tipo. La fila de tramite trae el
            consecutivo de DGH en "Nº TRAMITE Y/O ACTA" y la de acta, "NO. ACTA
            895". El gestor y la novedad van al final (AZ y BA): insertar una
            columna en el medio correria el analisis de responsabilidad.

Reglas de resolucion, por fila a completar:
  1. Se busca la factura en GENERAL. Si la fila ya trae numero de acta, se usa
     ese; si no, el que se pueda leer en la observacion de la nota credito.
  2. Se escribe UN PARRAFO POR CADA GLOSA ACEPTADA del acta (valor aceptado > 0),
     separados por una linea en blanco. NO se agrupan los que repiten texto:
     dos renglones iguales son dos glosas distintas y agruparlos escondería la
     plata de uno de ellos. Las glosas de valor 0 (las que la entidad levanto,
     las ratificadas y las que la ESE no acepto) NO entran: no pintan en una
     nota credito y su texto dice lo contrario de lo que la nota documenta.
  3. Si el acta no registra nada aceptado para esa factura, o la factura no esta
     en la circularizacion (p.ej. actas de vigencia anterior), la respuesta se
     toma del texto de la propia observacion de la nota credito (la parte
     posterior a "DONDE"/"EN LA CUAL").
  4. Numero y fecha solo se escriben si la celda venia vacia: nunca se pisa un
     dato que ya puso el auditor.
  5. Cuando lo aceptado en el acta no coincide con lo que acredito la nota, se
     escribe el aviso en una columna nueva al final ("NOVEDAD ACEPTADO VS NOTA
     CREDITO") y tambien queda en el reporte CSV. Si la propia nota explica la
     diferencia ("SE ACREDITA $X LA DIFERENCIA ESTA APLICADA COMO SANEAMIENTO")
     y $X es lo que acredito, el aviso lo dice: sigue siendo novedad, pero
     explicada.
  6. Las celdas con formula se leen por el resultado que dejo Excel, nunca por
     el texto de la formula. Si una formula no trae resultado guardado, la
     corrida se detiene y pide abrir y guardar el archivo en Excel.
  7. Al reporte CSV van tambien la fecha de la fila que no coincide con la de
     la circularizacion (la fecha no se cambia) y el acta que no esta en la
     hoja CONCILIACIONES REALIZADAS (queda sin gestor).
  8. Si un renglon aceptado trae ademas una linea que ratifica («EN
     CONCILIACION SE RATIFICA GLOSA POR $96.838…»), esa linea se quita: solo
     va lo que se acepta. Cada linea quitada queda en la novedad y en el CSV.
  9. Una fila de TRAMITE nunca se trabaja, ni con la respuesta vacia (va al
     CSV): su texto no sale de un acta.

Uso:
    python tools/completar_tramite_glosas_aceptadas.py ACEPTADAS.xlsx CIRCULARIZACION.xlsx SALIDA.xlsx [REPORTE.csv] [--rehacer] [--hoja=NOMBRE]

    --hoja=NOMBRE  trabaja esa hoja. Sin esto se toma la primera que tenga el
               formato, mirando primero las visibles (la activa adelante) y al
               final las ocultas.
    --rehacer  reescribe tambien las filas de tipo ACTA que ya tienen respuesta
               (para volver a correr sobre un archivo ya diligenciado). Las de
               tipo TRAMITE nunca se tocan.
"""

import csv
import re
import sys
import unicodedata
from collections import defaultdict
from copy import copy
from datetime import datetime
from pathlib import Path

import openpyxl

# Lector unico de pesos colombianos, compartido por todos los bots de tools/
# (ver tools/_dinero.py). El que vivia aqui solo quitaba comas, asi que un
# valor escrito "1.234.567" lo leia como cero.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _dinero import a_entero, a_texto  # noqa: E402

# Encabezados que identifican cada columna del consolidado. Se compara por
# "contiene", sobre el texto normalizado (mayusculas y sin tildes), asi que
# basta con un fragmento distintivo. El orden importa: gana el primero que
# aparezca en la fila de encabezados.
COLUMNAS_BD = {
    "factura": ["FACTURA"],
    # sep-2026 trajo "OBSREV NOTA" (letras cambiadas). Ninguno de estos alias
    # puede caer en "OBSERV. GLOSA", que es el texto de la entidad, no el de
    # la nota credito.
    "obs": [
        "OBSERVC NOTA CREDITO",
        "OBSERVC NTA",
        "OBSERVACION NOTA",
        "OBSERVC",
        "OBSREV NOTA",
        "OBSERV NOTA",
        # oct-2026, formato GFI-CAR-FO-18.
        "OBSERVACION DE LA NOTA",
    ],
    "valor": ["VALOR ACEPTADO", "VLR NOTA", "VALOR NOTA"],
    "respuesta": ["RESPUESTA TRAMITE", "RESPUESTA A LA GLOSA INICIAL Y/O ACTA"],
    "num": ["NO DE TRAMITE", "N DE TRAMITE", "NRO DE TRAMITE", "Nº TRAMITE", "N° TRAMITE"],
    "fecha": ["FECHA DE TRAMITE", "FECHA TRAMITE"],
    "tipo_tramite": ["TRAMITE Y/O ACTA"],
}
REQUERIDAS = {"factura", "obs", "valor", "respuesta", "num", "fecha"}
# Sin columna de tipo (GFI-CAR-FO-18), la fila de trámite se reconoce por su
# número: el consecutivo de DGH, de 5 cifras o más. El de un acta viene escrito
# «NO. ACTA 895». Ese número no puede leerse nunca como acta: «195911» daría el
# acta 1959.
RE_NUM_TRAMITE = re.compile(r"\d{5,}")
# Columnas cuyo nombre esta contenido en el de otra ("FACTURA" dentro de "VALOR
# FACTURA"; "TRAMITE Y/O ACTA" dentro de "NO DE TRAMITE Y/O ACTA"): para estas
# se exige que el encabezado sea exactamente el alias, no que lo contenga.
EXACTAS = {"factura", "tipo_tramite"}

# Columnas (0-based) de la hoja GENERAL de la circularizacion (estable)
GEN_FACTURA, GEN_VAL_ACEPTADO, GEN_ACTA, GEN_FECHA, GEN_CONCEPTO = 1, 5, 11, 12, 13

RE_ACTA = re.compile(r"ACTA\s*(?:DE\s+CONCILIACI\w+\s*)?(?:N[O°ºRo\.\s]{0,4})?\s*(\d{3,4})", re.I)
RE_SOLO_NUM = re.compile(r"(\d{3,4})")
RE_FECHA_DMA = re.compile(r"(\d{1,2})[/\-](\d{1,2})[/\-](\d{4})")
MESES = {
    "ENERO": 1,
    "FEBRERO": 2,
    "MARZO": 3,
    "ABRIL": 4,
    "MAYO": 5,
    "JUNIO": 6,
    "JULIO": 7,
    "AGOSTO": 8,
    "SEPTIEMBRE": 9,
    "OCTUBRE": 10,
    "NOVIEMBRE": 11,
    "DICIEMBRE": 12,
}
RE_FECHA_TEXTO = re.compile(r"(\d{1,2})\s+DE\s+(" + "|".join(MESES) + r")\s+DE\s+(\d{4})", re.I)


def limpiar(texto):
    if texto is None:
        return ""
    return str(texto).replace("_x000D_", "").replace("\r", "").strip()


def normalizar(v):
    """Mayusculas y sin tildes, para comparar encabezados entre meses."""
    s = unicodedata.normalize("NFD", limpiar(v).upper())
    return " ".join("".join(ch for ch in s if not unicodedata.combining(ch)).split())


def a_numero(v):
    """Pesos enteros con el lector compartido de tools/_dinero.py."""
    return a_entero(v)


def a_fecha(v):
    if isinstance(v, datetime):
        return v
    s = limpiar(v)
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue  # adorno: se prueba el formato siguiente; si ninguno sirve, devuelve None
    return None


RE_CIFRA = re.compile(r"\$\s*(\d[\d.,]*\d|\d)")


def cifra_encabezado(texto):
    """Primera cifra en pesos que aparece en el texto de un renglon del acta.

    La circularizacion mezcla separadores de miles: unas filas escriben
    $163.325 y otras $163,325. Se aceptan los dos. Si al final hay un
    separador seguido de exactamente dos digitos Y antes venia otro
    separador, esos dos digitos son centavos y se descartan ($1.234,50).
    """
    m = RE_CIFRA.search(texto or "")
    if not m:
        return None
    return a_entero(m.group(1))


def valor_calculado(crudo, calculado, donde):
    """Lo que Excel muestra en la celda, no el texto de su formula.

    El acta 869 (sep-2026) trae el VALOR ACEPTADO como =E9917: leido como
    texto daba $9.917 en vez de $293.792. `crudo` es la celda leida tal cual y
    `calculado` la misma celda leida con data_only. Si la formula no trae
    resultado guardado (archivo armado por un programa y nunca abierto en
    Excel) se detiene: un cero ahi se leeria como "la entidad levanto la glosa".
    """
    if isinstance(crudo, str) and crudo.startswith("="):
        if calculado is None:
            raise SystemExit(
                f"{donde}: la celda tiene la formula {crudo} sin resultado guardado. "
                "Abra el archivo en Excel, guardelo y vuelva a correr."
            )
        return calculado
    return crudo


# Cifra que sigue a "ACEPTA" en el texto de un renglon del acta ("ACEPTA GLOSA
# PARCIAL POR VALOR DE $49.770"). "ACEPTO EN GLOSA INICIAL" no entra: es una
# nota anterior, no lo conciliado en esta acta.
RE_CIFRA_ACEPTADA = re.compile(r"\bACEPTA\b[^$]{0,80}?\$\s*(\d[\d.,]*\d|\d)", re.I)
RE_SANEAMIENTO = re.compile(r"SE ACREDITA\s*\$\s*(\d[\d.,]*\d|\d)[^)]{0,60}?SANEAMIENTO", re.I)


# Dentro de un renglón aceptado, el acta a veces trae además la parte que se
# ratificó: «EN CONCILIACION SE RATIFICA GLOSA POR $96.838 …» (oct-2026, acta
# 904) o «ESE HUS RATIFICA …» (sep-2026, filas 205, 206 y 222). Esa plata no la
# acredita la nota, y la regla de siempre del auditor es «que solo vaya lo que
# se acepta»: en septiembre se quitó a mano.
RE_RATIFICA = re.compile(
    r"^\s*(?:EN\s+CONCILIACI\w+\s*,?\s*)?(?:LA\s+)?(?:E\.?S\.?E\.?\s+HUS\s+|SE\s+)RATIFICA\b", re.I
)


def sin_lo_ratificado(concepto):
    """(concepto sin los renglones que ratifican, renglones quitados).

    Solo cuando el mismo concepto también acepta: un renglón que solo ratifica no
    llega aquí (vale 0). Una línea que ratifica y acepta a la vez se deja entera.
    """
    lineas = concepto.split("\n")
    if not any(re.search(r"\bACEPTA\b", linea, re.I) for linea in lineas):
        return concepto, []
    quitadas = [
        linea
        for linea in lineas
        if RE_RATIFICA.search(linea) and not re.search(r"\bACEPTA\b", linea, re.I)
    ]
    if not quitadas:
        return concepto, []
    return "\n".join(linea for linea in lineas if linea not in quitadas).strip(), quitadas


def cifras_aceptadas(texto):
    """Las cifras que el texto del renglon dice que la ESE acepta."""
    return [a_entero(c) for c in RE_CIFRA_ACEPTADA.findall(texto or "")]


def acreditado_por_saneamiento(obs):
    """Lo que la nota dice que acredita cuando el resto va como saneamiento.

    Las notas de vigencia anterior del Departamento de Santander (sep-2026)
    cierran con "(SE ACREDITA $540.900 LA DIFERENCIA ESTA APLICADA COMO
    SANEAMIENTO)". Devuelve esa cifra, o None si la nota no lo dice.
    """
    m = RE_SANEAMIENTO.search(normalizar(obs))
    return a_entero(m.group(1).rstrip(".,")) if m else None


def numero_de_acta(v):
    """Lee el numero de una celda de acta: 862, '862', 'Acta No. 828'."""
    s = limpiar(v)
    if not s:
        return None
    m = RE_ACTA.search(s) or RE_SOLO_NUM.search(s)
    return int(m.group(1)) if m else None


def parsear_obs(obs):
    """Extrae (acta, fecha, respuesta) de la observacion de la nota credito."""
    texto = limpiar(obs)
    m = RE_ACTA.search(texto)
    acta = int(m.group(1)) if m else None
    fecha = None
    resto = texto[m.end() :] if m else texto
    mf = RE_FECHA_DMA.search(resto[:60])
    if mf:
        d, mth, y = (int(x) for x in mf.groups())
        try:
            fecha = datetime(y, mth, d)
        except ValueError:
            fecha = None
    else:
        mt = RE_FECHA_TEXTO.search(resto[:80])
        if mt:
            try:
                fecha = datetime(int(mt.group(3)), MESES[mt.group(2).upper()], int(mt.group(1)))
            except ValueError:
                fecha = None

    respuesta = ""
    ancla = re.search(r"DONDE\s*:?|EN LA CUAL\s*[;:]?", resto, re.I)
    if ancla:
        respuesta = resto[ancla.end() :]
    else:
        inicio = re.search(r"EN CONCILI\w+|ESE HUS", resto, re.I)
        if inicio:
            respuesta = resto[inicio.start() :]
    respuesta = respuesta.strip(" :;,.\n")
    # colapsa el texto cuando la observacion trae la misma respuesta duplicada
    mitad = len(respuesta) // 2
    if mitad > 40:
        a, b = respuesta[:mitad].strip(" .\n"), respuesta[mitad:].strip(" .\n")
        if a and a == b:
            respuesta = a
    return acta, fecha, respuesta.strip()


def buscar_subconjunto(vals, objetivo):
    """Indices cuyo valor suma exactamente `objetivo`; None si no existe.

    Solo se devuelven glosas con valor aceptado > 0. Las de valor 0 son las
    que la entidad levanto o que la ESE no acepto: sumar cero no altera el
    total, asi que si se incluyeran la comprobacion de "cuadra exacto" las
    dejaria pasar y el texto de una nota credito terminaria diciendo "ESE HUS
    NO ACEPTA GLOSA", que es lo contrario de lo que la nota documenta.
    """
    no_cero = [(i, v) for i, v in enumerate(vals) if v > 0]
    if objetivo == sum(v for _, v in no_cero):
        return [i for i, _ in no_cero]
    for i, v in no_cero:
        if v == objetivo:
            return [i]
    alcanzables = {0: []}
    for i, v in no_cero:
        nuevos = {}
        for s, idxs in alcanzables.items():
            ns = s + v
            if ns <= objetivo and ns not in alcanzables and ns not in nuevos:
                nuevos[ns] = idxs + [i]
        alcanzables.update(nuevos)
        if len(alcanzables) > 500000:
            break
    return alcanzables.get(objetivo)


def cargar_gestores(ruta):
    """{numero de acta: gestor} desde la hoja CONCILIACIONES REALIZADAS.

    Es la unica hoja que dice quien llevo cada conciliacion. Se indexa por el
    numero de acta (col M); el gestor esta en la col K.
    """
    wb = openpyxl.load_workbook(ruta, read_only=True)
    if "CONCILIACIONES REALIZADAS" not in wb.sheetnames:
        wb.close()
        return {}
    ws = wb["CONCILIACIONES REALIZADAS"]
    por_acta = {}
    for fila in ws.iter_rows(min_row=3, max_col=13, values_only=True):
        acta = numero_de_acta(fila[12])
        gestor = limpiar(fila[10])
        if acta and gestor:
            por_acta[acta] = gestor
    wb.close()
    return por_acta


def cargar_general(ruta):
    # Se lee dos veces: tal cual, para saber que celdas son formula, y con
    # data_only, para tomar el resultado que dejo Excel (ver valor_calculado).
    wb = openpyxl.load_workbook(ruta, read_only=True)
    wb_calc = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
    filas = zip(
        wb["GENERAL"].iter_rows(min_row=3, values_only=True),
        wb_calc["GENERAL"].iter_rows(min_row=3, values_only=True),
    )
    por_factura = defaultdict(list)
    try:
        for nfila, (crudo, calc) in enumerate(filas, 3):
            factura = limpiar(calc[GEN_FACTURA])
            if not factura.upper().startswith("HUS"):
                continue

            def celda(j, nombre):
                return valor_calculado(crudo[j], calc[j], f"GENERAL fila {nfila}, {nombre}")

            por_factura[factura.upper()].append(
                {
                    "val": a_numero(celda(GEN_VAL_ACEPTADO, "VALOR ACEPTADO")),
                    "acta": numero_de_acta(celda(GEN_ACTA, "N° ACTA")),
                    "fecha": a_fecha(celda(GEN_FECHA, "FECHA DE FIRMA")),
                    "concepto": limpiar(celda(GEN_CONCEPTO, "CONCEPTO")),
                }
            )
    finally:
        wb.close()
        wb_calc.close()
    return por_factura


def _mapear_encabezados(encabezados):
    mapa = {}
    for campo, alias in COLUMNAS_BD.items():
        for idx, h in enumerate(encabezados):
            if not h:
                continue
            hit = any(h == a for a in alias) if campo in EXACTAS else any(a in h for a in alias)
            if hit:
                mapa[campo] = idx
                break
    return mapa


def hojas_en_orden(wb):
    """Las hojas visibles primero, con la activa adelante; las ocultas al final.

    Oct-2026: el area dejo la hoja vieja «FORMATO» oculta y trabajo en
    «FORMATO (2)», visible y activa. En el orden del libro, la oculta va
    primero y la herramienta la llenaba en vez de la que el auditor estaba
    usando.
    """
    visibles = [ws for ws in wb.worksheets if ws.sheet_state == "visible"]
    ocultas = [ws for ws in wb.worksheets if ws.sheet_state != "visible"]
    activa = wb.active
    if activa in visibles:
        visibles.remove(activa)
        visibles.insert(0, activa)
    return visibles + ocultas


def localizar_hoja_y_encabezados(wb, hoja_pedida=None):
    """Devuelve (worksheet, fila_encabezados, {campo: indice_0based}).

    Busca en cada hoja la fila (entre las 15 primeras) que contenga el
    encabezado de la respuesta, que es la columna que da sentido al archivo.
    Sobre esa fila mapea el resto de columnas por nombre.

    El GFI-CAR-FO-18 (oct-2026) trae el encabezado en dos renglones: casi todos
    los nombres arriba, en celdas combinadas hacia abajo, y abajo los
    subtítulos (código, concepto, motivo y la respuesta). Si en la fila de la
    respuesta faltan columnas, se completan con el renglón de arriba. La fila
    que se devuelve es la de abajo: los datos empiezan en la siguiente.
    """
    if hoja_pedida and hoja_pedida not in wb.sheetnames:
        raise SystemExit(f"El archivo no tiene la hoja '{hoja_pedida}'. Hojas: {wb.sheetnames}")
    hojas = [wb[hoja_pedida]] if hoja_pedida else hojas_en_orden(wb)
    for ws in hojas:
        filas = [
            [normalizar(c.value) for c in fila] for fila in ws.iter_rows(min_row=1, max_row=15)
        ]
        for nfila, encabezados in enumerate(filas, 1):
            if not any(a in h for h in encabezados for a in COLUMNAS_BD["respuesta"]):
                continue
            mapa = _mapear_encabezados(encabezados)
            faltan = REQUERIDAS - set(mapa)
            if faltan and nfila > 1:
                arriba = filas[nfila - 2]
                juntos = [h or arriba[i] for i, h in enumerate(encabezados)]
                mapa_juntos = _mapear_encabezados(juntos)
                if not REQUERIDAS - set(mapa_juntos):
                    mapa, faltan = mapa_juntos, set()
            if faltan:
                raise SystemExit(
                    f"En la hoja '{ws.title}' fila {nfila} no se hallaron las columnas: "
                    f"{sorted(faltan)}. Encabezados leidos: "
                    f"{[h for h in encabezados if h][:30]}"
                )
            return ws, nfila, mapa
    raise SystemExit(
        "No se encontro ninguna hoja con la columna 'RESPUESTA TRAMITE GLOSA Y/O ACTA' "
        f"(o 'RESPUESTA A LA GLOSA INICIAL Y/O ACTA'). Hojas del archivo: {wb.sheetnames}"
    )


def encabezado_en_dos_renglones(ws, fila_enc, col):
    """¿Los nombres de las columnas vienen en el renglón de arriba (GFI-CAR-FO-18)?

    En ese formato oficial las columnas nuevas (gestor y novedad) van al final:
    insertar una en el medio correría todas las del análisis de responsabilidad.
    """
    return fila_enc > 1 and any(
        ws.cell(row=fila_enc, column=i + 1).value in (None, "") for i in col.values()
    )


def _columna_nueva_al_final(ws, fila_enc, encabezado, ancho):
    """Agrega (o reutiliza) una columna al final, con el estilo del encabezado de al lado.

    Va en el renglón de arriba, combinado con el de abajo, como las demás del
    formato. Si ya existe (se corre otra vez sobre el mismo archivo), la reutiliza.
    """
    arriba = fila_enc - 1
    for fila in (arriba, fila_enc):
        for c in ws[fila]:
            if normalizar(c.value) == encabezado:
                return c.column - 1
    ultima = max(
        (c.column for fila in (arriba, fila_enc) for c in ws[fila] if c.value not in (None, "")),
        default=0,
    )
    destino = ultima + 1
    modelo = ws.cell(row=arriba, column=ultima)
    celda = ws.cell(row=arriba, column=destino)
    celda.value = encabezado
    if modelo.has_style:
        celda.font = copy(modelo.font)
        celda.fill = copy(modelo.fill)
        celda.border = copy(modelo.border)
        celda.alignment = copy(modelo.alignment)
    ws.merge_cells(start_row=arriba, start_column=destino, end_row=fila_enc, end_column=destino)
    ws.column_dimensions[openpyxl.utils.get_column_letter(destino)].width = ancho
    return destino - 1


def resolver_fila(factura, valor, obs, acta_fila, general):
    """Devuelve (respuesta, acta, fecha, notas_de_revision).

    `acta_fila` es el numero de acta que ya trae la fila (o None). Cuando
    existe manda sobre el que se lea en la observacion: lo puso el auditor.
    """
    acta_obs, fecha_obs, resp_obs = parsear_obs(obs)
    acta_ref = acta_fila or acta_obs
    notas = []
    if acta_fila and acta_obs and acta_fila != acta_obs:
        notas.append(f"la fila dice acta {acta_fila} y la observacion dice acta {acta_obs}")
    candidatas = general.get(factura.upper(), [])

    grupo = []
    if candidatas:
        por_acta = defaultdict(list)
        for c in candidatas:
            por_acta[c["acta"]].append(c)
        if acta_ref in por_acta:
            grupo = por_acta[acta_ref]
        else:
            con_cuadre = [
                g for g in por_acta.values() if buscar_subconjunto([c["val"] for c in g], valor)
            ]
            candidatos = con_cuadre or list(por_acta.values())
            grupo = max(candidatos, key=lambda g: g[0]["fecha"] or datetime.min)
            if acta_ref and grupo:
                notas.append(
                    f"la NC cita acta {acta_ref}; circularizacion la registra en acta {grupo[0]['acta']}"
                )

    if grupo:
        acta, fecha = grupo[0]["acta"], grupo[0]["fecha"]
        # Solo lo ACEPTADO. Las glosas de valor 0 son las que la entidad levanto,
        # las que se ratificaron o las que la ESE no acepto: no pintan en una nota
        # credito. Se escribe un parrafo por cada renglon aceptado, SIN agrupar los
        # que repiten texto, porque dos renglones iguales son dos glosas y agrupar
        # los esconderia la plata de uno de ellos.
        aceptadas = [c for c in grupo if c["val"] > 0]
        if aceptadas:
            # La linea en blanco es lo que separa una glosa de la siguiente, asi
            # que dentro de un concepto no puede haber ninguna: el 1,2% de los
            # renglones de la circularizacion trae una, y sin esto el lector no
            # distingue donde termina una glosa y empieza otra.
            conceptos, ratificados = [], []
            for c in aceptadas:
                if not c["concepto"]:
                    continue
                limpio, quitadas = sin_lo_ratificado(re.sub(r"\n\s*\n+", "\n", c["concepto"]))
                conceptos.append(limpio)
                ratificados += quitadas
            sin_aceptar = [c for c in aceptadas if "ACEPTA" not in c["concepto"].upper()]
            if sin_aceptar:
                notas.append(
                    f"{len(sin_aceptar)} renglon(es) tienen valor aceptado pero su texto "
                    f"no dice que la ESE acepte: revisar redaccion en la circularizacion"
                )
            # El valor registrado del renglon y la cifra que su texto anuncia
            # pueden no coincidir: el acta se digita a mano. Se comparan uno a
            # uno. Ojo con el patron habitual de que el PRIMER renglon encabeza
            # con el total de la nota y despues desglosa los servicios: eso no
            # es un error de plata, solo de redaccion, y se avisa aparte.
            descuadres, encabeza_total = [], 0
            for c in aceptadas:
                cifra = cifra_encabezado(c["concepto"])
                if cifra is None or cifra == c["val"]:
                    continue
                # Varias partidas aceptadas en el mismo renglon ($12.600 +
                # $49.770 + $501.225), o una primera cifra que es de una nota
                # anterior ("ACEPTO EN GLOSA INICIAL $857.830"): cuadra si lo
                # que el texto dice que se acepta suma el valor del renglon.
                if sum(cifras_aceptadas(c["concepto"])) == c["val"]:
                    continue
                if cifra == valor:
                    encabeza_total += 1
                else:
                    descuadres.append((cifra, c["val"]))
            avisos = []
            if descuadres:
                detalle = "; ".join(
                    f"el texto dice {a_texto(x)} pero el valor aceptado es {a_texto(y)}"
                    for x, y in descuadres[:3]
                )
                mas = f" (y {len(descuadres) - 3} mas)" if len(descuadres) > 3 else ""
                avisos.append(f"Texto del acta descuadrado con su propio valor: {detalle}{mas}")
                notas.append(avisos[-1])
            if encabeza_total:
                notas.append(
                    f"{encabeza_total} renglon(es) encabezan con el total de la nota "
                    f"({a_texto(valor)}) y luego lo desglosan: no es diferencia de plata"
                )

            total = sum(c["val"] for c in aceptadas)
            novedad = ""
            if total != valor:
                dif = total - valor
                sobra = "de mas en el acta" if dif > 0 else "de mas en la nota"
                cuadra = buscar_subconjunto([c["val"] for c in aceptadas], valor)
                pista = (
                    " (la nota corresponde a algunos renglones del acta, no a todos)"
                    if cuadra
                    else " (ningun grupo de renglones del acta da el valor de la nota)"
                )
                if dif > 0 and acreditado_por_saneamiento(obs) == valor:
                    novedad = (
                        f"El acta acepta {a_texto(total)} y la nota credito acredita "
                        f"{a_texto(valor)}: la diferencia de {a_texto(dif)} esta aplicada "
                        f"como saneamiento, segun la observacion de la propia nota."
                    )
                else:
                    novedad = (
                        f"El acta acepta {a_texto(total)} y la nota credito acredita "
                        f"{a_texto(valor)}: diferencia {a_texto(abs(dif))} {sobra}.{pista}"
                    )
                notas.append(novedad)
            for linea in ratificados:
                corto = " ".join(linea.split())
                avisos.append(
                    "Se quito de la respuesta lo ratificado, que la nota no acredita: «"
                    + (corto[:110] + "…" if len(corto) > 110 else corto)
                    + "»"
                )
                notas.append(avisos[-1])
            novedad = " · ".join([n for n in ([novedad] if novedad else []) + avisos])
            return "\n\n".join(conceptos), acta, fecha, novedad, notas
        novedad = (
            f"El acta no registra ningun valor aceptado para esta factura y la nota "
            f"credito acredita {a_texto(valor)}. Respuesta tomada de la observacion de la nota."
        )
        notas.append(novedad)
        return resp_obs, acta, fecha, novedad, notas

    novedad = (
        "La factura no aparece en la circularizacion bajo esa acta. "
        "Respuesta y datos tomados de la observacion de la nota credito."
    )
    notas.append(novedad)
    return resp_obs, acta_ref, fecha_obs, novedad, notas


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    rehacer = "--rehacer" in sys.argv
    hoja = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--hoja=")), None)
    if len(args) < 3:
        print(__doc__)
        sys.exit(1)
    ruta_bd, ruta_circ, ruta_salida = args[:3]
    ruta_reporte = args[3] if len(args) > 3 else None

    # El orden de los dos archivos no importa: la circularizacion es la que
    # trae la hoja GENERAL. Asi el lanzador puede recibirlos arrastrados en
    # cualquier orden sin que el auditor tenga que acordarse de cual va primero.
    def tiene_general(ruta):
        wb = openpyxl.load_workbook(ruta, read_only=True)
        try:
            return "GENERAL" in wb.sheetnames
        finally:
            wb.close()

    if tiene_general(ruta_bd) and not tiene_general(ruta_circ):
        ruta_bd, ruta_circ = ruta_circ, ruta_bd
        print("(los archivos venian al reves; se corrigio el orden solo)")

    general = cargar_general(ruta_circ)
    gestores = cargar_gestores(ruta_circ)
    wb = openpyxl.load_workbook(ruta_bd)
    ws, fila_enc, col = localizar_hoja_y_encabezados(wb, hoja)
    if ws.sheet_state != "visible":
        print(f"OJO: la hoja '{ws.title}' esta oculta en el archivo.")
    otras = [o.title for o in wb.worksheets if o is not ws and o.sheet_state != "visible"]
    if otras:
        print(f"(no se tocaron las hojas ocultas: {', '.join(otras)})")
    # El valor y el numero de acta se leen por su resultado, no por su formula
    # (ver valor_calculado). El libro que se guarda sigue siendo el original,
    # para no perder las formulas del auditor.
    wb_calc = openpyxl.load_workbook(ruta_bd, read_only=True, data_only=True)
    calculado = {
        n: fila
        for n, fila in enumerate(
            wb_calc[ws.title].iter_rows(min_row=fila_enc + 1, values_only=True), fila_enc + 1
        )
    }
    wb_calc.close()
    letra = openpyxl.utils.get_column_letter
    print(
        f"Hoja '{ws.title}', encabezados en la fila {fila_enc}. Columnas detectadas: "
        + ", ".join(f"{c}={letra(i + 1)}" for c, i in sorted(col.items(), key=lambda x: x[1]))
    )

    # Columna nueva al final para avisar diferencias entre lo aceptado en el acta
    # y lo que realmente acredito la nota credito.
    ENC_NOVEDAD = "NOVEDAD ACEPTADO VS NOTA CREDITO"
    ENC_GESTOR = "GESTOR DEL ACTA"
    dos_renglones = encabezado_en_dos_renglones(ws, fila_enc, col)
    col_novedad = col_gestor = None
    if dos_renglones:
        # GFI-CAR-FO-18: el gestor y la novedad van al final, sin correr nada.
        col_gestor = _columna_nueva_al_final(ws, fila_enc, ENC_GESTOR, 30)
        col_novedad = _columna_nueva_al_final(ws, fila_enc, ENC_NOVEDAD, 60)
        print(f"Gestor del acta en la columna {letra(col_gestor + 1)} (al final del formato)")
    for c in ws[fila_enc]:  # reutilizar la columna si el archivo ya la trae
        if col_novedad is not None:
            break
        if normalizar(c.value) == ENC_NOVEDAD:
            col_novedad = c.column - 1
            break
    if col_novedad is None:
        col_novedad = max(i for c, i in col.items()) + 1
        while ws.cell(row=fila_enc, column=col_novedad + 1).value not in (None, ""):
            col_novedad += 1
        ws.cell(row=fila_enc, column=col_novedad + 1).value = ENC_NOVEDAD
    print(f"Novedades se escriben en la columna {letra(col_novedad + 1)}")

    reporte, llenas, solo_respuesta = [], 0, 0
    gestor_por_fila = {}
    for fila in ws.iter_rows(min_row=fila_enc + 1):
        factura = limpiar(fila[col["factura"]].value)
        if not factura:
            continue
        # Se trabaja la fila cuando le falta la respuesta, que es la columna que
        # da sentido al registro. Numero y fecha pueden venir ya puestos.
        # Con --rehacer se reescriben ademas las filas de tipo ACTA que ya
        # tienen respuesta, para poder volver a correr sobre un archivo ya
        # diligenciado cuando cambian las reglas o se corrige la circularizacion.
        # Las de tipo TRAMITE nunca se tocan: ese texto no sale del acta.
        # "ACTA", pero tambien "ACTA- ALBA": el auditor a veces le agrega el
        # nombre del gestor a la celda del tipo. Lo que no puede entrar es
        # TRAMITE, cuyo texto no sale del acta.
        # Sin columna de tipo (GFI-CAR-FO-18) lo dice el número: «NO. ACTA 895»
        # es acta y el consecutivo de DGH (195911) es trámite.
        num_crudo = limpiar(fila[col["num"]].value)
        if "tipo_tramite" in col:
            tipo = normalizar(fila[col["tipo_tramite"]].value)
            es_acta, es_tramite = tipo.startswith("ACTA"), tipo.startswith("TRAMITE")
        else:
            es_acta = "ACTA" in normalizar(num_crudo)
            es_tramite = not es_acta and bool(RE_NUM_TRAMITE.fullmatch(num_crudo))
        if es_tramite:
            # Nunca, ni con la respuesta vacía: su texto no sale de un acta, y
            # su número leído como acta daría otra (195911 -> 1959).
            if not limpiar(fila[col["respuesta"]].value):
                reporte.append(
                    {
                        "fila": fila[0].row,
                        "factura": factura,
                        "valor_nota": "",
                        "acta": "",
                        "nota": "fila de TRAMITE con la respuesta vacia: no se trabaja, "
                        "su texto no sale de un acta",
                    }
                )
            continue
        if limpiar(fila[col["respuesta"]].value) and not (rehacer and es_acta):
            continue
        nfila = fila[0].row

        def celda(campo, nombre):
            j = col[campo]
            calc = calculado.get(nfila, ())
            return valor_calculado(
                fila[j].value, calc[j] if j < len(calc) else None, f"fila {nfila}, {nombre}"
            )

        valor = a_numero(celda("valor", "VLR NOTA"))
        acta_fila = numero_de_acta(celda("num", "NO DE TRAMITE Y/O ACTA"))
        fecha_fila = a_fecha(fila[col["fecha"]].value)
        respuesta, acta, fecha, novedad, notas = resolver_fila(
            factura, valor, fila[col["obs"]].value, acta_fila, general
        )
        # La fecha nunca se cambia, pero si no es la que registra la
        # circularizacion se avisa: es la que despues se cita como respaldo.
        if fecha and fecha_fila and fecha.date() != fecha_fila.date():
            notas.append(
                f"la fila trae fecha {fecha_fila:%d/%m/%Y} y la circularizacion registra el "
                f"acta {acta} el {fecha:%d/%m/%Y}: confirmar la fecha real (no se cambio)"
            )
        if respuesta:
            celda = fila[col["respuesta"]]
            celda.value = respuesta
            celda.alignment = openpyxl.styles.Alignment(wrap_text=True, vertical="top")
        celda_nov = ws.cell(row=fila[0].row, column=col_novedad + 1)
        celda_nov.value = novedad or None
        if dos_renglones:
            celda_nov.alignment = openpyxl.styles.Alignment(wrap_text=True, vertical="top")
        # Nunca se pisa un numero o una fecha que ya estaban escritos.
        if acta and fila[col["num"]].value is None:
            fila[col["num"]].value = acta
        if fecha and fila[col["fecha"]].value is None:
            fila[col["fecha"]].value = fecha
            fila[col["fecha"]].number_format = "dd/mm/yyyy"
        if acta and gestores.get(acta):
            gestor_por_fila[fila[0].row] = gestores[acta]
        elif acta and gestores:
            notas.append(
                f"el acta {acta} no esta en la hoja CONCILIACIONES REALIZADAS: queda sin gestor"
            )
        llenas += 1
        if acta_fila and fila[col["fecha"]].value is not None:
            solo_respuesta += 1
        if not respuesta:
            notas.append("SIN RESPUESTA: revisar manualmente")
        for n in notas:
            reporte.append(
                {
                    "fila": fila[0].row,
                    "factura": factura,
                    "valor_nota": valor,
                    "acta": acta,
                    "nota": n,
                }
            )

    # Columna del gestor, pegada a la respuesta: es lo primero que pregunta el
    # auditor cuando un acta trae una inconsistencia. Se inserta despues de
    # escribir todo lo demas, para que openpyxl corra solo las columnas que ya
    # quedaron puestas (incluida la de novedad).
    ya_esta = any(normalizar(c.value) == ENC_GESTOR for c in ws[fila_enc])
    if dos_renglones:
        for nfila, gestor in gestor_por_fila.items():
            ws.cell(row=nfila, column=col_gestor + 1).value = gestor
            ws.cell(row=nfila, column=col_gestor + 1).alignment = openpyxl.styles.Alignment(
                vertical="top"
            )
    elif gestor_por_fila and not ya_esta:
        destino = col["respuesta"] + 2  # 1-based, inmediatamente a la derecha
        ws.insert_cols(destino)
        ws.cell(row=fila_enc, column=destino).value = ENC_GESTOR
        for nfila, gestor in gestor_por_fila.items():
            ws.cell(row=nfila, column=destino).value = gestor
        print(f"Gestor del acta en la columna {letra(destino)} ({len(gestor_por_fila)} filas)")

    wb.save(ruta_salida)
    print(f"Filas diligenciadas: {llenas} (de ellas {solo_respuesta} ya traian numero y fecha)")
    print(f"Archivo generado: {ruta_salida}")
    if ruta_reporte:
        with open(ruta_reporte, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=["fila", "factura", "valor_nota", "acta", "nota"])
            w.writeheader()
            w.writerows(reporte)
        print(f"Reporte de revision ({len(reporte)} notas): {ruta_reporte}")
    else:
        for r in reporte:
            print(f"  fila {r['fila']} {r['factura']}: {r['nota']}")


if __name__ == "__main__":
    main()
