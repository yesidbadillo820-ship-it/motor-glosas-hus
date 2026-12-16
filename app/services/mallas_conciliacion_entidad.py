"""Las «mallas» de conciliación de la entidad: su trabajo, dentro de la mesa.

QUÉ ES. Hay entidades que no se sientan a la mesa renglón por renglón: mandan
su trabajo de conciliación ya hecho. La SECRETARÍA DE SALUD DE SANTANDER
(SSS) manda un Excel por radicado —la «malla»—, cada uno en su carpeta con
el PDF al lado. En cada renglón viene la factura, la glosa inicial de cada
auditoría (base de datos, médica, odontológica y financiera) y, al frente,
su conciliación: cuánto acepta la IPS, cuánto acepta la SSS (lo que LEVANTA)
y cuánto queda sin conciliar (lo RATIFICADO).

Caso real (19-10-2026): 130 mallas de la SSS. Pedido de Yesid ese día:
«necesito unir todos estos 130 exceles y llevarlos a la hoja de trabajo que
estamos manejando nosotros … y colocarle algo para cuando sea así y envíen
un trabajo de estos él abra una mesa de trabajo, rellene los datos y deje
lista el acta solo para descargar y listo».

EL CAMINO:

    leer_mallas()      los Excel (o el .zip con las carpetas) -> decisiones
    aplicar_a_mesa()   cada decisión, en su renglón de la mesa

LO QUE NO HACE, a propósito:

  · no pisa lo que ya se decidió en la mesa: si coincide, cuenta como «ya
    estaba igual»; si no, se devuelve con los dos valores;
  · no adivina: si la glosa no se puede ubicar en UN renglón de la mesa, o
    las cifras no cuadran con lo que entra a la mesa, o la malla trae algo
    raro (segunda instancia, valores negativos, más aceptado que glosado),
    el renglón queda en «revisar» con las cifras a la vista;
  · no arma la frase del acta por su cuenta: escribe con
    `mesa_conciliacion.guardar_linea`, así que el ratificado y la frase
    salen con las reglas de la mesa (MC-01 a MC-07) y con el tipo de
    entidad de la mesa (EPS o ASEGURADORA).

LAS COLUMNAS SE UBICAN POR SUS RÓTULOS, no por letras fijas (ver
`ubicar_columnas`): los bloques por la fila de sub-bloques («AUDITORIA
FINANCIERA», «CONCILIACION FINANCIERA») y las columnas por la fila de
encabezados («SUB TOTAL GLOSA FINANCIERA», «VALOR ACEPTADO SSS»). Con el
formato de 2025 dan las letras de siempre (FACTURA en O, la financiera en
BH:BJ y su conciliación en CE:CH), y una columna de más o de menos no
corre los valores a la casilla de al lado.
"""

from __future__ import annotations

import itertools
import os
import re
import zipfile
from collections import defaultdict
from dataclasses import dataclass, field
from io import BytesIO
from typing import Any, Iterable, Iterator, Optional

from openpyxl.utils import column_index_from_string, get_column_letter

from app.core.logging_utils import logger
from app.models.db import MESA_CERRADA
from app.services import acta_conciliacion_armar as armador
from app.services import mesa_conciliacion as mesa_svc
from app.utils.moneda import parse_valor_cop
from app.services.tramos import _NO_EXISTE

# ── Límites (un .zip pequeño puede desinflarse en gigas: «zip bomba») ────
MAX_BYTES_ZIP = 100 * 1024 * 1024
MAX_ENTRADAS_ZIP = 2000
MAX_DESCOMPRIMIDO_ZIP = 300 * 1024 * 1024
MAX_BYTES_EXCEL = 30 * 1024 * 1024
# Un .xlsx también es un zip: desinflado tampoco puede pasar de esto.
MAX_DESCOMPRIMIDO_EXCEL = 300 * 1024 * 1024
# Todo lo de un mismo envío junto (los Excel sueltos y lo desinflado de
# TODOS los .zip): diez .zip que pasan cada uno su control no pueden sumar
# gigas en la memoria del motor.
MAX_TOTAL_ENVIO = 300 * 1024 * 1024

_EXCEL = (".xlsx", ".xlsm")
_EXCEL_VIEJO = ".xls"
_ZIP = ".zip"
# Los primeros bytes de un .xls viejo (formato OLE de Office 97-2003).
_FIRMA_XLS_VIEJO = b"\xd0\xcf\x11\xe0"

# Pesos: lo que no pasa de un centavo es igual.
_TOL = 0.01
# Hasta qué fila se buscan los encabezados de la malla (vienen en la 8-11).
_FILAS_DE_ENCABEZADO = 30
_LISTA_MAXIMA = 200

# Los cuatro bloques de la malla, y cómo se reconocen en sus títulos.
BLOQUE_BASE_DE_DATOS = "BASE DE DATOS"
BLOQUE_MEDICA = "MEDICA"
BLOQUE_ODONTOLOGICA = "ODONTOLOGICA"
BLOQUE_FINANCIERA = "FINANCIERA"
BLOQUES = (BLOQUE_BASE_DE_DATOS, BLOQUE_MEDICA, BLOQUE_ODONTOLOGICA, BLOQUE_FINANCIERA)


class MallasRechazadas(ValueError):
    """Lo subido no se puede leer. El mensaje es para el auditor."""


class ArchivoMuyGrande(MallasRechazadas):
    """Pasa de los límites (un .zip enorme, o uno que se desinfla de más)."""


class NoEsMalla(ValueError):
    """El libro no tiene la forma de una malla. El mensaje dice por qué."""


# ═══════════════════════════════════════════════════════════════════════
#  Lo que se lee
# ═══════════════════════════════════════════════════════════════════════


@dataclass(frozen=True)
class Bloque:
    """Una pareja glosa → conciliación de la malla, con sus columnas (1 = A)."""

    tipo: str
    general: int
    especifica: Optional[int]
    subtotal: int
    observacion: int
    acepta_ips: int
    acepta_sss: int
    sin_conciliar: Optional[int]


@dataclass
class Formato:
    """Dónde está cada cosa en una malla."""

    hoja: str
    fila_encabezados: int
    prefijo: Optional[int]
    factura: int
    bloques: list[Bloque]
    # Bloques de glosa que no tienen su conciliación al frente (tipo, subtotal).
    solo_glosa: list[tuple[str, int]] = field(default_factory=list)
    segunda_instancia: list[int] = field(default_factory=list)
    ultima_instancia: list[int] = field(default_factory=list)
    # La casilla del radicado: la de al lado del rótulo «RADICADO:» (B5).
    radicado: Optional[tuple[int, int]] = None
    # La respuesta de la IPS a la glosa inicial (fila 8): «VALOR ACEPTADO POR
    # LA IPS» (BQ) y «VALOR NO ACEPTADO POR LA IPS» (BR).
    respuesta_acepta_ips: Optional[int] = None
    respuesta_no_acepta_ips: Optional[int] = None

    def letras(self) -> dict[str, Any]:
        """Las columnas en letras de Excel, para comprobarlas a la vista."""

        def le(c: Optional[int]) -> str:
            return get_column_letter(c) if c else ""

        return {
            "prefijo": le(self.prefijo),
            "factura": le(self.factura),
            "radicado": (f"{le(self.radicado[1])}{self.radicado[0]}" if self.radicado else ""),
            "segunda_instancia": [le(c) for c in self.segunda_instancia],
            "ultima_instancia": [le(c) for c in self.ultima_instancia],
            "respuesta_acepta_ips": le(self.respuesta_acepta_ips),
            "respuesta_no_acepta_ips": le(self.respuesta_no_acepta_ips),
            "bloques": {
                b.tipo: {
                    "general": le(b.general),
                    "especifica": le(b.especifica),
                    "subtotal": le(b.subtotal),
                    "observacion": le(b.observacion),
                    "acepta_ips": le(b.acepta_ips),
                    "acepta_sss": le(b.acepta_sss),
                    "sin_conciliar": le(b.sin_conciliar),
                }
                for b in self.bloques
            },
        }


@dataclass
class Decision:
    """Lo que la entidad decidió de UNA glosa: un bloque con glosa de un renglón."""

    archivo: str
    fila: int
    radicado: str
    factura: str
    factura_clave: str
    bloque: str
    cod_glosa: str
    tipificacion: str
    objecion_general: str
    motivo: str
    valor_glosado: float
    acepta_ips: float
    # Lo que acepta la SSS es lo que LEVANTA la entidad.
    levanta_entidad: float
    # Lo que queda sin conciliar es lo RATIFICADO (recalculado, no leído).
    sin_conciliar: float
    observacion: str
    avisos: list[str] = field(default_factory=list)
    # Por qué no se puede escribir sola en la mesa. Vacío: se puede.
    bloqueo: str = ""
    # Los otros archivos que traen la misma glosa.
    tambien_en: list[str] = field(default_factory=list)
    # Lo que la IPS aceptó al responder la glosa inicial, según la malla
    # («VALOR ACEPTADO POR LA IPS», BQ): es del RENGLÓN (la factura), no de
    # cada bloque.
    aceptado_en_respuesta: float = 0.0

    def a_dict(self) -> dict:
        return {
            "archivo": self.archivo,
            "fila": self.fila,
            "radicado": self.radicado,
            "factura": self.factura,
            "bloque": self.bloque,
            "cod_glosa": self.cod_glosa,
            "valor_glosado": self.valor_glosado,
            "acepta_ips": self.acepta_ips,
            "levanta_entidad": self.levanta_entidad,
            "sin_conciliar": self.sin_conciliar,
            "observacion": self.observacion,
            "avisos": list(self.avisos),
        }


@dataclass
class Lectura:
    """Todo lo leído de lo que subió el auditor."""

    archivos_leidos: list[str] = field(default_factory=list)
    no_mallas: list[dict] = field(default_factory=list)
    decisiones: list[Decision] = field(default_factory=list)
    # Avisos que no son de una glosa: una malla sin renglones, una factura
    # sin valor glosado… {archivo, fila, factura, motivo}.
    avisos: list[dict] = field(default_factory=list)
    # Lo que venía en el .zip y no es Excel (los PDF de cada carpeta).
    saltados: int = 0


# ═══════════════════════════════════════════════════════════════════════
#  Textos y números
# ═══════════════════════════════════════════════════════════════════════


def _norm(valor: Any) -> str:
    """Mayúsculas, sin tildes y con un solo espacio: así se comparan rótulos."""
    return re.sub(r"\s+", " ", armador._sin_tildes(valor)).strip()


