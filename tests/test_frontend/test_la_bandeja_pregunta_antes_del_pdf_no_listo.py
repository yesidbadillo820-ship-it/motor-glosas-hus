"""La Bandeja: el PDF de un escrito NO LISTO pregunta antes de bajarse (P-210, 25-11-2026).

P-210 (Yesid, 13-11-2026: «Dejarlo así»): el PDF de un escrito NO LISTO pregunta antes de
bajarse y avisa que es para revisar. «Analizar glosa» lo hace desde ese día
(`test_analizar_el_pdf_de_un_escrito_no_listo.py`). El botón «PDF radicable» de la
Bandeja lo bajaba sin decir nada, con la firma del hospital: así pudo salir el de la
HUS0000577566 (FAMISANAR) con su TA0201 NO LISTO, si nadie abría el concepto.

Con un escrito listo, sin calificar o cambiado, todo sigue igual.

Las funciones se corren en Node tal como están en la página, con una pantalla de mentira.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
BANDEJA = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")


def _funcion(nombre: str) -> str:
    m = re.search(r"\n  function " + re.escape(nombre) + r"\s*\([^)]*\)\s*\{", BANDEJA)
    assert m, f"no está la función {nombre}"
    return BANDEJA[m.start() : BANDEJA.index("\n  }\n", m.end()) + 5]


_PANTALLA = r"""
var preguntas = [], pedidos = [], avisos = [], bajados = [];
var contestar = true;
var window = {confirm: function (m) { preguntas.push(m); return contestar; }};
var V2 = {
  bajar: function (blob, nombre) { bajados.push(nombre); },
  aviso: function (texto, tipo) { avisos.push([texto, tipo || '']); },
};
function api(url, op) {
  pedidos.push(url);
  return Promise.resolve({blob: {}, nombre: 'HUS0000577566.pdf'});
}
"""


def _correr(veredicto: dict, contesta: bool, tmp_path: Path) -> dict:
    ficha = {
        "id": 9456,
        "caso": {"factura": "HUS0000577566"},
        "veredicto": veredicto,
        "escrito": {"parrafos": ["ESE HUS NO ACEPTA LA GLOSA."]},
    }
    guion = (
        _PANTALLA
        + _funcion("mensajeDelPdfNoListo")
        + _funcion("bajarElPdf")
        + _funcion("hacer")
        + "\ncontestar = "
        + ("true" if contesta else "false")
        + ";\nvar boton = {disabled: false};\n"
        + "hacer(null, boton, "
        + json.dumps(ficha)
        + ", 'pdf');\n"
        + "setTimeout(function () { process.stdout.write(JSON.stringify({preguntas: preguntas,"
        + " pedidos: pedidos, avisos: avisos, bajados: bajados, boton: boton.disabled})); }, 20);\n"
    )
    archivo = tmp_path / "guion.js"
    archivo.write_text(guion, encoding="utf-8")
    r = subprocess.run(
        ["node", str(archivo)],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
        encoding="utf-8",
    )
    assert r.returncode == 0, f"La pantalla reventó:\n{r.stderr[-2000:]}"
    return json.loads(r.stdout)


NO_LISTO = {
    "estado": "NO_LISTO",
    "motivos": [
        "3 hallazgo(s) GRAVE(S) en la revisión de citas",
        "Dice que la entidad pidió un documento, y la glosa no pide ninguno",
        {"texto": "Dice que la entidad aplicó o usó un código que no está en su glosa"},
        "Un cuarto motivo que no cabe en la pregunta",
    ],
}


class TestConUnEscritoNoListo:
    def test_pregunta_antes_y_dice_por_que(self, tmp_path):
        r = _correr(NO_LISTO, False, tmp_path)
        assert len(r["preguntas"]) == 1
        pregunta = r["preguntas"][0]
        assert pregunta.startswith("Este escrito está NO LISTO PARA RADICAR:")
        assert "• 3 hallazgo(s) GRAVE(S) en la revisión de citas" in pregunta
        # El motivo que llega como objeto también se lee.
        assert "• Dice que la entidad aplicó o usó un código" in pregunta
        # Hasta tres, como en «Analizar glosa».
        assert "cuarto motivo" not in pregunta
        assert "El PDF le sirve para revisarlo, no para radicarlo." in pregunta

    def test_si_dice_que_no_no_baja_nada(self, tmp_path):
        r = _correr(NO_LISTO, False, tmp_path)
        assert r["pedidos"] == [] and r["bajados"] == [] and r["avisos"] == []
        assert r["boton"] is False

    def test_si_dice_que_si_baja_y_avisa_que_es_para_revisar(self, tmp_path):
        r = _correr(NO_LISTO, True, tmp_path)
        assert r["pedidos"] == ["/glosas/9456/dictamen.pdf"]
        assert r["bajados"] == ["HUS0000577566.pdf"]
        texto, tipo = r["avisos"][-1]
        assert tipo == "aviso"
        assert "Es para revisarlo: el escrito está NO LISTO PARA RADICAR" in texto

    def test_sin_motivos_guardados_pregunta_igual(self, tmp_path):
        r = _correr({"estado": "NO_LISTO", "motivos": []}, False, tmp_path)
        assert r["preguntas"][0].startswith("Este escrito está NO LISTO PARA RADICAR.\n\n")


class TestLoDemasSigueIgual:
    def test_listo_no_pregunta_ni_avisa(self, tmp_path):
        r = _correr({"estado": "LISTO", "motivos": []}, False, tmp_path)
        assert r["preguntas"] == []
        assert r["pedidos"] == ["/glosas/9456/dictamen.pdf"]
        assert r["avisos"] == []

    def test_sin_calificar_o_cambiado_no_pregunta(self, tmp_path):
        for estado in ("SIN_CALIFICAR", "ESCRITO_CAMBIO"):
            r = _correr({"estado": estado, "motivos": []}, False, tmp_path)
            assert r["preguntas"] == [], estado
            assert r["pedidos"] == ["/glosas/9456/dictamen.pdf"], estado


def test_las_mismas_palabras_de_analizar_glosa():
    """La pregunta es la de `imprimirDictamen` (static/index.html)."""
    html = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
    for frase in (
        "Este escrito está NO LISTO PARA RADICAR",
        "El PDF le sirve para revisarlo, no para radicarlo. ¿Bajarlo de todas formas?",
    ):
        assert frase in html and frase in BANDEJA, frase
