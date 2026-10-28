"""El liquidador de tarifas se EJECUTA con Node, no solo se lee.

27-10-2026 (revisión en contra de la pantalla nueva). Tres revisores hallaron
defectos que una prueba de texto no ve, porque salen al pintar:

- con el año 2025, la columna principal no decía que la Circular 025 imprime
  otro valor (416 códigos), ni con el porcentaje del contrato. Yesid decidió el
  27-10-2026 que se usa el valor impreso, con la cuenta al lado;
- el rótulo decía «SMDLV 2025: $58.375», que es el de 2026;
- una tarifa propia de 2026 salía bajo «Valor 2025»;
- si la ficha no cargaba, el selector de grupos se quedaba en «Cargando…», el
  error salía en inglés («Unexpected token '<'», «Failed to fetch») y en nueve
  cajas de alerta a la vez;
- pulsar un código SOAT con «Solo Propias HUS» daba «Sin resultados», y si había
  una búsqueda en curso el campo cambiaba pero la búsqueda se perdía.

27-10-2026, segunda ronda. El servidor ya aplica las decisiones de Yesid del
27-10 (registro del auditor, P-122): en 2025 `valor_pesos` es lo impreso, con el %
del contrato, y la cuenta con la UVB va en `valor_formula`; el total de una cirugía
de 2025 es la suma de lo impreso de cada línea; la vigencia del contrato se mide
con el año del servicio. La pantalla, en cambio:

- repetía la frase de la decisión dos y tres veces en la misma fila, y armaba la
  suya («La Circular de 2025 imprime…»), que con una cirugía decía «imprime —» y
  «el motor no trae todavía el valor impreso»;
- en el modo «Grupo quirúrgico», 2025 salía entero «No verificado», porque solo
  pintaba las cifras de un año «verificado»;
- un contrato que no regía en 2025 salía con la etiqueta «SOAT 2025», el factor
  «— SMDLV» y una cifra de 2025; y la columna del otro año ponía la cifra aunque el
  contrato no cubriera ese año (MG-06);
- el 19646 de 2025 (UVB ilegible) salía con el factor «— SMDLV»;
- sin la tabla 2025, la cirugía salía «— UVB (suma)» y cada línea «No tarifado en
  la Circular», que no es cierto: lo que falta es la tabla en el motor.

Estas pruebas corren las funciones de verdad de `static/index.html` con un DOM
mínimo. Las respuestas de arriba tienen la forma exacta del motor (copiadas de
GET /tarifa-liquidador/buscar y /grupo el 27-10-2026), y la clase del final las
pide al servidor de verdad. Las cifras, de la Circular 025 de 2024: la 39145 vale
7,43 UVB (pág. 34) y la Circular imprime $85.900; la cuenta da 7,43 × $11.552 =
$85.831,36 → $85.800. Con −5 %: $85.900 × 95 % = $81.605 → $81.600, y la cuenta
$85.800 × 95 % = $81.510 → $81.500.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
INDEX = RAIZ / "static" / "index.html"


@pytest.fixture(autouse=True)
def _hay_node():
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")


# ─── Respuestas con la forma del motor ──────────────────────────────────────

_FRASE = "Se usa el valor impreso"
_SELLO = "Impreso distinto de la cuenta"
_FORMULA_39145_2025 = (
    "Se usa el valor impreso en la Circular 025 de 2024 (decisión del auditor del "
    "27-10-2026); la cuenta con la UVB da $81.500 (7,43 UVB × $11.552 = $85.831,36 → "
    "$85.800; con SOAT −5 %: $85.800 × 95 % = $81.510 → $81.500). Valor impreso (pág. 34) "
    "→ $85.900; con SOAT −5 %: $85.900 × 95 % = $81.605 → $81.600"
)
_FORMULA_39145_2026 = (
    "7,44 UVB × $12.110 = $90.098,4 → $90.100; con SOAT −5 %: $90.100 × 95 % = "
    "$85.595 → $85.600 (cada paso a la centena más próxima)"
)
_NOTA_39145 = (
    "La Circular 025 de 2024 imprime $85.900 para este código (pág. 34). Se usa el valor "
    "impreso en la Circular 025 de 2024 (decisión del auditor del 27-10-2026); la cuenta "
    "con la UVB da $81.500."
)
_39145_EN_2025 = {
    "anio": 2025,
    "uvb": 7.43,
    "uvb_texto": "7,43",
    "valor_pesos": 81600,
    "valor_formula": 81500,
    "valor_circular": 85900,
    "valor_circular_con_porcentaje": 81600,
    "formula": _FORMULA_39145_2025,
    "pagina": 34,
    "estado": "difiere_de_la_circular",
    "nota": _NOTA_39145,
}
_39145_EN_2026 = {
    "anio": 2026,
    "uvb": 7.44,
    "uvb_texto": "7,44",
    "valor_pesos": 85600,
    "valor_formula": 85600,
    "valor_circular": None,
    "valor_circular_con_porcentaje": None,
    "formula": _FORMULA_39145_2026,
    "pagina": None,
    "estado": "verificado",
    "nota": None,
}


def _respuesta(anio: int, resultados: list[dict], pct: float = -5.0, **extra) -> dict:
    base = {
        "advertencia": None,
        "anios_comparados": [anio] + [a for a in (2026, 2025) if a != anio],
        "query": "x",
        "modalidad": "AMBOS",
        "porcentaje_aplicado": pct,
        "anio": anio,
        "uvb_vigente": 11552 if anio == 2025 else 12110,
        "smdlv_vigente": 58375,
        "total_resultados": len(resultados),
        "total_mostrados": len(resultados),
        "total_pactadas": 0,
        "total_contratos_vencidos": 0,
        "total_contratos_no_vigentes": 0,
        "total_fallback_cups": 0,
        "resultados": resultados,
    }
    base.update(extra)
    return base


def _soat_39145(anio: int) -> dict:
    propio = _39145_EN_2025 if anio == 2025 else _39145_EN_2026
    return {
        "codigo": "39145",
        "descripcion": "Consulta de urgencias",
        "norma": "Manual Tarifario SOAT 2025 (Circular 025 de 2024)"
        if anio == 2025
        else "Manual Tarifario SOAT 2026 (Circular 047 de 2025)",
        "catalogo": f"SOAT_{anio}",
        "atencion_integral": False,
        "seccion": None,
        "por_anio": [_39145_EN_2025, _39145_EN_2026]
        if anio == 2025
        else [_39145_EN_2026, _39145_EN_2025],
        "modalidad": "SOAT_PCT",
        "factor_uvb": propio["uvb"],
        "uvb_vigente": 11552 if anio == 2025 else 12110,
        "porcentaje_aplicado": -5.0,
        "valor_pesos": propio["valor_pesos"],
        "valor_formula": propio["valor_formula"],
        "estado": propio["estado"],
        "formula": propio["formula"],
    }


def _linea(concepto, codigo, uvb, valor, cuenta, impreso, difiere, pagina, formula):
    return {
        "concepto": concepto,
        "codigo_soat": codigo,
        "uvb": uvb,
        "valor_pesos": valor,
        "valor_formula": cuenta,
        "disponible": True,
        "motivo_no_disponible": None,
        "formula": formula,
        "valor_circular": impreso,
        "valor_circular_con_porcentaje": valor,
        "difiere_de_la_circular": difiere,
        "pagina": pagina,
    }


# 471102 con −16 % en 2025 (grupo 7), Circular 025 de 2024. Cada línea es lo impreso
# con el −16 % a la centena: $735.300 × 84 % = $617.652 → $617.700; $391.700 → $329.000;
# $103.300 → $86.800; $230.900 → $194.000; y los materiales 39303, impresos en $432.000
# (pág. 34) → $362.880 → $362.900, cuando la cuenta da 37,39 × $11.552 = $431.929,28 →
# $431.900 → $362.796 → $362.800. El total es la suma: $1.590.400. La cuenta con la
# suma de las UVB da 163,88 × $11.552 = $1.893.141,76 → $1.893.100 → $1.590.204 →
# $1.590.200.
_LINEAS_471102_2025 = [
    _linea(
        "Derechos de sala de cirugía",
        "39209",
        63.65,
        617700,
        617700,
        735300,
        False,
        34,
        "63,65 UVB × $11.552 = $735.284,8 → $735.300; con SOAT −16 %: $735.300 × 84 % = "
        "$617.652 → $617.700 (cada paso a la centena más próxima)",
    ),
    _linea(
        "Honorarios del cirujano/ginecoobstetra",
        "39005",
        33.91,
        329000,
        329000,
        391700,
        False,
        32,
        "33,91 UVB × $11.552 = $391.728,32 → $391.700; …",
    ),
    _linea(
        "Ayudantía quirúrgica",
        "39118",
        8.94,
        86800,
        86800,
        103300,
        False,
        33,
        "8,94 UVB × $11.552 = $103.274,88 → $103.300; …",
    ),
    _linea(
        "Servicios del anestesiólogo",
        "39105",
        19.99,
        194000,
        194000,
        230900,
        False,
        33,
        "19,99 UVB × $11.552 = $230.924,48 → $230.900; …",
    ),
    _linea(
        "Materiales, medicamentos, oxígeno y gases",
        "39303",
        37.39,
        362900,
        362800,
        432000,
        True,
        34,
        "Se usa el valor impreso en la Circular 025 de 2024 (decisión del auditor del "
        "27-10-2026); la cuenta con la UVB da $362.800 (37,39 UVB × $11.552 = $431.929,28 "
        "→ $431.900; con SOAT −16 %: $431.900 × 84 % = $362.796 → $362.800). Valor impreso "
        "(pág. 34) → $432.000; con SOAT −16 %: $432.000 × 84 % = $362.880 → $362.900",
    ),
]
_NOTA_CIRUGIA_2025 = (
    "El valor total es la suma de lo que imprime la Circular 025 de 2024 para cada "
    "componente del grupo quirúrgico 7 del Manual Tarifario SOAT 2025 (decisión del "
    "auditor del 27-10-2026): cuadra peso a peso con las líneas. Algún componente trae "
    "impreso un valor distinto de la cuenta con la UVB: se usó el valor impreso, y la "
    "cuenta con la suma de las UVB va al lado. A cada línea se le aplicó el ajuste "
    "contractual de menos 16 % sobre el valor impreso, a la centena, como a un código suelto."
)
_TOTAL_CIRUGIA_2025 = (
    "$617.700 + $329.000 + $86.800 + $194.000 + $362.900 = $1.590.400: la suma de lo "
    "impreso en la Circular 025 de 2024, cada línea con SOAT −16 %. La cuenta con las UVB: "
    "63,65 + 33,91 + 8,94 + 19,99 + 37,39 = 163,88 UVB; 163,88 UVB × $11.552 = "
    "$1.893.141,76 → $1.893.100; con SOAT −16 %: $1.893.100 × 84 % = $1.590.204 → "
    "$1.590.200 (cada paso a la centena más próxima)"
)
_CIRUGIA_2025 = {
    "codigo": "471102",
    "descripcion": "APENDICECTOMIA VIA ABIERTA",
    "norma": "Manual Tarifario SOAT 2025 (Circular 025 de 2024) · grupo quirúrgico 7",
    "catalogo": "CIRUGIA_POR_GRUPO",
    "modalidad": "CIRUGIA_GRUPO",
    "codigo_cups": "471102",
    "descripcion_cups": "APENDICECTOMIA VIA ABIERTA",
    "factor_uvb": 163.88,
    "factor_smdlv": None,
    "valor_pesos": 1590400,
    "valor_formula": 1590200,
    "uvb_vigente": 11552,
    "porcentaje_aplicado": -16.0,
    "grupo": "7",
    "desglose": _LINEAS_471102_2025,
    "componentes_faltantes": [],
    "estado": "difiere_de_la_circular",
    "formula": _NOTA_CIRUGIA_2025,
    "por_anio": [
        {
            "anio": 2025,
            "uvb": 163.88,
            "uvb_texto": "163,88",
            "valor_pesos": 1590400,
            "valor_formula": 1590200,
            "formula": _TOTAL_CIRUGIA_2025,
            "estado": "difiere_de_la_circular",
            "nota": _NOTA_CIRUGIA_2025,
        },
        {
            "anio": 2026,
            "uvb": 163.87,
            "uvb_texto": "163,87",
            "valor_pesos": 1667000,
            "valor_formula": 1667000,
            "formula": "63,65 + 33,91 + 8,94 + 19,98 + 37,39 = 163,87 UVB; 163,87 UVB × "
            "$12.110 = $1.984.465,7 → $1.984.500; con SOAT −16 %: $1.984.500 × 84 % = "
            "$1.666.980 → $1.667.000 (cada paso a la centena más próxima)",
            "estado": "verificado",
            "nota": None,
        },
    ],
}

# 873420 con año 2025: la propia del HUS es de las Resoluciones 054 y 124 de 2026.
_PROPIA_873420 = {
    "codigo": "873420",
    "descripcion": "RADIOGRAFIA DE RODILLA (AP, LATERAL)",
    "norma": "Tarifa propia HUS 2026 (AMBULATORIO) · Resolución 054 de 2026",
    "catalogo": "PROPIA_HUS",
    "modalidad": "PROPIA_HUS_FIJA",
    "codigo_cups": "873420",
    "codigo_ips": "873420AMB",
    "factor_uvb": None,
    "factor_smdlv": None,
    "valor_pesos": 61100,
    "anio_del_valor": 2026,
    "uvb_vigente": 11552,
    "porcentaje_aplicado": 0,
    "formula": "Es la tarifa de 2026, como referencia: el motor no tiene la resolución de "
    "tarifas del HUS de 2025. Tarifa institucional propia del HUS (AMBULATORIO).",
}

# 906223 → SOAT 19547, 13,62 UVB. 2025: la Circular imprime $157.400 (pág. 9);
# × 95 % = $149.530 → $149.500 (la cuenta da $149.400); × 92 % = $144.808 → $144.800.
# 2026: 13,62 × $12.110 = $164.938,2 → $164.900; × 95 % → $156.700; × 92 % → $151.700.
_19547_2025_M5 = {
    "anio": 2025,
    "uvb": 13.62,
    "uvb_texto": "13,62",
    "valor_pesos": 149500,
    "valor_formula": 149400,
    "valor_circular": 157400,
    "valor_circular_con_porcentaje": 149500,
    "formula": "Se usa el valor impreso en la Circular 025 de 2024 (decisión del auditor del "
    "27-10-2026); la cuenta con la UVB da $149.400 (…). Valor impreso (pág. 9) → $157.400; "
    "con SOAT −5 %: $157.400 × 95 % = $149.530 → $149.500",
    "pagina": 9,
    "estado": "difiere_de_la_circular",
    "nota": "La Circular 025 de 2024 imprime $157.400 para este código (pág. 9). Se usa el "
    "valor impreso en la Circular 025 de 2024 (decisión del auditor del 27-10-2026); la "
    "cuenta con la UVB da $149.400.",
}
_19547_2026_M5 = {
    "anio": 2026,
    "uvb": 13.62,
    "uvb_texto": "13,62",
    "valor_pesos": 156700,
    "valor_formula": 156700,
    "valor_circular": None,
    "valor_circular_con_porcentaje": None,
    "formula": "13,62 UVB × $12.110 = $164.938,2 → $164.900; con SOAT −5 %: $164.900 × 95 % "
    "= $156.655 → $156.700 (cada paso a la centena más próxima)",
    "pagina": None,
    "estado": "verificado",
    "nota": None,
}


def _pactada(formula: str, valor, **extra) -> dict:
    base = {
        "codigo": "906223",
        "descripcion": "HEPATITIS B ANTICUERPO SUPERFICIE",
        "norma": "Contrato C-PRUEBA-1 · EPS DE PRUEBA",
        "catalogo": "PACTADO",
        "modalidad": "PACTADO",
        "eps": "EPS DE PRUEBA",
        "contrato_numero": "C-PRUEBA-1",
        "tipo_tarifa": "SOAT_PORCENTAJE",
        "factor_texto": "SOAT −5 %",
        "codigo_cups": "906223",
        "factor_uvb": None,
        "factor_smdlv": None,
        "valor_pesos": valor,
        "valor_formula": None,
        "anio_del_valor": None,
        "uvb_vigente": 11552,
        "porcentaje_aplicado": 0,
        "vigencia_desde": None,
        "vigencia_hasta": None,
        "vigencia_del_contrato": "sin_vigencia",
        "aviso_vigencia": None,
        "formula": formula,
    }
    base.update(extra)
    return base


# ─── El arnés: las funciones de la página, con un DOM mínimo ───────────────

_PRELUDIO = r"""
var TOASTS = [], AVISOS = [], FETCHES = [];
function toast(t, m, tipo){ TOASTS.push([t, m, tipo]); }
function avisarNoCargo(q, e){ AVISOS.push([q, String(e)]); }
function authH(){ return {}; }
function escHtml(v){ if(v===null||v===undefined) return ''; return String(v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;'); }
function fmtCOP(v){ return '$' + String(Math.round(Number(v)||0)).replace(/\B(?=(\d{3})+(?!\d))/g, '.'); }
var ELS = {};
function _el(id){
  if(!ELS[id]) ELS[id] = {id: id, value: '', innerHTML: '', textContent: '', hidden: false, disabled: false,
    attrs: {}, options: [], dataset: {},
    setAttribute: function(k, v){ this.attrs[k] = String(v); }, removeAttribute: function(k){ delete this.attrs[k]; },
    getAttribute: function(k){ return this.attrs[k]; }, scrollIntoView: function(){}, focus: function(){} };
  return ELS[id];
}
var RADIOS = [{name: 'liq-modo', value: 'codigo', checked: true}, {name: 'liq-modo', value: 'grupo', checked: false}];
var document = {
  getElementById: _el,
  querySelector: function(sel){
    if(sel.indexOf(':checked') >= 0) return RADIOS.filter(function(r){ return r.checked; })[0] || null;
    var m = /value="([^"]+)"/.exec(sel);
    return m ? (RADIOS.filter(function(r){ return r.value === m[1]; })[0] || null) : null;
  },
  querySelectorAll: function(){ return []; }
};
var window = globalThis;
var RESPUESTAS = [];
async function fetch(url){
  FETCHES.push(url);
  for(var i = 0; i < RESPUESTAS.length; i++){ if(url.indexOf(RESPUESTAS[i][0]) === 0) return RESPUESTAS[i][1](url); }
  throw new TypeError('Failed to fetch');
}
function resp(status, cuerpo){
  return {status: status, ok: status >= 200 && status < 300, json: async function(){
    if(typeof cuerpo === 'string') return JSON.parse(cuerpo);
    return JSON.parse(JSON.stringify(cuerpo));
  }};
}
_el('liq-modalidad').value = 'AMBOS';
_el('liq-pct').value = '-5';
_el('liq-anio').value = '2026';
_el('liq-anio').options = [{value: '2026', textContent: '2026'}, {value: '2025', textContent: '2025'}];
"""

_EPILOGO = r"""
  var salida = {toasts: TOASTS, avisos: AVISOS, fetches: FETCHES, els: {}};
  Object.keys(ELS).forEach(function(k){
    var e = ELS[k];
    salida.els[k] = {innerHTML: e.innerHTML, textContent: e.textContent, value: e.value, hidden: e.hidden};
  });
  process.stdout.write(JSON.stringify(salida));
