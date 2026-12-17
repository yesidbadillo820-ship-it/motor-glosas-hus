"""«🤖 Radicar en el portal» desde la ventana de «Marcar radicada» (27-11-2026).

Yesid, 27-11-2026, después del robot de FOMAG: «pero es que la idea es que todas queden
como hicimos proteger que desde hay mismo el boton de marcar radicada se envie la
respuesta sin entrar a otros lados», y enseguida: «no solo fomag quiere que todas las
entidades quden como proteger».

Donde el robot ESCRIBE la respuesta en el portal
(`radicacion_eps.PORTALES_QUE_ESCRIBEN_LA_RESPUESTA`: FOMAG, en Horus, y desde el
03-12-2026 SIMED, el del Dispensario), la ventana de «Marcar radicada» lo lanza para ESA
glosa, sin pasar por «Radicar respuestas»:

1. `pedir_al_robot` la manda al libro de radicación, con los escudos de siempre
   (`radicacion_eps.encolar`), y le pide al PC el robot con la glosa y el GI en los
   datos de la corrida. El robot no cambia: al reclamar, `radicacion_eps.reclamar_una`
   lee de la corrida qué glosa pidió la ventana (`glosa_que_pidio_la_ventana`) y no toma
   otra.
2. `como_va`: la ventana pregunta cada pocos segundos cómo va la corrida y el libro.
3. `al_confirmar_el_portal`: cuando el portal confirma (`confirmar_radicada`), la glosa
   queda radicada con el GI y se arma la carpeta del GI con el pantallazo del portal y el
   PDF que subió el robot (G-58), como en el envío por correo (P-258).

El ensayo (`ensayo=True`) llena el formulario del portal y no guarda: no toca el libro.

Lo que el robot corre sigue sus reglas (G-59): una glosa por vez, el pantallazo de lo
que quedó, y si el portal no confirma, la glosa queda dudosa para que la mire una persona.
"""

from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Optional

from app.core.logging_utils import logger
from app.models.db import (
    RAD_PENDIENTE,
    AgentePCRecord,
    AuditLogRecord,
    GlosaRecord,
    RadicacionEpsRecord,
    TrabajoBotRecord,
)

#: Sin latido en este tiempo, el PC del robot está apagado. Es el mismo número de
#: `app/api/routers/bots.py` (SEGUNDOS_PARA_DARLO_POR_APAGADO); una prueba lo exige.
SEGUNDOS_SIN_LATIDO = 90

#: Lo más que la ventana muestra del motivo del robot. 17-12-2026, HUS0000582761: con 600
#: letras se cortaba la lista de las 96 objeciones del SIMED y no se veía lo del motor.
LARGO_DEL_MOTIVO = 2000

#: Cómo se llama el portal en la ventana.
NOMBRE_DEL_PORTAL = {
    "FOMAG": "Horus (FOMAG)",
    "SIMED": "SIMED (Dispensario)",
    "DUSAKAWI": "SIE (DUSAKAWI)",
    "GENESIS": "GENESIS (PROTEGER)",
}

#: Lo que la persona tiene que hacer mientras corre el robot, por portal.
LO_QUE_HACE_LA_PERSONA = {
    "FOMAG": (
        "Si Horus pide «No soy un robot», el robot abre su ventana en el PC con el usuario "
        "y la clave puestos: márquelo ahí. Espera 4 minutos."
    ),
    "SIMED": (
        "El robot entra al SIMED con el usuario y la clave guardados en el PC (SIMED_USER y "
        "SIMED_PASSWORD): no hay que hacer nada en la ventana. Si una objeción acepta plata, "
        "no la radica: en el SIMED eso pide la nota crédito."
    ),
    "DUSAKAWI": (
        "El robot entra a SIE con el usuario y la clave guardados en el PC (DUSAKAWI_USER y "
        "DUSAKAWI_PASSWORD): no hay que hacer nada en la ventana. Hoy radica la extemporánea "
        "(RE9502, «Glosa 996 (GI = 0)» en SIE), con la misma observación en todos los "
        "renglones; otra respuesta queda para una persona."
    ),
    # P-263 (09-12-2026): el robot no tiene la clave de GENESIS. Usa la sesión del Chrome
    # que la persona abrió con ABRIR_CHROME_GENESIS.cmd, como el piloto del 25-11.
    "GENESIS": (
        "Antes de oprimir el botón, abra en el PC el Chrome de GENESIS (tools\\"
        "ABRIR_CHROME_GENESIS.cmd, sesión normal) y entre con su usuario: el robot usa esa "
        "sesión y nunca ve la clave. El robot busca la NG de la factura, llena «Gestionar "
        "Glosa» con el escrito, lo aceptado, el CUV, el PDF y el RIPS que le da el motor, y "
        "guarda. Hoy radica las glosas de un solo servicio en GENESIS; las demás quedan para "
        "una persona."
    ),
}

