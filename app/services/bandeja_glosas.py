"""La bandeja de glosas de la página nueva (29-10-2026).

Yesid, 29-10-2026, sobre la bandeja de las maquetas: «no es solo rediseño
visual […] esto es un esquema totalmente diferente mas completo ya que trae
hasta el nombre del usuario el tipo de procedimiento y hasta el pdf de soporte
para volver a subirlo a la entidad». Plan: `docs/PLAN_NUEVO_ESQUEMA_PAGINA.md`,
etapa 3.

* `lista`: la lista de la izquierda, por páginas, con una consulta para las
  glosas y otra para sus conceptos (sin consultas dentro de bucles). No carga
  el escrito de cada glosa; solo el de las que tienen veredicto, para comprobar
  su huella.
* `ficha`: todo lo de una glosa para el panel de la derecha. Nada aquí llama
  a la IA: se muestra lo que el motor ya escribió y calificó.
* `documento_del_paciente`: el documento, leído del RIPS de la factura al
  abrir la ficha, sin guardarlo (P-151, lo propuso Claude). El RIPS y la
  factura (FEV) se buscan primero en el servidor de facturación electrónica y
  después en el de radicación (Yesid, 03-11-2026).

Lo que no se sabe se dice: el facturado solo existe para la factura completa
y solo si vino en las hojas I/R; nunca se pinta lo objetado como facturado
(lección del 17-09-2026, `test_el_panel_dice_cuando_el_facturado_es_supuesto`).
"""

from __future__ import annotations

import re
import threading
from html import unescape
from typing import Any, Optional

from sqlalchemy import and_, case, func, or_, true
from sqlalchemy.orm import Session, load_only

from app.core.logging_utils import logger

from app.models.db import (
    ROL_COORDINADOR,
    ROL_SUPER_ADMIN,
    ROL_VIEWER,
    ConceptoGlosaRecord,
    GlosaRecord,
    UsuarioRecord,
)
from app.services import veredicto_guardado

#: Qué es trabajo abierto: la MISMA regla de «Mi día» (app/services/mi_dia.py,
#: `_cerrada`), para que las dos pantallas no digan cosas distintas. Una glosa
#: analizada pero sin radicar sigue abierta: el gestor todavía tiene que
#: revisar el escrito y subirlo, y ahí es donde importa el LISTO / NO LISTO.
from app.services.mi_dia import ESTADOS_CERRADOS, WORKFLOW_CERRADOS  # noqa: E402

POR_PAGINA_MAX = 100

#: Las que ya no tienen plata en disputa (la RATIFICADA sí la tiene: va a
#: conciliación).
_YA_DECIDIDAS = frozenset(ESTADOS_CERRADOS) - {"RATIFICADA"}

_COLUMNAS_LISTA = (
    GlosaRecord.id,
    GlosaRecord.factura,
    GlosaRecord.numero_radicado,
    GlosaRecord.consecutivo_dgh,
    GlosaRecord.eps,
    GlosaRecord.tercero_nombre,
    GlosaRecord.eps_codigo,
    GlosaRecord.tercero_nit,
    GlosaRecord.paciente,
    GlosaRecord.codigo_glosa,
    GlosaRecord.cups_servicio,
    GlosaRecord.servicio_descripcion,
    GlosaRecord.valor_objetado,
    GlosaRecord.valor_aceptado,
    GlosaRecord.estado,
    GlosaRecord.workflow_state,
    GlosaRecord.etapa,
    GlosaRecord.dias_restantes,
    GlosaRecord.fecha_vencimiento,
    GlosaRecord.fecha_recepcion,
    GlosaRecord.fecha_radicacion_factura,
    GlosaRecord.fecha_documento_dgh,
    GlosaRecord.creado_en,
    GlosaRecord.gestor_nombre,
    GlosaRecord.responsable,
    GlosaRecord.auditor_email,
    GlosaRecord.veredicto_radicar,
    GlosaRecord.confianza_score,
    GlosaRecord.confianza_nivel,
)


class GlosaNoEncontrada(LookupError):
    pass


def es_coordinacion(usuario: UsuarioRecord) -> bool:
    return (usuario.rol or "") in (ROL_SUPER_ADMIN, ROL_COORDINADOR)


def _paciente(usuario: UsuarioRecord, glosa) -> tuple[Optional[str], bool]:
    """El nombre del paciente con la regla de hoy (E00, Ley 1581/2012):
    coordinación ve todo, el VIEWER nunca, el gestor lo suyo y lo sin asignar.
    Devuelve (lo que se muestra, si se ve completo)."""
    from app.api.routers.glosas import _paciente_visible, _puede_ver_paciente

    return _paciente_visible(usuario, glosa), _puede_ver_paciente(usuario, glosa)


def _entidad(glosa) -> str:
    try:
        from app.services.resolver_entidad import resolver_entidad_mostrar

        return resolver_entidad_mostrar(glosa.eps, glosa.tercero_nombre, glosa.eps_codigo) or (
            glosa.eps or ""
        )
    except Exception:  # noqa: BLE001 — sin el resolvedor, el nombre guardado
        return glosa.eps or ""


def correo_de_la_glosa(
    glosa, db: Optional[Session] = None, *, con_el_motor: bool = True
) -> Optional[dict]:
    """Cómo se manda por correo la respuesta de esta glosa, o None si su entidad
    no se contesta así (P-160, `app/data/correo_de_respuesta_de_glosas.json`).

    `con_el_motor=False`: sin lo que ve la pantalla del buzón (el envío ya lo sabe y no
    lo vuelve a leer por cada factura del correo, PN-87).

    26-11-2026. Yesid, con la ventana de «Marcar radicada» de la HUS0000577566
    (FAMISANAR): «no lo veo que arma un correo que deje el correo listo para
    copiarlo y pegarlo luego que pida la evidencia de que se envio el correo y con
    eso arma el GI con la evidencia del envio del correo a la entidad». El correo
    estaba en «Radicar respuestas por entidad»; ahora la ventana lo trae.
    """
    try:
        from app.services.radicacion_entidades import correo_de_respuesta

        nombres = [x for x in (_entidad(glosa), glosa.eps, glosa.tercero_nombre) if x]
        nits = [glosa.tercero_nit] if glosa.tercero_nit else []
        cr = correo_de_respuesta(nombres, nits)
    except Exception:  # noqa: BLE001 — sin la plantilla, la ventana de siempre
        return None
    if cr is not None:
        # P-258 (26-11-2026): si el motor puede enviarlo él mismo desde el buzón del
        # hospital, y en qué modo. Nunca la clave. Si falla, la ventana de PN-84.
        if con_el_motor:
            try:
                from app.services.envio_de_la_respuesta import lo_que_ve_la_pantalla

                cr["motor"] = lo_que_ve_la_pantalla()
            except Exception:  # noqa: BLE001
                cr["motor"] = None
        # 26-11-2026 (HUS0000577566): las cifras del correo son las de la carátula del
        # PDF que se manda (`valores_del_papel`), no las de la ficha de la glosa.
        if db is not None:
            try:
                from app.services.respuesta_del_concepto import valores_del_papel

                v = valores_del_papel(db, glosa)
                cr["valores"] = {"glosado": v.objetado, "aceptado": v.aceptado}
            except Exception:  # noqa: BLE001 — sin las cifras, la ventana usa las de la ficha
                db.rollback()
                cr["valores"] = None
    return cr


def canal_para_la_ventana(
    db: Session, glosa, correo: Optional[dict], *, con_como_va: bool = True
) -> Optional[dict]:
    """Por dónde se contesta la entidad de esta glosa, para «Marcar radicada».

    `con_como_va=False`: sin preguntar cómo va el robot (tres consultas por glosa). Lo
    usa el informe de lo que está por vencer, que recorre muchas (`por_vencer`).

    27-11-2026. Yesid: «la idea es que todas queden como hicimos proteger que desde hay
    mismo el boton de marcar radicada se envie la respuesta sin entrar a otros lados», y
    «no solo fomag quiere que todas las entidades quden como proteger». La ventana envía
    sola por correo (`correo`, P-258) o con el robot del portal (`robot`,
    `robot_desde_la_ventana`). Donde todavía no puede, `texto` dice por dónde se radica
    y por qué el motor no lo hace solo, y la ventana pide la evidencia como siempre."""
    try:
        from app.services.radicacion_entidades import _solo_la_direccion, canal_de
        from app.services.robot_desde_la_ventana import robot_de_la_glosa

        entidad = _entidad(glosa) or glosa.eps or ""
        otros = [x for x in (glosa.eps, glosa.tercero_nombre) if x]
        c = canal_de(entidad, glosa.tercero_nit or "", otros, con_el_correo=False)
        robot = robot_de_la_glosa(db, glosa, con_como_va=con_como_va)
    except Exception:  # noqa: BLE001 — sin el canal, la ventana de siempre
        logger.exception(f"Glosa {getattr(glosa, 'id', '?')}: el canal para la ventana")
        db.rollback()
        return None
    nombre = entidad or "La entidad"
    modo, portal, medio = c["modo"], c["portal_rpa"] or "", c["medio"] or ""
    link = _solo_la_direccion(c["direccion"])
    en = f" ({link})" if link else ""
    if robot or correo:
        texto = ""
    elif modo == "ROBOT":
        texto = (
            f"En {portal} el robot cierra en el portal la respuesta que ya cargó el bot de "
            "respuestas, en paquete, desde «Radicar respuestas». Si ya quedó radicada, deje "
            "aquí el número y la evidencia."
        )
    elif modo == "PERSONA":
        texto = (
            f"{nombre} la radica una persona en su portal ({portal}): pide captcha o token, y "
            "no hay robot (matriz del 03-09-2026). Radíquela allí y deje aquí el número y la "
            "evidencia."
        )
    elif modo == "PORTAL" and portal == "GENESIS":
        # Desde el 09-12-2026 (P-263) el robot de GENESIS radica desde esta ventana las de
        # PROTEGER. Llega aquí la que la ficha reconoce por el NIT y el robot no, porque
        # el nombre de la entidad en la glosa no dice PROTEGER.
        texto = (
            f"{nombre} se contesta en GENESIS{en}. El robot de GENESIS no la toma: el nombre "
            f"de la entidad en la glosa («{glosa.eps or 'sin nombre'}») no dice PROTEGER. "
            "Radíquela allí y deje aquí el número y el pantallazo."
        )
    elif modo == "PORTAL":
        texto = (
            f"{nombre} se contesta en su portal{en}. El motor todavía no tiene su robot "
            "(G-59): radíquela allí y deje aquí el número y el pantallazo."
        )
    elif modo == "CORREO":
        porque = c["aviso"] or (
            f"El motor no le arma el correo: {c['motivo']}"
            if c["motivo"]
            else "El motor no le arma el correo: la ficha no trae las direcciones."
        )
        texto = (
            f"La ficha de Cartera dice «{medio}». {porque} Envíelo usted y deje aquí la "
            "evidencia del envío."
        )
    elif modo == "FISICO":
        texto = (
            f"{nombre} se radica en físico, según la ficha de Cartera. Deje aquí el número del "
            "recibido y la evidencia."
        )
    else:
        texto = (
            f"La ficha de entidades de Cartera no dice por dónde se contesta {nombre}. Deje "
            "aquí el número y la evidencia de cómo se radicó."
        )
    # 30-11-2026 (PN-90). Yesid: «con salud total tenemos algo se reponde por la
    # plataforma de filezilla y se sube el archivo […] la idea es que todo quede y que
    # lo puedan hacer desde la bandeja». La ventana arma el archivo RTAGLOSA con lo
    # contestado en la Bandeja (`salud_total_desde_la_bandeja`).
    from app.services.salud_total_desde_la_bandeja import es_de_salud_total
    from app.services.sanitas_desde_la_bandeja import es_de_sanitas

    salud_total = es_de_salud_total(glosa.eps)
    if salud_total and not robot:
        # El robot (PN-90, 30-11-2026): «⬆ Subir a Salud Total» lo sube él mismo.
        texto = (
            "SALUD TOTAL se contesta con el archivo de respuesta (RTAGLOSA) en la carpeta "
            "RESPUESTA_GLOSA de su FTP. Aquí abajo el motor lo arma con lo contestado en la "
            "Bandeja y, con el GI escrito, «⬆ Subir a Salud Total» lo sube, comprueba que "
            "quedó y deja la evidencia en la carpeta del GI. También puede bajarlo y "
            "subirlo con FileZilla."
        )
    return {
        "modo": modo,
        "portal": portal,
        "medio": medio,
        "direccion": link,
        "ficha": c["ficha"],
        "aviso": c["aviso"],
        "texto": texto,
        "robot": robot,
        "salud_total": salud_total,
        # 30-11-2026 (PN-91): SANITAS se contesta llenando su Excel con lo de la Bandeja.
        "sanitas": es_de_sanitas(glosa.eps),
    }


# 30-10-2026, Yesid: «el documento del paciente va oculto, menos los últimos
# 4 dígitos, en la lista y en la ficha». Se tapa en el motor, antes de
# responder: el número completo no llega a la pantalla (Ley 1581/2012).
_NUMERO_DE_DOCUMENTO = re.compile(r"(?<![A-Za-z\d.-])\d[\d.]{3,}\d(?![A-Za-z\d-]|\.\d)")


