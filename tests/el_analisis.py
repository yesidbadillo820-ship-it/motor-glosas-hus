"""El código del análisis de una glosa, leído como si `analizar` siguiera siendo una sola función.

Fase 2 de la auditoría del motor (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, del 08 al
10-12-2026). Las reglas de `GlosaService.analizar` se mudaron tal cual a una función por
etapa. Las pruebas que leen ese código, para saber si una red se llama, si algo ya no está o
si una cosa va antes que otra, lo leen aquí: cada etapa aparece puesta en el sitio donde se
la llama, y una etapa que vive dentro de otra, igual.

Leer solo `analizar` no sirve. Una prueba de «esto ya no está» pasaría sola en cuanto el
código se mudara a una etapa, sin haber mirado nada. Se vio el 10-12-2026, al preparar la
etapa 14: con `analizar` ya partida, esas pruebas seguían en verde sin revisar nada.

Cuando se muda una etapa nueva, su función se agrega a `ETAPAS_DE_ANALIZAR` en el mismo
cambio. Lo mismo con cada tramo en que se parta una etapa por dentro (Fase 2b).
"""

from __future__ import annotations

import ast
import inspect
import re
import textwrap

from app.services.glosa_service import GlosaService

#: Las funciones a las que se mudaron las etapas de `analizar`. Puede ir en cualquier orden:
#: cada una se pone donde se la llama.
ETAPAS_DE_ANALIZAR: tuple[str, ...] = (
    "_leer_la_entrada",  # etapa 1
    "_preparar_tarifa_y_fechas",  # etapa 2
    "_contar_los_dias",  # etapa 3
    "_la_entidad_y_los_codigos",  # etapa 4
    "_armar_el_resultado",  # etapa 5
    "_las_redes_del_final",  # etapa 6
    "_la_revision_de_las_citas",  # etapa 7
    "_el_camino_de_la_ia",  # etapa 8
    "_elegir_el_camino",  # etapa 9
    "_escribir_el_escrito",  # etapa 10
    "_despues_de_escribir",  # etapa 11
    "_la_confianza_y_el_piloto",  # etapa 12
    "_lo_que_se_sabe_de_la_glosa",  # etapa 13
    # Fase 2b: los tramos en que se partieron por dentro las etapas que pasaban de 300
    # renglones. Cada uno se pone donde lo llama su etapa.
    "_la_entidad_efectiva_y_la_arl",  # etapa 4, tramo 1
    "_las_redes_de_lo_que_la_glosa_pide",  # etapa 6, tramo 1
    "_las_redes_de_lo_que_no_cuadra",  # etapa 6, tramo 2
    "_las_redes_del_cobro_doble_y_la_historia",  # etapa 6, tramo 3
    "_las_redes_de_lo_que_se_afirma_sin_respaldo",  # etapa 6, tramo 4
    "_las_redes_de_las_fechas_el_plan_y_las_cuentas",  # etapa 6, tramo 5
    "_las_redes_de_la_tarifa_y_la_dosis",  # etapa 6, tramo 6
    "_la_devolucion_y_los_retoques_del_final",  # etapa 6, tramo 7
    "_la_revision_los_contratos_y_los_cups",  # etapa 7, tramo 1
    "_los_cups_lo_corregido_y_las_cifras",  # etapa 7, tramo 2
    "_la_ficha_el_contrato_y_los_frenos",  # etapa 7, tramo 3
    "_la_tarifa_la_cuenta_y_la_pregunta",  # etapa 7, tramo 4
    "_las_cifras_los_datos_y_la_norma_del_tema",  # etapa 7, tramo 5
    "_las_normas_y_las_objeciones",  # etapa 7, tramo 6
    "_la_factura_y_los_soportes",  # etapa 7, tramo 7
    "_el_texto_fijo_y_el_auditor_de_la_eps",  # etapa 7, tramo 8
    "_lo_inventado_y_la_cuenta_soat",  # etapa 7, tramo 9
    "_los_valores_inventados_y_el_freno_soat",  # etapa 7, tramo 10
    "_las_muletillas_la_eps_y_el_sello",  # etapa 7, tramo 11
    "_si_falla_la_revision_de_las_citas",  # etapa 7, tramo 12
    "_lo_que_devuelve_la_revision_de_las_citas",  # etapa 7, tramo 13
    "_el_codigo_principal_y_el_modo",  # etapa 8, tramo 1
    "_la_tarifa_oficial_el_anexo_y_la_aseguradora",  # etapa 8, tramo 2
    "_las_plantillas_y_los_ejemplos",  # etapa 8, tramo 3
    "_el_cups_lo_facturado_y_las_clausulas",  # etapa 8, tramo 4
    "_el_servicio_el_hecho_y_los_soportes",  # etapa 8, tramo 5
    "_el_pedido_de_la_ia",  # etapa 8, tramo 6
    "_la_etapa_procesal_y_las_citas_de_la_eps",  # etapa 8, tramo 7
    "_varios_agentes_y_la_tarifa_pactada",  # etapa 8, tramo 8
    "_el_homologador_y_lo_que_objeta_la_entidad",  # etapa 8, tramo 9
    "_el_motivo_la_dificultad_y_el_modelo",  # etapa 8, tramo 10
    "_el_dictamen_directo",  # etapa 8, tramo 11
    "_la_llamada_a_la_ia",  # etapa 8, tramo 12
    "_la_revision_del_escrito_de_la_ia",  # etapa 8, tramo 13
    "_lo_que_devolvio_la_ia",  # etapa 8, tramo 14
    "_la_ficha_del_contrato_y_la_tarifa",  # etapa 8, tramo 15
    "_el_tope_las_normas_y_la_decision",  # etapa 8, tramo 16
    "_las_primeras_limpiezas_del_argumento",  # etapa 8, tramo 17
    "_las_ultimas_limpiezas_del_argumento",  # etapa 8, tramo 18
    "_la_autocritica",  # etapa 8, tramo 19
    "_el_contrato_ajeno_la_tarifa_y_la_cobertura",  # etapa 8, tramo 20
    "_la_parcial_los_documentos_y_los_soportes",  # etapa 8, tramo 21
    "_los_escritos_fijos_del_motor",  # etapa 9, tramo 1
    "_la_ratificacion",  # etapa 9, tramo 2
    "_lo_que_pidio_el_auditor_y_la_tarifa",  # etapa 9, tramo 3
    "_la_plantilla_y_la_abstencion",  # etapa 9, tramo 4
    "_el_escrito_fijo",  # etapa 10, tramo 1
    "_las_marcas_la_tarifa_y_la_envoltura",  # etapa 11, tramo 1
    "_un_dictamen_por_codigo",  # etapa 11, tramo 2
)


