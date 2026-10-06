"""La pantalla de Objeciones DGH muestra los avisos del lote.

CASO REAL (06-10-2026). Yesid pasó el lote de MUTUAL del 24-09 por el botón y
el Excel no daba lo mismo que el de MUTUAL: faltaban $357.700. Lo encontró
sumando a mano. El servidor ya devolvía una lista `avisos` (glosa por encima
de lo facturado, lote que el DGH no recibe entero, y desde hoy la doble glosa
con la diferencia exacta), pero `objPintar` nunca la pintaba: el auditor no
veía ninguno.

QUÉ CUIDA ESTA PRUEBA. Que `objPintar` lea `d.avisos`, los escape antes de
pintarlos (vienen del archivo de la entidad) y los ponga en la tarjeta del
resultado, junto a las reglas.
"""

from __future__ import annotations

from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
INDEX = RAIZ / "static" / "index.html"


def _funcion(nombre: str) -> str:
    """El cuerpo de una función del `index.html`, hasta la siguiente."""
    texto = INDEX.read_text(encoding="utf-8")
    ini = texto.index(f"function {nombre}(")
    sig = texto.find("\nfunction ", ini + 1)
    return texto[ini : sig if sig != -1 else ini + 6000]


def test_objpintar_lee_los_avisos_del_lote():
    cuerpo = _funcion("objPintar")
    assert "d.avisos" in cuerpo, (
        "objPintar no lee d.avisos: el servidor manda los avisos del lote y la "
        "pantalla no los muestra."
    )


def test_los_avisos_se_escapan_antes_de_pintarlos():
    cuerpo = _funcion("objPintar")
    assert "d.avisos.map(objEsc)" in cuerpo, (
        "Los avisos traen texto del archivo de la entidad: hay que pasarlos por "
        "objEsc antes de meterlos en el HTML."
    )


def test_los_avisos_van_en_la_tarjeta_del_resultado():
    cuerpo = _funcion("objPintar")
    assert "+ reglas\n    + avisos" in cuerpo, (
        "Los avisos tienen que quedar en la tarjeta del resultado, debajo de las "
        "reglas verificadas, donde el auditor mira antes de descargar."
    )