#: La corrida que todavía no termina.
_CORRIDA_ABIERTA = ("PENDIENTE", "RECLAMADO")

ACCION_PEDIDO = "ROBOT_DESDE_LA_VENTANA"
#: G-79: la radicación que el gestor decidió hacer con el escrito NO LISTO.
ACCION_NO_LISTA = "RADICADA_NO_LISTA_POR_DECISION_DEL_GESTOR"
#: Lo que cabe del motivo NO LISTO en los parámetros de la corrida.
MOTIVO_NO_LISTO_EN_LA_CORRIDA = 600


class NoSePuede(Exception):
    """No se le pide nada al robot: se dice por qué y qué hacer."""

    def __init__(self, mensaje: str, motivo: str = "NO_SE_PUEDE") -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.motivo = motivo


def _datos_de(corrida: Any) -> dict[str, Any]:
    try:
        datos = json.loads(getattr(corrida, "parametros", None) or "{}")
    except (TypeError, ValueError):
        return {}
    return datos if isinstance(datos, dict) else {}


def glosa_que_pidio_la_ventana(corrida: Any) -> Optional[int]:
    """La glosa que la ventana le pidió a esta corrida del robot, o None (la corrida de
    «Radicar respuestas», que toma las del libro en orden). El ensayo no cuenta: no
    reclama nada del libro."""
    datos = _datos_de(corrida)
    if str(datos.get("ensayo") or "").strip() in ("1", "true", "True", "si", "sí"):
        return None
    try:
        return int(str(datos.get("glosa_id") or "").strip())
    except ValueError:
        return None


def _es_si(valor: Any) -> bool:
    return str(valor or "").strip().lower() in ("1", "true", "si", "sí")


def la_pidio_aunque_no_listo(corrida: Any, glosa_id: Any) -> bool:
    """¿El gestor pidió esta glosa al robot con «Radicar igual» (G-79)?

    Solo vale para la glosa que la ventana le pidió a ESTA corrida: la decisión es de
    una persona, sobre una factura, y no se extiende a las demás del libro."""
    if corrida is None or glosa_id is None:
        return False
    if glosa_que_pidio_la_ventana(corrida) != glosa_id:
        return False
    return _es_si(_datos_de(corrida).get("aunque_no_listo"))


def portal_de_la_glosa(glosa: Any) -> str:
    """El portal de la glosa, como lo calcula el libro al encolarla (`encolar`)."""
    from app.services.radicacion_eps import portal_de

    return portal_de(getattr(glosa, "eps", "") or "")


def robot_de_la_glosa(db: Any, glosa: Any, *, con_como_va: bool = True) -> Optional[dict]:
    """El robot que puede radicar esta glosa desde la ventana, o None.

    Solo donde el robot escribe la respuesta: FOMAG, SIMED desde el 03-12-2026, y DUSAKAWI
    (SIE) y GENESIS (PROTEGER, P-263) desde el 09-12-2026. En
    COOSALUD y Mutual Ser el robot cierra la respuesta que ya cargó el bot de
    respuestas, en paquete: desde la ventana no tendría qué cerrar."""
    from app.services.radicacion_eps import BOT_DEL_PORTAL, PORTALES_QUE_ESCRIBEN_LA_RESPUESTA

    portal = portal_de_la_glosa(glosa)
    if portal not in PORTALES_QUE_ESCRIBEN_LA_RESPUESTA or portal not in BOT_DEL_PORTAL:
        return None
    salida = {
        "portal": portal,
        "nombre": NOMBRE_DEL_PORTAL.get(portal, portal),
        "bot_id": BOT_DEL_PORTAL[portal],
        "ensayo": True,
        "persona": LO_QUE_HACE_LA_PERSONA.get(portal, ""),
        **lo_que_falta_para_radicar(glosa),
    }
    if con_como_va:
        salida["como_va"] = como_va(db, glosa)
    return salida


