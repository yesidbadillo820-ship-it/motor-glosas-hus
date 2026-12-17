r"""Robot de respuesta de glosas de NUEVA EPS en el portal FACTRAMED.

QUÉ ES
------
FACTRAMED (https://neps.auditoriavco.com/cuentas/) es el portal donde NUEVA EPS
deja las glosas de las facturas con prestación desde el 1 de septiembre de 2025.
Cada factura se abre con «Responder» y se contesta ítem por ítem. En la lista
«Respuesta a glosa» de cada ítem se escoge una opción y se escribe la justificación.

Lo pidió Yesid el 19-11-2026: «vamos a trabajar con un scritp para subir unas
respuestas masivas en el portal de nueva eps debemos buscar la factura y contestar
item por item». Mandó el paso a paso en pantallazos (NUEVA_EPS_FACTRAMED.docx) y
los cinco textos del área (Dianeyda, SINAC). Las decisiones están en
docs/DECISIONES_DEL_AUDITOR.md, sección 5.13 (NE-01 a NE-05):
  - opción «Subsanada (Glosa o devolución no aceptada)» (NE-01);
  - un texto por agrupador, tal cual, en textos_respuesta_nueva_eps.json (NE-02);
  - solo las facturas de la lista que pasa el auditor (NE-03);
  - CALIDAD y SEGUIMIENTO A LOS ACUERDOS no se contestan; van aparte (NE-04);
  - corre en otro PC, con el paso a paso y los comandos de instalación (NE-05).

QUÉ HACE HOY, POR ETAPAS
------------------------
1. --reconocer. No guarda nada.
   - Entra al portal, atiende el aviso «Confirmo lectura», abre el buscador, busca
     con un agrupador y abre UNA factura.
   - Toma nota de cómo es cada pantalla: pantallazos, listas, botones, campos y su
     tope de letras.
   - En el primer ítem que se contesta escoge la opción para ver qué aparece. Lo
     hace con todo envío al portal BLOQUEADO: si el portal intenta guardar, el robot
     lo ataja y lo anota. Después recarga la factura, que queda como estaba.
2. --simulacro. Tampoco escribe nada en el portal.
   - Con la lista de facturas, busca cada una, la abre y lee sus ítems.
   - Arma el Excel con lo que se le pondría a cada ítem, lo que no se contesta y las
     facturas que no encontró.
   - Si se corta, el mismo comando sigue donde iba.
3. --piloto (desde la versión C, 19-11-2026). ESTE SÍ GUARDA. Contesta una sola
   factura (--solo), y por defecto tres ítems (--max-items). En cada ítem que se
   contesta hace esto:
   - escoge «Subsanada…», el valor 999; si la lista trae otro valor no la toca,
     porque abriría «Confirmar glosa», que ACEPTA la glosa;
   - en la ventana «Justificar respuesta» escribe el texto de su agrupador (máximo
     500 letras, NE-06) y el valor glosado completo (NE-07), y la envía como el
     botón «Guardar»;
   - espera a que el ítem diga «Respuesta a glosa: 999»;
   - al final recarga la factura para comprobarlo en el portal (G-30).
   Si todo quedó, deja piloto_ok.json.
4. --masivo. ESTE SÍ GUARDA. Toda la lista, pero solo si ese mismo día hay un
   piloto_ok.json, hecho de la misma forma de guardar (G-31).
   - Lo ya respondido no se toca. Si se corta, el mismo comando sigue donde iba.
   - Tres ítems seguidos sin guardar lo detienen.
   - SO3701 (pide el «ID de entrega» de MIPRES), CALIDAD y SEGUIMIENTO no se
     contestan: van aparte en el informe.
   - Con --parte K/N corre en N ventanas a la vez, cada una con su pedazo de la
     lista (versión D).

Dos formas de guardar (--guardar, versión D del 19-11-2026):
  - rapido (la de siempre desde la D): la misma ventana y las mismas funciones del
    portal (abrirJustificacionGlosa y el envío del formulario), pero todo dentro de
    la página, sin esperar las animaciones ni oprimir con el ratón. El portal recibe
    lo mismo que cuando una persona oprime «Guardar».
  - ventana (la de la versión C): oprime con el ratón, paso por paso.
Se hizo porque la lista del 19-11 (1.189 facturas, algunas de 225 ítems) vencía ese
día y la versión C no alcanzaba.

DÓNDE CORRE
-----------
En cualquier PC con Windows e internet. Solo necesita tres archivos en la misma
carpeta: este, textos_respuesta_nueva_eps.json y RESPONDER_NUEVA_EPS.cmd. El
lanzador instala Python, los paquetes y el navegador. El paso a paso para el otro
PC está en tools/LEEME_robot_nueva_eps.txt.

Usuario y clave:
  - Con --entrar-a-mano, que es lo que usa RESPONDER_NUEVA_EPS.cmd, el auditor
    entra al portal en la misma ventana del robot. El robot no pide ni escribe
    claves: espera hasta 5 minutos a que ya esté adentro.
  - Sin esa bandera, salen de las variables NUEVAEPS_FACTRAMED_USER y
    NUEVAEPS_FACTRAMED_PASSWORD. Si no están, se preguntan en la consola; la
    clave no se ve y no se guarda.
  - Si el portal no los acepta y la ventana está a la vista, el robot no se
    cierra: espera a que se corrijan en la ventana. Nunca reintenta solo.
  - El 19-11-2026 la primera prueba falló porque el usuario se escribió con una
    letra de más.

Comandos (PowerShell, sesión normal, sin administrador), parado en la carpeta del
robot:

    py responder_glosas_nueva_eps.py --reconocer --con-cabeza --entrar-a-mano
    py responder_glosas_nueva_eps.py --simulacro --lista "<ruta de la lista>" --con-cabeza --entrar-a-mano
    py responder_glosas_nueva_eps.py --piloto --solo HUS564579 --con-cabeza --entrar-a-mano
    py responder_glosas_nueva_eps.py --masivo --lista "<ruta de la lista>" --con-cabeza --entrar-a-mano
    py responder_glosas_nueva_eps.py --masivo --lista "<ruta de la lista>" --parte 1/3 --con-cabeza --entrar-a-mano

Lo que produce va a D:\USUARIO CARTERA\Documents\NUEVA EPS <dd-mm-aaaa>\ (G-46).
En un PC sin esa carpeta va a Documentos\NUEVA EPS <dd-mm-aaaa>\.
"""

from __future__ import annotations

import argparse
import contextlib
import getpass
import json
import logging
import os
import re
import sys
import time
import unicodedata
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

try:
    from playwright.sync_api import Error as PlaywrightError
    from playwright.sync_api import Page, sync_playwright
    from playwright.sync_api import TimeoutError as PlaywrightTimeout
except ImportError:  # el módulo se importa sin playwright: pruebas, o un PC sin instalar
    Page = object  # type: ignore[assignment,misc]
    PlaywrightError = Exception  # type: ignore[assignment,misc]
    PlaywrightTimeout = Exception  # type: ignore[assignment,misc]
    sync_playwright = None  # type: ignore[assignment]

VERSION = "19-11-2026-D"

logger = logging.getLogger("responder_nueva_eps")

# ─── El portal ───────────────────────────────────────────────────────────────

PORTAL_BASE = "https://neps.auditoriavco.com"
RUTA_LOGIN = "/cuentas/"
RUTA_BUSCADOR = "/cuentas/RespuestaIps/RespuestaGlosaIndividual"
MENU_PADRE = "Respuestas IPS"
MENU_BUSCADOR = "Respuesta Individual Glosas"
MENU_MASIVA = "Respuesta Masiva Glosas"

VAR_USUARIO = "NUEVAEPS_FACTRAMED_USER"
VAR_CLAVE = "NUEVAEPS_FACTRAMED_PASSWORD"

ARCHIVO_TEXTOS = Path(__file__).resolve().with_name("textos_respuesta_nueva_eps.json")
RAIZ_CARTERA = Path(r"D:\USUARIO CARTERA\Documents")

# Esperas, en segundos. Las pruebas las acortan.
ESPERA_LOGIN_S = 40.0
ESPERA_A_MANO_S = 300.0  # cuánto se espera a que el auditor entre a mano en la ventana
ESPERA_AVISO_S = 6.0
ESPERA_PANTALLA_S = 45.0
ESPERA_TABLA_S = 90.0
ESPERA_ITEMS_S = 120.0
ESPERA_TRAS_OPCION_S = 3.0
PAUSA_S = 0.6
INTENTOS_BUSCAR = 3  # veces que se oprime «Buscar» si el clic no se confirma y nada cambia
MAX_PAGINAS = 300
TOPE_SOSPECHOSO = 1000  # el pantallazo 7 del Word dice «de 1,000 entradas»

# Qué se haría con cada ítem.
POR_CONTESTAR = "POR_CONTESTAR"
YA_RESPONDIDO = "YA_TIENE_RESPUESTA"
NO_SE_CONTESTA = "NO_SE_CONTESTA"
SIN_REGLA = "SIN_REGLA"
BLOQUEADO = "BLOQUEADO"
REQUIERE_ID_ENTREGA = "REQUIERE_ID_ENTREGA"  # SO3701: pide el «ID de entrega» de MIPRES

# Lo que se sabe del portal por el reconocimiento del 19-11-2026 (revisar_respuesta_glosa.js):
# - «Subsanada (Glosa o devolución no aceptada)» es el valor 999 de la lista;
# - escoger 996, 998, 999 o 995 abre «Justificar respuesta»; cualquier otro valor abre
#   «Confirmar glosa», que ACEPTA la glosa: el robot nunca debe llegar ahí;
# - SO3701 pide además el «ID de entrega» de MIPRES (codigos_glosa_id_entrega).
VALOR_OPCION = "999"
TITULO_JUSTIFICAR = "Justificar respuesta"
CODIGOS_CON_ID_ENTREGA = {"SO3701"}
ESPERA_VENTANA_S = 20.0
ESPERA_GUARDADO_S = 45.0
MAX_ERRORES_SEGUIDOS = 3

# Versión D (19-11-2026): la lista vencía ese día y la C no alcanzaba.
GUARDAR_RAPIDO = "rapido"  # todo dentro de la página, con las funciones del portal
GUARDAR_VENTANA = "ventana"  # paso por paso con el ratón (versión C)
FORMAS_DE_GUARDAR = (GUARDAR_RAPIDO, GUARDAR_VENTANA)
PAUSA_RAPIDA_S = 0.2  # para mirar si los ítems de la factura ya están quietos
PAUSA_ENTRE_ITEMS_S = 0.15  # respiro para el portal entre un guardado rápido y el otro
MAX_ITEMS_PILOTO = 3
MAX_PARTES = 6
# El aviso «Confirmo lectura» salió una sola vez, al entrar (reconocimiento del 19-11).
# Ya revisado, en cada página nueva se mira una vez, sin esperarlo.
_AVISO = {"revisado": False}

# Cómo terminó cada ítem al guardar.
GUARDADO = "GUARDADO"
NO_GUARDADO = "NO_GUARDADO"
SIN_CONFIRMAR = "SIN_CONFIRMAR"  # el portal dijo que sí, pero al recargar no se ve

# Cómo quedó cada factura en el simulacro.
LEIDA = "LEIDA"
NO_ENCONTRADA = "NO_ENCONTRADA"
ERROR = "ERROR"
RESPONDIDA = "RESPONDIDA"  # todos sus ítems por contestar quedaron guardados y confirmados
PARCIAL = "PARCIAL"  # quedaron ítems sin guardar: el mismo comando los reintenta

COLUMNAS_FACTURA = {
    "FACTURA",
    "N. FACTURA",
    "N FACTURA",
    "NO. FACTURA",
    "NO FACTURA",
    "NRO FACTURA",
    "NRO. FACTURA",
    "NUM FACTURA",
    "NUMERO FACTURA",
    "NÚMERO FACTURA",
    "NUMERO_FACTURA",
    "NÚMERO DE FACTURA",
    "NUMERO DE FACTURA",
}


class ErrorDeConfiguracion(Exception):
    """Falta algo para arrancar: la lista, los textos, una opción mal dada."""


class ErrorPortal(RuntimeError):
    """El portal no hizo lo que se esperaba. El mensaje dice qué y qué hacer."""


# ─── Lo que no toca el portal: textos, lista, decisiones, informes ──────────


def _norm(valor: object) -> str:
    return re.sub(r"\s+", " ", "" if valor is None else str(valor)).strip()


def _mayus(valor: object) -> str:
    return _norm(valor).upper()


def _sin_tildes(valor: object) -> str:
    """Para comparar nombres del portal: FACTURACIÓN y FACTURACION son lo mismo."""
    texto = unicodedata.normalize("NFD", _mayus(valor))
    return "".join(c for c in texto if not unicodedata.combining(c))


@dataclass(frozen=True)
class Textos:
    opcion: str
    por_agrupador: dict[str, str]
    sin_texto: tuple[str, ...]
    prefijos: dict[str, str]
    tope: int = 500  # letras que admite «Justificación» en el portal (NE-06)

    @property
    def agrupadores(self) -> list[str]:
        return list(self.por_agrupador) + list(self.sin_texto)

    def demasiado_largos(self, tope: int | None = None) -> list[tuple[str, int]]:
        tope = self.tope if tope is None else tope
        return [(a, len(t)) for a, t in self.por_agrupador.items() if len(t) > tope]


def cargar_textos(ruta: Path = ARCHIVO_TEXTOS) -> Textos:
    """Lee los textos tal cual (NE-02). Solo las claves se pasan a mayúsculas."""
    ruta = Path(ruta)
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except FileNotFoundError as e:
        raise ErrorDeConfiguracion(
            f"No encuentro los textos de respuesta: {ruta}. Ese archivo tiene que estar "
            "en la misma carpeta del robot."
        ) from e
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise ErrorDeConfiguracion(f"El archivo de textos está dañado ({ruta}): {e}") from e
    try:
        opcion = _norm(datos["opcion_respuesta"])
        por_agrupador = {_mayus(k): v for k, v in datos["textos"].items()}
        sin_texto = tuple(_mayus(x) for x in datos["sin_texto"])
        prefijos = {_mayus(k): _mayus(v) for k, v in datos["prefijo_a_agrupador"].items()}
        tope = int(datos.get("tope_letras", 500))
    except (KeyError, AttributeError, TypeError, ValueError) as e:
        raise ErrorDeConfiguracion(f"Al archivo de textos le falta una parte ({e}): {ruta}") from e
    if not opcion:
        raise ErrorDeConfiguracion("El archivo de textos no dice qué opción escoger.")
    for agrupador, texto in por_agrupador.items():
        if not isinstance(texto, str) or not texto.strip():
            raise ErrorDeConfiguracion(f"El texto de {agrupador} está vacío.")
    choque = sorted(set(por_agrupador) & set(sin_texto))
    if choque:
        raise ErrorDeConfiguracion(f"Estos agrupadores tienen texto y a la vez no: {choque}")
    sin_destino = sorted(
        {a for a in prefijos.values() if a not in por_agrupador and a not in sin_texto}
    )
    if sin_destino:
        raise ErrorDeConfiguracion(
            f"Estos agrupadores no tienen texto ni están en «sin_texto»: {sin_destino}"
        )
    return Textos(opcion, por_agrupador, sin_texto, prefijos, tope)


RE_CODIGO = re.compile(r"\b([A-Z]{2}\d{4})\b")
RE_FACTURA = re.compile(r"(?:HUS)?\s*0*(\d{1,12})")


def codigo_de(texto: object) -> str:
    """'AU0101 - El número de días…' → 'AU0101'. Vacío si no trae código."""
    m = RE_CODIGO.search(_norm(texto))
    return m.group(1) if m else ""


def agrupador_de(codigo: str, textos: Textos) -> str | None:
    """El agrupador sale de las dos letras del código (Res. 2284 de 2023)."""
    c = _mayus(codigo)
    if not RE_CODIGO.fullmatch(c):
        return None
    return textos.prefijos.get(c[:2])


def clave_factura(valor: object) -> str | None:
    """HUS0000564579 / HUS564579 / 564579 / 564579.0 → 'HUS564579'. None si no es."""
    if valor is None or isinstance(valor, bool):
        return None
    if isinstance(valor, float):
        if not valor.is_integer():
            return None
        valor = int(valor)
    texto = _mayus(valor)
    if texto.endswith(".0") and texto[:-2].isdigit():
        texto = texto[:-2]
    m = RE_FACTURA.fullmatch(texto)
    if not m:
        return None
    numero = int(m.group(1))
    return f"HUS{numero}" if numero > 0 else None


@dataclass
class ListaFacturas:
    facturas: list[str]
    descartadas: list[str]
    repetidas: int
    origen: str


def _depurar(valores: Iterable[object], origen: str) -> ListaFacturas:
    vistas: set[str] = set()
    facturas: list[str] = []
    descartadas: list[str] = []
    repetidas = 0
    for valor in valores:
        if valor is None or _norm(valor) == "":
            continue
        clave = clave_factura(valor)
        if clave is None:
            descartadas.append(_norm(valor)[:60])
        elif clave in vistas:
            repetidas += 1
        else:
            vistas.add(clave)
            facturas.append(clave)
    return ListaFacturas(facturas, descartadas, repetidas, origen)


def facturas_de_texto(texto: str, origen: str = "la línea de comandos") -> ListaFacturas:
    return _depurar(re.split(r"[\r\n,;\t]+", texto), origen)


def _valores_de_excel(ruta: Path, hoja: str | None) -> tuple[list[object], str]:
    try:
        import openpyxl
        from openpyxl.utils import get_column_letter
    except ImportError as e:
        raise ErrorDeConfiguracion(
            "Falta openpyxl para leer el Excel: py -m pip install --user openpyxl"
        ) from e
    libro = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
    try:
        nombres = list(libro.sheetnames)
        if hoja:
            elegida = next(
                (n for n in nombres if n.strip().casefold() == hoja.strip().casefold()), ""
            )
            if not elegida:
                raise ErrorDeConfiguracion(f"El Excel no tiene la hoja «{hoja}». Tiene: {nombres}")
        else:
            elegida = nombres[0]
        filas = [list(f) for f in libro[elegida].iter_rows(values_only=True)]
    finally:
        libro.close()
    columna, fila_titulo = None, -1
    for i, fila in enumerate(filas[:15]):
        for j, valor in enumerate(fila):
            if _mayus(valor).rstrip(":") in COLUMNAS_FACTURA:
                columna, fila_titulo = j, i
                break
        if columna is not None:
            break
    como = "con el título de la columna"
    if columna is None:  # sin título: la columna donde más números de factura haya
        ancho = max((len(f) for f in filas), default=0)
        cuenta = [
            sum(1 for f in filas if j < len(f) and clave_factura(f[j]))
            for j in range(min(ancho, 12))
        ]
        columna = max(range(len(cuenta)), key=lambda j: cuenta[j]) if cuenta else 0
        como = "sin título: la de más números de factura"
    valores = [f[columna] for f in filas[fila_titulo + 1 :] if columna < len(f)]
    origen = f"{ruta.name}, hoja «{elegida}», columna {get_column_letter(columna + 1)} ({como})"
    if len(nombres) > 1 and not hoja:
        origen += (
            f". OJO: el libro tiene {len(nombres)} hojas; se leyó la primera (--hoja para otra)"
        )
    return valores, origen


def leer_lista_facturas(ruta: Path, hoja: str | None = None) -> ListaFacturas:
    """La lista de facturas que pasa el auditor (NE-03): Excel .xlsx o texto."""
    ruta = Path(ruta)
    if not ruta.is_file():
        raise ErrorDeConfiguracion(f"No encuentro la lista de facturas: {ruta}")
    sufijo = ruta.suffix.lower()
    if sufijo == ".xls":
        raise ErrorDeConfiguracion(
            "El robot lee Excel .xlsx. Abra la lista en Excel y guárdela como .xlsx."
        )
    if sufijo in (".xlsx", ".xlsm"):
        valores, origen = _valores_de_excel(ruta, hoja)
        return _depurar(valores, origen)
    crudo = ruta.read_bytes()
    try:
        texto = crudo.decode("utf-8-sig")
    except UnicodeDecodeError:
        texto = crudo.decode("latin-1")
    return facturas_de_texto(texto, ruta.name)


@dataclass
class Item:
    indice: int
    numero: str = ""
    codigo: str = ""
    texto: str = ""
    elegida: str = ""
    deshabilitado: bool = False
    item_portal: str = ""
    campo: str = ""
    valor: str = ""
    id_glosa: str = ""  # el número interno del ítem en el portal (un GUID)
    valor_glosa: str = ""  # el valor glosado tal como lo trae el portal, sin formato


@dataclass
class Decision:
    estado: str
    agrupador: str = ""
    opcion: str = ""
    texto: str = ""
    motivo: str = ""


