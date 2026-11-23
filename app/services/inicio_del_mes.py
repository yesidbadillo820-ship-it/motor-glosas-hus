"""Las cifras del mes para el Inicio: el embudo del dinero, las normas que más
se citan y el caso del mes, contado completo.

Lo pidió Yesid el 10-11-2026 con dos imágenes: «me gustaria que en el inicio
salga valores y datos asi» y «algo asi». Las imágenes son de ejemplo: sus
cifras no son del hospital. Aquí se arman las mismas tres piezas con lo que el
motor tiene guardado.

LA REGLA DE LA CASA (la de `plata_recuperada.py`): aquí no se estima nada.
Cada cifra sale de una tabla del motor y dice de cuál. Lo que el motor no
tiene sale «sin dato», con el motivo; nunca un número de relleno.

De dónde sale cada etapa del embudo. Lo propuso Claude y está pendiente de
que Yesid lo confirme (P-181 en docs/DECISIONES_DEL_AUDITOR.md):

  facturado    la Radicación de Cuentas del DGH (la que se carga en
               Pre-auditoría): las facturas con fecha de recibido en el mes.
  glosado      las glosas que llegaron en el mes, por su fecha de recepción
               (si no la tienen, el día en que entraron al motor), sin las
               devoluciones ni las anuladas.
  respondido   las respuestas radicadas en el mes el último día del plazo o
  a tiempo     antes: 15 días hábiles desde la recepción (PN-24), la misma
               fecha de Vencimientos. Sin fecha de recepción ni de radicación
               de la factura, con el VENCE guardado de Cartera.
  levantado    las mesas de conciliación cerradas en el mes: lo que la
               entidad levantó.
  sostenido    esas mismas mesas: lo que aceptó el hospital y lo ratificado,
               con lo que quedó sin decidir, que el acta firma ratificado.

Son las cifras del mes, no las de un mismo grupo de glosas: lo que se
concilia en noviembre son glosas de meses anteriores. Por eso cada porcentaje
se toma contra la etapa con la que se compara bien: lo glosado contra lo
facturado, lo respondido a tiempo contra lo glosado, y lo levantado y lo
sostenido contra lo que entró a esas mesas (suman el 100 %).

Los días son los de Bogotá. Una fecha de calendario (la de recepción, la de
vencimiento, la del recibido del DGH) se toma tal cual; un momento (cuándo se
radicó, cuándo se cerró la mesa) se pasa a la hora de Bogotá.
"""

from __future__ import annotations

from collections import Counter
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy import and_, func, or_
from sqlalchemy.orm import Session

from app.core.logging_utils import logger
from app.core.tz import TZ_BOGOTA, a_utc, ahora_bogota
from app.models.db import (
    MESA_CERRADA,
    AgendaConciliacionRecord,
    GlosaRecord,
    MesaConciliacionRecord,
    MesaLineaRecord,
    RadicacionCuentaRecord,
)
from app.services.acta_conciliacion_armar import clave_factura
from app.services.agenda_conciliaciones import _normal
from app.services.plata_recuperada import etiqueta_de_mes

# Las glosas que ya no tienen plata en discusión. La RATIFICADA sí la tiene:
# espera la mesa.
_SIN_DISCUSION = {"LEVANTADA", "ACEPTADA", "CONCILIADA", "ARCHIVADA", "ANULADA"}
# Las normas que se cuentan: leyes, decretos, resoluciones y circulares. Los
# artículos sueltos y las sentencias no (el artículo solo no dice de qué norma).
_TIPOS_DE_NORMA = {"ley": "Ley", "dec": "Decreto", "res": "Res.", "circ": "Circular"}
NORMAS_A_MOSTRAR = 5


# ── Fechas ──────────────────────────────────────────────────────────────


def mes_de(hoy: date) -> tuple[date, date]:
    """El primer día del mes de `hoy` y el primer día del mes siguiente."""
    inicio = hoy.replace(day=1)
    return inicio, (inicio + timedelta(days=32)).replace(day=1)


def _ventana(inicio: date, fin: date) -> tuple[datetime, datetime]:
    """Para la consulta: el mes con un día de margen a cada lado. Lo exacto
    se decide después, con el día de Bogotá de cada fila."""
    desde = datetime(inicio.year, inicio.month, inicio.day, tzinfo=timezone.utc)
    hasta = datetime(fin.year, fin.month, fin.day, tzinfo=timezone.utc)
    return desde - timedelta(days=1), hasta + timedelta(days=1)


