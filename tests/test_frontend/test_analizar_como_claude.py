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
CSP = (RAIZ / "static" / "csp-analizar.js").read_text(encoding="utf-8")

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
    """Al enviar, la guía pregunta uno por uno lo que falta: la entidad, la
    factura y las fechas, y desde el 19-10 también la etapa y el valor
    aceptado. Yesid: «P-74 - debe preguntar» (MP-03)."""

    TODO = "{eps:'COOSALUD EPS', factura:'HUS0000541440', f_rad:'2026-04-02', f_rec:'2026-05-10'}"

    def test_con_todo_pregunta_la_etapa_y_el_valor(self, tmp_path):
        assert _json("paQueFalta(" + self.TODO + ", {})", tmp_path) == ["etapa", "valor"]

    def test_contestados_ya_no_pregunta_nada(self, tmp_path):
        falta = _json("paQueFalta(" + self.TODO + ", {etapa:true, valor:true})", tmp_path)
        assert falta == []

    def test_sin_nada_pregunta_en_este_orden(self, tmp_path):
        assert _json("paQueFalta({}, {})", tmp_path) == [
            "eps",
            "factura",
            "fechas",
            "etapa",
            "valor",
        ]

    def test_otra_sin_definir_cuenta_como_sin_entidad(self, tmp_path):
        falta = _json(
            "paQueFalta({eps:'OTRA / SIN DEFINIR', factura:'X', f_rad:'2026-01-01',"
            " f_rec:'2026-01-02'}, {etapa:true, valor:true})",
            tmp_path,
        )
        assert falta == ["eps"]

    def test_con_una_sola_fecha_todavia_faltan(self, tmp_path):
        falta = _json(
            "paQueFalta({eps:'SURA', factura:'X', f_rad:'2026-01-01'}, {etapa:true, valor:true})",
            tmp_path,
        )
        assert falta == ["fechas"]

    def test_lo_que_ya_se_pregunto_no_se_vuelve_a_preguntar(self, tmp_path):
        """Si el gestor dijo «seguir sin el dato» u «OTRA», no se le pregunta en
        bucle: la guía contesta y sigue. Con la fecha de recepción puesta, la de
        radicación tampoco se vuelve a pedir."""
        falta = _json(
            "paQueFalta({f_rec:'2026-01-02'}, {eps:true, factura:true, fechas:true, etapa:true,"
            " valor:true})",
            tmp_path,
        )
        assert falta == []

    def test_la_fecha_de_recepcion_tambien_se_puede_saltar(self, tmp_path):
        """19-11-2026 (PN-60): la fecha de recepción ya no es obligatoria; si queda
        vacía, el motor la toma del libro de recepción. Cambia PN-51, que no la
        dejaba saltar."""
        falta = _json(
            "paQueFalta({}, {eps:true, factura:true, fechas:true, etapa:true, valor:true})",
            tmp_path,
        )
        assert falta == []

    @pytest.mark.parametrize("modo", ["aceptar_total", "aceptar_parcial"])
    def test_con_el_concepto_marcado_el_valor_lo_pone_el_modo(self, tmp_path, modo):
        falta = _json(
            "paQueFalta(Object.assign(" + self.TODO + ", {modo:'" + modo + "'}), {})", tmp_path
        )
        assert falta == ["etapa"]

    def test_el_tono_no_se_pregunta(self, tmp_path):
        """El tono va a la vista en su pastilla; MP-03 solo nombra etapa y valor."""
        falta = _json("paQueFalta({}, {})", tmp_path)
        assert "tono" not in falta

    def test_la_etapa_que_dice_la_glosa(self, tmp_path):
        assert (
            correr("paEtapaDelTexto('COOSALUD RATIFICA LA GLOSA TA0201')", tmp_path)
            == "RATIFICACION"
        )
        assert correr("paEtapaDelTexto('COOSALUD TA0201 DIFERENCIA')", tmp_path) == ""

    def test_la_guia_marca_la_etapa_que_dice_la_glosa(self, tmp_path):
        antes = (
            "document.getElementById = function(id){"
            " return id === 'f-glosa' ? {value:'NUEVA EPS RATIFICA LA GLOSA SO3401'} :"
            " (id === 'etapa-v' ? {value:'INICIAL'} : null); };"
        )
        html = correr("paGuiaControl(paGuiaPaso('etapa'))", tmp_path, antes)
        marcada = html.split('pa-op-sugerida"', 1)[1].split("</button>", 1)[0]
        assert "Ratificación" in marcada and "lo dice la glosa" in marcada
        assert html.count("pa-op-sugerida") == 1

    def test_cambiarla_en_su_pastilla_cuenta_como_contestada(self):
        cuerpo = HTML.split("function paGuiaResponder(v){", 1)[1].split("\n}\n", 1)[0]
        assert "else if(p.id === 'etapa' || p.id === 'valor') paYaContestado(p.id);" in cuerpo


