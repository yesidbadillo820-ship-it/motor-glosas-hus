"""Consolidado COOSALUD: lo que la revisión del 09-10-2026 encontró en el OBJECIONES.

El paquete del 09-10 (399 facturas) salió con estos defectos, cada uno con su
prueba aquí (los casos son los reales, anonimizados):

- B. $3.697.166 sin objetar (31 renglones por fuera y 10 recortados) aunque la
  misma factura tenía en DGH otro renglón del MISMO servicio con cupo: el
  cruce amarra cada código del portal a un solo renglón de DGH. Incumplía la
  regla 5 (el 100 % de los renglones). Ahora la glosa entera pasa a ese otro
  renglón y queda en la hoja REUBICADOS del REVISAR.
- C. El completado no veía el copago: podía llenar como «cupo» la cuota
  moderadora que DGH no deja objetar.
- D. Códigos que en la base DGH traen un espacio duro (carácter 160): el
  OBJECIONES los escribe limpios y ahora se avisa, para que el auditor mire.
- E. Pantalla: «585 sin cruce DGH» mezclaba 542 que no están con 43 sin cupo;
  el resumen final no mostraba los COMPLETADOS; los avisos nombraban una hoja
  NO_CRUZADOS que se llama NO_INCLUIDOS.
- Menores: el uso de un renglón se contaba antes del guardián; con
  --incluir-no-cruzados un completado sin cupo entraba sin rastro; el
  consecutivo comparaba la factura sin normalizar; lo que quedaba por fuera
  igual le restaba saldo a la factura.
"""

from __future__ import annotations

import importlib
import logging
import sys
from datetime import datetime
from pathlib import Path

import openpyxl
import pytest

_TOOLS = Path(__file__).resolve().parents[2] / "tools"
FACTURA = "HUS0000358506"
FECHA = datetime(2026, 10, 9)


@pytest.fixture(scope="module")
def coo():
    sys.path.insert(0, str(_TOOLS))
    try:
        yield importlib.import_module("consolidar_coosalud")
    finally:
        sys.path.remove(str(_TOOLS))


def _base(coo, ruta: Path, renglones: list[dict], saldo: float = 99_999_999) -> Path:
    """Base DGH mínima. Cada renglón: servicio, valor y, si hace falta, cups,
    desc, cod_med, nom_med, factura y saldo."""
    cols = list(coo.COLS_SERVICIOS)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(cols)
    for r in renglones:
        fila = [None] * len(cols)
        fila[cols.index("FACTURA")] = r.get("factura", FACTURA)
        fila[cols.index("SLNSERPRO_SERVICIO")] = r.get("servicio")
        fila[cols.index("SLNSERPRO_CUPS")] = r.get("cups")
        fila[cols.index("DESCRIPCION INSTITUCIONAL")] = r.get("desc")
        fila[cols.index("CODIGO_MEDICAMENTO")] = r.get("cod_med")
        fila[cols.index("NOMBRE_MEDICAMENTO")] = r.get("nom_med")
        fila[cols.index("Vr_SERVICIO")] = r["valor"]
        fila[cols.index("SALDO_FACT")] = r.get("saldo", saldo)
        ws.append(fila)
    wb.save(ruta)
    wb.close()
    return ruta


def _cruces(coo, tmp_path, renglones, saldo=99_999_999):
    ruta = _base(coo, tmp_path / "DGReport.xlsx", renglones, saldo)
    facturas = {coo.norm_factura(r.get("factura", FACTURA)) for r in renglones}
    _filas, cruces = coo.cargar_base_dgh(ruta, facturas)
    return cruces


def _servicio(codigo, glosado, desc="", id_det=None, factura=FACTURA, vserv=None, copago=None):
    return {
        "factura": factura,
        "id_detalle": id_det or f"det-{codigo}-{int(glosado)}",
        "codigo_servicio": codigo,
        "descripcion": desc,
        "valor_glosado": glosado,
        "valor_servicio": vserv,
        "copago": copago,
        "valor_unitario": None,
        "observacion": "TA2901 MAYOR VALOR COBRADO",
        "conceptos": ["TA"],
        "codigo_mayor": "TA2901",
    }


def _por_codigo(filas):
    return [(f[10], f[13]) for f in filas]


# ─── B: la glosa pasa ENTERA a otro renglón del mismo servicio ───────────────


def test_la_segunda_glosa_va_al_otro_renglon_con_el_mismo_cups(coo, tmp_path):
    # HUS358506: DGH trae el 881437 y el 31126F, los dos con CUPS 881437. El
    # portal glosó dos renglones de 881437. Antes el segundo quedaba «sin cupo»
    # por fuera y el 31126F, del mismo valor, quedaba libre.
    cruces = _cruces(
        coo,
        tmp_path,
        [
            {"servicio": "881437", "cups": "881437", "desc": "ECOGRAFIA", "valor": 348684},
            {"servicio": "31126F", "cups": "881437", "desc": "ECOGRAFIA", "valor": 348685},
        ],
    )
    glosados = [_servicio("881437", 348684, id_det="a"), _servicio("881437", 348685, id_det="b")]

    filas, no_incluidos, ajustados = coo.generar_objeciones(glosados, FECHA, cruces)

    assert _por_codigo(filas) == [("881437", 348684), ("31126F", 348685)]
    assert no_incluidos == [] and ajustados == []

    # Y queda anotada en la hoja REUBICADOS, con el por qué.
    reubicados: list = []
    coo.generar_objeciones(glosados, FECHA, cruces, reubicados=reubicados)
    assert len(reubicados) == 1
    fila = reubicados[0]
    assert fila[1] == "b" and fila[6] == "881437" and fila[8] == "31126F"
    assert "881437" in fila[10]


def test_cada_glosa_va_al_renglon_de_su_mismo_valor(coo, tmp_path):
    # HUS377597: el potasio 903859 está en DGH en un renglón de $47.967, y el
    # 19792G (mismo CUPS) en uno de $47.785. La glosa de $47.785 se comía el de
    # $47.967 y la de $47.967 quedaba recortada a $182.
    cruces = _cruces(
        coo,
        tmp_path,
        [
            {"servicio": "903859", "cups": "903859", "desc": "POTASIO", "valor": 47967},
            {"servicio": "19792G", "cups": "903859", "desc": "POTASIO", "valor": 47785},
        ],
    )

    filas, _nc, ajustados = coo.generar_objeciones(
        [_servicio("903859", 47785, id_det="a"), _servicio("903859", 47967, id_det="b")],
        FECHA,
        cruces,
    )

    assert _por_codigo(filas) == [("19792G", 47785), ("903859", 47967)]
    assert ajustados == []


