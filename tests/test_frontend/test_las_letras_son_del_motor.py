"""Las letras las sirve el motor, no Google Fonts (03-12-2026).

Cinco páginas pedían las letras a Google Fonts, y la hoja del sistema de diseño
(`sinac-ds.css`, que cargan casi todas) también, con un `@import`. Eran dos
servidores de afuera que había que esperar antes de pintar. Además, cada visita le
mandaba a Google la IP de quien abría la página, y la landing dice en su propio texto
que los datos se tratan según la Ley 1581 de 2012.

Ahora salen de `static/fuentes/`: las mismas letras, con su licencia (SIL Open Font
License 1.1). Que en el navegador no se pide nada afuera lo miran
`test_la_landing_glosas_a_tiempo.py` y `test_solo_el_disfraz_de_la_temporada.py`.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
STATIC = RAIZ / "static"
FUENTES = STATIC / "fuentes"
HOJA = FUENTES / "fuentes.css"

#: Las letras que pedían las páginas a Google, y las que pide el sistema de diseño.
LETRAS = (
    "Inter",
    "JetBrains Mono",
    "Manrope",
    "Plus Jakarta Sans",
    "Dancing Script",
    "Source Serif Pro",
)


def _codigo_del_navegador() -> list[Path]:
    archivos = []
    for patron in ("*.html", "*.css", "*.js", "v2/*.html", "v2/*.css", "v2/*.js", "fuentes/*.css"):
        archivos += [p for p in STATIC.glob(patron) if "vendor" not in p.parts]
    return sorted(set(archivos))


def test_ninguna_pagina_pide_letras_a_google():
    afuera = [
        p.relative_to(RAIZ).as_posix()
        for p in _codigo_del_navegador()
        if re.search(r"https?://fonts\.(googleapis|gstatic)\.com", p.read_text(encoding="utf-8"))
    ]
    assert not afuera, f"todavía piden letras a Google: {afuera}"


@pytest.mark.parametrize("pagina", sorted(STATIC.glob("*.html")), ids=lambda p: p.name)
def test_cada_pagina_enlaza_las_letras_del_motor(pagina):
    cabeza = pagina.read_text(encoding="utf-8").split("</head>")[0]
    assert re.search(r'<link rel="stylesheet" href="/static/fuentes/fuentes\.css"/?>', cabeza)
    # Antes que el sistema de diseño, que ya no las importa.
    if "/static/sinac-ds.css" in cabeza:
        assert cabeza.index("/static/fuentes/fuentes.css") < cabeza.index("/static/sinac-ds.css")


def test_cada_letra_tiene_su_cara_y_su_archivo():
    css = HOJA.read_text(encoding="utf-8")
    caras = re.findall(r"@font-face\s*\{(.*?)\}", css, re.S)
    familias = {re.search(r"font-family:\s*'([^']+)'", c).group(1) for c in caras}
    assert familias == set(LETRAS)
    for cara in caras:
        assert "font-display: swap;" in cara, "sin esto el texto queda invisible mientras llega"
        archivo = re.search(r'src: url\("([^"]+)"\)', cara).group(1)
        datos = (FUENTES / archivo).read_bytes()
        assert datos[:4] == b"wOF2", f"{archivo} no es un woff2"
        rango = re.search(r"unicode-range: ([^;]+);", cara).group(1)
        # Lo del español: á (E1), ñ (F1), ü (FC), ¿ (BF), ¡ (A1), «» (AB/BB) y la raya (2014).
        assert "U+0000-00FF" in rango and "U+2000-206F" in rango


def test_source_serif_va_en_los_tres_gruesos_que_pedia_el_sistema_de_diseno():
    css = HOJA.read_text(encoding="utf-8")
    gruesos = re.findall(r"font-family: 'Source Serif Pro';.*?font-weight: (\d+);", css, re.S)
    assert sorted(gruesos) == ["400", "600", "700"]


def test_la_licencia_va_con_las_letras():
    licencia = (FUENTES / "LICENCIA.txt").read_text(encoding="utf-8")
    assert "SIL OPEN FONT LICENSE Version 1.1" in licencia
    for archivo in FUENTES.glob("*.woff2"):
        nombre = archivo.name.replace("-400", "").replace("-600", "").replace("-700", "")
        assert nombre.split("-latin")[0] in licencia, archivo.name


def test_el_sistema_de_diseno_ya_no_importa_nada_de_afuera():
    ds = (STATIC / "sinac-ds.css").read_text(encoding="utf-8")
    assert "@import" not in re.sub(r"/\*.*?\*/", "", ds, flags=re.S)
