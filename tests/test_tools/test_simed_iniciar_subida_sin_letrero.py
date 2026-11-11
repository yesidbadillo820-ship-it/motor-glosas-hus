"""El robot de respuestas pulsa «Iniciar subida» aunque el botón no tenga letrero.

19-10-2026, lote DISPENSARIO_RTA_16102026: `responder_glosas_simed.py` avisó
«Sin botón 'Iniciar subida' visible» en las 4 objeciones de la HUS564583. Lo
buscaba solo por su letrero, y no se supo si los PDF quedaron en Soportes.

09-11-2026: el volcado del cargador de soportes del SIMED (HUS523897) mostró por
qué. El botón es un cuadrito azul sin letrero, con title «Iniciar subida» y la
clase «btn btn-primary start». El robot de las notas lo pulsa desde ese día con
`.fileupload-buttonbar .start`.

Aquí no hay navegador: la página se imita con lo que cada selector encuentra.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import responder_glosas_simed as bot  # noqa: E402

TEXTO = "button:has-text('Iniciar subida'), a:has-text('Iniciar subida')"
TITULO = "button[title='Iniciar subida']:not([disabled])"
CLASE = "button.start:not([disabled])"
BARRA = ".fileupload-buttonbar .start"


class _Boton:
    def __init__(self, nombre: str, visible: bool = True):
        self.nombre, self.visible, self.clics = nombre, visible, 0

    def is_visible(self):
        return self.visible

    def click(self, timeout=None):
        self.clics += 1


class _Lista:
    def __init__(self, elementos):
        self.elementos = list(elementos)

    def count(self):
        return len(self.elementos)

    def nth(self, i):
        return self.elementos[i]

    @property
    def first(self):
        return self.elementos[0] if self.elementos else _Lista([])


class _Marco:
    """Un marco del portal: cada selector encuentra lo que se le diga."""

    def __init__(self, encuentra: dict[str, list]):
        self.encuentra = encuentra

    def locator(self, selector):
        return _Lista(self.encuentra.get(selector, []))


class _Pagina:
    def __init__(self, *marcos):
        self.frames = list(marcos)

    def wait_for_timeout(self, ms):
        pass


def test_con_letrero_se_pulsa_como_siempre():
    viejo = _Boton("con letrero")
    ctx = _Marco({TEXTO: [viejo], BARRA: [_Boton("otro")]})
    assert bot.boton_iniciar_subida(_Pagina(ctx), ctx) is viejo


def test_sin_letrero_se_encuentra_por_su_title():
    """El botón del volcado del 09-11: sin letrero, con title y clase start."""
    nuevo = _Boton("cuadrito azul")
    ctx = _Marco({TITULO: [nuevo], CLASE: [nuevo], BARRA: [nuevo]})
    assert bot.boton_iniciar_subida(_Pagina(ctx), ctx) is nuevo


@pytest.mark.parametrize("selector", [CLASE, BARRA])
def test_sin_letrero_ni_title_se_encuentra_por_la_clase(selector):
    """Así lo pulsó el robot de las notas en las 5 notas del acta 910."""
    nuevo = _Boton("cuadrito azul")
    ctx = _Marco({selector: [nuevo]})
    assert bot.boton_iniciar_subida(_Pagina(ctx), ctx) is nuevo


def test_el_boton_puede_estar_en_un_iframe_anidado():
    nuevo = _Boton("en el iframe")
    ctx = _Marco({})
    iframe = _Marco({BARRA: [nuevo]})
    assert bot.boton_iniciar_subida(_Pagina(ctx, iframe), ctx) is nuevo


def test_un_boton_escondido_no_cuenta():
    ctx = _Marco({BARRA: [_Boton("escondido", visible=False)]})
    assert bot.boton_iniciar_subida(_Pagina(ctx), ctx) is None


def test_dice_con_cual_lo_encontro(caplog):
    caplog.set_level("INFO", logger=bot.logger.name)
    ctx = _Marco({BARRA: [_Boton("cuadrito azul")]})
    bot.boton_iniciar_subida(_Pagina(ctx), ctx)
    assert BARRA in caplog.text


def test_al_subir_el_soporte_pulsa_el_boton_sin_letrero(monkeypatch, caplog):
    """La ventanita del 09-11: el PDF se agrega y se pulsa el cuadrito azul."""
    subidos: list[list[str]] = []

    class _Entrada:
        def set_input_files(self, rutas):
            subidos.append([Path(r).name for r in rutas])

    nuevo = _Boton("cuadrito azul")
    ctx = _Marco({"input[type='file']": [_Entrada()], BARRA: [nuevo]})
    monkeypatch.setattr(bot, "_clic_tab", lambda *a, **k: None)
    monkeypatch.setattr(bot, "_ya_tiene_soportes", lambda c: False)

    bot.subir_soportes_modal(ctx, _Pagina(ctx), [Path("HUS0000561233.pdf")])

    assert subidos == [["HUS0000561233.pdf"]]
    assert nuevo.clics == 1, "no pulsó «Iniciar subida»"
    assert "Sin botón 'Iniciar subida' visible" not in caplog.text


def test_si_no_hay_ningun_boton_avisa_como_antes(monkeypatch, caplog):
    class _Entrada:
        def set_input_files(self, rutas):
            pass

    ctx = _Marco({"input[type='file']": [_Entrada()]})
    monkeypatch.setattr(bot, "_clic_tab", lambda *a, **k: None)
    monkeypatch.setattr(bot, "_ya_tiene_soportes", lambda c: False)
    bot.subir_soportes_modal(ctx, _Pagina(ctx), [Path("HUS0000561233.pdf")])
    assert "Sin botón 'Iniciar subida' visible" in caplog.text
