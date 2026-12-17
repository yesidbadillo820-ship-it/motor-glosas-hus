"""Contratos y Tarifas son una sola pantalla, anclada al share (MG-13, 26-10-2026).

Yesid: «ASI EVITAMOS TENER ESAS DOS OPCIONES POR SEPARADO». El menú tiene un
solo botón, la carga manual de tarifas vive dentro de la misma pantalla y los
enlaces viejos a «tarifas» llevan a ella. Arriba, la sección del share: lo que
el motor propone y lo que coordinación confirma.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path

import pytest

HTML = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(encoding="utf-8")


def _funcion(nombre: str) -> str:
    i = HTML.index(f"function {nombre}(")
    return HTML[i : HTML.index("\n}\n", i) + 3]


def test_el_menu_tiene_un_solo_boton():
    assert "sidebarTab(this,'tarifas')" not in HTML
    assert '<span class="sn-item-label">Contratos y tarifas</span>' in HTML


def test_tarifas_vive_dentro_de_la_pantalla_de_contratos():
    class Pila(HTMLParser):
        def __init__(self):
            super().__init__()
            self.pila: list[tuple[str | None, str]] = []
            self.padres_de_tarifas: list[str | None] = []
            self.padre_directo = ""

        def handle_starttag(self, tag, attrs):
            if tag != "div":
                return
            a = dict(attrs)
            if a.get("id") == "p-tarifas":
                self.padres_de_tarifas = [i for i, _ in self.pila]
                self.padre_directo = self.pila[-1][1]
                assert "panel" not in (a.get("class") or "").split()
            self.pila.append((a.get("id"), a.get("class") or ""))

        def handle_endtag(self, tag):
            if tag == "div" and self.pila:
                self.pila.pop()

    p = Pila()
    p.feed(HTML)
    assert "p-contratos" in p.padres_de_tarifas
    # Dentro del área que se desplaza, no al lado: afuera le quitaba todo el
    # alto a la sección del share (quedó en 42 px en la revisión visual).
    assert p.padre_directo == "contratos-area"
    # Y la sección del share está en la misma pantalla.
    i = HTML.index('id="p-contratos"')
    assert i < HTML.index('id="ctr-share"') < HTML.index('id="p-tarifas"')


def test_los_enlaces_viejos_a_tarifas_llevan_a_la_pantalla_unica():
    cuerpo = _funcion("tab")
    assert "if(aTarifas) id = 'contratos';" in cuerpo
    assert "shareCargar(false); cargarTarifas();" in cuerpo


def _render(datos: dict, rol: str = "COORDINADOR") -> str:
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    i = HTML.index("// ─── Contratos y tarifas del share (MG-13")
    j = HTML.index("async function shareConfirmar(", i)
    guion = (
        f"var USER_ROL = {json.dumps(rol)};"
        "var _cajas = {};"
        "document = {getElementById: function(id){ return _cajas[id] = _cajas[id] || "
        "{className:'', textContent:'', innerHTML:''}; }};"
        + _funcion("escHtml")
        + HTML[i:j]
        + f"SHARE = {json.dumps(datos)}; shareRender();"
        "var _av = _cajas['ctr-share-aviso'];"
        "console.log(JSON.stringify({estado: _cajas['ctr-share-estado'].textContent,"
        " clase: _cajas['ctr-share-estado'].className,"
        " aviso: _av.hidden ? null : _av.textContent,"
        " lista: _cajas['ctr-share-lista'].innerHTML}));"
    )
    r = subprocess.run(["node", "-e", guion], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def _doc(ruta, tipo, ext, anio=2026, anterior=False):
    return {
        "pagador": "COOSALUD",
        "ruta_relativa": ruta,
        "nombre": ruta.split("\\")[-1],
        "extension": ext,
        "tipo": tipo,
        "anio": anio,
        "kb": 1,
        "modificado": "2026-03-12",
        "vigencia_anterior": anterior,
    }


RARO = "COOSALUD\\2025\\TARIFAS 'ESE' <HUS> 2025.xlsx"


def _datos_coosalud() -> dict:
    return {
        "accesible": True,
        "leido_en": "2026-10-26 12:00",
        "pagadores": [
            {
                "pagador": "COOSALUD",
                "documentos": [
                    _doc("COOSALUD\\JEFE VIANNY\\ESE HUS - 68001C00060340-24.pdf", "otro", ".pdf"),
                    _doc(RARO, "tarifario", ".xlsx", 2025),
                    _doc(
                        "CONTRATOS VIGENCIA ANTERIOR\\COOSALUD\\C 2019.pdf",
                        "contrato",
                        ".pdf",
                        2019,
                        True,
                    ),
                ],  # fmt: skip
                "propuesta": {
                    "contratos": ["COOSALUD\\JEFE VIANNY\\ESE HUS - 68001C00060340-24.pdf"],
                    "tarifario": RARO,
                    "otrosies": [],
                },
                "confirmados": [
                    {
                        "id": 7,
                        "rol": "contrato",
                        "ruta_relativa": "COOSALUD\\JEFE VIANNY\\ESE HUS - 68001C00060340-24.pdf",
                        "nombre": "ESE HUS - 68001C00060340-24.pdf",
                        "confirmado_por": "coord@hus.gov.co",
                    }
                ],
            }
        ],
    }


def test_la_seccion_del_share_propone_confirma_y_no_se_rompe_con_nombres_raros():
    r = _render(_datos_coosalud())
    assert r["estado"].startswith("1 EPS en el share · 0 sin contrato confirmado")
    lista = r["lista"]
    assert "✔ confirmado por coord@hus.gov.co" in lista and "shareQuitar(7)" in lista
    assert "Tarifario (propuesto)" in lista
    # Los botones llevan índices, no rutas: un nombre con comillas no rompe nada.
    assert "shareConfirmar(0,1,'tarifario')" in lista
    assert "&lt;HUS&gt;" in lista and "<HUS>" not in lista
    assert "1 de vigencias anteriores" in lista


def test_el_auditor_ve_la_seccion_pero_no_le_ofrece_botones_que_no_puede_usar():
    # Confirmar y quitar son de coordinación o administración (el servidor
    # contesta 403 a los demás): al auditor no se le pone un botón que falla.
    r = _render(_datos_coosalud(), rol="AUDITOR")
    lista = r["lista"]
    assert "Tarifario (propuesto)" in lista and "✔ confirmado por coord@hus.gov.co" in lista
    assert "shareConfirmar(" not in lista and "shareQuitar(" not in lista
    assert "lo confirma coordinación" in lista


def test_sin_acceso_al_share_lo_dice():
    r = _render({"accesible": False, "aviso": "El motor no alcanza la carpeta.", "pagadores": []})
    assert r["estado"] == "El motor no alcanza la carpeta."
    assert r["lista"] == ""


# ─── Revisión en contra del 26-10 ────────────────────────────────────────────


def _node(guion: str):
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    r = subprocess.run(["node", "-e", guion], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_el_buscador_y_el_enlace_directo_a_tarifas_llevan_a_la_pantalla_unica():
    """«Ir a: Tarifas» en Ctrl+K y /#tarifas buscaban un botón que ya no
    existe y decían «Panel no disponible»."""
    i = HTML.index("var PANEL_ALIAS")
    j = HTML.index("function sidebarTab(", i)
    # 16-12-2026: el botón del menú se busca por su pantalla con snBotonDe (la
    # CSP, #1538), que lee el onclick o el data-pa-dato de cada .sn-item.
    r = _node(
        "var hechos = [], hay = true;"
        "function boton(p){ return {pantalla: p,"
        " getAttribute: function(n){ return n === 'onclick' ? \"sidebarTab(this,'\" + p + \"')\" : null; },"
        " click: function(){ hechos.push('click:' + p); }}; }"
        "var document = {querySelectorAll: function(q){"
        " return hay && q === '.sn-item' ? [boton('contratos'), boton('historial')] : []; }};"
        "function sidebarTab(b, id){ hechos.push('sidebarTab:' + b.pantalla + '>' + id); }"
        + HTML[i:j]
        + "var a = irAPanel('tarifas'), b = irAPanel('historial'); hay = false;"
        "var c = irAPanel('no-existe');"
        "console.log(JSON.stringify({hechos: hechos, r: [a, b, c]}));"
    )
    # «Ir a: Tarifas» abre el botón de Contratos con la pestaña de Tarifas.
    assert r["hechos"] == ["sidebarTab:contratos>tarifas", "click:historial"]
    assert r["r"] == [True, True, False]
    # Y todos los caminos pasan por ahí.
    assert "if(irAPanel(paneles[k])) cerrarSpotlight();" in HTML
    assert "if(h) setTimeout(function(){ irAPanel(h); }, 50);" in HTML
    assert "irAPanel('contratos');" in _funcion("accionSpotContrato")
    assert "textContent.trim() === 'Contratos'" not in HTML


def test_la_tecla_r_recarga_la_pantalla_unida():
    assert "'p-contratos': 'contratosYTarifasRecargar'" in HTML
    assert "'p-tarifas': 'cargarTarifas'" not in HTML
    cuerpo = _funcion("contratosYTarifasRecargar")
    assert "shareCargar(false);" in cuerpo and "cargarTarifas();" in cuerpo


def test_ningun_texto_manda_a_una_pantalla_tarifas_que_ya_no_existe():
    guia = (Path(__file__).resolve().parents[2] / "docs" / "CAPACITACION_GESTORES.md").read_text(
        encoding="utf-8"
    )
    assert "pantalla <b>Tarifas</b>" not in HTML and "pestaña Tarifas" not in HTML
    assert "sidebar → Tarifas)" not in guia


def test_mientras_el_motor_lee_el_share_lo_dice_sin_marcarlo_como_error():
    r = _render(
        {
            "accesible": False,
            "leyendo": True,
            "aviso": "El motor está leyendo el share y el servidor todavía no termina.",
            "pagadores": [],
        }
    )
    assert r["estado"].startswith("El motor está leyendo el share")
    assert "error" not in r["clase"]


def test_lo_que_no_se_pudo_leer_y_el_origen_de_la_propuesta_se_ven():
    datos = _datos_coosalud()
    datos["aviso"] = "3 carpeta(s) o archivo(s) del share no se pudo leer."
    datos["pagadores"][0]["propuesta"]["origen"] = "malla_no_vigente"
    r = _render(datos)
    assert r["aviso"] == "⚠ 3 carpeta(s) o archivo(s) del share no se pudo leer."
    assert "no rige hoy" in r["lista"]
    datos.pop("aviso")
    datos["pagadores"][0]["propuesta"]["origen"] = "malla_vigente"
    r = _render(datos)
    assert r["aviso"] is None and "ctr-share-nota" not in r["lista"]


def test_confirmar_y_quitar_no_aceptan_doble_clic():
    for nombre in ("shareConfirmar", "shareQuitar"):
        i = HTML.index(f"async function {nombre}(")
        cuerpo = HTML[i : HTML.index("\n}\n", i)]
        assert "SHARE_GUARDANDO" in cuerpo and "_shareBotones(true);" in cuerpo
        assert "finally{ SHARE_GUARDANDO = false; _shareBotones(false); }" in cuerpo


# ─── Segunda ronda en contra (revisor de pantalla) ───────────────────────────

_SELECT_FALSO = r"""
function Sel(){ this._html = ''; this.options = []; this._v = ''; }
Object.defineProperty(Sel.prototype, 'innerHTML', {
  get: function(){ return this._html; },
  set: function(h){
    this._html = h;
    this.options = Array.from(h.matchAll(/<option value="([^"]*)"/g)).map(function(m){ return {value: m[1]}; });
    // Como el navegador: al rehacer las opciones, queda escogida la primera.
    this._v = this.options.length ? this.options[0].value : '';
  }
});
Object.defineProperty(Sel.prototype, 'value', {
  get: function(){ return this._v; },
  set: function(v){ if(this.options.some(function(o){ return o.value === v; })) this._v = v; }
});
"""


def test_recargar_contratos_no_le_borra_la_eps_a_la_glosa_de_analizar():
    """La tecla R en «Contratos y tarifas» (y guardar los metadatos de un
    contrato) rehacían el desplegable de EPS de Analizar y el filtro de
    Historial: la glosa se iba con «OTRA / SIN DEFINIR» sin que nadie lo viera."""
    r = _node(
        _SELECT_FALSO + "var window = {}; var cajas = {'eps-sel': new Sel(), 'h-eps': new Sel(),"
        " 'contratos-grid': {innerHTML: ''}, 'n-contratos': {textContent: ''}};"
        "var document = {getElementById: function(id){ return cajas[id]; }};"
        "function authH(){ return {}; } function avisarNoCargo(){}"
        "function fetch(url){ return Promise.resolve({ok: true, json: function(){"
        " return Promise.resolve(url.indexOf('eps-seleccionables') >= 0 ? ['SURA', 'COMFENALCO']"
        " : [{eps: 'COOSALUD', detalles: ''}, {eps: 'FAMISANAR', detalles: ''}]); }}); }"
        + _funcion("escHtml")
        # P-116 (27-10-2026): las opciones muestran el nombre completo del Dispensario.
        + _funcion("etiquetaEntidad")
        + HTML[HTML.index("async function loadContratos(){") :].split("\n}\n", 1)[0]
        + "\n}\n"
        "(async function(){"
        " await loadContratos();"
        " cajas['eps-sel'].value = 'COMFENALCO'; cajas['h-eps'].value = 'FAMISANAR';"
        " await loadContratos();"
        " console.log(JSON.stringify([cajas['eps-sel'].value, cajas['h-eps'].value]));"
        "})();"
    )
    assert r == ["COMFENALCO", "FAMISANAR"]


def test_mientras_lee_la_tarjeta_no_se_repinta_ni_cierra_la_lista_abierta():
    """Cada reintento rehacía la lista: se cerraba el «Ver los N documento(s)»
    que el coordinador tenía abierto, y un clic podía caer en otra EPS."""
    cuerpo = _funcion("shareCargar")
    assert "shareRender(mismo);" in cuerpo
    assert "SHARE.leido_en === d.leido_en" in cuerpo
    r = _render(_datos_coosalud())
    assert '<details data-pagador="COOSALUD">' in r["lista"]
    i = HTML.index("// ─── Contratos y tarifas del share (MG-13")
    j = HTML.index("async function shareConfirmar(", i)
    salida = _node(
        "var _cajas = {};"
        "var document = {getElementById: function(id){ return _cajas[id] = _cajas[id] || "
        "{className:'', textContent:'', innerHTML:''}; }};"
        "var USER_ROL = 'COORDINADOR';"
        + _funcion("escHtml")
        + HTML[i:j]
        + f"SHARE = {json.dumps(_datos_coosalud())}; shareRender();"
        "var antes = _cajas['ctr-share-lista'].innerHTML;"
        "SHARE.pagadores[0].documentos.pop(); SHARE.leyendo = true; SHARE.aviso = 'leyendo';"
        "shareRender(true);"
        "console.log(JSON.stringify({igual: _cajas['ctr-share-lista'].innerHTML === antes,"
        " aviso: _cajas['ctr-share-aviso'].textContent}));"
    )
    assert salida == {"igual": True, "aviso": "⚠ leyendo"}


def test_al_llegar_al_tope_de_reintentos_lo_dice():
    cuerpo = _funcion("shareCargar")
    assert "sigue sin contestar" in cuerpo and "Volver a leer el share" in cuerpo