def decidir(item: Item, textos: Textos) -> Decision:
    """Qué se le pondría al ítem. Nunca pisa lo que ya tiene respuesta."""
    elegida = _norm(item.elegida)
    agrupador = agrupador_de(item.codigo, textos) or ""
    if elegida and _mayus(elegida) != "SELECCIONE":
        return Decision(YA_RESPONDIDO, agrupador, motivo=f"ya tiene «{elegida}»: no se toca")
    if item.deshabilitado:
        return Decision(BLOQUEADO, agrupador, motivo="la lista de respuesta no deja escoger")
    if not agrupador:
        motivo = (
            f"el código {item.codigo} no es de ningún agrupador conocido"
            if item.codigo
            else "no se encontró el código de la glosa en el ítem"
        )
        return Decision(SIN_REGLA, motivo=motivo)
    if agrupador in textos.sin_texto:
        quien = "la contestan las médicas" if agrupador == "CALIDAD" else "no tiene texto"
        return Decision(NO_SE_CONTESTA, agrupador, motivo=f"{agrupador}: {quien} (NE-04)")
    if _mayus(item.codigo) in CODIGOS_CON_ID_ENTREGA:
        return Decision(
            REQUIERE_ID_ENTREGA,
            agrupador,
            motivo=f"{item.codigo}: el portal pide el «ID de entrega» de MIPRES y el robot no lo "
            "inventa (NE-07): se contesta a mano",
        )
    return Decision(POR_CONTESTAR, agrupador, textos.opcion, textos.por_agrupador[agrupador])


class Avance:
    """Lo ya hecho, para seguir donde iba si algo se corta (mandamiento 6)."""

    def __init__(self, ruta: Path, datos: dict | None = None) -> None:
        self.ruta = Path(ruta)
        self.datos: dict = datos or {"version": 1, "facturas": {}, "indice": {}}

    @classmethod
    def cargar(cls, ruta: Path) -> Avance:
        ruta = Path(ruta)
        if not ruta.is_file():
            return cls(ruta)
        try:
            datos = json.loads(ruta.read_text(encoding="utf-8"))
            if not isinstance(datos, dict) or not isinstance(datos.get("facturas"), dict):
                raise ValueError("no tiene la forma esperada")
            datos.setdefault("indice", {})
            return cls(ruta, datos)
        except (ValueError, OSError) as e:
            apartado = ruta.with_name(f"{ruta.stem}.danado-{datetime.now():%H%M%S}{ruta.suffix}")
            with contextlib.suppress(OSError):
                ruta.replace(apartado)
            logger.warning(
                f"El archivo de avance estaba dañado ({e}); lo aparté como {apartado.name} "
                "y empiezo de cero."
            )
            return cls(ruta)

    @property
    def facturas(self) -> dict:
        return self.datos["facturas"]

    @property
    def indice(self) -> dict:
        return self.datos["indice"]

    def hecha(self, factura: str) -> bool:
        return self.facturas.get(factura, {}).get("estado") == LEIDA

    def anotar(self, factura: str, registro: dict) -> None:
        self.facturas[factura] = registro
        self.guardar()

    def guardar(self) -> None:
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        temporal = self.ruta.with_name(self.ruta.name + ".tmp")
        temporal.write_text(json.dumps(self.datos, ensure_ascii=False, indent=1), encoding="utf-8")
        temporal.replace(self.ruta)


def carpeta_de_salida(hoy: datetime | None = None, raices: Iterable[Path] | None = None) -> Path:
    """D:\\USUARIO CARTERA\\Documents\\NUEVA EPS <fecha> (G-46). En otro PC, Documentos."""
    hoy = hoy or datetime.now()
    nombre = f"NUEVA EPS {hoy:%d-%m-%Y}"
    for raiz in raices if raices is not None else (RAIZ_CARTERA, Path.home() / "Documents"):
        if Path(raiz).is_dir():
            return Path(raiz) / nombre
    return Path.cwd() / nombre


def cargar_credenciales(preguntar: bool | None = None) -> tuple[str, str]:
    """De las variables de entorno. Si faltan y hay una ventana, se preguntan."""
    usuario = os.environ.get(VAR_USUARIO, "").strip()
    clave = os.environ.get(VAR_CLAVE, "").strip()
    if usuario and clave:
        return usuario, clave
    if preguntar is None:
        preguntar = bool(sys.stdin and sys.stdin.isatty())
    if preguntar:
        print(
            "\nNo encontré guardados el usuario y la clave del portal FACTRAMED.\n"
            "Escríbalos ahora. La clave no se ve al escribirla y no se guarda en ningún archivo."
        )
        try:
            if not usuario:
                usuario = input("  Usuario: ").strip()
            if not clave:
                clave = getpass.getpass("  Contraseña: ").strip()
        except (EOFError, KeyboardInterrupt):
            usuario, clave = usuario, ""
        if usuario and clave:
            return usuario, clave
    sys.stderr.write(
        "ERROR: faltan el usuario y la clave del portal FACTRAMED.\n"
        "Guárdelos una vez en PowerShell (sesión normal), cierre y vuelva a abrir la ventana:\n"
        f'    setx {VAR_USUARIO} "<usuario>"\n'
        f'    setx {VAR_CLAVE} "<contraseña>"\n'
        "O corra el robot desde RESPONDER_NUEVA_EPS.cmd, que los pregunta.\n"
    )
    sys.exit(2)


def _tapar_numeros(texto: str) -> str:
    """Los números largos (documentos, ítems) se tapan con 9 en lo que se guarda."""
    return re.sub(r"\d{6,}", lambda m: "9" * len(m.group()), texto)


def _guardar_json(ruta: Path, datos: object) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")


def cifras_del_avance(facturas: list[str], avance: Avance) -> dict[str, int]:
    cifras = {
        "facturas": len(facturas),
        "leidas": 0,
        "no_encontradas": 0,
        "con_error": 0,
        "items": 0,
        POR_CONTESTAR: 0,
        NO_SE_CONTESTA: 0,
        REQUIERE_ID_ENTREGA: 0,
        YA_RESPONDIDO: 0,
        SIN_REGLA: 0,
        BLOQUEADO: 0,
        "con_alerta": 0,
    }
    for factura in facturas:
        reg = avance.facturas.get(factura, {})
        estado = reg.get("estado")
        if estado == LEIDA:
            cifras["leidas"] += 1
            cifras[YA_RESPONDIDO] += reg.get("respondidos_portal", 0)
            if reg.get("alerta"):
                cifras["con_alerta"] += 1
            for it in reg.get("items", []):
                cifras["items"] += 1
                if it.get("decision") in cifras:
                    cifras[it["decision"]] += 1
        elif estado == ERROR:
            cifras["con_error"] += 1
        else:
            cifras["no_encontradas"] += 1
    return cifras


def escribir_plan(ruta: Path, facturas: list[str], avance: Avance, textos: Textos) -> dict:
    """El Excel del simulacro: qué se haría con cada ítem. No se sube a ninguna parte."""
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    negrita = Font(bold=True)
    relleno = PatternFill("solid", fgColor="DDEBF7")
    libro = openpyxl.Workbook()

    def hoja(nombre: str, titulos: list[str], anchos: list[int], primera: bool = False):
        ws = libro.active if primera else libro.create_sheet()
        ws.title = nombre
        ws.append(titulos)
        for celda in ws[ws.max_row]:
            celda.font, celda.fill = negrita, relleno
            celda.alignment = Alignment(wrap_text=True, vertical="top")
        for i, ancho in enumerate(anchos, start=1):
            ws.column_dimensions[get_column_letter(i)].width = ancho
        ws.freeze_panes = "A2"  # (ws.cell(...) crearía un renglón vacío)
        return ws

    resumen = hoja(
        "RESUMEN",
        [
            "Factura",
            "Estado",
            "Glosas que dice el portal",
            "Ítems leídos",
            "Por contestar",
            "No se contestan (CALIDAD / SEGUIMIENTO)",
            "Ya tenían respuesta",
            "Sin regla",
            "Bloqueados",
            "Alerta o detalle",
        ],
        [14, 14, 12, 10, 11, 16, 12, 10, 11, 70],
        primera=True,
    )
    items = hoja(
        "ITEMS",
        [
            "Factura",
            "N°",
            "Código",
            "Agrupador",
            "Qué se haría",
            "Opción",
            "Texto (completo en la hoja TEXTOS)",
            "Motivo",
            "Ítem del portal",
            "Campo",
            "Valor glosado (como lo muestra el portal)",
            "Lo que dice el ítem",
        ],
        [14, 6, 9, 22, 20, 30, 40, 40, 14, 10, 16, 90],
    )
    aparte = hoja(
        "NO_SE_CONTESTAN",
        ["Factura", "N°", "Código", "Agrupador", "Motivo", "Valor glosado", "Lo que dice el ítem"],
        [14, 6, 9, 26, 50, 16, 90],
    )
    faltantes = hoja("NO_ENCONTRADAS", ["Factura", "Estado", "Detalle"], [14, 16, 100])
    hoja_textos = hoja("TEXTOS", ["Agrupador", "Letras", "Texto (tal cual, NE-02)"], [24, 8, 140])

    for factura in facturas:
        reg = avance.facturas.get(factura)
        if not reg:
            resumen.append([factura, "SIN LEER", None, None, None, None, None, None, None, ""])
            faltantes.append([factura, "SIN LEER", "la corrida no llegó a esta factura"])
            continue
        estado = reg.get("estado", "")
        if estado != LEIDA:
            resumen.append(
                [factura, estado, None, None, None, None, None, None, None, reg.get("detalle", "")]
            )
            faltantes.append([factura, estado, reg.get("detalle", "")])
            continue
        lista = reg.get("items", [])
        cuenta = {
            e: sum(1 for it in lista if it.get("decision") == e)
            for e in (POR_CONTESTAR, NO_SE_CONTESTA, YA_RESPONDIDO, SIN_REGLA, BLOQUEADO)
        }
        resumen.append(
            [
                factura,
                estado,
                (reg.get("conteos") or {}).get("glosas"),
                len(lista),
                cuenta[POR_CONTESTAR],
                cuenta[NO_SE_CONTESTA],
                cuenta[YA_RESPONDIDO] + reg.get("respondidos_portal", 0),
                cuenta[SIN_REGLA],
                cuenta[BLOQUEADO],
                reg.get("alerta", ""),
            ]
        )
        for it in lista:
            decision = it.get("decision", "")
            agrupador = it.get("agrupador", "")
            texto = textos.por_agrupador.get(agrupador, "") if decision == POR_CONTESTAR else ""
            items.append(
                [
                    factura,
                    it.get("numero", ""),
                    it.get("codigo", ""),
                    agrupador,
                    decision,
                    textos.opcion if decision == POR_CONTESTAR else "",
                    (texto[:70] + "…") if texto else "",
                    it.get("motivo", ""),
                    it.get("item_portal", ""),
                    it.get("campo", ""),
                    it.get("valor", ""),
                    it.get("texto", "")[:500],
                ]
            )
            if decision in (NO_SE_CONTESTA, REQUIERE_ID_ENTREGA):
                aparte.append(
                    [
                        factura,
                        it.get("numero", ""),
                        it.get("codigo", ""),
                        agrupador,
                        it.get("motivo", ""),
                        it.get("valor", ""),
                        it.get("texto", "")[:500],
                    ]
                )
    for agrupador, texto in textos.por_agrupador.items():
        hoja_textos.append([agrupador, len(texto), texto])
        hoja_textos.cell(row=hoja_textos.max_row, column=3).alignment = Alignment(wrap_text=True)
    for agrupador in textos.sin_texto:
        hoja_textos.append([agrupador, 0, "(no se contesta: NE-04)"])

    cifras = cifras_del_avance(facturas, avance)
    resumen.append([])
    resumen.append(
        [
            "TOTAL",
            f"{cifras['leidas']} leídas",
            None,
            cifras["items"],
            cifras[POR_CONTESTAR],
            cifras[NO_SE_CONTESTA],
            cifras[YA_RESPONDIDO],
            cifras[SIN_REGLA],
            cifras[BLOQUEADO],
            f"{cifras['no_encontradas']} sin encontrar, {cifras['con_error']} con error",
        ]
    )
    for celda in resumen[resumen.max_row]:
        celda.font = negrita
    resumen.append([])
    resumen.append(["SIMULACRO: el robot no escribió nada en el portal."])
    resumen.append(
        [f"Opción que se escogería en cada ítem que se contesta: {textos.opcion} (NE-01)."]
    )
    resumen.append(
        [
            f"Armado el {datetime.now():%d-%m-%Y %H:%M} por responder_glosas_nueva_eps.py, "
            f"versión {VERSION}."
        ]
    )
    ruta.parent.mkdir(parents=True, exist_ok=True)
    try:
        libro.save(ruta)
    except PermissionError:  # el plan anterior quedó abierto en Excel
        otra = ruta.with_name(f"{ruta.stem}_{datetime.now():%H%M%S}{ruta.suffix}")
        logger.warning(f"{ruta.name} está abierto en Excel: guardo el plan como {otra.name}.")
        libro.save(otra)
        ruta = otra
    cifras["plan"] = str(ruta)
    return cifras


def escribir_leeme(carpeta: Path, que_es: str, lineas: list[str]) -> Path:
    ruta = carpeta / f"LEEME - {que_es} NUEVA EPS {datetime.now():%d-%m-%Y}.txt"
    carpeta.mkdir(parents=True, exist_ok=True)
    encabezado = [
        f"LEEME - {que_es} NUEVA EPS (portal FACTRAMED)",
        f"Robot: responder_glosas_nueva_eps.py, versión {VERSION}. "
        f"Hecho el {datetime.now():%d-%m-%Y a las %H:%M}.",
        "",
    ]
    ruta.write_text("\r\n".join(encabezado + lineas) + "\r\n", encoding="utf-8")
    return ruta


# ─── El navegador ───────────────────────────────────────────────────────────


def _exigir_playwright() -> None:
    if sync_playwright is None:
        sys.stderr.write(
            "ERROR: falta Playwright, el componente que maneja el navegador. Instálelo con:\n"
            "    py -m pip install --user playwright openpyxl\n"
            "    py -m playwright install chromium\n"
            "O corra RESPONDER_NUEVA_EPS.cmd, que lo instala solo.\n"
        )
        sys.exit(2)


def url_portal(ruta: str) -> str:
    return PORTAL_BASE.rstrip("/") + ruta


def _url_corta(url: str) -> str:
    p = urlparse(url)
    return (p.path + ("?…" if p.query else ""))[:200]


def _cerrada(error: BaseException) -> bool:
    texto = str(error).lower()
    return "has been closed" in texto or "target closed" in texto or "browser closed" in texto


def _primera_linea(error: BaseException) -> str:
    return (str(error).strip().splitlines() or [type(error).__name__])[0][:300]


def _evaluar(page: Page, js: str, arg: Any = None) -> Any:
    try:
        return page.evaluate(js, arg) if arg is not None else page.evaluate(js)
    except PlaywrightError as e:
        if _cerrada(e):
            raise
        logger.warning(f"   (no pude leer la pantalla: {_primera_linea(e)})")
        return None


def _esperar(
    page: Page,
    condicion: Callable[[], Any],
    segundos: float,
    aviso: str = "",
    pausa: float | None = None,
) -> Any:
    """Repite `condicion` hasta que dé algo o se acabe el tiempo. Espera con el
    navegador (wait_for_timeout), así siguen atendidos los avisos y el bloqueo."""
    pausa = PAUSA_S if pausa is None else pausa
    fin = time.monotonic() + segundos
    ultimo_aviso = time.monotonic()
    while True:
        try:
            resultado = condicion()
        except PlaywrightError as e:
            if _cerrada(e):
                raise
            resultado = None
        if resultado or time.monotonic() >= fin:
            return resultado
        if aviso and time.monotonic() - ultimo_aviso >= 15:
            logger.info(f"   … {aviso} (sigo esperando)")
            ultimo_aviso = time.monotonic()
        page.wait_for_timeout(int(pausa * 1000))


def _primer_visible(loc: Any) -> Any:
    try:
        n = loc.count()
    except PlaywrightError:
        return None
    for i in range(min(n, 60)):
        el = loc.nth(i)
        try:
            if el.is_visible():
                return el
        except PlaywrightError:
            continue  # adorno: un elemento que cambia mientras se mira se salta; si ninguno se ve, devuelve None
    return None


def _pantallazo(page: Page, carpeta: Path, nombre: str) -> Path | None:
    """Nunca tumba al robot: si la página completa no cabe, toma lo que se ve."""
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / f"{nombre}.png"
    for pagina_completa in (True, False):
        try:
            page.screenshot(path=str(ruta), full_page=pagina_completa)
            return ruta
        except PlaywrightError as e:
            if _cerrada(e):
                return None
    logger.warning(f"   (no pude tomar el pantallazo {nombre})")
    return None


def _ir(page: Page, url: str, intentos: int = 2) -> None:
    for intento in range(1, intentos + 1):
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=90000)
            return
        except PlaywrightTimeout as e:
            if intento == intentos:
                raise ErrorPortal(
                    f"El portal no cargó {_url_corta(url)} en 90 s (¿internet lento o portal "
                    "caído?). Vuelva a correr el mismo comando más tarde."
                ) from e
        except PlaywrightError as e:
            if _cerrada(e) or intento == intentos:
                raise ErrorPortal(f"No pude abrir {_url_corta(url)}: {_primera_linea(e)}") from e
        page.wait_for_timeout(3000)


class Red:
    """Anota lo que el navegador le pide al portal y, con el bloqueo puesto,
    ataja todo lo que no sea una consulta (todo lo que no sea GET)."""

    def __init__(self) -> None:
        self.peticiones: list[dict] = []
        self.bloqueadas: list[dict] = []
        self.bloqueo = False

    def al_pedir(self, req: Any) -> None:
        with contextlib.suppress(Exception):
            if req.resource_type in ("xhr", "fetch", "document", "ping", "beacon"):
                self.peticiones.append(
                    {
                        "hora": f"{datetime.now():%H:%M:%S}",
                        "metodo": req.method,
                        "url": _url_corta(req.url),
                        "tipo": req.resource_type,
                    }
                )

    def atajar(self, route: Any) -> None:
        req = route.request
        if self.bloqueo and req.method.upper() not in ("GET", "HEAD", "OPTIONS"):
            datos = ""
            with contextlib.suppress(Exception):
                datos = (req.post_data or "")[:3000]
            self.bloqueadas.append(
                {
                    "hora": f"{datetime.now():%H:%M:%S}",
                    "metodo": req.method,
                    "url": _url_corta(req.url),
                    "tipo": req.resource_type,
                    "datos": _tapar_numeros(datos),
                }
            )
            logger.warning(
                f"   BLOQUEADO: el portal quiso mandar {req.method} {_url_corta(req.url)}; "
                "no se dejó salir."
            )
            route.abort()
            return
        seguir = getattr(route, "fallback", None) or route.continue_
        seguir()


def _politica_de_avisos(registro: list[dict]) -> Callable[[Any], None]:
    """Los avisos propios del navegador. Ninguno se confirma: el robot hoy no guarda."""

    def atender(dialogo: Any) -> None:
        tipo = getattr(dialogo, "type", "")
        mensaje = _norm(getattr(dialogo, "message", ""))[:300]
        acepta = tipo in ("alert", "beforeunload")
        registro.append(
            {
                "hora": f"{datetime.now():%H:%M:%S}",
                "tipo": tipo,
                "mensaje": mensaje,
                "respuesta": "aceptar" if acepta else "cancelar",
            }
        )
        logger.info(
            f"   El portal mostró un aviso ({tipo}): «{mensaje}» → "
            + ("aceptar" if acepta else "cancelar")
        )
        with contextlib.suppress(PlaywrightError):
            dialogo.accept() if acepta else dialogo.dismiss()

    return atender


JS_HAY_SESION = r"""(menu) => {
  const vis = el => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
  if ([...document.querySelectorAll("input[type='password']")].some(vis)) return false;
  // textContent y no innerText: con el menú lateral recogido, «Respuestas IPS» no se ve
  // pero sigue en la página.
  const t = (document.body && document.body.textContent) || '';
  return t.replace(/\s+/g, ' ').toUpperCase().includes(menu.toUpperCase());
}"""

JS_AVISOS = r"""() => {
  const vis = el => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
  const sel = '.alert, .swal2-popup, .toast, .toast-message, .modal.show .modal-body, ' +
              '.validation-summary-errors, .field-validation-error, .text-danger, .noty_body';
  return [...new Set([...document.querySelectorAll(sel)].filter(vis)
    .map(e => (e.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 300)).filter(Boolean))];
}"""

JS_MARCAR_AVISOS = r"""() => {
  // Marca los carteles que ya están: un aviso igual que llegue después (el portal repite
  // «Error al guardar…» en cada ítem) se reconoce como nuevo.
  const sel = '.alert, .swal2-popup, .toast, .toast-message, .modal.show .modal-body, ' +
              '.validation-summary-errors, .field-validation-error, .text-danger, .noty_body';
  document.querySelectorAll(sel).forEach(e => e.setAttribute('data-robot-visto', '1'));
  return true;
}"""

