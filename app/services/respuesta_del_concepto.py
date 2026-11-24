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
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any, Iterable, Optional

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
    """El escrito de la glosa queda en su concepto. True si cambió algo."""
    if not _es_escrito(glosa.dictamen) or concepto.dictamen_html == glosa.dictamen:
        return False
    concepto.dictamen_html = glosa.dictamen
    concepto.score = glosa.score
    concepto.respondido_en = glosa.dictamen_generado_en or ahora_utc()
    por = quien or glosa.responsable or glosa.auditor_email or concepto.respondido_por or ""
    concepto.respondido_por = por[:200] or None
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
    hojas, faltan = [], []
    for c in conceptos:
        if _es_escrito(c.dictamen_html):
            hojas.append(_hoja_del_concepto(libro, c, copias.get(c.id)))
        else:
            faltan.append(_faltante(c))
    return hojas, faltan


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
            elif any(_cambio(obj, c) for c in ("veredicto_radicar", "veredicto_huella")):
                concepto = session.get(ConceptoGlosaRecord, cid)
                if concepto is not None:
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
