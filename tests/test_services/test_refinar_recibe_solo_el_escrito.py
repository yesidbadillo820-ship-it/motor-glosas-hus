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
