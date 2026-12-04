"""«Marcar radicada» arma el archivo de la entidad con lo contestado en la Bandeja.

PN-90, SALUD TOTAL. Yesid, 30-11-2026: «con salud total tenemos algo se reponde por la
plataforma de filezilla y se sube el archivo que sale despues de analizarlo con el boton
salud total del motor pero la idea es que todo quede y que lo puedan hacer desde la
bandeja».

PN-91, SANITAS. El mismo día: «este mismo sistema se podria implementar con sanitas que
es por correo y toca reponder el excel que ellos envian».

En la ventana de «Marcar radicada» de una glosa de SALUD TOTAL (`canal.salud_total`) o
de SANITAS (`canal.sanitas`) aparece la sección del archivo: se sube lo que mandó la
entidad, «🔎 Revisar qué va» dice factura por factura qué va y qué falta, y
«⬇ Descargar el archivo» baja el RTAGLOSA (POST /glosas/{id}/salud-total/archivo) o el
Excel lleno (POST /glosas/{id}/sanitas/excel). Se prueba en el código de la pantalla; las
rutas y los servicios, en `tests/test_services/test_salud_total_desde_la_bandeja.py` y
`tests/test_services/test_sanitas_desde_la_bandeja.py`.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
BANDEJA = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")


def test_la_ventana_trae_el_archivo_de_salud_total_y_de_sanitas():
    assert "if (canal.salud_total) return ARCHIVO_DE_LA_ENTIDAD.salud_total;" in BANDEJA
    assert "if (canal.sanitas) return ARCHIVO_DE_LA_ENTIDAD.sanitas;" in BANDEJA
    # Donde el robot radica no aplica; por correo (SANITAS) y por FTP (Salud Total), sí.
    assert "var archivo = robot ? null : archivoDeLaEntidad(canal);" in BANDEJA
    assert BANDEJA.count("(archivo ? pasosDelArchivo(archivo) : '')") == 2
    assert (
        "if (archivo) prenderElArchivo(v.cuerpo.querySelector('form'), f, archivo, v, cont);"
        in BANDEJA
    )
    assert 'name="archivo_entidad" type="file"' in BANDEJA


def test_cada_entidad_va_por_su_ruta_y_con_su_campo():
    assert "ruta: '/salud-total/archivo'," in BANDEJA
    assert "campo: 'notificacion'," in BANDEJA
    assert "ruta: '/sanitas/excel'," in BANDEJA
    assert "campo: 'excel'," in BANDEJA
    assert "porDefecto: '900006037.xlsx'," in BANDEJA


def test_revisa_y_baja_por_la_misma_ruta():
    assert "api('/glosas/' + f.id + cfg.ruta, { method: 'POST', body: cuerpo })" in BANDEJA
    assert (
        "api('/glosas/' + f.id + cfg.ruta + '?descargar=1', { method: 'POST', body: cuerpo, blob: true })"
        in BANDEJA
    )
    # Bajar se prende solo cuando el motor dijo que hay registros que van.
    assert "descargar.disabled = !d.registros;" in BANDEJA
    # Cambiar el archivo apaga «Descargar» hasta revisar otra vez.
    assert "campo.onchange = function () {" in BANDEJA


def test_dice_que_falta_y_lo_que_va_a_decir_el_archivo():
    assert "function lineaDeLaFactura(x)" in BANDEJA
    assert "registro(s) sin respuesta segura" in BANDEJA
    assert "ya traían respuesta y no se tocan" in BANDEJA
    assert "Lo que dice el archivo: " in BANDEJA
    assert "Esa notificación no trae la factura de esta glosa" in BANDEJA
    assert "Ese Excel no trae la factura de esta glosa" in BANDEJA


def test_el_correo_de_sanitas_lleva_el_excel_y_el_pdf_con_el_gi():
    """PN-92 (30-11-2026): el correo del 03-11 (GI-33-5664-2026). El Excel se sube antes
    del correo, el motor lo recibe en el pedido de envío, y el PDF va con el GI por nombre
    cuando la plantilla lo dice (`nombre_del_pdf`)."""
    # El Excel va arriba del correo, que lo lleva pegado.
    assert "'</p>' + (archivo ? pasosDelArchivo(archivo) : '') + pasosDelCorreo(cr, f)" in BANDEJA
    # Sin el Excel, el motor no envía; con él, va en base64 en el pedido.
    assert "if (cr.excel && !elExcelDelCorreo(form)) {" in BANDEJA
    assert "(cr.excel ? enBase64(elExcelDelCorreo(form)) : Promise.resolve(null))" in BANDEJA
    assert "if (excel) cuerpo.excel_b64 = excel;" in BANDEJA
    assert "lector.readAsDataURL(archivo);" in BANDEJA
    # El nombre del PDF sale de la plantilla, con el GI que se escriba.
    assert "function adjuntoDelCorreo(f, cr, gi) {" in BANDEJA
    assert "cr.nombre_del_pdf.split('{gi}').join(gi)" in BANDEJA
    assert "adjuntoDelCorreo(f, cr, gi || GI_SIN_ESCRIBIR)" in BANDEJA
    assert "conElPdfDeLaRespuesta(f, gi, !!(cr && form.con_pdf && form.con_pdf.checked), cr)" in (
        BANDEJA
    )


def test_salud_total_trae_el_robot_que_sube_y_el_ensayo():
    """PN-90, el robot (30-11-2026). Yesid: «pero la idea es que el motor la suba de una
    vez a filezilla y tome pantallazo». Solo SALUD TOTAL trae «⬆ Subir a Salud Total» y
    «🔌 Probar la conexión»; los dos van a POST /glosas/{id}/salud-total/subir."""
    assert "subir: true," in BANDEJA
    assert BANDEJA.count("subir: true,") == 1  # SANITAS no: va por correo
    assert 'data-archivo="probar">🔌 Probar la conexión</button>' in BANDEJA
    assert 'data-archivo="subir" disabled>⬆ Subir a Salud Total</button>' in BANDEJA
    assert "api('/glosas/' + f.id + '/salud-total/subir', { method: 'POST', body: cuerpo })" in (
        BANDEJA
    )
    # El ensayo no sube nada; el de verdad lleva la notificación y el GI.
    assert "cuerpo.append('ensayo', 'true');" in BANDEJA
    assert "cuerpo.append('consecutivo', gi);" in BANDEJA
    # «Subir» se prende como «Descargar»: solo cuando el motor dijo que hay registros.
    assert "if (subir) subir.disabled = !d.registros;" in BANDEJA
    # Sin GI no sube, y antes de subir pregunta: lo subido no se borra desde el motor.
    assert "con ese número quedan radicadas las facturas del archivo" in BANDEJA
    assert "Un archivo subido no se puede borrar desde el motor. ¿Subirlo?" in BANDEJA
    # El pantallazo del servidor se ve en la ventana, también cuando no quedó.
    assert "function fotoDeLaSubida(png, texto) {" in BANDEJA
    assert "data:image/png;base64," in BANDEJA
    assert "det.pantallazo_png" in BANDEJA


def test_la_ventana_dice_si_salud_total_corto_y_el_motor_volvio_a_intentar():
    """Piloto del 01-12-2026: el servidor de Salud Total cortó la conexión de los datos
    2 de 4 veces. El motor vuelve a intentar y la ventana lo dice."""
    assert "el motor vuelve a intentar, como FileZilla." in BANDEJA
    assert "((d.constancia || {}).cortes || []).length" in BANDEJA
    assert "' Subió al intento ' + d.constancia.intentos" in BANDEJA


def test_la_evidencia_del_gi_acepta_el_txt_de_salud_total():
    """El RTAGLOSA es un .txt: la carpeta del GI lo recibe (antes Yesid lo metió en un
    Word, y el PDF del GI salió con 0 hojas)."""
    assert (
        BANDEJA.count(
            'accept=".png,.jpg,.jpeg,.pdf,.zip,.json,.xml,.msg,.eml,.docx,.doc,.xlsx,.xls,.txt"'
        )
        == 2
    )


@pytest.mark.skipif(shutil.which("node") is None, reason="sin node")
def test_el_codigo_de_la_pantalla_es_javascript_valido():
    r = subprocess.run(
        ["node", "--check", str(RAIZ / "static" / "v2" / "v2-bandeja.js")],
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, r.stderr
