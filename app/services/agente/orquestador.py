"""El orquestador del agente de bandeja: preparar una glosa para revisión humana, paso por
paso (17-12-2026, Fase 0 del agente de IA, auditoría del piloto del PR #1547).

En orden:

1. Carga la glosa por su id y mira que sea de quien la pide (hallazgo A6: el servicio no
   confía en que la ruta ya lo miró).
2. Mira que se pueda preparar: abierta, sin escrito real, sin una decisión tomada (A5: el
   código de respuesta NO es una decisión) y fuera de la bandeja de aprobación (A9: el
   flujo se compara sin mayúsculas ni espacios).
3. La reclama: primero el candado de este proceso y después la fila activa en
   `agente_trabajos`, que ningún otro proceso puede duplicar (A10).
4. Revisa los soportes. Si el índice no está listo, o la factura no tiene ninguno, NO llama
   a la IA y el trabajo queda esperando datos (A3).
5. Toma el retrato de la glosa y corre el análisis completo del motor en modo borrador:
   nada se guarda y nada pasa a RESPONDIDA (A1).
6. Descarta el borrador de la sesión, toma la fila para escribir y la vuelve a leer. Si
   alguien la cambió mientras corría la IA, no guarda nada (A2). Si no, pone el borrador y
   deja la glosa en la bandeja de aprobación, con la nota de antes conservada y la
   calificación del motor a la vista (A4). Todo en un solo commit.
7. Después del commit guarda la versión del escrito y la auditoría, cada una con su propio
   commit. Si fallan, el borrador ya quedó y el registro lo dice.

Nunca envía, nunca radica y nunca deja la glosa RESPONDIDA ni ENVIADA. Los registros dicen
el tipo de error, no su texto (A7: el texto puede traer rutas o nombres de archivo).
"""

from __future__ import annotations

import re
import threading
from typing import Any, Optional

from app.core.logging_utils import logger
from app.models.db import AgenteTrabajoRecord, GlosaRecord, UsuarioRecord
from app.services.agente import config, huella, repositorio
from app.services.agente.estado import EstadoTrabajo
from app.services.auto_pilot_worker import ESTADO_CUARENTENA

ACTOR_AGENTE = repositorio.ACTOR_AGENTE

_PASO_TOMAR = "tomar_de_bandeja"
_PASO_SOPORTES = "revisar_soportes"
_PASO_ESCRITO = "preparar_respuesta"
_PASO_REVISION = "dejar_para_revision"

#: Lo que contesta `preparar_glosa` cuando la glosa no se puede preparar y no la toca. Con
#: estas, `preparar_siguiente` pasa a la siguiente candidata (A10).
_NO_SE_PREPARA = frozenset(
    {
        "no_existe",
        "sin_permiso",
        "cerrada",
        "ya_lista_para_revision",
        "ya_tiene_respuesta",
        "con_decision_de_la_entidad",
        "en_curso",
    }
)
_MENSAJE_EN_CURSO = "Ya hay un trabajo preparando esta glosa. Espere a que termine."

#: Los trabajos que terminan esperando datos de ESA glosa (no del índice entero). Con uno
#: de estos en las últimas `config.HORAS_DE_ESPERA`, «siguiente» no vuelve a tomar la glosa.
_ESPERA_SIN_SOPORTES = "SIN_SOPORTES"
_ESPERA_SIN_RESPUESTA = "SIN_RESPUESTA"
_CODIGOS_DE_ESPERA = (_ESPERA_SIN_SOPORTES, _ESPERA_SIN_RESPUESTA)

_ESTADOS_YA_RESPONDIDA = frozenset({"RESPONDIDA", "ENVIADA"})
#: El candado de este proceso: la primera barrera. La que vale entre procesos es la fila
#: activa de `agente_trabajos` (`repositorio.reclamar`).
_EN_CURSO: set[int] = set()
_EN_CURSO_CERROJO = threading.Lock()

#: Una ruta de Windows (C:\\…, \\\\servidor\\…) o de Linux (/home/…) dentro de un mensaje.
_RUTA = re.compile(r"(?:[A-Za-z]:\\|\\\\)[^\s'\"«»]+|(?<![\w.])/(?:[\w.-]+/)+[\w.-]*")


# ─── La glosa: qué se puede preparar ─────────────────────────────────────────────


def _normal(texto: Optional[str]) -> str:
    return (texto or "").strip().upper()


def _numero(valor: Any) -> float:
    try:
        return float(valor or 0)
    except (TypeError, ValueError):
        return 0.0


def _sin_dictamen_real(dictamen: Optional[str]) -> bool:
    from app.services.detector_requiere_soportes import sin_dictamen_real

    return bool(sin_dictamen_real(dictamen))