def dia(valor: Any) -> Optional[date]:
    """El día de una fecha de calendario (recepción, vencimiento, recibido)."""
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    return None


def dia_bogota(valor: Any) -> Optional[date]:
    """El día en Bogotá de un momento (cuándo se radicó, cuándo se cerró)."""
    if isinstance(valor, datetime):
        return a_utc(valor).astimezone(TZ_BOGOTA).date()
    if isinstance(valor, date):
        return valor
    return None


def _en(d: Optional[date], inicio: date, fin: date) -> bool:
    return d is not None and inicio <= d < fin


def _pct(parte: float, todo: float) -> Optional[float]:
    return round(100.0 * parte / todo, 1) if todo else None


def _es_devolucion(codigo: Any) -> bool:
    """Una devolución se reconoce por su causal (DE…, la lista oficial de la Res.
    2284), como en la recepción desde PN-45. 23-11-2026 (P-227, PN-73; Yesid: «Como
    glosas, en todo»): la «S» de «DEVOLUCION S/N» en la hoja de glosas ya no la
    vuelve devolución; esas filas son glosas, y la «S» solo queda anotada."""
    from app.services.causales_devolucion import es_causal_de_devolucion

    return es_causal_de_devolucion(str(codigo or ""))


def _de_la_entidad(query, entidad: str, *columnas):
    """La misma regla del filtro de entidad de la barra de arriba (la de la
    bandeja): la entidad escrita aparece en el nombre."""
    if entidad.strip():
        patron = f"%{entidad.strip()}%"
        query = query.filter(or_(*(c.ilike(patron) for c in columnas)))
    return query


# ── El embudo ───────────────────────────────────────────────────────────


def _facturado(db: Session, entidad: str, inicio: date, fin: date) -> dict:
    R = RadicacionCuentaRecord
    fuente = "Radicación de Cuentas del DGH (Pre-auditoría), por la fecha de recibido"
    ultima = db.query(func.max(R.actualizado_en)).scalar()
    if ultima is None:
        return {
            "valor": None,
            "facturas": None,
            "fuente": fuente,
            "sin_dato": "Todavía no se ha cargado la Radicación de Cuentas del DGH "
            "(se carga en Pre-auditoría).",
        }
    desde, hasta = _ventana(inicio, fin)
    q = db.query(R.factura, R.valor, R.f_recibido).filter(
        R.f_recibido >= desde, R.f_recibido < hasta
    )
    filas = [
        f
        for f in _de_la_entidad(q, entidad, R.entidad).all()
        if _en(dia(f.f_recibido), inicio, fin)
    ]
    salida = {
        "valor": round(sum(float(f.valor or 0) for f in filas)),
        "facturas": len({clave_factura(f.factura) for f in filas if clave_factura(f.factura)}),
        "fuente": fuente,
        "ultima_carga": dia_bogota(ultima).isoformat(),
    }
    if not filas and dia_bogota(ultima) < inicio:
        salida["sin_dato"] = (
            "La Radicación de Cuentas del DGH no se ha cargado este mes: la última carga es del "
            + dia_bogota(ultima).strftime("%d/%m/%Y")
            + "."
        )
    return salida


def _glosas_del_mes(db: Session, entidad: str, inicio: date, fin: date) -> list:
    """Las glosas que llegaron en el mes (sin devoluciones ni anuladas)."""
    G = GlosaRecord
    desde, hasta = _ventana(inicio, fin)
    q = db.query(
        G.id,
        G.factura,
        G.eps,
        G.tercero_nombre,
        G.codigo_glosa,
        G.valor_objetado,
        G.valor_aceptado,
        G.estado,
        G.fecha_recepcion,
        G.fecha_radicacion_factura,
        G.creado_en,
        G.dictamen_generado_en,
        G.modelo_ia,
        G.radicado_en,
        G.decision_eps,
        G.fecha_decision_eps,
    ).filter(
        or_(
            and_(G.fecha_recepcion >= desde, G.fecha_recepcion < hasta),
            and_(G.fecha_recepcion.is_(None), G.creado_en >= desde, G.creado_en < hasta),
        )
    )
    filas = []
    for g in _de_la_entidad(q, entidad, G.eps, G.tercero_nombre).all():
        if _es_devolucion(g.codigo_glosa) or (g.estado or "").upper() == "ANULADA":
            continue
        llego = dia(g.fecha_recepcion) or dia_bogota(g.creado_en)
        if _en(llego, inicio, fin):
            filas.append(g)
    return filas