JS_AVISOS_SIN_MARCA = r"""() => {
  const vis = el => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
  const sel = '.alert, .swal2-popup, .toast, .toast-message, .modal.show .modal-body, ' +
              '.validation-summary-errors, .field-validation-error, .text-danger, .noty_body';
  return [...new Set([...document.querySelectorAll(sel)].filter(vis)
    .filter(e => !e.hasAttribute('data-robot-visto'))
    .map(e => (e.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 300)).filter(Boolean))];
}"""

JS_HREF_MENU = r"""(texto) => {
  const norm = s => (s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/\s+/g, ' ').trim().toUpperCase();
  const a = [...document.querySelectorAll('a[href]')].find(a => norm(a.textContent) === norm(texto));
  return a ? a.href : '';
}"""

JS_MARCAR_BUSCADOR = r"""(conocidos) => {
  const norm = s => (s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/\s+/g, ' ').trim().toUpperCase();
  const objetivo = conocidos.map(norm);
  const sels = [...document.querySelectorAll('select')];
  let agr = null, cod = null;
  for (const s of sels) {
    const ops = [...s.options].map(o => norm(o.text));
    if (objetivo.filter(a => ops.includes(a)).length >= 3) { agr = s; break; }
  }
  for (const s of sels) {
    if (s === agr) continue;
    if ([...s.options].some(o => /^[A-Z]{2}\d{4}\b/.test(norm(o.text)))) { cod = s; break; }
  }
  document.querySelectorAll('select[data-robot-neps="agrupador"], select[data-robot-neps="codigo"]')
    .forEach(s => s.removeAttribute('data-robot-neps'));
  if (agr) agr.setAttribute('data-robot-neps', 'agrupador');
  if (cod) cod.setAttribute('data-robot-neps', 'codigo');
  const textos = s => s ? [...s.options].map(o => (o.text || '').replace(/\s+/g, ' ').trim()) : [];
  const elegida = s => s && s.selectedIndex >= 0 ? (s.options[s.selectedIndex].text || '').replace(/\s+/g, ' ').trim() : '';
  return {agrupador: !!agr, codigo: !!cod, opciones_agrupador: textos(agr),
          opciones_codigo: textos(cod).slice(0, 600),
          agrupador_elegido: elegida(agr), codigo_elegido: elegida(cod)};
}"""

JS_ESCOGER = r"""([marca, texto, porPrefijo]) => {
  const norm = s => (s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/\s+/g, ' ').trim().toUpperCase();
  const s = document.querySelector('select[data-robot-neps="' + marca + '"]');
  if (!s) return {ok: false, motivo: 'no encontré la lista'};
  if (s.disabled) return {ok: false, motivo: 'la lista está deshabilitada'};
  const t = norm(texto);
  const o = [...s.options].find(o => porPrefijo ? norm(o.text).startsWith(t) : norm(o.text) === t);
  if (!o) return {ok: false, motivo: 'la lista no ofrece esa opción',
                  ofrece: [...s.options].slice(0, 40).map(o => (o.text || '').trim())};
  s.selectedIndex = o.index;
  s.dispatchEvent(new Event('input', {bubbles: true}));
  s.dispatchEvent(new Event('change', {bubbles: true}));
  try { if (window.jQuery) window.jQuery(s).trigger('change.select2'); } catch (e) {}
  const quedo = s.selectedIndex >= 0 ? (s.options[s.selectedIndex].text || '').replace(/\s+/g, ' ').trim() : '';
  return {ok: norm(quedo) === norm(o.text), quedo};
}"""

JS_CAMBIOS_TABLA = r"""() => {
  if (!window.__nepsObs) {
    window.__nepsCambios = 0;
    window.__nepsObs = new MutationObserver(ms => {
      for (const m of ms) {
        const el = m.target.nodeType === 1 ? m.target : m.target.parentElement;
        if (el && el.closest && el.closest('table')) { window.__nepsCambios++; break; }
      }
    });
    window.__nepsObs.observe(document.body, {childList: true, subtree: true, characterData: true});
  }
  if (!window.__nepsMarca) window.__nepsMarca = String(Math.random()).slice(2);  // una por carga de página
  const vis = el => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
  const procesando = [...document.querySelectorAll('.dataTables_processing, .dt-processing')].some(vis);
  return {cambios: window.__nepsCambios, procesando, marca: window.__nepsMarca};
}"""

JS_CERRAR_AVISOS = r"""() => {
  // Cierra los carteles de validación («Debe seleccionar…»). Si el cartel pregunta
  // algo (trae «Cancelar»), se cancela: el robot nunca confirma nada aquí.
  const vis = el => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
  let n = 0;
  const enterado = b => /^(ok|aceptar|entendido|cerrar|continuar|×|x)$/i.test((b.innerText || b.textContent || '').trim());
  for (const p of document.querySelectorAll('.swal2-popup')) {
    if (!vis(p)) continue;
    // Con «Cancelar» se cancela. Con un solo botón, solo si es de enterado (OK, Aceptar…):
    // un «Guardar» o «Enviar» no se oprime nunca.
    const b = [...p.querySelectorAll('.swal2-cancel')].find(vis)
      || [...p.querySelectorAll('.swal2-close')].find(vis)
      || [...p.querySelectorAll('.swal2-confirm')].find(x => vis(x) && enterado(x));
    if (b) { b.click(); n++; }
  }
  for (const m of document.querySelectorAll('.modal.show')) {
    const b = [...m.querySelectorAll('[data-dismiss="modal"], [data-bs-dismiss="modal"], .btn-close, .close')].find(vis);
    if (b) { b.click(); n++; }
  }
  return n;
}"""

_JS_TABLAS = r"""
  const norm = s => (s || '').replace(/\s+/g, ' ').trim();
  const $ = window.jQuery;
  const esDT = t => { try { return !!($ && $.fn && $.fn.dataTable && $.fn.dataTable.isDataTable(t)); } catch (e) { return false; } };
  const candidatas = [...document.querySelectorAll('table')]
    .filter(t => [...t.querySelectorAll('thead th')].some(th => /factura/i.test(norm(th.textContent))));
  const tabla = candidatas.find(esDT) || candidatas.find(t => t.querySelector('tbody tr td')) || candidatas[0];
"""

JS_INFO_TABLA = (
    "() => {"
    + _JS_TABLAS
    + r"""
  const infoEl = document.querySelector('.dataTables_info, .dt-info');
  const r = {hay_tabla: !!tabla, hay_api: false, server_side: null, total: null, paginas: null,
             largo: null, ajax: null, texto_info: infoEl ? norm(infoEl.innerText) : ''};
  if (tabla && esDT(tabla)) {
    try {
      const dt = $(tabla).DataTable(); const pi = dt.page.info();
      r.hay_api = true; r.server_side = !!pi.serverSide; r.total = pi.recordsDisplay;
      r.paginas = pi.pages; r.largo = pi.length;
      const s = dt.settings()[0];
      if (s) { const a = s.ajax; r.ajax = typeof a === 'string' ? a : (a && a.url) ? a.url : (a ? '(función)' : (s.sAjaxSource || null)); }
    } catch (e) { r.error = String(e); }
  }
  return r;
}"""
)

JS_TODAS_EN_UNA = (
    "(largo) => {"
    + _JS_TABLAS
    + r"""
  if (!tabla || !esDT(tabla)) return false;
  $(tabla).DataTable().page.len(largo).draw(false);
  return true;
}"""
)

JS_SIGUIENTE_API = (
    "() => {"
    + _JS_TABLAS
    + r"""
  if (!tabla || !esDT(tabla)) return false;
  const dt = $(tabla).DataTable(); const pi = dt.page.info();
  if (pi.page >= pi.pages - 1) return false;
  dt.page('next').draw('page');
  return true;
}"""
)

JS_FILAS = r"""() => {
  const norm = s => (s || '').replace(/\s+/g, ' ').trim();
  const out = [];
  for (const t of document.querySelectorAll('table')) {
    const ths = [...t.querySelectorAll('thead th')].map(th => norm(th.textContent));
    const idx = re => ths.findIndex(h => re.test(h));
    const iFac = idx(/factura/i);
    if (iFac < 0) continue;
    const iRad = idx(/^radicado/i), iLote = idx(/lote/i), iCant = idx(/cantidad/i), iPend = idx(/pendiente/i);
    for (const tr of t.querySelectorAll('tbody tr')) {
      const tds = [...tr.children].filter(c => c.tagName === 'TD');
      if (tds.length <= iFac) continue;
      const celda = i => (i >= 0 && i < tds.length) ? norm(tds[i].innerText || tds[i].textContent) : '';
      const botones = [...tr.querySelectorAll('a, button')];
      const resp = botones.find(a => /^responder$/i.test(norm(a.innerText || a.textContent)))
        || botones.find(a => /\/Respue?staGlosa\//i.test(a.getAttribute('href') || ''));
      let href = resp && resp.href ? resp.href : '';
      if (resp && !href) {
        const oc = resp.getAttribute('onclick') || '';
        const m = oc.match(/['"]([^'"]*Respue?staGlosa[^'"]*)['"]/i);
        if (m) href = new URL(m[1], location.href).href;
      }
      out.push({factura: celda(iFac), radicado: celda(iRad), lote: celda(iLote),
                cantidad: celda(iCant), pendientes: celda(iPend), href, hay_responder: !!resp});
    }
  }
  return out;
}"""

JS_SIGUIENTE_BOTON = r"""() => {
  const vis = el => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
  const norm = s => (s || '').replace(/\s+/g, ' ').trim();
  const cands = [...document.querySelectorAll('.paginate_button.next, li.next > a, a, button')]
    .filter(el => vis(el) && /^siguiente$/i.test(norm(el.innerText || el.textContent)));
  for (const el of cands) {
    const apagado = el.disabled || /disabled/.test(el.className || '') ||
      (el.parentElement && /disabled/.test(el.parentElement.className || '')) ||
      el.getAttribute('aria-disabled') === 'true';
    if (!apagado) { el.click(); return true; }
  }
  return false;
}"""

JS_NUMERO_FACTURA = r"""() => {
  const m = ((document.body && document.body.innerText) || '').match(/N\.?\s*Factura\s*:?\s*(HUS\s*\d+)/i);
  return m ? m[1].replace(/\s+/g, '') : '';
}"""

# La página de entrada a la vista: el portal cerró la sesión (versión D).
JS_PIDE_CLAVE = r"""() => [...document.querySelectorAll("input[type='password']")]
  .some(el => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length))"""

SESION_CERRADA = (
    "El portal pide entrar otra vez: se cerró la sesión. Puede ser que alguien entró con el "
    "mismo usuario en otra ventana o en otro PC. Lo ya guardado quedó guardado: corra el mismo "
    "comando y sigue donde iba (si tenía varias ventanas, siga con una sola)."
)

JS_CONTEOS = r"""() => {
  // textContent: en el portal «Glosas (225)» está en #c-glosas, que no siempre se ve
  // (reconocimiento del 19-11-2026).
  const t = ((document.body && document.body.textContent) || '').replace(/\s+/g, ' ');
  const c = document.querySelector('#c-glosas');
  const n = (re, txt) => { const m = (txt || t).match(re); return m ? parseInt(m[1], 10) : null; };
  return {glosas: n(/Glosas\s*\((\d+)\)/i, c ? c.textContent : ''),
          encabezados: n(/Encabezados\s*\((\d+)\)/i), items: n(/[ÍI]tems\s*\((\d+)\)/i)};
}"""

JS_ITEMS = r"""(opcion) => {
  const norm = s => (s || '').replace(/\s+/g, ' ').trim();
  const clave = s => norm(s).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toUpperCase();
  const objetivo = clave(opcion);
  const sels = [...document.querySelectorAll('select')]
    .filter(s => [...s.options].some(o => clave(o.text) === objetivo));
  const RE = /\b([A-Z]{2}\d{4})\b/;
  // El texto de cada celda por separado: con textContent quedaba «1AU0101» (el número
  // del ítem pegado al código) y el código no se reconocía.
  const limpio = el => {
    const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    const partes = [];
    while (w.nextNode()) {
      const n = w.currentNode;
      if (n.parentElement && n.parentElement.closest('select, option, script, style')) continue;
      const t = (n.nodeValue || '').trim();
      if (t) partes.push(t);
    }
    return norm(partes.join(' '));
  };
  return sels.map((s, i) => {
    s.setAttribute('data-robot-neps', 'item-' + i);
    let c = s;
    while (c.parentElement && c.parentElement !== document.body) {
      const p = c.parentElement;
      if (sels.filter(x => p.contains(x)).length > 1) break;
      c = p;
    }
    let texto = limpio(c);
    let m = texto.match(RE);
    for (let h = c.previousElementSibling, k = 0; !m && h && k < 3; h = h.previousElementSibling, k++) {
      const tt = limpio(h); const mm = tt.match(RE);
      if (mm) { m = mm; texto = tt + ' ' + texto; }
    }
    const celdas = c.tagName === 'TR'
      ? [...c.children].filter(x => x.tagName === 'TD').map(td => limpio(td).slice(0, 120)) : [];
    const ult = k => celdas.length >= 4 ? celdas[celdas.length - k] : '';
    // onchange="abrirJustificacionGlosa(this, '<id>', <valor glosado>, '<código>')"
    const oc = (s.getAttribute('onchange') || '').match(
      /abrirJustificacionGlosa\(\s*this\s*,\s*'([^']*)'\s*,\s*([-0-9.eE]+)\s*,\s*'([^']*)'\s*\)/);
    return {indice: i, numero: celdas.length ? celdas[0].slice(0, 8) : '',
            codigo: (oc && oc[3]) || (m ? m[1] : ''), texto: texto.slice(0, 700),
            elegida: s.selectedIndex >= 0 ? norm(s.options[s.selectedIndex].text) : '',
            deshabilitado: !!s.disabled, item_portal: ult(3), campo: ult(2), valor: ult(1),
            id_glosa: oc ? oc[1] : '', valor_glosa: oc ? oc[2] : ''};
  });
}"""

JS_PESTANA_GLOSAS = r"""() => {
  // «2. Glosas» de la factura, nunca «Respuesta Masiva Glosas» del menú lateral.
  const vis = el => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
  const norm = s => (s || '').replace(/\s+/g, ' ').trim();
  const p = [...document.querySelectorAll("a, button, [role='tab']")].find(el => vis(el)
    && /^(\d+\.\s*)?glosas$/i.test(norm(el.innerText || el.textContent))
    && !el.closest("nav, aside, .sidebar, .main-sidebar, #menu, .menu"));
  if (!p) return false;
  p.click();
  return true;
}"""

JS_CONTAR_LISTAS = r"""(opcion) => {
  const clave = s => (s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/\s+/g, ' ').trim().toUpperCase();
  const t = clave(opcion);
  return [...document.querySelectorAll('select')].filter(s => [...s.options].some(o => clave(o.text) === t)).length;
}"""

JS_CONTAR_ITEMS = r"""(opcion) => {
  const clave = s => (s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/\s+/g, ' ').trim().toUpperCase();
  const t = clave(opcion);
  const listas = [...document.querySelectorAll('select')].filter(s => [...s.options].some(o => clave(o.text) === t)).length;
  const cajas = document.querySelectorAll('[id^="op_respuesta_glosa_"]').length;
  return Math.max(listas, cajas);
}"""

JS_RESPONDIDOS = r"""() => {
  // Los ítems que el portal ya muestra como respondidos: «Respuesta a glosa: 999 …».
  return [...document.querySelectorAll('[id^="op_respuesta_glosa_"]')].map(c => {
    const t = (c.textContent || '').replace(/\s+/g, ' ').trim();
    const m = t.match(/Respuesta a glosa:\s*(\d+)/i);
    return {id: c.id.slice('op_respuesta_glosa_'.length), respondido: !!m, codigo: m ? m[1] : ''};
  }).filter(x => x.respondido);
}"""

JS_ESCOGER_EN_ITEM = r"""([id, texto, valorEsperado]) => {
  const clave = s => (s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/\s+/g, ' ').trim().toUpperCase();
  const caja = document.getElementById('op_respuesta_glosa_' + id);
  const s = caja ? caja.querySelector('select') : null;
  if (!s) return {ok: false, motivo: caja ? 'el ítem ya no tiene la lista (¿ya respondido?)' : 'no encontré el ítem en la página'};
  if (s.disabled) return {ok: false, motivo: 'la lista está deshabilitada'};
  const o = [...s.options].find(o => clave(o.text) === clave(texto));
  if (!o) return {ok: false, motivo: 'la lista no ofrece esa opción'};
  // Otro valor abriría «Confirmar glosa», que ACEPTA la glosa: ni se escoge.
  if (valorEsperado && o.value !== valorEsperado) return {ok: false, motivo: 'la opción tiene el valor ' + o.value + ' y no ' + valorEsperado};
  s.selectedIndex = o.index;
  s.dispatchEvent(new Event('input', {bubbles: true}));
  s.dispatchEvent(new Event('change', {bubbles: true}));
  return {ok: true, valor: s.value};
}"""

JS_DEVOLVER_ITEM = r"""(id) => {
  // Vuelve la lista a «Seleccione» SIN avisarle al portal: un change con otro valor abriría
  // «Confirmar glosa».
  const caja = document.getElementById('op_respuesta_glosa_' + id);
  const s = caja ? caja.querySelector('select') : null;
  if (s) s.selectedIndex = 0;
  return !!s;
}"""

JS_VENTANA = r"""() => {
  const vis = el => !!(el && (el.offsetWidth || el.offsetHeight || el.getClientRects().length));
  const m = document.getElementById('modal_xlarge');
  if (!m || !vis(m)) return {visible: false};
  const t = m.querySelector('.modal-title');
  const area = m.querySelector('textarea#justifi_respuesta');
  const valor = m.querySelector('#valor_justificado');
  const boton = [...m.querySelectorAll("button[type='submit']")].find(vis);
  const tope = area ? (area.maxLength > 0 ? area.maxLength : parseInt(area.getAttribute('maxlength') || '0', 10) || 0) : 0;
  return {visible: true, titulo: t ? (t.textContent || '').replace(/\s+/g, ' ').trim() : '',
          hay_texto: !!area, tope, hay_valor: !!valor, valor_max: valor ? valor.getAttribute('max') : null,
          boton: boton ? (boton.textContent || '').replace(/\s+/g, ' ').trim() : '',
          id_entrega: !!m.querySelector('#id_entrega')};
}"""

JS_CERRAR_VENTANA = r"""() => {
  const m = document.getElementById('modal_xlarge');
  if (!m) return false;
  const b = m.querySelector('.btn-close, [data-bs-dismiss="modal"], [data-dismiss="modal"]');
  if (b) { b.click(); return true; }
  try { if (window.jQuery) { window.jQuery(m).modal('hide'); return true; } } catch (e) {}
  m.style.display = 'none';
  return true;
}"""

JS_ESTADO_ITEM = r"""(id) => {
  const caja = document.getElementById('op_respuesta_glosa_' + id);
  if (!caja) return {existe: false, respondido: false};
  const t = (caja.textContent || '').replace(/\s+/g, ' ').trim();
  return {existe: true, respondido: /Respuesta a glosa:/i.test(t), texto: t.slice(0, 200)};
}"""

