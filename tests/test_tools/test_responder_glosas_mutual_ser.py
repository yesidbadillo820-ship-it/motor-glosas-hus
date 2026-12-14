"""El robot de Zona Ser (MUTUAL SER) también hace la respuesta inicial (05-11-2026).

Yesid, 05-11-2026: «toca responder a la pagina de ellos de forma masiva como se a
venido haciendo por comando pero hacerlo desde la pagina el motor de glosas». El
robot solo sabía la subsanación (SUBSANAR GLOSA → ENVIAR SUBSANACIÓN); las glosas
nuevas se responden en otra pantalla (RESPONDER GLOSA → ENVIAR RESPUESTA DE GLOSA,
con el CÓDIGO RESPUESTA DE GLOSA GENERAL), con la tabla de sus fotos del 05-11.

Se prueba:
- lo que no necesita navegador: las columnas por su encabezado, el corrimiento de
  una sub-fila, el MASIVO de DGH como Excel de entrada y el plan de cada factura;
- el robot de punta a punta en un navegador de verdad, contra una copia falsa de
  la pantalla de respuesta inicial: a cada glosa el texto de su código, valor 0, el
  soporte, el código RE9901 por el botón y el envío. Si en el equipo no hay
  Playwright con Chromium, se salta.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import openpyxl
import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import responder_glosas_mutual_ser as bot  # noqa: E402

# Los encabezados de la respuesta inicial, como salen en la pantalla del 05-11-2026.
ENCABEZADOS_RESPUESTA = [
    "ÍTEM",
    "CLASIFICACIÓN",
    "TECNOLOGÍA",
    "CONCEPTO",
    "CANTIDAD FACTURADA",
    "VALOR FACTURADO",
    "CANTIDAD GLOSADA",
    "VALOR GLOSADO",
    "VALOR GLOSA ACTUAL",
    "CONCEPTO DE GLOSA",
    "CÓDIGO DE GLOSA",
    "OBSERVACIONES DE GLOSA",
    "VALOR ACEPTADO IPS",
    "VALOR NO ACEPTADO",
    "OBSERVACIONES DE RESPUESTA",
    "SOPORTE DE RESPUESTA",
]


class TestLasColumnas:
    def test_la_respuesta_inicial_por_su_encabezado(self):
        m = bot.mapa_columnas(ENCABEZADOS_RESPUESTA, bot.ETAPA_RESPUESTA)
        assert m == {"codigo_glosa": 10, "valor": 12, "observacion": 14, "soporte": 15}

    def test_la_subsanacion_sigue_con_sus_indices_calibrados(self):
        m = bot.mapa_columnas(["ÍTEM", "CÓDIGO DE GLOSA"], bot.ETAPA_SUBSANACION)
        assert (m["valor"], m["observacion"], m["soporte"]) == (19, 21, 22)
        assert m["codigo_glosa"] == 1

    def test_sin_la_columna_no_se_adivina(self):
        with pytest.raises(ValueError, match="observacion"):
            bot.mapa_columnas(ENCABEZADOS_RESPUESTA[:14], bot.ETAPA_RESPUESTA)

    def test_la_subfila_sin_la_celda_del_item_va_corrida(self):
        alineada = ["", "129", "129A02", "x", "", "", "", "", "", "TARIFAS", "TA2901"]
        assert bot.desfase_de_la_fila(alineada, 10) == 0
        corrida = alineada[1:]  # sin la celda del ÍTEM
        assert bot.desfase_de_la_fila(corrida, 10) == -1
        assert bot.codigo_de_la_glosa(corrida, 10, -1) == "TA2901"
        assert bot.desfase_de_la_fila(["", "sin código"], 10) == 0
        assert bot.codigo_de_la_glosa(["", "sin código"], 10, 0) == ""


def _masivo(ruta: Path, filas: list[tuple]) -> Path:
    """Un MASIVO de DGH con lo que importa: «Observaciones» (vacía, la de la
    objeción) antes de «OBSERVACION» (la respuesta), como el de verdad."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "CRRPSEGUIMIENTORECEPCIONOBJECIO"
    ws.append(
        [
            "FacturaCartera.Factura",
            "Observaciones",
            "ListadoConceptos.ConceptoObjecion.Codigo",
            "ListadoConceptos.Oid",
            "ListadoConceptos.ServicioProductoFactura.Codigo",
            "ListadoConceptos.ValorObjecion",
            "FECHA DE CARGUE ",
            "CODIGO RESPUESTA ",
            "VALOR ACEPTADO",
            "OBSERVACION",
        ]
    )
    for factura, codigo, oid, valor, aceptado, texto in filas:
        ws.append([factura, None, codigo, oid, "890450", valor, None, "RE9901", aceptado, texto])
    wb.save(ruta)
    return ruta


class TestElMasivoDeDGH:
    def test_lee_el_texto_de_cada_codigo_y_no_la_columna_vacia(self, tmp_path):
        ruta = _masivo(
            tmp_path / "MASIVO MUTUAL SER 05112026.xlsx",
            [
                ("HUS0000555612", "TA2901", 1, 59933, 0, "TEXTO DE TARIFA DISTINTA"),
                ("HUS0000555612", "TA2901", 2, 1200, 0, "TEXTO DE TARIFA DISTINTA"),
                ("HUS0000555612", "TA0201", 3, 114900, 0, "TEXTO DE NO ESTÁ EN EL CONTRATO"),
                ("HUS0000569939", "TA2901", 4, 17249, 0, "TEXTO DE TARIFA DISTINTA"),
            ],
        )
        datos = bot.leer_excel_respuestas(ruta)
        assert set(datos) == {"HUS0000555612", "HUS0000569939"}
        f = datos["HUS0000555612"]
        assert len(f["items"]) == 3 and len(f["grupos"]) == 2
        assert f["textos_por_codigo"] == {
            "TA2901": "TEXTO DE TARIFA DISTINTA",
            "TA0201": "TEXTO DE NO ESTÁ EN EL CONTRATO",
        }
        assert f["conflictos"] == []
        assert f["items"][0]["cod_rta"] == "RE9901" and f["items"][0]["objetado"] == 59933

    def test_el_plan_de_cada_factura(self, tmp_path):
        ruta = _masivo(
            tmp_path / "m.xlsx",
            [
                ("HUS1", "TA2901", 1, 10, 0, "A"),
                ("HUS1", "TA0201", 2, 20, 0, "B"),
                ("HUS2", "TA2901", 3, 10, 0, "A"),
                ("HUS2", "TA2901", 4, 10, 0, "OTRO TEXTO PARA EL MISMO CÓDIGO"),
                ("HUS3", "TA2901", 5, 10, 5, "A"),
                ("HUS3", "TA0201", 6, 10, 5, "B"),
                ("HUS4", "TA2901", 7, 10, 0, "UNO SOLO"),
            ],
        )
        datos = bot.leer_excel_respuestas(ruta)
        valor, unico, textos, motivo = bot.plan_de_respuesta(datos["HUS1"])
        assert (valor, unico, motivo) == (0, "", "") and textos == {"TA2901": "A", "TA0201": "B"}
        assert "más de un texto" in bot.plan_de_respuesta(datos["HUS2"])[3]
        assert "valor aceptado 0" in bot.plan_de_respuesta(datos["HUS3"])[3]
        assert bot.plan_de_respuesta(datos["HUS4"])[:2] == (0, "UNO SOLO")

    def test_sin_plan_la_factura_no_se_toca(self, tmp_path):
        ruta = _masivo(
            tmp_path / "m.xlsx",
            [("HUS2", "TA2901", 3, 10, 0, "A"), ("HUS2", "TA2901", 4, 10, 0, "B")],
        )
        datos = bot.leer_excel_respuestas(ruta)["HUS2"]
        # page=None: si el robot intentara abrir el portal, esto reventaría.
        reg = bot.procesar_factura(None, "HUS2", datos, tmp_path / "evidencias")
        assert reg["estado"] == "ERROR" and "más de un texto" in reg["detalle"]