def _glosado(glosas: list) -> dict:
    facturas = {clave_factura(g.factura) for g in glosas if clave_factura(g.factura)}
    return {
        "valor": round(sum(float(g.valor_objetado or 0) for g in glosas)),
        "glosas": len(glosas),
        "facturas": len(facturas),
        "sin_fecha_de_recepcion": sum(1 for g in glosas if g.fecha_recepcion is None),
        "fuente": "Las glosas que llegaron en el mes, por su fecha de recepción (sin ella, el "
        "día en que entraron al motor), sin devoluciones ni anuladas: su valor objetado",
    }


def _respondido(db: Session, entidad: str, inicio: date, fin: date) -> dict:
    G = GlosaRecord
    desde, hasta = _ventana(inicio, fin)
    from app.services.vencimiento_dinamico import DIAS_HABILES_PARA_CONTESTAR, fecha_limite_de

    q = db.query(
        G.valor_objetado,
        G.radicado_en,
        G.fecha_recepcion,
        G.fecha_radicacion_factura,
        G.fecha_vencimiento,
        G.codigo_glosa,
    ).filter(G.radicado_en >= desde, G.radicado_en < hasta)
    a_tiempo = tarde = sin_vencimiento = 0
    valor_a_tiempo = valor_tarde = 0.0
    for g in _de_la_entidad(q, entidad, G.eps, G.tercero_nombre).all():
        radicada = dia_bogota(g.radicado_en)
        if not _en(radicada, inicio, fin) or _es_devolucion(g.codigo_glosa):
            continue
        # La misma fecha de Vencimientos (10-11-2026): el VENCE guardado de
        # Cartera casi nunca está, y no siempre es el del plazo del motor.
        vence = fecha_limite_de(g) or dia(g.fecha_vencimiento)
        if vence is None:
            sin_vencimiento += 1
        elif radicada <= vence:
            a_tiempo += 1
            valor_a_tiempo += float(g.valor_objetado or 0)
        else:
            tarde += 1
            valor_tarde += float(g.valor_objetado or 0)
    return {
        "valor": round(valor_a_tiempo),
        "glosas": a_tiempo,
        "tarde": {"glosas": tarde, "valor": round(valor_tarde)},
        "sin_vencimiento": sin_vencimiento,
        "fuente": "Las respuestas radicadas en el mes el último día del plazo o antes "
        f"({DIAS_HABILES_PARA_CONTESTAR} días hábiles desde la recepción): su valor objetado",
    }


def _conciliado(db: Session, entidad: str, inicio: date, fin: date) -> dict:
    M, L = MesaConciliacionRecord, MesaLineaRecord
    desde, hasta = _ventana(inicio, fin)
    q = db.query(M.id, M.cerrado_en).filter(
        M.estado == MESA_CERRADA,
        M.eliminada_en.is_(None),
        M.cerrado_en >= desde,
        M.cerrado_en < hasta,
    )
    mesas = [
        m.id
        for m in _de_la_entidad(q, entidad, M.razon_social).all()
        if _en(dia_bogota(m.cerrado_en), inicio, fin)
    ]
    lineas = db.query(L).filter(L.mesa_id.in_(mesas)).all() if mesas else []
    por_conciliar = sum(x.por_conciliar for x in lineas)
    levantado = sum(x.levanta_entidad or 0 for x in lineas)
    aceptado = sum(x.acepta_ips or 0 for x in lineas)
    # Lo que nadie decidió el acta lo firma ratificado (la fórmula del modelo).
    ratificado = sum(x.ratificado or 0 for x in lineas) + sum(max(x.pendiente, 0) for x in lineas)
    return {
        "mesas": len(mesas),
        "por_conciliar": round(por_conciliar),
        "levantado": round(levantado),
        "aceptado": round(aceptado),
        "ratificado": round(ratificado),
        "fuente": "Las mesas de conciliación cerradas en el mes",
    }


