"""_cruce_dgh.py — Motor común para ubicar el servicio de una objeción en el DGH.

EL PROBLEMA. Las entidades (FAMISANAR, el Dispensario Médico, …) mandan las
objeciones diciendo el servicio a su manera: con el catálogo IUM
(``91022534``, «LINEA INFUSION E INYECCION - JERINGA 1ML 25G»), con el código
del medicamento rellenado con ceros (``P32606-02`` donde el HUS tiene
``32606-2``) o simplemente con el nombre («MONITOREO ELECTROCARDIOGRAFICO
CONTINUO (HOLTER)»). Dinámica Gerencial sólo reconoce **su** código, así que
sin traducirlo el renglón no se puede cargar.

QUÉ HACE ESTE MÓDULO. Con el export de servicios facturados del DGH busca,
**dentro de la misma factura**, de qué servicio habla cada objeción, puntuando
cada renglón por código, nombre y valor. Devuelve el renglón encontrado con su
NIVEL DE CONFIANZA (ALTA / MEDIA / BAJA) o vacío. **Nunca inventa un
servicio:** sin candidato con puntaje suficiente devuelve un cruce vacío y el
bot que lo llama deja lo que ya sabía y manda el renglón a revisión.

Lo usan `organizar_objeciones_famisanar.py` y
`organizar_objeciones_dispensario.py`. Vive aparte —como `_dinero.py`— para
que la lógica del cruce no se duplique y se separe entre bots.
"""

from __future__ import annotations

import difflib
import math
import re
import unicodedata
from collections import defaultdict
from pathlib import Path

from _dinero import a_entero, a_texto

# ─── Columnas del export de servicios facturados del DGH ─────────────────────

COLUMNAS_DGH_SERVICIOS = {
    # "SERVICOS DGH" (sin la I) es como sale el encabezado en algunos exports:
    # sin ese alias la columna del código se perdía y el archivo salía con
    # SLNSERPRO vacío aunque el cruce sí hubiera encontrado el renglón.
    # El DGH le cambia el nombre a esta columna entre exports: «SERVICIOS DGH»,
    # «SERVICOS DGH» (sin la I), «SLNSERPRO_SERVICIO» y —desde el export del
    # 25-09-2026— «SERVICIOS FACTURADOS». Si el alias falta, el lector se va por
    # la del CUPS, que trae el código PELADO: escribe 903883 donde el DGH tiene
    # 903883H y 881302 donde tiene 881302AMB, y esos renglones no se pueden
    # cargar. Por eso la lista se amplía en vez de corregirse.
    # 19-10-2026: el export de AXA trae «SERVICIO DGH», en singular. Sin el
    # alias, el 831207A de la capsulorrafia salía como 831207. Y el de SALUD
    # TOTAL del 13-10 trae «SERVICIOS FACTURADOS DGH»: sin él, DGH rechazó 15
    # renglones (129A02 por 129A02H, 903883 por 903883H, 890475 por 39140H-11…).
    # 26-11-2026: el de FAMISANAR del 23-NOV trae «SERVICIOS SGH», con S. Sin
    # el alias, DGH rechazó 178 renglones (897011 por 897011S1, 5DSA01 por
    # 5DSA01S1…).
    # 10-12-2026: el que subió Yesid a la pantalla de OBJECIONES trae
    # «SERVICIOS DE FACTURAS DGH», con las otras ocho columnas de siempre. Sin el
    # alias, el botón se paró con el aviso de DGH-13.
    "codigo": {
        "SERVICIOS DE FACTURAS DGH",
        "SERVICIOS_DE_FACTURAS_DGH",
        "SERVICIOS SGH",
        "SERVICIOS_SGH",
        "SERVICIOS FACTURADOS DGH",
        "SERVICIOS_FACTURADOS_DGH",
        "SERVICIO DGH",
        "SERVICIO_DGH",
        "SERVICIOS DGH",
        "SERVICIOS_DGH",
        "SERVICOS DGH",
        "SERVICOS_DGH",
        "SERVICIOS FACTURADOS",
        "SERVICIOS_FACTURADOS",
        "SLNSERPRO SERVICIO",
        "SLNSERPRO_SERVICIO",
    },
    "desc_institucional": {"DESCRIPCION INSTITUCIONAL", "DESCRIPCION_INSTITUCIONAL"},
    "cups": {"SLNSERPRO CUPS", "SLNSERPRO_CUPS"},
    "desc_cups": {"DESCRIPCION CUPS", "DESCRIPCION_CUPS"},
    "cod_medicamento": {"CODIGO MEDICAMENTO", "CODIGO_MEDICAMENTO"},
    "nombre_medicamento": {"NOMBRE MEDICAMENTO", "NOMBRE_MEDICAMENTO"},
    "centro_costo": {"NOM CENTRO COSTO", "NOM_CENTRO_COSTO", "CENTRO COSTO", "CENTRO_COSTO"},
    "factura": {"FACTURA", "NRO_FACTURA", "NRO FACTURA", "NUMERO FACTURA"},
    "cantidad": {"CAT SERVICIOS", "CAT_SERVICIOS", "CANTIDAD", "CANT"},
    "valor": {"VR SERVICIO", "VR_SERVICIO", "VALOR SERVICIO"},
}


# ─── Normalización de texto y códigos ────────────────────────────────────────

# Palabras que no distinguen un servicio de otro.
VACIAS_DESC = frozenset(
    {
        "DE", "DEL", "LA", "EL", "LOS", "LAS", "POR", "CON", "SIN", "PARA", "EN",
        "A", "Y", "O", "X", "AL", "UN", "UNA", "SU", "MAS", "REF", "TIPO",
    }
)  # fmt: skip

# Palabras de PRESENTACIÓN: dicen CÓMO viene el medicamento o el insumo
# (la forma, el envase, la unidad de medida), nunca QUÉ es. Casi todos los
# renglones de una factura las comparten, así que si pesaran igual que el
# principio activo, 'CLINDAMICINA ... SOLUCION INYECTABLE' se cruzaría con
# 'MIDAZOLAM ... SOLUCION INYECTABLE' sólo por esas dos palabras.
PRESENTACION_DESC = frozenset(
    """
    SOLUCION SOLUCIONES SLN SOL INYECTABLE INY INYECCION INYECTABLES
    AMPOLLA AMPOLLAS AMP TABLETA TABLETAS TAB CAPSULA CAPSULAS CAP
    COMPRIMIDO GRAGEA POLVO LIOFILIZADO SUSPENSION JARABE CREMA UNGUENTO
    GEL GOTAS OVULO SUPOSITORIO PARCHE INFUSION PERFUSION VIAL FRASCO FCO
    BOLSA BOLSAS SOBRE SACHET UNIDAD UNIDADES RECONSTITUIR ESTERIL
    MG ML L G GR GRS KG MCG UG UI MEQ MMOL CC MT MTS CM MM FR FRENCH NO NUM
    """.split()
)

_RE_NO_ALFA = re.compile(r"[^A-Z0-9 ]+")
_RE_NUM_LETRA = re.compile(r"(?<=\d)(?=[A-Z])")
_RE_LETRA_NUM = re.compile(r"(?<=[A-Z])(?=\d)")


def avisar_a_la_pantalla(mensaje: str) -> None:
    """Deja el aviso del bot también donde lo lee la pantalla Automatizaciones.

    Revisión en contra del 24-10-2026. Por consola el bot avisa con su
    registro, que sale en la consola. Corrido desde la pantalla, el registro va
    al del motor y la pantalla solo lee lo que el bot escribe en la salida; el
    auditor veía «La herramienta terminó con error» sin saber qué columna
    faltaba. Se escribe en la salida de errores solo si el registro no está
    saliendo ya por la consola, para no repetirlo allá.
    """
    import logging
    import sys

    consola = (sys.stdout, sys.stderr)
    if any(getattr(h, "stream", None) in consola for h in logging.getLogger().handlers):
        return
    print(f"ERROR: {mensaje}", file=sys.stderr)


def norm_header(h: object) -> str:
    """Normaliza un encabezado: mayúsculas, sin tildes, sin espacios de más."""
    s = unicodedata.normalize("NFKD", str(h or "").strip().upper())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(s.split())


def con_codigo_slnserpro(encabezados: list) -> list:
    """Los encabezados, con la columna del código de servicio llamada
    SLNSERPRO_SERVICIO aunque el export de DGH la traiga con otro de sus nombres
    («SERVICIOS DGH», «SERVICIO DGH», «SERVICIOS FACTURADOS»…, los de
    `COLUMNAS_DGH_SERVICIOS["codigo"]`). Los bots de COOSALUD buscan ese nombre:
    el 09-11-2026 un export con «SERVICIOS DGH» quedó como «no es la base de
    servicios» y no se pudo usar. Si ya viene SLNSERPRO_SERVICIO, no se toca."""
    nombres = [norm_header(h) for h in encabezados]
    if "SLNSERPRO_SERVICIO" in nombres:
        return list(encabezados)
    alias = {norm_header(a) for a in COLUMNAS_DGH_SERVICIOS["codigo"]}
    salida = list(encabezados)
    for i, n in enumerate(nombres):
        if n in alias:
            salida[i] = "SLNSERPRO_SERVICIO"
            break
    return salida


