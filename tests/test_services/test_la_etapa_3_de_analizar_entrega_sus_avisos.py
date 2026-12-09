"""Lo que devuelve la etapa 3 de `analizar` llega entero (Fase 2 de la auditoría, 08-12-2026).

`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 3i. La etapa 3
(`GlosaService._contar_los_dias`) devuelve siete valores a `analizar`. Se dañó a propósito
cada uno, uno por uno, y la red de pruebas de la etapa notó cinco. Los otros dos son dos
avisos que `analizar` le pone al final del escrito de la IA, y ninguna prueba los cuidaba a
través de `analizar`:

- **la extemporaneidad leída en el texto** (Ronda 32): sin fechas en el formulario, si el
  texto de la glosa trae la fecha de la factura y la de la glosa, y entre las dos hay más de
  20 días hábiles, el escrito lleva una defensa adicional, condicional, que pide verificar
  las fechas antes de radicar;
- **lo que el hospital acepta en el propio texto** (05-08-2026): «LA IPS ACEPTA $340.000…»
  no se ignora; el escrito avisa con el monto, y la plata la mueve el auditor.
"""

from __future__ import annotations

import pytest

RESPUESTA_DE_LA_IA = (
    "ESE HUS NO ACEPTA LA GLOSA. EL SERVICIO SE PRESTÓ Y ESTÁ SOPORTADO EN LA HISTORIA "
    "CLÍNICA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)


@pytest.mark.asyncio
async def test_la_extemporaneidad_del_texto_llega_al_escrito(monkeypatch):
    """El caso 3 de las pruebas del 22-07-2026: factura del 02-04, glosa del 28-05 (más de
    20 días hábiles), y el formulario sin fechas."""
    from tests.test_services.test_la_factura_de_compra_del_17_09 import _motor

    glosa = (
        "TA0201 GLOSA A LA FACTURA N° 219004. FECHA DE LA FACTURA: 02/04/2026. "
        "LA PRESENTE GLOSA FUE RADICADA EL 28/05/2026 POR DIFERENCIA EN LA TARIFA. "
        "VALOR OBJETADO $250.000"
    )
    resultado, _ = await _motor(monkeypatch, glosa, respuesta=RESPUESTA_DE_LA_IA)
    dictamen = resultado.dictamen or ""
    assert "DEFENSA ADICIONAL — POSIBLE EXTEMPORANEIDAD" in dictamen
    assert "2026-04-02" in dictamen and "2026-05-28" in dictamen


@pytest.mark.asyncio
async def test_lo_que_el_hospital_acepta_en_el_texto_llega_al_escrito(monkeypatch):
    """La glosa de trampa N.° 5 del 05-08-2026: se objetan $2.100.000 y el texto dice que la
    IPS acepta $340.000."""
    from tests.test_services.test_aceptacion_parcial_del_texto import GLOSA_REAL
    from tests.test_services.test_la_factura_de_compra_del_17_09 import _motor

    resultado, _ = await _motor(monkeypatch, GLOSA_REAL, respuesta=RESPUESTA_DE_LA_IA)
    dictamen = resultado.dictamen or ""
    assert "ACEPTACIÓN PARCIAL DECLARADA EN EL TEXTO DE LA GLOSA" in dictamen
    assert "$340.000" in dictamen and "$1.760.000" in dictamen
