"""Golden set de CALIDAD — corre en CI en cada cambio.

Evalúa el pipeline determinista del motor (detectores + sanitizers, SIN
LLM) sobre casos reales auditados. Si un cambio rompe la detección de EPS,
sub-conceptos, complejidad, sanciones, contratos, o reintroduce un bug de
placeholders ya corregido, este test FALLA — atrapando la regresión de
calidad antes de producción.

Cada criterio es un test parametrizado individual para que el reporte de
CI muestre EXACTAMENTE qué criterio falló y en qué caso.
"""

from __future__ import annotations

import re

import pytest

from tests.golden.evaluador import cargar_casos, evaluar_todo

_REPORTE = evaluar_todo()


def test_golden_set_sin_fallos():
    """El golden set completo debe pasar al 100%."""
    fallos = _REPORTE["fallidos"]
    detalle = "\n".join(
        f"  [{f['caso']}] {f['criterio']}: {f['detalle']}" for f in _REPORTE["fallos"]
    )
    assert fallos == 0, (
        f"{fallos}/{_REPORTE['total_criterios']} criterios de calidad fallaron:\n{detalle}"
    )


def test_golden_set_cobertura_minima():
    """Sanity: el golden set debe evaluar una cantidad mínima de criterios
    (si baja mucho, alguien borró casos sin querer)."""
    # 06-08-2026: subió de 30 a 60 al entrar los casos reales de las dos
    # tandas de prueba del hospital. Si baja, alguien borró casos.
    # 21-09-2026 (Fase 0): subió a 250 al entrar los PAPELES REALES — los 22
    # escritos que el motor produjo para las facturas HUS0000549506 y
    # HUS0000468334, capturados del PDF con tools/grabar_caso_real.py. Cada
    # factura que se trabaje de verdad se graba y queda acá: se prueba gratis,
    # sin llamar a la IA, para siempre.
    assert _REPORTE["total_criterios"] >= 250


def _ids_criterios():
    """Genera (caso_id, indice, criterio_nombre) para parametrizar."""
    ids = []
    for caso_id, criterios in _REPORTE["detalle_por_caso"].items():
        for i, c in enumerate(criterios):
            ids.append(pytest.param(caso_id, i, id=f"{caso_id}::{c['criterio']}"))
    return ids


@pytest.mark.parametrize("caso_id,indice", _ids_criterios())
def test_criterio_individual(caso_id: str, indice: int):
    """Un test por criterio — el nombre del test dice qué validó."""
    criterio = _REPORTE["detalle_por_caso"][caso_id][indice]
    assert criterio["ok"], f"{caso_id} → {criterio['criterio']}: {criterio['detalle']}"


def test_dataset_bien_formado():
    """El JSON del dataset debe tener la estructura esperada."""
    data = cargar_casos()
    assert "casos_glosa" in data
    assert "dictamenes_con_bugs" in data
    assert len(data["casos_glosa"]) >= 5
    for caso in data["casos_glosa"]:
        assert "id" in caso and "glosa" in caso and "criterios" in caso
    for caso in data["dictamenes_con_bugs"]:
        assert "id" in caso and "dictamen_sucio" in caso and "aplicar" in caso


def test_los_papeles_reales_estan_bien_guardados():
    """Los escritos que el motor produjo de verdad, con su identificación."""
    data = cargar_casos()
    papeles = data.get("papeles_reales", [])
    assert len(papeles) >= 20, "Alguien borró papeles reales del juego dorado."
    ids = [p["id"] for p in papeles]
    assert len(ids) == len(set(ids)), "Hay papeles con el mismo identificador."
    for p in papeles:
        assert re.fullmatch(r"[A-Za-z0-9_]+", p["id"]), f"Id con caracteres raros: {p['id']}"
        assert p.get("texto", "").strip(), f"{p['id']} quedó sin texto."
        assert p.get("fuente"), f"{p['id']} no dice de qué PDF salió."


def test_ningun_papel_real_lleva_datos_del_paciente():
    """El juego dorado se versiona en el repositorio: el nombre del paciente
    se reemplaza al grabar. Si alguna vez entra uno, esta prueba lo dice."""
    for p in cargar_casos().get("papeles_reales", []):
        for m in re.finditer(r"DEFENSA\s+T[ÉE]CNICA:\s*(.+)", p.get("texto", "")):
            nombre = m.group(1).split("$")[0].strip()
            assert nombre == "<PACIENTE>", (
                f"{p['id']} tiene un nombre de paciente versionado: «{nombre[:40]}»"
            )
        # 01-12-2026: el papel radicable de hoy lo trae en su propio renglón, «Paciente
        # <nombre>» (HUS0000577180).
        for m in re.finditer(r"^Paciente\s+(.+?)\s*$", p.get("texto", ""), re.MULTILINE):
            assert m.group(1) == "<PACIENTE>", (
                f"{p['id']} tiene un nombre de paciente versionado: «{m.group(1)[:40]}»"
            )
