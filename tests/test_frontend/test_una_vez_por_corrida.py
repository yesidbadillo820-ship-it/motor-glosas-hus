"""El navegador de las pruebas corre una sola vez por corrida (14-12-2026).

Lo que se prueba aquí es el mecanismo de `una_vez_por_corrida.py`, con
trabajadores de mentiras (hilos y un proceso aparte), sin navegador:

- cuatro trabajadores a la vez: el navegador corre una vez y los cuatro reciben
  lo mismo;
- si el que corrió se saltó la prueba o falló, los demás se saltan o fallan con
  el mismo motivo, sin volver a correrlo;
- si el trabajador se muere con el candado tomado, el siguiente lo corre;
- la fixture decorada solo pide `request`: el motor se pide al correr, y solo
  en el trabajador que corre el navegador.

Y una guarda: toda fixture de `tests/test_frontend` que corre un guion con
`_guion_en_el_navegador` lleva el decorador, salvo las de la lista
`SE_QUEDAN_EN_SU_TRABAJADOR`, que dicen por qué.

Que de verdad quede un solo guion por corrida se comprobó con la batería
repartida (`-n 4`), contando los guiones que quedan en la carpeta temporal. Los
números están en la bitácora del 14-12-2026.
"""

from __future__ import annotations

import ast
import inspect
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from una_vez_por_corrida import compartido, una_vez_por_corrida

AQUI = Path(__file__).resolve().parent

# Fixtures que corren el navegador y NO se reparten: sus pruebas revisan lo que
# el navegador dejó en el motor o en el buzón de mentiras de ese trabajador.
SE_QUEDAN_EN_SU_TRABAJADOR = {
    "test_el_correo_de_varias_facturas.py::salida": (
        "las pruebas leen los correos que llegaron al buzón de mentiras de ese trabajador"
    ),
    "test_el_motor_envia_el_correo.py::salida": (
        "las pruebas leen el buzón de mentiras y la carpeta del GI que dejó el motor"
    ),
    "test_marcar_radicada_por_correo.py::salida": (
        "las pruebas leen la carpeta del GI que dejó el motor de ese trabajador"
    ),
    "test_preparar_paquete_en_la_pantalla.py::pantalla": (
        "las pruebas abren los paquetes que el motor de ese trabajador armó en su carpeta"
    ),
}


def _en_hilos(nombres: list[str], funcion) -> dict:
    """Corre `funcion(nombre)` en un hilo por nombre y devuelve lo de cada uno."""
    resultados: dict = {}

    def uno(nombre: str) -> None:
        try:
            resultados[nombre] = funcion(nombre)
        except BaseException as e:  # se guarda para mirarlo en la prueba
            resultados[nombre] = e

    hilos = [threading.Thread(target=uno, args=(n,), daemon=True) for n in nombres]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join(timeout=60)
    assert not any(h.is_alive() for h in hilos), "un trabajador se quedó esperando"
    return resultados


# ─── El candado y el JSON compartido ───────────────────────────────────────


def test_cuatro_trabajadores_a_la_vez_y_el_navegador_corre_una_vez(tmp_path):
    corridas: list[str] = []

    def navegador() -> dict:
        corridas.append("corrió")
        time.sleep(0.5)  # los otros tres llegan mientras este corre
        return {"escenarios": 9, "corridas": len(corridas)}

    resultados = _en_hilos(
        ["gw0", "gw1", "gw2", "gw3"],
        lambda quien: compartido(tmp_path, "m.py::trabajo", quien, navegador),
    )
    assert corridas == ["corrió"]
    assert resultados == {q: {"escenarios": 9, "corridas": 1} for q in ("gw0", "gw1", "gw2", "gw3")}


def test_cada_fixture_tiene_su_propio_resultado(tmp_path):
    a = compartido(tmp_path, "m.py::en_el_navegador", "gw0", lambda: {"guion": "recarga.js"})
    b = compartido(tmp_path, "m.py::trabajo", "gw1", lambda: {"guion": "trabajo.js"})
    assert (a, b) == ({"guion": "recarga.js"}, {"guion": "trabajo.js"})


