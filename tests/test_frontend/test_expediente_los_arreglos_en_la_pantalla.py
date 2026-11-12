"""La pantalla «Expediente» después de la prueba y error.

12-11-2026 (PN-36). Yesid: «dale, arregle todos y siga con el siguiente botón».
Lo que se vio en la pantalla, y aquí se vigila que no vuelva:

- «Inteligencia» no cargaba desde el 19-08: se quedaba en «Barriendo la
  operación…», con el error «INTEL is not defined»;
- «Ver toda la factura» pintaba el resumen y lo borraba ella misma al instante;
- la caja decía «ID de glosa o factura», sin botón, y cuando no encontraba nada
  dejaba debajo el expediente de la búsqueda anterior;
- la ficha decía «GLOSA #7913», «PAGADOR» y «AUDITOR» (con un correo), y la
  línea de tiempo abría un «detalle técnico» en crudo;
- sin constancia, afirmaba «Contrato … vigente al…» sin decir con qué fecha;
- de «Mi día», «Mi desempeño» e «Inteligencia» no había cómo volver, y «Abrir en
  Analizar» dejaba el menú marcando «Expediente»;
- un texto de «vos» y errores que solo decían «error 500».

Las funciones de la página se corren de verdad, con Node.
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
V2_BASE = (RAIZ / "static" / "v2" / "v2-base.js").read_text(encoding="utf-8")
V2_EMBEBIDAS = (RAIZ / "static" / "v2" / "v2-embebidas.js").read_text(encoding="utf-8")

con_node = pytest.mark.skipif(not shutil.which("node"), reason="node no está instalado")


def _funcion(nombre: str, texto: str = HTML) -> str:
    m = re.search(r"(?:async )?function " + re.escape(nombre) + r"\s*\([^)]*\)\s*\{", texto)
    assert m, f"no está la función {nombre}"
    return texto[m.start() : texto.index("\n}\n", m.end()) + 3]


def _de_una_linea(patron: str) -> str:
    """Una declaración de una línea de la página; vacío si ya no está."""
    m = re.search(patron, HTML, re.M)
    return m.group(0) if m else ""


def _correr(guion: str, tmp_path: Path) -> str:
    archivo = tmp_path / "guion.js"
    archivo.write_text(guion, encoding="utf-8")
    r = subprocess.run(
        ["node", str(archivo)],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
        encoding="utf-8",
    )
    assert r.returncode == 0, f"La pantalla reventó:\n{r.stderr[-1500:]}"
    return r.stdout


def _sin_etiquetas(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


_COMUN = """
function escHtml(v){ if(v===null||v===undefined) return '';
  return String(v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'); }
function fmtCOP(v){ return '$ ' + String(Math.round(v||0)).replace(/\\B(?=(\\d{3})+(?!\\d))/g, '.'); }
function fmtFecha(t){ return 'el día ' + String(t).slice(0, 10); }
function authH(){ return {}; }
var ROL = 'COORDINADOR';
var localStorage = { getItem: function(k){ return k === 'hus_rol' ? ROL : null; } };
var window = { USER_ROL: '' };
var cajas = {};
var document = { getElementById: function(id){ return cajas[id] || (cajas[id] = {innerHTML:'', textContent:'', style:{}, classList:{contains:function(){return false;}}}); } };
"""


# ─── «Inteligencia» volvió a cargar ────────────────────────────────────────


@con_node
def test_inteligencia_pinta_lo_que_le_contesta_el_motor(tmp_path):
    """Faltaban `INTEL` e `intelColor`: se las llevó el cambio del 19-08. La
    pantalla ni le preguntaba al motor."""
    respuesta = {
        "titular": "Hoy hay 1 frente(s) URGENTE(S).",
        "urgentes": 1,
        "valor_en_juego": 2_319_747_945,
        "acciones": [
            {
                "prioridad": 1,
                "icono": "R",
                "titulo": "3.417 glosa(s) YA VENCIDAS sin cerrar",
                "por_que": "En riesgo de perderse por término.",
                "valor_en_juego": 2_319_747_945,
                "pantalla": "vencimientos",
                "etiqueta_boton": "Ir a Vencimientos",
            },
            {
                "prioridad": 3,
                "icono": "?",
                "titulo": "5 análisis con pagador FUERA de la malla",
                "por_que": "Avisar a contratación.",
                "valor_en_juego": 0,
                "pantalla": "malla",
                "etiqueta_boton": "Ver Contratos",
            },
        ],
        "fuentes_caidas": [],
    }
    guion = (
        _COMUN
        + "var pedidas = [];\n"
        + "async function fetch(url){ pedidas.push(url); return {ok:true, status:200, json: async function(){ return "
        + json.dumps(respuesta, ensure_ascii=False)
        + "; }}; }\n"
        + _de_una_linea(r"^var INTEL\s*=.*$")
        + "\n"
        + _de_una_linea(r"^function intelColor\(.*$")
        + "\n"
        + "\n".join(
            _funcion(n)
            for n in (
                "intelBadgeAplicar",
                "intelCargar",
                "intelPintar",
                "_expVacio",
                "_expPorQueNo",
            )
        )
        + "\nintelCargar(true).then(function(){ process.stdout.write(JSON.stringify({"
        + "pedidas: pedidas, cuerpo: cajas['intel-cuerpo'].innerHTML, titular: cajas['intel-titular'].textContent})); });\n"
    )

    d = json.loads(_correr(guion, tmp_path))

    assert d["pedidas"] == ["/inteligencia/diagnostico"]
    assert d["titular"] == "Hoy hay 1 frente(s) URGENTE(S)."
    assert "3.417 glosa(s) YA VENCIDAS sin cerrar" in d["cuerpo"]
    assert "intelIrA('vencimientos')" in d["cuerpo"] and "Ver Contratos" in d["cuerpo"]
    assert "$ 2.319.747.945 en juego" in d["cuerpo"]
    assert "Barriendo" not in d["cuerpo"]


# ─── El expediente de una glosa ────────────────────────────────────────────


def _expediente(**cambios) -> dict:
    datos = {
        "glosa_id": 7913,
        "ficha": {
            "codigo_glosa": "TA0201",
            "factura": "HUS0000997020",
            "eps": "ENTIDAD FICTICIA A",
            "estado": "RESPONDIDA",
            "etapa": "INICIAL",
            "valor_objetado": 25000,
            "valor_aceptado": 0,
            "responsable": "Gestor de prueba",
            "auditor": "gestor@ejemplo.test",
        },
        "versiones_dictamen": 2,
        "constancia_contractual": None,
        "contrato": None,
        "conciliaciones": [],
        "documentos": {"total_documentos": 0, "grupos": []},
        "timeline": [],
        "total_eventos": 0,
        "grupos": [],
        "ve_todo": True,
    }
    datos.update(cambios)
    return datos


def _pintar(datos: dict, tmp_path: Path, rol: str = "COORDINADOR", filtro: str = "") -> str:
    guion = (
        _COMUN
        + f"ROL = {json.dumps(rol)};\n"
        + "var EXP = {datos: "
        + json.dumps(datos, ensure_ascii=False)
        + ", filtro: "
        + json.dumps(filtro)
        + "};\n"
        + "\n".join(
            _funcion(n)
            for n in ("expColorTipo", "expIconoTipo", "expNombreTipo", "expGrupoTipo", "expPintar")
        )
        + "\nexpPintar();\nprocess.stdout.write(cajas['exp-cuerpo'].innerHTML);\n"
    )
    html = _correr(guion, tmp_path)
    assert "undefined" not in html and "null" not in html
    return html


def _contrato(html: str) -> str:
    m = re.search(r'<div class="exp-contrato"[^>]*>(.*?)</div>', html, re.S)
    assert m, "no se pintó el renglón del contrato"
    return _sin_etiquetas(m.group(1))


@con_node
class TestLaFichaEnClaro:
    def test_empieza_por_la_factura_y_dice_entidad_y_responsable(self, tmp_path):
        html = _pintar(_expediente(), tmp_path)

        rotulos = re.findall(r'<div class="exp-dato"><b>(.*?)</b>', html)
        assert rotulos == [
            "Factura",
            "Entidad",
            "Código de la glosa",
            "Estado",
            "Objetado",
            "Aceptado",
            "Responsable",
            "Versiones del escrito",
            "N.º interno",
        ]
        texto = _sin_etiquetas(html)
        assert "Responsable Gestor de prueba" in texto and "N.º interno 7913" in texto
        # Como estaba: «GLOSA #7913», «PAGADOR» y «AUDITOR» con un correo.
        assert "Pagador" not in html and "Auditor" not in html and "Glosa #" not in html
        assert "gestor@ejemplo.test" not in html

    def test_sin_responsable_lo_dice(self, tmp_path):
        datos = _expediente()
        datos["ficha"].update(responsable="", auditor=None)

        assert "Responsable Sin asignar" in _sin_etiquetas(_pintar(datos, tmp_path))

    def test_el_de_consulta_no_tiene_abrir_en_analizar(self, tmp_path):
        """Le salía el botón, y «Analizar» no es de su rol."""
        assert "Abrir en Analizar" in _pintar(_expediente(), tmp_path, rol="AUDITOR")
        consulta = _pintar(_expediente(), tmp_path, rol="VIEWER")
        assert "Abrir en Analizar" not in consulta and "Ver toda la factura" in consulta


@con_node
class TestElContratoSinConstancia:
    """P-45 (Yesid, 28-10-2026): la fecha de radicación no es la del servicio."""

    @pytest.mark.parametrize(
        ("fecha_es", "se_dice"),
        [
            ("radicacion", "que es la fecha de radicación de la factura y no la del servicio"),
            ("recepcion", "que es la fecha en que se recibió la glosa y no la del servicio"),
            ("hoy", "que es la fecha de hoy y no la del servicio"),
        ],
    )
    def test_dice_con_que_fecha_se_miro_y_no_afirma_la_vigencia(self, tmp_path, fecha_es, se_dice):
        """Decía «Contrato C-001-2025 vigente al 2025-09-15», en verde."""
        contrato = {
            "numero": "C-001-2025",
            "factor": 1.0,
            "fecha_evaluada": "2025-09-15",
            "fecha_es": fecha_es,
        }

        html = _pintar(_expediente(contrato=contrato), tmp_path)

        texto = _contrato(html)
        assert "Todavía no hay constancia del contrato" in texto
        assert "el contrato C-001-2025 regía el 15/09/2025, " + se_dice in texto
        assert "vigente" not in texto.lower()
        assert "--exp-c:#16a34a" not in html, "sin constancia no va el verde del veredicto"

    def test_una_pagina_abierta_de_antes_no_dice_que_es_la_del_servicio(self, tmp_path):
        """Si el motor todavía no dice cuál fecha es, se toma por la menos firme."""
        contrato = {"numero": "C-001-2025", "factor": 1.0, "fecha_evaluada": "2025-09-15"}

        assert "que es la fecha de hoy y no la del servicio" in _contrato(
            _pintar(_expediente(contrato=contrato), tmp_path)
        )

    def test_sin_contrato_ni_constancia_lo_dice_de_usted(self, tmp_path):
        texto = _contrato(_pintar(_expediente(), tmp_path))

        assert texto == (
            "⚖️ Contrato: Todavía no hay constancia del contrato: "
            "queda aquí cuando la glosa se analice."
        )

    def test_con_constancia_sigue_mandando_ella(self, tmp_path):
        constancia = {
            "veredicto": "VIGENTE",
            "resumen": "Contrato C-001-2025 vigente el 2025-09-10 (factor 1.0)",
            "fecha_es_del_formulario": True,
        }
        contrato = {"numero": "OTRO", "fecha_evaluada": "2025-09-15", "fecha_es": "radicacion"}

        html = _pintar(_expediente(constancia_contractual=constancia, contrato=contrato), tmp_path)

        assert _contrato(html) == (
            "⚖️ Contrato: Contrato C-001-2025 vigente el 2025-09-10 (factor 1.0)"
        )
        assert "--exp-c:#16a34a" in html


_LINEA = [
    {
        "timestamp": "2026-11-12T16:38:00+00:00",
        "tipo": "AUDIT_ELIMINAR_GLOSA",
        "actor": "coordinacion@ejemplo.test",
        "quien": "Coordinación (ficticia)",
        "que_paso": "Borró la glosa",
        "grupo": "cambios",
        "detalle": "motivo: duplicada",
        "metadata": {"campo": None, "ip": "10.1.2.3"},
        "datos": [{"nombre": "Equipo", "valor": "10.1.2.3"}],
    },
    {
        "timestamp": "2026-11-11T15:00:00+00:00",
        "tipo": "AI_CALL",
        "actor": "gestor@ejemplo.test",
        "quien": "Gestor de prueba",
        "que_paso": "Llamada a la IA",
        "grupo": "ia",
        "detalle": "modelo-de-prueba (anthropic) · tardó 2,5 s",
        "metadata": {},
        "datos": [],
    },
]
_GRUPOS = [{"id": "cambios", "nombre": "Cambios"}, {"id": "ia", "nombre": "IA"}]


@con_node
class TestLaLineaDeTiempoEnClaro:
    def test_dice_que_paso_y_quien_y_los_datos_van_en_renglones(self, tmp_path):
        """Decía «ELIMINAR GLOSA», el correo y `{"campo": null, "ip": …}`."""
        html = _pintar(_expediente(timeline=_LINEA, total_eventos=2, grupos=_GRUPOS), tmp_path)

        texto = _sin_etiquetas(html)
        assert "Línea de tiempo · 2 renglones" in texto
        assert "Borró la glosa" in texto and "Llamada a la IA" in texto
        assert "Coordinación (ficticia) · el día 2026-11-12" in texto
        assert "<summary>Más datos</summary><dl><dt>Equipo</dt><dd>10.1.2.3</dd></dl>" in html
        # Sin datos no se ofrece abrir nada.
        assert html.count("<summary>Más datos</summary>") == 1
        assert "detalle técnico" not in html and "{&quot;" not in html and '{"' not in html
        assert "ELIMINAR GLOSA" not in html and "AI CALL" not in html
        assert "coordinacion@ejemplo.test" not in html

    def test_los_botones_son_los_que_manda_el_motor(self, tmp_path):
        html = _pintar(_expediente(timeline=_LINEA, total_eventos=2, grupos=_GRUPOS), tmp_path)

        chips = re.findall(
            r'<button class="auto-chip[^"]*" onclick="expFiltrar\(\'(.*?)\'\)">', html
        )
        assert chips == ["", "cambios", "ia"]

    def test_un_boton_deja_solo_lo_suyo(self, tmp_path):
        html = _pintar(
            _expediente(timeline=_LINEA, total_eventos=2, grupos=_GRUPOS), tmp_path, filtro="ia"
        )

        assert "Llamada a la IA" in html and "Borró la glosa" not in html

    def test_un_renglon_singular(self, tmp_path):
        html = _pintar(_expediente(timeline=_LINEA[:1], total_eventos=1, grupos=_GRUPOS), tmp_path)

        assert "Línea de tiempo · 1 renglón<" in html


# ─── La glosa que está en la papelera ──────────────────────────────────────


@con_node
class TestElAvisoDeLaPapelera:
    _COPIA = {
        "factura": "HUS0010000149",
        "codigo_glosa": "TA0201",
        "eliminado_por": "coordinacion@ejemplo.test",
        "eliminado_por_nombre": "Coordinación (ficticia)",
        "cuando": "12/11/2026 13:54:50",
        "motivo": "se cargó dos veces",
        "dias_restantes_restaurar": 30,
    }

    def _aviso(self, tmp_path, rol: str) -> str:
        guion = (
            _COMUN
            + f"ROL = {json.dumps(rol)};\n"
            + "function irALaPapelera(){}\n"
            + _funcion("_expEnLaPapelera")
            + "\nprocess.stdout.write(_expEnLaPapelera(["
            + json.dumps(self._COPIA, ensure_ascii=False)
            + "]));\n"
        )
        return _correr(guion, tmp_path)

    def test_dice_quien_la_elimino_cuando_y_por_que(self, tmp_path):
        html = self._aviso(tmp_path, "COORDINADOR")

        assert _sin_etiquetas(html).startswith(
            "🗑 La glosa de la factura HUS0010000149 (TA0201) está en la papelera: la eliminó "
            "Coordinación (ficticia) el 12/11/2026 13:54:50, «se cargó dos veces». "
            "Le quedan 30 día(s) para restaurarla."
        )
        assert "irALaPapelera('HUS0010000149')" in html and "Ir a la papelera" in html

    def test_al_de_consulta_no_se_le_ofrece_ir(self, tmp_path):
        """La Papelera no es de su rol: el botón lo dejaba en «no tiene permiso»."""
        html = self._aviso(tmp_path, "VIEWER")

        assert "está en la papelera" in html and "Ir a la papelera" not in html

    def test_sin_nada_en_la_papelera_no_pinta_nada(self, tmp_path):
        guion = (
            _COMUN
            + _funcion("_expEnLaPapelera")
            + "\nprocess.stdout.write(JSON.stringify([_expEnLaPapelera([]), _expEnLaPapelera(null)]));\n"
        )

        assert json.loads(_correr(guion, tmp_path)) == ["", ""]


# ─── Buscar y «Ver toda la factura» ────────────────────────────────────────


def _panel() -> str:
    ini = HTML.index('<div class="panel" id="p-expediente">')
    return HTML[ini : HTML.index('<div class="panel"', ini + 30)]


class TestLaCajaDeBuscar:
    def test_dice_que_se_busca_por_factura_y_tiene_boton(self):
        panel = _panel()

        assert 'placeholder="Número de la factura (HUS000…)"' in panel
        assert 'id="exp-btn-buscar" onclick="expBuscar()">Buscar</button>' in panel
        assert "ID de glosa o factura" not in HTML

    def test_al_buscar_se_quita_lo_que_estaba_abierto(self):
        """Si no encontraba nada, dejaba debajo el expediente anterior."""
        buscar = _funcion("expBuscar")
        antes_de_pedir = buscar[: buscar.index("await fetch(")]

        assert "EXP.datos = null;" in antes_de_pedir
        assert "document.getElementById('exp-cuerpo').innerHTML = '';" in antes_de_pedir

    def test_dice_cuantas_hay_y_el_numero_interno_va_aparte(self):
        buscar = _funcion("expBuscar")

        assert "d.total_facturas > facturas.length" in buscar
        assert "escriba más del número para acercarse." in buscar
        assert "una glosa con el número interno " in buscar
        assert "d.total_en_la_papelera" in buscar and " más en la papelera con «" in buscar

    def test_los_errores_dicen_que_paso(self):
        """Decían «El servidor respondió con error 500», sin explicar."""
        for nombre in ("expBuscar", "expAbrir", "expFactura", "intelCargar"):
            cuerpo = _funcion(nombre)
            assert "_expPorQueNo(r, " in cuerpo, nombre
            assert "No hay conexión con el motor: " in cuerpo, nombre
            assert "_respuestaSinExplicacion" not in cuerpo, nombre
        explica = _funcion("_expPorQueNo")
        assert "el motor tardó más de lo que aguanta la conexión" in explica
        assert "la sesión terminó. Vuelva a entrar." in explica


class TestVerTodaLaFactura:
    def test_el_resumen_de_la_factura_se_queda(self):
        """Lo pintaba y lo borraba ella misma al abrir la primera glosa."""
        factura, abrir = _funcion("expFactura"), _funcion("expAbrir")

        assert "expAbrir(d.glosas[0].glosa_id, true);" in factura
        assert "if(!deLaFactura) document.getElementById('exp-resultados').innerHTML = '';" in abrir

    def test_cada_glosa_de_la_factura_tiene_su_boton(self):
        """Con dos glosas solo se veía la primera: a la otra no se llegaba."""
        factura = _funcion("expFactura")

        assert "data-glosa=\"' + g.glosa_id + '\"" in factura
        assert "onclick=\"expAbrir(' + g.glosa_id + ', true)\"" in factura
        assert "b.classList.toggle('activo'" in _funcion("expAbrir")
        assert "_expEnLaPapelera(d.en_la_papelera)" in factura


# ─── Lo que se abre desde «Expediente» ─────────────────────────────────────


class TestVolverAlExpediente:
    def test_las_tres_llevan_arriba_un_volver(self):
        ir = _funcion("expIrA")

        assert "expVolver()" in ir and "← Volver al expediente" in ir
        # Dentro del área de la pantalla: como hija del panel quedaba al lado.
        assert "var area = panel.firstElementChild || panel;" in ir
        assert "area.insertBefore(barra, area.firstChild);" in ir
        assert "sidebarTab(document.getElementById('sn-expediente'), 'expediente');" in _funcion(
            "expVolver"
        )

    def test_al_irse_a_otra_pantalla_el_volver_se_quita(self):
        cambiar = _funcion("tab")

        assert "EXP.volverEn !== id" in cambiar and "expQuitarVolver();" in cambiar

    @con_node
    def test_el_menu_deja_marcado_expediente(self, tmp_path):
        """Quedaba marcado «Inicio» (con «Mi día») o nada (con «Inteligencia»)."""
        m = re.search(r"  function seAbreDesdeExpediente\(id\) \{.*?\n  \}\n", V2_BASE, re.S)
        assert m, "no está la función seAbreDesdeExpediente"
        guion = (
            "var COORD = true;\n"
            "var MENU = {'mi-dia': {enExpediente: true}, 'mi-desempeno': {enExpediente: true}, bandeja: {}};\n"
            "var V2 = { esCoordinacion: function(){ return COORD; },"
            " pantallaDelMenu: function(id){ return MENU[id] || null; } };\n"
            + m.group(0)
            + "var ids = ['mi-dia', 'mi-desempeno', 'inteligencia', 'bandeja', 'expediente'];\n"
            "var coord = ids.map(seAbreDesdeExpediente); COORD = false;\n"
            "process.stdout.write(JSON.stringify([coord, ids.map(seAbreDesdeExpediente)]));\n"
        )

        coordinacion, gestor = json.loads(_correr(guion, tmp_path))

        assert coordinacion == [True, True, True, False, False]
        # El gestor no tiene «Expediente»: su «Mi día» sigue en su menú.
        assert gestor == [False, False, False, False, False]
        marcar = V2_BASE[V2_BASE.index("  function marcarEnElMenu(id) {") :][:900]
        assert "if (desdeExpediente) enElMenu = 'expediente';" in marcar

    def test_al_recargar_en_una_de_las_tres_no_dice_que_no_esta_en_su_menu(self):
        puede = V2_EMBEBIDAS[V2_EMBEBIDAS.index("  function puedeVer(id) {") :][:700]

        assert "if (V2.seAbreDesdeExpediente && V2.seAbreDesdeExpediente(id)) return true;" in puede

    def test_abrir_en_analizar_le_avisa_al_menu(self):
        """«Analizar» se veía adentro y el menú seguía marcando «Expediente»."""
        assert "EMBEBIDA.avisar('pantalla', {id: 'analizar'})" in _funcion("responderGlosa")


# ─── Menores ───────────────────────────────────────────────────────────────


class TestMenores:
    def test_el_boton_de_la_ventana_de_una_glosa_dice_linea_de_tiempo(self):
        assert 'onclick="verTimelineGlosa()"' in HTML
        boton = re.search(r'<button[^>]*onclick="verTimelineGlosa\(\)"[^>]*>(.*?)</button>', HTML)
        assert boton and boton.group(1) == "📜 Línea de tiempo"
        assert "📜 Timeline" not in HTML

    def test_al_entrar_por_ese_boton_la_caja_no_queda_con_otra_busqueda(self):
        ver = _funcion("verTimelineGlosa")

        assert "caja.value = '';" in ver and ver.index("caja.value = '';") < ver.index(
            "expAbrir(id);"
        )

    def test_la_pantalla_habla_de_usted(self):
        desde = HTML.index("// ══ EXPEDIENTE: la historia completa de una glosa como pantalla ══")
        guion = HTML[desde : HTML.index("function verTimelineGlosa(){", desde)]

        for vos in ("analizá", "quedará acá", "Probá", "probá", "escribí ", "buscá"):
            assert vos not in guion and vos not in _panel(), vos