def _decision_ya_tomada(glosa: GlosaRecord) -> bool:
    """¿Alguien ya decidió la glosa? Lo aceptado mayor que $0, la nota crédito, la
    decisión de la entidad o la radicación.

    Hallazgo A5: el código de respuesta NO cuenta. El re-análisis lo escribe (RE9901)
    aunque el escrito salga en letrero, y `auto_responder_service.decision_ya_tomada`, que
    sí lo cuenta, dejaba la glosa por fuera del agente para siempre después de un intento
    fallido, con el mensaje de que la entidad ya había decidido."""
    return bool(
        _numero(getattr(glosa, "valor_aceptado", 0)) > 0
        or (getattr(glosa, "numero_nota_credito", None) or "").strip()
        or _numero(getattr(glosa, "valor_nota_credito", 0)) > 0
        or (getattr(glosa, "decision_eps", None) or "").strip()
        or getattr(glosa, "radicado_en", None)
    )


def _cerrada(glosa: GlosaRecord) -> bool:
    from app.services.mi_dia import ESTADOS_CERRADOS, WORKFLOW_CERRADOS

    return (
        _normal(glosa.estado) in ESTADOS_CERRADOS
        or _normal(glosa.workflow_state) in WORKFLOW_CERRADOS
    )


def _ya_respondida(glosa: GlosaRecord) -> bool:
    return _normal(glosa.estado) in _ESTADOS_YA_RESPONDIDA


def _en_aprobacion(glosa: GlosaRecord) -> bool:
    """¿Está en la bandeja de aprobación humana? Sin mayúsculas ni espacios (A9)."""
    return _normal(glosa.workflow_state) == ESTADO_CUARENTENA


def _estado_para_revision(estado_previo: Optional[str]) -> str:
    """El estado con que queda la glosa: el abierto que tenía antes, nunca RESPONDIDA ni
    ENVIADA. Sin estado, RADICADA (la regla del piloto, que la auditoría pidió dejar
    escrita y probada)."""
    estado = (estado_previo or "").strip()
    if not estado or estado.upper() in _ESTADOS_YA_RESPONDIDA:
        return "RADICADA"
    return estado


def _por_que_no(glosa: GlosaRecord) -> Optional[tuple[str, str]]:
    """(estado, mensaje) si la glosa no se puede preparar; None si se puede."""
    if _cerrada(glosa):
        return "cerrada", "La glosa ya está cerrada; no se prepara respuesta."
    if _en_aprobacion(glosa) and not _sin_dictamen_real(glosa.dictamen):
        return "ya_lista_para_revision", "La glosa ya está en la bandeja de aprobación humana."
    if _ya_respondida(glosa):
        return "cerrada", "La glosa ya está marcada como respondida o enviada; no se toca."
    if _decision_ya_tomada(glosa):
        return (
            "con_decision_de_la_entidad",
            "La glosa ya tiene una decisión tomada (lo aceptado, la nota crédito, la "
            "respuesta de la entidad o la radicación); el agente no la toca.",
        )
    if not _sin_dictamen_real(glosa.dictamen):
        return "ya_tiene_respuesta", "La glosa ya tiene un escrito real; el agente no lo reemplaza."
    return None


def _es_de_quien(db, usuario: UsuarioRecord, glosa_id: int) -> bool:
    from app.services import bandeja_glosas

    return bool(bandeja_glosas.es_de_quien(db, usuario, glosa_id))


def _cargar(db, glosa: Any) -> Optional[GlosaRecord]:
    """La glosa leída de la base por su id (A6): si llega un objeto, no se confía en lo
    que traiga en memoria. None si no existe o es una copia oculta."""
    glosa_id = glosa if isinstance(glosa, int) else getattr(glosa, "id", None)
    if not isinstance(glosa_id, int) or isinstance(glosa_id, bool):
        return None
    if isinstance(glosa, GlosaRecord) and glosa in db:
        db.expire(glosa)
    with db.no_autoflush:
        g = db.query(GlosaRecord).populate_existing().filter(GlosaRecord.id == glosa_id).first()
    if g is None or _normal(g.estado) == "DUPLICADA_OCULTA":
        return None
    return g


# ─── El candado de este proceso ──────────────────────────────────────────────────


def _reclamar_glosa(glosa_id: int) -> bool:
    """Marca la glosa como «preparándose» en este proceso. La reclamación que vale entre
    procesos es la de la base (`repositorio.reclamar`); esta evita la consulta cuando el
    mismo proceso ya la tiene."""
    with _EN_CURSO_CERROJO:
        if glosa_id in _EN_CURSO:
            return False
        _EN_CURSO.add(glosa_id)
        return True


