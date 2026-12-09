from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.repositories.glosa_repository import GlosaRepository
from app.services.alerta_service import AlertaService
from app.api.deps import (
    get_auditor_o_superior,
    get_coordinador_o_admin,
    get_usuario_actual,
)
from app.models.db import ROL_COORDINADOR, ROL_SUPER_ADMIN, UsuarioRecord
from app.services.vencimiento_dinamico import dias_para_mostrar

router = APIRouter(prefix="/alertas", tags=["alertas"])


@router.get("/proximas")
def obtener_alertas_proximas(
    dias: int = Query(5, ge=1, le=30, description="Días de anticipación"),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """
    Obtiene lista de glosas próximas a vencer.

    Requiere autenticación JWT.
    """
    repo = GlosaRepository(db)
    alertas = repo.alertas_proximas(dias_limite=dias)

    return {
        "total": len(alertas),
        "dias_umbral": dias,
        "alertas": [
            {
                "id": a.id,
                "eps": a.eps,
                "paciente": a.paciente,
                "codigo_glosa": a.codigo_glosa,
                "valor_objetado": a.valor_objetado,
                # 03-12-2026: los días de hoy, los mismos con que se escogió la glosa.
                "dias_restantes": dias_para_mostrar(a),
                "estado": a.estado,
                "workflow_state": a.workflow_state,
                "creado_en": a.creado_en.isoformat() if a.creado_en else None,
            }
            for a in alertas
        ],
    }


@router.post("/enviar")
def enviar_alertas_email(
    dias: int = Query(5, ge=1, le=30, description="Días de anticipación"),
    forzar: bool = Query(False, description="Enviar aunque no haya nuevas alertas"),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    """
    Envía alerta por correo electrónico con las glosas próximas a vencer.

    Requiere autenticación JWT.
    Configurar SMTP_USER, SMTP_PASSWORD y ALERTAS_EMAIL en variables de entorno.
    """
    servicio = AlertaService()
    exito, mensaje = servicio.verificar_y_enviar_alertas(
        db=db,
        dias_limite=dias,
        forzar=forzar,
    )

    return {
        "success": exito,
        "message": mensaje,
        "configuracion": {
            "smtp_configurado": bool(__import__("os").getenv("SMTP_USER")),
            "destinatarios_configurados": bool(__import__("os").getenv("ALERTAS_EMAIL")),
        },
    }


@router.get("/config")
def obtener_config_alertas(
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """
    Retorna la configuración actual de alertas.

    Requiere autenticación JWT.
    """
    import os

    return {
        "smtp": {
            "host": os.getenv("SMTP_HOST", "smtp.gmail.com"),
            "puerto": os.getenv("SMTP_PORT", "587"),
            "usuario_configurado": bool(os.getenv("SMTP_USER")),
            "desde": os.getenv("SMTP_FROM", "noreply@hus.gov.co"),
        },
        "destinatarios": os.getenv("ALERTAS_EMAIL", "").split(",")
        if os.getenv("ALERTAS_EMAIL")
        else [],
        "umbral_default": 5,
    }


# ─── Motor de Vencimientos ───────────────────────────────────────────────
# El semáforo tenía estado NEGRO para lo vencido y no disparaba nada: tres
# facturas de junio por $20.054.751 se descubrieron 45 días tarde. Estos dos
# endpoints exponen la capacidad del núcleo (`motor_vencimientos`), que
# clasifica por urgencia y resuelve a quién le toca cada glosa.


@router.get("/vencimientos")
def tablero_vencimientos(
    incluir_cerradas: bool = Query(False, description="Incluir glosas ya resueltas"),
    solo_cifras: bool = Query(False, description="Sin la lista de glosas: solo las cuentas"),
    alcance: str = Query(
        "todas",
        description="«mias» o «todas», como en la Bandeja: el gestor ve siempre las suyas",
    ),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_auditor_o_superior),
):
    """Fotografía del riesgo por vencimiento: cuántas, de qué urgencia y cuánta plata.

    Funciona SIEMPRE, esté o no configurado el correo: es preferible que el
    área vea el listado en pantalla a que nadie se entere.

    Acceso: AUDITOR o superior. El VIEWER queda fuera porque el tablero
    concentra el mapa completo de plata en riesgo del hospital.

    `solo_cifras` (11-11-2026) es para la tarjeta «Glosas contra el reloj» del
    Tablero: pinta cuatro números y bajaba la lista completa (1,4 megas con
    7.910 glosas). Con él no viaja la lista, y de cada glosa solo se lee lo que
    hace falta para clasificarla.

    `alcance` (P-182, Yesid el 09-12-2026, G-73: «Las mías / Todas», como en la
    Bandeja): la misma regla de la Bandeja (`bandeja_glosas._de_quien`). El gestor ve
    lo suyo y lo de su equipo; coordinación escoge, y por defecto ve todo el hospital.
    """
    import os

    from app.models.db import GlosaRecord
    from app.services.motor_vencimientos import Destinatarios, Umbrales, evaluar

    from app.repositories.glosa_repository import _NO_OCULTA_POR_DUPLICADA
    from app.services.bandeja_glosas import _de_quien, en_juego, es_coordinacion
    from app.services.vencimiento_dinamico import DIAS_HABILES_PARA_CONTESTAR

    # 30-10-2026, una sola regla con la bandeja y el Inicio (Yesid: «deben
    # salir de una sola regla»). Antes se leían todas las glosas con el plazo
    # guardado: entraban las duplicadas ocultas y quedaban por fuera las que
    # tienen fecha de recepción pero no el plazo guardado. Ahora: sin las
    # duplicadas ocultas, y solo las que siguen en juego (`evaluar` las
    # filtra igual; aquí se piden menos a la base).
    q = db.query(GlosaRecord).filter(_NO_OCULTA_POR_DUPLICADA)
    if not incluir_cerradas:
        q = q.filter(en_juego())
    q, alcance = _de_quien(db, current_user, q, "todas" if alcance == "todas" else "mias")
    if solo_cifras:
        from sqlalchemy.orm import load_only

        q = q.options(
            load_only(
                GlosaRecord.id,
                GlosaRecord.estado,
                GlosaRecord.workflow_state,
                GlosaRecord.fecha_recepcion,
                GlosaRecord.fecha_radicacion_factura,
                GlosaRecord.dias_restantes,
                GlosaRecord.valor_objetado,
                GlosaRecord.auditor_email,
            )
        )
    resumen = evaluar(q.all())

    umbrales = Umbrales.desde_entorno()
    destinatarios = Destinatarios.desde_entorno()
    smtp_ok = bool((os.getenv("SMTP_USER") or "").strip() and (os.getenv("SMTP_PASSWORD") or ""))
    return {
        **resumen.como_dict(con_glosas=not solo_cifras),
        "umbrales": {
            "preventivo": umbrales.preventivo,
            "alta": umbrales.alta,
            "critica": umbrales.critica,
        },
        # De cuántos días hábiles es el plazo con que se calcula «Vence» (PN-24).
        "plazo_dias_habiles": DIAS_HABILES_PARA_CONTESTAR,
        "avisos_configurados": destinatarios.hay_alguno,
        "escalamiento_configurado": destinatarios.hay_escalamiento,
        # La interfaz avisa cuando el correo no está listo, en vez de dejar al
        # área creyendo que los avisos salen.
        "smtp_configurado": smtp_ok,
        "puede_notificar": current_user.rol in (ROL_SUPER_ADMIN, ROL_COORDINADOR),
        # De quién son las que se cuentan, y si puede escoger (P-182).
        "alcance": alcance,
        "puede_ver_todas": es_coordinacion(current_user),
    }


@router.post("/vencimientos/notificar")
def notificar_vencimientos(
    simular: bool = Query(True, description="Solo mostrar a quién se avisaría, sin enviar"),
    db: Session = Depends(get_db),
    current_user: UsuarioRecord = Depends(get_coordinador_o_admin),
):
    """Avisa a cada responsable de lo suyo: un correo por persona, no por glosa.

    Por defecto SIMULA (`simular=true`): devuelve a quién le llegaría qué, sin
    enviar nada. Es la forma segura de estrenar la configuración.

    Acceso: COORDINADOR o superior. Disparar correos a dirección financiera y
    auditoría interna es un acto de coordinación, no de gestión diaria.
    """
    from app.models.db import GlosaRecord
    from app.services.motor_vencimientos import (
        Destinatarios,
        agrupar_por_destinatario,
        evaluar,
    )

    destinatarios = Destinatarios.desde_entorno()
    if not destinatarios.hay_alguno:
        return {
            "enviados": 0,
            "simulado": simular,
            "detalle": (
                "No hay destinatarios configurados. Definí VENCIMIENTOS_CORREO_ALTA, "
                "_CRITICA y _VENCIDA (o dejá VENCIMIENTOS_CORREO_GESTOR=1) antes de "
                "activar los avisos."
            ),
            "bandejas": {},
        }

    from app.repositories.glosa_repository import _NO_OCULTA_POR_DUPLICADA
    from app.services.bandeja_glosas import en_juego

    # Las mismas glosas del tablero (30-10-2026, una sola regla).
    resumen = evaluar(
        db.query(GlosaRecord).filter(_NO_OCULTA_POR_DUPLICADA).filter(en_juego()).all()
    )
    bandejas = agrupar_por_destinatario(resumen, destinatarios)

    plan = {
        correo: {
            "total": len(items),
            "por_urgencia": {
                n: len([i for i in items if i.urgencia.value == n])
                for n in ("VENCIDA", "CRITICA", "ALTA", "PREVENTIVO")
            },
        }
        for correo, items in bandejas.items()
    }

    if simular:
        return {"enviados": 0, "simulado": True, "bandejas": plan}

    servicio = AlertaService()
    enviados, fallidos = 0, []
    for correo, items in bandejas.items():
        try:
            ok, msg = servicio.email_service.enviar_alerta_glosas(
                [i.glosa for i in items],
                dias_limite=max((i.dias_restantes or 0) for i in items),
                destinatarios=[correo],
            )
            if ok:
                enviados += 1
            else:
                fallidos.append({"correo": correo, "error": msg})
        except Exception as e:  # el fallo de un correo no puede tumbar el resto
            fallidos.append({"correo": correo, "error": str(e)[:200]})

    return {"enviados": enviados, "simulado": False, "fallidos": fallidos, "bandejas": plan}