# ─── Nombres equivalentes (P-16) ─────────────────────────────────────────────
#
# El mismo servicio con dos nombres: la entidad escribe uno y el DGH el otro, y el
# cruce los dejaba en MEDIA o en REVISAR. Yesid, 09-12-2026 (G-73, P-16): «Se crea
# la lista con esas cuatro y las que usted agregue, solo con las parejas que usted
# apruebe». Cada pareja es (el nombre que se deja, el que se cambia por él), ya sin
# tildes. Una pareja nueva entra SOLO con la aprobación de Yesid, con su fecha: un
# sinónimo equivocado cruza un servicio con otro, y eso es plata.
NOMBRES_EQUIVALENTES: tuple[tuple[str, str], ...] = (
    ("SODIO CLORURO", "SOLUCION SALINA"),
    ("PARACETAMOL", "ACETAMINOFEN"),
    ("METAMIZOL", "DIPIRONA"),
    ("COLECALCIFEROL", "VITAMINA D3"),
)
_EQUIVALENTES = tuple(
    (re.compile(r"\b" + re.escape(otro) + r"\b"), queda) for queda, otro in NOMBRES_EQUIVALENTES
)


def norm_desc(texto: object) -> str:
    """MAYÚSCULAS, sin tildes, sin puntuación, espacios colapsados, y con el nombre
    de la lista de equivalentes (P-16): «ACETAMINOFEN 500 MG» queda «PARACETAMOL 500
    MG», del lado de la entidad y del lado del DGH."""
    if texto is None:
        return ""
    plano = " ".join(_RE_NO_ALFA.sub(" ", norm_header(texto)).split())
    for patron, queda in _EQUIVALENTES:
        plano = patron.sub(queda, plano)
    return plano


def palabras_desc(desc: str) -> set[str]:
    """Palabras significativas, separando número y unidad pegados (1ML → 1 ML),
    para que 'JERINGA DESECHABLE 1ML' del DGH y 'JERINGA 1 ML CON AGUJA' de la
    entidad compartan las mismas palabras."""
    if not desc:
        return set()
    t = _RE_LETRA_NUM.sub(" ", _RE_NUM_LETRA.sub(" ", desc))
    return {w for w in t.split() if w and w not in VACIAS_DESC}


def palabras_del_nombre(desc: object) -> set[str]:
    """Las palabras que nombran el servicio: sin los números sueltos ni la
    presentación (AMP, ML, MG…), que las comparte cualquiera. La VASOPRESINA
    «20 UI» no es el CATÉTER INTRAVENOSO «20», ni la «Bureta 150ml» es la
    JERINGA DESECHABLE 10 ML. No la usa el cruce por puntaje: sirve para
    completar o confirmar un renglón por el nombre."""
    return {
        w for w in palabras_desc(norm_desc(desc)) if not w.isdigit() and w not in PRESENTACION_DESC
    }


# El mismo par de nombres se compara una y otra vez (una objeción contra los
# mil renglones de la factura, y la misma objeción en varias facturas).
_CACHE_PARECIDO: dict[tuple[str, str], float] = {}


def parecido_desc(a: str, b: str) -> float:
    """0..1 — parecido entre dos nombres de servicio ya normalizados."""
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    clave = (a, b) if a <= b else (b, a)
    guardado = _CACHE_PARECIDO.get(clave)
    if guardado is not None:
        return guardado
    r = _parecido_desc(a, b)
    if len(_CACHE_PARECIDO) > 200_000:
        _CACHE_PARECIDO.clear()
    _CACHE_PARECIDO[clave] = r
    return r


def _parecido_desc(a: str, b: str) -> float:
    ratio = difflib.SequenceMatcher(None, a, b).ratio()
    if a in b or b in a:
        ratio = max(ratio, 0.90)
    ta, tb = palabras_desc(a), palabras_desc(b)
    if ta and tb:
        comunes = ta & tb
        # Sin ninguna palabra de fondo en común, el parecido letra a letra es
        # ruido ('VITAMINA D3 CAP X 1 000' vs. 'JERINGA 1ML 25G'): se topa.
        if not {w for w in comunes if len(w) >= 3 and not w.isdigit()}:
            ratio = min(ratio, 0.30)
        ratio = max(ratio, len(comunes) / len(ta | tb) * 0.95)
        # Cobertura: qué tanto del nombre más corto está dentro del más largo.
        # La entidad antepone la categoría ('LINEA INFUSION E INYECCION - …') y
        # el DGH usa el nombre pelado.
        corto = min(len(ta), len(tb))
        cobertura = len(comunes) / corto if corto else 0.0
        if corto < 2 or len(comunes) < 2:
            cobertura = min(cobertura, 0.55)
        ratio = max(ratio, cobertura * 0.85)
    return ratio


# ─── Cruce por las palabras PROPIAS del servicio ─────────────────────────────
#
# La entidad manda el nombre reglamentario completo ('CEFTRIAXONA (SAL SODICA)
# POLVO PARA RECONSTITUIR A SOLUCION INYECTABLE 1 G') y el DGH el nombre corto
# del hospital ('CEFTRIAXONA AMP X 1 GR'). Comparar letra a letra los dos
# nombres no sirve: el parecido se hunde por las palabras que la entidad agrega
# de más. Lo que sí identifica el servicio son sus palabras PROPIAS: las que
# dentro de ESA factura casi ningún otro renglón usa. 'CEFTRIAXONA' aparece en
# un solo servicio de la factura; 'SOLUCION' aparece en veinte.


def pesos_propios(lineas: list["LineaDgh"]) -> dict[str, float]:
    """Cuánto identifica cada palabra DENTRO de esta factura.

    Una palabra que usan muchos servicios de la factura no distingue nada y
    pesa poco; la que usa uno solo pesa mucho. Las palabras de presentación
    (SOLUCION, AMP, ML…) pesan cero: nunca dicen qué servicio es.
    """
    por_codigo: dict[str, set[str]] = {}
    for linea in lineas:
        propias = por_codigo.setdefault(linea.codigo, set())
        for palabras in linea.palabras.values():
            propias |= palabras
    total = max(len(por_codigo), 1)
    cuantos: dict[str, int] = {}
    for palabras in por_codigo.values():
        for w in palabras:
            cuantos[w] = cuantos.get(w, 0) + 1
    return {
        w: 0.0 if w in PRESENTACION_DESC else math.log(1 + total / n) for w, n in cuantos.items()
    }


def _emparejar(ta: set[str], tb: set[str]) -> tuple[set[str], set[str]]:
    """Palabras compartidas, aceptando de paso las variantes de escritura:
    FOLLEY/FOLEY, HUMIDIFICADOR/HUMIFICADOR, FILTRO/FILTROS. Devuelve las
    palabras emparejadas vistas desde cada lado."""
    comunes = ta & tb
    sueltas_a = [w for w in ta - comunes if len(w) >= 5 and not w.isdigit()]
    sueltas_b = [w for w in tb - comunes if len(w) >= 5 and not w.isdigit()]
    if not sueltas_a or not sueltas_b:
        return comunes, comunes
    lado_a, lado_b = set(comunes), set(comunes)
    for wb in sueltas_b:
        for wa in sueltas_a:
            if _casi_igual(wa, wb):
                lado_a.add(wa)
                lado_b.add(wb)
                break
    return lado_a, lado_b


# Las mismas palabras se comparan una y otra vez contra todos los renglones de
# la factura: se guarda el resultado.
_CACHE_CASI_IGUAL: dict[tuple[str, str], bool] = {}


def _casi_igual(a: str, b: str) -> bool:
    """La misma palabra escrita distinto (FOLLEY/FOLEY, FILTRO/FILTROS)."""
    if abs(len(a) - len(b)) > 3 or a[0] != b[0]:
        return False
    clave = (a, b) if a <= b else (b, a)
    r = _CACHE_CASI_IGUAL.get(clave)
    if r is None:
        if len(_CACHE_CASI_IGUAL) > 100_000:
            _CACHE_CASI_IGUAL.clear()
        r = difflib.SequenceMatcher(None, a, b).ratio() >= 0.86
        _CACHE_CASI_IGUAL[clave] = r
    return r


def _masa(palabras: set[str], peso: dict[str, float]) -> float:
    return sum(peso.get(w, 1.0) for w in palabras)


def claves_busqueda(palabras: set[str]) -> set[str]:
    """Por qué buscar un nombre: cada palabra y, si es larga, sus tres primeras
    letras, para que FOLLEY alcance a FOLEY y FILTRO a FILTROS."""
    claves = set(palabras)
    claves |= {w[:3] for w in palabras if len(w) >= 5 and not w.isdigit()}
    return claves


def indice_palabras(lineas: list["LineaDgh"]) -> dict[str, list["LineaDgh"]]:
    """Qué renglones de la factura puede nombrar cada palabra. Sirve para no
    puntuar los mil renglones de una factura contra una objeción que no tiene
    ni una palabra en común con casi ninguno."""
    indice: dict[str, list[LineaDgh]] = defaultdict(list)
    for linea in lineas:
        propias = set()
        for palabras in linea.palabras.values():
            propias |= palabras
        for clave in claves_busqueda(propias):
            indice[clave].append(linea)
    return dict(indice)