# ── El robot de punta a punta, contra una copia falsa de la pantalla ─────────
# La pantalla de la respuesta inicial con dos ítems: el primero con una glosa
# TA2901 y el segundo con dos (TA0201 y TA0601). Las sub-filas de glosa no traen la
# celda del ÍTEM (van corridas una celda), y solo tienen el campo del valor después
# de RESPONDER GLOSA, como en el portal.
_PORTAL = r"""<!doctype html><html><body>
<h3>Detalle de respuesta de glosa — Factura HUS555612</h3>
<button id="responder">RESPONDER GLOSA</button>
<button id="enviar" disabled>ENVIAR RESPUESTA DE GLOSA</button>
<table><thead><tr>%s</tr></thead><tbody id="cuerpo"></tbody></table>
<button id="codigo">CÓDIGO RESPUESTA DE GLOSA GENERAL</button>
<ul id="menu" role="listbox" style="display:none">
  <li role="option">RE9602 INJUSTIFICADA</li><li role="option">RE9901 SUBSANADA TOTAL</li>
</ul>
<div id="m-obs" style="display:none"><textarea></textarea><button id="obs-ok">ACEPTAR</button></div>
<div id="toast"></div>
<script>
const ITEMS = [{tec: "129A02", glosas: ["TA2901"]}, {tec: "FMQ0158", glosas: ["TA0201", "TA0601"]}];
const VALOR_GLOSADO = {TA2901: "$ 129.000", TA0201: "$ 31.000", TA0601: "$ 8.000"};
const glosas = [];  // {codigo, valor, obs, soporte}
let editando = false, codigo = "", fila = null;
window.__subidas = 0;          // cuántos PDF guardó el portal
window.__rechazar = false;     // el portal rechaza todo PDF
window.__ya_cargadas = [];     // códigos cuya glosa ya trae su PDF
window.__bloqueadas = [];      // códigos «por subsanar por nota de ajuste» (06-11-2026)
function aviso(t) {
  const d = document.getElementById("toast"); d.setAttribute("role", "alert"); d.textContent = t;
  setTimeout(() => { d.textContent = ""; }, 1500);
}
// La ventana del soporte como en el portal (volcados del 05-11-2026): no existe hasta
// que se pulsa la nube; EXAMINAR (un label con el input escondido) pasa a GUARDAR al
// elegir el archivo, y el portal tarda un momento en leerlo: si se GUARDA antes, no
// queda. Con el PDF, «ver» y «limpiar» se encienden.
function abrirSoporte(g, btns) {
  const m = document.createElement("div"); m.className = "MuiDialog-root"; m.setAttribute("role", "dialog");
  m.innerHTML = '<p>SOPORTE - Cargar archivos</p><label id="examinar">EXAMINAR<input type="file" hidden></label>';
  document.body.append(m);
  const inp = m.querySelector("input");
  inp.onchange = () => {
    const nombre = inp.files.length ? inp.files[0].name : "";
    let leido = false; setTimeout(() => { leido = true; }, 400);
    const guardar = document.createElement("button"); guardar.textContent = "GUARDAR";
    m.querySelector("#examinar").replaceWith(guardar);
    guardar.onclick = () => {
      m.remove();
      if (window.__rechazar || !leido) { aviso("Error al cargar el archivo"); return; }
      window.__subidas += 1; g.soporte = nombre;
      btns[0].disabled = false; btns[2].disabled = false;
      aviso("Carga de archivo exitosa"); revisar();
    };
  };
}
const cuerpo = document.getElementById("cuerpo");
function td(t) { const c = document.createElement("td"); c.textContent = t || ""; return c; }
ITEMS.forEach((it, i) => {
  const tr = document.createElement("tr");
  tr.append(td(String(i + 1)), td("129"));
  const c = document.createElement("td"); const mas = document.createElement("button");
  mas.textContent = "+"; c.append(mas, document.createTextNode(it.tec)); tr.append(c);
  for (let k = 3; k < 16; k++) tr.append(td(""));
  cuerpo.append(tr);
  mas.onclick = () => {
    let ancla = tr;
    it.glosas.forEach((cod) => {
      const g = {codigo: cod, valor: null, obs: "", soporte: "", bloqueada: window.__bloqueadas.includes(cod)};
      glosas.push(g);
      const d = document.createElement("tr");
      // Sin la celda del ÍTEM: 15 celdas, el código en la 10.ª.
      for (let k = 1; k < 16; k++) {
        // La tecnología y el valor glosado, para la revisión previa (06-11-2026).
        const celda = td(k === 10 ? cod : k === 2 ? it.tec : k === 7 ? VALOR_GLOSADO[cod] : "");
        if (k === 12) {
          if (editando) {
            const inp = document.createElement("input");
            inp.className = "MuiInputBase-inputAdornedEnd";
            // Como en el portal: la de autorización viene apagada y con su aviso.
            if (g.bloqueada) {
              inp.disabled = true;
              const aviso = document.createElement("span");
              aviso.setAttribute("aria-label", "Glosa por subsanar por nota de ajuste");
              aviso.textContent = "i"; celda.append(aviso);
            }
            inp.oninput = () => { g.valor = inp.value; revisar(); };
            celda.append(inp);
          } else { celda.textContent = "$ 0"; }
        }
        if (k === 14) {
          const b = document.createElement("button"); b.setAttribute("aria-label", "Observación");
          b.textContent = "📖"; b.onclick = () => { fila = g; document.getElementById("m-obs").style.display = "block"; };
          celda.append(b);
        }
        if (k === 15) {
          const btns = [];
          const previo = window.__ya_cargadas.includes(cod);
          if (previo) g.soporte = "previo.pdf";
          [0, 1, 2].forEach((j) => {
            const s = document.createElement("span"); s.setAttribute("aria-label", "");
            const b = document.createElement("button"); b.textContent = "·";
            if (j !== 1 && !previo) b.disabled = true;  // sin PDF: «ver» y «limpiar» apagados
            if (j === 1) b.onclick = () => abrirSoporte(g, btns);
            s.append(b); celda.append(s); btns.push(b);
          });
        }
        d.append(celda);
      }
      ancla.after(d); ancla = d;
    });
  };
});
document.getElementById("responder").onclick = () => { editando = true; };
document.getElementById("obs-ok").onclick = () => {
  const ta = document.querySelector("#m-obs textarea");
  fila.obs = ta.value; ta.value = ""; document.getElementById("m-obs").style.display = "none"; revisar();
};
// El código como en el portal (fotos de Yesid, 06-11-2026, HUS554729): el botón se
// vuelve una lista cerrada con el aviso «Sr. Prestador por favor seleccione una
// opción», y al abrirla muestra RE9602 y RE9901. Con Escape y la lista vacía vuelve a
// ser botón: no se sabe si el portal lo hace, y es el caso más duro para el robot.
window.__elige = "";   // la lista queda en este código, se elija el que se elija
function ponerBoton(sel) {
  const b = document.createElement("button"); b.id = "codigo";
  b.textContent = "CÓDIGO RESPUESTA DE GLOSA GENERAL"; b.onclick = ponerLista;
  document.getElementById("tip").remove(); sel.replaceWith(b);
}
function ponerLista() {
  const sel = document.createElement("div"); sel.id = "sel"; sel.className = "MuiSelect-select";
  sel.setAttribute("role", "button"); sel.setAttribute("aria-haspopup", "listbox"); sel.tabIndex = 0;
  sel.style.cssText = "display:inline-block;min-width:220px;min-height:22px";
  const tip = document.createElement("div"); tip.id = "tip"; tip.setAttribute("role", "tooltip");
  tip.textContent = "Sr. Prestador por favor seleccione una opción";
  document.getElementById("codigo").replaceWith(sel); sel.after(tip);
  sel.onclick = () => { document.getElementById("menu").style.display = "block"; };
}
document.getElementById("codigo").onclick = ponerLista;
document.addEventListener("keydown", (e) => {
  if (e.key !== "Escape") return;
  document.getElementById("menu").style.display = "none";
  const sel = document.getElementById("sel");
  if (sel && !codigo) ponerBoton(sel);
});
document.querySelectorAll("#menu li").forEach((li) => li.onclick = () => {
  const todas = [...document.querySelectorAll("#menu li")];
  const texto = (window.__elige ? todas.find((x) => x.textContent.startsWith(window.__elige)) : li).textContent;
  codigo = texto.split(" ")[0]; document.getElementById("menu").style.display = "none";
  document.getElementById("sel").textContent = texto; revisar();
});
function revisar() {
  const abiertas = glosas.filter((g) => !g.bloqueada);  // las apagadas no se exigen
  const listas = abiertas.length && abiertas.every((g) => g.valor !== null && g.obs && g.soporte);
  document.getElementById("enviar").disabled = !(listas && codigo);
}
// El cierre como en el portal (06-11-2026, HUS554729): pide confirmar con Sí o No y,
// al decir Sí, muestra «Respuesta de glosa enviada a mutualser».
window.__sin_aviso = false;    // el portal no confirma el envío
// 06-11-2026, HUS572027 (58 glosas): la ventana puede tardar en salir.
window.__demora_confirmacion = 0;
// 06-11-2026, HUS572027 (foto de Yesid): con glosas AU por subsanar, el portal pide la
// nota de ajuste antes de enviar.
window.__pide_nota = false;
window.__cancelado = false;
function preguntar() {
  const m = document.createElement("div"); m.setAttribute("role", "dialog");
  m.innerHTML = '<p>¿Está seguro que desea enviar la respuesta de glosa?</p><button id="si">Sí</button><button id="no">No</button>';
  document.body.append(m);
  m.querySelector("#no").onclick = () => m.remove();
  m.querySelector("#si").onclick = () => {
    m.remove();
    window.__enviado = JSON.stringify({codigo, glosas});
    document.getElementById("enviar").disabled = true;
    if (!window.__sin_aviso) aviso("Respuesta de glosa enviada a mutualser");
  };
}
document.getElementById("enviar").onclick = () => setTimeout(() => {
  if (!window.__pide_nota) return preguntar();
  const n = document.createElement("div"); n.setAttribute("role", "dialog");
  n.innerHTML = '<p>Recuerde cargar la nota de ajuste para completar el envío de respuesta a la EPS".</p>' +
    '<button>Cargar Nota de Ajuste</button><button id="sin-nota">Enviar sin Nota de Ajuste</button>' +
    '<button id="cancelar">Cancelar</button>';
  document.body.append(n);
  n.querySelector("#cancelar").onclick = () => { n.remove(); window.__cancelado = true; };
  n.querySelector("#sin-nota").onclick = () => { n.remove(); preguntar(); };
}, window.__demora_confirmacion);
</script></body></html>""" % "".join(f"<th>{h}</th>" for h in ENCABEZADOS_RESPUESTA)


