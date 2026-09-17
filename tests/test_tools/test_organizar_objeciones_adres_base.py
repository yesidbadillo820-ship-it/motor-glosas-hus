"""Tests del organizador de objeciones del ADRES sobre la BASE ya codificada
(tools/organizar_objeciones_adres_base.py).

Lo que se cuida acá:

- Que el servicio se rescate del TEXTO de la observación: la BASE no trae
  columna de servicio, viene embutido («-Procedimientos-39145-Consulta de
  urgencias. . POR VALOR $100»). Sin ese rescate no hay con qué cruzar.
- Que el código SOAT del texto NUNCA acabe en `SLNSERPRO`: es del tarifario
  del SOAT, no de DGH, y escribirlo sería inventar un código.
- Que una glosa que NO nombra servicio (las de la reclamación completa) quede
  con la celda vacía aunque el valor coincida con el único servicio de la
  factura. Por ahí se colaba el error del lote del 17-09.
- Las cuatro reglas fijas del archivo de OBJECIONES (ver CLAUDE.md): CTNCENCOS
  vacía, CROTIPOBJ por factura, SLNSERPRO sin inventar y el 100% de los
  renglones.
- Los avisos que no cambian el archivo pero salvan al auditor: objetar más que
  el saldo, y dos glosas empujadas al mismo servicio.
"""

from __future__ import annotations

import datetime as _dt
import sys
from pathlib import Path

import pytest

# El script vive en tools/ (sin __init__.py): lo importamos por ruta.
_TOOLS = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS))

import organizar_objeciones_adres_base as ob  # noqa: E402
from _cruce_dgh import LineaDgh, verificar_reglas  # noqa: E402

FECHA = _dt.datetime(2026, 9, 17)
IDX = dict(ob.IDX_FALLBACK)


def _linea(codigo: str, descripcion: str, valor: int, cant: int = 1) -> LineaDgh:
    """Un renglón del export del DGH, como lo lee el motor de cruce."""
    return LineaDgh(codigo, descripcion, "", "", "", "", "", cant, valor)


def _obs(causal: str, cod: str, desc: str, valor: str) -> str:
    """Una observación con la forma real de la BASE del ADRES."""
    return f"{causal}-Procedimientos-{cod}-{desc}. . POR VALOR ${valor}"


OBS_CONSULTA = _obs(
    "4302- La reclamación presenta mayor valor en consulta ",
    "39145",
    "Consulta de urgencias",
    "100",
)
# Así viene la glosa de la reclamación completa: sin código y sin servicio.
OBS_SIN_SERVICIO = (
    "2103- Existe inconsistencia entre el formulario de reclamación y los "
    "soportes -Reclamacion--. . POR VALOR $71.500"
)


# ─── Rescatar el servicio del texto ──────────────────────────────────────────


def test_rescata_el_codigo_y_el_nombre_del_servicio_del_texto():
    assert ob.servicio_de_la_observacion(OBS_CONSULTA) == ("39145", "Consulta de urgencias")


def test_la_glosa_de_la_reclamacion_completa_no_nombra_servicio():
    """«-Reclamacion--» no trae código ni nombre: no hay nada que cruzar."""
    assert ob.servicio_de_la_observacion(OBS_SIN_SERVICIO) == ("", "")


@pytest.mark.parametrize("texto", ["", None, "cualquier cosa sin la forma esperada"])
def test_un_texto_que_no_calza_no_inventa_servicio(texto):
    assert ob.servicio_de_la_observacion(texto) == ("", "")


def test_lee_el_nombre_con_comas_completo():
    """El SOAT enumera partes del cuerpo; el nombre no se corta en la coma."""
    obs = _obs("4308- mayor valor en ayuda diagnostica", "21102", "Brazo, pierna, rodilla", "100")
    assert ob.servicio_de_la_observacion(obs) == ("21102", "Brazo, pierna, rodilla")