# Versión D. Lo mismo que hace una persona, pero dentro de la página y sin animaciones:
# 1. escoge «Subsanada…» (solo si es el valor 999) y avisa el cambio de la lista: el
#    portal corre abrirJustificacionGlosa(...) y arma «Justificar respuesta»;
# 2. revisa la ventana (título, sin «ID de entrega», campos, tope) y la llena;
# 3. la envía con requestSubmit(), igual que el botón «Guardar»: pasa por la validación
#    del formulario y por su onsubmit (guardarRespuestaGlosa del portal);
# 4. espera a que el ítem diga «Respuesta a glosa: …». Un error se reconoce por el aviso
#    nuevo o porque la respuesta del portal llegó y el ítem no cambió (el portal puede no
#    repetir un aviso igual). Esto último se mira en los tiempos de carga de la página,
#    sin tocar nada del portal.
JS_GUARDAR_RAPIDO = r"""async ([id, opcion, valorEsperado, texto, valor, titulo, esperaMs]) => {
  const norm = s => (s || '').replace(/\s+/g, ' ').trim();
  const clave = s => norm(s).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toUpperCase();
  const dormir = ms => new Promise(r => setTimeout(r, ms));
  const caja = document.getElementById('op_respuesta_glosa_' + id);
  const s = caja ? caja.querySelector('select') : null;
  if (!s) return {paso: 'lista', motivo: caja ? 'el ítem ya no tiene la lista (¿ya respondido?)' : 'no encontré el ítem en la página'};
  if (s.disabled) return {paso: 'lista', motivo: 'la lista está deshabilitada'};
  const o = [...s.options].find(x => clave(x.text) === clave(opcion));
  if (!o) return {paso: 'lista', motivo: 'la lista no ofrece esa opción'};
  // Otro valor abriría «Confirmar glosa», que ACEPTA la glosa: ni se escoge.
  if (o.value !== valorEsperado) return {paso: 'lista', motivo: 'la opción tiene el valor ' + o.value + ' y no ' + valorEsperado};
  const m = document.getElementById('modal_xlarge');
  if (!m) return {paso: 'lista', motivo: 'la página no trae la ventana de la respuesta (modal_xlarge)'};
  const SEL = '.alert, .swal2-popup, .toast, .toast-message, .validation-summary-errors, .field-validation-error, .noty_body';
  const antes = new Set(document.querySelectorAll(SEL));
  s.selectedIndex = o.index;
  s.dispatchEvent(new Event('input', {bubbles: true}));
  s.dispatchEvent(new Event('change', {bubbles: true}));
  const t0 = Date.now();
  const tituloDe = () => { const t = m.querySelector('.modal-title'); return t ? norm(t.textContent) : ''; };
  while (Date.now() - t0 < 5000 && !m.querySelector('textarea#justifi_respuesta') && !tituloDe()) await dormir(50);
  const visto = tituloDe();
  if (clave(visto) !== clave(titulo)) return {paso: 'ventana', titulo: visto, motivo: visto ? 'se abrió «' + visto + '»' : 'no se abrió la ventana «' + titulo + '»'};
  if (m.querySelector('#id_entrega')) return {paso: 'ventana', titulo: visto, id_entrega: true, motivo: 'la ventana pide el «ID de entrega» de MIPRES (NE-07)'};
  const area = m.querySelector('textarea#justifi_respuesta');
  const campo = m.querySelector('#valor_justificado');
  const form = (area && area.form) || m.querySelector('form');
  if (!area || !campo || !form) return {paso: 'ventana', titulo: visto, motivo: 'la ventana no trae el campo «Justificación», el del valor o su formulario'};
  const tope = area.maxLength > 0 ? area.maxLength : (parseInt(area.getAttribute('maxlength') || '0', 10) || 0);
  if (tope && texto.length > tope) return {paso: 'ventana', titulo: visto, motivo: 'el campo admite ' + tope + ' letras y el texto tiene ' + texto.length + ': no se recorta'};
  area.value = texto;
  area.dispatchEvent(new Event('input', {bubbles: true}));
  campo.value = valor;
  campo.dispatchEvent(new Event('input', {bubbles: true}));
  if (area.value !== texto) return {paso: 'ventana', titulo: visto, motivo: 'el campo no quedó con el texto completo'};
  if (!(Math.abs(parseFloat(campo.value) - parseFloat(valor)) < 0.005)) return {paso: 'ventana', titulo: visto, motivo: 'el valor justificado no quedó en ' + valor};
  if (!form.checkValidity()) {
    const malo = [...form.elements].find(e => e.willValidate && !e.checkValidity());
    return {paso: 'ventana', titulo: visto, motivo: 'el formulario no pasa la validación del portal' + (malo ? ' (' + (malo.id || malo.name || malo.type) + ': ' + malo.validationMessage + ')' : '')};
  }
  const RUTA = '/Auditoria/GuardarRespuestaGlosa';
  const llegadas = () => performance.getEntriesByType('resource').filter(e => e.name.includes(RUTA));
  try { performance.clearResourceTimings(); } catch (e) {}
  const t1 = Date.now();
  if (typeof form.requestSubmit === 'function') form.requestSubmit();
  else { const b = form.querySelector("button[type='submit']"); if (b) b.click(); }
  let llego = 0;
  while (Date.now() - t1 < esperaMs) {
    await dormir(50);
    const mm = norm(caja.textContent).match(/Respuesta a glosa:\s*(\d+)/i);
    if (mm) {
      // Con la sesión cerrada, el portal desvía el guardado a la página de entrada y su
      // página igual pinta «Respuesta a glosa»: eso no es un guardado.
      const ultima = llegadas().pop();
      if (ultima && ultima.redirectEnd > 0) return {paso: 'guardado', ok: false, redirigido: true, ms: Date.now() - t1,
        motivo: 'el portal desvió el guardado a otra página (¿se cerró la sesión?)'};
      return {paso: 'guardado', ok: true, codigo: mm[1], ms: Date.now() - t1};
    }
    const nuevos = [...document.querySelectorAll(SEL)].filter(x => !antes.has(x)).map(x => norm(x.textContent)).filter(Boolean);
    const malo = nuevos.find(x => /error|no se pudo|fall/i.test(x));
    if (malo) return {paso: 'guardado', ok: false, error: malo.slice(0, 300), ms: Date.now() - t1};
    const r = llegadas();
    if (r.length && !llego) llego = Date.now();
    if (llego && Date.now() - llego > 3000) {
      const estado = r[r.length - 1].responseStatus || 0;
      return {paso: 'guardado', ok: false, sin_cambio: true, estado: estado, ms: Date.now() - t1,
              motivo: 'el portal contestó' + (estado ? ' (estado ' + estado + ')' : '') + ' y el ítem no quedó respondido'};
    }
  }
  return {paso: 'guardado', ok: false, sin_confirmar: true, motivo: 'el portal no confirmó en ' + Math.round(esperaMs / 1000) + ' s'};
}"""

JS_CAMPOS_DEL_ITEM = r"""(marca) => {
  const vis = el => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
  const s = document.querySelector('select[data-robot-neps="' + marca + '"]');
  if (!s) return {campos: [], botones: []};
  const todos = [...document.querySelectorAll('select[data-robot-neps^="item-"]')];
  let c = s;
  while (c.parentElement && c.parentElement !== document.body) {
    const p = c.parentElement;
    if (todos.filter(x => p.contains(x)).length > 1) break;
    c = p;
  }
  const firma = el => [el.tagName.toLowerCase(), el.id, el.getAttribute('name') || '', String(el.className || '')].join('|');
  const campos = [...c.querySelectorAll('textarea, input:not([type=hidden]):not([type=checkbox]):not([type=radio]):not([type=button]):not([type=submit]), [contenteditable="true"]')]
    .filter(vis).map((el, k) => {
      el.setAttribute('data-robot-neps-campo', marca + '-' + k);
      return {firma: firma(el), marca: marca + '-' + k, tag: el.tagName.toLowerCase(), id: el.id || '',
              name: el.getAttribute('name') || '', clase: String(el.className || '').slice(0, 120),
              maxlength: el.getAttribute('maxlength') || '', placeholder: (el.getAttribute('placeholder') || '').slice(0, 120),
              largo_valor: (el.value || el.textContent || '').length};
    });
  const botones = [...c.querySelectorAll('button, input[type=button], input[type=submit], a.btn')]
    .filter(vis).map(b => ({firma: firma(b), texto: (b.innerText || b.value || '').replace(/\s+/g, ' ').trim().slice(0, 80),
      deshabilitado: !!b.disabled, id: b.id || '', clase: String(b.className || '').slice(0, 120),
      onclick: (b.getAttribute('onclick') || '').slice(0, 200)}));
  return {campos, botones};
}"""

JS_ESTRUCTURA = r"""() => {
  const vis = el => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
  const corto = (s, n) => (s || '').replace(/\s+/g, ' ').trim().slice(0, n);
  const ATR = /^(id|name|class|type|maxlength|placeholder|onclick|onchange|onsubmit|href|action|method|disabled|readonly|required|for|role|target|form|aria-label|title|data-[\w-]+)$/i;
  const LARGOS = /^(onclick|onchange|onsubmit|href|action)$/i;
  const attrs = el => { const o = {}; for (const a of el.attributes) if (ATR.test(a.name)) o[a.name] = corto(a.value, LARGOS.test(a.name) ? 300 : 120); return o; };
  const ruta = el => { const p = []; for (let e = el, i = 0; e && e !== document.body && i < 6; i++, e = e.parentElement) {
    let s = e.tagName.toLowerCase(); if (e.id) s += '#' + e.id;
    const c = typeof e.className === 'string' ? e.className.trim().split(/\s+/).filter(Boolean).slice(0, 3) : [];
    if (c.length) s += '.' + c.join('.'); p.unshift(s); } return p.join(' > '); };
  const agrupar = (lista, clave) => { const g = new Map(); for (const x of lista) { const k = clave(x);
    if (!g.has(k)) g.set(k, {veces: 0, ejemplos: []}); const v = g.get(k); v.veces++; if (v.ejemplos.length < 2) v.ejemplos.push(x); }
    return [...g.values()]; };
  const $ = window.jQuery;
  const botones = [...document.querySelectorAll('button, input[type=button], input[type=submit], a.btn, [role=button]')]
    .map(el => ({texto: corto(el.innerText || el.value, 80), visible: vis(el), deshabilitado: !!el.disabled, attrs: attrs(el), ruta: ruta(el)}));
  const listas = [...document.querySelectorAll('select')].map(s => ({attrs: attrs(s), visible: vis(s), deshabilitado: !!s.disabled,
    n_opciones: s.options.length, opciones: [...s.options].slice(0, 60).map(o => corto(o.text, 110)),
    elegida: s.selectedIndex >= 0 ? corto(s.options[s.selectedIndex].text, 110) : '', ruta: ruta(s)}));
  const campos = [...document.querySelectorAll('textarea, input:not([type=hidden]):not([type=button]):not([type=submit]), [contenteditable=true]')]
    .map(el => ({tag: el.tagName.toLowerCase(), attrs: attrs(el), visible: vis(el), largo_valor: (el.value || '').length, ruta: ruta(el)}));
  const formularios = [...document.querySelectorAll('form')].map(f => ({attrs: attrs(f), n_campos: f.elements.length,
    ocultos: [...f.querySelectorAll('input[type=hidden]')].map(i => i.name || i.id).slice(0, 30)}));
  const enlaces = [...document.querySelectorAll('a[href]')].map(a => ({texto: corto(a.textContent, 70),
    href: corto(a.getAttribute('href'), 200), target: a.getAttribute('target') || ''})).filter(a => a.texto).slice(0, 400);
  return {url: location.pathname, titulo: document.title,
          botones: agrupar(botones, b => b.texto + '|' + (b.attrs.class || '')),
          listas: agrupar(listas, l => l.opciones.join('|')),
          campos: agrupar(campos, c => [c.tag, c.attrs.type || '', c.attrs.class || '', c.attrs.name || ''].join('|')),
          formularios, enlaces,
          librerias: {jquery: !!$, datatables: !!($ && $.fn && $.fn.dataTable), select2: !!($ && $.fn && $.fn.select2),
                      sweetalert: !!(window.Swal || window.swal), toastr: !!window.toastr}};
}"""

JS_ESQUELETO = r"""() => {
  const tapar = t => t.replace(/\b([A-Z]{2}\d{4})\b|[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]|\d/g, (m, cod) => cod ? cod : (/\d/.test(m) ? '9' : 'x'));
  const copia = document.documentElement.cloneNode(true);
  copia.querySelectorAll('script').forEach(s => { if (!s.getAttribute('src')) s.textContent = '/* código quitado: ver scripts_*.txt */'; });
  copia.querySelectorAll('style').forEach(s => { s.textContent = ''; });
  copia.querySelectorAll('input[type=hidden]').forEach(i => i.setAttribute('value', '(oculto)'));
  copia.querySelectorAll('input:not([type=hidden]), textarea').forEach(i => { if (i.getAttribute('value')) i.setAttribute('value', '(valor)'); if (i.tagName === 'TEXTAREA') i.textContent = ''; });
  for (const el of copia.querySelectorAll('*')) {
    for (const a of [...el.attributes]) {
      let v = a.value.replace(/\d{6,}/g, m => '9'.repeat(m.length));
      if ((a.name === 'title' || a.name.startsWith('data-')) && v.length > 40) v = tapar(v);
      if (v !== a.value) el.setAttribute(a.name, v);
    }
  }
  const UI = 'button, option, label, th, h1, h2, h3, h4, h5, h6, legend, a, .nav-link, .badge, .btn';
  const w = document.createTreeWalker(copia, NodeFilter.SHOW_TEXT);
  const nodos = []; while (w.nextNode()) nodos.push(w.currentNode);
  for (const n of nodos) {
    const p = n.parentElement; const t = n.nodeValue || '';
    if (!p || !t.trim() || p.closest('script, style')) continue;
    if (p.closest(UI) && t.trim().length <= 60) continue;
    n.nodeValue = tapar(t);
  }
  return '<!doctype html>\n<!-- Esqueleto de la pantalla: el texto libre va tapado (letras = x, números = 9). -->\n' + copia.outerHTML;
}"""

JS_SCRIPTS = r"""async () => {
  const PAL = /(url\s*:|\$\.ajax|\$\.post|\.ajax\(|fetch\(|axios|\.submit\(|guardar|enviar|grabar|respuesta|glosa|swal|sweetalert|confirm\(|toastr|location\.href|window\.open|formdata|antiforgery|requestverificationtoken)/ig;
  const LIBS = /(jquery|bootstrap|datatables|select2|sweetalert|moment|popper|fontawesome|toastr|chart|apexcharts|feather|scrollbar|waves|simplebar|metismenu|lodash|signalr|knockout|vue|react|angular|kendo|telerik|gtag|googletagmanager|analytics)/i;
  const recortes = (texto, tope) => { const out = []; let m; PAL.lastIndex = 0;
    while ((m = PAL.exec(texto)) && out.length < tope) { const a = Math.max(0, m.index - 160), b = Math.min(texto.length, m.index + 220);
      out.push(texto.slice(a, b).replace(/\s+/g, ' ')); PAL.lastIndex = b; } return out; };
  const res = {externos: [], internos: []};
  for (const s of [...document.querySelectorAll('script')]) {
    const src = s.getAttribute('src');
    if (src) {
      const u = new URL(src, location.href);
      const propio = u.origin === location.origin && !LIBS.test(u.pathname);
      const item = {src: u.pathname, propio, recortes: []};
      if (propio) { try { const r = await fetch(u.href, {credentials: 'same-origin'}); const t = await r.text();
        item.largo = t.length; item.recortes = recortes(t.slice(0, 3000000), 300); } catch (e) { item.error = String(e); } }
      res.externos.push(item);
    } else if ((s.textContent || '').trim()) {
      res.internos.push({largo: s.textContent.length, recortes: recortes(s.textContent, 300)});
    }
  }
  return res;
}"""


def _texto_de_scripts(datos: dict) -> str:
    lineas = [
        "Pedazos del código de la página donde aparecen palabras como guardar, enviar,",
        "url, ajax o respuesta. Sirven para ver cómo guarda el portal. Los números",
        "largos van tapados con 9.",
        "",
    ]
    for item in datos.get("externos", []):
        lineas.append(
            f"== {item.get('src')} ({'de la página' if item.get('propio') else 'librería'})"
        )
        lineas.extend(f"   … {_tapar_numeros(r)} …" for r in item.get("recortes", []))
        if item.get("error"):
            lineas.append(f"   (no se pudo leer: {item['error']})")
    for n, item in enumerate(datos.get("internos", []), start=1):
        lineas.append(f"== código dentro de la página #{n} ({item.get('largo')} letras)")
        lineas.extend(f"   … {_tapar_numeros(r)} …" for r in item.get("recortes", []))
    return "\n".join(lineas) + "\n"


def volcar_pantalla(page: Page, carpeta: Path, nombre: str) -> dict:
    """Pantallazo, estructura, esqueleto y pedazos de código de la pantalla actual."""
    _pantallazo(page, carpeta, nombre)
    estructura = _evaluar(page, JS_ESTRUCTURA) or {}
    _guardar_json(carpeta / f"estructura_{nombre}.json", estructura)
    esqueleto = _evaluar(page, JS_ESQUELETO)
    if esqueleto:
        (carpeta / f"esqueleto_{nombre}.html").write_text(esqueleto, encoding="utf-8")
    scripts = _evaluar(page, JS_SCRIPTS)
    if scripts:
        (carpeta / f"scripts_{nombre}.txt").write_text(_texto_de_scripts(scripts), encoding="utf-8")
    return estructura


def avisos_visibles(page: Page) -> list[str]:
    """Los carteles y alertas que se ven ahora (cada uno una vez)."""
    return list(_evaluar(page, JS_AVISOS) or [])


def _avisos_nuevos(antes: list[str], ahora: list[str]) -> str:
    return " | ".join(a for a in ahora if a not in antes)


def hay_sesion(page: Page) -> bool:
    try:
        return bool(page.evaluate(JS_HAY_SESION, MENU_PADRE))
    except PlaywrightError as e:
        if _cerrada(e):
            raise
        return False


def _aviso_de_la_entrada(page: Page) -> str:
    """Lo que contestó el portal a la entrada, sin el cartel amarillo de los RIPS,
    que siempre está en esa página (19-11-2026, primera corrida en el otro PC)."""
    avisos = avisos_visibles(page)
    propios = [
        a
        for a in avisos
        if re.search(r"usuario|contrase|clave|inv[aá]lid|incorrect|inactiv|bloque", a, re.I)
    ]
    # El cartel trae «Estimado prestador…»: si un aviso lo trae pegado, se deja la cola.
    limpios = [re.split(r"Estimado prestador", a)[0].strip() or a for a in propios]
    return " | ".join(limpios or avisos)


def esperar_entrada_a_mano(page: Page, segundos: float | None = None) -> bool:
    """El auditor escribe (o pega) el usuario y la clave en la ventana del robot y
    oprime «Ingresar». El robot solo mira, y sigue cuando ya está adentro."""
    segundos = ESPERA_A_MANO_S if segundos is None else segundos
    logger.info(
        f"   Entre usted al portal en la ventana del navegador: escriba el usuario y la clave y "
        f"oprima «Ingresar». Lo espero hasta {int(segundos // 60) or 1} minuto(s)."
    )
    with contextlib.suppress(PlaywrightError):
        page.bring_to_front()
    adentro = _esperar(
        page, lambda: hay_sesion(page), segundos, "esperando que usted entre al portal"
    )
    if adentro:
        logger.info("   Adentro.")
    return bool(adentro)


def _oprimir_ingresar(boton: Any, campo_clave: Any) -> bool:
    """Oprime «Ingresar» (o Enter en la clave, si no hay botón). Devuelve si el navegador
    confirmó el clic a tiempo.

    Si no lo confirma, no se oprime otra vez: el clic llega apenas el navegador se
    desocupa, y quien llama espera la sesión como siempre. El 17-12-2026, con el equipo muy
    cargado, Playwright se rindió esperando el clic («Timeout … performing click action») y
    el robot se cayó antes de mirar si había entrado, como con «Buscar» el 14-12 (G-74).
    Volver a oprimir sería un segundo intento con la misma clave, y el robot no reintenta
    la entrada, para no bloquear la cuenta."""
    try:
        if boton is not None:
            boton.click(no_wait_after=True)
        else:
            campo_clave.press("Enter")
        return True
    except PlaywrightTimeout:
        logger.warning(
            "   El navegador no confirmó a tiempo el clic en «Ingresar». No lo oprimo otra vez: "
            "miro si el portal me deja entrar …"
        )
        return False


def iniciar_sesion(
    page: Page,
    usuario: str = "",
    clave: str = "",
    a_mano: bool = False,
    puede_esperar: bool = False,
) -> None:
    """Entra al portal. Con `a_mano` no escribe nada: espera a que el auditor entre en la
    ventana. Con `puede_esperar` (ventana a la vista), si el usuario o la clave no sirven,
    no se cierra: espera a que el auditor los corrija ahí mismo."""
    logger.info("Entrando al portal FACTRAMED …")
    _ir(page, url_portal(RUTA_LOGIN))
    if _esperar(page, lambda: hay_sesion(page), 2):
        logger.info("   Ya había una sesión abierta.")
        return
    if a_mano:
        if not esperar_entrada_a_mano(page):
            raise ErrorPortal(
                "No se entró al portal en la ventana del navegador a tiempo. Vuelva a correr el "
                "robot y entre con su usuario y su clave."
            )
        return
    campo_usuario = _esperar(
        page,
        lambda: _primer_visible(
            page.locator("input[type='text'], input[type='email'], input:not([type])")
        ),
        ESPERA_PANTALLA_S,
        "esperando la página de entrada",
    )
    campo_clave = _primer_visible(page.locator("input[type='password']"))
    if not campo_usuario or not campo_clave:
        raise ErrorPortal(
            "No encontré los campos «Usuario» y «Contraseña» en la página de entrada."
        )
    campo_usuario.fill(usuario)
    campo_clave.fill(clave)
    boton = _primer_visible(
        page.locator("button:has-text('Ingresar'), input[type='submit'], button[type='submit']")
    )
    confirmado = _oprimir_ingresar(boton, campo_clave)
    if not _esperar(
        page, lambda: hay_sesion(page), ESPERA_LOGIN_S, "esperando que el portal deje entrar"
    ):
        aviso = _aviso_de_la_entrada(page)
        dijo = f" Dijo: «{aviso}»." if aviso else ""
        if not confirmado:
            dijo += " Antes, el navegador no había confirmado el clic en «Ingresar»."
        if puede_esperar:
            logger.warning(f"El portal no dejó entrar con ese usuario y clave.{dijo}")
            logger.warning(
                "   El robot no vuelve a intentar solo, para no bloquear la cuenta: corríjalos "
                "usted en la ventana."
            )
            if esperar_entrada_a_mano(page):
                return
        raise ErrorPortal(
            f"El portal no dejó entrar con ese usuario y clave.{dijo} Revise el usuario y la "
            "clave; el robot no reintenta para no bloquear la cuenta."
        )
    logger.info("   Adentro.")