def lo_que_falta_para_radicar(glosa: Any) -> dict:
    """Lo que la ventana dice antes de «Radicar»: el libro solo radica lo que una
    persona dejó RESPONDIDA (escudo de la V2, `motivo_no_radicable`).

    27-11-2026, el ensayo de la HUS0000580849: estaba en BORRADOR. El robot lo dijo
    en el PC, y la ventana no lo decía antes del clic. Ahora lo dice, y si la glosa se
    puede marcar respondida (no es un borrador del piloto automático, que se libera),
    la ventana trae el botón: es la misma transición de «Marcar respondida». El ensayo
    no la necesita. Sin consultas a la base: solo el estado de la glosa."""
    from app.services.auto_pilot_worker import ESTADO_CUARENTENA
    from app.services.radicacion_eps import ESTADO_GLOSA_EXIGIDO, esta_radicada_ante_la_entidad

    estado = (getattr(glosa, "workflow_state", "") or "").strip().upper()
    if esta_radicada_ante_la_entidad(glosa) or estado == ESTADO_GLOSA_EXIGIDO:
        return {"estado": estado, "falta": "", "puede_marcar_respondida": False}
    if estado == ESTADO_CUARENTENA:
        return {
            "estado": estado,
            "falta": (
                "Es un borrador del piloto automático: libérelo primero («Liberar»). El "
                "ensayo sí se puede."
            ),
            "puede_marcar_respondida": False,
        }
    return {
        "estado": estado,
        "falta": (
            f"La glosa está en {estado or 'un estado sin nombre'}: para que el robot la "
            "radique tiene que estar respondida. Márquela respondida aquí mismo. El ensayo "
            "sí se puede."
        ),
        "puede_marcar_respondida": True,
    }


def _corrida_de_la_glosa(db: Any, bot_id: str, glosa_id: int) -> Optional[TrabajoBotRecord]:
    """La última corrida del robot que pidió la ventana para esta glosa. El JSON de los
    datos lo escribe `cola_bots.encolar` con `json.dumps`: «"glosa_id": "123"», con la
    comilla de cierre, para que la 12 no encuentre la 123."""
    return (
        db.query(TrabajoBotRecord)
        .filter(TrabajoBotRecord.bot_id == bot_id)
        .filter(TrabajoBotRecord.parametros.like(f'%"glosa_id": "{int(glosa_id)}"%'))
        .order_by(TrabajoBotRecord.id.desc())
        .first()
    )


def hay_un_pc(db: Any) -> bool:
    """¿Algún PC con el agente de bots dio señales de vida hace poco?"""
    from app.core.tz import a_utc, ahora_utc

    fila = (
        db.query(AgentePCRecord)
        .filter(AgentePCRecord.ultima_consulta.isnot(None))
        .order_by(AgentePCRecord.ultima_consulta.desc())
        .first()
    )
    if fila is None:
        return False
    return ahora_utc() - a_utc(fila.ultima_consulta) <= timedelta(seconds=SEGUNDOS_SIN_LATIDO)


def _iso(fecha: Any) -> Optional[str]:
    from app.core.tz import a_utc

    return a_utc(fecha).isoformat() if fecha else None


