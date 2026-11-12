"""«Importar recepción» deja subir sin mandar correo (11-11-2026).

Yesid, 11-11-2026: «quiero subir un archivo pero no quiero que se envie a los
gestores el correo». La pantalla no tenía cómo. Ahora trae una casilla, «No
enviar correos de esta importación», y dice lo que pasó: en el botón antes de
pulsarlo, en el resultado y en «Importaciones recientes».

Lo que hace el motor con la casilla está en
`tests/test_api/test_importar_recepcion_sin_correo.py`.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
PAGINA = RAIZ / "static" / "importar-recepcion.html"


@pytest.fixture(scope="module")
def pagina() -> str:
    return PAGINA.read_text(encoding="utf-8")


def test_la_casilla_esta_debajo_del_archivo_y_sin_marcar(pagina):
    caja = re.search(r'<label class="sin-correo"[^>]*for="sin-correo">(.*?)</label>', pagina, re.S)
    assert caja, "falta la casilla «No enviar correos de esta importación»"
    assert '<input id="sin-correo" type="checkbox" />' in caja.group(1)  # sin «checked»
    assert "No enviar correos de esta importación" in caja.group(1)
    # Dice qué pasa con lo demás y de dónde se baja el Excel.
    assert "la IA las contesta igual" in caja.group(1)
    assert "«Importaciones recientes»" in caja.group(1)
    # Va después del archivo y antes del botón.
    assert pagina.index('id="file"') < caja.start() < pagina.index('<button id="btn">')


def test_solo_se_pide_sin_correo_con_la_casilla_marcada(pagina):
    assert pagina.count("fd.append('sin_correo'") == 1
    assert "if(sinCorreoMarcado()) fd.append('sin_correo', 'true');" in pagina
    funcion = pagina[pagina.index("function sinCorreoMarcado()") :]
    assert "return !!(c && c.checked);" in funcion[: funcion.index("}") + 1]


def test_el_boton_dice_que_va_sin_correo(pagina):
    assert "'Subir y procesar (sin correo)' : 'Subir y procesar'" in pagina
    # Ningún camino vuelve a escribir el botón a mano: todos pasan por la función.
    assert "innerHTML = 'Subir y procesar'" not in pagina
    assert "innerHTML='Subir y procesar'" not in pagina
    assert pagina.count("textoDelBoton()") >= 8


def test_el_resultado_dice_que_no_salio_correo_porque_asi_se_pidio(pagina):
    assert "No se envió ningún correo: así se pidió al subir el archivo." in pagina
    # Y esconde el «Correos enviados: 0», que a secas se lee como una falla.
    assert "cajaCorreo.classList.toggle('hidden', !!d.sin_correo)" in pagina


def test_el_historial_conoce_el_estado_que_pone_el_motor(pagina):
    from app.services import lotes_recepcion

    estado = lotes_recepcion.SIN_CORREO
    assert f"if(e === '{estado}'){{" in pagina
    assert "sin correo (así se pidió)" in pagina
    # Con la IA trabajando no se pinta la otra insignia, que habla de un
    # correo «que ya se procesó antes».
    assert f"im.estado !== '{estado}')" in pagina
    # «Retomar la IA» avisa que tampoco manda correo.
    assert f"im.estado === '{estado}'" in pagina
    assert "No se manda correo: esta importación se subió con «No enviar correos»." in pagina
