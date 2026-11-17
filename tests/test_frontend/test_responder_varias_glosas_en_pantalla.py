"""El filtro y la respuesta masiva, ejecutando el JavaScript de verdad
(21-08-2026).

Pedido de Yesid: «hay glosas que vienen por 7 ítems y a esos 7 se les da la
misma respuesta, y hoy por hoy lo hacen uno a uno».

Estas pruebas NO leen el HTML como texto: sacan las funciones reales del
portal y las corren en node. Es la única forma de saber que funcionan —el
20-08 una prueba que leía texto dejó pasar un paréntesis suelto que dejó al
hospital sin poder entrar.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RUTA = Path(__file__).resolve().parents[2] / "static" / "index.html"


def _html() -> str:
    return RUTA.read_text(encoding="utf-8")


def _fuente_de(nombre: str, texto: str) -> str:
    """Saca una función completa del HTML, contando llaves."""
    m = re.search(r"^(?:async\s+)?function\s+" + re.escape(nombre) + r"\s*\(", texto, re.M)
    assert m, f"no se encontró la función {nombre} en index.html"
    i = texto.index("{", m.end() - 1)
    hondo = 0
    for j in range(i, len(texto)):
        if texto[j] == "{":
            hondo += 1
        elif texto[j] == "}":
            hondo -= 1
            if hondo == 0:
                return texto[m.start() : j + 1]
    raise AssertionError(f"{nombre} quedó sin cerrar")


def _correr(guion: str) -> str:
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    r = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=30, encoding="utf-8"
    )
    assert r.returncode == 0, f"el JavaScript falló:\n{r.stderr[:900]}"
    return r.stdout.strip()


# La factura real de Yesid: la causal 3209 sobre RX de pie y RX de pierna.
_GLOSAS = [
    {
        "id": 1,
        "causal_codigo": "3209",
        "causal_texto": "La ayuda diagnóstica no tiene justificación",
        "clasificacion": "PERTINENCIA",
        "codigo": "21101",
        "descripcion": "Mano, dedos, puño",
        "valor_glosado": 73500,
        "decision": "",
    },
    {
        "id": 2,
        "causal_codigo": "3209",
        "causal_texto": "La ayuda diagnóstica no tiene justificación",
        "clasificacion": "PERTINENCIA",
        "codigo": "21102",
        "descripcion": "Brazo, pierna, rodilla",
        "valor_glosado": 95400,
        "decision": "",
    },
    {
        "id": 3,
        "causal_codigo": "3206",
        "causal_texto": "El material no está justificado",
        "clasificacion": "PERTINENCIA",
        "codigo": "2016DM",
        "descripcion": "Catéter intravenoso",
        "valor_glosado": 5100,
        "decision": "SE ACEPTA",
    },
    {
        "id": 4,
        "causal_codigo": "4506",
        "causal_texto": "El material hace parte de otro servicio",
        "clasificacion": "FACTURACION",
        "codigo": "2020DM",
        "descripcion": "Apósito adhesivo",
        "valor_glosado": 94200,
        "decision": "",
    },
    {
        "id": 5,
        "causal_codigo": "4506",
        "causal_texto": "El material hace parte de otro servicio",
        "clasificacion": "PERTINENCIA",
        "codigo": "2020DM-2",
        "descripcion": "Apósito, otra área",
        "valor_glosado": 12000,
        "decision": "",
    },
]


def _base(*nombres: str) -> str:
    t = _html()
    return "\n".join(_fuente_de(n, t) for n in nombres)


class TestElAgrupador:
    def _grupos(self) -> list:
        guion = (
            _base("gaClasifEfectiva", "gaGrupos")
            + "\nconsole.log(JSON.stringify(gaGrupos({glosas: %s}).map(function(g){"
            "return {causal:g.causal, clasif:g.clasificacion, n:g.filas.length};})));"
            % json.dumps(_GLOSAS, ensure_ascii=False)
        )
        return json.loads(_correr(guion))

    def test_agrupa_la_causal_que_se_repite(self):
        g = self._grupos()
        assert {"causal": "3209", "clasif": "PERTINENCIA", "n": 2} in g

    def test_una_causal_que_viene_una_sola_vez_no_es_grupo(self):
        """Una alerta de «esta causal viene 1 vez» es ruido."""
        assert not [x for x in self._grupos() if x["causal"] == "3206"]

    def test_la_4506_no_mezcla_facturacion_con_pertinencia(self):
        """La 4506 se reparte glosa por glosa entre dos áreas. Si se agruparan
        juntas, un gestor de facturación arrastraría las de la médica
        auditora."""
        cuatro = [x for x in self._grupos() if x["causal"] == "4506"]
        assert not cuatro, "la 4506 quedó agrupada pese a ser de dos áreas distintas"


class TestElAviso:
    def _html_aviso(self, glosas) -> str:
        guion = (
            "function escHtml(s){return String(s==null?'':s).replace(/[&<>\"']/g,function(c){"
            "return {'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',\"'\":'&#39;'}[c];});}\n"
            + _base("gaClasifEfectiva", "gaGrupos", "gaAvisoRepetidas")
            + "\nconsole.log(gaAvisoRepetidas({glosas: %s}));"
            % json.dumps(glosas, ensure_ascii=False)
        )
        return _correr(guion)

    def test_dice_cuantas_veces_viene_y_cuantas_faltan(self):
        h = self._html_aviso(_GLOSAS)
        assert "3209" in h
        assert "2 glosas" in h
        assert "2 sin responder" in h
        assert "Responder las 2 juntas" in h

    def test_sin_causales_repetidas_no_pinta_nada(self):
        h = self._html_aviso([_GLOSAS[2]])
        assert h.strip() == "", "no puede salir un aviso vacío cuando no hay nada que agrupar"

    def test_cuenta_bien_lo_ya_respondido(self):
        glosas = [dict(_GLOSAS[0]), dict(_GLOSAS[1])]
        glosas[0]["decision"] = "SE OBJETA"
        h = self._html_aviso(glosas)
        assert "2 glosas" in h
        assert "1 sin responder" in h


class TestLaBarraDeFiltro:
    def _barra(self, glosas) -> str:
        guion = (
            "function escHtml(s){return String(s==null?'':s).replace(/[&<>\"']/g,function(c){"
            "return {'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',\"'\":'&#39;'}[c];});}\n"
            "var GA_FILTRO={texto:'',causal:'',clasificacion:'',estado:''};\n"
            + _base("gaClasifEfectiva", "gaBarraFiltro")
            + "\nconsole.log(gaBarraFiltro({glosas: %s}));" % json.dumps(glosas, ensure_ascii=False)
        )
        return _correr(guion)

    def test_ofrece_solo_las_causales_de_esta_factura(self):
        """Nunca una causal que no está: las opciones salen de los datos."""
        h = self._barra(_GLOSAS)
        assert "3209 (2)" in h
        assert "4506 (2)" in h
        assert "9999" not in h

    def test_con_pocas_filas_el_filtro_estorba_y_no_sale(self):
        assert self._barra(_GLOSAS[:3]).strip() == ""

    def test_avisa_que_los_totales_no_cambian(self):
        """Si el filtro moviera los totales de arriba, el gestor no sabría
        cuánto lleva de verdad."""
        assert 'id="ga-filtro-cuenta"' in self._barra(_GLOSAS)


class TestLasFilasTraenConQueFiltrar:
    def test_el_html_marca_causal_clasificacion_y_estado(self):
        t = _html()
        for attr in ("data-ga-fila", "data-causal", "data-clasif", "data-decidida", "data-busca"):
            assert attr in t, f"falta {attr}: el filtro no tendría con qué trabajar"

    def test_el_texto_de_busqueda_junta_lo_que_el_gestor_escribiria(self):
        t = _html()
        i = t.index("var busca = [")
        trozo = t[i : i + 260]
        for campo in (
            "causal_codigo",
            "causal_texto",
            "codigo",
            "descripcion",
            "observacion_tecnico",
        ):
            assert campo in trozo


class TestLaPlataNoSeComparte:
    def test_el_cuadro_dice_que_no_toca_valores(self):
        t = _html()
        assert "No se toca ningún valor ni cantidad" in t

    def test_el_envio_no_manda_valor_ni_cantidad(self):
        """Protección estructural: si el lote pudiera escribir plata, una
        respuesta masiva podría aceptar de más sobre un ítem chico."""
        t = _html()
        i = t.index("respuesta-en-lote")
        trozo = t[i : i + 700]
        assert "valor_aceptado" not in trozo
        assert "cantidad_aceptada" not in trozo


class TestNoSeInventanFunciones:
    def test_todo_lo_que_llama_existe(self):
        """El 20-08 se llamó a una función que no existía y el error solo
        aparecía al apretar el botón."""
        t = _html()
        for nombre in (
            "gaModal",
            "gaCerrarModal",
            "gaGrupos",
            "gaAplicarFiltro",
            "gaAvisoRepetidas",
            "gaLoteMarcar",
            "gaLoteContar",
        ):
            assert re.search(r"^function\s+" + nombre + r"\s*\(", t, re.M), (
                f"se llama a {nombre} pero no está definida"
            )


# --- 17-11-2026: «marcar todas», renglones en orden y respuesta masiva ------
#
# Pantallazo de Yesid con 128 glosas de la causal 4010, todas ya con «SE
# OBJETA»: «no tenemos una opcion para marcar todo rapido y como en la foto sale
# todo desordenado y la idea es que se pueda colocar masiva tambien».

_ESC = (
    "function escHtml(s){return String(s==null?'':s).replace(/[&<>\"']/g,function(c){"
    "return {'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',\"'\":'&#39;'}[c];});}\n"
    "function fmtCOP(v){ return '$ ' + v; }\n"
)

# Una casilla de mentira: lo justo que usan las funciones de la ventana.
_CAJAS = """
function Caja(id, ya, marcada){ this.value=String(id); this.checked=!!marcada; this._ya=ya||''; }
Caja.prototype.getAttribute=function(n){ return n==='data-ya' ? (this._ya||null) : null; };
var CAJAS=[], EL={'ga-lote-todas':{checked:false, indeterminate:false},
                  'ga-lote-cuenta':{innerHTML:''}, 'ga-lote-obs':{value:''},
                  'ga-lote-decision':{value:''}, 'ga-lote-aplicar':{disabled:false, textContent:''}};
