"""Un renglón del lote no puede salir contestando la glosa de otro.

15-09-2026. En el lote de 22 conceptos de la factura HUS0000549506, el PDF
consolidado traía páginas repetidas: la 20 y la 21 eran el mismo escrito, y
también la 23 y la 24. Sólo cambiaban el número de página, el consecutivo
GL-XXXX y el CUPS del encabezado — el cuerpo era el del concepto anterior.
Tres renglones quedaron así: 120B01 ($660.300), FMQ0158 ($42.800) y 871121
($5.500). **$708.600** que se regalan si ese PDF se radica.

La causa, encontrada en el código y reproducida:

  1. `analizar()` no avisaba cuando el análisis fallaba. Mostraba un aviso
     en pantalla y hacía `return` a secas — sin lanzar excepción. Por eso el
     `catch` del lote nunca se disparaba y el concepto se contaba como bueno.
  2. Nadie limpia `#result-area` ni `lastResult` entre conceptos. El único
     sitio que lo hace es `nuevaGlosa()`, y el lote no la llama.
  3. El lote entonces fotografiaba lo que había en pantalla —el dictamen del
     concepto ANTERIOR— y lo guardaba con el rótulo del concepto ACTUAL, que
     sí sale de la lista. De ahí el encabezado correcto con el cuerpo ajeno.

El guardarraíl que había, `htmlGenerado.length > 100`, no protegía de nada: el
dictamen viejo mide miles de caracteres.

Esta prueba corre **el bucle de verdad** de `static/index.html` con Node, con
un DOM de mentiras y un `analizar()` que se comporta como el real: cuando el
análisis falla no lanza, no devuelve `true` y deja la pantalla intacta. Que ese
sea el comportamiento real del `analizar()` verdadero lo comprueba la segunda
clase de esta prueba, leyendo su código.
"""

from __future__ import annotations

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


def _funcion(nombre: str) -> str:
    """Saca una función de index.html tal cual está, balanceando llaves."""
    pagina = INDEX.read_text(encoding="utf-8", errors="ignore")
    i = pagina.index(nombre)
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


# Conceptos que fallan en el análisis. No se escogen para que cuadre nada: son
# tres posiciones cualesquiera, una al principio, una en medio y una al final.
FALLAN = "[3, 12, 22]"

BANCO = """
var FALLAN = __FALLAN__;
// ── DOM de mentiras: lo mínimo que toca el bucle ─────────────────────────
var _area = { innerHTML: '', querySelector: function(){ return { scrollTop: 0, addEventListener: function(){} }; } };
var _textarea = { value: '' };
var document = {
  getElementById: function(id){
    if(id === 'result-area') return _area;
    if(id === 'f-glosa') return _textarea;
    return null;
  },
  querySelector: function(){ return null; },
};
var window = {};
var lastResult = null;
var _siguienteId = 3200;

function cargarConceptoDeFactura(k){ _textarea.value = 'TEXTO DE LA GLOSA DEL CONCEPTO ' + k; }
function fmtCOP(v){ return '$' + v; }
function toast(){}
function esc(s){ return String(s || ''); }

// ── analizar() con el MISMO contrato que el real ──────────────────────────
// Camino bueno: pinta el dictamen, llena lastResult y devuelve true.
// Camino malo:  no pinta, no toca lastResult, NO lanza y no devuelve true.
var _vuelta = 0;
async function analizar(){
  _vuelta++;
  if(FALLAN.indexOf(_vuelta) !== -1){ return; }
  _siguienteId++;
  lastResult = { glosa_id: _siguienteId, dictamen: 'DICTAMEN DEL CONCEPTO ' + _vuelta,
                 codigo_glosa: 'X', valor_objetado: '$0', paciente: 'P', tipo: 'T' };
  _area.innerHTML = '<div>DICTAMEN DEL CONCEPTO ' + _vuelta + '</div>'
    + '.'.repeat(500);
  return true;
}
"""

