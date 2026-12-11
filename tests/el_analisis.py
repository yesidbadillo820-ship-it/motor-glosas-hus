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


def _fuente(nombre: str) -> str:
    return inspect.getsource(getattr(GlosaService, nombre))


def _con_sus_etapas(nombre: str) -> str:
    renglones: list[str] = []
    for renglon in _fuente(nombre).splitlines():
        for etapa in ETAPAS_DE_ANALIZAR:
            # Se la llama (`self._etapa(…)`) o se la pasa para que otro la corra
            # (`_con_lo_que_alcance(sabido, self._tramo, …)`, los tramos de un `try`).
            if f"self.{etapa}(" in renglon or f"self.{etapa}," in renglon:
                renglones.append(_con_sus_etapas(etapa))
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
}


def fuente_con_sus_tramos(ruta: str) -> str:
    """El código de una función del módulo partida en tramos (`"paquete.modulo.funcion"`), con
    el de cada tramo justo antes del renglón que lo llama, como si siguiera siendo una sola."""
    import importlib
    import re

    modulo, _, nombre = ruta.rpartition(".")
    mod = importlib.import_module(modulo)
    tramos = TRAMOS_DE_LAS_FUNCIONES.get(ruta, ())

    def _con_los_suyos(n: str) -> str:
        renglones: list[str] = []
        for renglon in inspect.getsource(getattr(mod, n)).splitlines():
            # El renglón del `def` también lleva el nombre: ese no es una llamada.
            if not renglon.lstrip().startswith(("def ", "async def ")):
                for t in tramos:
                    if re.search(rf"(?<![\w.]){t}\(", renglon):
                        renglones.append(_con_los_suyos(t))
            renglones.append(renglon)
        return "\n".join(renglones)

    return _con_los_suyos(nombre)
