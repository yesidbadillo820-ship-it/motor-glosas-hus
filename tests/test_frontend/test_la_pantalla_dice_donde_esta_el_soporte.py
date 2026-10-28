"""La pantalla dice dónde está el soporte que cita el escrito (MP-13).

27-10-2026. Yesid: «sí, también quiero que la pantalla nombre el archivo y la
página». El escrito ya nombra cada soporte que pide la glosa con el archivo y la
página donde el motor lo halló en los PDF radicados (P-117), y lo que no halló
lo ofrece con la frase de MG-02. El auditor lo ve antes del escrito, en el bloque
«Lo que el escrito cita» de la tarjeta «📎 Los soportes de esta glosa», para
comprobarlo a ojo antes de radicar.

Como la prueba del panel de soportes, esta corre el pintor de verdad con Node:
buscar cadenas en el HTML diría que todo está bien aunque en pantalla saliera
«undefined» donde va la página.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
INDEX = RAIZ / "static" / "index.html"

ESTA = {
    "factura": "HUS0000568235",
    "codigo_glosa": "SO0101",
    "pide_la_causal": [{"tipo": "epicrisis", "nombre": "la epicrisis"}],
    "hay_en_el_expediente": [
        {"tipo": "epicrisis", "nombre": "la epicrisis", "archivo": "EPI_900006037_HUS568235.pdf"}
    ],
    "se_adjunto_en_este_analisis": [],
    "faltan": [],
    "no_se_pudo_consultar": False,
}

CITADOS = {
    "pdf_en_el_servidor": 9,
    "pdf_leidos": 9,
    "pdf_sin_texto": 2,
    "motivo": None,
    "citas": [
        {
            "documento": "LA DESCRIPCIÓN QUIRÚRGICA",
            "hallado": True,
            "archivo": "DQX_900006037_HUS568235.pdf",
            "pagina": 3,
            "como_se_hallo": "Archivo DQX de la Res. 2284/2023 y la página nombra el CUPS",
            "oracion": "LA DESCRIPCIÓN QUIRÚRGICA OBRA EN EL ARCHIVO DQX_900006037_HUS568235.PDF, "
            "PÁGINA 3, DE LOS SOPORTES RADICADOS CON LA FACTURA.",
        },
        {
            "documento": "EL REPORTE DE RESULTADO",
            "hallado": False,
            "archivo": None,
            "pagina": None,
            "como_se_hallo": None,
            "oracion": "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD EL REPORTE DE RESULTADO.",
        },
    ],
}

HEV = "HEV_900006037_HUS568235.pdf"

EPICRISIS_CITADA = {
    "pdf_en_el_servidor": 3,
    "pdf_leidos": 3,
    "pdf_sin_texto": 0,
    "motivo": None,
    "citas": [
        {
            "documento": "LA EPICRISIS",
            "tipo": "epicrisis",
            "hallado": True,
            "archivo": "EPI_900006037_HUS568235.pdf",
            "pagina": 1,
            "como_se_hallo": "Título «EPICRISIS» en esa página",
            "oracion": "LA EPICRISIS OBRA EN EL ARCHIVO EPI_900006037_HUS568235.PDF, PÁGINA 1, "
            "DE LOS SOPORTES RADICADOS CON LA FACTURA.",
        }
    ],
}

# La revisión del 28-10 (factura con el EPI escaneado): la historia clínica sí se
# halló, la epicrisis no.
HISTORIA_SI_EPICRISIS_NO = {
    "pdf_en_el_servidor": 3,
    "pdf_leidos": 2,
    "pdf_sin_texto": 1,
    "motivo": None,
    "citas": [
        {
            "documento": "LA HISTORIA CLÍNICA",
            "tipo": "historia_clinica",
            "hallado": True,
            "archivo": HEV,
            "pagina": 1,
            "como_se_hallo": "Título «HISTORIA CLINICA» en esa página",
            "oracion": "LA HISTORIA CLÍNICA OBRA EN EL ARCHIVO HEV_900006037_HUS568235.PDF, "
            "PÁGINA 1, DE LOS SOPORTES RADICADOS CON LA FACTURA.",
        },
        {
            "documento": "LA EPICRISIS",
            "tipo": "epicrisis",
            "hallado": False,
            "archivo": None,
            "pagina": None,
            "como_se_hallo": None,
            "oracion": "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA EPICRISIS.",
        },
    ],
}

# Yesid, 28-10-2026 («Solo lo seguro»): la epicrisis que solo está como hoja del HEV
# no se nombra; va como pista, con las páginas del HEV que traen la palabra.
EPICRISIS_PISTA_EN_EL_HEV = {
    "pdf_en_el_servidor": 2,
    "pdf_leidos": 2,
    "pdf_sin_texto": 0,
    "motivo": None,
    "citas": [
        {
            "documento": "LA EPICRISIS",
            "tipo": "epicrisis",
            "hallado": False,
            "archivo": None,
            "pagina": None,
            "como_se_hallo": None,
            "oracion": "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA EPICRISIS.",
            "pista": {"archivo": HEV, "paginas": [3, 5]},
        }
    ],
}

ARMANDOSE = {
    "pdf_en_el_servidor": 0,
    "pdf_leidos": 0,
    "pdf_sin_texto": 0,
    "motivo": "El índice de soportes se está armando: todavía no se sabe. Vuelva a analizar "
    "cuando la pantalla de Soportes diga que terminó.",
    "citas": [
        {
            "documento": "LA EPICRISIS",
            "hallado": False,
            "archivo": None,
            "pagina": None,
            "como_se_hallo": None,
            "oracion": "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA EPICRISIS.",
        }
    ],
}


@pytest.fixture(autouse=True)
def _hay_node():
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")


def _tramo() -> str:
    pagina = INDEX.read_text(encoding="utf-8", errors="ignore")
    ini = pagina.index("function renderEvidenciaSoportes(")
    fin = pagina.index("// ─── LA EVIDENCIA DE LA TARIFA")
    return pagina[ini:fin]


def _pintar(tmp_path: Path, ev, sc=None, *, solo_citados=False) -> str:
    llamado = (
        f"renderSoportesCitados({json.dumps(sc, ensure_ascii=False)})"
        if solo_citados
        else f"renderEvidenciaSoportes({json.dumps(ev, ensure_ascii=False)}, "
        f"{json.dumps(sc, ensure_ascii=False)})"
    )
    guion = tmp_path / "sop.mjs"
    guion.write_text(
        "function escHtml(v){if(v===null||v===undefined)return '';"
        "return String(v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');}\n"
        + _tramo()
        + f"\nprocess.stdout.write({llamado} || '');\n",
        encoding="utf-8",
    )
    r = subprocess.run(
        ["node", str(guion)], capture_output=True, text=True, timeout=30, check=False
    )
    assert r.returncode == 0, f"El panel reventó:\n{r.stderr}"
    return r.stdout


def _texto(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


class TestLoQueElEscritoCita:
    def test_sale_el_archivo_y_la_pagina(self, tmp_path):
        txt = _texto(_pintar(tmp_path, ESTA, CITADOS))
        assert "Lo que el escrito cita" in txt
        assert "LA DESCRIPCIÓN QUIRÚRGICA" in txt
        assert "DQX_900006037_HUS568235.pdf" in txt
        assert "página 3" in txt
        assert "Res. 2284/2023" in txt

    def test_lo_no_hallado_dice_para_revisar(self, tmp_path):
        txt = _texto(_pintar(tmp_path, ESTA, CITADOS))
        assert "Para revisar" in txt
        assert "EL REPORTE DE RESULTADO" in txt
        assert "no se halló en los PDF radicados" in txt

    def test_el_pie_dice_donde_se_busco(self, tmp_path):
        txt = _texto(_pintar(tmp_path, ESTA, CITADOS))
        assert "Se buscó en 9 PDF radicados de la factura" in txt
        assert "2 son escaneados y no dan página" in txt

    def test_todavia_no_se_sabe_no_es_falta(self, tmp_path):
        txt = _texto(_pintar(tmp_path, ESTA, ARMANDOSE))
        assert "todavía no se sabe" in txt
        assert "Falta" not in txt

    def test_sin_el_dato_no_cambia_nada(self, tmp_path):
        assert _pintar(tmp_path, ESTA, None) == _pintar(tmp_path, ESTA)
        assert "Lo que el escrito cita" not in _pintar(tmp_path, ESTA, None)

    def test_sin_panel_de_soportes_igual_se_pinta(self, tmp_path):
        html = _pintar(tmp_path, None, CITADOS)
        txt = _texto(html)
        assert "Lo que el escrito cita" in txt and "página 3" in txt
        # Sola, la tarjeta entera es trabajo interno: tampoco va en el papel.
        assert html.startswith('<div class="card-premium no-print"')
        assert _pintar(tmp_path, None, None) == ""

    def test_no_va_en_el_papel(self, tmp_path):
        html = _pintar(tmp_path, None, CITADOS, solo_citados=True)
        assert html.startswith('<div class="no-print"')

    def test_solo_variables_de_color(self):
        tramo = _tramo()
        cuerpo = tramo[tramo.index("var renderSoportesCitados = function(") :]
        assert not re.search(r"#[0-9a-fA-F]{3,8}\b", cuerpo), "un color escrito a mano"

    def test_el_nombre_del_archivo_sale_escapado(self, tmp_path):
        malo = json.loads(json.dumps(CITADOS))
        malo["citas"][0]["archivo"] = "<img src=x onerror=alert(1)>.pdf"
        html = _pintar(tmp_path, ESTA, malo)
        assert "<img" not in html
        assert "&lt;img" in html

    def test_con_lo_que_exige_la_causal_citado_el_remate_dice_que_ya_lo_nombra(self, tmp_path):
        txt = _texto(_pintar(tmp_path, ESTA, EPICRISIS_CITADA))
        assert "El escrito ya lo nombra con su archivo y su página" in txt
        assert "Nómbrelo en el escrito con su folio" not in txt

    def test_si_lo_citado_es_otro_documento_sigue_pidiendo_el_folio(self, tmp_path):
        """Revisión del 28-10: la causal exige la epicrisis y lo citado es la
        descripción quirúrgica (o la historia clínica, que se halla por el
        encabezado). El escrito no nombra la epicrisis: decir «ya lo nombra» era
        falso."""
        for sc in (CITADOS, HISTORIA_SI_EPICRISIS_NO):
            txt = _texto(_pintar(tmp_path, ESTA, sc))
            assert "El escrito ya lo nombra" not in txt
            assert "Nómbrelo en el escrito con su folio" in txt

    def test_la_epicrisis_del_hev_es_una_pista(self, tmp_path):
        """Yesid, 28-10-2026: la hoja del HEV sale como pista, no como cita. El
        escrito la ofrece y el panel sigue diciendo que falta la epicrisis."""
        ev = json.loads(json.dumps(ESTA))
        ev["hay_en_el_expediente"] = [
            {"tipo": "historia_clinica", "nombre": "la historia clínica", "archivo": HEV}
        ]
        ev["faltan"] = ["la epicrisis"]
        html = _pintar(tmp_path, ev, EPICRISIS_PISTA_EN_EL_HEV)
        txt = _texto(html)
        assert "Citado" not in txt
        assert "Para revisar" in txt and "no se halló en los PDF radicados" in txt
        assert f"Puede estar en {HEV}, páginas 3 y 5" in txt and "revíselas" in txt
        assert "Falta la epicrisis" in txt
        assert "#10b981" not in html, "sale con el borde verde de «resuelto»"

    def test_la_pista_de_una_sola_pagina(self, tmp_path):
        sc = json.loads(json.dumps(EPICRISIS_PISTA_EN_EL_HEV))
        sc["citas"][0]["pista"]["paginas"] = [4]
        txt = _texto(_pintar(tmp_path, None, sc, solo_citados=True))
        assert f"Puede estar en {HEV}, página 4" in txt and "revísela." in txt

    def test_sin_pista_no_dice_donde_puede_estar(self, tmp_path):
        txt = _texto(_pintar(tmp_path, ESTA, ARMANDOSE))
        assert "Puede estar en" not in txt

    def test_una_cita_hallada_siempre_dice_citado(self, tmp_path):
        """Desde «Solo lo seguro» no hay citas «para revisar»: lo que se nombra es
        seguro (su archivo propio, o su título con el CUPS en la misma página)."""
        opf = "OPF_900006037_HUS568235.pdf"
        sc = {
            "pdf_en_el_servidor": 1,
            "pdf_leidos": 1,
            "pdf_sin_texto": 0,
            "motivo": None,
            "citas": [
                {
                    "documento": "EL FORMATO MIPRES",
                    "tipo": None,
                    "hallado": True,
                    "archivo": opf,
                    "pagina": 2,
                    "como_se_hallo": "Título «MIPRES» en esa página",
                    "oracion": "EL FORMATO MIPRES OBRA EN EL ARCHIVO OPF_900006037_HUS568235.PDF, "
                    "PÁGINA 2, DE LOS SOPORTES RADICADOS CON LA FACTURA.",
                }
            ],
        }
        txt = _texto(_pintar(tmp_path, None, sc, solo_citados=True))
        assert "Citado" in txt and "Para revisar" not in txt
        assert opf in txt and "página 2" in txt

    def test_sin_leer_ninguno_no_dice_que_no_se_hallo(self, tmp_path):
        """«Todavía no sé» no es «no está» (09-09): con el índice armándose, el
        servidor caído o el tiempo agotado no se buscó en nada."""
        txt = _texto(_pintar(tmp_path, ESTA, ARMANDOSE))
        assert "no se halló" not in txt
        assert "no se pudo buscar todavía" in txt

    def test_sin_lo_hallado_el_remate_sigue_pidiendo_el_folio(self, tmp_path):
        txt = _texto(_pintar(tmp_path, ESTA, ARMANDOSE))
        assert "folio" in txt

    def test_el_resultado_le_pasa_el_dato(self):
        pagina = INDEX.read_text(encoding="utf-8")
        assert "renderEvidenciaSoportes(d.evidencia_soportes, d.soportes_citados)" in pagina
