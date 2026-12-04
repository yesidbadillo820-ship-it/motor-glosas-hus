"""Las copias viejas de la caja de conceptos se ocultan sin volver a analizar (30-11-2026, P-267).

POR QUÉ EXISTE. El 30-11-2026 se corrió en el PC el contador de copias
(`copias_de_la_caja_de_conceptos.py`, del 28-11). Encontró 224 glosas que había creado
«Analizar» antes del 23-11, con un concepto escogido en la caja «Conceptos vinculados a
esta factura», y que seguían contándose aparte de su glosa del libro ($ 266.408.751, en
29 facturas). De esas, 168 ($ 158.955.515) el motor las ocultaría solo cuando alguien
volviera a analizar su concepto. A «¿Qué hago con ellas?», Yesid escogió «Ocultar las
168 (Recomendado)»: «el motor ya las ocultaría solo al volver a analizar su concepto,
con las mismas reglas de PN-82. Queda una nota en Auditoría y se puede deshacer. Las
otras 56 se quedan a la vista».

CUÁLES. Las que el contador marca SE_OCULTA y de las que sabe el concepto (`concepto`):
en su factura hay un solo concepto con su código, su vuelta (primera respuesta o
ratificación) y su valor, y su glosa del libro está en juego. Si hay dos (de dos glosas
del libro de la misma factura), no se adivina: esa copia se queda a la vista. Las
gemelas y las demás tampoco se tocan: se ocultan, como hoy, cuando se analice su
concepto.

QUÉ CAMBIA, como en PN-62 y en PN-82:
  - la copia queda enlazada a su concepto (`responde_concepto_id`) y «duplicada
    oculta»: deja de contarse aparte, pero no se borra. Si después se vuelve a
    analizar ese concepto, se reescribe la más nueva de las que lo contestan (PN-82);
  - si el concepto no tiene respuesta, recibe la de la copia más reciente que tenga
    escrito (el escrito, cuándo, quién y la calificación). Si ya la tiene, no se pisa;
  - cada cambio queda en «Auditoría», y `deshacer()` lo devuelve.
  No se toca la glosa del libro, ni la plata, ni la factura, ni las fechas.

Lo corre `tools/copias_de_la_caja_de_conceptos.py` en el PC del motor, con --piloto,
--arreglar o --deshacer. Sin opciones, esa herramienta solo cuenta.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Iterable, Optional

from app.models.db import AuditLogRecord, ConceptoGlosaRecord, GlosaRecord
from app.services import copias_de_la_caja_de_conceptos as _copias

# PN-82: al importarse pone el oyente que guarda la glosa enlazada como oculta (la
# herramienta del PC no carga las rutas del motor).
from app.services import respuesta_del_concepto as _pn82
from app.services.concepto_en_su_glosa_del_libro import _sigue_en_juego

ACCION = "COPIA_DE_LA_CAJA_EN_SU_CONCEPTO"
ACCION_DESHECHA = "COPIA_DE_LA_CAJA_EN_SU_CONCEPTO_DESHECHA"
REGLA = "P-267"
OCULTA = _pn82.OCULTA

# Lo que pasa con la respuesta de cada copia.
PASA_AL_CONCEPTO = "Su respuesta pasó al concepto."
YA_TIENE = "El concepto ya tenía su respuesta: se deja la que tiene."
OTRA_MAS_RECIENTE = "El concepto recibió la respuesta de otra copia, más reciente (GL-{otra})."
SIN_ESCRITO = "No tenía escrito que pasar."

_BLOQUE = 500


@dataclass
class Hecho:
    """Lo que se hizo con las copias de un concepto."""

    concepto_id: int
    codigo: str
    libro_id: int
    factura: str
    copias: list[int] = field(default_factory=list)
    #: La copia cuyo escrito pasó al concepto (None si no pasó ninguno).
    respuesta_de: Optional[int] = None
    #: El concepto queda con su respuesta (✓ en «Analizar glosa»).
    con_respuesta: bool = False


def _grupos(diag: dict) -> dict[int, list[int]]:
    """Las copias que se ocultan, por el concepto que contestan, en el orden de la lista
    del contador (por factura)."""
    grupos: dict[int, list[int]] = {}
    for c in diag["lista"]:
        if c["clase"] == _copias.SE_OCULTA and c["concepto"]:
            grupos.setdefault(c["concepto"], []).append(c["glosa_id"])
    return grupos


def cuentas(diag: dict) -> dict:
    """Lo que haría `ocultar` con la lista del contador. Solo lee."""
    se_oculta = [c for c in diag["lista"] if c["clase"] == _copias.SE_OCULTA]
    con = [c for c in se_oculta if c["concepto"]]
    sin = [c for c in se_oculta if not c["concepto"]]
    return {
        "se_ocultan": len(con),
        "valor": sum(c["valor_objetado"] for c in con),
        "conceptos": len({c["concepto"] for c in con}),
        "sin_concepto": len(sin),
        "valor_sin_concepto": sum(c["valor_objetado"] for c in sin),
    }


def _por_id(db: Any, modelo: Any, ids: Iterable[int]) -> dict[int, Any]:
    lista = sorted({i for i in ids if i is not None})
    filas: dict[int, Any] = {}
    for i in range(0, len(lista), _BLOQUE):
        for f in db.query(modelo).filter(modelo.id.in_(lista[i : i + _BLOQUE])).all():
            filas[f.id] = f
    return filas


def _la_mas_reciente_con_escrito(copias: list) -> Optional[Any]:
    con_escrito = [g for g in copias if _pn82._es_escrito(g.dictamen)]
    if not con_escrito:
        return None
    return max(
        con_escrito, key=lambda g: (_pn82._instante(g.dictamen_generado_en or g.creado_en), g.id)
    )


def _nota(
    *, tabla: str, registro_id: int, campo: str, antes: str, ahora: str, detalle: str, quien: str
) -> AuditLogRecord:
    return AuditLogRecord(
        usuario_email=(quien or "")[:200] or None,
        accion=ACCION,
        tabla=tabla,
        registro_id=registro_id,
        campo=campo,
        valor_anterior=antes,
        valor_nuevo=ahora,
        detalle=detalle,
    )


def _que_paso(g: Any, ya_tenia: bool, respuesta_de: Optional[int]) -> str:
    if not _pn82._es_escrito(g.dictamen):
        return SIN_ESCRITO
    if ya_tenia:
        return YA_TIENE
    if g.id == respuesta_de:
        return PASA_AL_CONCEPTO
    return OTRA_MAS_RECIENTE.format(otra=respuesta_de)


def _ocultar_las_de(db: Any, concepto: Any, libro: Any, suyas: list, *, quien: str) -> Hecho:
    """Las copias de un concepto: enlazadas, ocultas y con su nota. El concepto sin
    respuesta recibe la de la copia más reciente con escrito."""
    hecho = Hecho(
        concepto_id=concepto.id,
        codigo=concepto.codigo_glosa or "",
        libro_id=libro.id,
        factura=concepto.factura or libro.factura or "",
    )
    ya_tenia = _pn82._es_escrito(concepto.dictamen_html)
    fuente = None if ya_tenia else _la_mas_reciente_con_escrito(suyas)
    if fuente is not None:
        concepto.dictamen_html = fuente.dictamen
        concepto.score = fuente.score
        concepto.respondido_en = fuente.dictamen_generado_en or fuente.creado_en
        concepto.respondido_por = (fuente.auditor_email or fuente.responsable or quien or "")[
            :200
        ] or None
        db.add(
            _nota(
                tabla="conceptos_glosa",
                registro_id=concepto.id,
                campo="dictamen_html",
                antes="",
                ahora=f"GL-{fuente.id}",
                detalle=(
                    f"Recibió la respuesta de la glosa GL-{fuente.id}, una copia de la caja de "
                    f"conceptos que lo contestaba aparte ({REGLA})."
                ),
                quien=quien,
            )
        )
        hecho.respuesta_de = fuente.id
    cual = (
        f"el concepto {concepto.id} ({concepto.codigo_glosa or 'sin código'}) de la glosa "
        f"GL-{libro.id} del libro"
    )
    for g in sorted(suyas, key=lambda x: x.id):
        paso = _que_paso(g, ya_tenia, hecho.respuesta_de)
        antes = g.estado or ""
        g.responde_concepto_id = concepto.id
        g.estado = OCULTA
        db.add(
            _nota(
                tabla="glosas",
                registro_id=g.id,
                campo="estado",
                antes=antes,
                ahora=OCULTA,
                detalle=(
                    f"Copia de la caja de conceptos: contesta {cual}. Cuenta la glosa del "
                    f"libro y esta deja de contarse aparte, sin volver a analizar. {paso} "
                    f"({REGLA})"
                ),
                quien=quien,
            )
        )
        hecho.copias.append(g.id)
    hecho.con_respuesta = _pn82._es_escrito(concepto.dictamen_html)
    return hecho


def ocultar(db: Any, *, quien: str, solo_uno: bool = False) -> dict:
    """Oculta las copias que el contador marca SE_OCULTA y de las que sabe el concepto.
    Con `solo_uno`, las de un solo concepto: el primero que recibe una respuesta, o el
    primero de la lista. Anota cada cambio y hace commit.

    Todo se vuelve a leer justo antes de escribir: la copia que ya no está en juego o ya
    tiene enlace no se toca; si la glosa del libro ya no está en juego, ese concepto no
    se toca; el concepto que ya tiene respuesta no se pisa."""
    grupos = _grupos(_copias.diagnostico(db))
    conceptos = _por_id(db, ConceptoGlosaRecord, grupos)
    copias = _por_id(db, GlosaRecord, (i for ids in grupos.values() for i in ids))
    libros = _por_id(db, GlosaRecord, (c.glosa_id for c in conceptos.values()))
    planes = []
    for cid, ids in grupos.items():
        concepto = conceptos.get(cid)
        libro = libros.get(concepto.glosa_id) if concepto is not None else None
        if libro is None or not _sigue_en_juego(libro):
            continue
        suyas = [
            copias[i]
            for i in ids
            if i in copias and copias[i].responde_concepto_id is None and _sigue_en_juego(copias[i])
        ]
        if suyas:
            planes.append((concepto, libro, suyas))
    if solo_uno:
        primero = next(
            (
                p
                for p in planes
                if not _pn82._es_escrito(p[0].dictamen_html)
                and _la_mas_reciente_con_escrito(p[2]) is not None
            ),
            None,
        ) or next(iter(planes), None)
        planes = [primero] if primero else []
    hechos = [_ocultar_las_de(db, c, lb, s, quien=quien) for c, lb, s in planes]
    db.commit()
    ocultas = sorted(i for h in hechos for i in h.copias)
    return {
        "ocultas": len(ocultas),
        "glosas": ocultas,
        "conceptos": len(hechos),
        "respuestas": sum(1 for h in hechos if h.respuesta_de is not None),
        "quedan": sum(len(ids) for ids in grupos.values()) - len(ocultas),
        "hechos": [asdict(h) for h in hechos],
    }


# ── Deshacer ─────────────────────────────────────────────────────────────────


def _ultimas_notas(db: Any, campo: str) -> dict[int, Any]:
    """La última nota de P-267 de cada glosa (o de cada concepto) en ese campo."""
    A = AuditLogRecord
    notas = db.query(A).filter(A.accion == ACCION, A.campo == campo).order_by(A.id.asc()).all()
    ultimas: dict[int, Any] = {}
    for n in notas:
        if n.registro_id is not None:
            ultimas[n.registro_id] = n
    return ultimas


#: Las notas de «Auditoría» sobre una glosa llevan una de estas dos tablas: «glosas»
#: (PN-62, PN-82) o «historial», el nombre de su tabla en la base («Marcar radicada»,
#: el envío del correo, la carpeta del GI…).
_TABLAS_DE_LA_GLOSA = ("glosas", "historial")


def _trabajadas_despues(db: Any, notas: dict[int, Any]) -> set[int]:
    """Las glosas con una nota de otra acción en «Auditoría», más nueva que la de P-267:
    alguien las trabajó después (por ejemplo, se volvió a analizar el concepto y se
    reescribió esa glosa). Esas no se devuelven."""
    A = AuditLogRecord
    ids = sorted(notas)
    trabajadas: set[int] = set()
    for i in range(0, len(ids), _BLOQUE):
        filas = (
            db.query(A.registro_id, A.id)
            .filter(A.tabla.in_(_TABLAS_DE_LA_GLOSA))
            .filter(A.registro_id.in_(ids[i : i + _BLOQUE]))
            .filter(A.accion.notin_((ACCION, ACCION_DESHECHA)))
            .all()
        )
        trabajadas |= {rid for rid, nid in filas if nid > notas[rid].id}
    return trabajadas


def deshacer(db: Any, *, quien: str) -> dict:
    """Devuelve lo que hizo `ocultar`: la copia vuelve a su estado y sin enlace, y el
    concepto suelta la respuesta que recibió de ella. No se devuelve lo que alguien
    trabajó después (otra nota en «Auditoría», o el escrito del concepto cambió).
    Anota cada cambio y hace commit."""
    notas_glosas = _ultimas_notas(db, "estado")
    notas_conceptos = _ultimas_notas(db, "dictamen_html")
    trabajadas = _trabajadas_despues(db, notas_glosas)
    devueltas = 0
    no_se_tocan = 0
    for glosa_id, nota in notas_glosas.items():
        g = db.get(GlosaRecord, glosa_id)
        if g is None or (g.estado or "") != OCULTA or nota.valor_nuevo != OCULTA:
            continue  # ya se devolvió, o ya no está oculta
        if glosa_id in trabajadas:
            no_se_tocan += 1
            continue
        # Sin el enlace de PN-82: si no, el oyente la volvería a ocultar.
        g.responde_concepto_id = None
        g.estado = nota.valor_anterior or None
        db.add(
            AuditLogRecord(
                usuario_email=(quien or "")[:200] or None,
                accion=ACCION_DESHECHA,
                tabla="glosas",
                registro_id=g.id,
                campo="estado",
                valor_anterior=OCULTA,
                valor_nuevo=nota.valor_anterior or "",
                detalle=f"Vuelve a contarse aparte: se deshizo {REGLA}.",
            )
        )
        devueltas += 1
    soltadas = 0
    for concepto_id, nota in notas_conceptos.items():
        concepto = db.get(ConceptoGlosaRecord, concepto_id)
        de_la_glosa = str(nota.valor_nuevo or "").removeprefix("GL-")
        g = db.get(GlosaRecord, int(de_la_glosa)) if de_la_glosa.isdigit() else None
        if concepto is None or g is None or g.id in trabajadas:
            continue
        if not concepto.dictamen_html or concepto.dictamen_html != g.dictamen:
            continue  # ya la soltó, o alguien la cambió después: no se toca
        concepto.dictamen_html = None
        concepto.score = None
        concepto.respondido_en = None
        concepto.respondido_por = None
        db.add(
            AuditLogRecord(
                usuario_email=(quien or "")[:200] or None,
                accion=ACCION_DESHECHA,
                tabla="conceptos_glosa",
                registro_id=concepto.id,
                campo="dictamen_html",
                valor_anterior=f"GL-{g.id}",
                valor_nuevo="",
                detalle=f"Soltó la respuesta de la glosa GL-{g.id}: se deshizo {REGLA}.",
            )
        )
        soltadas += 1
    db.commit()
    return {"devueltas": devueltas, "respuestas_soltadas": soltadas, "no_se_tocan": no_se_tocan}
