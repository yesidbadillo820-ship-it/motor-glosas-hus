"""«Pre-auditoría antes de facturar» en la pantalla, después de la prueba y error.

13-11-2026 (PN-37). Lo que se vio en la prueba en vivo, y aquí se vigila que no
vuelva:

- el título decía «Pre-Auditoría Concurrente»: el menú la llama «Pre-auditoría
  antes de facturar» desde el 09-11, para no confundirla con «Pre-auditoría»;
- al buscar algo que no estaba decía «Todavía no hay evaluaciones», y no era
  cierto;
- lo revisado a mano en Validadores salía mezclado en la tabla sin decirlo,
  aunque las cifras de arriba no lo cuentan;
- a quien el motor le decía que no le salía «el servidor respondió con error
  403 sin explicación»;
- el detalle no se cerraba con Esc.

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

con_node = pytest.mark.skipif(not shutil.which("node"), reason="node no está instalado")


def _funcion(nombre: str) -> str:
    m = re.search(r"(?:async )?function " + re.escape(nombre) + r"\s*\([^)]*\)\s*\{", HTML)
    assert m, f"no está la función {nombre}"
    return HTML[m.start() : HTML.index("\n}\n", m.end()) + 3]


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
    """Lo que se ve del panel: sin los comentarios del código."""
    i = HTML.index('<div class="panel" id="p-pre-auditoria">')
    panel = HTML[i : HTML.index('<div class="panel" id="p-resumen-mes">', i)]
    return re.sub(r"<!--.*?-->", "", panel, flags=re.S)


_COMUN = """
function escHtml(v){ if(v===null||v===undefined) return '';
  return String(v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'); }
function fmtNum(n){ return String(n).replace(/\\B(?=(\\d{3})+(?!\\d))/g, '.'); }
function fmtCOP(v){ return '$ ' + fmtNum(Math.round(v || 0)); }
function fmtFecha(t){ return 'el ' + String(t).slice(0, 16); }
function authH(){ return { Authorization: 'x' }; }
var toasts = [];
function toast(a, b, c){ toasts.push([a, b, c]); }
var cajas = { 'preaud-estado': { value: '' }, 'preaud-factura': { value: '' } };
var oyentes = {};
var document = {
  getElementById: function(id){ return cajas[id] || null; },
  addEventListener: function(ev, fn){ oyentes[ev] = fn; },
  removeEventListener: function(ev){ delete oyentes[ev]; },
  createElement: function(){ var e = { style: {}, atributos: {}, quitado: false,
      setAttribute: function(a, v){ this.atributos[a] = v; }, addEventListener: function(){},
      remove: function(){ this.quitado = true; delete cajas[this.id]; } }; return e; },
  body: { appendChild: function(e){ cajas[e.id] = e; } },
};
"""

_PINTAR = (
    _COMUN
    + "var PREAUD_TOPE = 300;\n"
    + _funcion("preAudConFiltros")
    + _funcion("preAudPill")
    + _funcion("preAudFila")
    + _funcion("preAudPintarTabla")
    + "cajas['preaud-tabla'] = { innerHTML: '' };\n"
)


def _evento(**campos) -> dict:
    base = {
        "id": 7,
        "factura": "HUS559077",
        "creado_en": "2026-11-13T15:26:00+00:00",
        "estado": "BLOQUEO",
        "total_alertas": 2,
        "valor_en_riesgo": 21000,
        "valor_factura": 42000,
        "cruce_clinico_estado": "OMITIDO_SIN_NOTAS",
        "modelo_utilizado": "",
        "con_ia": False,
        "a_mano": False,
    }
    base.update(campos)
    return base


# ─── La cabeza del panel ───────────────────────────────────────────────────


def test_la_pantalla_se_llama_como_en_el_menu():
    panel = _panel()
    assert ">Pre-auditoría antes de facturar</div>" in panel
    assert "Concurrente" not in panel
    assert "timbrar" not in panel
    assert re.findall(r'<option value="([A-Z]*)">([^<]+)</option>', panel) == [
        ("", "Todos los resultados"),
        ("BLOQUEO", "Solo las bloqueadas"),
        ("ADVERTENCIA", "Solo con advertencia"),
        ("APROBADO", "Solo las aprobadas"),
    ]
    assert 'placeholder="Factura o parte del número"' in panel
    assert 'aria-label="Buscar por factura"' in panel
    assert ">⟳ Buscar y actualizar</button>" in panel


# ─── La tabla ──────────────────────────────────────────────────────────────


@con_node
def test_la_fila_marca_lo_que_se_reviso_a_mano(tmp_path):
    """Las cifras de arriba no lo cuentan, y en la tabla salía sin decirlo."""
    guion = (
        _PINTAR
        + f"preAudPintarTabla([{json.dumps(_evento())}, {json.dumps(_evento(id=8, factura='HUS970001', a_mano=True))}]);\n"
        + "console.log(JSON.stringify({ html: cajas['preaud-tabla'].innerHTML }));\n"
    )
    d = _correr(guion, tmp_path)
    cabeza, del_sistema, a_mano = d["html"].split("<tr")[1:]
    assert "Resultado" in cabeza and "Dictamen" not in cabeza
    assert "a mano" not in del_sistema
    assert _sin_etiquetas("<tr" + a_mano).startswith("HUS970001 a mano el 2026-11-13T15:26")
    assert "no cuenta en las cifras de arriba" in a_mano
    # Se abre también con el teclado.
    assert 'tabindex="0"' in del_sistema and "event.key==='Enter'" in del_sistema


@con_node
@pytest.mark.parametrize(
    "campos, dice",
    [
        ({"cruce_clinico_estado": "OMITIDO_SIN_NOTAS"}, "sin cruce clínico"),
        (
            {"cruce_clinico_estado": "COMPLETO", "modelo_utilizado": "modelo-x", "con_ia": True},
            "modelo-x",
        ),
        ({"cruce_clinico_estado": "COMPLETO", "modelo_utilizado": "", "con_ia": True}, "con IA"),
        ({"cruce_clinico_estado": "COMPLETO", "modelo_utilizado": "", "con_ia": False}, "—"),
    ],
)
def test_la_columna_del_cruce_clinico(tmp_path, campos, dice):
    """El nombre del modelo solo le llega a administración: a los demás, «con IA»."""
    guion = (
        _PINTAR
        + f"console.log(JSON.stringify({{ html: preAudFila({json.dumps(_evento(**campos))}) }}));\n"
    )
    d = _correr(guion, tmp_path)
    assert _sin_etiquetas(d["html"]).endswith("$ 21.000 $ 42.000 " + dice)


@con_node
@pytest.mark.parametrize(
    "estado, factura, dice",
    [
        ("", "", "Todavía no hay evaluaciones. Cuando el sistema del hospital empiece"),
        ("BLOQUEO", "", "No hay evaluaciones con esos filtros."),
        ("", "NOEXISTE", "No hay evaluaciones con esos filtros."),
        ("", "   ", "Todavía no hay evaluaciones."),
    ],
)
def test_sin_filas_dice_si_es_por_los_filtros(tmp_path, estado, factura, dice):
    """Al buscar algo que no estaba decía «Todavía no hay evaluaciones»."""
    guion = (
        _PINTAR
        + f"cajas['preaud-estado'].value = {json.dumps(estado)}; cajas['preaud-factura'].value = {json.dumps(factura)};\n"
        + "preAudPintarTabla([]);\n"
        + "console.log(JSON.stringify({ html: cajas['preaud-tabla'].innerHTML }));\n"
    )
    d = _correr(guion, tmp_path)
    assert dice in _sin_etiquetas(d["html"])
    assert "timbrar" not in d["html"]


@con_node
def test_si_la_lista_llego_al_tope_se_dice(tmp_path):
    """Pedía 300 y callaba si había más."""
    guion = (
        _PINTAR
        + f"var uno = {json.dumps(_evento())};\n"
        + "var muchas = []; for(var i = 0; i < 300; i++) muchas.push(uno);\n"
        + "preAudPintarTabla(muchas); var conTope = cajas['preaud-tabla'].innerHTML.slice(0, 400);\n"
        + "preAudPintarTabla(muchas.slice(0, 299)); var sinTope = cajas['preaud-tabla'].innerHTML.slice(0, 400);\n"
        + "console.log(JSON.stringify({ conTope: conTope, sinTope: sinTope }));\n"
    )
    d = _correr(guion, tmp_path)
    assert _sin_etiquetas(d["conTope"]).startswith(
        "Aquí van las 300 más recientes. Para ver otras, busque la factura o filtre por resultado."
    )
    assert "más recientes" not in d["sinTope"]


# ─── Pedirle al motor ──────────────────────────────────────────────────────


def _pedir(respuesta: str) -> str:
    return (
        _COMUN
        + _funcion("_expPorQueNo")
        + _funcion("preAudPedir")
        + f"async function fetch(url, o){{ {respuesta} }}\n"
        + "preAudPedir('/pre-auditoria/eventos', 'No se pudo leer el tablero de pre-auditoría')\n"
        + "  .then(function(d){ console.log(JSON.stringify({ bien: d })); },\n"
        + "        function(e){ console.log(JSON.stringify({ mal: e.message })); });\n"
    )


@con_node
def test_si_el_motor_dice_que_no_se_explica(tmp_path):
    """Decía «el servidor respondió con error 403 sin explicación»."""
    d = _correr(
        _pedir("return { ok: false, status: 403, json: async function(){ return {}; } };"),
        tmp_path,
    )
    assert d == {
        "mal": "No se pudo leer el tablero de pre-auditoría: su cuenta no tiene permiso para esto."
    }


@con_node
def test_si_no_hay_red_se_dice_en_claro(tmp_path):
    """El navegador dice «Failed to fetch»."""
    d = _correr(_pedir("throw new TypeError('Failed to fetch');"), tmp_path)
    assert d == {
        "mal": "No se pudo leer el tablero de pre-auditoría: no hay conexión con el motor."
    }


@con_node
def test_cuando_contesta_bien_entrega_lo_que_mando_el_motor(tmp_path):
    d = _correr(
        _pedir("return { ok: true, status: 200, json: async function(){ return [1, 2]; } };"),
        tmp_path,
    )
    assert d == {"bien": [1, 2]}


def test_cargar_pide_con_el_tope_y_dice_que_no_pudo_leer():
    cargar = _funcion("preAudCargar")
    assert "var qs = '?limite=' + PREAUD_TOPE;" in cargar
    assert "'No se pudieron traer las cifras'" in cargar
    assert "'No se pudo leer el tablero de pre-auditoría'" in cargar
    assert "Reintentar" in cargar
    assert "_respuestaSinExplicacion" not in cargar


# ─── El detalle ────────────────────────────────────────────────────────────


@con_node
def test_el_detalle_se_cierra_con_esc(tmp_path):
    guion = (
        _COMUN
        + _funcion("preAudModal")
        + "preAudModal('Factura HUS559077', '<p>reparos</p>');\n"
        + "var d = cajas['preaud-modal'];\n"
        + "var antes = { abierto: !!d && !d.quitado, rol: d.atributos.role, modal: d.atributos['aria-modal'], escucha: typeof oyentes.keydown };\n"
        + "oyentes.keydown({ key: 'a' }); var conOtraTecla = !d.quitado;\n"
        + "oyentes.keydown({ key: 'Escape' });\n"
        + "console.log(JSON.stringify({ antes: antes, conOtraTecla: conOtraTecla, cerrado: d.quitado, sigueEscuchando: 'keydown' in oyentes }));\n"
    )
    d = _correr(guion, tmp_path)
    assert d["antes"] == {"abierto": True, "rol": "dialog", "modal": "true", "escucha": "function"}
    assert d["conOtraTecla"] is True
    assert d["cerrado"] is True and d["sigueEscuchando"] is False


def test_los_reparos_dicen_de_donde_salen_en_claro():
    detalle = _funcion("preAudVerDetalle")
    assert "'Regla fija del motor'" in detalle
    assert "Regla determinista" not in detalle
    assert "'No se pudo abrir la evaluación'" in detalle
