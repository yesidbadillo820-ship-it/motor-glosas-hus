"""El robot de notas del SIMED espera la ventanita del botón verde aunque
llegue tarde.

POR QUÉ EXISTE. 23-11-2026, acta 918, nota 338297 (HUS452537). El robot pulsó
el botón verde y esperó 15 s la ventanita de mensajes. No llegó en ese tiempo,
y el robot tomó su pantallazo de diagnóstico
(`153629_sin_iframe_mensajes_post_verde.png`). Ese pantallazo ya mostraba
«Registro completado» con la HUS 452537 en la grilla: la ventanita llegó
apenas después. El robot buscó un «Confirmar» fuera de ella, no lo halló y
dejó la factura en SIN_CONFIRMACION. Estaba enviada, pero quedó sin pantallazo
de cierre, y la siguiente factura empezó con la ventanita sin confirmar.

Las pruebas usan una página de mentira. En ella, la ventanita aparece justo
cuando el robot toma el pantallazo de diagnóstico, como en la foto.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import cargar_soportes_simed as bot  # noqa: E402

REGISTRO_COMPLETADO = "Información\nRegistro completado"
VENTANITA = "iframe[src*='mensajes']"


class _Pagina:
    """La grilla filtrada en la factura, con su botón verde.

    `llega` dice cuándo aparece la ventanita de mensajes: «a tiempo» (al pulsar
    el botón verde), «en el pantallazo» (cuando el robot toma el de
    diagnóstico, como el 23-11) o «nunca».
    """

    def __init__(self, llega: str, mensaje: str = REGISTRO_COMPLETADO):
        self.llega, self.mensaje = llega, mensaje
        self.ventanita = False
        self.hechos: list[str] = []

    def wait_for_timeout(self, ms):
        pass

    def wait_for_selector(self, selector, timeout=0, state="visible"):
        assert selector == VENTANITA
        if not self.ventanita:
            raise bot.PlaywrightTimeout(f"{selector}: {timeout} ms")

    def locator(self, selector):
        return _Afuera(self, selector)

    def frame_locator(self, selector):
        assert selector == VENTANITA
        return _Adentro(self, "")


class _Afuera:
    """Lo que el robot busca en la página, fuera de la ventanita."""

    def __init__(self, pagina: _Pagina, selector: str):
        self.pagina, self.selector = pagina, selector

    first = property(lambda self: self)
    last = property(lambda self: self)

    def filter(self, has_text=None):
        return self

    def locator(self, selector):
        return _Afuera(self.pagina, selector)

    def wait_for(self, state="visible", timeout=0):
        pass  # la fila de la factura y su botón verde están

    def count(self):
        return int(self.pagina.ventanita) if VENTANITA in self.selector else 1

    def is_visible(self, timeout=0):
        return self.pagina.ventanita if VENTANITA in self.selector else True

    def click(self, timeout=0):
        if "ActionExportFile" in self.selector:  # el botón verde de la fila
            self.pagina.hechos.append("botón verde")
            if self.pagina.llega == "a tiempo":
                self.pagina.ventanita = True
            return
        # El otro clic de afuera es el plan B: un «Confirmar» fuera de la
        # ventanita. El del portal está adentro, así que afuera no hay.
        raise bot.PlaywrightTimeout("no hay un «Confirmar» fuera de la ventanita")


class _Adentro:
    """Lo que el robot busca dentro de la ventanita de mensajes."""

    def __init__(self, pagina: _Pagina, selector: str):
        self.pagina, self.selector = pagina, selector

    first = property(lambda self: self)

    def locator(self, selector):
        return _Adentro(self.pagina, selector)

    def inner_text(self, timeout=0):
        return self.pagina.mensaje

    def click(self, timeout=0):
        self.pagina.hechos.append("Confirmar de la ventanita")
        self.pagina.ventanita = False

    def press(self, tecla):
        pass


@pytest.fixture(autouse=True)
def _sin_navegar(monkeypatch):
    monkeypatch.setattr(bot, "ir_a_pantalla", lambda page, pantalla: None)
    monkeypatch.setattr(bot, "filtrar_por_factura", lambda page, factura: None)

    def diagnostico(page, etiqueta):
        page.hechos.append(f"diagnóstico {etiqueta}")
        if page.llega == "en el pantallazo":
            page.ventanita = True  # la foto de las 15:36:29 ya la mostraba

    monkeypatch.setattr(bot, "_screenshot_debug", diagnostico)
    monkeypatch.setattr(
        bot,
        "_evidencia_registro",
        lambda page, factura, carpeta: page.hechos.append(f"pantallazo de cierre {factura}"),
    )


def test_la_338297_del_23_11_sale_ok_con_su_pantallazo_de_cierre(tmp_path):
    pagina = _Pagina("en el pantallazo")

    estado = bot.enviar_y_confirmar(pagina, "452537", "conciliadas", tmp_path)

    assert estado == "OK"
    assert pagina.hechos == [
        "botón verde",
        "diagnóstico sin_iframe_mensajes_post_verde",  # el diagnóstico se sigue tomando
        "pantallazo de cierre 452537",
        "Confirmar de la ventanita",
    ]


def test_si_la_que_llega_tarde_es_un_rechazo_sale_rechazada(tmp_path):
    """La que llega tarde pasa por las mismas revisiones que la que llega a tiempo."""
    texto = "Información\nEl Numero de la NC no corresponde con el reportado ante el Ministerio"
    pagina = _Pagina("en el pantallazo", mensaje=texto)

    estado = bot.enviar_y_confirmar(pagina, "452537", "conciliadas", tmp_path)

    assert estado.startswith("RECHAZADA: ")
    assert "pantallazo de cierre 452537" not in pagina.hechos


def test_si_la_ventanita_nunca_llega_sigue_siendo_sin_confirmacion(tmp_path):
    pagina = _Pagina("nunca")

    estado = bot.enviar_y_confirmar(pagina, "452537", "conciliadas", tmp_path)

    assert estado == "SIN_CONFIRMACION"
    assert pagina.hechos == ["botón verde", "diagnóstico sin_iframe_mensajes_post_verde"]


def test_si_llega_a_tiempo_no_cambia_nada(tmp_path):
    pagina = _Pagina("a tiempo")

    estado = bot.enviar_y_confirmar(pagina, "452537", "conciliadas", tmp_path)

    assert estado == "OK"
    assert pagina.hechos == [
        "botón verde",
        "pantallazo de cierre 452537",
        "Confirmar de la ventanita",
    ]
