"""El tema de Navidad se pone solo el 1 de noviembre, se nota y no toca el papel (27-10-2026).

Yesid, el 27-10-2026, después de pedir el de Halloween: «y cuando se acabe el
mes automáticamente se coloque un tema bien navideño». Está anotado en
docs/DECISIONES_DEL_AUDITOR.md, MP-12: la Navidad va del 1 de noviembre al 25
de diciembre (antes, del 18 al 25), con el mismo cambio completo de Halloween.
Del 26 de diciembre al 2 de enero sigue Año Nuevo, sin disfraz, como estaba.

El disfraz vive en `static/tema-navidad.css` y se activa con
`<html data-skin="navidad">`, con la misma maquinaria de Halloween
(`aplicarTemaFestivo`, `_ponerDisfraz`, «Quitar tema», la lluvia con dibujos):
cabecera y menú de noche de pino, una guirnalda de luces que titilan en el
borde de abajo de la cabecera, una estrella con copos que caen, ramas de pino
en las esquinas, la página crema con copos, estrellitas y bastones, botones
rojos y verdes, un muñeco de nieve en lo vacío y la entrada con un paisaje
navideño.

Esta prueba cuida lo mismo que `test_el_tema_de_halloween_se_nota.py` (y usa
sus herramientas para leer la hoja y correr el JavaScript):

- La hoja existe, está enlazada y todas sus reglas cuelgan del disfraz y de
  `@media screen` (al imprimir no sale nada). No baja nada de internet.
- Con menos movimiento nada se mueve, y lo que se mueve solo usa transform y
  opacity.
- Los adornos no reciben clics ni los lee el lector de pantalla, y no quedan
  encima de ningún botón ni letra, en anchos de 390 a 1920 px.
- EL PAPEL NO SE DISFRAZA (regla del 06-10), en el código y en Chromium.
- La fecha: el 31 de octubre sale Halloween, el 1 de noviembre y el 25 de
  diciembre la Navidad, el 26 de diciembre Año Nuevo (sin disfraz).
- «Quitar tema» la quita toda la temporada, y vuelve sola al año siguiente.
- Toda letra del disfraz se lee: 4,5 a 1 o más (también la del aviso de
  arriba, que en los demás temas tiene contraste bajo).
"""

from __future__ import annotations

import json
import os
import re
import subprocess

import pytest
from test_el_tema_de_halloween_se_nota import (
    _NAVEGADOR,
    DS,
    HTML,
    PAPEL,
    STATIC,
    _bloques,
    _color,
    _contraste,
    _correr,
    _declaraciones,
    _funcion,
    _luz,
    _mezcla,
    _modulos_de_node,
    _normal,
    _root,
    _sin_comentarios,
    _sin_not,
)
from test_el_tema_de_halloween_se_nota import (
    _regla as _regla_de_la_hoja,
)
from test_el_tema_de_halloween_se_nota import (
    _reglas as _reglas_de_la_hoja,
)

HOJA = STATIC / "tema-navidad.css"
DISFRAZ = 'html[data-skin="navidad"]'
NO_PAPEL = ":not(:where(#p-analizar .result-area *, #f-factura-conceptos *))"
# Los días que se prueban (mes de 0 a 11, como en JavaScript).
EN_NAVIDAD = (2026, 10, 15)


def _reglas() -> list[dict]:
    return _reglas_de_la_hoja(HOJA)


def _regla(*selectores: str) -> dict[str, str]:
    return _regla_de_la_hoja(*selectores, hoja=HOJA)


def _cuerpo(selector: str) -> str:
    return next(r["cuerpo"] for r in _reglas() if r.get("selectores") == [selector])


# ─── 1. La hoja existe, está enlazada y todo cuelga del disfraz ────────────


def test_la_hoja_existe_y_va_despues_de_las_otras():
    assert HOJA.exists(), "falta static/tema-navidad.css"
    cabeza = HTML[: HTML.index("</head>")]
    enlace = '<link rel="stylesheet" href="/static/tema-navidad.css">'
    assert enlace in cabeza
    for otra in ("sinac-ds.css", "healthtech.css", "sinac-analizar-pro.css"):
        assert cabeza.index(f'href="/static/{otra}"') < cabeza.index(enlace), otra


def test_todo_va_en_media_screen_y_bajo_el_disfraz():
    css = _sin_comentarios(HOJA.read_text(encoding="utf-8"))
    assert [e for e, _ in _bloques(css)] == ["@media screen"], (
        "todo tiene que ir dentro de un solo @media screen: al imprimir no sale nada"
    )
    assert len([r for r in _reglas() if "selectores" in r]) > 40
    for r in _reglas():
        assert r["medios"][0] == "@media screen"
        if "keyframes" in r:
            assert r["keyframes"].startswith("nv-"), r["keyframes"]
            continue
        for s in r["selectores"]:
            assert s.startswith(DISFRAZ), f"esta regla no cuelga del disfraz: {s}"


def test_no_baja_nada_de_internet():
    """Los dibujos van dentro de la hoja: el motor no depende de internet."""
    css = _sin_comentarios(HOJA.read_text(encoding="utf-8"))
    dibujos = re.findall(r'url\("([^"]+)"\)', css)
    assert len(dibujos) >= 12
    for url in dibujos:
        assert url.startswith("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg'"), (
            url[:60]
        )
        assert "#" not in url, "un # suelto corta el dibujo: va como %23"
    resto = re.sub(r'url\("[^"]+"\)', "", css)
    assert "url(" not in resto and "@import" not in resto and "http" not in resto