def atender_aviso(page: Page, segundos: float | None = None) -> bool:
    """El cartel «Estimado prestador…» de la casilla «Confirmo lectura» y el botón
    «Aceptar» (pantallazo 2 del Word). Devuelve True si salió y lo cerró."""

    def etiqueta() -> Any:
        return _primer_visible(page.get_by_text("Confirmo lectura", exact=False))

    segundos = ESPERA_AVISO_S if segundos is None else segundos
    visto = _esperar(page, etiqueta, segundos) if segundos > 0 else etiqueta()
    if not visto:
        return False
    ambito = (
        _primer_visible(
            page.locator(
                ".modal:has-text('Confirmo lectura'), [role='dialog']:has-text('Confirmo lectura'), "
                ".swal2-popup:has-text('Confirmo lectura')"
            )
        )
        or page
    )
    casilla = _primer_visible(ambito.locator("input[type='checkbox']"))
    try:
        if casilla is not None:
            if not casilla.is_checked():
                casilla.check()
        else:
            visto.click()
    except PlaywrightError:
        visto.click()
    boton = _primer_visible(
        ambito.locator(
            "button:has-text('Aceptar'), input[type='button'][value*='Aceptar' i], a:has-text('Aceptar')"
        )
    )
    if boton is None:
        raise ErrorPortal("Salió el aviso «Confirmo lectura», pero no encontré su botón «Aceptar».")
    _esperar(page, boton.is_enabled, 5)
    boton.click()
    cerrado = _esperar(page, lambda: etiqueta() is None, 8)
    logger.info(
        "   Aviso «Confirmo lectura» atendido."
        if cerrado
        else "   OJO: el aviso «Confirmo lectura» sigue a la vista."
    )
    return bool(cerrado)


def _aviso_de_pagina(page: Page, segundos: float) -> bool:
    """En cada factura. Revisado ya el aviso al entrar, se mira una vez sin esperarlo:
    esperarlo costaba 1,5 s por página, dos veces por factura (versión D)."""
    return atender_aviso(page, 0 if _AVISO["revisado"] else segundos)


def marcar_buscador(page: Page, textos: Textos) -> dict:
    return _evaluar(page, JS_MARCAR_BUSCADOR, textos.agrupadores) or {}


def ir_al_buscador(page: Page, textos: Textos) -> None:
    """Por el enlace del menú «Respuesta Individual Glosas», como lo hace una persona."""
    href = _evaluar(page, JS_HREF_MENU, MENU_BUSCADOR) or url_portal(RUTA_BUSCADOR)
    _ir(page, href)
    atender_aviso(page, 2)
    if not _esperar(
        page,
        lambda: marcar_buscador(page, textos).get("agrupador"),
        ESPERA_PANTALLA_S,
        "esperando el buscador",
    ):
        raise ErrorPortal(
            "No abrió el buscador «Respuesta Individual a Glosas»: no aparece la lista «Agrupador»."
        )


def _escoger(page: Page, marca: str, texto: str, por_prefijo: bool = False) -> dict:
    return _evaluar(page, JS_ESCOGER, [marca, texto, por_prefijo]) or {
        "ok": False,
        "motivo": "sin respuesta",
    }


def _estado_tabla(page: Page) -> dict:
    return _evaluar(page, JS_CAMBIOS_TABLA) or {"cambios": 0, "procesando": False, "marca": ""}


def _tabla_cambio(antes: dict, ahora: dict) -> bool:
    """La tabla se movió desde `antes`, o la página entera se recargó (búsqueda por
    formulario: el contador vuelve a empezar, pero la marca de la página cambia)."""
    return ahora.get("marca") != antes.get("marca") or ahora.get("cambios", 0) > antes.get(
        "cambios", 0
    )


def _esperar_quieta(page: Page, segundos: float = 20) -> None:
    """Hasta que la tabla deje de cambiar (tres lecturas iguales) y no diga «Procesando»."""
    lecturas: list[int] = []

    def quieta() -> bool:
        estado = _estado_tabla(page)
        lecturas.append(-1 if estado["procesando"] else estado["cambios"])
        ultimas = lecturas[-3:]
        return len(ultimas) == 3 and ultimas[0] >= 0 and len(set(ultimas)) == 1

    _esperar(page, quieta, segundos)


def _esperar_cambio(
    page: Page, antes: dict, avisos_antes: list[str], segundos: float, aviso: str
) -> bool:
    """Hasta que la tabla cambie o salga un aviso NUEVO. El cartel amarillo fijo de
    arriba («Recuerde que FACTRAMED…») no cuenta: ya estaba antes."""

    def cambio() -> bool:
        if _tabla_cambio(antes, _estado_tabla(page)):
            return True
        return bool(_avisos_nuevos(avisos_antes, avisos_visibles(page)))

    return bool(_esperar(page, cambio, segundos, aviso))


def codigos_del_agrupador(page: Page, textos: Textos, agrupador: str) -> list[str]:
    """Los códigos que ofrece la lista «Codigo» para ese agrupador (cargan después)."""

    objetivo = _sin_tildes(agrupador)

    def listos() -> list[str]:
        opciones = marcar_buscador(page, textos).get("opciones_codigo") or []
        codigos = [codigo_de(o) for o in opciones if codigo_de(o)]
        propios = [c for c in codigos if _sin_tildes(agrupador_de(c, textos) or "") == objetivo]
        # Mientras el portal recarga la lista quedan los códigos del agrupador anterior.
        return codigos if codigos and len(propios) >= 0.8 * len(codigos) else []

    return _esperar(page, listos, 20) or []


@dataclass
class Busqueda:
    agrupador: str
    codigo: str
    filas: list[dict]
    aviso: str
    info: dict

    @property
    def posible_tope(self) -> bool:
        total = self.info.get("total") or len(self.filas)
        return total >= TOPE_SOSPECHOSO


def leer_todas_las_filas(page: Page) -> tuple[list[dict], dict]:
    """Todas las filas de la tabla de resultados, no solo la primera página."""
    info = _evaluar(page, JS_INFO_TABLA) or {}
    filas: dict[tuple, dict] = {}

    def juntar() -> int:
        antes = len(filas)
        for fila in _evaluar(page, JS_FILAS) or []:
            filas.setdefault((fila.get("factura"), fila.get("href")), fila)
        return len(filas) - antes

    if info.get("hay_api") and not info.get("server_side"):
        info["modo"] = "la tabla trae todo: se mostró en una sola página"
        _evaluar(page, JS_TODAS_EN_UNA, -1)
        _esperar_quieta(page)
        juntar()
    elif info.get("hay_api"):
        info["modo"] = "el servidor pagina: se leyó página por página, de a 100"
        antes, avisos_antes = _estado_tabla(page), avisos_visibles(page)
        _evaluar(page, JS_TODAS_EN_UNA, 100)
        _esperar_cambio(page, antes, avisos_antes, ESPERA_TABLA_S, "esperando la tabla")
        _esperar_quieta(page)
        for _ in range(MAX_PAGINAS):
            juntar()
            antes, avisos_antes = _estado_tabla(page), avisos_visibles(page)
            if not _evaluar(page, JS_SIGUIENTE_API):
                break
            _esperar_cambio(
                page, antes, avisos_antes, ESPERA_TABLA_S, "esperando la página siguiente"
            )
            _esperar_quieta(page)
    else:
        info["modo"] = "página por página, con el botón «Siguiente»"
        for _ in range(MAX_PAGINAS):
            juntar()
            antes, avisos_antes = _estado_tabla(page), avisos_visibles(page)
            if not _evaluar(page, JS_SIGUIENTE_BOTON):
                break
            if not _esperar_cambio(
                page, antes, avisos_antes, ESPERA_TABLA_S, "esperando la página siguiente"
            ):
                break
            _esperar_quieta(page)
    return list(filas.values()), info


def _oprimir_buscar(page: Page, boton: Any, antes: dict, avisos_antes: list[str], que: str) -> None:
    """Oprime «Buscar». Si el navegador no confirma el clic a tiempo, mira si la búsqueda
    corrió y solo la vuelve a oprimir si no corrió.
    El 14-12-2026, con el equipo muy cargado, Playwright se rindió esperando el clic
    («Timeout … performing click action») y el robot se cayó, aunque el clic sí llega:
    la búsqueda corre apenas el navegador se desocupa."""
    for intento in range(1, INTENTOS_BUSCAR + 1):
        try:
            boton.click()
            return
        except PlaywrightTimeout as e:
            logger.warning(
                f"   El navegador no confirmó a tiempo el clic en «Buscar» ({que}). "
                "Miro si la búsqueda corrió …"
            )
            if _esperar_cambio(
                page, antes, avisos_antes, ESPERA_TABLA_S, f"esperando la búsqueda de {que}"
            ):
                logger.info("   La búsqueda sí corrió: sigo.")
                return
            if intento == INTENTOS_BUSCAR:
                raise ErrorPortal(
                    f"El portal no atendió el botón «Buscar» ({que}): lo oprimí {intento} veces "
                    "y la tabla no cambió. Lo ya hecho quedó guardado: vuelva a correr el mismo "
                    "comando y sigue donde iba."
                ) from e
            logger.info("   La búsqueda no corrió: oprimo «Buscar» otra vez.")


def buscar(page: Page, textos: Textos, agrupador: str, codigo: str = "") -> Busqueda:
    """Agrupador (y código, si se da) → «Buscar» → todas las filas de la tabla."""
    estado = marcar_buscador(page, textos)
    # Volver a escoger el mismo agrupador recargaría la lista «Codigo» y borraría el
    # código ya escogido: solo se escoge si cambia.
    if _sin_tildes(estado.get("agrupador_elegido")) != _sin_tildes(agrupador):
        escogido = _escoger(page, "agrupador", agrupador)
        if not escogido.get("ok"):
            raise ErrorPortal(
                f"La lista «Agrupador» no deja escoger «{agrupador}» ({escogido.get('motivo')}). "
                f"Ofrece: {escogido.get('ofrece')}"
            )
    if codigo:
        codigos_del_agrupador(page, textos, agrupador)
        escogido = _escoger(page, "codigo", codigo, por_prefijo=True)
        if not escogido.get("ok"):
            raise ErrorPortal(
                f"La lista «Codigo» no deja escoger {codigo} ({escogido.get('motivo')})."
            )
    else:
        estado = marcar_buscador(page, textos)
        if estado.get("codigo") and _sin_tildes(estado.get("codigo_elegido")) not in (
            "",
            "SELECCIONE",
        ):
            _escoger(page, "codigo", "Seleccione")  # buscar sin código, como se pidió
    antes, avisos_antes = _estado_tabla(page), avisos_visibles(page)
    boton = _primer_visible(
        page.locator(
            "button:has-text('Buscar'), a.btn:has-text('Buscar'), "
            "input[type='button'][value*='Buscar' i], input[type='submit'][value*='Buscar' i]"
        )
    )
    if boton is None:
        raise ErrorPortal("No encontré el botón «Buscar» del buscador.")
    que = f"{agrupador}{' / ' + codigo if codigo else ''}"
    _oprimir_buscar(page, boton, antes, avisos_antes, que)
    _esperar_cambio(page, antes, avisos_antes, ESPERA_TABLA_S, f"esperando la búsqueda de {que}")
    _esperar_quieta(page)
    aviso = _avisos_nuevos(avisos_antes, avisos_visibles(page))
    if aviso:
        _evaluar(page, JS_CERRAR_AVISOS)  # que no tape la búsqueda siguiente
    if not _tabla_cambio(antes, _estado_tabla(page)):
        # La búsqueda no corrió (p. ej. «Debe seleccionar un código»): lo que muestra
        # la tabla es de la búsqueda anterior y no se lee.
        info = {"modo": "la tabla no cambió: la búsqueda no corrió"}
        return Busqueda(_mayus(agrupador), codigo, [], aviso, info)
    filas, info = leer_todas_las_filas(page)
    return Busqueda(_mayus(agrupador), codigo, filas, aviso, info)


def _anotar_filas(avance: Avance, busqueda: Busqueda, pendientes: set[str]) -> int:
    encontradas = 0
    for fila in busqueda.filas:
        clave = clave_factura(fila.get("factura"))
        if clave not in pendientes:
            continue
        if fila.get("href"):
            avance.indice[clave] = {
                "href": fila["href"],
                "agrupador": busqueda.agrupador,
                "codigo": busqueda.codigo,
                "radicado": fila.get("radicado", ""),
                "visto": f"{datetime.now():%d-%m-%Y %H:%M}",
            }
            pendientes.discard(clave)
            encontradas += 1
        else:
            avance.indice.setdefault(
                clave, {"href": "", "nota": "aparece sin el botón «Responder»"}
            )
    return encontradas


def construir_indice(
    page: Page,
    textos: Textos,
    faltan: list[str],
    avance: Avance,
    tambien: Iterable[str] = (),
) -> None:
    """Dónde está el «Responder» de cada factura de la lista. El buscador pide un
    agrupador; una factura sale en el de cualquiera de sus glosas, y su página
    trae todos los ítems.
    tambien: otras facturas que se anotan si salen de paso (las de las otras partes
    del masivo), sin buscarlas a propósito."""
    pendientes = set(faltan)
    de_paso = {f for f in tambien if not (avance.indice.get(f) or {}).get("href")} - pendientes
    ir_al_buscador(page, textos)
    opciones = marcar_buscador(page, textos).get("opciones_agrupador") or []
    agrupadores = [o for o in opciones if _mayus(o) not in ("", "SELECCIONE")]
    sin_texto = {_sin_tildes(a) for a in textos.sin_texto}
    agrupadores.sort(key=lambda a: _sin_tildes(a) in sin_texto)  # primero los que se contestan
    for agrupador in agrupadores:
        if not pendientes:
            break
        logger.info(
            f"Buscando en el agrupador {agrupador} ({len(pendientes)} factura(s) por ubicar) …"
        )
        busqueda = buscar(page, textos, agrupador)
        nuevas = _anotar_filas(avance, busqueda, pendientes)
        _anotar_filas(avance, busqueda, de_paso)
        logger.info(
            f"   La tabla trajo {len(busqueda.filas)} factura(s) ({busqueda.info.get('modo', '')}). "
            f"De la lista: {nuevas} ubicada(s); faltan {len(pendientes)}."
        )
        if busqueda.aviso and not busqueda.filas:
            logger.info(f"   El portal dijo: «{busqueda.aviso}»")
        if pendientes and (not busqueda.filas or busqueda.posible_tope):
            motivo = (
                "sin código no trajo nada"
                if not busqueda.filas
                else f"la tabla llegó a {TOPE_SOSPECHOSO} (puede tener tope)"
            )
            codigos = codigos_del_agrupador(page, textos, agrupador)
            logger.info(f"   {motivo}: busco código por código ({len(codigos)} códigos) …")
            for codigo in codigos:
                if not pendientes:
                    break
                por_codigo = buscar(page, textos, agrupador, codigo)
                nuevas = _anotar_filas(avance, por_codigo, pendientes)
                otras = _anotar_filas(avance, por_codigo, de_paso)
                if nuevas:
                    logger.info(f"   {codigo}: {nuevas} ubicada(s); faltan {len(pendientes)}.")
                if otras:
                    logger.info(f"   {codigo}: de paso, {otras} de las otras partes del masivo.")
        avance.guardar()


def abrir_factura(page: Page, href: str, factura: str, opcion: str) -> dict:
    """Abre la página «Respuesta a Glosa» de la factura y espera sus ítems."""
    _ir(page, href)
    _aviso_de_pagina(page, 1.5)
    numero = _esperar(
        page,
        lambda: _evaluar(page, JS_NUMERO_FACTURA) or ("-" if _evaluar(page, JS_PIDE_CLAVE) else ""),
        ESPERA_PANTALLA_S,
        "esperando la factura",
        pausa=PAUSA_RAPIDA_S,
    )
    if numero == "-":
        raise ErrorPortal(SESION_CERRADA)
    if not numero:
        raise ErrorPortal("La página de la factura no muestra «N. Factura».")
    if clave_factura(numero) != factura:
        raise ErrorPortal(f"El enlace abrió la factura {numero} y no la {factura}.")
    historial: list[int] = []

    def items_quietos() -> bool:
        n = _evaluar(page, JS_CONTAR_ITEMS, opcion) or 0
        historial.append(n)
        if n == 0 and (_evaluar(page, JS_CONTEOS) or {}).get("glosas") == 0:
            return True  # el portal dice que no tiene glosas
        return len(historial) >= 3 and n > 0 and historial[-1] == historial[-2] == historial[-3]

    sin_items = not _esperar(
        page,
        items_quietos,
        ESPERA_ITEMS_S,
        f"esperando los ítems de {factura}",
        pausa=PAUSA_RAPIDA_S,
    )
    if sin_items and _evaluar(page, JS_PESTANA_GLOSAS):  # quizá abrió en otra pestaña
        historial.clear()
        _esperar(
            page,
            items_quietos,
            ESPERA_ITEMS_S / 2,
            f"esperando los ítems de {factura}",
            pausa=PAUSA_RAPIDA_S,
        )
    return _evaluar(page, JS_CONTEOS) or {}


def leer_items(page: Page, textos: Textos) -> list[Item]:
    crudos = _evaluar(page, JS_ITEMS, textos.opcion) or []
    campos = set(Item.__dataclass_fields__)
    return [Item(**{k: v for k, v in c.items() if k in campos}) for c in crudos]


def leer_factura(page: Page, href: str, factura: str, textos: Textos) -> dict:
    conteos = abrir_factura(page, href, factura, textos.opcion)
    items = leer_items(page, textos)
    registro_items = []
    for item in items:
        d = decidir(item, textos)
        registro_items.append(
            {**asdict(item), "decision": d.estado, "agrupador": d.agrupador, "motivo": d.motivo}
        )
    respondidos = len(_evaluar(page, JS_RESPONDIDOS) or [])
    alerta = ""
    if conteos.get("glosas") is not None and conteos["glosas"] != len(items) + respondidos:
        alerta = (
            f"el portal dice {conteos['glosas']} glosas y el robot leyó {len(items)} por "
            f"contestar y {respondidos} ya respondidas: revisar a mano"
        )
    return {
        "estado": LEIDA,
        "href": href,
        "conteos": conteos,
        "alerta": alerta,
        "respondidos_portal": respondidos,
        "items": registro_items,
        "leida": f"{datetime.now():%d-%m-%Y %H:%M}",
    }


def _resumen_factura(reg: dict) -> str:
    items = reg.get("items", [])

    def n(estado: str) -> int:
        return sum(1 for it in items if it.get("decision") == estado)

    texto = (
        f"{len(items)} ítems: {n(POR_CONTESTAR)} por contestar, {n(NO_SE_CONTESTA)} no se "
        f"contestan, {n(YA_RESPONDIDO)} ya tenían respuesta"
    )
    otros = n(SIN_REGLA) + n(BLOQUEADO)
    if otros:
        texto += f", {otros} sin regla o bloqueados"
    if reg.get("alerta"):
        texto += f". ALERTA: {reg['alerta']}"
    return texto


def simulacro(
    page: Page, carpeta: Path, lista: ListaFacturas, textos: Textos, maximo: int = 0
) -> dict:
    """Lee cada factura de la lista y arma el plan. No escribe nada en el portal."""
    avance = Avance.cargar(carpeta / "avance_simulacro.json")
    facturas = lista.facturas[:maximo] if maximo else list(lista.facturas)
    pendientes = [f for f in facturas if not avance.hecha(f)]
    if len(pendientes) < len(facturas):
        logger.info(
            f"Sigo donde iba: {len(facturas) - len(pendientes)} factura(s) ya estaban leídas "
            f"({avance.ruta.name})."
        )
    faltan = [f for f in pendientes if not (avance.indice.get(f) or {}).get("href")]
    if faltan:
        construir_indice(page, textos, faltan, avance)
    total = len(pendientes)
    for i, factura in enumerate(pendientes, start=1):
        entrada = avance.indice.get(factura) or {}
        if not entrada.get("href"):
            detalle = entrada.get("nota") or (
                "no aparece en el buscador con ningún agrupador (¿ya respondida, o sin glosas en "
                "FACTRAMED?)"
            )
            avance.anotar(factura, {"estado": NO_ENCONTRADA, "detalle": detalle})
            logger.info(f"[{i}/{total}] {factura}: no la encontré ({detalle}).")
            continue
        try:
            registro = leer_factura(page, entrada["href"], factura, textos)
        except ErrorPortal as e:
            avance.anotar(factura, {"estado": ERROR, "detalle": str(e)})
            _pantallazo(page, carpeta / "ERRORES", f"{factura}_error")
            logger.error(f"[{i}/{total}] {factura}: {e}")
            continue
        except PlaywrightError as e:
            if _cerrada(e):
                raise ErrorPortal(
                    "Se cerró el navegador. Lo ya leído quedó guardado: corra el mismo comando y "
                    "sigue donde iba."
                ) from e
            avance.anotar(factura, {"estado": ERROR, "detalle": _primera_linea(e)})
            _pantallazo(page, carpeta / "ERRORES", f"{factura}_error")
            logger.error(f"[{i}/{total}] {factura}: {_primera_linea(e)}")
            continue
        avance.anotar(factura, registro)
        logger.info(f"[{i}/{total}] {factura}: {_resumen_factura(registro)}.")
    ruta_plan = carpeta / f"PLAN_NUEVA_EPS_{datetime.now():%d%m%Y}.xlsx"
    return escribir_plan(ruta_plan, facturas, avance, textos)


