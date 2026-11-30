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

    def test_si_solo_falta_el_usuario_lo_dice_y_usa_la_clave_guardada(self, monkeypatch, capsys):
        """26-11-2026: la clave estaba guardada y faltaba el usuario, y el aviso
        decía «No encontré guardados el usuario y la clave»."""
        _sin_variables(monkeypatch, "ARMADA_USER")
        monkeypatch.setenv("ARMADA_PASSWORD", "clave-guardada")
        monkeypatch.setattr(css.sys, "stdin", _Ventana())
        monkeypatch.setattr("builtins.input", lambda _: "usuario-de-prueba")
        monkeypatch.setattr(css.getpass, "getpass", lambda _: pytest.fail("no debía pedirla"))
        assert css.cargar_credenciales("armada") == ("usuario-de-prueba", "clave-guardada")
        salida = capsys.readouterr().out
        assert "No encontré guardado el usuario del portal ARMADA" in salida
        assert "La clave sí está guardada" in salida
        assert "el usuario y la clave" not in salida

    def test_si_solo_falta_la_clave_lo_dice_y_usa_el_usuario_guardado(self, monkeypatch, capsys):
        _sin_variables(monkeypatch, "ARMADA_PASSWORD")
        monkeypatch.setenv("ARMADA_USER", "usuario-guardado")
        monkeypatch.setattr(css.sys, "stdin", _Ventana())
        monkeypatch.setattr("builtins.input", lambda _: pytest.fail("no debía pedirlo"))
        monkeypatch.setattr(css.getpass, "getpass", lambda _: "clave-de-prueba")
        assert css.cargar_credenciales("armada") == ("usuario-guardado", "clave-de-prueba")
        salida = capsys.readouterr().out
        assert "No encontré guardada la clave del portal ARMADA" in salida
        assert "El usuario sí está guardado" in salida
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


# ── La entrada al portal (24-11-2026, el piloto de la nota 277775) ──────────
# El portal de la Armada no había entrado a los 3 segundos del Enter, y el
# robot se rindió. Lo que hacía después tampoco podía entrar: buscaba un
# <button> «Ingresar» (es un <input type="button" id="BTNENTER">) y enviaba el
# formulario por JS, sin el evento de GeneXus. Paró con un error largo de
# Python. Yesid entró a mano con la misma clave y salió el menú con «Procesos».


# El botón «Ingresar» tal como viene en las dos páginas de entrada, la del SIMED
# y la de la Armada (24-11-2026). Es un <input>, no un <button>.
_BOTON_INGRESAR = (
    '<input type="button" data-gx-button name="BTNENTER" id="BTNENTER" '
    'value="Ingresar" title="Confirmar" class="Button"  data-gx-evt="5"/>'
)


def test_ingresar_es_el_boton_de_la_pagina_de_entrada():
    assert css.SEL_INGRESAR.startswith("#")
    assert f'id="{css.SEL_INGRESAR[1:]}"' in _BOTON_INGRESAR


class _Elemento:
    def __init__(self, pagina, sel):
        self.p, self.sel = pagina, sel

    @property
    def first(self):
        return self

    def click(self, **_k):
        self.p.clics.append(self.sel)
        # Solo entra el botón de verdad de la página (ver _BOTON_INGRESAR).
        if "BTNENTER" in self.sel and self.p.ingresar_entra:
            self.p.entra_en(0)

    def fill(self, *_a, **_k):
        pass

    def type(self, *_a, **_k):
        pass

    def press(self, tecla, **_k):
        if tecla == "Enter" and self.p.enter_tarda_ms is not None:
            self.p.entra_en(self.p.enter_tarda_ms)

    def all_inner_texts(self):
        return list(self.p.mensajes) if self.sel == css._SEL_MENSAJES_GX else []


class _Entrada:
    """La página de entrada de GeneXus, con un reloj de mentiras: entra con el
    Enter a los `enter_tarda_ms`, o con «Ingresar» si `ingresar_entra`."""

    def __init__(
        self,
        enter_tarda_ms=None,
        ingresar_entra=False,
        destino="index.aspx",
        menu=True,
        mensajes=(),
    ):
        self.url = "about:blank"
        self.enter_tarda_ms = enter_tarda_ms
        self.ingresar_entra = ingresar_entra
        self.destino, self.menu, self.mensajes = destino, menu, mensajes
        self.clics: list[str] = []
        self.reloj = 0
        self._entra_a = None

    def goto(self, url, **_k):
        self.url = url

    def locator(self, sel):
        return _Elemento(self, sel)

    def entra_en(self, ms):
        self._entra_a = self.reloj + ms

    def wait_for_url(self, condicion, timeout):
        if self._entra_a is not None and self._entra_a <= self.reloj + timeout:
            self.reloj = max(self.reloj, self._entra_a)
            self.url = f"{ARMADA}/{self.destino}"
        else:
            self.reloj += timeout
        ok = condicion(self.url) if callable(condicion) else self.url.endswith(condicion[2:])
        if not ok:
            raise css.PlaywrightTimeout("se acabó la espera")

    def wait_for_selector(self, sel, timeout):
        if not (sel == "text=Procesos" and self.menu and self.destino != "gamexamplelogin.aspx"):
            raise css.PlaywrightTimeout("se acabó la espera")

    def screenshot(self, path, **_k):
        Path(path).write_bytes(b"png")


