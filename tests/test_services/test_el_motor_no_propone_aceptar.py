"""El motor no propone aceptar nada (MG-25 y P-251, 26-11-2026).

Yesid, 24-11-2026: «desde el motor no vamos aceptar nada ni parcial ni nada». Y el
26-11-2026, cuando Claude volvió a plantear aceptar la diferencia de la Rx de tórax de la
HUS0000576192 (FAMISANAR): «el motor nunca va aceptar nada a menos que sea como dije las
de pertinencia que esas las contestan las doctoras y avances aceptan».

En esa misma factura, el recuadro «LA CUENTA DE LA TARIFA FAVORECE A LA ENTIDAD: LO DECIDE
EL AUDITOR» terminaba en «Decida si se acepta esa parte… El motor no recomienda defender
el 100 %». Lo mismo decían otros cuatro recuadros, el aviso de la tarifa SOAT del
contrato y el de la entidad sin contrato (MG-23). Ahora dicen que el escrito defiende
toda la glosa y qué revisar antes de radicar.

Las pruebas leen los textos que el motor puede mostrar (las cadenas del código, no los
comentarios), para que ninguno vuelva a pedir decidir si se acepta.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
MODULOS = [
    "app/services/glosa_service.py",
    "app/services/generador/tarifas.py",
    "app/services/tarifa_lookup_service.py",
    "app/services/soat_sin_contrato.py",
    "app/services/marcas_de_bloqueo.py",
]
#: Lo que proponía aceptar o dejar de defender.
PROHIBIDO = (
    "no recomienda defender",
    "decida si se acepta",
    "decida si acepta",
    "decida cuánto se defiende",
    "corresponde aceptar ese valor",
    "corresponde aceptar y vuelva",
    "escríbala en «valor aceptado»",
    "la decide el gestor",
)
MG25 = "El escrito defiende toda la glosa: desde el motor no se acepta nada (MG-25)."


def _textos(ruta: str) -> list[str]:
    """Las cadenas del módulo, como las arma Python (las partidas en varios renglones
    salen juntas). Sin docstrings ni comentarios."""
    arbol = ast.parse((RAIZ / ruta).read_text(encoding="utf-8"))
    docstrings = {
        id(n.body[0].value)
        for n in ast.walk(arbol)
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
        and n.body
        and isinstance(n.body[0], ast.Expr)
        and isinstance(getattr(n.body[0], "value", None), ast.Constant)
    }
    textos = []
    for n in ast.walk(arbol):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docstrings:
            textos.append(n.value)
        elif isinstance(n, ast.JoinedStr):
            textos.append("".join(v.value for v in n.values if isinstance(v, ast.Constant)))
    return textos


@pytest.mark.parametrize("ruta", MODULOS)
def test_ningun_texto_propone_aceptar(ruta):
    malos = [t for t in _textos(ruta) for p in PROHIBIDO if p in re.sub(r"\s+", " ", t).lower()]
    assert malos == [], f"{ruta}: {malos[:3]}"


def test_los_cinco_recuadros_dicen_que_el_escrito_defiende_todo():
    textos = " ".join(_textos("app/services/glosa_service.py"))
    for titulo in (
        "COBRO DOBLE SEÑALADO: ",
        "DIFERENCIA DE CANTIDADES ",
        "LA CUENTA DE LA TARIFA ",
        "LO OBJETADO SUPERA LA ",
        "LA TARIFA DEPENDE DE LA ",
    ):
        assert titulo in textos, titulo
    # Cada recuadro cierra con la frase; las cadenas vienen partidas en dos.
    fuente = (RAIZ / "app/services/glosa_service.py").read_text(encoding="utf-8")
    juntas = re.sub(r'"\s*\n\s*f?"', "", fuente)
    assert juntas.count("desde el motor no se acepta nada (MG-25).") >= 5


def test_el_aviso_de_la_cuenta_de_la_tarifa_no_pide_decidir():
    fuente = (RAIZ / "app/services/generador/tarifas.py").read_text(encoding="utf-8")
    juntas = re.sub(r'"\s*\n\s*"', "", fuente)
    assert "Antes de radicar, revise cómo sustentar el mayor valor." in juntas


def test_la_entidad_sin_contrato_tampoco_pide_decidir():
    from app.services import soat_sin_contrato as sc

    c = sc.la_cuenta(
        "890701",
        2026,
        "SE RECONOCEN TARIFAS SOAT EXPRESADAS EN UVB, CONFORME A LA NORMATIVIDAD VIGENTE "
        "(CIRCULAR 047 DE 2025) PARA LOS CASOS EN LOS QUE NO EXISTE RELACIÓN CONTRACTUAL "
        "VR FACTURADO $114.900 VR A RECONOCER $90.000 VR GLOSA $24.900",
    )
    texto = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", sc.aviso(c)))
    assert MG25 in texto
    assert "acepta la diferencia" not in texto.lower()
    _, sugerencia = sc.para_la_ia(c)
    assert "Defiende toda la glosa" in sugerencia and "mesa de conciliación" in sugerencia


def test_el_titulo_viejo_del_aviso_no_llega_al_papel():
    """Los escritos guardados antes del 26-11 traen el título de antes."""
    from app.utils.html_a_texto import quitar_cuadros_de_trabajo

    html = (
        "<p>ESE HUS NO ACEPTA LA GLOSA.</p>"
        '<div style="background:#fef3c7"><h4>DECIDA SI ACEPTA LA DIFERENCIA CON EL SOAT EN '
        "UVB</h4><p>Decida si acepta la diferencia antes de radicar.</p></div>"
    )
    limpio = quitar_cuadros_de_trabajo(html)
    assert "ESE HUS NO ACEPTA LA GLOSA" in limpio
    assert "DECIDA SI ACEPTA" not in limpio