class TestLaFacturaDelTexto:
    """La factura que trae la glosa se OFRECE; el gestor la confirma (10-09).

    Desde la cuarta revisión en contra (20-10) la que se ofrece es la de LA
    FILA, con la regla del servidor (`paFacturaDeLaFila`): la que la entidad
    nombra dentro de la observación (FA2702) es la otra factura.
    paFacturaDelTexto queda para las preguntas a los PDF."""

    def test_una_sola_factura_se_ofrece(self, tmp_path):
        f = correr("paFacturaDelTexto('TA0201 FACTURA HUS0000541440 VALOR $85.000')", tmp_path)
        assert f == "HUS0000541440"

    def test_la_de_la_fila_se_ofrece(self, tmp_path):
        assert (
            correr("paFacturaDeLaFila('HUS0000541440\\tTA0201 TARIFA $85.000')", tmp_path)
            == "HUS0000541440"
        )
        assert (
            correr("paFacturaDeLaFila('FACTURA HUS548170 - TA0201 TARIFA $85.000')", tmp_path)
            == "HUS548170"
        )

    def test_la_que_nombra_la_observacion_no_se_ofrece(self, tmp_path):
        """FA2702: la entidad nombra la OTRA factura, donde dice que ya se cobró."""
        fa2702 = (
            "FA2702 - COBRO DOBLE: EL SERVICIO YA FUE FACTURADO EN LA FACTURA "
            "HUS0000514201 - CUPS 890701 - CONSULTA DE URGENCIAS - Valor objetado: $ 45.000"
        )
        assert correr(f"paFacturaDeLaFila('{fa2702}')", tmp_path) == ""
        assert (
            correr("paFacturaDeLaFila('TA0201 FACTURA HUS0000541440 VALOR $85.000')", tmp_path)
            == ""
        )

    def test_la_guia_y_la_pastilla_ofrecen_la_de_la_fila(self):
        assert "(paFacturaDeLaFila() || '')" in HTML
        assert "factura_sugerida: (fac || pregunta) ? '' : paFacturaDeLaFila(texto)" in HTML
        # Para decidir si lo pegado es OTRA glosa cuenta cualquier factura del
        # texto (MP-01): borrar de más es el lado seguro.
        assert "var facTexto = pegado ? paFacturaDelTexto(nuevo) : '';" in HTML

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
        assert 'data-pa-accion="usar-factura" data-pa-dato="HUS0000541440"' in html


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

    def test_la_pantalla_no_tiene_manejadores_en_linea(self, panel):
        """La CSP estricta bloquea onclick/oninput/etc. escritos en el HTML."""
        assert not re.search(r"\son[a-z]+\s*=\s*[\"']", panel, re.I)
        assert 'src="/static/csp-analizar.js"' in HTML

    def test_los_conceptos_de_la_factura_no_tienen_manejadores_en_linea(self):
        """Se pintan al buscar la factura: sus botones van por delegación, como el resto."""
        assert 'data-pa-accion="cargar-concepto"' in HTML
        assert 'data-pa-accion="modo-concepto"' in HTML
        assert 'data-pa-cambio="valor-parcial"' in HTML
        assert 'data-pa-accion="responder-todos-conceptos"' in HTML
        assert 'data-pa-accion="ocultar-conceptos"' in HTML
        assert 'data-pa-accion="ver-glosa"' in HTML
        assert 'onclick="cargarConceptoDeFactura' not in HTML
        assert 'onchange="setValorParcial' not in HTML
        assert "'responder-todos-conceptos': function" in CSP
        assert "'valor-parcial': function" in CSP

    def test_el_menu_que_abre_analizar_no_tiene_onclick(self):
        """El botón del menú lateral que lleva a esta pantalla también va por delegación."""
        assert 'data-pa-accion="sidebar-tab" data-pa-dato="analizar"' in HTML
        assert "sidebarTab(this,'analizar')" not in HTML
        assert "'sidebar-tab': function" in CSP

    def test_la_flecha_de_la_caja_es_el_boton_de_analizar(self, panel):
        caja = panel.split('id="pa-caja"', 1)[1].split('id="pa-menu-mas"', 1)[0]
        assert 'id="btn-analizar" data-pa-accion="enviar"' in caja
        assert "enviar: function" in CSP and "paEnviar();" in CSP

    def test_con_todos_los_campos_abiertos_analiza_de_una(self):
        cuerpo = HTML.split("function paEnviar(){", 1)[1].split("\n}\n", 1)[0]
        assert "if(form && !form.hidden) return analizar();" in cuerpo

    def test_la_guia_completa_ya_no_arranca_sola(self):
        assert "if(document.getElementById('pa-guia')) paGuiaArrancar();" not in HTML
        menu = HTML.split('id="pa-menu-mas"', 1)[1].split('id="pa-menu-modelo"', 1)[0]
        assert 'data-pa-accion="guia"' in menu, (
            "La guía completa tiene que seguir a un clic, en el «+»."
        )
        assert "paGuiaArrancar();" in CSP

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
        # 12-11-2026: pide solo las cifras (`?solo_cifras=true`); antes bajaba la
        # lista entera para pintar tres números.
        assert (
            "fetch('/alertas/vencimientos"
            in HTML.split("async function paVencimientos(){", 1)[1].split("\n}\n", 1)[0]
        )

    def test_los_atajos_del_inicio_siguen(self, panel):
        for accion in ("preparar-dia", "borradores", "espera-eps", "importar-recepcion"):
            assert f'data-pa-accion="{accion}"' in panel, accion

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
        assert "paOlvidarLaGlosaAnterior()" in cuerpo
        limpia = HTML.split("function paOlvidarLaGlosaAnterior(){", 1)[1].split("\n}\n", 1)[0]
        assert "fp.value = ''" in limpia

    def test_el_mismo_campo_de_siempre(self, panel):
        """La caja ES el campo del texto: «Responder», el lote y el análisis
        leen #f-glosa."""
        assert panel.count('id="f-glosa"') == 1
        assert re.search(r'<div class="pa-caja" id="pa-caja">\s*<textarea id="f-glosa"', panel)

    def test_el_proveedor_no_se_nombra_en_la_caja(self, panel):
        caja = panel.split('id="pa-caja"', 1)[1].split('id="pa-pastillas"', 1)[0]
        for p in PROVEEDORES:
            assert p not in caja, p


