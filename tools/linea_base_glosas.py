"""La línea base de las glosas: la foto del «antes» (F0 del plan único, 01-12-2026).

Yesid, 01-12-2026: «tools/linea_base_glosas.py que lee la base del .env en solo
lectura y deja CSV, JSON y .sha256 en data/linea_base/. Parámetros --desde
2026-01-01 --hasta (hoy). Tres reglas: solo agregados sin nombres ni cédulas ni
facturas; abre la base en lectura; el JSON lleva fecha de corte, rango, total y
hash. Se comprueba contra SELECT COUNT(*) y contra CONTAR_GLOSAS_POR_FAMILIA.cmd
--dias 365; si no cuadran, se resuelve ANTES de congelar. Se congela una vez y no
se vuelve a correr.»

Las siete cifras son las del plan, Parte V, sección 17 (las mandó Yesid el mismo
día): las seis primeras salen de la base y la séptima del informe de F4, así que
aquí va rotulada como pendiente, no en cero. Los tres cuadres también son los del
plan: el total por pagador igual al informe de Gestión, la suma de los ítems igual
al total de las glosas, y el estado de cada glosa cerrando con su fecha.

Cómo cuenta cada consulta lo propuso Claude, con las cuentas que el motor ya tiene,
porque el texto de la Parte V no está en el repositorio (P-283):
- la consulta de casos es la del informe de «Gestión»
  (`app/services/informe_gestion.py`): el período va por la fecha de llegada, y no
  entran las copias ocultas ni las anuladas;
- el plazo es el de Vencimientos: 15 días hábiles desde la llegada, con festivos;
- la devolución se reconoce por su causal (DE16, DE44, DE50, DE56 y sus códigos),
  como en la recepción (P-227).

Uso, en el PC del motor (C:\\motor-glosas\\repo), PowerShell normal, sin administrador:

    .\\tools\\LINEA_BASE_GLOSAS.cmd
        ENSAYO: muestra las siete cifras, los tres cuadres y las dos comprobaciones.
        No guarda nada.
    .\\tools\\CONTAR_GLOSAS_POR_FAMILIA.cmd --dias 365
        La otra cuenta, para compararla con la comprobación 2.
    .\\tools\\LINEA_BASE_GLOSAS.cmd --congelar --salida "D:\\...\\LINEA BASE GLOSAS"
        CONGELA: deja el CSV, el JSON y el .sha256. Una sola vez.
    .\\tools\\LINEA_BASE_GLOSAS.cmd --intermedia --salida "D:\\...\\LINEA BASE GLOSAS"
        MEDICIÓN INTERMEDIA: otro nombre, y dice que no es la línea base.

Las reglas:
1. Solo agregados (COUNT, SUM, AVG): ni nombres de personas, ni cédulas, ni
   facturas, ni correos en los archivos.
2. La base se abre en SOLO LECTURA: SQLite con «mode=ro», PostgreSQL con
   «default_transaction_read_only». No se escribe nada en ella, y si no existe no
   se crea.
3. El JSON lleva la fecha de corte, el rango, el total de registros y la huella
   (sha256) del CSV. El .sha256 trae la huella de los dos archivos.
4. Si un cuadre o una comprobación no da, no se guarda nada (sale con 3).
5. Si ya hay una línea base congelada, no se vuelve a congelar (sale con 4). Para
   medir antes de la fecha de comparación está --intermedia.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import re
import sqlite3
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any, Optional

RAIZ = Path(__file__).resolve().parents[1]
for _ruta in (RAIZ, RAIZ / "tools"):
    if str(_ruta) not in sys.path:
        sys.path.insert(0, str(_ruta))

# Los pesos se muestran con el formateador único de tools/ (test_un_solo_lector_de_pesos).
from _dinero import a_texto  # noqa: E402

#: Donde queda la línea base congelada dentro del repositorio (lo dice el plan).
CARPETA_DEL_REPOSITORIO = RAIZ / "data" / "linea_base"
#: El rango que pide el plan: del 1 de enero de 2026 a hoy.
DESDE_POR_DEFECTO = date(2026, 1, 1)
PREFIJO = "linea_base_glosas"
PREFIJO_INTERMEDIA = "medicion_intermedia_glosas"
CENTAVO = Decimal("0.01")
#: Cuánto pueden diferir dos sumas de plata hechas por caminos distintos (la base
#: suma en coma flotante; aquí se suma en centavos exactos).
TOLERANCIA_PESOS = Decimal("1")

QUIEN_DEFINIO_LAS_CIFRAS = (
    "Yesid, 01-12-2026: el plan único, Parte V, sección 17. Cómo cuenta cada consulta "
    "(A, B, C, D y la de casos) lo propuso Claude, con las cuentas que el motor ya "
    "tiene, porque el texto de la Parte V no está en el repositorio (P-283)."
)

#: Cómo cuenta cada consulta (lo propuso Claude; P-283).
CONSULTAS = {
    "casos": (
        "Las glosas del rango con la consulta del informe de Gestión: la fecha de llegada "
        "(fecha_recepcion; sin ella, el día de Bogotá en que se cargó al motor), sin copias "
        "ocultas ni anuladas."
    ),
    "A": "La suma de valor_recuperado y de valor_objetado de esas glosas.",
    "B": (
        "Las respondidas (estado o flujo RESPONDIDA, LEVANTADA, ACEPTADA, "
        "PARCIALMENTE_ACEPTADA, RATIFICADA o CONCILIADA, o marcada radicada), y de ellas "
        "las que tienen decision_eps RATIFICADA."
    ),
    "C": (
        "El estado del plazo de cada glosa el día del corte, con la cuenta de Vencimientos "
        "(15 días hábiles desde la llegada de la glosa o, sin ella, desde la radicación de "
        "la factura, con festivos): en plazo y tarde para las respondidas, por su fecha de "
        "radicado (radicado_en); vencidas sin dictamen y pendientes para las que no se han "
        "respondido. Sin las fechas no se estima: va aparte."
    ),
    "D": (
        "Las glosas con causal de devolución (DE16, DE44, DE50, DE56 y sus códigos de "
        "aplicación, app/data/res2284_causales_devolucion.json), como en la recepción."
    ),
}

# El estado del plazo de cada glosa (consulta C). Cada glosa queda en uno solo.
EN_PLAZO = "en plazo"
TARDE = "tarde"
VENCIDA = "vencidas sin dictamen"
PENDIENTE = "pendientes, todavía en plazo"
CONTESTADA_SIN_FECHA = "contestadas sin fecha de llegada o de radicado"
SIN_FECHA_DE_LLEGADA = "sin contestar y sin fecha de llegada"
ARCHIVADA = "archivadas"
ESTADOS_DEL_PLAZO = (
    EN_PLAZO,
    TARDE,
    VENCIDA,
    PENDIENTE,
    CONTESTADA_SIN_FECHA,
    SIN_FECHA_DE_LLEGADA,
    ARCHIVADA,
)

#: Cómo termina: 0 bien; 1 sin glosas en el rango; 2 no se pudo empezar (sin base o
#: con las fechas mal); 3 un cuadre no da; 4 ya había una línea base congelada.
SALE_BIEN = 0
SALE_SIN_GLOSAS = 1
SALE_SIN_BASE = 2
SALE_NO_CUADRA = 3
SALE_YA_CONGELADA = 4

#: Lo que no puede salir en ningún nombre de la línea base: algo con forma de
#: factura del HUS, de cédula (6 o más dígitos seguidos) o de correo.
_DATO_PERSONAL = re.compile(r"HUS\s*\d{3,}|\d{6,}|@", re.IGNORECASE)
_SECCIONES_CON_NOMBRES = ("por_mes", "por_pagador", "por_causal", "por_estado_del_plazo")


class SinBase(Exception):
    """No está la base, o no se puede abrir en solo lectura."""


# ═══════════════════ La base, en solo lectura ══════════════════════════════


def url_de_la_base() -> str:
    """La base que dice el .env de la carpeta del motor, la misma del servidor."""
    from app.core.config import get_settings

    return get_settings().database_url


def _url(url: str):
    from sqlalchemy.engine import make_url

    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    return make_url(url)


def ruta_sqlite(url: str) -> Optional[Path]:
    """La ruta del archivo de una base SQLite, o None si la base es otra."""
    u = _url(url)
    if not u.drivername.startswith("sqlite"):
        return None
    if not u.database or u.database == ":memory:":
        raise SinBase("La base del .env es de memoria: ahí no hay glosas que contar.")
    ruta = Path(u.database)
    # Relativa, se lee como la lee el motor, que arranca en la raíz del repositorio.
    return ruta if ruta.is_absolute() else (RAIZ / ruta).resolve()


def describir_base(url: str, completa: bool = True) -> str:
    """Qué base se lee, sin usuario ni contraseña. Para los archivos que van al
    repositorio (`completa=False`), solo el nombre del archivo, sin la ruta."""
    ruta = ruta_sqlite(url)
    if ruta is not None:
        return f"{ruta if completa else ruta.name} (SQLite)"
    u = _url(url)
    donde = f" en {u.host}" if completa and u.host else ""
    return f"{u.database}{donde} ({u.drivername.split('+')[0]})"


def abrir_en_lectura(url: str):
    """Un motor de SQLAlchemy que solo puede leer. No crea la base si no existe."""
    from sqlalchemy import create_engine

    ruta = ruta_sqlite(url)
    if ruta is not None:
        if not ruta.is_file() or ruta.stat().st_size == 0:
            raise SinBase(
                f"No está la base del motor en {ruta}, o está vacía. Córralo en la carpeta "
                "donde corre el motor (C:\\motor-glosas\\repo)."
            )
        uri = ruta.as_uri() + "?mode=ro"

        def conectar():
            return sqlite3.connect(uri, uri=True, timeout=30, check_same_thread=False)

        return create_engine("sqlite://", creator=conectar)
    u = _url(url)
    if not u.drivername.startswith("postgresql"):
        raise SinBase(f"Esta herramienta lee SQLite o PostgreSQL, no {u.drivername}.")
    return create_engine(
        u,
        connect_args={"options": "-c default_transaction_read_only=on", "connect_timeout": 10},
    )


# ═══════════════════ Las cuentas ═══════════════════════════════════════════


def _pesos(v: Any) -> Decimal:
    """Un valor de la base, en pesos con centavos exactos. Se redondea cada
    renglón ANTES de sumar: así cada reparto suma exacto el total (F4)."""
    return Decimal(str(float(v or 0))).quantize(CENTAVO, rounding=ROUND_HALF_UP)


def _n(n: int, una: str, varias: str) -> str:
    """«1 glosa», «2 glosas»."""
    return f"{n} {una if n == 1 else varias}"


def _pct(parte: float, todo: float) -> Optional[float]:
    return round(float(parte) / float(todo) * 100, 1) if todo else None


@dataclass
class Grupo:
    clave: str
    glosas: int = 0
    valor: Decimal = Decimal("0.00")

    def sumar(self, valor: Decimal) -> None:
        self.glosas += 1
        self.valor += valor


@dataclass
class Indicador:
    numero: int
    nombre: str
    cifra: Optional[float]
    unidad: str
    detalle: str
    como_se_cuenta: str
    fuente: str
    meta: str
    valor_pesos: Optional[Decimal] = None
    #: True para la que no sale de la base (la 7): se rotula, no se pone en cero.
    sin_cifra_todavia: bool = False


@dataclass
class Cuadre:
    nombre: str
    cuadra: bool
    renglones: list[tuple[str, str]] = field(default_factory=list)
    nota: str = ""


@dataclass
class LineaBase:
    desde: date
    hasta: date
    corte: datetime
    base: str
    base_corta: str
    glosas: int
    facturas: int
    glosado: Decimal
    indicadores: list[Indicador]
    repartos: dict[str, list[Grupo]]
    aparte: dict[str, Any]
    cuadres: list[Cuadre]
    comprobaciones: list[Cuadre]
    #: Las glosas cuyos conceptos no suman su valor (cuadre 2). Solo se muestran en
    #: la pantalla, para revisarlas en el motor; no van a ningún archivo.
    descuadradas: list[int] = field(default_factory=list)

    @property
    def cuadra(self) -> bool:
        return all(c.cuadra for c in self.cuadres + self.comprobaciones)


def _dentro(dia: Optional[date], desde: date, hasta: date) -> str:
    """Dónde cae el día de llegada: «sin fecha», «antes», «después» o «dentro».
    Es `informe_gestion.del_periodo` escrito para un renglón ya traído."""
    if dia is None:
        return "sin fecha"
    if dia < desde:
        return "antes"
    if dia > hasta:
        return "después"
    return "dentro"


def _a_que_grupo(estado: Optional[str], dia: Optional[date], desde: date, hasta: date) -> str:
    """A cuál montón va un renglón de `historial`. Los montones no se pisan."""
    from app.services import informe_gestion as ig

    if estado == "DUPLICADA_OCULTA":  # la misma regla de _NO_OCULTA_POR_DUPLICADA
        return "copias ocultas (DUPLICADA_OCULTA)"
    if ig._anulada(estado):
        return "anuladas"
    lugar = _dentro(dia, desde, hasta)
    if lugar == "sin fecha":
        return "sin fecha de llegada ni de carga"
    if lugar == "antes":
        return f"llegaron antes del {desde:%d/%m/%Y}"
    if lugar == "después":
        return f"llegaron después del {hasta:%d/%m/%Y}"
    return "en la línea base"


_ORDEN_DE_LOS_MONTONES = (
    "copias ocultas (DUPLICADA_OCULTA)",
    "anuladas",
    "sin fecha de llegada ni de carga",
    "antes",
    "después",
    "en la línea base",
)


def _ordenar_montones(montones: dict[str, Grupo]) -> list[Grupo]:
    def peso(g: Grupo) -> int:
        for i, inicio in enumerate(_ORDEN_DE_LOS_MONTONES):
            if inicio in g.clave:
                return i
        return len(_ORDEN_DE_LOS_MONTONES)

    return sorted(montones.values(), key=peso)


def _montones(filas, desde: date, hasta: date) -> dict[str, Grupo]:
    from app.services import informe_gestion as ig

    montones: dict[str, Grupo] = {}
    for estado, recepcion, creado, valor in filas:
        clave = _a_que_grupo(estado, ig._dia_de_llegada(recepcion, creado), desde, hasta)
        montones.setdefault(clave, Grupo(clave)).sumar(_pesos(valor))
    return montones


def estado_del_plazo(f, dia_de_corte: date) -> str:
    """El estado del plazo de una glosa el día del corte (consulta C). Usa las
    cuentas del informe de Gestión y de Vencimientos, sin repetirlas."""
    from app.services import informe_gestion as ig
    from app.services.vencimiento_dinamico import dias_restantes_hoy

    base = ig._a_fecha(f.fecha_recepcion or f.fecha_radicacion_factura)
    if ig._contestada(f.estado, f.workflow_state, f.radicado_en):
        respuesta = ig._a_fecha(f.radicado_en)
        if base is None or respuesta is None:
            return CONTESTADA_SIN_FECHA
        _, a_tiempo = ig._respuesta(base, respuesta)
        return EN_PLAZO if a_tiempo else TARDE
    if not ig.esta_sin_contestar(f.estado, f.workflow_state, f.radicado_en):
        return ARCHIVADA
    if base is None:
        return SIN_FECHA_DE_LLEGADA
    restantes = dias_restantes_hoy(base, dia_de_corte)
    return VENCIDA if restantes is not None and restantes < 0 else PENDIENTE


def _nombre_limpio(nombre: str, sustituto: str) -> str:
    """El nombre de un pagador o de una causal, sin nada con forma de dato
    personal (regla 1). Si lo trae, sale el sustituto."""
    nombre = (nombre or "").strip()
    return sustituto if not nombre or _DATO_PERSONAL.search(nombre) else nombre


def _corte_en_bogota(corte: Optional[datetime]) -> datetime:
    """El momento del corte, en hora de Bogotá y sin microsegundos. Va aparte de
    `contar` para que la guardia de los lectores de pesos no confunda este
    `.replace` de una fecha con uno de separadores (test_un_solo_lector_de_pesos)."""
    from app.core.tz import TZ_BOGOTA, ahora_bogota

    momento = (corte or ahora_bogota()).astimezone(TZ_BOGOTA)
    return momento.replace(microsecond=0)


def contar(
    db,
    desde: date,
    hasta: date,
    *,
    base: str,
    base_corta: str,
    corte: Optional[datetime] = None,
) -> LineaBase:
    """Las siete cifras, los tres cuadres y las dos comprobaciones. No escribe nada."""
    from sqlalchemy import func, text
    from sqlalchemy.exc import OperationalError, ProgrammingError

    from app.models.db import AICallRecord, ConceptoGlosaRecord, GlosaRecord
    from app.repositories.glosa_repository import (
        _NO_OCULTA_POR_DUPLICADA,
        _inicio_del_dia_en_utc,
    )
    from app.services import bandeja_glosas as bandeja
    from app.services import informe_gestion as ig
    from app.services.causales_devolucion import es_causal_de_devolucion

    corte = _corte_en_bogota(corte)
    dia_de_corte = corte.date()

    # ── La consulta de casos: la misma del informe de Gestión, para todos ────
    del_periodo = (
        db.query(GlosaRecord)
        .filter(_NO_OCULTA_POR_DUPLICADA, ig.del_periodo(desde, hasta))
        .with_entities(*ig._COLUMNAS, GlosaRecord.decision_eps)
        .order_by(None)
        .all()
    )
    filas = ig._las_que_cuentan(del_periodo)
    t = ig._totales(filas)
    glosas = t["glosas"]

    # Los ítems de cada glosa: sus conceptos (renglón por renglón, en centavos).
    conceptos: dict[int, list[Decimal]] = {}
    for glosa_id, valor in db.query(
        ConceptoGlosaRecord.glosa_id, ConceptoGlosaRecord.valor_objetado
    ):
        conceptos.setdefault(glosa_id, []).append(_pesos(valor))

    por_mes: dict[str, Grupo] = {}
    por_pagador: dict[str, Grupo] = {}
    por_causal: dict[str, Grupo] = {}
    por_plazo: dict[str, Grupo] = {e: Grupo(e) for e in ESTADOS_DEL_PLAZO}
    nombres: dict[tuple, str] = {}
    glosado = recuperado = valor_items = valor_devoluciones = Decimal("0.00")
    items = items_del_dictamen = respondidas = ratificadas_eps = en_estado_ratificada = 0
    devoluciones = 0
    descuadradas: list[int] = []
    veredictos = {"LISTO": 0, "NO_LISTO": 0, "sin calificar": 0}
    for f in filas:
        valor = _pesos(f.valor_objetado)
        glosado += valor
        recuperado += _pesos(f.valor_recuperado)
        dia = ig._dia_de_llegada(f.fecha_recepcion, f.creado_en)
        mes = f"{dia:%Y-%m}" if dia else "sin fecha"
        por_mes.setdefault(mes, Grupo(mes)).sumar(valor)

        clave = (f.eps, f.tercero_nombre, f.eps_codigo)
        if clave not in nombres:
            nombres[clave] = _nombre_limpio(
                bandeja._entidad(ig._Fila(*clave)), "Pagador sin nombre limpio"
            )
        por_pagador.setdefault(nombres[clave], Grupo(nombres[clave])).sumar(valor)

        devolucion = es_causal_de_devolucion(f.codigo_glosa)
        if devolucion:
            devoluciones += 1
            valor_devoluciones += valor
            causal = "DE · Devolución"
        else:
            fam = ig._familia(f.codigo_glosa)
            causal = f"{fam} · {ig.nombre_de_la_familia(fam)}" if fam else "Sin código"
        por_causal.setdefault(causal, Grupo(causal)).sumar(valor)

        por_plazo[estado_del_plazo(f, dia_de_corte)].sumar(valor)

        suyos = conceptos.get(f.id)
        n_items = len(suyos) if suyos else 1
        items += n_items
        valor_items += sum(suyos, Decimal("0.00")) if suyos else valor
        if suyos and abs(sum(suyos, Decimal("0.00")) - valor) > TOLERANCIA_PESOS:
            descuadradas.append(f.id)

        if ig._contestada(f.estado, f.workflow_state, f.radicado_en):
            respondidas += 1
            items_del_dictamen += n_items
            if (f.decision_eps or "").strip().upper() == "RATIFICADA":
                ratificadas_eps += 1
        if (f.estado or "").strip().upper() == "RATIFICADA":
            en_estado_ratificada += 1
        v = (f.veredicto_radicar or "").strip().upper()
        veredictos[v if v in ("LISTO", "NO_LISTO") else "sin calificar"] += 1

    def ordenados(grupos: dict[str, Grupo], por_clave: bool = False) -> list[Grupo]:
        if por_clave:
            return sorted(grupos.values(), key=lambda g: g.clave)
        return sorted(grupos.values(), key=lambda g: (-g.valor, g.clave))

    repartos = {
        "por_mes": ordenados(por_mes, por_clave=True),
        "por_pagador": ordenados(por_pagador),
        "por_causal": ordenados(por_causal),
        "por_estado_del_plazo": [por_plazo[e] for e in ESTADOS_DEL_PLAZO],
    }

    # ── Las siete cifras (plan único, Parte V, sección 17) ───────────────────
    en_plazo, tarde, vencidas = (por_plazo[e].glosas for e in (EN_PLAZO, TARDE, VENCIDA))
    con_plazo = en_plazo + tarde + vencidas
    no_entran = [
        f"{e}: {por_plazo[e].glosas}"
        for e in (PENDIENTE, CONTESTADA_SIN_FECHA, SIN_FECHA_DE_LLEGADA, ARCHIVADA)
        if por_plazo[e].glosas
    ]
    indicadores = [
        Indicador(
            1,
            "Respondidas en plazo",
            _pct(en_plazo, con_plazo),
            "%",
            f"{en_plazo} de {con_plazo} (en plazo: {en_plazo}; tarde: {tarde}; vencidas sin "
            f"dictamen: {vencidas})"
            + (". No entran (" + "; ".join(no_entran) + ")" if no_entran else ""),
            "en_plazo / (en_plazo + tarde + vencidas_sin_dictamen). " + CONSULTAS["C"],
            "Consulta C",
            "Se fija cuando exista la cifra de partida; lo que no puede crecer es "
            "vencidas_sin_dictamen.",
        ),
        Indicador(
            2,
            "Glosas vencidas sin dictamen",
            vencidas,
            "glosas",
            "las que no se han respondido y cuyo plazo ya pasó el día del corte",
            "Conteo absoluto. " + CONSULTAS["C"],
            "Consulta C",
            "Cero al cierre de cada mes.",
            valor_pesos=por_plazo[VENCIDA].valor,
        ),
        Indicador(
            3,
            "Ítems con evidencia citada",
            _pct(0, items_del_dictamen),
            "%",
            f"0 de {_n(items_del_dictamen, 'ítem', 'ítems')} del dictamen: hoy ningún ítem "
            "lleva el sello de evidencia, que llega con F2",
            "verificados / ítems del dictamen. Ítems: los conceptos de las glosas "
            "respondidas (la glosa sin conceptos cuenta como uno). Verificados: los que "
            "llevan el sello «verificado con soporte» de F2.",
            "F2",
            "≥ 90 %, el resto en «no verificado».",
        ),
        Indicador(
            4,
            "Tasa de ratificación",
            _pct(ratificadas_eps, respondidas),
            "% de las respondidas",
            f"{ratificadas_eps} de {_n(respondidas, 'respondida', 'respondidas')} con "
            f"decision_eps RATIFICADA; aparte, {_n(en_estado_ratificada, 'glosa', 'glosas')} "
            "en estado RATIFICADA",
            "decision_eps ratificada / respondidas. " + CONSULTAS["B"],
            "Consulta B",
            "Bajar; se compara, no se promete.",
        ),
        Indicador(
            5,
            "Valor recuperado",
            _pct(float(recuperado), float(glosado)),
            "% de lo objetado",
            f"{a_texto(recuperado)} recuperados de {a_texto(glosado)} objetados",
            "recuperado / objetado. " + CONSULTAS["A"],
            "Consulta A",
            "Subir; se compara.",
            valor_pesos=recuperado,
        ),
        Indicador(
            6,
            "Peso de las devoluciones",
            _pct(devoluciones, glosas),
            "% de las glosas",
            f"{devoluciones} de {_n(glosas, 'glosa', 'glosas')} con causal de devolución; "
            f"por valor, {_pct(float(valor_devoluciones), float(glosado)) or 0} %",
            "devoluciones / total. " + CONSULTAS["D"],
            "Consulta D",
            "Bajar.",
            valor_pesos=valor_devoluciones,
        ),
        Indicador(
            7,
            "Causas raíz identificadas",
            None,
            "pendiente del informe de F4",
            "Sin cifra todavía: sale del informe de F4 (las tres causas que más plata "
            "cuestan, con su área), no de la base.",
            "Top 3 con área responsable. Si el informe no nombra las tres causas con su "
            "área, no cuenta.",
            "F4",
            "Tres, con nombre y área.",
            sin_cifra_todavia=True,
        ),
    ]

    # ── Aparte: anuladas, IA y veredictos ────────────────────────────────────
    anuladas = ig._anuladas(del_periodo)
    ia: dict[str, Any] = {"hay_tabla": True}
    try:
        ini = _inicio_del_dia_en_utc(desde)
        fin = _inicio_del_dia_en_utc(hasta + timedelta(days=1))
        llamadas, costo, glosas_ia = (
            db.query(
                func.count(AICallRecord.id),
                func.coalesce(func.sum(AICallRecord.cost_usd), 0),
                func.count(func.distinct(AICallRecord.glosa_id)),
            )
            .filter(AICallRecord.creado_en >= ini, AICallRecord.creado_en < fin)
            .one()
        )
        ia.update(
            llamadas=int(llamadas or 0),
            costo_usd=round(float(costo or 0), 4),
            glosas_con_llamadas=int(glosas_ia or 0),
        )
    except (OperationalError, ProgrammingError):
        db.rollback()
        ia = {"hay_tabla": False}
    aparte = {
        "anuladas": {"glosas": anuladas["glosas"], "valor": _pesos(anuladas["valor"])},
        "ia": ia,
        "veredicto": veredictos,
    }

    # ── Cuadre 1: el total por pagador es igual al informe de Gestión ────────
    n_sql, suma_sql = (
        db.query(func.count(GlosaRecord.id), func.coalesce(func.sum(GlosaRecord.valor_objetado), 0))
        .filter(ig.cuentan(), ig.del_periodo(desde, hasta))
        .one()
    )
    n_sql, valor_sql, valor_informe = int(n_sql or 0), _pesos(suma_sql), _pesos(t["glosado"])
    n_pagadores = sum(g.glosas for g in repartos["por_pagador"])
    v_pagadores = sum((g.valor for g in repartos["por_pagador"]), Decimal("0.00"))
    repartos_exactos = all(
        sum((g.valor for g in grupo), Decimal(0)) == glosado
        and sum(g.glosas for g in grupo) == glosas
        for grupo in repartos.values()
    )
    c1 = Cuadre(
        "El total por pagador es igual al informe de Gestión",
        cuadra=(
            n_pagadores == glosas == n_sql
            and abs(v_pagadores - valor_informe) <= TOLERANCIA_PESOS
            and abs(v_pagadores - valor_sql) <= TOLERANCIA_PESOS
            and repartos_exactos
        ),
        renglones=[
            (
                f"suma de los {len(repartos['por_pagador'])} pagadores",
                f"{n_pagadores} · {v_pagadores}",
            ),
            ("informe de Gestión (informe_gestion._totales)", f"{glosas} · {valor_informe}"),
            ("SQL con las condiciones de Gestión", f"{n_sql} · {valor_sql}"),
            (
                "cada reparto (mes, pagador, causal, estado) suma el total",
                "sí" if repartos_exactos else "NO",
            ),
        ],
    )

    # ── Cuadre 2: la suma de los ítems es igual al total de las glosas ───────
    c2 = Cuadre(
        "La suma de los ítems es igual al total de las glosas",
        cuadra=not descuadradas and abs(valor_items - glosado) <= TOLERANCIA_PESOS,
        renglones=[
            (
                "ítems (los conceptos; la glosa sin conceptos cuenta como uno)",
                f"{items} · {valor_items}",
            ),
            ("glosas", f"{glosas} · {glosado}"),
            ("glosas cuyos conceptos no suman su valor", str(len(descuadradas))),
        ],
    )

    # ── Cuadre 3: el estado de cada glosa cierra con su fecha ────────────────
    suma_estados = sum(g.glosas for g in repartos["por_estado_del_plazo"])
    c3 = Cuadre(
        "El estado de cada glosa cierra con su fecha",
        cuadra=(suma_estados == glosas),
        renglones=[(g.clave, str(g.glosas)) for g in repartos["por_estado_del_plazo"]]
        + [("suma", str(suma_estados))],
        nota=(
            f"Día del corte: {dia_de_corte:%d/%m/%Y}. Cada glosa queda en un solo estado; "
            "las que no tienen las fechas van aparte, sin estimar."
        ),
    )

    # ── Comprobación 1: toda la tabla, contra SELECT COUNT(*) ────────────────
    total_tabla = int(db.execute(text("SELECT COUNT(*) FROM historial")).scalar() or 0)
    todas = db.query(
        GlosaRecord.estado,
        GlosaRecord.fecha_recepcion,
        GlosaRecord.creado_en,
        GlosaRecord.valor_objetado,
    ).all()
    montones = _montones(todas, desde, hasta)
    en_la_base = montones.get("en la línea base", Grupo("en la línea base"))
    suma = sum(g.glosas for g in montones.values())
    k1 = Cuadre(
        f"Toda la tabla historial, contra SELECT COUNT(*): {total_tabla} renglones",
        cuadra=(suma == total_tabla and en_la_base.glosas == glosas),
        renglones=[(g.clave, str(g.glosas)) for g in _ordenar_montones(montones)]
        + [("suma", str(suma))],
        nota=(
            ""
            if en_la_base.glosas == glosas
            else f"El montón «en la línea base» tiene {en_la_base.glosas} y la consulta de "
            f"casos trae {glosas}."
        ),
    )

    # ── Comprobación 2: lo que debe decir CONTAR_GLOSAS_POR_FAMILIA --dias 365 ─
    # El mismo filtro de tools/contar_glosas_por_familia.py: todo lo cargado al
    # motor en los últimos 365 días, sin quitar nada.
    hace_365 = datetime.now(timezone.utc) - timedelta(days=365)
    cargadas = (
        db.query(
            GlosaRecord.estado,
            GlosaRecord.fecha_recepcion,
            GlosaRecord.creado_en,
            GlosaRecord.valor_objetado,
        )
        .filter(GlosaRecord.creado_en >= hace_365)
        .all()
    )
    montones_365 = _montones(cargadas, desde, hasta)
    suma_365 = sum(g.glosas for g in montones_365.values())
    valor_365 = sum((_pesos(v) for *_, v in cargadas), Decimal(0))
    k2 = Cuadre(
        f"Lo que debe decir CONTAR_GLOSAS_POR_FAMILIA --dias 365: {len(cargadas)} conceptos, "
        f"{a_texto(valor_365)}",
        cuadra=(suma_365 == len(cargadas)),
        renglones=[(g.clave, str(g.glosas)) for g in _ordenar_montones(montones_365)]
        + [("suma", str(suma_365))],
        nota=(
            "Córralo enseguida y compare: el total de conceptos y el de pesos tienen que ser "
            "iguales (si entra una glosa nueva en el medio, sube en uno)."
        ),
    )

    return LineaBase(
        desde=desde,
        hasta=hasta,
        corte=corte,
        base=base,
        base_corta=base_corta,
        glosas=glosas,
        facturas=t["facturas"],
        glosado=glosado,
        indicadores=indicadores,
        repartos=repartos,
        aparte=aparte,
        cuadres=[c1, c2, c3],
        comprobaciones=[k1, k2],
        descuadradas=descuadradas,
    )


# ═══════════════════ Pantalla y archivos ═══════════════════════════════════


def _cifra_en_claro(i: Indicador) -> str:
    if i.sin_cifra_todavia:
        return f"SIN CIFRA TODAVÍA ({i.unidad})"
    if i.cifra is None:
        cifra = "sin dato (no se estima)"
    elif i.unidad == "glosas":
        cifra = _n(int(i.cifra), "glosa", "glosas")
    else:
        cifra = f"{i.cifra} {i.unidad}"
    if i.valor_pesos is not None:
        cifra += f" · {a_texto(i.valor_pesos)}"
    return cifra


def _bloque(titulo: str, revisiones: list[Cuadre]) -> list[str]:
    lineas = ["", titulo]
    for n, c in enumerate(revisiones, start=1):
        lineas += ["", f"  {n}. {c.nombre}"]
        lineas += [f"     {k:<62} {v:>16}" for k, v in c.renglones]
        lineas.append("     Resultado: " + ("cuadra" if c.cuadra else "NO CUADRA"))
        if c.nota:
            lineas.append(f"     {c.nota}")
    return lineas


def en_pantalla(lb: LineaBase, que: str) -> str:
    raya = "=" * 78
    lineas = [
        raya,
        f"LÍNEA BASE DE LAS GLOSAS — {que}",
        raya,
        f"Base: {lb.base}, abierta en SOLO LECTURA",
        f"Rango: {lb.desde:%d/%m/%Y} a {lb.hasta:%d/%m/%Y}, por la fecha de llegada de la glosa",
        f"Fecha de corte: {lb.corte:%d/%m/%Y %H:%M} (hora de Bogotá)",
        f"Total de registros: {_n(lb.glosas, 'glosa', 'glosas')} · {a_texto(lb.glosado)} "
        f"· {_n(lb.facturas, 'factura', 'facturas')}",
        "(solo cuentas y sumas: ningún dato del paciente)",
        "",
        "LAS SIETE CIFRAS (plan único, Parte V, sección 17)",
    ]
    for i in lb.indicadores:
        lineas.append(f"  {i.numero}. {i.nombre}: {_cifra_en_claro(i)}   [{i.fuente}]")
        lineas.append(f"     {i.detalle}")
        lineas.append(f"     Meta: {i.meta}")
    lineas += _bloque("LOS TRES CUADRES (los del plan)", lb.cuadres)
    if lb.descuadradas:
        ids = ", ".join(f"#{n}" for n in lb.descuadradas[:20])
        mas = f" y {len(lb.descuadradas) - 20} más" if len(lb.descuadradas) > 20 else ""
        lineas.append(f"     Revise en el motor las glosas {ids}{mas} (esto no va a los archivos).")
    lineas += _bloque("LAS DOS COMPROBACIONES (F0)", lb.comprobaciones)
    ia = lb.aparte["ia"]
    lineas += ["", "APARTE (no son de las siete)"]
    lineas.append(
        f"  Anuladas: {_n(lb.aparte['anuladas']['glosas'], 'glosa', 'glosas')} · "
        f"{a_texto(lb.aparte['anuladas']['valor'])}"
    )
    if ia.get("hay_tabla"):
        lineas.append(
            f"  IA: {_n(ia['llamadas'], 'llamada', 'llamadas')}, US$ {ia['costo_usd']} en "
            f"{_n(ia['glosas_con_llamadas'], 'glosa', 'glosas')}"
        )
    else:
        lineas.append("  IA: la base no tiene la tabla ai_calls")
    v = lb.aparte["veredicto"]
    lineas.append(
        f"  Veredicto del escrito: {v['LISTO']} LISTO, {v['NO_LISTO']} NO LISTO, "
        f"{v['sin calificar']} sin calificar"
    )
    return "\n".join(lineas)


def _texto(v: Any) -> str:
    return "" if v is None else str(v)


def a_csv(lb: LineaBase) -> bytes:
    """El CSV: un renglón por cifra, por grupo, por cuadre y por comprobación."""
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    w.writerow(["seccion", "clave", "glosas", "valor_pesos", "cifra", "unidad", "detalle", "meta"])
    w.writerow(["corte", "fecha de corte", "", "", "", "", lb.corte.isoformat(), ""])
    w.writerow(["rango", "desde", "", "", "", "", lb.desde.isoformat(), ""])
    w.writerow(["rango", "hasta", "", "", "", "", lb.hasta.isoformat(), ""])
    w.writerow(["total", "total de registros", lb.glosas, lb.glosado, "", "", "", ""])
    for i in lb.indicadores:
        w.writerow(
            [
                "indicador",
                f"{i.numero} · {i.nombre}",
                "",
                _texto(i.valor_pesos),
                "" if i.sin_cifra_todavia else _texto(i.cifra),
                i.unidad,
                f"[{i.fuente}] {i.detalle}",
                i.meta,
            ]
        )
    for seccion, grupos in lb.repartos.items():
        for g in grupos:
            w.writerow([seccion, g.clave, g.glosas, g.valor, "", "", "", ""])
    an = lb.aparte["anuladas"]
    w.writerow(["aparte", "anuladas", an["glosas"], an["valor"], "", "", "", ""])
    ia = lb.aparte["ia"]
    if ia.get("hay_tabla"):
        w.writerow(["aparte", "ia · llamadas", "", "", ia["llamadas"], "llamadas", "", ""])
        w.writerow(["aparte", "ia · costo", "", "", ia["costo_usd"], "USD", "", ""])
        w.writerow(
            ["aparte", "ia · glosas con llamadas", ia["glosas_con_llamadas"], "", "", "", "", ""]
        )
    for k, n in lb.aparte["veredicto"].items():
        w.writerow(["aparte", f"veredicto · {k}", n, "", "", "", "", ""])
    for nombre, revisiones in (("cuadre", lb.cuadres), ("comprobacion", lb.comprobaciones)):
        for n, c in enumerate(revisiones, start=1):
            for clave, valor in c.renglones:
                w.writerow([f"{nombre} {n}", clave, "", "", "", "", valor, ""])
            w.writerow(
                [f"{nombre} {n}", "resultado", "", "", "", "", "cuadra" if c.cuadra else "NO", ""]
            )
    return buf.getvalue().encode("utf-8-sig")


def _commit() -> str:
    try:
        r = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=RAIZ,
            capture_output=True,
            text=True,
            timeout=10,
        )
        return r.stdout.strip() or "sin dato"
    except (OSError, subprocess.SubprocessError):
        return "sin dato"


def a_json(lb: LineaBase, nombre_csv: str, huella_csv: str, *, intermedia: bool) -> bytes:
    def plata(v: Optional[Decimal]) -> Optional[str]:
        return None if v is None else f"{v:.2f}"

    def revision(c: Cuadre) -> dict:
        return {"nombre": c.nombre, "cuadra": c.cuadra, "renglones": c.renglones, "nota": c.nota}

    datos = {
        "tipo": (
            "medición intermedia: no es la línea base y no la reemplaza"
            if intermedia
            else "línea base"
        ),
        "que_es": (
            "Línea base de las glosas del Motor de Glosas HUS (F0 del plan único, "
            "01-12-2026): la foto del antes. Se congela una vez y no se vuelve a correr "
            "hasta la fecha de comparación."
        ),
        "fecha_de_corte": lb.corte.isoformat(),
        "rango": {
            "desde": lb.desde.isoformat(),
            "hasta": lb.hasta.isoformat(),
            "criterio": CONSULTAS["casos"],
        },
        "total_de_registros": lb.glosas,
        "total": {"glosas": lb.glosas, "facturas": lb.facturas, "glosado": plata(lb.glosado)},
        "hash": {"csv": nombre_csv, "sha256": huella_csv},
        "quien_definio_las_siete_cifras": QUIEN_DEFINIO_LAS_CIFRAS,
        "indicadores": [
            {
                "numero": i.numero,
                "nombre": i.nombre,
                "cifra": None if i.sin_cifra_todavia else i.cifra,
                "unidad": i.unidad,
                "valor_pesos": plata(i.valor_pesos),
                "sin_cifra_todavia": i.sin_cifra_todavia,
                "fuente": i.fuente,
                "detalle": i.detalle,
                "como_se_cuenta": i.como_se_cuenta,
                "meta": i.meta,
            }
            for i in lb.indicadores
        ],
        "consultas": CONSULTAS,
        "repartos": {
            k: [{"clave": g.clave, "glosas": g.glosas, "valor": plata(g.valor)} for g in v]
            for k, v in lb.repartos.items()
        },
        "aparte": {
            "anuladas": {
                "glosas": lb.aparte["anuladas"]["glosas"],
                "valor": plata(lb.aparte["anuladas"]["valor"]),
            },
            "ia": lb.aparte["ia"],
            "veredicto": lb.aparte["veredicto"],
        },
        "cuadres": [revision(c) for c in lb.cuadres],
        "comprobaciones": [revision(c) for c in lb.comprobaciones],
        "base": {"cual": lb.base_corta, "solo_lectura": True},
        "programa": {"archivo": "tools/linea_base_glosas.py", "commit": _commit()},
        "reglas": [
            "Solo agregados (COUNT, SUM, AVG): sin nombres, cédulas, facturas ni correos.",
            "La base se abrió en solo lectura.",
            "Los valores en pesos van como texto con dos decimales, para que las sumas den "
            "exactas.",
        ],
    }
    return (json.dumps(datos, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def _sha256(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def nombres_de_archivo(
    desde: date, hasta: date, *, intermedia: bool = False, corte: Optional[datetime] = None
) -> tuple[str, str, str]:
    if intermedia:
        momento = (corte or datetime.now()).strftime("%Y%m%d_%H%M")
        base = f"{PREFIJO_INTERMEDIA}_{desde:%Y-%m-%d}_a_{hasta:%Y-%m-%d}_corte_{momento}"
    else:
        base = f"{PREFIJO}_{desde:%Y-%m-%d}_a_{hasta:%Y-%m-%d}"
    return f"{base}.csv", f"{base}.json", f"{base}.sha256"


def ya_congelada(*carpetas: Path) -> Optional[Path]:
    """La línea base congelada que ya exista en alguna de esas carpetas."""
    for carpeta in carpetas:
        if carpeta.is_dir():
            for archivo in sorted(carpeta.glob(f"{PREFIJO}_*.json")):
                return archivo
    return None


def guardar(lb: LineaBase, salida: Path, *, intermedia: bool = False) -> list[Path]:
    """Escribe el CSV, el JSON y el .sha256. Primero con nombre provisional, y
    se renombran al final: si algo se corta, no queda una línea base a medias
    con cara de congelada."""
    salida.mkdir(parents=True, exist_ok=True)
    n_csv, n_json, n_sha = nombres_de_archivo(
        lb.desde, lb.hasta, intermedia=intermedia, corte=lb.corte
    )
    datos_csv = a_csv(lb)
    datos_json = a_json(lb, n_csv, _sha256(datos_csv), intermedia=intermedia)
    datos_sha = f"{_sha256(datos_csv)}  {n_csv}\n{_sha256(datos_json)}  {n_json}\n".encode("utf-8")
    hechos = []
    for nombre, datos in ((n_csv, datos_csv), (n_sha, datos_sha), (n_json, datos_json)):
        provisional = salida / f".{nombre}.a-medias"
        provisional.write_bytes(datos)
        final = salida / nombre
        os.replace(provisional, final)
        hechos.append(final)
    return hechos


def comprobar_huellas(archivo_sha: Path) -> list[tuple[str, bool]]:
    """Lo mismo que `sha256sum -c`: cada archivo del .sha256 contra su huella."""
    resultado = []
    for linea in archivo_sha.read_text(encoding="utf-8").splitlines():
        if not linea.strip():
            continue
        huella, nombre = linea.split("  ", 1)
        archivo = archivo_sha.parent / nombre
        resultado.append((nombre, archivo.is_file() and _sha256(archivo.read_bytes()) == huella))
    return resultado


def revisar_que_no_haya_datos_personales(*bloques: bytes) -> list[str]:
    """Lo que tenga forma de factura, cédula o correo en los nombres de los
    archivos (regla 1). Las fechas, los valores y las huellas no cuentan."""
    malos = []
    for datos in bloques:
        texto = datos.decode("utf-8-sig")
        for clave in re.findall(r'"clave": "([^"]*)"', texto):
            if _DATO_PERSONAL.search(clave):
                malos.append(clave)
        for renglon in csv.reader(io.StringIO(texto), delimiter=";"):
            if len(renglon) > 1 and renglon[0] in _SECCIONES_CON_NOMBRES:
                if _DATO_PERSONAL.search(renglon[1]):
                    malos.append(renglon[1])
    return malos


# ═══════════════════ Arranque ══════════════════════════════════════════════


def _fecha(texto: str) -> date:
    try:
        return date.fromisoformat(texto)
    except ValueError:
        raise argparse.ArgumentTypeError(f"«{texto}» no es una fecha AAAA-MM-DD") from None


def main(
    argv: Optional[list[str]] = None,
    *,
    url: Optional[str] = None,
    corte: Optional[datetime] = None,
) -> int:
    from app.core.tz import ahora_bogota

    # En una consola de Windows con otra página de códigos, una letra rara no
    # puede tumbar la corrida: se cambia por «?».
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    hoy = (corte or ahora_bogota()).date()
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--desde", type=_fecha, default=DESDE_POR_DEFECTO, help="AAAA-MM-DD")
    parser.add_argument("--hasta", type=_fecha, default=hoy, help="AAAA-MM-DD (hoy)")
    que = parser.add_mutually_exclusive_group()
    que.add_argument("--congelar", action="store_true", help="congela la línea base, una vez")
    que.add_argument(
        "--intermedia", action="store_true", help="guarda una medición intermedia, con otro nombre"
    )
    parser.add_argument(
        "--salida",
        type=Path,
        default=CARPETA_DEL_REPOSITORIO,
        help="carpeta donde se guarda (por defecto data/linea_base del repositorio)",
    )
    args = parser.parse_args(argv)

    if args.hasta < args.desde:
        print(f"La fecha --hasta ({args.hasta}) va antes de --desde ({args.desde}).")
        return SALE_SIN_BASE
    if args.hasta > hoy:
        print(f"La fecha --hasta ({args.hasta}) pasa de hoy ({hoy}): no hay glosas del futuro.")
        return SALE_SIN_BASE
    if args.congelar:
        previa = ya_congelada(CARPETA_DEL_REPOSITORIO, args.salida)
        if previa is not None:
            print(
                f"Ya hay una línea base congelada: {previa}\n"
                "Se congela una sola vez y no se vuelve a correr hasta la fecha de "
                "comparación. Para medir antes: --intermedia (plan único, 01-12-2026)."
            )
            return SALE_YA_CONGELADA

    try:
        url = url or url_de_la_base()
        print(f"Leyendo en solo lectura: {describir_base(url)}…", flush=True)
        motor = abrir_en_lectura(url)
        from sqlalchemy.orm import Session

        try:
            with Session(motor) as db:
                lb = contar(
                    db,
                    args.desde,
                    args.hasta,
                    base=describir_base(url),
                    base_corta=describir_base(url, completa=False),
                    corte=corte,
                )
        finally:
            motor.dispose()
    except SinBase as e:
        print(f"\n{e}")
        return SALE_SIN_BASE
    except Exception as e:  # noqa: BLE001 — la base caída o ilegible se dice en claro
        print(f"\nNo se pudo leer la base: {type(e).__name__}: {e}")
        return SALE_SIN_BASE

    titulo = (
        "SE VA A CONGELAR"
        if args.congelar
        else "MEDICIÓN INTERMEDIA (no es la línea base)"
        if args.intermedia
        else "ENSAYO (no se guarda nada)"
    )
    print(en_pantalla(lb, titulo))
    if lb.glosas == 0:
        print(f"\nNo hay glosas del {args.desde:%d/%m/%Y} al {args.hasta:%d/%m/%Y}. No se guarda.")
        return SALE_SIN_GLOSAS
    if not lb.cuadra:
        print(
            "\nAlgún cuadre o comprobación NO da. No se guarda nada: hay que resolverlo "
            "antes (plan único, F0)."
        )
        return SALE_NO_CUADRA
    if not (args.congelar or args.intermedia):
        print("\nEnsayo: no se guardó nada. Para congelar, el mismo comando con --congelar.")
        return SALE_BIEN

    malos = revisar_que_no_haya_datos_personales(a_csv(lb))
    if malos:
        print(f"\nAlgo con forma de dato personal quedó en el CSV: {malos[:3]}. No se guarda.")
        return SALE_NO_CUADRA
    hechos = guardar(lb, args.salida, intermedia=args.intermedia)
    sha = next(h for h in hechos if h.suffix == ".sha256")
    print(
        "\n"
        + ("MEDICIÓN INTERMEDIA GUARDADA" if args.intermedia else "CONGELADA")
        + ". Estos tres archivos se suben al chat para dejarlos en el repositorio:"
    )
    for archivo in hechos:
        print(f"   {archivo}")
    print("Huellas comprobadas (como sha256sum -c):")
    for nombre, bien in comprobar_huellas(sha):
        print(f"   {nombre}: {'OK' if bien else 'NO COINCIDE'}")
    return SALE_BIEN


if __name__ == "__main__":
    sys.exit(main())
