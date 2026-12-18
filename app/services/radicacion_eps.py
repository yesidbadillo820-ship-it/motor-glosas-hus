"""Radicación autónoma en los portales de las EPS (V3, Pilar 1).

Arquitectura completa en `docs/ARQUITECTURA_V3_PILAR1_RPA.md`. Aquí vive la
DECISIÓN; el navegador lo maneja el bot del PC (`tools/radicar_glosas_coosalud.py`)
y el transporte lo hace la cola que ya existía (`TrabajoBotRecord`).

Las tres ideas que gobiernan este módulo:

1. LA COLA LLEVA QUÉ RADICAR, NUNCA CÓMO AUTENTICARSE. Las claves de los
   portales viven en `config/entidades.credenciales.json`, en el PC del
   auditor, fuera de la base de datos.

2. ANTE LA DUDA, NO SE ACTÚA. Si el bot pulsó «radicar» y no alcanzó a leer
   el comprobante, la fila queda en EN_PORTAL_SIN_CONFIRMAR y está PROHIBIDO
   reintentar sola: primero una persona (o la pasada de verificación) mira el
   portal. Radicar dos veces le hace daño real al hospital ante la EPS.

3. LOS ESCUDOS DE LA V2 NO SE TOCAN. Nada se radica sin que un humano lo haya
   aprobado: el estado tiene que ser RESPONDIDA, y si la glosa venía del
   Auto-Pilot se exige su fila LIBERADA_POR_HUMANO en la bitácora.
"""

from __future__ import annotations

import hashlib
import re
from datetime import date, datetime, timezone
from typing import Any, Optional

from app.core.logging_utils import logger
from app.services.codigo_de_respuesta import guardado_o_del_texto_fijo
from app.models.db import (
    RAD_EN_PORTAL_SIN_CONFIRMAR,
    RAD_ESTADOS_VIVOS,
    RAD_FALLIDA,
    RAD_HUMANO_REQUERIDO,
    RAD_PENDIENTE,
    RAD_RADICADA,
    RAD_RECLAMADA,
    RAD_VERIFICAR_MANUAL,
    AuditLogRecord,
    AutoPilotBitacoraRecord,
    GlosaRecord,
    RadicacionEpsRecord,
    TrabajoBotRecord,
    UsuarioRecord,
)
from app.services.detector_requiere_soportes import sin_dictamen_real

ACTOR_BOT = "radicador-rpa"

# El estado al que pasa la glosa cuando el portal confirma. Detiene el reloj
# interno del hospital (está en motor_vencimientos.ESTADOS_CERRADOS) y la
# manda a «En espera de EPS».
ESTADO_GLOSA_RADICADA = "RADICADA_EN_EPS"

# El estado con que nace toda glosa: «recién recibida, esperando respuesta HUS»
# (`/glosas/estados`). No es «radicada ante la entidad».
ESTADO_GLOSA_RECIBIDA = "RADICADA"

# Solo se radica lo que un humano dejó listo.
ESTADO_GLOSA_EXIGIDO = "RESPONDIDA"


def esta_radicada_ante_la_entidad(glosa: Any) -> bool:
    """¿La respuesta de esta glosa ya se radicó ante la entidad? Con el robot o con
    «Marcar radicada», la glosa queda en RADICADA_EN_EPS."""
    return (getattr(glosa, "workflow_state", "") or "").strip().upper() == ESTADO_GLOSA_RADICADA


def dejar_radicada(
    db: Any,
    glosa: Any,
    usuario: Any,
    numero: str,
    observacion: str = "",
    fecha: Optional[date] = None,
) -> str:
    """Deja la glosa radicada ante la entidad, con su número, y lo anota en la
    auditoría (MARCAR_RADICADA). Devuelve el estado que tenía antes.

    Lo usan «Marcar radicada» (`/glosas/{id}/marcar-radicada`) y el envío del correo
    desde el buzón del hospital (P-258, `envio_de_la_respuesta`). Cada uno valida
    antes lo suyo: aquí solo se escribe. Salió del router el 26-11-2026, tal cual.
    """
    from app.core.tz import ahora_utc
    from app.repositories.audit_repository import AuditRepository

    numero = (numero or "").strip()
    radicado_anterior = glosa.numero_radicado
    workflow_anterior = glosa.workflow_state or "BORRADOR"
    if fecha:
        # mediodía UTC: el .date() es estable en Bogotá (UTC-5)
        radicado_en = datetime(fecha.year, fecha.month, fecha.day, 12, tzinfo=timezone.utc)
    else:
        radicado_en = ahora_utc()
    glosa.numero_radicado = numero[:50]
    glosa.radicado_en = radicado_en
    glosa.radicado_por = usuario.email
    if observacion:
        glosa.radicado_observacion = observacion[:2000]
    # 25-11-2026 (#9449, PROTEGER; tarea 50): RADICADA_EN_EPS, como el robot. Ponía
    # «RADICADA», el estado con que nace toda glosa, y la ya radicada seguía en el
    # reloj de plazos («crítica» en «Lo urgente de hoy»).
    glosa.workflow_state = ESTADO_GLOSA_RADICADA
    db.commit()
    db.refresh(glosa)

    detalle = f"Radicado N° {numero} ante {glosa.eps or 'entidad'}"
    if fecha:
        detalle += f" el {fecha.isoformat()}"
    if observacion:
        detalle += f" | {observacion}"
    AuditRepository(db).registrar(
        usuario_email=usuario.email,
        usuario_rol=usuario.rol,
        accion="MARCAR_RADICADA",
        tabla="historial",
        registro_id=glosa.id,
        campo="numero_radicado",
        valor_anterior=radicado_anterior,
        valor_nuevo=numero,
        detalle=detalle,
    )
    logger.info(f"Glosa {glosa.id} marcada RADICADA (N° {numero}) por {usuario.email}")
    _con_sus_fichas(db, glosa, usuario.email, usuario.rol)
    return workflow_anterior


def _con_sus_fichas(db: Any, glosa: Any, email: str, rol: str, **datos: Any) -> None:
    """Las otras fichas de la misma glosa quedan radicadas con ella (18-12-2026,
    HUS0000576726: `fichas_de_la_misma_glosa`). Va después de radicar esta, aparte: si
    algo falla aquí, la glosa sigue radicada y se dice en el registro del motor."""
    try:
        from app.services.fichas_de_la_misma_glosa import cerrar_las_de_la_misma_glosa

        if cerrar_las_de_la_misma_glosa(db, glosa, usuario_email=email, usuario_rol=rol, **datos):
            db.commit()
    except Exception:  # noqa: BLE001 — la radicación de esta glosa ya quedó guardada
        logger.exception(f"[RADICACION] glosa {glosa.id}: no se cerraron sus fichas hermanas")
        db.rollback()


