"""La línea base de las glosas: la foto del «antes» (F0 del plan único, 01-12-2026).

Yesid, 01-12-2026: «tools/linea_base_glosas.py que lee la base del .env en solo
lectura y deja CSV, JSON y .sha256 en data/linea_base/. Parámetros --desde
2026-01-01 --hasta (hoy). Tres reglas: solo agregados sin nombres ni cédulas ni
facturas; abre la base en lectura; el JSON lleva fecha de corte, rango, total y
hash. Se congela una vez y no se vuelve a correr.»

Las cinco consultas (A, B, C, D y E) son las del plan, Parte V, con lo que Yesid
decidió el mismo día (registro, PU-17 a PU-29):
- el día de llegada es como el del informe de Gestión: la fecha de recepción tal cual
  y, sin ella, el momento de la carga pasado a hora de Bogotá; «hoy» también es el de
  Bogotá (PU-24);
- las anuladas y las copias ocultas (DUPLICADA_OCULTA, PN-82) quedan fuera de todo,
  con la misma condición del motor, `informe_gestion.cuentan()` (PU-23);
- la C tiene cinco montones y el total, y el dictamen se mira en hora de Bogotá
  (PU-25);
- «respondida» es la regla completa del motor: estado o flujo contestado, o
  `radicado_en` (PU-26);
- la E cuenta los estados del motor de hoy, y las corridas sobre una copia oculta o una
  anulada van aparte (PU-27);
- la D separa la hoja DEVOLUCIONES ('1'), las marcadas S o Y (son glosas, P-227) y, de
  control, la causal DE (PU-28).

Los tres cuadres (PU-20): contra el informe de Gestión (si no coincide, no se sigue);
por glosa, sus ítems contra su valor (se informa, con dos listas); y los plazos, que
cierran con sus cinco montones.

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

# ═══════════════════ Las cinco consultas ═══════════════════════════════════
# `{cuentan}` se reemplaza por la condición del motor (`informe_gestion.cuentan()`,
# escrita en SQL de SQLite) y `{contestadas}` por los seis estados de
# `informe_gestion._CONTESTADAS`: así no se escriben a mano (PU-23 y PU-26).

#: El día de llegada (PU-24): la fecha de recepción tal cual; sin ella, la carga en
#: hora de Bogotá. Es la regla de `informe_gestion._dia_de_llegada`.
DIA_DE_LLEGADA = (
    "CASE WHEN fecha_recepcion IS NOT NULL THEN date(fecha_recepcion) "
    "ELSE date(creado_en, '-5 hours') END"
)
_RANGO = f"{DIA_DE_LLEGADA} >= date(:desde) AND {DIA_DE_LLEGADA} <= date(:hasta)"
_RESPONDIDA = (
    "(UPPER(TRIM(COALESCE(estado,''))) IN ({contestadas})"
    " OR UPPER(TRIM(COALESCE(workflow_state,''))) IN ({contestadas})"
    " OR radicado_en IS NOT NULL)"
)

CONSULTA_A = (
    "SELECT COALESCE(NULLIF(TRIM(eps),''),'SIN ENTIDAD') AS pagador,\n"
    "       COALESCE(NULLIF(UPPER(TRIM(codigo_glosa)),''),'SIN CODIGO') AS causal,\n"
    "       COUNT(*) AS glosas,\n"
    "       SUM(COALESCE(valor_objetado,0))  AS valor_objetado,\n"
    "       SUM(COALESCE(valor_aceptado,0))  AS valor_aceptado,\n"
    "       SUM(COALESCE(valor_recuperado,0)) AS valor_recuperado\n"
    "FROM historial\n"
    f"WHERE {_RANGO}\n"
    "  AND {cuentan}\n"
    "GROUP BY 1,2\n"
    "ORDER BY valor_objetado DESC"
)
CONSULTA_B = (
    "SELECT COALESCE(eps,'SIN ENTIDAD') AS pagador,\n"
    "       COALESCE(estado,'SIN ESTADO') AS estado,\n"
    "       COALESCE(decision_eps,'SIN DECISION') AS decision,\n"
    f"       CASE WHEN {_RESPONDIDA} THEN 1 ELSE 0 END AS respondida,\n"
    "       COUNT(*) AS glosas,\n"
    "       SUM(COALESCE(valor_objetado,0)) AS valor_objetado\n"
    "FROM historial\n"
    f"WHERE {_RANGO}\n"
    "  AND {cuentan}\n"
    "GROUP BY 1,2,3,4"
)
CONSULTA_C = (
    "SELECT COALESCE(eps,'SIN ENTIDAD') AS pagador,\n"
    "  SUM(dictamen_generado_en IS NOT NULL AND fecha_vencimiento IS NOT NULL\n"
    "      AND date(dictamen_generado_en,'-5 hours') <= date(fecha_vencimiento)) AS en_plazo,\n"
    "  SUM(dictamen_generado_en IS NOT NULL AND fecha_vencimiento IS NOT NULL\n"
    "      AND date(dictamen_generado_en,'-5 hours') >  date(fecha_vencimiento)) AS tarde,\n"
    "  SUM(dictamen_generado_en IS NULL AND fecha_vencimiento IS NOT NULL\n"
    "      AND date('now','-5 hours') > date(fecha_vencimiento)) AS vencidas_sin_dictamen,\n"
    "  SUM(dictamen_generado_en IS NULL AND fecha_vencimiento IS NOT NULL\n"
    "      AND date('now','-5 hours') <= date(fecha_vencimiento)) AS en_plazo_sin_dictamen,\n"
    "  SUM(fecha_vencimiento IS NULL) AS sin_vencimiento,\n"
    "  COUNT(*) AS total\n"
    "FROM historial\n"
    f"WHERE {_RANGO}\n"
    "  AND {cuentan}\n"
    "GROUP BY 1"
)
DEVOLUCION_HOJA = "DEVOLUCION (hoja DEVOLUCIONES)"
MARCADA_S_Y = "MARCADA S/Y (es glosa, P-227)"
CONSULTA_D = (
    "SELECT CASE WHEN TRIM(COALESCE(es_devolucion,'')) = '1' "
    f"THEN '{DEVOLUCION_HOJA}'\n"
    "            WHEN UPPER(TRIM(COALESCE(es_devolucion,''))) IN ('S','Y') "
    f"THEN '{MARCADA_S_Y}'\n"
    "            ELSE 'NO' END AS clase,\n"
    "       COUNT(*) AS glosas,\n"
    "       SUM(COALESCE(valor_objetado,0)) AS valor_objetado\n"
    "FROM historial\n"
    f"WHERE {_RANGO}\n"
    "  AND {cuentan}\n"
    "GROUP BY 1"
)
#: La D de control (PU-28): la causal DE, aparte y sin sumarla al indicador.
CONSULTA_D_CAUSAL_DE = (
    "SELECT COUNT(*) AS glosas, SUM(COALESCE(valor_objetado,0)) AS valor_objetado\n"
    "FROM historial\n"
    f"WHERE {_RANGO}\n"
    "  AND {cuentan}\n"
    "  AND UPPER(TRIM(COALESCE(codigo_glosa,''))) LIKE 'DE%'"
)
CONSULTA_E = (
    "SELECT COUNT(*) AS corridas,\n"
    "       ROUND(AVG(q.score_final),1) AS score_promedio,\n"
    "       SUM(CASE WHEN UPPER(TRIM(q.estado)) LIKE 'RECHAZADO%' THEN 1 ELSE 0 END) "
    "AS rechazados,\n"
    "       SUM(CASE WHEN UPPER(TRIM(q.estado)) = 'APROBADO' THEN 1 ELSE 0 END) AS aprobados,\n"
    "       SUM(CASE WHEN UPPER(TRIM(q.estado)) = 'ESCALAR_HUMANO' THEN 1 ELSE 0 END) "
    "AS escalados\n"
    "FROM quality_gate_runs q LEFT JOIN historial ON historial.id = q.glosa_id\n"
    "WHERE {cuentan}"
)
#: Las corridas del gate sobre una glosa que hoy es copia oculta o está anulada:
#: aparte, sin sumarlas (PU-27).
CONSULTA_E_APARTE = (
    "SELECT COUNT(*) FROM quality_gate_runs q JOIN historial ON historial.id = q.glosa_id\n"
    "WHERE NOT ({cuentan})"
)
#: Las anuladas y las copias ocultas del rango: fuera de todo, pero se cuentan y se dicen.
CONSULTA_FUERA = (
    "SELECT CASE WHEN estado = 'DUPLICADA_OCULTA' THEN 'copias ocultas' "
    "ELSE 'anuladas' END AS clase,\n"
    "       COUNT(*) AS glosas,\n"
    "       SUM(COALESCE(valor_objetado,0)) AS valor_objetado\n"
    "FROM historial\n"
    f"WHERE {_RANGO}\n"
    "  AND NOT ({cuentan})\n"
    "GROUP BY 1"
)

#: Lo que cambió frente a la Parte V, con su fuente.
DIFERENCIAS_CON_EL_PLAN = [
    "A, B, C y D: el rango «>= date('now','-12 months')» va con --desde y --hasta, por el "
    "día de llegada del informe de Gestión: la fecha de recepción tal cual y, sin ella, "
    "date(creado_en,'-5 hours') (PU-24, Yesid, 01-12-2026).",
    "A a E y los tres cuadres: las anuladas y las copias ocultas quedan por fuera, con "
    "la condición del motor, informe_gestion.cuentan() (PU-23).",
    "B: trae «respondida» con la regla completa del motor: estado o workflow_state en "
    "informe_gestion._CONTESTADAS, o radicado_en con valor (PU-26).",
    "C: el dictamen se mira con date(dictamen_generado_en,'-5 hours') y «hoy» con "
    "date('now','-5 hours'); trae el quinto montón, en_plazo_sin_dictamen, y "
    "sin_vencimiento (PU-25).",
    "D: «COALESCE(es_devolucion,0)» pasó a tres clases: '1' (hoja DEVOLUCIONES, la del "
    "indicador 6), 'S' o 'Y' (es glosa, P-227) y NO. La causal DE va aparte, de control "
    "(PU-28). Los valores S y Y salen del motor: app/api/routers/glosas_stats.py:2249.",
    "E: «estado='rechazado'» pasó a UPPER(TRIM(estado)) LIKE 'RECHAZADO%', con aprobados y "
    "escalados: el motor de hoy guarda APROBADO, RECHAZADO_PRE, RECHAZADO_POST, "
    "ESCALAR_HUMANO y PENDIENTE (app/services/quality_gate/orchestrator.py:64). Las "
    "corridas sobre una copia oculta o una anulada van aparte (PU-27).",
    "Los grupos por pagador se juntan en mayúsculas y sin espacios, como dice la "
    "definición (PU-18); los totales no cambian.",
]

QUIEN_DEFINIO_LAS_CIFRAS = (
    "Yesid, 01-12-2026: el plan único, Parte V (las cinco consultas), sus definiciones y "
    "sus respuestas del mismo día (registro, PU-17 a PU-29)."
)

# El estado del plazo de cada glosa (consulta C y cuadre 3): cinco montones.
EN_PLAZO = "en plazo"
TARDE = "tarde"
VENCIDA = "vencidas sin dictamen"
EN_PLAZO_SIN_DICTAMEN = "en plazo y sin dictamen"
SIN_VENCIMIENTO = "sin fecha de vencimiento"
MONTONES_DEL_PLAZO = (EN_PLAZO, TARDE, VENCIDA, EN_PLAZO_SIN_DICTAMEN, SIN_VENCIMIENTO)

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


def ruta_sqlite(url: str) -> Path:
    """La ruta del archivo de la base SQLite. Las consultas del plan son de SQLite."""
    from sqlalchemy.engine import make_url

    u = make_url(url)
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


# ═══════════════════ Las condiciones del motor, en SQL ═════════════════════


def condicion_cuentan() -> str:
    """`informe_gestion.cuentan()` (sin copias ocultas ni anuladas) escrita en SQL de
    SQLite. Es la misma condición de las cuentas de plata del motor (PU-23)."""
    from sqlalchemy.dialects import sqlite as dialecto

    from app.services import informe_gestion as ig

    return str(
        ig.cuentan().compile(dialect=dialecto.dialect(), compile_kwargs={"literal_binds": True})
    )


def estados_contestados() -> str:
    """Los seis estados de `informe_gestion._CONTESTADAS`, para un IN de SQL."""
    from app.services import informe_gestion as ig

    return ", ".join(f"'{e}'" for e in sorted(ig._CONTESTADAS))


def sql(plantilla: str) -> str:
    """Una consulta con las condiciones del motor puestas."""
    return plantilla.replace("{cuentan}", condicion_cuentan()).replace(
        "{contestadas}", estados_contestados()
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
    #: Las listas de glosas que el cuadre nombra: {título: [(número, detalle)]}.
    listas: dict[str, list[tuple[int, str]]] = field(default_factory=dict)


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


def _correr(db, plantilla: str, desde: date, hasta: date):
    from sqlalchemy import text

    return db.execute(
        text(sql(plantilla)), {"desde": desde.isoformat(), "hasta": hasta.isoformat()}
    ).fetchall()


def _montones(filas, desde: date, hasta: date) -> dict[str, Grupo]:
    """Cada renglón de `historial` en un montón, con el día de llegada de Gestión."""
    from app.services import informe_gestion as ig

    montones: dict[str, Grupo] = {}
    for estado, recepcion, creado, valor in filas:
        if estado == "DUPLICADA_OCULTA":  # la misma regla de _NO_OCULTA_POR_DUPLICADA
            clave = "copias ocultas (fuera de todo)"
        elif ig._anulada(estado):
            clave = "anuladas (fuera de todo)"
        else:
            dia = ig._dia_de_llegada(recepcion, creado)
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


_ORDEN_DE_LOS_MONTONES = (
    "copias ocultas",
    "anuladas",
    "sin fecha",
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

    corte = _corte_en_bogota(corte)
    avisos: list[str] = []
    rango = {"desde": desde.isoformat(), "hasta": hasta.isoformat()}

    # ── Las cinco consultas ──────────────────────────────────────────────────
    a = _correr(db, CONSULTA_A, desde, hasta)
    b = _correr(db, CONSULTA_B, desde, hasta)
    c = _correr(db, CONSULTA_C, desde, hasta)
    d = _correr(db, CONSULTA_D, desde, hasta)
    de_n, de_v = _correr(db, CONSULTA_D_CAUSAL_DE, desde, hasta)[0]
    fuera = {
        r[0]: (int(r[1] or 0), _pesos(r[2])) for r in _correr(db, CONSULTA_FUERA, desde, hasta)
    }
    try:
        corridas, score, rechazados, aprobados, escalados = db.execute(text(sql(CONSULTA_E))).one()
        e_aparte = int(db.execute(text(sql(CONSULTA_E_APARTE))).scalar() or 0)
        e = {
            "hay_tabla": True,
            "corridas": int(corridas or 0),
            "score_promedio": float(score) if score is not None else None,
            "rechazados": int(rechazados or 0),
            "aprobados": int(aprobados or 0),
            "escalados": int(escalados or 0),
            "aparte_ocultas_o_anuladas": e_aparte,
        }
    except OperationalError:
        db.rollback()
        e = {
            "hay_tabla": False,
            "corridas": 0,
            "score_promedio": None,
            "rechazados": 0,
            "aprobados": 0,
            "escalados": 0,
            "aparte_ocultas_o_anuladas": 0,
        }
        avisos.append("La base no tiene la tabla quality_gate_runs: la consulta E da cero.")

    # ── Consulta A: pagador × causal, juntados en mayúsculas ─────────────────
    por_llave: dict[tuple[str, str], Grupo] = {}
    for pagador, causal, n, objetado, aceptado, recuperado in a:
        p = _nombre_limpio(_normal(pagador, "SIN ENTIDAD"))
        g = por_llave.setdefault((p, causal), Grupo(f"{p} · {causal}"))
        g.glosas += int(n or 0)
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

    # ── Consulta C: los cinco montones del plazo, por pagador ────────────────
    llaves_c = ("en_plazo", "tarde", "vencidas", "en_plazo_sin_dictamen", "sin_vencimiento")
    c_por_pagador: dict[str, dict[str, int]] = {}
    for fila in c:
        p = _nombre_limpio(_normal(fila[0], "SIN ENTIDAD"))
        t = c_por_pagador.setdefault(p, {k: 0 for k in (*llaves_c, "total")})
        for k, v in zip((*llaves_c, "total"), fila[1:]):
            t[k] += int(v or 0)
    suma_c = {k: sum(t[k] for t in c_por_pagador.values()) for k in (*llaves_c, "total")}
    en_plazo, tarde, vencidas = suma_c["en_plazo"], suma_c["tarde"], suma_c["vencidas"]

    # ── Consulta D: la hoja DEVOLUCIONES, las marcadas S/Y y las demás ───────
    d_dict = {r[0]: (int(r[1] or 0), _pesos(r[2])) for r in d}
    devoluciones, valor_devoluciones = d_dict.get(DEVOLUCION_HOJA, (0, Decimal("0.00")))
    marcadas, valor_marcadas = d_dict.get(MARCADA_S_Y, (0, Decimal("0.00")))
    total_d = sum(n for n, _ in d_dict.values())
    de_n, de_v = int(de_n or 0), _pesos(de_v)

    # ── Consulta B: respondidas y ratificadas ────────────────────────────────
    respondidas = sum(int(r[4] or 0) for r in b if r[3])
    ratificadas = sum(
        int(r[4] or 0) for r in b if r[3] and (r[2] or "").strip().upper() == "RATIFICADA"
    )

    # ── Las glosas del rango, una por una (los cuadres 2 y 3) ────────────────
    casos = db.execute(
        text(
            sql(
                "SELECT id, factura, valor_objetado, fecha_vencimiento IS NULL FROM historial\n"
                f"WHERE {_RANGO} AND {{cuentan}}"
            )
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
            "dar cero, porque el gate está apagado. La cifra 3 sigue en 0 % hasta F2."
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
            "date(dictamen_generado_en,'-5 hours') contra date(fecha_vencimiento).",
            "Consulta C",
            "Se fija cuando exista la cifra de partida; lo que no puede crecer es "
            "vencidas_sin_dictamen.",
        ),
        Indicador(
            2,
            "Glosas vencidas sin dictamen",
            vencidas,
            "glosas",
            "sin dictamen_generado_en y con fecha_vencimiento ya pasada (hoy en Bogotá)",
            "Conteo absoluto, de la consulta C.",
            "Consulta C",
            "Cero al cierre de cada mes.",
        ),
        Indicador(
            3,
            "Ítems con evidencia citada",
            _pct(0, n_items),
            "%",
            f"0 de {_n(n_items, 'ítem', 'ítems')} verificados; consulta E: "
            f"{_n(e['corridas'], 'corrida', 'corridas')} del gate",
            "verificados / ítems del dictamen. Ítem: una fila de conceptos_glosa de las glosas "
            "del rango. 0 % hasta F2, porque el gate está apagado: ese cero es la línea base.",
            "Consulta E y los ítems",
            "≥ 90 %, el resto en «no verificado».",
        ),
        Indicador(
            4,
            "Tasa de ratificación",
            _pct(ratificadas, respondidas),
            "% de las respondidas",
            f"{ratificadas} de {_n(respondidas, 'respondida', 'respondidas')} con "
            "decision_eps RATIFICADA",
            "decision_eps ratificada / respondidas, de la consulta B. Respondida: estado o "
            "workflow_state en " + estados_contestados() + ", o radicado_en con valor.",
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
            f"{devoluciones} de {_n(total_d, 'glosa', 'glosas')} de la hoja DEVOLUCIONES "
            f"(es_devolucion '1'); por valor, "
            f"{_pct(float(valor_devoluciones), float(glosado)) or 0} %",
            "devoluciones / total, de la consulta D: solo la marca '1'. Las marcadas S o Y "
            "son glosas (P-227) y van aparte, como la causal DE.",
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
    ocultas_n, ocultas_v = fuera.get("copias ocultas", (0, Decimal("0.00")))
    anuladas_n, anuladas_v = fuera.get("anuladas", (0, Decimal("0.00")))
    renglones_1 = [
        ("la línea base (consulta A)", f"{glosas} · {glosado}"),
        ("el informe de Gestión, mismo rango y corte", f"{n_ges} · {valor_ges}"),
        ("diferencia", f"{glosas - n_ges} · {glosado - valor_ges}"),
        ("por fuera: copias ocultas", f"{ocultas_n} · {ocultas_v}"),
        ("por fuera: anuladas", f"{anuladas_n} · {anuladas_v}"),
    ]
    c1 = Cuadre(
        "Contra el informe de Gestión",
        cuadra=iguales,
        renglones=renglones_1,
        nota="" if iguales else "No coincide: no se sigue. Avísele a Yesid las dos cifras.",
    )

    # ── Cuadre 2: dentro de la base, por glosa ───────────────────────────────
    cuadran = 0
    no_cuadran: list[tuple[int, str]] = []
    sin_items: list[tuple[int, str]] = []
    for glosa_id, _factura, valor, _sin_venc in casos:
        suyos = items.get(glosa_id)
        if not suyos:
            sin_items.append((glosa_id, "sin ítems"))
            continue
        suma_items = sum(suyos, Decimal("0.00"))
        diferencia = suma_items - _pesos(valor)
        if abs(diferencia) < TOLERANCIA_PESOS:
            cuadran += 1
        else:
            no_cuadran.append(
                (glosa_id, f"glosa {_pesos(valor)} · ítems {suma_items} · diferencia {diferencia}")
            )
    no_cuadran.sort()
    sin_items.sort()
    c2 = Cuadre(
        "Dentro de la base, por glosa: sus ítems contra su valor",
        cuadra=not no_cuadran,
        frena=False,
        renglones=[
            ("glosas cuyos ítems suman su valor", str(cuadran)),
            ("glosas cuyos ítems no suman su valor", str(len(no_cuadran))),
            ("glosas sin ningún ítem", str(len(sin_items))),
        ],
        nota=(
            "Se informa, no se corrige: las dos listas son la primera tarea de F2. "
            f"Ítems en las glosas del rango: {n_items}."
        ),
        listas={"no cuadran": no_cuadran, "sin ningún ítem": sin_items},
    )

    # ── Cuadre 3: los plazos cierran ─────────────────────────────────────────
    conteo = dict(zip(MONTONES_DEL_PLAZO, (suma_c[k] for k in llaves_c)))
    suma_3 = sum(conteo.values())
    sin_fecha = sorted((r[0], "sin fecha de vencimiento") for r in casos if r[3])
    c3 = Cuadre(
        "Los plazos cierran",
        cuadra=(suma_3 == suma_c["total"] == glosas and len(sin_fecha) == conteo[SIN_VENCIMIENTO]),
        renglones=[(m, str(conteo[m])) for m in MONTONES_DEL_PLAZO]
        + [("total (consulta C)", str(suma_c["total"])), ("suma de los cinco", str(suma_3))],
        nota="Las sin fecha de vencimiento son las que el reloj de F1 no puede vigilar.",
        listas={"sin fecha de vencimiento": sin_fecha},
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
            # La fecha de recepción la leen igual los dos (el día, tal cual): si no
            # cuadra, es otra cosa, como una fecha guardada en otro formato. La hora
            # de la recepción se cuenta aparte (PU-24).
            else f"El montón «en la línea base» tiene {en_la_base.glosas} y la consulta A "
            f"trae {glosas}: el motor y la consulta no leen igual el día de llegada de "
            "alguna glosa."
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
    aparte = {
        "copias_ocultas": {"glosas": ocultas_n, "valor": ocultas_v},
        "anuladas": {"glosas": anuladas_n, "valor": anuladas_v},
        "marcadas_s_y": {"glosas": marcadas, "valor": valor_marcadas},
        "causal_de": {"glosas": de_n, "valor": de_v},
        "aceptado": aceptado_total,
        "consulta_e": e,
    }
    if e["aparte_ocultas_o_anuladas"]:
        avisos.append(
            f"{_n(e['aparte_ocultas_o_anuladas'], 'corrida', 'corridas')} del gate sobre "
            "copias ocultas o anuladas: van aparte, sin sumarse a la consulta E."
        )
    if de_v > valor_devoluciones:
        veces = (
            f"{float(de_v / valor_devoluciones):.1f} veces"
            if valor_devoluciones
            else "y por la hoja nada"
        )
        avisos.append(
            f"Hallazgo para F4: por causal DE hay {a_texto(de_v)} ({_n(de_n, 'glosa', 'glosas')}) "
            f"y por la hoja DEVOLUCIONES {a_texto(valor_devoluciones)} "
            f"({_n(devoluciones, 'glosa', 'glosas')}): {veces}."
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
                "respondida": bool(r[3]),
                "glosas": int(r[4] or 0),
                "valor_objetado": f"{_pesos(r[5]):.2f}",
            }
            for r in b
        ],
        "C": [{"pagador": p, **t} for p, t in sorted(c_por_pagador.items())],
        "D": [
            {"clase": k, "glosas": n, "valor_objetado": f"{v:.2f}"}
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
    sin_detalle = all(d in ("sin ítems", "sin fecha de vencimiento") for _, d in glosas)
    texto = ", ".join(f"#{n}" if sin_detalle else f"#{n} ({d})" for n, d in glosas[:tope])
    if len(glosas) > tope:
        texto += f" y {len(glosas) - tope} más (todas en el JSON y el CSV)"
    return texto


def _bloque(titulo: str, revisiones: list[Cuadre]) -> list[str]:
    lineas = ["", titulo]
    for n, c in enumerate(revisiones, start=1):
        lineas += ["", f"  {n}. {c.nombre}"]
        lineas += [f"     {k:<58} {v:>22}" for k, v in c.renglones]
        resultado = "cuadra" if c.cuadra else "NO CUADRA" if c.frena else "se informa"
        lineas.append(f"     Resultado: {resultado}")
        if c.nota:
            lineas.append(f"     {c.nota}")
        for titulo_lista, glosas in c.listas.items():
            if glosas:
                lineas.append(f"     Glosas {titulo_lista}: {_lista(glosas)}")
    return lineas


def en_pantalla(lb: LineaBase, que: str) -> str:
    raya = "=" * 82
    lineas = [
        raya,
        f"LÍNEA BASE DE LAS GLOSAS — {que}",
        raya,
        f"Base: {lb.base}, abierta en SOLO LECTURA",
        f"Rango: {lb.desde:%d/%m/%Y} a {lb.hasta:%d/%m/%Y}, por el día de llegada (el del "
        "informe de Gestión)",
        f"Fecha de corte: {lb.corte:%d/%m/%Y %H:%M} (hora de Bogotá)",
        f"Total de registros: {_n(lb.glosas, 'glosa', 'glosas')} · {a_texto(lb.glosado)} "
        f"· {_n(lb.facturas, 'factura', 'facturas')} (sin copias ocultas ni anuladas)",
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
    lineas += ["", "APARTE (no entran en las cifras)"]
    for etiqueta, llave in (
        ("Copias ocultas (DUPLICADA_OCULTA)", "copias_ocultas"),
        ("Anuladas", "anuladas"),
        ("Marcadas S o Y (son glosas, P-227)", "marcadas_s_y"),
        ("Causal DE (control cruzado)", "causal_de"),
    ):
        lineas.append(
            f"  {etiqueta}: {_n(ap[llave]['glosas'], 'glosa', 'glosas')} · "
            f"{a_texto(ap[llave]['valor'])}"
        )
    lineas.append(
        "  Consulta E (gate): "
        + (
            f"{e['corridas']} corridas: {e['aprobados']} aprobadas, {e['rechazados']} "
            f"rechazadas, {e['escalados']} escaladas; score promedio "
            f"{e['score_promedio'] if e['score_promedio'] is not None else 'sin dato'}; "
            f"{e['aparte_ocultas_o_anuladas']} sobre copias ocultas o anuladas, aparte"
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
    """El CSV: un renglón por cifra, por renglón de las consultas, por cuadre, por
    glosa de las listas y por comprobación. Separado por «;»."""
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
        respondida = "respondida" if r["respondida"] else "no respondida"
        fila(
            "consulta B",
            f"{r['pagador']} · {r['estado']} · {r['decision']} · {respondida}",
            r["glosas"],
            r["valor_objetado"],
        )
    for r in lb.consultas["C"]:
        for k in (
            "en_plazo",
            "tarde",
            "vencidas",
            "en_plazo_sin_dictamen",
            "sin_vencimiento",
            "total",
        ):
            fila("consulta C", f"{r['pagador']} · {k}", r[k])
    for r in lb.consultas["D"]:
        fila("consulta D", r["clase"], r["glosas"], r["valor_objetado"])
    e = lb.consultas["E"][0]
    for k in (
        "corridas",
        "score_promedio",
        "aprobados",
        "rechazados",
        "escalados",
        "aparte_ocultas_o_anuladas",
    ):
        fila("consulta E", k, cifra=_texto(e[k]))
    for seccion, grupos in lb.repartos.items():
        for g in grupos:
            fila(seccion, g.clave, g.glosas, g.valor, g.aceptado, g.recuperado)
    for llave in ("copias_ocultas", "anuladas", "marcadas_s_y", "causal_de"):
        fila("aparte", llave, lb.aparte[llave]["glosas"], lb.aparte[llave]["valor"])
    for nombre, revisiones in (("cuadre", lb.cuadres), ("comprobacion", lb.comprobaciones)):
        for n, c in enumerate(revisiones, start=1):
            for clave, valor in c.renglones:
                fila(f"{nombre} {n}", clave, det=valor)
            for titulo, glosas in c.listas.items():
                for numero, detalle in glosas:
                    fila(f"{nombre} {n} · {titulo}", f"#{numero}", det=detalle)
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
            "listas": {
                titulo: [{"glosa": n, "detalle": d} for n, d in glosas]
                for titulo, glosas in c.listas.items()
            },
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
            "criterio": f"{DIA_DE_LLEGADA} entre desde y hasta (el día de llegada de Gestión)",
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
            "A": sql(CONSULTA_A),
            "B": sql(CONSULTA_B),
            "C": sql(CONSULTA_C),
            "D": sql(CONSULTA_D),
            "D_causal_de": sql(CONSULTA_D_CAUSAL_DE),
            "E": sql(CONSULTA_E),
            "E_aparte": sql(CONSULTA_E_APARTE),
            "fuera": sql(CONSULTA_FUERA),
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
            llave: {"glosas": ap[llave]["glosas"], "valor": plata(ap[llave]["valor"])}
            for llave in ("copias_ocultas", "anuladas", "marcadas_s_y", "causal_de")
        }
        | {"valor_aceptado": plata(ap["aceptado"])},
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
