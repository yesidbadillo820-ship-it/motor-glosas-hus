r"""Consolidado en Excel de los certificados de radicación de NUEVA EPS (portal FACTRAMED).

QUÉ ES
------
Lee los certificados de radicación que entrega FACTRAMED, uno por lote
(«Certificado_Radicacion_<lote>_<guid>.pdf»), y arma un solo Excel. Lo pidió Yesid
el 03-12-2026: «luego de tener todo estos certificados vamos hacer un consolidado en
excel donde me traiga el numero del lote - numero de radicado - numero de factura -
valor radicado». Los certificados los baja descargar_certificados_nueva_eps.py, una
carpeta por número de lote; este programa también sirve con certificados bajados a
mano.

El Excel (CONSOLIDADO_CERTIFICADOS_NUEVA_EPS_<DDMMAAAA>.xlsx) lleva estas hojas:
  FACTURAS RADICADAS  una fila por factura, con las cuatro columnas pedidas: LOTE,
                      N. RADICADO, N. FACTURA y VALOR RADICADO. Para rastrear cada
                      dato van además la FECHA RADICACIÓN, la factura escrita como en
                      Dinámica (HUS y diez dígitos) y el certificado de donde salió,
                      con enlace al PDF.
  RESUMEN POR LOTE    cada certificado con su cuadre: las facturas que dice el
                      certificado contra las que se leyeron, y el «Total Radicado»
                      contra la suma de las filas.
  NOTAS DE AJUSTE     las filas de los certificados de «RADICACIÓN NOTAS DE AJUSTE»,
                      con el número de la nota. No van en FACTURAS RADICADAS ni en el
                      valor radicado: son notas, no facturas.
  SIN FACTURAS RADICADAS  los lotes cuyo certificado no trae ninguna factura radicada:
                      los vacíos (sin fecha, sin total y sin facturas) y los que traen
                      todas sus facturas como NO RADICADAS. Con lo que Mis Radicaciones
                      muestra de ese lote, si el robot lo anotó.
  CRUCE DE LOTES VACÍOS  cada lote vacío contra los lotes que sí quedaron radicados:
                      cuáles tienen la misma cantidad de facturas y el mismo total.
  FACTURAS DEL CRUCE  las facturas del lote que coincide, cuando coincide uno solo.
  NO RADICADAS        lo que el certificado trae en «FACTURAS NO RADICADAS», y si esa
                      factura sí quedó radicada en otro lote.
  REVISAR             lo que no cuadró o no se pudo leer, y las facturas que salen en
                      más de un lote.
  LEEME               qué es, de dónde salió y cómo leerlo.

Al terminar arma además el RESUMEN (resumen_certificados_nueva_eps.py): el mismo
contenido en cinco hojas y con una tabla dinámica, al lado del consolidado. Lo pidió
Yesid el 03-12-2026: «que sea mas entendible y sin tantas hojas».

CÓMO LEE EL CERTIFICADO
-----------------------
El certificado lo genera el portal con Reporting Services. La página 1 trae el lote,
el código de habilitación, la fecha de radicación, la cantidad de facturas y el
«Total Radicado». Después vienen las secciones:
  - FACTURAS RADICADAS: N. Radicado | N. Factura | Razón social | Valor Radicado;
  - FACTURAS NO RADICADAS;
  - SOPORTES, con los archivos de cada factura. Esta no se lee.

Las fechas y los valores vienen en formato de Estados Unidos. El certificado del lote
657906 dice «11/5/2026 7:45:53 AM» y «$ 6,516,200.00»; Mis Radicaciones dice
«5/11/2026» para ese lote. Es decir, el 5 de noviembre de 2026 y seis millones
quinientos dieciséis mil doscientos pesos. En el Excel van como fecha y como número.

Hay tres certificados que no son el de siempre. Salieron el 03-12-2026: al terminar la
segunda cuenta no cuadraban 207 de 5.686, y los 192 de la muestra que mandó Yesid eran:
  - el VACÍO (170): sin fecha de radicación, sin «Total Radicado» y con las dos tablas
    vacías, aunque diga «Cantidad de facturas: 12». Así lo entrega el portal;
  - el que trae TODAS sus facturas en «FACTURAS NO RADICADAS» (20), sin fecha y sin
    total. El «Total Radicado» se busca solo en los datos del lote, antes de las tablas:
    más abajo, el primer valor en pesos es el de una factura NO radicada;
  - el de «RADICACIÓN NOTAS DE AJUSTE» (2): cada fila trae, debajo de la factura,
    «Número nota:» y el número, partido en dos renglones. El número se lee de las celdas
    de la tabla del PDF, donde viene entero.

EL CRUCE DE LOS LOTES VACÍOS
----------------------------
Un certificado vacío no dice qué facturas traía el lote, y el «Resumen» del portal
tampoco: el 03-12-2026 el robot leyó los 204 y todos vienen sin facturas en sus pestañas
(la de «Facturas» se titula «Facturas radicadas» y solo lista lo radicado). Lo único que
el portal muestra de ese lote es lo de Mis Radicaciones: la fecha, la cantidad de
facturas y el «Total Facturado».

Con esos dos números se busca el lote que sí quedó radicado con la misma cantidad y el
mismo total. El caso que lo mostró: el lote vacío 23866 dice 24 facturas y $ 6.840.642,
subido el 8/10/2025 a las 3:04 p. m.; el lote 23852 quedó radicado ese día a las 3:18
p. m. con 24 facturas y $ 6.840.642. En 77.785 facturas radicadas, ninguna sale en dos
lotes: lo más probable es que el portal no radique dos veces la misma factura y que el
cargue repetido quede vacío.

Es una coincidencia de dos números, no algo que diga el portal. Facturas del mismo
precio dan el mismo total: por eso el Excel dice cuántos lotes coinciden y a cuántos
días quedó cada uno, y solo lista las facturas cuando coincide uno solo.

EL EXAMEN. Hay lotes de los que sí se saben las facturas: los que las traen todas
como NO RADICADAS. Con ellos el cruce se pone a prueba en cada corrida, sin mirar las
facturas, y el Excel dice cómo le fue («El cruce, puesto a prueba…»). El 03-12-2026 eran
25 lotes: 23 son el cargue completo de otro lote que sí quedó radicado y 2 no están
radicados en ninguno.

LOS DOS TOTALES DE UN LOTE. Un lote se cruza por lo que Mis Radicaciones dice de él
(cantidad y «Total Facturado») y por lo que suma su certificado, porque no siempre son
iguales. El 03-12-2026, con el programa corrido en el PC, los 204 vacíos coincidieron:
193 con un solo lote y 11 con varios. De esos, 24 coinciden solo por lo de Mis
Radicaciones: son 11 lotes radicados cuyo certificado suma $ 2.284.634.593 y cuyo
«Total Facturado» es $ 2.247.983.356, $ 36.651.237 menos. Y de 340 facturas que salen
como NO RADICADAS en un lote y como radicadas en otro, 12 traen otro valor. Por qué, no
lo dice el portal. El Excel lo muestra lote por lote en RESUMEN POR LOTE.

LA PISTA. Cuando ningún lote coincide, el Excel deja los lotes radicados a menos de 24
horas con la misma cantidad de facturas y un total que no se aleja más de 10 %. Pasa
cuando falta lo que Mis Radicaciones dice de los lotes radicados (certificados bajados a
mano). Es solo una pista. Medida el 03-12-2026 sin esos datos: de 11 cargues, el lote
correcto fue el primero de la pista en 10 y el segundo en 1; y en el examen señaló un
lote en 1 de los 2 que no estaban radicados en ninguno.

Cada lectura queda guardada en _robot\lecturas\<versión>\. Si se vuelve a correr, solo
se leen los certificados nuevos o cambiados. Cuando hay que leer muchos (la primera vez,
o al cambiar de versión), la lectura se reparte entre varios procesos.

CÓMO SE CORRE
-------------
PowerShell, sesión normal (sin administrador), en la carpeta del robot:

    py consolidar_certificados_nueva_eps.py
    py consolidar_certificados_nueva_eps.py "D:\USUARIO CARTERA\Documents\NUEVA EPS CERTIFICADOS DE RADICACION"

Sin carpeta, usa la del robot de los certificados. El lanzador
DESCARGAR_CERTIFICADOS_NUEVA_EPS.cmd lo trae en su menú.
Necesita pdfplumber y openpyxl: py -m pip install --user pdfplumber openpyxl
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import sys
import time
from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass, field
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

_AQUI = Path(__file__).resolve().parent
if str(_AQUI) not in sys.path:
    sys.path.insert(0, str(_AQUI))

from _dinero import a_numero  # noqa: E402  (el lector único de pesos)

VERSION = "03-12-2026-J"
# La versión del LECTOR de los PDF. Las lecturas guardadas van en una carpeta con este
# nombre, y solo cambia cuando cambia la forma de leer un certificado. Si cambiara con
# cada versión del programa, habría que releer todos los PDF (miles) sin necesidad.
VERSION_DEL_LECTOR = "03-12-2026-D"

NOMBRE_CARPETA = "NUEVA EPS CERTIFICADOS DE RADICACION"
RAIZ_CARTERA = Path(r"D:\USUARIO CARTERA\Documents")
CARPETA_ROBOT = "_robot"
CARPETA_LECTURAS = "lecturas"
# Lo que el robot lee en el «Resumen» de cada lote sin facturas radicadas.
CARPETA_RESUMENES = "resumenes"
PESTANA_FACTURAS = "Facturas"
PESTANA_DETALLE = "Detalle"
PREFIJO_EXCEL = "CONSOLIDADO_CERTIFICADOS_NUEVA_EPS"

TIPO_FACTURAS = "FACTURAS"
TIPO_NOTAS = "NOTAS DE AJUSTE"
# Excel admite 65.530 enlaces por hoja y pide «reparar» el libro que trae más. Con más
# filas que esto, el enlace al certificado va como fórmula (=HYPERLINK), que no cuenta.
MAX_ENLACES_POR_HOJA = 60_000

# Los rótulos del certificado (Reporting Services, formato de Estados Unidos).
RE_GUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)
RE_PLATA = re.compile(r"\$\s?-?\d[\d.,]*")
RE_LOTE = re.compile(r"Lote\s+radicaci[oó]n\s+(\d+)", re.I)
RE_LOTE_ENCABEZADO = re.compile(r"\bLOTE:\s*(\d+)", re.I)
RE_HABILITACION = re.compile(r"C[oó]digo\s+de\s+habilitaci[oó]n\s+(\d+)", re.I)
RE_ENTIDAD = re.compile(r"\bENTIDAD:\s*(\d+)", re.I)
RE_FECHA = re.compile(
    r"Fecha\s+radicaci[oó]n\s+(\d{1,2}/\d{1,2}/\d{4}(?:\s+\d{1,2}:\d{2}(?::\d{2})?"
    r"(?:\s*[AaPp]\.?\s*[Mm]\.?)?)?)",
    re.I,
)
RE_GENERADO = re.compile(r"Generado:\s*(\d{1,2})/(\d{1,2})/(\d{4})", re.I)
RE_CANTIDAD = re.compile(r"Cantidad\s+de\s+facturas\s+(\d+)", re.I)
RE_TOTAL = re.compile(r"Total\s+Radicado[^$]*?(\$\s?-?\d[\d.,]*)", re.I | re.S)
RE_USUARIO = re.compile(r"Usuario\s+radica\s*\n\s*([^\n]+)", re.I)
RE_ES_CERTIFICADO = re.compile(r"CERTIFICADO\s+DE[\s\S]{0,80}?RADICACI[OÓ]N", re.I)

RE_SECCION_RADICADAS = re.compile(r"^-?\s*FACTURAS\s+RADICADAS\b", re.I)
RE_SECCION_NO_RADICADAS = re.compile(r"^-?\s*FACTURAS\s+NO\s+RADICADAS\b", re.I)
RE_SECCION_SOPORTES = re.compile(r"^-?\s*SOPORTES\b", re.I)
# El título del certificado de notas: «CERTIFICADO DE RADICACIÓN NOTAS DE AJUSTE».
RE_TITULO_NOTAS = re.compile(r"^\s*NOTAS\s+DE\s+AJUSTE\s*$", re.I | re.M)
# Encabezado y pie de cada página, y los títulos de las columnas: no son datos.
RE_RENGLON_DE_ADORNO = re.compile(
    r"^(?:CERTIFICADO\s+DE\b.*|LOTE:\s*\d+|ENTIDAD:\s*\d+.*|RADICACI[OÓ]N|NOTAS\s+DE\s+AJUSTE"
    r"|Generado:.*|\d+\s+de\s+\d+|N\.\s*Radicado\b.*|N\.\s*Fact\w*\b.*|Valor\s+Radicado"
    r"|Raz[oó]n\s+social)$",
    re.I,
)
# En el certificado de notas, debajo de la factura: «Número nota:» y el número.
RE_NUMERO_NOTA = re.compile(r"^N[uú]mero\s+nota\s*:\s*(?P<resto>.*)$", re.I)
RE_NOTA_EN_CELDA = re.compile(r"N[uú]mero\s+nota\s*:\s*([\s\S]*)$", re.I)
RE_FILA_RADICADA = re.compile(
    r"^(?P<radicado>[A-Z]{2,}\d{4,})\s+(?P<factura>[A-Z]{1,6}-?\s?\d{3,})\b\s*(?P<resto>.*)$"
)
RE_FILA_NO_RADICADA = re.compile(r"^(?P<factura>[A-Z]{1,6}-?\s?\d{3,})\b\s*(?P<resto>.*)$")
RE_SOLO_PLATA = re.compile(r"^\$\s?-?\d[\d.,]*$")
RE_NOMBRE_ARCHIVO = re.compile(r"Certificado_Radicacion_(\d+)", re.I)
# Una tabla del portal: cuál de sus columnas trae el número de la factura.
RE_FACTURA_SUELTA = re.compile(r"^([A-Z]{1,6})?0*(\d{3,})$")
RE_ENCABEZADO_FACTURA = re.compile(r"factura", re.I)
RE_ENCABEZADO_NO_ES_FACTURA = re.compile(
    r"fecha|valor|total|cantidad|estado|tipo|radicad|cuv|lote|c[oó]digo|nota", re.I
)
RE_ENCABEZADO_PREFIJO = re.compile(r"prefijo", re.I)
RE_VALOR_TOTAL_RADICADO = re.compile(r"valor\s+total\s+radicado", re.I)


def a_pesos(texto: str | None) -> Decimal | None:
    """«$254,500.00» (Estados Unidos) o «$ 254.500,00» (Colombia) → 254500.00.

    Lo lee el lector único de pesos del repositorio (`_dinero.a_numero`): en `tools/`
    la regla vive en un solo sitio (`tests/test_tools/test_un_solo_lector_de_pesos.py`).
    Aquí solo se agrega que un texto sin cifras es «sin valor» (None) y no cero, y se
    deja en Decimal con dos decimales para que las sumas cuadren al centavo."""
    if not texto or not re.search(r"\d", texto):
        return None
    return Decimal(str(a_numero(texto))).quantize(Decimal("0.01"))


def factura_dgh(factura: str) -> str:
    """HUS578845 → HUS0000578845, como la escribe Dinámica Gerencial."""
    m = re.fullmatch(r"\s*(HUS)\s*0*(\d{1,10})\s*", factura or "", re.I)
    if not m:
        return (factura or "").strip()
    return "HUS" + m.group(2).zfill(10)


def _orden_de_fecha(primero: int, segundo: int, generado: tuple[int, int] | None) -> str:
    """«MD» (Estados Unidos, lo que trae el certificado) o «DM». Solo cambia si los
    números lo prueban: un mes no pasa de 12."""
    if primero > 12 >= segundo:
        return "DM"
    if segundo > 12 >= primero:
        return "MD"
    if generado:
        g1, g2 = generado
        if g1 > 12 >= g2:
            return "DM"
        if g2 > 12 >= g1:
            return "MD"
    return "MD"


def leer_fecha(texto: str, generado: tuple[int, int] | None = None) -> datetime | None:
    m = re.match(
        r"\s*(\d{1,2})/(\d{1,2})/(\d{4})(?:\s+(\d{1,2}):(\d{2})(?::(\d{2}))?\s*([AaPp])?)?",
        texto or "",
    )
    if not m:
        return None
    a, b, anio = int(m.group(1)), int(m.group(2)), int(m.group(3))
    mes, dia = (a, b) if _orden_de_fecha(a, b, generado) == "MD" else (b, a)
    hora = int(m.group(4) or 0)
    minuto = int(m.group(5) or 0)
    segundo = int(m.group(6) or 0)
    ampm = (m.group(7) or "").upper()
    if ampm == "P" and hora < 12:
        hora += 12
    elif ampm == "A" and hora == 12:
        hora = 0
    try:
        return datetime(anio, mes, dia, hora, minuto, segundo)
    except ValueError:
        return None


def fecha_del_portal(texto: str) -> datetime | None:
    """«5/11/2026 7:45:15 a. m.» (Mis Radicaciones: día/mes/año) → datetime. Al revés que
    el certificado, que trae mes/día/año."""
    m = re.match(
        r"\s*(\d{1,2})/(\d{1,2})/(\d{4})(?:\s+(\d{1,2}):(\d{2})(?::(\d{2}))?\s*([ap])?)?",
        texto or "",
        re.I,
    )
    if not m:
        return None
    dia, mes, anio = int(m.group(1)), int(m.group(2)), int(m.group(3))
    hora, minuto, seg = int(m.group(4) or 0), int(m.group(5) or 0), int(m.group(6) or 0)
    ampm = (m.group(7) or "").lower()
    if ampm == "p" and hora < 12:
        hora += 12
    elif ampm == "a" and hora == 12:
        hora = 0
    try:
        return datetime(anio, mes, dia, hora, minuto, seg)
    except ValueError:
        return None


@dataclass
class FilaRadicada:
    radicado: str
    factura: str
    valor: Decimal | None
    razon_social: str = ""
    con_nota: bool = False  # el certificado trae «Número nota:» debajo de la factura
    nota: str = ""  # el número de la nota de ajuste, leído de la celda del PDF


@dataclass
class FilaNoRadicada:
    factura: str
    valor: Decimal | None
    texto: str = ""


@dataclass
class Certificado:
    archivo: str
    lote: str = ""
    lote_del_nombre: str = ""
    codigo_habilitacion: str = ""
    fecha_texto: str = ""
    fecha: datetime | None = None
    cantidad: int | None = None
    total: Decimal | None = None
    total_tabla: Decimal | None = None
    guid: str = ""
    usuario: str = ""
    radicadas: list[FilaRadicada] = field(default_factory=list)
    no_radicadas: list[FilaNoRadicada] = field(default_factory=list)
    sin_entender: list[str] = field(default_factory=list)
    error: str = ""
    tipo: str = TIPO_FACTURAS

    @property
    def suma(self) -> Decimal:
        return sum((f.valor or Decimal(0) for f in self.radicadas), Decimal(0))

    @property
    def de_notas(self) -> bool:
        """El certificado de «RADICACIÓN NOTAS DE AJUSTE»: sus filas son notas."""
        return self.tipo == TIPO_NOTAS

    @property
    def vacio(self) -> bool:
        """Sin fecha de radicación, sin «Total Radicado» y sin una sola factura en las dos
        tablas. Así entrega el portal el certificado de algunos lotes (170 en la muestra
        del 03-12-2026): no es un error de lectura, y va en SIN FACTURAS RADICADAS."""
        return (
            not self.error
            and bool(self.lote)
            and not self.radicadas
            and not self.no_radicadas
            and self.total is None
            and not self.fecha_texto
        )

    @property
    def solo_no_radicadas(self) -> bool:
        """Todas sus facturas salen en «FACTURAS NO RADICADAS» y no trae «Total Radicado»."""
        return not self.error and not self.radicadas and bool(self.no_radicadas) and not self.total

    @property
    def sin_radicadas(self) -> bool:
        return self.vacio or self.solo_no_radicadas

    @property
    def que_es(self) -> str:
        if self.error:
            return "No se leyó"
        if self.vacio:
            return "Vacío"
        if self.solo_no_radicadas:
            return "Todas no radicadas"
        return "Notas de ajuste" if self.de_notas else "Facturas"

    def problemas(self) -> list[str]:
        if self.error:
            return [self.error]
        p: list[str] = []
        if not self.lote:
            p.append("no se encontró el número del lote")
        if self.lote and self.lote_del_nombre and self.lote != self.lote_del_nombre:
            p.append(f"el archivo dice lote {self.lote_del_nombre} y el certificado {self.lote}")
        if not self.radicadas and not self.no_radicadas and not self.vacio:
            p.append("no se leyó ninguna factura")
        sin_valor = [f.factura for f in self.radicadas if f.valor is None]
        if sin_valor:
            p.append("facturas sin valor: " + ", ".join(sin_valor[:10]))
        if self.cantidad is not None and not self.vacio:
            n_rad, n_todas = len(self.radicadas), len(self.radicadas) + len(self.no_radicadas)
            if self.cantidad not in (n_rad, n_todas):
                p.append(f"el certificado dice {self.cantidad} facturas y se leyeron {n_rad}")
        if self.total is not None and self.suma != self.total:
            p.append(
                f"el Total Radicado es {_pesos(self.total)} y las filas suman {_pesos(self.suma)}"
            )
        if self.total_tabla is not None and self.suma != self.total_tabla:
            p.append(
                f"el total de la tabla es {_pesos(self.total_tabla)} y las filas suman "
                f"{_pesos(self.suma)}"
            )
        if self.sin_entender:
            p.append(f"{len(self.sin_entender)} renglón(es) sin entender")
        sin_numero = [f.radicado for f in self.radicadas if es_nota(self, f) and not f.nota]
        if sin_numero:
            p.append("notas de ajuste sin el número de la nota: " + ", ".join(sin_numero[:10]))
        return p

    @property
    def cuadra(self) -> bool:
        return not self.problemas()


def es_nota(cert: Certificado, fila: FilaRadicada) -> bool:
    """La fila es una nota de ajuste y no una factura radicada."""
    return cert.de_notas or fila.con_nota


def _pesos(valor: Decimal | None) -> str:
    if valor is None:
        return "—"
    entero = f"{valor:,.2f}"  # 6,516,200.00
    return "$ " + entero.replace(",", "X").replace(".", ",").replace("X", ".")


def _plata_al_final(resto: str) -> tuple[str, Decimal | None]:
    montos = list(RE_PLATA.finditer(resto))
    if not montos:
        return resto.strip(), None
    ultimo = montos[-1]
    return (resto[: ultimo.start()] + resto[ultimo.end() :]).strip(), a_pesos(ultimo.group())


def _es_seccion(linea: str) -> bool:
    return bool(
        RE_SECCION_RADICADAS.match(linea)
        or RE_SECCION_NO_RADICADAS.match(linea)
        or RE_SECCION_SOPORTES.match(linea)
    )


def _datos_del_lote(texto: str) -> str:
    """Lo que va antes de la primera tabla: lote, fecha, cantidad, «Total Radicado» y
    usuario. La fecha y el total se buscan solo aquí. Un certificado sin «Total Radicado»
    trae valores en pesos más abajo, en «FACTURAS NO RADICADAS», y no son el total (así
    se leyeron mal 20 certificados el 03-12-2026)."""
    lineas: list[str] = []
    for crudo in (texto or "").splitlines():
        if _es_seccion(crudo.strip()):
            break
        lineas.append(crudo)
    return "\n".join(lineas)


def leer_texto_certificado(
    texto: str, archivo: str = "", notas: dict[str, str] | None = None
) -> Certificado:
    """El texto del certificado (como lo saca pdfplumber, página tras página) → los datos.
    `notas` es N. Radicado → número de la nota de ajuste, leído de la tabla del PDF."""
    cert = Certificado(archivo=archivo)
    m = RE_NOMBRE_ARCHIVO.search(Path(archivo).name) if archivo else None
    cert.lote_del_nombre = m.group(1) if m else ""
    if not RE_ES_CERTIFICADO.search(texto or ""):
        cert.error = "no es un certificado de radicación de FACTRAMED"
        return cert
    datos = _datos_del_lote(texto)
    if RE_TITULO_NOTAS.search(datos):
        cert.tipo = TIPO_NOTAS
    m = RE_LOTE.search(texto) or RE_LOTE_ENCABEZADO.search(texto)
    cert.lote = m.group(1) if m else ""
    m = RE_HABILITACION.search(texto) or RE_ENTIDAD.search(texto)
    cert.codigo_habilitacion = m.group(1) if m else ""
    m = RE_GENERADO.search(texto)
    generado = (int(m.group(1)), int(m.group(2))) if m else None
    m = RE_FECHA.search(datos)
    if m:
        cert.fecha_texto = m.group(1).strip()
        cert.fecha = leer_fecha(cert.fecha_texto, generado)
    m = RE_CANTIDAD.search(datos)
    cert.cantidad = int(m.group(1)) if m else None
    m = RE_TOTAL.search(datos)
    cert.total = a_pesos(m.group(1)) if m else None
    m = RE_GUID.search(texto)
    cert.guid = m.group(0).lower() if m else ""
    m = RE_USUARIO.search(datos)
    cert.usuario = m.group(1).strip() if m else ""

    seccion = ""
    en_nota = False  # los renglones que siguen son el número de la nota de la última fila
    for crudo in texto.splitlines():
        linea = re.sub(r"\s+", " ", crudo).strip()
        if not linea:
            continue
        if RE_SECCION_NO_RADICADAS.match(linea):
            seccion, en_nota = "no", False
            continue
        if RE_SECCION_RADICADAS.match(linea):
            seccion, en_nota = "si", False
            continue
        if RE_SECCION_SOPORTES.match(linea):
            break
        if not seccion or RE_RENGLON_DE_ADORNO.match(linea):
            continue
        if seccion == "si":
            en_nota = _renglon_radicadas(cert, linea, en_nota)
        else:
            _renglon_no_radicadas(cert, linea)
    for fila in cert.radicadas:
        if es_nota(cert, fila):
            fila.nota = (notas or {}).get(fila.radicado, "")
    return cert


def _renglon_radicadas(cert: Certificado, linea: str, en_nota: bool = False) -> bool:
    """Un renglón de «FACTURAS RADICADAS». Devuelve si lo que sigue es todavía el número
    de la nota de la última fila: en el certificado de notas de ajuste, la celda de la
    factura trae debajo «Número nota:» y el número, partido en renglones («DGNA_» y
    «170426082829263»). El número no se arma con esos pedazos: se lee entero de la celda
    de la tabla del PDF (`notas_del_pdf`)."""
    fila = RE_FILA_RADICADA.match(linea)
    if fila:
        razon, valor = _plata_al_final(fila.group("resto"))
        cert.radicadas.append(
            FilaRadicada(
                radicado=fila.group("radicado"),
                factura=re.sub(r"\s+", "", fila.group("factura")),
                valor=valor,
                razon_social=razon,
            )
        )
        return False
    ultima = cert.radicadas[-1] if cert.radicadas else None
    nota = RE_NUMERO_NOTA.match(linea)
    if nota and ultima is not None:
        ultima.con_nota = True
        # En ese mismo renglón sigue la razón social, que no cupo arriba («SANTANDER»).
        palabras = [x for x in nota.group("resto").split() if not re.search(r"[\d_]", x)]
        if palabras:
            ultima.razon_social = f"{ultima.razon_social} {' '.join(palabras)}".strip()
        return True
    resto, valor = _plata_al_final(linea)
    if valor is None:
        if en_nota:
            return True  # un pedazo del número de la nota
        if ultima is not None:
            # La razón social que no cupo en un renglón («SANTANDER»).
            ultima.razon_social = f"{ultima.razon_social} {linea}".strip()
            return False
    elif ultima is not None and ultima.valor is None:
        # El valor quedó en el renglón de abajo, solo o con el resto de la razón social.
        ultima.valor = valor
        if resto and not en_nota:
            ultima.razon_social = f"{ultima.razon_social} {resto}".strip()
        return False
    elif not resto:
        cert.total_tabla = valor  # el total, debajo de la última factura
        return False
    cert.sin_entender.append(linea)
    return False


def _renglon_no_radicadas(cert: Certificado, linea: str) -> None:
    fila = RE_FILA_NO_RADICADA.match(linea)
    if fila:
        _, valor = _plata_al_final(fila.group("resto"))
        cert.no_radicadas.append(
            FilaNoRadicada(
                factura=re.sub(r"\s+", "", fila.group("factura")), valor=valor, texto=linea
            )
        )
        return
    if RE_SOLO_PLATA.match(linea):
        ultima = cert.no_radicadas[-1] if cert.no_radicadas else None
        if ultima is not None and ultima.valor is None:
            ultima.valor = a_pesos(linea)
        return  # el total de las no radicadas no hace falta
    if cert.no_radicadas:
        ultima = cert.no_radicadas[-1]
        ultima.texto = f"{ultima.texto} {linea}".strip()
        return
    cert.sin_entender.append(linea)


# ─── Leer los PDF ───────────────────────────────────────────────────────────


def _exigir_pdfplumber():
    try:
        import pdfplumber  # noqa: PLC0415
    except ImportError:
        sys.stderr.write(
            "ERROR: falta pdfplumber, el lector de PDF. Instálelo con:\n"
            "    py -m pip install --user pdfplumber openpyxl\n"
            "O corra DESCARGAR_CERTIFICADOS_NUEVA_EPS.cmd, que lo instala solo.\n"
        )
        raise SystemExit(2) from None
    return pdfplumber


def _notas_de_las_tablas(tablas: list) -> dict[str, str]:
    """N. Radicado → número de la nota, de las celdas de las tablas de una página. En la
    celda de la factura viene «HUS484375 / Número nota: / DGNA_ / 170426082829263»: el
    número es lo que sigue a «Número nota:», sin los saltos de renglón."""
    notas: dict[str, str] = {}
    for tabla in tablas or []:
        for fila in tabla or []:
            celdas = [str(c or "") for c in fila or []]
            if len(celdas) < 2:
                continue
            radicado = re.sub(r"\s+", "", celdas[0])
            m = RE_NOTA_EN_CELDA.search(celdas[1])
            numero = re.sub(r"\s+", "", m.group(1)) if m else ""
            if radicado and numero:
                notas[radicado] = numero
    return notas


def leer_pdf(ruta: Path) -> tuple[str, dict[str, str]]:
    """El texto de las páginas, hasta la sección SOPORTES (lo de después no se usa y es
    lo más largo del certificado: en el del lote 657906, cuatro de sus seis páginas), y
    los números de las notas de ajuste, si el certificado las trae."""
    pdfplumber = _exigir_pdfplumber()
    partes: list[str] = []
    notas: dict[str, str] = {}
    with pdfplumber.open(str(ruta)) as pdf:
        for pagina in pdf.pages:
            texto = pagina.extract_text() or ""
            partes.append(texto)
            if re.search(r"N[uú]mero\s+nota\s*:", texto, re.I):
                # Solo en las páginas con notas: sacar las tablas es lo más lento.
                with contextlib.suppress(Exception):  # sin tabla, la fila va a REVISAR
                    notas.update(_notas_de_las_tablas(pagina.extract_tables()))
            if any(RE_SECCION_SOPORTES.match(r.strip()) for r in texto.splitlines()):
                break
    return "\n".join(partes), notas


def texto_del_pdf(ruta: Path) -> str:
    return leer_pdf(ruta)[0]


def leer_certificado(ruta: Path, base: Path | None = None) -> Certificado:
    nombre = str(ruta.relative_to(base)) if base and ruta.is_relative_to(base) else ruta.name
    try:
        texto, notas = leer_pdf(ruta)
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001 — un PDF dañado no tumba el consolidado
        return Certificado(archivo=nombre, error=f"no se pudo leer el PDF: {e}"[:300])
    return leer_texto_certificado(texto, nombre, notas)


def _a_json(cert: Certificado) -> dict:
    datos = asdict(cert)
    datos["fecha"] = cert.fecha.isoformat() if cert.fecha else None
    for clave in ("total", "total_tabla"):
        datos[clave] = str(datos[clave]) if datos[clave] is not None else None
    for fila in datos["radicadas"] + datos["no_radicadas"]:
        fila["valor"] = str(fila["valor"]) if fila["valor"] is not None else None
    return datos


def _de_json(datos: dict) -> Certificado:
    dec = lambda v: Decimal(v) if v is not None else None  # noqa: E731
    return Certificado(
        archivo=datos["archivo"],
        lote=datos.get("lote", ""),
        lote_del_nombre=datos.get("lote_del_nombre", ""),
        codigo_habilitacion=datos.get("codigo_habilitacion", ""),
        fecha_texto=datos.get("fecha_texto", ""),
        fecha=datetime.fromisoformat(datos["fecha"]) if datos.get("fecha") else None,
        cantidad=datos.get("cantidad"),
        total=dec(datos.get("total")),
        total_tabla=dec(datos.get("total_tabla")),
        guid=datos.get("guid", ""),
        usuario=datos.get("usuario", ""),
        radicadas=[
            FilaRadicada(
                f["radicado"],
                f["factura"],
                dec(f["valor"]),
                f.get("razon_social", ""),
                bool(f.get("con_nota")),
                f.get("nota", ""),
            )
            for f in datos.get("radicadas", [])
        ],
        no_radicadas=[
            FilaNoRadicada(f["factura"], dec(f["valor"]), f.get("texto", ""))
            for f in datos.get("no_radicadas", [])
        ],
        sin_entender=list(datos.get("sin_entender", [])),
        error=datos.get("error", ""),
        tipo=datos.get("tipo", TIPO_FACTURAS),
    )


def _huella(ruta: Path) -> str:
    est = ruta.stat()
    return f"{est.st_size}-{int(est.st_mtime)}"


def _ruta_lectura(base: Path, ruta: Path) -> Path:
    """Una carpeta por versión del lector (`VERSION_DEL_LECTOR`). Así una ventana que
    sigue bajando con un lector anterior y el consolidado nuevo no se pisan las lecturas
    una a la otra (cada pisada obligaba a releer todos los PDF)."""
    relativo = ruta.relative_to(base) if ruta.is_relative_to(base) else Path(ruta.name)
    nombre = "__".join(relativo.with_suffix("").parts) + ".json"
    return base / CARPETA_ROBOT / CARPETA_LECTURAS / VERSION_DEL_LECTOR / nombre


def lectura_guardada(ruta: Path, base: Path) -> Certificado | None:
    """La lectura de ese PDF que ya está en _robot\\lecturas\\<versión>\\, si el PDF no
    cambió desde entonces."""
    with contextlib.suppress(OSError, ValueError, KeyError, TypeError):
        guardado = json.loads(_ruta_lectura(base, ruta).read_text(encoding="utf-8"))
        if (
            guardado.get("huella") == _huella(ruta)
            and guardado.get("version") == VERSION_DEL_LECTOR
        ):
            return _de_json(guardado["certificado"])
    return None


def leer_con_memoria(ruta: Path, base: Path) -> Certificado:
    """Como leer_certificado, pero guarda la lectura en _robot\\lecturas\\<versión>\\ y la
    reusa si el PDF no cambió. Así el consolidado de miles de lotes no se relee entero."""
    guardada = lectura_guardada(ruta, base)
    if guardada is not None:
        return guardada
    destino = _ruta_lectura(base, ruta)
    huella = _huella(ruta)
    cert = leer_certificado(ruta, base)
    if not cert.error.startswith("no se pudo leer"):
        with contextlib.suppress(OSError):
            destino.parent.mkdir(parents=True, exist_ok=True)
            temporal = destino.with_name(destino.name + ".tmp")
            temporal.write_text(
                json.dumps(
                    {
                        "version": VERSION_DEL_LECTOR,
                        "huella": huella,
                        "certificado": _a_json(cert),
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            temporal.replace(destino)
    return cert


def buscar_certificados(base: Path) -> list[Path]:
    """Los PDF de la carpeta y sus subcarpetas, sin la del robot ni los parciales."""
    encontrados = []
    for ruta in base.rglob("*"):
        if ruta.suffix.lower() != ".pdf" or not ruta.is_file():
            continue
        if CARPETA_ROBOT in ruta.relative_to(base).parts:
            continue
        encontrados.append(ruta)
    return sorted(encontrados)


def listado_del_portal(base: Path) -> dict[str, dict]:
    """Lo que Mis Radicaciones muestra de cada lote: la fecha, la cantidad de facturas y
    el «Total Facturado», como lo anotó el robot en _robot\\avance_<cuenta>.json. Es lo
    único que se sabe de un lote cuyo certificado viene vacío. Sin esos archivos (los
    certificados se bajaron a mano), no hay nada que agregar."""
    listado: dict[str, dict] = {}
    for ruta in sorted((base / CARPETA_ROBOT).glob("avance_*.json")):
        try:
            lotes = json.loads(ruta.read_text(encoding="utf-8")).get("lotes") or {}
        except (OSError, ValueError, AttributeError) as e:
            # Se dice: sin ese archivo, los lotes de esa cuenta salen en SIN FACTURAS
            # RADICADAS con las tres columnas «EN MIS RADICACIONES» en blanco.
            print(
                f"   (no pude leer {ruta.name}: {str(e)[:120] or type(e).__name__}. Sus lotes "
                "van sin lo de Mis Radicaciones en la hoja SIN FACTURAS RADICADAS.)",
                flush=True,
            )
            continue
        if not isinstance(lotes, dict):
            continue
        for lote, registro in lotes.items():
            if not isinstance(registro, dict) or str(lote) in listado:
                continue
            cantidad = re.sub(r"\D", "", str(registro.get("cantidad") or ""))
            listado[str(lote)] = {
                "fecha_texto": str(registro.get("fecha") or ""),
                "fecha": fecha_del_portal(str(registro.get("fecha") or "")),
                "cantidad": int(cantidad) if cantidad else None,
                "total": a_pesos(str(registro.get("total") or "")),
            }
    return listado


# ─── El «Resumen» de los lotes sin facturas radicadas ───────────────────────


def resumenes_del_portal(base: Path) -> dict[str, dict]:
    """Lo que el robot leyó en el «Resumen» de cada lote (los campos de «Lote» y las
    pestañas «Detalle» y «Facturas»), como quedó en _robot\\resumenes\\<lote>.json. De un
    lote con el certificado vacío, es lo único que dice qué facturas tenía."""
    resumenes: dict[str, dict] = {}
    for ruta in sorted((base / CARPETA_ROBOT / CARPETA_RESUMENES).glob("*.json")):
        try:
            datos = json.loads(ruta.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            print(
                f"   (no pude leer {ruta.name}: {str(e)[:120] or type(e).__name__}. Ese lote va "
                "sin lo de su «Resumen».)",
                flush=True,
            )
            continue
        if isinstance(datos, dict) and datos.get("lote"):
            resumenes[str(datos["lote"])] = datos
    return resumenes


def clave_de_factura(texto: str) -> tuple[str, str] | None:
    """«HUS578845», «HUS0000578845» o «HUS-578845» → ("HUS", "578845"). Un número suelto,
    «578845», → ("", "578845"). None si no parece el número de una factura."""
    limpio = re.sub(r"[\s\-_]", "", str(texto or "").upper())
    m = RE_FACTURA_SUELTA.fullmatch(limpio)
    return (m.group(1) or "", m.group(2)) if m else None


@dataclass
class TablaDelResumen:
    """La tabla de la pestaña «Facturas» de un lote, como la leyó el robot, y cuál de sus
    columnas trae el número de la factura."""

    encabezados: list[str]
    filas: list[list[str]]
    columna: int
    columna_prefijo: int | None = None
    vacia: str = ""  # lo que dice el renglón de «no hay datos», si lo trae

    def factura_de(self, fila: list[str]) -> str:
        """El número de la factura de ese renglón: «HUS578845». Si el portal la muestra
        sin el prefijo, va el número solo, o con el prefijo de su columna si viene
        aparte. «» si el renglón no trae una factura (un renglón de totales)."""
        if self.columna >= len(fila):
            return ""
        clave = clave_de_factura(fila[self.columna])
        if clave is None:
            return ""
        prefijo = clave[0]
        if not prefijo and self.columna_prefijo is not None and self.columna_prefijo < len(fila):
            prefijo = re.sub(r"[^A-Z]", "", str(fila[self.columna_prefijo] or "").upper())[:6]
        return prefijo + clave[1]

    @property
    def facturas(self) -> list[str]:
        """Las facturas de la tabla. Con el prefijo HUS, como las escribe Dinámica."""
        return [factura_dgh(f) for f in map(self.factura_de, self.filas) if f]


def _columna_de_factura(
    encabezados: list[str], filas: list[list[str]], prefijos: Iterable[str] | None = None
) -> int | None:
    """Cuál columna de una tabla del portal trae el número de la factura. `prefijos` son
    los de las facturas que ya se conocen (HUS): una columna con «FMED172621» (el
    radicado) no se confunde con la de la factura."""
    conocidos = {p.upper() for p in prefijos or [] if p}
    ancho = max([len(encabezados), *(len(f) for f in filas)], default=0)

    def es_otra_cosa(i: int) -> bool:
        return bool(
            RE_ENCABEZADO_NO_ES_FACTURA.search(encabezados[i] if i < len(encabezados) else "")
        )

    def dice_factura(i: int) -> bool:
        h = encabezados[i] if i < len(encabezados) else ""
        return bool(RE_ENCABEZADO_FACTURA.search(h)) and not es_otra_cosa(i)

    def parte(i: int, que: str) -> float:
        celdas = [str(f[i]).strip() for f in filas if i < len(f) and str(f[i] or "").strip()]
        buenas = 0
        for celda in celdas:
            clave = clave_de_factura(celda)
            if clave is None:
                continue
            if que == "conocido":
                buenas += clave[0] in conocidos
            elif que == "con prefijo":
                buenas += bool(clave[0])
            else:
                buenas += 1
        return buenas / len(celdas) if celdas else 0.0

    if not filas:
        return next((i for i in range(ancho) if dice_factura(i)), None)

    def la_mejor(que: str, vale: Callable[[int], bool]) -> int | None:
        orden = sorted(
            (i for i in range(ancho) if vale(i)),
            key=lambda i: (-parte(i, que), not dice_factura(i), i),
        )
        return orden[0] if orden and parte(orden[0], que) >= 0.6 else None

    # Del más seguro al menos seguro:
    #   1. la columna con facturas de un prefijo que ya se conoce (HUS);
    #   2. la que el encabezado llama factura y trae letras y números;
    #   3. la que el encabezado llama factura y trae el número solo;
    #   4. una con letras y números, si el encabezado no dice que es otra cosa.
    pasos: list[tuple[str, Callable[[int], bool]]] = [
        ("conocido", lambda i: bool(conocidos)),
        ("con prefijo", dice_factura),
        ("numero", dice_factura),
        ("con prefijo", lambda i: not es_otra_cosa(i)),
    ]
    for que, vale in pasos:
        columna = la_mejor(que, vale)
        if columna is not None:
            return columna
    return None


def facturas_del_resumen(
    resumen: dict | None, prefijos: Iterable[str] | None = None
) -> TablaDelResumen | None:
    """La tabla de facturas de la pestaña «Facturas» de ese «Resumen»: la que tenga una
    columna con números de factura. None si la pestaña no trae una tabla así."""
    pestana = next(
        (p for p in (resumen or {}).get("pestanas") or [] if p.get("nombre") == PESTANA_FACTURAS),
        None,
    )
    mejor: TablaDelResumen | None = None
    for tabla in (pestana or {}).get("tablas") or []:
        encabezados = [str(h or "") for h in tabla.get("encabezados") or []]
        filas = [[str(c or "") for c in fila] for fila in tabla.get("filas") or []]
        columna = _columna_de_factura(encabezados, filas, prefijos)
        if columna is None:
            continue
        candidata = TablaDelResumen(
            encabezados,
            filas,
            columna,
            next((i for i, h in enumerate(encabezados) if RE_ENCABEZADO_PREFIJO.search(h)), None),
            str(tabla.get("vacia") or ""),
        )
        if mejor is None or len(candidata.facturas) > len(mejor.facturas):
            mejor = candidata
    return mejor


def campo_del_resumen(resumen: dict | None, patron: re.Pattern) -> str:
    """El valor del campo de la pestaña «Lote» cuyo rótulo cumple `patron`."""
    for par in (resumen or {}).get("campos") or []:
        if len(par) == 2 and patron.search(str(par[0])):
            return str(par[1] or "")
    return ""


def texto_de_la_pestana(resumen: dict | None, nombre: str) -> str:
    """Lo que dice esa pestaña cuando no trae tablas, en un renglón."""
    for pestana in (resumen or {}).get("pestanas") or []:
        if pestana.get("nombre") == nombre:
            vacias = [str(t.get("vacia") or "") for t in pestana.get("tablas") or []]
            texto = " | ".join(v for v in vacias if v) or str(pestana.get("texto") or "")
            return re.sub(r"\s+", " ", texto).strip()[:500]
    return ""


def nombres_de_columnas(encabezados: list[str], ancho: int) -> list[str]:
    """Un nombre distinto para cada columna de una tabla del portal: la que no trae
    encabezado se llama «(columna N)», y la que lo repite lleva «(2)»."""
    vistos: dict[str, int] = {}
    nombres = []
    for i in range(ancho):
        nombre = (encabezados[i] if i < len(encabezados) else "").strip() or f"(columna {i + 1})"
        vistos[nombre] = vistos.get(nombre, 0) + 1
        nombres.append(nombre if vistos[nombre] == 1 else f"{nombre} ({vistos[nombre]})")
    return nombres


# ─── El Excel ───────────────────────────────────────────────────────────────


def _orden_de_lote(lote: str) -> int:
    return int(lote) if lote.isdigit() else 0


@dataclass
class Consolidado:
    base: Path
    certificados: list[Certificado]
    no_son: list[Certificado]
    # Lo que Mis Radicaciones muestra de cada lote, si el robot lo anotó.
    listado: dict[str, dict] = field(default_factory=dict)
    # Lo que el robot leyó en el «Resumen» de cada lote, si lo leyó.
    resumenes: dict[str, dict] = field(default_factory=dict)

    def _pares(self, notas: bool) -> list[tuple[Certificado, FilaRadicada]]:
        return [(c, f) for c in self.certificados for f in c.radicadas if es_nota(c, f) == notas]

    @staticmethod
    def _ordenar(pares: list[tuple[Certificado, FilaRadicada]]) -> list:
        pares.sort(
            key=lambda p: (p[0].fecha or datetime.max, _orden_de_lote(p[0].lote), p[1].radicado)
        )
        return pares

    def filas(self) -> list[tuple[Certificado, FilaRadicada]]:
        """Las facturas radicadas. Las notas de ajuste van aparte (`notas`)."""
        return self._ordenar(self._pares(notas=False))

    def notas(self) -> list[tuple[Certificado, FilaRadicada]]:
        return self._ordenar(self._pares(notas=True))

    def sin_radicadas(self) -> list[Certificado]:
        """Los certificados que no traen ninguna factura radicada: vacíos, o con todas
        sus facturas en «FACTURAS NO RADICADAS»."""
        return sorted(
            (c for c in self.certificados if c.sin_radicadas),
            key=lambda c: _orden_de_lote(c.lote),
        )

    def donde_se_radico(self) -> dict[str, list[tuple[str, str]]]:
        """Factura (como en Dinámica) → los (lote, radicado) donde salió radicada."""
        donde: dict[str, list[tuple[str, str]]] = defaultdict(list)
        for c, f in self._pares(notas=False):
            donde[factura_dgh(f.factura)].append((c.lote, f.radicado))
        return donde

    def prefijos(self) -> set[str]:
        """Los prefijos de las facturas radicadas (HUS). Con ellos se reconoce, en una
        tabla del portal, cuál columna trae el número de la factura."""
        prefijos = set()
        for _, f in self._pares(notas=False):
            clave = clave_de_factura(f.factura)
            if clave and clave[0]:
                prefijos.add(clave[0])
        return prefijos

    def de_los_sin_radicar(self) -> list["LoteLeido"]:
        """De cada lote sin facturas radicadas cuyo «Resumen» ya leyó el robot: la tabla
        de su pestaña «Facturas» y dónde quedó radicada cada una de esas facturas."""
        if not self.resumenes:
            return []
        prefijos = self.prefijos()
        donde = self.donde_se_radico()
        por_numero: dict[str, list[tuple[str, str]]] = defaultdict(list)
        for factura, lugares in donde.items():
            clave = clave_de_factura(factura)
            if clave:
                por_numero[clave[1]].extend(lugares)
        leidos = []
        for cert in self.sin_radicadas():
            resumen = self.resumenes.get(cert.lote)
            if resumen is None:
                continue
            tabla = facturas_del_resumen(resumen, prefijos)
            filas = []
            for fila in tabla.filas if tabla else []:
                factura = tabla.factura_de(fila)
                clave = clave_de_factura(factura) if factura else None
                if clave is None:
                    filas.append(FacturaLeida(fila, "", [], False))
                elif clave[0]:
                    filas.append(
                        FacturaLeida(fila, factura, donde.get(factura_dgh(factura), []), False)
                    )
                else:
                    filas.append(FacturaLeida(fila, factura, por_numero.get(clave[1], []), True))
            leidos.append(LoteLeido(cert, resumen, tabla, filas))
        return leidos

    def donde_quedaron(
        self, cert: Certificado, donde: dict[str, list[tuple[str, str]]] | None = None
    ) -> tuple[int, list[tuple[str, int]]]:
        """De las facturas que un certificado trae como NO RADICADAS: cuántas quedaron
        radicadas en otro lote, y en cuáles (lote, cuántas), del lote con más al de menos.
        Va por el número de la factura: no es una coincidencia de totales."""
        donde = self.donde_se_radico() if donde is None else donde
        radicadas = 0
        lotes: dict[str, int] = defaultdict(int)
        for fila in cert.no_radicadas:
            otros = {lote for lote, _ in donde.get(factura_dgh(fila.factura), [])} - {cert.lote}
            radicadas += bool(otros)
            for lote in otros:
                lotes[lote] += 1
        return radicadas, sorted(lotes.items(), key=lambda p: (-p[1], _orden_de_lote(p[0])))

    def diferencia_con_lo_facturado(self, cert: Certificado) -> Decimal | None:
        """Lo que suma el certificado (radicadas y no radicadas) menos el «Total
        Facturado» que Mis Radicaciones dice de ese lote. Cero si cuadran. None si no se
        puede comparar: el robot no listó el lote, el certificado es de notas, vino vacío
        o no se leyó, o a alguna factura le falta el valor."""
        total = (self.listado.get(cert.lote) or {}).get("total")
        if total is None or total <= 0 or cert.error or cert.de_notas:
            return None
        valores = [f.valor for f in cert.radicadas if not es_nota(cert, f)]
        valores += [f.valor for f in cert.no_radicadas]
        if not valores or any(v is None for v in valores):
            return None
        return sum(valores, Decimal(0)) - Decimal(total)

    def examen_del_cruce(self, donde: dict[str, list[tuple[str, str]]] | None = None) -> "Examen":
        """El cruce por cantidad y total, puesto a prueba donde sí hay respuesta: los
        lotes que traen todas sus facturas como NO RADICADAS. De esos se sabe, por el
        número de cada factura, en qué lote quedaron; se mira si el cruce, con solo las
        dos cifras de Mis Radicaciones, llega a ese mismo lote."""
        examen = Examen()
        indice = self.lotes_por_cargue()
        donde = self.donde_se_radico() if donde is None else donde
        vistos: set[str] = set()
        for cert in self.sin_radicadas():
            if not cert.solo_no_radicadas or cert.lote in vistos:
                continue
            vistos.add(cert.lote)
            portal = self.listado.get(cert.lote) or {}
            clave = clave_de_cargue(portal.get("cantidad"), portal.get("total"))
            if clave is None:
                continue
            examen.lotes += 1
            _, lotes = self.donde_quedaron(cert, donde)
            # La respuesta: el lote donde quedaron TODAS sus facturas, si lo hay.
            verdad = lotes[0][0] if lotes and lotes[0][1] == len(cert.no_radicadas) else None
            hallados = [c.lote for c in indice.get(clave, [])]
            if verdad is None:
                if hallados:
                    examen.falla += 1
                else:
                    examen.sin_lote += 1
            elif not hallados:
                examen.no_halla += 1
            elif verdad not in hallados:
                examen.falla += 1
            elif len(hallados) == 1:
                examen.acierta += 1
            else:
                examen.entre_varios += 1
        return examen

    def sin_radicar_por_cargue(self) -> dict[ClaveDeCargue, list[str]]:
        """(cantidad de facturas, total) → los lotes que traen todas sus facturas como NO
        RADICADAS con esas dos cifras. De esos el certificado sí dice cuáles eran."""
        indice: dict[ClaveDeCargue, list[str]] = defaultdict(list)
        for cert in self.sin_radicadas():
            if not cert.solo_no_radicadas:
                continue
            portal = self.listado.get(cert.lote) or {}
            claves = {clave_de_cargue(portal.get("cantidad"), portal.get("total"))}
            if all(f.valor is not None for f in cert.no_radicadas):
                suma = sum((f.valor or Decimal(0) for f in cert.no_radicadas), Decimal(0))
                claves.add(clave_de_cargue(len(cert.no_radicadas), suma))
            for clave in claves:
                if clave is not None and cert.lote not in indice[clave]:
                    indice[clave].append(cert.lote)
        return indice

    def _los_que_radicaron(self) -> list[tuple[Certificado, list[FilaRadicada]]]:
        """Los lotes que sí radicaron facturas, cada uno con las que radicó. Sin las notas
        de ajuste, sin los que no se leyeron, y una sola vez el lote que está en dos PDF."""
        lotes: list[tuple[Certificado, list[FilaRadicada]]] = []
        vistos: set[str] = set()
        for cert in self.certificados:
            radicadas = [f for f in cert.radicadas if not es_nota(cert, f)]
            if cert.error or not cert.lote or not radicadas or cert.lote in vistos:
                continue
            vistos.add(cert.lote)
            lotes.append((cert, radicadas))
        return lotes

    def lotes_por_cargue(self) -> dict[ClaveDeCargue, list[Certificado]]:
        """(cantidad de facturas, total) → los lotes que sí quedaron radicados con esas
        dos cifras. Un lote entra con todas las formas de contarlo: lo que Mis
        Radicaciones dice de él, lo que radicó, y lo que radicó más lo que no radicó."""
        indice: dict[ClaveDeCargue, list[Certificado]] = defaultdict(list)
        for cert, radicadas in self._los_que_radicaron():
            portal = self.listado.get(cert.lote) or {}
            suma = sum((f.valor or Decimal(0) for f in radicadas), Decimal(0))
            claves = {
                clave_de_cargue(portal.get("cantidad"), portal.get("total")),
                clave_de_cargue(len(radicadas), suma),
            }
            if cert.no_radicadas and all(f.valor is not None for f in cert.no_radicadas):
                todas = suma + sum((f.valor or Decimal(0) for f in cert.no_radicadas), Decimal(0))
                claves.add(clave_de_cargue(len(radicadas) + len(cert.no_radicadas), todas))
            for clave in claves:
                if clave is not None:
                    indice[clave].append(cert)
        return indice

    def cruce_de_vacios(self) -> list["CruceDelVacio"]:
        """De cada lote con el certificado vacío: los lotes que sí quedaron radicados con
        la misma cantidad de facturas y el mismo total que Mis Radicaciones dice de él,
        del más cercano en fecha al más lejano."""
        vacios: list[Certificado] = []
        vistos: set[str] = set()
        for cert in self.sin_radicadas():
            if cert.vacio and cert.lote not in vistos:
                vistos.add(cert.lote)
                vacios.append(cert)
        if not vacios:
            return []
        indice = self.lotes_por_cargue()
        sin_radicar = self.sin_radicar_por_cargue()
        por_cantidad: dict[int, list[LoteQueCoincide]] | None = None
        claves: dict[str, ClaveDeCargue | None] = {}
        iguales: dict[ClaveDeCargue, list[str]] = defaultdict(list)
        for cert in vacios:
            portal = self.listado.get(cert.lote) or {}
            clave = clave_de_cargue(portal.get("cantidad"), portal.get("total"))
            claves[cert.lote] = clave
            if clave is not None:
                iguales[clave].append(cert.lote)
        cruces = []
        for cert in vacios:
            portal = self.listado.get(cert.lote) or {}
            clave = claves[cert.lote]
            fecha = portal.get("fecha")
            coinciden = []
            for otro in indice.get(clave, []) if clave is not None else []:
                cuando = otro.fecha or (self.listado.get(otro.lote) or {}).get("fecha")
                dias = segundos = None
                if fecha and cuando:
                    dias = (cuando.date() - fecha.date()).days
                    segundos = abs((cuando - fecha).total_seconds())
                coinciden.append(LoteQueCoincide(otro, cuando, dias, segundos))
            coinciden.sort(
                key=lambda l: (l.segundos is None, l.segundos or 0.0, _orden_de_lote(l.cert.lote))
            )
            pistas: list[LoteQueCoincide] = []
            if clave is not None and not coinciden and fecha:
                if por_cantidad is None:
                    por_cantidad = self._radicados_por_cantidad()
                for otro in por_cantidad.get(clave[0], []):
                    segundos = abs((otro.fecha - fecha).total_seconds())  # type: ignore[operator]
                    if segundos > SEGUNDOS_DE_LA_PISTA:
                        continue
                    if abs(otro.suma - clave[1]) > clave[1] * MARGEN_DE_LA_PISTA:
                        continue
                    dias = (otro.fecha.date() - fecha.date()).days  # type: ignore[union-attr]
                    pistas.append(LoteQueCoincide(otro.cert, otro.fecha, dias, segundos))
                pistas.sort(key=lambda l: (abs(l.suma - clave[1]), _orden_de_lote(l.cert.lote)))
                del pistas[MAX_PISTAS:]
            cruces.append(
                CruceDelVacio(
                    cert=cert,
                    fecha=fecha,
                    cantidad=portal.get("cantidad"),
                    total=portal.get("total"),
                    coinciden=coinciden,
                    vacios_iguales=[l for l in iguales.get(clave, []) if l != cert.lote]
                    if clave is not None
                    else [],
                    sin_radicar_iguales=list(sin_radicar.get(clave, []))
                    if clave is not None
                    else [],
                    pistas=pistas,
                )
            )
        return cruces

    def _radicados_por_cantidad(self) -> dict[int, list["LoteQueCoincide"]]:
        """Cantidad de facturas radicadas → los lotes que radicaron esa cantidad y tienen
        fecha (la del certificado o, si falta, la de Mis Radicaciones). Para la pista."""
        por_cantidad: dict[int, list[LoteQueCoincide]] = defaultdict(list)
        for cert, radicadas in self._los_que_radicaron():
            cuando = cert.fecha or (self.listado.get(cert.lote) or {}).get("fecha")
            if cuando:
                por_cantidad[len(radicadas)].append(LoteQueCoincide(cert, cuando, None, None))
        return por_cantidad

    def repetidas(self) -> dict[str, list[str]]:
        """Factura → lotes, para las que salen radicadas en más de un lote. Las notas de
        ajuste no cuentan: la nota de una factura va en otro lote que la factura."""
        lotes: dict[str, list[str]] = defaultdict(list)
        for c, f in self._pares(notas=False):
            if c.lote not in lotes[factura_dgh(f.factura)]:
                lotes[factura_dgh(f.factura)].append(c.lote)
        return {k: v for k, v in lotes.items() if len(v) > 1}

    def lotes_repetidos(self) -> dict[str, list[str]]:
        """Lote → archivos, cuando el mismo lote está en más de un PDF."""
        archivos: dict[str, list[str]] = defaultdict(list)
        for c in self.certificados:
            if c.lote:
                archivos[c.lote].append(c.archivo)
        return {k: v for k, v in archivos.items() if len(v) > 1}


@dataclass
class FacturaLeida:
    """Un renglón de la pestaña «Facturas» de un lote sin facturas radicadas."""

    celdas: list[str]
    factura: str  # «» si el renglón no trae una factura
    radicada_en: list[tuple[str, str]]  # (lote, radicado) de los certificados leídos
    por_numero: bool  # se buscó solo por el número: el portal la muestra sin prefijo


@dataclass
class LoteLeido:
    """Un lote sin facturas radicadas y lo que el robot leyó en su «Resumen»."""

    cert: Certificado
    resumen: dict
    tabla: TablaDelResumen | None
    filas: list[FacturaLeida]

    @property
    def facturas(self) -> list[FacturaLeida]:
        return [f for f in self.filas if f.factura]

    @property
    def leido_el(self) -> datetime | None:
        with contextlib.suppress(ValueError, TypeError):
            return datetime.fromisoformat(str(self.resumen.get("cuando") or ""))
        return None


# ─── El mismo cargue en otro lote ───────────────────────────────────────────
#
# De un lote vacío el portal solo muestra lo de Mis Radicaciones: la fecha, la cantidad
# de facturas y el «Total Facturado». Con la cantidad y el total se busca el lote que sí
# quedó radicado con esas mismas dos cifras (el 23866 y el 23852, en el encabezado).

ClaveDeCargue = tuple[int, Decimal]

# La pista de un lote vacío sin lote igual: los lotes radicados a menos de un día, con la
# misma cantidad de facturas y un total parecido. En los 11 cargues sin lote igual del
# 03-12-2026, el lote más parecido quedó radicado entre 5 y 46 minutos después, con un
# total entre $ 1.861 y 5,53 % distinto; en los 3 lotes donde se pudo comprobar con las
# facturas, la diferencia fue de 2,00 % y 7,75 %. Sin el tope del total, la pista traía
# lotes de la mitad o del doble del valor, que no dicen nada.
SEGUNDOS_DE_LA_PISTA = 24 * 3600
MARGEN_DE_LA_PISTA = Decimal("0.10")
MAX_PISTAS = 3

CRUCE_UNO = "Coincide un solo lote radicado"
CRUCE_VARIOS = "Coinciden varios lotes radicados"
CRUCE_NINGUNO = "Ningún lote radicado coincide"
CRUCE_SIN_DATOS = "No se puede cruzar: falta lo de Mis Radicaciones"


def clave_de_cargue(cantidad: object, total: object) -> ClaveDeCargue | None:
    """(cantidad de facturas, total) de un lote, para comparar dos cargues. None si falta
    alguna de las dos cifras o si no es mayor que cero: con eso no se compara nada."""
    try:
        n = int(cantidad)  # type: ignore[call-overload]
        valor = Decimal(str(total))
    except (TypeError, ValueError, ArithmeticError):
        return None
    if n <= 0 or not valor.is_finite() or valor <= 0:
        return None
    return n, valor


@dataclass
class LoteQueCoincide:
    """Un lote que sí quedó radicado, con la cantidad y el total de un lote vacío."""

    cert: Certificado
    fecha: datetime | None  # cuándo quedó radicado; si falta, la de Mis Radicaciones
    dias: int | None  # días de calendario desde la fecha del lote vacío (negativo: antes)
    segundos: float | None  # la misma distancia, sin signo, para ordenar

    @property
    def facturas(self) -> list[FilaRadicada]:
        return [f for f in self.cert.radicadas if not es_nota(self.cert, f)]

    @property
    def suma(self) -> Decimal:
        return sum((f.valor or Decimal(0) for f in self.facturas), Decimal(0))


@dataclass
class CruceDelVacio:
    """Un lote vacío y los lotes radicados que tienen su cantidad y su total."""

    cert: Certificado
    fecha: datetime | None  # lo que Mis Radicaciones dice del lote vacío
    cantidad: int | None
    total: Decimal | None
    coinciden: list[LoteQueCoincide]  # del más cercano en fecha al más lejano
    vacios_iguales: list[str]  # otros lotes vacíos con esa cantidad y ese total
    # Lotes con todas sus facturas como NO RADICADAS y esas mismas dos cifras: su
    # certificado sí lista las facturas.
    sin_radicar_iguales: list[str] = field(default_factory=list)
    # Si ningún lote coincide: los radicados a menos de 24 horas con la misma cantidad de
    # facturas y un total parecido (10 %), del más parecido al menos. Solo una pista.
    pistas: list[LoteQueCoincide] = field(default_factory=list)

    @property
    def se_pudo(self) -> bool:
        return clave_de_cargue(self.cantidad, self.total) is not None

    @property
    def unico(self) -> LoteQueCoincide | None:
        return self.coinciden[0] if len(self.coinciden) == 1 else None

    @property
    def que_salio(self) -> str:
        if not self.se_pudo:
            return CRUCE_SIN_DATOS
        if not self.coinciden:
            return CRUCE_NINGUNO
        return CRUCE_UNO if len(self.coinciden) == 1 else CRUCE_VARIOS


@dataclass
class Examen:
    """Cómo le fue al cruce en los lotes de los que sí se saben las facturas."""

    lotes: int = 0  # los que se pudieron examinar
    acierta: int = 0  # halló un solo lote, y es donde quedaron sus facturas
    entre_varios: int = 0  # el lote correcto está entre varios que coinciden
    falla: int = 0  # halló un lote que no es, o halló uno y no quedaron en ninguno
    no_halla: int = 0  # sus facturas quedaron en un lote y el cruce no halló ninguno
    sin_lote: int = 0  # no quedaron todas en un lote, y el cruce tampoco halló ninguno


@dataclass
class Cifras:
    """Los totales del consolidado, contados una sola vez."""

    certificados: int
    facturas: int
    valor: Decimal
    notas: int
    valor_notas: Decimal
    vacios: int
    solo_no_radicadas: int
    no_cuadran: int
    repetidas: int
    no_son: int
    # De los lotes sin facturas radicadas, lo que el robot leyó en su «Resumen».
    resumenes_leidos: int = 0
    facturas_de_resumenes: int = 0
    de_resumenes_radicadas: int = 0
    # El cruce de los vacíos con los lotes que sí quedaron radicados.
    cruce_uno: int = 0
    cruce_varios: int = 0
    cruce_ninguno: int = 0
    cruce_sin_datos: int = 0
    # De los que no coinciden con ninguno: cuántos cargues distintos son (por cantidad y
    # total: el mismo cargue subido tres veces cuenta una vez) y cuánto dicen.
    cargues_sin_lote: int = 0
    facturas_sin_lote: int = 0
    valor_sin_lote: Decimal = Decimal(0)
    # Lotes vacíos con las dos cifras de un lote que lista sus facturas como NO RADICADAS.
    cruce_con_no_radicadas: int = 0
    # De los que no coinciden con ninguno, los que tienen una pista.
    cruce_ninguno_con_pista: int = 0
    # Lotes con todas sus facturas como NO RADICADAS, y todas radicadas en otro lote.
    solo_no_radicadas_en_otro_lote: int = 0
    # Facturas NO RADICADAS (de cualquier certificado) que no están radicadas en ninguno.
    no_radicadas_en_ninguno: int = 0
    valor_no_radicadas_en_ninguno: Decimal = Decimal(0)
    hay_no_radicadas: bool = False
    # El cruce, puesto a prueba en los lotes de los que sí se saben las facturas.
    examen: Examen = field(default_factory=Examen)
    # Lo que suma cada certificado contra el «Total Facturado» de Mis Radicaciones.
    lotes_comparados: int = 0
    lotes_de_mas: int = 0
    valor_de_mas: Decimal = Decimal(0)
    lotes_de_menos: int = 0
    valor_de_menos: Decimal = Decimal(0)

    @property
    def sin_radicadas(self) -> int:
        return self.vacios + self.solo_no_radicadas

    @property
    def cruzados(self) -> int:
        """Los lotes vacíos que sí se pudieron cruzar."""
        return self.cruce_uno + self.cruce_varios + self.cruce_ninguno


def cifras_de(consolidado: Consolidado) -> Cifras:
    certs = consolidado.certificados
    facturas = consolidado._pares(notas=False)
    notas = consolidado._pares(notas=True)
    leidos = consolidado.de_los_sin_radicar()
    cruces = consolidado.cruce_de_vacios()
    sin_lote = {
        clave_de_cargue(c.cantidad, c.total) for c in cruces if c.que_salio == CRUCE_NINGUNO
    }
    donde = consolidado.donde_se_radico()
    en_otro_lote = 0
    # Factura → su valor, para las NO RADICADAS que no están radicadas en ningún lote. Si
    # sale en varios certificados, vale la del lote de número más alto.
    en_ninguno: dict[str, Decimal] = {}
    for cert in sorted(certs, key=lambda c: _orden_de_lote(c.lote)):
        if not cert.no_radicadas:
            continue
        if cert.solo_no_radicadas:
            en_otro_lote += consolidado.donde_quedaron(cert, donde)[0] == len(cert.no_radicadas)
        for fila in cert.no_radicadas:
            if not donde.get(factura_dgh(fila.factura)):
                en_ninguno[factura_dgh(fila.factura)] = fila.valor or Decimal(0)
    diferencias = [d for d in map(consolidado.diferencia_con_lo_facturado, certs) if d is not None]
    return Cifras(
        examen=consolidado.examen_del_cruce(donde),
        lotes_comparados=len(diferencias),
        lotes_de_mas=sum(1 for d in diferencias if d > 0),
        valor_de_mas=sum((d for d in diferencias if d > 0), Decimal(0)),
        lotes_de_menos=sum(1 for d in diferencias if d < 0),
        valor_de_menos=-sum((d for d in diferencias if d < 0), Decimal(0)),
        cruce_con_no_radicadas=sum(1 for c in cruces if c.sin_radicar_iguales),
        cruce_ninguno_con_pista=sum(1 for c in cruces if c.pistas),
        solo_no_radicadas_en_otro_lote=en_otro_lote,
        no_radicadas_en_ninguno=len(en_ninguno),
        valor_no_radicadas_en_ninguno=sum(en_ninguno.values(), Decimal(0)),
        hay_no_radicadas=any(c.no_radicadas for c in certs),
        resumenes_leidos=len(leidos),
        facturas_de_resumenes=sum(len(l.facturas) for l in leidos),
        de_resumenes_radicadas=sum(1 for l in leidos for f in l.facturas if f.radicada_en),
        cruce_uno=sum(1 for c in cruces if c.que_salio == CRUCE_UNO),
        cruce_varios=sum(1 for c in cruces if c.que_salio == CRUCE_VARIOS),
        cruce_ninguno=sum(1 for c in cruces if c.que_salio == CRUCE_NINGUNO),
        cruce_sin_datos=sum(1 for c in cruces if c.que_salio == CRUCE_SIN_DATOS),
        cargues_sin_lote=len(sin_lote),
        facturas_sin_lote=sum(clave[0] for clave in sin_lote if clave),
        valor_sin_lote=sum((clave[1] for clave in sin_lote if clave), Decimal(0)),
        certificados=len(certs),
        facturas=len(facturas),
        valor=sum((f.valor or Decimal(0) for _, f in facturas), Decimal(0)),
        notas=len(notas),
        valor_notas=sum((f.valor or Decimal(0) for _, f in notas), Decimal(0)),
        vacios=sum(1 for c in certs if c.vacio),
        solo_no_radicadas=sum(1 for c in certs if c.solo_no_radicadas),
        no_cuadran=sum(1 for c in certs if not c.cuadra),
        repetidas=len(consolidado.repetidas()),
        no_son=len(consolidado.no_son),
    )


# Con tantos PDF por leer o más, la lectura se reparte entre varios procesos. Leer un
# certificado tarda de 0,05 a 0,3 segundos; los 5.686 del 03-12-2026, de uno en uno,
# serían unos veinte minutos cada vez que cambia el lector.
MIN_PARA_REPARTIR = 200
MAX_PROCESOS = 6


def _procesos() -> int:
    """Cuántos procesos leen a la vez: uno menos que los núcleos, para que el PC siga
    respondiendo (ahí corren también el motor y los robots)."""
    return max(1, min(MAX_PROCESOS, (os.cpu_count() or 2) - 1))


def _leer_uno(tarea: tuple[str, str]) -> Certificado:
    ruta, base = tarea
    return leer_con_memoria(Path(ruta), Path(base))


class _Avisador:
    """Dice cada tantos segundos por dónde va: una pantalla muda parece colgada."""

    def __init__(self, que: str, total: int, cada_s: float) -> None:
        self.que, self.total, self.cada_s = que, total, cada_s
        self.ultimo = time.monotonic()

    def __call__(self, van: int) -> None:
        if time.monotonic() - self.ultimo >= self.cada_s:
            print(f"   … {self.que}: {_miles(van)} de {_miles(self.total)}", flush=True)
            self.ultimo = time.monotonic()


def _leer_repartido(
    pendientes: list[Path], base: Path, procesos: int, avisar: _Avisador
) -> dict[Path, Certificado]:
    """Lee los PDF entre varios procesos. Cada proceso guarda su lectura, así que si esto
    se corta, lo ya leído no se pierde. Devuelve lo que alcanzó a leer."""
    import multiprocessing  # noqa: PLC0415
    from concurrent.futures import ProcessPoolExecutor  # noqa: PLC0415

    leidos: dict[Path, Certificado] = {}
    try:
        # «spawn» es como arranca Windows los procesos: aquí se usa siempre, para que en
        # las pruebas pase lo mismo que en el PC de cartera.
        contexto = multiprocessing.get_context("spawn")
        with ProcessPoolExecutor(max_workers=procesos, mp_context=contexto) as grupo:
            tareas = [(str(ruta), str(base)) for ruta in pendientes]
            for ruta, cert in zip(pendientes, grupo.map(_leer_uno, tareas, chunksize=8)):
                leidos[ruta] = cert
                avisar(len(leidos))
    except Exception as e:  # noqa: BLE001 — sin procesos (un antivirus, un PC viejo) se lee de a uno
        print(
            f"   (no pude repartir la lectura entre procesos: {str(e)[:150] or type(e).__name__}. "
            "Sigo leyendo de a uno.)",
            flush=True,
        )
    return leidos


def consolidar(base: Path, avisar_cada_s: float = 10.0) -> Consolidado:
    rutas = buscar_certificados(base)
    leidos: dict[Path, Certificado] = {}
    avisar = _Avisador("mirando lo ya leído", len(rutas), avisar_cada_s)
    for i, ruta in enumerate(rutas, 1):
        guardada = lectura_guardada(ruta, base)
        if guardada is not None:
            leidos[ruta] = guardada
        avisar(i)
    pendientes = [ruta for ruta in rutas if ruta not in leidos]
    if pendientes:
        procesos = _procesos()
        repartir = len(pendientes) >= MIN_PARA_REPARTIR and procesos > 1
        print(
            f"   Certificados por leer: {_miles(len(pendientes))} de {_miles(len(rutas))}"
            + (f", entre {procesos} procesos a la vez." if repartir else "."),
            flush=True,
        )
        avisar = _Avisador("leyendo certificados", len(pendientes), avisar_cada_s)
        if repartir:
            leidos.update(_leer_repartido(pendientes, base, procesos, avisar))
        for ruta in pendientes:
            if ruta not in leidos:
                leidos[ruta] = leer_con_memoria(ruta, base)
                avisar(len(leidos) - (len(rutas) - len(pendientes)))
    certificados: list[Certificado] = []
    no_son: list[Certificado] = []
    for ruta in rutas:
        cert = leidos[ruta]
        (no_son if cert.error.startswith("no es un certificado") else certificados).append(cert)
    return Consolidado(
        base=base,
        certificados=certificados,
        no_son=no_son,
        listado=listado_del_portal(base),
        resumenes=resumenes_del_portal(base),
    )


FORMATO_PESOS = '"$" #,##0.00'
FORMATO_FECHA = "dd/mm/yyyy hh:mm"

QUE_TRAE_VACIO = "Vacío: sin fecha de radicación, sin Total Radicado y sin facturas"
QUE_TRAE_NO_RADICADAS = "Todas sus facturas salen como NO RADICADAS"


def _miles(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def _tantos(n: int, uno: str, varios: str) -> str:
    """«1 factura», «2.342 facturas»."""
    return f"{_miles(n)} {uno if n == 1 else varios}"


def _hoja(libro, titulo: str, encabezados: list[str], anchos: list[int]):
    from openpyxl.styles import Alignment, Font, PatternFill  # noqa: PLC0415

    hoja = libro.create_sheet(titulo)
    hoja.append(encabezados)
    for celda in hoja[1]:
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor="1F4E78")
        celda.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for i, ancho in enumerate(anchos, 1):
        hoja.column_dimensions[hoja.cell(row=1, column=i).column_letter].width = ancho
    hoja.freeze_panes = "A2"
    return hoja


def _numero_de_lote(lote: str) -> int | str:
    return int(lote) if lote.isdigit() else lote


def _enlazar(celda, archivo: str, por_formula: bool = False) -> None:
    """El enlace al PDF, relativo a la carpeta del Excel. Con `por_formula` va como
    =HYPERLINK(...): Excel no cuenta esos entre los 65.530 enlaces que admite una hoja."""
    if por_formula:
        ruta = archivo.replace('"', '""')
        celda.value = f'=HYPERLINK("{ruta}","{ruta}")'
    else:
        celda.value = archivo
        celda.hyperlink = archivo.replace("\\", "/")
    celda.style = "Hyperlink"


def _llenar(
    hoja,
    filas: Iterable[tuple[list, str]],
    formatos: dict[int, str],
    col_enlace: int,
    por_formula: bool = False,
    relleno: Any = None,
    con_relleno: Iterable[bool] | None = None,
) -> int:
    """Escribe las filas (los valores y el archivo del certificado) debajo del encabezado.
    Lleva la cuenta del renglón: `hoja.max_row` recorre todas las celdas cada vez que se
    le pregunta, y preguntarle en cada fila volvía el Excel de 57.000 facturas un trabajo
    de seis minutos (03-12-2026). Devuelve cuántas filas escribió."""
    marcas = iter(con_relleno) if con_relleno is not None else None
    n = 1
    for valores, archivo in filas:
        n += 1
        hoja.append(valores)
        for col, formato in formatos.items():
            hoja.cell(row=n, column=col).number_format = formato
        if archivo:
            _enlazar(hoja.cell(row=n, column=col_enlace), archivo, por_formula)
        if marcas is not None and next(marcas, False):
            for col in range(1, col_enlace):
                hoja.cell(row=n, column=col).fill = relleno
    return n - 1


def _numero(valor: Decimal | None) -> float | None:
    return float(valor) if valor is not None else None


def escribir_excel(consolidado: Consolidado, destino: Path) -> Path:
    try:
        import openpyxl  # noqa: PLC0415
    except ImportError:
        sys.stderr.write(
            "ERROR: falta openpyxl. Instálelo con: py -m pip install --user openpyxl\n"
        )
        raise SystemExit(2) from None
    from openpyxl.styles import PatternFill  # noqa: PLC0415

    libro = openpyxl.Workbook()
    libro.remove(libro.active)
    amarillo = PatternFill("solid", fgColor="FFF2CC")
    facturas = consolidado.filas()
    print(f"   … escribiendo el Excel: {_miles(len(facturas))} facturas", flush=True)

    hoja = _hoja(
        libro,
        "FACTURAS RADICADAS",
        [
            "LOTE",
            "N. RADICADO",
            "N. FACTURA",
            "VALOR RADICADO",
            "FECHA RADICACIÓN",
            "FACTURA COMO EN DINÁMICA",
            "CERTIFICADO (DE DONDE SALE LA FILA)",
        ],
        [10, 16, 14, 18, 18, 20, 70],
    )
    _llenar(
        hoja,
        (
            (
                [
                    _numero_de_lote(cert.lote),
                    fila.radicado,
                    fila.factura,
                    _numero(fila.valor),
                    cert.fecha,
                    factura_dgh(fila.factura),
                    None,
                ],
                cert.archivo,
            )
            for cert, fila in facturas
        ),
        {4: FORMATO_PESOS, 5: FORMATO_FECHA},
        col_enlace=7,
        por_formula=len(facturas) > MAX_ENLACES_POR_HOJA,
    )
    hoja.auto_filter.ref = hoja.dimensions

    hoja = _hoja(
        libro,
        "RESUMEN POR LOTE",
        [
            "LOTE",
            "QUÉ ES",
            "FECHA RADICACIÓN",
            "FECHA COMO LA TRAE EL CERTIFICADO",
            "FACTURAS SEGÚN EL CERTIFICADO",
            "RADICADAS LEÍDAS",
            "NO RADICADAS",
            "TOTAL RADICADO (CERTIFICADO)",
            "SUMA DE LAS FILAS",
            "¿CUADRA?",
            "LO QUE NO CUADRA",
            "CÓDIGO DE HABILITACIÓN",
            "USUARIO QUE RADICÓ",
            "FACTURAS EN MIS RADICACIONES",
            "TOTAL FACTURADO EN MIS RADICACIONES",
            "LO DEL CERTIFICADO MENOS EL TOTAL FACTURADO",
            "CERTIFICADO",
        ],
        [10, 18, 18, 24, 14, 12, 12, 20, 20, 10, 60, 16, 18, 14, 22, 22, 70],
    )
    ordenados = sorted(
        consolidado.certificados,
        key=lambda c: (c.fecha or datetime.max, _orden_de_lote(c.lote)),
    )
    problemas = [cert.problemas() for cert in ordenados]
    _llenar(
        hoja,
        (
            (
                [
                    _numero_de_lote(cert.lote),
                    cert.que_es,
                    cert.fecha,
                    cert.fecha_texto,
                    cert.cantidad,
                    len(cert.radicadas),
                    len(cert.no_radicadas),
                    _numero(cert.total),
                    float(cert.suma),
                    "SÍ" if not malos else "NO",
                    "; ".join(malos),
                    cert.codigo_habilitacion,
                    cert.usuario,
                    consolidado.listado.get(cert.lote, {}).get("cantidad"),
                    _numero(consolidado.listado.get(cert.lote, {}).get("total")),
                    _numero(consolidado.diferencia_con_lo_facturado(cert)),
                    None,
                ],
                cert.archivo,
            )
            for cert, malos in zip(ordenados, problemas)
        ),
        {
            3: FORMATO_FECHA,
            8: FORMATO_PESOS,
            9: FORMATO_PESOS,
            15: FORMATO_PESOS,
            16: FORMATO_PESOS,
        },
        col_enlace=17,
        por_formula=len(ordenados) > MAX_ENLACES_POR_HOJA,
        relleno=amarillo,
        con_relleno=(bool(malos) for malos in problemas),
    )
    hoja.auto_filter.ref = hoja.dimensions

    notas = consolidado.notas()
    hoja = _hoja(
        libro,
        "NOTAS DE AJUSTE",
        [
            "LOTE",
            "N. RADICADO",
            "N. FACTURA",
            "VALOR RADICADO",
            "N. NOTA",
            "FECHA RADICACIÓN",
            "FACTURA COMO EN DINÁMICA",
            "CERTIFICADO (DE DONDE SALE LA FILA)",
        ],
        [10, 16, 14, 18, 26, 18, 20, 70],
    )
    _llenar(
        hoja,
        (
            (
                [
                    _numero_de_lote(cert.lote),
                    fila.radicado,
                    fila.factura,
                    _numero(fila.valor),
                    fila.nota,
                    cert.fecha,
                    factura_dgh(fila.factura),
                    None,
                ],
                cert.archivo,
            )
            for cert, fila in notas
        ),
        {4: FORMATO_PESOS, 6: FORMATO_FECHA},
        col_enlace=8,
        por_formula=len(notas) > MAX_ENLACES_POR_HOJA,
    )
    if not notas:
        hoja.append(["", "", "", None, "Ningún certificado es de notas de ajuste."])
    hoja.auto_filter.ref = hoja.dimensions

    sin_radicadas = consolidado.sin_radicadas()
    hoja = _hoja(
        libro,
        "SIN FACTURAS RADICADAS",
        [
            "LOTE",
            "QUÉ TRAE EL CERTIFICADO",
            "FACTURAS SEGÚN EL CERTIFICADO",
            "NO RADICADAS",
            "VALOR DE LAS NO RADICADAS",
            "FECHA EN MIS RADICACIONES",
            "FACTURAS EN MIS RADICACIONES",
            "TOTAL FACTURADO EN MIS RADICACIONES",
            "USUARIO QUE RADICÓ",
            "EN EL RESUMEN DEL PORTAL: VALOR TOTAL RADICADO",
            "FACTURAS EN LA PESTAÑA «FACTURAS»",
            "DE ESAS, RADICADAS EN OTRO LOTE",
            "RESUMEN LEÍDO EL",
            "NO RADICADAS QUE QUEDARON RADICADAS EN OTRO LOTE",
            "EN QUÉ LOTE QUEDARON",
            "CERTIFICADO",
        ],
        [10, 62, 14, 12, 20, 20, 14, 22, 18, 22, 16, 16, 18, 16, 44, 70],
    )
    leidos = {l.cert.lote: l for l in consolidado.de_los_sin_radicar()}
    donde = consolidado.donde_se_radico() if any(c.no_radicadas for c in sin_radicadas) else {}

    def _fila_sin_radicadas(cert: Certificado) -> tuple[list, str]:
        portal = consolidado.listado.get(cert.lote, {})
        valor = sum((f.valor or Decimal(0) for f in cert.no_radicadas), Decimal(0))
        leido = leidos.get(cert.lote)
        del_resumen: list = [None, None, None, None]
        if leido is not None:
            del_resumen = [
                _numero(a_pesos(campo_del_resumen(leido.resumen, RE_VALOR_TOTAL_RADICADO))),
                len(leido.facturas) if leido.tabla is not None else None,
                sum(1 for f in leido.facturas if f.radicada_en)
                if leido.tabla is not None
                else None,
                leido.leido_el,
            ]
        en_otro: list = [None, None]
        if cert.no_radicadas:
            cuantas, lotes = consolidado.donde_quedaron(cert, donde)
            en_otro = [cuantas, _en_que_lotes(lotes)]
        return (
            [
                _numero_de_lote(cert.lote),
                QUE_TRAE_VACIO if cert.vacio else QUE_TRAE_NO_RADICADAS,
                cert.cantidad,
                len(cert.no_radicadas),
                float(valor) if cert.no_radicadas else None,
                portal.get("fecha") or portal.get("fecha_texto") or None,
                portal.get("cantidad"),
                _numero(portal.get("total")),
                cert.usuario,
                *del_resumen,
                *en_otro,
                None,
            ],
            cert.archivo,
        )

    _llenar(
        hoja,
        (_fila_sin_radicadas(cert) for cert in sin_radicadas),
        {
            5: FORMATO_PESOS,
            6: FORMATO_FECHA,
            8: FORMATO_PESOS,
            10: FORMATO_PESOS,
            13: FORMATO_FECHA,
        },
        col_enlace=16,
        por_formula=len(sin_radicadas) > MAX_ENLACES_POR_HOJA,
    )
    if not sin_radicadas:
        hoja.append(["", "Todos los certificados traen facturas radicadas."])
    hoja.auto_filter.ref = hoja.dimensions

    _hojas_del_cruce(libro, consolidado, amarillo)
    _hojas_del_resumen(libro, consolidado, sin_radicadas)

    no_radicadas = [(c, f) for c in consolidado.certificados for f in c.no_radicadas]
    donde = (donde or consolidado.donde_se_radico()) if no_radicadas else {}
    hoja = _hoja(
        libro,
        "NO RADICADAS",
        [
            "LOTE",
            "N. FACTURA",
            "VALOR",
            "¿QUEDÓ RADICADA EN OTRO LOTE?",
            "LO QUE DICE EL CERTIFICADO",
            "CERTIFICADO",
        ],
        [10, 14, 18, 44, 80, 70],
    )

    def _en_otro_lote(factura: str) -> str:
        lotes = donde.get(factura_dgh(factura), [])
        if not lotes:
            return "No, en ningún certificado leído"
        return "Sí: " + "; ".join(f"lote {lote} (radicado {rad})" for lote, rad in lotes[:5])

    _llenar(
        hoja,
        (
            (
                [
                    _numero_de_lote(cert.lote),
                    fila.factura,
                    _numero(fila.valor),
                    _en_otro_lote(fila.factura),
                    fila.texto,
                    None,
                ],
                cert.archivo,
            )
            for cert, fila in no_radicadas
        ),
        {3: FORMATO_PESOS},
        col_enlace=6,
        por_formula=len(no_radicadas) > MAX_ENLACES_POR_HOJA,
    )
    if not no_radicadas:
        hoja.append(["", "", None, "", "Ningún certificado trae facturas no radicadas.", ""])
    hoja.auto_filter.ref = hoja.dimensions

    revisar = _filas_revisar(consolidado)
    hoja = _hoja(libro, "REVISAR", ["QUÉ", "LOTE", "DETALLE", "CERTIFICADO"], [28, 10, 90, 70])
    _llenar(
        hoja,
        (
            ([que, _numero_de_lote(lote) if lote else "", detalle, None], archivo)
            for que, lote, detalle, archivo in revisar
        ),
        {},
        col_enlace=4,
        por_formula=len(revisar) > MAX_ENLACES_POR_HOJA,
    )
    if not revisar:
        hoja.append(["Nada para revisar", "", "Todos los certificados cuadran.", None])

    _hoja_leeme(libro, consolidado, len(revisar))
    libro.move_sheet("LEEME", offset=-(len(libro.sheetnames) - 1))
    libro.active = 1  # abre en FACTURAS RADICADAS
    print("   … guardando el Excel", flush=True)
    return _guardar_libro(libro, destino)


def _para_celda(texto: object) -> str:
    """Un texto del portal, listo para una celda: sin los caracteres que Excel no admite
    y sin que un «=» al comienzo lo vuelva una fórmula."""
    from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE  # noqa: PLC0415

    limpio = ILLEGAL_CHARACTERS_RE.sub("", str(texto if texto is not None else ""))
    return " " + limpio if limpio.startswith("=") else limpio


def _que_trae(cert: Certificado) -> str:
    return "Vacío" if cert.vacio else "Todas no radicadas"


def _en_otro_lote_del_resumen(fila: FacturaLeida) -> str:
    if not fila.factura:
        return "Este renglón no trae el número de una factura"
    if not fila.radicada_en:
        return "No, en ningún certificado leído"
    como = "Sí, por el número (el portal la muestra sin prefijo): " if fila.por_numero else "Sí: "
    return como + "; ".join(f"lote {lote} (radicado {rad})" for lote, rad in fila.radicada_en[:5])


def _en_que_lotes(lotes: list[tuple[str, int]]) -> str:
    """«lote 23852 (24)»: en qué lotes quedaron radicadas las NO RADICADAS de un
    certificado, y cuántas en cada uno."""
    if not lotes:
        return "En ninguno"
    partes = [f"lote {lote} ({_miles(n)})" for lote, n in lotes[:MAX_LOTES_EN_UNA_CELDA]]
    if len(lotes) > MAX_LOTES_EN_UNA_CELDA:
        partes.append(f"y {_miles(len(lotes) - MAX_LOTES_EN_UNA_CELDA)} más")
    return "; ".join(partes)


def _a_cuantos_dias(dias: int | None) -> str:
    """«el mismo día», «3 días después», «1 día antes»: cuándo quedó radicado el lote que
    coincide, contado desde la fecha del lote vacío."""
    if dias is None:
        return ""
    if dias == 0:
        return "el mismo día"
    n = abs(dias)
    return f"{_miles(n)} día{'s' if n != 1 else ''} {'después' if dias > 0 else 'antes'}"


MAX_LOTES_EN_UNA_CELDA = 10


def _los_otros(lotes: list[LoteQueCoincide]) -> str:
    """Los demás lotes que coinciden, en una celda: «lote 31 (radicado el 08/10/2025, 2
    días después); lote 77 (…)»."""
    partes = []
    for lote in lotes[:MAX_LOTES_EN_UNA_CELDA]:
        cuando = [f"radicado el {lote.fecha:%d/%m/%Y}"] if lote.fecha else []
        cuando += [_a_cuantos_dias(lote.dias)] if lote.dias is not None else []
        partes.append(f"lote {lote.cert.lote}" + (f" ({', '.join(cuando)})" if cuando else ""))
    if len(lotes) > MAX_LOTES_EN_UNA_CELDA:
        partes.append(f"y {_miles(len(lotes) - MAX_LOTES_EN_UNA_CELDA)} más")
    return "; ".join(partes)


def _cuanto_mas(suma: Decimal, total: Decimal) -> str:
    """«2,00 % más», «5,53 % menos»; si la diferencia no llega a un centésimo de punto,
    en pesos: «$ 1.861,00 menos»."""
    diferencia = suma - total
    que = "más" if diferencia > 0 else "menos"
    por_ciento = abs(diferencia) * 100 / total
    if por_ciento < Decimal("0.005"):
        return f"{_pesos(abs(diferencia))} {que}"
    return f"{por_ciento:.2f}".replace(".", ",") + f" % {que}"


def _las_pistas(cruce: CruceDelVacio) -> str:
    """«lote 121254 (radicado el 04/12/2025 17:03, $ 693.402.147,00: 2,00 % más)»."""
    if not cruce.pistas or cruce.total is None:
        return ""
    return "; ".join(
        f"lote {p.cert.lote} (radicado el {p.fecha:%d/%m/%Y %H:%M}, {_pesos(p.suma)}: "
        f"{_cuanto_mas(p.suma, cruce.total)})"
        for p in cruce.pistas
    )


def _hojas_del_cruce(libro, consolidado: Consolidado, amarillo: Any) -> None:
    """CRUCE DE LOTES VACÍOS: cada lote vacío con los lotes que sí quedaron radicados y
    tienen su cantidad de facturas y su total. Y FACTURAS DEL CRUCE, con las facturas del
    lote que coincide cuando coincide uno solo."""
    cruces = consolidado.cruce_de_vacios()
    hoja = _hoja(
        libro,
        "CRUCE DE LOTES VACÍOS",
        [
            "LOTE VACÍO",
            "FECHA EN MIS RADICACIONES",
            "FACTURAS EN MIS RADICACIONES",
            "TOTAL FACTURADO EN MIS RADICACIONES",
            "QUÉ SALIÓ DEL CRUCE",
            "LOTES RADICADOS CON ESA CANTIDAD Y ESE TOTAL",
            "LOTE QUE COINCIDE (EL MÁS CERCANO EN FECHA)",
            "RADICADO EL",
            "DÍAS ENTRE LOS DOS",
            "FACTURAS RADICADAS EN ESE LOTE",
            "TOTAL RADICADO DE ESE LOTE",
            "NO RADICADAS EN ESE LOTE",
            "ESE LOTE EN MIS RADICACIONES: FACTURAS",
            "ESE LOTE EN MIS RADICACIONES: TOTAL FACTURADO",
            "LOS OTROS LOTES QUE COINCIDEN",
            "OTROS LOTES VACÍOS CON ESA CANTIDAD Y ESE TOTAL",
            "LOTES CON TODAS NO RADICADAS, CON ESA CANTIDAD Y ESE TOTAL",
            "PISTA: RADICADOS A MENOS DE 24 HORAS, CON LA MISMA CANTIDAD Y UN TOTAL PARECIDO",
            "CERTIFICADO DEL LOTE QUE COINCIDE",
        ],
        [10, 20, 14, 22, 44, 16, 16, 18, 10, 14, 20, 12, 14, 22, 60, 34, 60, 80, 70],
    )
    donde = consolidado.donde_se_radico() if any(c.sin_radicar_iguales for c in cruces) else {}
    sin_radicar = {c.lote: c for c in consolidado.certificados if c.solo_no_radicadas}

    def _los_de_no_radicadas(lotes: list[str]) -> str:
        """«121277 (sus facturas quedaron en: lote 121254 (9))»: los lotes con todas no
        radicadas que tienen las dos cifras del vacío, y dónde quedaron sus facturas."""
        partes = []
        for lote in lotes[:MAX_LOTES_EN_UNA_CELDA]:
            _, en = consolidado.donde_quedaron(sin_radicar[lote], donde)
            quedaron = (
                f"sus facturas quedaron en: {_en_que_lotes(en)}"
                if en
                else "sus facturas no están radicadas en ningún lote"
            )
            partes.append(f"{lote} ({quedaron})")
        return "; ".join(partes)

    def _fila_del_cruce(cruce: CruceDelVacio) -> tuple[list, str]:
        portal = consolidado.listado.get(cruce.cert.lote, {})
        mejor = cruce.coinciden[0] if cruce.coinciden else None
        del_mejor: list = [None] * 8
        if mejor is not None:
            en_el_portal = consolidado.listado.get(mejor.cert.lote, {})
            del_mejor = [
                _numero_de_lote(mejor.cert.lote),
                mejor.fecha,
                mejor.dias,
                len(mejor.facturas),
                float(mejor.suma),
                len(mejor.cert.no_radicadas),
                en_el_portal.get("cantidad"),
                _numero(en_el_portal.get("total")),
            ]
        return (
            [
                _numero_de_lote(cruce.cert.lote),
                cruce.fecha or portal.get("fecha_texto") or None,
                cruce.cantidad,
                _numero(cruce.total),
                cruce.que_salio,
                len(cruce.coinciden) if cruce.se_pudo else None,
                *del_mejor,
                _los_otros(cruce.coinciden[1:]),
                "; ".join(cruce.vacios_iguales),
                _los_de_no_radicadas(cruce.sin_radicar_iguales),
                _las_pistas(cruce),
                None,
            ],
            mejor.cert.archivo if mejor is not None else "",
        )

    _llenar(
        hoja,
        (_fila_del_cruce(cruce) for cruce in cruces),
        {
            2: FORMATO_FECHA,
            4: FORMATO_PESOS,
            8: FORMATO_FECHA,
            11: FORMATO_PESOS,
            14: FORMATO_PESOS,
        },
        col_enlace=19,
        relleno=amarillo,
        con_relleno=(cruce.que_salio != CRUCE_UNO for cruce in cruces),
    )
    if not cruces:
        hoja.append(["", "", None, None, "Ningún certificado vino vacío: no hay nada que cruzar."])
    hoja.auto_filter.ref = hoja.dimensions

    facturas = [
        (cruce, cruce.unico, fila)
        for cruce in cruces
        if cruce.unico is not None
        for fila in cruce.unico.facturas
    ]
    if not facturas:
        return
    hoja = _hoja(
        libro,
        "FACTURAS DEL CRUCE",
        [
            "LOTE VACÍO",
            "LOTE QUE COINCIDE",
            "N. RADICADO",
            "N. FACTURA",
            "VALOR RADICADO",
            "FECHA RADICACIÓN",
            "FACTURA COMO EN DINÁMICA",
            "CERTIFICADO DEL LOTE QUE COINCIDE",
        ],
        [10, 12, 16, 14, 18, 18, 20, 70],
    )
    _llenar(
        hoja,
        (
            (
                [
                    _numero_de_lote(cruce.cert.lote),
                    _numero_de_lote(lote.cert.lote),
                    fila.radicado,
                    fila.factura,
                    _numero(fila.valor),
                    lote.cert.fecha,
                    factura_dgh(fila.factura),
                    None,
                ],
                lote.cert.archivo,
            )
            for cruce, lote, fila in facturas
        ),
        {5: FORMATO_PESOS, 6: FORMATO_FECHA},
        col_enlace=8,
        por_formula=len(facturas) > MAX_ENLACES_POR_HOJA,
    )
    hoja.auto_filter.ref = hoja.dimensions


def _hojas_del_resumen(libro, consolidado: Consolidado, sin_radicadas: list[Certificado]) -> None:
    """FACTURAS DE LOTES SIN RADICAR: lo que el robot leyó en la pestaña «Facturas» del
    «Resumen» de cada lote sin facturas radicadas, con las columnas como las trae el
    portal. Y DETALLE DE LOTES SIN RADICAR, si la pestaña «Detalle» trajo algo."""
    leidos = consolidado.de_los_sin_radicar()

    # — Facturas —
    columnas: list[str] = []
    filas: list[tuple[list, str]] = []
    partes: list[tuple[LoteLeido, list[str] | None, FacturaLeida | None]] = []
    for leido in leidos:
        if leido.tabla is None or not leido.tabla.filas:
            partes.append((leido, None, None))
            continue
        ancho = max(len(leido.tabla.encabezados), *(len(f.celdas) for f in leido.filas))
        nombres = nombres_de_columnas(leido.tabla.encabezados, ancho)
        columnas += [n for n in nombres if n not in columnas]
        partes += [(leido, nombres, fila) for fila in leido.filas]
    for leido, nombres, fila in partes:
        cert = leido.cert
        fijo = [_numero_de_lote(cert.lote), _que_trae(cert)]
        if fila is None or nombres is None:
            dice = texto_de_la_pestana(leido.resumen, PESTANA_FACTURAS)
            motivo = (
                "La pestaña «Facturas» no trae facturas"
                if leido.tabla is not None
                else "No se reconoció una tabla de facturas en la pestaña «Facturas»"
            )
            valores = [*fijo, "", _para_celda(motivo + (f": {dice}" if dice else ""))]
            valores += [""] * len(columnas)
        else:
            celdas = dict(zip(nombres, fila.celdas, strict=False))
            valores = [*fijo, fila.factura, _en_otro_lote_del_resumen(fila)]
            valores += [_para_celda(celdas.get(nombre, "")) for nombre in columnas]
        filas.append(([*valores, leido.leido_el, None], cert.archivo))
    n_fijas = 4
    hoja = _hoja(
        libro,
        "FACTURAS DE LOTES SIN RADICAR",
        [
            "LOTE",
            "QUÉ TRAE EL CERTIFICADO",
            "N. FACTURA",
            "¿QUEDÓ RADICADA EN OTRO LOTE?",
            *[_para_celda(f"EN EL PORTAL: {nombre}") for nombre in columnas],
            "LEÍDO EN EL PORTAL EL",
            "CERTIFICADO",
        ],
        [10, 22, 16, 50, *[20] * len(columnas), 18, 70],
    )
    _llenar(
        hoja,
        filas,
        {n_fijas + len(columnas) + 1: FORMATO_FECHA},
        col_enlace=n_fijas + len(columnas) + 2,
        por_formula=len(filas) > MAX_ENLACES_POR_HOJA,
    )
    if not filas:
        vacios = sum(1 for c in sin_radicadas if c.vacio)
        hoja.append(
            [
                "",
                "",
                "",
                (
                    "El robot todavía no ha leído en el portal el «Resumen» de los lotes vacíos "
                    f"({_miles(vacios)}): opciones 5 y 6 del robot."
                )
                if vacios
                else "Ningún certificado vino vacío: no hay nada que leer en el portal.",
            ]
        )
    hoja.auto_filter.ref = hoja.dimensions

    # — Detalle —
    columnas = []
    crudas: list[tuple[LoteLeido, int, list[str] | None, list[str], str]] = []
    for leido in leidos:
        pestana = next(
            (p for p in leido.resumen.get("pestanas") or [] if p.get("nombre") == PESTANA_DETALLE),
            None,
        )
        tablas = [t for t in (pestana or {}).get("tablas") or [] if t.get("filas")]
        if not tablas:
            dice = texto_de_la_pestana(leido.resumen, PESTANA_DETALLE)
            if dice:
                crudas.append((leido, 0, None, [], dice))
            continue
        for n, tabla in enumerate(tablas, start=1):
            renglones = [[str(c or "") for c in fila] for fila in tabla["filas"]]
            encabezados = [str(h or "") for h in tabla.get("encabezados") or []]
            nombres = nombres_de_columnas(
                encabezados, max(len(encabezados), *(len(r) for r in renglones))
            )
            columnas += [x for x in nombres if x not in columnas]
            crudas += [(leido, n, nombres, renglon, "") for renglon in renglones]
    if not crudas:
        return
    hoja = _hoja(
        libro,
        "DETALLE DE LOTES SIN RADICAR",
        [
            "LOTE",
            "QUÉ TRAE EL CERTIFICADO",
            "TABLA",
            "LO QUE DICE LA PESTAÑA, SI NO TRAE TABLAS",
            *[_para_celda(f"EN EL PORTAL: {nombre}") for nombre in columnas],
            "LEÍDO EN EL PORTAL EL",
            "CERTIFICADO",
        ],
        [10, 22, 8, 60, *[20] * len(columnas), 18, 70],
    )
    _llenar(
        hoja,
        (
            (
                [
                    _numero_de_lote(leido.cert.lote),
                    _que_trae(leido.cert),
                    n or None,
                    _para_celda(dice),
                    *[
                        _para_celda(dict(zip(nombres or [], renglon, strict=False)).get(c, ""))
                        for c in columnas
                    ],
                    leido.leido_el,
                    None,
                ],
                leido.cert.archivo,
            )
            for leido, n, nombres, renglon, dice in crudas
        ),
        {n_fijas + len(columnas) + 1: FORMATO_FECHA},
        col_enlace=n_fijas + len(columnas) + 2,
        por_formula=len(crudas) > MAX_ENLACES_POR_HOJA,
    )
    hoja.auto_filter.ref = hoja.dimensions


def lineas_del_cruce(cifras: Cifras) -> list[str]:
    """Lo que salió del cruce de los lotes vacíos, en una o dos frases. Nada si no hay
    lotes vacíos."""
    if not cifras.vacios:
        return []
    if not cifras.cruzados:
        return [
            f"Cruce de los lotes vacíos: no se pudo. De los {_miles(cifras.vacios)} falta lo que "
            "Mis Radicaciones dice de cada uno (lo anota el robot al listar los lotes)"
        ]
    lineas = [
        "Cruce de los lotes vacíos (cantidad de facturas y total, contra los lotes radicados): "
        f"{_miles(cifras.cruce_uno)} con un solo lote que coincide, "
        f"{_miles(cifras.cruce_varios)} con varios y {_miles(cifras.cruce_ninguno)} con ninguno"
        + (
            f"; de {_miles(cifras.cruce_sin_datos)} falta lo de Mis Radicaciones"
            if cifras.cruce_sin_datos
            else ""
        )
    ]
    if cifras.cruce_ninguno:
        dicen = (
            f"{_tantos(cifras.facturas_sin_lote, 'factura', 'facturas')} por "
            f"{_pesos(cifras.valor_sin_lote)}"
        )
        if cifras.cruce_ninguno == 1:
            lineas.append(f"Sin lote que coincida: 1 lote vacío, que dice {dicen}")
        else:
            # El mismo cargue subido tres veces son tres lotes vacíos y un solo cargue.
            cargues = (
                "el mismo cargue"
                if cifras.cargues_sin_lote == 1
                else f"{_miles(cifras.cargues_sin_lote)} cargues distintos"
            )
            lineas.append(
                f"Sin lote que coincida: {_miles(cifras.cruce_ninguno)} lotes vacíos, que son "
                f"{cargues} y dicen {dicen}"
            )
        lineas.append(
            f"De esos, {_miles(cifras.cruce_ninguno_con_pista)} con una pista (un lote radicado a "
            "menos de 24 horas, con la misma cantidad de facturas y un total parecido), que hay "
            f"que comprobar, y {_miles(cifras.cruce_ninguno - cifras.cruce_ninguno_con_pista)} "
            "sin pista"
        )
    if cifras.cruce_con_no_radicadas:
        lineas.append(
            f"Lotes vacíos con las dos cifras de un lote que lista sus facturas como NO "
            f"RADICADAS: {_miles(cifras.cruce_con_no_radicadas)} (ahí se ve cuáles eran)"
        )
    return lineas


def lineas_del_examen(cifras: Cifras) -> list[str]:
    """Cómo le fue al cruce donde sí hay respuesta. Nada si no hubo con qué examinarlo."""
    examen = cifras.examen
    if not examen.lotes:
        return []
    linea = (
        f"El cruce, puesto a prueba en {_tantos(examen.lotes, 'lote', 'lotes')} donde sí se "
        "conocen las facturas (los que las traen como NO RADICADAS): halló el lote correcto "
        f"en {_miles(examen.acierta)}, se equivocó en {_miles(examen.falla)} y no halló nada "
        f"en {_miles(examen.no_halla)}"
    )
    if examen.entre_varios:
        linea += f"; en {_miles(examen.entre_varios)} el correcto está entre varios que coinciden"
    if examen.sin_lote:
        linea += (
            f". En {_miles(examen.sin_lote)} las facturas no quedaron todas en un lote, y el "
            "cruce tampoco halló ninguno"
        )
    return [linea]


def lineas_de_los_dos_totales(cifras: Cifras) -> list[str]:
    """Los lotes donde lo que suma el certificado no es el «Total Facturado» de Mis
    Radicaciones. Nada si el robot no anotó lo de Mis Radicaciones."""
    if not cifras.lotes_comparados:
        return []
    distintos = cifras.lotes_de_mas + cifras.lotes_de_menos
    linea = (
        "Lotes donde el certificado no suma el Total Facturado de Mis Radicaciones: "
        f"{_miles(distintos)} de {_miles(cifras.lotes_comparados)} comparados"
    )
    if distintos:
        linea += (
            f". En {_miles(cifras.lotes_de_mas)} suma de más ({_pesos(cifras.valor_de_mas)}) y "
            f"en {_miles(cifras.lotes_de_menos)} de menos ({_pesos(cifras.valor_de_menos)})"
        )
    return [linea]


def lineas_de_no_radicadas(cifras: Cifras) -> list[str]:
    """Qué pasó con las facturas que los certificados traen como NO RADICADAS. Va por el
    número de la factura, no por totales."""
    lineas = []
    if cifras.solo_no_radicadas:
        lineas.append(
            f"Lotes con todas sus facturas como NO RADICADAS: {_miles(cifras.solo_no_radicadas)}. "
            f"En {_miles(cifras.solo_no_radicadas_en_otro_lote)}, todas quedaron radicadas en "
            "otro lote"
        )
    if cifras.hay_no_radicadas:
        lineas.append(
            "Facturas NO RADICADAS que no están radicadas en ningún lote: "
            f"{_miles(cifras.no_radicadas_en_ninguno)}, por "
            f"{_pesos(cifras.valor_no_radicadas_en_ninguno)}"
        )
    return lineas


def _filas_revisar(consolidado: Consolidado) -> list[tuple[str, str, str, str]]:
    filas: list[tuple[str, str, str, str]] = []
    for cert in consolidado.certificados:
        for problema in cert.problemas():
            filas.append(("NO CUADRA O NO SE LEYÓ", cert.lote, problema, cert.archivo))
        for renglon in cert.sin_entender[:20]:
            filas.append(("RENGLÓN SIN ENTENDER", cert.lote, renglon, cert.archivo))
    for factura, lotes in sorted(consolidado.repetidas().items()):
        filas.append(("FACTURA EN VARIOS LOTES", "", f"{factura}: lotes {', '.join(lotes)}", ""))
    for lote, archivos in sorted(consolidado.lotes_repetidos().items()):
        filas.append(
            (
                "LOTE EN VARIOS ARCHIVOS",
                lote,
                "sus filas salen una vez por archivo: " + " | ".join(archivos),
                archivos[0],
            )
        )
    for cert in consolidado.no_son:
        filas.append(("NO ES UN CERTIFICADO", "", cert.error, cert.archivo))
    return filas


def _lo_del_resumen(cifras: Cifras) -> str:
    """Lo que el robot leyó en el «Resumen» de los lotes vacíos, en una frase."""
    if not cifras.resumenes_leidos:
        return (
            f"De los {_miles(cifras.vacios)} vacíos, el robot todavía no ha leído el «Resumen» "
            "en el portal (opciones 5 y 6 del robot)."
        )
    leyo = (
        f"De los {_miles(cifras.vacios)} vacíos, el robot leyó en el portal el «Resumen» de "
        f"{_miles(cifras.resumenes_leidos)}. "
    )
    if not cifras.facturas_de_resumenes:
        return leyo + (
            "Ninguno trae facturas: su pestaña «Facturas» solo lista las radicadas, y esos "
            "lotes no radicaron ninguna."
        )
    return leyo + (
        f"Su pestaña «Facturas» trae {_miles(cifras.facturas_de_resumenes)} facturas: "
        f"{_miles(cifras.de_resumenes_radicadas)} quedaron radicadas en otro lote y "
        f"{_miles(cifras.facturas_de_resumenes - cifras.de_resumenes_radicadas)} no aparecen "
        "radicadas en ningún certificado leído."
    )


def _hoja_leeme(libro, consolidado: Consolidado, n_revisar: int) -> None:
    from openpyxl.styles import Alignment, Font  # noqa: PLC0415

    cifras = cifras_de(consolidado)
    del_cruce = lineas_del_cruce(cifras)
    fechas = [c.fecha for c in consolidado.certificados if c.fecha]
    rango = (
        f"del {min(fechas):%d-%m-%Y} al {max(fechas):%d-%m-%Y}" if fechas else "sin fechas leídas"
    )
    lineas = [
        ("CONSOLIDADO DE CERTIFICADOS DE RADICACIÓN - NUEVA EPS (FACTRAMED)", True),
        (
            f"Hecho el {datetime.now():%d-%m-%Y a las %H:%M} con consolidar_certificados_nueva_eps.py, "
            f"versión {VERSION}.",
            False,
        ),
        (f"Carpeta leída: {consolidado.base}", False),
        ("", False),
        ("QUÉ ES", True),
        (
            "Una fila por cada factura radicada que traen los certificados de radicación que "
            "entrega FACTRAMED, un certificado por lote. Lo pidió Yesid el 03-12-2026: lote, "
            "número de radicado, número de factura y valor radicado.",
            False,
        ),
        ("", False),
        ("LAS CIFRAS", True),
        (
            f"Certificados leídos: {_miles(cifras.certificados)}. Facturas radicadas: "
            f"{_miles(cifras.facturas)}. Valor radicado: {_pesos(cifras.valor)}. Fechas de "
            f"radicación {rango}.",
            False,
        ),
        (
            f"Notas de ajuste: {_miles(cifras.notas)}, por {_pesos(cifras.valor_notas)}. Van en "
            "su hoja y no están en el valor radicado.",
            False,
        ),
        (
            f"Certificados sin facturas radicadas: {_miles(cifras.sin_radicadas)} "
            f"({_miles(cifras.vacios)} vacíos y {_miles(cifras.solo_no_radicadas)} con todas sus "
            "facturas como NO RADICADAS). Están en la hoja SIN FACTURAS RADICADAS.",
            False,
        ),
        *((linea + ".", False) for linea in lineas_de_no_radicadas(cifras)),
        (_lo_del_resumen(cifras), False),
        *((linea + ". Está en la hoja CRUCE DE LOTES VACÍOS.", False) for linea in del_cruce[:1]),
        *((linea + ".", False) for linea in del_cruce[1:]),
        *((linea + ".", False) for linea in lineas_del_examen(cifras)),
        *(
            (linea + ". Están en la hoja RESUMEN POR LOTE.", False)
            for linea in lineas_de_los_dos_totales(cifras)
        ),
        (f"Para revisar: {n_revisar} renglón(es) en la hoja REVISAR.", False),
        ("", False),
        ("LAS HOJAS", True),
        (
            "FACTURAS RADICADAS: las cuatro columnas pedidas y, para rastrear, la fecha de "
            "radicación, la factura como la escribe Dinámica (HUS y diez dígitos) y el "
            "certificado de donde salió la fila. El enlace abre el PDF si el Excel está en la "
            "misma carpeta de los certificados.",
            False,
        ),
        (
            "RESUMEN POR LOTE: lo que dice cada certificado (cantidad de facturas y Total "
            "Radicado) contra lo que se leyó, y qué es: de facturas, de notas de ajuste, vacío "
            "o con todas las facturas no radicadas. En amarillo, lo que no cuadra. Las tres "
            "columnas antes del certificado comparan con Mis Radicaciones: las facturas y el "
            "Total Facturado que el portal muestra de ese lote, y cuánto suma el certificado "
            "(radicadas y no radicadas) de más o de menos que ese Total Facturado. En cero, "
            "cuadran. Van en blanco si el robot no listó el lote, y en los vacíos y los de "
            "notas, donde no hay qué comparar.",
            False,
        ),
        (
            "NOTAS DE AJUSTE: las filas de los certificados que dicen «RADICACIÓN NOTAS DE "
            "AJUSTE», con el número de la nota. Son notas sobre una factura, no la radicación "
            "de la factura: por eso no van en FACTURAS RADICADAS ni suman en el valor radicado.",
            False,
        ),
        (
            "SIN FACTURAS RADICADAS: los lotes cuyo certificado no trae ninguna factura "
            "radicada. «Vacío» es el que viene sin fecha de radicación, sin Total Radicado y "
            "con las dos tablas en blanco, aunque diga cuántas facturas tenía: ni el "
            "certificado ni el portal dicen qué facturas eran, y por eso se cruzan en la hoja "
            "CRUCE DE LOTES VACÍOS. Las tres columnas «EN MIS RADICACIONES» son lo que el "
            "portal muestra de ese lote en la lista (fecha, cantidad y Total Facturado), como "
            "lo anotó el robot al bajarlo; van en blanco si el certificado se bajó a mano. Las "
            "cuatro columnas del «Resumen» van en blanco mientras el robot no lo haya leído; "
            "el robot lee el de los vacíos, no el de los que traen las facturas como NO "
            "RADICADAS (de esos el certificado ya dice cuáles son). Las dos últimas columnas "
            "son para esos: cuántas de sus facturas NO RADICADAS quedaron radicadas en otro "
            "lote, y en cuál. Se buscan por el número de la factura. Cuando todas están en un "
            "mismo lote, es el mismo cargue subido dos veces.",
            False,
        ),
        (
            "CRUCE DE LOTES VACÍOS: cada lote vacío contra los lotes que sí quedaron radicados. "
            "Se busca el lote que tiene la misma cantidad de facturas y el mismo total que Mis "
            "Radicaciones dice del lote vacío. La columna «LOTES RADICADOS CON ESA CANTIDAD Y "
            "ESE TOTAL» dice cuántos coinciden; las siguientes son las del más cercano en fecha "
            "(cuándo quedó radicado, a cuántos días del lote vacío, cuánto radicó y lo que Mis "
            "Radicaciones dice de él), y después "
            "van los demás que coinciden y los otros lotes vacíos con esas mismas dos cifras, "
            "que son el mismo cargue subido varias veces. La columna «LOTES CON TODAS NO "
            "RADICADAS…» trae los lotes que tienen esas dos cifras y cuyo certificado sí lista "
            "las facturas (están en la hoja NO RADICADAS), y dice en qué lote quedaron "
            "radicadas. La columna «PISTA…» solo se llena cuando ningún lote coincide: son los "
            "lotes radicados a menos de 24 horas del lote vacío con la misma cantidad de "
            "facturas y un total que no se aleja más de 10 %, del más parecido al menos "
            "parecido (hasta 3). En amarillo, los que no coinciden con un solo lote.",
            False,
        ),
        (
            "FACTURAS DEL CRUCE: las facturas radicadas del lote que coincide, para cada lote "
            "vacío que coincide con uno solo. Son las del certificado de ese otro lote: que el "
            "lote vacío traía esas mismas facturas sale de la coincidencia, no lo dice el "
            "portal. Si ese lote dejó facturas sin radicar (columna «NO RADICADAS EN ESE "
            "LOTE» del cruce), esas están en la hoja NO RADICADAS. Solo sale si algún lote "
            "vacío coincidió con uno solo.",
            False,
        ),
        (
            "FACTURAS DE LOTES SIN RADICAR: lo que el portal muestra en la pestaña «Facturas» "
            "del «Resumen» de cada uno de esos lotes, como lo leyó el robot (opción de LOTES "
            "VACÍOS). Las columnas «EN EL PORTAL» van tal cual las trae esa pestaña. «N. "
            "FACTURA» es la columna que el robot reconoció como el número de la factura, y "
            "«¿QUEDÓ RADICADA EN OTRO LOTE?» la busca entre las radicadas de todos los "
            "certificados leídos. Esa pestaña se titula «Facturas radicadas» y solo lista lo "
            "radicado: en un lote vacío viene sin facturas.",
            False,
        ),
        (
            "DETALLE DE LOTES SIN RADICAR: lo que trae la pestaña «Detalle» de esos mismos "
            "lotes, tal cual. Solo sale si esa pestaña trajo algo.",
            False,
        ),
        (
            "NO RADICADAS: lo que el certificado trae en «FACTURAS NO RADICADAS». La columna "
            "«¿QUEDÓ RADICADA EN OTRO LOTE?» busca esa factura entre las radicadas de todos "
            "los certificados leídos.",
            False,
        ),
        (
            "REVISAR: lo que no cuadró o no se pudo leer, y las facturas que salen radicadas "
            "en más de un lote.",
            False,
        ),
        ("", False),
        ("CÓMO SE LEYÓ", True),
        (
            "El certificado trae las fechas y los valores en formato de Estados Unidos: "
            "«11/5/2026 7:45:53 AM» es el 5 de noviembre de 2026 (Mis Radicaciones dice "
            "5/11/2026 para ese mismo lote, el 657906) y «$ 6,516,200.00» son seis millones "
            "quinientos dieciséis mil doscientos pesos. Aquí van como fecha y como número.",
            False,
        ),
        (
            "No se cambió ningún dato: lote, radicado, factura y valor van como los trae el "
            "certificado. La columna «FACTURA COMO EN DINÁMICA» solo agrega los ceros.",
            False,
        ),
        (
            "Qué significa para el portal un certificado vacío o una factura «no radicada» no "
            "lo dice el certificado. Lo que el «Resumen» del lote muestra en el portal está en "
            "las hojas FACTURAS DE LOTES SIN RADICAR y DETALLE DE LOTES SIN RADICAR; lo demás "
            "se le pregunta a NUEVA EPS.",
            False,
        ),
        (
            "El cruce de los lotes vacíos es una coincidencia de dos números (la cantidad de "
            "facturas y el total), no algo que diga el portal. El caso que lo mostró: el lote "
            "vacío 23866 dice 24 facturas y $ 6.840.642, subido el 8/10/2025 a las 3:04 p. m.; "
            "el lote 23852 quedó radicado ese día a las 3:18 p. m. con 24 facturas y "
            "$ 6.840.642. Ninguna factura sale radicada en dos lotes: lo más probable es que el "
            "portal no radique dos veces la misma factura y que el cargue repetido quede vacío. "
            "Con un solo lote que coincide y pocos días entre los dos, lo más probable es que "
            "sea el mismo cargue. Si coinciden varios, o la fecha queda lejos, puede ser "
            "casualidad: facturas del mismo precio dan el mismo total.",
            False,
        ),
        (
            "Qué tan confiable es. Hay lotes de los que sí se saben las facturas: los que las "
            "traen todas como NO RADICADAS. Con ellos el cruce se pone a prueba cada vez que se "
            "arma este Excel, sin mirar las facturas: se mira si, con solo la cantidad y el "
            "total, llega al lote donde de verdad quedaron. Cómo le fue está arriba, en LAS "
            "CIFRAS («El cruce, puesto a prueba…»).",
            False,
        ),
        (
            "Los dos totales de un lote. El lote que coincide se busca por lo que Mis "
            "Radicaciones dice de él y por lo que suma su certificado, porque no siempre son "
            "iguales: por eso un lote puede coincidir con el vacío y traer otro «TOTAL RADICADO "
            "DE ESE LOTE» (ahí están las dos columnas «ESE LOTE EN MIS RADICACIONES»). El "
            "03-12-2026 se vio en 11 lotes radicados: su certificado suma $ 2.284.634.593 y su "
            "Total Facturado es $ 2.247.983.356. Y de 340 facturas que salen como NO RADICADAS "
            "en un lote y como radicadas en otro, 12 traen otro valor. Por qué, no lo dice el "
            "portal: se le pregunta a NUEVA EPS. En RESUMEN POR LOTE está la diferencia de "
            "cada lote.",
            False,
        ),
        (
            "La PISTA solo sale cuando ningún lote coincide, que pasa si falta lo que Mis "
            "Radicaciones dice de los lotes radicados (certificados bajados a mano). Es solo "
            "una pista: misma cantidad de facturas y mismo día pasa mucho por casualidad. "
            "Medida el 03-12-2026 sin esos datos, de 11 cargues el lote correcto fue el primero "
            "de la pista en 10 y el segundo en 1, y señaló un lote en 1 de 2 lotes que no "
            "estaban radicados en ninguno. Se comprueba factura por factura, con lo que el "
            "hospital subió ese día. Si un lote vacío no coincide con ninguno y tampoco tiene "
            "pista, aquí no hay cómo saber qué facturas eran ni si quedaron radicadas: se le "
            "pregunta a NUEVA EPS.",
            False,
        ),
    ]
    hoja = libro.create_sheet("LEEME")
    hoja.column_dimensions["A"].width = 120
    for n, (texto, negrita) in enumerate(lineas, start=1):
        hoja.append([texto])
        celda = hoja.cell(row=n, column=1)
        celda.alignment = Alignment(wrap_text=True, vertical="top")
        if negrita:
            celda.font = Font(bold=True)


def _guardar_libro(libro, destino: Path, retoque: Callable[[Path], object] | None = None) -> Path:
    """Guarda el libro. Con `retoque`, lo que haya que hacerle al archivo ya escrito
    antes de dejarlo con su nombre (el resumen le pone el valor a sus fórmulas)."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    # Con el número del proceso: dos ventanas que terminan a la vez no pisan el mismo.
    temporal = destino.with_name(f"{destino.stem}.{os.getpid()}.tmp.xlsx")
    libro.save(temporal)
    if retoque is not None:
        retoque(temporal)
    try:
        temporal.replace(destino)
        return destino
    except PermissionError:
        # El Excel de hoy está abierto: se deja al lado, con la hora.
        otro = destino.with_name(f"{destino.stem}_{datetime.now():%H%M%S}.xlsx")
        temporal.replace(otro)
        return otro


