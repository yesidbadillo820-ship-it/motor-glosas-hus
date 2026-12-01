"""La línea base de las glosas: la foto del «antes» (F0 del plan único, 01-12-2026).

Yesid, 01-12-2026: «tools/linea_base_glosas.py que lee la base del .env en solo
lectura y deja CSV, JSON y .sha256 en data/linea_base/. Parámetros --desde
2026-01-01 --hasta (hoy). Tres reglas: solo agregados sin nombres ni cédulas ni
facturas; abre la base en lectura; el JSON lleva fecha de corte, rango, total y
hash. Se congela una vez y no se vuelve a correr.»

Las cinco consultas (A, B, C, D y E) son las del plan, Parte V, tal como las mandó
Yesid. Solo cambian tres cosas, y cada una tiene su razón:
- el rango: «El rango de las cuatro primeras se cambia por --desde y --hasta; no
  toque nada más de la consulta»;
- la D: la devolución es `es_devolucion` con '1', 'S' o 'Y', como en
  app/api/routers/glosas_stats.py:2249 (lo pidió Yesid);
- la E: el motor de hoy guarda «RECHAZADO_PRE» y «RECHAZADO_POST», no «rechazado»
  (app/services/quality_gate/orchestrator.py:64). «Si el motor de hoy cambió algo,
  manda el código de hoy y se anota la diferencia.»

Las definiciones (Yesid, 01-12-2026): la glosa es una fila de `historial`; el ítem, una
fila de `conceptos_glosa`; el pagador, `eps` en mayúsculas y sin espacios («SIN
ENTIDAD» si viene vacía); la causal, `codigo_glosa` igual («SIN CODIGO»); en plazo es
`date(dictamen_generado_en) <= date(fecha_vencimiento)`. Las ANULADAS quedan fuera de
todo: se cuentan aparte. Para no tocar las consultas, las anuladas se sacan corriendo
la misma consulta solo con ellas y restando.

Los tres cuadres (Yesid, 01-12-2026):
1. contra el informe de Gestión, con el mismo rango y el mismo corte. Si no coincide,
   se muestran las dos cifras y la diferencia, y no se sigue;
2. dentro de la base, por glosa: los ítems de cada glosa contra su valor. Se informa,
   no se corrige: es la primera tarea de F2;
3. los plazos cierran: los montones de la consulta C, más las glosas sin
   fecha_vencimiento, suman el total.

Uso, en el PC del motor (C:\\motor-glosas\\repo), PowerShell normal, sin administrador:

    .\\tools\\LINEA_BASE_GLOSAS.cmd
        ENSAYO: las siete cifras, los tres cuadres y las dos comprobaciones. No guarda nada.
    .\\tools\\CONTAR_GLOSAS_POR_FAMILIA.cmd --dias 365
        La otra cuenta, para compararla con la comprobación 2.
    .\\tools\\LINEA_BASE_GLOSAS.cmd --congelar --salida "D:\\...\\LINEA BASE GLOSAS"
        CONGELA: deja el CSV, el JSON y el .sha256. Una sola vez.
    .\\tools\\LINEA_BASE_GLOSAS.cmd --intermedia --salida "D:\\...\\LINEA BASE GLOSAS"
        MEDICIÓN INTERMEDIA: otro nombre, y dice que no es la línea base.

Las reglas:
1. Solo agregados. Los únicos números sueltos que salen son los de las glosas que el
   cuadre 2 y el 3 piden nombrar (el número interno de la glosa, no la factura).
2. La base se abre en SOLO LECTURA (SQLite con «mode=ro»): no se escribe nada en ella,
   y si no existe no se crea. Las consultas del plan están escritas para SQLite, que
   es la base del PC.
3. El JSON lleva la fecha de corte, el rango, el total de registros y la huella del
   CSV. El .sha256 trae la huella de los dos archivos.
4. Si el cuadre 1, el 3 o una comprobación no da, no se guarda nada (sale con 3).
5. Si ya hay una línea base congelada, no se vuelve a congelar (sale con 4).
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

# ═══════════════════ Las cinco consultas del plan (Parte V) ════════════════
# Literales, menos el rango (y lo de la D y la E, arriba). `{y}` queda vacío en la
# consulta del plan; con las anuladas lleva «AND <anulada>», para restarlas.

_RANGO = (
    "date(COALESCE(fecha_recepcion, creado_en)) >= date(:desde)\n"
    "  AND date(COALESCE(fecha_recepcion, creado_en)) <= date(:hasta)"
)
_ANULADA = "UPPER(TRIM(COALESCE(estado,''))) = 'ANULADA'"

CONSULTA_A = (
    "SELECT COALESCE(NULLIF(TRIM(eps),''),'SIN ENTIDAD') AS pagador,\n"
    "       COALESCE(NULLIF(UPPER(TRIM(codigo_glosa)),''),'SIN CODIGO') AS causal,\n"
    "       COUNT(*) AS glosas,\n"
    "       SUM(COALESCE(valor_objetado,0))  AS valor_objetado,\n"
    "       SUM(COALESCE(valor_aceptado,0))  AS valor_aceptado,\n"
    "       SUM(COALESCE(valor_recuperado,0)) AS valor_recuperado\n"
    "FROM historial\n"
    f"WHERE {_RANGO}{{y}}\n"
    "GROUP BY 1,2\n"
    "ORDER BY valor_objetado DESC"
)
CONSULTA_B = (
    "SELECT COALESCE(eps,'SIN ENTIDAD') AS pagador,\n"
    "       COALESCE(estado,'SIN ESTADO') AS estado,\n"
    "       COALESCE(decision_eps,'SIN DECISION') AS decision,\n"
    "       COUNT(*) AS glosas,\n"
    "       SUM(COALESCE(valor_objetado,0)) AS valor_objetado\n"
    "FROM historial\n"
    f"WHERE {_RANGO}{{y}}\n"
    "GROUP BY 1,2,3"
)
CONSULTA_C = (
    "SELECT COALESCE(eps,'SIN ENTIDAD') AS pagador,\n"
    "  SUM(dictamen_generado_en IS NOT NULL AND fecha_vencimiento IS NOT NULL\n"
    "      AND date(dictamen_generado_en) <= date(fecha_vencimiento))        AS en_plazo,\n"
    "  SUM(dictamen_generado_en IS NOT NULL AND fecha_vencimiento IS NOT NULL\n"
    "      AND date(dictamen_generado_en) >  date(fecha_vencimiento))        AS tarde,\n"
    "  SUM(dictamen_generado_en IS NULL AND fecha_vencimiento IS NOT NULL\n"
    "      AND date('now') > date(fecha_vencimiento))                        AS vencidas_sin_dictamen,\n"
    "  COUNT(*) AS total\n"
    "FROM historial\n"
    f"WHERE {_RANGO}{{y}}\n"
    "GROUP BY 1"
)
CONSULTA_D = (
    "SELECT CASE WHEN UPPER(TRIM(COALESCE(es_devolucion,''))) IN ('1','S','Y') "
    "THEN 'SI' ELSE 'NO' END AS es_devolucion,\n"
    "       COUNT(*) AS glosas,\n"
    "       SUM(COALESCE(valor_objetado,0)) AS valor_objetado\n"
    "FROM historial\n"
    f"WHERE {_RANGO}{{y}}\n"
    "GROUP BY 1"
)
CONSULTA_E = (
    "SELECT COUNT(*) AS corridas,\n"
    "       ROUND(AVG(score_final),1) AS score_promedio,\n"
    "       SUM(CASE WHEN UPPER(estado) LIKE 'RECHAZADO%' THEN 1 ELSE 0 END) AS rechazados\n"
    "FROM quality_gate_runs"
)

#: Lo que cambió frente al plan, con el código que lo respalda.
DIFERENCIAS_CON_EL_PLAN = [
    "A, B, C y D: el rango «>= date('now','-12 months')» se cambió por --desde y --hasta "
    "(Yesid, 01-12-2026).",
    "D: «COALESCE(es_devolucion,0)» se cambió por «CASE WHEN UPPER(TRIM(COALESCE("
    "es_devolucion,''))) IN ('1','S','Y') THEN 'SI' ELSE 'NO' END», como el motor en "
    "app/api/routers/glosas_stats.py:2249 (Yesid, 01-12-2026).",
    "E: «estado='rechazado'» se cambió por «UPPER(estado) LIKE 'RECHAZADO%'»: el motor de "
    "hoy guarda RECHAZADO_PRE y RECHAZADO_POST (app/services/quality_gate/orchestrator.py:64).",
    "Las anuladas se sacan corriendo la misma consulta solo con ellas y restando: la "
    "consulta no se toca (definición «Fuera de todo», Yesid, 01-12-2026).",
    "Los grupos por pagador se juntan en mayúsculas y sin espacios, como dice la "
    "definición; los totales no cambian.",
]

QUIEN_DEFINIO_LAS_CIFRAS = (
    "Yesid, 01-12-2026: el plan único, Parte V (las cinco consultas, literales) y sus "
    "definiciones. Lo que el plan no decide y espera a Yesid: las copias ocultas, la hora "
    "del corte, el montón «sin dictamen, todavía en plazo» y qué estados son «respondidas»."
)

#: Los estados de una glosa respondida: los de «contestada» del informe de Gestión,
#: sin `radicado_en`, que la consulta B no trae (lo propuso Claude; espera a Yesid).
ESTADOS_RESPONDIDA = (
    "RESPONDIDA",
    "LEVANTADA",
    "ACEPTADA",
    "PARCIALMENTE_ACEPTADA",
    "RATIFICADA",
    "CONCILIADA",
)

# El estado del plazo de cada glosa (cuadre 3): los de la consulta C y los dos que
# faltan para cerrar.
EN_PLAZO = "en plazo"
TARDE = "tarde"
VENCIDA = "vencidas sin dictamen"
PENDIENTE = "sin dictamen, todavía en plazo (el plan no lo nombra)"
SIN_FECHA = "sin fecha_vencimiento"
ESTADOS_DEL_PLAZO = (EN_PLAZO, TARDE, VENCIDA, PENDIENTE, SIN_FECHA)
_CLASE_DEL_PLAZO = (
    "SELECT id, CASE\n"
    "  WHEN fecha_vencimiento IS NULL THEN 'sin_fecha'\n"
    "  WHEN dictamen_generado_en IS NOT NULL\n"
    "       AND date(dictamen_generado_en) <= date(fecha_vencimiento) THEN 'en_plazo'\n"
    "  WHEN dictamen_generado_en IS NOT NULL\n"
    "       AND date(dictamen_generado_en) > date(fecha_vencimiento) THEN 'tarde'\n"
    "  WHEN dictamen_generado_en IS NULL\n"
    "       AND date('now') > date(fecha_vencimiento) THEN 'vencida'\n"
    "  ELSE 'pendiente' END AS clase\n"
    "FROM historial\n"
    f"WHERE {_RANGO} AND NOT ({_ANULADA})"
)
_NOMBRE_DE_LA_CLASE = {
    "en_plazo": EN_PLAZO,
    "tarde": TARDE,
    "vencida": VENCIDA,
    "pendiente": PENDIENTE,
    "sin_fecha": SIN_FECHA,
}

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
_SECCIONES_CON_NOMBRES = ("consulta A", "consulta B", "consulta C", "por_pagador", "por_causal")
SUSTITUTO_DEL_PAGADOR = "PAGADOR CON UN DATO PERSONAL EN EL NOMBRE"


class SinBase(Exception):
    """No está la base, o no se puede abrir en solo lectura."""


# ═══════════════════ La base, en solo lectura ══════════════════════════════


def url_de_la_base() -> str:
    """La base que dice el .env de la carpeta del motor, la misma del servidor."""
    from app.core.config import get_settings

    return get_settings().database_url


def _url(url: str):
    from sqlalchemy.engine import make_url

    return make_url(url)


def ruta_sqlite(url: str) -> Path:
    """La ruta del archivo de la base SQLite. Las consultas del plan son de SQLite."""
    u = _url(url)
    if not u.drivername.startswith("sqlite"):
        raise SinBase(
            f"La base es {u.drivername}: las consultas del plan están escritas para "
            "SQLite, que es la base del PC del motor."
        )
    if not u.database or u.database == ":memory:":
        raise SinBase("La base del .env es de memoria: ahí no hay glosas que contar.")
    ruta = Path(u.database)
    # Relativa, se lee como la lee el motor, que arranca en la raíz del repositorio.
    return ruta if ruta.is_absolute() else (RAIZ / ruta).resolve()


def describir_base(url: str, completa: bool = True) -> str:
    """Qué base se lee. Para los archivos que van al repositorio (`completa=False`),
    solo el nombre del archivo, sin la ruta."""
    ruta = ruta_sqlite(url)
    return f"{ruta if completa else ruta.name} (SQLite)"


def abrir_en_lectura(url: str):
    """Un motor de SQLAlchemy que solo puede leer. No crea la base si no existe."""
    from sqlalchemy import create_engine

    ruta = ruta_sqlite(url)
    if not ruta.is_file() or ruta.stat().st_size == 0:
        raise SinBase(
            f"No está la base del motor en {ruta}, o está vacía. Córralo en la carpeta "
            "donde corre el motor (C:\\motor-glosas\\repo)."
        )
    uri = ruta.as_uri() + "?mode=ro"

    def conectar():
        return sqlite3.connect(uri, uri=True, timeout=30, check_same_thread=False)

    return create_engine("sqlite://", creator=conectar)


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


def _normal(texto: Optional[str], vacio: str) -> str:
    """En mayúsculas y sin espacios a los lados; vacío, el rótulo del plan."""
    limpio = (texto or "").strip().upper()
    return limpio or vacio


def _nombre_limpio(nombre: str) -> str:
    """El nombre de un pagador, sin nada con forma de dato personal (regla 1)."""
    return SUSTITUTO_DEL_PAGADOR if _DATO_PERSONAL.search(nombre or "") else nombre


@dataclass
class Grupo:
    clave: str
    glosas: int = 0
    valor: Decimal = Decimal("0.00")
    aceptado: Decimal = Decimal("0.00")
    recuperado: Decimal = Decimal("0.00")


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
    #: Si no cuadra, ¿frena el congelado? El cuadre 2 solo informa.
    frena: bool = True
    #: Números de glosa que el cuadre nombra: [(número, detalle)].
    glosas: list[tuple[int, str]] = field(default_factory=list)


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
    consultas: dict[str, list[dict]]
    aparte: dict[str, Any]
    cuadres: list[Cuadre]
    comprobaciones: list[Cuadre]
    avisos: list[str] = field(default_factory=list)

    @property
    def cuadra(self) -> bool:
        return all(c.cuadra or not c.frena for c in self.cuadres + self.comprobaciones)


def _corte_en_bogota(corte: Optional[datetime]) -> datetime:
    """El momento del corte, en hora de Bogotá y sin microsegundos. Va aparte de
    `contar` para que la guardia de los lectores de pesos no confunda este
    `.replace` de una fecha con uno de separadores (test_un_solo_lector_de_pesos)."""
    from app.core.tz import TZ_BOGOTA, ahora_bogota

    momento = (corte or ahora_bogota()).astimezone(TZ_BOGOTA)
    return momento.replace(microsecond=0)


def _dia_del_plan(recepcion: Any, creado: Any) -> Optional[date]:
    """`date(COALESCE(fecha_recepcion, creado_en))`, como lo calcula SQLite: la
    fecha de llegada o, sin ella, el día de la carga en hora universal."""
    valor = recepcion if recepcion is not None else creado
    if isinstance(valor, datetime):
        return valor.date()
    return valor if isinstance(valor, date) else None


def _correr(db, sql: str, desde: date, hasta: date, *, solo_anuladas: bool = False):
    from sqlalchemy import text

    consulta = sql.replace("{y}", f"\n  AND {_ANULADA}" if solo_anuladas else "")
    return db.execute(
        text(consulta), {"desde": desde.isoformat(), "hasta": hasta.isoformat()}
    ).fetchall()


def _menos(lit: list, anuladas: list, llave) -> list[tuple]:
    """Los renglones de una consulta sin las anuladas: resta, por llave, lo que dio
    la misma consulta solo con ellas."""
    quitar = {llave(r): r for r in anuladas}
    salida = []
    for r in lit:
        a = quitar.get(llave(r))
        if a is None:
            salida.append(tuple(r))
            continue
        salida.append(
            tuple(
                (x or 0) - (y or 0)
                if isinstance(x, (int, float)) and not isinstance(x, bool)
                else x
                for x, y in zip(r, a)
            )
        )
    return salida


def _montones(filas, desde: date, hasta: date) -> dict[str, Grupo]:
    """Cada renglón de `historial` en un montón, con el criterio del plan."""
    montones: dict[str, Grupo] = {}
    for estado, recepcion, creado, valor in filas:
        if (estado or "").strip().upper() == "ANULADA":
            clave = "anuladas (fuera de todo)"
        else:
            dia = _dia_del_plan(recepcion, creado)
            if dia is None:
                clave = "sin fecha de llegada ni de carga"
            elif dia < desde:
                clave = f"llegaron antes del {desde:%d/%m/%Y}"
            elif dia > hasta:
                clave = f"llegaron después del {hasta:%d/%m/%Y}"
            else:
                clave = "en la línea base"
        g = montones.setdefault(clave, Grupo(clave))
        g.glosas += 1
        g.valor += _pesos(valor)
    return montones


_ORDEN_DE_LOS_MONTONES = ("anuladas", "sin fecha", "antes", "después", "en la línea base")


def _ordenar_montones(montones: dict[str, Grupo]) -> list[Grupo]:
    def peso(g: Grupo) -> int:
        for i, inicio in enumerate(_ORDEN_DE_LOS_MONTONES):
            if inicio in g.clave:
                return i
        return len(_ORDEN_DE_LOS_MONTONES)

    return sorted(montones.values(), key=peso)


def contar(
    db,
    desde: date,
    hasta: date,
    *,
    base: str,
    base_corta: str,
    corte: Optional[datetime] = None,
) -> LineaBase:
    """Las cinco consultas, las siete cifras, los tres cuadres y las dos
    comprobaciones. No escribe nada."""
    from sqlalchemy import func, text
    from sqlalchemy.exc import OperationalError

    from app.models.db import GlosaRecord
    from app.services import informe_gestion as ig
    from app.services.causales_devolucion import es_causal_de_devolucion

    corte = _corte_en_bogota(corte)
    avisos: list[str] = []
    rango = {"desde": desde.isoformat(), "hasta": hasta.isoformat()}

    # ── Las cinco consultas del plan, y las mismas solo con las anuladas ─────
    a_lit = _correr(db, CONSULTA_A, desde, hasta)
    a_anu = _correr(db, CONSULTA_A, desde, hasta, solo_anuladas=True)
    b_lit = _correr(db, CONSULTA_B, desde, hasta)
    c_lit = _correr(db, CONSULTA_C, desde, hasta)
    c_anu = _correr(db, CONSULTA_C, desde, hasta, solo_anuladas=True)
    d_lit = _correr(db, CONSULTA_D, desde, hasta)
    d_anu = _correr(db, CONSULTA_D, desde, hasta, solo_anuladas=True)
    try:
        corridas, score, rechazados = db.execute(text(CONSULTA_E)).one()
        e = {
            "hay_tabla": True,
            "corridas": int(corridas or 0),
            "score_promedio": float(score) if score is not None else None,
            "rechazados": int(rechazados or 0),
        }
    except OperationalError:
        db.rollback()
        e = {"hay_tabla": False, "corridas": 0, "score_promedio": None, "rechazados": 0}
        avisos.append("La base no tiene la tabla quality_gate_runs: la consulta E da cero.")

    a = _menos(a_lit, a_anu, lambda r: (r[0], r[1]))
    c = _menos(c_lit, c_anu, lambda r: r[0])
    d = _menos(d_lit, d_anu, lambda r: r[0])
    b = [r for r in b_lit if (r[1] or "").strip().upper() != "ANULADA"]

    # ── Consulta A: pagador × causal, juntados en mayúsculas ─────────────────
    por_llave: dict[tuple[str, str], Grupo] = {}
    for pagador, causal, n, objetado, aceptado, recuperado in a:
        if not n:
            continue
        p = _nombre_limpio(_normal(pagador, "SIN ENTIDAD"))
        g = por_llave.setdefault((p, causal), Grupo(f"{p} · {causal}"))
        g.glosas += int(n)
        g.valor += _pesos(objetado)
        g.aceptado += _pesos(aceptado)
        g.recuperado += _pesos(recuperado)
    filas_a = sorted(por_llave.items(), key=lambda kv: (-kv[1].valor, kv[1].clave))
    glosas = sum(g.glosas for _, g in filas_a)
    glosado = sum((g.valor for _, g in filas_a), Decimal("0.00"))
    recuperado_total = sum((g.recuperado for _, g in filas_a), Decimal("0.00"))
    aceptado_total = sum((g.aceptado for _, g in filas_a), Decimal("0.00"))
    por_pagador: dict[str, Grupo] = {}
    por_causal: dict[str, Grupo] = {}
    for (p, causal), g in filas_a:
        for destino, llave in ((por_pagador, p), (por_causal, causal)):
            t = destino.setdefault(llave, Grupo(llave))
            t.glosas += g.glosas
            t.valor += g.valor
            t.aceptado += g.aceptado
            t.recuperado += g.recuperado

    def ordenados(grupos: dict[str, Grupo]) -> list[Grupo]:
        return sorted(grupos.values(), key=lambda g: (-g.valor, g.clave))

    # ── Consulta C (sin anuladas) ────────────────────────────────────────────
    c_por_pagador: dict[str, dict[str, int]] = {}
    for pagador, c_en_plazo, c_tarde, c_vencidas, c_total in c:
        p = _nombre_limpio(_normal(pagador, "SIN ENTIDAD"))
        t = c_por_pagador.setdefault(p, {"en_plazo": 0, "tarde": 0, "vencidas": 0, "total": 0})
        t["en_plazo"] += int(c_en_plazo or 0)
        t["tarde"] += int(c_tarde or 0)
        t["vencidas"] += int(c_vencidas or 0)
        t["total"] += int(c_total or 0)
    en_plazo = sum(t["en_plazo"] for t in c_por_pagador.values())
    tarde = sum(t["tarde"] for t in c_por_pagador.values())
    vencidas = sum(t["vencidas"] for t in c_por_pagador.values())
    total_c = sum(t["total"] for t in c_por_pagador.values())

    # ── Consulta D (sin anuladas) ────────────────────────────────────────────
    d_dict = {r[0]: (int(r[1] or 0), _pesos(r[2])) for r in d}
    devoluciones, valor_devoluciones = d_dict.get("SI", (0, Decimal("0.00")))
    total_d = sum(n for n, _ in d_dict.values())

    # ── Consulta B (sin anuladas) ────────────────────────────────────────────
    respondidas = ratificadas = 0
    for _pagador, estado, decision, n, _valor in b:
        if (estado or "").strip().upper() in ESTADOS_RESPONDIDA:
            respondidas += int(n or 0)
            if (decision or "").strip().upper() == "RATIFICADA":
                ratificadas += int(n or 0)
    en_estado_ratificada = sum(
        int(r[3] or 0) for r in b if (r[1] or "").strip().upper() == "RATIFICADA"
    )

    # ── Las glosas del rango, una por una (para los cuadres y lo de aparte) ──
    casos = db.execute(
        text(
            "SELECT id, factura, estado, codigo_glosa, valor_objetado FROM historial\n"
            f"WHERE {_RANGO} AND NOT ({_ANULADA})"
        ),
        rango,
    ).fetchall()
    ids = {r[0] for r in casos}
    facturas = len(
        {
            str(r[1]).strip().upper()
            for r in casos
            if r[1] and str(r[1]).strip().upper() not in ("", "N/A")
        }
    )
    ocultas = [r for r in casos if r[2] == "DUPLICADA_OCULTA"]
    por_causal_de = sum(1 for r in casos if es_causal_de_devolucion(r[3]))

    # Los ítems de cada glosa del rango (conceptos_glosa), renglón por renglón.
    items: dict[int, list[Decimal]] = {}
    for glosa_id, valor in db.execute(text("SELECT glosa_id, valor_objetado FROM conceptos_glosa")):
        if glosa_id in ids:
            items.setdefault(glosa_id, []).append(_pesos(valor))
    n_items = sum(len(v) for v in items.values())

    # ── Las siete cifras ─────────────────────────────────────────────────────
    con_plazo = en_plazo + tarde + vencidas
    if e["corridas"]:
        avisos.append(
            f"La consulta E trae {e['corridas']} corridas del gate: el plan dice que hoy debe "
            "dar cero, porque el gate está apagado. Revíselo antes de congelar."
        )
    indicadores = [
        Indicador(
            1,
            "Respondidas en plazo",
            _pct(en_plazo, con_plazo),
            "%",
            f"{en_plazo} de {con_plazo} (en plazo: {en_plazo}; tarde: {tarde}; vencidas sin "
            f"dictamen: {vencidas})",
            "en_plazo / (en_plazo + tarde + vencidas_sin_dictamen), de la consulta C: "
            "date(dictamen_generado_en) contra date(fecha_vencimiento).",
            "Consulta C",
            "Se fija cuando exista la cifra de partida; lo que no puede crecer es "
            "vencidas_sin_dictamen.",
        ),
        Indicador(
            2,
            "Glosas vencidas sin dictamen",
            vencidas,
            "glosas",
            "sin dictamen_generado_en y con fecha_vencimiento ya pasada (date('now'))",
            "Conteo absoluto, de la consulta C.",
            "Consulta C",
            "Cero al cierre de cada mes.",
        ),
        Indicador(
            3,
            "Ítems con evidencia citada",
            None if e["corridas"] else _pct(0, n_items),
            "%",
            f"0 de {_n(n_items, 'ítem', 'ítems')} verificados; consulta E: "
            f"{_n(e['corridas'], 'corrida', 'corridas')} del gate, "
            f"{_n(e['rechazados'], 'rechazada', 'rechazadas')}"
            + (
                f", score promedio {e['score_promedio']}" if e["score_promedio"] is not None else ""
            ),
            "verificados / ítems del dictamen. Ítem: una fila de conceptos_glosa de las glosas "
            "del rango. Hoy el gate está apagado y ningún ítem tiene sello: ese cero es la "
            "línea base de F2 y F6.",
            "Consulta E y los ítems",
            "≥ 90 %, el resto en «no verificado».",
        ),
        Indicador(
            4,
            "Tasa de ratificación",
            _pct(ratificadas, respondidas),
            "% de las respondidas",
            f"{ratificadas} de {_n(respondidas, 'respondida', 'respondidas')} con "
            f"decision_eps RATIFICADA; aparte, {_n(en_estado_ratificada, 'glosa', 'glosas')} "
            "en estado RATIFICADA",
            "decision_eps ratificada / respondidas, de la consulta B. Respondidas: estado "
            + ", ".join(ESTADOS_RESPONDIDA)
            + " (las contestadas del informe de Gestión).",
            "Consulta B",
            "Bajar; se compara, no se promete.",
        ),
        Indicador(
            5,
            "Valor recuperado",
            _pct(float(recuperado_total), float(glosado)),
            "% de lo objetado",
            f"{a_texto(recuperado_total)} recuperados de {a_texto(glosado)} objetados",
            "recuperado / objetado, de la consulta A.",
            "Consulta A",
            "Subir; se compara.",
            valor_pesos=recuperado_total,
        ),
        Indicador(
            6,
            "Peso de las devoluciones",
            _pct(devoluciones, total_d),
            "% de las glosas",
            f"{devoluciones} de {_n(total_d, 'glosa', 'glosas')} con es_devolucion 1, S o Y; "
            f"por valor, {_pct(float(valor_devoluciones), float(glosado)) or 0} %",
            "devoluciones / total, de la consulta D.",
            "Consulta D",
            "Bajar.",
            valor_pesos=valor_devoluciones,
        ),
        Indicador(
            7,
            "Causas raíz identificadas",
            None,
            "pendiente del informe de causa raíz (F4)",
            "Sin cifra todavía: sale del informe de F4, no de la base. Si el informe no nombra "
            "las tres causas con su área, no cuenta.",
            "Top 3 con área responsable.",
            "F4",
            "Tres, con nombre y área.",
            sin_cifra_todavia=True,
        ),
    ]

    # ── Cuadre 1: contra el informe de Gestión ───────────────────────────────
    n_ges, suma_ges = (
        db.query(func.count(GlosaRecord.id), func.coalesce(func.sum(GlosaRecord.valor_objetado), 0))
        .filter(ig.cuentan(), ig.del_periodo(desde, hasta))
        .one()
    )
    n_ges, valor_ges = int(n_ges or 0), _pesos(suma_ges)
    iguales = n_ges == glosas and abs(valor_ges - glosado) <= TOLERANCIA_PESOS
    renglones_1 = [
        ("la línea base (consulta A, sin anuladas)", f"{glosas} · {glosado}"),
        ("el informe de Gestión, mismo rango y corte", f"{n_ges} · {valor_ges}"),
        ("diferencia", f"{glosas - n_ges} · {glosado - valor_ges}"),
    ]
    nota_1 = ""
    if not iguales:
        filas = db.query(
            GlosaRecord.estado,
            GlosaRecord.fecha_recepcion,
            GlosaRecord.creado_en,
        ).all()
        solo_aqui_ocultas = solo_aqui_hora = solo_alla = 0
        for estado, recepcion, creado in filas:
            if (estado or "").strip().upper() == "ANULADA":
                continue
            dia_plan = _dia_del_plan(recepcion, creado)
            dia_ges = ig._dia_de_llegada(recepcion, creado)
            aqui = dia_plan is not None and desde <= dia_plan <= hasta
            alla = (
                estado != "DUPLICADA_OCULTA" and dia_ges is not None and desde <= dia_ges <= hasta
            )
            if aqui and not alla:
                if estado == "DUPLICADA_OCULTA":
                    solo_aqui_ocultas += 1
                else:
                    solo_aqui_hora += 1
            elif alla and not aqui:
                solo_alla += 1
        renglones_1 += [
            ("en la línea base y no en Gestión: copias ocultas", str(solo_aqui_ocultas)),
            ("en la línea base y no en Gestión: por la hora de la carga", str(solo_aqui_hora)),
            ("en Gestión y no en la línea base: por la hora de la carga", str(solo_alla)),
        ]
        nota_1 = (
            "No coincide: no se sigue. Gestión no cuenta las copias ocultas (PN-82) y lee "
            "creado_en en hora de Bogotá; la consulta del plan las cuenta y lo lee en hora "
            "universal. Lo decide Yesid."
        )
    c1 = Cuadre("Contra el informe de Gestión", cuadra=iguales, renglones=renglones_1, nota=nota_1)

    # ── Cuadre 2: dentro de la base, por glosa ───────────────────────────────
    cuadran = sin_items = 0
    no_cuadran: list[tuple[int, str]] = []
    for r in casos:
        suyos = items.get(r[0])
        if not suyos:
            sin_items += 1
            continue
        diferencia = sum(suyos, Decimal("0.00")) - _pesos(r[4])
        if abs(diferencia) < TOLERANCIA_PESOS:
            cuadran += 1
        else:
            no_cuadran.append((r[0], f"{diferencia:.2f}"))
    no_cuadran.sort()
    c2 = Cuadre(
        "Dentro de la base, por glosa: sus ítems contra su valor",
        cuadra=not no_cuadran,
        frena=False,
        renglones=[
            ("glosas cuyos ítems suman su valor", str(cuadran)),
            ("glosas cuyos ítems no suman su valor", str(len(no_cuadran))),
            ("glosas sin ningún ítem", str(sin_items)),
        ],
        nota=(
            "Se informa, no se corrige: el listado es la primera tarea de F2. "
            f"Ítems en las glosas del rango: {n_items}."
        ),
        glosas=no_cuadran,
    )

    # ── Cuadre 3: los plazos cierran ─────────────────────────────────────────
    conteo = {nombre: 0 for nombre in ESTADOS_DEL_PLAZO}
    sin_fecha: list[tuple[int, str]] = []
    for glosa_id, clase in db.execute(text(_CLASE_DEL_PLAZO), rango).fetchall():
        conteo[_NOMBRE_DE_LA_CLASE[clase]] += 1
        if clase == "sin_fecha":
            sin_fecha.append((glosa_id, "sin fecha_vencimiento"))
    sin_fecha.sort()
    suma_3 = sum(conteo.values())
    igual_a_c = (conteo[EN_PLAZO], conteo[TARDE], conteo[VENCIDA]) == (en_plazo, tarde, vencidas)
    c3 = Cuadre(
        "Los plazos cierran",
        cuadra=(suma_3 == total_c == glosas and igual_a_c),
        renglones=[
            ("en plazo + tarde + vencidas sin dictamen", str(en_plazo + tarde + vencidas)),
            ("sin fecha_vencimiento", str(conteo[SIN_FECHA])),
            ("total (consulta C, sin anuladas)", str(total_c)),
        ]
        + [(nombre, str(conteo[nombre])) for nombre in ESTADOS_DEL_PLAZO]
        + [("suma", str(suma_3))],
        nota=(
            "Las sin fecha_vencimiento son las que el reloj de F1 no puede vigilar."
            + (
                f" Sin el montón «{PENDIENTE}» faltan {conteo[PENDIENTE]} para el total."
                if conteo[PENDIENTE]
                else ""
            )
        ),
        glosas=sin_fecha,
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
            else f"El montón «en la línea base» tiene {en_la_base.glosas} y la consulta A "
            f"trae {glosas}."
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

    # ── Lo que se cuenta aparte ──────────────────────────────────────────────
    anuladas_n = sum(int(r[2] or 0) for r in a_anu)
    anuladas_v = sum((_pesos(r[3]) for r in a_anu), Decimal("0.00"))
    aparte = {
        "anuladas": {"glosas": anuladas_n, "valor": anuladas_v},
        "copias_ocultas": {
            "glosas": len(ocultas),
            "valor": sum((_pesos(r[4]) for r in ocultas), Decimal("0.00")),
        },
        "devoluciones_por_causal_de": por_causal_de,
        "aceptado": aceptado_total,
        "consulta_e": e,
    }
    if ocultas:
        avisos.append(
            f"Hay {_n(len(ocultas), 'copia oculta', 'copias ocultas')} (DUPLICADA_OCULTA) "
            "dentro de las consultas del plan: el informe de Gestión no las cuenta."
        )
    if por_causal_de != devoluciones:
        avisos.append(
            f"Devoluciones: {devoluciones} por es_devolucion (lo de hoy) y {por_causal_de} por "
            "causal DE (P-227, PN-73)."
        )

    consultas = {
        "A": [
            {
                "pagador": p,
                "causal": causal,
                "glosas": g.glosas,
                "valor_objetado": f"{g.valor:.2f}",
                "valor_aceptado": f"{g.aceptado:.2f}",
                "valor_recuperado": f"{g.recuperado:.2f}",
            }
            for (p, causal), g in filas_a
        ],
        "B": [
            {
                "pagador": _nombre_limpio(_normal(r[0], "SIN ENTIDAD")),
                "estado": r[1],
                "decision": r[2],
                "glosas": int(r[3] or 0),
                "valor_objetado": f"{_pesos(r[4]):.2f}",
            }
            for r in b
        ],
        "C": [{"pagador": p, **t} for p, t in sorted(c_por_pagador.items())],
        "D": [
            {"es_devolucion": k, "glosas": n, "valor_objetado": f"{v:.2f}"}
            for k, (n, v) in sorted(d_dict.items())
        ],
        "E": [e],
    }

    return LineaBase(
        desde=desde,
        hasta=hasta,
        corte=corte,
        base=base,
        base_corta=base_corta,
        glosas=glosas,
        facturas=facturas,
        glosado=glosado,
        indicadores=indicadores,
        repartos={"por_pagador": ordenados(por_pagador), "por_causal": ordenados(por_causal)},
        consultas=consultas,
        aparte=aparte,
        cuadres=[c1, c2, c3],
        comprobaciones=[k1, k2],
        avisos=avisos,
    )


# ═══════════════════ Pantalla y archivos ═══════════════════════════════════


def _cifra_en_claro(i: Indicador) -> str:
    if i.sin_cifra_todavia:
        return f"SIN CIFRA TODAVÍA ({i.unidad})"
    if i.cifra is None:
        cifra = "sin cifra (no se estima)"
    elif i.unidad == "glosas":
        cifra = _n(int(i.cifra), "glosa", "glosas")
    else:
        cifra = f"{i.cifra} {i.unidad}"
    if i.valor_pesos is not None:
        cifra += f" · {a_texto(i.valor_pesos)}"
    return cifra


def _lista(glosas: list[tuple[int, str]], tope: int = 30) -> str:
    texto = ", ".join(
        f"#{n}" if d == "sin fecha_vencimiento" else f"#{n} ({d})" for n, d in glosas[:tope]
    )
    if len(glosas) > tope:
        texto += f" y {len(glosas) - tope} más (todas en el JSON)"
    return texto


def _bloque(titulo: str, revisiones: list[Cuadre]) -> list[str]:
    lineas = ["", titulo]
    for n, c in enumerate(revisiones, start=1):
        lineas += ["", f"  {n}. {c.nombre}"]
        lineas += [f"     {k:<62} {v:>18}" for k, v in c.renglones]
        resultado = "cuadra" if c.cuadra else "NO CUADRA" if c.frena else "se informa"
        lineas.append(f"     Resultado: {resultado}")
        if c.nota:
            lineas.append(f"     {c.nota}")
        if c.glosas:
            lineas.append(f"     Glosas: {_lista(c.glosas)}")
    return lineas


def en_pantalla(lb: LineaBase, que: str) -> str:
    raya = "=" * 80
    lineas = [
        raya,
        f"LÍNEA BASE DE LAS GLOSAS — {que}",
        raya,
        f"Base: {lb.base}, abierta en SOLO LECTURA",
        f"Rango: {lb.desde:%d/%m/%Y} a {lb.hasta:%d/%m/%Y}, con "
        "date(COALESCE(fecha_recepcion, creado_en)), como el plan",
        f"Fecha de corte: {lb.corte:%d/%m/%Y %H:%M} (hora de Bogotá)",
        f"Total de registros: {_n(lb.glosas, 'glosa', 'glosas')} · {a_texto(lb.glosado)} "
        f"· {_n(lb.facturas, 'factura', 'facturas')} (sin las anuladas)",
        "(solo cuentas y sumas: ningún dato del paciente)",
        "",
        "LAS SIETE CIFRAS (plan único, Parte V)",
    ]
    for i in lb.indicadores:
        lineas.append(f"  {i.numero}. {i.nombre}: {_cifra_en_claro(i)}   [{i.fuente}]")
        lineas.append(f"     {i.detalle}")
        lineas.append(f"     Meta: {i.meta}")
    lineas += _bloque("LOS TRES CUADRES", lb.cuadres)
    lineas += _bloque("LAS DOS COMPROBACIONES (F0)", lb.comprobaciones)
    ap = lb.aparte
    e = ap["consulta_e"]
    lineas += ["", "APARTE"]
    lineas.append(
        f"  Anuladas (fuera de todo): {_n(ap['anuladas']['glosas'], 'glosa', 'glosas')} · "
        f"{a_texto(ap['anuladas']['valor'])}"
    )
    lineas.append(
        "  Copias ocultas (DUPLICADA_OCULTA), dentro de la línea base: "
        f"{_n(ap['copias_ocultas']['glosas'], 'glosa', 'glosas')} · "
        f"{a_texto(ap['copias_ocultas']['valor'])}"
    )
    lineas.append(
        "  Devoluciones por causal DE (P-227), para comparar con la cifra 6: "
        f"{ap['devoluciones_por_causal_de']}"
    )
    lineas.append(
        "  Consulta E (gate): "
        + (
            f"{e['corridas']} corridas, {e['rechazados']} rechazadas, score promedio "
            f"{e['score_promedio'] if e['score_promedio'] is not None else 'sin dato'}"
            if e["hay_tabla"]
            else "la base no tiene la tabla quality_gate_runs"
        )
    )
    if lb.avisos:
        lineas += ["", "AVISOS"] + [f"  - {a}" for a in lb.avisos]
    return "\n".join(lineas)


def _texto(v: Any) -> str:
    return "" if v is None else str(v)


_COLUMNAS_CSV = [
    "seccion",
    "clave",
    "glosas",
    "valor_objetado",
    "valor_aceptado",
    "valor_recuperado",
    "cifra",
    "unidad",
    "detalle",
]


def a_csv(lb: LineaBase) -> bytes:
    """El CSV: un renglón por cifra, por renglón de las consultas, por cuadre y por
    comprobación. Separado por «;»."""
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    w.writerow(_COLUMNAS_CSV)

    def fila(seccion, clave, glosas="", obj="", acep="", recu="", cifra="", unidad="", det=""):
        w.writerow([seccion, clave, glosas, obj, acep, recu, cifra, unidad, det])

    fila("corte", "fecha de corte", det=lb.corte.isoformat())
    fila("rango", "desde", det=lb.desde.isoformat())
    fila("rango", "hasta", det=lb.hasta.isoformat())
    fila("total", "total de registros", lb.glosas, lb.glosado)
    for i in lb.indicadores:
        fila(
            "indicador",
            f"{i.numero} · {i.nombre}",
            obj=_texto(i.valor_pesos),
            cifra="" if i.sin_cifra_todavia else _texto(i.cifra),
            unidad=i.unidad,
            det=f"[{i.fuente}] {i.detalle} | Meta: {i.meta}",
        )
    for r in lb.consultas["A"]:
        fila(
            "consulta A",
            f"{r['pagador']} · {r['causal']}",
            r["glosas"],
            r["valor_objetado"],
            r["valor_aceptado"],
            r["valor_recuperado"],
        )
    for r in lb.consultas["B"]:
        fila(
            "consulta B",
            f"{r['pagador']} · {r['estado']} · {r['decision']}",
            r["glosas"],
            r["valor_objetado"],
        )
    for r in lb.consultas["C"]:
        for k in ("en_plazo", "tarde", "vencidas", "total"):
            fila("consulta C", f"{r['pagador']} · {k}", r[k])
    for r in lb.consultas["D"]:
        fila("consulta D", r["es_devolucion"], r["glosas"], r["valor_objetado"])
    e = lb.consultas["E"][0]
    fila("consulta E", "corridas", cifra=e["corridas"])
    fila("consulta E", "score promedio", cifra=_texto(e["score_promedio"]))
    fila("consulta E", "rechazados", cifra=e["rechazados"])
    for seccion, grupos in lb.repartos.items():
        for g in grupos:
            fila(seccion, g.clave, g.glosas, g.valor, g.aceptado, g.recuperado)
    ap = lb.aparte
    fila("aparte", "anuladas", ap["anuladas"]["glosas"], ap["anuladas"]["valor"])
    fila("aparte", "copias ocultas", ap["copias_ocultas"]["glosas"], ap["copias_ocultas"]["valor"])
    fila("aparte", "devoluciones por causal DE", ap["devoluciones_por_causal_de"])
    for nombre, revisiones in (("cuadre", lb.cuadres), ("comprobacion", lb.comprobaciones)):
        for n, c in enumerate(revisiones, start=1):
            for clave, valor in c.renglones:
                fila(f"{nombre} {n}", clave, det=valor)
            for numero, detalle in c.glosas:
                fila(f"{nombre} {n} · glosa", f"#{numero}", det=detalle)
            resultado = "cuadra" if c.cuadra else "NO" if c.frena else "se informa"
            fila(f"{nombre} {n}", "resultado", det=resultado)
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
        return {
            "nombre": c.nombre,
            "cuadra": c.cuadra,
            "frena": c.frena,
            "renglones": c.renglones,
            "nota": c.nota,
            "glosas": [{"glosa": n, "detalle": d} for n, d in c.glosas],
        }

    ap = lb.aparte
    datos = {
        "tipo": "medición intermedia" if intermedia else "línea base",
        "aclaracion": (
            "Medición intermedia: no es la línea base y no la reemplaza."
            if intermedia
            else "La línea base: la primera, y no se repite hasta la fecha de comparación."
        ),
        "que_es": (
            "Línea base de las glosas del Motor de Glosas HUS (F0 del plan único, "
            "01-12-2026): la foto del antes."
        ),
        "fecha_de_corte": lb.corte.isoformat(),
        "rango": {
            "desde": lb.desde.isoformat(),
            "hasta": lb.hasta.isoformat(),
            "criterio": "date(COALESCE(fecha_recepcion, creado_en)) entre desde y hasta, "
            "como las consultas A, B, C y D del plan",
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
        "consultas_sql": {
            "A": CONSULTA_A.replace("{y}", ""),
            "B": CONSULTA_B.replace("{y}", ""),
            "C": CONSULTA_C.replace("{y}", ""),
            "D": CONSULTA_D.replace("{y}", ""),
            "E": CONSULTA_E,
            "anuladas": f"La misma consulta con «AND {_ANULADA}», para restarlas.",
        },
        "diferencias_con_el_plan": DIFERENCIAS_CON_EL_PLAN,
        "resultados": lb.consultas,
        "repartos": {
            k: [
                {
                    "clave": g.clave,
                    "glosas": g.glosas,
                    "valor_objetado": plata(g.valor),
                    "valor_aceptado": plata(g.aceptado),
                    "valor_recuperado": plata(g.recuperado),
                }
                for g in v
            ]
            for k, v in lb.repartos.items()
        },
        "aparte": {
            "anuladas": {
                "glosas": ap["anuladas"]["glosas"],
                "valor": plata(ap["anuladas"]["valor"]),
            },
            "copias_ocultas": {
                "glosas": ap["copias_ocultas"]["glosas"],
                "valor": plata(ap["copias_ocultas"]["valor"]),
            },
            "devoluciones_por_causal_de": ap["devoluciones_por_causal_de"],
            "valor_aceptado": plata(ap["aceptado"]),
        },
        "cuadres": [revision(c) for c in lb.cuadres],
        "comprobaciones": [revision(c) for c in lb.comprobaciones],
        "avisos": lb.avisos,
        "base": {"cual": lb.base_corta, "solo_lectura": True},
        "programa": {"archivo": "tools/linea_base_glosas.py", "commit": _commit()},
        "reglas": [
            "Solo agregados: sin nombres, cédulas, facturas ni correos. Los cuadres 2 y 3 "
            "nombran glosas por su número interno.",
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
        for clave in re.findall(r'"(?:clave|pagador)": "([^"]*)"', texto):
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
            "\nEl cuadre 1, el 3 o una comprobación NO da. No se guarda nada: hay que "
            "resolverlo antes (plan único, F0)."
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
