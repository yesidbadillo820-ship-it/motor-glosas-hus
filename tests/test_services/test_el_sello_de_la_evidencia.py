"""El sello de la evidencia de cada ítem (F2 del plan único, 02-12-2026, PU-32).

La regla de las tres marcas, sin IA, con lo que ya trae el análisis:
  · REFUTADO: la revisión de citas halló, con severidad ALTA, que el escrito cita lo
    que no está en lo leído: un folio, una frase, un artículo o una norma;
  · VERIFICADO: en las causales que se defienden con la historia clínica, cada
    soporte que pide la glosa se halló en un PDF radicado, con archivo y página; en
    tarifas y cobertura, el escrito cita al menos una norma o cláusula y la revisión
    dice que existe;
  · NO_VERIFICADO: todo lo demás, con el motivo.

Los escritos, los archivos y las páginas son de juguete.
"""

from __future__ import annotations

import pytest

from app.models.schemas import SoporteCitado, SoportesCitados
from app.services import veredicto_guardado as vg

CLINICA = ["SO0101"]  # soportes: se defiende con la historia clínica
TARIFA = ["TA0801"]  # tarifas: la prueba es la norma o el contrato
CON_NORMA = "<p>Según la Resolución 2284 de 2023, artículo 12, la glosa no procede.</p>"
SIN_NORMA = "<p>La glosa no procede porque el servicio se prestó como se facturó.</p>"


def _revision(*hallazgos, verificado=True, total=1, motivo=None) -> dict:
    r = {"total_citas": total, "ok": total, "issues": list(hallazgos), "verificado": verificado}
    if motivo:
        r["motivo_no_verificado"] = motivo
    return r


def _hallazgo(
    tipo: str, severidad: str = "ALTA", cita: str = "FOLIO 12", detalle: str = ""
) -> dict:
    return {"tipo": tipo, "severidad": severidad, "cita": cita, "detalle": detalle}


def _soportes(*citas, motivo=None) -> dict:
    return {"pdf_en_el_servidor": 2, "pdf_leidos": 2, "motivo": motivo, "citas": list(citas)}


def _cita(documento="LA EPICRISIS", hallado=True, archivo="FACTURA_PRUEBA_EPI.pdf", pagina=3):
    return {
        "documento": documento,
        "hallado": hallado,
        "archivo": archivo if hallado else None,
        "pagina": pagina if hallado else None,
        "oracion": f"Según {documento.lower()}, folio {pagina}…",
    }


class TestSinRevisionNoHaySello:
    def test_sin_revision_de_citas_no_esta_verificado(self):
        s = vg.sello_de_la_evidencia(CON_NORMA, TARIFA, None, None)
        assert s["estado"] == vg.NO_VERIFICADO
        assert "no corrió" in s["motivo"]

    def test_la_revision_que_no_se_pudo_hacer_dice_por_que(self):
        r = _revision(verificado=False, motivo="No se pudo cargar el corpus de normas.")
        s = vg.sello_de_la_evidencia(CON_NORMA, TARIFA, r, None)
        assert s == {
            "estado": vg.NO_VERIFICADO,
            "motivo": "No se pudo cargar el corpus de normas.",
            "soportes": [],
        }


class TestRefutado:
    @pytest.mark.parametrize("tipo", sorted(vg.HALLAZGOS_QUE_REFUTAN))
    def test_lo_citado_que_no_esta_refuta(self, tipo):
        r = _revision(_hallazgo(tipo, cita="FOLIO 12"))
        s = vg.sello_de_la_evidencia(CON_NORMA, CLINICA, r, _soportes(_cita()))
        assert s["estado"] == vg.REFUTADO
        assert "«FOLIO 12»" in s["motivo"]

    def test_un_hallazgo_medio_no_refuta(self):
        r = _revision(_hallazgo("NORMA_INEXISTENTE", severidad="MEDIA"))
        s = vg.sello_de_la_evidencia(CON_NORMA, TARIFA, r, None)
        assert s["estado"] == vg.VERIFICADO

    def test_dice_hasta_tres_de_lo_citado(self):
        r = _revision(*[_hallazgo("FOLIO_INVENTADO", cita=f"FOLIO {n}") for n in range(1, 6)])
        s = vg.sello_de_la_evidencia(CON_NORMA, CLINICA, r, None)
        assert s["motivo"].count("«FOLIO") == 3