def _texto(valor: Any) -> str:
    """Lo escrito en una celda, limpio de espacios de más."""
    if valor is None:
        return ""
    return re.sub(r"\s+", " ", str(valor)).strip()


def _sin_punto_cero(valor: Any) -> str:
    """Un número leído de Excel, como texto: 20259999000001 y no
    «20259999000001.0» ni «2.0259999000001e13»."""
    if isinstance(valor, bool) or valor is None:
        return ""
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    if isinstance(valor, int):
        return str(valor)
    texto = str(valor).strip()
    return texto[:-2] if re.fullmatch(r"\d+\.0", texto) else texto


def codigo_de_la_objecion(texto: Any) -> str:
    """El código de glosa de la «OBJECION GENERAL».

    «FA06      03 - SE COBRAN DISPOSITIVOS…» → «FA0603»; «SO08 01 - …» →
    «SO0801». «3 02 - Consultas…» es del manual anterior (concepto 3,
    soportes; 02, consultas): «302», como lo escribe la hoja de trabajo. No
    se traduce a un código nuevo.
    """
    cod = armador.cod_glosa_normalizado(texto)
    if cod:
        return cod
    m = re.match(r"\s*([1-9])\s*(\d{2})(?!\d)", str(texto or ""))
    if m:
        return armador.codigo_del_manual_anterior(m.group(1) + m.group(2))
    return armador.codigo_del_manual_anterior(texto)


def tipificacion_de_la_objecion(texto: Any) -> str:
    """La tipificación que la malla escribe al final de la objeción general:
    «… - SOPORTES», «… - FACTURACION-DISPOSITIVOS MÉDICOS» → FACTURACION.
    Solo si es una de las del acta; si no, vacío."""
    partes = [p for p in re.split(r"\s+-\s+", _norm(texto)) if p.strip()]
    if len(partes) < 2:
        return ""
    tip = armador.tipificacion_escrita(re.split(r"[-\s]", partes[-1].strip())[0])
    return tip if tip in armador.TIPIFICACION_POR_FAMILIA.values() else ""


def codigos_compatibles(
    cod_malla: str, tipificacion_malla: str, cod_mesa: str, tipificacion_mesa: str = ""
) -> bool:
    """La glosa de la malla puede ser la del renglón de la mesa por su código.

    · Si a uno de los dos le falta el código, el código no decide.
    · Igual, es la misma.
    · La hoja de trabajo a veces le antepone la familia al código del manual
      anterior: la malla dice «3 02 - … - SOPORTES» y la mesa «SO0302» (caso
      real, acta de la SSS del 19-10-2026). Se acepta si los dígitos son los
      mismos Y la tipificación escrita del código viejo es la familia del
      nuevo. Sin la tipificación escrita no se acepta: el «3» del manual
      anterior es SOPORTES y no TARIFAS, y los dígitos solos no lo dicen
      («302» y «TA0302» no son la misma glosa). Lo mismo al revés (malla con
      el código nuevo, mesa con el viejo): la tipificación es la del renglón.
    """
    malla = (cod_malla or "").strip().upper()
    mesa = (cod_mesa or "").strip().upper()
    if not malla or not mesa or malla == mesa:
        return True
    viejo, nuevo = re.compile(r"\d{3}"), re.compile(r"[A-Z]{2}0\d{3}")
    if viejo.fullmatch(malla) and nuevo.fullmatch(mesa):
        familia = armador.TIPIFICACION_POR_FAMILIA.get(mesa[:2], "")
        return mesa[3:] == malla and bool(tipificacion_malla) and familia == tipificacion_malla
    if viejo.fullmatch(mesa) and nuevo.fullmatch(malla):
        familia = armador.TIPIFICACION_POR_FAMILIA.get(malla[:2], "")
        tip_mesa = armador.tipificacion_escrita(tipificacion_mesa)
        return malla[3:] == mesa and bool(tip_mesa) and familia == tip_mesa
    return False


# Una fórmula de sumas y restas de celdas del mismo libro: «=BJ12-CF12-CG12».
_TERMINO = r"(?:\$?[A-Z]{1,3}\$?\d+|\d+(?:\.\d+)?)"
_FORMULA_SIMPLE = re.compile(rf"^=\s*[+-]?\s*{_TERMINO}(?:\s*[+-]\s*{_TERMINO})*\s*$")
_PIEZA = re.compile(r"([+-]?)\s*(?:\$?([A-Z]{1,3})\$?(\d+)|(\d+(?:\.\d+)?))")
_PESOS_ESCRITOS = re.compile(r"-?\$?\s*(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d{1,2})?")


class _Hoja:
    """La hoja de la malla, con sus valores guardados y, solo si hace falta,
    sus fórmulas.

    Las casillas de «sin conciliar» y los totales son fórmulas. Si el libro
    no lo guardó Excel (lo generó otro programa), la fórmula viene sin valor
    guardado: se lee como vacía. Para lo que sí hace falta (el subtotal, lo
    aceptado), una fórmula de sumas y restas se calcula aquí; cualquier otra
    se dice en voz alta en vez de tomarse como cero.
    """

    def __init__(self, contenido: bytes, hoja_valores: Any, nombre_hoja: str) -> None:
        self._contenido = contenido
        self.ws = hoja_valores
        self._nombre = nombre_hoja
        self._formulas: Any = None

    def _hoja_de_formulas(self) -> Any:
        if self._formulas is None:
            import openpyxl

            wb = openpyxl.load_workbook(BytesIO(self._contenido), data_only=False)
            self._formulas = wb[self._nombre]
        return self._formulas

    def guardado(self, fila: int, col: int) -> Optional[float]:
        """Lo que el libro trae guardado en la celda, sin calcular nada."""
        valor = self.ws.cell(fila, col).value
        numero, _ = self._a_numero(valor)
        return numero

    def numero(self, fila: int, col: int, profundidad: int = 0) -> tuple[Optional[float], str]:
        """`(valor, problema)`. Una celda vacía es `(None, "")`."""
        valor = self.ws.cell(fila, col).value
        if valor is not None:
            return self._a_numero(valor)
        formula = self._hoja_de_formulas().cell(fila, col).value
        if not (isinstance(formula, str) and formula.startswith("=")):
            return None, ""
        calculado = self._calcular(formula, profundidad)
        if calculado is None:
            return None, (
                f"la celda {get_column_letter(col)}{fila} tiene una fórmula sin valor guardado: "
                "abra el archivo en Excel y guárdelo"
            )
        return calculado, ""

    def _calcular(self, formula: str, profundidad: int) -> Optional[float]:
        if profundidad > 6 or not _FORMULA_SIMPLE.match(formula.upper()):
            return None
        total = 0.0
        for signo, letras, fila, constante in _PIEZA.findall(formula.upper()[1:]):
            if letras:
                valor, problema = self.numero(
                    int(fila), column_index_from_string(letras), profundidad + 1
                )
                if problema:
                    return None
                valor = valor or 0.0
            else:
                valor = float(constante)
            total += -valor if signo == "-" else valor
        return round(total, 2)

    @staticmethod
    def _a_numero(valor: Any) -> tuple[Optional[float], str]:
        if valor is None:
            return None, ""
        if isinstance(valor, bool):
            return None, "una casilla de pesos trae VERDADERO/FALSO"
        if isinstance(valor, (int, float)):
            return float(valor), ""
        texto = str(valor).strip()
        if not texto or texto == "-":
            return None, ""
        if texto.startswith("="):
            return None, "una fórmula sin valor guardado: abra el archivo en Excel y guárdelo"
        if not _PESOS_ESCRITOS.fullmatch(texto):
            return None, f"«{texto[:30]}» no se lee como pesos"
        return parse_valor_cop(texto), ""


# ═══════════════════════════════════════════════════════════════════════
#  Dónde está cada cosa
# ═══════════════════════════════════════════════════════════════════════


def _rotulos(ws: Any, hasta: int) -> dict[int, dict[int, str]]:
    """Los textos de las primeras filas, ya normalizados: {fila: {col: texto}}."""
    salida: dict[int, dict[int, str]] = {}
    for fila, valores in enumerate(ws.iter_rows(min_row=1, max_row=hasta, values_only=True), 1):
        salida[fila] = {c: _norm(v) for c, v in enumerate(valores, 1) if _norm(v)}
    return salida


def _tramos(ws: Any, fila: int, rotulos: dict[int, str]) -> list[tuple[str, int, int]]:
    """Los títulos de una fila con las columnas que abarcan: (título, desde, hasta).

    Lo que abarca un título es su celda combinada; si no está combinada,
    hasta antes del título siguiente."""
    combinadas = {r.min_col: r.max_col for r in ws.merged_cells.ranges if r.min_row == fila}
    columnas = sorted(rotulos)
    salida = []
    for i, col in enumerate(columnas):
        fin = combinadas.get(col)
        if fin is None:
            fin = columnas[i + 1] - 1 if i + 1 < len(columnas) else ws.max_column
        salida.append((rotulos[col], col, fin))
    return salida


def _tipo_de_bloque(titulo: str) -> str:
    if "BASE DE DATOS" in titulo:
        return BLOQUE_BASE_DE_DATOS
    if "ODONTOL" in titulo:
        return BLOQUE_ODONTOLOGICA
    if "MEDICA" in titulo:
        return BLOQUE_MEDICA
    if "FINANCIER" in titulo:
        return BLOQUE_FINANCIERA
    return ""


def _primera(fila: dict[int, str], desde: int, hasta: int, prueba: Any) -> Optional[int]:
    return next((c for c in range(desde, hasta + 1) if prueba(fila.get(c, ""))), None)


def _columnas_de_glosa(
    r10: dict[int, str], r11: dict[int, str], desde: int, hasta: int
) -> Optional[tuple[int, Optional[int], int]]:
    """(objeción general, objeción específica, subtotal) de un bloque de glosa:
    los de la observación AUDITADA, no los de la INFORMADA."""
    auditada = _primera(r10, desde, hasta, lambda t: t.startswith("OBSERVACION AUDITADA"))
    subtotal = _primera(
        r10, desde, hasta, lambda t: bool(re.match(r"SUB ?TOTAL", t)) and "INFORMAD" not in t
    )
    if auditada is None or subtotal is None:
        return None
    siguiente = _primera(r10, auditada + 1, hasta, bool) or hasta + 1
    general = _primera(r11, auditada, siguiente - 1, lambda t: t.startswith("OBJECION GENERAL"))
    especifica = _primera(
        r11, auditada, siguiente - 1, lambda t: t.startswith("OBJECION ESPECIFICA")
    )
    if especifica is None and auditada + 1 < siguiente:
        especifica = auditada + 1
    return general or auditada, especifica, subtotal


