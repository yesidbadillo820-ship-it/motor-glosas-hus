r"""Resumen en Excel de los certificados de radicación de NUEVA EPS (portal FACTRAMED).

QUÉ ES
------
El consolidado (consolidar_certificados_nueva_eps.py) arma un Excel de once hojas con
todo el detalle. Yesid pidió el 03-12-2026 otro más fácil de leer: «ayudame a
consolidar la informacion de ese excel que sea mas entendible y sin tantas hojas ojala
con una buena tabla dinamica».

Este programa lee ese consolidado y arma RESUMEN_CERTIFICADOS_NUEVA_EPS_<DDMMAAAA>.xlsx,
de cinco hojas:
  RESUMEN         las cifras principales, qué pasó con cada lote, el valor radicado por
                  mes con su gráfica, lo que falta por hacer y cómo leer el archivo.
                  Cada cifra es una fórmula sobre las otras hojas.
  TABLA DINÁMICA  una tabla dinámica de Excel sobre la hoja LOTES: los lotes, las
                  facturas y el valor por mes, con filtro por estado y por usuario.
  LOTES           un renglón por lote (certificado): en qué quedó, sus cifras, cómo se
                  sabe y el enlace al PDF.
  FACTURAS        lo que se pidió desde el comienzo: lote, número de radicado, número
                  de factura y valor radicado, una fila por factura radicada.
  PENDIENTES      las facturas que ningún certificado trae como radicadas.

No lee los PDF ni entra al portal: todo sale del consolidado. Lo que el consolidado no
sabe, este resumen tampoco. El detalle del cruce de los lotes vacíos sigue en el
consolidado (hojas CRUCE DE LOTES VACÍOS y FACTURAS DEL CRUCE).

EN QUÉ QUEDÓ CADA LOTE
----------------------
  Radicado                          el certificado trae todas sus facturas radicadas.
  Radicado en parte                 trae unas radicadas y otras como NO RADICADAS.
  Notas de ajuste                   certificado de notas: no suma en el valor radicado.
  Vacío: repetido de otro lote      certificado sin facturas, con la cantidad y el total
                                    de un solo lote radicado. Es una coincidencia de dos
                                    números: el portal no lo dice.
  Vacío: coincide con varios lotes  lo mismo, pero coinciden varios: no se sabe con cuál.
  Vacío: no coincide con ninguno    no hay cómo saber qué facturas eran.
  No radicado: quedó en otro lote   trae todas sus facturas como NO RADICADAS y todas
                                    están radicadas en otro lote.
  Sin radicar                       trae todas como NO RADICADAS y le quedan facturas
                                    que no están radicadas en ningún lote.
  Para revisar                      el certificado no cuadra o no se pudo leer.

LA TABLA DINÁMICA
-----------------
Es una tabla dinámica de verdad, no un cuadro pintado. Excel la calcula al abrir el
archivo («actualizar al abrir»), y por eso no hace falta guardar con ella una copia de
los datos. Las celdas van además escritas con los mismos números, para que se vean
desde antes: en la «Vista protegida» de Excel, que no actualiza, y en los programas que
no manejan tablas dinámicas.

LAS FÓRMULAS DEL RESUMEN
------------------------
Cada cifra del RESUMEN es una fórmula, y el archivo guarda además cuánto da cada una.
openpyxl escribe la fórmula sola, y un Excel en «Vista protegida» (lo que llega por
correo o se baja de internet) no calcula: mostraría las cifras en blanco. Por eso este
programa hace la cuenta y la deja guardada junto a la fórmula. Una prueba compara esas
cuentas con las que hace LibreOffice con las mismas fórmulas.

USO
---
    python tools/resumen_certificados_nueva_eps.py
    python tools/resumen_certificados_nueva_eps.py "D:\...\CONSOLIDADO_..._03122026.xlsx"

Sin ruta, toma el consolidado más nuevo de la carpeta de los certificados. El
consolidado lo llama solo al terminar, así que normalmente no hay que correrlo aparte.
Sesión normal de Windows, sin administrador.
"""

from __future__ import annotations

import argparse
import contextlib
import math
import re
import sys
import zipfile
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

_AQUI = Path(__file__).resolve().parent
if str(_AQUI) not in sys.path:
    sys.path.insert(0, str(_AQUI))

import consolidar_certificados_nueva_eps as cons  # noqa: E402

VERSION = "03-12-2026-A"
PREFIJO_RESUMEN = "RESUMEN_CERTIFICADOS_NUEVA_EPS"

HOJA_RESUMEN = "RESUMEN"
HOJA_DINAMICA = "TABLA DINÁMICA"
HOJA_LOTES = "LOTES"
HOJA_FACTURAS = "FACTURAS"
HOJA_PENDIENTES = "PENDIENTES"
HOJAS = [HOJA_RESUMEN, HOJA_DINAMICA, HOJA_LOTES, HOJA_FACTURAS, HOJA_PENDIENTES]

# En qué quedó cada lote. El orden es el de la tabla del RESUMEN.
E_RADICADO = "Radicado"
E_PARTE = "Radicado en parte"
E_NOTAS = "Notas de ajuste"
E_VACIO_REPETIDO = "Vacío: repetido de otro lote"
E_VACIO_VARIOS = "Vacío: coincide con varios lotes"
E_VACIO_SIN = "Vacío: no coincide con ninguno"
E_EN_OTRO = "No radicado: quedó en otro lote"
E_SIN_RADICAR = "Sin radicar"
E_REVISAR = "Para revisar"

QUE_QUIERE_DECIR = {
    E_RADICADO: "El certificado trae todas las facturas del lote como radicadas.",
    E_PARTE: "El certificado trae unas facturas radicadas y otras como NO RADICADAS.",
    E_NOTAS: (
        "Certificado de notas de ajuste. Son notas sobre una factura: no suman en el "
        "valor radicado."
    ),
    E_VACIO_REPETIDO: (
        "Certificado sin facturas. El lote tiene la misma cantidad y el mismo total que "
        "uno que sí quedó radicado: lo más probable es que sea el mismo cargue, subido "
        "dos veces. Es una coincidencia de dos números; el portal no lo dice."
    ),
    E_VACIO_VARIOS: (
        "Certificado sin facturas. Su cantidad y su total coinciden con varios lotes "
        "radicados: no se puede saber con cuál."
    ),
    E_VACIO_SIN: (
        "Certificado sin facturas, y ningún lote radicado tiene su cantidad y su total: "
        "no hay cómo saber qué facturas eran. Se le pregunta a NUEVA EPS."
    ),
    E_EN_OTRO: (
        "El certificado trae todas sus facturas como NO RADICADAS, y todas están "
        "radicadas en otro lote."
    ),
    E_SIN_RADICAR: (
        "El certificado trae todas sus facturas como NO RADICADAS, y tiene facturas que "
        "no están radicadas en ningún lote. Están en la hoja PENDIENTES."
    ),
    E_REVISAR: (
        "El certificado no cuadra o no se pudo leer. El detalle está en el consolidado, "
        "hoja REVISAR."
    ),
}
ESTADOS = list(QUE_QUIERE_DECIR)

# El certificado (radicadas y no radicadas) contra el «Total Facturado» de Mis Radicaciones.
SUMA_IGUAL = "Suma lo mismo"
SUMA_MAS = "Suma de más"
SUMA_MENOS = "Suma de menos"
SIN_COMPARAR = "No se compara"

SI_CUADRAN = "Las hojas LOTES, FACTURAS y PENDIENTES cuadran entre sí."
NO_CUADRAN = "OJO: las hojas LOTES, FACTURAS y PENDIENTES no cuadran entre sí."

SIN_FECHA = "Sin fecha"
# Menos de medio centavo no es una diferencia: es el redondeo de Excel.
MEDIO_CENTAVO = 0.005

COLUMNAS_LOTES = [
    "LOTE",
    "ESTADO DEL LOTE",
    "FECHA DEL LOTE",
    "AÑO",
    "MES",
    "USUARIO QUE RADICÓ",
    "FACTURAS RADICADAS",
    "FACTURAS NO RADICADAS",
    "SIN RADICAR EN NINGÚN LOTE",
    "VALOR RADICADO",
    "FACTURAS EN MIS RADICACIONES",
    "TOTAL FACTURADO EN MIS RADICACIONES",
    "CERTIFICADO MENOS TOTAL FACTURADO",
    "EL CERTIFICADO CONTRA EL TOTAL FACTURADO",
    "SUS FACTURAS QUEDARON RADICADAS EN EL LOTE",
    "CÓMO SE SABE",
    "CERTIFICADO",
]
ANCHOS_LOTES = [10, 32, 17, 7, 10, 14, 12, 12, 12, 20, 14, 20, 20, 20, 16, 90, 30]
# La tabla dinámica toma hasta la columna de la comparación: lo que sirve para sumar,
# contar o filtrar. Los dos textos largos del final no van.
CAMPOS_DE_LA_DINAMICA = 14

COLUMNAS_FACTURAS = [
    "LOTE",
    "N. RADICADO",
    "N. FACTURA",
    "VALOR RADICADO",
    "FECHA RADICACIÓN",
    "MES",
    "FACTURA COMO EN DINÁMICA",
]
ANCHOS_FACTURAS = [10, 17, 14, 20, 17, 10, 20]

COLUMNAS_PENDIENTES = [
    "LOTE",
    "ESTADO DEL LOTE",
    "FECHA DEL LOTE",
    "N. FACTURA",
    "FACTURA COMO EN DINÁMICA",
    "VALOR",
    "LO QUE DICE EL CERTIFICADO",
    "CERTIFICADO",
]
ANCHOS_PENDIENTES = [10, 22, 17, 14, 20, 18, 70, 30]