def _fotogramas() -> dict[str, str]:
    """El cuerpo de cada @keyframes de la hoja."""
    css = _sin_comentarios(HOJA.read_text(encoding="utf-8"))
    (_, adentro), *_ = _bloques(css)
    salida: dict[str, str] = {}

    def recorrer(texto: str):
        for encabezado, cuerpo in _bloques(texto):
            if encabezado.startswith("@keyframes"):
                salida[encabezado.split()[1]] = cuerpo
            elif encabezado.startswith("@media"):
                recorrer(cuerpo)

    recorrer(adentro)
    return salida


def test_lo_que_se_mueve_solo_usa_transform_y_opacity():
    """Los copos, las luces, la esfera y el muñeco no le cuestan al computador."""
    fotogramas = _fotogramas()
    assert {"nv-nevar", "nv-titilar", "nv-mecer", "nv-flotar"} <= set(fotogramas)
    for nombre, cuerpo in fotogramas.items():
        propiedades = {p for _, paso in _bloques(cuerpo) for p in _declaraciones(paso)}
        assert propiedades and propiedades <= {"transform", "opacity"}, (nombre, propiedades)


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
    assert len(animadas) >= 5
    for s in animadas:
        # .dz-c2 … .dz-c5 solo cambian el ritmo de .dz-copo, que ya se apaga.
        if re.search(r"\.dz-c\d$", s) or s.endswith(".dz-luces-b"):
            continue
        assert _sin_not(s) in apagadas, f"esto se sigue moviendo con menos movimiento: {s}"
    # Y los copos no salen (quietos quedarían pegados arriba del cielo).
    assert any(
        r["decl"].get("display") == "none" and r["selectores"] == [f"{DISFRAZ} .dz-copo"]
        for r in quietas
    )


def _adornos_html() -> str:
    i = HTML.index("var _ADORNOS_DISFRAZ = {")
    bloque = HTML[i : HTML.index("\n};\n", i)]
    j = bloque.index("  navidad: ")
    return bloque[j:]


def test_los_adornos_no_reciben_clics_ni_los_lee_el_lector():
    """Los adornos son de mirar: los clics pasan y el lector de pantalla no los lee."""
    contenedor = _regla(f"{DISFRAZ} .disfraz-adornos")
    # La caja no ocupa lugar: sus piezas quedan como si fueran de la cabecera.
    assert contenedor["display"] == "contents"
    assert contenedor["pointer-events"] == "none"
    cuerpo = _funcion("_ponerDisfraz")
    assert "a.setAttribute('aria-hidden', 'true');" in cuerpo
    for pieza in (".dz-cielo", ".dz-copo", ".dz-luces", ".dz-rama"):
        assert _regla(f"{DISFRAZ} {pieza}")["pointer-events"] == "none", pieza
    assert _regla(f"{DISFRAZ} #app > header::after")["pointer-events"] == "none"
    for r in _reglas():
        for s in r.get("selectores", []):
            # Los dibujos que se ponen encima de algo (con position) tampoco.
            if s.endswith(("::before", "::after")) and r["decl"].get("content") == '""':
                if "position" in r["decl"]:
                    assert r["decl"].get("pointer-events") == "none", s
    # Cada pieza que dibuja la hoja la pone el JavaScript, y al revés.
    html = _adornos_html()
    puestas = set(re.findall(r"dz-[a-z0-9-]+", html))
    dibujadas = {
        m
        for r in _reglas()
        for s in r.get("selectores", [])
        for m in re.findall(r"dz-[a-z0-9-]+", s)
    }
    assert dibujadas <= puestas, dibujadas - puestas
    assert {"dz-rama-izq", "dz-rama-der", "dz-luces-a", "dz-luces-b", "dz-cielo"} <= puestas
    assert len(re.findall(r"dz-copo dz-c\d", html)) == 5, "pocos copos: cinco"


def test_la_estrella_va_en_el_cielo_que_sobra():
    """La estrella y los copos van en un pedazo más de la fila de la cabecera.

    Así no pueden quedar detrás de «Buscar…», «Salir» o el anillo del
    progreso (es lo que le pasaba a la luna de Halloween, fija a 290 px).
    """
    cielo = _regla(f"{DISFRAZ} .dz-cielo")
    assert cielo.get("position") == "relative", "fuera de la fila vuelve a quedar encima de algo"
    assert cielo["order"] == "1" and cielo["flex"] == "1 1 0" and cielo["min-width"] == "0"
    assert cielo["overflow"] == "hidden", "los copos no se salen del cielo"
    assert _regla(f"{DISFRAZ} #app > header > .hdr-right")["order"] == "2"
    assert "center / contain no-repeat" in _cuerpo(f"{DISFRAZ} .dz-cielo"), (
        "si sobra poco cielo, la estrella se achica"
    )
    # Los copos van adentro del cielo.
    html = _adornos_html()
    adentro = html[html.index('<span class="dz-cielo">') : html.rindex("</span>")]
    assert adentro.count("dz-copo ") == 5


def test_la_guirnalda_va_en_el_borde_de_abajo():
    """La guirnalda ocupa los 10 px de abajo de la cabecera y titila despacio."""
    guirnalda = _regla(f"{DISFRAZ} #app > header::after")
    assert guirnalda["height"] == "10px"
    cuerpo = _cuerpo(f"{DISFRAZ} #app > header::after")
    assert "repeat-x" in cuerpo
    # Bombillos de cinco colores.
    assert len(set(re.findall(r"<ellipse[^>]*fill='%23([0-9A-F]{6})'", cuerpo))) == 5
    luces = _regla(f"{DISFRAZ} .dz-luces")
    assert luces["animation"].startswith("nv-titilar 2.8s"), "despacio"
    assert luces["z-index"] == "-1", "el brillo va detrás de los bombillos"


