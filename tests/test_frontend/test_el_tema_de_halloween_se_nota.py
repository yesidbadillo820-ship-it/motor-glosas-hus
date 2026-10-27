"""El tema de Halloween se nota, se puede quitar y no toca el papel (27-10-2026).

Yesid, el 27-10-2026: «habria una posibilidad de cambiarle como el color a el
motor y colocarle algo asi de hallowean, como algo muy tematico?». Y del tema
que ya había: «si se nota el tema solo que no es algo muy visible y no genera
nada de cambios es como que solo sale una calbaza y ya».

Lo que había del 25 al 31 de octubre: unos bordes naranja, un aviso arriba y
una lluvia de emojis de nueve segundos. Ahora Halloween trae un «disfraz»:
`static/tema-halloween.css`, que se activa con `<html data-skin="halloween">`
y cambia los colores de todo el motor (cabecera y menú de noche, página color
calabaza con murciélagos, botones naranja y morados, telarañas, una araña,
murciélagos que cruzan y un fantasmita en lo vacío).

Lo que estas pruebas cuidan:

- La hoja existe, está enlazada y todas sus reglas cuelgan del disfraz y de
  `@media screen` (al imprimir no sale nada).
- Si el equipo pidió menos movimiento, nada se mueve.
- EL PAPEL NO SE DISFRAZA (regla aprobada por Yesid el 06-10): dentro de
  `#f-factura-conceptos` y `#p-analizar .result-area` rigen los colores del
  modo claro de siempre, en claro y en oscuro. Se mira en el código y en un
  navegador de verdad.
- Solo Halloween trae disfraz.
- «✕ Desactivar tema» (y «Quitar tema», nuevo en el aviso de arriba) lo
  dejan apagado aunque la fecha caiga en temporada. Antes «Desactivar» borraba
  lo guardado y el tema se volvía a poner solo. Se prueba corriendo el
  JavaScript de verdad de la página.
- El aviso de arriba no tapa la cabecera: en el celular ocupa tres renglones y
  la página le dejaba siempre 36 px.
- Toda letra del disfraz se lee: 4,5 a 1 o más (fórmula de las pautas WCAG).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
STATIC = RAIZ / "static"
INDEX = STATIC / "index.html"
HOJA = STATIC / "tema-halloween.css"
DS = STATIC / "sinac-ds.css"
HTML = INDEX.read_text(encoding="utf-8")
DISFRAZ = 'html[data-skin="halloween"]'
PAPEL = ("#p-analizar .result-area", "#f-factura-conceptos")


# ─── Leer la hoja ──────────────────────────────────────────────────────────


def _sin_comentarios(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def _bloques(texto: str) -> list[tuple[str, str]]:
    """Parte un trozo de CSS en (encabezado, cuerpo) del primer nivel."""
    bloques: list[tuple[str, str]] = []
    i = 0
    while True:
        j = texto.find("{", i)
        if j < 0:
            assert not texto[i:].strip(), f"texto suelto fuera de una regla: {texto[i : i + 80]!r}"
            return bloques
        nivel, k = 1, j + 1
        while nivel:
            nivel += {"{": 1, "}": -1}.get(texto[k], 0)
            k += 1
        bloques.append((texto[i:j].strip(), texto[j + 1 : k - 1]))
        i = k


def _selectores(encabezado: str) -> list[str]:
    """Separa por las comas de afuera (las de :is(…) y :where(…) no cuentan)."""
    partes, nivel, actual = [], 0, ""
    for ch in encabezado:
        nivel += {"(": 1, ")": -1}.get(ch, 0)
        if ch == "," and nivel == 0:
            partes.append(" ".join(actual.split()))
            actual = ""
        else:
            actual += ch
    partes.append(" ".join(actual.split()))
    return partes


def _sin_not(selector: str) -> str:
    """Quita los :not(…) (con lo que lleven adentro) de un selector."""
    while ":not(" in selector:
        i = selector.index(":not(")
        nivel, k = 0, i + 4
        while True:
            nivel += {"(": 1, ")": -1}.get(selector[k], 0)
            k += 1
            if nivel == 0:
                break
        selector = selector[:i] + selector[k:]
    return selector


def _declaraciones(cuerpo: str) -> dict[str, str]:
    salida = {}
    for m in re.finditer(r"(--?[\w-]+|[a-z-]+)\s*:\s*([^;]+);", cuerpo):
        salida[m.group(1)] = " ".join(m.group(2).split())
    return salida


def _reglas() -> list[dict]:
    """Todas las reglas de la hoja, con el @media en el que van."""
    css = _sin_comentarios(HOJA.read_text(encoding="utf-8"))
    reglas: list[dict] = []

    def recorrer(texto: str, medios: tuple[str, ...]):
        for encabezado, cuerpo in _bloques(texto):
            if encabezado.startswith("@media"):
                recorrer(cuerpo, medios + (" ".join(encabezado.split()),))
            elif encabezado.startswith("@keyframes"):
                reglas.append({"keyframes": encabezado.split()[1], "medios": medios})
            else:
                reglas.append(
                    {
                        "selectores": _selectores(encabezado),
                        "cuerpo": cuerpo,
                        "decl": _declaraciones(cuerpo),
                        "medios": medios,
                    }
                )

    recorrer(css, ())
    return reglas


def _regla(*selectores: str) -> dict[str, str]:
    """Las declaraciones de la regla que tiene exactamente esos selectores."""
    buscados = [" ".join(s.split()) for s in selectores]
    for r in _reglas():
        if r.get("selectores") == buscados:
            return r["decl"]
    raise AssertionError(f"no está la regla {buscados}")


def _root(texto: str, inicio: str) -> dict[str, str]:
    i = texto.index(inicio)
    cuerpo = texto[texto.index("{", i) + 1 : texto.index("}", i)]
    return _declaraciones(_sin_comentarios(cuerpo))


def _normal(valor: str) -> str:
    return re.sub(r"\s+", "", valor).lower()


# ─── 1. La hoja existe, está enlazada y todo cuelga del disfraz ────────────


def test_la_hoja_existe_y_va_despues_de_las_otras():
    assert HOJA.exists(), "falta static/tema-halloween.css"
    cabeza = HTML[: HTML.index("</head>")]
    enlace = '<link rel="stylesheet" href="/static/tema-halloween.css">'
    assert enlace in cabeza
    for otra in ("sinac-ds.css", "healthtech.css", "sinac-analizar-pro.css"):
        assert cabeza.index(f'href="/static/{otra}"') < cabeza.index(enlace), otra


def test_todo_va_en_media_screen_y_bajo_el_disfraz():
    css = _sin_comentarios(HOJA.read_text(encoding="utf-8"))
    afuera = _bloques(css)
    assert [e for e, _ in afuera] == ["@media screen"], (
        "todo tiene que ir dentro de un solo @media screen: al imprimir no sale nada"
    )
    reglas = [r for r in _reglas() if "selectores" in r]
    assert len(reglas) > 40
    for r in _reglas():
        assert r["medios"][0] == "@media screen"
        if "keyframes" in r:
            assert r["keyframes"].startswith("hw-"), r["keyframes"]
            continue
        for s in r["selectores"]:
            assert s.startswith(DISFRAZ), f"esta regla no cuelga del disfraz: {s}"


def test_no_baja_nada_de_internet():
    """Los dibujos van dentro de la hoja: el motor no depende de internet."""
    css = _sin_comentarios(HOJA.read_text(encoding="utf-8"))
    dibujos = re.findall(r'url\("([^"]+)"\)', css)
    assert len(dibujos) >= 8
    for url in dibujos:
        assert url.startswith("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg'"), (
            url[:60]
        )
    resto = re.sub(r'url\("[^"]+"\)', "", css)
    assert "url(" not in resto and "@import" not in resto and "http" not in resto


def test_menos_movimiento_apaga_las_animaciones():
    reglas = [r for r in _reglas() if "selectores" in r]
    quietas = [r for r in reglas if any("prefers-reduced-motion: reduce" in m for m in r["medios"])]
    assert quietas, "falta el bloque de prefers-reduced-motion"
    apagadas = set()
    for r in quietas:
        if r["decl"].get("animation") == "none !important":
            apagadas |= {_sin_not(s) for s in r["selectores"]}
    animadas = [
        s
        for r in reglas
        if r not in quietas
        and (r["decl"].get("animation", "none") != "none" or "animation-name" in r["decl"])
        for s in r["selectores"]
    ]
    assert len(animadas) >= 4
    for s in animadas:
        assert _sin_not(s) in apagadas, f"esto se sigue moviendo con menos movimiento: {s}"
    # Y los murciélagos no salen (quietos quedarían pegados en un rincón).
    assert any(
        r["decl"].get("display") == "none" and ".dz-murcielago" in r["selectores"][0]
        for r in quietas
    )


def test_los_adornos_no_reciben_clics_ni_los_lee_el_lector():
    """Los adornos son de mirar: los clics pasan y el lector de pantalla no los lee."""
    contenedor = _regla(f"{DISFRAZ} .disfraz-adornos")
    assert contenedor["pointer-events"] == "none"
    assert contenedor["z-index"] == "-1", "van detrás de los botones de la cabecera"
    assert contenedor["overflow"] == "hidden", "no se salen de la cabecera"
    i = HTML.index("function _ponerDisfraz(")
    cuerpo = HTML[i : HTML.index("\n}\n", i)]
    assert "a.setAttribute('aria-hidden', 'true');" in cuerpo
    # Los dibujos que se ponen encima de algo (con position) tampoco.
    for r in _reglas():
        for s in r.get("selectores", []):
            if s.endswith(("::before", "::after")) and r["decl"].get("content") == '""':
                if "position" in r["decl"]:
                    assert r["decl"].get("pointer-events") == "none", s


# ─── 2. El papel no se disfraza ────────────────────────────────────────────


def _variables_que_cambia_el_disfraz() -> tuple[dict[str, str], set[str]]:
    """Las variables de :root que el disfraz cambia, y las que salen de ellas."""
    raiz = {**_root(HTML, ":root{"), **_root(DS.read_text(encoding="utf-8"), ":root {")}
    cambiadas = {v for v in _regla(DISFRAZ) if v in raiz}
    assert "--sinac-blue-700" in cambiadas
    derivadas: set[str] = set()
    while True:
        nuevas = {
            v
            for v, valor in raiz.items()
            if v not in cambiadas | derivadas
            and any(f"var({c}" in valor.replace(" ", "") for c in cambiadas | derivadas)
        }
        if not nuevas:
            return raiz, cambiadas | derivadas
        derivadas |= nuevas


def test_el_papel_vuelve_a_los_colores_de_siempre_en_los_dos_modos():
    raiz, tocadas = _variables_que_cambia_el_disfraz()
    assert {"--c-teal", "--grad-header", "--sds-blue-600"} <= tocadas
    papel = _regla(*(f"{DISFRAZ} {p}" for p in PAPEL))
    for v in sorted(tocadas):
        assert v in papel, f"{v} cambia con el disfraz y el papel no lo devuelve"
        assert _normal(papel[v]) == _normal(raiz[v]), f"{v}: {papel[v]} ≠ {raiz[v]}"


def test_el_papel_vuelve_al_claro_en_modo_claro():
    raiz = _root(HTML, ":root{")
    claro = _regla(f"{DISFRAZ} body:not(.dark)")
    papel = _regla(*(f"{DISFRAZ} body:not(.dark) {p}" for p in PAPEL))
    for v in claro:
        assert v in papel, f"{v} cambia en claro y el papel no lo devuelve"
        assert _normal(papel[v]) == _normal(raiz[v]), f"{v}: {papel[v]} ≠ {raiz[v]}"


def test_en_oscuro_el_papel_lo_devuelve_la_regla_del_06_10():
    """El oscuro del disfraz solo cambia lo que la regla del 06-10 ya devuelve."""
    oscuro = _regla(f"{DISFRAZ} body.dark")
    papel_06_10 = _declaraciones(
        HTML.split("body.dark #p-analizar .result-area{", 1)[1].split("}", 1)[0]
    )
    assert papel_06_10["--bg-card"] == "#FFFFFF" and papel_06_10["--text"] == "#212B36"
    for v in oscuro:
        assert v in papel_06_10, f"{v} cambia en oscuro y el papel no lo devuelve"


def test_nada_del_disfraz_entra_al_papel():
    """Fuera de las reglas que lo devuelven, ninguna regla apunta adentro del papel."""
    permitidas = {
        *(f"{DISFRAZ} {p}" for p in PAPEL),
        *(f"{DISFRAZ} body:not(.dark) {p}" for p in PAPEL),
        f"{DISFRAZ} body:not(.dark) #p-analizar.pa-con-resultado > .result-area",
        f"{DISFRAZ} body:not(.dark) :is(#p-analizar .result-area, #f-factura-conceptos) ::selection",
        f"{DISFRAZ} body.dark :is(#p-analizar .result-area, #f-factura-conceptos) ::selection",
    }
    for r in _reglas():
        for s in r.get("selectores", []):
            visible = _sin_not(s)
            if "result-area" in visible or "f-factura-conceptos" in visible:
                assert s in permitidas, f"esta regla le pone disfraz al papel: {s}"
    # Y las que pintan botones, enlaces, tarjetas, lo vacío y el foco —que
    # también existen dentro del papel— lo dejan afuera.
    generales = re.compile(
        r"\.btn-(primary|secondary)|\sa:not|\.card\b|\.stat-card-value|\.empty-(state|row)"
        r"|:focus-visible|\(input, textarea, select\):focus"
    )
    revisadas = 0
    for r in _reglas():
        if any("prefers-reduced-motion" in m for m in r["medios"]):
            continue
        for s in r.get("selectores", []):
            if generales.search(s) and ".sidebar-nav" not in s and "header" not in s:
                revisadas += 1
                assert ":not(:where(#p-analizar .result-area *, #f-factura-conceptos *" in s, s
    assert revisadas >= 10


# ─── 3. Solo Halloween trae disfraz, y se puede quitar ─────────────────────


def _bloque_del_tema() -> str:
    i = HTML.index("// ─── TEMA FESTIVO")
    return HTML[i : HTML.index("// Aplicar al cargar", i)]


_ARNES = r"""
const _Fecha = Date;
const HOY = %(hoy)s;
global.Date = class extends _Fecha {
  constructor(...a) { if (a.length) super(...a); else super(HOY[0], HOY[1], HOY[2], 10, 0, 0); }
  static now() { return new _Fecha(HOY[0], HOY[1], HOY[2], 10).getTime(); }
};
let ids, avisos, almacen, sesion;
function caja(tag) {
  return {
    tagName: tag, id: '', className: '', style: {}, dataset: {}, attrs: {}, hijos: [],
    hidden: false, innerHTML: '', textContent: '', parentNode: null,
    setAttribute(k, v) { this.attrs[k] = String(v); },
    getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; },
    appendChild(c) { this.hijos.push(c); c.parentNode = this; if (c.id) ids[c.id] = c; return c; },
    insertBefore(c) { return this.appendChild(c); },
    remove() {
      if (this.id && ids[this.id] === this) delete ids[this.id];
      if (this.parentNode) this.parentNode.hijos = this.parentNode.hijos.filter((x) => x !== this);
    },
    querySelector() { return null; },
  };
}
function memoria(inicial) {
  const m = new Map(Object.entries(inicial || {}));
  return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)),
           removeItem: (k) => m.delete(k), _todo: () => Object.fromEntries(m) };
}
let cabecera;
global.window = global;
global.document = {
  documentElement: null, body: null, head: null,
  getElementById: (id) => ids[id] || null,
  querySelector: (s) => (s === '#app > header' ? cabecera : null),
  createElement: (t) => { const c = caja(t); if (t === 'div') c.offsetHeight = global.ALTO_AVISO || 0; return c; },
  addEventListener: () => {},
};
global.matchMedia = () => ({ matches: true });
global.toast = (titulo, texto) => avisos.push(titulo);
function reiniciar(busqueda, guardado) {
  ids = {}; avisos = [];
  document.documentElement = caja('html');
  document.body = caja('body');
  document.head = caja('head');
  cabecera = caja('header');
  for (const id of ['pa-saludo-icono', 'pa-festivo', 'selector-festivo', 'app']) { const c = caja('div'); c.id = id; ids[id] = c; }
  global.localStorage = memoria(guardado ? { _festivo_override: guardado } : {});
  global.sessionStorage = memoria({});
  global.location = { search: busqueda || '' };
}
function estado() {
  const banner = ids['banner-festivo-global'];
  return {
    skin: document.documentElement.dataset.skin || null,
    guardado: localStorage.getItem('_festivo_override'),
    aviso: !!banner,
    aviso_texto: banner ? banner.hijos.map((h) => h.innerHTML || h.textContent).join(' ') : '',
    adornos: !!ids['disfraz-adornos'] && cabecera.hijos.includes(ids['disfraz-adornos']),
    adornos_ocultos: ids['disfraz-adornos'] ? ids['disfraz-adornos'].getAttribute('aria-hidden') : null,
    colores_sueltos: !!ids['tema-festivo-style'],
    avisos: avisos.slice(),
  };
}
%(codigo)s
const salida = {};
%(pasos)s
console.log(JSON.stringify(salida));
"""


def _correr(pasos: str, hoy: tuple[int, int, int] = (2026, 9, 27)) -> dict:
    """Corre el JavaScript de verdad del tema festivo con una página de mentiras."""
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    guion = _ARNES % {"hoy": json.dumps(list(hoy)), "codigo": _bloque_del_tema(), "pasos": pasos}
    r = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=60, encoding="utf-8"
    )
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_solo_halloween_trae_disfraz():
    salida = _correr(
        "salida.skins = Object.keys(TEMAS_FESTIVOS).filter((k) => TEMAS_FESTIVOS[k].skin);"
        "salida.halloween = TEMAS_FESTIVOS.halloween;"
    )
    assert salida["skins"] == ["halloween"]
    h = salida["halloween"]
    assert h["skin"] == "halloween"
    assert h["titulo"] == "¡Feliz Halloween!"
    assert "Día de los Niños" in h["mensaje"], "en Colombia el 31 también es el Día de los Niños"
    for skin in salida["skins"]:
        assert (STATIC / f"tema-{skin}.css").exists(), skin
    assert '<option value="halloween">🎃 Halloween / Día de los Niños</option>' in HTML


def test_en_temporada_el_disfraz_se_pone_solo():
    s = _correr("reiniciar('', ''); aplicarTemaFestivo(); salida.auto = estado();")["auto"]
    assert s["skin"] == "halloween"
    assert s["aviso"] and s["adornos"] and s["adornos_ocultos"] == "true"
    # Con disfraz no se inyectan encima los colores sueltos de los demás temas.
    assert not s["colores_sueltos"]
    assert "Quitar tema" in s["aviso_texto"]
    assert "cambiarTemaFestivo('off')" in s["aviso_texto"]


def test_desactivar_queda_apagado_aunque_la_fecha_caiga_en_temporada():
    """El defecto: «✕ Desactivar tema» borraba lo guardado y el tema volvía solo."""
    s = _correr(
        "reiniciar('', ''); aplicarTemaFestivo();"
        "cambiarTemaFestivo('off'); salida.al_quitar = estado();"
        # Al volver a abrir la página (mismo navegador, misma temporada):
        "aplicarTemaFestivo(); salida.al_volver = estado();"
    )
    for momento in ("al_quitar", "al_volver"):
        e = s[momento]
        assert e["skin"] is None, f"{momento}: el disfraz sigue puesto"
        assert e["guardado"] == "off", momento
        assert not e["aviso"] and not e["adornos"], momento
    assert "Tema quitado" in s["al_quitar"]["avisos"]


def test_el_aviso_no_tapa_la_cabecera():
    """La página le deja al aviso lo que de verdad mide, y el motor se acorta eso."""
    s = _correr(
        "ALTO_AVISO = 56; reiniciar('', ''); aplicarTemaFestivo();"
        "salida.con = {arriba: document.body.style.paddingTop, alto: ids['app'].style.height};"
        "cambiarTemaFestivo('off');"
        "salida.sin = {arriba: document.body.style.paddingTop, alto: ids['app'].style.height};"
    )
    assert s["con"] == {"arriba": "56px", "alto": "calc(100vh - 56px)"}
    assert s["sin"] == {"arriba": "", "alto": ""}


def test_off_guardado_gana_a_la_fecha():
    s = _correr("reiniciar('', 'off'); aplicarTemaFestivo(); salida.e = estado();")["e"]
    assert s["skin"] is None and not s["aviso"] and s["guardado"] == "off"


def test_la_direccion_con_festivo_off_tambien_lo_apaga():
    s = _correr(
        "reiniciar('?festivo=off', 'halloween'); aplicarTemaFestivo(); salida.e = estado();"
    )["e"]
    assert s["skin"] is None and not s["aviso"]
    assert s["guardado"] == "off"


def test_auto_lo_vuelve_a_poner_en_temporada():
    s = _correr(
        "reiniciar('', 'off'); aplicarTemaFestivo();"
        "cambiarTemaFestivo(''); salida.selector = estado();"
        "reiniciar('?festivo=auto', 'off'); aplicarTemaFestivo(); salida.direccion = estado();"
    )
    for como in ("selector", "direccion"):
        assert s[como]["skin"] == "halloween", como
        assert s[como]["guardado"] is None, como


def test_los_demas_temas_no_llevan_disfraz():
    s = _correr(
        "reiniciar('', 'navidad'); aplicarTemaFestivo(); salida.navidad = estado();"
        "reiniciar('', ''); aplicarTemaFestivo(); cambiarTemaFestivo('navidad');"
        "salida.cambio = estado();"
    )
    for como in ("navidad", "cambio"):
        assert s[como]["skin"] is None, como
        assert not s[como]["adornos"], como
        assert s[como]["colores_sueltos"], f"{como}: los demás temas siguen como estaban"


def test_fuera_de_temporada_solo_si_se_pide():
    s = _correr(
        "reiniciar('', ''); aplicarTemaFestivo(); salida.noviembre = estado();"
        "reiniciar('?festivo=halloween', ''); aplicarTemaFestivo(); salida.a_la_fuerza = estado();",
        hoy=(2026, 10, 15),
    )
    assert s["noviembre"]["skin"] is None and not s["noviembre"]["aviso"]
    assert s["a_la_fuerza"]["skin"] == "halloween"
    assert s["a_la_fuerza"]["guardado"] == "halloween"


# ─── 4. Toda la letra del disfraz se lee ───────────────────────────────────


def _luz(color: str) -> float:
    def canal(c: int) -> float:
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    h = color.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * canal(r) + 0.7152 * canal(g) + 0.0722 * canal(b)


def _contraste(a: str, b: str) -> float:
    la, lb = sorted((_luz(a), _luz(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def _mezcla(arriba: str, alfa: float, abajo: str) -> str:
    a, b = arriba.lstrip("#"), abajo.lstrip("#")
    return "#" + "".join(
        f"{round(int(a[i : i + 2], 16) * alfa + int(b[i : i + 2], 16) * (1 - alfa)):02x}"
        for i in (0, 2, 4)
    )


def _color(valor: str, raiz: dict[str, str]) -> str:
    """Sigue los var(--x) de :root hasta llegar al color."""
    while valor.startswith("var("):
        valor = raiz[valor[4:].rstrip(")").split(",")[0].strip()]
    assert re.fullmatch(r"#[0-9a-fA-F]{6}", valor), valor
    return valor


def _pares() -> list[tuple[str, str, str]]:
    raiz = _root(HTML, ":root{")
    hw = _regla(DISFRAZ)
    claro = {k: _color(raiz[k], raiz) for k in ("--text", "--text2", "--text3")}
    claro.update(_regla(f"{DISFRAZ} body:not(.dark)"))
    oscuro = _regla(f"{DISFRAZ} body.dark")
    menu = _regla(f"{DISFRAZ} .sidebar-nav")
    c = {k: v for k, v in hw.items() if k.startswith("--")}
    pares: list[tuple[str, str, str]] = []

    def par(nombre: str, letra: str, fondo: str):
        pares.append((nombre, letra, fondo))

    for t in ("--text", "--text2", "--text3", "--text4"):
        for f in ("--bg", "--bg-subtle"):
            par(f"claro {t} sobre {f}", claro[t], claro[f])
        par(f"claro {t} sobre tarjeta blanca", claro[t], "#ffffff")
        for f in ("--bg", "--bg-card", "--bg-subtle"):
            par(f"oscuro {t} sobre {f}", oscuro[t], oscuro[f])
        for f in ("--bg-card", "--bg-subtle"):
            par(f"menú {t} sobre {f}", menu[t], menu[f])
        for f in ("--hw-noche", "--hw-noche-honda"):
            par(f"menú {t} sobre {f}", menu[t], c[f])
    for f in ("--hw-noche", "--hw-noche-honda"):
        par(
            f"menú activo sobre {f}",
            c["--hw-naranja-suave"],
            _mezcla(c["--hw-naranja-vivo"], 0.16, c[f]),
        )
        par(f"cabecera: letra blanca sobre {f}", "#ffffff", c[f])
        par(f"cabecera: subtítulo sobre {f}", _mezcla("#ffffff", 0.62, c[f]), c[f])
        par(f"enlace del menú sobre {f}", c["--hw-lila"], c[f])
    for f in ("--hw-noche-media", "--hw-noche"):
        par(f"aviso: letra sobre {f}", c["--hw-crema"], c[f])
        par(f"aviso: título sobre {f}", c["--hw-naranja-suave"], c[f])
    par("botón principal", "#ffffff", c["--hw-calabaza"])
    par("botón principal, encima", "#ffffff", c["--hw-calabaza-honda"])
    par("botón secundario", c["--hw-morado-hondo"], c["--hw-lila-suave"])
    par("botón secundario, encima", hw["--sinac-blue-900"], hw["--sinac-blue-100"])
    par(
        "botón secundario en oscuro",
        c["--hw-lila"],
        c["--hw-boton-oscuro"],
    )
    for f in (claro["--bg"], claro["--bg-subtle"], "#ffffff"):
        par(f"enlace sobre {f}", c["--hw-morado"], f)
        par(f"pestaña elegida sobre {f}", c["--hw-morado"], f)
        par(f"título en claro sobre {f}", c["--hw-calabaza-honda"], f)
        par(f"saludo en claro sobre {f}", c["--hw-morado-noche"], f)
    par("cifra de tarjeta en claro", c["--hw-calabaza"], "#ffffff")
    for f in ("--bg", "--bg-card", "--bg-subtle"):
        par(f"título en oscuro sobre {f}", c["--hw-naranja-vivo"], oscuro[f])
        par(f"pestaña elegida en oscuro sobre {f}", c["--hw-lila"], oscuro[f])
    return pares


@pytest.mark.parametrize("nombre,letra,fondo", _pares(), ids=lambda x: x if " " in str(x) else "")
def test_la_letra_del_disfraz_se_lee(nombre, letra, fondo):
    assert _contraste(letra, fondo) >= 4.5, (
        f"{nombre}: {letra} sobre {fondo} da {_contraste(letra, fondo):.2f} (mínimo 4,5)"
    )


def test_el_morado_tiene_la_misma_luz_que_el_azul():
    """Así lo que se leía en azul se lee igual en morado, y nada empeora."""
    raiz = _root(HTML, ":root{")
    azul = {k: v for k, v in raiz.items() if k.startswith("--sinac-blue-")}
    assert len(azul) == 9
    morado = _regla(DISFRAZ)
    for k, v in azul.items():
        assert abs(_luz(morado[k]) - _luz(v)) <= 0.01 * max(_luz(v), 0.05), (
            f"{k}: {morado[k]} no tiene la luz de {v}"
        )
    oscuro = _regla(f"{DISFRAZ} body.dark")
    de_siempre = _declaraciones(HTML.split("body.dark{", 1)[1].split("}", 1)[0])
    for k in ("--text", "--text2", "--text3"):
        assert abs(_luz(oscuro[k]) - _luz(de_siempre[k])) <= 0.01, k


# ─── 5. En un navegador de verdad: el papel no cambia y lo demás sí ────────


def _modulos_de_node() -> str | None:
    node, npm = shutil.which("node"), shutil.which("npm")
    if not node or not npm:
        return None
    try:
        raiz = subprocess.run([npm, "root", "-g"], capture_output=True, text=True, timeout=60)
    except Exception:  # pragma: no cover
        return None
    carpeta = raiz.stdout.strip()
    return carpeta if carpeta and Path(carpeta, "playwright").is_dir() else None


_NAVEGADOR = r"""
const path = require('path');
const fs = require('fs');
let playwright;
try { playwright = require('playwright'); } catch (e) { console.log(JSON.stringify({sin: 'playwright'})); process.exit(0); }
const STATIC = process.argv[2];
(async () => {
  let nav;
  try { nav = await playwright.chromium.launch(); }
  catch (e) { console.log(JSON.stringify({sin: 'chromium'})); return; }
  const page = await (await nav.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
  await page.addInitScript(() => { try { localStorage.setItem('_festivo_override', 'off'); } catch (e) {} });
  await page.route('**/*', (route) => {
    const u = new URL(route.request().url());
    if (u.hostname !== 'motor.prueba') return route.abort();
    const archivo = u.pathname === '/' ? path.join(STATIC, 'index.html')
      : path.join(STATIC, u.pathname.replace(/^\/static\//, ''));
    if (!u.pathname.startsWith('/static/') && u.pathname !== '/') return route.fulfill({ status: 404, body: '' });
    if (!fs.existsSync(archivo)) return route.fulfill({ status: 404, body: '' });
    const tipo = archivo.endsWith('.css') ? 'text/css' : archivo.endsWith('.js') ? 'text/javascript'
      : archivo.endsWith('.html') ? 'text/html; charset=utf-8' : 'application/octet-stream';
    return route.fulfill({ status: 200, contentType: tipo, body: fs.readFileSync(archivo) });
  });
  await page.goto('http://motor.prueba/', { waitUntil: 'load' });
  await page.waitForTimeout(1500);
  const medir = () => page.evaluate(() => {
    const zona = document.getElementById('result-area');
    if (!document.getElementById('sonda-papel')) {
      const s = document.createElement('div');
      s.id = 'sonda-papel';
      s.innerHTML = '<div class="card"><p>Escrito</p><a href="#">enlace</a>'
        + '<button class="btn-primary">Imprimir</button><button class="btn-secondary">Copiar</button></div>'
        + '<div class="empty-state">Nada</div>';
      zona.appendChild(s);
      const f = document.createElement('div');
      f.id = 'sonda-fuera';
      f.innerHTML = '<button class="btn-primary">Guardar</button><div class="card">Tarjeta</div>';
      document.getElementById('p-mis-glosas').appendChild(f);
    }
    const cs = (el, pseudo) => getComputedStyle(el, pseudo || null);
    const leer = (el) => ({ color: cs(el).color, fondo: cs(el).backgroundColor, imagen: cs(el).backgroundImage,
      borde: cs(el).borderTopColor + ' ' + cs(el).borderTopWidth });
    const papel = {};
    for (const sel of ['#sonda-papel .card', '#sonda-papel p', '#sonda-papel a', '#sonda-papel .btn-primary',
      '#sonda-papel .btn-secondary', '#sonda-papel .empty-state', '#result-area']) {
      papel[sel] = leer(document.querySelector(sel));
    }
    papel['vacío::before'] = cs(document.querySelector('#sonda-papel .empty-state'), '::before').content;
    for (const v of ['--bg', '--bg-card', '--text', '--text3', '--c-teal', '--grad-teal', '--sds-blue-600']) {
      papel[v] = cs(zona).getPropertyValue(v).trim();
    }
    return {
      papel,
      fuera: {
        boton: leer(document.querySelector('#sonda-fuera .btn-primary')).fondo,
        tarjeta: leer(document.querySelector('#sonda-fuera .card')).borde,
        pagina: cs(document.body).backgroundColor,
      },
    };
  });
  const salida = {};
  // Cuántas reglas leyó el navegador de la hoja: una regla con un selector
  // que no entiende se pierde entera, sin avisar.
  salida.reglas_leidas = await page.evaluate(() => {
    const hoja = Array.from(document.styleSheets).find((s) => (s.href || '').endsWith('/tema-halloween.css'));
    if (!hoja) return null;
    const contar = (lista) => Array.from(lista).reduce((n, r) => n + (r instanceof CSSMediaRule ? contar(r.cssRules) : 1), 0);
    return contar(hoja.cssRules);
  });
  for (const oscuro of [false, true]) {
    // Se espera a que terminen las transiciones de color (el fondo tarda 0,2 s).
    await page.evaluate((o) => { document.body.classList.toggle('dark', o); delete document.documentElement.dataset.skin; }, oscuro);
    await page.waitForTimeout(600);
    const sin = await medir();
    await page.evaluate(() => { document.documentElement.dataset.skin = 'halloween'; });
    await page.waitForTimeout(600);
    const con = await medir();
    salida[oscuro ? 'oscuro' : 'claro'] = { sin, con };
  }
  // Al imprimir no sale nada del disfraz.
  const alImprimir = () => page.evaluate(() => {
    const b = getComputedStyle(document.body);
    const btn = getComputedStyle(document.querySelector('#sonda-fuera .btn-primary'));
    return [b.backgroundColor, b.color, getComputedStyle(document.body, '::before').content, btn.backgroundColor].join(' | ');
  });
  await page.emulateMedia({ media: 'print' });
  await page.waitForTimeout(600);
  salida.imprimir = await alImprimir();
  await page.evaluate(() => { delete document.documentElement.dataset.skin; });
  await page.waitForTimeout(600);
  salida.imprimir_sin = await alImprimir();
  await nav.close();
  console.log(JSON.stringify(salida));
})().catch((e) => { console.error(e); process.exit(1); });
"""


@pytest.fixture(scope="module")
def en_el_navegador(tmp_path_factory):
    modulos = _modulos_de_node()
    if not modulos:
        pytest.skip("no hay node con Playwright en este equipo")
    guion = tmp_path_factory.mktemp("disfraz") / "papel.js"
    guion.write_text(_NAVEGADOR, encoding="utf-8")
    r = subprocess.run(
        ["node", str(guion), str(STATIC)],
        capture_output=True,
        text=True,
        timeout=180,
        encoding="utf-8",
        env={**os.environ, "NODE_PATH": modulos},
    )
    assert r.returncode == 0, r.stderr[-2000:]
    datos = json.loads(r.stdout.strip().splitlines()[-1])
    if "sin" in datos:
        pytest.skip(f"no se pudo abrir el navegador ({datos['sin']})")
    return datos


@pytest.mark.parametrize("modo", ["claro", "oscuro"])
def test_en_el_navegador_el_papel_no_cambia(en_el_navegador, modo):
    sin, con = en_el_navegador[modo]["sin"]["papel"], en_el_navegador[modo]["con"]["papel"]
    for clave in sin:
        if clave == "#result-area":
            # En claro, con resultado, la hoja lleva el fondo claro de siempre;
            # sin resultado queda igual que antes.
            continue
        assert con[clave] == sin[clave], (
            f"en {modo}, el disfraz cambió {clave}: {sin[clave]} → {con[clave]}"
        )
    assert con["vacío::before"] in ("none", "normal"), "el fantasmita se metió en el papel"


@pytest.mark.parametrize("modo", ["claro", "oscuro"])
def test_en_el_navegador_lo_demas_si_se_disfraza(en_el_navegador, modo):
    sin, con = en_el_navegador[modo]["sin"]["fuera"], en_el_navegador[modo]["con"]["fuera"]
    assert con["boton"] == "rgb(194, 65, 12)", f"el botón principal no es naranja: {con['boton']}"
    assert con["boton"] != sin["boton"]
    assert con["tarjeta"].endswith("3px") and con["tarjeta"] != sin["tarjeta"]
    assert con["pagina"] != sin["pagina"], "la página no cambió de color"


def test_el_navegador_lee_la_hoja_entera(en_el_navegador):
    """Si un selector no se entiende, el navegador bota la regla entera, callado."""
    escritas = sum(1 for r in _reglas())
    assert en_el_navegador["reglas_leidas"] == escritas


def test_en_el_navegador_al_imprimir_no_sale_el_disfraz(en_el_navegador):
    assert en_el_navegador["imprimir"] == en_el_navegador["imprimir_sin"]
