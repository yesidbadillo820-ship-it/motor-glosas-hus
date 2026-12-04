"""Lo que salió en la prueba en vivo de Glosas ADRES (10-11-2026).

Yesid: «dale, arregle los tres». En la copia de prueba, con un paquete ficticio
(`bitacora/2026-11-10_1435_prueba-y-error-de-glosas-adres.md`):

1. La misma factura decía $ 590.400 en la lista y «$ 578.400 según el ADRES» al
   abrirla. La ruta se prueba en tests/test_api/test_glosas_adres.py; aquí, que
   la tarjeta use la cifra completa y diga cuánto es de glosa total.
2. Con un filtro puesto, los contadores de los demás estados salían en cero. De
   paso: si el estado escogido no tenía facturas, desaparecían los botones del
   filtro y «Ver todas las facturas» no lo quitaba.
3. Arriba salían las pestañas viejas «Mando · Tablero · Glosas ADRES»; en la
   página nueva Mando y Tablero son de «7 · Informes».
"""

from __future__ import annotations

import json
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


_FMT = "function fmtCOP(v){ return '$ ' + Number(v).toLocaleString('es-CO'); }"


class TestLaTarjetaDelValorGlosado:
    def test_usa_la_cifra_completa_y_dice_la_glosa_total(self):
        guion = (
            _FMT
            + _funcion("gaValorGlosadoAdres")
            + _funcion("gaNotaValorGlosado")
            + "var r = {valor_glosado: 578400, valor_glosado_adres: 590400, valor_glosas_totales: 12000};"
            "console.log(JSON.stringify([gaValorGlosadoAdres(r), gaNotaValorGlosado(r)]));"
        )
        valor, nota = _node(guion)
        assert valor == 590400
        assert nota.startswith("según el ADRES · incluye $ 12") and "de glosa total" in nota

    def test_sin_glosa_total_dice_lo_de_siempre(self):
        guion = (
            _FMT
            + _funcion("gaValorGlosadoAdres")
            + _funcion("gaNotaValorGlosado")
            + "var r = {valor_glosado: 731800, valor_glosado_adres: 731800, valor_glosas_totales: 0};"
            "var viejo = {valor_glosado: 5000};"
            "console.log(JSON.stringify([gaNotaValorGlosado(r), gaValorGlosadoAdres(viejo)]));"
        )
        assert _node(guion) == ["según el ADRES", 5000]

    def test_la_tarjeta_la_usa(self):
        pintar = _funcion("gaPintar")
        # 25-11-2026: con `_paPesos`, que escribe los centavos si los hay.
        # `fmtCOP` redondea: la HUS314460 decía $ 1.126.809 con 1.126.808,50.
        assert "_paPesos(gaValorGlosadoAdres(r))" in pintar
        assert "escHtml(gaNotaValorGlosado(r))" in pintar


class TestLosContadoresDelFiltro:
    def test_cuentan_sobre_todas_las_facturas(self):
        guion = (
            _funcion("gaConteoEstados")
            + "console.log(JSON.stringify(gaConteoEstados([{estado:'PENDIENTE'},{estado:'CERRADA'},"
            "{estado:'EN PROCESO'},{estado:'PENDIENTE'}])));"
        )
        assert _node(guion) == {"total": 4, "PENDIENTE": 2, "EN PROCESO": 1, "CERRADA": 1}

    def test_la_lista_pide_tambien_las_que_no_estan_filtradas(self):
        cargar = _funcion("gaCargarLista")
        assert "if(GA_FILTRO_ESTADO) pedidos.push(fetch(base" in cargar
        pintar = _funcion("gaPintarLista")
        assert "var conteo = gaConteoEstados(todas);" in pintar
        assert "['', 'Todas', conteo.total]" in pintar

    def test_el_filtro_vacio_no_deja_sin_botones(self):
        pintar = _funcion("gaPintarLista")
        assert "No hay facturas en estado '+escHtml(GA_FILTRO_ESTADO)+'. '+" in pintar
        assert "Oprima «Todas» para verlas todas." in pintar
        assert "GA_FILTRO_ESTADO = '';" in _funcion("gaVolverALista")


class TestLasPestanasViejas:
    def _pintar(self, embebida: bool) -> str:
        guion = (
            "var hosts = [{innerHTML: 'x', getAttribute: function(){ return 'glosas-adres'; }}];"
            "global.document = {querySelectorAll: function(){ return hosts; }};"
            f"global.EMBEBIDA = {{activa: {str(embebida).lower()}}};"
            "global.window = {EMBEBIDA: EMBEBIDA, USER_ROL: 'SUPER_ADMIN'};"
            + _funcion("pintarRepTabbars")
            + "pintarRepTabbars(); console.log(JSON.stringify(hosts[0].innerHTML));"
        )
        return _node(guion)

    def test_dentro_de_la_pagina_nueva_no_salen(self):
        assert self._pintar(True) == ""

    def test_en_la_pagina_vieja_siguen(self):
        html = self._pintar(False)
        assert "⚡ Mando" in html and "📄 Glosas ADRES" in html