def carpeta_por_defecto(raices: Iterable[Path] | None = None) -> Path:
    """D:\\USUARIO CARTERA\\Documents\\NUEVA EPS CERTIFICADOS DE RADICACION; en otro PC,
    Documentos\\NUEVA EPS CERTIFICADOS DE RADICACION."""
    for raiz in raices if raices is not None else (RAIZ_CARTERA, Path.home() / "Documents"):
        if Path(raiz).is_dir():
            return Path(raiz) / NOMBRE_CARPETA
    return Path.cwd() / NOMBRE_CARPETA


def nombre_del_excel(base: Path, hoy: datetime | None = None) -> Path:
    return base / f"{PREFIJO_EXCEL}_{(hoy or datetime.now()):%d%m%Y}.xlsx"


def resumen_en_texto(consolidado: Consolidado) -> list[str]:
    cifras = cifras_de(consolidado)
    lineas = [
        f"Certificados leídos: {_miles(cifras.certificados)}",
        f"Facturas radicadas: {_miles(cifras.facturas)}",
        f"Valor radicado: {_pesos(cifras.valor)}",
    ]
    if cifras.notas:
        lineas.append(
            f"Notas de ajuste: {_miles(cifras.notas)}, por {_pesos(cifras.valor_notas)} "
            "(en su hoja; no están en el valor radicado)"
        )
    if cifras.sin_radicadas:
        lineas.append(
            f"Certificados sin facturas radicadas: {_miles(cifras.sin_radicadas)} "
            f"({_miles(cifras.vacios)} vacíos y {_miles(cifras.solo_no_radicadas)} con todas "
            "sus facturas como NO RADICADAS)"
        )
    lineas += lineas_de_no_radicadas(cifras)
    if cifras.resumenes_leidos:
        sin_radicar = cifras.facturas_de_resumenes - cifras.de_resumenes_radicadas
        leidos = (
            f"Lotes vacíos con el «Resumen» leído en el portal: {_miles(cifras.resumenes_leidos)} "
            f"de {_miles(cifras.vacios)}. "
        )
        lineas.append(
            leidos
            + (
                f"Traían {_miles(cifras.facturas_de_resumenes)} facturas: "
                f"{_miles(cifras.de_resumenes_radicadas)} radicadas en otro lote y "
                f"{_miles(sin_radicar)} sin radicar en ninguno"
                if cifras.facturas_de_resumenes
                else "Ninguno trae facturas en el portal (esa pestaña solo lista las radicadas)"
            )
        )
    lineas += lineas_del_cruce(cifras)
    lineas += lineas_del_examen(cifras)
    lineas += lineas_de_los_dos_totales(cifras)
    lineas += [
        f"Certificados que no cuadran o no se leyeron: {_miles(cifras.no_cuadran)}",
        f"Facturas que salen en más de un lote: {_miles(cifras.repetidas)}",
    ]
    if cifras.no_son:
        lineas.append(f"PDF que no son certificados de radicación: {_miles(cifras.no_son)}")
    return lineas


