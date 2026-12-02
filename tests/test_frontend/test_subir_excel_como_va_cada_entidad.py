"""«Subir Excel»: cómo va cada entidad y el Excel de lo enviado (01-12-2026).

Yesid: «dale, arranque con la 1 y la 2». La 1: la tabla «Por entidad» decía qué sigue,
pero no cómo va. La 2: un solo Excel con lo enviado. Las rutas y los servicios se
prueban en `tests/test_api/test_entrada_unica_avance_y_control_api.py` y en
`tests/test_services/`. Aquí se corre en node la función que pinta la tabla
(`comoVaHtml`), y no solo se mira que el texto esté en el archivo.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
JS = (RAIZ / "static" / "v2" / "v2-entrada.js").read_text(encoding="utf-8")
BANDEJA = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")
CSS = (RAIZ / "static" / "v2" / "v2.css").read_text(encoding="utf-8")


def _funcion(nombre: str) -> str:
    i = JS.index(f"  function {nombre}(")
    return JS[i : JS.index("\n  }\n", i) + 5]


_ENTORNO = """
function esc(t){return String(t==null?'':t).replace(/&/g,'&amp;').replace(/</g,'&lt;')
  .replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;');}
var COORD = true;
var V2 = {
  num: function(n){ return String(n); },
  cop: function(v){ return '$ ' + v; },
  vacio: function(t, p){ return '<div class="vacio">' + t + ' · ' + p + '</div>'; },
  icono: function(n){ return '[' + n + ']'; },
  esCoordinacion: function(){ return COORD; }
};
function fechaHora(iso){ return iso ? 'FECHA(' + iso + ')' : '—'; }
"""

GRUPOS = [
    {"clave": c, "nombre": n, "explicacion": f"Explicación de {n}."}
    for c, n in (
        ("sin_importar", "Sin importar"),
        ("sin_analizar", "Sin analizar"),
        ("sin_calificar", "Sin calificar"),
        ("no_listo", "NO LISTO"),
        ("listo", "LISTO"),
        ("respondida", "Respondidas"),
        ("radicada", "Radicadas"),
        ("cerrada", "Cerradas"),
    )
]


def _fila(entidad, **cuentas):
    todas = {g["clave"]: cuentas.get(g["clave"], 0) for g in GRUPOS}
    return {
        "entidad": entidad,
        "glosas": sum(todas.values()),
        "valor": 1000.0,
        "cuentas": todas,
        "valores": {k: v * 100.0 for k, v in todas.items()},
    }


def _avance(entidades, en_el_motor=3, **mas):
    total = _fila("TOTAL")
    for e in entidades:
        for k, v in e["cuentas"].items():
            total["cuentas"][k] += v
        total["glosas"] += e["glosas"]
    return {
        "disponible": True,
        "motivo": None,
        "contado_en": "2026-12-01T15:30:00+00:00",
        "grupos": GRUPOS,
        "entidades": entidades,
        "total": total,
        "en_el_motor": en_el_motor,
        **mas,
    }


def _pintar(avance, coord=True) -> str:
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    var = re.search(r"  var PESTANA_DEL_GRUPO = \{[^}]*\};\n", JS).group(0)
    guion = (
        _ENTORNO
        + var
        + "".join(_funcion(n) for n in ("enlaceBandeja", "celdaComoVa", "comoVaHtml"))
        + f"COORD = {json.dumps(coord)};"
        + f"process.stdout.write(JSON.stringify(comoVaHtml({json.dumps(avance)})));"
    )
    r = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=60, encoding="utf-8"
    )
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def _columnas(html: str) -> list[str]:
    return re.findall(r"<th[^>]*>([^<]*)</th>", html)


def test_solo_salen_los_grupos_que_tienen_glosas_y_se_dice_cuales_no():
    html = _pintar(_avance([_fila("MUTUAL SER EPS", sin_importar=1, listo=2, radicada=1)]))
    assert _columnas(html) == ["Entidad", "Glosas", "Sin importar", "LISTO", "Radicadas", ""]
    assert "Sin glosas en: Sin analizar, Sin calificar, NO LISTO, Respondidas, Cerradas." in html
    assert "Cómo va cada entidad, hoy" in html and "FECHA(2026-12-01T15:30:00+00:00)" in html
    assert "3 de 4 glosas del libro están en el motor." in html
    assert "no solo las de este libro" in html


def test_cada_entidad_abre_la_bandeja_con_solo_esa_entidad():
    html = _pintar(_avance([_fila("MUTUAL SER EPS", listo=2, no_listo=1, sin_importar=1)]))
    assert (
        '<a class="v2-btn-fila" href="#/bandeja?pestana=abiertas&alcance=todas&entidad=MUTUAL%20SER%20EPS"'
        in html
    )
    # LISTO y NO LISTO abren su pestaña; lo que no está en el motor no se enlaza.
    assert 'href="#/bandeja?pestana=listas&alcance=todas&entidad=MUTUAL%20SER%20EPS"' in html
    assert 'href="#/bandeja?pestana=nolistas&alcance=todas&entidad=MUTUAL%20SER%20EPS"' in html
    assert html.count("<a ") == 3
    # La plata del libro va en la ayuda del número, con el formato único.
    assert "LISTO: $ 200 del libro." in html


def test_el_total_va_abajo_sin_enlaces():
    html = _pintar(_avance([_fila("MUTUAL SER EPS", listo=1), _fila("COOSALUD", listo=2)]))
    total = html[html.index('<tr class="eu-total">') :]
    assert "<a " not in total.split("</tr>")[0]
    assert "<td>Total del libro</td>" in total and '<td class="num"><span title' in total


def test_sin_entidad_no_tiene_a_donde_ir():
    html = _pintar(_avance([_fila("SIN ENTIDAD", listo=1)]))
    assert "<a " not in html


def test_los_ceros_se_ven_como_raya():
    html = _pintar(_avance([_fila("MUTUAL SER EPS", listo=1), _fila("COOSALUD", radicada=1)]))
    assert html.count('<span class="eu-cero">—</span>') == 2


def test_sin_el_libro_lo_dice_y_no_pinta_tabla():
    html = _pintar(
        {
            "disponible": False,
            "motivo": "El libro del proceso PRC-1 ya no está guardado en el motor.",
            "contado_en": None,
            "grupos": GRUPOS,
            "entidades": [],
            "total": None,
            "en_el_motor": 0,
        }
    )
    assert 'class="v2-estado v2-estado-aviso"' in html and "ya no está guardado" in html
    assert "<table" not in html


def test_si_no_hay_nada_en_el_motor_dice_que_falta_importar():
    html = _pintar(_avance([_fila("MUTUAL SER EPS", sin_importar=2)], en_el_motor=0))
    assert "Ninguna glosa de este libro está todavía en el motor" in html
    assert "Importar a la bandeja" in html


def test_el_nombre_de_la_entidad_se_escapa():
    html = _pintar(_avance([_fila('<img src=x onerror="alert(1)">', listo=1)]))
    assert "<img" not in html and "&lt;img" in html


def test_lo_enviado_de_este_libro_es_de_coordinacion():
    con = _pintar(_avance([_fila("MUTUAL SER EPS", listo=1)]), coord=True)
    sin = _pintar(_avance([_fila("MUTUAL SER EPS", listo=1)]), coord=False)
    assert 'id="eu-control-libro"' in con and "Lo enviado de este libro" in con
    assert "eu-control-libro" not in sin
    assert 'id="eu-comova-otra"' in con and 'id="eu-comova-otra"' in sin


# ── El cableado de la pantalla ─────────────────────────────────────────────


def test_pide_el_avance_al_motor_con_carga_error_y_reintento():
    assert "api('/entrada-unica/procesos/' + d.id + '/avance')" in JS
    assert "V2.cargando('Contando en el motor cómo va cada entidad…')" in JS
    assert "V2.error(caja, e, function () { cargarComoVa(cont, d); });" in JS
    # Solo un libro de Cartera que ya terminó tiene qué contar.
    assert (
        "return d.estado === 'TERMINADO' && (d.resultado || {}).tipo_archivo === 'LIBRO_CARTERA';"
        in JS
    )
    assert "if (cuentaComoVa(d)) cargarComoVa(cont, d);" in JS
    # No se pisa el «#eu-avance» de la subida.
    assert JS.count('id="eu-comova"') == 1 and JS.count('id="eu-avance"') == 1


def test_el_excel_de_lo_enviado_baja_todo_o_lo_de_un_libro():
    assert "api('/entrada-unica/control-de-envios.xlsx' + (consulta || ''), { blob: true })" in JS
    assert 'id="eu-control"' in JS and "Control de envíos</button>" in JS
    assert "bajarControl(control, '', 'CONTROL_DE_ENVIOS.xlsx')" in JS
    assert (
        "bajarControl(bajar, '?proceso=' + d.id, 'CONTROL_DE_ENVIOS_' + d.codigo + '.xlsx')" in JS
    )
    # Mientras arma, el botón lo dice y no se puede volver a pulsar.
    assert "boton.textContent = 'Armando el Excel…';" in JS


def test_las_pestanas_que_abre_existen_en_la_bandeja():
    assert "var PESTANA_DEL_GRUPO = { listo: 'listas', no_listo: 'nolistas' };" in JS
    assert "{ k: 'listas'," in BANDEJA and "{ k: 'nolistas'," in BANDEJA
    assert "{ k: 'abiertas'," in BANDEJA
    # La Bandeja lee de la dirección la pestaña, el alcance y la entidad.
    assert "if (params.has('pestana')) {" in BANDEJA
    assert "var alcance = params.get('alcance');" in BANDEJA
    assert (
        "if (params.has('entidad')) filtros.entidad = String(params.get('entidad') || '').trim();"
        in BANDEJA
    )


def test_los_estilos_de_la_tabla_estan_en_la_hoja():
    for clase in (".eu-comova-pie", ".eu-total td", ".eu-cero"):
        assert clase in CSS


@pytest.mark.skipif(shutil.which("node") is None, reason="sin node")
def test_el_codigo_de_la_pantalla_es_javascript_valido():
    r = subprocess.run(
        ["node", "--check", str(RAIZ / "static" / "v2" / "v2-entrada.js")],
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, r.stderr
