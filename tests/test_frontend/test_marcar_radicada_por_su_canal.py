"""«Marcar radicada» envía la respuesta por el canal de cada entidad (27-11-2026).

Yesid, 27-11-2026: «pero es que la idea es que todas queden como hicimos proteger que
desde hay mismo el boton de marcar radicada se envie la respuesta sin entrar a otros
lados», y «no solo fomag quiere que todas las entidades quden como proteger».

La ventana de «Marcar radicada» de la Bandeja nueva ahora:
- en FOMAG trae el robot de Horus: «🧪 Ensayo sin guardar» y «🤖 Radicar en Horus», con
  la línea de cómo va (`pasosDelRobot`);
- en las que se contestan por correo con las direcciones de la ficha de Cartera, cada
  dirección va con su casilla, y «Copiar» y el envío llevan solo las marcadas;
- donde el motor todavía no envía solo, dice por dónde se radica y por qué
  (`canal.texto`): un portal sin robot, una persona, FTP;
- en PROTEGER, desde el 09-12-2026 (P-263), trae el robot de GENESIS, como el de Horus.

Se prueba en el código de la pantalla, la línea de cómo va con node, y la ventana en
el navegador contra el motor de prueba (glosas inventadas, sin pacientes).
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from test_la_bandeja_recuerda_donde_estaba import arrancar_el_motor_de_la_bandeja
from test_la_pagina_se_recarga_sola import _guion_en_el_navegador
from una_vez_por_corrida import una_vez_por_corrida

RAIZ = Path(__file__).resolve().parents[2]
BANDEJA = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")
RADICACION = (RAIZ / "static" / "v2" / "v2-radicacion.js").read_text(encoding="utf-8")
CSS = (RAIZ / "static" / "v2" / "v2.css").read_text(encoding="utf-8")
GI = "GI-33-5901-2026"


# ── En el código de la pantalla ─────────────────────────────────────────────


def test_la_ventana_lanza_el_robot_y_pregunta_como_va():
    assert "function pasosDelRobot(robot, f)" in BANDEJA
    assert "api('/glosas/' + f.id + '/radicar-con-el-robot'" in BANDEJA
    assert "api('/glosas/' + f.id + '/robot')" in BANDEJA
    assert "🧪 Ensayo sin guardar" in BANDEJA and 'data-robot="radicar"' in BANDEJA
    # Con el robot, la ventana no pide el correo: el canal manda.
    assert "if (robot) cr = null;" in BANDEJA


def test_donde_no_envia_solo_dice_por_donde_se_radica():
    assert "canal && canal.texto ? '<p class=\"fx-canal\">' + esc(canal.texto)" in BANDEJA
    assert ".fx-canal {" in CSS and ".fx-robot-estado {" in CSS


def test_las_dos_pantallas_mandan_solo_las_direcciones_marcadas():
    for js in (BANDEJA, RADICACION):
        assert "function destinatariosHtml(cr)" in js
        assert 'data-para value="' in js
        assert "cr.origen === 'FICHA'" in js
    assert "para: para, confirmo_direcciones: !prueba && cr.origen === 'FICHA'" in BANDEJA
    assert (
        "para: losMarcados(div, cr), confirmo_direcciones: !prueba && cr.origen === 'FICHA'"
        in RADICACION
    )


def test_con_las_direcciones_de_la_ficha_el_envio_real_esta_apagado():
    """P-264 (G-73, 09-12-2026): «Cartera revisa las ocho direcciones antes del primer
    envío real. No se manda nada "como está".» En las dos pantallas el botón de verdad sale
    apagado con el motivo a la vista; la prueba al buzón queda prendida."""
    for js in (BANDEJA, RADICACION):
        assert "var sinRevisar = cr.origen === 'FICHA';" in js
        assert "no se manda nada como está (P-264)" in js
        assert "La prueba al buzón sí se puede." in js
    assert "(noListo || borrador || sinRevisar ? ' disabled' : '')" in BANDEJA
    assert "data-enviar=\"real\"' + (sinRevisar ? ' disabled' : apagado)" in RADICACION
    # El aviso de la ventana de confirmación ya no ofrece mandarlas «revisadas».
    assert "var deLaFicha" not in BANDEJA


def _funcion(nombre: str) -> str:
    i = BANDEJA.index(f"function {nombre}(")
    return BANDEJA[i : BANDEJA.index("\n  }\n", i) + 4]


def test_la_linea_de_como_va_dice_lo_que_pasa():
    node = shutil.which("node")
    if not node:
        pytest.skip("no hay node en este equipo")
    guion = (
        _funcion("comoVaElRobot")
        + _funcion("textoDudosa")
        + _funcion("textoParaUnaPersona")
        + _funcion("quedoParaUnaPersona")
        + _funcion("esDudosa")
        + _funcion("elRobotTermino")
        + "var casos = JSON.parse(process.argv[1]);"
        "console.log(JSON.stringify(casos.map(function (c) { return [comoVaElRobot(c), elRobotTermino(c)]; })));"
    )
    corrida = lambda **kw: {
        "id": 1,
        "estado": "RECLAMADO",
        "progreso": "",
        "error": "",
        "ensayo": False,
        **kw,
    }  # noqa: E731
    libro = lambda **kw: {
        "id": 9,
        "estado": "RECLAMADA",
        "radicado_numero": "",
        "ultimo_error": "",
        **kw,
    }  # noqa: E731
    casos = [
        {"hay_un_pc": False, "corrida": corrida(estado="PENDIENTE")},
        {"hay_un_pc": True, "corrida": corrida(progreso="renglón 1 de 1")},
        {"hay_un_pc": True, "corrida": corrida(), "libro": libro(estado="EN_PORTAL_SIN_CONFIRMAR")},
        {
            "hay_un_pc": True,
            "radicada": True,
            "numero_radicado": GI,
            "corrida": corrida(estado="TERMINADO"),
            "libro": libro(estado="RADICADA", radicado_numero="HORUS-1"),
            "carpeta": {"gi": GI, "detalle": "carpeta lista"},
        },
        {
            "hay_un_pc": True,
            "corrida": corrida(estado="TERMINADO"),
            "libro": libro(estado="FALLIDA", ultimo_error="Horus no abrió"),
        },
        {
            "hay_un_pc": True,
            "corrida": corrida(estado="TERMINADO"),
            "libro": libro(
                estado="VERIFICAR_MANUAL",
                ultimo_error="Se envió y no se pudo confirmar: Horus no dijo «Respuesta guardada "
                "con éxito» después del ✓. Horus decía: «Debe adjuntar el soporte».",
            ),
        },
        {"hay_un_pc": True, "corrida": corrida(estado="TERMINADO", ensayo=True)},
        {"hay_un_pc": True, "corrida": corrida(estado="ERROR", error="sin Chrome")},
        {
            "hay_un_pc": True,
            "corrida": corrida(estado="TERMINADO"),
            "libro": libro(estado="HUMANO_REQUERIDO", ultimo_error="nadie marcó el captcha"),
        },
    ]
    r = subprocess.run(
        [node, "-e", guion, json.dumps(casos)], capture_output=True, text=True, timeout=60
    )
    assert r.returncode == 0, r.stderr
    (cola, en_horus, guardando, radicada, fallida, dudosa, ensayo, error, persona) = json.loads(
        r.stdout
    )
    assert cola[0].startswith("⏳ En cola") and "AGENTE_BOTS.cmd" in cola[0] and cola[1] is False
    assert "renglón 1 de 1" in en_horus[0] and en_horus[1] is False
    assert "oprimió guardar" in guardando[0] and guardando[1] is False
    assert radicada[0].startswith("✅ Radicada") and GI in radicada[0] and "HORUS-1" in radicada[0]
    assert "carpeta lista" in radicada[0] and radicada[1] is True
    assert (
        "No se envió nada" in fallida[0] and "Horus no abrió" in fallida[0] and fallida[1] is True
    )
    assert "No se sabe si quedó" in dudosa[0] and "No la vuelva a mandar" in dudosa[0]
    # 28-11-2026 (G-63): se resuelve en la misma ventana, ya no en «Radicar respuestas».
    assert "diga aquí abajo si quedó" in dudosa[0] and "Radicar respuestas" not in dudosa[0]
    # 27-11-2026, el piloto: la ventana dice también qué vio el robot.
    assert "Lo que vio el robot: Se envió y no se pudo confirmar" in dudosa[0]
    assert "Horus decía: «Debe adjuntar el soporte»" in dudosa[0]
    assert ensayo[0].startswith("✅ Ensayo terminado, sin guardar")
    assert "sin Chrome" in error[0] and error[1] is True
    assert "nadie marcó el captcha" in persona[0]
    # 04-12-2026: dice dónde se deja lo radicado a mano (antes, «deje aquí el número»).
    assert "aquí abajo, en «¿La radicó usted a mano en el portal?»" in persona[0]


def test_radicada_por_otra_corrida_sin_gi_lo_dice():
    node = shutil.which("node")
    if not node:
        pytest.skip("no hay node en este equipo")
    guion = (
        _funcion("comoVaElRobot")
        + "console.log(JSON.stringify(comoVaElRobot(JSON.parse(process.argv[1]))));"
    )
    cv = {
        "hay_un_pc": True,
        "radicada": True,
        "numero_radicado": "",
        "corrida": {"id": 1, "estado": "TERMINADO", "ensayo": False},
        "libro": {"id": 9, "estado": "RADICADA", "radicado_numero": "HORUS-7"},
    }
    r = subprocess.run(
        [node, "-e", guion, json.dumps(cv)], capture_output=True, text=True, timeout=60
    )
    assert r.returncode == 0, r.stderr
    texto = json.loads(r.stdout)
    assert "HORUS-7" in texto and "sin GI" in texto and "Carpeta del GI" in texto


# ── En el navegador, contra el motor de prueba ──────────────────────────────


@pytest.fixture(scope="module")
def motor_con_canales(tmp_path_factory):
    yield from arrancar_el_motor_de_la_bandeja(tmp_path_factory, BANDEJA_CON_CANALES="1")


_GUION = r"""
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const BASE = process.argv[2];
const clave = fs.readFileSync(process.argv[3], 'utf8').trim();
const GI = process.argv[4];
const ids = JSON.parse(fs.readFileSync(path.join(path.dirname(process.argv[3]), 'canales.json'), 'utf8'));
const salida = { errores: [], pedidos: [] };
let n = 0;

