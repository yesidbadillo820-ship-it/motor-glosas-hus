"""La pantalla del liquidador y de la biblioteca: lo que se ve cuadra con lo que se calcula.

27-10-2026, revisión de «Consulta Normativa y Liquidador de Tarifas» (pedido de
Yesid: «vamos a trabajar en este apartado»). Defectos de pantalla comprobados:
Enter no buscaba (el campo usaba `oninput`, que no trae la tecla); con la sesión
vencida salía un `alert` y quedaba «Buscando…» para siempre; dos clics lanzaban
dos búsquedas; el factor de una pactada salía como el código crudo
«SOAT_PORCENTAJE»; decía «42 resultado(s)» y pintaba 30; la fórmula de abajo era
solo la de la primera fila; la biblioteca pintaba nombres sin escapar y tenía dos
bloques que leían campos que el servidor nunca manda.
"""

from __future__ import annotations

import re
from pathlib import Path

HTML = Path("static/index.html").read_text(encoding="utf-8")


def _funcion(nombre: str, hasta: str) -> str:
    i = HTML.index(f"async function {nombre}(")
    return HTML[i : HTML.index(hasta, i)]


LIQ = _funcion("liquidarTarifa", "function _liquidadorManualHtml(")
CN = _funcion("consultarNormativa", "// ─── R54 P1")
NORMAS = _funcion("listarNormas", "async function validarDictamen(")


def test_enter_busca():
    campo = re.search(r'<input id="liq-q"[^>]*>', HTML).group(0)
    assert "onkeydown=\"if(event.key==='Enter')liquidarTarifa();\"" in campo
    assert "oninput" not in campo


def test_la_sesion_vencida_no_deja_buscando():
    assert "alert(" not in LIQ
    assert "r.status === 401" in LIQ


def test_dos_clics_no_lanzan_dos_busquedas():
    assert "_LIQ_BUSCANDO" in LIQ


def test_los_resultados_se_anuncian():
    assert 'id="liq-resultados" aria-live="polite"' in HTML
    assert 'id="cn-resultados" aria-live="polite"' in HTML


def test_el_factor_de_la_pactada_y_el_contrato_vencido():
    assert "r.factor_texto" in LIQ
    assert "CONTRATO_VENCIDO" in LIQ
    assert "CONTRATO VENCIDO" in LIQ


def test_dice_cuantos_se_muestran():
    assert "d.total_mostrados" in LIQ


def test_la_formula_va_en_cada_fila():
    assert "d.resultados[0].formula" not in LIQ
    assert "escHtml(r.formula" in LIQ


def test_la_uvb_sale_del_servidor():
    assert 'id="liq-unidades"' in HTML
    assert "d.uvb_vigente" in LIQ


def test_la_biblioteca_escapa_lo_que_pinta():
    assert "escHtml(n.nombre)" in NORMAS and "escHtml(n.titulo" in NORMAS
    # 11-11-2026: los fallos ya no muestran `e.message` («Failed to fetch»): van
    # por `quePasoConElPedido` y los pinta `_cnAviso`, que escapa lo que recibe.
    for cuerpo in (NORMAS, CN):
        assert "_cnAviso('es-error', quePasoConElPedido(e))" in cuerpo
        assert "e.message" not in cuerpo
    aviso = HTML[HTML.index("function _cnAviso(") :][:260]
    assert "escHtml(texto)" in aviso


def test_sin_los_bloques_que_nunca_llegan():
    assert "data.homologacion_cups" not in CN
    assert "data.busqueda_cups" not in CN


def test_avisa_que_la_lista_no_esta_verificada():
    assert "data.aviso" in CN