@pytest.fixture
def pagina():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        pytest.skip("no hay playwright en este equipo")
    import os

    with sync_playwright() as p:
        try:
            navegador = p.chromium.launch()
        except Exception as e:  # noqa: BLE001
            # Un Playwright de otra versión que el Chromium del equipo: se usa el que
            # hay en PLAYWRIGHT_BROWSERS_PATH (el contenedor de la nube lo trae así).
            otro = Path(os.environ.get("PLAYWRIGHT_BROWSERS_PATH") or "/nada") / "chromium"
            if not otro.exists():
                pytest.skip(f"no hay Chromium para Playwright en este equipo ({str(e)[:80]})")
            navegador = p.chromium.launch(executable_path=str(otro))
        page = navegador.new_page()
        page.set_content(_PORTAL)
        yield page
        navegador.close()


TEXTOS = {
    "TA2901": "ESE HUS NO ACEPTA GLOSA TA2901 - TARIFA DISTINTA.",
    "TA0201": "ESE HUS NO ACEPTA GLOSA TA0201 - NO ESTÁ EN EL CONTRATO.",
    "TA0601": "ESE HUS NO ACEPTA GLOSA TA0601 - DISPOSITIVO.",
}


def test_responde_cada_glosa_con_el_texto_de_su_codigo_y_envia(pagina, tmp_path):
    pdf = tmp_path / "HUS0000555612.pdf"
    pdf.write_bytes(b"%PDF-1.4 tramite de objecion de prueba")
    etapa = bot.etapa_de_la_pantalla(pagina, timeout=5000)
    assert etapa is bot.ETAPA_RESPUESTA
    hechos, por_codigo = bot.responder_items(
        pagina, etapa, 0, "", TEXTOS, tmp_path / "evidencias", soporte=pdf
    )
    assert hechos == 3 and por_codigo == {"TA2901": 1, "TA0201": 1, "TA0601": 1}
    detalle = bot.finalizar_factura(
        pagina, "HUS0000555612", tmp_path / "evidencias", codigo="RE9901", etapa=etapa
    )
    assert detalle.startswith("enviada; código RE9901")
    # 06-11-2026: deja el pantallazo del aviso y el mismo pantallazo en PDF.
    assert "HUS0000555612_cierre.pdf" in detalle
    assert (tmp_path / "evidencias" / "HUS0000555612_cierre.png").is_file()
    pdf_cierre = (tmp_path / "evidencias" / "HUS0000555612_cierre.pdf").read_bytes()
    assert pdf_cierre.startswith(b"%PDF-1.4") and b"/DCTDecode" in pdf_cierre
    assert b"HUS0000555612 - respuesta de glosa enviada a MUTUAL SER" in pdf_cierre
    enviado = json.loads(pagina.evaluate("window.__enviado"))
    assert enviado["codigo"] == "RE9901"
    assert [(g["codigo"], g["valor"], g["obs"], g["soporte"]) for g in enviado["glosas"]] == [
        ("TA2901", "0", TEXTOS["TA2901"], pdf.name),
        ("TA0201", "0", TEXTOS["TA0201"], pdf.name),
        ("TA0601", "0", TEXTOS["TA0601"], pdf.name),
    ]


def test_si_falta_el_texto_de_un_codigo_no_lo_llena_con_otro(pagina, tmp_path):
    etapa = bot.etapa_de_la_pantalla(pagina, timeout=5000)
    sin_ta0601 = {k: v for k, v in TEXTOS.items() if k != "TA0601"}
    with pytest.raises(RuntimeError, match="TA0601"):
        bot.responder_items(pagina, etapa, 0, "", sin_ta0601, tmp_path / "evidencias")
    assert pagina.evaluate("window.__enviado") is None
    # La última glosa quedó sin observación: nada de la TA0201 se le puso.
    obs = pagina.evaluate("JSON.stringify(glosas.map(g => g.obs))")
    assert json.loads(obs)[2] == ""


# ── Lo que enseñó el primer piloto (05-11-2026, HUS554729) ──────────────────
_BOTON_QUE_TARDA = """<!doctype html><html><body>
<button id="r" disabled>RESPONDER GLOSA</button>
<script>setTimeout(() => { document.getElementById("r").disabled = false; }, %d);</script>
</body></html>"""


def test_espera_a_que_el_boton_se_encienda(pagina):
    """El portal pinta RESPONDER GLOSA apagado mientras carga la factura: el
    robot la daba por contestada sin esperar (11:16, HUS554729)."""
    pagina.set_content(_BOTON_QUE_TARDA % 1500)
    assert bot.etapa_de_la_pantalla(pagina, timeout=5000) is bot.ETAPA_RESPUESTA


def test_si_nunca_se_enciende_dice_como_estaba(pagina):
    pagina.set_content(_BOTON_QUE_TARDA % 600000)
    with pytest.raises(
        RuntimeError,
        match=r"RESPONDER GLOSA: apagado.*SUBSANAR GLOSA: no está|SUBSANAR GLOSA: no está.*RESPONDER GLOSA: apagado",
    ):
        bot.etapa_de_la_pantalla(pagina, timeout=5000, espera_habilitado=1000)


