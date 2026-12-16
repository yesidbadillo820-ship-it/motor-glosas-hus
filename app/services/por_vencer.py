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
- cuántos días hábiles le quedan. MANDA LA CUENTA DEL MOTOR, que parte de la recepción del
  DGH (`vencimiento_dinamico`). El VENCE del libro de Cartera sale como MARGEN: es la
  fecha para radicar. Lo decidió Yesid el 02-12-2026 (P-293): «Manda el DGH. El 9/12 [del
  libro] queda como margen: la respuesta se radica antes de esa fecha». Una factura cuyo
  margen cae en los días pedidos entra en el informe aunque al motor le queden más;
- cómo va su escrito: sin escrito, LISTO, NO LISTO, sin calificar, o cambió después de
  calificarlo; y cuántos renglones tienen ya su respuesta;
- por dónde se radica desde «Marcar radicada», con la misma regla de la ventana
  (`bandeja_glosas.canal_para_la_ventana`).

DE QUIÉN ES CADA FACTURA. La regla del motor (PN-65, `asignacion_de_facturas`): manda el
correo asignado y, si la glosa no tiene correo, el GESTOR del libro de Cartera. Lo que se
escribe en `gestor` se busca en el GESTOR guardado, en el nombre del usuario del motor
que tiene ese correo y en el correo. El informe dice siempre a quiénes incluyó: un
pedazo de nombre puede coincidir con dos personas, y eso no se puede quedar callado.

LO VENCIDO. Con el primer caso real (04-12-2026) salieron 4.401 glosas contra el reloj a
nombre de un solo gestor, casi todas de COOSALUD: se contestan en VCO y en el motor nunca
se cerraron (P-300). Por eso lo vencido se trata aparte:
- se CUENTA todo, por entidad, en una consulta (`vencidas`);
- en detalle salen solo las que vencieron en los últimos `atras` días hábiles.

CÓMO ESTÁ UNA FACTURA (`como_estan`). El plan de trabajo del 04-12-2026 nombra facturas
«sin constancia de radicación» y facturas que «ya se hicieron en el portal y falta dejar
anotadas». El informe de arriba solo trae las que siguen contra el reloj: de una que ya no
sale no dice si quedó radicada, ni con qué. Esta consulta sí: de cada factura que se le
pida dice si sigue contra el reloj (con su plazo, su escrito y su canal), si ya está
radicada (la fecha, el GI, por dónde salió y si la evidencia está en el disco, con la misma
cuenta del control de envíos), si quedó cerrada de otra manera, o si no está en el motor.

Solo lee. No trae el nombre del paciente ni su documento.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from types import SimpleNamespace
from typing import Any, Optional

from sqlalchemy import and_, false, func, not_, or_
from sqlalchemy.orm import Session

from app.models.db import ConceptoGlosaRecord, GlosaRecord, UsuarioRecord
from app.services import veredicto_guardado

DIAS_POR_DEFECTO = 10
#: De lo ya vencido, cuántos días hábiles hacia atrás salen en detalle.
ATRAS_POR_DEFECTO = 10
TOPE_POR_DEFECTO = 3000
#: Entre el VENCE de Cartera y el plazo del motor suele haber 2 días hábiles (P-293). Con
#: más de estos, una de las dos fechas de recepción está mal, y el informe lo avisa.
FECHAS_LEJOS = 3
#: Entre cuántos días hábiles se deja pedir. Más allá no hay plazo que mirar.
DIAS_MAXIMOS = 400
#: De a cuántas facturas se piden sus renglones.
TANDA = 500

SIN_GESTOR = "SIN GESTOR"

