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
- Halloween trae disfraz. Desde el 27-10 también la Navidad, que tiene su
  propia prueba (`test_el_tema_de_navidad_se_nota.py`) y usa estas mismas
  herramientas para leer la hoja y correr el JavaScript.
- «✕ Desactivar tema» (y «Quitar tema», nuevo en el aviso de arriba) lo
  dejan apagado aunque la fecha caiga en temporada. Antes «Desactivar» borraba
  lo guardado y el tema se volvía a poner solo. Se prueba corriendo el
  JavaScript de verdad de la página.
- El aviso de arriba no tapa la cabecera: en el celular ocupa tres renglones y
  la página le dejaba siempre 36 px.
- Toda letra del disfraz se lee: 4,5 a 1 o más (fórmula de las pautas WCAG).

Lo que agregó la revisión del mismo día (tres revisores, en un navegador):

- La luna va en el cielo que sobra entre la marca y los botones: fija a 290 px
  tapaba «Buscar…», «Salir» o el anillo del progreso según el ancho.
- «Quitar tema» del aviso quita solo el tema de esta temporada; apagaba
  también la Navidad y los que siguen, sin decirlo.
- El espacio de arriba tiene un solo dueño: sin tema festivo, la franja de
  capacitación se quedaba sin su espacio y tapaba el título del motor.
- En el celular, el menú se corre con el aviso (la cabecera le tapaba
  «Navegación» y media caja del buscador).
- La lluvia sale al entrar (corría detrás de la pantalla de entrada) y con
  los dibujos de color (los emojis salen en gris).
- La pantalla de entrada también se disfraza, el saludo no repite el aviso, y
  la letra que va encima del dibujo del fondo también se lee.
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
# 28-10-2026: lo que vale igual para todo disfraz (el papel no se disfraza, el
# tamaño de la lluvia con dibujos) vive una sola vez en esta hoja.
COMUN = STATIC / "tema-disfraz-comun.css"
TODO_DISFRAZ = "html[data-skin]"
DS = STATIC / "sinac-ds.css"
HTML = INDEX.read_text(encoding="utf-8")
# 28-10-2026: qué tema va (la fecha, 'off', «Quitar tema», la vista previa),
# el catálogo y los adornos viven en este archivo, que también usa la
# Pre-auditoría. Las pruebas corren su JavaScript junto con el de index.html.
COMPARTIDO = STATIC / "temas-festivos.js"
JS_COMPARTIDO = COMPARTIDO.read_text(encoding="utf-8")
DISFRAZ = 'html[data-skin="halloween"]'
PAPEL = ("#p-analizar .result-area", "#f-factura-conceptos")
# 28-10-2026: el cielo que sobra a la derecha del título de la Pre-auditoría.
LUNA_PREAUDITORIA = ".pagina-preauditoria .cabecera-titulo::after"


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


def _reglas(hoja: Path = HOJA) -> list[dict]:
    """Todas las reglas de la hoja, con el @media en el que van.

    27-10-2026: la hoja se puede pasar (la usa también la prueba de Navidad).
    """
    css = _sin_comentarios(hoja.read_text(encoding="utf-8"))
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


def _regla(*selectores: str, hoja: Path = HOJA) -> dict[str, str]:
    """Las declaraciones de la regla que tiene exactamente esos selectores."""
    buscados = [" ".join(s.split()) for s in selectores]
    for r in _reglas(hoja):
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
    """03-12-2026: la hoja va en el molde de los disfraces (<template
    id="hojas-de-disfraz">), que el navegador no baja: temas-festivos.js pone solo
    la de la temporada. El molde sigue después de las otras hojas, para ganarles."""
    assert HOJA.exists(), "falta static/tema-halloween.css"
    cabeza = HTML[: HTML.index("</head>")]
    enlace = '<link rel="stylesheet" data-skin="halloween" href="/static/tema-halloween.css">'
    molde = cabeza[cabeza.index('<template id="hojas-de-disfraz">') : cabeza.index("</template>")]
    assert enlace in molde
    assert cabeza.count("/static/tema-halloween.css") == 1, "solo en el molde, no enlazada aparte"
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
    # 28-10-2026: los pone _ponerAdornosDelDisfraz (temas-festivos.js), que
    # también usa la Pre-auditoría; _ponerDisfraz le dice dónde van en el motor.
    assert "a.setAttribute('aria-hidden', 'true');" in _funcion("_ponerAdornosDelDisfraz")
    assert "_ponerAdornosDelDisfraz(skin, [" in _funcion("_ponerDisfraz")
    # Los dibujos que se ponen encima de algo (con position) tampoco.
    for r in _reglas():
        for s in r.get("selectores", []):
            if s.endswith(("::before", "::after")) and r["decl"].get("content") == '""':
                if "position" in r["decl"]:
                    assert r["decl"].get("pointer-events") == "none", s