def corregir_las_marcadas_a_mano(db: Any) -> int:
    """Las glosas que «Marcar radicada» dejó en el estado con que nacen (tarea 50).

    25-11-2026 (#9449, PROTEGER): el botón ponía `workflow_state = "RADICADA"`, el
    estado de toda glosa recién recibida. La glosa ya radicada seguía en el reloj de
    plazos: salía «crítica» en «Lo urgente de hoy», en Vencimientos, en el Inicio y
    en los correos. Desde ese día el botón la deja en RADICADA_EN_EPS, como el robot.

    Las que ya se marcaron se corrigen aquí: estado de trabajo RADICADA, con la fecha
    y el autor de la radicación, que solo pone el botón (el robot no pone el autor y
    deja la glosa en RADICADA_EN_EPS). Cada una queda en la auditoría, y la segunda
    pasada ya no encuentra nada. Devuelve cuántas corrigió.
    """
    from sqlalchemy import func

    from app.repositories.audit_repository import AuditRepository

    filas = (
        db.query(GlosaRecord)
        .filter(func.upper(func.trim(GlosaRecord.workflow_state)) == ESTADO_GLOSA_RECIBIDA)
        .filter(GlosaRecord.radicado_en.isnot(None))
        .filter(GlosaRecord.radicado_por.isnot(None))
        .all()
    )
    for g in filas:
        g.workflow_state = ESTADO_GLOSA_RADICADA
    if not filas:
        return 0
    db.commit()
    auditoria = AuditRepository(db)
    for g in filas:
        auditoria.registrar(
            usuario_email="motor",
            usuario_rol="SISTEMA",
            accion="ESTADO_CORREGIDO",
            tabla="historial",
            registro_id=g.id,
            campo="workflow_state",
            valor_anterior=ESTADO_GLOSA_RECIBIDA,
            valor_nuevo=ESTADO_GLOSA_RADICADA,
            detalle=(
                f"Marcada radicada por {g.radicado_por} (radicado {g.numero_radicado or 'sin número'}"
                "): el botón la había dejado como recién recibida, y el reloj de plazos la "
                "seguía contando (25-11-2026)."
            ),
            ip="motor",
        )
    logger.info(
        f"[RADICACION] {len(filas)} glosa(s) marcadas radicadas a mano pasan a "
        f"{ESTADO_GLOSA_RADICADA}: el reloj de plazos ya no las cuenta"
    )
    return len(filas)


# Cuántas veces se deja que una fila vuelva a la cola tras una caída temprana
# del bot. A la tercera deja de rebotar y la mira una persona: si un PC se
# cayó tres veces en el mismo sitio, no es mala suerte, es que le falta algo
# (playwright sin instalar, Chrome sin abrir, el motor apagado) y ninguna
# cuarta pasada lo va a arreglar sola.
MAX_INTENTOS_RESCATE = 3

# ── Matriz de portales (decisión del auditor, 03-09-2026) ───────────────
# Usuario y contraseña: el bot puede de punta a punta.
# 27-11-2026 (G-59, FOMAG): Yesid, con la HUS0000580849 abierta en Horus: «LA IDEA
# ES QUE DESDE EL MOTOR LO HAGAMOS PARA QUE QUEDE DE UNA VEZ EN EL MOTOR» y «nunca
# dije que ibamos a poner a mano le dije desde el motor hacer todo». FOMAG pasa a
# tener robot, como Mutual Ser, que también pide reCAPTCHA: el robot entra con la
# sesión guardada en su perfil y, si Horus pide el «No soy un robot», abre la
# ventana con el usuario y la clave puestos y espera a que una persona lo marque.
# Si nadie lo marca, la fila pasa a HUMANO_REQUERIDO con el motivo.
# 09-12-2026 (P-263, G-73): GENESIS (PROTEGER). Yesid: «Se construye, como el de Horus».
# La persona abre el Chrome de GENESIS en el PC y entra con su usuario; el robot usa esa
# sesión. Si ese Chrome no está abierto, la fila pasa a HUMANO_REQUERIDO con el porqué.
PORTALES_AUTOMATIZABLES = {"COOSALUD", "SIMED", "MUTUAL_SER", "FOMAG", "DUSAKAWI", "GENESIS"}
# Captcha o token dinámico: NO son automatizables. Sus filas nacen en
# HUMANO_REQUERIDO — no se promete autonomía donde técnicamente no la hay.
PORTALES_HUMANO_REQUERIDO = {"DGH", "NUEVA_EPS"}
# Donde el robot ESCRIBE la respuesta, y no solo cierra una ya cargada (§11 de
# docs/ARQUITECTURA_V3_PILAR1_RPA.md). En Horus el formulario de respuesta es la
# radicación: cada renglón lleva su código, su texto, lo aceptado y el PDF.
# 03-12-2026 (G-59, SIMED): Yesid, 01-12-2026, con la HUS0000568991 del Dispensario:
# «no me mande a subir nada a mano o desde otra parte que no sea en la bandeja del
# motor». En el SIMED el robot escribe cada objeción (el escrito, aceptado 0 y el PDF)
# y oprime el botón verde (`tools/radicar_glosas_simed.py`).
# 09-12-2026 (G-63, DUSAKAWI): Yesid, con la HUS0000566059: «no, la idea es que se radique
# todo desde el motor como ya se habia quedado claro en la bitacora». En SIE el robot pone
# en cada renglón la respuesta y la observación, sube el PDF y oprime «Enviar»
# (`tools/radicar_glosas_dusakawi.py`).
# 09-12-2026 (P-263, G-73, GENESIS): en «Gestionar Glosa» el robot pone lo aceptado, el
# escrito, el CUV, el .zip con el PDF y el .json del RIPS, y guarda
# (`tools/radicar_glosas_genesis.py`).
PORTALES_QUE_ESCRIBEN_LA_RESPUESTA = {"FOMAG", "SIMED", "DUSAKAWI", "GENESIS"}
#: Los que además piden el CUV y el .json del RIPS de la factura (`cuv_y_rips`).
PORTALES_QUE_PIDEN_CUV_Y_RIPS = {"GENESIS"}

# Cómo se reconoce el portal en el nombre que trae la glosa.
_PISTAS_PORTAL = (
    ("COOSALUD", "COOSALUD"),
    ("MUTUAL", "MUTUAL_SER"),
    ("DISPENSARIO", "SIMED"),
    ("SIMED", "SIMED"),
    ("FOMAG", "FOMAG"),
    ("NUEVA EPS", "NUEVA_EPS"),
    ("NUEVAEPS", "NUEVA_EPS"),
    ("DINAMICA", "DGH"),
    ("DGH", "DGH"),
    # 20-11-2026 (PN-64), Yesid: «Salud Total es una entidad que debe operar
    # normalmente». No tiene robot: se radica por envío (P-218), así que la
    # radica una persona, como antes. Lo que cambia es que el motor la nombra:
    # antes caía en «DESCONOCIDO», como si no la conociera.
    ("SALUD TOTAL", "SALUD_TOTAL"),
    # 09-12-2026 (G-63): la Asociación de Cabildos Indígenas del Cesar y Guajira, que DGH
    # trae como «… DUSAKAWI EPS-I». Su plataforma es SIE.
    ("DUSAKAWI", "DUSAKAWI"),
    # 09-12-2026 (P-263): PROTEGER EPS (antes CAJACOPI, NIT 901543211) se contesta en
    # GENESIS (P-252). En el motor se llama «PROTEGER EPS S.A.S.», «… SUBSIDIADO»,
    # «PROTEGER - CAJACOPI»… «CAJACOPI» solo no se toma: no se sabe si es la misma.
    ("PROTEGER", "GENESIS"),
)