def test_el_que_corrio_recibe_lo_mismo_que_los_demas(tmp_path):
    """Una tupla llega como lista a los que leen el JSON: al que corrió, también."""
    primero = compartido(tmp_path, "m.py::trabajo", "gw0", lambda: {"caja": (0, 390)})
    segundo = compartido(tmp_path, "m.py::trabajo", "gw1", lambda: pytest.fail("corrió dos veces"))
    assert primero == segundo == {"caja": [0, 390]}


def test_si_el_primero_se_salta_la_prueba_los_demas_tambien(tmp_path):
    def sin_node() -> dict:
        pytest.skip("no hay node con Playwright en este equipo")

    with pytest.raises(pytest.skip.Exception, match="no hay node con Playwright"):
        compartido(tmp_path, "m.py::trabajo", "gw0", sin_node)
    with pytest.raises(pytest.skip.Exception, match="no hay node con Playwright"):
        compartido(tmp_path, "m.py::trabajo", "gw1", lambda: pytest.fail("corrió dos veces"))


def test_si_el_primero_falla_los_demas_dicen_donde_y_por_que(tmp_path):
    def se_cae() -> dict:
        raise RuntimeError("Target crashed")

    with pytest.raises(RuntimeError, match="Target crashed"):
        compartido(tmp_path, "m.py::trabajo", "gw2", se_cae)
    with pytest.raises(
        pytest.fail.Exception,
        match=r"trabajador gw2, para todos, y falló: RuntimeError: Target crashed",
    ):
        compartido(tmp_path, "m.py::trabajo", "gw0", lambda: pytest.fail("corrió dos veces"))


def test_lo_que_no_cabe_en_un_json_falla_y_dice_por_que(tmp_path):
    with pytest.raises(TypeError, match="not JSON serializable"):
        compartido(tmp_path, "m.py::trabajo", "gw0", lambda: {"motor": object()})
    with pytest.raises(pytest.fail.Exception, match="TypeError"):
        compartido(tmp_path, "m.py::trabajo", "gw1", lambda: pytest.fail("corrió dos veces"))