CONTRA_EL_RELOJ = "contra el reloj"
RADICADA = "radicada"
CERRADA = "cerrada"
NO_ESTA = "no está en el motor"
#: De a cuántas facturas se buscan en una consulta.
FACTURAS_POR_CONSULTA = 100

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
    #: El VENCE del libro de Cartera (el margen), y los días hábiles hasta esa fecha.
    vence_cartera: Optional[date]
    dias_cartera: Optional[int]
    #: Los días hábiles que hay entre las dos fechas. None si falta alguna.
    separacion: Optional[int]
    escrito: str
    respondida: bool
    estado: str
    canal: str
    #: Sale con un botón de «Marcar radicada» (correo del motor, robot o Salud Total).
    desde_la_bandeja: bool

    @property
    def manda(self) -> Optional[int]:
        """Los días que mandan: los del motor (P-293). Si el motor no tiene plazo para
        esta glosa, los del VENCE de Cartera, que es lo único que hay."""
        return self.dias if self.dias is not None else self.dias_cartera

    @property
    def primero(self) -> Optional[int]:
        """Los días del que venza primero entre el motor y el margen de Cartera. Con
        estos se decide si la factura entra en el informe."""
        cuentas = [d for d in (self.dias, self.dias_cartera) if d is not None]
        return min(cuentas) if cuentas else None

    @property
    def margen_pasado(self) -> bool:
        """El margen de Cartera ya pasó, y al plazo del motor todavía le quedan días."""
        return (
            self.dias is not None
            and self.dias_cartera is not None
            and self.dias_cartera < 0 <= self.dias
        )

    @property
    def fechas_lejos(self) -> bool:
        """Las dos fechas se llevan más de lo normal: una recepción está mal."""
        return self.separacion is not None and self.separacion > FECHAS_LEJOS


@dataclass(frozen=True)
class Cerrada:
    """Una glosa que ya no corre y que tampoco está radicada ante la entidad: levantada,
    aceptada, conciliada, archivada, anulada."""

    entidad: str
    estado: str
    valor: float


@dataclass
class DeLaFactura:
    """Cómo está hoy en el motor una factura que se pidió ver."""

    factura: str
    #: Sus glosas que siguen contra el reloj.
    corren: list
    #: Lo que ya salió para la entidad, como lo cuenta el control de envíos
    #: (`control_de_envios.Envio`): la glosa radicada o el envío del robot de «Subir Excel».
    radicadas: list
    cerradas: list
    #: Las copias ocultas de la caja de conceptos. No cuentan; se dicen si no hay más.
    ocultas: int = 0

    @property
    def situacion(self) -> str:
        """Lo que manda de la factura. Si una glosa suya todavía corre, la factura
        sigue contra el reloj, aunque otra ya esté radicada."""
        if self.corren:
            return CONTRA_EL_RELOJ
        if self.radicadas:
            return RADICADA
        return CERRADA if self.cerradas else NO_ESTA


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


def dias_habiles_entre_fechas(una: Optional[date], otra: Optional[date]) -> Optional[int]:
    """Los días hábiles que hay entre dos fechas, en cualquier orden."""
    from app.services.vencimiento_dinamico import dias_habiles_entre

    if una is None or otra is None:
        return None
    return dias_habiles_entre(min(una, otra), max(una, otra))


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
        # P-263: con «PROTEGER» en el nombre, el robot de GENESIS sí la toma (arriba).
        return "a mano en GENESIS: el nombre de la entidad no dice PROTEGER", False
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


def _nombre_de_la_entidad(eps: Any, tercero: Any, codigo: Any) -> str:
    """El nombre de la entidad como lo muestra la Bandeja."""
    from app.services import bandeja_glosas as bandeja

    glosa = SimpleNamespace(eps=eps, tercero_nombre=tercero, eps_codigo=codigo)
    return bandeja.entidad_corta(bandeja._entidad(glosa)) or str(eps or "") or "SIN ENTIDAD"