def test_los_botones_de_la_derecha_tapan_la_rama():
    """La rama de la derecha pasa detrás de «Salir»: los botones llevan el fondo de la noche."""
    assert (
        _regla(f"{DISFRAZ} #app > header .hdr-btn")["background-color"] == "var(--nv-noche-honda)"
    )
    escondidas = [
        r
        for r in _reglas()
        if r.get("selectores") == [f"{DISFRAZ} .dz-rama"] and r["decl"].get("display") == "none"
    ]
    assert escondidas and escondidas[0]["medios"][-1] == "@media (max-width: 980px)"


def test_los_titulos_de_pantalla_se_disfrazan():
    claro = [r for r in _reglas() if r.get("decl", {}).get("color") == "var(--nv-rojo-hondo)"]
    juntos = " ".join(s for r in claro for s in r["selectores"])
    for clase in (".page-title", ".venc-title", ".malla-titulo", ".auto-titulo"):
        assert clase in juntos, clase
    assert _regla(f"{DISFRAZ} body:not(.dark) #p-mi-dia div:has(+ #midia-sub)")["--text"] == (
        "var(--nv-rojo-hondo)"
    )


def test_las_tarjetas_del_tablero_tambien():
    assert _regla(f"{DISFRAZ} #p-dashboard #kpi-grid .kpi")["border-top"] == (
        "3px solid var(--nv-rojo-vivo)"
    )
    assert "#p-dashboard #kpi-grid .kpi{" in HTML


def test_lo_morado_y_rosado_de_siempre_no_se_queda():
    """Mis glosas y la etapa de Analizar escriben su morado y rosado con !important."""
    assert (
        "#p-mis-glosas .vista-chip.vista-active{\n    background:linear-gradient(180deg, #6366f1"
        in HTML
    )
    assert ".pa-seg .etapa-btn.sel{\n    background:linear-gradient(180deg, #ec4899" in HTML
    assert _regla(f"{DISFRAZ} #p-mis-glosas .btn-sm.btn-primary{NO_PAPEL}")["background"] == (
        "var(--nv-rojo) !important"
    )
    for elegido in ("#p-mis-glosas .vista-chip.vista-active", ".pa-seg .etapa-btn.sel"):
        assert _regla(f"{DISFRAZ} {elegido}")["background"] == "var(--nv-verde) !important"


def test_lo_vacio_lleva_el_muneco_de_nieve():
    dibujo = _regla(
        f"{DISFRAZ} .empty-state{NO_PAPEL}::before",
        f"{DISFRAZ} .empty-row td:has(> .empty-state-svg){NO_PAPEL}::before",
    )
    assert dibujo["content"] == '""' and dibujo["pointer-events"] == "none"
    assert dibujo["animation"].startswith("nv-flotar")


def test_la_entrada_se_disfraza_sin_tocar_el_formulario():
    """Lo primero que se ve cada mañana: el panel de la izquierda, de noche navideña."""
    assert "var(--nv-noche)" in _cuerpo(f"{DISFRAZ} .login-hero")
    adornos = _regla(f"{DISFRAZ} .login-hero::after")
    assert adornos["mask-image"] == "none", "sin esto la máscara del dibujo viejo los borra"
    assert _regla(f"{DISFRAZ} .btn-login")["background"] == "var(--nv-rojo)"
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
    oscuro = _regla(f"{DISFRAZ} body.dark")
    papel_06_10 = _declaraciones(
        HTML.split("body.dark #p-analizar .result-area{", 1)[1].split("}", 1)[0]
    )
    for v in oscuro:
        assert v in papel_06_10, f"{v} cambia en oscuro y el papel no lo devuelve"


def test_nada_del_disfraz_entra_al_papel():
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
                assert NO_PAPEL[:-1] in s, s
    assert revisadas >= 10


# ─── 3. La fecha, y que se puede quitar ────────────────────────────────────


def _tema_de(hoy: tuple[int, int, int]) -> str | None:
    pasos = (
        "const t = getTemaFestivoHoy();"
        "salida.k = Object.keys(TEMAS_FESTIVOS).find((k) => TEMAS_FESTIVOS[k] === t) || null;"
    )
    return _correr(pasos, hoy=hoy)["k"]


@pytest.mark.parametrize(
    "hoy,tema",
    [
        ((2026, 9, 24), None),
        ((2026, 9, 25), "halloween"),
        ((2026, 9, 31), "halloween"),
        ((2026, 10, 1), "navidad"),
        ((2026, 10, 30), "navidad"),
        ((2026, 11, 18), "navidad"),
        ((2026, 11, 25), "navidad"),
        ((2026, 11, 26), "anio_nuevo"),
        ((2027, 0, 2), "anio_nuevo"),
        ((2027, 0, 3), None),
    ],
    ids=lambda x: "-".join(str(n) for n in x) if isinstance(x, tuple) else str(x),
)
def test_la_fecha_elige_el_tema(hoy, tema):
    """El 31-10 es Halloween; del 1-11 al 25-12, Navidad; del 26-12 al 2-01, Año Nuevo."""
    assert _tema_de(hoy) == tema


def test_navidad_trae_su_disfraz_y_su_texto():
    n = _correr("salida.n = TEMAS_FESTIVOS.navidad;")["n"]
    assert n["skin"] == "navidad"
    assert n["titulo"] == "¡Feliz Navidad!"
    assert n["corto"] == "¡Feliz temporada navideña!"
    assert n["mensaje"].startswith("🎄 SINAC SC les desea")
    assert set(n["dibujos"]) == {"copo", "estrella", "regalo", "baston", "esfera"}
    assert '<option value="navidad">🎄 Navidad (1 nov – 25 dic)</option>' in HTML