SALIDA = """
(async function(){
  var conceptos = [];
  for(var i = 1; i <= 22; i++){
    conceptos.push({ id: i, concepto_id: i, codigo_glosa: 'G' + i,
                     cups: 'CUPS' + i, valor_objetado: 1000 * i });
  }
  await procesarConceptosSecuencial(conceptos, 0, 22);
  var guardados = window._lote_resultados || [];
  var lineas = [];
  for(var j = 0; j < guardados.length; j++){
    var t = guardados[j];
    var m = /DICTAMEN DEL CONCEPTO (\\d+)/.exec(t.snap ? t.snap.dictamen : '');
    lineas.push(t.cups + ' => ' + (m ? m[1] : '?'));
  }
  process.stdout.write('GUARDADOS=' + guardados.length + '\\n' + lineas.join('\\n'));
})();
"""


def _correr(tmp_path: Path, bucle: str) -> dict[str, str]:
    guion = tmp_path / "lote.mjs"
    guion.write_text(
        BANCO.replace("__FALLAN__", FALLAN)
        + bucle
        + SALIDA.replace("setTimeout(r, 1500)", "setTimeout(r, 0)"),
        encoding="utf-8",
    )
    r = subprocess.run(
        ["node", str(guion)], capture_output=True, text=True, timeout=180, check=False
    )
    assert r.returncode == 0, f"El lote reventó:\n{r.stderr[:2000]}"
    filas = {}
    for linea in r.stdout.splitlines():
        if "=>" in linea:
            cups, quien = linea.split(" => ")
            filas[cups.strip()] = quien.strip()
        elif linea.startswith("GUARDADOS="):
            filas["_total"] = linea.split("=", 1)[1]
    return filas


class TestElLoteDeVerdad:
    """Corre `procesarConceptosSecuencial` tal como está en la página."""

    def test_ninguna_tarjeta_trae_el_dictamen_de_otro_concepto(self, tmp_path):
        bucle = (
            _funcion("async function procesarConceptosSecuencial")
            .replace("setTimeout(r, 1500)", "setTimeout(r, 0)")
            .replace("setTimeout(r, 300)", "setTimeout(r, 0)")
        )
        filas = _correr(tmp_path, bucle)
        ajenas = [
            f"{cups} trae el dictamen del concepto {quien}"
            for cups, quien in filas.items()
            if cups != "_total" and cups != "CUPS" + quien
        ]
        assert not ajenas, "Tarjetas con el escrito de otro renglón: " + "; ".join(ajenas)

    def test_los_conceptos_que_fallaron_no_se_guardan_a_medias(self, tmp_path):
        """19 de 22, no 22 de 22. El auditor tiene que ver que faltan tres."""
        bucle = (
            _funcion("async function procesarConceptosSecuencial")
            .replace("setTimeout(r, 1500)", "setTimeout(r, 0)")
            .replace("setTimeout(r, 300)", "setTimeout(r, 0)")
        )
        filas = _correr(tmp_path, bucle)
        assert filas["_total"] == "19"

    def test_sin_el_arreglo_la_contaminacion_aparece(self, tmp_path):
        """La prueba de que esta prueba sirve: con el código viejo, falla."""
        viejo = _funcion("async function procesarConceptosSecuencial")
        viejo = viejo.replace("setTimeout(r, 1500)", "setTimeout(r, 0)")
        viejo = viejo.replace("setTimeout(r, 300)", "setTimeout(r, 0)")
        viejo = viejo.replace("var _pintoAlgo = await analizar();", "await analizar();")
        viejo = re.sub(
            r"var _esDeEsteConcepto = \(_pintoAlgo === true\)[^;]*;",
            "var _esDeEsteConcepto = true;",
            viejo,
        )
        filas = _correr(tmp_path, viejo)
        ajenas = [
            cups for cups, quien in filas.items() if cups != "_total" and cups != "CUPS" + quien
        ]
        assert len(ajenas) == 3, f"Se esperaban las tres tarjetas contaminadas: {filas}"


class TestAnalizarAvisaCuandoNoPinto:
    """El contrato del que depende todo lo de arriba, leído en el código real."""

    FUENTE = _funcion("async function analizar(modoOverride)")

    def test_devuelve_true_solo_despues_de_pintar(self):
        i_pinta = self.FUENTE.index("renderResult(d);")
        i_marca = self.FUENTE.index("_pintoDictamen = true;")
        assert i_pinta < i_marca, "La marca de éxito no puede ir antes de pintar."

    def test_ninguna_salida_de_error_devuelve_true(self):
        for salida in re.findall(r"return\s+([^;]*);", self.FUENTE):
            limpio = salida.strip()
            assert limpio != "true", "Hay un camino que se declara bueno sin pintar."

    def test_al_final_entrega_el_veredicto(self):
        assert "return _pintoDictamen;" in self.FUENTE


