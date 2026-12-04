"""El radicado no lleva el «_x000D_» de Excel (30-11-2026).

En la HUS0000577048 (PPL) el radicado quedó guardado como
«VCO-FIDUPREVISORA-2024-R1-18931_x000D_», y así salía en el encabezado del
dictamen y en el PDF que va a la entidad. El «_x000D_» es como Excel guarda un
salto de línea dentro de una celda. La importación del libro se lo quitaba a los
textos (`_fix_mojibake`), pero no al radicado.

Aquí se prueba que la importación lo quita y que al arrancar se limpian los que
ya estaban guardados, sin tocar nada más.
"""

from __future__ import annotations

import pytest
from openpyxl import Workbook

from app.models.db import GlosaRecord
from app.services.recepcion_service import (
    RecepcionService,
    limpiar_radicados_guardados,
    sin_marcas_de_excel,
)
from tests.test_services.test_recepcion_service import _bytes_wb, _hoja_inicial

RADICADO = "VCO-FIDUPREVISORA-2024-R1-18931"


@pytest.fixture
def db():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from app.database import Base

    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()


@pytest.mark.parametrize(
    "crudo",
    [
        f"{RADICADO}_x000D_",
        f"{RADICADO}_x000d_",
        f"{RADICADO}_x000D_\n",
        f" {RADICADO} _x000A_",
    ],
)
def test_la_marca_se_quita_y_lo_demas_queda_igual(crudo):
    assert sin_marcas_de_excel(crudo) == RADICADO


def test_sin_marca_o_vacio_no_cambia():
    assert sin_marcas_de_excel(RADICADO) == RADICADO
    assert sin_marcas_de_excel("") == ""
    assert sin_marcas_de_excel(None) == ""
    # Un «x000» que no es la marca completa no se toca.
    assert sin_marcas_de_excel("RAD-x000D-1") == "RAD-x000D-1"


def _libro_con_radicado(radicado: str, referencia: str = "") -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "INICIAL"
    _hoja_inicial(
        ws,
        [
            [
                "EQUIPO ASEGURADORAS",
                "10/11/2026",
                "04/11/2026",
                "10/11/2026",
                "10/11/2026",
                "C24011 - FIDEICOMISOS PATRIMONIOS AUTONOMOS FIDUCIARIA LA PREVISORA S.A. PPL 2024",
                "HUS0000577048",
                "198357",
                5791295,
                "24/11/2026",
                "N",
                6,
                radicado,
                referencia,
                "",
                "TECNICO",
                "Medico",
                "",
            ]
        ],
    )
    return _bytes_wb(wb)


def test_la_importacion_guarda_el_radicado_limpio(db):
    r = RecepcionService(db).procesar_excel(
        _libro_con_radicado(f"{RADICADO}_x000D_", "REF 1_x000D_")
    )
    assert r.errores == []
    g = db.query(GlosaRecord).filter(GlosaRecord.factura == "HUS0000577048").one()
    assert g.numero_radicado == RADICADO
    assert g.radicado_info == RADICADO
    assert g.referencia == "REF 1"


def test_al_arrancar_se_limpian_los_que_ya_estaban(db):
    sucia = GlosaRecord(
        eps="PPL",
        factura="HUS0000577048",
        numero_radicado=f"{RADICADO}_x000D_",
        radicado_info=f"{RADICADO}_x000D_",
        referencia="_x000D_",
    )
    limpia = GlosaRecord(eps="PPL", factura="HUS0000577320", numero_radicado=RADICADO)
    db.add_all([sucia, limpia])
    db.commit()

    assert limpiar_radicados_guardados(db) == 1
    db.commit()
    db.refresh(sucia)
    db.refresh(limpia)
    assert sucia.numero_radicado == RADICADO
    assert sucia.radicado_info == RADICADO
    # Lo que era solo la marca queda vacío, no con un espacio.
    assert sucia.referencia is None
    assert limpia.numero_radicado == RADICADO
    # La segunda vez no encuentra nada.
    assert limpiar_radicados_guardados(db) == 0


def test_el_arranque_llama_la_limpieza():
    from pathlib import Path

    ciclo = (Path(__file__).resolve().parents[2] / "app" / "arranque" / "ciclo.py").read_text(
        encoding="utf-8"
    )
    bloque = ciclo[ciclo.index("limpiar_radicados_guardados") :][:400]
    assert "limpias = limpiar_radicados_guardados(db)" in bloque
    assert "db.commit()" in bloque
