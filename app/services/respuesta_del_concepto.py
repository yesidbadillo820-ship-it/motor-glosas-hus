"""La respuesta de un concepto queda en su glosa del libro (23-11-2026, PN-82).

POR QUÉ EXISTE. La factura HUS0000574652 (SURA ARL) salía tres veces en la
bandeja: la glosa del libro (#9444, con sus tres conceptos del DGH) y dos glosas
que había creado «Analizar». El análisis del lote creó otras tres. Yesid:
«me sale tres veces en la bandeja deberia ser una sola asi yo la hubiese
reanalizado mil veces asi la hubiera subido por error 10 veces el motor debe
reconocer la factura no duplicarla y siempre dejar el concepto mas reciente».

LO QUE PASABA. Cuando se escoge un concepto en la caja «Conceptos vinculados a
esta factura», la pantalla manda su número (`concepto_id`). Desde el 17-09, con
ese número el motor no reutilizaba ninguna fila, para no juntar dos renglones
iguales (las cuatro bolsas de dextrosa de la HUS0000549506). Pero tampoco
guardaba de qué concepto era la respuesta: cada análisis creaba una glosa nueva,
que se contaba aparte de la del libro, y el concepto se quedaba sin respuesta.
PN-62 (20-11) arregla las que ya estaban, con una herramienta, y dejó dicho que
las nuevas seguían quedando aparte.

CÓMO QUEDA.
  1. La glosa que contesta un concepto lo dice (`historial.responde_concepto_id`).
     Analizar ese concepto otra vez reescribe esa misma glosa. No crea otra.
  2. Su escrito pasa al concepto, dentro de la glosa del libro: siempre el más
     reciente. También cuando después se re-analiza, se edita, se refina o se
     restaura una versión (el oyente de la sesión, abajo).
  3. Esa glosa queda «duplicada oculta», el estado que el motor ya usa para las
     duplicadas (PN-62): no se cuenta aparte ni sale en la bandeja. La que sale
     es la del libro, una sola vez, con todos sus conceptos.
  4. Las que ya contestaban ese mismo concepto aparte, sin decirlo (antes de
     hoy), se enlazan y se ocultan también: de la misma factura, del mismo
     código, de la misma vuelta (primera respuesta o ratificación), y con el
     mismo texto de este análisis o el mismo valor del concepto. Si otros
     conceptos de la factura tienen el mismo código y el mismo valor, no se sabe
     de cuál era cada una: se ocultan solo cuando todos esos conceptos ya tienen
     su propia respuesta (`las_que_ya_lo_contestaban`).
  5. La glosa del libro queda al día: RESPONDIDA cuando todos sus conceptos
     tienen respuesta, y LISTO solo si todos están listos. Si a uno le falta la
     respuesta, queda NO LISTO y dice cuál.
  6. Un renglón del DGH pegado en «Analizar glosa», cuya segunda columna es el
     número de un concepto guardado, cuenta como ese concepto (las reglas de
     PN-61: un solo concepto con ese número y ese código, de una sola factura).

No se toca la plata de la glosa del libro, ni su factura, ni sus fechas.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any, Iterable, NamedTuple, Optional

from sqlalchemy import event, func
from sqlalchemy.orm import Session, attributes

from app.core.tz import ahora_utc
from app.models.db import AuditLogRecord, ConceptoGlosaRecord, GlosaRecord
from app.services import veredicto_guardado

OCULTA = "DUPLICADA_OCULTA"
REGLA = "PN-82"
ACCION = "RESPUESTA_DEL_CONCEPTO"
#: Cómo se calificó la glosa del libro: con lo que dicen sus conceptos.
ORIGEN = "CONCEPTOS"
#: Menos letras que esto no es un escrito (lo mismo que PN-62).
MINIMO_DEL_ESCRITO = 50

#: Los estados de una glosa del libro que todavía no se ha respondido. Cuando
#: todos sus conceptos tienen respuesta, pasa a RESPONDIDA. Los demás estados
#: (la ratificada, la extemporánea, la que ya tiene decisión de la EPS) no se
#: tocan.
_SIN_RESPONDER = frozenset({"", "RADICADA", "PENDIENTE", "EN_REVISION", "BORRADOR", "RESPONDIDA"})

_POR_PONER_AL_DIA = "respuesta_del_concepto_libros"


# ── Cuál concepto es ─────────────────────────────────────────────────────────


def _oculta(g: Any) -> bool:
    return (getattr(g, "estado", None) or "").strip().upper() == OCULTA


def concepto_de_la_glosa_del_libro(db: Session, concepto_id: Any) -> Optional[ConceptoGlosaRecord]:
    """El concepto que nombra el análisis, si es de una glosa del libro que está
    en el motor y no está oculta. None si no: se analiza como siempre."""
    try:
        cid = int(str(concepto_id or "").strip())
    except ValueError:
        return None
    concepto = db.get(ConceptoGlosaRecord, cid)
    if concepto is None or concepto.glosa_id is None:
        return None
    libro = db.get(GlosaRecord, concepto.glosa_id)
    if libro is None or _oculta(libro):
        return None
    return concepto


def concepto_que_nombra_el_texto(
    db: Session, texto: Optional[str], factura: Optional[str]
) -> Optional[ConceptoGlosaRecord]:
    """El concepto del DGH de un renglón pegado: la segunda columna es su número
    (Oid). Con las reglas de PN-61: un concepto guardado con ese número y el
    mismo código de glosa, de una sola factura, que es la del análisis si el
    análisis trae factura. Si no se puede probar, None (no se adivina)."""
    from app.services import factura_del_concepto_dgh as _pn61
    from app.services import fecha_de_recepcion_del_libro as _fechas

    numero = _pn61.numero_del_concepto(texto)
    codigo = _pn61.codigo_de_la_fila(texto) if numero else ""
    if not numero or not codigo:
        return None
    candidatos = [
        c
        for c in db.query(ConceptoGlosaRecord)
        .filter(ConceptoGlosaRecord.oid_dgh.in_(sorted(_pn61._formas(numero))))
        .all()
        if _fechas._tiene_factura(c.factura)
    ]
    if len({_fechas._canonica(c.factura) for c in candidatos}) != 1:
        return None
    del_codigo = [c for c in candidatos if _fechas._codigo(c.codigo_glosa) == codigo]
    if not del_codigo:
        return None
    # El mismo que escoge PN-62 cuando el número sale en dos glosas del libro.
    concepto = min(del_codigo, key=lambda c: (c.glosa_id, c.id))
    if _fechas._tiene_factura(factura) and _fechas._canonica(factura) != _fechas._canonica(
        concepto.factura
    ):
        return None
    return concepto_de_la_glosa_del_libro(db, concepto.id)


def glosa_que_lo_contesta(db: Session, concepto: ConceptoGlosaRecord) -> Optional[GlosaRecord]:
    """La glosa que ya contesta ese concepto (la más nueva), o None."""
    return (
        db.query(GlosaRecord)
        .filter(GlosaRecord.responde_concepto_id == concepto.id)
        .order_by(GlosaRecord.id.desc())
        .first()
    )


def _de_ratificacion(*valores: Any) -> bool:
    return any("RATIF" in str(v or "").upper() for v in valores)


def _llave_del_concepto(c: Any) -> tuple:
    from app.services import fecha_de_recepcion_del_libro as _fechas

    return (_fechas._codigo(c.codigo_glosa), round(float(c.valor_objetado or 0)))


def los_de_la_misma_llave(db: Session, concepto: ConceptoGlosaRecord) -> list[ConceptoGlosaRecord]:
    """Los conceptos de la misma glosa del libro con el mismo código y el mismo
    valor (él incluido). Si son varios, una glosa vieja con ese código y ese
    valor puede ser de cualquiera de ellos."""
    llave = _llave_del_concepto(concepto)
    return [
        c
        for c in db.query(ConceptoGlosaRecord)
        .filter(ConceptoGlosaRecord.glosa_id == concepto.glosa_id)
        .order_by(ConceptoGlosaRecord.id)
        .all()
        if _llave_del_concepto(c) == llave
    ]


def las_que_ya_lo_contestaban(
    db: Session, concepto: ConceptoGlosaRecord, texto: Optional[str], etapa: str = ""
) -> list[GlosaRecord]:
    """Las glosas que ya contestaban este concepto aparte, sin decirlo: las de
    antes del 23-11. La más nueva primero. No se adivina:
      - están a la vista y en juego, sin enlace y sin conceptos propios;
      - son de la misma factura y tienen el mismo código;
      - son de la misma vuelta que este análisis: una respuesta a la
        ratificación no se junta con una primera respuesta;
      - y son de este concepto: tienen el MISMO texto de este análisis o, si
        ningún otro concepto de la glosa del libro tiene el mismo código y el
        mismo valor, el mismo valor.
    Si varios conceptos tienen el mismo código y el mismo valor (las dos VDRL de
    la HUS0000574652), no se sabe de cuál era cada glosa vieja. Entonces se
    juntan solo cuando todos esos conceptos ya tienen su propia respuesta: ahí
    las viejas sobran, sean de cuál sean."""
    from app.repositories.glosa_repository import _NO_OCULTA_POR_DUPLICADA
    from app.services import bandeja_glosas
    from app.services import fecha_de_recepcion_del_libro as _fechas

    codigo, valor = _llave_del_concepto(concepto)
    if not codigo:
        return []
    iguales = los_de_la_misma_llave(db, concepto)
    if any(glosa_que_lo_contesta(db, c) is None for c in iguales if c.id != concepto.id):
        return []
    libro = db.get(GlosaRecord, concepto.glosa_id)
    facturas = {
        str(f).strip().upper()
        for f in (concepto.factura, getattr(libro, "factura", None))
        if str(f or "").strip()
    }
    if not facturas:
        return []
    canonica = _fechas._canonica(concepto.factura or libro.factura)
    filas = (
        db.query(GlosaRecord)
        .filter(_NO_OCULTA_POR_DUPLICADA)
        .filter(bandeja_glosas.en_juego())
        .filter(GlosaRecord.responde_concepto_id.is_(None))
        .filter(func.upper(func.trim(GlosaRecord.factura)).in_(sorted(facturas)))
        .filter(GlosaRecord.id != concepto.glosa_id)
        .order_by(GlosaRecord.id.desc())
        .all()
    )
    ratificacion = _de_ratificacion(etapa)
    texto = (texto or "").strip()
    filas = [
        g
        for g in filas
        if _fechas._canonica(g.factura) == canonica
        and _fechas._codigo(g.codigo_glosa) == codigo
        and _de_ratificacion(g.etapa, g.estado) == ratificacion
        and (
            (texto and (g.texto_glosa_original or "").strip() == texto)
            or round(float(g.valor_objetado or 0)) == valor
        )
    ]
    if not filas:
        return []
    con_conceptos = {
        r[0]
        for r in db.query(ConceptoGlosaRecord.glosa_id)
        .filter(ConceptoGlosaRecord.glosa_id.in_([g.id for g in filas]))
        .distinct()
    }
    return [g for g in filas if g.id not in con_conceptos]


# ── Una vez por glosa igual (MG-24, 24-11-2026) ─────────────────────────────
# Yesid, a «¿Cómo quiere que el motor responda los renglones con la misma
# glosa?»: «Una vez por glosa igual (Recomendado)». La HUS0000574344 tardó 10
# minutos en 3 conceptos; SALUD TOTAL contributivo trae 1.328 renglones con 203
# glosas distintas, y SANITAS 40 con una sola. «Analizar todos» analiza una vez
# cada grupo, con todos sus servicios, y aquí la respuesta pasa a los demás
# renglones del grupo, sin otra llamada a la IA.

ACCION_GRUPO = "RESPUESTA_DEL_GRUPO"

# Lo que es de cada renglón y no se copia: su plata, su servicio, lo que la
# entidad ya decidió de él, su nota crédito y su radicación.
_DE_CADA_RENGLON = frozenset(
    {
        "id",
        "creado_en",
        "responde_concepto_id",
        "valor_objetado",
        "valor_aceptado",
        "cups_servicio",
        "servicio_descripcion",
        "observacion_eps",
        "request_id",
        "decision_eps",
        "fecha_decision_eps",
        "valor_recuperado",
        "radicado_en",
        "radicado_por",
        "radicado_observacion",
        "numero_nota_credito",
        "fecha_nota_credito",
        "valor_nota_credito",
        "nota_credito_observacion",
    }
)


def _observacion_del_renglon(texto: Any) -> str:
    return re.sub(r"\s+", " ", str(texto or "").replace("_x000D_", " ")).strip().upper()


# 24-11-2026, la medición del libro del 17-11: SALUD TOTAL repite la misma
# objeción SO3601 en los 1.140 renglones de la HUS0000566818 y le pega al final el
# valor de cada renglón («…FACTURA TOPE SOAT$47800»). Eran 181 grupos, 181
# análisis, para una sola objeción. Ese valor, cuando es el del mismo renglón, no
# cambia lo que se objeta: el grupo ya suma el valor de cada renglón.
# En 129 de esos 181 grupos la cifra es la suma de varios renglones y no la de
# uno: va PEGADA a la palabra («SOAT$222800»), como una columna de valor que el
# sistema de la entidad le pega al texto. Pegada, se quita siempre; con espacio
# («POR VALOR DE $ 35.009.352»), solo si es el valor del mismo renglón.
# Pegada también tras un punto: el Dispensario escribe «…FACTURA DE COMPRA.$1010725».
_VALOR_AL_FINAL = re.compile(r"\s*\$\s*([\d.,]+)\s*$")
_VALOR_PEGADO_AL_FINAL = re.compile(r"(?<=[^\s\d$])\$[\d.,]+\s*$")


def sin_la_cifra_pegada(observacion: str) -> str:
    """La observación sin la cifra que el sistema de la entidad le pega al final
    («…TOPE SOAT$47800»), con sus mayúsculas y minúsculas. Para el texto del grupo:
    esa cifra es de un renglón, no del grupo."""
    texto = str(observacion or "")
    m = _VALOR_PEGADO_AL_FINAL.search(texto)
    return texto[: m.start()].rstrip() if m else texto


def _sin_el_valor_del_renglon(observacion: str, valor: Any) -> str:
    pegado = _VALOR_PEGADO_AL_FINAL.search(observacion)
    if pegado:
        return observacion[: pegado.start()].rstrip()
    m = _VALOR_AL_FINAL.search(observacion)
    if not m:
        return observacion
    try:
        pesos = round(float(valor or 0))
    except (TypeError, ValueError):
        return observacion
    cifra = re.sub(r"[.,]", "", re.sub(r"[.,]\d{1,2}$", "", m.group(1)))  # sin centavos
    if pesos > 0 and cifra.isdigit() and int(cifra) == pesos:
        return observacion[: m.start()].rstrip()
    return observacion


def observacion_sin_el_valor_del_renglon(observacion: Any, valor: Any) -> str:
    """La observación sin la cifra del propio renglón al final: la que `llave_del_grupo`
    no cuenta como diferencia. Para el texto de un bloque que junta varios renglones
    (`recepcion_service.componer_texto_desde_conceptos`): esa cifra es de uno, no del
    bloque."""
    return _sin_el_valor_del_renglon(str(observacion or "").strip(), valor)


def llave_del_grupo(concepto: Any) -> tuple:
    """Los renglones que se contestan con un solo análisis: la misma glosa del
    libro, el mismo código y la misma observación de la entidad. En las de tarifa
    (TA), además el mismo servicio, porque la tarifa es de cada servicio. Sin
    código o sin observación, el renglón va solo: no se adivina. El valor del
    propio renglón al final de la observación no cuenta como diferencia."""
    codigo = (getattr(concepto, "codigo_glosa", None) or "").strip().upper()
    observacion = _sin_el_valor_del_renglon(
        _observacion_del_renglon(getattr(concepto, "observacion_eps", None)),
        getattr(concepto, "valor_objetado", None),
    )
    if not codigo or not observacion:
        return ("SOLO", getattr(concepto, "id", None))
    servicio = (
        (getattr(concepto, "cups_codigo", None) or "").strip().upper()
        if codigo.startswith("TA")
        else ""
    )
    return (getattr(concepto, "glosa_id", None), codigo, observacion, servicio)


def _lo_cerrado(glosa: Optional[GlosaRecord]) -> str:
    """Por qué no se le cambia la respuesta a la glosa de un renglón (MP-08)."""
    if glosa is None:
        return ""
    if (glosa.decision_eps or "").strip():
        return f"ya tiene la decisión de la entidad ({glosa.decision_eps.strip()})"
    if (glosa.numero_nota_credito or "").strip():
        return f"ya tiene la nota crédito {glosa.numero_nota_credito.strip()}"
    return ""


def _acepta_todo(origen: GlosaRecord) -> Optional[bool]:
    """La regla del análisis del grupo: False si se defendió todo ($0), True si se
    aceptó todo. None con una aceptación parcial, que no se reparte: cada renglón
    se contesta solo."""
    aceptado = float(origen.valor_aceptado or 0)
    objetado = float(origen.valor_objetado or 0)
    if aceptado <= 0.5:
        return False
    if objetado > 0 and aceptado >= objetado - 0.5:
        return True
    return None


def _la_plata_del_renglon(glosa: GlosaRecord, concepto: ConceptoGlosaRecord, acepta: bool) -> None:
    """La glosa queda con la plata de SU renglón: lo objetado del concepto y, si se
    aceptó todo, eso mismo como aceptado."""
    glosa.valor_objetado = float(concepto.valor_objetado or 0)
    glosa.valor_aceptado = glosa.valor_objetado if acepta else 0.0


def copiar_al_grupo(
    db: Session,
    origen: GlosaRecord,
    conceptos_ids: Iterable[Any],
    *,
    quien: str,
) -> dict:
    """La respuesta que `origen` le dio a su concepto pasa a los demás renglones
    del mismo grupo (`llave_del_grupo`). Cada uno queda con su propia glosa
    oculta, con la plata de su renglón, y la glosa del libro queda al día una
    sola vez. Hace commit.

    `origen` se analizó con el texto del grupo, cuyo «Valor objetado» es la suma
    de los renglones: también vuelve a la plata de su renglón. Si no, su hoja del
    PDF diría «objetado $ 100.000, aceptado $ 300.000».

    No se toca el renglón de otro grupo, ni el que ya tiene la decisión de la
    entidad o la nota crédito. Devuelve cuáles se copiaron (el concepto y su
    glosa) y cuáles no, con el motivo."""
    concepto_origen = (
        db.get(ConceptoGlosaRecord, origen.responde_concepto_id)
        if getattr(origen, "responde_concepto_id", None)
        else None
    )
    if concepto_origen is None or not _es_escrito(origen.dictamen):
        raise ValueError("La glosa de origen no contesta un renglón de la factura con un escrito.")
    acepta = _acepta_todo(origen)
    if acepta is None:
        raise ValueError("Una aceptación parcial no se copia: cada renglón se contesta solo.")
    llave = llave_del_grupo(concepto_origen)
    pedidos = [
        cid
        for cid in dict.fromkeys(_a_entero(x) for x in conceptos_ids)
        if cid is not None and cid != concepto_origen.id
    ]
    # Dos consultas para todo el grupo, no dos por renglón (SALUD TOTAL: 1.328).
    por_id = {
        c.id: c
        for c in db.query(ConceptoGlosaRecord).filter(ConceptoGlosaRecord.id.in_(pedidos or [0]))
    }
    copias = copias_de(db, list(por_id.values()))
    hechos: list[tuple[ConceptoGlosaRecord, GlosaRecord, bool]] = []
    saltados: list[dict] = []
    for cid in pedidos:
        concepto = por_id.get(cid)
        if concepto is None:
            saltados.append({"concepto_id": cid, "motivo": "no existe"})
            continue
        if llave_del_grupo(concepto) != llave:
            saltados.append(
                {
                    "concepto_id": cid,
                    "motivo": "no es la misma glosa (otro código, otra observación u otro servicio)",
                }
            )
            continue
        copia = copias.get(cid)
        motivo = _lo_cerrado(copia)
        if motivo:
            saltados.append({"concepto_id": cid, "motivo": motivo})
            continue
        nueva = copia is None
        if nueva:
            copia = GlosaRecord()
            db.add(copia)
        for col in GlosaRecord.__table__.columns:
            if col.key not in _DE_CADA_RENGLON:
                setattr(copia, col.key, getattr(origen, col.key))
        _la_plata_del_renglon(copia, concepto, acepta)
        copia.cups_servicio = concepto.cups_codigo
        copia.servicio_descripcion = concepto.cups_descripcion
        copia.observacion_eps = concepto.observacion_eps
        copia.responde_concepto_id = concepto.id
        copia.estado = OCULTA
        hechos.append((concepto, copia, nueva))
    _la_plata_del_renglon(origen, concepto_origen, acepta)
    # Un solo flush: los oyentes de abajo pasan cada escrito a su concepto y ponen
    # al día la glosa del libro una vez, no una por renglón.
    db.flush()
    for concepto, copia, nueva in hechos:
        pasar_al_concepto(copia, concepto, quien=quien)
        db.add(
            AuditLogRecord(
                usuario_email=(quien or "")[:200] or None,
                accion=ACCION_GRUPO,
                tabla="glosas",
                registro_id=copia.id,
                campo="dictamen",
                valor_anterior="" if nueva else "(la respuesta anterior del renglón)",
                # Exacto: con él el PDF junta el grupo en una hoja (`_origen_de_cada_copia`).
                valor_nuevo=f"GL-{origen.id}",
                detalle=(
                    f"El concepto {concepto.id} ({concepto.codigo_glosa or 'sin código'}) de la "
                    f"glosa GL-{concepto.glosa_id} del libro tiene la misma glosa que el concepto "
                    f"{concepto_origen.id}: se contesta con la misma respuesta, sin otro análisis "
                    "(MG-24)."
                ),
            )
        )
    db.commit()
    libro = db.get(GlosaRecord, concepto_origen.glosa_id)
    if libro is not None and hechos:
        poner_al_dia(db, libro)
        db.commit()
    return {
        "copiados": [{"concepto_id": c.id, "glosa_id": g.id} for c, g, _ in hechos],
        "saltados": saltados,
    }


_RE_ORIGEN = re.compile(r"GL-(\d+)")


def _origen_de_cada_copia(db: Session, copias_ids: Iterable[Any]) -> dict[int, int]:
    """La glosa de origen de cada copia que hizo `copiar_al_grupo` (la última vez
    que la copió), por el registro de actividad. Las que no son copia no salen."""
    ids = sorted({i for i in (_a_entero(x) for x in copias_ids) if i})
    if not ids:
        return {}
    origen: dict[int, int] = {}
    for registro_id, valor in (
        db.query(AuditLogRecord.registro_id, AuditLogRecord.valor_nuevo)
        .filter(AuditLogRecord.accion == ACCION_GRUPO, AuditLogRecord.registro_id.in_(ids))
        .order_by(AuditLogRecord.id.asc())
    ):
        m = _RE_ORIGEN.fullmatch(str(valor or ""))
        if m:
            origen[registro_id] = int(m.group(1))
    return origen


def copias_de_un_origen(db: Session, origenes_ids: Iterable[Any]) -> dict[int, list[GlosaRecord]]:
    """Las copias que tiene hoy cada glosa de origen: las que `copiar_al_grupo`
    copió de ella y que después no se copiaron de otra."""
    origenes = sorted({i for i in (_a_entero(x) for x in origenes_ids) if i})
    if not origenes:
        return {}
    candidatas = {
        r[0]
        for r in db.query(AuditLogRecord.registro_id).filter(
            AuditLogRecord.accion == ACCION_GRUPO,
            AuditLogRecord.valor_nuevo.in_([f"GL-{i}" for i in origenes]),
        )
    }
    ultimo = _origen_de_cada_copia(db, candidatas)
    vigentes = [c for c, o in ultimo.items() if o in origenes]
    salida: dict[int, list[GlosaRecord]] = {}
    if vigentes:
        for g in (
            db.query(GlosaRecord).filter(GlosaRecord.id.in_(vigentes)).order_by(GlosaRecord.id)
        ):
            salida.setdefault(ultimo[g.id], []).append(g)
    return salida


def pasar_el_cambio_a_los_gemelos(
    db: Session, origen: GlosaRecord, *, antes: Optional[str], quien: str
) -> int:
    """Después de «Refinar» la glosa que se analizó por todo el grupo, sus copias
    que todavía tenían el escrito de antes reciben el nuevo. Devuelve cuántas."""
    if not antes:
        return 0
    iguales = [
        g.responde_concepto_id
        for g in copias_de_un_origen(db, [origen.id]).get(origen.id, [])
        if g.dictamen == antes and g.responde_concepto_id
    ]
    if not iguales:
        return 0
    try:
        return len(copiar_al_grupo(db, origen, iguales, quien=quien)["copiados"])
    except ValueError:
        return 0


def _a_entero(valor: Any) -> Optional[int]:
    try:
        return int(str(valor).strip())
    except (TypeError, ValueError):
        return None


# ── Lo que pasa al guardar ───────────────────────────────────────────────────


def _nota(*, tabla: str, registro_id: int, campo: str, antes: str, ahora: str, detalle: str,
          quien: str) -> AuditLogRecord:  # fmt: skip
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


def entregar(
    db: Session,
    glosa: GlosaRecord,
    concepto: ConceptoGlosaRecord,
    *,
    quien: str,
    rol: str = "",
    nombre: str = "",
    otras: Iterable[GlosaRecord] = (),
    antes: Optional[dict] = None,
) -> dict:
    """Cierra el análisis de un concepto: `glosa` queda como la que lo contesta,
    su escrito en el concepto y la glosa oculta; las `otras` (las que ya lo
    contestaban aparte) quedan enlazadas y ocultas. La glosa del libro queda al
    día. Hace commit.

    `antes`: el estado que tenía, ANTES de este análisis, la glosa que se
    reescribió (el oyente ya la ocultó al guardar). En «Auditoría» queda cada
    glosa que estaba a la vista y se ocultó, y la glosa nueva que nace oculta.

    Devuelve lo que la pantalla le dice al gestor: en qué glosa del libro quedó
    y qué concepto es."""
    antes = dict(antes or {})
    libro = db.get(GlosaRecord, concepto.glosa_id)
    cual = (
        f"el concepto {concepto.id} ({concepto.codigo_glosa or 'sin código'}) de la glosa "
        f"GL-{concepto.glosa_id} del libro"
    )
    ocultas = []
    for g in [glosa, *[o for o in otras if o.id != glosa.id]]:
        previo = antes.get(g.id, g.estado or "")
        g.responde_concepto_id = concepto.id
        if previo.strip().upper() != OCULTA:
            ocultas.append(g.id)
            db.add(
                _nota(
                    tabla="glosas",
                    registro_id=g.id,
                    campo="estado",
                    antes=previo,
                    ahora=OCULTA,
                    detalle=(
                        f"Contesta {cual}: la que cuenta es la del libro, y esta deja de "
                        f"contarse aparte ({REGLA})."
                    ),
                    quien=quien,
                )
            )
        elif g is glosa and not _tiene_nota(db, g.id):
            db.add(
                _nota(
                    tabla="glosas",
                    registro_id=g.id,
                    campo="responde_concepto_id",
                    antes="",
                    ahora=str(concepto.id),
                    detalle=(
                        f"Contesta {cual}: nace oculta, porque la que cuenta es la del libro "
                        f"({REGLA})."
                    ),
                    quien=quien,
                )
            )
        g.estado = OCULTA
    pasar_al_concepto(glosa, concepto, quien=quien)
    # Lo de «Mis glosas» (12-11-2026, punto 3): lo que analiza un gestor queda a
    # su nombre si no tenía gestor. Ahora la que sale es la del libro.
    if (
        libro is not None
        and (rol or "").strip().upper() == "AUDITOR"
        and not (libro.auditor_email or "").strip()
        and not (libro.gestor_nombre or "").strip()
    ):
        libro.auditor_email = quien
        libro.gestor_nombre = (nombre or "").strip() or quien
    db.commit()
    if libro is not None:
        poner_al_dia(db, libro)
        db.commit()
    return resumen_para_la_pantalla(db, concepto, ocultas=ocultas)


def _tiene_nota(db: Session, glosa_id: int) -> bool:
    return (
        db.query(AuditLogRecord.id)
        .filter(AuditLogRecord.accion == ACCION, AuditLogRecord.registro_id == glosa_id)
        .first()
        is not None
    )


def pasar_al_concepto(
    glosa: GlosaRecord, concepto: ConceptoGlosaRecord, *, quien: str = ""
) -> bool:
    """El escrito de la glosa queda en su concepto, con su sello de evidencia (F2,
    PU-32). True si cambió algo."""
    if not _es_escrito(glosa.dictamen):
        return False
    if concepto.dictamen_html == glosa.dictamen:
        # El mismo escrito, calificado otra vez (un re-análisis que no lo cambió).
        return veredicto_guardado.sellar_el_concepto(concepto, glosa)
    concepto.dictamen_html = glosa.dictamen
    concepto.score = glosa.score
    concepto.respondido_en = glosa.dictamen_generado_en or ahora_utc()
    por = quien or glosa.responsable or glosa.auditor_email or concepto.respondido_por or ""
    concepto.respondido_por = por[:200] or None
    veredicto_guardado.sellar_el_concepto(concepto, glosa)
    return True


def _es_escrito(texto: Optional[str]) -> bool:
    from app.services.detector_requiere_soportes import sin_dictamen_real

    return len(str(texto or "")) > MINIMO_DEL_ESCRITO and not sin_dictamen_real(texto)


def resumen_para_la_pantalla(
    db: Session, concepto: ConceptoGlosaRecord, *, ocultas: Iterable[int] = ()
) -> dict:
    conceptos = _conceptos_de(db, concepto.glosa_id)
    numero = next((i for i, c in enumerate(conceptos, 1) if c.id == concepto.id), 0)
    return {
        "id": concepto.glosa_id,
        "factura": concepto.factura or "",
        "concepto": numero,
        "de": len(conceptos),
        "contestados": sum(1 for c in conceptos if _es_escrito(c.dictamen_html)),
        "ocultas": sorted(set(ocultas)),
    }


# ── La glosa del libro, al día ───────────────────────────────────────────────


def _conceptos_de(db: Session, glosa_id: int) -> list[ConceptoGlosaRecord]:
    return (
        db.query(ConceptoGlosaRecord)
        .filter(ConceptoGlosaRecord.glosa_id == glosa_id)
        .order_by(ConceptoGlosaRecord.id)
        .all()
    )


def copias_de(db: Session, conceptos: list[ConceptoGlosaRecord]) -> dict[int, GlosaRecord]:
    """La glosa que contesta cada concepto (la más nueva), en una consulta."""
    ids = [c.id for c in conceptos]
    if not ids:
        return {}
    copias: dict[int, GlosaRecord] = {}
    for g in (
        db.query(GlosaRecord)
        .filter(GlosaRecord.responde_concepto_id.in_(ids))
        .order_by(GlosaRecord.id.asc())
        .all()
    ):
        copias[g.responde_concepto_id] = g
    return copias


#: Cuántos conceptos se leen de una vez en `respuestas_guardadas`.
TOPE_DE_CONCEPTOS = 5000


def respuestas_guardadas(db: Session, concepto_ids: Iterable[int]) -> list[dict]:
    """Lo que ya tienen contestado los conceptos, para que «Analizar todos» lo traiga
    como está, sin volver a pasarlo por la IA (01-12-2026). Yesid: «que analizar todos
    se salte los de la medica PORQUE YA ESTA PERO QUE TRAIGA TODOS LOS CONCEPTOS DE LA
    BANDEJA DE UNA VEZ PARA NO TENER QUE DAR VOLVER ANALIZAR A TODOS».

    Es la respuesta de la glosa que contesta cada concepto (`copias_de`), la misma que
    muestra la Bandeja. El veredicto es el guardado; si el escrito nunca se calificó, o
    cambió después de calificarlo, se califica ahora con los mismos frenos de «Corregir
    a mano», sin IA y sin guardar nada. Los conceptos sin respuesta no vienen."""
    from app.services import escrito_cambiado as ec

    ids = sorted({int(i) for i in concepto_ids})[:TOPE_DE_CONCEPTOS]
    if not ids:
        return []
    conceptos = (
        db.query(ConceptoGlosaRecord)
        .filter(ConceptoGlosaRecord.id.in_(ids))
        .order_by(ConceptoGlosaRecord.id)
        .all()
    )
    copias = copias_de(db, conceptos)
    salida: list[dict] = []
    for c in conceptos:
        g = copias.get(c.id)
        if g is None or not _es_escrito(g.dictamen):
            continue
        leido = veredicto_guardado.leer(g)
        calificado_ahora = leido["estado"] not in (
            veredicto_guardado.LISTO,
            veredicto_guardado.NO_LISTO,
        )
        if calificado_ahora:
            revision = ec.revisar(g, g.dictamen, dictamen_anterior=g.dictamen)
            no_listo, motivos, faltan = revision.bloqueado, revision.motivos, revision.faltan
        else:
            no_listo = leido["estado"] == veredicto_guardado.NO_LISTO
            motivos, faltan = leido["motivos"] or [], leido["faltan"] or []
        salida.append(
            {
                "concepto_id": c.id,
                "glosa_id": g.id,
                # La escribió una persona: la médica (trámite de DGH o el comando de
                # MG-31) o el gestor con «Corregir a mano».
                "de_una_persona": leido["origen"] == ec.ORIGEN_A_MANO,
                "veredicto": "NO LISTO" if no_listo else "LISTO",
                "calificado_ahora": calificado_ahora,
                "motivos": [str(m) for m in motivos if m],
                "faltan": [str(m) for m in faltan if m],
                "valor_aceptado": float(g.valor_aceptado or 0),
                "dictamen_html": g.dictamen,
            }
        )
    return salida


def _instante(valor: Any) -> datetime:
    if not isinstance(valor, datetime):
        return datetime.min
    if valor.tzinfo is not None:
        return valor.astimezone(timezone.utc).replace(tzinfo=None)
    return valor


def manda_lo_de_los_conceptos(libro: Any, conceptos: list[ConceptoGlosaRecord]) -> bool:
    """¿El escrito de la glosa del libro es el de sus conceptos? Sí, si alguno
    tiene respuesta y la glosa no tiene un escrito propio más nuevo («siempre
    dejar el concepto mas reciente»)."""
    contestados = [c for c in conceptos if _es_escrito(c.dictamen_html)]
    if not contestados:
        return False
    if not _es_escrito(getattr(libro, "dictamen", None)):
        return True
    ultimo = max(_instante(c.respondido_en) for c in contestados)
    return ultimo > _instante(getattr(libro, "dictamen_generado_en", None))


def poner_al_dia(db: Session, libro: GlosaRecord) -> bool:
    """El estado y el veredicto de la glosa del libro, con lo de sus conceptos.

    Solo cuando alguno de sus conceptos se contestó en «Analizar» (tiene la glosa
    que lo contesta) y su escrito es el de los conceptos. Lo que dejó la
    herramienta de PN-62 sola no la toca («No se toca la glosa del libro»).
    Devuelve True si cambió algo. No hace commit."""
    conceptos = _conceptos_de(db, libro.id)
    copias = copias_de(db, conceptos)
    if not copias or not manda_lo_de_los_conceptos(libro, conceptos):
        return False
    cambio = _estado_al_dia(libro, conceptos, copias)
    return _veredicto_al_dia(libro, conceptos, copias) or cambio


def _estado_al_dia(libro: GlosaRecord, conceptos: list, copias: dict) -> bool:
    from app.services.multi_codigo import quedo_un_codigo_sin_contestar

    if not all(_es_escrito(c.dictamen_html) for c in conceptos):
        return False
    # Con la decisión de la EPS o con nota crédito, el estado no se toca (MP-08).
    if (libro.decision_eps or "").strip() or (libro.numero_nota_credito or "").strip():
        return False
    actual = (libro.estado or "").strip().upper()
    if actual not in _SIN_RESPONDER:
        return False
    a_medias = any(quedo_un_codigo_sin_contestar(c.dictamen_html) for c in conceptos)
    nuevo = "EN_REVISION" if a_medias else "RESPONDIDA"
    if actual == nuevo:
        return False
    libro.estado = nuevo
    return True


def _veredicto_al_dia(libro: GlosaRecord, conceptos: list, copias: dict) -> bool:
    estados: list[str] = []
    motivos: list[str] = []
    faltan: list[str] = []
    for n, c in enumerate(conceptos, 1):
        cual = f"Concepto {n} ({(c.codigo_glosa or 'sin código').strip()})"
        if not _es_escrito(c.dictamen_html):
            estados.append(veredicto_guardado.NO_LISTO)
            motivos.append(f"{cual}: todavía no tiene respuesta.")
            continue
        copia = copias.get(c.id)
        leido = veredicto_guardado.leer(copia) if copia is not None else {}
        estado = leido.get("estado") or veredicto_guardado.SIN_CALIFICAR
        if copia is not None and copia.dictamen != c.dictamen_html:
            estado = veredicto_guardado.SIN_CALIFICAR
        estados.append(estado)
        if estado == veredicto_guardado.NO_LISTO:
            motivos += [f"{cual}: {m}" for m in leido.get("motivos") or []] or [
                f"{cual}: el motor lo dejó NO LISTO."
            ]
        if estado in (veredicto_guardado.NO_LISTO, veredicto_guardado.LISTO):
            faltan += [f"{cual}: {m}" for m in leido.get("faltan") or []]
    if veredicto_guardado.NO_LISTO in estados:
        veredicto = veredicto_guardado.NO_LISTO
    elif estados and all(e == veredicto_guardado.LISTO for e in estados):
        veredicto = veredicto_guardado.LISTO
    else:
        veredicto = None  # alguno sin calificar: no se adivina
    nuevo = {
        "veredicto_radicar": veredicto,
        "veredicto_motivos": json.dumps(motivos[:30], ensure_ascii=False) if veredicto else None,
        "veredicto_faltan": json.dumps(faltan[:30], ensure_ascii=False) if veredicto else None,
        "veredicto_soportes": None,
        "veredicto_huella": veredicto_guardado.huella(libro.dictamen) if veredicto else None,
        "veredicto_origen": ORIGEN if veredicto else None,
    }
    if all(getattr(libro, k) == v for k, v in nuevo.items()):
        return False
    for k, v in nuevo.items():
        setattr(libro, k, v)
    libro.veredicto_en = ahora_utc() if veredicto else None
    return True


def corregido_a_mano_y_listo(db: Session, glosa: GlosaRecord) -> bool:
    """¿El escrito que hay hoy lo corrigió el gestor a mano y el motor lo dejó LISTO?

    30-11-2026 (HUS0000570465, SANITAS). En «Analizar glosa», «Marcar respondida» seguía
    bloqueado con «La confianza de la IA (50 %) no supera el umbral del 85 %» después de
    corregir el escrito con «Corregir a mano» y de que los frenos lo dejaran LISTO. Esa
    confianza (`autopilot_service`) sale del historial de la entidad con la causal y de
    las plantillas, no del escrito: corregirlo no la mueve, y el aviso pedía justo eso.

    - La glosa que contesta un concepto, o una sin conceptos: su veredicto es el del
      escrito de hoy (la huella coincide), LISTO, y lo dejó «Corregir a mano». Los
      renglones gemelos lo heredan (`copiar_al_grupo` copia el veredicto).
    - La glosa del libro: todos sus conceptos tienen respuesta y cada una cumple lo de
      arriba. Con una sola que escribió la IA y nadie corrigió, no.
    """
    from app.services.escrito_cambiado import ORIGEN_A_MANO

    def _de_la_mano(g: GlosaRecord) -> bool:
        leido = veredicto_guardado.leer(g)
        return leido["estado"] == veredicto_guardado.LISTO and leido["origen"] == ORIGEN_A_MANO

    if _de_la_mano(glosa):
        return True
    leido = veredicto_guardado.leer(glosa)
    if leido["estado"] != veredicto_guardado.LISTO or leido["origen"] != ORIGEN:
        return False
    conceptos = _conceptos_de(db, glosa.id)
    if not conceptos:
        return False
    copias = copias_de(db, conceptos)
    for c in conceptos:
        copia = copias.get(c.id)
        if copia is None or copia.dictamen != c.dictamen_html or not _de_la_mano(copia):
            return False
    return True


def es_texto_fijo(glosa: Any) -> bool:
    """¿El escrito lo armó el motor con su texto fijo, sin la IA?

    Es la misma marca que mira el piloto automático para ponerlo «lista para enviar»
    (`autopilot_service`, el atajo del texto fijo): el análisis guarda «texto_fijo» en
    `modelo_ia` cuando el escrito no salió de la IA (cobertura G-60, extemporánea,
    ratificada, MG-21, FOMAG…), y el pre-análisis, «pre-analisis/texto_fijo/…»."""
    return "texto_fijo" in str(getattr(glosa, "modelo_ia", "") or "").lower()


def listo_sin_la_ia(db: Session, glosa: GlosaRecord) -> bool:
    """¿El escrito de hoy no depende de la confianza de la IA, y el motor lo dejó LISTO?

    02-12-2026 (HUS0000577354, FAMISANAR, 7 conceptos CO0601 y CO0701). Los 7 escritos
    eran el texto fijo de cobertura, sin IA, LISTOS y validados por el control de
    calidad, y «Marcar factura como RESPONDIDA» salió bloqueado: «El piloto automático
    pide intervenir antes de enviar». El piloto miraba la glosa del libro, que no tiene
    escrito propio (los escritos quedaron en sus conceptos): leía un escrito vacío y
    decía INTERVENIR.

    Cuenta lo mismo que `corregido_a_mano_y_listo` y, además, el texto fijo del motor,
    que el piloto mismo pone como «lista para enviar»:
      - la glosa sola, o la que contesta un concepto: su veredicto es el del escrito de
        hoy, LISTO, y el escrito es del gestor («Corregir a mano») o del texto fijo;
      - la glosa del libro cuyo escrito es el de sus conceptos: todos tienen respuesta,
        y la glosa que contesta cada uno cumple lo de arriba.
    Con un solo escrito que dejó la IA sin que nadie lo corrigiera, no.
    """
    from app.services.escrito_cambiado import ORIGEN_A_MANO

    def _sin_la_ia(g: GlosaRecord) -> bool:
        leido = veredicto_guardado.leer(g)
        if leido["estado"] != veredicto_guardado.LISTO:
            return False
        return leido["origen"] == ORIGEN_A_MANO or es_texto_fijo(g)

    conceptos = _conceptos_de(db, glosa.id)
    if not conceptos or not manda_lo_de_los_conceptos(glosa, conceptos):
        return _sin_la_ia(glosa)
    if not all(_es_escrito(c.dictamen_html) for c in conceptos):
        return False
    copias = copias_de(db, conceptos)
    for c in conceptos:
        copia = copias.get(c.id)
        if copia is None or copia.dictamen != c.dictamen_html or not _sin_la_ia(copia):
            return False
    return True


def para_auditar(db: Session, glosa: GlosaRecord) -> Any:
    """La glosa con el escrito que de verdad se va a radicar, para el control de calidad.

    02-12-2026 (HUS0000577354). En la glosa del libro cuyo escrito es el de sus
    conceptos, el control de calidad leía el escrito propio de la glosa (vacío, o el
    letrero de «requiere soportes») y decía «Falta código de respuesta», con el RE9901
    puesto en cada concepto. Aquí lee los escritos de los conceptos, juntos, como los
    muestra la Bandeja, y el código de respuesta de quien contesta cada uno: si todos
    tienen uno, el más común; si alguno no tiene, ninguno (y el aviso sale, con razón).
    Lo demás es de la glosa. Sin conceptos que manden, la glosa tal cual."""
    conceptos = _conceptos_de(db, glosa.id)
    if not conceptos or not manda_lo_de_los_conceptos(glosa, conceptos):
        return glosa
    return vista_para_radicar(glosa, conceptos, copias_de(db, conceptos))


class VistaParaRadicar:
    """La glosa del libro con el escrito de sus conceptos y el código de quien los
    contesta. Lo demás se le pregunta a la glosa."""

    def __init__(self, base: Any, dictamen: str, codigo_respuesta: str) -> None:
        self._base = base
        self.dictamen = dictamen
        self.codigo_respuesta = codigo_respuesta

    def __getattr__(self, nombre: str) -> Any:
        return getattr(self._base, nombre)


def vista_para_radicar(glosa: Any, conceptos: list, copias: dict) -> Any:
    """Lo de `para_auditar`, con los conceptos y sus copias ya leídos (`copias_de`).
    Así lo usan también los que leen muchas glosas (`vistas_para_radicar`)."""
    if not conceptos or not manda_lo_de_los_conceptos(glosa, conceptos):
        return glosa
    contestados = [c for c in conceptos if _es_escrito(c.dictamen_html)]
    codigos = [
        str(getattr(copias.get(c.id), "codigo_respuesta", "") or "").strip().upper()
        for c in conceptos
    ]
    codigo = max(sorted(set(codigos)), key=codigos.count) if all(codigos) else ""
    return VistaParaRadicar(glosa, "\n".join(c.dictamen_html for c in contestados), codigo)


#: Cuántas glosas se leen de una vez en `vistas_para_radicar`.
TANDA_DE_VISTAS = 500


def vistas_para_radicar(
    db: Session, glosas: Iterable[Any], *, tanda: int = TANDA_DE_VISTAS
) -> Iterable[Any]:
    """`para_auditar` para muchas glosas, en el mismo orden: dos consultas por tanda y no
    dos por glosa. Lo pidió la Radiografía de cartera (04-12-2026): en el PC, 2.830 de
    las glosas que la mesa mandaba a revisar no tenían código propio, como la glosa del
    libro, que tiene su escrito en sus conceptos."""
    lote: list[Any] = []
    for g in glosas:
        lote.append(g)
        if len(lote) >= max(1, tanda):
            yield from _vistas_de_la_tanda(db, lote)
            lote = []
    if lote:
        yield from _vistas_de_la_tanda(db, lote)


def _vistas_de_la_tanda(db: Session, glosas: list[Any]) -> Iterable[Any]:
    ids = sorted({g.id for g in glosas if getattr(g, "id", None)})
    conceptos: dict[int, list[ConceptoGlosaRecord]] = {}
    if ids:
        for c in (
            db.query(ConceptoGlosaRecord)
            .filter(ConceptoGlosaRecord.glosa_id.in_(ids))
            .order_by(ConceptoGlosaRecord.id)
        ):
            conceptos.setdefault(c.glosa_id, []).append(c)
    mandan = {
        g.id
        for g in glosas
        if conceptos.get(g.id) and manda_lo_de_los_conceptos(g, conceptos[g.id])
    }
    copias = copias_de(db, [c for gid in sorted(mandan) for c in conceptos[gid]])
    for g in glosas:
        yield vista_para_radicar(g, conceptos[g.id], copias) if g.id in mandan else g


# ── El papel de la glosa del libro ───────────────────────────────────────────


def _hoja_del_concepto(libro: Any, concepto: ConceptoGlosaRecord, copia: Optional[GlosaRecord]):
    """Lo que el generador del PDF necesita de UN concepto: los datos de la
    factura salen de la glosa del libro (la entidad, la factura, el radicado y
    el paciente de verdad), y el escrito y su código de respuesta, de lo último
    que se respondió."""
    return SimpleNamespace(
        id=getattr(copia, "id", None) or libro.id,
        eps=libro.eps,
        eps_codigo=getattr(libro, "eps_codigo", None),
        tercero_nombre=getattr(libro, "tercero_nombre", None),
        factura=libro.factura,
        numero_radicado=libro.numero_radicado,
        paciente=libro.paciente,
        codigo_glosa=concepto.codigo_glosa or "",
        codigo_respuesta=(getattr(copia, "codigo_respuesta", None) or "") if copia else "",
        valor_objetado=float(concepto.valor_objetado or 0),
        valor_aceptado=float(getattr(copia, "valor_aceptado", 0) or 0) if copia else 0.0,
        cups_servicio=concepto.cups_codigo,
        servicio_descripcion=concepto.cups_descripcion,
        dictamen=concepto.dictamen_html,
    )


def _faltante(concepto: ConceptoGlosaRecord) -> dict:
    return {
        "codigo_glosa": concepto.codigo_glosa or "",
        "cups": concepto.cups_codigo or "",
        "descripcion": concepto.cups_descripcion or concepto.nombre_glosa or "",
        "valor_objetado": float(concepto.valor_objetado or 0),
    }


def papel_de_la_glosa_del_libro(db: Session, libro: GlosaRecord) -> Optional[tuple[list, list]]:
    """Las hojas del PDF de la glosa del libro (una por concepto contestado, en
    el orden de sus conceptos) y los conceptos que no llevan respuesta. None si
    su escrito no es el de los conceptos."""
    conceptos = _conceptos_de(db, libro.id)
    if not manda_lo_de_los_conceptos(libro, conceptos):
        return None
    copias = copias_de(db, conceptos)
    # MG-24 (24-11-2026): los renglones que se contestaron con la respuesta de
    # otro renglón de su grupo van en la hoja de ese renglón, con su plata sumada.
    # SEGUROS DEL ESTADO saldría con 136 hojas iguales.
    origen_de = _origen_de_cada_copia(db, [g.id for g in copias.values()])
    concepto_de_la_copia = {g.id: cid for cid, g in copias.items()}
    madre_de: dict[int, int] = {}
    for c in conceptos:
        copia = copias.get(c.id)
        madre = concepto_de_la_copia.get(origen_de.get(copia.id)) if copia is not None else None
        if madre and madre != c.id:
            madre_de[c.id] = madre
    hojas, faltan, hoja_de = [], [], {}
    for c in conceptos:
        if not _es_escrito(c.dictamen_html):
            faltan.append(_faltante(c))
        elif c.id not in madre_de:
            hoja_de[c.id] = _hoja_del_concepto(libro, c, copias.get(c.id))
            hojas.append(hoja_de[c.id])
    for c in conceptos:
        madre = hoja_de.get(madre_de.get(c.id))
        if not _es_escrito(c.dictamen_html) or c.id not in madre_de:
            continue
        if madre is not None and c.dictamen_html == madre.dictamen:
            _sumar_el_renglon(madre, c, copias.get(c.id))
        else:  # ya no tiene el escrito de su grupo: va en su hoja
            hojas.append(_hoja_del_concepto(libro, c, copias.get(c.id)))
    return hojas, faltan


# ── Lo que un robot escribe en el portal, renglón por renglón ──────────────


def lo_contestan_sus_conceptos(db: Session, libro: GlosaRecord) -> bool:
    """¿La respuesta de esta glosa del libro es la de sus conceptos (PN-82)?

    Entonces su `dictamen` sigue siendo el letrero de la importación, y lo que se
    radica es lo de cada concepto, como en el PDF radicable."""
    return manda_lo_de_los_conceptos(libro, _conceptos_de(db, libro.id))


def conceptos_y_sus_respuestas(db: Session, libro: GlosaRecord) -> list[tuple]:
    """(concepto, la glosa que lo contesta o None), en el orden de los conceptos."""
    conceptos = _conceptos_de(db, libro.id)
    copias = copias_de(db, conceptos)
    return [(c, copias.get(c.id)) for c in conceptos]


def _codigo_de_glosa(texto: Any) -> str:
    """«TA0201», sin espacios ni lo que venga detrás («TA02 01 TARIFAS…» → TA0201)."""
    limpio = re.sub(r"[^A-Z0-9]", "", str(texto or "").upper())
    m = re.match(r"[A-Z]{2}\d{4}", limpio)
    return m.group(0) if m else limpio[:20]


def _renglon_del_portal(
    concepto: Any, html: Optional[str], codigo: str, aceptado: Any, motivo: str = ""
) -> dict:
    from app.utils.html_a_texto import escrito_para_la_entidad

    texto = escrito_para_la_entidad(html) if html and _es_escrito(html) else ""
    if not texto and not motivo:
        motivo = "no tiene respuesta en el motor"
    if texto and not codigo and not motivo:
        motivo = "el motor no tiene su código de respuesta (RE9901, RE9502…)"
    return {
        "concepto_id": getattr(concepto, "id", None) if concepto is not None else None,
        "codigo_glosa": _codigo_de_glosa(getattr(concepto, "codigo_glosa", "")),
        "servicio": str(
            getattr(concepto, "cups_codigo", None) or getattr(concepto, "cups_servicio", None) or ""
        ).strip(),
        "descripcion": str(
            getattr(concepto, "cups_descripcion", None)
            or getattr(concepto, "servicio_descripcion", None)
            or ""
        ).strip()[:300],
        "valor_objetado": float(getattr(concepto, "valor_objetado", 0) or 0),
        "valor_aceptado": float(aceptado or 0),
        "codigo_respuesta": (codigo or "").strip().upper() if texto else "",
        "texto": texto,
        "motivo": "" if texto and codigo else motivo,
    }


class EscritoDelRenglon(NamedTuple):
    """La respuesta de un renglón de la glosa del libro, tal como está en el motor."""

    #: El concepto; o la glosa misma, si no tiene conceptos.
    concepto: Any
    #: La glosa de la que sale el escrito: la que contesta el concepto, o la del libro.
    glosa: Any
    #: El escrito en HTML; "" si no tiene.
    html: str
    #: El código de respuesta (`codigo_de_respuesta.para_el_portal`); "" si no se sabe.
    codigo: str
    aceptado: float
    #: True si el escrito es el de la glosa del libro, el mismo para todos sus conceptos.
    de_la_factura: bool


def escritos_de_los_renglones(
    libro: Any, conceptos: list, copias: dict[int, Any]
) -> list[EscritoDelRenglon]:
    """Qué escrito, qué código y cuánto aceptado lleva cada renglón de la glosa del libro,
    en el orden de sus conceptos, sin ir a la base: `conceptos` son los suyos
    (`_conceptos_de`) y `copias`, las glosas que los contestan (`copias_de`).

    - Si el escrito es el de los conceptos (`manda_lo_de_los_conceptos`), cada renglón
      lleva el suyo, con el código y lo aceptado de la glosa que lo contesta, como el PDF
      radicable.
    - Si no, todos llevan el escrito de la glosa del libro, con su código y su plata. Una
      glosa sin conceptos es un solo renglón.

    Es lo que escribe el robot de un portal (`renglones_para_el_portal`) y lo que lleva
    el MASIVO del Ing. (`masivo_del_ing`, 01-12-2026). Cada uno decide qué hacer cuando
    un escrito de la factura junta varios códigos o acepta plata.
    """
    # 27-11-2026 (el ensayo de la HUS0000580849 en Horus): sin código guardado, el del
    # cuadro del escrito que se escribe, como la Bandeja y el PDF (`para_el_portal`).
    from app.services.codigo_de_respuesta import para_el_portal

    if conceptos and manda_lo_de_los_conceptos(libro, conceptos):
        salida = []
        for c in conceptos:
            copia = copias.get(c.id)
            html = c.dictamen_html if _es_escrito(c.dictamen_html) else ""
            salida.append(
                EscritoDelRenglon(
                    concepto=c,
                    glosa=copia if copia is not None else libro,
                    html=html,
                    codigo=para_el_portal(getattr(copia, "codigo_respuesta", ""), html),
                    aceptado=float(getattr(copia, "valor_aceptado", 0) or 0)
                    if copia is not None
                    else 0.0,
                    de_la_factura=False,
                )
            )
        return salida
    html = libro.dictamen if _es_escrito(libro.dictamen) else ""
    codigo = para_el_portal(getattr(libro, "codigo_respuesta", ""), html)
    aceptado = float(getattr(libro, "valor_aceptado", 0) or 0)
    return [
        EscritoDelRenglon(c, libro, html, codigo, aceptado, True) for c in (conceptos or [libro])
    ]


def renglones_para_el_portal(db: Session, libro: GlosaRecord) -> list[dict]:
    """Lo que el robot de un portal escribe en cada renglón (G-59, FOMAG, 27-11-2026).

    En el formulario de respuesta de Horus (FOMAG), cada servicio glosado es un renglón
    y lleva su código de respuesta, su texto, lo aceptado y lo no aceptado. Aquí sale eso
    de lo que ya está en el motor, un renglón por concepto de la glosa del libro y en su
    orden:

    - el escrito es lo último que se respondió en el concepto, en texto y sin los avisos
      internos: lo mismo que se lleva «Copiar texto» (`escrito_para_la_entidad`);
    - el código de respuesta y lo aceptado salen de la glosa que lo contesta, como en el
      PDF radicable (`_hoja_del_concepto`).

    Si el escrito de la glosa del libro es el suyo y no el de sus conceptos, ese escrito
    va a todos sus conceptos, pero solo si todos son del mismo código y no acepta plata.
    Si junta varios códigos, no se parte a ojo, salvo la extemporánea (RE9502), que por
    CO-04 va igual a todas las glosas de la factura. Y si acepta plata, no se sabe de qué
    renglón. En esos casos los renglones salen sin texto y con su `motivo`, y el robot
    no radica esa factura (`motivo_de_los_renglones`). Una glosa sin conceptos sale como
    un solo renglón con su propio escrito.
    """
    conceptos = _conceptos_de(db, libro.id)
    por_conceptos = bool(conceptos) and manda_lo_de_los_conceptos(libro, conceptos)
    escritos = escritos_de_los_renglones(
        libro, conceptos, copias_de(db, conceptos) if por_conceptos else {}
    )
    if por_conceptos:
        return [_renglon_del_portal(e.concepto, e.html, e.codigo, e.aceptado) for e in escritos]

    html, codigo, aceptado = escritos[0].html, escritos[0].codigo, escritos[0].aceptado
    if not conceptos:
        solo = _renglon_del_portal(libro, html, codigo, aceptado)
        solo["concepto_id"] = None  # es la glosa misma, no un concepto
        return [solo]
    motivo = ""
    # 09-12-2026, la HUS0000566059 de DUSAKAWI (13 conceptos de tres códigos). La
    # extemporánea no se parte: CO-04 (Yesid, 13-10-2026) dice que si pasan de 20 días
    # hábiles, TODAS las glosas de la factura van con RE9502 y la plantilla de
    # extemporaneidad. Yesid, ese día: «la idea es ir colocando la observacion en todos
    # los campos luego darle enviar».
    from app.services.codigo_de_respuesta import EXTEMPORANEA

    extemporanea = codigo.strip().upper() == EXTEMPORANEA
    if len({_codigo_de_glosa(c.codigo_glosa) for c in conceptos}) > 1 and not extemporanea:
        motivo = (
            "el escrito de la factura junta varios códigos y el robot no lo parte: "
            "analice cada concepto en «Analizar»"
        )
    elif aceptado > 0:
        motivo = (
            "el escrito de la factura acepta plata y no se sabe de qué renglón: "
            "analice cada concepto en «Analizar»"
        )
    if motivo:
        return [_renglon_del_portal(c, "", "", 0, motivo) for c in conceptos]
    return [_renglon_del_portal(c, html, codigo, 0) for c in conceptos]


def motivo_de_los_renglones(renglones: list[dict]) -> Optional[str]:
    """Por qué el robot no puede escribir esta respuesta en el portal. None si puede."""
    from app.services.dictamen_pdf import formatear_cop

    if not renglones:
        return "La glosa no tiene ningún renglón para contestar."
    malos = [r for r in renglones if r.get("motivo")]
    if not malos:
        return None
    primero = malos[0]
    que = " ".join(
        x
        for x in (
            primero.get("codigo_glosa") or "",
            primero.get("servicio") or "",
            formatear_cop(primero.get("valor_objetado")),
        )
        if x
    )
    otros = f" (y {len(malos) - 1} renglón(es) más)" if len(malos) > 1 else ""
    return f"El renglón {que}: {primero['motivo']}{otros}. El robot no la radica a medias."


class ValoresDelPapel(NamedTuple):
    objetado: float
    aceptado: float
    sin_responder: float
    #: True si salen de los conceptos contestados (la carátula del consolidado).
    por_conceptos: bool


#: `valores_del_papel` sin el papel calculado de antes.
_SIN_CALCULAR: Any = object()


def valores_del_papel(
    db: Session, glosa: GlosaRecord, papel: Any = _SIN_CALCULAR
) -> ValoresDelPapel:
    """Lo objetado, lo aceptado y lo que queda sin responder de la respuesta de una
    factura, como lo dice la carátula de su PDF (MG-27).

    `papel`: lo de `papel_de_la_glosa_del_libro`, si ya se calculó (la ficha de la
    Bandeja lo usa también para los códigos de respuesta): así no se calcula dos veces.

    Con los conceptos contestados en «Analizar»: lo de cada hoja, más lo que falta por
    responder. Si no, lo de la glosa. Lo usan la carátula del GI
    (`carpeta_del_gi.filas_del_gi`), el correo de la respuesta (P-160, PN-85) y la
    ventana de «Marcar radicada».

    26-11-2026, prueba del envío con la HUS0000577566: el correo tomaba lo aceptado de
    la ficha de la glosa, y el PDF adjunto lo sumaba concepto por concepto. Si algún
    concepto aceptaba plata, el correo y su PDF decían cifras distintas."""
    if papel is _SIN_CALCULAR:
        papel = papel_de_la_glosa_del_libro(db, glosa)
    if papel is not None and papel[0]:
        hojas, faltan = papel
        sin = sum(float(f.get("valor_objetado") or 0) for f in faltan)
        return ValoresDelPapel(
            objetado=sum(float(getattr(h, "valor_objetado", 0) or 0) for h in hojas) + sin,
            aceptado=sum(float(getattr(h, "valor_aceptado", 0) or 0) for h in hojas),
            sin_responder=sin,
            por_conceptos=True,
        )
    return ValoresDelPapel(
        objetado=float(glosa.valor_objetado or 0),
        aceptado=float(glosa.valor_aceptado or 0),
        sin_responder=0.0,
        por_conceptos=False,
    )


def _sumar_el_renglon(hoja: Any, concepto: ConceptoGlosaRecord, copia: Any) -> None:
    hoja.valor_objetado = float(hoja.valor_objetado or 0) + float(concepto.valor_objetado or 0)
    hoja.valor_aceptado = float(hoja.valor_aceptado or 0) + float(
        getattr(copia, "valor_aceptado", 0) or 0
    )
    hoja.renglones = int(getattr(hoja, "renglones", 1) or 1) + 1


def hojas_del_consolidado(db: Session, glosas: list) -> list:
    """Las glosas que contestan un concepto van con los datos de su glosa del
    libro (la entidad, la factura, el radicado y el paciente de verdad)."""
    ids = {g.responde_concepto_id for g in glosas if getattr(g, "responde_concepto_id", None)}
    if not ids:
        return list(glosas)
    conceptos = {
        c.id: c
        for c in db.query(ConceptoGlosaRecord).filter(ConceptoGlosaRecord.id.in_(sorted(ids)))
    }
    libros = {
        g.id: g
        for g in db.query(GlosaRecord).filter(
            GlosaRecord.id.in_(sorted({c.glosa_id for c in conceptos.values()}))
        )
    }
    salida = []
    for g in glosas:
        c = conceptos.get(getattr(g, "responde_concepto_id", None))
        libro = libros.get(c.glosa_id) if c is not None else None
        if c is None or libro is None:
            salida.append(g)
            continue
        hoja = _hoja_del_concepto(libro, c, g)
        hoja.dictamen = g.dictamen  # el escrito que se pidió, tal cual
        salida.append(hoja)
    # MG-24: la glosa analizada por su grupo suma los renglones que tienen su escrito.
    gemelas = copias_de_un_origen(db, [g.id for g in glosas])
    if gemelas:
        de_cada = {
            c.id: c
            for c in db.query(ConceptoGlosaRecord).filter(
                ConceptoGlosaRecord.id.in_(
                    sorted({x.responde_concepto_id for v in gemelas.values() for x in v})
                )
            )
        }
        for g, hoja in zip(glosas, salida):
            for copia in gemelas.get(getattr(g, "id", None), []):
                c = de_cada.get(copia.responde_concepto_id)
                if c is not None and copia.dictamen == g.dictamen:
                    _sumar_el_renglon(hoja, c, copia)
    return salida


def faltantes_del_consolidado(db: Session, en_el_papel: list) -> list[dict]:
    """Los conceptos de la factura que el PDF consolidado NO responde.

    Antes se tomaban todas las glosas de la factura que no estaban en el PDF, y
    salían la propia glosa del libro, por el valor completo, y las copias
    repetidas. La portada le decía a la entidad que eso no se contestaba («Lo que
    no se contesta la entidad lo da por aceptado»). Ahora:
      - de una glosa del libro, cuentan sus conceptos: falta el que no está en el
        PDF, ni por la glosa que lo contesta ni, en las viejas, por el código y
        el valor;
      - las glosas ocultas no cuentan;
      - una glosa sin conceptos falta si no está en el PDF y no es copia de un
        concepto de la factura (mismo código y valor)."""
    from app.services import fecha_de_recepcion_del_libro as _fechas

    vistos = {getattr(g, "id", None) for g in en_el_papel}
    factura = next((str(g.factura).strip() for g in en_el_papel if (g.factura or "").strip()), "")
    if not factura:
        return []
    canonica = _fechas._canonica(factura)
    hermanas = [
        h
        for h in db.query(GlosaRecord).filter(GlosaRecord.factura == factura).all()
        if not _oculta(h) and h.id not in vistos and _fechas._canonica(h.factura) == canonica
    ]
    ids_libro = {c.glosa_id for c in _conceptos_por_id(db, en_el_papel).values()}
    ids_libro |= {
        r[0]
        for r in db.query(ConceptoGlosaRecord.glosa_id)
        .filter(ConceptoGlosaRecord.glosa_id.in_([h.id for h in hermanas] or [0]))
        .distinct()
    }
    # Lo que el PDF sí responde: por concepto (exacto) y, de las viejas, por
    # código y valor (cada una cubre un solo concepto).
    cubiertos = {getattr(g, "responde_concepto_id", None) for g in en_el_papel} - {None}
    # MG-24: las copias del grupo de una glosa del papel, con su mismo escrito.
    dictamen_de = {getattr(g, "id", None): getattr(g, "dictamen", None) for g in en_el_papel}
    for origen, copias_del_grupo in copias_de_un_origen(db, list(dictamen_de)).items():
        cubiertos |= {
            x.responde_concepto_id for x in copias_del_grupo if x.dictamen == dictamen_de[origen]
        }
    sueltas = [
        _llave(g.codigo_glosa, g.valor_objetado)
        for g in en_el_papel
        if not getattr(g, "responde_concepto_id", None)
    ]
    faltan: list[dict] = []
    llaves_de_conceptos = set()
    for libro_id in sorted(ids_libro):
        for c in _conceptos_de(db, libro_id):
            llave = _llave(c.codigo_glosa, c.valor_objetado)
            llaves_de_conceptos.add(llave)
            if c.id in cubiertos:
                continue
            if llave in sueltas:
                sueltas.remove(llave)
                continue
            faltan.append(_faltante(c))
    for h in hermanas:
        if h.id in ids_libro:
            continue
        if (
            h.responde_concepto_id
            or _llave(h.codigo_glosa, h.valor_objetado) in llaves_de_conceptos
        ):
            continue  # es copia de un concepto: cuenta el concepto
        faltan.append(
            {
                "codigo_glosa": h.codigo_glosa or "",
                "cups": h.cups_servicio or "",
                "descripcion": h.servicio_descripcion or h.codigo_glosa or "",
                "valor_objetado": float(h.valor_objetado or 0),
            }
        )
    return faltan


def _llave(codigo: Any, valor: Any) -> tuple:
    from app.services import fecha_de_recepcion_del_libro as _fechas

    return (_fechas._codigo(codigo), round(float(valor or 0)))


def _conceptos_por_id(db: Session, glosas: list) -> dict[int, ConceptoGlosaRecord]:
    ids = sorted(
        {g.responde_concepto_id for g in glosas if getattr(g, "responde_concepto_id", None)}
    )
    if not ids:
        return {}
    return {c.id: c for c in db.query(ConceptoGlosaRecord).filter(ConceptoGlosaRecord.id.in_(ids))}


# ── El oyente de la sesión ───────────────────────────────────────────────────
#
# Cualquier camino que cambie el escrito de una glosa que contesta un concepto
# (Re-analizar, editar a mano, refinar, restaurar una versión, el lote) lo pasa
# también al concepto. Y esa glosa nunca vuelve a la vista por su cuenta: si un
# camino le cambia el estado, vuelve a «duplicada oculta». Así no hay que tocar
# cada camino que escribe.


def _cambio(obj: Any, campo: str) -> bool:
    try:
        return attributes.get_history(obj, campo).has_changes()
    except Exception:  # noqa: BLE001 — sin historia no se sabe: no se toca
        return False


def _antes_de_guardar(session: Session, flush_context, instances) -> None:
    libros = session.info.setdefault(_POR_PONER_AL_DIA, set())
    with session.no_autoflush:
        for obj in (*session.new, *session.dirty):
            if not isinstance(obj, GlosaRecord):
                continue
            cid = getattr(obj, "responde_concepto_id", None)
            if not cid:
                continue
            if not _oculta(obj):
                obj.estado = OCULTA
            nueva = obj in session.new
            if nueva or _cambio(obj, "dictamen"):
                concepto = session.get(ConceptoGlosaRecord, cid)
                if concepto is not None:
                    pasar_al_concepto(obj, concepto)
                    libros.add(concepto.glosa_id)
            elif any(
                _cambio(obj, c)
                for c in ("veredicto_radicar", "veredicto_huella", "veredicto_sello")
            ):
                concepto = session.get(ConceptoGlosaRecord, cid)
                if concepto is not None:
                    # F2 (PU-32): el sello nuevo de la glosa pasa también a su concepto.
                    veredicto_guardado.sellar_el_concepto(concepto, obj)
                    libros.add(concepto.glosa_id)


def _despues_de_guardar(session: Session, flush_context) -> None:
    libros = session.info.pop(_POR_PONER_AL_DIA, None)
    if not libros:
        return
    for libro_id in sorted(libros):
        libro = session.get(GlosaRecord, libro_id)
        if libro is not None and not _oculta(libro):
            poner_al_dia(session, libro)


def _descartar(session: Session, *args) -> None:
    session.info.pop(_POR_PONER_AL_DIA, None)


def _poner_oyentes() -> None:
    if event.contains(Session, "before_flush", _antes_de_guardar):
        return
    event.listen(Session, "before_flush", _antes_de_guardar)
    event.listen(Session, "after_flush_postexec", _despues_de_guardar)
    event.listen(Session, "after_rollback", _descartar)


_poner_oyentes()