def _soltar_glosa(glosa_id: int) -> None:
    with _EN_CURSO_CERROJO:
        _EN_CURSO.discard(glosa_id)


# ─── La bandeja: cuál sigue ──────────────────────────────────────────────────────


def _consulta_abierta(db, usuario: UsuarioRecord, alcance: str = "mias"):
    """Las glosas abiertas que el usuario ve en su bandeja, sin escrito real y fuera de la
    bandeja de aprobación, en el orden de la bandeja."""
    from sqlalchemy import func, or_

    from app.services import bandeja_glosas as svc
    from app.services.detector_requiere_soportes import PATRONES_PLACEHOLDER_SQL

    q = db.query(GlosaRecord).filter(
        or_(GlosaRecord.estado.is_(None), GlosaRecord.estado != "DUPLICADA_OCULTA")
    )
    q = q.filter(svc.en_juego())
    q, _alcance = svc._de_quien(db, usuario, q, (alcance or "mias").strip().lower())
    # Los escritos reales se filtran en la consulta para que el límite de filas no esconda
    # glosas pendientes detrás de muchas ya respondidas.
    texto_dictamen = func.trim(func.coalesce(GlosaRecord.dictamen, ""))
    es_placeholder = or_(
        *[
            func.coalesce(GlosaRecord.dictamen, "").ilike(patron)
            for patron in PATRONES_PLACEHOLDER_SQL
        ]
    )
    q = q.filter(or_(texto_dictamen == "", es_placeholder))
    # A9: el flujo sin mayúsculas ni espacios, como en `_en_aprobacion`.
    flujo = func.upper(func.trim(func.coalesce(GlosaRecord.workflow_state, "")))
    q = q.filter(flujo != ESTADO_CUARENTENA)
    return q.order_by(*svc._orden_de_la_bandeja())


def _en_espera(db) -> set[int]:
    """Las glosas cuyo último intento terminó sin escrito real o sin soportes hace menos
    de `config.HORAS_DE_ESPERA`. Una sola consulta."""
    from datetime import datetime, timezone

    desde = datetime.now(timezone.utc) - config.espera()
    filas = (
        db.query(AgenteTrabajoRecord.glosa_id)
        .filter(
            AgenteTrabajoRecord.error_codigo.in_(_CODIGOS_DE_ESPERA),
            AgenteTrabajoRecord.terminado_en >= desde,
        )
        .all()
    )
    return {gid for (gid,) in filas}


def candidatas(
    db, usuario: UsuarioRecord, *, alcance: str = "mias", limite: int = config.CANDIDATAS
) -> list[GlosaRecord]:
    """Las glosas de la bandeja que el agente puede preparar, en orden (hasta `limite`
    filas de la consulta). Se salta las que esperan datos (`_en_espera`): «siguiente» no
    gasta IA dos veces seguidas en la misma glosa."""
    filas = _consulta_abierta(db, usuario, alcance).limit(max(1, int(limite))).all()
    esperando = _en_espera(db)
    return [g for g in filas if g.id not in esperando and _por_que_no(g) is None]


def tomar_de_la_bandeja(
    db, usuario: UsuarioRecord, *, alcance: str = "mias", limite: int = config.CANDIDATAS
) -> Optional[GlosaRecord]:
    """La siguiente glosa abierta que el agente puede preparar, o None.

    Se salta las que ya están en aprobación humana, las ya decididas y las que tienen un
    escrito real: el agente no reescribe lo que ya está listo."""
    lista = candidatas(db, usuario, alcance=alcance, limite=limite)
    return lista[0] if lista else None


# ─── Los soportes ────────────────────────────────────────────────────────────────


def revisar_soportes(db, glosa: GlosaRecord) -> dict[str, Any]:
    """Resumen de los soportes de la factura, sin datos de pacientes.

    `estado` dice en qué está el índice: `listo`, `construyendo`, `sin_indice`,
    `sin_servidor`, `sin_factura` o `error`. Hallazgo A3: antes un índice caído o un
    error se veían como «0 soportes» y el agente seguía a la IA sin expediente."""
    from app.services import bandeja_glosas as svc

    try:
        info = svc.soportes_de_la_glosa(db, glosa) or {}
    except Exception as exc:  # noqa: BLE001 — sin índice se dice, no se tumba el agente
        logger.warning(
            f"[AGENTE-BANDEJA] glosa={getattr(glosa, 'id', '?')}: no se pudo consultar el "
            f"índice de soportes ({type(exc).__name__})"
        )
        return {
            "estado": "error",
            "total": 0,
            "exigidos": 0,
            "citados": 0,
            "exige": [],
            "tipos": [],
            "construyendo": False,
            "motivo": "No se pudo consultar el índice de soportes.",
            "sin_servidor": None,
        }
    soportes = info.get("soportes") or []
    tipos = sorted({str(s.get("tipo") or "") for s in soportes if s.get("tipo")})
    return {
        # Sin el dato, como si no estuviera listo: ante la duda, no se sigue a la IA.
        "estado": str(info.get("estado_indice") or "error"),
        "total": len(soportes),
        "exigidos": sum(1 for s in soportes if s.get("exigido")),
        "citados": sum(1 for s in soportes if s.get("citado")),
        "exige": list(info.get("exige") or []),
        "tipos": tipos,
        "construyendo": bool(info.get("construyendo")),
        "motivo": info.get("motivo"),
        "sin_servidor": info.get("sin_servidor"),
    }


