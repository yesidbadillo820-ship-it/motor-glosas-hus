"""Las rutas que monta el motor, en el orden de siempre.

Salió de `app/main.py` el 28-11-2026 (F1), tal cual: cada router se importa y se monta
en el mismo orden y en el mismo momento del arranque (cuando `app/main.py` llama a
`incluir_rutas`, justo después de montar /static/).
"""

from fastapi import FastAPI


def incluir_rutas(app: FastAPI) -> None:
    """Monta todas las rutas del motor sobre `app`."""
    from app.api.routers.auth_router import router as auth_router
    from app.api.routers.glosas import router as glosas_router
    from app.api.routers.glosas_adres import router as glosas_adres_router
    from app.api.routers.automatizaciones import router as automatizaciones_router
    from app.api.routers.herramientas_pdf import router as herramientas_pdf_router
    from app.api.routers.objeciones_dgh import router as objeciones_dgh_router
    from app.api.routers.inteligencia import router as inteligencia_router
    from app.api.routers.bots import router as bots_router
    from app.api.routers.gobierno_ia import router as gobierno_ia_router
    from app.api.routers.malla import router as malla_router
    from app.api.routers.maos import router as maos_router
    from app.api.routers.contratos import router as contratos_router
    from app.api.routers.analytics import router as analytics_router
    from app.api.routers.plantillas import router as plantillas_router
    from app.api.routers.workflow import router as workflow_router
    from app.api.routers.alertas import router as alertas_router
    from app.api.routers.usuarios import router as usuarios_router
    from app.api.routers.conciliacion import router as conciliacion_router
    from app.api.routers.por_detras import router as por_detras_router
    from app.api.routers.audit import router as audit_router

    from app.api.routers.salud_total import router as salud_total_router
    from app.api.routers.tarifas_contratadas import router as tarifas_contratadas_router
    from app.api.routers.tarifa_liquidador import router as tarifa_liquidador_router
    from app.api.routers.credenciales import router as credenciales_router
    from app.api.routers.admin import router as admin_router
    from app.api.routers.plantillas_gold import router as plantillas_gold_router
    from app.api.routers.comentarios import router as comentarios_router
    from app.api.routers.informes import router as informes_router
    from app.api.routers.mi_desempeno import router as mi_desempeno_router
    from app.api.routers.mi_dia import router as mi_dia_router
    from app.api.routers.agenda_conciliaciones import router as agenda_conciliaciones_router
    from app.api.routers.bandeja_glosas import router as bandeja_glosas_router
    from app.api.routers.vida import router as vida_router
    from app.api.routers.busqueda_semantica import router as busqueda_semantica_router
    from app.api.routers.dos_fa import router as dos_fa_router
    from app.api.routers.asistente_predictivo import router as asistente_predictivo_router
    from app.api.routers.quality_gate_stats import router as quality_gate_stats_router
    from app.api.routers.versiones import router as versiones_router
    from app.api.routers.papelera import router as papelera_router
    from app.api.routers.export_erp import router as export_erp_router
    from app.api.routers.exportar import router as exportar_router
    from app.api.routers.asignacion import router as asignacion_router
    from app.api.routers.bandeja import router as bandeja_router
    from app.api.routers.adjuntos import router as adjuntos_router
    from app.api.routers.consulta_normativa import router as consulta_normativa_router
    from app.api.routers.validador import router as validador_router
    from app.api.routers.herramientas_avanzadas import router as herramientas_router
    from app.api.routers.chat_glosa import router as chat_glosa_router
    from app.api.routers.dashboard_ejecutivo import router as dashboard_ejecutivo_router
    from app.api.routers.auditoria_forense import router as auditoria_forense_router
    from app.api.routers.anomalias import router as anomalias_router
    from app.api.routers.sistema import router as sistema_router

    from app.api.routers.autopilot import router as autopilot_router
    from app.api.routers.radicacion import router as radicacion_router
    from app.api.routers.informe_radicacion_y import router as informe_radicacion_y_router
    from app.api.routers.inicio_del_mes import router as inicio_del_mes_router
    from app.api.routers.radicar_facturas import router as radicar_facturas_router
    from app.api.routers.pre_auditoria import router as pre_auditoria_router
    from app.api.routers.auditor_forense import router as auditor_forense_router
    from app.api.routers.push import router as push_router

    # control_center: stub removido — prefijo /_removed/ (mayo 2026)
    from app.api.routers.notificaciones import router as notificaciones_router
    from app.api.routers.eventos_live import router as eventos_live_router

    from app.api.routers.preset_filtros import router as preset_filtros_router
    from app.api.routers.notas_privadas import router as notas_privadas_router
    from app.api.routers.rutas_factura import router as rutas_factura_router
    from app.api.routers.snippets import router as snippets_router

    from app.api.routers.chat_history import router as chat_history_router
    from app.api.routers.dictamen_pdf import router as dictamen_pdf_router

    from app.api.routers.comentarios_thread import router as comentarios_thread_router

    # webhooks: stub removido — prefijo /_removed/ (mayo 2026)
    from app.api.routers.ia_status import router as ia_status_router

    app.include_router(auth_router)
    app.include_router(asistente_predictivo_router)  # Ola 4: inteligencia ambiental
    app.include_router(quality_gate_stats_router)  # Ola 1: estado del Quality Gate
    app.include_router(glosas_router)
    app.include_router(glosas_adres_router)  # Paquetes de glosas del ADRES
    app.include_router(automatizaciones_router)
    app.include_router(herramientas_pdf_router)  # 07-10-2026: lo de iLovePDF, en el motor
    app.include_router(objeciones_dgh_router)
    app.include_router(inteligencia_router)
    app.include_router(bots_router)
    app.include_router(gobierno_ia_router)
    app.include_router(malla_router)
    app.include_router(maos_router)
    app.include_router(contratos_router)
    app.include_router(analytics_router)
    app.include_router(plantillas_router)
    app.include_router(workflow_router)
    app.include_router(alertas_router)
    app.include_router(usuarios_router)
    app.include_router(conciliacion_router)
    app.include_router(por_detras_router)  # 23-10-2026: el trabajo pesado, por detrás
    app.include_router(audit_router)
    app.include_router(salud_total_router)
    app.include_router(tarifas_contratadas_router)
    app.include_router(tarifa_liquidador_router)
    app.include_router(credenciales_router)  # Vault cifrado de credenciales EPS
    app.include_router(admin_router)
    app.include_router(plantillas_gold_router)
    app.include_router(comentarios_router)
    app.include_router(informes_router)
    app.include_router(mi_desempeno_router)
    app.include_router(mi_dia_router)
    app.include_router(
        agenda_conciliaciones_router
    )  # Calendario de conciliaciones (/v2, 29-10-2026)
    app.include_router(bandeja_glosas_router)  # Bandeja con la ficha y el PDF (/v2, 29-10-2026)
    app.include_router(vida_router)  # Capa de Vida (ronda 32): saludo + celebraciones
    app.include_router(busqueda_semantica_router)
    app.include_router(dos_fa_router)
    app.include_router(versiones_router)
    app.include_router(papelera_router)
    app.include_router(export_erp_router)
    app.include_router(exportar_router)  # Formato DGH (reconectado en ronda 29)
    app.include_router(asignacion_router)
    app.include_router(bandeja_router)
    app.include_router(adjuntos_router)
    app.include_router(consulta_normativa_router)
    app.include_router(validador_router)
    app.include_router(herramientas_router)
    app.include_router(chat_glosa_router)
    app.include_router(dashboard_ejecutivo_router)
    app.include_router(auditoria_forense_router)
    app.include_router(anomalias_router)
    app.include_router(sistema_router)
    app.include_router(autopilot_router)
    app.include_router(radicacion_router)
    app.include_router(informe_radicacion_y_router)  # 08-10-2026: lo radicado en Y:
    app.include_router(inicio_del_mes_router)  # 10-11-2026: el embudo del dinero en Inicio
    app.include_router(radicar_facturas_router)  # 04-11-2026: Radicar facturas, RF-10
    app.include_router(pre_auditoria_router)
    # control_center_router: stub removido
    app.include_router(notificaciones_router)
    app.include_router(eventos_live_router)
    app.include_router(preset_filtros_router)
    app.include_router(notas_privadas_router)
    app.include_router(rutas_factura_router)
    app.include_router(snippets_router)
    app.include_router(chat_history_router)
    app.include_router(dictamen_pdf_router)
    app.include_router(comentarios_thread_router)
    # webhooks_router: stub removido
    app.include_router(ia_status_router)
    # 07-12-2026 (Fase 3.2 de la auditoría): el buzón de la CSP en modo «solo avisar».
    from app.api.routers.csp_reportes import router as csp_reportes_router

    app.include_router(csp_reportes_router)
    from app.api.routers.cups import router as cups_router

    app.include_router(cups_router)
    from app.api.routers.pwa import router as pwa_router

    app.include_router(pwa_router)
    from app.api.routers.pdf import router as pdf_router

    app.include_router(pdf_router)
    from app.api.routers.health import router as health_router

    app.include_router(health_router)
    from app.api.routers.analizar import router as analizar_router

    app.include_router(analizar_router)
    # P-80 (MP-09, 19-10-2026): preguntarle a los PDF desde la caja de «Analizar glosa».
    from app.api.routers.consulta_soportes import router as consulta_soportes_router

    app.include_router(consulta_soportes_router)
    from app.api.routers.firma import router as firma_router

    app.include_router(firma_router)
    from app.api.routers.sugerencias import router as sugerencias_router

    app.include_router(sugerencias_router)
    # 06-11-2026: la entrada única (subir el libro de Cartera) y el buzón como
    # centro de control. Pantalla: static/v2/v2-entrada.js.
    from app.api.routers.entrada_unica import router as entrada_unica_router
    from app.api.routers.buzon import router as buzon_router

    app.include_router(entrada_unica_router)
    app.include_router(buzon_router)
    from app.api.routers.tareas_diarias import router as tareas_diarias_router

    app.include_router(tareas_diarias_router)

    from app.api.routers.preauditoria import router as preauditoria_router

    app.include_router(preauditoria_router)
    # auditor_preview: stub removido — POST /glosas/preview-auditoria está en glosas.py
    from app.api.routers.soportes import router as soportes_auto_router

    # 13-08-2026: el validador ADRES y el buscador de autorizaciones dejan de
    # ser programas aparte y entran al portal, con la sesión y los roles del
    # hospital. Por ahí suben soportes con historia clínica: auditor o superior.
    from app.api.routers.validador_adres import router as validador_adres_router

    # 11-11-2026: la pestaña «RIPS» de Validadores tiene su propia ruta. Revisa
    # la estructura, lo que no puede ser y la cuenta, y lo que no es un RIPS lo
    # dice en claro (app/services/validador_rips.py).
    from app.api.routers.validador_rips import router as validador_rips_router

    app.include_router(soportes_auto_router)
    app.include_router(validador_adres_router)
    app.include_router(validador_rips_router)

    from app.api.routers.diagnostico import router as diagnostico_router
    from app.api.routers.diagnostico_calidad import router as diagnostico_calidad_router
    from app.api.routers.uso_pantallas import router as uso_pantallas_router

    app.include_router(diagnostico_router)
    app.include_router(diagnostico_calidad_router)
    # 09-11-2026 (PN-26): qué pantalla abre cada rol, guardado (Diagnóstico lo muestra).
    app.include_router(uso_pantallas_router)
    # OJO: auditor_forense (analiza soportes) y auditoria_forense (busca por IP)
    # son DOS cosas distintas. La limpieza de mayo los confundió y dejó la
    # pantalla del Auditor Forense llamando a una ruta que no existía.
    app.include_router(auditor_forense_router)
    app.include_router(push_router)
    from app.api.routers.asistente_maestro import router as asistente_maestro_router

    app.include_router(asistente_maestro_router)

    # Lotes de portal (Fase 1 app unificada): subida del Excel consolidado
    # + cola del agente local que corre los bots en el PC del hospital.
    from app.api.routers.lotes import router as lotes_router, agente_router as agente_lotes_router
    from app.api.routers.agente_bandeja import router as agente_bandeja_router
    from app.api.routers.agente_bandeja import router_glosas as agente_glosas_router
    from app.api.routers.agente_trabajos import router as agente_trabajos_router
    from app.api.routers.agente_lotes_por_entidad import router as agente_por_entidad_router

    app.include_router(lotes_router)
    app.include_router(agente_bandeja_router)
    # 18-12-2026, Fase 7 del agente: POST /agente/glosas/{id}/analizar (el nombre del prompt).
    app.include_router(agente_glosas_router)
    # 17-12-2026, Fase 1 del agente de IA: ver un trabajo, sus pasos y su evidencia.
    app.include_router(agente_trabajos_router)
    # 18-12-2026, Fase 6 del agente (G-81): responder una entidad completa.
    app.include_router(agente_por_entidad_router)
    app.include_router(agente_lotes_router)