def test_manda_el_ultimo_corte_aunque_la_causal_sea_corta():
    """El defecto que en el lote del 17-09 no se vio por casualidad.

    Con la causal larga sobraba texto y el corte bueno era el único posible;
    con una causal corta el primer corte también calza y el código salía como
    «Procedimientos-21102».
    """
    obs = _obs("4308- corto", "21102", "Brazo, pierna, rodilla", "100")
    assert ob.servicio_de_la_observacion(obs) == ("21102", "Brazo, pierna, rodilla")


def test_un_nombre_con_puntos_no_se_corta():
    """«GASA 7.5 CM» tiene puntos; el nombre llega completo hasta POR VALOR."""
    obs = "4308- x-Insumos-FMQ0177-GASA 7.5 CM X 7.5 CM. . POR VALOR $300"
    assert ob.servicio_de_la_observacion(obs) == ("FMQ0177", "GASA 7.5 CM X 7.5 CM")


# ─── Pesos ───────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [(100, 100), ("71.500", 71500), ("$ 71.500", 71500), (71500.0, 71500), ("", 0), (None, 0)],
)
def test_los_pesos_con_punto_de_miles_no_se_vuelven_centavos(entrada, esperado):
    assert ob.a_entero(entrada) == esperado


# ─── El cruce del servicio ───────────────────────────────────────────────────


def test_cruza_cuando_el_nombre_del_adres_es_el_principio_del_nombre_de_dgh():
    """«Consulta de urgencias» ↔ «CONSULTA DE URGENCIAS, POR ESPECIALISTA…»."""
    dgh = {
        "HUS0000405315": [
            _linea("890793", "CONSULTA DE URGENCIAS, POR ESPECIALISTA EN URGENCIAS", 85900),
            _linea("AG0036", "BOLSA PARA EMBALAJE DE CADAVERES ADULTO", 43000),
        ]
    }
    filas = [("HUS0000405315", "TA0201", 100, OBS_CONSULTA)]
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh)
    assert registros[0]["SLNSERPRO"] == "890793"


def test_el_codigo_soat_del_texto_no_se_escribe_como_servicio():
    """39145 es del tarifario SOAT: si el cruce falla, la celda va VACÍA."""
    dgh = {"HUS0000405315": [_linea("FMQ0177", "JERINGA DESECHABLES 5ML", 700)]}
    filas = [("HUS0000405315", "TA0201", 100, OBS_CONSULTA)]
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh)
    assert registros[0]["SLNSERPRO"] is None
    assert "39145" not in str(registros[0]["SLNSERPRO"])


def test_una_glosa_sin_servicio_no_cruza_aunque_el_valor_coincida():
    """El error del lote del 17-09, con los datos que lo produjeron.

    HUS0000464331 tenía UN servicio por $71.500 y una glosa de $71.500 que
    habla del formulario de reclamación, no de un servicio. Cruzar por el
    valor le ponía ese código y la factura quedaba objetada dos veces sobre el
    mismo renglón.
    """
    dgh = {
        "HUS0000464331": [
            _linea("890364", "CONSULTA DE CONTROL POR ESPECIALISTA EN MEDICINA FISICA", 71500)
        ]
    }
    filas = [("HUS0000464331", "SO6101", 71500, OBS_SIN_SERVICIO)]
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh)
    assert registros[0]["SLNSERPRO"] is None
    # Y el renglón sigue en el archivo, con su valor intacto.
    assert registros[0]["CROVALOBJ"] == 71500


def test_el_empate_no_se_adivina():
    """Dos servicios de la factura que el nombre no desempata → celda vacía."""
    dgh = {
        "HUS0000414166": [
            _linea("873312", "RADIOGRAFIA DE FEMUR (AP, LATERAL)", 95400),
            _linea("873420", "RADIOGRAFIA DE RODILLA (AP, LATERAL)", 95400),
        ]
    }
    obs = _obs("4308- mayor valor", "21102", "Brazo, pierna, rodilla, femur, hombro", "100")
    filas = [("HUS0000414166", "TA0801", 100, obs)]
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh)
    assert registros[0]["SLNSERPRO"] is None


def test_sin_el_export_del_dgh_ninguna_celda_se_llena():
    filas = [("HUS0000405315", "TA0201", 100, OBS_CONSULTA)]
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=None)
    assert registros[0]["SLNSERPRO"] is None


