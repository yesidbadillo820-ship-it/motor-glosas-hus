"""Leer por dentro hojas de cálculo y textos grandes, rápido y sin abrirlos con Excel.
SOLO LEE: un archivo de adentro de un ZIP se lee en memoria, sin sacarlo al disco.

PROYECTO. Auditoría de la demanda de Clínica Guane contra Comparta EPS (sección 5.12 de
`docs/DECISIONES_DEL_AUDITOR.md`). Lo usa `que_trae_el_origen.py` para buscar los números de
las facturas reclamadas dentro de lo que se bajó del NAS de Comparta (16-12-2026): 4.183
Excel (61 GB), 376 TXT (7 GB), 49 correos y 57 Word.

POR QUÉ NO SE ABREN CON openpyxl. Medido el 16-12-2026 con un Excel inventado de 12 MB y
2,4 millones de celdas: openpyxl tardó 31 segundos, y esta lectura, de 1 a 1,5. Con los
4.183 Excel del NAS serían unas 36 horas contra una o dos.
- El XML de cada hoja se lee por bloques, sin cargarlo entero.
- No se mira celda por celda. El buscador de texto lleva los números de las facturas
  armados como un árbol de cifras, y solo se detiene donde está uno de ellos. Lo demás
  (cédulas, valores, fechas) lo pasa de largo sin que Python lo toque.

QUÉ DEVUELVE, de cada archivo:
- de cada hoja: su nombre, cuántos renglones tiene, el renglón de los títulos y los títulos,
  y por columna cuántas celdas traen el número de una factura buscada;
- cada celda con el número de una factura buscada: la hoja, el renglón, la columna, lo que
  dice la celda y lo que dice todo el renglón. De una columna que no es de facturas quedan
  solo `MUESTRA_DE_OTRAS` de muestra; los demás se cuentan en «de_mas».

Un Excel (.xlsx, .xlsm) va por hojas y columnas. Un CSV o un TXT con separador, por
columnas. Un JSON, un XML, un Word (.docx) o un correo (.eml), por renglones, en una sola
columna. Un correo trae además su asunto, quién lo mandó, a quién, la fecha y el nombre de
sus adjuntos.
"""

from __future__ import annotations

import datetime as dt
import email
import email.policy
import html
import io
import re
import unicodedata
import zipfile
from collections import defaultdict

VERSION = "2026-12-16"

DE_LIBRO = frozenset({"xlsx", "xlsm"})
EN_COLUMNAS = frozenset({"csv", "txt"})
DE_TEXTO = frozenset({"json", "xml"})
SE_LEEN = DE_LIBRO | EN_COLUMNAS | DE_TEXTO | {"docx", "eml"}

# Mientras se lee un archivo, cuántos hallazgos se guardan a lo sumo. Al terminar cada hoja,
# de una columna que no es de facturas (una de cédulas, de valores) quedan solo
# `MUESTRA_DE_OTRAS` de muestra, y los demás se cuentan: en una base de afiliados, una cédula
# vieja de 6 cifras puede ser igual al número de una factura, y en miles de archivos eso
# llenaría la memoria.
TOPE_DE_HALLAZGOS = 200_000
MUESTRA_DE_OTRAS = 50
RENGLONES_CON_TEXTO = 20_000  # por hoja: de cuántos renglones con hallazgos se guarda el texto
LARGO_DEL_XML_DEL_RENGLON = 20_000  # bytes del XML de un renglón que se guardan para su texto
LARGO_DE_CELDA = 200
LARGO_DE_RENGLON = 600
RENGLONES_PARA_TITULOS = 10  # en cuántos renglones de arriba se busca el de los títulos
TEXTOS_GUARDADOS = 50_000  # cuántos textos compartidos del libro se guardan para los títulos
BLOQUE = 8 * 1024 * 1024
PARTE_DE_FACTURAS = 0.3  # desde qué parte de una columna con facturas es «de facturas»

DE_FACTURAS, DE_PLATA, OTRA = "de facturas", "de plata", "otra"
_TITULO_DE_PLATA = re.compile(
    r"VALOR|\bVLR|\bVR\b|TOTAL|SALDO|PAGO|PAGAD|ABONO|PESOS|COPAGO|CUOTA|\bIVA\b|RETENC"
    r"|GLOSAD|ACEPTAD|LEVANTAD|RATIFICAD|\$"
)
_TITULO_DE_FACTURA = re.compile(r"FACT|\bFRA\b|\bFV\b|\bFE\b|\bFEV\b|\bCUENTA\b")

