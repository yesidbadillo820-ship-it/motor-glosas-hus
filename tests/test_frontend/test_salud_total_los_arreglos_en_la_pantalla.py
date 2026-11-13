"""«Salud Total» en la pantalla, después de la prueba y error.

13-11-2026 (PN-37). Lo que se vio en la prueba en vivo, y aquí se vigila que no
vuelva:

- la pantalla abre en «Extemporánea», pero el campo de la fecha nacía oculto:
  la primera vista previa siempre salía «sin fecha de recepción»;
- los avisos salían mal armados: «Seleccione un archivo TXT primero error»,
  «Vista previa cargada success», «Archivo descargado success»;
- con una fecha posterior a la de la glosa decía «ingrese la fecha»;
- «Analizar con IA» arrancaba sin avisar lo que cuesta, y al descargar volvía
  a analizarlo todo;
- estaba en clave: «Procesar Glosas», «NumeroRad», «NUMREG», «Cod. Respuesta».

Las funciones de la página se corren de verdad, con Node. No se llama a la IA.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
HTML = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
V2_BASE = (RAIZ / "static" / "v2" / "v2-base.js").read_text(encoding="utf-8")

con_node = pytest.mark.skipif(not shutil.which("node"), reason="node no está instalado")


def _panel() -> str:
    i = HTML.index('<div class="panel" id="p-salud-total">')
    panel = HTML[i : HTML.index("<!-- VALIDADOR ADRES / FURIPS", i)]
    return re.sub(r"<!--.*?-->", "", panel, flags=re.S)


def _codigo() -> str:
    """El código de la pantalla, de corrido."""
    i = HTML.index("function cambiarTipoRespuestaST(){")
    return HTML[i : HTML.index("// ─── ADMIN: RESET DE DATOS", i)]


def _correr(guion: str, tmp_path: Path) -> dict:
    archivo = tmp_path / "guion.js"
    archivo.write_text(guion, encoding="utf-8")
    r = subprocess.run(
        ["node", str(archivo)],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
        encoding="utf-8",
    )
    assert r.returncode == 0, f"La pantalla reventó:\n{r.stderr[-2000:]}"
    return json.loads(r.stdout)


def _sin_etiquetas(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


# Un navegador de mentira, con lo justo para esta pantalla.
_NAVEGADOR = """
function escHtml(v){ if(v===null||v===undefined) return '';
  return String(v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'); }
function fmtNum(n){ return String(n).replace(/\\B(?=(\\d{3})+(?!\\d))/g, '.'); }
function fmtCOP(v){ return '$ ' + fmtNum(Math.round(v || 0)); }
function authH(){ return { Authorization: 'x' }; }
function showLoading(){} function hideLoading(){} function logout(){ salio = true; }
var salio = false;
var toasts = [];
function toast(){ toasts.push(Array.prototype.slice.call(arguments)); }
var preguntas = [];
var ACEPTA = true;
function confirm(t){ preguntas.push(t); return ACEPTA; }
var pedidas = [];
var CONTESTA = {};   // ruta → { ok, status, cuerpo, cabeceras }
async function fetch(url, o){
  var campos = {};
  if(o && o.body && o.body.forEach) o.body.forEach(function(v, k){ campos[k] = (v && v.name) ? ('archivo:' + v.name) : v; });
  pedidas.push({ url: url, campos: campos });
  var c = CONTESTA[url] || { cuerpo: {} };
  return { ok: c.ok !== false, status: c.status || 200,
    json: async function(){ return c.cuerpo; },
    blob: async function(){ return new Blob(['a|b']); },
    headers: { get: function(k){ return (c.cabeceras || {})[k] || null; } } };
}
var ARCHIVO = new File(['contenido de la notificación'], 'NotificacionGLS.txt');
var cajas = {
  'st-tipo-respuesta': { value: 'extemporanea' },
  'st-file': { files: [ARCHIVO] },
  'st-fecha-recepcion': { value: '' },
  'st-field-fecha': { style: {} },
  'st-aviso': { style: {}, innerHTML: '' },
  'st-total': {}, 'st-glosado': {}, 'st-aceptado': {}, 'st-rechazado': {},
  'st-body': { innerHTML: '' },
};
var descargas = [];
var document = {
  getElementById: function(id){ return cajas[id] || null; },
  createElement: function(){ return { click: function(){ descargas.push(this.download); } }; },
  body: { appendChild: function(){}, removeChild: function(){} },
};
function estado(){
  return { pedidas: pedidas, toasts: toasts, preguntas: preguntas, descargas: descargas,
    aviso: cajas['st-aviso'].innerHTML, avisoALaVista: cajas['st-aviso'].style.display,
    borde: cajas['st-aviso'].style.borderColor, tabla: cajas['st-body'].innerHTML,
    cifras: [cajas['st-total'].textContent, cajas['st-glosado'].textContent, cajas['st-aceptado'].textContent, cajas['st-rechazado'].textContent],
    fecha: cajas['st-field-fecha'].style.display };
}
"""


def _guion(cuerpo: str) -> str:
    return (
        _NAVEGADOR
        + _codigo()
        + "\n(async function(){\n"
        + cuerpo
        + "\n  console.log(JSON.stringify(estado()));\n"
        + "})().catch(function(e){ console.error(e && e.stack || e); process.exit(1); });\n"
    )


_GLOSA = {
    "NumeroRad": "990000000000001",
    "NUMREG": "700000001",
    "NombreServicio": "RADIOGRAFIA <b>DE</b> TORAX",
    "ValorGlosaTotalxServ": 93340,
    "Codigo_Respuesta_a_glosas": "RE9502",
    "Observacion_IPS": "ESE HUS RECHAZA LA GLOSA COMO EXTEMPORÁNEA.",
}


def _previa(**cambios) -> dict:
    d = {
        "total_registros": 3,
        "total_glosado": 182340,
        "total_aceptado": 0,
        "total_rechazado": 182340,
        "sin_fecha_recepcion": False,
        "fecha_recepcion_posterior": False,
        "fecha_de_la_glosa": "10/07/2026",
        "observaciones_recortadas": 0,
        "glosas": [_GLOSA],
    }
    d.update(cambios)
    return d


# ─── El panel ──────────────────────────────────────────────────────────────


def test_el_panel_esta_en_claro_y_la_fecha_nace_a_la_vista():
    panel = _panel()
    assert "<h3>Responder glosas <span>Salud Total EPS</span></h3>" in panel
    for en_clave in ("Procesar Glosas", "NumeroRad", "NUMREG", "Cod. Respuesta", "(Auto -"):
        assert en_clave not in panel, en_clave
    assert re.findall(r"<th>([^<]+)</th>", panel) == [
        "Radicado",
        "N.º de registro",
        "Servicio",
        "Valor glosado",
        "Código de respuesta",
        "Observación",
    ]
    assert re.findall(r'<option value="(\w+)">([^<]+)</option>', panel) == [
        ("extemporanea", "Extemporánea, o de fondo si está en términos"),
        ("ratificada", "Ratificada"),
        ("ia", "Analizar con IA"),
    ]
    # La pantalla abre en «Extemporánea», que necesita la fecha.
    assert '<div class="field" id="st-field-fecha">' in panel
    assert "Fecha en que Salud Total recibió la factura" in panel
    assert ">Vista previa</button>" in panel and ">Descargar respuesta</button>" in panel
    assert 'id="st-aviso" role="status"' in panel
    # Lo que cuesta la IA se dice desde el texto de la pantalla.
    assert "Tarda varios minutos y" in _sin_etiquetas(panel)
    assert "gasta cupo de la IA" in _sin_etiquetas(panel)


def test_ningun_aviso_va_con_el_tipo_en_el_lugar_del_texto():
    """`toast(texto, 'error')` pintaba la palabra «error» como mensaje."""
    codigo = _codigo()
    mal_armados = re.findall(r"toast\('[^']*',\s*'(?:error|success|warning|info)'\)", codigo)
    assert not mal_armados, mal_armados
    assert "toast(" in codigo


@con_node
@pytest.mark.parametrize(
    "tipo, se_ve", [("extemporanea", "block"), ("ia", "block"), ("ratificada", "none")]
)
def test_la_fecha_se_pide_cuando_sirve(tmp_path, tipo, se_ve):
    d = _correr(
        _guion(f"cajas['st-tipo-respuesta'].value = {json.dumps(tipo)}; cambiarTipoRespuestaST();"),
        tmp_path,
    )
    assert d["fecha"] == se_ve


# ─── Vista previa ──────────────────────────────────────────────────────────


@con_node
def test_sin_archivo_lo_dice_bien_y_no_le_pide_nada_al_motor(tmp_path):
    """Decía «Seleccione un archivo TXT primero error»."""
    d = _correr(
        _guion(
            "cajas['st-file'].files = []; await previewSaludTotal(); await procesarSaludTotal();"
        ),
        tmp_path,
    )
    assert d["pedidas"] == []
    aviso = [
        "Falta el archivo",
        "Escoja primero el TXT de la notificación de Salud Total.",
        "warning",
    ]
    assert d["toasts"] == [aviso, aviso]


@con_node
def test_la_vista_previa_manda_el_archivo_el_tipo_y_la_fecha(tmp_path):
    guion = (
        f"CONTESTA['/api/salud-total/preview'] = {{ cuerpo: {json.dumps(_previa(glosas=[_GLOSA] * 3))} }};\n"
        "cajas['st-fecha-recepcion'].value = '2026-05-04';\n"
        "await previewSaludTotal();"
    )
    d = _correr(_guion(guion), tmp_path)
    assert d["pedidas"] == [
        {
            "url": "/api/salud-total/preview",
            "campos": {
                "file": "archivo:NotificacionGLS.txt",
                "fecha_recepcion": "2026-05-04",
                "tipo_respuesta": "extemporanea",
            },
        }
    ]
    assert d["cifras"] == ["3", "$ 182.340", "$ 0", "$ 182.340"]
    assert "RADIOGRAFIA &lt;b&gt;DE&lt;/b&gt; TORAX" in d["tabla"], "va como texto"
    assert _sin_etiquetas(d["aviso"]) == (
        "Vista previa lista. Revise las respuestas y oprima «Descargar respuesta»."
    )
    assert d["toasts"] == [
        ["Vista previa lista", "3 renglones. Revíselos antes de descargar.", "success"]
    ]


@con_node
def test_sin_fecha_dice_que_no_se_alego_y_como_alegarla(tmp_path):
    guion = (
        f"CONTESTA['/api/salud-total/preview'] = {{ cuerpo: {json.dumps(_previa(sin_fecha_recepcion=True))} }};\n"
        "await previewSaludTotal();"
    )
    d = _correr(_guion(guion), tmp_path)
    assert "fecha_recepcion" not in d["pedidas"][0]["campos"]
    aviso = _sin_etiquetas(d["aviso"])
    assert aviso.startswith("Sin la fecha de recepción no se alega extemporaneidad.")
    assert "ponga la fecha en que Salud Total recibió la factura" in aviso
    assert d["avisoALaVista"] == "block" and d["borde"] == "#d97706"
    assert d["toasts"][0][0] == "Sin fecha de recepción" and d["toasts"][0][2] == "warning"


@con_node
def test_con_una_fecha_posterior_a_la_glosa_dice_cual_es_la_de_la_glosa(tmp_path):
    """Decía «ingrese la fecha», y la persona ya la había puesto."""
    previa = _previa(sin_fecha_recepcion=True, fecha_recepcion_posterior=True)
    guion = (
        f"CONTESTA['/api/salud-total/preview'] = {{ cuerpo: {json.dumps(previa)} }};\n"
        "cajas['st-fecha-recepcion'].value = '2026-09-01';\n"
        "await previewSaludTotal();"
    )
    d = _correr(_guion(guion), tmp_path)
    aviso = _sin_etiquetas(d["aviso"])
    assert aviso.startswith(
        "La fecha de recepción que puso no sirve para contar el plazo: "
        "es posterior a la fecha de la glosa (10/07/2026)."
    )
    assert "Corrija la fecha" in aviso and "ingrese la fecha" not in aviso
    assert d["toasts"][0][0] == "La fecha no sirve para contar el plazo"


@con_node
def test_dice_cuantas_filas_se_ven_y_si_alguna_respuesta_se_recorto(tmp_path):
    """La tabla muestra 50 y callaba; y el recorte a 500 letras no se avisaba."""
    previa = _previa(total_registros=320, observaciones_recortadas=12)
    guion = (
        f"CONTESTA['/api/salud-total/preview'] = {{ cuerpo: {json.dumps(previa)} }};\n"
        "cajas['st-fecha-recepcion'].value = '2026-05-04';\n"
        "await previewSaludTotal();"
    )
    d = _correr(_guion(guion), tmp_path)
    aviso = _sin_etiquetas(d["aviso"])
    assert "Aquí se ven las primeras 1 de 320. El archivo que se descarga las lleva todas." in aviso
    assert (
        "Ojo: a 12 respuesta(s) se les recortó el final para caber en las 500 letras que "
        "admite Salud Total." in aviso
    )
    assert d["borde"] == "#d97706"


@con_node
def test_si_el_motor_rechaza_el_archivo_se_dice_por_que(tmp_path):
    guion = (
        "CONTESTA['/api/salud-total/preview'] = { ok: false, status: 400, cuerpo: { detail: 'El archivo debe ser .txt' } };\n"
        "await previewSaludTotal();"
    )
    d = _correr(_guion(guion), tmp_path)
    assert _sin_etiquetas(d["aviso"]) == "El archivo debe ser .txt"
    assert d["borde"] == "#dc2626"
    assert d["toasts"] == [
        ["No se pudo armar la vista previa", "El archivo debe ser .txt", "error"]
    ]


@con_node
def test_si_el_motor_falla_sin_explicar_tambien_se_entiende(tmp_path):
    guion = (
        "CONTESTA['/api/salud-total/preview'] = { ok: false, status: 502, cuerpo: {} };\n"
        "await previewSaludTotal();"
    )
    d = _correr(_guion(guion), tmp_path)
    assert _sin_etiquetas(d["aviso"]).startswith(
        "No se pudo armar la vista previa: el motor tuvo un problema por dentro (código 502)."
    )


# ─── Descargar ─────────────────────────────────────────────────────────────


@con_node
def test_descargar_dice_que_bajo_y_cuantos_renglones(tmp_path):
    """Decía «Archivo descargado success»."""
    guion = (
        "CONTESTA['/api/salud-total/procesar'] = { cabeceras: { 'Content-Disposition': 'attachment; filename=\"RTAGLOSA_900006037_13112026_1.txt\"', 'X-Filas': '1250', 'X-Analisis-De-La-Vista-Previa': 'no' } };\n"
        "cajas['st-fecha-recepcion'].value = '2026-05-04';\n"
        "await procesarSaludTotal();"
    )
    d = _correr(_guion(guion), tmp_path)
    assert d["preguntas"] == [], "sin IA no hay nada que preguntar"
    assert d["descargas"] == ["RTAGLOSA_900006037_13112026_1.txt"]
    assert d["pedidas"][0]["campos"] == {
        "file": "archivo:NotificacionGLS.txt",
        "fecha_recepcion": "2026-05-04",
        "tipo_respuesta": "extemporanea",
    }
    assert d["toasts"] == [
        ["Archivo descargado", "RTAGLOSA_900006037_13112026_1.txt · 1.250 renglones", "success"]
    ]
    aviso = _sin_etiquetas(d["aviso"])
    assert aviso == (
        "Se descargó RTAGLOSA_900006037_13112026_1.txt , con 1.250 renglones. "
        "Es el archivo que se carga en el portal de Salud Total."
    )


@con_node
def test_si_no_se_pudo_armar_el_archivo_no_descarga_nada(tmp_path):
    guion = (
        "CONTESTA['/api/salud-total/procesar'] = { ok: false, status: 400, cuerpo: { detail: 'No se encontraron glosas en el archivo.' } };\n"
        "await procesarSaludTotal();"
    )
    d = _correr(_guion(guion), tmp_path)
    assert d["descargas"] == []
    assert d["toasts"] == [["No se descargó", "No se encontraron glosas en el archivo.", "error"]]


@con_node
def test_con_ratificada_no_se_manda_la_fecha(tmp_path):
    guion = (
        "CONTESTA['/api/salud-total/procesar'] = { cabeceras: {} };\n"
        "cajas['st-tipo-respuesta'].value = 'ratificada'; cajas['st-fecha-recepcion'].value = '2026-05-04';\n"
        "await procesarSaludTotal();"
    )
    d = _correr(_guion(guion), tmp_path)
    assert d["pedidas"][0]["campos"] == {
        "file": "archivo:NotificacionGLS.txt",
        "tipo_respuesta": "ratificada",
    }


# ─── Analizar con IA: se avisa lo que cuesta, y no se paga dos veces ───────

_IA = {
    "total": 44,
    "analizadas_con_ia": 41,
    "por_plantilla": 3,
    "total_glosado": 5000000,
    "total_aceptado": 0,
    "glosas": [dict(_GLOSA, AnalizadaPorIA=True), dict(_GLOSA, AnalizadaPorIA=False)],
}


@con_node
def test_antes_de_usar_la_ia_pregunta_y_si_se_dice_que_no_no_gasta(tmp_path):
    """Arrancaba sin avisar: 44 glosas son varios minutos y cupo de la IA."""
    guion = "cajas['st-tipo-respuesta'].value = 'ia'; ACEPTA = false;\nawait previewSaludTotal();"
    d = _correr(_guion(guion), tmp_path)
    (pregunta,) = d["preguntas"]
    assert pregunta.startswith("¿Analizar con IA cada glosa de este archivo?")
    assert "Tarda varios minutos y gasta cupo de la IA." in pregunta
    assert "«Descargar respuesta» baja eso mismo, sin volver a analizar." in pregunta
    assert d["pedidas"] == [] and d["toasts"] == []


@con_node
def test_despues_de_la_vista_previa_con_ia_descargar_no_vuelve_a_preguntar(tmp_path):
    """«Descargar» volvía a pasar todo por la IA."""
    guion = (
        f"CONTESTA['/api/salud-total/analizar-ia'] = {{ cuerpo: {json.dumps(_IA)} }};\n"
        "CONTESTA['/api/salud-total/procesar'] = { cabeceras: { 'Content-Disposition': 'attachment; filename=\"RTAGLOSA.txt\"', 'X-Filas': '44', 'X-Analisis-De-La-Vista-Previa': 'si' } };\n"
        "cajas['st-tipo-respuesta'].value = 'ia'; cajas['st-fecha-recepcion'].value = '2026-07-01';\n"
        "await previewSaludTotal();\n"
        "var trasLaVista = { aviso: cajas['st-aviso'].innerHTML, cifras: [cajas['st-total'].textContent, cajas['st-glosado'].textContent], preguntas: preguntas.length, tabla: cajas['st-body'].innerHTML };\n"
        "await procesarSaludTotal();\n"
        "cajas.trasLaVista = trasLaVista;"
    )
    d = _correr(
        _guion(guion).replace(
            "console.log(JSON.stringify(estado()));",
            "var e = estado(); e.trasLaVista = cajas.trasLaVista; console.log(JSON.stringify(e));",
        ),
        tmp_path,
    )
    vista = d["trasLaVista"]
    assert vista["preguntas"] == 1 and vista["cifras"] == ["44", "$ 5.000.000"]
    assert _sin_etiquetas(vista["aviso"]).startswith(
        "41 de 44 las respondió la IA. Las otras 3 salieron con la respuesta de plantilla"
    )
    assert ">IA</span>" in vista["tabla"] and ">PLANTILLA</span>" in vista["tabla"]
    # Al descargar eso mismo: ni pregunta ni análisis nuevo.
    assert len(d["preguntas"]) == 1, "descargar lo ya analizado no vuelve a preguntar"
    assert [p["url"] for p in d["pedidas"]] == [
        "/api/salud-total/analizar-ia",
        "/api/salud-total/procesar",
    ]
    assert d["pedidas"][1]["campos"]["tipo_respuesta"] == "ia"
    assert "Lleva el mismo análisis que se vio en la vista previa." in _sin_etiquetas(d["aviso"])


@con_node
def test_descargar_con_ia_sin_haber_visto_la_vista_previa_avisa_lo_que_cuesta(tmp_path):
    guion = "cajas['st-tipo-respuesta'].value = 'ia'; ACEPTA = false;\nawait procesarSaludTotal();"
    d = _correr(_guion(guion), tmp_path)
    (pregunta,) = d["preguntas"]
    assert pregunta.startswith("Todavía no ha visto la vista previa de este archivo.")
    assert "tarda varios minutos y gasta cupo de la IA" in pregunta
    assert d["pedidas"] == [] and d["descargas"] == []


@con_node
def test_si_cambia_la_fecha_despues_del_analisis_vuelve_a_avisar(tmp_path):
    """Con otra fecha el motor analiza de nuevo: no es lo que se vio."""
    guion = (
        f"CONTESTA['/api/salud-total/analizar-ia'] = {{ cuerpo: {json.dumps(_IA)} }};\n"
        "cajas['st-tipo-respuesta'].value = 'ia'; cajas['st-fecha-recepcion'].value = '2026-07-01';\n"
        "await previewSaludTotal();\n"
        "cajas['st-fecha-recepcion'].value = '2026-05-04'; ACEPTA = false;\n"
        "await procesarSaludTotal();"
    )
    d = _correr(_guion(guion), tmp_path)
    assert len(d["preguntas"]) == 2
    assert d["preguntas"][1].startswith("Todavía no ha visto la vista previa de este archivo.")
    assert [p["url"] for p in d["pedidas"]] == ["/api/salud-total/analizar-ia"]


@con_node
def test_si_la_ia_falla_se_dice_y_queda_en_la_tabla(tmp_path):
    guion = (
        "CONTESTA['/api/salud-total/analizar-ia'] = { ok: false, status: 504, cuerpo: {} };\n"
        "cajas['st-tipo-respuesta'].value = 'ia';\n"
        "await previewSaludTotal();"
    )
    d = _correr(_guion(guion), tmp_path)
    assert "el motor tardó más de lo que aguanta la conexión" in _sin_etiquetas(d["tabla"])
    assert d["toasts"][0][0] == "No se pudo analizar" and d["toasts"][0][2] == "error"


# ─── Quién la ve ───────────────────────────────────────────────────────────


def test_a_consulta_ya_no_le_sale_en_el_menu():
    """El motor no le deja ni la vista previa: cada botón le decía que no."""
    menu = V2_BASE[V2_BASE.index("var MENU = [") :]
    menu = menu[: menu.index("];")]
    assert (
        "{ id: 'salud-total', g: 'prueba', t: 'Salud Total', ico: 'corazon', gestor: true, sinConsulta: true }"
        in menu
    )
