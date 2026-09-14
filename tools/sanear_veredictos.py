"""sanear_veredictos.py — Los veredictos que quedaron a medias, y las EPS con dos nombres.

14-09-2026. El diagnóstico del motor mostró 62 glosas con veredicto de la EPS
(32 levantadas, 30 ratificadas). Ese es trabajo ganado: son las únicas de las
que el motor puede aprender. Pero se marcaron cuando el motor anotaba el
veredicto en UN solo campo, así que para media plataforma siguen sin decidir:

  · ven `estado`         el precedente interno, el banco de argumentos
                         ganadores, el conciliador;
  · ven `decision_eps`   la plata recuperada, el tablero de gerencia, el
                         ranking de gestores, el modelo que predice
                         ratificaciones, la búsqueda de casos parecidos.

El arreglo del 14-09 vale de ahí en adelante. Esto es para las de antes.

Y de paso mira algo que el diagnóstico dejó ver: la misma entidad escrita de
varias formas ("FAMISANAR" y "FAMISANAR EPS", "ADRES-ACCIDENTES" con guion y
sin guion). Eso no es cosmético: el precedente interno compara el nombre
EXACTO, así que una glosa escrita de una forma no encuentra los casos ganados
escritos de la otra. Los nombres NO se tocan solos: cuál es el bueno lo decide
el área.

Corre en el PC del motor. SOLO LEE, salvo que se le pase --arreglar.

USO
    :: 1) Ver qué hay (no cambia nada)
    venv\\Scripts\\python.exe tools\\sanear_veredictos.py

    :: 2) Completar los veredictos a medias
    venv\\Scripts\\python.exe tools\\sanear_veredictos.py --arreglar

Permisos: sesión normal del auditor.
"""

from __future__ import annotations

import argparse
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _dinero import a_texto  # noqa: E402

ANCHO = 74

# Palabras que sobran al comparar nombres de entidad: son el mismo pagador con
# la razón social más larga o más corta.
# El régimen NO entra en _RUIDO: subsidiado y contributivo son el mismo pagador
# pero con contrato distinto, tarifas que pueden diferir y plata que no se
# mezcla. Se reportan aparte, como información, no como nombres a unificar.
_REGIMENES = ("SUBSIDIADO", "CONTRIBUTIVO")

_RUIDO = {
    "EPS",
    "SAS",
    "SA",
    "SAS.",
    "LTDA",
    "S",
    "A",
    "ESS",
    "IPS",
    "DEL",
    "DE",
    "LA",
    "EL",
    "Y",
}


def _linea(titulo: str = "") -> None:
    print("═" * ANCHO)
    if titulo:
        print(f" {titulo}")
        print("═" * ANCHO)


def _sin_regimen(nombre: str) -> str:
    """El nombre normalizado sin la palabra del régimen, solo para comparar."""
    return " ".join(p for p in normalizar_eps(nombre).split() if p not in _REGIMENES)


def normalizar_eps(nombre: str) -> str:
    """El nombre reducido a lo que de verdad identifica al pagador.

    Quita tildes, signos y las palabras de relleno de la razón social, para
    que «FAMISANAR», «FAMISANAR EPS» y «Famisanar E.P.S.» caigan juntas. No
    inventa parecidos: dos nombres distintos de verdad siguen distintos.
    """
    txt = unicodedata.normalize("NFKD", (nombre or "").upper())
    txt = "".join(c for c in txt if not unicodedata.combining(c))
    txt = "".join(c if c.isalnum() or c.isspace() else " " for c in txt)
    # Las letras sueltas salen de partir «E.P.S.» o «S.A.S.»: ninguna
    # entidad se identifica por una letra sola.
    palabras = [p for p in txt.split() if len(p) > 1 and p not in _RUIDO]
    return " ".join(palabras)


# ─── 1) Veredictos a medias ──────────────────────────────────────────────────


def _a_medias(db):
    """Glosas con veredicto final en `estado` y `decision_eps` en blanco."""
    from app.repositories.glosa_repository import ESTADOS_CON_VEREDICTO_EPS

    from app.models.db import GlosaRecord  # isort: skip

    return (
        db.query(GlosaRecord)
        .filter(GlosaRecord.estado.in_(sorted(ESTADOS_CON_VEREDICTO_EPS)))
        .filter((GlosaRecord.decision_eps.is_(None)) | (GlosaRecord.decision_eps == ""))
        .order_by(GlosaRecord.valor_objetado.desc())
    )