def _primer_por_contestar(items: list[Item], textos: Textos) -> Item | None:
    return next((it for it in items if decidir(it, textos).estado == POR_CONTESTAR), None)


def _sonda(page: Page, carpeta: Path, href: str, item: Item, textos: Textos, red: Red) -> dict:
    """Escoge la opción en UN ítem, con todo envío al portal bloqueado, para ver qué
    aparece. Después recarga la factura: los cambios se pierden y nada se guardó."""
    marca = f"item-{item.indice}"
    decision = decidir(item, textos)
    resultado: dict = {"item": asdict(item), "agrupador": decision.agrupador}
    red.bloqueo = True
    contexto = page.context
    # En la pestaña (Playwright le da prioridad sobre el contexto) y en el contexto entero,
    # para que también quede atajada una ventana que se abra.
    page.route("**/*", red.atajar)
    contexto.route("**/*", red.atajar)
    try:
        antes = _evaluar(page, JS_CAMPOS_DEL_ITEM, marca) or {}
        resultado["opcion"] = _escoger(page, marca, textos.opcion)
        page.wait_for_timeout(int(ESPERA_TRAS_OPCION_S * 1000))
        _pantallazo(page, carpeta, "06_opcion_escogida")
        despues = _evaluar(page, JS_CAMPOS_DEL_ITEM, marca) or {}
        firmas = {c["firma"] for c in antes.get("campos", [])}
        nuevos = [c for c in despues.get("campos", []) if c["firma"] not in firmas]
        resultado["campos_nuevos"] = nuevos
        resultado["botones_del_item"] = despues.get("botones", [])
        resultado["avisos"] = avisos_visibles(page)
        resultado["ventana"] = _evaluar(page, JS_VENTANA) or {}
        # Solo en un campo que apareció al escoger la opción. Uno que ya estaba (un
        # «valor aceptado», por ejemplo) no se toca.
        campo = nuevos[0] if nuevos else None
        if campo is None:
            resultado["nota"] = (
                "al escoger la opción no apareció ningún campo nuevo dentro del ítem: mirar el "
                "pantallazo 06 y estructura_07_despues_de_la_opcion.json"
            )
        if campo:
            loc = page.locator(f"[data-robot-neps-campo='{campo['marca']}']")
            texto = decision.texto
            try:
                loc.fill(texto)
                for evento in ("change", "blur"):
                    loc.dispatch_event(evento)
                quedo = (
                    loc.input_value() if campo["tag"] in ("textarea", "input") else loc.inner_text()
                )
            except PlaywrightError as e:
                quedo = ""
                resultado["error_al_escribir"] = _primera_linea(e)
            resultado["texto"] = {
                "letras_del_texto": len(texto),
                "letras_que_quedaron": len(quedo),
                "maxlength": campo.get("maxlength", ""),
                "quedo_completo": quedo == texto,
            }
            page.wait_for_timeout(800)
            volcar_pantalla(page, carpeta, "07_texto_puesto")
        else:
            volcar_pantalla(page, carpeta, "07_despues_de_la_opcion")
    finally:
        resultado["bloqueadas"] = list(red.bloqueadas)
        with contextlib.suppress(ErrorPortal, PlaywrightError):
            _ir(page, href)  # la factura vuelve a como estaba: nada se guardó
        with contextlib.suppress(PlaywrightError):
            page.unroute("**/*", red.atajar)
        with contextlib.suppress(PlaywrightError):
            contexto.unroute("**/*", red.atajar)
        red.bloqueo = False
    return resultado


def reconocer(
    page: Page, carpeta: Path, textos: Textos, red: Red, agrupador: str = "", solo: str = ""
) -> dict:
    """Toma nota de cada pantalla sin guardar nada (ver el docstring del módulo)."""
    informe: dict = {"version": VERSION, "fecha": f"{datetime.now():%d-%m-%Y %H:%M}"}
    volcar_pantalla(page, carpeta, "01_adentro")
    logger.info("Abriendo el buscador «Respuesta Individual Glosas» …")
    ir_al_buscador(page, textos)
    volcar_pantalla(page, carpeta, "02_buscador")
    opciones = marcar_buscador(page, textos).get("opciones_agrupador") or []
    informe["agrupadores_del_portal"] = opciones
    agrupadores = [o for o in opciones if _mayus(o) not in ("", "SELECCIONE")]
    if agrupador:
        elegido = next((a for a in agrupadores if _sin_tildes(a) == _sin_tildes(agrupador)), "")
        if not elegido:
            raise ErrorPortal(
                f"El portal no ofrece el agrupador «{agrupador}». Ofrece: {agrupadores}"
            )
    else:
        elegido = next(
            (a for a in agrupadores if _mayus(a) == "AUTORIZACIONES"),
            next(
                (
                    a
                    for a in agrupadores
                    if _sin_tildes(a) in {_sin_tildes(x) for x in textos.por_agrupador}
                ),
                agrupadores[0] if agrupadores else "",
            ),
        )
    logger.info(f"Buscando con el agrupador {elegido}, sin código …")
    busqueda = buscar(page, textos, elegido)
    volcar_pantalla(page, carpeta, "03_busqueda_sin_codigo")
    informe["busqueda_sin_codigo"] = {
        "agrupador": elegido,
        "filas": len(busqueda.filas),
        "aviso": busqueda.aviso,
        "tabla": busqueda.info,
        "posible_tope": busqueda.posible_tope,
    }
    codigos = codigos_del_agrupador(page, textos, elegido)
    informe["codigos_del_agrupador"] = codigos
    logger.info(
        f"   {len(busqueda.filas)} factura(s) en la tabla ({busqueda.info.get('modo', '')}); "
        f"la lista «Codigo» trae {len(codigos)} código(s)."
    )
    if not busqueda.filas and codigos:
        logger.info(f"   Sin código no trajo nada: pruebo con {codigos[0]} …")
        busqueda = buscar(page, textos, elegido, codigos[0])
        volcar_pantalla(page, carpeta, "04_busqueda_con_codigo")
        informe["busqueda_con_codigo"] = {
            "codigo": codigos[0],
            "filas": len(busqueda.filas),
            "aviso": busqueda.aviso,
            "tabla": busqueda.info,
        }
    _guardar_json(carpeta / "tabla_de_facturas.json", busqueda.filas[:60])
    candidatas: list[tuple[str, str]] = []
    if solo:
        avance = Avance(carpeta / "indice_reconocimiento.json")
        pendientes = {solo}
        _anotar_filas(avance, busqueda, pendientes)
        if pendientes:
            construir_indice(page, textos, [solo], avance)
        href = (avance.indice.get(solo) or {}).get("href", "")
        if not href:
            raise ErrorPortal(f"No encontré la factura {solo} en el buscador con ningún agrupador.")
        candidatas.append((solo, href))
    else:
        for fila in busqueda.filas:
            clave = clave_factura(fila.get("factura"))
            if clave and fila.get("href"):
                candidatas.append((clave, fila["href"]))
            if len(candidatas) >= 3:
                break
    if not candidatas:
        raise ErrorPortal("La búsqueda no trajo ninguna factura con botón «Responder» para abrir.")
    escogida = None
    for factura, href in candidatas:
        logger.info(f"Abriendo la factura {factura} …")
        conteos = abrir_factura(page, href, factura, textos.opcion)
        items = leer_items(page, textos)
        logger.info(
            f"   El portal dice {conteos.get('glosas')} glosas; el robot leyó {len(items)} ítems."
        )
        escogida = (factura, href, conteos, items)
        if _primer_por_contestar(items, textos) or solo:
            break
    assert escogida is not None
    factura, href, conteos, items = escogida
    volcar_pantalla(page, carpeta, "05_factura")
    decisiones = []
    for it in items:
        d = decidir(it, textos)
        decisiones.append(
            {**asdict(it), "decision": d.estado, "agrupador": d.agrupador, "motivo": d.motivo}
        )
    _guardar_json(
        carpeta / f"items_{factura}.json",
        {"factura": factura, "conteos": conteos, "items": decisiones},
    )
    informe["factura"] = {
        "numero": factura,
        "conteos": conteos,
        "items_leidos": len(items),
        "por_decision": {
            e: sum(1 for d in decisiones if d["decision"] == e)
            for e in (POR_CONTESTAR, NO_SE_CONTESTA, YA_RESPONDIDO, SIN_REGLA, BLOQUEADO)
        },
    }
    primero = _primer_por_contestar(items, textos)
    if primero is None:
        logger.warning(
            "   Esta factura no tiene ítems que se contesten: no hay en qué probar la opción."
        )
        informe["sonda"] = {
            "hecha": False,
            "motivo": "ningún ítem por contestar en la factura abierta",
        }
    else:
        logger.info(
            f"Probando la opción en el ítem {primero.numero or primero.indice + 1} ({primero.codigo}), "
            "con todo envío al portal bloqueado …"
        )
        informe["sonda"] = {"hecha": True, **_sonda(page, carpeta, href, primero, textos, red)}
        bloqueadas = informe["sonda"]["bloqueadas"]
        logger.info(
            "   "
            + (
                f"OJO: al escoger la opción o escribir, el portal quiso mandar {len(bloqueadas)} "
                "cosa(s) y se atajaron: puede que guarde solo."
                if bloqueadas
                else "Al escoger la opción y escribir, el portal no intentó mandar nada."
            )
        )
    href_masiva = _evaluar(page, JS_HREF_MENU, MENU_MASIVA)
    if href_masiva:
        logger.info("Mirando la pantalla «Respuesta Masiva Glosas» (sin tocar nada) …")
        _ir(page, href_masiva)
        atender_aviso(page, 2)
        page.wait_for_timeout(1500)
        estructura = volcar_pantalla(page, carpeta, "08_respuesta_masiva")
        informe["respuesta_masiva"] = {
            "campos_de_archivo": sum(
                g["veces"]
                for g in estructura.get("campos", [])
                if (g["ejemplos"][0]["attrs"].get("type") or "").lower() == "file"
            ),
            "enlaces": [
                e
                for e in estructura.get("enlaces", [])
                if re.search(
                    r"plantilla|descargar|formato|xlsx|\.xls", e["texto"] + e["href"], re.I
                )
            ][:20],
        }
    else:
        informe["respuesta_masiva"] = {"nota": "no encontré el enlace del menú"}
    informe["red"] = red.peticiones[-400:]
    _guardar_json(carpeta / "informe_reconocimiento.json", informe)
    return informe


# ─── Guardar: piloto y masivo ───────────────────────────────────────────────


def _cerrar_ventana(page: Page) -> None:
    _evaluar(page, JS_CERRAR_VENTANA)
    _esperar(page, lambda: not (_evaluar(page, JS_VENTANA) or {}).get("visible"), 5)


def _ventana_abierta(page: Page) -> dict | None:
    ventana = _evaluar(page, JS_VENTANA) or {}
    return ventana if ventana.get("visible") and ventana.get("titulo") else None


def _resultado_del_guardado(page: Page, id_glosa: str) -> str:
    """«ok» cuando el ítem ya muestra «Respuesta a glosa:» y la ventana se cerró;
    «error:…» si salió un aviso nuevo de error; vacío mientras no se sepa."""
    estado = _evaluar(page, JS_ESTADO_ITEM, id_glosa) or {}
    if estado.get("respondido") and not (_evaluar(page, JS_VENTANA) or {}).get("visible"):
        return "ok"
    nuevos = " | ".join(_evaluar(page, JS_AVISOS_SIN_MARCA) or [])
    if re.search(r"error|no se pudo|fall", nuevos, re.I):
        return "error:" + nuevos
    return ""


def guardar_item(page: Page, item: Item, decision: Decision, textos: Textos) -> dict:
    """Escoge «Subsanada…» (999) en la lista del ítem, llena «Justificar respuesta» con el
    texto de su agrupador (NE-06) y el valor glosado completo (NE-07), y oprime «Guardar».
    Da GUARDADO solo cuando el ítem muestra «Respuesta a glosa:» (G-30)."""
    inicio = time.monotonic()
    resultado = {
        "id_glosa": item.id_glosa,
        "codigo": item.codigo,
        "agrupador": decision.agrupador,
        "valor_glosa": item.valor_glosa,
        "resultado": NO_GUARDADO,
        "detalle": "",
        "segundos": 0.0,
    }

    def fin(estado: str, detalle: str = "", cerrar: bool = False) -> dict:
        if cerrar:
            _cerrar_ventana(page)
            _evaluar(page, JS_DEVOLVER_ITEM, item.id_glosa)
        resultado.update(
            resultado=estado, detalle=detalle, segundos=round(time.monotonic() - inicio, 1)
        )
        return resultado

    if not item.id_glosa:
        return fin(NO_GUARDADO, "el ítem no trae su número interno en la lista")
    try:
        valor = float(item.valor_glosa)
    except ValueError:
        return fin(NO_GUARDADO, "el ítem no trae su valor glosado")
    if valor <= 0:
        return fin(NO_GUARDADO, "el valor glosado del ítem es 0")
    if len(decision.texto) > textos.tope:
        return fin(
            NO_GUARDADO,
            f"el texto de {decision.agrupador} tiene {len(decision.texto)} letras y el campo "
            f"admite {textos.tope}: no se guarda ni se recorta",
        )
    escogido = _evaluar(page, JS_ESCOGER_EN_ITEM, [item.id_glosa, decision.opcion, VALOR_OPCION])
    if not (escogido or {}).get("ok"):
        return fin(NO_GUARDADO, f"no pude escoger la opción: {(escogido or {}).get('motivo')}")
    ventana = _esperar(
        page, lambda: _ventana_abierta(page), ESPERA_VENTANA_S, "esperando «Justificar respuesta»"
    )
    if not ventana:
        return fin(NO_GUARDADO, "no se abrió la ventana «Justificar respuesta»", cerrar=True)
    if _sin_tildes(ventana["titulo"]) != _sin_tildes(TITULO_JUSTIFICAR):
        fin(NO_GUARDADO, f"se abrió «{ventana['titulo']}»", cerrar=True)
        raise ErrorPortal(
            f"Al escoger la opción en {item.codigo} se abrió «{ventana['titulo']}» y no "
            "«Justificar respuesta». El robot la cerró sin oprimir nada y se detiene."
        )
    if ventana.get("id_entrega"):
        return fin(NO_GUARDADO, "la ventana pide el «ID de entrega» de MIPRES (NE-07)", cerrar=True)
    if not (ventana.get("hay_texto") and ventana.get("hay_valor") and ventana.get("boton")):
        return fin(
            NO_GUARDADO,
            "la ventana no trae el campo «Justificación», el del valor o el botón «Guardar»",
            cerrar=True,
        )
    tope = int(ventana.get("tope") or textos.tope)
    if len(decision.texto) > tope:
        return fin(
            NO_GUARDADO,
            f"el campo admite {tope} letras y el texto tiene {len(decision.texto)}: no se recorta",
            cerrar=True,
        )
    area = page.locator("#modal_xlarge textarea#justifi_respuesta")
    area.fill(decision.texto)
    if area.input_value() != decision.texto:
        return fin(NO_GUARDADO, "el campo no quedó con el texto completo", cerrar=True)
    campo_valor = page.locator("#modal_xlarge #valor_justificado")
    campo_valor.fill(item.valor_glosa)
    quedo = campo_valor.input_value()
    try:
        valor_quedo = abs(float(quedo) - valor) < 0.005
    except ValueError:
        valor_quedo = False
    if not valor_quedo:
        return fin(NO_GUARDADO, f"el valor justificado no quedó en {item.valor_glosa}", cerrar=True)
    _evaluar(page, JS_MARCAR_AVISOS)
    page.locator("#modal_xlarge button[type='submit']").first.click()
    salida = _esperar(
        page,
        lambda: _resultado_del_guardado(page, item.id_glosa),
        ESPERA_GUARDADO_S,
        "esperando que el portal confirme el guardado",
    )
    if salida == "ok":
        return fin(GUARDADO)
    if salida:
        return fin(NO_GUARDADO, f"el portal dijo: «{salida[len('error:') :]}»", cerrar=True)
    return fin(SIN_CONFIRMAR, f"el portal no confirmó en {int(ESPERA_GUARDADO_S)} s", cerrar=True)


def guardar_item_rapido(page: Page, item: Item, decision: Decision, textos: Textos) -> dict:
    """Versión D: lo mismo que guardar_item, con las mismas reglas y la misma ventana del
    portal, pero todo dentro de la página (JS_GUARDAR_RAPIDO), sin animaciones ni ratón.
    Da GUARDADO solo cuando el ítem muestra «Respuesta a glosa: 999»."""
    inicio = time.monotonic()
    resultado = {
        "id_glosa": item.id_glosa,
        "codigo": item.codigo,
        "agrupador": decision.agrupador,
        "valor_glosa": item.valor_glosa,
        "resultado": NO_GUARDADO,
        "detalle": "",
        "segundos": 0.0,
    }

    def fin(estado: str, detalle: str = "", cerrar: bool = False) -> dict:
        if cerrar:
            _cerrar_ventana(page)
            _evaluar(page, JS_DEVOLVER_ITEM, item.id_glosa)
        resultado.update(
            resultado=estado, detalle=detalle, segundos=round(time.monotonic() - inicio, 1)
        )
        return resultado

    if not item.id_glosa:
        return fin(NO_GUARDADO, "el ítem no trae su número interno en la lista")
    try:
        valor = float(item.valor_glosa)
    except ValueError:
        return fin(NO_GUARDADO, "el ítem no trae su valor glosado")
    if valor <= 0:
        return fin(NO_GUARDADO, "el valor glosado del ítem es 0")
    if len(decision.texto) > textos.tope:
        return fin(
            NO_GUARDADO,
            f"el texto de {decision.agrupador} tiene {len(decision.texto)} letras y el campo "
            f"admite {textos.tope}: no se guarda ni se recorta",
        )
    r = _evaluar(
        page,
        JS_GUARDAR_RAPIDO,
        [
            item.id_glosa,
            decision.opcion,
            VALOR_OPCION,
            decision.texto,
            item.valor_glosa,
            TITULO_JUSTIFICAR,
            int(ESPERA_GUARDADO_S * 1000),
        ],
    )
    if not r:
        return fin(SIN_CONFIRMAR, "no pude leer la pantalla mientras guardaba", cerrar=True)
    if r.get("paso") == "lista":
        return fin(NO_GUARDADO, f"no pude escoger la opción: {r.get('motivo')}")
    if r.get("paso") == "ventana":
        titulo = r.get("titulo") or ""
        if titulo and _sin_tildes(titulo) != _sin_tildes(TITULO_JUSTIFICAR):
            fin(NO_GUARDADO, f"se abrió «{titulo}»", cerrar=True)
            raise ErrorPortal(
                f"Al escoger la opción en {item.codigo} se abrió «{titulo}» y no "
                "«Justificar respuesta». El robot la cerró sin oprimir nada y se detiene."
            )
        return fin(NO_GUARDADO, str(r.get("motivo") or "la ventana no quedó lista"), cerrar=True)
    if r.get("ok"):
        if str(r.get("codigo")) != VALOR_OPCION:
            raise ErrorPortal(
                f"El ítem {item.codigo} quedó con la respuesta {r.get('codigo')} y no "
                f"{VALOR_OPCION}. El robot se detiene: revise esa factura en el portal."
            )
        return fin(GUARDADO)
    if r.get("error"):
        return fin(NO_GUARDADO, f"el portal dijo: «{r['error']}»", cerrar=True)
    if r.get("redirigido"):
        return fin(NO_GUARDADO, str(r.get("motivo")), cerrar=True)
    if r.get("sin_cambio") and int(r.get("estado") or 0) >= 400:
        return fin(NO_GUARDADO, str(r.get("motivo")), cerrar=True)
    # Sin respuesta clara: lo decide la recarga de la factura (G-30).
    return fin(SIN_CONFIRMAR, str(r.get("motivo") or "el portal no confirmó"), cerrar=True)