def test_el_mismo_codigo_sin_el_cero_rescata_lo_que_el_nombre_cruzo_mal(coo, tmp_path):
    # HUS423161: el portal glosó 19932754-03 «SODIO CLORURO» por $4.000. El
    # cruce por nombre lo mandaba a 211361-6 (cloruro de sodio 2 mEq/mL, que
    # solo tenía $1.800) y la glosa quedaba recortada, mientras 19932754-3
    # (el mismo código, sin el cero) tenía 4 renglones de $4.000 libres.
    cruces = _cruces(
        coo,
        tmp_path,
        [
            {
                "cod_med": "211361-6",
                "nom_med": "SODIO CLORURO 2 MEQ/ML AMPOLLA X 10 ML",
                "valor": 1800,
            },
            *[
                {
                    "cod_med": "19932754-3",
                    "nom_med": "CLORURO DE SODIO 0.9% BOLSA X 500 ML",
                    "valor": 4000,
                }
            ]
            * 4,
        ],
    )

    filas, _nc, ajustados = coo.generar_objeciones(
        [_servicio("19932754-03", 4000, desc="SODIO CLORURO")], FECHA, cruces
    )

    assert _por_codigo(filas) == [("19932754-3", 4000)]
    assert ajustados == []


def test_una_glosa_nunca_se_parte_en_dos_filas(coo, tmp_path):
    # Si el otro renglón no alcanza para la glosa COMPLETA, no se reubica:
    # queda como antes (recortada a lo que cabe en el renglón del cruce).
    cruces = _cruces(
        coo,
        tmp_path,
        [
            {"servicio": "903603", "cups": "903603", "valor": 30000},
            {"servicio": "19177G", "cups": "903603", "valor": 20000},
        ],
    )
    reubicados: list = []

    filas, _nc, ajustados = coo.generar_objeciones(
        [_servicio("903603", 33517)], FECHA, cruces, reubicados=reubicados
    )

    assert _por_codigo(filas) == [("903603", 30000)]
    assert len(ajustados) == 1 and reubicados == []


def test_el_reubicado_no_le_quita_el_cupo_al_servicio_que_es_de_ahi(coo, tmp_path):
    # El 31126F también lo glosó el portal con su propio código, más abajo en
    # la lista. La glosa del 881437 que no cabe no se lo puede comer.
    cruces = _cruces(
        coo,
        tmp_path,
        [
            {"servicio": "881437", "cups": "881437", "valor": 100000},
            {"servicio": "31126F", "cups": "881437", "valor": 100000},
        ],
    )
    reubicados: list = []

    filas, no_incluidos, _aj = coo.generar_objeciones(
        [
            _servicio("881437", 100000, id_det="a"),
            _servicio("881437", 100000, id_det="b"),
            _servicio("31126F", 100000, id_det="c"),
        ],
        FECHA,
        cruces,
        reubicados=reubicados,
    )

    assert _por_codigo(filas) == [("881437", 100000), ("31126F", 100000)]
    assert [n[1] for n in no_incluidos] == ["b"]
    assert reubicados == []


def test_lo_que_limita_el_copago_no_se_reubica(coo, tmp_path):
    # El copago (lo paga el paciente) no se arregla moviendo la glosa.
    cruces = _cruces(
        coo,
        tmp_path,
        [
            {"servicio": "890602", "cups": "890602", "valor": 797216},
            {"servicio": "39145H", "cups": "890602", "valor": 900000},
        ],
    )
    reubicados: list = []

    filas, _nc, ajustados = coo.generar_objeciones(
        [_servicio("890602", 797216, vserv=797216, copago=91680)],
        FECHA,
        cruces,
        reubicados=reubicados,
    )

    assert _por_codigo(filas) == [("890602", 705536)]
    assert len(ajustados) == 1 and reubicados == []


def test_lo_que_limita_el_saldo_entra_capada_en_el_renglon_hermano(coo, tmp_path):
    # El 881437 ya lo llenó la primera glosa; el 31126F (mismo CUPS) está libre,
    # pero a la factura solo le quedan $50.000 de saldo. Antes la segunda glosa
    # quedaba ENTERA por fuera; la regla 5 pide el 100% de los renglones: entra
    # al 31126F con lo que DGH sí acepta, $50.000, y se reporta el ajuste
    # (revisión del 09-10, caso T5).
    cruces = _cruces(
        coo,
        tmp_path,
        [
            {"servicio": "881437", "cups": "881437", "valor": 100000},
            {"servicio": "31126F", "cups": "881437", "valor": 100000},
        ],
        saldo=150000,
    )
    reubicados: list = []

    filas, no_incluidos, ajustados = coo.generar_objeciones(
        [_servicio("881437", 100000, id_det="a"), _servicio("881437", 100000, id_det="b")],
        FECHA,
        cruces,
        reubicados=reubicados,
    )

    assert _por_codigo(filas) == [("881437", 100000), ("31126F", 50000)]
    assert no_incluidos == []
    assert [a[1] for a in ajustados] == ["b"] and [r[1] for r in reubicados] == ["b"]


# ─── C: el completado ve el copago ya reservado ──────────────────────────────


def test_el_completado_no_llena_el_copago_del_servicio(coo, tmp_path):
    # HUS547358: el 890602 vale $797.216 en DGH (valor BRUTO) y $91.680 son
    # copago. La glosa del 890602 se capa a $705.536; un servicio que DGH no
    # tiene, glosado por $91.680, se completaba sobre el 890602 y lo llevaba a
    # $797.216, justo lo que DGH rechaza.
    cruces = _cruces(
        coo,
        tmp_path,
        [
            {"servicio": "890602", "desc": "CONSULTA DE CONTROL", "valor": 797216},
            {"servicio": "903864", "desc": "SODIO EN SUERO", "valor": 48587},
        ],
    )
    completados: list = []

    filas, _nc, _aj = coo.generar_objeciones(
        [
            _servicio("890602", 797216, vserv=797216, copago=91680, id_det="a"),
            _servicio("999999", 91680, id_det="b"),
        ],
        FECHA,
        cruces,
        completados=completados,
    )

    sobre_890602 = sum(v for c, v in _por_codigo(filas) if c == "890602")
    assert sobre_890602 <= 797216 - 91680
    assert completados and completados[0][6] != "890602"


