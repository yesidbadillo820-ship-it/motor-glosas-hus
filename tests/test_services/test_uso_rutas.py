"""F8 · el contador de uso de las rutas del motor (plan único, 02-12-2026).

El plan: «las rutas ordenadas por uso real: cuántas veces se llamó en 30 días y cuáles
nunca». Lo que se cuida:
  · cuenta la plantilla de la ruta (`/notas-privadas/{glosa_id}`), nunca la dirección con
    el número; lo que no es del API (una dirección que no existe) no se cuenta;
  · pasa por el motor de verdad: todas las capas dejan ver la ruta al cronómetro;
  · un HEAD es la misma ruta que su GET;
  · la base suma (llamar otra vez no crea otro renglón) y, si falla, la cuenta vuelve a la
    memoria y se dice en el registro;
  · el hilo escribe cada tanto y, al cerrar, guarda lo que falte;
  · el arranque del motor lo enciende y el cierre lo apaga.
"""

from __future__ import annotations

import time
from datetime import date

import pytest
from fastapi.routing import APIRoute
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from starlette.routing import Mount

from app.models.db import UsoRutaRecord
from app.services import uso_rutas

DIA = date(2026, 12, 2)
NUMERO = "987654321"


@pytest.fixture(autouse=True)
def _limpio():
    """Cada prueba empieza sin cuentas en memoria y sin el hilo encendido."""
    uso_rutas.detener(lambda: (_ for _ in ()).throw(RuntimeError("sin base")))
    uso_rutas._pendientes.clear()
    yield
    uso_rutas._parar.set()
    hilo = uso_rutas._hilo[0]
    if hilo is not None:
        hilo.join(timeout=5)
    uso_rutas._hilo[0] = None
    uso_rutas._pendientes.clear()


def _fabrica(tmp_path, con_tabla: bool = True):
    motor = create_engine(f"sqlite:///{(tmp_path / 'motor.db').as_posix()}")
    if con_tabla:
        UsoRutaRecord.__table__.create(motor)
    return motor, sessionmaker(bind=motor)


def _filas(motor) -> list[tuple]:
    with motor.connect() as c:
        return [
            tuple(f)
            for f in c.execute(
                text("SELECT fecha, metodo, ruta, veces FROM uso_rutas ORDER BY metodo, ruta")
            )
        ]


class _Peticion:
    def __init__(self, route, method: str = "GET"):
        self.scope = {} if route is None else {"route": route}
        self.method = method


# ── Qué se cuenta ─────────────────────────────────────────────────────────


def test_suma_por_dia_metodo_y_plantilla_y_el_head_es_el_get():
    uso_rutas.anotar("get", "/notas-privadas/{glosa_id}", DIA)
    uso_rutas.anotar("GET", "/notas-privadas/{glosa_id}", DIA)
    uso_rutas.anotar("HEAD", "/notas-privadas/{glosa_id}", DIA)
    uso_rutas.anotar("POST", "/notas-privadas/{glosa_id}", DIA)
    assert uso_rutas.pendiente() == {
        (DIA, "GET", "/notas-privadas/{glosa_id}"): 3,
        (DIA, "POST", "/notas-privadas/{glosa_id}"): 1,
    }


def test_solo_las_rutas_del_api_tienen_plantilla():
    def _vista():
        return None

    ruta = APIRoute("/glosas/{glosa_id}", _vista, methods=["GET"])
    assert uso_rutas.plantilla_de(_Peticion(ruta)) == "/glosas/{glosa_id}"
    assert uso_rutas.plantilla_de(_Peticion(Mount("/static", routes=[]))) is None
    assert uso_rutas.plantilla_de(_Peticion(None)) is None

    uso_rutas.anotar_peticion(_Peticion(None))
    uso_rutas.anotar_peticion(_Peticion(Mount("/static", routes=[])))
    assert uso_rutas.pendiente() == {}


def test_el_motor_cuenta_la_plantilla_y_nunca_el_numero():
    """La prueba de verdad: una petición al motor completo, con todas sus capas. Sin
    sesión la ruta contesta 401, pero ya la había escogido el motor: cuenta igual."""
    from fastapi.testclient import TestClient

    from app.main import app

    cliente = TestClient(app)
    r = cliente.get(f"/notas-privadas/{NUMERO}")
    assert r.status_code in (401, 403)
    cliente.get(f"/esta-direccion-no-existe-{NUMERO}")

    contado = uso_rutas.pendiente()
    claves = {(m, ruta) for (_, m, ruta) in contado}
    assert ("GET", "/notas-privadas/{glosa_id}") in claves
    assert not any(NUMERO in ruta for (_, _, ruta) in contado), contado
    assert not any("no-existe" in ruta for (_, _, ruta) in contado), contado


# ── La base ───────────────────────────────────────────────────────────────


