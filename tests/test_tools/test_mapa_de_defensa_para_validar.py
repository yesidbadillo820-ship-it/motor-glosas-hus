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
            "de las glosas de tarifas (TA), soportes (SO) y autorizaciones (AU), y de los plazos"
            in texto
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

    def test_trae_las_preguntas_de_la_p_288(self, texto):
        for pregunta in M.PREGUNTAS:
            assert pregunta in texto

    def test_la_plata_del_30_09(self, texto):
        assert "| TA — Tarifas | 2.078 | $ 314.467.912 |" in texto

    def test_solo_las_familias_pedidas(self):
        solo = T.contenido(["AU"], hoy=HOY)
        assert "# AU — Autorizaciones" in solo and "# TA — Tarifas" not in solo
        assert "de las glosas de autorizaciones (AU)" in solo


class TestLosNombres:
    @pytest.mark.parametrize(
        ("clave", "articulo", "nombre"),
        [
            ("RESOLUCION 2335 DE 2023", "9", "Res. 2335 de 2023, art. 9"),
            ("DECRETO 780 DE 2016", "2.5.3.6.1", "Decreto 780 de 2016, art. 2.5.3.6.1"),
            ("LEY 100 DE 1993", "168", "Ley 100 de 1993, art. 168"),
            ("CODIGO CIVIL - ARTICULO 1602", None, "Código Civil, art. 1602"),
            ("CODIGO DE COMERCIO - ARTICULO 871", None, "Código de Comercio, art. 871"),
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