_CIFRAS = re.compile(r"\d+")
_CELDA = re.compile(rb"<c\b([^>]*?)(?:/>|>(.*?)</c>)", re.S)
_REFERENCIA = re.compile(rb'\sr="([A-Z]{1,3})(\d+)"')
_VALOR = re.compile(rb"<v>([^<]*)</v>")
_TEXTO = re.compile(rb"<t(?:\s[^>]*)?>([^<]*)</t>")
_FONETICO = re.compile(rb"<rPh\b.*?</rPh>", re.S)
_COMPARTIDO = re.compile(rb"<si(?:\s[^>]*)?(?:/>|>(.*?)</si>)", re.S)
_FILA = re.compile(rb"<row\b[^>]*?(?<!/)>(.*?)</row>", re.S)
_HOJA = re.compile(rb"<sheet\b([^>]*?)/?>")
_RELACION = re.compile(rb"<Relationship\b([^>]*?)/?>")
_FORMULA_CON_TEXTO = re.compile(rb't="str"[^>]*>(?:<f\b[^>]*?(?:/>|>.*?</f>))?<v>([^<]*)</v>', re.S)


# ═══════════════════════════════════════════════════════════════════════
#  El buscador: los números de las facturas como un árbol de cifras
# ═══════════════════════════════════════════════════════════════════════


def arbol_de_cifras(numeros) -> str:
    """Una expresión que encuentra cualquiera de los números, armada como un árbol:
    «139632» y «139700» quedan «13(?:9(?:632|700))». Así el buscador descarta en la primera
    cifra que no sigue, en vez de probar número por número."""
    arbol: dict = {}
    for n in numeros:
        nodo = arbol
        for c in n:
            nodo = nodo.setdefault(c, {})
        nodo[""] = {}

    def armar(nodo: dict) -> str:
        ramas = [c + armar(nodo[c]) for c in sorted(k for k in nodo if k)]
        if not ramas:
            return ""
        cuerpo = ramas[0] if len(ramas) == 1 else "(?:" + "|".join(ramas) + ")"
        return f"(?:{cuerpo})?" if "" in nodo else cuerpo

    return armar(arbol)


class Buscador:
    """Las expresiones para buscar unos números de factura (sin el NIT de la Clínica).

    Medido el 16-12-2026 con un TXT de 99 MB: con «(?<!\\d)» delante, el buscador probaba
    en cada letra del archivo (2,8 s); con el árbol delante y la cifra de antes mirada aquí
    mismo, salta directo a los números (0,2 s)."""

    def __init__(self, buscados, nit: str = ""):
        self.buscados = frozenset(n for n in buscados if n and n.isdigit() and n != nit)
        self.nit = nit
        arbol = arbol_de_cifras(sorted(self.buscados)).encode() if self.buscados else b""
        self.hay = bool(arbol)
        # En un texto: el número, sin una cifra pegada detrás (la de delante se mira en `en`).
        self._en_texto = re.compile(rb"(" + arbol + rb")(?!\d)") if arbol else None
        # En el XML de una hoja: el valor entero de una celda.
        self.en_valor = re.compile(rb"<v>0*(" + arbol + rb")</v>") if arbol else None
        # Un texto escrito en la celda (no compartido) que trae uno de los números.
        self.en_t = (
            re.compile(rb"<t(?:\s[^>]*)?>([^<]*?(?<!\d)0*(?:" + arbol + rb")(?!\d)[^<]*)</t>")
            if arbol
            else None
        )

    def en(self, datos: bytes):
        """(posición, número) de cada número buscado que está entero en `datos`: sin una
        cifra pegada a los lados. Los ceros a la izquierda valen («0139632» es 139632)."""
        if self._en_texto is None:
            return
        for m in self._en_texto.finditer(datos):
            i = m.start()
            while i > 0 and datos[i - 1] == 48:  # «0»
                i -= 1
            if i > 0 and 48 <= datos[i - 1] <= 57:
                continue  # es parte de un número más largo
            yield m.start(), m.group(1).decode()

    def del_texto(self, texto: str) -> set[str]:
        return {str(int(m.group())) for m in _CIFRAS.finditer(texto or "")} & self.buscados


_BUSCADORES: dict[tuple, Buscador] = {}


def buscador_para(buscados, nit: str = "") -> Buscador:
    """El mismo buscador para la misma lista: armarlo cuesta, y se usa en cada archivo."""
    clave = (frozenset(buscados), nit)
    if clave not in _BUSCADORES:
        _BUSCADORES.clear()
        _BUSCADORES[clave] = Buscador(*clave)
    return _BUSCADORES[clave]


