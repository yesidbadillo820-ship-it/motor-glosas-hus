"""La aprobación humana de un trabajo del agente (17-12-2026, Fase 4 del agente; secciones
5.5, 10 y 14 del prompt maestro).

Una persona aprueba el contenido exacto que vio, y el motor le entrega un token de un solo
uso para hacer lo aprobado:

- `huella_del_contenido`: la huella (SHA-256) de lo que se aprueba: el escrito, el código de
  respuesta, lo aceptado, la factura, la causal y lo objetado. Cambia con una sola letra.
- `para_aprobar`: lo que la persona tiene que ver antes del clic (sección 14.94): el
  borrador completo, su huella, lo que dice el verificador ahora mismo (sin IA), lo que
  falta y qué se puede hacer con el trabajo.
- `aprobar`: si la huella que manda la pantalla es la de ahora, si el verificador no frena
  (o la persona decide seguir igual, G-79) y si el trabajo es el último de esa glosa, guarda
  la aprobación con la huella del token, nunca el token, y se lo entrega una sola vez.
  Vence en `config.MINUTOS_DE_UNA_APROBACION` minutos.
- `usar`: el token tiene que ser de ese trabajo, de esa acción y de quien aprobó; no puede
  estar vencido ni usado, y el escrito tiene que seguir igual. Se marca usado con un solo
  UPDATE condicionado: dos clics a la vez no lo usan dos veces.
- `liberar`: con un token de `liberar_borrador`, saca el borrador de la bandeja con el clic
  de siempre (`auto_pilot_worker.liberar`). La glosa queda RESPONDIDA a nombre de esa
  persona y el trabajo, APROBADO_PARA_RADICAR. El agente nunca lo hace solo.
- `rechazar`: la persona no aprueba y dice por qué. El trabajo queda BLOQUEADO
  (RECHAZADO_POR_HUMANO) y la glosa vuelve a revisión manual, también con el clic de
  siempre (`auto_pilot_worker.devolver`).

La radicación con un token de `radicar` vive en `app/services/agente/radicacion.py`.
`enviar_correo` (sección 5.5) no se ofrece: el correo lo envía «Marcar radicada» con el GI
del día, que da una persona. El token no se escribe en la bitácora, ni en el resultado del
trabajo, ni en los registros. El escrito se muestra a quien puede ver la glosa (la misma
regla de la Bandeja) y no se guarda en ninguna tabla del agente: solo su huella.
"""

from __future__ import annotations

import hashlib
import json
import secrets
from datetime import datetime, timezone
from typing import Any, Optional

from app.core.logging_utils import logger
from app.models.db import (
    AgenteAprobacionRecord,
    AgenteTrabajoRecord,
    AuditLogRecord,
    GlosaRecord,
)
from app.services.agente import config, consulta, huella, verificador
from app.services.agente.estado import EstadoTrabajo, transicion
from app.services.agente.privacidad import nombra_al_paciente, sin_rutas

E = EstadoTrabajo

ACCIONES = ("liberar_borrador", "radicar")
APROBADA, USADA, RECHAZADA = "aprobada", "usada", "rechazada"

#: Lo que se aprueba: si cualquiera de estos campos cambia, la aprobación ya no sirve.
CAMPOS_DEL_CONTENIDO = (
    "id",
    "factura",
    "codigo_glosa",
    "valor_objetado",
    "dictamen",
    "codigo_respuesta",
    "valor_aceptado",
)

#: Los estados en que un trabajo espera a una persona.
ESPERAN = frozenset({E.ESPERANDO_APROBACION.value, E.LISTO_PARA_RADICAR.value})


class NoSePuede(ValueError):
    """La acción no se puede hacer ahora; `mensaje` dice por qué, en palabras de Cartera."""

    def __init__(self, mensaje: str, *, codigo: str = "NO_SE_PUEDE", detalle: Any = None):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.codigo = codigo
        self.detalle = detalle


