"""GL-4679, 29-09-2026: el CL0601 del botón de suspensión (HUS0000542954).

La entidad objetó el BOTON PARA SISTEMAS DE SUSPENSION (FMO01712, $3.104.700)
porque la descripción quirúrgica documenta una sola fijación femoral con
ENDOBUTTON, y el soporte de trazabilidad muestra un ENDOBUTTON CL ULTRA: un
dispositivo de más. Es una glosa de pertinencia, no de precio.

Dos fallas del motor en esa pantalla:

1. La ARGUMENTACIÓN JURÍDICA arrancaba con la ficha de campos —«BOTON PARA
   SISTEMAS DE SUSPENSION - FMO01712», «CONTRATO NO. 440-DIGSA/DMBUG-2025»,
   «SOAT/SMLV -20 %», las normas— y la entidad los iba a leer encima del
   escrito. La IA los escribió dentro de <argumento>, y la limpieza del 17-09
   solo corría cuando faltaba la etiqueta.
2. El motor le pegó el párrafo del precio de la Resolución 100 («el valor
   facturado sí se encuentra debidamente soportado») con la nota «la entidad
   objeta el precio de un material de osteosíntesis». No lo objetaba. Y ese
   párrafo, que cita el art. 87 del Decreto 2423, disparó además «el escrito
   contradice la tarifa pactada».

El texto de la entidad es el de la pantalla. No lleva datos del paciente.
"""

from __future__ import annotations

from datetime import datetime

import pytest