@pytest.mark.skipif(os.name == "nt", reason="se mata el proceso con SIGKILL, que es de Linux")
def test_si_el_trabajador_se_muere_con_el_candado_el_siguiente_corre(tmp_path):
    """Como un trabajador que el sistema mata por falta de memoria a la mitad."""
    codigo = (
        "import sys, time\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "from pathlib import Path\n"
        "from una_vez_por_corrida import compartido\n"
        "def navegador():\n"
        "    print('corriendo', flush=True)\n"
        "    time.sleep(120)\n"
        "    return {'no': 'llega'}\n"
        "compartido(Path(sys.argv[2]), 'm.py::trabajo', 'gw0', navegador)\n"
    )
    proceso = subprocess.Popen(
        [sys.executable, "-c", codigo, str(AQUI), str(tmp_path)],
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        assert proceso.stdout.readline().strip() == "corriendo"
    finally:
        proceso.kill()
        proceso.wait(timeout=30)
        proceso.stdout.close()
    resultados = _en_hilos(
        ["gw1"], lambda quien: compartido(tmp_path, "m.py::trabajo", quien, lambda: {"ok": 1})
    )
    assert resultados == {"gw1": {"ok": 1}}


# ─── El decorador ──────────────────────────────────────────────────────────


def test_la_fixture_decorada_solo_pide_request():
    """Si pidiera el motor de entrada, cada trabajador lo arrancaría igual."""

    @una_vez_por_corrida
    def salida(motor_de_prueba):
        """Lo que corre el navegador."""
        return {}

    assert list(inspect.signature(salida).parameters) == ["request"]
    assert (salida.__name__, salida.__doc__) == ("salida", "Lo que corre el navegador.")


def test_sin_xdist_pide_lo_que_necesita_al_correr_y_pasa_por_el_json(monkeypatch):
    monkeypatch.delenv("PYTEST_XDIST_WORKER", raising=False)
    pedidas: list[str] = []

    class Pedido:
        def getfixturevalue(self, nombre: str):
            pedidas.append(nombre)
            return {"motor_de_prueba": {"base": "http://127.0.0.1:1"}}[nombre]

    @una_vez_por_corrida
    def salida(motor_de_prueba):
        return {"base": motor_de_prueba["base"], "caja": (0, 390)}

    assert pedidas == []
    assert salida(Pedido()) == {"base": "http://127.0.0.1:1", "caja": [0, 390]}
    assert pedidas == ["motor_de_prueba"]


def test_una_fixture_con_yield_no_se_puede_repartir():
    with pytest.raises(TypeError, match="yield"):

        @una_vez_por_corrida
        def motor():
            yield {"base": "http://127.0.0.1:1"}


_CORRIDAS_DE_LA_FIXTURE: list[str] = []


@pytest.fixture(scope="module")
@una_vez_por_corrida
def resultado_de_la_corrida(tmp_path_factory):
    _CORRIDAS_DE_LA_FIXTURE.append("corrió")
    return {"de": "la fixture", "basetemp": tmp_path_factory.getbasetemp().name}


def test_en_la_bateria_repartida_queda_en_la_carpeta_de_la_corrida(
    resultado_de_la_corrida, tmp_path_factory
):
    assert resultado_de_la_corrida["de"] == "la fixture"
    if not os.environ.get("PYTEST_XDIST_WORKER"):
        assert _CORRIDAS_DE_LA_FIXTURE == ["corrió"]
        return
    # Repartida: queda en la carpeta que comparten los trabajadores de esta
    # corrida (no en la de este trabajador), con el módulo y la fixture.
    carpeta = tmp_path_factory.getbasetemp().parent
    guardados = [json.loads(p.read_text(encoding="utf-8")) for p in carpeta.glob("una_vez_*.json")]
    nuestro = [
        g
        for g in guardados
        if g.get("clave", "").endswith("test_una_vez_por_corrida.py::resultado_de_la_corrida")
    ]
    assert len(nuestro) == 1, guardados
    assert nuestro[0]["datos"] == resultado_de_la_corrida


# ─── La guarda: las fixtures del navegador llevan el decorador ─────────────


def _fixtures_que_corren_el_navegador() -> dict[str, bool]:
    """«archivo::fixture» → si lleva @una_vez_por_corrida."""
    encontradas: dict[str, bool] = {}
    for ruta in sorted(AQUI.glob("test_*.py")):
        arbol = ast.parse(ruta.read_text(encoding="utf-8"))
        for nodo in arbol.body:
            if not isinstance(nodo, ast.FunctionDef):
                continue
            decoradores = [ast.unparse(d) for d in nodo.decorator_list]
            if not any("fixture" in d for d in decoradores):
                continue
            llama = any(
                isinstance(n, ast.Call) and ast.unparse(n.func) == "_guion_en_el_navegador"
                for n in ast.walk(nodo)
            )
            if llama:
                encontradas[f"{ruta.name}::{nodo.name}"] = "una_vez_por_corrida" in decoradores
    return encontradas


def test_las_fixtures_del_navegador_corren_una_vez_por_corrida():
    encontradas = _fixtures_que_corren_el_navegador()
    assert len(encontradas) >= 20, encontradas  # que la guarda sí las esté viendo
    sin_decorador = sorted(
        f for f, lleva in encontradas.items() if not lleva and f not in SE_QUEDAN_EN_SU_TRABAJADOR
    )
    assert not sin_decorador, (
        "Estas fixtures corren el navegador una vez por trabajador. Póngales "
        "@una_vez_por_corrida debajo de @pytest.fixture (tests/test_frontend/"
        "una_vez_por_corrida.py dice por qué), o, si sus pruebas revisan lo que el "
        "navegador dejó en el motor de ese trabajador, anótelas en "
        f"SE_QUEDAN_EN_SU_TRABAJADOR con el porqué: {sin_decorador}"
    )


def test_la_lista_de_las_que_se_quedan_no_esta_vieja():
    encontradas = _fixtures_que_corren_el_navegador()
    viejas = sorted(f for f in SE_QUEDAN_EN_SU_TRABAJADOR if encontradas.get(f) is not False)
    assert not viejas, f"Ya no existen o ya llevan el decorador; sáquelas de la lista: {viejas}"