# Los valores de la tabla dinámica: nombre, columna de LOTES, operación y formato.
VALORES_DE_LA_DINAMICA = [
    ("N.º de lotes", "LOTE", "count", 3),
    ("Total de facturas radicadas", "FACTURAS RADICADAS", "sum", 3),
    ("Total del valor radicado", "VALOR RADICADO", "sum", 4),
    ("Total sin radicar en ningún lote", "SIN RADICAR EN NINGÚN LOTE", "sum", 3),
]
FILTROS_DE_LA_DINAMICA = ["ESTADO DEL LOTE", "USUARIO QUE RADICÓ"]
FILA_DE_LA_DINAMICA = "MES"

FORMATO_PESOS = cons.FORMATO_PESOS
FORMATO_FECHA = cons.FORMATO_FECHA
FORMATO_DIA = "dd/mm/yyyy"
FORMATO_ENTERO = "#,##0"

AZUL_OSCURO = "0E3D7E"
AZUL = "257DE0"
AZUL_SUAVE = "EAF2FD"
GRIS_FONDO = "F4F6F9"
GRIS_TEXTO = "666666"
GRIS_LINEA = "D0D5DD"
GRIS_REJILLA = "E7E7E7"
AMARILLO = "FFF2CC"
TINTA = "191919"
LETRA = "Arial"

RE_QUEDO_EN = re.compile(r"lote (\S+) \(radicado")
RE_FECHA_DEL_NOMBRE = re.compile(r"_(\d{8})(?:_\d{6})?$")


class ConsolidadoIlegible(Exception):
    """El Excel que se dio no es el consolidado, o es de una versión anterior."""


@dataclass
class Lote:
    """Un lote (un certificado) como va en la hoja LOTES."""

    lote: Any
    estado: str
    fecha: datetime | None
    usuario: str
    radicadas: int
    no_radicadas: int
    pendientes: int
    valor: Decimal
    facturas_mr: int | None
    total_mr: float | None
    diferencia: float | None
    quedaron_en: Any
    como: str
    certificado: str

    @property
    def mes(self) -> str:
        return mes_de(self.fecha)

    @property
    def comparacion(self) -> str:
        if self.diferencia is None:
            return SIN_COMPARAR
        if abs(self.diferencia) < MEDIO_CENTAVO:
            return SUMA_IGUAL
        return SUMA_MAS if self.diferencia > 0 else SUMA_MENOS

    def fila(self) -> list:
        return [
            self.lote,
            self.estado,
            self.fecha,
            self.fecha.year if self.fecha else None,
            self.mes,
            self.usuario,
            self.radicadas,
            self.no_radicadas,
            self.pendientes,
            float(self.valor),
            self.facturas_mr,
            self.total_mr,
            self.diferencia,
            self.comparacion,
            self.quedaron_en,
            self.como,
            None,
        ]


@dataclass
class Datos:
    """Lo que se sacó del consolidado, listo para escribir."""

    hecho: str = ""
    lotes: list[Lote] = field(default_factory=list)
    # (lote, radicado, factura, valor, fecha, factura como en Dinámica)
    facturas: list[tuple] = field(default_factory=list)
    # (lote, estado, fecha, factura, como en Dinámica, valor, lo que dice, certificado)
    pendientes: list[tuple] = field(default_factory=list)
    # (lote, radicado, factura, valor, nota, fecha)
    notas: list[tuple] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)

    def meses(self) -> list[str]:
        """Los meses con lotes, en orden. «Sin fecha» va al final."""
        vistos = {lote.mes for lote in self.lotes}
        return sorted(vistos - {SIN_FECHA}) + ([SIN_FECHA] if SIN_FECHA in vistos else [])

    def estados(self) -> list[str]:
        """Los estados que hay, en el orden de siempre."""
        vistos = {lote.estado for lote in self.lotes}
        return [e for e in ESTADOS if e in vistos]

    def valor(self) -> Decimal:
        return sum((lote.valor for lote in self.lotes), Decimal(0))

    def valor_pendiente(self) -> Decimal:
        return sum((_decimal(p[5]) for p in self.pendientes), Decimal(0))


def mes_de(fecha: datetime | None) -> str:
    """«2025-09». Va como texto para que ordene bien y no se confunda con una fecha."""
    return f"{fecha:%Y-%m}" if fecha else SIN_FECHA


def _decimal(valor: Any) -> Decimal:
    if valor is None or valor == "":
        return Decimal(0)
    return Decimal(str(valor))


def _entero(valor: Any) -> int:
    try:
        return int(valor or 0)
    except (TypeError, ValueError):
        return 0


def _clave(lote: Any) -> str:
    return str(lote if lote is not None else "").strip()


def _fecha(valor: Any) -> datetime | None:
    return valor if isinstance(valor, datetime) else None


def _numero(valor: Any) -> float | None:
    return float(valor) if isinstance(valor, int | float) and not isinstance(valor, bool) else None


def _dia(fecha: datetime | None) -> str:
    return f"{fecha:%d-%m-%Y}" if fecha else "sin fecha"


def _los_lotes(lotes: dict[str, int]) -> str:
    """«el lote 23852» o «los lotes 96119 y 96272»."""
    nombres = list(lotes)
    if len(nombres) == 1:
        return f"el lote {nombres[0]}"
    if len(nombres) > cons.MAX_LOTES_EN_UNA_CELDA:
        resto = len(nombres) - cons.MAX_LOTES_EN_UNA_CELDA
        nombres = [*nombres[: cons.MAX_LOTES_EN_UNA_CELDA], f"{resto} más"]
    return "los lotes " + ", ".join(nombres[:-1]) + " y " + nombres[-1]


def _para_la_celda(lotes: dict[str, int]) -> Any:
    """El lote donde quedaron radicadas las facturas: número si es uno solo."""
    if not lotes:
        return None
    if len(lotes) == 1:
        return cons._numero_de_lote(next(iter(lotes)))
    return "; ".join(lotes)


def _filas(libro, hoja: str, columnas: tuple[str, ...], obligatoria: bool = True) -> list[tuple]:
    """Las filas de una hoja del consolidado, con las columnas pedidas por su título.
    Se buscan por el título y no por la posición: así no se dañan si el consolidado
    gana una columna."""
    if hoja not in libro.sheetnames:
        if obligatoria:
            raise ConsolidadoIlegible(f"le falta la hoja «{hoja}»")
        return []
    filas = libro[hoja].iter_rows(values_only=True)
    encabezado = next(filas, None) or ()
    donde = {str(t).strip(): i for i, t in enumerate(encabezado) if t is not None}
    faltan = [c for c in columnas if c not in donde]
    if faltan:
        raise ConsolidadoIlegible(f"a la hoja «{hoja}» le falta la columna «{faltan[0]}»")
    indices = [donde[c] for c in columnas]
    return [tuple(f[i] if i < len(f) else None for i in indices) for f in filas]


def _cuando(dias: Any, fecha: datetime | None) -> str:
    """«el 08-10-2025, el mismo día»: cuándo quedó radicado el lote que coincide."""
    if not isinstance(dias, int) or isinstance(dias, bool):
        return f"el {_dia(fecha)}"
    if dias == 0:
        return f"el {_dia(fecha)}, el mismo día"
    cuantos = cons._tantos(abs(dias), "día", "días")
    return f"el {_dia(fecha)}, {cuantos} {'después' if dias > 0 else 'antes'}"


def leer_consolidado(ruta: Path) -> Datos:
    """Lee el consolidado y deja cada lote con su estado."""
    import openpyxl  # noqa: PLC0415

    try:
        libro = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
    except Exception as e:
        raise ConsolidadoIlegible(f"no se pudo abrir: {e}") from e
    try:
        return _leer(libro)
    finally:
        libro.close()


