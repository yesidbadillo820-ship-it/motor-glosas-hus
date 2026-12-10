"""Lo que salió en la prueba en vivo de Radicación y plazos (10-11-2026).

Yesid: «dale, arregle los tres». En la copia de prueba
(`bitacora/2026-11-10_1608_prueba-y-error-de-radicacion-y-plazos.md`):

1. Las glosas ANULADAS contaban como vencidas. Se prueba en
   tests/test_services/test_motor_vencimientos.py.
2. «Glosas en riesgo» (6.070) eran más que las «Glosas abiertas» del Inicio
   (5.497) y la pantalla no decía por qué. Ahora dice qué cuenta, con el
   desglose por estado, y cada estado filtra la tabla.
3. La columna «Vence» mostraba el VENCE guardado de Cartera: vacío en casi
   todas, y donde lo había podía contradecir a «Días». Ahora es la fecha del
   plazo que cuenta el motor, y el de Cartera sale debajo como dato cuando es
   otro (PN-23: «se sigue mostrando como dato»).
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
PANTALLAS = (RAIZ / "static" / "v2" / "v2-pantallas.js").read_text(encoding="utf-8")
CSS = (RAIZ / "static" / "v2" / "v2.css").read_text(encoding="utf-8")
GUIA = (RAIZ / "docs" / "GUIA_DE_USO_MOTOR_DE_GLOSAS.md").read_text(encoding="utf-8")


def _funcion(nombre: str) -> str:
    """Las funciones de la pantalla van dentro de su módulo, con dos espacios."""
    i = PANTALLAS.index(f"  function {nombre}(")
    return PANTALLAS[i : PANTALLAS.index("\n  }\n", i) + 5]


def _node(guion: str):
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    r = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=60, encoding="utf-8"
    )
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


_BASE = (
    "var V2 = {"
    " num: function(v){ return Math.round(Number(v)||0).toLocaleString('es-CO'); },"
    " fechaDia: function(v){ if(!v) return '—'; var m = String(v).match(/^(\\d{4})-(\\d{2})-(\\d{2})/);"
    "   return m ? m[3]+'/'+m[2]+'/'+m[1] : String(v); } };"
    "function esc(s){ return String(s == null ? '' : s).replace(/</g,'&lt;').replace(/\"/g,'&quot;'); }"
)

_VENCIMIENTOS = {
    "total_en_riesgo": 5950,
    "umbrales": {"preventivo": 10, "alta": 5, "critica": 3},
    "por_estado": {
        "PENDIENTE": 4766,
        "RESPONDIDA": 907,
        "REQUIERE_SOPORTES": 171,
        "RATIFICADA": 92,
        "RADICADA": 14,
    },
}


class TestQueCuentaEnRiesgo:
    def _html(self, v: dict, elegido: str = "") -> str:
        guion = (
            _BASE
            + _funcion("queCuentaEnRiesgo")
            + f"console.log(JSON.stringify(queCuentaEnRiesgo({json.dumps(v)}, {json.dumps(elegido)})));"
        )
        return _node(guion)

    def test_dice_cuantas_son_que_cuenta_y_el_desglose(self):
        html = self._html(_VENCIMIENTOS)
        assert "<b>5.950 glosas en riesgo</b>" in html
        assert "las que ya vencieron o tienen 10 días hábiles o menos para contestar" in html
        for estado, n in (
            ("PENDIENTE", "4.766"),
            ("RESPONDIDA", "907"),
            ("REQUIERE SOPORTES", "171"),
            ("RATIFICADA", "92"),
            ("RADICADA", "14"),
        ):
            assert f">{estado} <b>{n}</b></button>" in html
        assert 'data-estado="REQUIERE_SOPORTES"' in html

    def test_explica_por_que_son_mas_que_las_abiertas_del_inicio(self):
        html = self._html(_VENCIMIENTOS)
        assert "Son más que las «Glosas abiertas» del Inicio" in html
        assert "respondidas que no se han radicado en la entidad y el de las ratificadas" in html
        solo_pendientes = dict(_VENCIMIENTOS, por_estado={"PENDIENTE": 3}, total_en_riesgo=3)
        assert "Son más que" not in self._html(solo_pendientes)

    def test_marca_el_estado_escogido(self):
        html = self._html(_VENCIMIENTOS, "RESPONDIDA")
        assert 'data-estado="RESPONDIDA" aria-pressed="true"' in html
        assert 'data-estado="PENDIENTE" aria-pressed="false"' in html

    def test_una_sola_y_sin_umbral(self):
        una = {"total_en_riesgo": 1, "por_estado": {"PENDIENTE": 1}}
        html = self._html(una)
        assert "<b>1 glosa en riesgo</b>: las que ya vencieron o están por vencer." in html

    def test_sin_nada_en_riesgo_no_pinta_nada(self):
        assert self._html({"total_en_riesgo": 0, "por_estado": {}}) == ""
        assert self._html({}) == ""

    def test_el_estado_de_la_fila_se_compara_igual_que_lo_cuenta_el_motor(self):
        guion = (
            _funcion("estadoDeLaFila")
            + "console.log(JSON.stringify([estadoDeLaFila({estado: ' pendiente '}),"
            + " estadoDeLaFila({estado: null}), estadoDeLaFila({estado: 'RESPONDIDA'})]));"
        )
        assert _node(guion) == ["PENDIENTE", "SIN ESTADO", "RESPONDIDA"]


class TestLaColumnaVence:
    def _celda(self, g: dict, plazo=15) -> str:
        # P-95 (09-12-2026): la celda usa `rotuloDelPlazo` para decir «sin fecha
        # de recepción»; sin ella, Node no encuentra la función.
        guion = (
            _BASE
            + _funcion("rotuloDelPlazo")
            + _funcion("celdaVence")
            + f"console.log(JSON.stringify(celdaVence({json.dumps(g)}, {json.dumps(plazo)})));"
        )
        return _node(guion)

    def test_es_la_fecha_del_plazo_y_cartera_va_debajo_si_es_otra(self):
        celda = self._celda({"fecha_vencimiento": "2026-11-05", "vence_cartera": "2026-11-02"})
        assert celda.startswith("05/11/2026<small")
        assert ">Cartera: 02/11/2026</small>" in celda
        assert "15 días hábiles desde la recepción" in celda

    def test_si_cartera_dice_lo_mismo_no_se_repite(self):
        g = {"fecha_vencimiento": "2026-11-05", "vence_cartera": "2026-11-05"}
        assert self._celda(g) == "05/11/2026"
        con_hora = {"fecha_vencimiento": "2026-08-05T00:00:00", "vence_cartera": "2026-08-05"}
        assert self._celda(con_hora) == "05/08/2026"

    def test_sin_cartera_y_sin_fecha(self):
        assert (
            self._celda({"fecha_vencimiento": "2026-11-05", "vence_cartera": None}) == "05/11/2026"
        )
        assert self._celda({"fecha_vencimiento": None, "vence_cartera": None}) == "—"

    def test_sin_el_plazo_no_escribe_undefined(self):
        celda = self._celda(
            {"fecha_vencimiento": "2026-11-05", "vence_cartera": "2026-11-02"}, None
        )
        assert "undefined" not in celda and "null" not in celda


class TestDeQuienEsLoQueVence:
    """P-182 (Yesid, 09-12-2026, G-73): «Las mías / Todas», como en la Bandeja.

    «Lo que vence» y «Glosas en riesgo» le mostraban al gestor todo el hospital. Ahora
    el motor le da lo suyo (`tests/test_api/test_vencimientos_api.py`), la pantalla
    dice de quién cuenta y, a coordinación, le deja escoger."""

    def _js(self, llamada: str):
        guion = (
            _BASE
            + _funcion("deQuienEsLoQueVence")
            + _funcion("botonesDeQuien")
            + f"console.log(JSON.stringify({llamada}));"
        )
        return _node(guion)

    def test_dice_de_quien_cuenta(self):
        assert self._js("deQuienEsLoQueVence({alcance:'mias'})") == (
            "Cuenta sus glosas y las de su equipo."
        )
        assert self._js("deQuienEsLoQueVence({alcance:'todas'})") == (
            "Cuenta las glosas de todo el hospital."
        )

    def test_el_gestor_no_tiene_botones(self):
        assert self._js("botonesDeQuien({alcance:'mias', puede_ver_todas:false})") == ""

    def test_coordinacion_escoge_y_se_marca_lo_que_ve(self):
        html = self._js("botonesDeQuien({alcance:'todas', puede_ver_todas:true})")
        assert 'data-alcance="mias" aria-pressed="false">Las mías</button>' in html
        assert 'data-alcance="todas" aria-pressed="true">Todas</button>' in html

    def test_la_pantalla_lo_pide_y_lo_pinta(self):
        plazos = _funcion("plazos")
        assert 'id="pl-alcance"' in plazos and 'id="pl-de-quien-dice"' in plazos
        assert (
            "'/alertas/vencimientos' + (alcance ? '?alcance=' + encodeURIComponent(alcance) : '')"
            in plazos
        )
        assert "loQueVence(b.getAttribute('data-alcance'))" in plazos
        assert "deQuienEsLoQueVence(v)" in plazos and "botonesDeQuien(v)" in plazos
        assert ".pl-de-quien" in CSS


class TestLaPantallaLoUsa:
    def test_la_tabla_usa_la_celda_y_el_filtro_por_estado(self):
        plazos = _funcion("plazos")
        assert "celdaVence(g, v.plazo_dias_habiles)" in plazos
        assert "V2.fechaDia(g.fecha_vencimiento)" not in plazos
        assert "(!estadoElegido || estadoDeLaFila(g) === estadoElegido)" in plazos
        assert 'id="pl-cuenta"' in plazos and "queCuentaEnRiesgo(v, estadoElegido)" in plazos

    def test_tiene_su_estilo(self):
        for clase in (".pl-estado", ".pl-cartera", ".pl-cuenta"):
            assert clase in CSS

    def test_la_guia_lo_cuenta(self):
        i = GUIA.index("### 3.3 Radicación y plazos")
        seccion = GUIA[i : GUIA.index("### 3.4", i)]
        assert "por estado" in seccion and "Cartera" in seccion