# ─── D: el código que en la base trae un espacio duro ────────────────────────


def test_el_codigo_con_espacio_duro_no_se_escribe_y_la_glosa_se_completa(coo, tmp_path):
    # HUS362378: la base trae '37915AV' + espacio duro (carácter 160). El
    # 09-10-2026 se escribió limpio y DGH contestó «la cuenta por cobrar no tiene
    # asociado el servicio»: cayó el LOTE 01 entero. Ese renglón queda fuera del
    # cruce y la glosa se completa con otro de la misma factura (regla 3).
    cruces = _cruces(
        coo,
        tmp_path,
        [
            {"servicio": "37915AV\xa0", "valor": 1587222},
            {"servicio": "030226B", "desc": "EXPLORACION Y DESCOMPRESION", "valor": 3079790},
        ],
    )
    completados: list = []

    filas, _nc, _aj = coo.generar_objeciones(
        [_servicio("37915AV", 500000)], FECHA, cruces, completados=completados
    )

    assert _por_codigo(filas) == [("030226B", 500000)]
    assert [c[6] for c in completados] == ["030226B"]
    assert cruces["no_aceptados"] == {
        (coo.norm_factura(FACTURA), "37915AV"): coo.NO_ACEPTADO_ESPACIO_DURO
    }
    assert coo.codigos_con_caracteres_raros(filas, cruces) == []


def test_un_espacio_comun_al_final_si_se_usa_y_se_avisa(coo, tmp_path):
    # El 862802B con un espacio común al final: DGH lo acepta (el espacio de
    # los bordes no cuenta), así que se escribe limpio y solo se avisa.
    cruces = _cruces(coo, tmp_path, [{"servicio": "862802B ", "valor": 240359}])

    filas, _nc, _aj = coo.generar_objeciones([_servicio("862802B", 240359)], FECHA, cruces)
    avisos = coo.codigos_con_caracteres_raros(filas, cruces)

    assert _por_codigo(filas) == [("862802B", 240359)]
    assert len(avisos) == 1 and "espacio al final" in avisos[0][2]


def test_lo_que_dgh_rechazo_no_se_vuelve_a_escribir(coo, tmp_path):
    # HUS548098: DGH contestó que la cuenta no tiene el FMQ0180 (lo recodificó
    # después del export del 15-09). Con el archivo de errores, ese renglón sale
    # del cruce y la glosa se completa con otro de la misma factura.
    ruta = _base(
        coo,
        tmp_path / "DGReport.xlsx",
        [
            {"cod_med": "FMQ0180", "nom_med": "JERINGA PROVENT GASES ARTERIALES", "valor": 18700},
            {"servicio": "107M01", "desc": "INTERNACION CUIDADO INTERMEDIO", "valor": 1968626},
        ],
        99_999_999,
    )
    errores = tmp_path / "ERRORES_LOTE_1.xlsx"
    wb = openpyxl.Workbook()
    wb.active.append(["CDCONSEC", "CRNCXC", "SLNSERPRO", "MensajeValidacion"])
    wb.active.append(["165", FACTURA, "FMQ0180", None])
    wb.active.append(
        [
            "165",
            FACTURA,
            "FMQ0180",
            f"Consecutivo (165), fila (11564), cuenta por cobrar ({FACTURA}), servicio "
            "(FMQ0180): la cuenta por cobrar no tiene asociado el servicio.",
        ]
    )
    wb.save(errores)
    rechazados = coo.leer_rechazados_dgh([errores])
    _f, cruces = coo.cargar_base_dgh(ruta, {coo.norm_factura(FACTURA)}, rechazados)
    completados: list = []

    filas, _nc, _aj = coo.generar_objeciones(
        [_servicio("FMQ0180", 18700, "JERINGA PROVENT")], FECHA, cruces, completados=completados
    )

    assert rechazados == {(coo.norm_factura(FACTURA), "FMQ0180")}
    assert _por_codigo(filas) == [("107M01", 18700)]
    assert len(completados) == 1
    assert list(cruces["no_aceptados"].values()) == [coo.NO_ACEPTADO_RECHAZO]


def test_un_codigo_limpio_no_se_avisa(coo, tmp_path):
    cruces = _cruces(coo, tmp_path, [{"servicio": "890201", "valor": 9000}])
    filas, _nc, _aj = coo.generar_objeciones([_servicio("890201", 9000)], FECHA, cruces)
    assert coo.codigos_con_caracteres_raros(filas, cruces) == []


# ─── E: motivos y conteos que cuadran ────────────────────────────────────────


def test_la_factura_con_saldo_cero_dice_saldo_cero(coo, tmp_path):
    # Las 8 facturas del 09-10 con saldo $0 salían «ya cubierto por otras
    # glosas», que era falso: no había otras glosas.
    cruces = _cruces(coo, tmp_path, [{"servicio": "890201", "valor": 9000}], saldo=0)

    _f, no_incluidos, _aj = coo.generar_objeciones([_servicio("890201", 9000)], FECHA, cruces)

    assert "SALDO $0" in no_incluidos[0][5]
    assert "otras glosas" not in no_incluidos[0][5]


def test_la_pantalla_separa_no_esta_de_sin_cupo(coo, tmp_path, caplog):
    cruces = _cruces(
        coo,
        tmp_path,
        [
            {"servicio": "890201", "valor": 9000},
            {"factura": "HUS0000349873", "servicio": "903883", "valor": 5000, "saldo": 0},
        ],
    )
    glosados = [
        _servicio("890201", 9000),
        _servicio("903883", 5000, factura="HUS0000349873"),
        _servicio("994811", 1000, factura="HUS0000356346"),  # factura sin base
    ]
    with caplog.at_level(logging.INFO):
        coo.generar_objeciones(glosados, FECHA, cruces)

    assert "1 no están en DGH · 1 sin cupo" in caplog.text
    assert "NO_INCLUIDOS" in caplog.text
    assert "NO_CRUZADOS" not in caplog.text


# ─── Menores ─────────────────────────────────────────────────────────────────


