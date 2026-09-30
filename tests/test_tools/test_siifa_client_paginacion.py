"""Pruebas del recorrido de páginas del listado de SIIFA.

La falla que cuidan: una descarga que se corta a mitad de camino —tope de
consultas, una página vacía— se entregaba en silencio como si fuera completa,
y el informe se guardaba con el nombre bueno. Con Socorro (68.839 seguimientos)
bastaba UN timeout para que la tanda bajara a 25 y el tope fijo de 2.000
consultas dejara afuera 1.364 registros sin ningún aviso.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

import siifa_client as sc  # noqa: E402
from siifa_client import SiifaApiError, SiifaClient  # noqa: E402


def _servidor(total: int, vacia_en: int | None = None, falla_en: int | None = None):
    """Imita GET /api/SeguimientoFactura/List con `total` registros."""
    estado = {"fallo": False}

    def _request(metodo, ruta, params=None, **_kw):
        pagina = params["NumeroPagina"]
        tam = params["RegistrosPorPagina"]
        if falla_en is not None and pagina == falla_en and not estado["fallo"]:
            estado["fallo"] = True
            raise SiifaApiError(500, "Execution Timeout Expired")
        inicio = (pagina - 1) * tam
        filas = [{"idSeguimientoFactura": i + 1} for i in range(inicio, min(inicio + tam, total))]
        if vacia_en is not None and pagina >= vacia_en:
            filas = []
        return {"resultado": filas, "totalRegistros": total}

    return _request


@pytest.fixture
def cliente():
    c = SiifaClient()
    yield c
    c.close()


def test_un_recorrido_completo_trae_todo(cliente, monkeypatch):
    monkeypatch.setattr(cliente, "_request", _servidor(1_234))

    ids = [f["idSeguimientoFactura"] for f in cliente.listar_seguimientos(registros_por_pagina=50)]

    assert len(ids) == 1_234
    assert len(set(ids)) == 1_234


def test_una_pagina_vacia_a_mitad_de_camino_no_pasa_por_completa(cliente, monkeypatch):
    monkeypatch.setattr(cliente, "_request", _servidor(1_000, vacia_en=5))

    with pytest.raises(SiifaApiError) as err:
        list(cliente.listar_seguimientos(registros_por_pagina=50))

    assert err.value.status_code == 0
    assert "200 de 1000" in str(err.value)


def test_el_tope_de_consultas_crece_con_el_tamano_del_informe(cliente, monkeypatch):
    """Con la tanda achicada, 68.839 registros piden más de 2.000 consultas.
    El tope es un seguro contra bucles, no puede cortar un informe legítimo."""
    monkeypatch.setattr(sc, "MAX_PAGINAS", 20)
    monkeypatch.setattr(cliente, "_request", _servidor(1_500, falla_en=3))

    ids = [f["idSeguimientoFactura"] for f in cliente.listar_seguimientos(registros_por_pagina=50)]

    assert len(ids) == 1_500
    assert len(set(ids)) == 1_500


def test_contar_seguimientos_pide_un_solo_registro(cliente, monkeypatch):
    pedidos = []

    def _request(metodo, ruta, params=None, **_kw):
        pedidos.append(params)
        return {"resultado": [{"idSeguimientoFactura": 1}], "totalRegistros": 68_839}

    monkeypatch.setattr(cliente, "_request", _request)

    assert cliente.contar_seguimientos(tipo_seguimiento="GLOSA") == 68_839
    assert pedidos == [{"NumeroPagina": 1, "RegistrosPorPagina": 1, "TipoSeguimiento": "GLOSA"}]


def test_las_filas_repetidas_no_cuentan_como_traidas(cliente, monkeypatch):
    """Si la EPS carga glosas mientras se baja y la lista (de la más nueva a
    la más vieja) se corre, llegan filas repetidas. Contarlas como traídas
    terminaba el recorrido «completo» con las glosas nuevas por fuera."""
    estado = {"nuevas": 0}

    def _request(metodo, ruta, params=None, **_kw):
        pagina, tam = params["NumeroPagina"], params["RegistrosPorPagina"]
        if pagina == 2:
            estado["nuevas"] = 30  # llegan 30 glosas nuevas al frente
        total = 1_000 + estado["nuevas"]
        ids = list(range(total, 0, -1))  # de la más nueva a la más vieja
        inicio = (pagina - 1) * tam
        filas = [{"idSeguimientoFactura": i} for i in ids[inicio : inicio + tam]]
        return {"resultado": filas, "totalRegistros": total}

    monkeypatch.setattr(cliente, "_request", _request)

    with pytest.raises(SiifaApiError) as err:
        list(cliente.listar_seguimientos(registros_por_pagina=50))

    assert err.value.status_code == 0