# ═══════════════════════════════════════════════════════════════════════
#  Piezas
# ═══════════════════════════════════════════════════════════════════════


def letra_a_indice(letras: str) -> int:
    """«A» → 0, «Z» → 25, «AA» → 26."""
    n = 0
    for c in letras:
        n = n * 26 + (ord(c) - 64)
    return n - 1


def indice_a_letra(i: int) -> str:
    letras = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        letras = chr(65 + r) + letras
    return letras


def _sin_tildes(texto: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn"
    )


def clase_de_columna(titulo: str, llenas: int, con_factura: int) -> str:
    """«de plata» si su título habla de plata; «de facturas» si su título habla de facturas
    o si casi todo lo que trae (desde el 30 %) es el número de una factura buscada; si no,
    «otra». En una columna de plata, un valor de $150.000 no es la factura 150000."""
    t = _sin_tildes(str(titulo or "")).upper()
    if _TITULO_DE_PLATA.search(t):
        return DE_PLATA
    if _TITULO_DE_FACTURA.search(t):
        return DE_FACTURAS
    if con_factura >= 3 and llenas and con_factura / llenas >= PARTE_DE_FACTURAS:
        return DE_FACTURAS
    return OTRA


def _parece_de_titulos(celdas: list[str]) -> bool:
    """Un renglón de títulos: dos celdas o más con algo, y casi todas con letras."""
    llenas = [c for c in celdas if c and c.strip()]
    if len(llenas) < 2:
        return False
    con_letras = [c for c in llenas if re.search(r"[A-Za-zÁÉÍÓÚÑáéíóúñ]", c)]
    return len(con_letras) >= 0.6 * len(llenas)


def _limpio(texto: str, largo: int) -> str:
    return re.sub(r"\s+", " ", texto or "").strip()[:largo]


def _atributo(atributos: bytes, nombre: bytes) -> str | None:
    m = re.search(rb"(?:^|\s)" + re.escape(nombre) + rb'="([^"]*)"', atributos)
    return html.unescape(m.group(1).decode("utf-8", "replace")) if m else None


def _por_bloques(f, separador: bytes, tope_resto: int = 64 * 1024 * 1024):
    """Los bloques de un archivo, cortados después del último `separador`, para que nada
    de lo que se busca quede partido entre dos bloques."""
    resto = b""
    while True:
        bloque = f.read(BLOQUE)
        if not bloque:
            break
        datos = resto + bloque
        corte = datos.rfind(separador)
        if corte < 0 and len(datos) < tope_resto:
            resto = datos
            continue
        corte = len(datos) if corte < 0 else corte + len(separador)
        yield datos[:corte]
        resto = datos[corte:]
    if resto:
        yield resto


class _Hoja:
    """Lo que se va sabiendo de una hoja mientras se lee."""

    def __init__(self, nombre: str):
        self.nombre = nombre
        self.renglones = 0
        self.titulos: list[str] = []
        self.renglon_de_titulos: int | None = None
        self.con_factura: dict[int, int] = defaultdict(int)
        self.distintas: dict[int, set] = defaultdict(set)

    def datos(self) -> int:
        # Cuántas celdas tiene cada columna: los renglones de datos (una columna de una base
        # de datos casi siempre va llena). Sirve para ver qué parte de ella son facturas.
        return max(0, self.renglones - (1 if self.renglon_de_titulos else 0))

    def titulo(self, i: int) -> str:
        return self.titulos[i] if i < len(self.titulos) else ""

    def clase(self, i: int) -> str:
        return clase_de_columna(self.titulo(i), self.datos(), self.con_factura.get(i, 0))

    def como_dict(self) -> dict:
        columnas = {}
        for i, cuantas in sorted(self.con_factura.items()):
            columnas[str(i)] = {
                "titulo": self.titulo(i),
                "letra": indice_a_letra(i),
                "llenas": self.datos(),
                "con_factura": cuantas,
                "distintas": len(self.distintas[i]),
                "clase": self.clase(i),
            }
        return {
            "hoja": self.nombre,
            "renglones": self.renglones,
            "titulos": [t[:60] for t in self.titulos[:60]],
            "renglon_de_titulos": self.renglon_de_titulos,
            "columnas": columnas,
        }