def _columnas_de_conciliacion(
    r10: dict[int, str], desde: int, hasta: int
) -> Optional[tuple[int, int, int, Optional[int]]]:
    """(observación, acepta IPS, acepta SSS, sin conciliar) de un bloque."""
    obs = _primera(r10, desde, hasta, lambda t: t.startswith("OBSERVACIO"))
    ips = _primera(r10, desde, hasta, lambda t: t.startswith("VALOR ACEPTADO") and "IPS" in t)
    sss = _primera(r10, desde, hasta, lambda t: t.startswith("VALOR ACEPTADO") and "SSS" in t)
    sin = _primera(r10, desde, hasta, lambda t: t.startswith("VALOR SIN CONCILIAR"))
    if obs is None or ips is None or sss is None:
        return None
    return obs, ips, sss, sin


def ubicar_columnas(ws: Any) -> Formato:
    """Dónde está cada cosa en la hoja, leyendo los rótulos. Levanta
    `NoEsMalla` con el motivo si la hoja no tiene la forma de una malla."""
    hasta = min(ws.max_row or 0, _FILAS_DE_ENCABEZADO)
    rotulos = _rotulos(ws, hasta)
    fila_enc = next(
        (f for f in range(1, hasta + 1) if "FACTURA" in rotulos.get(f, {}).values()), None
    )
    if fila_enc is None or fila_enc < 2:
        raise NoEsMalla("no tiene la fila de encabezados con la columna FACTURA")
    arriba = [rotulos.get(f, {}) for f in range(1, fila_enc)]
    if not any(
        "CONCILIACIONDEGLOSAS" in t.replace(" ", "") or t.startswith("CONCILIACION FINANCIERA")
        for fila in arriba
        for t in fila.values()
    ):
        raise NoEsMalla(
            "no tiene el bloque «C O N C I L I A C I O N DE G L O S A S» de la malla de la entidad"
        )
    r10 = rotulos[fila_enc]
    r11 = rotulos.get(fila_enc + 1, {})
    # Los sub-bloques («AUDITORIA FINANCIERA», «CONCILIACION FINANCIERA») van
    # justo encima de los encabezados (fila 9 de la 10).
    fila_bloques = next(
        (
            f
            for f in range(fila_enc - 1, max(0, fila_enc - 4), -1)
            if any(
                t.startswith("CONCILIACION ") and _tipo_de_bloque(t)
                for t in rotulos.get(f, {}).values()
            )
        ),
        fila_enc - 1,
    )

    glosas: dict[str, tuple[int, Optional[int], int]] = {}
    conciliaciones: dict[str, tuple[int, int, int, Optional[int]]] = {}
    for titulo, desde, fin in _tramos(ws, fila_bloques, rotulos.get(fila_bloques, {})):
        tipo = _tipo_de_bloque(titulo)
        if not tipo:
            continue
        if titulo.startswith("CONCILIACION "):
            cols = _columnas_de_conciliacion(r10, desde, fin)
            if cols and tipo not in conciliaciones:
                conciliaciones[tipo] = cols
        elif titulo == BLOQUE_BASE_DE_DATOS or titulo.startswith("AUDITORIA "):
            cols_g = _columnas_de_glosa(r10, r11, desde, fin)
            if cols_g and tipo not in glosas:
                glosas[tipo] = cols_g

    bloques = [
        Bloque(tipo, *glosas[tipo], *conciliaciones[tipo])
        for tipo in BLOQUES
        if tipo in glosas and tipo in conciliaciones
    ]
    if not bloques:
        raise NoEsMalla(
            "no se encontraron las columnas de la conciliación (OBSERVACION, VALOR "
            "ACEPTADO IPS, VALOR ACEPTADO SSS) frente a las de la glosa"
        )

    segunda: list[int] = []
    ultima: list[int] = []
    for f in range(1, fila_enc):
        for titulo, desde, fin in _tramos(ws, f, rotulos.get(f, {})):
            if "SEGUNDA INSTANCIA" in titulo and not titulo.startswith("CRITERIO"):
                segunda.extend(range(desde, fin + 1))
            elif "ULTIMA INSTANCIA" in titulo and not titulo.startswith("CRITERIO"):
                ultima.extend(range(desde, fin + 1))

    # El radicado va en la casilla de AL LADO del rótulo «RADICADO:» (B5), o
    # después de la combinada si el rótulo ocupa varias. No se busca más a la
    # derecha: otro rótulo de la fila («FECHA RADICACION:») no es el radicado.
    radicado = None
    for f in range(1, fila_enc):
        col = _primera(rotulos.get(f, {}), 1, ws.max_column, lambda t: t.startswith("RADICADO"))
        if col is not None:
            fin = next(
                (
                    r.max_col
                    for r in ws.merged_cells.ranges
                    if r.min_row <= f <= r.max_row and r.min_col == col
                ),
                col,
            )
            radicado = (f, fin + 1)
            break

    # La respuesta de la IPS a la glosa inicial (BQ y BR, fila 8). Se buscan
    # ARRIBA de los encabezados: en la fila 10, la conciliación odontológica
    # también tiene una «VALOR ACEPTADO POR LA IPS» (CB).
    respuesta_si = respuesta_no = None
    for f in range(1, fila_enc):
        fila = rotulos.get(f, {})
        respuesta_si = respuesta_si or _primera(
            fila, 1, ws.max_column, lambda t: t.startswith("VALOR ACEPTADO POR LA IPS")
        )
        respuesta_no = respuesta_no or _primera(
            fila, 1, ws.max_column, lambda t: t.startswith("VALOR NO ACEPTADO POR LA IPS")
        )

    columna: dict[str, int] = {}
    for c, t in sorted(r10.items()):
        columna.setdefault(t, c)
    return Formato(
        hoja=ws.title,
        fila_encabezados=fila_enc,
        prefijo=columna.get("PREFIJO"),
        factura=columna["FACTURA"],
        bloques=bloques,
        solo_glosa=[(t, glosas[t][2]) for t in BLOQUES if t in glosas and t not in conciliaciones],
        segunda_instancia=segunda,
        ultima_instancia=ultima,
        radicado=radicado,
        respuesta_acepta_ips=respuesta_si,
        respuesta_no_acepta_ips=respuesta_no,
    )


# ═══════════════════════════════════════════════════════════════════════
#  Leer las mallas
# ═══════════════════════════════════════════════════════════════════════


def tope_de_lectura(nombre: str) -> int:
    """Cuánto se lee como máximo de un archivo subido: el resto ya no hace falta
    para saber que pasa del límite."""
    return MAX_BYTES_ZIP if (nombre or "").lower().endswith(_ZIP) else MAX_BYTES_EXCEL


def _mb(n: int) -> str:
    return f"{n / 1048576:.0f} MB"


def mensaje_envio_muy_grande() -> str:
    """Lo que se le dice al auditor cuando lo subido de una vez pasa del tope."""
    return (
        f"Lo que se subió de una vez pasa de {_mb(MAX_TOTAL_ENVIO)} (contando lo que traen "
        "los .zip ya desinflados). Súbalo en partes, o suba solo los Excel (sin los PDF)."
    )


class _Presupuesto:
    """Lo que se lleva leído de TODO el envío: los Excel sueltos y lo
    desinflado de todos los .zip. Es un solo tope para lo que se sube de una
    vez: con uno por archivo, diez .zip que pasan cada uno su control sumaban
    gigas en la memoria del motor."""

    def __init__(self) -> None:
        self.usado = 0

    def gastar(self, n: int) -> None:
        self.usado += n
        if self.usado > MAX_TOTAL_ENVIO:
            raise ArchivoMuyGrande(mensaje_envio_muy_grande())


def _excels_del_zip(
    nombre: str, contenido: bytes, lectura: Lectura, presupuesto: _Presupuesto
) -> Iterator[tuple[str, bytes]]:
    """Los Excel que trae un .zip, con su carpeta, DE A UNO: cada libro se lee
    y se suelta antes de sacar el siguiente. Los PDF, los «~$…» que deja
    Excel abierto y la basura de Mac («__MACOSX») se saltan."""
    if len(contenido) > MAX_BYTES_ZIP:
        raise ArchivoMuyGrande(
            f"El .zip «{nombre}» pasa de {_mb(MAX_BYTES_ZIP)}. Súbalo en partes, o suba "
            "solo los Excel (sin los PDF)."
        )
    try:
        zf = zipfile.ZipFile(BytesIO(contenido))
    except zipfile.BadZipFile:
        lectura.no_mallas.append({"archivo": nombre, "motivo": "El .zip está dañado."})
        return
    infos = zf.infolist()
    if len(infos) > MAX_ENTRADAS_ZIP:
        raise ArchivoMuyGrande(
            f"El .zip «{nombre}» trae {len(infos)} archivos: el máximo es {MAX_ENTRADAS_ZIP}. "
            "Súbalo en partes."
        )
    if sum(i.file_size for i in infos) > MAX_DESCOMPRIMIDO_ZIP:
        raise ArchivoMuyGrande(
            f"El .zip «{nombre}» desinflado pasa de {_mb(MAX_DESCOMPRIMIDO_ZIP)}. Súbalo en "
            "partes, o suba solo los Excel (sin los PDF)."
        )
    entregados = 0
    leidos = 0
    for info in sorted(infos, key=lambda i: i.filename):
        ruta = info.filename.replace("\\", "/")
        base = ruta.rsplit("/", 1)[-1]
        if info.is_dir() or not base:
            continue
        if "__MACOSX" in ruta.split("/") or base.startswith(("~$", "._")):
            continue
        extension = os.path.splitext(base.lower())[1]
        if extension not in _EXCEL + (_EXCEL_VIEJO,):
            lectura.saltados += 1
            continue
        if info.file_size > MAX_BYTES_EXCEL:
            lectura.no_mallas.append(
                {"archivo": ruta, "motivo": f"Pesa más de {_mb(MAX_BYTES_EXCEL)}: no se leyó."}
            )
            continue
        try:
            with zf.open(info) as f:
                # El tamaño que declara el .zip puede mentir: se lee con tope.
                datos = f.read(MAX_BYTES_EXCEL + 1)
        except (RuntimeError, zipfile.BadZipFile, OSError) as e:
            lectura.no_mallas.append(
                {"archivo": ruta, "motivo": f"No se pudo sacar del .zip ({str(e)[:80]})."}
            )
            continue
        leidos += len(datos)
        if len(datos) > MAX_BYTES_EXCEL or leidos > MAX_DESCOMPRIMIDO_ZIP:
            raise ArchivoMuyGrande(
                f"El .zip «{nombre}» desinflado pasa de los límites. Súbalo en partes."
            )
        presupuesto.gastar(len(datos))
        entregados += 1
        yield ruta, datos
    if not entregados:
        lectura.no_mallas.append(
            {"archivo": nombre, "motivo": "El .zip no trae ningún Excel (.xlsx)."}
        )


