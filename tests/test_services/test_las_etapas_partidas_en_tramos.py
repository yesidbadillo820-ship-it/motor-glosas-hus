"""Las etapas de `analizar` que pasaban de 300 renglones, partidas por dentro en tramos.

Fase 2b de la auditoría del motor (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7). Cada
etapa grande quedó como una lista de llamadas a sus tramos, y cada tramo tiene, tal cual y en
el mismo orden, los renglones que antes estaban en la etapa. El paso de datos es el mismo de
las etapas de la Fase 2:

- lo que el tramo lee le llega por su mismo nombre; lo que algún camino no crea le llega como
  `_NO_EXISTE` y el tramo lo borra al empezar, para que siga sin existir;
- lo que el tramo crea y se lee después vuelve con su mismo nombre, y la etapa lo toma (lo que
  volvió como `_NO_EXISTE` no lo toca).

Las etapas llaman a sus tramos de tres maneras:

- con cada nombre escrito: `x = self._tramo(data, a=a, …)`;
- como coordinador, igual que `analizar`: lo sabido en un dict y cada tramo con su tabla de
  entradas, `_guardar(sabido, self._tramo(data, **_tomar(sabido, _ENTRADAS_DE_…)))`;
- los tramos de adentro de un `try`, con `_con_lo_que_alcance(sabido, self._tramo, data, …)`:
  el tramo corre su parte en un `try/finally` y deja lo que alcanzó a crear aunque falle a la
  mitad, así que el `except` de la etapa ve lo mismo que antes. El `except` y el `return` van en
  sus propios tramos.

Esto no lo cuidan las pruebas del comportamiento cuando el camino es raro: un nombre que no se
pasa revienta solo el día en que ese camino corre. Aquí se mira el código.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

import app.services.glosa_service as glosa_service
from app.services.glosa_service import _NO_EXISTE, _con_lo_que_alcance, _Entradas

#: Cada etapa partida, con sus tramos en el orden en que los llama.
TRAMOS: dict[str, tuple[str, ...]] = {
    "_la_entidad_y_los_codigos": ("_la_entidad_efectiva_y_la_arl",),
    "_las_redes_del_final": (
        "_las_redes_de_lo_que_la_glosa_pide",
        "_las_redes_de_lo_que_no_cuadra",
        "_las_redes_del_cobro_doble_y_la_historia",
        "_las_redes_de_lo_que_se_afirma_sin_respaldo",
        "_las_redes_de_las_fechas_el_plan_y_las_cuentas",
        "_las_redes_de_la_tarifa_y_la_dosis",
        "_la_devolucion_y_los_retoques_del_final",
    ),
    "_la_revision_de_las_citas": (
        "_la_revision_los_contratos_y_los_cups",
        "_los_cups_lo_corregido_y_las_cifras",
        "_la_ficha_el_contrato_y_los_frenos",
        "_la_tarifa_la_cuenta_y_la_pregunta",
        "_las_cifras_los_datos_y_la_norma_del_tema",
        "_las_normas_y_las_objeciones",
        "_la_factura_y_los_soportes",
        "_el_texto_fijo_y_el_auditor_de_la_eps",
        "_lo_inventado_y_la_cuenta_soat",
        "_los_valores_inventados_y_el_freno_soat",
        "_las_muletillas_la_eps_y_el_sello",
        "_si_falla_la_revision_de_las_citas",
        "_lo_que_devuelve_la_revision_de_las_citas",
    ),
    "_el_camino_de_la_ia": (
        "_el_codigo_principal_y_el_modo",
        "_la_tarifa_oficial_el_anexo_y_la_aseguradora",
        "_las_plantillas_y_los_ejemplos",
        "_el_cups_lo_facturado_y_las_clausulas",
        "_el_servicio_el_hecho_y_los_soportes",
        "_el_pedido_de_la_ia",
        "_la_etapa_procesal_y_las_citas_de_la_eps",
        "_varios_agentes_y_la_tarifa_pactada",
        "_el_homologador_y_lo_que_objeta_la_entidad",
        "_el_motivo_la_dificultad_y_el_modelo",
        "_el_dictamen_directo",
        "_la_llamada_a_la_ia",
        "_la_revision_del_escrito_de_la_ia",
        "_lo_que_devolvio_la_ia",
        "_la_ficha_del_contrato_y_la_tarifa",
        "_el_tope_las_normas_y_la_decision",
        "_las_primeras_limpiezas_del_argumento",
        "_las_ultimas_limpiezas_del_argumento",
        "_la_autocritica",
        "_el_contrato_ajeno_la_tarifa_y_la_cobertura",
        "_la_parcial_los_documentos_y_los_soportes",
    ),
    "_elegir_el_camino": (
        "_los_escritos_fijos_del_motor",
        "_la_ratificacion",
        "_lo_que_pidio_el_auditor_y_la_tarifa",
        "_la_plantilla_y_la_abstencion",
    ),
    "_escribir_el_escrito": ("_el_escrito_fijo",),
    "_despues_de_escribir": (
        "_las_marcas_la_tarifa_y_la_envoltura",
        "_un_dictamen_por_codigo",
    ),
}
#: Las que quedaron como coordinador (lo sabido en un dict).
COORDINADORES = ("_el_camino_de_la_ia", "_la_revision_de_las_citas")
#: De esas, las que tienen sus tramos dentro de un `try`: el tramo del `except` y el del
#: `return`.
CON_TRY = {
    "_la_revision_de_las_citas": (
        "_si_falla_la_revision_de_las_citas",
        "_lo_que_devuelve_la_revision_de_las_citas",
    ),
}
TODOS_LOS_TRAMOS = [t for tramos in TRAMOS.values() for t in tramos]
MANEJADORES = {m for m, _ in CON_TRY.values()}
COLAS = {c for _, c in CON_TRY.values()}
DE_UN_TRY = [
    t for etapa in CON_TRY for t in TRAMOS[etapa] if t not in MANEJADORES and t not in COLAS
]

_FUENTE = Path(glosa_service.__file__).read_text(encoding="utf-8")
_ARBOL = ast.parse(_FUENTE)
_METODOS = {
    n.name: n
    for n in next(
        c for c in _ARBOL.body if isinstance(c, ast.ClassDef) and c.name == "GlosaService"
    ).body
    if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
}
_DEL_MODULO = {
    n.targets[0].id: n.value
    for n in _ARBOL.body
    if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)
}


def _sin_await(nodo: ast.AST) -> ast.AST:
    return nodo.value if isinstance(nodo, ast.Await) else nodo


def _es_tramo(nodo: ast.AST) -> bool:
    return (
        isinstance(nodo, ast.Attribute)
        and isinstance(nodo.value, ast.Name)
        and nodo.value.id == "self"
        and nodo.attr in TODOS_LOS_TRAMOS
    )


def _llamadas(funcion: ast.AST) -> list[tuple[ast.stmt, str, str, ast.Call]]:
    """Las sentencias que corren un tramo, en orden: (sentencia, tramo, forma, llamada).

    Forma: «nombres» (x = self._tramo(data, a=a, …)), «tabla» (`_guardar(sabido,
    self._tramo(…))` o `return self._tramo(…)`) o «try» (`_con_lo_que_alcance(…)`).
    """
    encontradas = []
    for nodo in ast.walk(funcion):
        if isinstance(nodo, ast.Assign) and len(nodo.targets) == 1:
            valor = _sin_await(nodo.value)
            if isinstance(valor, ast.Call) and _es_tramo(valor.func):
                encontradas.append((nodo, valor.func.attr, "nombres", valor))
        elif isinstance(nodo, ast.Expr) and isinstance(_sin_await(nodo.value), ast.Call):
            valor = _sin_await(nodo.value)
            nombre = getattr(valor.func, "id", None)
            if nombre == "_guardar" and len(valor.args) == 2:
                llamada = _sin_await(valor.args[1])
                if isinstance(llamada, ast.Call) and _es_tramo(llamada.func):
                    encontradas.append((nodo, llamada.func.attr, "tabla", llamada))
            elif nombre == "_con_lo_que_alcance" and _es_tramo(valor.args[1]):
                encontradas.append((nodo, valor.args[1].attr, "try", valor))
        elif isinstance(nodo, ast.Return) and nodo.value is not None:
            valor = _sin_await(nodo.value)
            if isinstance(valor, ast.Call) and _es_tramo(valor.func):
                encontradas.append((nodo, valor.func.attr, "tabla", valor))
    return sorted(encontradas, key=lambda par: par[0].lineno)


def _llamada_a(tramo: str) -> tuple[str, ast.stmt, str, ast.Call]:
    for etapa, tramos in TRAMOS.items():
        if tramo in tramos:
            for sentencia, nombre, forma, llamada in _llamadas(_METODOS[etapa]):
                if nombre == tramo:
                    return etapa, sentencia, forma, llamada
    raise AssertionError(f"nadie llama a {tramo}")


def _pide(tramo: str) -> dict[str, str]:
    """Lo que pide el tramo: «nombre» (sin valor por defecto) o «centinela» (`_NO_EXISTE`).
    No cuenta la excepción que recibe el tramo del `except` (llega aparte)."""
    funcion = _METODOS[tramo]
    pide = {}
    for argumento, por_defecto in zip(funcion.args.kwonlyargs, funcion.args.kw_defaults):
        if por_defecto is None:
            pide[argumento.arg] = "nombre"
        else:
            assert ast.unparse(por_defecto) == "_NO_EXISTE", (tramo, argumento.arg)
            pide[argumento.arg] = "centinela"
    if tramo in MANEJADORES:
        etapa = next(e for e, (m, _) in CON_TRY.items() if m == tramo)
        manejador = next(t for t in ast.walk(_METODOS[etapa]) if isinstance(t, ast.Try)).handlers[0]
        assert pide.pop(manejador.name) == "nombre"
    return pide


def _tabla(nombre: str) -> dict[str, str]:
    """Una tabla `_ENTRADAS_DE_…` del módulo, como {nombre: modo}."""
    tabla = _DEL_MODULO[nombre]
    return {e.value: k.arg for k in tabla.keywords for e in k.value.elts}


def _tabla_de(forma: str, llamada: ast.Call) -> dict[str, str]:
    if forma == "try":
        return _tabla(llamada.args[3].id)
    (kw,) = [k for k in llamada.keywords if k.arg is None]
    assert ast.unparse(kw.value.args[0]) == "sabido"
    return _tabla(kw.value.args[1].id)


def _salidas(tramo: str) -> list[str]:
    for nodo in ast.walk(_METODOS[tramo]):
        if isinstance(nodo, ast.Name) and nodo.id.startswith("_SALIDAS_DE_"):
            return [e.value for e in _DEL_MODULO[nodo.id].elts]
    raise AssertionError(f"{tramo} no devuelve una tupla de salidas")


@pytest.mark.parametrize("etapa", list(TRAMOS))
def test_cada_etapa_llama_sus_tramos_en_orden_y_una_vez(etapa):
    llamados = [nombre for _, nombre, _, _ in _llamadas(_METODOS[etapa])]
    assert llamados == list(TRAMOS[etapa])


def test_ningun_tramo_se_llama_desde_otro_lado():
    for tramo in TODOS_LOS_TRAMOS:
        veces = _FUENTE.count(f"self.{tramo}(") + _FUENTE.count(f"self.{tramo},")
        assert veces == 1, tramo


@pytest.mark.parametrize("tramo", TODOS_LOS_TRAMOS)
def test_cada_tramo_recibe_lo_que_pide_con_su_mismo_nombre(tramo):
    etapa, _, forma, llamada = _llamada_a(tramo)
    pide = _pide(tramo)
    if forma == "try":
        assert [ast.unparse(a) for a in llamada.args[:3]] == ["sabido", f"self.{tramo}", "data"]
        assert [a.arg for a in _METODOS[tramo].args.args] == ["self", "data", "_lo_alcanzado"]
        assert _tabla_de(forma, llamada) == pide
        return
    assert [ast.unparse(a) for a in llamada.args] == ["data"]
    if etapa in COORDINADORES:
        assert _tabla_de(forma, llamada) == pide
        if tramo in MANEJADORES:
            nombres = [k.arg for k in llamada.keywords if k.arg is not None]
            assert len(nombres) == 1 and ast.unparse(llamada.keywords[0].value) == nombres[0]
        return
    pasa = {kw.arg: ast.unparse(kw.value) for kw in llamada.keywords}
    assert set(pasa) == set(pide), set(pasa) ^ set(pide)
    for nombre, modo in pide.items():
        if modo == "nombre":
            assert pasa[nombre] == nombre, (nombre, pasa[nombre])
        else:
            assert pasa[nombre] == f"locals().get('{nombre}', _NO_EXISTE)", (nombre, pasa[nombre])


@pytest.mark.parametrize("tramo", TODOS_LOS_TRAMOS)
def test_lo_que_llega_como_no_existe_el_tramo_lo_borra_al_empezar(tramo):
    centinelas = {n for n, modo in _pide(tramo).items() if modo == "centinela"}
    borrados = set()
    for sentencia in _METODOS[tramo].body:
        m = re.fullmatch(r"if (\w+) is _NO_EXISTE:\n    del \1", ast.unparse(sentencia))
        if m:
            borrados.add(m.group(1))
    assert borrados == centinelas


@pytest.mark.parametrize(
    "tramo", [t for t in TODOS_LOS_TRAMOS if t not in DE_UN_TRY and t not in COLAS]
)
def test_lo_que_devuelve_el_tramo_lo_toma_su_etapa(tramo):
    funcion = _METODOS[tramo]
    cola = funcion.body[-1]
    assert isinstance(cola, ast.Return) and isinstance(cola.value, ast.DictComp)
    assert ast.unparse(funcion.body[-2]) == "_lo_que_queda = locals()"
    etapa, sentencia, forma, _ = _llamada_a(tramo)
    if forma == "tabla":
        # `_guardar` guarda todo lo que vuelve, menos lo que no existe.
        assert isinstance(sentencia, ast.Expr) and ast.unparse(sentencia.value.args[0]) == "sabido"
        return
    variable = sentencia.targets[0].id
    toma = set(re.findall(rf"\b{variable}\['(\w+)'\]", ast.unparse(_METODOS[etapa])))
    assert set(_salidas(tramo)) == toma


@pytest.mark.parametrize("tramo", DE_UN_TRY)
def test_el_tramo_de_un_try_deja_lo_que_alcanzo_aunque_falle(tramo):
    cuerpo = [
        s
        for s in _METODOS[tramo].body
        if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))
        and not re.fullmatch(r"if (\w+) is _NO_EXISTE:\n    del \1", ast.unparse(s))
    ]
    assert len(cuerpo) == 1 and isinstance(cuerpo[0], ast.Try)
    envoltura = cuerpo[0]
    assert not envoltura.handlers and not envoltura.orelse
    assert [ast.unparse(s) for s in envoltura.finalbody][0] == "_lo_que_hay = locals()"
    assert ast.unparse(envoltura.finalbody[1]).startswith(
        "_lo_alcanzado.update({n: _lo_que_hay[n] for n in _SALIDAS_DE_"
    )


@pytest.mark.parametrize("etapa", list(CON_TRY))
def test_el_try_de_la_etapa_tiene_sus_tramos_y_su_except(etapa):
    funcion = _METODOS[etapa]
    (envoltura,) = [s for s in funcion.body if isinstance(s, ast.Try)]
    manejador, cola = CON_TRY[etapa]
    dentro = [
        n for s in envoltura.body for _, n, _, _ in _llamadas(ast.Module(body=[s], type_ignores=[]))
    ]
    assert dentro == [t for t in TRAMOS[etapa] if t not in (manejador, cola)]
    (h,) = envoltura.handlers
    assert [
        n for s in h.body for _, n, _, _ in _llamadas(ast.Module(body=[s], type_ignores=[]))
    ] == [manejador]
    assert isinstance(funcion.body[-1], ast.Return)
    assert _llamadas(ast.Module(body=[funcion.body[-1]], type_ignores=[]))[0][1] == cola


@pytest.mark.parametrize("etapa", COORDINADORES)
def test_el_coordinador_empieza_con_todo_lo_que_recibe(etapa):
    funcion = _METODOS[etapa]
    inicio = next(
        s.value.args[1]
        for s in funcion.body
        if isinstance(s, ast.Expr)
        and isinstance(s.value, ast.Call)
        and getattr(s.value.func, "id", None) == "_guardar"
        and isinstance(s.value.args[1], ast.Dict)
    )
    assert [k.value for k in inicio.keys] == [a.arg for a in funcion.args.kwonlyargs]
    assert all(ast.unparse(v) == k.value for k, v in zip(inicio.keys, inicio.values))


@pytest.mark.parametrize("etapa", COORDINADORES)
def test_en_el_coordinador_nadie_pide_por_nombre_lo_que_todavia_no_existe(etapa):
    funcion = _METODOS[etapa]
    # Existe siempre: lo que la etapa recibe por su nombre, y lo que un tramo crea en su primer
    # nivel (una asignación, un import o un def) o recibe por su nombre, y devuelve. Lo de un
    # `try` puede quedar a medias: para su `except` y su `return` solo cuenta lo que la etapa
    # recibió.
    recibido = {
        a.arg
        for a, d in zip(funcion.args.kwonlyargs, funcion.args.kw_defaults)
        if d is None or ast.unparse(d) != "_NO_EXISTE"
    }
    existe = set(recibido)
    for tramo in TRAMOS[etapa]:
        pide = _pide(tramo)
        por_nombre = {n for n, modo in pide.items() if modo == "nombre"}
        base = recibido if tramo in MANEJADORES or tramo in COLAS else existe
        assert por_nombre <= base, (tramo, sorted(por_nombre - base))
        if tramo in COLAS:
            continue
        metodo = _METODOS[tramo]
        cuerpo = metodo.body
        if tramo in DE_UN_TRY:
            cuerpo = next(s for s in metodo.body if isinstance(s, ast.Try)).body
        directos = set(por_nombre)
        for sentencia in cuerpo:
            objetivos = []
            if isinstance(sentencia, ast.Assign):
                objetivos = sentencia.targets
            elif isinstance(sentencia, (ast.AnnAssign, ast.AugAssign)):
                objetivos = [sentencia.target]
            elif isinstance(sentencia, (ast.Import, ast.ImportFrom)):
                directos |= {(a.asname or a.name).split(".")[0] for a in sentencia.names}
            elif isinstance(sentencia, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                directos.add(sentencia.name)
            for objetivo in objetivos:
                directos |= {x.id for x in ast.walk(objetivo) if isinstance(x, ast.Name)}
        existe |= set(_salidas(tramo)) & directos


# ── `_con_lo_que_alcance`, con tramos de prueba ─────────────────────────────────────────────


def _tramo_que_falla_a_la_mitad(data, _lo_alcanzado, *, a):
    try:
        x = a + 1
        raise RuntimeError("se cayó a la mitad")
        y = 3  # noqa: F841 — nunca llega
    finally:
        _lo_que_hay = locals()
        _lo_alcanzado.update({n: _lo_que_hay[n] for n in ("x", "y") if n in _lo_que_hay})


async def _tramo_async_completo(data, _lo_alcanzado, *, a, b=_NO_EXISTE):
    if b is _NO_EXISTE:
        del b
    try:
        x = a * 10
        y = "b llegó" if "b" in locals() else "b no existía"
    finally:
        _lo_que_hay = locals()
        _lo_alcanzado.update({n: _lo_que_hay[n] for n in ("x", "y") if n in _lo_que_hay})


async def test_lo_que_alcanzo_a_crear_queda_aunque_falle_y_el_error_sigue():
    sabido = {"a": 1}
    with pytest.raises(RuntimeError, match="a la mitad"):
        await _con_lo_que_alcance(
            sabido, _tramo_que_falla_a_la_mitad, None, _Entradas(nombre=("a",))
        )
    # `x` alcanzó a crearse y queda; `y` nunca se creó y no aparece.
    assert sabido == {"a": 1, "x": 2}


async def test_un_tramo_async_que_termina_deja_todo_y_lo_que_no_existe_sigue_sin_existir():
    sabido = {"a": 2}
    await _con_lo_que_alcance(
        sabido,
        _tramo_async_completo,
        None,
        _Entradas(nombre=("a",), centinela=("b",)),
    )
    assert sabido == {"a": 2, "x": 20, "y": "b no existía"}


async def test_si_falta_algo_que_se_pide_por_nombre_revienta_como_antes_sin_guardar_nada():
    sabido: dict = {}
    with pytest.raises(UnboundLocalError, match="cannot access local variable 'a'"):
        await _con_lo_que_alcance(
            sabido, _tramo_que_falla_a_la_mitad, None, _Entradas(nombre=("a",))
        )
    assert sabido == {}