def test_el_uso_se_cuenta_solo_si_el_completado_entra(coo, tmp_path):
    # X1 se completa en BBB, pero el copago se lo come y queda por fuera. Ese
    # intento no puede alejar a X2 de BBB.
    cruces = _cruces(
        coo, tmp_path, [{"servicio": "AAA", "valor": 100000}, {"servicio": "BBB", "valor": 100000}]
    )
    completados: list = []

    filas, _nc, _aj = coo.generar_objeciones(
        [
            _servicio("X1", 5000, vserv=5000, copago=5000, id_det="x1"),
            _servicio("X2", 5000, id_det="x2"),
        ],
        FECHA,
        cruces,
        completados=completados,
    )

    assert _por_codigo(filas) == [("BBB", 5000)]
    assert [(c[1], c[6]) for c in completados] == [("x2", "BBB")]


def test_con_incluir_no_cruzados_el_completado_sin_cupo_va_con_su_codigo(coo, tmp_path):
    # Antes entraba con el código del renglón elegido, sin aparecer en
    # COMPLETADOS, mientras NO_INCLUIDOS lo mostraba con el código del portal.
    cruces = _cruces(coo, tmp_path, [{"servicio": "39153H", "valor": 100000}])
    completados: list = []

    filas, no_incluidos, _aj = coo.generar_objeciones(
        [_servicio("994811", 5000, vserv=5000, copago=5000)],
        FECHA,
        cruces,
        excluir_no_cruzados=False,
        completados=completados,
    )

    assert _por_codigo(filas) == [("994811", 5000)]
    assert [n[2] for n in no_incluidos] == ["994811"]
    assert completados == []


def test_la_misma_factura_escrita_de_dos_formas_lleva_un_consecutivo(coo, tmp_path):
    cruces = _cruces(
        coo,
        tmp_path,
        [
            {"factura": "HUS0000347159", "servicio": "890201", "valor": 10000},
            {"factura": "HUS0000347159", "servicio": "903895", "valor": 10000},
        ],
    )
    glosados = [
        _servicio("999999", 1000, factura="HUS0000347159", id_det="a"),
        _servicio("890201", 1000, factura="HUS347159", id_det="b"),
    ]

    filas, _nc, _aj = coo.generar_objeciones(glosados, FECHA, cruces, completados=[])

    assert [f[0] for f in filas] == ["1", "1"]


def test_sin_base_la_factura_partida_sale_en_un_solo_bloque(coo):
    glosados = [
        _servicio("890201", 1000, factura="HUS1", id_det="a"),
        _servicio("890201", 1000, factura="HUS2", id_det="b"),
        _servicio("903895", 1000, factura="HUS1", id_det="c"),
    ]

    filas, _nc, _aj = coo.generar_objeciones(glosados, FECHA, None)

    assert [(f[0], f[2]) for f in filas] == [
        ("1", "HUS0000000001"),
        ("1", "HUS0000000001"),
        ("2", "HUS0000000002"),
    ]


def test_lo_que_queda_por_fuera_no_le_resta_saldo_a_la_factura(coo, tmp_path):
    # La primera glosa queda fuera (el copago cubre todo el servicio). Antes
    # igual se sumaba a lo objetado de la factura y la segunda salía recortada.
    cruces = _cruces(
        coo,
        tmp_path,
        [{"servicio": "903883", "valor": 8000}, {"servicio": "890201", "valor": 5000}],
        saldo=10000,
    )

    filas, no_incluidos, ajustados = coo.generar_objeciones(
        [
            _servicio("903883", 8000, vserv=8000, copago=8000, id_det="a"),
            _servicio("890201", 5000, id_det="b"),
        ],
        FECHA,
        cruces,
    )

    assert _por_codigo(filas) == [("890201", 5000)]
    assert [n[1] for n in no_incluidos] == ["a"] and ajustados == []


# ─── De punta a punta: el REVISAR, el resumen LISTO y la verificación ────────


def _xlsx(ruta: Path, encabezados: list[str], filas: list[list]) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(encabezados)
    for f in filas:
        ws.append(f)
    wb.save(ruta)
    wb.close()


def _armar_paquete(coo, tmp_path):
    carpeta = tmp_path / "CARGUE MASIVO COOSALUD"
    # Portal: 881437 glosado dos veces (una se reubica), un servicio que DGH no
    # tiene (se completa) y el 37915AV que en la base trae espacio duro.
    detalle = [
        ["d1", "HUS358506", "881437", "ECOGRAFIA", 1, 348684, 0, 348684, 348684],
        ["d2", "HUS358506", "881437", "ECOGRAFIA", 1, 348685, 0, 348685, 348685],
        ["d3", "HUS358506", "994811", None, 1, 662374, 0, 662374, 662374],
        ["d4", "HUS358506", "37915AV", "CIRUGIA", 1, 500000, 0, 500000, 500000],
    ]
    _xlsx(
        carpeta / "DETALLES" / "LOTE 01" / "DETALLE HUS358506.xlsx",
        [
            "id_detalle",
            "numero_factura",
            "codigo_servicio",
            "descripcion",
            "cantidad",
            "valor_unitario",
            "valor_cuota_moderadora",
            "valor_total",
            "valor_glosado",
        ],
        detalle,
    )
    _xlsx(
        carpeta / "GLOSAS" / "LOTE 01" / "GLOSAS HUS358506.xlsx",
        [
            "id_glosa",
            "id_detalle",
            "numero_factura",
            "codigo_glosa",
            "justificacion_glosa",
            "valor_total_glosa",
            "fecha_glosa",
        ],
        [
            [f"g{i}", d[0], "HUS358506", "TA2901", "MAYOR VALOR", d[8], "2026-09-20"]
            for i, d in enumerate(detalle)
        ],
    )
    base = _base(
        coo,
        tmp_path / "BASE DGH.xlsx",
        [
            {"servicio": "881437", "cups": "881437", "desc": "ECOGRAFIA", "valor": 348684},
            {"servicio": "31126F", "cups": "881437", "desc": "ECOGRAFIA", "valor": 348685},
            {"servicio": "39153H", "desc": "ANESTESIA", "valor": 662374},
            {"servicio": "37915AV\xa0", "desc": "CIRUGIA", "valor": 1587222},
            {"servicio": "030226B", "desc": "EXPLORACION", "valor": 3079790},
        ],
    )
    return carpeta, base