def test_en_temporada_el_disfraz_se_pone_solo():
    s = _correr(
        "reiniciar('', ''); aplicarTemaFestivo(); salida.e = estado();"
        "salida.html = ids['disfraz-adornos'].innerHTML;",
        hoy=EN_NAVIDAD,
    )
    e = s["e"]
    assert e["skin"] == "navidad"
    assert e["aviso"] and e["adornos"] and e["adornos_ocultos"] == "true"
    assert not e["colores_sueltos"], "con disfraz no van encima los colores sueltos"
    assert "Navidad" in e["aviso_texto"] and "Quitar tema" in e["aviso_texto"]
    assert 'class="dz-cielo"' in s["html"]


def test_ano_nuevo_sigue_como_estaba():
    e = _correr(
        "reiniciar('', ''); aplicarTemaFestivo(); salida.e = estado();", hoy=(2026, 11, 26)
    )["e"]
    assert e["skin"] is None and not e["adornos"]
    assert e["colores_sueltos"], "Año Nuevo sigue con sus colores de siempre"
    assert "Año Nuevo" in e["aviso_texto"]


def test_quitar_tema_apaga_toda_la_navidad_y_vuelve_al_ano_siguiente():
    """La Navidad dura 55 días: quitada el 2 de noviembre, no vuelve el 18.

    Antes «Quitar tema» la dejaba apagada 15 días, porque ningún tema duraba
    más de 8.
    """
    s = _correr(
        "reiniciar('', ''); aplicarTemaFestivo(); quitarTemaDeTemporada();"
        "salida.guardado = localStorage.getItem('_festivo_override'); salida.e = estado();",
        hoy=(2026, 10, 2),
    )
    assert s["guardado"] == "off:navidad:2026-11-02"
    assert s["e"]["skin"] is None and not s["e"]["aviso"]
    for hoy in ((2026, 10, 18), (2026, 11, 25)):
        e = _correr(
            "reiniciar('', 'off:navidad:2026-11-02'); aplicarTemaFestivo(); salida.e = estado();",
            hoy=hoy,
        )["e"]
        assert e["skin"] is None and not e["aviso"], hoy
        assert e["guardado"] == "off:navidad:2026-11-02", hoy
    # El 26 de diciembre sale Año Nuevo y lo guardado se borra.
    e = _correr(
        "reiniciar('', 'off:navidad:2026-11-02'); aplicarTemaFestivo(); salida.e = estado();",
        hoy=(2026, 11, 26),
    )["e"]
    assert e["aviso"] and "Año Nuevo" in e["aviso_texto"] and e["guardado"] is None
    # Y el año siguiente vuelve la Navidad.
    e = _correr(
        "reiniciar('', 'off:navidad:2026-11-02'); aplicarTemaFestivo(); salida.e = estado();",
        hoy=(2027, 10, 1),
    )["e"]
    assert e["skin"] == "navidad"


def test_halloween_quitado_no_apaga_la_navidad():
    e = _correr(
        "reiniciar('', 'off:halloween:2026-10-31'); aplicarTemaFestivo(); salida.e = estado();",
        hoy=(2026, 10, 1),
    )["e"]
    assert e["skin"] == "navidad" and e["guardado"] is None


def test_desactivar_apaga_y_auto_la_vuelve_a_poner():
    s = _correr(
        "reiniciar('', ''); aplicarTemaFestivo(); cambiarTemaFestivo('off');"
        "aplicarTemaFestivo(); salida.apagado = estado();"
        "cambiarTemaFestivo(''); salida.auto = estado();"
        "reiniciar('?festivo=auto', 'off'); aplicarTemaFestivo(); salida.direccion = estado();",
        hoy=EN_NAVIDAD,
    )
    assert s["apagado"]["skin"] is None and s["apagado"]["guardado"] == "off"
    for como in ("auto", "direccion"):
        assert s[como]["skin"] == "navidad" and s[como]["guardado"] is None, como


def test_la_lluvia_de_navidad_sale_con_dibujos():
    s = _correr(
        "reiniciar('', '', true); aplicarTemaFestivo(); salida.en_la_entrada = estado();"
        "entrar(); salida.al_entrar = estado();",
        hoy=EN_NAVIDAD,
    )
    assert s["en_la_entrada"]["lluvia"] is None and s["en_la_entrada"]["lluvia_pendiente"]
    gotas = s["al_entrar"]["lluvia"]
    assert gotas and len(gotas) == 26
    assert all(g.startswith("fest-particula fest-dibujo fd-") and g.endswith("|") for g in gotas)
    dibujos = _correr("salida.d = TEMAS_FESTIVOS.navidad.dibujos;")["d"]
    escritas = {s for r in _reglas() for s in r.get("selectores", [])}
    for d in dibujos:
        assert f"{DISFRAZ} .fest-dibujo.fd-{d}" in escritas, d
        assert any(g.startswith(f"fest-particula fest-dibujo fd-{d}|") for g in gotas), d


def test_el_saludo_no_repite_el_aviso():
    s = _correr(
        "reiniciar('', ''); aplicarTemaFestivo(); salida.con_aviso = estado();"
        "ids['banner-festivo-global'].hijos[0].onclick(); salida.cerrado = estado();",
        hoy=EN_NAVIDAD,
    )
    assert s["con_aviso"]["saludo"] == "<b>¡Feliz temporada navideña!</b>"
    assert "<b>¡Feliz Navidad!</b>" in s["cerrado"]["saludo"]
    assert "unión familiar" in s["cerrado"]["saludo"]


# ─── 4. Toda la letra del disfraz se lee ───────────────────────────────────


