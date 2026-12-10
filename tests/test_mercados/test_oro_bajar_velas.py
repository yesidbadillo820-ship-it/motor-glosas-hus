"""bajar_velas.py: las velas de 1 minuto de Dukascopy para el banco de pruebas del script (04-12-2026). Sin red."""

from __future__ import annotations

import gzip
import io
import json
import re
from datetime import UTC, datetime
from pathlib import Path

import pytest

from mercados.oro.tradingview import bajar_velas as B
from mercados.oro.tradingview import mapa as M

MIN = 60_000
T0 = int(datetime(2026, 12, 7, 14, 0, tzinfo=UTC).timestamp() * 1000)  # un lunes de mercado


def _vela(k: int, precio: float = 4000.0) -> list[float]:
    return [T0 + k * MIN, precio, precio + 1.25, precio - 0.75, precio + 0.5, 12.0]


class _Respuesta(io.BytesIO):
    def __enter__(self) -> _Respuesta:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


def _servicio(tandas: dict[int, list[list[float]]], pedidos: list[str]):
    """Un Dukascopy de mentira: a cada pedido le contesta la tanda que empieza en su ``timestamp``."""

    def abrir(pedido, timeout: float) -> _Respuesta:
        pedidos.append(pedido.full_url)
        ts = int(re.search(r"timestamp=(\d+)", pedido.full_url).group(1))
        return _Respuesta(f"_callbacks____1({json.dumps(tandas.get(ts, []))});".encode())

    return abrir


def test_lee_la_respuesta_del_servicio():
    assert B.leer_jsonp("_callbacks____1([[1, 2.5, 3, 2, 2.75, 10]]);") == [
        [1, 2.5, 3, 2, 2.75, 10]
    ]
    assert B.leer_jsonp("_callbacks____1([]);") == []
    with pytest.raises(ValueError, match="no devolvió velas"):
        B.leer_jsonp("<html>Error 503</html>")


def test_baja_en_tandas_hasta_la_hora_pedida():
    pedidos: list[str] = []
    tandas = {T0: [_vela(k) for k in range(3)], T0 + 3 * MIN: [_vela(k) for k in range(3, 6)]}
    velas = B.bajar(T0, T0 + 4 * MIN, abrir=_servicio(tandas, pedidos), pausa=0)
    assert [v[0] for v in velas] == [T0 + k * MIN for k in range(5)]  # la de las 14:05 ya no
    assert len(pedidos) == 2
    # Lo único que sale hacia Dukascopy: el instrumento, el lado, el tamaño de la vela y la hora.
    assert pedidos[0] == B.URL.format(desde=T0)
    assert (
        "instrument=XAU/USD" in pedidos[0]
        and "offer_side=B" in pedidos[0]
        and "interval=1MIN" in pedidos[0]
    )


def test_si_el_servicio_no_avanza_no_se_queda_pidiendo():
    pedidos: list[str] = []

    def siempre_igual(pedido, timeout: float) -> _Respuesta:
        pedidos.append(pedido.full_url)
        return _Respuesta(f"_callbacks____1({json.dumps([_vela(0)])});".encode())

    assert [v[0] for v in B.bajar(T0, T0 + 100 * MIN, abrir=siempre_igual, pausa=0)] == [T0]
    assert len(pedidos) == 2
    # Y si no hay nada (fin de semana), un solo pedido.
    pedidos.clear()
    assert B.bajar(T0, T0 + 100 * MIN, abrir=_servicio({}, pedidos), pausa=0) == []
    assert len(pedidos) == 1


def test_agrega_al_archivo_sin_perder_las_que_tenia(tmp_path: Path):
    ruta = tmp_path / "velas.txt.gz"
    M.guardar_velas([_vela(k)[:5] for k in range(3)], ruta, "prueba")
    filas = B.agregar([_vela(2, 4010.0), _vela(3, 4011.0)], ruta)
    assert [f[0] for f in filas] == [T0 + k * MIN for k in range(4)]
    leidas = M.leer_velas(ruta)
    assert leidas == filas
    assert leidas[1] == [T0 + MIN, 4000.0, 4001.25, 3999.25, 4000.5]
    assert leidas[2][1] == 4010.0  # la que ya estaba queda con la nueva
    with gzip.open(ruta, "rt", encoding="utf-8") as f:
        encabezado = f.read().split("\n# ", 2)[:2]
    assert "freeserv.dukascopy.com" in encabezado[0]
    assert "de 07-12-2026 14:00 a 07-12-2026 14:03 UTC: 4 velas" in encabezado[1]


def test_el_programa_termina_en_0_1_o_2(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys):
    ruta = tmp_path / "velas.txt.gz"
    M.guardar_velas([_vela(k)[:5] for k in range(3)], ruta, "prueba")
    pedidos: list[tuple[int, int]] = []

    def bajar(desde: int, hasta: int) -> list[list[float]]:
        pedidos.append((desde, hasta))
        return [_vela(3), _vela(4)]

    monkeypatch.setattr(B, "bajar", bajar)
    assert B.main(["2026-12-07", "--archivo", str(ruta)]) == 0
    assert pedidos == [
        (T0 + 3 * MIN, int(datetime(2026, 12, 8, tzinfo=UTC).timestamp() * 1000) - MIN)
    ]
    assert len(M.leer_velas(ruta)) == 5
    assert "2 velas nuevas" in capsys.readouterr().out
    assert B.main(["2026-12-06", "--archivo", str(ruta)]) == 1  # el archivo ya pasa de ese día
    monkeypatch.setattr(B, "bajar", lambda desde, hasta: [])
    assert B.main(["2026-12-09", "--archivo", str(ruta)]) == 1

    def sin_red(desde: int, hasta: int) -> list[list[float]]:
        raise OSError("sin red")

    monkeypatch.setattr(B, "bajar", sin_red)
    assert B.main(["2026-12-09", "--archivo", str(ruta)]) == 2
    assert B.main(["--archivo", str(tmp_path / "no_esta.txt.gz")]) == 2