class TestLoQueSePoneEnElFormulario:
    def test_una_carpeta_donde_va_el_excel(self, tmp_path, capsys):
        with pytest.raises(SystemExit):
            bot.leer_excel_respuestas(tmp_path)
        assert "es una CARPETA" in capsys.readouterr().err

    def test_un_excel_que_no_existe(self, tmp_path, capsys):
        with pytest.raises(SystemExit):
            bot.leer_excel_respuestas(tmp_path / "MASIVO MUTUAL SER 05112026.xlsx")
        assert "no existe el archivo" in capsys.readouterr().err

    def test_el_libro_para_leer_no_es_para_el_robot(self, tmp_path, capsys):
        ruta = tmp_path / "RESPUESTAS MUTUAL SER 05112026 - PORTAL Y TEXTOS.xlsx"
        wb = openpyxl.Workbook()
        wb.active.title = "LEAME"
        wb.active.append(["RESPUESTAS MUTUAL SER — 05-11-2026"])
        wb.save(ruta)
        with pytest.raises(SystemExit):
            bot.leer_excel_respuestas(ruta)
        assert "PORTAL Y TEXTOS" in capsys.readouterr().err

    def test_el_reporte_en_una_carpeta_va_adentro(self, tmp_path):
        assert bot.ruta_del_reporte(tmp_path) == tmp_path / "reporte_mutualser.csv"
        assert bot.ruta_del_reporte(tmp_path / "r.csv") == tmp_path / "r.csv"

    def test_la_ultima_linea_dice_el_porque(self):
        lineas = bot.lineas_finales_de_error(
            [
                {"factura": "HUS1", "estado": "OK", "detalle": "enviada"},
                {"factura": "HUS2", "estado": "ERROR", "detalle": "no se habilitó"},
            ]
        )
        assert lineas == ["HUS2: no se habilitó"]


# ── Los PDF de soporte (05-11-2026, HUS554729, corrida #15) ─────────────────
# El robot puso ✓ en las 49 glosas y el portal no guardó ningún PDF: hacía clic en
# GUARDAR apenas aparecía y nunca miraba si el soporte quedó. La copia de la pantalla
# hace lo que el portal según los volcados de ese día: «ver» y «limpiar» apagados sin
# PDF, y el archivo tarda un momento en leerse antes de poder guardarlo.


def _pdf(tmp_path: Path) -> Path:
    pdf = tmp_path / "HUS0000555612.pdf"
    pdf.write_bytes(b"%PDF-1.4 tramite de objecion de prueba")
    return pdf


def test_con_la_pausa_el_portal_guarda_cada_pdf(pagina, tmp_path):
    etapa = bot.etapa_de_la_pantalla(pagina, timeout=5000)
    bot.responder_items(pagina, etapa, 0, "", TEXTOS, tmp_path / "ev", soporte=_pdf(tmp_path))
    assert pagina.evaluate("window.__subidas") == 3
    # La primera subida deja foto y HTML de cada paso, para calibrar sin pedir volcados.
    for paso in ("1_abierta", "2_elegido", "3_guardado"):
        assert (tmp_path / "ev" / f"dbg_soporte_{paso}.html").exists()


def test_sin_pausa_el_pdf_no_queda_y_ya_no_se_da_por_bueno(pagina, tmp_path, monkeypatch):
    """Lo de las 13:05: clic en GUARDAR apenas aparece. Antes ponía ✓; ahora se
    detiene en la primera glosa y dice lo que mostró el portal."""
    monkeypatch.setattr(bot, "PAUSA_ANTES_DE_GUARDAR_MS", 0)
    etapa = bot.etapa_de_la_pantalla(pagina, timeout=5000)
    with pytest.raises(
        RuntimeError, match=r"glosa 1.*no quedó cargado.*Error al cargar el archivo"
    ):
        bot.responder_items(pagina, etapa, 0, "", TEXTOS, tmp_path / "ev", soporte=_pdf(tmp_path))
    assert pagina.evaluate("window.__subidas") == 0
    # No siguió con las demás glosas: la segunda sigue sin texto.
    assert json.loads(pagina.evaluate("JSON.stringify(glosas.map(g => g.obs))"))[1] == ""


def test_si_el_portal_rechaza_el_pdf_se_detiene(pagina, tmp_path, monkeypatch):
    monkeypatch.setattr(bot, "PAUSA_ANTES_DE_GUARDAR_MS", 100)
    pagina.evaluate("window.__rechazar = true")
    etapa = bot.etapa_de_la_pantalla(pagina, timeout=5000)
    with pytest.raises(RuntimeError, match="2 intentos"):
        bot.responder_items(pagina, etapa, 0, "", TEXTOS, tmp_path / "ev", soporte=_pdf(tmp_path))


def test_no_vuelve_a_subir_el_pdf_que_ya_esta(pagina, tmp_path, caplog):
    """La glosa 1 de la HUS554729 ya tenía el PDF que subió Yesid a mano."""
    pagina.evaluate("window.__ya_cargadas = ['TA2901']")
    etapa = bot.etapa_de_la_pantalla(pagina, timeout=5000)
    with caplog.at_level("INFO", logger="responder_mutualser"):
        hechos, _ = bot.responder_items(
            pagina, etapa, 0, "", TEXTOS, tmp_path / "ev", soporte=_pdf(tmp_path)
        )
    assert hechos == 3 and pagina.evaluate("window.__subidas") == 2
    assert "2 subidos y comprobados en el portal; 1 ya lo tenían" in caplog.text


def test_el_piloto_abre_solo_lo_que_va_a_llenar(pagina, tmp_path):
    """El piloto del 05-11 abrió los 49 ítems (3½ minutos callado) para llenar uno."""
    etapa = bot.etapa_de_la_pantalla(pagina, timeout=5000)
    hechos, _ = bot.responder_items(pagina, etapa, 0, "", TEXTOS, tmp_path / "ev", max_items=1)
    assert hechos == 1
    assert pagina.evaluate("glosas.length") == 1  # el segundo ítem no se abrió


def test_sin_el_pdf_de_la_factura_no_se_toca(tmp_path):
    ruta = _masivo(tmp_path / "m.xlsx", [("HUS0000555612", "TA2901", 1, 10, 0, "A")])
    datos = bot.leer_excel_respuestas(ruta)["HUS0000555612"]
    vacia = tmp_path / "soportes"
    vacia.mkdir()
    # page=None: si el robot intentara abrir el portal, esto reventaría.
    reg = bot.procesar_factura(None, "HUS0000555612", datos, tmp_path / "ev", soportes_dir=vacia)
    assert reg["estado"] == "ERROR"
    assert "no está el PDF" in reg["detalle"] and "no se tocó" in reg["detalle"]


# ── Abrir la factura (05-11-2026, HUS555612, corrida #16) ───────────────────
# El robot buscaba la factura solo en la primera página de la lista del portal: la
# HUS555612 no estaba ahí, esperó 90 s y se cayó.
_GRILLA = """<!doctype html><html><body>
<p>Resumen de cuentas médicas glosadas</p>
<table><tbody id="t"></tbody></table>
<button aria-label="Ir a la página siguiente" id="sig">›</button>
<script>
const paginas = [["HUS554729", "HUS569939"], ["HUS555612"]];
let p = 0;
function pintar() {
  const t = document.getElementById("t"); t.innerHTML = "";
  paginas[p].forEach((f) => {
    const tr = document.createElement("tr"); const td = document.createElement("td");
    const a = document.createElement("a"); a.textContent = f; a.href = "#";
    a.onclick = () => {
      window.__abierta = f;
      document.body.innerHTML = '<h4>Detalle de respuesta de glosa</h4><p>Factura ' + f +
        '</p><button>RESPONDER GLOSA</button>';
      return false;
    };
    td.append(a); tr.append(td); t.append(tr);
  });
  document.getElementById("sig").disabled = p >= paginas.length - 1;
}
document.getElementById("sig").onclick = () => { p++; pintar(); };
pintar();
</script></body></html>"""


@pytest.fixture
def grilla_rapida(monkeypatch):
    monkeypatch.setattr(bot, "ESPERA_GRILLA_PRIMERA_S", 1.0)
    monkeypatch.setattr(bot, "ESPERA_GRILLA_OTRAS_S", 1.0)


def test_busca_la_factura_en_las_demas_paginas(pagina, grilla_rapida):
    pagina.set_content(_GRILLA)
    assert bot.buscar_en_la_grilla(pagina, "HUS555612") is True
    assert pagina.evaluate("window.__abierta") == "HUS555612"


