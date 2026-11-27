"""Cada archivo de `app/` se deja importar y tiene lo que dice tener.

POR QUÉ EXISTE (B4 del plan del fin de semana, 27-11-2026). El diagnóstico del 27-11
contó 26 archivos de `app/` sin ninguna prueba (en un REPORTE.md que no quedó en el
repositorio). Contando los que ninguna prueba nombra (ni los importa ni escribe su
ruta de módulo), el 27-11 salieron 78, casi todos routers que solo se prueban por su
URL, o que no se prueban.

Una prueba de humo por archivo: se importa sin error, y tiene su pieza principal (su
APIRouter en los routers; alguna función, clase o dato propio en los demás). No prueba que
haga bien su trabajo: prueba que existe, que carga y que no se rompió por un import.
Va con todos los archivos de `app/`, no solo con esos 78: el que se agregue mañana
entra solo.
"""

from __future__ import annotations

import importlib
import inspect
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]


def _modulos() -> list[str]:
    salida = []
    for p in sorted((RAIZ / "app").rglob("*.py")):
        if p.name == "__init__.py" or "__pycache__" in p.parts:
            continue
        salida.append(".".join(p.relative_to(RAIZ).with_suffix("").parts))
    return salida


MODULOS = _modulos()


def test_se_encuentran_los_archivos_de_app():
    assert len(MODULOS) > 100
    assert "app.main" in MODULOS


@pytest.mark.parametrize("modulo", MODULOS)
def test_el_archivo_se_importa_y_tiene_su_pieza_principal(modulo):
    m = importlib.import_module(modulo)
    if modulo.startswith("app.api.routers."):
        from fastapi import APIRouter

        # Casi todos lo llaman `router`; alguno, `stats_router`: vale cualquiera.
        routers = [v for v in vars(m).values() if isinstance(v, APIRouter)]
        assert routers, f"{modulo} no tiene ningún APIRouter"
        return
    publicas = [
        nombre
        for nombre, valor in vars(m).items()
        if not nombre.startswith("_")
        and (inspect.isfunction(valor) or inspect.isclass(valor))
        and getattr(valor, "__module__", "") == modulo
    ]
    constantes = [n for n in vars(m) if n.isupper()]
    assert publicas or constantes, f"{modulo} no define ninguna función, clase ni dato propio"