# ─── Las cuatro reglas fijas del área ────────────────────────────────────────


def test_ctncencos_va_vacia_siempre():
    dgh = {"HUS0000405315": [_linea("890793", "CONSULTA DE URGENCIAS, POR ESPECIALISTA", 85900)]}
    filas = [("HUS0000405315", "TA0201", 100, OBS_CONSULTA)]
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh)
    assert all(r["CTNCENCOS"] is None for r in registros)


@pytest.mark.parametrize(
    ("codigos", "esperado"),
    [
        (["TA0201"], 0),
        (["TA0201", "SO6101"], 0),
        (["CL0801"], 1),
        (["CL0801", "CL0201"], 1),
        (["CL0801", "TA0201"], 2),
        (["SO6101", "CL0601", "FA0101"], 2),
    ],
)
def test_crotipobj_se_decide_por_factura(codigos, esperado):
    assert ob.crotipobj_factura(set(codigos)) == esperado


def test_crotipobj_es_el_mismo_en_todos_los_renglones_de_la_factura():
    """Una glosa clínica junto a una administrativa: las DOS filas van en 2."""
    filas = [
        ("HUS0000405315", "TA0201", 100, OBS_CONSULTA),
        ("HUS0000405315", "CL0801", 200, OBS_CONSULTA),
    ]
    registros = ob.construir_registros(filas, IDX, fecha=FECHA)
    assert [r["CROTIPOBJ"] for r in registros] == [2, 2]


def test_un_codigo_que_no_es_del_manual_no_arrastra_el_tipo():
    assert ob.grupo_de_codigo("TA0201") == "TA"
    assert ob.grupo_de_codigo("cl0801") == "CL"
    assert ob.grupo_de_codigo("4302") == ""
    assert ob.grupo_de_codigo(None) == ""


def test_van_todos_los_renglones_aunque_no_cruce_ninguno():
    """El archivo lleva el 100%: los totales tienen que cuadrar con el ADRES."""
    filas = [
        ("HUS0000405315", "TA0201", 100, OBS_CONSULTA),
        ("HUS0000405942", "TA0801", 100, "texto raro sin forma"),
        ("HUS0000406020", "SO6101", 71500, OBS_SIN_SERVICIO),
    ]
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh={})
    assert len(registros) == 3
    assert sum(r["CROVALOBJ"] for r in registros) == 71700


def test_el_archivo_terminado_pasa_las_reglas_del_area():
    """La comprobación que manda CLAUDE.md: sobre el archivo, no de memoria."""
    dgh = {
        "HUS0000405315": [_linea("890793", "CONSULTA DE URGENCIAS, POR ESPECIALISTA", 85900)],
        "HUS0000464331": [_linea("890364", "CONSULTA DE CONTROL POR ESPECIALISTA", 71500)],
    }
    filas = [
        ("HUS0000405315", "TA0201", 100, OBS_CONSULTA),
        ("HUS0000464331", "SO6101", 71500, OBS_SIN_SERVICIO),
    ]
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh)
    fallas = verificar_reglas(
        [
            {
                "factura": r["CRNCXC"],
                "slnserpro": r["SLNSERPRO"],
                "ctncencos": r["CTNCENCOS"],
                "crotipobj": r["CROTIPOBJ"],
                "codigo_glosa": r["CRNCONOBJ"],
            }
            for r in registros
        ],
        dgh,
    )
    assert fallas == []


# ─── Formato de las 16 columnas ──────────────────────────────────────────────


def test_las_columnas_fijas_y_la_factura_de_diez_digitos():
    filas = [("HUS405315", "TA0201", 100, OBS_CONSULTA)]
    reg = ob.construir_registros(filas, IDX, fecha=FECHA)[0]
    assert list(reg) == list(ob.COLUMNAS)
    assert reg["CRNCXC"] == "HUS0000405315"
    assert reg["CROCLAOBJ"] == 0
    assert reg["GENUSUARIO4"] == "999"
    assert reg["CDCONSEC"] == "1"
    assert reg["CDFECDOC"] == FECHA and reg["CROFECOBJ"] == FECHA


