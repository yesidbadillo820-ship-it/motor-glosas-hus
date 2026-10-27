"""Las lecciones enseñan el tema antes de practicarlo: si están mal, enseñan mal."""

from __future__ import annotations

import json
from collections import Counter

import pytest

from icfes.dominio import AREAS, ORDEN_AREAS
from icfes.lecciones import (
    LeccionesInvalidas,
    cargar_lecciones,
    resumen_lecciones,
    revisar_lecciones,
)


def _leccion(**cambios):
    """Una lección mínima válida de Matemáticas, para modificar en cada prueba."""
    base = {
        "id": "L-MAT-01",
        "titulo": "Porcentajes",
        "componente": "Numérico-variacional",
        "competencia": "Formulación y ejecución",
        "minutos": 8,
        "gancho": "¿Dos descuentos del 20 % y del 10 % dan 30 %?",
        "idea": "Un porcentaje es una fracción de 100.",
        "explicacion": ["Primer párrafo.", "Segundo párrafo."],
        "ejemplo": {"enunciado": "20 % de 200", "pasos": ["200 × 0,2"], "respuesta": "40"},
        "truco": "Piensa en lo que queda.",
        "errores": ["Sumar descuentos sucesivos."],
        "tarjetas": [
            {"frente": "¿10 % de 50?", "reverso": "5"},
            {"frente": "¿Subir 10 %?", "reverso": "Multiplicar por 1,1"},
            {"frente": "¿Bajar 25 %?", "reverso": "Multiplicar por 0,75"},
        ],
        "chequeo": [
            {
                "pregunta": "¿10 % de 200?",
                "opciones": ["20", "2", "200", "10"],
                "correcta": 0,
                "porque": "El 10 % es la décima parte: 200 entre 10 da 20.",
            },
            {
                "pregunta": "¿Subir 50 % a 100?",
                "opciones": ["150", "50", "105", "200"],
                "correcta": 0,
                "porque": "Subir la mitad es multiplicar por 1,5: 100 × 1,5 = 150.",
            },
        ],
    }
    base.update(cambios)
    return base


def _escribir(tmp_path, lecciones, area="matematicas"):
    carpeta = tmp_path / "lecciones"
    carpeta.mkdir(exist_ok=True)
    (carpeta / f"{area}.json").write_text(
        json.dumps({"area": area, "lecciones": lecciones}, ensure_ascii=False), encoding="utf-8"
    )
    return carpeta


# ------------------------------------------------- las lecciones del repositorio


def test_las_lecciones_del_repositorio_cargan_sin_errores():
    lecciones = cargar_lecciones()
    assert len(lecciones) >= 5 * 6, "se esperan al menos 6 lecciones por área"


def test_las_lecciones_del_repositorio_pasan_su_revision():
    assert revisar_lecciones(cargar_lecciones()) == []


def test_cada_area_tiene_lecciones_de_todos_sus_componentes():
    lecciones = cargar_lecciones()
    for area in ORDEN_AREAS:
        cubiertos = {lec.componente for lec in lecciones if lec.area is area}
        assert cubiertos == set(AREAS[area].componentes), AREAS[area].nombre


def test_los_ids_no_se_repiten():
    ids = [lec.id for lec in cargar_lecciones()]
    assert len(ids) == len(set(ids))


def test_la_respuesta_del_chequeo_no_cae_siempre_en_la_misma_posicion():
    """Si el chequeo siempre tuviera la primera opción como correcta, quien lo
    abre sin barajar aprendería la posición. La app baraja, pero el archivo
    tampoco debe traer un patrón."""
    posiciones = Counter(c.correcta for lec in cargar_lecciones() for c in lec.chequeo)
    total = sum(posiciones.values())
    assert max(posiciones.values()) / total <= 0.6


def test_el_resumen_nombra_las_cinco_areas():
    texto = resumen_lecciones(cargar_lecciones())
    for area in ORDEN_AREAS:
        assert AREAS[area].nombre in texto


# ------------------------------------------------------------ las reglas


def test_sin_carpeta_no_hay_lecciones_y_no_es_error(tmp_path):
    assert cargar_lecciones(tmp_path / "no-existe") == ()


def test_una_leccion_valida_carga(tmp_path):
    (lec,) = cargar_lecciones(_escribir(tmp_path, [_leccion()]))
    assert lec.titulo == "Porcentajes"
    assert len(lec.tarjetas) == 3
    assert lec.chequeo[1].opciones[0] == "150"


@pytest.mark.parametrize(
    ("cambio", "mensaje"),
    [
        ({"id": "MAT-01"}, "id"),
        ({"id": "L-LC-01"}, "prefijo"),
        ({"componente": "Álgebra"}, "componente"),
        ({"competencia": "Memorizar"}, "competencia"),
        ({"minutos": 45}, "minutos"),
        ({"explicacion": ["uno solo"]}, "explicación"),
        ({"tarjetas": [{"frente": "a", "reverso": "b"}]}, "tarjetas"),
        ({"errores": []}, "errores"),
        ({"truco": "  "}, "truco"),
    ],
)
def test_las_reglas_rechazan_lo_que_no_sirve(tmp_path, cambio, mensaje):
    with pytest.raises(LeccionesInvalidas, match=mensaje):
        cargar_lecciones(_escribir(tmp_path, [_leccion(**cambio)]))


def test_el_chequeo_lleva_cuatro_opciones(tmp_path):
    malo = _leccion()
    malo["chequeo"][0]["opciones"] = ["20", "2", "200"]
    with pytest.raises(LeccionesInvalidas, match="4 opciones"):
        cargar_lecciones(_escribir(tmp_path, [malo]))


def test_el_porque_del_chequeo_tiene_que_ensenar(tmp_path):
    malo = _leccion()
    malo["chequeo"][0]["porque"] = "Porque sí."
    with pytest.raises(LeccionesInvalidas, match="porque"):
        cargar_lecciones(_escribir(tmp_path, [malo]))


def test_un_campo_que_falta_se_nombra(tmp_path):
    malo = _leccion()
    del malo["gancho"]
    with pytest.raises(LeccionesInvalidas, match="gancho"):
        cargar_lecciones(_escribir(tmp_path, [malo]))


def test_ids_repetidos_son_error(tmp_path):
    with pytest.raises(LeccionesInvalidas, match="repetido"):
        cargar_lecciones(_escribir(tmp_path, [_leccion(), _leccion()]))


def test_la_revision_avisa_si_el_porque_nombra_una_letra(tmp_path):
    malo = _leccion()
    malo["chequeo"][0]["porque"] = "La opción A es la correcta porque 200 entre 10 da 20."
    avisos = revisar_lecciones(cargar_lecciones(_escribir(tmp_path, [malo])))
    assert any("letra" in a for a in avisos)


def test_la_revision_avisa_los_componentes_sin_leccion(tmp_path):
    avisos = revisar_lecciones(cargar_lecciones(_escribir(tmp_path, [_leccion()])))
    assert any("Geométrico-métrico" in a for a in avisos)
    assert any("Lectura Crítica: no tiene lecciones" in a for a in avisos)
