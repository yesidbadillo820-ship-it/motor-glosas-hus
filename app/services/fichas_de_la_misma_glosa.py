"""Las fichas de una misma glosa: cuando una se radica, las demás dejan de correr (18-12-2026).

POR QUÉ EXISTE. Es la primera falla que encontraron las pruebas con casos reales (G-82).
La HUS0000576726 de FAMISANAR salió por correo desde el motor el 02-12 a las 2:30 p. m.
(GI-33-5803-2026), y el 18-12 POR_VENCER la seguía dando por vencida. El motor tenía dos
fichas de la misma glosa:
  - la 12028, la del libro de Cartera («Subir Excel», 1:20 p. m.), con sus 6 conceptos;
  - la 12030, la de «Analizar glosa» (1:22 p. m.), con la factura entera. La glosa trae tres
    códigos (CO0601, CO0701 y TA0801), y «Analizar glosa» solo reutiliza una ficha que ya
    existe cuando hay un código (`analizar.fila_que_se_puede_reutilizar`). Por eso salió
    aparte, con la misma recepción del 12-11 que tomó del libro y los mismos $ 87.100.
El correo salió desde la 12030 y «Marcar radicada» cerró solo esa. La 12028 siguió contra
el reloj 16 días, con la respuesta ya en manos de la entidad: salía vencida en POR_VENCER y
en Inicio, y nada impedía enviarla otra vez.

QUÉ HACE.
  - Cuando una ficha queda radicada ante la entidad (`radicacion_eps.dejar_radicada`, que
    usan «Marcar radicada», el correo, el robot desde la ventana, Salud Total, radicar por
    entidad y el paquete de COOSALUD, y la confirmación del robot), las otras fichas de la
    MISMA glosa que siguen en juego quedan radicadas con ella: el mismo número, la misma
    fecha, quién la radicó y una observación que dice con cuál salió (`FRASE`). Cada una
    deja su renglón en la auditoría.
  - Al arrancar el motor se corrigen las que ya estaban así (`corregir_las_que_ya_salieron`):
    una sola vez cada una, como `radicacion_eps.corregir_las_marcadas_a_mano`.

CUÁNDO DOS FICHAS SON LA MISMA GLOSA. No se adivina; tienen que cumplir todo esto:
  - la misma factura, escrita como sea (HUS0000576726, HUS576726 y 576726);
  - la misma fecha de recepción, el mismo día. Sin fecha no se junta nada. Una glosa y su
    ratificación son de la misma factura pero llegan en días distintos: la HUS0000572027
    tiene la inicial del 09-10 y la ratificada del 24-11, y ninguna cierra a la otra;
  - el mismo valor objetado, al peso, y mayor que cero;
  - al menos una de las dos es una ficha suelta: sin consecutivo del DGH, sin conceptos
    propios y sin enlace a un concepto (`responde_concepto_id`). Dos glosas del libro nunca
    se juntan: cada una es una objeción del DGH, con su número;
  - si en las dos se sabe la vuelta (inicial o ratificada), es la misma;
  - las dos están a la vista (no DUPLICADA_OCULTA), y la que se cierra sigue en juego.
Si la ficha suelta podría ser de dos glosas del libro (dos objeciones del mismo día y del
mismo valor), no se sabe de cuál es y no se cierra ninguna.

LO QUE NO HACE. No cambia ningún escrito, ni la plata, ni el veredicto. No oculta ni borra
fichas. No envía nada. La regla la propuso Claude el 18-12-2026 (G-75), con el caso real.
"""

from __future__ import annotations

import re
from typing import Any, Iterable, Optional

from sqlalchemy import func, or_
from sqlalchemy.orm import Session, load_only

from app.core.logging_utils import logger
from app.models.db import AuditLogRecord, ConceptoGlosaRecord, GlosaRecord

#: Con esta frase empieza la observación de la ficha que quedó radicada con otra.
FRASE = "Radicada junto con la glosa "
#: Lo que se anota en la auditoría (la misma acción del botón «Marcar radicada»).
ACCION = "MARCAR_RADICADA"
#: Cuántas facturas se buscan en una consulta (un SQLite viejo no recibe más de 999 datos).
TANDA = 400

