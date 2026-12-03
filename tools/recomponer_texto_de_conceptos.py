"""recomponer_texto_de_conceptos.py — Rehace el texto de las glosas importadas con los
conceptos repetidos juntos.

01-12-2026. Yesid: «HAZ LO DE JUNTAR LOS CONCEPTOS REPETIDOS». Desde ese día la
importación del Excel de recepción junta en un solo bloque los renglones con la misma
glosa (`recepcion_service.componer_texto_desde_conceptos`, con la regla de MG-24). Pero el
texto de las glosas que ya estaban en la base se armó antes, y el de las grandes quedó
cortado en 30.000 letras: la GL-7063 de MUNDIAL (129 conceptos), la GL-7071 (50) y la
GL-8045 de AXA (84). Con el texto cortado la IA no ve los últimos conceptos, y el motor no
reparte el valor ni la sección de cada causal.

Este comando vuelve a armar ese texto desde los conceptos guardados, igual que lo haría la
importación de hoy. Solo toca el texto que armó la importación (el que empieza con
«[CONCEPTOS GLOSADOS»): el que escribió alguien a mano no se toca nunca. No cambia el
escrito, el código de respuesta ni el veredicto. Para que el escrito use el texto nuevo, la
glosa se vuelve a analizar («🧠 Re-analizar con IA»), y eso sí es una llamada a la IA.

USO  (PowerShell, desde C:\\motor-glosas\\repo, sesión normal, sin administrador)

    :: 1) Ver cuáles están cortadas y cómo quedarían (solo lee, no cambia nada)
    venv\\Scripts\\python.exe tools\\recomponer_texto_de_conceptos.py

    :: 2) Piloto: una sola
    venv\\Scripts\\python.exe tools\\recomponer_texto_de_conceptos.py --glosa 7063 --aplicar

    :: 3) Todas las cortadas
    venv\\Scripts\\python.exe tools\\recomponer_texto_de_conceptos.py --aplicar

    :: Unas en particular, cortadas o no:  --glosa 7063 --glosa 7071
    :: Todas las del texto de la importación que cambiarían, cortadas o no:  --todas

La última línea dice cuántas se rehacen y cuántas siguen cortadas después, con las que ya
estaban iguales, y cuántas de esas son de cada entidad (03-12-2026: es el dato para decidir
si se sube el tope de 30.000 letras, P-307).
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

_RAIZ = Path(__file__).resolve().parents[1]
if str(_RAIZ) not in sys.path:
    sys.path.insert(0, str(_RAIZ))

ANCHO = 78
_BLOQUE = re.compile(r"^CONCEPTO\s+\d+:", re.MULTILINE)


def _cortado(texto: str) -> bool:
    return "[... TRUNCADO]" in (texto or "").upper()


def candidatas(db, ids: list[int] | None = None, todas: bool = False) -> list:
    """Las glosas con el texto de la importación: las pedidas con --glosa; si no, las
    que tienen el texto cortado, o todas con --todas."""
    from app.models.db import GlosaRecord
    from app.services.recepcion_service import MARCA_TEXTO_CONCEPTOS

    consulta = db.query(GlosaRecord)
    if ids:
        consulta = consulta.filter(GlosaRecord.id.in_(ids))
    else:
        consulta = consulta.filter(
            GlosaRecord.texto_glosa_original.like(f"{MARCA_TEXTO_CONCEPTOS}%")
        )
    glosas = consulta.order_by(GlosaRecord.id).all()
    if ids or todas:
        return glosas
    return [g for g in glosas if _cortado(g.texto_glosa_original)]


def como_quedaria(db, glosa) -> dict:
    """Lo que haría con una glosa: el texto nuevo y por qué se cambia o no."""
    from app.models.db import ConceptoGlosaRecord
    from app.services.recepcion_service import (
        MARCA_TEXTO_CONCEPTOS,
        componer_texto_desde_conceptos,
    )

    actual = (glosa.texto_glosa_original or "").strip()
    conceptos = (
        db.query(ConceptoGlosaRecord).filter(ConceptoGlosaRecord.glosa_id == glosa.id).count()
    )
    fila = {
        "glosa_id": glosa.id,
        "factura": glosa.factura or "",
        "eps": glosa.eps or "",
        "conceptos": conceptos,
        "antes": len(actual),
        "antes_cortado": _cortado(actual),
        "nuevo": "",
    }
    if actual and not actual.startswith(MARCA_TEXTO_CONCEPTOS):
        fila["que"] = "TEXTO A MANO: NO SE TOCA"
        return fila
    nuevo = componer_texto_desde_conceptos(db, glosa) if conceptos else ""
    if not nuevo:
        fila["que"] = "SIN CONCEPTOS: NO SE TOCA"
    elif nuevo == actual:
        fila["que"] = "YA ESTÁ IGUAL"
    else:
        fila.update(nuevo=nuevo, que="SE REHACE")
    fila.update(
        bloques=len(_BLOQUE.findall(nuevo or actual)),
        despues=len(nuevo or actual),
        despues_cortado=_cortado(nuevo or actual),
    )
    return fila


def por_entidad(filas: list[dict], cuantas: int = 8) -> str:
    """«COOSALUD 270 · FAMISANAR EPS 31 · … · otras 12»: cuántas son de cada entidad, con el
    nombre como sale en la lista (22 letras), las que más tienen primero."""
    from collections import Counter

    cuenta = Counter((f.get("eps") or "SIN ENTIDAD")[:22].strip() for f in filas)
    primeras = cuenta.most_common(cuantas)
    partes = [f"{eps} {n}" for eps, n in primeras]
    resto = sum(cuenta.values()) - sum(n for _, n in primeras)
    if resto:
        partes.append(f"otras {resto}")
    return " · ".join(partes)


def _linea(f: dict) -> str:
    if "bloques" not in f:
        return f"  GL-{f['glosa_id']}  {f['factura']:<16} {f['que']}"
    cortes = (
        ("cortado" if f["antes_cortado"] else "entero")
        + " → "
        + ("SIGUE CORTADO" if f["despues_cortado"] else "entero")
    )
    return (
        f"  GL-{f['glosa_id']}  {f['factura']:<16} {f['eps'][:22]:<22} "
        f"{f['conceptos']} conceptos en {f['bloques']} bloques · "
        f"{f['antes']:,} → {f['despues']:,} letras · {cortes} · {f['que']}".replace(",", ".")
    )


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="Rehace el texto de las glosas importadas con los conceptos repetidos juntos."
    )
    p.add_argument("--glosa", type=int, action="append", help="Una glosa (se puede repetir).")
    p.add_argument("--todas", action="store_true", help="Cortadas o no.")
    p.add_argument("--aplicar", action="store_true", help="Guarda el texto nuevo.")
    args = p.parse_args(argv)

    import logging

    import app.core.logging_utils  # noqa: F401 — arma el registro del motor antes de bajarlo

    logging.getLogger().setLevel(logging.WARNING)

    from app.database import SessionLocal

    db = SessionLocal()
    try:
        print("=" * ANCHO)
        print("  El texto de las glosas importadas, con los conceptos repetidos juntos")
        print("=" * ANCHO, flush=True)
        glosas = candidatas(db, ids=args.glosa, todas=args.todas)
        if not glosas:
            print("  No hay glosas con el texto cortado. No hay nada que hacer.")
            return 0
        filas = [como_quedaria(db, g) for g in glosas]
        cambian = [f for f in filas if f["que"] == "SE REHACE"]
        for f in filas:
            print(_linea(f), flush=True)
        # 03-12-2026: se cuentan todas las que quedan cortadas, también las que ya estaban
        # iguales. Antes se contaban solo las que se rehacían, y después de un --aplicar la
        # lectura decía «Siguen cortadas después: 0» con cientos todavía cortadas (P-307).
        siguen = [f for f in filas if f.get("despues_cortado")]
        print(
            f"  Se rehacen {len(cambian)} de {len(filas)}. Siguen cortadas después: {len(siguen)}."
        )
        if siguen:
            print(f"  Las que siguen cortadas, por entidad: {por_entidad(siguen)}.")
        if not args.aplicar:
            print("  Solo se leyó; no se cambió nada. Para guardarlo: --aplicar.")
            return 0
        from app.models.db import GlosaRecord

        for f in cambian:
            g = db.get(GlosaRecord, f["glosa_id"])
            g.texto_glosa_original = f["nuevo"]
            db.commit()
        print(
            f"  Listo: {len(cambian)} glosa(s) con el texto nuevo. El escrito no cambió: "
            "vuelva a analizarlas para que lo use."
        )
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