class TokenInvalido(PermissionError):
    """El token no sirve: no existe, es de otro trabajo o de otra persona, venció, ya se
    usó o el escrito cambió después de aprobarlo."""

    def __init__(self, mensaje: str):
        super().__init__(mensaje)
        self.mensaje = mensaje


# ─── Lo que se aprueba ───────────────────────────────────────────────────────────


def huella_del_contenido(glosa: Any) -> str:
    """El SHA-256 de lo que se aprueba. Los números y lo vacío se comparan igual que en el
    retrato del agente (`huella.huella`)."""
    return huella.huella({c: getattr(glosa, c, None) for c in CAMPOS_DEL_CONTENIDO})


def _huella_del_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _ahora() -> datetime:
    return datetime.now(timezone.utc)


def _con_zona(valor: Optional[datetime]) -> Optional[datetime]:
    if valor is not None and valor.tzinfo is None:
        return valor.replace(tzinfo=timezone.utc)
    return valor


def _email(usuario: Any) -> str:
    return str(getattr(usuario, "email", "") or "")[:200]


def _en_la_bandeja(glosa: Any) -> bool:
    from app.services.auto_pilot_worker import ESTADO_CUARENTENA

    return (getattr(glosa, "workflow_state", "") or "") == ESTADO_CUARENTENA


def _respondida(glosa: Any) -> bool:
    return (getattr(glosa, "workflow_state", "") or "").upper() == "RESPONDIDA"


def _glosa(db, trabajo: AgenteTrabajoRecord) -> GlosaRecord:
    glosa = db.get(GlosaRecord, trabajo.glosa_id)
    if glosa is None:
        raise NoSePuede("La glosa de este trabajo ya no existe.", codigo="SIN_GLOSA")
    return glosa


def trabajo_mas_nuevo(db, trabajo: AgenteTrabajoRecord) -> Optional[int]:
    """El número de un trabajo más nuevo de la misma glosa, o None. Solo se aprueba el
    último: el escrito de la glosa es el que dejó ese, no el de uno anterior."""
    fila = (
        db.query(AgenteTrabajoRecord.id)
        .filter(
            AgenteTrabajoRecord.glosa_id == trabajo.glosa_id,
            AgenteTrabajoRecord.id > trabajo.id,
        )
        .order_by(AgenteTrabajoRecord.id.desc())
        .first()
    )
    return fila[0] if fila else None


def acciones_posibles(db, trabajo: AgenteTrabajoRecord, glosa: Any) -> dict[str, dict]:
    """Qué se puede hacer con el trabajo ahora y, si no, por qué. La radicación dice aquí
    si se puede pedir; si el agente la haría o es un paso a mano, lo dice `radicacion`."""
    from app.services.agente import radicacion

    nuevo = trabajo_mas_nuevo(db, trabajo)
    otro = f"Hay un trabajo más nuevo de esta glosa (#{nuevo}): revise y apruebe ese."
    esperando = trabajo.estado in ESPERAN

    def _liberar() -> dict:
        if nuevo:
            return {"puede": False, "motivo": otro}
        if not esperando:
            return {
                "puede": False,
                "motivo": f"El trabajo está {trabajo.estado}: no tiene un borrador por aprobar.",
            }
        if not _en_la_bandeja(glosa):
            return {
                "puede": False,
                "motivo": (
                    "La glosa ya salió de la bandeja de aprobación "
                    f"(está {glosa.workflow_state or 'sin estado'})."
                ),
            }
        return {"puede": True, "motivo": ""}

    def _radicar() -> dict:
        if nuevo:
            return {"puede": False, "motivo": otro}
        if trabajo.estado not in ESPERAN | {E.APROBADO_PARA_RADICAR.value}:
            return {"puede": False, "motivo": f"El trabajo está {trabajo.estado}."}
        if not _respondida(glosa):
            return {
                "puede": False,
                "motivo": (
                    "Primero hay que aprobar y liberar el borrador: solo se radica lo que una "
                    "persona dejó RESPONDIDA."
                ),
            }
        camino = radicacion.por_donde(db, glosa)
        if not camino["el_agente_la_pasa_al_robot"]:
            return {
                "puede": False,
                "no_disponible": True,
                "motivo": camino["por_que_no"],
                "pasos": camino["pasos"],
            }
        return {"puede": True, "motivo": ""}

    return {
        "liberar_borrador": _liberar(),
        "radicar": _radicar(),
        "rechazar": (
            {"puede": True, "motivo": ""}
            if esperando and not nuevo
            else {
                "puede": False,
                "motivo": otro if nuevo else f"El trabajo está {trabajo.estado}.",
            }
        ),
    }


