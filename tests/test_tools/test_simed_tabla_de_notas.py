"""La página de «Facturas Conciliadas» del SIMED cambió: la nota va en una tabla.

09-11-2026, acta 910 del Dispensario. El piloto de la nota 337442 se paró con
TIMEOUT: el robot buscaba el campo único «Nota Credito Conciliacion»
(`FCTNOTCRECONGLO`) y la página ahora trae una tabla, «Nota Credito
Conciliación Glosa», con una fila por nota y un botón de soportes en cada una.

Los nombres salen del volcado que Yesid hizo en el PC, en la HUS404136:

    tr    Gridlevel1ContainerRow_0001
    input FCTNCNRO_0001      ← la nota
    img   vCSOPORTES_0001    ← su botón de soportes
    span  Gridlevel1Container_NewRow  «[Nueva fila]»

Aquí no hay navegador, así que la página se imita con esos mismos nombres.
Lo que importa probar: en qué fila se escribe, que nunca se escribe encima de
otra nota, que no se duplica la que ya está, y que los soportes se abren desde
ESA fila.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import cargar_soportes_simed as bot  # noqa: E402

F = bot.FilaNota


# ─── La decisión: en qué fila va la nota ─────────────────────────────────────


def test_la_tabla_vacia_usa_la_primera_fila():
    filas = [F("0001", "", True), F("0002", "", True), F("0003", "", True)]
    assert bot.escoger_fila(filas, "337442") == ("0001", False)


def test_nunca_escribe_encima_de_otra_nota():
    """El caso de la captura de Yesid: la fila 1 tenía la 306287."""
    filas = [F("0001", "306287", True), F("0002", "", True)]
    assert bot.escoger_fila(filas, "337442") == ("0002", False)


def test_si_la_nota_ya_esta_no_la_vuelve_a_escribir():
    """Si una corrida anterior ya la guardó, se usa esa fila: no se duplica."""
    filas = [F("0001", "337442", False), F("0002", "", True)]
    assert bot.escoger_fila(filas, "337442") == ("0001", True)


def test_la_misma_nota_con_o_sin_prefijo_es_la_misma():
    filas = [F("0001", "NCDGH337442", False), F("0002", "", True)]
    assert bot.escoger_fila(filas, "337442") == ("0001", True)
    assert bot.escoger_fila([F("0001", "337442", False)], "NCDGH337442") == ("0001", True)


def test_una_fila_vacia_que_no_se_deja_escribir_se_salta():
    filas = [F("0001", "", False), F("0002", "", True)]
    assert bot.escoger_fila(filas, "337442") == ("0002", False)


def test_si_todas_tienen_otra_nota_hay_que_pedir_nueva_fila():
    filas = [F(f"000{i}", f"30000{i}", True) for i in range(1, 6)]
    assert bot.escoger_fila(filas, "337442") is None


def test_un_numero_parecido_no_es_la_misma_nota():
    """337442 no es 3374420 ni 33744: se compara el número entero."""
    filas = [F("0001", "3374420", True), F("0002", "33744", True), F("0003", "", True)]
    assert bot.escoger_fila(filas, "337442") == ("0003", False)


# ─── Los nombres son los del volcado real ────────────────────────────────────


def test_los_nombres_son_los_que_trae_la_pagina():
    assert bot._sel_nota_fila("0001") == "#FCTNCNRO_0001"
    assert bot._sel_soportes_fila("0003") == "#vCSOPORTES_0003"
    assert "FCTNCNRO_" in bot._SEL_NOTA_TABLA
    assert "Gridlevel1Container_NewRow" in bot._SEL_NUEVA_FILA


# ─── Una página de mentiras con la misma tabla ───────────────────────────────


class _Campo:
    def __init__(self, ident: str, valor: str = "", editable: bool = True, visible: bool = True):
        self.ident, self.valor, self.editable, self.visible = ident, valor, editable, visible

    def is_visible(self):
        return self.visible

    def get_attribute(self, nombre):
        return self.ident if nombre == "id" else None

    def input_value(self, timeout=None):
        return self.valor

    def is_editable(self):
        return self.editable


class _Grupo:
    def __init__(self, pagina: _Pagina, sel: str):
        self.pagina, self.sel = pagina, sel

    def _todos(self):
        return self.pagina.campos if self.sel == bot._SEL_NOTA_TABLA else []

    def count(self):
        return len(self._todos())

    def nth(self, i):
        return self._todos()[i]

    @property
    def first(self):
        return self

    def filter(self, **_):
        return self

    def wait_for(self, state=None, timeout=None):
        if not self._todos():
            raise bot.PlaywrightTimeout("la página no tiene la tabla")

    def click(self, timeout=None):
        self.pagina.clics.append(self.sel)
        if self.sel == bot._SEL_NUEVA_FILA:
            n = len(self.pagina.campos) + 1
            self.pagina.campos.append(_Campo(f"FCTNCNRO_{n:04d}"))


class _Pagina:
    def __init__(self, campos):
        self.campos = list(campos)
        self.clics: list[str] = []

    def locator(self, sel):
        return _Grupo(self, sel)

    def wait_for_timeout(self, ms):
        pass

    def wait_for_selector(self, *a, **k):
        pass

    def wait_for_url(self, *a, **k):
        pass

    def wait_for_load_state(self, *a, **k):
        pass


def _tabla(*valores):
    return _Pagina(_Campo(f"FCTNCNRO_{i:04d}", v) for i, v in enumerate(valores, start=1))


@pytest.fixture
def escritas(monkeypatch):
    """Lo que el robot escribió, y en qué casilla."""
    hechas: list[tuple[str, str]] = []
    monkeypatch.setattr(
        bot, "_escribir_en", lambda page, campo, nota, ctx: hechas.append((campo.sel, nota))
    )
    return hechas


def test_sin_la_tabla_se_usa_el_campo_de_antes():
    """Una factura que todavía muestre la página vieja sigue por el camino de siempre."""
    assert bot.fila_de_la_nota(_Pagina([]), "337442") is None


def test_escribe_en_la_primera_libre_y_no_toca_la_otra(escritas):
    pagina = _tabla("306287", "", "", "", "")
    assert bot._nota_en_la_tabla(pagina, "337442", "pasada 1") == "0002"
    assert escritas == [("#FCTNCNRO_0002", "337442")]


def test_la_que_ya_esta_no_se_escribe(escritas):
    pagina = _tabla("337442", "", "", "", "")
    assert bot._nota_en_la_tabla(pagina, "337442", "pasada 2") == "0001"
    assert escritas == []


def test_con_las_cinco_ocupadas_pide_nueva_fila(escritas):
    pagina = _tabla("300001", "300002", "300003", "300004", "300005")
    assert bot._nota_en_la_tabla(pagina, "337442", "pasada 1") == "0006"
    assert bot._SEL_NUEVA_FILA in pagina.clics
    assert escritas == [("#FCTNCNRO_0006", "337442")]


def test_si_ni_la_nueva_fila_aparece_se_para(monkeypatch, escritas):
    pagina = _tabla("300001")
    monkeypatch.setattr(_Grupo, "click", lambda self, timeout=None: None)  # la fila nunca aparece
    monkeypatch.setattr(bot, "_screenshot_debug", lambda *a, **k: None)
    with pytest.raises(bot.PlaywrightTimeout):
        bot._nota_en_la_tabla(pagina, "337442", "pasada 1")
    assert escritas == []


# ─── Los soportes se abren desde ESA fila ────────────────────────────────────


def test_los_soportes_se_abren_desde_la_fila_de_la_nota(monkeypatch):
    pagina = _tabla("306287", "337442")
    subidos: list[dict] = []

    class _Iframe:
        def locator(self, sel):
            return self

        @property
        def first(self):
            return self

    monkeypatch.setattr(bot, "_cerrar_modal_mensajes", lambda *a, **k: "")
    monkeypatch.setattr(bot, "_esperar_iframe_soportes", lambda page: _Iframe())
    monkeypatch.setattr(bot, "soportes_con_numero", lambda info, nota: info)
    monkeypatch.setattr(
        bot, "subir_y_esperar_los_tres", lambda page, ifr, fi, info: subidos.append(info)
    )
    monkeypatch.setattr(bot, "_confirmar_modal_soportes", lambda *a, **k: None)
    info = {"nota": "337442", "factura": "HUS523897"}

    assert bot._soportes_de_la_fila(pagina, info, "337442", "0002") == "soportes_subidos"
    assert pagina.clics == ["#vCSOPORTES_0002"], "abrió los soportes de otra fila"
    assert subidos == [info], "no subió los tres con la espera de «Activo»"


# ─── Las dos pasadas van por la tabla, y la respuesta de glosa no cambia ─────


def test_la_pasada_1_va_por_la_tabla_en_conciliadas(monkeypatch):
    llamadas = []
    monkeypatch.setattr(bot, "_nota_en_la_tabla", lambda page, nota, ctx: "0002")
    monkeypatch.setattr(
        bot,
        "_soportes_de_la_fila",
        lambda page, info, nota, suf: llamadas.append((nota, suf)) or "ok",
    )
    info = {"nota": "337442", "factura": "HUS523897"}
    assert bot.ingresar_nota_y_subir(_Pagina([]), info, "conciliadas") == "ok"
    assert llamadas == [("337442", "0002")]


def test_la_respuesta_de_glosa_no_mira_la_tabla(monkeypatch):
    def no_debia(*a, **k):
        raise AssertionError("la pantalla de respuesta de glosa no tiene esta tabla")

    class _Alto(Exception):
        pass

    def alto(*a, **k):
        raise _Alto

    monkeypatch.setattr(bot, "_nota_en_la_tabla", no_debia)
    monkeypatch.setattr(bot, "numero_para_el_portal", lambda info, p: "NCDGH336292")
    monkeypatch.setattr(bot, "comprobar_valor_aceptado", lambda page, info: None)
    monkeypatch.setattr(bot, "campo_nota_de", alto)
    with pytest.raises(_Alto):
        bot.ingresar_nota_y_subir(_Pagina([]), {"nota": "336292"}, "rta-glosa")


def test_la_pasada_2_no_reescribe_la_nota_guardada_y_confirma(monkeypatch):
    viejo = []
    monkeypatch.setattr(bot, "_nota_en_la_tabla", lambda page, nota, ctx: "0001")
    monkeypatch.setattr(bot, "_retipear_campo_viejo", lambda *a: viejo.append(a))
    pagina = _Pagina([])
    bot.guardar_nc_segunda_pasada(pagina, {"nota": "337442"}, "conciliadas")
    assert viejo == [], "usó el campo de antes estando la tabla"
    assert pagina.clics, "no pulsó Confirmar para guardar"


def test_la_pasada_2_sin_tabla_usa_el_campo_de_antes(monkeypatch):
    viejo = []
    monkeypatch.setattr(bot, "_nota_en_la_tabla", lambda page, nota, ctx: None)
    monkeypatch.setattr(bot, "_retipear_campo_viejo", lambda *a: viejo.append(a))
    bot.guardar_nc_segunda_pasada(_Pagina([]), {"nota": "337442"}, "conciliadas")
    assert len(viejo) == 1