def _tramos_del_motor() -> tuple[str, ...]:
    """Los tramos que son funciones del módulo `glosa_service` (no métodos), de cualquier función
    de `glosa_service` partida en tramos (Fase 2b, parte 5)."""
    return tuple(
        t
        for ruta, tramos in TRAMOS_DE_LAS_FUNCIONES.items()
        if ruta.startswith("app.services.glosa_service.")
        for t in tramos
    )


def _fuente(nombre: str) -> str:
    """El código de una etapa (método de `GlosaService`) o de un tramo del módulo."""
    import app.services.glosa_service as _modulo

    funcion = getattr(GlosaService, nombre, None) or getattr(_modulo, nombre)
    return inspect.getsource(funcion)


def _con_sus_etapas(nombre: str) -> str:
    renglones: list[str] = []
    for renglon in _fuente(nombre).splitlines():
        for etapa in ETAPAS_DE_ANALIZAR:
            # Se la llama (`self._etapa(…)`) o se la pasa para que otro la corra
            # (`_con_lo_que_alcance(sabido, self._tramo, …)`, los tramos de un `try`).
            if f"self.{etapa}(" in renglon or f"self.{etapa}," in renglon:
                renglones.append(_con_sus_etapas(etapa))
        # Un tramo del módulo (`_tramo(…)`), también puesto donde se lo llama; el renglón de su
        # `def` lleva el nombre y no es una llamada.
        if not renglon.lstrip().startswith(("def ", "async def ")):
            for tramo in _tramos_del_motor():
                if re.search(rf"(?<![\w.]){tramo}\(", renglon):
                    renglones.append(_con_sus_etapas(tramo))
        renglones.append(renglon)
    return "\n".join(renglones)


def fuente_del_analisis() -> str:
    """El código de `analizar`, con el de cada etapa justo antes del renglón que la llama."""
    return _con_sus_etapas("analizar")


