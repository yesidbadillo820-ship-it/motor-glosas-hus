"""P-159 (09-12-2026): los PDF de la factura en Y: no los abre el usuario de consulta.

Yesid, al contestar el informe de decisiones pendientes (G-73): «B: confirmo todas». La
propuesta era: «el usuario de consulta (VIEWER) no los abre, y gestores y coordinación
siguen igual, con la auditoría». Hasta hoy `/soportes-auto/archivo` y
`/soportes-auto/factura/{numero}` los abría cualquiera con sesión.

Lo que se cuida: el de consulta recibe 403 con el motivo en claro, antes de que el motor
busque nada; los demás pasan la puerta.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_usuario_actual
from app.api.routers import soportes
from app.models.db import UsuarioRecord


def _cliente(rol: str):
    from app.main import app

    usuario = UsuarioRecord(
        id=1, email=f"{rol.lower()}@ejemplo.test", nombre=rol, rol=rol, activo=1
    )
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    return app


@pytest.fixture
def limpiar():
    yield
    from app.main import app

    app.dependency_overrides.clear()


@pytest.mark.parametrize(
    "ruta",
    ["/soportes-auto/factura/HUS0000990001", "/soportes-auto/archivo?factura=HUS1&nombre=HEV.pdf"],
)
def test_el_de_consulta_no_los_abre(limpiar, ruta):
    with TestClient(_cliente("VIEWER")) as c:
        r = c.get(ruta)
    assert r.status_code == 403
    assert r.json()["detail"] == soportes.NO_LOS_ABRE_CONSULTA
    assert "usuario de consulta" in r.json()["detail"]


@pytest.mark.parametrize("rol", ["AUDITOR", "COORDINADOR", "SUPER_ADMIN"])
def test_quien_trabaja_la_glosa_pasa_la_puerta(rol):
    usuario = UsuarioRecord(id=1, email="x@ejemplo.test", nombre="X", rol=rol, activo=1)
    assert soportes.quien_abre_soportes(usuario) is usuario


def test_las_dos_rutas_usan_la_misma_puerta():
    from app.main import app

    puertas = {}
    for ruta in app.routes:
        if getattr(ruta, "path", "") in (
            "/soportes-auto/archivo",
            "/soportes-auto/factura/{numero}",
        ):
            dependencias = [d.call for d in ruta.dependant.dependencies]
            puertas[ruta.path] = soportes.quien_abre_soportes in dependencias
    assert puertas == {"/soportes-auto/archivo": True, "/soportes-auto/factura/{numero}": True}