def responder_factura(
    page: Page,
    href: str,
    factura: str,
    textos: Textos,
    carpeta: Path,
    max_items: int = 0,
    modo_guardar: str = GUARDAR_RAPIDO,
) -> dict:
    """Contesta los ítems de una factura, uno por uno, y al final la recarga para
    comprobar en el portal cuáles quedaron respondidos."""
    guardar = guardar_item_rapido if modo_guardar == GUARDAR_RAPIDO else guardar_item
    inicio = time.monotonic()
    conteos = abrir_factura(page, href, factura, textos.opcion)
    items = leer_items(page, textos)
    respondidos_antes = len(_evaluar(page, JS_RESPONDIDOS) or [])
    plan = [(it, decidir(it, textos)) for it in items]
    por_contestar = [(it, d) for it, d in plan if d.estado == POR_CONTESTAR]
    if max_items:
        por_contestar = por_contestar[:max_items]
    logger.info(
        f"   {factura}: {len(items)} ítems con lista, {len(por_contestar)} por contestar ahora, "
        f"{respondidos_antes} ya respondidos en el portal."
    )
    resultados: dict[str, dict] = {}
    seguidos, detenido = 0, ""
    for k, (it, d) in enumerate(por_contestar, start=1):
        if k > 1 and modo_guardar == GUARDAR_RAPIDO:
            page.wait_for_timeout(int(PAUSA_ENTRE_ITEMS_S * 1000))
        res = guardar(page, it, d, textos)
        resultados[it.id_glosa or f"#{it.indice}"] = res
        if res["resultado"] == GUARDADO:
            seguidos = 0
        else:
            seguidos += 1
            logger.warning(f"   {factura} · {it.codigo}: {res['detalle']}")
            if seguidos >= MAX_ERRORES_SEGUIDOS:
                detenido = (
                    f"{MAX_ERRORES_SEGUIDOS} ítems seguidos sin guardar (el último: "
                    f"{res['detalle']})"
                )
                break
        if k % 10 == 0 or k == len(por_contestar):
            hechos = sum(1 for r in resultados.values() if r["resultado"] == GUARDADO)
            logger.info(f"   {factura}: {k}/{len(por_contestar)} ítems, {hechos} guardados …")
    # La prueba de verdad: lo que el portal muestra después de recargar (G-30).
    _ir(page, href)
    _aviso_de_pagina(page, 1.5)
    cuentas: list[int] = []

    def recargada() -> str:
        if _evaluar(page, JS_PIDE_CLAVE):
            return "sin sesión"
        cuentas.append(_evaluar(page, JS_CONTAR_ITEMS, textos.opcion) or 0)
        listo = len(cuentas) >= 2 and cuentas[-1] > 0 and cuentas[-1] == cuentas[-2]
        return "lista" if listo else ""

    if _esperar(page, recargada, 30, pausa=PAUSA_RAPIDA_S) == "sin sesión":
        # Lo que se dio por guardado no se puede comprobar: la factura queda para la
        # próxima corrida, que no toca lo que sí quedó respondido.
        raise ErrorPortal(SESION_CERRADA)
    confirmados = {x["id"] for x in (_evaluar(page, JS_RESPONDIDOS) or [])}
    for id_glosa, res in resultados.items():
        if res["resultado"] == GUARDADO and id_glosa not in confirmados:
            res.update(
                resultado=SIN_CONFIRMAR, detalle="al recargar la factura no aparece respondido"
            )
        elif res["resultado"] == SIN_CONFIRMAR and id_glosa in confirmados:
            res.update(resultado=GUARDADO, detalle="confirmado al recargar la factura")
    _pantallazo(page, carpeta / "EVIDENCIA", f"{factura}_cierre")
    registro_items = []
    for it, d in plan:
        res = resultados.get(it.id_glosa or f"#{it.indice}", {})
        registro_items.append(
            {
                **{k: v for k, v in asdict(it).items() if k != "texto"},
                "texto": it.texto[:300],
                "decision": d.estado,
                "agrupador": d.agrupador,
                "motivo": d.motivo,
                "resultado": res.get("resultado", ""),
                "detalle": res.get("detalle", ""),
                "segundos": res.get("segundos", 0.0),
            }
        )
    guardados = sum(1 for r in resultados.values() if r["resultado"] == GUARDADO)
    quedan = sum(1 for _, d in plan if d.estado == POR_CONTESTAR) - guardados
    estado = RESPONDIDA if quedan == 0 and not detenido else PARCIAL
    return {
        "estado": estado,
        "href": href,
        "conteos": conteos,
        "respondidos_antes": respondidos_antes,
        "respondidos_despues": len(confirmados),
        "guardados": guardados,
        "detenido": detenido,
        "segundos": round(time.monotonic() - inicio, 1),
        "modo_guardar": modo_guardar,
        "items": registro_items,
        "hecha": f"{datetime.now():%d-%m-%Y %H:%M}",
    }


def _indice_compartido(salida: Path) -> Path:
    return salida / "indice_facturas.json"


def _traer_indice(avance: Avance, salida: Path) -> None:
    """El índice factura → «Responder» se comparte entre simulacro, piloto y masivo:
    armarlo cuesta una búsqueda por código."""
    ruta = _indice_compartido(salida)
    with contextlib.suppress(OSError, ValueError):
        for factura, entrada in json.loads(ruta.read_text(encoding="utf-8")).items():
            if entrada.get("href"):
                avance.indice.setdefault(factura, entrada)


def _dejar_indice(avance: Avance, salida: Path) -> None:
    ruta = _indice_compartido(salida)
    with contextlib.suppress(OSError, ValueError):
        previo = json.loads(ruta.read_text(encoding="utf-8")) if ruta.is_file() else {}
        previo.update({f: e for f, e in avance.indice.items() if e.get("href")})
        _guardar_json(ruta, previo)


def _ubicar(
    page: Page,
    textos: Textos,
    facturas: list[str],
    avance: Avance,
    salida: Path,
    tambien: Iterable[str] = (),
) -> None:
    _traer_indice(avance, salida)
    faltan = [f for f in facturas if not (avance.indice.get(f) or {}).get("href")]
    if faltan:
        construir_indice(page, textos, faltan, avance, tambien)
        _dejar_indice(avance, salida)


def cifras_del_guardado(facturas: list[str], avance: Avance) -> dict[str, int]:
    cifras = {
        "facturas": len(facturas),
        RESPONDIDA: 0,
        PARCIAL: 0,
        "no_encontradas": 0,
        "con_error": 0,
        GUARDADO: 0,
        NO_GUARDADO: 0,
        SIN_CONFIRMAR: 0,
        NO_SE_CONTESTA: 0,
        REQUIERE_ID_ENTREGA: 0,
        SIN_REGLA: 0,
        "ya_respondidos": 0,
    }
    for factura in facturas:
        reg = avance.facturas.get(factura, {})
        estado = reg.get("estado")
        if estado in (RESPONDIDA, PARCIAL):
            cifras[estado] += 1
            cifras["ya_respondidos"] += reg.get("respondidos_antes", 0)
            for it in reg.get("items", []):
                if it.get("resultado") in cifras:
                    cifras[it["resultado"]] += 1
                elif it.get("decision") in (NO_SE_CONTESTA, REQUIERE_ID_ENTREGA, SIN_REGLA):
                    cifras[it["decision"]] += 1
        elif estado == ERROR:
            cifras["con_error"] += 1
        else:
            cifras["no_encontradas"] += 1
    return cifras


def escribir_informe_guardado(ruta: Path, facturas: list[str], avance: Avance, modo: str) -> dict:
    """El Excel de lo que el robot guardó: una fila por factura y una por ítem."""
    import openpyxl
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter

    libro = openpyxl.Workbook()
    negrita, relleno = Font(bold=True), PatternFill("solid", fgColor="DDEBF7")

    def hoja(nombre: str, titulos: list[str], anchos: list[int], primera: bool = False):
        ws = libro.active if primera else libro.create_sheet()
        ws.title = nombre
        ws.append(titulos)
        for celda in ws[1]:
            celda.font, celda.fill = negrita, relleno
        for i, ancho in enumerate(anchos, start=1):
            ws.column_dimensions[get_column_letter(i)].width = ancho
        ws.freeze_panes = "A2"
        return ws

    resumen = hoja(
        "RESUMEN",
        [
            "Factura",
            "Estado",
            "Guardados (confirmados al recargar)",
            "Sin guardar",
            "Sin confirmar",
            "Ya respondidos antes",
            "No se contestan",
            "Requieren ID de entrega",
            "Sin regla",
            "Segundos",
            "Detalle",
        ],
        [14, 16, 14, 11, 12, 12, 12, 14, 10, 10, 70],
        primera=True,
    )
    items = hoja(
        "ITEMS",
        [
            "Factura",
            "Número interno",
            "Código",
            "Agrupador",
            "Valor glosado",
            "Qué se decidió",
            "Resultado",
            "Detalle",
            "Segundos",
        ],
        [14, 38, 9, 24, 14, 22, 16, 70, 9],
    )
    aparte = hoja(
        "NO_SE_CONTESTAN",
        ["Factura", "Número interno", "Código", "Agrupador", "Valor glosado", "Motivo"],
        [14, 38, 9, 26, 14, 80],
    )
    faltan = hoja("NO_ENCONTRADAS", ["Factura", "Estado", "Detalle"], [14, 16, 100])
    for factura in facturas:
        reg = avance.facturas.get(factura)
        if not reg or reg.get("estado") not in (RESPONDIDA, PARCIAL):
            estado = (reg or {}).get("estado", "SIN HACER")
            detalle = (reg or {}).get("detalle", "la corrida no llegó a esta factura")
            resumen.append([factura, estado] + [None] * 8 + [detalle])
            faltan.append([factura, estado, detalle])
            continue
        lista = reg.get("items", [])

        def n(campo: str, valor: str, lista: list = lista) -> int:
            return sum(1 for it in lista if it.get(campo) == valor)

        resumen.append(
            [
                factura,
                reg["estado"],
                n("resultado", GUARDADO),
                n("resultado", NO_GUARDADO),
                n("resultado", SIN_CONFIRMAR),
                reg.get("respondidos_antes", 0),
                n("decision", NO_SE_CONTESTA),
                n("decision", REQUIERE_ID_ENTREGA),
                n("decision", SIN_REGLA),
                reg.get("segundos"),
                reg.get("detenido", ""),
            ]
        )
        for it in lista:
            if it.get("resultado"):
                items.append(
                    [
                        factura,
                        it.get("id_glosa"),
                        it.get("codigo"),
                        it.get("agrupador"),
                        it.get("valor_glosa"),
                        it.get("decision"),
                        it.get("resultado"),
                        it.get("detalle"),
                        it.get("segundos"),
                    ]
                )
            elif it.get("decision") != POR_CONTESTAR:
                aparte.append(
                    [
                        factura,
                        it.get("id_glosa"),
                        it.get("codigo"),
                        it.get("agrupador"),
                        it.get("valor_glosa"),
                        it.get("motivo"),
                    ]
                )
    cifras = cifras_del_guardado(facturas, avance)
    resumen.append([])
    resumen.append(
        [
            f"{modo}: guardó en el portal. Opción «Subsanada (Glosa o devolución no aceptada)» (NE-01), "
            "el texto de cada agrupador (NE-06) y el valor glosado completo (NE-07)."
        ]
    )
    resumen.append(
        [
            f"Hecho el {datetime.now():%d-%m-%Y %H:%M} por responder_glosas_nueva_eps.py, versión "
            f"{VERSION}. Un ítem cuenta como guardado solo si se ve respondido al recargar."
        ]
    )
    ruta.parent.mkdir(parents=True, exist_ok=True)
    try:
        libro.save(ruta)
    except PermissionError:
        ruta = ruta.with_name(f"{ruta.stem}_{datetime.now():%H%M%S}{ruta.suffix}")
        libro.save(ruta)
    cifras["informe"] = str(ruta)
    return cifras


def piloto(
    page: Page,
    carpeta: Path,
    salida: Path,
    factura: str,
    textos: Textos,
    max_items: int = MAX_ITEMS_PILOTO,
    modo_guardar: str = GUARDAR_RAPIDO,
) -> dict:
    """Una sola factura (G-31). Si lo guardado se ve al recargar, deja piloto_ok.json, que
    es lo que el masivo pide para arrancar, con la forma de guardar que se probó."""
    avance = Avance(carpeta / "avance_piloto.json")
    _ubicar(page, textos, [factura], avance, salida)
    entrada = avance.indice.get(factura) or {}
    if not entrada.get("href"):
        raise ErrorPortal(f"No encontré la factura {factura} en el buscador con ningún código.")
    registro = responder_factura(
        page, entrada["href"], factura, textos, carpeta, max_items, modo_guardar
    )
    avance.anotar(factura, registro)
    intentados = [it for it in registro["items"] if it.get("resultado")]
    bien = bool(intentados) and all(it["resultado"] == GUARDADO for it in intentados)
    if bien:
        _guardar_json(
            salida / "piloto_ok.json",
            {
                "factura": factura,
                "items_guardados": len(intentados),
                "hora": f"{datetime.now():%d-%m-%Y %H:%M}",
                "version": VERSION,
                "modo_guardar": modo_guardar,
            },
        )
    cifras = escribir_informe_guardado(
        carpeta / f"PILOTO_NUEVA_EPS_{datetime.now():%d%m%Y_%H%M}.xlsx", [factura], avance, "PILOTO"
    )
    cifras["piloto_ok"] = bien
    cifras["segundos_por_item"] = (
        round(sum(it["segundos"] for it in intentados) / len(intentados), 1) if intentados else 0
    )
    return cifras


def leer_parte(texto: str) -> tuple[int, int]:
    """«2/3», «2de3» o «2 de 3» → (2, 3). Para correr el masivo en varias ventanas."""
    m = re.fullmatch(r"\s*(\d+)\s*(?:/|de)\s*(\d+)\s*", str(texto or ""), flags=re.I)
    if not m:
        raise ErrorDeConfiguracion(
            f"--parte se escribe así: 1/3 (esta ventana / cuántas). Llegó «{texto}»."
        )
    k, n = int(m.group(1)), int(m.group(2))
    if not (1 <= n <= MAX_PARTES and 1 <= k <= n):
        raise ErrorDeConfiguracion(
            f"--parte {k}/{n}: la parte va de 1 a {n}, y son máximo {MAX_PARTES} ventanas."
        )
    return k, n


def facturas_de_la_parte(facturas: list[str], parte: tuple[int, int] | None) -> list[str]:
    """El pedazo K de N de la lista, seguido y en el orden de la lista."""
    if not parte:
        return list(facturas)
    k, n = parte
    tam, sobra = divmod(len(facturas), n)
    desde = (k - 1) * tam + min(k - 1, sobra)
    return list(facturas[desde : desde + tam + (1 if k <= sobra else 0)])


def _nombre_parte(parte: tuple[int, int] | None) -> str:
    return f"_parte{parte[0]}de{parte[1]}" if parte else ""


def _respondidas_en_otros_avances(carpeta: Path, propio: Path) -> dict[str, str]:
    """Lo que otra ventana (u otra corrida sin partes) ya dejó RESPONDIDA el mismo día:
    factura → el archivo de avance donde quedó."""
    hechas: dict[str, str] = {}
    for ruta in sorted(carpeta.glob("avance_masivo*.json")):
        if ruta.resolve() == propio.resolve():
            continue
        with contextlib.suppress(OSError, ValueError, AttributeError):
            datos = json.loads(ruta.read_text(encoding="utf-8"))
            for factura, reg in (datos.get("facturas") or {}).items():
                if (reg or {}).get("estado") == RESPONDIDA:
                    hechas.setdefault(factura, ruta.name)
    return hechas


def masivo(
    page: Page,
    carpeta: Path,
    salida: Path,
    lista: ListaFacturas,
    textos: Textos,
    maximo: int = 0,
    modo_guardar: str = GUARDAR_RAPIDO,
    parte: tuple[int, int] | None = None,
) -> dict:
    """Toda la lista, factura por factura. Lo ya respondido no se toca; si se corta, el mismo
    comando sigue donde iba. Con parte=(K, N), solo el pedazo K de N: así corren N ventanas
    a la vez, cada una con su avance."""
    ruta_avance = carpeta / f"avance_masivo{_nombre_parte(parte)}.json"
    avance = Avance.cargar(ruta_avance)
    toda = lista.facturas[:maximo] if maximo else list(lista.facturas)
    facturas = facturas_de_la_parte(toda, parte)
    if parte:
        logger.info(
            f"Parte {parte[0]} de {parte[1]}: {len(facturas)} factura(s) de las {len(toda)}"
            + (f", de {facturas[0]} a {facturas[-1]}." if facturas else ".")
        )
    de_otros = _respondidas_en_otros_avances(carpeta, ruta_avance)
    copiadas = 0
    for f in facturas:
        if f in de_otros and avance.facturas.get(f, {}).get("estado") != RESPONDIDA:
            # Sin sus ítems: los guardó la otra corrida y su informe los cuenta.
            avance.facturas[f] = {
                "estado": RESPONDIDA,
                "detalle": f"ya respondida en otra corrida del día ({de_otros[f]})",
                "guardados": 0,
                "items": [],
            }
            copiadas += 1
    if copiadas:
        avance.guardar()
    pendientes = [f for f in facturas if avance.facturas.get(f, {}).get("estado") != RESPONDIDA]
    if len(pendientes) < len(facturas):
        logger.info(
            f"Sigo donde iba: {len(facturas) - len(pendientes)} factura(s) ya respondidas"
            + (f" ({copiadas} en otra ventana o corrida)." if copiadas else ".")
        )
    _ubicar(page, textos, pendientes, avance, salida, tambien=toda)
    detenido = ""
    for i, factura in enumerate(pendientes, start=1):
        entrada = avance.indice.get(factura) or {}
        if not entrada.get("href"):
            avance.anotar(
                factura,
                {
                    "estado": NO_ENCONTRADA,
                    "detalle": entrada.get("nota") or "no aparece en el buscador con ningún código",
                },
            )
            logger.info(f"[{i}/{len(pendientes)}] {factura}: no la encontré en el buscador.")
            continue
        logger.info(f"[{i}/{len(pendientes)}] {factura} …")
        try:
            registro = responder_factura(
                page, entrada["href"], factura, textos, carpeta, modo_guardar=modo_guardar
            )
        except ErrorPortal as e:
            avance.anotar(factura, {"estado": ERROR, "detalle": str(e)})
            _pantallazo(page, carpeta / "ERRORES", f"{factura}_error")
            detenido = str(e)
            break
        except PlaywrightError as e:
            if _cerrada(e):
                raise ErrorPortal(
                    "Se cerró el navegador. Lo ya guardado quedó guardado: corra el mismo comando "
                    "y sigue donde iba."
                ) from e
            avance.anotar(factura, {"estado": ERROR, "detalle": _primera_linea(e)})
            _pantallazo(page, carpeta / "ERRORES", f"{factura}_error")
            continue
        avance.anotar(factura, registro)
        logger.info(
            f"[{i}/{len(pendientes)}] {factura}: {registro['estado']}, {registro['guardados']} "
            f"ítems guardados en {registro['segundos']} s."
        )
        if registro.get("detenido"):
            detenido = f"{factura}: {registro['detenido']}"
            break
    cifras = escribir_informe_guardado(
        carpeta / f"RESPUESTAS_NUEVA_EPS_{datetime.now():%d%m%Y}{_nombre_parte(parte)}.xlsx",
        facturas,
        avance,
        "MASIVO" + (f" parte {parte[0]} de {parte[1]}" if parte else ""),
    )
    cifras["detenido"] = detenido
    return cifras


# ─── Arranque ───────────────────────────────────────────────────────────────


def abrir_navegador(p: Any, args: argparse.Namespace) -> tuple[Any, Any, Any, bool]:
    """Devuelve (navegador, contexto, pestaña, es_el_chrome_del_auditor)."""
    if args.cdp:
        candidatos = [args.cdp]
        if "localhost" in args.cdp:
            candidatos.append(args.cdp.replace("localhost", "127.0.0.1"))
        ultimo: BaseException | None = None
        for url in candidatos:
            try:
                navegador = p.chromium.connect_over_cdp(url)
                break
            except PlaywrightError as e:
                ultimo = e
        else:
            raise ErrorPortal(f"No me pude conectar al Chrome de {args.cdp}: {ultimo}")
        contexto = navegador.contexts[0] if navegador.contexts else navegador.new_context()
        host = urlparse(PORTAL_BASE).netloc
        page = next((pg for pg in contexto.pages if host in pg.url), None) or contexto.new_page()
        return navegador, contexto, page, True
    opciones: dict[str, Any] = {
        "headless": not args.con_cabeza,
        "slow_mo": 250 if args.lento else 0,
    }
    if args.canal:
        opciones["channel"] = args.canal
    navegador = p.chromium.launch(**opciones)
    contexto = navegador.new_context(
        accept_downloads=True,
        viewport={"width": 1500, "height": 900},
        locale="es-CO",
        service_workers="block",  # que nada se salte el bloqueo de envíos de la sonda
    )
    return navegador, contexto, contexto.new_page(), False