class _Resultado:
    def __init__(self):
        self.hojas: list[_Hoja] = []
        self.hallados: list[list] = []
        self.de_mas = 0
        self.extra: dict = {}

    def hallado(self, numero: str, hoja: _Hoja, renglon: int, col: int, valor: str) -> int | None:
        """Anota un hallazgo; devuelve su posición, o None si ya se pasó del tope."""
        hoja.distintas[col].add(numero)
        if len(self.hallados) >= TOPE_DE_HALLAZGOS:
            self.de_mas += 1
            return None
        self.hallados.append(
            [numero, hoja.nombre, renglon, col, _limpio(valor, LARGO_DE_CELDA), ""]
        )
        return len(self.hallados) - 1

    def recortar(self, hoja: _Hoja, desde: int) -> None:
        """De los hallazgos de esta hoja (desde la posición `desde`), deja todos los de las
        columnas de facturas y `MUESTRA_DE_OTRAS` de cada una de las demás; los otros se
        cuentan en `de_mas`."""
        clases = {i: hoja.clase(i) for i in hoja.con_factura}
        vistos: dict[int, int] = defaultdict(int)
        quedan = []
        for h in self.hallados[desde:]:
            if clases.get(h[3]) != DE_FACTURAS:
                vistos[h[3]] += 1
                if vistos[h[3]] > MUESTRA_DE_OTRAS:
                    self.de_mas += 1
                    continue
            quedan.append(h)
        self.hallados[desde:] = quedan

    def como_dict(self) -> dict:
        return {
            "hojas": [h.como_dict() for h in self.hojas],
            "hallados": self.hallados,
            "de_mas": self.de_mas,
            "error": None,
            **self.extra,
        }


# ═══════════════════════════════════════════════════════════════════════
#  Un libro de Excel (.xlsx, .xlsm)
# ═══════════════════════════════════════════════════════════════════════


def _hojas_del_libro(z: zipfile.ZipFile) -> list[tuple[str, str]]:
    """(nombre, ruta adentro del archivo) de cada hoja de cálculo, en su orden."""
    nombres = set(z.namelist())
    try:
        libro = z.read("xl/workbook.xml")
        relaciones = z.read("xl/_rels/workbook.xml.rels")
    except KeyError:
        libro, relaciones = b"", b""
    destinos = {}
    for m in _RELACION.finditer(relaciones):
        clave, destino = _atributo(m.group(1), b"Id"), _atributo(m.group(1), b"Target")
        tipo = _atributo(m.group(1), b"Type") or ""
        if clave and destino and tipo.endswith("/worksheet"):
            destinos[clave] = destino.lstrip("/") if destino.startswith("/") else "xl/" + destino
    hojas = []
    for m in _HOJA.finditer(libro):
        nombre = _atributo(m.group(1), b"name") or "Hoja"
        clave = _atributo(m.group(1), b"r:id") or ""
        if destinos.get(clave) in nombres:
            hojas.append((nombre, destinos[clave]))
    if hojas:
        return hojas
    sueltas = sorted(
        (n for n in nombres if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)),
        key=lambda n: int(re.findall(r"\d+", n)[-1]),
    )
    return [(f"Hoja{n + 1}", ruta) for n, ruta in enumerate(sueltas)]


def _texto_del_compartido(si: bytes | None) -> str:
    if not si:
        return ""
    crudo = b"".join(_TEXTO.findall(_FONETICO.sub(b"", si)))
    return html.unescape(crudo.decode("utf-8", "replace"))


def _textos_compartidos(
    z: zipfile.ZipFile, b: Buscador
) -> tuple[dict[int, set[str]], dict[int, str]]:
    """(los textos compartidos que traen el número de una factura buscada, por su posición;
    y los primeros `TEXTOS_GUARDADOS` textos, para los títulos)."""
    con_numero: dict[int, set[str]] = defaultdict(set)
    primeros: dict[int, str] = {}
    if "xl/sharedStrings.xml" not in z.namelist():
        return con_numero, primeros
    base = 0  # la posición del primer texto del bloque
    with z.open("xl/sharedStrings.xml") as f:
        for bloque in _por_bloques(f, b"</si>"):
            if b"<rPh" in bloque:  # la lectura fonética no es parte del texto
                bloque = _FONETICO.sub(b"", bloque)
            if base < TEXTOS_GUARDADOS:
                for k, m in enumerate(_COMPARTIDO.finditer(bloque)):
                    if base + k >= TEXTOS_GUARDADOS:
                        break
                    primeros[base + k] = _texto_del_compartido(m.group(1))
            donde, cuantos = 0, -1
            for posicion, numero in b.en(bloque):
                cuantos += bloque.count(b"<si", donde, posicion)
                donde = posicion
                if cuantos >= 0:  # antes del primer <si> va el encabezado del archivo
                    con_numero[base + cuantos].add(numero)
            base += bloque.count(b"<si")
    return con_numero, primeros


