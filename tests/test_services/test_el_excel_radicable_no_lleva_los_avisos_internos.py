"""El Excel que se radica llevaba los mismos avisos internos que el PDF.

21-09-2026, el día siguiente. Al tapar la fuga del PDF radicable se revisó si
el otro documento que sale del hospital tenía el mismo hueco. Lo tenía.

`excel_radicable.py` es, en sus propias palabras, «el archivo que se radica
ante la entidad pagadora»: dos hojas, formato institucional, el que se sube a
los portales. La columna RESPUESTA ESE HUS vuelca el dictamen guardado, y ese
dictamen trae antepuestos los recuadros de trabajo del motor. O sea que en la
celda que abre el auditor de la entidad se leía:

    ⚠️ Conceptos de la glosa SIN responder (la EPS los daría por aceptados)
    ⚠️ Cláusulas del contrato SIN responder (el silencio equivale a concesión
       tácita — refiná con IA antes de radicar)
    📋 Tarifa pactada encontrada … 💡 Recomendación: … la glosa es INJUSTIFICADA
    Fuente: PROPUESTA ECONOMICA CONTRATO 440-DIGSA-DMBUG-2025.XLSX

LA OTRA ORILLA, que es lo que distingue este arreglo de un barrido a ciegas.
El Excel-respuesta de recepción (`recepcion_excel_response.py`) usa el mismo
conversor y NO se toca: ese va por correo a los gestores del hospital, y para
ellos los avisos son justamente lo que tienen que leer antes de radicar. Quitar
los avisos de ahí sería dejar al gestor sin la advertencia que le evita regalar
una glosa.

Un documento que sale del hospital se limpia; uno que se queda adentro, no.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.services.excel_radicable import _respuesta_fila
from app.services.recepcion_excel_response import _truncar_para_celda
from app.utils.html_a_texto import dictamen_a_texto_plano

_CAJA = "margin-bottom:12px;padding:10px 14px;background:#fef2f2;"

AVISOS = (
    f'<div style="{_CAJA}">⚠️ <b>Conceptos de la glosa SIN responder</b> (la EPS los '
    "daría por aceptados — revisá y refiná con IA antes de radicar):"
    "<ul><li>FA2301</li></ul></div>"
    f'<div style="{_CAJA}">⚠️ <b>Cláusulas del contrato SIN responder</b> (el silencio '
    "equivale a concesión tácita):<ul><li>Cláusula quinta</li></ul></div>"
    '<div style="background:#ecfdf5;">'
    "<div>📋 Tarifa pactada encontrada en el contrato · ✅ Defender 100%</div>"
    "<div><b>💡 Recomendación:</b> El hospital facturó $5.349.321, MENOR al pactado. "
    "La glosa es INJUSTIFICADA.</div>"
    "<div>Fuente: PROPUESTA ECONOMICA CONTRATO 440-DIGSA-DMBUG-2025.XLSX</div></div>"
)
ESCRITO = (
    '<table border="1"><tr><th>CÓDIGO GLOSA</th><th>VALOR OBJETADO</th></tr>'
    "<tr><td>TA2301</td><td>$5.349.321</td></tr></table>"
    "<div>ARGUMENTACIÓN JURÍDICA<br/>ESE HUS NO ACEPTA LA GLOSA POR CONCEPTO DE "
    "TARIFAS. SE SOLICITA EL LEVANTAMIENTO.</div>"
)

_FUGAS = [
    "Conceptos de la glosa SIN responder",
    "daría por aceptados",
    "Cláusulas del contrato SIN responder",
    "concesión tácita",
    "refiná con IA",
    "Tarifa pactada encontrada",
    "Recomendación",
    "INJUSTIFICADA",
    "PROPUESTA ECONOMICA",
]


def _glosa(dictamen: str):
    return SimpleNamespace(id=4311, codigo_glosa="TA2301", estado="RADICADA", dictamen=dictamen)


def _concepto(dictamen_html: str = "", codigo_glosa: str = "TA2301"):
    return SimpleNamespace(dictamen_html=dictamen_html, codigo_glosa=codigo_glosa)


class TestLaCeldaQueLeeLaEntidad:
    @pytest.mark.parametrize("fuga", _FUGAS)
    def test_por_el_dictamen_de_la_glosa(self, fuga):
        celda = _respuesta_fila(_glosa(AVISOS + ESCRITO), None)
        assert fuga.lower() not in celda.lower(), (
            f"«{fuga}» salió en la celda del Excel que se radica."
        )

    @pytest.mark.parametrize("fuga", _FUGAS)
    def test_por_el_dictamen_del_concepto(self, fuga):
        """La otra puerta: cuando el concepto trae su propio HTML."""
        celda = _respuesta_fila(_glosa(""), _concepto(AVISOS + ESCRITO))
        assert fuga.lower() not in celda.lower()

    def test_no_queda_ningun_emoji_de_recuadro(self):
        celda = _respuesta_fila(_glosa(AVISOS + ESCRITO), None)
        for emoji in ("⚠", "📋", "💡", "✅"):
            assert emoji not in celda


class TestLaRespuestaSigueCompleta:
    def test_el_argumento_llega_entero(self):
        celda = _respuesta_fila(_glosa(AVISOS + ESCRITO), None)
        assert "ESE HUS NO ACEPTA LA GLOSA" in celda
        assert "SE SOLICITA EL LEVANTAMIENTO" in celda

    def test_la_cabecera_del_dictamen_sobrevive(self):
        celda = _respuesta_fila(_glosa(AVISOS + ESCRITO), None)
        assert "TA2301" in celda
        assert "5.349.321" in celda

    def test_un_dictamen_sin_avisos_sale_igual_que_antes(self):
        """Sin recuadros, la celda tiene que ser exactamente la de siempre."""
        esperado = _truncar_para_celda(dictamen_a_texto_plano(ESCRITO))
        assert _respuesta_fila(_glosa(ESCRITO), None) == esperado

    def test_sin_dictamen_sigue_marcando_pendiente(self):
        assert "PENDIENTE DE ANÁLISIS" in _respuesta_fila(_glosa(""), None)


class TestElCorreoInternoNoSeToca:
    """La otra orilla: el Excel que va a los gestores del HUS conserva los
    avisos. Son la advertencia que les evita regalar una glosa."""

    def test_el_conversor_interno_los_conserva(self):
        texto = dictamen_a_texto_plano(AVISOS + ESCRITO)
        assert "Conceptos de la glosa SIN responder" in texto
        assert "Tarifa pactada encontrada" in texto

    def test_el_generador_de_recepcion_no_filtra(self):
        """Si alguien le mete el filtro a este módulo, esta prueba lo avisa:
        no es un olvido, es una decisión."""
        import inspect

        from app.services import recepcion_excel_response as rec

        assert "quitar_cuadros_de_trabajo" not in inspect.getsource(rec), (
            "El Excel de recepción va a los gestores del HUS: los avisos "
            "internos tienen que seguir saliendo ahí."
        )
