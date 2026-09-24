"""La pantalla de pre-auditoría tiene que COMPILAR y verse ordenada.

25-08-2026. Yesid, textual: «hay mucho ruido visual, todos los botones ahí
todos juntos, sin nada de profesionalismo y estética, que es lo que nos debe
caracterizar». En la tabla de oficios los botones se apilaban en dos renglones,
de distinto alto, y el lápiz ✏ ni siquiera se dibujaba en el navegador del
hospital: salía una rayita.

La otra mitad de esta prueba es la red de seguridad que faltaba: la prueba que
compila el JavaScript solo miraba static/index.html, así que un error de
sintaxis en esta página —que se arma entera con cadenas de texto— dejaba la
pantalla muerta sin que ninguna prueba se enterara.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
PAGINA = RAIZ / "static" / "preauditoria.html"


def _texto() -> str:
    return PAGINA.read_text(encoding="utf-8")


def _bloques() -> list[str]:
    return [
        c
        for c in re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", _texto(), re.S)
        if c.strip()
    ]


class TestElJavaScriptCompila:
    """Un error de sintaxis anula TODO el JavaScript de la página: no hay
    tablas, no hay botones, no hay mensaje de error. Solo una pantalla muerta."""

    def test_los_bloques_de_script_compilan(self, tmp_path):
        if not shutil.which("node"):  # pragma: no cover
            pytest.skip("node no está instalado en este entorno")
        bloques = _bloques()
        assert bloques, "no se encontró ningún <script> en la página"
        for i, cuerpo in enumerate(bloques):
            archivo = tmp_path / f"b{i}.js"
            archivo.write_text(cuerpo, encoding="utf-8")
            r = subprocess.run(
                ["node", "--check", str(archivo)],
                capture_output=True,
                text=True,
                timeout=60,
                encoding="utf-8",
                errors="replace",
            )
            assert r.returncode == 0, (
                f"el bloque <script> #{i + 1} NO compila — la pantalla de "
                f"pre-auditoría se queda sin JavaScript:\n{r.stderr[:700]}"
            )


class TestLasAccionesDeCadaFila:
    def test_van_en_una_sola_barra_pareja(self):
        t = _texto()
        assert ".acciones{display:flex" in t, "no existe la barra de acciones"
        assert t.count('<div class="acciones">') >= 4, (
            "alguna tabla quedó con los botones sueltos: la pantalla queda dispareja"
        )
        # Cada barra abierta se cierra: si no, la tabla se desarma.
        assert t.count('<div class="acciones">') == t.count("'</div></td>")

    def test_el_lapiz_es_un_dibujo_y_no_un_emoji(self):
        """El ✏ (U+270F) no se dibuja en el navegador del hospital."""
        t = _texto()
        assert "var ICO_LAPIZ = '<svg" in t
        assert "corregirOficio(" in t and "'+ICO_LAPIZ+'" in t
        assert "'>✏</button>" not in t, "volvió el lápiz en emoji"

    def test_los_botones_de_solo_icono_dicen_qué_hacen(self):
        """Un botón sin palabras necesita título y etiqueta para quien no
        distingue el dibujo."""
        for boton in re.findall(r"<button[^>]*btn-ico[^>]*>", _texto()):
            assert "title=" in boton, f"botón de icono sin título: {boton[:120]}"
            assert "aria-label=" in boton, f"botón de icono sin etiqueta: {boton[:120]}"


class TestLaTablaSeLee:
    def test_los_numeros_van_alineados_a_la_derecha(self):
        t = _texto()
        assert "th.num, td.num{text-align:right" in t
        assert t.count('<th class="num">') >= 4, "los encabezados numéricos no están marcados"
        assert t.count('<td class="num"') >= 4, "las celdas numéricas no están marcadas"

    def test_la_columna_de_envios_no_estira_la_fila(self):
        """Un oficio con 20 envíos hacía la fila tres veces más alta."""
        t = _texto()
        assert "TOPE_ENV" in t, "no hay tope de envíos visibles"
        assert "más</span>" in t, "no dice cuántos envíos quedaron sin mostrar"
        assert "title=\"'+esc(lista.join(' '))+'\"" in t, "la lista completa no queda en el globo"


class TestLosErroresSeEntienden:
    """«[object Object]» no le dice nada a nadie. El servidor manda los errores
    de validación como una lista de objetos, y la pantalla los tiene que
    traducir a español."""

    def test_la_pantalla_traduce_los_errores_del_servidor(self, tmp_path):
        if not shutil.which("node"):  # pragma: no cover
            pytest.skip("node no está instalado en este entorno")
        cuerpo = _bloques()[0]
        m = re.search(r"function mensajeError\(d, status\)\{.*?\n\}", cuerpo, re.S)
        assert m, "no existe la función que traduce los errores"
        prueba = (
            m.group(0)
            + """
