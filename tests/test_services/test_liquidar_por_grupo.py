"""El grupo quirúrgico escogido de la lista: los cinco componentes, 2026 y 2025.

27-10-2026. La calculadora nueva liquida un grupo sin tener el CUPS (como la
página de Arkangel). `liquidar_grupo` es el cuerpo de `liquidar_cirugia`; estas
pruebas cuidan que las dos den lo mismo, que las cifras reales de FAMISANAR
sigan exactas y que lo que la Circular no tarifa salga sin cifra.
"""

from __future__ import annotations

import re

import pytest

from app.services import tarifas_oficiales as TO
from app.services.ficha_liquidador import liquidar_grupo_por_anios
from app.services.liquidador_cirugias import (
    _grupo_de_cirugia,
    grupos_quirurgicos,
    liquidar_cirugia,
    liquidar_grupo,
    normalizar_grupo,
)
from app.services.tarifas_oficiales import tarifas_soat_2025, tarifas_soat_2026_completas


@pytest.fixture(autouse=True)
def _catalogos_limpios():
    TO.olvidar_catalogos_soat()
    yield
    TO.olvidar_catalogos_soat()


def _centena(v: float) -> int:
    return int((v + 50) // 100 * 100)


class TestNoCambiaLoDeAntes:
    @pytest.mark.parametrize("cups", ["740001", "471102"])
    def test_liquidar_cirugia_es_el_grupo_con_su_cups(self, cups):
        for pct in (0, -5, 10):
            cir = liquidar_cirugia(cups, pct)
            grupo = liquidar_grupo(_grupo_de_cirugia(cups), pct)
            assert {k: v for k, v in cir.items() if k not in ("cups", "descripcion_cups")} == grupo

    def test_los_valores_reales_de_famisanar(self):
        """Base del PC de cartera, regla de Yesid del 05-10-2026."""
        assert liquidar_grupo("08", -5)["total_pesos"] == 2_072_200  # cesárea 740001
        assert liquidar_grupo("07", -5)["total_pesos"] == 1_885_300  # apendicectomía 471102


class TestElGrupo08:
    """Grupo 08 a SOAT pleno: los cinco componentes contra la Circular 047."""

    CODIGOS = {
        "Derechos de sala de cirugía": "39210",
        "Honorarios del cirujano/ginecoobstetra": "39006",
        "Ayudantía quirúrgica": "39119",
        "Servicios del anestesiólogo": "39106",
        "Materiales, medicamentos, oxígeno y gases": "39303",
    }

    def test_los_cinco_componentes_con_su_codigo_y_su_cifra(self):
        d = liquidar_grupo("08")
        catalogo = tarifas_soat_2026_completas()
        assert [ln["concepto"] for ln in d["lineas"]] == list(self.CODIGOS)
        suma = 0.0
        for ln in d["lineas"]:
            assert ln["codigo_soat"] == self.CODIGOS[ln["concepto"]]
            uvb = catalogo[ln["codigo_soat"]][0]
            assert ln["uvb"] == uvb
            assert ln["valor_pesos"] == _centena(uvb * 12_110)
            suma += uvb
        assert d["total_uvb"] == round(suma, 2) == 180.12
        assert d["total_pesos"] == _centena(suma * 12_110) == 2_181_300

    def test_la_formula_de_cada_linea_rehace_su_valor(self):
        for ln in liquidar_grupo("08", -5)["lineas"]:
            cifras = re.findall(r"→ \$([\d.]+)", ln["formula"])
            assert int(cifras[-1].replace(".", "")) == ln["valor_pesos"]

    def test_2025_con_la_tabla_2025(self):
        """2025: cada línea es el valor que imprime la Circular 025 (decisión de Yesid del
        27-10-2026), la cuenta con la UVB va al lado, y el total es la suma de las líneas."""
        d = liquidar_grupo("08", 0, 2025)
        tabla = tarifas_soat_2025()
        suma_uvb = 0.0
        for ln in d["lineas"]:
            fila = tabla[ln["codigo_soat"]]
            assert ln["uvb"] == fila["uvb"]
            assert ln["valor_pesos"] == ln["valor_circular"] == fila["valor_circular"]
            assert ln["valor_formula"] == _centena(ln["uvb"] * 11_552)
            assert ln["pagina"] == fila["pagina"]
            suma_uvb += ln["uvb"]
        assert d["total_pesos"] == sum(ln["valor_pesos"] for ln in d["lineas"]) == 2_080_800
        assert d["total_con_la_uvb"] == _centena(suma_uvb * 11_552) == 2_080_700
        # 27-10-2026: el nombre de la circular, no la clave «CIRCULAR_025_2024».
        assert d["norma"] == "Manual Tarifario SOAT 2025 (Circular 025 de 2024)"


class TestLaCirugiaDe2025ConElValorImpreso:
    """Decisiones de Yesid del 27-10-2026 (registro del auditor, P-122):
    - el valor de 2025 es el que imprime la Circular 025 de 2024, con la cuenta al lado;
    - el total de una cirugía de 2025 es la suma de lo impreso para cada componente;
    - con porcentaje, a cada componente impreso se le aplica el % y se redondea a la
      centena como un código suelto, y el total es la suma de esas líneas.
    """

    def test_apendicectomia_grupo_07_al_0(self):
        """471102 (grupo 07): $735.300 + $391.700 + $103.300 + $230.900 + $432.000."""
        d = liquidar_grupo("07", 0, 2025)
        assert [ln["valor_pesos"] for ln in d["lineas"]] == [
            735_300,
            391_700,
            103_300,
            230_900,
            432_000,
        ]
        assert d["total_pesos"] == 1_893_200
        # La cuenta con las UVB sumadas (163,88 × $11.552 → $1.893.100) va al lado.
        assert d["total_con_la_uvb"] == _centena(163.88 * 11_552) == 1_893_100
        assert d["estado"] == "difiere_de_la_circular"
        assert "valor impreso" in d["nota"] and "27-10-2026" in d["nota"]
        assert "suma de las UVB" not in d["total_rotulo"]

    def test_apendicectomia_grupo_07_a_menos_16(self):
        """Cada línea: lo impreso × 84 % a la centena; el total, la suma.
        $617.700 + $329.000 + $86.800 + $194.000 + $362.900 = $1.590.400."""
        d = liquidar_grupo("07", -16, 2025)
        for ln in d["lineas"]:
            esperado = TO.pactado_soat(ln["valor_circular"], -16)
            assert ln["valor_pesos"] == ln["valor_circular_con_porcentaje"] == esperado
        assert [ln["valor_pesos"] for ln in d["lineas"]] == [
            617_700,
            329_000,
            86_800,
            194_000,
            362_900,
        ]
        assert d["total_pesos"] == 1_590_400

    def test_la_linea_de_materiales_39303_a_menos_5(self):
        """La Circular imprime $432.000; × 95 % = $410.400. La cuenta da $410.300."""
        ln = next(
            x for x in liquidar_grupo("07", -5, 2025)["lineas"] if x["codigo_soat"] == "39303"
        )
        assert ln["valor_circular"] == 432_000
        assert ln["valor_pesos"] == ln["valor_circular_con_porcentaje"] == 410_400
        assert ln["valor_formula"] == 410_300
        assert ln["difiere_de_la_circular"] is True

    def test_cesarea_grupo_08(self):
        assert liquidar_grupo("08", 0, 2025)["total_pesos"] == 2_080_800
        assert liquidar_grupo("08", -5, 2025)["total_pesos"] == 1_976_800

    @pytest.mark.parametrize("pct", [0, -5, -16, 12])
    def test_en_2025_el_total_cuadra_peso_a_peso_con_las_lineas(self, pct):
        for g in grupos_quirurgicos():
            d = liquidar_grupo(g["grupo"], pct, 2025)
            lineas = [ln for ln in d["lineas"] if ln["disponible"]]
            assert d["total_pesos"] == sum(ln["valor_pesos"] for ln in lineas), g
            # 28-10-2026: el total lleva el sello si SU cifra no es la de su cuenta y
            # además algún componente difiere de la suya (grupo 03 al 0 %: $625.000 las
            # dos, sin sello; grupo 04 al 0 %: ninguna línea difiere, sin sello).
            difiere = d["total_pesos"] != d["total_con_la_uvb"] and any(
                ln["difiere_de_la_circular"] for ln in lineas
            )
            assert d["estado"] == ("difiere_de_la_circular" if difiere else "verificado"), g

    def test_la_formula_del_total_rehace_la_suma(self):
        d = liquidar_grupo("07", -16, 2025)
        assert "$1.590.400" in d["formula_total"]
        for ln in d["lineas"]:
            assert f"${ln['valor_pesos']:,}".replace(",", ".") in d["formula_total"]

    def test_2026_sigue_con_la_suma_de_las_uvb(self):
        """2026 no cambia: el total sale de la suma de las UVB (Circular 047)."""
        d = liquidar_grupo("07", -5, 2026)
        assert d["total_pesos"] == 1_885_300
        assert d["estado"] == "verificado"
        assert all(ln.get("valor_circular") is None for ln in d["lineas"])

    def test_por_anios_trae_el_estado_del_total(self):
        d = liquidar_grupo_por_anios("07", 0, 2025)
        a25 = next(a for a in d["por_anio"] if a["anio"] == 2025)
        assert a25["estado"] == "difiere_de_la_circular" and a25["total_pesos"] == 1_893_200
        a26 = next(a for a in d["por_anio"] if a["anio"] == 2026)
        assert a26["estado"] == "verificado"


TO_UVB_2025 = 11_552


def _nota_neutra(total: int, uvb: int, pct: float, cuenta: int) -> str:
    """La nota del total de 2025 cuando ninguna línea difiere de su cuenta."""

    def pesos(v: int) -> str:
        return "$" + f"{v:,}".replace(",", ".")

    if pct:
        signo = "+" if pct > 0 else "−"
        num = f"{abs(pct):g}".replace(".", ",")
        con = f", con SOAT {signo}{num} %,"
    else:
        con = ""
    return (
        f"La suma de las líneas, cada una redondeada a la centena, da {pesos(total)}; las "
        f"UVB sumadas por {pesos(uvb)}{con} dan {pesos(cuenta)}."
    )


class TestElSelloSoloCuandoLaCifraDifiere:
    """28-10-2026, revisión en contra: el sello «Impreso distinto de la cuenta»
    (estado «difiere_de_la_circular») salía junto a una cuenta que da la misma cifra.
    Una línea lo lleva solo si `valor_pesos` ≠ `valor_formula`; el total, solo si
    `total_pesos` ≠ `total_con_la_uvb`. La nota «la Circular imprime $X» se queda.

    Circular 025 de 2024, grupo 03 al 0 %: 39205 $260.100 (la cuenta da $260.200),
    39001 $155.400, 39101 $110.200 y 39301 $99.300 (la cuenta da $99.200), págs. 32 a
    34. Suma: $625.000; la cuenta con la suma de las UVB: 54,1 × $11.552 = $624.963,2
    → $625.000. El total no difiere, aunque dos líneas sí.
    """

    def test_grupo_03_al_0_el_total_no_lleva_el_sello(self):
        g = liquidar_grupo("03", 0, 2025)
        assert g["total_pesos"] == g["total_con_la_uvb"] == 625_000
        assert g["total_pesos"] == 260_100 + 155_400 + 110_200 + 99_300
        assert g["total_con_la_uvb"] == _centena(54.1 * 11_552)
        assert g["estado"] == "verificado"
        con_sello = [ln["codigo_soat"] for ln in g["lineas"] if ln.get("difiere_de_la_circular")]
        assert con_sello == ["39205", "39301"]

    def test_grupo_02_a_menos_16_la_linea_que_ya_no_difiere_no_lo_lleva(self):
        """39204 (pág. 34): impreso $211.000 × 84 % = $177.240 → $177.200; la cuenta,
        18,26 × $11.552 = $210.939,52 → $210.900 × 84 % = $177.156 → $177.200. Con el %
        dan lo mismo: sin sello. 39301 (pág. 34): $99.300 × 84 % = $83.412 → $83.400; la
        cuenta, 8,59 × $11.552 = $99.231,68 → $99.200 × 84 % = $83.328 → $83.300: sello.
        El total ($444.100, la cuenta $444.000) sí lo lleva."""
        g = liquidar_grupo("02", -16, 2025)
        lineas = {ln["codigo_soat"]: ln for ln in g["lineas"] if ln["disponible"]}
        assert (lineas["39204"]["valor_pesos"], lineas["39204"]["valor_formula"]) == (
            177_200,
            177_200,
        )
        assert lineas["39204"]["difiere_de_la_circular"] is False
        assert (lineas["39301"]["valor_pesos"], lineas["39301"]["valor_formula"]) == (
            83_400,
            83_300,
        )
        assert lineas["39301"]["difiere_de_la_circular"] is True
        assert (g["total_pesos"], g["total_con_la_uvb"]) == (444_100, 444_000)
        assert g["estado"] == "difiere_de_la_circular"

    @pytest.mark.parametrize("pct", [0, -5, -7.5, -8, -10, -12, -16, -20, -30, 5, 10, 12.5])
    def test_en_todos_los_grupos_el_sello_es_la_cifra(self, pct):
        """Barrido de los 16 grupos (28-10-2026, segunda revisión en contra): el total
        lleva el sello solo si su cifra no es la de su cuenta Y algún componente difiere
        de la suya. Si ninguno difiere y el total cambia solo por redondear cada línea a
        la centena, va sin sello y con la nota neutra que da las dos cifras."""
        uvb = TO_UVB_2025
        for grupo in (g["grupo"] for g in grupos_quirurgicos()):
            g = liquidar_grupo(grupo, pct, 2025)
            if not g["lineas"] or g["total_pesos"] is None:
                continue
            lineas = [ln for ln in g["lineas"] if ln["disponible"]]
            alguna = any(ln["difiere_de_la_circular"] for ln in lineas)
            total_difiere = g["total_pesos"] != g["total_con_la_uvb"]
            assert (g["estado"] == "difiere_de_la_circular") == (total_difiere and alguna), (
                grupo,
                pct,
            )
            neutra = _nota_neutra(g["total_pesos"], uvb, pct, g["total_con_la_uvb"])
            if total_difiere and not alguna:
                assert neutra in g["nota"], (grupo, pct, g["nota"])
                assert "Algún componente trae impreso" not in g["nota"], (grupo, pct)
            else:
                assert "cada una redondeada a la centena" not in g["nota"], (grupo, pct)
            if alguna:
                assert "Algún componente trae impreso" in g["nota"], (grupo, pct)
            for ln in lineas:
                assert ln["difiere_de_la_circular"] == (ln["valor_pesos"] != ln["valor_formula"]), (
                    grupo,
                    pct,
                    ln["codigo_soat"],
                )

    def test_grupo_04_al_0_sin_sello_y_con_la_nota_neutra(self):
        """Circular 025 de 2024, grupo 04 al 0 %: 39206 $331.100 (pág. 34), 39002 $187.700
        (pág. 32), 39102 $135.000 (pág. 33) y 39302 $186.200 (pág. 34); cada una es igual
        a su cuenta (28,66 × $11.552 = $331.080,32 → $331.100; 16,25 × $11.552 =
        $187.720 → $187.700; 11,69 × $11.552 = $135.042,88 → $135.000; 16,12 × $11.552 =
        $186.218,24 → $186.200). Suman $840.000; las UVB sumadas, 72,72 × $11.552 =
        $840.061,44 → $840.100. Ningún componente difiere: el total no lleva el sello."""
        g = liquidar_grupo("04", 0, 2025)
        lineas = [ln for ln in g["lineas"] if ln["disponible"]]
        assert [(ln["codigo_soat"], ln["valor_pesos"]) for ln in lineas] == [
            ("39206", 331_100),
            ("39002", 187_700),
            ("39102", 135_000),
            ("39302", 186_200),
        ]
        assert all(ln["valor_pesos"] == ln["valor_formula"] for ln in lineas)
        assert not any(ln["difiere_de_la_circular"] for ln in lineas)
        assert g["total_pesos"] == 840_000 == sum(ln["valor_pesos"] for ln in lineas)
        assert g["total_con_la_uvb"] == _centena(72.72 * 11_552) == 840_100
        assert g["estado"] == "verificado"
        assert (
            "La suma de las líneas, cada una redondeada a la centena, da $840.000; las UVB "
            "sumadas por $11.552 dan $840.100." in g["nota"]
        ), g["nota"]
        assert "Algún componente trae impreso" not in g["nota"]

    def test_grupo_04_a_menos_5_la_nota_dice_el_porcentaje(self):
        """Cada línea con −5 % a la centena: $314.500 + $178.300 + $128.300 + $176.900 =
        $798.000. La cuenta: $840.100 × 95 % = $798.095 → $798.100."""
        g = liquidar_grupo("04", -5, 2025)
        assert (g["total_pesos"], g["total_con_la_uvb"]) == (798_000, 798_100)
        assert g["estado"] == "verificado"
        assert (
            "La suma de las líneas, cada una redondeada a la centena, da $798.000; las UVB "
            "sumadas por $11.552, con SOAT −5 %, dan $798.100." in g["nota"]
        ), g["nota"]

    def test_por_anios_el_04_de_2025_va_sin_sello(self):
        d = liquidar_grupo_por_anios("04", 0, 2025)
        a25 = next(a for a in d["por_anio"] if a["anio"] == 2025)
        assert a25["estado"] == "verificado" and a25["total_pesos"] == 840_000
        assert "cada una redondeada a la centena" in d["nota"]

    def test_la_07_sigue_con_el_sello(self):
        """471102 (grupo 07) al 0 %: $1.893.200 impreso; la cuenta, $1.893.100."""
        g = liquidar_grupo("07", 0, 2025)
        assert (g["total_pesos"], g["total_con_la_uvb"]) == (1_893_200, 1_893_100)
        assert g["estado"] == "difiere_de_la_circular"

    def test_2026_no_cambia(self):
        assert liquidar_grupo("03", 0, 2026)["estado"] == "verificado"


class TestLoQueLaCircularNoTarifa:
    @pytest.mark.parametrize("grupo", ["02", "03", "04", "05"])
    def test_sin_ayudantia_en_los_grupos_02_a_05(self, grupo):
        ln = next(
            x for x in liquidar_grupo(grupo)["lineas"] if x["concepto"] == "Ayudantía quirúrgica"
        )
        assert ln["disponible"] is False and ln["valor_pesos"] is None
        assert "Grupo 06" in ln["motivo_no_disponible"]

    @pytest.mark.parametrize("grupo", ["20", "21", "22", "23"])
    def test_sin_materiales_en_los_especiales(self, grupo):
        d = liquidar_grupo(grupo)
        ln = next(x for x in d["lineas"] if x["concepto"].startswith("Materiales"))
        assert ln["disponible"] is False and ln["valor_pesos"] is None
        assert "20 a 23" in ln["motivo_no_disponible"]
        assert d["total_rotulo"].startswith("Total sin materiales")


class TestElSelector:
    def test_normalizar_grupo(self):
        assert normalizar_grupo("02") == normalizar_grupo("2") == normalizar_grupo(2) == "2"
        assert normalizar_grupo(" 08 ") == "8"
        for malo in ("1", "14", "19", "24", "abc", "", None):
            assert normalizar_grupo(malo) is None
        assert liquidar_grupo("14") is None

    def test_los_16_grupos_con_la_etiqueta_de_la_circular(self):
        grupos = grupos_quirurgicos()
        assert len(grupos) == 16
        catalogo = tarifas_soat_2026_completas()
        for i, g in enumerate(grupos):
            # 39000 «Grupo 02» … 39015 «Grupo especial 23» (Circular 047, págs. 41-42).
            assert catalogo[str(39000 + i)][2].lower() == g["etiqueta"].lower()


class TestLadoALado:
    def test_2026_y_2025(self):
        d = liquidar_grupo_por_anios("08", -5, 2026)
        assert [a["anio"] for a in d["por_anio"]] == [2026, 2025]
        assert d["por_anio"][0]["estado"] == "verificado"
        # 2025: algún componente del grupo 08 difiere de la cuenta: se usó lo impreso.
        assert d["por_anio"][1]["estado"] == "difiere_de_la_circular"
        assert d["por_anio"][0]["total_pesos"] == 2_072_200
        assert d["por_anio"][1]["total_pesos"] == 1_976_800

    def test_sin_tabla_2025_no_hay_cifra_2025(self, monkeypatch):
        monkeypatch.setattr(TO, "_RUTA_SOAT_2025", "/no/existe.json.gz")
        TO.olvidar_catalogos_soat()
        d = liquidar_grupo_por_anios("08", 0, 2026)
        a25 = next(a for a in d["por_anio"] if a["anio"] == 2025)
        assert a25["estado"] == "no_verificado"
        assert "total_pesos" not in a25 or a25.get("total_pesos") is None


class TestSinNingunComponente:
    """27-10-2026, revisión en contra: sin la tabla del año, `liquidar_grupo` daba un
    total de $0 (la suma de nada), y la pantalla lo pintaba como «$0» en negrilla."""

    def test_el_total_es_none_y_no_cero(self, monkeypatch):
        monkeypatch.setattr(TO, "_RUTA_SOAT_2025", "/no/existe.json.gz")
        TO.olvidar_catalogos_soat()
        d = liquidar_grupo("08", -5, 2025)
        assert all(not ln["disponible"] for ln in d["lineas"])
        assert d["total_pesos"] is None and d["total_uvb"] is None
        assert d["formula_total"] is None
        for ln in d["lineas"]:
            assert "no está cargada y verificada" in ln["motivo_no_disponible"]

    def test_la_cirugia_tampoco(self, monkeypatch):
        monkeypatch.setattr(TO, "_RUTA_SOAT_2025", "/no/existe.json.gz")
        TO.olvidar_catalogos_soat()
        assert liquidar_cirugia("471102", -5, 2025)["total_pesos"] is None


class TestLaNotaDeLaCirugia:
    def test_cita_la_circular_del_anio(self):
        assert "Circular 025 de 2024" in liquidar_grupo("08", 0, 2025)["nota"]
        assert "Manual Tarifario SOAT 2025" in liquidar_grupo("08", 0, 2025)["nota"]
        assert "Circular 047 de 2025" in liquidar_grupo("08", 0, 2026)["nota"]

    def test_la_diferencia_de_las_lineas_no_tiene_cota_falsa(self):
        nota = liquidar_grupo("08", -5, 2026)["nota"]
        assert "$100 a $200" not in nota and "algunos cientos de pesos" in nota