def _llamadas_a_etapas(arbol: ast.AST) -> list[tuple[str, bool]]:
    """Las etapas que llama una función (o que le pasa a otra para que las corra), y si cada
    llamada queda dentro del `try` de un `try/except` (no de sus `except`, `else` ni
    `finally`)."""
    llamadas: list[tuple[str, bool]] = []

    def _recorrer(nodo: ast.AST, dentro_de_try: bool) -> None:
        for hijo in ast.iter_child_nodes(nodo):
            if isinstance(hijo, ast.Try):
                for sub in hijo.body:
                    _recorrer(sub, True)
                for sub in hijo.handlers + hijo.orelse + hijo.finalbody:
                    _recorrer(sub, dentro_de_try)
                continue
            # Un tramo del módulo que se llama por su nombre (`_tramo(…)`).
            if (
                isinstance(hijo, ast.Call)
                and isinstance(hijo.func, ast.Name)
                and hijo.func.id in _tramos_del_motor()
            ):
                llamadas.append((hijo.func.id, dentro_de_try))
            # `self._etapa`: la que se llama y la que se pasa para que otro la corra.
            if (
                isinstance(hijo, ast.Attribute)
                and isinstance(hijo.value, ast.Name)
                and hijo.value.id == "self"
                and hijo.attr in ETAPAS_DE_ANALIZAR
            ):
                llamadas.append((hijo.attr, dentro_de_try))
            _recorrer(hijo, dentro_de_try)

    _recorrer(arbol, False)
    return llamadas


def arboles_del_analisis() -> list[tuple[str, ast.AST, bool]]:
    """Cada función del análisis (`analizar` y sus etapas), leída como árbol, con un tercer
    dato: si el sitio que la llama queda dentro de un `try`. Lo que corre adentro de esa
    etapa queda protegido por ese `try`, aunque en su propio código no se vea."""
    arboles: list[tuple[str, ast.AST, bool]] = []

    def _visitar(nombre: str, protegida: bool) -> None:
        arbol = ast.parse(textwrap.dedent(_fuente(nombre)))
        arboles.append((nombre, arbol, protegida))
        for etapa, dentro_de_try in _llamadas_a_etapas(arbol):
            _visitar(etapa, protegida or dentro_de_try)

    _visitar("analizar", False)
    return arboles


