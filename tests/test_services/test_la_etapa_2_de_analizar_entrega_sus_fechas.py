"""Lo que devuelve la etapa 2 de `analizar` llega entero (Fase 2 de la auditoría, 08-12-2026).

`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 3g. La etapa 2
(`GlosaService._preparar_tarifa_y_fechas`) devuelve nueve valores a `analizar`. Se dañó a
propósito cada uno, uno por uno, y la red de pruebas notó seis. De los otros tres:

- **la primera fecha SOAT** no cambia nada si se pierde: más abajo `analizar` la lee junto con
  el primer día del RIPS (`_primera_soat or _primera_del_rips`), y ese ya trae la misma fecha
  desde la etapa;
- **la fecha límite del anexo** y **el RIPS del plan ya leído** no tenían una prueba que los
  cuidara a través de `analizar`. Estas dos los dejan fijos.
"""

from __future__ import annotations

from datetime import date

import pytest


@pytest.mark.asyncio
async def test_sin_rips_la_radicacion_de_marzo_descarta_el_anexo_de_la_1885(monkeypatch):
    """Sin la fecha del servicio, la radicación del formulario queda como fecha límite: el
    servicio no pudo ser después (revisión del 29-09). Radicada el 10-03-2026, el servicio
    fue antes del 1 de abril, cuando el Anexo Técnico 1 de la Resolución 1885 de 2024 todavía
    no regía. El texto del 17-09 no se usa y escribe la IA, diciendo por qué."""
    from tests.test_services.test_la_factura_de_compra_del_17_09 import FMO01718, _motor

    resultado, llamadas = await _motor(
        monkeypatch, FMO01718, sin_rips=True, fecha_radicacion=date(2026, 3, 10)
    )
    assert llamadas, "radicada el 10-03, el anexo de la 1885 no regía: escribe la IA"
    assert any("la factura se radicó el 10-03-2026" in c for c in resultado.correcciones or [])


def test_el_rips_del_plan_de_beneficios_se_lee_una_sola_vez(monkeypatch):
    """La N01 de la batería b5dd0fd1 (una glosa CO de FAMISANAR), sin RIPS, con un escrito
    que nombra el plan de beneficios. La etapa 2 ya fue a buscar el primer día de atención al
    RIPS y no lo halló (`_rips_del_plan_leido`). Más abajo, para el aviso del año del plan,
    `analizar` no lo vuelve a leer: el RIPS está en el servidor de radicación, y leerlo dos
    veces es esperar dos veces por lo mismo."""
    import app.services.glosa_service as gs
    from tests.test_services.test_bateria_b5dd_citas import (
        _ESCRITO_N01_CON_EL_PLAN,
        _FALTA_EL_ANIO,
        _motor,
    )

    original = gs._primera_fecha_del_rips
    lecturas: list[object] = []

    def _contando(data):
        lecturas.append(data)
        return original(data)

    monkeypatch.setattr(gs, "_primera_fecha_del_rips", _contando)
    r, _ = _motor(monkeypatch, "N01", [_ESCRITO_N01_CON_EL_PLAN])
    assert _FALTA_EL_ANIO in (r.faltan_datos or []), "el aviso del año tiene que salir"
    assert len(lecturas) == 1, f"el RIPS del plan se leyó {len(lecturas)} veces"
