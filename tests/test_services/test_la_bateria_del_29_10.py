"""Lo que mostró la batería del 29-10 (b2, con el #1031 fusionado): el N17-2.

Yesid, 29-10-2026: «dale, arregla lo del N17-2 y lo que necesites». El escrito
cerró con «SE SOLICITA RESPETUOSAMENTE UNA REVISIÓN CONJUNTA DE LA GLOSA EN MESA
DE AUDITORÍA MÉDICA» y salió LISTO: no le pedía a la entidad que levantara la
glosa. Ahora pide un segundo intento y, si la IA insiste, queda NO LISTO sin
tocarle el texto.

Las frases son las de la batería (casos inventados, sin pacientes).
"""

from __future__ import annotations

import pytest

from app.services.marcas_de_bloqueo import MARCAS_DE_BLOQUEO
from app.services.validador_dictamen import pide_el_levantamiento
from tests.test_services.test_la_tanda_de_la_bateria_28_10 import (
    GLOSA_N15,
    N15_2,
    _motor_con_la_ia_de_mentiras,
)

# El cierre del N17-2, pegado a un escrito que sí refuta el artículo del N15
# (así la única regla que salta es la de la petición).
SIN_PETICION = N15_2.replace(
    "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.",
    "SE SOLICITA RESPETUOSAMENTE UNA REVISIÓN CONJUNTA DE LA GLOSA EN MESA DE AUDITORÍA "
    "MÉDICA, Y SE OFRECE PONER A DISPOSICIÓN LA HISTORIA CLÍNICA Y LOS RIPS RELEVANTES.",
)

_MARCA = "⛔ EL ESCRITO NO PIDE EL LEVANTAMIENTO DE LA GLOSA"


class TestPideElLevantamiento:
    def test_el_n17_2_no_lo_pide(self):
        assert not pide_el_levantamiento(SIN_PETICION)

    @pytest.mark.parametrize(
        "escrito,ratificacion",
        [
            (N15_2, False),
            ("ESE HUS NO ACEPTA LA GLOSA… SOLICITA LEVANTAR LA GLOSA EN SU TOTALIDAD.", False),
            ("ESE HUS NO ACEPTA LA GLOSA… SE SOLICITA FIJAR FECHA DE CONCILIACIÓN.", True),
            ("ESE HUS ACEPTA LA GLOSA POR VALOR DE $ 30.000.", False),  # nada que pedir
            ("", False),  # de eso se ocupa `argumento_vacio`
        ],
    )
    def test_si_lo_pide_o_no_hay_que_pedir(self, escrito, ratificacion):
        assert pide_el_levantamiento(escrito, ratificacion)

    def test_la_conciliacion_solo_vale_en_la_ratificacion(self):
        escrito = "ESE HUS NO ACEPTA LA GLOSA… SE SOLICITA FIJAR FECHA DE CONCILIACIÓN."
        assert not pide_el_levantamiento(escrito)

    def test_la_marca_deja_el_escrito_no_listo(self):
        assert any(m in _MARCA for m, _ in MARCAS_DE_BLOQUEO)


class TestElMotorCompleto:
    async def _analizar(self, monkeypatch, escritos):
        from app.models.schemas import GlosaInput

        servicio, llamadas = _motor_con_la_ia_de_mentiras(monkeypatch, escritos)
        data = GlosaInput(
            eps="COMPENSAR", etapa="INICIAL", tabla_excel=GLOSA_N15, valor_aceptado="0"
        )
        r = await servicio.analizar(data, "", contratos_db={})
        return r, llamadas

    async def test_si_insiste_queda_no_listo_sin_tocar_el_texto(self, monkeypatch):
        r, llamadas = await self._analizar(monkeypatch, [SIN_PETICION])
        assert len(llamadas) >= 2, "pide el segundo intento"
        assert "LEVANTAMIENTO DE LA GLOSA" in llamadas[1]
        assert _MARCA in r.dictamen
        assert "REVISIÓN CONJUNTA DE LA GLOSA EN MESA DE AUDITORÍA" in r.dictamen
        assert r.bloqueado_para_radicar

    async def test_si_lo_corrige_en_el_segundo_intento_sale_sin_la_marca(self, monkeypatch):
        r, llamadas = await self._analizar(monkeypatch, [SIN_PETICION, N15_2])
        assert len(llamadas) >= 2
        assert _MARCA not in r.dictamen

    async def test_control_con_la_peticion_no_pide_nada_de_mas(self, monkeypatch):
        r, llamadas = await self._analizar(monkeypatch, [N15_2])
        assert _MARCA not in r.dictamen
        assert all("levantamiento de la glosa." not in u for u in llamadas[1:])


# ── P-140 (Yesid, 28-10-2026: «si es necesario claro») ──────────────────────
_CITA_VIEJA = "LOS SERVICIOS DE SALUD DEBEN PRESTARSE DE MANERA COMPLETA"
_CITA_OFICIAL = (
    "LOS SERVICIOS Y TECNOLOGÍAS DE SALUD DEBERÁN SER SUMINISTRADOS DE MANERA COMPLETA PARA "
    "PREVENIR, PALIAR O CURAR LA ENFERMEDAD"
)


def _co_g05() -> str:
    import json
    from pathlib import Path

    raiz = Path(__file__).resolve().parents[2]
    banco = json.loads((raiz / "data" / "plantillas_hus_base.json").read_text(encoding="utf-8"))
    return next(p for p in banco["plantillas"] if p["codigo_glosa"] == "CO-G05")["argumento"]


class TestP140ElArticulo8:
    def test_la_co_g05_cita_el_texto_oficial(self):
        texto = _co_g05()
        assert _CITA_OFICIAL in texto
        assert _CITA_VIEJA not in texto

    def test_el_revisor_de_citas_ya_no_la_frena(self):
        from app.services.citation_verifier import verificar_citas

        r = verificar_citas(_co_g05(), "NUEVA EPS")
        assert not [i for i in r["issues"] if i.get("severidad") == "ALTA"], r["issues"]

    def test_la_cita_vieja_sigue_frenada(self):
        from app.services.citation_verifier import verificar_citas

        vieja = _co_g05().replace(
            "LOS SERVICIOS Y TECNOLOGÍAS DE SALUD DEBERÁN SER SUMINISTRADOS",
            "LOS SERVICIOS DE SALUD DEBEN PRESTARSE",
        )
        r = verificar_citas(vieja, "NUEVA EPS")
        assert any(i.get("tipo") == "CITA_LITERAL_FALSA" for i in r["issues"])

    def test_la_parafrasis_no_se_frena(self):
        from app.services.citation_verifier import verificar_citas

        escrito = (
            "ESE HUS NO ACEPTA LA GLOSA CO0101, DADO QUE EL PRINCIPIO DE INTEGRALIDAD (ART. 8 "
            "LEY 1751 DE 2015) PROHÍBE FRAGMENTAR LA ATENCIÓN. SE SOLICITA EL LEVANTAMIENTO DE "
            "LA GLOSA."
        )
        assert not [
            i
            for i in verificar_citas(escrito, "NUEVA EPS")["issues"]
            if i.get("severidad") == "ALTA"
        ]

    def test_la_co_g05_vieja_de_la_base_no_se_sirve(self):
        from app.services.few_shot_gold import FRASES_RETIRADAS_DEL_BANCO

        assert _CITA_VIEJA in FRASES_RETIRADAS_DEL_BANCO
        assert not any(f in _co_g05() for f in FRASES_RETIRADAS_DEL_BANCO)
