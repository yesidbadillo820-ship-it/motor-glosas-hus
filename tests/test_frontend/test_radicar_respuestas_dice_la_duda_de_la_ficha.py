"""«Radicar respuestas por entidad» dice cuándo la ficha quedó por confirmar (17-11-2026).

Con las 15 facturas reales de Yesid, esta pantalla mostraba el correo de CAPITAL
SALUD para SALUD TOTAL y el portal de AXA para MUNDIAL, sin ningún aviso. El
motor ya busca la ficha por el NIT del pagador
(`tests/test_services/test_la_ficha_sale_por_el_nit.py`). Aquí se cuida la
pantalla: muestra de qué ficha salió el canal y, si el motor no pudo
distinguirla, lo dice ANTES de la dirección y del correo, con el motivo.

Las funciones se sacan del archivo de la pantalla y se corren con node: se
prueba lo que pinta, no que el texto esté escrito en el archivo.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
PANTALLA = (RAIZ / "static" / "v2" / "v2-radicacion.js").read_text(encoding="utf-8")
ESTILOS = (RAIZ / "static" / "v2" / "v2.css").read_text(encoding="utf-8")


def _trozo(inicio: str, fin: str) -> str:
    i = PANTALLA.index(inicio)
    return PANTALLA[i : PANTALLA.index(fin, i) + len(fin)]


def _pintar(canal: dict) -> str:
    """Lo que pinta `canalHtml` para ese canal, corrido con node."""
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    guion = "\n".join(
        [
            # El mismo escape de la página (V2.esc), para no depender del navegador.
            "function esc(t){return String(t==null?'':t).replace(/&/g,'&amp;').replace(/</g,'&lt;')"
            ".replace(/>/g,'&gt;').replace(/\"/g,'&quot;').replace(/'/g,'&#39;');}",
            _trozo("  var MODOS = {", "\n  };"),
            _trozo("  function dudaHtml(c) {", "\n  }\n"),
            _trozo("  function canalHtml(c) {", "\n  }\n"),
            f"process.stdout.write(JSON.stringify(canalHtml({json.dumps(canal)})));",
        ]
    )
    r = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=60, encoding="utf-8"
    )
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


SEGURO = {
    "modo": "CORREO",
    "ficha": "SALUD TOTAL - Por filezilla",
    "correo": "glosas@entidad.co",
    "direccion": "",
    "por_confirmar": False,
    "motivo": "",
}
DUDOSO = {
    "modo": "CORREO",
    "ficha": "CAJACOPI EPS S.A.S.",
    "correo": "glosas@otra.co",
    "direccion": "",
    "por_confirmar": True,
    "motivo": "La ficha con ese NIT es «CAJACOPI EPS S.A.S.», y el nombre que trae la glosa "
    "no dice «CAJACOPI»: confirme que es la misma entidad.",
}


class TestLoQuePintaElCanal:
    def test_dice_de_que_ficha_salio(self):
        html = _pintar(SEGURO)
        assert "Ficha: SALUD TOTAL - Por filezilla" in html
        assert "Por correo" in html and "glosas@entidad.co" in html

    def test_sin_duda_no_hay_aviso(self):
        html = _pintar(SEGURO)
        assert "Por confirmar" not in html and "rd-modo-duda" not in html

    def test_con_duda_el_aviso_va_antes_del_correo(self):
        html = _pintar(DUDOSO)
        assert '<span class="rd-modo rd-modo-duda"' in html and ">Por confirmar</span>" in html
        assert html.index("Por confirmar") < html.index("glosas@otra.co")
        assert html.index("Por confirmar") < html.index("Ficha: CAJACOPI EPS S.A.S.")
        assert "no dice «CAJACOPI»" in html  # el motivo, al pasar el cursor

    def test_el_motivo_y_la_ficha_van_escapados(self):
        """Los nombres salen de un Excel que llena una persona."""
        html = _pintar(
            {
                **DUDOSO,
                "ficha": '<img src=x onerror="alert(1)">',
                "motivo": 'x" onmouseover="alert(1)',
            }
        )
        assert "<img" not in html and 'onmouseover="alert' not in html
        assert "&lt;img" in html and "&quot;" in html

    def test_sin_ficha_no_se_inventa_el_renglon(self):
        html = _pintar({"modo": "SIN_DEFINIR", "ficha": None, "por_confirmar": False})
        assert "Ficha:" not in html and "Sin canal en la ficha" in html


class TestLoQueCarteraYaConfirmo:
    """18-11-2026 (OT-13). Yesid: «cajacopi era como se llamaba ahora se llama
    proteger entonces se le contesta a proteger». La ficha todavía se llama
    CAJACOPI: la pantalla dice por qué es la de PROTEGER, sin dejarla en duda."""

    NOTA = "PROTEGER es el nombre de hoy de «CAJACOPI EPS S.A.S.»: es la misma entidad."
    CONFIRMADO = {**DUDOSO, "por_confirmar": False, "motivo": "", "nota": NOTA}

    def test_sale_la_nota_debajo_de_la_ficha_y_sin_por_confirmar(self):
        html = _pintar(self.CONFIRMADO)
        assert "Por confirmar" not in html and "rd-modo-duda" not in html
        assert f'<div class="v2-tenue rd-donde rd-nota">{self.NOTA}</div>' in html
        assert html.index("Ficha: CAJACOPI EPS S.A.S.") < html.index(self.NOTA)
        assert html.index(self.NOTA) < html.index("glosas@otra.co")

    def test_sin_nota_no_se_pinta_el_renglon(self):
        assert "rd-nota" not in _pintar(SEGURO)
        assert "rd-nota" not in _pintar({**SEGURO, "nota": ""})

    def test_la_nota_va_escapada(self):
        html = _pintar({**self.CONFIRMADO, "nota": '<img src=x onerror="alert(1)">'})
        assert "<img" not in html and "&lt;img" in html


class TestElDetalleDeLaEntidad:
    def test_la_lista_de_chequeo_dice_la_duda_en_vez_del_visto_bueno(self):
        chequeo = _trozo("          (c.por_confirmar", "</li>') +")
        assert "⚠️ Canal por confirmar. ' + esc(c.motivo" in chequeo
        # El visto bueno del canal solo sale por la otra rama.
        assert chequeo.index("c.por_confirmar") < chequeo.index("'✅'")

    def test_la_nota_explica_de_donde_sale_la_ficha(self):
        assert "La ficha se busca por el NIT del pagador que trae DGH" in PANTALLA
        assert "«Por confirmar» quiere decir que el motor no pudo distinguirla" in PANTALLA


class TestElColorDelAviso:
    def test_usa_los_colores_del_sistema_y_no_uno_suelto(self):
        """Con los tokens se ve bien en claro y en oscuro (pilar 1)."""
        regla = ESTILOS[ESTILOS.index(".rd-modo-duda {") :].split("}", 1)[0]
        for token in ("var(--st-ambar-fondo)", "var(--st-ambar-borde)", "var(--st-ambar)"):
            assert token in regla
        assert "#" not in regla
