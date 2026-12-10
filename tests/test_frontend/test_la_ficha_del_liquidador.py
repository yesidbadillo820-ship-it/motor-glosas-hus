"""La pantalla nueva del liquidador: la estructura que pidió Yesid, sin cifras a mano.

27-10-2026. «Consulta Normativa y Liquidador de Tarifas» se rehízo con la
estructura de la página de Arkangel que mostró Yesid («mira como esta
estruturada esta pagina»). Estas pruebas leen el HTML: el orden de las
secciones, que ninguna cifra quede escrita en el panel (todas llegan de
GET /tarifa-liquidador/ficha), que un 2025 sin dato no salga como $0, los
estados de carga y error, y lo de siempre de la calculadora. Que se vea bien
en claro y en oscuro lo mide la prueba del navegador
(`test_todo_se_lee_y_se_entra_sin_estorbos.py::test_la_pantalla_de_verdad`).
"""

from __future__ import annotations

import re
from pathlib import Path

HTML = Path("static/index.html").read_text(encoding="utf-8")
_I = HTML.index('<div class="panel" id="p-consulta-normativa">')
PANEL = HTML[_I : HTML.index("<!-- MULTI-CONCEPTO -->", _I)]
_J = HTML.index("// ─── La ficha del liquidador (27-10-2026)")
FICHA_JS = HTML[_J : HTML.index("async function consultarNormativa(", _J)]
_K = HTML.index("// ─── Liquidador de tarifas (SOAT UVB")
LIQUIDADOR_JS = HTML[_K : HTML.index("async function consultarNormativa(", _K)]


def _funcion(nombre: str) -> str:
    m = re.search(r"(?:async )?function " + re.escape(nombre) + r"\(", HTML)
    assert m, nombre
    fin = HTML.find("\n}\n", m.start())
    return HTML[m.start() : fin]


class TestLaEstructura:
    def test_las_secciones_en_su_orden(self):
        orden = [
            'id="liq-entrada"',
            'id="liq-datos-clave"',
            'id="liq-calculadora"',
            'id="liq-pasos"',
            'id="liq-frecuentes"',
            'id="liq-topes"',
            'id="liq-uvb-uvt"',
            'id="liq-errores"',
            'id="liq-incluye"',
            'id="liq-preguntas"',
            'id="liq-fuentes"',
        ]
        posiciones = [PANEL.index(x) for x in orden]
        assert posiciones == sorted(posiciones)

    def test_las_largas_van_plegadas(self):
        for sid in ("liq-topes", "liq-uvb-uvt", "liq-errores", "liq-incluye", "liq-preguntas"):
            assert f'<details id="{sid}"' in PANEL

    def test_la_biblioteca_tiene_su_propio_panel(self):
        """11-11-2026 (P-188). Era el último cuadro del liquidador: quien
        buscaba una norma bajaba toda la pantalla. Ahora es la pestaña
        «Normas», con su panel; el del liquidador ya no la trae."""
        liquidador = PANEL[: PANEL.index('<div class="panel" id="p-normas">')]
        normas = PANEL[PANEL.index('<div class="panel" id="p-normas">') :]
        assert "cn-pregunta" not in liquidador and "cn-resultados" not in liquidador
        assert 'id="cn-pregunta"' in normas
        assert 'id="cn-resultados" aria-live="polite"' in normas


class TestNingunaCifraEscritaAMano:
    def test_el_panel_no_trae_cifras(self):
        for cifra in (
            "12.110",
            "11.552",
            "58.375",
            "58.364",
            "1.507",
            "1.508",
            "2.594",
            "10.024",
            "150+",
            "52.374",
        ):
            assert cifra not in PANEL, cifra

    def test_ni_sitios_de_terceros(self):
        # 27-10-2026 (ronda 2): tampoco el nombre del asistente ni el de su empresa, ni
        # el del manual de terceros con que se cotejó (Cartera lee la pantalla, no el
        # taller). Se mira el panel y todo el código del liquidador.
        bajo = PANEL.lower() + LIQUIDADOR_JS.lower()
        for nombre in ("miscuentasmedicas", "arkangel", "consultorsalud", "claude", "anthropic"):
            assert nombre not in bajo, nombre

    def test_la_lista_de_grupos_sale_de_la_ficha(self):
        assert "d.grupos_quirurgicos" in FICHA_JS
        for codigo in ("39117", "39301", "39000"):
            assert codigo not in FICHA_JS


