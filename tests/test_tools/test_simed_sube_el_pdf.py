"""El PDF en «Soportes» del SIMED: el robot espera cada paso del cargador.

17-12-2026, HUS0000583503 (trabajo #76). En la objeción #1 el robot puso el PDF en el
campo de archivos y, al segundo, oprimió «Iniciar subida». El botón no se dejó oprimir
en 5 segundos y el robot confirmó la objeción igual, quizá sin el PDF. El robot de las
notas (`cargar_soportes_simed.py`) sube bien en ese mismo cargador del SIMED (el de
jQuery) porque espera: que el cargador esté, que el archivo salga en su lista
(«template-upload») y que quede subido («template-download»).

Aquí el cargador se imita en un navegador de verdad, con lo que se sabe de él: la barra
«Agregar archivos… / Iniciar subida» (el botón sin letrero, del 09-11-2026), la lista de
lo que va a subir y la tabla de lo ya subido («Activo»).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import radicar_glosas_simed as rad  # noqa: E402

_CARGADOR = """
<div class="fileupload-buttonbar">
  <span class="btn btn-success fileinput-button">Agregar archivos...
    <input type="file" name="files[]" multiple></span>
  <button type="button" class="btn btn-primary start" title="Iniciar subida" disabled></button>
  <button type="reset" class="btn btn-warning cancel">Cancelar subida</button>
</div>"""

_PAGINA = """<html><body>
<ul>
  <li><a href="#" onclick="mostrar('info'); return false;">Información Glosa</a></li>
  <li><a href="#" onclick="mostrar('soportes'); return false;">Soportes</a></li>
</ul>
<div id="info">
  <textarea id="vDETALLE">{escrito}</textarea>
  <input id="vACEPTADO" value="{aceptado}">
  {campo_de_mas}
</div>
<div id="soportes" style="display:none">
  <table><tr><th>Nombre original</th><th>Estado</th></tr>{subidos}</table>
  {cargador}
  <table><tbody class="files"></tbody></table>
</div>
<script>
function mostrar(cual) {{
  document.getElementById('info').style.display = cual === 'info' ? '' : 'none';
  document.getElementById('soportes').style.display = cual === 'soportes' ? '' : 'none';
}}
function iniciar() {{
  const campo = document.querySelector('.fileupload-buttonbar input[type=file]');
  if (!campo) return;
  const empezar = document.querySelector('.fileupload-buttonbar .start');
  campo.addEventListener('change', () => {{
    for (const f of campo.files) {{
      const tr = document.createElement('tr');
      tr.className = 'template-upload';
      tr.innerHTML = '<td>' + f.name + '</td><td>' + (f.size / 1024).toFixed(2) + ' KB</td>'
        + ({rechaza} ? '<td>Error: tipo de archivo no permitido</td>' : '');
      document.querySelector('tbody.files').appendChild(tr);
    }}
    if (!{rechaza}) empezar.disabled = false;
  }});
  empezar.addEventListener('click', () => {{
    window.clics = (window.clics || 0) + 1;
    if ({no_sube}) return;
    setTimeout(() => {{
      for (const tr of document.querySelectorAll('tr.template-upload')) tr.className = 'template-download';
      empezar.disabled = true;
    }}, 300);
  }});
}}
{arranque}
</script>
</body></html>"""

#: Cómo arranca el cargador. «Tarde» es lo del trabajo #76: el primer archivo que le ponen
#: no le llega, porque el cargador todavía no escucha; el segundo, sí. Hasta el 18-12-2026
#: esto se imitaba con 1,2 s de demora, y la prueba dependía del reloj: en la máquina
#: cargada por la batería, el robot ponía el archivo después de esos 1,2 s, el cargador ya
#: escuchaba y la prueba fallaba (17-12 y 18-12, las dos veces en la misma prueba). Con el
#: cargador que despierta con el primer archivo, el caso es el mismo y no depende de la carga.
_ARRANCA_YA = "setTimeout(iniciar, 0);"
_ARRANCA_TARDE = (
    "document.querySelector('.fileupload-buttonbar input[type=file]')"
    ".addEventListener('change', () => setTimeout(iniciar, 0), {once: true});"
)


def _pagina(
    *,
    cargador: str = _CARGADOR,
    subidos: str = "",
    cargador_tarde: bool = False,
    rechaza: bool = False,
    no_sube: bool = False,
    campo_de_mas: str = "",
    escrito: str = "",
    aceptado: str = "0",
) -> str:
    return _PAGINA.format(
        cargador=cargador,
        subidos=subidos,
        arranque=_ARRANCA_TARDE if cargador_tarde else _ARRANCA_YA,
        rechaza="true" if rechaza else "false",
        no_sube="true" if no_sube else "false",
        campo_de_mas=campo_de_mas,
        escrito=escrito,
        aceptado=aceptado,
    )


@pytest.fixture
def pdf(tmp_path):
    ruta = tmp_path / "HUS0000583503.pdf"
    ruta.write_bytes(b"%PDF-1.4 radicable")
    return ruta


@pytest.fixture
def esperas_cortas(monkeypatch):
    monkeypatch.setattr(rad, "ESPERA_DEL_CARGADOR", 2)
    monkeypatch.setattr(rad, "ESPERA_DE_LA_COLA", 2)
    monkeypatch.setattr(rad, "ESPERA_DE_LA_SUBIDA", 3)


def _clase_de_la_fila(pagina) -> str:
    return pagina.locator("tbody.files tr").first.get_attribute("class") or ""


def test_sube_el_pdf_y_espera_verlo_subido(pagina_real, pdf):
    pagina_real.set_content(_pagina())
    assert rad.subir_el_pdf(pagina_real, pagina_real, pdf) == "subido"
    assert _clase_de_la_fila(pagina_real) == "template-download"
    assert pagina_real.evaluate("window.clics") == 1


def test_el_cargador_que_tarda_en_arrancar_recibe_el_pdf_otra_vez(
    pagina_real, pdf, esperas_cortas, caplog
):
    """El campo de archivos ya se ve, pero el cargador todavía no escucha: el primer
    archivo no entra a la lista. El robot lo vuelve a poner, en vez de oprimir un
    «Iniciar subida» apagado."""
    pagina_real.set_content(_pagina(cargador_tarde=True))
    caplog.set_level("INFO", logger="radicador")
    assert rad.subir_el_pdf(pagina_real, pagina_real, pdf) == "subido"
    assert "puse HUS0000583503.pdf otra vez" in caplog.text


def test_con_la_subida_de_antes_sale_el_mensaje_del_trabajo_76(pagina_real, pdf):
    """La imitación reproduce lo que pasó en el PC: con el cargador que tarda en
    arrancar, la subida de antes oprimía un «Iniciar subida» apagado y devolvía el
    mismo mensaje del trabajo #76 (y el robot confirmaba la objeción igual)."""
    import responder_glosas_simed as de_antes

    pagina_real.set_content(_pagina(cargador_tarde=True))
    motivo = de_antes.subir_soportes_modal(pagina_real, pagina_real, [pdf])
    assert motivo.startswith(
        "«Iniciar subida» no se dejó oprimir: Locator.click: Timeout 5000ms exceeded"
    )