def _faltantes_del_trabajo(trabajo: AgenteTrabajoRecord) -> list:
    try:
        resultado = json.loads(trabajo.resultado_json or "{}")
    except (TypeError, ValueError):
        return []
    return list(resultado.get("faltantes") or []) if isinstance(resultado, dict) else []


def _historial(db, trabajo_id: int) -> list[dict]:
    filas = (
        db.query(AgenteAprobacionRecord)
        .filter(AgenteAprobacionRecord.trabajo_id == trabajo_id)
        .order_by(AgenteAprobacionRecord.id)
        .all()
    )
    return [
        {
            "id": f.id,
            "accion": f.accion,
            "estado": f.estado,
            "por": f.aprobado_por,
            "en": f.aprobado_en.isoformat() if f.aprobado_en else None,
            "con_bloqueos": int(f.con_bloqueos or 0),
            "igual": bool(f.igual),
            "motivo_rechazo": f.motivo_rechazo,
            "resultado": f.resultado,
        }
        for f in filas
    ]


def para_aprobar(db, usuario, trabajo_id: int) -> dict[str, Any]:
    """Lo que la persona ve antes de aprobar: el borrador completo y su huella, el
    verificador de ahora, lo que falta, qué se puede hacer y lo que ya se aprobó."""
    trabajo = consulta._trabajo_visible(db, usuario, trabajo_id)
    glosa = _glosa(db, trabajo)
    revision = verificador.revisar_ahora(db, glosa, usuario)
    return {
        "trabajo_id": trabajo.id,
        "glosa_id": glosa.id,
        "estado": trabajo.estado,
        "modo": config.modo(),
        "glosa": {
            "factura": glosa.factura,
            "entidad": glosa.eps,
            "codigo_glosa": glosa.codigo_glosa,
            "valor_objetado": glosa.valor_objetado,
            "workflow_state": glosa.workflow_state,
        },
        "borrador": {
            "dictamen": glosa.dictamen,
            "codigo_respuesta": glosa.codigo_respuesta,
            "valor_aceptado": glosa.valor_aceptado,
        },
        "huella": huella_del_contenido(glosa),
        "verificacion": revision,
        "faltantes": _faltantes_del_trabajo(trabajo),
        "acciones": acciones_posibles(db, trabajo, glosa),
        "minutos_del_token": config.MINUTOS_DE_UNA_APROBACION,
        "aprobaciones": _historial(db, trabajo.id),
    }


# ─── Aprobar y usar ──────────────────────────────────────────────────────────────


def _auditar(db, usuario, accion: str, fila: AgenteAprobacionRecord, detalle: str) -> None:
    """Una fila de la auditoría del motor, sin datos de pacientes: números y la huella
    corta del contenido."""
    db.add(
        AuditLogRecord(
            usuario_email=_email(usuario),
            usuario_rol=str(getattr(usuario, "rol", "") or "")[:50],
            accion=accion,
            tabla="agente_aprobaciones",
            registro_id=fila.id,
            campo="estado",
            valor_nuevo=fila.estado,
            detalle=(
                f"trabajo #{fila.trabajo_id} · glosa #{fila.glosa_id} · {fila.accion} · "
                f"huella {(fila.payload_hash or '')[:12]} · {detalle}"
            )[:2000],
        )
    )