def test_la_luna_va_en_el_cielo_que_sobra():
    """La luna es un pedazo más de la fila de la cabecera, entre la marca y los botones.

    Fija a 290 px quedaba detrás de «Buscar…», «Salir», el anillo del
    progreso o el bombillo, según el ancho de la ventana (1,1 a 1).
    """
    # 28-10-2026: la misma luna va en la Pre-auditoría, a la derecha del título.
    lunas = (f"{DISFRAZ} #app > header::before", f"{DISFRAZ} {LUNA_PREAUDITORIA}")
    luna = _regla(*lunas)
    assert "position" not in luna, "fuera de la fila (position) vuelve a quedar encima de algo"
    assert luna["order"] == "1" and luna["flex"] == "1 1 0" and luna["min-width"] == "0"
    assert _regla(f"{DISFRAZ} #app > header > .hdr-right")["order"] == "2"
    cuerpo = next(r["cuerpo"] for r in _reglas() if r.get("selectores") == list(lunas))
    assert "center / contain no-repeat" in cuerpo, "si sobra poco cielo, la luna se achica"
    assert "290px" not in HOJA.read_text(encoding="utf-8")


def test_los_botones_de_la_derecha_tapan_la_telarana():
    """«Salir» quedaba rayado por la telaraña: los botones llevan el fondo de la noche."""
    assert (
        _regla(f"{DISFRAZ} #app > header .hdr-btn")["background-color"] == "var(--hw-noche-honda)"
    )
    # Y por debajo de 980 px (donde la cabecera esconde «SINAC») no salen.
    escondidas = [
        r
        for r in _reglas()
        if r.get("selectores") == [f"{DISFRAZ} .dz-telarana"] and r["decl"].get("display") == "none"
    ]
    assert escondidas and escondidas[0]["medios"][-1] == "@media (max-width: 980px)"


def test_los_titulos_de_pantalla_se_disfrazan():
    """Vencimientos, Malla, Automatización y Mi día seguían negros."""
    claro = [r for r in _reglas() if r.get("decl", {}).get("color") == "var(--hw-calabaza-honda)"]
    juntos = " ".join(s for r in claro for s in r["selectores"])
    for clase in (".page-title", ".venc-title", ".malla-titulo", ".auto-titulo"):
        assert clase in juntos, clase
    assert _regla(f"{DISFRAZ} body:not(.dark) #p-mi-dia div:has(+ #midia-sub)")["--text"] == (
        "var(--hw-calabaza-honda)"
    )
    assert 'id="midia-sub"' in HTML, "el título de Mi día se encuentra por su subtítulo"


def test_las_tarjetas_del_tablero_tambien():
    """Las seis tarjetas grandes del Tablero tienen una regla con dos id."""
    assert _regla(f"{DISFRAZ} #p-dashboard #kpi-grid .kpi")["border-top"] == (
        "3px solid var(--hw-naranja)"
    )
    assert "#p-dashboard #kpi-grid .kpi{" in HTML


def test_la_entrada_se_disfraza_sin_tocar_el_formulario():
    """Lo primero que se ve cada mañana: el panel de la izquierda, de noche."""
    heroe = next(
        r["cuerpo"] for r in _reglas() if r.get("selectores") == [f"{DISFRAZ} .login-hero"]
    )
    assert "var(--hw-noche)" in heroe
    adornos = _regla(f"{DISFRAZ} .login-hero::after")
    assert adornos["mask-image"] == "none", "sin esto la máscara del dibujo viejo los borra"
    assert _regla(f"{DISFRAZ} .btn-login")["background"] == "var(--hw-calabaza)"
    # Del formulario, solo el botón, la rayita de arriba y la letra de ayuda.
    for r in _reglas():
        for sel in r.get("selectores", []):
            if (
                ".login-box" in sel
                or "login-field" in sel
                or "#login-" in sel.replace("#login-screen", "")
            ):
                assert sel in (
                    f"{DISFRAZ} .login-box::before",
                    f"{DISFRAZ} body.dark .login-box",
                ), sel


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
    # 28-10-2026: la regla que lo devuelve es la misma para todo disfraz.
    papel = _regla(*(f"{TODO_DISFRAZ} {p}" for p in PAPEL), hoja=COMUN)
    for v in sorted(tocadas):
        assert v in papel, f"{v} cambia con el disfraz y el papel no lo devuelve"
        assert _normal(papel[v]) == _normal(raiz[v]), f"{v}: {papel[v]} ≠ {raiz[v]}"


def test_el_papel_vuelve_al_claro_en_modo_claro():
    raiz = _root(HTML, ":root{")
    claro = _regla(f"{DISFRAZ} body:not(.dark)")
    papel = _regla(*(f"{TODO_DISFRAZ} body:not(.dark) {p}" for p in PAPEL), hoja=COMUN)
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
    """Ninguna regla de la hoja apunta adentro del papel.

    28-10-2026: las que lo devuelven a los colores de siempre son las mismas
    para todo disfraz y viven en static/tema-disfraz-comun.css.
    """
    for r in _reglas():
        for s in r.get("selectores", []):
            visible = _sin_not(s)
            assert "result-area" not in visible and "f-factura-conceptos" not in visible, (
                f"esta regla le pone disfraz al papel: {s}"
            )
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


# ─── 3. Halloween trae disfraz, y se puede quitar ──────────────────────────


def _bloque_del_tema() -> str:
    i = HTML.index("// ─── TEMA FESTIVO")
    return HTML[i : HTML.index("// Aplicar al cargar", i)]