def _leer(libro) -> Datos:
    datos = Datos()
    if "LEEME" in libro.sheetnames:
        lineas = [f[0] for f in libro["LEEME"].iter_rows(max_row=3, values_only=True) if f]
        datos.hecho = next(
            (str(t) for t in lineas if isinstance(t, str) and t.startswith("Hecho el")), ""
        )

    # — Las facturas radicadas, y cuántas y cuánto suma cada lote —
    cuantas: dict[str, int] = defaultdict(int)
    suma: dict[str, Decimal] = defaultdict(Decimal)
    for lote, radicado, factura, valor, fecha, dinamica in _filas(
        libro,
        "FACTURAS RADICADAS",
        (
            "LOTE",
            "N. RADICADO",
            "N. FACTURA",
            "VALOR RADICADO",
            "FECHA RADICACIÓN",
            "FACTURA COMO EN DINÁMICA",
        ),
    ):
        if not _clave(lote) and not factura:
            continue
        datos.facturas.append(
            (lote, radicado, factura, valor, _fecha(fecha), dinamica or cons.factura_dgh(factura))
        )
        cuantas[_clave(lote)] += 1
        suma[_clave(lote)] += _decimal(valor)

    # — Las no radicadas de cada lote: cuántas quedaron en otro lote y en cuál —
    no_radicadas: dict[str, list[tuple]] = defaultdict(list)
    for lote, factura, valor, quedo, dice, certificado in _filas(
        libro,
        "NO RADICADAS",
        (
            "LOTE",
            "N. FACTURA",
            "VALOR",
            "¿QUEDÓ RADICADA EN OTRO LOTE?",
            "LO QUE DICE EL CERTIFICADO",
            "CERTIFICADO",
        ),
    ):
        if not _clave(lote):
            continue  # el renglón de «ningún certificado trae facturas no radicadas»
        en = RE_QUEDO_EN.findall(str(quedo or "")) if str(quedo or "").startswith("Sí") else []
        no_radicadas[_clave(lote)].append((factura, valor, en, dice, certificado))

    # — Lo que Mis Radicaciones dice de los lotes sin facturas radicadas —
    fecha_mr: dict[str, datetime | None] = {}
    for lote, fecha in _filas(
        libro, "SIN FACTURAS RADICADAS", ("LOTE", "FECHA EN MIS RADICACIONES"), obligatoria=False
    ):
        fecha_mr[_clave(lote)] = _fecha(fecha)

    # — El cruce de los lotes vacíos —
    cruce: dict[str, tuple] = {}
    for fila in _filas(
        libro,
        "CRUCE DE LOTES VACÍOS",
        (
            "LOTE VACÍO",
            "QUÉ SALIÓ DEL CRUCE",
            "LOTES RADICADOS CON ESA CANTIDAD Y ESE TOTAL",
            "LOTE QUE COINCIDE (EL MÁS CERCANO EN FECHA)",
            "RADICADO EL",
            "DÍAS ENTRE LOS DOS",
        ),
        obligatoria=False,
    ):
        cruce[_clave(fila[0])] = fila[1:]

    # — Las notas de ajuste —
    valor_notas: dict[str, Decimal] = defaultdict(Decimal)
    cuantas_notas: dict[str, int] = defaultdict(int)
    for lote, radicado, factura, valor, nota, fecha in _filas(
        libro,
        "NOTAS DE AJUSTE",
        ("LOTE", "N. RADICADO", "N. FACTURA", "VALOR RADICADO", "N. NOTA", "FECHA RADICACIÓN"),
        obligatoria=False,
    ):
        if not _clave(lote):
            continue
        datos.notas.append((lote, radicado, factura, valor, nota, _fecha(fecha)))
        valor_notas[_clave(lote)] += _decimal(valor)
        cuantas_notas[_clave(lote)] += 1

    # — Cada lote —
    estado_de: dict[str, str] = {}
    fecha_de: dict[str, datetime | None] = {}
    for (
        lote,
        que_es,
        fecha,
        n_no_radicadas,
        cuadra,
        no_cuadra,
        usuario,
        facturas_mr,
        total_mr,
        diferencia,
        certificado,
    ) in _filas(
        libro,
        "RESUMEN POR LOTE",
        (
            "LOTE",
            "QUÉ ES",
            "FECHA RADICACIÓN",
            "NO RADICADAS",
            "¿CUADRA?",
            "LO QUE NO CUADRA",
            "USUARIO QUE RADICÓ",
            "FACTURAS EN MIS RADICACIONES",
            "TOTAL FACTURADO EN MIS RADICACIONES",
            "LO DEL CERTIFICADO MENOS EL TOTAL FACTURADO",
            "CERTIFICADO",
        ),
    ):
        if lote is None and que_es is None:
            continue
        clave = _clave(lote)
        las_no = no_radicadas.get(clave, [])
        n_no = max(_entero(n_no_radicadas), len(las_no))
        en_otro: dict[str, int] = defaultdict(int)
        for _, _, en, _, _ in las_no:
            for otro in en[:1]:
                en_otro[otro] += 1
        pendientes = sum(1 for _, _, en, _, _ in las_no if not en)
        n_rad, valor = cuantas.get(clave, 0), suma.get(clave, Decimal(0))
        dia = _fecha(fecha) or fecha_mr.get(clave)
        n_mr, t_mr = (_entero(facturas_mr) if facturas_mr is not None else None), _numero(total_mr)
        dice_mr = (
            f"En Mis Radicaciones el lote dice {cons._tantos(n_mr or 0, 'factura', 'facturas')}"
            f" y {cons._pesos(_decimal(t_mr))}"
            if n_mr is not None and t_mr is not None
            else "Mis Radicaciones no dice cuántas facturas ni cuánto"
        )
        quedaron: Any = None

        if str(cuadra or "").strip().upper() == "NO" or que_es == "No se leyó":
            estado = E_REVISAR
            como = f"No cuadra o no se leyó: {no_cuadra or 'sin detalle'}."
        elif que_es == "Notas de ajuste":
            estado = E_NOTAS  # sus filas son notas: no están en FACTURAS RADICADAS
            como = (
                f"Certificado de notas de ajuste: "
                f"{cons._tantos(cuantas_notas.get(clave, 0), 'nota', 'notas')} por "
                f"{cons._pesos(valor_notas.get(clave, Decimal(0)))}. No son facturas radicadas."
            )
        elif que_es == "Vacío":
            salio, coinciden, el_que, radicado_el, dias = cruce.get(clave, (None,) * 5)
            if salio == cons.CRUCE_UNO:
                estado = E_VACIO_REPETIDO
                quedaron = el_que
                como = (
                    f"Certificado vacío. {dice_mr}: lo mismo que el lote {el_que}, que quedó "
                    f"radicado {_cuando(dias, _fecha(radicado_el))}. Es una coincidencia de "
                    "cantidad y total; el portal no lo dice."
                )
            elif salio == cons.CRUCE_VARIOS:
                estado = E_VACIO_VARIOS
                como = (
                    f"Certificado vacío. {dice_mr}, y eso coincide con "
                    f"{cons._tantos(_entero(coinciden), 'lote radicado', 'lotes radicados')} "
                    f"(el más cercano en fecha, el {el_que}): no se puede saber con cuál."
                )
            else:
                estado = E_VACIO_SIN
                como = "Certificado vacío. " + (
                    "No se pudo cruzar: falta lo que Mis Radicaciones dice del lote."
                    if salio == cons.CRUCE_SIN_DATOS
                    else f"{dice_mr}, y ningún lote radicado tiene esas dos cifras."
                )
        elif que_es == "Todas no radicadas":
            quedaron = _para_la_celda(en_otro)
            trae = (
                f"El certificado trae sus {cons._tantos(n_no, 'factura', 'facturas')} como "
                "NO RADICADAS. "
            )
            if pendientes == 0 and las_no:
                estado = E_EN_OTRO
                como = trae + f"Todas quedaron radicadas en {_los_lotes(en_otro)}."
            else:
                estado = E_SIN_RADICAR
                como = trae + (
                    "Ninguna está radicada en otro lote"
                    if not en_otro
                    else f"{cons._miles(pendientes)} no están radicadas en ningún lote"
                )
                como += " (hoja PENDIENTES)."
        elif n_no:
            estado = E_PARTE
            quedaron = _para_la_celda(en_otro)
            como = (
                f"El certificado trae {cons._tantos(n_rad, 'radicada', 'radicadas')} y "
                f"{cons._miles(n_no)} como NO {'RADICADA' if n_no == 1 else 'RADICADAS'}. "
            )
            if pendientes == 0 and n_no == 1:
                como += f"Esa quedó radicada en {_los_lotes(en_otro)}."
            elif pendientes == 0:
                como += f"De esas, todas quedaron radicadas en {_los_lotes(en_otro)}."
            elif n_no == 1:
                como += "Esa no está radicada en ningún lote (hoja PENDIENTES)."
            elif en_otro:
                como += (
                    f"De esas, {cons._miles(n_no - pendientes)} quedaron radicadas en "
                    f"{_los_lotes(en_otro)} y {cons._miles(pendientes)} no están radicadas en "
                    "ningún lote (hoja PENDIENTES)."
                )
            else:
                como += "Ninguna de esas está radicada en otro lote (hoja PENDIENTES)."
        else:
            estado = E_RADICADO
            como = (
                f"El certificado trae sus {cons._tantos(n_rad, 'factura', 'facturas')} como "
                "radicadas."
            )

        estado_de[clave], fecha_de[clave] = estado, dia
        datos.lotes.append(
            Lote(
                lote=lote if clave else "(sin número)",
                estado=estado,
                fecha=dia,
                usuario=str(usuario or "").strip() or "(no dice)",
                radicadas=n_rad,
                no_radicadas=n_no,
                pendientes=pendientes,
                valor=valor,
                facturas_mr=n_mr,
                total_mr=t_mr,
                diferencia=_numero(diferencia),
                quedaron_en=quedaron,
                como=como,
                certificado=str(certificado or "").strip(),
            )
        )

    datos.lotes.sort(key=lambda x: (x.fecha or datetime.max, cons._orden_de_lote(_clave(x.lote))))

    # — Las pendientes: no radicadas que no están radicadas en ningún lote —
    for clave, las_no in no_radicadas.items():
        for factura, valor, en, dice, certificado in las_no:
            if en:
                continue
            datos.pendientes.append(
                (
                    cons._numero_de_lote(clave),
                    estado_de.get(clave, ""),
                    fecha_de.get(clave),
                    factura,
                    cons.factura_dgh(str(factura or "")),
                    valor,
                    dice,
                    str(certificado or "").strip(),
                )
            )
    datos.pendientes.sort(
        key=lambda p: (p[2] or datetime.max, cons._orden_de_lote(_clave(p[0])), str(p[3]))
    )

    # — Lo que no cuadra entre las hojas del consolidado —
    en_lotes = {_clave(x.lote) for x in datos.lotes}
    sueltas = sorted({c for c in cuantas if c not in en_lotes})
    if sueltas:
        datos.avisos.append(
            f"Hay facturas radicadas de {cons._tantos(len(sueltas), 'lote', 'lotes')} que no "
            f"está(n) en RESUMEN POR LOTE: {', '.join(sueltas[:10])}."
        )
    return datos


