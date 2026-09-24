"""En pantalla tiene que verse cuál número se leyó y cuál se supuso.

17-09-2026, HUS0000548808 concepto 5. El panel «Lo que usted va a auditar»
terminó mostrando «Facturado por el HUS $5.349.321» — un número que nadie leyó
de la factura: el motor lo supuso igual a lo objetado, porque lo corriente es
que la entidad objete el renglón completo.

El supuesto es razonable. Lo que no se puede es pintarlo con la misma firmeza
que un dato leído, porque de él cuelga la conclusión que el auditor lee dos
renglones más abajo: «facturó menos de lo pactado, la glosa es injustificada».

Esta prueba corre el pintor de verdad con Node, como las demás de esta carpeta:
buscar la cadena en el archivo diría que todo está bien aunque en pantalla no
saliera nada.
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

FILA = {
    "codigo_cups": "468013",
    "codigo_ips": None,
    "descripcion": "MOVILIZACION DE INTESTINO GRUESO VIA ABIERTA",
    "valor_pactado": 5_724_748.0,
    "tipo_tarifa": "VALOR_FIJO",
    "factor_ajuste": 0.0,
    "modalidad": "TARIFA PROPIA",
    "contrato_numero": "CONTRATO 440-DIGSA-DMBUG-2025",
    "vigencia_desde": "2025-07-31",
    "vigencia_hasta": "2026-07-30",
    "fuente_archivo": "PROPUESTA ECONOMICA CONTRATO 440-DIGSA-DMBUG-2025.XLSX",
}


def _caso(asumido: bool) -> dict:
    return {
        "fila_del_catalogo": FILA,
        "las_cifras_del_caso": {
            "facturado": 5_349_321.0,
            "facturado_asumido": asumido,
            "pactado": 5_724_748.0,
            "objetado": 5_349_321.0,
            "reconocido": None,
            "diferencia": -375_427.0,
            "no_se_pudo_leer": [],
        },
        "recomendacion": {"accion": "DEFENDER_TOTAL"},
        "homologacion": None,
    }


SUPUESTO = _caso(True)
LEIDO = _caso(False)


@pytest.fixture(autouse=True)
def _hay_node():
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")


def _pintar(ev, tmp_path: Path) -> str:
    pagina = INDEX.read_text(encoding="utf-8", errors="ignore")
    ini = pagina.index("function renderEvidenciaTarifa(")
    fin = pagina.index("function renderMedallasDictamen(")
    guion = tmp_path / "ev.mjs"
    guion.write_text(
        "function escHtml(v){if(v===null||v===undefined)return '';"
        "return String(v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');}\n"
        "var _f=new Intl.NumberFormat('es-CO',{style:'currency',currency:'COP',"
        "minimumFractionDigits:0});\n"
        "function fmtCOP(v){return v?_f.format(v):'$0'}\n"
        "function fmtFechaCorta(v){return v?new Date(v).toLocaleDateString('es-CO'):'—'}\n"
        + pagina[ini:fin]
        + "\nprocess.stdout.write(renderEvidenciaTarifa("
        + json.dumps(ev, ensure_ascii=False)
        + ") || '');\n",
        encoding="utf-8",
    )
    r = subprocess.run(
        ["node", str(guion)], capture_output=True, text=True, timeout=30, check=False
    )
    assert r.returncode == 0, f"El panel reventó:\n{r.stderr}"
    return r.stdout


def _texto(ev, tmp_path: Path) -> str:
    plano = re.sub(r"<[^>]+>", " ", _pintar(ev, tmp_path))
    return re.sub(r"\s+", " ", plano)


class TestElSupuestoSeVe:
    def test_dice_que_el_facturado_no_se_leyo(self, tmp_path):
        txt = _texto(SUPUESTO, tmp_path)
        assert "El facturado no se leyó de la factura." in txt

    def test_dice_de_donde_salio_el_numero(self, tmp_path):
        """Que el auditor sepa por qué es esa cifra y no otra."""
        txt = _texto(SUPUESTO, tmp_path)
        assert "supuso igual a lo objetado" in txt
        assert "5.349.321" in txt

    def test_avisa_que_la_conclusion_se_apoya_en_esa_cifra(self, tmp_path):
        txt = _texto(SUPUESTO, tmp_path)
        assert "la conclusión de abajo se apoya" in txt

    def test_el_aviso_va_antes_de_la_conclusion(self, tmp_path):
        """Si sale después ya la leyó creyéndosela."""
        txt = _texto(SUPUESTO, tmp_path)
        assert txt.index("no se leyó de la factura") < txt.index("por DEBAJO de lo pactado")

    def test_las_cifras_siguen_saliendo(self, tmp_path):
        """El aviso se agrega, no reemplaza al panel."""
        txt = _texto(SUPUESTO, tmp_path)
        assert "5.724.748" in txt
        assert "CONTRATO 440-DIGSA-DMBUG-2025" in txt


class TestCuandoElDatoSeLeyoNoEstorba:
    def test_no_sale_el_aviso(self, tmp_path):
        txt = _texto(LEIDO, tmp_path)
        assert "no se leyó de la factura" not in txt

    def test_el_panel_sigue_completo(self, tmp_path):
        txt = _texto(LEIDO, tmp_path)
        assert "5.349.321" in txt and "5.724.748" in txt
        assert "por DEBAJO de lo pactado" in txt


class TestLoViejoNoSeRompe:
    """El panel se sigue pintando igual para los casos que no traen la marca —
    los dictámenes ya guardados no la tienen."""

    def test_sin_la_marca_no_hay_aviso_ni_error(self, tmp_path):
        viejo = _caso(False)
        del viejo["las_cifras_del_caso"]["facturado_asumido"]
        txt = _texto(viejo, tmp_path)
        assert "5.349.321" in txt
        assert "no se leyó de la factura" not in txt
