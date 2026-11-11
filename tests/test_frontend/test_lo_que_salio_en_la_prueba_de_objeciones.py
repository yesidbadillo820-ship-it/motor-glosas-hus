"""Lo que salió en la prueba en vivo de Objeciones DGH (10-11-2026).

Yesid: «dale, arregle los cuatro». En la copia de prueba, con archivos ficticios
de FAMISANAR y del Dispensario
(`bitacora/2026-11-10_1234_prueba-y-error-de-objeciones-dgh.md`):

- decía «✓ Reglas verificadas» con renglones sin el código del servicio, que el
  DGH devuelve. Eso se prueba en tests/test_tools/test_cruce_dgh.py
  (`verificar_reglas`, regla 5) y en tests/test_services/test_objeciones_dgh_service.py;
- a las 8:30 p. m. de Bogotá proponía la fecha de mañana (la tomaba en UTC);
- la frase de abajo de los botones decía siempre «los que no cruzaron van con la
  celda del servicio vacía», y varios bots ya la completan;
- cuatro mensajes hablaban de «vos».
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
HTML = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")


def _funcion(nombre: str) -> str:
    i = HTML.index(f"function {nombre}(")
    return HTML[i : HTML.index("\n}\n", i) + 3]


def _node(guion: str):
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    r = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=60, encoding="utf-8"
    )
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


class TestLaFechaQuePropone:
    def test_es_la_de_bogota(self):
        cargar = _funcion("objCargar")
        assert "fecha.value = hoyBogota()" in cargar
        assert "toISOString" not in cargar

    def test_a_las_ocho_y_media_de_la_noche_sigue_siendo_hoy(self):
        # 01:30 en UTC del 11-11 son las 8:30 p. m. del 10-11 en Bogotá.
        guion = (
            "const Real = Date; global.Date = class extends Real {"
            " constructor(...a){ if(a.length) super(...a); else super('2026-11-11T01:30:00Z'); } };"
            + _funcion("fechaBogota")
            + _funcion("hoyBogota")
            + "console.log(JSON.stringify([hoyBogota(), new Date().toISOString().slice(0,10)]));"
        )
        assert _node(guion) == ["2026-11-10", "2026-11-11"]


class TestLaFraseDeAbajoDeLosBotones:
    def _frase(self, d: dict) -> str:
        guion = (
            _funcion("objLoQueFaltaDelServicio")
            + f"console.log(JSON.stringify(objLoQueFaltaDelServicio({json.dumps(d)})));"
        )
        return re.sub(r"<[^>]+>", "", _node(guion))

    def test_famisanar_de_la_prueba(self):
        """Tres no cruzaron: dos se completaron y uno quedó vacío."""
        frase = self._frase(
            {
                "objeciones": 5,
                "por_factura": [{"sin_codigo": 0}, {"sin_codigo": 0}, {"sin_codigo": 1}],
                "revisar": [
                    {"aviso": "COMPLETADO (regla 3): el texto no identificó el servicio…"},
                    {"aviso": "la factura no está en el export del DGH"},
                    {"aviso": "COMPLETADO (regla 3): ninguno se parece…"},
                ],
            }
        )
        assert frase.startswith("El archivo lleva los 5 renglones.")
        assert (
            "1 va sin el código del servicio (SLNSERPRO): el DGH devuelve el archivo así" in frase
        )
        assert "complételo antes de subirlo" in frase
        assert "2 se completaron con un servicio de la misma factura: confírmelos." in frase
        assert "celda del servicio vacía para completarlos a mano" not in frase

    def test_dispensario_de_la_prueba(self):
        frase = self._frase(
            {
                "objeciones": 2,
                "por_factura": [{"sin_codigo": 1}],
                "revisar": [{"aviso": "no se identificó el servicio: completar a mano"}],
            }
        )
        assert "1 va sin el código del servicio" in frase
        assert "se complet" not in frase

    def test_todos_con_su_servicio(self):
        frase = self._frase({"objeciones": 3, "por_factura": [{"sin_codigo": 0}], "revisar": []})
        assert frase == "El archivo lleva los 3 renglones. Todos llevan su servicio."

    def test_la_pantalla_la_usa(self):
        pintar = _funcion("objPintar")
        assert "objLoQueFaltaDelServicio(d)" in pintar
        assert "van con la celda del servicio vacía para completarlos a mano" not in pintar
        assert "ningún código del servicio inventado ni vacío" in pintar


class TestSinVoseo:
    @pytest.mark.parametrize(
        "archivo",
        ["app/api/routers/objeciones_dgh.py", "app/services/objeciones_dgh_service.py"],
    )
    def test_los_mensajes_hablan_de_usted(self, archivo):
        texto = (RAIZ / archivo).read_text(encoding="utf-8")
        for palabra in ("volvé", "Elegí", "Subiste", "dejá", "tenés"):
            assert palabra not in texto, palabra