#: Lo que se lee de cada ficha: sin los escritos, que son casi todo el peso de la fila.
_LIGERAS = (
    GlosaRecord.id,
    GlosaRecord.factura,
    GlosaRecord.fecha_recepcion,
    GlosaRecord.valor_objetado,
    GlosaRecord.consecutivo_dgh,
    GlosaRecord.responde_concepto_id,
    GlosaRecord.etapa_recepcion,
    GlosaRecord.etapa,
    GlosaRecord.estado,
    GlosaRecord.workflow_state,
    GlosaRecord.numero_radicado,
    GlosaRecord.radicado_en,
    GlosaRecord.radicado_por,
    GlosaRecord.radicado_observacion,
    GlosaRecord.nota_workflow,
)

_CON_CUAL = re.compile(r"^Radicada junto con la glosa (\d+) \([^)]*\)\.\s*(.*)$", re.S)


def _digitos(factura: Any) -> str:
    """El número de la factura sin los ceros de adelante; vacío si no tiene número."""
    return re.sub(r"\D", "", str(factura or "")).lstrip("0")


def _dia(valor: Any):
    from app.services.fecha_de_recepcion_del_libro import _dia_de_calendario

    return _dia_de_calendario(valor)


def _vuelta(g: Any) -> str:
    """INICIAL o RATIFICADA; vacío si no se sabe.

    La glosa del libro lo dice por la hoja por la que entró (`etapa_recepcion`). La ficha
    suelta, por la etapa que se contestó en «Analizar» (RESPUESTA o ratificación). Una del
    libro de antes del 20-10-2026 no guardó la hoja: si no está ratificada, no se sabe."""
    from app.services import fecha_de_recepcion_del_libro as _fechas

    hoja = _fechas._etapa_del_libro(getattr(g, "etapa_recepcion", None))
    if hoja:
        return hoja
    estados = " ".join(
        str(getattr(g, c, None) or "").upper() for c in ("estado", "workflow_state", "etapa")
    )
    if "RATIF" in estados:
        return "RATIFICADA"
    if (getattr(g, "consecutivo_dgh", None) or "").strip():
        return ""
    return (
        _fechas._etapa_de_la_glosa(getattr(g, "etapa", None)) if getattr(g, "etapa", None) else ""
    )


def _con_conceptos(db: Session, ids: Iterable[int]) -> set[int]:
    """De esas glosas, las que tienen conceptos propios (son glosas del libro)."""
    ids = sorted({i for i in ids if i})
    salida: set[int] = set()
    for i in range(0, len(ids), TANDA):
        salida |= {
            gid
            for (gid,) in db.query(ConceptoGlosaRecord.glosa_id)
            .filter(ConceptoGlosaRecord.glosa_id.in_(ids[i : i + TANDA]))
            .distinct()
        }
    return salida


def es_suelta(g: Any, con_conceptos: set[int]) -> bool:
    """Ficha suelta: sin consecutivo del DGH, sin enlace a un concepto y sin conceptos
    propios. Es la que deja «Analizar glosa» cuando no reutiliza otra."""
    return (
        not (getattr(g, "consecutivo_dgh", None) or "").strip()
        and not getattr(g, "responde_concepto_id", None)
        and g.id not in con_conceptos
    )


def son_la_misma(a: Any, b: Any, con_conceptos: set[int]) -> bool:
    """¿Las dos fichas son la misma glosa? Ver el encabezado."""
    if a.id == b.id:
        return False
    digitos = _digitos(a.factura)
    if not digitos or digitos != _digitos(b.factura):
        return False
    dia = _dia(a.fecha_recepcion)
    if dia is None or dia != _dia(b.fecha_recepcion):
        return False
    valor = round(float(a.valor_objetado or 0))
    if valor <= 0 or valor != round(float(b.valor_objetado or 0)):
        return False
    if not (es_suelta(a, con_conceptos) or es_suelta(b, con_conceptos)):
        return False
    va, vb = _vuelta(a), _vuelta(b)
    return not (va and vb and va != vb)


def _a_la_vista(g: Any) -> bool:
    return (getattr(g, "estado", None) or "").strip().upper() != "DUPLICADA_OCULTA"


def _en_juego(g: Any) -> bool:
    from app.services.motor_vencimientos import esta_en_juego

    return esta_en_juego(g)