def ocultar_documento(texto: Optional[str]) -> Optional[str]:
    """«CC 28203834» → «CC ••••3834». Cualquier número de 5 o más cifras
    (con o sin puntos) queda con sus últimas 4 a la vista."""
    if not texto:
        return texto

    def tapar(m: re.Match) -> str:
        cifras = re.sub(r"\D", "", m.group(0))
        return m.group(0) if len(cifras) < 5 else "••••" + cifras[-4:]

    return _NUMERO_DE_DOCUMENTO.sub(tapar, texto)


def entidad_corta(nombre: Optional[str]) -> str:
    """El nombre corto de la entidad para la lista (30-10-2026, Yesid: «en la
    lista, el nombre corto de la entidad»): sin el código del DGH ni la
    «DIRECCION DE SANIDAD EJERCITO -» de adelante, con el nombre que se le
    da a cada una en el motor (`pagador_normalizer`, P-116)."""
    from app.services.pagador_normalizer import nombre_corto, nombre_visible

    nombre = (nombre or "").strip()
    return nombre_visible(nombre_corto(nombre) or nombre) if nombre else ""


def _dias(glosa) -> Optional[int]:
    from app.services.vencimiento_dinamico import dias_vivos

    return dias_vivos(glosa)


def _iso(v) -> Optional[str]:
    return v.isoformat() if v is not None and hasattr(v, "isoformat") else (str(v) if v else None)


def _filtro_de_quien(db: Session, usuario: UsuarioRecord):
    """Las glosas del gestor (o de su equipo), con la misma regla de «Mis
    glosas» (`GlosaRepository._condiciones_de_gestor`): la estricta, con el
    equipo (PN-70)."""
    from app.repositories.glosa_repository import GlosaRepository

    repo = GlosaRepository(db)
    equipo = repo.emails_del_mismo_equipo(getattr(usuario, "equipo", None))
    return or_(
        *repo._condiciones_de_gestor(usuario.email, getattr(usuario, "nombre", None), equipo)
    )


def _para_aprobar():
    """Los borradores del piloto automático (`auto_pilot_worker.ESTADO_CUARENTENA`):
    la máquina los dejó listos y esperan el clic de una persona, que los libera o
    los devuelve (PN-80, 23-11-2026)."""
    from app.services.auto_pilot_worker import ESTADO_CUARENTENA

    return GlosaRecord.workflow_state == ESTADO_CUARENTENA


def es_de_quien(db: Session, usuario: UsuarioRecord, glosa_id: int) -> bool:
    """¿La glosa es de lo que este usuario ve como «Las mías» (la regla de la
    bandeja, con su equipo, PN-70)? Coordinación y administración, siempre."""
    if es_coordinacion(usuario):
        return True
    return (
        db.query(GlosaRecord.id)
        .filter(GlosaRecord.id == glosa_id, _filtro_de_quien(db, usuario))
        .first()
        is not None
    )


def lo_que_decidio_el_piloto(db: Session, g: GlosaRecord) -> Optional[dict]:
    """Lo que dejó escrito el piloto automático de un borrador: su última decisión
    CANDIDATA en la bitácora (la regla, la confianza, el riesgo y el modelo).
    None si la glosa no está en borradores.

    El corte del OCR deja glosas en el mismo estado, sin fila CANDIDATA y con
    «ERROR_OCR: …» en la nota: `detenida_por_ocr` lo dice. Si la glosa ya tenía
    escrito (el corte fue al volver a analizarla), el escrito de antes se queda.
    `se_puede_liberar` es la misma regla de `auto_pilot_worker.liberar()`: la
    ficha no ofrece «Liberar» cuando el motor no lo dejaría. La ficha puede
    mostrar un escrito de los conceptos o de una versión guardada, y ese no
    cuenta: se libera el escrito de la glosa."""
    from app.models.db import AutoPilotBitacoraRecord
    from app.services.auto_pilot_worker import ESTADO_CUARENTENA
    from app.services.detector_requiere_soportes import sin_dictamen_real
    from app.services.pdf_service import ETIQUETA_ERROR_OCR

    if g.workflow_state != ESTADO_CUARENTENA:
        return None
    b = (
        db.query(AutoPilotBitacoraRecord)
        .filter(
            AutoPilotBitacoraRecord.glosa_id == g.id,
            AutoPilotBitacoraRecord.decision == "CANDIDATA",
        )
        .order_by(AutoPilotBitacoraRecord.id.desc())
        .first()
    )
    return {
        "confianza": b.confianza if b else None,
        "riesgo": (b.riesgo or "") if b else "",
        "regla": (b.regla_aplicada or "") if b else "",
        "modelo": ((b.modelo_utilizado or "") if b else "") or (g.modelo_ia or ""),
        "cuando": _iso(b.creado_en) if b else None,
        "nota": g.nota_workflow,
        "detenida_por_ocr": (g.nota_workflow or "").startswith(ETIQUETA_ERROR_OCR),
        "se_puede_liberar": not sin_dictamen_real(g.dictamen),
    }


def _cerrada():
    """Un estado vacío NO es cerrado (como en Mi día). En SQL, «vacío IN (…)»
    no da ni sí ni no, y con el NOT de «abiertas» la glosa se perdía: por eso
    cada lado exige que el campo tenga valor."""
    return or_(
        and_(GlosaRecord.estado.isnot(None), GlosaRecord.estado.in_(sorted(ESTADOS_CERRADOS))),
        and_(
            GlosaRecord.workflow_state.isnot(None),
            GlosaRecord.workflow_state.in_(sorted(WORKFLOW_CERRADOS)),
        ),
    )


def _orden_de_la_bandeja() -> tuple:
    """El orden de la lista: lo que más pronto vence arriba, lo que no tiene fecha
    al final y, con la misma fecha, la más nueva primero. `ubicacion()` cuenta con
    este mismo orden (T2.3)."""
    return (_fecha_base().is_(None), _fecha_base().asc(), GlosaRecord.id.desc())


def _fecha_base():
    """Desde dónde corre el plazo (`vencimiento_dinamico.dias_restantes_de`)."""
    return func.coalesce(GlosaRecord.fecha_recepcion, GlosaRecord.fecha_radicacion_factura)


def _fecha_limite_por_vencer(umbral: int, hoy=None):
    """La fecha base más reciente a la que le quedan `umbral` días hábiles o
    menos, contados como `vencimiento_dinamico.dias_restantes_hoy` (con los
    festivos). Todo lo recibido ese día o antes «vence en ≤ umbral días»."""
    from datetime import date, timedelta

    from app.services.vencimiento_dinamico import dias_restantes_hoy

    hoy = hoy or date.today()
    d = hoy
    for _ in range(400):
        dias = dias_restantes_hoy(d, hoy)
        if dias is not None and dias <= umbral:
            return d
        d -= timedelta(days=1)
    return None


def en_juego():
    """`motor_vencimientos.esta_en_juego` como condición de la consulta: la
    glosa compite contra el reloj mientras no esté radicada en la EPS ni
    resuelta. Una glosa respondida y sin radicar sigue corriendo (30-10-2026:
    la bandeja la dejaba por fuera y Vencimientos no; «deben salir de una sola
    regla», Yesid)."""
    from app.services.motor_vencimientos import ESTADOS_CERRADOS as RESUELTAS

    fuera = sorted(RESUELTAS)
    return and_(
        or_(GlosaRecord.estado.is_(None), func.upper(func.trim(GlosaRecord.estado)).notin_(fuera)),
        or_(
            GlosaRecord.workflow_state.is_(None),
            func.upper(func.trim(GlosaRecord.workflow_state)).notin_(fuera),
        ),
    )


def _desde_el_dia_siguiente(dia):
    """El primer instante del día siguiente: la fecha base es de ese día o de
    antes si es menor que esto (la columna guarda también la hora)."""
    from datetime import datetime, time, timedelta

    return datetime.combine(dia + timedelta(days=1), time.min)


def _por_vencer():
    """Condición de la consulta para «vencen en ≤ umbral días hábiles»: la
    regla de Vencimientos (`motor_vencimientos.evaluar`): en juego, y con el
    plazo vivo (`dias_vivos`, la fecha base y, sin ella, el plazo guardado) de
    0 (hoy es el último día) a `umbral_critico()` días.

    04-11-2026: sin las ya vencidas, que van en `_vencidas`. Mientras el plazo
    vivo no bajaba de 0, las dos cosas caían juntas aquí, y en Vencimientos lo
    vencido se sumaba a las críticas."""
    from app.services.vencimiento_dinamico import umbral_critico

    umbral = umbral_critico()
    limite = _fecha_limite_por_vencer(umbral)
    sin_fecha = and_(
        _fecha_base().is_(None),
        GlosaRecord.dias_restantes >= 0,
        GlosaRecord.dias_restantes <= umbral,
    )
    if limite is None:
        return and_(en_juego(), sin_fecha)
    con_fecha = and_(_fecha_base().isnot(None), _fecha_base() < _desde_el_dia_siguiente(limite))
    vencida = _fecha_limite_por_vencer(-1)
    if vencida is not None:
        con_fecha = and_(con_fecha, _fecha_base() >= _desde_el_dia_siguiente(vencida))
    return and_(en_juego(), or_(con_fecha, sin_fecha))


def con_plazo_hasta(dias: int, hoy=None):
    """Condición de la consulta para «le quedan `dias` días hábiles o menos»: en juego
    y con el plazo vivo (`vencimiento_dinamico.dias_vivos`) en `dias` o por debajo. Lo
    ya vencido entra: tiene menos días que cualquiera. `hoy`: contado contra ese día
    (el informe de lo que está por vencer deja mirar otro); sin él, el de hoy.

    Con fecha base, la cuenta de hoy; sin ella, el número guardado, que es su único
    plazo. 03-12-2026: de aquí salen «Vencidas» (`dias` = −1) y lo que escoge el aviso
    de lo que está contra el reloj (`GlosaRepository.alertas_proximas`), que hasta ese
    día miraba solo el número guardado."""
    from app.services.vencimiento_dinamico import DIAS_HABILES_PARA_CONTESTAR

    sin_fecha = and_(_fecha_base().is_(None), GlosaRecord.dias_restantes <= dias)
    if dias >= DIAS_HABILES_PARA_CONTESTAR:
        # El plazo vivo nunca pasa del plazo completo: toda la que tiene fecha entra,
        # también la que trae una fecha de recepción posterior a hoy.
        return and_(en_juego(), or_(_fecha_base().isnot(None), sin_fecha))
    limite = _fecha_limite_por_vencer(dias, hoy)
    if limite is None:
        return and_(en_juego(), sin_fecha)
    con_fecha = and_(_fecha_base().isnot(None), _fecha_base() < _desde_el_dia_siguiente(limite))
    return and_(en_juego(), or_(con_fecha, sin_fecha))


def sin_plazo_que_contar():
    """Condición de la consulta para la glosa a la que el motor no le puede contar el
    plazo: no tiene fecha base ni número guardado. `con_plazo_hasta` no la trae nunca,
    porque no hay con qué compararla. El informe de lo que está por vencer la deja entrar
    con el VENCE del libro de Cartera, que es lo único que tiene (04-12-2026). Pasa solo
    en glosas viejas, de antes de que el número se guardara siempre.

    Va aquí, con la cuenta del plazo: fuera de estos archivos nadie nombra el número
    guardado (el candado de `tests/test_api/test_el_plazo_vivo.py`)."""
    return and_(_fecha_base().is_(None), GlosaRecord.dias_restantes.is_(None))


def _vencidas():
    """Condición de la consulta para «Vencidas»: en juego y con el plazo ya
    cumplido, por debajo de 0 días hábiles. Es el nivel VENCIDA de Vencimientos
    (`motor_vencimientos.clasificar`), con la misma fecha base que `dias_vivos`
    (04-11-2026)."""
    return con_plazo_hasta(-1)


def _de_quien(db: Session, usuario: UsuarioRecord, query, alcance: str):
    """Lo que le toca ver: coordinación y el VIEWER pueden ver todas; el
    gestor, lo suyo. Devuelve (query, alcance que de verdad se aplicó)."""
    ve_todas = es_coordinacion(usuario) or usuario.rol == ROL_VIEWER
    if alcance != "todas" or not ve_todas:
        if usuario.rol != ROL_VIEWER:
            query = query.filter(_filtro_de_quien(db, usuario))
        alcance = "mias" if usuario.rol != ROL_VIEWER else "todas"
    return query, alcance


def _ve_al_paciente(usuario: UsuarioRecord):
    """`_puede_ver_paciente` escrita como condición de la consulta:
    coordinación ve todo; el gestor, lo suyo (por correo o por nombre) y lo
    que no tiene dueño."""
    if es_coordinacion(usuario):
        return true()
    sin_correo = func.coalesce(func.trim(GlosaRecord.auditor_email), "") == ""
    sin_nombre = func.coalesce(func.trim(GlosaRecord.gestor_nombre), "") == ""
    condiciones = [and_(sin_correo, sin_nombre)]
    correo = (usuario.email or "").strip().lower()
    if correo:
        condiciones.append(func.lower(func.trim(GlosaRecord.auditor_email)) == correo)
    nombre = (getattr(usuario, "nombre", "") or "").strip().lower()
    if nombre:
        condiciones.append(func.lower(func.trim(GlosaRecord.gestor_nombre)) == nombre)
    return or_(*condiciones)