def test_de_punta_a_punta_revisar_resumen_y_verificacion(coo, tmp_path, caplog):
    carpeta, base = _armar_paquete(coo, tmp_path)
    salida = tmp_path / "SALIDA"

    with caplog.at_level(logging.INFO):
        rc = coo.main(
            [
                "--carpeta",
                str(carpeta),
                "--fecha",
                "09/10/2026",
                "--servicios",
                str(base),
                "--salida",
                str(salida),
            ]
        )

    assert rc == 0
    wb = openpyxl.load_workbook(salida / "LOTE 01" / "OBJECIONES LOTE 01.xlsx")
    codigos = sorted(r[10] for r in wb.active.iter_rows(min_row=2, values_only=True))
    # El 37915AV trae espacio duro en la base: DGH no lo acepta limpio (09-10),
    # así que no se escribe; su glosa se completa con otro renglón.
    assert codigos == ["030226B", "31126F", "39153H", "881437"]
    rev = openpyxl.load_workbook(salida / "LOTE 01" / "REVISAR (no van en el cargue) LOTE 01.xlsx")
    assert {"COMPLETADOS", "REUBICADOS", "NO_ACEPTADOS_DGH"} <= set(rev.sheetnames)
    assert rev["REUBICADOS"].max_row == 2
    assert rev["COMPLETADOS"].max_row == 3
    assert rev["NO_ACEPTADOS_DGH"]["B2"].value == "37915AV"
    # El resumen final dice lo que hay que confirmar, por lote.
    listo = caplog.text.split("===== LISTO =====")[1]
    assert "2 COMPLETADOS (confirmar)" in listo
    assert "1 REUBICADOS (confirmar)" in listo
    assert "1 código(s) que DGH no acepta" in listo
    assert "sin cruce DGH" not in listo
    # Y el OBJECIONES terminado se verificó.
    assert "VERIFICADO OBJECIONES LOTE 01.xlsx: VERDE" in caplog.text


@pytest.mark.parametrize(
    "hoja,aviso",
    [
        (None, "RESPUESTAS SIN LA HOJA DE CARTERA"),
        ([["HUS999999", "2025-03-26", 375]], "1 factura(s) del paquete no están en la hoja"),
        ([["HUS0000358506", "2025-03-26", 375]], None),
    ],
)
def test_el_resumen_grita_si_falta_la_hoja_de_cartera(coo, tmp_path, caplog, hoja, aviso):
    # El 09-10 la planilla de VCO salió sin la hoja de Cartera y se contestó
    # RE9901 lo que era RE9502 (CO-04). El LISTO lo dice al final, donde se lee.
    carpeta, base = _armar_paquete(coo, tmp_path)
    extra = []
    if hoja is not None:
        ruta = tmp_path / "GLOSAS_Y_DEVOLUCIONES_14_OCTUBRE.xlsx"
        _xlsx(ruta, ["FACTURA", "FECHA RADICACION", "DIAS RADICACION VS RECEPCION"], hoja)
        extra = ["--glosas-y-devoluciones", str(ruta)]

    with caplog.at_level(logging.INFO):
        rc = coo.main(
            [
                "--carpeta",
                str(carpeta),
                "--fecha",
                "09/10/2026",
                "--salida",
                str(tmp_path / "SALIDA"),
                *extra,
            ]
        )

    assert rc == 0
    listo = caplog.text.split("===== LISTO =====")[1]
    if aviso:
        assert aviso in listo
    else:
        assert "HOJA DE CARTERA" not in listo and "no están en la hoja" not in listo


# ─── Revisión del 09-10 (casos T1 a T6 del revisor) ──────────────────────────


def test_el_reubicado_que_llega_antes_no_se_come_el_copago(coo, tmp_path):
    # T1: el 881437 vale $100.000 bruto; el servicio que cruza con él trae
    # copago de $30.000 y glosa neta de $70.000. ANTES, en la factura, viene
    # otra glosa del 31126F (mismo CUPS) que no cabe en su renglón y se muda al
    # 881437. Si el copago se reservaba al llegar a su servicio, el reubicado
    # ya se lo había comido y el 881437 quedaba en el valor bruto.
    cruces = _cruces(
        coo,
        tmp_path,
        [
            {"servicio": "31126F", "cups": "881437", "desc": "ECO", "valor": 10000},
            {"servicio": "881437", "cups": "881437", "desc": "ECO", "valor": 100000},
        ],
    )
    glosados = [
        _servicio("31126F", 30000, id_det="r"),
        _servicio("881437", 70000, id_det="s", vserv=100000, copago=30000),
    ]

    filas, _nc, _aj = coo.generar_objeciones(glosados, FECHA, cruces)

    # La glosa del 31126F no le cabe a su renglón ($10.000), pero tampoco puede
    # mudarse al 881437: allá el copago ya está reservado. Va recortada en su
    # renglón y la del 881437 queda en lo que DGH acepta.
    assert sorted(_por_codigo(filas)) == [("31126F", 10000), ("881437", 70000)]


def test_el_copago_se_respeta_en_cualquier_orden(coo, tmp_path):
    # T1b: el mismo caso con el orden invertido.
    cruces = _cruces(
        coo,
        tmp_path,
        [
            {"servicio": "31126F", "cups": "881437", "desc": "ECO", "valor": 10000},
            {"servicio": "881437", "cups": "881437", "desc": "ECO", "valor": 100000},
        ],
    )
    glosados = [
        _servicio("881437", 70000, id_det="s", vserv=100000, copago=30000),
        _servicio("31126F", 30000, id_det="r"),
    ]

    filas, _nc, _aj = coo.generar_objeciones(glosados, FECHA, cruces)

    assert sum(f[13] for f in filas if f[10] == "881437") <= 100000 - 30000


def test_regla_6_el_medicamento_exacto_con_cupo_no_cambia_de_presentacion(coo, tmp_path):
    # T2: el portal glosa EXACTAMENTE el 20055559-1 (5 unidades, $5.000) y DGH
    # lo tiene en 10 renglones de $1.000: le cabe. Que otra presentación tenga
    # un renglón de $5.000 no la saca de su código exacto.
    renglones = [{"cod_med": "20055559-1", "nom_med": "MEDICAMENTO A 5 MG", "valor": 1000}] * 10
    renglones += [{"cod_med": "20055559-14", "nom_med": "MEDICAMENTO A 50 MG", "valor": 5000}]
    cruces = _cruces(coo, tmp_path, renglones)

    filas, _nc, _aj = coo.generar_objeciones([_servicio("20055559-1", 5000)], FECHA, cruces)

    assert [f[10] for f in filas] == ["20055559-1"]