# ─────────────────────────────── El Excel ───────────────────────────────


def _letra(col: int) -> str:
    from openpyxl.utils import get_column_letter  # noqa: PLC0415

    return get_column_letter(col)


def _rango(hoja: str, col: int, n: int) -> str:
    """LOTES!$B$2:$B$7672: una columna de datos entera, sin el encabezado."""
    c = _letra(col)
    return f"{hoja}!${c}$2:${c}${max(n, 1) + 1}"


class _Estilos:
    """Los estilos del libro. Todo en Arial."""

    def __init__(self) -> None:
        from openpyxl.styles import Alignment, Border, Font, PatternFill, Side  # noqa: PLC0415

        self.Alignment, self.Font, self.PatternFill = Alignment, Font, PatternFill
        linea = Side(style="thin", color=GRIS_LINEA)
        self.borde = Border(left=linea, right=linea, top=linea, bottom=linea)
        self.raya_abajo = Border(bottom=Side(style="medium", color=AZUL_OSCURO))
        self.raya_arriba = Border(top=Side(style="thin", color=TINTA))
        self.normal = Font(name=LETRA, size=10, color=TINTA)
        self.negrita = Font(name=LETRA, size=10, bold=True, color=TINTA)
        self.gris = Font(name=LETRA, size=9, color=GRIS_TEXTO)
        self.blanca = Font(name=LETRA, size=10, bold=True, color="FFFFFF")
        self.titulo = Font(name=LETRA, size=16, bold=True, color="FFFFFF")
        self.seccion = Font(name=LETRA, size=11, bold=True, color=AZUL_OSCURO)
        self.rotulo = Font(name=LETRA, size=9, bold=True, color=GRIS_TEXTO)
        self.cifra = Font(name=LETRA, size=18, bold=True, color=AZUL_OSCURO)
        self.enlace = Font(name=LETRA, size=10, underline="single", color="0563C1")
        self.fondo_titulo = PatternFill("solid", fgColor=AZUL_OSCURO)
        self.fondo_suave = PatternFill("solid", fgColor=GRIS_FONDO)
        self.fondo_azul = PatternFill("solid", fgColor=AZUL_SUAVE)
        self.fondo_aviso = PatternFill("solid", fgColor=AMARILLO)
        self.centro = Alignment(horizontal="center", vertical="center", wrap_text=True)
        self.izquierda = Alignment(horizontal="left", vertical="center", wrap_text=True)
        self.derecha = Alignment(horizontal="right", vertical="center")
        self.arriba = Alignment(horizontal="left", vertical="top", wrap_text=True)


def _alto(texto: str, ancho: float, renglon: float = 13.5) -> float:
    """El alto de un renglón para que quepa un texto en una celda de ese ancho. Excel no
    ajusta solo el alto de las celdas combinadas."""
    lineas = max(1, math.ceil(len(texto) / max(ancho * 0.95, 1)))
    return renglon * lineas + 4


def _encabezado(hoja, titulos: list[str], anchos: list[int], e: _Estilos) -> None:
    hoja.append(titulos)
    for celda in hoja[1]:
        celda.font, celda.fill, celda.alignment = e.blanca, e.fondo_titulo, e.centro
    for i, ancho in enumerate(anchos, 1):
        hoja.column_dimensions[_letra(i)].width = ancho
    hoja.row_dimensions[1].height = 42


def _enlazar(celda, archivo: str, e: _Estilos, por_formula: bool) -> None:
    """El enlace al PDF, relativo a la carpeta del Excel."""
    if not archivo:
        return
    if por_formula:
        ruta = archivo.replace('"', '""')
        celda.value = f'=HYPERLINK("{ruta}","{ruta}")'
    else:
        celda.value = archivo
        celda.hyperlink = archivo.replace("\\", "/")
    celda.font = e.enlace


def _como_tabla(hoja, nombre: str, columnas: int, filas: int) -> None:
    """La deja como tabla de Excel, con su nombre: así se filtra y ordena con un clic, y
    Power BI y Power Query la encuentran por el nombre."""
    from openpyxl.worksheet.table import Table, TableStyleInfo  # noqa: PLC0415

    tabla = Table(displayName=nombre, ref=f"A1:{_letra(columnas)}{max(filas, 1) + 1}")
    tabla.tableStyleInfo = TableStyleInfo(
        name="TableStyleMedium2",
        showFirstColumn=False,
        showLastColumn=False,
        showRowStripes=True,
        showColumnStripes=False,
    )
    hoja.add_table(tabla)


def _nota(hoja, celda: str, texto: str) -> None:
    from openpyxl.comments import Comment  # noqa: PLC0415

    nota = Comment(texto, "Resumen de certificados")
    nota.width, nota.height = 320, 110
    hoja[celda].comment = nota


def _hoja_lotes(libro, datos: Datos, e: _Estilos) -> None:
    hoja = libro.create_sheet(HOJA_LOTES)
    _encabezado(hoja, COLUMNAS_LOTES, ANCHOS_LOTES, e)
    por_formula = len(datos.lotes) > cons.MAX_ENLACES_POR_HOJA
    n = 1
    for lote in datos.lotes:
        n += 1
        hoja.append(lote.fila())
        hoja.cell(row=n, column=3).number_format = FORMATO_FECHA
        for col in (7, 8, 9, 11):
            hoja.cell(row=n, column=col).number_format = FORMATO_ENTERO
        for col in (10, 12, 13):
            hoja.cell(row=n, column=col).number_format = FORMATO_PESOS
        _enlazar(hoja.cell(row=n, column=17), lote.certificado, e, por_formula)
    if not datos.lotes:
        hoja.append([None, "El consolidado no trae ningún lote.", *[None] * 15])
    hoja.freeze_panes = "C2"
    _como_tabla(hoja, "Lotes", len(COLUMNAS_LOTES), len(datos.lotes))
    _nota(
        hoja,
        "C1",
        "La fecha de radicación que trae el certificado. Si el certificado no la trae "
        "(lotes vacíos y lotes con todas sus facturas como NO RADICADAS), la fecha con que "
        "el lote sale en Mis Radicaciones.",
    )
    _nota(
        hoja,
        "I1",
        "De las facturas NO RADICADAS de este lote, cuántas no están radicadas en ningún "
        "otro lote. Están una por una en la hoja PENDIENTES.",
    )
    _nota(
        hoja,
        "M1",
        "Lo que suma el certificado (radicadas y no radicadas) menos el «Total Facturado» "
        "que Mis Radicaciones muestra de ese lote. En cero, cuadran. En blanco, no hay qué "
        "comparar (lotes vacíos y de notas).",
    )
    _nota(
        hoja,
        "O1",
        "En los lotes vacíos, el lote radicado que tiene su misma cantidad de facturas y "
        "su mismo total. En los demás, el lote donde quedaron radicadas sus facturas NO "
        "RADICADAS.",
    )


def _hoja_facturas(libro, datos: Datos, e: _Estilos) -> None:
    hoja = libro.create_sheet(HOJA_FACTURAS)
    _encabezado(hoja, COLUMNAS_FACTURAS, ANCHOS_FACTURAS, e)
    n = 1
    for lote, radicado, factura, valor, fecha, dinamica in datos.facturas:
        n += 1
        hoja.append([lote, radicado, factura, valor, fecha, mes_de(fecha), dinamica])
        hoja.cell(row=n, column=4).number_format = FORMATO_PESOS
        hoja.cell(row=n, column=5).number_format = FORMATO_FECHA
    if not datos.facturas:
        hoja.append([None] * 6 + ["El consolidado no trae facturas radicadas."])
    hoja.freeze_panes = "A2"
    _como_tabla(hoja, "Facturas", len(COLUMNAS_FACTURAS), len(datos.facturas))


def _hoja_pendientes(libro, datos: Datos, e: _Estilos) -> None:
    hoja = libro.create_sheet(HOJA_PENDIENTES)
    _encabezado(hoja, COLUMNAS_PENDIENTES, ANCHOS_PENDIENTES, e)
    por_formula = len(datos.pendientes) > cons.MAX_ENLACES_POR_HOJA
    n = 1
    for lote, estado, fecha, factura, dinamica, valor, dice, certificado in datos.pendientes:
        n += 1
        hoja.append([lote, estado, fecha, factura, dinamica, valor, cons._para_celda(dice), None])
        hoja.cell(row=n, column=3).number_format = FORMATO_FECHA
        hoja.cell(row=n, column=6).number_format = FORMATO_PESOS
        _enlazar(hoja.cell(row=n, column=8), certificado, e, por_formula)
    if not datos.pendientes:
        ninguna = "Ninguna: todas las facturas NO RADICADAS quedaron radicadas en otro lote."
        hoja.append([None] * 6 + [ninguna, None])
    hoja.freeze_panes = "A2"
    _como_tabla(hoja, "Pendientes", len(COLUMNAS_PENDIENTES), len(datos.pendientes))
    _nota(
        hoja,
        "D1",
        "Facturas que el certificado de su lote trae como NO RADICADAS y que no salen "
        "radicadas en ningún otro certificado leído.",
    )


