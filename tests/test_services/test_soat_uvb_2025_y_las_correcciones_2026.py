"""Las tablas SOAT de 2025 y 2026, cotejadas contra la imagen de la Circular.

27-10-2026. Para poner 2025 al lado de 2026 (pedido de Yesid) se cargó la
Circular Externa 025 de 2024 (`app/data/soat_uvb_2025.json.gz`, generada por
`tools/generar_soat_uvb_2025_json.py`). Y al cotejar la tabla 2026 contra la
imagen de la Circular 047 de 2025 aparecieron dos códigos y 109 descripciones mal
leídas por el escaneo, que ahora corrige el generador de 2026
(`tools/correcciones_circular_047_2025.json`). Ninguna UVB de 2026 cambió.

Segunda revisión del 27-10-2026: 7 descripciones más (vistas en la imagen de la 047),
el renglón «24,2» cargado como 21403 en los dos años (decisión de Yesid), el 19646
de 2025 con su valor impreso y la UVB ilegible, y 8 descripciones de 2025 con el texto
de la Circular 025.

Si mañana alguien regenera las tablas y estas cifras cambian, la suite se cae.
"""

from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path

import pytest

from app.services import tarifas_oficiales as TO
from app.services.tarifas_oficiales import (
    buscar_tarifa_soat_2026,
    meta_soat_2025,
    meta_soat_2026,
    tarifas_soat_2025,
    tarifas_soat_2026_completas,
)

RAIZ = Path(__file__).resolve().parents[2]


@pytest.fixture(autouse=True)
def _catalogos_limpios():
    TO.olvidar_catalogos_soat()
    yield
    TO.olvidar_catalogos_soat()