class TestLaPlataQueSeManda:
    """Revisión en contra del 19-10, después de fusionar el #975: lo que la
    pastilla dice que se acepta tiene que ser lo que se manda."""

    @pytest.mark.parametrize(
        "escrito,pesos",
        [
            ("1.200.000", 1200000),
            ("1200000", 1200000),
            ("$ 85.000", 85000),
            ("85.000,50", 85000.5),
            ("1,200,000", 1200000),
            ("85000,5", 85000.5),
            ("85000.50", 85000.5),
            ("0", 0),
        ],
    )
    def test_la_cifra_se_lee_en_pesos_colombianos(self, tmp_path, escrito, pesos):
        """«1.200.000» quedaba en 1,2: el campo numérico dejaba un solo punto."""
        assert _json("paLeerPesos(" + json.dumps(escrito) + ")", tmp_path) == pesos

    @pytest.mark.parametrize("escrito", ["1.2.3", "doce mil", "1.20", "12.5", "12,3456", ""])
    def test_lo_que_no_se_deja_leer_no_se_escribe(self, tmp_path, escrito):
        assert _json("paLeerPesos(" + json.dumps(escrito) + ")", tmp_path) is None

    def test_la_aceptacion_total_marcada_en_el_concepto_se_ve(self, tmp_path):
        """Con «Aceptar 100 %» marcado, analizar() manda aceptar_total: la
        pastilla no puede decir «se defiende todo»."""
        html = _pastillas({"texto": "x", "modo": "aceptar_total", "valor": "0"}, tmp_path)
        assert "todo el concepto" in html
        assert "se defiende todo" not in html

    def test_la_aceptacion_parcial_marcada_dice_cuanto(self, tmp_path):
        html = _pastillas({"texto": "x", "modo": "aceptar_parcial", "parcial": 40000}, tmp_path)
        assert "40.000" in html and "parcial" in html

    def test_una_glosa_nueva_no_hereda_el_concepto_anterior(self):
        """Nueva glosa, Empezar de nuevo y otra glosa pegada encima usan la misma
        limpieza: el concepto marcado (y su «Aceptar 100 %») no pasa a la siguiente."""
        limpia = HTML.split("function paOlvidarLaGlosaAnterior(){", 1)[1].split("\n}\n", 1)[0]
        for borra in (
            "window._concepto_modo_actual = null;",
            "window._concepto_valor_parcial = 0;",
            "window._conceptoEnCurso = null;",
            "window._glosa_id_actual = null;",
        ):
            assert borra in limpia, borra
        for funcion in ("function nuevaGlosa(){", "function paCambioDeTexto(ev){"):
            cuerpo = HTML.split(funcion, 1)[1].split("\n}\n", 1)[0]
            assert "paOlvidarLaGlosaAnterior()" in cuerpo, funcion
        # «Empezar de nuevo» es «Nueva glosa» y algo más (tono y buscador de CUPS).
        limpiar = HTML.split("function paLimpiarFormulario(){", 1)[1].split("\n}\n", 1)[0]
        assert "nuevaGlosa();" in limpiar


class TestLaGlosaAbiertaDesdeMisGlosas:
    """El re-análisis (POST /glosas/{id}/reanalizar) recibe el tono, el modo y el
    valor aceptado desde el 19-10. Yesid: «P-79 - debe respectar» (MP-08)."""

    FIRMA = "async function reanalizarConIA(glosaId, yaConfirmado, plata){"

    def _reanalizar(self):
        return HTML.split(self.FIRMA, 1)[1].split("\n}\n", 1)[0]

    def test_solo_se_pregunta_el_valor(self):
        """Lo demás (factura, fechas, entidad) es lo guardado y no se usa."""
        cuerpo = HTML.split("function paEnviar(){", 1)[1].split("\n}\n", 1)[0]
        abierta = cuerpo.split("if(window._glosa_id_actual){", 1)[1].split("return analizar();", 1)[
            0
        ]
        assert "cola:['valor']" in abierta
        assert cuerpo.index("if(window._glosa_id_actual){") < cuerpo.index("paQueFalta(")

    def test_las_pastillas_ofrecen_solo_el_valor_y_el_tono(self, tmp_path):
        html = _pastillas(
            {
                "texto": "x",
                "factura": "HUS1",
                "f_rad": "2026-01-02",
                "f_rec": "2026-02-03",
                "glosa_abierta": 7,
            },
            tmp_path,
        )
        assert "Glosa #7 abierta" in html and "valor aceptado que se ve aquí" in html
        for paso in ("factura", "fechas", "etapa"):
            assert 'data-pa-accion="editar" data-pa-dato="' + paso + '"' not in html, paso
        assert 'data-pa-accion="editar" data-pa-dato="valor"' in html, (
            "El valor viaja en el re-análisis (MP-08)."
        )
        assert 'data-pa-accion="editar" data-pa-dato="tono"' in html, "El tono también."

    def test_el_reanalisis_manda_lo_que_se_ve(self):
        cuerpo = self._reanalizar()
        assert "getElementById('tono-v')" in cuerpo
        assert "cuerpo.valor_aceptado = String(plata.valor || 0);" in cuerpo
        assert "cuerpo.valor_aceptado_parcial = Number(plata.parcial || 0);" in cuerpo
        assert "modo_respuesta: (plata && plata.modo) || 'defender'" in cuerpo
        # 18-11-2026: el cuerpo lo manda paRehacerPorDetras, con su número.
        assert "var r = await paRehacerPorDetras(glosaId, cuerpo, _espera);" in cuerpo
        assert "body: JSON.stringify(cuerpo)" in _funcion("paRehacerPorDetras")

    def test_la_flecha_le_pasa_la_plata_de_la_caja(self):
        assert "return reanalizarConIA(idActivo, true, plataAbierta);" in HTML
        # 19-10 (revisión de la pantalla): la plata de las pastillas sale de una
        # función, para que los demás botones de re-analizar manden lo mismo.
        assert "var plataAbierta = paPlataDeLaGlosaAbierta();" in HTML
        trozo = HTML.split("function paPlataDeLaGlosaAbierta(){", 1)[1].split("\n}\n", 1)[0]
        # El valor, con el lector único de «Valor aceptado» (revisión b del 19-10).
        assert "window._concepto_modo_actual" in trozo and "paValorAceptadoDelCampo()" in trozo

    def test_la_caja_vacia_no_frena_el_reanalisis(self):
        """Al abrir la glosa la caja queda vacía y el re-análisis usa el texto
        guardado; la regla de los 15 caracteres frenaba la flecha (19-10)."""
        cuerpo = HTML.split("async function analizar(modoOverride){", 1)[1]
        assert cuerpo.index("if(window._glosa_id_actual){") < cuerpo.index("if(glosa.length<15){")

    def test_abrir_la_glosa_trae_su_valor_aceptado(self):
        # Escrito como lo lee paLeerPesos (revisión c del 19-10: «512.4» no se leía).
        assert "if(_vaGuardado) _vaGuardado.value = paPesosParaElCampo(g.valor_aceptado);" in HTML

    @pytest.mark.parametrize("modo", ["aceptar_total", "aceptar_parcial"])
    def test_la_pastilla_dice_la_aceptacion_que_se_manda(self, tmp_path, modo):
        html = _pastillas(
            {"texto": "x", "factura": "HUS1", "glosa_abierta": 7, "modo": modo, "parcial": 5000},
            tmp_path,
        )
        assert "marcado en la lista de conceptos" in html
        assert "se defiende todo" not in html

    def test_mientras_se_rehace_la_flecha_no_lanza_otro(self):
        """Lo encontró la revisión: Ctrl+Enter abría otro análisis de la misma factura."""
        cuerpo = self._reanalizar()
        assert cuerpo.index("_flecha.disabled = true") < cuerpo.index("paRehacerPorDetras(")
        assert "if(_laApague) _flecha.disabled = false;" in cuerpo.split("}finally{", 1)[1]

    def test_el_panel_viejo_pide_cuanto_en_la_parcial(self):
        cuerpo = HTML.split("async function aplicarReanalizar(loAceptado){", 1)[1].split(
            "\n}\n", 1
        )[0]
        assert "if(modo === 'aceptar_parcial'){" in cuerpo
        assert "cuerpo.valor_aceptado_parcial = pesos;" in cuerpo