# ─── Lo que se dice ──────────────────────────────────────────────────────────────


def _actor(usuario: UsuarioRecord) -> str:
    return (getattr(usuario, "email", None) or ACTOR_AGENTE).strip()


def _resultado_base(glosa: GlosaRecord, pasos: list[dict]) -> dict[str, Any]:
    return {
        "glosa_id": glosa.id,
        "factura": glosa.factura,
        "entidad": glosa.eps,
        "pasos": pasos,
    }


def _sin_rutas(texto: str) -> str:
    return _RUTA.sub("[ruta]", texto or "")


def _mensaje_del_error(exc: BaseException) -> tuple[str, int]:
    """(mensaje saneado, código HTTP) de un error del análisis (A7)."""
    from fastapi import HTTPException

    if isinstance(exc, HTTPException):
        return _sin_rutas(str(exc.detail))[:500], int(exc.status_code)
    logger.error(f"[AGENTE-BANDEJA] falló el análisis ({type(exc).__name__})")
    return "No se pudo preparar la respuesta de la glosa.", 500


def _veredicto_del_borrador(glosa: GlosaRecord) -> dict[str, Any]:
    """La calificación del motor sobre el borrador (A4): LISTO, NO_LISTO o SIN_CALIFICAR,
    cuántos motivos y lo que falta (sin el texto de los motivos, que puede citar el
    escrito)."""
    from app.services import veredicto_guardado

    try:
        leido = veredicto_guardado.leer(glosa) or {}
    except Exception as exc:  # noqa: BLE001 — sin calificación se dice, no se oculta
        logger.warning(f"[AGENTE-BANDEJA] no se pudo leer el veredicto ({type(exc).__name__})")
        leido = {}
    return {
        "estado": str(leido.get("estado") or veredicto_guardado.SIN_CALIFICAR),
        "motivos": len(leido.get("motivos") or []),
        "faltan": [str(f)[:200] for f in (leido.get("faltan") or [])][:10],
    }


def _riesgo(veredicto: dict[str, Any]) -> str:
    if veredicto["estado"] == "LISTO":
        return "bajo"
    if veredicto["estado"] == "NO_LISTO":
        return "alto"
    return "medio"


def _confianza(score: Any) -> Optional[float]:
    if score is None:
        return None
    try:
        return round(float(score) / 100.0, 4)
    except (TypeError, ValueError):
        return None


def _con_la_nota_de_antes(nota: str, previa: Optional[str], tope: int = config.TOPE_NOTA) -> str:
    """La nota del agente sin borrar la que la glosa ya tenía (observación de A5): la de
    antes va después, recortada si no cabe."""
    previa = (previa or "").strip()
    if not previa:
        return nota[:tope]
    junto = f"{nota} Nota anterior: {previa}"
    if len(junto) <= tope:
        return junto
    cabe = tope - len(nota) - len(" Nota anterior: ") - 1
    if cabe < 20:
        return nota[:tope]
    return f"{nota} Nota anterior: {previa[:cabe]}…"


def _nota_para_revision(
    revision: dict, leidos: Any, veredicto: dict[str, Any], previa: Optional[str]
) -> str:
    nota = (
        "Agente de bandeja: respuesta preparada para revisión humana "
        f"(soportes: {revision.get('total', 0)} en el índice; "
        f"leídos: {leidos if leidos is not None else 'n/d'})."
    )
    if veredicto["estado"] == "NO_LISTO":
        nota += (
            f" OJO: el motor lo calificó NO LISTO ({veredicto['motivos']} motivo(s)); "
            "revíselo antes de liberarlo."
        )
    elif veredicto["estado"] != "LISTO":
        nota += " El motor no alcanzó a calificarlo; revíselo antes de liberarlo."
    return _con_la_nota_de_antes(nota, previa)