def parecido_propio(ta: set[str], linea: "LineaDgh", peso: dict[str, float]) -> float:
    """0..1 — qué tanto se identifican entre sí el nombre de la entidad y el de
    esta línea del DGH, contando sólo lo que de verdad distingue.

    Se mide en los dos sentidos y se combina (media armónica): la entidad tiene
    que reconocer al DGH y el DGH a la entidad. Si sólo se midiera de un lado,
    un nombre corto del DGH se 'cruzaría' con cualquier nombre largo que lo
    contuviera."""
    masa_a = _masa(ta, peso)
    if masa_a <= 0:
        return 0.0
    mejor = 0.0
    for tb in linea.palabras.values():
        masa_b = _masa(tb, peso)
        if masa_b <= 0:
            continue
        lado_a, lado_b = _emparejar(ta, tb)
        ca = min(_masa(lado_a, peso) / masa_a, 1.0)
        cb = min(_masa(lado_b, peso) / masa_b, 1.0)
        if ca <= 0 or cb <= 0:
            continue
        mejor = max(mejor, 2 * ca * cb / (ca + cb))
    return mejor


# ─── El código de glosa de 4 caracteres (P-22 SAVIA, P-81 SALUD TOTAL) ──────

#: El consecutivo con que se completa un código de glosa de 4 caracteres.
SUFIJO_DEL_CODIGO_DE_GLOSA = "01"
_RE_CODIGO_DE_CUATRO = re.compile(r"[A-Z]{2}\d{2}")


def completar_codigo_de_cuatro(codigo: object, sufijo: str = SUFIJO_DEL_CODIGO_DE_GLOSA) -> str:
    """TA02 → TA0201: el código de glosa de 4 caracteres se completa con «01».

    DGH pide el código de 6 (grupo, concepto y consecutivo). SAVIA lo manda de 4
    desde siempre (P-22), y SALUD TOTAL lo mandó así en el lote del 13-10-2026
    (TA02, SO34, CO07). Yesid los había completado a mano con «01» y DGH los
    aceptó; el 09-12-2026 (G-73, P-81) dijo que el bot lo haga, como SAVIA. El
    código que ya viene de 6 o más, o que no tiene la forma de dos letras y dos
    números, se deja tal cual: no se adivina.
    """
    cod = str(codigo or "").strip().upper()
    if _RE_CODIGO_DE_CUATRO.fullmatch(cod):
        return cod + sufijo
    return cod


def variantes_codigo(cod: object) -> set[str]:
    """Todas las formas en que la misma referencia puede venir escrita:
    la letra que antepone la entidad (P32606-02), la H que agrega el DGH al
    CUPS (903437H) y el sufijo rellenado con ceros (32606-02 = 32606-2)."""
    crudo = norm_header(cod)
    base = re.sub(r"[^A-Z0-9]", "", crudo)
    if not base:
        return set()
    v = {base}
    if len(base) > 1 and base[0] in ("P", "U") and base[1].isdigit():
        v.add(base[1:])
    if base.endswith("H") and base[:-1].isdigit():
        v.add(base[:-1])
    m = re.match(r"^([PU]?)([A-Z0-9]+)-0*(\d+)$", crudo)
    if m:
        v.add(re.sub(r"[^A-Z0-9]", "", f"{m.group(2)}{m.group(3)}"))
        v.add(re.sub(r"[^A-Z0-9]", "", f"{m.group(1)}{m.group(2)}{m.group(3)}"))
    return {x for x in v if x}


# Código largo pegado adelante del nombre ("1O1044511000101 OXIGENO").
_RE_COD_LARGO_PEGADO = re.compile(r"^[0-9A-Z]{7,}\s+(?=[A-Z])")


def formas_descripcion(desc: str) -> list[str]:
    """Formas alternativas de leer el nombre que escribió la entidad: completo,
    sin el código pegado adelante y sólo lo que va después del guion
    ('LINEA INFUSION E INYECCION - JERINGA 5 ML' → 'JERINGA 5 ML')."""
    base = norm_desc(desc)
    if not base:
        return []
    formas = [base]
    sin_cod = _RE_COD_LARGO_PEGADO.sub("", base)
    if sin_cod and sin_cod != base:
        formas.append(sin_cod)
    if " - " in (desc or ""):
        cola = norm_desc(desc.split(" - ")[-1])
        if cola and cola not in formas:
            formas.append(cola)
    return formas


_RE_FACTURA = re.compile(r"^([A-Za-z]+)0*(\d+)$")


def factura_larga(fac: object, ancho: int = 10) -> str:
    """HUS532670 → HUS0000532670 (rellena con ceros a `ancho` dígitos).
    Idempotente. Si no matchea el patrón, devuelve el texto tal cual."""
    s = str(fac or "").strip()
    m = _RE_FACTURA.match(s)
    if not m:
        return s
    return m.group(1).upper() + m.group(2).zfill(ancho)


# ─── Lectura del export del DGH ──────────────────────────────────────────────


class LineaDgh:
    """Un renglón del export de servicios facturados del DGH."""

    __slots__ = (
        "codigo",
        "descripcion",
        "descripciones",
        "palabras",
        "pesos",
        "indice",
        "codigos",
        "centro_costo",
        "cantidad",
        "valor",
        "unitario",
        "usos",
        "cod_med",
    )

    def __init__(
        self, codigo, descripcion, desc_cups, nombre_med, cups, cod_med, centro, cant, valor
    ):
        # Si el export no trae la columna de servicio, el CUPS o el código del
        # medicamento identifican la misma línea en DGH (igual que en el bot
        # del ADRES). Antes el renglón salía sin código aunque el cruce
        # acertara.
        self.codigo = codigo or cups or cod_med
        self.descripcion = descripcion or desc_cups or nombre_med
        self.descripciones = {norm_desc(d) for d in (descripcion, desc_cups, nombre_med) if d}
        self.palabras = {d: palabras_desc(d) for d in self.descripciones}
        self.pesos: dict[str, float] | None = None
        self.indice: dict[str, list[LineaDgh]] | None = None
        # El código de medicamento del export: lo traen los medicamentos y
        # los insumos, nunca un procedimiento (lo usa el bot de MUNDIAL).
        self.cod_med = cod_med
        self.codigos: set[str] = set()
        for c in (codigo, cups, cod_med):
            self.codigos |= variantes_codigo(c)
        self.centro_costo = centro
        self.cantidad = cant
        self.valor = valor
        self.unitario = (valor / cant) if cant else valor
        self.usos = 0


def leer_servicios_dgh(
    ruta: Path, avisar=None, exigir_codigo: bool = False
) -> dict[str, list[LineaDgh]]:
    """{factura: [servicios facturados]} desde el export del DGH.

    `avisar` es una función tipo `logger.warning` para los avisos no fatales.
    Con `exigir_codigo`, si el export no trae la columna del código del DGH
    se para en vez de irse por el CUPS (DGH-13): el CUPS no lleva el sufijo
    (897011 por 897011S1, 903883 por 903883H) y DGH rechaza esos renglones.
    Lo usa el botón «Objeciones DGH», donde ese aviso se perdía entre los demás
    (FAMISANAR 23-NOV, 26-11-2026: 178 renglones rechazados).
    """
    from openpyxl import load_workbook

    wb = load_workbook(filename=str(ruta), data_only=True, read_only=True)
    filas = None
    try:
        ws = wb.active
        filas = ws.iter_rows(values_only=True)
        headers = list(next(filas, ()) or ())
        norm = [norm_header(h) for h in headers]
        idx: dict[str, int] = {}
        for clave, alias in COLUMNAS_DGH_SERVICIOS.items():
            i = next((n for n, h in enumerate(norm) if h in alias), None)
            if i is not None:
                idx[clave] = i
        if "factura" not in idx or "valor" not in idx:
            raise ValueError(
                f"{ruta.name} no parece el export de servicios del DGH: no encontré "
                "las columnas FACTURA y Vr_SERVICIO."
            )
        if not {"codigo", "cups", "cod_medicamento"} & set(idx):
            raise ValueError(
                f"{ruta.name} no trae ninguna columna de código de servicio "
                "(SERVICIOS DGH / SLNSERPRO_CUPS / CODIGO_MEDICAMENTO): sin eso el "
                f"cruce dejaría SLNSERPRO vacío. Encabezados leídos: {[h for h in headers if h]}"
            )
        if "codigo" not in idx and exigir_codigo:
            raise ValueError(
                f"{ruta.name} no trae la columna del código del DGH (SERVICIOS DGH), y con el "
                "CUPS DGH rechaza los procedimientos: «la cuenta por cobrar no tiene asociado el "
                "servicio» (897011 por 897011S1). Encabezados leídos: "
                f"{[h for h in headers if h]}. Si la columna viene con otro nombre, pásele el "
                "export a Claude para agregarlo (DGH-13)."
            )
        if "codigo" not in idx and avisar is not None:
            avisar(
                f"  ⚠ {ruta.name} no trae la columna SERVICIOS DGH; se usará el CUPS o "
                "el código de medicamento como código del servicio."
            )

        def dato(fila, clave):
            i = idx.get(clave)
            return fila[i] if i is not None and i < len(fila) else None

        fuera: dict[str, list[LineaDgh]] = defaultdict(list)
        for fila in filas:
            if fila is None:
                continue
            factura = str(dato(fila, "factura") or "").strip()
            if not factura:
                continue
            fuera[factura_larga(factura)].append(
                LineaDgh(
                    codigo=str(dato(fila, "codigo") or "").strip(),
                    descripcion=str(dato(fila, "desc_institucional") or "").strip(),
                    desc_cups=str(dato(fila, "desc_cups") or "").strip(),
                    nombre_med=str(dato(fila, "nombre_medicamento") or "").strip(),
                    cups=str(dato(fila, "cups") or "").strip(),
                    cod_med=str(dato(fila, "cod_medicamento") or "").strip(),
                    centro=str(dato(fila, "centro_costo") or "").strip(),
                    cant=a_entero(dato(fila, "cantidad")),
                    valor=a_entero(dato(fila, "valor")),
                )
            )
        servicios = dict(fuera)
        # Los pesos de las palabras dependen de la factura entera, así que se
        # calculan una vez acá y no una vez por cada objeción que se cruza.
        for lineas in servicios.values():
            peso = pesos_propios(lineas)
            indice = indice_palabras(lineas)
            for linea in lineas:
                linea.pesos = peso
                linea.indice = indice
        return servicios
    finally:
        # 10-12-2026: cerrar el libro no suelta el archivo si el lector de filas
        # quedó a medio camino, porque él lo tiene abierto, y el error que va
        # saliendo lo mantiene vivo. En Windows, la carpeta temporal del botón
        # no se pudo borrar, y ese error tapó el aviso de DGH-13: la pantalla
        # dijo «error inesperado». Primero se cierra el lector, después el libro.
        if filas is not None:
            filas.close()
        wb.close()


