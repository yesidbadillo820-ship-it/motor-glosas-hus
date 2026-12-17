"""Los temas animados: la capa de movimiento de los temas de color (F11 del plan).

POR QUÉ EXISTE. Yesid, 02-12-2026 (G-67): «esos temas los quiero bien programados como de
página hecha con mucha programación y dedicación, no que suene a pura página web hecha
con IA». El 04-12-2026 mandó arrancarlos (G-71): «haz todo de una vez… sin necesidad de
parar». La regla con que se aceptan está en PU-31 del registro y en el punto 6 del plan.
Aquí hay una prueba por regla, sin navegador, y al final lo mismo en un navegador de
verdad contra el motor de prueba.

- `tools/temas_animados.py` arma `static/temas-animados.css` y `static/temas-animados.js`.
  No es un sistema nuevo: usa la lista de `tools/temas_de_color.py`.
- Cada tema tiene tres piezas dibujadas a mano: el ambiente (el fondo que se mueve), la
  firma (el adorno de la cabecera) y la micro.
- El piloto es Azul noche. Los otros 15 están en `POR_HACER`, en el orden del plan.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from test_la_bandeja_recuerda_donde_estaba import arrancar_el_motor_de_la_bandeja
from test_la_pagina_se_recarga_sola import _guion_en_el_navegador
from una_vez_por_corrida import una_vez_por_corrida

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))
import temas_animados as ta  # noqa: E402
import temas_de_color as tc  # noqa: E402

CSS = (RAIZ / "static" / "temas-animados.css").read_text(encoding="utf-8")
JS = (RAIZ / "static" / "temas-animados.js").read_text(encoding="utf-8")
DE_COLOR = {t["id"]: t for t in tc.todos()}
HECHOS = sorted(ta.ANIMADOS)
#: Los fotogramas de cada animación: nombre → lo que va entre sus llaves.
FOTOGRAMAS = {
    m.group(1): m.group(2)
    for m in re.finditer(r"@keyframes ([\w-]+)\{((?:[^{}]*\{[^{}]*\})*)\}", CSS)
}
#: El bloque de las micros: solo existe si el sistema no pide menos movimiento.
_MICROS = re.search(r"@media \(prefers-reduced-motion:no-preference\)\{(.*)\}\s*$", CSS, re.S)
MICROS = _MICROS.group(1) if _MICROS else ""


def _del_tema(tema_id: str) -> str:
    """El pedazo de la hoja que es de ese tema: desde su renglón de tonos hasta el del
    siguiente tema (o hasta el bloque de las micros, que va al final)."""
    desde = CSS.index(f'html[data-tema="{tema_id}"]{{--ta-vivo:')
    hasta = [
        x
        for x in (CSS.find('\nhtml[data-tema="', desde + 1), CSS.find("\n/* micro */", desde + 1))
        if x > 0
    ]
    return CSS[desde : min(hasta) if hasta else len(CSS)]


# ── a) Dónde vive cada tema ─────────────────────────────────────────────────


def test_son_los_temas_de_color_y_ninguno_de_mas():
    """Es la capa de movimiento de los 16 de color, con su mismo identificador."""
    de_color = [t[0] for t in tc.TEMAS]
    assert len(de_color) == 16
    assert sorted([*ta.ANIMADOS, *ta.POR_HACER]) == sorted(de_color)
    assert not set(ta.ANIMADOS) & set(ta.POR_HACER), "uno no puede estar hecho y por hacer"
    # El de alto contraste va aparte y no se anima.
    assert "alto-contraste" in DE_COLOR and "alto-contraste" not in [*ta.ANIMADOS, *ta.POR_HACER]


def test_el_piloto_es_azul_noche():
    assert "azul-noche" in ta.ANIMADOS


def test_los_que_faltan_van_en_el_orden_del_plan():
    """F11: Océano, Índigo y Grafito. F12 y F13, en el orden del punto 6 del plan."""
    plan = ["oceano", "indigo", "grafito", "turquesa", "pino", "cielo", "cobalto", "lavanda",
            "uva", "orquidea", "rosa", "cafe", "arena", "pizarra", "acero"]  # fmt: skip
    assert [t for t in plan if t in ta.POR_HACER] == list(ta.POR_HACER)


def test_los_archivos_estan_al_dia_con_el_programa():
    """Nadie los edita a mano: si se cambia un tema, se corre tools/temas_animados.py."""
    assert ta.armar_css() == CSS
    assert ta.armar_js() == JS


@pytest.mark.parametrize("pagina", ["static/v2.html", "static/index.html"])
def test_cada_pagina_lo_carga_despues_del_color_y_antes_del_disfraz(pagina):
    html = (RAIZ / pagina).read_text(encoding="utf-8")
    hoja = html.index("/static/temas-animados.css")
    assert html.index("/static/temas-color.css") < hoja < html.index("/static/tema-navidad.css")
    cabeza = html.split("</head>")[0]
    assert cabeza.index("/static/temas-color.js") < cabeza.index("/static/temas-animados.js")


def test_ningun_tema_edita_las_paginas_a_mano():
    """Las capas las engancha el JavaScript: en las páginas no hay nada de un tema."""
    for pagina in ("static/v2.html", "static/index.html", "static/preauditoria.html"):
        html = (RAIZ / pagina).read_text(encoding="utf-8")
        # Con el borde de la palabra: «acta-firma» es de otra pantalla.
        for clase in ("ta-ambiente", "ta-firma", "ta-estrella", "selector-movimiento"):
            assert not re.search(rf"(?<![\w-]){clase}(?![\w-])", html), f"{clase} en {pagina}"


# ── b) Tres piezas por tema, y l) su brief ──────────────────────────────────


@pytest.mark.parametrize("tema_id", HECHOS)
def test_cada_tema_trae_su_brief_su_firma_y_sus_tres_piezas(tema_id):
    animado = ta.ANIMADOS[tema_id]
    # El brief: una línea, con el material, el movimiento y la geometría.
    assert "\n" not in animado.brief and 60 <= len(animado.brief) <= 200
    assert animado.brief.count(":") == 1 and animado.brief.count(";") == 1
    assert animado.firma_nombre.strip(), "la firma tiene nombre"
    assert len(animado.se_mueve) == 3 and all(q.strip() for q in animado.se_mueve)
    # Las dos capas son SVG escrito a mano: sin imágenes ni letras.
    for dibujo in (animado.ambiente, animado.firma):
        assert dibujo.startswith("<path") and "<image" not in dibujo and "<text" not in dibujo
    # La micro: un movimiento de la página, solo con transform. El modo lo pone el
    # programa, y en las animaciones no se cuela ninguna micro.
    assert re.fullmatch(r"[.\w:()\-, ]+\{transform:[^;{}]+\}", animado.micro), animado.micro
    assert "data-movimiento" not in animado.micro and "data-movimiento" not in animado.css


def test_los_puntos_y_las_rayas_del_dibujo():
    """Las estrellas son puntos de un solo trazo, cada uno donde se dijo."""
    assert ta._puntos([(10, 20)]) == "M10 20h0"
    assert ta._puntos([(10, 20), (15, 12), (4, 30)]) == "M10 20h0m5-8h0m-11 18h0"
    assert ta._rayas([[(1, 2), (3, 4)], [(5, 6), (7, 8), (9, 1)]]) == "M1 2L3 4M5 6L7 8L9 1"
    # Los anillos y los rayos: cada uno sale de donde terminó el anterior.
    assert ta._anillos([(10, 20, 3)]) == "M7 20a3 3 0 1 0 6 0a3 3 0 1 0-6 0"
    assert ta._anillos([(10, 20, 3), (30, 25, 2)]) == (
        "M7 20a3 3 0 1 0 6 0a3 3 0 1 0-6 0m21 5a2 2 0 1 0 4 0a2 2 0 1 0-4 0"
    )
    assert ta._rayos([(10, 20, 5), (14, 22, 6), (12, 30, 2)]) == "M10 20v5m4-3v6m-2 2v2"
    # Las elipses, las figuras cerradas y los pinos (F12).
    assert ta._elipse(10, 20, 6, 2) == "M4 20a6 2 0 1 0 12 0a6 2 0 1 0-12 0"
    assert ta._poligono([(0, 0), (-3, 5), (-1, 5), (2, 8), (2, 3)]) == "M0 0l-3 5h2l3 3v-5z"
    assert ta._pino(100, 10, 1, ta._FORMA_DEL_PINO_CHICO) == (
        "M100 10l-3 5h2l-4 5h10l-4-5h2zm0 10v3"
    )
    # La florcita de la orquídea (F13): cinco rayas cortas que salen del centro.
    assert ta._florcita(10, 20) == "M10 20v-3m0 3l3-1m-3 1l2 2m-2-2l-2 2m2-2l-3-1"
    # Un pino es igual a los dos lados.
    for forma in (ta._FORMA_DEL_PINO, ta._FORMA_DEL_PINO_CHICO):
        assert sorted((-a, b) for a, b in forma) == sorted(forma)
    # Y un punto con la punta redonda se dibuja como un círculo: lo dice la hoja común.
    assert (
        ".ta-ambiente path,.ta-firma path{fill:none;stroke:currentColor;stroke-linecap:round}"
        in CSS
    )


def test_los_nombres_de_las_piezas_dicen_lo_que_son():
    """Nada de «.tema-1-capa-2»: ni números ni «tema» ni «capa» en el nombre."""
    for tema_id in HECHOS:
        animado = ta.ANIMADOS[tema_id]
        clases = set(re.findall(r'class="([^"]+)"', animado.ambiente + animado.firma))
        nombres = {n for c in clases for n in c.split()}
        assert nombres, tema_id
        for nombre in nombres:
            assert nombre.startswith("ta-") and not re.search(r"\d|tema|capa", nombre), nombre


def test_cada_pieza_es_de_un_solo_tema():
    """Las reglas van por el nombre de la pieza: dos temas no pueden llamar igual a una."""
    vistas: dict[str, str] = {}
    for tema_id in HECHOS:
        animado = ta.ANIMADOS[tema_id]
        for nombre in set(re.findall(r"\.(ta-[\w-]+)", animado.css)) - {"ta-ambiente", "ta-firma"}:
            assert vistas.setdefault(nombre, tema_id) == tema_id, nombre
        for nombre in re.findall(r"@keyframes ([\w-]+)", animado.css):
            assert vistas.setdefault("@" + nombre, tema_id) == tema_id, nombre


def test_ningun_dibujo_usa_una_pieza_de_otro_tema():
    """Las reglas no dicen de qué tema son: si un dibujo usara el nombre de una pieza de
    otro tema, se le pegaría su grueso, su tono o su movimiento."""
    de_quien = {
        nombre: tema_id
        for tema_id in HECHOS
        for nombre in set(re.findall(r"\.(ta-[\w-]+)", ta.ANIMADOS[tema_id].css))
    }
    for tema_id in HECHOS:
        animado = ta.ANIMADOS[tema_id]
        clases = re.findall(r'class="([^"]+)"', animado.ambiente + animado.firma)
        for nombre in {n for c in clases for n in c.split()}:
            assert de_quien.get(nombre, tema_id) == tema_id, f"{tema_id} usa {nombre}"


# ── c) El JavaScript: uno solo, y cero por cuadro ───────────────────────────


def test_el_javascript_compila():
    node = shutil.which("node")
    if not node:
        pytest.skip("no hay node en este equipo")
    r = subprocess.run([node, "--check", str(RAIZ / "static" / "temas-animados.js")],
                       capture_output=True, text=True, timeout=60)  # fmt: skip
    assert r.returncode == 0, r.stderr


def test_los_dibujos_van_sin_escapar_en_el_javascript():
    """Con comillas simples dentro del JavaScript no hay que escaparlas: así caben los 16."""
    assert '\\"' not in JS
    for tema_id in HECHOS:
        animado = ta.ANIMADOS[tema_id]
        for dibujo in (animado.ambiente, animado.firma):
            assert dibujo.replace('"', "'") in JS, tema_id


def test_el_javascript_sale_sin_comentarios_de_renglon():
    """Los comentarios se quedan en el programa que lo arma; el archivo tiene tope de peso."""
    assert not re.search(r"^//", JS, re.M)
    assert "// " in ta.PLANTILLA_JS, "el programa sí los tiene"


def test_cero_javascript_por_cuadro():
    """El movimiento es CSS: el JavaScript engancha las capas y no vuelve a tocar nada."""
    for prohibido in ("requestAnimationFrame", "setInterval", "setTimeout", ".animate("):
        assert prohibido not in JS, prohibido


# ── d) Lo que se mueve: solo transform y opacity ────────────────────────────


def test_hay_fotogramas_que_revisar():
    assert FOTOGRAMAS, "la hoja no trae ninguna animación"


@pytest.mark.parametrize("nombre", sorted(FOTOGRAMAS))
def test_cada_animacion_solo_mueve_transform_y_opacity(nombre):
    propiedades = set(
        re.findall(r"([\w-]+)\s*:", re.sub(r"[\d.,%\s]*(?:from|to)?\s*\{", "{", FOTOGRAMAS[nombre]))
    )
    assert propiedades, nombre
    assert propiedades <= {"transform", "opacity"}, f"{nombre} mueve {propiedades}"


def test_ninguna_transicion_ni_animacion_toca_lo_prohibido():
    """Ni `top`, `left`, `width`, `height`, `box-shadow` ni `filter` en movimiento."""
    assert "transition" not in CSS, "la capa de movimiento no usa transiciones"
    for cuerpo in FOTOGRAMAS.values():
        for prohibida in ("top", "left", "width", "height", "box-shadow", "filter", "background"):
            assert not re.search(rf"(?<![\w-]){prohibida}\s*:", cuerpo), prohibida


# ── e) y f) Menos movimiento, la pestaña escondida y la impresión ───────────


def test_menos_movimiento_lo_apaga_todo():
    bloque = re.search(r"@media \(prefers-reduced-motion:reduce\)\{(.*?\})\}", CSS, re.S)
    assert bloque, "falta el bloque de prefers-reduced-motion"
    assert ".ta-ambiente *,.ta-firma *{animation:none!important}" in bloque.group(1)


def test_las_micros_solo_existen_sin_menos_movimiento():
    """Las micros van todas en un bloque que el sistema apaga con «menos movimiento»."""
    assert (
        CSS.rstrip().endswith("}")
        and "/* micro */\n@media (prefers-reduced-motion:no-preference){" in CSS
    )
    for tema_id in HECHOS:
        micro = f'html[data-tema="{tema_id}"][data-movimiento=festivo] {ta.ANIMADOS[tema_id].micro}'
        assert micro in MICROS, tema_id
    # Fuera de ese bloque no hay ninguna micro.
    fuera = CSS[: CSS.index("/* micro */")]
    assert "[data-movimiento=festivo]" not in fuera


def test_con_la_pestana_escondida_se_para_y_al_volver_sigue():
    assert (
        "html[data-ta-en-pausa] .ta-ambiente *,html[data-ta-en-pausa] .ta-firma *"
        "{animation-play-state:paused!important}" in CSS
    )
    assert "visibilitychange" in JS and "document.hidden" in JS
    assert "setAttribute('data-ta-en-pausa'" in JS and "removeAttribute('data-ta-en-pausa')" in JS


def test_al_imprimir_no_sale_ninguna_capa():
    assert "@media print{.ta-ambiente,.ta-firma,.ta-pausa{display:none!important}}" in CSS


# ── g) El fondo va detrás, y el papel no se disfraza ────────────────────────


def test_el_ambiente_va_fijo_y_detras_del_contenido():
    assert ".ta-ambiente{position:fixed;inset:0;z-index:-1;" in CSS
    assert "document.body.insertBefore(capa('ta-ambiente'" in JS


def test_el_papel_no_se_mueve():
    """En «Analizar» el ambiente no se pone, y ninguna regla del tema toca el papel."""
    assert "html:has(#p-analizar.active) .ta-ambiente{display:none}" in CSS
    for papel in (".result-area", "#f-factura-conceptos", "#result-area"):
        assert papel not in CSS, f"el tema no le pone reglas al papel: {papel}"
    # Si el navegador no entiende :has(), en la página que tiene el papel no se pone.
    assert "CSS.supports('selector(:has(a))')" in JS and "getElementById('p-analizar')" in JS
    assert "if (!conPapel || entiende) {" in JS


def test_las_capas_no_reciben_clics_ni_las_lee_el_lector():
    assert ".ta-ambiente,.ta-firma{pointer-events:none;" in CSS
    assert "caja.setAttribute('aria-hidden', 'true')" in JS
    assert 'focusable="false"' in JS


def test_el_disfraz_de_temporada_manda_en_la_cabecera():
    """«Un tema animado no reemplaza el disfraz»: con disfraz, la firma no sale."""
    assert "html[data-skin] .ta-firma,html.embebida .ta-firma{display:none}" in CSS


# ── h) El contraste, medido ─────────────────────────────────────────────────


@pytest.mark.parametrize("tema_id", HECHOS)
@pytest.mark.parametrize("modo", ["claro", "oscuro"])
@pytest.mark.parametrize("capa", ["pagina", "cabecera"])
def test_la_letra_se_lee_sobre_el_tono_mas_marcado(tema_id, modo, capa):
    """4,5 a 1 la letra y 7 a 1 los títulos, sobre el tono de cada capa."""
    t = ta.tonos(DE_COLOR[tema_id])
    tono = t[modo]["vivo" if capa == "pagina" else "firma"]
    letras = t["letras"][f"{capa}_{modo}"]
    assert letras
    for color, minimo in letras:
        assert tc.contraste(color, tono) >= minimo, (color, tono, minimo)
    # Sobre la página van el título (7 a 1) y la letra (4,5); en la cabecera no hay títulos.
    minimos = {m for _c, m in letras}
    assert (ta.TITULOS in minimos) is (capa == "pagina") and ta.LETRA in minimos


@pytest.mark.parametrize("tema_id", HECHOS)
def test_las_letras_medidas_son_las_del_tema(tema_id):
    """Los colores con que se mide son los de ese tema y los de la página nueva."""
    tema, t = DE_COLOR[tema_id], ta.tonos(DE_COLOR[tema_id])
    c, o = tema["claro"], tema["oscuro"]
    v2 = (RAIZ / "static" / "v2" / "v2.css").read_text(encoding="utf-8")
    assert f"--text3: {ta.TENUE_CLARO}; --text4: {ta.TENUE_CLARO};" in v2
    assert (
        f"--text: {ta.TEXTO_OSCURO}; --text2: {ta.TEXTO2_OSCURO}; "
        f"--text3: {ta.TENUES_OSCURO[0]}; --text4: {ta.TENUES_OSCURO[1]};" in v2
    )
    en = {capa: [color for color, _m in letras] for capa, letras in t["letras"].items()}
    # Sobre el fondo de la página, sin la letra del color del tema y con el borde del foco
    # a 3 a 1 (P-292); sobre la cabecera, con la letra del color del tema.
    assert set(en["pagina_claro"]) == {
        c["--st-tinta"], c["--st-tinta-2"], ta.TENUE_CLARO, c["--st-azul-vivo"],
    }  # fmt: skip
    assert set(en["pagina_oscuro"]) == {
        ta.TEXTO_OSCURO, ta.TEXTO2_OSCURO, *ta.TENUES_OSCURO, o["--st-azul-vivo"],
    }  # fmt: skip
    for modo, colores in (("claro", c), ("oscuro", o)):
        letras = dict(t["letras"][f"pagina_{modo}"])
        assert letras[colores["--st-azul-vivo"]] == ta.NO_ES_LETRA, (tema_id, modo)
        assert colores["--st-azul"] not in letras and colores["--st-azul-boton"] not in letras
    assert {c["--st-tinta"], c["--st-tinta-2"], c["--st-azul"]} == set(en["cabecera_claro"])
    assert {ta.TEXTO_OSCURO, ta.TEXTO2_OSCURO, o["--st-azul"]} == set(en["cabecera_oscuro"])
    # Y el fondo de cada capa es el de verdad: el de la página, y el de la cabecera, que
    # es papel al 92 % sobre el fondo (`#app > header` en static/v2/v2.css).
    assert t["claro"]["fondo"] == c["--st-fondo"] and t["oscuro"]["fondo"] == tc.FONDO_OSCURO
    assert "background: color-mix(in srgb, var(--bg-card) 92%, transparent);" in v2
    assert t["claro"]["cabecera"] == ta.mezcla(c["--st-papel"], c["--st-fondo"], 0.92)
    assert t["oscuro"]["cabecera"] == ta.mezcla(tc.TARJETA_OSCURA, tc.FONDO_OSCURO, 0.92)


@pytest.mark.parametrize("tema_id", HECHOS)
def test_cada_capa_se_ve(tema_id):
    """«Va fijo detrás del contenido, y se ve»: el tono se distingue de su fondo. Las que
    no llegan por la regla del contraste están en `TENUES`, con su porqué, y la lista
    dice exactamente cuáles son."""
    t = ta.tonos(DE_COLOR[tema_id])
    for modo in ("claro", "oscuro"):
        for capa, tono, fondo in (("ambiente", "vivo", "fondo"), ("firma", "firma", "cabecera")):
            se_distingue = ta.distancia(t[modo][tono], t[modo][fondo])
            if (tema_id, modo, capa) in ta.TENUES:
                assert se_distingue < ta.SE_VE, (
                    f"{tema_id}, {modo}, {capa} ya se ve: sobra en TENUES"
                )
                assert se_distingue >= ta.TENUE_MINIMO, "tenue, pero se distingue"
            else:
                assert se_distingue >= ta.SE_VE, (tema_id, modo, capa, se_distingue)


def test_las_capas_tenues_dicen_por_que():
    for (tema_id, modo, capa), porque in ta.TENUES.items():
        assert tema_id in ta.ANIMADOS and modo in ("claro", "oscuro"), tema_id
        assert capa in ("ambiente", "firma") and len(porque) > 30, porque


def test_p292_los_rotulos_del_color_del_tema_llevan_su_fondo():
    """P-292, Yesid, 07-12-2026: «sí, aplica la propuesta de P-292». El fondo que se mueve
    ya no cuenta la letra del color del tema, porque esa letra va en su caja. Las dos que
    se encontraron sobre el fondo de la página llevan desde ese día el fondo de la página
    como fondo propio: la fila de pestañas de la Bandeja y el mes de «Resumen del mes». La
    prueba del navegador mira que ninguna otra quede encima del dibujo."""
    v2 = (RAIZ / "static" / "v2" / "v2.css").read_text(encoding="utf-8")
    pestanas = re.search(r"^\.bj-pestanas \{([^}]*)\}", v2, re.M)
    assert pestanas and "background: var(--bg);" in pestanas.group(1)
    clasica = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
    mes = re.search(r'<span id="rm-mes" style="([^"]*)"', clasica)
    assert mes and "color:var(--c-teal2)" in mes.group(1)
    assert "background:var(--bg)" in mes.group(1)
    # Y en claro ya no queda ninguna capa tenue: las siete que lo eran se ven.
    assert not [clave for clave in ta.TENUES if clave[1] == "claro"]
    for tema_id in ("grafito", "pino", "cielo", "cafe", "arena", "pizarra", "acero"):
        t = ta.tonos(DE_COLOR[tema_id])["claro"]
        assert ta.distancia(t["vivo"], t["fondo"]) >= ta.SE_VE, tema_id


def test_los_temas_grises_se_quedan_grises():
    """El tono de las capas no se satura más que una vez y media el acento del tema."""
    assert ta.saturacion_maxima(8) == 30 and ta.saturacion_maxima(60) == 95
    assert ta.saturacion_maxima(45) == 72
    import colorsys

    for tema_id in HECHOS:
        tope = ta.saturacion_maxima(next(f for f in tc.TEMAS if f[0] == tema_id)[3])
        t = ta.tonos(DE_COLOR[tema_id])
        for modo in ("claro", "oscuro"):
            for capa in ("vivo", "firma"):
                color = t[modo][capa].lstrip("#")
                r, g, b = (int(color[i : i + 2], 16) / 255 for i in (0, 2, 4))
                _h, _l, s = colorsys.rgb_to_hls(r, g, b)
                assert s * 100 <= tope + 3, (tema_id, modo, capa, s)


def test_la_cuenta_escoge_el_tono_que_mas_se_ve_sin_dejar_de_leerse():
    fondo = "#f7f8fb"
    letras = [("#121b2b", 7.0), ("#454e5e", 4.5)]
    tono = ta.el_mas_visible(218, fondo, letras)
    assert ta.se_lee(tono, letras) and ta.distancia(tono, fondo) > 20
    # Con una letra más clara encima, el tono tiene que quedarse más cerca del fondo.
    justo = ta.el_mas_visible(218, fondo, [*letras, ("#6b7280", 4.5)])
    assert ta.distancia(justo, fondo) < ta.distancia(tono, fondo)
    # Y si ninguno sirve, devuelve el fondo: no inventa un tono que no se lee. Contra un
    # gris medio no hay color que dé 12 a 1 (el negro da 5,3 y el blanco 4).
    assert ta.el_mas_visible(218, fondo, [("#808080", 12.0)]) == fondo


def test_la_distancia_entre_colores():
    assert ta.distancia("#ffffff", "#ffffff") == 0
    assert 99 < ta.distancia("#000000", "#ffffff") < 101
    assert ta.mezcla("#ffffff", "#000000", 0.5) == "#808080"


# ── i) y j) Sin internet y sin imágenes ─────────────────────────────────────


def test_no_baja_nada_de_internet_ni_trae_imagenes():
    for nombre, texto in (("css", CSS), ("js", JS)):
        for prohibido in ("http://", "https://", "@import", "url(", "data:", "<image", "src="):
            assert prohibido not in texto, f"{prohibido} en el {nombre}"


# ── k) El peso ──────────────────────────────────────────────────────────────


def test_los_dos_archivos_caben_en_30_kb_con_los_que_faltan():
    peso = len(CSS.encode("utf-8")) + len(JS.encode("utf-8"))
    assert ta.PESO_MAXIMO == 30_000 and peso <= ta.PESO_MAXIMO
    # No son 30 KB por tema: con lo que queda tienen que caber los que faltan.
    assert ta.queda_por_tema() == (ta.PESO_MAXIMO - peso) // max(len(ta.POR_HACER), 1)
    if ta.POR_HACER:
        assert ta.queda_por_tema() >= ta.PISO_POR_TEMA


# ── m) Claro y oscuro ───────────────────────────────────────────────────────


@pytest.mark.parametrize("tema_id", HECHOS)
def test_cada_tema_tiene_sus_tonos_en_claro_y_en_oscuro(tema_id):
    t = ta.tonos(DE_COLOR[tema_id])
    raiz = f'html[data-tema="{tema_id}"]'
    assert (
        f"{raiz}{{--ta-vivo:{t['claro']['vivo']};--ta-firma:{t['claro']['firma']};"
        f"--ta-vivo-oscuro:{t['oscuro']['vivo']};--ta-firma-oscura:{t['oscuro']['firma']}}}" in CSS
    )
    # Con la página en oscuro, cada capa toma el tono oscuro del tema.
    assert "body.dark .ta-ambiente{color:var(--ta-vivo-oscuro,transparent)}" in CSS
    assert "body.dark .ta-firma{color:var(--ta-firma-oscura,transparent)}" in CSS
    assert t["claro"]["vivo"] != t["oscuro"]["vivo"] and t["claro"]["firma"] != t["oscuro"]["firma"]


# ── n) Quieto, suave y festivo ──────────────────────────────────────────────


def _de_la_firma(tema_id: str) -> set[str]:
    """Las piezas que solo van en la firma (la barra de arriba)."""
    animado = ta.ANIMADOS[tema_id]

    def clases(dibujo: str) -> set[str]:
        return {n for c in re.findall(r'class="([^"]+)"', dibujo) for n in c.split()}

    return clases(animado.firma) - clases(animado.ambiente)


def _capas_en_movimiento(modo: str, tema_id: str) -> list[str]:
    """Las capas de un tema que se mueven en ese modo, leyendo la hoja."""
    quietas = set()
    for regla in re.findall(r"([^{}]+)\{animation:none!important\}", CSS):
        for selector in regla.split(","):
            m = re.fullmatch(
                r"html\[data-movimiento=(\w+)\] \.(ta-ambiente|ta-firma) \*", selector.strip()
            )
            if m and m.group(1) == modo:
                quietas.add(m.group(2))
    se_mueven = [c for c in ("ta-ambiente", "ta-firma") if c not in quietas]
    if f'html[data-tema="{tema_id}"][data-movimiento={modo}] ' in MICROS:
        se_mueven.append("micro")
    return se_mueven


@pytest.mark.parametrize("tema_id", HECHOS)
def test_el_control_cambia_las_capas_en_movimiento(tema_id):
    """Quieto: ninguna. Suave: una, a media velocidad. Festivo: todas."""
    assert _capas_en_movimiento("quieto", tema_id) == []
    assert _capas_en_movimiento("suave", tema_id) == ["ta-ambiente"]
    assert _capas_en_movimiento("festivo", tema_id) == ["ta-ambiente", "ta-firma", "micro"]
    # A media velocidad: cada vuelta dura el doble.
    assert "html{--ta-paso:1}" in CSS and "html[data-movimiento=suave]{--ta-paso:2}" in CSS
    # Cada animación del ambiente va al paso del modo: ninguna con su vuelta fija.
    del_tema = _del_tema(tema_id)
    animaciones = re.findall(r"animation:([^;}]+)", del_tema)
    assert animaciones
    for animacion in animaciones:
        if "animation-delay" in animacion:
            continue
        nombre = animacion.split()[0]
        pieza = re.search(r"\.(ta-[\w-]+)\{[^}]*animation:" + re.escape(animacion), del_tema)
        if pieza and pieza.group(1) in _de_la_firma(tema_id):
            continue  # la firma solo se mueve en festivo: va a su paso
        assert "*var(--ta-paso))" in animacion, f"{nombre} no va al paso del modo"


def test_en_turquesa_los_anillos_salen_detras_de_la_gota_en_los_dos_pasos():
    """La gota y sus anillos tienen la misma vuelta: el retraso de cada anillo va al paso
    del modo, o en «Suave» saldrían antes de que caiga la gota."""
    del_tema = _del_tema("turquesa")
    for anillo in ("ta-onda-segunda", "ta-onda-tercera"):
        regla = re.search(rf"\.{anillo}\{{([^}}]*)\}}", del_tema).group(1)
        assert re.search(r"animation-delay:calc\(-[\d.]+s\*var\(--ta-paso\)\)", regla), anillo
    assert "ta-gotear calc(8s*var(--ta-paso))" in del_tema
    assert "ta-ondear calc(8s*var(--ta-paso))" in del_tema


def test_los_modos_el_de_entrada_y_donde_se_guarda():
    assert ta.MODOS == ("quieto", "suave", "festivo") and ta.MODO_DE_ENTRADA == "suave"
    assert ta.CLAVE == "hus_movimiento" and "var CLAVE = 'hus_movimiento';" in JS
    assert 'var MODOS = ["quieto", "suave", "festivo"];' in JS and "var DE_ENTRADA = 'suave';" in JS
    assert "raiz.setAttribute('data-movimiento'" in JS


def test_el_control_va_en_mi_cuenta_debajo_de_los_temas():
    index = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
    assert 'id="selector-tema-color"' in index
    assert "document.getElementById('selector-tema-color')" in JS
    assert "temas.parentNode.insertBefore(caja, temas.nextSibling)" in JS
    assert "caja.setAttribute('role', 'group')" in JS and "aria-pressed" in JS


def test_quieto_no_es_la_pausa_y_la_ayuda_lo_dice():
    assert "Quieto no es la pausa" in ta.AYUDA
    assert ta.AYUDA in JS.replace("\\u00ab", "«")


# ── F13: el botón «Pausar el movimiento» y la página de prueba ──────────────


def test_el_boton_de_la_pausa_va_en_la_cabecera():
    """Junto al de claro y oscuro (o al comienzo de la derecha), con su nombre dicho."""
    assert "b.className = 'hdr-btn hdr-icono ta-pausa';" in JS
    assert "sitio.insertBefore(b, document.getElementById('v2-oscuro') || sitio.firstChild)" in JS
    assert "b.title = (enPausa ? 'Seguir' : 'Pausar') + ' el movimiento';" in JS
    assert "b.setAttribute('aria-label', b.title);" in JS
    assert "b.setAttribute('aria-pressed', enPausa);" in JS
    # Al cambiar de tema se quita con las capas, para no quedar repetido.
    assert "document.querySelectorAll('.ta-ambiente, .ta-firma, .ta-pausa')" in JS


def test_la_pausa_dura_hasta_volver_a_oprimirlo_y_no_se_guarda():
    """La pausa no se guarda en el navegador: dura hasta volver a oprimir o cerrar."""
    assert "var enPausa = false;" in JS and "enPausa = !enPausa;" in JS
    # El manejador va donde se crea el botón: así lo ve el censo de botones.
    assert "b.addEventListener('click', function () {" in JS
    assert "if (document.hidden || enPausa) raiz.setAttribute('data-ta-en-pausa', '');" in JS
    assert "localStorage.setItem(CLAVE, valido)" in JS  # lo que sí se guarda es el modo
    assert JS.count("localStorage.setItem(") == 1


def test_el_boton_de_la_pausa_no_sale_donde_nada_se_mueve():
    assert ".ta-pausa{display:none}}" in CSS  # con «menos movimiento»
    assert "@media print{.ta-ambiente,.ta-firma,.ta-pausa{display:none!important}}" in CSS
    assert "html.embebida .ta-pausa,html[data-movimiento=quieto] .ta-pausa{display:none}" in CSS


PRUEBA = (RAIZ / "static" / "temas-animados.html").read_text(encoding="utf-8")


def test_la_pagina_de_prueba_usa_lo_mismo_que_el_motor():
    """Las mismas hojas y el mismo JavaScript que el motor: lo que se ve ahí es lo que se
    ve en la página nueva. Con la barra de arriba como la de la página nueva."""
    for archivo in ("/static/v2/v2.css", "/static/temas-color.css", "/static/temas-animados.css",
                    "/static/temas-color.js", "/static/temas-animados.js"):  # fmt: skip
        assert archivo in PRUEBA, archivo
    assert '<meta name="robots" content="noindex"/>' in PRUEBA
    for pieza in ('<div id="app">', "<header>", 'class="hdr-right"', 'id="v2-oscuro"',
                  'id="selector-tema-color"'):  # fmt: skip
        assert pieza in PRUEBA, pieza
    assert "fetch(" not in PRUEBA and "/api/" not in PRUEBA, "no pide datos al servidor"
    # Como todas las páginas del motor, se recarga sola con una versión nueva (MP-14).
    assert '<script src="/static/version-nueva.js"></script>' in PRUEBA


def test_la_pagina_de_prueba_no_la_enlaza_nadie():
    """Es solo para el equipo: no está en el menú ni la enlaza ninguna pantalla."""
    enlazan = [
        str(ruta.relative_to(RAIZ))
        for patron in ("static/**/*.html", "static/**/*.js", "app/**/*.py")
        for ruta in RAIZ.glob(patron)
        if ruta.name != "temas-animados.html"
        and "temas-animados.html" in ruta.read_text(encoding="utf-8", errors="ignore")
    ]
    assert enlazan == []


# ── El presupuesto del plan ─────────────────────────────────────────────────


@pytest.mark.parametrize("tema_id", HECHOS)
def test_el_presupuesto_de_cada_tema(tema_id):
    """≤ 3 tipos de animación, cada vuelta de 4 s o más y ≤ 24 piezas animadas."""
    animado = ta.ANIMADOS[tema_id]
    tipos = re.findall(r"@keyframes ([\w-]+)", animado.css)
    assert 1 <= len(tipos) <= 3, tipos
    vueltas = [
        float(s) for s in re.findall(r"animation:[\w-]+ (?:calc\()?(\d+(?:\.\d+)?)s", animado.css)
    ]
    assert vueltas and min(vueltas) >= 4, vueltas
    animadas = {
        nombre
        for selectores, cuerpo in re.findall(r"([^{}]+)\{([^{}]*)\}", animado.css)
        if "animation:" in cuerpo
        for nombre in re.findall(r"\.(ta-[\w-]+)(?=[,\s]*$|,)", selectores.strip())
    }
    piezas = [
        clases
        for clases in re.findall(r'class="([^"]+)"', animado.ambiente + animado.firma)
        if set(clases.split()) & animadas
    ]
    assert 1 <= len(piezas) <= 24, len(piezas)


# ── En el navegador, contra el motor de prueba ──────────────────────────────


@pytest.fixture(scope="module")
def motor(tmp_path_factory):
    yield from arrancar_el_motor_de_la_bandeja(tmp_path_factory)


_GUION = r"""
const { chromium } = require('playwright');
const fs = require('fs');
const BASE = process.argv[2];
const clave = fs.readFileSync(process.argv[3], 'utf8').trim();
const salida = { errores: [] };
(async () => {
  let nav;
  try { nav = await chromium.launch(); } catch (e) { console.log(JSON.stringify({ sin: 'chromium' })); return; }
  try {
    const r = await fetch(BASE + '/token', { method: 'POST', body: new URLSearchParams({ username: 'gestor@prueba.local', password: clave }) });
    const s = await r.json();
    const ctx = await nav.newContext({ viewport: { width: 1366, height: 800 } });
    const page = await ctx.newPage();
    page.on('pageerror', (e) => salida.errores.push(String(e.message)));
    await page.goto(BASE + '/?festivo=off');
    await page.evaluate(([t, nombre, rol]) => {
      localStorage.setItem('hus_token', t); localStorage.setItem('hus_user', nombre); localStorage.setItem('hus_rol', rol);
      localStorage.setItem('hus_onboarding_visto', '1'); localStorage.setItem('hus_tema_color', 'azul-noche');
      localStorage.removeItem('hus_movimiento');
    }, [s.access_token, s.nombre, s.rol]);
    const medir = () => page.evaluate(() => {
      const corriendo = document.getAnimations().filter((a) => a.playState === 'running' && a.effect && a.effect.target && a.effect.target.closest('.ta-ambiente, .ta-firma'));
      const en = (sel) => corriendo.filter((a) => a.effect.target.closest(sel)).length;
      const capa = (sel) => { const x = document.querySelector(sel); if (!x) return null; const cs = getComputedStyle(x); return { oculta: x.getAttribute('aria-hidden'), clics: cs.pointerEvents, posicion: cs.position, z: cs.zIndex, color: cs.color, padre: x.parentElement.tagName }; };
      return { movimiento: document.documentElement.getAttribute('data-movimiento'), ambiente: en('.ta-ambiente'), firma: en('.ta-firma'), capas: { ambiente: capa('.ta-ambiente'), firma: capa('.ta-firma') } };
    });
    // 1. La página nueva, sin nada escogido: suave.
    await page.goto(BASE + '/?festivo=off&p=2#/inicio');
    await page.waitForFunction(() => window.TemasAnimados && document.querySelector('.ta-ambiente'), null, { timeout: 30000 });
    await page.waitForTimeout(600);
    salida.de_entrada = await medir();
    // 2. Los tres modos, con lo que queda guardado.
    for (const modo of ['quieto', 'suave', 'festivo']) {
      await page.evaluate((m) => window.TemasAnimados.poner(m), modo);
      await page.waitForTimeout(400);
      salida[modo] = await medir();
      salida[modo].guardado = await page.evaluate(() => localStorage.getItem('hus_movimiento'));
    }
    // 2b. Cada tema hecho, en festivo: lo que se mueve en cada capa, y su color en claro y
    // en oscuro.
    salida.cada_tema = {};
    for (const tema of await page.evaluate(() => window.TemasAnimados.temas)) {
      salida.cada_tema[tema] = await page.evaluate(async (t) => {
        window.TemasColor.poner(t);
        await new Promise((listo) => setTimeout(listo, 300));
        const corriendo = document.getAnimations().filter((a) => a.playState === 'running' && a.effect && a.effect.target && a.effect.target.closest('.ta-ambiente, .ta-firma'));
        const color = (sel) => getComputedStyle(document.querySelector(sel)).color;
        const claro = [color('.ta-ambiente'), color('.ta-firma')];
        document.body.classList.add('dark');
        const oscuro = [color('.ta-ambiente'), color('.ta-firma')];
        document.body.classList.remove('dark');
        return { ambiente: corriendo.filter((a) => a.effect.target.closest('.ta-ambiente')).length, firma: corriendo.filter((a) => a.effect.target.closest('.ta-firma')).length, claro, oscuro };
      }, tema);
    }
    await page.evaluate(() => window.TemasColor.poner('azul-noche'));
    // 2c. El botón de la pausa: dónde está, qué dice y qué hace.
    salida.pausa = await page.evaluate(async () => {
      const espera = () => new Promise((listo) => setTimeout(listo, 250));
      const corriendo = () => document.getAnimations().filter((a) => a.playState === 'running' && a.effect && a.effect.target && a.effect.target.closest('.ta-ambiente, .ta-firma')).length;
      const b = document.querySelector('.ta-pausa');
      if (!b) return null;
      const antes = { junto_a: b.nextElementSibling && b.nextElementSibling.id, en: b.parentElement.className, nombre: b.getAttribute('aria-label'), oprimido: b.getAttribute('aria-pressed'), corriendo: corriendo(), cuantos: document.querySelectorAll('.ta-pausa').length };
      b.click();
      await espera();
      const pausado = { nombre: b.getAttribute('aria-label'), oprimido: b.getAttribute('aria-pressed'), atributo: document.documentElement.hasAttribute('data-ta-en-pausa'), corriendo: corriendo() };
      b.click();
      await espera();
      const sigue = { atributo: document.documentElement.hasAttribute('data-ta-en-pausa'), corriendo: corriendo() };
      window.TemasAnimados.poner('quieto');
      await espera();
      const en_quieto = getComputedStyle(b).display;
      window.TemasAnimados.poner('festivo');
      return { antes, pausado, sigue, en_quieto, guardado: localStorage.getItem('hus_movimiento') };
    });
    // 3. Con «menos movimiento» del sistema, nada se mueve aunque esté en festivo.
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await page.waitForTimeout(300);
    salida.menos_movimiento = await medir();
    await page.emulateMedia({ reducedMotion: 'no-preference' });
    // 4. Al imprimir no sale ninguna capa.
    await page.emulateMedia({ media: 'print' });
    salida.al_imprimir = await page.evaluate(() => [...document.querySelectorAll('.ta-ambiente, .ta-firma')].map((x) => getComputedStyle(x).display));
    await page.emulateMedia({ media: 'screen' });
    // 5. Otro tema quita las capas de este; el de siempre no trae ninguna.
    salida.con_otro_tema = await page.evaluate(() => { window.TemasColor.poner('alto-contraste'); return document.querySelectorAll('.ta-ambiente, .ta-firma').length; });
    salida.con_el_de_siempre = await page.evaluate(() => { window.TemasColor.poner(''); return document.querySelectorAll('.ta-ambiente, .ta-firma').length; });
    salida.de_vuelta = await page.evaluate(() => { window.TemasColor.poner('azul-noche'); return document.querySelectorAll('.ta-ambiente, .ta-firma').length; });
    // 6. Con el disfraz de temporada, la cabecera es del disfraz.
    await page.goto(BASE + '/?festivo=navidad&p=3#/inicio');
    await page.waitForFunction(() => window.TemasAnimados && document.querySelector('.ta-ambiente'), null, { timeout: 30000 });
    await page.waitForTimeout(800);
    salida.con_navidad = await page.evaluate(() => ({ skin: document.documentElement.getAttribute('data-skin'), firma: getComputedStyle(document.querySelector('.ta-firma')).display, ambiente: getComputedStyle(document.querySelector('.ta-ambiente')).display }));
    // 7. La página de siempre: el papel y el control de «Mi cuenta».
    await page.goto(BASE + '/clasica?embebida=1&festivo=off');
    await page.waitForFunction(() => typeof pintarTemasColor === 'function' && window.TemasAnimados, null, { timeout: 30000 });
    await page.waitForTimeout(800);
    const fondo = () => page.evaluate(() => { const a = document.querySelector('.ta-ambiente'); const activo = document.querySelector('.panel.active'); return { panel: activo && activo.id, ambiente: a ? getComputedStyle(a).display : 'no está' }; });
    salida.en_analizar = await fondo();
    salida.papel = await page.evaluate(() => document.querySelectorAll('#p-analizar .result-area .ta-ambiente, #p-analizar .result-area .ta-firma, #f-factura-conceptos .ta-ambiente').length);
    await page.evaluate(() => tab(null, 'mi-cuenta'));
    await page.waitForTimeout(500);
    salida.en_mi_cuenta = await fondo();
    salida.control = await page.evaluate(() => {
      const caja = document.getElementById('selector-movimiento');
      if (!caja) return null;
      const leer = () => [...document.querySelectorAll('#selector-movimiento .ta-modo')].map((b) => [b.textContent.trim(), b.getAttribute('aria-pressed')]);
      const antes = leer();
      caja.querySelector('[data-modo="quieto"]').click();
      return { debajo_de: caja.previousElementSibling && caja.previousElementSibling.id, rol: caja.getAttribute('role'), antes, despues: leer(), guardado: localStorage.getItem('hus_movimiento'), movimiento: document.documentElement.getAttribute('data-movimiento'), ayuda: caja.querySelector('.ta-ayuda').textContent };
    });
    // 8. La página de prueba del equipo: abre sin errores, con sus capas y la pausa.
    await page.evaluate(() => { localStorage.setItem('hus_tema_color', 'orquidea'); localStorage.setItem('hus_movimiento', 'festivo'); });
    const errores_antes = salida.errores.length;
    await page.goto(BASE + '/static/temas-animados.html');
    await page.waitForFunction(() => window.TemasAnimados && document.querySelector('.ta-ambiente'), null, { timeout: 30000 });
    await page.waitForTimeout(400);
    salida.pagina_de_prueba = await page.evaluate(() => ({ tema: document.documentElement.getAttribute('data-tema'), capas: document.querySelectorAll('.ta-ambiente, .ta-firma').length, pausa: !!document.querySelector('.ta-pausa'), temas: document.querySelectorAll('#selector-tema-color .tp-tema').length, control: !!document.getElementById('selector-movimiento') }));
    salida.pagina_de_prueba.errores = salida.errores.length - errores_antes;
    // 9. P-292: ningún texto con el color del tema queda sobre el fondo que se mueve, sin
    // una caja debajo. En claro y en oscuro, con Rosa, en Inicio, en la Bandeja y en
    // «Resumen del mes» (en esas dos estaban los dos que se encontraron).
    const sobre_el_fondo = () => page.evaluate(async () => {
      window.TemasColor.poner('rosa');
      const visto = {};
      for (const oscuro of [false, true]) {
        document.body.classList.toggle('dark', oscuro);
        await new Promise((listo) => setTimeout(listo, 200));
        const prueba = document.createElement('span');
        document.body.appendChild(prueba);
        const del_tema = ['--st-azul', '--st-azul-boton', '--st-azul-vivo'].map((v) => { prueba.style.color = 'var(' + v + ')'; return getComputedStyle(prueba).color; });
        prueba.remove();
        const transparente = (c) => c === 'transparent' || /rgba\(\s*\d+,\s*\d+,\s*\d+,\s*0\s*\)/.test(c);
        const cabecera = document.querySelector('#app > header');
        const caminar = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
        const encima = [];
        let con_el_color = 0, n;
        while ((n = caminar.nextNode())) {
          const el = n.parentElement;
          if (!n.nodeValue.trim() || !el || !el.getClientRects().length) continue;
          const cs = getComputedStyle(el);
          if (cs.visibility === 'hidden' || parseFloat(cs.opacity) === 0 || !del_tema.includes(cs.color)) continue;
          if (cabecera && cabecera.contains(el)) continue;
          con_el_color += 1;
          let a = el, con_caja = false;
          for (; a && a !== document.body; a = a.parentElement) {
            const fa = getComputedStyle(a);
            if (!transparente(fa.backgroundColor) || fa.backgroundImage !== 'none') { con_caja = true; break; }
          }
          if (!con_caja) encima.push(n.nodeValue.trim().slice(0, 40));
        }
        const amb = document.querySelector('.ta-ambiente');
        visto[oscuro ? 'oscuro' : 'claro'] = { con_el_color, encima, dibujo: !!amb && getComputedStyle(amb).display !== 'none' };
      }
      document.body.classList.remove('dark');
      return visto;
    });
    salida.p292 = {};
    for (const ruta of ['inicio', 'bandeja']) {
      await page.goto(BASE + '/?festivo=off&p=9' + ruta + '#/' + ruta);
      await page.waitForFunction(() => window.TemasAnimados && document.querySelector('.ta-ambiente'), null, { timeout: 30000 });
      if (ruta === 'bandeja') await page.waitForSelector('.bj-pestanas .bj-pestana', { timeout: 30000 });
      await page.waitForTimeout(800);
      salida.p292[ruta] = await sobre_el_fondo();
    }
    await page.goto(BASE + '/clasica?embebida=1&festivo=off&p=9');
    await page.waitForFunction(() => typeof tab === 'function' && window.TemasAnimados, null, { timeout: 30000 });
    await page.evaluate(() => tab(null, 'resumen-mes'));
    await page.waitForFunction(() => (document.getElementById('rm-mes') || {}).textContent, null, { timeout: 30000 });
    await page.waitForTimeout(400);
    salida.p292['resumen-mes'] = await sobre_el_fondo();
  } catch (e) {
    salida.fallo = String((e && e.stack) || e);
  } finally {
    await nav.close().catch(() => {});
  }
  console.log(JSON.stringify(salida));
})();
"""


@pytest.fixture(scope="module")
@una_vez_por_corrida
def salida(motor):
    return _guion_en_el_navegador(motor, _GUION, "temas_animados.js")


def test_la_pagina_no_da_errores(salida):
    assert salida["errores"] == [], salida["errores"]


def test_en_el_navegador_las_capas_estan_donde_van(salida):
    capas = salida["festivo"]["capas"]
    t = ta.tonos(DE_COLOR["azul-noche"])["claro"]

    def rgb(color: str) -> str:
        color = color.lstrip("#")
        return "rgb(%d, %d, %d)" % tuple(int(color[i : i + 2], 16) for i in (0, 2, 4))

    assert capas["ambiente"] == {
        "oculta": "true", "clics": "none", "posicion": "fixed", "z": "-1",
        "color": rgb(t["vivo"]), "padre": "BODY",
    }  # fmt: skip
    assert capas["firma"] == {
        "oculta": "true", "clics": "none", "posicion": "absolute", "z": "-1",
        "color": rgb(t["firma"]), "padre": "HEADER",
    }  # fmt: skip


def _rgb(color: str) -> str:
    color = color.lstrip("#")
    return "rgb(%d, %d, %d)" % tuple(int(color[i : i + 2], 16) for i in (0, 2, 4))


def test_en_el_navegador_cada_tema_se_mueve_y_se_pinta(salida):
    """Cada tema hecho, en festivo: se mueven sus dos capas, sin pasar de 24 piezas, y cada
    capa lleva el tono del tema, en claro y en oscuro (un solo renglón de tonos por tema)."""
    assert sorted(salida["cada_tema"]) == HECHOS
    for tema_id, visto in salida["cada_tema"].items():
        t = ta.tonos(DE_COLOR[tema_id])
        assert visto["ambiente"] > 0 and visto["firma"] > 0, tema_id
        assert visto["ambiente"] + visto["firma"] <= 24, tema_id
        assert visto["claro"] == [_rgb(t["claro"]["vivo"]), _rgb(t["claro"]["firma"])], tema_id
        assert visto["oscuro"] == [_rgb(t["oscuro"]["vivo"]), _rgb(t["oscuro"]["firma"])], tema_id


def test_en_el_navegador_sin_escoger_queda_en_suave(salida):
    assert salida["de_entrada"]["movimiento"] == "suave"
    assert salida["de_entrada"]["ambiente"] > 0 and salida["de_entrada"]["firma"] == 0


def test_en_el_navegador_el_control_cuenta_las_capas(salida):
    assert (salida["quieto"]["ambiente"], salida["quieto"]["firma"]) == (0, 0)
    assert salida["suave"]["ambiente"] > 0 and salida["suave"]["firma"] == 0
    assert salida["festivo"]["ambiente"] > 0 and salida["festivo"]["firma"] > 0
    assert salida["festivo"]["ambiente"] + salida["festivo"]["firma"] <= 24
    for modo in ("quieto", "suave", "festivo"):
        assert salida[modo]["movimiento"] == salida[modo]["guardado"] == modo


def test_en_el_navegador_menos_movimiento_lo_apaga(salida):
    quieto = salida["menos_movimiento"]
    assert quieto["movimiento"] == "festivo", "sigue en festivo: lo apaga el sistema"
    assert (quieto["ambiente"], quieto["firma"]) == (0, 0)


def test_en_el_navegador_al_imprimir_no_sale(salida):
    assert salida["al_imprimir"] == ["none", "none"]


def test_en_el_navegador_las_capas_son_del_tema_puesto(salida):
    assert salida["con_otro_tema"] == 0, "el de alto contraste no se anima"
    assert salida["con_el_de_siempre"] == 0
    assert salida["de_vuelta"] == 2


def test_en_el_navegador_el_disfraz_se_pone_encima(salida):
    assert salida["con_navidad"] == {"skin": "navidad", "firma": "none", "ambiente": "block"}


def test_en_el_navegador_el_papel_no_se_mueve(salida):
    assert salida["en_analizar"] == {"panel": "p-analizar", "ambiente": "none"}
    assert salida["en_mi_cuenta"] == {"panel": "p-mi-cuenta", "ambiente": "block"}
    assert salida["papel"] == 0


def test_en_el_navegador_el_boton_de_la_pausa(salida):
    """Junto al de claro y oscuro; al oprimirlo se para todo y dice «Seguir»; al volver a
    oprimirlo sigue. En «Quieto» no sale, y la pausa no cambia el modo guardado."""
    pausa = salida["pausa"]
    assert pausa is not None, "no está el botón"
    assert pausa["antes"] == {
        "junto_a": "v2-oscuro", "en": "hdr-right", "nombre": "Pausar el movimiento",
        "oprimido": "false", "corriendo": pausa["antes"]["corriendo"], "cuantos": 1,
    }  # fmt: skip
    assert pausa["antes"]["corriendo"] > 0
    assert pausa["pausado"] == {
        "nombre": "Seguir el movimiento", "oprimido": "true", "atributo": True, "corriendo": 0,
    }  # fmt: skip
    assert pausa["sigue"]["atributo"] is False and pausa["sigue"]["corriendo"] > 0
    assert pausa["en_quieto"] == "none"
    assert pausa["guardado"] == "festivo"


def test_en_el_navegador_la_pagina_de_prueba(salida):
    prueba = salida["pagina_de_prueba"]
    assert prueba == {
        "tema": "orquidea", "capas": 2, "pausa": True, "control": True, "errores": 0,
        "temas": len(tc.TEMAS) + 2,  # los 16, el de alto contraste y «El de siempre»
    }  # fmt: skip


def test_en_el_navegador_ningun_rotulo_del_tema_queda_sobre_el_dibujo(salida):
    """P-292: el fondo que se mueve no cuenta la letra del color del tema, así que ningún
    texto de ese color puede quedar sobre el fondo de la página sin una caja debajo. En la
    Bandeja (la pestaña escogida) y en «Resumen del mes» (el mes) sí hay letra de ese
    color: la prueba mira que la vio y que va en su caja."""
    visto = salida["p292"]
    assert sorted(visto) == ["bandeja", "inicio", "resumen-mes"]
    for pantalla, modos in visto.items():
        for modo in ("claro", "oscuro"):
            assert modos[modo]["dibujo"], (pantalla, modo, "sin el fondo que se mueve")
            assert modos[modo]["encima"] == [], (pantalla, modo, modos[modo]["encima"])
    for pantalla in ("bandeja", "resumen-mes"):
        assert visto[pantalla]["claro"]["con_el_color"] > 0, pantalla
        assert visto[pantalla]["oscuro"]["con_el_color"] > 0, pantalla


def test_en_el_navegador_el_control_de_mi_cuenta(salida):
    control = salida["control"]
    assert control["debajo_de"] == "selector-tema-color" and control["rol"] == "group"
    assert control["antes"] == [["Quieto", "false"], ["Suave", "false"], ["Festivo", "true"]]
    assert control["despues"] == [["Quieto", "true"], ["Suave", "false"], ["Festivo", "false"]]
    assert control["guardado"] == control["movimiento"] == "quieto"
    assert control["ayuda"] == ta.AYUDA