def _dibujos_del_fondo(oscuro: bool) -> tuple[list[str], float]:
    """Los colores del dibujo de copos, estrellas y bastones (body::before), ya mezclados."""
    modo = "body.dark::before" if oscuro else "body::before"
    for r in _reglas():
        if r.get("selectores") == [f"{DISFRAZ} {modo}"]:
            colores = set(re.findall(r"(?:fill|stroke)='%23([0-9A-Fa-f]{6})'", r["cuerpo"]))
            opacidad = float(r["decl"]["opacity"])
            assert colores and opacidad <= 0.06, "el dibujo del fondo no pasa del 6 %"
            return sorted(f"#{c}" for c in colores), opacidad
    raise AssertionError(f"falta la regla {modo}")


def _pares() -> list[tuple[str, str, str]]:
    raiz = _root(HTML, ":root{")
    c = {k: v for k, v in _regla(DISFRAZ).items() if k.startswith("--")}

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

    # La página con el dibujo del fondo encima: cada color del dibujo, al 6 %.
    colores, op = _dibujos_del_fondo(False)
    claro_dibujos = [_mezcla(d, op, claro["--bg"]) for d in colores]
    colores, op = _dibujos_del_fondo(True)
    oscuro_dibujos = [_mezcla(d, op, oscuro["--bg"]) for d in colores]

    for t in ("--text", "--text2", "--text3", "--text4"):
        for f in ("--bg", "--bg-subtle"):
            par(f"claro {t} sobre {f}", claro[t], claro[f])
        for d in claro_dibujos:
            par(f"claro {t} sobre el dibujo del fondo ({d})", claro[t], d)
        par(f"claro {t} sobre tarjeta blanca", claro[t], "#ffffff")
        for f in ("--bg", "--bg-card", "--bg-subtle"):
            par(f"oscuro {t} sobre {f}", oscuro[t], oscuro[f])
        for d in oscuro_dibujos:
            par(f"oscuro {t} sobre el dibujo del fondo ({d})", oscuro[t], d)
        for f in ("--bg-card", "--bg-subtle"):
            par(f"menú {t} sobre {f}", menu[t], menu[f])
        for f in ("--nv-noche", "--nv-noche-honda"):
            par(f"menú {t} sobre {f}", menu[t], c[f])
    for d in claro_dibujos:
        # Soportes: una tarjeta casi transparente (azul al 4 %) encima del dibujo.
        par(f"claro --text3 en Soportes ({d})", claro["--text3"], _mezcla("#0ea5e9", 0.04, d))
        par(f"rojo de la Malla sobre el dibujo del fondo ({d})", c["--nv-rojo"], d)
    par("letra de ayuda de la entrada (#fafbfc), en oscuro", c["--nv-gris-verde"], "#fafbfc")
    for f in ("--nv-noche", "--nv-noche-honda"):
        par(f"menú activo sobre {f}", c["--nv-oro-suave"], _mezcla(c["--nv-oro"], 0.16, c[f]))
        par(f"cabecera: letra blanca sobre {f}", "#ffffff", c[f])
        par(f"cabecera: subtítulo sobre {f}", _mezcla("#ffffff", 0.62, c[f]), c[f])
        par(f"enlace del menú sobre {f}", c["--nv-verde-claro"], c[f])
        # Lo pendiente de la cabecera, en ámbar (escrito en línea en index.html).
        par(f"cabecera: pendientes sobre {f}", "#fbbf24", c[f])
    par(
        "cabecera: «Salir» sobre su fondo",
        _mezcla("#ffffff", 0.5, c["--nv-noche-honda"]),
        c["--nv-noche-honda"],
    )
    # El aviso de arriba: en los demás temas el rojo sobre rosado daba 4,3.
    for f in ("--nv-noche-media", "--nv-noche"):
        par(f"aviso: letra sobre {f}", c["--nv-crema"], c[f])
        par(f"aviso: título sobre {f}", c["--nv-oro-suave"], c[f])
        par(f"entrada: pie (blanco al 60 %) sobre {f}", _mezcla("#ffffff", 0.6, c[f]), c[f])
    par("botón principal", "#ffffff", c["--nv-rojo"])
    par("botón principal, encima", "#ffffff", c["--nv-rojo-hondo"])
    par("vista elegida de Mis glosas", "#ffffff", c["--nv-verde"])
    par("botón secundario", c["--nv-verde-hondo"], c["--nv-verde-suave"])
    par("botón secundario, encima", c["--sinac-blue-900"], c["--sinac-blue-100"])
    par("botón secundario en oscuro", c["--nv-verde-claro"], c["--nv-boton-oscuro"])
    for f in (claro["--bg"], claro["--bg-subtle"], "#ffffff", *claro_dibujos):
        par(f"enlace sobre {f}", c["--nv-verde-hondo"], f)
        par(f"título en claro sobre {f}", c["--nv-rojo-hondo"], f)
        par(f"saludo en claro sobre {f}", c["--nv-verde-noche"], f)
    par("cifra de tarjeta en claro", c["--nv-rojo"], "#ffffff")
    for f in ("--bg", "--bg-card", "--bg-subtle"):
        par(f"título en oscuro sobre {f}", c["--nv-oro"], oscuro[f])
        par(f"pestaña elegida en oscuro sobre {f}", c["--nv-verde-claro"], oscuro[f])
        par(f"cifra de tarjeta en oscuro sobre {f}", c["--nv-rojo-claro"], oscuro[f])
    for d in oscuro_dibujos:
        par(f"título en oscuro sobre el dibujo del fondo ({d})", c["--nv-oro"], d)
    return pares


@pytest.mark.parametrize("nombre,letra,fondo", _pares(), ids=lambda x: x if " " in str(x) else "")
def test_la_letra_del_disfraz_se_lee(nombre, letra, fondo):
    assert _contraste(letra, fondo) >= 4.5, (
        f"{nombre}: {letra} sobre {fondo} da {_contraste(letra, fondo):.2f} (mínimo 4,5)"
    )