def portal_de(eps: str) -> str:
    """A qué portal pertenece una EPS. Cadena vacía si no se reconoce —
    y lo que no se reconoce NO se radica solo."""
    texto = (eps or "").upper().strip()
    for pista, portal in _PISTAS_PORTAL:
        if pista in texto:
            return portal
    return ""


def clave_idempotencia(glosa: Any) -> str:
    """«eps|factura|codigo|etapa». Reconoce el mismo trabajo aunque cambie el
    id de la glosa. Va con índice ÚNICO en la base: es la barrera física
    contra radicar dos veces."""

    def _limpio(v) -> str:
        return re.sub(r"\s+", " ", str(v or "").strip().upper())

    return "|".join(
        (
            _limpio(getattr(glosa, "eps", "")),
            _limpio(getattr(glosa, "factura", "")),
            _limpio(getattr(glosa, "codigo_glosa", "")),
            _limpio(getattr(glosa, "etapa", "")),
        )
    )[:200]


def sha256_de(ruta: str) -> str:
    """Hash del comprobante. Peso probatorio (engancha con el Pilar 6)."""
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1024 * 1024), b""):
            h.update(bloque)
    return h.hexdigest()


def _vino_del_auto_pilot(db: Any, glosa_id: int) -> bool:
    return (
        db.query(AutoPilotBitacoraRecord)
        .filter(AutoPilotBitacoraRecord.glosa_id == glosa_id)
        .filter(AutoPilotBitacoraRecord.decision == "CANDIDATA")
        .first()
        is not None
    )


def _liberada_por_humano(db: Any, glosa_id: int) -> bool:
    return (
        db.query(AutoPilotBitacoraRecord)
        .filter(AutoPilotBitacoraRecord.glosa_id == glosa_id)
        .filter(AutoPilotBitacoraRecord.decision == "LIBERADA_POR_HUMANO")
        .first()
        is not None
    )


def motivo_no_radicable(db: Any, glosa: Any, *, aunque_no_listo: bool = False) -> Optional[str]:
    """Por qué esta glosa NO puede irse al portal. None = puede.

    Aquí se replican, del lado del servidor, los escudos de la V2: lo que la
    pantalla impide con un botón gris, esto lo impide de verdad.

    G-79 (17-12-2026, HUS0000582761): con `aunque_no_listo` el gestor decidió
    radicarla así. Yesid: «SI ESTAN MAL QUE ESTE MAL ESA MERDA ASI LAS VOY A
    ENVIAR». No se miran los frenos de calidad: el veredicto NO LISTO, el dictamen
    desactualizado (escudo 13), el control de calidad (escudo 9) y los frenos de hoy
    (escudo 15). Los de fondo siguen: el estado, que haya qué radicar, el piloto
    automático y, donde el robot escribe, que cada renglón lleve su texto y su
    código (escudo 14), porque sin eso el robot no tiene qué poner en el portal.
    """
    estado = str(getattr(glosa, "workflow_state", "") or "").upper()

    # Escudo 2 — la cuarentena del Auto-Pilot jamás llega al portal.
    if estado == "PENDIENTE_APROBACION_HUMANA":
        return (
            "Está en la bandeja de borradores del piloto automático: nadie la ha "
            "liberado todavía. Sin clic humano no se radica."
        )
    if estado != ESTADO_GLOSA_EXIGIDO:
        return f"Su estado es {estado or 'desconocido'}, y solo se radica lo que está {ESTADO_GLOSA_EXIGIDO}."

    # 27-11-2026 (FOMAG): donde el robot escribe la respuesta, la glosa del libro
    # que se contestó concepto por concepto (PN-82) tiene su escrito en sus
    # conceptos, y su `dictamen` sigue siendo el letrero de la importación. Esa
    # glosa SÍ tiene qué radicar: lo de cada concepto, como el PDF radicable.
    # En los demás portales el robot cierra una respuesta que se cargó antes, y
    # ese caso no se ha probado con ellos: siguen como estaban.
    escribe = portal_de(getattr(glosa, "eps", "")) in PORTALES_QUE_ESCRIBEN_LA_RESPUESTA
    por_conceptos = False
    if escribe:
        from app.services import respuesta_del_concepto as rdc

        por_conceptos = rdc.lo_contestan_sus_conceptos(db, glosa)

    # 14-10-2026: el letrero del importador («Pendiente de análisis…») cuenta
    # igual que el dictamen vacío — mismo criterio que los demás radicables.
    if sin_dictamen_real(str(getattr(glosa, "dictamen", "") or "")) and not por_conceptos:
        return "No tiene dictamen: no hay nada que radicar."

    # Escudos 2 + 3 — si la propuso la máquina, exige la liberación humana.
    gid = getattr(glosa, "id", None)
    if gid is not None and _vino_del_auto_pilot(db, gid) and not _liberada_por_humano(db, gid):
        return (
            "La propuso el piloto automático y no consta su liberación humana en la "
            "bitácora. Sin ese clic no se radica."
        )

    if not aunque_no_listo:
        motivo = motivo_de_calidad(db, glosa, por_conceptos)
        if motivo:
            return motivo

    # Escudo 14 (27-11-2026, FOMAG) — donde el robot escribe la respuesta, cada
    # renglón tiene que llevar su texto y su código. Una factura contestada a
    # medias no se manda al portal: se dice cuál renglón falta.
    if escribe:
        from app.services import respuesta_del_concepto as rdc

        return rdc.motivo_de_los_renglones(rdc.renglones_para_el_portal(db, glosa))

    return None


def motivo_de_calidad(db: Any, glosa: Any, por_conceptos: bool) -> Optional[str]:
    """Los frenos de calidad del escrito: los que el gestor puede saltar con su
    decisión (G-79). None = el escrito pasa.

    El veredicto NO LISTO y los escudos 13 y 9 (de cada concepto si la contestan sus
    conceptos), y el escudo 15, los frenos de hoy."""
    if por_conceptos:
        # Los escudos 13 y 9 miran el escrito de cada concepto, no el letrero.
        motivo = _motivo_de_sus_conceptos(db, glosa)
        if motivo:
            return motivo
    else:
        motivo = _motivo_del_escrito(db, glosa)
        if motivo:
            return motivo

    # Escudo 15 (27-11-2026, FOMAG HUS0000580849) — el LISTO guardado puede ser de los
    # frenos de otro día. El escrito vuelve a pasar por los de hoy, sin IA, y si no
    # pasa no sale: queda NO LISTO en la Bandeja, con el motivo (`frenos_de_hoy`).
    from app.services.frenos_de_hoy import motivo_para_no_enviar

    return motivo_para_no_enviar(db, glosa) or None