def por_mes(datos: Datos) -> list[tuple[str, int, int, Decimal, int]]:
    """Por cada mes: lotes, facturas radicadas, valor radicado y facturas sin radicar. Es
    lo que la tabla dinámica muestra al abrir."""
    cuenta: dict[str, list] = {m: [0, 0, Decimal(0), 0] for m in datos.meses()}
    for lote in datos.lotes:
        c = cuenta[lote.mes]
        c[0] += 1
        c[1] += lote.radicadas
        c[2] += lote.valor
        c[3] += lote.pendientes
    return [(m, *c) for m, c in cuenta.items()]


def _hoja_dinamica(libro, datos: Datos, e: _Estilos) -> None:
    """La tabla dinámica sobre la hoja LOTES. Las celdas van escritas con lo mismo que
    Excel calcula al abrir, para que se vean aunque el programa no la actualice."""
    from openpyxl.pivot.cache import (  # noqa: PLC0415
        CacheDefinition,
        CacheField,
        CacheSource,
        SharedItems,
        WorksheetSource,
    )
    from openpyxl.pivot.table import (  # noqa: PLC0415
        DataField,
        FieldItem,
        Index,
        Location,
        PageField,
        PivotField,
        PivotTableStyle,
        RowColField,
        RowColItem,
        TableDefinition,
    )
    from openpyxl.xml.constants import REL_NS  # noqa: PLC0415

    hoja = libro.create_sheet(HOJA_DINAMICA)
    anchos = [30, 16, 26, 28, 30]
    for i, ancho in enumerate(anchos, 1):
        hoja.column_dimensions[_letra(i)].width = ancho
    hoja.merge_cells("A1:E1")
    hoja["A1"] = "TABLA DINÁMICA DE LOS LOTES"
    hoja["A1"].font, hoja["A1"].fill = e.titulo, e.fondo_titulo
    hoja["A1"].alignment = e.izquierda
    hoja.row_dimensions[1].height = 30
    for col in range(2, 6):
        hoja.cell(row=1, column=col).fill = e.fondo_titulo
    ayuda = (
        "Es una tabla dinámica de Excel hecha con la hoja LOTES. Haga clic dentro de ella "
        "y Excel muestra a la derecha la lista de campos, para moverlos. Arriba se filtra "
        "por el estado del lote o por el usuario que radicó. Si Excel abre el archivo en "
        "«Vista protegida», pulse «Habilitar edición» para poder usarla."
    )
    hoja.merge_cells("A2:E2")
    hoja["A2"] = ayuda
    hoja["A2"].font, hoja["A2"].alignment = e.gris, e.arriba
    hoja.row_dimensions[2].height = _alto(ayuda, sum(anchos), 12.5)

    campos = COLUMNAS_LOTES[:CAMPOS_DE_LA_DINAMICA]
    de_fila = campos.index(FILA_DE_LA_DINAMICA)
    de_filtro = [campos.index(c) for c in FILTROS_DE_LA_DINAMICA]
    de_valor = {campos.index(col) for _, col, _, _ in VALORES_DE_LA_DINAMICA}
    filas_de_lotes = max(len(datos.lotes), 1)

    # — Las celdas, como las deja Excel —
    fila = 4
    for nombre in FILTROS_DE_LA_DINAMICA:
        hoja.cell(row=fila, column=1, value=nombre).font = e.negrita
        hoja.cell(row=fila, column=2, value="(Todas)").font = e.normal
        fila += 1
    arriba = fila + 1
    hoja.cell(row=arriba, column=1, value=FILA_DE_LA_DINAMICA).font = e.negrita
    for i, (nombre, _, _, _) in enumerate(VALORES_DE_LA_DINAMICA, start=2):
        celda = hoja.cell(row=arriba, column=i, value=nombre)
        celda.font, celda.alignment = e.negrita, e.Alignment(horizontal="right")
    meses = por_mes(datos)
    fila = arriba
    for mes, lotes, facturas, valor, pendientes in meses:
        fila += 1
        hoja.cell(row=fila, column=1, value=mes).font = e.normal
        for col, numero in enumerate((lotes, facturas, float(valor), pendientes), start=2):
            hoja.cell(row=fila, column=col, value=numero).font = e.normal
    fila += 1
    totales = (
        len(datos.lotes),
        sum(x.radicadas for x in datos.lotes),
        float(datos.valor()),
        sum(x.pendientes for x in datos.lotes),
    )
    hoja.cell(row=fila, column=1, value="Total general").font = e.negrita
    for col, numero in enumerate(totales, start=2):
        hoja.cell(row=fila, column=col, value=numero).font = e.negrita
    for r in range(arriba + 1, fila + 1):
        for col, (_, _, _, formato) in enumerate(VALORES_DE_LA_DINAMICA, start=2):
            hoja.cell(row=r, column=col).number_format = (
                "#,##0.00" if formato == 4 else FORMATO_ENTERO
            )

    # — La tabla dinámica —
    cache = CacheDefinition(
        refreshOnLoad=True,
        saveData=False,
        createdVersion=3,
        refreshedVersion=3,
        minRefreshableVersion=3,
        cacheSource=CacheSource(
            type="worksheet",
            worksheetSource=WorksheetSource(
                ref=f"A1:{_letra(len(campos))}{filas_de_lotes + 1}", sheet=HOJA_LOTES
            ),
        ),
        cacheFields=[CacheField(name=c, numFmtId=0, sharedItems=SharedItems()) for c in campos],
    )
    sin_elegir = [FieldItem(t="default")]
    del_libro = []
    for i in range(len(campos)):
        if i == de_fila:
            campo = PivotField(
                axis="axisRow", showAll=False, sortType="ascending", items=sin_elegir
            )
        elif i in de_filtro:
            campo = PivotField(axis="axisPage", showAll=False, items=sin_elegir)
        else:
            campo = PivotField(showAll=False, dataField=True if i in de_valor else None)
        del_libro.append(campo)
    n_valores = len(VALORES_DE_LA_DINAMICA)
    tabla = TableDefinition(
        name="LotesPorMes",
        cacheId=1,
        dataCaption="Valores",
        grandTotalCaption="Total general",
        rowHeaderCaption=FILA_DE_LA_DINAMICA,
        updatedVersion=3,
        minRefreshableVersion=3,
        createdVersion=3,
        useAutoFormatting=True,
        itemPrintTitles=True,
        indent=0,
        outline=True,
        outlineData=True,
        multipleFieldFilters=False,
        applyWidthHeightFormats=True,
        location=Location(
            ref=f"A{arriba}:{_letra(1 + n_valores)}{fila}",
            firstHeaderRow=0,
            firstDataRow=1,
            firstDataCol=1,
            rowPageCount=len(de_filtro),
            colPageCount=1,
        ),
        pivotFields=del_libro,
        rowFields=[RowColField(x=de_fila)],
        colFields=[RowColField(x=-2)],
        colItems=[RowColItem(i=i, x=[Index(v=i)] if i else [Index()]) for i in range(n_valores)],
        pageFields=[PageField(fld=i, hier=-1) for i in de_filtro],
        dataFields=[
            DataField(
                name=nombre,
                fld=campos.index(col),
                subtotal=operacion,
                baseField=0,
                baseItem=0,
                numFmtId=formato,
            )
            for nombre, col, operacion, formato in VALORES_DE_LA_DINAMICA
        ],
        pivotTableStyleInfo=PivotTableStyle(
            name="PivotStyleMedium2",
            showRowHeaders=True,
            showColHeaders=True,
            showRowStripes=False,
            showColStripes=False,
            showLastColumn=True,
        ),
    )
    tabla.cache = cache
    # openpyxl le pone a la tabla dinámica un «r:id» que el formato de Excel no admite
    # ahí. Se quita al escribirla.
    como_la_escribe = tabla.to_tree

    def sin_el_r_id():
        arbol = como_la_escribe()
        arbol.attrib.pop(f"{{{REL_NS}}}id", None)
        return arbol

    tabla.to_tree = sin_el_r_id
    hoja._pivots.append(tabla)
    hoja.freeze_panes = f"A{arriba + 1}"