def test_el_aviso_de_navidad_trae_sus_colores():
    """El aviso pone sus colores en línea: el disfraz los cambia con !important."""
    aviso = _regla(f"{DISFRAZ} #banner-festivo-global")
    assert aviso["color"] == "var(--nv-crema) !important"
    assert aviso["background"].endswith("!important")


def test_el_verde_tiene_la_misma_luz_que_el_azul():
    """Así lo que se leía en azul se lee igual en verde, y nada empeora."""
    raiz = _root(HTML, ":root{")
    azul = {k: v for k, v in raiz.items() if k.startswith("--sinac-blue-")}
    assert len(azul) == 9
    verde = _regla(DISFRAZ)
    for k, v in azul.items():
        assert abs(_luz(verde[k]) - _luz(v)) <= 0.01 * max(_luz(v), 0.05), (
            f"{k}: {verde[k]} no tiene la luz de {v}"
        )
    oscuro = _regla(f"{DISFRAZ} body.dark")
    de_siempre = _declaraciones(HTML.split("body.dark{", 1)[1].split("}", 1)[0])
    for k in ("--text", "--text2", "--text3"):
        assert abs(_luz(oscuro[k]) - _luz(de_siempre[k])) <= 0.01, k


# ─── 5. En un navegador de verdad: el papel no cambia y lo demás sí ────────


def _correr_guion(tmp_path_factory, nombre: str, guion: str, *argumentos: str) -> dict:
    modulos = _modulos_de_node()
    if not modulos:
        pytest.skip("no hay node con Playwright en este equipo")
    archivo = tmp_path_factory.mktemp("navidad") / nombre
    archivo.write_text(guion, encoding="utf-8")
    r = subprocess.run(
        ["node", str(archivo), *argumentos],
        capture_output=True,
        text=True,
        timeout=300,
        encoding="utf-8",
        env={**os.environ, "NODE_PATH": modulos},
    )
    assert r.returncode == 0, r.stderr[-2000:]
    datos = json.loads(r.stdout.strip().splitlines()[-1])
    if "sin" in datos:
        pytest.skip(f"no se pudo abrir el navegador ({datos['sin']})")
    return datos


@pytest.fixture(scope="module")
def en_el_navegador(tmp_path_factory):
    # El mismo guion de Halloween, con el disfraz de Navidad (argumento 3).
    return _correr_guion(tmp_path_factory, "papel.js", _NAVEGADOR, str(STATIC), "navidad")


@pytest.mark.parametrize("modo", ["claro", "oscuro"])
def test_en_el_navegador_el_papel_no_cambia(en_el_navegador, modo):
    sin, con = en_el_navegador[modo]["sin"]["papel"], en_el_navegador[modo]["con"]["papel"]
    for clave in sin:
        if clave == "#result-area":
            continue
        assert con[clave] == sin[clave], (
            f"en {modo}, el disfraz cambió {clave}: {sin[clave]} → {con[clave]}"
        )
    assert con["vacío::before"] in ("none", "normal"), "el muñeco de nieve se metió en el papel"


@pytest.mark.parametrize("modo", ["claro", "oscuro"])
def test_en_el_navegador_lo_demas_si_se_disfraza(en_el_navegador, modo):
    sin, con = en_el_navegador[modo]["sin"]["fuera"], en_el_navegador[modo]["con"]["fuera"]
    assert con["boton"] == "rgb(185, 28, 28)", f"el botón principal no es rojo: {con['boton']}"
    assert con["boton"] != sin["boton"]
    assert con["tarjeta"].endswith("3px") and con["tarjeta"] != sin["tarjeta"]
    assert con["pagina"] != sin["pagina"], "la página no cambió de color"


def test_el_navegador_lee_la_hoja_entera(en_el_navegador):
    """Si un selector no se entiende, el navegador bota la regla entera, callado."""
    assert en_el_navegador["reglas_leidas"] == len(_reglas())


def test_en_el_navegador_al_imprimir_no_sale_el_disfraz(en_el_navegador):
    assert en_el_navegador["imprimir"] == en_el_navegador["imprimir_sin"]


# ─── 6. En un navegador de verdad: nada tapa un botón ni una letra ─────────
# Se abre la página con la Navidad puesta y con TODOS los botones de la
# cabecera a la vista (la más llena posible), y se mide en anchos de 390 a
# 1920 px.