class TestRenderResultNoRevientaPorUnCampoQueFalta:
    """Si reventaba, el dictamen no se pintaba y quedaba el del anterior."""

    # 26-11-2026 (P-256): `renderResult(d, destino)`; el destino es opcional.
    FUENTE = _funcion("function renderResult(d")

    def test_soporta_mensaje_tiempo_ausente_o_nulo(self):
        assert "d.mensaje_tiempo.includes" not in self.FUENTE

    def test_lo_corre_de_verdad_sin_ese_campo(self, tmp_path):
        """Corre la cabecera REAL de la página, con el dato faltante.

        26-10-2026: la cabecera vive en `pintarCabeceraResultado` y el color de
        los términos es el que manda el motor (`color_tiempo`; gris para
        «Fechas no ingresadas», GL-6763). Sin ese color, la regla de antes: lo
        que no dice EXTEMPORÁNEA se trata como en plazo."""
        guion = tmp_path / "rr.mjs"
        guion.write_text(
            "var window = {USER_ROL: ''};\n"
            + _funcion("function escHtml(")
            # P-105 (09-12-2026): el aviso de la etapa que se marcó.
            + _funcion("function _avisoDeLaEtapa(")
            + _funcion("function pintarCabeceraResultado(d)")
            + "process.stdout.write(pintarCabeceraResultado({}) + '|' + "
            "pintarCabeceraResultado({mensaje_tiempo: 'Dentro de términos'}));\n",
            encoding="utf-8",
        )
        r = subprocess.run(
            ["node", str(guion)], capture_output=True, text=True, timeout=30, check=False
        )
        assert r.returncode == 0, f"La cabecera revienta sin mensaje_tiempo:\n{r.stderr[:500]}"
        vacio, en_plazo = r.stdout.split("|")
        assert "res-header" in vacio
        assert "pill-time ok" in en_plazo, "Sin color del motor, se trata como en plazo."


# ── La tarjeta final dice qué faltó y por qué (24-09-2026) ──────────────
#
# En el lote de la HUS0000538275 el concepto AU0602 ($85.000) no se generó. La
# página sí lo avisó, pero el aviso se borra a los 5 segundos, y la tarjeta que
# se queda en pantalla decía «Lote completado — 2 dictámenes generados … Todos
# quedaron guardados». Nada decía que faltaba uno, ni por qué.

SALIDA_TARJETA = """
(async function(){
  window._factura_conceptos = [{ id: 4400 }];   // la glosa padre de la factura
  var conceptos = [];
  for(var i = 1; i <= 22; i++){
    conceptos.push({ id: i, concepto_id: i, codigo_glosa: 'G' + i,
                     cups: 'CUPS' + i, valor_objetado: 1000 * i });
  }
  await procesarConceptosSecuencial(conceptos, 0, 22);
  process.stdout.write(_area.innerHTML + '\\n<!--FALTARON=' + window._lote_faltaron + '-->');
})();
"""


def _tarjeta(tmp_path: Path, fallan: str, motivo_js: str = "'IA no disponible'") -> str:
    banco = (
        BANCO.replace("__FALLAN__", fallan)
        .replace("_vuelta++;", "_vuelta++; window._ultimoErrorAnalisis = null;")
        .replace(
            "if(FALLAN.indexOf(_vuelta) !== -1){ return; }",
            "if(FALLAN.indexOf(_vuelta) !== -1){ window._ultimoErrorAnalisis = "
            + motivo_js
            + "; return; }",
        )
    )
    bucle = (
        _funcion("async function procesarConceptosSecuencial")
        .replace("setTimeout(r, 1500)", "setTimeout(r, 0)")
        .replace("setTimeout(r, 300)", "setTimeout(r, 0)")
    )
    guion = tmp_path / "tarjeta.mjs"
    # 16-12-2026 (PR #1533): el botón de marcar respondida pasa la factura por escHtml.
    escapar = _funcion("function escHtml(") + "\n"
    guion.write_text(banco + escapar + bucle + SALIDA_TARJETA, encoding="utf-8")
    # node escribe UTF-8; sin decirlo, Python en un Windows en español lo lee
    # como cp1252 y «—» llega como «â€”»: el gate del PC saldría ROJO sin defecto.
    r = subprocess.run(
        ["node", str(guion)], capture_output=True, encoding="utf-8", timeout=180, check=False
    )
    assert r.returncode == 0, f"El lote reventó:\n{r.stderr[:2000]}"
    return r.stdout


