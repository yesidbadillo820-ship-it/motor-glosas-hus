"""La pantalla de Objeciones DGH deja subir el archivo de errores de DGH.

CASO REAL (23-11-2026). Dos lotes de FAMISANAR volvieron de DGH por el
copago, y se arreglaron a mano. Yesid: «dale, póngaselo al botón de
famisanar». El servidor ya sabe poner el tope con el archivo de errores; sin
una casilla para subirlo, el auditor no tendría cómo usarlo.

QUÉ CUIDA ESTA PRUEBA.
- La casilla «3. Errores de DGH (opcional)», con su etiqueta enlazada.
- Que `objProcesar` mande cada archivo marcado como `archivo_errores`, el
  nombre que espera la ruta.
- Que la frase de abajo de los botones no cuente los renglones nuevos del
  copago como si fueran de la regla 3.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
INDEX = RAIZ / "static" / "index.html"


def _html() -> str:
    return INDEX.read_text(encoding="utf-8")


def _funcion(nombre: str) -> str:
    texto = _html()
    ini = texto.index(f"function {nombre}(")
    sig = texto.find("\nfunction ", ini + 1)
    return texto[ini : sig if sig != -1 else ini + 6000]


def test_la_casilla_de_los_errores_esta_y_se_explica():
    html = _html()
    panel = html.split('id="p-objeciones-dgh"', 1)[1].split('id="p-glosas-adres"', 1)[0]
    m = re.search(r"<label\b([^>]*)>\s*3\. Errores de DGH \(opcional\)", panel)
    assert m and 'for="obj-file-errores"' in m.group(1)
    assert panel.count('id="obj-file-errores"') == 1
    assert "El VALOR OBJECION no puede ser mayor al valor del servicio" in panel
    assert "Por ahora, para FAMISANAR" in panel


def test_objprocesar_manda_los_archivos_de_errores():
    cuerpo = _funcion("objProcesar")
    assert "getElementById('obj-file-errores')" in cuerpo
    assert "fd.append('archivo_errores', errores.files[j])" in cuerpo


def test_la_ruta_los_recibe_con_ese_nombre():
    ruta = (RAIZ / "app" / "api" / "routers" / "objeciones_dgh.py").read_text(encoding="utf-8")
    assert "archivo_errores: list[UploadFile] | None = File(" in ruta


def test_lo_completado_por_el_copago_no_es_de_la_regla_3():
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    d = {
        "objeciones": 4,
        "por_factura": [{"sin_codigo": 0}],
        "revisar": [
            {"aviso": "COMPLETADO POR EL COPAGO: aquí van $667 que FAMISANAR glosó de más…"},
            # 25-11-2026: lo de la glosa repetida con otro código, tampoco.
            {"aviso": "COMPLETADO POR LA GLOSA REPETIDA: aquí van $619.860 de la SO2301…"},
            {"aviso": "COMPLETADO (regla 3): el texto no identificó el servicio…"},
        ],
    }
    guion = (
        _funcion("objLoQueFaltaDelServicio")
        # El trozo termina con el comentario de la función que sigue: el
        # salto de línea evita que se trague el console.log.
        + f"\nconsole.log(JSON.stringify(objLoQueFaltaDelServicio({json.dumps(d)})));"
    )
    r = subprocess.run(["node", "-e", guion], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    frase = re.sub(r"<[^>]+>", "", json.loads(r.stdout))
    assert "1 se completó con un servicio de la misma factura: confírmelo." in frase
