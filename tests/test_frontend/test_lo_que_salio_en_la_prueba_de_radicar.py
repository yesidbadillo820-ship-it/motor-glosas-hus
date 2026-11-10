"""Lo que salió en la prueba en vivo de Radicar respuestas a glosas (10-11-2026).

Yesid: «dale, arregle los cuatro, nombres distintos». En la copia de prueba
(`bitacora/2026-11-10_1408_prueba-y-error-de-radicar-respuestas-a-glosas.md`):

1. «Por entidad» dejaba por fuera lo LISTO de las entidades con más de 500 glosas
   abiertas. Eso se prueba en tests/test_services/test_radicacion_entidades.py;
   aquí, que la pantalla use la lista completa.
2. «Listas» quería decir dos cosas: ahora son «Calificadas LISTO» (Por entidad) y
   «Respondidas sin radicar» (Robots en portales).
3. Decía «Siguiente paso: Radicar 1 de piloto» aunque no entró ninguna al libro.
4. Las tarjetas de «Subir Excel» hablaban de «vos».
5. «Radicar más…» apagado se veía igual que prendido.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
HTML = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
POR_ENTIDAD = (RAIZ / "static" / "v2" / "v2-radicacion.js").read_text(encoding="utf-8")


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


class TestPorEntidadUsaTodasLasCalificadas:
    def test_el_paquete_y_el_libro_salen_de_la_lista_completa(self):
        assert "var listas = Array.isArray(d.listas)" in POR_ENTIDAD

    def test_los_nombres(self):
        assert "Calificadas LISTO</th>" in POR_ENTIDAD
        assert "Bajar el paquete de las calificadas LISTO" in POR_ENTIDAD
        assert "Mandar las calificadas LISTO al libro" in POR_ENTIDAD
        assert "No es lo mismo que «Respondidas sin radicar»" in POR_ENTIDAD
        assert ">Listas</th>" not in POR_ENTIDAD


class TestRobotsEnPortales:
    def test_los_nombres(self):
        assert '<div class="exp-sec">📋 Respondidas sin radicar</div>' in HTML
        assert "Respuestas listas para radicar" not in HTML
        pintar = _funcion("radicarPintar")
        assert "<span>respondidas sin radicar</span>" in pintar
        assert "<span>listas</span>" not in pintar
        assert "respondida(s) sin radicar" in pintar

    @pytest.mark.parametrize(
        ("respuesta", "debe_decir"),
        [
            ({"encoladas": 2, "rechazadas": []}, "Siguiente paso: «▶ Radicar 1 de piloto»"),
            ({"encoladas": 0, "humano_requerido": 1}, "una persona las radica en el portal"),
            ({"encoladas": 0, "ya_estaban": 3, "rechazadas": []}, "ya estaban en el libro"),
            (
                {"encoladas": 0, "rechazadas": [{"glosa_id": 1, "motivo": "Dictamen muy corto"}]},
                "No entró ninguna al libro",
            ),
        ],
    )
    def test_el_siguiente_paso_dice_lo_que_paso(self, respuesta, debe_decir):
        guion = (
            _funcion("radicarSiguientePaso")
            + f"console.log(JSON.stringify(radicarSiguientePaso({json.dumps(respuesta)})));"
        )
        assert debe_decir in _node(guion)

    def test_la_prueba_en_vivo_ya_no_manda_al_piloto(self):
        """Dos mandadas, dos rechazadas por los escudos (10-11-2026)."""
        guion = (
            _funcion("radicarSiguientePaso")
            + "console.log(JSON.stringify(radicarSiguientePaso({encoladas: 0,"
            " humano_requerido: 0, ya_estaban: 0, rechazadas: [{}, {}]})));"
        )
        assert "Radicar 1 de piloto" not in _node(guion)
        assert "Siguiente paso: «▶ Radicar 1 de piloto»" not in _funcion("radicarMandarAlLibro")


def test_un_boton_apagado_se_ve_apagado():
    assert (
        ".btn:disabled,.btn-sm:disabled,.btn-ghost:disabled{opacity:.55;cursor:not-allowed" in HTML
    )


def test_las_tarjetas_de_subir_excel_hablan_de_usted():
    from app.services import perfiles_lote

    for perfil in perfiles_lote.PERFILES:
        for palabra in ("Subí", "marqués", "Elegí", "tenés", "podés"):
            assert palabra not in perfil.ayuda, (perfil.pagador, palabra)
    assert perfiles_lote.obtener("COOSALUD").ayuda.startswith("Suba el Excel consolidado")
