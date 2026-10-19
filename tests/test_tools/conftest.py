"""Herramientas externas que necesitan las pruebas de `tools/`.

La lógica está en `_entorno.py`, que los propios módulos de prueba importan
para sus marcadores. Acá solo se dejan las fixtures equivalentes, para una
prueba suelta que las necesite sin marcar el módulo entero.
"""

from __future__ import annotations

import os

import pytest

from ._entorno import COMO_INSTALAR, exigido, falta_extract_msg, falta_libreoffice


def _exigir_o_saltar(motivo: str, herramienta: str) -> None:
    if not motivo:
        return
    aviso = f"{herramienta}: {motivo}. {COMO_INSTALAR}"
    if exigido():
        pytest.fail(aviso, pytrace=False)
    pytest.skip(aviso)


@pytest.fixture
def exige_libreoffice():
    """Para una prueba que convierte documentos con LibreOffice."""
    _exigir_o_saltar(falta_libreoffice(), "LibreOffice")


@pytest.fixture
def exige_extract_msg():
    """Para una prueba que lee correos .msg."""
    _exigir_o_saltar(falta_extract_msg(), "extract-msg")


@pytest.fixture
def navegador_real():
    """Un Chromium de verdad, para probar un robot contra una página armada.

    Uno por prueba: mientras el motor sync de Playwright está vivo deja el
    bucle de asyncio marcado como «corriendo», y una prueba async posterior en
    el mismo módulo reventaría.

    Se salta si no hay playwright o Chromium. Si el Chromium que trae
    playwright no está pero sí uno en `PLAYWRIGHT_BROWSERS_PATH/chromium`
    (el contenedor de Claude Code), se usa ese.
    """
    sync_api = pytest.importorskip("playwright.sync_api")
    try:
        motor = sync_api.sync_playwright().start()
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"playwright no arranca aquí: {e}")
    rutas: list[str | None] = [None]
    base = os.environ.get("PLAYWRIGHT_BROWSERS_PATH", "")
    if base and os.path.exists(os.path.join(base, "chromium")):
        rutas.append(os.path.join(base, "chromium"))
    nav = None
    errores: list[str] = []
    for ruta in rutas:
        try:
            nav = motor.chromium.launch(executable_path=ruta) if ruta else motor.chromium.launch()
            break
        except Exception as e:  # noqa: BLE001
            errores.append((str(e).splitlines() or [""])[0])
    if nav is None:
        motor.stop()
        pytest.skip("sin Chromium para playwright: " + " | ".join(errores))
    yield nav
    nav.close()
    motor.stop()


@pytest.fixture
def pagina_real(navegador_real, tmp_path, monkeypatch):
    """Una pestaña nueva; los pantallazos de diagnóstico caen en tmp_path."""
    monkeypatch.chdir(tmp_path)
    pg = navegador_real.new_page()
    yield pg
    pg.close()
