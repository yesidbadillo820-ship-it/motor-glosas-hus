r"""cruzar_autorizaciones_eps.py — Cruza, servicio por servicio, las autorizaciones
del PDE (el soporte de autorización de NUEVA EPS) con las del RIPS (JSON) de cada
factura, y deja un Excel con los hallazgos.

Lo pidió Yesid el 24-11-2026, con 38 facturas de NUEVA EPS: «si esta el numero de
autorización como en la imagen, compararlo con lo que se tiene en el rips y que la
autorizacion concuerde con la del servicio, porque por ejemplo hay vecess que dan
5 dias de estancia pero dan 3 dias con un coodigo de autorizacion y dan 2 con otro
numero pero en los rips solo colocan el de un solo codigo».

Qué hace, por cada factura:
1. Busca su paquete de radicación en \\Prime\radicacion_2026: en todas las
   carpetas, del mes más nuevo al más viejo y después las demás. Usa el mismo
   buscador de AUDITAR_DEV_EPS (`auditar_devoluciones_eps.py`).
2. Lee el RIPS (JSON): cada servicio con su código, su cantidad y su autorización.
3. Lee el PDE hoja por hoja. Casi todos están escaneados, así que va con OCR
   (200 dpi, leyendo la hoja como una columna: así la tabla de un solo renglón
   no se parte). De cada hoja saca el número de autorización y la tabla
   CODIGO / CANT / DESCRIPCION. Como el OCR se equivoca, la búsqueda tiene tres
   ayudas:
   - busca en la hoja cada número del RIPS, aunque el OCR lo haya leído con
     letras (B por 8, S por 5, O por 0) o le haya pegado basura al final. En la
     imagen del 24-11, el resaltador sobre el número salía como «12» detrás de
     él, y el número quedaba corrido. Nunca cambia una cifra por otra: así no
     confunde dos autorizaciones seguidas (322478283 y 322478284);
   - los PDE donde faltó algo se releen solos de otras dos formas (300 dpi en
     bloque, que sacó el número de la imagen real, y 200 dpi automática, la del
     bot de devoluciones), y de cada hoja se usa lo mejor de las tres: el
     número de la que lo halló y la tabla de la que la leyó (ver LECTURAS);
   - una autorización del PDE que difiere en una o dos cifras de la del RIPS no
     va en rojo: va en amarillo, «parecida», para mirarla a ojo. En la corrida
     del 06-10-2026 la mitad de las diferencias eran de ese tipo, casi todas
     del OCR.
4. Cruza y anota lo que no cuadra:
   - el servicio del RIPS sin autorización;
   - la autorización del RIPS que no está en el PDE;
   - la autorización del RIPS que en el PDE es de otro código;
   - más cantidad en el RIPS que la autorizada con ese número;
   - la autorización del PDE que el RIPS no usa. Es el caso de los 5 días de
     estancia: 3 con una autorización y 2 con otra, y el RIPS solo trae una.
   Los números se comparan por sus últimos 9 dígitos, como en AUDITAR_DEV_EPS:
   «(POS - 13484) P016-322478283» y «322478283» son la misma autorización.

USO (PC de cartera, sesión normal, sin administrador):
    cd C:\motor-glosas\repo
    py tools\cruzar_autorizaciones_eps.py --limite 3 --facturas HUS561042 HUS562297 HUS562784
    py tools\cruzar_autorizaciones_eps.py --lista "D:\...\facturas.txt"

El Excel queda en D:\USUARIO CARTERA\Documents\NUEVA EPS AUTORIZACIONES <DD-MM-AAAA>\
(en Documentos si el PC no tiene esa carpeta). Al lado deja lo leído del OCR: si se
corta o se vuelve a correr, no repite la lectura. La carpeta de radicación solo
se lee, nunca se escribe. Con --sin-relectura no hace las relecturas (más rápido,
menos completo).
"""

from __future__ import annotations

import argparse
import re
import sys
import time
from collections import defaultdict
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import auditar_devoluciones_eps as ade  # noqa: E402
from _dinero import a_numero  # noqa: E402  (la regla de los números vive en un solo sitio)

BASE_POR_DEFECTO = r"\\Prime\radicacion_2026"
SEP_HOJA = "\f"  # entre una hoja del PDE y la siguiente
SEP_ARCHIVO = "\x1e"  # entre un PDF y el siguiente; cada uno empieza con su nombre
NOMBRE_CACHE = "cruce_autorizaciones_cache_lectura.json"

# Hallazgos. Los «graves» van en rojo; los demás, en amarillo, para mirar a ojo.
SIN_AUT_RIPS = "SIN AUTORIZACIÓN EN EL RIPS"
NO_ESTA_EN_PDE = "LA AUTORIZACIÓN DEL RIPS NO ESTÁ EN EL PDE"
PARECIDA = "AUTORIZACIÓN PARECIDA EN EL PDE"
OTRO_SERVICIO = "LA AUTORIZACIÓN ES DE OTRO SERVICIO"
CANTIDAD_MAYOR = "CANTIDAD MAYOR A LA AUTORIZADA"
PDE_SIN_USAR = "AUTORIZACIÓN DEL PDE QUE NO ESTÁ EN EL RIPS"
OTRO_PACIENTE = "EL PDE ES DE OTRO PACIENTE"
NO_SE_LEYO_TABLA = "NO SE LEYÓ QUÉ AUTORIZA"
NO_VERIFICABLE = "NO SE PUDO VERIFICAR"
OK = "OK"

# --------------------------------------------------------------------------
#  Las facturas
# --------------------------------------------------------------------------


def facturas_de(textos) -> list[str]:
    """Las facturas como «HUS561042», sin repetir y en el orden dado. Acepta
    «HUS561042», «hus0000561042» y «561042», separadas por espacios, comas,
    punto y coma o renglones."""
    out: list[str] = []
    for texto in textos:
        for token in re.split(r"[\s,;]+", str(texto or "")):
            m = re.fullmatch(r"(?:HUS)?0*(\d{4,10})", token.strip().upper())
            if m and f"HUS{m.group(1)}" not in out:
                out.append(f"HUS{m.group(1)}")
    return out


def carpeta_salida_por_defecto(hoy: date | None = None) -> Path:
    """D:\\USUARIO CARTERA\\Documents\\NUEVA EPS AUTORIZACIONES <DD-MM-AAAA>, o la
    misma carpeta en Documentos si el PC no tiene esa (como el bot de FACTRAMED)."""
    nombre = f"NUEVA EPS AUTORIZACIONES {(hoy or date.today()):%d-%m-%Y}"
    documentos = Path(r"D:\USUARIO CARTERA\Documents")
    if ade._es_dir(documentos):
        return documentos / nombre
    return Path.home() / "Documents" / nombre


# --------------------------------------------------------------------------
#  El PDE, hoja por hoja
# --------------------------------------------------------------------------


