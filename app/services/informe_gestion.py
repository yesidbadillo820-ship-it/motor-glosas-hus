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
- lo recuperado es `valor_recuperado` y lo aceptado, `valor_aceptado`.

11-11-2026, prueba en vivo de «7 · Informes». Para el mismo mes, Gestión, el
Mando, el Tablero y el informe ejecutivo daban cuatro «glosados» distintos, y
dos de ellos llamaban «recuperado» a todo lo que no se había aceptado. Desde
ese día **la cuenta es una sola y vive aquí** (`del_periodo`, `cuentan`,
`cifras_del_periodo`, `cifras_del_mes_de_todo_el_hospital`, `por_mes`): las
otras pantallas la piden, no la repiten. Y las anuladas van aparte, con su
número: no son plata glosada (Yesid, ese día, sobre lo propuesto en P-190:
«si algo me recomeindas hazlo de la mejor manera»).

La fecha del período es la de llegada de la glosa (`fecha_recepcion`, un día
de Colombia). Si no la tiene, cuenta cuándo se cargó al motor (`creado_en`,
que se guarda en hora universal: su corte es la medianoche de Bogotá).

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
#: 11-11-2026: entra PARCIALMENTE_ACEPTADA. En el PC hay una glosa en ese
#: estado, que ya tiene decisión, y este informe la contaba «sin contestar»
#: (Vencimientos ya la daba por resuelta: `motor_vencimientos.ESTADOS_CERRADOS`).
_CONTESTADAS = frozenset(
    {"RESPONDIDA", "LEVANTADA", "ACEPTADA", "PARCIALMENTE_ACEPTADA", "RATIFICADA", "CONCILIADA"}
)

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

#: La que se anuló no es plata glosada: va aparte, con su número (11-11-2026).
_ANULADA = "ANULADA"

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


def _dia_de_llegada(recepcion: Any, creado: Any) -> Optional[date]:
    """El día en que llegó la glosa, con la fecha de Colombia: su recepción y,
    sin ella, cuándo se cargó (que se guarda en hora universal)."""
    if recepcion is not None:
        return _a_fecha(recepcion)
    if isinstance(creado, datetime):
        from app.core.tz import TZ_BOGOTA, a_utc

        return a_utc(creado).astimezone(TZ_BOGOTA).date()
    return _a_fecha(creado)


def _anulada(estado: Optional[str]) -> bool:
    return (estado or "").strip().upper() == _ANULADA


def del_periodo(desde: Optional[date], hasta: Optional[date]):
    """La condición «la glosa llegó entre `desde` y `hasta`, los dos incluidos».

    Es la misma para Gestión, el Mando, el Tablero y el informe ejecutivo. Va
    por columna, sin función encima, para que la base use el índice de cada
    fecha: la piden el encabezado y el Mando cada 30 segundos."""
    from app.repositories.glosa_repository import _inicio_del_dia_en_utc

    con = [GlosaRecord.fecha_recepcion.isnot(None)]
    sin = [GlosaRecord.fecha_recepcion.is_(None)]
    if desde:
        con.append(GlosaRecord.fecha_recepcion >= datetime.combine(desde, time.min))
        sin.append(GlosaRecord.creado_en >= _inicio_del_dia_en_utc(desde))
    if hasta:
        fin = hasta + timedelta(days=1)
        con.append(GlosaRecord.fecha_recepcion < datetime.combine(fin, time.min))
        sin.append(GlosaRecord.creado_en < _inicio_del_dia_en_utc(fin))
    return or_(and_(*con), and_(*sin))


def cuentan():
    """Las glosas que entran en las cuentas de plata: sin las duplicadas
    ocultas y sin las anuladas. Para las consultas que suman en la base."""
    from app.repositories.glosa_repository import _NO_OCULTA_POR_DUPLICADA

    return and_(
        _NO_OCULTA_POR_DUPLICADA,
        or_(GlosaRecord.estado.is_(None), func.upper(func.trim(GlosaRecord.estado)) != _ANULADA),
    )


