"""El recuadro de la tarifa y el panel usan la fecha del servicio, como el análisis.

17-12-2026 (#241; HUS0000583503 del Dispensario, analizada el 16-12). El análisis ya no
le daba a la IA la tarifa del contrato 440 en un servicio posterior al 30-07-2026, día en
que terminó (`generador.tarifas.sin_la_fila_de_un_contrato_que_no_regia`, MG-06, DS-09).
Pero el recuadro «📋 Tarifa pactada encontrada en el contrato» y el panel «Lo que usted va
a auditar» salen de una segunda consulta (`analizar._agregar_banner_tarifa_post`), y esa
no miraba la fecha: mostraban la tarifa del 440 como «pactada» en servicios de octubre.

Ahora esa consulta aplica las mismas dos reglas con la misma fecha (la del RIPS o, sin
ella, la del formulario). Cuando la tarifa queda en la del catálogo oficial, el recuadro y
el panel dicen que es de referencia y no pactada, y nombran el contrato que se apartó. El
título del recuadro empieza igual que siempre, porque el papel lo reconoce por ese
comienzo para dejarlo fuera.

Factura y cifras inventadas, salvo la fila del contrato 440, que es la de la tanda 3 de la
batería masiva (`test_lo_que_mostro_la_tanda_3.py`).
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.api.routers import analizar as an
from app.utils.html_a_texto import quitar_cuadros_de_trabajo
from app.utils.parsers_glosa import TITULO_DEL_RECUADRO, _generar_banner_tarifa_html

RAIZ = Path(__file__).resolve().parents[2]
DISPENSARIO = "DISPENSARIO MEDICO"
GLOSA = (
    "TA0801 - TARIFAS - CUPS 552603 - BIOPSIA DE RINON VIA PERCUTANEA - Valor objetado: $ 500.000"
)


def _fila_del_440() -> dict:
    """La fila del anexo del contrato 440, como la deja `evaluar_glosa_tarifa`."""
    return {
        "encontrada": True,
        "tarifa_verificada": True,
        "facturado_asumido": False,
        "valor_facturado": 0.0,
        "valor_reconocido": 0.0,
        "valor_objetado": 500000.0,
        "valor_pactado_calc": 2651032.0,
        "tarifa": {
            "codigo_cups": "552603",
            "descripcion": "BIOPSIA DE RINON VIA PERCUTANEA",
            "contrato_numero": "440-DIGSA-DMBUG-2025",
            "valor_pactado": 2651032.0,
            "tipo_tarifa": "VALOR_FIJO",
            "fuente_archivo": "anexo_tarifas.xlsx",
            "vigencia_desde": None,
            "vigencia_hasta": None,
        },
        "recomendacion": {"accion": "DEFENDER_TOTAL", "titulo": "Defender", "razon": "—"},
    }


class TestLaFechaDelDictamen:
    def test_manda_la_del_rips(self):
        resultado = SimpleNamespace(fecha_servicio_rips=date(2026, 10, 8))
        data = SimpleNamespace(fecha_radicacion=date(2026, 11, 20), fecha_recepcion=None)
        assert an._la_fecha_del_dictamen(resultado, data) == (date(2026, 10, 8), True)

    def test_sin_rips_la_de_radicacion_y_no_es_cierta(self):
        resultado = SimpleNamespace(fecha_servicio_rips=None)
        data = SimpleNamespace(
            fecha_radicacion=date(2026, 11, 20), fecha_recepcion=date(2026, 12, 1)
        )
        assert an._la_fecha_del_dictamen(resultado, data) == (date(2026, 11, 20), False)

    def test_sin_radicacion_la_de_recepcion(self):
        data = SimpleNamespace(fecha_radicacion=None, fecha_recepcion=date(2026, 12, 1))
        assert an._la_fecha_del_dictamen(SimpleNamespace(), data) == (date(2026, 12, 1), False)

    def test_sin_ninguna(self):
        assert an._la_fecha_del_dictamen(SimpleNamespace(), SimpleNamespace()) == (None, False)


class TestLaTarifaDelDiaDelServicio:
    def test_en_octubre_el_440_se_aparta(self):
        info = an._la_tarifa_del_dia_del_servicio(
            _fila_del_440(), eps=DISPENSARIO, fecha=date(2026, 10, 8), cierta=True, req_id="t"
        )
        assert info["tarifa"]["fuente_archivo"] == "Catálogo oficial HUS"
        assert info["fila_apartada"]["contrato_numero"] == "440-DIGSA-DMBUG-2025"
        assert "terminó el 30/07/2026" in info["fila_apartada"]["motivo"]

    def test_mientras_regia_queda_igual(self):
        fila = _fila_del_440()
        info = an._la_tarifa_del_dia_del_servicio(
            fila, eps=DISPENSARIO, fecha=date(2026, 3, 10), cierta=True, req_id="t"
        )
        assert info["tarifa"]["contrato_numero"] == "440-DIGSA-DMBUG-2025"
        assert "fila_apartada" not in info

    def test_sin_fecha_queda_igual(self):
        """P-71: sin ninguna fecha no se aparta nada."""
        info = an._la_tarifa_del_dia_del_servicio(
            _fila_del_440(), eps=DISPENSARIO, fecha=None, cierta=False, req_id="t"
        )
        assert info["tarifa"]["contrato_numero"] == "440-DIGSA-DMBUG-2025"


class TestElRecuadroYElPanel:
    @pytest.fixture
    def con_el_440(self, monkeypatch):
        import app.services.tarifa_lookup_service as tls

        monkeypatch.setattr(tls, "evaluar_glosa_tarifa", lambda *a, **k: _fila_del_440())

    def _recuadro(self, fecha, cierta=True):
        resultado = SimpleNamespace(
            codigo_glosa="TA0801", dictamen="<p>ESCRITO</p>", evidencia_tarifa=None
        )
        an._agregar_banner_tarifa_post(
            None, resultado, DISPENSARIO, GLOSA, "", 500000.0, 0.0, "t",
            fecha_servicio=fecha, fecha_cierta=cierta,
        )  # fmt: skip
        return resultado

    def test_en_octubre_no_dice_que_el_440_es_lo_pactado(self, con_el_440):
        r = self._recuadro(date(2026, 10, 8))
        assert "Tarifa pactada en contrato" not in r.dictamen
        assert f"{TITULO_DEL_RECUADRO}: ninguna" in r.dictamen
        assert "Tarifa de referencia (catálogo oficial, no pactada)" in r.dictamen
        assert "440-DIGSA-DMBUG-2025" in r.dictamen and "no se usó como pactada" in r.dictamen
        ev = r.evidencia_tarifa
        assert ev["es_referencia"] is True
        assert "terminó el 30/07/2026" in ev["contrato_apartado"]
        assert ev["fila_del_catalogo"]["fuente_archivo"] == "Catálogo oficial HUS"
        assert "la tarifa de referencia" not in ev["las_cifras_del_caso"]["no_se_pudo_leer"]

    def test_mientras_regia_sigue_siendo_la_pactada(self, con_el_440):
        r = self._recuadro(date(2026, 3, 10))
        assert f"📋 {TITULO_DEL_RECUADRO} ·" in r.dictamen
        assert "Tarifa pactada en contrato" in r.dictamen
        assert "2.651.032" in r.dictamen
        assert r.evidencia_tarifa["es_referencia"] is False
        assert r.evidencia_tarifa["contrato_apartado"] is None

    def test_sin_la_fecha_queda_como_estaba(self, con_el_440):
        """Sin fecha no se aparta nada (P-71), igual que en el análisis."""
        r = self._recuadro(None, cierta=False)
        assert "Tarifa pactada en contrato" in r.dictamen

    def test_el_papel_sigue_quitando_el_recuadro(self, con_el_440):
        """El PDF radicable reconoce el recuadro por el comienzo del título."""
        r = self._recuadro(date(2026, 10, 8))
        assert "ninguna. Se muestra la de referencia" in r.dictamen
        limpio = quitar_cuadros_de_trabajo(r.dictamen)
        assert "Tarifa" not in limpio and "ESCRITO" in limpio


class TestElTituloDelRecuadro:
    def test_el_formato_dgh_lo_sigue_reconociendo(self):
        """El Formato DGH quita el recuadro con este patrón; el título nuevo empieza igual."""
        from app.services.exportar_dgh import _HEADERS_BASURA

        info = an._la_tarifa_del_dia_del_servicio(
            _fila_del_440(), eps=DISPENSARIO, fecha=date(2026, 10, 8), cierta=True, req_id="t"
        )
        texto = re.sub(r"<[^>]+>", " ", _generar_banner_tarifa_html(info))
        assert any(p.search(texto) for p in _HEADERS_BASURA)

    def test_la_pantalla_lo_sigue_reconociendo(self):
        """La pantalla quita el recuadro del texto si empieza con «📋 Tarifa pactada»."""
        pagina = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
        assert "t.indexOf('📋 Tarifa pactada') === 0" in pagina
        assert TITULO_DEL_RECUADRO.startswith("Tarifa pactada")


# ── La pantalla: el panel «Lo que usted va a auditar» ───────────────────────

TEXTO = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
SCRIPT = "\n".join(re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", TEXTO, re.S))


def _fuente_de(nombre: str) -> str:
    m = re.search(r"function " + nombre + r"\([^)]*\)\s*\{", SCRIPT)
    assert m, f"no existe la función {nombre}"
    fin = re.search(r"\n\}\n", SCRIPT[m.end() :])
    assert fin, f"no se encontró el cierre de {nombre}"
    return SCRIPT[m.start() : m.end() + fin.end()]


def _pintar(ev: dict) -> str:
    if not shutil.which("node"):
        pytest.skip("sin node")
    programa = (
        "function fmtCOP(v){ return '$ ' + Number(v).toLocaleString('es-CO'); }\n"
        "function fmtFechaCorta(v){ return String(v); }\n"
        "function escHtml(s){ return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;'); }\n"
        + _fuente_de("renderEvidenciaTarifa")
        + "\nprocess.stdout.write(renderEvidenciaTarifa("
        + json.dumps(ev, ensure_ascii=False)
        + "));\n"
    )
    salida = subprocess.run(
        ["node", "-e", programa], capture_output=True, text=True, timeout=30, check=True
    )
    return salida.stdout


class TestElPanelEnPantalla:
    def _ev(self, fecha):
        info = an._la_tarifa_del_dia_del_servicio(
            _fila_del_440(), eps=DISPENSARIO, fecha=fecha, cierta=True, req_id="t"
        )
        info["valor_facturado"] = 3000000.0
        return an._evidencia_de_la_tarifa(info)

    def test_la_de_referencia_no_se_llama_pactada(self):
        html = _pintar(self._ev(date(2026, 10, 8)))
        assert "Tarifa de referencia (no pactada)" in html
        assert "De referencia (no pactado)" in html
        assert "Pactado en el contrato" not in html and ">Tarifa pactada<" not in html
        assert "terminó el 30/07/2026" in html
        assert "de la tarifa de referencia" in html and "lo decide usted" in html
        assert "por encima de lo pactado" not in html

    def test_la_del_contrato_que_regia_sigue_igual(self):
        html = _pintar(self._ev(date(2026, 3, 10)))
        assert "Pactado en el contrato" in html
        assert "Tarifa pactada" in html
        assert "Tarifa de referencia" not in html