class TestUnSoloAnalisisALaVez:
    def test_ctrl_enter_no_lanza_otro_encima(self):
        cuerpo = HTML.split("function paEnviar(){", 1)[1].split("\n}\n", 1)[0]
        guarda = cuerpo.index("(boton && boton.disabled) || (window._lote && window._lote.activo)")
        assert guarda < cuerpo.index("analizar()")

    def test_la_flecha_no_queda_muerta_tras_un_error(self):
        cuerpo = HTML.split("(function bootBotonAnalizar(){", 1)[1].split("})();", 1)[0]
        assert "if(!btn.disabled) btn.classList.remove('loading');" in cuerpo


class TestLoSaltadoValeParaEseTexto:
    def test_otra_glosa_vuelve_a_preguntar(self):
        # 19-10 (revisión de la pantalla): con el texto cambiado se renueva lo
        # saltado, salvo la etapa y el valor (una vez por glosa, MP-03); otra
        # glosa lo vacía todo. El comportamiento está en
        # test_revision_pantalla_1910.py::TestUnaVezPorGlosa.
        cuerpo = HTML.split("function paEnviar(){", 1)[1].split("\n}\n", 1)[0]
        assert "paSaltadosDelTexto(datos.texto);" in cuerpo
        limpia = HTML.split("function paOlvidarLaGlosaAnterior(){", 1)[1].split("\n}\n", 1)[0]
        assert "PA_SALTADOS = {};" in limpia


class TestOtraGlosaNoHeredaLaEntidad:
    """19-10-2026, Yesid: «mire este erro garrafal, dice contracto de dispensario
    y no el de coosalud». Pegó una glosa de COOSALUD encima de una del
    Dispensario: la entidad siguió siendo el Dispensario y el recuadro mostró
    el contrato 440-DIGSA/DMBUG-2025."""

    def test_pegar_otra_glosa_encima_es_otra_glosa(self, tmp_path):
        viejo = "DISPENSARIO MEDICO. TA0201 DIFERENCIA EN EL VALOR DE LA CONSULTA."
        nuevo = "COOSALUD ENTIDAD PROMOTORA DE SALUD S.A. CL0101 1461112 EL CARGO POR ESTANCIA"
        js = "paEsOtraGlosa(" + json.dumps(viejo) + "," + json.dumps(nuevo) + ", 'insertFromPaste')"
        assert correr(js, tmp_path) == "true"

    def test_borrar_todo_todavia_no_dice_que_viene(self, tmp_path):
        """Cambió a propósito con P-80 (revisión en contra del 19-10): borrar la
        glosa para escribir una pregunta a los PDF se llevaba los PDF, la
        factura y la glosa abierta. La caja vacía ya no decide: decide la glosa
        que llegue después (test_preguntas_a_los_pdf.py,
        TestLaPreguntaNoEsOtraGlosa)."""
        viejo = "DISPENSARIO MEDICO. TA0201 DIFERENCIA EN EL VALOR DE LA CONSULTA."
        assert (
            correr(
                "paEsOtraGlosa(" + json.dumps(viejo) + ", '', 'deleteContentBackward')", tmp_path
            )
            == "false"
        )

    @pytest.mark.parametrize(
        "nuevo",
        [
            "DISPENSARIO MEDICO. TA0201 DIFERENCIA EN EL VALOR DE LA CONSULTA. Y ALGO MAS",
            "DISPENSARIO MEDICO. TA0201 DIFERENCIA EN EL VALOR DE LA CONSULT",
            "URGENTE. DISPENSARIO MEDICO. TA0201 DIFERENCIA EN EL VALOR DE LA CONSULTA.",
        ],
    )
    def test_escribir_o_corregir_no_es_otra_glosa(self, tmp_path, nuevo):
        viejo = "DISPENSARIO MEDICO. TA0201 DIFERENCIA EN EL VALOR DE LA CONSULTA."
        assert (
            correr("paEsOtraGlosa(" + json.dumps(viejo) + "," + json.dumps(nuevo) + ")", tmp_path)
            == "false"
        )

    def test_la_primera_glosa_no_borra_nada(self, tmp_path):
        """Con la caja vacía (o casi), escoger la entidad y después pegar no la pierde."""
        assert (
            correr(
                "paEsOtraGlosa('', 'COOSALUD EPS. TA0201 DIFERENCIA', 'insertFromPaste')", tmp_path
            )
            == "false"
        )

    def test_la_entidad_que_nombra_el_texto(self, tmp_path):
        norm = "function(s){return String(s||'').toUpperCase().replace(/[^A-Z0-9 ]/g,' ').replace(/\\s+/g,' ').trim();}"
        opciones = json.dumps(["OTRA / SIN DEFINIR", "DISPENSARIO MEDICO", "COOSALUD", "NUEVA EPS"])
        texto = json.dumps("COOSALUD ENTIDAD PROMOTORA DE SALUD S.A. CL0101")
        assert (
            correr("paEntidadDelTexto(" + texto + "," + opciones + "," + norm + ")", tmp_path)
            == "COOSALUD"
        )

    def test_la_entidad_que_choca_con_el_texto_se_pregunta(self, tmp_path):
        falta = _json(
            "paQueFalta({eps:'DISPENSARIO MEDICO', eps_en_texto:'COOSALUD', factura:'X',"
            " f_rad:'2026-01-01', f_rec:'2026-01-02'}, {etapa:true, valor:true})",
            tmp_path,
        )
        assert falta == ["eps"]

    def test_el_choque_se_ve_y_se_arregla_con_un_clic(self, tmp_path):
        html = _pastillas(
            {"texto": "x", "eps": "DISPENSARIO MEDICO", "eps_en_texto": "COOSALUD"}, tmp_path
        )
        assert (
            "La glosa dice <b>COOSALUD</b> y la entidad elegida es <b>DISPENSARIO MEDICO</b>"
            in html
        )
        assert 'data-pa-accion="usar-entidad" data-pa-dato="COOSALUD"' in html

    def test_el_recuadro_del_contrato_se_pide_otra_vez_si_cambia_la_entidad(self):
        cuerpo = HTML.split("async function paPreviewLive(){", 1)[1].split("\n}\n", 1)[0]
        assert "const clave = texto + '\\u0001' + eps;" in cuerpo
        pintar = HTML.split("function paPintarPastillas(){", 1)[1].split("\n}\n", 1)[0]
        assert "paPreviewLiveDebounced()" in pintar

    def test_la_caja_avisa_cuando_llega_otra_glosa(self):
        assert "conectar('f-glosa', 'input'" in CSP and "paCambioDeTexto(ev);" in CSP
        cuerpo = HTML.split("function paCambioDeTexto(ev){", 1)[1].split("\n}\n", 1)[0]
        assert "paOlvidarLaGlosaAnterior();" in cuerpo
        limpia = HTML.split("function paOlvidarLaGlosaAnterior(){", 1)[1].split("\n}\n", 1)[0]
        for borra in (
            "sel.options[0].value",
            "'f-factura'",
            "'f-rad'",
            "window._glosa_id_actual = null;",
            "ficha-asistente-ia",
        ):
            assert borra in limpia, borra