def mes_de_colombia(hoy: Optional[date] = None) -> tuple[date, date]:
    """(el primer día del mes, hoy), con la fecha de Colombia."""
    if hoy is None:
        from app.core import tz

        hoy = tz.ahora_bogota().date()
    return hoy.replace(day=1), hoy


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
    if desde or hasta:
        q = q.filter(del_periodo(desde, hasta))
    if gestor.strip() and bandeja.es_coordinacion(usuario):
        q = q.filter(_Personas(db).condicion(gestor))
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
        q = q.filter(sin_contestar())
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


def sin_contestar():
    """«Sin contestar», como condición de la consulta: ni contestada ni quitada
    (anulada o archivada). Es el filtro de estado de la pantalla, y lo que el
    Mando cuenta y deja pasar de un gestor a otro (11-11-2026)."""
    quitada = and_(GlosaRecord.estado.isnot(None), func.upper(GlosaRecord.estado).in_(_QUITADAS))
    return and_(~_es_contestada(), ~quitada)


def esta_sin_contestar(estado: Optional[str], flujo: Optional[str], radicado_en: Any) -> bool:
    """La misma regla de `sin_contestar`, para una glosa ya traída."""
    return (
        not _contestada(estado, flujo, radicado_en)
        and (estado or "").strip().upper() not in _QUITADAS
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
    t["efectividad_pct"] = _efectividad(t["recuperado"], t["aceptado"])
    return t


def _por_entidad(filas: list, tope: Optional[int]) -> tuple[list[dict], int]:
    """De mayor a menor por lo glosado. `tope` es para la pantalla; con None
    van todas (el Excel: la pantalla decía «El Excel las trae todas» y traía
    las mismas ocho, 11-11-2026)."""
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
    return (ordenadas if tope is None else ordenadas[: max(1, tope)]), len(ordenadas)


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
    llegadas = [_dia_de_llegada(f.fecha_recepcion, f.creado_en) for f in filas]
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


class _Personas:
    """Quién es quién entre los gestores.

    Una glosa trae al gestor de dos maneras: el correo con que se le asignó en
    el motor (`auditor_email`) y el nombre que vino en el Excel de Cartera
    (`gestor_nombre`). La misma persona salía dos veces en «Por gestor», una
    por cada dato (11-11-2026). Aquí se juntan: la glosa que solo trae el
    nombre va con la cuenta que se llama igual, si es una sola. Con dos cuentas
    del mismo nombre no se adivina: queda por el nombre."""

    def __init__(self, db: Session):
        filas = db.query(UsuarioRecord.email, UsuarioRecord.nombre).all()
        self.nombre_de = {(e or "").strip().lower(): (n or "").strip() for e, n in filas if e}
        por_nombre: dict[str, set] = defaultdict(set)
        for correo, nombre in self.nombre_de.items():
            if nombre:
                por_nombre[nombre.lower()].add(correo)
        self.correo_de = {n: next(iter(c)) for n, c in por_nombre.items() if len(c) == 1}

    def clave(self, correo: Optional[str], nombre: Optional[str]) -> str:
        """Con qué se identifica al gestor de una glosa: su correo si lo hay;
        si no, el nombre (o el correo de la única cuenta con ese nombre)."""
        correo = (correo or "").strip().lower()
        if correo:
            return correo
        nombre = (nombre or "").strip().lower()
        if "@" in nombre and nombre in self.nombre_de:
            return nombre
        return self.correo_de.get(nombre) or nombre

    def condicion(self, clave: str):
        """Las glosas de esa persona, como condición de la consulta. Es el
        mismo reparto de `clave`: lo que sale en su fila es lo que filtra."""
        g = (clave or "").strip().lower()
        sin_correo = func.coalesce(func.trim(GlosaRecord.auditor_email), "") == ""
        guardado = func.lower(func.trim(GlosaRecord.gestor_nombre))
        partes = [
            func.lower(func.trim(GlosaRecord.auditor_email)) == g,
            and_(sin_correo, guardado == g),
        ]
        nombre = (self.nombre_de.get(g) or "").lower()
        if nombre and self.correo_de.get(nombre) == g:
            partes.append(and_(sin_correo, guardado == nombre))
        return or_(*partes)


def _por_gestor(db: Session, filas: list) -> list[dict]:
    """Una fila por gestor (`_Personas`). `clave` es lo que usa el filtro."""
    personas = _Personas(db)
    grupos: dict[str, list] = defaultdict(list)
    for f in filas:
        grupos[personas.clave(f.auditor_email, f.gestor_nombre)].append(f)
    salida = []
    for clave, suyas in grupos.items():
        t = _totales(suyas)
        guardado = next(
            (
                s.gestor_nombre
                for s in suyas
                if (s.gestor_nombre or "").strip() and "@" not in (s.gestor_nombre or "")
            ),
            "",
        )
        salida.append(
            {
                "gestor": personas.nombre_de.get(clave)
                or (guardado or "").strip()
                or clave
                or "Sin asignar",
                "correo": clave if "@" in clave else None,
                "clave": clave,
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


def _anuladas(filas: list) -> dict:
    """Las anuladas del período, aparte: cuántas y por cuánto."""
    suyas = [f for f in filas if _anulada(f.estado)]
    return {"glosas": len(suyas), "valor": sum(float(f.valor_objetado or 0) for f in suyas)}


def _las_que_cuentan(filas: list) -> list:
    return [f for f in filas if not _anulada(f.estado)]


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
    todas_las_entidades: bool = False,
) -> dict:
    """Todo lo de la pantalla Informes, con los filtros de la maqueta.

    Con un período cerrado, también trae las cifras del período anterior del
    mismo largo, para las comparaciones de las tarjetas. `todas_las_entidades`
    es para el Excel: la pantalla muestra las `TOPE_ENTIDADES` con más glosado.
    """
    al_reves = bool(desde and hasta and hasta < desde)
    if al_reves:
        desde, hasta = hasta, desde
    filtros = {"entidad": entidad, "gestor": gestor, "familia": familia, "estado": estado}
    q, alcance = _consulta(db, usuario, desde=desde, hasta=hasta, **filtros)
    del_periodo_todas = q.with_entities(*_COLUMNAS).order_by(None).all()
    filas = _las_que_cuentan(del_periodo_todas)

    anterior = None
    if desde and hasta:
        largo = (hasta - desde).days + 1
        a_hasta = desde - timedelta(days=1)
        a_desde = a_hasta - timedelta(days=largo - 1)
        qa, _ = _consulta(db, usuario, desde=a_desde, hasta=a_hasta, **filtros)
        ta = _totales(_las_que_cuentan(qa.with_entities(*_COLUMNAS).order_by(None).all()))
        anterior = {
            "desde": a_desde.isoformat(),
            "hasta": a_hasta.isoformat(),
            "glosas": ta["glosas"],
            "glosado": ta["glosado"],
            "valor_contestado": ta["valor_contestado"],
            "aceptado": ta["aceptado"],
            "recuperado": ta["recuperado"],
        }

    entidades, total_entidades = _por_entidad(
        filas, None if todas_las_entidades else TOPE_ENTIDADES
    )
    coordinacion = bandeja.es_coordinacion(usuario)
    return {
        "desde": desde.isoformat() if desde else None,
        "hasta": hasta.isoformat() if hasta else None,
        # Las fechas llegaron al revés y se voltearon: la pantalla lo dice.
        "fechas_volteadas": al_reves,
        "alcance": alcance,
        "puede_ver_gestores": coordinacion,
        "totales": _totales(filas),
        "anuladas": _anuladas(del_periodo_todas),
        "anterior": anterior,
        "por_entidad": entidades,
        "total_entidades": total_entidades,
        "por_causal": _por_causal(filas),
        "en_el_tiempo": _en_el_tiempo(filas, desde, hasta),
        "por_gestor": _por_gestor(db, filas) if coordinacion else None,
    }


# ════════ La misma cuenta, para las otras pantallas (11-11-2026) ═══════════
# El Mando, el Tablero, el encabezado de la página de siempre y el informe
# ejecutivo piden sus cifras aquí. Ninguno vuelve a sumar por su lado.


def _efectividad(recuperado: float, aceptado: float) -> Optional[float]:
    """Recuperado sobre lo ya decidido (recuperado más aceptado), en pesos.
    Sin nada decidido no hay porcentaje: None, no 0 ni 100."""
    decidido = float(recuperado or 0) + float(aceptado or 0)
    return round(float(recuperado or 0) / decidido * 100, 1) if decidido > 0 else None


def cifras_del_periodo(
    db: Session, usuario: UsuarioRecord, desde: Optional[date], hasta: Optional[date]
) -> dict:
    """Los totales de un período, sin los repartos, con lo que ese usuario
    puede ver. Son los mismos de la pantalla Gestión para esas fechas."""
    q, alcance = _consulta(
        db, usuario, desde=desde, hasta=hasta, entidad="", gestor="", familia="", estado=""
    )
    todas = q.with_entities(*_COLUMNAS).order_by(None).all()
    return {
        "desde": desde.isoformat() if desde else None,
        "hasta": hasta.isoformat() if hasta else None,
        "alcance": alcance,
        "totales": _totales(_las_que_cuentan(todas)),
        "anuladas": _anuladas(todas),
    }


def cifras_del_mes_de_todo_el_hospital(db: Session, hoy: Optional[date] = None) -> dict:
    """Las cifras del mes, de todas las glosas, sumadas en la base.

    Las pide el encabezado de la página de siempre cada 30 segundos, y el
    Tablero: por eso es una sola consulta que suma, con las mismas dos
    condiciones de todo lo demás (`cuentan` y `del_periodo`)."""
    desde, hasta = mes_de_colombia(hoy)
    n, glosado, recuperado, aceptado = (
        db.query(
            func.count(GlosaRecord.id),
            func.coalesce(func.sum(GlosaRecord.valor_objetado), 0),
            func.coalesce(func.sum(GlosaRecord.valor_recuperado), 0),
            func.coalesce(func.sum(GlosaRecord.valor_aceptado), 0),
        )
        .filter(cuentan(), del_periodo(desde, hasta))
        .one()
    )
    return {
        "desde": desde.isoformat(),
        "hasta": hasta.isoformat(),
        "glosas": int(n or 0),
        "glosado": float(glosado or 0),
        "recuperado": float(recuperado or 0),
        "aceptado": float(aceptado or 0),
        "efectividad_pct": _efectividad(recuperado, aceptado),
    }


def _mes_anterior(d: date) -> date:
    return (d.replace(day=1) - timedelta(days=1)).replace(day=1)


def por_mes(
    db: Session,
    usuario: Optional[UsuarioRecord] = None,
    *,
    meses: int = 6,
    hasta: Optional[date] = None,
) -> list[dict]:
    """Lo glosado, lo recuperado y lo aceptado de cada mes de llegada: los
    últimos `meses`, con el de `hasta` (hoy, si no se dice). Sin `usuario` van
    todas las glosas; con él, lo que puede ver. Trae también los meses en cero."""
    meses = max(1, min(int(meses or 6), 36))
    hasta = hasta or mes_de_colombia()[1]
    primero = hasta.replace(day=1)
    for _ in range(meses - 1):
        primero = _mes_anterior(primero)
    q = db.query(GlosaRecord).filter(cuentan(), del_periodo(primero, hasta))
    if usuario is not None:
        q, _ = bandeja._de_quien(db, usuario, q, "todas")
    grupos: dict[tuple[int, int], dict] = {}
    m = primero
    while m <= hasta:
        grupos[(m.year, m.month)] = {
            "mes": f"{m.year:04d}-{m.month:02d}",
            "etiqueta": f"{_MESES[m.month - 1]} {m.year}",
            "glosas": 0,
            "glosado": 0.0,
            "recuperado": 0.0,
            "aceptado": 0.0,
        }
        m = (m.replace(day=28) + timedelta(days=4)).replace(day=1)
    for recepcion, creado, objetado, recuperado, aceptado in q.with_entities(
        GlosaRecord.fecha_recepcion,
        GlosaRecord.creado_en,
        GlosaRecord.valor_objetado,
        GlosaRecord.valor_recuperado,
        GlosaRecord.valor_aceptado,
    ).order_by(None):
        dia = _dia_de_llegada(recepcion, creado)
        g = grupos.get((dia.year, dia.month)) if dia else None
        if g is None:
            continue
        g["glosas"] += 1
        g["glosado"] += float(objetado or 0)
        g["recuperado"] += float(recuperado or 0)
        g["aceptado"] += float(aceptado or 0)
    return list(grupos.values())


#: De dónde sale cada cifra; va en la hoja «Cómo se cuenta» del Excel y en
#: las notas de la pantalla.
COMO_SE_CUENTA = (
    (
        "Período",
        "La fecha de llegada de la glosa (fecha_recepcion); sin ella, cuándo se cargó al motor.",
    ),
    (
        "Glosado",
        "La suma de valor_objetado de las glosas del período. No entran las duplicadas ocultas "
        "ni las anuladas.",
    ),
    (
        "Anuladas",
        "Las glosas en estado ANULADA: van aparte, con su número y su valor, y no entran en "
        "ninguna otra cifra.",
    ),
    (
        "Contestado",
        "Lo glosado en las glosas respondidas: estado o flujo RESPONDIDA, LEVANTADA, ACEPTADA, "
        "PARCIALMENTE_ACEPTADA, RATIFICADA o CONCILIADA, o marcadas radicadas (radicado_en).",
    ),
    (
        "A tiempo",
        "De las contestadas con fecha de radicado (radicado_en), las que se respondieron antes de "
        "vencer, con la misma cuenta de días hábiles de Vencimientos.",
    ),
    ("Aceptado", "La suma de valor_aceptado: lo que el hospital aceptó."),
    ("Recuperado", "La suma de valor_recuperado: lo que la entidad levantó."),
    (
        "Efectividad",
        "Recuperado sobre recuperado más aceptado, en pesos. Sin nada decidido, no hay porcentaje.",
    ),
    (
        "Por gestor",
        "Una fila por persona: por su correo y, si la glosa solo trae el nombre del Excel, con "
        "la cuenta que se llama igual.",
    ),
    (
        "Causal",
        "La familia del código de la glosa (Res. 2284 de 2023): TA, SO, AU, FA, CO, CL, SA.",
    ),
)


def _dia_en_claro(iso: Optional[str]) -> str:
    """«2026-11-01» → «01/11/2026»."""
    try:
        return date.fromisoformat(str(iso)[:10]).strftime("%d/%m/%Y")
    except (TypeError, ValueError):
        return ""


#: Cómo se llama cada filtro de estado en la pantalla.
NOMBRE_DEL_FILTRO_DE_ESTADO = {
    "sin_contestar": "Sin contestar",
    "contestadas": "Contestadas",
    "ratificadas": "Ratificadas",
}


def a_excel(datos: dict, filtros: Optional[dict] = None) -> bytes:
    """El mismo informe en un Excel, una hoja por bloque de la pantalla.

    `filtros` es lo que se escogió en la pantalla (entidad, gestor, causal y
    estado): va escrito en «Resumen», para que el archivo diga de qué es
    (mandamiento 7)."""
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
    periodo = (
        f"{_dia_en_claro(datos.get('desde')) or 'el comienzo'} a "
        f"{_dia_en_claro(datos.get('hasta')) or 'hoy'}"
    )
    f = filtros or {}
    familia = (f.get("familia") or "").strip().upper()
    anuladas = datos.get("anuladas") or {"glosas": 0, "valor": 0.0}
    hoja(
        "Resumen",
        ["Cifra", "Valor"],
        [
            ["Período (por la fecha de llegada de la glosa)", periodo],
            ["Entidad", (f.get("entidad") or "").strip() or "Todas"],
            ["Gestor", (f.get("gestor") or "").strip() or "Todos"],
            [
                "Causal",
                f"{familia} · {nombre_de_la_familia(familia)}" if familia else "Todas",
            ],
            [
                "Estado",
                NOMBRE_DEL_FILTRO_DE_ESTADO.get((f.get("estado") or "").strip().lower(), "Todos"),
            ],
            [
                "Lo que ve",
                "Solo las glosas de quien lo bajó" if datos.get("alcance") == "mias" else "Todas",
            ],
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
            ["Anuladas (van aparte: no entran en lo de arriba)", anuladas["glosas"]],
            ["Valor de las anuladas", anuladas["valor"]],
        ],
        primera=True,
    ).column_dimensions["A"].width = 46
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
    por_meses = tiempo["paso"] == "mes"
    hoja(
        "En el tiempo",
        ["Mes" if por_meses else "Semana desde", "Recibidas", "Contestadas"],
        [
            [
                p["etiqueta"] if por_meses else _dia_en_claro(p["desde"]),
                p["recibidas"],
                p["contestadas"],
            ]
            for p in tiempo["puntos"]
        ],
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