#: Las funciones del módulo partidas en tramos (Fase 2b), con sus tramos. Una prueba que lee una
#: de ellas como texto la lee con `fuente_con_sus_tramos`.
TRAMOS_DE_LAS_FUNCIONES: dict[str, tuple[str, ...]] = {
    "app.services.glosa_ia_prompts.build_user_prompt": (
        "_el_pedido_la_entidad_y_los_conceptos",
        "_el_pedido_las_objeciones_y_los_vicios",
        "_el_pedido_los_datos_del_caso",
        "_el_pedido_la_norma_y_la_causal",
        "_el_pedido_las_clausulas",
        "_el_pedido_lo_clinico_y_la_cuenta",
        "_el_pedido_la_complejidad_y_el_expediente",
        "_el_pedido_la_longitud_el_tono_y_el_excedente",
        "_el_pedido_el_contrato_y_las_cifras",
        "_el_pedido_armado",
    ),
    "app.services.glosas_adres_excel.construir_informe_paquete": (
        "_informe_paquete_la_hoja_de_datos",
        "_informe_paquete_como_leer_y_el_resumen",
        "_informe_paquete_causales_areas_y_centros",
        "_informe_paquete_gestores_y_facturas",
    ),
    "app.services.preauditoria_excel.construir_consolidado_excel": (
        "_consolidado_la_hoja_facturas",
        "_consolidado_como_leer",
        "_consolidado_el_resumen",
        "_consolidado_las_devoluciones_por_gestor_y_entidad",
    ),
    "app.services.informe_radicacion_y.escribir_excel": (
        "_excel_de_lo_radicado_el_resumen",
        "_excel_de_lo_radicado_el_resumen_por_entidad",
        "_excel_de_lo_radicado_radicadas_y_glosadas",
        "_excel_de_lo_radicado_grupos_soportes_y_envios",
        "_excel_de_lo_radicado_para_revisar_y_la_norma",
    ),
    "app.api.routers.diagnostico.diagnostico_completo": (
        "_diagnostico_el_servidor_la_base_y_los_soportes",
        "_diagnostico_las_claves_de_la_ia",
        "_diagnostico_errores_lotes_y_volumen",
    ),
    "app.api.routers.analizar._persistir_y_responder": (
        "_persistir_la_entidad_el_estado_y_la_plata",
        "_persistir_la_fila_de_la_glosa",
        "_persistir_el_veredicto_y_el_expediente",
    ),
    "app.services.acta_conciliacion_pdf.pdf_acta": (
        "_pdf_acta_el_encabezado_y_la_tabla",
        "_pdf_acta_observaciones_y_firmas",
    ),
    "app.services.dictamen_pdf.generar_pdf_dictamen": (
        "_pdf_dictamen_encabezado_ficha_y_detalle",
        "_pdf_dictamen_respuesta_firma_y_pie",
    ),
    "app.services.oficio_devolucion_pdf.generar_pdf_oficio_devolucion": (
        "_pdf_oficio_encabezado_y_facturas",
        "_pdf_oficio_firmas_y_pie",
    ),
    "app.api.routers.glosas._reanalizar_impl": (
        "_reanalizar_el_texto_el_modo_y_la_plata",
        "_reanalizar_guardar_el_escrito",
    ),
    "app.api.routers.glosas.mis_asignaciones": ("_mis_asignaciones_la_urgencia_y_la_vista",),
    "app.services.asistente_radicacion.detalle": (
        "_detalle_los_documentos_uno_por_uno",
        "_detalle_lo_obligatorio_y_lo_pendiente",
    ),
    "app.services.informe_radicacion_y.armar_informe": (
        "_informe_de_lo_radicado_factura_por_factura",
    ),
    "app.services.envio_de_la_respuesta._enviar": ("_enviar_el_correo_y_su_constancia",),
    "app.services.paquete_radicacion.preparar_factura": (
        "_preparar_factura_el_paquete_y_su_indice",
    ),
    "app.services.validador_dictamen.detectar_defectos_criticos": (
        "_defectos_el_inicio_el_correo_y_las_frases",
        "_defectos_la_fuga_las_citas_y_la_plata",
        "_defectos_la_longitud_y_lo_que_no_esta",
    ),
    "app.services.multi_codigo._generar_seccion_codigo": (
        "_seccion_el_pedido_a_la_ia",
        "_seccion_sin_soporte_y_los_hechos",
        "_seccion_la_regla_y_el_cierre",
    ),
    "app.api.routers.tarifa_liquidador.buscar_codigo": (
        "_buscar_codigo_soat_y_propia",
        "_buscar_codigo_el_puente_cups_soat",
        "_buscar_codigo_lo_pactado_y_el_orden",
    ),
    "app.services.mallas_conciliacion_entidad.aplicar_a_mesa": (
        "_aplicar_a_mesa_renglon_por_renglon",
    ),
    "app.api.routers.analizar._extraer_soportes_del_servidor": (
        "_soportes_del_servidor_uno_por_uno",
    ),
    "app.services.few_shot_gold.obtener_ejemplos_gold": (
        "_ejemplos_gold_los_filtros",
        "_ejemplos_gold_lo_levantado_y_lo_parecido",
    ),
    "app.services.citation_verifier.verificar_citas": (
        "_citas_las_normas_y_las_sentencias",
        "_citas_los_articulos",
        "_citas_las_vacias_y_lo_leido",
        "_citas_literales_lo_que_se_busca",
        "_citas_las_literales_una_por_una",
    ),
    "app.services.few_shot_gold.bloque_few_shot_para_prompt": (
        "_few_shot_el_bloque_del_banco_hus",
    ),
    "app.services.recepcion_service.RecepcionService._procesar_filas_conceptos": (
        "_conceptos_la_cache_y_lo_tomado",
        "_conceptos_el_texto_de_cada_glosa_y_guardar",
    ),
    "app.services.recepcion_service.RecepcionService._procesar_filas_hoja": (
        "_hoja_los_datos_de_la_fila",
        "_hoja_plazos_estado_y_campos",
        "_hoja_actualizar_la_que_ya_estaba",
        "_hoja_contar_la_fila",
    ),
    "app.api.routers.analizar._analizar_impl": (
        "_analizar_impl_la_entrada",
        "_analizar_impl_el_texto_y_la_plata",
        "_analizar_impl_los_soportes_subidos",
        "_analizar_impl_la_fecha_y_la_tarifa",
        "_analizar_impl_la_ia_y_guardar",
    ),
    "app.arranque.ciclo.lifespan": (
        "_arranque_la_base_y_los_primeros_campos",
        "_arranque_el_historial_y_adres",
        "_arranque_buzon_bitacora_y_plata",
        "_arranque_indices_y_preauditoria",
        "_arranque_textos_usuarios_y_contratos",
        "_arranque_mesa_alembic_y_sesion_nueva",
        "_arranque_contratos_y_usuarios",
        "_arranque_plantillas_y_banco_hus",
        "_arranque_clausulas_y_cierre_de_semillas",
        "_arranque_programadores_y_vigias",
    ),
    "app.services.paquete_coosalud.armar": (
        "_armar_organizar_y_consolidar",
        "_armar_radicacion_y_planilla",
        "_armar_lo_de_cada_factura",
        "_armar_verificar_y_las_listas",
        "_armar_guardar_plazos_y_calidad",
        "_armar_el_resumen_y_el_zip",
    ),
    "app.services.glosa_service._revision_lo_que_bloquea_y_el_banco._defectos_que_bloquean": (
        "_bloquean_tarifa_clinica_y_regimen",
        "_bloquean_soportes_valor_y_plazos",
        "_bloquean_lo_ultimo_y_la_lista",
    ),
    "app.services.glosa_service.GlosaService._la_revision_del_escrito_de_la_ia": (
        "_revision_citas_tarifa_y_contrato",
        "_revision_lo_que_bloquea_y_el_banco",
        "_revision_lo_que_pide_el_reintento",
    ),
    "app.services.dictamen_pdf._portada_del_consolidado": ("_portada_lo_que_no_trae",),
}