def _mas_textos(z: zipfile.ZipFile, posiciones: set[int]) -> dict[int, str]:
    """Los textos compartidos de esas posiciones (una segunda pasada, solo si hace falta)."""
    salida: dict[int, str] = {}
    if not posiciones:
        return salida
    ultima = max(posiciones)
    i = 0
    with z.open("xl/sharedStrings.xml") as f:
        for bloque in _por_bloques(f, b"</si>"):
            for m in _COMPARTIDO.finditer(bloque):
                if i in posiciones:
                    salida[i] = _texto_del_compartido(m.group(1))
                i += 1
                if i > ultima:
                    return salida
    return salida


def _valor_de_la_celda(atributos: bytes, adentro: bytes | None) -> tuple[str, bytes]:
    """(tipo, valor en bruto). Tipo: «s» texto compartido (el valor es su posición),
    «t» texto, «n» número, «» nada."""
    if not adentro:
        return "", b""
    if adentro.startswith(b"<v>") and adentro.endswith(b"</v>"):
        v = adentro[3:-4]
    elif b't="inlineStr"' in atributos:
        return "t", b"".join(_TEXTO.findall(adentro))
    else:
        encontrado = _VALOR.search(adentro)
        if not encontrado:
            return "", b""
        v = encontrado.group(1)
    if b't="s"' in atributos:
        return "s", v
    if b't="' in atributos and b't="n"' not in atributos:
        return "t", v  # «str» (fórmula con texto), «e» (error), «b» (sí/no), «d» (fecha)
    return "n", v


def _numero_de_excel(crudo: bytes) -> str | None:
    """El entero de un número de Excel («139632», «139632.0», «1.39632E5»), o None si
    tiene decimales."""
    if crudo.isdigit():
        return str(int(crudo))
    try:
        x = float(crudo)
    except ValueError:
        return None
    return str(int(abs(x))) if x.is_integer() and abs(x) < 1e15 else None


def _a_texto(tipo: str, v: bytes, primeros: dict[int, str]) -> str:
    if tipo == "s":
        return primeros.get(int(v), "(texto)") if v.isdigit() else ""
    if tipo == "t":
        return html.unescape(v.decode("utf-8", "replace"))
    if tipo == "n":
        x = _numero_de_excel(v)
        return x if x is not None else v.decode("ascii", "replace")
    return ""


def _para_ver(valor: str, titulo: str) -> str:
    """Una fecha de Excel (un número como 44463) se muestra como fecha si la columna habla
    de fechas: 2021-09-24."""
    if valor.isdigit() and "FECHA" in _sin_tildes(titulo or "").upper():
        n = int(valor)
        if 20_000 <= n <= 80_000:
            return (dt.date(1899, 12, 30) + dt.timedelta(days=n)).isoformat()
    return valor


def _celdas_del_renglon(xml: bytes) -> list[tuple[int, str, bytes]]:
    """(columna, tipo, valor) de cada celda de un renglón."""
    salida = []
    for m in _CELDA.finditer(xml):
        ref = _REFERENCIA.search(m.group(1))
        if ref:
            col = letra_a_indice(ref.group(1).decode())
            salida.append((col, *_valor_de_la_celda(m.group(1), m.group(2))))
    return salida


def _celda_de(bloque: bytes, posicion: int) -> tuple[int, int, bytes] | None:
    """(columna, renglón, atributos) de la celda donde está `posicion`, o None si ahí no
    hay una celda abierta."""
    ini = bloque.rfind(b"<c ", 0, posicion)
    if ini < 0 or bloque.find(b"</c>", ini, posicion) >= 0:
        return None
    cierre = bloque.find(b">", ini)  # lo de una fórmula de texto cae dentro de la etiqueta
    if cierre < 0:
        return None
    atributos = bloque[ini + 2 : cierre]
    ref = _REFERENCIA.search(atributos)
    if not ref:
        return None
    return letra_a_indice(ref.group(1).decode()), int(ref.group(2)), atributos


