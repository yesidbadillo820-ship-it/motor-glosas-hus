"""Ninguna función del motor pasa de 300 renglones, y las que todavía pasan no crecen.

Auditoría del motor (`docs/AUDITORIA_DEL_MOTOR_07122026.md`), sección 7, «Cómo sabremos que
mejoró»: la función más grande, que era `analizar` con 9.327 renglones, debe quedar en menos
de 300. La Fase 2 dejó `analizar` como coordinador de sus etapas, y la Fase 2b parte en tramos
con nombre, movidos tal cual, las funciones que todavía pasaban de 300.

Desde la parte 3 de la Fase 2b (11-12-2026) esta prueba mide TODAS las funciones de `app/`,
también las anidadas y los métodos:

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

#: El tope de la sección 7 de la auditoría.
TOPE = 300

#: La carpeta que se mide.
APP = Path(__file__).resolve().parents[2] / "app"

#: Las que todavía pasan de 300, con su tamaño al anotarlas. Ninguna puede crecer. Cada una
#: pide algo que el método de los tramos todavía no hace (sección 3w de la guía):
TODAVIA_PASAN: dict[str, int] = {
    # Un `yield` entre el arranque y el apagado, un `global` y los ALTER congelados.
    "app.arranque.ciclo.lifespan": 1869,
    # Sus funciones internas leen variables de afuera que pueden no existir.
    "app.services.glosa_service.GlosaService._la_revision_del_escrito_de_la_ia": 1006,
    "app.services.glosa_service.GlosaService._la_revision_del_escrito_de_la_ia._defectos_que_bloquean": 524,
    # El grueso está dentro de un ciclo (447 renglones) que sigue de largo con `continue`.
    "app.services.recepcion_service.RecepcionService._procesar_filas_hoja": 497,
    # El grueso está dentro de un `try` cuyo `except` mira lo que alcanzó a pasar.
    "app.api.routers.analizar._analizar_impl": 461,
    # Ídem. Tenía 350 en la base de la Fase 2b; el #1506 (11-12) la dejó en 376.
    "app.services.paquete_coosalud.armar": 376,
    # Es un método: los tramos de la parte 3 son funciones del módulo.
    "app.services.recepcion_service.RecepcionService._procesar_filas_conceptos": 322,
}


def _tamanos() -> dict[str, int]:
    """Cada función de `app/` (con su módulo, su clase y la función que la contiene) y sus
    renglones."""
    tamanos: dict[str, int] = {}
    for archivo in sorted(APP.rglob("*.py")):
        modulo = ".".join(archivo.relative_to(APP.parent).with_suffix("").parts)
        pila: list[tuple[ast.AST, str]] = [
            (ast.parse(archivo.read_text(encoding="utf-8")), modulo + ".")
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


def test_mide_todo_el_motor():
    tamanos = _tamanos()
    assert "app.services.glosa_service.GlosaService.analizar" in tamanos
    assert len(tamanos) > 3000, len(tamanos)


def test_ninguna_otra_funcion_pasa_de_300():
    grandes = {
        nombre: n for nombre, n in _tamanos().items() if n > TOPE and nombre not in TODAVIA_PASAN
    }
    assert not grandes, (
        f"Estas funciones pasan de {TOPE} renglones: {grandes}. La auditoría pide que ninguna "
        "pase (sección 7). Pártala en tramos con nombre, movidos tal cual, como las de la "
        "Fase 2b."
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
    assert _tamanos()["app.services.glosa_service.GlosaService.analizar"] < TOPE
