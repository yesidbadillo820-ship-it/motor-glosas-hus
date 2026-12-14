"""Las funciones del módulo partidas en tramos (Fase 2b), quedaron como coordinador.

`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función de más de 300 renglones. La
función que pasaba de 300 quedó como coordinador, igual que `analizar`: lo sabido en un dict,
cada tramo (otra función del mismo módulo) con su tabla de entradas, y el último tramo devuelve
lo que devolvía la función. Cada tramo tiene, tal cual y en el mismo orden, los renglones que
estaban en la función.

Esto no lo cuidan las pruebas del comportamiento cuando el camino es raro: un nombre que no se
pasa revienta solo el día en que ese camino corre. Aquí se mira el código.
"""

from __future__ import annotations

import ast
import importlib
import re
from pathlib import Path

import pytest

from tests.el_analisis import TRAMOS_DE_LAS_FUNCIONES


def _es_coordinadora(ruta: str) -> bool:
    """La que guarda lo sabido en un dict (`_guardar(sabido, {…})`). Las de llamadas escritas
    (Fase 2b, parte 3) las mira `test_las_funciones_partidas_con_llamadas_escritas.py`."""
    modulo, _, nombre = ruta.rpartition(".")
    arbol = ast.parse(Path(importlib.import_module(modulo).__file__).read_text(encoding="utf-8"))
    funcion = next(n for n in arbol.body if getattr(n, "name", None) == nombre)
    return any(
        isinstance(s, ast.Expr)
        and isinstance(s.value, ast.Call)
        and getattr(s.value.func, "id", None) == "_guardar"
        and isinstance(s.value.args[1], ast.Dict)
        for s in funcion.body
    )


CASOS = [(r, t) for r, t in TRAMOS_DE_LAS_FUNCIONES.items() if _es_coordinadora(r)]


def _arbol(ruta: str) -> tuple[ast.Module, dict[str, ast.FunctionDef]]:
    modulo, _, _ = ruta.rpartition(".")
    archivo = Path(importlib.import_module(modulo).__file__)
    arbol = ast.parse(archivo.read_text(encoding="utf-8"))
    funciones = {
        n.name: n for n in arbol.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    return arbol, funciones


def _llamadas(funcion: ast.AST, tramos: tuple[str, ...]) -> list[tuple[ast.stmt, ast.Call]]:
    encontradas = []
    for s in funcion.body:
        if isinstance(s, ast.Return) and s.value is not None:
            valor = s.value
        elif (
            isinstance(s, ast.Expr)
            and isinstance(s.value, ast.Call)
            and getattr(s.value.func, "id", None) == "_guardar"
            and not isinstance(s.value.args[1], ast.Dict)
        ):
            valor = s.value.args[1]
        else:
            continue
        valor = valor.value if isinstance(valor, ast.Await) else valor
        assert isinstance(valor, ast.Call) and getattr(valor.func, "id", None) in tramos
        encontradas.append((s, valor))
    return encontradas


def _pide(funcion: ast.FunctionDef) -> dict[str, str]:
    pide = {}
    for argumento, por_defecto in zip(funcion.args.kwonlyargs, funcion.args.kw_defaults):
        if por_defecto is None:
            pide[argumento.arg] = "nombre"
        else:
            assert ast.unparse(por_defecto) == "_NO_EXISTE", argumento.arg
            pide[argumento.arg] = "centinela"
    return pide


@pytest.mark.parametrize("ruta,tramos", CASOS)
def test_llama_sus_tramos_en_orden_y_el_ultimo_devuelve(ruta, tramos):
    _, funciones = _arbol(ruta)
    funcion = funciones[ruta.rpartition(".")[2]]
    llamadas = _llamadas(funcion, tramos)
    assert [ll.func.id for _, ll in llamadas] == list(tramos)
    assert isinstance(llamadas[-1][0], ast.Return)
    assert all(not isinstance(s, ast.Return) for s, _ in llamadas[:-1])


@pytest.mark.parametrize("ruta,tramos", CASOS)
def test_empieza_con_todo_lo_que_recibe(ruta, tramos):
    _, funciones = _arbol(ruta)
    funcion = funciones[ruta.rpartition(".")[2]]
    inicio = next(
        s.value.args[1]
        for s in funcion.body
        if isinstance(s, ast.Expr)
        and isinstance(s.value, ast.Call)
        and getattr(s.value.func, "id", None) == "_guardar"
        and isinstance(s.value.args[1], ast.Dict)
    )
    parametros = [
        a.arg for a in funcion.args.posonlyargs + funcion.args.args + funcion.args.kwonlyargs
    ]
    assert [k.value for k in inicio.keys] == parametros


@pytest.mark.parametrize("ruta,tramos", CASOS)
def test_cada_tramo_recibe_lo_que_pide_y_borra_lo_que_no_existia(ruta, tramos):
    arbol, funciones = _arbol(ruta)
    tablas = {
        n.targets[0].id: n.value
        for n in arbol.body
        if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)
    }
    for _, llamada in _llamadas(funciones[ruta.rpartition(".")[2]], tramos):
        tramo = funciones[llamada.func.id]
        (kw,) = llamada.keywords
        assert kw.arg is None and ast.unparse(kw.value.args[0]) == "sabido"
        tabla = {e.value: k.arg for k in tablas[kw.value.args[1].id].keywords for e in k.value.elts}
        pide = _pide(tramo)
        assert tabla == pide, (tramo.name, set(tabla) ^ set(pide))
        borrados = {
            m.group(1)
            for s in tramo.body
            if (m := re.fullmatch(r"if (\w+) is _NO_EXISTE:\n    del \1", ast.unparse(s)))
        }
        assert borrados == {n for n, modo in pide.items() if modo == "centinela"}, tramo.name


@pytest.mark.parametrize("ruta,tramos", CASOS)
def test_nadie_pide_por_nombre_lo_que_todavia_no_existe(ruta, tramos):
    arbol, funciones = _arbol(ruta)
    funcion = funciones[ruta.rpartition(".")[2]]
    salidas = {
        n.targets[0].id: [e.value for e in n.value.elts]
        for n in arbol.body
        if isinstance(n, ast.Assign)
        and isinstance(n.targets[0], ast.Name)
        and n.targets[0].id.startswith("_SALIDAS_DE_")
    }
    existe = {a.arg for a in funcion.args.posonlyargs + funcion.args.args + funcion.args.kwonlyargs}
    for _, llamada in _llamadas(funcion, tramos):
        tramo = funciones[llamada.func.id]
        pide = _pide(tramo)
        por_nombre = {n for n, modo in pide.items() if modo == "nombre"}
        assert por_nombre <= existe, (tramo.name, sorted(por_nombre - existe))
        cola = tramo.body[-1]
        if isinstance(cola.value, ast.DictComp):
            devuelve = set(salidas[cola.value.generators[0].iter.id])
            directos = set(por_nombre)
            for s in tramo.body:
                objetivos = []
                if isinstance(s, ast.Assign):
                    objetivos = s.targets
                elif isinstance(s, (ast.AnnAssign, ast.AugAssign)):
                    objetivos = [s.target]
                elif isinstance(s, (ast.Import, ast.ImportFrom)):
                    directos |= {(a.asname or a.name).split(".")[0] for a in s.names}
                for o in objetivos:
                    directos |= {x.id for x in ast.walk(o) if isinstance(x, ast.Name)}
            existe |= devuelve & directos