def aprobar(
    db,
    usuario,
    trabajo_id: int,
    *,
    accion: str,
    huella_vista: str,
    igual: bool = False,
) -> dict[str, Any]:
    """Aprueba `accion` sobre el contenido que la persona vio (`huella_vista`) y devuelve
    el token, una sola vez. Con `igual` (G-79) se aprueba aunque el verificador frene, y
    queda escrito que fue así.

    Si lo que se pide es radicar y el agente no puede hacerlo (modo asistido, una entidad
    sin robot), no se crea token: devuelve `no_disponible` con el motivo y el paso a mano."""
    if accion not in ACCIONES:
        raise NoSePuede(
            "Esa acción no la aprueba el agente: el correo lo envía «Marcar radicada» con el GI "
            "del día.",
            codigo="ACCION_DESCONOCIDA",
        )
    trabajo = consulta._trabajo_visible(db, usuario, trabajo_id)
    glosa = _glosa(db, trabajo)
    posible = acciones_posibles(db, trabajo, glosa)[accion]
    if posible.get("no_disponible"):
        return {
            "trabajo_id": trabajo.id,
            "glosa_id": glosa.id,
            "accion": accion,
            "estado": "no_disponible",
            "puede_radicar": False,
            "motivo": posible["motivo"],
            "pasos": posible.get("pasos") or [],
        }
    if not posible["puede"]:
        raise NoSePuede(posible["motivo"], codigo="NO_SE_PUEDE_AHORA")
    actual = huella_del_contenido(glosa)
    if (huella_vista or "").strip().lower() != actual:
        raise NoSePuede(
            "El escrito cambió desde que lo abrió: vuelva a cargarlo y revíselo antes de aprobar.",
            codigo="CAMBIO_EL_ESCRITO",
        )
    revision = verificador.revisar_ahora(db, glosa, usuario)
    bloqueos = list(revision.get("bloqueos") or [])
    if bloqueos and not igual:
        raise NoSePuede(
            "El verificador frena este escrito. Corríjalo con «Corregir a mano» o, si decide "
            "seguir así, apruébelo con «Aprobar igual».",
            codigo="BLOQUEOS",
            detalle=bloqueos,
        )
    token = secrets.token_urlsafe(32)
    ahora = _ahora()
    fila = AgenteAprobacionRecord(
        trabajo_id=trabajo.id,
        glosa_id=glosa.id,
        accion=accion,
        estado=APROBADA,
        aprobado_por=_email(usuario),
        rol=str(getattr(usuario, "rol", "") or "")[:50],
        aprobado_en=ahora,
        payload_hash=actual,
        token_hash=_huella_del_token(token),
        expira_en=ahora + config.vence_una_aprobacion(),
        con_bloqueos=len(bloqueos),
        igual=1 if igual else 0,
    )
    db.add(fila)
    db.flush()
    _auditar(
        db,
        usuario,
        "AGENTE_APROBACION",
        fila,
        (f"con {len(bloqueos)} bloqueo(s) a la vista" if bloqueos else "sin bloqueos")
        + (" · «Aprobar igual» (G-79)" if igual else ""),
    )
    db.commit()
    logger.info(f"[AGENTE] aprobación #{fila.id}: trabajo {trabajo.id}, glosa {glosa.id}, {accion}")
    return {
        "trabajo_id": trabajo.id,
        "glosa_id": glosa.id,
        "accion": accion,
        "estado": "aprobada",
        "aprobacion_id": fila.id,
        "token": token,
        "expira_en": fila.expira_en.isoformat(),
        "minutos": config.MINUTOS_DE_UNA_APROBACION,
        "huella": actual,
        "con_bloqueos": len(bloqueos),
        "igual": bool(igual),
        "advertencias": list(revision.get("advertencias") or []),
        "siguiente": (
            "Use el token para liberar el borrador."
            if accion == "liberar_borrador"
            else "Use el token para radicar."
        ),
    }


