"""Cuando un documento no baja, la pantalla dice POR QUÉ.

16-09-2026. Yesid, con la pantalla de Pre-auditoría → Oficios de devolución:
pidió el PDF de un oficio y salió un aviso que decía solo **«No se pudo
descargar»**. Ese texto es un callejón sin salida: el auditor no sabe si se le
venció la sesión, si el documento ya no está, si el motor falló o si fue la
conexión — y son cuatro cosas con cuatro soluciones distintas.

Acá se corre la función REAL de la página con Node, caso por caso.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
PAGINA = RAIZ / "static" / "preauditoria.html"


def _fuente_de(nombre: str, texto: str) -> str:
    m = re.search(r"function " + nombre + r"\s*\([^)]*\)\s*\{", texto)
    assert m, f"no existe la función {nombre} en preauditoria.html"
    fin = re.search(r"\n\}\n", texto[m.end() :])
    assert fin, f"no se encontró el cierre de {nombre}"
    return texto[m.start() : m.end() + fin.end()]


def _motivo(codigo: int, detalle: str = "") -> str:
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    texto = PAGINA.read_text(encoding="utf-8", errors="ignore")
    guion = "%s\nconsole.log(JSON.stringify(motivoDescarga(%d, %s)));" % (
        _fuente_de("motivoDescarga", texto),
        codigo,
        json.dumps(detalle),
    )
    r = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=30, encoding="utf-8"
    )
    assert r.returncode == 0, f"la función falló:\n{r.stderr[:500]}"
    return json.loads(r.stdout.strip().splitlines()[-1])


class TestCadaFalloSeLlamaPorSuNombre:
    def test_lo_que_diga_el_motor_manda(self):
        """Si el servidor explicó el problema, eso es lo que se muestra."""
        detalle = "No se pudo armar el PDF del oficio DEV-PRE-AUD-0177-2026 (12 factura(s))."
        assert _motivo(500, detalle) == detalle

    def test_sesion_vencida_dice_que_vuelva_a_entrar(self):
        for codigo in (401, 403):
            texto = _motivo(codigo)
            assert "sesión" in texto
            assert "vuelva a entrar" in texto

    def test_documento_que_ya_no_esta_dice_que_refresque(self):
        assert "Refresque" in _motivo(404)

    def test_muchas_peticiones_dice_que_espere(self):
        assert "Espere" in _motivo(429)

    def test_el_servidor_caido_no_se_confunde_con_un_fallo_del_motor(self):
        """502/503/504 son la conexión, no el motor: la solución es distinta."""
        for codigo in (502, 503, 504):
            texto = _motivo(codigo)
            assert "no contestó" in texto
            assert "reintente" in texto

    def test_un_fallo_del_motor_pide_mandar_la_pantalla_al_chat(self):
        texto = _motivo(500)
        assert "500" in texto
        assert "chat" in texto

    def test_siempre_queda_el_numero_del_error(self):
        """Sin número no hay por dónde empezar a buscar."""
        assert "418" in _motivo(418)


class TestSigueEnganchada:
    def test_la_descarga_usa_la_funcion(self):
        texto = PAGINA.read_text(encoding="utf-8", errors="ignore")
        assert "motivoDescarga(r.status, det)" in texto, (
            "verPdf volvió al aviso mudo «No se pudo descargar»"
        )
