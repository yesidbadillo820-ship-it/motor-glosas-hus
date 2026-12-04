"""El extracto de un dictamen es texto, no el comienzo de su HTML (03-12-2026).

En la tarjeta «Asistente IA» de «Analizar glosa», los «Casos similares» mostraban esto
(pantallazo de Yesid del 01-12-2026, glosa #9447 de POSITIVA):

    <div style="background:#ede9fe;border-left:4px solid #7c3aed;padding:20px;margin:15px
    0;border-radius:8px;"> <h4 style="color:#5b21b6;margin:0 0 10px 0;…

El extracto eran los primeros 160 caracteres del campo `dictamen`, que es HTML. Se
recortaba el HTML y no el texto. Yesid, 03-12-2026: «Haz esta tarea aquí: "Quitar el
código HTML de los 'Casos similares'"».
"""

from __future__ import annotations

from app.services.recepcion_service import _dictamen_ratificada
from app.utils.html_a_texto import extracto_del_dictamen

# El dictamen que salía en el pantallazo: la respuesta a una glosa ratificada.
RATIFICADA = _dictamen_ratificada("POSITIVA", "HUS0000123456", "Radicado 2026-555")

# Un dictamen del motor: la tabla de cabecera, el escrito y un recuadro para el auditor.
DEL_MOTOR = """<table><tr><th>CÓDIGO GLOSA</th><th>VALOR OBJETADO</th><th>CÓDIGO RESPUESTA</th></tr>
<tr><td>TA0201</td><td>$ 25.000</td><td>RE9602</td></tr></table>
<div style="background:#f8fafc;">
  <h4>ARGUMENTACIÓN JURÍDICA</h4>
  <div style="font-size:12px;white-space:pre-wrap;">ESE HUS NO ACEPTA LA GLOSA TA0201 APLICADA POR CONCEPTO DE TARIFAS.

EN ESE ORDEN DE IDEAS, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.</div>
</div>
<div style="border:1px solid #f59e0b;"><b>⚠ RELACIÓN DE SOPORTES — POR VERIFICAR</b>
No se encontró el expediente. Antes de radicarlo, anexe la relación real de lo aportado.</div>"""


def _es_texto(extracto: str) -> None:
    assert "<" not in extracto and ">" not in extracto, extracto
    assert "style=" not in extracto and "background:" not in extracto, extracto
    assert "\n" not in extracto and "  " not in extracto, extracto


class TestElDefecto:
    def test_el_recorte_de_antes_era_puro_codigo(self):
        """Sin esto, las demás no probarían nada: así salía en la pantalla."""
        antes = RATIFICADA[:160]
        assert antes.startswith('<div style="background:#ede9fe;border-left:4px solid #7c3aed;')
        assert "RATIFICADA" not in antes  # en 160 letras no alcanzaba a salir ni el título

    def test_el_extracto_empieza_por_el_texto(self):
        extracto = extracto_del_dictamen(RATIFICADA, 160)
        _es_texto(extracto)
        assert extracto.startswith(
            "RESPUESTA A GLOSA RATIFICADA EPS: POSITIVA | Factura: HUS0000123456 | "
            "Observación recepción: Radicado 2026-555 "
        )
        assert len(extracto) == 161 and extracto.endswith("…")


class TestElExtracto:
    def test_del_dictamen_del_motor_sale_el_escrito(self):
        """Sin la tabla de cabecera (en un caso similar el código es el mismo) y sin los
        recuadros que son para el auditor."""
        extracto = extracto_del_dictamen(DEL_MOTOR, 160)
        _es_texto(extracto)
        assert extracto == (
            "ARGUMENTACIÓN JURÍDICA ESE HUS NO ACEPTA LA GLOSA TA0201 APLICADA POR CONCEPTO DE "
            "TARIFAS. EN ESE ORDEN DE IDEAS, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        assert "CÓDIGO GLOSA" not in extracto and "POR VERIFICAR" not in extracto

    def test_se_recorta_el_texto_no_el_html(self):
        extracto = extracto_del_dictamen(DEL_MOTOR, 40)
        assert extracto == "ARGUMENTACIÓN JURÍDICA ESE HUS NO ACEPTA…"

    def test_el_que_cabe_va_entero_y_sin_puntos(self):
        assert extracto_del_dictamen("<p>Se acepta la glosa.</p>", 160) == "Se acepta la glosa."

    def test_el_texto_sin_html_pasa_igual(self):
        assert extracto_del_dictamen("argumento ganador", 160) == "argumento ganador"
        largo = "palabra " * 40
        assert extracto_del_dictamen(largo, 20) == "palabra palabra pala…"

    def test_sin_dictamen_no_hay_extracto(self):
        assert extracto_del_dictamen(None) == ""
        assert extracto_del_dictamen("") == ""
        assert extracto_del_dictamen("   ") == ""

    def test_las_letras_con_codigo_se_leen_bien(self):
        html = "<p>Atenci&oacute;n de urgencias&nbsp;&mdash; estancia &lt; 24 horas</p>"
        assert extracto_del_dictamen(html) == "Atención de urgencias — estancia < 24 horas"

    def test_un_menor_que_del_texto_no_se_toma_por_etiqueta(self):
        html = "<p>El valor glosado es < 5% del total y la estancia fue > 20 días.</p>"
        assert extracto_del_dictamen(html) == (
            "El valor glosado es < 5% del total y la estancia fue > 20 días."
        )

    def test_si_todo_el_dictamen_es_un_recuadro_de_trabajo_se_muestra_ese(self):
        """Un extracto vacío diría «sin dictamen», y sí lo hay."""
        solo_aviso = (
            '<div style="border:1px solid #f59e0b;"><b>⚠ RELACIÓN DE SOPORTES — POR VERIFICAR</b> '
            "No se encontró el expediente.</div>"
        )
        assert extracto_del_dictamen(solo_aviso).startswith("⚠ RELACIÓN DE SOPORTES")
