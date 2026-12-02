"""El documento para validar el mapa de defensa (Fase 2 del plan de normativa, MG-36).

`tools/mapa_de_defensa_para_validar.py` saca de `app/services/mapa_de_defensa.py` el
documento que revisan Jurídica y la médica auditora, con el membrete de SINAC. Lo que
se cuida: que diga lo mismo que los datos (cada cita literal, cada hallazgo, cada
pregunta), que no invente quién firma ni quién valida, y que el Word salga.
"""

from __future__ import annotations

import zipfile
from datetime import date

import pytest

from app.services import mapa_de_defensa as M
from tools import mapa_de_defensa_para_validar as T

HOY = date(2026, 12, 2)


@pytest.fixture(scope="module")
def texto() -> str:
    return T.contenido(hoy=HOY)


class TestElContenido:
    def test_fecha_y_destinatario_sin_inventar(self, texto):
        assert texto.startswith("Bucaramanga, 2 de diciembre de 2026")
        assert "[Quien valida en lo legal: Jurídica del HUS o el abogado de SINAC — P-284]" in texto
        assert "[Nombre de quien firma]" in texto and "[Cargo]" in texto

    def test_el_asunto(self, texto):
        assert (
            "de las glosas de tarifas (TA), soportes (SO), autorizaciones (AU), cobertura (CO), "
            "pertinencia clínica (CL) y facturación (FA), y de los plazos" in texto
        )

    def test_dice_que_nada_se_usa_sin_validar(self, texto):
        assert "Ningún mapa se usa en el motor hasta que ustedes lo validen" in texto

    @pytest.mark.parametrize("familia", list(M.MAPAS))
    def test_trae_cada_mapa_con_su_validacion(self, texto, familia):
        assert f"# {familia} — {M.MAPAS[familia]['nombre']}" in texto
        assert texto.count("☐ Validado tal como está") == len(M.MAPAS)

    def test_trae_cada_cita_literal_y_cada_hallazgo(self, texto):
        for mapa in M.MAPAS.values():
            for cita in mapa["defensa_juridica"]:
                assert f"> «{cita['dice']}»" in texto
            for hallazgo in mapa["lo_que_hoy_dice_el_motor"]:
                assert hallazgo["fragmento"].replace("|", "/") in texto

    def test_trae_todas_las_preguntas(self, texto):
        for pregunta in M.PREGUNTAS:
            assert pregunta["texto"] in texto

    def test_la_plata_del_30_09(self, texto):
        assert "| TA — Tarifas | 2.078 | $ 314.467.912 |" in texto
        assert "| CO — Cobertura | 520 | $ 40.903.920 |" in texto
        assert "| FA — Facturación | 84 | $ 19.607.695 |" in texto
        assert "estas seis son el 100 % de la plata" in texto

    def test_la_primera_parte_sigue_diciendo_el_90(self):
        texto = T.contenido(["TA", "SO", "AU", "PLAZOS"], hoy=HOY)
        assert (
            "estas tres son el 90 % de la plata. El mapa de los plazos es de todas las familias."
            in texto
        )

    def test_solo_las_familias_pedidas(self):
        solo = T.contenido(["AU"], hoy=HOY)
        assert "# AU — Autorizaciones" in solo and "# TA — Tarifas" not in solo
        assert "de las glosas de autorizaciones (AU)" in solo
        assert "esta familia es el 21 % de la plata" in solo
        assert "El mapa de los plazos" not in solo


class TestElDeCoClYFa:
    """El documento de la segunda parte (Yesid, 02-12-2026: «dale, sigue con CO, CL y FA»)."""

    @pytest.fixture(scope="class")
    def texto(self) -> str:
        return T.contenido(["CO", "CL", "FA"], hoy=HOY)

    def test_el_asunto_y_la_plata(self, texto):
        assert (
            "de las glosas de cobertura (CO), pertinencia clínica (CL) y facturación (FA) "
            "(Motor de Glosas" in texto
        )
        assert "estas tres son el 10 % de la plata." in texto
        assert "El mapa de los plazos" not in texto

    def test_trae_los_tres_mapas_y_nada_mas(self, texto):
        assert texto.count("☐ Validado tal como está") == 3
        for familia in ("CO", "CL", "FA"):
            assert f"# {familia} — {M.MAPAS[familia]['nombre']}" in texto
        assert "# TA — Tarifas" not in texto

    def test_solo_las_preguntas_de_la_p_289(self, texto):
        propias = [p["texto"] for p in M.PREGUNTAS if p["registro"] == "P-290"]
        for i, pregunta in enumerate(propias, 1):
            assert f"{i}. {pregunta}" in texto
        for pregunta in (p["texto"] for p in M.PREGUNTAS if p["registro"] == "P-288"):
            assert pregunta not in texto

    def test_la_correccion_del_art_57_va_con_su_fecha(self, texto):
        assert "Corregido el 02-12-2026, sin preguntar, por la regla «No inventar»" in texto


class TestNoSacaUnDocumentoVacio:
    """02-12-2026: en el PC, con el código de antes del mapa de CO, CL y FA, «--familias CO CL
    FA» sacó un documento sin mapas y con el asunto cortado. Ahora avisa y no saca nada."""

    def test_una_familia_que_no_existe(self, tmp_path, capsys):
        salida = tmp_path / "mapa.docx"
        assert T.main(["--salida", str(salida), "--familias", "CO", "XX"]) == 2
        assert not salida.exists()
        assert "No hay mapa de XX" in capsys.readouterr().err

    def test_contenido_no_arma_un_documento_sin_mapas(self):
        with pytest.raises(ValueError):
            T.contenido(["XX"], hoy=HOY)

    def test_las_minusculas_sirven(self, tmp_path):
        salida = tmp_path / "mapa.docx"
        assert T.main(["--salida", str(salida), "--familias", "plazos"]) == 0
        assert salida.exists()


class TestLosNombres:
    @pytest.mark.parametrize(
        ("clave", "articulo", "nombre"),
        [
            ("RESOLUCION 2335 DE 2023", "9", "Res. 2335 de 2023, art. 9"),
            ("DECRETO 780 DE 2016", "2.5.3.6.1", "Decreto 780 de 2016, art. 2.5.3.6.1"),
            ("LEY 100 DE 1993", "168", "Ley 100 de 1993, art. 168"),
            ("CODIGO CIVIL - ARTICULO 1602", None, "Código Civil, art. 1602"),
            ("CODIGO DE COMERCIO - ARTICULO 871", None, "Código de Comercio, art. 871"),
            ("LEY 1164 DE 2007", "26", "Ley 1164 de 2007, art. 26"),
            ("RESOLUCION 2765 DE 2025", "53", "Res. 2765 de 2025, art. 53"),
        ],
    )
    def test_nombre_de_la_norma(self, clave, articulo, nombre):
        assert T.nombre_de_la_norma(clave, articulo) == nombre


class TestElWord:
    def test_sale_el_docx_con_el_membrete(self, tmp_path):
        salida = tmp_path / "mapa.docx"
        md = tmp_path / "mapa.md"
        assert T.main(["--salida", str(salida), "--md", str(md), "--familias", "PLAZOS"]) == 0
        with zipfile.ZipFile(salida) as z:
            documento = z.read("word/document.xml").decode("utf-8")
        assert "Bookman Old Style" in documento
        assert "ACEPTACIÓN TÁCITA" in documento or "aceptación tácita" in documento
        assert md.read_text("utf-8").startswith("Bucaramanga, ")