# Las lecturas de cada PDE: (nombre, dpi, modo de Tesseract). La primera va
# siempre; las otras dos, solo en los PDE donde faltó algo. Medido el 24-11-2026
# con una hoja escaneada de prueba y con la imagen que mandó Yesid:
# - NORMAL (200 dpi, una columna): la única que leyó la tabla de un solo renglón;
#   la automática la partía por columnas y perdía la cantidad;
# - FINA (300 dpi, en bloque): la única que sacó el número de la imagen real;
#   a 300 dpi ningún modo leyó bien las tablas;
# - AUTO (200 dpi, automática): la del bot de devoluciones, que el 06-10-2026
#   leyó bien el número en el 89 % de 1.569 PDE. Con ella, nunca queda peor.
LECTURAS = {
    "NORMAL": (200, "--psm 4"),
    "FINA": (300, "--psm 6"),
    "AUTO": (200, "--psm 3"),
}
RELECTURAS = ("FINA", "AUTO")
MAX_HOJAS_OCR = 100  # por PDF: una estancia larga trae muchas autorizaciones


def _texto_hojas(pdfs: list[Path], fallas: list[str] | None = None, lectura: str = "NORMAL") -> str:
    """El texto de los PDE: cada PDF empieza con su nombre y sus hojas van
    separadas, para saber de qué hoja salió cada autorización."""
    dpi, modo = LECTURAS[lectura]
    partes = []
    for p in pdfs:
        texto = ade._texto_pdf(
            p,
            max_ocr_pag=MAX_HOJAS_OCR,
            fallas=fallas,
            dpi=dpi,
            separador=SEP_HOJA,
            config=modo,
        )
        partes.append(f"{p.name}\n{texto}")
    return SEP_ARCHIVO.join(partes)


def _leer_hojas_trabajo(trabajo: tuple) -> tuple[str, str, list[str]]:
    """(llave, clase, rutas) -> (llave, texto, lo que falló). Va en un proceso aparte."""
    llave, clase, rutas = trabajo
    pdfs = [Path(r) for r in rutas]
    fallas: list[str] = []
    try:
        texto = _texto_hojas(pdfs, fallas, lectura=_lectura_de(clase))
    except Exception as exc:
        return llave, "", [f"{type(exc).__name__} al leer {', '.join(p.name for p in pdfs)}"]
    return llave, texto, fallas


def hojas_de(texto: str) -> list[tuple[str, int, str]]:
    """(archivo, número de hoja, texto) de cada hoja del texto guardado."""
    out = []
    for parte in str(texto or "").split(SEP_ARCHIVO):
        if not parte.strip():
            continue
        nombre, _, resto = parte.partition("\n")
        for n, hoja in enumerate(resto.split(SEP_HOJA), 1):
            out.append((nombre.strip(), n, hoja))
    return out


# Un renglón de la tabla CODIGO / CANT / DESCRIPCION: «881332 | 1 | ECOGRAFIA DE
# VIAS URINARIAS (RIÑONES…)». El código puede ser CUPS (881332), CUM con su
# consecutivo (19942234-01) o llevar letras delante (S12101). El OCR mete «|», «[»,
# «]», «_» o «!» entre las columnas (las rayas de la tabla), lee el «1» de la
# cantidad como «l» o «I», la S del código como «$» (así salió S12101 en la hoja
# escaneada de prueba) y alguna cifra del código como O o l.
_SEP = r"[^0-9A-Za-zÁÉÍÓÚÑáéíóúñ\n]"  # lo que no es letra ni cifra
_SEP_INICIO = r"[^0-9A-Za-zÁÉÍÓÚÑáéíóúñ$\n]"  # lo mismo, menos el «$» (una S)
_RE_FILA = re.compile(
    rf"^{_SEP_INICIO}{{0,4}}"
    r"(?P<cod>[A-Z$]{0,3}\d[\dOIl]{2,9}(?:-\d{1,3})?[A-Z]?)"
    rf"{_SEP}{{1,6}}"
    rf"(?P<cant>\d{{1,4}}(?:[.,]\d{{1,2}})?|[lI](?={_SEP}))"
    rf"{_SEP}{{1,6}}"
    r"(?P<desc>[A-ZÁÉÍÓÚÑ(][^\n]{2,})$",
    re.I | re.M,
)
_CIFRAS_DEL_OCR = str.maketrans({"O": "0", "o": "0", "I": "1", "i": "1", "l": "1", "L": "1"})
# La cabecera de esa tabla. Si la hoja la trae, solo se leen los renglones de
# abajo: así no se confunde con un teléfono o una dirección de más arriba.
# Basta con dos de sus tres palabras, y el OCR puede leer «GODIGO» (así salió la
# imagen del 24-11) o perder la tercera.
_COD = r"[CG][O0Q]D[I1l][GC][O0Q]"
_RE_CABECERA = re.compile(
    rf"^.*(?:{_COD}.*CANT|CANT.*DESCRIP|{_COD}.*DESCRIP).*$",
    re.I | re.M,
)
# «Autorizada el 25/08/2026», aunque el OCR lea «Autonzada’él-25/08/2026».
_RE_FECHA_AUT = re.compile(r"Aut[o0](?:ri|rl|r1|n)\w*[^\d\n]{0,8}(\d{1,2}/\d{1,2}/\d{4})", re.I)
_RE_UBICACION = re.compile(r"Ubicaci\S*n\s+del\s+paciente\W{0,3}([A-ZÁÉÍÓÚÑ ]{4,40})", re.I)


def _cantidad(texto: str) -> float:
    """La cantidad de la columna CANT. El OCR lee el «1» como «l» o «I». El resto
    se lee con el lector común (`_dinero.a_numero`): «3» es 3 y «1,5» es 1,5. El
    renglón solo acepta hasta cuatro cifras con uno o dos decimales, así que la
    regla de los miles nunca se confunde aquí."""
    if texto.upper() in ("L", "I"):
        return 1.0
    return a_numero(texto)


def _codigo(crudo: str) -> str:
    """El código como lo escribió el PDE: «$12101» es S12101 y «88l332» es 881332."""
    letras = re.match(r"[A-Za-z$]*", crudo).group(0)
    resto = crudo[len(letras) :].translate(_CIFRAS_DEL_OCR)
    return (letras.replace("$", "S") + resto).upper()


def filas_de_tabla(hoja: str) -> list[tuple[int, dict]]:
    """(dónde, {cod, cant, desc}) de cada renglón de la tabla de la hoja."""
    cabecera = _RE_CABECERA.search(hoja)  # la primera: una hoja puede traer dos tablas
    desde = cabecera.end() if cabecera else 0
    out = []
    for m in _RE_FILA.finditer(hoja, desde):
        out.append(
            (
                m.start(),
                {
                    "cod": _codigo(m.group("cod")),
                    "cant": _cantidad(m.group("cant")),
                    "desc": re.sub(r"\s+", " ", m.group("desc")).strip(" |"),
                },
            )
        )
    return out


