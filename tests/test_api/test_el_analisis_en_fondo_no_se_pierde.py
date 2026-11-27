"""El análisis en segundo plano no se pierde (24-11-2026, revisión del código).

`asyncio.create_task` sin guardar la tarea: el bucle solo guarda referencias
débiles, y la documentación de Python advierte que una tarea así puede desaparecer
a mitad de camino. El análisis de «Analizar glosa» corre así
(`_correr_analisis_en_fondo`), y una tarea perdida deja el análisis «en curso» sin
terminar.
"""

from __future__ import annotations

import asyncio
import inspect

from app.api.routers import analizar


def test_la_tarea_queda_guardada_mientras_corre_y_sale_al_terminar():
    async def _guion():
        listo = asyncio.Event()

        async def trabajo():
            await listo.wait()
            return "hecho"

        tarea = analizar.lanzar_en_fondo(trabajo())
        assert tarea in analizar._TAREAS_EN_FONDO
        listo.set()
        assert await tarea == "hecho"
        await asyncio.sleep(0)
        assert tarea not in analizar._TAREAS_EN_FONDO

    asyncio.run(_guion())


def test_el_analisis_en_fondo_se_lanza_con_la_tarea_guardada():
    fuente = inspect.getsource(analizar)
    assert "lanzar_en_fondo(\n        _correr_analisis_en_fondo(" in fuente
    assert "asyncio.create_task(\n        _correr_analisis_en_fondo(" not in fuente
