"""Lo que una etapa del análisis pregunta si existe le llega como no existía, no como None.

Fase 2 de la auditoría del motor (`docs/AUDITORIA_DEL_MOTOR_07122026.md`). Las reglas de
`analizar` se mudaron a una función por etapa, y lo que algún camino no crea se le pasa a la
etapa de una de dos maneras:

- con `locals().get(nombre)`, y la etapa lo recibe como None. Sirve cuando la etapa lo lee con
  `locals().get(nombre)`, porque None es lo mismo que leía antes;
- como `_NO_EXISTE`, y la etapa lo borra al empezar. Así sigue sin existir.

Si la etapa pregunta `"nombre" in locals()`, solo sirve la segunda manera: con None, la
pregunta da siempre que sí. Pasó el 10-12-2026 con la red del soporte que el anexo sí exige
(etapa 6). Pregunta si existe `_documento_precisado` para saber si escribió la IA, y con None
corría también cuando el escrito salía de la plantilla o de la abstención. Lo vio Claude el
11-12-2026, al partir la etapa en tramos (Fase 2b), y se arregló ese mismo día.
"""

from __future__ import annotations

import ast
from pathlib import Path

import app.services.glosa_service as glosa_service

_ARBOL = ast.parse(Path(glosa_service.__file__).read_text(encoding="utf-8"))


def _preguntas_si_existe(funcion: ast.AST) -> set[str]:
    """Los nombres por los que la función pregunta `"nombre" in locals()`."""
    nombres = set()
    for nodo in ast.walk(funcion):
        if (
            isinstance(nodo, ast.Compare)
            and len(nodo.ops) == 1
            and isinstance(nodo.ops[0], ast.In)
            and isinstance(nodo.left, ast.Constant)
            and isinstance(nodo.left.value, str)
            and isinstance(nodo.comparators[0], ast.Call)
            and isinstance(nodo.comparators[0].func, ast.Name)
            and nodo.comparators[0].func.id == "locals"
        ):
            nombres.add(nodo.left.value)
    return nombres


def _borrados_al_empezar(funcion: ast.FunctionDef | ast.AsyncFunctionDef) -> set[str]:
    borrados = set()
    for sentencia in funcion.body:
        texto = ast.unparse(sentencia)
        if texto.startswith("if ") and texto.endswith(
            " is _NO_EXISTE:\n    del " + texto[3:].split(" ")[0]
        ):
            borrados.add(texto[3:].split(" ")[0])
    return borrados


def test_lo_que_se_pregunta_si_existe_llega_como_no_existia():
    malos = []
    revisadas = 0
    for funcion in ast.walk(_ARBOL):
        if not isinstance(funcion, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        preguntas = _preguntas_si_existe(funcion)
        if not preguntas:
            continue
        revisadas += 1
        por_defecto = {
            a.arg: d
            for a, d in zip(funcion.args.kwonlyargs, funcion.args.kw_defaults)
            if d is not None
        }
        borrados = _borrados_al_empezar(funcion)
        for nombre in preguntas & set(por_defecto):
            if ast.unparse(por_defecto[nombre]) != "_NO_EXISTE" or nombre not in borrados:
                malos.append(f"{funcion.name}: {nombre}")
    assert revisadas, "ninguna función pregunta si algo existe: revise la prueba"
    assert not malos, (
        "Estas funciones preguntan si un nombre existe, pero lo reciben con un valor por "
        f"defecto: {malos}. Tiene que llegar como `_NO_EXISTE` y borrarse al empezar."
    )
