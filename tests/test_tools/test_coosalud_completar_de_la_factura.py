"""Regla 3 en el consolidado de COOSALUD: ningún servicio sin código de DGH.

Lo pidió Yesid el 09-10-2026 con el paquete de 399 facturas: «dame todos los
códigos completos». El consolidado dejaba por fuera del OBJECIONES los
servicios que DGH no tiene en la factura (50 en ese paquete, en 33 facturas).
La regla 3 del área (CLAUDE.md) dice que lo que el cruce no resuelve se
completa con un servicio **de esa misma factura** y queda marcado en REVISAR
para que el auditor lo confirme. Lo que nunca se hace es escribir un código que
la factura no tiene.
"""

from __future__ import annotations

import importlib
import sys
from datetime import datetime
from pathlib import Path

import openpyxl
import pytest

_TOOLS = Path(__file__).resolve().parents[2] / "tools"
FACTURA = "HUS0000347159"
OTRA = "HUS0000347771"
FECHA = datetime(2026, 10, 9)


@pytest.fixture(scope="module")
def coo():
    sys.path.insert(0, str(_TOOLS))
    try:
        yield importlib.import_module("consolidar_coosalud")
    finally:
        sys.path.remove(str(_TOOLS))


def _cruces(coo, tmp_path, lineas, saldos=None):
    """Base DGH mínima: lineas = [(factura, código, descripción, valor)]."""
    cols = list(coo.COLS_SERVICIOS)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(cols)
    for factura, codigo, desc, valor in lineas:
        fila = [""] * len(cols)
        fila[cols.index("FACTURA")] = factura
        fila[cols.index("SLNSERPRO_SERVICIO")] = codigo
        fila[cols.index("DESCRIPCION INSTITUCIONAL")] = desc
        fila[cols.index("Vr_SERVICIO")] = valor
        fila[cols.index("SALDO_FACT")] = (saldos or {}).get(factura, 99_999_999)
        ws.append(fila)
    ruta = tmp_path / "DGReport.xlsx"
    wb.save(ruta)
    wb.close()
    facturas = {coo.norm_factura(f) for f, *_ in lineas} | {coo.norm_factura(FACTURA)}
    _filas, cruce = coo.cargar_base_dgh(ruta, facturas)
    return cruce


def _servicio(codigo, desc, glosado, factura=FACTURA, id_det=None):
    return {
        "factura": factura,
        "id_detalle": id_det or f"det-{codigo}-{int(glosado)}",
        "codigo_servicio": codigo,
        "descripcion": desc,
        "valor_glosado": glosado,
        "valor_servicio": None,
        "copago": None,
        "observacion": "AU0202 SERVICIO NO AUTORIZADO",
        "conceptos": ["AU0202"],
        "codigo_mayor": "AU0202",
    }


def _slnserpro(filas):
    return [f[10] for f in filas]


def test_el_servicio_que_dgh_no_tiene_se_completa_con_uno_de_su_factura(coo, tmp_path):
    # El caso real de HUS347159: el portal glosó el 994811 sin descripción por
    # $662.374, y en DGH la factura tiene la anestesia 39153H por ese valor.
    cruces = _cruces(
        coo,
        tmp_path,
        [
            (FACTURA, "39153H", "ANESTESIA EN EXAMENES DE RESONANCIA MAGNETICA", 662374),
            (FACTURA, "890201", "CONSULTA DE PRIMERA VEZ", 9000),
        ],
    )
    completados: list = []

    filas, no_cruzados, _aj = coo.generar_objeciones(
        [_servicio("994811", None, 662374)], FECHA, cruces, completados=completados
    )

    assert _slnserpro(filas) == ["39153H"]
    assert [f[13] for f in filas] == [662374]
    assert no_cruzados == []
    assert len(completados) == 1
    assert completados[0][6] == "39153H"
    assert "mismo valor" in completados[0][8]


