"""«Sugerencias» en la pantalla, después de la prueba y error.

13-11-2026 (PN-37). Yesid: «arregla todo lo de sugerencias». Lo que mostró la
prueba del 12-11, y aquí se vigila que no vuelva:

- «Sugerencias» era otra pantalla sobre las mismas filas del Buzón, con menos
  cuidados: dejaba cerrar sin nota, mezclaba los avisos de los bots, corría la
  hora y estaba escrita en clave. Ahora es el Buzón con lo que reportó el equipo;
- «Cancelar» no cancelaba: el reporte quedaba resuelto igual;
- el bombillo no estaba en las pantallas nuevas;
- quien reportaba no volvía a saber nada: ahora tiene «Mis reportes»;
- un reporte resuelto no se podía volver a abrir, y el enlace a la glosa nunca
  salía.

La pantalla nueva se corre de verdad, con Node: el archivo entero, con un motor
de mentira que contesta lo que la prueba le diga.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
ENTRADA = RAIZ / "static" / "v2" / "v2-entrada.js"
JS = ENTRADA.read_text(encoding="utf-8")
BASE = (RAIZ / "static" / "v2" / "v2-base.js").read_text(encoding="utf-8")
EMBEBIDAS = (RAIZ / "static" / "v2" / "v2-embebidas.js").read_text(encoding="utf-8")
CSS = (RAIZ / "static" / "v2" / "v2.css").read_text(encoding="utf-8")
V2_HTML = (RAIZ / "static" / "v2.html").read_text(encoding="utf-8")
CLASICA = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")

con_node = pytest.mark.skipif(not shutil.which("node"), reason="node no está instalado")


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


# Un navegador de mentira, con lo justo: cada «elemento» recuerda lo que le
# escriben, y el motor contesta lo que diga `RESPUESTAS`.
_NAVEGADOR = r"""
function El(nombre){
  var e = { nombre: nombre, innerHTML: '', textContent: '', value: '', checked: false, disabled: false,
    hijos: {}, listas: {}, atributos: {}, oyentes: {},
    classList: { c: {}, add: function(x){ this.c[x] = true; }, remove: function(x){ delete this.c[x]; },
      toggle: function(x, s){ if(s) this.c[x] = true; else delete this.c[x]; }, contains: function(x){ return !!this.c[x]; } },
    querySelector: function(sel){ return this.hijos[sel] || (this.hijos[sel] = El(sel)); },
    querySelectorAll: function(sel){ return this.listas[sel] || []; },
    getAttribute: function(a){ return (a in this.atributos) ? this.atributos[a] : null; },
    setAttribute: function(a, v){ this.atributos[a] = v; },
    addEventListener: function(ev, fn){ this.oyentes[ev] = fn; },
    focus: function(){}, scrollIntoView: function(){} };
  return e;
}
var ROL = 'SUPER_ADMIN';
var pedidas = [];          // lo que la pantalla le pidió al motor
var avisos = [];           // los avisos de abajo
var ventanas = [];         // las ventanas que abrió
var pantallas = {};
var RESPUESTAS = {};       // ruta (sin lo que va después de «?») → lo que contesta
var FALLA = {};            // ruta → el mensaje con el que falla
var botonDeArriba = El('#v2-reportar');
var document = { getElementById: function(id){ return id === 'v2-reportar' ? botonDeArriba : null; } };
var location = { pathname: '/', hash: '#/inicio' };
var localStorage = { getItem: function(){ return null; }, setItem: function(){} };
function esc(v){ return v === null || v === undefined ? '' : String(v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'); }
var V2 = {
  esc: esc,
  api: function(ruta, opciones){
    pedidas.push({ ruta: ruta, metodo: (opciones && opciones.method) || 'GET', cuerpo: (opciones && opciones.body) || null });
    var llave = ruta.split('?')[0];
    if(FALLA[llave]) return Promise.reject(new Error(FALLA[llave]));
    return Promise.resolve(RESPUESTAS[llave] || {});
  },
  esCoordinacion: function(){ return ROL === 'SUPER_ADMIN' || ROL === 'COORDINADOR'; },
  puedeEditar: function(){ return ROL !== 'VISOR'; },
  num: function(n){ return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, '.'); },
  cop: function(n){ return '$ ' + n; },
  fechaHora: function(iso){ return 'el ' + String(iso).slice(0, 16); },
  cabeza: function(titulo, sub, acciones, miga){ return '<header><h1>' + titulo + '</h1><p>' + (sub || '') + '</p>' + (acciones || '') + '</header>'; },
  vacio: function(titulo, pista){ return '<div class="vacio"><b>' + titulo + '</b> ' + (pista || '') + '</div>'; },
  cargando: function(t){ return '<div class="cargando">' + t + '</div>'; },
  error: function(cont, e){ cont.innerHTML = '<div class="error">' + esc(e.message) + '</div>'; },
  tarjeta: function(t){ return '<div class="tarjeta">' + t.etiqueta + ': ' + t.valor + '</div>'; },
  aviso: function(texto, tipo){ avisos.push({ texto: texto, tipo: tipo }); },
  pintarIconos: function(){},
  actualizarInsignias: function(){},
  pantalla: function(id, def){ pantallas[id] = def; },
  pantallaDelMenu: function(id){ return { 'inicio': { t: 'Inicio' }, 'mis-glosas': { t: 'Mis glosas' } }[id] || null; },
  marcos: { DE_SIEMPRE: { 'usuarios': 'Usuarios' } },
  ventana: function(titulo, html){
    var cuerpo = El('ventana');
    cuerpo.innerHTML = html;
    var nuevo = El('pestana-nuevo'), mios = El('pestana-mios');
    nuevo.atributos['data-rp'] = 'nuevo'; mios.atributos['data-rp'] = 'mios';
    cuerpo.listas['.rp-pestana'] = [nuevo, mios];
    var v = { titulo: titulo, cuerpo: cuerpo, cerrada: false };
    ventanas.push(v);
    return { cuerpo: cuerpo, cerrar: function(){ v.cerrada = true; } };
  },
};
var window = { V2: V2 };
function espera(){ return new Promise(function(r){ setTimeout(r, 0); }); }
"""


def _guion(cuerpo: str) -> str:
    return (
        _NAVEGADOR
        + "\n"
        + JS
        + "\n(async function(){\n"
        + cuerpo
        + "\n})().catch(function(e){ console.error(e && e.stack || e); process.exit(1); });\n"
    )


_BUZON = {
    "resumen": {
        "total": 9,
        "abiertas": 6,
        "abiertas_por_categoria": {"ARCHIVO": 5},
        "abiertas_por_gravedad": {"MEDIA": 5},
        "abiertas_de_personas": 1,
        "tareas_abiertas": 0,
        "verificadas": 0,
        "de_personas": {
            "total": 4,
            "ABIERTA": 1,
            "EN_REVISION": 0,
            "RESUELTA": 2,
            "DESCARTADA": 1,
            "VERIFICADA": 0,
        },
    },
    "total": 2,
    "tope": 200,
    "items": [
        {
            "id": 11,
            "tipo": "BUG",
            "origen": None,
            "estado": "ABIERTA",
            "titulo": "El botón Guardar no responde",
            "descripcion": "Al tocarlo no pasa nada.",
            "autor_nombre": "Gestora de Prueba",
            "autor_email": "gestora@ejemplo.test",
            "creado_en": "2026-11-13T15:41:00+00:00",
            "pagina": "/clasica#mis-glosas",
            "glosa_id": 7913,
        },
        {
            "id": 12,
            "tipo": "IDEA",
            "origen": None,
            "estado": "RESUELTA",
            "titulo": "",
            "descripcion": "Una idea que ya se atendió.",
            "autor_nombre": "Otro Gestor",
            "creado_en": "2026-11-12T15:00:00+00:00",
            "pagina": "/#/inicio",
            "nota_admin": "[12/11/2026 10:30] administra@ejemplo.test → RESUELTA: Hecho.",
        },
    ],
}


def _abrir(pantalla: str, respuesta: dict | None = None, rol: str = "SUPER_ADMIN") -> str:
    return (
        f"ROL = {json.dumps(rol)};\n"
        f"RESPUESTAS['/buzon'] = {json.dumps(respuesta or _BUZON)};\n"
        "var cont = El('main');\n"
        f"pantallas[{json.dumps(pantalla)}].mostrar(cont, null);\n"
        "await espera(); await espera();\n"
    )


_LO_QUE_SE_VE = """
console.log(JSON.stringify({
  cabeza: cont.innerHTML,
  cifras: cont.querySelector('#bz-cifras').innerHTML,
  lista: cont.querySelector('#bz-lista').innerHTML,
  pedidas: pedidas, avisos: avisos,
  ventanas: ventanas.map(function(v){ return { titulo: v.titulo, html: v.cuerpo.innerHTML, cerrada: v.cerrada }; }),
}));
"""


# ─── «Sugerencias» es el Buzón con lo que reportó el equipo ────────────────


def test_el_boton_del_menu_sigue_ahi_y_abre_la_pantalla_nueva():
    """No se quitó ningún botón (PN-04): «Sugerencias» sigue en Administración,
    para administración, y ahora la pinta la página nueva."""
    menu = BASE[BASE.index("var MENU = [") :]
    menu = menu[: menu.index("];")]
    assert (
        "{ id: 'admin-sugerencias', g: 'admin', t: 'Sugerencias', ico: 'idea', quien: 'admin', propia: true }"
        in menu
    )
    assert (
        "V2.pantalla('admin-sugerencias', { titulo: 'Sugerencias', mostrar: mostrarSugerencias })"
        in JS
    )
    assert (
        menu.index("id: 'expediente'")
        < menu.index("id: 'admin-sugerencias'")
        < menu.index("id: 'diagnostico'")
    )


@con_node
def test_sugerencias_pide_solo_lo_del_equipo_y_lo_dice_en_claro(tmp_path):
    d = _correr(_guion(_abrir("admin-sugerencias") + _LO_QUE_SE_VE), tmp_path)
    (pedida,) = d["pedidas"]
    assert pedida["ruta"].startswith("/buzon?")
    assert "origen=HUMANO" in pedida["ruta"] and "estado=ABIERTOS" in pedida["ruta"]

    cabeza = _sin_etiquetas(d["cabeza"])
    assert cabeza.startswith("Sugerencias Lo que reportó el equipo con el bombillo")
    assert "quien lo reportó lo ve en «Mis reportes»" in cabeza
    assert 'href="#/buzon">Ver todo el buzón</a>' in d["cabeza"]
    assert 'class="v2-filtros bz-solo-equipo"' in d["cabeza"]
    for en_clave in ("SUPER_ADMIN", "Feedback", "in-app", "Top reportador", "Bugs"):
        assert en_clave not in d["cabeza"] + d["cifras"] + d["lista"], en_clave


@con_node
def test_las_tarjetas_cuentan_solo_lo_que_reporto_la_gente(tmp_path):
    """«Abiertas» sumaba los avisos de los bots."""
    d = _correr(_guion(_abrir("admin-sugerencias") + _LO_QUE_SE_VE), tmp_path)
    cifras = _sin_etiquetas(d["cifras"])
    assert cifras == (
        "Por atender: 1 En revisión: 0 Resueltos: 2 Descartados: 1 Reportes en total: 4"
    )


@con_node
def test_la_tarjeta_de_un_reporte_del_equipo(tmp_path):
    d = _correr(_guion(_abrir("admin-sugerencias") + _LO_QUE_SE_VE), tmp_path)
    abierta, resuelta = d["lista"].split("<article")[1:]

    # El tipo en claro, el nombre de quien reportó y la hora que mandó el motor.
    texto = _sin_etiquetas("<article" + abierta)
    assert texto.startswith("Fallo Abierta Lo reportó: Gestora de Prueba · el 2026-11-13T15:41")
    assert "BUG" not in abierta and "gestora@ejemplo.test" not in abierta
    # Desde dónde, y el enlace a la glosa que tenía abierta (nunca salía).
    assert "Lo reportó desde «Mis glosas»" in texto
    assert '<a href="#/analizar?responder=7913">Abrir la glosa que tenía abierta</a>' in abierta
    # Los botones de un reporte abierto. «Volverla tarea» es solo de los bots.
    assert re.findall(r'data-accion="([A-Z_]+)"', abierta) == [
        "EN_REVISION",
        "RESUELTA",
        "DESCARTADA",
    ]
    assert abierta.count('data-equipo="1"') == 3

    # Uno ya resuelto: sin título no queda en blanco, y se puede volver a abrir.
    assert "(sin título)" in resuelta
    assert "Lo reportó desde «Inicio»" in _sin_etiquetas(resuelta)
    assert re.findall(r'data-accion="([A-Z_]+)"', resuelta) == ["VERIFICADA", "ABIERTA"]
    assert ">Volver a abrir</button>" in resuelta


@con_node
def test_el_aviso_de_un_bot_no_se_vuelve_a_abrir_a_mano(tmp_path):
    """Los de los bots se reabren solos si vuelven a aparecer."""
    buzon = json.loads(json.dumps(_BUZON))
    buzon["items"] = [
        {
            "id": 30,
            "tipo": "INCIDENCIA",
            "origen": "BOT",
            "estado": "DESCARTADA",
            "categoria": "ARCHIVO",
            "gravedad": "MEDIA",
            "bot": "Libro de Cartera",
            "regla": "R-07",
            "titulo": "Facturas sin fecha",
            "descripcion": "3 facturas sin fecha.",
            "creado_en": "2026-11-12T15:00:00+00:00",
            "pagina": "/algo",
        }
    ]
    d = _correr(_guion(_abrir("buzon", buzon) + _LO_QUE_SE_VE), tmp_path)
    assert 'data-accion="ABIERTA"' not in d["lista"]
    assert "data-equipo" not in d["lista"]
    assert "Lo reportó desde" not in d["lista"]
    assert "Lo detectó: Libro de Cartera · regla R-07" in _sin_etiquetas(d["lista"])


@con_node
def test_dice_cuantas_hay_si_la_lista_no_las_trae_todas(tmp_path):
    """La lista traía 200 y callaba si había más."""
    buzon = json.loads(json.dumps(_BUZON))
    buzon["total"] = 1250
    d = _correr(_guion(_abrir("admin-sugerencias", buzon) + _LO_QUE_SE_VE), tmp_path)
    assert (
        "Hay 1.250 con esos filtros. Aquí van las 2 primeras: use los filtros para acercarse."
        in _sin_etiquetas(d["lista"])
    )
    # Si están todas, no dice nada.
    d = _correr(_guion(_abrir("admin-sugerencias") + _LO_QUE_SE_VE), tmp_path)
    assert "con esos filtros" not in d["lista"]


@con_node
def test_sin_reportes_por_atender_lo_dice_y_dice_donde_estan_los_demas(tmp_path):
    buzon = json.loads(json.dumps(_BUZON))
    buzon["items"], buzon["total"] = [], 0
    d = _correr(_guion(_abrir("admin-sugerencias", buzon) + _LO_QUE_SE_VE), tmp_path)
    assert _sin_etiquetas(d["lista"]) == (
        "No hay reportes del equipo por atender Los que ya se atendieron salen con el filtro «Todas»."
    )


@con_node
def test_si_el_motor_falla_se_dice_y_no_queda_en_blanco(tmp_path):
    guion = (
        "FALLA['/buzon'] = 'El motor no contestó. Intente otra vez.';\n"
        + _abrir("admin-sugerencias")
        + _LO_QUE_SE_VE
    )
    d = _correr(_guion(guion), tmp_path)
    assert "El motor no contestó. Intente otra vez." in d["lista"]


@con_node
def test_el_buzon_y_sugerencias_no_se_pisan_los_filtros(tmp_path):
    """Son la misma pantalla con dos juegos de filtros: pasar por «Sugerencias»
    no deja al Buzón mostrando solo lo del equipo."""
    guion = (
        _abrir("admin-sugerencias")
        + "cont.querySelector('#bz-estado').onchange({ target: { value: '' } });\n"
        + "await espera();\n"
        + "var otro = El('main2');\n"
        + "pantallas['buzon'].mostrar(otro, null);\n"
        + "await espera();\n"
        + "pantallas['admin-sugerencias'].mostrar(El('main3'), null);\n"
        + "await espera();\n"
        + "console.log(JSON.stringify({ pedidas: pedidas, buzon: otro.innerHTML }));\n"
    )
    d = _correr(_guion(guion), tmp_path)
    rutas = [p["ruta"] for p in d["pedidas"]]
    assert "estado=ABIERTOS" in rutas[0] and "origen=HUMANO" in rutas[0]
    assert "estado=&" in rutas[1] and "origen=HUMANO" in rutas[1], "el filtro que se cambió"
    assert "estado=ABIERTOS" in rutas[2] and "origen=&" in rutas[2] + "&", "el Buzón, con los suyos"
    assert "estado=&" in rutas[3] and "origen=HUMANO" in rutas[3], (
        "y «Sugerencias» recuerda el suyo"
    )
    assert "bz-solo-equipo" not in d["buzon"]
    assert _sin_etiquetas(d["buzon"]).startswith("Buzón Lo que encontraron los bots")


@con_node
@pytest.mark.parametrize("rol", ["AUDITOR", "VISOR"])
def test_a_quien_no_es_de_coordinacion_le_dice_donde_ve_los_suyos(tmp_path, rol):
    """Con la dirección directa: no le pide nada al motor, y no lo manda a pedir
    un permiso que no es."""
    d = _correr(_guion(_abrir("admin-sugerencias", rol=rol) + _LO_QUE_SE_VE), tmp_path)
    assert d["pedidas"] == []
    assert _sin_etiquetas(d["cabeza"]) == (
        "Sugerencias Los reportes del equipo los atiende coordinación "
        "Los suyos los ve con el bombillo de arriba, en «Mis reportes»."
    )


# ─── Resolver, descartar, volver a abrir ───────────────────────────────────


@con_node
def test_la_ventana_de_resolver_le_habla_a_quien_atiende_un_reporte_del_equipo(tmp_path):
    """Decía «Si vuelve a aparecer, se reabre sola» y «PR #1096»: eso es de los
    avisos de los bots."""
    guion = (
        _abrir("admin-sugerencias")
        + "var b = El('boton'); b.atributos = { 'data-id': '11', 'data-accion': 'RESUELTA', 'data-equipo': '1' };\n"
        + "var lista = cont.querySelector('#bz-lista'); lista.listas['[data-accion]'] = [b];\n"
        + "pedidas.length = 0;\n"
        + "cont.querySelector('#bz-estado').onchange({ target: { value: 'ABIERTOS' } });\n"
        + "await espera(); await espera();\n"
        + "b.onclick();\n"
        + _LO_QUE_SE_VE
    )
    d = _correr(_guion(guion), tmp_path)
    (ventana,) = d["ventanas"]
    assert ventana["titulo"] == "Marcar como resuelto"
    texto = _sin_etiquetas(ventana["html"])
    assert texto.startswith("Qué se hizo. Quien lo reportó lo lee en «Mis reportes».")
    assert "se reabre sola" not in texto and "PR #" not in texto
    assert 'required minlength="4"' in ventana["html"], "la nota es obligatoria"
    assert ">Cancelar</button>" in ventana["html"]
    # Abrir la ventana no cambia nada: solo se leyó la lista.
    assert [p["metodo"] for p in d["pedidas"]] == ["GET"]


@con_node
def test_resolver_manda_la_nota_y_cancelar_no_manda_nada(tmp_path):
    """«Cancelar» no cancelaba: el reporte quedaba resuelto igual."""
    guion = (
        _abrir("admin-sugerencias")
        + "var b = El('boton'); b.atributos = { 'data-id': '11', 'data-accion': 'DESCARTADA', 'data-equipo': '1' };\n"
        + "cont.querySelector('#bz-lista').listas['[data-accion]'] = [b];\n"
        + "cont.querySelector('#bz-estado').onchange({ target: { value: 'ABIERTOS' } });\n"
        + "await espera(); await espera();\n"
        + "pedidas.length = 0;\n"
        # Primero «Cancelar».
        + "b.onclick();\n"
        + "var form = ventanas[0].cuerpo.querySelector('form');\n"
        + "form.querySelector('[data-cancelar]').onclick();\n"
        + "await espera();\n"
        + "var trasCancelar = pedidas.slice();\n"
        # Después, con la nota.
        + "b.onclick();\n"
        + "form = ventanas[1].cuerpo.querySelector('form');\n"
        + "form.nota = { value: '  Ya funciona así a propósito.  ' };\n"
        + "form.oyentes.submit({ preventDefault: function(){} });\n"
        + "await espera(); await espera();\n"
        + "console.log(JSON.stringify({ trasCancelar: trasCancelar, pedidas: pedidas, avisos: avisos,"
        + " cerradas: ventanas.map(function(v){ return v.cerrada; }) }));\n"
    )
    d = _correr(_guion(guion), tmp_path)
    assert d["trasCancelar"] == [], "«Cancelar» no le pide nada al motor"
    assert d["cerradas"] == [True, True]
    cambio = d["pedidas"][0]
    assert cambio == {
        "ruta": "/buzon/11",
        "metodo": "PUT",
        "cuerpo": {"estado": "DESCARTADA", "nota": "Ya funciona así a propósito."},
    }
    assert d["avisos"] == [{"texto": "Listo: quedó anotado con su nombre y la hora.", "tipo": "ok"}]


@con_node
def test_si_el_motor_no_deja_cerrar_la_ventana_dice_por_que_y_sigue_abierta(tmp_path):
    guion = (
        _abrir("admin-sugerencias")
        + "var b = El('boton'); b.atributos = { 'data-id': '11', 'data-accion': 'RESUELTA', 'data-equipo': '1' };\n"
        + "cont.querySelector('#bz-lista').listas['[data-accion]'] = [b];\n"
        + "cont.querySelector('#bz-estado').onchange({ target: { value: 'ABIERTOS' } });\n"
        + "await espera(); await espera();\n"
        + "FALLA['/buzon/11'] = 'Para resolver, descartar o verificar, escriba en la nota qué se hizo o por qué.';\n"
        + "b.onclick();\n"
        + "var form = ventanas[0].cuerpo.querySelector('form');\n"
        + "form.nota = { value: '' };\n"
        + "form.oyentes.submit({ preventDefault: function(){} });\n"
        + "await espera(); await espera();\n"
        + "var err = form.querySelector('.v2-error');\n"
        + "console.log(JSON.stringify({ texto: err.textContent, oculto: err.classList.contains('oculto'),"
        + " cerrada: ventanas[0].cerrada, boton: form.querySelector('[type=\"submit\"]').disabled, avisos: avisos }));\n"
    )
    d = _correr(_guion(guion), tmp_path)
    assert d["texto"] == (
        "Para resolver, descartar o verificar, escriba en la nota qué se hizo o por qué."
    )
    assert d["oculto"] is False and d["cerrada"] is False and d["boton"] is False
    assert d["avisos"] == []


@con_node
def test_volver_a_abrir_un_reporte_cerrado(tmp_path):
    guion = (
        _abrir("admin-sugerencias")
        + "var b = El('boton'); b.atributos = { 'data-id': '12', 'data-accion': 'ABIERTA', 'data-equipo': '1' };\n"
        + "cont.querySelector('#bz-lista').listas['[data-accion]'] = [b];\n"
        + "cont.querySelector('#bz-estado').onchange({ target: { value: '' } });\n"
        + "await espera(); await espera();\n"
        + "pedidas.length = 0;\n"
        + "b.onclick();\n"
        + "await espera(); await espera();\n"
        + _LO_QUE_SE_VE
    )
    d = _correr(_guion(guion), tmp_path)
    assert d["ventanas"] == [], "no pide nota: no abre ventana"
    assert d["pedidas"][0] == {
        "ruta": "/buzon/12",
        "metodo": "PUT",
        "cuerpo": {"estado": "ABIERTA", "nota": ""},
    }
    assert d["avisos"] == [{"texto": "Quedó abierto otra vez.", "tipo": "ok"}]
    assert d["pedidas"][1]["ruta"].startswith("/buzon?"), "y vuelve a leer la lista"


# ─── El bombillo en las pantallas nuevas, y «Mis reportes» ─────────────────


def test_el_bombillo_esta_arriba_en_la_pagina_nueva():
    """Solo estaba en las pantallas de siempre: en Inicio, la Bandeja o el Buzón
    no había cómo reportar."""
    m = re.search(r'<button class="hdr-btn hdr-icono" id="v2-reportar"[^>]*>', V2_HTML)
    assert m, "falta el bombillo en la barra de arriba"
    boton = m.group(0)
    assert 'title="Reportar un fallo o sugerir una mejora"' in boton
    assert 'aria-label="Reportar un fallo o sugerir una mejora"' in boton
    assert 'type="button"' in boton
    assert V2_HTML.index('id="v2-reportar"') < V2_HTML.index('id="v2-oscuro"')
    assert '<span data-icono="idea"></span>' in V2_HTML[m.end() : m.end() + 60]


def test_con_una_pantalla_de_siempre_a_la_vista_no_salen_dos_bombillos():
    """Adentro va el suyo: el de arriba se esconde mientras tanto."""
    mostrar = EMBEBIDAS[
        EMBEBIDAS.index("function mostrar(") : EMBEBIDAS.index("function esconder(")
    ]
    esconder = EMBEBIDAS[EMBEBIDAS.index("function esconder(") :]
    esconder = esconder[: esconder.index("\n  }\n") + 5]
    assert "document.body.classList.add('v2-con-marco');" in mostrar
    assert "document.body.classList.remove('v2-con-marco');" in esconder
    assert "body.v2-con-marco #v2-reportar { display: none; }" in CSS


@con_node
def test_el_bombillo_abre_la_ventana_de_reportar(tmp_path):
    guion = (
        "botonDeArriba.onclick();\n"
        "var v = ventanas[0];\n"
        "console.log(JSON.stringify({ titulo: v.titulo, html: v.cuerpo.innerHTML,\n"
        "  formulario: v.cuerpo.querySelector('[data-rp-cuerpo]').innerHTML,\n"
        "  activa: v.cuerpo.listas['.rp-pestana'].map(function(p){ return [p.atributos['data-rp'], p.classList.contains('activa'), p.atributos['aria-selected']]; }),\n"
        "  pedidas: pedidas, deV2: typeof V2.reportar }));\n"
    )
    d = _correr(_guion(guion), tmp_path)
    assert d["titulo"] == "Reportar un fallo o sugerir una mejora"
    assert d["deV2"] == "function"
    assert ">Reportar</button>" in d["html"] and ">Mis reportes</button>" in d["html"]
    assert d["activa"] == [["nuevo", True, "true"], ["mios", False, "false"]]
    f = d["formulario"]
    assert re.findall(r'name="tipo" value="([A-Z]+)"', f) == ["BUG", "MEJORA", "IDEA", "OTRO"]
    assert [_sin_etiquetas(x) for x in re.findall(r"<label><input[^>]*>([^<]*)</label>", f)] == [
        "Fallo",
        "Mejora",
        "Idea",
        "Otro",
    ]
    assert 'name="titulo" type="text" required minlength="4" maxlength="200"' in f
    assert 'name="descripcion" required minlength="10" maxlength="5000"' in f
    assert "Se guarda con su nombre y la pantalla en la que está." in f
    assert d["pedidas"] == [], "abrir la ventana no le pide nada al motor"


_LLENAR = """
botonDeArriba.onclick();
var v = ventanas[0];
var cuerpo = v.cuerpo.querySelector('[data-rp-cuerpo]');
var form = cuerpo.querySelector('form');
form.titulo = El('titulo'); form.descripcion = El('descripcion'); form.tipo = { value: 'MEJORA' };
"""


@con_node
@pytest.mark.parametrize(
    "titulo, descripcion, aviso",
    [
        ("        ", "Una descripción suficiente.", "El título necesita al menos 4 letras."),
        ("  ab ", "Una descripción suficiente.", "El título necesita al menos 4 letras."),
        ("Un título bueno", "   corta   ", "Cuente qué pasó con al menos 10 letras."),
    ],
)
def test_no_se_envia_un_reporte_vacio(tmp_path, titulo, descripcion, aviso):
    """Un título de solo espacios pasaba."""
    guion = (
        _LLENAR
        + f"form.titulo.value = {json.dumps(titulo)}; form.descripcion.value = {json.dumps(descripcion)};\n"
        + "form.oyentes.submit({ preventDefault: function(){} });\n"
        + "await espera();\n"
        + "var err = form.querySelector('.v2-error');\n"
        + "console.log(JSON.stringify({ texto: err.textContent, oculto: err.classList.contains('oculto'), pedidas: pedidas }));\n"
    )
    d = _correr(_guion(guion), tmp_path)
    assert d == {"texto": aviso, "oculto": False, "pedidas": []}


@con_node
def test_al_enviar_manda_el_reporte_limpio_y_pasa_a_mis_reportes(tmp_path):
    mios = {
        "total": 1,
        "items": [
            {
                "id": 5,
                "creado_en": "2026-11-13T15:41:00+00:00",
                "tipo": "MEJORA",
                "titulo": "Que la bandeja recuerde el filtro",
                "descripcion": "Cada vez toca volver a escogerlo.",
                "estado": "ABIERTA",
                "estado_en_claro": "Abierta",
                "seguimiento": [],
            }
        ],
    }
    guion = (
        f"RESPUESTAS['/sugerencias/yo'] = {json.dumps(mios)};\n"
        + "location.pathname = '/'; location.hash = '#/bandeja?' + new Array(200).join('x');\n"
        + _LLENAR
        + "form.titulo.value = '  Que la bandeja recuerde el filtro  ';\n"
        + "form.descripcion.value = '\\n Cada vez toca volver a escogerlo. \\n';\n"
        + "form.oyentes.submit({ preventDefault: function(){} });\n"
        + "await espera(); await espera(); await espera();\n"
        + "console.log(JSON.stringify({ pedidas: pedidas, avisos: avisos, cuerpo: cuerpo.innerHTML,\n"
        + "  activa: v.cuerpo.listas['.rp-pestana'].map(function(p){ return p.classList.contains('activa'); }) }));\n"
    )
    d = _correr(_guion(guion), tmp_path)
    envio, lectura = d["pedidas"]
    assert envio["ruta"] == "/sugerencias" and envio["metodo"] == "POST"
    assert envio["cuerpo"]["tipo"] == "MEJORA"
    assert envio["cuerpo"]["titulo"] == "Que la bandeja recuerde el filtro"
    assert envio["cuerpo"]["descripcion"] == "Cada vez toca volver a escogerlo."
    assert envio["cuerpo"]["pagina"].startswith("/#/bandeja?xxx")
    assert len(envio["cuerpo"]["pagina"]) == 120, "la columna guarda 120 letras"
    assert lectura == {"ruta": "/sugerencias/yo", "metodo": "GET", "cuerpo": None}
    assert d["avisos"] == [
        {"texto": "Reporte enviado. Lo puede seguir en «Mis reportes».", "tipo": "ok"}
    ]
    assert d["activa"] == [False, True]
    texto = _sin_etiquetas(d["cuerpo"])
    assert "Que la bandeja recuerde el filtro" in texto
    assert texto.endswith("Todavía no le han contestado.")


@con_node
def test_si_el_motor_rechaza_el_reporte_se_dice_y_se_puede_corregir(tmp_path):
    guion = (
        "FALLA['/sugerencias'] = 'La descripción no puede pasar de 5.000 letras.';\n"
        + _LLENAR
        + "form.titulo.value = 'Un título bueno'; form.descripcion.value = 'Una descripción suficiente.';\n"
        + "var boton = form.querySelector('[type=\"submit\"]');\n"
        + "form.oyentes.submit({ preventDefault: function(){} });\n"
        + "await espera(); await espera();\n"
        + "var err = form.querySelector('.v2-error');\n"
        + "console.log(JSON.stringify({ texto: err.textContent, oculto: err.classList.contains('oculto'),"
        + " boton: boton.disabled, avisos: avisos }));\n"
    )
    d = _correr(_guion(guion), tmp_path)
    assert d == {
        "texto": "La descripción no puede pasar de 5.000 letras.",
        "oculto": False,
        "boton": False,
        "avisos": [],
    }


@con_node
def test_mis_reportes_muestra_lo_que_le_contestaron(tmp_path):
    mios = {
        "total": 60,
        "items": [
            {
                "id": 9,
                "creado_en": "2026-11-12T22:41:00+00:00",
                "tipo": "BUG",
                "titulo": "No deja guardar <b>la glosa</b>",
                "descripcion": "Sale un error al guardar.",
                "estado": "RESUELTA",
                "estado_en_claro": "Resuelta",
                "seguimiento": [
                    {
                        "cuando": "12/11/2026 17:50",
                        "que_paso": "En revisión",
                        "quien": "Administración de Prueba",
                        "nota": "",
                    },
                    {
                        "cuando": "13/11/2026 08:05",
                        "que_paso": "Resuelta",
                        "quien": "el equipo",
                        "nota": "Se corrigió en la versión de hoy.",
                    },
                    {
                        "cuando": "13/11/2026 09:00",
                        "que_paso": "",
                        "quien": "",
                        "nota": "Volvió a aparecer: se reabrió.",
                    },
                ],
            },
            {
                "id": 8,
                "creado_en": "2026-11-11T15:00:00+00:00",
                "tipo": "IDEA",
                "titulo": "",
                "descripcion": "Una idea sin título.",
                "estado": "ABIERTA",
                "estado_en_claro": "Abierta",
                "seguimiento": [],
            },
        ],
    }
    guion = (
        f"RESPUESTAS['/sugerencias/yo'] = {json.dumps(mios)};\n"
        + "V2.reportar(true);\n"
        + "await espera(); await espera();\n"
        + "var v = ventanas[0];\n"
        + "console.log(JSON.stringify({ html: v.cuerpo.querySelector('[data-rp-cuerpo]').innerHTML, pedidas: pedidas }));\n"
    )
    d = _correr(_guion(guion), tmp_path)
    assert [p["ruta"] for p in d["pedidas"]] == ["/sugerencias/yo"]
    html = d["html"]
    assert "Tiene 60 reportes. Aquí van los 2 más recientes." in _sin_etiquetas(html)
    primero, segundo = html.split('<article class="rp-item">')[1:]
    assert "&lt;b&gt;la glosa&lt;/b&gt;" in primero, "lo que escribe la gente va como texto"
    pasos = [_sin_etiquetas(p) for p in re.findall(r"<li>(.*?)</li>", primero)]
    assert pasos == [
        "12/11/2026 17:50 · En revisión por Administración de Prueba",
        "13/11/2026 08:05 · Resuelta por el equipo: Se corrigió en la versión de hoy.",
        "13/11/2026 09:00 · Volvió a aparecer: se reabrió.",
    ]
    assert "(sin título)" in segundo
    assert "Todavía no le han contestado." in segundo
    assert "@" not in html


@con_node
def test_mis_reportes_sin_nada_y_con_el_motor_caido(tmp_path):
    guion = (
        "RESPUESTAS['/sugerencias/yo'] = { total: 0, items: [] };\n"
        "V2.reportar(true);\n"
        "await espera(); await espera();\n"
        "var vacio = ventanas[0].cuerpo.querySelector('[data-rp-cuerpo]').innerHTML;\n"
        "FALLA['/sugerencias/yo'] = 'No hay conexión con el motor.';\n"
        "V2.reportar(true);\n"
        "await espera(); await espera();\n"
        "console.log(JSON.stringify({ vacio: vacio, caido: ventanas[1].cuerpo.querySelector('[data-rp-cuerpo]').innerHTML }));\n"
    )
    d = _correr(_guion(guion), tmp_path)
    assert _sin_etiquetas(d["vacio"]) == (
        "Todavía no ha reportado nada Lo que reporte queda aquí, con lo que le contesten."
    )
    assert "No hay conexión con el motor." in d["caido"]


# ─── La página de siempre ──────────────────────────────────────────────────


def _funcion(nombre: str) -> str:
    m = re.search(r"(?:async )?function " + re.escape(nombre) + r"\s*\([^)]*\)\s*\{", CLASICA)
    assert m, f"no está la función {nombre}"
    return CLASICA[m.start() : CLASICA.index("\n}\n", m.end()) + 3]


_CLASICA = """
function escHtml(v){ if(v===null||v===undefined) return '';
  return String(v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'); }
function fmtFecha(t){ return 'el ' + String(t).slice(0, 16); }
function authH(){ return { Authorization: 'x' }; }
var toasts = [];
function toast(a, b, c){ toasts.push([a, b, c]); }
var pedidas = [];
var CONTESTA = { ok: true, status: 200, cuerpo: {} };
async function fetch(url, o){
  pedidas.push({ url: url, metodo: (o && o.method) || 'GET', cuerpo: o && o.body ? JSON.parse(o.body) : null });
  return { ok: CONTESTA.ok, status: CONTESTA.status, json: async function(){ return CONTESTA.cuerpo; }, text: async function(){ return JSON.stringify(CONTESTA.cuerpo); } };
}
var cajas = {};
var document = { getElementById: function(id){ return cajas[id] || (cajas[id] = { innerHTML: '', value: '', style: {}, disabled: false, textContent: '' }); },
  querySelector: function(){ return { value: 'BUG' }; } };
var window = { location: { pathname: '/clasica', hash: '#mis-glosas' } };
var cargadas = 0;
async function cargarPanelSugerencias(){ cargadas++; }
function cerrarModalSugerencia(){ cajas.cerrado = true; }
"""


@con_node
@pytest.mark.parametrize("estado", ["RESUELTA", "DESCARTADA"])
def test_en_la_pantalla_vieja_cancelar_cancela(tmp_path, estado):
    """Se tocó «Cancelar» y quedó «RESUELTA»."""
    guion = (
        _CLASICA
        + _funcion("_expPorQueNo")
        + _funcion("triagearSugerencia")
        + "var preguntas = [];\n"
        + "function prompt(t){ preguntas.push(t); return null; }\n"
        + "(async function(){\n"
        + f"  await triagearSugerencia(7, {json.dumps(estado)});\n"
        + "  console.log(JSON.stringify({ pedidas: pedidas, toasts: toasts, preguntas: preguntas, cargadas: cargadas }));\n"
        + "})();\n"
    )
    d = _correr(guion, tmp_path)
    assert d["pedidas"] == [] and d["toasts"] == [] and d["cargadas"] == 0
    assert d["preguntas"] == [
        "Qué se hizo:" if estado == "RESUELTA" else "Por qué no hay que hacer nada:"
    ]


@con_node
def test_en_la_pantalla_vieja_el_motivo_del_motor_se_muestra(tmp_path):
    """Decía «No se pudo actualizar» y nada más."""
    guion = (
        _CLASICA
        + _funcion("_expPorQueNo")
        + _funcion("triagearSugerencia")
        + "function prompt(){ return ''; }\n"
        + "CONTESTA = { ok: false, status: 400, cuerpo: { detail: 'Para resolver, descartar o verificar, escriba en la nota qué se hizo o por qué.' } };\n"
        + "(async function(){\n"
        + "  await triagearSugerencia(7, 'RESUELTA');\n"
        + "  console.log(JSON.stringify({ pedidas: pedidas, toasts: toasts, cargadas: cargadas }));\n"
        + "})();\n"
    )
    d = _correr(guion, tmp_path)
    assert d["pedidas"] == [
        {
            "url": "/admin/sugerencias/7",
            "metodo": "PUT",
            "cuerpo": {"estado": "RESUELTA", "nota_admin": None},
        }
    ]
    assert d["toasts"] == [
        [
            "No se cambió",
            "Para resolver, descartar o verificar, escriba en la nota qué se hizo o por qué.",
            "error",
        ]
    ]
    assert d["cargadas"] == 0


def test_desde_adentro_la_pantalla_vieja_lleva_a_la_nueva():
    """La página de siempre ya no pinta su «Sugerencias» dentro de la nueva."""
    tab = _funcion("tab")
    lleva = "if(id === 'admin-sugerencias' && window.EMBEBIDA && EMBEBIDA.activa){ EMBEBIDA.ir('/#admin-sugerencias'); return; }"
    assert lleva in tab
    # Antes de tocar nada de la pantalla: ni el panel ni el menú.
    assert tab.index(lleva) < tab.index("classList")


def test_la_ventana_de_siempre_tiene_mis_reportes_y_tope_de_largo():
    i = CLASICA.index('id="fb-desc"')
    assert 'maxlength="5000"' in CLASICA[i : i + 200]
    assert 'onclick="verMisReportes()"' in CLASICA and 'id="fb-ver-mios"' in CLASICA
    assert '<div id="fb-mios"' in CLASICA
    assert "Se guarda con su nombre y la pantalla en la que está." in CLASICA
    assert "Se enviará junto con la página actual y su sesión" not in CLASICA


@con_node
def test_la_ventana_de_siempre_manda_la_glosa_abierta_y_avisa_donde_seguirlo(tmp_path):
    """El enlace «glosa #…» nunca salía: la ventana no mandaba la glosa."""
    guion = (
        _CLASICA
        + _funcion("_expPorQueNo")
        + _funcion("enviarSugerencia")
        + "var CURRENT_GLOSA_ID = '7913';\n"
        + "cajas['fb-titulo'] = { value: '  No deja guardar  ' };\n"
        + "cajas['fb-desc'] = { value: ' Sale un error al guardar la glosa. ' };\n"
        + "window.location.hash = '#analizar?' + new Array(200).join('y');\n"
        + "CONTESTA = { ok: true, status: 201, cuerpo: { id: 1 } };\n"
        + "(async function(){\n"
        + "  await enviarSugerencia();\n"
        + "  console.log(JSON.stringify({ pedidas: pedidas, toasts: toasts, cerrado: !!cajas.cerrado }));\n"
        + "})();\n"
    )
    d = _correr(guion, tmp_path)
    (envio,) = d["pedidas"]
    assert envio["url"] == "/sugerencias" and envio["metodo"] == "POST"
    assert envio["cuerpo"]["glosa_id"] == 7913
    assert envio["cuerpo"]["titulo"] == "No deja guardar"
    assert len(envio["cuerpo"]["pagina"]) == 120
    assert d["toasts"] == [
        ["Reporte enviado", "Lo puede seguir con el bombillo, en «Mis reportes».", "success"]
    ]
    assert d["cerrado"] is True


@con_node
def test_la_ventana_de_siempre_dice_por_que_no_se_envio(tmp_path):
    guion = (
        _CLASICA
        + _funcion("_expPorQueNo")
        + _funcion("enviarSugerencia")
        + "cajas['fb-titulo'] = { value: 'Un título bueno' };\n"
        + "cajas['fb-desc'] = { value: 'Una descripción suficiente.' };\n"
        + "CONTESTA = { ok: false, status: 500, cuerpo: {} };\n"
        + "(async function(){\n"
        + "  await enviarSugerencia();\n"
        + "  console.log(JSON.stringify({ toasts: toasts, cerrado: !!cajas.cerrado }));\n"
        + "})();\n"
    )
    d = _correr(guion, tmp_path)
    assert d["cerrado"] is False, "no se cierra: lo escrito no se pierde"
    (aviso,) = d["toasts"]
    assert aviso[0] == "No se envió" and aviso[2] == "error"
    assert aviso[1].startswith("No se pudo enviar el reporte: el motor tuvo un problema por dentro")


@con_node
def test_mis_reportes_en_la_ventana_de_siempre(tmp_path):
    datos = {
        "total": 3,
        "items": [
            {
                "id": 9,
                "creado_en": "2026-11-12T22:41:00+00:00",
                "titulo": "No deja <i>guardar</i>",
                "estado": "RESUELTA",
                "estado_en_claro": "Resuelta",
                "seguimiento": [
                    {
                        "cuando": "13/11/2026 08:05",
                        "que_paso": "Resuelta",
                        "quien": "Administración de Prueba",
                        "nota": "Corregido.",
                    }
                ],
            },
            {
                "id": 8,
                "creado_en": None,
                "titulo": "",
                "estado": "ABIERTA",
                "estado_en_claro": "Abierta",
                "seguimiento": [],
            },
        ],
    }
    guion = (
        _CLASICA
        + _funcion("misReportesHtml")
        + f"console.log(JSON.stringify({{ lleno: misReportesHtml({json.dumps(datos)}), vacio: misReportesHtml({{ total: 0, items: [] }}), nada: misReportesHtml(null) }}));\n"
    )
    d = _correr(guion, tmp_path)
    texto = _sin_etiquetas(d["lleno"])
    assert texto.startswith("Tiene 3 reportes. Aquí van los 2 más recientes.")
    assert "Resuelta · el 2026-11-12T22:41" in texto
    assert "13/11/2026 08:05 · Resuelta por Administración de Prueba: Corregido." in texto
    assert "&lt;i&gt;guardar&lt;/i&gt;" in d["lleno"]
    assert "Abierta · — (sin título) Todavía no le han contestado." in texto
    for sin_nada in (d["vacio"], d["nada"]):
        assert _sin_etiquetas(sin_nada) == (
            "Todavía no ha reportado nada. Lo que reporte queda aquí, con lo que le contesten."
        )