def test_el_consecutivo_es_por_factura():
    filas = [
        ("HUS0000405315", "TA0201", 100, OBS_CONSULTA),
        ("HUS0000405315", "TA0801", 100, OBS_CONSULTA),
        ("HUS0000405942", "TA0201", 100, OBS_CONSULTA),
    ]
    registros = ob.construir_registros(filas, IDX, fecha=FECHA)
    assert [r["CDCONSEC"] for r in registros] == ["1", "1", "2"]


def test_crdobserv_lleva_codigo_causal_y_valor():
    texto = ob.construir_crdobserv("TA0201", "mayor valor en consulta", 100)
    assert texto == "TA0201 mayor valor en consulta$100"


# ─── Avisos que no cambian el archivo ────────────────────────────────────────


def test_avisa_cuando_el_adres_objeta_mas_que_el_saldo():
    registros = [
        {"CRNCXC": "HUS0000464331", "CROVALOBJ": 71500},
        {"CRNCXC": "HUS0000464331", "CROVALOBJ": 71500},
    ]
    avisos = ob.avisos_de_saldo(registros, {"HUS0000464331": 71500})
    assert len(avisos) == 1
    assert "71,500 de más" in avisos[0]


def test_no_avisa_cuando_la_objecion_cabe_en_el_saldo():
    registros = [{"CRNCXC": "HUS0000405315", "CROVALOBJ": 100}]
    assert ob.avisos_de_saldo(registros, {"HUS0000405315": 100}) == []


def test_avisa_dos_glosas_sobre_el_mismo_servicio():
    """Cien pesos nunca se pasan de lo facturado: avisos_de_valor no lo ve."""
    registros = [
        {"CRNCXC": "HUS0000413717", "SLNSERPRO": "873204", "CRNCONOBJ": "TA0801"},
        {"CRNCXC": "HUS0000413717", "SLNSERPRO": "873204", "CRNCONOBJ": "TA0801"},
        {"CRNCXC": "HUS0000413717", "SLNSERPRO": "890793", "CRNCONOBJ": "TA0201"},
    ]
    avisos = ob.avisos_de_repetido(registros)
    assert len(avisos) == 1
    assert "873204" in avisos[0] and "2 objeciones" in avisos[0]


def test_las_celdas_vacias_no_cuentan_como_servicio_repetido():
    registros = [
        {"CRNCXC": "HUS1", "SLNSERPRO": None, "CRNCONOBJ": "TA0801"},
        {"CRNCXC": "HUS1", "SLNSERPRO": None, "CRNCONOBJ": "TA0201"},
    ]
    assert ob.avisos_de_repetido(registros) == []


# ─── Lectura del Excel ───────────────────────────────────────────────────────


def test_reconoce_las_columnas_por_su_nombre():
    idx = ob.resolver_columnas(["FACTURA", "CODIGO", "VALOR GLOSA", "OBSERVACION"])
    assert idx == {"factura": 0, "codigo": 1, "valor": 2, "observacion": 3}


def test_reconoce_los_nombres_alternos_y_desordenados():
    idx = ob.resolver_columnas(["OBSERVACION", "NRO_FACTURA", "CODIGO_GLOSA", "VALOR_GLOSA"])
    assert idx == {"factura": 1, "codigo": 2, "valor": 3, "observacion": 0}


def test_una_fila_vacia_no_produce_objecion():
    filas = [(None, None, None, None), ("HUS0000405315", "TA0201", 100, OBS_CONSULTA)]
    assert len(ob.construir_registros(filas, IDX, fecha=FECHA)) == 1


