"""La IA de pago no se lanza si la factura no tiene soportes que leer (19-11-2026, PN-57).

Yesid, al preguntarle por P-226 (la IA de pago en una factura sin ningún soporte
en el servidor y sin PDF adjuntos), escogió «Sí, que no se lance»: «Mismo aviso
que cuando el servidor no contesta: sin soportes que leer no se gasta la IA
cara».

Lo que se cuida aquí:
- con el servidor bien, pero la factura sin ningún soporte y sin PDF adjuntos,
  no se lanza: 424 y el aviso dice que no se gastó nada;
- con los PDF adjuntos sí se lanza; lo de siempre («Automático») no se frena;
- «no sé» no es «no tiene»: con el índice armándose, sin poder mirar o sin el
  número de la factura, no se frena;
- por la ruta de verdad, la IA no se llama.

El freno de cuando el servidor no contesta (PN-44) está en
`tests/test_services/test_ia_de_pago_para_un_analisis.py`.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.services import preferencia_ia as pref
from app.services.soportes_contrato import EstadoSoportes
from tests.test_api.test_la_ia_de_pago_sin_soportes_a_la_vista import (  # noqa: F401
    DATOS,
    _esperar,
    motor,
    servicio,
)
from tests.test_services.test_ia_de_pago_para_un_analisis import (
    _en_contexto_nuevo,
    _fijar_en_la_ruta,
)

AVISO = (
    "El análisis con la IA de pago no se lanzó y no se gastó nada. El servidor de soportes "
    "contesta, pero la factura HUS0000548170 no tiene ningún soporte guardado en él, y no se "
    "adjuntó ningún PDF: la IA de pago es para que lea los soportes del caso, y no tendría "
    "ninguno que leer. Adjunte los PDF del caso. Con «Automático» el análisis sale como "
    "siempre."
)


class TestElFreno:
    def test_sin_soportes_de_la_factura_no_se_lanza_y_dice_que_no_se_gasto(self, monkeypatch):
        def _():
            with pytest.raises(HTTPException) as e:
                _fijar_en_la_ruta(monkeypatch, "pago", "SUPER_ADMIN", factura_sin_soportes=True)
            assert (e.value.status_code, e.value.detail) == (424, AVISO)
            assert pref.ia_de_pago() is False

        _en_contexto_nuevo(_)

    def test_con_los_pdf_adjuntos_si_se_lanza(self, monkeypatch):
        def _():
            _fijar_en_la_ruta(
                monkeypatch,
                "pago",
                "SUPER_ADMIN",
                con_adjuntos=True,
                factura_sin_soportes=True,
            )
            assert pref.ia_de_pago() is True

        _en_contexto_nuevo(_)

    @pytest.mark.parametrize("modo", ["automatico", "profundo", None])
    def test_lo_de_siempre_no_se_frena(self, monkeypatch, modo):
        def _():
            _fijar_en_la_ruta(monkeypatch, modo, "SUPER_ADMIN", factura_sin_soportes=True)
            assert pref.ia_de_pago() is False

        _en_contexto_nuevo(_)

    def test_a_quien_no_puede_pedirla_no_se_le_frena(self, monkeypatch):
        def _():
            _fijar_en_la_ruta(monkeypatch, "pago", "AUDITOR", factura_sin_soportes=True)
            assert pref.ia_de_pago() is False

        _en_contexto_nuevo(_)


class TestNoSeEsNoTiene:
    """`_la_factura_no_tiene_soportes`: solo «no tiene» frena."""

    def _con(self, monkeypatch, estado=None, lanza=False):
        from app.api.routers import analizar as ruta
        from app.services import soportes_contrato

        preguntas = []

        def _leer(factura, *a, **k):
            preguntas.append(factura)
            if lanza:
                raise RuntimeError("el índice se cayó")
            return SimpleNamespace(estado=estado)

        monkeypatch.setattr(soportes_contrato, "leer_soportes", _leer)
        return ruta._la_factura_no_tiene_soportes, preguntas

    def test_no_tiene(self, monkeypatch):
        mira, _ = self._con(monkeypatch, EstadoSoportes.SIN_SOPORTES)
        assert mira("HUS0000548170") is True

    @pytest.mark.parametrize(
        "estado",
        [EstadoSoportes.CON_SOPORTES, EstadoSoportes.INDEXANDO, EstadoSoportes.SIN_INDICE],
    )
    def test_tiene_o_no_se_sabe(self, monkeypatch, estado):
        mira, _ = self._con(monkeypatch, estado)
        assert mira("HUS0000548170") is False

    def test_si_no_se_pudo_mirar_no_frena(self, monkeypatch):
        mira, _ = self._con(monkeypatch, lanza=True)
        assert mira("HUS0000548170") is False

    @pytest.mark.parametrize("factura", [None, "", "   "])
    def test_sin_el_numero_de_la_factura_no_pregunta_ni_frena(self, monkeypatch, factura):
        mira, preguntas = self._con(monkeypatch, EstadoSoportes.SIN_SOPORTES)
        assert mira(factura) is False and preguntas == []


def test_por_la_ruta_de_verdad_la_ia_no_se_llama(motor, servicio, monkeypatch):  # noqa: F811
    from app.services import soportes_contrato

    monkeypatch.setattr(
        soportes_contrato,
        "leer_soportes",
        lambda factura, *a, **k: SimpleNamespace(estado=EstadoSoportes.SIN_SOPORTES),
    )
    como, _soportes = motor
    with como("SUPER_ADMIN") as c:
        r = c.post("/analizar/async", data={**DATOS, "numero_factura": "HUS0000548170"})

    assert r.status_code == 424
    assert r.json()["detail"] == AVISO
    servicio.analizar.assert_not_awaited()