@pytest.fixture
def armada(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)  # debug_screenshots\ queda en la carpeta de la prueba
    css.usar_portal("armada")


def test_entra_aunque_el_enter_tarde_seis_segundos(armada):
    """El caso del 24-11: con 3 segundos el robot se rendía."""
    pagina = _Entrada(enter_tarda_ms=6000)
    css.login(pagina, "usuario-de-prueba", "clave-de-prueba")
    assert pagina.url == f"{ARMADA}/index.aspx"
    assert css.SEL_INGRESAR not in pagina.clics


def test_si_el_enter_no_entra_oprime_ingresar(armada):
    pagina = _Entrada(enter_tarda_ms=None, ingresar_entra=True)
    css.login(pagina, "usuario-de-prueba", "clave-de-prueba")
    assert css.SEL_INGRESAR in pagina.clics
    assert pagina.url == f"{ARMADA}/index.aspx"


def test_si_entra_a_otra_pagina_basta_el_menu(armada):
    pagina = _Entrada(enter_tarda_ms=1000, destino="home.aspx", menu=True)
    css.login(pagina, "usuario-de-prueba", "clave-de-prueba")
    assert pagina.url == f"{ARMADA}/home.aspx"


def test_si_no_entra_dice_lo_que_mostro_el_portal(armada, tmp_path):
    pagina = _Entrada(enter_tarda_ms=None, mensajes=["  Usuario o contraseña\n incorrectos "])
    with pytest.raises(css.LoginFallido) as fallo:
        css.login(pagina, "usuario-de-prueba", "clave-de-prueba")
    aviso = str(fallo.value)
    assert aviso.startswith("No pude entrar al portal ARMADA: seguía en la página de entrada.")
    assert "El portal dijo: «Usuario o contraseña incorrectos»." in aviso
    assert css.SEL_INGRESAR in pagina.clics
    pantallazos = list((tmp_path / "debug_screenshots").glob("*_no_entro.png"))
    assert len(pantallazos) == 1 and str(pantallazos[0].resolve()) in aviso


def test_si_entra_pero_no_sale_el_menu_lo_dice(armada):
    pagina = _Entrada(enter_tarda_ms=1000, destino="gamchangepassword.aspx", menu=False)
    with pytest.raises(css.LoginFallido) as fallo:
        css.login(pagina, "usuario-de-prueba", "clave-de-prueba")
    assert "salió de la entrada, pero no apareció el menú «Procesos»" in str(fallo.value)


def test_sin_entrar_no_se_sube_nada_y_el_reporte_dice_por_que(monkeypatch, tmp_path, caplog):
    """main: si no entra, no hay error largo de Python. Cada nota queda
    SIN_INTENTAR con el porqué, y el robot termina con código 2."""
    import csv
    import logging

    notas = tmp_path / "NOTAS" / "NCDGH338135"
    notas.mkdir(parents=True)
    for nombre in ("NC_NCDGH338135_HUS551353.pdf", "XML_NCDGH338135_HUS551353.xml"):
        (notas / nombre).write_text("x", encoding="utf-8")
    (notas / "CUV_NCDGH338135_HUS551353.json").write_text("{}", encoding="utf-8")

    class _Pagina:
        def set_default_timeout(self, _ms):
            pass

    class _Navegador:
        def new_context(self, **_k):
            return self

        def new_page(self):
            return _Pagina()

        def close(self):
            pass

    class _Playwright:
        class chromium:  # noqa: N801  (así se llama en playwright)
            @staticmethod
            def launch(**_k):
                return _Navegador()

        def __enter__(self):
            return self

        def __exit__(self, *_a):
            return False

    aviso = "No pude entrar al portal ARMADA: seguía en la página de entrada."

    def no_entra(*_a):
        raise css.LoginFallido(aviso)

    monkeypatch.setattr(css, "sync_playwright", lambda: _Playwright())
    monkeypatch.setattr(css, "login", no_entra)
    monkeypatch.setenv("ARMADA_USER", "usuario-de-prueba")
    monkeypatch.setenv("ARMADA_PASSWORD", "clave-de-prueba")
    reporte = tmp_path / "reporte.csv"
    argv = ["x", "--portal", "armada", "--destino", str(tmp_path / "NOTAS"), "--solo", "338135"]
    monkeypatch.setattr(sys, "argv", [*argv, "--reporte", str(reporte)])

    with caplog.at_level(logging.INFO, logger=css.logger.name):
        assert css.main() == 2

    with reporte.open(encoding="utf-8-sig") as fh:
        filas = list(csv.DictReader(fh))
    assert [(f["nota"], f["estado"], f["detalle"]) for f in filas] == [
        ("NCDGH338135", css.SIN_INTENTAR, aviso)
    ]
    assert aviso in caplog.text
    assert "No se subió ninguna nota." in caplog.text
