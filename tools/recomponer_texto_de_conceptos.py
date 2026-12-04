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
    :: Cómo quedarían con otro tope de letras (solo lee; el motor usa 30.000):  --tope 45000

La última línea dice cuántas se rehacen y cuántas siguen cortadas después, con las que ya
estaban iguales, cuántas de esas son de cada entidad y cuántos conceptos no lee la IA en
ellas (03-12 y 04-12-2026: es el dato para decidir si se sube el tope de 30.000 letras,
P-307). Cada renglón cortado dice cuántos conceptos le faltan.

Con --aplicar deja en Documentos la lista de las que cambiaron, sin las de COOSALUD (que se
contestan en VCO), y dice el comando del robot que las vuelve a analizar
(`reanalizar_glosas.py`, con --archivo y --desde): el escrito sigue siendo el de antes
hasta que se vuelvan a analizar.
"""

from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime, timedelta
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
        conceptos_que_no_caben,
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
        faltan=conceptos_que_no_caben(nuevo or actual),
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


def es_de_coosalud(fila: dict) -> bool:
    """Las de COOSALUD se contestan en VCO con la planilla del paquete (P-300): no van a
    la lista para volver a analizar."""
    return "COOSALUD" in (fila.get("eps") or "").upper()


def ruta_de_la_lista(momento: datetime) -> Path:
    """En Documentos de quien lo corre (fuera del repositorio, que el autodespliegue
    limpia), con la hora en el nombre."""
    return Path.home() / "Documents" / f"RECOMPONER_TEXTO_{momento:%d%m%Y_%H%M}.txt"


def hora_desde(momento: datetime) -> str:
    """El --desde del robot: el minuto siguiente al --aplicar, en la hora del PC. Un
    escrito de antes de esa hora se armó con el texto viejo y se vuelve a analizar."""
    if momento.second or momento.microsecond:
        momento = momento.replace(second=0, microsecond=0) + timedelta(minutes=1)
    return f"{momento:%d-%m-%Y %H:%M}"


def _miles(n: int) -> str:
    """Un conteo con el punto de los miles («30.000»), para mostrarlo. No lee pesos."""
    return f"{n:,}".replace(",", ".")


def _linea(f: dict) -> str:
    if "bloques" not in f:
        return f"  GL-{f['glosa_id']}  {f['factura']:<16} {f['que']}"
    cortes = (
        ("cortado" if f["antes_cortado"] else "entero")
        + " → "
        + (f"SIGUE CORTADO (faltan {f['faltan']})" if f["despues_cortado"] else "entero")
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
    p.add_argument(
        "--tope",
        type=int,
        help="Cómo quedarían con otro tope de letras (solo lee; el motor usa 30.000).",
    )
    args = p.parse_args(argv)
    if args.tope is not None and args.aplicar:
        print("  --tope solo lee: con otro tope no se guarda nada. Quite --aplicar.")
        return 2
    if args.tope is not None and not 1_000 <= args.tope <= 200_000:
        print("  --tope va de 1.000 a 200.000 letras.")
        return 2

    import logging

    import app.core.logging_utils  # noqa: F401 — arma el registro del motor antes de bajarlo

    logging.getLogger().setLevel(logging.WARNING)

    from app.database import SessionLocal

    import app.services.recepcion_service as recepcion

    tope_del_motor = recepcion._MAX_TEXTO_CONCEPTOS
    db = SessionLocal()
    try:
        print("=" * ANCHO)
        print("  El texto de las glosas importadas, con los conceptos repetidos juntos")
        print("=" * ANCHO, flush=True)
        if args.tope is not None:
            print(
                f"  Con un tope de {_miles(args.tope)} letras; el motor usa "
                f"{_miles(tope_del_motor)}. Solo se lee."
            )
            if args.tope > 50_000:
                print(
                    "  Ojo: el campo que lee la IA admite hasta 50.000 letras. Con más, "
                    "también habría que subir ese límite."
                )
            recepcion._MAX_TEXTO_CONCEPTOS = args.tope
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
            # 04-12-2026 (P-307): cuántos conceptos no le llegan a la IA en esas.
            sin_leer = sum(f.get("faltan") or 0 for f in siguen)
            print(f"  Conceptos que la IA no lee en ellas: {_miles(sin_leer)}.")
        if not args.aplicar:
            print("  Solo se leyó; no se cambió nada. Para guardarlo: --aplicar.")
            return 0
        from app.models.db import GlosaRecord

        momento = datetime.now()
        for f in cambian:
            g = db.get(GlosaRecord, f["glosa_id"])
            g.texto_glosa_original = f["nuevo"]
            db.commit()
        print(
            f"  Listo: {len(cambian)} glosa(s) con el texto nuevo. El escrito no cambió: "
            "vuelva a analizarlas para que lo use."
        )
        _dejar_la_lista(cambian, momento)
        return 0
    finally:
        db.close()
        recepcion._MAX_TEXTO_CONCEPTOS = tope_del_motor  # --tope vale solo para esta lectura


def _dejar_la_lista(cambian: list[dict], momento: datetime) -> None:
    """La lista de las que cambiaron, sin las de COOSALUD, y el comando del robot."""
    de_coosalud = [f for f in cambian if es_de_coosalud(f)]
    para_el_robot = [f for f in cambian if not es_de_coosalud(f)]
    if not para_el_robot:
        if de_coosalud:
            print(
                f"  Las {len(de_coosalud)} que cambiaron son de COOSALUD: se contestan en "
                "VCO y no se vuelven a analizar."
            )
        return
    ruta = ruta_de_la_lista(momento)
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(
            "\n".join(f"GL-{f['glosa_id']}" for f in para_el_robot) + "\n", encoding="utf-8"
        )
    except OSError as e:
        print(f"  No se pudo dejar la lista en {ruta}: {e}")
        return
    print(
        f"  La lista para volver a analizarlas ({len(para_el_robot)}, sin las "
        f"{len(de_coosalud)} de COOSALUD, que se contestan en VCO): {ruta}"
    )
    print("  Para volver a analizarlas, primero mírelas (no cambia nada) y luego el piloto:")
    print(
        f'    venv\\Scripts\\python.exe tools\\reanalizar_glosas.py --archivo "{ruta}" '
        f'--desde "{hora_desde(momento)}"'
    )


if __name__ == "__main__":
    sys.exit(main())