def _de_la_entidad(query, entidad: str):
    if entidad.strip():
        patron = f"%{entidad.strip()}%"
        query = query.filter(
            or_(GlosaRecord.eps.ilike(patron), GlosaRecord.tercero_nombre.ilike(patron))
        )
    return query


# ── La lista de facturas pegada (E1 del lote, 16-12-2026) ──────────────────
#
# Yesid, 16-12-2026, con el Excel de Cartera de las facturas por vencer: que el
# motor «lea el excel, identifique el problema de cada glosa, encuentre la
# solución y radique por lote». El primer paso: pegar la columna de facturas del
# Excel en la Bandeja y ver solo esas, con lo que falta de cada una. Lo propuso
# Claude (G-75).
#: Cuántas facturas se pueden pegar de una vez (la dirección de la página las lleva).
MAX_FACTURAS_PEGADAS = 300
_FACTURA_PEGADA = re.compile(r"(?:HUS[-_]?)?(\d{4,12})", re.IGNORECASE)


def facturas_de_la_lista(texto: Optional[str]) -> list[str]:
    """Las facturas de una lista pegada, como HUS0000585496, sin repetir y en el orden
    en que vienen. Sirve la columna del Excel tal cual: una por renglón, o separadas
    por coma, punto y coma, tabulador o espacio. Cuenta lo que es una factura entera
    («HUS0000585496», «HUS585496» o «585496»); lo demás (nombres, fechas, valores
    con puntos) no. Hasta `MAX_FACTURAS_PEGADAS`."""
    vistas: list[str] = []
    for pedazo in re.split(r"[\s,;|]+", str(texto or "")):
        m = _FACTURA_PEGADA.fullmatch(pedazo.strip())
        if not m:
            continue
        canonica = f"HUS{int(m.group(1)):010d}"
        if canonica not in vistas:
            vistas.append(canonica)
        if len(vistas) >= MAX_FACTURAS_PEGADAS:
            break
    return vistas


def _formas_de_la_factura(canonica: str) -> tuple[str, ...]:
    """Cómo puede estar guardada en la base: HUS0000585496, HUS585496 o 585496."""
    numero = int(canonica[3:])
    return (canonica, f"HUS{numero}", str(numero))


def _de_las_facturas(query, facturas: Optional[list[str]]):
    """Solo las glosas de esas facturas. Usa el índice de la factura sin espacios y en
    mayúsculas (`ix_historial_factura_norm`)."""
    if not facturas:
        return query
    formas = sorted({f for c in facturas for f in _formas_de_la_factura(c)})
    return query.filter(func.upper(func.trim(GlosaRecord.factura)).in_(formas))


def _canonica(factura: Optional[str]) -> str:
    digitos = re.sub(r"\D", "", str(factura or ""))
    return f"HUS{int(digitos):010d}" if digitos else ""


def lo_de_la_lista(db: Session, usuario: UsuarioRecord, facturas: list[str], en_esta_vista) -> dict:
    """Qué pasó con cada factura pegada: cuántas salen en esta pestaña, cuántas están en
    la bandeja pero en otra pestaña o con otro filtro, y cuáles no están en lo que este
    usuario puede ver. `en_esta_vista` es la consulta de la lista con todos sus filtros."""
    from app.repositories.glosa_repository import _NO_OCULTA_POR_DUPLICADA

    aqui = {
        _canonica(f) for (f,) in en_esta_vista.with_entities(GlosaRecord.factura).order_by(None)
    }
    todas = db.query(GlosaRecord).filter(_NO_OCULTA_POR_DUPLICADA)
    todas, _ = _de_quien(db, usuario, todas, "todas")
    en_la_bandeja = {
        _canonica(f)
        for (f,) in _de_las_facturas(todas, facturas)
        .with_entities(GlosaRecord.factura)
        .order_by(None)
    }
    # E2 del lote (16-12-2026): las glosas de esta pestaña, en el orden de la bandeja,
    # para «Analizar estas N» (la página de siempre las analiza una tras otra).
    glosas = [
        gid
        for (gid,) in en_esta_vista.with_entities(GlosaRecord.id)
        .order_by(*_orden_de_la_bandeja())
        .limit(MAX_FACTURAS_PEGADAS)
    ]
    return {
        "pedidas": len(facturas),
        "en_esta_vista": sum(1 for f in facturas if f in aqui),
        "en_otra_vista": sum(1 for f in facturas if f in en_la_bandeja and f not in aqui),
        "no_estan": [f for f in facturas if f not in en_la_bandeja],
        "tope": MAX_FACTURAS_PEGADAS,
        "glosas": glosas,
    }


def _primer_motivo(texto: Optional[str]) -> Optional[str]:
    """El primer motivo del NO LISTO guardado, para la lista de Inicio."""
    import json

    try:
        motivos = json.loads(texto) if texto else []
    except (TypeError, ValueError):
        return None
    for m in motivos if isinstance(motivos, list) else []:
        if isinstance(m, dict):
            m = m.get("texto") or m.get("motivo") or m.get("detalle") or ""
        m = str(m or "").strip()
        if m:
            return m[:300]
    return None


def _consulta_de_la_bandeja(
    db: Session,
    usuario: UsuarioRecord,
    *,
    alcance: str = "mias",
    vista: str = "abiertas",
    entidad: str = "",
    estado: str = "",
    veredicto: str = "",
    q: str = "",
    causal: str = "",
    vence: bool = False,
    vencidas: bool = False,
    para_aprobar: bool = False,
    columnas: tuple = (),
    facturas: Optional[list[str]] = None,
):
    """La consulta de la lista de la bandeja con todos sus filtros, sin orden ni
    página: la usan `lista()` y `ubicacion()` (T2.3 del encargo del 23-11-2026), para
    que la página que dice el motor sea la misma que muestra la lista. Devuelve la
    consulta y el alcance que de verdad se aplicó. `facturas`: las de una lista pegada
    (`facturas_de_la_lista`), o ninguna."""
    from app.repositories.glosa_repository import _NO_OCULTA_POR_DUPLICADA

    query = db.query(GlosaRecord)
    if columnas:
        query = query.options(load_only(*columnas))
    query = query.filter(_NO_OCULTA_POR_DUPLICADA)

    query, alcance = _de_quien(db, usuario, query, alcance)
    query = _de_las_facturas(query, facturas)

    cerrada = _cerrada()
    if vista == "abiertas":
        query = query.filter(~cerrada)
    elif vista == "cerradas":
        query = query.filter(cerrada)
    query = _de_la_entidad(query, entidad)
    if estado.strip():
        query = query.filter(GlosaRecord.estado == estado.strip().upper())
    if causal.strip():
        # La familia de la causal (TA, SO, AU…): en la cabecera o en un concepto.
        familia = causal.strip().upper()[:2] + "%"
        query = query.filter(
            or_(
                GlosaRecord.codigo_glosa.ilike(familia),
                GlosaRecord.id.in_(
                    db.query(ConceptoGlosaRecord.glosa_id).filter(
                        ConceptoGlosaRecord.codigo_glosa.ilike(familia)
                    )
                ),
            )
        )
    if vence:
        query = query.filter(_por_vencer())
    if vencidas:
        query = query.filter(_vencidas())
    if para_aprobar:
        query = query.filter(_para_aprobar())
    if veredicto in (veredicto_guardado.LISTO, veredicto_guardado.NO_LISTO):
        query = query.filter(GlosaRecord.veredicto_radicar == veredicto)
    elif veredicto == "SIN":
        query = query.filter(GlosaRecord.veredicto_radicar.is_(None))
    texto = q.strip()
    # F3 (revisión del 20-11-2026, 3.3: «No busca por código de glosa»):
    # «#8814» es el número de la glosa, el que sale en la ficha («Glosa
    # #8814»): esa sola, y solo si es de lo que este usuario ve. Lo demás
    # busca también en el NIT de la entidad.
    numero = texto[1:].strip() if texto.startswith("#") else ""
    if re.fullmatch(r"[0-9]{1,12}", numero):
        query = query.filter(GlosaRecord.id == int(numero))
    elif texto:
        patron = f"%{texto}%"
        condiciones = [
            GlosaRecord.factura.ilike(patron),
            GlosaRecord.numero_radicado.ilike(patron),
            GlosaRecord.consecutivo_dgh.ilike(patron),
            GlosaRecord.tercero_nit.ilike(patron),
        ]
        # Buscar por paciente solo donde el nombre se ve (la regla de
        # `_puede_ver_paciente`): si no, el gestor confirmaría el nombre de
        # un paciente que la pantalla le oculta (Ley 1581/2012). El VIEWER
        # no busca por paciente.
        if usuario.rol != ROL_VIEWER:
            condiciones.append(and_(GlosaRecord.paciente.ilike(patron), _ve_al_paciente(usuario)))
        query = query.filter(or_(*condiciones))

    return query, alcance


def lista(
    db: Session,
    usuario: UsuarioRecord,
    *,
    alcance: str = "mias",
    vista: str = "abiertas",
    entidad: str = "",
    estado: str = "",
    veredicto: str = "",
    q: str = "",
    pagina: int = 1,
    por_pagina: int = 30,
    causal: str = "",
    vence: bool = False,
    vencidas: bool = False,
    para_aprobar: bool = False,
    facturas: str = "",
) -> dict:
    """La lista de la bandeja (P-149, lo propuso Claude): el gestor ve lo suyo
    abierto, ordenado por vencimiento; coordinación puede ver todo. El VIEWER
    ve todas, sin el nombre de los pacientes. `vence` son las que vencen en
    ≤ umbral días; `vencidas`, las que ya vencieron (04-11-2026).
    `para_aprobar`: los borradores del piloto automático, que esperan el clic
    de una persona (PN-80, 23-11-2026). `facturas`: una lista pegada (E1 del lote,
    16-12-2026); la respuesta dice en `lista_pegada` qué pasó con cada una."""
    por_pagina = max(5, min(int(por_pagina or 30), POR_PAGINA_MAX))
    pagina = max(1, int(pagina or 1))
    ve_todas = es_coordinacion(usuario) or usuario.rol == ROL_VIEWER
    pegadas = facturas_de_la_lista(facturas)
    query, alcance = _consulta_de_la_bandeja(
        db,
        usuario,
        alcance=alcance,
        vista=vista,
        entidad=entidad,
        estado=estado,
        veredicto=veredicto,
        q=q,
        causal=causal,
        vence=vence,
        vencidas=vencidas,
        para_aprobar=para_aprobar,
        columnas=_COLUMNAS_LISTA,
        facturas=pegadas,
    )

    total = query.count()
    # Lo glosado de TODO lo filtrado (no solo de la página), en una consulta:
    # es la cifra de las tarjetas de Inicio.
    valor_total = (
        query.with_entities(func.coalesce(func.sum(GlosaRecord.valor_objetado), 0))
        .order_by(None)
        .scalar()
    )
    filas = (
        # Lo que más pronto vence, arriba: el plazo corre desde la recepción
        # de la glosa (o, sin ella, desde la radicación de la factura), como
        # lo cuenta `vencimiento_dinamico.dias_vivos`.
        # Es la misma fecha base de `dias_vivos`: la recepción y, sin ella, la
        # radicación de la factura (antes una glosa sin recepción quedaba al
        # final aunque su plazo, contado desde la radicación, ya corriera).
        query.order_by(*_orden_de_la_bandeja())
        .offset((pagina - 1) * por_pagina)
        .limit(por_pagina)
        .all()
    )
    ids = [g.id for g in filas]

    # Los conceptos de la página, en UNA consulta.
    conceptos: dict[int, list[ConceptoGlosaRecord]] = {}
    if ids:
        for c in (
            db.query(ConceptoGlosaRecord)
            .options(
                load_only(
                    ConceptoGlosaRecord.glosa_id,
                    ConceptoGlosaRecord.codigo_glosa,
                    ConceptoGlosaRecord.nombre_glosa,
                    ConceptoGlosaRecord.cups_codigo,
                    ConceptoGlosaRecord.cups_descripcion,
                    ConceptoGlosaRecord.valor_objetado,
                )
            )
            .filter(ConceptoGlosaRecord.glosa_id.in_(ids))
            .order_by(ConceptoGlosaRecord.id)
            .all()
        ):
            conceptos.setdefault(c.glosa_id, []).append(c)

    # La huella del escrito, solo de las que tienen veredicto, en UNA consulta.
    con_veredicto = [g.id for g in filas if g.veredicto_radicar]
    huellas: dict[int, str] = {}
    escritos: dict[int, str] = {}
    motivos: dict[int, Optional[str]] = {}
    if con_veredicto:
        for gid, dictamen, h, m in db.query(
            GlosaRecord.id,
            GlosaRecord.dictamen,
            GlosaRecord.veredicto_huella,
            GlosaRecord.veredicto_motivos,
        ).filter(GlosaRecord.id.in_(con_veredicto)):
            escritos[gid] = dictamen
            huellas[gid] = h
            motivos[gid] = _primer_motivo(m)

    items = []
    for g in filas:
        cs = conceptos.get(g.id, [])
        primero = cs[0] if cs else None
        nombre, completo = _paciente(usuario, g)
        nombre = ocultar_documento(nombre)
        ver = g.veredicto_radicar
        if ver and huellas.get(g.id) != veredicto_guardado.huella(escritos.get(g.id)):
            ver = veredicto_guardado.ESCRITO_CAMBIO
        items.append(
            {
                "id": g.id,
                "factura": g.factura,
                "radicado": g.numero_radicado,
                "consecutivo_dgh": g.consecutivo_dgh,
                "entidad": _entidad(g),
                "entidad_corta": entidad_corta(_entidad(g)),
                "nit": g.tercero_nit,
                "paciente": nombre,
                "paciente_completo": completo,
                "codigo": (g.codigo_glosa or (primero.codigo_glosa if primero else None)),
                "nombre_codigo": primero.nombre_glosa if primero else None,
                "conceptos": len(cs),
                "cups": g.cups_servicio or (primero.cups_codigo if primero else None),
                "servicio": g.servicio_descripcion
                or (primero.cups_descripcion if primero else None),
                "valor_objetado": float(g.valor_objetado or 0),
                "valor_aceptado": float(g.valor_aceptado or 0),
                "estado": g.estado,
                "etapa": g.etapa,
                "dias": _dias(g),
                "fecha_vencimiento": _iso(g.fecha_vencimiento),
                "responsable": g.gestor_nombre or g.responsable or g.auditor_email,
                "veredicto": ver or veredicto_guardado.SIN_CALIFICAR,
                "veredicto_motivo": motivos.get(g.id)
                if ver == veredicto_guardado.NO_LISTO
                else None,
                "confianza": g.confianza_score,
            }
        )
    return {
        "items": items,
        "total": total,
        "valor_total": float(valor_total or 0),
        "pagina": pagina,
        "por_pagina": por_pagina,
        "alcance": alcance,
        "vista": vista,
        "puede_ver_todas": ve_todas,
        "lista_pegada": lo_de_la_lista(db, usuario, pegadas, query) if pegadas else None,
    }