def como_va(db: Any, glosa: Any) -> dict:
    """Lo que la ventana muestra mientras corre el robot: la corrida, la fila del libro,
    si hay un PC escuchando, y si la glosa ya quedó radicada y con su carpeta."""
    from app.services.radicacion_eps import BOT_DEL_PORTAL, esta_radicada_ante_la_entidad

    bot_id = BOT_DEL_PORTAL.get(portal_de_la_glosa(glosa), "")
    libro = (
        db.query(RadicacionEpsRecord)
        .filter(RadicacionEpsRecord.glosa_id == glosa.id)
        .order_by(RadicacionEpsRecord.id.desc())
        .first()
    )
    corrida = _corrida_de_la_glosa(db, bot_id, glosa.id) if bot_id else None
    carpeta = (
        db.query(AuditLogRecord)
        .filter(AuditLogRecord.tabla == "historial")
        .filter(AuditLogRecord.registro_id == glosa.id)
        .filter(AuditLogRecord.accion == "CARPETA_GI")
        .order_by(AuditLogRecord.id.desc())
        .first()
    )
    datos = _datos_de(corrida)
    return {
        "hay_un_pc": hay_un_pc(db),
        "radicada": esta_radicada_ante_la_entidad(glosa),
        "numero_radicado": glosa.numero_radicado or "",
        "libro": (
            {
                "id": libro.id,
                "estado": libro.estado or "",
                "radicado_numero": libro.radicado_numero or "",
                "ultimo_error": (libro.ultimo_error or "")[:LARGO_DEL_MOTIVO],
                "radicado_en": _iso(libro.radicado_en),
            }
            if libro is not None
            else None
        ),
        "corrida": (
            {
                "id": corrida.id,
                "estado": corrida.estado or "",
                "progreso": (corrida.progreso or "")[:300],
                "error": (corrida.error or "")[:LARGO_DEL_MOTIVO],
                "ensayo": glosa_que_pidio_la_ventana(corrida) is None,
                "gi": str(datos.get("gi") or ""),
                "creado_en": _iso(corrida.creado_en),
                "terminado_en": _iso(corrida.terminado_en),
            }
            if corrida is not None
            else None
        ),
        "carpeta": (
            {"gi": carpeta.valor_nuevo or "", "detalle": (carpeta.detalle or "")[:600]}
            if carpeta is not None
            else None
        ),
    }


