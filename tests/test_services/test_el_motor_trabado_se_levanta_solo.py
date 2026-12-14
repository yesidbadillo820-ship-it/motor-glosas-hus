"""Si el motor se traba, deja dicho dónde y se cierra para que lo levanten.

14-10-2026. Yesid: «ES LO QUE DIGO QUE LA PAGINA SE ME ESTA CAYENDO A CADA
RATO». A las 4:57 p. m. el motor tenía el puerto 8080 abierto pero no
contestaba ni /health: su bucle estaba parado. La página siguió caída hasta
que se cerró el motor a mano, y nada decía qué lo había parado.

Estas pruebas arman un motor de mentira en otro proceso, lo traban a
propósito y comprueban que:
  - a los pocos segundos el proceso se cierra solo (el vigilante del PC lo
    levanta en 5 s);
  - el registro dice en qué función estaba parado;
  - eso pasa también cuando lo que traba es una expresión regular, que no
    suelta a Python mientras corre;
  - un motor que sí atiende no se cierra ni deja registro.
"""

from __future__ import annotations

import os
import subprocess
import sys
import textwrap
import time
from pathlib import Path

import pytest

from app.services import vigia_del_bucle as vigia

RAIZ = Path(__file__).resolve().parents[2]

_MOTOR_DE_MENTIRA = textwrap.dedent(
    """
    import asyncio, re, sys, time
    from pathlib import Path
    sys.path.insert(0, sys.argv[1])
    from app.services import vigia_del_bucle as vigia

    def descargar_el_excel_que_se_traba():
        time.sleep(60)

    def regex_que_no_suelta():
        re.match(r"(a+)+$", "a" * 60 + "b")

    async def principal(modo):
        vigia.arrancar(archivo=Path(sys.argv[2]), trabado_s=1.5, latido_s=0.1, forzar=True)
        await asyncio.sleep(0.5)
        if modo == "sueno":
            descargar_el_excel_que_se_traba()
        elif modo == "regex":
            regex_que_no_suelta()
        else:
            for _ in range(30):
                await asyncio.sleep(0.1)
            vigia.detener()

    asyncio.run(principal(sys.argv[3]))
    """
)


def _correr(tmp_path: Path, modo: str) -> tuple[int, float, str]:
    guion = tmp_path / "motor_de_mentira.py"
    guion.write_text(_MOTOR_DE_MENTIRA, encoding="utf-8")
    registro = tmp_path / "bucle_trabado.log"
    env = {
        k: v for k, v in os.environ.items() if k not in ("VIGIA_DEL_BUCLE", "DISABLE_SCHEDULERS")
    }
    inicio = time.monotonic()
    p = subprocess.run(
        [sys.executable, "-I", str(guion), str(RAIZ), str(registro), modo],
        capture_output=True,
        text=True,
        timeout=50,
        env=env,
    )
    texto = registro.read_text(encoding="utf-8", errors="replace") if registro.exists() else ""
    return p.returncode, time.monotonic() - inicio, texto


@pytest.mark.parametrize(
    "modo,funcion",
    [("sueno", "descargar_el_excel_que_se_traba"), ("regex", "regex_que_no_suelta")],
)
def test_el_motor_trabado_dice_donde_y_se_cierra(tmp_path, modo, funcion):
    codigo, segundos, registro = _correr(tmp_path, modo)
    assert codigo != 0, "el motor trabado no se cerró: el vigilante nunca lo levantaría"
    assert segundos < 30, f"tardó {segundos:.0f} s en cerrarse"
    assert "Timeout" in registro
    assert funcion in registro, registro


def test_el_motor_que_atiende_no_se_cierra_ni_deja_registro(tmp_path):
    codigo, _, registro = _correr(tmp_path, "atiende")
    assert codigo == 0
    assert registro == ""


def test_al_arrancar_aparta_la_trabada_anterior_con_su_hora(tmp_path):
    archivo = tmp_path / "bucle_trabado.log"
    archivo.write_text("Timeout (0:01:30)!\nThread 0x1 ...\n", encoding="utf-8")
    destino = vigia.guardar_la_trabada_anterior(archivo)
    assert destino is not None and destino.exists() and not archivo.exists()
    assert destino.name.startswith("bucle_trabado_") and destino.suffix == ".log"
    assert "Timeout" in destino.read_text(encoding="utf-8")


def test_un_registro_vacio_no_es_una_trabada(tmp_path):
    archivo = tmp_path / "bucle_trabado.log"
    archivo.write_text("", encoding="utf-8")
    assert vigia.guardar_la_trabada_anterior(archivo) is None
    assert archivo.exists()
    assert vigia.guardar_la_trabada_anterior(tmp_path / "no_existe.log") is None


def test_solo_cuida_al_servidor_de_verdad(monkeypatch):
    # Bajo pytest nunca: una prueba lenta no puede tumbar la batería.
    assert vigia.activo() is False
    monkeypatch.setitem(sys.modules, "pytest", None)
    del sys.modules["pytest"]
    monkeypatch.delenv("VIGIA_DEL_BUCLE", raising=False)
    monkeypatch.delenv("DISABLE_SCHEDULERS", raising=False)
    assert vigia.activo() is True
    monkeypatch.setenv("DISABLE_SCHEDULERS", "1")  # arneses y batería
    assert vigia.activo() is False
    monkeypatch.delenv("DISABLE_SCHEDULERS")
    monkeypatch.setenv("VIGIA_DEL_BUCLE", "0")
    assert vigia.activo() is False


def test_el_arranque_del_motor_lo_enciende_y_el_cierre_lo_apaga():
    # El `lifespan` con sus tramos en su sitio. Desde la Fase 2b, lo de antes del `yield`
    # está repartido en funciones del mismo archivo, escritas encima de él: leído desde
    # «async def lifespan» hacia abajo, el encendido del vigía ya no aparecía.
    from tests.el_analisis import fuente_con_sus_tramos

    cuerpo = fuente_con_sus_tramos("app.arranque.ciclo.lifespan")
    antes, despues = cuerpo.split("\n    yield\n", 1)
    assert "vigia_del_bucle.arrancar()" in antes
    assert "_vigia.detener()" in despues.split("APLICACIÓN CERRADA")[0]


def test_el_vigilante_levanta_al_motor_que_se_cerro():
    """El vigía solo cierra; quien levanta es el vigilante del PC, que vuelve
    a arrancar uvicorn después de cualquier salida."""
    texto = (RAIZ / "tools" / "servidor_motor_local.cmd").read_text(
        encoding="utf-8", errors="ignore"
    )
    tras_uvicorn = texto.split("-m uvicorn app.main:app", 1)[1][:400]
    assert "se reinicia en 5 segundos" in tras_uvicorn
    assert "goto :loop" in tras_uvicorn
