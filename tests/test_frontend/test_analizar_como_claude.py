"""«Analizar glosa» al estilo de la pantalla de inicio de Claude (19-10-2026).

Yesid lo pidió así, con la pantalla de Claude al lado: «que ese apartado me
salga así tal cual osea quitar todo ese ruido visual y se vuelva mas intuitivo
… que coloquen la glosa, como ya se a radicado y el ya recorre todas las
carpetas de radicacion entonces si se requiere subir un soporte se sube».

Quedó una sola caja con el «+», la entidad, el micrófono, «Automático» y la
flecha de enviar. Debajo, en pastillas, lo que el motor sabe de la glosa. Al
enviar, pregunta uno por uno SOLO lo que falta (las reglas de la guía del
10-09 siguen: un dato a la vez, nada se supone a escondidas, no se analiza
hasta tenerlo).

Estas pruebas EJECUTAN con Node las funciones de la caja contra datos armados,
en vez de solo leer el texto del `index.html` (la lección del 20-08: 89
pruebas verdes con el portal caído). Las de `TestEnElCodigo` miran lo que no
se puede correr sin navegador.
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
HTML = INDEX.read_text(encoding="utf-8")

PROVEEDORES = ("Groq", "Claude", "Anthropic", "Gemini", "tokens")


def _trozo(ini: str, fin: str) -> str:
    i = HTML.index(ini)
    return HTML[i : HTML.index(fin, i)]


def correr(expresion: str, tmp_path: Path, antes: str = "") -> str:
    """Corre la guía y la caja en Node y devuelve lo que imprime `expresion`."""
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    ayudas = (
        "function escHtml(v){if(v===null||v===undefined)return '';"
        "return String(v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');}\n"
        "function fmtCOP(n){return '$ ' + Number(n||0).toLocaleString('es-CO');}\n"
        "var document = {addEventListener:function(){}, getElementById:function(){return null;},"
        " querySelector:function(){return null;}, querySelectorAll:function(){return [];}};\n"
    )
    guia = _trozo("var PA_GUIA = { i: 0, datos: {}, arrancada: false };", "// ─── CONTRATOS ───")
    caja = _trozo(
        "// ─── ANALIZAR AL ESTILO CLAUDE (19-10-2026) ───",
        "// ─── CONTRATOS · Metadatos enriquecidos",
    )
    guion = tmp_path / "caja.js"
    guion.write_text(
        ayudas + guia + caja + antes + "\nprocess.stdout.write(String(" + expresion + "));\n",
        encoding="utf-8",
    )
    r = subprocess.run(
        ["node", str(guion)], capture_output=True, text=True, timeout=30, check=False
    )
    assert r.returncode == 0, f"La caja reventó:\n{r.stderr}"
    return r.stdout


def _json(expresion: str, tmp_path: Path, antes: str = ""):
    return json.loads(correr("JSON.stringify(" + expresion + ")", tmp_path, antes))


def _pastillas(datos: dict, tmp_path: Path) -> str:
    return correr("paPastillasHTML(" + json.dumps(datos, ensure_ascii=False) + ")", tmp_path)


class TestSoloPreguntaLoQueFalta:
    """Al enviar, la guía pregunta uno por uno lo que falta, en el orden del 10-09."""

    def test_con_todo_no_pregunta_nada(self, tmp_path):
        falta = _json(
            "paQueFalta({eps:'COOSALUD EPS', factura:'HUS0000541440', f_rad:'2026-04-02',"
            " f_rec:'2026-05-10'}, {})",
            tmp_path,
        )
        assert falta == []

    def test_sin_nada_pregunta_entidad_factura_y_fechas_en_ese_orden(self, tmp_path):
        assert _json("paQueFalta({}, {})", tmp_path) == ["eps", "factura", "fechas"]

    def test_otra_sin_definir_cuenta_como_sin_entidad(self, tmp_path):
        falta = _json(
            "paQueFalta({eps:'OTRA / SIN DEFINIR', factura:'X', f_rad:'2026-01-01',"
            " f_rec:'2026-01-02'}, {})",
            tmp_path,
        )
        assert falta == ["eps"]

    def test_con_una_sola_fecha_todavia_faltan(self, tmp_path):
        falta = _json("paQueFalta({eps:'SURA', factura:'X', f_rad:'2026-01-01'}, {})", tmp_path)
        assert falta == ["fechas"]

    def test_lo_que_ya_se_pregunto_no_se_vuelve_a_preguntar(self, tmp_path):
        """Si el gestor dijo «seguir sin el dato» u «OTRA», no se le pregunta en
        bucle: la guía contesta y sigue."""
        falta = _json("paQueFalta({}, {eps:true, factura:true, fechas:true})", tmp_path)
        assert falta == []

    def test_la_guia_no_pregunta_etapa_valor_ni_tono(self, tmp_path):
        """Esos tres van a la vista en pastillas, con el valor que va a salir;
        se cambian con un clic. Preguntarlos siempre era el formulario de antes."""
        falta = _json("paQueFalta({eps:'SURA', factura:'X', f_rad:'a', f_rec:'b'}, {})", tmp_path)
        assert not {"etapa", "valor", "tono"} & set(falta)


class TestLaFacturaDelTexto:
    """La factura que trae la glosa se OFRECE; el gestor la confirma (10-09)."""

    def test_una_sola_factura_se_ofrece(self, tmp_path):
        f = correr("paFacturaDelTexto('TA0201 FACTURA HUS0000541440 VALOR $85.000')", tmp_path)
        assert f == "HUS0000541440"

    def test_la_misma_escrita_dos_veces_es_una(self, tmp_path):
        f = correr("paFacturaDelTexto('HUS0000541440 ... HUS 541440')", tmp_path)
        assert f == "HUS0000541440"

    def test_dos_facturas_distintas_no_se_escoge_ninguna(self, tmp_path):
        assert correr("paFacturaDelTexto('HUS0000541440 y HUS0000541441')", tmp_path) == ""

    def test_sin_factura_no_inventa(self, tmp_path):
        assert (
            correr("paFacturaDelTexto('TA0201 diferencia de tarifa CUPS 890202')", tmp_path) == ""
        )

    def test_la_sugerida_no_se_escribe_sola(self, tmp_path):
        html = _pastillas(
            {"texto": "FACTURA HUS0000541440", "factura": "", "factura_sugerida": "HUS0000541440"},
            tmp_path,
        )
        assert "¿Es la factura <b>HUS0000541440</b>?" in html
        assert "paUsarFactura('HUS0000541440')" in html


class TestLasPastillas:
    def test_sin_fechas_se_dice_en_ambar(self, tmp_path):
        html = _pastillas({"texto": "x" * 40, "factura": "HUS1"}, tmp_path)
        assert "Faltan las fechas" in html
        trozo = html[: html.index("Faltan las fechas")]
        assert trozo.rsplit("<button", 1)[1].count("pa-falta") == 1

    def test_las_fechas_salen_del_dia_que_son(self, tmp_path):
        """«2026-04-02» es el 2 de abril. Con new Date() salía el 1.º en
        Colombia (la medianoche de Londres)."""
        html = _pastillas({"texto": "x", "f_rad": "2026-04-02", "f_rec": "2026-05-10"}, tmp_path)
        assert "02/04/2026" in html and "10/05/2026" in html

    def test_sin_valor_aceptado_se_defiende_todo(self, tmp_path):
        html = _pastillas({"texto": "VALOR OBJETADO $ 85.000", "valor": "0"}, tmp_path)
        assert "se defiende todo" in html
        assert "85.000" not in html, (
            "La pastilla de lo aceptado no puede tomar lo objetado (06-10)."
        )

    def test_la_etapa_y_el_tono_se_ven_con_su_valor(self, tmp_path):
        html = _pastillas({"texto": "x", "etapa": "RATIFICACION", "tono": "firme"}, tmp_path)
        assert "Etapa: <b>Ratificación</b>" in html
        assert "Tono: <b>Firme</b>" in html

    def test_cuantos_soportes_tiene_el_servidor(self, tmp_path):
        html = _pastillas(
            {
                "texto": "x",
                "factura": "HUS0000541440",
                "soportes": {"estado": "listo", "total": 7, "tipos": ["HEV", "RIPS"]},
            },
            tmp_path,
        )
        assert "<b>7</b> soportes en el servidor" in html
        assert "historia clínica, RIPS" in html

    def test_si_el_servidor_no_tiene_nada_lo_dice(self, tmp_path):
        html = _pastillas(
            {"texto": "x", "factura": "HUS1", "soportes": {"estado": "listo", "total": 0}},
            tmp_path,
        )
        assert "El servidor no tiene soportes de esta factura" in html

    def test_si_no_se_pudo_mirar_no_dice_que_no_hay(self, tmp_path):
        html = _pastillas(
            {"texto": "x", "factura": "HUS1", "soportes": {"estado": "error"}}, tmp_path
        )
        assert "No se pudo mirar el servidor de radicación" in html
        assert "no tiene soportes" not in html

    def test_el_nombre_de_un_pdf_no_se_vuelve_codigo(self, tmp_path):
        html = _pastillas({"texto": "x", "pdfs": ['<img src=x onerror="alert(1)">.pdf']}, tmp_path)
        assert "<img" not in html
        # Dentro de un atributo, sin comillas que lo rompan.
        assert 'aria-label="Quitar &lt;img src=x onerror=alert(1)&gt;.pdf"' in html


class TestQuienRedacta:
    """«Automático»: el mejor modelo que esté funcionando. El nombre del
    proveedor solo lo ve el administrador (decisión del 06-10)."""

    def test_al_gestor_no_se_le_nombra_el_proveedor(self, tmp_path):
        d = {
            "automatico": True,
            "estado": "LISTA",
            "mensaje": "La inteligencia artificial está lista.",
            "es_admin": False,
            "detalle": None,
        }
        html = correr("paModeloHTML(" + json.dumps(d, ensure_ascii=False) + ")", tmp_path)
        assert "Automático" in html and "RECOMENDADO" in html
        for p in PROVEEDORES:
            assert p not in html, p

    def test_al_administrador_se_le_muestra_la_cadena(self, tmp_path):
        d = {
            "automatico": True,
            "estado": "LISTA",
            "mensaje": "Lista.",
            "es_admin": True,
            "detalle": {
                "proveedor": "Groq",
                "escribe_hoy": {"id": "openai/gpt-oss-120b", "nombre": "GPT-OSS 120B"},
                "cadena": [
                    {
                        "id": "openai/gpt-oss-120b",
                        "nombre": "GPT-OSS 120B",
                        "rol": "principal",
                        "disponible": True,
                        "motivo": None,
                    },
                    {
                        "id": "openai/gpt-oss-20b",
                        "nombre": "GPT-OSS 20B",
                        "rol": "respaldo",
                        "disponible": None,
                        "motivo": None,
                    },
                ],
                "descartados": [{"id": "qwen/qwen3-32b", "motivo": "Groq lo retiró el 17-07-2026"}],
                "verificacion": "EN_VIVO",
                "verificado_en": "2026-10-19T15:00:00",
                "aviso": None,
                "de_pago": [{"nombre": "Claude (Anthropic)", "estado": "Apagado: no se paga IA"}],
            },
        }
        html = correr("paModeloHTML(" + json.dumps(d, ensure_ascii=False) + ")", tmp_path)
        assert "Hoy redacta <b>GPT-OSS 120B</b> (Groq)" in html
        assert "qwen/qwen3-32b" in html and "descartado" in html
        assert "de pago" in html

    def test_sin_respuesta_lo_dice(self, tmp_path):
        html = correr("paModeloHTML(null)", tmp_path)
        assert "No se pudo consultar el estado" in html


class TestElTeclado:
    def test_ctrl_enter_analiza(self, tmp_path):
        antes = "\nvar _llamado = 0; paEnviar = function(){ _llamado++; };\n"
        n = correr(
            "(paTeclaEnLaCaja({ctrlKey:true, key:'Enter', preventDefault:function(){}}), _llamado)",
            tmp_path,
            antes,
        )
        assert n == "1"

    def test_enter_solo_no_analiza(self, tmp_path):
        antes = "\nvar _llamado = 0; paEnviar = function(){ _llamado++; };\n"
        n = correr(
            "(paTeclaEnLaCaja({ctrlKey:false, key:'Enter', preventDefault:function(){}}), _llamado)",
            tmp_path,
            antes,
        )
        assert n == "0"


class TestEnElCodigo:
    @pytest.fixture(scope="class")
    def panel(self):
        return HTML.split('id="p-analizar"', 1)[1].split("<!-- DASHBOARD -->", 1)[0]

    def test_la_flecha_de_la_caja_es_el_boton_de_analizar(self, panel):
        caja = panel.split('id="pa-caja"', 1)[1].split('id="pa-menu-mas"', 1)[0]
        assert 'id="btn-analizar" onclick="paEnviar()"' in caja

    def test_con_todos_los_campos_abiertos_analiza_de_una(self):
        cuerpo = HTML.split("function paEnviar(){", 1)[1].split("\n}\n", 1)[0]
        assert "if(form && !form.hidden) return analizar();" in cuerpo

    def test_la_guia_completa_ya_no_arranca_sola(self):
        assert "if(document.getElementById('pa-guia')) paGuiaArrancar();" not in HTML
        menu = HTML.split('id="pa-menu-mas"', 1)[1].split('id="pa-menu-modelo"', 1)[0]
        assert "paGuiaArrancar();" in menu, (
            "La guía completa tiene que seguir a un clic, en el «+»."
        )

    def test_el_tablero_de_la_derecha_ya_no_esta(self, panel):
        """Las cifras del mes, entidades, causales y el «Copilot» viven en
        Tablero, Mi día y Vencimientos."""
        for pieza in (
            'id="landing-hero"',
            'id="land-total"',
            'id="land-insights"',
            "copilot-banner",
            "pa-empty-rich",
        ):
            assert pieza not in panel, pieza

    def test_lo_que_vence_sigue_a_la_vista(self, panel):
        assert 'id="pa-vence"' in panel
        assert (
            "fetch('/alertas/vencimientos'"
            in HTML.split("async function paVencimientos(){", 1)[1].split("\n}\n", 1)[0]
        )

    def test_los_atajos_del_inicio_siguen(self, panel):
        for f in (
            "prepararElDia()",
            "verBorradoresAutoPilot()",
            "verBandejaEsperaEPS()",
            "'/importar-recepcion'",
        ):
            assert f in panel, f

    def test_la_lectura_avanzada_de_pago_es_solo_del_administrador(self, panel):
        """G-24 (30-09): no se gasta en IA de pago hasta que el motor funcione."""
        i = panel.index('id="f-multimodal"')
        detalles = panel[panel.rindex("<details", 0, i) : i]
        assert 'data-solo-admin="1"' in detalles and 'style="display:none"' in detalles

    def test_los_conceptos_de_la_factura_no_quedan_escondidos(self, panel):
        """Vivían dentro del formulario: con la guía, «Analizar todos» no se veía."""
        form = panel.split('id="pa-form-clasico"', 1)[1]
        assert 'id="f-factura-conceptos"' not in form
        assert 'id="f-factura-conceptos"' in panel

    def test_una_glosa_nueva_no_se_lleva_los_pdf_de_la_anterior(self):
        cuerpo = HTML.split("function nuevaGlosa(){", 1)[1].split("\n}\n", 1)[0]
        assert "fp.value = ''" in cuerpo

    def test_el_mismo_campo_de_siempre(self, panel):
        """La caja ES el campo del texto: «Responder», el lote y el análisis
        leen #f-glosa."""
        assert panel.count('id="f-glosa"') == 1
        assert re.search(r'<div class="pa-caja" id="pa-caja">\s*<textarea id="f-glosa"', panel)

    def test_el_proveedor_no_se_nombra_en_la_caja(self, panel):
        caja = panel.split('id="pa-caja"', 1)[1].split('id="pa-pastillas"', 1)[0]
        for p in PROVEEDORES:
            assert p not in caja, p
