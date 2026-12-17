"""Un botón de un clic que regala plata sobre una cuenta que no cuadra.

17-09-2026. Factura HUS0000549506, concepto 20 — fluoroscopia CUPS 873501.

El cruce contra el contrato salió así:

    facturado por el HUS      $ 330.300
    pactado en el contrato    $  76.200
    objetado por la entidad   $ 109.800

La diferencia entre lo facturado y lo pactado ($254.100) **excede** lo que la
entidad objetó ($109.800). Por eso el propio cruce concluyó «❗ Revisar
manualmente: revisar si hay más CUPS involucrados o si la tarifa cargada es la
correcta», y devolvió `valor_a_aceptar = 0`.

Y justo al lado, la IA recomendaba **ACEPTAR 100 %** con un botón:

    [ Aplicar recomendación ($ 109.800) ]

Dos recomendadores que se contradicen. El que tiene los números del contrato en
la mano dice «no sé». El de la corazonada es el que trae el botón. Un clic y el
hospital regala $109.800 sobre una comparación que el propio motor marcó como
poco confiable.

Nadie los comparaba: el cruce contra el contrato y la acción de la IA salen de
dos caminos distintos del código y se pintan uno debajo del otro sin hablarse.

Ahora, cuando el cruce dice REVISAR, la recomendación de la IA se sigue
mostrando —es información útil— pero SIN botón, y con una línea que explica por
qué. Esa plata se decide mirando el contrato, no de un clic.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
INDEX = RAIZ / "static" / "index.html"

# El concepto 20 tal como salió: la IA dice aceptar, el cruce dice revisar.
FLUOROSCOPIA = {
    "accion_ia": "ACEPTAR_TOTAL",
    "valor_aceptar_ia": 109800,
    "valor_defender_ia": 0,
    "modelo_ia": "groq/openai/gpt-oss-120b",
    "dictamen": "ARGUMENTACIÓN JURÍDICA " + "X" * 400,
    "evidencia_tarifa": {"recomendacion": {"accion": "REVISAR"}},
}
# El concepto 19: el cruce sí cuadra y acepta la diferencia real de $100.
RADIOGRAFIA = {
    "accion_ia": "ACEPTAR_PARCIAL",
    "valor_aceptar_ia": 100,
    "valor_defender_ia": 5400,
    "modelo_ia": "groq/openai/gpt-oss-120b",
    "dictamen": "ARGUMENTACIÓN JURÍDICA " + "X" * 400,
    "evidencia_tarifa": {"recomendacion": {"accion": "ACEPTAR_PARCIAL"}},
}


@pytest.fixture(autouse=True)
def _hay_node():
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")


def _funcion(nombre: str, ultima: bool = False) -> str:
    """La función de la página. Con `ultima`, la última que se llama así: en el
    navegador, de dos funciones con el mismo nombre vale la de más abajo."""
    pagina = INDEX.read_text(encoding="utf-8", errors="ignore")
    i = pagina.rindex(nombre) if ultima else pagina.index(nombre)
    prof, k = 0, pagina.index("{", i)
    while k < len(pagina):
        if pagina[k] == "{":
            prof += 1
        elif pagina[k] == "}":
            prof -= 1
            if prof == 0:
                break
        k += 1
    return pagina[i : k + 1]


def _pintar(dato, tmp_path: Path) -> str:
    guion = tmp_path / "acc.mjs"
    guion.write_text(
        "var _f=new Intl.NumberFormat('es-CO',{style:'currency',currency:'COP',"
        "minimumFractionDigits:0});\n"
        "function fmtCOP(v){return v?_f.format(v):'$0'}\n"
        "function _dictamenLoEscribioLaIA(d){ return String(d.modelo_ia||'') !== 'texto_fijo'; }\n"
        # 16-12-2026 (PR #1533): el botón lleva sus datos en data-pa-dato, pasados por escHtml.
        + _funcion("function escHtml", ultima=True)
        + "\n"
        + _funcion("function renderAccionIA")
        + "\nprocess.stdout.write(renderAccionIA("
        + json.dumps(dato, ensure_ascii=False)
        + ") || '');\n",
        encoding="utf-8",
    )
    r = subprocess.run(
        ["node", str(guion)], capture_output=True, text=True, timeout=30, check=False
    )
    assert r.returncode == 0, f"El recuadro reventó:\n{r.stderr[:600]}"
    return r.stdout


class TestCuandoElCruceNoCuadra:
    def test_no_hay_boton_para_aplicar(self, tmp_path):
        assert "Aplicar recomendación" not in _pintar(FLUOROSCOPIA, tmp_path)

    def test_tampoco_la_llamada_que_aplica(self, tmp_path):
        """Lo que importa no es el rótulo sino que no se pueda disparar. Desde el
        16-12-2026 (PR #1533) el gatillo es `data-pa-accion="aplicar-recomendacion"`,
        que `static/csp-analizar.js` convierte en `aplicarRecomendacionIA`."""
        html = _pintar(FLUOROSCOPIA, tmp_path)
        assert 'data-pa-accion="aplicar-recomendacion"' not in html
        assert "aplicarRecomendacionIA" not in html

    def test_explica_por_que_no_hay_boton(self, tmp_path):
        html = _pintar(FLUOROSCOPIA, tmp_path)
        assert "Sin botón a propósito" in html
        assert "no coincide con lo que la entidad objetó" in html

    def test_sigue_mostrando_la_recomendacion(self, tmp_path):
        """Se le quita el gatillo, no la información."""
        html = _pintar(FLUOROSCOPIA, tmp_path)
        assert "ACEPTAR 100%" in html

    def test_dice_cuanta_plata_esta_en_juego(self, tmp_path):
        assert "109.800" in _pintar(FLUOROSCOPIA, tmp_path)


class TestCuandoElCruceSiCuadra:
    def test_el_boton_sigue_ahi(self, tmp_path):
        html = _pintar(RADIOGRAFIA, tmp_path)
        assert "Aplicar recomendación" in html
        assert 'data-pa-accion="aplicar-recomendacion" data-pa-dato="100"' in html

    def test_no_aparece_el_aviso(self, tmp_path):
        assert "Sin botón a propósito" not in _pintar(RADIOGRAFIA, tmp_path)


class TestSinCruceDeTarifaNoSeEstorba:
    """La mayoría de las glosas no son de tarifa: ahí no hay nada que comparar."""

    def test_sin_evidencia_de_tarifa_el_boton_se_mantiene(self, tmp_path):
        dato = dict(RADIOGRAFIA)
        dato.pop("evidencia_tarifa")
        assert "Aplicar recomendación" in _pintar(dato, tmp_path)

    def test_con_evidencia_pero_sin_recomendacion_tampoco_estorba(self, tmp_path):
        dato = dict(RADIOGRAFIA)
        dato["evidencia_tarifa"] = {"fila_del_catalogo": {}}
        assert "Aplicar recomendación" in _pintar(dato, tmp_path)

    def test_sin_valor_a_aceptar_no_hay_boton_ni_aviso(self, tmp_path):
        dato = dict(FLUOROSCOPIA)
        dato["valor_aceptar_ia"] = 0
        dato["valor_defender_ia"] = 660300
        html = _pintar(dato, tmp_path)
        assert "Aplicar recomendación" not in html
        assert "Sin botón a propósito" not in html