def _motivo_del_escrito(db: Any, glosa: Any, quien: str = "") -> Optional[str]:
    """Los escudos 13 y 9 sobre un escrito: el dictamen vencido y el control de calidad."""
    # Escudo 13 (nuevo) — dictamen obsoleto frente a tarifas o contratos
    # cargados después de generarlo.
    try:
        from app.services.dictamen_stale import motivo_stale

        stale = motivo_stale(glosa, db)
        if stale:
            return f"{quien}El dictamen quedó desactualizado: {stale}"
    except Exception as e:  # noqa: BLE001 — no bloquear por fallo del chequeo
        logger.warning(f"[RADICACION] No se pudo evaluar si el dictamen está vencido: {e}")

    # Escudo 9 — lo que apaga el botón «Marcar como RESPONDIDA» en pantalla
    # también cierra la puerta del portal.
    try:
        from app.services.auditor_dictamen import auditar_dictamen

        aud = auditar_dictamen(glosa, db) or {}
        graves = [h for h in (aud.get("hallazgos") or []) if h.get("severidad") == "alta"]
        if graves:
            return f"{quien}Control de calidad con hallazgo grave: " + str(
                graves[0].get("titulo") or ""
            )
    except Exception as e:  # noqa: BLE001
        logger.warning(f"[RADICACION] No se pudo auditar el dictamen: {e}")
    return None


def _motivo_de_sus_conceptos(db: Any, libro: Any) -> Optional[str]:
    """La glosa del libro contestada por conceptos: su veredicto, que es el de
    todos sus conceptos (`_veredicto_al_dia`), y los escudos 13 y 9 sobre el
    escrito de cada uno."""
    from app.services import respuesta_del_concepto as rdc
    from app.services import veredicto_guardado

    leido = veredicto_guardado.leer(libro)
    if leido.get("estado") == veredicto_guardado.NO_LISTO:
        primero = (leido.get("motivos") or ["algún concepto quedó NO LISTO."])[0]
        return f"El motor la dejó NO LISTO: {primero}"
    for n, (concepto, copia) in enumerate(rdc.conceptos_y_sus_respuestas(db, libro), start=1):
        if copia is None:
            continue
        cual = f"Concepto {n} ({(concepto.codigo_glosa or 'sin código').strip()}): "
        motivo = _motivo_del_escrito(db, copia, cual)
        if motivo:
            return motivo
    return None


def encolar(
    db: Any,
    glosa_ids: list[int],
    trabajo_bot_id: Optional[int] = None,
    pedido_por: str = "",
    rol: str = "",
    *,
    aunque_no_listo: bool = False,
) -> dict:
    """Mete glosas al libro de radicación. NO abre ningún navegador.

    Con `aunque_no_listo` (G-79), el gestor decidió radicarlas con el escrito NO
    LISTO: se saltan solo los frenos de calidad (`motivo_no_radicable`).

    Cada glosa cae en uno de tres sitios:
      · PENDIENTE          → el bot la tomará (portal automatizable)
      · HUMANO_REQUERIDO   → portal con captcha o token: la hace una persona
      · rechazada          → no pasó los escudos; se dice por qué

    Con `pedido_por`, cada glosa que entra al libro deja su nota en la
    auditoría: quién la mandó, la factura, el portal y cómo quedó (PN-65:
    «factura, gestor, origen, fecha, estado»). El libro no tenía dónde decir
    quién la encoló, y una columna nueva pedía tocar la base del PC.
    """
    parte = {
        "encoladas": 0,
        "humano_requerido": 0,
        "rechazadas": [],
        "ya_estaban": 0,
        "reintentadas": 0,
    }
    notas: list[tuple[RadicacionEpsRecord, Any, Optional[str]]] = []

    for gid in glosa_ids[:500]:
        glosa = db.query(GlosaRecord).filter(GlosaRecord.id == gid).first()
        if glosa is None:
            parte["rechazadas"].append({"glosa_id": gid, "motivo": "No existe esa glosa."})
            continue

        motivo = motivo_no_radicable(db, glosa, aunque_no_listo=aunque_no_listo)
        if motivo:
            parte["rechazadas"].append({"glosa_id": gid, "motivo": motivo})
            continue

        clave = clave_idempotencia(glosa)
        # La clave es ÚNICA en la base: hay a lo sumo una fila por glosa.
        previa = (
            db.query(RadicacionEpsRecord)
            .filter(RadicacionEpsRecord.clave_idempotencia == clave)
            .first()
        )
        if previa is not None and previa.estado in RAD_ESTADOS_VIVOS:
            parte["ya_estaban"] += 1
            continue

        portal = portal_de(getattr(glosa, "eps", ""))
        if portal in PORTALES_AUTOMATIZABLES:
            estado = RAD_PENDIENTE
            parte["encoladas"] += 1
        else:
            # Captcha, token dinámico o portal desconocido: lo hace una persona.
            estado = RAD_HUMANO_REQUERIDO
            parte["humano_requerido"] += 1

        if previa is not None:
            # 20-11-2026 (PN-66, «reintentar de forma segura»): la que FALLÓ
            # LIMPIO (no se alcanzó a enviar nada, `marcar_fallida`) vuelve a
            # su misma fila. Antes se insertaba otra con la misma clave y la
            # base la rechazaba: el reintento terminaba en un error 500. La
            # dudosa nunca llega aquí: desde EN_PORTAL_SIN_CONFIRMAR se cae a
            # VERIFICAR_MANUAL, que está viva. Los intentos se conservan.
            antes = previa.estado
            previa.estado = estado
            previa.portal = portal or "DESCONOCIDO"
            previa.trabajo_bot_id = trabajo_bot_id
            previa.actor = ACTOR_BOT
            previa.ultimo_error = (
                f"Se volvió a mandar. La vez anterior: {previa.ultimo_error or antes}"
            )[:4000]
            parte["reintentadas"] += 1
            notas.append((previa, glosa, antes))
            continue

        fila = RadicacionEpsRecord(
            glosa_id=gid,
            clave_idempotencia=clave,
            trabajo_bot_id=trabajo_bot_id,
            eps=str(getattr(glosa, "eps", "") or "")[:200],
            portal=portal or "DESCONOCIDO",
            estado=estado,
            intentos=0,
            actor=ACTOR_BOT,
        )
        db.add(fila)
        notas.append((fila, glosa, None))
    if pedido_por and notas:
        db.flush()  # los números del libro, para la nota
        for fila, glosa, antes in notas:
            db.add(
                AuditLogRecord(
                    usuario_email=pedido_por[:200],
                    usuario_rol=(rol or "")[:50],
                    accion="RADICACION_ENCOLADA",
                    tabla="radicaciones_eps",
                    registro_id=fila.id,
                    campo="estado",
                    valor_anterior=antes,
                    valor_nuevo=fila.estado,
                    detalle=(
                        f"glosa #{fila.glosa_id} · factura {getattr(glosa, 'factura', '') or '-'}"
                        f" · portal {fila.portal} · origen: «Radicar respuestas a glosas»"
                    )[:2000],
                )
            )
    db.commit()
    logger.info(
        f"[RADICACION] encoladas={parte['encoladas']} "
        f"humano={parte['humano_requerido']} rechazadas={len(parte['rechazadas'])}"
    )
    return parte