def todo_lo_vencido(consulta, hoy: date) -> dict:
    """Todo lo que ya venció por la cuenta del motor, contado por entidad en UNA consulta:
    cuántas, cuánta plata, y de la entidad que más tiene a la que menos. No depende del
    tope ni de cuántos días hacia atrás salgan en detalle."""
    from app.services import bandeja_glosas as bandeja

    G = GlosaRecord
    grupos: dict[str, list] = {}
    for eps, tercero, codigo, cuantas, valor in (
        consulta.filter(bandeja.con_plazo_hasta(-1, hoy))
        .with_entities(
            G.eps,
            G.tercero_nombre,
            G.eps_codigo,
            func.count(G.id),
            func.coalesce(func.sum(G.valor_objetado), 0),
        )
        .group_by(G.eps, G.tercero_nombre, G.eps_codigo)
    ):
        grupo = grupos.setdefault(_nombre_de_la_entidad(eps, tercero, codigo), [0, 0.0])
        grupo[0] += int(cuantas or 0)
        grupo[1] += float(valor or 0)
    por_entidad = sorted(
        ((nombre, cuantas, valor) for nombre, (cuantas, valor) in grupos.items()),
        key=lambda x: (-x[1], x[0]),
    )
    return {
        "cuantas": sum(cuantas for _, cuantas, _ in por_entidad),
        "valor": sum(valor for *_, valor in por_entidad),
        "por_entidad": por_entidad,
    }


def _las_filas(db: Session, glosas: list, hoy: date) -> list[PorVencer]:
    """Cada glosa con su plazo, su escrito y su canal, en el orden en que llegan."""
    from app.services import bandeja_glosas as bandeja
    from app.services.vencimiento_dinamico import dias_vivos, fecha_limite_de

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
        vence = fecha_limite_de(g)
        # El canal es de la entidad: se calcula una vez por cada una.
        llave = (g.eps or "", g.tercero_nombre or "", g.tercero_nit or "", g.eps_codigo or "")
        if llave not in canales:
            correo = bandeja.correo_de_la_glosa(g, None, con_el_motor=False)
            canal = bandeja.canal_para_la_ventana(db, g, correo, con_como_va=False)
            canales[llave] = como_sale(canal, correo)
        canal_dicho, con_boton = canales[llave]
        filas.append(
            PorVencer(
                glosa_id=g.id,
                factura=g.factura or "",
                entidad=_nombre_de_la_entidad(g.eps, g.tercero_nombre, g.eps_codigo),
                gestor=" ".join((g.gestor_nombre or "").split())
                or (g.auditor_email or "").strip()
                or SIN_GESTOR,
                valor=float(g.valor_objetado or 0),
                renglones=total,
                contestados=contestados,
                dias=dias_vivos(g, hoy),
                vence=vence,
                vence_cartera=vence_cartera,
                dias_cartera=dias_habiles_hasta(vence_cartera, hoy),
                separacion=dias_habiles_entre_fechas(vence_cartera, vence),
                escrito=_el_escrito(g, contestados),
                respondida=bandeja._marcada_respondida(g),
                estado=(g.workflow_state or g.estado or "").strip().upper(),
                canal=canal_dicho,
                desde_la_bandeja=con_boton,
            )
        )
    return filas


