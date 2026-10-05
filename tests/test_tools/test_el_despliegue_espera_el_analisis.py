"""La hora de espera del autodespliegue no corta un análisis a medias.

05-10-2026, factura HUS0000549506. El autodespliegue espera un hueco antes de
reiniciar el motor, pero solo una hora: cumplida, aplica igual. Ese día hubo
cinco fusiones desde la 1 p. m., Yesid trabajó sin parar, y a la hora el
reinicio cayó en pleno «Analizar todos»: 20 de 22 conceptos sin dictamen.

Aprobado por Yesid («No reiniciar con un análisis en curso»): cumplida la hora,
se pregunta al motor si hay un análisis corriendo y, si lo hay, se espera a que
termine. El techo de verdad queda en 3 horas, para que una corrección urgente
no se quede por fuera todo el día.
"""

from __future__ import annotations

import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
CMD = (RAIZ / "tools" / "autodeploy_motor_local.cmd").read_bytes()
TEXTO = CMD.decode("utf-8")


def _subrutina(nombre: str) -> str:
    i = TEXTO.index(f"\r\n:{nombre}\r\n")
    fin = TEXTO.find("\r\n:", i + 3)
    return TEXTO[i : fin if fin > 0 else len(TEXTO)]


def test_sigue_con_finales_crlf():
    assert b"\r\n" in CMD and b"\n" not in CMD.replace(b"\r\n", b"")


def test_pregunta_al_motor_cuantos_analisis_hay_corriendo():
    sub = _subrutina("hay_un_analisis_corriendo")
    assert "http://127.0.0.1:8080/sistema/ocupacion" in sub
    assert "$r.analisis_en_curso" in sub
    # Un motor viejo (sin el dato) o que no contesta cuenta como cero: no
    # puede dejar el autodespliegue esperando para siempre.
    assert "catch{0}" in sub
    assert "if %CORRIENDO% GTR 0 exit /b 0" in sub


def test_cumplida_la_hora_espera_el_analisis_y_no_aplica():
    sub = _subrutina("aplazar_o_seguir")
    m = re.search(
        r"if %MINUTOS% GEQ 60 if %MINUTOS% LSS 180 \(\r\n"
        r"\s+call :hay_un_analisis_corriendo\r\n"
        r"\s+if not errorlevel 1 \(\r\n"
        r"[^\r\n]*analisis corriendo[^\r\n]*\r\n"
        r"\s+exit /b 1",
        sub,
    )
    assert m, "la pregunta tiene que ir antes de «se aplica igual»"
    assert sub.index(m.group(0)) < sub.index("se aplica igual")


def test_el_techo_de_verdad_son_tres_horas():
    """Pasadas las 3 horas se aplica igual, haya o no un análisis."""
    sub = _subrutina("aplazar_o_seguir")
    assert "LSS 180" in sub
    assert re.search(
        r"if %MINUTOS% GEQ 60 \(\r\n[^\r\n]*se aplica igual[^\r\n]*\r\n\s+exit /b 0", sub
    )