# Los portales donde hay robot, en el orden en que la pantalla los muestra.
BOT_DEL_PORTAL = {
    "COOSALUD": "coosalud-radicar",
    "SIMED": "simed-radicar",
    "MUTUAL_SER": "mutualser-radicar",
    "FOMAG": "fomag-radicar",
    "DUSAKAWI": "dusakawi-radicar",
    "GENESIS": "genesis-radicar",
}


def listas_para_radicar(
    db: Any, portal: Optional[str] = None, limite: int = 300, usuario: Any = None
) -> dict:
    """Las glosas RESPONDIDA con dictamen que todavía no han pasado por el libro.

    Es lo que la pantalla «Radicar en portales» ofrece para mandar al libro.
    NO corre los escudos pesados (la auditoría del dictamen, el dictamen
    vencido): esos corren al encolar, que devuelve cada rechazo con su
    motivo. Aquí solo se descarta lo que ya está en el libro —vivo,
    radicado o en manos de una persona— para no ofrecer dos veces lo mismo.

    Una consulta para el libro y otra para las glosas: sin N+1, y sin traer
    el texto del dictamen, que es lo que más pesa.

    Con `usuario` gestor, solo las suyas (PN-65, 20-11-2026): las listas, los
    conteos por portal y el «por qué está vacía» salen de sus facturas.
    """
    from app.services import asignacion_de_facturas as asignacion

    from sqlalchemy import and_, exists, func, or_
    from sqlalchemy.orm import load_only

    from app.models.db import ConceptoGlosaRecord
    from app.services.ia_auditora_proactiva import sin_dictamen_de_verdad
    from app.services.respuesta_del_concepto import MINIMO_DEL_ESCRITO

    ya_en_libro = {
        gid
        for (gid,) in db.query(RadicacionEpsRecord.glosa_id)
        .filter(RadicacionEpsRecord.estado.in_(RAD_ESTADOS_VIVOS))
        .all()
    }
    consulta = db.query(GlosaRecord)
    if usuario is not None:
        consulta = asignacion.filtrar(consulta, usuario)
    # 14-10-2026 (revisión en contra): el letrero «Pendiente de análisis» del
    # importador cuenta igual que el dictamen vacío, como en
    # `motivo_no_radicable`. Antes esta lista ofrecía como «lista para radicar»
    # una glosa RESPONDIDA que solo tenía el letrero, no la contaba en «sin
    # dictamen» y al encolarla la rechazaba con «No tiene dictamen». Es la misma
    # condición SQL que usa el rescate de las 6 a. m.
    escrito_propio = and_(
        ~sin_dictamen_de_verdad(), func.length(func.trim(GlosaRecord.dictamen)) > 0
    )
    # 27-11-2026 (FOMAG): o la contestaron concepto por concepto (PN-82), en un
    # portal donde el robot escribe la respuesta. En los demás sigue como estaba.
    # Va en la misma consulta y sin traer ningún texto.
    concepto_contestado = exists().where(
        ConceptoGlosaRecord.glosa_id == GlosaRecord.id,
        func.length(func.trim(ConceptoGlosaRecord.dictamen_html)) > MINIMO_DEL_ESCRITO,
    )
    eps_que_escribe = or_(
        *[
            func.upper(GlosaRecord.eps).like(f"%{pista}%")
            for pista, p in _PISTAS_PORTAL
            if p in PORTALES_QUE_ESCRIBEN_LA_RESPUESTA
        ]
    )
    filas = (
        consulta.options(
            load_only(
                GlosaRecord.id,
                GlosaRecord.eps,
                GlosaRecord.factura,
                GlosaRecord.codigo_glosa,
                GlosaRecord.valor_objetado,
                GlosaRecord.codigo_respuesta,
                GlosaRecord.dictamen_generado_en,
                GlosaRecord.creado_en,
            )
        )
        .filter(GlosaRecord.workflow_state == ESTADO_GLOSA_EXIGIDO)
        .filter(or_(escrito_propio, and_(concepto_contestado, eps_que_escribe)))
        .order_by(GlosaRecord.dictamen_generado_en.desc().nulls_last(), GlosaRecord.id.desc())
        .limit(5000)
        .all()
    )
    # Para que una lista vacía diga POR QUÉ está vacía (07-10-2026: la
    # pantalla afirmaba «todo lo RESPONDIDA ya pasó por el libro» sin saberlo).
    cuenta = db.query(func.count(GlosaRecord.id)).filter(
        GlosaRecord.workflow_state == ESTADO_GLOSA_EXIGIDO
    )
    if usuario is not None:
        cuenta = asignacion.filtrar(cuenta, usuario)
    respondidas = cuenta.scalar() or 0
    en_libro = sum(1 for g in filas if g.id in ya_en_libro)
    por_portal: dict[str, int] = {}
    listas = []
    for g in filas:
        if g.id in ya_en_libro:
            continue
        p = portal_de(g.eps or "") or "DESCONOCIDO"
        por_portal[p] = por_portal.get(p, 0) + 1
        if portal and p != portal.upper():
            continue
        if len(listas) < limite:
            fecha = g.dictamen_generado_en or g.creado_en
            listas.append(
                {
                    "glosa_id": g.id,
                    "factura": g.factura or "",
                    "eps": g.eps or "",
                    "portal": p,
                    "automatizable": p in PORTALES_AUTOMATIZABLES,
                    "codigo_glosa": g.codigo_glosa or "",
                    "codigo_respuesta": g.codigo_respuesta or "",
                    "valor_objetado": float(g.valor_objetado or 0),
                    "dictamen_del": fecha.isoformat() if fecha else None,
                }
            )
    return {
        "total": sum(por_portal.values()),
        "por_portal": por_portal,
        "glosas": listas,
        "bots": BOT_DEL_PORTAL,
        "resumen": {
            "respondidas": int(respondidas),
            "sin_dictamen": max(0, int(respondidas) - len(filas)),
            "ya_en_libro": en_libro,
        },
    }


def corrida_en_curso(
    db: Any, portal: str, equipo: str, trabajo_bot_id: Optional[int] = None
) -> Optional[Any]:
    """La corrida del robot de ese portal que está trabajando ahora (la que
    lanzaron desde la pantalla). El robot no manda su número al reclamar: se
    busca la RECLAMADA de su bot, primero la del mismo PC."""
    if trabajo_bot_id:
        return db.get(TrabajoBotRecord, trabajo_bot_id)
    bot = BOT_DEL_PORTAL.get(portal)
    if not bot:
        return None
    corriendo = (
        db.query(TrabajoBotRecord)
        .filter(TrabajoBotRecord.bot_id == bot, TrabajoBotRecord.estado == "RECLAMADO")
        .order_by(TrabajoBotRecord.id.desc())
        .all()
    )
    for t in corriendo:
        if (t.equipo or "") == (equipo or "")[:200]:
            return t
    return corriendo[0] if corriendo else None


