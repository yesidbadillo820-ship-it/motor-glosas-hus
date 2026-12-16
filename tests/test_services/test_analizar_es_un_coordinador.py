"""Fase 2 de la auditoría, etapa 14 (10-12-2026): `analizar` es un coordinador.

La auditoría del 07-12-2026 (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 5) pidió
partir `GlosaService.analizar` sin cambiar lo que hace, hasta dejarla «como un coordinador de
menos de 300 líneas». Las etapas 1 a 13 mudaron sus reglas, tal cual, a una función por
etapa. La 14 dejó en `analizar` solo el orden: lo que se va sabiendo vive en un dict
(`sabido`), cada etapa toma de ahí lo que declara en `_ENTRADAS_DE_LA_ETAPA_N` y deja ahí lo
que crea.

Estas pruebas cuidan las tres cosas de las que depende que eso no cambie nada:

- que `analizar` siga siendo corta;
- que cada etapa reciba exactamente lo que pide, y nunca algo que todavía no existe;
- que las tres ayudas (`_tomar`, `_guardar` y `_guardar_campos`) se porten como se portaba
  `analizar` con sus variables. Eso incluye lo que un camino no crea: antes esa variable no
  existía, y ahora no entra en `sabido`.
"""

from __future__ import annotations

import ast
import dataclasses
import inspect
import textwrap

import pytest

from app.services import glosa_service as gs
from app.services.glosa_service import GlosaService


def _arbol_de_analizar() -> ast.AsyncFunctionDef:
    arbol = ast.parse(textwrap.dedent(inspect.getsource(GlosaService.analizar)))
    return arbol.body[0]


def _llamadas_del_coordinador() -> list[tuple[str, str, str | None]]:
    """(método de la etapa, su tabla de entradas, su tabla de campos o None), en orden."""
    llamadas = []
    for st in _arbol_de_analizar().body:
        for nodo in ast.walk(st):
            if (
                isinstance(nodo, ast.Call)
                and isinstance(nodo.func, ast.Attribute)
                and getattr(nodo.func.value, "id", None) == "self"
            ):
                tomar = nodo.keywords[0].value
                assert tomar.func.id == "_tomar"
                campos = None
                if isinstance(st, ast.Expr) and st.value.func.id == "_guardar_campos":
                    campos = st.value.args[2].id
                llamadas.append((nodo.func.attr, tomar.args[1].id, campos))
    return llamadas


def _parametros(metodo: str) -> set[str]:
    firma = inspect.signature(getattr(GlosaService, metodo))
    return {n for n in firma.parameters if n not in ("self", "data")}


def _entradas(tabla: str) -> gs._Entradas:
    return getattr(gs, tabla)


class TestAnalizarEsCorta:
    def test_tiene_menos_de_300_renglones(self):
        """La meta de la auditoría (sección 5, Fase 2). Tenía 9.327."""
        nodo = _arbol_de_analizar()
        renglones = nodo.end_lineno - nodo.lineno + 1
        assert renglones < 300, f"`analizar` volvió a crecer: {renglones} renglones"

    def test_no_tiene_reglas_solo_el_orden(self):
        """Ni un `if`, ni un `for`, ni un `try`: las reglas viven en las etapas."""
        prohibidos = (ast.If, ast.For, ast.While, ast.Try, ast.With, ast.Match)
        hallados = [
            type(n).__name__ for n in ast.walk(_arbol_de_analizar()) if isinstance(n, prohibidos)
        ]
        assert not hallados, f"`analizar` volvió a tener reglas: {hallados}"

    def test_llama_las_doce_etapas_en_su_orden(self):
        assert [m for m, _, _ in _llamadas_del_coordinador()] == [
            "_leer_la_entrada",
            "_preparar_tarifa_y_fechas",
            "_la_entidad_y_los_codigos",
            "_contar_los_dias",
            "_lo_que_se_sabe_de_la_glosa",
            "_elegir_el_camino",
            "_escribir_el_escrito",
            "_despues_de_escribir",
            "_la_revision_de_las_citas",
            "_la_confianza_y_el_piloto",
            "_las_redes_del_final",
            "_armar_el_resultado",
        ]


