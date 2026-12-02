"""Las tres causas que más plata cuestan, mes a mes, con el área que debe corregirlas (F4).

El plan único (F4 · causa-raiz-glosas): «informe mensual con las tres causas que más
plata cuestan y el área que debe corregirlas. La suma de las filas tiene que dar
exacto el total del CSV congelado.» Es el indicador 7 de la línea base: «top 3 con área
responsable».

CÓMO SE CUENTA.
- Las glosas son las de la línea base: el mismo rango, el mismo día de llegada y las
  mismas que cuentan (sin copias ocultas ni anuladas). Se reusa `linea_base_glosas`.
- La plata es el valor objetado. Cada glosa se reparte entre las causas de sus ítems
  (los conceptos del DGH), cuando la suma de sus ítems da el valor de la glosa; si no
  tiene ítems, o no cuadran, va entera a la causa de la glosa («SIN CODIGO» si no
  tiene). Así la suma de todas las filas da exacto el total de las glosas, al centavo.
  En la línea base congelada, 6.565 glosas tienen ítems que suman su valor y 1.035 no
  tienen ítems: sin el reparto, el 95 % de la plata saldría «SIN CODIGO».
- Cada mes trae sus tres causas con más plata y una fila «Las demás», para que el mes
  sume su total.
- Con `--linea-base` (el CSV congelado de F0), el informe usa el rango de la línea base
  y cuenta solo las glosas que ya estaban cargadas a la hora del corte: lo que entró
  después no estaba en la foto. Su total se compara con el renglón «total de registros»:
  si no da, se dice y no se guarda nada.
- Aparte, lo que pide el plan de las devoluciones: la plata de la causal DE (repartida
  por los ítems) frente a la de la hoja DEVOLUCIONES.
- El área sale de `app/data/area_por_causal.json`, que confirmó Yesid el 02-12-2026
  («sí a las áreas», PU-34). Si la tabla vuelve a «confirmada»: false (una propuesta
  nueva), el informe lo dice en cada corrida.

Solo lee: abre la base en modo de solo lectura, como la línea base. No lleva nombres,
cédulas ni facturas.

Uso, en el PC del motor, PowerShell normal, sin administrador:
    cd C:\\motor-glosas\\repo
    .\\tools\\CAUSA_RAIZ_GLOSAS.cmd --linea-base data\\linea_base\\linea_base_glosas_2026-01-01_a_2026-12-02.csv
    .\\tools\\CAUSA_RAIZ_GLOSAS.cmd --desde 2026-12-01 --guardar --salida "D:\\...\\CAUSA RAIZ"
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, NamedTuple, Optional

RAIZ = Path(__file__).resolve().parents[1]
for _ruta in (RAIZ, RAIZ / "tools"):
    if str(_ruta) not in sys.path:
        sys.path.insert(0, str(_ruta))

import linea_base_glosas as lb  # noqa: E402 — la base, el rango y la plata de F0
from _dinero import a_texto  # noqa: E402

AREAS = RAIZ / "app" / "data" / "area_por_causal.json"
CARPETA_POR_DEFECTO = RAIZ / "data" / "causa_raiz"
SIN_CODIGO = "SIN CODIGO"
LAS_DEMAS = "Las demás"
CUANTAS = 3
DEVOLUCION = "DE"  # la familia de las devoluciones (Res. 2284 de 2023)
# Como los bots de OBJECIONES: «TA0801» o «TA08 01 TARIFAS…»; «TA08» si solo trae el
# concepto general (el motor guarda así algunos). Lo demás («N/A», vacío) es SIN CODIGO.
_CODIGO = re.compile(r"^([A-Z]{2})\s*(\d{2})(?:\s*(\d{2}))?\b")

# Lo cargado hasta la hora del corte (`creado_en` se guarda en UTC). Sin fecha de carga,
# cuenta, como en la línea base.
_HASTA_EL_CORTE = (
    " AND (historial.creado_en IS NULL OR datetime(historial.creado_en) <= datetime(:corte))"
)
CONSULTA_GLOSAS = (
    "SELECT historial.id, " + lb.DIA_DE_LLEGADA + " AS dia, "
    "COALESCE(NULLIF(UPPER(TRIM(historial.codigo_glosa)),''),'') AS causal, "
    "COALESCE(historial.valor_objetado,0) AS valor, "
    "TRIM(COALESCE(historial.es_devolucion,'')) AS hoja\n"
    "FROM historial\n"
    "WHERE {rango} AND {{cuentan}}{corte}\n"
    "ORDER BY historial.id"
)
# Los ítems de esas mismas glosas, en una sola consulta (sin unir las tablas: las dos
# tienen `creado_en`, y el día de llegada lo nombra sin tabla).
CONSULTA_ITEMS = (
    "SELECT glosa_id, COALESCE(NULLIF(UPPER(TRIM(codigo_glosa)),''),'') AS causal, "
    "COALESCE(valor_objetado,0) AS valor\n"
    "FROM conceptos_glosa\n"
    "WHERE glosa_id IN (SELECT historial.id FROM historial WHERE {rango} AND {{cuentan}}{corte})\n"
    "ORDER BY glosa_id, id"
)


class Glosa(NamedTuple):
    id: int
    mes: str
    causal: str
    valor: Decimal
    de_la_hoja: bool  # viene de la hoja DEVOLUCIONES (es_devolucion = '1')


def causa(codigo: Any) -> str:
    """El código de la causa, limpio: «TA08 01 TARIFAS…» → «TA0801». Sin código, SIN CODIGO."""
    m = _CODIGO.match(str(codigo or "").strip().upper())
    return f"{m.group(1)}{m.group(2)}{m.group(3) or ''}" if m else SIN_CODIGO


def areas(ruta: Path = AREAS) -> dict:
    return json.loads(ruta.read_text(encoding="utf-8"))


def area_de(codigo: str, tabla: dict) -> str:
    if codigo in (tabla.get("por_codigo") or {}):
        return tabla["por_codigo"][codigo]
    return (tabla.get("por_familia") or {}).get(codigo[:2], tabla.get("sin_area") or "")


def nombre_de(codigo: str) -> str:
    """El nombre de la causa en el catálogo del motor; sin él, vacío (no se inventa)."""
    if codigo == SIN_CODIGO:
        return "La glosa no trae un código de causa reconocible"
    from app.services.catalogo_glosas import nombre_del_concepto, obtener_concepto

    corto = nombre_del_concepto(codigo)
    if corto:
        return corto
    completo = (obtener_concepto(codigo) or "").strip()
    return re.split(r"(?<=\.)\s", completo, maxsplit=1)[0][:160] if completo else ""


def repartir(
    valor: Decimal, causal: str, items: list[tuple[str, Decimal]]
) -> list[tuple[str, Decimal]]:
    """La plata de una glosa, repartida por causa. Siempre suma exacto `valor`."""
    if items and abs(sum(v for _c, v in items) - valor) <= lb.TOLERANCIA_PESOS:
        partes = [(causa(c), v) for c, v in items]
        # El centavo de diferencia, si lo hay, va al último ítem: la glosa suma exacto.
        diferencia = valor - sum(v for _c, v in partes)
        codigo, ultimo = partes[-1]
        partes[-1] = (codigo, ultimo + diferencia)
        return partes
    return [(causa(causal), valor)]


@dataclass
class Fila:
    mes: str
    puesto: int
    causa: str
    nombre: str
    area: str
    glosas: int
    valor: Decimal
    del_mes: Optional[float]


def corte_en_utc(corte: datetime) -> str:
    """La hora del corte como la guarda la base (`creado_en`, en UTC y sin zona)."""
    from app.core.tz import TZ_BOGOTA

    if corte.tzinfo is None:
        corte = corte.replace(tzinfo=TZ_BOGOTA)
    return corte.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def leer(
    db, desde: date, hasta: date, corte: Optional[datetime] = None
) -> tuple[list[Glosa], dict[int, list[tuple[str, Decimal]]]]:
    """Las glosas del rango y sus ítems, por glosa. Con `corte`, solo lo cargado hasta ahí."""
    from sqlalchemy import text

    params = {"desde": desde.isoformat(), "hasta": hasta.isoformat()}
    condicion = ""
    if corte is not None:
        params["corte"] = corte_en_utc(corte)
        condicion = _HASTA_EL_CORTE
    glosas = [
        Glosa(
            int(f[0]),
            str(f[1] or "")[:7] or "SIN FECHA",
            str(f[2] or ""),
            lb._pesos(f[3]),
            f[4] == "1",
        )
        for f in db.execute(
            text(lb.sql(CONSULTA_GLOSAS.format(rango=lb._RANGO, corte=condicion))), params
        )
    ]
    items: dict[int, list[tuple[str, Decimal]]] = defaultdict(list)
    for f in db.execute(
        text(lb.sql(CONSULTA_ITEMS.format(rango=lb._RANGO, corte=condicion))), params
    ):
        items[int(f[0])].append((str(f[1] or ""), lb._pesos(f[2])))
    return glosas, items


def informe(glosas: list[Glosa], items: dict, tabla: dict, cuantas: int = CUANTAS) -> dict:
    """Por mes: las causas que más plata cuestan, «Las demás» y el total del mes."""
    plata: dict[str, dict[str, Decimal]] = defaultdict(lambda: defaultdict(Decimal))
    cuantas_glosas: dict[str, dict[str, set]] = defaultdict(lambda: defaultdict(set))
    total_mes: dict[str, Decimal] = defaultdict(Decimal)
    de_ids: set[int] = set()
    de_valor = hoja_valor = Decimal("0")
    hoja_glosas = 0
    for g in glosas:
        total_mes[g.mes] += g.valor
        if g.de_la_hoja:
            hoja_glosas += 1
            hoja_valor += g.valor
        for codigo, parte in repartir(g.valor, g.causal, items.get(g.id, [])):
            plata[g.mes][codigo] += parte
            cuantas_glosas[g.mes][codigo].add(g.id)
            if codigo.startswith(DEVOLUCION):
                de_ids.add(g.id)
                de_valor += parte
    filas: list[Fila] = []
    for mes in sorted(total_mes):
        orden = sorted(plata[mes].items(), key=lambda kv: (-kv[1], kv[0]))
        total = total_mes[mes]
        for puesto, (codigo, valor) in enumerate(orden[:cuantas], 1):
            filas.append(
                Fila(
                    mes=mes,
                    puesto=puesto,
                    causa=codigo,
                    nombre=nombre_de(codigo),
                    area=area_de(codigo, tabla),
                    glosas=len(cuantas_glosas[mes][codigo]),
                    valor=valor,
                    del_mes=float(valor / total * 100) if total else None,
                )
            )
        resto = orden[cuantas:]
        if resto:
            valor = sum(v for _c, v in resto)
            ids = set().union(*(cuantas_glosas[mes][c] for c, _v in resto))
            filas.append(
                Fila(
                    mes=mes,
                    puesto=0,
                    causa=LAS_DEMAS,
                    nombre=f"{len(resto)} causas más",
                    area="",
                    glosas=len(ids),
                    valor=valor,
                    del_mes=float(valor / total * 100) if total else None,
                )
            )
    return {
        "filas": filas,
        "total_por_mes": dict(total_mes),
        "total": sum(total_mes.values(), Decimal("0")),
        "glosas": len(glosas),
        "areas_confirmadas": bool(tabla.get("confirmada")),
        "devoluciones": {
            "causal_de": {"glosas": len(de_ids), "valor": de_valor},
            "hoja": {"glosas": hoja_glosas, "valor": hoja_valor},
        },
    }


@dataclass
class LineaBase:
    """Lo que se compara del CSV congelado de F0."""

    glosas: int
    total: Decimal
    desde: date
    hasta: date
    corte: datetime


def leer_linea_base(ruta: Path) -> LineaBase:
    """El total, el rango y la hora del corte del CSV congelado de F0."""
    texto = ruta.read_text(encoding="utf-8-sig")
    datos: dict[tuple[str, str], dict] = {}
    for fila in csv.DictReader(io.StringIO(texto), delimiter=";"):
        clave = ((fila.get("seccion") or "").strip(), (fila.get("clave") or "").strip())
        datos.setdefault(clave, fila)
    try:
        total = datos[("total", "total de registros")]
        return LineaBase(
            glosas=int(total.get("glosas") or 0),
            total=Decimal(str(total.get("valor_objetado") or "0")),
            desde=date.fromisoformat(datos[("rango", "desde")]["detalle"].strip()),
            hasta=date.fromisoformat(datos[("rango", "hasta")]["detalle"].strip()),
            corte=datetime.fromisoformat(datos[("corte", "fecha de corte")]["detalle"].strip()),
        )
    except KeyError as e:
        raise ValueError(
            f"{ruta.name} no trae el renglón {e.args[0][0]} · {e.args[0][1]}"
        ) from None


def cuadra(info: dict, base: LineaBase) -> list[str]:
    """Lo que no cuadra contra la línea base congelada (vacío si cuadra)."""
    problemas = []
    if info["glosas"] != base.glosas:
        problemas.append(
            f"glosas: el informe cuenta {info['glosas']} y la línea base {base.glosas}"
        )
    if abs(info["total"] - base.total) > lb.TOLERANCIA_PESOS:
        problemas.append(
            f"plata: el informe suma {a_texto(info['total'])} y la línea base {a_texto(base.total)}"
        )
    return problemas


def en_pantalla(info: dict, desde: date, hasta: date) -> str:
    renglones = [
        f"Las causas que más plata cuestan, del {desde.isoformat()} al {hasta.isoformat()}: "
        f"{info['glosas']} glosas, {a_texto(info['total'])} objetados.",
    ]
    if not info["areas_confirmadas"]:
        renglones.append(
            "Las áreas de la tabla son una propuesta: falta que Yesid las confirme "
            "(app/data/area_por_causal.json)."
        )
    mes_actual = None
    for f in info["filas"]:
        if f.mes != mes_actual:
            mes_actual = f.mes
            renglones.append(f"\n{f.mes} · {a_texto(info['total_por_mes'][f.mes])} en el mes:")
        pct = f" ({f.del_mes:.1f} %)" if f.del_mes is not None else ""
        if f.puesto:
            renglones.append(
                f"  {f.puesto}. {f.causa} · {f.nombre or 'sin nombre en el catálogo'} · "
                f"{a_texto(f.valor)}{pct} · {f.glosas} glosas · área: {f.area}"
            )
        else:
            renglones.append(
                f"  · {LAS_DEMAS} ({f.nombre}): {a_texto(f.valor)}{pct} · {f.glosas} glosas"
            )
    de, hoja = info["devoluciones"]["causal_de"], info["devoluciones"]["hoja"]
    renglones.append(
        f"\nDevoluciones: por la causal DE, repartida por los ítems, {de['glosas']} glosas y "
        f"{a_texto(de['valor'])}; por la hoja DEVOLUCIONES, {hoja['glosas']} glosas y "
        f"{a_texto(hoja['valor'])}."
    )
    if de["valor"] > hoja["valor"]:
        renglones.append(
            f"  Hallazgo: por la causal DE sale {a_texto(de['valor'] - hoja['valor'])} más que por la hoja."
        )
    return "\n".join(renglones)


def a_csv(info: dict) -> bytes:
    """Una fila por causa y mes, el TOTAL (la suma de las filas) y, aparte, las devoluciones."""
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    w.writerow(
        ["mes", "puesto", "causa", "nombre", "area", "glosas", "valor_objetado", "pct_del_mes"]
    )
    for f in info["filas"]:
        w.writerow(
            [
                f.mes,
                f.puesto or "",
                f.causa,
                f.nombre,
                f.area,
                f.glosas,
                str(f.valor),
                f"{f.del_mes:.2f}" if f.del_mes is not None else "",
            ]
        )
    w.writerow(["TOTAL", "", "", "", "", info["glosas"], str(info["total"]), ""])
    de, hoja = info["devoluciones"]["causal_de"], info["devoluciones"]["hoja"]
    w.writerow(
        [
            "aparte",
            "",
            "causal DE, repartida por los ítems",
            "",
            "",
            de["glosas"],
            str(de["valor"]),
            "",
        ]
    )
    w.writerow(["aparte", "", "hoja DEVOLUCIONES", "", "", hoja["glosas"], str(hoja["valor"]), ""])
    return buf.getvalue().encode("utf-8-sig")


def a_json(info: dict, desde: date, hasta: date, corte: Optional[datetime]) -> str:
    de, hoja = info["devoluciones"]["causal_de"], info["devoluciones"]["hoja"]
    datos = {
        "desde": desde.isoformat(),
        "hasta": hasta.isoformat(),
        "cargadas_hasta": corte.isoformat() if corte else None,
        "glosas": info["glosas"],
        "total": str(info["total"]),
        "areas_confirmadas": info["areas_confirmadas"],
        "filas": [{**f.__dict__, "valor": str(f.valor)} for f in info["filas"]],
        "devoluciones": {
            "causal_de": {"glosas": de["glosas"], "valor": str(de["valor"])},
            "hoja": {"glosas": hoja["glosas"], "valor": str(hoja["valor"])},
        },
    }
    return json.dumps(datos, ensure_ascii=False, indent=2)


def main(argv: Optional[list[str]] = None, *, url: Optional[str] = None) -> int:
    from app.core.tz import TZ_BOGOTA, ahora_bogota

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--desde", type=lb._fecha, help="AAAA-MM-DD (01-01-2026)")
    parser.add_argument("--hasta", type=lb._fecha, help="AAAA-MM-DD (hoy)")
    parser.add_argument(
        "--linea-base", type=Path, help="el CSV congelado de F0: su rango, su corte y su total"
    )
    parser.add_argument("--guardar", action="store_true", help="deja el CSV y el JSON")
    parser.add_argument("--salida", type=Path, default=CARPETA_POR_DEFECTO, help="carpeta")
    args = parser.parse_args(argv)

    base: Optional[LineaBase] = None
    corte: Optional[datetime] = None
    if args.linea_base:
        try:
            base = leer_linea_base(args.linea_base)
        except (OSError, ValueError) as e:
            print(f"No se pudo leer la línea base: {e}")
            return lb.SALE_SIN_BASE
        if (args.desde and args.desde != base.desde) or (args.hasta and args.hasta != base.hasta):
            print("Con --linea-base manda su rango: no se usan --desde ni --hasta.")
        desde, hasta, corte = base.desde, base.hasta, base.corte
        print(
            f"Rango de la línea base: del {desde.isoformat()} al {hasta.isoformat()}, con lo cargado "
            f"hasta el {corte.astimezone(TZ_BOGOTA):%d/%m/%Y %H:%M} (hora de Bogotá)."
        )
    else:
        desde = args.desde or lb.DESDE_POR_DEFECTO
        hasta = args.hasta or ahora_bogota().date()
    if hasta < desde:
        print(f"La fecha --hasta ({hasta}) va antes de --desde ({desde}).")
        return lb.SALE_SIN_BASE
    try:
        url = url or lb.url_de_la_base()
        print(f"Leyendo en solo lectura: {lb.describir_base(url)}…", flush=True)
        motor = lb.abrir_en_lectura(url)
        from sqlalchemy.orm import Session

        try:
            with Session(motor) as db:
                glosas, items = leer(db, desde, hasta, corte)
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

    info = informe(glosas, items, areas())
    print(en_pantalla(info, desde, hasta))
    if base is not None:
        problemas = cuadra(info, base)
        if problemas:
            print("\nNO CUADRA con la línea base congelada:\n  · " + "\n  · ".join(problemas))
            print(
                "No se guarda nada. Las glosas cargadas antes del corte cambiaron después "
                "(se ocultaron, se anularon o les cambió el valor o la fecha de recepción)."
            )
            return lb.SALE_NO_CUADRA
        print(f"\nCuadra con la línea base congelada: {base.glosas} glosas, {a_texto(base.total)}.")
    if not args.guardar:
        print("\nNo se guardó nada. Para dejar el CSV y el JSON: --guardar --salida <carpeta>.")
        return lb.SALE_BIEN
    args.salida.mkdir(parents=True, exist_ok=True)
    nombre = f"causa_raiz_glosas_{desde.isoformat()}_a_{hasta.isoformat()}"
    (args.salida / f"{nombre}.csv").write_bytes(a_csv(info))
    (args.salida / f"{nombre}.json").write_text(a_json(info, desde, hasta, corte), encoding="utf-8")
    print(f"\nGuardado en {args.salida}:\n  {nombre}.csv\n  {nombre}.json")
    return lb.SALE_BIEN


if __name__ == "__main__":
    raise SystemExit(main())