def _titulos_de_la_hoja(hoja: _Hoja, bloque: bytes, primeros: dict[int, str], mirados: int) -> int:
    """Busca el renglón de los títulos en los primeros renglones del bloque. Devuelve
    cuántos renglones lleva mirados."""
    for fila in _FILA.finditer(bloque):
        if mirados >= RENGLONES_PARA_TITULOS:
            break
        celdas = _celdas_del_renglon(fila.group(1))
        if not celdas:
            continue
        mirados += 1
        textos = [""] * (max(c for c, _t, _v in celdas) + 1)
        for c, tipo, v in celdas:
            textos[c] = _a_texto(tipo, v, primeros)
        if _parece_de_titulos(textos):
            hoja.titulos = [_limpio(t, 60) for t in textos]
            m = _REFERENCIA.search(fila.group(1))
            hoja.renglon_de_titulos = int(m.group(2)) if m else None
            break
    return mirados


def _candidatos(bloque: bytes, b: Buscador, compartidos: re.Pattern | None) -> list[tuple]:
    """(posición, números o None, valor) de lo que puede ser una factura en el bloque, en
    orden. Con None, el valor es lo de un <v> y falta ver si es número o texto compartido."""
    salida = []
    if b.en_valor is not None:
        for m in b.en_valor.finditer(bloque):
            salida.append((m.start(), None, m.group(1).decode()))
    if compartidos is not None:
        for m in compartidos.finditer(bloque):
            salida.append((m.start(), None, m.group(1).decode()))
    if b"<is>" in bloque and b.en_t is not None:
        for m in b.en_t.finditer(bloque):
            texto = html.unescape(m.group(1).decode("utf-8", "replace"))
            numeros = b.del_texto(texto)
            if numeros:
                salida.append((m.start(), numeros, texto))
    if b't="str"' in bloque:
        for m in _FORMULA_CON_TEXTO.finditer(bloque):
            texto = html.unescape(m.group(1).decode("utf-8", "replace"))
            numeros = b.del_texto(texto)
            if numeros:
                salida.append((m.start(), numeros, texto))
    salida.sort(key=lambda x: x[0])
    return salida


def leer_libro(fuente, b: Buscador) -> dict:
    """Un libro de Excel: `fuente` es una ruta o un archivo abierto (de adentro de un ZIP)."""
    r = _Resultado()
    with zipfile.ZipFile(fuente) as z:
        con_numero, primeros = _textos_compartidos(z, b)
        # Los valores de las celdas que apuntan a un texto compartido con una factura.
        compartidos = None
        if con_numero:
            arbol = arbol_de_cifras(sorted(str(i) for i in con_numero)).encode()
            compartidos = re.compile(rb"<v>(" + arbol + rb")</v>")
        for nombre, ruta in _hojas_del_libro(z):
            hoja = _Hoja(nombre)
            r.hojas.append(hoja)
            pendientes: dict[int, bytes] = {}  # renglón → su XML, para su texto completo
            desde = len(r.hallados)
            mirados = 0
            vistos: set[tuple] = set()
            with z.open(ruta) as f:
                for bloque in _por_bloques(f, b"</row>"):
                    hoja.renglones += bloque.count(b"<row ") + bloque.count(b"<row>")
                    if mirados < RENGLONES_PARA_TITULOS and hoja.renglon_de_titulos is None:
                        mirados = _titulos_de_la_hoja(hoja, bloque, primeros, mirados)
                    for posicion, numeros, valor in _candidatos(bloque, b, compartidos):
                        celda = _celda_de(bloque, posicion)
                        if celda is None:
                            continue
                        col, renglon, atributos = celda
                        if renglon == hoja.renglon_de_titulos or (renglon, col) in vistos:
                            continue
                        if numeros is None:  # un <v>: número, o texto compartido
                            if b't="s"' in atributos:
                                numeros = con_numero.get(int(valor)) or set()
                                valor = primeros.get(int(valor), "(texto)")
                            elif b't="' in atributos and b't="n"' not in atributos:
                                continue  # un texto de fórmula: va por su propio camino
                            else:
                                numeros = {valor} if valor in b.buscados else set()
                        if not numeros:
                            continue
                        vistos.add((renglon, col))
                        hoja.con_factura[col] += 1
                        guardados = [
                            r.hallado(n, hoja, renglon, col, valor) for n in sorted(numeros)
                        ]
                        if renglon not in pendientes and any(k is not None for k in guardados):
                            # Pasado el tope, solo los de una columna que se llama de facturas.
                            if len(pendientes) < RENGLONES_CON_TEXTO or (
                                len(pendientes) < 2 * RENGLONES_CON_TEXTO
                                and hoja.clase(col) == DE_FACTURAS
                            ):
                                ini = bloque.rfind(b"<row", 0, posicion)
                                fin = bloque.find(b"</row>", posicion)
                                if ini >= 0 and fin >= 0:
                                    largo = min(fin, ini + LARGO_DEL_XML_DEL_RENGLON)
                                    pendientes[renglon] = bloque[ini:largo]
            r.recortar(hoja, desde)
            de_cada_renglon: dict[int, list[int]] = defaultdict(list)
            for k in range(desde, len(r.hallados)):
                de_cada_renglon[r.hallados[k][2]].append(k)
            pendientes = {n: x for n, x in pendientes.items() if n in de_cada_renglon}
            _textos_de_los_renglones(z, hoja, pendientes, de_cada_renglon, primeros, r)
    return r.como_dict()