def _preparar_registro(archivo: Path) -> list[logging.Handler]:
    logger.setLevel(logging.INFO)
    formato = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%H:%M:%S")
    archivo.parent.mkdir(parents=True, exist_ok=True)
    manejadores: list[logging.Handler] = [
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(archivo, encoding="utf-8"),
    ]
    for m in manejadores:
        m.setFormatter(formato)
        logger.addHandler(m)
    return manejadores


def _cerrar_registro(manejadores: list[logging.Handler]) -> None:
    for m in manejadores:
        logger.removeHandler(m)
        with contextlib.suppress(Exception):
            m.close()


def construir_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="Robot de respuesta de glosas de NUEVA EPS en FACTRAMED (ver el docstring).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    modo = ap.add_mutually_exclusive_group(required=True)
    modo.add_argument(
        "--reconocer", action="store_true", help="toma nota de las pantallas; no guarda nada"
    )
    modo.add_argument(
        "--simulacro", action="store_true", help="lee la lista y arma el plan; no guarda nada"
    )
    modo.add_argument(
        "--piloto", action="store_true", help="GUARDA: una factura (--solo), por defecto 1 ítem"
    )
    modo.add_argument(
        "--masivo", action="store_true", help="GUARDA: toda la lista, solo tras un piloto bien"
    )
    cuales = ap.add_mutually_exclusive_group()
    cuales.add_argument(
        "--lista", type=Path, help="Excel .xlsx o texto con los números HUS (NE-03)"
    )
    cuales.add_argument("--facturas", help="facturas separadas por coma: HUS564579,HUS564087")
    cuales.add_argument("--solo", help="una sola factura")
    ap.add_argument("--hoja", help="la hoja del Excel de la lista (por defecto, la primera)")
    ap.add_argument("--agrupador", default="", help="--reconocer: con cuál agrupador buscar")
    ap.add_argument(
        "--max-facturas", type=int, default=0, help="--simulacro y --masivo: solo las primeras N"
    )
    ap.add_argument(
        "--max-items",
        type=int,
        default=MAX_ITEMS_PILOTO,
        help=f"--piloto: cuántos ítems contesta (por defecto {MAX_ITEMS_PILOTO}; 0 = todos)",
    )
    ap.add_argument(
        "--guardar",
        choices=FORMAS_DE_GUARDAR,
        default=GUARDAR_RAPIDO,
        help="rapido: dentro de la página, con las funciones del portal (versión D); "
        "ventana: con el ratón, paso por paso (versión C)",
    )
    ap.add_argument(
        "--parte",
        help="--masivo en varias ventanas: 1/3 es la primera de tres (cada una su pedazo)",
    )
    ap.add_argument("--salida", type=Path, help="carpeta de salida (por defecto NUEVA EPS <fecha>)")
    ap.add_argument("--textos", type=Path, default=ARCHIVO_TEXTOS, help="archivo de textos (JSON)")
    ap.add_argument("--con-cabeza", action="store_true", help="muestra la ventana del navegador")
    ap.add_argument(
        "--entrar-a-mano",
        action="store_true",
        help="usted entra al portal en la ventana del navegador; el robot no pide ni escribe claves",
    )
    ap.add_argument("--lento", action="store_true", help="más despacio, para mirar")
    ap.add_argument("--canal", choices=["chrome", "msedge"], help="usar el Chrome o el Edge del PC")
    ap.add_argument("--cdp", help="conectarse a un Chrome ya abierto: http://127.0.0.1:9222")
    ap.add_argument("--log", type=Path, help="archivo del registro (por defecto, en la salida)")
    return ap


def _lista_pedida(args: argparse.Namespace) -> ListaFacturas | None:
    if args.lista:
        return leer_lista_facturas(args.lista, args.hoja)
    if args.facturas:
        return facturas_de_texto(args.facturas)
    if args.solo:
        return facturas_de_texto(args.solo)
    return None


def main(argv: list[str] | None = None) -> int:
    with contextlib.suppress(Exception):
        sys.stdout.reconfigure(errors="replace")  # type: ignore[attr-defined]
    args = construir_parser().parse_args(argv)
    _AVISO["revisado"] = False  # cada corrida revisa el aviso al entrar
    try:
        textos = cargar_textos(args.textos)
        lista = _lista_pedida(args)
        parte = leer_parte(args.parte) if args.parte else None
    except ErrorDeConfiguracion as e:
        print(f"ERROR: {e}")
        return 2
    if parte and not args.masivo:
        print("ERROR: --parte es solo para el masivo (--masivo --lista … --parte 1/3).")
        return 2
    if (args.simulacro or args.masivo or args.piloto) and not lista:
        print("ERROR: falta la lista de facturas (NE-03): --lista <archivo>, --facturas o --solo.")
        return 2
    if lista is not None and not lista.facturas:
        print(f"ERROR: en {lista.origen} no hay ningún número de factura HUS.")
        return 2
    if args.piloto and len(lista.facturas) != 1:
        print("ERROR: el piloto es de UNA sola factura (G-31): use --solo HUS…")
        return 2
    if args.piloto or args.masivo:
        largos = textos.demasiado_largos()
        if largos:
            print(
                f"ERROR: estos textos no caben en las {textos.tope} letras del campo del portal: "
                f"{largos}. El robot no los recorta (NE-06)."
            )
            return 2
    salida = args.salida or carpeta_de_salida()
    if args.masivo and not (salida / "piloto_ok.json").is_file():
        print(
            "ERROR: el masivo arranca solo después de un piloto que salió bien ese mismo día "
            f"(G-31). No encuentro {salida / 'piloto_ok.json'}.\n"
            "Corra primero:  py responder_glosas_nueva_eps.py --piloto --solo HUS… --con-cabeza "
            "--entrar-a-mano"
        )
        return 2
    if args.masivo:
        probado: dict = {}
        with contextlib.suppress(OSError, ValueError):
            leido = json.loads((salida / "piloto_ok.json").read_text(encoding="utf-8"))
            if isinstance(leido, dict):
                probado = leido
        # Un piloto_ok.json sin «modo_guardar» es de la versión C, que guardaba con el ratón.
        forma = probado.get("modo_guardar") or GUARDAR_VENTANA
        if forma != args.guardar:
            print(
                f"ERROR: el piloto de hoy se hizo guardando «{forma}» y este masivo guardaría "
                f"«{args.guardar}». Cada forma de guardar necesita su propio piloto (G-31).\n"
                "Corra primero:  py responder_glosas_nueva_eps.py --piloto --solo HUS… "
                + (f"--guardar {args.guardar} " if args.guardar != GUARDAR_RAPIDO else "")
                + "--con-cabeza --entrar-a-mano"
            )
            return 2
    solo = lista.facturas[0] if (args.reconocer and lista) else ""
    modo = (
        "RECONOCIMIENTO"
        if args.reconocer
        else "SIMULACRO"
        if args.simulacro
        else "PILOTO"
        if args.piloto
        else "MASIVO"
    )
    carpeta = salida / modo
    registro = args.log or (
        carpeta / f"robot_nueva_eps_{datetime.now():%H%M%S}{_nombre_parte(parte)}.log"
    )
    manejadores = _preparar_registro(registro)
    try:
        logger.info(f"Robot NUEVA EPS FACTRAMED, versión {VERSION}.")
        logger.info(f"Lo que produzca queda en: {carpeta}")
        if args.piloto or args.masivo:
            logger.info(
                f"Forma de guardar: {args.guardar}"
                + (
                    " (dentro de la página, con las funciones del portal)."
                    if args.guardar == GUARDAR_RAPIDO
                    else " (con el ratón, paso por paso)."
                )
            )
        if lista is not None:
            logger.info(
                f"Lista: {len(lista.facturas)} factura(s), de {lista.origen}."
                + (f" Repetidas: {lista.repetidas}." if lista.repetidas else "")
                + (
                    f" No son número de factura: {lista.descartadas[:10]}."
                    if lista.descartadas
                    else ""
                )
            )
        _exigir_playwright()
        a_mano = bool(args.entrar_a_mano)
        if a_mano and not (args.con_cabeza or args.cdp):
            logger.error(
                "Para entrar a mano hace falta ver la ventana del navegador: agregue --con-cabeza."
            )
            return 2
        usuario = clave = ""
        if not args.cdp and not a_mano:
            usuario, clave = cargar_credenciales()
        red = Red()
        avisos: list[dict] = []
        with sync_playwright() as p:
            navegador, contexto, page, es_cdp = abrir_navegador(p, args)
            page.set_default_timeout(30000)
            page.set_default_navigation_timeout(90000)
            page.on("dialog", _politica_de_avisos(avisos))
            page.on("request", red.al_pedir)
            try:
                if not (es_cdp and hay_sesion(page)):
                    if es_cdp and not a_mano and not usuario:
                        usuario, clave = cargar_credenciales()
                    # Con la ventana a la vista, si el usuario o la clave no sirven, el robot
                    # espera a que se corrijan en la ventana en vez de cerrarse.
                    ventana = bool(args.con_cabeza or es_cdp)
                    iniciar_sesion(page, usuario, clave, a_mano=a_mano, puede_esperar=ventana)
                atender_aviso(page)
                _AVISO["revisado"] = True
                if args.reconocer:
                    informe = reconocer(page, carpeta, textos, red, args.agrupador, solo)
                    informe["avisos_del_navegador"] = avisos
                    _guardar_json(carpeta / "informe_reconocimiento.json", informe)
                    _leeme_reconocimiento(carpeta, informe)
                    logger.info(f"Listo. Mande a Claude la carpeta {carpeta} (comprimida).")
                elif args.piloto:
                    cifras = piloto(
                        page,
                        carpeta,
                        salida,
                        lista.facturas[0],
                        textos,
                        args.max_items,
                        args.guardar,
                    )
                    _leeme_guardado(carpeta, cifras, "Piloto", lista)
                    if cifras["piloto_ok"]:
                        logger.info(
                            f"Piloto BIEN: {cifras[GUARDADO]} ítem(s) guardados y confirmados al "
                            f"recargar, {cifras['segundos_por_item']} s por ítem. Revíselos en el "
                            "portal antes del masivo."
                        )
                        return 0
                    logger.error(
                        "El piloto NO salió bien: el masivo no va a arrancar. Mire el informe "
                        f"{cifras['informe']} y la carpeta EVIDENCIA."
                    )
                    return 1
                elif args.masivo:
                    cifras = masivo(
                        page,
                        carpeta,
                        salida,
                        lista,
                        textos,
                        args.max_facturas,
                        args.guardar,
                        parte,
                    )
                    _leeme_guardado(
                        carpeta,
                        cifras,
                        "Masivo" + (f" parte {parte[0]} de {parte[1]}" if parte else ""),
                        lista,
                    )
                    logger.info(
                        f"Listo: {cifras[RESPONDIDA]} factura(s) respondidas del todo, "
                        f"{cifras[PARCIAL]} a medias, {cifras['no_encontradas']} sin encontrar. "
                        f"{cifras[GUARDADO]} ítems guardados. Informe: {cifras['informe']}"
                    )
                    if cifras["detenido"]:
                        logger.error(f"Se detuvo: {cifras['detenido']}")
                    if cifras["detenido"] or cifras[PARCIAL] or cifras["con_error"]:
                        return 1  # el mismo comando sigue con lo que falta
                else:
                    cifras = simulacro(page, carpeta, lista, textos, args.max_facturas)
                    _leeme_simulacro(carpeta, cifras, lista)
                    logger.info(
                        f"Listo. {cifras['leidas']} de {cifras['facturas']} factura(s) leídas: "
                        f"{cifras[POR_CONTESTAR]} ítems por contestar, {cifras[NO_SE_CONTESTA]} que "
                        f"no se contestan. El plan está en {cifras['plan']}"
                    )
                    if cifras["no_encontradas"] or cifras["con_error"]:
                        logger.warning(
                            f"{cifras['no_encontradas']} sin encontrar y {cifras['con_error']} con "
                            "error: están en la hoja NO_ENCONTRADAS del plan."
                        )
                    if cifras["con_error"]:
                        return 1  # el mismo comando reintenta las que fallaron
            except ErrorPortal as e:
                logger.error(str(e))
                _pantallazo(page, carpeta / "ERRORES", f"error_{datetime.now():%H%M%S}")
                return 1
            finally:
                with contextlib.suppress(Exception):
                    if es_cdp:
                        navegador.close()  # con --cdp solo se desconecta: el Chrome queda abierto
                    else:
                        contexto.close()
                        navegador.close()
        return 0
    except KeyboardInterrupt:
        logger.warning(
            "Detenido a mano. Lo ya hecho quedó guardado: el mismo comando sigue donde iba."
        )
        return 1
    finally:
        _cerrar_registro(manejadores)


def _leeme_reconocimiento(carpeta: Path, informe: dict) -> Path:
    sonda = informe.get("sonda") or {}
    texto = sonda.get("texto") or {}
    lineas = [
        "QUÉ ES",
        "El reconocimiento del portal FACTRAMED de NUEVA EPS. El robot entró, abrió el",
        "buscador, buscó con un agrupador, abrió una factura y tomó nota de cada pantalla.",
        "NO GUARDÓ NADA: mientras probó la lista del primer ítem, todo envío al portal",
        "estuvo bloqueado. Después recargó la factura, que quedó como estaba.",
        "",
        "LO QUE VIO",
        f"- Agrupadores del portal: {', '.join(informe.get('agrupadores_del_portal', [])[1:])}",
        f"- Búsqueda sin código: {(informe.get('busqueda_sin_codigo') or {}).get('filas')} factura(s).",
        f"- Factura abierta: {(informe.get('factura') or {}).get('numero')}, con "
        f"{(informe.get('factura') or {}).get('items_leidos')} ítems leídos.",
        f"- Prueba de la opción: {'hecha' if sonda.get('hecha') else 'no se hizo'}."
        + (
            f" Se abrió «{(sonda.get('ventana') or {}).get('titulo')}», con un campo de "
            f"{(sonda.get('ventana') or {}).get('tope')} letras."
            if (sonda.get("ventana") or {}).get("visible")
            else ""
        )
        + (f" Envíos atajados: {len(sonda.get('bloqueadas', []))}." if sonda.get("hecha") else ""),
    ]
    if texto:
        lineas.append(
            f"- El texto de {sonda.get('agrupador')} tiene {texto.get('letras_del_texto')} letras; "
            f"el campo se quedó con {texto.get('letras_que_quedaron')}"
            + (f" (tope del campo: {texto['maxlength']})." if texto.get("maxlength") else ".")
        )
    lineas += [
        "",
        "LO QUE HAY EN ESTA CARPETA",
        "- 01_ a 08_*.png: pantallazos de cada paso.",
        "- estructura_*.json: las listas, botones y campos de cada pantalla.",
        "- esqueleto_*.html: la forma de cada pantalla, con el texto libre tapado",
        "  (letras = x, números = 9).",
        "- scripts_*.txt: pedazos del código de la página que hablan de guardar o enviar.",
        "- informe_reconocimiento.json: el resumen, con lo que se atajó.",
        "- items_<factura>.json: los ítems de la factura abierta y qué se haría con cada uno.",
        "- robot_nueva_eps_*.log: el registro de la corrida.",
        "",
        "QUÉ SIGUE",
        "Comprima esta carpeta y mándesela a Claude. Con eso se arma el paso de guardar.",
        "Revise antes los pantallazos: si alguno muestra datos de un paciente, bórrelo.",
    ]
    return escribir_leeme(carpeta, "Reconocimiento", lineas)


def _leeme_guardado(carpeta: Path, cifras: dict, que_es: str, lista: ListaFacturas) -> Path:
    lineas = [
        "QUÉ ES",
        f"El {que_es.lower()} de la respuesta de glosas de NUEVA EPS en FACTRAMED. ESTE SÍ GUARDÓ",
        "en el portal. En cada ítem que se contesta escogió «Subsanada (Glosa o devolución no",
        "aceptada)» (NE-01), escribió el texto de su agrupador (NE-06) y puso el valor glosado",
        "completo (NE-07). Un ítem cuenta como guardado solo si se ve respondido al recargar la",
        "factura (G-30).",
        "",
        "LAS CIFRAS",
        f"- Facturas: {cifras['facturas']}, de {lista.origen}.",
        f"  - Respondidas del todo: {cifras[RESPONDIDA]}. A medias: {cifras[PARCIAL]}.",
        f"  - Sin encontrar en el buscador: {cifras['no_encontradas']}. Con error: "
        f"{cifras['con_error']}.",
        f"- Ítems guardados y confirmados al recargar: {cifras[GUARDADO]}.",
        f"- Ítems que no se guardaron: {cifras[NO_GUARDADO]}. Sin confirmar: {cifras[SIN_CONFIRMAR]}.",
        f"- Ya estaban respondidos antes: {cifras['ya_respondidos']}.",
        f"- No se contestan: CALIDAD y SEGUIMIENTO {cifras[NO_SE_CONTESTA]}; SO3701, que pide el ID",
        f"  de entrega de MIPRES, {cifras[REQUIERE_ID_ENTREGA]}; sin regla {cifras[SIN_REGLA]}.",
    ]
    if cifras.get("detenido"):
        lineas += ["", f"SE DETUVO: {cifras['detenido']}"]
    if que_es == "Piloto":
        lineas += [
            "",
            "QUÉ SIGUE",
            "Revise en el portal la factura del piloto: el ítem tiene que decir «Respuesta a",
            "glosa: 999» con el texto completo.",
            "- Si está bien, corra el masivo (opción 4 del lanzador).",
            "- Si no, no corra el masivo y mándele a Claude esta carpeta.",
        ]
    lineas += [
        "",
        "LO QUE HAY EN ESTA CARPETA",
        f"- {Path(cifras['informe']).name}: una fila por factura (RESUMEN) y una por ítem",
        "  (ITEMS), lo que no se contesta (NO_SE_CONTESTAN) y lo no encontrado.",
        "- EVIDENCIA\\<factura>_cierre.png: la factura recargada después de guardar.",
        "- avance_*.json: lo ya hecho. Si la corrida se cortó, el mismo comando sigue donde",
        "  iba: lo ya respondido no se vuelve a tocar.",
    ]
    return escribir_leeme(carpeta, que_es, lineas)


def _leeme_simulacro(carpeta: Path, cifras: dict, lista: ListaFacturas) -> Path:
    lineas = [
        "QUÉ ES",
        "El simulacro de la respuesta de glosas de NUEVA EPS en FACTRAMED. El robot buscó",
        "cada factura de la lista, la abrió y leyó sus ítems. NO ESCRIBIÓ NADA en el portal.",
        "",
        "LAS CIFRAS",
        f"- Lista: {cifras['facturas']} factura(s), de {lista.origen}.",
        f"- Leídas: {cifras['leidas']}. Sin encontrar: {cifras['no_encontradas']}. "
        f"Con error: {cifras['con_error']}.",
        f"- Ítems leídos: {cifras['items']}.",
        f"  - Por contestar (opción NE-01 y el texto de su agrupador): {cifras[POR_CONTESTAR]}.",
        f"  - No se contestan (CALIDAD y SEGUIMIENTO A LOS ACUERDOS, NE-04): {cifras[NO_SE_CONTESTA]}.",
        f"  - SO3701, que pide el ID de entrega de MIPRES (se contestan a mano, NE-07): "
        f"{cifras[REQUIERE_ID_ENTREGA]}.",
        f"  - Ya tenían respuesta (no se tocan): {cifras[YA_RESPONDIDO]}.",
        f"  - Sin regla o bloqueados (revisar a mano): {cifras[SIN_REGLA] + cifras[BLOQUEADO]}.",
        f"- Facturas con alerta (el portal dice un número de glosas y el robot leyó otro): "
        f"{cifras['con_alerta']}.",
        "",
        "LO QUE HAY EN ESTA CARPETA",
        f"- {Path(cifras['plan']).name}: el plan. Hojas: RESUMEN, ITEMS, NO_SE_CONTESTAN",
        "  (para las médicas y SEGUIMIENTO), NO_ENCONTRADAS y TEXTOS.",
        "- avance_simulacro.json: lo ya leído. Si la corrida se cortó, el mismo comando",
        "  sigue donde iba.",
        "- ERRORES\\: pantallazo de cada factura que falló.",
        "",
        "QUÉ SIGUE",
        "Guardar las respuestas (piloto de una factura y masivo) se habilita cuando el",
        "reconocimiento muestre cómo guarda el portal.",
    ]
    return escribir_leeme(carpeta, "Simulacro", lineas)


if __name__ == "__main__":
    sys.exit(main())
