"""«Diagnóstico» en la pantalla, después de la prueba y error.

13-11-2026 (PN-37). Lo que se vio en la prueba en vivo, y aquí se vigila que
no vuelva:

- en modo oscuro casi no se leía: tarjetas blancas o pasteles con la letra
  clara. La causa era de toda la página de siempre (`--grad-card` sin valor
  para el oscuro), y «Contratos y tarifas» tenía el mismo mal;
- «Reindexar soportes» arrancaba sin preguntar y contestaba «Reindex OK» con
  las cifras de antes, cuando apenas había arrancado;
- «Estado de IAs» mostraba «API key: undefined…»;
- estaba en clave: «Health en vivo», «Estado global: ERROR», «Billing forense
  IA», «calls», «Top 10», «User», «Ping en vivo», «fallback», «Rate limit»;
- con la dirección directa le decía a todos «Pídale a coordinación el
  permiso», también a coordinación y en una pantalla que es de administración.

Las funciones de la página se corren de verdad, con Node.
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
EMBEBIDAS = (RAIZ / "static" / "v2" / "v2-embebidas.js").read_text(encoding="utf-8")

con_node = pytest.mark.skipif(not shutil.which("node"), reason="node no está instalado")


def _funcion(nombre: str, texto: str = HTML) -> str:
    m = re.search(r"(?:async )?function " + re.escape(nombre) + r"\s*\([^)]*\)\s*\{", texto)
    assert m, f"no está la función {nombre}"
    return texto[m.start() : texto.index("\n}\n", m.end()) + 3]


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


def _panel() -> str:
    i = HTML.index('<div class="panel" id="p-diagnostico">')
    return HTML[i : HTML.index('<div class="panel" id="p-importacion-masiva">', i)]


_COMUN = """
function escHtml(v){ if(v===null||v===undefined) return '';
  return String(v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'); }
function fmtNum(n){ return String(n).replace(/\\B(?=(\\d{3})+(?!\\d))/g, '.'); }
function fmtFecha(t){ return 'el ' + String(t).slice(0, 16); }
function authH(){ return { Authorization: 'x' }; }
var USER_ROL = 'SUPER_ADMIN';
var toasts = [];
function toast(a, b, c){ toasts.push([a, b, c]); }
var pedidas = [];
var CONTESTA = {};   // ruta (sin «?») → { ok, status, cuerpo }
async function fetch(url, o){
  pedidas.push({ url: url, metodo: (o && o.method) || 'GET' });
  var c = CONTESTA[url.split('?')[0]] || { ok: true, status: 200, cuerpo: {} };
  return { ok: c.ok !== false, status: c.status || 200, json: async function(){ return c.cuerpo; } };
}
var cajas = {};
var document = { getElementById: function(id){ return cajas[id] || (cajas[id] = { innerHTML: '', style: {}, disabled: false, textContent: '' }); } };
var preguntas = [];
var ACEPTA = true;
function confirm(t){ preguntas.push(t); return ACEPTA; }
var esperas = [];
function setTimeout(fn, ms){ esperas.push(ms); }
function clearTimeout(){}
var window = {};
"""

_DIAGNOSTICO = {
    "estado_global": "warning",
    "version": "5.5.0",
    "generado_en": "2026-11-13T15:05:00+00:00",
    "secciones": {
        "motor": {"estado": "ok", "mensaje": "Un solo motor atendiendo", "data": {"pid": 1}},
        "version": {"estado": "ok", "mensaje": "Motor 5.5.0", "data": {}},
        "configuracion": {"estado": "ok", "mensaje": "Configuración leída", "data": {}},
        "base_de_datos": {"estado": "ok", "mensaje": "Conectada", "data": {}},
        "soportes_indexer": {"estado": "ok", "mensaje": "6 facturas", "data": {}},
        "anthropic": {"estado": "error", "mensaje": "Falta la clave <b>", "data": {}},
        "groq": {"estado": "ok", "mensaje": "La clave está configurada", "data": {}},
        "gemini": {"estado": "warning", "mensaje": "Gemini no tiene crédito", "data": {}},
        "lotes_importacion": {"estado": "ok", "mensaje": "0 importaciones", "data": {}},
        "clausulas_contratos": {"estado": "ok", "mensaje": "29 cláusulas", "data": {}},
        "volumen_fly": {"estado": "ok", "mensaje": "El motor llega", "data": {}},
    },
}


def _cargar_diagnostico(contesta: dict) -> str:
    return (
        _COMUN
        + _funcion("_expPorQueNo")
        + _funcion("diagMostrarLoDeAdministracion")
        + _funcion("cargarDiagnostico")
        + f"CONTESTA['/admin/diagnostico'] = {json.dumps(contesta)};\n"
        + "(async function(){\n"
        + "  await cargarDiagnostico();\n"
        + "  console.log(JSON.stringify({ resumen: cajas['diag-resumen'].innerHTML, secciones: cajas['diag-secciones'].innerHTML }));\n"
        + "})();\n"
    )


# ─── La pantalla principal ─────────────────────────────────────────────────


def test_la_cabeza_del_panel_esta_en_claro_y_no_se_quito_ningun_boton():
    panel = _panel()
    assert "Health en vivo" not in panel and "Billing forense" not in panel
    assert "Cómo está cada pieza del motor, en vivo." in panel
    botones = re.findall(r'<button class="btn-sm" onclick="([a-zA-Z]+)\(', panel)
    assert botones == [
        "cargarDiagnostico",
        "diagReindexarSoportes",
        "cargarBillingForense",
        "cargarIAStatus",
        "cargarLentitud",
        "cargarUsoPantallas",
        "probarCorreo",
        "verCorreosRecientes",
    ]
    assert ">Gasto de la IA</button>" in panel


@con_node
def test_el_resumen_dice_como_esta_el_motor_en_claro(tmp_path):
    """Decía «Estado global: WARNING»."""
    d = _correr(_cargar_diagnostico({"cuerpo": _DIAGNOSTICO}), tmp_path)
    resumen = _sin_etiquetas(d["resumen"])
    assert resumen == (
        "⚠️ Funciona, pero hay avisos 9 bien · 1 con aviso · 1 en rojo "
        "Versión 5.5.0 · revisado el 2026-11-13T15:05"
    )
    assert "WARNING" not in d["resumen"] and "Estado global" not in d["resumen"]


@con_node
@pytest.mark.parametrize(
    "estado, dice",
    [("ok", "Todo está bien"), ("error", "Hay algo caído o sin configurar")],
)
def test_el_resumen_con_todo_bien_y_con_algo_caido(tmp_path, estado, dice):
    cuerpo = dict(_DIAGNOSTICO, estado_global=estado)
    d = _correr(_cargar_diagnostico({"cuerpo": cuerpo}), tmp_path)
    assert dice in _sin_etiquetas(d["resumen"])


@con_node
def test_cada_tarjeta_lleva_su_nombre_y_se_lee_en_claro_y_en_oscuro(tmp_path):
    d = _correr(_cargar_diagnostico({"cuerpo": _DIAGNOSTICO}), tmp_path)
    texto = _sin_etiquetas(d["secciones"])
    for nombre in (
        "Motor (quién está atendiendo)",
        "Versión",
        "Archivo de configuración",
        "Base de datos",
        "Índice de soportes",
        "Anthropic (Claude)",
        "Gemini (lee PDF escaneados)",
        "Importaciones por lotes",
        "Cláusulas de los contratos",
        "Carpeta de los soportes",
    ):
        assert nombre in texto, nombre
    for viejo in ("Soportes Indexer", "Volumen de Datos", "Lotes Importación", "Configuracion"):
        assert viejo not in texto, viejo
    # Ningún fondo fijo: eran pasteles y blancos, y en oscuro la letra clara no se leía.
    todo = d["resumen"] + d["secciones"]
    for fijo in ("#fff", "#f0fdf4", "#fefce8", "#fef2f2"):
        assert fijo not in todo, fijo
    assert "background:var(--bg-card)" in d["resumen"]
    assert "rgba(22,163,74,.10)" in d["secciones"] and "rgba(220,38,38,.10)" in d["secciones"]
    # Lo que escribe el motor va como texto.
    assert "Falta la clave &lt;b&gt;" in d["secciones"]


@con_node
def test_a_quien_no_es_de_administracion_se_le_dice_asi(tmp_path):
    """Decía «Solo SUPER_ADMIN/COORDINADOR puede ver este panel»."""
    d = _correr(_cargar_diagnostico({"ok": False, "status": 403, "cuerpo": {}}), tmp_path)
    assert _sin_etiquetas(d["resumen"]) == "Esta pantalla es solo de administración."
    assert d["secciones"] == ""


@con_node
def test_si_el_motor_falla_se_explica(tmp_path):
    """Decía «El servidor respondió con error 500»."""
    d = _correr(_cargar_diagnostico({"ok": False, "status": 500, "cuerpo": {}}), tmp_path)
    texto = _sin_etiquetas(d["resumen"])
    assert texto.startswith("No se pudo revisar el motor: el motor tuvo un problema por dentro")


# ─── Reindexar soportes ────────────────────────────────────────────────────


def _reindexar(acepta: bool, contesta: dict) -> str:
    return (
        _COMUN
        + "function quePasoConElPedido(e, estado, detalle){ return detalle || ('código ' + estado); }\n"
        + "var cargas = { diag: 0, sop: 0 };\n"
        + "async function cargarSoportesEstado(){ cargas.sop++; }\n"
        + _funcion("reindexarSoportes")
        + _funcion("diagReindexarSoportes")
        + "async function cargarDiagnostico(){ cargas.diag++; }\n"
        + f"ACEPTA = {json.dumps(acepta)};\n"
        + f"CONTESTA['/soportes-auto/reindex'] = {json.dumps(contesta)};\n"
        + "(async function(){\n"
        + "  await diagReindexarSoportes();\n"
        + "  console.log(JSON.stringify({ preguntas: preguntas, pedidas: pedidas, toasts: toasts, esperas: esperas, cargas: cargas }));\n"
        + "})();\n"
    )


@con_node
def test_reindexar_pregunta_antes_y_si_se_dice_que_no_no_hace_nada(tmp_path):
    """Arrancaba sin preguntar: en el PC son más de un millón de archivos."""
    d = _correr(_reindexar(False, {"cuerpo": {}}), tmp_path)
    (pregunta,) = d["preguntas"]
    assert pregunta.startswith("¿Volver a armar el índice de soportes?")
    assert "Puede tardar varios minutos" in pregunta
    assert d["pedidas"] == [] and d["toasts"] == []


@con_node
def test_reindexar_dice_que_arranco_y_donde_se_ve_el_avance(tmp_path):
    """Contestaba «Reindex OK · 6 facturas, 31 archivos»: las cifras de antes."""
    cuerpo = {"arrancado": True, "facturas_indexadas": 6, "archivos_indexados": 31}
    d = _correr(_reindexar(True, {"cuerpo": cuerpo}), tmp_path)
    assert d["pedidas"] == [{"url": "/soportes-auto/reindex", "metodo": "POST"}]
    assert d["toasts"] == [
        [
            "Armando el índice",
            "El avance sale en la tarjeta «Índice de soportes»: toque «Actualizar» para verlo.",
            "success",
        ]
    ]
    assert "Reindex OK" not in json.dumps(d["toasts"])
    assert d["esperas"] == [800], "vuelve a leer el diagnóstico, no la pantalla de Soportes"
    assert d["cargas"]["sop"] == 0


@con_node
def test_reindexar_avisa_si_ya_se_estaba_armando(tmp_path):
    d = _correr(_reindexar(True, {"cuerpo": {"arrancado": False}}), tmp_path)
    assert d["toasts"] == [
        ["Ya se está armando", "El motor ya estaba recorriendo el servidor.", "warning"]
    ]


@con_node
def test_el_boton_de_soportes_sigue_igual(tmp_path):
    """Los dos botones usan la misma función: el de «Soportes» no cambia."""
    guion = (
        _COMUN
        + "function quePasoConElPedido(e, estado, detalle){ return detalle || ('código ' + estado); }\n"
        + "var cargas = { diag: 0, sop: 0 };\n"
        + "async function cargarSoportesEstado(){ cargas.sop++; }\n"
        + "async function cargarDiagnostico(){ cargas.diag++; }\n"
        + _funcion("reindexarSoportes")
        + "CONTESTA['/soportes-auto/reindex'] = { cuerpo: { arrancado: true } };\n"
        + "(async function(){\n"
        + "  await reindexarSoportes();\n"
        + "  console.log(JSON.stringify({ toasts: toasts, esperas: esperas, cargas: cargas }));\n"
        + "})();\n"
    )
    d = _correr(guion, tmp_path)
    assert d["toasts"] == [
        ["Armando el índice", "El avance se ve arriba; la pantalla se actualiza sola.", "success"]
    ]
    assert d["cargas"] == {"diag": 0, "sop": 1} and d["esperas"] == []


# ─── Estado de IAs ─────────────────────────────────────────────────────────

_PROVEEDORES = {
    "primary_ai": "groq",
    "fallback_chain": ["groq", "anthropic"],
    "proveedores": [
        {
            "clave": "anthropic",
            "nombre": "Anthropic Claude",
            "tipo": "premium",
            "rol": "Lee los PDF",
            "fortaleza": "Razonamiento jurídico",
            "rate_limit": "Depende del plan",
            "api_key_configurada": True,
            "modelo_actual": "claude-sonnet-5",
            "console_url": "https://console.anthropic.com/settings/billing",
        },
        {
            "clave": "gemini",
            "nombre": "Google Gemini",
            "tipo": "free-tier",
            "rol": "Solo lee los PDF escaneados",
            "fortaleza": "Gratis",
            "rate_limit": "15 por minuto",
            "api_key_configurada": True,
            "modelo_actual": "gemini-flash-latest",
            "console_url": "https://aistudio.google.com/apikey",
        },
        {
            "clave": "groq",
            "nombre": "Groq",
            "tipo": "free-fast",
            "rol": "Redacta los escritos",
            "fortaleza": "Muy rápido",
            "rate_limit": "30 por minuto",
            "api_key_configurada": True,
            "modelo_actual": "openai/gpt-oss-120b",
            "modelos_cadena": ["openai/gpt-oss-120b", "openai/gpt-oss-20b"],
            "console_url": "https://console.groq.com/keys",
        },
    ],
}


def _estado_de_ias(contesta: dict) -> str:
    return (
        _COMUN
        + _funcion("_expPorQueNo")
        + _funcion("cargarIAStatus")
        + f"CONTESTA['/ia-status/proveedores'] = {json.dumps(contesta)};\n"
        + "(async function(){\n"
        + "  await cargarIAStatus();\n"
        + "  console.log(JSON.stringify({ html: cajas['diag-ia-status'].innerHTML }));\n"
        + "})();\n"
    )


@con_node
def test_estado_de_ias_no_muestra_ningun_pedazo_de_la_clave(tmp_path):
    """Mostraba «API key: undefined…»: el motor ya no manda el pedazo de la clave
    desde el 09-09, y la pantalla lo seguía pintando."""
    d = _correr(_estado_de_ias({"cuerpo": _PROVEEDORES}), tmp_path)
    texto = _sin_etiquetas(d["html"])
    assert "undefined" not in d["html"]
    assert "api_key_prefix" not in _funcion("cargarIAStatus")
    assert texto.count("Clave: configurada") == 3
    assert "API key" not in texto


@con_node
def test_estado_de_ias_en_claro(tmp_path):
    d = _correr(_estado_de_ias({"cuerpo": _PROVEEDORES}), tmp_path)
    texto = _sin_etiquetas(d["html"])
    assert texto.startswith(
        "Las tres IA del motor y para qué sirve cada una "
        "Orden en que se intentan para escribir: groq → anthropic Probar las tres ahora"
    )
    anthropic, gemini, groq = d["html"].split("font-weight:700;font-size:.92rem")[1:]
    assert "Respaldo 1" in anthropic and "De pago" in anthropic
    assert "Solo lee PDF" in gemini and ">Gratis<" in gemini
    assert "Principal" in groq and "Gratis y rápido" in groq
    assert "Principal: <code>openai/gpt-oss-120b</code>" in groq
    assert "Respaldo 1: <code>openai/gpt-oss-20b</code>" in groq
    for en_clave in (
        "PRIMARIO",
        "fallback",
        "Fallback",
        "sin uso",
        "Free",
        "Rate limit",
        "Console",
        "Ping",
        "roles funcionales",
        "Rol:",
    ):
        assert en_clave not in d["html"], en_clave
    assert texto.count("Para qué sirve:") == 3 and texto.count("Límite de uso:") == 3
    assert d["html"].count('rel="noopener"') == 3


@con_node
def test_estado_de_ias_sin_ninguna_clave_lo_dice(tmp_path):
    """Decía «Cadena de fallback actual:» y nada más."""
    sin = json.loads(json.dumps(_PROVEEDORES))
    sin["fallback_chain"] = []
    for p in sin["proveedores"]:
        p["api_key_configurada"] = False
    d = _correr(_estado_de_ias({"cuerpo": sin}), tmp_path)
    texto = _sin_etiquetas(d["html"])
    assert "Ninguna de las que escriben tiene clave: el motor no puede redactar con IA." in texto
    assert texto.count("Clave: no configurada") == 3
    assert texto.count("Sin clave") == 3


@con_node
def test_estado_de_ias_si_el_motor_dice_que_no(tmp_path):
    d = _correr(_estado_de_ias({"ok": False, "status": 403, "cuerpo": {}}), tmp_path)
    assert _sin_etiquetas(d["html"]) == (
        "No se pudo leer el estado de las IA: su cuenta no tiene permiso para esto."
    )


def test_la_prueba_de_las_ia_dice_que_gasta_casi_nada_y_habla_en_claro():
    cargar = _funcion("cargarIAStatus")
    assert ">Probar las tres ahora</button>" in cargar
    assert "Gasta casi nada." in cargar
    probar = _funcion("iaHealthCheck")
    assert "Probando las tres… puede tardar hasta 15 segundos." in probar
    # «✕ Ningún proveedor responde» se queda como estaba: ya era claro y lo
    # vigila tests/test_services/test_modelo_groq_vigente.py (la alarma de
    # verdad, que no debe perderse al distinguir el modelo retirado).
    for en_claro in ("✓ Las tres contestan", "✕ Ningún proveedor responde", "pero hay respaldo"):
        assert en_claro in probar, en_claro
    for en_clave in ("Pingeando", "proveedores responden", "hay fallback", ">OK<"):
        assert en_clave not in probar, en_clave


# ─── Gasto de la IA ────────────────────────────────────────────────────────

_GASTO = {
    "ventana_dias": 30,
    "total_cost_usd": 8.1123,
    "total_calls": 1290,
    "cost_promedio_call": 0.00629,
    "cost_en_glosas": 6.5,
    "cost_en_sistema": 1.6123,
    "glosas_unicas_que_consumieron": 412,
    "por_modelo": [
        {"modelo": "modelo-uno", "calls": 1200, "cost_usd": 7.9, "tokens": 2329788},
        {"modelo": "modelo-dos", "calls": 90, "cost_usd": 0.2123, "tokens": 51200},
    ],
    "top_calls_caras": [
        {
            "creado_en": "2026-11-11T12:00:00+00:00",
            "modelo": "modelo-uno",
            "glosa_id": 7913,
            "user": "gestora@ejemplo.test",
            "quien": "Gestora <img src=x onerror=alert(1)>",
            "tokens": 36125,
            "cost_usd": 0.6464,
        },
        {
            "creado_en": None,
            "modelo": None,
            "glosa_id": None,
            "user": None,
            "quien": "el motor, solo",
            "tokens": 900,
            "cost_usd": 0.0123,
        },
    ],
    "anthropic_console_url": "https://console.anthropic.com/settings/usage",
    "tip": "Si el total es más de lo esperado, mire «Las 10 llamadas más caras».",
}


def _gasto(datos: dict) -> str:
    return (
        _COMUN
        + _funcion("_usd")
        + _funcion("topeDelMesHtml")
        + _funcion("gastoDeIaHtml")
        + f"console.log(JSON.stringify({{ html: gastoDeIaHtml({json.dumps(datos)}) }}));\n"
    )


@con_node
def test_el_gasto_de_la_ia_en_claro_y_en_dolares_dichos(tmp_path):
    """Decía «Total invertido: $8.1123 en 90 calls (~$0.0901/call)», «Top 10 calls
    más caras», «User» y «Tip:»."""
    d = _correr(_gasto(_GASTO), tmp_path)
    texto = _sin_etiquetas(d["html"])
    assert texto.startswith(
        "Gasto de la IA · últimos 30 días En total: US$ 8,11 (dólares) en 1.290 llamadas "
        "· unos US$ 0,0063 cada una Ver en la página de Anthropic →"
    )
    assert "En glosas US$ 6,50 (80%)" in texto
    assert "Sin glosa asociada US$ 1,61 (20%)" in texto
    assert "Glosas distintas 412" in texto
    assert "modelo-uno 1.200 2.329.788 US$ 7,9000 97%" in texto
    assert "Las 10 llamadas más caras Cuándo Modelo Glosa Quién Tokens Costo" in texto
    assert "el 2026-11-11T12:00 modelo-uno n.º interno 7913" in texto
    assert "— ? sin glosa el motor, solo 900 US$ 0,0123" in texto
    assert "Para tener en cuenta: Si el total es más de lo esperado" in texto
    for en_clave in ("calls", "Calls", "Top 10", "User", "Tip:", "invertido", "$8.1", "K<"):
        assert en_clave not in d["html"], en_clave


@con_node
def test_en_el_gasto_lo_que_escribe_la_gente_va_como_texto(tmp_path):
    """El pedazo del correo se pintaba sin escapar."""
    d = _correr(_gasto(_GASTO), tmp_path)
    assert "<img" not in d["html"]
    assert "Gestora &lt;img src=x onerror=alert(1)&gt;" in d["html"]
    assert "gestora@ejemplo.test" not in d["html"], "va el nombre, no el correo"


@con_node
def test_el_gasto_sin_ninguna_llamada(tmp_path):
    d = _correr(_gasto({"ventana_dias": 30, "total_calls": 0, "total_cost_usd": 0}), tmp_path)
    assert _sin_etiquetas(d["html"]) == (
        "Gasto de la IA · últimos 30 días En estos días el motor no anotó ninguna llamada a la IA."
    )


@con_node
def test_el_gasto_dice_cuanto_va_del_tope_de_claude(tmp_path):
    """P-295 (Yesid, 09-12-2026, G-73): tope de gasto de Anthropic en US$ 50 al mes."""
    tope = {"gastado_usd": 12.5, "tope_usd": 50, "alcanzado": False, "desde": "2026-12-01"}
    d = _correr(_gasto(dict(_GASTO, tope_del_mes=tope)), tmp_path)
    texto = _sin_etiquetas(d["html"])
    assert "Claude este mes" in texto and "US$ 12,50 de US$ 50,00" in texto
    assert "Se llegó al tope" not in texto
    lleno = dict(tope, gastado_usd=50.2, alcanzado=True)
    d = _correr(_gasto(dict(_GASTO, tope_del_mes=lleno)), tmp_path)
    assert "Se llegó al tope" in _sin_etiquetas(d["html"])


@con_node
def test_si_el_motor_no_entrega_el_gasto_se_explica(tmp_path):
    guion = (
        _COMUN
        + _funcion("_expPorQueNo")
        + _funcion("_usd")
        + _funcion("gastoDeIaHtml")
        + _funcion("cargarBillingForense")
        + "CONTESTA['/sistema/metricas-ia/billing-forense'] = { ok: false, status: 403, cuerpo: { detail: 'Se requiere rol SUPER_ADMIN' } };\n"
        + "(async function(){\n"
        + "  await cargarBillingForense();\n"
        + "  console.log(JSON.stringify({ html: cajas['diag-billing'].innerHTML }));\n"
        + "})();\n"
    )
    d = _correr(guion, tmp_path)
    assert "status" not in d["html"]
    assert _sin_etiquetas(d["html"]) == "Se requiere rol SUPER_ADMIN"


# ─── Correos ───────────────────────────────────────────────────────────────


@con_node
def test_los_correos_que_fallaron_dicen_cuando_y_se_leen_en_oscuro(tmp_path):
    datos = {
        "total": 2,
        "aceptados": 1,
        "fallidos": 1,
        "por_destinatario": [
            {"destinatario": "gestora@ejemplo.test", "aceptados": 1, "fallidos": 1}
        ],
        "envios": [
            {
                "destinatario": "gestora@ejemplo.test",
                "aceptado": False,
                "error": "El servidor no tiene correo configurado",
                "cuando": "2026-11-09T20:20:50+00:00",
            },
            {"destinatario": "gestora@ejemplo.test", "aceptado": True, "cuando": None},
        ],
        "advertencia": "Esta lista dice si el servidor ACEPTÓ el mensaje.",
    }
    guion = (
        _COMUN
        + _funcion("_expPorQueNo")
        + _funcion("verCorreosRecientes")
        + f"CONTESTA['/admin/correos-recientes'] = {{ cuerpo: {json.dumps(datos)} }};\n"
        + "(async function(){\n"
        + "  await verCorreosRecientes(null);\n"
        + "  console.log(JSON.stringify({ html: cajas['diag-correo'].innerHTML }));\n"
        + "})();\n"
    )
    d = _correr(guion, tmp_path)
    texto = _sin_etiquetas(d["html"])
    assert "Los que fallaron al salir el 2026-11-09T20:20 · gestora@ejemplo.test —" in texto
    assert "#f8fafc" not in d["html"]
    assert "background:var(--bg-subtle);color:var(--text)" in d["html"]


@con_node
def test_probar_correo_dice_la_configuracion_con_su_nombre(tmp_path):
    """Decía «smtp_host = smtp.gmail.com»."""
    datos = {
        "ok": False,
        "titulo": "El servidor no tiene correo configurado",
        "detalle": "Falta SMTP_USER.",
        "destinatario": "admin@ejemplo.test",
        "config": {
            "smtp_host": "smtp.ejemplo.test",
            "smtp_port": 587,
            "smtp_user": "(vacío)",
            "smtp_password": "(vacío)",
        },
    }
    guion = (
        _COMUN
        + _funcion("probarCorreo")
        + f"CONTESTA['/admin/probar-correo'] = {{ cuerpo: {json.dumps(datos)} }};\n"
        + "(async function(){\n"
        + "  await probarCorreo(null);\n"
        + "  console.log(JSON.stringify({ html: cajas['diag-correo'].innerHTML, pedidas: pedidas }));\n"
        + "})();\n"
    )
    d = _correr(guion, tmp_path)
    texto = _sin_etiquetas(d["html"])
    assert (
        "Servidor de correo: smtp.ejemplo.test · Puerto: 587 · Cuenta que envía: (vacío) "
        "· Clave: (vacío)" in texto
    )
    assert "smtp_host" not in d["html"]
    assert d["pedidas"] == [{"url": "/admin/probar-correo", "metodo": "POST"}]


# ─── ¿Qué está lento? y ¿Qué pantallas se usan? ────────────────────────────


@con_node
def test_que_esta_lento_dice_que_son_pedidos_al_motor_y_usa_coma(tmp_path):
    """La columna decía «Pantalla» y traía rutas."""
    datos = {
        "midiendo_desde_seg": 600,
        "peticiones": 1234,
        "peticiones_lentas": 2,
        "umbral_seg": 2,
        "por_pantalla": [
            {"ruta": "GET /glosas", "veces": 20, "promedio_s": 1.25, "peor_s": 3.44, "lentas": 2}
        ],
        "ultimas_lentas": [
            {"cuando": 1763046000, "segundos": 3.44, "metodo": "GET", "ruta": "/glosas"}
        ],
    }
    guion = (
        _COMUN
        + _funcion("renderLentitud")
        + f"renderLentitud({json.dumps(datos)});\n"
        + "console.log(JSON.stringify({ html: cajas['diag-lentitud'].innerHTML }));\n"
    )
    d = _correr(guion, tmp_path)
    texto = _sin_etiquetas(d["html"])
    assert "Qué se le pidió al motor Veces Promedio La peor Lentas" in texto
    assert "GET /glosas 20 1250 ms 3,4 s 2" in texto
    assert "3,4 s · GET /glosas" in texto


@con_node
def test_la_pantalla_que_no_esta_en_el_menu_sale_con_un_nombre_legible(tmp_path):
    """«inteligencia» y «mi-dia» salían con su nombre interno."""
    guion = (
        _COMUN
        + _funcion("_nombreDePantallaSuelta")
        + "console.log(JSON.stringify({ a: _nombreDePantallaSuelta('inteligencia'), b: _nombreDePantallaSuelta('mi-dia'), c: _nombreDePantallaSuelta('') }));\n"
    )
    assert _correr(guion, tmp_path) == {"a": "Inteligencia", "b": "Mi dia", "c": "—"}
    assert "nombre[f.pantalla] || _nombreDePantallaSuelta(f.pantalla)" in _funcion(
        "renderUsoPantallas"
    )


# ─── El modo oscuro, en toda la página de siempre ──────────────────────────


def test_las_tarjetas_tienen_fondo_para_el_modo_oscuro():
    """`--grad-card` no tenía valor para el oscuro: toda tarjeta `.form-card`
    quedaba blanca con la letra clara («Diagnóstico», «Configuración», «Salud
    Total»)."""
    i = HTML.index("body.dark{")
    oscuro = HTML[i : HTML.index("}", i)]
    m = re.search(
        r"--grad-card:linear-gradient\(180deg,(#[0-9A-Fa-f]{6}) 0%,(#[0-9A-Fa-f]{6}) 100%\);",
        oscuro,
    )
    assert m, "falta --grad-card en el modo oscuro"
    for color in m.groups():
        r, g, b = (int(color[n : n + 2], 16) for n in (1, 3, 5))
        assert (0.299 * r + 0.587 * g + 0.114 * b) / 255 < 0.25, f"{color} no es oscuro"


def test_contratos_y_tarifas_se_lee_en_oscuro():
    assert "body.dark #p-contratos .card-doc{background:var(--bg-card)}" in HTML


# ─── Con la dirección directa ──────────────────────────────────────────────


@con_node
@pytest.mark.parametrize(
    "tercero, dice",
    [
        ("'diagnostico'", "Es solo de administración."),
        ("'expediente'", "Es de coordinación y administración."),
        ("{ quien: 'coord' }", "Es de coordinación y administración."),
        ("'bandeja'", "Si la necesita, pídasela a coordinación."),
        ("undefined", "Si la necesita, pídasela a coordinación."),
    ],
)
def test_la_pantalla_que_no_es_suya_dice_de_quien_es(tmp_path, tercero, dice):
    """Decía siempre «Pídale a coordinación el permiso si la necesita», también a
    coordinación y en las pantallas que son solo de administración."""
    i = EMBEBIDAS.index("  function sinPermiso(")
    funcion = EMBEBIDAS[i : EMBEBIDAS.index("\n  }\n", i) + 5]
    guion = (
        "var menu = { diagnostico: { quien: 'admin' }, expediente: { quien: 'coord' }, bandeja: {} };\n"
        "var V2 = { pantallaDelMenu: function(id){ return menu[id] || null; },\n"
        "  cabeza: function(t){ return '<h1>' + t + '</h1>'; },\n"
        "  vacio: function(a, b){ return '<b>' + a + '</b> ' + b; } };\n"
        "function esconder(){}\n"
        "var cont = { innerHTML: '', classList: { remove: function(){} } };\n"
        + funcion
        + f"sinPermiso(cont, 'Diagnóstico', {tercero});\n"
        + "console.log(JSON.stringify({ html: cont.innerHTML }));\n"
    )
    d = _correr(guion, tmp_path)
    assert _sin_etiquetas(d["html"]) == "Diagnóstico Esta pantalla no está en su menú " + dice