def _textos_de_los_renglones(
    z: zipfile.ZipFile,
    hoja: _Hoja,
    pendientes: dict[int, bytes],
    de_cada_renglon: dict[int, list[int]],
    primeros: dict[int, str],
    r: _Resultado,
) -> None:
    """Lo que dice cada renglón con hallazgos, celda por celda: «título: valor | …»."""
    if not pendientes:
        return
    por_renglon = {n: _celdas_del_renglon(xml) for n, xml in pendientes.items()}
    faltan = {
        int(v)
        for celdas in por_renglon.values()
        for _c, tipo, v in celdas
        if tipo == "s" and v.isdigit() and int(v) not in primeros
    }
    mas = _mas_textos(z, faltan)
    for n, celdas in por_renglon.items():
        partes = []
        for c, tipo, v in sorted(celdas):
            if tipo == "s" and v.isdigit() and int(v) in mas:
                texto = mas[int(v)]
            else:
                texto = _a_texto(tipo, v, primeros)
            texto = _limpio(texto, 120)
            if not texto:
                continue
            titulo = hoja.titulos[c] if c < len(hoja.titulos) else ""
            partes.append(f"{titulo}: {_para_ver(texto, titulo)}" if titulo else texto)
        renglon = " | ".join(partes)[:LARGO_DE_RENGLON]
        for k in de_cada_renglon.get(n, []):
            r.hallados[k][5] = renglon


# ═══════════════════════════════════════════════════════════════════════
#  Un texto: CSV, TXT, JSON, XML (por bloques), Word y correo
# ═══════════════════════════════════════════════════════════════════════


def _decodificar(datos: bytes) -> str:
    try:
        return datos.decode("utf-8-sig")
    except UnicodeDecodeError:
        return datos.decode("cp1252", "replace")


def _separador(muestra: str) -> str | None:
    """El separador de un CSV o TXT por sus primeros renglones; None si no tiene."""
    lineas = [x for x in muestra.splitlines()[:20] if x.strip()]
    if not lineas:
        return None
    cuentas = {s: sum(x.count(s) for x in lineas) for s in (";", ",", "\t", "|")}
    mejor = max(cuentas, key=cuentas.get)
    return mejor if cuentas[mejor] >= len(lineas) else None