def _centena(v: float) -> int:
    return int((v + 50) // 100 * 100)


# La huella de las tablas ya cotejadas (27-10-2026). La de 2026 es la misma de la
# tabla corregida del cotejo contra la Circular 047; la de 2025, la de la tabla
# verificada contra la Circular 025 (UVB y valor impreso de los 1.507 códigos).
# Segunda revisión del 27-10-2026: entran el 21403 (el renglón «24,2», decisión de
# Yesid) en los dos años y el 19646 en 2025 (con el valor impreso y la UVB ilegible).
# Las huellas «_ANTES» son las de antes de eso: comprueban que ningún otro código
# cambió.
HUELLA_UVB_2026 = "59007595b4a1b2b9dd3de2385667e6d523124b35d74b1fb356207fbc14cbd1b9"
HUELLA_2025 = "1443cc56412c2ad1edbebb022c00ab57b0a292a828e954d406752d311bb3d8f4"
HUELLA_UVB_2026_ANTES = "f5bb1de07c2fc33066a9632525eec668b13f9c08360d03b4e74b66c0b9314507"
HUELLA_2025_ANTES = "3a9c68a86b948d4c765bdede5310df008c64f60ffe4feec8380448a3a64f2a22"
_AGREGADOS_2026 = {"21403"}
_AGREGADOS_2025 = {"21403", "19646"}


def _huella(pares) -> str:
    """SHA-256 de los pares código → UVB ordenados (la UVB con cuatro decimales)."""
    texto = "\n".join(f"{c}={u:.4f}" for c, u in sorted(pares))
    return hashlib.sha256(texto.encode()).hexdigest()


def _huella_2025(tabla: dict) -> str:
    """SHA-256 de código = UVB = valor impreso (la UVB ilegible va como «-»)."""
    texto = "\n".join(
        f"{c}={'-' if f['uvb'] is None else format(f['uvb'], '.4f')}={f['valor_circular']}"
        for c, f in sorted(tabla.items())
    )
    return hashlib.sha256(texto.encode()).hexdigest()


class TestLaTabla2025:
    def test_esta_completa_y_comprobada(self):
        """1.507 leídos, más el 21403 (el «24,2») y el 19646 (UVB ilegible)."""
        tabla = tarifas_soat_2025()
        assert len(tabla) == 1509
        assert TO.tabla_soat_2025_verificada()
        meta = meta_soat_2025()
        assert meta["norma"] == "CIRCULAR_025_2024"
        assert meta["codigos_sin_comprobar"] == []
        assert meta["copia_oficial_cotejada"] is True

    @pytest.mark.parametrize(
        "codigo,uvb,impreso",
        [
            # 10 al azar (semilla 2710), cotejados a mano contra el PDF de 2025.
            ("35106", 3.62, 41_800),
            ("19874", 3.17, 36_600),
            ("36704", 7.22, 83_400),
            ("31211", 19.17, 221_400),
            ("21132", 26.65, 307_800),
            ("19945", 8.72, 100_700),
            ("31107", 14.66, 169_300),
            ("39139", 5.59, 64_600),
            ("39152", 15.43, 178_300),
            ("21512", 65.50, 756_700),
            # La consulta de urgencias: pág. 34, vista en la imagen.
            ("39145", 7.43, 85_900),
        ],
    )
    def test_cifras_cotejadas_contra_la_circular(self, codigo, uvb, impreso):
        fila = tarifas_soat_2025()[codigo]
        assert fila["uvb"] == uvb
        assert fila["valor_circular"] == impreso

    def test_el_valor_impreso_y_la_formula_se_guardan_sin_mezclar(self):
        """En 416 códigos la Circular imprime ±$100 de la fórmula: no se corrige
        ninguno de los dos. Se usa el impreso (decisión de Yesid del 27-10-2026) y la
        cuenta con la UVB va al lado."""
        tabla = {c: f for c, f in tarifas_soat_2025().items() if f["uvb"] is not None}
        difieren = [
            c for c, f in tabla.items() if f["valor_circular"] != _centena(f["uvb"] * 11_552)
        ]
        assert len(difieren) == meta_soat_2025()["valor_impreso_distinto_de_la_formula"] == 416
        assert all(
            abs(tabla[c]["valor_circular"] - _centena(tabla[c]["uvb"] * 11_552)) == 100
            for c in difieren
        )

    def test_lo_que_no_se_pudo_leer_no_se_carga(self):
        """El 23106 no tiene tarifa en 2025 («-»). El «24,2» ya es el 21403 y el 19646 va
        con su valor impreso: ya no están en esta lista."""
        tabla = tarifas_soat_2025()
        assert "23106" not in tabla
        legibles = {x["codigo_en_pdf"] for x in meta_soat_2025()["no_legibles"]}
        assert legibles == {"23106"}

    def test_el_24_2_es_el_21403(self):
        """Decisión de Yesid del 27-10-2026 («21403 (Recomendado)»). Lo trae el
        homologador del hospital (CUPS 877871) y el Decreto 2423 de 1996, pág. 96
        («21403 Uretrografía retrógrada»). Circular 025, pág. 17: 15,90 UVB y $183.700."""
        fila = tarifas_soat_2025()["21403"]
        assert fila["uvb"] == 15.90 and fila["valor_circular"] == 183_700
        assert fila["valor_circular"] == _centena(15.90 * 11_552)
        assert fila["pagina"] == 17 and fila["codigo_en_pdf"] == "24,2"
        assert fila["comprobacion"] == "formula"
        decision = meta_soat_2025()["codigos_por_decision"]
        assert [x["codigo"] for x in decision] == ["21403"]
        assert decision[0]["codigo_en_pdf"] == "24,2"

    def test_el_19646_va_con_el_valor_impreso_y_la_uvb_ilegible(self):
        """Circular 025, pág. 11: la UVB se ve «0,72» con un «1» debajo, y el valor
        impreso es $8.300. Con la decisión de usar el impreso, el valor es $8.300."""
        fila = tarifas_soat_2025()["19646"]
        assert fila["uvb"] is None and fila["valor_circular"] == 8_300
        assert fila["pagina"] == 11 and fila["uvb_ilegible"]
        assert [x["codigo"] for x in meta_soat_2025()["uvb_ilegibles"]] == ["19646"]

    def test_ninguna_uvb_ni_valor_impreso_cambio(self):
        """La huella de los 1.509 códigos de 2025: UVB y valor impreso por la Circular."""
        assert _huella_2025(tarifas_soat_2025()) == HUELLA_2025

    def test_los_1507_de_antes_no_cambiaron(self):
        tabla = {c: f for c, f in tarifas_soat_2025().items() if c not in _AGREGADOS_2025}
        assert len(tabla) == 1507
        assert _huella_2025(tabla) == HUELLA_2025_ANTES

    def test_el_19547_y_el_37104_estan_en_los_dos_anios(self):
        assert tarifas_soat_2025()["19547"]["uvb"] == 13.62
        assert tarifas_soat_2025()["37104"]["uvb"] == 6.62


class TestLasCorrecciones2026:
    def test_ninguna_uvb_cambio(self):
        """El cotejo contra la Circular 047 dio 0 UVB distintas: se fija su huella.

        27-10-2026, revisión en contra: antes esta prueba solo miraba que los
        códigos corregidos existieran, y seguía en verde aunque se corriera la UVB
        de cualquier código. Ahora compara la huella (SHA-256) de los 1.508 pares
        código → UVB con la del catálogo ya cotejado: la tabla corregida del cotejo
        del 27-10-2026 (459 códigos vistos en la imagen del PDF; los demás iguales
        al homologador del hospital, con una muestra de 28 vista en la imagen).
        Si una regeneración cambia una sola UVB, esta prueba se cae.
        """
        with open(RAIZ / "tools" / "correcciones_circular_047_2025.json", encoding="utf-8") as fh:
            corr = json.load(fh)
        catalogo = tarifas_soat_2026_completas()
        for codigo in corr["descripciones"]:
            assert codigo in catalogo
        assert catalogo["19547"][0] == 13.62  # la UVB que tenía el 119547
        pares = [(c, float(f[0])) for c, f in catalogo.items()]
        assert len(pares) == 1509
        assert _huella(pares) == HUELLA_UVB_2026
        # Los 1.508 de antes del 21403 no cambiaron.
        antes = [(c, u) for c, u in pares if c not in _AGREGADOS_2026]
        assert _huella(antes) == HUELLA_UVB_2026_ANTES

    def test_la_huella_ve_un_cambio_de_una_centesima(self):
        """La huella sí se mueve si una sola UVB cambia (la prueba prueba algo)."""
        pares = [(c, float(f[0])) for c, f in tarifas_soat_2026_completas().items()]
        corrido = [(c, u + 0.01 if c == "39145" else u) for c, u in pares]
        assert _huella(corrido) != _huella(pares)

    def test_el_119547_era_el_19547(self):
        assert buscar_tarifa_soat_2026("119547") is None
        fila = buscar_tarifa_soat_2026("19547")
        assert fila is not None and "Hepatitis B" in fila["descripcion"]

    def test_el_37104_que_faltaba(self):
        fila = buscar_tarifa_soat_2026("37104")
        assert fila["factor_uvb"] == 6.62 and fila["valor_pesos_2026"] == 80_200
        assert "Dilatación" in fila["descripcion"]
        assert (
            buscar_tarifa_soat_2026("37105")["descripcion"] == "Monitoria fetal anteparto, sesión"
        )

    @pytest.mark.parametrize(
        "codigo,descripcion",
        [
            ("21404", "Genitografía o vaginografía"),
            ("32119", "Consejería genética"),
            ("38525", "Sala especial"),
            ("19902", "Talio"),
            ("39202", "Derechos de sala para curaciones"),
            ("23107", "Esfinteromanometría"),
        ],
    )
    def test_descripciones_corregidas_contra_la_imagen(self, codigo, descripcion):
        assert buscar_tarifa_soat_2026(codigo)["descripcion"] == descripcion

    # Segunda revisión del 27-10-2026: errores de lectura del escaneo (mismas palabras)
    # que el cotejo encontró con la Circular 025 de 2024 y el Decreto 2644 de 2022, y que
    # se vieron en la imagen de la Circular 047 (págs. 5, 9, 12, 15, 25 y 40).
    @pytest.mark.parametrize(
        "codigo,descripcion",
        [
            ("38114", "Habitación de cuatro ó más camas"),
            ("19405", "Factor VII"),
            ("19103", "Anticuerpos anti-PM1"),
            ("19806", "Proteína C reactiva PCR, prueba cuantitativa de alta precisión"),
            ("19809", "Proteína C reactiva PCR, prueba semicuantitativa"),
            (
                "23102",
                "Estudio completo de impotencia (incluye: falo dinamia y estudio vascular)",
            ),
            (
                "19575",
                "Histocompatibilidad, estudio completo (HLA, A BC DR, etc,) y prueba cruzada",
            ),
        ],
    )
    def test_errores_de_lectura_confirmados_en_el_cotejo(self, codigo, descripcion):
        assert buscar_tarifa_soat_2026(codigo)["descripcion"] == descripcion
        assert tarifas_soat_2026_completas()[codigo][2] == descripcion

    @pytest.mark.parametrize(
        "codigo,impreso",
        [
            # Pág. 5: la imagen de la Circular 047 dice «(neutrafización)»; la 025, bien.
            ("19145", "Arbovirus (FA, EEV, Dengue) prueba confirmatoria (neutrafización)"),
            # Pág. 32: la imagen de las dos circulares dice «venose» (la capa de texto de
            # la 025 lo trae como «venosa», pero la imagen no).
            (
                "31211",
                "Doppler continuo bidireccional, carótidas, arterias vertebrales, arterial "
                "o venose de MMII",
            ),
        ],
    )
    def test_lo_que_la_circular_047_imprime_asi_no_se_corrige(self, codigo, impreso):
        """No es un error de lectura: así lo imprime la Circular 047 (se vio en la imagen)."""
        assert tarifas_soat_2026_completas()[codigo][2] == impreso

    @pytest.mark.parametrize(
        "codigo,leido",
        [
            ("22107", "Gammagrafía de glándulas paratiroides con TI y Te"),
            ("22101", "Captación de lodo 131 por tiroides a 4, y/o 24 horas"),
            ("22110", "Gammagrafía de suprarrenales con lodo colesterol"),
            ("25133", "Arterioctomía con catéter"),
            ("19088", "Anticuerpos anti-Epstein Baar"),
        ],
    )
    def test_los_dudosos_del_cotejo_no_se_tocan(self, codigo, leido):
        """El cotejo los dejó dudosos (hace falta mirar la imagen): quedan como se leyeron."""
        assert tarifas_soat_2026_completas()[codigo][2] == leido

    def test_la_uretrografia_24_2_es_el_21403(self):
        """Antes no se le asignaba código. Yesid decidió el 27-10-2026 que es el 21403:
        15,90 UVB × $12.110 = $192.549 → $192.500 (Circular 047, pág. 21)."""
        meta = meta_soat_2026()["correcciones"]
        assert {x["codigo_en_pdf"] for x in meta["no_se_cargan"]} == {"23106"}
        assert meta["codigos_por_decision"] == ["21403"]
        assert buscar_tarifa_soat_2026("23106") is None
        fila = buscar_tarifa_soat_2026("21403")
        assert fila["factor_uvb"] == 15.90 and fila["valor_pesos_2026"] == 192_500
        assert fila["descripcion"] == "Uretrografía retrógrada"

    def test_el_generador_no_carga_el_21403_dos_veces(self, tmp_path):
        """Si algún día el lector sí lee un 21403, la corrección se detiene: no se pisa."""
        import sys

        sys.path.insert(0, str(RAIZ / "tools"))
        import generar_soat_uvb_2026_json as G

        with open(RAIZ / "tools" / "correcciones_circular_047_2025.json", encoding="utf-8") as fh:
            corr = json.load(fh)
        corr.update(codigos_mal_leidos=[], codigos_que_faltan=[], descripciones={}, secciones={})
        ruta = tmp_path / "correcciones.json"
        ruta.write_text(json.dumps(corr), encoding="utf-8")
        tarifas = {"21403": {"uvb": 15.9, "descripcion": "Uretrografía retrógrada"}}
        with pytest.raises(ValueError):
            G.aplicar_correcciones(tarifas, str(ruta))

    def test_el_archivo_trae_el_resumen_de_las_correcciones(self):
        with gzip.open(TO._RUTA_SOAT_2026, "rt", encoding="utf-8") as fh:
            meta = json.load(fh)["_meta"]
        assert meta["codigos"] == 1509
        assert meta["correcciones"]["descripciones"] == 116
        assert meta["correcciones"]["codigos_mal_leidos"] == ["19547"]
        assert meta["correcciones"]["codigos_que_faltaban"] == ["37104"]


class TestLaDescripcionDe2025:
    """En 2025 la descripción es la de la Circular 047, salvo los renglones en que el
    escaneo de la 047 leyó mal o imprime otra cosa, y la Circular 025 trae el texto
    bueno (visto en la imagen de la 025 el 27-10-2026)."""

    @pytest.mark.parametrize(
        "codigo,descripcion",
        [
            ("38114", "Habitación de cuatro ó más camas"),
            ("19405", "Factor VII"),
            ("19103", "Anticuerpos anti-PM1"),
            ("19806", "Proteína C reactiva PCR, prueba cuantitativa de alta precisión"),
            ("19809", "Proteína C reactiva PCR, prueba semicuantitativa"),
            ("19145", "Arbovirus (FA, EEV, Dengue) prueba confirmatoria (neutralización)"),
            (
                "23102",
                "Estudio completo de impotencia (incluye: falo dinamia y estudio vascular)",
            ),
            (
                "19575",
                "Histocompatibilidad, estudio completo (HLA, A BC DR, etc,) y prueba cruzada",
            ),
            # La imagen de la 025 también imprime «venose» (pág. 25).
            (
                "31211",
                "Doppler continuo bidireccional, carótidas, arterias vertebrales, arterial "
                "o venose de MMII",
            ),
            ("21403", "Uretrografía retrógrada"),
            ("19646", "Leucocitos, recuento total"),
        ],
    )
    def test_con_el_texto_de_la_circular_025(self, codigo, descripcion):
        assert TO.tarifas_soat_por_anio(2025)[codigo][2] == descripcion

    def test_las_que_trae_la_tabla_2025_salen_de_la_circular_025(self):
        tabla = tarifas_soat_2025()
        propias = {c: f["descripcion"] for c, f in tabla.items() if f.get("descripcion")}
        assert set(propias) == {
            "38114",
            "19405",
            "19103",
            "19806",
            "19809",
            "19145",
            "23102",
            "19575",
        }
        assert meta_soat_2025()["descripciones_de_la_circular_025"] == 8


class TestElRenglonEscritoAMano:
    """El 19575 escrito a mano recortaba la descripción («…estudio completo HLA») y
    tapaba que la tarifa incluye la prueba cruzada. Manda el catálogo completo."""

    def test_el_catalogo_trae_la_descripcion_completa(self):
        assert "prueba cruzada" in tarifas_soat_2026_completas()["19575"][2]
        assert "prueba cruzada" in TO.TARIFAS_SOAT_2026["19575"][2]

    def test_la_descripcion_leida_le_gana_a_la_escrita_a_mano(self, monkeypatch):
        recortada = dict(TO.TARIFAS_SOAT_2026)
        recortada["19575"] = (305.70, 3_702_000, "Histocompatibilidad", "CIRCULAR_047_2025")
        monkeypatch.setattr(TO, "TARIFAS_SOAT_2026", recortada)
        TO.olvidar_catalogos_soat()
        fila = tarifas_soat_2026_completas()["19575"]
        assert fila[:2] == (305.70, 3_702_000)
        assert "prueba cruzada" in fila[2]


class TestElGeneradorNoCorrigeACiegas:
    def test_se_detiene_si_lo_leido_cambio(self, tmp_path):
        import sys

        sys.path.insert(0, str(RAIZ / "tools"))
        import generar_soat_uvb_2026_json as G

        tarifas = {"21404": {"uvb": 15.9, "descripcion": "otra cosa"}}
        with pytest.raises(ValueError):
            G.aplicar_correcciones(tarifas)


class TestLaBaseSoatDelDictamen:
    """El 906223 y el 962301 ya tienen base SOAT en el dictamen (27-10-2026).

    Con el 119547 corregido a 19547 y el 37104 que faltaba, la base de un contrato
    «SOAT −X %» (`base_soat_2026_de_un_cups`, que usa el dictamen) ya da cifra para
    estos dos CUPS; antes daba None. Es un cambio del dictamen y queda fijado aquí.
    """

    def test_el_906223_es_el_19547(self):
        from app.services.tarifas_oficiales import base_soat_2026_de_un_cups

        base = base_soat_2026_de_un_cups("906223")
        assert base["codigo_soat"] == "19547" and base["uvb"] == 13.62
        assert base["valor_pleno"] == _centena(13.62 * 12_110) == 164_900
        assert base["anio"] == 2026 and "047" in base["fuente"]

    def test_el_962301_es_el_37104(self):
        from app.services.tarifas_oficiales import base_soat_2026_de_un_cups

        base = base_soat_2026_de_un_cups("962301")
        assert base["codigo_soat"] == "37104" and base["uvb"] == 6.62
        assert base["valor_pleno"] == _centena(6.62 * 12_110) == 80_200

    def test_en_2025_la_base_es_la_de_la_circular_025(self):
        """La Circular 025 imprime $157.400 (pág. 9), y se usa ese (decisión de Yesid del
        27-10-2026). La cuenta: 13,62 UVB × $11.552 = $157.338,24 → $157.300."""
        from app.services.tarifas_oficiales import base_soat_de_un_cups

        base = base_soat_de_un_cups("906223", 2025)
        assert base["codigo_soat"] == "19547" and base["anio"] == 2025
        assert base["valor_pleno"] == base["valor_circular"] == 157_400
        assert base["valor_formula"] == _centena(13.62 * 11_552) == 157_300
        assert base["pagina"] == 9
        assert "025" in base["fuente"]

    def test_el_877871_ya_tiene_base_en_el_dictamen(self):
        """Cambio en el dictamen: con el 21403 cargado, el CUPS 877871 (uretrografía
        retrógrada) ya tiene base SOAT en un contrato «SOAT −X %»: $192.500 en 2026."""
        from app.services.tarifas_oficiales import base_soat_2026_de_un_cups

        base = base_soat_2026_de_un_cups("877871")
        assert base["codigo_soat"] == "21403" and base["uvb"] == 15.90
        assert base["valor_pleno"] == _centena(15.90 * 12_110) == 192_500

    def test_el_877831_no_lleva_la_base_21403(self):
        """Decisión de Yesid del 28-10-2026 («Quitárselo al 877831 (Recomendado)»,
        registro del auditor, P-123). El homologador del hospital empareja con el 21403
        («Uretrografía retrógrada») dos CUPS: el 877871 (uretrografía, de la uretra) y el
        877831 («Ureterografía retrógrada a través de catéter o ureterostomía», del
        uréter), que es otro examen. Solo el 877871 queda con base 21403: el 877831 vuelve
        a salir sin tarifa SOAT de base, como antes del 27-10, en el liquidador y en el
        dictamen. El homologador no se toca."""
        from app.services.cups_soat_service import homologar_cups_a_soat
        from app.services.tarifas_oficiales import (
            base_soat_2026_de_un_cups,
            base_soat_de_un_cups,
            codigo_soat_unico_de_un_cups,
        )

        assert [m["soat"] for m in homologar_cups_a_soat("877831")] == ["21403"]
        assert codigo_soat_unico_de_un_cups("877831") is None
        assert base_soat_2026_de_un_cups("877831") is None
        assert base_soat_de_un_cups("877831", 2025) is None
        # El 877871 sigue con el 21403: 15,90 × $12.110 = $192.549 → $192.500 (2026) y lo
        # impreso en la Circular 025, pág. 17: $183.700 (2025).
        assert codigo_soat_unico_de_un_cups("877871") == "21403"
        assert base_soat_2026_de_un_cups("877871")["valor_pleno"] == 192_500
        assert base_soat_de_un_cups("877871", 2025)["valor_pleno"] == 183_700

    def test_la_exclusion_del_877831_es_un_dato_con_su_decision(self):
        """Un dato (el par CUPS → SOAT que se descarta), no un cambio del homologador."""
        motivo = TO.equivalencia_soat_descartada("877831", "21403")
        assert motivo and "28-10-2026" in motivo and "21403" in motivo
        assert TO.equivalencia_soat_descartada("877871", "21403") is None
        assert set(TO.EQUIVALENCIAS_SOAT_DESCARTADAS) == {("877831", "21403")}

    def test_la_de_2026_no_cambia_por_tener_el_anio(self):
        from app.services.tarifas_oficiales import base_soat_2026_de_un_cups, base_soat_de_un_cups

        for cups in ("906223", "962301", "903895", "873420"):
            assert base_soat_de_un_cups(cups, 2026) == base_soat_2026_de_un_cups(cups)

    def test_sin_la_tabla_2025_no_hay_base_2025(self, monkeypatch):
        from app.services.tarifas_oficiales import base_soat_de_un_cups

        monkeypatch.setattr(TO, "_RUTA_SOAT_2025", "/no/existe.json.gz")
        TO.olvidar_catalogos_soat()
        assert base_soat_de_un_cups("906223", 2025) is None
        assert base_soat_de_un_cups("906223", 2026)["valor_pleno"] == 164_900