def _libro_inflado(contenido: bytes) -> bool:
    """Un .xlsx que desinflado pasaría de los límites (un «zip bomba»)."""
    try:
        with zipfile.ZipFile(BytesIO(contenido)) as z:
            return sum(i.file_size for i in z.infolist()) > MAX_DESCOMPRIMIDO_EXCEL
    except zipfile.BadZipFile:
        return False


def _motivo_si_no_se_lee(nombre: str, contenido: bytes) -> str:
    """Por qué este archivo no se puede abrir como malla, o vacío si se puede."""
    extension = os.path.splitext((nombre or "").lower())[1]
    if extension == _EXCEL_VIEJO or contenido[:4] == _FIRMA_XLS_VIEJO:
        return (
            "Es un Excel viejo (.xls). Ábralo en Excel y guárdelo como «Libro de Excel "
            "(.xlsx)»; después súbalo otra vez."
        )
    if extension not in _EXCEL:
        return "No es un Excel (.xlsx) ni un .zip: no se leyó."
    if not contenido:
        return "Llegó vacío."
    if len(contenido) > MAX_BYTES_EXCEL:
        return f"Pesa más de {_mb(MAX_BYTES_EXCEL)}: no se leyó."
    if _libro_inflado(contenido):
        return "El libro desinflado pasa de los límites: no se leyó."
    return ""


def _leer_un_archivo(nombre: str, contenido: bytes, lectura: Lectura) -> None:
    base = nombre.rsplit("/", 1)[-1]
    if base.startswith("~$"):
        return
    motivo = _motivo_si_no_se_lee(base, contenido)
    if motivo:
        lectura.no_mallas.append({"archivo": nombre, "motivo": motivo})
        return
    _leer_un_libro(nombre, contenido, lectura)


def _leer_un_libro(nombre: str, contenido: bytes, lectura: Lectura) -> None:
    import openpyxl

    try:
        wb = openpyxl.load_workbook(BytesIO(contenido), data_only=True)
    except Exception as e:  # noqa: BLE001 - un libro dañado: se dice el motivo
        lectura.no_mallas.append(
            {"archivo": nombre, "motivo": f"No se pudo abrir como Excel ({str(e)[:80]})."}
        )
        return
    # TODAS las hojas visibles con forma de malla: un libro puede traer una
    # por radicado (un consolidado), y leer solo la primera dejaba las demás
    # por fuera sin decir nada. Las ocultas no se leen (regla de la hoja de
    # trabajo).
    del_libro: list[tuple[Any, Formato]] = []
    motivo = "no tiene hojas visibles"
    for ws in wb.worksheets:
        if ws.sheet_state != "visible":
            continue
        try:
            del_libro.append((ws, ubicar_columnas(ws)))
        except NoEsMalla as e:
            motivo = str(e)
    if not del_libro:
        lectura.no_mallas.append(
            {"archivo": nombre, "motivo": f"No es una malla de conciliación: {motivo}."}
        )
        return
    for ws, formato in del_libro:
        # Con varias mallas en el libro, el parte dice de qué hoja salió cada cosa.
        origen = f"{nombre} (hoja {ws.title})" if len(del_libro) > 1 else nombre
        lectura.archivos_leidos.append(origen)
        _leer_renglones(origen, _Hoja(contenido, ws, ws.title), formato, lectura)


def _celdas_heredadas(ws: Any, formato: Formato) -> dict[tuple[int, int], Any]:
    """La FACTURA y el PREFIJO de las filas que los tienen en una celda
    combinada con la de arriba (una factura con dos glosas, en dos filas):
    openpyxl solo le pone el valor a la primera celda del rango."""
    columnas = [c for c in (formato.factura, formato.prefijo) if c]
    salida: dict[tuple[int, int], Any] = {}
    for r in ws.merged_cells.ranges:
        if r.min_row <= formato.fila_encabezados + 1:
            continue
        for col in columnas:
            if r.min_col <= col <= r.max_col:
                valor = ws.cell(r.min_row, r.min_col).value
                for fila in range(r.min_row + 1, r.max_row + 1):
                    salida[(fila, col)] = valor
    return salida


def _glosado_sin_factura(hoja: _Hoja, formato: Formato, fila: int) -> float:
    """Lo glosado que trae una fila SIN número de factura. Se mira lo que el
    libro trae guardado: abrir las fórmulas de cada fila vacía costaría leer
    el libro dos veces."""
    columnas = [b.subtotal for b in formato.bloques] + [c for _, c in formato.solo_glosa]
    return round(sum(abs(hoja.guardado(fila, c) or 0.0) for c in columnas), 2)


def _lo_del_renglon(hoja: _Hoja, formato: Formato, fila: int) -> tuple[list[str], float]:
    """Lo que no deja escribir sola NINGUNA glosa del renglón (valores de
    segunda o última instancia, una casilla que no se lee), y lo que la IPS
    ya aceptó al responder la glosa inicial (BQ).

    Lo aceptado en BQ ya no frena el renglón (caso real, mallas de 2022 a
    2024 de la Secretaría, 20-10-2026): esas mallas reparten TODA la glosa, y
    lo que la IPS aceptó al responder va dentro de su «VALOR ACEPTADO IPS».
    La mesa lo descuenta al escribir (ver `aplicar_a_mesa`)."""
    avisos: list[str] = []
    aceptado = 0.0
    instancias: list[str] = []
    for c in formato.segunda_instancia + formato.ultima_instancia:
        valor, problema = hoja.numero(fila, c)
        if problema:
            # Un texto ahí («VER ACTA 2DA INSTANCIA…») no se toma como cero.
            avisos.append(
                f"No se pudo leer la casilla de segunda o última instancia "
                f"{get_column_letter(c)}{fila}: {problema}."
            )
        elif valor is not None and abs(valor) > _TOL:
            instancias.append(f"{get_column_letter(c)}: {mesa_svc.pesos_del_texto(valor)}")
    if instancias:
        avisos.append(
            f"Trae valores de segunda o última instancia ({', '.join(instancias)}): no se sabe "
            "cuál conciliación manda."
        )
    if formato.respuesta_acepta_ips:
        celda = f"{get_column_letter(formato.respuesta_acepta_ips)}{fila}"
        valor, problema = hoja.numero(fila, formato.respuesta_acepta_ips)
        if problema:
            avisos.append(
                f"No se pudo leer lo que la IPS aceptó al responder la glosa ({celda}): {problema}."
            )
        elif valor is not None and abs(valor) > _TOL:
            aceptado = round(valor, 2)
    return avisos, aceptado


# «Radicado: 20240000000646     Lote: …», «Radicado: 2022P000000091 …» y
# «Radicado: 2023P000000636 PART2 …» (mallas reales de 2022 a 2024).
_RADICADO_EN_EL_ROTULO = re.compile(r"RADICADO\s*:?\s*(\d[\dA-Z]{5,}(?:\s+PART\s*\d+)?)")


def _leer_renglones(nombre: str, hoja: _Hoja, formato: Formato, lectura: Lectura) -> None:
    ws = hoja.ws
    radicado = ""
    if formato.radicado:
        radicado = _sin_punto_cero(ws.cell(*formato.radicado).value)[:60]
        if not radicado:
            # Las mallas de 2022 a 2024 lo traen en la MISMA casilla del
            # rótulo: «Radicado: 20240000000646     Lote: OG000…» (A9).
            for c in range(1, formato.radicado[1]):
                hallado = _RADICADO_EN_EL_ROTULO.search(
                    _norm(ws.cell(formato.radicado[0], c).value)
                )
                if hallado:
                    radicado = hallado.group(1)[:60]
                    break
    if not radicado:
        lectura.avisos.append(
            {
                "archivo": nombre,
                "fila": formato.radicado[0] if formato.radicado else 0,
                "factura": "",
                "motivo": (
                    "La malla no trae el radicado: la casilla "
                    f"{get_column_letter(formato.radicado[1])}{formato.radicado[0]}, al lado de "
                    "«RADICADO:», está vacía."
                    if formato.radicado
                    else "La malla no trae el rótulo «RADICADO:» en el encabezado."
                )
                + " La columna RADICADO del acta no se llena con este archivo.",
            }
        )
    heredadas = _celdas_heredadas(ws, formato)

    def celda(fila: int, col: int) -> Any:
        valor = ws.cell(fila, col).value
        return heredadas.get((fila, col)) if valor is None else valor

    renglones = 0
    for fila in range(formato.fila_encabezados + 1, (ws.max_row or 0) + 1):
        clave = armador.clave_factura(_sin_punto_cero(celda(fila, formato.factura)))
        if not clave:
            glosado = _glosado_sin_factura(hoja, formato, fila)
            if glosado > _TOL:
                lectura.avisos.append(
                    {
                        "archivo": nombre,
                        "fila": fila,
                        "factura": "",
                        "motivo": (
                            f"La fila {fila} trae glosa ({mesa_svc.pesos_del_texto(glosado)}) "
                            "pero no trae número de factura (¿una celda combinada, o una fila "
                            "de totales?): no se leyó."
                        ),
                    }
                )
            continue
        renglones += 1
        prefijo = ""
        if formato.prefijo:
            prefijo = re.sub(r"[^A-Z]", "", _norm(celda(fila, formato.prefijo)))
        factura = armador.factura_larga(clave, prefijo or armador.PREFIJO_HUS)

        def aviso(motivo: str) -> None:
            lectura.avisos.append(
                {"archivo": nombre, "fila": fila, "factura": factura, "motivo": motivo}
            )

        del_renglon, aceptado_en_respuesta = _lo_del_renglon(hoja, formato, fila)
        con_glosa = 0
        for bloque in formato.bloques:
            glosado, problema = hoja.numero(fila, bloque.subtotal)
            if problema:
                # Cuenta como glosa: el aviso ya dice cuál no se pudo leer, y
                # no se agrega otro que diga que el renglón no trae ninguna.
                con_glosa += 1
                aviso(f"No se pudo leer el valor glosado de {bloque.tipo}: {problema}.")
                continue
            if glosado is None or abs(glosado) <= _TOL:
                continue
            con_glosa += 1
            decision = _decision(
                nombre, fila, radicado, factura, clave, hoja, bloque, glosado, del_renglon
            )
            decision.aceptado_en_respuesta = aceptado_en_respuesta
            lectura.decisiones.append(decision)
        for tipo, col in formato.solo_glosa:
            glosado, _ = hoja.numero(fila, col)
            if glosado and abs(glosado) > _TOL:
                con_glosa += 1
                aviso(f"La glosa de {tipo} no tiene su bloque de conciliación en la malla.")
        if not con_glosa:
            aviso("El renglón no trae valor glosado en ningún bloque: no hay nada que conciliar.")
    if not renglones:
        lectura.avisos.append(
            {
                "archivo": nombre,
                "fila": 0,
                "factura": "",
                "motivo": "La malla no trae renglones con número de factura.",
            }
        )


