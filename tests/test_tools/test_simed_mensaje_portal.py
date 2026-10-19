"""El robot del SIMED tiene que leer el mensaje del portal completo.

14-10-2026, piloto del lote DISPENSARIO_RTA: tras el botón verde, el portal
pinta primero el título de la ventana («Información») y después el mensaje.
El robot leyó apenas apareció texto, se quedó con el título y reportó
«MENSAJE: Información», sin decir si el portal había contestado «Registro
completado» o «glosas pendientes». Ahora espera a que haya algo más que el
título y que el texto deje de cambiar.
"""

from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

from responder_glosas_simed import _es_solo_titulo, leer_mensaje_portal  # noqa: E402


class _Cuerpo:
    def __init__(self, textos: list[str]):
        self.textos = textos
        self.i = 0

    def inner_text(self, timeout: int = 0) -> str:
        t = self.textos[min(self.i, len(self.textos) - 1)]
        self.i += 1
        return t


class _Frame:
    def __init__(self, url: str, textos: list[str]):
        self.url = url
        self.cuerpo = _Cuerpo(textos)

    def locator(self, selector: str) -> _Cuerpo:
        assert selector == "body"
        return self.cuerpo


class _Pagina:
    def __init__(self, frames: list[_Frame]):
        self.frames = frames

    def wait_for_timeout(self, ms: int) -> None:
        pass


def test_espera_el_mensaje_despues_del_titulo():
    pagina = _Pagina(
        [
            _Frame(
                "https://portal/mensajes.aspx",
                ["", "Información", "Información\nRegistro completado"],
            )
        ]
    )
    assert leer_mensaje_portal(pagina, segundos=2) == "Información\nRegistro completado"


def test_si_solo_aparece_el_titulo_devuelve_el_titulo():
    """Sin mensaje, el estado sigue siendo MENSAJE: nunca un OK inventado."""
    pagina = _Pagina([_Frame("https://portal/mensajes.aspx", ["Información"])])
    assert leer_mensaje_portal(pagina, segundos=0.2) == "Información"


def test_espera_a_que_el_texto_deje_de_cambiar():
    pagina = _Pagina(
        [
            _Frame(
                "https://portal/mensajes.aspx",
                ["Información\nGlosas", "Información\nGlosas pendientes por contestar"],
            )
        ]
    )
    assert leer_mensaje_portal(pagina, segundos=2) == "Información\nGlosas pendientes por contestar"


def test_sin_dialogo_devuelve_vacio():
    pagina = _Pagina([_Frame("https://portal/grilla.aspx", ["Registro completado"])])
    assert leer_mensaje_portal(pagina, segundos=0.2) == ""


def test_que_cuenta_como_solo_titulo():
    assert _es_solo_titulo("Información")
    assert _es_solo_titulo(" INFORMACION: ")
    assert _es_solo_titulo("Mensajes")
    assert not _es_solo_titulo("Información\nRegistro completado")
    assert not _es_solo_titulo("Registro completado")
