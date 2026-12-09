"""La pantalla «Papelera» y la pregunta de eliminar, después de la prueba y error.

12-11-2026 (PN-35). Yesid: «dale, arregle todos y siga con el siguiente botón».
Lo que se vio en la pantalla, y aquí se vigila que no vuelva:

- la lista no decía por qué se borró cada glosa, ni la hora, ni dejaba buscar;
  la columna decía «EPS» y ahí salen aseguradoras y el ADRES;
- «¿Restaurar esta glosa desde la papelera?» y «PURGAR permanentemente esta
  glosa?» no decían cuál; «Purgar» no dice lo que hace;
- restaurar podía dejar dos glosas de la misma factura, sin avisar;
- al usuario de consulta le salía el botón y adentro «no tiene permiso»;
- para eliminar había dos preguntas distintas: la de «Mis glosas» era una
  ventanita del navegador con el número interno y la razón «recomendada»; la de
  la bandeja nueva tampoco la exigía. Y quedaba una tercera, la de la «X» de
  «Historial» («¿Enviar glosa #7913 a la papelera?»), que hoy ningún botón llama.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
HTML = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
V2_BASE = (RAIZ / "static" / "v2" / "v2-base.js").read_text(encoding="utf-8")
V2_BANDEJA = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")


def _panel() -> str:
    ini = HTML.index('<div class="panel" id="p-papelera">')
    return HTML[ini : HTML.index("<!-- AUDITORÍA -->", ini)]


def _guion() -> str:
    ini = HTML.index("// ─── PAPELERA ───")
    return HTML[ini : HTML.index("// ─── TARIFAS CONTRATADAS (admin)", ini)]


def _pregunta() -> str:
    ini = HTML.index("// ─── LA PREGUNTA DE «¿ELIMINAR ESTA GLOSA?»")
    return HTML[ini : HTML.index("async function verGlosa(id){", ini)]


def _funcion(texto: str, nombre: str) -> str:
    m = re.search(r"(?:async )?function " + re.escape(nombre) + r"\s*\([^)]*\)\s*\{", texto)
    assert m, f"no está la función {nombre}"
    return texto[m.start() : texto.index("\n}\n", m.end()) + 3]


def _eliminar_de_la_bandeja() -> str:
    ini = V2_BANDEJA.index("  function eliminar(cont, f) {")
    return V2_BANDEJA[ini : V2_BANDEJA.index("\n  }\n", ini) + 5]


# ─── El panel ──────────────────────────────────────────────────────────────


class TestElPanel:
    def test_dice_que_pasa_a_los_30_dias(self):
        sub = re.search(r'<p class="page-sub">([^<]+)</p>', _panel()).group(1)
        assert "restaurar durante 30 días" in sub
        assert "las borra para siempre, cada noche" in sub
        assert "«Registro de actividad»" in sub

    def test_las_columnas_dicen_por_que_quien_y_cuando(self):
        columnas = re.findall(r"<th[^>]*>([^<]+)</th>", _panel())
        assert columnas == [
            "Entidad",
            "Factura",
            "Valor",
            "Quién y cuándo",
            "Por qué",
            "Le quedan",
            "Acciones",
        ]

    def test_ya_no_dice_eps(self):
        assert "<th>EPS</th>" not in _panel()

    @pytest.mark.parametrize(
        "pieza",
        [
            'id="pap-buscar"',
            'oninput="papBuscarPronto()"',
            "Buscar por factura, entidad, código, razón o quien la eliminó",
            'id="pap-resumen"',
            'id="pap-btn-actualizar"',
            'id="papelera-body"',
            'colspan="7"',
        ],
    )
    def test_tiene_el_buscador_y_la_cuenta(self, pieza):
        assert pieza in _panel()

    def test_la_tabla_no_se_sale_de_la_pantalla(self):
        assert ".pap-tabla{table-layout:fixed;width:100%}" in HTML
        assert ".pap-tabla td{vertical-align:top;overflow-wrap:anywhere}" in HTML


# ─── Las preguntas ─────────────────────────────────────────────────────────


class TestLasPreguntasDicenCualGlosa:
    def test_restaurar(self):
        f = _funcion(_guion(), "restaurarGlosa")
        assert "'¿Restaurar ' + _papCual(p) + '?" in f
        assert "¿Restaurar esta glosa desde la papelera?" not in HTML

    def test_restaurar_avisa_si_ya_hay_otra_en_la_bandeja(self):
        f = _funcion(_guion(), "restaurarGlosa")
        assert "if(p.ya_hay_otra)" in f and "OJO: en la bandeja ya hay" in f
        assert "_papRestaurar(papelera_id, !!p.ya_hay_otra)" in f

    def test_si_la_factura_se_cargo_despues_de_abrir_la_lista(self):
        """El motor contesta 409: la pantalla pregunta y solo entonces insiste."""
        f = _funcion(_guion(), "_papRestaurar")
        assert "r.status === 409 && !aunAsi" in f
        assert "¿Restaurarla de todos modos?" in f
        assert "return _papRestaurar(papelera_id, true);" in f
        assert "var cola = aunAsi ? '?aun_asi=true' : '';" in f

    def test_purgar_se_llama_borrar_para_siempre(self):
        guion = _guion()
        f = _funcion(guion, "purgarGlosa")
        assert "'BORRAR PARA SIEMPRE ' + _papCual(p)" in f
        assert "ya no se podrá restaurar" in f and "«Registro de actividad»" in f
        assert ">Borrar para siempre</button>" in guion
        assert ">Purgar</button>" not in HTML
        assert "PURGAR" not in f and "jamás" not in f  # la pregunta de antes

    def test_los_avisos_dicen_la_factura(self):
        assert "'Borrada para siempre', 'La glosa de la factura '" in _funcion(
            _guion(), "purgarGlosa"
        )


# ─── La lista y el buscador ────────────────────────────────────────────────


class TestElBuscador:
    def test_le_pide_al_motor_lo_que_se_escribio(self):
        f = _funcion(_guion(), "cargarPapelera")
        assert "var cola = texto ? '?buscar=' + encodeURIComponent(texto) : '';" in f
        assert "fetch('/papelera/' + cola, {headers: authH()})" in f

    def test_cuenta_con_lo_que_dice_el_motor(self):
        f = _funcion(_guion(), "cargarPapelera")
        assert "r.headers.get('X-Total')" in f
        assert "_papResumen(d.length, total, texto)" in f

    def test_una_respuesta_que_llega_tarde_no_pisa_a_la_nueva(self):
        f = _funcion(_guion(), "cargarPapelera")
        assert "var pedido = ++PAP.pedido;" in f
        assert f.count("if(pedido !== PAP.pedido) return;") >= 3

    def test_no_dispara_una_consulta_por_cada_letra(self):
        f = _funcion(_guion(), "papBuscarPronto")
        assert "clearTimeout(PAP.reloj)" in f and "setTimeout(cargarPapelera, 350)" in f

    def test_si_el_motor_dice_que_no_dice_por_que(self):
        f = _funcion(_guion(), "cargarPapelera")
        assert "_papAviso(_papPorQueNo(r.status, mal.detail), true)" in f
        assert "Error ' + r.status" not in f

    def test_actualizar_se_apaga_mientras_carga(self):
        f = _funcion(_guion(), "cargarPapelera")
        assert "if(boton) boton.disabled = true;" in f
        assert "boton.disabled = false;" in f


# ─── Quién ve el botón ─────────────────────────────────────────────────────


class TestQuienVeElBoton:
    def test_en_el_menu_nuevo_el_gestor_si_y_consulta_no(self):
        renglon = re.search(r"\{ id: 'papelera',[^}]*\}", V2_BASE).group(0)
        assert "gestor: true" in renglon and "sinConsulta: true" in renglon

    def test_en_el_menu_de_siempre_tambien(self):
        boton = re.search(r'<button class="sn-item"[^>]*data-tip="Papelera"[^>]*>', HTML).group(0)
        assert 'data-no-consulta="1"' in boton
        assert "data-solo-coordinacion" not in boton  # el gestor la sigue mirando


# ─── Una sola pregunta al eliminar ─────────────────────────────────────────


class TestUnaSolaPreguntaAlEliminar:
    def test_el_motor_dice_cual_glosa_es_y_que_hay_que_saber(self):
        f = _funcion(_pregunta(), "pedirEliminarGlosa")
        assert "fetch('/glosas/' + glosaId + '/antes-de-eliminar', {headers: authH()})" in f
        assert "d.avisos.map(" in f and 'class="elim-avisos"' in f
        assert "escHtml(d.factura" in f and "fmtCOP(Number(d.valor_objetado || 0))" in f

    def test_la_razon_es_obligatoria(self):
        f = _funcion(_pregunta(), "pedirEliminarGlosa")
        assert "¿Por qué se elimina? (obligatorio)" in f
        assert "if(motivo.length < minimo){" in f
        assert "var cola = '?motivo=' + encodeURIComponent(motivo);" in f
        assert "fetch('/glosas/' + glosaId + cola, {method:'DELETE', headers: authH()})" in f

    def test_ya_no_hay_ventanitas_del_navegador(self):
        pregunta = _pregunta()
        assert "prompt(" not in pregunta and "confirm(" not in pregunta
        assert "Escriba una razón (recomendado)" not in HTML
        assert "¿Enviar glosa #" not in _funcion(HTML, "eliminarGlosa")

    def test_ya_no_nombra_el_numero_interno(self):
        f = _funcion(_pregunta(), "pedirEliminarGlosa")
        assert "'Glosa #'" not in f and "glosa #' + glosaId" not in f

    def test_mis_glosas_y_la_de_historial_hacen_la_misma_pregunta(self):
        assert "return pedirEliminarGlosa(glosaId, function(){" in _funcion(
            _pregunta(), "eliminarGlosaUI"
        )
        assert "return pedirEliminarGlosa(id, function(){ loadHist(1); });" in _funcion(
            HTML, "eliminarGlosa"
        )

    def test_el_aviso_lleva_a_la_papelera_con_la_factura_buscada(self):
        f = _funcion(_pregunta(), "pedirEliminarGlosa")
        assert "undo: function(){ irALaPapelera(d.factura); }" in f
        ir = _funcion(_pregunta(), "irALaPapelera")
        assert "caja.value = factura || '';" in ir and "'papelera')" in ir

    def test_se_cierra_con_escape_y_con_cancelar(self):
        pregunta = _pregunta()
        assert "if(ev.key === 'Escape') _elimCerrar();" in pregunta
        assert "document.getElementById('elim-cancelar').onclick = _elimCerrar;" in pregunta

    def test_la_bandeja_nueva_hace_la_misma_pregunta(self):
        f = _eliminar_de_la_bandeja()
        assert "api('/glosas/' + f.id + '/antes-de-eliminar')" in f
        assert "d.avisos.map(" in f
        assert "¿Por qué se elimina? (obligatorio)" in f
        assert 'name="motivo" required minlength="' in f
        assert "if (motivo.length < minimo) {" in f
        assert (
            "api('/glosas/' + f.id + '?motivo=' + encodeURIComponent(motivo), { method: 'DELETE' })"
            in f
        )
        assert "Razón (recomendada)" not in V2_BANDEJA

    def test_la_bandeja_nueva_dice_donde_quedo(self):
        assert (
            "Está en «Papelera», en el grupo Administración del menú." in _eliminar_de_la_bandeja()
        )
        assert "Está en la papelera de la página de siempre." not in V2_BANDEJA


# ─── El renglón, pintado de verdad ─────────────────────────────────────────

_NODO = r"""
const fs = require('fs');
const html = fs.readFileSync(process.argv[1], 'utf8');
const ini = html.indexOf('// ─── PAPELERA ───');
const guion = html.slice(ini, html.indexOf('// ─── TARIFAS CONTRATADAS (admin)', ini));
const escHtml = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const cop = (v) => '$ ' + String(Math.round(v)).replace(/\B(?=(\d{3})+(?!\d))/g, '.');
const rol = JSON.parse(process.argv[3]);
const esCoord = rol === 'COORDINADOR' || rol === 'SUPER_ADMIN';
const f = new Function('escHtml', 'fmtCOP', 'fmtNum', 'esDeCoordinacion', 'esDeAdministracion', 'document',
  guion + '; return { fila: _papFila, resumen: _papResumen, cual: _papCual, porQueNo: _papPorQueNo };');