def validar(db, usuario, trabajo: AgenteTrabajoRecord, glosa: Any, token: str, accion: str):
    """La aprobación de ese token, si sirve para `accion` sobre este trabajo y este
    escrito; si no, `TokenInvalido` con el porqué. No la gasta."""
    if not (token or "").strip():
        raise TokenInvalido("Falta el token de la aprobación: apruebe primero.")
    fila = (
        db.query(AgenteAprobacionRecord)
        .filter(AgenteAprobacionRecord.token_hash == _huella_del_token(token.strip()))
        .first()
    )
    if fila is None or fila.trabajo_id != trabajo.id or fila.accion != accion:
        raise TokenInvalido("Esa aprobación no es de este trabajo ni de esta acción.")
    if fila.estado != APROBADA:
        raise TokenInvalido("Esa aprobación ya se usó: si hace falta, vuelva a aprobar.")
    if (fila.aprobado_por or "").lower() != _email(usuario).lower():
        raise TokenInvalido("La aprobación es de otra persona: la usa quien aprobó.")
    vence = _con_zona(fila.expira_en)
    if vence is None or vence <= _ahora():
        raise TokenInvalido(
            f"La aprobación venció (sirve {config.MINUTOS_DE_UNA_APROBACION} minutos): vuelva "
            "a aprobar con el escrito a la vista."
        )
    if fila.payload_hash != huella_del_contenido(glosa):
        raise TokenInvalido(
            "El escrito cambió después de aprobarlo: la aprobación ya no sirve. Revíselo y "
            "vuelva a aprobar."
        )
    return fila


def consumir(db, fila: AgenteAprobacionRecord) -> None:
    """Marca usada la aprobación con un solo UPDATE condicionado: si dos clics llegan a la
    vez, solo uno la gasta. No confirma: quien la usa confirma junto con lo que hace, o
    deshace todo si falla."""
    tomada = (
        db.query(AgenteAprobacionRecord)
        .filter(AgenteAprobacionRecord.id == fila.id, AgenteAprobacionRecord.estado == APROBADA)
        .update({"estado": USADA, "usada_en": _ahora()}, synchronize_session=False)
    )
    if tomada != 1:
        raise TokenInvalido("Esa aprobación ya se usó: si hace falta, vuelva a aprobar.")
    db.expire(fila)


def usar(db, usuario, trabajo: AgenteTrabajoRecord, glosa: Any, token: str, accion: str):
    """`validar` y `consumir` juntos. Devuelve la aprobación ya gastada."""
    fila = validar(db, usuario, trabajo, glosa, token, accion)
    consumir(db, fila)
    return fila


def anotar_en_el_trabajo(trabajo: AgenteTrabajoRecord, fila: AgenteAprobacionRecord) -> None:
    """Lo que el trabajo guarda de la aprobación que se usó: quién, cuándo y las huellas."""
    trabajo.aprobado_por = fila.aprobado_por
    trabajo.aprobado_en = fila.aprobado_en
    trabajo.aprobacion_token_hash = fila.token_hash
    trabajo.aprobacion_payload_hash = fila.payload_hash
    trabajo.actualizado_en = _ahora()


def _por_que_no_se_libero(r: dict) -> str:
    estado = r.get("estado")
    if estado == "sin_escrito":
        return "La glosa no tiene un escrito real: no se libera. Contéstela en Analizar."
    if estado == "no_esta_en_borradores":
        return (
            "La glosa ya salió de la bandeja de aprobación "
            f"(está {r.get('workflow_state') or 'sin estado'})."
        )
    return "No se pudo liberar el borrador."


