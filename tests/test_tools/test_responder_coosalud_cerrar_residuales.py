"""El modo --cerrar-residuales SIN --excel del bot de COOSALUD.

Lección del 16-09-2026: 38 facturas quedaron En Pausa (por ~$2.243 millones),
cada una con la mayoría de sus glosas ya respondidas y unas pocas SIN RESPUESTA
(las de pertinencia que el médico no alcanzó a cerrar). --solo-terminar no podía
cerrarlas (se negaba, con razón, a terminar una factura con glosas pendientes),
y no había planilla por glosa para responderlas.

Este modo permite, sin Excel, responder CADA glosa SIN RESPUESTA con el texto
genérico de PERTINENCIA (código RE9901: el HUS no acepta y pide el levantamiento
íntegro) y Terminar la factura en la misma pasada. La lista de facturas se pasa
con --lista/--facturas/--solo. Se prueba que:
  · responde las residuales con el texto de pertinencia (nunca el de tarifas) y
    finaliza;
  · si no hay ninguna pendiente, solo finaliza;
  · el modo arranca sin --excel;
  · no se combina con --solo-terminar.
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
    """Reemplaza la página del navegador: no navega y no espera de verdad."""

    def wait_for_timeout(self, _ms):  # el bot llama page.wait_for_timeout(...)
        return None


class _FakeTime:
    """time falso: cada llamada avanza el reloj para que los bucles con
    'deadline' (esperas de la grilla) salgan al instante en la prueba."""

    def __init__(self, paso=5.0):
        self._t = 1000.0
        self._paso = paso

    def time(self):
        self._t += self._paso
        return self._t

    def sleep(self, _s):
        return None


@pytest.fixture
def portal(rgc, monkeypatch):
    """Aísla Playwright y simula la grilla del portal con estado que cambia:
    cuando el bot 'responde' un grupo, las glosas marcadas pasan a RESPONDIDA.
    """
    caja = {"estados": {}, "termino": False, "respondidos": [], "marcados": [], "fantasma": set()}

    monkeypatch.setattr(rgc, "time", _FakeTime())
    monkeypatch.setattr(rgc, "abrir_factura", lambda page, factura: None)
    monkeypatch.setattr(rgc, "preparar_grilla", lambda page: None)
    monkeypatch.setattr(rgc, "esperar_glosas", lambda page, **kw: dict(caja["estados"]))
    monkeypatch.setattr(rgc, "leer_estados", lambda page: dict(caja["estados"]))
    # Accionables = SIN RESPUESTA con checkbox; caja["fantasma"] = filas sin casilla.
    monkeypatch.setattr(
        rgc,
        "leer_pendientes_accionables",
        lambda page: (
            {i for i, e in caja["estados"].items() if e == "SIN RESPUESTA"} - caja["fantasma"]
        ),
    )
    monkeypatch.setattr(rgc, "_desmarcar_todo", lambda page: None)

    def _marcar(page, ids, todas_pendientes=False):
        caja["marcados"] = list(ids)
        return len(caja["marcados"])

    monkeypatch.setattr(rgc, "marcar_checkboxes", _marcar)

    def _responder(page, grupo, pdf):
        caja["respondidos"].append(
            {"cod": grupo["cod"], "obs": grupo["obs"], "ids": list(caja["marcados"])}
        )
        for i in caja["marcados"]:
            caja["estados"][i] = "RESPONDIDA"

    monkeypatch.setattr(rgc, "responder_grupo", _responder)

    def _terminar(page, factura, evidencias):
        caja["termino"] = True
        return "OK"

    monkeypatch.setattr(rgc, "terminar_respuesta", _terminar)
    return caja


def _procesar(rgc, evidencias, texto_residuales=None):
    return rgc.procesar_factura(
        _PageFalsa(),
        "HUS0000531879",
        grupos=[],
        calidad=0,
        indice=None,
        evidencias=evidencias,
        cerrar_residuales=True,
        texto_residuales=texto_residuales,
    )


def test_responde_residuales_con_pertinencia_y_termina(rgc, portal, tmp_path):
    # Dos glosas ya respondidas y dos SIN RESPUESTA: las dos pendientes deben
    # quedar respondidas con el texto de PERTINENCIA y la factura, terminada.
    portal["estados"] = {
        "1": "RESPONDIDA",
        "2": "SIN RESPUESTA",
        "3": "RESPONDIDA",
        "4": "SIN RESPUESTA",
    }
    reg = _procesar(rgc, tmp_path)

    assert portal["respondidos"], "debía responder las glosas residuales"
    resp = portal["respondidos"][0]
    assert resp["cod"] == rgc.COD_GENERICO_RESIDUALES == "RE9901"
    assert "NO ACEPTA LA GLOSA POR CONCEPTO DE PERTINENCIA" in resp["obs"]
    assert set(resp["ids"]) == {"2", "4"}, "solo las SIN RESPUESTA, no las ya hechas"
    assert portal["termino"] is True, "tras responder todo debía Terminar"
    assert reg["estado"] == "OK"


def test_sin_pendientes_solo_finaliza(rgc, portal, tmp_path):
    portal["estados"] = {"1": "RESPONDIDA", "2": "RESPONDIDA"}
    reg = _procesar(rgc, tmp_path)
    assert portal["respondidos"] == [], "no había nada residual que responder"
    assert portal["termino"] is True
    assert reg["estado"] == "OK"


def test_no_reescribe_las_ya_respondidas(rgc, portal, tmp_path):
    # Resguardo: jamás debe tocar una glosa que ya estaba RESPONDIDA.
    portal["estados"] = {"1": "RESPONDIDA", "2": "SIN RESPUESTA"}
    _procesar(rgc, tmp_path)
    ids_tocados = {i for r in portal["respondidos"] for i in r["ids"]}
    assert ids_tocados == {"2"}


def test_ignora_sin_respuesta_sin_checkbox_y_termina(rgc, portal, tmp_path):
    # Lección HUS531879: una fila SIN RESPUESTA sin casilla no se puede responder;
    # el bot no debe intentarlo (fallaría con timeout) ni bloquear: la ignora y
    # confirma la factura con las accionables ya respondidas.
    portal["estados"] = {"1": "RESPONDIDA", "2": "SIN RESPUESTA", "3": "SIN RESPUESTA"}
    portal["fantasma"] = {"3"}  # la fila 3 no tiene casilla
    reg = _procesar(rgc, tmp_path)
    ids_tocados = {i for r in portal["respondidos"] for i in r["ids"]}
    assert ids_tocados == {"2"}, "solo la accionable; la fila sin casilla no se toca"
    assert portal["termino"] is True
    assert reg["estado"] == "OK"


def test_solo_fantasma_confirma_sin_responder_nada(rgc, portal, tmp_path):
    # El caso exacto de HUS531879: 2 pendientes sin casilla, nada que responder,
    # solo confirmar.
    portal["estados"] = {"1": "RESPONDIDA", "2": "SIN RESPUESTA", "3": "SIN RESPUESTA"}
    portal["fantasma"] = {"2", "3"}
    reg = _procesar(rgc, tmp_path)
    assert portal["respondidos"] == [], "sin accionables: no responde nada"
    assert portal["termino"] is True
    assert reg["estado"] == "OK"


def test_texto_propio_reemplaza_al_generico(rgc, portal, tmp_path):
    # Caso HUS0000545287 (07-10-2026): la médica ya escribió la respuesta de la
    # factura; las residuales deben llevar ESE texto, no el genérico.
    portal["estados"] = {"1": "RESPONDIDA", "2": "SIN RESPUESTA", "3": "SIN RESPUESTA"}
    reg = _procesar(rgc, tmp_path, texto_residuales="RESPUESTA CLINICA DE LA MEDICA")
    assert [r["obs"] for r in portal["respondidos"]] == ["RESPUESTA CLINICA DE LA MEDICA"]
    assert portal["respondidos"][0]["cod"] == "RE9901"
    assert set(portal["respondidos"][0]["ids"]) == {"2", "3"}
    assert portal["termino"] is True
    assert reg["estado"] == "OK"


def test_sin_texto_propio_sigue_el_generico(rgc, portal, tmp_path):
    portal["estados"] = {"1": "SIN RESPUESTA"}
    _procesar(rgc, tmp_path, texto_residuales=None)
    assert portal["respondidos"][0]["obs"] == rgc.TEXTO_GENERICO_RESIDUALES


class TestArgumentos:
    """--cerrar-residuales puede correr SIN --excel; no va con --solo-terminar."""

    def _main_hasta_navegador(self, rgc, monkeypatch, argv):
        monkeypatch.setattr(sys, "argv", argv)
        capt = {}
        import responder_glosas_coosalud as m

        class _Corte(Exception):
            pass

        monkeypatch.setattr(m, "_exigir_playwright", lambda: None)
        monkeypatch.setattr(m, "cargar_credenciales", lambda: ("u", "p"))
        monkeypatch.setattr(m, "sync_playwright", lambda: (_ for _ in ()).throw(_Corte()))
        try:
            m.main()
        except _Corte:
            capt["llego_al_navegador"] = True
        return capt

    def test_cerrar_residuales_sin_excel_arranca(self, rgc, monkeypatch, tmp_path):
        lista = tmp_path / "38.txt"
        lista.write_text("HUS531879\nHUS533202\nHUS531885\n", encoding="utf-8")
        capt = self._main_hasta_navegador(
            rgc,
            monkeypatch,
            ["responder_glosas_coosalud.py", "--cerrar-residuales", "--lista", str(lista)],
        )
        assert capt.get("llego_al_navegador"), "sin --excel debía poder arrancar"

    def test_cerrar_residuales_con_solo_terminar_es_error(self, rgc, monkeypatch, tmp_path):
        lista = tmp_path / "38.txt"
        lista.write_text("HUS531879\n", encoding="utf-8")
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "responder_glosas_coosalud.py",
                "--cerrar-residuales",
                "--solo-terminar",
                "--lista",
                str(lista),
            ],
        )
        import responder_glosas_coosalud as m

        monkeypatch.setattr(m, "_exigir_playwright", lambda: None)
        monkeypatch.setattr(m, "cargar_credenciales", lambda: ("u", "p"))
        assert m.main() == 1

    def _main(self, rgc, monkeypatch, argv):
        monkeypatch.setattr(sys, "argv", argv)
        import responder_glosas_coosalud as m

        monkeypatch.setattr(m, "_exigir_playwright", lambda: None)
        monkeypatch.setattr(m, "cargar_credenciales", lambda: ("u", "p"))
        return m.main()

    def test_texto_residuales_sin_cerrar_residuales_es_error(self, rgc, monkeypatch, tmp_path):
        txt = tmp_path / "medica.txt"
        txt.write_text("RESPUESTA", encoding="utf-8")
        argv = ["responder_glosas_coosalud.py", "--solo", "HUS1", "--texto-residuales", str(txt)]
        assert self._main(rgc, monkeypatch, argv) == 1

    def test_texto_residuales_archivo_inexistente_es_error(self, rgc, monkeypatch, tmp_path):
        argv = [
            "responder_glosas_coosalud.py",
            "--cerrar-residuales",
            "--solo",
            "HUS1",
            "--texto-residuales",
            str(tmp_path / "no_existe.txt"),
        ]
        assert self._main(rgc, monkeypatch, argv) == 1

    def test_texto_residuales_vacio_es_error(self, rgc, monkeypatch, tmp_path):
        txt = tmp_path / "vacio.txt"
        txt.write_text("   \n  ", encoding="utf-8")
        argv = [
            "responder_glosas_coosalud.py",
            "--cerrar-residuales",
            "--solo",
            "HUS1",
            "--texto-residuales",
            str(txt),
        ]
        assert self._main(rgc, monkeypatch, argv) == 1

    def test_texto_residuales_valido_arranca(self, rgc, monkeypatch, tmp_path):
        txt = tmp_path / "medica.txt"
        txt.write_text("RESPUESTA\n  DE LA MEDICA", encoding="utf-8")
        capt = self._main_hasta_navegador(
            rgc,
            monkeypatch,
            [
                "responder_glosas_coosalud.py",
                "--cerrar-residuales",
                "--solo",
                "HUS545287",
                "--texto-residuales",
                str(txt),
            ],
        )
        assert capt.get("llego_al_navegador"), "con un texto válido debía arrancar"
