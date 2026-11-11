"""El Mando ejecutivo: la foto de hoy para coordinación.

11-11-2026, rehecho después de la prueba en vivo de «7 · Informes». El de antes
sumaba por su lado, en tres rutas, y casi todo lo que decía estaba mal contado
o vacío:

- «Pendientes», «Crit. 48h» y «Vencidas» miraban solo tres estados (RADICADA,
  EN_REVISION y BORRADOR) y una fecha de vencimiento guardada. Decía «560
  pendientes» y «188 vencidas» cuando Gestión y Vencimientos decían 3.903 y
  3.590. «Crítica» eran 48 horas seguidas; desde el 04-11-2026 es la que está a
  3 días hábiles o menos, en todas las pantallas (PN-24);
- «Carga por auditor» daba casi todo por vencido, con los días guardados al
  importar;
- el detector se caía en el PC (28 veces anotadas, la última el 11-11-2026):
  comparaba una fecha con zona con otra sin zona, que es lo que entrega SQLite.
  Y donde no se caía, ese mismo error se tragaba y «Glosas estancadas» y «Alto
  valor en riesgo» decían siempre que no había ninguna (462 y 111 en la prueba);
- el mes se cortaba a las 7 de la noche del último día, y sumaba las
  duplicadas ocultas y las anuladas.

Ahora **no tiene reglas propias**. Cada cifra sale de la que ya usa otra
pantalla, para que digan lo mismo:

- el mes: la cuenta de la pantalla Gestión (`informe_gestion`);
- «sin contestar»: el filtro «Sin contestar» de Gestión
  (`informe_gestion.esta_sin_contestar`);
- lo abierto, lo crítico y lo vencido: la cuenta de Inicio y de la Bandeja
  (`bandeja_glosas.abiertas_y_plazos`), que es la de Vencimientos (PN-22,
  PN-23 y PN-24);
- cada gestor es una persona (`informe_gestion._Personas`), como en Gestión;
- todas las fechas pasan por `a_utc` antes de compararse.

Y lo que decide una persona no lo decide esta pantalla: los avisos dicen
cuántas hay y dónde verlas. Los consejos fijos de antes («pasar a tono FIRME»,
«distribuir la carga entre más auditores») se quitaron: nadie los escribió.

Va todo en una sola foto (`foto`), que la pantalla pide cada 30 segundos:
cuatro consultas a las glosas, una al registro de actividad y dos a las cuentas.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Optional

from sqlalchemy import func, or_
from sqlalchemy.orm import Session, load_only

from app.core.tz import TZ_BOGOTA, a_utc, ahora_utc
from app.models.db import AuditLogRecord, GlosaRecord, UsuarioRecord
from app.services import bandeja_glosas as bandeja
from app.services import informe_gestion as gestion

#: Con cuántos días sin entrar al motor sale un gestor en «No han entrado».
DIAS_SIN_ENTRAR = 3
#: Con cuántos días de llegada sale una glosa en «Sin contestar hace días».
DIAS_DE_VIEJA = 7
#: Desde qué valor una glosa crítica o vencida sale en «Alto valor en riesgo».
VALOR_ALTO = 1_000_000.0
#: Cuántos renglones trae cada lista.
TOPE_DE_LISTA = 10
#: Cuántos gestores trae «Carga por gestor».
TOPE_DE_GESTORES = 30
#: Con cuántas decisiones del mes entra una entidad en «Las que más ratifican».
MINIMO_DE_DECISIONES = 5

_ESTADOS_CON_TILDE = {
    "EN_REVISION": "En revisión",
    "EXTEMPORANEA": "Extemporánea",
    "PENDIENTE_APROBACION_HUMANA": "Pendiente de aprobación",
    "RADICADA_EN_EPS": "Radicada en la entidad",
    "": "Sin estado",
}

#: Lo que se trae de cada glosa para los repartos. Sin el escrito ni el texto
#: de la glosa: son las columnas pesadas, y antes se traían todas cada 30 s.
_COLUMNAS = (
    GlosaRecord.id,
    GlosaRecord.estado,
    GlosaRecord.workflow_state,
    GlosaRecord.radicado_en,
    GlosaRecord.eps,
    GlosaRecord.tercero_nombre,
    GlosaRecord.eps_codigo,
    GlosaRecord.factura,
    GlosaRecord.codigo_glosa,
    GlosaRecord.valor_objetado,
    GlosaRecord.auditor_email,
    GlosaRecord.gestor_nombre,
    GlosaRecord.fecha_recepcion,
    GlosaRecord.fecha_radicacion_factura,
    GlosaRecord.creado_en,
    GlosaRecord.dias_restantes,
)


def nombre_del_estado(estado: Optional[str]) -> str:
    """«REQUIERE_SOPORTES» → «Requiere soportes». Es el mismo estado, escrito
    para leerlo: no se le cambia el sentido."""
    crudo = (estado or "").strip().upper()
    if crudo in _ESTADOS_CON_TILDE:
        return _ESTADOS_CON_TILDE[crudo]
    return crudo.replace("_", " ").capitalize()


def _cuantas(n: int, una: str, varias: str) -> str:
    """«1 glosa vencida» / «3.590 glosas vencidas»."""
    return f"1 {una}" if n == 1 else f"{n:,} {varias}".replace(",", ".")


def _cargadas_hoy(db: Session, hoy: date) -> int:
    """Cuántas glosas entraron hoy al motor (el día de Colombia)."""
    from app.repositories.glosa_repository import (
        _NO_OCULTA_POR_DUPLICADA,
        _inicio_del_dia_en_utc,
    )

    return int(
        db.query(func.count(GlosaRecord.id))
        .filter(
            _NO_OCULTA_POR_DUPLICADA,
            GlosaRecord.creado_en >= _inicio_del_dia_en_utc(hoy),
            GlosaRecord.creado_en < _inicio_del_dia_en_utc(hoy + timedelta(days=1)),
        )
        .scalar()
        or 0
    )


def _ultima_entrada(db: Session, correos: list[str]) -> dict[str, datetime]:
    """Cuándo fue lo último que cada uno hizo en el motor, según el registro
    de actividad. Una sola consulta para todos (antes era una por gestor), y
    por el correo tal como está guardado, para que use su índice."""
    if not correos:
        return {}
    buscados = set(correos)
    guardados = {
        e for (e,) in db.query(UsuarioRecord.email).all() if e and e.strip().lower() in buscados
    }
    filas = (
        db.query(AuditLogRecord.usuario_email, func.max(AuditLogRecord.timestamp))
        .filter(AuditLogRecord.usuario_email.in_(sorted(buscados | guardados)))
        .group_by(AuditLogRecord.usuario_email)
        .all()
    )
    salida: dict[str, datetime] = {}
    for correo, cuando in filas:
        clave = (correo or "").strip().lower()
        # SQLite entrega la fecha sin zona y PostgreSQL con ella: `a_utc` las
        # deja iguales. Sin esto se caía el detector de antes.
        cuando = a_utc(cuando) if isinstance(cuando, datetime) else None
        if cuando is not None and (clave not in salida or cuando > salida[clave]):
            salida[clave] = cuando
    return salida


class _NombresDeEntidad:
    """El nombre con que el motor muestra cada entidad, resuelto una vez por
    cada una (no una vez por glosa)."""

    def __init__(self) -> None:
        self._vistos: dict[tuple, str] = {}

    def __call__(self, fila) -> str:
        llave = (fila.eps, fila.tercero_nombre, fila.eps_codigo)
        if llave not in self._vistos:
            nombre = (bandeja._entidad(gestion._Fila(*llave)) or "").strip()
            self._vistos[llave] = nombre or "Sin entidad"
        return self._vistos[llave]


def _nombre_del_gestor(personas, clave: str, guardado: Optional[str]) -> str:
    """El nombre de la cuenta; sin cuenta, el que vino en el Excel de Cartera."""
    guardado = (guardado or "").strip()
    return personas.nombre_de.get(clave) or ("" if "@" in guardado else guardado) or clave


def _decisiones_del_mes(db: Session, usuario: UsuarioRecord, desde: date, hasta: date) -> dict:
    """Lo que las entidades decidieron este mes, por la fecha de la decisión:
    quién recuperó más y qué entidades ratifican más.

    Va por la fecha de la decisión y no por la de llegada: una glosa se decide
    semanas después de llegar. Contando solo las llegadas este mes, estas dos
    tarjetas salían casi siempre vacías."""
    from app.repositories.glosa_repository import _inicio_del_dia_en_utc

    q = db.query(GlosaRecord).filter(
        gestion.cuentan(),
        GlosaRecord.decision_eps.isnot(None),
        GlosaRecord.fecha_decision_eps >= _inicio_del_dia_en_utc(desde),
        GlosaRecord.fecha_decision_eps < _inicio_del_dia_en_utc(hasta + timedelta(days=1)),
    )
    q, _ = bandeja._de_quien(db, usuario, q, "todas")
    personas = gestion._Personas(db)
    entidad_de = _NombresDeEntidad()
    por_gestor: dict[str, dict] = {}
    por_entidad: dict[str, dict] = {}
    total = 0
    for f in q.with_entities(
        GlosaRecord.auditor_email,
        GlosaRecord.gestor_nombre,
        GlosaRecord.eps,
        GlosaRecord.tercero_nombre,
        GlosaRecord.eps_codigo,
        GlosaRecord.decision_eps,
        GlosaRecord.valor_recuperado,
    ).order_by(None):
        total += 1
        decision = (f.decision_eps or "").strip().upper()
        clave = personas.clave(f.auditor_email, f.gestor_nombre)
        if clave:  # las que no tienen gestor no son de nadie
            g = por_gestor.setdefault(
                clave,
                {
                    "gestor": _nombre_del_gestor(personas, clave, f.gestor_nombre),
                    "decisiones": 0,
                    "levantadas": 0,
                    "recuperado": 0.0,
                },
            )
            g["decisiones"] += 1
            g["levantadas"] += int(decision == "LEVANTADA")
            g["recuperado"] += float(f.valor_recuperado or 0)

        nombre = entidad_de(f)
        e = por_entidad.setdefault(nombre, {"entidad": nombre, "decisiones": 0, "ratificadas": 0})
        e["decisiones"] += 1
        e["ratificadas"] += int(decision == "RATIFICADA")

    recuperaron = sorted(
        (g for g in por_gestor.values() if g["recuperado"] > 0),
        key=lambda g: (-g["recuperado"], g["gestor"]),
    )[:5]
    ratifican = []
    for e in por_entidad.values():
        if e["decisiones"] >= MINIMO_DE_DECISIONES and e["ratificadas"]:
            e["ratificadas_pct"] = round(e["ratificadas"] / e["decisiones"] * 100, 1)
            ratifican.append(e)
    ratifican.sort(key=lambda e: (-e["ratificadas_pct"], -e["decisiones"], e["entidad"]))
    return {
        "decisiones": total,
        "recuperaron": recuperaron,
        "ratifican": ratifican[:5],
        "minimo_de_decisiones": MINIMO_DE_DECISIONES,
    }


def _avisos(plazos: dict, sin_gestor: int) -> list[dict]:
    """Lo que hay que mirar hoy. Dice cuántas y dónde verlas: no aconseja."""
    from app.services.vencimiento_dinamico import DIAS_HABILES_PARA_CONTESTAR

    avisos = []
    if plazos["vencidas"]:
        avisos.append(
            {
                "nivel": "critica",
                "titulo": _cuantas(plazos["vencidas"], "glosa vencida", "glosas vencidas"),
                "texto": f"Ya pasaron los {DIAS_HABILES_PARA_CONTESTAR} días hábiles para "
                "contestar. Están en Vencimientos.",
            }
        )
    if plazos["por_vencer"]:
        umbral = plazos["umbral_dias"]
        avisos.append(
            {
                "nivel": "alta",
                "titulo": _cuantas(
                    plazos["por_vencer"],
                    f"glosa vence en {umbral} días hábiles o menos",
                    f"glosas vencen en {umbral} días hábiles o menos",
                ),
                "texto": "Son las críticas. Están en Vencimientos.",
            }
        )
    if sin_gestor:
        avisos.append(
            {
                "nivel": "media",
                "titulo": _cuantas(
                    sin_gestor,
                    "glosa sin contestar no tiene gestor",
                    "glosas sin contestar no tienen gestor",
                ),
                "texto": "Se asignan con «Reasignar», en la ficha de la glosa, o con «Asignar "
                "a…» en el Historial con las glosas escogidas.",
            }
        )
    return avisos


def foto(
    db: Session,
    usuario: UsuarioRecord,
    *,
    dias_sin_entrar: int = DIAS_SIN_ENTRAR,
    dias_de_vieja: int = DIAS_DE_VIEJA,
    valor_alto: float = VALOR_ALTO,
) -> dict:
    """Todo lo que muestra el Mando, contado una sola vez."""
    from app.repositories.glosa_repository import _NO_OCULTA_POR_DUPLICADA
    from app.services import mi_dia, motor_vencimientos

    dias_sin_entrar = max(1, min(int(dias_sin_entrar or DIAS_SIN_ENTRAR), 365))
    dias_de_vieja = max(1, min(int(dias_de_vieja or DIAS_DE_VIEJA), 365))
    valor_alto = max(0.0, float(valor_alto or 0))
    ahora = ahora_utc()
    desde, hoy = gestion.mes_de_colombia()

    # ── El mes: la cuenta de Gestión ────────────────────────────────────
    mes = gestion.cifras_del_periodo(db, usuario, desde, hoy)

    # ── Lo abierto y los plazos: la cuenta de Inicio ────────────────────
    todas = db.query(GlosaRecord).filter(_NO_OCULTA_POR_DUPLICADA)
    todas, _ = bandeja._de_quien(db, usuario, todas, "todas")
    plazos = bandeja.abiertas_y_plazos(todas)
    umbral = plazos["umbral_dias"]

    # ── Los repartos: por estado, por gestor y las listas ───────────────
    personas = gestion._Personas(db)
    entidad_de = _NombresDeEntidad()
    por_estado: dict[str, dict] = {}
    por_gestor: dict[str, dict] = {}
    sin_contestar = {"glosas": 0, "valor": 0.0}
    alto_valor: list[dict] = []
    viejas: list[dict] = []
    corte_vieja = hoy - timedelta(days=dias_de_vieja)

    for g in (
        todas.filter(or_(~bandeja._cerrada(), bandeja.en_juego()))
        .with_entities(*_COLUMNAS)
        .order_by(None)
    ):
        abierta = not mi_dia._cerrada(g)
        falta_contestar = gestion.esta_sin_contestar(g.estado, g.workflow_state, g.radicado_en)
        dias = bandeja._dias(g) if motor_vencimientos.esta_en_juego(g) else None
        vencida = dias is not None and dias < 0
        critica = dias is not None and 0 <= dias <= umbral
        if not (abierta or falta_contestar or vencida or critica):
            continue
        valor = float(g.valor_objetado or 0)
        clave = personas.clave(g.auditor_email, g.gestor_nombre)
        llegada = gestion._dia_de_llegada(g.fecha_recepcion, g.creado_en)
        hace = (hoy - llegada).days if llegada else None

        fila = por_gestor.setdefault(
            clave,
            {
                "clave": clave,
                "gestor": _nombre_del_gestor(personas, clave, g.gestor_nombre),
                "correo": clave if "@" in clave else None,
                "abiertas": 0,
                "valor": 0.0,
                "sin_contestar": 0,
                "criticas": 0,
                "vencidas": 0,
            },
        )
        fila["vencidas"] += int(vencida)
        fila["criticas"] += int(critica)

        if abierta:
            fila["abiertas"] += 1
            fila["valor"] += valor
            crudo = (g.estado or "").strip().upper()
            e = por_estado.setdefault(
                crudo,
                {
                    "estado": crudo,
                    "nombre": nombre_del_estado(crudo),
                    "glosas": 0,
                    "valor": 0.0,
                    "mas_vieja_dias": None,
                },
            )
            e["glosas"] += 1
            e["valor"] += valor
            if hace is not None:
                e["mas_vieja_dias"] = max(e["mas_vieja_dias"] or 0, hace)

        if falta_contestar:
            fila["sin_contestar"] += 1
            sin_contestar["glosas"] += 1
            sin_contestar["valor"] += valor
            if llegada is not None and llegada <= corte_vieja:
                viejas.append(
                    {
                        "id": g.id,
                        "entidad": entidad_de(g),
                        "factura": g.factura or "",
                        "codigo": g.codigo_glosa or "",
                        "valor": valor,
                        "gestor": fila["gestor"] if clave else None,
                        "hace_dias": hace,
                    }
                )

        if (vencida or critica) and valor >= valor_alto:
            alto_valor.append(
                {
                    "id": g.id,
                    "entidad": entidad_de(g),
                    "factura": g.factura or "",
                    "codigo": g.codigo_glosa or "",
                    "valor": valor,
                    "gestor": fila["gestor"] if clave else None,
                    "dias_habiles": dias,
                }
            )

    sin_gestor = por_gestor.pop("", None)
    carga = sorted(
        por_gestor.values(),
        key=lambda f: (
            -f["vencidas"],
            -f["criticas"],
            -f["sin_contestar"],
            -f["abiertas"],
            f["gestor"],
        ),
    )

    # ── Los que tienen glosas sin contestar y no han entrado al motor ────
    con_trabajo = [f for f in carga if f["correo"] and f["sin_contestar"]]
    ultima = _ultima_entrada(db, [f["correo"] for f in con_trabajo])
    sin_entrar = []
    for f in con_trabajo:
        cuando = ultima.get(f["correo"])
        hace_dias = (ahora - cuando).days if cuando else None
        if cuando is None or hace_dias >= dias_sin_entrar:
            sin_entrar.append(
                {
                    "clave": f["clave"],
                    "gestor": f["gestor"],
                    "sin_contestar": f["sin_contestar"],
                    "dias_sin_entrar": hace_dias,
                    "ultima_vez": cuando.astimezone(TZ_BOGOTA).date().isoformat()
                    if cuando
                    else None,
                }
            )
    # Primero los que nunca han entrado; después, los que más días llevan.
    sin_entrar.sort(
        key=lambda f: (
            f["dias_sin_entrar"] is not None,
            -(f["dias_sin_entrar"] or 0),
            -f["sin_contestar"],
            f["gestor"],
        )
    )

    alto_valor.sort(key=lambda x: (-x["valor"], x["dias_habiles"], x["id"]))
    viejas.sort(key=lambda x: (-(x["hace_dias"] or 0), -x["valor"], x["id"]))
    estados = sorted(por_estado.values(), key=lambda e: (-e["valor"], -e["glosas"], e["nombre"]))
    sin_gestor = sin_gestor or {"abiertas": 0, "valor": 0.0, "sin_contestar": 0}

    return {
        "cuando": ahora.isoformat(),
        "mes": {
            "desde": mes["desde"],
            "hasta": mes["hasta"],
            "glosas": mes["totales"]["glosas"],
            "glosado": mes["totales"]["glosado"],
            "recuperado": mes["totales"]["recuperado"],
            "aceptado": mes["totales"]["aceptado"],
            "efectividad_pct": mes["totales"]["efectividad_pct"],
            "anuladas": mes["anuladas"]["glosas"],
        },
        "cargadas_hoy": _cargadas_hoy(db, hoy),
        "plazos": plazos,
        "sin_contestar": sin_contestar,
        "avisos": _avisos(plazos, int(sin_gestor["sin_contestar"])),
        "por_estado": estados,
        "por_gestor": carga[:TOPE_DE_GESTORES],
        "total_gestores": len(carga),
        "sin_gestor": {
            "abiertas": int(sin_gestor["abiertas"]),
            "valor": float(sin_gestor["valor"]),
            "sin_contestar": int(sin_gestor["sin_contestar"]),
        },
        "sin_entrar": sin_entrar[:TOPE_DE_LISTA],
        "total_sin_entrar": len(sin_entrar),
        "dias_sin_entrar": dias_sin_entrar,
        "viejas": viejas[:TOPE_DE_LISTA],
        "total_viejas": len(viejas),
        "dias_de_vieja": dias_de_vieja,
        "alto_valor": alto_valor[:TOPE_DE_LISTA],
        "total_alto_valor": len(alto_valor),
        "valor_alto": valor_alto,
        "decisiones_del_mes": _decisiones_del_mes(db, usuario, desde, hoy),
    }


# ════════ Pasar las glosas de un gestor a otro ═════════════════════════════


class NoSePuedePasar(ValueError):
    """Lo que se pidió no se puede hacer; el mensaje va tal cual a la pantalla."""


class SinCuentaParaRecibir(LookupError):
    """No hay una cuenta activa con el correo de quien las iba a recibir."""


#: Cuántas se pasan por vez, como mucho.
TOPE_POR_VEZ = 500


def pasar_de_gestor(
    db: Session,
    quien: UsuarioRecord,
    *,
    origen: str,
    destino: str,
    solo_sin_contestar: bool = True,
    limite: int = 100,
) -> dict:
    """Pasa a `destino` las glosas de `origen`, las más viejas primero.

    Es el botón «Pasar a otro» de «Carga por gestor». 11-11-2026 (prueba en
    vivo de «7 · Informes»), lo que cambió:
    - «pendientes» eran tres estados (RADICADA, EN_REVISION y BORRADOR), y una
      glosa recién importada no entraba. Ahora son las «sin contestar» de
      Gestión: las mismas que el Mando le cuenta a cada gestor;
    - `origen` es la persona de esa fila (`_Personas`): su correo y, si la
      glosa solo trae el nombre del Excel, ese nombre;
    - `destino` tiene que ser una cuenta activa. Antes se aceptaba cualquier
      texto, y un correo mal escrito dejaba las glosas sin dueño;
    - todo se guarda junto, con una anotación por glosa en el registro de
      actividad que dice de quién era (correo y nombre), para poder deshacerlo.
      Antes iba una confirmación por glosa: si algo fallaba a la mitad,
      quedaban unas pasadas y otras no.

    Como las demás asignaciones del motor, deja el correo de quien recibe en
    `auditor_email` y en `gestor_nombre`.
    """
    from app.repositories.glosa_repository import _NO_OCULTA_POR_DUPLICADA

    origen = (origen or "").strip()
    destino = (destino or "").strip().lower()
    if not origen or not destino:
        raise NoSePuedePasar("Falta decir de quién se pasan las glosas y a quién.")
    if origen.lower() == destino:
        raise NoSePuedePasar("Quien las recibe no puede ser la misma persona que las tiene.")
    cuenta = (
        db.query(UsuarioRecord)
        .filter(func.lower(func.trim(UsuarioRecord.email)) == destino, UsuarioRecord.activo == 1)
        .first()
    )
    if cuenta is None:
        raise SinCuentaParaRecibir(destino)
    limite = max(1, min(int(limite or 100), TOPE_POR_VEZ))

    q = db.query(GlosaRecord).filter(
        _NO_OCULTA_POR_DUPLICADA, gestion._Personas(db).condicion(origen)
    )
    if solo_sin_contestar:
        q = q.filter(gestion.sin_contestar())
    faltan = q.count()
    glosas = (
        q.options(
            load_only(
                GlosaRecord.id,
                GlosaRecord.auditor_email,
                GlosaRecord.gestor_nombre,
                GlosaRecord.valor_objetado,
            )
        )
        .order_by(GlosaRecord.creado_en.asc(), GlosaRecord.id.asc())
        .limit(limite)
        .all()
    )
    recibe = (cuenta.email or "").strip()
    valor = 0.0
    for g in glosas:
        db.add(
            AuditLogRecord(
                usuario_email=quien.email,
                usuario_rol=quien.rol,
                accion="REASIGNAR_DE_GESTOR",
                tabla="glosas",
                registro_id=g.id,
                campo="auditor_email",
                valor_anterior=f"correo={g.auditor_email or ''}; nombre={g.gestor_nombre or ''}"[
                    :500
                ],
                valor_nuevo=recibe,
                detalle="sin contestar" if solo_sin_contestar else "todas",
            )
        )
        g.auditor_email = recibe
        g.gestor_nombre = recibe
        valor += float(g.valor_objetado or 0)
    db.commit()
    return {
        "ok": True,
        "actualizadas": len(glosas),
        "quedan": max(0, faltan - len(glosas)),
        "limite": limite,
        "valor_movido": valor,
        "gestor_origen": origen,
        "gestor_destino": recibe,
        "solo_pendientes": bool(solo_sin_contestar),
    }
