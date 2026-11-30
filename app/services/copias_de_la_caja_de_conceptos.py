"""Cuántas copias viejas de la caja de conceptos siguen contándose aparte (28-11-2026).

SOLO LEE. En este archivo no hay ningún `commit`, ni un `add`, ni un `delete`.

POR QUÉ EXISTE. Bitácora del 23-11-2026 (16:30), PN-82. Antes del 23-11, «Analizar» con
un concepto escogido en la caja «Conceptos vinculados a esta factura» creaba una glosa
nueva cada vez, y esa glosa se contaba aparte de la glosa del libro. Desde ese día, la
copia se oculta cuando se vuelve a analizar su concepto
(`respuesta_del_concepto.las_que_ya_lo_contestaban`). La herramienta de PN-62 arregló
las que traían en el texto el número del concepto del DGH (2.260, el 23-11). Las de la
caja no lo traen, y esa herramienta no las ve. Quedó pendiente: «Contar, solo leyendo,
cuántas glosas creadas desde la caja de conceptos siguen aparte».

QUÉ ES UNA COPIA. Una glosa que cumple todo esto:
  - está en juego, a la vista y sin enlace a un concepto (`responde_concepto_id`);
  - no tiene conceptos propios: no es una glosa del libro;
  - su texto no trae el número de un concepto del DGH (esas son de PN-62);
  - su factura tiene glosa del libro en el motor.

QUÉ LE PASARÍA, con las reglas de hoy (las de `las_que_ya_lo_contestaban`, sin
cambiarlas). Se toma la vuelta de su glosa del libro (primera respuesta o ratificación),
que es la que normalmente trae «Analizar» cuando se vuelve a analizar ese concepto:
  - SE_OCULTA: un concepto de su libro tiene su código, su vuelta y su valor, y ningún
    otro de ese libro lo comparte. La próxima vez que se analice ese concepto, se oculta.
  - GEMELA: los conceptos con su código y su valor son varios (como las dos VDRL de la
    HUS0000574652). Se oculta cuando todos tengan su respuesta; dice cuántos faltan.
  - SOLO_CON_EL_MISMO_TEXTO: hay conceptos de su código y su vuelta, pero ninguno con su
    valor. Solo se ocultaría si el nuevo análisis trae exactamente el mismo texto.
  - OTRA_VUELTA: los conceptos de su código son de la otra vuelta.
  - SIN_CONCEPTO_DE_SU_CODIGO: su glosa del libro no tiene ningún concepto de su código.
  - LIBRO_CERRADO: tiene su concepto, pero la glosa del libro ya no está en juego (nadie
    la va a volver a analizar).

Lo corre `tools/copias_de_la_caja_de_conceptos.py` en el PC del motor.

P-267 (Yesid, 30-11-2026: «Ocultar las 168 (Recomendado)»). Las que dicen SE_OCULTA se
ocultan sin volver a analizar con `app/services/ocultar_copias_de_la_caja.py`. Este
archivo sigue solo leyendo: dice, de cada una, el concepto que contesta (`concepto`).
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict, dataclass, field
from typing import Any, Optional

from app.models.db import ConceptoGlosaRecord, GlosaRecord
from app.repositories.glosa_repository import _NO_OCULTA_POR_DUPLICADA
from app.services import factura_del_concepto_dgh as _pn61
from app.services import fecha_de_recepcion_del_libro as _fechas
from app.services.concepto_en_su_glosa_del_libro import _sigue_en_juego
from app.services.respuesta_del_concepto import OCULTA, _de_ratificacion

SE_OCULTA = "SE_OCULTA"
GEMELA = "GEMELA"
SOLO_CON_EL_MISMO_TEXTO = "SOLO_CON_EL_MISMO_TEXTO"
OTRA_VUELTA = "OTRA_VUELTA"
SIN_CONCEPTO_DE_SU_CODIGO = "SIN_CONCEPTO_DE_SU_CODIGO"
LIBRO_CERRADO = "LIBRO_CERRADO"

#: Lo que se le dice al auditor de cada clase, en el orden en que se muestran.
QUE_PASA = {
    SE_OCULTA: "Se oculta la próxima vez que se analice su concepto.",
    GEMELA: "Gemela: se oculta cuando todos los conceptos iguales tengan su respuesta.",
    SOLO_CON_EL_MISMO_TEXTO: "Ningún concepto tiene su valor: solo se ocultaría con el mismo texto.",
    OTRA_VUELTA: "Sus conceptos son de la otra vuelta (primera respuesta o ratificación).",
    SIN_CONCEPTO_DE_SU_CODIGO: "Su glosa del libro no tiene ningún concepto de su código.",
    LIBRO_CERRADO: "Su glosa del libro ya no está en juego: nadie la va a volver a analizar.",
}

_BLOQUE = 500


@dataclass
class Copia:
    glosa_id: int
    eps: str
    factura: str
    codigo: str
    valor_objetado: float
    etapa: str
    estado: str
    creada: str
    clase: str
    que_pasa: str
    libros: list[int] = field(default_factory=list)
    conceptos: list[int] = field(default_factory=list)
    #: En las gemelas: cuántos de los conceptos iguales todavía no tienen su respuesta.
    faltan: int = 0
    #: En las que se ocultan (P-267): el concepto que contestan, solo si es el único de
    #: la factura con su código, su vuelta y su valor. None si hay más de uno (de dos
    #: glosas del libro de la misma factura): no se adivina.
    concepto: Optional[int] = None


def _valor(v: Any) -> int:
    try:
        return round(float(v or 0))
    except (TypeError, ValueError):
        return 0


def _en_bloques(valores, consulta) -> list:
    lista = sorted(valores)
    filas: list = []
    for i in range(0, len(lista), _BLOQUE):
        filas.extend(consulta(lista[i : i + _BLOQUE]))
    return filas


def _candidatas(db: Any) -> list:
    """Las glosas en juego, a la vista y sin enlace. Una consulta."""
    from app.services import bandeja_glosas

    G = GlosaRecord
    return (
        db.query(
            G.id,
            G.eps,
            G.factura,
            G.codigo_glosa,
            G.valor_objetado,
            G.etapa,
            G.estado,
            G.workflow_state,
            G.texto_glosa_original,
            G.creado_en,
        )
        .filter(_NO_OCULTA_POR_DUPLICADA)
        .filter(bandeja_glosas.en_juego())
        .filter(G.responde_concepto_id.is_(None))
        .all()
    )


def _libros_por_factura(db: Any) -> tuple[dict[str, list], dict[int, list]]:
    """Las glosas del libro (las que tienen conceptos), por factura canónica, y sus
    conceptos por glosa. Las ocultas no cuentan."""
    C, G = ConceptoGlosaRecord, GlosaRecord
    conceptos = db.query(C.id, C.glosa_id, C.factura, C.codigo_glosa, C.valor_objetado).all()
    por_glosa: dict[int, list] = defaultdict(list)
    for c in conceptos:
        if c.glosa_id is not None:
            por_glosa[c.glosa_id].append(c)
    libros = _en_bloques(
        por_glosa,
        lambda ids: (
            db.query(G.id, G.factura, G.etapa, G.estado, G.workflow_state)
            .filter(G.id.in_(ids))
            .all()
        ),
    )
    por_factura: dict[str, list] = defaultdict(list)
    for libro in libros:
        if (libro.estado or "").strip().upper() == OCULTA:
            continue
        if _fechas._tiene_factura(libro.factura):
            por_factura[_fechas._canonica(libro.factura)].append(libro)
    return por_factura, por_glosa


def _contestados(db: Any, ids: set[int]) -> set[int]:
    """Los conceptos que ya tienen una glosa que los contesta (PN-82)."""
    G = GlosaRecord
    return {
        r[0]
        for r in _en_bloques(
            ids,
            lambda bloque: (
                db.query(G.responde_concepto_id)
                .filter(G.responde_concepto_id.in_(bloque))
                .distinct()
                .all()
            ),
        )
    }


def _clase(
    g: Any, libros: list, por_glosa: dict[int, list], contestados: set[int]
) -> tuple[str, list[int], list[int], int, Optional[int]]:
    """(clase, libros, conceptos, faltan, concepto) de una copia, con las reglas de
    `las_que_ya_lo_contestaban`. `concepto`, solo en las que se ocultan y solo si en la
    factura hay un solo concepto con su código, su vuelta y su valor (P-267)."""
    codigo = _fechas._codigo(g.codigo_glosa)
    del_codigo = [
        (libro, c)
        for libro in libros
        for c in por_glosa.get(libro.id, [])
        if _fechas._codigo(c.codigo_glosa) == codigo
    ]
    if not codigo or not del_codigo:
        return SIN_CONCEPTO_DE_SU_CODIGO, [lb.id for lb in libros], [], 0, None
    vuelta = _de_ratificacion(g.etapa, g.estado)
    de_su_vuelta = [(lb, c) for lb, c in del_codigo if _de_ratificacion(lb.etapa) == vuelta]
    if not de_su_vuelta:
        return OTRA_VUELTA, sorted({lb.id for lb, _ in del_codigo}), [], 0, None
    valor = _valor(g.valor_objetado)
    suyos = [(lb, c) for lb, c in de_su_vuelta if _valor(c.valor_objetado) == valor]
    ids_libros = sorted({lb.id for lb, _ in (suyos or de_su_vuelta)})
    if not suyos:
        return SOLO_CON_EL_MISMO_TEXTO, ids_libros, [], 0, None
    ids_conceptos = sorted(c.id for _, c in suyos)
    if not any(_sigue_en_juego(lb) for lb, _ in suyos):
        return LIBRO_CERRADO, ids_libros, ids_conceptos, 0, None
    # P-267: de cuál concepto es, solo si es el único así en toda la factura (su glosa
    # del libro está en juego: lo dice la regla de arriba).
    concepto = suyos[0][1].id if len(suyos) == 1 else None
    faltan_por_concepto = []
    for lb, c in suyos:
        iguales = [
            x
            for x in por_glosa.get(lb.id, [])
            if _fechas._codigo(x.codigo_glosa) == codigo and _valor(x.valor_objetado) == valor
        ]
        if len(iguales) == 1:
            return SE_OCULTA, ids_libros, ids_conceptos, 0, concepto
        faltan_por_concepto.append(sum(1 for x in iguales if x.id not in contestados))
    return GEMELA, ids_libros, ids_conceptos, min(faltan_por_concepto), None


def diagnostico(db: Any) -> dict:
    """Las copias de la caja de conceptos que siguen aparte, y qué les pasaría. Solo lee."""
    candidatas = _candidatas(db)
    por_factura, por_glosa = _libros_por_factura(db)
    con_numero = 0
    copias_crudas = []
    for g in candidatas:
        if g.id in por_glosa:  # tiene conceptos propios: es una glosa del libro
            continue
        if not _fechas._tiene_factura(g.factura):
            continue
        libros = [lb for lb in por_factura.get(_fechas._canonica(g.factura), []) if lb.id != g.id]
        if not libros:
            continue
        if _pn61.numero_del_concepto(g.texto_glosa_original):
            con_numero += 1  # esas las ve la herramienta de PN-62
            continue
        copias_crudas.append((g, libros))
    ids_conceptos = {c.id for _, libros in copias_crudas for lb in libros for c in por_glosa[lb.id]}
    contestados = _contestados(db, ids_conceptos) if ids_conceptos else set()

    copias: list[Copia] = []
    for g, libros in copias_crudas:
        clase, ids_libros, ids_c, faltan, concepto = _clase(g, libros, por_glosa, contestados)
        copias.append(
            Copia(
                glosa_id=g.id,
                eps=g.eps or "",
                factura=g.factura or "",
                codigo=g.codigo_glosa or "",
                valor_objetado=float(g.valor_objetado or 0),
                etapa=g.etapa or "",
                estado=g.estado or "",
                creada=g.creado_en.strftime("%d/%m/%Y %H:%M") if g.creado_en else "",
                clase=clase,
                que_pasa=QUE_PASA[clase],
                libros=ids_libros,
                conceptos=ids_c,
                faltan=faltan,
                concepto=concepto,
            )
        )
    copias.sort(key=lambda c: (list(QUE_PASA).index(c.clase), c.factura, c.glosa_id))
    por_clase: dict[str, dict[str, float]] = {k: {"copias": 0, "valor": 0.0} for k in QUE_PASA}
    for c in copias:
        por_clase[c.clase]["copias"] += 1
        por_clase[c.clase]["valor"] += c.valor_objetado
    return {
        "copias": len(copias),
        "valor": sum(c.valor_objetado for c in copias),
        "facturas": len({_fechas._canonica(c.factura) for c in copias}),
        "por_clase": por_clase,
        "con_numero_de_pn62": con_numero,
        "lista": [asdict(c) for c in copias],
    }


def ejemplo(diag: dict, clase: str) -> Optional[dict]:
    """La primera copia de una clase, para mirarla en la pantalla."""
    return next((c for c in diag["lista"] if c["clase"] == clase), None)
