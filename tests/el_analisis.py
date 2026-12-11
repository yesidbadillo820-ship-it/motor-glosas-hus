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
cambio.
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
)


def _fuente(nombre: str) -> str:
    return inspect.getsource(getattr(GlosaService, nombre))


def _con_sus_etapas(nombre: str) -> str:
    renglones: list[str] = []
    for renglon in _fuente(nombre).splitlines():
        for etapa in ETAPAS_DE_ANALIZAR:
            if f"self.{etapa}(" in renglon:
                renglones.append(_con_sus_etapas(etapa))
        renglones.append(renglon)
    return "\n".join(renglones)


def fuente_del_analisis() -> str:
    """El código de `analizar`, con el de cada etapa justo antes del renglón que la llama."""
    return _con_sus_etapas("analizar")


def _llamadas_a_etapas(arbol: ast.AST) -> list[tuple[str, bool]]:
    """Las etapas que llama una función, y si cada llamada queda dentro del `try` de un
    `try/except` (no de sus `except`, `else` ni `finally`)."""
    llamadas: list[tuple[str, bool]] = []

    def _recorrer(nodo: ast.AST, dentro_de_try: bool) -> None:
        for hijo in ast.iter_child_nodes(nodo):
            if isinstance(hijo, ast.Try):
                for sub in hijo.body:
                    _recorrer(sub, True)
                for sub in hijo.handlers + hijo.orelse + hijo.finalbody:
                    _recorrer(sub, dentro_de_try)
                continue
            if (
                isinstance(hijo, ast.Call)
                and isinstance(hijo.func, ast.Attribute)
                and isinstance(hijo.func.value, ast.Name)
                and hijo.func.value.id == "self"
                and hijo.func.attr in ETAPAS_DE_ANALIZAR
            ):
                llamadas.append((hijo.func.attr, dentro_de_try))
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
