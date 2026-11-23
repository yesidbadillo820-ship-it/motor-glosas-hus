"""La fecha de recepción de verdad, para las glosas que no la tienen (19-11-2026, PN-53).

POR QUÉ EXISTE. El 13-11 el PC mostró 3.082 glosas contestadas con «Analizar
glosa» sin fecha de recepción ($ 890.241.866): en «Analizar» la fecha era
opcional y se dejó vacía. Sin ella no se les cuenta el plazo (P-207). Desde el
19-11 «Analizar» ya no guarda una glosa sin esa fecha (PN-51). Para las que ya
estaban, Yesid escogió «Buscarles la fecha real»: «El motor busca la fecha en
los libros de recepción que ya se cargaron y la pone solo donde la encuentre. A
las demás no se les inventa ninguna: quedan en una lista».

DE DÓNDE SALE LA FECHA. De las glosas que entraron por el libro de recepción
(«Importar recepción» o «Subir Excel»): las que traen el consecutivo del DGH, el
técnico que recepcionó o la hoja por la que entraron. Si una de esas glosas es
de la misma factura y de la misma etapa (inicial o ratificada), su fecha de
recepción es la del libro.

CUÁNDO SE PONE Y CUÁNDO NO (no se adivina):
  0. Una glosa sin número de factura no se busca, ni se usa una del libro sin él:
     sin número, «la misma factura» sería cualquier otra glosa que tampoco lo
     tenga (19-11-2026, al correrla en el PC: 2.892 glosas sin factura).
  1. Si las glosas del libro de esa factura dan UNA sola fecha, se toma.
  2. Si dan varias, se deja la del mismo código de glosa, si queda una sola.
  3. Si no, la del mismo valor objetado, si queda una sola.
  4. Si no, la glosa sigue sin fecha y va a la lista con las fechas que se vieron.
  Tampoco se pone una fecha posterior al día en que se hizo el escrito (sería de
  otra glosa: nadie contesta antes de recibir) ni una fecha futura.

QUÉ CAMBIA. Solo `fecha_recepcion`. No se toca el escrito, el estado, la plata
ni la fecha de radicación. Cada fecha puesta queda en el registro de la glosa
(FECHA_RECEPCION_DEL_LIBRO), con la glosa de donde salió. El plazo se calcula
solo con la fecha nueva (`vencimiento_dinamico`): no hay nada más que recalcular.

Lo corre `tools/fecha_de_recepcion_del_libro.py` en el PC del motor: sin opciones
solo lee.
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timezone
from types import SimpleNamespace
from typing import Any, Optional

from sqlalchemy import or_

from app.models.db import AuditLogRecord, GlosaRecord

ACCION = "FECHA_RECEPCION_DEL_LIBRO"

SIN_FACTURA = "La glosa no tiene número de factura: sin él no se puede buscar en el libro."
SIN_LIBRO = (
    "No hay en el motor una glosa de esa factura que haya entrado por el libro de recepción."
)
VARIAS_FECHAS = "El libro trae varias fechas para esa factura y no se sabe cuál es: {fechas}."
DESPUES_DEL_ESCRITO = (
    "La fecha del libro ({fecha}) es posterior al escrito ({escrito}): puede ser otra glosa."
)
FECHA_FUTURA = "La fecha del libro ({fecha}) es posterior a hoy."

# PN-60: lo que se le dice a quien contesta la glosa (Analizar, Importación masiva).
TOMADA_DEL_LIBRO = (
    "La fecha de recepción ({fecha}) la tomó el motor del libro de recepción: la glosa "
    "GL-{de_la_glosa} de esa factura entró por él con esa fecha."
)
QUEDA_SIN_FECHA = (
    "La glosa queda sin fecha de recepción, y sin ella no se le cuenta el plazo. {motivo} "
    "Si la sabe, escríbala en «F. Recepción»."
)

# Para el resumen: cuántas no se encontraron, por qué.
MOTIVOS = {
    "SIN_FACTURA": "la glosa no tiene número de factura",
    "SIN_LIBRO": "no hay glosa del libro con esa factura",
    "VARIAS_FECHAS": "el libro trae varias fechas para esa factura",
    "DESPUES_DEL_ESCRITO": "la fecha del libro es posterior al escrito",
    "FECHA_FUTURA": "la fecha del libro es posterior a hoy",
}

POR_LA_FACTURA = "por la factura"
POR_EL_CODIGO = "por la factura y el código de glosa"
POR_EL_VALOR = "por la factura y el valor objetado"

_TOL = 0.5


@dataclass
class Hallazgo:
    glosa_id: int
    factura: str
    codigo_glosa: str
    eps: str
    valor_objetado: float
    escrito: str  # el día del escrito (o de cuando entró al motor), AAAA-MM-DD
    fecha: Optional[str] = None  # la fecha del libro, AAAA-MM-DD
    de_la_glosa: Optional[int] = None  # la glosa del libro de donde salió
    como: str = ""
    motivo: str = ""  # por qué no se puso, en claro
    tipo_motivo: str = ""  # la llave de MOTIVOS
    gemelas: list[int] = field(default_factory=list)

    def a_dict(self) -> dict:
        return asdict(self)


def _canonica(factura: Any) -> str:
    from app.services.envios_factura import factura_canonica

    return factura_canonica(str(factura or ""))


def _tiene_factura(factura: Any) -> bool:
    """Si trae un número de factura. «N/A», vacío o espacios no son factura: con
    ellos, «la misma factura» juntaría glosas que no tienen nada que ver."""
    return bool(re.search(r"\d", str(factura or "")))


def _dia_de_calendario(valor: Any) -> Optional[date]:
    """La fecha de recepción tal como se guarda: un día de calendario (el
    importador la guarda a medianoche y sin zona). Se lee como la lee el plazo
    (`vencimiento_dinamico._a_fecha`): pasarla a la hora de Bogotá la correría
    un día hacia atrás."""
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    return None


def _dia_del_momento(valor: Any) -> Optional[date]:
    """El día en Bogotá de un momento de verdad (cuándo se hizo el escrito)."""
    from app.services.inicio_del_mes import dia_bogota

    try:
        return dia_bogota(valor)
    except Exception:  # noqa: BLE001 — una fecha rara no tumba la cuenta
        return None


def _etapa_de_la_glosa(etapa: Any) -> str:
    """La etapa que se contestó en «Analizar»: RATIFICADA o INICIAL."""
    return "RATIFICADA" if "RATIF" in str(etapa or "").upper() else "INICIAL"


def _etapa_del_libro(etapa_recepcion: Any) -> str:
    """La hoja por la que entró la glosa del libro: INICIAL o RATIFICADA; vacío
    si no se sabe. Antes del 20-10-2026 no se guardaba, y el importador pone
    siempre «RESPUESTA A GLOSA» en la etapa: de ahí no se puede sacar."""
    hoja = str(etapa_recepcion or "").strip().upper()
    return hoja if hoja in ("INICIAL", "RATIFICADA") else ""


def _codigo(valor: Any) -> str:
    return re.sub(r"[^A-Z0-9]", "", str(valor or "").upper())[:6]


_COLUMNAS = (
    GlosaRecord.id,
    GlosaRecord.factura,
    GlosaRecord.codigo_glosa,
    GlosaRecord.eps,
    GlosaRecord.valor_objetado,
    GlosaRecord.etapa,
    GlosaRecord.dictamen_generado_en,
    GlosaRecord.creado_en,
)


def glosas_sin_fecha(db: Any):
    """Las glosas en juego sin fecha de recepción (la cuenta del 13-11)."""
    from app.repositories.glosa_repository import _NO_OCULTA_POR_DUPLICADA
    from app.services import bandeja_glosas

    return (
        db.query(GlosaRecord)
        .filter(_NO_OCULTA_POR_DUPLICADA)
        .filter(GlosaRecord.fecha_recepcion.is_(None))
        .filter(bandeja_glosas.en_juego())
    )


def _del_libro(db: Any, factura: Any = None) -> dict[str, list]:
    """Las glosas que entraron por el libro de recepción y traen fecha, por
    factura. Una sola consulta, con las columnas que hacen falta.

    Con `factura`, solo las de esa factura (PN-60: la que se contesta ahora).
    La factura se guarda de muchas formas (HUS0000548170, HUS548170, 548170):
    se filtra por su número y después se compara la forma completa.
    """
    G = GlosaRecord
    consulta = (
        db.query(
            G.id,
            G.factura,
            G.fecha_recepcion,
            G.etapa_recepcion,
            G.codigo_glosa,
            G.valor_objetado,
        )
        .filter(G.fecha_recepcion.isnot(None))
        .filter(
            or_(
                G.consecutivo_dgh.isnot(None),
                G.tecnico_recepcion.isnot(None),
                G.etapa_recepcion.isnot(None),
                G.modelo_ia == "importacion_recepcion",
            )
        )
    )
    la_buscada = None
    if factura is not None:
        if not _tiene_factura(factura):
            return {}
        la_buscada = _canonica(factura)
        numero = str(int(re.sub(r"\D", "", la_buscada)))
        consulta = consulta.filter(G.factura.like(f"%{numero}%"))
    por_factura: dict[str, list] = defaultdict(list)
    for f in consulta.all():
        if _tiene_factura(f.factura):
            clave = _canonica(f.factura)
            if la_buscada is None or clave == la_buscada:
                por_factura[clave].append(f)
    return por_factura


def _una_sola(candidatas: list) -> Optional[date]:
    fechas = {_dia_de_calendario(c.fecha_recepcion) for c in candidatas} - {None}
    return next(iter(fechas)) if len(fechas) == 1 else None


def buscar(g: Any, del_libro: dict[str, list], hoy: date) -> Hallazgo:
    """La fecha del libro para UNA glosa, con el porqué. No cambia nada."""
    escrito = _dia_del_momento(
        getattr(g, "dictamen_generado_en", None) or getattr(g, "creado_en", None)
    )
    h = Hallazgo(
        glosa_id=g.id,
        factura=g.factura or "",
        codigo_glosa=g.codigo_glosa or "",
        eps=g.eps or "",
        valor_objetado=float(g.valor_objetado or 0.0),
        escrito=escrito.isoformat() if escrito else "",
    )
    if not _tiene_factura(g.factura):
        h.motivo, h.tipo_motivo = SIN_FACTURA, "SIN_FACTURA"
        return h
    etapa = _etapa_de_la_glosa(g.etapa)
    candidatas = [
        c
        for c in del_libro.get(_canonica(g.factura), [])
        if c.id != g.id and _etapa_del_libro(c.etapa_recepcion) in ("", etapa)
    ]
    h.gemelas = sorted(c.id for c in candidatas)
    if not candidatas:
        h.motivo, h.tipo_motivo = SIN_LIBRO, "SIN_LIBRO"
        return h

    elegidas, como = candidatas, POR_LA_FACTURA
    fecha = _una_sola(elegidas)
    if fecha is None and _codigo(g.codigo_glosa):
        mismas = [c for c in candidatas if _codigo(c.codigo_glosa) == _codigo(g.codigo_glosa)]
        if mismas and _una_sola(mismas):
            elegidas, como, fecha = mismas, POR_EL_CODIGO, _una_sola(mismas)
    if fecha is None and h.valor_objetado > 0:
        mismas = [
            c for c in candidatas if abs(float(c.valor_objetado or 0) - h.valor_objetado) <= _TOL
        ]
        if mismas and _una_sola(mismas):
            elegidas, como, fecha = mismas, POR_EL_VALOR, _una_sola(mismas)
    if fecha is None:
        vistas = sorted(
            {
                d.isoformat()
                for d in (_dia_de_calendario(c.fecha_recepcion) for c in candidatas)
                if d
            }
        )
        h.motivo, h.tipo_motivo = VARIAS_FECHAS.format(fechas=", ".join(vistas)), "VARIAS_FECHAS"
        return h

    if fecha > hoy:
        h.motivo, h.tipo_motivo = FECHA_FUTURA.format(fecha=fecha.isoformat()), "FECHA_FUTURA"
        return h
    if escrito and fecha > escrito:
        h.motivo = DESPUES_DEL_ESCRITO.format(fecha=fecha.isoformat(), escrito=escrito.isoformat())
        h.tipo_motivo = "DESPUES_DEL_ESCRITO"
        return h

    h.fecha, h.como = fecha.isoformat(), como
    h.de_la_glosa = min(c.id for c in elegidas if _dia_de_calendario(c.fecha_recepcion) == fecha)
    return h


def fecha_para(
    db: Any,
    *,
    factura: Any,
    etapa: Any = "",
    codigo_glosa: Any = "",
    valor_objetado: Any = 0.0,
    hoy: Optional[date] = None,
) -> Hallazgo:
    """La fecha del libro para una glosa que se contesta AHORA (PN-60).

    Yesid, el 19-11-2026: «como yo subo el excel ya deberia leer la fecha y
    traerla automaticamente». Las mismas reglas de `buscar`, con una consulta
    corta (solo las glosas del libro de esa factura). El escrito es de hoy:
    basta con que la fecha no sea futura. No cambia nada.
    """
    hoy = hoy or _dia_del_momento(datetime.now(timezone.utc)) or date.today()
    g = SimpleNamespace(
        id=0,
        factura=str(factura or ""),
        codigo_glosa=str(codigo_glosa or ""),
        eps="",
        valor_objetado=valor_objetado,
        etapa=etapa,
        dictamen_generado_en=None,
        creado_en=None,
    )
    try:
        valor = float(valor_objetado or 0.0)
    except (TypeError, ValueError):
        valor = 0.0
    g.valor_objetado = valor
    return buscar(g, _del_libro(db, factura=g.factura), hoy)


def nota_de_la_fecha(glosa_id: int, h: Hallazgo, *, quien: str, regla: str) -> AuditLogRecord:
    """El renglón de «Auditoría» de una fecha que puso el motor, con la glosa
    del libro de donde salió."""
    return AuditLogRecord(
        usuario_email=(quien or "")[:200] or None,
        accion=ACCION,
        tabla="glosas",
        registro_id=glosa_id,
        campo="fecha_recepcion",
        valor_anterior="",
        valor_nuevo=h.fecha,
        detalle=(
            f"Tomada del libro de recepción, {h.como}: la glosa GL-{h.de_la_glosa} "
            f"entró por ese libro con esa fecha ({regla})."
        ),
    )


def diagnostico(db: Any, hoy: Optional[date] = None) -> dict:
    """Cuántas hay sin fecha, a cuántas se les encontró y por qué no a las demás.

    Solo lee. `hallazgos` trae una fila por glosa, para la lista de Cartera.
    """
    from app.services.vencimiento_dinamico import dias_restantes_hoy

    hoy = hoy or datetime.now(timezone.utc).date()
    del_libro = _del_libro(db)
    filas = glosas_sin_fecha(db).with_entities(*_COLUMNAS).all()
    hallazgos = [buscar(g, del_libro, hoy) for g in filas]
    encontradas = [h for h in hallazgos if h.fecha]
    motivos: dict[str, int] = defaultdict(int)
    for h in hallazgos:
        if not h.fecha:
            motivos[MOTIVOS.get(h.tipo_motivo, h.tipo_motivo)] += 1
    vencidas = sum(
        1 for h in encontradas if (dias_restantes_hoy(date.fromisoformat(h.fecha), hoy) or 0) < 0
    )
    return {
        "sin_fecha": len(hallazgos),
        "valor_sin_fecha": round(sum(h.valor_objetado for h in hallazgos), 2),
        "encontradas": len(encontradas),
        "valor_encontradas": round(sum(h.valor_objetado for h in encontradas), 2),
        "por_como": {
            c: sum(1 for h in encontradas if h.como == c)
            for c in (POR_LA_FACTURA, POR_EL_CODIGO, POR_EL_VALOR)
        },
        "no_encontradas": len(hallazgos) - len(encontradas),
        "por_motivo": dict(sorted(motivos.items(), key=lambda kv: -kv[1])),
        "quedarian_vencidas": vencidas,
        "hallazgos": [h.a_dict() for h in hallazgos],
    }


def poner_fechas(
    db: Any,
    *,
    quien: str,
    solo_una: bool = False,
    hoy: Optional[date] = None,
    regla: str = "PN-53",
) -> dict:
    """Pone la fecha del libro a las glosas donde se encontró (o a una sola, con
    `solo_una`). Anota cada cambio en el registro de la glosa.

    Se vuelve a mirar cada glosa justo antes de escribir: si alguien le puso
    una fecha mientras tanto, no se pisa.
    """
    hoy = hoy or datetime.now(timezone.utc).date()
    del_libro = _del_libro(db)
    filas = glosas_sin_fecha(db).with_entities(*_COLUMNAS).all()
    halladas = [h for h in (buscar(g, del_libro, hoy) for g in filas) if h.fecha]
    pendientes = halladas[:1] if solo_una else halladas
    por_id = {h.glosa_id: h for h in pendientes}
    puestas: list[int] = []
    ids = sorted(por_id)
    for i in range(0, len(ids), 500):
        for g in db.query(GlosaRecord).filter(GlosaRecord.id.in_(ids[i : i + 500])).all():
            if g.fecha_recepcion is not None:
                continue  # alguien la puso mientras tanto: no se pisa
            h = por_id[g.id]
            dia = date.fromisoformat(h.fecha)
            # Como la guarda el importador: el día, a medianoche y sin zona.
            g.fecha_recepcion = datetime(dia.year, dia.month, dia.day)
            db.add(nota_de_la_fecha(g.id, h, quien=quien, regla=regla))
            puestas.append(g.id)
    db.commit()
    return {
        "puestas": len(puestas),
        "glosas": sorted(puestas),
        "quedan_por_poner": len(halladas) - len(puestas),
    }