def _ratificadas_sin_mesa(db: Session, entidad: str, hoy: date) -> dict:
    """Las ratificadas que esperan mesa y no tienen una agendada de hoy en
    adelante. La entidad se cruza con la regla del filtro de arriba: el nombre
    de la mesa del calendario aparece en el de la entidad de la glosa."""
    G, A = GlosaRecord, AgendaConciliacionRecord
    q = db.query(
        G.eps, G.tercero_nombre, G.valor_objetado, G.valor_aceptado, G.fecha_vencimiento
    ).filter(func.upper(G.estado) == "RATIFICADA")
    ratificadas = _de_la_entidad(q, entidad, G.eps, G.tercero_nombre).all()
    agendadas = {
        _normal(a.entidad)
        for a in db.query(A.entidad).filter(
            A.fecha >= hoy.isoformat(),
            A.eliminada_en.is_(None),
            A.estado.in_(("PROGRAMADA", "REPROGRAMADA")),
        )
        if _normal(a.entidad)
    }

    def tiene_mesa(g) -> bool:
        nombre = _normal(g.eps) + " | " + _normal(g.tercero_nombre)
        return any(n in nombre for n in agendadas)

    sin_mesa = [g for g in ratificadas if not tiene_mesa(g)]
    vencen = sorted(d for d in (dia(g.fecha_vencimiento) for g in sin_mesa) if d is not None)
    proxima = next((d for d in vencen if d >= hoy), None)
    return {
        "glosas": len(sin_mesa),
        "valor": round(
            sum(
                max(float(g.valor_objetado or 0) - float(g.valor_aceptado or 0), 0)
                for g in sin_mesa
            )
        ),
        "proxima_vence": proxima.isoformat() if proxima else None,
        "vencidas": sum(1 for d in vencen if d < hoy),
        "fuente": "Las glosas RATIFICADAS sin mesa en el calendario de hoy en adelante",
    }


def embudo(db: Session, entidad: str, hoy: date) -> dict:
    inicio, fin = mes_de(hoy)
    glosas = _glosas_del_mes(db, entidad, inicio, fin)
    facturado = _facturado(db, entidad, inicio, fin)
    glosado = _glosado(glosas)
    respondido = _respondido(db, entidad, inicio, fin)
    conciliado = _conciliado(db, entidad, inicio, fin)
    sostenido = conciliado["aceptado"] + conciliado["ratificado"]
    return {
        "facturado": facturado,
        "glosado": dict(glosado, pct_del_facturado=_pct(glosado["valor"], facturado["valor"] or 0)),
        "respondido": dict(respondido, pct_del_glosado=_pct(respondido["valor"], glosado["valor"])),
        "levantado": {
            "valor": conciliado["levantado"],
            "mesas": conciliado["mesas"],
            "pct_de_lo_conciliado": _pct(conciliado["levantado"], conciliado["por_conciliar"]),
            "fuente": conciliado["fuente"] + ": lo que la entidad levantó",
        },
        "sostenido": {
            "valor": sostenido,
            "aceptado": conciliado["aceptado"],
            "ratificado": conciliado["ratificado"],
            "mesas": conciliado["mesas"],
            "pct_de_lo_conciliado": _pct(sostenido, conciliado["por_conciliar"]),
            "fuente": conciliado["fuente"]
            + ": lo que aceptó el hospital y lo ratificado (con lo que quedó sin decidir)",
        },
        "por_conciliar": conciliado["por_conciliar"],
        "ratificadas_sin_mesa": _ratificadas_sin_mesa(db, entidad, hoy),
    }


# ── Las normas que más se citan ─────────────────────────────────────────


def _catalogo_de_normas() -> dict[tuple[str, str], dict]:
    """(tipo, número) → año y materia, del catálogo de la Consulta Normativa.

    Lo que no esté ahí se muestra con su número, sin año. El escrito se lee sin
    el año (`extraer_normas`), así que si el catálogo tiene dos normas con el
    mismo número (la Resolución 1885 de 2018 y la de 2024) tampoco se pone año:
    no se adivina cuál de las dos citó el escrito."""
    from app.services import normativa_completa as nc

    vistas: dict[tuple[str, str], list[dict]] = {}
    for tipo, tabla in (
        ("ley", nc.LEYES),
        ("dec", nc.DECRETOS),
        ("res", nc.RESOLUCIONES),
        ("circ", nc.CIRCULARES),
    ):
        for clave, datos in tabla.items():
            partes = clave.split()
            if len(partes) >= 4 and partes[-2] == "DE" and partes[-3].isdigit():
                numero = partes[-3].lstrip("0") or "0"
                vistas.setdefault((tipo, numero), []).append(
                    {"anio": partes[-1], "materia": str(datos.get("ambito") or "")}
                )
    return {llave: datos[0] for llave, datos in vistas.items() if len(datos) == 1}