def test_escribe_el_excel_con_la_hoja_objeciones(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    filas = [("HUS0000405315", "TA0201", 100, OBS_CONSULTA)]
    registros = ob.construir_registros(filas, IDX, fecha=FECHA)
    destino = tmp_path / "OBJECIONES_ADRES_17092026.xlsx"
    ob.escribir_objeciones(registros, destino)

    ws = openpyxl.load_workbook(str(destino))["OBJECIONES"]
    assert [c.value for c in ws[1]] == list(ob.COLUMNAS)
    assert ws.cell(row=2, column=3).value == "HUS0000405315"
    # CTNCENCOS es la columna 13 y va vacía.
    assert ws.cell(row=2, column=13).value is None


def test_lee_la_base_de_punta_a_punta(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "BASE"
    ws.append(["FACTURA", "CODIGO", "VALOR GLOSA", "OBSERVACION"])
    ws.append(["HUS0000405315", "TA0201", 100, OBS_CONSULTA])
    ws.append([None, None, None, None])
    entrada = tmp_path / "BASE.xlsx"
    wb.save(str(entrada))

    filas, idx = ob.leer_base(entrada)
    assert len(filas) == 1
    assert idx == {"factura": 0, "codigo": 1, "valor": 2, "observacion": 3}


# ─── Completar las celdas vacías (DGH no las acepta en blanco) ───────────────

# Así viene la glosa de ayuda diagnóstica: el ADRES no pone el nombre de un
# servicio sino la lista de partes del cuerpo del tarifario SOAT.
OBS_RX = _obs(
    "4308- mayor valor en ayuda diagnostica",
    "21102",
    "Brazo, pierna, rodilla, femur, hombro, omoplato",
    "100",
)


def _completar(filas, dgh):
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh, trazas=trazas)
    llenadas = ob.completar_servicios(registros, trazas, dgh)
    movidos = ob.repartir_repetidos(registros, trazas, dgh)
    return registros, trazas, llenadas, movidos


def test_la_lista_de_partes_del_cuerpo_desempata():
    """TOBILLO no está en la lista de la glosa; RODILLA sí."""
    dgh = {
        "HUS0000406804": [
            _linea("873431", "RADIOGRAFIA DE TOBILLO (AP, LATERAL Y ROTACION INTERNA)", 73500),
            _linea("873420", "RADIOGRAFIA DE RODILLA (AP, LATERAL)", 95400),
        ]
    }
    registros, _, llenadas, _ = _completar([("HUS0000406804", "TA0801", 100, OBS_RX)], dgh)
    assert llenadas == 1
    assert registros[0]["SLNSERPRO"] == "873420"


def test_con_un_solo_servicio_no_hay_nada_que_escoger():
    dgh = {"HUS0000412498": [_linea("873420", "RADIOGRAFIA DE RODILLA (AP, LATERAL)", 95400)]}
    registros, _, llenadas, _ = _completar([("HUS0000412498", "TA0801", 100, OBS_RX)], dgh)
    assert llenadas == 1
    assert registros[0]["SLNSERPRO"] == "873420"


def test_dos_glosas_no_se_van_al_mismo_renglon_habiendo_dos_candidatos():
    """Dos glosas iguales y dos radiografías que la glosa nombra: una a cada una."""
    dgh = {
        "HUS0000411684": [
            _linea("873204", "RADIOGRAFIA DE HOMBRO", 95400),
            _linea("873420", "RADIOGRAFIA DE RODILLA (AP, LATERAL)", 95400),
        ]
    }
    filas = [("HUS0000411684", "TA0801", 100, OBS_RX), ("HUS0000411684", "TA0801", 100, OBS_RX)]
    registros, _, _, _ = _completar(filas, dgh)
    assert {r["SLNSERPRO"] for r in registros} == {"873204", "873420"}


def test_reparte_las_que_el_cruce_amontono_en_un_solo_renglon():
    """El caso de HUS0000413717, con sus datos.

    El ADRES dice «brazo» y el DGH «húmero»: el cruce no los relaciona, así
    que las dos glosas caían sobre la radiografía de HOMBRO. Habiendo otra
    radiografía sin objetar, se reparte — es aritmética, no anatomía.
    """
    dgh = {
        "HUS0000413717": [
            _linea("873121", "RADIOGRAFIA DE HUMERO", 95400),
            _linea("873204", "RADIOGRAFIA DE HOMBRO", 95400),
        ]
    }
    filas = [("HUS0000413717", "TA0801", 100, OBS_RX), ("HUS0000413717", "TA0801", 100, OBS_RX)]
    registros, _, _, movidos = _completar(filas, dgh)
    assert movidos == 1
    assert {r["SLNSERPRO"] for r in registros} == {"873121", "873204"}
    assert ob.avisos_de_repetido(registros) == []


def test_no_reparte_si_la_factura_tiene_un_solo_servicio():
    """HUS0000464331: dos glosas y un servicio. No hay a dónde moverlas."""
    dgh = {"HUS0000464331": [_linea("890364", "CONSULTA DE CONTROL POR ESPECIALISTA", 71500)]}
    filas = [
        ("HUS0000464331", "SO6101", 71500, OBS_SIN_SERVICIO),
        ("HUS0000464331", "SO6101", 71500, OBS_SIN_SERVICIO),
    ]
    registros, _, _, movidos = _completar(filas, dgh)
    assert movidos == 0
    assert all(r["SLNSERPRO"] == "890364" for r in registros)
    # Y el aviso sigue ahí para que el auditor lo reclame.
    assert len(ob.avisos_de_repetido(registros)) == 1


def test_la_glosa_sin_servicio_se_completa_por_el_valor():
    dgh = {
        "HUS0000464331": [
            _linea("FMQ0177", "JERINGA DESECHABLES 5ML", 700),
            _linea("890364", "CONSULTA DE CONTROL POR ESPECIALISTA", 71500),
        ]
    }
    registros, trazas, llenadas, _ = _completar(
        [("HUS0000464331", "SO6101", 71500, OBS_SIN_SERVICIO)], dgh
    )
    assert llenadas == 1
    assert registros[0]["SLNSERPRO"] == "890364"
    assert "el valor del renglón coincide" in trazas[0]["aviso"]


def test_lo_completado_queda_marcado_para_revisar():
    dgh = {"HUS0000412498": [_linea("873420", "RADIOGRAFIA DE RODILLA (AP, LATERAL)", 95400)]}
    _, trazas, _, _ = _completar([("HUS0000412498", "TA0801", 100, OBS_RX)], dgh)
    assert ob.AVISO_COMPLETADO in trazas[0]["aviso"]
    assert trazas[0]["confianza"] == "BAJA"


def test_completar_nunca_escribe_un_codigo_de_otra_factura():
    """La regla que no se negocia: el código sale del DGH de ESA factura."""
    dgh = {
        "HUS0000412498": [_linea("873420", "RADIOGRAFIA DE RODILLA (AP, LATERAL)", 95400)],
        "HUS0000406046": [_linea("873313", "RADIOGRAFIA DE PIERNA (AP, LATERAL)", 95400)],
    }
    filas = [("HUS0000412498", "TA0801", 100, OBS_RX), ("HUS0000406046", "TA0801", 100, OBS_RX)]
    registros, _, _, _ = _completar(filas, dgh)
    assert registros[0]["SLNSERPRO"] == "873420"
    assert registros[1]["SLNSERPRO"] == "873313"
    fallas = verificar_reglas(
        [
            {
                "factura": r["CRNCXC"],
                "slnserpro": r["SLNSERPRO"],
                "ctncencos": r["CTNCENCOS"],
                "crotipobj": r["CROTIPOBJ"],
                "codigo_glosa": r["CRNCONOBJ"],
            }
            for r in registros
        ],
        dgh,
    )
    assert fallas == []


def test_sin_el_export_del_dgh_no_se_completa_nada():
    """Sin con qué comparar no se escribe nada: es la regla de no inventar."""
    registros, trazas, llenadas, movidos = _completar(
        [("HUS0000412498", "TA0801", 100, OBS_RX)], None
    )
    assert (llenadas, movidos) == (0, 0)
    assert registros[0]["SLNSERPRO"] is None


def test_una_factura_que_no_esta_en_el_dgh_queda_vacia():
    dgh = {"HUS0000999999": [_linea("873420", "RADIOGRAFIA DE RODILLA", 95400)]}
    registros, _, llenadas, _ = _completar([("HUS0000412498", "TA0801", 100, OBS_RX)], dgh)
    assert llenadas == 0
    assert registros[0]["SLNSERPRO"] is None