def pedir_al_robot(
    db: Any,
    glosa: GlosaRecord,
    usuario: Any,
    consecutivo: Optional[str],
    *,
    ensayo: bool = False,
    aunque_no_listo: bool = False,
) -> dict:
    """Le pide al PC el robot del portal para ESTA glosa. Con `ensayo`, el ensayo sin
    guardar; si no, la radicación de verdad con el GI que dio el gestor.

    Con `aunque_no_listo` (G-79, 17-12-2026), el gestor decidió radicarla aunque el
    escrito esté NO LISTO. Yesid: «SI ESTAN MAL QUE ESTE MAL ESA MERDA ASI LAS VOY A
    ENVIAR». Se saltan solo los frenos de calidad; la decisión, con su motivo, viaja
    en la corrida (`la_pidio_aunque_no_listo`) y queda anotada al radicar.

    Levanta `NoSePuede` con el motivo para el gestor, y `carpeta_del_gi.DatoMalo` si el
    GI no tiene la forma de un GI. No abre ningún navegador aquí: eso lo hace el PC."""
    from app.repositories.audit_repository import AuditRepository
    from app.services import bots_hus, cola_bots
    from app.services import carpeta_del_gi as cg
    from app.services.radicacion_eps import (
        encolar,
        esta_radicada_ante_la_entidad,
        motivo_no_radicable,
        volver_a_mandar_al_robot,
    )

    robot = robot_de_la_glosa(db, glosa, con_como_va=False)
    if robot is None:
        raise NoSePuede(
            f"{glosa.eps or 'Esta entidad'}: el motor no tiene un robot que escriba la "
            "respuesta en su portal. Radíquela como siempre y deje aquí la evidencia.",
            motivo="SIN_ROBOT",
        )
    bot = bots_hus.obtener(robot["bot_id"])
    if bot is None:  # pragma: no cover — el catálogo y BOT_DEL_PORTAL van juntos
        raise NoSePuede(f"No está el robot «{robot['bot_id']}» en el catálogo.", "SIN_ROBOT")
    viva = _corrida_de_la_glosa(db, bot.id, glosa.id)
    if viva is not None and (viva.estado or "") in _CORRIDA_ABIERTA:
        raise NoSePuede(
            f"El robot ya tiene esta glosa (corrida {viva.id}, {viva.estado.lower()}). Espere "
            "a que termine: la ventana dice cómo va.",
            motivo="YA_CORRE",
        )
    no_listo = ""
    if ensayo:
        parametros = {"ensayo": "1", "factura": glosa.factura or "", "glosa_id": str(glosa.id)}
        gi = ""
    else:
        gi = cg.consecutivo_valido(consecutivo)
        if esta_radicada_ante_la_entidad(glosa):
            raise NoSePuede(
                f"Ya está radicada ante la entidad (N° {glosa.numero_radicado or 'sin número'}).",
                motivo="YA_RADICADA",
            )
        if aunque_no_listo:
            # Lo que la habría frenado: queda escrito en la corrida y en la radicación.
            no_listo = motivo_no_radicable(db, glosa) or ""
        parte = encolar(
            db,
            [glosa.id],
            pedido_por=str(getattr(usuario, "email", "") or ""),
            rol=str(getattr(usuario, "rol", "") or ""),
            aunque_no_listo=aunque_no_listo,
        )
        if parte["rechazadas"]:
            motivo = parte["rechazadas"][0]["motivo"]
            # G-79: si lo que la frena es la calidad del escrito, el gestor puede decidir
            # radicarla igual. La ventana ofrece el botón con este código.
            de_calidad = not aunque_no_listo and not motivo_no_radicable(
                db, glosa, aunque_no_listo=True
            )
            raise NoSePuede(
                f"No se le pidió al robot: {motivo}",
                motivo="NO_LISTO" if de_calidad else "NO_RADICABLE",
            )
        fila = (
            db.query(RadicacionEpsRecord)
            .filter(RadicacionEpsRecord.glosa_id == glosa.id)
            .order_by(RadicacionEpsRecord.id.desc())
            .first()
        )
        # 27-11-2026 (auditoría del día): la que quedó para una persona (el captcha que
        # nadie marcó, o la que entró cuando FOMAG no tenía robot) vuelve a la cola, porque
        # la pide una persona. La dudosa no: esa se resuelve mirando el portal.
        volver_a_mandar_al_robot(db, fila, str(getattr(usuario, "email", "") or ""), glosa)
        if fila is None or fila.estado != RAD_PENDIENTE:
            estado = (fila.estado if fila is not None else "") or "sin fila"
            raise NoSePuede(
                f"En el libro de radicación esta glosa está «{estado}», no esperando al robot. "
                + (
                    "Una persona tiene que mirar en el portal si quedó: resuélvalo en «Radicar "
                    "respuestas» (dudosas)."
                    if estado in ("EN_PORTAL_SIN_CONFIRMAR", "VERIFICAR_MANUAL")
                    else "Mírela en «Radicar respuestas»."
                ),
                motivo="EN_EL_LIBRO",
            )
        parametros = {"limite": "1", "glosa_id": str(glosa.id), "gi": gi}
        if no_listo:
            parametros["aunque_no_listo"] = "1"
            parametros["motivo_no_listo"] = no_listo[:MOTIVO_NO_LISTO_EN_LA_CORRIDA]
    t = cola_bots.encolar(
        db,
        bot,
        parametros,
        usuario,
        progreso=(
            "En cola: ensayo pedido desde «Marcar radicada»"
            if ensayo
            else "En cola: pedido desde «Marcar radicada»"
        ),
    )
    AuditRepository(db).registrar(
        usuario_email=usuario.email,
        usuario_rol=usuario.rol,
        accion=ACCION_PEDIDO,
        tabla="historial",
        registro_id=glosa.id,
        campo="trabajo_bot_id",
        valor_anterior=None,
        valor_nuevo=str(t.id),
        detalle=(
            f"{'Ensayo sin guardar' if ensayo else 'Radicar con el ' + gi} en {robot['nombre']}: "
            f"factura {glosa.factura or '-'}, corrida {t.id} del robot {bot.id}."
            + (
                f" Con el escrito NO LISTO PARA RADICAR, por decisión de {usuario.email} "
                f"(G-79): {no_listo}"
                if no_listo
                else ""
            )
        )[:2000],
    )
    return {
        "trabajo_id": t.id,
        "ensayo": ensayo,
        "gi": gi,
        "portal": robot["portal"],
        "nombre": robot["nombre"],
        "como_va": como_va(db, glosa),
    }


#: Lo que el robot deja como comprobante: un pantallazo, de un tamaño normal.
_PANTALLAZO = (".png", ".jpg", ".jpeg")
PESO_MAXIMO_DEL_PANTALLAZO = 15 * 1024 * 1024


def es_un_pantallazo(ruta: Path) -> bool:
    """¿La ruta que mandó el PC es un pantallazo que se puede copiar a la carpeta del GI?

    La ruta llega del agente del PC (`confirmar_radicada`). El motor no copia a la
    carpeta del GI, que baja en un ZIP, nada que no sea una imagen de tamaño normal:
    así esa ruta no sirve para sacar otro archivo del equipo."""
    if ruta.suffix.lower() not in _PANTALLAZO:
        return False
    try:
        return not ruta.exists() or ruta.stat().st_size <= PESO_MAXIMO_DEL_PANTALLAZO
    except OSError:
        return False