const api = f(escHtml, cop, (v) => String(v), () => esCoord, () => rol === 'SUPER_ADMIN', { getElementById: () => null });
const p = JSON.parse(process.argv[2]);
console.log(JSON.stringify({
  fila: api.fila(p),
  cual: api.cual(p),
  resumenes: [api.resumen(0, 0, ''), api.resumen(0, 0, 'xyz'), api.resumen(1, 1, ''), api.resumen(299, 299, ''),
              api.resumen(2, 2, 'hus'), api.resumen(500, 1200, '')],
  porQueNo: [api.porQueNo(401, ''), api.porQueNo(403, 'x'), api.porQueNo(500, 'El motor dijo esto'), api.porQueNo(502, undefined)],
}));
"""


def _correr(renglon: dict, rol: str = "SUPER_ADMIN") -> dict:
    r = subprocess.run(
        [
            "node",
            "-e",
            _NODO,
            str(RAIZ / "static" / "index.html"),
            json.dumps(renglon),
            json.dumps(rol),
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert r.returncode == 0, r.stderr[-800:]
    return json.loads(r.stdout)


RENGLON = {
    "id": 302,
    "glosa_id_original": 7913,
    "eliminado_por": "coordinacion@ejemplo.test",
    "eliminado_por_nombre": 'Rosa "la 7" <b>Ficticia</b>',
    "cuando": "12/11/2026 13:05:09",
    "motivo": "se cargó dos veces <script>alert(1)</script>",
    "dias_restantes_restaurar": 30,
    "eps": "ENTIDAD FICTICIA A",
    "factura": "HUS0000991234",
    "codigo_glosa": "TA0201",
    "valor_objetado": 125000.0,
    "estado": "EN_REVISION",
    "ya_hay_otra": 0,
}


class TestElRenglonPintado:
    def test_dice_por_que_quien_y_cuando(self):
        fila = _correr(RENGLON)["fila"]
        assert "se cargó dos veces" in fila
        assert "12/11/2026 13:05:09" in fila
        assert "Rosa" in fila and 'title="coordinacion@ejemplo.test"' in fila
        assert "HUS0000991234" in fila and "TA0201 · estaba en revision" in fila
        assert "$ 125.000" in fila and "ENTIDAD FICTICIA A" in fila

    def test_lo_que_trae_texto_raro_sale_como_texto(self):
        fila = _correr(RENGLON)["fila"]
        assert "<script>" not in fila and "&lt;script&gt;alert(1)&lt;/script&gt;" in fila
        assert "<b>Ficticia</b>" not in fila and "&lt;b&gt;Ficticia&lt;/b&gt;" in fila

    def test_no_pinta_el_numero_interno(self):
        fila = _correr(RENGLON)["fila"]
        assert "7913" not in fila

    def test_administracion_tiene_los_dos_botones(self):
        fila = _correr(RENGLON)["fila"]
        assert 'onclick="restaurarGlosa(302)">Restaurar</button>' in fila
        assert 'onclick="purgarGlosa(302)"' in fila and ">Borrar para siempre</button>" in fila

    def test_coordinacion_restaura_pero_no_borra_para_siempre(self):
        """P-201 (Yesid, 09-12-2026, G-73): «Borrar para siempre» solo de administración."""
        fila = _correr(RENGLON, rol="COORDINADOR")["fila"]
        assert 'onclick="restaurarGlosa(302)">Restaurar</button>' in fila
        assert "purgarGlosa" not in fila and "Borrar para siempre" not in fila

    def test_el_gestor_solo_mira(self):
        fila = _correr(RENGLON, rol="AUDITOR")["fila"]
        assert "<button" not in fila and "solo lectura" in fila

    def test_avisa_si_la_factura_ya_tiene_otra_glosa(self):
        assert "Ya hay otra en la bandeja" not in _correr(RENGLON)["fila"]
        assert "Ya hay otra en la bandeja" in _correr({**RENGLON, "ya_hay_otra": 1})["fila"]

    @pytest.mark.parametrize(
        "dias, dice", [(30, "30 días"), (8, "8 días"), (7, "7 días"), (1, "1 día<"), (0, ">Hoy<")]
    )
    def test_los_dias_que_le_quedan(self, dias, dice):
        assert dice in _correr({**RENGLON, "dias_restantes_restaurar": dias})["fila"]

    def test_sin_razon_y_sin_nombre(self):
        fila = _correr(
            {**RENGLON, "motivo": None, "eliminado_por_nombre": "", "codigo_glosa": None}
        )["fila"]
        assert "No se anotó" in fila
        assert ">coordinacion@ejemplo.test<small>" in fila
        assert "sin código" in fila

    def test_cual_glosa_es(self):
        assert _correr(RENGLON)["cual"] == (
            "la glosa de la factura HUS0000991234 (ENTIDAD FICTICIA A, $ 125.000)"
        )

    def test_la_cuenta_en_palabras(self):
        vacia, nada, una, muchas, buscando, cortada = _correr(RENGLON)["resumenes"]
        assert vacia == "La papelera está vacía."
        assert nada == "Nada en la papelera con «xyz»."
        assert una == "1 glosa en la papelera."
        assert muchas == "299 glosas en la papelera."
        assert buscando == "2 glosas con «hus»."
        assert cortada == (
            "1200 glosas en la papelera. Se muestran las 500 más recientes: use el "
            "buscador para llegar a las demás."
        )

    def test_por_que_dijo_que_no(self):
        vencida, sin_permiso, del_motor, sin_detalle = _correr(RENGLON)["porQueNo"]
        assert vencida == "La sesión se venció. Vuelva a entrar."
        assert sin_permiso.startswith("Su cuenta no tiene permiso para esto.")
        assert del_motor == "El motor dijo esto"
        assert "error 502" in sin_detalle