def _resumen(salida: dict[str, Any]) -> dict[str, Any]:
    """Lo que se guarda del resultado en `agente_trabajos.resultado_json`: estados y
    conteos, sin textos (los avisos y los faltantes pueden nombrar archivos)."""
    soportes = salida.get("soportes") or {}
    return {
        "estado": salida.get("estado"),
        "glosa_id": salida.get("glosa_id"),
        "soportes_total": soportes.get("total") if isinstance(soportes, dict) else None,
        "soportes_leidos": salida.get("soportes_leidos"),
        "veredicto": (salida.get("veredicto") or {}).get("estado"),
        "avisos": len(salida.get("avisos") or []),
        "faltan": len(salida.get("faltan") or []),
        "campos_cambiados": list(salida.get("campos_cambiados") or []),
    }


# ─── El caso de uso ──────────────────────────────────────────────────────────────


async def preparar_glosa(db, glosa: Any, usuario: UsuarioRecord) -> dict[str, Any]:
    """Toma una glosa (el objeto o su id), revisa sus soportes y deja el escrito para
    revisión humana. Nunca envía ni radica."""
    g = _cargar(db, glosa)
    if g is None:
        glosa_id = glosa if isinstance(glosa, int) else getattr(glosa, "id", None)
        return {
            "glosa_id": glosa_id,
            "pasos": [],
            "estado": "no_existe",
            "mensaje": "Esa glosa no existe.",
        }
    gid = g.id
    if not _es_de_quien(db, usuario, gid):
        return {
            "glosa_id": gid,
            "pasos": [],
            "estado": "sin_permiso",
            "mensaje": "Esa glosa es de otra persona: la prepara su gestor o coordinación.",
        }
    pasos: list[dict] = [
        {
            "paso": _PASO_TOMAR,
            "glosa_id": gid,
            "factura": g.factura,
            "entidad": g.eps,
            "workflow_state": g.workflow_state,
        }
    ]
    base = _resultado_base(g, pasos)
    freno = _por_que_no(g)
    if freno is not None:
        estado, mensaje = freno
        salida = {**base, "estado": estado, "mensaje": mensaje}
        if estado == "ya_lista_para_revision":
            salida["workflow_state"] = g.workflow_state
        return salida
    if not _reclamar_glosa(gid):
        return {**base, "estado": "en_curso", "mensaje": _MENSAJE_EN_CURSO}
    try:
        trabajo = repositorio.reclamar(db, g, usuario, modo=config.modo())
        if trabajo is None:
            return {**base, "estado": "en_curso", "mensaje": _MENSAJE_EN_CURSO}
        trabajo_id = trabajo.id
        try:
            return await _preparar(db, g, usuario, trabajo, pasos, base)
        except Exception as exc:  # noqa: BLE001 — ningún trabajo se queda con la glosa
            logger.error(
                f"[AGENTE-BANDEJA] glosa={gid}: el trabajo se cortó ({type(exc).__name__})"
            )
            _cerrar_por_error(db, trabajo_id)
            return {
                **base,
                "estado": "error",
                "status": 500,
                "mensaje": "No se pudo preparar la respuesta de la glosa.",
            }
    finally:
        _soltar_glosa(gid)


def _cerrar_por_error(db, trabajo_id: int) -> None:
    """Deshace lo que no se guardó y deja el trabajo cerrado en ERROR, para que no siga
    reclamando la glosa. Si ni eso se puede, lo cierra la próxima reclamación
    (`repositorio._cerrar_los_que_se_cayeron`)."""
    try:
        db.rollback()
        trabajo = db.get(AgenteTrabajoRecord, trabajo_id)
        if trabajo is not None and trabajo.activo:
            from datetime import datetime, timezone

            trabajo.estado = EstadoTrabajo.ERROR.value
            trabajo.activo = 0
            trabajo.terminado_en = datetime.now(timezone.utc)
            trabajo.error_codigo = "INESPERADO"
            trabajo.error_mensaje = "El trabajo se cortó; la glosa quedó como estaba."
            db.commit()
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            f"[AGENTE-BANDEJA] trabajo={trabajo_id}: no se pudo cerrar ({type(exc).__name__})"
        )


