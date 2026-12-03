"""Las glosas sin ningún ítem: por dónde entró cada una (F2 del plan único, 02-12-2026).

La línea base de F0 (cuadre 2, congelada el 02-12-2026 a las 8:21 a. m.) contó 1.035
glosas sin ningún renglón en `conceptos_glosa`: «Ese listado es la primera tarea real
de F2» (plan único). Yesid aprobó el 02-12-2026 (PU-32, punto 5) que primero haya una
herramienta de SOLO LECTURA que diga por qué cada una no tiene ítems. No se crean
ítems ni se les inventa ninguno.

QUÉ GLOSAS MIRA. Las mismas del cuadre 2: las del rango, por el día de llegada de la
línea base, que cuentan (sin copias ocultas ni anuladas, `informe_gestion.cuentan`) y
que no tienen ningún renglón en `conceptos_glosa`. Con el mismo rango y el mismo corte
deben dar las 1.035; hoy pueden ser otras, porque la base siguió cambiando.

POR DÓNDE ENTRÓ. Se lee de lo que la glosa trae guardado, sin abrir nada del paciente.
Cada glosa va en el primer grupo cuya señal tiene:
  1. DEVOLUCION: marcada como devolución ('1', 'S' o 'Y').
  2. RECEPCION_DGH: trae su consecutivo del DGH (la hoja I/R de la recepción).
  3. RECEPCION_LIBRO: trae la hoja, el técnico o el tipo de la recepción, sin
     consecutivo del DGH.
  4. TEXTO_SUELTO: solo trae el texto original de la glosa: entró por «Analizar» o por
     un Excel sin las columnas de la recepción.
  5. SIN_SENAL: no trae ninguna de esas señales.
El grupo es una lectura de esas señales, no una certeza: por eso cada fila trae
también las señales, una por una.

QUÉ DEJA. En la carpeta de --salida (por defecto `data/glosas_sin_items`, que git no
sube): un CSV con una fila por glosa (el número de la glosa, el mes de carga, el
pagador, el estado, el grupo y las señales en sí o no) y un JSON con el conteo por
grupo, por pagador y por mes. Sin nombres, sin cédulas y sin facturas.

Uso, en el PC del motor (C:\\motor-glosas\\repo), PowerShell normal, sin administrador:

    .\\tools\\GLOSAS_SIN_ITEMS.cmd
        Muestra el conteo. No guarda nada.
    .\\tools\\GLOSAS_SIN_ITEMS.cmd --guardar --salida "D:\\...\\GLOSAS SIN ITEMS"
        Deja el CSV y el JSON en esa carpeta.
    Otro rango: --desde 2026-01-01 --hasta 2026-12-02
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional

RAIZ = Path(__file__).resolve().parents[1]
for _ruta in (RAIZ, RAIZ / "tools"):
    if str(_ruta) not in sys.path:
        sys.path.insert(0, str(_ruta))

import linea_base_glosas as lb  # noqa: E402 — la base y el rango de F0, los mismos

CARPETA_POR_DEFECTO = RAIZ / "data" / "glosas_sin_items"
#: Lo que contó la línea base congelada (cuadre 2), para compararlo con hoy.
EN_LA_LINEA_BASE = 1035

DEVOLUCION = "DEVOLUCION"
RECEPCION_DGH = "RECEPCION_DGH"
RECEPCION_LIBRO = "RECEPCION_LIBRO"
TEXTO_SUELTO = "TEXTO_SUELTO"
SIN_SENAL = "SIN_SENAL"

#: Los grupos, en el orden en que se prueban, con lo que quieren decir.
GRUPOS = {
    DEVOLUCION: "marcada como devolución ('1', 'S' o 'Y')",
    RECEPCION_DGH: "trae su consecutivo del DGH (hoja I/R de la recepción)",
    RECEPCION_LIBRO: "trae la hoja, el técnico o el tipo de la recepción, sin consecutivo del DGH",
    TEXTO_SUELTO: "solo trae el texto original: «Analizar» o un Excel sin las columnas de la recepción",
    SIN_SENAL: "no trae ninguna señal de por dónde entró",
}

CONSULTA = (
    "SELECT historial.id, historial.creado_en, "
    "COALESCE(NULLIF(TRIM(historial.eps),''),'SIN ENTIDAD') AS pagador, "
    "COALESCE(NULLIF(TRIM(historial.estado),''),'SIN ESTADO') AS estado, "
    "TRIM(COALESCE(historial.es_devolucion,'')) AS devolucion, "
    "TRIM(COALESCE(historial.consecutivo_dgh,'')) <> '' AS con_dgh, "
    "TRIM(COALESCE(historial.etapa_recepcion,'')) AS hoja, "
    "TRIM(COALESCE(historial.tecnico_recepcion,'')) <> '' AS con_tecnico, "
    "TRIM(COALESCE(historial.tipo_glosa_excel,'')) <> '' AS con_tipo, "
    "TRIM(COALESCE(historial.texto_glosa_original,'')) <> '' AS con_texto, "
    "LENGTH(TRIM(COALESCE(historial.dictamen,''))) > 0 AS con_escrito\n"
    "FROM historial\n"
    "WHERE {rango} AND {{cuentan}}\n"
    "  AND NOT EXISTS (SELECT 1 FROM conceptos_glosa "
    "WHERE conceptos_glosa.glosa_id = historial.id)\n"
    "ORDER BY historial.id"
)


@dataclass
class GlosaSinItems:
    glosa: int
    mes_de_carga: str
    pagador: str
    estado: str
    grupo: str
    devolucion: bool
    con_consecutivo_dgh: bool
    hoja_de_recepcion: str
    con_tecnico_o_tipo: bool
    con_texto_original: bool
    con_escrito: bool


def _si(valor: Any) -> bool:
    return bool(valor) and str(valor) not in ("0", "False", "false")


def por_donde_entro(
    *,
    devolucion: str,
    con_dgh: bool,
    hoja: str,
    con_tecnico_o_tipo: bool,
    con_texto: bool,
) -> str:
    """El primer grupo cuya señal trae la glosa (ver el encabezado)."""
    if (devolucion or "").strip().upper() in ("1", "S", "Y"):
        return DEVOLUCION
    if con_dgh:
        return RECEPCION_DGH
    if (hoja or "").strip() or con_tecnico_o_tipo:
        return RECEPCION_LIBRO
    if con_texto:
        return TEXTO_SUELTO
    return SIN_SENAL


def _mes(valor: Any) -> str:
    if isinstance(valor, datetime):
        return valor.strftime("%Y-%m")
    texto = str(valor or "")
    return texto[:7] if re.match(r"^\d{4}-\d{2}", texto) else "sin fecha"


def leer(db, desde: date, hasta: date) -> list[GlosaSinItems]:
    """Las glosas del rango que cuentan y no tienen ningún ítem, con sus señales."""
    from sqlalchemy import text

    filas = db.execute(
        text(lb.sql(CONSULTA.format(rango=lb._RANGO))),
        {"desde": desde.isoformat(), "hasta": hasta.isoformat()},
    ).fetchall()
    salida = []
    for f in filas:
        tecnico_o_tipo = _si(f[7]) or _si(f[8])
        salida.append(
            GlosaSinItems(
                glosa=int(f[0]),
                mes_de_carga=_mes(f[1]),
                pagador=lb._normal(f[2], "SIN ENTIDAD"),
                estado=str(f[3] or "SIN ESTADO").strip().upper(),
                grupo=por_donde_entro(
                    devolucion=str(f[4] or ""),
                    con_dgh=_si(f[5]),
                    hoja=str(f[6] or ""),
                    con_tecnico_o_tipo=tecnico_o_tipo,
                    con_texto=_si(f[9]),
                ),
                devolucion=str(f[4] or "").strip().upper() in ("1", "S", "Y"),
                con_consecutivo_dgh=_si(f[5]),
                hoja_de_recepcion=str(f[6] or "").strip().upper(),
                con_tecnico_o_tipo=tecnico_o_tipo,
                con_texto_original=_si(f[9]),
                con_escrito=_si(f[10]),
            )
        )
    return salida


def resumen(glosas: list[GlosaSinItems], desde: date, hasta: date) -> dict:
    por_grupo = Counter(g.grupo for g in glosas)
    return {
        "que_es": (
            "Las glosas del rango que cuentan (sin copias ocultas ni anuladas) y no tienen "
            "ningún renglón en conceptos_glosa. Solo lectura: no se creó ni se cambió nada."
        ),
        "rango": {"desde": desde.isoformat(), "hasta": hasta.isoformat()},
        "total": len(glosas),
        "en_la_linea_base": {
            "glosas": EN_LA_LINEA_BASE,
            "nota": (
                "Las del cuadre 2 de la línea base congelada el 02-12-2026 a las 8:21 a. m. "
                "Hoy pueden ser otras: la base siguió cambiando."
            ),
        },
        "por_grupo": [
            {"grupo": grupo, "quiere_decir": GRUPOS[grupo], "glosas": por_grupo.get(grupo, 0)}
            for grupo in GRUPOS
        ],
        "por_pagador": [
            {"pagador": p, "glosas": n} for p, n in Counter(g.pagador for g in glosas).most_common()
        ],
        "por_mes_de_carga": [
            {"mes": m, "glosas": n}
            for m, n in sorted(Counter(g.mes_de_carga for g in glosas).items())
        ],
        "con_escrito": sum(1 for g in glosas if g.con_escrito),
    }


def a_csv(glosas: list[GlosaSinItems]) -> bytes:
    salida = io.StringIO()
    escritor = csv.writer(salida, delimiter=";")
    campos = list(GlosaSinItems.__dataclass_fields__)
    escritor.writerow(campos)
    for g in glosas:
        fila = asdict(g)
        escritor.writerow(
            ["sí" if fila[c] is True else "no" if fila[c] is False else fila[c] for c in campos]
        )
    return salida.getvalue().encode("utf-8-sig")


#: Lo que no puede salir: una factura (HUS…), una cédula o un correo.
_DATO_PERSONAL = re.compile(r"HUS\d{3,}|\b\d{6,11}\b|@", re.IGNORECASE)


def datos_personales(glosas: list[GlosaSinItems]) -> list[str]:
    """Lo que tenga forma de factura, cédula o correo en los campos de texto."""
    malos = []
    for g in glosas:
        for valor in (g.pagador, g.estado, g.hoja_de_recepcion):
            if _DATO_PERSONAL.search(valor or ""):
                malos.append(valor)
    return malos


def en_pantalla(info: dict) -> str:
    renglones = [
        f"Glosas sin ningún ítem, del {info['rango']['desde']} al {info['rango']['hasta']}: "
        f"{info['total']} (la línea base congelada contó {EN_LA_LINEA_BASE}).",
        "",
        "Por dónde entró (el primer grupo cuya señal trae la glosa):",
    ]
    for g in info["por_grupo"]:
        renglones.append(f"  · {g['grupo']}: {g['glosas']} — {g['quiere_decir']}")
    renglones += ["", "Los pagadores con más:"]
    renglones += [f"  · {p['pagador']}: {p['glosas']}" for p in info["por_pagador"][:10]]
    renglones += [
        "",
        f"Con escrito guardado: {info['con_escrito']}. Ninguna entra en el indicador 3, que se "
        "mide sobre los ítems.",
    ]
    return "\n".join(renglones)


def main(argv: Optional[list[str]] = None, *, url: Optional[str] = None) -> int:
    from app.core.tz import ahora_bogota

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    hoy = ahora_bogota().date()
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--desde", type=lb._fecha, default=lb.DESDE_POR_DEFECTO, help="AAAA-MM-DD")
    parser.add_argument("--hasta", type=lb._fecha, default=hoy, help="AAAA-MM-DD (hoy)")
    parser.add_argument("--guardar", action="store_true", help="deja el CSV y el JSON")
    parser.add_argument("--salida", type=Path, default=CARPETA_POR_DEFECTO, help="carpeta")
    args = parser.parse_args(argv)
    if args.hasta < args.desde:
        print(f"La fecha --hasta ({args.hasta}) va antes de --desde ({args.desde}).")
        return lb.SALE_SIN_BASE

    try:
        url = url or lb.url_de_la_base()
        print(f"Leyendo en solo lectura: {lb.describir_base(url)}…", flush=True)
        motor = lb.abrir_en_lectura(url)
        from sqlalchemy.orm import Session

        try:
            with Session(motor) as db:
                glosas = leer(db, args.desde, args.hasta)
        finally:
            motor.dispose()
    except lb.SinBase as e:
        print(f"\n{e}")
        return lb.SALE_SIN_BASE
    except Exception as e:  # noqa: BLE001 — la base caída o ilegible se dice en claro
        print(f"\nNo se pudo leer la base: {type(e).__name__}: {e}")
        return lb.SALE_SIN_BASE

    info = resumen(glosas, args.desde, args.hasta)
    print(en_pantalla(info))
    malos = datos_personales(glosas)
    if malos:
        print(f"\nNo se guarda: hay {len(malos)} dato(s) con forma de factura, cédula o correo.")
        return lb.SALE_NO_CUADRA
    if not args.guardar:
        print("\nNo se guardó nada. Para dejar el CSV y el JSON: --guardar --salida <carpeta>.")
        return lb.SALE_BIEN
    args.salida.mkdir(parents=True, exist_ok=True)
    base = f"glosas_sin_items_{args.desde.isoformat()}_a_{args.hasta.isoformat()}"
    (args.salida / f"{base}.csv").write_bytes(a_csv(glosas))
    (args.salida / f"{base}.json").write_text(
        json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\nGuardado en {args.salida}:\n  {base}.csv\n  {base}.json")
    return lb.SALE_BIEN


if __name__ == "__main__":
    raise SystemExit(main())