class TestLaTarjetaDiceLoQueFalto:
    def test_dice_cuales_faltaron_y_por_que(self, tmp_path):
        html = _tarjeta(tmp_path, "[3, 12, 22]", "'Todos los proveedores de IA fallaron'")
        assert "Lote incompleto — 19 de 22" in html
        caja = html[html.index("lote-faltaron") :]
        for n, codigo in ((3, "G3"), (12, "G12"), (22, "G22")):
            assert f"Concepto {n}/22 · <b>{codigo}</b>" in caja, f"no aparece el concepto {n}"
        assert caja.count("<li>") == 3
        assert "Todos los proveedores de IA fallaron" in caja, "falta el motivo"

    def test_no_dice_que_todos_quedaron_guardados(self, tmp_path):
        html = _tarjeta(tmp_path, "[2]")
        assert "Todos quedaron guardados" not in html, (
            "con un concepto faltante, la tarjeta no puede decir que todos quedaron guardados"
        )
        assert "Lote completado" not in html

    def test_sin_fallas_la_tarjeta_sigue_igual(self, tmp_path):
        html = _tarjeta(tmp_path, "[]")
        assert "✓ Lote completado — 22 dictámenes generados" in html
        assert "Todos quedaron guardados" in html
        assert "lote-faltaron" not in html

    def test_si_fallan_todos_tambien_se_dice(self, tmp_path):
        html = _tarjeta(tmp_path, "[" + ", ".join(str(i) for i in range(1, 23)) + "]")
        assert "El lote no generó ningún dictamen" in html
        assert html.count("<li>") == 22

    def test_con_faltantes_no_ofrece_marcar_la_factura_respondida(self, tmp_path):
        """Revisión 24-09: un clic la sacaba de pendientes con un concepto sin contestar."""
        html = _tarjeta(tmp_path, "[2]")
        assert "marcarFacturaRespondida(" not in html
        assert 'data-pa-accion="lote-marcar-respondida"' not in html
        assert "No se puede marcar como RESPONDIDA: faltan 1 concepto(s)." in html

    def test_sin_faltantes_si_la_ofrece(self, tmp_path):
        html = _tarjeta(tmp_path, "[]")
        # Desde el 16-12-2026 (PR #1533) el clic pasa por static/csp-analizar.js, que
        # llama a confirmarDatosLoteYMarcar(4400, …): sin datos que faltan, marca.
        assert 'data-pa-accion="lote-marcar-respondida" data-pa-dato="4400"' in html

    def test_la_lista_roja_no_va_dentro_del_encabezado_fijo(self, tmp_path):
        """Revisión 24-09: dentro del encabezado fijo, con muchas fallas, tapaba
        los dictámenes que sí salieron."""
        html = _tarjeta(tmp_path, "[" + ", ".join(str(i) for i in range(1, 19)) + "]")
        fin_encabezado = html.index("Descargar PDF consolidado")
        caja = html.index("lote-faltaron")
        primer_dictamen = html.index("<details")
        assert fin_encabezado < caja < primer_dictamen

    def test_no_promete_que_el_pdf_nombra_lo_que_falta(self, tmp_path):
        """Revisión 24-09: la portada del consolidado todavía no sabe nombrarlos."""
        html = _tarjeta(tmp_path, "[3]")
        assert "su portada dice" not in html
        assert "NO trae los conceptos de la lista roja" in html

    def test_el_motivo_del_servidor_no_se_pinta_como_html(self, tmp_path):
        html = _tarjeta(tmp_path, "[5]", "'<img src=x onerror=alert(1)>'")
        assert "&lt;img src=x onerror=alert(1)&gt;" in html
        assert "<img src=x" not in html

    def test_el_lote_deja_anotado_cuantos_faltaron(self, tmp_path):
        """Para que el botón del PDF no diga lo contrario que la tarjeta."""
        assert "<!--FALTARON=3-->" in _tarjeta(tmp_path, "[3, 12, 22]")
        assert "<!--FALTARON=0-->" in _tarjeta(tmp_path, "[]")