async def _preparar(
    db,
    g: GlosaRecord,
    usuario: UsuarioRecord,
    trabajo: AgenteTrabajoRecord,
    pasos: list[dict],
    base: dict[str, Any],
) -> dict[str, Any]:
    actor = _actor(usuario)
    transiciones: list[dict] = []
    retrato = huella.tomar_retrato(g)
    trabajo.estado_glosa_previo = retrato.get("estado")
    trabajo.workflow_previo = retrato.get("workflow_state")
    trabajo.nota_workflow_previo = retrato.get("nota_workflow")
    trabajo.huella_inicial = huella.huella(retrato)
    repositorio.pasar(trabajo, EstadoTrabajo.VALIDANDO, transiciones)
    repositorio.pasar(trabajo, EstadoTrabajo.PLANIFICANDO, transiciones)
    repositorio.pasar(trabajo, EstadoTrabajo.RECOPILANDO, transiciones)

    revision = revisar_soportes(db, g)
    pasos.append({"paso": _PASO_SOPORTES, **revision})
    if revision.get("estado") != "listo" or not revision.get("total"):
        return _sin_expediente(db, g, trabajo, transiciones, base, revision, actor)

    repositorio.pasar(trabajo, EstadoTrabajo.ANALIZANDO, transiciones)
    # El trabajo se guarda antes de la IA (la glosa no se ha tocado): mientras corre, los
    # demás procesos ven en qué va.
    db.commit()

    try:
        from app.api.routers.glosas import ReanalizarRequest, _reanalizar_impl

        peticion = ReanalizarRequest(tono="conciliador", modo_respuesta="defender")
        resultado = await _reanalizar_impl(g.id, peticion, db, usuario, modo_borrador=True)
    except Exception as exc:  # noqa: BLE001 — se registra y se le dice al auditor
        db.rollback()
        return _fallo_del_analisis(db, g, trabajo, transiciones, base, revision, actor, exc)

    resultado = resultado if isinstance(resultado, dict) else {}
    # El borrador que dejó el re-análisis en la fila, SIN guardar.
    borrador = huella.tomar_retrato(g)
    dictamen = g.dictamen
    escrito_real = not _sin_dictamen_real(dictamen)
    veredicto = _veredicto_del_borrador(g)
    modelo = str(g.modelo_ia or resultado.get("modelo_ia") or "")
    confianza = _confianza(borrador.get("confianza_score"))
    # A1/A2: el borrador sale de la sesión. Se vuelve a poner abajo solo si es un escrito
    # real y nadie tocó la glosa; si no, la glosa queda como está guardada.
    db.rollback()

    leidos = resultado.get("soportes_leidos")
    en_indice = resultado.get("soportes_en_el_indice")
    avisos = list(resultado.get("avisos") or [])
    pasos.append(
        {
            "paso": _PASO_ESCRITO,
            "soportes_leidos": leidos,
            "soportes_en_el_indice": en_indice,
            "modelo": modelo,
            "caracteres": len((dictamen or "").strip()),
            "avisos": avisos,
            "veredicto": veredicto["estado"],
        }
    )
    repositorio.pasar(trabajo, EstadoTrabajo.REDACTANDO, transiciones)
    if not escrito_real:
        return _sin_respuesta(
            db, g, trabajo, transiciones, base, revision, actor, retrato, veredicto, modelo
        )

    repositorio.pasar(trabajo, EstadoTrabajo.VERIFICANDO, transiciones)
    ajenos = huella.bloquear_y_comparar(db, g, retrato)
    if ajenos:
        return _cambio_durante_el_analisis(
            db, g, trabajo, transiciones, base, revision, actor, ajenos
        )

    huella.poner(g, borrador)
    g.estado = _estado_para_revision(retrato.get("estado"))
    g.workflow_state = ESTADO_CUARENTENA
    nota = _nota_para_revision(revision, leidos, veredicto, retrato.get("nota_workflow"))
    g.nota_workflow = nota
    riesgo = _riesgo(veredicto)
    repositorio.registrar_bitacora(
        db,
        g,
        decision="CANDIDATA",
        regla=(
            "Agente de bandeja: revisó "
            f"{revision.get('total', 0)} soportes ({revision.get('exigidos', 0)} exigidos por "
            f"la causal; el motor leyó {leidos if leidos is not None else 'n/d'}) y dejó el "
            "escrito listo para revisión humana. Calificación del motor: "
            f"{veredicto['estado'].replace('_', ' ')} ({veredicto['motivos']} motivo(s)). "
            "No se envió ni se radicó."
        ),
        actor=actor,
        tipos=revision.get("tipos"),
        confianza=confianza,
        riesgo=riesgo,
        modelo=modelo,
    )
    repositorio.pasar(trabajo, EstadoTrabajo.ESPERANDO_APROBACION, transiciones)
    salida = {
        **base,
        "estado": "lista_para_revision",
        "workflow_state": ESTADO_CUARENTENA,
        "modelo": modelo,
        "confianza": confianza,
        "riesgo": riesgo,
        "veredicto": {"estado": veredicto["estado"], "motivos": veredicto["motivos"]},
        "soportes": revision,
        "soportes_leidos": leidos,
        "soportes_en_el_indice": en_indice,
        "avisos": avisos,
        "mensaje": "La respuesta quedó lista para revisión humana en la bandeja de aprobación.",
    }
    if veredicto["estado"] == "NO_LISTO":
        salida["mensaje"] += " El motor la calificó NO LISTO: revísela antes de liberarla."
    repositorio.cerrar(
        trabajo, pasos=transiciones, resultado=_resumen(salida), confianza=confianza, riesgo=riesgo
    )
    db.commit()

    _despues_de_guardar(db, base["glosa_id"], dictamen, actor, usuario, revision, leidos, modelo)
    pasos.append(
        {
            "paso": _PASO_REVISION,
            "workflow_state": ESTADO_CUARENTENA,
            "nota": nota,
            "puede_liberar": True,
        }
    )
    return salida


