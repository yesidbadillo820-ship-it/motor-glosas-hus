"""«Refinar» le manda a la IA solo el escrito que va a cambiar (26-11-2026).

El caso: el TA0201 de la HUS0000577566 (FAMISANAR), concepto 42. Yesid pegó en
«Refinar» el texto del motor con un solo cambio (la vigencia del contrato, del
15 al 14-04-2027) y la orden de reemplazarlo «palabra por palabra, sin agregar
ni quitar nada». Volvió con cuatro renglones de más antes de «ESE HUS NO ACEPTA
LA GLOSA TA0201…»: el servicio, el contrato, el valor pactado y «ARTICULO 871
CODIGO DE COMERCIO; ARTICULO 1602 CODIGO CIVIL». Esos renglones iban al PDF.

La causa: la IA recibía el dictamen entero pasado a texto. El corte por
«ARGUMENTACIÓN JURÍDICA» solo valía en los primeros 500 caracteres, y en las de
tarifa va antes el recuadro «Tarifa pactada encontrada», más largo: la IA leyó
el servicio, el contrato y el valor como parte del escrito.

Ahora recibe el mismo bloque que la ruta reemplaza. Y si la IA reescribe un
texto fijo del área, la nota del pie deja de decir «sin IA».

Las glosas son inventadas, sin pacientes.
"""

from __future__ import annotations

import pytest

from app.services import nota_del_pie
from app.services.escrito_del_dictamen import (
    NOTA_REFINADO_CON_IA,
    cambiar_el_escrito,
    escrito_del_dictamen,
)
from app.utils.html_a_texto import quitar_cuadros_de_trabajo
from app.utils.parsers_glosa import _generar_banner_tarifa_html
from tests.test_services.test_la_tarifa_por_debajo_la_escribe_el_motor import (
    POR_DEBAJO,
    _info,
    _motor,
)

# Lo que el recuadro de la tarifa le mostraba a la IA, y que no es del escrito.
DEL_RECUADRO = ("TARIFA PACTADA ENCONTRADA", "VIGENCIA HASTA", "RECOMENDACIÓN", "FUENTE:")


async def _lo_guardado(monkeypatch) -> str:
    """El dictamen como queda guardado: el recuadro de la tarifa y el escrito del motor."""
    info = _info()
    dictamen, llamadas, _ = await _motor(monkeypatch, info)
    assert llamadas == 0 and POR_DEBAJO in dictamen, "es el escrito fijo del motor (MG-28)"
    # Lo pone la ruta de «Analizar» (`_agregar_banner_tarifa_post`) delante del escrito.
    return _generar_banner_tarifa_html(info) + dictamen


async def _lo_que_recibe_la_ia(monkeypatch, html: str) -> str:
    import app.services.glosa_service as gs

    recibido: list[str] = []

    async def _ia(self, system, user, **k):
        recibido.append(user)
        return "ESE HUS NO ACEPTA LA GLOSA TA0201. TEXTO REFINADO.", "stub"

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", _ia)
    servicio = gs.GlosaService(groq_api_key="clave-de-prueba")
    await servicio.refinar_dictamen(
        dictamen_actual_html=html, mensaje_usuario="cambie el 15 por el 14", codigo="TA0201"
    )
    (user,) = recibido
    return user.split("ARGUMENTO ACTUAL:\n", 1)[1].split("\n\nINSTRUCCIÓN DEL AUDITOR", 1)[0]


@pytest.mark.asyncio
async def test_la_ia_recibe_el_escrito_y_no_el_recuadro_de_la_tarifa(monkeypatch):
    html = await _lo_guardado(monkeypatch)
    recibido = await _lo_que_recibe_la_ia(monkeypatch, html)
    assert recibido.startswith("ESE HUS NO ACEPTA LA GLOSA TA0201"), recibido[:200]
    assert POR_DEBAJO in recibido
    assert recibido == escrito_del_dictamen(html)
    for parte in DEL_RECUADRO:
        assert parte not in recibido.upper(), parte
    # Tampoco lo que va después del escrito.
    assert "SERVICIO OBJETADO" not in recibido.upper()
    assert "NOTA:" not in recibido.upper()