def test_usa_el_campo_del_cargador_y_no_otro(pagina_real, pdf):
    """Otro campo de archivos, antes en la página, no llega a la lista del cargador."""
    pagina_real.set_content(_pagina(campo_de_mas="<input type='file' id='otro'>"))
    assert rad.subir_el_pdf(pagina_real, pagina_real, pdf) == "subido"
    assert pagina_real.evaluate("document.getElementById('otro').files.length") == 0


def test_si_ya_estaba_activo_no_lo_sube_otra_vez(pagina_real, pdf):
    pagina_real.set_content(_pagina(subidos="<tr><td>HUS0000583503.pdf</td><td>Activo</td></tr>"))
    assert rad.subir_el_pdf(pagina_real, pagina_real, pdf) == "ya estaba"
    assert pagina_real.locator("tbody.files tr").count() == 0


def test_el_ensayo_solo_lo_pone_en_la_lista(pagina_real, pdf):
    pagina_real.set_content(_pagina())
    assert rad.subir_el_pdf(pagina_real, pagina_real, pdf, solo_a_la_cola=True) == "en la cola"
    pagina_real.wait_for_timeout(600)
    assert _clase_de_la_fila(pagina_real) == "template-upload"
    assert pagina_real.evaluate("window.clics || 0") == 0


def test_si_el_simed_no_acepta_el_archivo_dice_lo_que_dijo(pagina_real, pdf, esperas_cortas):
    pagina_real.set_content(_pagina(rechaza=True))
    with pytest.raises(rad.NoSubioElPdf, match="no aceptó HUS0000583503.pdf: «.*NO PERMITIDO"):
        rad.subir_el_pdf(pagina_real, pagina_real, pdf)
    assert pagina_real.evaluate("window.clics || 0") == 0


def test_si_no_termina_de_subir_no_lo_da_por_subido(pagina_real, pdf, esperas_cortas):
    pagina_real.set_content(_pagina(no_sube=True))
    with pytest.raises(rad.NoSubioElPdf, match="no terminó de subir en 3 s"):
        rad.subir_el_pdf(pagina_real, pagina_real, pdf)


def test_sin_cargador_lo_dice(pagina_real, pdf, esperas_cortas):
    pagina_real.set_content(_pagina(cargador=""))
    with pytest.raises(rad.NoSubioElPdf, match="no apareció el cargador de archivos"):
        rad.subir_el_pdf(pagina_real, pagina_real, pdf)


def test_lee_lo_que_el_simed_tiene_guardado(pagina_real):
    pagina_real.set_content(_pagina(escrito="LA ESE HUS NO ACEPTA LA GLOSA", aceptado="5.000,00"))
    pagina_real.click("text=Soportes")  # que tenga que volver a «Información Glosa»
    assert rad.lo_que_tiene_el_simed(pagina_real, pagina_real) == (
        "LA ESE HUS NO ACEPTA LA GLOSA",
        5000,
    )