const assert = require('assert');
// El caso real: FastAPI manda una lista de objetos.
const largo = mensajeError({detail:[{loc:['body','observaciones'],
  msg:'String should have at most 4000 characters', type:'string_too_long'}]}, 422);
assert.ok(!largo.includes('[object Object]'), 'sigue saliendo [object Object]');
assert.ok(largo.includes('observaciones'), 'no dice en qué campo fue');
assert.ok(largo.includes('muy largo'), 'no lo explica en español: ' + largo);
// Un error normal del sistema sigue mostrándose tal cual.
assert.strictEqual(mensajeError({detail:'El envío ya fue cargado'}, 409), 'El envío ya fue cargado');
// Y si no viene nada, al menos el número.
assert.strictEqual(mensajeError(null, 500), 'Error 500');
"""
        )
        archivo = tmp_path / "err.js"
        archivo.write_text(prueba, encoding="utf-8")
        r = subprocess.run(
            ["node", str(archivo)], capture_output=True, text=True, timeout=60, errors="replace"
        )
        assert r.returncode == 0, r.stderr[:700]

    def test_el_recuadro_no_deja_escribir_mas_de_la_cuenta(self):
        assert 'id="au-obs" rows="4" maxlength="4000"' in _texto()


class TestElChipDelEnvioNoInventa:
    """25-08-2026: los envíos que entraron por la importación del consolidado
    histórico quedaron con «traía 0 facturas» —el Excel no lo decía— y el chip
    pintaba «226945(1/0)» o «226943(0)» en oficios que sí tenían facturas."""

    def test_sin_dato_muestra_lo_que_hay(self, tmp_path):
        if not shutil.which("node"):  # pragma: no cover
            pytest.skip("node no está instalado en este entorno")
        cuerpo = _bloques()[0]
        m = re.search(r"function cuentaEnvio\(e\)\{.*?\n\}", cuerpo, re.S)
        assert m, "no existe la función que arma la cuenta del chip"
        prueba = (
            m.group(0)
            + """
const assert = require('assert');
// El caso que se vio en pantalla: el registro no sabe cuántas traía.
assert.strictEqual(cuentaEnvio({envio:'226943', total_facturas:0, en_este_oficio:0}), '0');
assert.strictEqual(cuentaEnvio({envio:'226945', total_facturas:0, en_este_oficio:1}), '1',
  'con el registro en cero seguía inventando un "1/0"');
