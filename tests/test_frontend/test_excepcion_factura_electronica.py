"""«Radicar sin factura electrónica» en la pantalla de Pre-auditoría (13-10-2026).

Caso: Yesid pidió que HUS0000400825 y HUS0000573099 pasaran sin que
Pre-auditoría les pidiera la factura electrónica. El backend lo permite como
excepción con testigo; esta prueba fija que la PANTALLA:

  · muestra el botón SOLO a coordinación/admin y SOLO cuando la factura está
    bloqueada por la factura electrónica (`bloqueadaFE && ES_ADMIN`),
  · manda el motivo al endpoint correcto y no autoriza sin motivo,
  · con la excepción, habilita «radicar» y dice en la ficha que fue autorizada.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
PAGINA = RAIZ / "static" / "preauditoria.html"
TEXTO = PAGINA.read_text(encoding="utf-8")


def _script() -> str:
    return "\n".join(re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", TEXTO, re.S))


class TestElBoton:
    def test_solo_para_coordinacion_y_solo_si_esta_bloqueada(self):
        js = _script()
        assert re.search(r"bloqueadaFE\s*&&\s*ES_ADMIN", js), "el botón no está gateado"

    def test_el_boton_llama_a_la_funcion(self):
        assert "onclick=\"autorizarSinFE('+f.id+')\"" in TEXTO


class TestLaFuncion:
    def _cuerpo(self) -> str:
        m = re.search(r"async function autorizarSinFE\(id\)\{(.*?)\n\}", _script(), re.S)
        assert m, "no existe autorizarSinFE"
        return m.group(1)

    def test_manda_al_endpoint_correcto(self):
        cuerpo = self._cuerpo()
        assert "/autorizar-sin-fe" in cuerpo
        assert "method:'POST'" in cuerpo
        assert "motivo" in cuerpo

    def test_no_autoriza_sin_motivo(self):
        assert re.search(r"if\(!motivo\)\{[^}]*return", self._cuerpo())

    def test_refresca_la_ventana_al_terminar(self):
        assert "abrirAuditar(id)" in self._cuerpo()


class TestLaFicha:
    def test_radicar_solo_se_bloquea_sin_excepcion(self):
        """El botón Radicar se deshabilita por la F.E. solo si NO hay excepción."""
        js = _script()
        assert "var bloqueadaFE=sinFE && !exceptuadaFE;" in js
        assert re.search(r"\(bloqueadaFE\?'disabled title=\"Sin facturación electrónica", js)

    def test_la_ficha_dice_que_fue_autorizada_y_por_que(self):
        js = _script()
        assert "autorizó radicarla" in js
        assert "esc(f.excepcion_fe)" in js, "el motivo se escapa antes de pintarlo"


class TestElJavascriptCompila:
    """Buscar textos no basta: un error de sintaxis deja la página entera sin
    JavaScript (lección del 20-08-2026 en index.html). La prueba que compila
    los scripts solo mira index.html; esta compila el de Pre-auditoría."""

    def test_el_script_de_la_pagina_compila(self, tmp_path):
        if not shutil.which("node"):  # pragma: no cover
            pytest.skip("node no está instalado en este entorno")
        archivo = tmp_path / "preauditoria.js"
        archivo.write_text(_script(), encoding="utf-8")
        r = subprocess.run(
            ["node", "--check", str(archivo)],
            capture_output=True,
            text=True,
            timeout=60,
            encoding="utf-8",
            errors="replace",
        )
        assert r.returncode == 0, (
            f"el JavaScript de preauditoria.html NO compila:\n{r.stderr[:700]}"
        )
