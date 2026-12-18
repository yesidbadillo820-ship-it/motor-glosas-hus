"""Preparar la radicación y radicar con una aprobación (17-12-2026, Fase 4 del agente;
herramientas 53 y 54, etapas 9 y 10 y sección 14 del prompt maestro).

- `preparar`: arma en memoria el PDF radicable de la glosa (`pdf_radicable`, el mismo de la
  Bandeja y del correo) y la lista de chequeo de los escudos de siempre
  (`radicacion_eps`): que haya escrito real, el verificador del agente, los frenos de
  calidad de hoy, que una persona lo haya liberado, los renglones donde el robot escribe y
  que no esté radicada ya. Dice por dónde se radica la entidad y los pasos exactos. No
  radica nada ni guarda archivos. Si todo lo que depende del escrito pasa, el trabajo queda
  LISTO_PARA_RADICAR.
- `radicar`: con una aprobación de radicar vigente, en modo `completo` y solo donde el
  robot escribe la respuesta en el portal (FOMAG, SIMED, DUSAKAWI, GENESIS), le pide el
  robot al PC por el mismo camino del botón «🤖 Radicar» de «Marcar radicada»
  (`robot_desde_la_ventana.pedir_al_robot`): el libro de radicación con sus escudos y su
  clave única contra radicar dos veces, el GI que da la persona, una glosa por vez y el
  pantallazo del portal como comprobante. En cualquier otro caso contesta `no_disponible`,
  con el motivo y el paso a mano (sección 14.98: «Es preferible un paso manual claro a una
  acción equivocada»). Nunca simula una radicación.
- `seguimiento`: mira el libro y la glosa. Cuando el portal confirmó (o una persona la marcó
  radicada con «Marcar radicada»), el trabajo queda RADICADO con el número, la fecha y la
  huella del comprobante.

El agente radica de a una glosa y con su aprobación: nunca un cargue masivo (regla del
piloto). El robot corre en el PC de cartera cuando está abierto `AGENTE_BOTS.cmd`; el ensayo
sin guardar sigue en la ventana de «Marcar radicada».
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any, Optional

from app.core.logging_utils import logger
from app.models.db import AuditLogRecord, RadicacionEpsRecord
from app.services.agente import aprobacion, config, consulta, verificador
from app.services.agente.aprobacion import NoSePuede
from app.services.agente.estado import EstadoTrabajo, transicion

E = EstadoTrabajo

#: Los pasos de siempre, cuando lo radica una persona desde la Bandeja.
PASOS_DE_LA_VENTANA = (
    "Abra la glosa en la Bandeja y oprima «Marcar radicada».",
    "Escriba el GI del día.",
    "La ventana dice por dónde va esta entidad y la envía donde el motor puede (el correo "
    "desde el buzón del hospital, el robot del portal, el archivo de SALUD TOTAL o el Excel "
    "de SANITAS); donde no, le dice dónde radicarla y le pide la evidencia.",
)

#: Lo que tiene que pasar para que el trabajo quede LISTO_PARA_RADICAR. La liberación no
#: cuenta: es el paso de la persona, y lo pide la aprobación.
CLAVES_DEL_ESCRITO = ("escrito", "verificador", "calidad", "renglones", "pdf", "sin_radicar")


def _ahora() -> datetime:
    return datetime.now(timezone.utc)


def _entidad(glosa: Any) -> str:
    return (getattr(glosa, "eps", "") or "").strip() or "Esta entidad"


def por_donde(db, glosa: Any) -> dict[str, Any]:
    """Por dónde se radica la glosa y si el agente puede pedirle el robot al PC.

    Solo en modo `completo` y donde el robot escribe la respuesta (el mismo robot del
    botón «🤖 Radicar» de la ventana). En COOSALUD y Mutual Ser el robot cierra lo que ya
    cargó el bot de respuestas, en paquete: eso sigue en «Radicar respuestas»."""
    from app.services.radicacion_entidades import canal_de
    from app.services.robot_desde_la_ventana import robot_de_la_glosa

    robot = robot_de_la_glosa(db, glosa, con_como_va=False)
    try:
        otros = [x for x in (getattr(glosa, "tercero_nombre", None),) if x]
        canal = canal_de(
            getattr(glosa, "eps", "") or "",
            getattr(glosa, "tercero_nit", "") or "",
            otros,
            con_el_correo=False,
        )
    except Exception:  # noqa: BLE001 — sin la ficha, los pasos de siempre
        logger.exception(f"[AGENTE] glosa {getattr(glosa, 'id', '?')}: el canal de la entidad")
        canal = {}
    completo = config.modo() == "completo"
    if robot is not None:
        pasos = [
            PASOS_DE_LA_VENTANA[0],
            PASOS_DE_LA_VENTANA[1],
            f"Oprima «🤖 Radicar en {robot['nombre']}». Si es la primera de esa entidad, "
            "primero el ensayo sin guardar.",
        ]
    else:
        pasos = list(PASOS_DE_LA_VENTANA)
    if not completo:
        por_que = (
            "El agente está en modo asistido: deja el escrito, el paquete y la lista de "
            "chequeo listos, pero la radicación la hace una persona."
        )
    elif robot is None:
        por_que = (
            f"{_entidad(glosa)}: el motor no tiene un robot que escriba la respuesta en su "
            "portal. La radica una persona por el canal de la entidad."
        )
    else:
        por_que = ""
    return {
        "modo": canal.get("modo") or "SIN_DEFINIR",
        "medio": canal.get("medio") or "",
        "robot": robot["nombre"] if robot else None,
        "portal": robot["portal"] if robot else (canal.get("portal_rpa") or ""),
        "el_agente_la_pasa_al_robot": bool(completo and robot is not None),
        "por_que_no": por_que,
        "pasos": pasos,
    }


def _resultado(trabajo) -> dict[str, Any]:
    try:
        datos = json.loads(trabajo.resultado_json or "{}")
    except (TypeError, ValueError):
        datos = {}
    return datos if isinstance(datos, dict) else {}


def _guardar_resultado(trabajo, datos: dict[str, Any]) -> None:
    texto = json.dumps(datos, ensure_ascii=False, default=str)
    trabajo.resultado_json = (
        texto if len(texto) <= 20000 else json.dumps({"recortado": True, "largo": len(texto)})
    )
    trabajo.actualizado_en = _ahora()


def _auditar(db, usuario, accion: str, trabajo, detalle: str) -> None:
    db.add(
        AuditLogRecord(
            usuario_email=str(getattr(usuario, "email", "") or "")[:200],
            usuario_rol=str(getattr(usuario, "rol", "") or "")[:50],
            accion=accion,
            tabla="agente_trabajos",
            registro_id=trabajo.id,
            campo="estado",
            valor_nuevo=trabajo.estado,
            detalle=f"trabajo #{trabajo.id} · glosa #{trabajo.glosa_id} · {detalle}"[:2000],
        )
    )


def _item(clave: str, nombre: str, ok: Optional[bool], detalle: str = "") -> dict[str, Any]:
    return {"clave": clave, "nombre": nombre, "ok": ok, "detalle": detalle}


def _el_pdf(db, glosa: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    """El PDF radicable, armado en memoria: su ítem de la lista y sus datos (nombre, peso y
    huella). No se guarda en ninguna parte; se baja con «PDF radicable» de la Bandeja."""
    from app.services.pdf_radicable import pdf_radicable

    try:
        papel = pdf_radicable(db, glosa)
    except Exception as exc:  # noqa: BLE001 — se dice en la lista, no se cae la preparación
        logger.exception(f"[AGENTE] glosa {glosa.id}: el PDF radicable")
        db.rollback()
        return _item("pdf", "PDF radicable", False, f"No se pudo armar ({type(exc).__name__})."), {}
    if papel is None:
        return _item("pdf", "PDF radicable", False, "Sin escrito no hay PDF."), {}
    contenido, nombre = papel
    datos = {
        "nombre": nombre,
        "bytes": len(contenido),
        "sha256": hashlib.sha256(contenido).hexdigest(),
    }
    return _item("pdf", "PDF radicable", True, f"{nombre} ({len(contenido):,} bytes)"), datos


def _lista_de_chequeo(db, usuario, glosa: Any) -> tuple[list[dict], dict[str, Any]]:
    """La lista de chequeo antes de radicar, con los escudos de siempre."""
    from app.services import radicacion_eps
    from app.services import respuesta_del_concepto as rdc
    from app.services.detector_requiere_soportes import sin_dictamen_real

    portal = radicacion_eps.portal_de(getattr(glosa, "eps", "") or "")
    escribe = portal in radicacion_eps.PORTALES_QUE_ESCRIBEN_LA_RESPUESTA
    por_conceptos = bool(escribe and rdc.lo_contestan_sus_conceptos(db, glosa))
    items: list[dict] = []

    real = por_conceptos or not sin_dictamen_real(getattr(glosa, "dictamen", None))
    items.append(
        _item("escrito", "Escrito real", real, "" if real else "La glosa no tiene un escrito real.")
    )
    revision = verificador.revisar_ahora(db, glosa, usuario)
    bloqueos = list(revision.get("bloqueos") or [])
    items.append(
        _item(
            "verificador",
            "Verificador del agente",
            not bloqueos,
            "; ".join(bloqueos)[:600] if bloqueos else "Sin bloqueos.",
        )
    )
    try:
        calidad = radicacion_eps.motivo_de_calidad(db, glosa, por_conceptos)
    except Exception as exc:  # noqa: BLE001 — sin poder revisar, no pasa (falla cerrada)
        logger.exception(f"[AGENTE] glosa {glosa.id}: los frenos de calidad")
        db.rollback()
        calidad = f"No se pudieron revisar ({type(exc).__name__})."
    items.append(
        _item(
            "calidad",
            "Frenos de calidad de hoy (veredicto, vigencia, control de calidad)",
            not calidad,
            (calidad or "Pasa.")[:600],
        )
    )
    liberada = (getattr(glosa, "workflow_state", "") or "").upper() in (
        radicacion_eps.ESTADO_GLOSA_EXIGIDO,
        radicacion_eps.ESTADO_GLOSA_RADICADA,
    )
    items.append(
        _item(
            "liberada",
            "Liberada por una persona",
            liberada,
            "" if liberada else "Falta aprobar y liberar el borrador (es el paso de la persona).",
        )
    )
    if escribe:
        try:
            renglones = rdc.motivo_de_los_renglones(rdc.renglones_para_el_portal(db, glosa))
        except Exception as exc:  # noqa: BLE001 — sin poder revisar, no pasa (falla cerrada)
            logger.exception(f"[AGENTE] glosa {glosa.id}: los renglones para el portal")
            db.rollback()
            renglones = f"No se pudieron revisar ({type(exc).__name__})."
        items.append(
            _item(
                "renglones",
                "Cada renglón con su texto y su código (el robot los escribe)",
                not renglones,
                (renglones or "Completos.")[:600],
            )
        )
    else:
        items.append(_item("renglones", "Renglones para el portal", None, "No aplica."))
    item_pdf, pdf = _el_pdf(db, glosa)
    items.append(item_pdf)
    radicada = radicacion_eps.esta_radicada_ante_la_entidad(glosa)
    items.append(
        _item(
            "sin_radicar",
            "Todavía sin radicar",
            not radicada,
            (
                f"Ya está radicada ante la entidad (N° {glosa.numero_radicado or 'sin número'})."
                if radicada
                else ""
            ),
        )
    )
    return items, {"pdf": pdf, "advertencias": list(revision.get("advertencias") or [])}


def preparar(db, usuario, trabajo_id: int) -> dict[str, Any]:
    """La lista de chequeo y el PDF radicable, sin radicar (herramienta 53). Deja el
    trabajo LISTO_PARA_RADICAR si todo lo que depende del escrito pasa, o de vuelta en
    ESPERANDO_APROBACION si algo se rompió desde la última vez."""
    trabajo = consulta._trabajo_visible(db, usuario, trabajo_id)
    glosa = aprobacion._glosa(db, trabajo)
    permitidos = aprobacion.ESPERAN | {E.APROBADO_PARA_RADICAR.value}
    if trabajo.estado not in permitidos:
        raise NoSePuede(
            f"El trabajo está {trabajo.estado}: no tiene un escrito por radicar.",
            codigo="NO_SE_PUEDE_AHORA",
        )
    nuevo = aprobacion.trabajo_mas_nuevo(db, trabajo)
    if nuevo:
        raise NoSePuede(
            f"Hay un trabajo más nuevo de esta glosa (#{nuevo}): prepare ese.",
            codigo="NO_SE_PUEDE_AHORA",
        )
    items, extra = _lista_de_chequeo(db, usuario, glosa)
    listo = all(i["ok"] is not False for i in items if i["clave"] in CLAVES_DEL_ESCRITO)
    antes = trabajo.estado
    if antes in aprobacion.ESPERAN:
        destino = E.LISTO_PARA_RADICAR if listo else E.ESPERANDO_APROBACION
        if antes != destino.value:
            trabajo.estado = transicion(antes, destino).value
    camino = por_donde(db, glosa)
    faltan = [i for i in items if i["ok"] is False]
    datos = _resultado(trabajo)
    datos["preparacion"] = {
        "en": _ahora().isoformat(),
        "por": str(getattr(usuario, "email", "") or "")[:200],
        "listo": listo,
        "items": [{"clave": i["clave"], "ok": i["ok"]} for i in items],
        "pdf": extra["pdf"],
        "huella": aprobacion.huella_del_contenido(glosa),
    }
    _guardar_resultado(trabajo, datos)
    _auditar(
        db,
        usuario,
        "AGENTE_PREPARAR_RADICACION",
        trabajo,
        f"listo: {'sí' if listo else 'no'} · {len(faltan)} punto(s) por resolver",
    )
    db.commit()
    return {
        "trabajo_id": trabajo.id,
        "glosa_id": glosa.id,
        "estado_del_trabajo": trabajo.estado,
        "listo": listo,
        "lista_de_chequeo": items,
        "faltantes": [f"{i['nombre']}: {i['detalle']}" for i in faltan],
        "documentos": [extra["pdf"]] if extra["pdf"] else [],
        "advertencias": extra["advertencias"],
        "canal": camino,
        "puede_radicar": camino["el_agente_la_pasa_al_robot"],
        "huella": aprobacion.huella_del_contenido(glosa),
        "pasos": camino["pasos"],
        "radico": False,
    }


def _no_disponible(trabajo, glosa: Any, motivo: str, pasos: list[str]) -> dict[str, Any]:
    return {
        "trabajo_id": trabajo.id,
        "glosa_id": glosa.id,
        "estado": "no_disponible",
        "puede_radicar": False,
        "motivo": motivo,
        "pasos": pasos,
        "radico": False,
    }


def radicar(db, usuario, trabajo_id: int, token: str, gi: str) -> dict[str, Any]:
    """Con una aprobación de radicar vigente, le pide al PC el robot del portal para esta
    glosa, con el GI que da la persona (herramienta 54). Ver el encabezado del módulo."""
    from app.services import radicacion_eps
    from app.services import robot_desde_la_ventana as ventana
    from app.services.carpeta_del_gi import DatoMalo, consecutivo_valido

    trabajo = consulta._trabajo_visible(db, usuario, trabajo_id)
    glosa = aprobacion._glosa(db, trabajo)
    posible = aprobacion.acciones_posibles(db, trabajo, glosa)["radicar"]
    if posible.get("no_disponible"):
        return _no_disponible(trabajo, glosa, posible["motivo"], posible.get("pasos") or [])
    if not posible["puede"]:
        raise NoSePuede(posible["motivo"], codigo="NO_SE_PUEDE_AHORA")
    fila = aprobacion.validar(db, usuario, trabajo, glosa, token, "radicar")
    try:
        gi_limpio = consecutivo_valido(gi)
    except DatoMalo as exc:
        raise NoSePuede(str(exc), codigo="GI_MALO") from None
    if radicacion_eps.esta_radicada_ante_la_entidad(glosa):
        raise NoSePuede(
            f"Ya está radicada ante la entidad (N° {glosa.numero_radicado or 'sin número'}).",
            codigo="YA_RADICADA",
        )
    motivo = radicacion_eps.motivo_no_radicable(db, glosa, aunque_no_listo=bool(fila.igual))
    if motivo:
        raise NoSePuede(
            f"El libro de radicación no la recibe: {motivo}",
            codigo="NO_RADICABLE",
        )
    aprobacion.consumir(db, fila)
    if trabajo.estado != E.APROBADO_PARA_RADICAR.value:
        trabajo.estado = transicion(trabajo.estado, E.APROBADO_PARA_RADICAR, por_humano=True).value
    aprobacion.anotar_en_el_trabajo(trabajo, fila)
    try:
        pedido = ventana.pedir_al_robot(
            db, glosa, usuario, gi_limpio, aunque_no_listo=bool(fila.igual)
        )
    except ventana.NoSePuede as exc:
        db.rollback()
        # Si el libro alcanzó a confirmar antes del freno, la aprobación quedó gastada:
        # se anota por qué no se pidió el robot, para que se vea en el trabajo.
        db.refresh(fila)
        if fila.estado == aprobacion.USADA:
            fila.resultado = f"No se pidió el robot: {exc.mensaje}"[:500]
            db.commit()
        raise NoSePuede(f"No se le pidió el robot: {exc.mensaje}", codigo=exc.motivo) from None
    fila.resultado = (
        f"Pedido al robot de {pedido['nombre']}: corrida #{pedido['trabajo_id']} con el {gi_limpio}."
    )[:500]
    datos = _resultado(trabajo)
    datos["radicacion"] = {
        "pedida_en": _ahora().isoformat(),
        "por": fila.aprobado_por,
        "gi": gi_limpio,
        "portal": pedido["portal"],
        "corrida": pedido["trabajo_id"],
        "aprobacion_id": fila.id,
        "igual": bool(fila.igual),
    }
    _guardar_resultado(trabajo, datos)
    _auditar(
        db,
        usuario,
        "AGENTE_RADICACION_PEDIDA",
        trabajo,
        f"robot {pedido['portal']} · corrida #{pedido['trabajo_id']} · {gi_limpio}",
    )
    db.commit()
    logger.info(
        f"[AGENTE] trabajo {trabajo.id}: pidió el robot {pedido['portal']} "
        f"(corrida {pedido['trabajo_id']}) para la glosa {glosa.id}"
    )
    return {
        "trabajo_id": trabajo.id,
        "glosa_id": glosa.id,
        "estado": "pedida_al_robot",
        "puede_radicar": True,
        "radico": False,
        "gi": gi_limpio,
        "portal": pedido["portal"],
        "robot": pedido["nombre"],
        "corrida": pedido["trabajo_id"],
        "como_va": pedido.get("como_va"),
        "mensaje": (
            f"Se le pidió al robot de {pedido['nombre']}. Cuando el portal confirme, "
            "«Seguimiento» deja el trabajo RADICADO con el número y el comprobante."
        ),
    }


def seguimiento(db, usuario, trabajo_id: int) -> dict[str, Any]:
    """Cómo va la radicación. Cuando la glosa ya está radicada ante la entidad (el portal
    confirmó, o una persona la marcó con «Marcar radicada»), el trabajo que esperaba queda
    RADICADO con el número, la fecha y la huella del comprobante."""
    from app.services import radicacion_eps
    from app.services.robot_desde_la_ventana import como_va

    trabajo = consulta._trabajo_visible(db, usuario, trabajo_id)
    glosa = aprobacion._glosa(db, trabajo)
    va = como_va(db, glosa)
    radicada = radicacion_eps.esta_radicada_ante_la_entidad(glosa)
    cerrado = False
    if radicada and trabajo.estado == E.APROBADO_PARA_RADICAR.value:
        libro = (
            db.query(RadicacionEpsRecord)
            .filter(RadicacionEpsRecord.glosa_id == glosa.id)
            .order_by(RadicacionEpsRecord.id.desc())
            .first()
        )
        trabajo.estado = transicion(trabajo.estado, E.RADICADO, por_humano=True).value
        datos = _resultado(trabajo)
        datos.setdefault("radicacion", {}).update(
            {
                "radicado": (glosa.numero_radicado or (libro.radicado_numero if libro else ""))
                or "",
                "radicado_en": (
                    libro.radicado_en.isoformat() if libro and libro.radicado_en else None
                ),
                "comprobante_sha256": libro.comprobante_sha256 if libro else None,
                "libro": libro.id if libro else None,
                "confirmado_en": _ahora().isoformat(),
            }
        )
        _guardar_resultado(trabajo, datos)
        trabajo.terminado_en = _ahora()
        _auditar(db, usuario, "AGENTE_RADICADO", trabajo, "la entidad ya la tiene radicada")
        db.commit()
        cerrado = True
    elif radicada and trabajo.estado in aprobacion.ESPERAN:
        # Una persona la radicó por fuera del agente («Marcar radicada» sin pasar por la
        # aprobación): el trabajo ya no tiene nada que esperar.
        trabajo.estado = transicion(trabajo.estado, E.OMITIDO, por_humano=True).value
        trabajo.error_codigo = "RADICADA_POR_FUERA"
        trabajo.error_mensaje = (
            "La glosa ya está radicada ante la entidad: la radicó una persona sin pasar por "
            "la aprobación del agente."
        )
        trabajo.actualizado_en = _ahora()
        _auditar(db, usuario, "AGENTE_RADICADA_POR_FUERA", trabajo, "radicada sin el agente")
        db.commit()
        cerrado = True
    return {
        "trabajo_id": trabajo.id,
        "glosa_id": glosa.id,
        "estado_del_trabajo": trabajo.estado,
        "radicada": radicada,
        "se_cerro_ahora": cerrado,
        "como_va": va,
    }