def armar_consolidado(base: Path, destino: Path | None = None) -> tuple[Path, Consolidado]:
    consolidado = consolidar(base)
    ruta = escribir_excel(consolidado, destino or nombre_del_excel(base))
    return ruta, consolidado


def main(argv: list[str] | None = None) -> int:
    with contextlib.suppress(Exception):
        sys.stdout.reconfigure(errors="replace")  # type: ignore[attr-defined]
    ap = argparse.ArgumentParser(
        description="Consolidado en Excel de los certificados de radicación de NUEVA EPS."
    )
    ap.add_argument(
        "carpeta",
        nargs="?",
        type=Path,
        help=f"carpeta de los certificados (por defecto, la del robot: {NOMBRE_CARPETA})",
    )
    ap.add_argument("--salida", type=Path, help="el Excel que se arma (por defecto, en la carpeta)")
    args = ap.parse_args(argv)
    base = (args.carpeta or carpeta_por_defecto()).resolve()
    print(f"\nConsolidado de certificados de NUEVA EPS (versión {VERSION})")
    print(f"Carpeta: {base}")
    if not base.is_dir():
        print("ERROR: esa carpeta no existe. Revise la ruta.")
        return 2
    _exigir_pdfplumber()
    if not buscar_certificados(base):
        print("ERROR: en esa carpeta no hay ningún PDF.")
        return 2
    ruta, consolidado = armar_consolidado(base, args.salida)
    if not consolidado.certificados:
        print("ERROR: ningún PDF de la carpeta es un certificado de radicación de FACTRAMED.")
        return 2
    for linea in resumen_en_texto(consolidado):
        print("   " + linea)
    print(f"\nListo. El Excel quedó en:\n   {ruta}")
    armar_el_resumen(ruta)
    return 0


def _decir(texto: str) -> None:
    print(texto, flush=True)


def armar_el_resumen(ruta: Path, decir: Callable[[str], object] = _decir) -> Path | None:
    """El Excel resumido, al lado del consolidado: cinco hojas y una tabla dinámica
    (resumen_certificados_nueva_eps.py). Lo pidió Yesid el 03-12-2026. Lo llaman este
    programa y el robot, cada uno con su forma de decir las cosas (`decir`). Si no se
    puede armar, se avisa: el consolidado ya quedó guardado y no se toca."""
    decir("   … armando el resumen (menos de un minuto)")
    try:
        import resumen_certificados_nueva_eps as resumen  # noqa: PLC0415

        destino, datos = resumen.armar_resumen(ruta)
    except Exception as e:
        decir(f"AVISO: no se pudo armar el resumen ({e}). El consolidado sí quedó.")
        return None
    for aviso in datos.avisos:
        decir("   OJO: " + aviso)
    decir(f"   El resumen, de cinco hojas y con tabla dinámica: {destino}")
    return destino


if __name__ == "__main__":
    sys.exit(main())