# --- La búsqueda del número del RIPS en la hoja ---------------------------
# Lo que el OCR en inglés suele leer en lugar de cada cifra. Solo letras y signos:
# una cifra por otra (3 por 8) no se acepta, para no tomar una autorización
# seguida (322478284, la de los otros 2 días) por la del RIPS (322478283).
_PARECIDOS = {
    "0": "0OoQDU",
    "1": "1Il|i!L][",
    "2": "2Zz",
    "4": "4A",
    "5": "5Ss$",
    "6": "6Gb",
    "7": "7T",
    "8": "8B&",
    "9": "9gq",
}
_ENTRE_CIFRAS = r"[ .\-'’]?"  # lo que el OCR mete dentro de un número
# El renglón de la autorización: «No Autorizacion (POS - 13484) P016-…», aunque el
# OCR cambie letras («Autonzacion»).
_RE_ETIQUETA_AUT = re.compile(r"Aut[o0](?:ri|rl|r1|n)|P[O0]S\b", re.I)


def _patron_tolerante(numero: str) -> re.Pattern:
    """El número aunque el OCR cambie cifras por letras parecidas o lo parta.
    No pide que el número termine ahí: la basura pegada detrás no estorba."""
    clases = ["[" + re.escape(_PARECIDOS.get(c, c)) + "]" for c in numero]
    return re.compile(_ENTRE_CIFRAS.join(clases))


def menciones_de(hoja: str, esperadas=()) -> list[tuple[int, str, bool]]:
    """(dónde, número, ¿salió buscando el del RIPS?) de cada autorización de la hoja.

    Primero se leen como en AUDITAR_DEV_EPS. Después se busca cada número del
    RIPS (de 8 o 9 cifras) que no salió. Se acepta si está en el renglón de la
    autorización (el que dice «Autorizacion» o «POS»), o en cualquier parte si
    la hoja no nombra otra. Lo que se había leído en ese renglón era el mismo
    número mal leído (en la imagen del 24-11, «32247828318» daba 247828318), y
    se quita."""
    menciones = [(p, a, False) for p, a in ade.autorizaciones_en(hoja)]
    for numero in sorted(set(esperadas) - {a for _p, a, _r in menciones}):
        if len(numero) < 8:
            continue
        for m in _patron_tolerante(numero).finditer(hoja):
            if sum(c.isdigit() for c in m.group(0)) < 6:
                continue  # casi todo letras: no es un número leído
            ini = hoja.rfind("\n", 0, m.start()) + 1
            fin = hoja.find("\n", m.start())
            fin = len(hoja) if fin < 0 else fin
            if menciones and not _RE_ETIQUETA_AUT.search(hoja, ini, m.start()):
                continue
            menciones = [x for x in menciones if not ini <= x[0] < fin]
            menciones.append((m.start(), numero, True))
            break
    return sorted(menciones)


def _primero(regex: re.Pattern, textos: list[str]) -> str:
    for t in textos:
        m = regex.search(t)
        if m:
            return m.group(1).strip()
    return ""


def _registro(
    archivo: str, hoja_n: int, aut: str, textos: list[str], directa: bool, relectura: bool
) -> dict:
    """El registro de una autorización. Los datos del paciente salen de la
    primera lectura de la hoja que los trae."""
    tipo, doc = "", ""
    for t in textos:
        tipo, doc = ade.extraer_documento(t)
        if doc:
            break
    return {
        "aut": aut,
        "archivo": archivo,
        "hojas": [hoja_n],
        "servicios": [],
        "tipo_doc": tipo,
        "doc": doc,
        "fecha": _primero(_RE_FECHA_AUT, textos),
        "ubicacion": _primero(_RE_UBICACION, textos),
        "directa": directa,  # False: solo salió buscando el número del RIPS
        "relectura": relectura,  # True: algo de esta autorización salió de una relectura
    }


def _agregar(registro: dict, fila: dict) -> None:
    """La misma fila dos veces (la hoja se escaneó dos veces) se cuenta una."""
    if fila not in registro["servicios"]:
        registro["servicios"].append(fila)


def _lo_mejor_de_la_hoja(lecturas: list[str], esperadas) -> tuple[list, list, list[str], bool]:
    """De las lecturas de una hoja (la primera y las relecturas): las autorizaciones
    de la que más números del RIPS halló, y los renglones de la que más leyó. A
    igualdad, la primera.

    Con la imagen del 24-11 solo la de 300 dpi en bloque leyó el número; con una
    hoja escaneada de prueba, solo la de 200 dpi leyó la tabla. Si la hoja nombra
    una sola autorización, sus renglones pueden venir de otra lectura. Si nombra
    varias, no se mezclan (queda la lectura que más dice), para no pegar un
    renglón a la autorización que no es. Las lecturas no se suman: un mismo
    renglón contaría dos veces.

    Devuelve (menciones, renglones, las lecturas para los datos del paciente,
    ¿se usó una relectura?)."""
    leidas = [
        (i, t, menciones_de(t, esperadas), filas_de_tabla(t))
        for i, t in enumerate(lecturas)
        if str(t or "").strip()
    ]
    if not leidas:
        return [], [], [], False

    def puntos(menciones: list) -> tuple[int, int]:
        auts = {a for _p, a, _r in menciones}
        return len(auts & set(esperadas)), len(auts)

    por_numero = max(leidas, key=lambda x: (puntos(x[2]), -x[0]))
    por_tabla = max(leidas, key=lambda x: (len(x[3]), -x[0]))
    elegida = None
    if por_numero[0] == por_tabla[0]:
        elegida = por_numero
    elif len({a for _p, a, _r in por_numero[2]}) > 1:
        elegida = max(leidas, key=lambda x: (puntos(x[2]), len(x[3]), -x[0]))
    if elegida is not None:
        textos = [elegida[1]] + [x[1] for x in leidas if x[0] != elegida[0]]
        return elegida[2], elegida[3], textos, elegida[0] != 0
    usadas = (por_numero[0], por_tabla[0])
    textos = [por_numero[1], por_tabla[1]] + [x[1] for x in leidas if x[0] not in usadas]
    return por_numero[2], por_tabla[3], textos, usadas != (0, 0)