def _fichas_de_las_facturas(db: Session, digitos: Iterable[str]) -> dict[str, list[GlosaRecord]]:
    """Las fichas a la vista de esas facturas, por el número sin ceros."""
    from app.repositories.glosa_repository import _NO_OCULTA_POR_DUPLICADA

    buscadas = sorted({d for d in digitos if d})
    salida: dict[str, list[GlosaRecord]] = {}
    for i in range(0, len(buscadas), TANDA):
        tanda = buscadas[i : i + TANDA]
        for g in (
            db.query(GlosaRecord)
            .options(load_only(*_LIGERAS))
            .filter(or_(*[GlosaRecord.factura.like(f"%{d}") for d in tanda]))
            .filter(_NO_OCULTA_POR_DUPLICADA)
            .order_by(GlosaRecord.id.asc())
        ):
            d = _digitos(g.factura)
            # «…1570942» también termina en «570942»: se compara el número entero.
            if d in tanda:
                salida.setdefault(d, []).append(g)
    return salida


def _las_que_cierra(radicada: Any, fichas: list, con_conceptos: set[int]) -> list:
    """De las fichas de su factura, las de la misma glosa que la radicada y en juego.

    Sin adivinar: si la radicada es suelta y se parece a dos glosas del libro, no se sabe
    cuál contestó y no se cierra ninguna de ellas. Si la radicada es del libro, la suelta
    que también se parece a otra glosa del libro no se cierra."""
    iguales = [g for g in fichas if son_la_misma(radicada, g, con_conceptos)]
    del_libro = [g for g in iguales if not es_suelta(g, con_conceptos)]
    if es_suelta(radicada, con_conceptos) and len(del_libro) > 1:
        iguales = [g for g in iguales if es_suelta(g, con_conceptos)]
    if not es_suelta(radicada, con_conceptos):
        otras_del_libro = [
            g
            for g in fichas
            if g.id != radicada.id and not es_suelta(g, con_conceptos) and _a_la_vista(g)
        ]
        iguales = [
            g
            for g in iguales
            if not any(son_la_misma(g, otra, con_conceptos) for otra in otras_del_libro)
        ]
    return [g for g in iguales if _a_la_vista(g) and _en_juego(g)]


def _observacion(radicada: Any, observacion: str) -> str:
    dia = _dia(radicada.fecha_recepcion)
    motivo = (
        "la misma factura, la misma recepción"
        + (f" del {dia:%d/%m/%Y}" if dia else "")
        + " y el mismo valor"
    )
    return f"{FRASE}{radicada.id} ({motivo}). {observacion or ''}".strip()[:2000]


def _cerrar(
    db: Session,
    ficha: Any,
    radicada: Any,
    *,
    numero: str,
    observacion: str,
    usuario_email: str,
    usuario_rol: str,
) -> None:
    """Deja `ficha` radicada con los datos de `radicada`, y su renglón en la auditoría.
    No hace commit."""
    from app.services.radicacion_eps import ESTADO_GLOSA_RADICADA

    antes = ficha.workflow_state or ""
    ficha.numero_radicado = (numero or radicada.numero_radicado or "")[:50] or None
    ficha.radicado_en = radicada.radicado_en
    ficha.radicado_por = radicada.radicado_por or usuario_email
    ficha.radicado_observacion = _observacion(radicada, observacion)
    ficha.workflow_state = ESTADO_GLOSA_RADICADA
    db.add(
        AuditLogRecord(
            usuario_email=(usuario_email or "motor")[:200],
            usuario_rol=(usuario_rol or "SISTEMA")[:50],
            accion=ACCION,
            tabla="historial",
            registro_id=ficha.id,
            campo="workflow_state",
            valor_anterior=antes[:500] or None,
            valor_nuevo=ESTADO_GLOSA_RADICADA,
            detalle=(
                f"Radicada junto con la glosa {radicada.id}, que es la misma glosa de la "
                f"factura {ficha.factura} (la misma recepción y el mismo valor). Número: "
                f"{ficha.numero_radicado or 'sin número'}. La respuesta ya había salido: esta "
                "ficha deja de correr contra el reloj (18-12-2026, HUS0000576726)."
            )[:1000],
        )
    )