def _es_coordinadora(metodo: str) -> bool:
    """La etapa que quedó como coordinador de sus tramos (Fase 2b): empieza guardando en lo
    sabido todos sus parámetros (`_guardar(sabido, {...})`)."""
    arbol = ast.parse(textwrap.dedent(inspect.getsource(getattr(GlosaService, metodo))))
    funcion = arbol.body[0]
    for st in funcion.body:
        if (
            isinstance(st, ast.Expr)
            and isinstance(st.value, ast.Call)
            and getattr(st.value.func, "id", None) == "_guardar"
            and isinstance(st.value.args[1], ast.Dict)
        ):
            claves = [k.value for k in st.value.args[1].keys]
            assert claves == [a.arg for a in funcion.args.kwonlyargs], metodo
            return True
    return False


def _centinelas_de_la_firma(metodo: str) -> set[str]:
    funcion = ast.parse(textwrap.dedent(inspect.getsource(getattr(GlosaService, metodo)))).body[0]
    return {
        a.arg
        for a, d in zip(funcion.args.kwonlyargs, funcion.args.kw_defaults)
        if d is not None and ast.unparse(d) == "_NO_EXISTE"
    }


class TestCadaEtapaRecibeLoQuePide:
    @pytest.mark.parametrize("metodo,tabla", [(m, t) for m, t, _ in _llamadas_del_coordinador()])
    def test_su_tabla_de_entradas_es_su_firma(self, metodo, tabla):
        """Ni le falta nada (reventaría) ni le sobra (no se lo podría pasar)."""
        e = _entradas(tabla)
        declarados = list(e.nombre) + list(e.si_existe) + list(e.centinela)
        assert len(declarados) == len(set(declarados)), f"{tabla} repite un nombre"
        assert set(declarados) == _parametros(metodo)

    @pytest.mark.parametrize("metodo,tabla", [(m, t) for m, t, _ in _llamadas_del_coordinador()])
    def test_lo_que_llega_como_centinela_la_etapa_lo_borra(self, metodo, tabla):
        """Lo que llega como `_NO_EXISTE` se borra antes de empezar (`if n is _NO_EXISTE: del
        n`): así, leerlo falla igual que cuando la variable no existía."""
        if _es_coordinadora(metodo):
            # Fase 2b: la etapa es a su vez coordinador. Lo que llega como `_NO_EXISTE` no se
            # guarda en lo sabido (`_guardar`), y cada tramo lo borra al empezar.
            assert set(_entradas(tabla).centinela) == _centinelas_de_la_firma(metodo), metodo
            return
        fuente = inspect.getsource(getattr(GlosaService, metodo))
        for n in _entradas(tabla).centinela:
            assert f"if {n} is _NO_EXISTE:\n            del {n}" in fuente, (metodo, n)

    @pytest.mark.parametrize("metodo,tabla", [(m, t) for m, t, _ in _llamadas_del_coordinador()])
    def test_lo_que_la_etapa_borra_le_llega_como_centinela(self, metodo, tabla):
        """Y al revés: lo que la etapa borra cuando llega como `_NO_EXISTE` tiene que
        llegarle así. Si le llegara None, no lo borraría y lo leería como si existiera."""
        if _es_coordinadora(metodo):
            assert set(_entradas(tabla).centinela) == _centinelas_de_la_firma(metodo), metodo
            return
        arbol = ast.parse(textwrap.dedent(inspect.getsource(getattr(GlosaService, metodo))))
        borrados = {
            st.test.left.id
            for st in arbol.body[0].body
            if isinstance(st, ast.If)
            and isinstance(st.test, ast.Compare)
            and isinstance(st.test.left, ast.Name)
            and isinstance(st.test.ops[0], ast.Is)
            and getattr(st.test.comparators[0], "id", None) == "_NO_EXISTE"
        }
        assert borrados == set(_entradas(tabla).centinela), metodo

    def test_nadie_pide_por_nombre_lo_que_todavia_no_existe(self):
        """Lo que una etapa pide «por nombre» ya lo dejó en `sabido` un parámetro de
        `analizar` o una etapa anterior."""
        existe = set(_parametros("analizar")) | {"data"}
        for metodo, tabla, campos in _llamadas_del_coordinador():
            faltan = set(_entradas(tabla).nombre) - existe
            assert not faltan, f"{metodo} pide {sorted(faltan)} antes de que exista"
            if campos:
                existe |= {nombre for _, nombre in getattr(gs, campos)}
            elif metodo != "_armar_el_resultado":
                numero = tabla.rsplit("_", 1)[1]
                existe |= set(getattr(gs, f"_SALIDAS_DE_LA_ETAPA_{numero}"))

    @pytest.mark.parametrize(
        "campos,clase",
        [
            ("_CAMPOS_DE_LA_ETAPA_1", gs._LaEntrada),
            ("_CAMPOS_DE_LA_ETAPA_2", gs._TarifaYFechas),
            ("_CAMPOS_DE_LA_ETAPA_3", gs._LosDias),
            ("_CAMPOS_DE_LA_ETAPA_4", gs._LaEntidadYLosCodigos),
            ("_CAMPOS_DE_LA_ETAPA_6", gs._LasRedesDelFinal),
            ("_CAMPOS_DE_LA_ETAPA_7", gs._LaRevisionDeLasCitas),
        ],
    )
    def test_cada_campo_que_vuelve_se_guarda(self, campos, clase):
        tabla = getattr(gs, campos)
        # En el orden en que `analizar` los leía, que no siempre es el de la clase.
        assert sorted(c for c, _ in tabla) == sorted(f.name for f in dataclasses.fields(clase))
        assert len({n for _, n in tabla}) == len(tabla)