def test_regla_6_el_servicio_exacto_con_cupo_no_se_va_a_otro_por_cups(coo, tmp_path):
    # T3: curación PEQUEÑA cruzada exacta, con cupo; la GRANDE (mismo CUPS)
    # tiene un renglón del valor de la glosa. Se queda en la pequeña.
    cruces = _cruces(
        coo,
        tmp_path,
        [
            {
                "servicio": "869501H2",
                "cups": "869501",
                "desc": "CURACIONES PEQUEÑAS",
                "valor": 80000,
            },
            {
                "servicio": "869501H2",
                "cups": "869501",
                "desc": "CURACIONES PEQUEÑAS",
                "valor": 80000,
            },
            {"servicio": "869501H", "cups": "869501", "desc": "CURACIONES GRANDES", "valor": 50000},
        ],
    )

    filas, _nc, _aj = coo.generar_objeciones(
        [_servicio("869501H2", 50000, "CURACIONES PEQUEÑAS")], FECHA, cruces
    )

    assert [f[10] for f in filas] == ["869501H2"]


def test_regla_6_cede_cuando_el_renglon_exacto_no_alcanza_para_todas(coo, tmp_path):
    # HUS377597: dos glosas del 903859 (potasio), de $47.785 y de $47.967. DGH
    # tiene el 903859 en un renglón de $47.967 y el 19792G (mismo CUPS) en uno
    # de $47.785. Si la primera se quedara en el 903859, la segunda saldría
    # recortada a $182: cada una va al renglón de su valor.
    cruces = _cruces(
        coo,
        tmp_path,
        [
            {"servicio": "903859", "cups": "903859", "desc": "POTASIO", "valor": 47967},
            {"servicio": "19792G", "cups": "903859", "desc": "POTASIO", "valor": 47785},
        ],
    )
    glosados = [_servicio("903859", 47785, id_det="a"), _servicio("903859", 47967, id_det="b")]

    filas, no_incluidos, ajustados = coo.generar_objeciones(glosados, FECHA, cruces)

    assert sorted(_por_codigo(filas)) == [("19792G", 47785), ("903859", 47967)]
    assert no_incluidos == [] and ajustados == []


def test_con_copago_y_renglon_lleno_entra_capada_en_el_hermano(coo, tmp_path):
    # T4: el 881437 lo llenó otra glosa; el 31126F (mismo CUPS) está libre. La
    # segunda glosa ($100.000) trae copago de $30.000: DGH acepta $70.000.
    cruces = _cruces(
        coo,
        tmp_path,
        [
            {"servicio": "881437", "cups": "881437", "desc": "ECO", "valor": 100000},
            {"servicio": "31126F", "cups": "881437", "desc": "ECO", "valor": 100000},
        ],
    )
    glosados = [
        _servicio("881437", 100000, id_det="a"),
        _servicio("881437", 100000, id_det="b", vserv=100000, copago=30000),
    ]

    filas, _nc, _aj = coo.generar_objeciones(glosados, FECHA, cruces)

    assert sum(f[13] for f in filas) == 170000


def test_una_interconsulta_no_pasa_a_otra_especialidad(coo, tmp_path):
    # T6: 39140H-29 (nefrología) y 39140H-12 (gastroenterología) comparten la
    # «base» 39140H pero no son el mismo servicio: «otra presentación» vale
    # solo entre medicamentos.
    cruces = _cruces(
        coo,
        tmp_path,
        [
            {
                "servicio": "39140H-29",
                "cups": "890444",
                "desc": "INTERCONSULTA POR ESPECIALISTA EN NEFROLOGIA",
                "valor": 80000,
            },
            {
                "servicio": "39140H-12",
                "cups": "890436",
                "desc": "INTERCONSULTA POR ESPECIALISTA EN GASTROENTEROLOGIA",
                "valor": 80000,
            },
        ],
    )
    glosados = [
        _servicio("39140H-29", 80000, "INTERCONSULTA NEFROLOGIA", id_det="a"),
        _servicio("39140H-29", 80000, "INTERCONSULTA NEFROLOGIA", id_det="b"),
    ]

    filas, no_incluidos, _aj = coo.generar_objeciones(glosados, FECHA, cruces)

    assert _por_codigo(filas) == [("39140H-29", 80000)]
    assert [n[1] for n in no_incluidos] == ["b"]


def test_sin_el_verificador_al_lado_el_consolidado_avisa_y_termina(
    coo, tmp_path, monkeypatch, caplog
):
    # Si en el servidor de cartera no copiaron verificar_objeciones_dgh.py, el
    # consolidado ya escribió los archivos del lote: avisa que NO verificó y
    # sigue con los demás lotes y el resumen, en vez de caerse a mitad.
    carpeta, base = _armar_paquete(coo, tmp_path)
    monkeypatch.setitem(sys.modules, "verificar_objeciones_dgh", None)

    with caplog.at_level(logging.INFO):
        rc = coo.main(
            [
                "--carpeta",
                str(carpeta),
                "--fecha",
                "09/10/2026",
                "--servicios",
                str(base),
                "--salida",
                str(tmp_path / "SALIDA"),
            ]
        )

    assert rc == 0
    assert "NO SE VERIFICÓ el OBJECIONES" in caplog.text
    assert "===== LISTO =====" in caplog.text
    assert (tmp_path / "SALIDA" / "LOTE 01" / "OBJECIONES LOTE 01.xlsx").is_file()


# ─── Segunda revisión del 09-10 (lo que las pruebas no cubrían) ──────────────


