"""Las funciones del módulo partidas en tramos con las llamadas escritas (Fase 2b, parte 3).

`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función de más de 300 renglones. En la
parte 3, cada función grande del resto de `app/` se partió en tramos con nombre, movidos tal
cual, y quedó llamándolos uno por uno: lo que el tramo necesita le llega con su mismo nombre
(`x=x`), o como «no existía» cuando algún camino no lo crea
(`x=locals().get("x", _NO_EXISTE)`), y lo que el tramo crea y se lee después vuelve en un dict
que la función toma con los mismos nombres.

Esto no lo cuidan las pruebas del comportamiento cuando el camino es raro: un nombre que no se
pasa revienta solo el día en que ese camino corre. Aquí se mira el código:

- cada tramo se llama una vez, en el orden de `TRAMOS_DE_LAS_FUNCIONES`;
- recibe exactamente lo que pide, y de la forma en que lo pide;
- borra al empezar lo que llegó como «no existía»;
- la función toma justo lo que el tramo devuelve, ni más ni menos.

Desde la parte 4 (11-12-2026) también hay métodos partidos (`Clase.metodo`): sus tramos son
funciones del módulo, como los demás.

Las coordinadoras (lo sabido en un dict, como `build_user_prompt`) las mira
`test_las_funciones_del_modulo_partidas_en_tramos.py`.
"""

from __future__ import annotations

import ast
import re

import pytest

from tests.el_analisis import TRAMOS_DE_LAS_FUNCIONES, donde_esta


def _arbol(ruta: str) -> tuple[ast.Module, dict[str, ast.AST]]:
    """El árbol del módulo y sus funciones del primer nivel, más la función partida con su propio
    nombre, aunque sea un método (desde la parte 4 de la Fase 2b)."""
    arbol, funcion, funciones = donde_esta(ruta)
    return arbol, {**funciones, ruta.rpartition(".")[2]: funcion}


def _es_coordinadora(funcion: ast.AST) -> bool:
    return any(
        isinstance(s, ast.Expr)
        and isinstance(s.value, ast.Call)
        and getattr(s.value.func, "id", None) == "_guardar"
        and len(s.value.args) == 2
        and isinstance(s.value.args[1], ast.Dict)
        for s in funcion.body
    )


def _casos() -> list[tuple[str, tuple[str, ...]]]:
    casos = []
    for ruta, tramos in TRAMOS_DE_LAS_FUNCIONES.items():
        _, funciones = _arbol(ruta)
        if not _es_coordinadora(funciones[ruta.rpartition(".")[2]]):
            casos.append((ruta, tramos))
    return casos


CASOS = _casos()


def _propios(nodo: ast.AST):
    """Los nodos de la función sin entrar en sus funciones internas."""
    pila = list(ast.iter_child_nodes(nodo))
    while pila:
        n = pila.pop()
        yield n
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            continue
        pila.extend(ast.iter_child_nodes(n))


def _llamadas(funcion: ast.AST, tramos: tuple[str, ...]) -> list[ast.Call]:
    llamadas = [
        n
        for n in _propios(funcion)
        if isinstance(n, ast.Call) and getattr(n.func, "id", None) in tramos
    ]
    return sorted(llamadas, key=lambda c: (c.lineno, c.col_offset))


def _pide(tramo: ast.AST) -> dict[str, str]:
    pide = {}
    for argumento, por_defecto in zip(tramo.args.kwonlyargs, tramo.args.kw_defaults):
        if por_defecto is None:
            pide[argumento.arg] = "nombre"
        else:
            assert ast.unparse(por_defecto) == "_NO_EXISTE", (tramo.name, argumento.arg)
            pide[argumento.arg] = "centinela"
    return pide


def test_hay_funciones_con_llamadas_escritas():
    assert CASOS, "la lista de funciones partidas no trae ninguna con llamadas escritas"


@pytest.mark.parametrize("ruta,tramos", CASOS)
def test_llama_cada_tramo_una_vez_y_en_orden(ruta, tramos):
    _, funciones = _arbol(ruta)
    llamadas = _llamadas(funciones[ruta.rpartition(".")[2]], tramos)
    assert [c.func.id for c in llamadas] == list(tramos)


@pytest.mark.parametrize("ruta,tramos", CASOS)
def test_cada_tramo_recibe_lo_que_pide_y_como_lo_pide(ruta, tramos):
    _, funciones = _arbol(ruta)
    for llamada in _llamadas(funciones[ruta.rpartition(".")[2]], tramos):
        tramo = funciones[llamada.func.id]
        assert not llamada.args, tramo.name
        pasa = {k.arg: ast.unparse(k.value) for k in llamada.keywords}
        pide = _pide(tramo)
        assert set(pasa) == set(pide), (tramo.name, set(pasa) ^ set(pide))
        for nombre, modo in pide.items():
            esperado = nombre if modo == "nombre" else f"locals().get('{nombre}', _NO_EXISTE)"
            assert pasa[nombre] == esperado, (tramo.name, nombre, pasa[nombre])


@pytest.mark.parametrize("ruta,tramos", CASOS)
def test_cada_tramo_borra_lo_que_no_existia(ruta, tramos):
    _, funciones = _arbol(ruta)
    for nombre in tramos:
        tramo = funciones[nombre]
        borrados = {
            m.group(1)
            for s in tramo.body
            if (m := re.fullmatch(r"if (\w+) is _NO_EXISTE:\n    del \1", ast.unparse(s)))
        }
        assert borrados == {n for n, modo in _pide(tramo).items() if modo == "centinela"}, nombre


@pytest.mark.parametrize("ruta,tramos", CASOS)
def test_la_funcion_toma_justo_lo_que_el_tramo_devuelve(ruta, tramos):
    arbol, funciones = _arbol(ruta)
    funcion = funciones[ruta.rpartition(".")[2]]
    salidas = {
        n.targets[0].id: [e.value for e in n.value.elts]
        for n in arbol.body
        if isinstance(n, ast.Assign)
        and isinstance(n.targets[0], ast.Name)
        and n.targets[0].id.startswith("_SALIDAS_DE_")
    }
    # Cada llamada que no es la del final se guarda en una variable; lo que se lee de ella
    # (`var["x"]`) es lo que la función toma.
    for n in _propios(funcion):
        if not (isinstance(n, ast.Assign) and len(n.targets) == 1):
            continue
        valor = n.value.value if isinstance(n.value, ast.Await) else n.value
        if not (isinstance(valor, ast.Call) and getattr(valor.func, "id", None) in tramos):
            continue
        var = n.targets[0].id
        tramo = funciones[valor.func.id]
        cola = tramo.body[-1]
        assert isinstance(cola, ast.Return) and isinstance(cola.value, ast.DictComp), tramo.name
        devuelve = set(salidas[cola.value.generators[0].iter.id])
        toma = {
            x.slice.value
            for x in _propios(funcion)
            if isinstance(x, ast.Subscript)
            and isinstance(x.value, ast.Name)
            and x.value.id == var
            and isinstance(x.slice, ast.Constant)
        }
        assert toma == devuelve, (tramo.name, sorted(toma ^ devuelve))