def test_si_no_esta_en_ninguna_pagina_pide_abrirla_a_mano(pagina, grilla_rapida, monkeypatch):
    monkeypatch.setattr(bot, "PORTAL_MODULO", "http://127.0.0.1:9/no-recargar")
    pagina.set_content(_GRILLA)
    with pytest.raises(RuntimeError, match="Ábrala a mano"):
        bot._abrir_factura(pagina, "HUS0000000001")


def test_si_ya_esta_abierta_sigue_desde_ahi(pagina, monkeypatch):
    """La copia de la pantalla ya muestra «Factura HUS555612»: el robot no navega.
    Si intentara ir a la lista, esta dirección falsa lo haría fallar."""
    monkeypatch.setattr(bot, "PORTAL_MODULO", "http://127.0.0.1:9/no-navegar")
    assert bot.ya_esta_abierta(pagina, "HUS555612") is True
    assert bot.ya_esta_abierta(pagina, "HUS554729") is False
    assert bot._abrir_factura(pagina, "HUS0000555612") is bot.ETAPA_RESPUESTA


# ── Corrida #21 (14:50, HUS554729): la factura se veía en la lista y el robot no la
# encontró. `.first` puede ser una copia escondida; ahora se toma la visible.
def test_toma_la_factura_visible_aunque_haya_una_copia_escondida(pagina, grilla_rapida):
    pagina.set_content(
        _GRILLA.replace("<table>", '<span style="display:none">HUS554729</span><table>')
    )
    assert bot.buscar_en_la_grilla(pagina, "HUS554729") is True
    assert pagina.evaluate("window.__abierta") == "HUS554729"


def test_ya_abierta_no_se_engana_con_una_copia_escondida(pagina):
    escondida = '<p style="display:none">Factura HUS554729</p>'
    pagina.set_content(escondida + "<p>Factura HUS555612</p>")
    assert bot.ya_esta_abierta(pagina, "HUS555612") is True
    assert bot.ya_esta_abierta(pagina, "HUS554729") is False


def test_la_factura_se_pide_con_o_sin_los_ceros():
    """Corrida #17: se pidió HUS555612 (como la muestra el portal) y el Excel trae
    HUS0000555612; el robot dijo que no había ninguna."""
    import argparse

    por_factura = {"HUS0000555612": 1, "HUS0000554729": 2}
    pedir = argparse.Namespace(solo="hus555612 ", facturas=None, lista=None)
    assert list(bot._seleccionar_facturas(por_factura, pedir)) == ["HUS0000555612"]
    pedir = argparse.Namespace(solo=None, facturas="HUS554729, HUS0000555612", lista=None)
    assert set(bot._seleccionar_facturas(por_factura, pedir)) == set(por_factura)


# ── Corridas #22 a #24 (15:07 a 15:31, HUS554729): el robot recargaba la dirección
# de la lista y el portal le devolvía su página de error. Ya no recarga: busca en la
# lista que está a la vista o vuelve a ella con VOLVER.
_PAGINA_DE_ERROR = """<!doctype html><html><body background="fondo-con-la-frase.jpg">
<br><br><div style="width: 345px; height: 257px"><br> Si el problema persiste, comuniquese
con el area de&nbsp; soporte y suministre la siguiente información:<br><br>
<strong>&nbsp;Codigo de error: <br>&nbsp;004493249913 <br><br> URL: <br>
portalzonaser.mutualser.com/dashboard/applications/auditoria-de-cuentas-medicas/GESTION-RESPUESTAS-GLOSAS
<br><br> Codigo del Evento: <br> 20000051 </strong></div></body></html>"""

_OTRA_FACTURA = """<!doctype html><html><body>
<div id="detalle"><button id="volver">VOLVER</button>
  <h4>Detalle de respuesta de glosa</h4><p>Factura HUS554729</p></div>
<div id="lista" style="display:none"><p>Resumen de cuentas médicas glosadas</p>
  <a href="#" id="f">HUS555612</a></div>
<script>
document.getElementById("volver").onclick = () => {
  document.getElementById("detalle").style.display = "none";
  document.getElementById("lista").style.display = "block";
};
document.getElementById("f").onclick = () => {
  window.__abierta = "HUS555612";
  document.body.innerHTML = '<h4>Detalle de respuesta de glosa</h4><p>Factura HUS555612</p>' +
    '<button>RESPONDER GLOSA</button>';
  return false;
};
</script></body></html>"""


@pytest.fixture
def sin_recargar(monkeypatch):
    """Si el robot intentara recargar la lista, esta dirección falsa lo haría fallar."""
    monkeypatch.setattr(bot, "PORTAL_MODULO", "http://127.0.0.1:9/no-recargar")


def test_que_pantalla_es(pagina):
    assert bot.que_pantalla_es(pagina) == "detalle"
    pagina.set_content(_GRILLA)
    assert bot.que_pantalla_es(pagina) == "lista"
    pagina.set_content(_PAGINA_DE_ERROR)
    assert bot.que_pantalla_es(pagina) == "error"


def test_desde_la_lista_la_busca_sin_recargar(pagina, grilla_rapida, sin_recargar):
    pagina.set_content(_GRILLA)
    assert bot._abrir_factura(pagina, "HUS0000555612") is bot.ETAPA_RESPUESTA
    assert pagina.evaluate("window.__abierta") == "HUS555612"


def test_en_la_pagina_de_error_lo_dice_y_no_recarga(pagina, sin_recargar):
    pagina.set_content(_PAGINA_DE_ERROR)
    with pytest.raises(RuntimeError, match="página de error.*Entre por el menú"):
        bot._abrir_factura(pagina, "HUS0000554729")


def test_desde_otra_factura_vuelve_con_volver(pagina, grilla_rapida, sin_recargar):
    pagina.set_content(_OTRA_FACTURA)
    assert bot._abrir_factura(pagina, "HUS0000555612") is bot.ETAPA_RESPUESTA
    assert bot.ya_esta_abierta(pagina, "HUS555612") is True


# ── Corrida #37 (06-11-2026, 11:55, HUS569939): después de VOLVER, Zona Ser dejó la
# lista vacía («0–0 de 0») y el robot esperó 90 s sin encontrar la factura. Yesid la
# consultó a mano (sus fotos): el panel «Cuentas médicas glosadas» se abre con su
# título, se escribe la factura en «Factura» y CONSULTAR trae la fila y cierra el panel.
_LISTA_VACIA_CON_FILTRO = """<!doctype html><html><body>
<button id="panel">Cuentas médicas glosadas</button>
<div id="filtro" style="display:none">
  <label for="f1">Factura</label><input id="f1">
  <label for="f2">Número de recibo</label><input id="f2">
  <button>LIMPIAR</button><button id="consultar">CONSULTAR</button>
</div>
<p>Resumen de cuentas médicas glosadas</p>
<table><tbody id="t"></tbody></table><p>0–0 de 0</p>
<button aria-label="Ir a la página siguiente" disabled>›</button>
<script>
const EN_EL_PORTAL = ["HUS554729", "HUS569939", "HUS555612"];
window.__consultas = 0;
const filtro = document.getElementById("filtro");
document.getElementById("panel").onclick = () => {
  filtro.style.display = filtro.style.display === "none" ? "block" : "none";
};
document.getElementById("consultar").onclick = () => {
  window.__consultas += 1;
  const q = document.getElementById("f1").value.trim();
  setTimeout(() => {
    const t = document.getElementById("t"); t.innerHTML = "";
    EN_EL_PORTAL.filter((f) => f === q).forEach((f) => {
      const tr = document.createElement("tr"); const td = document.createElement("td");
      const a = document.createElement("a"); a.textContent = f; a.href = "#";
      a.onclick = () => {
        window.__abierta = f;
        document.body.innerHTML = '<h4>Detalle de respuesta de glosa</h4><p>Factura ' + f +
          '</p><button>RESPONDER GLOSA</button>';
        return false;
      };
      td.append(a); tr.append(td); t.append(tr);
    });
    filtro.style.display = "none";
  }, 300);
};
</script></body></html>"""


