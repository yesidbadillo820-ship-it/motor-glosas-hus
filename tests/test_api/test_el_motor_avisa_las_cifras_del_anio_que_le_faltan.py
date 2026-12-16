"""El año nuevo sin su salario mínimo o su UVB: el motor lo dice en pantalla (P-326).

POR QUÉ EXISTE (15-12-2026). El SMLMV de cada año lo fija un decreto a fin de diciembre
y la UVB una resolución del Ministerio de Hacienda. El motor no puede tenerlos antes, y
no los inventa. Hasta hoy nada avisaba cuando el año cambiaba sin ellos. Ahora:

- la franja de arriba de la página (GET /health, `banner`) lo dice;
- Inicio, en la página nueva (GET /health/detail, `cifras_del_anio`), también;
- con las dos cifras cargadas no dice nada, y el aviso de capacitación sigue igual.

Las fechas van fijas: la prueba no depende del día en que corre (las del 14-12-2026
enseñaron que una prueba con la fecha de hoy se cae sola cuando cambia el año).
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.models.db import UsuarioRecord
from app.services import uvb

RAIZ = Path(__file__).resolve().parents[2]
#: El primer año que todavía no tiene cifras: hoy 2027. Cuando se carguen, pasa al siguiente.
SIN_CIFRAS = max(max(uvb.SMLMV_POR_VIGENCIA), max(uvb.UVB_POR_VIGENCIA)) + 1
CON_CIFRAS = max(set(uvb.SMLMV_POR_VIGENCIA) & set(uvb.UVB_POR_VIGENCIA))


def _hoy_en(anio: int, monkeypatch) -> None:
    class Fija(date):
        @classmethod
        def today(cls):
            return cls(anio, 1, 15)

    monkeypatch.setattr(uvb, "date", Fija)


def test_un_anio_con_sus_dos_cifras_no_avisa_nada():
    assert uvb.cifras_que_faltan(CON_CIFRAS) == []
    assert uvb.aviso_de_las_cifras_del_anio(date(CON_CIFRAS, 12, 15)) == ""


def test_el_anio_nuevo_sin_cifras_lo_dice_con_su_anio():
    aviso = uvb.aviso_de_las_cifras_del_anio(date(SIN_CIFRAS, 1, 2))
    assert aviso == (
        f"Falta cargar en el motor el salario mínimo (SMLMV) y la UVB de {SIN_CIFRAS}. "
        f"Mientras tanto, revise a mano toda liquidación de servicios de {SIN_CIFRAS}."
    )


def test_si_solo_falta_una_nombra_solo_esa(monkeypatch):
    monkeypatch.setitem(uvb.SMLMV_POR_VIGENCIA, SIN_CIFRAS, 1)
    assert uvb.cifras_que_faltan(SIN_CIFRAS) == ["la UVB"]
    assert uvb.aviso_de_las_cifras_del_anio(date(SIN_CIFRAS, 3, 1)).startswith(
        f"Falta cargar en el motor la UVB de {SIN_CIFRAS}."
    )


def test_cifras_del_anio_trae_el_anio_lo_que_falta_y_el_aviso():
    d = uvb.cifras_del_anio(date(SIN_CIFRAS, 1, 2))
    assert d["anio"] == SIN_CIFRAS
    assert d["faltan"] == ["el salario mínimo (SMLMV)", "la UVB"]
    assert d["aviso"].startswith("Falta cargar en el motor")
    assert uvb.cifras_del_anio(date(CON_CIFRAS, 6, 1))["aviso"] == ""


@pytest.fixture
def cliente():
    from app.api.deps import get_usuario_actual
    from app.main import app

    app.dependency_overrides[get_usuario_actual] = lambda: UsuarioRecord(
        id=1, email="admin@hus.gov.co", rol="SUPER_ADMIN", activo=1
    )
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def test_la_franja_de_arriba_lo_dice_en_enero_sin_cifras(cliente, monkeypatch):
    import app.api.routers.health as health

    monkeypatch.setattr(health.cfg, "banner_capacitacion", "")
    _hoy_en(SIN_CIFRAS, monkeypatch)
    banner = cliente.get("/health").json()["banner"]
    assert banner.startswith(
        f"Falta cargar en el motor el salario mínimo (SMLMV) y la UVB de {SIN_CIFRAS}."
    )


def test_con_las_cifras_la_franja_queda_como_estaba(cliente, monkeypatch):
    import app.api.routers.health as health

    monkeypatch.setattr(health.cfg, "banner_capacitacion", "")
    _hoy_en(CON_CIFRAS, monkeypatch)
    assert cliente.get("/health").json()["banner"] == ""
    monkeypatch.setattr(health.cfg, "banner_capacitacion", "  Capacitación a las 3 p. m.  ")
    assert cliente.get("/health").json()["banner"] == "Capacitación a las 3 p. m."


def test_el_aviso_de_capacitacion_y_el_de_las_cifras_van_juntos(cliente, monkeypatch):
    import app.api.routers.health as health

    monkeypatch.setattr(health.cfg, "banner_capacitacion", "Capacitación a las 3 p. m.")
    _hoy_en(SIN_CIFRAS, monkeypatch)
    banner = cliente.get("/health").json()["banner"]
    assert banner.startswith("Capacitación a las 3 p. m. · Falta cargar en el motor")


def test_health_detail_trae_las_cifras_del_anio(cliente, monkeypatch):
    _hoy_en(SIN_CIFRAS, monkeypatch)
    d = cliente.get("/health/detail").json()["cifras_del_anio"]
    assert d["anio"] == SIN_CIFRAS
    assert d["faltan"] == ["el salario mínimo (SMLMV)", "la UVB"]
    assert d["aviso"].startswith("Falta cargar en el motor")


def test_inicio_de_la_pagina_nueva_muestra_el_aviso():
    js = (RAIZ / "static" / "v2" / "v2-inicio.js").read_text(encoding="utf-8")
    assert 'id="ini-sin-cifras"' in js
    assert "cifras_del_anio" in js
    assert "cifras.aviso" in js, "solo se muestra cuando el motor manda un aviso"


def test_la_pagina_vieja_pinta_el_banner_que_manda_health():
    html = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
    assert "fetch('/health'" in html
    assert "_mostrarBannerCapacitacion(d.banner)" in html
