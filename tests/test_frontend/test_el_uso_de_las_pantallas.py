"""La página avisa qué pantalla se abrió, y Diagnóstico lo muestra (09-11-2026, PN-26).

Lo que se cuida: que el aviso vaya en cada pantalla (también las que se abren
en su marco y la pre-auditoría, que abre en su página), que no cuente dos veces
lo mismo por volver a pintar, que nunca mande el nombre de nadie y que, si
falla, la página ni se entere.
"""

from __future__ import annotations

from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
BASE = (RAIZ / "static" / "v2" / "v2-base.js").read_text(encoding="utf-8")
MARCOS = (RAIZ / "static" / "v2" / "v2-embebidas.js").read_text(encoding="utf-8")
CLASICA = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")


def _contar() -> str:
    i = BASE.index("V2.contarUso = function (id) {")
    return BASE[i : BASE.index("\n  };", i)]


def test_cada_pantalla_abierta_avisa_una_vez():
    mostrar = BASE[BASE.index("function mostrarLaDeLaDireccion() {") :][:1400]
    assert "marcarEnElMenu(d.id);\n    V2.contarUso(d.id);" in mostrar
    # Las de siempre que cambian por dentro (un «Responder»), también.
    assert "V2.marcarEnElMenu(datos.id);\n      V2.contarUso(datos.id);" in MARCOS
    # La pre-auditoría abre en su página: cuenta al hacer clic.
    assert "nav.querySelectorAll('[data-cuenta]')" in BASE
    # Volver a pintar la misma pantalla (cambiar la entidad) no cuenta.
    assert "id === ultimaContada" in _contar()


def test_el_aviso_solo_lleva_la_pantalla_y_no_molesta_si_falla():
    contar = _contar()
    assert "body: JSON.stringify({ pantalla: id })" in contar
    assert "sesion.nombre" not in contar and "hus_user" not in contar
    assert ".catch(function () {})" in contar and "keepalive: true" in contar
    # No usa api(): ese cierra la sesión o abre ventanas según la respuesta.
    assert "api(" not in contar


def test_diagnostico_muestra_que_pantallas_se_usan():
    assert 'onclick="cargarUsoPantallas()"' in CLASICA
    assert '<div id="diag-uso"' in CLASICA
    cargar = CLASICA[CLASICA.index("async function cargarUsoPantallas(dias){") :][:900]
    assert (
        "fetch('/uso/pantallas?dias=' + encodeURIComponent(dias), { headers: authH() })" in cargar
    )
    pintar = CLASICA[CLASICA.index("function renderUsoPantallas(d){") :][:6000]
    # Con los nombres del menú de la página principal, y lo que nadie abrió.
    assert "_menuDeLaPaginaPrincipal()" in pintar and "Nadie las abrió en estos días" in pintar
    # Las fechas sin pasar por la zona horaria (en Bogotá, new Date('2026-11-09') es el 8).
    assert "_diaDeIso(d.desde)" in pintar and "new Date(" not in pintar
