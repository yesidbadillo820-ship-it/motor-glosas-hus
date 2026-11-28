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
    """Completa el veredicto y deja la fecha en el estado más honesto posible.

    La fecha tiene tres desenlaces y hay que contarlos aparte, porque no
    significan lo mismo. La primera versión contaba «con rastro en la bitácora»
    y «sin rastro», y al auditor le decía que las segundas «quedan sin fecha» —
    cuando muchas ya la traían puesta por `texto_fijo_detector`, que se la pone
    al clasificar el documento de la EPS. Contar una cosa y reportar otra es
    exactamente lo que ya pasó hoy con la columna de tarifas.
    """
    from app.repositories.glosa_repository import sellar_veredicto_eps

    if not glosas:
        return
    _linea("COMPLETANDO LOS VEREDICTOS")
    de_bitacora = ya_tenian = sin_fecha = 0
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
            de_bitacora += 1
        elif previa is not None:
            ya_tenian += 1
        else:
            sin_fecha += 1
    db.commit()

    print(f"  Completadas ....................... {len(glosas)}")
    print(f"  Con la fecha que dice la bitácora . {de_bitacora}")
    print(f"  Con la fecha que ya traían ........ {ya_tenian}")
    print(f"  Sin fecha de ninguna parte ........ {sin_fecha}")
    if ya_tenian:
        print(
            "\n  Las que «ya traían fecha» no pasaron por la bitácora de auditoría"
            "\n  porque no las marcó una persona: las clasificó el motor al recibir"
            "\n  el documento de la EPS, y ahí mismo les puso la fecha. Es legítimo;"
            "\n  solo que la firma es de la máquina, no de un gestor."
        )
    if sin_fecha:
        print(
            "\n  Las que quedan sin fecha se dejan así a propósito. Cuentan para la"
            "\n  plata recuperada y para el precedente, pero no van a salir en los"
            "\n  informes que se arman por fecha. Ponerles la de hoy sería decir que"
            "\n  la EPS decidió hoy, y no es cierto."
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


# ─── 3) Unificar un nombre de entidad con otro ───────────────────────────────


def nombres_canonicos() -> set[str]:
    """Los nombres de entidad que el propio motor produce y espera.

    Dos fuentes, las dos del código:

      · `recepcion_service._TOKENS_EPS_CANONICA` — la tabla con que el
        importador renombra lo que llega del portal. Ahí está, por ejemplo,
        ("FAMISANAR", "FAMISANAR EPS"): toda glosa que entre nombrando
        FAMISANAR se guarda como «FAMISANAR EPS».
      · `main.CONTRATOS_DEFAULT` — los contratos que el motor siembra en cada
        arranque si no los encuentra. Sus llaves son nombres de entidad.

    POR QUÉ ESTO IMPORTA (lección del 14-09-2026). Se unificó «FAMISANAR EPS»
    hacia «FAMISANAR» sin mirar esto, y las dos fuentes iban a deshacerlo
    solas: el importador habría vuelto a crear glosas «FAMISANAR EPS» con el
    próximo lote, y el sembrador habría creado un contrato «FAMISANAR EPS»
    vacío en el siguiente arranque —que pasa cada cinco minutos—. La división
    no solo volvía: volvía con un contrato de menos.
    """
    nombres: set[str] = set()
    # Si una fuente no se deja leer, la guardia del 14-09 queda sin ella: se dice.
    # Antes se callaba, y sin las dos la guardia no corría (28-11-2026).
    try:
        from app.services.recepcion_service import _TOKENS_EPS_CANONICA

        nombres.update(c.upper() for _, c in _TOKENS_EPS_CANONICA if c)
    except Exception as e:  # noqa: BLE001
        print(f"\n     ⚠️ No pude leer los nombres del importador (recepcion_service): {e}")
    try:
        from app.main import CONTRATOS_DEFAULT

        nombres.update(k.upper() for k in CONTRATOS_DEFAULT if k)
    except Exception as e:  # noqa: BLE001
        print(f"\n     ⚠️ No pude leer los contratos que siembra el motor (main): {e}")
    return nombres


def _es_contrato_recien_sembrado(contrato) -> bool:
    """¿Es el contrato que el motor siembra solo al arrancar, y nada más?

    `_sembrar_contratos_default` (`app/arranque/semillas.py`; antes vivía en
    `main.py`) crea uno con el texto por defecto cada vez que arranca y no
    encuentra ese nombre — y el motor arranca cada cinco minutos. Ese es un
    cascarón: no tiene el PDF del contrato ni los metadatos que carga el
    coordinador. Si al unificar aparece uno así en el destino, no es «los dos
    tienen contrato»: es el sembrador que se adelantó, y el bueno es el otro.
    """
    if contrato is None:
        return False
    if getattr(contrato, "pdf_path", None):
        return False
    try:
        from app.main import CONTRATOS_DEFAULT
    except Exception:
        return False
    porDefecto = {(k or "").upper(): v for k, v in CONTRATOS_DEFAULT.items()}
    return (contrato.detalles or "") == porDefecto.get((contrato.eps or "").upper(), object())


def _tarifas_al_alcance(db, nombre: str) -> int:
    """Cuántas tarifas activas alcanzaría una glosa con ESE nombre de entidad.

    Se usa el mismo criterio que el motor al analizar, que NO es solo el
    `ILIKE '%eps%'`: hay una segunda pasada que compara por palabras
    significativas (`dictamen_stale._matchea_eps`). Contar solo con la primera
    decía «0 tarifas» donde el motor encuentra miles, y esa cifra habría
    llevado a decidir mal.
    """
    from app.models.db import TarifaContratadaRecord

    try:
        from app.services.dictamen_stale import _matchea_eps
    except Exception:
        return 0
    nombres = [
        r[0]
        for r in db.query(TarifaContratadaRecord.eps)
        .filter(TarifaContratadaRecord.activa == 1)
        .distinct()
        .all()
        if r[0]
    ]
    suyos = [n for n in nombres if _matchea_eps(nombre, n)]
    if not suyos:
        return 0
    return (
        db.query(TarifaContratadaRecord)
        .filter(TarifaContratadaRecord.activa == 1)
        .filter(TarifaContratadaRecord.eps.in_(suyos))
        .count()
    )


def _retrato(db, nombre: str) -> dict:
    """Todo lo que cuelga de ESE nombre exacto de entidad."""
    from sqlalchemy import func

    from app.models.db import (
        ClausulaContrato,
        ContratoRecord,
        GlosaRecord,
    )

    arriba = (nombre or "").upper()
    glosas, valor = (
        db.query(
            func.count(GlosaRecord.id),
            func.sum(func.coalesce(GlosaRecord.valor_objetado, 0)),
        )
        .filter(GlosaRecord.eps == nombre)
        .one()
    )
    return {
        "nombre": nombre,
        "glosas": int(glosas or 0),
        "valor": float(valor or 0),
        "contrato": db.query(ContratoRecord).filter(ContratoRecord.eps == arriba).first(),
        "clausulas": db.query(ClausulaContrato).filter(ClausulaContrato.eps == arriba).count(),
        "tarifas": _tarifas_al_alcance(db, nombre),
    }


def unificar(db, pares: list[tuple[str, str]], aplicar: bool) -> int:
    """Pasa las glosas de un nombre de entidad a otro, con su contrato.

    LA TRAMPA QUE ESTO EVITA. El contrato y las cláusulas se buscan por el
    nombre EXACTO de la entidad (`ClausulaContrato.eps == eps.upper()`, ver
    `glosa_service.py:916`). Cambiarle el nombre a 303 glosas sin mover su
    contrato las deja sin la cláusula y sin la tarifa pactada — justo lo que el
    motor necesita para argumentar, y justo lo que ya le venimos reclamando a
    los dictámenes. Por eso acá se mueven las dos cosas o no se mueve ninguna.

    Las tarifas NO se mueven: se buscan por coincidencia parcial
    (`tarifa.eps ILIKE '%<eps>%'`), así que un nombre más corto alcanza más
    tarifas, nunca menos.

    No aplica nada sin `--aplicar`: primero se ve el plan.
    """
    from app.models.db import ClausulaContrato, ContratoRecord, GlosaRecord
    from app.repositories.audit_repository import AuditRepository

    _linea("UNIFICAR NOMBRES DE ENTIDAD" + ("" if aplicar else "  ·  SOLO EL PLAN"))
    audit = AuditRepository(db)
    hechos = 0

    for origen, destino in pares:
        a, b = _retrato(db, origen), _retrato(db, destino)
        print(f"\n  «{origen}»  →  «{destino}»\n")
        print(
            f"     {'':<14} {'GLOSAS':>7} {'VALOR':>16} {'CONTRATO':>9} {'CLÁUSULAS':>10} {'TARIFAS':>8}"
        )
        for r in (a, b):
            print(
                f"     {('origen' if r is a else 'destino'):<14} {r['glosas']:>7} "
                f"{a_texto(r['valor']):>16} {('sí' if r['contrato'] else 'NO'):>9} "
                f"{r['clausulas']:>10} {r['tarifas']:>8}"
            )

        if not a["glosas"]:
            print(f"\n     No hay ninguna glosa con el nombre «{origen}». Nada que mover.")
            continue

        # La guardia que faltó el 14-09: unificar hacia un nombre que el
        # motor NO usa hace que la división vuelva sola.
        canonicos = nombres_canonicos()
        if not canonicos:
            print(
                "\n     ⚠️ La guardia del 14-09 no corrió: no se supo qué nombres usa el"
                " motor. Revise a mano que «" + destino + "» sea el que usa el motor."
            )
        if canonicos and origen.upper() in canonicos and destino.upper() not in canonicos:
            print(
                f"\n     ⛔ NO SE TOCA: «{origen}» es el nombre que el motor usa y"
                f"\n        «{destino}» no."
                "\n        El importador renombra lo que llega del portal a ese nombre, y el"
                "\n        motor siembra su contrato en cada arranque. Unificar al revés se"
                "\n        deshace solo con el próximo lote, y encima deja un contrato vacío."
                f"\n        Si lo que quiere es juntarlas, hágalo al revés:"
                f'\n            --unificar "{destino}=>{origen}"'
            )
            continue
        # Un cascarón sembrado por el arranque no cuenta como contrato de
        # verdad: es el sembrador que se adelantó, y el bueno es el del origen.
        destino_es_cascaron = _es_contrato_recien_sembrado(b["contrato"]) and not b["clausulas"]
        if a["contrato"] and b["contrato"] and not destino_es_cascaron:
            print(
                "\n     ⛔ NO SE TOCA: los dos nombres tienen contrato registrado."
                "\n        Unirlos dejaría uno de los dos contratos sin dueño. Hay que"
                "\n        decidir a mano cuál queda."
            )
            continue
        if a["contrato"] and destino_es_cascaron:
            print(
                f"\n     El contrato de «{destino}» es el cascarón que el motor siembra al"
                "\n     arrancar —sin PDF ni metadatos—. Se reemplaza por el del origen,"
                "\n     que es el de verdad."
            )
        if a["clausulas"] and b["clausulas"]:
            print(
                "\n     ⛔ NO SE TOCA: los dos nombres tienen cláusulas cargadas."
                "\n        Juntarlas mezclaría cláusulas de dos contratos distintos."
            )
            continue

        mueve_contrato = bool(a["contrato"]) and (not b["contrato"] or destino_es_cascaron)
        mueve_clausulas = a["clausulas"] and not b["clausulas"]
        print(
            f"\n     Se moverían {a['glosas']} glosas"
            + (", su contrato" if mueve_contrato else "")
            + (f" y sus {a['clausulas']} cláusulas" if mueve_clausulas else "")
            + "."
        )
        if b["contrato"] and not a["contrato"]:
            print("     El destino ya tiene el contrato: las glosas lo van a encontrar.")
        if not a["contrato"] and not b["contrato"]:
            print(
                "     ⚠ Ninguno de los dos tiene contrato registrado — el cambio no empeora nada."
            )

        if not aplicar:
            continue

        for g in db.query(GlosaRecord).filter(GlosaRecord.eps == origen).all():
            audit.registrar(
                usuario_email="sanear_veredictos",
                usuario_rol="AUDITOR",
                accion="UNIFICAR_EPS",
                tabla="glosas",
                registro_id=g.id,
                campo="eps",
                valor_anterior=origen,
                valor_nuevo=destino,
                detalle=f"Unificación de nombre de entidad: «{origen}» → «{destino}»",
            )
            g.eps = destino
        # El contrato tiene la EPS como LLAVE PRIMARIA y las cláusulas apuntan
        # a ella con una llave foránea que la base SÍ hace cumplir (probado).
        # Renombrarla en sitio deja las cláusulas colgando a mitad de camino y
        # la base lo rechaza. Así que: se crea la fila nueva, se mueven las
        # cláusulas a ella, y recién entonces se borra la vieja.
        if mueve_contrato and destino_es_cascaron:
            db.query(ContratoRecord).filter(ContratoRecord.eps == destino.upper()).delete(
                synchronize_session=False
            )
            db.flush()
        if mueve_contrato:
            viejo_contrato = a["contrato"]
            copia = {
                c.name: getattr(viejo_contrato, c.name)
                for c in ContratoRecord.__table__.columns
                if c.name != "eps"
            }
            db.add(ContratoRecord(eps=destino.upper(), **copia))
            db.flush()
        if mueve_clausulas:
            db.query(ClausulaContrato).filter(ClausulaContrato.eps == origen.upper()).update(
                {"eps": destino.upper()}, synchronize_session=False
            )
            db.flush()
        if mueve_contrato:
            db.query(ContratoRecord).filter(ContratoRecord.eps == origen.upper()).delete(
                synchronize_session=False
            )
        db.commit()
        hechos += a["glosas"]
        print(f"     ✔ Hecho: {a['glosas']} glosas quedaron como «{destino}».")

    if not aplicar and pares:
        print("\n" + "═" * ANCHO)
        print("Esto fue SOLO EL PLAN. Para hacerlo de verdad, agregue  --aplicar")
    elif hechos:
        print(f"\nGlosas renombradas en total: {hechos}")
    return 0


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
    p.add_argument(
        "--unificar",
        action="append",
        metavar="ORIGEN=>DESTINO",
        help='pasar las glosas de un nombre a otro, p. ej. "FAMISANAR EPS=>FAMISANAR". '
        "Se puede repetir. Sin --aplicar solo muestra el plan.",
    )
    p.add_argument(
        "--aplicar", action="store_true", help="hacer de verdad lo que muestra --unificar"
    )
    args = p.parse_args(argv)

    from app.database import SessionLocal

    db = SessionLocal()
    try:
        if args.unificar:
            pares = []
            for texto in args.unificar:
                if "=>" not in texto:
                    p.error(f'--unificar necesita la forma "ORIGEN=>DESTINO"; llegó: {texto!r}')
                origen, destino = (x.strip() for x in texto.split("=>", 1))
                if not origen or not destino:
                    p.error(f"--unificar con un lado vacío: {texto!r}")
                pares.append((origen, destino))
            return unificar(db, pares, args.aplicar)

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