def test_con_la_lista_vacia_la_consulta_con_el_filtro_factura(pagina, grilla_rapida, sin_recargar):
    pagina.set_content(_LISTA_VACIA_CON_FILTRO)
    assert bot._abrir_factura(pagina, "HUS0000569939") is bot.ETAPA_RESPUESTA
    assert pagina.evaluate("window.__abierta") == "HUS569939"


def test_si_la_factura_se_ve_en_la_lista_no_consulta(pagina, grilla_rapida, sin_recargar):
    """Como en las corridas #35 y #36: la lista abierta por el menú ya la trae."""
    pagina.set_content(_LISTA_VACIA_CON_FILTRO)
    pagina.evaluate("""() => {
      const a = document.createElement("a"); a.textContent = "HUS569939"; a.href = "#";
      a.onclick = () => { window.__abierta = "HUS569939"; return false; };
      document.getElementById("t").append(a);
    }""")
    assert bot.buscar_en_la_grilla(pagina, "HUS569939") is True
    assert pagina.evaluate("window.__abierta") == "HUS569939"
    assert pagina.evaluate("window.__consultas") == 0


def test_si_ni_con_el_filtro_aparece_dice_que_se_consulto(pagina, grilla_rapida, sin_recargar):
    pagina.set_content(_LISTA_VACIA_CON_FILTRO)
    with pytest.raises(RuntimeError, match="ni consultándola con el filtro «Factura»"):
        bot._abrir_factura(pagina, "HUS0000000001")
    assert pagina.evaluate("window.__consultas") == 1


def test_fuera_de_la_lista_pide_entrar_por_el_menu_y_no_recarga(
    pagina, sin_recargar, monkeypatch, caplog
):
    """Corrida #26 (15:52): «Pantalla al empezar: otra» y el robot recargó la lista,
    que es lo que hace salir la página de error. Ahora se detiene y lo pide."""
    monkeypatch.setattr(bot, "ESPERA_PANTALLA_S", 0.5)
    pagina.set_content("<p>Inicio</p><p>Bienvenido a Zona Ser</p>")
    with caplog.at_level("INFO", logger="responder_mutualser"):
        with pytest.raises(RuntimeError, match="Entre por el menú"):
            bot._abrir_factura(pagina, "HUS0000554729")
    # El registro dice qué se veía, para no tener que pedir fotos.
    assert "se ve: «Inicio Bienvenido a Zona Ser»" in caplog.text


# ── Corridas #31 a #34 (17:05 a 17:22): el robot tomaba la primera pestaña del portal,
# que estaba en la página de error, y Yesid tenía la factura abierta en otra.
def test_elige_la_pestana_con_la_factura_y_no_la_de_error(pagina, monkeypatch):
    monkeypatch.setattr(bot, "PORTAL_BASE", "")  # todas las pestañas cuentan como del portal
    ctx = pagina.context.browser.new_context()
    error, lista, detalle = ctx.new_page(), ctx.new_page(), ctx.new_page()
    error.set_content(_PAGINA_DE_ERROR)
    lista.set_content(_GRILLA)
    detalle.set_content(_PORTAL)
    elegida, vistas = bot.elegir_pestana(ctx.pages)
    assert elegida is detalle and vistas == "3 (error, lista, detalle)"
    elegida, _ = bot.elegir_pestana([error, lista])
    assert elegida is lista
    elegida, vistas = bot.elegir_pestana([error])
    assert elegida is error and vistas == "1 (error)"
    ctx.close()


# ─── El cortafuegos de Zona Ser (06-11-2026) ──────────────────────────────────
# La página de error de Zona Ser («Codigo del Evento 20000051») la pone el
# cortafuegos FortiWeb de MUTUAL SER: en la documentación de Fortinet, el log
# 20000051 es «Known Bots Detection». Los «códigos de error» del 05-11 iban
# subiendo (004493249913 → 004494049850 → 004494091030 → 004494106144), como el
# contador de un cortafuegos. El robot ya no recarga la lista; además ahora no
# arranca con el Chromium oculto (que el cortafuegos reconoce como robot) y trae
# un lanzador que abre un solo Chrome limpio con el puerto del robot.

LANZADOR = RAIZ / "tools" / "ABRIR_CHROME_ZONASER.cmd"


def test_sin_el_chrome_del_auditor_el_robot_no_arranca(monkeypatch, caplog):
    monkeypatch.setattr(
        sys,
        "argv",
        ["responder_glosas_mutual_ser.py", "--excel", "x.xlsx", "--solo", "HUS0000554729"],
    )
    monkeypatch.setattr(
        bot, "_exigir_playwright", lambda: pytest.fail("no debía llegar a Playwright")
    )
    with caplog.at_level("ERROR"):
        assert bot.main() == 2
    assert "20000051" in caplog.text and "ABRIR_CHROME_ZONASER.cmd" in caplog.text


def test_el_mensaje_de_la_pagina_de_error_dice_que_es_el_cortafuegos():
    mensaje = bot._MENSAJE_PAGINA_DE_ERROR
    assert "20000051" in mensaje and "cortafuegos" in mensaje
    assert "ABRIR_CHROME_ZONASER.cmd" in mensaje, "dice cómo salir del bloqueo"
    assert "recargar no sirve" in mensaje


def test_el_lanzador_abre_un_solo_chrome_limpio_con_el_puerto_del_robot():
    texto = LANZADOR.read_bytes().decode("utf-8")
    assert "\r\n" in texto and "\n" not in texto.replace("\r\n", ""), "finales de línea de Windows"
    assert "taskkill /IM chrome.exe" in texto, "cierra los Chrome viejos (uno guardaba el puerto)"
    assert texto.index("pause >nul") < texto.index("taskkill"), "avisa antes de cerrar Chrome"
    assert "--remote-debugging-port=9222" in texto
    assert 'set "PERFIL=D:\\USUARIO CARTERA\\Documents\\ZONASER CHROME"' in texto, "perfil en D:"
    assert f'set "PORTAL={bot.PORTAL_LOGIN}"' in texto, "abre la entrada, no la lista"
    assert "127.0.0.1:9222/json/version" in texto, "comprueba que el robot ve ese Chrome"
    assert "temp-notas" not in texto


def test_la_pagina_pide_el_chrome_del_auditor():
    sys.path.insert(0, str(RAIZ))
    from app.services import bots_hus

    robot = next(b for b in bots_hus.CATALOGO_BOTS if b.id == "mutual-responder")
    cdp = next(c for c in robot.campos if c.nombre == "cdp")
    assert cdp.obligatorio and cdp.sugerido == "http://127.0.0.1:9222"
    assert "ABRIR_CHROME_ZONASER.cmd" in cdp.ayuda


# ─── El robot cierra solo y deja la evidencia en PDF (06-11-2026) ────────────
# Yesid, al ver la HUS554729 enviada a mano: «la idea es que "Lo que hizo usted" es lo
# que tu hagas completo y saques el pantallazo y luego lo conviertas en pdf».


def test_si_el_portal_no_confirma_el_envio_no_se_da_por_enviada(pagina, tmp_path, monkeypatch):
    monkeypatch.setattr(bot, "ESPERA_AVISO_S", 1.5)
    pdf = tmp_path / "HUS0000555612.pdf"
    pdf.write_bytes(b"%PDF-1.4 tramite de objecion de prueba")
    etapa = bot.etapa_de_la_pantalla(pagina, timeout=5000)
    bot.responder_items(pagina, etapa, 0, "", TEXTOS, tmp_path / "evidencias", soporte=pdf)
    pagina.evaluate("window.__sin_aviso = true")
    with pytest.raises(RuntimeError, match="no se da por enviada"):
        bot.finalizar_factura(
            pagina, "HUS0000555612", tmp_path / "evidencias", codigo="RE9901", etapa=etapa
        )
    assert (tmp_path / "evidencias" / "HUS0000555612_sin_confirmacion.png").is_file()
    assert not (tmp_path / "evidencias" / "HUS0000555612_cierre.pdf").exists()