def _quien_lo_pidio(db: Any, corrida: Any) -> Any:
    """La persona que pidió la corrida, o el robot si no se encuentra."""
    from sqlalchemy import func

    from app.models.db import UsuarioRecord

    correo = (getattr(corrida, "pedido_por", "") or "").strip()
    if correo:
        u = (
            db.query(UsuarioRecord)
            .filter(func.lower(UsuarioRecord.email) == correo.lower())
            .first()
        )
        if u is not None:
            return u
    from app.services.radicacion_eps import ACTOR_BOT

    return SimpleNamespace(email=correo or ACTOR_BOT, rol="SISTEMA", nombre=None)


def al_confirmar_el_portal(db: Any, fila: RadicacionEpsRecord, glosa: GlosaRecord) -> None:
    """El portal confirmó lo que radicó el robot. Si la corrida la pidió la ventana con
    un GI, la glosa queda radicada con el GI (P-257) y se arma la carpeta del GI con el
    pantallazo del portal y el PDF que subió el robot (G-58).

    Nunca tumba la confirmación del robot: si algo falla, queda en el registro y en la
    auditoría, y la carpeta se arma después con «Carpeta del GI»."""
    from app.core.tz import ahora_utc
    from app.repositories.audit_repository import AuditRepository
    from app.services import carpeta_del_gi as cg
    from app.services.envio_de_la_respuesta import _en_colombia
    from app.services.pdf_radicable import pdf_radicable
    from app.services.radicacion_eps import dejar_radicada

    corrida = db.get(TrabajoBotRecord, fila.trabajo_bot_id) if fila.trabajo_bot_id else None
    if corrida is None or glosa_que_pidio_la_ventana(corrida) != glosa.id:
        return
    gi = str(_datos_de(corrida).get("gi") or "").strip()
    if not gi:
        return
    quien = _quien_lo_pidio(db, corrida)
    nombre = NOMBRE_DEL_PORTAL.get(fila.portal or "", fila.portal or "el portal")
    hora = _en_colombia(fila.radicado_en or ahora_utc())
    # 27-11-2026 (FOMAG HUS0000580849): el robot la dejó dudosa, y Yesid la radicó él
    # en Horus. «Sí quedó» la confirma, pero no la radicó el robot: lo verificó una
    # persona (`resolver_verificacion`), y así se dice.
    verifico = str(getattr(fila, "verificado_por", "") or "").strip()
    if verifico:
        quien = _quien_lo_pidio(db, SimpleNamespace(pedido_por=verifico))
    if gi.upper() in (glosa.radicado_observacion or "").upper():
        # Una persona ya la marcó radicada y armó la carpeta de este GI (la ventana, «¿La
        # radicó usted a mano?»): no se vuelve a marcar ni se repite la carpeta.
        AuditRepository(db).registrar(
            usuario_email=quien.email,
            usuario_rol=quien.rol,
            accion="CARPETA_GI_YA_ESTABA",
            tabla="historial",
            registro_id=glosa.id,
            campo="consecutivo_gi",
            valor_anterior=None,
            valor_nuevo=gi,
            detalle=(
                f"La glosa ya estaba radicada con la carpeta de {gi}, que armó una persona. "
                f"El libro de radicación queda radicado (radicado {fila.radicado_numero}) sin "
                "volver a marcarla ni repetir la carpeta."
            ),
        )
        return
    if verifico:
        nota = (
            f"Quedó radicada en {nombre}: lo verificó {verifico} el "
            f"{hora.strftime('%d/%m/%Y')} a las {hora.strftime('%H:%M')} (radicado "
            f"{fila.radicado_numero}). El robot la había intentado desde «Marcar radicada» "
            f"(corrida {corrida.id}) y no la pudo confirmar."
        )
    else:
        nota = (
            f"Radicada por el robot en {nombre} el {hora.strftime('%d/%m/%Y')} a las "
            f"{hora.strftime('%H:%M')}: radicado {fila.radicado_numero}. La pidió "
            f"{quien.email} desde «Marcar radicada» (corrida {corrida.id})."
        )
    # G-79 (17-12-2026): la que el gestor decidió radicar con el escrito NO LISTO lo
    # dice en la radicación y en la auditoría, con el motivo que la frenaba.
    decidio = la_pidio_aunque_no_listo(corrida, glosa.id)
    pidio = _quien_lo_pidio(db, corrida)
    no_listo = str(_datos_de(corrida).get("motivo_no_listo") or "").strip()
    if decidio:
        nota += (
            f" Se radicó con el escrito NO LISTO PARA RADICAR por decisión de {pidio.email} "
            f"(G-79)" + (f": {no_listo}" if no_listo else ".")
        )
    try:
        dejar_radicada(db, glosa, quien, gi, nota)
    except Exception:  # noqa: BLE001 — el portal ya confirmó; se dice en el registro
        logger.exception(f"Glosa {glosa.id}: el robot radicó pero no quedó con el {gi}")
        db.rollback()
        return
    if decidio:
        AuditRepository(db).registrar(
            usuario_email=pidio.email,
            usuario_rol=pidio.rol,
            accion=ACCION_NO_LISTA,
            tabla="historial",
            registro_id=glosa.id,
            campo="consecutivo_gi",
            valor_anterior=None,
            valor_nuevo=gi,
            detalle=(
                f"Factura {glosa.factura or '-'} radicada por el robot en {nombre} con el "
                f"escrito NO LISTO PARA RADICAR, por decisión de {pidio.email} (G-79). "
                f"Lo que la frenaba: {no_listo or 'sin motivo guardado'}."
            )[:2000],
        )

    archivos: list[tuple[str, bytes]] = []
    sin_pantallazo = ""
    ruta = Path(fila.comprobante_ruta) if fila.comprobante_ruta else None
    try:
        if ruta is not None and not es_un_pantallazo(ruta):
            # La ruta la manda el PC: solo se copia un pantallazo, nunca otro archivo.
            sin_pantallazo = (
                f" El comprobante no es un pantallazo de tamaño normal y no se copió: {ruta}."
            )
        elif ruta is not None and ruta.is_file():
            archivos.append((ruta.name, ruta.read_bytes()))
        elif ruta is not None:
            sin_pantallazo = f" El pantallazo quedó en el PC del robot: {ruta}."
    except OSError as e:
        sin_pantallazo = f" El pantallazo no se pudo leer ({e.__class__.__name__}): {ruta}."
    try:
        papel = pdf_radicable(db, glosa)
        if papel is not None:
            archivos.append((f"{glosa.factura or 'respuesta'}.pdf", papel[0]))
    except Exception:  # noqa: BLE001 — sin el PDF, la carpeta lleva el pantallazo
        logger.exception(f"Glosa {glosa.id}: el PDF radicable no salió para la carpeta del GI")
        db.rollback()
    try:
        if not archivos:
            raise cg.DatoMalo("no hay pantallazo ni PDF que guardar.")
        try:
            filas = cg.filas_del_gi(db, gi, glosa)
        except Exception:  # noqa: BLE001 — la evidencia vale más que el resumen (MG-27)
            db.rollback()
            filas = None
        carpeta = cg.agregar_a_la_carpeta(gi, glosa.factura or "", archivos, resumen=filas)
        de_quien = f"Lo verificó {verifico} en {nombre}" if verifico else f"Del robot de {nombre}"
        detalle = (
            f"{gi}: {len(carpeta.guardados)} archivo(s) de {glosa.factura} en {carpeta.carpeta}; "
            f"{gi}.pdf con {carpeta.hojas} hoja(s). {de_quien} (radicado "
            f"{fila.radicado_numero}).{sin_pantallazo}"
        )
        accion = "CARPETA_GI"
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Glosa {glosa.id}: la carpeta de {gi} no se armó tras el robot: {e!r}")
        db.rollback()
        detalle = (
            f"La carpeta de {gi} no se armó después del robot de {nombre}: "
            f"{e.__class__.__name__}: {str(e)[:200]}.{sin_pantallazo} Ármela con «Carpeta del GI»."
        )
        accion = "CARPETA_GI_FALLIDA"
    AuditRepository(db).registrar(
        usuario_email=quien.email,
        usuario_rol=quien.rol,
        accion=accion,
        tabla="historial",
        registro_id=glosa.id,
        campo="consecutivo_gi",
        valor_anterior=None,
        valor_nuevo=gi,
        detalle=detalle[:4000],
    )