def _hoja_resumen(libro, datos: Datos, e: _Estilos) -> dict[str, Any]:
    """La hoja RESUMEN. Devuelve cuánto da cada fórmula (celda → valor), para dejarlo
    guardado en el archivo."""
    from openpyxl.chart import BarChart, Reference  # noqa: PLC0415
    from openpyxl.chart.data_source import NumFmt  # noqa: PLC0415
    from openpyxl.chart.layout import Layout, ManualLayout  # noqa: PLC0415
    from openpyxl.chart.shapes import GraphicalProperties  # noqa: PLC0415
    from openpyxl.chart.text import RichText, Text  # noqa: PLC0415
    from openpyxl.chart.title import Title  # noqa: PLC0415
    from openpyxl.drawing.line import LineProperties  # noqa: PLC0415
    from openpyxl.drawing.text import (  # noqa: PLC0415
        CharacterProperties,
        Paragraph,
        ParagraphProperties,
        RegularTextRun,
        RichTextProperties,
    )
    from openpyxl.drawing.text import Font as LetraDeGrafica  # noqa: PLC0415
    from openpyxl.worksheet.properties import PageSetupProperties  # noqa: PLC0415

    hoja = libro.create_sheet(HOJA_RESUMEN)
    anchos = [34, 14, 18, 26, 16, 22, 22, 22]
    for i, ancho in enumerate(anchos, 1):
        hoja.column_dimensions[_letra(i)].width = ancho
    hoja.sheet_view.showGridLines = False
    n_lotes, n_fact, n_pend = len(datos.lotes), len(datos.facturas), len(datos.pendientes)
    valores: dict[str, Any] = {}

    def de_lotes(col: int) -> str:
        return _rango(HOJA_LOTES, col, n_lotes)

    def de_facturas(col: int) -> str:
        return _rango(HOJA_FACTURAS, col, n_fact)

    def de_pendientes(col: int) -> str:
        return _rango(HOJA_PENDIENTES, col, n_pend)

    def formula(celda, texto: str, da: Any):
        """Escribe la fórmula y anota cuánto da."""
        celda.value = texto
        valores[celda.coordinate] = da
        return celda

    def combinar(fila: int, de: int, a: int, valor: Any, letra, alineacion=None, fondo=None):
        if a > de:
            hoja.merge_cells(start_row=fila, start_column=de, end_row=fila, end_column=a)
        celda = hoja.cell(row=fila, column=de, value=valor)
        celda.font, celda.alignment = letra, alineacion or e.izquierda
        if fondo is not None:
            for col in range(de, a + 1):
                hoja.cell(row=fila, column=col).fill = fondo
        return celda

    def seccion(fila: int, texto: str) -> None:
        combinar(fila, 1, 8, texto, e.seccion)
        for col in range(1, 9):
            hoja.cell(row=fila, column=col).border = e.raya_abajo
        hoja.row_dimensions[fila].height = 22

    def titulos(fila: int, textos: dict[int, str], hasta: dict[int, int] | None = None) -> None:
        for col, texto in textos.items():
            fin = (hasta or {}).get(col, col)
            if fin > col:
                hoja.merge_cells(start_row=fila, start_column=col, end_row=fila, end_column=fin)
            for c in range(col, fin + 1):
                celda = hoja.cell(row=fila, column=c)
                celda.font, celda.fill, celda.alignment = e.blanca, e.fondo_titulo, e.centro
            hoja.cell(row=fila, column=col, value=texto)
        hoja.row_dimensions[fila].height = 30

    def numero(fila: int, col: int, texto: str, da: Any, formato: str, letra=None):
        celda = formula(hoja.cell(row=fila, column=col), texto, da)
        celda.font, celda.number_format, celda.alignment = letra or e.normal, formato, e.derecha
        return celda

    # — Las cuentas, hechas aquí. Son lo que cada fórmula debe dar —
    con_numero = sum(1 for f in datos.facturas if f[2] not in (None, ""))
    valor_facturas = sum((_decimal(f[3]) for f in datos.facturas), Decimal(0))
    fechas = [f[4] for f in datos.facturas if f[4]]
    radicadas = sum(x.radicadas for x in datos.lotes)
    pendientes = sum(x.pendientes for x in datos.lotes)
    valor_lotes, valor_pendiente = datos.valor(), datos.valor_pendiente()
    por_estado: dict[str, list] = {estado: [0, 0, Decimal(0), 0] for estado in datos.estados()}
    for x in datos.lotes:
        cuenta = por_estado[x.estado]
        cuenta[0] += 1
        cuenta[1] += x.radicadas
        cuenta[2] += x.valor
        cuenta[3] += x.pendientes

    # — El título —
    combinar(
        1,
        1,
        8,
        "NUEVA EPS · CERTIFICADOS DE RADICACIÓN (FACTRAMED)",
        e.titulo,
        None,
        e.fondo_titulo,
    )
    hoja.row_dimensions[1].height = 32
    de_donde = "Resumen del consolidado de certificados. " + (
        datos.hecho or "No dice cuándo se hizo."
    )
    combinar(2, 1, 8, de_donde, e.gris)
    hoja.row_dimensions[3].height = 8

    # — Las cuatro cifras —
    cifras = [
        (1, "FACTURAS RADICADAS", f"=COUNTA({de_facturas(3)})", con_numero, FORMATO_ENTERO, None),
        (3, "VALOR RADICADO", f"=SUM({de_facturas(4)})", valor_facturas, FORMATO_PESOS, None),
        (
            5,
            "LOTES (CERTIFICADOS) LEÍDOS",
            f"=COUNTA({de_lotes(1)})",
            n_lotes,
            FORMATO_ENTERO,
            None,
        ),
        (
            7,
            "FACTURAS SIN RADICAR EN NINGÚN LOTE",
            f"=SUM({de_lotes(9)})",
            pendientes,
            FORMATO_ENTERO,
            e.fondo_aviso,
        ),
    ]
    for col, rotulo, texto, da, formato, fondo in cifras:
        fondo = fondo or e.fondo_suave
        combinar(4, col, col + 1, rotulo, e.rotulo, e.centro, fondo)
        celda = formula(combinar(5, col, col + 1, None, e.cifra, e.centro, fondo), texto, da)
        celda.number_format = formato
        for c in (col, col + 1):
            hoja.cell(row=6, column=c).fill = fondo
    hoja.row_dimensions[4].height = 20
    hoja.row_dimensions[5].height = 34
    hoja.row_dimensions[6].height = 18
    al_pie = [
        (
            1,
            2,
            f'=COUNTIFS({de_lotes(7)},">0")',
            sum(1 for x in datos.lotes if x.radicadas > 0),
            '"en "#,##0" lotes"',
        ),
        (3, 4, "lo que suman los certificados", None, None),
        (5, 5, f"=MIN({de_facturas(5)})", min(fechas, default=0), '"del "dd/mm/yyyy'),
        (6, 6, f"=MAX({de_facturas(5)})", max(fechas, default=0), '"al "dd/mm/yyyy'),
        (7, 8, f"=SUM({de_pendientes(6)})", valor_pendiente, '"por $ "#,##0.00'),
    ]
    for de, a, texto, da, formato in al_pie:
        celda = combinar(6, de, a, None, e.gris, e.centro)
        if formato:
            formula(celda, texto, da).number_format = formato
        else:
            celda.value = texto
    hoja.cell(row=6, column=5).alignment = e.Alignment(horizontal="right", vertical="center")
    hoja.cell(row=6, column=6).alignment = e.Alignment(horizontal="left", vertical="center")

    # — Qué pasó con cada lote —
    fila = 8
    seccion(fila, "QUÉ PASÓ CON CADA LOTE")
    fila += 1
    titulos(
        fila,
        {
            1: "Estado del lote",
            2: "Lotes",
            3: "Facturas radicadas",
            4: "Valor radicado",
            5: "Sin radicar en ningún lote",
            6: "Qué quiere decir",
        },
        {6: 8},
    )
    primera = fila + 1
    for estado, (cuantos, facturas, valor, sin_radicar) in por_estado.items():
        fila += 1
        combinar(fila, 1, 1, estado, e.negrita)
        es_el_estado = f"{de_lotes(2)},$A{fila}"
        numero(fila, 2, f"=COUNTIFS({es_el_estado})", cuantos, FORMATO_ENTERO)
        numero(fila, 3, f"=SUMIFS({de_lotes(7)},{es_el_estado})", facturas, FORMATO_ENTERO)
        numero(fila, 4, f"=SUMIFS({de_lotes(10)},{es_el_estado})", valor, FORMATO_PESOS)
        numero(fila, 5, f"=SUMIFS({de_lotes(9)},{es_el_estado})", sin_radicar, FORMATO_ENTERO)
        texto = QUE_QUIERE_DECIR[estado]
        combinar(fila, 6, 8, texto, e.gris)
        hoja.row_dimensions[fila].height = max(18, _alto(texto, sum(anchos[5:8]), 12.5))
        for col in range(1, 9):
            hoja.cell(row=fila, column=col).border = e.borde
    ultima = fila
    fila += 1
    combinar(fila, 1, 1, "TOTAL", e.negrita)
    totales = (
        (2, n_lotes, FORMATO_ENTERO),
        (3, radicadas, FORMATO_ENTERO),
        (4, valor_lotes, FORMATO_PESOS),
        (5, pendientes, FORMATO_ENTERO),
    )
    for col, da, formato in totales:
        c = _letra(col)
        numero(fila, col, f"=SUM({c}{primera}:{c}{max(ultima, primera)})", da, formato, e.negrita)
    cuadran = (
        radicadas == con_numero
        and round(valor_lotes - valor_facturas, 2) == 0
        and pendientes == sum(1 for p in datos.pendientes if p[3] not in (None, ""))
    )
    formula(
        combinar(fila, 6, 8, None, e.gris),
        f"=IF(AND(SUM({de_lotes(7)})=COUNTA({de_facturas(3)}),"
        f"ROUND(SUM({de_lotes(10)})-SUM({de_facturas(4)}),2)=0,"
        f'SUM({de_lotes(9)})=COUNTA({de_pendientes(4)})),"{SI_CUADRAN}","{NO_CUADRAN}")',
        SI_CUADRAN if cuadran else NO_CUADRAN,
    )
    for col in range(1, 9):
        hoja.cell(row=fila, column=col).border = e.raya_arriba
    hoja.row_dimensions[fila].height = 18

    # — Por mes —
    fila += 2
    seccion(fila, "POR MES (SEGÚN LA FECHA DEL LOTE)")
    fila += 1
    arriba_mes = fila
    titulos(fila, {1: "Mes", 2: "Lotes", 3: "Facturas radicadas", 4: "Valor radicado"})
    meses = por_mes(datos)
    primera = fila + 1
    for mes, cuantos, facturas, valor, _ in meses:
        fila += 1
        combinar(fila, 1, 1, mes, e.negrita)
        # Con SUMAPRODUCTO y no con CONTAR.SI: «2025-09» parece una fecha, y CONTAR.SI
        # la convertiría antes de comparar.
        es_el_mes = f"({de_lotes(5)}=$A{fila})"
        numero(fila, 2, f"=SUMPRODUCT(--{es_el_mes})", cuantos, FORMATO_ENTERO)
        numero(fila, 3, f"=SUMPRODUCT({es_el_mes}*{de_lotes(7)})", facturas, FORMATO_ENTERO)
        numero(fila, 4, f"=SUMPRODUCT({es_el_mes}*{de_lotes(10)})", valor, FORMATO_PESOS)
        for col in range(1, 5):
            hoja.cell(row=fila, column=col).border = e.borde
    ultima = fila
    fila += 1
    combinar(fila, 1, 1, "TOTAL", e.negrita)
    for col, da, formato in totales[:3]:
        c = _letra(col)
        numero(fila, col, f"=SUM({c}{primera}:{c}{max(ultima, primera)})", da, formato, e.negrita)
    for col in range(1, 5):
        hoja.cell(row=fila, column=col).border = e.raya_arriba

    if meses:
        gris = CharacterProperties(
            sz=900, solidFill=GRIS_TEXTO, latin=LetraDeGrafica(typeface=LETRA)
        )

        def de_gris(giro: int | None = None) -> RichText:
            return RichText(
                bodyPr=RichTextProperties(rot=giro, vert="horz") if giro else None,
                p=[
                    Paragraph(
                        pPr=ParagraphProperties(defRPr=gris), endParaRPr=CharacterProperties()
                    )
                ],
            )

        negra = CharacterProperties(
            sz=1100, b=True, solidFill=TINTA, latin=LetraDeGrafica(typeface=LETRA)
        )
        grafica = BarChart()
        grafica.type, grafica.grouping = "col", "clustered"
        grafica.add_data(
            Reference(hoja, min_col=4, min_row=arriba_mes, max_row=ultima), titles_from_data=True
        )
        grafica.set_categories(Reference(hoja, min_col=1, min_row=primera, max_row=ultima))
        grafica.legend = None  # una sola serie: el título ya dice qué es
        grafica.gapWidth = 70
        grafica.roundedCorners = False
        serie = grafica.series[0]
        serie.graphicalProperties = GraphicalProperties(solidFill=AZUL)
        serie.graphicalProperties.line = LineProperties(noFill=True)
        grafica.title = Title(
            tx=Text(
                rich=RichText(
                    p=[
                        Paragraph(
                            pPr=ParagraphProperties(defRPr=negra),
                            r=[
                                RegularTextRun(
                                    rPr=negra, t="Valor radicado por mes (millones de pesos)"
                                )
                            ],
                        )
                    ]
                )
            ),
            overlay=False,
        )
        # Las dos comas del final dividen entre un millón: el eje va en millones.
        grafica.y_axis.numFmt = NumFmt(formatCode="#,##0,,", sourceLinked=False)
        grafica.y_axis.majorGridlines.spPr = GraphicalProperties(
            ln=LineProperties(solidFill=GRIS_REJILLA, w=9525)
        )
        grafica.y_axis.delete = False
        grafica.x_axis.delete = False
        grafica.y_axis.title = None
        grafica.x_axis.title = None
        grafica.y_axis.txPr = de_gris()
        grafica.x_axis.txPr = de_gris(-2_700_000)  # inclinados 45°: derechos no caben
        grafica.y_axis.spPr = GraphicalProperties(ln=LineProperties(noFill=True))
        grafica.x_axis.spPr = GraphicalProperties(ln=LineProperties(solidFill="C2C2C2", w=9525))
        grafica.x_axis.majorTickMark = "none"
        grafica.y_axis.majorTickMark = "none"
        grafica.graphical_properties = GraphicalProperties(
            solidFill="FFFFFF", ln=LineProperties(solidFill=GRIS_LINEA, w=9525)
        )
        grafica.plot_area.spPr = GraphicalProperties(noFill=True, ln=LineProperties(noFill=True))
        grafica.layout = Layout(
            manualLayout=ManualLayout(
                layoutTarget="inner", xMode="edge", yMode="edge", x=0.09, y=0.16, w=0.88, h=0.62
            )
        )
        grafica.width, grafica.height = 17.5, max(7.5, 0.53 * (len(meses) + 2))
        hoja.add_chart(grafica, f"E{arriba_mes}")
        # La gráfica ocupa unas 15 filas: lo que sigue va debajo de la tabla y de ella.
        fila = max(fila, arriba_mes + 15)

    # — Para tener en cuenta —
    de_mas = [x for x in datos.lotes if x.comparacion == SUMA_MAS]
    de_menos = [x for x in datos.lotes if x.comparacion == SUMA_MENOS]

    def cuantos_en(estado: str) -> int:
        return por_estado.get(estado, [0])[0]

    fila += 2
    seccion(fila, "PARA TENER EN CUENTA")
    fila += 1
    titulos(fila, {1: "Qué", 2: "Cuántos", 3: "Valor", 5: "Qué hacer"}, {3: 4, 5: 8})
    # (qué, fórmula de cuántos, cuántos, fórmula del valor, valor, qué hacer, resaltado)
    cosas: list[tuple] = [
        (
            "Facturas sin radicar en ningún lote",
            f"=SUM({de_lotes(9)})",
            pendientes,
            f"=SUM({de_pendientes(6)})",
            valor_pendiente,
            "Están una por una en la hoja PENDIENTES. Ningún certificado las trae como "
            "radicadas: hay que volver a radicarlas o preguntarle a NUEVA EPS.",
            True,
        ),
        (
            "Lotes donde el certificado suma más que el Total Facturado",
            f'=COUNTIFS({de_lotes(14)},"{SUMA_MAS}")',
            len(de_mas),
            f'=SUMIFS({de_lotes(13)},{de_lotes(14)},"{SUMA_MAS}")',
            sum((_decimal(x.diferencia) for x in de_mas), Decimal(0)),
            "Mis Radicaciones muestra un «Total Facturado» menor que la suma del "
            "certificado. Aquí el valor radicado es el del certificado. Para verlos: hoja "
            "LOTES, filtro de la columna «EL CERTIFICADO CONTRA EL TOTAL FACTURADO».",
            False,
        ),
        (
            "Lotes donde el certificado suma menos que el Total Facturado",
            f'=COUNTIFS({de_lotes(14)},"{SUMA_MENOS}")',
            len(de_menos),
            f'=-SUMIFS({de_lotes(13)},{de_lotes(14)},"{SUMA_MENOS}")',
            -sum((_decimal(x.diferencia) for x in de_menos), Decimal(0)),
            "Al revés: el certificado suma menos de lo que Mis Radicaciones dice que se "
            "facturó en el lote. Por qué, no lo dice el portal: se le pregunta a NUEVA EPS.",
            False,
        ),
        (
            "Lotes vacíos que coinciden con varios lotes radicados",
            f'=COUNTIFS({de_lotes(2)},"{E_VACIO_VARIOS}")',
            cuantos_en(E_VACIO_VARIOS),
            None,
            None,
            "Su cantidad de facturas y su total se repiten en varios lotes radicados: no "
            "se puede saber de cuál son copia.",
            False,
        ),
        (
            "Lotes vacíos que no coinciden con ningún lote radicado",
            f'=COUNTIFS({de_lotes(2)},"{E_VACIO_SIN}")',
            cuantos_en(E_VACIO_SIN),
            None,
            None,
            "No hay cómo saber qué facturas traían. Si hay alguno, se le pregunta a NUEVA EPS.",
            False,
        ),
        (
            "Certificados para revisar (no cuadran o no se leyeron)",
            f'=COUNTIFS({de_lotes(2)},"{E_REVISAR}")',
            cuantos_en(E_REVISAR),
            None,
            None,
            "El detalle está en el consolidado completo, hoja REVISAR.",
            False,
        ),
    ]
    if datos.notas:
        # Las notas van debajo de esta tabla: su renglón se sabe desde ya.
        desde = fila + len(cosas) + 1 + 4
        hasta = desde + len(datos.notas) - 1
        cosas.append(
            (
                "Notas de ajuste",
                f"=COUNTA(C{desde}:C{hasta})",
                sum(1 for nota in datos.notas if nota[2] not in (None, "")),
                f"=SUM(D{desde}:D{hasta})",
                sum((_decimal(nota[3]) for nota in datos.notas), Decimal(0)),
                "Son notas sobre una factura, no la radicación de una factura: no van en "
                "FACTURAS ni suman en el valor radicado. Están abajo.",
                False,
            )
        )
    for que, de_cuantos, cuantos, del_valor, valor, hacer, resaltado in cosas:
        fila += 1
        combinar(fila, 1, 1, que, e.negrita)
        numero(fila, 2, de_cuantos, cuantos, FORMATO_ENTERO)
        hoja.merge_cells(start_row=fila, start_column=3, end_row=fila, end_column=4)
        if del_valor:
            numero(fila, 3, del_valor, valor, FORMATO_PESOS)
        combinar(fila, 5, 8, hacer, e.gris)
        hoja.row_dimensions[fila].height = max(30, _alto(hacer, sum(anchos[4:8]), 12.5))
        for col in range(1, 9):
            hoja.cell(row=fila, column=col).border = e.borde
            if resaltado:
                hoja.cell(row=fila, column=col).fill = e.fondo_aviso

    # — Las notas de ajuste —
    if datos.notas:
        fila += 2
        seccion(fila, "NOTAS DE AJUSTE")
        fila += 1
        titulos(
            fila,
            {
                1: "Lote",
                2: "N. radicado",
                3: "N. factura",
                4: "Valor de la nota",
                5: "Fecha",
                6: "N. nota",
            },
            {6: 8},
        )
        for lote, radicado, factura, valor, nota, fecha in datos.notas:
            fila += 1
            for col, dato in enumerate((lote, radicado, factura, valor, fecha), start=1):
                celda = hoja.cell(row=fila, column=col, value=dato)
                celda.font, celda.alignment = e.normal, e.izquierda
            hoja.cell(row=fila, column=4).number_format = FORMATO_PESOS
            hoja.cell(row=fila, column=4).alignment = e.derecha
            hoja.cell(row=fila, column=5).number_format = FORMATO_DIA
            combinar(fila, 6, 8, nota, e.normal)
            for col in range(1, 9):
                hoja.cell(row=fila, column=col).border = e.borde

    # — Cómo leer este archivo —
    fila += 2
    seccion(fila, "CÓMO LEER ESTE ARCHIVO")
    lineas = [
        "RESUMEN: esta hoja. Cada cifra es una fórmula sobre las hojas LOTES, FACTURAS y "
        "PENDIENTES: haga clic en la celda y Excel muestra de dónde sale.",
        "TABLA DINÁMICA: los lotes, las facturas y el valor por mes. Se le pueden mover los "
        "campos y filtrar por el estado del lote o por el usuario que radicó.",
        "LOTES: un renglón por lote (un certificado), con el estado en que quedó, sus "
        "cifras, cómo se sabe y el enlace al PDF del certificado.",
        "FACTURAS: lo que se pidió desde el comienzo, una fila por factura radicada: lote, "
        "número de radicado, número de factura y valor radicado.",
        "PENDIENTES: las facturas que ningún certificado trae como radicadas.",
        "Los lotes vacíos se cruzaron por la cantidad de facturas y el total: es una "
        "coincidencia de dos números, no algo que diga el portal. El detalle de ese cruce "
        "está en el consolidado completo (CONSOLIDADO_CERTIFICADOS_NUEVA_EPS), hojas CRUCE "
        "DE LOTES VACÍOS y FACTURAS DEL CRUCE.",
        "El enlace al certificado abre el PDF si este Excel está en la misma carpeta de "
        "los certificados.",
        "Para Power BI o Power Query: Obtener datos, Libro de Excel, este archivo. Las "
        "tablas se llaman Lotes, Facturas y Pendientes.",
        f"Hecho con resumen_certificados_nueva_eps.py, versión {VERSION}. No se cambió "
        "ningún dato del consolidado: lote, radicado, factura y valor van como los trae.",
        *datos.avisos,
    ]
    for texto in lineas:
        fila += 1
        combinar(fila, 1, 8, texto, e.normal, e.arriba)
        hoja.row_dimensions[fila].height = _alto(texto, sum(anchos))
    hoja.freeze_panes = "A3"
    hoja.page_setup.orientation = "landscape"
    hoja.page_setup.fitToWidth = 1
    hoja.page_setup.fitToHeight = 0
    hoja.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    return valores


