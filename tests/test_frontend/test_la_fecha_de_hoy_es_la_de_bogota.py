"""La fecha de hoy es la de Bogotá, no la de UTC (10-11-2026).

Yesid: «dale, arregle los seis». La página tomaba la fecha de hoy con
`toISOString()`, que da el día en UTC, y después de las 7 p. m. de Bogotá ya es
mañana. Pasaba en estos sitios:
- Objeciones DGH, con la fecha del cargue;
- el saludo del día y las vacaciones propias;
- el caso de ejemplo de Analizar, que ponía la recepción en mañana;
- la exportación al ERP y «Exportar glosas del mes» del buscador rápido;
- el nombre de los archivos que se bajan: Historial, Formato DGH, CSV y la
  importación masiva.

Eran diez, no seis: tres más del mismo defecto y el «desde» del buscador, que daba
bien en Bogotá pero se armaba igual de frágil.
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

# El día en UTC: `….toISOString().slice(0,10)` o `….toISOString().split('T')[0]`.
_DIA_EN_UTC = re.compile(
    r"toISOString\(\)\s*\.\s*(?:slice|substring|substr)\(\s*0\s*,\s*10\s*\)"
    r"|toISOString\(\)\s*\.\s*split\(\s*['\"]T['\"]\s*\)\s*\[\s*0\s*\]"
)


def _paginas_propias():
    """Las páginas y los guiones del motor; las librerías de static/vendor no."""
    for ruta in sorted((RAIZ / "static").rglob("*")):
        if ruta.suffix in (".html", ".js") and "vendor" not in ruta.parts:
            yield ruta


def _funcion(nombre: str) -> str:
    i = HTML.index(f"function {nombre}(")
    return HTML[i : HTML.index("\n}\n", i) + 3]


def _node(guion: str):
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    r = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=60, encoding="utf-8"
    )
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_ninguna_pagina_toma_el_dia_en_utc():
    for ruta in _paginas_propias():
        texto = ruta.read_text(encoding="utf-8", errors="ignore")
        hallado = _DIA_EN_UTC.search(texto)
        assert not hallado, (
            f"{ruta.relative_to(RAIZ)}: …{texto[hallado.start() - 60 : hallado.end()]}"
        )


def test_a_las_ocho_y_media_de_la_noche_sigue_siendo_hoy():
    # 01:30 en UTC del 11-11 son las 8:30 p. m. del 10-11 en Bogotá.
    guion = (
        "const Real = Date; global.Date = class extends Real {"
        " constructor(...a){ if(a.length) super(...a); else super('2026-11-11T01:30:00Z'); } };"
        + _funcion("fechaBogota")
        + _funcion("hoyBogota")
        + "console.log(JSON.stringify(["
        "hoyBogota(),"
        "fechaBogota(new Real('2026-11-11T04:59:00Z')),"
        "fechaBogota(new Real('2026-11-11T05:00:00Z'))]));"
    )
    assert _node(guion) == ["2026-11-10", "2026-11-10", "2026-11-11"]


@pytest.mark.parametrize(
    ("funcion", "uso"),
    [
        ("iniciarCapaDeVida", "var hoy = hoyBogota();"),
        ("cargarCasoEjemplo", "var fmt = fechaBogota;"),
        # 11-11-2026: aquí estaban los dos sitios de «Export ERP», que se apagó
        # (P-190). En su lugar entra el mes del informe ejecutivo del Tablero.
        ("_tabPrepararInforme", "var hoy = hoyBogota();"),
        ("cargarVacacionesPropias", "var hoy = hoyBogota();"),
        ("exportXLSX", "'historial_glosas_hus_'+hoyBogota()+'.xlsx'"),
        ("exportarFormatoDGH", "'glosas_dgh_' + hoyBogota().replace(/-/g,'')"),
        ("objCargar", "fecha.value = hoyBogota()"),
    ],
)
def test_cada_sitio_usa_la_fecha_de_bogota(funcion, uso):
    assert uso in _funcion(funcion)


def test_el_csv_y_el_buscador_rapido():
    assert "a.download='glosas_hus_'+hoyBogota()+'.csv';" in HTML
    assert "var hasta = hoyBogota();\n        var desde = hasta.slice(0, 8) + '01';" in HTML


def test_la_importacion_masiva():
    masiva = (RAIZ / "static" / "importar-masiva.html").read_text(encoding="utf-8")
    assert "toLocaleDateString('en-CA', { timeZone: 'America/Bogota' })" in masiva
