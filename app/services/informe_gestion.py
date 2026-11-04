"""El informe de gestión de la página nueva (29-10-2026).

Es la pantalla «Informes» de `/v2`, con la forma de su maqueta de Stitch
(`docs/diseno_stitch_2026-10-29/informes_motor_de_glosas_ia/`). Plan:
`docs/PLAN_NUEVO_ESQUEMA_PAGINA.md`, etapa 4.

Cada cifra sale de un campo de la glosa (`historial`), y la pantalla dice de
cuál (mandamiento 10). Lo que el motor no guarda no se pinta. De la maqueta
quedaron por fuera:
- «escritos no listo corregidos»: el motor guarda el último veredicto, no la
  historia de los veredictos;
- la especialidad y el registro de cada auditor: el motor no los tiene.

Las reglas son las mismas de la bandeja y de Inicio (`bandeja_glosas`), para
que las pantallas no digan cosas distintas:
- quién ve qué: el gestor, lo suyo; coordinación y el VIEWER, todo
  (`_de_quien`);
- las duplicadas ocultas no cuentan (`_NO_OCULTA_POR_DUPLICADA`);
- lo recuperado es `valor_recuperado` y lo aceptado, `valor_aceptado`. El
  informe ejecutivo mensual (`/informes/ejecutivo-mensual`) usa otra cuenta,
  glosado menos aceptado, y por eso sus cifras no son las mismas.

La fecha del período es la de llegada de la glosa (`fecha_recepcion`). Si no
la tiene, cuenta cuándo se cargó al motor (`creado_en`).

Una glosa está CONTESTADA si su estado o su flujo dice que se respondió
(`_CONTESTADAS`) o si alguien la marcó radicada (`radicado_en`). La fecha de
la respuesta es `radicado_en`. Sin esa fecha, la glosa cuenta como contestada
pero no entra en los días ni en «a tiempo».

«A tiempo» usa la misma cuenta de Vencimientos: los días hábiles desde la
recepción de la glosa (o, sin ella, desde la radicación de la factura) hasta
la respuesta, con los festivos (`vencimiento_dinamico`). Cuántos días tiene el
plazo no lo decide esto (P-95).

Una sola consulta trae las glosas del período y el resto se cuenta en Python,
para que sirva igual en SQLite y en PostgreSQL.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, time, timedelta
from typing import Any, Optional

from sqlalchemy import and_, func, or_
from sqlalchemy.orm import Session

from app.models.db import GlosaRecord, UsuarioRecord
from app.services import bandeja_glosas as bandeja

#: Los estados de una glosa que ya se contestó. Son los cerrados de «Mi día»
#: (`mi_dia.ESTADOS_CERRADOS` y `WORKFLOW_CERRADOS`) sin ANULADA ni
#: ARCHIVADA: esas se quitaron, no se contestaron.
_CONTESTADAS = frozenset({"RESPONDIDA", "LEVANTADA", "ACEPTADA", "RATIFICADA", "CONCILIADA"})

#: Con un período de más de esto, la línea de tiempo va por meses.
_DIAS_PARA_IR_POR_MESES = 120

TOPE_ENTIDADES = 8

#: Los estados que se pueden escoger en el filtro. No es «abiertas» como en la
#: bandeja: una glosa radicada sigue abierta allá mientras la entidad decide
#: («Marcar radicada» deja el flujo en RADICADA, que es también el que trae
#: toda glosa nueva), pero aquí ya está contestada.
ESTADOS_DEL_FILTRO = ("sin_contestar", "contestadas", "ratificadas")

#: Las que se quitaron: no cuentan como «sin contestar».
_QUITADAS = ("ANULADA", "ARCHIVADA")

_MESES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")


def _a_fecha(v: Any) -> Optional[date]:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    return None


def nombre_de_la_familia(familia: str) -> str:
    """«TA» → «Tarifas», con el nombre del catálogo de la Res. 2284 de 2023."""
    if not familia:
        return "Sin código"
    from app.services.catalogo_glosas import obtener_concepto

    nombre = (obtener_concepto(familia) or "").split(" — ")[0].strip()
    return nombre.capitalize() if nombre else familia


def _familia(codigo: Optional[str]) -> str:
    from app.services.catalogo_glosas import pertenece_a_tipo

    return pertenece_a_tipo(str(codigo or ""))


def _contestada(estado: Optional[str], flujo: Optional[str], radicado_en: Any) -> bool:
    return (
        (estado or "").strip().upper() in _CONTESTADAS
        or (flujo or "").strip().upper() in _CONTESTADAS
        or radicado_en is not None
    )


def _respuesta(base: Optional[date], respondida: Optional[date]) -> tuple[Optional[int], bool]:
    """(días hábiles que tardó, si fue a tiempo). Sin las dos fechas, (None, False).

    A tiempo es hasta el último día del plazo, incluido (0 días restantes): la
    cuenta de Vencimientos, que marca VENCIDA por debajo de 0 (04-11-2026, antes
    el último día contaba como fuera de tiempo)."""
    from app.services.vencimiento_dinamico import dias_habiles_entre, dias_restantes_hoy

    if base is None or respondida is None:
        return None, False
    restantes = dias_restantes_hoy(base, respondida)
    return dias_habiles_entre(base, respondida), restantes is not None and restantes >= 0


def _llegada():
    return func.coalesce(GlosaRecord.fecha_recepcion, GlosaRecord.creado_en)


def _consulta(
    db: Session,
    usuario: UsuarioRecord,
    *,
    desde: Optional[date],
    hasta: Optional[date],
    entidad: str,
    gestor: str,
    familia: str,
    estado: str,
):
    from app.repositories.glosa_repository import _NO_OCULTA_POR_DUPLICADA

    q = db.query(GlosaRecord).filter(_NO_OCULTA_POR_DUPLICADA)
    q, alcance = bandeja._de_quien(db, usuario, q, "todas")
    q = bandeja._de_la_entidad(q, entidad or "")
    if desde:
        q = q.filter(_llegada() >= datetime.combine(desde, time.min))
    if hasta:
        q = q.filter(_llegada() < datetime.combine(hasta + timedelta(days=1), time.min))
    if gestor.strip() and bandeja.es_coordinacion(usuario):
        g = gestor.strip().lower()
        q = q.filter(
            or_(
                func.lower(func.trim(GlosaRecord.auditor_email)) == g,
                func.lower(func.trim(GlosaRecord.gestor_nombre)) == g,
            )
        )
    if familia.strip():
        q = q.filter(
            func.upper(func.trim(GlosaRecord.codigo_glosa)).like(familia.strip().upper()[:2] + "%")
        )
    est = estado.strip().lower()
    if est == "ratificadas":
        q = q.filter(func.upper(GlosaRecord.estado) == "RATIFICADA")
    elif est == "contestadas":
        q = q.filter(_es_contestada())
    elif est == "sin_contestar":
        quitada = and_(
            GlosaRecord.estado.isnot(None), func.upper(GlosaRecord.estado).in_(_QUITADAS)
        )
        q = q.filter(~_es_contestada(), ~quitada)
    return q, alcance


def _es_contestada():
    """`_contestada` escrita como condición de la consulta. Cada lado exige que
    el campo tenga valor: en SQL, «vacío IN (…)» no es ni sí ni no, y con el
    NOT de «sin contestar» la glosa se perdía (como en `bandeja._cerrada`)."""
    lista = sorted(_CONTESTADAS)
    return or_(
        and_(GlosaRecord.estado.isnot(None), func.upper(GlosaRecord.estado).in_(lista)),
        and_(
            GlosaRecord.workflow_state.isnot(None),
            func.upper(GlosaRecord.workflow_state).in_(lista),
        ),
        GlosaRecord.radicado_en.isnot(None),
    )


_COLUMNAS = (
    GlosaRecord.id,
    GlosaRecord.factura,
    GlosaRecord.eps,
    GlosaRecord.tercero_nombre,
    GlosaRecord.eps_codigo,
    GlosaRecord.codigo_glosa,
    GlosaRecord.valor_objetado,
    GlosaRecord.valor_aceptado,
    GlosaRecord.valor_recuperado,
    GlosaRecord.estado,
    GlosaRecord.workflow_state,
    GlosaRecord.fecha_recepcion,
    GlosaRecord.fecha_radicacion_factura,
    GlosaRecord.creado_en,
    GlosaRecord.radicado_en,
    GlosaRecord.auditor_email,
    GlosaRecord.gestor_nombre,
    GlosaRecord.veredicto_radicar,
)


class _Fila:
    """Lo que necesita el resolvedor del nombre de la entidad."""

    def __init__(self, eps, tercero, codigo):
        self.eps, self.tercero_nombre, self.eps_codigo = eps, tercero, codigo


def _totales(filas: list) -> dict:
    t = {
        "glosas": 0,
        "facturas": 0,
        "glosado": 0.0,
        "contestadas": 0,
        "valor_contestado": 0.0,
        "contestadas_con_fecha": 0,
        "a_tiempo": 0,
        "dias_habiles_promedio": None,
        "aceptado": 0.0,
        "glosas_con_aceptado": 0,
        "recuperado": 0.0,
        "glosas_con_recuperado": 0,
        "ratificadas": 0,
        "valor_ratificado": 0.0,
        "efectividad_pct": None,
    }
    facturas = set()
    dias = []
    for f in filas:
        t["glosas"] += 1
        if f.factura and str(f.factura).strip().upper() not in ("", "N/A"):
            facturas.add(str(f.factura).strip().upper())
        objetado = float(f.valor_objetado or 0)
        aceptado = float(f.valor_aceptado or 0)
        recuperado = float(f.valor_recuperado or 0)
        t["glosado"] += objetado
        t["aceptado"] += aceptado
        t["recuperado"] += recuperado
        t["glosas_con_aceptado"] += int(aceptado > 0)
        t["glosas_con_recuperado"] += int(recuperado > 0)
        if (f.estado or "").strip().upper() == "RATIFICADA":
            t["ratificadas"] += 1
            t["valor_ratificado"] += objetado
        if _contestada(f.estado, f.workflow_state, f.radicado_en):
            t["contestadas"] += 1
            t["valor_contestado"] += objetado
            d, a_tiempo = _respuesta(
                _a_fecha(f.fecha_recepcion or f.fecha_radicacion_factura), _a_fecha(f.radicado_en)
            )
            if d is not None:
                t["contestadas_con_fecha"] += 1
                t["a_tiempo"] += int(a_tiempo)
                dias.append(d)
    t["facturas"] = len(facturas)
    if dias:
        t["dias_habiles_promedio"] = round(sum(dias) / len(dias), 1)
    decidido = t["recuperado"] + t["aceptado"]
    if decidido > 0:
        t["efectividad_pct"] = round(t["recuperado"] / decidido * 100, 1)
    return t


def _por_entidad(filas: list, tope: int) -> tuple[list[dict], int]:
    nombres: dict[tuple, str] = {}
    grupos: dict[str, dict] = {}
    for f in filas:
        clave = (f.eps, f.tercero_nombre, f.eps_codigo)
        if clave not in nombres:
            nombres[clave] = (bandeja._entidad(_Fila(*clave)) or "").strip() or "Sin entidad"
        nombre = nombres[clave]
        g = grupos.setdefault(
            nombre,
            {"entidad": nombre, "glosas": 0, "glosado": 0.0, "recuperado": 0.0, "aceptado": 0.0},
        )
        g["glosas"] += 1
        g["glosado"] += float(f.valor_objetado or 0)
        g["recuperado"] += float(f.valor_recuperado or 0)
        g["aceptado"] += float(f.valor_aceptado or 0)
    ordenadas = sorted(grupos.values(), key=lambda x: x["glosado"], reverse=True)
    return ordenadas[: max(1, tope)], len(ordenadas)


def _por_causal(filas: list) -> list[dict]:
    grupos: dict[str, dict] = {}
    for f in filas:
        fam = _familia(f.codigo_glosa)
        g = grupos.setdefault(
            fam,
            {
                "familia": fam or "",
                "nombre": nombre_de_la_familia(fam),
                "glosas": 0,
                "glosado": 0.0,
            },
        )
        g["glosas"] += 1
        g["glosado"] += float(f.valor_objetado or 0)
    total = sum(g["glosado"] for g in grupos.values())
    for g in grupos.values():
        g["pct"] = round(g["glosado"] / total * 100, 1) if total > 0 else 0.0
    return sorted(grupos.values(), key=lambda x: x["glosado"], reverse=True)


def _lunes(d: date) -> date:
    return d - timedelta(days=d.weekday())


def _en_el_tiempo(filas: list, desde: Optional[date], hasta: Optional[date]) -> dict:
    """Recibidas (por su llegada) y contestadas con fecha (por `radicado_en`),
    por semana o por mes."""
    llegadas = [_a_fecha(f.fecha_recepcion or f.creado_en) for f in filas]
    respuestas = [
        _a_fecha(f.radicado_en)
        for f in filas
        if f.radicado_en is not None and _contestada(f.estado, f.workflow_state, f.radicado_en)
    ]
    todas = [d for d in llegadas + respuestas if d]
    if not todas:
        return {"paso": "semana", "puntos": []}
    ini = desde or min(todas)
    fin = hasta or max(todas)
    if fin < ini:
        ini, fin = fin, ini
    por_meses = (fin - ini).days > _DIAS_PARA_IR_POR_MESES
    if por_meses:

        def cubeta(d: date) -> date:
            return d.replace(day=1)

        def siguiente(d: date) -> date:
            return (d.replace(day=28) + timedelta(days=4)).replace(day=1)

        def etiqueta(d: date) -> str:
            return f"{_MESES[d.month - 1]} {d.year}"

    else:
        cubeta, etiqueta = _lunes, lambda d: f"{d.day} {_MESES[d.month - 1]}"

        def siguiente(d: date) -> date:
            return d + timedelta(days=7)

    recibidas: dict[date, int] = defaultdict(int)
    contestadas: dict[date, int] = defaultdict(int)
    for d in llegadas:
        if d and ini <= d <= fin:
            recibidas[cubeta(d)] += 1
    for d in respuestas:
        if d and ini <= d <= fin:
            contestadas[cubeta(d)] += 1
    puntos = []
    c = cubeta(ini)
    while c <= fin and len(puntos) < 200:
        puntos.append(
            {
                "desde": c.isoformat(),
                "etiqueta": etiqueta(c),
                "recibidas": recibidas.get(c, 0),
                "contestadas": contestadas.get(c, 0),
            }
        )
        c = siguiente(c)
    return {"paso": "mes" if por_meses else "semana", "puntos": puntos}


def _nombres_de_gestores(db: Session, correos: set[str]) -> dict[str, str]:
    if not correos:
        return {}
    filas = (
        db.query(UsuarioRecord.email, UsuarioRecord.nombre)
        .filter(func.lower(UsuarioRecord.email).in_(sorted(correos)))
        .all()
    )
    return {(e or "").strip().lower(): (n or "").strip() for e, n in filas}


def _por_gestor(db: Session, filas: list) -> list[dict]:
    """Una fila por gestor: su correo si lo tiene; si no, el nombre guardado."""
    grupos: dict[str, list] = defaultdict(list)
    for f in filas:
        correo = (f.auditor_email or "").strip().lower()
        nombre = (f.gestor_nombre or "").strip()
        grupos[correo or nombre.lower() or ""].append(f)
    nombres = _nombres_de_gestores(db, {k for k in grupos if "@" in k})
    salida = []
    for clave, suyas in grupos.items():
        t = _totales(suyas)
        guardado = next((s.gestor_nombre for s in suyas if (s.gestor_nombre or "").strip()), "")
        salida.append(
            {
                "gestor": nombres.get(clave) or (guardado or "").strip() or clave or "Sin asignar",
                "correo": clave if "@" in clave else None,
                "glosas": t["glosas"],
                "facturas": t["facturas"],
                "glosado": t["glosado"],
                "recuperado": t["recuperado"],
                "aceptado": t["aceptado"],
                "contestadas": t["contestadas"],
                "contestadas_con_fecha": t["contestadas_con_fecha"],
                "a_tiempo": t["a_tiempo"],
                "dias_habiles_promedio": t["dias_habiles_promedio"],
                "listos": sum(1 for s in suyas if s.veredicto_radicar == "LISTO"),
                "no_listos": sum(1 for s in suyas if s.veredicto_radicar == "NO_LISTO"),
                "efectividad_pct": t["efectividad_pct"],
            }
        )
    return sorted(salida, key=lambda x: (x["gestor"] == "Sin asignar", -x["glosas"]))


def informe(
    db: Session,
    usuario: UsuarioRecord,
    *,
    desde: Optional[date] = None,
    hasta: Optional[date] = None,
    entidad: str = "",
    gestor: str = "",
    familia: str = "",
    estado: str = "",
) -> dict:
    """Todo lo de la pantalla Informes, con los filtros de la maqueta.

    Con un período cerrado, también trae las cifras del período anterior del
    mismo largo, para las comparaciones de las tarjetas.
    """
    if desde and hasta and hasta < desde:
        desde, hasta = hasta, desde
    filtros = {"entidad": entidad, "gestor": gestor, "familia": familia, "estado": estado}
    q, alcance = _consulta(db, usuario, desde=desde, hasta=hasta, **filtros)
    filas = q.with_entities(*_COLUMNAS).order_by(None).all()

    anterior = None
    if desde and hasta:
        largo = (hasta - desde).days + 1
        a_hasta = desde - timedelta(days=1)
        a_desde = a_hasta - timedelta(days=largo - 1)
        qa, _ = _consulta(db, usuario, desde=a_desde, hasta=a_hasta, **filtros)
        ta = _totales(qa.with_entities(*_COLUMNAS).order_by(None).all())
        anterior = {
            "desde": a_desde.isoformat(),
            "hasta": a_hasta.isoformat(),
            "glosas": ta["glosas"],
            "glosado": ta["glosado"],
            "valor_contestado": ta["valor_contestado"],
            "aceptado": ta["aceptado"],
            "recuperado": ta["recuperado"],
        }

    entidades, total_entidades = _por_entidad(filas, TOPE_ENTIDADES)
    coordinacion = bandeja.es_coordinacion(usuario)
    return {
        "desde": desde.isoformat() if desde else None,
        "hasta": hasta.isoformat() if hasta else None,
        "alcance": alcance,
        "puede_ver_gestores": coordinacion,
        "totales": _totales(filas),
        "anterior": anterior,
        "por_entidad": entidades,
        "total_entidades": total_entidades,
        "por_causal": _por_causal(filas),
        "en_el_tiempo": _en_el_tiempo(filas, desde, hasta),
        "por_gestor": _por_gestor(db, filas) if coordinacion else None,
    }


#: De dónde sale cada cifra; va en la hoja «Cómo se cuenta» del Excel y en
#: las notas de la pantalla.
COMO_SE_CUENTA = (
    (
        "Período",
        "La fecha de llegada de la glosa (fecha_recepcion); sin ella, cuándo se cargó al motor.",
    ),
    ("Glosado", "La suma de valor_objetado de las glosas del período."),
    (
        "Contestado",
        "Lo glosado en las glosas respondidas: estado o flujo RESPONDIDA, LEVANTADA, ACEPTADA, "
        "RATIFICADA o CONCILIADA, o marcadas radicadas (radicado_en).",
    ),
    (
        "A tiempo",
        "De las contestadas con fecha de radicado (radicado_en), las que se respondieron antes de "
        "vencer, con la misma cuenta de días hábiles de Vencimientos.",
    ),
    ("Aceptado", "La suma de valor_aceptado: lo que el hospital aceptó."),
    ("Recuperado", "La suma de valor_recuperado: lo que la entidad levantó."),
    ("Efectividad", "Recuperado sobre recuperado más aceptado, en pesos."),
    (
        "Causal",
        "La familia del código de la glosa (Res. 2284 de 2023): TA, SO, AU, FA, CO, CL, SA.",
    ),
)


def a_excel(datos: dict) -> bytes:
    """El mismo informe en un Excel, una hoja por bloque de la pantalla."""
    from io import BytesIO

    from openpyxl import Workbook
    from openpyxl.styles import Font

    libro = Workbook()
    negrita = Font(bold=True)

    def hoja(titulo: str, encabezado: list[str], filas: list[list], primera: bool = False):
        h = libro.active if primera else libro.create_sheet()
        h.title = titulo
        h.append(encabezado)
        for celda in h[1]:
            celda.font = negrita
        for fila in filas:
            h.append(fila)
        for i, _ in enumerate(encabezado, start=1):
            h.column_dimensions[h.cell(1, i).column_letter].width = 22
        return h

    t = datos["totales"]
    periodo = f"{datos.get('desde') or 'el comienzo'} a {datos.get('hasta') or 'hoy'}"
    hoja(
        "Resumen",
        ["Cifra", "Valor"],
        [
            ["Período", periodo],
            ["Glosas", t["glosas"]],
            ["Facturas", t["facturas"]],
            ["Glosado", t["glosado"]],
            ["Glosas contestadas", t["contestadas"]],
            ["Valor contestado", t["valor_contestado"]],
            ["Contestadas con fecha de radicado", t["contestadas_con_fecha"]],
            ["Contestadas a tiempo", t["a_tiempo"]],
            ["Días hábiles promedio de respuesta", t["dias_habiles_promedio"]],
            ["Aceptado por el hospital", t["aceptado"]],
            ["Recuperado", t["recuperado"]],
            ["Ratificadas", t["ratificadas"]],
            ["Valor ratificado", t["valor_ratificado"]],
            ["Efectividad (%)", t["efectividad_pct"]],
        ],
        primera=True,
    )
    hoja(
        "Por entidad",
        ["Entidad", "Glosas", "Glosado", "Recuperado", "Aceptado"],
        [
            [e["entidad"], e["glosas"], e["glosado"], e["recuperado"], e["aceptado"]]
            for e in datos["por_entidad"]
        ],
    )
    hoja(
        "Por causal",
        ["Familia", "Causal", "Glosas", "Glosado", "% de lo glosado"],
        [
            [c["familia"], c["nombre"], c["glosas"], c["glosado"], c["pct"]]
            for c in datos["por_causal"]
        ],
    )
    tiempo = datos["en_el_tiempo"]
    hoja(
        "En el tiempo",
        ["Mes" if tiempo["paso"] == "mes" else "Semana desde", "Recibidas", "Contestadas"],
        [[p["desde"], p["recibidas"], p["contestadas"]] for p in tiempo["puntos"]],
    )
    if datos.get("por_gestor") is not None:
        hoja(
            "Por gestor",
            [
                "Gestor",
                "Correo",
                "Glosas",
                "Facturas",
                "Glosado",
                "Recuperado",
                "Aceptado",
                "Contestadas",
                "A tiempo",
                "Con fecha",
                "Días hábiles promedio",
                "Listos",
                "No listos",
                "Efectividad (%)",
            ],
            [
                [
                    g["gestor"],
                    g["correo"],
                    g["glosas"],
                    g["facturas"],
                    g["glosado"],
                    g["recuperado"],
                    g["aceptado"],
                    g["contestadas"],
                    g["a_tiempo"],
                    g["contestadas_con_fecha"],
                    g["dias_habiles_promedio"],
                    g["listos"],
                    g["no_listos"],
                    g["efectividad_pct"],
                ]
                for g in datos["por_gestor"]
            ],
        )
    como = hoja("Cómo se cuenta", ["Cifra", "De dónde sale"], [list(x) for x in COMO_SE_CUENTA])
    como.column_dimensions["B"].width = 110
    salida = BytesIO()
    libro.save(salida)
    return salida.getvalue()