class TestUnaTeclaNoEsOtraGlosa:
    """Revisión en contra del 19-10: corregir una letra al comienzo («TA0201»
    → «TA0202») se tomaba como otra glosa y borraba la factura, las fechas, el
    valor aceptado y los PDF."""

    VIEJO = "TA0201 - CONSULTA, INTERCONSULTA O ATENCION DOMICILIARIA - CUPS 890202"

    @pytest.mark.parametrize(
        "tipo", ["insertText", "deleteContentBackward", "deleteContentForward", ""]
    )
    def test_escribir_al_comienzo_no_borra_nada(self, tmp_path, tipo):
        nuevo = "X" + self.VIEJO[1:]
        js = (
            "paEsOtraGlosa("
            + json.dumps(self.VIEJO)
            + ","
            + json.dumps(nuevo)
            + ","
            + json.dumps(tipo)
            + ")"
        )
        assert correr(js, tmp_path) == "false"

    def test_pegar_algo_que_empieza_igual_tampoco(self, tmp_path):
        nuevo = self.VIEJO + " Y LA OBSERVACION DE LA ENTIDAD"
        js = (
            "paEsOtraGlosa("
            + json.dumps(self.VIEJO)
            + ","
            + json.dumps(nuevo)
            + ", 'insertFromPaste')"
        )
        assert correr(js, tmp_path) == "false"


# Una página de mentira para correr en Node lo que lee y escribe los campos.
_PAGINA = r"""
var window = globalThis;
var _el = {};
function _campo(id, valor, opciones){
  var attrs = {};
  _el[id] = {id: id, value: valor, innerHTML: '', options: (opciones || []).map(function(v){ return {value: v}; }),
    getAttribute: function(k){ return (k in attrs) ? attrs[k] : null; },
    setAttribute: function(k, v){ attrs[k] = String(v); },
    removeAttribute: function(k){ delete attrs[k]; },
    classList: {toggle: function(){}}};
  return _el[id];
}
document.getElementById = function(id){ return _el[id] || null; };
function _normalizarParaMatch(s){ return String(s || '').toUpperCase().replace(/[^A-Z0-9 ]/g, ' ').replace(/\s+/g, ' ').trim(); }
var _avisos = [];
function toast(t, m){ _avisos.push(t); }
"""


class TestLasPastillasVuelven:
    """Lo encontró la revisión en contra (19-10): tras «Nueva glosa», si la glosa
    siguiente daba las mismas pastillas, la región quedaba en blanco para
    siempre, porque se vaciaba sin olvidar lo último pintado."""

    def test_vaciar_y_volver_a_pintar_lo_mismo(self, tmp_path):
        antes = (
            _PAGINA
            + "_campo('pa-pastillas', ''); _campo('eps-sel', 'OTRA / SIN DEFINIR', ['OTRA / SIN DEFINIR']);"
            + "_campo('f-glosa', 'COOSALUD EPS. TA0201 DIFERENCIA EN EL VALOR $ 85.000');"
            + "paPintarPastillas();"
            + "var primera = _el['pa-pastillas'].innerHTML;"
            + "_el['f-glosa'].value = ''; paPintarPastillas();"
            + "var vacia = _el['pa-pastillas'].innerHTML;"
            + "_el['f-glosa'].value = 'COOSALUD EPS. SO3401 FALTA LA EPICRISIS $ 230.000'; paPintarPastillas();"
        )
        r = _json(
            "{primera: primera.length, vacia: vacia, otra: _el['pa-pastillas'].innerHTML}",
            tmp_path,
            antes,
        )
        assert r["primera"] > 0 and r["vacia"] == ""
        assert "Faltan las fechas" in r["otra"], "la glosa siguiente se quedó sin pastillas"


