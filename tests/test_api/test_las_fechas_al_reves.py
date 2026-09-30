"""Caso 3 de la prueba del auditor (30-09-2026): las fechas al revés.

Yesid probó una ratificación con F. Radicación 20/09/2026 y F. Recepción
05/07/2026, al revés a propósito. El motor la rechazó bien —una glosa no se
recibe antes de radicar la factura—, pero la pantalla mostró:

    «1 validation error for GlosaInput Value error, fecha_recepcion no puede
     ser anterior a fecha_radicacion [type=value_error, input_value={'eps':
     'AXA COLPATRIA SE...nativo_soportes': False}, input_type=dict] For
     further information visit https://errors.pydantic.dev/2.13/v/value_error»

En inglés, con los nombres internos de los campos y con parte de lo que se
escribió en el formulario. Ahora dice qué pasó, con las dos fechas, y en qué
campos mirar.
"""

from __future__ import annotations

from datetime import date
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api import deps
from app.api.routers.analizar import _mensaje_de_validacion
from app.database import Base, get_db
from app.main import app
from app.models.schemas import GlosaInput

GLOSA = (
    "CL0101 - El cargo por estancia sea en observación de urgencias o habitación, que viene "
    "relacionado en los soportes de la factura de venta en salud no es pertinente - CUPS "
    "129A02H - INTERNACION ADULTOS COMPLEJIDAD ALTA HABITACION MULTIPLE - Valor objetado: "
    "$ 920.000 - SE RATIFICA."
)
_TECNICO = ("validation error", "GlosaInput", "input_value", "pydantic", "type=", "fecha_")


def _error_de(**campos) -> ValidationError:
    base = {"eps": "AXA COLPATRIA SEGUROS", "etapa": "RATIFICACION", "tabla_excel": GLOSA}
    with pytest.raises(ValidationError) as exc:
        GlosaInput(**{**base, **campos})
    return exc.value


class TestElMensaje:
    def test_las_fechas_al_reves_se_dicen_en_palabras_del_auditor(self):
        e = _error_de(fecha_radicacion=date(2026, 9, 20), fecha_recepcion=date(2026, 7, 5))
        msg = _mensaje_de_validacion(e)
        assert "05/07/2026" in msg and "20/09/2026" in msg
        assert "recepción de la glosa" in msg and "radicación de la factura" in msg
        assert "Revise F. Radicación y F. Recepción" in msg
        for tecnico in _TECNICO:
            assert tecnico not in msg, f"se coló «{tecnico}»"

    def test_no_repite_lo_escrito_en_el_formulario(self):
        e = _error_de(fecha_radicacion=date(2026, 9, 20), fecha_recepcion=date(2026, 7, 5))
        assert "AXA COLPATRIA" not in _mensaje_de_validacion(e)
        assert "129A02H" not in _mensaje_de_validacion(e)

    def test_otro_campo_dice_cual_revisar(self):
        e = _error_de(eps="X")
        assert _mensaje_de_validacion(e) == "Revise el campo «EPS / Entidad pagadora»."

    def test_un_error_que_no_es_de_validacion(self):
        msg = _mensaje_de_validacion(RuntimeError("algo interno"))
        assert "algo interno" not in msg
        assert "Revise los campos" in msg

    def test_las_fechas_en_orden_siguen_pasando(self):
        GlosaInput(
            eps="AXA COLPATRIA SEGUROS",
            etapa="RATIFICACION",
            tabla_excel=GLOSA,
            fecha_radicacion=date(2026, 7, 5),
            fecha_recepcion=date(2026, 9, 20),
        )


class _ServicioCentinela:
    def __init__(self):
        self.llamado = False

    async def analizar(self, *a, **kw):  # pragma: no cover - no debe llegar
        self.llamado = True
        raise AssertionError("con las fechas al revés no se llama a la IA")


@pytest.fixture
def cliente():
    from app.api.routers.analizar import get_glosa_service

    eng = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    sesion = sessionmaker(bind=eng)()
    auditor = SimpleNamespace(email="auditor@hus.gov.co", rol="AUDITOR", nombre="A", activo=1)
    centinela = _ServicioCentinela()
    app.dependency_overrides[get_db] = lambda: sesion
    app.dependency_overrides[deps.get_usuario_actual] = lambda: auditor
    app.dependency_overrides[deps.get_auditor_o_superior] = lambda: auditor
    app.dependency_overrides[get_glosa_service] = lambda: centinela
    try:
        yield TestClient(app), centinela
    finally:
        for dep in (
            get_db,
            deps.get_usuario_actual,
            deps.get_auditor_o_superior,
            get_glosa_service,
        ):
            app.dependency_overrides.pop(dep, None)
        sesion.close()
        eng.dispose()


def test_la_pantalla_recibe_el_mensaje_limpio(cliente):
    """El endpoint de verdad: 422, el mensaje en español y sin llamar a la IA."""
    http, centinela = cliente
    r = http.post(
        "/analizar",
        data={
            "eps": "AXA COLPATRIA SEGUROS S.A. SOAT UVB",
            "etapa": "RATIFICACION",
            "tabla_excel": GLOSA,
            "numero_factura": "HUS0000999903",
            "valor_aceptado": "0",
            "fecha_radicacion": "2026-09-20",
            "fecha_recepcion": "2026-07-05",
        },
    )
    assert r.status_code == 422, r.text
    detalle = r.json()["detail"]
    assert "05/07/2026" in detalle and "20/09/2026" in detalle
    for tecnico in _TECNICO:
        assert tecnico not in detalle, f"se coló «{tecnico}»"
    assert centinela.llamado is False