def leer_autorizaciones_pde(texto: str, esperadas=(), otras=()) -> list[dict]:
    """Cada autorización del PDE con lo que autoriza.

    Cada renglón de la tabla va con la última autorización nombrada antes de él
    en la hoja (o con la primera, si la tabla va arriba). Una hoja sin número
    pero con tabla sigue a la autorización de la hoja anterior del mismo PDF; si
    no hay, queda con la autorización en blanco, para mirarla a ojo.

    `esperadas`: los números del RIPS, que se buscan aunque el OCR los haya
    dañado (ver `menciones_de`). `otras`: las relecturas del mismo PDE; de cada
    hoja se toma lo mejor de todas (ver `_lo_mejor_de_la_hoja`)."""
    if isinstance(otras, str):
        otras = (otras,)
    por_hoja = [{(a, n): h for a, n, h in hojas_de(t)} for t in otras if str(t or "").strip()]
    hojas = hojas_de(texto)
    vistas = {(a, n) for a, n, _h in hojas}
    for lectura in por_hoja:
        for llave in lectura:
            if llave not in vistas:
                vistas.add(llave)
                hojas.append((llave[0], llave[1], ""))
    registros: list[dict] = []
    for archivo, hoja_n, hoja in hojas:
        lecturas = [hoja] + [lectura.get((archivo, hoja_n), "") for lectura in por_hoja]
        menciones, filas, textos, relectura = _lo_mejor_de_la_hoja(lecturas, esperadas)
        if not menciones:
            if not filas:
                continue
            previo = registros[-1] if registros and registros[-1]["archivo"] == archivo else None
            if previo is None:
                previo = _registro(archivo, hoja_n, "", textos, True, relectura)
                registros.append(previo)
            elif hoja_n not in previo["hojas"]:
                previo["hojas"].append(hoja_n)
            previo["relectura"] = previo["relectura"] or relectura
            for _pos, fila in filas:
                _agregar(previo, fila)
            continue
        de_la_hoja: dict[str, dict] = {}
        for _pos, aut, rescatada in menciones:
            if aut not in de_la_hoja:
                existente = next(
                    (r for r in registros if r["aut"] == aut and r["archivo"] == archivo), None
                )
                if existente is None:
                    existente = _registro(archivo, hoja_n, aut, textos, not rescatada, relectura)
                    registros.append(existente)
                elif hoja_n not in existente["hojas"]:
                    existente["hojas"].append(hoja_n)
                existente["relectura"] = existente["relectura"] or relectura
                de_la_hoja[aut] = existente
            if not rescatada:
                de_la_hoja[aut]["directa"] = True
        for pos, fila in filas:
            antes = [aut for p, aut, _r in menciones if p <= pos]
            aut = antes[-1] if antes else menciones[0][1]
            _agregar(de_la_hoja[aut], fila)
    return registros


# --------------------------------------------------------------------------
#  El RIPS y el cruce
# --------------------------------------------------------------------------


def aut9(valor: str) -> str:
    """La autorización del RIPS por sus últimos 9 dígitos; '' si está vacía, en
    null o no parece un número de autorización (menos de 6 cifras: «0», «1»)."""
    digitos = re.sub(r"\D", "", str(valor or ""))
    if str(valor or "").strip().lower() == "null" or len(digitos) < 6:
        return ""
    return digitos[-9:]


def servicios_del_rips(rips: dict) -> list[dict]:
    out = []
    for u in rips.get("usuarios") or []:
        for s in u["servicios"]:
            out.append(
                {
                    **s,
                    "usuario_tipo": u["tipo"],
                    "usuario_doc": u["doc"],
                    "aut9": aut9(s["autoriz"]),
                }
            )
    return out


def _norm_cod(codigo: str) -> str:
    return re.sub(r"[^0-9A-Z]", "", str(codigo or "").upper())


def mismo_codigo(a: str, b: str) -> bool:
    """881332 = 881332; 0881332 = 881332; el CUM 19942234-01 = 19942234."""
    a, b = _norm_cod(a), _norm_cod(b)
    if not a or not b:
        return False
    if a == b or a.lstrip("0") == b.lstrip("0"):
        return True
    return len(a) >= 7 and len(b) >= 7 and (a.startswith(b) or b.startswith(a))


def _num(valor: float) -> str:
    """Una cantidad para mostrarla: 5 y no «5.0»; 1,5 con coma. Solo formatea."""
    return f"{valor:.10g}".replace(".", ",")


def _lista(auts) -> str:
    auts = list(auts)
    if len(auts) == 1:
        return f"la {auts[0]}"
    return "las " + ", ".join(auts[:-1]) + f" y {auts[-1]}"


def _que_autoriza(filas: list[dict]) -> str:
    return "; ".join(f"{f['cod']} x {_num(f['cant'])}" for f in filas)


def cifras_distintas(a: str, b: str) -> int:
    """Cuántas cifras hay que cambiar, quitar o poner para pasar de un número al
    otro: 322478283 y 322478288, 1; 322478283 y 32247283, 1."""
    previa = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        actual = [i]
        for j, cb in enumerate(b, 1):
            actual.append(min(previa[j] + 1, actual[j - 1] + 1, previa[j - 1] + (ca != cb)))
        previa = actual
    return previa[-1]


def _cifras(n: int) -> str:
    return "una cifra" if n == 1 else f"{'dos' if n == 2 else n} cifras"