def _funcion(nombre: str) -> str:
    """Una función entera (hasta la llave que la cierra), de index.html o del
    archivo compartido de los temas (28-10-2026)."""
    fuente = HTML if f"function {nombre}(" in HTML else JS_COMPARTIDO
    i = fuente.index(f"function {nombre}(")
    return fuente[i : fuente.index("\n}\n", i) + 3]


def _codigo() -> str:
    # 28-10-2026: primero el archivo compartido (static/temas-festivos.js),
    # que la página carga antes que su propio JavaScript.
    # La franja de capacitación comparte con el aviso festivo el espacio de
    # arriba: sus dos funciones van junto al bloque del tema.
    return (
        JS_COMPARTIDO
        + _bloque_del_tema()
        + _funcion("_mostrarBannerCapacitacion")
        + _funcion("_ocultarBannerCapacitacion")
    )


_ARNES = r"""
const _Fecha = Date;
const HOY = %(hoy)s;
global.Date = class extends _Fecha {
  constructor(...a) { if (a.length) super(...a); else super(HOY[0], HOY[1], HOY[2], 10, 0, 0); }
  static now() { return new _Fecha(HOY[0], HOY[1], HOY[2], 10).getTime(); }
};
let ids, avisos, almacen, sesion;
global.setTimeout = () => 0;
global.clearTimeout = () => {};
function caja(tag) {
  const c = {
    tagName: tag, id: '', className: '', dataset: {}, attrs: {}, hijos: [],
    hidden: false, innerHTML: '', textContent: '', parentNode: null,
    style: { setProperty(k, v) { this[k] = v; }, removeProperty(k) { delete this[k]; } },
    classList: { _c: new Set(), add(k) { this._c.add(k); }, remove(k) { this._c.delete(k); },
                 contains(k) { return this._c.has(k); } },
    setAttribute(k, v) { this.attrs[k] = String(v); },
    getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; },
    appendChild(c) { this.hijos.push(c); c.parentNode = this; if (c.id) ids[c.id] = c; return c; },
    insertBefore(c) { return this.appendChild(c); },
    remove() {
      if (this.id && ids[this.id] === this) delete ids[this.id];
      if (this.parentNode) this.parentNode.hijos = this.parentNode.hijos.filter((x) => x !== this);
      this.parentNode = null;
    },
    querySelector() { return null; },
  };
  // El alto de cada franja: ALTOS por id, o ALTO_AVISO para cualquier div.
  Object.defineProperty(c, 'offsetHeight', { get() {
    const a = global.ALTOS || {};
    return this.id in a ? a[this.id] : (tag === 'div' ? global.ALTO_AVISO || 0 : 0);
  } });
  return c;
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
  createElement: (t) => caja(t),
  addEventListener: () => {},
};
global.matchMedia = (q) => ({ matches: /reduce/.test(q) ? !!global.MENOS_MOVIMIENTO : false });
global.toast = (titulo, texto) => avisos.push(titulo);
function reiniciar(busqueda, guardado, entrada) {
  ids = {}; avisos = [];
  document.documentElement = caja('html');
  document.body = caja('body');
  document.head = caja('head');
  cabecera = caja('header');
  for (const id of ['pa-saludo-icono', 'pa-festivo', 'selector-festivo', 'app']) { const c = caja('div'); c.id = id; ids[id] = c; }
  // La pantalla de entrada, a la vista (sin la clase hidden), si se pide.
  if (entrada) { const c = caja('div'); c.id = 'login-screen'; ids['login-screen'] = c; }
  global.localStorage = memoria(guardado ? { _festivo_override: guardado } : {});
  global.sessionStorage = memoria({});
  global.location = { search: busqueda || '' };
}
function entrar() { ids['login-screen'].classList.add('hidden'); _lanzarLluviaPendiente(); }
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
    arriba: document.body.style.paddingTop || '',
    alto_aviso: document.documentElement.style['--alto-aviso'] || null,
    saludo: ids['pa-festivo'].hidden ? null : ids['pa-festivo'].innerHTML,
    lluvia: ids['festivo-particulas-layer']
      ? ids['festivo-particulas-layer'].hijos.map((h) => h.className + '|' + h.textContent) : null,
    lluvia_pendiente: !!window._lluviaFestivaPendiente,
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
    guion = _ARNES % {"hoy": json.dumps(list(hoy)), "codigo": _codigo(), "pasos": pasos}
    r = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=60, encoding="utf-8"
    )
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_halloween_trae_disfraz_y_cada_disfraz_su_hoja():
    """27-10-2026: Navidad también trae disfraz (test_el_tema_de_navidad_se_nota.py)."""
    salida = _correr(
        "salida.skins = Object.keys(TEMAS_FESTIVOS).filter((k) => TEMAS_FESTIVOS[k].skin);"
        "salida.halloween = TEMAS_FESTIVOS.halloween;"
    )
    assert sorted(salida["skins"]) == ["halloween", "navidad"]
    h = salida["halloween"]
    assert h["skin"] == "halloween"
    assert h["titulo"] == "¡Feliz Halloween!"
    assert "Día de los Niños" in h["mensaje"], "en Colombia el 31 también es el Día de los Niños"
    cabeza = HTML[: HTML.index("</head>")]
    for skin in salida["skins"]:
        assert (STATIC / f"tema-{skin}.css").exists(), skin
        # 03-12-2026: en el molde de los disfraces (temas-festivos.js pone la de la temporada).
        assert (
            f'<link rel="stylesheet" data-skin="{skin}" href="/static/tema-{skin}.css">' in cabeza
        ), skin
    assert '<option value="halloween">🎃 Halloween / Día de los Niños</option>' in HTML


def test_en_temporada_el_disfraz_se_pone_solo():
    s = _correr("reiniciar('', ''); aplicarTemaFestivo(); salida.auto = estado();")["auto"]
    assert s["skin"] == "halloween"
    assert s["aviso"] and s["adornos"] and s["adornos_ocultos"] == "true"
    # Con disfraz no se inyectan encima los colores sueltos de los demás temas.
    assert not s["colores_sueltos"]
    assert "Quitar tema" in s["aviso_texto"]
    assert "quitarTemaDeTemporada()" in s["aviso_texto"]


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


def test_el_espacio_de_arriba_tiene_un_solo_dueno():
    """La franja de capacitación conserva su espacio con o sin tema festivo.

    Las dos franjas van en top:0. Antes cada una ponía y quitaba el espacio por
    su lado: sin tema festivo (casi todo el año) o con el tema quitado, el
    tema le borraba el espacio a la de capacitación y la cabecera quedaba
    debajo de la franja amarilla.
    """
    pasos = (
        "ALTOS = {'banner-capacitacion': 27, 'banner-festivo-global': 56};"
        # Fuera de temporada: capacitación y luego el tema (que no hay).
        "reiniciar('', ''); _mostrarBannerCapacitacion('Capacitación 3 pm');"
        "aplicarTemaFestivo(); salida.sin_tema = estado();"
        # Con el tema apagado: igual.
        "reiniciar('', 'off'); _mostrarBannerCapacitacion('Capacitación 3 pm');"
        "aplicarTemaFestivo(); salida.apagado = estado();"
    )
    # 27-10-2026: el 15 de noviembre ya es Navidad; fuera de temporada es septiembre.
    s = _correr(pasos, hoy=(2026, 8, 15))
    for como in ("sin_tema", "apagado"):
        assert s[como]["arriba"] == "27px", f"{como}: la franja de capacitación perdió su espacio"
        assert s[como]["alto_aviso"] == "27px", como
    s = _correr(
        "ALTOS = {'banner-capacitacion': 27, 'banner-festivo-global': 56};"
        "reiniciar('', ''); _mostrarBannerCapacitacion('Capacitación 3 pm'); aplicarTemaFestivo();"
        "salida.las_dos = estado();"
        "quitarTemaDeTemporada(); salida.sin_festivo = estado();"
        "_ocultarBannerCapacitacion(); salida.ninguna = estado();"
    )
    assert s["las_dos"]["arriba"] == "56px", "con las dos, el espacio de la más alta"
    assert s["sin_festivo"]["arriba"] == "27px"
    assert s["ninguna"]["arriba"] == "" and s["ninguna"]["alto_aviso"] is None


def test_el_menu_del_celular_corre_con_el_aviso():
    """En el celular el menú es fijo: sin esto la cabecera le tapaba el comienzo."""
    i = HTML.index("@media(max-width:900px){\n  .sidebar-nav{")
    regla = HTML[i : HTML.index("}", i)]
    assert "top:calc(58px + var(--alto-aviso, 0px))" in regla


def test_quitar_tema_del_aviso_apaga_solo_esta_temporada():
    """«Quitar tema» quita el de ahora; la Navidad y el próximo año sí salen.

    Antes guardaba 'off' y apagaba todos los temas para siempre en ese
    navegador, sin decirlo; y un gestor no entra a Usuarios para volver a
    ponerlos.
    """
    s = _correr(
        "reiniciar('', ''); aplicarTemaFestivo(); quitarTemaDeTemporada();"
        "salida.al_quitar = estado();"
        "salida.guardado = localStorage.getItem('_festivo_override');"
        "aplicarTemaFestivo(); salida.al_volver = estado();"
    )
    assert s["guardado"] == "off:halloween:2026-10-27"
    for momento in ("al_quitar", "al_volver"):
        assert s[momento]["skin"] is None and not s[momento]["aviso"], momento
    assert "Tema quitado" in s["al_quitar"]["avisos"]
    # El 20 de diciembre: sale la Navidad y lo guardado se borra.
    navidad = _correr(
        "reiniciar('', 'off:halloween:2026-10-27'); aplicarTemaFestivo(); salida.e = estado();",
        hoy=(2026, 11, 20),
    )["e"]
    assert navidad["aviso"] and "Navidad" in navidad["aviso_texto"]
    assert navidad["guardado"] is None
    # El año siguiente vuelve Halloween.
    otro_anio = _correr(
        "reiniciar('', 'off:halloween:2026-10-27'); aplicarTemaFestivo(); salida.e = estado();",
        hoy=(2027, 9, 27),
    )["e"]
    assert otro_anio["skin"] == "halloween"


def test_desactivar_en_usuarios_sigue_apagando_todos():
    """«✕ Desactivar tema» (Usuarios) es el apagado de todos los temas."""
    s = _correr(
        "reiniciar('', 'off'); aplicarTemaFestivo(); salida.e = estado();",
        hoy=(2026, 11, 20),
    )["e"]
    assert s["skin"] is None and not s["aviso"] and s["guardado"] == "off"


def test_el_selector_muestra_auto_con_un_tema_quitado():
    i = HTML.index("// Inicializar selector en el panel Usuarios")
    bloque = HTML[i : HTML.index("});", i)]
    assert "cur.indexOf('off:') === 0 ? '' : cur" in bloque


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
    # 27-10-2026: Navidad ya trae disfraz; el ejemplo sin disfraz es Año Nuevo.
    s = _correr(
        "reiniciar('', 'anio_nuevo'); aplicarTemaFestivo(); salida.anio_nuevo = estado();"
        "reiniciar('', ''); aplicarTemaFestivo(); cambiarTemaFestivo('anio_nuevo');"
        "salida.cambio = estado();"
    )
    for como in ("anio_nuevo", "cambio"):
        assert s[como]["skin"] is None, como
        assert not s[como]["adornos"], como
        assert s[como]["colores_sueltos"], f"{como}: los demás temas siguen como estaban"


def test_la_lluvia_espera_a_que_se_entre_y_sale_con_dibujos():
    """La lluvia corría detrás de la pantalla de entrada y terminaba antes de entrar.

    Y era de emojis, que la página pinta en gris: con el disfraz cada gota es
    un dibujo de color de la hoja (clase fd-<dibujo>), sin letra.
    """
    s = _correr(
        "reiniciar('', '', true); aplicarTemaFestivo(); salida.en_la_entrada = estado();"
        "entrar(); salida.al_entrar = estado();"
        "reiniciar('', ''); aplicarTemaFestivo(); salida.con_sesion = estado();"
        "MENOS_MOVIMIENTO = true; reiniciar('', '', true); aplicarTemaFestivo(); entrar();"
        "salida.quieta = estado();"
        "MENOS_MOVIMIENTO = false; reiniciar('', 'anio_nuevo'); aplicarTemaFestivo();"
        "salida.anio_nuevo = estado();"
    )
    assert s["en_la_entrada"]["lluvia"] is None and s["en_la_entrada"]["lluvia_pendiente"]
    for como in ("al_entrar", "con_sesion"):
        gotas = s[como]["lluvia"]
        assert gotas and len(gotas) == 26, como
        assert all(
            g.startswith("fest-particula fest-dibujo fd-") and g.endswith("|") for g in gotas
        )
    assert s["quieta"]["lluvia"] is None, "con menos movimiento no llueve"
    # Los demás temas siguen con sus emojis.
    assert all(not g.endswith("|") for g in s["anio_nuevo"]["lluvia"])
    # Cada dibujo tiene su regla en la hoja, y initApp lanza la pendiente.
    dibujos = _correr("salida.d = TEMAS_FESTIVOS.halloween.dibujos;")["d"]
    escritas = {s for r in _reglas() for s in r.get("selectores", [])}
    for d in dibujos:
        assert f"{DISFRAZ} .fest-dibujo.fd-{d}" in escritas, d
    # initApp (al entrar, o al abrir con la sesión guardada) lanza la que
    # quedó pendiente, apenas se esconde la pantalla de entrada.
    init = _funcion("initApp")
    assert "_lanzarLluviaPendiente()" in init[: init.index("hdr-user")]


def test_el_saludo_no_repite_el_aviso():
    """Con el aviso a la vista, el saludo de Analizar lleva solo la frase corta."""
    s = _correr(
        "reiniciar('', ''); aplicarTemaFestivo(); salida.con_aviso = estado();"
        "ids['banner-festivo-global'].hijos[0].onclick(); salida.cerrado = estado();"
    )
    assert s["con_aviso"]["saludo"] == "<b>¡Feliz Halloween y feliz Día de los Niños!</b>"
    assert "Día de los Niños a los peques" in s["cerrado"]["saludo"]
    assert s["cerrado"]["arriba"] == ""


def test_fuera_de_temporada_solo_si_se_pide():
    # 27-10-2026: el 15 de noviembre ya es Navidad; fuera de temporada es septiembre.
    s = _correr(
        "reiniciar('', ''); aplicarTemaFestivo(); salida.septiembre = estado();"
        "reiniciar('?festivo=halloween', ''); aplicarTemaFestivo(); salida.a_la_fuerza = estado();",
        hoy=(2026, 8, 15),
    )
    assert s["septiembre"]["skin"] is None and not s["septiembre"]["aviso"]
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


def _color(valor: str, *fuentes: dict[str, str]) -> str:
    """Sigue los var(--x) (en las fuentes que se den, en orden) hasta el color."""
    while valor.startswith("var("):
        nombre = valor[4:].rstrip(")").split(",")[0].strip()
        valor = next(f[nombre] for f in fuentes if nombre in f)
    assert re.fullmatch(r"#[0-9a-fA-F]{6}", valor), valor
    return valor


def _dibujo_del_fondo(oscuro: bool) -> tuple[str, float]:
    """El color y la opacidad del dibujo de murciélagos y calabazas (body::before)."""
    modo = "body.dark::before" if oscuro else "body::before"
    for r in _reglas():
        if r.get("selectores") == [f"{DISFRAZ} {modo}"]:
            color = re.search(r"fill='%23([0-9A-Fa-f]{6})'", r["cuerpo"]).group(1)
            return "#" + color, float(r["decl"]["opacity"])
    raise AssertionError(f"falta la regla {modo}")


def _pares() -> list[tuple[str, str, str]]:
    raiz = _root(HTML, ":root{")
    hw = _regla(DISFRAZ)
    c = {k: v for k, v in hw.items() if k.startswith("--")}

    def col(valor: str, *mas: dict[str, str]) -> str:
        return _color(valor, *mas, c, raiz)

    claro = {k: col(raiz[k]) for k in ("--text", "--text2", "--text3")}
    claro.update({k: col(v) for k, v in _regla(f"{DISFRAZ} body:not(.dark)").items()})
    oscuro = {k: col(v) for k, v in _regla(f"{DISFRAZ} body.dark").items()}
    menu_decl = _regla(f"{DISFRAZ} .sidebar-nav")
    menu = {k: col(v, menu_decl) for k, v in menu_decl.items() if k.startswith("--")}
    c = {k: col(v) for k, v in c.items()}
    pares: list[tuple[str, str, str]] = []

    def par(nombre: str, letra: str, fondo: str):
        pares.append((nombre, letra, fondo))

    # La página con el dibujo del fondo encima (27-10-2026, revisión: el rojo
    # de «Vencidos» bajaba de 4,55 a 4,05 donde pasa un murciélago).
    dib_claro, op_claro = _dibujo_del_fondo(False)
    dib_oscuro, op_oscuro = _dibujo_del_fondo(True)
    claro_dibujo = _mezcla(dib_claro, op_claro, claro["--bg"])
    oscuro_dibujo = _mezcla(dib_oscuro, op_oscuro, oscuro["--bg"])
    assert op_claro <= 0.06 and op_oscuro <= 0.06, "el dibujo del fondo no pasa del 6 %"

    for t in ("--text", "--text2", "--text3", "--text4"):
        for f in ("--bg", "--bg-subtle"):
            par(f"claro {t} sobre {f}", claro[t], claro[f])
        par(f"claro {t} sobre el dibujo del fondo", claro[t], claro_dibujo)
        par(f"claro {t} sobre tarjeta blanca", claro[t], "#ffffff")
        for f in ("--bg", "--bg-card", "--bg-subtle"):
            par(f"oscuro {t} sobre {f}", oscuro[t], oscuro[f])
        par(f"oscuro {t} sobre el dibujo del fondo", oscuro[t], oscuro_dibujo)
        for f in ("--bg-card", "--bg-subtle"):
            par(f"menú {t} sobre {f}", menu[t], menu[f])
        for f in ("--hw-noche", "--hw-noche-honda"):
            par(f"menú {t} sobre {f}", menu[t], c[f])
    # Soportes: una tarjeta casi transparente (azul al 4 %, en línea) encima
    # del dibujo. Ahí el gris de --text3 de siempre bajaba a 4,36.
    par(
        "claro --text3 en la tarjeta de Soportes, encima del dibujo",
        claro["--text3"],
        _mezcla("#0ea5e9", 0.04, claro_dibujo),
    )
    par("rojo de la Malla sobre el dibujo del fondo", c["--hw-rojo"], claro_dibujo)
    # La caja de entrada es blanca también en oscuro: su letra de ayuda.
    par("letra de ayuda de la entrada (#fafbfc), en oscuro", c["--hw-gris-lila"], "#fafbfc")
    for f in ("--hw-noche", "--hw-noche-honda"):
        par(
            f"menú activo sobre {f}",
            c["--hw-naranja-suave"],
            _mezcla(c["--hw-naranja-vivo"], 0.16, c[f]),
        )
        par(f"cabecera: letra blanca sobre {f}", "#ffffff", c[f])
        par(f"cabecera: subtítulo sobre {f}", _mezcla("#ffffff", 0.62, c[f]), c[f])
        par(f"enlace del menú sobre {f}", c["--hw-lila"], c[f])
    # «Salir» y los botones de la derecha: blanco al 50 % sobre su fondo de noche.
    par(
        "cabecera: «Salir» sobre su fondo",
        _mezcla("#ffffff", 0.5, c["--hw-noche-honda"]),
        c["--hw-noche-honda"],
    )
    for f in ("--hw-noche-media", "--hw-noche"):
        par(f"aviso: letra sobre {f}", c["--hw-crema"], c[f])
        par(f"aviso: título sobre {f}", c["--hw-naranja-suave"], c[f])
        # La pantalla de entrada: su letra más tenue es blanca al 60 %.
        par(f"entrada: pie (blanco al 60 %) sobre {f}", _mezcla("#ffffff", 0.6, c[f]), c[f])
    par("botón principal", "#ffffff", c["--hw-calabaza"])
    par("botón principal, encima", "#ffffff", c["--hw-calabaza-honda"])
    par("botón secundario", c["--hw-morado-hondo"], c["--hw-lila-suave"])
    par("botón secundario, encima", c["--sinac-blue-900"], c["--sinac-blue-100"])
    par(
        "botón secundario en oscuro",
        c["--hw-lila"],
        c["--hw-boton-oscuro"],
    )
    for f in (claro["--bg"], claro["--bg-subtle"], "#ffffff", claro_dibujo):
        par(f"enlace sobre {f}", c["--hw-morado"], f)
        par(f"pestaña elegida sobre {f}", c["--hw-morado"], f)
        par(f"título en claro sobre {f}", c["--hw-calabaza-honda"], f)
        par(f"saludo en claro sobre {f}", c["--hw-morado-noche"], f)
    par("cifra de tarjeta en claro", c["--hw-calabaza"], "#ffffff")
    for f in ("--bg", "--bg-card", "--bg-subtle"):
        par(f"título en oscuro sobre {f}", c["--hw-naranja-vivo"], oscuro[f])
        par(f"pestaña elegida en oscuro sobre {f}", c["--hw-lila"], oscuro[f])
    par("título en oscuro sobre el dibujo del fondo", c["--hw-naranja-vivo"], oscuro_dibujo)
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
// 27-10-2026: el mismo guion mide el disfraz de Navidad (argumento 3).
const SKIN = process.argv[3] || 'halloween';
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
  // 03-12-2026: la hoja del disfraz ya no viene enlazada en la página: la pone
  // temas-festivos.js cuando va ese disfraz, y aquí el tema está apagado ('off').
  // Se pone como la pone el motor al escoger un tema, y se espera a que llegue.
  await page.evaluate((skin) => _asegurarHojaDelDisfraz(skin), SKIN);
  await page.waitForFunction((skin) => Array.from(document.styleSheets)
    .some((s) => (s.href || '').endsWith('/tema-' + skin + '.css')), SKIN, { timeout: 20000 });
  // Cuántas reglas leyó el navegador de la hoja: una regla con un selector
  // que no entiende se pierde entera, sin avisar.
  salida.reglas_leidas = await page.evaluate((skin) => {
    const hoja = Array.from(document.styleSheets).find((s) => (s.href || '').endsWith('/tema-' + skin + '.css'));
    if (!hoja) return null;
    const contar = (lista) => Array.from(lista).reduce((n, r) => n + (r instanceof CSSMediaRule ? contar(r.cssRules) : 1), 0);
    return contar(hoja.cssRules);
  }, SKIN);
  for (const oscuro of [false, true]) {
    // Se espera a que terminen las transiciones de color (el fondo tarda 0,2 s).
    await page.evaluate((o) => { document.body.classList.toggle('dark', o); delete document.documentElement.dataset.skin; }, oscuro);
    await page.waitForTimeout(600);
    const sin = await medir();
    await page.evaluate((skin) => { document.documentElement.dataset.skin = skin; }, SKIN);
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


# ─── 6. En un navegador de verdad: la cabecera y el menú del celular ───────
# (27-10-2026, revisión). Se abre la página con el tema puesto y con TODOS los
# botones de la cabecera a la vista (la más llena posible), y se mide.

_CABECERA = r"""
const path = require('path');
const fs = require('fs');
let playwright;
try { playwright = require('playwright'); } catch (e) { console.log(JSON.stringify({sin: 'playwright'})); process.exit(0); }
const STATIC = process.argv[2];
async function servir(ctx) {
  await ctx.addInitScript(() => { try { localStorage.setItem('_festivo_override', 'halloween'); } catch (e) {} });
  await ctx.route('**/*', (route) => {
    const u = new URL(route.request().url());
    if (u.hostname !== 'motor.prueba') return route.abort();
    if (!u.pathname.startsWith('/static/') && u.pathname !== '/') return route.fulfill({ status: 404, body: '' });
    const archivo = u.pathname === '/' ? path.join(STATIC, 'index.html')
      : path.join(STATIC, u.pathname.replace(/^\/static\//, ''));
    if (!fs.existsSync(archivo)) return route.fulfill({ status: 404, body: '' });
    const tipo = archivo.endsWith('.css') ? 'text/css' : archivo.endsWith('.js') ? 'text/javascript'
      : archivo.endsWith('.html') ? 'text/html; charset=utf-8' : 'application/octet-stream';
    return route.fulfill({ status: 200, contentType: tipo, body: fs.readFileSync(archivo) });
  });
}
async function abrir(ctx) {
  const page = await ctx.newPage();
  await page.goto('http://motor.prueba/', { waitUntil: 'load' });
  await page.waitForFunction(() => document.documentElement.dataset.skin === 'halloween', null, { timeout: 20000 });
  await page.evaluate(() => {
    document.getElementById('login-screen').classList.add('hidden');
    document.getElementById('app').classList.add('show');
    for (const id of ['hdr-lote-entidad-btn', 'hdr-progreso-btn', 'td-fab', 'fb-fab', 'asist-fab', 'pa-ia-badge']) {
      const b = document.getElementById(id); if (b) b.style.display = 'flex';
    }
    document.getElementById('hdr-user').textContent = 'COORDINADOR DE PRUEBA';
  });
  await page.waitForTimeout(400);
  return page;
}
function medirLuna() {
  const h = document.querySelector('#app > header');
  const izq = document.querySelector('.hdr-left').getBoundingClientRect();
  const ancho = parseFloat(getComputedStyle(h, '::before').width) || 0;
  const luna = { left: izq.right, right: izq.right + ancho };
  const visible = (e) => { const r = e.getBoundingClientRect(); return r.width >= 1 && r.height >= 1 && getComputedStyle(e).visibility !== 'hidden'; };
  const choques = [];
  if (ancho > 0) {
    for (const e of h.querySelectorAll('*')) {
      if (e.closest('.disfraz-adornos') || e.matches('.hdr-left, .hdr-right') || !visible(e)) continue;
      const r = e.getBoundingClientRect();
      if (r.left < luna.right - 0.5 && luna.left < r.right - 0.5) choques.push(e.id || e.getAttribute('class') || e.tagName);
    }
  }
  const der = Array.from(document.querySelector('.hdr-right').children).filter(visible).map((e) => e.getBoundingClientRect().left);
  return { ancho, choques, hueco: Math.min(...der) - izq.right };
}
(async () => {
  let nav;
  try { nav = await playwright.chromium.launch(); }
  catch (e) { console.log(JSON.stringify({sin: 'chromium'})); return; }
  const salida = { luna: {} };
  const ctx = await nav.newContext({ viewport: { width: 1440, height: 900 } });
  await servir(ctx);
  const page = await abrir(ctx);
  for (const w of [1024, 1100, 1180, 1280, 1366, 1440, 1920]) {
    await page.setViewportSize({ width: w, height: 900 });
    await page.waitForTimeout(250);
    salida.luna[w] = await page.evaluate(medirLuna);
  }
  salida.boton = await page.evaluate(() => getComputedStyle(document.querySelector('#app > header .hdr-btn')).backgroundColor);
  salida.kpi = await page.evaluate(() => {
    const k = getComputedStyle(document.querySelector('#p-dashboard #kpi-grid .kpi'));
    return k.borderTopWidth + ' ' + k.borderTopColor;
  });
  await page.setViewportSize({ width: 960, height: 900 });
  await page.waitForTimeout(250);
  salida.telas_960 = await page.evaluate(() => Array.from(document.querySelectorAll('.dz-telarana')).map((t) => getComputedStyle(t).display));
  await ctx.close();
  const cel = await nav.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  await servir(cel);
  const pc = await abrir(cel);
  await pc.evaluate(() => toggleSidebar(true));
  await pc.waitForTimeout(400);
  salida.celular = await pc.evaluate(() => ({
    aviso: document.getElementById('banner-festivo-global').offsetHeight,
    cabecera: document.querySelector('#app > header').getBoundingClientRect().top,
    menu: document.querySelector('.sidebar-nav').getBoundingClientRect().top,
    ancho: document.documentElement.scrollWidth,
  }));
  await nav.close();
  console.log(JSON.stringify(salida));
})().catch((e) => { console.error(e); process.exit(1); });
"""


@pytest.fixture(scope="module")
def en_la_cabecera(tmp_path_factory):
    modulos = _modulos_de_node()
    if not modulos:
        pytest.skip("no hay node con Playwright en este equipo")
    guion = tmp_path_factory.mktemp("cabecera") / "cabecera.js"
    guion.write_text(_CABECERA, encoding="utf-8")
    r = subprocess.run(
        ["node", str(guion), str(STATIC)],
        capture_output=True,
        text=True,
        timeout=240,
        encoding="utf-8",
        env={**os.environ, "NODE_PATH": modulos},
    )
    assert r.returncode == 0, r.stderr[-2000:]
    datos = json.loads(r.stdout.strip().splitlines()[-1])
    if "sin" in datos:
        pytest.skip(f"no se pudo abrir el navegador ({datos['sin']})")
    return datos


def test_en_el_navegador_la_luna_no_tapa_nada(en_la_cabecera):
    """Ningún botón ni letra de la cabecera queda encima de la luna, en ningún ancho."""
    for ancho, m in en_la_cabecera["luna"].items():
        assert not m["choques"], f"a {ancho} px la luna queda detrás de {m['choques']}"
        assert abs(m["ancho"] - max(0, m["hueco"])) <= 1, f"a {ancho} px no ocupa el hueco: {m}"
    assert en_la_cabecera["luna"]["1920"]["ancho"] >= 60, "en una pantalla ancha la luna sí sale"


def test_en_el_navegador_los_botones_tapan_la_telarana(en_la_cabecera):
    assert en_la_cabecera["boton"] == "rgb(13, 6, 20)"
    assert en_la_cabecera["telas_960"] == ["none", "none"]


def test_en_el_navegador_las_tarjetas_del_tablero_van_en_naranja(en_la_cabecera):
    assert en_la_cabecera["kpi"] == "3px rgb(234, 88, 12)"


def test_en_el_navegador_el_menu_del_celular_arranca_bajo_la_cabecera(en_la_cabecera):
    c = en_la_cabecera["celular"]
    assert c["aviso"] > 36, "en el celular el aviso ocupa más de un renglón"
    assert c["cabecera"] == c["aviso"], "la página le deja al aviso lo que mide"
    # El menú arranca donde siempre respecto de la cabecera (58 px más abajo).
    assert c["menu"] - c["cabecera"] == 58
    assert c["ancho"] == 390, "sin desplazamiento a los lados"