def por_entidad(
    db: Session,
    usuario: UsuarioRecord,
    *,
    alcance: str = "mias",
    entidad: str = "",
    tope: int = 8,
    facturas: Optional[list[str]] = None,
) -> dict:
    """Lo glosado por entidad, para las barras de Inicio (maqueta de Stitch del
    29-10-2026): de TODAS las glosas que le tocan (abiertas y cerradas), cuánto
    se objetó, cuánto se recuperó (`valor_recuperado`), cuánto aceptó el
    hospital (`valor_aceptado`) y cuánto sigue en disputa en lo abierto.

    Lo que no cuadra no se reparte a ojo: si una glosa cerrada no tiene anotado
    ni lo recuperado ni lo aceptado, esa plata va a «sin anotar».

    Una sola consulta agrupada; el nombre de la entidad se resuelve después,
    por cada combinación distinta (que son pocas), con el mismo resolvedor de
    la lista.
    """
    from app.repositories.glosa_repository import _NO_OCULTA_POR_DUPLICADA

    query = db.query(GlosaRecord).filter(_NO_OCULTA_POR_DUPLICADA)
    query, alcance = _de_quien(db, usuario, query, alcance)
    query = _de_las_facturas(_de_la_entidad(query, entidad), facturas)
    abierta = ~_cerrada()
    objetado = func.coalesce(GlosaRecord.valor_objetado, 0)
    aceptado = func.coalesce(GlosaRecord.valor_aceptado, 0)
    filas = (
        query.with_entities(
            GlosaRecord.eps,
            GlosaRecord.tercero_nombre,
            GlosaRecord.eps_codigo,
            func.count(GlosaRecord.id),
            func.sum(case((abierta, 1), else_=0)),
            func.sum(objetado),
            func.sum(func.coalesce(GlosaRecord.valor_recuperado, 0)),
            func.sum(aceptado),
            func.sum(case((abierta, objetado - aceptado), else_=0)),
        )
        .group_by(GlosaRecord.eps, GlosaRecord.tercero_nombre, GlosaRecord.eps_codigo)
        .order_by(None)
        .all()
    )

    class _Fila:  # lo que necesita el resolvedor de la entidad
        def __init__(self, eps, tercero, codigo):
            self.eps, self.tercero_nombre, self.eps_codigo = eps, tercero, codigo

    grupos: dict[str, dict] = {}
    for eps, tercero, codigo, n, n_abiertas, obj, rec, acep, disputa in filas:
        nombre = (_entidad(_Fila(eps, tercero, codigo)) or "").strip() or "Sin entidad"
        gr = grupos.setdefault(
            nombre,
            {
                "entidad": nombre,
                "glosas": 0,
                "abiertas": 0,
                "glosado": 0.0,
                "recuperado": 0.0,
                "aceptado": 0.0,
                "en_disputa": 0.0,
            },
        )
        gr["glosas"] += int(n or 0)
        gr["abiertas"] += int(n_abiertas or 0)
        gr["glosado"] += float(obj or 0)
        gr["recuperado"] += float(rec or 0)
        gr["aceptado"] += float(acep or 0)
        gr["en_disputa"] += max(0.0, float(disputa or 0))
    for gr in grupos.values():
        gr["sin_anotar"] = max(
            0.0, gr["glosado"] - gr["recuperado"] - gr["aceptado"] - gr["en_disputa"]
        )
    ordenadas = sorted(grupos.values(), key=lambda x: x["glosado"], reverse=True)
    return {
        "entidades": ordenadas[: max(1, tope)],
        "total_entidades": len(ordenadas),
        "entidades_con_abiertas": sum(1 for e in ordenadas if e["abiertas"]),
        "alcance": alcance,
    }


def abiertas_y_plazos(todas, con_ids: int = 0) -> dict:
    """Lo abierto y lo que corre contra el reloj de una consulta de glosas.

    Es la cuenta de Inicio, sacada aparte el 11-11-2026 para que el Mando
    ejecutivo pida la misma y no arme otra (decía «560 pendientes» y «188
    vencidas» cuando Inicio y Vencimientos decían 3.903 y 3.590):
    - abiertas: las que no están cerradas en «Mi día» (`_cerrada`);
    - por vencer: las que están en juego (`en_juego`, también la respondida
      sin radicar) de 0 a `umbral_critico()` días hábiles (las CRÍTICAS);
    - vencidas: las de menos de 0 días.
    `todas` ya trae quién ve qué, la entidad y las duplicadas ocultas quitadas.

    12-11-2026: «Inteligencia» contaba las vencidas por su lado, con los días
    guardados, y decía 4.728 donde esta cuenta dice 3.417. Ahora pide esta. Con
    `con_ids` devuelve además cuáles son las primeras de cada grupo
    (`ids_vencidas`, de la más atrasada a la menos; `ids_por_vencer`, de la que
    vence antes a la que vence después), para no volver a escribir la regla.
    """
    from app.services.vencimiento_dinamico import umbral_critico

    umbral = umbral_critico()
    n_abiertas, valor_abiertas = (
        todas.filter(~_cerrada())
        .with_entities(
            func.count(GlosaRecord.id), func.coalesce(func.sum(GlosaRecord.valor_objetado), 0)
        )
        .order_by(None)
        .one()
    )
    n_vencer, valor_vencer, n_vencidas, valor_vencidas, sin_plazo = 0, 0.0, 0, 0.0, 0
    las_vencidas: list[tuple[int, int]] = []
    las_por_vencer: list[tuple[int, int]] = []
    for g in todas.filter(en_juego()).options(
        load_only(
            GlosaRecord.id,
            GlosaRecord.fecha_recepcion,
            GlosaRecord.fecha_radicacion_factura,
            GlosaRecord.dias_restantes,
            GlosaRecord.valor_objetado,
        )
    ):
        valor = float(g.valor_objetado or 0)
        dias = _dias(g)
        if dias is None:
            sin_plazo += 1
            continue
        if dias < 0:
            n_vencidas += 1
            valor_vencidas += valor
            if con_ids:
                las_vencidas.append((dias, g.id))
        elif dias <= umbral:
            n_vencer += 1
            valor_vencer += valor
            if con_ids:
                las_por_vencer.append((dias, g.id))
    cuales = (
        {
            "ids_vencidas": [i for _, i in sorted(las_vencidas)[:con_ids]],
            "ids_por_vencer": [i for _, i in sorted(las_por_vencer)[:con_ids]],
        }
        if con_ids
        else {}
    )
    return {
        **cuales,
        "abiertas": int(n_abiertas or 0),
        "valor_abiertas": float(valor_abiertas or 0),
        "por_vencer": n_vencer,
        "valor_por_vencer": valor_vencer,
        "vencidas": n_vencidas,
        "valor_vencidas": valor_vencidas,
        "sin_plazo": sin_plazo,
        "umbral_dias": umbral,
    }