# ─── El cruce ────────────────────────────────────────────────────────────────

TOLERANCIA_PESOS = 0.5
PUNTAJE_MINIMO = 3.0
# Cruce por palabras propias: hace falta identificación suficiente Y que
# ningún otro servicio de la factura se le acerque (regla 6: en empate no
# se adivina, la celda queda vacía).
PROPIO_FUERTE = 0.55
PROPIO_MINIMO = 0.30
MARGEN_PROPIO_FUERTE = 0.12
# Hasta dónde puede llegar el parecido del nombre cuando el valor de la
# objeción identifica exacto a OTRO servicio de la factura.
TOPE_NOMBRE_SIN_VALOR = 2.0
MARGEN_PROPIO_MINIMO = 0.15
UMBRAL_ALTA = 6.0
UMBRAL_MEDIA = 4.5

AVISO_SIN_FACTURA = "la factura no está en el export del DGH"
AVISO_SIN_CRUCE = "no se identificó el servicio: completar a mano"
AVISO_DEBIL = "cruce débil: verificar antes de subir"
AVISO_NOMBRE = "el nombre del servicio no coincide con el del DGH: confirmar el renglón"
# Cruzó porque la plata cuadra al peso, pero el nombre no lo confirma. Suele
# acertar (el hospital factura el implante con otro nombre), y suele ser de los
# renglones más caros: el auditor tiene que verlo antes de subirlo.
AVISO_SOLO_VALOR = "cruzó por el valor, no por el nombre: confirmar el renglón"


class Cruce:
    """Resultado de buscar el servicio de una objeción en el export del DGH."""

    __slots__ = ("linea", "confianza", "motivos", "puntaje", "aviso", "candidato")

    def __init__(
        self, linea=None, confianza="SIN CRUCE", motivos="", puntaje=0.0, aviso="", candidato=""
    ):
        self.linea = linea
        self.confianza = confianza
        self.motivos = motivos
        self.puntaje = puntaje
        self.aviso = aviso
        # Lo más parecido que se encontró cuando NO alcanzó para escribirlo:
        # no se usa para llenar SLNSERPRO, se le muestra al auditor para que
        # complete a mano sabiendo contra qué.
        self.candidato = candidato


def _mismo_valor(a: float, b: float) -> bool:
    return abs(a - b) < TOLERANCIA_PESOS


def _puntuar(
    linea: LineaDgh,
    cods: set[str],
    formas: list[str],
    unitario: int,
    valor: int,
    cantidad: int,
    ctx: dict,
    propio: float = 0.0,
    calidad_propio: str = "",
):
    """Qué tanto esta línea del DGH se parece a lo que dice la objeción."""
    puntos = 0.0
    motivos: list[str] = []

    if cods and linea.codigos:
        if cods & linea.codigos:
            puntos += 3.0
            motivos.append("código")
        elif any(a.startswith(b) or b.startswith(a) for a in cods for b in linea.codigos):
            puntos += 1.5
            motivos.append("código parcial")

    mejor_desc = 0.0
    for forma in formas:
        for d in linea.descripciones:
            mejor_desc = max(mejor_desc, parecido_desc(forma, d))

    # Dos maneras de reconocer el servicio por su nombre: el parecido del texto
    # completo, y las palabras propias (las que sólo este servicio usa en esta
    # factura). Se toma la que mejor lo identifique, NUNCA las dos sumadas.
    pts_nombre, motivo_nombre = 0.0, ""
    if mejor_desc >= 0.99:
        pts_nombre, motivo_nombre = 3.0, "nombre exacto"
    elif mejor_desc >= 0.55:
        pts_nombre, motivo_nombre = 3.0 * mejor_desc, f"nombre {mejor_desc:.0%}"

    pts_propio, motivo_propio = 0.0, ""
    if calidad_propio == "fuerte":
        pts_propio = 3.0 + 2.0 * propio
        motivo_propio = f"palabras propias {propio:.0%}"
    elif calidad_propio == "unico":
        pts_propio = 3.2
        motivo_propio = f"único con esas palabras propias ({propio:.0%})"

    pts_texto = max(pts_propio, pts_nombre)
    motivo_texto = motivo_propio if pts_propio > pts_nombre else motivo_nombre

    puntos_valor = 0.0
    if unitario and _mismo_valor(linea.unitario, unitario):
        puntos_valor = 2.0
        motivos.append("valor unitario")
    if valor and _mismo_valor(linea.valor, valor):
        puntos_valor = max(puntos_valor, 2.0)
        motivos.append("valor del renglón")
    if unitario and _mismo_valor(linea.valor, unitario):
        puntos_valor = max(puntos_valor, 1.5)
        motivos.append("valor")
    puntos += puntos_valor

    # Un servicio cuyo VALOR coincide exacto, que es el único de la factura con
    # ese valor y que además comparte alguna palabra con lo que nombró la
    # entidad, está identificado: el parecido del nombre no puede quitárselo.
    # (La entidad llamó «RADIOGRAFÍA DE TÓRAX» al cargo de PORTÁTILES, que es lo
    # que de verdad facturó a ese precio.) Si en cambio el que coincide en valor
    # no comparte NI UNA palabra propia con ese nombre, la coincidencia de plata
    # es casualidad y manda el nombre: una jeringa no es un catéter porque valgan
    # lo mismo.
    if not puntos_valor and ctx.get("valor_senala_otro") and pts_texto > TOPE_NOMBRE_SIN_VALOR:
        pts_texto = TOPE_NOMBRE_SIN_VALOR
        motivo_texto = f"{motivo_texto} (pero el valor señala otro servicio)"
    if pts_texto:
        puntos += pts_texto
        motivos.append(motivo_texto)

    if cantidad and linea.cantidad and _mismo_valor(linea.cantidad, cantidad):
        puntos += 0.5
        motivos.append("cantidad")

    # El DGH parte el servicio en un renglón por unidad, así que lo que la
    # entidad objeta suele ser la SUMA de esos renglones. Cuando esa suma cuadra
    # exacto, identifica el servicio incluso entre dos que valen lo mismo por
    # unidad (dos equipos de bomba de nutrición a $61.200: uno de 5 unidades y
    # otro de 7, y la objeción es de $428.400 = 7 × 61.200).
    if (
        valor
        and ctx.get("total_senala_uno")
        and _mismo_valor(ctx.get("total_por_codigo", {}).get(linea.codigo, 0), valor)
        and (propio > 0 or not ctx.get("hay_nombre"))
    ):
        puntos += 1.0
        motivos.append("cuadra con el total facturado del servicio")

    # Un valor que en toda la factura sólo lo tiene UN servicio identifica el
    # renglón aunque la entidad use otro código y otro nombre.
    if puntos_valor:
        if ctx.get("codigos_con_ese_valor") == 1 and (propio > 0 or not ctx.get("hay_nombre")):
            puntos += 1.5
            motivos.append("valor único en la factura")
        elif ctx.get("codigo_preferido") and linea.codigo == ctx["codigo_preferido"]:
            puntos += 1.5
            motivos.append("valor + nombre más parecido")

    # Y al revés: un nombre que en toda la factura lo tiene UN solo servicio
    # también identifica el renglón. Es el caso del Dispensario, que manda el
    # nombre en su propia columna y objeta la DIFERENCIA de tarifa, así que el
    # valor de la objeción nunca coincide con el del renglón.
    if mejor_desc >= 0.99 and ctx.get("codigos_con_ese_nombre") == 1:
        puntos += 1.5
        motivos.append("nombre único en la factura")

    # Código igual y nombre distinto: si el valor coincide es la misma línea y
    # la entidad escribió mal el nombre (busca el código en CUPS y no en el
    # catálogo del hospital); si el valor no coincide, no es el mismo servicio.
    if "código" in motivos and formas and mejor_desc < 0.35 and propio < 0.35:
        if not puntos_valor:
            puntos -= 2.5
        motivos.append("¡el nombre no concuerda!")
    return puntos, motivos


