"""DUSAKAWI (SIE) desde «Marcar radicada» de la Bandeja (09-12-2026, G-63).

Yesid, 09-12-2026, con la HUS0000566059 de la Asociación de Cabildos Indígenas del Cesar y
Guajira (DUSAKAWI EPS-I): «no, la idea es que se radique todo desde el motor como ya se
habia quedado claro en la bitacora». Y con la grabación de SIE: «la idea es ir colocando la
observacion en todos los campos luego darle enviar».

Tres clases de pruebas:
- el motor: DUSAKAWI escribe la respuesta, la ventana trae su robot, el robot recibe los
  renglones y la extemporánea va a todos ellos aunque sean de varios códigos (CO-04);
- lo que el robot (`tools/radicar_glosas_dusakawi.py`) revisa antes de tocar SIE;
- el robot en un navegador de verdad contra un SIE imitado con los campos de la grabación:
  que llena cada renglón, que avisa al motor antes de subir el PDF, que no envía si SIE
  corta el texto o los renglones no cuadran, y que el ensayo no envía nada.

Mandamiento 12: esto prueba la lógica. Que encaja con el SIE de verdad lo dicen el ensayo
y el piloto de una factura en el PC.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.services import bots_hus
from app.services import radicacion_eps as svc
from app.services import respuesta_del_concepto as rdc
from app.services import robot_desde_la_ventana as rv
from app.services.glosa_service import generar_texto_extemporanea
from app.services.recepcion_service import _dictamen_extemporanea
from app.utils.html_a_texto import escrito_para_la_entidad
from tests.test_api.test_robot_de_fomag_en_el_motor import _concepto, _libro

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import radicador_comun as rc  # noqa: E402
import radicar_glosas_dusakawi as rad  # noqa: E402

EPS = "ASOCIACION DE CABILDOS INDIGENAS DEL CESAR Y GUAJIRA DUSAKAWI EPS-I"
FACTURA = "HUS0000566059"


@pytest.fixture
def db():
    eng = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    s = sessionmaker(bind=eng)()
    try:
        yield s
    finally:
        s.close()
        eng.dispose()


def _cabildos(db, **kw):
    """La glosa del libro de la HUS0000566059: extemporánea, con tres conceptos de tres
    códigos distintos, como en la Bandeja del 09-12-2026 (los valores son inventados)."""
    kw.setdefault("eps", EPS)
    kw.setdefault("factura", FACTURA)
    kw.setdefault("codigo_glosa", "FA0601")
    kw.setdefault("dictamen", _dictamen_extemporanea(EPS, FACTURA, 34))
    libro = _libro(db, **kw)
    _concepto(db, libro, codigo="FA0601", cups="FMQ0197", desc="SONDA", valor=2900.0)
    _concepto(db, libro, codigo="TA0201", cups="890602", desc="CUIDADO", valor=99000.0)
    _concepto(db, libro, codigo="TA5701", cups="931001", desc="TERAPIA FISICA", valor=3000.0)
    return libro


# ─── El motor ───────────────────────────────────────────────────────────────


def test_dusakawi_escribe_la_respuesta_con_su_robot():
    assert "DUSAKAWI" in svc.PORTALES_QUE_ESCRIBEN_LA_RESPUESTA
    assert "DUSAKAWI" in svc.PORTALES_AUTOMATIZABLES
    assert svc.BOT_DEL_PORTAL["DUSAKAWI"] == "dusakawi-radicar"
    assert svc.portal_de(EPS) == "DUSAKAWI"
    assert svc.portal_de("DUSAKAWI EPS-I") == "DUSAKAWI"


def test_la_ventana_trae_el_robot_de_sie(db):
    r = rv.robot_de_la_glosa(db, _cabildos(db))
    assert r["portal"] == "DUSAKAWI" and r["bot_id"] == "dusakawi-radicar"
    assert r["nombre"] == "SIE (DUSAKAWI)" and r["ensayo"] is True
    assert "DUSAKAWI_USER" in r["persona"] and "Glosa 996" in r["persona"]


def test_la_extemporanea_va_a_todos_los_renglones_aunque_sean_de_varios_codigos(db):
    """CO-04: si pasan de 20 días hábiles, TODAS las glosas de la factura van con RE9502 y
    la plantilla de extemporaneidad. Antes, tres códigos distintos frenaban al robot."""
    datos = svc.lo_que_lleva_el_robot(db, _cabildos(db), "DUSAKAWI")
    renglones = datos["renglones"]
    assert [r["codigo_glosa"] for r in renglones] == ["FA0601", "TA0201", "TA5701"]
    assert all(r["codigo_respuesta"] == "RE9502" and r["motivo"] == "" for r in renglones)
    assert all("(HAN TRANSCURRIDO 34 DÍAS HÁBILES)" in r["texto"] for r in renglones)
    assert rdc.motivo_de_los_renglones(renglones) is None


def test_otro_escrito_de_varios_codigos_sigue_sin_partirse(db):
    from tests.test_api.test_robot_de_fomag_en_el_motor import ESCRITO_TA

    libro = _cabildos(db, dictamen=ESCRITO_TA, codigo_respuesta="RE9901")
    motivo = rdc.motivo_de_los_renglones(rdc.renglones_para_el_portal(db, libro))
    assert "junta varios códigos" in motivo


@pytest.fixture
def gestor(db):
    from app.models.db import UsuarioRecord

    u = UsuarioRecord(email="gestor@prueba.local", nombre="GESTOR", rol="AUDITOR", activo=1)
    db.add(u)
    db.commit()
    return u


def test_la_ventana_le_pide_al_robot_de_sie_esa_glosa(db, gestor):
    from app.models.db import RadicacionEpsRecord, TrabajoBotRecord

    libro = _cabildos(db, auditor_email=gestor.email)
    r = rv.pedir_al_robot(db, libro, gestor, "GI-33-5900-2026")
    assert r["portal"] == "DUSAKAWI" and r["gi"] == "GI-33-5900-2026"
    assert db.query(RadicacionEpsRecord).filter_by(glosa_id=libro.id).one().portal == "DUSAKAWI"
    t = db.get(TrabajoBotRecord, r["trabajo_id"])
    assert t.bot_id == "dusakawi-radicar"
    bot = bots_hus.obtener("dusakawi-radicar")
    assert bots_hus.armar_argumentos(bot, json.loads(t.parametros)) == ["--limite", "1"]


def test_el_ensayo_de_sie_va_con_su_factura(db, gestor):
    from app.models.db import RadicacionEpsRecord, TrabajoBotRecord

    libro = _cabildos(db, auditor_email=gestor.email)
    r = rv.pedir_al_robot(db, libro, gestor, None, ensayo=True)
    assert db.query(RadicacionEpsRecord).count() == 0
    datos = json.loads(db.get(TrabajoBotRecord, r["trabajo_id"]).parametros)
    assert bots_hus.armar_argumentos(bots_hus.obtener("dusakawi-radicar"), datos) == [
        "--ensayo",
        "--factura",
        FACTURA,
    ]


def test_el_catalogo_trae_el_robot_de_sie():
    bot = bots_hus.obtener("dusakawi-radicar")
    assert bot.archivo == "tools/radicar_glosas_dusakawi.py"
    assert (RAIZ / bot.archivo).is_file()
    assert {"--ensayo", "--factura"} <= {c.bandera for c in bot.campos}
    assert "ensayo" in bot.riesgo.lower() and "PILOTO" in bot.riesgo


# ─── El robot: lo que revisa antes de tocar SIE ─────────────────────────────

#: El párrafo que escribe el motor, con los días y las fechas de la HUS0000566059: es la
#: respuesta de los 5 conceptos del PDF radicable que mandó Yesid el 09-12-2026.
PARRAFO = generar_texto_extemporanea(34, "2026-10-01", "2026-11-23")


def _escrito_del_concepto(codigo="FA0601", valor="$ 14.500", parrafo=PARRAFO) -> str:
    """El escrito de un concepto contestado en «Analizar», en texto: el cuadro de su
    renglón (código, concepto y valor) y después el párrafo. El cuadro cambia de un
    renglón a otro; el párrafo, no."""
    return (
        f"Concepto de la objeción: {codigo} — el cargo presenta diferencias.\n"
        f"Concepto de la respuesta: RE9502 — GLOSA NO PROCEDE. Valor objetado: {valor}\n\n"
        f"RESPUESTA DEL HOSPITAL\n{parrafo}"
    )


def _renglon(**kw) -> dict:
    base = {
        "concepto_id": 1,
        "codigo_glosa": "FA0601",
        "valor_objetado": 2900.0,
        "valor_aceptado": 0.0,
        "codigo_respuesta": "RE9502",
        "texto": _escrito_del_concepto(),
        "motivo": "",
    }
    base.update(kw)
    return base


def test_la_factura_va_sin_los_ceros():
    assert rad.factura_corta("HUS0000566059") == "HUS566059"
    assert rad.factura_corta("hus566059") == "HUS566059"
    assert rad.factura_corta(" HUS0000580849 ") == "HUS580849"


class TestRevisarRenglones:
    def test_va_con_996_y_solo_el_parrafo_de_la_extemporanea(self):
        """Yesid, 09-12-2026: «que sea solo con la observacion de la extemporanedad». Los
        13 escritos de la HUS0000566059 salían distintos por el cuadro de cada renglón; la
        respuesta, en el PDF, era la misma en todos."""
        e = rad.revisar_renglones(
            [
                _renglon(),
                _renglon(codigo_glosa="TA0201", texto=_escrito_del_concepto("TA0201", "$ 99.000")),
                _renglon(codigo_glosa="TA5701", texto=_escrito_del_concepto("TA5701", "$ 6.000")),
            ]
        )
        assert e.opcion == "Glosa 996 (GI = 0)"
        assert e.observacion == PARRAFO
        assert "RESPUESTA DEL HOSPITAL" not in e.observacion

    def test_el_escrito_de_la_importacion_tambien_va_solo_con_el_parrafo(self):
        """El de antes, que trae el título y la EPS: también va solo el párrafo, como el
        que Yesid pegó en SIE en su grabación."""
        texto = escrito_para_la_entidad(_dictamen_extemporanea(EPS, FACTURA, 34))
        assert rad.revisar_renglones([_renglon(texto=texto)]).observacion == (
            generar_texto_extemporanea(34)
        )

    def test_si_los_renglones_dicen_dias_distintos_no_la_radica(self):
        otro = generar_texto_extemporanea(35, "2026-10-01", "2026-11-24")
        with pytest.raises(rc.RequierePersona, match="días distintos.*34 y 35"):
            rad.revisar_renglones([_renglon(), _renglon(texto=_escrito_del_concepto(parrafo=otro))])

    @pytest.mark.parametrize(
        ("renglones", "dice"),
        [
            (None, "de antes del 09-12-2026"),
            ([], "ningún renglón"),
            ([_renglon(motivo="no tiene respuesta en el motor")], "no tiene respuesta"),
            ([_renglon(texto="  ")], "no tiene escrito"),
            ([_renglon(valor_aceptado=2900.0)], "acepta \\$ 2.900"),
            ([_renglon(codigo_respuesta="RE9901")], "RE9901.*no se adivina"),
            ([_renglon(codigo_respuesta="")], "un código que el motor no tiene"),
            ([_renglon(), _renglon(texto="OTRO ESCRITO")], "no trae el párrafo"),
        ],
    )
    def test_lo_que_no_deja_radicar_solo(self, renglones, dice):
        with pytest.raises(rc.RequierePersona, match=dice):
            rad.revisar_renglones(renglones)


class TestLoQueContestaSie:
    @pytest.mark.parametrize(
        "mensaje",
        [
            "Respuesta enviada con éxito",
            "La glosa fue radicada correctamente. Radicado No. 7788",
            "Registro guardado",
        ],
    )
    def test_lo_que_dice_que_quedo(self, mensaje):
        assert rad.dice_que_quedo(mensaje)

    @pytest.mark.parametrize(
        "mensaje",
        ["", "Error: debe diligenciar los datos obligatorios", "No se pudo guardar", "Hola"],
    )
    def test_lo_que_no_dice_que_quedo(self, mensaje):
        assert not rad.dice_que_quedo(mensaje)

    def test_el_radicado_es_el_numero_que_da_sie(self):
        assert rad.radicado_de("Radicado No. 7788 guardado", "HUS566059") == "7788"
        assert rad.radicado_de("Glosa radicada correctamente", "HUS566059") == (
            "DUSAKAWI-HUS566059"
        )


class TestLaClave:
    def test_sin_la_clave_en_el_pc_no_entra(self, monkeypatch):
        monkeypatch.delenv("DUSAKAWI_USER", raising=False)
        monkeypatch.delenv("DUSAKAWI_PASSWORD", raising=False)
        monkeypatch.setattr(rad, "variable_de_windows", lambda n: "")
        with pytest.raises(rc.SesionNoDisponible, match="DUSAKAWI_PASSWORD"):
            rad.credenciales()

    def test_el_nit_es_el_del_hospital_si_no_se_guardo_otro(self, monkeypatch):
        monkeypatch.setenv("DUSAKAWI_USER", "usuario-de-prueba")
        monkeypatch.setenv("DUSAKAWI_PASSWORD", "clave-de-prueba")
        monkeypatch.delenv("DUSAKAWI_NIT", raising=False)
        monkeypatch.setattr(rad, "variable_de_windows", lambda n: "")
        assert rad.credenciales() == ("900006037", "usuario-de-prueba", "clave-de-prueba")


# ─── El robot en un navegador, contra un SIE imitado ────────────────────────
#
# Los campos son los de la grabación del 09-12-2026: la entrada con j_idt19:…, el
# menú «Respuesta Glosa 1», la factura en #j_idt80 y el filtro #j_idt85, el botón
# «Haga [clic] para editar», las observaciones tabInvoice:j_idt192:<i>:j_idt302:<j>:
# j_idt333 con su desplegable de respuesta, «Soportes Adicionales» con «Importar», el
# tipo «Detalles de cargos» y «Enviar». Lo que hace SIE al enviar es inventado.

SIE_IMITADO = r"""<!doctype html>
<html><head><meta charset="utf-8"><title>SIE imitado</title>
<style>.oculto{display:none}.ui-selectonemenu-panel{border:1px solid #888;background:#fff}
.ui-radiobutton-icon{display:inline-block;width:14px;height:14px;border:1px solid #444}</style>
</head><body>
<div id="login">
  <input name="j_idt19:j_idt23" type="text">
  <input name="j_idt19:j_idt28" type="text">
  <input name="j_idt19:j_idt32" type="password">
  <button type="button" id="ingresar"><span class="ui-icon"></span> Ingresar</button>
  <div class="ui-messages" id="msg-login"></div>
</div>
<div id="salida" class="oculto">
  <p>La sesión se ha cerrado correctamente. Será redirigido al inicio.</p>
  <button type="button" id="volver"><span class="ui-icon"></span><span>ui-button</span></button>
</div>
<div id="app" class="oculto">
  <a href="#" id="menu-rg1">Respuesta Glosa 1</a>
  <div id="busqueda" class="oculto">
    <input id="j_idt80" type="text">
    <div id="j_idt85" class="ui-selectonemenu" data-opciones="Sí|No">
      <label id="j_idt85_label" class="ui-selectonemenu-label">Seleccione</label>
      <div class="ui-selectonemenu-trigger"><span class="ui-icon ui-icon-triangle-1-s"></span></div>
    </div>
    <button type="button" id="buscar"><span class="ui-icon"></span> Buscar</button>
    <button type="button" id="limpiar"><span class="ui-icon"></span> Limpiar</button>
    <table id="resultados"></table>
  </div>
  <div id="edicion" class="oculto">
    <a href="#" id="tab-cm">Cuentas Médica</a> <a href="#" id="tab-sa">Soportes Adicionales</a>
    <a href="#" id="tab-tz">Trazabilidad</a>
    <div id="cuentas"><table id="renglones"></table>
      <span class="ui-fileupload-choose oculto" id="otra-entrada"><input type="file" aria-label="Adjuntar"></span></div>
    <div id="trazabilidad" class="oculto">
      <div>Usuario IPS Respuesta Glosa 1:</div>
      <div>Fecha Respuesta IPS Glosa 1:</div><div id="fecha-rta"></div>
      <div>Fecha Máxima para responder EPS Glosa 1:</div>
    </div>
    <div id="soportes" class="oculto">
      <span class="ui-fileupload-choose">Seleccione<input type="file" id="archivo" aria-label="Seleccione"></span>
      <button type="button" id="importar"><span class="ui-icon"></span> Importar</button>
      <div id="importados"></div>
    </div>
    <button type="button" id="enviar"><span class="ui-icon"></span> Enviar</button>
  </div>
  <div class="ui-growl"><div class="ui-growl-message" id="growl" style="display:none"></div></div>
</div>
<script>
const C = Object.assign({usuario: 'u', clave: 'c', nit: '900006037', facturas: {},
  maxlength: 0, respuesta: 'Respuesta enviada con éxito. Radicado No. 7788',
  guarda_sin_enviar: false}, window.SIE_CONF || {});
const S = window.__sie = {eventos: [], importado: null, tipo: null, enviado: null,
  guardado: {}, factura: null, respondida: !!C.respondida, sesion: null,
  envio: C.ya_enviada || ''};
// La observación del primer renglón que quedó guardada antes (la grabación del 09-12).
if (C.observacion_previa) S.guardado['tabInvoice:j_idt192:0:j_idt302:0:j_idt333'] = C.observacion_previa;
const $ = (id) => document.getElementById(id);
const ver = (id, si) => $(id).classList.toggle('oculto', !si);
// Como PrimeFaces: el panel de cada desplegable es «<id>_panel» y sus opciones «<id>_0»,
// «<id>_1»… Con `paneles_quedan`, el panel que se cierra se queda en la página, sin dejarse
// oprimir (así estaba SIE en el piloto del 09-12-2026).
function cerrarPaneles() {
  document.querySelectorAll('.ui-selectonemenu-panel').forEach(p => {
    if (!C.paneles_quedan) { p.remove(); return; }
    p.style.opacity = '0'; p.style.pointerEvents = 'none';
  });
}
function menu(div, alEscoger) {
  const abrir = (ev) => {
    ev.preventDefault(); cerrarPaneles();
    if (div.id && document.getElementById(div.id + '_panel')) document.getElementById(div.id + '_panel').remove();
    const ul = document.createElement('ul'); ul.className = 'ui-selectonemenu-panel';
    if (div.id) ul.id = div.id + '_panel';
    div.dataset.opciones.split('|').forEach((o, i) => {
      const li = document.createElement('li'); li.setAttribute('role', 'option');
      if (div.id) li.id = div.id + '_' + i;
      li.textContent = o;
      li.onclick = () => { div.querySelector('label').textContent = o; div.dataset.valor = o;
        cerrarPaneles(); if (alEscoger) alEscoger(o); };
      ul.appendChild(li);
    });
    div.parentNode.appendChild(ul);
  };
  div.querySelector('label').onclick = abrir;
  div.querySelector('.ui-selectonemenu-trigger').onclick = abrir;
}
document.addEventListener('keydown', e => { if (e.key === 'Escape') cerrarPaneles(); });
$('ingresar').onclick = () => {
  const v = n => document.querySelector(`input[name="j_idt19:${n}"]`).value;
  if (v('j_idt23') === C.nit && v('j_idt28') === C.usuario && v('j_idt32') === C.clave) {
    ver('login', false); ver('app', true); S.eventos.push('entro'); S.sesion = 'hus';
    sessionStorage.setItem('sesion', 'hus');
    if (C.menu_tapado) {  // algo encima de la página después de entrar
      const t = document.createElement('div'); t.id = 'tapa';
      t.style.cssText = 'position:fixed;left:0;top:0;width:100%;height:100%;z-index:999';
      document.body.appendChild(t);
    }
  } else { $('msg-login').textContent = 'Usuario o clave inválidos'; }
};
$('menu-rg1').onclick = (e) => { e.preventDefault(); ver('busqueda', true); ver('edicion', false);
  $('resultados').innerHTML = ''; $('j_idt80').value = ''; cerrarPaneles(); };
menu($('j_idt85'));
// Como en el PC el 09-12-2026: con el filtro en «No», SIE no mostró la factura.
if (C.filtro_puesto) { $('j_idt85').dataset.valor = C.filtro_puesto;
  $('j_idt85').querySelector('label').textContent = C.filtro_puesto; }
$('limpiar').onclick = () => { $('j_idt80').value = ''; $('resultados').innerHTML = '';
  delete $('j_idt85').dataset.valor; $('j_idt85').querySelector('label').textContent = 'Seleccione';
  S.eventos.push('limpio'); };
$('buscar').onclick = () => {
  const f = $('j_idt80').value.trim(); $('resultados').innerHTML = '';
  S.eventos.push('busco');
  if (S.sesion !== 'hus' || C.sesion_cae) {  // sin la sesión del hospital, como el 09-12
    const g = $('growl'); g.style.display = 'block';
    g.textContent = 'Error no manejado: Error no manejado:'; return;
  }
  const quiere = $('j_idt85').dataset.valor === 'Sí';
  if (quiere !== S.respondida) return;
  if (C.facturas[f]) pintarResultados(f);
};
// La fila de la búsqueda, como en SIE el 10-12-2026: la columna «Envio Respuesta» trae la
// fecha cuando la respuesta salió. `sin_columna_envio`: un SIE sin esa columna.
function pintarResultados(f) {
  const col = C.sin_columna_envio ? '' : '<th>Envio Respuesta</th>';
  const celda = C.sin_columna_envio ? '' : '<td>' + (S.envio || '') + '</td>';
  $('resultados').innerHTML = '<thead><tr><th></th><th>Factura</th><th>Valor Glosa</th>' + col +
    '</tr></thead><tbody><tr><td><button type="button" id="editar">Haga [clic] para editar el ' +
    'registro</button></td><td>' + f + '</td><td>140.500</td>' + celda + '</tr></tbody>';
  $('editar').onclick = () => abrir(f);
}
function abrir(f) {
  S.factura = f; ver('busqueda', false); ver('edicion', true); ver('cuentas', true);
  ver('soportes', false);
  const n = C.facturas[f], t = $('renglones'); t.innerHTML = '';
  for (let k = 0; k < n; k++) {
    const nombre = `tabInvoice:j_idt192:${Math.floor(k / 2)}:j_idt302:${k % 2}:j_idt333`;
    const tr = document.createElement('tr');
    const idMenu = `tabInvoice:j_idt192:${Math.floor(k / 2)}:j_idt302:${k % 2}:cmbTipoContrato`;
    tr.innerHTML = '<td><div class="ui-selectonemenu" id="' + idMenu + '" data-opciones="Glosa 996 (GI = 0)|' +
      'Glosa 998 (GI = 0)"><label class="ui-selectonemenu-label">Seleccione</label>' +
      '<div class="ui-selectonemenu-trigger"><span class="ui-icon ui-icon-triangle-1-s">' +
      '</span></div></div></td><td><input type="text" name="' + nombre + '"' +
      (C.maxlength ? ' maxlength="' + C.maxlength + '"' : '') + '></td>';
    t.appendChild(tr);
    const g = S.guardado[nombre];
    if (g) tr.querySelector('input').value = g;
    tr.querySelector('input').addEventListener('input', (e) => {
      if (C.maxlength) e.target.value = e.target.value.slice(0, C.maxlength);
      if (C.guarda_sin_enviar) S.guardado[nombre] = e.target.value;
    });
    menu(tr.querySelector('.ui-selectonemenu'));
  }
  $('importados').innerHTML = ''; S.importado = null; S.tipo = null;
  $('fecha-rta').textContent = C.ya_enviada || S.fecha_rta || '';
}
const pestana = (cual) => { ver('cuentas', cual === 'cm'); ver('soportes', cual === 'sa');
  ver('trazabilidad', cual === 'tz'); };
$('tab-cm').onclick = (e) => { e.preventDefault(); pestana('cm'); };
$('tab-sa').onclick = (e) => { e.preventDefault(); pestana('sa'); };
$('tab-tz').onclick = (e) => { e.preventDefault(); pestana('tz'); S.eventos.push('trazabilidad'); };
$('importar').onclick = () => {
  const a = $('archivo').files[0]; if (!a) return;
  S.importado = a.name; S.eventos.push('importo');
  $('importados').innerHTML = '<div class="ui-radiobutton"><span class="ui-radiobutton-icon">' +
    '</span></div>' + a.name + ' <input type="text" id="tipo"><ul id="tipos"></ul>';
  $('tipo').oninput = () => {
    const ul = $('tipos'); ul.innerHTML = '';
    if ($('tipo').value.toLowerCase().startsWith('det')) {
      ['Detalles de cargos. En el caso de los servicios', 'Epicrisis'].forEach(o => {
        const li = document.createElement('li'); li.setAttribute('role', 'option');
        li.textContent = o; li.onclick = () => { S.tipo = o; ul.innerHTML = ''; };
        ul.appendChild(li);
      });
    }
  };
};
$('enviar').onclick = () => {
  // `pregunta`: SIE pregunta en un cuadro cualquiera, no en el de confirmar de PrimeFaces.
  if (C.pregunta && !S.confirmo) {
    S.eventos.push('pregunta');
    const d = document.createElement('div'); d.className = 'ui-dialog';
    d.innerHTML = '<div>¿Está seguro de enviar la respuesta? Después no se puede cambiar.</div>' +
      '<button type="button" id="preg-si">Sí</button> <button type="button" id="preg-no">No</button>';
    document.body.appendChild(d);
    $('preg-si').onclick = () => { d.remove(); S.confirmo = true; $('enviar').onclick(); };
    $('preg-no').onclick = () => { d.remove(); };
    return;
  }
  const filas = [...document.querySelectorAll('#renglones tr')].map(tr => ({
    opcion: tr.querySelector('.ui-selectonemenu').dataset.valor || '',
    observacion: tr.querySelector('input').value}));
  const g = $('growl'); g.style.display = 'block';
  if (!filas.length || filas.some(f => !f.opcion || !f.observacion) || !S.importado || !S.tipo) {
    g.textContent = 'Error: debe diligenciar los datos obligatorios'; return;
  }
  S.enviado = {factura: S.factura, filas: filas, archivo: S.importado, tipo: S.tipo};
  S.eventos.push('envio'); g.textContent = C.respuesta;
  if (!C.envio_no_cambia) { S.envio = '2026/12/10 00:00'; S.respondida = true; }
  // Como SIE el 10-12-2026: después de «Enviar» vuelve a la búsqueda, con la fila.
  ver('edicion', false); ver('busqueda', true); pintarResultados(S.factura);
};
// Otra entrada de archivo antes que la de «Soportes Adicionales», en otra pestaña (el
// piloto del 09-12-2026 escogió el PDF en la primera de la página y «Importar» no salió).
if (!C.otras_entradas_de_archivo) $('otra-entrada').remove();
// Como en SIE el 09-12-2026: «Importar» sale después de escoger el archivo.
if (C.importar_tras_escoger) {
  ver('importar', false);
  $('archivo').addEventListener('change', () => ver('importar', true));
}
// 09-12-2026: homeIps.xhtml abría «Respuesta Glosa 1» sin pedir la clave y sin sesión
// (`directo`). «Salir» lleva a «Sesión Cerrada», con el botón que abre la entrada.
$('volver').onclick = () => { ver('salida', false); ver('login', true); };
if (location.search.indexOf('salir') >= 0) {
  ver('login', false); ver('salida', true); S.eventos.push('salio');
  if (C.salida_sin_entrada) $('volver').remove();
} else if (location.search.indexOf('respuesta') >= 0) {  // la página de «Respuesta Glosa 1»
  ver('login', false); ver('app', true); ver('busqueda', true); S.eventos.push('pagina');
  S.sesion = sessionStorage.getItem('sesion') === 'hus' ? 'hus' : 'anonima';
} else if (C.directo) {  // homeIps no trae el formulario de la clave
  $('login').remove(); ver('app', true); S.sesion = 'anonima';
}
</script></body></html>
"""


@pytest.fixture
def sie(tmp_path, monkeypatch):
    """Un navegador de verdad abierto en el SIE imitado. `sie(**conf)` lo arma."""
    sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright
    html = tmp_path / "sie.html"
    html.write_text(SIE_IMITADO, encoding="utf-8")
    monkeypatch.setattr(rad, "URL_SIE", html.as_uri())
    monkeypatch.setattr(rad, "URL_SALIR", html.as_uri() + "?salir=1")
    monkeypatch.setattr(rad, "URL_RESPUESTA", html.as_uri() + "?respuesta=1")
    monkeypatch.setattr(rad, "ESPERA_MENU_MS", 1_000)
    monkeypatch.setattr(rad, "ESPERA_MS", 4_000)
    monkeypatch.setattr(rad, "ESPERA_ENTRADA_MS", 1_000)
    monkeypatch.setattr(rad, "ESPERA_PREGUNTA_MS", 300)
    monkeypatch.setattr(rad, "ESPERA_OPCIONES_MS", 1_500)
    pw = sync_playwright().start()
    try:
        navegador = pw.chromium.launch()
    except Exception as e:  # noqa: BLE001
        pw.stop()
        pytest.skip(f"no arrancó el navegador: {e}")
    paginas = []

    def abrir(**conf):
        conf.setdefault("facturas", {"HUS566059": 3})
        page = navegador.new_page()
        page.add_init_script(f"window.SIE_CONF = {json.dumps(conf)};")
        paginas.append(page)
        rad.entrar(page, "900006037", "u", "c")
        return page

    yield abrir
    for p in paginas:
        p.close()
    navegador.close()
    pw.stop()


@pytest.fixture
def cola_y_pdf(monkeypatch, tmp_path):
    pdf = tmp_path / "HUS0000566059.pdf"
    pdf.write_bytes(b"%PDF-1.4\n%prueba\n")

    class _Cola:
        def cerrar(self):
            pass

    monkeypatch.setattr(rad, "_la_cola", lambda: _Cola())
    monkeypatch.setattr(rad, "bajar_pdf_radicable", lambda cola, gid, factura, carpeta: pdf)
    monkeypatch.setattr(rad.radicar, "evidencias", str(tmp_path / "evidencias"))
    return pdf


def _fila(n=3, **kw) -> dict:
    return {
        "radicacion_id": 1,
        "glosa_id": 10117,
        "factura": FACTURA,
        "renglones": [_renglon(**kw) for _ in range(n)],
    }


def _estado(page) -> dict:
    return page.evaluate("window.__sie")


def test_con_clave_mala_no_entra(sie):
    with pytest.raises(rc.SesionNoDisponible, match="DUSAKAWI_USER y DUSAKAWI_PASSWORD"):
        sie(clave="otra")


# ─── La entrada, siempre con la clave (09-12-2026) ──────────────────────────
#
# Los ensayos de ese día no encontraron la HUS566059: el robot entraba por homeIps.xhtml,
# que abre «Respuesta Glosa 1» sin pedir la clave y sin sesión, y SIE contestaba «Error no
# manejado» y «No existen datos para mostrar». Yesid: «ES EL ERROR QUE SALE CUANDO ENTRA
# DIRECTO SIN COLOCAR PRIMERO LAS CREDENCIALES QUE SON».


def test_la_entrada_es_la_de_prestadores():
    assert rad.URL_SIE.endswith("/sie_dusakawi/loginIps.xhtml")
    assert rad.URL_SALIR.endswith("/sie_dusakawi/pages/logout.xhtml?entryIps=1")


def test_si_sie_abre_sin_pedir_la_clave_sale_y_entra_con_ella(sie, cola_y_pdf):
    page = sie(directo=True)
    assert _estado(page)["eventos"][:2] == ["salio", "entro"]
    radicado, _ = rad.radicar(page, _fila(), lambda: None)
    assert radicado == "7788"


def test_si_ni_con_salir_pide_la_clave_no_sigue(sie):
    with pytest.raises(rc.SesionNoDisponible, match="ni después de «Salir»"):
        sie(directo=True, salida_sin_entrada=True)


def test_si_el_menu_no_se_deja_oprimir_va_directo_a_la_pagina(sie, cola_y_pdf):
    """09-12-2026, 3:55 p. m.: ya adentro con la clave, un clic se quedó esperando 30 s."""
    page = sie(menu_tapado=True)
    radicado, _ = rad.radicar(page, _fila(), lambda: None)
    assert radicado == "7788"
    assert _estado(page)["eventos"][0] == "pagina"  # la de «Respuesta Glosa 1», con la sesión


def test_que_paso_dice_que_elemento_y_por_que():
    class TimeoutError(Exception):  # como el de Playwright
        pass

    e = TimeoutError(
        "Locator.click: Timeout 30000ms exceeded.\nCall log:\n"
        '  - waiting for get_by_role("link", name="Respuesta Glosa 1").first\n'
        '    - locator resolved to <a href="#">Respuesta Glosa 1</a>\n'
        "  - attempting click action\n"
        "    59 × waiting for element to be visible, enabled and stable\n"
        "      - element is outside of the viewport\n"
    )
    dice = rad._que_paso(e)
    assert dice.startswith("TimeoutError: Locator.click: Timeout 30000ms exceeded.")
    assert "Respuesta Glosa 1</a>" in dice and dice.endswith("element is outside of the viewport")
    assert "\n" not in dice
    assert rad._que_paso(ValueError("")) == "ValueError"
    # El piloto del 09-12-2026: el último renglón era «waiting 500ms», no el motivo.
    e = TimeoutError(
        "Locator.click: Timeout 30000ms exceeded.\nCall log:\n"
        '    - locator resolved to <li role="option" id="x_0">Glosa 996 (GI = 0)</li>\n'
        "  - attempting click action\n"
        "    58 × waiting for element to be visible, enabled and stable\n"
        "       - <td>…</td> intercepts pointer events\n"
        "     - retrying click action\n"
        "       - waiting 500ms\n"
    )
    assert rad._que_paso(e).endswith("<td>…</td> intercepts pointer events")


def test_el_fallo_de_la_pagina_dice_que_paso_y_deja_el_pantallazo(sie, cola_y_pdf, monkeypatch):
    """Un error del navegador (no del robot) sale con su motivo y el pantallazo de SIE."""

    def falla(page, cuantos):
        raise ValueError("el renglón se movió")

    monkeypatch.setattr(rad, "campos_de_los_renglones", falla)
    page = sie()
    with pytest.raises(RuntimeError, match="ValueError: el renglón se movió") as e:
        rad.radicar(page, _fila(), lambda: None)
    assert not isinstance(e.value, rc.RequierePersona)
    ruta = str(e.value).split("Pantallazo: ")[1]
    assert Path(ruta).is_file() and "_FALLO_" in ruta


def test_el_error_de_sie_al_buscar_no_pasa_por_factura_que_no_esta(sie, cola_y_pdf):
    """No queda para una persona como «no está»: no se envió nada y se puede volver a mandar."""
    page = sie(sesion_cae=True)
    avisos = []
    with pytest.raises(RuntimeError, match="Error no manejado") as e:
        rad.radicar(page, _fila(), lambda: avisos.append(1))
    assert not isinstance(e.value, rc.RequierePersona)
    assert avisos == [] and _estado(page)["enviado"] is None
    assert _estado(page)["eventos"].count("busco") == 1  # no sigue con «Respondida = Sí»


def test_llena_cada_renglon_avisa_antes_de_subir_el_pdf_y_envia(sie, cola_y_pdf):
    page = sie()
    importado_al_avisar = []

    def avisar():
        importado_al_avisar.append(_estado(page)["importado"])

    radicado, pantallazo = rad.radicar(page, _fila(), avisar)
    assert radicado == "7788" and Path(pantallazo).is_file()
    assert importado_al_avisar == [None]  # el aviso va antes de «Importar»
    enviado = _estado(page)["enviado"]
    assert enviado["factura"] == "HUS566059"
    assert enviado["archivo"] == "HUS0000566059.pdf"
    assert enviado["tipo"].startswith("Detalles de cargos")
    assert len(enviado["filas"]) == 3
    assert all(
        f == {"opcion": "Glosa 996 (GI = 0)", "observacion": PARRAFO} for f in enviado["filas"]
    )


def test_cada_renglon_escoge_en_su_propio_desplegable(sie, cola_y_pdf):
    """09-12-2026, 4:43 p. m., el piloto: SIE deja en la página el panel de cada desplegable
    que se abrió, y el robot, llenando el renglón 2, se quedó esperando la «Glosa 996» del
    renglón 1 («cmbTipoContrato_0» del renglón 0). Cada renglón escoge en su propio panel."""
    page = sie(paneles_quedan=True)
    radicado, _ = rad.radicar(page, _fila(), lambda: None)
    assert radicado == "7788"
    assert [f["opcion"] for f in _estado(page)["enviado"]["filas"]] == ["Glosa 996 (GI = 0)"] * 3


def test_si_los_renglones_no_cuadran_no_toca_nada(sie, cola_y_pdf):
    page = sie(facturas={"HUS566059": 2})
    avisos = []
    with pytest.raises(rc.RequierePersona, match="SIE muestra 2 renglón.*el motor tiene 3"):
        rad.radicar(page, _fila(3), lambda: avisos.append(1))
    assert avisos == [] and _estado(page)["enviado"] is None


def test_si_sie_corta_la_observacion_no_envia(sie, cola_y_pdf):
    page = sie(maxlength=60)
    avisos = []
    with pytest.raises(rc.RequierePersona, match="SIE cortó la observación del renglón 1"):
        rad.radicar(page, _fila(), lambda: avisos.append(1))
    assert avisos == [] and _estado(page)["enviado"] is None


def test_la_factura_que_sie_no_muestra_la_mira_una_persona_con_el_pantallazo(sie, cola_y_pdf):
    page = sie(facturas={"HUS999999": 3})
    with pytest.raises(rc.RequierePersona, match="SIE no muestra la factura HUS566059") as e:
        rad.radicar(page, _fila(), lambda: None)
    ruta = str(e.value).split("Pantallazo de la búsqueda: ")[1]
    assert Path(ruta).is_file() and "BUSQUEDA" in ruta


def test_limpia_la_busqueda_y_no_pone_el_filtro_en_no(sie, cola_y_pdf):
    """09-12-2026, el primer ensayo en el PC: con el filtro en «No», SIE no mostró la
    HUS566059. En la grabación, la búsqueda que la encontró fue después de «Limpiar»."""
    page = sie(filtro_puesto="No")
    radicado, _ = rad.radicar(page, _fila(), lambda: None)
    assert radicado == "7788"
    eventos = _estado(page)["eventos"]
    assert eventos.index("limpio") < eventos.index("busco")


def test_si_sie_no_dice_que_quedo_queda_dudosa(sie, cola_y_pdf):
    page = sie(respuesta="Se presentó una novedad, intente más tarde", envio_no_cambia=True)
    with pytest.raises(RuntimeError, match="SIE no confirmó el envío"):
        rad.radicar(page, _fila(), lambda: None)


# ─── Lo que se vio en SIE el 09-12-2026, después de la grabación ────────────
#
# La HUS566059 ya no salía en la búsqueda pendiente: solo salía con «Respondida = Sí», sin
# haberse enviado. Sus renglones mostraban «Glosa 996» y la observación vacía. Algunas
# pruebas ponen además una observación guardada, por si SIE guardara también lo escrito: el
# robot la reemplaza.
#
# Lo que dice si la respuesta salió es la columna «Envio Respuesta» de la búsqueda: el
# 10-12-2026, después de «Enviar», SIE volvió a la búsqueda y la fila decía «2026/12/10
# 00:00» (antes, vacía). «Trazabilidad» traía vacíos todos sus campos, hasta la fecha de
# radicación: no sirve para esto.


@pytest.mark.parametrize(
    "como, envio, dice",
    [
        ("", "", ""),
        ("", None, ""),  # pendiente y sin la columna: al enviar manda el aviso
        ("respondida", "", ""),  # «Respondida = Sí» y sin enviar: se sigue
        ("respondida", None, "no se pudo leer «Envio Respuesta»"),
        ("", "2026/12/08 00:00", "ya se envió («Envio Respuesta»: 2026/12/08 00:00)"),
        ("respondida", "2026/12/08 00:00", "ya se envió"),
    ],
)
def test_por_que_no_se_envia(como, envio, dice):
    motivo = rad.por_que_no_se_envia("HUS566059", como, envio)
    assert (dice in motivo) if dice else motivo == ""


def test_lee_envio_respuesta_de_la_busqueda(sie):
    """Como el pantallazo del 10-12-2026: la fila de la HUS566059 en la búsqueda."""
    page = sie(ya_enviada="2026/12/10 00:00")
    como, envio = rad.buscar_la_factura(page, "HUS566059")
    assert (como, envio) == ("", "2026/12/10 00:00")
    page = sie()
    assert rad.buscar_la_factura(page, "HUS566059") == ("", "")
    page = sie(sin_columna_envio=True)
    assert rad.buscar_la_factura(page, "HUS566059") == ("", None)


def test_la_que_sie_guardo_sin_enviar_la_busca_como_respondida_y_la_envia(sie, cola_y_pdf):
    page = sie(respondida=True, observacion_previa="LO QUE QUEDÓ DE LA GRABACIÓN")
    radicado, pantallazo = rad.radicar(page, _fila(), lambda: None)
    assert radicado == "7788" and "_ENVIO_" in pantallazo and Path(pantallazo).is_file()
    estado = _estado(page)
    assert estado["eventos"].count("busco") == 2  # pendiente: nada; «Respondida = Sí»: ella
    assert all(f["observacion"] == PARRAFO for f in estado["enviado"]["filas"])


def test_si_envio_respuesta_ya_tiene_fecha_no_envia_otra_vez(sie, cola_y_pdf):
    page = sie(respondida=True, ya_enviada="2026/12/08 00:00")
    avisos = []
    with pytest.raises(rc.RequierePersona, match=r"ya se envió.*2026/12/08 00:00"):
        rad.radicar(page, _fila(), lambda: avisos.append(1))
    assert avisos == [] and _estado(page)["enviado"] is None


def test_manda_envio_respuesta_aunque_sie_no_de_aviso(sie, cola_y_pdf):
    """10-12-2026: SIE no dio ningún aviso al enviar; la fecha de «Envio Respuesta» sí."""
    page = sie(respuesta="")
    radicado, pantallazo = rad.radicar(page, _fila(), lambda: None)
    assert radicado == "DUSAKAWI-HUS566059" and "_ENVIO_" in pantallazo


def test_si_envio_respuesta_sigue_vacia_queda_dudosa_aunque_el_aviso_diga_exito(sie, cola_y_pdf):
    page = sie(envio_no_cambia=True)
    with pytest.raises(RuntimeError, match="«Envio Respuesta» de HUS566059 está vacía"):
        rad.radicar(page, _fila(), lambda: None)


def test_el_ensayo_de_la_que_sie_guardo_sin_enviar(sie, tmp_path):
    """La observación que quedó de la grabación no es del ensayo: no es una alarma."""
    page = sie(respondida=True, observacion_previa="LO QUE QUEDÓ DE LA GRABACIÓN")
    assert rad.ensayar(page, _fila(), tmp_path) == 0
    assert _estado(page)["enviado"] is None


def test_el_ensayo_no_sigue_si_ya_se_envio(sie, tmp_path):
    page = sie(respondida=True, ya_enviada="2026/12/08 00:00")
    assert rad.ensayar(page, _fila(), tmp_path) == 1


def test_la_respondida_sin_la_columna_no_se_envia(sie, cola_y_pdf):
    """Sin «Envio Respuesta» no se sabe si la que sale como «Respondida = Sí» ya se envió."""
    page = sie(respondida=True, sin_columna_envio=True)
    avisos = []
    with pytest.raises(rc.RequierePersona, match=r"no se pudo leer «Envio Respuesta»"):
        rad.radicar(page, _fila(), lambda: avisos.append(1))
    assert avisos == [] and _estado(page)["enviado"] is None


def test_el_ensayo_no_sigue_con_la_respondida_sin_la_columna(sie, tmp_path):
    page = sie(respondida=True, sin_columna_envio=True)
    assert rad.ensayar(page, _fila(), tmp_path) == 1


def test_la_pendiente_sin_la_columna_se_envia_y_manda_el_aviso(sie, cola_y_pdf):
    page = sie(sin_columna_envio=True)
    radicado, pantallazo = rad.radicar(page, _fila(), lambda: None)
    assert radicado == "7788" and "_ENVIO_" in pantallazo
    assert _estado(page)["enviado"]["factura"] == "HUS566059"


def test_si_sie_pregunta_en_un_cuadro_se_dice_que_si(sie, cola_y_pdf):
    """El envío de SIE no se ha visto: si pregunta «¿Está seguro?» en un cuadro cualquiera
    (no el de confirmar de PrimeFaces), se contesta «Sí» y queda el pantallazo."""
    page = sie(pregunta=True)
    radicado, _ = rad.radicar(page, _fila(), lambda: None)
    assert radicado == "7788" and "pregunta" in _estado(page)["eventos"]
    assert list(Path(rad.radicar.evidencias).glob("DUSAKAWI_HUS566059_PREGUNTA_*.png"))


def test_escoge_el_pdf_en_el_seleccione_que_se_ve(sie, cola_y_pdf):
    """09-12-2026, 5:17 p. m., el piloto: escogió el PDF en la primera entrada de archivo de
    la página, no en el «Seleccione» de «Soportes Adicionales», e «Importar» nunca salió."""
    page = sie(otras_entradas_de_archivo=True, importar_tras_escoger=True)
    radicado, _ = rad.radicar(page, _fila(), lambda: None)
    assert radicado == "7788" and _estado(page)["enviado"]["archivo"] == "HUS0000566059.pdf"


def test_importar_sale_despues_de_escoger_el_pdf(sie, cola_y_pdf, tmp_path):
    """09-12-2026: «Soportes Adicionales» solo traía «Seleccione» y «Ningún archivo
    seleccionado»; «Importar» sale después de escoger el archivo. El ensayo no lo exige."""
    assert rad.ensayar(sie(importar_tras_escoger=True), _fila(), tmp_path) == 0
    page = sie(importar_tras_escoger=True)
    radicado, _ = rad.radicar(page, _fila(), lambda: None)
    assert radicado == "7788" and _estado(page)["enviado"]["archivo"] == "HUS0000566059.pdf"


def test_el_ensayo_llena_el_primero_y_no_envia(sie, tmp_path):
    page = sie()
    evidencias = tmp_path / "ensayo"
    evidencias.mkdir()
    assert rad.ensayar(page, _fila(), evidencias) == 0
    estado = _estado(page)
    assert estado["enviado"] is None and estado["importado"] is None
    assert "importo" not in estado["eventos"] and "envio" not in estado["eventos"]
    (texto,) = evidencias.glob("ENSAYO_DUSAKAWI_HUS566059_lo_que_va.txt")
    contenido = texto.read_text(encoding="utf-8")
    assert "3 renglones" in contenido and "Glosa 996 (GI = 0)" in contenido
    assert PARRAFO in contenido
    assert list(evidencias.glob("DUSAKAWI_HUS566059_ENSAYO_*.png"))


def test_el_ensayo_avisa_si_sie_guardo_sin_enviar(sie, tmp_path):
    page = sie(guarda_sin_enviar=True)
    assert rad.ensayar(page, _fila(), tmp_path) == 1


def test_el_ensayo_necesita_la_factura(capsys):
    assert rad.main(["--ensayo"]) == 2
    assert "--factura HUS0000566059" in capsys.readouterr().err