def cruzar(
    servicios: list[dict], registros: list[dict], pde_leido: bool
) -> tuple[list[dict], list[dict]]:
    """Cada servicio del RIPS con su estado, y la lista de hallazgos.

    `pde_leido`: hay PDE y se leyó al menos una autorización. Sin eso, lo que el
    RIPS trae no se puede comprobar y se dice así, sin dar nada por bueno.

    Un número del RIPS que no está tal cual en el PDE, pero sí uno a una o dos
    cifras que autoriza ese código, va como PARECIDA (amarillo), y la cantidad
    se compara con lo que autoriza ese otro. Las del PDE que otro servicio del
    RIPS usa tal cual no cuentan como parecidas: son otra autorización."""
    autoriza: dict[str, list[dict]] = {}
    for r in registros:
        if r["aut"]:
            lista = autoriza.setdefault(r["aut"], [])
            for f in r["servicios"]:
                if f not in lista:
                    lista.append(f)
    exactas = {s["aut9"] for s in servicios if s["aut9"] in autoriza}

    def del_codigo(cod: str) -> list[str]:
        return [
            a for a, filas in autoriza.items() if any(mismo_codigo(cod, f["cod"]) for f in filas)
        ]

    def autorizada(aut: str, cod: str) -> float:
        return sum(f["cant"] for f in autoriza.get(aut, []) if mismo_codigo(cod, f["cod"]))

    def parecidas_a(aut: str) -> list[tuple[int, str]]:
        """(cifras distintas, número) de las del PDE a una o dos cifras; la más cercana primero."""
        cercanas = []
        for a in autoriza:
            if a not in exactas:
                d = cifras_distintas(aut, a)
                if d <= 2:
                    cercanas.append((d, a))
        return sorted(cercanas)

    filas: list[dict] = []
    cobrado: dict[tuple[str, str], float] = defaultdict(float)
    con_que_numero: dict[tuple[str, str], set[str]] = defaultdict(set)
    for s in servicios:
        cod, aut = s["cod"], s["aut9"]
        cant = s["cantidad"] if s.get("cantidad") is not None else 1.0
        con_este_codigo = del_codigo(cod)
        aut_pde = aut if aut in autoriza else ""
        if not aut:
            estado, grave = SIN_AUT_RIPS, bool(con_este_codigo)
            detalle = (
                f"En el PDE este código está autorizado con {_lista(con_este_codigo)}."
                if con_este_codigo
                else "Y el PDE no trae autorización para este código."
            )
        elif not pde_leido:
            estado, grave, detalle = (
                NO_VERIFICABLE,
                False,
                "No hay PDE, o no se leyó ninguna autorización en él.",
            )
        elif aut not in autoriza:
            cercanas = parecidas_a(aut)
            de_este = [(d, a) for d, a in cercanas if not autoriza[a] or a in con_este_codigo]
            if de_este and (len(de_este) == 1 or de_este[0][0] < de_este[1][0]):
                estado, grave = PARECIDA, False
                d, aut_pde = de_este[0]
                detalle = (
                    f"La {aut} del RIPS no está tal cual en el PDE: allí se lee la {aut_pde},"
                    f" que difiere en {_cifras(d)}. Lo más probable es que sea el OCR, pero puede"
                    " ser un error de digitación: mírelo en el PDE."
                )
                if not autoriza[aut_pde]:
                    detalle += " De esa autorización no se leyó qué autoriza."
            elif de_este:
                estado, grave = PARECIDA, False
                detalle = (
                    f"La {aut} del RIPS no está tal cual en el PDE: allí hay varias parecidas"
                    f" ({', '.join(a for _d, a in de_este)}). Mírelo en el PDE."
                )
            else:
                estado, grave = NO_ESTA_EN_PDE, True
                detalle = (
                    f"En el PDE este código está autorizado con {_lista(con_este_codigo)}."
                    if con_este_codigo
                    else "Y en el PDE no hay autorización para este código."
                )
                if cercanas:
                    a = cercanas[0][1]
                    detalle += f" En el PDE hay una parecida, la {a}, pero autoriza {_que_autoriza(autoriza[a])}."
        elif not autoriza[aut]:
            estado, grave = NO_SE_LEYO_TABLA, False
            detalle = (
                f"La {aut} está en el PDE, pero no se leyó su tabla de servicios: mirarla a ojo."
            )
        elif aut not in con_este_codigo:
            estado, grave = OTRO_SERVICIO, True
            detalle = f"En el PDE, la {aut} autoriza {_que_autoriza(autoriza[aut])}."
            if con_este_codigo:
                detalle += f" Este código está autorizado con {_lista(con_este_codigo)}."
        else:
            estado, grave, detalle = OK, False, ""
        if aut:
            llave = (aut_pde or aut, _norm_cod(cod))
            cobrado[llave] += cant
            con_que_numero[llave].add(aut)
        filas.append({**s, "cant": cant, "estado": estado, "grave": grave, "detalle": detalle,
                      "auts_del_codigo": con_este_codigo, "aut_pde": aut_pde})  # fmt: skip

    usadas = {a for a, _c in cobrado}
    for (aut, codn), total in cobrado.items():
        tope = autorizada(aut, codn)
        if aut not in autoriza or not tope or total <= tope + 1e-9:
            continue
        del_rips = sorted(con_que_numero[(aut, codn)])
        if del_rips == [aut]:
            detalle = (
                f"El RIPS cobra {_num(total)} con la {aut}, y en el PDE esa autorización es"
                f" por {_num(tope)}."
            )
        else:
            detalle = (
                f"El RIPS cobra {_num(total)} con {_lista(del_rips)}, que en el PDE se lee"
                f" {aut} (difiere en una o dos cifras), y allí es por {_num(tope)}."
            )
        # La que el RIPS no usa PARA ESTE CÓDIGO, aunque la use para otro servicio:
        # la de los 2 días puede traer también una ecografía.
        usada_para_este = {a for a, c in cobrado if c == codn}
        sin_usar = [a for a in del_codigo(codn) if a != aut and a not in usada_para_este]
        if sin_usar:
            detalle += (
                " El resto está autorizado con "
                + ", ".join(f"la {a} ({_num(autorizada(a, codn))})" for a in sin_usar)
                + ", que el RIPS no usa para este código."
            )
        for f in filas:
            if (
                f["aut_pde"] == aut
                and _norm_cod(f["cod"]) == codn
                and f["estado"] in (OK, PARECIDA)
            ):
                f.update(estado=CANTIDAD_MAYOR, grave=True, detalle=detalle)

    hallazgos = [
        {"tipo": f["estado"], "grave": f["grave"], "aut": f["aut9"] or f["autoriz"], "cod": f["cod"],
         "nombre": f.get("nombre", ""), "grupo": f["grupo"], "cant": f["cant"], "detalle": f["detalle"]}
        for f in filas
        if f["estado"] != OK
    ]  # fmt: skip
    for aut, lo_que_autoriza in autoriza.items():
        if aut in usadas:
            continue
        detalle = f"El PDE trae la {aut}"
        detalle += (
            f" para {_que_autoriza(lo_que_autoriza)}"
            if lo_que_autoriza
            else " (no se leyó qué autoriza)"
        )
        detalle += ", y ningún servicio del RIPS la usa."
        cobrada_con = sorted(
            {
                f["aut9"] or "sin autorización"
                for f in filas
                if any(mismo_codigo(f["cod"], x["cod"]) for x in lo_que_autoriza)
            }
        )
        if cobrada_con:
            detalle += f" El RIPS cobra ese código con {', '.join(cobrada_con)}."
        hallazgos.append(
            {"tipo": PDE_SIN_USAR, "grave": True, "aut": aut,
             "cod": ", ".join(f["cod"] for f in lo_que_autoriza), "nombre": "", "grupo": "",
             "cant": sum(f["cant"] for f in lo_que_autoriza), "detalle": detalle}
        )  # fmt: skip
    # Cinco renglones de un día con la misma autorización darían cinco veces el
    # mismo hallazgo: va una vez.
    vistos, unicos = set(), []
    for x in hallazgos:
        llave = (x["tipo"], x["aut"], x["cod"], x["detalle"])
        if llave not in vistos:
            vistos.add(llave)
            unicos.append(x)
    return filas, unicos


def documento_distinto(servicios: list[dict], registros: list[dict]) -> str:
    """Si el PDE nombra un paciente y no es ninguno de los del RIPS, lo dice."""
    del_rips = {ade.normalizar_factura(s["usuario_doc"]) for s in servicios if s.get("usuario_doc")}
    del_pde = {ade.normalizar_factura(r["doc"]) for r in registros if r.get("doc")}
    if del_rips and del_pde and not (del_rips & del_pde):
        return (
            f"El PDE es de {', '.join(sorted(del_pde))} y el RIPS de {', '.join(sorted(del_rips))}."
        )
    return ""


# --------------------------------------------------------------------------
#  La corrida
# --------------------------------------------------------------------------


def _clase(lectura: str = "NORMAL") -> str:
    """La llave de la lectura en el caché: si cambia el modo, se vuelve a leer."""
    dpi, modo = LECTURAS[lectura]
    sello = modo.replace("--", "").replace(" ", "")
    return f"TEXTO-PDE-HOJAS-{lectura}-{dpi}-{sello}@{ade._lang_ocr() or 'sin-ocr'}"


