"""La vista previa de «Analizar glosa» no dice «Contrato vigente» de un contrato que ya
terminó (01-12-2026).

Yesid pidió revisar el «Contrato vigente» que salía para SALUD MIA en «Lo que el motor
leyó en la glosa». Para SALUD MIA estaba bien: la malla del 18-11-2026, que él mandó el
30-11, tiene sus contratos prorrogados hasta el 31-05-2027.

Lo que sí estaba mal era la etiqueta, fija en la pantalla. Con un contrato terminado
(DISPENSARIO MEDICO, AURORA), el recuadro decía «Contrato vigente: CONTRATO CON VIGENCIA
TERMINADA: 440-DIGSA/DMBUG-2025 (venció 2026-07-30)» y «Tarifa pactada: TARIFA NO
DETERMINADA…»: se contradecía en la misma fila. Es la contradicción que el 25-08 se le
quitó a la IA (`glosa_ia_prompts`, «NO LE ENTREGUES UNA CONTRADICCIÓN A LA IA»).

Ahora el servidor dice si la vigencia terminó (`vigencia_terminada`), y la pantalla
(`paEtiquetasDelContrato`) pone «Contrato vigente» solo si hay uno que rige.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
INDEX = RAIZ / "static" / "index.html"

VENCIDO = {
    "numero": "CONTRATO CON VIGENCIA TERMINADA: 440-DIGSA/DMBUG-2025 (venció 2026-07-30).",
    "tarifa": "TARIFA NO DETERMINADA — sin la fecha del servicio no se puede afirmar cuál rige.",
    "tipo": "",
    "_vigencia_vencida": True,
    "_tarifa_indeterminada": True,
}
VIGENTE = {
    "numero": "CONTRATOS CSA2025EVE3A005 + SSA2025EVE3A005",
    "tarifa": "SOAT -15 %",
    "tipo": "EPS / ASEGURADORA",
}
SIN_CONTRATO = {"numero": "SIN CONTRATO PACTADO", "tarifa": "SOAT PLENO", "tipo": ""}


def _etiquetas(contrato: dict, tmp_path: Path) -> dict:
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    pagina = INDEX.read_text(encoding="utf-8", errors="ignore")
    ini = pagina.index("function paEtiquetasDelContrato(")
    fin = pagina.index("function paRenderPreview(")
    guion = tmp_path / "etiquetas.mjs"
    guion.write_text(
        pagina[ini:fin]
        + "\nprocess.stdout.write(JSON.stringify(paEtiquetasDelContrato("
        + json.dumps(contrato, ensure_ascii=False)
        + ")));\n",
        encoding="utf-8",
    )
    r = subprocess.run(["node", str(guion)], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


class TestLasEtiquetasDeLaPantalla:
    def test_el_que_rige_dice_vigente_y_pactada(self, tmp_path):
        assert _etiquetas({**VIGENTE, "vigencia_terminada": False}, tmp_path) == {
            "contrato": "Contrato vigente",
            "tarifa": "Tarifa pactada",
        }

    def test_el_terminado_no_dice_vigente_ni_pactada(self, tmp_path):
        e = _etiquetas({**VENCIDO, "vigencia_terminada": True}, tmp_path)
        assert e == {"contrato": "Contrato", "tarifa": "Tarifa"}

    def test_sin_contrato_dice_la_tarifa_aplicada(self, tmp_path):
        assert _etiquetas({**SIN_CONTRATO, "vigencia_terminada": False}, tmp_path) == {
            "contrato": "Contrato",
            "tarifa": "Tarifa aplicada",
        }

    def test_la_vista_previa_ya_no_la_tiene_fija(self):
        pagina = INDEX.read_text(encoding="utf-8", errors="ignore")
        ini = pagina.index("function paRenderPreview(")
        cuerpo = pagina[ini : pagina.index("function paPrevRow(", ini)]
        assert "paPrevRow('Contrato vigente'" not in cuerpo
        assert "paEtiquetasDelContrato(d.contrato)" in cuerpo
