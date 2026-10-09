"""Tests del catálogo oficial de tarifas HUS + SOAT 2026."""

import pytest

from app.services.tarifas_oficiales import (
    TARIFAS_PROPIAS_HUS,
    TARIFAS_SOAT_2026,
    buscar_tarifa_propia_hus,
    buscar_tarifa_soat_2026,
    contexto_tarifa_oficial,
    tarifa_a_banner_dict,
)


class TestBuscarTarifaPropiaHUS:
    def test_electrofisiologico_caso_user(self):
        """CUPS 372301H — caso específico que el user pidió."""
        r = buscar_tarifa_propia_hus("372301H")
        assert r is not None
        assert r["valor_pesos_2026"] == 2_601_000
        assert r["factor_smdlv"] == 44.56
        assert r["norma"] == "RES_124_2026"

    def test_cardioversion(self):
        r = buscar_tarifa_propia_hus("996101H")
        assert r["valor_pesos_2026"] == 836_200

    def test_consulta_primera_vez_electrofisiologia(self):
        r = buscar_tarifa_propia_hus("890202H1")
        assert r["valor_pesos_2026"] == 109_000
        assert r["factor_smdlv"] == 1.86

    def test_no_encontrado_devuelve_none(self):
        assert buscar_tarifa_propia_hus("ZZZ999") is None
        assert buscar_tarifa_propia_hus("") is None
        assert buscar_tarifa_propia_hus(None) is None

    def test_case_insensitive(self):
        r = buscar_tarifa_propia_hus("372301h")
        assert r is not None
        assert r["valor_pesos_2026"] == 2_601_000


class TestBuscarTarifaSOAT:
    def test_acetaminofen(self):
        r = buscar_tarifa_soat_2026("19001")
        assert r["factor_uvb"] == 5.93
        assert r["valor_pesos_2026"] == 71_800

    def test_no_encontrado(self):
        assert buscar_tarifa_soat_2026("999999") is None


class TestContextoTarifaOficial:
    def test_contiene_valor_y_factor(self):
        txt = contexto_tarifa_oficial("372301H")
        assert "$2.601.000" in txt  # a la colombiana (08-10-2026, ver `_pesos`)
        assert "44.56" in txt
        assert "Res. 124" in txt or "124/2026" in txt

    def test_soat_incluye_formula(self):
        txt = contexto_tarifa_oficial("19001")
        assert "5.93" in txt
        assert "$12,110" in txt or "12.110" in txt

    def test_vacio_si_no_encontrado(self):
        assert contexto_tarifa_oficial("ZZZ") == ""
        assert contexto_tarifa_oficial("") == ""


class TestTarifaABannerDict:
    def test_hus_devuelve_banner_compatible(self):
        d = tarifa_a_banner_dict("372301H")
        assert d is not None
        assert d["codigo_cups"] == "372301H"
        assert d["valor_pactado"] == 2_601_000
        assert d["tipo_tarifa"] == "VALOR_FIJO"
        assert "TARIFA PROPIA HUS" in d["modalidad"]
        assert "054" in d["contrato_numero"]

    def test_soat_devuelve_banner(self):
        d = tarifa_a_banner_dict("19001")
        assert d is not None
        assert d["valor_pactado"] == 71_800
        assert "SOAT PLENO" in d["modalidad"]

    def test_no_encontrado(self):
        assert tarifa_a_banner_dict("ZZZ") is None


class TestIntegridad:
    def test_todos_los_valores_son_positivos(self):
        for k, (factor, valor, desc, norma) in TARIFAS_PROPIAS_HUS.items():
            assert factor > 0, f"{k}: factor {factor}"
            assert valor > 0, f"{k}: valor {valor}"
            assert desc, f"{k}: sin descripcion"

    def test_todas_las_soat_son_positivas(self):
        for k, (factor, valor, desc, norma) in TARIFAS_SOAT_2026.items():
            assert factor > 0
            assert valor > 0

    def test_cobertura_minima(self):
        """Sanity: debe haber al menos 50 CUPS propios y 3 SOAT."""
        assert len(TARIFAS_PROPIAS_HUS) >= 50
        assert len(TARIFAS_SOAT_2026) >= 3