def _quien_la_lanzo(db: Any, corrida: Any) -> Optional[Any]:
    correo = (getattr(corrida, "pedido_por", "") or "").strip().lower()
    if not correo:
        return None
    from sqlalchemy import func

    return db.query(UsuarioRecord).filter(func.lower(UsuarioRecord.email) == correo).first()


def reclamar_una(
    db: Any, portal: str, equipo: str, trabajo_bot_id: Optional[int] = None
) -> Optional[dict]:
    """El bot pide UNA fila. Reclamo atómico: dos agentes no pueden llevarse
    la misma. Devuelve None si no hay nada que radicar.

    20-11-2026 (PN-65): si la corrida la lanzó un gestor, el robot toma solo
    las glosas de ese gestor. Las de otro gestor siguen PENDIENTE en el libro,
    sin perderse, hasta que su gestor (o coordinación) lance el robot: así el
    registro de la corrida de un gestor no nombra facturas que no son suyas.
    La lanzada por coordinación, o desde el PC sin pasar por la pantalla, toma
    todo, como antes. Y la fila queda con el número de la corrida que la tomó.
    """
    from app.services import asignacion_de_facturas as asignacion
    from app.services.robot_desde_la_ventana import (
        glosa_que_pidio_la_ventana,
        la_pidio_aunque_no_listo,
    )

    corrida = corrida_en_curso(db, portal, equipo, trabajo_bot_id)
    consulta = (
        db.query(RadicacionEpsRecord)
        .filter(RadicacionEpsRecord.estado == RAD_PENDIENTE)
        .filter(RadicacionEpsRecord.portal == portal)
    )
    # 27-11-2026: la corrida que pidió la ventana de «Marcar radicada» es para UNA glosa
    # (`robot_desde_la_ventana`). El robot no toma otra del libro, aunque esté antes.
    solo = glosa_que_pidio_la_ventana(corrida) if corrida is not None else None
    if solo is not None:
        consulta = consulta.filter(RadicacionEpsRecord.glosa_id == solo)
    quien = _quien_la_lanzo(db, corrida) if corrida is not None else None
    if quien is not None and asignacion.es_gestor(quien):
        consulta = consulta.join(GlosaRecord, GlosaRecord.id == RadicacionEpsRecord.glosa_id)
        consulta = asignacion.filtrar(consulta, quien)
    fila = consulta.order_by(RadicacionEpsRecord.id).first()
    if fila is None:
        return None
    if corrida is not None and not trabajo_bot_id:
        trabajo_bot_id = corrida.id

    # El WHERE sobre el estado es lo que hace atómico el reclamo: si otro
    # agente se adelantó, actualiza 0 filas y aquí no se toma nada.
    tomadas = (
        db.query(RadicacionEpsRecord)
        .filter(RadicacionEpsRecord.id == fila.id)
        .filter(RadicacionEpsRecord.estado == RAD_PENDIENTE)
        .update(
            {
                "estado": RAD_RECLAMADA,
                "intentos": (fila.intentos or 0) + 1,
                "actor": f"{ACTOR_BOT}@{(equipo or 'pc')[:60]}",
                "trabajo_bot_id": trabajo_bot_id or fila.trabajo_bot_id,
            },
            synchronize_session=False,
        )
    )
    db.commit()
    if not tomadas:
        return None

    glosa = db.query(GlosaRecord).filter(GlosaRecord.id == fila.glosa_id).first()
    if glosa is None:
        marcar_fallida(db, fila.id, "La glosa desapareció entre encolar y radicar.")
        return None

    # Se vuelve a comprobar contra los escudos: entre encolar y radicar
    # pudieron cargarse tarifas nuevas o alguien pudo reabrir la glosa.
    # G-79 (17-12-2026, HUS0000582761): si el gestor la pidió desde la ventana con
    # «Radicar igual», su decisión viaja en la corrida y aquí también vale. Antes la
    # glosa pasaba el encolar y caía aquí a «para una persona».
    motivo = motivo_no_radicable(
        db, glosa, aunque_no_listo=la_pidio_aunque_no_listo(corrida, glosa.id)
    )
    if motivo:
        marcar_humano_requerido(db, fila.id, motivo)
        return None

    return {"radicacion_id": fila.id, **lo_que_lleva_el_robot(db, glosa, fila.portal)}


def lo_que_lleva_el_robot(db: Any, glosa: Any, portal: str) -> dict:
    """Lo que el robot recibe de una glosa: al reclamarla y en el ensayo (FOMAG).

    Donde el robot escribe la respuesta (`PORTALES_QUE_ESCRIBEN_LA_RESPUESTA`),
    va además un renglón por concepto, con su texto, su código y su plata
    (`respuesta_del_concepto.renglones_para_el_portal`)."""
    datos = {
        "glosa_id": glosa.id,
        "eps": glosa.eps,
        "portal": portal,
        "factura": glosa.factura,
        "codigo_glosa": glosa.codigo_glosa,
        # El código de respuesta que el portal pide al cerrar (RE9901, RE9502…).
        # Sin él, el bot tendría que adivinarlo y el portal registraría otro.
        # 12-11-2026: la importación deja el texto fijo de la extemporánea y de
        # la ratificada sin código guardado (1.919 extemporáneas en el PC). El
        # de esos dos textos se lee del escrito: RE9502 y RE9901 (CO-04).
        "codigo_respuesta": guardado_o_del_texto_fijo(glosa),
        "valor_objetado": glosa.valor_objetado,
        "dictamen": glosa.dictamen,
    }
    if portal in PORTALES_QUE_ESCRIBEN_LA_RESPUESTA:
        from app.services.respuesta_del_concepto import renglones_para_el_portal

        datos["renglones"] = renglones_para_el_portal(db, glosa)
    if portal in PORTALES_QUE_PIDEN_CUV_Y_RIPS:
        # P-263: el 25-11 se le daban a mano, con su ruta de Z:. El motor los busca.
        from app.services.cuv_y_rips import de_la_glosa

        datos["archivos"] = de_la_glosa(glosa)
    return datos


def _numero_de_factura(factura: Any) -> str:
    """«HUS0000580849» y «HUS580849» → «580849»: Horus escribe la factura sin los ceros."""
    m = re.search(r"(\d+)\s*$", str(factura or "").strip())
    return (m.group(1).lstrip("0") or "0") if m else str(factura or "").strip().upper()


