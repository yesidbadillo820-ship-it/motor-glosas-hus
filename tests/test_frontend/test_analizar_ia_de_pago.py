"""«Analizar glosa»: la opción «IA de pago», solo para el administrador (17-11-2026).

Yesid, con 15 facturas reales: «PASA ESTAS 15 POR LA IA DE PAGO PARA QUE SU
RESPUESTA SEA MAS CERTERA». El motor ya la sabe usar para un análisis
(`tests/test_services/test_ia_de_pago_para_un_analisis.py`). Aquí se cuida la
pantalla, con sus funciones corridas en node:

- la opción solo le sale al administrador, y sin la clave sale apagada;
- **el costo se dice antes de gastar** (G-24) y, si se contesta que no, no se
  manda nada;
- vale para UN análisis: después vuelve a «Automático», para que nadie pague de
  más por dejarla puesta;
- «Analizar todos» y las preguntas no la usan.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
HTML = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")


def _trozo(inicio: str, fin: str) -> str:
    i = HTML.index(inicio)
    return HTML[i : HTML.index(fin, i)]


def _funcion(nombre: str) -> str:
    i = HTML.index("function " + nombre + "(")
    return HTML[i : HTML.index("\n}\n", i) + 3]


# De «var PA_IA» hasta antes de la consulta del estado: lo escogido, la pregunta
# del costo, el botón que lo dice y el nombre del modelo.
_LO_ESCOGIDO = _trozo(
    "var PA_IA = { modo: 'automatico', modelo: '' };", "async function paModeloEstado(){"
)
_ENTORNO = """
var _preguntas = [];
var _respuesta = true;
function confirm(t){ _preguntas.push(t); return _respuesta; }
function escHtml(v){ return v == null ? '' : String(v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }
function _paArg(v){ return String(v); }
function paMenuCerrar(){}
var _cajas = {};
var document = { getElementById: function(id){
  return _cajas[id] || (_cajas[id] = { textContent: '', innerHTML: '', title: '', focus: function(){},
    classList: { _c: {}, toggle: function(c, v){ this._c[c] = !!v; } }, setAttribute: function(k, v){ this[k] = v; } }); } };
var _paModeloDato = null, _paModeloVisto = 0;
"""


def _correr(rol: str, guion: str):
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    codigo = (
        f"var window = {{ USER_ROL: {json.dumps(rol)} }};"
        + _ENTORNO
        + _LO_ESCOGIDO
        + _funcion("paModeloHTML")
        + guion
    )
    r = subprocess.run(
        ["node", "-e", codigo], capture_output=True, text=True, timeout=60, encoding="utf-8"
    )
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def _salida(expresion: str) -> str:
    return f"process.stdout.write(JSON.stringify({expresion}));"


_DETALLE = {"cadena": [], "descartados": [], "de_pago": [], "pago_disponible": True}


class TestQuienLaPuedeEscoger:
    def test_el_administrador_si(self):
        r = _correr("SUPER_ADMIN", "paIAEscoger('pago');" + _salida("PA_IA.modo"))
        assert r == "pago"

    @pytest.mark.parametrize("rol", ["AUDITOR", "COORDINADOR", "VIEWER", ""])
    def test_los_demas_no_aunque_llamen_la_funcion(self, rol):
        r = _correr(rol, "paIAEscoger('pago');" + _salida("PA_IA.modo"))
        assert r == "automatico"

    def test_el_boton_dice_lo_escogido(self):
        r = _correr(
            "SUPER_ADMIN",
            "paIAEscoger('pago');"
            + _salida(
                "{txt: _cajas['pa-modelo-txt'].textContent, corto: _cajas['pa-modelo-corto'].textContent,"
                " nombre: _cajas['pa-modelo']['aria-label'], marcado: _cajas['pa-modelo'].classList._c['pa-modelo-fondo']}"
            ),
        )
        assert r["txt"] == "IA de pago" and r["corto"] == "De pago"
        assert r["nombre"] == "Quién redacta la respuesta: IA de pago" and r["marcado"] is True

    def test_al_gestor_el_boton_nunca_le_dice_ia_de_pago(self):
        r = _correr(
            "AUDITOR",
            "PA_IA.modo = 'pago'; paIAReflejar();" + _salida("_cajas['pa-modelo-txt'].textContent"),
        )
        assert r == "Automático"


class TestElMenu:
    def _menu(self, rol: str, estado: dict) -> str:
        return _correr(rol, _salida(f"paModeloHTML({json.dumps(estado)})"))

    def test_al_administrador_le_sale_con_el_costo(self):
        html = self._menu("SUPER_ADMIN", {"estado": "LISTA", "mensaje": "ok", "detalle": _DETALLE})
        assert "<b>IA de pago</b> <em>SOLO ADMINISTRADOR</em>" in html
        assert 'data-pa-accion="ia-modo" data-pa-dato="pago"' in html
        assert "Cuesta entre US$ 0,30 y US$ 1 por glosa" in html
        assert "se pregunta antes de gastar" in html and "Vale para el próximo análisis" in html
        assert "Con texto fijo (extemporánea, ratificada) no usa IA y no cuesta" in html

    def test_dice_para_que_es_con_las_palabras_de_yesid(self):
        """18-11-2026 (PN-44): «solo se debe aplicar el concepto de pago cuando
        sea un caso super complicado o dicifil de analizar y se necesita que vea
        el soporte y saque un buen concepto»."""
        html = self._menu("SUPER_ADMIN", {"estado": "LISTA", "mensaje": "ok", "detalle": _DETALLE})
        boton = html[html.index("<b>Que escriba la IA de pago</b>") :].split("</button>", 1)[0]
        assert (
            "<span>Es para el caso difícil, cuando hace falta que la IA lea el soporte y saque "
            "un buen concepto. La respuesta la escribe Claude. Cuesta" in boton
        )
        # Ya no invita a usarla en cualquier caso.
        assert "aunque el caso no sea complejo" not in html

    def test_sin_la_clave_sale_apagada_y_lo_dice(self):
        sin_clave = {**_DETALLE, "pago_disponible": False}
        html = self._menu("SUPER_ADMIN", {"estado": "LISTA", "mensaje": "ok", "detalle": sin_clave})
        boton = html[html.index("<b>IA de pago</b>") :].split("</button>", 1)[0]
        assert " disabled " in boton
        assert "El motor no tiene la clave de la IA de pago" in boton
        assert "Cuesta" not in boton

    def test_al_gestor_no_le_sale(self):
        """El detalle solo le llega al administrador: sin él no hay opción."""
        html = self._menu("AUDITOR", {"estado": "LISTA", "mensaje": "ok", "detalle": None})
        assert "IA de pago" not in html and "paIAEscoger('pago')" not in html
        assert "Pensar a fondo" in html, "lo de todos sigue saliendo"


class TestElCostoSeDiceAntesDeGastar:
    def test_pregunta_con_la_cifra_y_si_dicen_que_no_no_sigue(self):
        r = _correr(
            "SUPER_ADMIN",
            "paIAEscoger('pago'); _respuesta = false;"
            + _salida("{sigue: paIAConfirmarPago(), preguntas: _preguntas}"),
        )
        assert r["sigue"] is False and len(r["preguntas"]) == 1
        pregunta = r["preguntas"][0]
        assert "lo escribe la IA de pago (Claude)" in pregunta
        assert "Cuesta entre US$ 0,30 y US$ 1 por glosa" in pregunta
        assert "texto fijo" in pregunta and pregunta.rstrip().endswith("¿Seguir?")
        # 18-11-2026 (PN-44): para qué es, y que sin soportes a la vista no se lanza.
        assert (
            "Es para el caso difícil, cuando hace falta que la IA lea el soporte y saque un "
            "buen concepto. Si el motor no alcanza los soportes y usted no adjuntó los PDF, no "
            "se lanza." in pregunta
        )

    def test_dicho_que_si_no_vuelve_a_preguntar_en_el_mismo_envio(self):
        """«Analizar» pregunta y le pasa el trabajo a «Re-analizar»: una sola ventana."""
        r = _correr(
            "SUPER_ADMIN",
            "paIAEscoger('pago');"
            + _salida("{a: paIAConfirmarPago(), b: paIAConfirmarPago(), n: _preguntas.length}"),
        )
        assert r == {"a": True, "b": True, "n": 1}

    def test_sin_ia_de_pago_no_se_pregunta_nada(self):
        r = _correr(
            "SUPER_ADMIN",
            "paIAEscoger('profundo');"
            + _salida("{sigue: paIAConfirmarPago(), n: _preguntas.length}"),
        )
        assert r == {"sigue": True, "n": 0}

    def test_escogerla_otra_vez_vuelve_a_preguntar(self):
        r = _correr(
            "SUPER_ADMIN",
            "paIAEscoger('pago'); paIAConfirmarPago(); paIAEscoger('pago'); paIAConfirmarPago();"
            + _salida("_preguntas.length"),
        )
        assert r == 2

    def test_las_tres_entradas_preguntan_antes_de_mandar(self):
        """La flecha con una glosa abierta, la flecha con una glosa nueva y los
        botones «Re-analizar». En las tres, antes de la petición al motor."""
        analizar = _funcion("analizar")
        abierta = analizar.index("if(!paIAConfirmarPago()) return;")
        assert abierta < analizar.index("return reanalizarConIA(idActivo, true, plataAbierta);")
        nueva = analizar.index("if(!paIAConfirmarPago()){ window._ultimoErrorAnalisis")
        assert nueva < analizar.index("fd.append('modo_ia', PA_IA.modo);")
        assert "hideLoading(); _rehab(); return; }" in analizar[nueva : nueva + 200]
        rehacer = _funcion("reanalizarConIA")
        # 18-11-2026: el pedido al motor lo hace paRehacerPorDetras.
        assert rehacer.index("if(!paIAConfirmarPago()) return;") < rehacer.index(
            "await paRehacerPorDetras(glosaId, cuerpo, _espera)"
        )

    def test_la_respuesta_vale_para_un_solo_envio(self):
        """Si el envío falla y se reintenta, se pregunta otra vez: cada intento
        que puede costar lleva su pregunta."""
        assert "_paPagoConfirmado = false; // la respuesta a la pregunta" in _funcion(
            "reanalizarConIA"
        )
        analizar = _funcion("analizar")
        i = analizar.index("fd.append('modo_ia', PA_IA.modo);")
        assert "_paPagoConfirmado = false;" in analizar[i : i + 80]


class TestValeParaUnSoloAnalisis:
    def test_despues_del_analisis_vuelve_a_automatico(self):
        r = _correr(
            "SUPER_ADMIN",
            "paIAEscoger('pago'); paIAConfirmarPago(); paIAVolverAAutomatico();"
            + _salida(
                "{modo: PA_IA.modo, txt: _cajas['pa-modelo-txt'].textContent, sigue: paIAConfirmarPago(), n: _preguntas.length}"
            ),
        )
        assert r == {"modo": "automatico", "txt": "Automático", "sigue": True, "n": 1}

    def test_viaja_al_motor_en_los_dos_caminos_y_vuelve_al_salir(self):
        analizar = _funcion("analizar")
        assert "if(paIAEsDeUnaVez(PA_IA.modo)) fd.append('modo_ia', PA_IA.modo);" in analizar
        assert "if(_iaFondo && PA_IA.modo === _iaFondo) paIAVolverAAutomatico();" in analizar
        rehacer = _funcion("reanalizarConIA")
        assert "if(_ia && paIAEsDeUnaVez(_ia.modo)) cuerpo.modo_ia = _ia.modo;" in rehacer
        assert (
            "if(cuerpo.modo_ia && _ia.modo === cuerpo.modo_ia) paIAVolverAAutomatico();" in rehacer
        )

    def test_los_dos_modos_de_una_vez(self):
        r = _correr(
            "SUPER_ADMIN",
            _salida("['automatico', 'profundo', 'pago', ''].map(paIAEsDeUnaVez)"),
        )
        assert r == [False, True, True, False]


class TestDondeNoSeUsa:
    """Cada concepto de «Analizar todos» sería un gasto que nadie confirmó."""

    def test_analizar_todos_la_apaga_y_lo_dice(self):
        lote = _trozo("// «Analizar todos» va en Automático", "\n  }\n")
        assert "paIAEsDeUnaVez(PA_IA.modo)" in lote and "paIAVolverAAutomatico();" in lote
        assert "(_eraPago ? '«IA de pago»' : '«Pensar a fondo»') + ' no se usa en el lote" in lote

    def test_en_el_lote_no_viaja(self):
        analizar = _funcion("analizar")
        i = analizar.index("if(!_enLote){")
        assert i < analizar.index("fd.append('modo_ia', PA_IA.modo);")

    def test_la_pregunta_a_los_soportes_tampoco(self):
        pregunta = _funcion("paPreguntarALosSoportes")
        assert "paIAEsDeUnaVez(PA_IA.modo)" in pregunta
        assert (
            "(_eraPagoP ? '«IA de pago»' : '«Pensar a fondo»') + ' es para analizar una glosa"
            in pregunta
        )