def ubicacion(
    db: Session, usuario: UsuarioRecord, glosa_id: int, *, por_pagina: int = 30, **filtros
) -> dict:
    """En qué página de la lista cae una glosa, con los filtros y el orden de la lista
    (T2.3 del encargo del 23-11-2026). Así un enlace con `pagina=1&glosa=…` puede
    mostrar la fila de una glosa que está en otra página.

    `pagina` es 0 si la glosa no está en esa lista: otra pestaña, otro filtro, o no
    es de lo que este usuario ve. Cuenta las filas que van antes, con el mismo orden
    de `_orden_de_la_bandeja()`, en dos consultas y sin traer la lista.
    """
    por_pagina = max(5, min(int(por_pagina or 30), POR_PAGINA_MAX))
    if isinstance(filtros.get("facturas"), str):  # la lista pegada, como la manda la página
        filtros["facturas"] = facturas_de_la_lista(filtros["facturas"])
    query, _ = _consulta_de_la_bandeja(db, usuario, **filtros)
    total = query.count()
    base = _fecha_base()
    fila = (
        query.filter(GlosaRecord.id == glosa_id)
        .with_entities(GlosaRecord.id, base.label("base"))
        .order_by(None)
        .first()
    )
    if fila is None:
        return {"pagina": 0, "total": total, "por_pagina": por_pagina}
    if fila.base is not None:
        antes = query.filter(
            or_(
                and_(base.isnot(None), base < fila.base),
                and_(base == fila.base, GlosaRecord.id > glosa_id),
            )
        )
    else:
        antes = query.filter(or_(base.isnot(None), GlosaRecord.id > glosa_id))
    return {"pagina": antes.count() // por_pagina + 1, "total": total, "por_pagina": por_pagina}


# ── La caché del resumen (T4.3 del encargo del 23-11-2026) ─────────────────
#
# El resumen se pide al abrir la bandeja, al abrir Inicio y en cada cambio de
# filtro, y cada vez contaba todo de nuevo. Ahora se guarda 30 segundos en la
# memoria del proceso. La caché guarda el resultado: no cambia la forma de contar.
# - La llave lleva QUIÉN pregunta, no solo el alcance y la entidad: el gestor ve
#   lo suyo aun en «Todas», y con la llave del encargo le saldrían las cifras de
#   otro. Lleva también la base, para que dos bases no compartan cifras.
# - Cualquier cambio a una glosa que pase por el motor la borra al confirmarse
#   (los oyentes de abajo): responder, radicar, calificar, borrar, reasignar,
#   subir glosas nuevas y los cambios en lote. Así la cifra cambia de inmediato.
# - Con varios procesos, cada uno tiene su copia: el cambio que haga uno, el otro
#   lo ve a los 30 segundos. En el PC de cartera el motor corre en un solo proceso.
RESUMEN_SEGUNDOS = 30.0
_resumen_guardado: dict[tuple, tuple[float, dict]] = {}
_resumen_candado = threading.Lock()
_resumen_generacion = 0


def olvidar_resumen() -> None:
    """Borra las cifras guardadas. Lo llaman los oyentes al confirmarse un cambio
    a una glosa (y las pruebas, entre una y otra)."""
    global _resumen_generacion
    with _resumen_candado:
        _resumen_guardado.clear()
        _resumen_generacion += 1


def _llave_del_resumen(db: Session, usuario, alcance: str, entidad: str) -> tuple:
    try:
        base = id(db.get_bind())
    except Exception:  # noqa: BLE001 — sin base conocida, igual se separa por sesión
        base = id(db)
    return (
        base,
        getattr(usuario, "id", None),
        (getattr(usuario, "email", "") or "").strip().lower(),
        (getattr(usuario, "rol", "") or "").strip().upper(),
        alcance,
        entidad or "",
    )


def resumen(
    db: Session,
    usuario: UsuarioRecord,
    *,
    alcance: str = "mias",
    entidad: str = "",
    facturas: str = "",
) -> dict:
    """Las cifras de Inicio y de la bandeja, guardadas 30 segundos (T4.3). Las
    cuenta `_resumen_sin_cache`. Con una lista de facturas pegada (E1 del lote), son
    las de esas facturas y no se guardan: cada lista es distinta."""
    import copy
    import time

    pegadas = facturas_de_la_lista(facturas)
    if pegadas:
        return _resumen_sin_cache(db, usuario, alcance=alcance, entidad=entidad, facturas=pegadas)
    llave = _llave_del_resumen(db, usuario, alcance, entidad)
    ahora = time.monotonic()
    with _resumen_candado:
        guardado = _resumen_guardado.get(llave)
        generacion = _resumen_generacion
    if guardado is not None and ahora - guardado[0] < RESUMEN_SEGUNDOS:
        return copy.deepcopy(guardado[1])
    datos = _resumen_sin_cache(db, usuario, alcance=alcance, entidad=entidad)
    with _resumen_candado:
        # Si mientras se contaba se confirmó un cambio, estas cifras ya son viejas:
        # se devuelven, pero no se guardan.
        if generacion == _resumen_generacion:
            _resumen_guardado[llave] = (ahora, copy.deepcopy(datos))
    return datos


def _resumen_sin_cache(
    db: Session,
    usuario: UsuarioRecord,
    *,
    alcance: str = "mias",
    entidad: str = "",
    facturas: Optional[list[str]] = None,
) -> dict:
    """Las cifras de Inicio (maqueta de Stitch del 29-10-2026), con la MISMA
    regla de la bandeja: lo abierto es lo de «Mi día», y el gestor ve lo suyo.

    * abiertas: cuántas y cuánto se glosó en ellas;
    * por_vencer: la regla de Vencimientos, una sola (30-10-2026): las que
      están en juego (`en_juego`, también la respondida sin radicar) de 0 a
      `umbral_critico()` días hábiles, contadas con `dias_vivos` (las CRÍTICAS
      de Vencimientos); y aparte, en `vencidas`, las de menos de 0 días (las
      VENCIDAS). Hasta el 04-11-2026 las vencidas iban dentro de las otras;
    * sin_calificar: las abiertas sin veredicto, y cuántas tienen escrito
      (las que se pueden calificar en lote, sin IA);
    * listas / no_listas: lo que el motor calificó al escribir. Se cuenta con
      lo guardado; si el escrito se editó después, la bandeja lo muestra como
      «El escrito cambió» (comprobar la huella de todas costaría leer todos
      los escritos);
    * por_entidad: las barras de abajo.

    Tres consultas: la de los plazos, la de los veredictos y la agrupada.
    """
    from app.repositories.glosa_repository import _NO_OCULTA_POR_DUPLICADA

    todas = db.query(GlosaRecord).filter(_NO_OCULTA_POR_DUPLICADA)
    todas, alcance = _de_quien(db, usuario, todas, alcance)
    todas = _de_las_facturas(_de_la_entidad(todas, entidad), facturas)
    base = todas.filter(~_cerrada())

    plazos = abiertas_y_plazos(todas)
    umbral = plazos["umbral_dias"]
    n_abiertas, valor_abiertas = plazos["abiertas"], plazos["valor_abiertas"]
    n_vencer, valor_vencer = plazos["por_vencer"], plazos["valor_por_vencer"]
    n_vencidas, valor_vencidas = plazos["vencidas"], plazos["valor_vencidas"]

    calificadas = {
        ver: (int(n or 0), float(v or 0))
        for ver, n, v in base.with_entities(
            GlosaRecord.veredicto_radicar,
            func.count(GlosaRecord.id),
            func.coalesce(func.sum(GlosaRecord.valor_objetado), 0),
        )
        .filter(GlosaRecord.veredicto_radicar.isnot(None))
        .group_by(GlosaRecord.veredicto_radicar)
        .order_by(None)
    }
    listas = calificadas.get(veredicto_guardado.LISTO, (0, 0.0))
    no_listas = calificadas.get(veredicto_guardado.NO_LISTO, (0, 0.0))
    # Las que no tienen veredicto, y de ellas las que ya tienen escrito.
    con_escrito = func.length(func.trim(func.coalesce(GlosaRecord.dictamen, ""))) > 0
    n_sin, valor_sin, n_sin_con_escrito = (
        base.filter(GlosaRecord.veredicto_radicar.is_(None))
        .with_entities(
            func.count(GlosaRecord.id),
            func.coalesce(func.sum(GlosaRecord.valor_objetado), 0),
            func.coalesce(func.sum(case((con_escrito, 1), else_=0)), 0),
        )
        .order_by(None)
        .one()
    )

    # Las ratificadas: la entidad sostuvo la glosa y lo que sigue es la mesa
    # de conciliación (por eso no cuentan como abiertas en «Mi día»). Inicio
    # las pone en «Lo primero de hoy» (Yesid, 29-10-2026: «que tenga cosas
    # mas importantes»).
    # Los borradores del piloto automático, para aprobar (PN-80, 23-11-2026).
    n_aprobar, valor_aprobar = (
        todas.filter(_para_aprobar())
        .with_entities(
            func.count(GlosaRecord.id), func.coalesce(func.sum(GlosaRecord.valor_objetado), 0)
        )
        .order_by(None)
        .one()
    )

    ratificadas = db.query(GlosaRecord).filter(_NO_OCULTA_POR_DUPLICADA)
    ratificadas, _ = _de_quien(db, usuario, ratificadas, alcance)
    n_ratif, valor_ratif = (
        _de_las_facturas(_de_la_entidad(ratificadas, entidad), facturas)
        .filter(func.upper(GlosaRecord.estado) == "RATIFICADA")
        .with_entities(
            func.count(GlosaRecord.id), func.coalesce(func.sum(GlosaRecord.valor_objetado), 0)
        )
        .one()
    )

    barras = por_entidad(db, usuario, alcance=alcance, entidad=entidad, facturas=facturas)
    return {
        "alcance": alcance,
        "abiertas": {"glosas": n_abiertas, "valor": valor_abiertas},
        "por_vencer": {
            "glosas": n_vencer,
            "valor": valor_vencer,
            "vencidas": n_vencidas,
            "valor_vencidas": valor_vencidas,
            "umbral_dias": umbral,
        },
        "listas": {"glosas": listas[0], "valor": listas[1]},
        "no_listas": {"glosas": no_listas[0], "valor": no_listas[1]},
        "sin_calificar": {
            "glosas": int(n_sin or 0),
            "valor": float(valor_sin or 0),
            "con_escrito": int(n_sin_con_escrito or 0),
        },
        "ratificadas": {"glosas": int(n_ratif or 0), "valor": float(valor_ratif or 0)},
        "para_aprobar": {"glosas": int(n_aprobar or 0), "valor": float(valor_aprobar or 0)},
        "entidades_con_abiertas": barras["entidades_con_abiertas"],
        "por_entidad": barras["entidades"],
        "total_entidades": barras["total_entidades"],
    }


#: Cuántas se califican por vuelta: la pantalla va pidiendo de a tantas y
#: muestra el avance (un bot que tarda avisa que sigue vivo).
CALIFICAR_POR_VUELTA = 100


def calificar_sin_ia(
    db: Session,
    usuario: UsuarioRecord,
    *,
    alcance: str = "mias",
    entidad: str = "",
    despues_de: int = 0,
    tope: int = CALIFICAR_POR_VUELTA,
) -> dict:
    """Califica en lote, sin IA, las abiertas «sin calificar» que ya tienen
    escrito (30-10-2026, Yesid: «agrega una forma de calificar en lote las que
    ya tienen escrito, sin llamar a la IA»). Qué mira y qué no:
    `veredicto_guardado.calificar_sin_ia`. No cambia ningún escrito.

    Va de a `tope`, en orden de número de glosa y desde `despues_de`: la que
    no se pudo calificar (la revisión de citas no corrió) no vuelve a salir en
    la vuelta siguiente, y si algo se corta, se sigue donde quedó."""
    from app.repositories.glosa_repository import _NO_OCULTA_POR_DUPLICADA

    tope = max(1, min(int(tope or CALIFICAR_POR_VUELTA), 200))
    con_escrito = func.length(func.trim(func.coalesce(GlosaRecord.dictamen, ""))) > 0
    q = db.query(GlosaRecord).filter(_NO_OCULTA_POR_DUPLICADA)
    q, alcance = _de_quien(db, usuario, q, alcance)
    q = (
        _de_la_entidad(q, entidad)
        .filter(~_cerrada())
        .filter(GlosaRecord.veredicto_radicar.is_(None))
        .filter(con_escrito)
        .filter(GlosaRecord.id > int(despues_de or 0))
    )
    filas = q.order_by(GlosaRecord.id).limit(tope).all()
    cuenta = {veredicto_guardado.LISTO: 0, veredicto_guardado.NO_LISTO: 0, None: 0}
    for g in filas:
        cuenta[veredicto_guardado.calificar_sin_ia(g)] += 1
    db.commit()
    ultimo = filas[-1].id if filas else int(despues_de or 0)
    quedan = q.filter(GlosaRecord.id > ultimo).order_by(None).count() if filas else 0
    return {
        "revisadas": len(filas),
        "listas": cuenta[veredicto_guardado.LISTO],
        "no_listas": cuenta[veredicto_guardado.NO_LISTO],
        "sin_calificar": cuenta[None],
        "ultimo_id": ultimo,
        "quedan": quedan,
        "alcance": alcance,
    }


# «Según el folio x de la página x el servicio x fue realizado por el doctor
# x» (Yesid, 29-10-2026): un escrito que da dónde está la prueba nombra un
# folio o una página con su número.
_RE_CITA_LA_PRUEBA = re.compile(
    r"\bFOLIOS?\s*(?:N[°ºO]?\.?\s*)?\d+|\bP[ÁA]G(?:INA)?S?\.?\s*(?:N[°ºO]?\.?\s*)?\d+",
    re.I,
)


#: Lo que escribe el motor cuando deja la glosa sin escrito: el letrero de
#: «GLOSA REQUIERE SOPORTES — pendiente de análisis con IA» (la regla de alta
#: cuantía del coordinador, o faltan soportes). Son las mismas marcas con que el
#: auto-respondedor sabe que no hay respuesta (`dictamen_ya_es_respuesta`).
_MARCAS_DEL_LETRERO = ("PENDIENTE DE ANÁLISIS", "PENDIENTE DE ANALISIS", "REQUIERE SOPORTES")


def escrito_pendiente(texto: str) -> Optional[str]:
    """Si lo guardado es el letrero y no un escrito, qué decirle al gestor.

    Yesid, 03-11-2026 (HUS0000569920): la ficha decía «Este escrito no dice
    dónde está la prueba» sobre ese letrero."""
    t = (texto or "").upper()
    if not t.strip() or not any(m in t for m in _MARCAS_DEL_LETRERO):
        return None
    return (
        "Todavía no hay escrito: el motor dejó esta glosa para el gestor (por la regla "
        "del coordinador para las de alta cuantía, o porque le faltan soportes). Ábrala "
        "en Analizar para escribirlo."
    )


def la_prueba_del_escrito(texto: str, codigos: list) -> dict:
    """¿El escrito dice dónde está la prueba? Solo se mira en las glosas que
    se defienden con la historia clínica: en tarifas y cobertura no aplica
    (`catalogo_glosas.pide_la_prueba_clinica`). Es un aviso de la ficha, no un
    freno: el veredicto del escrito lo pone el motor al escribir."""
    from app.services.catalogo_glosas import pide_la_prueba_clinica

    aplica = bool(texto) and pide_la_prueba_clinica(codigos)
    return {
        "aplica": aplica,
        "cita": bool(_RE_CITA_LA_PRUEBA.search(texto or "")) if aplica else None,
    }


def parrafos_del_escrito(html: Optional[str]) -> list[str]:
    """El escrito en párrafos de texto (30-10-2026): dice si el escrito tiene
    algo que leer. La ficha lo muestra con su formato, en su marco: en
    párrafos, la tabla de arriba quedaba partida renglón por renglón (Yesid:
    «se daño el escrito vea comos sale todo feo»)."""
    t = re.sub(r"(?is)<(script|style|head|title)[^>]*>.*?</\1>", " ", html or "")
    t = re.sub(r"(?i)<br\s*/?>", "\n", t)
    t = re.sub(r"(?i)</(p|div|tr|li|h[1-6]|table|blockquote|section|ul|ol)\s*>", "\n", t)
    t = re.sub(r"(?i)</t[dh]\s*>", "  ", t)
    t = unescape(re.sub(r"<[^>]+>", " ", t))
    salida = []
    for linea in t.split("\n"):
        linea = re.sub(r"[ \t\r\f\v\xa0]+", " ", linea).strip()
        if linea:
            salida.append(linea)
    return salida[:400]


def escrito_de_la_ficha(db: Session, g: GlosaRecord) -> tuple[str, Optional[str]]:
    """El escrito que muestra la ficha de la Bandeja, y de dónde salió (None si es el
    de la propia glosa). «Analizar» lo usa al abrir la glosa: antes pintaba el letrero
    de «requiere soportes» de la glosa del libro aunque sus conceptos ya estuvieran
    contestados (Yesid, 01-12-2026, HUS0000577048: «SI YO YA LA TENGO CONTESTADA
    PORQUE CUANDO SE ABRE EN ANALIZAR SALE SIN EL CONTENIDO QUE YA TRAE DESDE
    BANDEJA DE GLOSAS»)."""
    conceptos = (
        db.query(ConceptoGlosaRecord)
        .filter(ConceptoGlosaRecord.glosa_id == g.id)
        .order_by(ConceptoGlosaRecord.id)
        .all()
    )
    return _escrito_guardado(db, g, conceptos)


def _escrito_guardado(db: Session, g: GlosaRecord, conceptos: list) -> tuple[str, Optional[str]]:
    """El escrito guardado de la glosa y de dónde salió: el de la glosa; si
    está vacío, el de sus conceptos; si tampoco, la última versión guardada
    (`dictamen_versiones`). Nada se inventa: sin ninguno, vacío."""
    from app.models.db import DictamenVersionRecord
    from app.services import respuesta_del_concepto

    # 23-11-2026 (PN-82): si sus conceptos se contestaron después que el escrito
    # propio (o no tiene escrito propio), manda lo de los conceptos: «siempre
    # dejar el concepto mas reciente».
    if conceptos and respuesta_del_concepto.manda_lo_de_los_conceptos(g, conceptos):
        partes = [
            c.dictamen_html
            for c in conceptos
            if veredicto_guardado.tiene_texto(getattr(c, "dictamen_html", None))
        ]
        return "\n".join(partes), "los conceptos de la glosa"
    if veredicto_guardado.tiene_texto(g.dictamen):
        return g.dictamen, None
    partes = [
        c.dictamen_html
        for c in conceptos
        if veredicto_guardado.tiene_texto(getattr(c, "dictamen_html", None))
    ]
    if partes:
        return "\n".join(partes), "los conceptos de la glosa"
    for v in (
        db.query(DictamenVersionRecord)
        .filter(DictamenVersionRecord.glosa_id == g.id)
        .order_by(DictamenVersionRecord.creado_en.desc(), DictamenVersionRecord.id.desc())
        .limit(20)
    ):
        if veredicto_guardado.tiene_texto(v.dictamen_html):
            cuando = v.creado_en.strftime("%d/%m/%Y") if v.creado_en else ""
            return v.dictamen_html, ("la versión guardada del " + cuando).strip()
    return "", None


#: «Marcada respondida» para «Marcar radicada» (PN-69): la glosa pasó por
#: «Marcar respondida» (RESPONDIDA, y RADICADA_EN_EPS, que solo viene después
#: en `workflow_service`) o su escrito ya se aprobó (APROBADA).
_MARCADA_RESPONDIDA = frozenset({"RESPONDIDA", "RADICADA_EN_EPS", "APROBADA"})


def _marcada_respondida(g: Any) -> bool:
    return (g.estado or "").upper() in _MARCADA_RESPONDIDA or (
        g.workflow_state or ""
    ).upper() in _MARCADA_RESPONDIDA


def _con_respuesta(g: Any, texto: str) -> bool:
    """La regla de `tiene_respuesta` con el texto del escrito ya leído (la
    ficha lo tiene a mano y no lo vuelve a buscar)."""
    return _marcada_respondida(g) or (bool(texto) and escrito_pendiente(texto) is None)


def tiene_respuesta(db: Session, g: GlosaRecord) -> bool:
    """Si la glosa tiene respuesta en el motor (PN-69, 20-11-2026): un escrito
    guardado que no sea el letrero de «pendiente», o la marca de respondida.

    Sin ninguna de las dos, «Marcar radicada» pide el motivo. Es el caso de F-10
    en la revisión del 20-11: «no haya escrito ni se haya marcado respondida».
    El botón no se esconde (PN-04): lo radicado a mano con una respuesta escrita
    por fuera del motor solo entra por ahí (P-192)."""
    if _marcada_respondida(g):
        return True
    conceptos = db.query(ConceptoGlosaRecord).filter(ConceptoGlosaRecord.glosa_id == g.id).all()
    escrito, _ = _escrito_guardado(db, g, conceptos)
    return _con_respuesta(g, _texto_plano(escrito))


def codigo_de_respuesta(g: Any, escrito: str) -> dict:
    """El código de respuesta (RE…) y de dónde salió (30-10-2026, Yesid:
    «"Código de respuesta: Sin dato": muéstralo o di dónde se escoge»). El
    guardado con la glosa; si no hay, el que dice el escrito, solo si es un
    código del manual (`catalogo_glosas.CODIGOS_RESPUESTA`)."""
    from app.services.catalogo_glosas import CODIGOS_RESPUESTA

    codigo = (getattr(g, "codigo_respuesta", None) or "").strip().upper()
    fuente = "guardado con la glosa" if codigo else None
    if not codigo:
        for m in re.finditer(r"\bRE\d{4}\b", (escrito or "").upper()):
            if m.group(0) in CODIGOS_RESPUESTA:
                codigo, fuente = m.group(0), "leído del escrito"
                break
    return {
        "codigo": codigo or None,
        "significado": CODIGOS_RESPUESTA.get(codigo) if codigo else None,
        "fuente": fuente,
    }


def codigo_de_los_conceptos(hojas: list) -> Optional[dict]:
    """El código de respuesta de una glosa del libro contestada por conceptos, como lo
    dice su PDF: el de cada hoja (`codigo_de_respuesta.para_el_portal`). None si
    ninguna hoja tiene código.

    01-12-2026 (HUS0000577180, SALUD MIA): la ficha decía «RE9901 · leído del escrito» y
    «Aceptado $ 0», y el CL0701 aceptaba $ 12.940 con RE9801. El correo y el PDF ya
    decían lo de los conceptos (`valores_del_papel`, 26-11-2026); la ficha no."""
    from app.services.catalogo_glosas import CODIGOS_RESPUESTA
    from app.services.codigo_de_respuesta import para_el_portal

    en: dict[str, list[str]] = {}
    for h in hojas:
        codigo = para_el_portal(getattr(h, "codigo_respuesta", None), getattr(h, "dictamen", None))
        if not codigo:
            continue
        glosas = en.setdefault(codigo, [])
        de_la_hoja = str(getattr(h, "codigo_glosa", "") or "").strip().upper()
        if de_la_hoja and de_la_hoja not in glosas:
            glosas.append(de_la_hoja)
    if not en:
        return None
    fuente = "de sus conceptos, como el PDF"
    if len(en) == 1:
        codigo = next(iter(en))
        return {"codigo": codigo, "significado": CODIGOS_RESPUESTA.get(codigo), "fuente": fuente}
    partes = [
        f"{codigo} en {_con_y(glosas)}" if glosas else codigo for codigo, glosas in en.items()
    ]
    return {
        "codigo": " · ".join(en),
        "significado": "Uno por concepto: " + "; ".join(partes),
        "fuente": fuente,
    }


def _con_y(cosas: list[str]) -> str:
    """«FA0101, SO5801 y CL0701»."""
    return cosas[0] if len(cosas) == 1 else ", ".join(cosas[:-1]) + " y " + cosas[-1]


def _texto_plano(html: str) -> str:
    t = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", html or "")
    t = re.sub(r"<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", unescape(t)).strip()


def reloj_de_la_factura(db: Session, glosa_id: int, hoy=None) -> dict:
    """El reloj de los cinco hitos de la factura de esta glosa (F1, PU-30).

    Con la bandera RELOJ_CINCO_HITOS apagada no se calcula nada, y se dice
    (PU-30.5). Encendida, toma todas las glosas de la factura que cuentan (sin
    las copias ocultas) y la fecha de la factura de la radicación de cuentas
    (CxC.Fecha, PU-30.1). Son dos consultas, una para las glosas y otra para la
    fecha; la cuenta la hace `motor_vencimientos.linea_de_tiempo`."""
    from app.models.db import RadicacionCuentaRecord
    from app.repositories.glosa_repository import _NO_OCULTA_POR_DUPLICADA
    from app.services import motor_vencimientos as mv

    if not mv.reloj_cinco_hitos_encendido():
        return {"encendido": False}
    g = db.query(GlosaRecord).filter(GlosaRecord.id == glosa_id).first()
    if g is None or (g.estado or "") == "DUPLICADA_OCULTA":
        raise GlosaNoEncontrada("Esa glosa no existe.")
    factura = (g.factura or "").strip()
    glosas = [g]
    fecha_factura = None
    if factura:
        glosas = (
            db.query(GlosaRecord)
            .filter(GlosaRecord.factura == g.factura, _NO_OCULTA_POR_DUPLICADA)
            .order_by(GlosaRecord.id)
            .all()
        ) or [g]
        fila = (
            db.query(RadicacionCuentaRecord.f_factura)
            .filter(RadicacionCuentaRecord.factura == factura)
            .first()
        )
        fecha_factura = fila[0] if fila else None
    linea = mv.linea_de_tiempo(glosas, factura=factura, fecha_factura=fecha_factura, hoy=hoy)
    return {"encendido": True, **linea.como_dict()}


def ficha_del_pagador(db: Session, glosa_id: int, hoy=None) -> dict:
    """Lo que exige la entidad de esta glosa (F3 del plan único): formato,
    soportes, canal, plazo y cláusula, cada renglón con el archivo de donde
    salió. La arma `perfil_pagador.ficha`, que solo lee.

    Los nombres son los de la ventana de «Marcar radicada»: el que muestra la
    ficha, el de la glosa y el del tercero, con su NIT. El contrato se busca con
    el `eps` de la glosa y en la fecha que usa el expediente: la radicación de la
    factura, si no la recepción, si no hoy. Ninguna es la del servicio (P-45), y
    la ficha lo dice."""
    from datetime import date

    from app.services import perfil_pagador

    g = db.query(GlosaRecord).filter(GlosaRecord.id == glosa_id).first()
    if g is None or (g.estado or "") == "DUPLICADA_OCULTA":
        raise GlosaNoEncontrada("Esa glosa no existe.")
    if g.fecha_radicacion_factura:
        dia, dia_es = g.fecha_radicacion_factura.date(), "radicacion"
    elif g.fecha_recepcion:
        dia, dia_es = g.fecha_recepcion.date(), "recepcion"
    else:
        dia, dia_es = hoy or date.today(), "hoy"
    return perfil_pagador.ficha(
        _entidad(g) or g.eps or "",
        g.tercero_nit or "",
        [g.eps, g.tercero_nombre],
        db=db,
        pagador_de_la_malla=g.eps or "",
        dia=dia,
        dia_es=dia_es,
    )


def ficha(db: Session, usuario: UsuarioRecord, glosa_id: int) -> dict:
    """Todo lo de una glosa para el panel de la derecha."""
    g = db.query(GlosaRecord).filter(GlosaRecord.id == glosa_id).first()
    if g is None or (g.estado or "") == "DUPLICADA_OCULTA":
        raise GlosaNoEncontrada("Esa glosa no existe.")
    nombre, completo = _paciente(usuario, g)
    nombre = ocultar_documento(nombre)
    cs = (
        db.query(ConceptoGlosaRecord)
        .filter(ConceptoGlosaRecord.glosa_id == g.id)
        .order_by(ConceptoGlosaRecord.id)
        .all()
    )
    if cs:
        from app.services.recepcion_service import observacion_propia

        conceptos = [
            {
                "codigo": c.codigo_glosa,
                "nombre": c.nombre_glosa,
                "cups": c.cups_codigo,
                "servicio": c.cups_descripcion,
                "valor_objetado": float(c.valor_objetado or 0),
                "motivo_entidad": observacion_propia(
                    c.observacion_eps, c.codigo_glosa, c.valor_objetado
                ),
                # F2 (02-12-2026, PU-32): el sello de la evidencia de su escrito.
                "sello": veredicto_guardado.leer_sello(c),
            }
            for c in cs
        ]
    else:
        from app.utils.parsers_glosa import _extraer_motivo_glosa

        motivo = (
            _extraer_motivo_glosa(g.texto_glosa_original or "") if g.texto_glosa_original else None
        )
        conceptos = [
            {
                "codigo": g.codigo_glosa,
                "nombre": g.concepto_glosa,
                "cups": g.cups_servicio,
                "servicio": g.servicio_descripcion,
                "valor_objetado": float(g.valor_objetado or 0),
                "motivo_entidad": motivo,
            }
        ]
    if g.fecha_objecion_eps:
        fecha_glosa, fuente_fecha = _iso(g.fecha_objecion_eps), "fecha de la objeción (hoja I/R)"
    elif g.fecha_recepcion:
        fecha_glosa, fuente_fecha = _iso(g.fecha_recepcion), "fecha de recepción de la glosa"
    else:
        fecha_glosa, fuente_fecha = None, None
    objetado = float(g.valor_objetado or 0)
    aceptado = float(g.valor_aceptado or 0)
    facturado = float(g.valor_factura or 0)
    escrito, fuente_escrito = _escrito_guardado(db, g, cs)
    texto = _texto_plano(escrito)
    codigo_resp = codigo_de_respuesta(g, texto)
    if cs:
        # 01-12-2026 (HUS0000577180): contestada por conceptos, la ficha dice lo mismo
        # que el PDF y el correo, lo de cada hoja (`codigo_de_los_conceptos`).
        try:
            from app.services.respuesta_del_concepto import (
                papel_de_la_glosa_del_libro,
                valores_del_papel,
            )

            papel = papel_de_la_glosa_del_libro(db, g)
            if papel is not None and papel[0]:
                v = valores_del_papel(db, g, papel=papel)
                objetado, aceptado = v.objetado, v.aceptado
                codigo_resp = codigo_de_los_conceptos(papel[0]) or codigo_resp
        except Exception as e:  # noqa: BLE001 — sin el papel, lo de la glosa del libro
            db.rollback()
            logger.warning(f"[BANDEJA] ficha {g.id}: no se pudo leer lo de sus conceptos: {e}")
    try:
        from app.services.normativa import extraer_citas

        normas = extraer_citas(texto) if texto else []
    except Exception:  # noqa: BLE001 — sin el extractor, sin etiquetas
        normas = []
    # 26-11-2026 (P-160) y 27-11-2026: el correo listo, y por dónde se contesta.
    correo = correo_de_la_glosa(g, db)
    from app.services.vencimiento_dinamico import vence_para_mostrar

    vence, vence_cartera = vence_para_mostrar(g)
    return {
        "id": g.id,
        "caso": {
            "factura": g.factura,
            "radicado": g.numero_radicado,
            "consecutivo_dgh": g.consecutivo_dgh,
            "entidad": _entidad(g),
            "entidad_corta": entidad_corta(_entidad(g)),
            "entidad_completa": g.eps,
            "nit": g.tercero_nit,
            "paciente": nombre,
            "paciente_completo": completo,
            "etapa": g.etapa,
            "estado": g.estado,
            "codigo_respuesta": codigo_resp["codigo"],
            "codigo_respuesta_significado": codigo_resp["significado"],
            "codigo_respuesta_fuente": codigo_resp["fuente"],
            "fecha_glosa": fecha_glosa,
            "fuente_fecha_glosa": fuente_fecha,
            "fecha_recepcion": _iso(g.fecha_recepcion),
            "fecha_radicacion_factura": _iso(g.fecha_radicacion_factura),
            # 02-12-2026: «vence» sale de la misma cuenta que los días (antes, el
            # VENCE del libro: «vence 30/11» junto a «2 días»). El del libro va aparte.
            "fecha_vencimiento": vence,
            "vence_cartera": vence_cartera,
            "dias": _dias(g),
            "responsable": g.gestor_nombre or g.responsable or g.auditor_email,
            # Para los botones de la ficha (los mismos de «Mis glosas»).
            "workflow_state": g.workflow_state,
            # Sin respuesta, «Marcar radicada» pide el motivo (PN-69).
            "con_respuesta": _con_respuesta(g, texto),
            "auditor_email": g.auditor_email,
            "numero_nota_credito": g.numero_nota_credito,
        },
        "valores": {
            "facturado": facturado if facturado > 0 else None,
            "fuente_facturado": "la factura completa, de la hoja I/R" if facturado > 0 else None,
            "objetado": objetado,
            "aceptado": aceptado,
            # Una glosa ya decidida (levantada, aceptada, conciliada…) no tiene
            # nada en disputa; la ratificada sí: sigue a conciliación.
            "en_disputa": 0.0
            if (g.estado or "").upper() in _YA_DECIDIDAS
            else round(max(objetado - aceptado, 0), 2),
            "recuperado": float(g.valor_recuperado or 0),
        },
        "conceptos": conceptos,
        "escrito": {
            "html": escrito,
            "texto": texto,
            "parrafos": parrafos_del_escrito(escrito),
            "fuente": fuente_escrito,
            "generado_en": _iso(g.dictamen_generado_en),
            "normas": normas[:40],
            "pendiente": escrito_pendiente(texto),
            "prueba": la_prueba_del_escrito(
                "" if escrito_pendiente(texto) else texto,
                [g.codigo_glosa] + [c["codigo"] for c in conceptos],
            ),
        },
        # PN-80: si es un borrador del piloto automático, lo que decidió.
        "piloto": lo_que_decidio_el_piloto(db, g),
        # 26-11-2026 (P-160): si la entidad se contesta por correo, el correo
        # listo para «Marcar radicada».
        "correo_de_respuesta": correo,
        # 27-11-2026: por dónde se contesta la entidad, y si el robot del portal la
        # radica desde la ventana («no solo fomag quiere que todas las entidades…»).
        "canal": canal_para_la_ventana(db, g, correo),
        "veredicto": dict(
            veredicto_guardado.leer(g),
            confianza=g.confianza_score,
            confianza_nivel=g.confianza_nivel,
        ),
    }


#: Cómo se llama, para el gestor, cada tipo del índice de soportes.
NOMBRE_DEL_TIPO = {
    "factura_electronica": "la factura electrónica",
    "xml_cufe": "el XML de la factura",
    "historia_clinica": "la historia clínica",
    "epicrisis": "la epicrisis",
    "hoja_administracion_medicamentos": "la hoja de administración de medicamentos",
    "hoja_atencion_urgencias": "la hoja de atención de urgencias",
    "comprobante_recibido_cobro": "el comprobante de recibido",
    "otros_procedimientos": "la orden o el procedimiento",
    "descripcion_quirurgica": "la descripción quirúrgica",
    "registro_anestesia": "el registro de anestesia",
    "pdx": "el resultado del examen",
    "rips": "el RIPS",
    "cuv": "el CUV",
    "furips": "el FURIPS",
    # 24-11-2026: en el panel de «Analizar» salían crudos («pde (PDE_….pdf)», «otro
    # (….zip)»). El PDE, con el nombre que lleva en el papel radicable.
    "pde": "la evidencia del envío del trámite",
    "otro": "otro documento",
}


def nombre_del_tipo(tipo: Optional[str]) -> str:
    """El nombre, para el gestor, de un tipo del índice de soportes. Nunca la clave
    cruda: un tipo que no se conoce sale como «otro documento»."""
    return NOMBRE_DEL_TIPO.get(str(tipo or "otro"), "otro documento")


def aviso_sin_servidor(estado: dict) -> Optional[str]:
    """Lo que se le dice al gestor cuando el motor no alcanza el servidor de
    soportes, o None si lo alcanza. `estado` es `SoportesIndexer.stats()`.

    18-11-2026. El PC del motor perdió la entrada a `\\\\Prime` y la ficha mostró
    el error crudo, con su código y la ruta. El índice se guarda en el motor, así
    que la lista de soportes se puede seguir mostrando: lo que no se puede es
    abrir los archivos, y eso es lo que hay que decir."""
    if estado.get("raiz_existe", True):
        return None
    motivo = str(estado.get("raiz_motivo") or "").strip()
    return (
        "El motor no alcanza el servidor de soportes en este momento."
        + (f" {motivo}" if motivo else "")
        + " La lista sale de lo que el motor ya conocía; los archivos no se pueden abrir"
        " hasta que vuelva."
    )


def soportes_de(
    factura: Optional[str],
    codigo_glosa: Optional[str] = None,
    citas: Optional[list] = None,
    otros_codigos: Optional[list] = None,
) -> dict:
    """Los PDF radicados de la factura (servidor de radicación), del índice de soportes, sin reconstruirlo
    mientras el gestor espera y sin la ruta del disco (la pantalla abre cada
    uno con /soportes-auto/archivo, que ya pone sus candados).

    Yesid, 29-10-2026, viendo la ficha: «aca me saco todos pero todos los
    soportes […] solo saca el pdf que se necesita» (PN-05). Por eso cada
    archivo dice si la glosa lo necesita:
    - `citado`: el escrito lo nombra, con la página donde está (MP-13);
    - `exigido`: es el tipo de documento que pide la causal
      (`catalogo_glosas.soportes_que_pide`, el mismo mapa con que el motor
      escoge qué leer).
    Los necesarios van primero; los demás también vienen, para no quitar
    nada, y la pantalla los muestra plegados. Un mismo archivo que el índice
    tiene dos veces (el mismo nombre en dos carpetas) sale una sola vez.
    """
    if not factura or len(factura.strip()) < 3:
        return {
            "soportes": [],
            "construyendo": False,
            "motivo": "La glosa no tiene factura.",
            "exige": [],
            "repetidos": 0,
            "sin_servidor": None,
            "estado_indice": "sin_factura",
        }
    try:
        from app.services.soportes_autodiscovery_service import get_indexer

        indexer = get_indexer()
        filas = indexer.lookup(factura, auto_rebuild=False) or []
        estado = indexer.stats()
        construyendo = bool(estado.get("construyendo"))
        sin_servidor = aviso_sin_servidor(estado)
    except Exception as exc:  # noqa: BLE001 — sin índice, se dice
        # 18-11-2026: en palabras del gestor. Antes salía el error tal cual, con
        # su código de Windows y la ruta del servidor entre comillas.
        from app.core.carpetas_del_servidor import motivo as _motivo
        from app.core.logging_utils import logger

        logger.warning(f"[BANDEJA] No se pudo consultar el índice de soportes: {exc!r}")
        return {
            "soportes": [],
            "construyendo": False,
            "motivo": "No se pudo consultar el índice de soportes. "
            + (_motivo(exc) or "El detalle quedó en el registro del motor."),
            "exige": [],
            "repetidos": 0,
            "sin_servidor": None,
            "estado_indice": "error",
        }
    from app.services.catalogo_glosas import cumple_el_pedido, soportes_que_pide

    # 03-11-2026: lo que pide cada causal de la glosa, no solo la primera (la
    # HUS0000569920 tiene CL, CO, SO y TA en 49 conceptos). Cada tipo dice qué
    # causal lo pide: la primera que lo pidió.
    causal_del_tipo: dict[str, str] = {}
    for _cod in [codigo_glosa] + list(otros_codigos or []):
        for _tipo in soportes_que_pide(_cod or "") or ():
            causal_del_tipo.setdefault(_tipo, str(_cod))
    exige = tuple(causal_del_tipo)
    paginas: dict[str, Optional[int]] = {}
    documentos: dict[str, str] = {}
    for c in citas or []:
        if isinstance(c, dict) and c.get("hallado") and c.get("archivo"):
            clave = str(c["archivo"]).strip().lower()
            paginas.setdefault(clave, c.get("pagina"))
            documentos.setdefault(clave, str(c.get("documento") or "").strip())

    vistos: set[str] = set()
    soportes = []
    for s in filas:
        nombre = s.get("nombre_archivo")
        clave = str(nombre or "").strip().lower()
        if not clave or clave in vistos:
            continue
        vistos.add(clave)
        tipo = s.get("tipo")
        citado = clave in paginas
        # 24-11-2026 (P-250): el XML de la factura cumple «la factura electrónica».
        pedido = cumple_el_pedido(tipo, exige)
        exigido = bool(pedido)
        if citado:
            por_que = "Lo cita el escrito" + (
                f" ({documentos[clave].lower()})" if documentos.get(clave) else ""
            )
        elif exigido:
            por_que = f"Es {NOMBRE_DEL_TIPO.get(tipo, tipo)}, que pide la causal {causal_del_tipo[pedido]}"
        else:
            por_que = None
        soportes.append(
            {
                "nombre": nombre,
                "tipo": tipo,
                "tipo_codigo": s.get("tipo_codigo"),
                "kb": s.get("tamano_kb"),
                "mes": s.get("mes"),
                "anio": s.get("anio"),
                "citado": citado,
                "exigido": exigido,
                "pagina": paginas.get(clave) if citado else None,
                "por_que": por_que,
            }
        )
    # Primero lo que cita el escrito, después lo que pide la causal (en el
    # orden en que lo pide), después lo demás, como venía del índice.
    orden_exige = {t: i for i, t in enumerate(exige)}
    soportes.sort(
        key=lambda x: (
            0 if x["citado"] else 1 if x["exigido"] else 2,
            orden_exige.get(x["tipo"], 99),
        )
    )
    if filas:
        motivo = None
    elif construyendo:
        motivo = "El índice de soportes se está armando: todavía no se sabe."
    elif sin_servidor:
        # «No alcanzo el servidor» no es «no hay» (como el 27-08 con el índice a
        # medio armar): solo se dice lo que el motor ya sabía.
        motivo = "En lo que el motor ya conocía no hay soportes de esta factura."
    else:
        motivo = "No hay soportes de esta factura en el servidor de radicación."
    return {
        "soportes": soportes,
        "construyendo": construyendo,
        "motivo": motivo,
        "exige": [NOMBRE_DEL_TIPO.get(t, t) for t in exige],
        "repetidos": len([f for f in filas if f.get("nombre_archivo")]) - len(soportes),
        "sin_servidor": sin_servidor,
        "estado_indice": _estado_del_indice(estado, construyendo, sin_servidor),
    }


def _estado_del_indice(estado: dict, construyendo: bool, sin_servidor: Optional[str]) -> str:
    """En qué está el índice de soportes, en una palabra, para quien tiene que decidir si
    sigue: `listo`, `construyendo`, `sin_servidor` o `sin_indice` (vacío: no se ha armado,
    o se armó sin una sola factura). Las otras dos, `sin_factura` y `error`, las pone
    `soportes_de` antes de llegar aquí.

    17-12-2026, hallazgo A3 de la auditoría del piloto del agente de bandeja: el agente
    tomaba un índice caído o sin armar por «la factura no tiene soportes» y seguía a la
    IA sin expediente. La ficha de la Bandeja no cambia: es un dato más en la respuesta."""
    if construyendo:
        return "construyendo"
    if sin_servidor:
        return "sin_servidor"
    if not estado.get("facturas_indexadas"):
        return "sin_indice"
    return "listo"


#: Lo que se espera a los dos servidores (el de facturación electrónica y el de
#: radicación) antes de decir que no respondieron. Son discos de red.
ESPERA_RIPS_S = 5.0


def periodos_de_la_glosa(g: Any) -> list[str]:
    """Los meses (AAAAMM) donde buscar la carpeta de la factura en el servidor
    de facturación electrónica, con las fechas que trae la glosa.

    La factura se expide antes de radicarse, y la glosa llega después de la
    radicación: por eso se mira sobre todo hacia atrás. Sin fechas no hay
    lista, y no se recorre el servidor entero a ciegas (`rips_localizador`)."""
    from app.services.rips_localizador import periodos_donde_buscar

    return periodos_donde_buscar(
        getattr(g, "fecha_radicacion_factura", None), getattr(g, "fecha_recepcion", None)
    )


def _del_servidor_de_facturacion(
    factura: str, periodos: list[str], patron: re.Pattern
) -> tuple[Optional[Any], str]:
    """El primer archivo que case con `patron` en la carpeta de la factura del
    servidor de facturación electrónica (\\\\172.16.32.83\\factura_electronica_net22,
    `config/facturacion_electronica_root.txt`). Va directo a la carpeta de
    cada mes, como `rips_localizador`. Devuelve (ruta, por qué no está)."""
    from app.services.fechas_declaradas_factura import _archivos_en
    from app.services.rips_localizador import carpetas_candidatas

    if not periodos:
        return None, (
            "La glosa no tiene fecha de radicación ni de recepción: no se sabe en qué mes "
            "buscar la factura en el servidor de facturación electrónica."
        )
    for periodo in periodos:
        carpetas, _, problema = carpetas_candidatas(
            factura, f"{periodo[:4]}-{periodo[4:]}-01", meses_alrededor=0
        )
        if problema:
            return None, problema
        for carpeta in carpetas:
            try:
                if not carpeta.is_dir():
                    continue
            except (
                OSError
            ):  # adorno: una carpeta que no se deja mirar se salta; se buscan las demás
                continue
            hallados = _archivos_en(carpeta, patron)
            if hallados:
                return hallados[0], ""
    return None, (
        "No está en el servidor de facturación electrónica "
        f"(se miraron los meses {', '.join(periodos)})."
    )


def _filas_del_indice(factura: str) -> list:
    """Lo que el índice del servidor de radicación tiene de la factura, sin
    reconstruirlo mientras el gestor espera."""
    from app.services.soportes_autodiscovery_service import get_indexer

    try:
        return get_indexer().lookup(factura, auto_rebuild=False) or []
    except Exception:  # noqa: BLE001
        return []


def _documentos_del_rips(datos: dict, factura: str) -> tuple[list[str], Optional[str]]:
    """Los documentos de los usuarios de un RIPS, si el RIPS es de esta factura."""
    from app.services.soportes_autodiscovery_service import normalizar_factura

    num = str(datos.get("numFactura") or "")
    if num and normalizar_factura(num) != normalizar_factura(factura):
        return [], f"El RIPS que hay es de la factura {num}, no de esta."
    usuarios = datos.get("usuarios") or []
    documentos = []
    for u in usuarios if isinstance(usuarios, list) else []:
        if not isinstance(u, dict):
            continue
        numero = str(u.get("numDocumentoIdentificacion") or "").strip()
        if numero:
            documentos.append(
                f"{str(u.get('tipoDocumentoIdentificacion') or '').strip()} {numero}".strip()
            )
    if not documentos:
        return [], "El RIPS no trae el documento del usuario."
    return documentos, None


def documento_del_paciente(factura: Optional[str], periodos: Optional[list[str]] = None) -> dict:
    """El documento del paciente, leído del RIPS de la factura (no se guarda).

    Yesid, 03-11-2026: el RIPS se lee del servidor de facturación electrónica
    («\\\\172.16.32.83\\factura_electronica_net22 - serian que escaneara los
    rips de esta ruta»). Si ahí no está, del servidor de radicación. Si el RIPS
    es de otra factura, o no está, o no responde, lo dice."""
    from app.services.rips_fechas_atencion import cargar_json
    from app.services.rips_localizador import _RE_RIPS

    if not factura:
        return {"documento": None, "problema": "La glosa no tiene factura."}
    del_indice = [s["ruta"] for s in _filas_del_indice(factura) if s.get("tipo") == "rips"]
    del_indice = [r for r in del_indice if r][:1]
    resultado: list = []

    def _leer() -> None:
        from pathlib import Path

        ruta, motivo = _del_servidor_de_facturacion(factura, list(periodos or []), _RE_RIPS)
        problema = None
        for r in ([str(ruta)] if ruta else []) + del_indice:
            datos, problema_json = cargar_json(r)
            if datos is None:
                problema = problema or problema_json
                continue
            documentos, problema_rips = _documentos_del_rips(datos, factura)
            if documentos:
                resultado.append(
                    {
                        # Solo los últimos 4 dígitos (30-10-2026, ver `ocultar_documento`).
                        "documento": ocultar_documento(", ".join(dict.fromkeys(documentos))),
                        "problema": None,
                        "fuente": Path(r).name,
                    }
                )
                return
            problema = problema or problema_rips
        resultado.append(
            {
                "documento": None,
                "problema": problema
                or (
                    "No hay RIPS de esta factura en el servidor de radicación, ni en el de "
                    f"facturación electrónica: {motivo}"
                ),
            }
        )

    hilo = threading.Thread(target=_leer, name="rips-documento", daemon=True)
    hilo.start()
    hilo.join(ESPERA_RIPS_S)
    if not resultado:
        return {
            "documento": None,
            "problema": "Los servidores de la factura no respondieron a tiempo.",
        }
    return resultado[0]


#: Lo que dice una glosa que no trae el nombre del paciente (la hoja de
#: recepción del Dispensario no lo trae: `recepcion_service` pone «N/A»).
_SIN_NOMBRE = re.compile(r"^\s*(?:N\s*/?\s*A|NULL|NONE|-*|SIN DATO)?\s*$", re.I)


def le_falta_el_paciente(glosa: Any) -> bool:
    return bool(_SIN_NOMBRE.match(str(getattr(glosa, "paciente", "") or "")))


def paciente_de_la_factura(factura: Optional[str], periodos: Optional[list[str]] = None) -> dict:
    """El nombre y el documento del paciente, leídos de la factura (FEV).

    Yesid, 29-10-2026, al ver la bandeja: «el nombre del paciente y el
    servicio sigue sin traerlos». La lectura es la del bot de devoluciones
    (`tools/auditar_devoluciones_eps.py`, `datos_fev`), probada con las 1.569
    facturas de la corrida real del 06-10-2026: el bloque «Paciente <número>»
    de la factura del DGH, sin confundirlo con la EPS ni con el hospital.

    Yesid, 03-11-2026, con casi todas en «la factura está escaneada»: primero
    la factura que expidió el hospital, en su carpeta del servidor de
    facturación electrónica, que trae el texto; si no está, la del paquete
    del servidor de radicación (\\\\Prime\\radicacion_2026), que muchas veces
    es escaneada. Solo se lee la capa de texto (sin OCR: tarda) y con un tope
    de espera, porque los dos son discos de red."""
    from pathlib import Path

    from app.services.fechas_declaradas_factura import _RE_PDF_FACTURA

    vacio = {"nombre": None, "documentos": [], "fuente": None}
    if not factura:
        return vacio | {"problema": "La glosa no tiene factura."}
    fevs = [
        s
        for s in _filas_del_indice(factura)
        if s.get("ruta")
        and (s.get("tipo") == "factura_electronica" or s.get("tipo_codigo") == "FEV")
        and str(s.get("nombre_archivo") or s.get("ruta")).lower().endswith(".pdf")
    ][:1]
    resultado: list = []

    def _leer() -> None:
        from tools import auditar_devoluciones_eps as lector

        ruta, motivo = _del_servidor_de_facturacion(factura, list(periodos or []), _RE_PDF_FACTURA)
        candidatas = ([(Path(ruta), Path(ruta).name)] if ruta else []) + [
            (Path(f["ruta"]), f.get("nombre_archivo")) for f in fevs
        ]
        if not candidatas:
            resultado.append(
                vacio
                | {
                    "problema": "No hay factura (FEV) en PDF en el servidor de radicación, ni "
                    f"en el de facturación electrónica: {motivo}"
                }
            )
            return
        problema = None
        for pdf, nombre_archivo in candidatas:
            datos = lector.datos_fev(lector._texto_pdf(pdf, ocr=False), [pdf])
            if datos.get("sin_texto"):
                problema = problema or (
                    "La factura está escaneada (sin texto): el nombre no se puede leer sin OCR."
                    + (f" La del servidor de facturación electrónica: {motivo}" if motivo else "")
                )
                continue
            nombre = (datos.get("nombre") or "").strip() or None
            if not nombre:
                problema = problema or "La factura no trae el nombre del paciente donde se busca."
                continue
            resultado.append(
                {
                    "nombre": nombre,
                    "documentos": [
                        ocultar_documento(f"{t} {n}".strip()) for t, n in datos.get("docs") or []
                    ],
                    "fuente": nombre_archivo,
                    "problema": None,
                }
            )
            return
        resultado.append(vacio | {"problema": problema})

    hilo = threading.Thread(target=_leer, name="fev-paciente", daemon=True)
    hilo.start()
    hilo.join(ESPERA_RIPS_S)
    if not resultado:
        return vacio | {"problema": "Los servidores de la factura no respondieron a tiempo."}
    return resultado[0]


def completar_el_paciente(db: Session, g: GlosaRecord) -> dict:
    """Si la glosa no trae el nombre, lo lee de la factura y lo guarda en el
    campo de siempre (`paciente`), para que la lista y la búsqueda lo tengan.
    Nunca escribe encima de un nombre que ya está."""
    if not le_falta_el_paciente(g):
        return {"nombre": g.paciente, "documentos": [], "fuente": "la glosa", "problema": None}
    salida = paciente_de_la_factura(g.factura, periodos_de_la_glosa(g))
    salida["guardado"] = False
    if salida.get("nombre"):
        g.paciente = salida["nombre"]
        db.commit()
        salida["guardado"] = True
    return salida


def puede_ver_paciente(usuario: UsuarioRecord, glosa: Any) -> bool:
    from app.api.routers.glosas import _puede_ver_paciente

    return bool(_puede_ver_paciente(usuario, glosa))


def soportes_de_la_glosa(db: Session, g: GlosaRecord) -> dict:
    """`soportes_de` con lo de esta glosa: su código (o el del primer
    concepto), las causales de los demás conceptos y lo que cita su escrito, si el escrito no cambió desde que se
    calificó (`veredicto_guardado.leer`)."""
    # Las causales de todos sus conceptos, en orden y sin repetir (03-11-2026).
    filas = (
        db.query(
            ConceptoGlosaRecord.codigo_glosa,
            ConceptoGlosaRecord.cups_codigo,
            ConceptoGlosaRecord.observacion_eps,
        )
        .filter(ConceptoGlosaRecord.glosa_id == g.id)
        .order_by(ConceptoGlosaRecord.id)
        .all()
    )
    del_concepto = [c for c, _, _ in filas if c]
    codigo = g.codigo_glosa or (del_concepto[0] if del_concepto else None)
    otros = [c for c in dict.fromkeys(del_concepto) if c != codigo]
    citados = veredicto_guardado.leer(g).get("soportes_citados") or {}
    salida = soportes_de(
        g.factura,
        codigo,
        citados.get("citas") if isinstance(citados, dict) else None,
        otros_codigos=otros,
    )
    # Fase 4 (03-11-2026): las resoluciones del hospital que van con la respuesta.
    salida["normas_del_hospital"] = normas_del_hospital(g, filas)
    return salida


def normas_del_hospital(g: GlosaRecord, filas: Optional[list] = None) -> list[dict]:
    """Las resoluciones del hospital de esta glosa (`resoluciones_hus`), con
    la radicación como tope de la fecha del servicio."""
    from app.services import resoluciones_hus

    servicios = [c for _, c, _ in filas or [] if c]
    observaciones = [o for _, _, o in filas or [] if o]
    rad = g.fecha_radicacion_factura
    try:
        return resoluciones_hus.para_la_ficha(servicios, observaciones, rad.date() if rad else None)
    except Exception:  # noqa: BLE001 — sin la carpeta, la ficha sigue
        return []


def glosa_o_error(db: Session, glosa_id: int) -> GlosaRecord:
    g = db.query(GlosaRecord).filter(GlosaRecord.id == glosa_id).first()
    if g is None or (g.estado or "") == "DUPLICADA_OCULTA":
        raise GlosaNoEncontrada("Esa glosa no existe.")
    return g


# ── Los oyentes que borran la caché del resumen (T4.3) ──────────────────────
def _toca_glosas(estado) -> bool:
    mapeo = getattr(estado, "bind_mapper", None)
    return mapeo is not None and mapeo.class_ is GlosaRecord


def _anotar_cambio_de_glosas(session, flush_context) -> None:
    if any(isinstance(o, GlosaRecord) for o in (*session.new, *session.dirty, *session.deleted)):
        session.info["bandeja_cambio_glosas"] = True


def _anotar_cambio_en_lote(orm_execute_state) -> None:
    if (
        orm_execute_state.is_insert or orm_execute_state.is_update or orm_execute_state.is_delete
    ) and _toca_glosas(orm_execute_state):
        orm_execute_state.session.info["bandeja_cambio_glosas"] = True


def _olvidar_si_cambiaron(session) -> None:
    if session.info.pop("bandeja_cambio_glosas", False):
        olvidar_resumen()


def _descartar_al_deshacer(session, *args) -> None:
    session.info.pop("bandeja_cambio_glosas", None)


def _poner_oyentes() -> None:
    from sqlalchemy import event

    if event.contains(Session, "after_commit", _olvidar_si_cambiaron):
        return
    event.listen(Session, "after_flush", _anotar_cambio_de_glosas)
    event.listen(Session, "do_orm_execute", _anotar_cambio_en_lote)
    event.listen(Session, "after_commit", _olvidar_si_cambiaron)
    event.listen(Session, "after_rollback", _descartar_al_deshacer)


_poner_oyentes()