def _sin_expediente(db, g, trabajo, transiciones, base, revision, actor) -> dict[str, Any]:
    """El índice no está listo o la factura no tiene soportes: no se llama a la IA (A3)."""
    estado_indice = revision.get("estado")
    if estado_indice == "construyendo":
        estado = "soportes_en_construccion"
        mensaje = "El índice de soportes se está armando. Vuelva a intentarlo cuando termine."
        regla = (
            "El índice de soportes se está armando: el agente no decide con un expediente "
            "incompleto."
        )
    elif estado_indice == "listo":
        estado = "sin_soportes"
        mensaje = (
            "El índice no tiene soportes de esta factura: el agente no la prepara sin "
            "expediente. Revise que la factura esté radicada en el servidor de soportes."
        )
        regla = (
            "La factura no tiene soportes en el índice: el agente no llama a la IA sin expediente."
        )
    else:
        estado = "soportes_no_disponibles"
        mensaje = (
            f"{revision.get('motivo') or 'No se pudo consultar el índice de soportes.'} "
            "El agente no prepara la glosa sin poder leer sus soportes."
        )
        regla = (
            f"Índice de soportes en «{estado_indice}»: el agente no llama a la IA sin poder "
            "leer el expediente."
        )
    repositorio.registrar_bitacora(
        db, g, decision="OMITIDA", regla=regla, actor=actor, tipos=revision.get("tipos")
    )
    repositorio.pasar(trabajo, EstadoTrabajo.ESPERANDO_DATOS, transiciones)
    salida = {**base, "estado": estado, "mensaje": mensaje, "soportes": revision}
    repositorio.cerrar(
        trabajo,
        pasos=transiciones,
        resultado=_resumen(salida),
        # Solo la falta de soportes de ESTA factura hace esperar a «siguiente»; un índice
        # que se arma o un servidor caído son de todas las glosas.
        error_codigo=_ESPERA_SIN_SOPORTES if estado == "sin_soportes" else None,
    )
    db.commit()
    return salida


def _fallo_del_analisis(
    db, g, trabajo, transiciones, base, revision, actor, exc: BaseException
) -> dict[str, Any]:
    """El análisis falló: nada de lo suyo quedó guardado (modo borrador + rollback)."""
    mensaje, status = _mensaje_del_error(exc)
    repositorio.registrar_bitacora(
        db,
        g,
        decision="ERROR",
        regla=f"El agente no pudo preparar la respuesta: {mensaje}"[:1800],
        actor=actor,
        tipos=revision.get("tipos"),
    )
    repositorio.pasar(trabajo, EstadoTrabajo.ERROR, transiciones)
    salida = {**base, "estado": "error", "status": status, "mensaje": mensaje}
    repositorio.cerrar(
        trabajo,
        pasos=transiciones,
        resultado=_resumen(salida),
        error_codigo=f"HTTP_{status}" if status != 500 else type(exc).__name__,
        error_mensaje=mensaje,
    )
    db.commit()
    return salida


def _sin_respuesta(
    db, g, trabajo, transiciones, base, revision, actor, retrato, veredicto, modelo
) -> dict[str, Any]:
    """El motor no dejó un escrito real: la glosa queda como está guardada (A1)."""
    cambiada = huella.comparar(g, retrato)
    repositorio.registrar_bitacora(
        db,
        g,
        decision="SIN_RESPUESTA",
        regla=(
            "El motor no dejó un escrito real (quedó pendiente de soportes o un letrero). "
            "El agente no la pasa a aprobación humana y no guardó nada en la glosa."
        ),
        actor=actor,
        tipos=revision.get("tipos"),
        modelo=modelo,
    )
    repositorio.pasar(trabajo, EstadoTrabajo.ESPERANDO_DATOS, transiciones)
    salida = {
        **base,
        "estado": "sin_respuesta",
        "mensaje": (
            "El motor no produjo un escrito real; la glosa sigue para revisión manual, como estaba."
        ),
        "faltan": veredicto["faltan"],
    }
    if cambiada:
        # No la cambió el agente (no guardó nada): alguien más la tocó mientras corría la IA.
        salida["campos_cambiados"] = cambiada
    repositorio.cerrar(
        trabajo,
        pasos=transiciones,
        resultado=_resumen(salida),
        error_codigo=_ESPERA_SIN_RESPUESTA,
    )
    db.commit()
    return salida


