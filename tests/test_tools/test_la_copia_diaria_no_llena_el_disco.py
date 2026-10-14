"""La copia diaria del motor no llena el disco (07-10-2026).

En el PC del motor, el disco C: quedó con 0,81 GB libres. La causa principal
fue la copia diaria de las 9:00 a.m. (`tools/copiar_backup_motor_glosas.cmd`):
- Iba a `C:\\motor-glosas\\copias`, en el mismo disco que la base. Eso es lo
  que proponían MONTAR y los dos REVIVIR al oprimir Enter.
- Nunca borraba nada: eran 7,07 GB y crecía 0,37 GB cada día.

Yesid aprobó tres arreglos:
- que los bots de instalación propongan D: cuando el PC lo tenga;
- que en el destino queden solo las 60 copias más recientes;
- que PROBAR_IA borre su copia de la base al terminar. Eso se prueba en
  `test_probar_ia.py`.

Acá no hay Windows para correr los .cmd: se revisa el texto de cada bot.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[2] / "tools"
INSTALADORES = [
    "MONTAR_SERVIDOR_MOTOR_GLOSAS.cmd",
    "REVIVIR_EXPRESS_SIN_RESCATE.cmd",
    "REVIVIR_EXPRESS_SIN_DOCKER.cmd",
]


def _texto(nombre: str) -> str:
    crudo = (TOOLS / nombre).read_bytes()
    # Los .cmd van con CRLF: con LF solo, cmd.exe se confunde con las etiquetas.
    assert b"\r\n" in crudo and b"\n" not in crudo.replace(b"\r\n", b""), nombre
    return crudo.decode("utf-8").replace("\r\n", "\n")


# ── 1. Los bots de instalación proponen D: ─────────────────────────────────
@pytest.mark.parametrize("nombre", INSTALADORES)
def test_si_hay_disco_d_se_propone_d(nombre):
    texto = _texto(nombre)
    propuesta = texto.index('if exist "D:\\" set "PROPUESTO=D:\\motor-glosas\\copias"')
    sin_d = texto.index('set "PROPUESTO=C:\\motor-glosas\\copias"')
    pregunta = texto.index('if not exist "%REPO%\\data\\destino_backup.txt" (')
    # Se decide ANTES del bloque: dentro de un ( … ) el %…% ya está fijo.
    assert sin_d < propuesta < pregunta
    bloque = texto[pregunta : texto.index("\n)\n", pregunta)]
    assert "Enter = %PROPUESTO%" in bloque
    assert 'if "!DESTINO!"=="" set "DESTINO=%PROPUESTO%"' in bloque


@pytest.mark.parametrize("nombre", INSTALADORES)
def test_ya_no_queda_c_fijo_como_destino(nombre):
    assert 'set "DESTINO=C:\\motor-glosas\\copias"' not in _texto(nombre)


# ── 2. En el destino quedan las 60 más recientes ───────────────────────────
COPIA = "copiar_backup_motor_glosas.cmd"
ETIQUETA = "\n:borrar_las_viejas\n"


def _partes() -> tuple[str, str]:
    """(el bot hasta la etiqueta, la rutina que borra las viejas)."""
    texto = _texto(COPIA)
    corte = texto.index(ETIQUETA)
    return texto[:corte], texto[corte:]


def test_conserva_las_60_mas_recientes():
    assert 'set "CONSERVAR=60"' in _texto(COPIA)


def test_solo_borra_despues_de_copiar_bien_la_de_hoy():
    principal, _ = _partes()
    exito = principal.index("BACKUP: %ULTIMO% copiado a %DESTINO%")
    llamada = principal.index("call :borrar_las_viejas")
    assert exito < llamada
    # La llamada está en el «else» del copy: si la copia falla, no se borra nada.
    falla = principal.index("BACKUP: fallo copiando")
    assert falla < principal.index(") else (", falla) < exito
    # Y el bot termina antes de la etiqueta: no cae en ella sin pasar por el copy.
    ordenes = [ln for ln in principal.split("\n") if ln.strip() and not ln.startswith("rem")]
    assert ordenes[-1] == "exit /b 0"


def test_solo_toca_las_copias_del_motor_de_la_mas_nueva_a_la_mas_vieja():
    principal, rutina = _partes()
    (orden,) = re.findall(r"for /f \"([^\"]+)\" %%f in \('([^']+)'\)", rutina)
    opciones, comando = orden
    assert opciones == "skip=%CONSERVAR% delims="
    # Nombre con la fecha (motorglosas-AAAAMMDD-HHMMSS.db), de mayor a menor.
    assert comando.startswith('dir /b /a-d /o-n "%DESTINO%\\motorglosas-*.db"')
    assert 'del /q "%DESTINO%\\%%f"' in rutina
    assert not re.search(r"^\s*del ", principal, re.M), "el bot solo borra en la rutina"


def test_cada_borrado_queda_en_el_log():
    _, rutina = _partes()
    assert "copia vieja %%f borrada" in rutina
    assert "no se pudo borrar la copia vieja %%f" in rutina
    assert rutina.count('>> "%LOG%"') == 2


def test_el_nombre_que_se_ordena_es_el_que_escribe_el_motor():
    """Si el motor cambiara el nombre de sus copias, el orden dejaría de servir."""
    servicio = (TOOLS.parent / "app" / "services" / "backup_sqlite.py").read_text(encoding="utf-8")
    assert '"%Y%m%d-%H%M%S"' in servicio and 'f"motorglosas-{stamp}.db"' in servicio