# Lo que dice la observación de la conciliación. «NO LEVANTA» / «NO ACEPTA»
# no cuentan; «ACEPTACION» tampoco (no es la palabra ACEPTA).
_PRIMERA_FRASE = re.compile(r",|\.(?=\s|$)|//|;")
_VEREDICTO = re.compile(
    r"^\W*(?:(?:LA\s+)?(?:SSS|SECRETARIA[\w\s]*?|ENTIDAD|IPS|ESE\s+HUS|HUS)\s+)?"
    r"(?:(?P<niega>NO)\s+)?(?P<verbo>RATIFICA|LEVANTA|ACEPTA)\b"
)


def _primera_frase(observacion: str) -> str:
    """El veredicto de la entidad: lo que va antes de la primera coma o punto.
    Las mallas de 2022 a 2024 escriben después toda la historia de las
    respuestas («… // 2DA RESPUESTA EN CONCILIACION ESE HUS ACEPTA GLOSA POR
    $2.648.533 …»), que no es lo que se concilió ahora (caso real,
    20-10-2026)."""
    return _PRIMERA_FRASE.split(_norm(observacion), maxsplit=1)[0].strip()


def _lo_que_no_cuadra_con_la_observacion(
    observacion: str, acepta: float, levanta: float, sin_conciliar: float = 0.0
) -> list[str]:
    """El veredicto de la observación («SSS LEVANTA…», «IPS ACEPTA…», «SSS
    RATIFICA…») contra su casilla de valor. Las mallas reales traen 0
    escrito en todas las casillas: sin esto, «SSS LEVANTA GLOSA» con los
    valores en 0 se escribía como RATIFICADA toda la glosa, «sin acuerdo
    entre las partes».

    El valor que la frase menciona NO se compara con la casilla: en las
    mallas de 2022 a 2024 es el de UN ítem del bloque («IPS ACEPTA GLOSA
    $58500 1 INTERCONSULTA…» en un bloque que acepta $328.500 en total;
    caso real, 20-10-2026). Las casillas mandan."""
    frase = _primera_frase(observacion)
    hallado = _VEREDICTO.search(frase)
    if not frase or not hallado or hallado.group("niega"):
        return []
    verbo = hallado.group("verbo")
    casilla = {"RATIFICA": sin_conciliar, "LEVANTA": levanta, "ACEPTA": acepta}[verbo]
    if casilla > _TOL:
        return []
    if verbo == "RATIFICA":
        return [f"La observación dice «{frase[:80]}», pero no queda nada sin conciliar."]
    quien = "lo aceptado por la SSS" if verbo == "LEVANTA" else "lo aceptado por la IPS"
    if acepta <= _TOL and levanta <= _TOL:
        return [
            f"La observación dice «{frase[:80]}», pero lo aceptado por la IPS y por la SSS está "
            "en $0: toda la glosa quedaría ratificada. No se da por ratificada."
        ]
    return [f"La observación dice «{frase[:80]}», pero {quien} está en $0."]


def _decision(
    nombre: str,
    fila: int,
    radicado: str,
    factura: str,
    clave: str,
    hoja: _Hoja,
    bloque: Bloque,
    glosado: float,
    del_renglon: list[str],
) -> Decision:
    ws = hoja.ws
    general = _texto(ws.cell(fila, bloque.general).value)
    acepta, problema_ips = hoja.numero(fila, bloque.acepta_ips)
    levanta, problema_sss = hoja.numero(fila, bloque.acepta_sss)
    acepta, levanta = round(acepta or 0.0, 2), round(levanta or 0.0, 2)
    glosado = round(glosado, 2)
    sin_conciliar = round(glosado - acepta - levanta, 2)
    observacion = _texto(ws.cell(fila, bloque.observacion).value)
    d = Decision(
        archivo=nombre,
        fila=fila,
        radicado=radicado,
        factura=factura,
        factura_clave=clave,
        bloque=bloque.tipo,
        cod_glosa=codigo_de_la_objecion(general),
        tipificacion=tipificacion_de_la_objecion(general),
        objecion_general=general[:500],
        motivo=_texto(ws.cell(fila, bloque.especifica).value)[:2000] if bloque.especifica else "",
        valor_glosado=glosado,
        acepta_ips=acepta,
        levanta_entidad=levanta,
        sin_conciliar=sin_conciliar,
        observacion=observacion[:1000],
    )

    # Lo raro no se calla, y lo que tiene algo raro no se escribe solo.
    avisos: list[str] = []
    for problema in (problema_ips, problema_sss):
        if problema:
            avisos.append(f"No se pudo leer lo aceptado: {problema}.")
    avisos.extend(del_renglon)
    if glosado < 0 or acepta < 0 or levanta < 0:
        avisos.append("Trae valores negativos.")
    if acepta + levanta > glosado + _TOL:
        avisos.append(
            f"Lo aceptado por la IPS ({mesa_svc.pesos_del_texto(acepta)}) y por la SSS "
            f"({mesa_svc.pesos_del_texto(levanta)}) pasa de lo glosado "
            f"({mesa_svc.pesos_del_texto(glosado)})."
        )
    if bloque.sin_conciliar:
        guardado = hoja.guardado(fila, bloque.sin_conciliar)
        if guardado is not None and abs(guardado - sin_conciliar) > _TOL:
            avisos.append(
                f"La malla dice sin conciliar {mesa_svc.pesos_del_texto(guardado)}, pero "
                f"glosado − aceptado IPS − aceptado SSS da "
                f"{mesa_svc.pesos_del_texto(sin_conciliar)}."
            )
    if not observacion and acepta <= _TOL and levanta <= _TOL:
        avisos.append(
            "La conciliación de esta glosa está en blanco (sin observación y sin valores): "
            "no se da por ratificada."
        )
    avisos.extend(_lo_que_no_cuadra_con_la_observacion(observacion, acepta, levanta, sin_conciliar))
    d.avisos = avisos
    d.bloqueo = " ".join(avisos)
    return d


def _clave_de_glosa(d: Decision) -> tuple[str, str, int]:
    return d.factura_clave, d.cod_glosa, round(d.valor_glosado)


def leer_mallas(archivos: Iterable[tuple[str, bytes]]) -> Lectura:
    """Lee las mallas que subió el auditor: varios Excel y/o .zip (con sus
    carpetas). Cada libro se lee y se suelta antes del siguiente. Levanta
    `ArchivoMuyGrande` si un .zip, o todo el envío junto, pasa de los límites."""
    lectura = Lectura()
    presupuesto = _Presupuesto()
    for nombre, contenido in archivos:
        nombre = (nombre or "archivo").replace("\\", "/")
        contenido = contenido or b""
        if nombre.lower().endswith(_ZIP):
            for ruta, datos in _excels_del_zip(nombre, contenido, lectura, presupuesto):
                _leer_un_archivo(ruta, datos, lectura)
        else:
            presupuesto.gastar(len(contenido))
            _leer_un_archivo(nombre, contenido, lectura)

    # La misma glosa en dos archivos: se dice en las dos.
    grupos: dict[tuple, list[Decision]] = defaultdict(list)
    for d in lectura.decisiones:
        grupos[_clave_de_glosa(d)].append(d)
    for grupo in grupos.values():
        archivos_del_grupo = {d.archivo for d in grupo}
        if len(archivos_del_grupo) < 2:
            continue
        for d in grupo:
            d.tambien_en = sorted(archivos_del_grupo - {d.archivo})
            d.avisos.append(
                "La misma glosa viene también en " + ", ".join(f"«{a}»" for a in d.tambien_en) + "."
            )
    logger.info(
        f"[MALLAS] leídas={len(lectura.archivos_leidos)} no_mallas={len(lectura.no_mallas)} "
        f"decisiones={len(lectura.decisiones)} saltados={lectura.saltados}"
    )
    return lectura


def mensaje_ninguna_malla(lectura: Lectura) -> str:
    """Lo que se le dice al auditor cuando nada de lo subido es una malla."""
    detalle = "; ".join(f"«{x['archivo']}»: {x['motivo']}" for x in lectura.no_mallas[:3])
    return (
        "Ninguno de los archivos es una malla de conciliación de la entidad (se busca la "
        "hoja con FACTURA, los bloques de AUDITORIA y los de CONCILIACION)."
        + (f" {detalle}" if detalle else "")
    )


# ═══════════════════════════════════════════════════════════════════════
#  Llevarlas a la mesa
# ═══════════════════════════════════════════════════════════════════════


def _misma_decision(a: Decision, b: Decision) -> bool:
    return (
        abs(a.acepta_ips - b.acepta_ips) <= _TOL
        and abs(a.levanta_entidad - b.levanta_entidad) <= _TOL
        and abs(a.sin_conciliar - b.sin_conciliar) <= _TOL
    )


def _valores_de_la_mesa(linea: Any) -> dict:
    return {
        "acepta_ips": linea.acepta_ips or 0.0,
        "levanta_entidad": linea.levanta_entidad or 0.0,
        "ratificado": linea.ratificado or 0.0,
    }