def leer_texto(f, extension: str, b: Buscador) -> dict:
    """Un texto, por bloques: un CSV o TXT con separador va por columnas; lo demás, por
    renglones, en una sola columna."""
    r = _Resultado()
    hoja = _Hoja("(texto)")
    r.hojas.append(hoja)
    separador: str | None = None
    renglon_base = 1  # el número del primer renglón del bloque
    primero = True
    for bloque in _por_bloques(f, b"\n"):
        if primero:
            primero = False
            muestra = _decodificar(bloque[:65536])
            if extension in EN_COLUMNAS:
                separador = _separador(muestra)
            if separador:
                for n, linea in enumerate(muestra.splitlines()[:RENGLONES_PARA_TITULOS], 1):
                    celdas = linea.split(separador)
                    if _parece_de_titulos(celdas):
                        hoja.titulos = [_limpio(c.strip().strip('"'), 60) for c in celdas]
                        hoja.renglon_de_titulos = n
                        break
        hoja.renglones += bloque.count(b"\n") + (0 if bloque.endswith(b"\n") else 1)
        donde, renglon = 0, renglon_base
        ultima: tuple[int, int] | None = None  # (renglón, columna) del último hallazgo
        for posicion, numero in b.en(bloque):
            ini = bloque.rfind(b"\n", 0, posicion) + 1
            renglon += bloque.count(b"\n", donde, ini)
            donde = ini
            if renglon == hoja.renglon_de_titulos:
                continue
            fin = bloque.find(b"\n", posicion)
            linea = _decodificar(bloque[ini : len(bloque) if fin < 0 else fin]).rstrip("\r")
            campos: list[str] = []
            col, valor = 0, linea
            if separador:
                campos = linea.split(separador)
                # La columna: cuántos separadores hay antes del número en su renglón.
                col = bloque.count(separador.encode(), ini, posicion)
                valor = campos[col] if col < len(campos) else linea
            if (renglon, col) != ultima:
                hoja.con_factura[col] += 1
                ultima = (renglon, col)
            k = r.hallado(numero, hoja, renglon, col, valor.strip().strip('"'))
            if k is None:
                continue
            if separador and hoja.titulos:
                partes = []
                for i, c in enumerate(campos):
                    if not c.strip().strip('"'):
                        continue
                    titulo = hoja.titulos[i] if i < len(hoja.titulos) else ""
                    partes.append(f"{titulo}: {c.strip()}" if titulo else c.strip())
                r.hallados[k][5] = _limpio(" | ".join(partes), LARGO_DE_RENGLON)
            else:
                r.hallados[k][5] = _limpio(linea, LARGO_DE_RENGLON)
        renglon_base += bloque.count(b"\n")
    r.recortar(hoja, 0)
    return r.como_dict()


def _texto_del_docx(datos: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(datos)) as z:
        xml = z.read("word/document.xml").decode("utf-8", "replace")
    xml = re.sub(r"</w:p>", "\n", xml)
    xml = re.sub(r"<w:tab/>", "\t", xml)
    return html.unescape(re.sub(r"<[^>]+>", "", xml))


def _texto_del_correo(datos: bytes) -> tuple[str, dict]:
    """El texto de un correo (.eml) y sus datos: asunto, de, para, fecha y adjuntos."""
    m = email.message_from_bytes(datos, policy=email.policy.default)
    correo = {
        "asunto": str(m.get("subject", "") or ""),
        "de": str(m.get("from", "") or ""),
        "para": str(m.get("to", "") or ""),
        "fecha": str(m.get("date", "") or ""),
        "adjuntos": [],
    }
    lineas = [
        f"ASUNTO: {correo['asunto']}",
        f"DE: {correo['de']}",
        f"PARA: {correo['para']}",
        f"FECHA: {correo['fecha']}",
    ]
    for parte in m.walk():
        if parte.is_multipart():
            continue
        nombre = parte.get_filename()
        if nombre:
            carga = parte.get_payload(decode=True) or b""
            correo["adjuntos"].append(f"{nombre} ({len(carga)} bytes)")
            lineas.append(f"ADJUNTO: {nombre}")
            continue
        tipo = parte.get_content_type()
        if tipo not in ("text/plain", "text/html"):
            continue
        try:
            texto = parte.get_content()
        except Exception:  # noqa: BLE001 — un correo con la codificación mal puesta
            texto = (parte.get_payload(decode=True) or b"").decode("latin-1", "replace")
        if tipo == "text/html":
            texto = re.sub(r"(?is)<(script|style).*?</\1>", "", texto)
            texto = html.unescape(re.sub(r"<[^>]+>", " ", texto))
        lineas += texto.splitlines()
    return "\n".join(lineas), correo


def leer(fuente, extension: str, buscados, nit: str = "") -> dict:
    """Lo que trae un archivo. `fuente` es una ruta o un archivo abierto para leer bytes."""
    extension = (extension or "").lower()
    b = buscador_para(buscados, nit)
    if extension in DE_LIBRO:
        return leer_libro(fuente, b)
    if extension in EN_COLUMNAS | DE_TEXTO:
        if isinstance(fuente, str):
            with open(fuente, "rb") as f:  # solo lectura
                return leer_texto(f, extension, b)
        return leer_texto(fuente, extension, b)
    if isinstance(fuente, str):
        with open(fuente, "rb") as f:  # solo lectura
            datos = f.read()
    else:
        datos = fuente.read()
    if extension == "docx":
        texto, extra = _texto_del_docx(datos), {}
    elif extension == "eml":
        texto, correo = _texto_del_correo(datos)
        extra = {"correo": correo}
    else:
        raise ValueError(f"no se sabe leer .{extension}")
    salida = leer_texto(io.BytesIO(texto.encode("utf-8")), "texto", b)
    salida.update(extra)
    return salida