class TestElCatalogoAntesQueLaSubespecialidad:
    """09-10-2026, decisión de Yesid: con un CUPS sin sufijo rige la fila del
    catálogo institucional (TARIFAS_HUS), no la variante de una subespecialidad
    (H1, H2…) de la tabla escrita a mano. Antes, el 890202 («consulta de
    primera vez por otras especialidades») salía como electrofisiología."""

    @pytest.mark.parametrize(
        "cups, codigo_ips, valor",
        [
            ("890202", "890202H", 254_500),
            ("890302", "890302H", 254_500),
            ("890402", "890402H", 103_900),
            ("908859", "908859H", 1_330_700),
        ],
    )
    def test_los_cuatro_cups_toman_el_catalogo(self, cups, codigo_ips, valor):
        r = buscar_tarifa_propia_hus(cups)
        assert (r["codigo_ips"], r["valor_pesos_2026"]) == (codigo_ips, valor)

    def test_el_codigo_exacto_de_la_subespecialidad_se_respeta(self):
        r = buscar_tarifa_propia_hus("890202H1")
        assert (r["codigo_ips"], r["valor_pesos_2026"]) == ("890202H1", 109_000)

    def test_todo_cups_del_catalogo_da_el_valor_del_catalogo(self):
        """Ningún CUPS sin sufijo puede salir con un valor distinto del de su
        fila en el catálogo (la tabla escrita a mano y el catálogo coinciden en
        los 54 códigos que tienen en común)."""
        from app.services.tarifas_oficiales import tarifas_propias_hus_completas

        catalogo = tarifas_propias_hus_completas()
        assert catalogo, "sin el catálogo esta prueba no prueba nada"
        distintos = [
            c
            for c, fila in catalogo.items()
            if buscar_tarifa_propia_hus(c)["valor_pesos_2026"] != int(fila["valor"])
        ]
        assert distintos == []

    def test_sin_fila_en_el_catalogo_queda_la_subespecialidad(self, monkeypatch):
        import app.services.tarifas_oficiales as to

        monkeypatch.setattr(to, "tarifas_propias_hus_completas", lambda: {})
        r = buscar_tarifa_propia_hus("890202")
        assert r["codigo_ips"] == "890202H1"


class TestLaDescripcionDelCatalogo:
    """09-10-2026 (revisión): la fila del 890302 (consulta de CONTROL) trae la
    descripción del 890202 («PRIMERA VEZ»), y el texto fijo que se radica decía
    que el hospital tarifa una consulta de control como de primera vez."""

    def test_el_890302_se_nombra_con_su_descripcion_oficial(self):
        from app.services.tarifas_oficiales import frase_de_la_tarifa_institucional

        r = buscar_tarifa_propia_hus("890302")
        assert "CONTROL" in r["descripcion"] and "PRIMERA VEZ" not in r["descripcion"]
        assert r["valor_pesos_2026"] == 254_500  # el valor no se toca
        frase = frase_de_la_tarifa_institucional("CUPS 890302 - CONSULTA DE CONTROL")
        assert "PRIMERA VEZ" not in frase and "$254.500" in frase

    def test_ninguna_consulta_de_control_sale_como_de_primera_vez(self):
        """La regla general detrás del caso: el tipo de consulta del CUPS
        (primera vez / control) no puede contradecir la descripción oficial."""
        from app.services.cups_soat_service import descripcion_cups
        from app.services.tarifas_oficiales import tarifas_propias_hus_completas

        mal = [
            c
            for c in tarifas_propias_hus_completas()
            if "CONTROL" in (descripcion_cups(c[:6]) or "").upper()
            and "PRIMERA VEZ" in buscar_tarifa_propia_hus(c)["descripcion"].upper()
        ]
        assert mal == []
