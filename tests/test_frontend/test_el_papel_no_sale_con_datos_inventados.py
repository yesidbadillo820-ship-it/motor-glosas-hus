"""El documento impreso llevaba un número de objeción inventado.

21-09-2026. Yesid imprimió un dictamen con el botón «🖨 Imprimir / PDF
radicable» y mandó el papel. Esto es lo que decía:

    Nº OBJECIÓN: 169353          VALOR OBJETADO: $ 0.00
    FACTURA: HUS468334           RADICADO: —
    EPS / PAGADOR: ENTIDAD PAGADORA SIN IDENTIFICAR
    CÓDIGO GLOSA: N/A

Y el nombre del archivo: «Dictamen Glosa N/A».

DOS DEFECTOS, Y EL PRIMERO ES GRAVE.

1. EL NÚMERO DE OBJECIÓN ERA INVENTADO. Salía de
   `Math.floor(100000 + Math.random()*900000)`, y el comentario al lado lo
   decía con todas las letras: «consecutivo ficticio para el doc». Un número
   sacado al azar por el navegador, impreso como número de objeción en un
   papel que firma el hospital, que no corresponde a nada en el sistema de la
   entidad y que cambia cada vez que se imprime la misma glosa. Estaba en los
   DOS caminos de impresión del navegador: el dictamen individual y el PDF
   consolidado del lote.

   Ahora va el consecutivo de verdad —el mismo GL-#### que el dictamen muestra
   en pantalla— y si no lo hay, una raya. Nunca un número inventado.

2. IMPRIMÍA AUNQUE NO HUBIERA NADA QUE RADICAR. El motor sabía que le faltaban
   los datos —los pintó como «N/A» y «$0.00»— y aun así sacó el papel. Un
   escrito que reclama cero pesos por una causal que no nombra, a una entidad
   que no identifica, la entidad lo desestima sin entrar a leerlo. Ahora el
   botón se niega y dice qué falta.

Estas pruebas corren el freno de verdad con Node, como las demás de esta
carpeta, y vigilan el código de impresión para que el número inventado no
vuelva por la puerta de atrás.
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


@pytest.fixture(autouse=True)
def _hay_node():
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")


@pytest.fixture(scope="module")
def pagina() -> str:
    return INDEX.read_text(encoding="utf-8", errors="ignore")


def _falta(res, eps, factura, tmp_path: Path, pagina: str) -> list:
    """Corre loQueLeFaltaParaRadicar() de verdad, en Node."""
    ini = pagina.index("function loQueLeFaltaParaRadicar(")
    fin = pagina.index("function imprimirDictamen(")
    guion = tmp_path / "freno.mjs"
    guion.write_text(
        pagina[ini:fin]
        + "\nprocess.stdout.write(JSON.stringify(loQueLeFaltaParaRadicar("
        + json.dumps(res, ensure_ascii=False)
        + ", "
        + json.dumps(eps, ensure_ascii=False)
        + ", "
        + json.dumps(factura, ensure_ascii=False)
        + ")));\n",
        encoding="utf-8",
    )
    r = subprocess.run(
        ["node", str(guion)], capture_output=True, text=True, timeout=30, check=False
    )
    assert r.returncode == 0, f"El freno reventó:\n{r.stderr}"
    return json.loads(r.stdout)


BUENO = {"codigo_glosa": "TA0801", "valor_objetado": "$ 5.500", "glosa_id": 4360}


class TestElPapelDeYesidNoSeImprime:
    """El caso exacto que salió: todo en blanco y aun así imprimió."""

    def test_el_dictamen_que_llego_no_pasa(self, tmp_path, pagina):
        falta = _falta(
            {"codigo_glosa": "N/A", "valor_objetado": "$ 0.00", "glosa_id": 1},
            "ENTIDAD PAGADORA SIN IDENTIFICAR",
            "HUS468334",
            tmp_path,
            pagina,
        )
        assert "el código de la glosa" in falta
        assert "el valor objetado" in falta
        assert "la entidad pagadora" in falta

    @pytest.mark.parametrize("cod", ["N/A", "NA", "n/a", "", "   ", "—"])
    def test_un_codigo_de_glosa_que_no_es_codigo(self, cod, tmp_path, pagina):
        falta = _falta(
            {**BUENO, "codigo_glosa": cod}, "FAMISANAR EPS", "HUS0000549506", tmp_path, pagina
        )
        assert falta == ["el código de la glosa"]

    @pytest.mark.parametrize("val", ["$ 0.00", "$0", "0", "", "$ 0"])
    def test_no_se_radica_un_reclamo_de_cero_pesos(self, val, tmp_path, pagina):
        falta = _falta(
            {**BUENO, "valor_objetado": val}, "FAMISANAR EPS", "HUS0000549506", tmp_path, pagina
        )
        assert falta == ["el valor objetado"]

    @pytest.mark.parametrize("eps", ["ENTIDAD PAGADORA SIN IDENTIFICAR", "—", ""])
    def test_no_se_radica_sin_saber_a_quien(self, eps, tmp_path, pagina):
        falta = _falta(BUENO, eps, "HUS0000549506", tmp_path, pagina)
        assert falta == ["la entidad pagadora"]

    def test_sin_numero_de_factura_tampoco(self, tmp_path, pagina):
        assert _falta(BUENO, "FAMISANAR EPS", "—", tmp_path, pagina) == ["el número de factura"]


class TestLoQueSiSeImprime:
    def test_un_dictamen_completo_pasa(self, tmp_path, pagina):
        assert _falta(BUENO, "FAMISANAR EPS", "HUS0000549506", tmp_path, pagina) == []

    def test_el_valor_con_puntos_de_miles_se_lee_bien(self, tmp_path, pagina):
        """«$ 5.349.321» no puede confundirse con cero."""
        res = {**BUENO, "valor_objetado": "$ 5.349.321"}
        assert _falta(res, "DISPENSARIO MEDICO", "HUS0000548808", tmp_path, pagina) == []

    def test_una_eps_cualquiera_no_dispara_el_freno(self, tmp_path, pagina):
        for eps in ["COOSALUD EPS", "NUEVA EPS", "DISPENSARIO MEDICO", "SANITAS"]:
            assert _falta(BUENO, eps, "HUS0000549506", tmp_path, pagina) == []


class TestElNumeroInventadoNoVuelve:
    """Vigila el código de impresión. El defecto no era una cadena de texto:
    era un `Math.random()` puesto donde va un número de objeción."""

    def _cuerpo(self, pagina: str, desde: str, hasta: str) -> str:
        return pagina[pagina.index(desde) : pagina.index(hasta)]

    def test_el_dictamen_individual_no_sortea_su_consecutivo(self, pagina):
        cuerpo = self._cuerpo(
            pagina, "function imprimirDictamen(", "function imprimirDictamenModal("
        )
        vivas = [ln for ln in cuerpo.split("\n") if "Math.random" in ln and "//" not in ln]
        assert not vivas, f"Volvió el número inventado: {vivas}"

    def test_el_pdf_consolidado_tampoco(self, pagina):
        cuerpo = self._cuerpo(
            pagina, "function imprimirLoteConsolidado(", "function setRefinarInline("
        )
        vivas = [ln for ln in cuerpo.split("\n") if "Math.random" in ln and "//" not in ln]
        assert not vivas, f"Volvió el número inventado: {vivas}"

    def test_ninguno_de_los_dos_rotula_ya_un_Nº_OBJECION(self, pagina):
        """La etiqueta prometía el número de la entidad y traía uno nuestro."""
        for linea in pagina.split("\n"):
            if "Nº OBJECIÓN" in linea and not linea.strip().startswith("//"):
                pytest.fail(f"Sigue rotulando «Nº OBJECIÓN»: {linea.strip()[:90]}")

    def test_el_consecutivo_que_se_imprime_es_el_de_verdad(self, pagina):
        """GL-#### es el mismo que el auditor ve en pantalla."""
        assert (
            "var consecutivoHus = lastResult.glosa_id ? ('GL-' + lastResult.glosa_id) : '—';"
            in pagina
        )
        assert "'GL-' + (s.glosa_id || rr.glosa_id)" in pagina

    def test_el_freno_corre_antes_de_abrir_la_ventana(self, pagina):
        """Si se valida después, el navegador ya abrió una pestaña con el papel
        malo adentro — y el auditor lo imprime igual."""
        cuerpo = self._cuerpo(
            pagina, "function imprimirDictamen(", "function imprimirDictamenModal("
        )
        assert cuerpo.index("loQueLeFaltaParaRadicar(lastResult") < cuerpo.index("window.open("), (
            "El freno quedó DESPUÉS de abrir la ventana de impresión."
        )


class TestLaPaginaSigueParseando:
    """La red de abajo del todo.

    `static/index.html` tiene más de 27.000 líneas y se edita con scripts. Un
    paréntesis de más en cualquier parte no rompe una función: deja la PANTALLA
    EN BLANCO, porque el navegador descarta el bloque `<script>` entero. No
    había ninguna prueba que lo vigilara.
    """

    def test_el_javascript_de_la_pagina_compila(self, tmp_path, pagina):
        bloques = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", pagina, re.S)
        assert bloques, "No se encontró el bloque de JavaScript de la página."
        for i, bloque in enumerate(bloques):
            if not bloque.strip():
                continue
            js = tmp_path / f"bloque{i}.js"
            js.write_text(bloque, encoding="utf-8")
            r = subprocess.run(
                ["node", "--check", str(js)],
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
            assert r.returncode == 0, (
                f"El bloque <script> #{i} no compila — la pantalla saldría en blanco:\n"
                f"{r.stderr.strip()[-400:]}"
            )