// Lo normal no cambia.
assert.strictEqual(cuentaEnvio({envio:'232638', total_facturas:1, en_este_oficio:1}), '1');
assert.strictEqual(cuentaEnvio({envio:'232619', total_facturas:1, en_este_oficio:0}), '0/1');
"""
        )
        archivo = tmp_path / "chip.js"
        archivo.write_text(prueba, encoding="utf-8")
        r = subprocess.run(
            ["node", str(archivo)], capture_output=True, text=True, timeout=60, errors="replace"
        )
        assert r.returncode == 0, r.stderr[:700]

    def test_la_ventana_del_oficio_usa_la_misma_regla(self):
        t = _texto()
        assert "var sinDato=(!e.total_facturas || e.total_facturas<=0);" in t
        assert "var completo=sinDato || (hay===e.total_facturas);" in t


class TestAlertaDeLos12DiasDeFacturacion:
    """23-09-2026: la alerta de los 12 días hábiles que tiene Facturación
    para entregar la factura — debe tener su tarjeta, su tabla y quedar
    conectada a la carga inicial (no solo dibujada y muda)."""

    def test_la_tarjeta_y_la_tabla_existen(self):
        t = _texto()
        assert "Facturas que Facturación aún no ha enviado" in t
        assert "12 días hábiles" in t
        assert 'id="tb-pendientes-fact"' in t
        assert 'id="pf-resumen"' in t

    def test_se_carga_al_entrar_a_fuentes_y_al_abrir_la_pagina(self):
        t = _texto()
        assert "cargarPendientesFacturacion();" in t
        # Al hacer clic en la pestaña Fuentes:
        assert re.search(
            r"if\(v==='fuentes'\)\{[^}]*cargarPendientesFacturacion\(\);?[^}]*\}", t
        ), "no se refresca al entrar a la pestaña Fuentes"

    def test_trae_un_paginador(self):
        """23-09-2026, caso real: la fuente tiene ~190.000 filas y esta
        lista salía completa de un solo golpe — el navegador se congelaba
        armando la tabla ("La página no responde"). Debe pedirse de a
        páginas, igual que la tabla de Oficios."""
        t = _texto()
        assert 'id="pg-pendientes-fact"' in t
        assert "pager(document.getElementById('pg-pendientes-fact')" in t
        assert "per_page=50" in t

    def test_se_refresca_al_subir_un_excel_de_radicacion_nuevo(self):
        """Subir Radicación puede traer facturas nuevas: la alerta debe
        verlas sin que el auditor tenga que cambiar de pestaña."""
        t = _texto()
        assert "if(tipo==='radicacion') cargarPendientesFacturacion();" in t

    def test_la_funcion_compila_y_pinta_la_fila_vencida_en_rojo(self, tmp_path):
        if not shutil.which("node"):  # pragma: no cover
            pytest.skip("node no está instalado en este entorno")
        bloques = _bloques()
        cuerpo = "\n".join(bloques)
        m = re.search(r"async function cargarPendientesFacturacion\(page\)\{.*?\n\}", cuerpo, re.S)
        assert m, "no existe cargarPendientesFacturacion(page)"
        # Se simulan las piezas que la función usa (fetch, DOM) para poder
        # correrla de verdad, no solo mirar el texto.
        prueba = (
            """
const assert = require('assert');
var TOKEN = 'x';
function authH(extra){ return Object.assign({}, extra||{}); }
function esc(t){ return String(t==null?'':t); }
function cop(v){ return '$ '+Math.round(v||0); }
function fDia(iso){ return iso||'—'; }
function cargandoTabla(){}
function errorTabla(){}
var PAGER_LLAMADO = null;
function pager(el,data,fn){ PAGER_LLAMADO = {data:data, fn:fn}; }
var HTML = {};
function el(id){
  if(!HTML[id]) HTML[id] = { _html: '', set innerHTML(v){ this._html = v; }, get innerHTML(){ return this._html; } };
  return HTML[id];
}
var document = { getElementById: el };
var RESP = {
  items: [
    {factura:'HUS1', envio:'1', entidad:'EPS X', valor:100000, f_factura:'2026-05-20',
     dias_habiles:40, vencida:true, texto:'VENCIDA'}
  ],
  total: 1, page: 1, per_page: 50, vencidas: 1, valor_vencido: 100000
};
async function api(url){
  assert.strictEqual(url, '/preauditoria/fuentes/pendientes-facturacion?page=1&per_page=50');
  return RESP;
}
"""
            + m.group(0)
            + """
cargarPendientesFacturacion().then(function(){
  var filas = document.getElementById('tb-pendientes-fact').innerHTML;
  assert.ok(filas.indexOf('#fde8e6') !== -1, 'la vencida no salió resaltada en rojo');
  assert.ok(filas.indexOf('HUS1') !== -1);
  var resumen = document.getElementById('pf-resumen').innerHTML;
  assert.ok(resumen.indexOf('>1<') !== -1, 'no muestra el total');
  assert.ok(PAGER_LLAMADO, 'no llamó al paginador');
  assert.strictEqual(PAGER_LLAMADO.data.total, 1);
  assert.strictEqual(PAGER_LLAMADO.fn, 'cargarPendientesFacturacion');
});
"""
        )
        archivo = tmp_path / "pendientes.js"
        archivo.write_text(prueba, encoding="utf-8")
        r = subprocess.run(
            ["node", str(archivo)], capture_output=True, text=True, timeout=60, errors="replace"
        )
        assert r.returncode == 0, r.stderr[:1500]