class TestNoVerificado:
    @pytest.mark.parametrize("tipo", sorted(vg.HALLAZGOS_SIN_LECTURA))
    def test_afirmar_lo_que_dice_un_soporte_que_no_se_leyo(self, tipo):
        r = _revision(_hallazgo(tipo, detalle="En este análisis NO se leyó ningún soporte."))
        s = vg.sello_de_la_evidencia(CON_NORMA, CLINICA, r, _soportes(_cita()))
        assert s["estado"] == vg.NO_VERIFICADO
        assert "no se leyó" in s["motivo"]

    def test_la_causal_clinica_sin_decir_donde_esta_la_prueba(self):
        s = vg.sello_de_la_evidencia(CON_NORMA, CLINICA, _revision(), None)
        assert s["estado"] == vg.NO_VERIFICADO
        assert "no dice en qué documento y en qué página" in s["motivo"]

    def test_dice_por_que_no_se_pudieron_leer_los_pdf(self):
        sop = _soportes(motivo="El índice de soportes todavía se está armando.")
        sop["citas"] = []
        s = vg.sello_de_la_evidencia(CON_NORMA, CLINICA, _revision(), sop)
        assert s["motivo"].endswith("Los PDF: El índice de soportes todavía se está armando.")

    def test_el_soporte_que_no_se_hallo(self):
        sop = _soportes(_cita(), _cita("LA DESCRIPCIÓN QUIRÚRGICA", hallado=False))
        s = vg.sello_de_la_evidencia(CON_NORMA, CLINICA, _revision(), sop)
        assert s["estado"] == vg.NO_VERIFICADO
        assert "LA DESCRIPCIÓN QUIRÚRGICA" in s["motivo"]
        # Lo que sí se halló queda a la vista.
        assert s["soportes"] == [
            {"documento": "LA EPICRISIS", "archivo": "FACTURA_PRUEBA_EPI.pdf", "pagina": 3}
        ]

    def test_la_tarifa_que_no_cita_ninguna_norma(self):
        s = vg.sello_de_la_evidencia(SIN_NORMA, TARIFA, _revision(total=0), None)
        assert s["estado"] == vg.NO_VERIFICADO
        assert "no cita ninguna norma ni cláusula" in s["motivo"]


class TestVerificado:
    def test_cada_soporte_hallado_con_su_pagina(self):
        sop = _soportes(_cita(), _cita("LA HOJA DE ATENCIÓN DE URGENCIAS", pagina=1))
        s = vg.sello_de_la_evidencia(CON_NORMA, CLINICA, _revision(), sop)
        assert s["estado"] == vg.VERIFICADO
        assert [h["documento"] for h in s["soportes"]] == [
            "LA EPICRISIS",
            "LA HOJA DE ATENCIÓN DE URGENCIAS",
        ]

    def test_los_soportes_como_vienen_del_analisis(self):
        """El análisis los manda como `SoportesCitados`, no como diccionario."""
        sop = SoportesCitados(
            pdf_en_el_servidor=1,
            pdf_leidos=1,
            citas=[
                SoporteCitado(
                    documento="LA EPICRISIS",
                    hallado=True,
                    archivo="FACTURA_PRUEBA_EPI.pdf",
                    pagina=2,
                    oracion="Según la epicrisis, folio 2…",
                )
            ],
        )
        s = vg.sello_de_la_evidencia(CON_NORMA, CLINICA, _revision(), sop)
        assert s["estado"] == vg.VERIFICADO
        assert s["soportes"][0]["pagina"] == 2

    @pytest.mark.parametrize(
        "escrito",
        [
            CON_NORMA,
            "<p>Ley 1438 de 2011, artículo 57.</p>",
            "<p>Decreto 780 de 2016.</p>",
            "<p>La CLÁUSULA OCTAVA del contrato pacta la tarifa.</p>",
        ],
    )
    def test_la_tarifa_que_cita_una_norma_o_una_clausula_que_existe(self, escrito):
        s = vg.sello_de_la_evidencia(escrito, TARIFA, _revision(), None)
        assert s["estado"] == vg.VERIFICADO

    def test_la_cobertura_tambien_se_prueba_con_lo_que_cita(self):
        s = vg.sello_de_la_evidencia(CON_NORMA, ["CO0701"], _revision(), None)
        assert s["estado"] == vg.VERIFICADO


def test_el_sello_no_llama_a_la_ia(monkeypatch):
    """Cero llamadas de más: ninguna pieza del sello puede tocar la IA."""
    from app.services import anthropic_endpoint

    def no_se_llama(*_a, **_k):
        raise AssertionError("el sello llamó a la IA")

    monkeypatch.setattr(anthropic_endpoint, "postear_async", no_se_llama)
    sop = _soportes(_cita())
    for escrito, codigos, revision in (
        (CON_NORMA, CLINICA, _revision()),
        (CON_NORMA, TARIFA, _revision()),
        (SIN_NORMA, TARIFA, _revision(total=0)),
        (CON_NORMA, CLINICA, _revision(_hallazgo("FOLIO_INVENTADO"))),
    ):
        assert vg.sello_de_la_evidencia(escrito, codigos, revision, sop)["estado"] in vg.SELLOS