def _lectura_de(clase: str) -> str:
    return next((n for n in LECTURAS if f"-{n}-" in clase), "NORMAL")


def _leer_pdes(trabajos: list[tuple], cache, n_trab: int, etiqueta: str) -> dict[str, str]:
    """Lee los PDE pendientes, varios a la vez, y avisa cómo va. Lo leído entero
    se guarda en el caché cada minuto; lo que tuvo fallas solo se usa ahora."""
    incompletas: dict[str, str] = {}
    if not trabajos:
        return incompletas
    print(f"  {etiqueta}: {len(trabajos)} PDE, {n_trab} a la vez...", flush=True)
    inicio = guardado = time.time()
    for i, (llave, texto, fallas) in enumerate(
        ade._leer_en_paralelo(trabajos, n_trab, lector=_leer_hojas_trabajo), 1
    ):
        if fallas:
            incompletas[llave] = texto
        else:
            cache.datos[llave] = texto
        if time.time() - guardado > 60:
            cache.guardar()
            guardado = time.time()
        pasado = time.time() - inicio
        falta = pasado / i * (len(trabajos) - i)
        print(
            f"    {i}/{len(trabajos)} leídos ({pasado / 60:.1f} min; faltan unos {falta / 60:.1f} min)",
            flush=True,
        )
    cache.guardar()
    return incompletas


def correr(
    facturas: list[str],
    base: Path,
    carpeta: Path,
    limite: int | None = None,
    trabajadores: int | None = None,
    relectura: bool = True,
    hoy: date | None = None,
) -> Path:
    """Busca, lee, cruza y escribe el Excel. Devuelve su ruta.

    `relectura`: los PDE donde faltó algo (ninguna autorización, una sin tabla o
    un número del RIPS que no salió) se releen de las otras formas de LECTURAS."""
    hoy = hoy or date.today()
    if limite:
        facturas = facturas[:limite]
    print("=" * 66)
    print("  CRUCE DE AUTORIZACIONES NUEVA EPS — PDE contra RIPS, servicio por servicio")
    print("=" * 66)
    print(f"  Facturas: {len(facturas)}" + ("  (PRUEBA)" if limite else ""))
    print(f"  Carpeta de radicación (solo se lee): {base}")
    print(f"  El Excel queda en: {carpeta}")
    idioma = ade._lang_ocr()
    if not idioma:
        print("  [OJO] No hay OCR (Tesseract): los PDE escaneados quedan sin leer.")
    else:
        print(f"  OCR: {idioma}")
    ade._silenciar_mupdf()

    norms = {ade.normalizar_factura(f): f for f in facturas}
    print("  [1/4] Buscando los paquetes de radicación...", flush=True)
    indice, sin_hallar = ade.indexar_radicacion(base, set(norms), [])
    print(f"        Halladas: {len(norms) - len(sin_hallar)} de {len(norms)}", flush=True)
    paquetes = {
        f: ade.elegir_paquete(indice.get(n, ade._slot_vacio()), "", "") for n, f in norms.items()
    }

    # El RIPS primero: sus números son los que se buscan en el PDE.
    resultados = []
    for fac in facturas:
        paq = paquetes[fac]
        res = {"factura": fac, "paquete": paq, "notas": list(paq["notas"]), "servicios": [],
               "registros": [], "hallazgos": [], "rips": None}  # fmt: skip
        resultados.append(res)
        if ade.normalizar_factura(fac) in sin_hallar:
            res["estado"] = "NO SE HALLÓ EN LA RADICACIÓN"
            continue
        if paq["json"] is None:
            res["notas"].append("el paquete no trae el RIPS (JSON)")
        else:
            rips = ade.leer_rips(paq["json"])
            res["rips"] = rips
            if rips["error"]:
                res["notas"].append(f"RIPS: {rips['error']}")
            res["servicios"] = servicios_del_rips(rips)
        if not paq["pde"]:
            res["notas"].append("el paquete no trae PDE")
    con_pde = [r for r in resultados if "estado" not in r and r["paquete"]["pde"]]

    carpeta.mkdir(parents=True, exist_ok=True)
    cache = ade._Cache(carpeta / NOMBRE_CACHE)
    clase = _clase("NORMAL")
    n_trab = trabajadores or ade._cuantos_trabajadores()

    def llave_de(clase_: str, pdfs: list[Path]) -> str:
        return cache._llave(clase_, pdfs)

    def pendientes(clase_: str, cuales: list[dict]) -> list[tuple]:
        trabajos, vistas = [], set()
        for res in cuales:
            pdfs = res["paquete"]["pde"]
            llave = llave_de(clase_, pdfs)
            previo = cache.datos.get(llave)
            if llave in vistas or (isinstance(previo, str) and previo.strip()):
                continue
            vistas.add(llave)
            trabajos.append((llave, clase_, tuple(str(p) for p in pdfs)))
        return trabajos

    print("  [2/4] Leyendo los PDE (casi todos con OCR)...", flush=True)
    incompletas = _leer_pdes(pendientes(clase, con_pde), cache, n_trab, "Lectura")

    def texto_pde(clase_: str, pdfs: list[Path]) -> str:
        llave = llave_de(clase_, pdfs)
        return incompletas.get(llave, cache.datos.get(llave, "")) or ""

    def esperadas_de(res: dict) -> set[str]:
        return {s["aut9"] for s in res["servicios"] if s["aut9"]}

    def le_falta(res: dict) -> bool:
        regs = leer_autorizaciones_pde(texto_pde(clase, res["paquete"]["pde"]), esperadas_de(res))
        halladas = {r["aut"] for r in regs if r["aut"]}
        sin_tabla = any(r["aut"] and not r["servicios"] for r in regs)
        return not halladas or sin_tabla or bool(esperadas_de(res) - halladas)

    if relectura:
        faltan = [r for r in con_pde if le_falta(r)]
        print(
            f"  [3/4] Relectura (300 dpi en bloque y 200 dpi automática) de {len(faltan)} PDE"
            " donde faltó algo...",
            flush=True,
        )
        trabajos = [t for n in RELECTURAS for t in pendientes(_clase(n), faltan)]
        incompletas.update(_leer_pdes(trabajos, cache, n_trab, "Relectura"))
    else:
        print("  [3/4] Sin relectura (--sin-relectura).", flush=True)

    print("  [4/4] Cruzando con el RIPS y escribiendo el Excel...", flush=True)
    for res in resultados:
        if "estado" in res:
            continue
        paq = res["paquete"]
        esperadas = esperadas_de(res)
        texto = texto_pde(clase, paq["pde"]) if paq["pde"] else ""
        otras = [texto_pde(_clase(n), paq["pde"]) for n in RELECTURAS] if relectura else []
        registros = leer_autorizaciones_pde(texto, esperadas, otras if paq["pde"] else [])
        if any(r["relectura"] for r in registros):
            res["notas"].append("se usó la relectura del PDE")
        res["registros"] = registros
        pde_leido = any(r["aut"] for r in registros)
        if paq["pde"] and not pde_leido:
            res["notas"].append(
                "en el PDE no se leyó ninguna autorización (escaneo borroso o número tapado):"
                " mírelo a ojo"
            )
        filas, hallazgos = cruzar(res["servicios"], registros, pde_leido)
        otro = documento_distinto(res["servicios"], registros)
        if otro:
            hallazgos.insert(0, {"tipo": OTRO_PACIENTE, "grave": True, "aut": "", "cod": "",
                                 "nombre": "", "grupo": "", "cant": "", "detalle": otro})  # fmt: skip
        res["servicios"], res["hallazgos"] = filas, hallazgos
        graves = sum(h["grave"] for h in hallazgos)
        if res["rips"] is None or (not filas and not registros) or not pde_leido:
            res["estado"] = NO_VERIFICABLE
        elif graves:
            res["estado"] = "CON HALLAZGOS"
        elif hallazgos:
            res["estado"] = "PARA MIRAR A OJO"
        else:
            res["estado"] = OK

    salida = carpeta / f"CRUCE_AUTORIZACIONES_NUEVA_EPS_{hoy:%d%m%Y}.xlsx"
    escribir_excel(resultados, salida)
    cuenta = defaultdict(int)
    for r in resultados:
        cuenta[r["estado"]] += 1
    print("-" * 66)
    for estado in (
        OK,
        "PARA MIRAR A OJO",
        "CON HALLAZGOS",
        NO_VERIFICABLE,
        "NO SE HALLÓ EN LA RADICACIÓN",
    ):
        if cuenta[estado]:
            print(f"  {estado}: {cuenta[estado]}")
    print(f"  Listo: {salida}")
    return salida


