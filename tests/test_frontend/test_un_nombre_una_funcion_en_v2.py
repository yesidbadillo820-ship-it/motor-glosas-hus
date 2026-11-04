"""Una sola función por nombre en cada archivo de /v2 (04-11-2026).

Yesid pegó «Radicación y plazos» con «23212 % de las radicadas» y «glosado el
46428681199,3299 % del valor». Eran 23.212 glosadas de 102.414, el 22,7 %.

`static/v2/v2-pantallas.js` declaraba dos veces `function pct`: la del informe
de Y: (`pct(parte, todo)`) y la de Informes (`pct(v)`). Dentro de la misma
función envolvente la segunda tapa a la primera, y el informe de Y: imprimía
el número de facturas seguido de «%».
"""

from __future__ import annotations

import re
from pathlib import Path

V2 = Path(__file__).resolve().parents[2] / "static" / "v2"


def test_ningun_archivo_declara_dos_veces_la_misma_funcion():
    repetidas = {}
    for js in sorted(V2.glob("*.js")):
        nombres = re.findall(
            r"^  function ([A-Za-z0-9_$]+)\s*\(", js.read_text(encoding="utf-8"), re.MULTILINE
        )
        dobles = sorted({n for n in nombres if nombres.count(n) > 1})
        if dobles:
            repetidas[js.name] = dobles
    assert repetidas == {}


def test_lo_radicado_cuenta_la_parte_sobre_el_todo():
    texto = (V2 / "v2-pantallas.js").read_text(encoding="utf-8")
    assert "pctDe(t.glosadas, t.facturas)" in texto
    assert "pctDe(m.glosadas, m.facturas)" in texto
