"""La pantalla nombra la glosa guardada sin factura con el mismo texto (20-10-2026).

Segunda vuelta de la sexta revisión en contra, punto 2. En una FA2702 sin HUS
la factura por confirmar es la OTRA (la que la entidad dice que ya se cobró).
El auditor escribe la buena, como pide el aviso, y vuelve a analizar: la fila
sin factura del primer análisis no se junta con la nueva, porque con el mismo
texto dos glosas distintas pueden nombrar la misma otra factura y juntarlas le
pisaría la plata a la primera. Lo decide Yesid; mientras tanto, el lado
seguro: no se toca lo guardado y se avisa. /analizar devuelve esa fila en
`glosa_sin_factura_del_mismo_texto` y la tarjeta del resultado lo dice, con un
botón para abrirla. Antes quedaban las dos filas sin ningún aviso y lo glosado
salía doble en el Excel del DGH.

La función se EJECUTA con Node contra datos armados.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
HTML = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")


def _funcion(nombre: str) -> str:
    i = HTML.index(f"function {nombre}(")
    siguiente = HTML.find("\nfunction ", i + 1)
    return HTML[i : siguiente if siguiente > 0 else i + 6000]


def _pintar(dato, tmp_path: Path) -> str:
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    guion = tmp_path / "aviso.js"
    guion.write_text(
        "function escHtml(v){if(v===null||v===undefined)return '';"
        "return String(v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')"
        ".replace(/\"/g,'&quot;').replace(/'/g,'&#39;');}\n"
        "function fmtCOP(n){return '$ ' + Math.round(Number(n||0)).toString()"
        ".replace(/\\B(?=(\\d{3})+(?!\\d))/g, '.');}\n"
        + _funcion("pintarGlosaSinFacturaDelMismoTexto")
        + "\nprocess.stdout.write(String(pintarGlosaSinFacturaDelMismoTexto("
        + json.dumps(dato, ensure_ascii=False)
        + ")));\n",
        encoding="utf-8",
    )
    r = subprocess.run(
        ["node", str(guion)], capture_output=True, text=True, timeout=30, check=False
    )
    assert r.returncode == 0, f"La función reventó:\n{r.stderr}"
    return r.stdout


GEMELA = {
    "id": 7,
    "estado": "RESPONDIDA",
    "valor_objetado": 45000,
    "valor_aceptado": 0,
    "codigo_respuesta": "RE9901",
}


class TestElAvisoDeLaGlosaSinFactura:
    def test_nombra_la_glosa_con_su_plata(self, tmp_path):
        html = _pintar(GEMELA, tmp_path)
        assert "GL-7" in html
        assert "sin factura" in html.lower() and "mismo texto" in html
        assert "RESPONDIDA" in html and "$ 45.000" in html and "RE9901" in html

    def test_dice_que_hacer_y_que_no_se_toco(self, tmp_path):
        html = _pintar(GEMELA, tmp_path)
        assert "sale doble" in html, "sin decir por qué importa, el aviso se ignora"
        assert "papelera" in html and "coordinador" in html
        assert "déjela" in html, "si es otra glosa, no hay que hacer nada"

    def test_trae_el_boton_para_abrirla(self, tmp_path):
        html = _pintar(GEMELA, tmp_path)
        assert 'onclick="abrirGlosaDesdeAsistente(7)"' in html
        assert "Abrir GL-7" in html

    def test_no_sale_impreso(self, tmp_path):
        """Es para el gestor, no para la entidad: no va en el PDF radicable."""
        assert "no-print" in _pintar(GEMELA, tmp_path)

    @pytest.mark.parametrize("dato", [None, {}, {"id": 0}, {"id": "abc"}])
    def test_sin_glosa_no_pinta_nada(self, tmp_path, dato):
        assert _pintar(dato, tmp_path) == ""

    def test_el_id_no_mete_codigo_en_el_boton(self, tmp_path):
        html = _pintar(dict(GEMELA, id="7);alert(1"), tmp_path)
        assert "alert" not in html
        assert "abrirGlosaDesdeAsistente(7)" in html

    def test_el_estado_va_escapado(self, tmp_path):
        html = _pintar(dict(GEMELA, estado="<b>X</b>"), tmp_path)
        assert "<b>X</b>" not in html and "&lt;b&gt;X&lt;/b&gt;" in html


class TestLaTarjetaLoMuestra:
    def test_render_result_pinta_el_aviso_con_el_dato_del_servidor(self):
        cuerpo = _funcion("renderResult")
        assert "pintarGlosaSinFacturaDelMismoTexto(d.glosa_sin_factura_del_mismo_texto)" in cuerpo

    def test_va_despues_del_veredicto_y_antes_del_escrito(self):
        cuerpo = _funcion("renderResult")
        i = cuerpo.index("var html = cabecera")
        trozo = cuerpo[i : cuerpo.index(";", cuerpo.index("+ pestanas", i))]
        assert (
            trozo.index("+ veredicto")
            < trozo.index("pintarGlosaSinFacturaDelMismoTexto")
            < trozo.index("+ escrito")
        )