class TestLoPegadoConUnaGlosaAbierta:
    """Lo encontró la revisión en contra (19-10). Al abrir una glosa de Mis glosas
    la caja queda vacía; lo que se pegaba ahí se botaba, porque la flecha
    rehacía la glosa abierta con lo guardado."""

    def _pegar(self, tmp_path, texto, tipo="insertFromPaste"):
        antes = (
            _PAGINA
            + "var _olvidos = 0;"
            + "function paOlvidarLaGlosaAnterior(){ _olvidos++; window._glosa_id_actual = null; }"
            + "_campo('eps-sel', 'COOSALUD', ['OTRA / SIN DEFINIR', 'COOSALUD', 'NUEVA EPS']);"
            + "_campo('f-factura', 'HUS0000541440');"
            + "_campo('f-glosa', "
            + json.dumps(texto)
            + ");"
            + "window._glosa_id_actual = 4; _paTextoPrevio = '';"
            + "paCambioDeTexto({inputType: "
            + json.dumps(tipo)
            + "});"
        )
        return _json(
            "{abierta: window._glosa_id_actual, olvidos: _olvidos, avisos: _avisos,"
            " factura: _el['f-factura'].value}",
            tmp_path,
            antes,
        )

    def test_un_concepto_de_la_misma_factura_se_analiza_con_sus_datos(self, tmp_path):
        r = self._pegar(tmp_path, "TA0201 DIFERENCIA EN EL VALOR DE LA CONSULTA $ 85.000")
        assert r["abierta"] is None, "la flecha seguiría rehaciendo la #4 y botando lo pegado"
        assert r["olvidos"] == 0 and r["factura"] == "HUS0000541440"
        assert r["avisos"] == ["Se analiza lo pegado"]

    @pytest.mark.parametrize(
        "texto",
        [
            "NUEVA EPS. FACTURA HUS0000888888. TA0201 DIFERENCIA EN EL VALOR",
            "NUEVA EPS. TA0201 DIFERENCIA EN EL VALOR DE LA CONSULTA",
        ],
    )
    def test_otra_factura_u_otra_entidad_es_otra_glosa(self, tmp_path, texto):
        r = self._pegar(tmp_path, texto)
        assert r["olvidos"] == 1 and r["abierta"] is None

    def test_escribir_no_suelta_la_glosa_abierta(self, tmp_path):
        r = self._pegar(tmp_path, "TA0201 DIFERENCIA EN EL VALOR", tipo="insertText")
        assert r["abierta"] == 4 and r["olvidos"] == 0

    def test_la_etapa_que_se_ve_es_la_que_usa_el_servidor(self):
        cuerpo = HTML.split("function paPintarPastillas(){", 1)[1].split("\n}\n", 1)[0]
        assert "(window._glosa_id_actual && window._glosa_abierta_etapa)" in cuerpo
        # 17-11-2026 (P-221): la etapa la dice el servidor (etapa_al_reanalizar),
        # que rehace como ratificación la glosa que la entidad ratificó. Con un
        # motor que todavía no la mande, la guardada, como antes.
        assert (
            "window._glosa_abierta_etapa = g.etapa_al_reanalizar || g.etapa || 'RESPUESTA';" in HTML
        )

    def test_con_la_glosa_abierta_no_se_ofrece_lo_que_no_se_usa(self, tmp_path):
        html = _pastillas(
            {
                "texto": "NUEVA EPS HUS0000888888",
                "factura_sugerida": "HUS0000888888",
                "eps": "COOSALUD",
                "eps_en_texto": "NUEVA EPS",
                "glosa_abierta": 4,
            },
            tmp_path,
        )
        assert (
            'data-pa-accion="usar-entidad"' not in html
            and 'data-pa-accion="usar-factura"' not in html
        )

    def test_el_correo_pegado_tampoco_hereda(self):
        cuerpo = HTML.split("async function paPegarCorreoEPS(){", 1)[1].split("\n}\n", 1)[0]
        assert cuerpo.index("paOlvidarLaGlosaAnterior();") < cuerpo.index(
            "epsSel.value = opt.value"
        )

    def test_el_caso_de_ejemplo_se_ve_en_la_caja(self):
        cuerpo = HTML.split("function cargarCasoEjemplo(){", 1)[1].split("\n}\n", 1)[0]
        assert "paOlvidarLaGlosaAnterior();" in cuerpo and "paPintarPastillas();" in cuerpo