def lo_que_esta_por_vencer(
    db: Session,
    *,
    dias: int = DIAS_POR_DEFECTO,
    atras: int = ATRAS_POR_DEFECTO,
    gestor: str = "",
    entidad: str = "",
    tope: int = TOPE_POR_DEFECTO,
    hoy: Optional[date] = None,
) -> dict:
    """Las facturas que siguen contra el reloj: las que vencen en `dias` días hábiles o
    menos y las que vencieron en los últimos `atras`, de la que vence primero a la que
    vence después. Lo vencido hace más tiempo solo se cuenta (`vencidas`).

    `gestor`: solo las de quien coincida con eso (`los_que_coinciden`). `entran` dice
    quiénes fueron; si no coincide nadie, `gestores` trae los que sí tienen facturas.
    `entidad`: solo las de las entidades que tengan eso en el nombre.

    `tope`: cuántas se leen como mucho. Se leen primero las más nuevas, así que el tope
    solo deja por fuera lo vencido hace más tiempo; `sin_mirar` dice cuántas fueron."""
    from app.core.tz import ahora_bogota
    from app.services import bandeja_glosas as bandeja

    hoy = hoy or ahora_bogota().date()
    dias = max(-DIAS_MAXIMOS, min(int(dias), DIAS_MAXIMOS))
    atras = max(0, min(int(atras), DIAS_MAXIMOS))
    tope = max(1, int(tope))
    consulta = bandeja._de_la_entidad(contra_el_reloj(db), entidad)

    entran: list[tuple[str, int]] = []
    gestores: list[tuple[str, int]] = []
    if gestor.strip():
        duenos = duenos_de_lo_que_corre(db)
        suyos = los_que_coinciden(duenos, gestor)
        consulta = consulta.filter(_de_esos(suyos))
        entran = por_nombre(suyos)
        if not suyos:
            gestores = por_nombre(duenos)
    # Con el gestor y con la entidad que se pidieron: no la suma de todo lo del gestor.
    en_juego = consulta.count()

    vencidas = todo_lo_vencido(consulta, hoy)

    # Las candidatas: las que vencen pronto por la cuenta del motor o por el margen de
    # Cartera, sin las que el motor da por vencidas hace más de `atras` días hábiles. La
    # cuenta exacta se hace abajo, factura por factura, y es la que manda: si esta
    # consulta trajera de más, lo que sobra no sale.
    G = GlosaRecord
    limite = ultimo_dia_a(dias, hoy)
    por_cartera = and_(
        G.fecha_vencimiento.isnot(None),
        G.fecha_vencimiento < datetime.combine(limite + timedelta(days=1), time.min),
    )
    no_tan_vieja = not_(bandeja.con_plazo_hasta(-atras - 1, hoy))
    # La que el motor no puede contar (sin recepción y sin plazo guardado) entra con su
    # fecha de Cartera, que es la única que tiene.
    solo_cartera = and_(
        bandeja.sin_plazo_que_contar(),
        por_cartera,
        G.fecha_vencimiento >= datetime.combine(ultimo_dia_a(-atras, hoy), time.min),
    )
    candidatas = consulta.filter(
        or_(
            and_(or_(bandeja.con_plazo_hasta(dias, hoy), por_cartera), no_tan_vieja),
            solo_cartera,
        )
    )
    fecha = func.coalesce(G.fecha_recepcion, G.fecha_radicacion_factura, G.fecha_vencimiento)
    glosas = (
        candidatas.order_by(fecha.is_(None), fecha.desc(), GlosaRecord.id.desc()).limit(tope).all()
    )
    sin_mirar = max(0, candidatas.count() - len(glosas)) if len(glosas) >= tope else 0

    filas = [
        fila
        for fila in _las_filas(db, glosas, hoy)
        if fila.primero is not None and fila.primero <= dias and fila.manda >= -atras
    ]
    # Con el mismo plazo del motor, primero la que tiene el margen de Cartera más cerca.
    filas.sort(key=lambda f: (f.manda, f.primero, f.entidad, f.factura))
    return {
        "hoy": hoy,
        "dias": dias,
        "atras": atras,
        "gestor": gestor.strip(),
        "entidad": entidad.strip(),
        "vencidas": vencidas,
        "entran": entran,
        "gestores": gestores,
        "en_juego": en_juego,
        "sin_mirar": sin_mirar,
        "filas": filas,
    }


# ── Cómo está una factura ────────────────────────────────────────────────


def las_pedidas(facturas: list[str]) -> list[str]:
    """Las facturas que se pidieron, escritas como las guarda el motor, sin repetir y en
    el orden en que se pidieron: «HUS570942», «570942» y «HUS0000570942» son la misma."""
    from app.services.envios_factura import factura_canonica

    vistas: dict[str, None] = {}
    for factura in facturas:
        texto = (factura or "").strip()
        if texto:
            vistas.setdefault(factura_canonica(texto), None)
    return list(vistas)