def _valores_de_la_malla(d: Decision) -> dict:
    return {
        "acepta_ips": d.acepta_ips,
        "levanta_entidad": d.levanta_entidad,
        "ratificado": max(d.sin_conciliar, 0.0),
    }


def _ya_estaba_igual(linea: Any, d: Decision) -> bool:
    """Lo que la mesa tiene es lo de la malla, tal cual o descontado lo
    aceptado en la glosa inicial (la malla reparte toda la glosa)."""
    en_mesa, en_malla = _valores_de_la_mesa(linea), _valores_de_la_malla(d)
    if all(abs(en_mesa[k] - en_malla[k]) <= _TOL for k in en_mesa):
        return True
    ya_aceptado = linea.valor_aceptado_tramite or 0.0
    if ya_aceptado <= _TOL:
        return False
    en_malla["acepta_ips"] = max(en_malla["acepta_ips"] - ya_aceptado, 0.0)
    return all(abs(en_mesa[k] - en_malla[k]) <= _TOL for k in en_mesa)


def _renglon(linea: Any) -> dict:
    return {
        "item": linea.item or "",
        "factura": linea.factura or "",
        "cod_glosa": linea.cod_glosa or "",
        "glosa_inicial": linea.glosa_inicial or 0.0,
    }


def _item(linea: Any) -> str:
    """«ítem 63 TA0201 $45.900»: un renglón de la mesa, para los motivos."""
    return (
        f"ítem {linea.item or '?'} {linea.cod_glosa or 'sin código'} "
        f"{mesa_svc.pesos_del_texto(linea.glosa_inicial or 0.0)}"
    )


# «IPS ACEPTA GLOSA [TOTAL|PARCIAL] [POR]» al comienzo de un tramo.
_ACEPTA_LA_IPS = re.compile(
    r"^\s*(?:LA\s+)?(?:IPS|ESE\s+HUS|E\.S\.E\.?\s+HUS|HUS)\s+ACEPTA\s+(?:LA\s+)?GLOSA\b"
    r"[\s,.:;-]*(?:(?:TOTAL|PARCIAL)\b[\s,.:;-]*)?(?:POR\b\s*)?",
    re.IGNORECASE,
)
# Fin de la primera oración: un punto seguido de espacio (no el de «$1.552.500»).
_FIN_DE_ORACION = re.compile(r"\.(?=\s|$)")
# Una observación corta y de un solo tramo se usa entera como concepto.
_CONCEPTO_CORTO = 200


def concepto_de_la_observacion(observacion: str) -> str:
    """El CONCEPTO de la frase del acta, sacado de la observación de la malla.

    · Se le quita «EN CONCILIACION» al comienzo: la mesa tomaría el texto como
      escrito entero a mano (regla de `mesa_conciliacion.leer_lo_escrito`).
    · Si la observación trae tramos «IPS ACEPTA GLOSA …» (separados por
      «//»), el concepto es la primera oración de cada uno, sin «IPS ACEPTA
      GLOSA [TOTAL|PARCIAL] [POR]», porque la frase ya lo dice (MC-18):
      «IPS ACEPTA GLOSA POR INSUMO NO FACTURABLE» → «INSUMO NO FACTURABLE».
    · Las mallas de 2022 a 2024 escriben además la historia de las respuestas
      («RESPUESTA MEDICA: …», «2DA RESPUESTA …»): eso no es el concepto, y
      metido en la frase la dejaba de más de mil letras (caso real,
      20-10-2026). Si no hay un tramo de la IPS, solo una observación corta y
      de un tramo sirve de concepto; si no, queda vacío y la mesa lo marca
      «falta concepto» para que lo escriba una persona. No se inventa.
    """
    texto = re.sub(
        r"^\s*EN\s+CONCILIACI[OÓ]N\b[\s,.:;-]*", "", observacion or "", flags=re.IGNORECASE
    ).strip()
    tramos = [t.strip() for t in texto.split("//") if t.strip()]
    de_la_ips = []
    for tramo in tramos:
        if not _ACEPTA_LA_IPS.match(tramo):
            continue
        resto = _ACEPTA_LA_IPS.sub("", tramo, count=1)
        oracion = _FIN_DE_ORACION.split(resto, maxsplit=1)[0].strip(" ,.;:-")
        if oracion:
            de_la_ips.append(oracion)
    if de_la_ips:
        return "; ".join(de_la_ips)
    if len(tramos) == 1 and len(texto) <= _CONCEPTO_CORTO:
        return texto
    return ""


def _ubicar(
    d: Decision, por_clave: dict[tuple[str, int], list[Any]]
) -> tuple[Optional[Any], str, list[Any]]:
    """El renglón de la mesa de esta glosa: `(renglón, por qué no, renglones
    que se miraron)`.

    Se empareja por la factura y el valor glosado y, cuando los dos lo
    tienen, por el código. Se decide con TODOS los renglones de la mesa, no
    con los que van quedando libres: así el resultado no depende del orden de
    los archivos y nada se ubica por descarte. Una glosa de la malla SIN
    código no tiene con qué escoger entre dos renglones del mismo valor: va
    a revisar, aunque uno de ellos sea el único sin código de la mesa (vacío
    con vacío no es una coincidencia).
    """
    candidatos = por_clave.get((d.factura_clave, round(d.valor_glosado)), [])
    if not candidatos:
        return None, "", []
    compatibles = [
        x
        for x in candidatos
        if codigos_compatibles(d.cod_glosa, d.tipificacion, x.cod_glosa or "", x.tipificacion or "")
    ]
    if len(compatibles) > 1 and d.cod_glosa:
        exactos = [x for x in compatibles if (x.cod_glosa or "").strip().upper() == d.cod_glosa]
        if len(exactos) == 1:
            compatibles = exactos
    if not compatibles and len(candidatos) == 1:
        # La factura tiene UNA sola glosa de ese valor en la mesa: es esa,
        # aunque el código no coincida. Las mallas de la Secretaría escriben
        # el código del manual anterior y con su propia clasificación («6 08
        # - AYUDAS…» donde la hoja dice CL0801): así venían 21 de las 131
        # glosas del caso real (19-10-2026). El código solo sirve para
        # escoger entre dos renglones del mismo valor; si otra glosa de las
        # mallas reclama el mismo renglón, ninguna se escribe (paso 3).
        return candidatos[0], "", candidatos
    if not compatibles:
        return (
            None,
            "La mesa tiene esta factura con varias glosas de este valor, y ninguna con el "
            "código de la malla (" + "; ".join(_item(x) for x in candidatos) + "). No se adivina.",
            candidatos,
        )
    if len(compatibles) > 1:
        return (
            None,
            f"Hay {len(compatibles)} renglones de la mesa con esta factura y este valor"
            + (
                " que le sirven por el código"
                if d.cod_glosa
                else ", y la glosa de la malla no trae código"
            )
            + " (ítems "
            + ", ".join(x.item or "?" for x in compatibles)
            + "). No se adivina cuál es.",
            compatibles,
        )
    return compatibles[0], "", compatibles


# Hasta cuántos renglones de una factura se prueban sumas (2^12 = 4.096).
_MAX_PARA_SUMAR = 12


def _la_suma_que_da(valor: float, lineas: list[Any]) -> tuple[Optional[tuple], int]:
    """Los renglones de la mesa (dos o más) cuyas glosas suman el valor de la
    malla: `(la combinación si hay UNA sola, cuántas se hallaron)`. Solo dice;
    repartir la malla entre ellos lo decide una persona."""
    if len(lineas) > _MAX_PARA_SUMAR:
        total = sum(x.glosa_inicial or 0.0 for x in lineas)
        return (tuple(lineas), 1) if abs(total - valor) <= _TOL else (None, 0)
    halladas: list[tuple] = []
    for n in range(2, len(lineas) + 1):
        for combo in itertools.combinations(lineas, n):
            if abs(sum(x.glosa_inicial or 0.0 for x in combo) - valor) <= _TOL:
                halladas.append(combo)
                if len(halladas) > 1:
                    return None, len(halladas)
    return (halladas[0] if halladas else None), len(halladas)


def _poner_radicado(linea: Any, d: Decision) -> int:
    """El radicado de la entidad en «RADICADO / ACTA ENTIDAD», solo si el
    renglón no tiene uno. Devuelve 1 si lo puso."""
    if d.radicado and not mesa_svc._sabido(linea.radicado or ""):
        linea.radicado = d.radicado[:60]
        return 1
    return 0


def _aplicada(linea: Any, d: Decision, r: dict, junta: str = "") -> dict:
    """Un renglón que se llenó, para el parte. Dice el código de la malla
    cuando no es el de la mesa, y la suma cuando la malla juntaba glosas."""
    item = {
        **_renglon(linea),
        "archivo": d.archivo,
        **{k: r["valores"][k] for k in ("acepta_ips", "levanta_entidad", "ratificado")},
        "texto_conciliacion": r.get("texto_conciliacion", ""),
    }
    if (d.cod_glosa or "") != (linea.cod_glosa or "").strip().upper():
        item["cod_glosa_malla"] = d.cod_glosa or ""
    if junta:
        item["junta"] = junta
    return item


def _una_sola_casilla(d: Decision) -> str:
    """«acepta», «levanta» o «ratifica» si la malla manda TODO a una casilla;
    vacío si parte la plata entre dos o más."""
    con_plata = [
        nombre
        for nombre, valor in (
            ("acepta", d.acepta_ips),
            ("levanta", d.levanta_entidad),
            ("ratifica", d.sin_conciliar),
        )
        if valor > _TOL
    ]
    return con_plata[0] if len(con_plata) == 1 else ""


def _por_que_no_se_reparte(d: Decision, combo: tuple, veces: dict[int, int]) -> str:
    """Vacío si la glosa de la malla se puede llevar completa a los renglones
    que suma; si no, el motivo, para el parte."""
    if d.bloqueo:
        return d.bloqueo
    if any(veces[x.id] > 1 for x in combo):
        return "Esos renglones también suman otra glosa de las mallas: no se adivina."
    if not _una_sola_casilla(d):
        return (
            "La malla parte la plata entre aceptado, levantado y sin conciliar: repartirla "
            "entre esos renglones lo decide una persona. No se llenó."
        )
    if any(mesa_svc._decidido(x) for x in combo):
        return "Alguno de esos renglones ya tiene algo decidido en la mesa: no se pisó."
    entra = round(sum(x.por_conciliar for x in combo), 2)
    if abs(entra - d.valor_glosado) > _TOL:
        return (
            f"En la mesa entran {mesa_svc.pesos_del_texto(entra)} (hay aceptado en la glosa "
            f"inicial) y la malla trae {mesa_svc.pesos_del_texto(d.valor_glosado)}: no se llenó."
        )
    return ""