def _calificar_propias(
    lineas: list[LineaDgh], descripcion: str
) -> tuple[dict[int, float], dict[str, str], str]:
    """Mide el cruce por palabras propias y dice de cuáles códigos de la factura
    puede uno fiarse.

    Un código califica sólo si se identifica bien Y ningún otro servicio de la
    factura se le acerca: si dos empatan, ninguno califica y la celda queda
    vacía (regla 6, no se adivina)."""
    ta: set[str] = set()
    for forma in formas_descripcion(descripcion):
        ta |= palabras_desc(forma)
    if not ta or not lineas:
        return {}, {}, ""

    peso = lineas[0].pesos
    indice = lineas[0].indice
    if peso is None:  # listas armadas a mano (pruebas): se calcula al vuelo
        peso = pesos_propios(lineas)
    if indice is None:
        indice = indice_palabras(lineas)

    candidatas: list[LineaDgh] = []
    vistas: set[int] = set()
    for clave in claves_busqueda(ta):
        for linea in indice.get(clave, ()):
            if id(linea) not in vistas:
                vistas.add(id(linea))
                candidatas.append(linea)

    por_linea: dict[int, float] = {}
    por_codigo: dict[str, float] = {}
    for linea in candidatas:
        v = parecido_propio(ta, linea, peso)
        por_linea[id(linea)] = v
        if v > por_codigo.get(linea.codigo, 0.0):
            por_codigo[linea.codigo] = v

    orden = sorted(por_codigo.values(), reverse=True)
    primero = orden[0] if orden else 0.0
    segundo = orden[1] if len(orden) > 1 else 0.0
    margen = primero - segundo
    calidad: dict[str, str] = {}
    for codigo, v in por_codigo.items():
        if v < primero:
            continue
        if v >= PROPIO_FUERTE and margen >= MARGEN_PROPIO_FUERTE:
            calidad[codigo] = "fuerte"
        elif v >= PROPIO_MINIMO and margen >= MARGEN_PROPIO_MINIMO:
            calidad[codigo] = "unico"

    # Pista para el auditor cuando no alcance: cuál se le pareció más y por qué
    # no se escribió. No se escribe en SLNSERPRO; se muestra en el reporte.
    pista = ""
    if not calidad and por_codigo:
        parecidos = sorted(
            (c for c, v in por_codigo.items() if v >= primero - 0.05),
            key=lambda c: -por_codigo[c],
        )
        cual = {linea.codigo: linea for linea in reversed(candidatas)}
        if len(parecidos) > 1 and primero >= 0.35:
            # Varios se le parecen igual: se nombran para que el auditor elija,
            # nunca se escribe ninguno (regla 6).
            pista = "empatan " + " y ".join(
                f"{c} ({cual[c].descripcion[:40]})" for c in parecidos[:3]
            )
        elif len(parecidos) == 1 and (primero >= 0.35 or (primero >= 0.20 and segundo < 0.10)):
            # Uno solo se le parece, pero no lo suficiente para escribirlo.
            c = parecidos[0]
            pista = f"lo más parecido: {c} ({cual[c].descripcion[:60]}, {por_codigo[c]:.0%})"
    return por_linea, calidad, pista


def resolver_servicio(
    lineas: list[LineaDgh],
    *,
    codigo: str = "",
    descripcion: str = "",
    valor: int = 0,
    valor_unitario: int = 0,
    cantidad: int = 0,
) -> Cruce:
    """Busca en las líneas del DGH de ESA factura el servicio del que habla la
    objeción. Si no hay un candidato con puntaje suficiente devuelve un cruce
    vacío: nunca escribe un servicio del que no está seguro."""
    if not lineas:
        return Cruce(aviso=AVISO_SIN_FACTURA)

    cods = variantes_codigo(codigo)
    formas = formas_descripcion(descripcion)

    def coincide_valor(linea: LineaDgh) -> bool:
        return bool(
            (valor_unitario and _mismo_valor(linea.unitario, valor_unitario))
            or (valor and _mismo_valor(linea.valor, valor))
        )

    def nombre_exacto(linea: LineaDgh) -> bool:
        return any(parecido_desc(f, d) >= 0.99 for f in formas for d in linea.descripciones)

    # Palabras propias: cuáles servicios de ESTA factura identifica el nombre
    # que mandó la entidad. Se resuelve por CÓDIGO, no por renglón, porque el
    # DGH repite el mismo servicio en varias líneas.
    propio_por_linea, calidad_por_codigo, pista = _calificar_propias(lineas, descripcion)

    con_ese_valor = [x for x in lineas if coincide_valor(x)]
    total_por_codigo: dict[str, float] = defaultdict(float)
    for x in lineas:
        total_por_codigo[x.codigo] += x.valor
    # El valor identifica de verdad cuando UN solo servicio de la factura vale
    # eso Y además tiene algo que ver con el nombre que mandó la entidad.
    unico_por_valor = len({x.codigo for x in con_ese_valor}) == 1
    # 15-09-2026 — Y EL TOTAL TAMBIÉN TIENE QUE SEÑALAR A UNO SOLO.
    #
    # La señal «cuadra con el total facturado del servicio» nació para el caso
    # de MUTUAL: dos servicios al mismo valor unitario, uno de 5 unidades y
    # otro de 7, y la objeción de $428.400 = 7 × $61.200. Ahí los totales son
    # DISTINTOS y el dato identifica.
    #
    # Cuando los totales son IGUALES no identifica a nadie, pero le sumaba a
    # los dos y empujaba a ambos por encima del mínimo: el cruce terminaba
    # escogiendo el primero de la lista. Eso choca de frente con la regla 6 del
    # área —«si varios empatan y el nombre no desempata, no se adivina: celda
    # vacía»—, y escribir un código adivinado es peor que dejar la celda en
    # blanco, porque se sube al DGH.
    codigos_con_ese_total = len(
        {cod for cod, total in total_por_codigo.items() if valor and _mismo_valor(total, valor)}
    )
    valor_plausible = unico_por_valor and (
        not formas or any(propio_por_linea.get(id(x), 0.0) > 0 for x in con_ese_valor)
    )
    ctx = {
        "codigos_con_ese_valor": len({x.codigo for x in con_ese_valor}),
        "codigos_con_ese_nombre": len({x.codigo for x in lineas if nombre_exacto(x)}),
        "codigo_preferido": "",
        "total_por_codigo": dict(total_por_codigo),
        "hay_nombre": bool(formas),
        "valor_senala_otro": valor_plausible,
        "total_senala_uno": codigos_con_ese_total == 1,
    }
    # Si varias líneas comparten el valor, el nombre desempata.
    if ctx["codigos_con_ese_valor"] > 1 and formas:
        por_codigo: dict[str, float] = {}
        for linea in con_ese_valor:
            for forma in formas:
                for d in linea.descripciones:
                    r = parecido_desc(forma, d)
                    if r > por_codigo.get(linea.codigo, 0.0):
                        por_codigo[linea.codigo] = r
        orden = sorted(por_codigo.items(), key=lambda kv: kv[1], reverse=True)
        if orden and orden[0][1] >= 0.30 and (len(orden) == 1 or orden[0][1] - orden[1][1] >= 0.15):
            ctx["codigo_preferido"] = orden[0][0]

    mejor, mejor_pts, mejor_motivos = None, 0.0, []
    puntos: dict[int, float] = {}
    for linea in lineas:
        propio = propio_por_linea.get(id(linea), 0.0)
        pts, motivos = _puntuar(
            linea,
            cods,
            formas,
            valor_unitario,
            valor,
            cantidad,
            ctx,
            propio,
            calidad_por_codigo.get(linea.codigo, ""),
        )
        # A igualdad de puntaje, preferir una línea todavía no usada: la entidad
        # manda una objeción por unidad y el DGH tiene un renglón por unidad.
        pts_desempate = pts - min(linea.usos, 3) * 0.15
        puntos[id(linea)] = pts
        if pts_desempate > mejor_pts:
            mejor, mejor_pts, mejor_motivos = linea, pts_desempate, motivos

    # Regla 6 (09-12-2026, al hacer P-16): varios servicios DISTINTOS dan el valor y
    # el nombre no desempata, porque se parece igual a los dos (para «SOLUCION
    # SALINA», la bolsa de 100 ml y la de 500 ml al mismo precio). Ganaba el primero
    # de la lista, en MEDIA y sin aviso. No se adivina: queda sin cruce, con la pista
    # de entre cuáles, y el bot lo completa y lo marca en REVISAR (regla 3). El mismo
    # servicio bajo dos códigos (mismo nombre en el DGH) no es un empate: se reparte.
    if (
        mejor is not None
        and mejor_pts >= PUNTAJE_MINIMO
        and ctx["codigos_con_ese_valor"] > 1
        and formas
        and not ctx["codigo_preferido"]
        and any(x is mejor for x in con_ese_valor)
    ):
        rivales = [
            x
            for x in con_ese_valor
            if x.codigo != mejor.codigo
            and x.descripciones != mejor.descripciones
            and abs(puntos.get(id(x), 0.0) - puntos.get(id(mejor), 0.0)) < 1e-9
        ]
        if rivales:
            empatan = [mejor] + rivales
            return Cruce(
                motivos=", ".join(mejor_motivos),
                puntaje=round(mejor_pts, 2),
                aviso=AVISO_SIN_CRUCE,
                candidato="empatan "
                + " y ".join(f"{x.codigo} ({x.descripcion[:40]})" for x in empatan[:3]),
            )

    if mejor is None or mejor_pts < PUNTAJE_MINIMO:
        return Cruce(
            motivos=", ".join(mejor_motivos),
            puntaje=round(mejor_pts, 2),
            aviso=AVISO_SIN_CRUCE,
            candidato=pista,
        )

    mejor.usos += 1
    confianza = (
        "ALTA" if mejor_pts >= UMBRAL_ALTA else "MEDIA" if mejor_pts >= UMBRAL_MEDIA else "BAJA"
    )
    # ¿Se ganó por el nombre o sólo por la plata? Los motivos lo dicen.
    por_nombre = any(
        m.startswith(("nombre", "palabras propias", "único con esas palabras propias"))
        for m in mejor_motivos
    )
    por_valor = any(m.startswith(("valor", "cuadra con el total")) for m in mejor_motivos)

    aviso = ""
    if "¡el nombre no concuerda!" in mejor_motivos:
        confianza = "MEDIA" if confianza == "ALTA" else confianza
        aviso = AVISO_NOMBRE
    elif por_valor and not por_nombre and formas:
        # La entidad mandó un nombre y no fue lo que identificó el renglón: lo
        # identificó el valor. Baja a MEDIA y va a REVISAR, aunque el puntaje
        # alcance para ALTA.
        confianza = "MEDIA" if confianza == "ALTA" else confianza
        aviso = AVISO_SOLO_VALOR
    elif confianza == "BAJA":
        aviso = AVISO_DEBIL
    return Cruce(mejor, confianza, ", ".join(mejor_motivos), round(mejor_pts, 2), aviso)


