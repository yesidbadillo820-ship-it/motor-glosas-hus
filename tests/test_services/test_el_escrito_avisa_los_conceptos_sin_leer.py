"""El análisis avisa los conceptos de la glosa que la IA no leyó (04-12-2026, P-307).

La lectura del PC del 04-12 (`recomponer_texto_de_conceptos.py`) dio 362 glosas con el
texto de la importación todavía cortado: 277 de COOSALUD y 85 de las demás entidades. En
cada una, a la IA no le llegaron algunos conceptos, y el escrito no lo decía: el auditor
no tenía cómo saberlo.

Ahora, si el texto trae la marca «[... truncado] Faltan N concepto(s)…», el análisis lo
pone en lo que se completa antes de radicar (`faltan_datos`), que se ve en la pantalla y
en el Excel de los robots. No es un defecto del escrito (no lo vuelve NO LISTO): volver a
analizar no lo arregla, lo revisa el auditor. Y no toca el escrito.

Las glosas y los escritos de este archivo son inventados.
"""

from __future__ import annotations

import pytest

from app.services.recepcion_service import MARCA_TEXTO_CONCEPTOS, motivo_conceptos_sin_leer
from tests.test_services.test_los_datos_que_faltan_no_son_no_listo import (
    ESCRITO_SO,
    _analizar,
)

BLOQUE = (
    "CONCEPTO 1: SO0101 — Ausencia, enmendaduras o soportes incompletos\n"
    "Servicio/CUPS: 129A02 — INTERNACION GENERAL\n"
    "Valor objetado: $420.000\n"
    "Observación EPS: NO SE EVIDENCIA EPICRISIS NI HOJA DE ADMINISTRACION DE "
    "MEDICAMENTOS DE LA ESTANCIA"
)
CABEZA = (
    f"{MARCA_TEXTO_CONCEPTOS} — DETALLE DGH] Factura HUS0000999907 — 13 concepto(s) "
    "objetado(s) por la EPS:"
)
CORTADO = f"{CABEZA}\n\n{BLOQUE}\n\n[... truncado] Faltan 12 concepto(s) que no caben en el texto."


@pytest.mark.asyncio
async def test_si_faltaron_conceptos_lo_dice_antes_de_radicar(monkeypatch):
    r = await _analizar(monkeypatch, "NUEVA EPS", CORTADO, ESCRITO_SO)
    aviso = motivo_conceptos_sin_leer(12)
    assert aviso in (r.faltan_datos or [])
    # No es un defecto del escrito: no va con lo que lo vuelve NO LISTO…
    assert aviso not in (r.motivos_bloqueo or [])
    # …el piloto automático no lo radica solo…
    if r.auto_pilot:
        assert not r.auto_pilot["auto_enviable"]
    # …y el escrito no cambia.
    assert "que la IA no leyó" not in (r.dictamen or "")


@pytest.mark.asyncio
async def test_si_no_falto_ninguno_no_dice_nada(monkeypatch):
    r = await _analizar(monkeypatch, "NUEVA EPS", f"{CABEZA}\n\n{BLOQUE}", ESCRITO_SO)
    assert not any("que la IA no leyó" in f for f in (r.faltan_datos or []))