def _el_modulo_y_lo_demas(ruta: str):
    """El módulo de `ruta` y lo que sigue después de él (la función, o la clase y el método)."""
    import importlib

    partes = ruta.split(".")
    for k in range(len(partes) - 1, 0, -1):
        try:
            return importlib.import_module(".".join(partes[:k])), partes[k:]
        except ModuleNotFoundError:
            continue
    raise ModuleNotFoundError(ruta)


def fuente_con_sus_tramos(ruta: str) -> str:
    """El código de una función partida en tramos, con el de cada tramo justo antes del renglón
    que lo llama, como si siguiera siendo una sola. Vale para una función del módulo
    (`"paquete.modulo.funcion"`) y para un método (`"paquete.modulo.Clase.metodo"`, desde la
    parte 4 de la Fase 2b); los tramos son siempre funciones del módulo."""
    import re

    mod, resto = _el_modulo_y_lo_demas(ruta)
    objeto = mod
    for p in resto:
        objeto = getattr(objeto, p)
    tramos = TRAMOS_DE_LAS_FUNCIONES.get(ruta, ())

    def _con_los_suyos(funcion) -> str:
        renglones: list[str] = []
        for renglon in inspect.getsource(funcion).splitlines():
            # El renglón del `def` también lleva el nombre: ese no es una llamada.
            if not renglon.lstrip().startswith(("def ", "async def ")):
                for t in tramos:
                    if re.search(rf"(?<![\w.]){t}\(", renglon):
                        renglones.append(_con_los_suyos(getattr(mod, t)))
            renglones.append(renglon)
        return "\n".join(renglones)

    return _con_los_suyos(objeto)


def _hijo_con_nombre(nodo: ast.AST, nombre: str) -> ast.AST:
    """La función o clase `nombre` que cuelga de `nodo`: en un módulo o una clase, de su cuerpo;
    en una función, también de adentro de sus `if`, `try`, ciclos y `with` (una función interna)."""
    pila = list(getattr(nodo, "body", []))
    while pila:
        st = pila.pop(0)
        if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if st.name == nombre:
                return st
            continue
        if isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for campo in ("body", "orelse", "finalbody"):
                pila.extend(x for x in getattr(st, campo, []) or [] if isinstance(x, ast.stmt))
            for h in getattr(st, "handlers", []) or []:
                pila.extend(h.body)
    raise LookupError(nombre)


def donde_esta(ruta: str) -> tuple[ast.Module, ast.AST, dict[str, ast.AST]]:
    """Para las pruebas de los tramos: el árbol del módulo de `ruta`, la función (del módulo o
    método) y las funciones del primer nivel del módulo, que es donde viven los tramos."""
    from pathlib import Path

    mod, resto = _el_modulo_y_lo_demas(ruta)
    arbol = ast.parse(Path(mod.__file__).read_text(encoding="utf-8"))
    nodo = arbol
    for p in resto:
        nodo = _hijo_con_nombre(nodo, p)
    funciones = {
        n.name: n for n in arbol.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    return arbol, nodo, funciones