@pytest.mark.asyncio
async def test_lo_que_recibe_es_lo_mismo_que_se_cambia(monkeypatch):
    html = await _lo_guardado(monkeypatch)
    nuevo = "ESE HUS NO ACEPTA LA GLOSA TA0201. LA VIGENCIA ES HASTA EL 14-04-2027."
    cambiado, encontrado = cambiar_el_escrito(html, nuevo)
    assert encontrado
    assert escrito_del_dictamen(cambiado) == nuevo
    # El recuadro de la tarifa y lo que va después siguen como estaban.
    antes, despues = html.split(escrito_del_dictamen(html)[:40], 1)
    assert cambiado.startswith(antes.rsplit("<div", 1)[0])
    assert "Servicio objetado" in cambiado or "SERVICIO OBJETADO" in cambiado.upper()
    # Lo que se le entrega a la entidad: el escrito nuevo, sin el recuadro ni la nota.
    entregado = nota_del_pie.quitar(quitar_cuadros_de_trabajo(cambiado))
    assert nuevo in entregado
    assert "Tarifa pactada encontrada" not in entregado
    assert "refinado con IA" not in entregado


@pytest.mark.asyncio
async def test_la_nota_dice_que_la_ia_refino_el_texto_fijo(monkeypatch):
    html = await _lo_guardado(monkeypatch)
    assert nota_del_pie.SIN_IA in html, "el escrito de MG-28 lo escribió el motor"
    cambiado, _ = cambiar_el_escrito(html, "ESE HUS NO ACEPTA LA GLOSA TA0201. MÁS CORTO.")
    assert nota_del_pie.SIN_IA not in cambiado
    assert NOTA_REFINADO_CON_IA in cambiado
    # La nota nueva la siguen cortando los que entregan el escrito.
    assert NOTA_REFINADO_CON_IA.startswith(nota_del_pie.INICIOS[-1].replace("Nota: ", ""))
    assert NOTA_REFINADO_CON_IA not in nota_del_pie.quitar(cambiado)


def test_la_nota_de_un_escrito_de_la_ia_no_cambia():
    html = (
        '<h4>ARGUMENTACIÓN JURÍDICA</h4><div style="font-size:12px;line-height:1.9;'
        'color:#334155;white-space:pre-wrap;">ESE HUS NO ACEPTA LA GLOSA.</div>'
        f"<div><b>Nota:</b> {nota_del_pie.CON_IA}</div>"
    )
    cambiado, encontrado = cambiar_el_escrito(html, "ESE HUS NO ACEPTA LA GLOSA. OTRO.")
    assert encontrado
    assert nota_del_pie.CON_IA in cambiado
    assert NOTA_REFINADO_CON_IA not in cambiado


def test_los_saltos_de_un_refinado_anterior_se_conservan():
    html = (
        '<div style="font-size:12px;line-height:1.9;color:#334155;white-space:pre-wrap;">'
        "PRIMER PÁRRAFO &amp; SU CIFRA.<br/><br/>SEGUNDO   PÁRRAFO.</div>"
    )
    assert escrito_del_dictamen(html) == "PRIMER PÁRRAFO & SU CIFRA.\n\nSEGUNDO PÁRRAFO."


@pytest.mark.parametrize("html", ["", None, "<p>UN ESCRITO VIEJO SIN EL BLOQUE</p>"])
def test_sin_el_bloque_del_escrito_no_se_inventa(html):
    """Sin el bloque, la ruta sigue con su respaldo y la IA, con el corte viejo."""
    assert escrito_del_dictamen(html) is None
    cambiado, encontrado = cambiar_el_escrito(html or "", "OTRO TEXTO")
    assert not encontrado
    assert cambiado == (html or "")


# ── El recuadro «FUNDAMENTO NORMATIVO» en «Corregir a mano» (28-11-2026) ─────────
#
# FAMISANAR HUS0000576192, 27-11: el escrito se corrigió a mano y el recuadro de las
# normas siguió con las del análisis. Va al PDF radicable. El HTML de abajo es el que
# arma `_generar_dictamen_html` (bloque_normas), con el escrito antes y los soportes
# después.