def liberar(db, usuario, trabajo_id: int, token: str) -> dict[str, Any]:
    """Con un token de `liberar_borrador`, el clic de siempre: la glosa queda RESPONDIDA a
    nombre de quien aprobó, con su fila LIBERADA_POR_HUMANO en la bitácora."""
    from app.services import auto_pilot_worker

    trabajo = consulta._trabajo_visible(db, usuario, trabajo_id)
    glosa = _glosa(db, trabajo)
    posible = acciones_posibles(db, trabajo, glosa)["liberar_borrador"]
    if not posible["puede"]:
        raise NoSePuede(posible["motivo"], codigo="NO_SE_PUEDE_AHORA")
    fila = usar(db, usuario, trabajo, glosa, token, "liberar_borrador")
    trabajo.estado = transicion(trabajo.estado, E.APROBADO_PARA_RADICAR, por_humano=True).value
    anotar_en_el_trabajo(trabajo, fila)
    fila.resultado = "Liberada: la glosa quedó RESPONDIDA a nombre de quien aprobó."
    _auditar(db, usuario, "AGENTE_APROBACION_USADA", fila, "liberó el borrador")
    r = auto_pilot_worker.liberar(db, glosa.id, _email(usuario) or "humano")
    if r.get("estado") != "liberada":
        db.rollback()
        raise NoSePuede(_por_que_no_se_libero(r), codigo="NO_SE_LIBERO")
    return {
        "trabajo_id": trabajo_id,
        "glosa_id": r["glosa_id"],
        "estado": "liberada",
        "estado_del_trabajo": E.APROBADO_PARA_RADICAR.value,
        "mensaje": (
            "El borrador quedó RESPONDIDA a su nombre. Para radicarlo: «Preparar radicación» "
            "y después «Radicar»."
        ),
    }


def _motivo_limpio(texto: Any, paciente: Optional[str]) -> str:
    limpio = sin_rutas(str(texto or "")).strip()[:400]
    if nombra_al_paciente(limpio, paciente):
        return "[el motivo nombraba al paciente: no se guardó]"
    return limpio


def rechazar(db, usuario, trabajo_id: int, motivo: str) -> dict[str, Any]:
    """La persona no aprueba el borrador y dice por qué. El trabajo queda BLOQUEADO y la
    glosa, si sigue en la bandeja, vuelve a revisión manual con el clic de siempre."""
    from app.services import auto_pilot_worker

    trabajo = consulta._trabajo_visible(db, usuario, trabajo_id)
    glosa = _glosa(db, trabajo)
    posible = acciones_posibles(db, trabajo, glosa)["rechazar"]
    if not posible["puede"]:
        raise NoSePuede(posible["motivo"], codigo="NO_SE_PUEDE_AHORA")
    limpio = _motivo_limpio(motivo, getattr(glosa, "paciente", None))
    if len(limpio) < 3:
        raise NoSePuede("Diga en pocas palabras por qué lo rechaza.", codigo="SIN_MOTIVO")
    trabajo.estado = transicion(trabajo.estado, E.BLOQUEADO, por_humano=True).value
    trabajo.error_codigo = "RECHAZADO_POR_HUMANO"
    trabajo.error_mensaje = f"Lo rechazó {_email(usuario)}: {limpio}"[:500]
    trabajo.actualizado_en = _ahora()
    fila = AgenteAprobacionRecord(
        trabajo_id=trabajo.id,
        glosa_id=glosa.id,
        accion="liberar_borrador",
        estado=RECHAZADA,
        aprobado_por=_email(usuario),
        rol=str(getattr(usuario, "rol", "") or "")[:50],
        aprobado_en=_ahora(),
        payload_hash=huella_del_contenido(glosa),
        motivo_rechazo=limpio,
    )
    db.add(fila)
    db.flush()
    _auditar(db, usuario, "AGENTE_RECHAZO", fila, "rechazó el borrador")
    devuelta = _en_la_bandeja(glosa)
    if devuelta:
        auto_pilot_worker.devolver(db, glosa.id, _email(usuario) or "humano", limpio)
    else:
        db.commit()
    return {
        "trabajo_id": trabajo_id,
        "glosa_id": glosa.id,
        "estado": "rechazado",
        "estado_del_trabajo": E.BLOQUEADO.value,
        "mensaje": (
            "Rechazado. La glosa volvió a revisión manual con su motivo."
            if devuelta
            else "Rechazado. La glosa ya había salido de la bandeja: quedó como estaba."
        ),
    }