def _fecha_del_registro(db, glosa_id: int, estado: str):
    """Cuándo quedó anotado ese veredicto, según la bitácora de auditoría.

    Es lo más cerca que se puede estar de la fecha real sin inventarla: no es
    cuándo decidió la EPS, es cuándo alguien lo registró. Si no hay rastro, se
    devuelve None y la fecha se deja en blanco — no se rellena con la fecha de
    hoy ni con la de creación de la glosa, que serían dos mentiras distintas.
    """
    from app.models.db import AuditLogRecord

    fila = (
        db.query(AuditLogRecord)
        .filter(AuditLogRecord.tabla == "glosas")
        .filter(AuditLogRecord.registro_id == glosa_id)
        .filter(AuditLogRecord.campo == "estado")
        .filter(AuditLogRecord.valor_nuevo == estado)
        .order_by(AuditLogRecord.timestamp.desc())
        .first()
    )
    return fila.timestamp if fila else None


def informe_veredictos(db) -> list:
    glosas = _a_medias(db).all()
    _linea("1) VEREDICTOS QUE QUEDARON A MEDIAS")
    if not glosas:
        print("Ninguno. Todos los veredictos están anotados en los dos campos.")
        return []

    por_estado: dict[str, list] = {}
    for g in glosas:
        por_estado.setdefault(g.estado, []).append(g)

    print(f"Glosas con veredicto que media plataforma no ve: {len(glosas)}\n")
    print(f"  {'VEREDICTO':<24} {'GLOSAS':>7} {'VALOR OBJETADO':>18}")
    for estado, suyas in sorted(por_estado.items(), key=lambda kv: -len(kv[1])):
        valor = sum(float(g.valor_objetado or 0) for g in suyas)
        print(f"  {estado:<24} {len(suyas):>7} {a_texto(valor):>18}")

    levantadas = por_estado.get("LEVANTADA", [])
    if levantadas:
        sin_plata = [g for g in levantadas if not (g.valor_recuperado or 0)]
        print(
            f"\nDe las {len(levantadas)} levantadas, {len(sin_plata)} no tienen anotada la"
            "\nplata recuperada. Completar el veredicto las hace visibles, pero el"
            "\nvalor sigue faltando: eso no lo puede adivinar ningún programa."
        )
    return glosas


def arreglar_veredictos(db, glosas: list) -> None:
    from app.repositories.glosa_repository import sellar_veredicto_eps

    if not glosas:
        return
    _linea("COMPLETANDO LOS VEREDICTOS")
    con_fecha = sin_fecha = 0
    for g in glosas:
        fecha = _fecha_del_registro(db, g.id, g.estado)
        previa = g.fecha_decision_eps
        # `sellar_veredicto_eps` decide si el estado es un veredicto y pone
        # `decision_eps`. La fecha la manda esta herramienta: el sello pone la
        # de hoy cuando no hay ninguna —que es lo correcto al marcar hoy, pero
        # mentira al completar un veredicto de hace semanas.
        sellar_veredicto_eps(g, g.estado)
        if g.decision_eps:
            g.fecha_decision_eps = fecha if fecha is not None else previa
        if fecha is not None:
            con_fecha += 1
        else:
            sin_fecha += 1
    db.commit()

    print(f"  Completadas ....................... {len(glosas)}")
    print(f"  Con la fecha que dice la bitácora . {con_fecha}")
    print(f"  Sin rastro de la fecha ............ {sin_fecha}")
    if sin_fecha:
        print(
            "\n  Esas quedan sin fecha a propósito. Cuentan para la plata recuperada"
            "\n  y para el precedente, pero no van a salir en los informes que se"
            "\n  arman por fecha. Ponerles la de hoy sería decir que la EPS decidió"
            "\n  hoy, y no es cierto."
        )


# ─── 2) La misma entidad con dos nombres ─────────────────────────────────────


