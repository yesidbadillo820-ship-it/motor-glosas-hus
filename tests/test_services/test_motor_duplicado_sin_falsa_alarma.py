"""«Hay 2 motores peleando por el mismo puerto» solo cuando de verdad son dos.

POR QUÉ EXISTE (C1 del plan del fin de semana, 27-11-2026). El arranque avisaba
[MOTOR-DUPLICADO] si veía dos procesos del motor con el mismo `--port`. Pero un motor
que se está cerrando sigue vivo unos segundos después de soltar el puerto, y el
autodespliegue levanta el nuevo en ese rato: los dos tienen `--port 8080` en su línea
de comando, uno solo atiende, y el aviso decía que se peleaban. Y en Windows dos
uvicorn no pueden escuchar en el mismo puerto (WinError 10048, visto el 04-08-2026).

Ahora un proceso cuenta como motor solo si está vivo, es un motor y escucha en su
puerto (él o uno de sus hijos: con `--reload`, el que escucha es el hijo). Si no se
puede comprobar (permisos), cuenta como antes: no se esconde un duplicado de verdad.

No hay navegador ni procesos de verdad: psutil se imita.
"""

from __future__ import annotations

import sys
import types

import pytest

from app.services import motor_proceso as mp

MOTOR_8080 = ["python", "-m", "uvicorn", "app.main:app", "--port", "8080"]


class _SinPermiso(Exception):
    pass


class _Proc:
    def __init__(self, pid, ppid, cmdline, escucha=(), hijos=(), sin_permiso=False):
        self.pid = pid
        self.info = {
            "pid": pid,
            "ppid": ppid,
            "cmdline": cmdline,
            "create_time": 1_764_000_000 + pid,
        }
        self._escucha = list(escucha)
        self._hijos = list(hijos)
        self._sin_permiso = sin_permiso

    def net_connections(self, kind="inet"):
        if self._sin_permiso:
            raise _SinPermiso("acceso denegado")
        return [
            types.SimpleNamespace(laddr=types.SimpleNamespace(port=p), status="LISTEN")
            for p in self._escucha
        ]

    def children(self, recursive=True):
        return self._hijos


def _psutil(procesos):
    falso = types.ModuleType("psutil")
    por_pid = {p.pid: p for p in procesos}
    for p in procesos:
        for h in p._hijos:
            por_pid.setdefault(h.pid, h)
    falso.process_iter = lambda attrs=None: list(procesos)
    falso.Process = lambda pid: por_pid[pid]
    falso.CONN_LISTEN = "LISTEN"
    falso.NoSuchProcess = LookupError
    falso.AccessDenied = _SinPermiso
    return falso


@pytest.fixture
def maquina(monkeypatch):
    monkeypatch.setattr(mp, "_mi_cadena", lambda: {999})
    monkeypatch.setattr(mp, "claves_desajustadas", lambda *a, **k: [])
    monkeypatch.setattr(mp, "huella", lambda: {"pid": 999, "arrancado_en": None})

    def poner(procesos):
        monkeypatch.setitem(sys.modules, "psutil", _psutil(procesos))

    return poner


def test_el_que_se_esta_cerrando_no_cuenta(maquina):
    """El viejo sigue vivo con `--port 8080` pero ya soltó el puerto: no se pelean."""
    maquina([_Proc(10, 1, MOTOR_8080), _Proc(20, 1, MOTOR_8080, escucha=[8080])])
    assert [m["pid"] for m in mp.motores_vivos()] == [20]
    assert mp.estado_motor()["estado"] != "error"


def test_dos_que_escuchan_en_el_mismo_puerto_si_es_duplicado(maquina):
    maquina([_Proc(10, 1, MOTOR_8080, escucha=[8080]), _Proc(20, 1, MOTOR_8080, escucha=[8080])])
    est = mp.estado_motor()
    assert est["estado"] == "error" and "mismo puerto" in est["mensaje"]


def test_con_reload_escucha_el_hijo(maquina):
    hijo = _Proc(
        11, 10, ["python", "-c", "from multiprocessing.spawn import spawn_main"], escucha=[8080]
    )
    maquina([_Proc(10, 1, MOTOR_8080, hijos=[hijo])])
    assert [m["pid"] for m in mp.motores_vivos()] == [10]


def test_si_no_se_puede_mirar_el_puerto_cuenta_como_antes(maquina):
    maquina([_Proc(10, 1, MOTOR_8080, sin_permiso=True), _Proc(20, 1, MOTOR_8080, escucha=[8080])])
    assert sorted(m["pid"] for m in mp.motores_vivos()) == [10, 20]
