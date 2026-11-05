"""El registro de decisiones no repite un número (05-11-2026).

CASO REAL (04-11-2026). Dos chats anotaron a la misma hora la siguiente decisión
general, y las dos salieron G-42: «Un PR por fase» y «Lo que producen los bots
va a D:\\USUARIO CARTERA\\Documents\\<FRENTE> <fecha>». Con dos entradas del
mismo número, la regla de `CLAUDE.md` («lo que está en el registro no se vuelve
a preguntar: se hace») deja de servir, porque no se sabe a cuál de las dos
apunta un commit o una bitácora. La segunda pasó a G-46.

No era la primera vez: P-59, P-82 y P-140 también se definen dos veces, cada
una con dos preguntas distintas. Esas tres quedan anotadas abajo hasta que se
renumeren, porque otros archivos las citan (pruebas y bitácoras) y hay que ver
a cuál apunta cada cita.

Lo que se cuida acá: cada número (G-, PN-, RF-, P-, CO-…) se define una sola
vez en `docs/DECISIONES_DEL_AUDITOR.md`. Una repetida nueva pone el gate en
ROJO, y así se ve el mismo día, no semanas después.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
REGISTRO = RAIZ / "docs" / "DECISIONES_DEL_AUDITOR.md"
# Una entrada del registro: «- **G-42 · …», al comienzo del renglón.
_DEFINICION = re.compile(r"^- \*\*([A-Z]{1,4}-\d+) ·", re.MULTILINE)

#: Repetidas desde antes del 05-11-2026. Cuando se renumere una, sale de aquí.
REPETIDAS_CONOCIDAS = {"P-59", "P-82", "P-140"}


def _repetidas(texto: str) -> set[str]:
    cuenta = Counter(_DEFINICION.findall(texto))
    return {numero for numero, veces in cuenta.items() if veces > 1}


def test_ningun_numero_nuevo_se_repite():
    nuevas = _repetidas(REGISTRO.read_text(encoding="utf-8")) - REPETIDAS_CONOCIDAS
    assert not nuevas, (
        f"Estos números se definen más de una vez en el registro de decisiones: "
        f"{sorted(nuevas)}. Dos chats tomaron el mismo número: el más nuevo pasa al "
        "siguiente libre, con una línea que diga cómo se llamaba antes."
    )


def test_la_lista_de_repetidas_conocidas_no_miente():
    """Si una de las conocidas ya se arregló, tiene que salir de la lista."""
    arregladas = REPETIDAS_CONOCIDAS - _repetidas(REGISTRO.read_text(encoding="utf-8"))
    assert not arregladas, f"Ya no se repiten: {sorted(arregladas)}. Sáquelas de la lista."


def test_encuentra_una_repetida():
    """La prueba de arriba de verdad ve un número repetido (registro inventado)."""
    texto = "- **G-1 · Uno.**\n- **G-2 · Dos.**\n  - **G-1 · nota, no cuenta**\n- **G-2 · Otra.**\n"
    assert _repetidas(texto) == {"G-2"}


def test_el_g_42_de_las_carpetas_de_los_bots_es_ahora_g_46():
    texto = REGISTRO.read_text(encoding="utf-8")
    assert texto.count("- **G-42 ·") == 1
    assert "- **G-42 · Un PR por fase" in texto
    assert "- **G-46 · Lo que producen los bots va a" in texto
    # Las cuatro (G-43 a G-46) quedaron en la sección 1, antes de «Ya no se hace».
    ya_no = texto.index("### Ya no se hace")
    for n in ("G-43", "G-44", "G-45", "G-46"):
        assert texto.index(f"- **{n} ·") < ya_no, n