_ESCRITO = (
    '<div style="font-size:12px;line-height:1.9;color:#334155;white-space:pre-wrap;">'
    "ESE HUS NO ACEPTA LA GLOSA AU0601.</div>"
)
_DESPUES = '<div class="soportes">RELACIÓN DE SOPORTES APORTADOS</div>'


def _con_fundamento(*normas: str) -> str:
    rotulo = (
        "1 norma relevante para este caso"
        if len(normas) == 1
        else f"{len(normas)} normas más relevantes para este caso"
    )
    return (
        _ESCRITO
        + '\n            <div style="background:#dbeafe;border:2px solid #3b82f6;border-radius:8px;'
        'padding:12px;margin-top:10px;">\n'
        '                <div style="font-weight:bold;color:#1e40af;margin-bottom:8px;">'
        f"FUNDAMENTO NORMATIVO — {rotulo}:</div>\n"
        f'                <div style="color:#1e3a8a;line-height:1.8;">{"<br>".join(normas)}</div>\n'
        "            </div>" + _DESPUES
    )


def test_las_normas_del_recuadro_salen_una_por_renglon():
    from app.services.escrito_del_dictamen import normas_del_fundamento

    html = _con_fundamento("LEY 1751 DE 2015, ARTÍCULO 15", "DECRETO 4747 &amp; 2007")
    assert normas_del_fundamento(html) == ["LEY 1751 DE 2015, ARTÍCULO 15", "DECRETO 4747 & 2007"]
    assert normas_del_fundamento(_ESCRITO) is None
    assert normas_del_fundamento(None) is None


def test_cambiar_el_fundamento_rehace_el_rotulo_y_no_toca_lo_demas():
    from app.services.dictamen_pdf import _contenido_del_papel
    from app.services.escrito_del_dictamen import cambiar_el_fundamento, normas_del_fundamento

    html = _con_fundamento("LEY 1751 DE 2015", "DECRETO 4747 DE 2007")
    nuevo, encontrado = cambiar_el_fundamento(html, ["RESOLUCIÓN 2765 DE 2025, ARTÍCULO 6"])
    assert encontrado
    assert "FUNDAMENTO NORMATIVO — 1 norma relevante para este caso:" in nuevo
    assert normas_del_fundamento(nuevo) == ["RESOLUCIÓN 2765 DE 2025, ARTÍCULO 6"]
    assert nuevo.startswith(_ESCRITO) and nuevo.endswith(_DESPUES)
    assert _contenido_del_papel(nuevo)[1]["normas"] == ["RESOLUCIÓN 2765 DE 2025, ARTÍCULO 6"]
    dos, _ = cambiar_el_fundamento(
        html, ["LEY 1751 DE 2015", "LEY 1438 DE 2011", "LEY 100 DE 1993"]
    )
    assert "FUNDAMENTO NORMATIVO — 3 normas más relevantes para este caso:" in dos


def test_sin_normas_se_va_el_recuadro_entero():
    from app.services.escrito_del_dictamen import cambiar_el_fundamento

    nuevo, encontrado = cambiar_el_fundamento(_con_fundamento("LEY 1751 DE 2015"), ["  ", ""])
    assert encontrado
    assert nuevo == _ESCRITO + "\n            " + _DESPUES
    assert "FUNDAMENTO" not in nuevo and "#dbeafe" not in nuevo


def test_lo_que_escribe_el_gestor_en_las_normas_va_escapado():
    from app.services.escrito_del_dictamen import cambiar_el_fundamento, normas_del_fundamento

    nuevo, _ = cambiar_el_fundamento(
        _con_fundamento("LEY 1751 DE 2015"), ["LEY 1751 <b>& 2015</b>"]
    )
    assert "<b>" not in nuevo and "&lt;b&gt;&amp; 2015&lt;/b&gt;" in nuevo
    assert normas_del_fundamento(nuevo) == ["LEY 1751 <b>& 2015</b>"]


def test_sin_recuadro_no_se_inventa_uno():
    from app.services.escrito_del_dictamen import cambiar_el_fundamento

    assert cambiar_el_fundamento(_ESCRITO, ["LEY 1751 DE 2015"]) == (_ESCRITO, False)