"""


def _codigo_del_liquidador() -> str:
    pagina = INDEX.read_text(encoding="utf-8")
    ini = pagina.index("// ─── Liquidador de tarifas (SOAT UVB")
    fin = pagina.index("async function consultarNormativa(", ini)
    return pagina[ini:fin]


def _correr(escenario: str, tmp_path: Path) -> dict:
    guion = tmp_path / "liquidador.js"
    guion.write_text(
        _PRELUDIO
        + _codigo_del_liquidador()
        + "\n(async function(){\n"
        + escenario
        + _EPILOGO
        + "})().catch(function(e){ console.error(e && e.stack || e); process.exit(3); });\n",
        encoding="utf-8",
    )
    r = subprocess.run(
        ["node", str(guion)], capture_output=True, text=True, timeout=60, encoding="utf-8"
    )
    assert r.returncode == 0, f"El liquidador reventó:\n{r.stderr[-3000:]}"
    return json.loads(r.stdout)


def _buscar(respuesta: dict, tmp_path: Path, *, anio: str, q: str = "x", modalidad="AMBOS"):
    escenario = (
        f"_el('liq-q').value = {json.dumps(q)};\n"
        f"_el('liq-anio').value = {json.dumps(anio)};\n"
        f"_el('liq-modalidad').value = {json.dumps(modalidad)};\n"
        f"RESPUESTAS.push(['/tarifa-liquidador/buscar', function(){{ return resp(200, "
        f"{json.dumps(respuesta, ensure_ascii=False)}); }}]);\n"
        "await liquidarTarifa();\n"
    )
    return _correr(escenario, tmp_path)


def _grupo(respuesta: dict, tmp_path: Path, *, grupo: str = "7", pct: str = "0", anio="2025"):
    escenario = (
        f"_el('liq-grupo').value = {json.dumps(grupo)};\n"
        f"_el('liq-pct').value = {json.dumps(pct)};\n"
        f"_el('liq-anio').value = {json.dumps(anio)};\n"
        f"RESPUESTAS.push(['/tarifa-liquidador/grupo', function(){{ return resp(200, "
        f"{json.dumps(respuesta, ensure_ascii=False)}); }}]);\n"
        "await liquidarGrupo();\n"
    )
    return _correr(escenario, tmp_path)["els"]["liq-grupo-resultados"]["innerHTML"]


def _plano(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).replace(" ", " ").strip()


class _Filas(HTMLParser):
    """Las filas de la tabla de afuera, cada una con el texto de sus celdas.
    Lo de una tabla de adentro (el desglose) queda en la celda que la contiene."""

    def __init__(self):
        super().__init__()
        self.prof = 0
        self.filas: list[list[str]] = []
        self.celda: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.prof += 1
        elif self.prof == 1 and tag == "tr":
            self.filas.append([])
        elif self.prof == 1 and tag in ("td", "th"):
            self.celda = []
        if tag == "br" and self.celda is not None:
            self.celda.append(" ")

    def handle_endtag(self, tag):
        if tag == "table":
            self.prof -= 1
        elif self.prof == 1 and tag in ("td", "th") and self.celda is not None:
            self.filas[-1].append(re.sub(r"\s+", " ", " ".join(self.celda)).strip())
            self.celda = None

    def handle_data(self, data):
        if self.celda is not None:
            self.celda.append(data.replace(" ", " "))


def _filas(html: str) -> list[list[str]]:
    p = _Filas()
    p.feed(html)
    return [f for f in p.filas if f]


def _fila(html: str, codigo: str, catalogo: str = "") -> list[str]:
    for f in _filas(html):
        if f[0] == codigo and catalogo in " ".join(f):
            return f
    raise AssertionError(f"no está la fila {codigo} {catalogo}: {_filas(html)}")


def _desglose(html: str) -> str:
    """El desglose de la cirugía: la tabla de adentro y las notas que la siguen."""
    i = html.index('class="liq-desglose"')
    j = html.index("</table>", i) + len("</table>")
    return html[i : html.index("</td>", j)]


def _lineas_del_desglose(html: str) -> list[list[str]]:
    filas = re.findall(r"<tr[^>]*>(.*?)</tr>", _desglose(html), re.S)
    return [[_plano(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", f, re.S)] for f in filas]


# Columnas: Código, Descripción, Factor, Catálogo, Valor <año pedido>, Valor <otro año>.
_PRINCIPAL, _OTRO = 4, 5


def _cifras(texto: str) -> list[str]:
    return [re.sub(r"\s", "", m) for m in re.findall(r"\$\s?\d{1,3}(?:\.\d{3})*", texto)]


def _pesos(cifra: str) -> int:
    return int(cifra.replace("$", "").replace(".", ""))


# ─── 1. El año 2025: el valor impreso, con una sola frase ──────────────────
#
# Yesid decidió el 27-10-2026 («El que imprime la Circular (Recomendado)», en
# docs/DECISIONES_DEL_AUDITOR.md, P-122): en esos códigos el liquidador usa el valor
# impreso y muestra la cuenta al lado. El servidor ya manda lo impreso en
# `valor_pesos` y la frase en la fórmula; la pantalla no arma la suya.

_TEXTOS_VIEJOS = (
    "Cuál se cobra",
    "lo decide el auditor",
    "no trae todavía",
    "La Circular de 2025 imprime",
    "Difiere de la Circular",
)


class TestElAnio2025UsaElValorImpreso:
    def test_la_columna_principal_es_lo_impreso_con_el_porcentaje(self, tmp_path):
        out = _buscar(_respuesta(2025, [_soat_39145(2025)]), tmp_path, anio="2025", q="39145")
        fila = _fila(out["els"]["liq-resultados"]["innerHTML"], "39145")
        principal = fila[_PRINCIPAL]
        assert _cifras(principal)[0] == "$81.600", principal  # lo impreso, con −5 %
        assert _SELLO in principal, principal

    def test_una_sola_frase_en_la_fila_con_la_cuenta_al_lado(self, tmp_path):
        out = _buscar(_respuesta(2025, [_soat_39145(2025)]), tmp_path, anio="2025", q="39145")
        texto = " ".join(_fila(out["els"]["liq-resultados"]["innerHTML"], "39145"))
        assert texto.count(_FRASE) == 1, texto
        assert "la cuenta con la UVB da $81.500" in texto, texto
        for viejo in _TEXTOS_VIEJOS:
            assert viejo not in texto, (viejo, texto)

    def test_la_columna_de_2025_al_lado_de_2026_tambien(self, tmp_path):
        out = _buscar(_respuesta(2026, [_soat_39145(2026)]), tmp_path, anio="2026", q="39145")
        fila = _fila(out["els"]["liq-resultados"]["innerHTML"], "39145")
        assert _SELLO not in fila[_PRINCIPAL]
        assert _cifras(fila[_PRINCIPAL])[0] == "$85.600", fila
        assert _SELLO in fila[_OTRO], fila
        assert _cifras(fila[_OTRO])[0] == "$81.600" and "$81.500" in fila[_OTRO], fila
        assert " ".join(fila).count(_FRASE) == 1, fila

    def test_a_soat_pleno_la_cifra_es_la_impresa(self, tmp_path):
        v = dict(
            _39145_EN_2025,
            valor_pesos=85900,
            valor_formula=85800,
            valor_circular_con_porcentaje=85900,
            formula="Se usa el valor impreso en la Circular 025 de 2024 (decisión del auditor "
            "del 27-10-2026); la cuenta con la UVB da $85.800 (7,43 UVB × $11.552 = "
            "$85.831,36 → $85.800). Valor impreso (pág. 34) → $85.900",
        )
        fila_soat = dict(
            _soat_39145(2025),
            por_anio=[v, _39145_EN_2026],
            valor_pesos=85900,
            valor_formula=85800,
            formula=v["formula"],
        )
        out = _buscar(_respuesta(2025, [fila_soat], pct=0), tmp_path, anio="2025", q="39145")
        fila = _fila(out["els"]["liq-resultados"]["innerHTML"], "39145")
        assert _cifras(fila[_PRINCIPAL])[0] == "$85.900", fila
        assert "$85.800" in " ".join(fila), fila

    def test_el_19646_no_dice_smdlv(self, tmp_path):
        """Circular 025, pág. 11: la UVB no se lee; se usa lo impreso, $8.300."""
        formula = (
            "La UVB de este código no se puede leer en la Circular 025 de 2024 (pág. 11). Se "
            "usa el valor impreso en la Circular 025 de 2024 (decisión del auditor del "
            "27-10-2026). Valor impreso (pág. 11) → $8.300"
        )
        en_2025 = {
            "anio": 2025,
            "uvb": None,
            "uvb_texto": None,
            "valor_pesos": 8300,
            "valor_formula": None,
            "valor_circular": 8300,
            "valor_circular_con_porcentaje": 8300,
            "formula": formula,
            "pagina": 11,
            "estado": "verificado",
            "nota": "La UVB de este código no se puede leer en la Circular 025 de 2024 (pág. "
            "11). Se usa el valor impreso en la Circular 025 de 2024 (decisión del auditor del "
            "27-10-2026): $8.300; no hay cuenta con la UVB.",
        }
        fila_soat = {
            "codigo": "19646",
            "descripcion": "Leucocitos, recuento total",
            "norma": "Manual Tarifario SOAT 2025 (Circular 025 de 2024)",
            "catalogo": "SOAT_2025",
            "por_anio": [en_2025, dict(_39145_EN_2026, uvb=0.718, valor_pesos=8700)],
            "modalidad": "SOAT_PLENO",
            "factor_uvb": None,
            "valor_pesos": 8300,
            "valor_formula": None,
            "estado": "verificado",
            "formula": formula,
        }
        out = _buscar(_respuesta(2025, [fila_soat], pct=0), tmp_path, anio="2025", q="19646")
        fila = _fila(out["els"]["liq-resultados"]["innerHTML"], "19646")
        assert "SMDLV" not in fila[2] and "UVB ilegible" in fila[2], fila
        assert _cifras(fila[_PRINCIPAL])[0] == "$8.300", fila
        assert " ".join(fila).count(_FRASE) == 1, fila

    def test_tarifas_mas_consultadas_dice_la_frase_una_vez(self, tmp_path):
        ficha = {
            "anios": [{"anio": 2026, "tabla_cargada": True}, {"anio": 2025, "tabla_cargada": True}],
            "frecuentes": [
                {
                    "categoria": "Consultas",
                    "codigo": "39145",
                    "descripcion": "Consulta de urgencias",
                    "pagina_2026": 43,
                    "valores": [
                        dict(_39145_EN_2026, valor_pesos=90100),
                        dict(_39145_EN_2025, valor_pesos=85900, valor_formula=85800),
                    ],
                }
            ],
        }
        escenario = (
            "RESPUESTAS.push(['/tarifa-liquidador/ficha', function(){ return resp(200, "
            + json.dumps(ficha, ensure_ascii=False)
            + "); }]);\nawait liqFichaCargar(true);\n"
        )
        html = _correr(escenario, tmp_path)["els"]["liq-frecuentes-cuerpo"]["innerHTML"]
        texto = _plano(html)
        assert texto.count(_FRASE) == 1, texto
        assert _SELLO in texto and "$85.900" in texto, texto


# ─── 1b. La cirugía de 2025: cada línea, lo impreso; el total, su suma ─────


class TestLaCirugiaDe2025:
    def _html(self, tmp_path):
        out = _buscar(_respuesta(2025, [_CIRUGIA_2025], pct=-16), tmp_path, anio="2025", q="471102")
        return out["els"]["liq-resultados"]["innerHTML"]

    def test_cada_linea_es_lo_impreso_con_el_porcentaje(self, tmp_path):
        lineas = _lineas_del_desglose(self._html(tmp_path))
        valores = [_cifras(lin[3])[0] for lin in lineas]
        assert valores == ["$617.700", "$329.000", "$86.800", "$194.000", "$362.900"], lineas

    def test_el_total_cuadra_con_la_suma_de_las_lineas(self, tmp_path):
        html = self._html(tmp_path)
        lineas = _lineas_del_desglose(html)
        suma = sum(_pesos(_cifras(lin[3])[0]) for lin in lineas)
        total = _cifras(_fila(html, "471102")[_PRINCIPAL])[0]
        assert suma == _pesos(total) == 1_590_400, (suma, total)

    def test_la_cuenta_del_total_va_al_lado(self, tmp_path):
        principal = _fila(self._html(tmp_path), "471102")[_PRINCIPAL]
        assert _SELLO in principal and "$1.590.200" in principal, principal

    def test_solo_la_linea_que_difiere_lleva_el_sello_y_su_cuenta(self, tmp_path):
        lineas = _lineas_del_desglose(self._html(tmp_path))
        con_sello = [lin[1] for lin in lineas if _SELLO in lin[3]]
        assert con_sello == ["39303"], lineas
        assert "la cuenta con la UVB da $362.800" in lineas[4][3], lineas[4]

    def test_sin_los_textos_viejos(self, tmp_path):
        texto = _plano(self._html(tmp_path))
        for viejo in _TEXTOS_VIEJOS + ("imprime —",):
            assert viejo not in texto, (viejo, texto)


# ─── 1c. El modo «Grupo quirúrgico» ────────────────────────────────────────

_GRUPO_07_2025_M16 = {
    "grupo": "7",
    "etiqueta": "Grupo 07",
    "grupo_especial": False,
    "porcentaje_aplicado": -16.0,
    "anio": 2025,
    "nota": _NOTA_CIRUGIA_2025,
    "advertencia": None,
    "por_anio": [
        {
            "grupo": "7",
            "anio": 2025,
            "lineas": _LINEAS_471102_2025,
            "total_uvb": 163.88,
            "total_pesos": 1590400,
            "total_con_la_uvb": 1590200,
            "estado": "difiere_de_la_circular",
            "total_rotulo": "Total (suma de lo impreso para cada componente del grupo)",
            "formula_total": _TOTAL_CIRUGIA_2025,
            "nota": _NOTA_CIRUGIA_2025,
        },
        {
            "grupo": "7",
            "anio": 2026,
            "lineas": [
                dict(ln, valor_pesos=v, difiere_de_la_circular=None, formula="…")
                for ln, v in zip(
                    _LINEAS_471102_2025, (647500, 345000, 91000, 203300, 380400), strict=True
                )
            ],
            "total_uvb": 163.87,
            "total_pesos": 1667000,
            "total_con_la_uvb": 1667000,
            "estado": "verificado",
            "total_rotulo": "Total (suma de las UVB del grupo)",
            "formula_total": "63,65 + 33,91 + 8,94 + 19,98 + 37,39 = 163,87 UVB; …",
            "nota": "El valor total sale de la suma de las UVB de los componentes del grupo "
            "quirúrgico 7 del Manual Tarifario SOAT 2026 (Circular 047 de 2025).",
        },
    ],
}


class TestElModoGrupo:
    def test_2025_con_su_tabla_trae_sus_cifras(self, tmp_path):
        html = _grupo(_GRUPO_07_2025_M16, tmp_path, pct="-16")
        texto = _plano(html)
        assert "No verificado" not in texto, texto
        materiales = _fila(html, "Materiales, medicamentos, oxígeno y gases")
        assert _cifras(materiales[3])[0] == "$362.900" and _SELLO in materiales[3], materiales

    def test_el_total_de_2025_cuadra_con_sus_lineas(self, tmp_path):
        filas = _filas(_grupo(_GRUPO_07_2025_M16, tmp_path, pct="-16"))
        lineas, total = filas[1:-1], filas[-1]
        suma = sum(_pesos(_cifras(f[3])[0]) for f in lineas)
        assert suma == _pesos(_cifras(total[3])[0]) == 1_590_400, (suma, total)
        assert "$1.590.200" in total[3], total  # la cuenta, al lado

    def test_cada_anio_dice_de_donde_sale_su_total(self, tmp_path):
        texto = _plano(_grupo(_GRUPO_07_2025_M16, tmp_path, pct="-16"))
        assert "suma de lo impreso para cada componente" in texto, texto
        assert "suma de las UVB del grupo" in texto, texto

    def test_la_nota_del_anio_pedido_no_se_repite(self, tmp_path):
        texto = _plano(_grupo(_GRUPO_07_2025_M16, tmp_path, pct="-16"))
        assert texto.count("cuadra peso a peso con las líneas") == 1, texto


# ─── 2. El rótulo de las unidades ──────────────────────────────────────────


class TestElRotuloDelSmdlv:
    def _rotulo(self, tmp_path, anio, **extra):
        out = _buscar(
            _respuesta(anio, [_soat_39145(anio)], **extra), tmp_path, anio=str(anio), q="39145"
        )
        return out["els"]["liq-unidades"]["textContent"]

    def test_2025_sin_smdlv_propio_dice_sin_dato(self, tmp_path):
        rotulo = self._rotulo(tmp_path, 2025, smdlv_propio=False)
        assert "UVB 2025: $11.552" in rotulo
        assert "SMDLV 2025: sin dato" in rotulo and "58.375" not in rotulo, rotulo

    def test_si_el_servidor_no_manda_el_indicador_2025_tampoco_lo_inventa(self, tmp_path):
        rotulo = self._rotulo(tmp_path, 2025)
        assert "SMDLV 2025: sin dato" in rotulo and "58.375" not in rotulo, rotulo

    def test_2026_sigue_con_el_suyo_aproximado(self, tmp_path):
        assert "SMDLV 2026: $58.375 (aproximado)" in self._rotulo(tmp_path, 2026)
        assert "SMDLV 2026: $58.375" in self._rotulo(tmp_path, 2026, smdlv_propio=True)

    def test_si_el_servidor_dice_que_es_propio_se_muestra(self, tmp_path):
        assert "SMDLV 2025: $58.375" in self._rotulo(tmp_path, 2025, smdlv_propio=True)


# ─── 5. La cifra va en la columna de su año ────────────────────────────────


class TestLaCifraVaEnLaColumnaDeSuAnio:
    def test_la_propia_del_hus_de_2026_sale_en_la_columna_de_2026(self, tmp_path):
        out = _buscar(_respuesta(2025, [_PROPIA_873420], pct=0), tmp_path, anio="2025")
        fila = _fila(out["els"]["liq-resultados"]["innerHTML"], "873420", "PROPIA HUS")
        assert "sin resolución de 2025 (se muestra la de 2026)" in fila[_PRINCIPAL], fila
        assert "$61.100" not in fila[_PRINCIPAL], fila
        assert "$61.100" in fila[_OTRO], fila

    def test_con_2026_la_propia_sigue_en_su_sitio(self, tmp_path):
        out = _buscar(_respuesta(2026, [_PROPIA_873420], pct=0), tmp_path, anio="2026")
        fila = _fila(out["els"]["liq-resultados"]["innerHTML"], "873420", "PROPIA HUS")
        assert "$61.100" in fila[_PRINCIPAL], fila

    def test_la_propia_sin_cifra_no_sale_en_cero(self, tmp_path):
        """El servidor ya no recalcula una propia de 2025 con el SMDLV de 2026: sin cifra."""
        propia = dict(
            _PROPIA_873420,
            modalidad="PROPIA_HUS",
            valor_pesos=None,
            anio_del_valor=None,
            factor_smdlv=21.46,
        )
        out = _buscar(_respuesta(2025, [propia], pct=0), tmp_path, anio="2025")
        fila = _fila(out["els"]["liq-resultados"]["innerHTML"], "873420", "PROPIA HUS")
        assert "$" not in fila[_PRINCIPAL] and "—" in fila[_PRINCIPAL], fila
        assert "$" not in fila[_OTRO], fila


# ─── 2b. Las pactadas: su año y su vigencia los dice el servidor ───────────


class TestLasPactadasYSuVigencia:
    def test_la_columna_sale_de_anio_del_valor_y_no_del_texto(self, tmp_path):
        """El texto dice «SOAT plena 2026», pero el servidor dice que la cifra es de 2025:
        manda el campo (antes la pantalla leía el año en la fórmula)."""
        pactada = _pactada(
            "Pactado SOAT −5 % en el contrato C-PRUEBA-1 con EPS DE PRUEBA. Tarifa SOAT "
            "plena 2026 del código 19547: $164.900.",
            149500,
            anio_del_valor=2025,
            vigencia_del_contrato="todo_el_anio",
            por_anio=[
                dict(_19547_2025_M5, vigencia_del_contrato="todo_el_anio"),
                dict(_19547_2026_M5, vigencia_del_contrato="todo_el_anio"),
            ],
        )
        out = _buscar(_respuesta(2025, [pactada]), tmp_path, anio="2025")
        fila = _fila(out["els"]["liq-resultados"]["innerHTML"], "906223", "PACTADO")
        assert _cifras(fila[_PRINCIPAL])[0] == "$149.500", fila
        assert "se muestra la de" not in fila[_PRINCIPAL], fila

    def test_con_anio_del_valor_2026_la_cifra_va_a_su_columna(self, tmp_path):
        pactada = _pactada(
            "Valor pactado en el contrato C-PRUEBA-1 con EPS DE PRUEBA.",
            150000,
            tipo_tarifa="VALOR_FIJO",
            factor_texto="VALOR_FIJO",
            anio_del_valor=2026,
        )
        out = _buscar(_respuesta(2025, [pactada]), tmp_path, anio="2025")
        fila = _fila(out["els"]["liq-resultados"]["innerHTML"], "906223", "PACTADO")
        assert "$150.000" not in fila[_PRINCIPAL] and "se muestra la de 2026" in fila[_PRINCIPAL]
        assert "$150.000" in fila[_OTRO], fila

    def test_el_valor_fijo_no_muestra_la_clave_interna(self, tmp_path):
        pactada = _pactada(
            "Valor pactado.",
            150000,
            tipo_tarifa="VALOR_FIJO",
            factor_texto="VALOR_FIJO",
            anio_del_valor=2026,
        )
        out = _buscar(_respuesta(2026, [pactada]), tmp_path, anio="2026")
        fila = _fila(out["els"]["liq-resultados"]["innerHTML"], "906223", "PACTADO")
        assert "VALOR_FIJO" not in fila[2] and "valor fijo" in fila[2], fila

    def test_el_aviso_de_vigencia_va_junto_a_la_cifra(self, tmp_path):
        aviso = "el contrato rige solo desde el 01-07-2025: revise la fecha del servicio"
        # 28-10-2026 (ronda 3): la fórmula del servidor ya no repite el aviso; va en
        # `aviso_vigencia` y la pantalla lo pone una vez, junto a la cifra.
        pactada = _pactada(
            "Pactado SOAT −5 %… Si el servicio se prestó mientras regía el contrato…",
            149500,
            anio_del_valor=2025,
            vigencia_desde="2025-07-01",
            vigencia_hasta="2026-06-30",
            vigencia_del_contrato="parte_del_anio",
            aviso_vigencia=aviso,
            por_anio=[
                dict(_19547_2025_M5, vigencia_del_contrato="parte_del_anio"),
                dict(_19547_2026_M5, vigencia_del_contrato="parte_del_anio"),
            ],
        )
        out = _buscar(_respuesta(2025, [pactada]), tmp_path, anio="2025")
        fila = _fila(out["els"]["liq-resultados"]["innerHTML"], "906223", "PACTADO")
        assert _cifras(fila[_PRINCIPAL])[0] == "$149.500", fila
        assert "rige solo desde el 01-07-2025" in fila[_PRINCIPAL], fila
        assert " ".join(fila).count("rige solo desde el 01-07-2025") == 1, fila
        assert "Rige solo parte del año" in fila[_OTRO], fila
        assert "revise la fecha del servicio" in fila[_OTRO].lower(), fila

    def test_el_contrato_que_no_regia_no_da_cifra_de_ese_anio(self, tmp_path):
        """MG-06: un contrato de 2026, con un servicio de 2025, no se llama pactado y no
        pone la cifra de 2025 (el servidor la manda en `por_anio` con «fuera_del_anio»)."""
        no_vigente = _pactada(
            "Pactado SOAT −8 % en el contrato C-2026 con EPS DE 2026. El contrato rige desde "
            "el 01-01-2026: no cubre un servicio prestado en 2025.",
            None,
            catalogo="CONTRATO_NO_VIGENTE",
            eps="EPS DE 2026",
            factor_texto="SOAT −8 %",
            vigencia_desde="2026-01-01",
            vigencia_hasta="2026-12-31",
            vigencia_del_contrato="fuera_del_anio",
            por_anio=[
                dict(
                    _19547_2025_M5,
                    valor_pesos=144800,
                    valor_formula=144700,
                    vigencia_del_contrato="fuera_del_anio",
                ),
                dict(_19547_2026_M5, valor_pesos=151700, vigencia_del_contrato="todo_el_anio"),
            ],
        )
        out = _buscar(
            _respuesta(2025, [no_vigente], pct=0, total_contratos_no_vigentes=1),
            tmp_path,
            anio="2025",
        )
        html = out["els"]["liq-resultados"]["innerHTML"]
        fila = _fila(html, "906223", "EPS DE 2026")
        assert "PACTADO" not in fila[3] and "NO VIGENTE EN 2025" in fila[3], fila
        assert "SOAT 2025" not in fila[3] and "SMDLV" not in fila[2], fila
        assert (
            "$" not in fila[_PRINCIPAL]
            and "no cubre un servicio prestado en 2025" in (fila[_PRINCIPAL])
        ), fila
        assert _cifras(fila[_OTRO])[0] == "$151.700", fila
        assert "1 contrato" in _plano(html) and "no cubre" in _plano(html), _plano(html)

    def test_la_columna_de_un_anio_que_el_contrato_no_cubre_va_sin_cifra(self, tmp_path):
        de_2025 = _pactada(
            "Pactado SOAT −5 % en el contrato C-2025 con EPS DE 2025.",
            149500,
            anio_del_valor=2025,
            vigencia_desde="2025-01-01",
            vigencia_hasta="2025-12-31",
            vigencia_del_contrato="todo_el_anio",
            por_anio=[
                dict(_19547_2025_M5, vigencia_del_contrato="todo_el_anio"),
                dict(_19547_2026_M5, vigencia_del_contrato="fuera_del_anio"),
            ],
        )
        out = _buscar(_respuesta(2025, [de_2025]), tmp_path, anio="2025")
        fila = _fila(out["els"]["liq-resultados"]["innerHTML"], "906223", "PACTADO")
        assert "$" not in fila[_OTRO], fila
        assert "no cubre un servicio prestado en 2026" in fila[_OTRO], fila


# ─── 3. Sin la tabla 2025 ───────────────────────────────────────────────────

_SIN_TABLA = (
    "La tabla SOAT de 2025 no está cargada y verificada en este equipo, o falta su UVB: "
    "ese año va sin cifra."
)


class TestSinLaTabla2025:
    def _cirugia(self) -> dict:
        lineas = [
            dict(
                concepto=ln["concepto"],
                codigo_soat=ln["codigo_soat"],
                uvb=None,
                valor_pesos=None,
                disponible=False,
                motivo_no_disponible=_SIN_TABLA,
                formula=None,
            )
            for ln in _LINEAS_471102_2025
        ]
        return dict(
            _CIRUGIA_2025,
            factor_uvb=None,
            valor_pesos=None,
            valor_formula=None,
            desglose=lineas,
            componentes_faltantes=[ln["concepto"] for ln in lineas],
            estado="no_verificado",
            formula=_SIN_TABLA + " No se liquida 2025 con la tabla de 2026: el valor de 2026 "
            "va en su columna.",
            por_anio=[
                {"anio": 2025, "estado": "no_verificado", "nota": _SIN_TABLA},
                dict(_CIRUGIA_2025["por_anio"][1], valor_pesos=1885300),
            ],
        )

    def test_el_codigo_sin_tabla_no_sale_en_cero(self, tmp_path):
        fila_sin = {
            "codigo": "39145",
            "descripcion": "Consulta de urgencias",
            "norma": "Manual Tarifario SOAT 2025 (Circular 025 de 2024)",
            "catalogo": "SOAT_2025",
            "modalidad": "SOAT_NO_VERIFICADO",
            "factor_uvb": None,
            "uvb_vigente": 11552,
            "porcentaje_aplicado": -5.0,
            "valor_pesos": None,
            "estado": "no_verificado",
            "formula": _SIN_TABLA,
            "por_anio": [
                {"anio": 2025, "estado": "no_verificado", "nota": _SIN_TABLA},
                _39145_EN_2026,
            ],
        }
        out = _buscar(_respuesta(2025, [fila_sin]), tmp_path, anio="2025", q="39145")
        fila = _fila(out["els"]["liq-resultados"]["innerHTML"], "39145")
        assert "No verificado" in fila[_PRINCIPAL] and "$" not in fila[_PRINCIPAL], fila
        assert "tabla no verificada" in fila[2] and "SMDLV" not in fila[2], fila
        assert _cifras(fila[_OTRO])[0] == "$85.600", fila

    def test_la_cirugia_lleva_el_sello_como_las_demas(self, tmp_path):
        out = _buscar(_respuesta(2025, [self._cirugia()]), tmp_path, anio="2025", q="471102")
        fila = _fila(out["els"]["liq-resultados"]["innerHTML"], "471102")
        assert "No verificado" in fila[_PRINCIPAL] and "$" not in fila[_PRINCIPAL], fila
        assert "UVB (suma)" not in fila[2] and "tabla no verificada" in fila[2], fila
        assert _cifras(fila[_OTRO])[0] == "$1.885.300", fila

    def test_las_lineas_no_dicen_que_la_circular_no_las_tarifa(self, tmp_path):
        out = _buscar(_respuesta(2025, [self._cirugia()]), tmp_path, anio="2025", q="471102")
        html = out["els"]["liq-resultados"]["innerHTML"]
        texto = _plano(_desglose(html))
        assert "No tarifado en la Circular" not in texto, texto
        assert "Sin tarifa en la Circular para este grupo" not in texto, texto
        assert texto.count("No verificado") == 5, texto
        # La razón va una vez, en la fila; no repetida en cada línea.
        assert texto.count("no está cargada y verificada") == 0, texto

    def test_si_la_ficha_no_carga_la_entrada_no_se_queda_cargando(self, tmp_path):
        out = _correr("await liqFichaCargar(true);\n", tmp_path)
        entrada = out["els"]["liq-entrada-texto"]["innerHTML"]
        assert "skeleton" not in entrada and "no se muestra hasta que cargue" in entrada, entrada


# ─── 4. Si la ficha no carga ───────────────────────────────────────────────

_FICHA_EN_HTML = (
    "RESPUESTAS.push(['/tarifa-liquidador/ficha', function(){ return {status: 502, ok: false, "
    'json: async function(){ throw new SyntaxError("Unexpected token \'<\', \\"<html>Bad \\"... '
    'is not valid JSON"); }}; }]);\n'
)


def _alertas(out: dict) -> int:
    return sum(e["innerHTML"].count('role="alert"') for e in out["els"].values())


class TestSiLaFichaNoCarga:
    def test_una_respuesta_que_no_es_json_se_dice_en_castellano(self, tmp_path):
        out = _correr(_FICHA_EN_HTML + "await liqFichaCargar(true);\n", tmp_path)
        todo = " ".join(_plano(e["innerHTML"]) for e in out["els"].values())
        assert "Unexpected token" not in todo and "JSON" not in todo, todo
        assert "Error de red" not in todo, todo
        estado = _plano(out["els"]["liq-ficha-estado"]["innerHTML"])
        assert "no se pudo cargar la ficha" in estado.lower(), estado
        assert "no se pudo leer" in estado.lower(), estado
        assert "Reintentar" in estado

    def test_una_sola_caja_de_alerta(self, tmp_path):
        out = _correr(_FICHA_EN_HTML + "await liqFichaCargar(true);\n", tmp_path)
        assert _alertas(out) == 1, {
            k: v["innerHTML"] for k, v in out["els"].items() if 'role="alert"' in v["innerHTML"]
        }

    def test_el_selector_de_grupos_no_se_queda_cargando(self, tmp_path):
        out = _correr(_FICHA_EN_HTML + "await liqFichaCargar(true);\n", tmp_path)
        grupos = out["els"]["liq-grupo"]["innerHTML"]
        assert "No se pudieron cargar los grupos" in grupos, grupos
        assert "Cargando" not in grupos
        assert out["els"]["liq-grupo-reintentar"]["hidden"] is False

    def test_y_al_reintentar_con_exito_se_llena_y_se_quita_el_aviso(self, tmp_path):
        ficha = {
            "anios": [{"anio": 2026, "tabla_cargada": True}, {"anio": 2025, "tabla_cargada": True}],
            "grupos_quirurgicos": [{"grupo": "07", "etiqueta": "Grupo 07"}],
        }
        out = _correr(
            _FICHA_EN_HTML
            + "await liqFichaCargar(true);\n"
            + "RESPUESTAS.unshift(['/tarifa-liquidador/ficha', function(){ return resp(200, "
            + json.dumps(ficha)
            + "); }]);\nawait liqFichaCargar(true);\n",
            tmp_path,
        )
        assert "Grupo 07" in out["els"]["liq-grupo"]["innerHTML"]
        assert out["els"]["liq-grupo-reintentar"]["hidden"] is True
        assert out["els"]["liq-ficha-estado"]["hidden"] is True
        assert _alertas(out) == 0

    def test_sin_red_se_dice_en_castellano(self, tmp_path):
        out = _correr("await liqFichaCargar(true);\n", tmp_path)  # fetch lanza «Failed to fetch»
        todo = " ".join(_plano(e["innerHTML"]) for e in out["els"].values())
        assert "Failed to fetch" not in todo, todo
        assert "conexión" in _plano(out["els"]["liq-ficha-estado"]["innerHTML"]).lower()
        assert len(out["avisos"]) == 1  # este sí es un problema de conexión

    def test_con_la_sesion_vencida_no_dice_revise_la_conexion(self, tmp_path):
        out = _correr(
            "RESPUESTAS.push(['/tarifa-liquidador/ficha', function(){ return resp(401, "
            '{detail: "Not authenticated"}); }]);\nawait liqFichaCargar(true);\n',
            tmp_path,
        )
        assert out["avisos"] == []
        assert "sesión venció" in _plano(out["els"]["liq-ficha-estado"]["innerHTML"]).lower()

    def test_la_calculadora_tampoco_muestra_el_error_en_ingles(self, tmp_path):
        escenario = (
            "_el('liq-q').value = '39145';\n"
            "RESPUESTAS.push(['/tarifa-liquidador/buscar', function(){ return {status: 502, "
            "ok: false, json: async function(){ throw new SyntaxError(\"Unexpected token '<'\"); "
            "}}; }]);\nawait liquidarTarifa();\n"
        )
        caja = _plano(_correr(escenario, tmp_path)["els"]["liq-resultados"]["innerHTML"])
        assert "Unexpected token" not in caja and "Error de red" not in caja, caja
        assert "Reintentar" in caja

    def test_ni_el_grupo(self, tmp_path):
        escenario = "_el('liq-grupo').value = '07';\nawait liquidarGrupo();\n"
        caja = _plano(_correr(escenario, tmp_path)["els"]["liq-grupo-resultados"]["innerHTML"])
        assert "Failed to fetch" not in caja and "Error de red" not in caja, caja
        assert "conexión" in caja.lower()


# ─── 7. Pulsar un código de «Tarifas más consultadas» ──────────────────────


class TestPulsarUnCodigo:
    def test_con_solo_propias_un_codigo_soat_cambia_a_ambos_y_lo_avisa(self, tmp_path):
        escenario = (
            "_el('liq-modalidad').value = 'PROPIA';\n"
            "RESPUESTAS.push(['/tarifa-liquidador/buscar', function(){ return resp(200, "
            + json.dumps(_respuesta(2026, [_soat_39145(2026)]))
            + "); }]);\nliqUsarCodigo('39145', 'SOAT');\nawait new Promise(function(ok){ "
            "setTimeout(ok, 50); });\n"
        )
        out = _correr(escenario, tmp_path)
        assert out["els"]["liq-modalidad"]["value"] == "AMBOS"
        assert any("modalidad=AMBOS" in u for u in out["fetches"]), out["fetches"]
        assert any("Solo Propias" in (t[1] or "") for t in out["toasts"]), out["toasts"]

    def test_con_una_busqueda_en_curso_no_se_pierde_el_codigo(self, tmp_path):
        escenario = (
            "var soltar;\n"
            "var lenta = new Promise(function(ok){ soltar = ok; });\n"
            "var rapida = " + json.dumps(_respuesta(2026, [_soat_39145(2026)])) + ";\n"
            "RESPUESTAS.push(['/tarifa-liquidador/buscar?q=21102', async function(){ await lenta; "
            "return resp(200, rapida); }]);\n"
            "RESPUESTAS.push(['/tarifa-liquidador/buscar?q=39145', function(){ return resp(200, "
            "rapida); }]);\n"
            "_el('liq-q').value = '21102';\n"
            "var primera = liquidarTarifa();\n"
            "liqUsarCodigo('39145', 'SOAT');\n"
            "var campoDurante = _el('liq-q').value;\n"
            "soltar();\nawait primera;\n"
            "await new Promise(function(ok){ setTimeout(ok, 50); });\n"
            "FETCHES.push('campo durante: ' + campoDurante);\n"
        )
        out = _correr(escenario, tmp_path)
        assert "campo durante: 21102" in out["fetches"], out["fetches"]
        assert any(u.startswith("/tarifa-liquidador/buscar?q=39145") for u in out["fetches"]), out[
            "fetches"
        ]
        assert out["els"]["liq-q"]["value"] == "39145"


# ─── 3 y 6. Lo que se lee del HTML ─────────────────────────────────────────

HTML = INDEX.read_text(encoding="utf-8")
_I = HTML.index('<div class="panel" id="p-consulta-normativa">')
PANEL = HTML[_I : HTML.index("<!-- MULTI-CONCEPTO -->", _I)]


class TestLoQueSeLeeDelHtml:
    def test_la_etiqueta_soat_usa_un_azul_que_pasa_en_claro(self):
        """--c-teal2 (#1976D2) sobre --bg-subtle (#F5F7FA) da 4,29 a 1; --c-teal
        (#1565C0) da 5,35. Lo mide de verdad la prueba del navegador."""
        regla = re.search(r"#p-consulta-normativa \.liq-cat-soat\{([^}]*)\}", HTML).group(1)
        assert "var(--c-teal)" in regla and "--c-teal2" not in regla, regla

    def test_la_prueba_del_navegador_busca_antes_de_medir(self):
        guion = (RAIZ / "tests/test_frontend/navegador/pantalla.js").read_text(encoding="utf-8")
        medir = guion[guion.index("async function medirLiquidador(") :]
        medir = medir[: medir.index("\n}\n")]
        assert "liquidarTarifa(" in medir and "#liq-resultados" in medir

    def test_el_enlace_a_la_biblioteca_esta_en_el_titular_y_no_se_borra(self):
        hero = PANEL[: PANEL.index('<div class="liq-cuerpo">')]
        m = re.search(r'<a href="#cn-pregunta"[^>]*>([^<]+)</a>', hero)
        assert m and m.group(1).strip() == "Ir a la biblioteca de normas", hero
        # No vive dentro de lo que reemplaza la ficha al cargar.
        texto = re.search(r'<div id="liq-entrada-texto"[^>]*>.*?</div>', hero, re.S).group(0)
        assert "cn-pregunta" not in texto

    def test_datos_clave_y_la_entrada_larga_van_plegados(self):
        assert '<details id="liq-datos-clave"' in PANEL
        assert '<details id="liq-de-donde"' in PANEL

    def test_el_boton_buscar_va_junto_al_campo(self):
        """27-10-2026 (ronda 2): en el celular el botón quedaba 200 px debajo del campo,
        por debajo de la pantalla, después de modalidad, porcentaje y año."""
        campo = re.search(
            r'<div class="field[^"]*"[^>]*id="liq-campo-q">(.*?)\n            </div>', PANEL, re.S
        )
        assert campo, PANEL[:3000]
        assert 'id="liq-buscar"' in campo.group(1) and "Buscar y liquidar" in campo.group(1)
        assert "Buscar y liquidar" not in PANEL.replace(campo.group(0), "")

    def test_en_el_celular_cada_resultado_es_una_tarjeta(self):
        """27-10-2026 (ronda 2): a 390 px la primera cifra de la fila quedaba en x = 541,
        fuera de la caja de la tabla (de 36 a 354): había que deslizarla de lado."""
        bloques = re.findall(r"@media \(max-width:640px\)\{(.*?)\n\}", HTML, re.S)
        celular = next((b for b in bloques if "#liq-resultados" in b), "")
        assert celular, "falta la regla del celular del liquidador"
        assert "#liq-resultados .liq-tabla>table>tbody>tr{display:grid" in celular, celular
        assert "td[data-col]::before{content:attr(data-col)" in celular, celular


class TestLasCeldasDicenQueSon:
    """En la tarjeta del celular no hay encabezado: cada celda lleva su nombre."""

    def test_cada_celda_lleva_el_nombre_de_su_columna(self, tmp_path):
        out = _buscar(_respuesta(2025, [_soat_39145(2025)]), tmp_path, anio="2025", q="39145")
        html = out["els"]["liq-resultados"]["innerHTML"]
        for nombre in ("Descripción", "Factor", "Valor 2025", "Valor 2026"):
            assert f'data-col="{nombre}"' in html, nombre
        assert 'role="table"' in html and 'role="cell"' in html and 'role="rowheader"' in html


# ─── El servidor de verdad, por la pantalla de verdad ──────────────────────
#
# Mandamiento 12: las respuestas de arriba son copias; aquí se le piden al motor
# (TestClient, base en memoria, contratos de prueba inventados) y se pintan con las
# funciones de la página. Si el servidor cambia la forma, esto se entera.


@pytest.fixture(scope="module")
def motor():
    from datetime import datetime, timezone

    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from app.api.deps import get_usuario_actual
    from app.database import Base, get_db
    from app.main import app
    from app.models.db import TarifaContratadaRecord, UsuarioRecord

    def dia(a, m, d):
        return datetime(a, m, d, tzinfo=timezone.utc)

    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    sesion = sessionmaker(bind=engine)()
    for eps, contrato, pct, desde, hasta in (
        ("EPS DE 2026", "C-2026", -8, dia(2026, 1, 1), dia(2026, 12, 31)),
        ("EPS DE 2025", "C-2025", -5, dia(2025, 1, 1), dia(2025, 12, 31)),
        ("EPS A MEDIAS", "C-MEDIO", -5, dia(2025, 7, 1), dia(2026, 6, 30)),
    ):
        sesion.add(
            TarifaContratadaRecord(
                eps=eps,
                contrato_numero=contrato,
                codigo_cups="906223",
                descripcion="HEPATITIS B ANTICUERPO SUPERFICIE",
                valor_pactado=0.0,
                modalidad="SOAT UVB VIGENTE",
                tipo_tarifa="SOAT_PORCENTAJE",
                factor_ajuste=pct,
                vigencia_desde=desde,
                vigencia_hasta=hasta,
                activa=1,
            )
        )
    # 28-10-2026 (ronda 3): fechas al revés, valor fijo de 2026 y la ureterografía 877831.
    sesion.add_all(
        [
            TarifaContratadaRecord(
                eps="EPS AL REVES",
                contrato_numero="C-REVES",
                codigo_cups="906223",
                descripcion="HEPATITIS B ANTICUERPO SUPERFICIE",
                valor_pactado=0.0,
                modalidad="SOAT UVB VIGENTE",
                tipo_tarifa="SOAT_PORCENTAJE",
                factor_ajuste=-5,
                vigencia_desde=dia(2025, 12, 31),
                vigencia_hasta=dia(2025, 1, 1),
                activa=1,
            ),
            TarifaContratadaRecord(
                eps="EPS FIJA 2026",
                contrato_numero="F-2026",
                codigo_cups="906223",
                descripcion="HEPATITIS B ANTICUERPO SUPERFICIE",
                valor_pactado=150_000,
                modalidad="TARIFA PROPIA",
                tipo_tarifa="VALOR_FIJO",
                vigencia_desde=dia(2026, 1, 1),
                vigencia_hasta=dia(2026, 12, 31),
                activa=1,
            ),
            TarifaContratadaRecord(
                eps="EPS URETERO",
                contrato_numero="C-URETERO",
                codigo_cups="877831",
                descripcion="URETEROGRAFIA RETROGRADA A TRAVES DE CATETER O URETEROSTOMIA",
                valor_pactado=0.0,
                modalidad="SOAT UVB VIGENTE",
                tipo_tarifa="SOAT_PORCENTAJE",
                factor_ajuste=-5,
                activa=1,
            ),
        ]
    )
    sesion.commit()
    app.dependency_overrides[get_db] = lambda: iter([sesion]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: UsuarioRecord(
        id=1, email="a@b.c", rol="AUDITOR", activo=1, nombre="X"
    )
    try:
        with TestClient(app) as c:
            yield c
    finally:
        app.dependency_overrides.clear()
        sesion.close()
        engine.dispose()


def _del_motor(motor, ruta: str, **params) -> dict:
    r = motor.get(ruta, params=params)
    assert r.status_code == 200, r.text
    return r.json()


class TestConElServidorDeVerdad:
    def test_la_39145_de_2025_con_menos_5(self, motor, tmp_path):
        d = _del_motor(
            motor, "/tarifa-liquidador/buscar", q="39145", anio=2025, pct=-5, modalidad="SOAT"
        )
        fila = _fila(
            _buscar(d, tmp_path, anio="2025", q="39145")["els"]["liq-resultados"]["innerHTML"],
            "39145",
        )
        assert _cifras(fila[_PRINCIPAL])[0] == "$81.600" and _SELLO in fila[_PRINCIPAL], fila
        texto = " ".join(fila)
        assert texto.count(_FRASE) == 1 and "la cuenta con la UVB da $81.500" in texto, texto
        for viejo in _TEXTOS_VIEJOS:
            assert viejo not in texto, (viejo, texto)

    def test_la_cirugia_de_2025_cuadra_peso_a_peso(self, motor, tmp_path):
        d = _del_motor(
            motor, "/tarifa-liquidador/buscar", q="471102", anio=2025, pct=-16, modalidad="SOAT"
        )
        html = _buscar(d, tmp_path, anio="2025", q="471102")["els"]["liq-resultados"]["innerHTML"]
        lineas = _lineas_del_desglose(html)
        suma = sum(_pesos(_cifras(lin[3])[0]) for lin in lineas)
        total = _cifras(_fila(html, "471102")[_PRINCIPAL])[0]
        assert suma == _pesos(total) == 1_590_400, (suma, total, lineas)
        assert "no trae todavía" not in _plano(html)

    def test_el_grupo_07_de_2025_no_sale_no_verificado(self, motor, tmp_path):
        d = _del_motor(motor, "/tarifa-liquidador/grupo", grupo="07", anio=2025, pct=-16)
        filas = _filas(_grupo(d, tmp_path, pct="-16"))
        total = filas[-1]
        assert "No verificado" not in " ".join(total), total
        assert _cifras(total[3])[0] == "$1.590.400", total

    def test_la_vigencia_de_los_contratos_con_un_servicio_de_2025(self, motor, tmp_path):
        d = _del_motor(
            motor, "/tarifa-liquidador/buscar", q="906223", anio=2025, pct=0, modalidad="SOAT"
        )
        html = _buscar(d, tmp_path, anio="2025", q="906223")["els"]["liq-resultados"]["innerHTML"]
        no_rige = _fila(html, "906223", "EPS DE 2026")
        assert "PACTADO" not in no_rige[3] and "$" not in no_rige[_PRINCIPAL], no_rige
        assert _cifras(no_rige[_OTRO])[0] == "$151.700", no_rige
        de_2025 = _fila(html, "906223", "EPS DE 2025")
        assert _cifras(de_2025[_PRINCIPAL])[0] == "$149.500", de_2025
        assert "$" not in de_2025[_OTRO] and "no cubre" in de_2025[_OTRO], de_2025
        a_medias = _fila(html, "906223", "EPS A MEDIAS")
        assert "rige solo desde el 01-07-2025" in a_medias[_PRINCIPAL], a_medias

    def test_sin_la_tabla_2025_la_cirugia_dice_no_verificado(self, motor, tmp_path, monkeypatch):
        import app.services.tarifas_oficiales as TO

        monkeypatch.setattr(TO, "_RUTA_SOAT_2025", "/no/existe/soat_uvb_2025.json.gz")
        TO.olvidar_catalogos_soat()
        try:
            d = _del_motor(
                motor, "/tarifa-liquidador/buscar", q="471102", anio=2025, pct=-5, modalidad="SOAT"
            )
        finally:
            monkeypatch.undo()
            TO.olvidar_catalogos_soat()
        html = _buscar(d, tmp_path, anio="2025", q="471102")["els"]["liq-resultados"]["innerHTML"]
        fila = _fila(html, "471102")
        assert "No verificado" in fila[_PRINCIPAL] and "UVB (suma)" not in fila[2], fila
        assert "No tarifado en la Circular" not in _plano(html), _plano(html)


# ─── Ronda 3 (28-10-2026): lo que encontró la revisión en contra ────────────
#
# Con el servidor de verdad y los contratos inventados de arriba.


def _ficha_pintada(motor, tmp_path) -> dict:
    ficha = _del_motor(motor, "/tarifa-liquidador/ficha")
    escenario = (
        "RESPUESTAS.push(['/tarifa-liquidador/ficha', function(){ return resp(200, "
        + json.dumps(ficha, ensure_ascii=False)
        + "); }]);\nawait liqFichaCargar(true);\n"
    )
    return _correr(escenario, tmp_path)["els"]


def _buscar_en_el_motor(motor, tmp_path, *, q, anio, pct=0) -> str:
    d = _del_motor(motor, "/tarifa-liquidador/buscar", q=q, anio=anio, pct=pct, modalidad="SOAT")
    return _buscar(d, tmp_path, anio=str(anio), q=q)["els"]["liq-resultados"]["innerHTML"]


class TestElSelloSoloSiLaCifraDifiere:
    """El sello «Impreso distinto de la cuenta» salía junto a una cuenta que da la misma
    cifra. 19039 (Circular 025, pág. 4) a −5 %: $59.100 × 95 % = $56.145 → $56.100, y la
    cuenta, 5,11 × $11.552 = $59.030,72 → $59.000 × 95 % = $56.050 → $56.100."""

    def test_19039_a_menos_5_sin_sello(self, motor, tmp_path):
        html = _buscar_en_el_motor(motor, tmp_path, q="19039", anio=2025, pct=-5)
        fila = _fila(html, "19039")
        assert _cifras(fila[_PRINCIPAL])[0] == "$56.100", fila
        assert _SELLO not in fila[_PRINCIPAL], fila

    def test_39145_al_0_con_sello(self, motor, tmp_path):
        """$85.900 impreso (pág. 34); la cuenta, 7,43 × $11.552 = $85.831,36 → $85.800."""
        html = _buscar_en_el_motor(motor, tmp_path, q="39145", anio=2025, pct=0)
        fila = _fila(html, "39145")
        assert _cifras(fila[_PRINCIPAL])[0] == "$85.900" and _SELLO in fila[_PRINCIPAL], fila

    def test_el_total_del_grupo_03_al_0_sin_sello(self, motor, tmp_path):
        """$260.100 + $155.400 + $110.200 + $99.300 = $625.000; la cuenta, 54,1 × $11.552 =
        $624.963,2 → $625.000. Las líneas 39205 y 39301 sí difieren."""
        d = _del_motor(motor, "/tarifa-liquidador/grupo", grupo="03", anio=2025, pct=0)
        filas = _filas(_grupo(d, tmp_path, grupo="03", pct="0"))
        total = filas[-1]
        assert _cifras(total[3])[0] == "$625.000" and _SELLO not in total[3], total
        con_sello = [f[1] for f in filas[1:-1] if _SELLO in f[3]]
        assert con_sello == ["39205", "39301"], filas

    def test_el_total_del_grupo_04_al_0_sin_sello_y_con_la_nota(self, motor, tmp_path):
        """28-10-2026 (segunda revisión en contra). Grupo 04 de 2025 al 0 %: ninguna línea
        difiere de su cuenta ($331.100 + $187.700 + $135.000 + $186.200 = $840.000) y la
        cuenta del total, 72,72 × $11.552 = $840.061,44 → $840.100, da otra cifra solo por
        redondear cada línea a la centena. Sin sello, y la nota lo explica."""
        d = _del_motor(motor, "/tarifa-liquidador/grupo", grupo="04", anio=2025, pct=0)
        html = _grupo(d, tmp_path, grupo="04", pct="0")
        filas = _filas(html)
        total = filas[-1]
        assert _cifras(total[3])[0] == "$840.000" and _SELLO not in total[3], total
        assert _SELLO not in _plano(html), _plano(html)
        assert (
            "La suma de las líneas, cada una redondeada a la centena, da $840.000; las UVB "
            "sumadas por $11.552 dan $840.100." in _plano(html)
        ), _plano(html)

    def test_el_total_del_grupo_07_al_0_con_sello(self, motor, tmp_path):
        """471102 (grupo 07) al 0 %: $1.893.200 impreso; la cuenta, $1.893.100. Hay líneas
        que difieren (39303: $432.000 impreso, pág. 34): sello y la nota de siempre."""
        d = _del_motor(motor, "/tarifa-liquidador/grupo", grupo="07", anio=2025, pct=0)
        html = _grupo(d, tmp_path, grupo="07", pct="0")
        total = _filas(html)[-1]
        assert _cifras(total[3])[0] == "$1.893.200" and _SELLO in total[3], total
        assert "Algún componente trae impreso un valor distinto" in _plano(html)
        assert "cada una redondeada a la centena" not in _plano(html)

    def test_el_redondeo_de_datos_clave_sin_sello(self, motor, tmp_path):
        html = _ficha_pintada(motor, tmp_path)["liq-datos-clave-cuerpo"]["innerHTML"]
        fila = next(f for f in _filas(html) if f[0] == "Redondeo")
        assert _SELLO not in " ".join(fila), fila
        assert "416 de los 1.508 códigos con UVB legible" in fila[2], fila


class TestLasFechasAlReves:
    @pytest.mark.parametrize("anio", [2025, 2026])
    def test_avisa_y_no_pone_cifra(self, motor, tmp_path, anio):
        html = _buscar_en_el_motor(motor, tmp_path, q="906223", anio=anio)
        fila = _fila(html, "906223", "EPS AL REVES")
        assert "FECHAS AL REVÉS" in fila[3], fila
        assert "PACTADO" not in fila[3] and "VENCIDO" not in fila[3], fila
        assert "Las fechas del contrato están al revés: revise el contrato" in fila[_PRINCIPAL]
        assert "$" not in fila[_PRINCIPAL] and "$" not in fila[_OTRO], fila
        assert "Rige solo parte del año" not in " ".join(fila), fila
        assert "1 contrato(s) con las fechas al revés" in _plano(html), _plano(html)
        # 28-10-2026 (segunda revisión en contra): salía tres veces en la misma fila (la
        # descripción, la columna del año y la del otro año). Una vez, en la del año.
        assert " ".join(fila).lower().count("al revés") == 2, fila  # etiqueta + aviso
        assert fila[_PRINCIPAL].lower().count("al revés") == 1, fila
        assert "al revés" not in fila[1].lower() and "al revés" not in fila[_OTRO].lower(), fila


class TestElValorFijoEnElOtroAnio:
    def test_pedido_2025_la_columna_2026_trae_su_cifra(self, motor, tmp_path):
        html = _buscar_en_el_motor(motor, tmp_path, q="906223", anio=2025)
        fila = _fila(html, "906223", "EPS FIJA 2026")
        assert "NO VIGENTE EN 2025" in fila[3] and "$" not in fila[_PRINCIPAL], fila
        assert _cifras(fila[_OTRO])[0] == "$150.000", fila

    def test_pedido_2026_la_columna_2025_dice_que_no_la_cubre(self, motor, tmp_path):
        html = _buscar_en_el_motor(motor, tmp_path, q="906223", anio=2026)
        fila = _fila(html, "906223", "EPS FIJA 2026")
        assert _cifras(fila[_PRINCIPAL])[0] == "$150.000", fila
        assert "no cubre un servicio prestado en 2025" in fila[_OTRO], fila
        assert "$" not in fila[_OTRO], fila

    def test_nunca_dice_que_el_contrato_no_trae_cifra(self):
        assert "no trae una cifra para ese año" not in _codigo_del_liquidador()


class TestElAvisoDeVigenciaUnaVez:
    def test_una_sola_vez_por_fila(self, motor, tmp_path):
        html = _buscar_en_el_motor(motor, tmp_path, q="906223", anio=2025)
        fila = _fila(html, "906223", "EPS A MEDIAS")
        assert " ".join(fila).count("rige solo desde el 01-07-2025") == 1, fila
        assert "rige solo desde el 01-07-2025" in fila[_PRINCIPAL], fila


class TestElCups877831:
    """Decisión de Yesid del 28-10-2026 (P-123): sin la base SOAT 21403."""

    def test_sale_sin_tarifa_y_con_la_razon(self, motor, tmp_path):
        html = _buscar_en_el_motor(motor, tmp_path, q="877831", anio=2026, pct=-5)
        assert "21403" not in [f[0] for f in _filas(html)], _filas(html)
        fila = _fila(html, "877831", "sin base SOAT")
        assert "$" not in " ".join(fila), fila
        assert "28-10-2026" in fila[1], fila
        assert fila[1].count("URETEROGRAFIA") == 1, fila

    @pytest.mark.parametrize("anio", [2025, 2026])
    def test_la_pactada_soat_menos_5_dice_la_razon(self, motor, tmp_path, anio):
        """La columna decía «sin una sola cifra: ver la fórmula», como si el CUPS tuviera
        varias equivalencias, y la fórmula remitía a «los valores SOAT de abajo», que no
        hay: la única, el 21403, la descartó el auditor (28-10-2026, P-123)."""
        html = _buscar_en_el_motor(motor, tmp_path, q="877831", anio=anio, pct=-5)
        fila = _fila(html, "877831", "EPS URETERO")
        assert "sin una sola cifra" not in fila[_PRINCIPAL], fila
        assert "el auditor descartó la equivalencia SOAT de este CUPS" in fila[_PRINCIPAL], fila
        assert "$" not in " ".join(fila), fila
        texto = " ".join(fila)
        assert "de abajo" not in texto and "filas de abajo" not in texto, fila
        assert "28-10-2026" in fila[1], fila


class TestSinLaTabla2025ConContratos:
    @pytest.fixture
    def sin_2025(self, monkeypatch):
        import app.services.tarifas_oficiales as TO

        monkeypatch.setattr(TO, "_RUTA_SOAT_2025", "/no/existe/soat_uvb_2025.json.gz")
        TO.olvidar_catalogos_soat()
        yield
        monkeypatch.undo()
        TO.olvidar_catalogos_soat()

    def test_la_pactada_soat_menos_x_de_2025_dice_no_verificado(self, motor, tmp_path, sin_2025):
        html = _buscar_en_el_motor(motor, tmp_path, q="906223", anio=2025)
        for eps in ("EPS DE 2025", "EPS A MEDIAS"):
            fila = _fila(html, "906223", eps)
            assert "No verificado" in fila[_PRINCIPAL], fila
            assert "sin una sola cifra" not in fila[_PRINCIPAL], fila
            assert "$" not in fila[_PRINCIPAL], fila
        medias = _fila(html, "906223", "EPS A MEDIAS")
        assert "rige solo desde el 01-07-2025" in medias[_PRINCIPAL], medias

    def test_la_vigencia_manda_sobre_no_verificado(self, motor, tmp_path, sin_2025):
        """En una consulta de 2026, la columna 2025 de un contrato que no cubre 2025."""
        html = _buscar_en_el_motor(motor, tmp_path, q="906223", anio=2026)
        fila = _fila(html, "906223", "EPS DE 2026")
        assert "no cubre un servicio prestado en 2025" in fila[_OTRO], fila
        assert "No verificado" not in fila[_OTRO], fila


class TestEnElCelularTambienElGrupoYLasFrecuentes:
    """En el celular (390 × 844), el modo «Grupo quirúrgico» y «Tarifas más consultadas»
    obligaban a deslizar la tabla de lado para ver una sola cifra (la primera quedaba en
    x = 419 a 476 y en x = 444, con la caja de 36 a 354). Ahora, como la búsqueda, cada
    fila es una tarjeta con el valor de cada año arriba."""

    def test_las_reglas_del_celular(self):
        bloques = re.findall(r"@media \(max-width:640px\)\{(.*?)\n\}", HTML, re.S)
        celular = next((b for b in bloques if "#liq-resultados" in b), "")
        for caja in ("#liq-grupo-resultados", "#liq-frecuentes-cuerpo"):
            assert f"{caja} .liq-tabla>table>tbody>tr{{display:grid" in celular, caja

    def test_las_celdas_del_grupo_dicen_que_son(self, motor, tmp_path):
        d = _del_motor(motor, "/tarifa-liquidador/grupo", grupo="07", anio=2025, pct=-16)
        html = _grupo(d, tmp_path, pct="-16")
        for nombre in ("Valor 2025", "Valor 2026", "UVB 2025", "Código SOAT"):
            assert f'data-col="{nombre}"' in html, nombre
        assert 'role="table"' in html and 'role="cell"' in html and 'role="rowheader"' in html

    def test_las_celdas_de_las_frecuentes_dicen_que_son(self, motor, tmp_path):
        html = _ficha_pintada(motor, tmp_path)["liq-frecuentes-cuerpo"]["innerHTML"]
        for nombre in ("Valor 2026", "Valor 2025", "UVB 2026", "Servicio"):
            assert f'data-col="{nombre}"' in html, nombre
        assert 'role="table"' in html and 'role="cell"' in html and 'role="rowheader"' in html