def _nombre_de_norma(tipo: str, numero: str, catalogo: dict) -> tuple[str, str]:
    datos = catalogo.get((tipo, numero.lstrip("0") or "0"))
    nombre = _TIPOS_DE_NORMA[tipo] + " " + numero + ("/" + datos["anio"] if datos else "")
    materia = (datos or {}).get("materia", "")
    return nombre, materia.split(" — ")[0].strip()[:60]


def normas_mas_citadas(
    db: Session, entidad: str, hoy: date, limite: int = NORMAS_A_MOSTRAR
) -> dict:
    """Las normas que más aparecen en los escritos del mes: en cuántos
    escritos sale cada una (un escrito que la cita tres veces cuenta una)."""
    from app.services.aprendizaje_diff import extraer_normas

    G = GlosaRecord
    inicio, fin = mes_de(hoy)
    desde, hasta = _ventana(inicio, fin)
    q = db.query(G.dictamen, G.dictamen_generado_en).filter(
        G.dictamen_generado_en >= desde,
        G.dictamen_generado_en < hasta,
        G.dictamen.isnot(None),
    )
    cuenta: Counter = Counter()
    escritos = 0
    for g in _de_la_entidad(q, entidad, G.eps, G.tercero_nombre).yield_per(200):
        if (
            not _en(dia_bogota(g.dictamen_generado_en), inicio, fin)
            or not (g.dictamen or "").strip()
        ):
            continue
        escritos += 1
        for norma in extraer_normas(g.dictamen):
            tipo, _, numero = norma.partition(":")
            if tipo in _TIPOS_DE_NORMA:
                cuenta[(tipo, numero.lstrip("0") or "0")] += 1
    catalogo = _catalogo_de_normas() if cuenta else {}
    normas = []
    for (tipo, numero), veces in cuenta.most_common(limite):
        nombre, materia = _nombre_de_norma(tipo, numero, catalogo)
        normas.append({"norma": nombre, "materia": materia, "escritos": veces})
    return {
        "escritos": escritos,
        "normas": normas,
        "fuente": "Los escritos de respuesta hechos en el mes: en cuántos sale cada norma",
    }


# ── El caso del mes ─────────────────────────────────────────────────────


def _en_discusion(g) -> float:
    return max(float(g.valor_objetado or 0) - float(g.valor_aceptado or 0), 0.0)


def _la_mesa_de(db: Session, g) -> Optional[dict]:
    """La mesa de conciliación donde está la glosa (por su número o por la
    factura y el código), o la próxima agendada para su entidad."""
    L, M = MesaLineaRecord, MesaConciliacionRecord
    filtro = L.glosa_id == g.id
    clave = clave_factura(g.factura)
    if clave and g.codigo_glosa:
        filtro = or_(filtro, and_(L.factura_clave == clave, L.cod_glosa == g.codigo_glosa))
    fila = (
        db.query(L, M)
        .join(M, M.id == L.mesa_id)
        .filter(filtro, M.eliminada_en.is_(None))
        .order_by(M.id.desc())
        .first()
    )
    if fila is not None:
        linea, mesa = fila
        cuando = dia(mesa.fecha_conciliacion) or dia_bogota(mesa.creado_en)
        decision = None
        if mesa.estado == MESA_CERRADA:
            if (linea.levanta_entidad or 0) > 0:
                decision = "Levantada"
            elif (linea.acepta_ips or 0) > 0:
                decision = "Aceptada"
            else:
                decision = "Ratificada"
        return {
            "fecha": cuando.isoformat() if cuando else None,
            "acta": mesa.numero_acta or str(mesa.id),
            "cerrada": mesa.estado == MESA_CERRADA,
            "cerrada_en": dia_bogota(mesa.cerrado_en).isoformat() if mesa.cerrado_en else None,
            "decision": decision,
        }
    return None


