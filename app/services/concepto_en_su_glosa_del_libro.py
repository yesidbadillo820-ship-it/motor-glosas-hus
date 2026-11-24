"""La glosa del concepto le entrega su respuesta a su concepto, en la glosa del libro (20-11-2026, PN-62).

POR QUÉ EXISTE. Después de PN-61, una revisión de solo lectura en el PC mostró que
2.214 glosas contestadas concepto por concepto en «Analizar glosa» ($ 451.451.758)
seguían en juego encima de sus 413 glosas del libro ($ 666.552.717): la misma glosa
de la entidad dos veces. La del libro entra por el libro de recepción, por
factura, con todos sus conceptos del DGH. La del concepto nace cuando un gestor
pega en «Analizar glosa» un renglón de la hoja de conceptos del DGH. La plata en
juego y «Vencimientos» la contaban doble. Yesid escogió «La del libro
(Recomendado)».

CUÁNDO UNA GLOSA ES «DEL CONCEPTO» (las reglas de PN-61; no se adivina):
  1. Está en juego y no está oculta.
  2. La segunda columna de su texto es el número (Oid) de un concepto del DGH
     guardado en el motor.
  3. Ese concepto es de una sola factura, con número, y tiene el mismo código de
     glosa que la primera columna del texto.
  4. Su glosa del libro está en el motor y no está oculta.
  5. Si la glosa ya tiene factura, es la del concepto. Si es otra, no se toca: va
     a la lista, para que Cartera la mire.
  Una glosa que tiene sus propios conceptos es una glosa del libro, no del concepto.

QUÉ CAMBIA.
  - El concepto recibe la respuesta de la glosa del concepto (el escrito, cuándo,
    quién y la calificación), si no tenía una. Si el mismo concepto se contestó
    varias veces, recibe la más reciente.
  - Desde el 23-11 (PN-82) la glosa del concepto queda enlazada a su concepto
    (`responde_concepto_id`): si se vuelve a analizar, se reescribe esa misma.
    Las que se analizan de ahora en adelante ya no quedan aparte
    (`app/services/respuesta_del_concepto.py`).
  - La glosa del concepto queda como «duplicada oculta», el estado que el motor ya
    usa para las duplicadas: deja de contarse aparte, pero no se borra.
  - Cada cambio queda en «Auditoría». `deshacer()` lo devuelve.
  No se toca la glosa del libro, ni la plata, ni la factura, ni las fechas.

Lo corre `tools/concepto_en_su_glosa_del_libro.py` en el PC del motor: sin
opciones solo lee.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import func

from app.models.db import AuditLogRecord, ConceptoGlosaRecord, GlosaRecord
from app.repositories.glosa_repository import _NO_OCULTA_POR_DUPLICADA
from app.services import factura_del_concepto_dgh as _pn61
from app.services import fecha_de_recepcion_del_libro as _fechas

# PN-82: al importarse pone el oyente que lleva el escrito de la glosa enlazada a
# su concepto (la herramienta del PC no carga las rutas del motor).
from app.services import respuesta_del_concepto  # noqa: F401

ACCION = "CONCEPTO_EN_SU_GLOSA_DEL_LIBRO"
ACCION_DESHECHA = "CONCEPTO_EN_SU_GLOSA_DEL_LIBRO_DESHECHO"
REGLA = "PN-62"
OCULTA = "DUPLICADA_OCULTA"

#: Menos letras que esto no es un escrito (lo mismo que cuenta «respondidos» en
#: los conceptos de una glosa).
MINIMO_DEL_ESCRITO = 50

# Lo que pasa con la respuesta de la glosa del concepto.
PASA_AL_CONCEPTO = "Su respuesta pasa al concepto."
YA_TIENE = "El concepto ya tiene su respuesta: se deja la que tiene."
OTRA_MAS_RECIENTE = "El mismo concepto se contestó otra vez, más reciente (GL-{otra}): queda esa."
SIN_ESCRITO = "No tiene escrito que pasar."
QUEDO_EN_EL_CONCEPTO = "Su respuesta quedó en ese concepto."

# Por qué no se une (va a la lista).
OTRA_FACTURA = (
    "Tiene la factura {suya} y su concepto es de la {del_concepto}: no se toca, para que "
    "Cartera la mire."
)
SIN_LIBRO = "La glosa del libro de su concepto (GL-{libro}) no está en el motor."
LIBRO_OCULTO = "Su glosa del libro (GL-{libro}) está oculta como duplicada."

MOTIVOS = {
    "OTRA_FACTURA": "tiene otra factura que su concepto",
    "VARIAS_FACTURAS": "ese número es de conceptos de varias facturas",
    "OTRO_CODIGO": "el concepto del DGH tiene otro código de glosa",
    "SIN_LIBRO": "su glosa del libro no está en el motor",
    "LIBRO_OCULTO": "su glosa del libro está oculta",
}

_BLOQUE = 400


@dataclass
class Union:
    glosa_id: int
    eps: str
    codigo: str  # el de la primera columna del texto
    valor_objetado: float
    numero: str  # el Oid del concepto que nombra el texto
    factura_de_la_glosa: str
    escrito_del: str = ""  # AAAA-MM-DD, o vacío
    tiene_escrito: bool = False
    factura: str = ""  # la del concepto
    de_la_glosa: Optional[int] = None  # la glosa del libro
    concepto_id: Optional[int] = None
    estado_del_libro: str = ""
    libro_en_juego: bool = False
    valor_del_libro: float = 0.0
    respuesta: str = ""  # qué pasa con su respuesta
    tipo_respuesta: str = ""  # PASA, YA_TIENE, OTRA_MAS_RECIENTE o SIN_ESCRITO
    pasa_al_concepto: bool = False
    motivo: str = ""  # por qué no se une
    tipo_motivo: str = ""

    def a_dict(self) -> dict:
        return asdict(self)


def _instante(valor: Any) -> datetime:
    """Para ordenar por «la más reciente»: con zona o sin ella, en hora universal."""
    if not isinstance(valor, datetime):
        return datetime.min
    if valor.tzinfo is not None:
        return valor.astimezone(timezone.utc).replace(tzinfo=None)
    return valor


def _en_bloques(valores, consulta) -> list:
    lista = sorted(valores)
    filas: list = []
    for i in range(0, len(lista), _BLOQUE):
        filas.extend(consulta(lista[i : i + _BLOQUE]))
    return filas


def _sigue_en_juego(g: Any) -> bool:
    """`bandeja_glosas.en_juego()`, para una glosa ya leída."""
    from app.services.motor_vencimientos import ESTADOS_CERRADOS

    cerrados = {e.upper() for e in ESTADOS_CERRADOS}
    estado = (getattr(g, "estado", None) or "").strip().upper()
    flujo = (getattr(g, "workflow_state", None) or "").strip().upper()
    return estado != OCULTA and estado not in cerrados and flujo not in cerrados


def _candidatas(db: Any) -> list:
    """Las glosas en juego, no ocultas, cuyo texto trae un número en la segunda
    columna. Una consulta; el texto se mira aquí."""
    from app.services import bandeja_glosas

    G = GlosaRecord
    filas = (
        db.query(
            G.id,
            G.eps,
            G.factura,
            G.valor_objetado,
            G.texto_glosa_original,
            G.dictamen_generado_en,
            G.creado_en,
            func.coalesce(func.length(G.dictamen), 0).label("largo_escrito"),
        )
        .filter(_NO_OCULTA_POR_DUPLICADA)
        .filter(bandeja_glosas.en_juego())
        .filter(G.texto_glosa_original.like("%\t%"))
        .all()
    )
    return [g for g in filas if _pn61.numero_del_concepto(g.texto_glosa_original)]


def _conceptos(db: Any, numeros: set[str]) -> dict[str, list]:
    claves: set[str] = set()
    for n in numeros:
        claves |= _pn61._formas(n)
    C = ConceptoGlosaRecord
    filas = _en_bloques(
        claves,
        lambda t: (
            db.query(
                C.id,
                C.oid_dgh,
                C.factura,
                C.glosa_id,
                C.codigo_glosa,
                func.coalesce(func.length(C.dictamen_html), 0).label("largo_respuesta"),
            )
            .filter(C.oid_dgh.in_(t))
            .all()
        ),
    )
    por_numero: dict[str, list] = {}
    for c in filas:
        por_numero.setdefault(str(c.oid_dgh), []).append(c)
    return por_numero


def _con_conceptos_propios(db: Any, ids: set[int]) -> set[int]:
    """Las que tienen sus propios conceptos: son glosas del libro."""
    C = ConceptoGlosaRecord
    return {
        r[0]
        for r in _en_bloques(
            ids, lambda t: db.query(C.glosa_id).filter(C.glosa_id.in_(t)).distinct().all()
        )
    }


def _libros(db: Any, ids: set[int]) -> dict[int, Any]:
    G = GlosaRecord
    return {
        r.id: r
        for r in _en_bloques(
            ids,
            lambda t: (
                db.query(G.id, G.estado, G.workflow_state, G.valor_objetado)
                .filter(G.id.in_(t))
                .all()
            ),
        )
    }


def _union(g: Any, conceptos: dict[str, list], libros: dict[int, Any]) -> Optional[Union]:
    """Si la glosa es «del concepto», y de cuál. None si no lo es (no nombra un
    concepto guardado, o es la propia glosa del libro). No cambia nada."""
    numero = _pn61.numero_del_concepto(g.texto_glosa_original)
    if not numero:
        return None
    candidatos = []
    for forma in _pn61._formas(numero):
        candidatos.extend(conceptos.get(forma, []))
    candidatos = [c for c in candidatos if _fechas._tiene_factura(c.factura)]
    if not candidatos:
        return None  # no es glosa del concepto (las de P-233)
    escrito = _fechas._dia_del_momento(g.dictamen_generado_en or g.creado_en)
    u = Union(
        glosa_id=g.id,
        eps=g.eps or "",
        codigo=_pn61.codigo_de_la_fila(g.texto_glosa_original),
        valor_objetado=float(g.valor_objetado or 0.0),
        numero=numero,
        factura_de_la_glosa=str(g.factura or ""),
        escrito_del=escrito.isoformat() if escrito else "",
        tiene_escrito=int(g.largo_escrito or 0) > MINIMO_DEL_ESCRITO,
    )
    facturas = sorted({_fechas._canonica(c.factura) for c in candidatos})
    if len(facturas) > 1:
        u.motivo = _pn61.VARIAS_FACTURAS.format(numero=numero, facturas=", ".join(facturas))
        u.tipo_motivo = "VARIAS_FACTURAS"
        return u
    del_codigo = [c for c in candidatos if _fechas._codigo(c.codigo_glosa) == u.codigo]
    if not u.codigo or not del_codigo:
        u.motivo = _pn61.OTRO_CODIGO.format(
            numero=numero,
            del_concepto=", ".join(sorted({str(c.codigo_glosa or "") for c in candidatos})),
            del_texto=u.codigo or "(sin código)",
        )
        u.tipo_motivo = "OTRO_CODIGO"
        return u
    u.factura = facturas[0]
    concepto = min(del_codigo, key=lambda c: (c.glosa_id, c.id))
    u.de_la_glosa, u.concepto_id = concepto.glosa_id, concepto.id
    if u.de_la_glosa == g.id:
        return None  # es la propia glosa del libro
    if _fechas._tiene_factura(g.factura) and _fechas._canonica(g.factura) != u.factura:
        u.motivo = OTRA_FACTURA.format(suya=g.factura, del_concepto=u.factura)
        u.tipo_motivo = "OTRA_FACTURA"
        return u
    libro = libros.get(u.de_la_glosa)
    if libro is None:
        u.motivo, u.tipo_motivo = SIN_LIBRO.format(libro=u.de_la_glosa), "SIN_LIBRO"
        return u
    if (libro.estado or "").strip().upper() == OCULTA:
        u.motivo, u.tipo_motivo = LIBRO_OCULTO.format(libro=u.de_la_glosa), "LIBRO_OCULTO"
        return u
    u.estado_del_libro = libro.estado or ""
    u.libro_en_juego = _sigue_en_juego(libro)
    u.valor_del_libro = float(libro.valor_objetado or 0.0)
    return u


def _elegir_respuestas(
    unidas: list[Union], momentos: dict[int, datetime], conceptos_con_respuesta: set[int]
) -> None:
    """Qué respuesta recibe cada concepto: la de la glosa más reciente con escrito,
    salvo que el concepto ya tenga la suya."""
    por_concepto: dict[int, list[Union]] = {}
    for u in unidas:
        por_concepto.setdefault(u.concepto_id, []).append(u)
    for concepto_id, grupo in por_concepto.items():
        if concepto_id in conceptos_con_respuesta:
            for u in grupo:
                u.respuesta, u.tipo_respuesta = YA_TIENE, "YA_TIENE"
            continue
        con_escrito = [u for u in grupo if u.tiene_escrito]
        elegida = (
            max(con_escrito, key=lambda u: (momentos.get(u.glosa_id, datetime.min), u.glosa_id))
            if con_escrito
            else None
        )
        for u in grupo:
            if u is elegida:
                u.pasa_al_concepto = True
                u.respuesta, u.tipo_respuesta = PASA_AL_CONCEPTO, "PASA"
            elif u.tiene_escrito and elegida is not None:
                u.respuesta = OTRA_MAS_RECIENTE.format(otra=elegida.glosa_id)
                u.tipo_respuesta = "OTRA_MAS_RECIENTE"
            else:
                u.respuesta, u.tipo_respuesta = SIN_ESCRITO, "SIN_ESCRITO"


def _todo(db: Any) -> list[Union]:
    filas = _candidatas(db)
    numeros = {_pn61.numero_del_concepto(g.texto_glosa_original) for g in filas}
    conceptos = _conceptos(db, {n for n in numeros if n})
    del_libro = _con_conceptos_propios(db, {g.id for g in filas})
    padres = {c.glosa_id for cs in conceptos.values() for c in cs}
    libros = _libros(db, padres)
    uniones = []
    momentos: dict[int, datetime] = {}
    for g in filas:
        if g.id in del_libro:
            continue
        u = _union(g, conceptos, libros)
        if u is not None:
            uniones.append(u)
            momentos[g.id] = _instante(g.dictamen_generado_en or g.creado_en)
    con_respuesta = {
        c.id
        for cs in conceptos.values()
        for c in cs
        if int(c.largo_respuesta or 0) > MINIMO_DEL_ESCRITO
    }
    _elegir_respuestas([u for u in uniones if not u.motivo], momentos, con_respuesta)
    return uniones


def diagnostico(db: Any) -> dict:
    """Cuántas glosas del concepto dejan de contarse aparte, y por qué no las demás.
    Solo lee."""
    uniones = _todo(db)
    unidas = [u for u in uniones if not u.motivo]
    libros = {u.de_la_glosa: u.valor_del_libro for u in unidas}
    motivos: dict[str, int] = {}
    for u in uniones:
        if u.motivo:
            clave = MOTIVOS.get(u.tipo_motivo, u.tipo_motivo)
            motivos[clave] = motivos.get(clave, 0) + 1
    return {
        "del_concepto": len(unidas),
        "valor_del_concepto": round(sum(u.valor_objetado for u in unidas), 2),
        "pasa_al_concepto": sum(1 for u in unidas if u.pasa_al_concepto),
        "ya_tiene": sum(1 for u in unidas if u.tipo_respuesta == "YA_TIENE"),
        "repetidas": sum(1 for u in unidas if u.tipo_respuesta == "OTRA_MAS_RECIENTE"),
        "sin_escrito": sum(1 for u in unidas if u.tipo_respuesta == "SIN_ESCRITO"),
        "libros": len(libros),
        "valor_libros": round(sum(libros.values()), 2),
        "libro_cerrado": sum(1 for u in unidas if not u.libro_en_juego),
        "no_se_unen": len(uniones) - len(unidas),
        "por_motivo": dict(sorted(motivos.items(), key=lambda kv: -kv[1])),
        "uniones": [u.a_dict() for u in uniones],
    }


def _nota(
    *,
    accion: str,
    tabla: str,
    registro_id: int,
    campo: str,
    antes: str,
    ahora: str,
    detalle: str,
    quien: str,
) -> AuditLogRecord:
    return AuditLogRecord(
        usuario_email=(quien or "")[:200] or None,
        accion=accion,
        tabla=tabla,
        registro_id=registro_id,
        campo=campo,
        valor_anterior=antes,
        valor_nuevo=ahora,
        detalle=detalle,
    )


def _tiene_texto(valor: Any) -> bool:
    return len(str(valor or "")) > MINIMO_DEL_ESCRITO


def unir(db: Any, *, quien: str, solo_una: bool = False) -> dict:
    """Pasa la respuesta de cada glosa del concepto a su concepto y la deja de
    contar aparte. Con `solo_una`, una sola (la primera cuya respuesta pasa al
    concepto). Anota cada cambio.

    Se vuelve a mirar cada glosa y cada concepto justo antes de escribir: si la
    glosa ya no está en juego, no se toca; si el concepto ya recibió una respuesta,
    no se pisa.
    """
    unidas = [u for u in _todo(db) if not u.motivo]
    if solo_una:
        primera = next((u for u in unidas if u.pasa_al_concepto), None) or next(iter(unidas), None)
        pendientes = [primera] if primera else []
    else:
        pendientes = unidas
    por_id = {u.glosa_id: u for u in pendientes}
    unidas_ids: list[int] = []
    respuestas = 0
    ids = sorted(por_id)
    for i in range(0, len(ids), 500):
        for g in db.query(GlosaRecord).filter(GlosaRecord.id.in_(ids[i : i + 500])).all():
            if not _sigue_en_juego(g):
                continue  # la cerraron o la ocultaron mientras tanto
            u = por_id[g.id]
            paso = u.respuesta
            if u.pasa_al_concepto:
                paso = YA_TIENE if _tiene_texto(g.dictamen) else SIN_ESCRITO
            if u.pasa_al_concepto and _tiene_texto(g.dictamen):
                concepto = db.get(ConceptoGlosaRecord, u.concepto_id)
                if concepto is not None and not _tiene_texto(concepto.dictamen_html):
                    concepto.dictamen_html = g.dictamen
                    concepto.score = g.score
                    concepto.respondido_en = g.dictamen_generado_en or g.creado_en
                    concepto.respondido_por = (g.auditor_email or g.responsable or quien or "")[
                        :200
                    ]
                    db.add(
                        _nota(
                            accion=ACCION,
                            tabla="conceptos_glosa",
                            registro_id=concepto.id,
                            campo="dictamen_html",
                            antes="",
                            ahora=f"GL-{g.id}",
                            detalle=(
                                f"Recibió la respuesta de la glosa GL-{g.id}, que contestó aparte "
                                f"el concepto {u.numero} del DGH de la glosa GL-{u.de_la_glosa} "
                                f"del libro ({REGLA})."
                            ),
                            quien=quien,
                        )
                    )
                    respuestas += 1
                    paso = QUEDO_EN_EL_CONCEPTO
            antes = g.estado or ""
            g.estado = OCULTA
            # PN-82 (23-11-2026): queda dicho qué concepto contesta. Así, si se
            # vuelve a analizar ese concepto, se reescribe esta glosa y no sale
            # otra; y lo que se le cambie al escrito pasa al concepto.
            g.responde_concepto_id = u.concepto_id
            db.add(
                _nota(
                    accion=ACCION,
                    tabla="glosas",
                    registro_id=g.id,
                    campo="estado",
                    antes=antes,
                    ahora=OCULTA,
                    detalle=(
                        f"Es el concepto {u.numero} del DGH de la glosa GL-{u.de_la_glosa} del "
                        f"libro: cuenta la glosa del libro y esta deja de contarse aparte. "
                        f"{paso} ({REGLA})"
                    ),
                    quien=quien,
                )
            )
            unidas_ids.append(g.id)
    db.commit()
    return {
        "unidas": len(unidas_ids),
        "respuestas": respuestas,
        "glosas": sorted(unidas_ids),
        "quedan_por_unir": len(unidas) - len(unidas_ids),
    }


def _ultimas_notas(db: Any, campo: str) -> dict[int, Any]:
    """La última nota de PN-62 de cada glosa (o de cada concepto) en ese campo."""
    A = AuditLogRecord
    notas = db.query(A).filter(A.accion == ACCION, A.campo == campo).order_by(A.id.asc()).all()
    ultimas: dict[int, Any] = {}
    for n in notas:
        if n.registro_id is not None:
            ultimas[n.registro_id] = n
    return ultimas


def deshacer(db: Any, *, quien: str) -> dict:
    """Devuelve lo que hizo `unir`: la glosa del concepto vuelve a su estado, y el
    concepto suelta la respuesta que recibió de ella (si nadie la cambió después).
    Anota cada cambio."""
    devueltas = 0
    for glosa_id, nota in _ultimas_notas(db, "estado").items():
        g = db.get(GlosaRecord, glosa_id)
        if g is None or (g.estado or "") != OCULTA or nota.valor_nuevo != OCULTA:
            continue
        # Sin el enlace de PN-82: si no, el oyente la volvería a ocultar.
        g.responde_concepto_id = None
        g.estado = nota.valor_anterior or None
        db.add(
            _nota(
                accion=ACCION_DESHECHA,
                tabla="glosas",
                registro_id=g.id,
                campo="estado",
                antes=OCULTA,
                ahora=nota.valor_anterior or "",
                detalle=f"Vuelve a contarse aparte: se deshizo {REGLA}.",
                quien=quien,
            )
        )
        devueltas += 1
    soltadas = 0
    for concepto_id, nota in _ultimas_notas(db, "dictamen_html").items():
        concepto = db.get(ConceptoGlosaRecord, concepto_id)
        de_la_glosa = str(nota.valor_nuevo or "").removeprefix("GL-")
        g = db.get(GlosaRecord, int(de_la_glosa)) if de_la_glosa.isdigit() else None
        if concepto is None or g is None or concepto.dictamen_html != g.dictamen:
            continue  # alguien la cambió después: no se toca
        concepto.dictamen_html = None
        concepto.score = None
        concepto.respondido_en = None
        concepto.respondido_por = None
        db.add(
            _nota(
                accion=ACCION_DESHECHA,
                tabla="conceptos_glosa",
                registro_id=concepto.id,
                campo="dictamen_html",
                antes=f"GL-{g.id}",
                ahora="",
                detalle=f"Soltó la respuesta de la glosa GL-{g.id}: se deshizo {REGLA}.",
                quien=quien,
            )
        )
        soltadas += 1
    db.commit()
    return {"devueltas": devueltas, "respuestas_soltadas": soltadas}
