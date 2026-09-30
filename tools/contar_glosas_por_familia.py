"""Cuenta las glosas del motor por familia, entidad y quién escribió el escrito.

30-09-2026, fase 0 del plan `docs/PLAN_MOTOR_SIN_IA_DE_PAGO.md`. Para saber
por qué familia de glosa empezar a armar el escrito sin IA, hay que saber
dónde está el volumen y la plata. Esto lo dice sin sacar un solo dato del
paciente: solo cuenta conceptos y suma valores objetados.

Uso, en el PC del motor y con la sesión normal:

    doble clic en tools\\CONTAR_GLOSAS_POR_FAMILIA.cmd        (últimos 90 días)
    .\\tools\\CONTAR_GLOSAS_POR_FAMILIA.cmd --dias 30       (en PowerShell, con «.\\»)

Se corre desde la carpeta donde corre el motor: la base que cuenta es la de
esa carpeta.

Además de la pantalla, deja un CSV en `data\\conteos\\` con las mismas cifras.
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from collections.abc import Iterable
from datetime import datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]

# Lo que guarda el motor en «modelo_ia» cuando el escrito NO lo escribió una IA.
_SIN_IA = {"texto_fijo", "plantilla", "abstencion", "directo_auditor"}
_FAMILIA = re.compile(r"^\s*([A-Z]{2})\d")


def familia(codigo: str | None) -> str:
    """«TA0801» → «TA». Lo que no tenga forma de código va aparte."""
    m = _FAMILIA.match(str(codigo or "").upper())
    return m.group(1) if m else "SIN CÓDIGO"


def quien_escribio(modelo_ia: str | None) -> str:
    """Quién escribió el escrito, en cinco grupos."""
    m = str(modelo_ia or "").strip().lower()
    if m in _SIN_IA:
        return "Sin IA (texto fijo o plantilla)"
    if "groq" in m or "gpt-oss" in m or "llama" in m:
        return "Groq"
    if "claude" in m or "anthropic" in m:
        return "Anthropic"
    if "gemini" in m:
        return "Gemini"
    return "Sin dato"


def resumir(filas: Iterable[tuple]) -> dict[str, dict[str, list[float]]]:
    """Cuenta y suma por familia, entidad y quién escribió.

    Cada fila es (codigo_glosa, eps, valor_objetado, modelo_ia). Devuelve
    {"familia": {clave: [conceptos, valor]}, "entidad": {…}, "quien": {…}}.
    """
    salida: dict[str, dict[str, list[float]]] = {"familia": {}, "entidad": {}, "quien": {}}
    for codigo, eps, valor, modelo in filas:
        v = float(valor or 0)
        claves = {
            "familia": familia(codigo),
            "entidad": str(eps or "SIN ENTIDAD").strip().upper() or "SIN ENTIDAD",
            "quien": quien_escribio(modelo),
        }
        for grupo, clave in claves.items():
            acum = salida[grupo].setdefault(clave, [0, 0.0])
            acum[0] += 1
            acum[1] += v
    return salida


def _pesos(v: float) -> str:
    return f"$ {v:,.0f}".replace(",", ".")


def _tabla(titulo: str, datos: dict[str, list[float]], tope: int | None = None) -> list[str]:
    total_n = sum(n for n, _ in datos.values()) or 1
    filas = sorted(datos.items(), key=lambda kv: kv[1][1], reverse=True)
    lineas = ["", titulo, "-" * len(titulo)]
    for clave, (n, v) in filas[:tope] if tope else filas:
        lineas.append(f"  {clave[:40]:<40} {int(n):>7} conceptos  {n / total_n:>6.1%}  {_pesos(v)}")
    if tope and len(filas) > tope:
        lineas.append(f"  (y {len(filas) - tope} entidades más, en el CSV)")
    return lineas


def _que_base() -> tuple[str, bool]:
    """(cuál base se va a leer, si existe), sin mostrar contraseñas.

    30-09-2026 — Yesid la corrió desde `D:\\USUARIO CARTERA\\Documents\\
    motor-glosas-hus`, que no es la carpeta donde corre el motor. La base es
    la que dice el `.env` de la carpeta (en el PC del motor,
    `data\\motorglosas.db`); sin `.env`, `glosas.db` en la raíz. Desde otra
    copia se cuenta otra base, o ninguna: SQLite crearía un archivo vacío, y
    en el PC ya hay un `glosas.db` de 0 bytes (bitácora). Vacía no cuenta.
    """
    sys.path.insert(0, str(RAIZ))
    from app.database import engine

    url = engine.url
    if url.drivername.startswith("sqlite"):
        ruta = url.database or ""
        return ruta, bool(ruta) and Path(ruta).is_file() and Path(ruta).stat().st_size > 0
    return f"{url.drivername} en {url.host}/{url.database}", True


def _leer_de_la_base(dias: int) -> list[tuple]:
    sys.path.insert(0, str(RAIZ))
    from app.database import SessionLocal
    from app.models.db import GlosaRecord

    desde = datetime.now(timezone.utc) - timedelta(days=dias)
    db = SessionLocal()
    try:
        return (
            db.query(
                GlosaRecord.codigo_glosa,
                GlosaRecord.eps,
                GlosaRecord.valor_objetado,
                GlosaRecord.modelo_ia,
            )
            .filter(GlosaRecord.creado_en >= desde)
            .all()
        )
    finally:
        db.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dias", type=int, default=90, help="cuántos días hacia atrás")
    args = parser.parse_args(argv)

    base, existe = _que_base()
    print(f"Base que se lee: {base}")
    if not existe:
        print(
            "\nEn esta carpeta no está la base del motor. Córralo desde la carpeta "
            "donde corre el motor (según la bitácora, C:\\motor-glosas\\repo)."
        )
        return 2
    filas = _leer_de_la_base(args.dias)
    if not filas:
        print(f"No hay glosas en los últimos {args.dias} días.")
        return 1
    r = resumir(filas)
    total = sum(v for _, v in r["familia"].values())
    lineas = [
        f"GLOSAS DE LOS ÚLTIMOS {args.dias} DÍAS: {len(filas)} conceptos, {_pesos(total)} objetados",
        "(solo cuentas y sumas: ningún dato del paciente)",
    ]
    lineas += _tabla("POR FAMILIA DE GLOSA", r["familia"])
    lineas += _tabla("POR ENTIDAD (las 15 de más plata)", r["entidad"], tope=15)
    lineas += _tabla("QUIÉN ESCRIBIÓ EL ESCRITO", r["quien"])
    print("\n".join(lineas))

    carpeta = RAIZ / "data" / "conteos"
    carpeta.mkdir(parents=True, exist_ok=True)
    archivo = carpeta / f"conteo_glosas_{datetime.now():%Y%m%d_%H%M}.csv"
    with archivo.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["grupo", "clave", "conceptos", "valor_objetado"])
        for grupo, datos in r.items():
            for clave, (n, v) in sorted(datos.items(), key=lambda kv: -kv[1][1]):
                w.writerow([grupo, clave, int(n), round(v)])
    print(f"\nCSV: {archivo}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