def _repartir_en_una_casilla(
    db: Any, mesa_id: int, d: Decision, combo: tuple, usuario: str
) -> list[tuple[Any, dict]]:
    """Cada renglón de la suma va completo a la casilla de la malla."""
    casilla = _una_sola_casilla(d)
    concepto = concepto_de_la_observacion(d.observacion)
    escritas: list[tuple[Any, dict]] = []
    for linea in combo:
        r = mesa_svc.guardar_linea(
            db,
            mesa_id,
            linea.id,
            {
                "acepta_ips": linea.por_conciliar if casilla == "acepta" else 0.0,
                "levanta_entidad": linea.por_conciliar if casilla == "levanta" else 0.0,
                "texto_conciliacion": concepto,
            },
            usuario=usuario,
        )
        if r.get("estado") == "guardada":
            escritas.append((linea, r))
    return escritas


#: Lo que `_aplicar_a_mesa_renglon_por_renglon` le devuelve a `aplicar_a_mesa`.
_SALIDAS_DE_APLICAR_A_MESA_1 = (
    "radicados",
    "ya_aceptadas",
    "ya_igual",
    "d",
    "x",
)


def _aplicar_a_mesa_renglon_por_renglon(
    *,
    a_revisar,
    aplicadas,
    db,
    en_juego,
    forzadas,
    grupos,
    lectura,
    mesa_id,
    por_clave,
    por_factura,
    radicados,
    repetidas,
    respuesta_que_la_hoja_no_trae,
    sin_renglon,
    tocadas,
    usuario,
    ya_aceptadas,
    ya_decididos,
    ya_igual,
    d=_NO_EXISTE,
    de_la_factura=_NO_EXISTE,
    linea=_NO_EXISTE,
    x=_NO_EXISTE,
) -> dict:
    """Aplicar la malla a la mesa, 1 de 1: cada decisión de la malla, lo que está en juego,
    cada renglón con su glosa y lo que no se pudo ubicar.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `aplicar_a_mesa`, con sus comentarios y en el
    mismo orden.

    Devuelve, con los mismos nombres, lo que `aplicar_a_mesa` lee después.
    """
    # Lo que no existía en `aplicar_a_mesa` tampoco existe aquí.
    if d is _NO_EXISTE:
        del d
    if de_la_factura is _NO_EXISTE:
        del de_la_factura
    if linea is _NO_EXISTE:
        del linea
    if x is _NO_EXISTE:
        del x
    for d in lectura.decisiones:
        grupo = grupos[_clave_de_glosa(d)]
        archivos_del_grupo = sorted({x.archivo for x in grupo})
        if len(archivos_del_grupo) < 2:
            en_juego.append(d)
            continue
        donde = ", ".join(f"«{a}»" for a in archivos_del_grupo)
        if not all(_misma_decision(grupo[0], x) for x in grupo):
            forzadas[id(d)] = f"La misma glosa viene en {donde} con cifras distintas."
            en_juego.append(d)
        elif any(x.bloqueo for x in grupo):
            cuales = " ".join(
                f"En «{x.archivo}» (fila {x.fila}): {x.bloqueo}" for x in grupo if x.bloqueo
            )
            forzadas[id(d)] = f"La misma glosa viene en {donde}, y no se escribe sola. {cuales}"
            en_juego.append(d)
        elif d is grupo[0]:
            en_juego.append(d)
        else:
            repetidas.append(
                {
                    **d.a_dict(),
                    "motivo": f"Repetida: se tomó la de «{grupo[0].archivo}» (fila "
                    f"{grupo[0].fila}), con las mismas cifras.",
                }
            )

    # 2) El renglón de cada una.
    reclamos: dict[int, list[Decision]] = defaultdict(list)
    destino: dict[int, Any] = {}
    sin_ubicar: list[Decision] = []
    for d in en_juego:
        linea, motivo, miradas = _ubicar(d, por_clave)
        tocadas.update(x.id for x in miradas)
        if linea is not None:
            reclamos[linea.id].append(d)
            destino[linea.id] = linea
        elif id(d) in forzadas:
            a_revisar(d, forzadas[id(d)])
        elif miradas:
            a_revisar(d, motivo)
        else:
            sin_ubicar.append(d)

    # 3) Cada renglón con su glosa. Un renglón que les sirve a dos glosas no
    #    es de ninguna: escoger una dependería del orden de los archivos.
    for linea_id, ds in reclamos.items():
        linea = destino[linea_id]
        if len(ds) > 1:
            de_quien = ", ".join(f"«{x.archivo}» fila {x.fila}" for x in ds)
            for d in ds:
                a_revisar(
                    d,
                    forzadas.get(id(d))
                    or f"El renglón de la mesa (ítem {linea.item or '?'}) les sirve a {len(ds)} "
                    f"glosas de las mallas ({de_quien}). No se adivina cuál es.",
                    linea,
                )
            continue
        (d,) = ds
        if id(d) in forzadas:
            a_revisar(d, forzadas[id(d)], linea)
            continue
        if mesa_svc._decidido(linea):
            if _ya_estaba_igual(linea, d):
                ya_igual += 1
                radicados += _poner_radicado(linea, d)
            else:
                ya_decididos.append(
                    {
                        **_renglon(linea),
                        "archivo": d.archivo,
                        "en_la_mesa": _valores_de_la_mesa(linea),
                        "en_la_malla": _valores_de_la_malla(d),
                    }
                )
            continue
        if d.bloqueo or respuesta_que_la_hoja_no_trae(d):
            a_revisar(d, d.bloqueo or respuesta_que_la_hoja_no_trae(d), linea)
            continue
        de_la_malla = round(d.acepta_ips + d.levanta_entidad + max(d.sin_conciliar, 0.0), 2)
        acepta = d.acepta_ips
        ya_aceptado = round(linea.valor_aceptado_tramite or 0.0, 2)
        if abs(linea.por_conciliar - de_la_malla) > _TOL:
            # Las mallas de la Secretaría reparten TODA la glosa: lo que la
            # IPS aceptó al responderla va dentro de su «VALOR ACEPTADO IPS»
            # (caso real, 20-10-2026: glosa $27.500, ya aceptado $21.900, la
            # malla dice IPS $21.900 y SSS $5.600). A la mesa entra solo lo
            # que falta: se descuenta lo aceptado en la glosa inicial.
            if (
                ya_aceptado > _TOL
                and abs(de_la_malla - (linea.glosa_inicial or 0.0)) <= _TOL
                and acepta >= ya_aceptado - _TOL
            ):
                acepta = round(max(acepta - ya_aceptado, 0.0), 2)
            else:
                a_revisar(
                    d,
                    f"En la mesa entran {mesa_svc.pesos_del_texto(linea.por_conciliar)} (glosa "
                    f"{mesa_svc.pesos_del_texto(linea.glosa_inicial or 0.0)} menos lo aceptado en la "
                    f"glosa inicial, {mesa_svc.pesos_del_texto(ya_aceptado)}), "
                    f"y la malla reparte {mesa_svc.pesos_del_texto(de_la_malla)}.",
                    linea,
                )
                continue
        if linea.por_conciliar <= _TOL:
            # Todo se aceptó en la glosa inicial y la malla dice lo mismo: no
            # hay nada que conciliar en este renglón.
            ya_aceptadas += 1
            radicados += _poner_radicado(linea, d)
            continue
        r = mesa_svc.guardar_linea(
            db,
            mesa_id,
            linea.id,
            {
                "acepta_ips": acepta,
                "levanta_entidad": d.levanta_entidad,
                # La observación de la conciliación es el concepto: la frase
                # del acta la arma la mesa con sus reglas.
                "texto_conciliacion": concepto_de_la_observacion(d.observacion),
            },
            usuario=usuario,
        )
        if r.get("estado") != "guardada":
            a_revisar(d, str(r.get("detalle") or "No se pudo guardar el renglón."), linea)
            continue
        # El radicado, solo en lo que se llenó: no en lo que va a revisar ni
        # en lo que decidió una persona.
        radicados += _poner_radicado(linea, d)
        aplicadas.append(_aplicada(linea, d, r))

    # 4) Lo que no tiene renglón en la mesa. Si la factura sí está, sus
    #    renglones no son «sin malla»: la malla los trae con otro valor (a
    #    veces juntos, en una sola glosa). Cuando la malla junta varias glosas
    #    de la mesa en una sola y TODO va a una casilla (todo levantado, todo
    #    aceptado o todo sin conciliar), no hay nada que repartir: cada renglón
    #    va completo a esa casilla. Caso real (SSS, 19-10-2026): 11 facturas
    #    con 2 o 3 glosas en la mesa y una sola en la malla, todas levantadas
    #    al 100 %. Si la malla parte la plata entre dos casillas, repartirla
    #    entre los renglones sí es decidir plata: lo hace una persona.
    combos: dict[int, Optional[tuple]] = {}
    cuantas_de: dict[int, int] = {}
    for d in sin_ubicar:
        libres = [x for x in por_factura.get(d.factura_clave, []) if x.id not in reclamos]
        combos[id(d)], cuantas_de[id(d)] = _la_suma_que_da(d.valor_glosado, libres)
    # Un renglón que entra en la suma de dos glosas de las mallas no es de
    # ninguna: el resultado no puede depender del orden de los archivos.
    veces: dict[int, int] = defaultdict(int)
    for combo in combos.values():
        for x in combo or ():
            veces[x.id] += 1
    for d in sin_ubicar:
        motivo = "La factura no está en la mesa."
        if d.factura_clave in por_factura:
            de_la_factura = por_factura[d.factura_clave]
            combo, cuantas = combos[id(d)], cuantas_de[id(d)]
            valor = mesa_svc.pesos_del_texto(d.valor_glosado)
            if combo:
                tocadas.update(x.id for x in combo)
                suma_txt = " + ".join(_item(x) for x in combo) + f" = {valor}"
                por_que_no = respuesta_que_la_hoja_no_trae(d) or _por_que_no_se_reparte(
                    d, combo, veces
                )
                if not por_que_no:
                    escritas = _repartir_en_una_casilla(db, mesa_id, d, combo, usuario)
                    for linea, r in escritas:
                        radicados += _poner_radicado(linea, d)
                        aplicadas.append(_aplicada(linea, d, r, junta=suma_txt))
                    continue
                motivo = (
                    f"La factura está en la mesa, pero ninguna de sus glosas vale {valor}: la "
                    f"malla junta en una sola las {len(combo)} glosas de la mesa ({suma_txt}). "
                    + por_que_no
                )
            else:
                tocadas.update(x.id for x in de_la_factura if x.id not in reclamos)
                motivo = (
                    f"La factura está en la mesa, pero ninguna de sus glosas vale {valor}"
                    + (
                        ", y hay más de una forma de sumarlo con sus glosas: no se adivina"
                        if cuantas > 1
                        else ""
                    )
                    + ". En la mesa: "
                    + "; ".join(_item(x) for x in de_la_factura)
                    + "."
                )
        sin_renglon.append({**d.a_dict(), "motivo": motivo})
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_APLICAR_A_MESA_1}