CL0601 = (
    "CL0601 - Los cargos por dispositivos médicos que vienen relacionados en los soportes "
    "de cobro no son pertinentes - CUPS FMO01712 - BOTON PARA SISTEMAS DE SUSPENSION - "
    "Valor objetado: $ 3.104.700 - SE OBJETA EL CARGO CORRESPONDIENTE A BOTON PARA "
    "SISTEMA DE SUSPENSION DEBIDO A QUE LA DESCRIPCION QUIRURGICA DOCUMENTA UNA UNICA "
    "FIJACION FEMORAL MEDIANTE ENDOBUTTON Y EL SOPORTE DE TRAZABILIDAD MUESTRA UN "
    "DISPOSITIVO ENDOBUTTON CL ULTRA"
)
FICHA = (
    "BOTON PARA SISTEMAS DE SUSPENSION - FMO01712\n"
    "CONTRATO NO. 440-DIGSA/DMBUG-2025\n"
    "SOAT/SMLV -20 %\n"
    "LEY 1751 DE 2015 ART. 1 | RESOLUCIÓN 1995 DE 1999 ART. 1 | DECRETO 1795 DE 2000\n"
)
ESCRITO = (
    "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE PERTINENCIA CLÍNICA APLICADA POR DISPENSARIO "
    "MEDICO, RESPECTO DEL VALOR OBJETADO $ 3.104.700, EN RELACIÓN CON EL SERVICIO BOTON "
    "PARA SISTEMAS DE SUSPENSION CÓDIGO FMO01712. LA DESCRIPCIÓN QUIRÚRGICA DOCUMENTA LA "
    "FIJACIÓN FEMORAL CON ENDOBUTTON CL ULTRA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)


def _argumentacion(dictamen: str) -> str:
    from app.services.dictamen_secciones import argumentacion_html

    return argumentacion_html(dictamen or "")


@pytest.mark.asyncio
@pytest.mark.parametrize("con_autocritica", [False, True])
async def test_la_ficha_de_campos_no_queda_encima_del_escrito(monkeypatch, con_autocritica):
    """30-09-2026: también cuando la autocrítica reescribe el argumento (se
    enciende con una clave de proveedor). La limpieza solo cubría la primera
    respuesta, y el texto reescrito traía la ficha de vuelta. Salió en la
    verificación completa, porque otra prueba dejaba la clave en el entorno."""
    from tests.test_services.test_la_factura_de_compra_del_17_09 import _motor

    if con_autocritica:
        monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-prueba-falsa")
    else:
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    resultado, llamadas = await _motor(
        monkeypatch, CL0601, fecha=datetime(2026, 7, 18), respuesta=FICHA + ESCRITO
    )
    assert llamadas
    import re

    arg = re.sub(r"<[^>]+>", " ", _argumentacion(resultado.dictamen))
    arg = re.sub(r"\s+", " ", arg).strip()
    # El escrito arranca como lo exige el formato de la casa, sin la ficha encima.
    assert arg.startswith("ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE PERTINENCIA"), arg[:120]


@pytest.mark.asyncio
async def test_una_glosa_de_pertinencia_no_lleva_el_parrafo_del_precio(monkeypatch):
    from tests.test_services.test_la_factura_de_compra_del_17_09 import _motor

    resultado, _ = await _motor(monkeypatch, CL0601, fecha=datetime(2026, 7, 18), respuesta=ESCRITO)
    assert "ANEXO NO. 9" not in (resultado.dictamen or "").upper()
    assert not any(
        "objeta el precio de un material de osteosíntesis" in c
        for c in resultado.correcciones or []
    )
    assert "El escrito contradice el contrato que el motor tiene cargado" not in (
        resultado.motivos_bloqueo or []
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "glosa",
    [
        # Tarifa: la entidad discute el valor frente a lo pactado.
        "TA0601 - El cargo por dispositivos médicos presenta diferencias con los valores "
        "pactados - CUPS FMO01712 - BOTON PARA SISTEMAS DE SUSPENSION - Valor objetado: "
        "$\u00a03.104.700 - SE OBJETA MAYOR VALOR COBRADO FRENTE A LA TARIFA",
        # Otra familia que también discute el precio (cuarta revisión).
        "IN0201 - Diferencia en valor de insumos - CUPS FMO01712 - BOTON PARA SISTEMAS DE "
        "SUSPENSION - Valor objetado: $\u00a03.104.700 - SE OBJETA LA DIFERENCIA EN EL VALOR",
    ],
)
async def test_donde_se_discute_el_precio_si_lo_lleva(monkeypatch, glosa):
    """El párrafo del 17-09 sigue donde la entidad discute el precio."""
    from tests.test_services.test_la_factura_de_compra_del_17_09 import _motor

    resultado, _ = await _motor(monkeypatch, glosa, fecha=datetime(2026, 7, 18), respuesta=ESCRITO)
    assert "ANEXO NO. 9" in (resultado.dictamen or "").upper()


@pytest.mark.asyncio
async def test_una_glosa_de_soportes_que_no_habla_del_precio_no_lo_lleva(monkeypatch):
    """SO4101: falta la descripción quirúrgica. No es de precio (cuarta revisión)."""
    from tests.test_services.test_la_factura_de_compra_del_17_09 import _motor

    so = (
        "SO4101 - Existe ausencia total o parcial de la descripción quirúrgica - CUPS "
        "FMO01712 - BOTON PARA SISTEMAS DE SUSPENSION - Valor objetado: $\u00a03.104.700 - "
        "NO SE EVIDENCIA LA DESCRIPCION QUIRURGICA DEL PROCEDIMIENTO"
    )
    resultado, _ = await _motor(monkeypatch, so, fecha=datetime(2026, 7, 18), respuesta=ESCRITO)
    assert "ANEXO NO. 9" not in (resultado.dictamen or "").upper()


def test_la_limpieza_no_se_lleva_la_prueba_numerada():
    """Cuarta revisión: con la etiqueta puesta, solo se corta lo que es ficha."""
    from app.services.glosa_service import _quitar_los_campos_sueltos

    texto = (
        "1. LA DESCRIPCIÓN QUIRÚRGICA DOCUMENTA DOS FIJACIONES FEMORALES.\n"
        "2. CADA FIJACIÓN REQUIERE SU PROPIO BOTÓN DE SUSPENSIÓN.\n" + ESCRITO
    )
    assert _quitar_los_campos_sueltos(texto, solo_si_son_campos=True) == texto
    # Y la ficha sí se va.
    assert _quitar_los_campos_sueltos(FICHA + ESCRITO, solo_si_son_campos=True) == ESCRITO


def test_la_limpieza_no_se_atasca_con_renglones_vacios():
    import time

    from app.services.glosa_service import _quitar_los_campos_sueltos

    inicio = time.perf_counter()
    _quitar_los_campos_sueltos("X" + "\n" * 16000 + "Y", solo_si_son_campos=True)
    assert time.perf_counter() - inicio < 0.5
