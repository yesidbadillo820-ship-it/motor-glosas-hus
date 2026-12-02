"""El aging de las glosas por pagador: cuánta plata hay en cada tramo de días (F10).

El plan único (F10 · aging-por-pagador): «tramos 0-30, 31-60, 61-90 y +90 por pagador, con
el valor y el promedio de días hasta el pago. Cuando no hay fecha de pago se marca «sin
fecha», no se estima.»

CÓMO SE CUENTA.
- Las glosas son las de la línea base: el mismo día de llegada (la fecha de recepción o,
  sin ella, la carga en hora de Bogotá) y las mismas que cuentan (sin copias ocultas ni
  anuladas). El pagador lleva el mismo rótulo de la línea base. Se reusa
  `linea_base_glosas`, así que no hay dos formas de contar.
- La edad de cada glosa son los días desde su llegada hasta el corte (hoy, en hora de
  Bogotá, o `--corte`). Los tramos: 0 a 30, 31 a 60, 61 a 90 y más de 90 días.
- La plata es el valor objetado, al centavo: cada tramo y cada pagador suman exacto el
  total.
- Cada glosa va en su etapa, para que el informe se lea sin que el motor decida qué es
  «pendiente de pago»:
    · sin contestar;
    · contestada, esperando a la entidad (RESPONDIDA, o con la fecha en que se radicó);
    · con decisión de la entidad o cerrada (levantada, ratificada, conciliada, aceptada,
      archivada…).
- Los días hasta el pago: el motor no guarda la fecha de pago (PU-30.4). Esa columna dice
  «sin fecha», y no se estima. Qué cuenta como pendiente de pago y de dónde sale la fecha
  de pago lo decide Yesid (P-296).

Solo lee: la base se abre en modo de solo lectura. No lleva nombres, cédulas ni facturas.

Uso, en el PC del motor, PowerShell normal, sin administrador:
    cd C:\\motor-glosas\\repo
    .\\tools\\AGING_POR_PAGADOR.cmd
    .\\tools\\AGING_POR_PAGADOR.cmd --corte 2026-12-31 --guardar --salida "D:\\...\\AGING"
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import NamedTuple, Optional

RAIZ = Path(__file__).resolve().parents[1]
for _ruta in (RAIZ, RAIZ / "tools"):
    if str(_ruta) not in sys.path:
        sys.path.insert(0, str(_ruta))

import linea_base_glosas as lb  # noqa: E402 — la base, el rango y los pagadores de F0
from _dinero import a_texto  # noqa: E402

CARPETA_POR_DEFECTO = RAIZ / "data" / "aging_por_pagador"
TRAMOS = ("0-30", "31-60", "61-90", "más de 90")
SIN_CONTESTAR = "sin contestar"
CONTESTADA = "contestada, esperando a la entidad"
CON_DECISION = "con decisión de la entidad o cerrada"
ETAPAS = (SIN_CONTESTAR, CONTESTADA, CON_DECISION)
SIN_FECHA_DE_PAGO = "sin fecha"
CUANTAS_EN_PANTALLA = 15

#: La entidad ya decidió, o la glosa se cerró. Los demás estados contestados son los de
#: `informe_gestion._CONTESTADAS` (la misma regla de «respondida» de la línea base).
ESTADOS_CON_DECISION = frozenset(
    {
        "LEVANTADA",
        "RATIFICADA",
        "CONCILIADA",
        "ACEPTADA",
        "PARCIALMENTE_ACEPTADA",
        "ARCHIVADA",
        "RESUELTA",
    }
)

CONSULTA = (
    "SELECT COALESCE(NULLIF(TRIM(historial.eps),''),'SIN ENTIDAD') AS pagador, "
    + lb.DIA_DE_LLEGADA
    + " AS dia, "
    "UPPER(TRIM(COALESCE(historial.estado,''))) AS estado, "
    "UPPER(TRIM(COALESCE(historial.workflow_state,''))) AS flujo, "
    "historial.radicado_en IS NOT NULL AS radicada, "
    "COALESCE(historial.valor_objetado,0) AS valor\n"
    "FROM historial\n"
    "WHERE {rango} AND {{cuentan}}\n"
    "ORDER BY historial.id"
)


class Glosa(NamedTuple):
    pagador: str
    dia: date
    etapa: str
    valor: Decimal


def tramo(dias: int) -> str:
    """El tramo de una edad en días: 0 a 30, 31 a 60, 61 a 90 o más de 90."""
    if dias <= 30:
        return TRAMOS[0]
    if dias <= 60:
        return TRAMOS[1]
    if dias <= 90:
        return TRAMOS[2]
    return TRAMOS[3]


def etapa(estado: str, flujo: str, radicada: bool) -> str:
    """La etapa de la glosa, con la regla de «respondida» de la línea base."""
    from app.services import informe_gestion as ig

    if estado in ESTADOS_CON_DECISION or flujo in ESTADOS_CON_DECISION:
        return CON_DECISION
    if estado in ig._CONTESTADAS or flujo in ig._CONTESTADAS or radicada:
        return CONTESTADA
    return SIN_CONTESTAR


def leer(db, desde: date, hasta: date) -> list[Glosa]:
    from sqlalchemy import text

    filas = db.execute(
        text(lb.sql(CONSULTA.format(rango=lb._RANGO))),
        {"desde": desde.isoformat(), "hasta": hasta.isoformat()},
    )
    return [
        Glosa(
            pagador=lb._nombre_limpio(lb._normal(f[0], "SIN ENTIDAD")),
            dia=date.fromisoformat(str(f[1])[:10]),
            etapa=etapa(str(f[2] or ""), str(f[3] or ""), bool(f[4])),
            valor=lb._pesos(f[5]),
        )
        for f in filas
    ]


@dataclass
class Celda:
    glosas: int = 0
    valor: Decimal = Decimal("0.00")

    def sumar(self, valor: Decimal) -> None:
        self.glosas += 1
        self.valor += valor


@dataclass
class Pagador:
    nombre: str
    total: Celda = field(default_factory=Celda)
    por_tramo: dict = field(default_factory=lambda: {t: Celda() for t in TRAMOS})
    por_etapa_tramo: dict = field(default_factory=lambda: defaultdict(Celda))


def informe(glosas: list[Glosa], corte: date) -> dict:
    pagadores: dict[str, Pagador] = {}
    por_etapa_tramo: dict[tuple[str, str], Celda] = defaultdict(Celda)
    total = Celda()
    for g in glosas:
        t = tramo((corte - g.dia).days)
        p = pagadores.setdefault(g.pagador, Pagador(g.pagador))
        for celda in (p.total, p.por_tramo[t], p.por_etapa_tramo[(g.etapa, t)], total):
            celda.sumar(g.valor)
        por_etapa_tramo[(g.etapa, t)].sumar(g.valor)
    orden = sorted(pagadores.values(), key=lambda p: (-p.total.valor, p.nombre))
    return {
        "corte": corte,
        "total": total,
        "pagadores": orden,
        "por_etapa_tramo": dict(por_etapa_tramo),
    }


def _celda(c: Optional[Celda]) -> str:
    if c is None or not c.glosas:
        return "—"
    return f"{a_texto(c.valor)} ({c.glosas})"


def en_pantalla(info: dict, desde: date, hasta: date, cuantas: int = CUANTAS_EN_PANTALLA) -> str:
    total: Celda = info["total"]
    lineas = [
        f"Aging de las glosas por pagador, con corte al {info['corte'].isoformat()} "
        f"(llegadas del {desde.isoformat()} al {hasta.isoformat()}): {total.glosas} glosas, "
        f"{a_texto(total.valor)} objetados.",
        "Los días hasta el pago: «sin fecha». El motor no guarda la fecha de pago (PU-30.4), y "
        "qué cuenta como pendiente de pago lo decide Yesid (P-296).",
        "",
        "Todas las entidades, por etapa (plata y, entre paréntesis, glosas):",
    ]
    for e in ETAPAS:
        celdas = " · ".join(f"{t}: {_celda(info['por_etapa_tramo'].get((e, t)))}" for t in TRAMOS)
        lineas.append(f"  {e}: {celdas}")
    lineas.append(f"\nLas {min(cuantas, len(info['pagadores']))} entidades con más plata:")
    for i, p in enumerate(info["pagadores"][:cuantas], 1):
        tramos = " · ".join(f"{t}: {_celda(p.por_tramo[t])}" for t in TRAMOS)
        sin_contestar = sum(
            (p.por_etapa_tramo[(SIN_CONTESTAR, t)].valor for t in TRAMOS), Decimal("0.00")
        )
        lineas.append(
            f"  {i}. {p.nombre} · {a_texto(p.total.valor)} ({p.total.glosas}) · {tramos} · "
            f"sin contestar: {a_texto(sin_contestar)} · días hasta el pago: {SIN_FECHA_DE_PAGO}"
        )
    resto = info["pagadores"][cuantas:]
    if resto:
        valor = sum((p.total.valor for p in resto), Decimal("0.00"))
        lineas.append(
            f"  · Las demás ({len(resto)} entidades): {a_texto(valor)} "
            "(el detalle completo va en el CSV con --guardar)."
        )
    return "\n".join(lineas)


def a_csv(info: dict) -> bytes:
    """Un renglón por pagador, etapa y tramo (para una tabla dinámica en Excel) y el TOTAL."""
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    w.writerow(["pagador", "etapa", "tramo", "glosas", "valor_objetado", "dias_hasta_el_pago"])
    for p in info["pagadores"]:
        for e in ETAPAS:
            for t in TRAMOS:
                c = p.por_etapa_tramo.get((e, t))
                if c and c.glosas:
                    w.writerow([p.nombre, e, t, c.glosas, str(c.valor), SIN_FECHA_DE_PAGO])
    total: Celda = info["total"]
    w.writerow(["TOTAL", "", "", total.glosas, str(total.valor), ""])
    return buf.getvalue().encode("utf-8-sig")


def a_json(info: dict, desde: date, hasta: date) -> str:
    datos = {
        "corte": info["corte"].isoformat(),
        "desde": desde.isoformat(),
        "hasta": hasta.isoformat(),
        "dias_hasta_el_pago": SIN_FECHA_DE_PAGO,
        "total": {"glosas": info["total"].glosas, "valor": str(info["total"].valor)},
        "pagadores": [
            {
                "pagador": p.nombre,
                "glosas": p.total.glosas,
                "valor": str(p.total.valor),
                "por_tramo": {
                    t: {"glosas": c.glosas, "valor": str(c.valor)} for t, c in p.por_tramo.items()
                },
                "por_etapa": {
                    e: {
                        t: {"glosas": c.glosas, "valor": str(c.valor)}
                        for (e2, t), c in p.por_etapa_tramo.items()
                        if e2 == e
                    }
                    for e in ETAPAS
                },
            }
            for p in info["pagadores"]
        ],
    }
    return json.dumps(datos, ensure_ascii=False, indent=2)


def main(argv: Optional[list[str]] = None, *, url: Optional[str] = None) -> int:
    from app.core.tz import ahora_bogota

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--corte", type=lb._fecha, help="día del corte, AAAA-MM-DD (hoy)")
    parser.add_argument("--desde", type=lb._fecha, help="primer día de llegada (01-01-2026)")
    parser.add_argument("--hasta", type=lb._fecha, help="último día de llegada (el corte)")
    parser.add_argument("--guardar", action="store_true", help="deja el CSV y el JSON")
    parser.add_argument("--salida", type=Path, default=CARPETA_POR_DEFECTO, help="carpeta")
    args = parser.parse_args(argv)

    corte = args.corte or ahora_bogota().date()
    desde = args.desde or lb.DESDE_POR_DEFECTO
    hasta = args.hasta or corte
    if hasta < desde:
        print(f"La fecha --hasta ({hasta}) va antes de --desde ({desde}).")
        return lb.SALE_SIN_BASE
    if hasta > corte:
        print(f"La fecha --hasta ({hasta}) va después del corte ({corte}): no tiene edad todavía.")
        return lb.SALE_SIN_BASE
    try:
        url = url or lb.url_de_la_base()
        print(f"Leyendo en solo lectura: {lb.describir_base(url)}…", flush=True)
        motor = lb.abrir_en_lectura(url)
        from sqlalchemy.orm import Session

        try:
            with Session(motor) as db:
                glosas = leer(db, desde, hasta)
        finally:
            motor.dispose()
    except lb.SinBase as e:
        print(f"\n{e}")
        return lb.SALE_SIN_BASE
    except Exception as e:  # noqa: BLE001 — la base caída o ilegible se dice en claro
        print(f"\nNo se pudo leer la base: {type(e).__name__}: {e}")
        return lb.SALE_SIN_BASE
    if not glosas:
        print("\nNo hay glosas en ese rango.")
        return lb.SALE_SIN_GLOSAS

    info = informe(glosas, corte)
    print(en_pantalla(info, desde, hasta))
    if not args.guardar:
        print("\nNo se guardó nada. Para dejar el CSV y el JSON: --guardar --salida <carpeta>.")
        return lb.SALE_BIEN
    args.salida.mkdir(parents=True, exist_ok=True)
    nombre = f"aging_por_pagador_corte_{corte.isoformat()}"
    (args.salida / f"{nombre}.csv").write_bytes(a_csv(info))
    (args.salida / f"{nombre}.json").write_text(a_json(info, desde, hasta), encoding="utf-8")
    print(f"\nGuardado en {args.salida}:\n  {nombre}.csv\n  {nombre}.json")
    return lb.SALE_BIEN


if __name__ == "__main__":
    raise SystemExit(main())