# ── El aviso del botón «Descargar PDF consolidado» (segunda revisión, 24-09) ──
#
# La tarjeta ya decía «NO trae los conceptos de la lista roja», pero un clic
# después el aviso verde del botón decía «Revise la PORTADA: dice … cuáles
# quedaron sin responder». La portada no los nombra: los que fallaron nunca se
# guardaron. Y su lista de «no responde» todavía mete la glosa padre y análisis
# viejos (PENDIENTE de la bitácora).

AVISO_DEL_PDF = """
var _avisos = [];
function toast(t, m, tipo){ _avisos.push([t, m, tipo]); }
function authH(){ return {}; }
var window = { _lote_resultados: [{ glosa_id: 4630 }, { glosa_id: 4631 }],
               _lote_faltaron: __FALTARON__ };
var URL = { createObjectURL: function(){ return 'blob:x'; }, revokeObjectURL: function(){} };
var document = { createElement: function(){ return { click: function(){}, remove: function(){} }; },
                 body: { appendChild: function(){} } };
function setTimeout(){}
async function fetch(){
  return { ok: true, blob: async function(){ return {}; },
           headers: { get: function(){ return 'attachment; filename="c.pdf"'; } } };
}
__FUNCION__
(async function(){
  await imprimirLoteConsolidado();
  process.stdout.write(JSON.stringify(_avisos));
})();
"""


def _aviso_del_pdf(tmp_path: Path, faltaron: str) -> list[list[str]]:
    import json

    guion = tmp_path / "aviso.mjs"
    guion.write_text(
        AVISO_DEL_PDF.replace("__FALTARON__", faltaron).replace(
            "__FUNCION__", _funcion("async function imprimirLoteConsolidado")
        ),
        encoding="utf-8",
    )
    r = subprocess.run(
        ["node", str(guion)],
        capture_output=True,
        encoding="utf-8",
        timeout=30,
        check=False,
    )
    assert r.returncode == 0, r.stderr[:1000]
    return json.loads(r.stdout)


class TestElAvisoDelPdfNoContradiceLaTarjeta:
    def test_con_faltantes_dice_que_el_pdf_esta_incompleto(self, tmp_path):
        [(titulo, mensaje, tipo)] = _aviso_del_pdf(tmp_path, "2")
        assert titulo == "Consolidado INCOMPLETO"
        assert "NO trae los 2 concepto(s) de la lista roja" in mensaje
        assert tipo == "warning"

    def test_nunca_promete_que_la_portada_nombra_lo_que_falta(self, tmp_path):
        for faltaron in ("0", "2", "undefined"):
            for _, mensaje, _ in _aviso_del_pdf(tmp_path, faltaron):
                assert "quedaron sin responder" not in mensaje
                assert "revise a mano" in mensaje

    def test_sin_faltantes_sale_listo(self, tmp_path):
        [(titulo, _, tipo)] = _aviso_del_pdf(tmp_path, "0")
        assert (titulo, tipo) == ("Consolidado listo", "success")


class TestAnalizarGuardaElMotivo:
    FUENTE = _funcion("async function analizar(modoOverride)")

    def test_empieza_sin_motivo_viejo(self):
        """Si no se limpia, un concepto que falla sin motivo heredaría el del anterior."""
        primeras = self.FUENTE.split("\n", 3)[:3]
        assert any("window._ultimoErrorAnalisis = null;" in x for x in primeras)

    def test_tambien_en_las_salidas_antes_de_llamar_al_servidor(self):
        """Revisión 24-09: sin esto la tarjeta culpaba al «motor» de un análisis
        que ni se pidió (falta la EPS, soporte pesado, sesión vencida)."""
        for motivo in (
            "'no hay EPS seleccionada'",
            "'el texto de la glosa tiene menos de 15 caracteres'",
            "'más de 10 soportes adjuntos'",
            "' supera 15 MB'",
            "'los soportes suman más de 80 MB'",
        ):
            assert motivo in self.FUENTE, f"falta el motivo {motivo}"
        assert self.FUENTE.count("'la sesión venció: vuelva a ingresar'") == 2

    def test_lo_anota_en_cada_salida_de_error_del_servidor(self):
        assert self.FUENTE.count("window._ultimoErrorAnalisis = _motivoDelError(") == 2
        assert "window._ultimoErrorAnalisis = 'no se pudo conectar con el servidor';" in (
            self.FUENTE
        )