# ─── Verificación de las reglas fijas del archivo de OBJECIONES ──────────────


def verificar_reglas(
    renglones: list[dict], servicios_dgh: dict[str, list[LineaDgh]] | None, avisar=None
) -> list[str]:
    """Revisa el archivo terminado contra las reglas que fijó el área.

    No cambia nada: sólo mira lo que se va a entregar y devuelve la lista de
    incumplimientos. Existe para que las reglas no dependan de que alguien se
    acuerde de revisarlas a mano:

    1. `CTNCENCOS` vacía en todos los renglones.
    2. Todo `SLNSERPRO` escrito existe en el export del DGH de ESA factura
       (prohibido inventar códigos).
    3. `CROTIPOBJ` igual para toda la factura y acorde a sus grupos de glosa:
       0 = ADMINISTRATIVA (sólo TA/FA/SO/AU/CO…), 1 = MEDICA (sólo CL),
       2 = MIXTA (CL junto con administrativas).
    4. Todo renglón lleva número de factura (`CRNCXC`). El DGH no recibe un
       renglón sin él. Se agregó el 06-10-2026: el renglón «TOTAL» del pie del
       archivo de la entidad entraba como objeción en diez bots, con «TOTAL»
       por factura, y las filas sin factura entraban vacías en FAMISANAR,
       SAVIA y SALUD TOTAL. Ninguna regla lo veía.
    5. Ningún `SLNSERPRO` vacío: el DGH devuelve el archivo con esa celda en
       blanco (DGH-06). Se agregó el 10-11-2026: la pantalla de Objeciones DGH
       decía «✓ Reglas verificadas» con renglones sin servicio. Esto solo
       revisa: no completa nada. Qué bots ya completan la celda está en DGH-06
       de docs/DECISIONES_DEL_AUDITOR.md.

    Cada renglón es un dict con: factura, slnserpro, ctncencos, crotipobj y
    codigo_glosa. Puede traer además `grupos` (los grupos TA/CL/FA… que el
    propio bot usó para decidir el tipo) para las entidades cuyo código de
    glosa no dice el grupo: el ADRES usa códigos de cuatro dígitos (3106,
    3209…) y el grupo sale de su columna de clasificación.
    """
    fallas: list[str] = []

    con_centro = [r for r in renglones if r.get("ctncencos") not in (None, "")]
    if con_centro:
        fallas.append(
            f"CTNCENCOS: {len(con_centro)} renglón(es) traen dato y debe ir vacía "
            f"(primera factura: {con_centro[0].get('factura')})."
        )

    sin_numero = [r for r in renglones if not _RE_DIGITO.search(str(r.get("factura") or ""))]
    if sin_numero:
        vistas = sorted({str(r.get("factura") or "").strip() or "vacía" for r in sin_numero})
        fallas.append(
            f"CRNCXC: {len(sin_numero)} renglón(es) sin número de factura "
            f"({', '.join('«' + v + '»' for v in vistas[:5])}). El DGH no los recibe: "
            "revise el archivo de la entidad (un renglón de TOTAL, o una celda de "
            "FACTURA vacía o combinada con la de arriba)."
        )

    sin_servicio = [r for r in renglones if not str(r.get("slnserpro") or "").strip()]
    if sin_servicio:
        facturas = sorted(
            {str(r.get("factura") or "").strip() or "sin número" for r in sin_servicio}
        )
        muestra = ", ".join(facturas[:5]) + (
            f" y {len(facturas) - 5} más" if len(facturas) > 5 else ""
        )
        fallas.append(
            f"SLNSERPRO: {len(sin_servicio)} renglón(es) sin el código del servicio "
            f"(facturas {muestra}). El DGH devuelve el archivo con esa celda vacía: "
            "complételos con la hoja REVISAR del respaldo antes de subirlo."
        )

    if servicios_dgh is not None:
        inventados = []
        for r in renglones:
            cod = str(r.get("slnserpro") or "").strip()
            if not cod:  # la celda vacía es la regla 5, no un código inventado
                continue
            lineas = servicios_dgh.get(r.get("factura", ""), [])
            if not any(variantes_codigo(cod) & linea.codigos for linea in lineas):
                inventados.append((r.get("factura"), cod))
        if inventados:
            muestra = ", ".join(f"{f}:{c}" for f, c in inventados[:5])
            fallas.append(
                f"SLNSERPRO: {len(inventados)} código(s) no existen en el export del "
                f"DGH de su factura ({muestra})."
            )

    grupos: dict[str, set[str]] = defaultdict(set)
    tipos: dict[str, set] = defaultdict(set)
    for r in renglones:
        factura = r.get("factura", "")
        propios = r.get("grupos")
        if propios:
            grupos[factura].update(str(g)[:2].upper() for g in propios)
        else:
            grupos[factura].add(str(r.get("codigo_glosa") or "")[:2].upper())
        tipos[factura].add(r.get("crotipobj"))
    for factura, gs in grupos.items():
        tiene_cl = "CL" in gs
        tiene_admin = any(g and g != "CL" for g in gs)
        esperado = 2 if (tiene_cl and tiene_admin) else 1 if tiene_cl else 0
        if tipos[factura] != {esperado}:
            fallas.append(
                f"CROTIPOBJ: la factura {factura} tiene grupos {sorted(g for g in gs if g)} "
                f"→ debía ser {esperado} y quedó {sorted(tipos[factura])}."
            )

    if avisar is not None:
        if fallas:
            for f in fallas:
                avisar(f"  ✗ REGLA INCUMPLIDA — {f}")
        else:
            avisar(
                "  ✓ Reglas verificadas: CTNCENCOS vacía, ningún SLNSERPRO inventado ni "
                "vacío, CROTIPOBJ correcto y todo renglón con su número de factura."
            )
    return fallas