def cerrar_las_de_la_misma_glosa(
    db: Session,
    radicada: Any,
    *,
    usuario_email: str = "",
    usuario_rol: str = "",
    numero: Optional[str] = None,
    observacion: Optional[str] = None,
) -> list[int]:
    """Las otras fichas de la misma glosa que `radicada` quedan radicadas con ella.
    Devuelve sus números de glosa. No hace commit."""
    if not _a_la_vista(radicada):
        return []
    digitos = _digitos(radicada.factura)
    if not digitos:
        return []
    fichas = _fichas_de_las_facturas(db, [digitos]).get(digitos, [])
    if len(fichas) < 2:
        return []
    con_conceptos = _con_conceptos(db, [g.id for g in fichas])
    cerradas = []
    for g in _las_que_cierra(radicada, fichas, con_conceptos):
        _cerrar(
            db,
            g,
            radicada,
            numero=numero if numero is not None else (radicada.numero_radicado or ""),
            observacion=(
                observacion
                if observacion is not None
                else (radicada.radicado_observacion or radicada.nota_workflow or "")
            ),
            usuario_email=usuario_email,
            usuario_rol=usuario_rol,
        )
        cerradas.append(g.id)
    if cerradas:
        logger.info(
            f"[RADICACION] glosa {radicada.id}: también quedan radicadas sus fichas de la "
            f"misma glosa {cerradas}"
        )
    return cerradas


def corregir_las_que_ya_salieron(db: Session) -> int:
    """Las fichas en juego cuya misma glosa ya se radicó en otra ficha: quedan radicadas con
    ella. Lo corre el arranque del motor; la segunda vez ya no encuentra nada. Devuelve
    cuántas cerró. Hace commit si cerró alguna.

    Primero se cruzan, sin los escritos, las facturas que tienen una ficha radicada con las
    que tienen una en juego; solo de esas pocas se leen todas sus fichas."""
    from app.repositories.glosa_repository import _NO_OCULTA_POR_DUPLICADA
    from app.services.bandeja_glosas import en_juego
    from app.services.radicacion_eps import ESTADO_GLOSA_RADICADA

    def _numeros(q) -> set[str]:
        return {
            d
            for (f,) in q.with_entities(GlosaRecord.factura).filter(
                _NO_OCULTA_POR_DUPLICADA, GlosaRecord.fecha_recepcion.isnot(None)
            )
            if (d := _digitos(f))
        }

    radicada_q = db.query(GlosaRecord).filter(
        func.upper(func.trim(GlosaRecord.workflow_state)) == ESTADO_GLOSA_RADICADA
    )
    cruzan = _numeros(radicada_q) & _numeros(db.query(GlosaRecord).filter(en_juego()))
    if not cruzan:
        return 0
    por_factura = _fichas_de_las_facturas(db, cruzan)
    con_conceptos = _con_conceptos(db, [g.id for f in por_factura.values() for g in f])
    radicadas = sorted(
        (
            g
            for f in por_factura.values()
            for g in f
            if (g.workflow_state or "").strip().upper() == ESTADO_GLOSA_RADICADA
        ),
        key=lambda g: (_instante(g.radicado_en), g.id),
        reverse=True,
    )
    cerradas: set[int] = set()
    # La radicación más nueva primero: si una ficha se parece a dos radicadas, queda con la
    # más reciente.
    for radicada in radicadas:
        for g in _las_que_cierra(radicada, por_factura[_digitos(radicada.factura)], con_conceptos):
            if g.id in cerradas:
                continue
            _cerrar(
                db,
                g,
                radicada,
                numero=radicada.numero_radicado or "",
                observacion=radicada.radicado_observacion or radicada.nota_workflow or "",
                usuario_email="motor",
                usuario_rol="SISTEMA",
            )
            cerradas.add(g.id)
    if cerradas:
        db.commit()
        logger.info(
            f"[RADICACION] {len(cerradas)} ficha(s) en juego cuya misma glosa ya se había "
            f"radicado en otra ficha quedan radicadas con ella: {sorted(cerradas)[:20]}"
        )
    return len(cerradas)


def _instante(valor: Any) -> float:
    """Para ordenar por fecha de radicación, con o sin zona; sin fecha va de última."""
    from app.core.tz import a_utc

    return a_utc(valor).timestamp() if valor else 0.0


def con_cual(observacion: Any) -> Optional[tuple[int, str]]:
    """(la glosa con que se radicó, la observación de esa radicación) si la ficha quedó
    radicada junto con otra; None si no."""
    m = _CON_CUAL.match(str(observacion or "").strip())
    if not m:
        return None
    return int(m.group(1)), m.group(2).strip()