_CABECERA = r"""
const path = require('path');
const fs = require('fs');
let playwright;
try { playwright = require('playwright'); } catch (e) { console.log(JSON.stringify({sin: 'playwright'})); process.exit(0); }
const STATIC = process.argv[2];
async function servir(ctx) {
  await ctx.addInitScript(() => { try { localStorage.setItem('_festivo_override', 'navidad'); } catch (e) {} });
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
  await page.waitForFunction(() => document.documentElement.dataset.skin === 'navidad', null, { timeout: 20000 });
  await page.evaluate(() => {
    document.getElementById('login-screen').classList.add('hidden');
    document.getElementById('app').classList.add('show');
    for (const id of ['hdr-asistente-btn', 'hdr-progreso-btn', 'td-fab', 'fb-fab', 'asist-fab', 'pa-ia-badge']) {
      const b = document.getElementById(id); if (b) b.style.display = 'flex';
    }
    document.getElementById('hdr-user').textContent = 'COORDINADOR DE PRUEBA';
  });
  await page.waitForTimeout(400);
  return page;
}
// Lo que mide en cada ancho.
function medir() {
  const h = document.querySelector('#app > header');
  const hr = h.getBoundingClientRect();
  const visible = (e) => {
    const r = e.getBoundingClientRect(), s = getComputedStyle(e);
    return r.width >= 1 && r.height >= 1 && s.visibility !== 'hidden' && s.display !== 'none';
  };
  const corta = (a, b) => a.left < b.right - 0.5 && b.left < a.right - 0.5 && a.top < b.bottom - 0.5 && b.top < a.bottom - 0.5;
  const nombre = (e) => e.id || e.getAttribute('class') || e.tagName;
  const piezas = Array.from(h.querySelectorAll('*')).filter((e) => !e.closest('.disfraz-adornos') && !e.matches('.hdr-left, .hdr-right') && visible(e));
  // 1. El cielo (la estrella y los copos) ocupa solo el hueco entre la marca y los botones.
  const cielo = document.querySelector('.dz-cielo').getBoundingClientRect();
  const izq = document.querySelector('.hdr-left').getBoundingClientRect();
  const der = Array.from(document.querySelector('.hdr-right').children).filter(visible).map((e) => e.getBoundingClientRect().left);
  const choques_cielo = cielo.width > 0 ? piezas.filter((e) => corta(e.getBoundingClientRect(), cielo)).map(nombre) : [];
  // 2. Las ramas: lo que queda debajo tiene que ser «SINAC» (blanca entera)
  //    o un botón con fondo opaco.
  const debajo_de_ramas = [];
  for (const sel of ['.dz-rama-izq', '.dz-rama-der']) {
    const r = document.querySelector(sel);
    if (getComputedStyle(r).display === 'none') continue;
    const caja = r.getBoundingClientRect();
    for (const e of piezas) {
      if (!corta(e.getBoundingClientRect(), caja)) continue;
      if (e.closest('.hdr-wordmark, .hdr-brand-sep')) continue;
      const boton = e.closest('button');
      const fondo = boton ? getComputedStyle(boton).backgroundColor : '';
      if (boton && /^rgb\(/.test(fondo)) continue;
      debajo_de_ramas.push(sel + ' > ' + nombre(e) + ' (' + fondo + ')');
    }
  }
  // 3. La guirnalda va en los 10 px de abajo: ningún botón ni letra se mete ahí.
  const g = getComputedStyle(h, '::after');
  const franja = { left: hr.left, right: hr.right, top: hr.bottom - parseFloat(g.height), bottom: hr.bottom };
  const en_la_guirnalda = piezas.filter((e) => e.matches('button, a, input, span, div') && e.textContent.trim()
    && corta(e.getBoundingClientRect(), { ...franja, top: franja.top + 1 })).map(nombre);
  // 4. Los clics llegan: el centro de cada botón de la cabecera es el botón.
  const sin_clic = Array.from(h.querySelectorAll('button')).filter(visible).filter((b) => {
    const r = b.getBoundingClientRect();
    const x = r.left + r.width / 2, y = r.top + r.height / 2;
    if (x < 0 || x > innerWidth) return false;
    const e = document.elementFromPoint(x, y);
    return !(e && (e === b || b.contains(e)));
  }).map(nombre);
  // 5. Ningún adorno recibe clics.
  const con_clic = Array.from(document.querySelectorAll('.disfraz-adornos *'))
    .filter((e) => getComputedStyle(e).pointerEvents !== 'none').map(nombre);
  if (g.pointerEvents !== 'none') con_clic.push('header::after');
  return {
    cielo: { ancho: cielo.width, hueco: Math.min(...der) - izq.right, choques: choques_cielo },
    debajo_de_ramas, en_la_guirnalda, sin_clic, con_clic,
    guirnalda: g.height,
    ramas: Array.from(document.querySelectorAll('.dz-rama')).map((r) => getComputedStyle(r).display),
    ancho: document.documentElement.scrollWidth,
  };
}
// Los botones que tampoco reciben el clic sin el disfraz: con la cabecera
// llena y la ventana angosta, los de la derecha ya se montan sobre los de la
// izquierda (la campana sobre el botón del menú a 768 px), con o sin tema.
const sinDisfraz = `(() => {
  delete document.documentElement.dataset.skin;
  const m = (${medir.toString()})();
  document.documentElement.dataset.skin = 'navidad';
  return m.sin_clic;
})()`;
(async () => {
  let nav;
  try { nav = await playwright.chromium.launch(); }
  catch (e) { console.log(JSON.stringify({sin: 'chromium'})); return; }
  const salida = { anchos: {} };
  const ctx = await nav.newContext({ viewport: { width: 1440, height: 900 } });
  await servir(ctx);
  const page = await abrir(ctx);
  for (const w of [768, 960, 1024, 1100, 1180, 1280, 1366, 1440, 1920]) {
    await page.setViewportSize({ width: w, height: 900 });
    await page.waitForTimeout(250);
    salida.anchos[w] = await page.evaluate(medir);
    salida.anchos[w].sin_clic_sin_disfraz = await page.evaluate(sinDisfraz);
  }
  salida.boton = await page.evaluate(() => getComputedStyle(document.querySelector('#app > header .hdr-btn')).backgroundColor);
  salida.kpi = await page.evaluate(() => {
    const k = getComputedStyle(document.querySelector('#p-dashboard #kpi-grid .kpi'));
    return k.borderTopWidth + ' ' + k.borderTopColor;
  });
  salida.elegidos = await page.evaluate(() => ['#p-mis-glosas .vista-chip.vista-active', '.pa-seg .etapa-btn.sel'].map((s) => {
    const e = getComputedStyle(document.querySelector(s));
    return e.backgroundImage + ' ' + e.backgroundColor;
  }));
  salida.aviso = await page.evaluate(() => {
    const b = getComputedStyle(document.getElementById('banner-festivo-global'));
    return { color: b.color, fondo: b.backgroundImage };
  });
  salida.esfera = await page.evaluate(() => getComputedStyle(document.querySelector('.sidebar-nav .sn-toggle'), '::after').pointerEvents);
  salida.animaciones = await page.evaluate(() => document.getAnimations().map((a) => a.animationName).filter((n) => /^nv-/.test(n || '')).length);
  await ctx.close();
  // El celular.
  const cel = await nav.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  await servir(cel);
  const pc = await abrir(cel);
  salida.anchos[390] = await pc.evaluate(medir);
  salida.anchos[390].sin_clic_sin_disfraz = await pc.evaluate(sinDisfraz);
  await pc.evaluate(() => toggleSidebar(true));
  await pc.waitForTimeout(400);
  salida.celular = await pc.evaluate(() => ({
    aviso: document.getElementById('banner-festivo-global').offsetHeight,
    cabecera: document.querySelector('#app > header').getBoundingClientRect().top,
    menu: document.querySelector('.sidebar-nav').getBoundingClientRect().top,
    ancho: document.documentElement.scrollWidth,
  }));
  await cel.close();
  // Con menos movimiento.
  const quieto = await nav.newContext({ viewport: { width: 1920, height: 900 }, reducedMotion: 'reduce' });
  await servir(quieto);
  const pq = await abrir(quieto);
  salida.quieto = await pq.evaluate(() => ({
    animaciones: document.getAnimations().map((a) => a.animationName).filter((n) => /^nv-/.test(n || '')),
    copos: Array.from(document.querySelectorAll('.dz-copo')).map((c) => getComputedStyle(c).display),
    lluvia: !!document.getElementById('festivo-particulas-layer'),
  }));
  await nav.close();
  console.log(JSON.stringify(salida));
})().catch((e) => { console.error(e); process.exit(1); });
"""