def para_el_ensayo(db: Any, factura: str, portal: str) -> Optional[dict]:
    """Lo que el robot escribiría en el portal para esa factura, SIN tocar el libro.

    El ensayo del robot de FOMAG llena el formulario de Horus y no guarda: es la
    primera mirada de una persona antes del piloto (regla del piloto, G-59). Por
    eso no reclama la fila ni cuenta un intento. Se toma la glosa del libro de
    esa factura (no las que contestan un concepto, que van ocultas), la más
    reciente, y se dice además si hoy se podría radicar (`motivo`)."""
    numero = _numero_de_factura(factura)
    if not numero:
        return None
    candidatas = [
        g
        for g in db.query(GlosaRecord)
        .filter(GlosaRecord.factura.like(f"%{numero}"))
        .order_by(GlosaRecord.id.desc())
        .all()
        if _numero_de_factura(g.factura) == numero
        and portal_de(getattr(g, "eps", "")) == portal
        and not getattr(g, "responde_concepto_id", None)
    ]
    if not candidatas:
        return None
    # La que espera radicarse va primero; si no hay, la más reciente.
    glosa = next(
        (g for g in candidatas if (g.workflow_state or "").upper() == ESTADO_GLOSA_EXIGIDO),
        candidatas[0],
    )
    return {
        **lo_que_lleva_el_robot(db, glosa, portal),
        "motivo": motivo_no_radicable(db, glosa) or "",
        "estado": glosa.workflow_state or "",
    }


def marcar_en_portal(db: Any, radicacion_id: int) -> dict:
    """Se va a pulsar «radicar» AHORA. Se deja escrito ANTES de pulsar: si se
    corta la luz en el siguiente milisegundo, la fila ya quedó marcada como
    dudosa y nadie la reintentará a ciegas."""
    fila = db.query(RadicacionEpsRecord).filter(RadicacionEpsRecord.id == radicacion_id).first()
    if fila is None:
        return {"estado": "no_existe"}
    fila.estado = RAD_EN_PORTAL_SIN_CONFIRMAR
    db.commit()
    return {"estado": fila.estado}


def confirmar_radicada(
    db: Any,
    radicacion_id: int,
    radicado_numero: str,
    comprobante_ruta: str = "",
    comprobante_sha256: str = "",
) -> dict:
    """El portal devolvió el comprobante. Se escribe la evidencia y la glosa
    pasa a RADICADA_EN_EPS: sale del semáforo de urgencia y entra a «En
    espera de EPS»."""
    fila = db.query(RadicacionEpsRecord).filter(RadicacionEpsRecord.id == radicacion_id).first()
    if fila is None:
        return {"estado": "no_existe"}
    if not (radicado_numero or "").strip():
        return {"estado": "sin_radicado", "detalle": "Un comprobante sin número no es evidencia."}
    if fila.estado == RAD_RADICADA:
        # Idempotente: repetir la confirmación no duplica ni reescribe.
        return {"estado": RAD_RADICADA, "radicado": fila.radicado_numero, "repetida": True}

    fila.estado = RAD_RADICADA
    fila.radicado_numero = radicado_numero.strip()[:120]
    fila.comprobante_ruta = (comprobante_ruta or "")[:500] or None
    fila.comprobante_sha256 = (comprobante_sha256 or "")[:64] or None
    fila.radicado_en = datetime.now(timezone.utc)

    glosa = db.query(GlosaRecord).filter(GlosaRecord.id == fila.glosa_id).first()
    if glosa is not None:
        glosa.workflow_state = ESTADO_GLOSA_RADICADA
        glosa.nota_workflow = (
            f"Radicada en el portal de {fila.eps or 'la EPS'} · radicado {fila.radicado_numero}"
        )[:500]
        # 11-11-2026 (P-192): la fecha de radicado de la glosa. Solo la ponía
        # el botón «Marcar radicada»; en el PC, de 8.019 glosas ninguna la
        # tenía, y por eso Gestión no podía decir cuántas se contestaron a
        # tiempo. Aquí el motor ya tiene la evidencia del portal. Si alguien
        # la había marcado a mano, vale esa fecha: no se pisa.
        if getattr(glosa, "radicado_en", None) is None:
            glosa.radicado_en = fila.radicado_en
    db.commit()
    logger.info(
        f"[RADICACION] glosa={fila.glosa_id} RADICADA en {fila.portal} "
        f"radicado={fila.radicado_numero}"
    )
    if glosa is not None:
        _con_sus_fichas(
            db,
            glosa,
            fila.actor or ACTOR_BOT,
            "ROBOT",
            numero=glosa.numero_radicado or fila.radicado_numero,
            observacion=glosa.radicado_observacion or glosa.nota_workflow or "",
        )
    if glosa is not None:
        # 27-11-2026: si la pidió la ventana de «Marcar radicada» con un GI, queda
        # radicada con el GI y se arma su carpeta (G-58). Nunca tumba la confirmación.
        try:
            from app.services.robot_desde_la_ventana import al_confirmar_el_portal

            al_confirmar_el_portal(db, fila, glosa)
        except Exception:  # noqa: BLE001
            logger.exception(f"[RADICACION] glosa={fila.glosa_id}: lo de después del portal")
            db.rollback()
    return {"estado": RAD_RADICADA, "radicado": fila.radicado_numero}


def marcar_fallida(db: Any, radicacion_id: int, error: str) -> dict:
    """Falló LIMPIO: no se alcanzó a enviar nada. Se puede reintentar."""
    fila = db.query(RadicacionEpsRecord).filter(RadicacionEpsRecord.id == radicacion_id).first()
    if fila is None:
        return {"estado": "no_existe"}
    if fila.estado == RAD_EN_PORTAL_SIN_CONFIRMAR:
        # Desde la duda NO se cae a «fallida»: eso invitaría a reintentar.
        fila.estado = RAD_VERIFICAR_MANUAL
    else:
        fila.estado = RAD_FALLIDA
    fila.ultimo_error = (error or "")[:4000]
    db.commit()
    return {"estado": fila.estado}


