"""La ficha del liquidador: cada cifra de la pantalla sale de una fuente y se rehace.

27-10-2026. Yesid pidió rehacer «Consulta Normativa y Liquidador de Tarifas» con
la estructura de la página de Arkangel, «con las cifras del motor citadas» y
2025 al lado de 2026 sacado de las fuentes oficiales. Estas pruebas cuidan que:

  - ninguna cifra se escriba a mano: la UVB, el ejemplo, los frecuentes y los
    topes se rehacen aquí con la fórmula y los catálogos;
  - 2025 se calcule con la tabla de 2025 (Circular 025 de 2024) y nunca con la
    de 2026; y que, si falta, diga «no verificado» y no invente;
  - los conteos salgan de los datos, no de un resumen viejo.
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal

import pytest

from app.services import ficha_liquidador as FL
from app.services import tarifas_oficiales as TO
from app.services import uvb as U
from app.services.formula_tarifa import cop
from app.services.tarifas_oficiales import (
    tarifas_propias_hus_completas,
    tarifas_soat_2025,
    tarifas_soat_2026_completas,
)
from app.services.uvb import UVB_2025, UVB_2026, calcular_valor_pesos


@pytest.fixture(autouse=True)
def _catalogos_limpios():
    TO.olvidar_catalogos_soat()
    yield
    TO.olvidar_catalogos_soat()


@pytest.fixture
def ficha():
    return FL.armar_ficha(date(2026, 10, 27))


def _anio(lista, anio):
    return next(x for x in lista if x["anio"] == anio)


def _centena(v: float) -> int:
    return int((v + 50) // 100 * 100)


class TestLasUnidades:
    def test_la_uvb_de_cada_anio_es_la_de_uvb_py(self, ficha):
        assert _anio(ficha["anios"], 2026)["uvb"] == UVB_2026
        assert _anio(ficha["anios"], 2025)["uvb"] == UVB_2025

    def test_las_uvb_verificadas_con_su_resolucion(self):
        """Res. MinHacienda 3488 de 2025 y 3914 de 2024 (citadas por MinSalud)."""
        assert UVB_2026 == 12_110 and UVB_2025 == 11_552
        assert "3488" in U.FUENTE_UVB_POR_VIGENCIA[2026]
        assert "3914" in U.FUENTE_UVB_POR_VIGENCIA[2025]

    def test_2024_no_se_carga_sin_su_tabla(self):
        """La UVB 2024 existe ($10.951), pero sin la tabla de 2024 no sirve para liquidar."""
        assert not U.anio_con_uvb_propia(2024)

    def test_2025_tiene_uvb_y_no_smdlv(self):
        assert U.anio_con_uvb_propia(2025)
        assert not U.anio_con_smdlv_propio(2025)
        assert not U.anio_con_unidad_propia(2025)
        assert U.anio_con_unidad_propia(2026)

    def test_el_smdlv_sale_aproximado(self, ficha):
        assert _anio(ficha["anios"], 2026)["smdlv_estado"] == "aproximado"
        assert _anio(ficha["anios"], 2025)["smdlv_estado"] == "sin_dato"


class TestElEjemplo39145:
    """La consulta de urgencias: Circular 047, pág. 43 (7,44) y Circular 025, pág. 34 (7,43)."""

    def test_2026_contra_la_formula(self, ficha):
        v = _anio(ficha["ejemplo"]["valores"], 2026)
        uvb = tarifas_soat_2026_completas()["39145"][0]
        assert v["uvb"] == uvb == 7.44
        assert v["valor_pesos"] == _centena(7.44 * 12_110) == 90_100
        assert v["estado"] == "verificado"

    def test_2025_con_el_valor_impreso_y_la_cuenta_al_lado(self, ficha):
        """Decisión de Yesid del 27-10-2026 («El que imprime la Circular»): la Circular
        025 imprime $85.900 (pág. 34) y se usa ese; la cuenta 7,43 × $11.552 da $85.800."""
        v = _anio(ficha["ejemplo"]["valores"], 2025)
        assert v["uvb"] == tarifas_soat_2025()["39145"]["uvb"] == 7.43
        assert v["valor_pesos"] == v["valor_circular"] == 85_900
        assert v["valor_formula"] == _centena(7.43 * 11_552) == 85_800
        assert v["estado"] == "difiere_de_la_circular"
        assert v["nota"] == (
            "La Circular 025 de 2024 imprime $85.900 para este código (pág. 34). Se usa el "
            "valor impreso en la Circular 025 de 2024 (decisión del auditor del 27-10-2026); "
            "la cuenta con la UVB da $85.800."
        )

    def test_con_porcentaje_el_porcentaje_va_sobre_lo_impreso(self):
        """−5 %: $85.900 × 95 % = $81.605 → $81.600 (la cuenta: $81.500)."""
        v = FL.valor_soat_por_anio("39145", 2025, -5)
        assert v["valor_pesos"] == v["valor_circular_con_porcentaje"] == 81_600
        assert v["valor_formula"] == 81_500
        assert v["formula"].endswith("→ $81.600")
        assert "la cuenta con la UVB da $81.500" in v["nota"]

    def test_un_codigo_en_que_coinciden(self):
        """21401: 15,90 × $11.552 = $183.676,8 → $183.700, lo mismo que imprime."""
        v = FL.valor_soat_por_anio("21401", 2025)
        assert v["valor_pesos"] == v["valor_formula"] == v["valor_circular"] == 183_700
        assert v["estado"] == "verificado" and v["nota"] is None

    def test_la_fila_de_datos_clave_dice_las_dos_cifras(self, ficha):
        fila = next(f for f in ficha["datos_clave"] if "39145" in f["dato"])
        assert _anio(fila["valores"], 2026)["texto"] == "7,44 UVB = $90.100"
        c25 = _anio(fila["valores"], 2025)
        assert "$85.900" in c25["texto"] and "$85.800" not in c25["texto"]
        assert "la cuenta con la UVB da $85.800" in c25["nota"]


class TestLosFrecuentes:
    def test_cada_codigo_existe_y_su_cifra_es_la_de_la_formula(self, ficha):
        catalogo = tarifas_soat_2026_completas()
        for f in ficha["frecuentes"]:
            assert f["codigo"] in catalogo, f["codigo"]
            v = _anio(f["valores"], 2026)
            assert v["valor_pesos"] == calcular_valor_pesos(catalogo[f["codigo"]][0], 2026)

    def test_la_formula_escrita_rehace_la_cifra(self, ficha):
        for f in ficha["frecuentes"]:
            v = _anio(f["valores"], 2026)
            m = re.match(r"([\d,]+) UVB × \$([\d.]+) = \$([\d.,]+) → \$([\d.]+)", v["formula"])
            assert m, v["formula"]
            uvb = float(m.group(1).replace(",", "."))
            unidad = int(m.group(2).replace(".", ""))
            assert unidad == UVB_2026
            assert int(m.group(4).replace(".", "")) == _centena(uvb * unidad) == v["valor_pesos"]

    def test_2025_sale_de_la_tabla_2025_no_de_la_uvb_de_2026(self, ficha):
        tabla = tarifas_soat_2025()
        for f in ficha["frecuentes"]:
            v = _anio(f["valores"], 2025)
            assert v["uvb"] == tabla[f["codigo"]]["uvb"]
            assert v["valor_pesos"] == tabla[f["codigo"]]["valor_circular"]
            assert v["valor_formula"] == _centena(tabla[f["codigo"]]["uvb"] * UVB_2025)

    def test_la_sala_especial_38525_es_la_uci(self, ficha):
        """El catálogo decía «Sala especial QUEMADOS»; en la pág. 41 es la UCI."""
        f = next(x for x in ficha["frecuentes"] if x["codigo"] == "38525")
        assert "QUEMADOS" not in (f["descripcion"] or "")
        assert "CUIDADO INTENSIVO" in (f["seccion"] or "")


def _espiar_la_uvb(monkeypatch) -> list[int]:
    """Anota el año de cada cuenta en pesos.

    27-10-2026, revisión en contra: el espía estaba en `FL.calcular_valor_pesos`, y
    las cuentas de 2025 pasan por `formula_tarifa` y `liquidador_cirugias`, que no
    lo llaman. Toda cuenta en pesos llega a `uvb.calcular_valor_pesos`, que pide la
    UVB con `uvb.valor_uvb_vigente`: el espía va ahí.
    """
    llamadas: list[int] = []
    real = U.valor_uvb_vigente

    def espia(anio=2026):
        llamadas.append(anio)
        return real(anio)

    monkeypatch.setattr(U, "valor_uvb_vigente", espia)
    return llamadas


class TestSinLaTabla2025:
    def test_el_espia_si_ve_las_cuentas_de_2025(self, monkeypatch):
        """Con la tabla, el espía ve 2025: si no lo viera, la prueba de abajo no probaría nada."""
        llamadas = _espiar_la_uvb(monkeypatch)
        FL.armar_ficha(date(2026, 10, 27))
        assert 2025 in llamadas and 2026 in llamadas

    def test_dice_no_verificado_y_no_calcula_con_la_de_2026(self, monkeypatch):
        """Mandamiento 12: la lógica, con la tabla de 2025 ausente."""
        monkeypatch.setattr(TO, "_RUTA_SOAT_2025", "/no/existe/soat_uvb_2025.json.gz")
        TO.olvidar_catalogos_soat()
        llamadas = _espiar_la_uvb(monkeypatch)
        ficha = FL.armar_ficha(date(2026, 10, 27))
        assert _anio(ficha["anios"], 2025)["tabla_cargada"] is False
        for f in ficha["frecuentes"]:
            v = _anio(f["valores"], 2025)
            assert v["estado"] == "no_verificado"
            assert v["valor_pesos"] is None and v["uvb"] is None
        assert 2025 not in llamadas
        assert TO.tarifas_soat_por_anio(2025) == {}

    def test_sin_la_uvb_2025_tampoco(self, monkeypatch):
        monkeypatch.setattr(U, "UVB_POR_VIGENCIA", {2026: UVB_2026})
        v = FL.valor_soat_por_anio("39145", 2025)
        assert v["estado"] == "no_verificado" and v["valor_pesos"] is None
        assert TO.tarifas_soat_por_anio(2025) == {}

    def test_un_codigo_que_no_esta_en_2025(self):
        """El 23106: la Circular 025 pone «-» (pág. 20). «Sin código», no un valor."""
        v = FL.valor_soat_por_anio("23106", 2025)
        assert v["estado"] == "sin_codigo" and v["valor_pesos"] is None

    def test_el_19646_con_el_valor_impreso_y_la_uvb_ilegible(self):
        """Circular 025, pág. 11: la UVB se ve «0,72» con un «1» debajo; imprime $8.300."""
        v = FL.valor_soat_por_anio("19646", 2025)
        assert v["valor_pesos"] == v["valor_circular"] == 8_300
        assert v["uvb"] is None and v["valor_formula"] is None
        assert "no se puede leer" in v["nota"] and "$8.300" in v["nota"]
        v5 = FL.valor_soat_por_anio("19646", 2025, -5)
        assert v5["valor_pesos"] == 7_900  # $8.300 × 95 % = $7.885 → $7.900


class TestLosConteos:
    def test_salen_de_los_datos(self, ficha):
        c = ficha["conteos"]
        assert c["soat_2026"] == len(tarifas_soat_2026_completas())
        assert c["soat_2025"] == len(tarifas_soat_2025())
        assert c["propias_hus"] == len(tarifas_propias_hus_completas())
        assert sum(c["propias_por_tipo"].values()) == c["propias_hus"]

    def test_no_incluye_los_manuales_iss(self, ficha):
        assert any("ISS" in x["texto"] for x in ficha["no_incluye"])


class TestLosTopes:
    """Decreto 2644 de 2022 (701,68 / 263,13 / 8,77 UVT) × UVT DIAN del año."""

    def test_701_68_uvt_en_pesos(self, ficha):
        tope = ficha["topes"]["filas"][0]
        assert tope["uvt"] == 701.68
        assert _anio(tope["valores"], 2026)["pesos_texto"] == "$36.749.788,32"
        assert _anio(tope["valores"], 2025)["pesos_texto"] == "$34.942.962,32"

    @pytest.mark.parametrize("anio", [2025, 2026])
    def test_cada_tope_es_uvt_por_uvt_del_anio(self, ficha, anio):
        for t in ficha["topes"]["filas"]:
            v = _anio(t["valores"], anio)
            esperado = Decimal(str(t["uvt"])) * FL.UVT_POR_VIGENCIA[anio]
            assert Decimal(str(v["pesos"])) == esperado


class TestLasFuentes:
    def test_cada_fuente_dice_cuando_y_contra_que(self, ficha):
        for f in ficha["fuentes"]:
            assert re.fullmatch(r"\d{2}-\d{2}-\d{4}", f["verificado_el"])
            assert f["verificado_contra"]
            assert f["enlace"] is None or f["enlace"].startswith("https://")

    def test_la_fecha_es_la_del_cotejo(self, ficha):
        assert ficha["generado_el"] == "27-10-2026"
        assert ficha["verificado_el"] == FL.VERIFICADO_EL

    def test_ninguna_fuente_es_de_terceros(self, ficha):
        texto = str(ficha).lower()
        assert "arkangel" not in texto and "miscuentasmedicas" not in texto


class TestLoQueSeEscribeEnPesos:
    def test_los_pesos_van_a_la_colombiana(self, ficha):
        assert "12,110" not in str(ficha) and "90,100" not in str(ficha)
        assert cop(UVB_2026) in str(ficha)


class TestElRedondeoDe2025:
    """27-10-2026, revisión en contra: la regla de 2025 salía «verificado» a secas, y en
    416 de los 1.508 códigos con UVB el valor que imprime la Circular 025 no sale de esa
    fórmula. 28-10-2026, revisión en contra: se le puso el estado
    «difiere_de_la_circular», y la pantalla pintaba el sello «Impreso distinto de la
    cuenta» junto a «A la centena más próxima», que no es una cifra. La regla es la de
    la norma; la excepción va en la nota."""

    def test_no_lleva_el_sello_de_una_cifra(self, ficha):
        fila = next(f for f in ficha["datos_clave"] if f["dato"] == "Redondeo")
        c25 = _anio(fila["valores"], 2025)
        assert c25["estado"] != "difiere_de_la_circular"
        assert "$" not in c25["texto"]
        assert _anio(fila["valores"], 2026)["estado"] == "verificado"

    def test_la_nota_dice_que_son_los_de_uvb_legible(self, ficha):
        """1.509 códigos en 2025; 1.508 con UVB legible (el 19646 no la tiene)."""
        fila = next(f for f in ficha["datos_clave"] if f["dato"] == "Redondeo")
        nota = _anio(fila["valores"], 2025)["nota"]
        assert "416 de los 1.508 códigos con UVB legible" in nota, nota

    def test_dice_cuantos_y_cual_se_usa(self, ficha):
        """Los 1.508 códigos de 2025 que traen UVB (el 19646 no: es ilegible)."""
        tabla = {c: f for c, f in tarifas_soat_2025().items() if f["uvb"] is not None}
        menos = sum(1 for f in tabla.values() if f["valor_circular"] < _centena(f["uvb"] * 11_552))
        mas = sum(1 for f in tabla.values() if f["valor_circular"] > _centena(f["uvb"] * 11_552))
        assert (menos, mas, len(tabla)) == (233, 183, 1508)
        nota = _anio(
            next(f for f in ficha["datos_clave"] if f["dato"] == "Redondeo")["valores"], 2025
        )["nota"]
        assert "416 de los 1.508" in nota and "233" in nota and "183" in nota
        assert "Se usa el valor impreso en la Circular 025 de 2024" in nota
        assert "decide el auditor" not in nota


class TestElSelloDeUnCodigo:
    """28-10-2026, revisión en contra: el estado «difiere_de_la_circular» (el sello
    «Impreso distinto de la cuenta») se medía con el valor pleno, no con la cifra que se
    muestra. Con el % del contrato, a la centena, la diferencia de $100 a veces se va.

    19039 (Circular 025, pág. 4): impreso $59.100; la cuenta, 5,11 × $11.552 =
    $59.030,72 → $59.000. A −5 %: $59.100 × 95 % = $56.145 → $56.100, y $59.000 × 95 %
    = $56.050 → $56.100. La misma cifra: sin sello. Al 0 % sí difieren.
    """

    def test_19039_a_menos_5_no_lleva_el_sello(self):
        v = FL.valor_soat_por_anio("19039", 2025, -5)
        assert v["valor_pesos"] == v["valor_formula"] == 56_100
        assert v["valor_circular"] == 59_100 and v["pagina"] == 4
        assert v["estado"] == "verificado"
        # La nota de lo impreso se puede quedar: es verdad.
        assert v["nota"] and "$59.100" in v["nota"]

    def test_19039_al_0_si(self):
        v = FL.valor_soat_por_anio("19039", 2025, 0)
        assert (v["valor_pesos"], v["valor_formula"]) == (59_100, _centena(5.11 * 11_552))
        assert v["estado"] == "difiere_de_la_circular"

    def test_39145_al_0_si(self):
        """Circular 025, pág. 34: $85.900; la cuenta, 7,43 × $11.552 = $85.831,36 → $85.800."""
        v = FL.valor_soat_por_anio("39145", 2025, 0)
        assert (v["valor_pesos"], v["valor_formula"]) == (85_900, 85_800)
        assert v["estado"] == "difiere_de_la_circular"

    @pytest.mark.parametrize("pct", [0, -5, -8, -16, -20, -30, 10])
    def test_en_los_1509_el_sello_es_la_cifra(self, pct):
        for codigo in tarifas_soat_2025():
            v = FL.valor_soat_por_anio(codigo, 2025, pct)
            difiere = v["valor_formula"] is not None and v["valor_pesos"] != v["valor_formula"]
            assert (v["estado"] == "difiere_de_la_circular") == difiere, (codigo, pct, v)


class TestElTopeDeLaAseguradora:
    """Decreto 780, art. 2.6.1.4.2.3 (texto del Decreto 2644 de 2022, art. 2): la
    aseguradora cubre hasta 263,13 UVT en las categorías con tarifa diferencial, y
    de ahí hasta 701,68 UVT paga la ADRES (num. 1 inc. 2 y num. 3); sin póliza o con
    el vehículo sin identificar, paga la ADRES (num. 2)."""

    def test_el_paso_5_trae_la_excepcion(self, ficha):
        paso = next(p for p in ficha["pasos"] if p["n"] == 5)
        assert "263,13 UVT" in paso["texto"] and "701,68 UVT" in paso["texto"]
        assert "ADRES" in paso["texto"]
        assert "motos" in paso["texto"]
        assert "num. 1, inciso 2" in paso["fuente"] and "nums. 2 y 3" in paso["fuente"]

    def test_el_ejemplo_trae_los_dos_topes(self, ficha):
        paso = next(p for p in ficha["pasos"] if p["n"] == 5)
        assert "$36.749.788,32" in paso["ejemplo"] and "$13.781.170,62" in paso["ejemplo"]


class TestLosTextosDeLaFicha:
    # 27-10-2026: para 2025 ya no se pregunta cuál se cobra: se usa lo impreso.
    PROHIBIDO = (
        "Claude",
        "app/",
        ".py",
        ".json.gz",
        "P-1",
        "CIRCULAR_0",
        "$100 a $200",
        "Cuál se cobra",
        "calcula con la fórmula",
    )

    def _textos(self, valor):
        if isinstance(valor, dict):
            for v in valor.values():
                yield from self._textos(v)
        elif isinstance(valor, (list, tuple)):
            for v in valor:
                yield from self._textos(v)
        elif isinstance(valor, str):
            yield valor

    def test_sin_proveedor_rutas_ni_codigos_internos(self, ficha):
        """El área de Cartera no lee nombres de proveedores, rutas de programa ni
        códigos de pendientes: lee la norma o la decisión."""
        fallas = [(p, t[:90]) for t in self._textos(ficha) for p in self.PROHIBIDO if p in t]
        assert not fallas, fallas

    def test_la_cota_de_la_cirugia(self, ficha):
        """El grupo 12 en 2026 a −16 %: las líneas suman $3.206.700 y el total es
        $3.206.400. La diferencia llega a $300, no a «$100 a $200»."""
        from app.services.liquidador_cirugias import liquidar_grupo

        g = liquidar_grupo("12", -16, 2026)
        suma = sum(ln["valor_pesos"] for ln in g["lineas"] if ln["disponible"])
        assert suma - g["total_pesos"] == 300
        assert "algunos cientos de pesos" in g["nota"]
        pregunta = next(p for p in ficha["preguntas"] if "suma de las líneas" in p["pregunta"])
        assert "algunos cientos de pesos" in pregunta["respuesta"]
        assert "En 2025 sí" in pregunta["respuesta"]

    def test_las_propias_no_se_cuentan_dos_veces(self, ficha):
        c = ficha["conteos"]
        assert c["propias_factor_smdlv"] == 84
        assert c["propias_factor_smdlv_en_el_catalogo"] == 63
        assert c["propias_distintas"] == c["propias_hus"] + 84 - 63 == 2_615
        texto = next(
            x["texto"] for x in ficha["incluye"] if "tarifas propias del HUS" in x["texto"]
        )
        assert "más 84" not in texto
        assert "2.615" in texto and "63" in texto

    def test_lo_que_se_hizo_con_las_uvb_de_2026(self, ficha):
        fuente = next(f for f in ficha["fuentes"] if f["nombre"].startswith("Circular Externa 047"))
        assert "cada página" not in fuente["verificado_contra"]
        assert "459" in fuente["verificado_contra"] and "28" in fuente["verificado_contra"]
        assert "homologador" in fuente["verificado_contra"]

    def test_el_campo_del_anio_con_su_nombre(self, ficha):
        respuesta = next(p for p in ficha["preguntas"] if "diciembre de 2025" in p["pregunta"])
        assert "«Año en que se prestó el servicio»" in respuesta["respuesta"]

    def test_el_error_de_las_lineas_dice_que_en_2025_si_se_suman(self, ficha):
        """Decisión de Yesid del 27-10-2026: en 2025 el total es la suma de lo impreso."""
        e = next(x for x in ficha["errores_frecuentes"] if "líneas de la cirugía" in x["titulo"])
        assert "2026" in e["titulo"]
        assert "En 2025 es al revés" in e["texto"] and "27-10-2026" in e["texto"]
        assert "$1.893.200" in e["texto"]  # 471102 (grupo 07) al 0 % en 2025

    def test_ya_no_hay_pendientes_de_lo_que_ya_decidio_yesid(self, ficha):
        texto = " ".join(x["texto"] for x in ficha["pendientes"] + ficha["no_incluye"])
        assert "24,2" not in texto and "21402" not in texto
        assert "calcula con la fórmula" not in texto
        assert not any("2025" in x["texto"] and "$100" in x["texto"] for x in ficha["pendientes"])

    def test_el_19646_se_dice_en_lo_que_no_incluye(self, ficha):
        x = next(x for x in ficha["no_incluye"] if "19646" in x["texto"])
        assert "$8.300" in x["texto"] and "UVB" in x["texto"]

    def test_que_incluye_dice_cual_valor_de_2025_se_usa(self, ficha):
        x = next(x for x in ficha["incluye"] if "SOAT 2025" in x["texto"])
        assert "1.509" in x["texto"] and "27-10-2026" in x["texto"]
        assert "21403" in x["texto"]

    def test_la_pregunta_del_valor_de_2025(self, ficha):
        p = next(p for p in ficha["preguntas"] if "valor de 2025" in p["pregunta"])
        assert "Se usa el valor impreso" in p["respuesta"] and "416" in p["respuesta"]

    def test_las_descripciones_corregidas_de_la_047(self, ficha):
        f = next(f for f in ficha["fuentes"] if f["nombre"].startswith("Circular Externa 047"))
        assert "116 descripciones" in f["verificado_contra"]
        assert "21403" in f["verificado_contra"]

    def test_la_lista_de_frecuentes_la_propuso_el_motor(self, ficha):
        texto = next(
            x["texto"] for x in ficha["pendientes"] if "Tarifas más consultadas" in x["texto"]
        )
        assert "la propuso el motor" in texto
