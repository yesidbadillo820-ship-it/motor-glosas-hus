"""La factura de la glosa, sacada del concepto del DGH que nombra su texto (19-11-2026, PN-61).

POR QUÉ EXISTE. Al buscarles la fecha de recepción (PN-53, PN-60), 2.896 glosas
no tenían número de factura, y sin él no hay con qué buscarla. Una revisión de
solo lectura en el PC mostró que el texto pegado de 2.840 trae, en su segunda
columna, un número de 7 cifras, y que en 2.206 ese número es el número interno
(Oid) de un concepto del DGH que el motor ya tiene guardado: de una sola
factura, con el mismo código de glosa y con su glosa del libro fechada. Yesid
escogió «Sí, con ensayo y piloto».

CUÁNDO SE PONE (no se adivina):
  1. La segunda columna del texto es un número (de 5 a 12 cifras), y es el Oid
     de un concepto del DGH guardado en el motor.
  2. Ese concepto es de una sola factura, y la factura tiene número.
  3. El concepto tiene el mismo código de glosa que la primera columna del texto.
  Entonces la glosa recibe esa factura. Si además no tiene fecha de recepción,
  recibe la de la glosa del libro de ese concepto, salvo que sea posterior al
  escrito o futura (la factura sí se pone).

QUÉ CAMBIA. Solo `factura` y, si faltaba, `fecha_recepcion`. Cada cambio queda en
«Auditoría», con el concepto y la glosa del libro de donde salió. No se toca el
escrito, el estado ni la plata.

Lo corre `tools/factura_del_concepto_dgh.py` en el PC del motor: sin opciones
solo lee.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from datetime import date, datetime, timezone
from typing import Any, Iterable, Optional

from app.models.db import AuditLogRecord, ConceptoGlosaRecord, GlosaRecord
from app.services import fecha_de_recepcion_del_libro as _fechas

ACCION = "FACTURA_DEL_CONCEPTO_DGH"
REGLA = "PN-61"
POR_EL_CONCEPTO = "por el concepto del DGH"

SIN_NUMERO = "El texto no trae en su segunda columna el número del concepto del DGH."
SIN_CONCEPTO = "Ningún concepto del DGH guardado en el motor tiene ese número ({numero})."
VARIAS_FACTURAS = "El número {numero} es de conceptos de varias facturas: {facturas}."
OTRO_CODIGO = (
    "El concepto {numero} del DGH tiene otro código de glosa ({del_concepto}); el texto "
    "dice {del_texto}."
)
FECHA_DESPUES_DEL_ESCRITO = (
    "La fecha de la glosa del libro ({fecha}) es posterior al escrito ({escrito}): no se puso."
)
FECHA_FUTURA = "La fecha de la glosa del libro ({fecha}) es posterior a hoy: no se puso."
LIBRO_SIN_FECHA = "La glosa del libro de ese concepto no tiene fecha de recepción."

MOTIVOS = {
    "SIN_NUMERO": "el texto no trae el número del concepto del DGH",
    "SIN_CONCEPTO": "ningún concepto del DGH guardado tiene ese número",
    "VARIAS_FACTURAS": "ese número es de conceptos de varias facturas",
    "OTRO_CODIGO": "el concepto del DGH tiene otro código de glosa",
}

_BLOQUE = 400


@dataclass
class Hallazgo:
    glosa_id: int
    eps: str
    codigo: str  # el de la primera columna del texto
    valor_objetado: float
    escrito: str  # AAAA-MM-DD, o vacío
    numero: str = ""  # el Oid que nombra el texto
    factura: Optional[str] = None  # la que se le pone
    de_la_glosa: Optional[int] = None  # la glosa del libro del concepto
    fecha: Optional[str] = None  # la fecha que se le pone (si le faltaba y sirve)
    ya_tenia_fecha: bool = False
    sin_fecha_porque: str = ""  # por qué no se le pone la fecha
    motivo: str = ""  # por qué no se le pone la factura
    tipo_motivo: str = ""

    def a_dict(self) -> dict:
        return asdict(self)


def _celdas(texto: Any) -> list[str]:
    return [c.strip() for c in str(texto or "").split("\t")]


def numero_del_concepto(texto: Any) -> Optional[str]:
    """El número de la segunda columna del texto pegado, si es solo cifras."""
    celdas = _celdas(texto)
    if len(celdas) >= 2 and re.fullmatch(r"\d{5,12}", celdas[1]):
        return celdas[1]
    return None


def codigo_de_la_fila(texto: Any) -> str:
    """El código de glosa de la primera columna (TA0201, SO4201…), limpio."""
    celdas = _celdas(texto)
    return re.sub(r"[^A-Z0-9]", "", celdas[0].upper())[:6] if celdas else ""


def _formas(numero: str) -> set[str]:
    return {numero, str(int(numero))}


def _en_bloques(valores: Iterable, consulta) -> list:
    lista = sorted(valores)
    filas: list = []
    for i in range(0, len(lista), _BLOQUE):
        filas.extend(consulta(lista[i : i + _BLOQUE]))
    return filas


_COLUMNAS = (
    GlosaRecord.id,
    GlosaRecord.factura,
    GlosaRecord.eps,
    GlosaRecord.valor_objetado,
    GlosaRecord.texto_glosa_original,
    GlosaRecord.fecha_recepcion,
    GlosaRecord.dictamen_generado_en,
    GlosaRecord.creado_en,
)


def glosas_sin_factura(db: Any) -> list:
    """Las glosas en juego sin fecha de recepción y sin número de factura (las de
    P-233). Una consulta; el «sin número» se mira aquí, porque la factura se guarda
    vacía, «N/A» o con espacios."""
    filas = _fechas.glosas_sin_fecha(db).with_entities(*_COLUMNAS).all()
    return [g for g in filas if not _fechas._tiene_factura(g.factura)]


def _conceptos(db: Any, numeros: set[str]) -> dict[str, list]:
    claves: set[str] = set()
    for n in numeros:
        claves |= _formas(n)
    C = ConceptoGlosaRecord
    filas = _en_bloques(
        claves,
        lambda t: (
            db.query(C.oid_dgh, C.factura, C.glosa_id, C.codigo_glosa)
            .filter(C.oid_dgh.in_(t))
            .all()
        ),
    )
    por_numero: dict[str, list] = {}
    for c in filas:
        por_numero.setdefault(str(c.oid_dgh), []).append(c)
    return por_numero


def _glosas_del_libro(db: Any, ids: set[int]) -> dict[int, Any]:
    from app.services import bandeja_glosas

    G = GlosaRecord
    en_juego = {
        r[0]
        for r in _en_bloques(
            ids,
            lambda t: db.query(G.id).filter(G.id.in_(t)).filter(bandeja_glosas.en_juego()).all(),
        )
    }
    return {
        r.id: (r.fecha_recepcion, r.id in en_juego)
        for r in _en_bloques(
            ids, lambda t: db.query(G.id, G.fecha_recepcion).filter(G.id.in_(t)).all()
        )
    }


def buscar(g: Any, conceptos: dict[str, list], libro: dict[int, Any], hoy: date) -> Hallazgo:
    """La factura (y la fecha) del concepto del DGH para UNA glosa. No cambia nada."""
    escrito = _fechas._dia_del_momento(
        getattr(g, "dictamen_generado_en", None) or getattr(g, "creado_en", None)
    )
    h = Hallazgo(
        glosa_id=g.id,
        eps=g.eps or "",
        codigo=codigo_de_la_fila(g.texto_glosa_original),
        valor_objetado=float(g.valor_objetado or 0.0),
        escrito=escrito.isoformat() if escrito else "",
        ya_tenia_fecha=getattr(g, "fecha_recepcion", None) is not None,
    )
    numero = numero_del_concepto(g.texto_glosa_original)
    if not numero:
        h.motivo, h.tipo_motivo = SIN_NUMERO, "SIN_NUMERO"
        return h
    h.numero = numero
    candidatos = []
    for forma in _formas(numero):
        candidatos.extend(conceptos.get(forma, []))
    candidatos = [c for c in candidatos if _fechas._tiene_factura(c.factura)]
    if not candidatos:
        h.motivo, h.tipo_motivo = SIN_CONCEPTO.format(numero=numero), "SIN_CONCEPTO"
        return h
    facturas = sorted({_fechas._canonica(c.factura) for c in candidatos})
    if len(facturas) > 1:
        h.motivo = VARIAS_FACTURAS.format(numero=numero, facturas=", ".join(facturas))
        h.tipo_motivo = "VARIAS_FACTURAS"
        return h
    del_codigo = [c for c in candidatos if _fechas._codigo(c.codigo_glosa) == h.codigo]
    if not h.codigo or not del_codigo:
        h.motivo = OTRO_CODIGO.format(
            numero=numero,
            del_concepto=", ".join(sorted({str(c.codigo_glosa or "") for c in candidatos})),
            del_texto=h.codigo or "(sin código)",
        )
        h.tipo_motivo = "OTRO_CODIGO"
        return h

    h.factura = facturas[0]
    h.de_la_glosa = min(c.glosa_id for c in del_codigo)
    if h.ya_tenia_fecha:
        return h
    fecha = _fechas._dia_de_calendario((libro.get(h.de_la_glosa) or (None, False))[0])
    if fecha is None:
        h.sin_fecha_porque = LIBRO_SIN_FECHA
    elif fecha > hoy:
        h.sin_fecha_porque = FECHA_FUTURA.format(fecha=fecha.isoformat())
    elif escrito and fecha > escrito:
        h.sin_fecha_porque = FECHA_DESPUES_DEL_ESCRITO.format(
            fecha=fecha.isoformat(), escrito=escrito.isoformat()
        )
    else:
        h.fecha = fecha.isoformat()
    return h


def _todo(db: Any, hoy: date) -> tuple[list[Hallazgo], dict[int, Any]]:
    filas = glosas_sin_factura(db)
    numeros = {n for n in (numero_del_concepto(g.texto_glosa_original) for g in filas) if n}
    conceptos = _conceptos(db, numeros)
    padres = {c.glosa_id for cs in conceptos.values() for c in cs}
    libro = _glosas_del_libro(db, padres)
    return [buscar(g, conceptos, libro, hoy) for g in filas], libro


def diagnostico(db: Any, hoy: Optional[date] = None) -> dict:
    """Cuántas reciben factura (y fecha), y por qué no las demás. Solo lee."""
    hoy = hoy or datetime.now(timezone.utc).date()
    hallazgos, libro = _todo(db, hoy)
    con_factura = [h for h in hallazgos if h.factura]
    motivos: dict[str, int] = {}
    for h in hallazgos:
        if not h.factura:
            clave = MOTIVOS.get(h.tipo_motivo, h.tipo_motivo)
            motivos[clave] = motivos.get(clave, 0) + 1
    return {
        "sin_factura": len(hallazgos),
        "valor_sin_factura": round(sum(h.valor_objetado for h in hallazgos), 2),
        "con_factura": len(con_factura),
        "valor_con_factura": round(sum(h.valor_objetado for h in con_factura), 2),
        "con_fecha": sum(1 for h in con_factura if h.fecha),
        "sin_fecha_aunque_factura": sum(
            1 for h in con_factura if not h.fecha and not h.ya_tenia_fecha
        ),
        # La glosa del libro de ese concepto sigue en juego: la misma glosa puede
        # estar dos veces (la del libro y la contestada aparte). Se cuenta para verlo.
        "libro_en_juego": sum(
            1 for h in con_factura if (libro.get(h.de_la_glosa) or (None, False))[1]
        ),
        "no_encontradas": len(hallazgos) - len(con_factura),
        "por_motivo": dict(sorted(motivos.items(), key=lambda kv: -kv[1])),
        "hallazgos": [h.a_dict() for h in hallazgos],
    }


def _nota(glosa_id: int, campo: str, valor: str, detalle: str, quien: str) -> AuditLogRecord:
    return AuditLogRecord(
        usuario_email=(quien or "")[:200] or None,
        accion=ACCION if campo == "factura" else _fechas.ACCION,
        tabla="glosas",
        registro_id=glosa_id,
        campo=campo,
        valor_anterior="",
        valor_nuevo=valor,
        detalle=detalle,
    )


def poner_facturas(
    db: Any, *, quien: str, solo_una: bool = False, hoy: Optional[date] = None
) -> dict:
    """Pone la factura del concepto (y la fecha, si faltaba y sirve) a las glosas
    donde se encontró, o a una sola con `solo_una`. Anota cada cambio.

    Se vuelve a mirar cada glosa justo antes de escribir: si alguien le puso una
    factura mientras tanto, no se pisa; la fecha, tampoco.
    """
    hoy = hoy or datetime.now(timezone.utc).date()
    hallazgos, _ = _todo(db, hoy)
    halladas = [h for h in hallazgos if h.factura]
    pendientes = halladas[:1] if solo_una else halladas
    por_id = {h.glosa_id: h for h in pendientes}
    puestas: list[int] = []
    fechas = 0
    ids = sorted(por_id)
    for i in range(0, len(ids), 500):
        for g in db.query(GlosaRecord).filter(GlosaRecord.id.in_(ids[i : i + 500])).all():
            if _fechas._tiene_factura(g.factura):
                continue  # alguien la puso mientras tanto: no se pisa
            h = por_id[g.id]
            g.factura = h.factura
            db.add(
                _nota(
                    g.id,
                    "factura",
                    h.factura,
                    f"Tomada del concepto {h.numero} del DGH, que el texto de la glosa nombra en "
                    f"su segunda columna, con el mismo código de glosa; es de la glosa "
                    f"GL-{h.de_la_glosa} del libro ({REGLA}).",
                    quien,
                )
            )
            if h.fecha and g.fecha_recepcion is None:
                dia = date.fromisoformat(h.fecha)
                # Como la guarda el importador: el día, a medianoche y sin zona.
                g.fecha_recepcion = datetime(dia.year, dia.month, dia.day)
                db.add(
                    _nota(
                        g.id,
                        "fecha_recepcion",
                        h.fecha,
                        f"Tomada del libro de recepción, {POR_EL_CONCEPTO}: la glosa "
                        f"GL-{h.de_la_glosa} entró por ese libro con esa fecha ({REGLA}).",
                        quien,
                    )
                )
                fechas += 1
            puestas.append(g.id)
    db.commit()
    return {
        "puestas": len(puestas),
        "fechas": fechas,
        "glosas": sorted(puestas),
        "quedan_por_poner": len(halladas) - len(puestas),
    }
