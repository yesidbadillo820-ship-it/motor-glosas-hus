"""La regla del byte: el autodespliegue se reescribe a sí mismo mientras corre.

24-09-2026. Lo cazó la revisión adversarial antes de que llegara al PC de
cartera. Windows no carga un .cmd en memoria: lo relee del disco renglón por
renglón, y sigue por la POSICIÓN EN BYTES donde iba. `autodeploy_motor_local.cmd`
hace `git reset --hard`, que reemplaza ese mismo archivo mientras corre. El que
va corriendo es el viejo; al volver a leer, lee el nuevo desde el byte donde
iba el viejo.

El arreglo del 24-09 había agregado 841 bytes antes del `git reset`. El
autodespliegue viejo habría retomado a mitad de otro renglón:

    cho [%date% %time%] la revision automatica ... todavia esta corriendo ...
        goto :asegurar

y se habría saltado la instalación de dependencias y el REINICIO del motor. El
disco nuevo, el motor viejo en memoria y el registro sin decir nada: exactamente
el problema que ese mismo arreglo venía a resolver.

LA REGLA: lo que va antes del renglón siguiente al `git reset` mide SIEMPRE
11675 bytes (finales CRLF, como queda en el PC por `.gitattributes`). Lo nuevo se
escribe después del reset. Si hay que cambiar algo de arriba, se compensa en el
renglón de relleno que está justo antes de «codigo nuevo detectado».
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
CMD = RAIZ / "tools" / "autodeploy_motor_local.cmd"
RESET = b'git reset --hard origin/motor-glosas >> "%LOG%" 2>&1\r\n'
BYTE_DE_RETOMA = 11675


def _crlf(b: bytes) -> bytes:
    return b.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")


def _retoma(contenido: bytes) -> int:
    assert contenido.count(RESET) == 1, "tiene que haber un solo git reset"
    return contenido.index(RESET) + len(RESET)


def _comandos_desde(contenido: bytes, byte: int) -> list[str]:
    """Lo que ejecuta cmd.exe si retoma en ese byte: renglones, sin comentarios."""
    resto = contenido[byte:].decode("utf-8").split("\r\n")
    return [r.strip() for r in resto if r.strip() and not r.strip().lower().startswith("rem")]


def test_lo_de_arriba_del_reset_mide_siempre_lo_mismo():
    actual = _retoma(CMD.read_bytes())
    assert actual == BYTE_DE_RETOMA, (
        f"Lo que va antes del renglón siguiente al git reset mide {actual} bytes y "
        f"tiene que medir {BYTE_DE_RETOMA}. Si agregó algo arriba del reset, muévalo "
        "abajo o quite la misma cantidad del renglón de relleno (antes de «codigo "
        "nuevo detectado»). Ver el docstring de esta prueba."
    )


# 05-10-2026 — lo único que puede ir entre el reset y la instalación: la
# pregunta de si solo cambió documentación. Si es así, los archivos ya quedaron
# al día con el reset y el motor no se apaga (el #864 era solo la bitácora y
# reinició el motor en pleno «Analizar todos» de la HUS0000549506).
SOLO_DOCUMENTACION = [
    'set "SOLO_DOCS=NO"',
    "for /f",
    'if "%SOLO_DOCS%"=="SI" (',
    "echo",
    "goto :asegurar",
    ")",
]


def _sin_la_pregunta_de_documentacion(comandos: list[str]) -> list[str]:
    for i, esperado in enumerate(SOLO_DOCUMENTACION):
        assert comandos[i].startswith(esperado), (i, comandos[: len(SOLO_DOCUMENTACION)])
    assert "SOLO_DOCS" in comandos[1] and "diff --name-only" in comandos[1]
    return comandos[len(SOLO_DOCUMENTACION) :]


def test_despues_del_reset_viene_la_instalacion_y_el_reinicio():
    """Lo que ejecuta el autodespliegue al retomar: sin nada más que lo desvíe."""
    comandos = _sin_la_pregunta_de_documentacion(_comandos_desde(CMD.read_bytes(), BYTE_DE_RETOMA))
    assert comandos[0].startswith('findstr /v /i "psycopg2"'), comandos[:3]
    assert "pip install" in comandos[1], comandos[:3]
    # 05-10-2026 — antes de apagar, la espera del análisis que está corriendo
    # (hasta 3 minutos, también con YA). Termina siempre en `:apagar_motor`.
    resto = _sin_la_espera_del_analisis(comandos[2:])
    assert "Stop-Process" in resto[0] and "--port" in resto[0], resto[:2]
    assert "deploy aplicado" in resto[1], resto[:2]


ESPERA_DEL_ANALISIS = [
    "set /a ESPERAS=0",
    ":esperar_analisis_en_curso",
    "call :hay_un_analisis_corriendo",
    "if errorlevel 1 goto :apagar_motor",
]


def _sin_la_espera_del_analisis(comandos: list[str]) -> list[str]:
    for i, esperado in enumerate(ESPERA_DEL_ANALISIS):
        assert comandos[i] == esperado, (i, comandos[: len(ESPERA_DEL_ANALISIS)])
    fin = comandos.index(":apagar_motor")
    espera = comandos[:fin]
    assert "goto :esperar_analisis_en_curso" in espera, "la espera vuelve a preguntar"
    assert any("GEQ 36" in c for c in espera), "y tiene techo: 36 vueltas de 5 segundos"
    return comandos[fin + 1 :]


def test_la_documentacion_que_se_salta_es_solo_la_que_el_motor_no_lee():
    """.md, docs\\ y tests\\: nada de app\\, static\\, data\\ ni requirements."""
    comandos = _comandos_desde(CMD.read_bytes(), BYTE_DE_RETOMA)
    pregunta = comandos[1]
    excluidos = re.findall(r"':\(exclude\)([^']+)'", pregunta)
    assert sorted(excluidos) == ["*.md", "docs", "tests"], excluidos
    # Si git falla, se reinicia como siempre.
    assert "$LASTEXITCODE -ne 0){'NO'}" in pregunta


def test_el_renglon_de_retoma_empieza_limpio():
    b = CMD.read_bytes()
    assert b[BYTE_DE_RETOMA - 2 : BYTE_DE_RETOMA] == b"\r\n", "no cae al inicio de un renglón"


def test_el_autodespliegue_del_pc_retoma_bien_en_el_archivo_nuevo():
    """Simula el paso de verdad: el archivo que corre hoy en el PC (6afad37) hace
    el reset y retoma en ESTE archivo."""
    viejo = subprocess.run(
        ["git", "show", "6afad37:tools/autodeploy_motor_local.cmd"],
        cwd=RAIZ,
        capture_output=True,
        check=False,
    )
    if viejo.returncode != 0:
        pytest.skip("no está el historial de git (6afad37) en este equipo")
    byte_viejo = _retoma(_crlf(viejo.stdout))
    assert byte_viejo == BYTE_DE_RETOMA
    comandos = _comandos_desde(CMD.read_bytes(), byte_viejo)
    assert comandos[0] == 'set "SOLO_DOCS=NO"', (
        f"el autodespliegue del PC retomaría en: {comandos[0][:80]!r}"
    )
    assert _sin_la_pregunta_de_documentacion(comandos)[0].startswith('findstr /v /i "psycopg2"')