def test_las_palabras_de_la_descripcion_escogen_el_renglon(coo, tmp_path):
    # Con datos que el portal SÍ trae (HUS556505, 09-10-2026): COOSALUD glosa
    # el 1B1020101001122 con la descripción «BISOPROLOL», un código que DGH no
    # tiene. DGH trae dos bisoprolol (por eso el principio de la descripción
    # no alcanza a cruzarlo) y un renglón que no se parece pero vale justo lo
    # de la glosa: la palabra en común manda sobre el valor, y entre los dos
    # bisoprolol, el que le cabe.
    # (Esta prueba usaba el 20081872 con «SOLUCION SALINA 0.9%»: en el portal
    # real ese código es el NEPRO y llega SIN descripción. Ese caso está en
    # test_la_formula_sin_descripcion_va_al_renglon_de_su_mismo_valor.)
    cruces = _cruces(
        coo,
        tmp_path,
        [
            (FACTURA, "107M01", "INTERNACION EN UNIDAD DE CUIDADO INTERMEDIO", 694),
            (FACTURA, "20094213-1", "BISOPROLOL FUMARATO 2.5 MG (CONCOR) TABLETAS", 692),
            (FACTURA, "20132020-11", "BISOPROLOL FUMARATO TAB X 5 MG", 750),
        ],
    )
    completados: list = []

    filas, _nc, _aj = coo.generar_objeciones(
        [_servicio("1B1020101001122", "BISOPROLOL", 694)],
        FECHA,
        cruces,
        completados=completados,
    )

    assert _slnserpro(filas) == ["20132020-11"]
    assert "palabra" in completados[0][8]


def test_la_formula_sin_descripcion_va_al_renglon_de_su_mismo_valor(coo, tmp_path):
    # El caso real del 09-10-2026 (HUS425350, anonimizado): el portal glosó 8
    # veces el 20081872 por $20.600, sin descripción. DGH tiene el 141001
    # (NEPRO) en 8 renglones de $20.600, uno por unidad, además de estancias,
    # laboratorios y terapias. El «mismo valor» se comparaba contra la SUMA
    # del código ($164.800) y nunca coincidía: las 8 glosas se repartieron
    # entre 20152991-1, 939403, 937001, 903859, 902210, 903864, 903895 y 901221H.
    renglones = [(FACTURA, "141001", "NEPRO BP LATA POR 237 ml", 20600)] * 8
    renglones += [
        (FACTURA, "107M01", "INTERNACION EN UNIDAD DE CUIDADO INTERMEDIO", 900000),
        (FACTURA, "939403", "TERAPIA RESPIRATORIA", 60000),
        (FACTURA, "903859", "POTASIO EN SUERO U OTROS FLUIDOS", 47967),
        (FACTURA, "903895", "CREATININA EN SUERO U OTROS FLUIDOS", 19348),
        (FACTURA, "20152991-1", "SOLUCION SALINA NORMAL BOLSA X 500 ML", 30000),
    ]
    cruces = _cruces(coo, tmp_path, renglones)
    glosados = [_servicio("20081872", None, 20600, id_det=f"nepro-{i}") for i in range(8)]
    completados: list = []

    filas, no_cruzados, ajustados = coo.generar_objeciones(
        glosados, FECHA, cruces, completados=completados
    )

    assert _slnserpro(filas) == ["141001"] * 8
    assert [f[13] for f in filas] == [20600] * 8
    assert no_cruzados == [] and ajustados == []
    assert all("mismo valor que un renglón de DGH" in c[8] for c in completados)


def test_la_glosa_de_varias_unidades_se_reconoce_por_el_valor_unitario(coo, tmp_path):
    # Una glosa por 2 unidades ($39.200) contra un código que DGH trae en 3
    # renglones de $19.600: ni la glosa es igual a un renglón ni a la suma,
    # pero el valor unitario del portal sí es el de un renglón.
    renglones = [(FACTURA, "141001", "NEPRO BP LATA", 19600)] * 3
    renglones += [(FACTURA, "107M01", "INTERNACION", 900000)]
    cruces = _cruces(coo, tmp_path, renglones)
    srv = _servicio("20081872", None, 39200)
    srv["valor_unitario"] = 19600
    completados: list = []

    filas, _nc, _aj = coo.generar_objeciones([srv], FECHA, cruces, completados=completados)

    assert _slnserpro(filas) == ["141001"]
    assert "mismo valor unitario" in completados[0][8]