def _lo_que_la_cierra(g: Any) -> str:
    """El estado por el que la glosa ya no corre, como está guardado."""
    from app.services.motor_vencimientos import ESTADOS_CERRADOS

    guardados = ((g.workflow_state or "").strip().upper(), (g.estado or "").strip().upper())
    return next((e for e in guardados if e in ESTADOS_CERRADOS), "")


def como_estan(db: Session, facturas: list[str], *, hoy: Optional[date] = None) -> dict:
    """Cómo está hoy en el motor cada factura pedida, en el orden en que se pidieron.

    De cada una: las glosas que siguen contra el reloj (con la misma ficha del informe),
    lo que ya salió para la entidad (del control de envíos: la glosa radicada o el envío
    del robot de «Subir Excel», que no marca la glosa) y las que quedaron cerradas de otra
    manera. Las copias ocultas no cuentan. No filtra por gestor: la ficha dice de quién
    es cada una."""
    from app.core.tz import ahora_bogota
    from app.repositories.glosa_repository import _NO_OCULTA_POR_DUPLICADA
    from app.services import control_de_envios
    from app.services.envios_factura import factura_canonica
    from app.services.grabadora_glosas import digitos_de_factura
    from app.services.radicacion_eps import esta_radicada_ante_la_entidad

    hoy = hoy or ahora_bogota().date()
    fichas = {f: DeLaFactura(f, [], [], []) for f in las_pedidas(facturas)}
    if not fichas:
        return {"hoy": hoy, "facturas": []}
    # Se busca por el número sin los ceros de adelante: así termina la factura guardada,
    # se haya escrito con ceros o sin ellos.
    finales = sorted({digitos_de_factura(f) for f in fichas})

    G = GlosaRecord
    suyas: list = []
    for desde in range(0, len(finales), FACTURAS_POR_CONSULTA):
        tanda = finales[desde : desde + FACTURAS_POR_CONSULTA]
        suyas += [
            g
            for g in db.query(G)
            .filter(or_(*[G.factura.like(f"%{final}") for final in tanda]))
            .order_by(G.id.asc())
            # «…1570942» también termina en «570942»: se compara la factura entera.
            if factura_canonica(g.factura or "") in fichas
        ]

    ids = [g.id for g in suyas]
    visibles: set[int] = set()
    corren: set[int] = set()
    for desde in range(0, len(ids), TANDA):
        tanda = ids[desde : desde + TANDA]
        visibles |= {i for (i,) in db.query(G.id).filter(G.id.in_(tanda), _NO_OCULTA_POR_DUPLICADA)}
        # La misma regla del informe: sin las copias ocultas y sin lo radicado o resuelto.
        corren |= {i for (i,) in contra_el_reloj(db).filter(G.id.in_(tanda)).with_entities(G.id)}

    fila_de = {f.glosa_id: f for f in _las_filas(db, [g for g in suyas if g.id in corren], hoy)}
    for g in suyas:
        ficha = fichas[factura_canonica(g.factura or "")]
        if g.id not in visibles:
            ficha.ocultas += 1
        elif g.id in corren:
            ficha.corren.append(fila_de[g.id])
        elif not esta_radicada_ante_la_entidad(g):
            ficha.cerradas.append(
                Cerrada(
                    entidad=_nombre_de_la_entidad(g.eps, g.tercero_nombre, g.eps_codigo),
                    estado=_lo_que_la_cierra(g),
                    valor=float(g.valor_objetado or 0),
                )
            )
    # Lo radicado, con la cuenta del control de envíos: la fecha, el GI, el canal y la
    # evidencia. Trae también lo que envió el robot de «Subir Excel», que no marca la glosa.
    for envio in control_de_envios.armar(db, facturas=list(fichas)).envios:
        fichas[factura_canonica(envio.factura)].radicadas.append(envio)
    return {"hoy": hoy, "facturas": list(fichas.values())}