def _como_numero(valor: Any) -> str:
    """Un número como lo guarda Excel en el archivo. Las fechas van como su número de serie."""
    from openpyxl.utils.datetime import to_excel  # noqa: PLC0415

    if isinstance(valor, datetime):
        valor = to_excel(valor)
    if isinstance(valor, bool | int):
        return str(int(valor))
    texto = repr(float(valor))
    return texto[:-2] if texto.endswith(".0") else texto


RE_FORMULA_SIN_VALOR = re.compile(
    rb'<c r="([A-Z]+[0-9]+)"([^>]*)>(<f>.*?</f>)<v\s*(?:/>|></v>)</c>', re.S
)


def poner_valores(ruta: Path, parte: str, valores: dict[str, Any]) -> int:
    """Deja guardado, junto a cada fórmula de la hoja, cuánto da. openpyxl escribe la
    fórmula sola; sin el valor, un Excel en «Vista protegida» y los visores que no
    calculan muestran la celda en blanco. Devuelve cuántas fórmulas quedaron con valor."""
    puestas = 0

    def con_valor(m: re.Match) -> bytes:
        nonlocal puestas
        celda, atributos, la_formula = m.group(1).decode(), m.group(2), m.group(3)
        da = valores.get(celda)
        if da is None:
            return m.group(0)
        puestas += 1
        if isinstance(da, str):
            guardado, tipo = escape(da).encode("utf-8"), b' t="str"'
        else:
            guardado, tipo = _como_numero(da).encode("ascii"), b""
        return b'<c r="%s"%s%s>%s<v>%s</v></c>' % (
            celda.encode("ascii"),
            atributos,
            tipo,
            la_formula,
            guardado,
        )

    retocado = ruta.with_name(ruta.name + ".valores")
    with (
        zipfile.ZipFile(ruta) as viejo,
        zipfile.ZipFile(retocado, "w", zipfile.ZIP_DEFLATED) as nuevo,
    ):
        for item in viejo.infolist():
            contenido = viejo.read(item.filename)
            if item.filename == parte:
                contenido = RE_FORMULA_SIN_VALOR.sub(con_valor, contenido)
            nuevo.writestr(item, contenido, compress_type=zipfile.ZIP_DEFLATED)
    retocado.replace(ruta)
    return puestas


