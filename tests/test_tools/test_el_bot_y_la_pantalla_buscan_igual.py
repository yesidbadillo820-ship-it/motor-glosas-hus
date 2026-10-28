"""El bot del Dispensario y «Analizar glosa» buscan el soporte con el MISMO código.

27-10-2026 (MP-13). La búsqueda de P-117 (el título del documento página por
página, el CUPS, el tipo de archivo de la Res. 2284/2023) vivía en
`tools/glosas_dispensario`. Pasó a `app/services/ubicacion_soportes.py` para que
la pantalla la use sin copiarla: `app/` no puede importar `tools/`. El bot la
importa de ahí, con su catálogo, y da lo mismo que antes (sus pruebas,
`test_el_soporte_se_nombra_con_su_pagina.py` y `test_diagnosticar_soportes.py`,
pasan sin tocarlas). Esta prueba vigila que sigan siendo el mismo objeto: una
copia se desactualiza en silencio, y entonces la pantalla citaría una página
que el bot no cita.
"""

from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools" / "glosas_dispensario"))

import glosa_motor as gm  # noqa: E402
import ubicar_pruebas as up  # noqa: E402

from app.services import ubicacion_soportes as us  # noqa: E402


def test_el_catalogo_del_bot_es_el_de_app():
    assert gm.TERMINOS_DE_LOS_DOCUMENTOS is us.TERMINOS_DE_LOS_DOCUMENTOS
    assert gm.PREFIJOS_DE_LOS_DOCUMENTOS is us.PREFIJOS_DE_LOS_DOCUMENTOS
    assert gm.DOCUMENTOS_QUE_INVOCA["SOPORTE"] == (us.SOPORTE_GENERICO, True)
    assert gm.DOCUMENTOS_QUE_INVOCA["SOPORTE"][0] is us.SOPORTE_GENERICO


def test_la_busqueda_del_bot_es_la_de_app():
    assert up.leer_pdfs is us.leer_pdfs
    assert up.como_se_hallo is us.como_se_hallo
    assert up.prefijo_del_archivo is us.prefijo_del_archivo
    assert up.vale_por_el_archivo is us.vale_por_el_archivo
    assert up.ubicar_en_los_pdf is us.ubicar_en_los_pdf


def test_la_pantalla_tiene_los_documentos_del_bot_con_los_mismos_titulos():
    for documento, terminos in us.TERMINOS_DE_LOS_DOCUMENTOS.items():
        assert us.DOCUMENTOS_DE_LA_PANTALLA[documento] is terminos


def test_el_bot_sigue_con_sus_titulos_y_no_con_los_de_la_pantalla():
    """Con los títulos de la pantalla (EPICRISIS, CONSENTIMIENTO…), la regla
    del tipo de archivo descartaría páginas que el bot hoy acepta."""
    assert us.vale_por_el_archivo.__defaults__ == (us.TITULOS_DEL_DISPENSARIO,)
    assert "LA EPICRISIS" not in us.TITULOS_DEL_DISPENSARIO
    assert "LA EPICRISIS" in us.TITULOS_DE_LA_PANTALLA


def test_el_modulo_de_app_sigue_liviano_para_el_bot():
    """El bot corre con el `py` del PC: el módulo no arrastra el motor web."""
    import ast

    arbol = ast.parse((RAIZ / "app" / "services" / "ubicacion_soportes.py").read_text("utf-8"))
    de_arriba = {(n.module or "") for n in arbol.body if isinstance(n, ast.ImportFrom)} | {
        a.name for n in arbol.body if isinstance(n, ast.Import) for a in n.names
    }
    for pesado in ("pydantic", "app.models.schemas", "app.services.catalogo_glosas"):
        assert pesado not in de_arriba
    assert "app.services.soportes_autodiscovery_service" not in de_arriba