@pytest.fixture(scope="module")
def en_la_cabecera(tmp_path_factory):
    return _correr_guion(tmp_path_factory, "cabecera.js", _CABECERA, str(STATIC))


def test_en_el_navegador_la_estrella_no_tapa_nada(en_la_cabecera):
    """Ningún botón ni letra de la cabecera queda encima de la estrella, en ningún ancho."""
    for ancho, m in en_la_cabecera["anchos"].items():
        c = m["cielo"]
        assert not c["choques"], f"a {ancho} px la estrella queda detrás de {c['choques']}"
        assert abs(c["ancho"] - max(0, c["hueco"])) <= 1, f"a {ancho} px no ocupa el hueco: {c}"
    assert en_la_cabecera["anchos"]["1920"]["cielo"]["ancho"] >= 60, "en una pantalla ancha sale"


def test_en_el_navegador_las_ramas_solo_pasan_detras_de_lo_que_se_lee(en_la_cabecera):
    for ancho, m in en_la_cabecera["anchos"].items():
        assert not m["debajo_de_ramas"], f"a {ancho} px: {m['debajo_de_ramas']}"
        if int(ancho) <= 980:
            assert m["ramas"] == ["none", "none"], f"a {ancho} px las ramas no caben"
        else:
            assert m["ramas"] == ["block", "block"], ancho
    assert en_la_cabecera["boton"] == "rgb(7, 26, 18)"


def test_en_el_navegador_la_guirnalda_no_tapa_nada(en_la_cabecera):
    for ancho, m in en_la_cabecera["anchos"].items():
        assert m["guirnalda"] == "10px", ancho
        assert not m["en_la_guirnalda"], f"a {ancho} px la guirnalda tapa {m['en_la_guirnalda']}"


def test_en_el_navegador_los_clics_llegan_a_los_botones(en_la_cabecera):
    for ancho, m in en_la_cabecera["anchos"].items():
        assert not m["con_clic"], f"a {ancho} px estos adornos reciben clics: {m['con_clic']}"
        nuevos = set(m["sin_clic"]) - set(m["sin_clic_sin_disfraz"])
        assert not nuevos, f"a {ancho} px el disfraz les quita el clic a {sorted(nuevos)}"
    # A 1440 px, con la cabecera llena, todos reciben el clic.
    assert not en_la_cabecera["anchos"]["1440"]["sin_clic"]
    assert en_la_cabecera["esfera"] == "none"


def test_en_el_navegador_sin_desplazamiento_a_los_lados(en_la_cabecera):
    for ancho, m in en_la_cabecera["anchos"].items():
        assert m["ancho"] == int(ancho), f"a {ancho} px la página se corre a los lados"


def test_en_el_navegador_los_colores_de_la_navidad(en_la_cabecera):
    assert en_la_cabecera["kpi"] == "3px rgb(220, 38, 38)"
    assert en_la_cabecera["elegidos"] == ["none rgb(21, 128, 61)"] * 2, "lo elegido no es verde"
    assert en_la_cabecera["aviso"]["color"] == "rgb(254, 249, 231)"
    assert "linear-gradient" in en_la_cabecera["aviso"]["fondo"]
    assert en_la_cabecera["animaciones"] >= 5, "las luces, los copos y la esfera se mueven"


def test_en_el_navegador_el_menu_del_celular_arranca_bajo_la_cabecera(en_la_cabecera):
    c = en_la_cabecera["celular"]
    assert c["aviso"] > 36, "en el celular el aviso ocupa más de un renglón"
    assert c["cabecera"] == c["aviso"], "la página le deja al aviso lo que mide"
    assert c["menu"] - c["cabecera"] == 58
    assert c["ancho"] == 390, "sin desplazamiento a los lados"


def test_en_el_navegador_con_menos_movimiento_nada_se_mueve(en_la_cabecera):
    q = en_la_cabecera["quieto"]
    assert q["animaciones"] == [], q["animaciones"]
    assert set(q["copos"]) == {"none"}
    assert not q["lluvia"]
