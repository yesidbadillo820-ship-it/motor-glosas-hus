"""Las pantallas del Mando ejecutivo y del Tablero, después de la prueba en vivo
de «7 · Informes» (11-11-2026).

Yesid: «y sigue con las correciones y mejoras y si algo me recomeindas hazlo de
la mejor manera».

Las cifras se prueban en `tests/test_api/test_mando_ejecutivo.py` y en
`tests/test_api/test_tablero_cuenta_como_gestion.py`. Aquí se cuida lo que se ve:
· el Mando pide una sola foto y, si no carga, lo dice (antes las tarjetas se
  quedaban con una raya y nadie avisaba);
· el nombre de un gestor o de una entidad sale como texto, nunca como código;
· sin nada decidido la efectividad es una raya, no 100 %;
· «Export ERP», «Auto-balancear» y las «recomendaciones automáticas» ya no están;
· al rol que no puede ver algo no se le pide: pedirlo le sacaba un aviso rojo.

Las funciones se toman de la página tal cual están y se corren con Node, con una
pantalla de mentiras: así la prueba falla si la función cambia, no si cambia un
comentario.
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

# Un nombre escrito para hacer daño: si se pega como HTML, corre.
MALO = '<img src=x onerror=alert(1)> "Ñ" & CÍA'
MALO_COMO_TEXTO = "&lt;img src=x onerror=alert(1)&gt; &quot;Ñ&quot; &amp; CÍA"


def _funcion(nombre: str) -> str:
    """La función de la página. Si está dos veces, la última: es la que usa el
    navegador (pasa con `escHtml`)."""
    i = HTML.rindex(f"function {nombre}(")
    inicio = i - 6 if HTML[i - 6 : i] == "async " else i
    fin_del_renglon = HTML.index("\n", i)
    if HTML[i:fin_del_renglon].rstrip().endswith("}"):  # de un solo renglón
        return HTML[inicio:fin_del_renglon] + "\n"
    return HTML[inicio : HTML.index("\n}\n", i) + 3]


def _variable(nombre: str) -> str:
    i = HTML.index(f"\nvar {nombre} = ") + 1
    fin_del_renglon = HTML.index("\n", i)
    if HTML[i:fin_del_renglon].rstrip().endswith(";"):
        return HTML[i:fin_del_renglon] + "\n"
    return HTML[i : HTML.index("\n];\n", i) + 4]


def _lo_que_se_lee(html: str) -> str:
    """El texto que queda en pantalla: sin las etiquetas ni lo que llevan dentro."""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def _panel(ident: str) -> str:
    """El HTML de un panel de la página de siempre, hasta el panel siguiente."""
    i = HTML.index(f'<div class="panel" id="{ident}">')
    return HTML[i : HTML.index('<div class="panel" id="', i + 10)]


# La pantalla de mentiras: guarda lo que la página escribe en cada casilla, lo
# que le pide al motor y los avisos que saca.
_PANTALLA = r"""
const pedidos = [], avisos = [], toasts = [], graficas = [];
const nodos = {}, AUSENTES = new Set();
function nodo(id){
  if(!nodos[id]){
    const clases = new Set();
    nodos[id] = {id: id, textContent: '', innerHTML: '', value: '', style: {}, options: [], checked: true, _attrs: {},
      classList: {add: c => clases.add(c), remove: c => clases.delete(c), contains: c => clases.has(c)},
      setAttribute(k, v){ this._attrs[k] = String(v); },
      getAttribute(k){ return this._attrs[k]; },
      hasAttribute(k){ return k in this._attrs; }};
  }
  return nodos[id];
}
const delCuerpo = new Set();
const document = {
  hidden: false,
  getElementById: id => (AUSENTES.has(id) ? null : nodo(id)),
  body: {classList: {add: c => delCuerpo.add(c), remove: c => delCuerpo.delete(c), contains: c => delCuerpo.has(c)}},
  addEventListener(){},
};
const miles = v => String(Math.round(Number(v) || 0)).replace(/\B(?=(\d{3})+(?!\d))/g, '.');
const window = {
  USER_ROL: 'COORDINADOR',
  SDS_FMT: {cop: v => '$ ' + miles(v), num: miles, fecha: v => 'el ' + v},
  open(){ return null; }, addEventListener(){}, removeEventListener(){},
};
function authH(){ return {}; }
function avisarNoCargo(queCosa){ avisos.push(queCosa); }
function toast(titulo, texto, tipo){ toasts.push([titulo, texto, tipo]); }
function mkChart(id, tipo, etiquetas, series){
  graficas.push({id: id, tipo: tipo, etiquetas: etiquetas,
    series: series.map(s => ({nombre: s.label, datos: s.data, color: s.backgroundColor}))});
}
function _servidorNoDisponible(estado){ return estado === 502 || estado === 503; }
let RESPUESTAS = {};   // la ruta, sin lo que va después del «?»
async function fetch(url, opciones){
  pedidos.push({url: url, metodo: (opciones && opciones.method) || 'GET',
                cuerpo: opciones && opciones.body ? JSON.parse(opciones.body) : null});
  let r = RESPUESTAS[url.split('?')[0]];
  if(r === 'CAIDO') throw new Error('sin red');
  if(!r) r = {status: 404, json: {}};
  const estado = r.status || 200;
  return {status: estado, ok: estado >= 200 && estado < 300,
          json: async () => r.json, text: async () => r.text || ''};
}
const casilla = id => nodo(id).textContent;
const caja = id => nodo(id).innerHTML;
"""

_DE_TODOS = ("escHtml", "cop", "fmtNum", "fmtCOP", "fmtFecha", "_respuestaSinExplicacion")


def _correr(
    funciones: tuple[str, ...],
    escenario: str,
    variables: tuple[str, ...] = (),
    antes: str = "",
):
    """Corre `escenario` con las funciones de la página. Lo de `antes` (lo que la
    página da por hecho: otras funciones, variables) va al nivel de la página;
    dentro del escenario las funciones de la página no lo verían."""
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    guion = (
        _PANTALLA
        + antes
        + "".join(_variable(v) for v in variables)
        + "".join(_funcion(f) for f in _DE_TODOS + funciones)
        + "(async function(){\n"
        + escenario
        + "\n})().catch(e => { console.error(e); process.exit(1); });"
    )
    r = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=60, encoding="utf-8"
    )
    assert r.returncode == 0, r.stderr[-3000:]
    return json.loads(r.stdout)


# ═══════════════════════════ El Mando ejecutivo ═══════════════════════════

_DEL_MANDO = (
    "_mandoPct",
    "_mandoGlosas",
    "_mandoDia",
    "_mandoHora",
    "_mandoTexto",
    "_mandoHtml",
    "_mandoVacio",
    "_mandoMas",
    "_mandoError",
    "_mandoNoCargo",
    "pintarMando",
    "loadMando",
)
_ESTADO_DEL_MANDO = (
    "var MANDO_FOTO = null, MANDO_FALLANDO = false;\n"
    "function loadMandoVacaciones(){}\nfunction loadMandoIAPorUsuario(){}\n"
)

_FOTO = {
    "cuando": "2026-11-11T15:04:00+00:00",
    "mes": {
        "desde": "2026-11-01",
        "hasta": "2026-11-11",
        "glosas": 786,
        "glosado": 1606715238,
        "recuperado": 950000000,
        "aceptado": 0,
        "efectividad_pct": 62.5,
        "anuladas": 3,
    },
    "cargadas_hoy": 12,
    "plazos": {
        "abiertas": 3903,
        "valor_abiertas": 5000000,
        "por_vencer": 152,
        "valor_por_vencer": 2000000,
        "vencidas": 3590,
        "valor_vencidas": 3000000,
        "umbral_dias": 3,
    },
    "sin_contestar": {"glosas": 3903, "valor": 5000000},
    "avisos": [{"nivel": "critica", "titulo": MALO, "texto": MALO}],
    "por_estado": [
        {"estado": "RADICADA", "nombre": MALO, "glosas": 2, "valor": 100, "mas_vieja_dias": 1}
    ],
    "por_gestor": [
        {
            "clave": MALO,
            "gestor": MALO,
            "abiertas": 5,
            "valor": 100,
            "sin_contestar": 5,
            "criticas": 1,
            "vencidas": 2,
        },
        {
            "clave": "al-dia@ejemplo.test",
            "gestor": "Persona al día",
            "abiertas": 4,
            "valor": 50,
            "sin_contestar": 0,
            "criticas": 0,
            "vencidas": 0,
        },
    ],
    "total_gestores": 19,
    "sin_gestor": {"abiertas": 7, "valor": 10, "sin_contestar": 7},
    "sin_entrar": [
        {
            "clave": "a",
            "gestor": MALO,
            "sin_contestar": 3,
            "dias_sin_entrar": None,
            "ultima_vez": None,
        }
    ],
    "total_sin_entrar": 1,
    "dias_sin_entrar": 3,
    "viejas": [
        {
            "id": 41,
            "entidad": MALO,
            "factura": MALO,
            "codigo": MALO,
            "gestor": MALO,
            "valor": 9,
            "hace_dias": 30,
        }
    ],
    "total_viejas": 3459,
    "dias_de_vieja": 7,
    "alto_valor": [
        {
            "id": 1,
            "entidad": "UNA",
            "factura": "F1",
            "codigo": "TA0801",
            "gestor": None,
            "valor": 5000000,
            "dias_habiles": -3,
        },
        {
            "id": 2,
            "entidad": "DOS",
            "factura": "F2",
            "codigo": "SO0101",
            "gestor": "G",
            "valor": 4000000,
            "dias_habiles": 0,
        },
        {
            "id": 3,
            "entidad": "TRES",
            "factura": "",
            "codigo": "",
            "gestor": "G",
            "valor": 3000000,
            "dias_habiles": 1,
        },
    ],
    "total_alto_valor": 588,
    "valor_alto": 1000000,
    "decisiones_del_mes": {
        "decisiones": 156,
        "recuperaron": [{"gestor": MALO, "levantadas": 4, "decisiones": 9, "recuperado": 77}],
        "ratifican": [
            {"entidad": MALO, "ratificadas": 6, "decisiones": 8, "ratificadas_pct": 75.0}
        ],
        "minimo_de_decisiones": 5,
    },
}


def _pintar_mando(foto: dict) -> dict:
    return _correr(
        _DEL_MANDO,
        f"pintarMando({json.dumps(foto)});\n"
        + "const salida = {};\n"
        + "Object.keys(nodos).forEach(k => { salida[k] = "
        + "{texto: nodos[k].textContent, html: nodos[k].innerHTML, ver: nodos[k].style.display}; });\n"
        + "console.log(JSON.stringify(salida));",
        antes=_ESTADO_DEL_MANDO,
    )


def test_el_mando_pide_una_sola_foto():
    assert HTML.count("fetch('/dashboard-ejecutivo/vivo'") == 1
    for vieja in ("/dashboard-ejecutivo/operacion", "/dashboard-ejecutivo/detector-actividad"):
        assert vieja not in HTML, f"la página todavía pide {vieja}, que ya no existe"


def test_el_mando_solo_se_pide_estando_en_el():
    # Antes se pedía al abrir cualquier pantalla: ocho consultas que no tenían
    # que ver. Ahora, al entrar, con «Actualizar», después de «Pasar a otro» y
    # cada 30 segundos mientras esté a la vista.
    llamadas = [
        ln.strip()
        for ln in HTML.splitlines()
        if "loadMando()" in ln and "function loadMando" not in ln
    ]
    assert len(llamadas) == 5, llamadas
    assert any(ln.startswith("if(id==='mando'){ loadMando(); }") for ln in llamadas)
    assert any("activeId === 'p-mando'" in ln for ln in llamadas)
    refresco = _funcion("startMandoAutoRefresh")
    assert "visible.classList.contains('active')" in refresco and "!document.hidden" in refresco


@pytest.mark.parametrize(
    "resto",
    [
        "autoBalancearCarga",
        "exportarERP",
        "loadOperacion",
        "loadMandoDetector",
        "/export/erp",
        "bulk/auto-asignar",
        "renderAPRecos",
        'id="ap-recos"',
        "_apPctClass",
    ],
)
def test_no_queda_nada_de_lo_que_se_apago(resto):
    assert resto not in HTML


def test_cada_casilla_que_pinta_el_mando_esta_en_la_pagina_una_sola_vez():
    pinta = _funcion("pintarMando")
    ids = set(re.findall(r"_mando(?:Texto|Html)\('([a-z-]+)'", pinta))
    ids |= {"mando-error", "mando-ts", "mando-auto", "mando-badge", "mando-ia-usuarios"}
    assert len(ids) >= 28, sorted(ids)
    for ident in sorted(ids):
        veces = HTML.count(f'id="{ident}"')
        assert veces == 1, f"{ident}: {veces} veces"


def test_el_mando_pinta_las_cifras_de_la_foto():
    s = _pintar_mando(_FOTO)
    assert s["mando-mes-rango"]["texto"] == "(del 01/11/2026 al 11/11/2026)"
    assert s["mando-glosado"]["texto"] == "$ 1.606.715.238"
    assert s["mando-glosado-sub"]["texto"] == "786 glosas que llegaron este mes"
    assert s["mando-rec"]["texto"] == "$ 950.000.000"
    assert s["mando-efec"]["texto"] == "62,5 %"
    assert s["mando-efec-sub"]["texto"] == "recuperado sobre lo ya decidido"
    assert s["mando-sin"]["texto"] == "3.903"
    assert s["mando-crit"]["texto"] == "152"
    assert s["mando-crit-sub"]["texto"] == "a 3 días hábiles o menos · $ 2.000.000"
    assert s["mando-venc"]["texto"] == "3.590"
    assert s["mando-abiertas"]["texto"] == "3.903"
    assert s["mando-hoy"]["texto"] == "12"
    assert s["mando-anuladas"]["texto"] == " (3 glosas de este mes)"
    assert "Se muestran 2 de 19 gestores." in s["mando-gestores"]["html"]
    assert "Se muestran 1 de 3.459 glosas, las más viejas primero." in s["mando-viejas"]["html"]
    assert s["mando-alto-titulo"]["texto"].startswith("Alto valor en riesgo: de $ 1.000.000 o más")


def test_sin_nada_decidido_la_efectividad_es_una_raya():
    foto = json.loads(json.dumps(_FOTO))
    foto["mes"]["efectividad_pct"] = None
    foto["mes"]["anuladas"] = 0
    s = _pintar_mando(foto)
    assert s["mando-efec"]["texto"] == "—"
    assert s["mando-efec-sub"]["texto"] == "todavía no hay nada decidido este mes"
    assert s["mando-anuladas"]["texto"] == ""


def test_un_nombre_con_signos_sale_como_texto_en_todo_el_mando():
    s = _pintar_mando(_FOTO)
    cajas = (
        "mando-avisos",
        "mando-estados",
        "mando-gestores",
        "mando-recuperaron",
        "mando-ratifican",
        "mando-sin-entrar",
        "mando-viejas",
    )
    for c in cajas:
        html = s[c]["html"]
        assert "<img" not in html, f"{c} pegó el nombre como código"
        assert MALO_COMO_TEXTO in html, f"{c} no muestra el nombre"
    # Tampoco dentro de los atributos del botón: unas comillas lo rompían.
    assert f'data-mando-pasar="{MALO_COMO_TEXTO}"' in s["mando-gestores"]["html"]
    assert f'data-mando-nombre="{MALO_COMO_TEXTO}"' in s["mando-gestores"]["html"]
    assert "onclick" not in s["mando-gestores"]["html"]


def test_pasar_a_otro_sale_solo_a_quien_tiene_glosas_sin_contestar():
    html = _pintar_mando(_FOTO)["mando-gestores"]["html"]
    assert html.count("data-mando-pasar=") == 1
    assert 'data-mando-cuantas="5"' in html
    fila_al_dia = html[html.index("Persona al día") :]
    assert "data-mando-pasar" not in fila_al_dia
    # Lo que no tiene gestor se dice, y dónde se asigna.
    assert "7 glosas sin contestar no tienen gestor" in html and "«Reasignar»" in html
    # Críticas y vencidas salen de otra cuenta (la de Vencimientos): se dice,
    # porque sin eso «31 vencidas de 30 abiertas» parece un error.
    assert "Por eso una persona puede tener más vencidas que abiertas." in html


def test_el_plazo_del_alto_valor_se_dice_en_palabras():
    html = _pintar_mando(_FOTO)["mando-alto-valor"]["html"]
    assert "vencida hace 3 días hábiles" in html
    assert "vence hoy" in html
    assert "queda 1 día hábil" in html
    # Sin factura, sin código y sin gestor se dice; no sale «null» ni un hueco.
    assert "sin factura" in html and "sin código" in html and "sin gestor" in html
    assert "null" not in html and "undefined" not in html
    assert html.count('data-mando-glosa="') == 3
    # La factura va primero: si el renglón no cabe, se corta el final del nombre
    # de la entidad y no el número de la factura («HUS000…» no decía nada).
    assert "<b>F1 · UNA</b>" in html and "<b>sin factura · TRES</b>" in html
    assert 'title="Abrir la glosa · F2 · DOS"' in html


def test_quien_nunca_ha_entrado_no_sale_con_un_numero_de_dias():
    html = _pintar_mando(_FOTO)["mando-sin-entrar"]["html"]
    assert "nunca ha entrado" in html and "null" not in html


def test_sin_avisos_lo_dice_y_esconde_el_numero_del_menu():
    foto = json.loads(json.dumps(_FOTO))
    foto["avisos"] = []
    s = _pintar_mando(foto)
    assert "Sin vencidas ni críticas" in s["mando-avisos"]["html"]
    assert s["mando-badge"]["ver"] == "none"
    con = _pintar_mando(_FOTO)
    assert con["mando-badge"]["texto"] == "1" and con["mando-badge"]["ver"] == "inline-flex"


def test_con_todo_vacio_cada_caja_dice_que_no_hay_nada():
    vacia = {"cuando": "2026-11-11T15:04:00+00:00", "decisiones_del_mes": {"decisiones": 0}}
    s = _pintar_mando(vacia)
    assert "No hay glosas abiertas." in s["mando-estados"]["html"]
    assert "Ningún gestor tiene glosas abiertas." in s["mando-gestores"]["html"]
    assert "no han decidido ninguna glosa" in s["mando-recuperaron"]["html"]
    assert "no han decidido ninguna glosa" in s["mando-ratifican"]["html"]
    assert "han entrado en los últimos 3 días" in s["mando-sin-entrar"]["html"]
    assert "Ninguna glosa lleva 7 días o más sin contestar." in s["mando-viejas"]["html"]
    assert "está crítica ni vencida" in s["mando-alto-valor"]["html"]
    assert s["mando-efec"]["texto"] == "—" and s["mando-glosado"]["texto"] == "$ 0"


def _cargar_mando(respuestas: str, veces: int = 1) -> dict:
    return _correr(
        _DEL_MANDO,
        f"RESPUESTAS = {respuestas};\n"
        + "for(let i = 0; i < "
        + str(veces)
        + "; i++){ await loadMando(); }\n"
        + "console.log(JSON.stringify({error: casilla('mando-error'), ver: nodo('mando-error').style.display,"
        + " hora: casilla('mando-ts'), avisos: avisos, pedidos: pedidos.map(p => p.url),"
        + " glosado: casilla('mando-glosado')}));",
        antes=_ESTADO_DEL_MANDO,
    )


def test_si_la_foto_no_carga_la_pantalla_lo_dice_y_avisa_una_sola_vez():
    s = _cargar_mando("{'/dashboard-ejecutivo/vivo': {status: 500, json: {}}}", veces=3)
    assert s["error"].startswith("No se pudo cargar el Mando: el servidor respondió con error 500")
    assert "Todavía no hay nada que mostrar." in s["error"] and "«Actualizar»" in s["error"]
    assert s["ver"] == "" and s["hora"] == "no cargó"
    # Tres intentos (uno cada 30 segundos), un solo aviso.
    assert s["pedidos"] == ["/dashboard-ejecutivo/vivo"] * 3
    assert s["avisos"] == ["el Mando ejecutivo"]


def test_si_el_motor_no_contesta_tambien_lo_dice():
    s = _cargar_mando("{'/dashboard-ejecutivo/vivo': 'CAIDO'}")
    assert "el motor no contestó" in s["error"] and s["avisos"] == ["el Mando ejecutivo"]


def test_sin_permiso_dice_de_quien_es_la_pantalla_y_no_saca_aviso():
    s = _cargar_mando("{'/dashboard-ejecutivo/vivo': {status: 403, json: {}}}")
    assert s["error"] == "Esta pantalla es de coordinación y de administración."
    assert s["hora"] == "sin permiso" and s["avisos"] == []


def test_cuando_carga_se_quita_el_letrero_y_dice_la_hora():
    s = _cargar_mando(f"{{'/dashboard-ejecutivo/vivo': {{json: {json.dumps(_FOTO)}}}}}")
    assert s["error"] == "" and s["ver"] == "none"
    assert s["hora"].startswith("actualizado a las ")
    assert s["glosado"] == "$ 1.606.715.238" and s["avisos"] == []


_PASAR = r"""
let ESCRIBE = '1', pregunto = '', confirmo = '';
function prompt(t){ pregunto = t; return ESCRIBE; }
function confirm(t){ confirmo = t; return true; }
let recargas = 0;
function loadMando(){ recargas++; }
RESPUESTAS = {
  '/usuarios/asignables': {json: [
    {email: 'uno@ejemplo.test', nombre: 'Uno', rol: 'AUDITOR', activo: 1},
    {email: 'quien@ejemplo.test', nombre: 'El mismo', rol: 'AUDITOR', activo: 1},
    {email: 'fuera@ejemplo.test', nombre: 'Retirado', rol: 'AUDITOR', activo: 0},
    {email: 'mira@ejemplo.test', nombre: 'Solo consulta', rol: 'VIEWER', activo: 1},
  ]},
  '/glosas/bulk/reasignar-de-gestor': {json: {actualizadas: 100, quedan: 371, valor_movido: 5000}},
};
"""


def _pasar(escribe: str) -> dict:
    return _correr(
        ("reasignarDeGestor",),
        f"ESCRIBE = {json.dumps(escribe)};\n"
        + "await reasignarDeGestor('quien@ejemplo.test', 'El mismo', 471);\n"
        + "console.log(JSON.stringify({pedidos: pedidos, toasts: toasts, pregunto: pregunto,"
        + " confirmo: confirmo, recargas: recargas}));",
        antes=_PASAR,
    )


def test_pasar_a_otro_manda_la_clave_de_la_fila_y_dice_cuantas_quedan():
    s = _pasar("1")
    # Solo se ofrece quien puede recibir: activo, que trabaja glosas y que no es
    # la misma persona.
    assert "1. Uno (uno@ejemplo.test)" in s["pregunto"]
    for no in ("El mismo (", "Retirado", "Solo consulta"):
        assert no not in s["pregunto"]
    assert "Escriba el NÚMERO" in s["pregunto"] and "hasta 100 por vez" in s["confirmo"]
    envio = s["pedidos"][-1]
    assert envio["url"] == "/glosas/bulk/reasignar-de-gestor" and envio["metodo"] == "POST"
    assert envio["cuerpo"] == {
        "gestor_origen": "quien@ejemplo.test",
        "gestor_destino": "uno@ejemplo.test",
        "solo_pendientes": True,
        "limite": 100,
    }
    titulo, texto, tipo = s["toasts"][-1]
    assert titulo == "Pasadas" and tipo == "success"
    assert "100 glosas pasaron a Uno · $ 5.000" in texto
    assert "le quedan 371 sin contestar: repita para pasar más" in texto
    assert s["recargas"] == 1


@pytest.mark.parametrize("escribe", ["uno@ejemplo.test", "9", "0", "1.5", "-1"])
def test_pasar_a_otro_no_mueve_nada_si_no_se_escribe_un_numero_de_la_lista(escribe):
    s = _pasar(escribe)
    assert [p["url"] for p in s["pedidos"]] == ["/usuarios/asignables"]
    assert s["toasts"][-1][0] == "Ese número no está en la lista"
    assert s["recargas"] == 0


def test_el_mando_impreso_sale_completo():
    # La hoja salía cortada: el marco de la página tiene alto fijo y esconde lo
    # que no cabe. Y el pie decía «Generado el —».
    regla = (
        "body.printing-mando #app, body.printing-mando .main-layout, "
        "body.printing-mando .workspace{display:block!important;height:auto!important;"
        "overflow:visible!important}"
    )
    assert regla in HTML
    assert "body.printing-mando #p-mando .mando-kpis .kpi-num{white-space:nowrap}" in HTML
    imprimir = _funcion("imprimirMando")
    assert "'afterprint'" in imprimir and "classList.remove('printing-mando')" in imprimir
    assert "setAttribute('data-print-ts', fmtFecha(d.cuando))" in _funcion("pintarMando")


def test_el_mando_habla_en_claro_y_de_usted():
    panel = _panel("p-mando")
    visible = re.sub(r"<!--.*?-->", "", panel, flags=re.S)
    for palabra in ("Detector", "Endpoint", "single-pane", "P50", "Auto-balancear", "balancear"):
        assert palabra.lower() not in visible.lower(), palabra
    for voseo in ("Escribí", "Elegí", "Probá", "Revisá", "podés", "tenés", "querés"):
        assert voseo not in _funcion("reasignarDeGestor") + visible, voseo
    assert "Las mismas cifras de Informes → Gestión, «Este mes»." in visible
    assert "Lo que ha costado la IA, por persona (en dólares)" in visible


def test_el_costo_de_la_ia_va_en_dolares_y_sin_el_buzon_completo():
    s = _correr(
        ("_mandoVacio", "_mandoMas", "loadMandoIAPorUsuario"),
        "nodo('mando-ia-ventana').value = '30';\n"
        "RESPUESTAS = {'/sistema/metricas-ia/por-usuario': {json: {ranking: ["
        f"{{user_email: {json.dumps(MALO)} + '@ejemplo.test', calls: 1, cost_usd: 1.5}},"
        "{user_email: 'otra@ejemplo.test', calls: 3, cost_usd: 0.5}]}}};\n"
        "await loadMandoIAPorUsuario();\n"
        "console.log(JSON.stringify({html: caja('mando-ia-usuarios'), pedidos: pedidos.map(p => p.url)}));",
    )
    assert s["pedidos"] == ["/sistema/metricas-ia/por-usuario?dias=30"]
    assert "US$ 2,00" in s["html"] and "US$ 1,50" in s["html"] and "75 % del total" in s["html"]
    assert "4 veces que se usó la IA en los últimos 30 días" in s["html"]
    assert "1 vez<" in s["html"] and "3 veces<" in s["html"]
    assert "<img" not in s["html"] and "@ejemplo.test" not in s["html"]


# ═══════════════════════════════ El Tablero ═══════════════════════════════

_DEL_TABLERO = ("_tabColores", "_tabPct", "_tabDia", "_tabBarras", "_tabTexto")
_SIN_LO_DEMAS = (
    "let aparte = [];\n"
    "function vencCargarTarjeta(){ aparte.push('reloj'); }\n"
    "function cargarAnaliticaPredictiva(){ aparte.push('dias'); }\n"
    "function cargarPlataRecuperada(){ aparte.push('plata'); }\n"
    "function cargarWinRateDetalle(){ aparte.push('efectividad'); }\n"
)


def _tablero(mes: dict, reparto: dict | None = None, oscuro: bool = False) -> dict:
    reparto = reparto or {
        "by_eps": [{"eps": MALO, "count": 9}, {"eps": "OTRA", "count": 4}],
        "total_entidades": 40,
        "by_estado": [
            {"estado": "RESPONDIDA", "nombre": "Respondida", "count": 7},
            {"estado": "EN_REVISION", "nombre": "En revisión", "count": 2},
        ],
        "by_tipo": [
            {"tipo": "TA", "nombre": "Tarifas", "count": 5},
            {"tipo": "", "nombre": "Sin código", "count": 1},
        ],
        "sin_contestar": {"glosas": 3903, "valor": 5000000},
    }
    por_mes = [
        {"mes": "2026-10", "etiqueta": "oct 2026", "objetado": 10, "recuperado": 4, "aceptado": 1},
        {"mes": "2026-11", "etiqueta": "nov 2026", "objetado": 20, "recuperado": 0, "aceptado": 0},
    ]
    return _correr(
        _DEL_TABLERO + ("loadDash",),
        ("delCuerpo.add('dark');\n" if oscuro else "")
        + "RESPUESTAS = {"
        + f"'/analytics/': {{json: {json.dumps(mes)}}},"
        + f"'/analytics/metrics': {{json: {json.dumps(reparto)}}},"
        + f"'/analytics/tendencias': {{json: {json.dumps(por_mes)}}}}};\n"
        + "await loadDash();\n"
        + "const k = {};\n"
        + "['k-total','k-obj','k-rec','k-exito','k-exito-sub','k-prom','k-pend','k-pend-sub','ch-eps-titulo']"
        + ".forEach(i => { k[i] = casilla(i); });\n"
        + "console.log(JSON.stringify({k: k, graficas: graficas, avisos: avisos, aparte: aparte,"
        + " pedidos: pedidos.map(p => p.url)}));",
        antes=_SIN_LO_DEMAS,
    )


_MES = {
    "glosas_mes": 786,
    "valor_objetado_mes": 1606715238,
    "valor_recuperado_mes": 950000000,
    "valor_aceptado_mes": 0,
    "efectividad_pct": 62.5,
}


def test_las_tarjetas_del_tablero_son_las_cifras_de_gestion():
    s = _tablero(_MES)
    k = s["k"]
    assert k["k-total"] == "786" and k["k-obj"] == "$ 1.606.715.238"
    assert k["k-rec"] == "$ 950.000.000"
    assert k["k-exito"] == "62,5 %" and k["k-exito-sub"] == "recuperado sobre lo ya decidido"
    assert k["k-prom"] == "$ 2.044.167"
    assert k["k-pend"] == "3.903" and k["k-pend-sub"] == "$ 5.000.000 · de todas las glosas"
    assert s["pedidos"] == ["/analytics/", "/analytics/metrics", "/analytics/tendencias?meses=6"]
    assert s["avisos"] == [] and s["aparte"] == ["reloj", "dias", "plata", "efectividad"]


def test_sin_nada_decidido_el_tablero_no_dice_cien_por_ciento():
    mes = dict(
        _MES, efectividad_pct=None, valor_recuperado_mes=0, glosas_mes=0, valor_objetado_mes=0
    )
    k = _tablero(mes)["k"]
    assert k["k-exito"] == "—" and k["k-exito-sub"] == "todavía no hay nada decidido este mes"
    assert k["k-prom"] == "$ 0" and k["k-rec"] == "$ 0"


def test_las_graficas_dicen_el_nombre_de_cada_barra_y_van_de_un_color():
    s = _tablero(_MES)
    g = {x["id"]: x for x in s["graficas"]}
    assert s["k"]["ch-eps-titulo"] == "Glosas por entidad (las 2 con más glosas, de 40)"
    assert g["ch-eps"]["etiquetas"] == [MALO, "OTRA"] and g["ch-eps"]["series"][0]["datos"] == [
        9,
        4,
    ]
    # Los estados, con su nombre en claro (no «EN_REVISION») y en barras: son
    # más de siete, y con cinco colores dos salían del mismo verde.
    assert g["ch-estado"]["tipo"] == "bar"
    assert g["ch-estado"]["etiquetas"] == ["Respondida", "En revisión"]
    assert g["ch-tipo"]["etiquetas"] == ["TA · Tarifas", "Sin código"]
    for una in ("ch-eps", "ch-estado", "ch-tipo"):
        assert len(g[una]["series"]) == 1 and g[una]["series"][0]["color"] == "#2a78d6"
    # La línea de los meses: lo recuperado de verdad, con su nombre.
    linea = g["ch-trend"]
    assert linea["tipo"] == "line" and linea["etiquetas"] == ["oct 2026", "nov 2026"]
    assert [x["nombre"] for x in linea["series"]] == ["Glosado", "Recuperado", "Aceptado"]
    assert linea["series"][1]["datos"] == [4, 0]
    assert [x["color"] for x in linea["series"]] == ["#2a78d6", "#eb6834", "#1baf7a"]


def test_en_oscuro_las_graficas_usan_los_colores_del_modo_oscuro():
    g = {x["id"]: x for x in _tablero(_MES, oscuro=True)["graficas"]}
    assert [x["color"] for x in g["ch-trend"]["series"]] == ["#3987e5", "#d95926", "#199e70"]


def test_si_una_parte_del_tablero_no_carga_se_avisa():
    s = _correr(
        _DEL_TABLERO + ("loadDash",),
        "RESPUESTAS = {'/analytics/': {status: 500, json: {}}};\n"
        + "await loadDash();\n"
        + "console.log(JSON.stringify({avisos: avisos, aparte: aparte}));",
        antes=_SIN_LO_DEMAS,
    )
    assert s["avisos"] == ["el tablero"]
    # La tarjeta de lo que está por vencerse se pide aparte: sale aunque lo demás falle.
    assert s["aparte"] == ["reloj"]


def test_la_tabla_de_efectividad_escribe_la_entidad_como_texto():
    s = _correr(
        _DEL_TABLERO + ("cargarWinRateDetalle",),
        "nodo('wr-ventana').value = '90';\n"
        "RESPUESTAS = {'/analytics/win-rate-detalle': {json: {total_combinaciones: 45, items: ["
        f"{{eps: {json.dumps(MALO)}, codigo: {json.dumps(MALO)}, n_total: 8, n_levantadas: 5,"
        " tasa_levantamiento_pct: 62.5, tendencia_3m_pct: 2.5, valor_recuperado_total: 1500000},"
        "{eps: 'B', codigo: 'TA0801', n_total: 2, n_levantadas: 0, tasa_levantamiento_pct: 0,"
        " tendencia_3m_pct: -1, valor_recuperado_total: 0},"
        "{eps: 'C', codigo: 'SO0101', n_total: 1, n_levantadas: 1, tasa_levantamiento_pct: 100,"
        " tendencia_3m_pct: null, valor_recuperado_total: 9}]}}};\n"
        "await cargarWinRateDetalle();\n"
        "console.log(JSON.stringify({html: caja('win-rate-body'), pedidos: pedidos.map(p => p.url)}));",
    )
    html = s["html"]
    assert s["pedidos"] == ["/analytics/win-rate-detalle?dias=90"]
    assert "<img" not in html and html.count(MALO_COMO_TEXTO) == 2
    assert "62,5 %" in html and "$ 1.500.000" in html
    assert "▲ subió 2,5 puntos" in html and "▼ bajó 1 punto<" in html
    assert "No hubo decisiones en los 90 días anteriores" in html
    assert "Se muestran 3 de 45 combinaciones de entidad y código" in html
    assert "null" not in html and "undefined" not in html


def test_la_tabla_de_efectividad_sin_decisiones_lo_dice():
    s = _correr(
        _DEL_TABLERO + ("cargarWinRateDetalle",),
        "nodo('wr-ventana').value = '30';\n"
        "RESPUESTAS = {'/analytics/win-rate-detalle': {json: {total_combinaciones: 0, items: []}}};\n"
        "await cargarWinRateDetalle();\n"
        "const vacio = caja('win-rate-body');\n"
        "RESPUESTAS = {'/analytics/win-rate-detalle': {status: 500, json: {}}};\n"
        "await cargarWinRateDetalle();\n"
        "console.log(JSON.stringify({vacio: vacio, error: caja('win-rate-body')}));",
    )
    assert "En los últimos 30 días las entidades no han decidido ninguna glosa." in s["vacio"]
    assert "No se pudo cargar: el servidor respondió con error 500" in s["error"]


def test_la_plata_recuperada_escribe_cada_celda_como_texto():
    plata = {
        "totales": {
            "valor_recuperado": 2005583051,
            "valor_objetado": 6734901502,
            "valor_aceptado": 399899147,
            "n_glosas": 7789,
            "efectividad_pct": 83.4,
        },
        "por_eps": [{"eps": MALO, "n_glosas": 3, "valor_recuperado": 10, "n_levantadas": 1}],
        "total_entidades": 40,
        "por_codigo": [
            {"codigo_glosa": MALO, "n_glosas": 3, "valor_objetado": 20, "valor_recuperado": 10},
            {"codigo_glosa": None, "n_glosas": 1, "valor_objetado": 1, "valor_recuperado": 0},
        ],
        "total_codigos": 2,
        "por_mes": [{"etiqueta": "nov 2026", "n_glosas": 3, "valor_objetado": 20}],
    }
    s = _correr(
        _DEL_TABLERO + ("cargarPlataRecuperada",),
        f"RESPUESTAS = {{'/glosas/dashboard-plata-recuperada': {{json: {json.dumps(plata)}}}}};\n"
        "await cargarPlataRecuperada();\n"
        "console.log(JSON.stringify({totales: caja('plata-recuperada-totales'), eps: caja('plata-eps-tabla'),"
        " codigo: caja('plata-codigo-tabla'), mes: caja('plata-mes-tabla'), avisos: avisos}));",
    )
    assert "$ 2.005.583.051" in s["totales"] and "83,4 %" in s["totales"]
    assert "7.789 glosas" in s["totales"] and "recuperado sobre lo ya decidido" in s["totales"]
    for tabla in (s["eps"], s["codigo"]):
        assert "<img" not in tabla and MALO_COMO_TEXTO in tabla
    assert "Se muestran 1 de 40 entidades" in s["eps"]
    assert "<td>—</td>" in s["codigo"] and "null" not in s["codigo"]
    assert "nov 2026" in s["mes"] and s["avisos"] == []


def test_la_plata_recuperada_sin_nada_decidido_es_una_raya():
    s = _correr(
        _DEL_TABLERO + ("cargarPlataRecuperada",),
        "RESPUESTAS = {'/glosas/dashboard-plata-recuperada': {json: {totales: {efectividad_pct: null}}}};\n"
        "await cargarPlataRecuperada();\n"
        "console.log(JSON.stringify({totales: caja('plata-recuperada-totales'), eps: caja('plata-eps-tabla')}));",
    )
    assert "todavía no hay nada decidido" in s["totales"] and ">—<" in s["totales"]
    assert "No hay glosas para mostrar." in s["eps"]


_DE_LOS_DIAS = _DEL_TABLERO + (
    "_apNota",
    "_apEfectividad",
    "renderAPTopEps",
    "renderAPCodigos",
    "renderAPTipos",
    "cargarAnaliticaPredictiva",
)


def test_los_ultimos_dias_cuentan_y_no_aconsejan():
    dias = {
        "desde": "2026-05-15",
        "hasta": "2026-11-11",
        "top_eps": [
            {"eps": MALO, "glosas": 5, "objetado": 100, "recuperado": 40, "efectividad_pct": 80},
            {"eps": "OTRA", "glosas": 2, "objetado": 10, "recuperado": 0, "efectividad_pct": None},
        ],
        "total_entidades": 40,
        "por_codigo": [{"codigo": MALO, "glosas": 5, "recuperado": 40, "efectividad_pct": 250}],
        "total_codigos": 1,
        "por_tipo": [
            {
                "tipo": "TA",
                "nombre": MALO,
                "glosas": 5,
                "objetado": 9,
                "recuperado": 4,
                "efectividad_pct": 1,
            }
        ],
        "por_dia_semana": {"labels": ["lun", "mar"], "counts": [3, 4]},
        "recomendaciones": [{"nivel": "warn", "texto": "Priorizar gestor senior"}],
    }
    s = _correr(
        _DE_LOS_DIAS,
        "nodo('ap-ventana').value = '180';\n"
        f"RESPUESTAS = {{'/glosas/analitica-predictiva': {{json: {json.dumps(dias)}}}}};\n"
        "await cargarAnaliticaPredictiva();\n"
        "console.log(JSON.stringify({rango: casilla('ap-rango'), eps: caja('ap-top-eps'),"
        " codigos: caja('ap-codigos'), tipos: caja('ap-tipos'), graficas: graficas,"
        " todo: Object.keys(nodos).map(k => nodos[k].innerHTML + nodos[k].textContent).join(' '),"
        " pedidos: pedidos.map(p => p.url)}));",
        variables=("_AP_VACIO",),
        antes="function _tabPrepararInforme(){}\n",
    )
    assert s["pedidos"] == ["/glosas/analitica-predictiva?ventana_dias=180"]
    assert s["rango"] == "(del 15/05/2026 al 11/11/2026)"
    for tabla in (s["eps"], s["codigos"], s["tipos"]):
        assert "<img" not in tabla and MALO_COMO_TEXTO in tabla
    assert "Se muestran 2 de 40 entidades, las de más glosado primero." in s["eps"]
    assert "80 %" in s["eps"] and "Todavía no hay nada decidido" in s["eps"]
    # La barra nunca se sale de su caja, así el dato venga mal.
    assert 'style="width:100%"' in s["codigos"]
    assert s["graficas"][0]["id"] == "ch-dow" and s["graficas"][0]["etiquetas"] == ["lun", "mar"]
    # Nadie escribió esos consejos: aunque el motor los mandara, no se pintan.
    assert "Priorizar" not in s["todo"]


def test_los_ultimos_dias_sin_glosas_lo_dicen():
    s = _correr(
        _DE_LOS_DIAS,
        "RESPUESTAS = {'/glosas/analitica-predictiva': {json: {}}};\n"
        "await cargarAnaliticaPredictiva();\n"
        "console.log(JSON.stringify({eps: caja('ap-top-eps'), rango: casilla('ap-rango')}));",
        variables=("_AP_VACIO",),
        antes="function _tabPrepararInforme(){}\n",
    )
    assert "No llegaron glosas en esos días." in s["eps"] and s["rango"] == ""


def test_el_bloque_dejo_de_llamarse_analitica_predictiva():
    panel = re.sub(r"<!--.*?-->", "", _panel("p-dashboard"), flags=re.S)
    se_lee = _lo_que_se_lee(panel)
    for palabra in ("predictiva", "Recomendaciones", "Tasa de éxito", "Win rate", "win-rate"):
        assert palabra.lower() not in se_lee.lower(), palabra
    assert '<div class="kpi-lbl">Efectividad</div>' in panel
    assert '<div class="kpi-lbl">Sin contestar</div>' in panel
    assert "Cuánto se levanta, por entidad y código" in se_lee


_INFORME = r"""
let abiertas = 0, cerradas = 0, escrito = '';
window.open = function(){ abiertas++; return {close(){ cerradas++; }, document: {write(h){ escrito = h; }, close(){}}}; };
function prompt(){ throw new Error('el informe ya no pregunta con ventanitas'); }
function hoyBogota(){ return '2026-11-11'; }
nodo('tab-inf-mes'); nodo('tab-inf-anio');
"""


def test_el_informe_ejecutivo_se_pide_con_el_mes_escogido_en_la_pantalla():
    s = _correr(
        ("_tabPrepararInforme", "generarInformeEjecutivo"),
        "RESPUESTAS = {'/informes/ejecutivo-mensual': {text: '<h1>informe</h1>'}};\n"
        + "await generarInformeEjecutivo();\n"
        + "const primero = {mes: nodo('tab-inf-mes').value, anio: nodo('tab-inf-anio').value,"
        + " lista: nodo('tab-inf-mes').innerHTML};\n"
        + "nodo('tab-inf-mes').options = [1]; nodo('tab-inf-mes').value = '9';\n"
        + "await generarInformeEjecutivo();\n"
        + "console.log(JSON.stringify({primero: primero, pedidos: pedidos.map(p => p.url),"
        + " escrito: escrito, abiertas: abiertas, toasts: toasts}));",
        variables=("_TAB_MESES",),
        antes=_INFORME,
    )
    # Arranca en el mes de hoy, con la fecha de Colombia.
    assert s["primero"]["mes"] == "11" and s["primero"]["anio"] == "2026"
    assert '<option value="9">Septiembre</option>' in s["primero"]["lista"]
    assert s["pedidos"] == [
        "/informes/ejecutivo-mensual?year=2026&month=11",
        "/informes/ejecutivo-mensual?year=2026&month=9",
    ]
    assert s["escrito"] == "<h1>informe</h1>" and s["abiertas"] == 2 and s["toasts"] == []
    assert "prompt(" not in _funcion("generarInformeEjecutivo")


def test_si_el_motor_no_da_el_informe_se_dice_lo_que_el_motor_contesto():
    s = _correr(
        ("_tabPrepararInforme", "generarInformeEjecutivo"),
        "RESPUESTAS = {'/informes/ejecutivo-mensual': {status: 422,"
        + " json: {detail: 'El mes va de 1 a 12.'}}};\n"
        + "await generarInformeEjecutivo();\n"
        + "console.log(JSON.stringify({toasts: toasts, cerradas: cerradas}));",
        variables=("_TAB_MESES",),
        antes=_INFORME,
    )
    assert s["toasts"] == [["No se abrió el informe", "El mes va de 1 a 12.", "error"]]
    assert s["cerradas"] == 1


_DEL_RELOJ = ("vencPintarTarjetaInicio", "vencCargarTarjeta")
_CIFRAS_DEL_RELOJ = {
    "total_en_riesgo": 4591,
    "valor_en_riesgo": 3933268802,
    "conteos": {"VENCIDA": 3590, "CRITICA": 152, "ALTA": 89, "PREVENTIVO": 760},
    "valor_por_urgencia": {"VENCIDA": 3000000, "CRITICA": 2000000, "ALTA": 5, "PREVENTIVO": 6},
    "sin_plazo": 0,
}


def _reloj(rol: str) -> dict:
    return _correr(
        _DEL_RELOJ,
        f"window.USER_ROL = {json.dumps(rol)};\n"
        + f"RESPUESTAS = {{'/alertas/vencimientos': {{json: {json.dumps(_CIFRAS_DEL_RELOJ)}}}}};\n"
        + "await vencCargarTarjeta();\n"
        + "console.log(JSON.stringify({pedidos: pedidos.map(p => p.url), tarjetas: caja('venc-tarjeta-cards'),"
        + " pie: casilla('venc-tarjeta-pie'), avisos: avisos}));",
        variables=("VENC_NIVELES",),
        antes="var VENC = {datos: null, glosas: []};\n",
    )


def test_la_tarjeta_del_reloj_pide_solo_las_cifras():
    # Antes bajaba la lista entera de glosas (1,4 megas) para sumar cuatro números.
    s = _reloj("AUDITOR")
    assert s["pedidos"] == ["/alertas/vencimientos?solo_cifras=1"]
    assert "3.590" in s["tarjetas"] and "$ 3.000.000" in s["tarjetas"]
    assert "152" in s["tarjetas"] and "$ 2.000.000" in s["tarjetas"]
    assert s["pie"] == "4.591 glosas en riesgo · $ 3.933.268.802 comprometidos"


def test_al_de_solo_consulta_no_se_le_pide_lo_que_no_puede_ver():
    # Pedirlo le sacaba un aviso rojo de «No tiene permiso» por algo que no pidió.
    s = _reloj("VIEWER")
    assert s["pedidos"] == [] and s["avisos"] == []


def _uso_de_la_ia(rol: str) -> dict:
    uso = {
        "total_calls": 1234,
        "cost_usd_total": 12.345,
        "cost_usd_promedio": 0.01,
        "latency_ms": {"p50": 2500, "p95": 9100},
        "por_modelo": [{"modelo": MALO, "calls": 5, "cost_usd": 1}],
    }
    return _correr(
        ("_miaKpi", "cargarMetricasIa"),
        f"window.USER_ROL = {json.dumps(rol)};\n"
        + "nodo('mia-ventana').value = '7';\n"
        + f"RESPUESTAS = {{'/sistema/metricas-ia': {{json: {json.dumps(uso)}}}}};\n"
        + "await cargarMetricasIa();\n"
        + "console.log(JSON.stringify({pedidos: pedidos.map(p => p.url), html: caja('mia-contenido'),"
        + " bloque: nodo('metricas-ia-block').style.display}));",
    )


def test_el_uso_de_la_ia_va_en_claro_y_en_dolares():
    s = _uso_de_la_ia("COORDINADOR")
    assert s["pedidos"] == ["/sistema/metricas-ia?dias=7"]
    html = s["html"]
    assert "Veces que se usó la IA" in html and "1.234" in html
    assert "US$ 12,35" in html and "US$ 0,0100" in html
    assert "Lo que tarda normalmente" in html and "2,5 s" in html and "9,1 s" in html
    for jerga in ("CALLS", "CACHE", "LATENCIA", "P50", "P95"):
        assert jerga not in html, jerga
    assert "<img" not in html and MALO_COMO_TEXTO in html


@pytest.mark.parametrize("rol", ["AUDITOR", "VIEWER"])
def test_el_uso_de_la_ia_no_se_le_pide_a_quien_no_es_de_coordinacion(rol):
    s = _uso_de_la_ia(rol)
    assert s["pedidos"] == [] and s["bloque"] == "none"