def _cambio_durante_el_analisis(
    db, g, trabajo, transiciones, base, revision, actor, campos: list[str]
) -> dict[str, Any]:
    """Alguien cambió la glosa mientras corría la IA: el agente no guarda su borrador (A2)."""
    repositorio.registrar_bitacora(
        db,
        g,
        decision="BLOQUEADA",
        regla=(
            f"La glosa cambió mientras el motor la analizaba ({', '.join(campos)}): el "
            "agente no pisa lo que hizo una persona y no guardó su borrador."
        ),
        actor=actor,
        tipos=revision.get("tipos"),
    )
    repositorio.pasar(trabajo, EstadoTrabajo.BLOQUEADO, transiciones)
    salida = {
        **base,
        "estado": "cambio_durante_el_analisis",
        "mensaje": (
            "Alguien cambió la glosa mientras el motor la analizaba. El agente no guardó su "
            "borrador para no pisar ese cambio."
        ),
        "campos_cambiados": campos,
    }
    repositorio.cerrar(
        trabajo,
        pasos=transiciones,
        resultado=_resumen(salida),
        error_codigo="CAMBIO_DURANTE_EL_ANALISIS",
    )
    db.commit()
    return salida


def _despues_de_guardar(db, glosa_id, dictamen, actor, usuario, revision, leidos, modelo) -> None:
    """La versión del escrito y la auditoría, ya guardado el borrador. Cada una tiene su
    commit (así lo hacen `guardar_version` y `AuditRepository.registrar`): si fallan, el
    borrador ya quedó y el registro lo dice (observación de la auditoría del piloto)."""
    try:
        from app.api.routers.versiones import guardar_version

        guardar_version(
            db=db,
            glosa_id=glosa_id,
            dictamen_html=dictamen,
            accion="AGENTE_BORRADOR",
            autor_email=actor,
        )
    except Exception as exc:  # noqa: BLE001 — la versión no tumba el borrador ya guardado
        db.rollback()
        logger.warning(
            f"[AGENTE-BANDEJA] glosa={glosa_id}: no se pudo guardar la versión "
            f"({type(exc).__name__})"
        )
    try:
        from app.repositories.audit_repository import AuditRepository

        AuditRepository(db).registrar(
            usuario_email=actor,
            usuario_rol=str(getattr(usuario, "rol", "") or ""),
            accion="AGENTE_BANDEJA_PREPARAR",
            tabla="historial",
            registro_id=glosa_id,
            campo="workflow_state",
            valor_nuevo=ESTADO_CUARENTENA,
            detalle=(
                f"glosa={glosa_id} soportes={revision.get('total', 0)} "
                f"exigidos={revision.get('exigidos', 0)} leidos={leidos} modelo={modelo}"
            ),
        )
    except Exception as exc:  # noqa: BLE001 — la auditoría no tumba el borrador ya guardado
        logger.warning(
            f"[AGENTE-BANDEJA] glosa={glosa_id}: no se pudo auditar ({type(exc).__name__})"
        )


async def preparar_siguiente(
    db, usuario: UsuarioRecord, *, alcance: str = "mias"
) -> dict[str, Any]:
    """Prepara la siguiente glosa abierta de la bandeja. Si otro trabajo ya tiene una, o
    cambió desde que se escogió, pasa a la siguiente (A10)."""
    ids = [g.id for g in candidatas(db, usuario, alcance=alcance)]
    if not ids:
        return {
            "estado": "sin_glosas",
            "mensaje": "No hay glosas abiertas para preparar en su bandeja.",
            "pasos": [],
        }
    ultima: Optional[dict[str, Any]] = None
    for glosa_id in ids:
        ultima = await preparar_glosa(db, glosa_id, usuario)
        if ultima.get("estado") not in _NO_SE_PREPARA:
            return ultima
    return {
        "estado": "en_curso" if (ultima or {}).get("estado") == "en_curso" else "sin_glosas",
        "mensaje": (
            "Las glosas abiertas de su bandeja ya las está preparando otro trabajo, o "
            "cambiaron mientras se escogían. Vuelva a intentarlo en un momento."
        ),
        "pasos": [],
    }
