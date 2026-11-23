"""Conciliaciones: la mesa agendada a la vista y la entidad de la glosa (19-11-2026, PN-48).

Yesid, sobre P-222, escogió «Unirlas solas»: «Al armar la mesa en pantalla, el
motor busca la mesa agendada de esa entidad y esa fecha y las une sola. Y desde
la glosa, la pantalla llega con la entidad puesta».

- Arriba de la mesa en pantalla se dice con cuál mesa del calendario quedó
  unida (fecha, hora, estado y el enlace de la reunión), o el aviso si hay varias.
- El botón «Mesa de conciliación ↗» de la ficha de una glosa abre Conciliaciones
  con el calendario filtrado por la entidad de esa glosa.

La unión por dentro: `tests/test_services/test_la_mesa_se_une_con_su_agenda.py`.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2] / "static"
HTML = (RAIZ / "index.html").read_text(encoding="utf-8")
BANDEJA = (RAIZ / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")
MARCOS = (RAIZ / "v2" / "v2-embebidas.js").read_text(encoding="utf-8")
CALENDARIO = (RAIZ / "conciliacion-calendario.js").read_text(encoding="utf-8")


def _funcion(nombre: str, fuente: str = HTML) -> str:
    i = fuente.index(f"function {nombre}(")
    return fuente[i : fuente.index("\n}\n", i) + 3]


def _funcion_del_modulo(nombre: str, fuente: str) -> str:
    """Las de los archivos `(function () { … })()`: van con dos espacios."""
    i = fuente.index(f"  function {nombre}(")
    return fuente[i : fuente.index("\n  }\n", i) + 5]


def _texto(agenda):
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    guion = (
        _funcion("mesaTextoDeLaAgenda")
        + f"process.stdout.write(JSON.stringify(mesaTextoDeLaAgenda({json.dumps(agenda)})));"
    )
    r = subprocess.run(["node", "-e", guion], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


class TestLaMesaAgendadaALaVista:
    def test_la_unida_con_su_fecha_hora_estado_y_enlace(self):
        d = _texto(
            {
                "unida": {
                    "fecha": "2026-11-20",
                    "hora_inicio": "09:00",
                    "estado_nombre": "Programada",
                    "responsable": "Abogado de turno",
                    "enlace": "https://reunion.example/abc",
                },
                "aviso": "",
            }
        )
        assert d == {
            "texto": "📅 Mesa agendada en el calendario: 2026-11-20, 09:00 · Programada · "
            "Abogado de turno",
            "enlace": "https://reunion.example/abc",
            "aviso": False,
        }

    def test_con_varias_dice_el_aviso(self):
        d = _texto({"unida": None, "aviso": "Hay 2 mesas agendadas de esta entidad…"})
        assert d == {
            "texto": "📅 Hay 2 mesas agendadas de esta entidad…",
            "enlace": "",
            "aviso": True,
        }

    @pytest.mark.parametrize("agenda", [None, {}, {"unida": None, "aviso": ""}])
    def test_sin_nada_no_dice_nada(self, agenda):
        assert _texto(agenda)["texto"] == ""

    def test_se_pinta_como_texto_y_el_enlace_solo_si_es_de_la_red(self):
        pintar = _funcion("mesaPintarAgenda")
        assert "p.textContent = d.texto;" in pintar
        assert "/^https?:\\/\\//i.test(d.enlace)" in pintar
        assert "a.rel = 'noopener noreferrer';" in pintar
        assert "innerHTML" not in pintar

    def test_se_pinta_con_los_datos_del_acta_y_al_guardarlos(self):
        assert "mesaPintarAgenda();" in _funcion("mesaPintarDatosActa")
        assert "if('agenda' in d) MESA.agenda = d.agenda;" in _funcion("_mesaGuardarDatosActa")
        assert '<p id="mesa-agenda" class="mesa-agenda" role="status" hidden></p>' in HTML

    def test_usa_los_colores_del_sistema_de_diseno(self):
        i = HTML.index(".mesa-agenda{")
        regla = HTML[i : HTML.index("}", i)]
        assert "var(--sds-blue-50)" in regla and "var(--sds-blue-700)" in regla


class TestLaEntidadDeLaGlosa:
    def test_la_ficha_la_manda(self):
        i = BANDEJA.index("} else if (k === 'conciliacion') {")
        tramo = BANDEJA[i : BANDEJA.index("} else if", i + 10)]
        assert (
            "V2.ir('#/conciliacion' + (c && c.entidad ? '?entidad=' + "
            "encodeURIComponent(c.entidad) : ''));" in tramo
        )

    def test_el_marco_la_pasa_adentro(self):
        mostrar = _funcion_del_modulo("mostrar", MARCOS)
        assert "var entidad = (params && params.get('entidad')) || '';" in mostrar
        assert "estado[marco].pendiente = ['ir', { id: id, entidad: entidad }];" in mostrar
        assert "['ir', { id: id, entidad: entidad }]" in mostrar

    def test_la_pagina_de_adentro_se_la_da_al_calendario(self):
        i = HTML.index("EMBEBIDA.alRecibir('ir', function(d){")
        assert "window._entidadParaConciliacion = d.entidad || '';" in HTML[i : i + 400]
        assert "CalendarioConciliacion.mostrar(_entConc ? {entidad: _entConc} : null);" in HTML
        # Se usa una vez: abrir Conciliaciones desde el menú no la repite.
        assert "window._entidadParaConciliacion = '';" in HTML

    def test_el_calendario_llega_filtrado(self):
        mostrar = _funcion_del_modulo("mostrar", CALENDARIO)
        assert mostrar.startswith("  function mostrar(op) {")
        assert (
            "if (op && op.entidad) est.filtros.entidad = String(op.entidad).trim().slice(0, 200);"
            in mostrar
        )