# --------------------------------------------------------------------------
#  El Excel
# --------------------------------------------------------------------------

_LEEME = [
    (
        "Qué es",
        "El cruce, servicio por servicio, de las autorizaciones del PDE (soporte de"
        " autorización de NUEVA EPS) con las del RIPS (JSON) de cada factura.",
    ),  # fmt: skip
    (
        "De dónde sale",
        "Del paquete de radicación de cada factura en \\\\Prime\\radicacion_2026"
        " (PDE_*.pdf y Rips_*.json del mismo envío). La hoja RESUMEN dice la carpeta y los archivos.",
    ),  # fmt: skip
    (
        "Cómo se compara",
        "Las autorizaciones, por sus últimos 9 dígitos: «(POS - 13484)"
        " P016-322478283» y «322478283» son la misma. Los códigos, iguales (881332 = 881332; el CUM"
        " 19942234-01 = 19942234).",
    ),  # fmt: skip
    (
        SIN_AUT_RIPS,
        "El servicio va en el RIPS sin número de autorización (vacío, null o un"
        " número corto como «0»). En rojo si el PDE sí trae una para ese código; en amarillo si no"
        " (hay servicios, como urgencias, que no la necesitan).",
    ),  # fmt: skip
    (
        NO_ESTA_EN_PDE,
        "El número que trae el RIPS no aparece en ninguna hoja del PDE, ni uno"
        " parecido que autorice ese código.",
    ),  # fmt: skip
    (
        PARECIDA,
        "El número del RIPS no está tal cual en el PDE, pero hay uno que difiere en"
        " una o dos cifras y autoriza ese código. Casi siempre es el OCR (en la corrida del"
        " 06-10-2026 fue la mitad de las diferencias), pero puede ser un error de digitación: se"
        " mira el PDE. Si con ese número el RIPS cobra más de lo autorizado, sale en rojo como"
        " cantidad mayor.",
    ),  # fmt: skip
    (OTRO_SERVICIO, "El número del RIPS está en el PDE, pero allí autoriza otro código."),
    (
        CANTIDAD_MAYOR,
        "El RIPS cobra con ese número más cantidad de la que el PDE autoriza. Si"
        " el resto está autorizado con otro número que el RIPS no usa, lo dice: es el caso de los"
        " 5 días de estancia, 3 con una autorización y 2 con otra.",
    ),  # fmt: skip
    (PDE_SIN_USAR, "El PDE trae una autorización que ningún servicio del RIPS usa."),
    (OTRO_PACIENTE, "El documento del paciente que nombra el PDE no es el del RIPS."),
    (
        NO_SE_LEYO_TABLA,
        "El número está en el PDE, pero no se leyó su tabla de servicios"
        " (escaneo borroso): mirarlo a ojo.",
    ),  # fmt: skip
    (
        NO_VERIFICABLE,
        "No hay PDE, o ni con la relectura se leyó ninguna autorización en él:"
        " lo del RIPS no se pudo comprobar. Hay que mirar el PDE.",
    ),  # fmt: skip
    (
        "Cómo se busca el número",
        "Primero se lee como en AUDITAR_DEV_EPS. Si un número del RIPS no sale, se"
        " busca en la hoja aunque el OCR haya cambiado cifras por letras (B por 8, S por 5, O por"
        " 0) o le haya pegado basura al final; la columna «CÓMO SE LEYÓ» de la hoja AUTORIZACIONES"
        " PDE lo dice. Nunca se cambia una cifra por otra. Los PDE donde faltó algo se releen de"
        " otras dos formas (300 dpi en bloque y 200 dpi automática), y de cada hoja se usa el"
        " número de la lectura que lo halló y la tabla de la que la leyó.",
    ),  # fmt: skip
    (
        "Lo que no se da por bueno",
        "El OCR puede leer mal una cifra: por eso existe «parecida», en amarillo."
        " Cada hallazgo dice el archivo y la hoja del PDE (hoja AUTORIZACIONES PDE).",
    ),  # fmt: skip
]