def test_regla_6_el_cero_de_mas_en_el_sufijo_tambien_es_exacto(coo, tmp_path):
    # Gemela de T2: el portal escribe 20055559-01 y DGH 20055559-1. Para el
    # cruce son el mismo código; para la regla 6 también.
    renglones = [{"cod_med": "20055559-1", "nom_med": "MEDICAMENTO A 5 MG", "valor": 1000}] * 10
    renglones += [{"cod_med": "20055559-14", "nom_med": "MEDICAMENTO A 50 MG", "valor": 5000}]
    cruces = _cruces(coo, tmp_path, renglones)

    filas, _nc, _aj = coo.generar_objeciones([_servicio("20055559-01", 5000)], FECHA, cruces)

    assert [f[10] for f in filas] == ["20055559-1"]


def test_otra_presentacion_del_mismo_medicamento_si_recibe_la_glosa(coo, tmp_path):
    # Lado positivo del filtro de medicamentos (caso D1): la presentación del
    # cruce no tiene cupo y otra presentación del mismo medicamento sí.
    cruces = _cruces(
        coo,
        tmp_path,
        [
            {"cod_med": "20055559-1", "nom_med": "MEDICAMENTO A 5 MG", "valor": 1000},
            {"cod_med": "20055559-14", "nom_med": "MEDICAMENTO A 50 MG", "valor": 5000},
        ],
    )
    reubicados: list = []

    filas, _nc, _aj = coo.generar_objeciones(
        [_servicio("20055559-1", 5000)], FECHA, cruces, reubicados=reubicados
    )

    assert _por_codigo(filas) == [("20055559-14", 5000)]
    assert "otra presentación" in reubicados[0][10]


def test_en_la_base_ya_arreglada_el_medicamento_sigue_siendo_medicamento(coo, tmp_path):
    # Si la base ya trae el código del medicamento también en SERVICIO (como la
    # deja el consolidado en SERVICIOS FACTURADOS), «otra presentación» sigue
    # funcionando.
    cruces = _cruces(
        coo,
        tmp_path,
        [
            {"servicio": "20055559-1", "cod_med": "20055559-1", "valor": 1000},
            {"servicio": "20055559-14", "cod_med": "20055559-14", "valor": 5000},
        ],
    )

    filas, _nc, _aj = coo.generar_objeciones([_servicio("20055559-1", 5000)], FECHA, cruces)

    assert _por_codigo(filas) == [("20055559-14", 5000)]


def test_el_copago_se_muda_con_la_glosa_reubicada(coo, tmp_path):
    # La glosa con copago se muda del 881437 (lleno) al 31126F. Su copago se va
    # con ella: un completado que llega después no puede llenar el 31126F hasta
    # el valor bruto. Sin mudar la reserva, el completado caía en el 31126F.
    cruces = _cruces(
        coo,
        tmp_path,
        [
            {"servicio": "881437", "cups": "881437", "desc": "ECO", "valor": 100000},
            {"servicio": "31126F", "cups": "881437", "desc": "ECO", "valor": 100000},
        ],
    )
    glosados = [
        _servicio("881437", 100000, id_det="a"),
        _servicio("881437", 70000, id_det="b", vserv=100000, copago=30000),
        _servicio("999999", 30000, "NO ESTA EN DGH", id_det="c"),
    ]

    filas, no_incluidos, _aj = coo.generar_objeciones(glosados, FECHA, cruces)

    assert _por_codigo(filas) == [("881437", 100000), ("31126F", 70000)]
    assert [n[1] for n in no_incluidos] == ["c"]


def test_la_glosa_reubicada_respeta_el_tope_del_copago(coo, tmp_path):
    # El renglón nuevo es grande ($200.000), pero la glosa trae copago: DGH
    # acepta $70.000, no los $100.000 glosados.
    cruces = _cruces(
        coo,
        tmp_path,
        [
            {"servicio": "881437", "cups": "881437", "desc": "ECO", "valor": 100000},
            {"servicio": "31126F", "cups": "881437", "desc": "ECO", "valor": 200000},
        ],
    )
    glosados = [
        _servicio("881437", 100000, id_det="a"),
        _servicio("881437", 100000, id_det="b", vserv=100000, copago=30000),
    ]

    filas, _nc, ajustados = coo.generar_objeciones(glosados, FECHA, cruces)

    assert _por_codigo(filas) == [("881437", 100000), ("31126F", 70000)]
    assert [a[1] for a in ajustados] == ["b"]


def test_el_copago_propio_tambien_tiene_que_caber_en_el_renglon_nuevo(coo, tmp_path):
    # Dos hermanos libres. El 31126F tiene un renglón del mismo valor de la
    # glosa ($70.000) y en total $80.000: le caben los $70.000 objetables, pero
    # no esos más los $30.000 de copago, que se mudan con la glosa. El 31127F
    # ($100.000) sí. Sin contar el copago propio, ganaba el 31126F por el
    # renglón del mismo valor y la glosa terminaba recortada a $50.000.
    cruces = _cruces(
        coo,
        tmp_path,
        [
            {"servicio": "881437", "cups": "881437", "desc": "ECO", "valor": 100000},
            {"servicio": "31126F", "cups": "881437", "desc": "ECO", "valor": 70000},
            {"servicio": "31126F", "cups": "881437", "desc": "ECO", "valor": 10000},
            {"servicio": "31127F", "cups": "881437", "desc": "ECO", "valor": 100000},
        ],
    )
    glosados = [
        _servicio("881437", 100000, id_det="a"),
        _servicio("881437", 70000, id_det="b", vserv=100000, copago=30000),
    ]

    filas, _nc, ajustados = coo.generar_objeciones(glosados, FECHA, cruces)

    assert _por_codigo(filas) == [("881437", 100000), ("31127F", 70000)]
    assert ajustados == []


def test_si_dgh_no_acepta_el_unico_servicio_de_la_factura_lo_dice(coo, tmp_path):
    # La factura sí está en la base: no hay que salir a buscar otra base.
    cruces = _cruces(coo, tmp_path, [{"servicio": "37915AV\xa0", "valor": 1587222}])

    filas, no_incluidos, _aj = coo.generar_objeciones([_servicio("37915AV", 500000)], FECHA, cruces)

    assert filas == []
    assert no_incluidos[0][5] == coo.MOTIVO_SOLO_NO_ACEPTADOS
    assert not coo.es_motivo_no_esta(no_incluidos[0][5])


