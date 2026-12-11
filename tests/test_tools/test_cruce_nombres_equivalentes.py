"""El cruce contra el DGH conoce los nombres equivalentes que aprobó Yesid (P-16, 09-12-2026).

LA PREGUNTA (P-16, 14-09-2026). SODIO CLORURO = SOLUCIÓN SALINA, PARACETAMOL =
ACETAMINOFÉN, METAMIZOL = DIPIRONA y COLECALCIFEROL = VITAMINA D3: la entidad escribe uno
y el DGH el otro. Sin una lista, esos casos quedaban en MEDIA o en REVISAR. Es
información del hospital y cambia el motor común.

LO QUE SE DECIDIÓ. Yesid, 09-12-2026 (G-73): «E: de acuerdo con la propuesta de cada
una». P-16: se crea la lista con esas cuatro y las que él agregue, solo con las parejas
que él apruebe.

LO QUE HACE. La normalización de nombres del motor común (`norm_desc`) cambia el nombre
de la derecha por el de la izquierda, del lado de la entidad y del lado del DGH. Así el
mismo medicamento con su otro nombre cruza por el nombre, como si fuera el mismo. Ninguna
pareja más entra sin su aprobación: una prueba cuenta las cuatro.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

_TOOLS = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS))

import _cruce_dgh as cd  # noqa: E402


def _linea(codigo, descripcion, cant, valor):
    return cd.LineaDgh(
        codigo=codigo,
        descripcion=descripcion,
        desc_cups="",
        nombre_med="",
        cups="",
        cod_med="",
        centro="URGENCIAS",
        cant=cant,
        valor=valor,
    )


def test_son_las_cuatro_que_aprobo_yesid():
    """Una pareja nueva entra solo con su aprobación: si esta prueba cambia, que sea
    porque Yesid aprobó la nueva, con su fecha en el registro."""
    assert cd.NOMBRES_EQUIVALENTES == (
        ("SODIO CLORURO", "SOLUCION SALINA"),
        ("PARACETAMOL", "ACETAMINOFEN"),
        ("METAMIZOL", "DIPIRONA"),
        ("COLECALCIFEROL", "VITAMINA D3"),
    )


@pytest.mark.parametrize(
    "entidad,dgh",
    [
        ("SOLUCIÓN SALINA 0,9% X 500 ML", "SODIO CLORURO 0,9% X 500 ML"),
        ("Acetaminofén 500 mg tableta", "PARACETAMOL 500 MG TABLETA"),
        ("DIPIRONA 1 G / 2 ML AMPOLLA", "METAMIZOL 1 G / 2 ML AMPOLLA"),
        ("VITAMINA D3 1000 UI CAPSULA", "COLECALCIFEROL 1000 UI CAPSULA"),
    ],
)
def test_los_dos_nombres_quedan_iguales(entidad, dgh):
    assert cd.norm_desc(entidad) == cd.norm_desc(dgh)


@pytest.mark.parametrize(
    "texto",
    [
        "VITAMINA D3X 100",  # otra palabra: no es «VITAMINA D3»
        "SOLUCION SALINAS",
        "ACETAMINOFENO",
        "SOLUCION HARTMANN",
    ],
)
def test_solo_cambia_la_palabra_completa(texto):
    assert cd.norm_desc(texto) == " ".join(texto.split())


def test_el_cruce_resuelve_por_el_nombre_lo_que_antes_quedaba_en_duda():
    """Dos renglones de la factura con el mismo valor: sin la lista, el nombre de la
    entidad (ACETAMINOFEN) no se parecía a ninguno y el valor no desempata. Con la
    lista, el nombre es el mismo y cruza con ALTA."""
    lineas = [
        _linea("M100", "PARACETAMOL 500 MG TABLETA", 10, 3000),
        _linea("M300", "LOSARTAN 50 MG TABLETA", 10, 3000),
    ]
    cruce = cd.resolver_servicio(
        lineas,
        descripcion="ACETAMINOFEN 500 MG TABLETA",
        valor=3000,
        valor_unitario=300,
        cantidad=10,
    )
    assert cruce.linea is not None and cruce.linea.codigo == "M100"
    assert cruce.confianza == "ALTA"


def test_la_solucion_salina_cruza_con_el_sodio_cloruro():
    lineas = [
        _linea("I200", "SODIO CLORURO 0.9% X 500 ML", 2, 8000),
        _linea("I300", "LACTATO DE RINGER X 500 ML", 2, 8000),
    ]
    cruce = cd.resolver_servicio(
        lineas, descripcion="SOLUCION SALINA 0.9% 500 ML", valor=8000, cantidad=2
    )
    assert cruce.linea is not None and cruce.linea.codigo == "I200"
    assert cruce.confianza == "ALTA"


def test_un_nombre_sin_pareja_no_cruza_por_la_lista():
    """La lista no vuelve iguales dos medicamentos distintos: OMEPRAZOL sigue siendo
    OMEPRAZOL aunque el valor sea el del PARACETAMOL."""
    assert cd.norm_desc("OMEPRAZOL 20 MG") != cd.norm_desc("PARACETAMOL 20 MG")
