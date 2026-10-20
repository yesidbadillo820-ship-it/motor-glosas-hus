"""«Revisado» no mezcla lo que el motor arregló con lo que el auditor debe revisar.

28-09-2026, revisión de la sexta corrida de la HUS0000538275. La caja
«Revisado» lleva la insignia verde y el pie «Esto lo arregló el motor solo…
no hace falta que haga nada». Pero ahí llegaban también avisos que piden
actuar: la fecha tomada del RIPS («confírmela antes de radicar»), la plata que
el motor no calculó, el auditor forense que no leyó los folios. Todo aviso que
pide actuar dice «antes de radicar»; esos van en su propia caja, «Revise».

Esta prueba corre el pintor de verdad con Node y lee lo que ve el auditor.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
INDEX = RAIZ / "static" / "index.html"

# Lo que salió en «Revisado» en la sexta corrida (GL-4651), más el aviso nuevo.
SEXTA_CORRIDA = [
    "La fecha del servicio no venía en el formulario: tomé la de ingreso a hospitalización "
    "que dice el RIPS del expediente (RIPS_900006037_HUS538275.json, 11-07-2026). Si la "
    "atención tuvo varias fechas, confírmela antes de radicar.",
    "Retiré códigos que el escrito llamaba CUPS y no están en el catálogo oficial.",
    "El auditor forense no pudo leer los folios de los soportes (Anthropic: sin conexión; "
    "Gemini: sin saldo). Este escrito salió sin el mapa de folios: compruebe en los soportes "
    "los folios y las fechas que cite antes de radicar.",
]


@pytest.fixture(autouse=True)
def _hay_node():
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")


def _pintar(lista, tmp_path: Path) -> str:
    pagina = INDEX.read_text(encoding="utf-8", errors="ignore")
    ini = pagina.index("function pintarCorrecciones(")
    fin = pagina.index("\n}\n", ini) + 3
    guion = tmp_path / "revisado.mjs"
    guion.write_text(
        "function escHtml(v){if(v===null||v===undefined)return '';"
        "return String(v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');}\n"
        + pagina[ini:fin]
        + f"\nprocess.stdout.write(pintarCorrecciones({json.dumps(lista, ensure_ascii=False)}));\n",
        encoding="utf-8",
    )
    r = subprocess.run(
        ["node", str(guion)], capture_output=True, text=True, timeout=30, check=False
    )
    assert r.returncode == 0, f"El pintor reventó:\n{r.stderr}"
    return r.stdout


def _cajas(html: str) -> list[tuple[str, list[str], str]]:
    """(etiqueta, renglones, pie) de cada caja, en el orden en que se pinta."""
    cajas = []
    for bloque in re.findall(
        r'<div class="res-correcciones no-print[^"]*">(.*?</div>)</div>', html, re.S
    ):
        etiqueta = re.search(r'<span class="sds-estado [^"]+">([^<]+)</span>', bloque).group(1)
        renglones = re.findall(r"<li>(.*?)</li>", bloque, re.S)
        pie = re.search(r'<div class="res-correcciones-pie">(.*?)</div>', bloque, re.S).group(1)
        cajas.append((etiqueta, renglones, pie))
    return cajas


def test_lo_que_pide_actuar_va_aparte(tmp_path):
    cajas = _cajas(_pintar(SEXTA_CORRIDA, tmp_path))
    assert [c[0] for c in cajas] == ["Revise", "Revisado"]
    revise, revisado = cajas
    assert len(revise[1]) == 2
    assert all("antes de radicar" in r for r in revise[1])
    assert "no hace falta que haga nada" not in revise[2]
    assert revisado[1] == [
        "Retiré códigos que el escrito llamaba CUPS y no están en el catálogo oficial."
    ]
    assert "no hace falta que haga nada" in revisado[2]


def test_solo_correcciones_como_antes(tmp_path):
    cajas = _cajas(_pintar(SEXTA_CORRIDA[1:2], tmp_path))
    assert [c[0] for c in cajas] == ["Revisado"]


def test_sin_nada_no_se_pinta_nada(tmp_path):
    assert _pintar([], tmp_path) == ""


def test_el_choque_de_fechas_de_radicacion_va_en_revise(tmp_path):
    """20-10-2026 (revisión en contra del arreglo de la fecha de radicación). Si
    el gestor analiza con una «F. Radicación» distinta de la que la glosa ya
    tenía guardada, la base conserva la guardada y el escrito usa la del
    formulario. El servidor lo dice en `correcciones`; aquí se comprueba, con
    el texto exacto del servidor, que el gestor lo ve en «Revise» y no en
    «Revisado» («no hace falta que haga nada»)."""
    from datetime import date, datetime

    from app.api.routers.analizar import aviso_de_choque_de_radicacion

    aviso = aviso_de_choque_de_radicacion(datetime(2026, 6, 1, 0, 1), date(2026, 1, 2))
    cajas = _cajas(_pintar([aviso], tmp_path))
    assert [c[0] for c in cajas] == ["Revise"]
    assert "01-06-2026" in cajas[0][1][0] and "02-01-2026" in cajas[0][1][0]