@pytest.mark.parametrize("limpio_primero", [True, False])
def test_el_espacio_duro_se_decide_renglon_por_renglon(coo, tmp_path, limpio_primero):
    # Si la factura trae el mismo código limpio y con espacio duro, el limpio
    # se usa y el otro no cuenta, sin importar cuál venga primero.
    limpio = {"servicio": "37915AV", "valor": 500000}
    duro = {"servicio": "37915AV\xa0", "valor": 1587222}
    cruces = _cruces(coo, tmp_path, [limpio, duro] if limpio_primero else [duro, limpio])

    filas, _nc, _aj = coo.generar_objeciones([_servicio("37915AV", 500000)], FECHA, cruces)

    assert _por_codigo(filas) == [("37915AV", 500000)]
    assert cruces["valor"][(coo.norm_factura(FACTURA), "37915AV")] == 500000
    assert cruces["no_aceptados"] == {}


def test_el_archivo_de_errores_que_no_es_excel_dice_que_hacer(coo, tmp_path):
    malo = tmp_path / "ERRORES.csv"
    malo.write_text("no soy el excel de DGH")

    with pytest.raises(ValueError, match="Excel"):
        coo.leer_rechazados_dgh([malo])


def test_los_otros_errores_de_dgh_se_avisan(coo, tmp_path):
    errores = tmp_path / "ERRORES.xlsx"
    wb = openpyxl.Workbook()
    wb.active.append(["MensajeValidacion"])
    wb.active.append(
        [
            "Consecutivo (59), fila (2564), cuenta por cobrar (HUS0000362378), servicio "
            "(37915AV): la cuenta por cobrar no tiene asociado el servicio."
        ]
    )
    wb.active.append(
        [
            "Consecutivo (3), fila (40), cuenta por cobrar (HUS0000547887): El VALOR OBJECION "
            "no puede ser mayor al valor del servicio (1963269)"
        ]
    )
    wb.save(errores)
    otros: list = []

    rechazados = coo.leer_rechazados_dgh([errores], otros)

    assert rechazados == {("HUS362378", "37915AV")}
    assert len(otros) == 1 and "VALOR OBJECION" in otros[0]


# ─── Lo que paga la entidad (13-10-2026) ──────────────────────────────────────


def _hus362378(coo, tmp_path):
    # La HUS362378 real: en la base el 030226B vale $4.613.232 (valor
    # unitario), pero a COOSALUD se le cobraron $1.533.442 (VR ENT de la
    # factura). El 37915AV del catéter trae espacio duro y no se usa.
    return _cruces(
        coo,
        tmp_path,
        [
            {
                "servicio": "030226B",
                "cups": "030226",
                "desc": "EXPLORACION Y DESCOMPRESION",
                "valor": 4613232,
            },
            {
                "servicio": "110A01",
                "desc": "INTERNACION EN UNIDAD DE CUIDADO INTENSIVO ADULTOS",
                "valor": 1829858,
            },
            {
                "servicio": "37915AV\xa0",
                "cups": "389105",
                "desc": "INSERCION DE CATETER",
                "valor": 1587222,
            },
        ],
    )


def test_el_completado_no_pasa_de_lo_que_se_le_cobro_a_la_eps(coo, tmp_path):
    # El 13-10 DGH contestó «El VALOR OBJECION no puede ser mayor al valor del
    # servicio (1.533.442,00)»: el catéter se había completado en el 030226B
    # creyendo que le quedaban $3.079.790 libres.
    cruces = _hus362378(coo, tmp_path)
    glosados = [
        _servicio("030226", 1533442, "EXPLORACION Y DESCOMPRESION", id_det="a", vserv=1533442),
        _servicio("389105", 1587222, "INSERCION DE CATETER CENTRAL", id_det="b", vserv=1587222),
    ]
    completados: list = []

    filas, no_incluidos, ajustados = coo.generar_objeciones(
        glosados, FECHA, cruces, completados=completados
    )

    assert _por_codigo(filas) == [("030226B", 1533442), ("110A01", 1587222)]
    assert [c[6] for c in completados] == ["110A01"]
    assert no_incluidos == [] and ajustados == []


def test_lo_cobrado_se_toma_de_todo_el_detalle_no_solo_de_lo_glosado(coo, tmp_path):
    # Si el portal trae otro servicio del mismo código que no fue glosado,
    # también se le cobró a la EPS: cuenta para el tope.
    cruces = _hus362378(coo, tmp_path)
    glosados = [
        _servicio("030226", 1533442, "EXPLORACION Y DESCOMPRESION", id_det="a", vserv=1533442),
        _servicio("389105", 1587222, "INSERCION DE CATETER CENTRAL", id_det="b", vserv=1587222),
    ]
    portal = [dict(g) for g in glosados] + [
        {
            "factura": FACTURA,
            "codigo_servicio": "030226",
            "descripcion": "EXPLORACION Y DESCOMPRESION",
            "valor_servicio": 3079790,
        }
    ]

    filas, _nc, _aj = coo.generar_objeciones(glosados, FECHA, cruces, portal=portal)

    # Con los $3.079.790 que el portal sí le cobró, al 030226B le cabe el
    # catéter y gana por tener más cupo.
    assert _por_codigo(filas) == [("030226B", 1533442), ("030226B", 1587222)]


def test_sin_valor_en_el_portal_no_se_topa(coo, tmp_path):
    cruces = _hus362378(coo, tmp_path)
    glosados = [
        _servicio("030226", 1533442, "EXPLORACION Y DESCOMPRESION", id_det="a", vserv=None),
        _servicio("389105", 1587222, "INSERCION DE CATETER CENTRAL", id_det="b"),
    ]

    filas, _nc, _aj = coo.generar_objeciones(glosados, FECHA, cruces)

    # Sin el valor cobrado no hay de dónde topar: manda la base, como antes.
    assert _por_codigo(filas) == [("030226B", 1533442), ("030226B", 1587222)]


def test_servicios_del_portal_lee_todo_el_detalle(coo):
    headers = ["id_detalle", "numero_factura", "codigo_servicio", "descripcion", "valor_total"]
    filas = [
        ["1", "HUS362378", "030226", "EXPLORACION", 1533442],
        ["2", "HUS362378", "890208", "CONSULTA", 30184],
    ]

    servicios = coo.servicios_del_portal(headers, filas)

    assert [(s["codigo_servicio"], s["valor_servicio"]) for s in servicios] == [
        ("030226", 1533442),
        ("890208", 30184),
    ]
    assert coo.servicios_del_portal(["otra"], [["x"]]) == []
