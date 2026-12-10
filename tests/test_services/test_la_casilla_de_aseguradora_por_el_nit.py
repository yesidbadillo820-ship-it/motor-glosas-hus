"""P-73 (Yesid, 09-12-2026, G-73: «R: de acuerdo con las 54. Hágalas con su prueba y en
PR en borrador»). Lo propuesto: «Que la sugerencia salga del NIT de la ficha de
entidades (como OT-13), con las ARL y las aseguradoras; el gestor la sigue pudiendo
cambiar».

La casilla EPS / ASEGURADORA de la mesa de conciliación decide la frase del acta
(MC-15). Antes miraba solo SEGUROS o ASEGURADORA en la razón social. Ahora manda el
nombre que la ficha de entidades tiene para el NIT de la mesa y, si no está, la razón
social, las dos con la regla única del motor para aseguradoras y ARL (MG-30).

Los NIT de aquí son de prueba: la ficha se reemplaza por un diccionario.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.services import mesa_conciliacion as mesa
from app.services.glosa_service import es_aseguradora_o_arl

FICHA_DE_PRUEBA = {
    "900000001": "SEGUROS DE VIDA SURAMERICANA S.A. ARL",
    "900000002": "NUEVA EPS S.A.",
    "900000003": "LA PREVISORA S.A.",
}


@pytest.fixture(autouse=True)
def ficha(monkeypatch):
    monkeypatch.setattr(
        "app.services.radicacion_entidades.entidad_por_nit",
        lambda nit: FICHA_DE_PRUEBA.get(str(nit or "").strip()),
    )


class TestPorElNit:
    def test_la_arl_de_la_ficha_es_aseguradora(self):
        s = mesa.sugerencia_del_tipo_de_entidad("SURA", "900000001")
        assert s == {
            "tipo": "ASEGURADORA",
            "por": "ficha",
            "nombre_en_la_ficha": "SEGUROS DE VIDA SURAMERICANA S.A. ARL",
        }

    def test_manda_la_ficha_aunque_la_razon_social_diga_otra_cosa(self):
        s = mesa.sugerencia_del_tipo_de_entidad("NUEVA EPS SEGUROS (mal escrita)", "900000002")
        assert s["tipo"] == "EPS" and s["por"] == "ficha"

    def test_el_nombre_corto_de_la_ficha(self):
        assert mesa.tipo_de_entidad_sugerido("", "900000003") == "ASEGURADORA"

    def test_sin_el_nit_en_la_ficha_va_la_razon_social(self):
        s = mesa.sugerencia_del_tipo_de_entidad("MAPFRE COLOMBIA", "999999999")
        assert s == {"tipo": "ASEGURADORA", "por": "razon_social", "nombre_en_la_ficha": ""}


class TestLaRazonSocialConLaReglaUnica:
    @pytest.mark.parametrize(
        "razon_social,tipo",
        [
            # Las que P-73 encontró como EPS:
            ("ARL SURA", "ASEGURADORA"),
            ("ARL COLMENA", "ASEGURADORA"),
            ("ARL POSITIVA", "ASEGURADORA"),
            ("POSITIVA", "ASEGURADORA"),
            ("LA PREVISORA S.A.", "ASEGURADORA"),
            ("MAPFRE", "ASEGURADORA"),
            ("MUNDIAL", "ASEGURADORA"),
            ("ALLIANZ", "ASEGURADORA"),
            ("SEGUROS BOLÍVAR", "ASEGURADORA"),
            ("BOLÍVAR", "ASEGURADORA"),
            ("SOLIDARIA", "ASEGURADORA"),
            ("LA EQUIDAD", "ASEGURADORA"),
            # Y la que salía ASEGURADORA:
            ("INSTITUTO DE SEGUROS SOCIALES", "EPS"),
            # Las EPS siguen siendo EPS:
            ("EPS SURAMERICANA S.A.", "EPS"),
            ("SALUD BOLIVAR EPS", "EPS"),
            ("ASOCIACION MUTUAL SER EMPRESA SOLIDARIA DE SALUD ESS", "EPS"),
            ("NUEVA EPS S.A.", "EPS"),
        ],
    )
    def test_la_sugerencia(self, razon_social, tipo):
        assert mesa.tipo_de_entidad_sugerido(razon_social) == tipo

    def test_el_iss_tampoco_es_aseguradora_para_la_extemporaneidad(self):
        """La misma regla decide la extemporaneidad (MG-30): el ISS era el seguro
        social público, no una compañía de seguros."""
        assert es_aseguradora_o_arl("INSTITUTO DE SEGUROS SOCIALES") is False


class TestLaMesa:
    def test_sin_escoger_manda_la_ficha(self):
        class M:
            razon_social = "SURA"
            nit = "900000001"
            tipo_entidad = None

        assert mesa.tipo_de_entidad(M) == "ASEGURADORA"
        M.tipo_entidad = "EPS"
        assert mesa.tipo_de_entidad(M) == "EPS", "lo que escoge el gestor sigue mandando"

    def test_la_pantalla_sabe_de_donde_salio(self):
        class M:
            razon_social = "SURA"
            nit = "900000001"
            tipo_entidad = None

        d = mesa.datos_del_tipo_de_entidad(M)
        assert d["tipo_entidad_sugerido"] == "ASEGURADORA"
        assert d["tipo_entidad_sugerido_por"] == "ficha"
        assert d["tipo_entidad"] == "" and d["tipo_entidad_efectivo"] == "ASEGURADORA"

    def test_la_casilla_dice_si_salio_de_la_ficha(self):
        html = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(
            encoding="utf-8"
        )
        assert "MESA.tipo_entidad_sugerido_por === 'ficha'" in html
        assert "'Según la ficha de entidades ('" in html