class TestLaPlata:
    def test_un_peso_nulo_es_raya_y_no_cero(self):
        cuerpo = _funcion("_liqPesos")
        assert "'—'" in cuerpo and "fmtCOP(v)" in cuerpo

    def test_los_valores_de_la_ficha_pasan_por_el_ayudante(self):
        assert "fmtCOP(" not in FICHA_JS.replace("fmtCOP(v)", "")

    def test_la_calculadora_tambien(self):
        liq = _funcion("liquidarTarifa")
        assert "_liqPesos(r.valor_pesos)" in liq
        assert "var fmt = function" not in liq


class TestLosEstados:
    def test_carga_con_aria_busy_y_esqueleto(self):
        # 27-10-2026 (revisión): «Datos clave» va plegado, para que la calculadora
        # se vea al entrar; sigue avisando que carga.
        assert '<details id="liq-datos-clave" class="liq-plegable" aria-busy="true">' in PANEL
        assert '<summary id="liq-datos-clave-t">' in PANEL
        assert "skeleton-line" in PANEL

    def test_la_ficha_maneja_el_error_y_se_puede_reintentar(self):
        cuerpo = _funcion("liqFichaCargar")
        assert "r.status === 401" in cuerpo and "catch(e)" in cuerpo
        assert "alert(" not in FICHA_JS
        assert "Reintentar" in _funcion("_liqError")
        assert "liqFichaCargar(true)" in _funcion("_liqFichaError")
        assert "Sin verificar: no se pudo leer la ficha del servidor" in FICHA_JS

    def test_vacio_dice_que_falta_el_catalogo(self):
        assert "El catálogo SOAT no está completo en este equipo" in FICHA_JS

    def test_se_carga_al_abrir_la_pantalla(self):
        assert "if(id==='consulta-normativa') liqFichaCargar();" in HTML


class TestElGrupoQuirurgico:
    def test_el_modo_y_sus_campos(self):
        assert '<fieldset class="liq-modo">' in PANEL and "<legend>Buscar por</legend>" in PANEL
        assert 'name="liq-modo" value="grupo"' in PANEL
        assert '<select id="liq-grupo">' in PANEL
        assert 'id="liq-grupo-resultados" aria-live="polite"' in PANEL

    def test_una_liquidacion_a_la_vez_y_sin_alert(self):
        cuerpo = _funcion("liquidarGrupo")
        assert "_LIQ_GRUPO_BUSCANDO" in cuerpo and "btn.disabled = true" in cuerpo
        assert "/tarifa-liquidador/grupo?grupo=" in cuerpo
        assert "r.status === 401" in cuerpo and "alert(" not in cuerpo

    def test_avisa_lo_que_no_hace(self):
        assert "No liquida procedimientos múltiples ni bilaterales" in PANEL


class TestElAnio2025:
    def test_el_selector_trae_2025(self):
        # 09-12-2026 (P-120): el selector lleva además onchange (la entidad vuelve a
        # buscar el % del contrato en la malla cuando cambia el año).
        selector = re.search(r'<select id="liq-anio"[^>]*>.*?</select>', PANEL, re.S).group(0)
        assert '<option value="2026" selected>2026</option>' in selector
        assert '<option value="2025">2025</option>' in selector

    def test_la_columna_del_otro_anio_sale_del_servidor(self):
        liq = _funcion("liquidarTarifa")
        assert "d.anios_comparados" in liq and "r.por_anio" in liq
        assert "_liqCeldaAnio(cmp)" in liq

    def test_no_verificado_se_dice(self):
        assert "no_verificado: ['es-revisar', 'No verificado']" in FICHA_JS


class TestAccesibleYLegible:
    def test_las_tablas_tienen_caption_y_scope(self):
        assert FICHA_JS.count("<caption>") >= 4
        assert 'scope="col"' in FICHA_JS and 'scope="row"' in FICHA_JS

    def test_existe_sr_only(self):
        assert ".sr-only{" in HTML and 'class="sr-only"' in FICHA_JS

    def test_sin_el_fondo_claro_escrito_a_mano(self):
        assert "#f0fdfa,#ccfbf1" not in PANEL
        assert "body.dark #p-consulta-normativa .form-card" in HTML

    def test_los_enlaces_solo_https_y_sin_referer(self):
        assert "/^https:\\/\\//.test(f.enlace)" in FICHA_JS
        assert 'rel="noopener noreferrer"' in FICHA_JS

    def test_de_usted(self):
        for voseo in ("Escribí", "Pegá", "tenés", "podés"):
            assert voseo not in PANEL and voseo not in FICHA_JS
