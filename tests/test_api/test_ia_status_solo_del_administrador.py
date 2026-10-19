"""El proveedor y el modelo de IA solo los ve el administrador.

Es la regla del 06-10-2026 (bitácora de la estética, etapas 1, 2 y 5). La
revisión en contra del 19-10 encontró el camino lateral: un gestor abría
Ctrl+K → «Estado de IAs» y la pantalla le mostraba «Anthropic Claude…
Modelo: …» con /ia-status/proveedores, y el botón «Ping en vivo» llamaba a
/ia-status/health-check, que además le hace un ping a cada proveedor.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.api.deps import get_usuario_actual
from app.models.db import UsuarioRecord

RAIZ = Path(__file__).resolve().parents[2]


@pytest.fixture
def como(client):
    from app.main import app

    def _pedir(rol: str, ruta: str):
        app.dependency_overrides[get_usuario_actual] = lambda: UsuarioRecord(
            id=991, email=f"{rol.lower()}@hus.gov.co", rol=rol, activo=1
        )
        try:
            return client.get(ruta)
        finally:
            app.dependency_overrides.pop(get_usuario_actual, None)

    return _pedir


@pytest.mark.parametrize("ruta", ["/ia-status/proveedores", "/ia-status/health-check"])
@pytest.mark.parametrize("rol", ["AUDITOR", "COORDINADOR"])
def test_el_gestor_no_ve_el_proveedor(como, rol, ruta):
    assert como(rol, ruta).status_code == 403


def test_el_administrador_si(como):
    r = como("SUPER_ADMIN", "/ia-status/proveedores")
    assert r.status_code == 200
    assert "proveedores" in r.json()


def test_ctrl_k_no_le_ofrece_al_gestor_lo_del_administrador():
    html = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
    for nombre in ("'Diagnóstico del sistema'", "'Estado de IAs'"):
        renglon = next(r for r in html.splitlines() if "{nombre:" + nombre in r)
        assert "soloAdmin:true" in renglon, nombre
    filtro = html.split("function paFilterCmd(){", 1)[1].split("\n}\n", 1)[0]
    assert "(!a.soloAdmin || esAdmin)" in filtro