class TestLaUltimaVueltaDeLaRevision:
    """Lo que confirmaron los verificadores al cerrar la revisión en contra (19-10)."""

    @pytest.mark.parametrize(
        "nuevo",
        [
            # Se seleccionó «TA0202» y se pegó «TA0203» con Ctrl+V.
            "TA0203 - CONSULTA, INTERCONSULTA O ATENCION DOMICILIARIA - CUPS 890202",
            # El corrector cambió una palabra cerca del comienzo.
            "TA0202 - CONSULTAS, INTERCONSULTA O ATENCION DOMICILIARIA - CUPS 890202",
            # Se pegó otro CUPS encima del CUPS.
            "TA0202 - CONSULTA, INTERCONSULTA O ATENCION DOMICILIARIA - CUPS 890301",
        ],
    )
    def test_pegar_un_codigo_encima_del_codigo_no_es_otra_glosa(self, tmp_path, nuevo):
        viejo = "TA0202 - CONSULTA, INTERCONSULTA O ATENCION DOMICILIARIA - CUPS 890202"
        js = "paEsOtraGlosa(" + json.dumps(viejo) + "," + json.dumps(nuevo) + ", 'insertFromPaste')"
        assert correr(js, tmp_path) == "false"

    def _pegar_encima(self, tmp_path, viejo, nuevo):
        antes = (
            _PAGINA
            + "var _olvidos = 0;"
            + "function paOlvidarLaGlosaAnterior(){ _olvidos++; }"
            + "_campo('eps-sel', 'COOSALUD', ['OTRA / SIN DEFINIR', 'COOSALUD']);"
            + "_campo('f-factura', 'HUS0000541440');"
            + "_campo('f-glosa', "
            + json.dumps(nuevo)
            + ");"
            + "_paTextoPrevio = "
            + json.dumps(viejo)
            + ";"
            + "paCambioDeTexto({inputType: 'insertFromPaste'});"
        )
        return _json("{olvidos: _olvidos}", tmp_path, antes)["olvidos"]

    PLANTILLA = (
        "COOSALUD EPS. GLOSA TA0201 DIFERENCIA EN EL VALOR DE LA CONSULTA DE LA FACTURA {f}."
        " SE OBJETA EL MAYOR VALOR COBRADO FRENTE A LA TARIFA PACTADA EN EL CONTRATO."
    )

    def test_la_misma_plantilla_con_otra_factura_es_otra_glosa(self, tmp_path):
        """El texto casi igual no basta: si nombra otra factura, los campos son de otra."""
        viejo = self.PLANTILLA.format(f="HUS0000541440")
        nuevo = self.PLANTILLA.format(f="HUS0000549506")
        assert self._pegar_encima(tmp_path, viejo, nuevo) == 1

    def test_la_misma_plantilla_con_la_misma_factura_no(self, tmp_path):
        viejo = self.PLANTILLA.format(f="HUS0000541440")
        nuevo = viejo.replace("TA0201", "TA0202")
        assert self._pegar_encima(tmp_path, viejo, nuevo) == 0

    def test_los_centavos_se_ven_como_se_mandan(self, tmp_path):
        antes = (
            "function fmtNumCentavos(v){ return Number(v).toLocaleString('es-CO',"
            " {minimumFractionDigits: 2, maximumFractionDigits: 2}); }"
        )
        html = correr(
            "paPastillasHTML({texto: 'x', factura: 'HUS1', valor: 85000.5})", tmp_path, antes
        )
        assert "85.000,50" in html and "85.001" not in html

    def test_el_menu_automatico_se_cierra_al_salir_con_tab(self):
        cuerpo = HTML.split("function paMenu(id, boton){", 1)[1].split("\n}\n", 1)[0]
        assert "document.addEventListener('focusin'" in cuerpo
        assert "document.querySelector('.pa-menu:not([hidden])')" in cuerpo

    def test_la_caja_de_conceptos_se_lee_en_oscuro(self):
        assert "body.dark #f-factura-conceptos{ background:#F5F7FA !important; }" in HTML

    def test_los_avisos_dicen_lo_que_hace_el_servidor(self):
        # MP-04 (19-10, «P-75 - se suma»): lo subido ya no reemplaza.
        assert "Lo que subió se suma a los " in HTML
        assert "<b>en lugar</b> del texto de los soportes del servidor" not in HTML
        assert "Sin número de factura el motor no puede mirar el servidor" not in HTML


def _funcion(nombre: str) -> str:
    """El código de una función de la página que queda fuera del tramo de `correr()`."""
    i = HTML.index("function " + nombre + "(")
    return HTML[i : HTML.index("\n}\n", i) + 3]


class TestLaEtapaYElValorSinTrampas:
    """MP-03 (P-74), lo que encontró el mapa de la revisión del 19-10."""

    @pytest.mark.parametrize(
        "cola,esperado",
        [
            (
                ["etapa", "valor"],
                "Antes de analizar le confirmo <b>la etapa y el valor aceptado</b>.",
            ),
            (["valor"], "Antes de analizar le confirmo <b>el valor aceptado</b>."),
            (["eps", "fechas", "etapa", "valor"], "me faltan <b>2 datos</b> y le confirmo"),
            (["factura"], "Antes de analizar me falta <b>un dato</b>."),
        ],
    )
    def test_la_etapa_y_el_valor_se_confirman_no_faltan(self, tmp_path, cola, esperado):
        assert esperado in correr("paGuiaEncabezado(" + json.dumps(cola) + ")", tmp_path)

    def test_manda_la_etapa_que_leyo_el_servidor(self, tmp_path):
        """El servidor reconoce «mantiene la glosa»; la regla corta de la pantalla no
        tiene por qué saberlo todo."""
        texto = "COOSALUD SE MANTIENE LA GLOSA SO3401 POR FALTA DE EPICRISIS"
        antes = "PA_ETAPA_SUGERIDA = {texto: " + json.dumps(texto) + ", etapa: 'RATIFICACION'};"
        assert correr("paEtapaDelTexto(" + json.dumps(texto) + ")", tmp_path, antes) == (
            "RATIFICACION"
        )
        antes = "PA_ETAPA_SUGERIDA = {texto: " + json.dumps(texto) + ", etapa: 'INICIAL'};"
        assert correr("paEtapaDelTexto(" + json.dumps(texto) + ")", tmp_path, antes) == ""

    def test_la_conciliacion_no_se_marca_como_ratificacion(self, tmp_path):
        texto = "ACTA DE CONCILIACION COOSALUD RATIFICA"
        antes = "PA_ETAPA_SUGERIDA = {texto: " + json.dumps(texto) + ", etapa: 'CONCILIACION'};"
        assert correr("paEtapaDelTexto(" + json.dumps(texto) + ")", tmp_path, antes) == ""

    def test_cada_concepto_arranca_con_el_valor_en_cero(self):
        """Plata: «Analizar todos» mandaba a todos los conceptos el valor aceptado
        que había quedado en el campo, y el servidor cambiaba la defensa por una
        aceptación."""
        cuerpo = _funcion("cargarConceptoDeFactura")
        assert (
            "var vacp = document.getElementById('f-valacp'); if(vacp) vacp.value = '0';" in cuerpo
        )
        assert cuerpo.index("vacp.value = '0'") < cuerpo.index("window._concepto_modo_actual =")

    def test_marcar_aceptar_en_el_concepto_cargado_se_ve_y_se_manda(self, tmp_path):
        js = (
            "var window = globalThis; var _pintado = 0;"
            "function paPintarPastillas(){ _pintado++; }"
            "function paLeerPesos(v){ return Number(String(v).replace(/\\./g, '')) || null; }"
            + _funcion("paModoDeLaFila")
            + _funcion("paSincronizarModo")
            + "window._concepto_modos = {c7: 'aceptar_parcial'}; window._concepto_parciales = {c7: '80.000'};"
            "window._conceptoClaveActual = 'c7'; paSincronizarModo('c7');"
            "var r1 = [window._concepto_modo_actual, window._concepto_valor_parcial, _pintado];"
            "window._concepto_modos.c9 = 'aceptar_total'; paSincronizarModo('c9');"
            "var r2 = [window._concepto_modo_actual, _pintado];"
            "window._glosa_id_actual = 12; window._concepto_modos.g12 = 'aceptar_total'; paSincronizarModo('g12');"
            "var r3 = [window._concepto_modo_actual, _pintado];"
        )
        r = _json("[r1, r2, r3]", tmp_path, js)
        assert r[0] == ["aceptar_parcial", 80000, 1]
        assert r[1] == ["aceptar_parcial", 1], "otra fila de la lista no cambia el concepto cargado"
        assert r[2] == ["aceptar_total", 2], "la fila de la glosa abierta sí (MP-08)"