def caso_del_mes(db: Session, entidad: str, hoy: date) -> dict:
    """La glosa con más plata en discusión entre las que llegaron en el mes,
    con cada paso que ha dado. Lo que no ha pasado sale sin fecha."""
    from app.services.nota_del_pie import sin_ia
    from app.services.vencimiento_dinamico import dias_restantes_hoy

    inicio, fin = mes_de(hoy)
    abiertas = [
        g
        for g in _glosas_del_mes(db, entidad, inicio, fin)
        if (g.estado or "").upper() not in _SIN_DISCUSION and _en_discusion(g) > 0
    ]
    if not abiertas:
        return {
            "hay": False,
            "motivo": "Este mes no ha llegado ninguna glosa con plata en discusión.",
        }
    g = min(
        abiertas,
        key=lambda x: (-_en_discusion(x), dia(x.fecha_recepcion) or date.max, x.id),
    )
    llego = dia(g.fecha_recepcion) or dia_bogota(g.creado_en)
    escrito = dia_bogota(g.dictamen_generado_en)
    radicada = dia_bogota(g.radicado_en)
    mesa = _la_mesa_de(db, g)
    decision = (g.decision_eps or "").strip().upper()
    if decision in ("LEVANTADA", "RATIFICADA", "ACEPTADA"):
        fin_nombre, fin_fecha = decision.capitalize(), dia_bogota(g.fecha_decision_eps)
    elif mesa and mesa["decision"]:
        fin_nombre, fin_fecha = mesa["decision"], mesa["cerrada_en"]
    else:
        fin_nombre, fin_fecha = "Levantada", None
    pasos = [
        {"paso": "Llegó", "fecha": llego.isoformat() if llego else None},
        {
            "paso": "Escrito sin IA" if escrito and sin_ia(g.modelo_ia) else "Análisis IA",
            "fecha": escrito.isoformat() if escrito else None,
        },
        {"paso": "Radicada", "fecha": radicada.isoformat() if radicada else None},
        {"paso": "Mesa", "fecha": (mesa or {}).get("fecha")},
        {
            "paso": fin_nombre,
            "fecha": fin_fecha.isoformat() if isinstance(fin_fecha, date) else fin_fecha,
        },
    ]
    plazo = None
    if radicada is None:
        plazo = dias_restantes_hoy(g.fecha_recepcion or g.fecha_radicacion_factura, hoy)
    return {
        "hay": True,
        "glosa_id": g.id,
        "factura": g.factura,
        "codigo": g.codigo_glosa,
        "entidad": (g.tercero_nombre or g.eps or "").strip(),
        "en_discusion": round(_en_discusion(g)),
        "plazo_dias_habiles": plazo,
        "radicada": radicada.isoformat() if radicada else None,
        "acta": (mesa or {}).get("acta"),
        "pasos": pasos,
        "fuente": "La glosa con más plata en discusión entre las que llegaron en el mes",
    }


# ── Todo junto ──────────────────────────────────────────────────────────


def cifras_del_mes(db: Session, entidad: str = "", hoy: Optional[date] = None) -> dict:
    """Las tres piezas del Inicio. Si una falla, las otras salen igual y la
    que falló dice que no se pudo calcular."""
    ahora = ahora_bogota()
    hoy = hoy or ahora.date()
    inicio, _ = mes_de(hoy)
    salida: dict[str, Any] = {
        "mes": inicio.strftime("%Y-%m"),
        "etiqueta": etiqueta_de_mes(inicio.strftime("%Y-%m")),
        "entidad": entidad.strip(),
        "calculado_en": ahora.isoformat(timespec="minutes"),
    }
    for nombre, pieza in (
        ("embudo", embudo),
        ("normas", normas_mas_citadas),
        ("caso", caso_del_mes),
    ):
        try:
            salida[nombre] = pieza(db, entidad, hoy)
        except Exception as e:  # noqa: BLE001 — una pieza caída no tumba el Inicio
            logger.warning(f"[INICIO DEL MES] {nombre}: {e}", exc_info=True)
            salida[nombre] = {
                "error": "No se pudo calcular. El detalle quedó en el registro del motor."
            }
    return salida