def aplicar_a_mesa(db: Any, mesa_id: int, lectura: Lectura, usuario: str = "") -> dict:
    """Escribe en la mesa lo que la entidad concilió en sus mallas.

    Cada glosa de la malla se empareja con UN renglón de la mesa por la
    factura y el valor glosado y, cuando los dos lo tienen, por el código.
    Lo que no se puede ubicar en un solo renglón, el renglón que les sirve a
    dos glosas, lo que no cuadra y lo que la mesa ya tiene decidido distinto
    NO se escribe: se devuelve para que una persona decida. Lo demás se
    escribe con `guardar_linea`, como si el gestor lo hubiera escrito en la
    pantalla. El resultado no depende del orden en que se suben los archivos.
    """
    mesa = mesa_svc._mesa_viva(db, mesa_id)
    if mesa is None:
        return {"estado": "no_existe"}
    if mesa.estado == MESA_CERRADA:
        return {"estado": "cerrada", "detalle": "Esta mesa ya se cerró: no admite cambios."}

    lineas = mesa_svc.lineas_de(db, mesa_id)
    por_clave: dict[tuple[str, int], list[Any]] = defaultdict(list)
    por_factura: dict[str, list[Any]] = defaultdict(list)
    for linea in lineas:
        clave = linea.factura_clave or armador.clave_factura(linea.factura)
        por_clave[(clave, round(linea.glosa_inicial or 0.0))].append(linea)
        por_factura[clave].append(linea)

    aplicadas: list[dict] = []
    ya_igual = 0
    ya_decididos: list[dict] = []
    revisar: list[dict] = []
    sin_renglon: list[dict] = []
    repetidas: list[dict] = []
    radicados = 0
    ya_aceptadas = 0
    tocadas: set[int] = set()
    # Lo aceptado en la glosa inicial según la hoja de trabajo, por factura.
    aceptado_en_la_hoja = {
        clave: round(sum(x.valor_aceptado_tramite or 0.0 for x in de_la_factura), 2)
        for clave, de_la_factura in por_factura.items()
    }

    def respuesta_que_la_hoja_no_trae(d: Decision) -> str:
        """La malla dice que la IPS aceptó algo al responder la glosa (BQ) y
        la hoja de trabajo no trae nada aceptado en la glosa inicial de esa
        factura: escribir sería volver RATIFICADO lo que ya se aceptó."""
        if d.aceptado_en_respuesta <= _TOL or aceptado_en_la_hoja.get(d.factura_clave, 0.0) > _TOL:
            return ""
        return (
            f"La malla dice que la IPS aceptó {mesa_svc.pesos_del_texto(d.aceptado_en_respuesta)} "
            "al responder la glosa («VALOR ACEPTADO POR LA IPS»), y la hoja de trabajo no trae "
            "nada aceptado en la glosa inicial de esta factura: confirme lo aceptado en la glosa "
            "inicial antes de escribir la conciliación."
        )

    def a_revisar(d: Decision, motivo: str, linea: Any = None, **cifras: Any) -> None:
        item = {**d.a_dict(), "motivo": motivo, **cifras}
        if linea is not None:
            item.update(
                item=linea.item or "",
                cod_glosa_mesa=linea.cod_glosa or "",
                por_conciliar=linea.por_conciliar,
                aceptado_en_glosa_inicial=linea.valor_aceptado_tramite or 0.0,
            )
        revisar.append(item)

    # 1) La misma glosa en varios archivos: con las mismas cifras se escribe
    #    una vez; con cifras distintas no se escoge ninguna, y si una de las
    #    copias trae algo que no deja escribirla sola (segunda instancia, un
    #    sin conciliar que no cuadra…), no se escribe ninguna.
    grupos: dict[tuple, list[Decision]] = defaultdict(list)
    for d in lectura.decisiones:
        grupos[_clave_de_glosa(d)].append(d)
    forzadas: dict[int, str] = {}
    en_juego: list[Decision] = []
    # Fase 2b: movido tal cual a `_aplicar_a_mesa_renglon_por_renglon`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _aplicar_a_mesa_1 = _aplicar_a_mesa_renglon_por_renglon(
        a_revisar=a_revisar,
        aplicadas=aplicadas,
        db=db,
        en_juego=en_juego,
        forzadas=forzadas,
        grupos=grupos,
        lectura=lectura,
        mesa_id=mesa_id,
        por_clave=por_clave,
        por_factura=por_factura,
        radicados=radicados,
        repetidas=repetidas,
        respuesta_que_la_hoja_no_trae=respuesta_que_la_hoja_no_trae,
        sin_renglon=sin_renglon,
        tocadas=tocadas,
        usuario=usuario,
        ya_aceptadas=ya_aceptadas,
        ya_decididos=ya_decididos,
        ya_igual=ya_igual,
        d=locals().get("d", _NO_EXISTE),
        de_la_factura=locals().get("de_la_factura", _NO_EXISTE),
        linea=locals().get("linea", _NO_EXISTE),
        x=locals().get("x", _NO_EXISTE),
    )
    radicados = _aplicar_a_mesa_1["radicados"]
    ya_aceptadas = _aplicar_a_mesa_1["ya_aceptadas"]
    ya_igual = _aplicar_a_mesa_1["ya_igual"]
    if _aplicar_a_mesa_1["d"] is not _NO_EXISTE:
        d = _aplicar_a_mesa_1["d"]
    if _aplicar_a_mesa_1["x"] is not _NO_EXISTE:
        x = _aplicar_a_mesa_1["x"]
    db.commit()

    sin_malla = [_renglon(x) for x in lineas if x.id not in tocadas]

    # Lo que la malla dice que la IPS aceptó al responder (BQ) contra lo que
    # la hoja de trabajo trae como aceptado en la glosa inicial, por factura.
    # No frena nada: lo que entra a la mesa sale de la hoja, y lo que acepta
    # la IPS en total es lo de la malla. Se avisa para que una persona lo vea.
    respuesta_distinta: list[dict] = []
    vistas: set[tuple[str, str]] = set()
    for d in lectura.decisiones:
        clave = (d.archivo, d.factura_clave)
        if clave in vistas or d.factura_clave not in por_factura:
            continue
        vistas.add(clave)
        en_la_hoja = aceptado_en_la_hoja[d.factura_clave]
        # Cuando la hoja no trae nada y la malla sí, la glosa ya fue a revisar.
        if en_la_hoja > _TOL and abs(en_la_hoja - d.aceptado_en_respuesta) > _TOL:
            respuesta_distinta.append(
                {
                    "archivo": d.archivo,
                    "factura": d.factura,
                    "en_la_malla": d.aceptado_en_respuesta,
                    "en_la_hoja": en_la_hoja,
                    "motivo": f"La malla dice que la IPS aceptó "
                    f"{mesa_svc.pesos_del_texto(d.aceptado_en_respuesta)} al responder la glosa, y "
                    f"la hoja de trabajo trae {mesa_svc.pesos_del_texto(en_la_hoja)} aceptados en "
                    "la glosa inicial. En la mesa vale lo de la hoja.",
                }
            )
    resumen = mesa_svc.resumen(db, mesa_id)

    def suma(campo: str) -> float:
        return round(sum(x[campo] for x in aplicadas), 2)

    avisos = lectura.avisos
    logger.info(
        f"[MALLAS] mesa={mesa_id} aplicadas={len(aplicadas)} ya_igual={ya_igual} "
        f"ya_decididos={len(ya_decididos)} revisar={len(revisar)} "
        f"sin_renglon={len(sin_renglon)} sin_malla={len(sin_malla)} por={usuario}"
    )
    return {
        "estado": "completada",
        "archivos_leidos": len(lectura.archivos_leidos),
        "saltados": lectura.saltados,
        "no_mallas": lectura.no_mallas[:_LISTA_MAXIMA],
        "total_no_mallas": len(lectura.no_mallas),
        "decisiones": len(lectura.decisiones),
        "aplicadas": len(aplicadas),
        "aplicadas_detalle": aplicadas[:_LISTA_MAXIMA],
        "ya_igual": ya_igual,
        # Renglones que se aceptaron completos en la glosa inicial y la malla
        # dice lo mismo: no había nada que conciliar.
        "ya_aceptadas_en_glosa_inicial": ya_aceptadas,
        "respuesta_distinta": respuesta_distinta[:_LISTA_MAXIMA],
        "total_respuesta_distinta": len(respuesta_distinta),
        "ya_decididos": ya_decididos[:_LISTA_MAXIMA],
        "total_ya_decididos": len(ya_decididos),
        "revisar": revisar[:_LISTA_MAXIMA],
        "total_revisar": len(revisar),
        "sin_renglon": sin_renglon[:_LISTA_MAXIMA],
        "total_sin_renglon": len(sin_renglon),
        "sin_malla": sin_malla[:_LISTA_MAXIMA],
        "total_sin_malla": len(sin_malla),
        "repetidas": repetidas[:_LISTA_MAXIMA],
        "total_repetidas": len(repetidas),
        "radicados_llenados": radicados,
        "avisos": avisos[:_LISTA_MAXIMA],
        "total_avisos": len(avisos),
        # Lo que se escribió ahora, y cómo quedó toda la mesa: para que
        # cuadre a la vista.
        "totales_aplicado": {
            "acepta_ips": suma("acepta_ips"),
            "levanta_entidad": suma("levanta_entidad"),
            "ratificado": suma("ratificado"),
        },
        "totales_mesa": {
            k: resumen[k]
            for k in ("por_conciliar", "acepta_ips", "levanta_entidad", "ratificado", "pendiente")
        },
    }