def informe_eps(db, top: int) -> None:
    from sqlalchemy import func

    from app.models.db import GlosaRecord

    filas = (
        db.query(
            GlosaRecord.eps,
            func.count(GlosaRecord.id),
            func.sum(func.coalesce(GlosaRecord.valor_objetado, 0)),
        )
        .group_by(GlosaRecord.eps)
        .all()
    )
    levantadas = dict(
        db.query(GlosaRecord.eps, func.count(GlosaRecord.id))
        .filter(GlosaRecord.estado == "LEVANTADA")
        .group_by(GlosaRecord.eps)
        .all()
    )

    # Se agrupa dos veces porque son dos preguntas distintas:
    #   · por nombre normalizado → el MISMO contrato escrito de dos formas;
    #   · por nombre sin el régimen → el mismo pagador en subsidiado y en
    #     contributivo, que son contratos distintos y NO se unifican.
    por_nombre: dict[str, list] = {}
    por_pagador: dict[str, set] = {}
    for eps, n, valor in filas:
        if not (eps or "").strip():
            continue
        clave = normalizar_eps(eps)
        por_nombre.setdefault(clave, []).append((eps, int(n), float(valor or 0)))
        por_pagador.setdefault(_sin_regimen(eps), set()).add(clave)

    repetidas = {k: v for k, v in por_nombre.items() if len(v) > 1}
    regimenes = {k: v for k, v in por_pagador.items() if len(v) > 1}

    _linea("2) LA MISMA ENTIDAD, ESCRITA DE VARIAS FORMAS")
    if not repetidas:
        print("Ningún nombre está partido en dos por escribirse distinto.")
    else:
        print(
            "El precedente interno compara el nombre EXACTO de la entidad. Cuando\n"
            "la misma EPS está escrita de dos formas, una glosa nueva no encuentra\n"
            "los casos que ya se ganaron con la otra: el motor tiene la respuesta\n"
            "buena guardada y no la ve.\n"
        )
        ordenados = sorted(repetidas.values(), key=lambda v: -sum(x[1] for x in v))
        perdidos_total = 0
        for variantes in ordenados[:top]:
            variantes = sorted(variantes, key=lambda x: -x[1])
            principal = variantes[0][0]
            perdidos_total += sum(levantadas.get(eps, 0) for eps, _, _ in variantes[1:])
            print(f"  ── {principal}")
            for eps, n, valor in variantes:
                marca = "  (la principal)" if eps == principal else ""
                lev = levantadas.get(eps, 0)
                extra = f"  · {lev} ganada{'s' if lev != 1 else ''}" if lev else ""
                plural = "glosas" if n != 1 else "glosa "
                print(f"     {n:>5} {plural}  {a_texto(valor):>16}  «{eps}»{marca}{extra}")
            print()
        print(f"Casos ganados que el nombre principal no alcanza a ver: {perdidos_total}")
        print(
            "\nESTO NO SE ARREGLA SOLO, y es a propósito: cuál de los nombres es el\n"
            "bueno lo decide el área, no un programa. Dígame cuál deja de cada\n"
            "grupo y le preparo el cambio."
        )

    if not regimenes:
        return
    print()
    _linea("3) EL MISMO PAGADOR EN DOS REGÍMENES — esto NO se unifica")
    print(
        "Subsidiado y contributivo son contratos distintos, con tarifas que\n"
        "pueden diferir y plata que no se mezcla. Van separados a propósito; se\n"
        "listan para que se sepa que están ahí y que lo ganado con uno no le\n"
        "sirve al otro como precedente.\n"
    )
    for claves in sorted(
        regimenes.values(), key=lambda cs: -sum(x[1] for c in cs for x in por_nombre[c])
    )[:top]:
        for clave in sorted(claves):
            for eps, n, valor in sorted(por_nombre[clave], key=lambda x: -x[1]):
                plural = "glosas" if n != 1 else "glosa "
                print(f"     {n:>5} {plural}  {a_texto(valor):>16}  «{eps}»")
        print()


# ─── Entrada ─────────────────────────────────────────────────────────────────


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="Revisa los veredictos que quedaron a medias y las EPS con varios nombres."
    )
    p.add_argument(
        "--arreglar",
        action="store_true",
        help="completa los veredictos a medias (los nombres de EPS nunca se tocan)",
    )
    p.add_argument("--top", type=int, default=15, help="cuántos grupos de EPS mostrar (15)")
    args = p.parse_args(argv)

    from app.database import SessionLocal

    db = SessionLocal()
    try:
        glosas = informe_veredictos(db)
        print()
        informe_eps(db, args.top)
        if args.arreglar:
            print()
            arreglar_veredictos(db, glosas)
        elif glosas:
            print()
            _linea()
            print("Para completar los veredictos, vuelva a correrlo con  --arreglar")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
