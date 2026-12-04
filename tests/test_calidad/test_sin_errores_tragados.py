"""Guardia: ningún except mudo nuevo sin su aviso o sin su razón escrita.

POR QUÉ EXISTE (A5 del plan del fin de semana, 27-11-2026). A1 contó los sitios donde
el código atrapa un error y lo calla (`tools/radiografia_errores.py`). A2, A3 y A4
arreglaron los que decidían si una glosa quedaba radicada, si un dictamen salía
completo o si el arranque decía lo que no cargó. Esta prueba cuida que no vuelvan:

- un except mudo que es de adorno pasa, si dice su razón en el mismo except o en su
  primera línea: `pass  # adorno: si falla, no pasa nada (cerrar el navegador)`;
- los que ya estaban y nadie ha revisado están en `errores_tragados_conocidos.json`,
  contados por función (las líneas se corren con cualquier cambio de arriba);
- cualquier otro except mudo hace fallar la prueba. Se arregla con un aviso
  (`logger.warning(...)`) o, si de verdad no importa, con su `# adorno: <razón>`.

La lista conocida solo baja. Se rehace con
`python tools/radiografia_errores.py --lista-conocida tests/test_calidad/errores_tragados_conocidos.json`
cuando se revisaron algunos, nunca para esconder uno nuevo.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
CONOCIDOS = Path(__file__).with_name("errores_tragados_conocidos.json")
sys.path.insert(0, str(RAIZ / "tools"))

import radiografia_errores as rx  # noqa: E402


def nuevos(hoy: dict[str, int], conocidos: dict[str, int]) -> dict[str, int]:
    """Las funciones con más except mudos sin razón de los que la lista conoce."""
    return {k: n - conocidos.get(k, 0) for k, n in hoy.items() if n > conocidos.get(k, 0)}


@pytest.fixture(scope="module")
def hallados():
    return rx.radiografia(RAIZ)


def test_no_hay_except_mudos_nuevos(hallados):
    conocidos = json.loads(CONOCIDOS.read_text(encoding="utf-8"))
    sobran = nuevos(rx.sin_razon_por_funcion(hallados), conocidos)
    donde = [
        f"{t.archivo}:{t.linea} ({t.funcion})"
        for t in hallados
        if t.razon is None and f"{t.archivo}::{t.funcion}" in sobran
    ]
    assert not sobran, (
        "Hay except mudos nuevos (atrapan un error y no hacen nada que se vea). Póngales "
        "su aviso (logger.warning) o, si de verdad no importa, «# adorno: <razón>»: "
        + "; ".join(donde)
    )


def test_cada_adorno_dice_por_que(hallados):
    """«# adorno:» sin nada después no explica nada."""
    vacios = [
        f"{t.archivo}:{t.linea}" for t in hallados if t.razon is not None and len(t.razon) < 8
    ]
    assert not vacios, f"«# adorno:» sin su razón: {vacios}"


def test_la_lista_conocida_no_tiene_lo_que_ya_se_arreglo(hallados):
    """Si una función ya no tiene except mudos sin razón, sale de la lista (la lista solo baja)."""
    conocidos = json.loads(CONOCIDOS.read_text(encoding="utf-8"))
    hoy = rx.sin_razon_por_funcion(hallados)
    de_mas = sorted(k for k in conocidos if k not in hoy)
    assert not de_mas, (
        "Estas funciones ya no tienen except mudos sin razón: quítelas de la lista "
        f"(o rehágala con --lista-conocida): {de_mas[:20]}"
    )


# ── La guardia de verdad atrapa uno nuevo ───────────────────────────────


def _repo(tmp_path: Path, cuerpo: str) -> Path:
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "nuevo.py").write_text(
        "def subir(p):\n    try:\n        p.subir()\n    except Exception:\n" + cuerpo,
        encoding="utf-8",
    )
    return tmp_path


def test_un_except_pass_nuevo_la_hace_fallar(tmp_path):
    hoy = rx.sin_razon_por_funcion(rx.radiografia(_repo(tmp_path, "        pass\n")))
    assert nuevos(hoy, {}) == {"app/nuevo.py::subir": 1}


def test_con_su_razon_de_adorno_pasa(tmp_path):
    raiz = _repo(tmp_path, "        pass  # adorno: si falla, no pasa nada (es un ejemplo)\n")
    hallados = rx.radiografia(raiz)
    assert nuevos(rx.sin_razon_por_funcion(hallados), {}) == {}
    assert hallados[0].razon == "si falla, no pasa nada (es un ejemplo)"


def test_con_su_aviso_ya_no_es_mudo(tmp_path):
    raiz = _repo(tmp_path, "        print('no se pudo subir')\n")
    assert rx.radiografia(raiz) == []
