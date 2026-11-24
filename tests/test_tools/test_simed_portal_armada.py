"""El robot del SIMED también sube al portal de la Armada (24-11-2026).

CASO REAL. Yesid pidió subir la nota 277775 del Hospital Naval de Cartagena
(acta 920) a armada.tool.com.co. Es el mismo programa del SIMED, de AUDITOOL:
las dos páginas de entrada eran iguales campo por campo (vUSERNAME,
vUSERPASSWORD, BTNENTER, compiladas el mismo 14-10-2026), y las dos pantallas
del robot existían con el mismo nombre en los dos portales.

Lo que se cuida acá:
- `--portal armada` lleva el robot a la Armada: la entrada y las dos pantallas;
- la Armada usa sus propias variables (ARMADA_USER, ARMADA_PASSWORD) y, si no
  están, pregunta al arrancar, sin guardar nada;
- el SIMED sigue igual, con la clave solo en sus variables (DS-17).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import cargar_soportes_simed as css  # noqa: E402

SIMED = "https://auditool25.tool.com.co"
ARMADA = "https://armada.tool.com.co"


@pytest.fixture(autouse=True)
def _vuelve_al_simed():
    yield
    css.usar_portal("simed")


class _Ventana:
    """Un sys.stdin de una ventana de PowerShell."""

    def isatty(self) -> bool:
        return True


def _sin_variables(monkeypatch, *nombres: str) -> None:
    for n in nombres:
        monkeypatch.delenv(n, raising=False)


def test_por_defecto_es_el_simed_de_siempre():
    assert css.PORTAL_LOGIN == f"{SIMED}/gamexamplelogin.aspx"
    assert css.PANTALLAS["conciliadas"]["url"] == f"{SIMED}/glosasfacturaconww.aspx"
    assert css.PANTALLAS["rta-glosa"]["url"] == f"{SIMED}/glosasfacturaww.aspx"


def test_con_armada_va_al_portal_de_la_armada_y_vuelve():
    css.usar_portal("armada")
    assert css.PORTAL_LOGIN == f"{ARMADA}/gamexamplelogin.aspx"
    assert css.PANTALLAS["conciliadas"]["url"] == f"{ARMADA}/glosasfacturaconww.aspx"
    assert css.PANTALLAS["rta-glosa"]["url"] == f"{ARMADA}/glosasfacturaww.aspx"
    css.usar_portal("simed")
    assert css.PORTAL_LOGIN == f"{SIMED}/gamexamplelogin.aspx"
    assert css.PANTALLAS["conciliadas"]["url"] == f"{SIMED}/glosasfacturaconww.aspx"


def test_el_login_y_la_pantalla_son_los_del_portal_escogido():
    class _Parar(Exception):
        pass

    class _Pagina:
        def __init__(self):
            self.urls: list[str] = []

        def goto(self, url, **_k):
            self.urls.append(url)
            raise _Parar

    css.usar_portal("armada")
    pagina = _Pagina()
    with pytest.raises(_Parar):
        css.login(pagina, "usuario-de-prueba", "clave-de-prueba")
    with pytest.raises(_Parar):
        css.ir_a_pantalla(pagina, "conciliadas")
    assert pagina.urls == [f"{ARMADA}/gamexamplelogin.aspx", f"{ARMADA}/glosasfacturaconww.aspx"]


class TestClaves:
    def test_la_armada_usa_sus_variables_y_no_las_del_simed(self, monkeypatch):
        monkeypatch.setenv("SIMED_USER", "del-simed")
        monkeypatch.setenv("SIMED_PASSWORD", "clave-del-simed")
        monkeypatch.setenv("ARMADA_USER", "de-la-armada")
        monkeypatch.setenv("ARMADA_PASSWORD", "clave-de-la-armada")
        assert css.cargar_credenciales("armada") == ("de-la-armada", "clave-de-la-armada")
        assert css.cargar_credenciales("simed") == ("del-simed", "clave-del-simed")
        assert css.cargar_credenciales() == ("del-simed", "clave-del-simed")

    def test_sin_variables_la_armada_pregunta_en_la_ventana(self, monkeypatch, capsys):
        _sin_variables(monkeypatch, "ARMADA_USER", "ARMADA_PASSWORD")
        monkeypatch.setattr(css.sys, "stdin", _Ventana())
        monkeypatch.setattr("builtins.input", lambda _: " usuario-de-prueba ")
        monkeypatch.setattr(css.getpass, "getpass", lambda _: "clave-de-prueba")
        assert css.cargar_credenciales("armada") == ("usuario-de-prueba", "clave-de-prueba")
        salida = capsys.readouterr().out
        assert "portal ARMADA" in salida
        assert "no se guarda en ningún archivo" in salida

    def test_sin_variables_ni_ventana_dice_que_poner_sin_el_usuario(self, monkeypatch, capsys):
        _sin_variables(monkeypatch, "ARMADA_USER", "ARMADA_PASSWORD")
        with pytest.raises(SystemExit) as fin:
            css.cargar_credenciales("armada")
        assert fin.value.code == 2
        err = capsys.readouterr().err
        assert "setx ARMADA_USER <usuario>" in err
        assert "setx ARMADA_PASSWORD <tu_password>" in err

    def test_cortar_la_pregunta_no_deja_entrar_sin_clave(self, monkeypatch):
        _sin_variables(monkeypatch, "ARMADA_USER", "ARMADA_PASSWORD")
        monkeypatch.setattr("builtins.input", lambda _: "usuario-de-prueba")

        def cortar(_):
            raise KeyboardInterrupt

        monkeypatch.setattr(css.getpass, "getpass", cortar)
        with pytest.raises(SystemExit) as fin:
            css.cargar_credenciales("armada", preguntar=True)
        assert fin.value.code == 2

    def test_el_simed_nunca_pregunta(self, monkeypatch, capsys):
        """DS-17: la clave del SIMED va solo en las variables."""
        _sin_variables(monkeypatch, "SIMED_USER", "SIMED_PASSWORD")
        monkeypatch.setattr(css.sys, "stdin", _Ventana())
        monkeypatch.setattr("builtins.input", lambda _: pytest.fail("no debía preguntar"))
        monkeypatch.setattr(css.getpass, "getpass", lambda _: pytest.fail("no debía preguntar"))
        with pytest.raises(SystemExit) as fin:
            css.cargar_credenciales("simed")
        assert fin.value.code == 2
        err = capsys.readouterr().err
        assert "setx SIMED_USER 900006037" in err
        assert "setx SIMED_PASSWORD <tu_password>" in err


def test_main_con_portal_armada_llega_hasta_buscar_las_carpetas(monkeypatch, tmp_path):
    """--portal armada apunta el robot y toma las claves de la Armada. Sin
    carpetas para el --solo, para antes de abrir el navegador."""
    monkeypatch.setenv("ARMADA_USER", "usuario-de-prueba")
    monkeypatch.setenv("ARMADA_PASSWORD", "clave-de-prueba")
    monkeypatch.setattr(css, "sync_playwright", object())
    pedidas: list[str] = []
    original = css.cargar_credenciales

    def contar(portal="simed", preguntar=None):
        pedidas.append(portal)
        return original(portal, preguntar)

    monkeypatch.setattr(css, "cargar_credenciales", contar)
    argv = ["cargar_soportes_simed.py", "--portal", "armada", "--destino", str(tmp_path)]
    monkeypatch.setattr(
        sys, "argv", [*argv, "--solo", "338135", "--reporte", str(tmp_path / "r.csv")]
    )
    assert css.main() == 1
    assert pedidas == ["armada"]
    assert css.PORTAL_LOGIN == f"{ARMADA}/gamexamplelogin.aspx"


def test_el_portal_que_no_existe_no_se_acepta(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(
        sys, "argv", ["x", "--portal", "otro", "--destino", str(tmp_path), "--solo", "1"]
    )
    with pytest.raises(SystemExit) as fin:
        css.main()
    assert fin.value.code == 2
    assert "invalid choice: 'otro'" in capsys.readouterr().err
