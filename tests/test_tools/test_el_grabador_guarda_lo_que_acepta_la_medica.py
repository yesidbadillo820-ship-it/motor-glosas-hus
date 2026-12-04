"""El grabador y el juego dorado aceptan la respuesta de la médica que acepta (01-12-2026).

Caso real: HUS0000577180 (SALUD MIA). El papel radicable lleva una hoja por concepto.
La del CL0701 es la respuesta de la médica en el trámite de DGH, tal cual (MG-26): «ESE
HUS ACEPTA GLOSA $ 12.940 …», con RE9801 y sin pedir el levantamiento.

- El grabador (`tools/grabar_caso_real.py`) solo guardaba las hojas con «ESE HUS NO
  ACEPTA», así que esa hoja se saltaba sin decir nada.
- El juego dorado (`tests/golden/evaluador.py`) le exigía a todo papel «ESE HUS NO
  ACEPTA» y que pidiera el levantamiento: la habría marcado como defecto, y no lo es.

Desde el motor no se acepta nada (MG-25): un papel que acepta solo puede ser de una CL.
Eso sí se vigila. Los textos de estas pruebas son inventados.
"""

from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import grabar_caso_real as g  # noqa: E402

from tests.golden.evaluador import _evaluar_papel_real  # noqa: E402

DEFENSA = (
    "ESE HUS NO ACEPTA LA GLOSA FA0101 POR CONCEPTO DE ESTANCIA. LA HISTORIA CLÍNICA "
    "REGISTRA LA HOSPITALIZACIÓN. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
LA_DE_LA_MEDICA = (
    "ESE HUS ACEPTA GLOSA $ 12.940 DEL MEDICAMENTO: LA ORDEN MÉDICA INDICA UNA AMPOLLA "
    "DIARIA Y SE APLICARON DOS DE LAS TRES FACTURADAS."
)


def _hoja(n: int, fila: str, escrito: str) -> str:
    return (
        "EMPRESA SOCIAL DEL ESTADO\n"
        f"Pág. {n} / 2\n"
        "FACTURA: HUS0000999998 RADICADO: GI-33-0000-2026\n"
        "EPS / PAGADOR: EPS DE PRUEBA\n"
        f"CONCEPTO: {n} / 2 · CUPS: 19950452-1\n"
        f"{fila}\n"
        "ARGUMENTACIÓN JURÍDICA\n"
        f"{escrito}\n"
    )


PDF = (
    "PORTADA DE LA RESPUESTA\n"
    + _hoja(1, "FA0101 ESTANCIA $ 438.400 RE9901", DEFENSA)
    + _hoja(2, "CL0701 MEDICAMENTO DE PRUEBA $ 25.880 RE9801", LA_DE_LA_MEDICA)
)


def _criterios(caso: dict) -> dict:
    return {c["criterio"]: c for c in _evaluar_papel_real(caso)}


def _papel(**mas) -> dict:
    base = {
        "codigo_glosa": "CL0701",
        "codigo_respuesta": "RE9801",
        "valor_objetado": "$ 25.880",
        "eps": "EPS DE PRUEBA",
        "texto": LA_DE_LA_MEDICA,
    }
    return {**base, **mas}


class TestElGrabador:
    def test_guarda_tambien_la_hoja_que_acepta(self):
        escritos = g.partir_en_escritos(PDF)
        assert [e["codigo_glosa"] for e in escritos] == ["FA0101", "CL0701"]
        assert [e["codigo_respuesta"] for e in escritos] == ["RE9901", "RE9801"]
        assert "ESE HUS ACEPTA GLOSA $ 12.940" in escritos[1]["texto"]

    def test_la_portada_sigue_sin_guardarse(self):
        assert all("PORTADA" not in e["texto"] for e in g.partir_en_escritos(PDF))


class TestElJuegoDorado:
    def test_la_de_la_medica_en_una_cl_pasa(self):
        c = _criterios(_papel())
        assert all(x["ok"] for x in c.values()), [x for x in c.values() if not x["ok"]]
        assert c["trae_la_argumentacion"]["ok"]
        assert c["acepta_solo_en_pertinencia"]["ok"]
        assert "pide_el_levantamiento" not in c

    def test_la_que_acepta_todo_en_una_cl_tambien(self):
        c = _criterios(_papel(codigo_respuesta="RE9701", texto="ESE HUS ACEPTA GLOSA TOTAL."))
        assert c["trae_la_argumentacion"]["ok"] and c["acepta_solo_en_pertinencia"]["ok"]

    def test_aceptar_fuera_de_una_cl_es_un_defecto(self):
        c = _criterios(_papel(codigo_glosa="TA0201"))
        assert not c["acepta_solo_en_pertinencia"]["ok"]
        assert "MG-25" in c["acepta_solo_en_pertinencia"]["detalle"]

    def test_la_defensa_sigue_como_antes(self):
        c = _criterios(_papel(codigo_glosa="FA0101", codigo_respuesta="RE9901", texto=DEFENSA))
        assert c["trae_la_argumentacion"]["ok"] and c["pide_el_levantamiento"]["ok"]
        assert "acepta_solo_en_pertinencia" not in c

    def test_una_defensa_sin_su_arranque_sigue_fallando(self):
        c = _criterios(_papel(codigo_respuesta="RE9901"))
        assert not c["trae_la_argumentacion"]["ok"]
        assert not c["pide_el_levantamiento"]["ok"]