def escribir_resumen(datos: Datos, destino: Path) -> Path:
    """Arma el Excel de cinco hojas y lo guarda."""
    import openpyxl  # noqa: PLC0415
    from openpyxl.styles import Font  # noqa: PLC0415
    from openpyxl.utils.indexed_list import IndexedList  # noqa: PLC0415

    libro = openpyxl.Workbook()
    libro.remove(libro.active)
    # Toda celda sin letra propia va en Arial 10, no en la Calibri de openpyxl.
    libro._fonts = IndexedList([Font(name=LETRA, size=10, family=2)])
    e = _Estilos()
    valores = _hoja_resumen(libro, datos, e)
    _hoja_dinamica(libro, datos, e)
    _hoja_lotes(libro, datos, e)
    _hoja_facturas(libro, datos, e)
    _hoja_pendientes(libro, datos, e)
    libro.active = 0
    resumen = libro[HOJA_RESUMEN]
    return cons._guardar_libro(
        libro, destino, lambda temporal: poner_valores(temporal, resumen.path[1:], valores)
    )


def nombre_del_resumen(consolidado: Path) -> Path:
    """RESUMEN_CERTIFICADOS_NUEVA_EPS_<DDMMAAAA>.xlsx, al lado del consolidado y con su
    misma fecha."""
    m = RE_FECHA_DEL_NOMBRE.search(consolidado.stem)
    fecha = m.group(1) if m else f"{datetime.now():%d%m%Y}"
    return consolidado.with_name(f"{PREFIJO_RESUMEN}_{fecha}.xlsx")


def armar_resumen(consolidado: Path, destino: Path | None = None) -> tuple[Path, Datos]:
    datos = leer_consolidado(consolidado)
    return escribir_resumen(datos, destino or nombre_del_resumen(consolidado)), datos


def el_mas_nuevo(carpeta: Path) -> Path | None:
    """El consolidado más nuevo de la carpeta. No cuenta los que Excel tiene abiertos
    (~$...) ni los temporales."""
    candidatos = [
        p
        for p in carpeta.glob(f"{cons.PREFIJO_EXCEL}_*.xlsx")
        if not p.name.startswith("~$") and ".tmp." not in p.name
    ]
    return max(candidatos, key=lambda p: p.stat().st_mtime, default=None)


def lineas_del_resumen(datos: Datos) -> list[str]:
    """Lo que se le dice al auditor en la pantalla al terminar."""
    lineas = [
        f"Lotes: {cons._miles(len(datos.lotes))}",
        f"Facturas radicadas: {cons._miles(len(datos.facturas))}",
        f"Valor radicado: {cons._pesos(datos.valor())}",
        f"Facturas sin radicar en ningún lote: {cons._miles(len(datos.pendientes))}, por "
        f"{cons._pesos(datos.valor_pendiente())}",
    ]
    return lineas + datos.avisos


def main(argv: list[str] | None = None) -> int:
    with contextlib.suppress(Exception):
        sys.stdout.reconfigure(errors="replace")  # type: ignore[attr-defined]
    ap = argparse.ArgumentParser(
        description="Resumen en Excel (5 hojas y tabla dinámica) del consolidado de NUEVA EPS."
    )
    ap.add_argument(
        "consolidado",
        nargs="?",
        type=Path,
        help="el Excel del consolidado (por defecto, el más nuevo de la carpeta del robot)",
    )
    ap.add_argument("--salida", type=Path, help="el Excel que se arma (por defecto, al lado)")
    args = ap.parse_args(argv)
    print(f"\nResumen de certificados de NUEVA EPS (versión {VERSION})")
    consolidado = args.consolidado or el_mas_nuevo(cons.carpeta_por_defecto())
    if consolidado is None or not Path(consolidado).is_file():
        print("ERROR: no encontré el consolidado. Arme primero el consolidado, o dé su ruta.")
        return 2
    print(f"Consolidado: {consolidado}")
    try:
        ruta, datos = armar_resumen(Path(consolidado).resolve(), args.salida)
    except ConsolidadoIlegible as e:
        print(f"ERROR: ese Excel no sirve para el resumen: {e}.")
        print("   Vuelva a armar el consolidado con la versión de hoy y pruebe otra vez.")
        return 2
    for linea in lineas_del_resumen(datos):
        print("   " + linea)
    print(f"\nListo. El resumen quedó en:\n   {ruta}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