(async () => {
  let nav;
  try { nav = await chromium.launch(); } catch (e) { console.log(JSON.stringify({ sin: 'chromium' })); return; }
  try {
    const r = await fetch(BASE + '/token', { method: 'POST', body: new URLSearchParams({ username: 'gestor@prueba.local', password: clave }) });
    const s = await r.json();
    const ctx = await nav.newContext({ viewport: { width: 1440, height: 900 } });
    const page = await ctx.newPage();
    page.on('pageerror', (e) => salida.errores.push(String(e.message)));
    page.on('dialog', (d) => d.accept());
    page.on('response', async (q) => {
      if (!q.url().includes('/radicar-con-el-robot')) return;
      let cuerpo = null;
      try { cuerpo = await q.json(); } catch (e) {}
      salida.pedidos.push({ estado: q.status(), pedido: JSON.parse(q.request().postData() || '{}'), respuesta: cuerpo });
    });
    await page.goto(BASE + '/?festivo=off');
    await page.evaluate(([t, nombre, rol]) => {
      localStorage.setItem('hus_token', t); localStorage.setItem('hus_user', nombre); localStorage.setItem('hus_rol', rol);
      localStorage.setItem('hus_onboarding_visto', '1');
      sessionStorage.removeItem('v2_entidad');
    }, [s.access_token, s.nombre, s.rol]);

    async function abrir(id) {
      await page.goto(BASE + '/?festivo=off&p=' + ++n + '#/bandeja?pestana=abiertas&glosa=' + id);
      await page.waitForSelector('#bj-ficha [data-accion="radicada"]', { timeout: 30000 });
      await page.click('#bj-ficha [data-accion="radicada"]');
      await page.waitForSelector('.v2-ventana .fx-form', { timeout: 10000 });
    }
    const leer = () => page.evaluate(() => {
      const f = document.querySelector('.v2-ventana .fx-form');
      const t = (sel) => { const x = f.querySelector(sel); return x ? x.textContent.replace(/\s+/g, ' ').trim() : null; };
      const err = f.querySelector('.v2-error[role="alert"]');
      return {
        pasos: Array.from(f.querySelectorAll('legend')).map((x) => x.textContent.trim()),
        botones: Array.from(f.querySelectorAll('[data-robot="ensayo"], [data-robot="radicar"]')).map((x) => x.textContent.trim()),
        estado: t('[data-robot="estado"]'),
        canal: t('.fx-canal'),
        numero: !!f.querySelector('input[name="numero"]'),
        a_mano: !!f.querySelector('details.fx-a-mano'),
        a_mano_abierto: (() => { const d = f.querySelector('details.fx-a-mano'); return d ? d.open : null; })(),
        con_el_cursor: (document.activeElement && document.activeElement.getAttribute('name')) || null,
        pista_del_numero: (() => { const d = f.querySelector('details.fx-a-mano .v2-tenue'); return d ? d.textContent : ''; })(),
        casillas: f.querySelectorAll('[data-para]').length,
        para: t('[data-correo="para"]'),
        falta: t('[data-robot="falta"] p'),
        marcar: !!f.querySelector('[data-robot="respondida"]'),
        radicar_apagado: (f.querySelector('[data-robot="radicar"]') || {}).disabled === true,
        dudosa: (() => { const d = f.querySelector('[data-robot="dudosa"]'); return d ? !d.hidden : null; })(),
        dudosa_botones: Array.from(f.querySelectorAll('[data-robot="si-quedo"], [data-robot="no-quedo"]')).map((x) => x.textContent.trim()),
        error: err && !err.classList.contains('oculto') ? err.textContent.trim() : null,
      };
    });

    // 1. FOMAG: el robot de Horus en la ventana.
    await abrir(ids.fomag);
    salida.fomag = await leer();
    await page.click('.v2-ventana [data-robot="radicar"]');
    salida.fomag_sin_gi = await leer();
    await page.fill('.v2-ventana input[name="gi"]', GI.toLowerCase());
    await Promise.all([
      page.waitForResponse((q) => q.url().includes('/radicar-con-el-robot'), { timeout: 20000 }),
      page.click('.v2-ventana [data-robot="radicar"]'),
    ]);
    await page.waitForTimeout(1000);
    salida.fomag_pedido = await leer();

    // 2. SEGUROS DEL ESTADO: portal sin robot.
    await abrir(ids.seguros);
    salida.seguros = await leer();

    // 3. PROTEGER: el robot de GENESIS (P-263).
    await abrir(ids.proteger);
    salida.proteger = await leer();

    // 4. CAPITAL SALUD: el correo con las direcciones de la ficha, cada una con su casilla.
    //    (Hasta el 30-11 era SANITAS, y hasta el 09-12 ASMET: ya tienen su plantilla,
    //    PN-92 y PN-98.)
    await abrir(ids.ficha);
    salida.ficha = await leer();
    await page.click('.v2-ventana [data-para]');
    salida.ficha_una_menos = await leer();
    // 4b. SANITAS: la plantilla del correo del 03-11, sin casillas, con el Excel arriba.
    await abrir(ids.sanitas);
    salida.sanitas = await leer();
    salida.sanitas.excel = await page.evaluate(() => {
      const v = document.querySelector('.v2-ventana');
      const campo = v && v.querySelector('input[name="archivo_entidad"]');
      const correo = v && v.querySelector('.fx-correo');
      return {
        campo: !!campo,
        antes_del_correo: !!(campo && correo && (campo.compareDocumentPosition(correo) & Node.DOCUMENT_POSITION_FOLLOWING)),
        adjunto: (v && v.querySelector('[data-correo="adjunto"]') || {}).textContent || null,
        dice_el_excel: !!(correo && correo.textContent.indexOf('900006037.xlsx') >= 0),
      };
    });

    // 5. FOMAG en BORRADOR (el ensayo del 27-11): falta marcarla respondida, y se
    //    hace en la misma ventana.
    await abrir(ids.fomag_borrador);
    salida.borrador = await leer();
    await Promise.all([
      page.waitForResponse((q) => q.url().includes('/transicionar'), { timeout: 20000 }).then((q) => { salida.transicion = q.status(); }),
      page.click('.v2-ventana [data-robot="respondida"]'),
    ]);
    await page.waitForTimeout(800);
    salida.borrador_marcada = await leer();

    // 6. G-63 (28-11-2026): la que el robot dejó dudosa se resuelve en la misma
    //    ventana. «No quedó»: vuelve a la cola.
    const libroDe = async (id) => {
      const q = await fetch(BASE + '/glosas/' + id + '/robot', { headers: { Authorization: 'Bearer ' + s.access_token } });
      return (await q.json()).como_va.libro;
    };
    await abrir(ids.dudosa_no);
    salida.dudosa = await leer();
    await Promise.all([
      page.waitForResponse((q) => q.url().includes('/verificar'), { timeout: 20000 }).then((q) => {
        salida.verificar_no = { estado: q.status(), pedido: JSON.parse(q.request().postData() || '{}') };
      }),
      page.click('.v2-ventana [data-robot="no-quedo"]'),
    ]);
    await page.waitForTimeout(1500);
    salida.dudosa_no = await leer();
    salida.libro_no = await libroDe(ids.dudosa_no);

    // 7. «Sí quedó», con el número que muestra el portal.
    await abrir(ids.dudosa_si);
    await page.fill('.v2-ventana input[name="radicado_dudosa"]', 'HORUS-77');
    await page.press('.v2-ventana input[name="radicado_dudosa"]', 'Enter');
    salida.enter_no_envia = await leer();
    await Promise.all([
      page.waitForResponse((q) => q.url().includes('/verificar'), { timeout: 20000 }).then((q) => {
        salida.verificar_si = { estado: q.status(), pedido: JSON.parse(q.request().postData() || '{}') };
      }),
      page.click('.v2-ventana [data-robot="si-quedo"]'),
    ]);
    await page.waitForTimeout(1500);
    salida.libro_si = await libroDe(ids.dudosa_si);

    // 8. 04-12-2026 (HUS0000568991). El robot del SIMED encontró la factura ya contestada
    //    y la dejó para una persona: el renglón de «a mano» nace abierto.
    await abrir(ids.simed_ya_contestada);
    salida.ya_contestada = await leer();
    // Con el GI escrito y sin evidencia, el cursor queda en el campo de adjuntar.
    await page.fill('.v2-ventana input[name="gi"]', GI);
    await page.click('.v2-ventana .fx-form [type="submit"]');
    await page.waitForTimeout(600);
    salida.ya_contestada_sin_evidencia = await leer();

    // 9. Una de FOMAG sin tocar: el renglón viene cerrado, y se abre solo cuando falta
    //    el número o la evidencia.
    await abrir(ids.fomag_sin_tocar);
    salida.sin_tocar = await leer();
    await page.click('.v2-ventana .fx-form [type="submit"]');
    await page.waitForTimeout(600);
    salida.sin_tocar_sin_numero = await leer();
    await abrir(ids.fomag_sin_tocar);
    await page.fill('.v2-ventana input[name="gi"]', GI);
    await page.click('.v2-ventana .fx-form [type="submit"]');
    await page.waitForTimeout(600);
    salida.sin_tocar_sin_evidencia = await leer();
  } catch (e) {
    salida.fallo = String((e && e.stack) || e);
  } finally {
    await nav.close().catch(() => {});
  }
  console.log(JSON.stringify(salida));
})();
"""


@pytest.fixture(scope="module")
@una_vez_por_corrida
def salida(motor_con_canales):
    return _guion_en_el_navegador(motor_con_canales, _GUION, "por_su_canal.js", GI)


def test_la_pagina_no_da_errores(salida):
    assert salida["errores"] == [], salida["errores"]


def test_fomag_trae_el_robot_de_horus(salida):
    f = salida["fomag"]
    assert f["pasos"] == ["1. El GI que le dio el gestor", "2. El robot de Horus (FOMAG)"]
    assert f["botones"] == ["🧪 Ensayo sin guardar", "🤖 Radicar en Horus (FOMAG)"]
    # Radicarla a mano sigue: plegado, con su número y su evidencia.
    assert f["a_mano"] and f["numero"]
    assert f["casillas"] == 0 and f["canal"] is None


def test_sin_gi_no_se_le_pide_al_robot(salida):
    assert "Escriba el GI" in (salida["fomag_sin_gi"]["error"] or "")
    assert all(p["pedido"].get("consecutivo") for p in salida["pedidos"])


def test_con_el_gi_se_le_pide_y_dice_como_va(salida):
    (p,) = salida["pedidos"]
    assert p["estado"] == 200, p
    assert p["pedido"] == {"consecutivo": GI, "ensayo": False}
    assert (
        p["respuesta"]["gi"] == GI and p["respuesta"]["como_va"]["corrida"]["estado"] == "PENDIENTE"
    )
    estado = salida["fomag_pedido"]["estado"]
    # En el motor de prueba no hay ningún PC con el agente: la ventana lo dice.
    assert estado.startswith("⏳ En cola") and "AGENTE_BOTS.cmd" in estado


def test_un_portal_sin_robot_dice_por_donde_se_radica(salida):
    s = salida["seguros"]
    assert s["canal"] and "todavía no tiene su robot" in s["canal"]
    assert s["numero"] and s["botones"] == [] and s["casillas"] == 0


def test_proteger_trae_el_robot_de_genesis(salida):
    """09-12-2026 (P-263, G-73): «Se construye, como el de Horus». Hasta ese día la
    ventana decía que se contestaba en GENESIS y pedía el pantallazo; ahora trae el robot,
    con su ensayo, y no el texto de «radíquela allí»."""
    p = salida["proteger"]
    assert p["botones"] == ["🧪 Ensayo sin guardar", "🤖 Radicar en GENESIS (PROTEGER)"]
    assert not p["canal"]


def test_la_respondida_no_dice_que_falte_nada(salida):
    f = salida["fomag"]
    assert f["falta"] is None and f["marcar"] is False and f["radicar_apagado"] is False


def test_en_borrador_dice_que_falta_y_se_marca_ahi_mismo(salida):
    """27-11-2026, el ensayo de la HUS0000580849: estaba en BORRADOR y el libro solo
    radica lo respondido. La ventana lo dice antes del clic y deja marcarla ahí."""
    b = salida["borrador"]
    assert "tiene que estar respondida" in (b["falta"] or "")
    assert b["marcar"] is True and b["radicar_apagado"] is True
    assert salida["transicion"] == 200
    m = salida["borrador_marcada"]
    assert m["falta"] is None and m["marcar"] is False and m["radicar_apagado"] is False
    assert m["error"] is None


def test_el_correo_de_la_ficha_trae_casillas_y_copia_solo_las_marcadas(salida):
    s = salida["ficha"]
    assert s["casillas"] == 3
    assert s["para"] == (
        "siscog@capitalsalud.gov.co; glosasyconciliaciones@capitalsalud.gov.co; "
        "analistaconciliacion9@capitalsalud.gov.co"
    )
    assert salida["ficha_una_menos"]["para"] == (
        "glosasyconciliaciones@capitalsalud.gov.co; analistaconciliacion9@capitalsalud.gov.co"
    )


def test_sanitas_va_con_su_plantilla_y_su_excel(salida):
    """PN-92 (30-11-2026): el correo del 03-11 (GI-33-5664-2026). Las tres direcciones,
    sin casillas porque un correo enviado las confirmó; el Excel se sube antes del
    correo, que lo lleva; y el PDF con el GI por nombre."""
    s = salida["sanitas"]
    assert s["casillas"] == 0
    assert s["para"] == (
        "glosas@colsanitas.com; glosascuentasmedicas@colsanitas.com; "
        "recepcionfecm@fe.epssanitas.com"
    )
    e = s["excel"]
    assert e["campo"] and e["antes_del_correo"] and e["dice_el_excel"]
    assert e["adjunto"] == "GI-__-____-2026.pdf"


def test_la_dudosa_se_resuelve_en_la_misma_ventana(salida):
    """G-63 (28-11-2026): la que el robot dejó dudosa trae «Sí quedó» y «No quedó» en la
    ventana de «Marcar radicada», sin ir a «Radicar respuestas»."""
    d = salida["dudosa"]
    assert d["dudosa"] is True
    assert d["dudosa_botones"] == ["✔ Sí quedó", "✖ No quedó"]
    assert "No se sabe si quedó" in (d["estado"] or "")
    assert "Lo que vio el robot: Se envió y no se pudo confirmar" in d["estado"]
    # La de FOMAG sin nada dudoso no lo trae.
    assert salida["fomag"]["dudosa"] is False


def test_no_quedo_la_devuelve_a_la_cola(salida):
    v = salida["verificar_no"]
    assert v["estado"] == 200 and v["pedido"] == {"quedo_radicada": False, "radicado_numero": ""}
    assert salida["libro_no"]["estado"] == "PENDIENTE"
    n = salida["dudosa_no"]
    assert n["dudosa"] is False and (n["estado"] or "").startswith("↩️ Verificado a mano: no quedó")


def test_si_quedo_la_deja_radicada_con_el_numero_del_portal(salida):
    # Enter en el número no envía la ventana entera.
    assert salida["enter_no_envia"]["dudosa"] is True
    v = salida["verificar_si"]
    assert v["estado"] == 200
    assert v["pedido"] == {"quedo_radicada": True, "radicado_numero": "HORUS-77"}
    libro = salida["libro_si"]
    assert libro["estado"] == "RADICADA" and libro["radicado_numero"] == "HORUS-77"


def test_la_dudosa_solo_se_pregunta_cuando_el_robot_ya_no_esta_en_el_portal():
    node = shutil.which("node")
    if not node:
        pytest.skip("no hay node en este equipo")
    guion = (
        _funcion("comoVaElRobot")
        + _funcion("textoDudosa")
        + _funcion("textoParaUnaPersona")
        + _funcion("quedoParaUnaPersona")
        + _funcion("esDudosa")
        + _funcion("elRobotTermino")
        + "var casos = JSON.parse(process.argv[1]);"
        "console.log(JSON.stringify(casos.map(function (c) { return [esDudosa(c), comoVaElRobot(c)]; })));"
    )
    libro = {"id": 9, "estado": "EN_PORTAL_SIN_CONFIRMAR", "ultimo_error": "Horus no confirmó"}
    casos = [
        # El robot oprimió guardar y espera el aviso: todavía no se pregunta.
        {"hay_un_pc": True, "corrida": {"id": 1, "estado": "RECLAMADO"}, "libro": libro},
        # El robot terminó y no supo: se pregunta.
        {"hay_un_pc": True, "corrida": {"id": 1, "estado": "TERMINADO"}, "libro": libro},
        # La dejó dudosa el robot de «Radicar respuestas» (sin corrida de la ventana).
        {"hay_un_pc": True, "libro": dict(libro, estado="VERIFICAR_MANUAL")},
        # Una persona dijo «No quedó»: volvió a la cola.
        {
            "hay_un_pc": True,
            "libro": dict(
                libro,
                estado="PENDIENTE",
                ultimo_error="Verificado a mano: no quedó radicada. Vuelve a la cola.",
            ),
        },
        {"hay_un_pc": True},
    ]
    r = subprocess.run(
        [node, "-e", guion, json.dumps(casos)], capture_output=True, text=True, timeout=60
    )
    assert r.returncode == 0, r.stderr
    guardando, termino, del_libro, a_la_cola, nada = json.loads(r.stdout)
    assert guardando[0] is False and "oprimió guardar" in guardando[1]
    assert termino[0] is True and "diga aquí abajo si quedó" in termino[1]
    assert del_libro[0] is True and "No se sabe si quedó" in del_libro[1]
    assert a_la_cola[0] is False and a_la_cola[1].startswith("↩️ Verificado a mano: no quedó")
    assert nada == [False, ""]


# ── 04-12-2026: el renglón «¿La radicó usted a mano en el portal?» ──────────────────
#
# Yesid, con la HUS0000568991 del Dispensario: «me salio asi pero no me sale para
# adjuntarle los archivos». El robot del SIMED había dicho «La factura no está pendiente
# (…) o radíquela a mano y deje aquí el número», el aviso rojo decía «Adjunte lo que se
# radicó», y los dos campos estaban dentro de un renglón cerrado.


def test_el_robot_la_dejo_para_una_persona_y_el_renglon_nace_abierto(salida):
    v = salida["ya_contestada"]
    assert v["a_mano_abierto"] is True
    assert "El robot no la radicó: La factura no está pendiente en el SIMED" in v["estado"]
    assert "aquí abajo, en «¿La radicó usted a mano en el portal?»" in v["estado"]
    assert "Si el portal no dio número, puede escribir el mismo GI." in v["pista_del_numero"]


def test_con_el_gi_y_sin_evidencia_el_cursor_queda_en_adjuntar(salida):
    v = salida["ya_contestada_sin_evidencia"]
    assert v["error"].startswith("Adjunte lo que se radicó")
    assert v["a_mano_abierto"] is True and v["con_el_cursor"] == "evidencia"


def test_sin_que_el_robot_haya_dicho_nada_el_renglon_viene_cerrado(salida):
    assert salida["sin_tocar"]["a_mano_abierto"] is False
    assert salida["sin_tocar"]["estado"] == ""


def test_al_faltar_el_numero_el_renglon_se_abre_solo(salida):
    v = salida["sin_tocar_sin_numero"]
    assert v["error"].startswith("Si la radicó usted a mano, escriba el número")
    assert v["a_mano_abierto"] is True and v["con_el_cursor"] == "numero"


def test_al_faltar_la_evidencia_el_renglon_se_abre_solo(salida):
    v = salida["sin_tocar_sin_evidencia"]
    assert v["error"].startswith("Adjunte lo que se radicó")
    assert v["a_mano_abierto"] is True and v["con_el_cursor"] == "evidencia"


def test_cuando_la_dejo_para_una_persona():
    """La regla sola: terminó el robot y el libro dice que la radica una persona."""
    node = shutil.which("node")
    if not node:
        pytest.skip("no hay node en este equipo")
    guion = (
        _funcion("comoVaElRobot")
        + _funcion("textoDudosa")
        + _funcion("textoParaUnaPersona")
        + _funcion("quedoParaUnaPersona")
        + _funcion("esDudosa")
        + _funcion("elRobotTermino")
        + "var casos = JSON.parse(process.argv[1]);"
        "console.log(JSON.stringify(casos.map(function (c) { return [quedoParaUnaPersona(c), comoVaElRobot(c)]; })));"
    )
    libro = {"id": 9, "estado": "HUMANO_REQUERIDO", "ultimo_error": "no está en pendientes"}
    casos = [
        # Al volver a abrir la ventana, sin corrida: se dice, y el renglón se abre.
        {"hay_un_pc": True, "libro": libro},
        # El robot terminó.
        {"hay_un_pc": True, "corrida": {"id": 1, "estado": "TERMINADO"}, "libro": libro},
        # Se volvió a mandar y el robot sigue en el portal: todavía no.
        {"hay_un_pc": True, "corrida": {"id": 2, "estado": "RECLAMADO"}, "libro": libro},
        {"hay_un_pc": True, "corrida": {"id": 2, "estado": "PENDIENTE"}, "libro": libro},
        # Dudosa, radicada o sin libro: no es este caso.
        {"hay_un_pc": True, "libro": dict(libro, estado="VERIFICAR_MANUAL")},
        {"hay_un_pc": True, "libro": dict(libro, estado="RADICADA")},
        {"hay_un_pc": True},
        None,
    ]
    r = subprocess.run(
        [node, "-e", guion, json.dumps(casos)], capture_output=True, text=True, timeout=60
    )
    assert r.returncode == 0, r.stderr
    sale = json.loads(r.stdout)
    assert [x[0] for x in sale] == [True, True, False, False, False, False, False, False]
    for abierta in sale[:2]:
        assert abierta[1].startswith("✋ El robot no la radicó: no está en pendientes")
    assert sale[6][1] == "" and sale[7][1] == ""


def test_el_aviso_rojo_abre_el_renglon_del_campo_que_falta():
    assert "function mostrarElCampo(campo)" in BANDEJA
    assert "mostrarElCampo(form.evidencia);" in BANDEJA
    assert "if (robot) mostrarElCampo(form.numero);" in BANDEJA
    assert "if (aMano && quedoParaUnaPersona(cv)) aMano.open = true;" in BANDEJA
