"""Lo que está por vencer, cómo va su escrito y por dónde se radica (04-12-2026).

Yesid, 04-12-2026: «dígame cómo estamos de facturas próximas a vencer y cómo está en el
motor para radicarlas desde allá». Y, cuando se le contestó con el libro entero: «pero
solo las mías, las de Yesid» (G-70). Desde la nube no se ve el motor del PC: esto es lo
que arma el informe que él corre allá (`tools\\POR_VENCER.cmd`).

CUÁLES ENTRAN. Las que siguen contra el reloj, con la regla de Vencimientos y de Inicio
(`bandeja_glosas.en_juego`): ni radicadas en la entidad ni resueltas, y sin las copias
ocultas. La respondida que todavía no se radica SÍ entra: su plazo sigue corriendo, y es
la que está lista para salir. La vista «abiertas» de la Bandeja la deja por fuera.

De cada una dice:
- cuántos días hábiles le quedan, con la cuenta del motor (`vencimiento_dinamico`), y el
  VENCE del libro de Cartera cuando la glosa lo trae. Manda el que venza primero;
- cómo va su escrito: sin escrito, LISTO, NO LISTO, sin calificar, o cambió después de
  calificarlo; y cuántos renglones tienen ya su respuesta;
- por dónde se radica desde «Marcar radicada», con la misma regla de la ventana
  (`bandeja_glosas.canal_para_la_ventana`).

DE QUIÉN ES CADA FACTURA. La regla del motor (PN-65, `asignacion_de_facturas`): manda el
correo asignado y, si la glosa no tiene correo, el GESTOR del libro de Cartera. Lo que se
escribe en `gestor` se busca en el GESTOR guardado, en el nombre del usuario del motor
que tiene ese correo y en el correo. El informe dice siempre a quiénes incluyó: un
pedazo de nombre puede coincidir con dos personas, y eso no se puede quedar callado.

Solo lee. No trae el nombre del paciente ni su documento.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any, Optional

from sqlalchemy import and_, false, func, or_
from sqlalchemy.orm import Session

from app.models.db import ConceptoGlosaRecord, GlosaRecord, UsuarioRecord
from app.services import veredicto_guardado

DIAS_POR_DEFECTO = 10
TOPE_POR_DEFECTO = 400
#: Entre cuántos días hábiles se deja pedir. Más allá no hay plazo que mirar.
DIAS_MAXIMOS = 400
#: De a cuántas facturas se piden sus renglones.
TANDA = 500

SIN_GESTOR = "SIN GESTOR"

SIN_ESCRITO = "sin escrito"
LISTO = "LISTO"
NO_LISTO = "NO LISTO"
SIN_CALIFICAR = "sin calificar"
CAMBIO = "cambió después de calificarlo"


@dataclass(frozen=True)
class Dueno:
    """De quién son unas facturas, con la regla del motor."""

    #: El correo asignado, en minúsculas. Vacío si la glosa no tiene.
    correo: str
    #: El GESTOR del libro de Cartera, con un solo espacio entre palabras.
    gestor: str
    #: El nombre del usuario del motor que tiene ese correo. Vacío si no hay.
    usuario: str
    cuantas: int
    #: Los pares (correo, gestor) tal como están guardados. Con esos se filtra la
    #: consulta, sin arreglarles nada: así no se pierde una glosa por un espacio de más.
    guardados: tuple = ()

    @property
    def nombre(self) -> str:
        """Cómo se le dice en el informe."""
        if self.gestor and self.usuario and _normal(self.gestor) != _normal(self.usuario):
            return f"{self.gestor} (en el motor: {self.usuario})"
        return self.gestor or self.usuario or self.correo or SIN_GESTOR


@dataclass
class PorVencer:
    """Una factura que sigue contra el reloj."""

    glosa_id: int
    factura: str
    entidad: str
    gestor: str
    valor: float
    renglones: int
    contestados: int
    #: Los días hábiles que le quedan según el motor. 0: hoy es el último. Menos de 0: vencida.
    dias: Optional[int]
    vence: Optional[date]
    #: El VENCE del libro de Cartera, y los días hábiles hasta esa fecha.
    vence_cartera: Optional[date]
    dias_cartera: Optional[int]
    escrito: str
    respondida: bool
    estado: str
    canal: str
    #: Sale con un botón de «Marcar radicada» (correo del motor, robot o Salud Total).
    desde_la_bandeja: bool

    @property
    def manda(self) -> Optional[int]:
        """Los días que mandan: los del que venza primero entre el motor y Cartera."""
        cuentas = [d for d in (self.dias, self.dias_cartera) if d is not None]
        return min(cuentas) if cuentas else None

    @property
    def manda_cartera(self) -> bool:
        """El VENCE de Cartera es antes que el del motor (o es el único que hay)."""
        if self.dias_cartera is None:
            return False
        return self.dias is None or self.dias_cartera < self.dias


def _normal(texto: Optional[str]) -> str:
    """Sin mayúsculas, sin tildes y con un solo espacio entre palabras."""
    sin_tildes = "".join(
        c for c in unicodedata.normalize("NFKD", texto or "") if not unicodedata.combining(c)
    )
    return " ".join(sin_tildes.split()).lower()


def _dia(v: Any) -> Optional[date]:
    if isinstance(v, datetime):
        return v.date()
    return v if isinstance(v, date) else None


def dias_habiles_hasta(vence: Optional[date], hoy: date) -> Optional[int]:
    """Días hábiles de hoy a esa fecha, con el calendario del plazo del motor: 0 si es
    hoy (o un sábado, domingo o festivo pegado a hoy), negativo si ya pasó."""
    from app.services.vencimiento_dinamico import dias_habiles_entre

    if vence is None:
        return None
    if vence >= hoy:
        return dias_habiles_entre(hoy, vence)
    return -dias_habiles_entre(vence, hoy)


def ultimo_dia_a(dias: int, hoy: date) -> date:
    """El último día del calendario que queda a `dias` días hábiles de hoy, o a menos."""
    d = hoy
    if dias >= 0:
        while dias_habiles_hasta(d + timedelta(days=1), hoy) <= dias:
            d += timedelta(days=1)
        return d
    while dias_habiles_hasta(d, hoy) > dias:
        d -= timedelta(days=1)
    return d


def como_sale(canal: Optional[dict], correo: Optional[dict]) -> tuple[str, bool]:
    """Por dónde se radica, en pocas palabras, y si sale con un botón de la ventana.

    El mismo orden de la ventana de «Marcar radicada» (v2-bandeja.js): el robot, aunque la
    entidad también tenga correo; Salud Total; el correo del motor; y, donde el motor
    todavía no envía solo, lo que dice el canal."""
    if canal is None:
        return "no se pudo saber el canal", False
    robot = canal.get("robot")
    portal = (canal.get("portal") or "").replace("_", " ")
    modo = canal.get("modo") or ""
    if robot:
        return f"robot de {robot.get('nombre') or portal}, desde «Marcar radicada»", True
    if canal.get("salud_total"):
        return "«Subir a Salud Total», desde «Marcar radicada»", True
    if correo and correo.get("opcional"):
        return "en su plataforma; por correo desde el motor si la plataforma no deja", False
    if correo:
        con_excel = ", con el Excel de SANITAS" if canal.get("sanitas") else ""
        return f"correo desde el motor{con_excel}", True
    if modo == "ROBOT":
        return f"robot de {portal} con el Excel, desde «Radicar respuestas»", False
    if modo == "PERSONA":
        return f"a mano en {portal}: pide captcha o token", False
    if modo == "PORTAL" and portal == "GENESIS":
        return "GENESIS: su robot todavía corre aparte, no desde la ventana", False
    if modo == "PORTAL":
        return "a mano en su portal", False
    if modo == "CORREO":
        return "correo a mano: el motor no le arma el correo", False
    if modo == "FISICO":
        return "en físico", False
    return "la ficha de Cartera no dice por dónde", False


def _el_escrito(g: Any, contestados: int) -> str:
    """Cómo va el escrito de la factura, con el veredicto guardado y su huella, como en
    la lista de la Bandeja (`veredicto_guardado.leer`)."""
    from app.services.bandeja_glosas import _texto_plano, escrito_pendiente

    estado = veredicto_guardado.leer(g)["estado"]
    if estado == veredicto_guardado.ESCRITO_CAMBIO:
        return CAMBIO
    if estado == veredicto_guardado.LISTO:
        return LISTO
    if estado == veredicto_guardado.NO_LISTO:
        return NO_LISTO
    texto = _texto_plano(g.dictamen or "")
    if contestados or (texto and escrito_pendiente(texto) is None):
        return SIN_CALIFICAR
    return SIN_ESCRITO


# ── De quién es cada factura ─────────────────────────────────────────────


def contra_el_reloj(db: Session):
    """Las glosas que siguen contra el reloj, de todos los gestores. Es la base de «por
    vencer» y «vencidas» de Inicio (`bandeja_glosas.abiertas_y_plazos`)."""
    from app.repositories.glosa_repository import _NO_OCULTA_POR_DUPLICADA
    from app.services.bandeja_glosas import en_juego

    return db.query(GlosaRecord).filter(_NO_OCULTA_POR_DUPLICADA, en_juego())


def duenos_de_lo_que_corre(db: Session) -> list[Dueno]:
    """Los dueños de las facturas que siguen contra el reloj, con cuántas tiene cada uno.
    Dos consultas: las glosas agrupadas y los usuarios del motor."""
    grupos: dict[tuple[str, str], list] = {}
    for correo, gestor, cuantas in (
        contra_el_reloj(db)
        .with_entities(
            GlosaRecord.auditor_email, GlosaRecord.gestor_nombre, func.count(GlosaRecord.id)
        )
        .group_by(GlosaRecord.auditor_email, GlosaRecord.gestor_nombre)
    ):
        # «ANA  PRUEBA» y «ANA PRUEBA» son la misma persona; cada una se filtra tal cual.
        llave = ((correo or "").strip().lower(), " ".join((gestor or "").split()))
        grupo = grupos.setdefault(llave, [0, []])
        grupo[0] += int(cuantas or 0)
        grupo[1].append((correo, gestor))
    usuarios = {
        (correo or "").strip().lower(): " ".join((nombre or "").split())
        for correo, nombre in db.query(UsuarioRecord.email, UsuarioRecord.nombre)
    }
    duenos = [
        Dueno(correo, gestor, usuarios.get(correo, "") if correo else "", cuantas, tuple(pares))
        for (correo, gestor), (cuantas, pares) in grupos.items()
    ]
    return sorted(duenos, key=lambda d: (-d.cuantas, d.nombre))


def los_que_coinciden(duenos: list[Dueno], texto: str) -> list[Dueno]:
    """Los dueños en los que aparece lo escrito: en su nombre de informe (el GESTOR del
    libro o, sin él, «SIN GESTOR»), en el nombre del usuario del motor o en el correo. Sin
    mayúsculas ni tildes."""
    buscado = _normal(texto)
    if not buscado:
        return []
    return [
        d for d in duenos if any(buscado in _normal(x) for x in (d.nombre, d.usuario, d.correo))
    ]


def por_nombre(duenos: list[Dueno]) -> list[tuple[str, int]]:
    """Los dueños con su nombre de informe y cuántas tienen, de más a menos."""
    cuentas: dict[str, int] = {}
    for d in duenos:
        cuentas[d.nombre] = cuentas.get(d.nombre, 0) + d.cuantas
    return sorted(cuentas.items(), key=lambda par: (-par[1], par[0]))


def _de_esos(duenos: list[Dueno]):
    """Las glosas de esos dueños: las que tienen guardado alguno de sus pares, tal cual.
    Con un dato vacío, SQLAlchemy escribe «IS NULL» en vez de «= NULL»."""
    pares = [par for d in duenos for par in d.guardados]
    if not pares:
        return false()
    G = GlosaRecord
    return or_(*[and_(G.auditor_email == c, G.gestor_nombre == g) for c, g in pares])


# ── El informe ───────────────────────────────────────────────────────────


def lo_que_esta_por_vencer(
    db: Session,
    *,
    dias: int = DIAS_POR_DEFECTO,
    gestor: str = "",
    tope: int = TOPE_POR_DEFECTO,
    hoy: Optional[date] = None,
) -> dict:
    """Las facturas que siguen contra el reloj y a las que les quedan `dias` días hábiles
    o menos, con lo ya vencido, de la que vence primero a la que vence después.

    `gestor`: solo las de quien coincida con eso (`los_que_coinciden`). `entran` dice
    quiénes fueron; si no coincide nadie, `gestores` trae los que sí tienen facturas.

    `tope`: cuántas se leen como mucho. Se leen primero las más nuevas, así que el tope
    solo deja por fuera lo vencido hace más tiempo; `sin_mirar` dice cuántas fueron."""
    from app.core.tz import ahora_bogota
    from app.services import bandeja_glosas as bandeja
    from app.services.vencimiento_dinamico import dias_vivos, fecha_limite_de

    hoy = hoy or ahora_bogota().date()
    dias = max(-DIAS_MAXIMOS, min(int(dias), DIAS_MAXIMOS))
    tope = max(1, int(tope))
    consulta = contra_el_reloj(db)

    entran: list[tuple[str, int]] = []
    gestores: list[tuple[str, int]] = []
    if gestor.strip():
        duenos = duenos_de_lo_que_corre(db)
        suyos = los_que_coinciden(duenos, gestor)
        consulta = consulta.filter(_de_esos(suyos))
        entran = por_nombre(suyos)
        if not suyos:
            gestores = por_nombre(duenos)
        en_juego = sum(d.cuantas for d in suyos)
    else:
        en_juego = consulta.count()

    # Las que pueden estar vencidas o por vencer: por la cuenta del motor o por el VENCE
    # de Cartera. La cuenta exacta se hace abajo, factura por factura, y es la que manda:
    # si esta consulta trajera de más, lo que sobra no sale.
    limite = ultimo_dia_a(dias, hoy)
    por_cartera = and_(
        GlosaRecord.fecha_vencimiento.isnot(None),
        GlosaRecord.fecha_vencimiento < datetime.combine(limite + timedelta(days=1), time.min),
    )
    candidatas = consulta.filter(or_(bandeja.con_plazo_hasta(dias, hoy), por_cartera))
    fecha = func.coalesce(
        GlosaRecord.fecha_recepcion,
        GlosaRecord.fecha_radicacion_factura,
        GlosaRecord.fecha_vencimiento,
    )
    glosas = (
        candidatas.order_by(fecha.is_(None), fecha.desc(), GlosaRecord.id.desc()).limit(tope).all()
    )
    sin_mirar = max(0, candidatas.count() - len(glosas)) if len(glosas) >= tope else 0

    # Los renglones de cada factura y cuántos tienen ya su respuesta, en UNA consulta.
    # Por tandas: un SQLite viejo no recibe más de 999 datos en una consulta.
    cuentas: dict[int, tuple[int, int]] = {}
    ids = [g.id for g in glosas]
    for desde in range(0, len(ids), TANDA):
        for glosa_id, total, contestados in (
            db.query(
                ConceptoGlosaRecord.glosa_id,
                func.count(ConceptoGlosaRecord.id),
                func.count(ConceptoGlosaRecord.respondido_en),
            )
            .filter(ConceptoGlosaRecord.glosa_id.in_(ids[desde : desde + TANDA]))
            .group_by(ConceptoGlosaRecord.glosa_id)
        ):
            cuentas[glosa_id] = (int(total or 0), int(contestados or 0))

    canales: dict[tuple, tuple[str, bool]] = {}
    filas: list[PorVencer] = []
    for g in glosas:
        total, contestados = cuentas.get(g.id, (0, 0))
        vence_cartera = _dia(g.fecha_vencimiento)
        # El canal es de la entidad: se calcula una vez por cada una.
        llave = (g.eps or "", g.tercero_nombre or "", g.tercero_nit or "", g.eps_codigo or "")
        if llave not in canales:
            correo = bandeja.correo_de_la_glosa(g, None, con_el_motor=False)
            canal = bandeja.canal_para_la_ventana(db, g, correo, con_como_va=False)
            canales[llave] = como_sale(canal, correo)
        canal_dicho, con_boton = canales[llave]
        fila = PorVencer(
            glosa_id=g.id,
            factura=g.factura or "",
            entidad=bandeja.entidad_corta(bandeja._entidad(g)) or (g.eps or ""),
            gestor=" ".join((g.gestor_nombre or "").split())
            or (g.auditor_email or "").strip()
            or SIN_GESTOR,
            valor=float(g.valor_objetado or 0),
            renglones=total,
            contestados=contestados,
            dias=dias_vivos(g, hoy),
            vence=fecha_limite_de(g),
            vence_cartera=vence_cartera,
            dias_cartera=dias_habiles_hasta(vence_cartera, hoy),
            escrito=_el_escrito(g, contestados),
            respondida=bandeja._marcada_respondida(g),
            estado=(g.workflow_state or g.estado or "").strip().upper(),
            canal=canal_dicho,
            desde_la_bandeja=con_boton,
        )
        if fila.manda is not None and fila.manda <= dias:
            filas.append(fila)
    filas.sort(key=lambda f: (f.manda, f.entidad, f.factura))
    return {
        "hoy": hoy,
        "dias": dias,
        "gestor": gestor.strip(),
        "entran": entran,
        "gestores": gestores,
        "en_juego": en_juego,
        "sin_mirar": sin_mirar,
        "filas": filas,
    }