class TestAutomaticoOPensarAFondo:
    """MP-06 (19-10-2026, Yesid: «P-77 - si»). El gestor escoge «Automático» o
    «Pensar a fondo», sin nombres de proveedor; el modelo, solo el administrador."""

    GESTOR = {
        "estado": "LISTA",
        "mensaje": "La redacción automática está lista.",
        "es_admin": False,
    }

    def test_el_gestor_ve_las_dos_opciones_sin_proveedor(self, tmp_path):
        html = correr("paModeloHTML(" + json.dumps(self.GESTOR) + ")", tmp_path)
        assert "Automático" in html and "Pensar a fondo" in html and "gasta más cupo" in html
        for nombre in PROVEEDORES:
            assert nombre not in html, nombre
        assert "SOLO ADMINISTRADOR" not in html

    def test_la_escogida_se_ve_marcada(self, tmp_path):
        antes = "PA_IA.modo = 'profundo';"
        html = correr("paModeloHTML(" + json.dumps(self.GESTOR) + ")", tmp_path, antes)
        marcada = html.split('pa-sel" aria-pressed="true"', 1)[1].split("</button>", 1)[0]
        assert "Pensar a fondo" in marcada

    def test_sin_ia_no_se_ofrece_pensar_a_fondo(self, tmp_path):
        d = dict(self.GESTOR, estado="SIN_IA")
        html = correr("paModeloHTML(" + json.dumps(d) + ")", tmp_path)
        clave = 'data-pa-accion="ia-modo" data-pa-dato="profundo"'
        assert clave in html
        boton = html.split(clave, 1)[0].rsplit("<button", 1)[1]
        assert " disabled" in boton

    def test_el_administrador_escoge_el_modelo(self, tmp_path):
        d = dict(
            self.GESTOR,
            es_admin=True,
            detalle={
                "proveedor": "Groq",
                "escribe_hoy": {"id": "openai/gpt-oss-120b", "nombre": "GPT-OSS 120B"},
                "cadena": [
                    {
                        "id": "openai/gpt-oss-120b",
                        "nombre": "GPT-OSS 120B",
                        "rol": "principal",
                        "disponible": True,
                    },
                    {
                        "id": "openai/gpt-oss-20b",
                        "nombre": "GPT-OSS 20B",
                        "rol": "respaldo",
                        "disponible": False,
                    },
                ],
                "descartados": [],
                "verificacion": "EN_VIVO",
                "de_pago": [],
            },
        )
        html = correr("paModeloHTML(" + json.dumps(d) + ")", tmp_path)
        assert "SOLO ADMINISTRADOR" in html
        assert 'data-pa-accion="ia-modelo" data-pa-dato="openai/gpt-oss-120b"' in html
        assert 'data-pa-accion="ia-modelo" data-pa-dato="openai/gpt-oss-20b"' not in html, (
            "el que no está disponible no se ofrece"
        )

    def test_viaja_al_servidor_y_vuelve_a_automatico(self):
        cuerpo = HTML.split("var multimodalEl = document.getElementById('f-multimodal');", 1)[1][
            :1800
        ]
        # 17-11-2026: viaja el modo de una vez que se escogió, «Pensar a fondo» o
        # «IA de pago» (`paIAEsDeUnaVez`), y no solo el primero.
        assert "if(paIAEsDeUnaVez(PA_IA.modo)) fd.append('modo_ia', PA_IA.modo);" in cuerpo
        assert "if(PA_IA.modelo) fd.append('modelo_groq', PA_IA.modelo);" in cuerpo
        # «Analizar todos» no usa «Pensar a fondo»; el modelo del administrador
        # sí va en el lote (MP-06: «vale hasta que lo cambie, y el botón lo
        # dice»; revisión b del 19-10).
        lote = cuerpo.index("if(!_enLote){")
        assert cuerpo.index("fd.append('modelo_groq'") < lote < cuerpo.index("fd.append('modo_ia'")
        # 19-10 (revisión de la pantalla): vuelve a «Automático» cuando el
        # análisis salió (revisión b: llegó el resultado, no apenas el 202), no
        # al armar el formulario: si un freno de tamaño o la IA lo paraban, la
        # opción ya se había perdido.
        assert "_iaFondo = paIAEsDeUnaVez(PA_IA.modo) ? PA_IA.modo : false;" in cuerpo
        analizar = HTML.split("async function analizar(modoOverride){", 1)[1].split("\n}\n", 1)[0]
        vuelta = analizar.index("if(_iaFondo && PA_IA.modo === _iaFondo) paIAVolverAAutomatico();")
        assert analizar.index("if(!r0.ok){") < vuelta
        assert analizar.index("if(files.length > 10){") < vuelta
        assert analizar.index("renderResult(d);") < vuelta


class TestLaPreguntaNoMuestraLoDeLaGlosa:
    """MP-09: con una pregunta a los PDF, las pastillas de la glosa (fechas,
    etapa, valor, tono) no aplican y estorbaban (visto en el navegador, 19-10)."""

    def test_solo_la_factura_y_los_pdf(self, tmp_path):
        html = _pastillas(
            {"texto": "¿dónde dice?", "factura": "HUS1", "pregunta": True, "pdfs": ["HC.pdf"]},
            tmp_path,
        )
        assert "HUS1" in html and "HC.pdf" in html
        for fuera in ("Faltan las fechas", "Etapa:", "Acepta:", "Tono:"):
            assert fuera not in html, fuera

    def test_el_aviso_de_los_pdf_dice_la_verdad(self):
        assert "Los PDFs no tienen texto plano (puede que requieran OCR" not in HTML
        assert "En los PDF no aparecen la factura, el paciente ni el CUPS" in HTML
