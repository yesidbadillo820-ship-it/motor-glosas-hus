"""Los arreglos de «Analizar glosa», vistos desde la pantalla (12-11-2026).

Yesid: «dale, arregle todos y siga con el siguiente botón». La nota de la
prueba es `bitacora/2026-11-11_1734_prueba-y-error-de-analizar-glosa-a-fondo.md`.
Estas pruebas leen la página y EJECUTAN sus funciones (con Node y una pantalla
de mentira).

Lo que hace el motor por detrás lo cuidan:
- tests/test_api/test_lo_que_analizar_guardaba_mal.py
- tests/test_api/test_copiar_texto_lleva_solo_el_escrito.py
- tests/test_api/test_plantillas_gold_las_guarda_coordinacion.py
- tests/test_services/test_desde_la_ultima_visita.py
- tests/test_services/test_el_texto_fijo_en_lote_usa_la_regla_de_analizar.py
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
V2_BANDEJA = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")
TABLERO = (RAIZ / "static" / "healthtech.js").read_text(encoding="utf-8")


def _funcion(nombre: str) -> str:
    m = re.search(r"(?:async )?function " + re.escape(nombre) + r"\(", HTML)
    assert m, f"no está la función {nombre}"
    return HTML[m.start() : HTML.index("\n}\n", m.start()) + 3]


def _sin_comentarios(js: str) -> str:
    """Los comentarios cuentan cómo era antes, con sus palabras."""
    return re.sub(r"^\s*//.*$", "", js, flags=re.M)


def _node(codigo: str):
    """Corre el código y devuelve lo último que imprimió, leído como JSON."""
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    r = subprocess.run(["node", "-e", codigo], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout.strip().splitlines()[-1])


# Lo mínimo de la página para ejecutar sus funciones fuera del navegador.
_BASE = (
    "var _cajas = {};"
    "function _caja(id){ return _cajas[id] = _cajas[id] || {id: id, innerHTML: '', value: '',"
    " options: [], removeAttribute: function(){} }; }"
    "var document = {getElementById: _caja};"
    "var window = {};"
    "var _memoria = {};"
    "var localStorage = {getItem: function(k){ return k in _memoria ? _memoria[k] : null; },"
    " setItem: function(k, v){ _memoria[k] = String(v); }};"
    "var _avisos = []; function toast(t, c, tipo){ _avisos.push([t, c, tipo]); }"
    "function authH(){ return {}; }"
    "function fmtCOP(v){ return '$ ' + Number(v || 0).toLocaleString('es-CO'); }"
    "var _copiado = null;"
    # Node trae su propio `navigator`, que no se deja cambiar con un `var`.
    "Object.defineProperty(globalThis, 'navigator', {configurable: true, value:"
    " {clipboard: {writeText: async function(t){ _copiado = t; }}}});"
    "var _pedidos = []; var _respuesta = {ok: true, status: 200, cuerpo: {}};"
    "async function fetch(url, o){ _pedidos.push([url, o && o.body ? JSON.parse(o.body) : null]);"
    " if(_respuesta === null) throw new Error('sin red');"
    " return {ok: _respuesta.ok, status: _respuesta.status,"
    " json: async function(){ return _respuesta.cuerpo; }}; }"
)


# ─── 2 · «Copiar texto» ──────────────────────────────────────────────────────


class TestCopiarTexto:
    def test_los_tres_botones_pasan_por_el_limpiador(self):
        for nombre in ("copiarDictamen", "copiarDictamenActual", "copiarDictamenModal"):
            cuerpo = _sin_comentarios(_funcion(nombre))
            assert "copiarEscritoLimpio(" in cuerpo, nombre
            assert "clipboard" not in cuerpo and "innerText" not in cuerpo, nombre

    def test_copia_lo_que_devuelve_el_motor_y_dice_que_quito_los_avisos(self):
        r = _node(
            _BASE
            + _funcion("copiarEscritoLimpio")
            + "_respuesta.cuerpo = {texto: 'EL ESCRITO.', se_quitaron_avisos: true};"
            "copiarEscritoLimpio('<p>EL ESCRITO.</p>NO RADICAR TODAVÍA', null).then(function(ok){"
            " console.log(JSON.stringify({ok: ok, copiado: _copiado, pedido: _pedidos[0],"
            " aviso: _avisos[0]})); });"
        )
        assert r["ok"] is True and r["copiado"] == "EL ESCRITO."
        assert r["pedido"][0] == "/analizar/escrito-para-copiar"
        assert r["pedido"][1] == {"dictamen_html": "<p>EL ESCRITO.</p>NO RADICAR TODAVÍA"}
        assert "los avisos internos no se copian" in r["aviso"][1]

    @pytest.mark.parametrize(
        "respuesta",
        ["null", "{ok: false, status: 500, cuerpo: {}}", "{ok: true, status: 200, cuerpo: {}}"],
    )
    def test_si_el_motor_no_limpia_no_se_copia_nada(self, respuesta):
        """Copiar el texto sin limpiar es justo lo que se quiso quitar."""
        r = _node(
            _BASE
            + _funcion("copiarEscritoLimpio")
            + f"_respuesta = {respuesta};"
            + "copiarEscritoLimpio('<p>x</p>⛔ NO RADICAR', null).then(function(ok){"
            " console.log(JSON.stringify({ok: ok, copiado: _copiado, aviso: _avisos[0]})); });"
        )
        assert r["ok"] is False and r["copiado"] is None
        assert r["aviso"][0] == "No se copió" and r["aviso"][2] == "error"

    def test_sin_escrito_no_pregunta_al_motor(self):
        r = _node(
            _BASE
            + _funcion("copiarEscritoLimpio")
            + "copiarEscritoLimpio('   ', null).then(function(ok){"
            " console.log(JSON.stringify({ok: ok, pedidos: _pedidos.length, aviso: _avisos[0]})); });"
        )
        assert r == {
            "ok": False,
            "pedidos": 0,
            "aviso": [
                "No hay texto para copiar",
                "Esta glosa todavía no tiene un escrito.",
                "warning",
            ],
        }


# ─── 9 · «Pegar el correo de la entidad» ─────────────────────────────────────

_CORREO = (
    "Señores HUS: la entidad COOSALUD glosa la factura HUS0000996003 con el "
    "código TA0201 por $ 25.000. Radicado GLS-2026-00123."
)
_PARA_EL_CORREO = (
    "var _olvido = 0; function paOlvidarLaGlosaAnterior(){ _olvido++; }"
    "function paEsOtraGlosa(){ return false; } function _paVal(){ return ''; }"
    "var _vistas = 0; function paPreviewLive(){ _vistas++; } function paPintarPastillas(){}"
    "function buscarConceptosFactura(){}"
    "var _preguntas = []; var _pegado = '';"
    "function prompt(t){ _preguntas.push(t); return _pegado; }"
    "_cajas['eps-sel'] = {value: '', options: [{value: 'COOSALUD'}, {value: 'OTRA'}],"
    " removeAttribute: function(){}};"
)


def _pegar_el_correo(antes: str) -> dict:
    return _node(
        _BASE
        + _PARA_EL_CORREO
        + _funcion("paPegarCorreoEPS")
        + antes
        + "paPegarCorreoEPS().then(function(){ console.log(JSON.stringify({"
        " caja: _caja('f-glosa').value, eps: _caja('eps-sel').value,"
        " factura: _caja('f-factura').value, radicado: _caja('f-radicado').value,"
        " preguntas: _preguntas, avisos: _avisos, vistas: _vistas, pedidos: _pedidos})); });"
    )


class TestPegarElCorreo:
    def test_el_correo_queda_completo_en_la_caja(self):
        """Antes la caja quedaba con un renglón armado, en minúsculas y sin el valor."""
        r = _pegar_el_correo(
            f"_pegado = {json.dumps(_CORREO)};"
            "_respuesta.cuerpo = {detectado: true, eps: 'COOSALUD',"
            " numero_factura: 'HUS0000996003', numero_radicado: 'GLS-2026-00123',"
            " texto_glosa_sugerido: 'ta0201 - se glosa'};"
        )
        assert r["caja"] == _CORREO
        assert (r["eps"], r["factura"], r["radicado"]) == (
            "COOSALUD",
            "HUS0000996003",
            "GLS-2026-00123",
        )
        assert r["pedidos"][0] == ["/analizar/extraer-correo", {"texto_correo": _CORREO}]
        assert r["vistas"] == 1
        titulo, cuerpo, tipo = r["avisos"][0]
        assert titulo == "Leído del correo" and tipo == "success"
        assert "la factura (HUS0000996003)" in cuerpo
        assert "El correo completo quedó en la caja." in cuerpo

    def test_la_ventana_no_promete_ia(self):
        r = _pegar_el_correo("_pegado = '';")
        assert len(r["preguntas"]) == 1
        assert "No usa IA" in r["preguntas"][0] and "La IA va a" not in r["preguntas"][0]
        assert r["pedidos"] == [] and r["caja"] == ""

    def test_si_el_correo_ya_esta_en_la_caja_se_lee_de_ahi_y_no_se_toca(self):
        r = _pegar_el_correo(
            f"_caja('f-glosa').value = {json.dumps(_CORREO)};"
            "_respuesta.cuerpo = {detectado: true, numero_factura: 'HUS0000996003'};"
        )
        assert r["preguntas"] == [] and r["caja"] == _CORREO
        assert r["factura"] == "HUS0000996003"
        assert "El texto de la caja no se cambió." in r["avisos"][0][1]

    def test_si_no_encuentra_nada_el_correo_queda_igual_en_la_caja(self):
        r = _pegar_el_correo(
            f"_pegado = {json.dumps(_CORREO)}; _respuesta.cuerpo = {{detectado: false}};"
        )
        assert r["caja"] == _CORREO
        assert r["avisos"][0][0] == "No se encontró nada en el correo"

    def test_si_el_motor_no_contesta_tampoco_se_pierde_lo_pegado(self):
        r = _pegar_el_correo(f"_pegado = {json.dumps(_CORREO)}; _respuesta = null;")
        assert r["caja"] == _CORREO
        assert r["avisos"][0][0] == "No se pudo leer el correo" and r["avisos"][0][2] == "error"


# ─── 1 y 10 · Quién ve qué ───────────────────────────────────────────────────


class TestQuienVeQue:
    def test_preparar_el_dia_y_la_importacion_masiva_son_de_coordinacion(self):
        for texto in ("Preparar el día", "Importar Excel masivo"):
            boton = re.search(r"<button[^>]*>[^<]*" + re.escape(texto), HTML)
            assert boton, texto
            assert 'data-solo-coordinacion="1"' in boton.group(0), texto

    def test_consulta_no_tiene_analizar_en_el_menu(self):
        (renglon,) = [r for r in V2_BASE.splitlines() if "{ id: 'analizar'," in r]
        assert "sinConsulta: true" in renglon

    def test_la_bandeja_no_le_ofrece_analizar_a_consulta(self):
        (renglon,) = [r for r in V2_BANDEJA.splitlines() if "Analizar una glosa nueva" in r]
        assert renglon.strip().startswith("(V2.puedeEditar() ?")


# ─── 11 · «Guardar como Gold» ────────────────────────────────────────────────


class TestGuardarComoGold:
    def test_el_boton_del_resultado_solo_lo_ve_coordinacion(self):
        (renglon,) = [r for r in HTML.splitlines() if "⭐ Guardar como Gold</button>" in r]
        assert "USER_ROL==='SUPER_ADMIN'||USER_ROL==='COORDINADOR'" in renglon

    def test_el_del_detalle_tambien(self):
        (boton,) = re.findall(r"<button[^>]*guardarComoPlantillaGold\(\)[^>]*>", HTML)
        assert 'data-solo-coordinacion="1"' in boton

    def test_dice_la_plata_que_de_verdad_quedo_anotada(self):
        base = (
            _BASE
            + "var CURRENT_GLOSA_ID = 7; function confirm(){ return true; }"
            + _funcion("guardarComoPlantillaGoldInline")
        )
        sin = _node(
            base + "_respuesta.cuerpo = {id: 1, valor_recuperado: 0};"
            "guardarComoPlantillaGoldInline().then(function(){"
            " console.log(JSON.stringify(_avisos[0])); });"
        )
        assert "No lleva plata recuperada" in sin[1]
        con = _node(
            base + "_respuesta.cuerpo = {id: 1, valor_recuperado: 18000};"
            "guardarComoPlantillaGoldInline().then(function(){"
            " console.log(JSON.stringify(_avisos[0])); });"
        )
        assert "$ 18.000 recuperados" in con[1]

    def test_la_repetida_se_dice_como_aviso_y_no_como_error(self):
        r = _node(
            _BASE
            + "var CURRENT_GLOSA_ID = 7; function confirm(){ return true; }"
            + _funcion("guardarComoPlantillaGoldInline")
            + "_respuesta = {ok: false, status: 409, cuerpo: {detail: 'Esta glosa ya está"
            " guardada como plantilla Gold (la #3). No se guardó otra vez.'}};"
            "guardarComoPlantillaGoldInline().then(function(){"
            " console.log(JSON.stringify(_avisos[0])); });"
        )
        assert r[0] == "Ya estaba guardada" and r[2] == "warning" and "la #3" in r[1]

    def test_los_dos_botones_usan_la_misma_funcion(self):
        assert "return guardarComoPlantillaGoldInline();" in _funcion("guardarComoPlantillaGold")


# ─── 12 · El aviso de la última visita ───────────────────────────────────────


class TestElAvisoDeLaUltimaVisita:
    def test_habla_de_usted_y_con_la_cuenta_de_vencimientos(self):
        cuerpo = _sin_comentarios(_funcion("mostrarDigestUltimaVisita"))
        for viejo in ("tuyas", "24h", "proximas_a_vencer_24h", "mias_vencidas", "LEV /"):
            assert viejo not in cuerpo, viejo
        assert "t.vencidas" in cuerpo and "t.criticas" in cuerpo
        assert "días hábiles o menos" in cuerpo and "d.umbral_dias" in cuerpo

    def test_si_el_motor_falla_la_visita_no_se_da_por_vista(self):
        """Antes se marcaba la visita y lo que había pasado se perdía."""
        cuerpo = _sin_comentarios(_funcion("mostrarDigestUltimaVisita"))
        fallo = cuerpo[cuerpo.index("if(!r.ok){") : cuerpo.index("var d = await r.json();")]
        assert "hus_ultima_visita" not in fallo
        final = cuerpo[cuerpo.rindex("}catch(e){") :]
        assert "hus_ultima_visita" not in final


# ─── 13 · Los logros y de quién es cada cuenta ───────────────────────────────


class TestLosLogrosYLasCuentas:
    def test_cada_logro_sale_una_sola_vez(self):
        r = _node(
            _BASE
            + _funcion("_claveDelLogro")
            + _funcion("_logrosSinVer")
            + "var hoy = [{tipo: 'levantada', factura: 'HUS1', valor: 5, mensaje: 'a'},"
            " {tipo: 'racha', dias: 4, mensaje: 'b'}];"
            "var uno = _logrosSinVer(hoy, '2026-11-12').length;"
            "var dos = _logrosSinVer(hoy, '2026-11-12').length;"
            "var otra = _logrosSinVer(hoy.concat([{tipo: 'levantada', factura: 'HUS2',"
            " valor: 9, mensaje: 'c'}]), '2026-11-12').map(function(e){ return e.mensaje; });"
            "var manana = _logrosSinVer(hoy, '2026-11-13').map(function(e){ return e.mensaje; });"
            "console.log(JSON.stringify([uno, dos, otra, manana]));"
        )
        # La levantada no vuelve; la racha, una vez por día.
        assert r == [2, 0, ["c"], ["b"]]

    def test_la_pantalla_los_filtra_antes_de_mostrarlos(self):
        assert "_logrosSinVer(c.eventos || [], hoy).slice(0,3)" in _funcion("iniciarCapaDeVida")

    def test_el_saludo_dice_que_son_las_suyas(self):
        saludo = _sin_comentarios(_funcion("iniciarCapaDeVida"))
        assert "' suyas vencidas'" in saludo and "' suyas por vencer'" in saludo

    def test_la_linea_de_arriba_dice_que_es_la_del_hospital_y_no_baja_la_lista(self):
        linea = _funcion("paVencimientosHTML")
        # P-182 (G-73): dice de quién es la cuenta; al gestor, las suyas.
        assert "var donde = mias ? 'En sus glosas: ' : 'En el hospital: ';" in linea
        assert linea.count("donde + n(") == 3
        assert "'✓ Ninguna glosa por vencer en el hospital'" in linea
        assert "'✓ Ninguna de sus glosas está por vencer'" in linea
        assert "fetch('/alertas/vencimientos?solo_cifras=true'" in _funcion("paVencimientos")


# ─── 14 y 15 · Textos y menores ──────────────────────────────────────────────


class TestTextosYMenores:
    def test_el_tablero_de_borradores_habla_en_claro(self):
        visible = re.sub(r"/\*.*?\*/", "", TABLERO, flags=re.S)
        for tecnico in (
            "Auto-Pilot",
            "El worker",
            "OCR.",
            "por OCR",
            "En cuarentena",
            "ERROR_OCR<",
        ):
            assert tecnico not in visible, tecnico
        assert "Borradores del piloto automático</h3>" in TABLERO
        assert "'⛔ No se pudo leer el PDF'" in TABLERO

    def test_la_bandeja_de_salida_tambien(self):
        cuerpo = _funcion("verBorradoresAutoPilot")
        assert "PENDIENTE_APROBACION_HUMANA" not in cuerpo
        assert "pendientes de que una persona las apruebe" in cuerpo
        assert "⛔ PDF sin leer" in cuerpo and "ERROR_OCR</span>" not in cuerpo

    def test_el_recuadro_muestra_todos_los_codigos(self):
        assert "paPrevRow('Códigos de glosa (' + _losCodigos.length + ')'" in HTML
        assert "_losCodigos.join(', ')" in HTML