def escribir_excel(resultados: list[dict], salida: Path) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    rojo = PatternFill("solid", fgColor="F8CBAD")
    amarillo = PatternFill("solid", fgColor="FFF2CC")
    verde = PatternFill("solid", fgColor="C6EFCE")
    azul = PatternFill("solid", fgColor="1F4E79")
    blanco = Font(bold=True, color="FFFFFF")

    wb = Workbook()

    def hoja(nombre: str, cabecera: list[str], anchos: list[int]):
        ws = wb.create_sheet(nombre)
        ws.append(cabecera)
        for c, ancho in enumerate(anchos, 1):
            ws.cell(1, c).fill = azul
            ws.cell(1, c).font = blanco
            ws.cell(1, c).alignment = Alignment(wrap_text=True, vertical="center")
            ws.column_dimensions[get_column_letter(c)].width = ancho
        ws.freeze_panes = "A2"
        return ws

    def pintar(ws, fila: int, color) -> None:
        for celda in ws[fila]:
            celda.fill = color
            celda.alignment = Alignment(wrap_text=True, vertical="top")

    wb.remove(wb.active)
    resumen = hoja(
        "RESUMEN",
        ["FACTURA", "ESTADO", "HALLAZGOS EN ROJO", "PARA MIRAR A OJO", "SERVICIOS EN EL RIPS",
         "AUTORIZACIONES EN EL RIPS", "AUTORIZACIONES EN EL PDE", "CARPETA USADA", "PDE",
         "RIPS (JSON)", "NOTAS"],
        [14, 24, 12, 12, 12, 30, 30, 40, 40, 34, 50],
    )  # fmt: skip
    hallazgos = hoja(
        "HALLAZGOS",
        ["FACTURA", "HALLAZGO", "GRUPO DEL RIPS", "CÓDIGO", "NOMBRE", "CANTIDAD",
         "AUTORIZACIÓN", "DETALLE"],
        [14, 36, 16, 16, 30, 10, 14, 80],
    )  # fmt: skip
    servicios = hoja(
        "SERVICIOS RIPS",
        ["FACTURA", "GRUPO", "CÓDIGO", "NOMBRE", "CANTIDAD", "FECHA", "AUTORIZACIÓN EN EL RIPS",
         "AUTORIZACIONES DEL PDE PARA ESE CÓDIGO", "ESTADO", "DETALLE"],
        [14, 16, 14, 30, 10, 18, 22, 30, 34, 70],
    )  # fmt: skip
    autorizaciones = hoja(
        "AUTORIZACIONES PDE",
        ["FACTURA", "ARCHIVO PDE", "HOJA", "AUTORIZACIÓN", "AUTORIZADA EL", "UBICACIÓN",
         "DOCUMENTO DEL PACIENTE", "CÓDIGO", "CANTIDAD", "DESCRIPCIÓN", "¿LA USA EL RIPS?",
         "CÓMO SE LEYÓ"],
        [14, 36, 8, 14, 14, 20, 18, 14, 10, 60, 22, 26],
    )  # fmt: skip

    for r in resultados:
        paq = r["paquete"]
        h = r["hallazgos"]
        graves = sum(x["grave"] for x in h)
        auts_rips = list(
            dict.fromkeys(s["aut9"] or s["autoriz"] or "(vacía)" for s in r["servicios"])
        )
        auts_pde = list(dict.fromkeys(g["aut"] for g in r["registros"] if g["aut"]))
        resumen.append(
            [r["factura"], r["estado"], graves, len(h) - graves, len(r["servicios"]),
             ", ".join(auts_rips), ", ".join(auts_pde),
             str(paq["paquete"]) if paq["paquete"] else "",
             ", ".join(p.name for p in paq["pde"]), paq["json"].name if paq["json"] else "",
             "; ".join(r["notas"])]
        )  # fmt: skip
        color = {OK: verde, "CON HALLAZGOS": rojo}.get(r["estado"], amarillo)
        pintar(resumen, resumen.max_row, color)
        for x in h:
            hallazgos.append(
                [r["factura"], x["tipo"], x["grupo"], x["cod"], x["nombre"],
                 _num(x["cant"]) if isinstance(x["cant"], (int, float)) else x["cant"],
                 x["aut"], x["detalle"]]
            )  # fmt: skip
            pintar(hallazgos, hallazgos.max_row, rojo if x["grave"] else amarillo)
        for s in r["servicios"]:
            servicios.append(
                [r["factura"], s["grupo"], s["cod"], s.get("nombre", ""), _num(s["cant"]),
                 s.get("fecha", ""), s["aut9"] or s["autoriz"] or "(vacía)",
                 ", ".join(s["auts_del_codigo"]), s["estado"], s["detalle"]]
            )  # fmt: skip
            color = verde if s["estado"] == OK else (rojo if s["grave"] else amarillo)
            pintar(servicios, servicios.max_row, color)
        usadas = {s["aut9"] for s in r["servicios"] if s["aut9"]}
        parecidas = {
            s["aut_pde"]: s["aut9"]
            for s in r["servicios"]
            if s.get("aut_pde") and s["aut_pde"] != s["aut9"]
        }
        for g in r["registros"]:
            if g["aut"] and g["aut"] in usadas:
                usa = "sí"
            elif g["aut"] in parecidas:
                usa = f"parecida a la del RIPS ({parecidas[g['aut']]})"
            else:
                usa = "NO"
            como = "lectura directa" if g.get("directa", True) else "buscando el número del RIPS"
            if g.get("relectura"):
                como += ", con la relectura"
            filas = g["servicios"] or [{"cod": "", "cant": "", "desc": "(no se leyó la tabla)"}]
            for f in filas:
                autorizaciones.append(
                    [r["factura"], g["archivo"], ", ".join(str(n) for n in g["hojas"]),
                     g["aut"] or "(no se leyó)", g["fecha"], g["ubicacion"],
                     f"{g['tipo_doc']} {g['doc']}".strip(), f["cod"],
                     _num(f["cant"]) if f["cant"] != "" else "", f["desc"], usa, como]
                )  # fmt: skip
                if usa != "sí":
                    pintar(autorizaciones, autorizaciones.max_row, amarillo)
    for ws in (resumen, hallazgos, servicios, autorizaciones):
        ws.auto_filter.ref = ws.dimensions
    leeme = hoja("LEEME", ["", ""], [34, 110])
    for titulo, texto in _LEEME:
        leeme.append([titulo, texto])
        leeme.cell(leeme.max_row, 1).font = Font(bold=True)
        leeme.cell(leeme.max_row, 2).alignment = Alignment(wrap_text=True, vertical="top")
    salida.parent.mkdir(parents=True, exist_ok=True)
    wb.save(salida)


# --------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Cruza las autorizaciones del PDE con las del RIPS, servicio por servicio."
    )
    ap.add_argument("--facturas", nargs="*", default=[], help="HUS561042 HUS562297 ...")
    ap.add_argument("--lista", help="archivo de texto con las facturas, una por renglón")
    ap.add_argument("--base", default=BASE_POR_DEFECTO, help="carpeta de radicación (solo se lee)")
    ap.add_argument("--salida", help="carpeta donde queda el Excel")
    ap.add_argument("--limite", type=int, help="solo las primeras N facturas (prueba)")
    ap.add_argument("--trabajadores", type=int, help="cuántos PDE se leen a la vez")
    ap.add_argument(
        "--sin-relectura",
        action="store_true",
        help="no relee los PDE donde faltó algo (más rápido, menos completo)",
    )
    args = ap.parse_args(argv)
    textos = list(args.facturas)
    if args.lista:
        textos.append(Path(args.lista).read_text(encoding="utf-8", errors="replace"))
    facturas = facturas_de(textos)
    if not facturas:
        print(
            "No recibí ninguna factura. Use --facturas HUS561042 HUS562297 ... o --lista archivo.txt"
        )
        return 2
    base = Path(args.base)
    if not ade._es_dir(base):
        print(f"No encuentro la carpeta de radicación: {base}")
        return 2
    carpeta = Path(args.salida) if args.salida else carpeta_salida_por_defecto()
    correr(facturas, base, carpeta, args.limite, args.trabajadores, not args.sin_relectura)
    return 0


if __name__ == "__main__":
    sys.exit(main())
