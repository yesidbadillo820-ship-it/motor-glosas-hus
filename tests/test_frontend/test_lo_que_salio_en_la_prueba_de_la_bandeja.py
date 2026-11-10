"""Lo que salió en la prueba en vivo de la Bandeja de glosas (10-11-2026).

Yesid: «dale, arregle los tres defectos y la lentitud». En la copia de prueba,
con 7.909 glosas ficticias
(`bitacora/2026-11-10_1117_prueba-y-error-de-la-bandeja-de-glosas.md`):

- la página vieja, metida en la nueva, arrancaba su portada entera: 46 pedidos
  en 10 s, con el tablero de vencimientos tres veces (1,5 MB cada una).
  «Vencimientos» tardaba de 12 a 26 s en llenarse; cada pedido solo, medio
  segundo. Sus indicadores de la cabecera, que no se ven, pedían las alertas
  (1 MB) cada 30 s;
- la tarjeta «Críticas» de Vencimientos decía «2 días o menos», y desde el 04-11
  el umbral es 3 (PN-24);
- la búsqueda de la Bandeja solo miraba la pestaña abierta: un paciente con su
  glosa «Levantada» daba «Nada con esos filtros» en «Abiertas».

El aviso rojo de «Mis glosas» (vencidas aparte, sin el tope de 200) se prueba en
tests/test_api/test_sprints_lote_filtros_dashboard.py.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
HTML = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
BANDEJA = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")


def _funcion(nombre: str, fuente: str = HTML, sangria: str = "") -> str:
    """Una función entera, hasta la llave que la cierra (con su sangría: las de
    static/v2 van dentro de una función que las envuelve)."""
    i = fuente.index(f"function {nombre}(")
    fin = "\n" + sangria + "}\n"
    return fuente[i : fuente.index(fin, i) + len(fin)]


def _node(guion: str) -> dict:
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    r = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=60, encoding="utf-8"
    )
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


class TestLaPaginaViejaMetidaNoArrancaSuPortada:
    def test_dentro_de_la_nueva_no_precarga_nada_de_su_portada(self):
        init = _funcion("initApp")
        corte = init.index("if(window.EMBEBIDA && EMBEBIDA.activa){")
        bloque = init[corte : init.index("}", corte)]
        assert "return;" in bloque
        # Lo que pide la portada, y lo que repite cada 30 s, va después del corte.
        for llamada in (
            "loadAlertCount();",
            "loadDash();",
            "loadHist(1);",
            "loadMisGlosas();",
            "setInterval(refrescarKpisHeader, 30000);",
            "setInterval(checkHealth,30000);",
            "setInterval(intelBadge, 300000);",
        ):
            assert init.index(llamada) > corte, llamada
        # Lo que sí sirve dentro de la nueva se queda.
        assert init.index("await loadContratos();") < corte
        assert "mostrarDigestUltimaVisita" in bloque

    def test_analizar_prepara_su_inicio_la_primera_vez_que_se_abre(self):
        init = _funcion("initApp")
        assert (
            "if(!(window.EMBEBIDA && EMBEBIDA.activa) && typeof paInicioSiHaceFalta"
            " === 'function') paInicioSiHaceFalta();" in init
        )
        assert "paPrepararInicio();" not in init
        tab = HTML[HTML.index("if(id==='analizar'){") :][:200]
        assert "paInicioSiHaceFalta();" in tab
        resp = _funcion("responderGlosa")
        assert resp.index("paInicioSiHaceFalta();") > resp.index("panelAnalizar.classList.add")

    def test_el_inicio_de_analizar_se_prepara_una_sola_vez(self):
        guion = (
            "var veces = 0; function paPrepararInicio(){ veces++; }\n"
            + "var _paInicioListo = false;\n"
            + _funcion("paInicioSiHaceFalta")
            + "paInicioSiHaceFalta(); paInicioSiHaceFalta(); paInicioSiHaceFalta();\n"
            + "console.log(JSON.stringify({veces: veces}));"
        )
        assert _node(guion) == {"veces": 1}


class TestLasTarjetasDeVencimientosDicenElUmbralDelMotor:
    def test_no_queda_el_umbral_viejo_escrito_a_mano(self):
        assert "nota:'2 días o menos'" not in HTML
        assert "+escHtml(vencNotaDe(n, VENC.datos.umbrales))+" in _funcion("vencPintarCards")

    def test_la_nota_sale_del_umbral(self):
        niveles = HTML[HTML.index("var VENC_NIVELES = [") :]
        niveles = niveles[: niveles.index("];") + 2]
        guion = (
            niveles
            + "\n"
            + _funcion("vencNotaDe")
            + "var u = {preventivo: 10, alta: 5, critica: 3};\n"
            + "console.log(JSON.stringify({\n"
            + "  notas: VENC_NIVELES.map(function(n){ return vencNotaDe(n, u); }),\n"
            + "  uno: vencNotaDe(VENC_NIVELES[1], {critica: 1}),\n"
            + "  sin: vencNotaDe(VENC_NIVELES[1], null)\n"
            + "}));"
        )
        d = _node(guion)
        assert d["notas"] == [
            "plazo cumplido",
            "3 días o menos",
            "5 días o menos",
            "10 días o menos",
        ]
        assert d["uno"] == "1 día o menos"
        assert d["sin"] == ""


class TestLaBusquedaDeLaBandejaMiraEnTodas:
    def test_si_no_esta_en_la_pestana_la_busca_en_todas_y_dice_donde(self):
        vacio = BANDEJA[BANDEJA.index("if (!d.items.length) {") :]
        vacio = vacio[: vacio.index("return;")]
        assert "if (filtros.q && filtros.pestana !== 'todas') buscarEnTodas(cont, caja);" in vacio
        f = _funcion("buscarEnTodas", BANDEJA, sangria="  ")
        assert "&vista=todas&" in f and "encodeURIComponent(filtros.q)" in f
        assert "if (mio !== pedidoLista || !d.total) return;" in f  # llegó tarde o no está
        assert "aplicarPestana('todas');" in f
        assert "esc(g.factura" in f and "esc(estado)" in f
