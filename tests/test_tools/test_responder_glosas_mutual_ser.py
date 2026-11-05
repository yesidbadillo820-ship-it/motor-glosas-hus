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
<div id="m-sop" style="display:none"><p>SOPORTE - Cargar archivos</p>
  <input type="file" id="archivo"><button id="sop-ok">GUARDAR</button></div>
<div id="toast"></div>
<script>
const ITEMS = [{tec: "129A02", glosas: ["TA2901"]}, {tec: "FMQ0158", glosas: ["TA0201", "TA0601"]}];
const glosas = [];  // {codigo, valor, obs, soporte}
let editando = false, codigo = "", fila = null;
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
      const g = {codigo: cod, valor: null, obs: "", soporte: ""}; glosas.push(g);
      const d = document.createElement("tr");
      // Sin la celda del ÍTEM: 15 celdas, el código en la 10.ª.
      for (let k = 1; k < 16; k++) {
        const celda = td(k === 10 ? cod : "");
        if (k === 12) {
          if (editando) {
            const inp = document.createElement("input");
            inp.className = "MuiInputBase-inputAdornedEnd";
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
          ["Ver documentos", "Cargar soporte", "Limpiar soporte"].forEach((n, j) => {
            const s = document.createElement("span"); s.setAttribute("aria-label", n);
            const b = document.createElement("button"); b.setAttribute("aria-label", n); b.textContent = "·";
            if (j === 1) b.onclick = () => { fila = g; document.getElementById("m-sop").style.display = "block"; };
            s.append(b); celda.append(s);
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
document.getElementById("sop-ok").onclick = () => {
  const a = document.getElementById("archivo");
  fila.soporte = a.files.length ? a.files[0].name : ""; a.value = "";
  document.getElementById("m-sop").style.display = "none";
  document.getElementById("toast").textContent = "Carga de archivo exitosa"; revisar();
};
document.getElementById("codigo").onclick = () => { document.getElementById("menu").style.display = "block"; };
document.querySelectorAll("#menu li").forEach((li) => li.onclick = () => {
  codigo = li.textContent.split(" ")[0]; document.getElementById("menu").style.display = "none"; revisar();
});
function revisar() {
  const listas = glosas.length && glosas.every((g) => g.valor !== null && g.obs && g.soporte);
  document.getElementById("enviar").disabled = !(listas && codigo);
}
document.getElementById("enviar").onclick = () => { window.__enviado = JSON.stringify({codigo, glosas}); };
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