def rescatar_reclamada(
    db: Any,
    radicacion_id: int,
    error: str,
    max_intentos: int = MAX_INTENTOS_RESCATE,
) -> dict:
    """El bot se cayó CON LA FILA EN LA MANO, antes de tocar el portal.

    El agujero que tapa: `reclamar_una` marca la fila RECLAMADA y, si el bot
    se muere en el paso siguiente —playwright sin instalar, Chrome sin abrir,
    el navegador que no arranca—, esa fila se quedaba RECLAMADA para siempre.
    No aparecía como pendiente para ningún otro PC, no aparecía como atorada
    para ninguna persona: simplemente desaparecía del mundo con la glosa
    adentro.

    Qué hace: devuelve la fila a PENDIENTE para que otro equipo sano la tome,
    y deja escrito en `ultimo_error` de qué se murió el que la tenía.

    DÓNDE NO SE METE (y es lo importante). Solo rescata filas en RECLAMADA.
    Una fila en EN_PORTAL_SIN_CONFIRMAR NO se toca ni por equivocación: ahí
    ya se pulsó «radicar» y no se leyó el comprobante. Devolverla a la cola
    sería invitar a radicar dos veces la misma glosa, que es el daño real que
    este módulo existe para evitar (idea 2 de la cabecera).

    EL CONTADOR NO SE TOCA ACÁ, y es a propósito: `reclamar_una` ya sumó el
    intento al entregar la fila. Volver a sumarlo haría que el cortacircuito
    saltara a la mitad de los intentos anunciados — dos vueltas en vez de
    tres. Acá solo se LEE para decidir si ya fueron suficientes.
    """
    fila = db.query(RadicacionEpsRecord).filter(RadicacionEpsRecord.id == radicacion_id).first()
    if fila is None:
        return {"estado": "no_existe"}
    if fila.estado != RAD_RECLAMADA:
        # Puede ser una carrera normal (el bot alcanzó a reportar y además
        # avisó de su caída). No es un error: simplemente no hay qué rescatar.
        return {"estado": "no_rescatable", "actual": fila.estado}

    intentos = int(fila.intentos or 0)
    fila.ultimo_error = (error or "")[:4000]

    if intentos >= max_intentos:
        # Cortacircuito: deja de rebotar entre equipos y pasa a manos de una
        # persona, que es quien puede arreglar lo que le falta al PC.
        fila.estado = RAD_HUMANO_REQUERIDO
        db.commit()
        logger.warning(
            f"[RADICACION] rescate agotado glosa={fila.glosa_id} "
            f"intentos={intentos} → {RAD_HUMANO_REQUERIDO}"
        )
        return {"estado": RAD_HUMANO_REQUERIDO, "intentos": intentos, "agotada": True}

    fila.estado = RAD_PENDIENTE
    # Se le quita el sello del PC que la tenía: vuelve a estar libre, y una
    # fila pendiente con el nombre de un equipo encima confunde a quien mira
    # la bandeja.
    fila.actor = ACTOR_BOT
    db.commit()
    logger.info(
        f"[RADICACION] fila rescatada glosa={fila.glosa_id} "
        f"intentos={intentos}/{max_intentos} → {RAD_PENDIENTE}"
    )
    return {"estado": RAD_PENDIENTE, "intentos": intentos, "agotada": False}


def marcar_humano_requerido(db: Any, radicacion_id: int, motivo: str) -> dict:
    """Captcha, token, portal cambiado o dictamen que dejó de ser radicable."""
    fila = db.query(RadicacionEpsRecord).filter(RadicacionEpsRecord.id == radicacion_id).first()
    if fila is None:
        return {"estado": "no_existe"}
    fila.estado = RAD_HUMANO_REQUERIDO
    fila.ultimo_error = (motivo or "")[:4000]
    db.commit()
    return {"estado": fila.estado}


def volver_a_mandar_al_robot(db: Any, fila: Any, quien: str, glosa: Any = None) -> bool:
    """La que quedó para una persona vuelve a la cola del robot, cuando una persona lo
    pide desde la ventana de «Marcar radicada» (27-11-2026, auditoría del día).

    Antes se quedaba ahí para siempre. Si nadie marcaba el captcha de Horus, la glosa
    pasaba a «La radica una persona». La ventana decía «está HUMANO_REQUERIDO» y
    «Radicar respuestas» solo ofrecía «Ya la radiqué». Lo mismo pasaba con las de FOMAG
    que entraron al libro antes del 27-11, cuando FOMAG no tenía robot.

    Es seguro porque el robot nunca deja aquí una que haya guardado algo en el portal:
    la falla de después del primer guardar queda dudosa (`radicador_comun.correr`), y
    esa no vuelve por aquí. Y antes de escribir, el robot mira que la factura siga en
    PENDIENTES y sin contestar. Solo en un portal con robot. Devuelve si la devolvió."""
    if fila is None or fila.estado != RAD_HUMANO_REQUERIDO:
        return False
    if (fila.portal or "") not in PORTALES_AUTOMATIZABLES and glosa is not None:
        # 09-12-2026 (P-263): la de PROTEGER que entró al libro antes de que el motor
        # supiera que su portal es GENESIS quedó sin portal. Se le pone el de hoy.
        hoy = portal_de(getattr(glosa, "eps", "") or "")
        if hoy in PORTALES_AUTOMATIZABLES:
            fila.portal = hoy
    if (fila.portal or "") not in PORTALES_AUTOMATIZABLES:
        return False
    antes = (fila.ultimo_error or "").strip() or "la radicaba una persona"
    fila.estado = RAD_PENDIENTE
    fila.actor = ACTOR_BOT
    fila.ultimo_error = (
        f"Se volvió a mandar al robot desde «Marcar radicada» ({quien or 'sin usuario'}). "
        f"La vez anterior: {antes}"
    )[:4000]
    db.commit()
    return True


def resolver_verificacion(
    db: Any, radicacion_id: int, quedo_radicada: bool, usuario_email: str, radicado_numero: str = ""
) -> dict:
    """La ÚNICA salida de EN_PORTAL_SIN_CONFIRMAR / VERIFICAR_MANUAL: una
    persona miró el portal y dice qué pasó de verdad.

    Y la de HUMANO_REQUERIDO cuando la persona ya la radicó a mano: el botón
    «✔ La radiqué a mano» del libro llamaba aquí y siempre le contestaban «no
    requiere verificación» (20-11-2026, PN-66). Si dice que no la radicó,
    sigue esperándola: no vuelve a la cola, porque ese portal no tiene robot."""
    fila = db.query(RadicacionEpsRecord).filter(RadicacionEpsRecord.id == radicacion_id).first()
    if fila is None:
        return {"estado": "no_existe"}
    if fila.estado == RAD_HUMANO_REQUERIDO and not quedo_radicada:
        return {"estado": RAD_HUMANO_REQUERIDO, "verificada": False}
    if fila.estado not in (RAD_EN_PORTAL_SIN_CONFIRMAR, RAD_VERIFICAR_MANUAL, RAD_HUMANO_REQUERIDO):
        return {"estado": "no_requiere_verificacion", "actual": fila.estado}

    ahora = datetime.now(timezone.utc)
    quien = (usuario_email or "")[:200]
    if quedo_radicada:
        fila.verificado_en = ahora
        fila.verificado_por = quien
        resultado = confirmar_radicada(db, radicacion_id, radicado_numero or "verificado-a-mano")
        return {"estado": resultado.get("estado"), "verificada": True}
    # 17-12-2026, HUS0000585876 (FOMAG): «No quedó» dejaba a la persona en `verificado_por`.
    # La fila volvía a la cola, el robot la radicó, y el motor anotó «Lo verificó <persona>…
    # el robot no la pudo confirmar» (`robot_desde_la_ventana.al_confirmar_el_portal`). Quien
    # dijo que no quedó va en el motivo, y la fila vuelve a la cola sin verificación.
    from app.services.envio_de_la_respuesta import _en_colombia

    hora = _en_colombia(ahora)
    fila.verificado_en = None
    fila.verificado_por = None
    fila.estado = RAD_PENDIENTE
    fila.ultimo_error = (
        "Verificado a mano: no quedó radicada. Vuelve a la cola. Lo dijo "
        f"{quien or 'una persona'} el {hora.strftime('%d/%m/%Y')} a las {hora.strftime('%H:%M')}."
    )
    db.commit()
    return {"estado": RAD_PENDIENTE, "verificada": True}