def test_el_completado_no_le_quita_cupo_a_lo_que_si_cruza(coo, tmp_path):
    # El servicio que DGH no tiene viene ANTES en la lista. Si se completara en
    # ese orden, se comería el cupo del 890201 y la glosa del 890201, que sí
    # cruza, quedaría por fuera. Primero va lo que cruza.
    cruces = _cruces(
        coo,
        tmp_path,
        [
            (FACTURA, "890201", "CONSULTA DE PRIMERA VEZ", 10000),
            (FACTURA, "903895", "CREATININA EN SUERO", 5000),
        ],
    )
    glosados = [
        _servicio("999999", "SERVICIO QUE DGH NO TIENE", 10000),
        _servicio("890201", "CONSULTA DE PRIMERA VEZ", 10000),
    ]
    completados: list = []

    filas, no_cruzados, ajustados = coo.generar_objeciones(
        glosados, FECHA, cruces, completados=completados
    )

    por_codigo = {f[10]: f[13] for f in filas}
    assert por_codigo == {"890201": 10000, "903895": 5000}
    assert no_cruzados == []
    # No le cabía completa: se capó a lo que queda, y se reporta.
    assert len(ajustados) == 1
    assert "se capa" in completados[0][8]


def test_una_factura_queda_con_un_solo_consecutivo(coo, tmp_path):
    # Mover los completados al final de su factura no puede partirla en dos
    # bloques: DGH vería dos documentos para la misma cuenta.
    cruces = _cruces(
        coo,
        tmp_path,
        [
            (FACTURA, "890201", "CONSULTA", 10000),
            (FACTURA, "903895", "CREATININA", 10000),
            (OTRA, "903883", "GLUCOSA", 10000),
        ],
    )
    glosados = [
        _servicio("999999", "NO ESTA", 1000),
        _servicio("890201", "CONSULTA", 1000),
        _servicio("903883", "GLUCOSA", 1000, factura=OTRA),
    ]

    filas, _nc, _aj = coo.generar_objeciones(glosados, FECHA, cruces, completados=[])

    assert [(f[0], f[2]) for f in filas] == [
        ("1", FACTURA),
        ("1", FACTURA),
        ("2", OTRA),
    ]


def test_sin_base_de_la_factura_no_se_completa_nada(coo, tmp_path):
    # Las 12 facturas del paquete que no venían en la base DGH: no hay de dónde
    # sacar un código, así que no se inventa ninguno.
    cruces = _cruces(coo, tmp_path, [(OTRA, "903883", "GLUCOSA", 10000)])
    completados: list = []

    filas, no_cruzados, _aj = coo.generar_objeciones(
        [_servicio("994811", None, 662374)], FECHA, cruces, completados=completados
    )

    assert filas == []
    assert completados == []
    assert [n[5] for n in no_cruzados] == ["no está en DGH"]


def test_con_saldo_cero_no_se_completa(coo, tmp_path):
    # Las 8 facturas del paquete con saldo $0 en DGH: no admiten objeción.
    cruces = _cruces(coo, tmp_path, [(FACTURA, "39153H", "ANESTESIA", 662374)], saldos={FACTURA: 0})
    completados: list = []

    filas, no_cruzados, _aj = coo.generar_objeciones(
        [_servicio("994811", None, 662374)], FECHA, cruces, completados=completados
    )

    assert filas == []
    assert completados == []
    assert len(no_cruzados) == 1


def test_sin_lista_de_completados_igual_completa(coo, tmp_path):
    # Quien llama sin pedir la lista (las pruebas viejas, otros bots) recibe
    # el mismo OBJECIONES.
    cruces = _cruces(coo, tmp_path, [(FACTURA, "39153H", "ANESTESIA", 662374)])

    filas, no_cruzados, _aj = coo.generar_objeciones(
        [_servicio("994811", None, 662374)], FECHA, cruces
    )

    assert _slnserpro(filas) == ["39153H"]
    assert no_cruzados == []
