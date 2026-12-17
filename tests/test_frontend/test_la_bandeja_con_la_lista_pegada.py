"""La Bandeja con una lista de facturas pegada, en la pantalla (E1 del lote, 16-12-2026).

El motor se prueba en tests/test_api/test_la_bandeja_con_la_lista_pegada.py. Aquí, que la
página nueva tenga el botón, que la lista viaje en la dirección, en la lista, en las cifras
de las pestañas y en la ubicación de una glosa, que la franja diga qué pasó con cada
factura, y que el navegador lea la lista igual que el motor.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from app.services.bandeja_glosas import MAX_FACTURAS_PEGADAS, facturas_de_la_lista

RAIZ = Path(__file__).resolve().parents[2]
BANDEJA = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")


def _funcion(nombre: str) -> str:
    i = BANDEJA.index(f"  function {nombre}(")
    return BANDEJA[i : BANDEJA.index("\n  }\n", i) + 4]


def test_el_boton_esta_junto_a_bajar_la_lista():
    assert 'id="bj-pegar"' in BANDEJA and "Pegar facturas</button>" in BANDEJA
    assert "pegarFacturas(cont);" in _funcion("mostrar")


def test_la_lista_viaja_en_la_direccion_y_en_cada_pedido():
    assert "p.set('facturas', filtros.facturas)" in _funcion("direccion")
    assert "filtros.facturas = facturasDeLaLista(params.get('facturas')" in _funcion(
        "leerLaDireccion"
    )
    # La lista, la página de una glosa y el CSV salen de rutaDeLaLista.
    assert "'&facturas=' + encodeURIComponent(filtros.facturas)" in _funcion("rutaDeLaLista")
    assert "'&facturas=' + encodeURIComponent(filtros.facturas)" in _funcion("cargarCifras")


def test_la_franja_dice_que_paso_con_cada_factura():
    f = _funcion("pintarListaPegada")
    for texto in (
        "en esta pestaña",
        "en otra pestaña o con otro filtro",
        "en la bandeja",
        "Quitar la lista",
        "Cambiar la lista",
        "Copiar las que no están",
    ):
        assert texto in f, texto
    assert "pintarListaPegada(cont, d.lista_pegada);" in _funcion("cargarLista")


def test_sin_resultados_dice_que_hay_un_filtro():
    assert "filtros.facturas" in _funcion("vacioDeLaLista")


def test_el_tope_es_el_mismo_del_motor():
    assert f"var MAX_FACTURAS_PEGADAS = {MAX_FACTURAS_PEGADAS};" in BANDEJA


@pytest.mark.skipif(shutil.which("node") is None, reason="sin Node en este equipo")
def test_el_navegador_lee_la_lista_igual_que_el_motor():
    pegado = (
        "HUS0000585496\r\nhus582761, 585496; HUS-585335\tHUS_580254 FACTURA 16/12/2026 "
        "18.992.698 123 99999999999 " + " ".join(str(600000 + i) for i in range(400))
    )
    guion = (
        _funcion("facturasDeLaLista").replace("  function", "function")
        + f"\nvar MAX_FACTURAS_PEGADAS = {MAX_FACTURAS_PEGADAS};"
        + f"\nprocess.stdout.write(JSON.stringify(facturasDeLaLista({json.dumps(pegado)})));"
    )
    salida = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=30, check=True
    )
    assert json.loads(salida.stdout) == facturas_de_la_lista(pegado)
