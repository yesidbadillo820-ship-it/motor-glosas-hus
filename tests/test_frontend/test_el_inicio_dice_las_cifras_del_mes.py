"""El Inicio dice las cifras del mes (pedido de Yesid, 10-11-2026).

Yesid mandó dos imágenes de ejemplo: «me gustaria que en el inicio salga
valores y datos asi» y «algo asi». En el Inicio de la página nueva salen ahora
el embudo del dinero, las normas que más se citan y el caso del mes, contado
completo. Lo del motor se prueba en tests/test_services/test_inicio_del_mes.py;
aquí, lo que pinta la pantalla: la plata en millones, lo que no tiene dato dice
«sin dato» (no «$ 0»), la cifra que no cabe en su barra va al lado, y el caso
del mes marca qué pasos ya se dieron.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
INICIO = (RAIZ / "static" / "v2" / "v2-inicio.js").read_text(encoding="utf-8")
CSS = (RAIZ / "static" / "v2" / "v2.css").read_text(encoding="utf-8")


def _funcion(nombre: str) -> str:
    """Las funciones del Inicio van dentro de su módulo, con dos espacios."""
    i = INICIO.index(f"  function {nombre}(")
    return INICIO[i : INICIO.index("\n  }\n", i) + 5]


def _node(guion: str):
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    r = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=60, encoding="utf-8"
    )
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


_BASE = (
    "var V2 = {"
    " cop: function(v){ return '$ ' + Math.round(Number(v)||0).toLocaleString('es-CO'); },"
    " num: function(v){ return Math.round(Number(v)||0).toLocaleString('es-CO'); },"
    " vacio: function(t, p){ return '<div class=\"vacio\">' + t + (p ? ' ' + p : '') + '</div>'; },"
    " fechaHora: function(v){ return String(v); },"
    " fechaDia: function(v){ var m = String(v).match(/^(\\d{4})-(\\d{2})-(\\d{2})/); return m[3]+'/'+m[2]+'/'+m[1]; },"
    " MESES: ['enero','febrero','marzo','abril','mayo','junio','julio','agosto','septiembre','octubre','noviembre','diciembre'] };"
    "function esc(s){ return String(s == null ? '' : s).replace(/</g,'&lt;').replace(/\"/g,'&quot;'); }"
    "var cajas = {};"
    "var cont = {querySelector: function(s){ return cajas[s] || (cajas[s] = {innerHTML: '', textContent: ''}); }};"
)


def _con(*nombres: str) -> str:
    return _BASE + "".join(_funcion(n) for n in ("cuantas",) + nombres)


_DATOS = {
    "mes": "2026-11",
    "etiqueta": "noviembre 2026",
    "calculado_en": "2026-11-10T15:56-05:00",
    "embudo": {
        "facturado": {
            "valor": None,
            "facturas": None,
            "fuente": "Radicación de Cuentas del DGH",
            "sin_dato": "Todavía no se ha cargado la Radicación de Cuentas del DGH.",
        },
        "glosado": {
            "valor": 404_115_069,
            "glosas": 791,
            "facturas": 791,
            "sin_fecha_de_recepcion": 7,
            "fuente": "Las glosas que llegaron en el mes",
            "pct_del_facturado": None,
        },
        "respondido": {
            "valor": 0,
            "glosas": 0,
            "tarde": {"glosas": 0, "valor": 0},
            "fuente": "Las respuestas radicadas a tiempo",
            "pct_del_glosado": 0.0,
        },
        "levantado": {
            "valor": 76_800,
            "mesas": 1,
            "pct_de_lo_conciliado": 35.6,
            "fuente": "Las mesas",
        },
        "sostenido": {
            "valor": 138_900,
            "aceptado": 85_100,
            "ratificado": 53_800,
            "mesas": 1,
            "pct_de_lo_conciliado": 64.4,
            "fuente": "Las mesas",
        },
        "ratificadas_sin_mesa": {
            "glosas": 92,
            "valor": 60_292_284,
            "proxima_vence": "2026-11-14",
            "vencidas": 3,
            "fuente": "Las ratificadas",
        },
    },
    "normas": {
        "escritos": 8,
        "normas": [{"norma": "Ley 1438/2011", "materia": "Reforma SGSSS", "escritos": 8}],
        "fuente": "Los escritos",
    },
    "caso": {
        "hay": True,
        "glosa_id": 4846,
        "factura": "HUS0009004846",
        "codigo": "CL0601",
        "entidad": "ENTIDAD FICTICIA E",
        "en_discusion": 18_400_000,
        "plazo_dias_habiles": 3,
        "radicada": None,
        "pasos": [
            {"paso": "Llegó", "fecha": "2026-11-03"},
            {"paso": "Análisis IA", "fecha": "2026-11-04"},
            {"paso": "Radicada", "fecha": None},
            {"paso": "Mesa", "fecha": None},
            {"paso": "Levantada", "fecha": None},
        ],
        "fuente": "La glosa con más plata en discusión",
    },
}


class TestLaPlata:
    def test_en_millones_como_el_ejemplo(self):
        guion = (
            _con("enMillones", "porciento")
            + "console.log(JSON.stringify([enMillones(4812000000), enMillones(1973000000),"
            + " enMillones(18400000), enMillones(76800), porciento(41), porciento(81.65), porciento(null)]));"
        )
        assert _node(guion) == [
            "$ 4.812 M",
            "$ 1.973 M",
            "$ 18,4 M",
            "$ 76.800",
            "41,0 %",
            "81,7 %",
            "—",
        ]


class TestElEmbudo:
    def _pintar(self, datos: dict) -> dict:
        guion = (
            _con(
                "enMillones", "porciento", "diaYMes", "soloElMes", "filasDelEmbudo", "pintarEmbudo"
            )
            + f"var d = {json.dumps(datos)}; pintarEmbudo(cont, d);"
            + "console.log(JSON.stringify({html: cajas['#ini-embudo'].innerHTML,"
            + " mes: cajas['#ini-embudo-mes'].textContent}));"
        )
        return _node(guion)

    def test_lo_que_no_tiene_dato_dice_sin_dato_y_no_cero(self):
        r = self._pintar(_DATOS)
        assert r["mes"] == "· noviembre"
        assert "Todavía no se ha cargado la Radicación de Cuentas del DGH." in r["html"]
        assert "v2-emb-sin-dato" in r["html"] and ">sin dato<" in r["html"]
        assert "$ 404 M" in r["html"]

    def test_la_cifra_que_no_cabe_va_al_lado(self):
        html = self._pintar(_DATOS)["html"]
        assert '<span class="v2-emb-fuera">$ 76.800</span>' in html
        assert '<span class="v2-emb-fuera">$ 138.900</span>' in html
        assert '<span class="v2-emb-fuera">$ 0</span>' in html

    def test_el_pie_dice_lo_que_no_tiene_mesa(self):
        html = self._pintar(_DATOS)["html"]
        assert "Lo que aún no tiene mesa agendada: <b>$ 60,3 M</b> en 92 glosas ratificadas" in html
        assert "la más próxima vence el 14 nov" in html and "3 ya vencidas" in html

    def test_cada_fila_dice_de_donde_sale(self):
        html = self._pintar(_DATOS)["html"]
        assert 'title="$ 76.800 · Las mesas"' in html
        assert "7 sin fecha de recepción" in html

    def test_si_el_motor_no_pudo_calcularlo_lo_dice(self):
        datos = dict(_DATOS, embudo={"error": "No se pudo calcular."})
        assert "No se pudo calcular el embudo." in self._pintar(datos)["html"]


class TestElCasoDelMes:
    def _pintar(self, caso: dict) -> str:
        guion = (
            _con("enMillones", "diaYMes", "pintarCaso")
            + f"var d = {json.dumps(dict(_DATOS, caso=caso))}; pintarCaso(cont, d);"
            + "console.log(JSON.stringify(cajas['#ini-caso'].innerHTML));"
        )
        return _node(guion)

    def test_marca_los_pasos_dados_y_el_que_sigue(self):
        html = self._pintar(_DATOS["caso"])
        assert html.count("v2-caso-hecho") == 2
        assert html.count("v2-caso-sigue") == 1 and html.count("v2-caso-falta") == 2
        assert "<b>Llegó</b><small>3 nov</small>" in html
        assert "$ 18,4 M" in html and "3 días hábiles" in html
        assert 'href="#/bandeja?glosa=4846"' in html

    def test_radicada_o_vencida_lo_dice(self):
        radicada = dict(_DATOS["caso"], radicada="2026-11-09")
        assert "Radicada el 09/11/2026" in self._pintar(radicada)
        vencida = dict(_DATOS["caso"], plazo_dias_habiles=-2)
        assert "Vencida hace 2 días hábiles" in self._pintar(vencida)

    def test_sin_caso_lo_dice(self):
        html = self._pintar({"hay": False, "motivo": "Este mes no ha llegado ninguna glosa."})
        assert "Todavía no hay caso este mes." in html


class TestLasNormas:
    def test_sin_escritos_lo_dice(self):
        guion = (
            _con("soloElMes", "pintarNormas")
            + f"var d = {json.dumps(dict(_DATOS, normas={'escritos': 0, 'normas': [], 'fuente': 'x'}))};"
            + "pintarNormas(cont, d); console.log(JSON.stringify(cajas['#ini-normas'].innerHTML));"
        )
        assert "Todavía no hay escritos este mes." in _node(guion)

    def test_cuenta_en_cuantos_escritos(self):
        guion = (
            _con("soloElMes", "pintarNormas")
            + f"var d = {json.dumps(_DATOS)}; pintarNormas(cont, d);"
            + "console.log(JSON.stringify([cajas['#ini-normas'].innerHTML, cajas['#ini-normas-sub'].textContent]));"
        )
        html, sub = _node(guion)
        assert "Ley 1438/2011" in html and "<b>8</b>" in html
        assert sub == "En cuántos de los 8 escritos de noviembre sale cada una."


class TestElInicioLoMuestra:
    def test_el_bloque_esta_en_el_inicio_y_se_carga(self):
        mostrar = _funcion("mostrar")
        for caja in ('id="ini-mes"', 'id="ini-embudo"', 'id="ini-normas"', 'id="ini-caso"'):
            assert caja in mostrar
        assert "cargarCifrasDelMes(cont);" in mostrar
        assert "api('/inicio/cifras-del-mes' + q)" in _funcion("cargarCifrasDelMes")

    def test_tiene_su_estilo(self):
        for clase in (
            ".v2-emb-fila",
            ".v2-emb-fuera",
            ".v2-emb-sin-dato",
            ".v2-caso-hecho",
            ".v2-norma-pista",
        ):
            assert clase in CSS


class TestSiSeSaleDelInicioNoSePinta:
    """La batería del 10-11-2026 se puso en ROJO: la prueba de «Radicar
    facturas» entra por el Inicio y sale enseguida; cuando llegaban las cifras
    del mes, sus cajas ya no estaban y saltaba «Cannot set properties of null
    (setting 'innerHTML')»."""

    def _correr(self, conectado: bool, falla: bool = False):
        guion = (
            _con("cargarCifrasDelMes")
            + "var pintado = [];"
            + "function pintarEmbudo(){ pintado.push('embudo'); }"
            + "function pintarNormas(){ pintado.push('normas'); }"
            + "function pintarCaso(){ pintado.push('caso'); }"
            + "V2.pintarIconos = function(){}; V2.entidad = function(){ return ''; };"
            + "V2.error = function(c){ c.innerHTML = 'error'; pintado.push('error'); };"
            + f"var bloque = {{isConnected: {json.dumps(conectado)}}};"
            + "var pantalla = {querySelector: function(s){ return s === '#ini-mes' ? bloque : null; }};"
            + (
                "function api(){ return Promise.reject(new Error('sin red')); }"
                if falla
                else "function api(){ return Promise.resolve({}); }"
            )
            + "cargarCifrasDelMes(pantalla);"
            + "setTimeout(function(){ console.log(JSON.stringify(pintado)); }, 20);"
        )
        return _node(guion)

    def test_si_ya_no_esta_el_inicio_no_pinta_ni_falla(self):
        assert self._correr(conectado=False) == []
        assert self._correr(conectado=False, falla=True) == []

    def test_si_sigue_abierto_pinta_las_tres(self):
        assert self._correr(conectado=True) == ["embudo", "normas", "caso"]


class TestSiSeSaleDelInicioTampocoSePintaElResumen:
    """La batería del 17-11-2026 se puso en ROJO por lo mismo del 10-11, en la
    otra respuesta del Inicio: el resumen y las mesas. La prueba de «Radicar
    facturas» entra por el Inicio y sale enseguida; si el resumen llegaba
    después, `pintarHoy` no encontraba su caja y saltaba «Cannot set properties
    of null (setting 'innerHTML')». Pasaba a veces: 4 de 16 corridas en la rama
    principal, con la máquina ocupada."""

    def _correr(self, conectado: bool):
        guion = (
            _con("cargarResumenYMesas")
            + "var pintado = [];"
            + "function pintarHoy(){ pintado.push('hoy'); }"
            + "function pintarTarjetas(){ pintado.push('tarjetas'); }"
            + "function pintarMesas(){ pintado.push('mesas'); }"
            + "function pintarBarras(){ pintado.push('barras'); }"
            + "function filtrosComunes(){ return ''; }"
            + "V2.semana = function(){ return {desde: '2026-11-16', hasta: '2026-11-22'}; };"
            + "V2.entidad = function(){ return ''; };"
            + "V2.pintarIconos = function(){ pintado.push('iconos'); };"
            + "V2.insigniasDe = function(){ pintado.push('insignias'); };"
            + f"var caja = {{isConnected: {json.dumps(conectado)}}};"
            + "var pantalla = {querySelector: function(s){"
            + " return s === '#ini-hoy-lista' ? caja : null; }};"
            + "function api(ruta){ return Promise.resolve("
            + "/resumen/.test(ruta) ? {por_vencer: {umbral_dias: 3}} : {mesas: []}); }"
            + "var estado = {};"
            + "cargarResumenYMesas(pantalla, estado);"
            + "setTimeout(function(){"
            + " console.log(JSON.stringify({pintado: pintado, umbral: estado.umbral})); }, 20);"
        )
        return _node(guion)

    def test_si_ya_no_esta_el_inicio_no_pinta_sus_cajas(self):
        r = self._correr(conectado=False)
        # Las insignias del menú no son del Inicio: esas sí se ponen.
        assert r == {"pintado": ["insignias"], "umbral": 3}

    def test_si_sigue_abierto_pinta_todo(self):
        r = self._correr(conectado=True)
        assert r["pintado"] == ["hoy", "tarjetas", "mesas", "barras", "insignias", "iconos"]

    def test_con_la_funcion_de_verdad_no_falla_al_salir(self):
        """Con `pintarHoy` tal como es: sin la caja, antes fallaba."""
        guion = (
            _con("cargarResumenYMesas", "pintarHoy")
            + "function pintarTarjetas(){} function pintarMesas(){} function pintarBarras(){}"
            + "function filtrosComunes(){ return ''; }"
            + "V2.semana = function(){ return {desde: '2026-11-16', hasta: '2026-11-22'}; };"
            + "V2.entidad = function(){ return ''; };"
            + "V2.pintarIconos = function(){}; V2.insigniasDe = function(){};"
            + "var fallas = [];"
            + "process.on('unhandledRejection', function(e){ fallas.push(String(e.message)); });"
            # Ya se salió: ninguna caja del Inicio está en la pantalla.
            + "var pantalla = {querySelector: function(){ return null; }};"
            + "function api(ruta){ return Promise.resolve("
            + "/resumen/.test(ruta) ? {por_vencer: {umbral_dias: 3}} : {mesas: []}); }"
            + "cargarResumenYMesas(pantalla, {});"
            + "setTimeout(function(){ console.log(JSON.stringify(fallas)); }, 20);"
        )
        assert _node(guion) == []