var document={
  querySelectorAll:function(q){
    if(q==='.ga-lote-item') return CAJAS;
    if(q==='.ga-lote-item:checked') return CAJAS.filter(function(c){ return c.checked; });
    return [];
  },
  getElementById:function(i){ return EL[i] || null; }
};
"""


def _grupo_4010(n: int, decididas: int) -> list:
    return [
        {
            "id": i + 1,
            "causal_codigo": "4010",
            "causal_texto": "Ítem ya cobrado en la misma u otra factura",
            "clasificacion": "FACTURACION",
            "codigo": f"MED{i + 1}",
            "descripcion": f"Medicamento {i + 1}",
            "valor_glosado": 1000 * (i + 1),
            "decision": "SE OBJETA" if i < decididas else "",
        }
        for i in range(n)
    ]


class TestLosRenglonesQuedanEnOrden:
    def test_la_casilla_ya_no_se_estira(self):
        """La regla global «input{width:100%}» estiraba la casilla dentro del
        renglón, y cada uno quedaba corrido a un lado distinto."""
        t = _html()
        i = t.index(".ga-lote-fila input[type=checkbox]")
        regla = t[i : t.index("}", i)]
        assert "width:auto" in regla and "flex:0 0 auto" in regla

    def test_cada_renglon_usa_la_clase_y_no_estilos_sueltos(self):
        h = TestMarcarTodas()._ventana(_grupo_4010(3, 1))
        assert h.count('class="ga-lote-fila') == 3
        assert 'class="ga-lote-fila ya"' in h, "la que ya tiene decisión sale resaltada"


class TestMarcarTodas:
    def _ventana(self, glosas) -> str:
        guion = (
            _ESC
            + "var GA_DATOS={glosas: %s};\n" % json.dumps(glosas, ensure_ascii=False)
            + "var VENTANA='';\nfunction gaModal(t, h){ VENTANA = t + '\\n' + h; }\n"
            + "function gaLoteContar(){}\nfunction toast(){}\n"
            + _base("gaClasifEfectiva", "gaGrupos", "gaAbrirLote")
            + "\ngaAbrirLote('4010','FACTURACION'); console.log(VENTANA);"
        )
        return _correr(guion)

    def test_trae_la_casilla_de_marcar_todas(self):
        h = self._ventana(_grupo_4010(128, 128))
        assert "Responder 128 glosas de una vez" in h
        assert 'id="ga-lote-todas"' in h and "Marcar todas (128)" in h
        assert 'id="ga-lote-cuenta"' in h

    def test_las_ya_decididas_salen_desmarcadas_y_marcadas_como_tales(self):
        h = self._ventana(_grupo_4010(3, 1))
        cajas = re.findall(r'<input type="checkbox" class="ga-lote-item lote-chk"[^>]*>', h)
        assert len(cajas) == 3
        assert 'data-ya="SE OBJETA"' in cajas[0] and "checked" not in cajas[0]
        assert all(" checked" in c and "data-ya" not in c for c in cajas[1:])

    def test_solo_las_que_faltan_sale_cuando_hay_de_las_dos(self):
        assert "Solo las que faltan (2)" in self._ventana(_grupo_4010(3, 1))
        assert "Solo las que faltan" not in self._ventana(_grupo_4010(3, 3))
        assert "Solo las que faltan" not in self._ventana(_grupo_4010(3, 0))

    def _marcar(self, modo: str) -> dict:
        guion = (
            _CAJAS
            + "CAJAS=[new Caja(1,'SE OBJETA',false), new Caja(2,'SE ACEPTA',false), new Caja(3,'',true)];\n"
            + _base("gaLoteContar", "gaLoteMarcar")
            + "\ngaLoteMarcar('%s');" % modo
            + "console.log(JSON.stringify({marcadas: CAJAS.map(function(c){ return c.checked; }),"
            " todas: EL['ga-lote-todas'], cuenta: EL['ga-lote-cuenta'].innerHTML}));"
        )
        return json.loads(_correr(guion))

    def test_todas_marca_tambien_las_ya_decididas(self):
        r = self._marcar("todas")
        assert r["marcadas"] == [True, True, True]
        assert r["todas"] == {"checked": True, "indeterminate": False}
        assert "<b>3</b> de 3 marcadas" in r["cuenta"]
        assert "2 ya tenían decisión: se les cambia" in r["cuenta"]

    def test_ninguna_desmarca_todo(self):
        r = self._marcar("ninguna")
        assert r["marcadas"] == [False, False, False]
        assert r["todas"] == {"checked": False, "indeterminate": False}
        assert "<b>0</b> de 3 marcadas" in r["cuenta"]

    def test_solo_las_que_faltan_deja_la_casilla_a_medias(self):
        r = self._marcar("faltan")
        assert r["marcadas"] == [False, False, True]
        assert r["todas"] == {"checked": False, "indeterminate": True}
        assert "ya tenían decisión" not in r["cuenta"]


class TestAplicarMasivo:
    def _aplicar(self, cajas_js: str, decision: str = "", confirma: bool = True, falla_en: int = 0):
        guion = (
            _CAJAS
            + cajas_js
            + "\nEL['ga-lote-obs'].value='Ya está cobrado en la factura correcta.';"
            + "EL['ga-lote-decision'].value=%s;\n" % json.dumps(decision)
            + "var LLAMADAS=[], AVISOS=[], PREGUNTAS=[], REFRESCOS=0, CERRADA=false;\n"
            + "function confirm(t){ PREGUNTAS.push(t); return %s; }\n"
            % ("true" if confirma else "false")
            + "function toast(a,b){ AVISOS.push(a + ': ' + b); }\n"
            + "function authH(){ return {}; } function gaBuscar(){ REFRESCOS++; }\n"
            + "function gaCerrarModal(){ CERRADA=true; }\n"
            + "async function fetch(url, op){ var cuerpo=JSON.parse(op.body); LLAMADAS.push(cuerpo.glosa_ids.length);\n"
            + "  if(%d && LLAMADAS.length===%d) return {ok:false, json: async function(){ return {detail:'se cayó la red'}; }};\n"
            % (falla_en, falla_en)
            + "  return {ok:true, json: async function(){ return {aplicadas: cuerpo.glosa_ids.length, omitidas: 0}; }}; }\n"
            + _base("gaAplicarLote")
            + "\ngaAplicarLote('4010','FACTURACION').then(function(){ console.log(JSON.stringify("
            "{llamadas: LLAMADAS, avisos: AVISOS, preguntas: PREGUNTAS, refrescos: REFRESCOS, cerrada: CERRADA})); });"
        )
        return json.loads(_correr(guion))

    def test_mas_de_200_van_por_partes(self):
        """El servidor recibe hasta 200 por vez: con «Marcar todas» un grupo
        grande no puede chocar con ese tope."""
        r = self._aplicar("for(var i=1;i<=450;i++) CAJAS.push(new Caja(i,'',true));")
        assert r["llamadas"] == [200, 200, 50]
        assert r["avisos"] == ["Listo: 450 glosa(s) respondidas de una vez"]
        assert r["cerrada"] and r["refrescos"] == 1
        assert r["preguntas"] == [], "si ninguna tenía decisión no hay nada que preguntar"

    def test_avisa_antes_de_cambiar_las_ya_decididas(self):
        r = self._aplicar(
            "CAJAS=[new Caja(1,'SE OBJETA',true), new Caja(2,'SE OBJETA',true), new Caja(3,'',true)];",
            decision="SE OBJETA",
        )
        assert len(r["preguntas"]) == 1
        assert "2 de las 3 marcadas ya tenían decisión" in r["preguntas"][0]
        assert "la decisión queda SE OBJETA" in r["preguntas"][0]
        assert r["llamadas"] == [3]

    def test_si_dice_que_no_no_se_escribe_nada(self):
        r = self._aplicar("CAJAS=[new Caja(1,'SE OBJETA',true)];", confirma=False)
        assert r["llamadas"] == [] and not r["cerrada"]

    def test_si_se_cae_a_la_mitad_dice_cuantas_quedaron(self):
        r = self._aplicar("for(var i=1;i<=450;i++) CAJAS.push(new Caja(i,'',true));", falla_en=2)
        assert r["llamadas"] == [200, 200]
        assert r["avisos"] == ["Error: 200 ya quedaron respondidas. se cayó la red"]
        assert r["refrescos"] == 1 and not r["cerrada"]


class TestMayusculaMasClicMarcaElTramo:
    def test_la_ultima_casilla_del_tramo_queda_marcada(self):
        """Mayús + clic marca el tramo seguido. El ayudante cancelaba el clic
        (`preventDefault`), y en una casilla eso la devuelve a como estaba: la
        última del tramo quedaba sin marcar. Lo vio el navegador de verdad el
        17-11-2026."""
        guion = (
            "var ESCUCHA=null, CANCELADO=false; window={};\n"
            "var document={addEventListener:function(t, f){ if(t==='click') ESCUCHA=f; }};\n"
            "function Event(n){ this.type=n; }\n"
            "var CAJAS=[];\n"
            "for(var i=0;i<8;i++) CAJAS.push({tagName:'INPUT', type:'checkbox', checked:false,\n"
            "  classList:Object.assign(['ga-lote-item','lote-chk'],{contains:function(c){ return this.indexOf(c)>=0; }}),\n"
            "  dispatchEvent:function(){}, closest:function(){ return {querySelectorAll:function(){ return CAJAS; }}; }});\n"
            + _base("_setupMultiSelectShiftClick")
            + "\n_setupMultiSelectShiftClick();\n"
            "function clic(i, mayus){ CAJAS[i].checked = !CAJAS[i].checked;\n"
            "  ESCUCHA({target:CAJAS[i], shiftKey:mayus, preventDefault:function(){ CANCELADO=true; }}); }\n"
            "clic(1, false); clic(5, true);\n"
            "console.log(JSON.stringify({marcadas: CAJAS.map(function(c){ return c.checked ? 1 : 0; }).join(''),"
            " cancelado: CANCELADO}));"
        )
        r = json.loads(_correr(guion))
        assert r["marcadas"] == "01111100"
        assert r["cancelado"] is False, "cancelar el clic devuelve la última casilla a como estaba"