def test_el_codigo_se_elige_como_en_el_portal_boton_y_lista(pagina, tmp_path, caplog):
    """06-11-2026, corrida #36: Yesid pidió que el robot siga los pasos de sus fotos.
    En el portal el botón se vuelve una lista cerrada, y hay que abrirla para ver
    RE9901. Antes el robot pulsaba Escape antes de abrirla."""
    pdf = tmp_path / "HUS0000555612.pdf"
    pdf.write_bytes(b"%PDF-1.4 tramite de objecion de prueba")
    etapa = bot.etapa_de_la_pantalla(pagina, timeout=5000)
    bot.responder_items(pagina, etapa, 0, "", TEXTOS, tmp_path / "evidencias", soporte=pdf)
    with caplog.at_level("INFO", logger="responder_mutualser"):
        bot.finalizar_factura(
            pagina, "HUS0000555612", tmp_path / "evidencias", codigo="RE9901", etapa=etapa
        )
    assert "Código de respuesta elegido con el botón: RE9901" in caplog.text
    assert json.loads(pagina.evaluate("window.__enviado"))["codigo"] == "RE9901"


def test_si_la_lista_queda_en_otro_codigo_no_envia(pagina, tmp_path):
    pdf = tmp_path / "HUS0000555612.pdf"
    pdf.write_bytes(b"%PDF-1.4 tramite de objecion de prueba")
    etapa = bot.etapa_de_la_pantalla(pagina, timeout=5000)
    bot.responder_items(pagina, etapa, 0, "", TEXTOS, tmp_path / "evidencias", soporte=pdf)
    pagina.evaluate("window.__elige = 'RE9602'")
    with pytest.raises(RuntimeError, match="NO en 'RE9901'"):
        bot.finalizar_factura(
            pagina, "HUS0000555612", tmp_path / "evidencias", codigo="RE9901", etapa=etapa
        )
    assert pagina.evaluate("window.__enviado") is None


class _RelojConPausa:
    """El reloj del robot (time.time) con un adelanto: así se prueba en un instante que
    el PC se quedó quieto unos segundos. Lo demás del módulo time sigue igual."""

    def __init__(self) -> None:
        self.adelanto = 0.0

    def __getattr__(self, nombre: str):
        return getattr(time, nombre)

    def time(self) -> float:
        return time.time() + self.adelanto


def test_una_pausa_del_pc_no_le_hace_soltar_el_codigo(pagina, tmp_path, monkeypatch, caplog):
    """14-12-2026: la prueba de arriba que no confirma el envío falló una vez en la
    verificación completa (4 tandas de pruebas a la vez), con «no pude seleccionar el
    código 'RE9901'», y sola pasaba siempre. El robot se daba 6 s contados con el reloj
    para que saliera la opción. Si el PC se quedaba quieto en ese rato, los segundos se
    iban sin que el robot mirara: abría la lista ya tarde, se le acababa el plazo con la
    opción a la vista, pulsaba Escape y la lista volvía a ser botón. Aquí el PC se queda
    quieto 7 s entre el clic en el botón y la primera mirada."""
    pdf = tmp_path / "HUS0000555612.pdf"
    pdf.write_bytes(b"%PDF-1.4 tramite de objecion de prueba")
    etapa = bot.etapa_de_la_pantalla(pagina, timeout=5000)
    bot.responder_items(pagina, etapa, 0, "", TEXTOS, tmp_path / "evidencias", soporte=pdf)
    reloj = _RelojConPausa()
    monkeypatch.setattr(bot, "time", reloj)
    mirar = bot._opcion_del_codigo

    def mirar_tras_una_pausa(page, rx):
        if not reloj.adelanto:
            reloj.adelanto = 7.0  # la primera mirada llega 7 s después del clic
        return mirar(page, rx)

    monkeypatch.setattr(bot, "_opcion_del_codigo", mirar_tras_una_pausa)
    with caplog.at_level("INFO", logger="responder_mutualser"):
        bot.finalizar_factura(
            pagina, "HUS0000555612", tmp_path / "evidencias", codigo="RE9901", etapa=etapa
        )
    assert reloj.adelanto == 7.0  # la pausa sí ocurrió
    assert "Código de respuesta elegido con el botón: RE9901" in caplog.text
    assert json.loads(pagina.evaluate("window.__enviado"))["codigo"] == "RE9901"


# ── 06-11-2026, corrida en consola de las HUS572027, 572544 y 572525: el robot se
# quedó en la primera glosa de las tres. Eran de autorización y el portal las trae
# con la casilla del valor apagada y «Glosa por subsanar por nota de ajuste» (volcado
# de Yesid). Las de tarifa sí se llenan.
def test_salta_las_glosas_que_el_portal_no_deja_llenar_y_envia_las_demas(pagina, tmp_path, caplog):
    pdf = tmp_path / "HUS0000555612.pdf"
    pdf.write_bytes(b"%PDF-1.4 tramite de objecion de prueba")
    pagina.evaluate("window.__bloqueadas = ['TA0201']")
    etapa = bot.etapa_de_la_pantalla(pagina, timeout=5000)
    with caplog.at_level("INFO", logger="responder_mutualser"):
        hechos, por_codigo = bot.responder_items(
            pagina,
            etapa,
            0,
            "",
            {"TA2901": TEXTOS["TA2901"], "TA0601": TEXTOS["TA0601"]},
            tmp_path / "evidencias",
            soporte=pdf,
        )
    assert hechos == 2 and por_codigo == {"TA2901": 1, "TA0601": 1}
    assert (
        "TA0201: el portal no la deja llenar (Glosa por subsanar por nota de ajuste)" in caplog.text
    )
    bot.finalizar_factura(
        pagina, "HUS0000555612", tmp_path / "evidencias", codigo="RE9901", etapa=etapa
    )
    enviado = json.loads(pagina.evaluate("window.__enviado"))
    assert [(g["codigo"], g["valor"]) for g in enviado["glosas"]] == [
        ("TA2901", "0"),
        ("TA0201", None),
        ("TA0601", "0"),
    ], "la apagada se deja quieta"


def test_si_ninguna_se_deja_llenar_lo_dice_y_no_envia(pagina, tmp_path):
    pagina.evaluate("window.__bloqueadas = ['TA2901', 'TA0201', 'TA0601']")
    etapa = bot.etapa_de_la_pantalla(pagina, timeout=5000)
    with pytest.raises(RuntimeError, match="no deja llenar ninguna glosa"):
        bot.responder_items(pagina, etapa, 0, "", TEXTOS, tmp_path / "evidencias")
    assert pagina.evaluate("window.__enviado") is None


def test_espera_la_ventana_de_confirmacion_aunque_tarde(pagina, tmp_path):
    """06-11-2026, HUS572027 (58 glosas): el robot buscaba la ventana «¿Está seguro…?»
    una sola vez, a los 1,5 s; salió después, nadie le dio Sí y no se envió."""
    pdf = tmp_path / "HUS0000555612.pdf"
    pdf.write_bytes(b"%PDF-1.4 tramite de objecion de prueba")
    etapa = bot.etapa_de_la_pantalla(pagina, timeout=5000)
    bot.responder_items(pagina, etapa, 0, "", TEXTOS, tmp_path / "evidencias", soporte=pdf)
    pagina.evaluate("window.__demora_confirmacion = 3000")
    detalle = bot.finalizar_factura(
        pagina, "HUS0000555612", tmp_path / "evidencias", codigo="RE9901", etapa=etapa
    )
    assert detalle.startswith("enviada; código RE9901")
    assert json.loads(pagina.evaluate("window.__enviado"))["codigo"] == "RE9901"


def _lista_para_enviar(pagina, tmp_path):
    pdf = tmp_path / "HUS0000555612.pdf"
    pdf.write_bytes(b"%PDF-1.4 tramite de objecion de prueba")
    etapa = bot.etapa_de_la_pantalla(pagina, timeout=5000)
    bot.responder_items(pagina, etapa, 0, "", TEXTOS, tmp_path / "evidencias", soporte=pdf)
    return etapa


