"""Ninguna función del motor de glosas pasa de 300 renglones, y las que todavía pasan no crecen.

Auditoría del motor (`docs/AUDITORIA_DEL_MOTOR_07122026.md`), sección 7, «Cómo sabremos que
mejoró»: la función más grande, que era `analizar` con 9.327 renglones, debe quedar en menos
de 300. La Fase 2 dejó `analizar` como coordinador de sus etapas, y la Fase 2b parte por
dentro las etapas que todavía pasaban de 300, en tramos con nombre, movidos tal cual.

Esta prueba mide cada función de `app/services/glosa_service.py` y de
`app/services/glosa_ia_prompts.py` (el pedido a la IA), también las anidadas:

- ninguna pasa de 300 renglones, salvo las de `TODAVIA_PASAN`;
- esas no pueden crecer: su número es el tamaño que tenían al anotarlas;
- y la que baja de 300 sale de la lista, para que la lista diga siempre la verdad.

Si una de la lista de verdad tiene que crecer, se sube su número aquí, en el mismo cambio y
con la razón en el mensaje. Es la misma idea de la regla de las redes de `CLAUDE.md` (no se
agrega una red sin retirar otra). *Lo propuso Claude* el 10-12-2026.
"""

from __future__ import annotations

import ast
from pathlib import Path

import app.services.glosa_ia_prompts as glosa_ia_prompts
import app.services.glosa_service as glosa_service

#: El tope de la sección 7 de la auditoría.
TOPE = 300

#: Las que todavía pasan de 300, con su tamaño al anotarlas. Bajan con cada parte de la
#: Fase 2b; ninguna puede crecer.
TODAVIA_PASAN: dict[str, int] = {
    "glosa_service.GlosaService._la_revision_del_escrito_de_la_ia": 1006,
    "glosa_service.GlosaService._la_revision_del_escrito_de_la_ia._defectos_que_bloquean": 524,
}

#: Los archivos que mide.
ARCHIVOS = (glosa_service, glosa_ia_prompts)


def _tamanos() -> dict[str, int]:
    """Cada función de los archivos (con su archivo, su clase y la función que la contiene) y
    sus renglones."""
    tamanos: dict[str, int] = {}
    pila: list[tuple[ast.AST, str]] = [
        (
            ast.parse(Path(m.__file__).read_text(encoding="utf-8")),
            m.__name__.rpartition(".")[2] + ".",
        )
        for m in ARCHIVOS
    ]
    while pila:
        nodo, prefijo = pila.pop()
        for hijo in ast.iter_child_nodes(nodo):
            if isinstance(hijo, (ast.FunctionDef, ast.AsyncFunctionDef)):
                nombre = prefijo + hijo.name
                tamanos[nombre] = hijo.end_lineno - hijo.lineno + 1
                pila.append((hijo, nombre + "."))
            elif isinstance(hijo, ast.ClassDef):
                pila.append((hijo, prefijo + hijo.name + "."))
            else:
                pila.append((hijo, prefijo))
    return tamanos


def test_ninguna_otra_funcion_pasa_de_300():
    grandes = {
        nombre: n for nombre, n in _tamanos().items() if n > TOPE and nombre not in TODAVIA_PASAN
    }
    assert not grandes, (
        f"Estas funciones pasan de {TOPE} renglones: {grandes}. La auditoría pide que ninguna "
        "pase (sección 7). Pártala en tramos con nombre, movidos tal cual, como las etapas de "
        "`analizar`."
    )


def test_las_que_todavia_pasan_no_crecen():
    tamanos = _tamanos()
    crecieron = {
        nombre: (tope, tamanos.get(nombre))
        for nombre, tope in TODAVIA_PASAN.items()
        if tamanos.get(nombre, 0) > tope
    }
    assert not crecieron, (
        f"Crecieron (tope, ahora): {crecieron}. Si de verdad tenían que crecer, suba su número "
        "en `TODAVIA_PASAN`, con la razón en el mensaje del cambio."
    )


def test_la_lista_dice_la_verdad():
    tamanos = _tamanos()
    sobran = {
        nombre: tamanos.get(nombre) for nombre in TODAVIA_PASAN if tamanos.get(nombre, 0) <= TOPE
    }
    assert not sobran, (
        f"Ya no pasan de {TOPE} (o ya no existen): {sobran}. Quítelas de `TODAVIA_PASAN`."
    )


def test_analizar_es_de_las_cortas():
    # La meta de la Fase 2: `analizar` es un coordinador de menos de 300 renglones.
    assert _tamanos()["glosa_service.GlosaService.analizar"] < TOPE
