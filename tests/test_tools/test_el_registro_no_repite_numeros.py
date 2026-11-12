"""El registro de decisiones no repite un número (05-11-2026).

CASO REAL (04-11-2026). Dos chats anotaron a la misma hora la siguiente decisión
general, y las dos salieron G-42: «Un PR por fase» y «Lo que producen los bots
va a D:\\USUARIO CARTERA\\Documents\\<FRENTE> <fecha>». Con dos entradas del
mismo número, la regla de `CLAUDE.md` («lo que está en el registro no se vuelve
a preguntar: se hace») deja de servir, porque no se sabe a cuál de las dos
apunta un commit o una bitácora. La segunda pasó a G-46.

No era la primera vez: P-59, P-82 y P-140 también se definían dos veces, cada
una con dos preguntas distintas. El mismo 05-11 la segunda de cada par pasó a
P-171, P-172 y P-173. Primero se miró a cuál de las dos apuntaba cada cita en
el código, las pruebas y los documentos, y se cambiaron solo las de la
renumerada. Las bitácoras no se tocan: son lo que pasó.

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

#: Repetidas que todavía no se han renumerado (hoy, ninguna). Si un día se deja
#: una aquí a propósito, la prueba de abajo exige sacarla al arreglarla.
REPETIDAS_CONOCIDAS: set[str] = set()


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


def test_las_tres_p_repetidas_quedaron_con_numero_propio():
    """05-11-2026: la primera de cada par conserva el número; la segunda pasa al
    siguiente libre, y las citas que eran de ella la siguen."""
    texto = REGISTRO.read_text(encoding="utf-8")
    for numero, titulo in (
        ("P-59", "El párrafo de tarifa cuando la glosa ya trae su liquidación"),
        ("P-171", "¿Lo del 14-10 vale para todo lote"),
        ("P-82", "AXA: el valor de cada servicio para AXA (VR ENT)"),
        ("P-172", "Factura que no está en la hoja de Cartera"),
        ("P-140", "La CO-G05 cita entre comillas el art. 8"),
        ("P-173", "El art. 57 en una glosa de soportes a tiempo"),
    ):
        assert f"- **{numero} · {titulo}" in texto, numero
    # Las citas que eran de la renumerada.
    assert "**lo propuso Claude**; está en P-171." in texto  # el lote del Dispensario
    assert "lo confirme (P-172), vale lo de arriba" in texto  # COOSALUD, no AXA
    for doc in ("docs/CONTEXTO_COOSALUD.md", "tools/README_consolidar_coosalud.md"):
        assert "(P-172)" in (RAIZ / doc).read_text(encoding="utf-8"), doc
    for doc in ("tools/bateria_ia_casos_3.json", "docs/BATERIA_PRUEBA_IA_DIFICILES.md"):
        assert "cuál manda es la P-173" in (RAIZ / doc).read_text(encoding="utf-8"), doc


def test_el_p_200_de_la_papelera_es_ahora_p_201():
    """12-11-2026: dos PR que se fusionaron con 13 minutos de diferencia (#1140 y
    #1141) anotaron P-200, cada uno con su pregunta. Ninguno de los dos chats lo
    pudo ver antes: cada rama tenía un solo P-200. La primera conserva el número;
    la de «Papelera», que es la más nueva, pasó a P-201, y su cita la sigue."""
    texto = REGISTRO.read_text(encoding="utf-8")
    assert texto.count("- **P-200 ·") == 1
    assert "- **P-200 · Las baterías de prueba de la IA" in texto
    assert "- **P-201 · «Papelera»: lo que hay que decidir." in texto
    assert "nació como P-200 y ese mismo día pasó a P-201" in texto
    # La cita que era de la renumerada (está en la entrada de «Auditoría», P-198).
    assert "salió en su prueba está en P-201." in texto
