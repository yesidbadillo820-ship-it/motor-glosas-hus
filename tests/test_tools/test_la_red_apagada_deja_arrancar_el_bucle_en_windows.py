"""La red apagada deja arrancar el bucle de asyncio en Windows (24-11-2026).

En el PC de cartera, la primera corrida de la medición del libro
(`tools/medir_el_libro_sin_ia.py --cargadas-el 2026-11-17`) se cayó al arrancar:

    File "...\\asyncio\\selector_events.py", line 120, in _make_self_pipe
        self._ssock, self._csock = socket.socketpair()
    File "...\\socket.py", line 623, in _fallback_socketpair
        csock.connect((addr, port))
    ConnectionRefusedError: medir_bateria: la red está apagada a propósito

En Windows, `socket.socketpair()` une dos sockets del mismo proceso por
127.0.0.1, y el bucle de asyncio lo usa para despertarse. `apagar_la_red` cortaba
también esa conexión, que no sale a ninguna red. En Linux el par es nativo y no se
conecta, por eso la prueba de punta a punta en la nube no lo vio.

Aquí se usa en Linux el mismo par de Windows (`socket._fallback_socketpair`).
"""

from __future__ import annotations

import asyncio
import socket
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

import medir_bateria_sin_ia as mb  # noqa: E402

pytestmark = pytest.mark.skipif(
    not hasattr(socket, "_fallback_socketpair"), reason="este Python no trae el par de Windows"
)


@pytest.fixture
def red_como_en_windows(monkeypatch):
    """El par de Windows, y todo lo que `apagar_la_red` toca vuelve como estaba."""
    for nombre in ("connect", "connect_ex"):
        monkeypatch.setattr(socket.socket, nombre, getattr(socket.socket, nombre))
    monkeypatch.setattr(socket, "create_connection", socket.create_connection)
    monkeypatch.setattr(socket, "socketpair", socket._fallback_socketpair)
    intentos: list[str] = []
    mb.apagar_la_red(intentos)
    return intentos


def test_el_bucle_de_asyncio_arranca(red_como_en_windows):
    bucle = asyncio.SelectorEventLoop()
    try:
        assert bucle.run_until_complete(asyncio.sleep(0, result="vivo")) == "vivo"
    finally:
        bucle.close()
    # Armar el par no es un intento de salir a la red.
    assert red_como_en_windows == []


def test_salir_a_la_red_sigue_cortado(red_como_en_windows):
    s = socket.socket()
    try:
        with pytest.raises(ConnectionRefusedError, match="apagada a propósito"):
            s.connect(("api.anthropic.com", 443))
    finally:
        s.close()
    assert red_como_en_windows == ["('api.anthropic.com', 443)"]


def test_127_0_0_1_fuera_del_par_tambien_se_corta(red_como_en_windows):
    """La puerta es solo para el par: una IA local (127.0.0.1) tampoco se alcanza."""
    s = socket.socket()
    try:
        with pytest.raises(ConnectionRefusedError):
            s.connect(("127.0.0.1", 11434))
    finally:
        s.close()
    assert red_como_en_windows == ["('127.0.0.1', 11434)"]


def test_create_connection_sigue_cortado(red_como_en_windows):
    with pytest.raises(ConnectionRefusedError):
        socket.create_connection(("127.0.0.1", 8080))
    assert red_como_en_windows == ["('127.0.0.1', 8080)"]
