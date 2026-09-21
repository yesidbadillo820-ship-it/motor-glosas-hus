"""El modo --solo-terminar del bot de COOSALUD.

Lección del 16-09-2026: quedaron 44 facturas En Pausa (las de mayor valor) con
TODAS las glosas ya respondidas por el equipo médico; solo faltaba dar
'Terminar Respuesta' y sacar la evidencia. El bot normal, al ver glosas de
CALIDAD, dejaba la factura abierta (SOLO_CALIDAD / OK_CALIDAD_ABIERTA) en vez de
finalizarla. --solo-terminar NO responde nada: finaliza únicamente si el portal
ya no tiene ninguna glosa SIN RESPUESTA, y si queda alguna, no la cierra a
medias.
"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

_TOOLS = Path(__file__).resolve().parents[2] / "tools"


@pytest.fixture(scope="module")
def rgc():
    sys.path.insert(0, str(_TOOLS))
    try:
        yield importlib.import_module("responder_glosas_coosalud")
    finally:
        sys.path.remove(str(_TOOLS))


class _PageFalsa:
    """Reemplaza la página del navegador: no hace nada."""


@pytest.fixture
def portal(rgc, monkeypatch):
    """Aísla las funciones de Playwright y captura si se llamó 'Terminar'.

    Devuelve un dict con el que cada prueba fija los estados de la grilla y lee
    si terminar_respuesta se ejecutó.
    """
    caja = {"estados": {}, "termino": False, "fantasma": set()}

    monkeypatch.setattr(rgc, "abrir_factura", lambda page, factura: None)
    monkeypatch.setattr(rgc, "preparar_grilla", lambda page: None)
    monkeypatch.setattr(rgc, "esperar_glosas", lambda page, **kw: dict(caja["estados"]))
    # Accionables = SIN RESPUESTA con checkbox. Por defecto todas tienen checkbox;
    # las de caja["fantasma"] simulan renglones SIN RESPUESTA sin casilla.
    monkeypatch.setattr(
        rgc,
        "leer_pendientes_accionables",
        lambda page: (
            {i for i, e in caja["estados"].items() if e == "SIN RESPUESTA"} - caja["fantasma"]
        ),
    )

    def _terminar(page, factura, evidencias):
        caja["termino"] = True
        return "OK"

    monkeypatch.setattr(rgc, "terminar_respuesta", _terminar)
    return caja


def _procesar(rgc, evidencias):
    return rgc.procesar_factura(
        _PageFalsa(),
        "HUS0000531879",
        grupos=[],
        calidad=0,
        indice=None,
        evidencias=evidencias,
        solo_terminar=True,
    )


def test_todas_respondidas_se_termina_y_saca_evidencia(rgc, portal, tmp_path):
    portal["estados"] = {"1": "RESPONDIDA", "2": "RESPONDIDA", "3": "RESPONDIDA"}
    reg = _procesar(rgc, tmp_path)
    assert portal["termino"] is True, "debía dar 'Terminar Respuesta'"
    assert reg["estado"] == "OK"
    assert reg["glosas"] == 3
    assert "evidencia capturada" in reg["detalle"]


def test_si_queda_una_sin_respuesta_no_se_termina(rgc, portal, tmp_path):
    # Justo el resguardo: una glosa aún SIN RESPUESTA no puede cerrarse a medias.
    portal["estados"] = {"1": "RESPONDIDA", "2": "SIN RESPUESTA", "3": "RESPONDIDA"}
    reg = _procesar(rgc, tmp_path)
    assert portal["termino"] is False, "NO debía terminar con una glosa pendiente"
    assert reg["estado"] == "PENDIENTES"
    assert "1 glosa(s) SIN RESPUESTA" in reg["detalle"]


def test_sin_respuesta_sin_checkbox_no_bloquea(rgc, portal, tmp_path):
    # Lección HUS531879: un renglón SIN RESPUESTA SIN checkbox (no accionable)
    # no debe impedir confirmar — la factura solo faltaba terminarla.
    portal["estados"] = {"1": "RESPONDIDA", "2": "SIN RESPUESTA", "3": "RESPONDIDA"}
    portal["fantasma"] = {"2"}  # esa fila no tiene casilla
    reg = _procesar(rgc, tmp_path)
    assert portal["termino"] is True, "la pendiente no es accionable: debía confirmar"
    assert reg["estado"] == "OK"
    assert "sin checkbox ignoradas" in reg["detalle"]


def test_una_accionable_sigue_bloqueando(rgc, portal, tmp_path):
    # Resguardo: si la SIN RESPUESTA sí tiene checkbox (accionable), no se cierra.
    portal["estados"] = {"1": "RESPONDIDA", "2": "SIN RESPUESTA"}
    portal["fantasma"] = set()  # tiene casilla → es real
    reg = _procesar(rgc, tmp_path)
    assert portal["termino"] is False
    assert reg["estado"] == "PENDIENTES"


def test_calidad_no_impide_terminar_en_este_modo(rgc, portal, tmp_path):
    # En el flujo normal, calidad>0 deja la factura abierta. En --solo-terminar
    # no importa el tipo: lo único que manda es que no queden SIN RESPUESTA.
    portal["estados"] = {"1": "RESPONDIDA", "2": "RESPONDIDA"}
    reg = rgc.procesar_factura(
        _PageFalsa(),
        "HUS0000531879",
        grupos=[],
        calidad=5,
        indice=None,
        evidencias=tmp_path,
        solo_terminar=True,
    )
    assert portal["termino"] is True
    assert reg["estado"] == "OK"


def test_factura_no_en_bolsa_se_reporta(rgc, portal, monkeypatch, tmp_path):
    def _no_esta(page, factura):
        raise rgc.FacturaNoEnBolsa(f"{factura} no está ni en la Bolsa ni En Pausa")

    monkeypatch.setattr(rgc, "abrir_factura", _no_esta)
    reg = _procesar(rgc, tmp_path)
    assert reg["estado"] == "NO_EN_BOLSA"
    assert portal["termino"] is False


class TestArgumentos:
    """El modo no necesita --excel; se alimenta de --lista o --facturas."""

    def _main_hasta_lista(self, rgc, monkeypatch, argv):
        # Corremos main() pero cortamos antes de abrir el navegador: la sesión
        # se abre en run_playwright; monkeypatcheamos esa parte para no navegar.
        monkeypatch.setattr(sys, "argv", argv)
        capt = {}
        import responder_glosas_coosalud as m

        class _Corte(Exception):
            pass

        def _fake_playwright():
            raise _Corte()

        # No exigir navegador ni credenciales reales: cortamos justo al abrir sesión.
        monkeypatch.setattr(m, "_exigir_playwright", lambda: None)
        monkeypatch.setattr(m, "cargar_credenciales", lambda: ("u", "p"))
        monkeypatch.setattr(m, "sync_playwright", _fake_playwright)
        try:
            m.main()
        except _Corte:
            capt["llego_al_navegador"] = True
        return capt

    def test_solo_terminar_sin_excel_llega_a_correr(self, rgc, monkeypatch, tmp_path):
        lista = tmp_path / "44.txt"
        lista.write_text("HUS531879\nHUS529493\nHUS531879\n", encoding="utf-8")
        capt = self._main_hasta_lista(
            rgc,
            monkeypatch,
            ["responder_glosas_coosalud.py", "--solo-terminar", "--lista", str(lista)],
        )
        assert capt.get("llego_al_navegador"), "sin --excel debía poder arrancar"

    def test_solo_terminar_con_todas_es_error(self, rgc, monkeypatch):
        monkeypatch.setattr(
            sys, "argv", ["responder_glosas_coosalud.py", "--solo-terminar", "--todas"]
        )
        import responder_glosas_coosalud as m

        monkeypatch.setattr(m, "_exigir_playwright", lambda: None)
        monkeypatch.setattr(m, "cargar_credenciales", lambda: ("u", "p"))
        assert m.main() == 1