def test_volcar_escribe_y_otra_vez_suma_en_el_mismo_renglon(tmp_path):
    motor, fabrica = _fabrica(tmp_path)
    uso_rutas.anotar("GET", "/glosas/{glosa_id}", DIA)
    uso_rutas.anotar("GET", "/glosas/{glosa_id}", DIA)
    uso_rutas.anotar("POST", "/uso/pantalla", DIA)
    assert uso_rutas.volcar(fabrica) == 3
    assert uso_rutas.pendiente() == {}

    uso_rutas.anotar("GET", "/glosas/{glosa_id}", DIA)
    assert uso_rutas.volcar(fabrica) == 1
    assert _filas(motor) == [
        ("2026-12-02", "GET", "/glosas/{glosa_id}", 3),
        ("2026-12-02", "POST", "/uso/pantalla", 1),
    ]
    assert uso_rutas.volcar(fabrica) == 0  # sin nada nuevo, no toca la base


def test_si_la_base_falla_la_cuenta_vuelve_y_se_dice(tmp_path, monkeypatch):
    motor, fabrica = _fabrica(tmp_path, con_tabla=False)
    avisos: list[str] = []
    monkeypatch.setattr(uso_rutas.logger, "warning", avisos.append)

    uso_rutas.anotar("GET", "/glosas/{glosa_id}", DIA)
    uso_rutas.anotar("GET", "/glosas/{glosa_id}", DIA)
    assert uso_rutas.volcar(fabrica) == 0
    assert uso_rutas.pendiente() == {(DIA, "GET", "/glosas/{glosa_id}"): 2}
    assert len(avisos) == 1 and "uso de las rutas" in avisos[0]

    # Mientras tanto llega otra llamada; cuando la base vuelve, no se pierde ninguna.
    uso_rutas.anotar("GET", "/glosas/{glosa_id}", DIA)
    UsoRutaRecord.__table__.create(motor)
    assert uso_rutas.volcar(fabrica) == 3
    assert _filas(motor) == [("2026-12-02", "GET", "/glosas/{glosa_id}", 3)]


# ── El hilo ───────────────────────────────────────────────────────────────


def _esperar(condicion, segundos: float = 5.0) -> bool:
    fin = time.monotonic() + segundos
    while time.monotonic() < fin:
        if condicion():
            return True
        time.sleep(0.02)
    return False


def test_el_hilo_escribe_cada_tanto_y_al_detener_guarda_lo_que_falta(tmp_path, monkeypatch):
    motor, fabrica = _fabrica(tmp_path)
    monkeypatch.setattr(uso_rutas, "VOLCAR_CADA_SEGUNDOS", 0.05)

    uso_rutas.arrancar(fabrica)
    uso_rutas.arrancar(fabrica)  # dos arranques, un solo hilo
    vivos = [h for h in __import__("threading").enumerate() if h.name == "uso-rutas"]
    assert len(vivos) == 1

    uso_rutas.anotar("GET", "/glosas/{glosa_id}", DIA)
    assert _esperar(lambda: _filas(motor) == [("2026-12-02", "GET", "/glosas/{glosa_id}", 1)])

    # Lo que llega justo antes de cerrar lo guarda el cierre.
    monkeypatch.setattr(uso_rutas, "VOLCAR_CADA_SEGUNDOS", 3600)
    uso_rutas._parar.set()
    uso_rutas._hilo[0].join(timeout=5)
    uso_rutas.anotar("GET", "/glosas/{glosa_id}", DIA)
    assert uso_rutas.detener(fabrica) == 1
    assert uso_rutas._hilo[0] is None
    assert _filas(motor) == [("2026-12-02", "GET", "/glosas/{glosa_id}", 2)]


def test_sin_el_arranque_del_motor_no_se_escribe_nada(tmp_path, monkeypatch):
    """En las pruebas (y sin el arranque) se cuenta en memoria, pero la base no se toca."""
    motor, fabrica = _fabrica(tmp_path)
    monkeypatch.setattr(uso_rutas, "VOLCAR_CADA_SEGUNDOS", 0.01)
    uso_rutas.anotar("GET", "/glosas/{glosa_id}", DIA)
    time.sleep(0.1)
    assert _filas(motor) == []
    assert uso_rutas.pendiente() == {(DIA, "GET", "/glosas/{glosa_id}"): 1}


def test_el_arranque_del_motor_lo_enciende_y_el_cierre_lo_apaga(monkeypatch):
    """El cableado de app/arranque/ciclo.py, con el arranque de verdad."""
    from fastapi.testclient import TestClient

    from app.main import app

    llamadas: list[str] = []
    monkeypatch.setattr(uso_rutas, "arrancar", lambda *a, **k: llamadas.append("arrancar"))
    monkeypatch.setattr(uso_rutas, "detener", lambda *a, **k: llamadas.append("detener") or 0)
    with TestClient(app):
        assert llamadas == ["arrancar"]
    assert llamadas == ["arrancar", "detener"]