def avisos_de_valor(
    renglones: list[dict], servicios_dgh: dict[str, list[LineaDgh]] | None
) -> list[str]:
    """Servicios donde la entidad objeta MÁS de lo que el hospital facturó.

    Se mide sobre el archivo terminado: se suma `CROVALOBJ` de todos los
    renglones que quedaron con el mismo `SLNSERPRO` en la misma factura y se
    compara con lo que el DGH tiene facturado para ese servicio. Si la glosa
    pasa de lo facturado, la entidad objetó dos veces el mismo renglón (le
    pasó a MUTUAL en el lote del 7-sep, con $2.173.710 de más).

    **No cambia el archivo**: el archivo lleva el 100% de los renglones, como
    manda la regla. Sólo le avisa al auditor para que lo reclame.

    Si la glosa repetida va con códigos distintos, el aviso lo dice: DGH suma
    los códigos de un servicio y devuelve el archivo con «El TOTAL de conceptos
    objetados al servicio … es mayor que el valor del servicio» (lote FAMISANAR
    del 20-NOV, 25-11-2026). El 23-11 se había dicho que cada código cabía solo,
    y no es así.
    """
    if not servicios_dgh:
        return []
    glosado: dict[tuple[str, str], int] = defaultdict(int)
    por_glosa: dict[tuple[str, str], dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for r in renglones:
        cod = str(r.get("slnserpro") or "").strip()
        if cod:
            clave = (str(r.get("factura") or ""), cod)
            glosado[clave] += int(r.get("valor") or 0)
            glosa = str(r.get("codigo_glosa") or "").strip().upper()
            if glosa:
                por_glosa[clave][glosa] += int(r.get("valor") or 0)

    avisos: list[str] = []
    for (factura, cod), suma in sorted(glosado.items()):
        variantes = variantes_codigo(cod)
        facturado = sum(
            linea.valor for linea in servicios_dgh.get(factura, []) if variantes & linea.codigos
        )
        if facturado and suma > facturado:
            aviso = (
                f"{factura} · servicio {cod}: la entidad objeta ${suma:,} y el hospital "
                f"facturó ${facturado:,} — ${suma - facturado:,} de más. Revisar si "
                "glosaron dos veces el mismo renglón."
            )
            glosas = por_glosa.get((factura, cod), {})
            if len(glosas) > 1:
                aviso += (
                    f" Van con códigos de glosa distintos ({' y '.join(sorted(glosas))}), y DGH "
                    "suma los códigos de un servicio: lo devuelve con «El TOTAL de conceptos "
                    "objetados al servicio … es mayor que el valor del servicio»."
                )
            avisos.append(aviso)
    return avisos


# ─── Renglones del archivo de la entidad que no son objeciones ──────────────
#
# 06-10-2026. Los revisores encontraron con archivos armados a propósito, y se
# comprobó en diez bots, que el renglón «TOTAL» del pie del Excel de la entidad
# entraba como una objeción más, con «TOTAL» por factura: el total del archivo
# salía más del doble y el DGH lo habría rechazado entero. Y que en CAJACOPI,
# CAPITAL, MUTUAL, NORSALUD, SANITAS y el Dispensario, una fila con código y
# valor pero sin número de factura (por ejemplo, una celda combinada con la
# de arriba) se saltaba sin avisar. No se ha visto en un lote real.
#
# Lo que no es objeción no entra al archivo, pero NUNCA en silencio: cada bot
# lo anota en `omitidos` y la pantalla y la consola lo muestran, con la cifra.

OMITIDO_TOTAL = "total"
OMITIDO_SIN_FACTURA = "sin_factura"

_RE_DIGITO = re.compile(r"\d")
_RE_RENGLON_DE_TOTAL = re.compile(r"^(?:SUB\s*|GRAN\s+)?TOTAL(?:ES)?\b", re.IGNORECASE)
_RE_SUBTOTAL = re.compile(r"^SUB\s*TOTAL", re.IGNORECASE)


def es_renglon_de_total(texto: object) -> bool:
    """La celda de FACTURA dice «TOTAL», «TOTALES», «SUBTOTAL» o «GRAN TOTAL».

    Es el pie del archivo de la entidad, no una objeción. Un número de factura
    real nunca empieza así.
    """
    return bool(_RE_RENGLON_DE_TOTAL.match(str(texto or "").strip()))


def anotar_omitido(
    omitidos: list[dict] | None,
    fila_excel: int | None,
    motivo: str,
    valor: object = 0,
    texto: str = "",
    renglon: int | None = None,
) -> None:
    """Anota un renglón del archivo de la entidad que no entra al de OBJECIONES.

    `fila_excel` es la fila de la hoja. Si el bot no la conoce (el de VCO quita
    las filas vacías al leer), se da `renglon`: su puesto entre los renglones
    con datos del acta. Así el número que ve el auditor siempre se puede buscar.
    """
    if omitidos is not None:
        omitidos.append(
            {
                "fila_excel": fila_excel,
                "renglon": renglon,
                "motivo": motivo,
                "valor": a_entero(valor),
                "texto": texto,
            }
        )


def _donde(omitidos: list[dict]) -> str:
    """«fila 6», «filas 4, 9» o «renglones 4, 9 del acta» (hasta diez)."""
    con_fila = all(o.get("fila_excel") for o in omitidos)
    numeros = [o["fila_excel"] if con_fila else o.get("renglon") for o in omitidos]
    lista = ", ".join(str(x) for x in numeros[:10]) + ("…" if len(numeros) > 10 else "")
    if con_fila:
        return f"{'fila' if len(numeros) == 1 else 'filas'} {lista}"
    return f"{'renglón' if len(numeros) == 1 else 'renglones'} {lista} del acta"


def avisos_de_omitidos(omitidos: list[dict], suma_objeciones: object) -> list[str]:
    """Lo que no entró al archivo, dicho en una línea por clase y con la cifra.

    Si el archivo de la entidad trae su renglón de TOTAL, se compara con la suma
    de las objeciones que sí entraron: así un renglón perdido se nota (a MUTUAL
    el 24-09 le faltaron $357.700 y solo se supo sumando a mano).
    """
    suma = a_entero(suma_objeciones)
    avisos: list[str] = []
    totales = [o for o in omitidos if o["motivo"] == OMITIDO_TOTAL]
    general = [o for o in totales if not _RE_SUBTOTAL.match(o.get("texto") or "")]
    if general:
        t = general[-1]
        diferencia = t["valor"] - suma
        estado = (
            "cuadra."
            if diferencia == 0
            else f"NO CUADRA por {a_texto(abs(diferencia))} "
            f"({'faltan' if diferencia > 0 else 'sobran'} en el archivo para el DGH)."
        )
        avisos.append(
            f"El archivo de la entidad trae un renglón de TOTAL ({_donde([t])}, "
            f"{a_texto(t['valor'])}) que no se tomó como objeción. Las objeciones suman "
            f"{a_texto(suma)}: {estado}"
        )
    otros = [o for o in totales if o not in general[-1:]]
    if otros:
        avisos.append(
            f"{len(otros)} renglón(es) más de TOTAL o SUBTOTAL no se tomaron como "
            f"objeción ({_donde(otros)})."
        )
    sin_factura = [o for o in omitidos if o["motivo"] == OMITIDO_SIN_FACTURA]
    if sin_factura:
        avisos.append(
            f"{len(sin_factura)} renglón(es) con código o valor pero SIN número de "
            f"factura no entraron al archivo ({_donde(sin_factura)}; suman "
            f"{a_texto(sum(o['valor'] for o in sin_factura))}). Revíselos en el archivo "
            "de la entidad: puede ser una celda de FACTURA combinada con la de arriba."
        )
    return avisos


# ─── El total del archivo contra el de la entidad (P-04) ─────────────────────


def aviso_del_total(lo_de_la_entidad: object, al_dgh: object, fuera: object = 0) -> list[str]:
    """Si el archivo para el DGH no suma lo que trae la entidad, se dice (P-04).

    Yesid, 09-12-2026 (G-73): «Sí, cada bot avisa si su total no cuadra (no cambia el
    archivo)». El 24-09 al archivo de MUTUAL le faltaron $357.700 y solo se supo
    sumando a mano: el total de la pantalla era la suma de lo que salió, así que un
    renglón perdido no se notaba.

    `lo_de_la_entidad` es la suma de lo que el bot leyó como objeción, antes de juntar
    dobles glosas o poner topes; `al_dgh`, la del archivo terminado; `fuera`, lo que
    quedó a la vista en «Para revisar» y no va en el archivo (los dobles de FAMISANAR,
    las ratificaciones de MUNDIAL). Solo avisa: no cambia ningún valor (regla 5).
    """
    entidad = a_entero(lo_de_la_entidad)
    va = a_entero(al_dgh)
    afuera = a_entero(fuera)
    diferencia = entidad - va - afuera
    if diferencia == 0:
        return []
    cuenta = f"el archivo para el DGH suma {a_texto(va)}"
    if afuera:
        cuenta += f" y {a_texto(afuera)} quedaron fuera, en «Para revisar»"
    return [
        f"El total NO CUADRA: lo que trae la entidad suma {a_texto(entidad)}, {cuenta}. "
        f"{'Faltan' if diferencia > 0 else 'Sobran'} {a_texto(abs(diferencia))} en el archivo. "
        "Si un aviso de arriba no lo explica (una doble glosa juntada, el tope del copago), "
        "falta o sobra un renglón: revíselo antes de subir."
    ]


# ─── Las hojas y las celdas combinadas del Excel de la entidad (P-19) ─────────

#: Cuántas celdas combinadas se nombran en el aviso.
_COMBINADAS_EN_EL_AVISO = 10


def avisos_del_libro(ruta: Path) -> list[str]:
    """Lo que el Excel de la entidad trae y el bot puede no ver (P-19).

    Yesid, 09-12-2026 (G-73): «Que el bot lea todas las hojas y avise las celdas
    combinadas, solo avisando: no cambia lo que entra sin que usted lo vea». El bot
    toma las glosas de una sola hoja; si la entidad dejó glosas en otra pestaña, se
    perdían sin aviso. Y una factura en una celda combinada hacia abajo solo vale en
    su primera fila: las demás filas del grupo quedan sin factura (06-10-2026).

    Lee todas las hojas solo para contar y avisar. No cambia nada de lo que entra.
    Las celdas combinadas de una sola fila (un título) no se avisan.

    No carga los vínculos a otros libros (`keep_links=False`): la certificación de
    la Policía del 14-12-2026 trae la copia de uno de 87 MB, que no se usa para
    contar ni para avisar, y abrirla tardaba más de 13 segundos.
    """
    try:
        from openpyxl import load_workbook

        wb = load_workbook(str(ruta), data_only=True, keep_links=False)
    except Exception:  # noqa: BLE001 — si no abre, el bot lo dirá al leerlo
        return []
    avisos: list[str] = []
    try:
        con_datos: list[tuple[str, int]] = []
        for ws in wb.worksheets:
            n = sum(
                1
                for fila in ws.iter_rows(values_only=True)
                if any(v is not None and str(v).strip() for v in fila)
            )
            if n:
                con_datos.append((ws.title, n))
        if len(con_datos) > 1:
            hojas = ", ".join(f"«{t}» ({n} renglones)" for t, n in con_datos)
            avisos.append(
                f"El Excel de la entidad trae {len(con_datos)} hojas con datos: {hojas}. "
                "El bot toma las glosas de una sola: revise que las otras no traigan "
                "glosas de este lote."
            )
        for ws in wb.worksheets:
            combinadas = [str(r) for r in ws.merged_cells.ranges if r.max_row > r.min_row]
            if not combinadas:
                continue
            lista = ", ".join(combinadas[:_COMBINADAS_EN_EL_AVISO])
            if len(combinadas) > _COMBINADAS_EN_EL_AVISO:
                lista += f" y {len(combinadas) - _COMBINADAS_EN_EL_AVISO} más"
            avisos.append(
                f"La hoja «{ws.title}» tiene celdas combinadas hacia abajo ({lista}). Si una "
                "es de FACTURA, solo vale en su primera fila: las demás filas del grupo "
                "quedan sin factura y se avisan aparte. Revíselas en el archivo de la entidad."
            )
    finally:
        wb.close()
    return avisos


# ─── Reporte de trabajo del auditor ──────────────────────────────────────────

COLORES_CONFIANZA = {
    "ALTA": "E2EFDA",
    "MEDIA": "FFF2CC",
    "BAJA": "FCE4D6",
    "SIN CRUCE": "F8CBAD",
}


def _columnas_reporte(entidad: str) -> tuple[tuple[str, int], ...]:
    return (
        ("Factura", 18),
        ("Cód. glosa", 11),
        ("Valor objetado", 14),
        (f"Servicio según {entidad}", 42),
        (f"Cód. según {entidad}", 18),
        (f"Vr. unitario {entidad}", 16),
        ("Servicio en el DGH", 42),
        ("Cód. en el DGH (SLNSERPRO)", 20),
        ("Vr. unitario DGH", 15),
        ("Centro de costo", 28),
        ("Confianza", 11),
        ("Por qué cruzó", 34),
        ("Puntaje", 9),
        ("Qué revisar", 46),
        (f"Observación de {entidad}", 70),
    )


def escribir_reporte_cruce(
    trazas: list[dict],
    salida: Path,
    entidad: str = "la entidad",
    fuera: list[dict] | None = None,
) -> None:
    """Excel de trabajo del auditor: CRUCE (todo), REVISAR (lo que hay que
    confirmar a mano) y RESUMEN por factura. No es el archivo que se sube:
    es el respaldo de por qué cada objeción quedó con ese servicio.

    `fuera` son los renglones de la entidad que no van en el archivo (el
    servicio glosado más veces de las que está facturado, DGH-19): salen al
    final de REVISAR, con su aviso, y no cuentan en CRUCE ni en RESUMEN."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    columnas = _columnas_reporte(entidad)
    wb = Workbook()
    fill_hdr = PatternFill("solid", fgColor="1F4E78")
    font_hdr = Font(bold=True, color="FFFFFF")

    def encabezar(ws, cols) -> None:
        for col, (nombre, ancho) in enumerate(cols, start=1):
            c = ws.cell(row=1, column=col, value=nombre)
            c.fill = fill_hdr
            c.font = font_hdr
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            ws.column_dimensions[get_column_letter(col)].width = ancho
        ws.freeze_panes = "A2"

    def fila(t: dict) -> list:
        return [
            t["factura"],
            t["codigo_objecion"],
            t["valor"],
            t["desc_entidad"],
            t["cod_entidad"],
            t["unitario_entidad"] or "",
            t["servicio_dgh"],
            t["cod_dgh"],
            t["unitario_dgh"],
            t["centro_costo"],
            t["confianza"],
            t["motivos"],
            t["puntaje"],
            t["aviso"],
            t["observacion"],
        ]

    ws = wb.active
    ws.title = "CRUCE"
    encabezar(ws, columnas)
    for i, t in enumerate(trazas, start=2):
        for col, valor in enumerate(fila(t), start=1):
            celda = ws.cell(row=i, column=col, value=valor)
            if col == 11:
                celda.fill = PatternFill(
                    "solid", fgColor=COLORES_CONFIANZA.get(t["confianza"], "F8CBAD")
                )

    ws2 = wb.create_sheet("REVISAR")
    encabezar(ws2, columnas)
    pendientes = [t for t in trazas if t["aviso"] or t["confianza"] in ("BAJA", "SIN CRUCE")]
    pendientes += list(fuera or [])
    for i, t in enumerate(pendientes, start=2):
        for col, valor in enumerate(fila(t), start=1):
            ws2.cell(row=i, column=col, value=valor)

    ws3 = wb.create_sheet("RESUMEN")
    encabezar(
        ws3,
        (
            ("Factura", 18),
            ("Objeciones", 11),
            ("Valor objetado", 16),
            ("ALTA", 8),
            ("MEDIA", 8),
            ("BAJA", 8),
            ("Sin cruce", 10),
            ("Estado", 32),
        ),
    )
    por_factura: dict[str, list[dict]] = defaultdict(list)
    for t in trazas:
        por_factura[t["factura"]].append(t)
    linea = 2
    for factura in sorted(por_factura):
        grupo = por_factura[factura]
        cuenta = {k: sum(1 for t in grupo if t["confianza"] == k) for k in COLORES_CONFIANZA}
        # 19-10-2026: lo mismo que va a la hoja REVISAR. Antes contaba sólo BAJA
        # y SIN CRUCE, y decía «Revisar 8» con 12 renglones en REVISAR (o
        # «Listo para subir» con una MEDIA marcada esperando).
        pendiente = sum(1 for t in grupo if t["aviso"] or t["confianza"] in ("BAJA", "SIN CRUCE"))
        estado = "Listo para subir" if not pendiente else f"Revisar {pendiente} objeción(es)"
        valores = [
            factura,
            len(grupo),
            sum(t["valor"] for t in grupo),
            cuenta["ALTA"],
            cuenta["MEDIA"],
            cuenta["BAJA"],
            cuenta["SIN CRUCE"],
            estado,
        ]
        for col, valor in enumerate(valores, start=1):
            ws3.cell(row=linea, column=col, value=valor)
        linea += 1
    totales = [
        "TOTAL",
        len(trazas),
        sum(t["valor"] for t in trazas),
        *[sum(1 for t in trazas if t["confianza"] == k) for k in COLORES_CONFIANZA],
        "",
    ]
    for col, valor in enumerate(totales, start=1):
        ws3.cell(row=linea, column=col, value=valor).font = Font(bold=True)

    salida.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(salida))


def traza(
    *,
    factura: str,
    codigo_objecion: str,
    valor: int,
    cod_entidad: str,
    desc_entidad: str,
    unitario_entidad: int,
    observacion: str,
    cruce: Cruce,
) -> dict:
    """Una fila del reporte de cruce, con lo que se leyó y lo que se encontró."""
    return {
        "factura": factura,
        "codigo_objecion": codigo_objecion,
        "valor": valor,
        "cod_entidad": cod_entidad,
        "desc_entidad": desc_entidad,
        "unitario_entidad": unitario_entidad,
        "cod_dgh": cruce.linea.codigo if cruce.linea else "",
        "servicio_dgh": cruce.linea.descripcion if cruce.linea else "",
        "unitario_dgh": cruce.linea.unitario if cruce.linea else "",
        "centro_costo": cruce.linea.centro_costo if cruce.linea else "",
        "confianza": cruce.confianza,
        "motivos": cruce.motivos,
        "puntaje": cruce.puntaje,
        "aviso": f"{cruce.aviso} — {cruce.candidato}" if cruce.candidato else cruce.aviso,
        "observacion": observacion,
    }