def test_si_el_portal_pide_la_nota_de_ajuste_no_envia_sin_autorizacion(pagina, tmp_path):
    """06-11-2026, HUS572027 (foto de Yesid, 14:48): «Recuerde cargar la nota de ajuste…».
    Escoger es de Yesid. Sin su autorización, el robot cancela la ventana y no envía."""
    etapa = _lista_para_enviar(pagina, tmp_path)
    pagina.evaluate("window.__pide_nota = true")
    with pytest.raises(RuntimeError, match="pide la nota de ajuste.*NO se envió"):
        bot.finalizar_factura(
            pagina, "HUS0000555612", tmp_path / "evidencias", codigo="RE9901", etapa=etapa
        )
    assert pagina.evaluate("window.__enviado") is None
    assert pagina.evaluate("window.__cancelado") is True, "la ventana se cancela"
    assert (tmp_path / "evidencias" / "HUS0000555612_pide_nota_de_ajuste.png").is_file()


def test_con_su_autorizacion_envia_sin_la_nota_de_ajuste(pagina, tmp_path, caplog):
    etapa = _lista_para_enviar(pagina, tmp_path)
    pagina.evaluate("window.__pide_nota = true")
    with caplog.at_level("INFO", logger="responder_mutualser"):
        detalle = bot.finalizar_factura(
            pagina,
            "HUS0000555612",
            tmp_path / "evidencias",
            codigo="RE9901",
            etapa=etapa,
            sin_nota_de_ajuste=True,
        )
    assert detalle.startswith("enviada; código RE9901")
    assert "«Enviar sin Nota de Ajuste», autorizado con --sin-nota-de-ajuste" in caplog.text
    assert pagina.evaluate("window.__cancelado") is False


def test_la_pagina_ofrece_enviar_sin_la_nota_de_ajuste():
    sys.path.insert(0, str(RAIZ))
    from app.services import bots_hus

    bot_mutual = next(b for b in bots_hus.CATALOGO_BOTS if b.id == "mutual-responder")
    campo = next(c for c in bot_mutual.campos if c.nombre == "sin_nota_de_ajuste")
    assert campo.bandera == "--sin-nota-de-ajuste" and campo.tipo == "casilla"
    assert "decisión de Yesid" in campo.ayuda


# 06-11-2026. Yesid: «La decisión "Enviar sin Nota de Ajuste" debe quedar registrada
# por factura, con usuario, fecha y hora. No debe heredarse automáticamente a otras
# facturas». Con la casilla, una sola factura por trabajo: el trabajo de la página
# guarda quién lo pidió, cuándo y para cuál.


def test_la_tarjeta_no_deja_enviar_sin_nota_a_varias_facturas():
    sys.path.insert(0, str(RAIZ))
    from app.services import bots_hus

    bot_mutual = next(b for b in bots_hus.CATALOGO_BOTS if b.id == "mutual-responder")
    base = {
        "excel": "D:\\x.xlsx",
        "cdp": "http://127.0.0.1:9222",
        "finalizar": True,
        "sin_nota_de_ajuste": True,
    }
    with pytest.raises(bots_hus.ParametrosInvalidos) as e:
        bots_hus.armar_argumentos(bot_mutual, {**base, "facturas": "HUS0000572544,HUS0000572525"})
    assert "Una sola factura" in str(e.value) and "por factura" in str(e.value)
    with pytest.raises(bots_hus.ParametrosInvalidos):
        bots_hus.armar_argumentos(bot_mutual, {**base, "todas": True})
    argumentos = bots_hus.armar_argumentos(bot_mutual, {**base, "solo": "HUS0000572544"})
    assert "--sin-nota-de-ajuste" in argumentos and "HUS0000572544" in argumentos
    # Sin la casilla, varias facturas siguen permitidas (llenar o revisar).
    sin = dict(base, sin_nota_de_ajuste=False, facturas="HUS0000572544,HUS0000572525")
    assert "--sin-nota-de-ajuste" not in bots_hus.armar_argumentos(bot_mutual, sin)


def test_el_robot_no_hereda_el_sin_nota_a_otras_facturas(monkeypatch, caplog):
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "responder_glosas_mutual_ser.py",
            "--excel",
            "x.xlsx",
            "--facturas",
            "HUS0000572544,HUS0000572525",
            "--cdp",
            "http://127.0.0.1:9222",
            "--finalizar",
            "--sin-nota-de-ajuste",
        ],
    )
    monkeypatch.setattr(
        bot, "_exigir_playwright", lambda: pytest.fail("no debía llegar a Playwright")
    )
    with caplog.at_level("ERROR"):
        assert bot.main() == 2
    assert "factura por factura" in caplog.text and "--solo" in caplog.text


def test_la_revision_previa_lee_sin_llenar_y_compara_con_dgh(pagina, tmp_path):
    """06-11-2026: antes de llenar, saber qué glosas bloquea el portal, cuáles no tienen
    texto y si DGH y el portal cuadran. La HUS572027 perdió 6 minutos para enterarse."""
    pagina.evaluate("window.__bloqueadas = ['TA0201']")
    excel = tmp_path / "masivo.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(
        [
            "FACTURA",
            "CODIGO GLOSA",
            "CODIGO RESPUESTA",
            "VALOR ACEPTADO",
            "VALOR OBJETADO",
            "DETALLE RESPUESTA",
        ]
    )
    ws.append(["HUS0000555612", "TA2901", "RE9901", 0, 129000, TEXTOS["TA2901"]])
    ws.append(["HUS0000555612", "TA0201", "RE9901", 0, 31000, TEXTOS["TA0201"]])
    wb.save(excel)
    datos = bot.leer_excel_respuestas(excel)["HUS0000555612"]
    r = bot.revisar_factura(pagina, "HUS0000555612", datos, tmp_path / "ev")
    assert r["estado"] == "REVISADA"
    assert [
        (f["codigo"], f["tecnologia"], f["valor_glosado"], f["estado"], f["texto_en_excel"])
        for f in r["filas"]
    ] == [
        ("TA2901", "129A02", 129000, "se puede llenar", "sí"),
        ("TA0201", "FMQ0158", 31000, "bloqueada", "sí"),
        ("TA0601", "FMQ0158", 8000, "se puede llenar", "no"),
    ]
    assert "bloqueadas 1 (TA0201 1)" in r["detalle"]
    assert "aviso del portal: Glosa por subsanar por nota de ajuste" in r["detalle"]
    assert "códigos sin texto en el Excel: TA0601" in r["detalle"]
    assert "DGH contra el portal: TA0601: DGH 0 ($0) · portal 1 ($8.000)" in r["detalle"]
    # Solo leyó: ninguna casilla quedó llena y no se envió nada.
    assert pagina.evaluate(
        "[...document.querySelectorAll('input.MuiInputBase-inputAdornedEnd')].every((i) => !i.value)"
    )
    assert pagina.evaluate("window.__enviado") is None


def test_el_pdf_de_la_evidencia_lleva_el_pantallazo_y_su_pie(pagina, tmp_path):
    jpg = pagina.screenshot(type="jpeg", quality=80)
    ancho, alto, colores = bot._medidas_jpg(jpg)
    assert (ancho, alto, colores) == (1280, 720, 3)
    salida = bot.jpg_a_pdf(jpg, tmp_path / "x.pdf", pie="HUS1 - código RE9901 (prueba)")
    datos = salida.read_bytes()
    assert datos.startswith(b"%PDF-1.4") and datos.rstrip().endswith(b"%%EOF")
    assert b"/Width 1280 /Height 720" in datos and jpg in datos
    assert "HUS1 - código RE9901 \\(prueba\\)".encode("cp1252") in datos, (
        "pie con tilde y paréntesis"
    )
    # La tabla xref apunta a cada objeto.
    xref = int(datos.rsplit(b"startxref", 1)[1].split()[0])
    entradas = datos[xref:].split(b"\n")[3:9]
    for n, linea in enumerate(entradas, 1):
        assert datos[int(linea[:10]) :].startswith(f"{n} 0 obj".encode()), n


def test_la_evidencia_queda_en_d_y_no_dentro_del_repositorio(tmp_path):
    carpeta = bot.carpeta_de_evidencias(tmp_path)
    assert carpeta.parent.parent == tmp_path and carpeta.name == "EVIDENCIA"
    assert carpeta.parent.name.startswith("MUTUAL SER ")
    assert bot.carpeta_de_evidencias(tmp_path / "no_existe") == Path("EVIDENCIA_MUTUALSER")