class TestLasAyudas:
    def test_tomar_por_nombre_lo_que_no_existe_revienta_como_antes(self):
        e = gs._Entradas(nombre=("x",))
        with pytest.raises(UnboundLocalError, match="cannot access local variable 'x'"):
            gs._tomar({}, e)

    def test_tomar_si_existe_da_none_cuando_no_existe(self):
        e = gs._Entradas(si_existe=("x", "y"))
        assert gs._tomar({"y": 3}, e) == {"x": None, "y": 3}

    def test_tomar_centinela_da_no_existe_cuando_no_existe(self):
        e = gs._Entradas(centinela=("x", "y"))
        argumentos = gs._tomar({"y": 0}, e)
        assert argumentos["x"] is gs._NO_EXISTE
        assert argumentos["y"] == 0

    def test_tomar_pasa_el_mismo_objeto(self):
        """Una lista que la etapa agranda es la misma que sigue en `sabido`."""
        lista: list = []
        assert gs._tomar({"x": lista}, gs._Entradas(nombre=("x",)))["x"] is lista

    def test_guardar_no_guarda_lo_que_no_existe_y_deja_lo_de_antes(self):
        sabido = {"tipo_glosa": "TA_TARIFA", "otro": 1}
        gs._guardar(sabido, {"tipo_glosa": gs._NO_EXISTE, "nuevo": None, "otro": 2})
        assert sabido == {"tipo_glosa": "TA_TARIFA", "nuevo": None, "otro": 2}

    def test_guardar_campos_usa_el_nombre_de_analizar(self):
        @dataclasses.dataclass(frozen=True)
        class _R:
            revisiones_fallidas: list
            few_shots: list

        sabido: dict = {}
        r = _R(revisiones_fallidas=["a"], few_shots=[])
        gs._guardar_campos(
            sabido, r, (("revisiones_fallidas", "_revisiones_fallidas"), ("few_shots", "few_shots"))
        )
        assert sabido == {"_revisiones_fallidas": ["a"], "few_shots": []}
        assert sabido["_revisiones_fallidas"] is r.revisiones_fallidas
