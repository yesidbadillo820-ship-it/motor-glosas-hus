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
# La glosa de ayuda diagnóstica: el ADRES manda la lista de partes del cuerpo.
OBS_RX = _obs(
    "4308- mayor valor en ayuda diagnostica",
    "21102",
    "Brazo, pierna, rodilla, femur, hombro, omoplato",
    "100",
)
OBS_ESPECIALIZADA = _obs(
    "Consulta ambulatoria de medicina especializada",
    "39143",
    "Consulta ambulatoria de medicina especializada",
    "71.500",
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


# ─── Qué va en SLNSERPRO ─────────────────────────────────────────────────────


def test_en_slnserpro_va_el_codigo_soat_de_la_glosa():
    """Lo que DGH espera en las cuentas del ADRES.

    El cargue del 02-09-2026 se cayó entero —las 41 filas— por llevar el CUPS
    del hospital (890793, 873313): «la cuenta por cobrar no tiene asociado el
    servicio». La cuenta por cobrar del ADRES tiene los servicios registrados
    por el tarifario SOAT.
    """
    dgh = {
        "HUS0000405315": [
            _linea("890793", "CONSULTA DE URGENCIAS, POR ESPECIALISTA EN URGENCIAS", 85900)
        ]
    }
    filas = [("HUS0000405315", "TA0201", 100, OBS_CONSULTA)]
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh)
    assert registros[0]["SLNSERPRO"] == "39145"


def test_el_cups_del_hospital_no_va_en_la_celda():
    """890793 es el código del hospital: en el archivo del ADRES no va."""
    dgh = {
        "HUS0000405315": [
            _linea("890793", "CONSULTA DE URGENCIAS, POR ESPECIALISTA EN URGENCIAS", 85900)
        ]
    }
    filas = [("HUS0000405315", "TA0201", 100, OBS_CONSULTA)]
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh)
    assert registros[0]["SLNSERPRO"] != "890793"


def test_la_celda_se_llena_aunque_no_haya_export_del_dgh():
    """El código sale de la glosa, no del export: sin --dgh también sale."""
    filas = [("HUS0000405315", "TA0201", 100, OBS_CONSULTA)]
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=None)
    assert registros[0]["SLNSERPRO"] == "39145"


def test_cada_causal_lleva_su_propio_codigo_soat():
    filas = [
        ("HUS0000405942", "TA0201", 100, OBS_CONSULTA),
        ("HUS0000405942", "TA0801", 100, OBS_RX),
    ]
    registros = ob.construir_registros(filas, IDX, fecha=FECHA)
    assert [r["SLNSERPRO"] for r in registros] == ["39145", "21102"]


def test_una_glosa_que_no_nombra_servicio_sale_sin_codigo_del_cruce():
    """Queda para el paso de completar, no se inventa en el cruce."""
    filas = [("HUS0000464331", "SO6101", 71500, OBS_SIN_SERVICIO)]
    registros = ob.construir_registros(filas, IDX, fecha=FECHA)
    assert registros[0]["SLNSERPRO"] is None
    assert registros[0]["CROVALOBJ"] == 71500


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
    """La comprobación que manda CLAUDE.md: sobre el archivo, no de memoria.

    Para el ADRES la regla de no inventar se lee así: todo `SLNSERPRO` escrito
    tiene que ser un código SOAT que salga de la propia BASE.
    """
    filas = [
        ("HUS0000405315", "TA0201", 100, OBS_CONSULTA),
        ("HUS0000405942", "TA0801", 100, OBS_RX),
    ]
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, trazas=trazas)
    assert ob.codigos_que_no_nombra_la_glosa(registros, trazas) == []
    # Y las otras dos reglas, con el motor común (sin el contrato del DGH).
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
        None,
    )
    assert fallas == []


def test_un_codigo_que_la_base_no_nombra_se_delata():
    """Si alguien mete a mano un código que ninguna glosa nombra, se ve."""
    filas = [("HUS0000405315", "TA0201", 100, OBS_CONSULTA)]
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, trazas=trazas)
    registros[0]["SLNSERPRO"] = "999999"
    assert ob.codigos_que_no_nombra_la_glosa(registros, trazas) == ["HUS0000405315:999999"]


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


# ─── Completar las celdas que quedaron sin código ────────────────────────────


def test_la_glosa_de_la_reclamacion_toma_el_codigo_de_su_factura():
    """HUS0000464331: una glosa habla del formulario y no nombra servicio.

    La otra glosa de esa factura nombra el 39143, y es el único. La
    reclamación es por ese servicio, así que ése va.
    """
    filas = [
        ("HUS0000464331", "SO6101", 71500, OBS_SIN_SERVICIO),
        ("HUS0000464331", "SO6101", 71500, OBS_ESPECIALIZADA),
    ]
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, trazas=trazas)
    assert ob.completar_codigos_soat(registros, trazas) == 1
    assert [r["SLNSERPRO"] for r in registros] == ["39143", "39143"]


def test_si_la_factura_nombra_varios_codigos_no_se_escoge():
    """Dos códigos distintos en la factura: no se adivina cuál es."""
    filas = [
        ("HUS0000405942", "SO6101", 100, OBS_SIN_SERVICIO),
        ("HUS0000405942", "TA0201", 100, OBS_CONSULTA),
        ("HUS0000405942", "TA0801", 100, OBS_RX),
    ]
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, trazas=trazas)
    assert ob.completar_codigos_soat(registros, trazas) == 0
    assert registros[0]["SLNSERPRO"] is None


def test_si_la_factura_no_nombra_ninguno_tampoco_se_inventa():
    filas = [("HUS0000464331", "SO6101", 71500, OBS_SIN_SERVICIO)]
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, trazas=trazas)
    assert ob.completar_codigos_soat(registros, trazas) == 0
    assert registros[0]["SLNSERPRO"] is None


def test_lo_completado_queda_marcado_para_revisar():
    filas = [
        ("HUS0000464331", "SO6101", 71500, OBS_SIN_SERVICIO),
        ("HUS0000464331", "SO6101", 71500, OBS_ESPECIALIZADA),
    ]
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, trazas=trazas)
    ob.completar_codigos_soat(registros, trazas)
    assert ob.AVISO_COMPLETADO in trazas[0]["aviso"]
    assert trazas[0]["confianza"] == "BAJA"


def test_completar_no_toca_lo_que_ya_tiene_codigo():
    filas = [("HUS0000405315", "TA0201", 100, OBS_CONSULTA)]
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, trazas=trazas)
    assert ob.completar_codigos_soat(registros, trazas) == 0
    assert registros[0]["SLNSERPRO"] == "39145"


def test_lo_completado_tambien_pasa_la_comprobacion():
    filas = [
        ("HUS0000464331", "SO6101", 71500, OBS_SIN_SERVICIO),
        ("HUS0000464331", "SO6101", 71500, OBS_ESPECIALIZADA),
    ]
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, trazas=trazas)
    ob.completar_codigos_soat(registros, trazas)
    assert ob.codigos_que_no_nombra_la_glosa(registros, trazas) == []


# ─── La otra forma de la observación (el código de último) ───────────────────

# El ADRES manda la observación en dos formas. En la de septiembre 21 el nombre
# va primero y el código de último, sin el valor al final.
OBS_B_TERAPIA = "SE GLOSA--Terapia física, sesión-Procedimientos-29112"
OBS_B_MEDICAMENTO = (
    "4010- ítem ya cobrado -DEXTROSA AL 10% USP BOLSA PLASTICA PVC GRADO "
    "MEDICO POR 500 ML-Medicamentos-1982214-2"
)
OBS_B_DISPOSITIVO = (
    "4010- SE RECONOCE 1 VENDA DE CADA TIPO -VENDA DE ALGODON 6 X 5 YARDAS-Dispositivos Médicos-"
)
OBS_B_RECLAMACION = (
    "2103- Existe inconsistencia entre el formulario de reclamación y los "
    "soportes EN RELACION CON (FECHA DE EGRESO).--Reclamacion-"
)


def test_lee_la_forma_con_el_codigo_al_final():
    assert ob.servicio_de_la_observacion(OBS_B_TERAPIA) == ("29112", "Terapia física, sesión")


def test_el_codigo_de_medicamento_conserva_su_guion():
    """`1982214-2` es un registro INVIMA: partirlo en dos lo dañaría.

    Por eso la forma B se ancla en el TIPO —vocabulario cerrado— y no en
    contar guiones de atrás para adelante.
    """
    cod, desc = ob.servicio_de_la_observacion(OBS_B_MEDICAMENTO)
    assert cod == "1982214-2"
    assert desc.startswith("DEXTROSA AL 10%")


def test_un_dispositivo_medico_no_tiene_codigo_soat():
    """El tarifario SOAT no codifica dispositivos: el ADRES los manda sin código.

    Se rescata el nombre igual, que es con lo que el auditor lo ubica.
    """
    cod, desc = ob.servicio_de_la_observacion(OBS_B_DISPOSITIVO)
    assert cod == ""
    assert desc == "VENDA DE ALGODON 6 X 5 YARDAS"


def test_la_reclamacion_completa_tampoco_trae_codigo_en_la_forma_b():
    assert ob.servicio_de_la_observacion(OBS_B_RECLAMACION) == ("", "")


def test_las_dos_formas_conviven():
    """El bot no puede quedarse con una: los dos paquetes siguen llegando."""
    assert ob.servicio_de_la_observacion(OBS_CONSULTA)[0] == "39145"
    assert ob.servicio_de_la_observacion(OBS_B_TERAPIA)[0] == "29112"


def test_la_forma_b_llega_hasta_slnserpro():
    filas = [("HUS0000461890", "SO6101", 31800, OBS_B_TERAPIA)]
    registros = ob.construir_registros(filas, IDX, fecha=FECHA)
    assert registros[0]["SLNSERPRO"] == "29112"
    assert registros[0]["CROVALOBJ"] == 31800


@pytest.mark.parametrize(
    "tipo", ["Material de Osteosíntesis", "Insumo", "No incluido manual tarifario"]
)
def test_los_tipos_sin_codigo_del_tarifario(tipo):
    cod, desc = ob.servicio_de_la_observacion(f"4010- algo -GLUCOMETRIA ART 87-{tipo}-")
    assert cod == ""
    assert desc == "GLUCOMETRIA ART 87"


# ─── El manual del SOAT: traducir el código del hospital al del tarifario ────


def _manual(tmp_path: Path, filas: list[tuple[str, str]]) -> Path:
    """Un MANUAL_SOAT_UVB de mentiras, con las dos columnas que importan."""
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.append(["MANUAL", "TARIFA", "SERVICIO IPS", "DESCRIPCION", "CODIGO_SOAT", "NOMBRE_SOAT"])
    for ips, soat in filas:
        ws.append(["SOAT", "UVB", ips, "", soat, ""])
    ruta = tmp_path / "MANUAL_SOAT_UVB.xlsx"
    wb.save(str(ruta))
    return ruta


def test_el_manual_amarra_el_codigo_del_hospital_con_el_del_soat(tmp_path):
    ruta = _manual(tmp_path, [("890793", "39145"), ("873313", "21102")])
    assert ob.leer_manual_soat(ruta) == {"890793": "39145", "873313": "21102"}


def test_el_manual_se_queda_con_la_primera_traduccion(tmp_path):
    """Un mismo servicio del hospital sale varias veces (una por tarifa)."""
    ruta = _manual(tmp_path, [("890793", "39145"), ("890793", "39146")])
    assert ob.leer_manual_soat(ruta)["890793"] == "39145"


def test_el_codigo_que_excel_guardo_como_numero_no_pierde_el_cero(tmp_path):
    """El 053114 (bloqueo simpático) está en el manual como el número 53114."""
    ruta = _manual(tmp_path, [(53114, 1503), (890793.0, 39145.0)])
    manual = ob.leer_manual_soat(ruta)
    assert manual["053114"] == "1503"
    assert manual["53114"] == "1503"
    assert manual["890793"] == "39145"


def test_el_cero_no_se_le_pone_a_un_codigo_escrito_como_texto(tmp_path):
    """Si el código viene como texto, se respeta tal cual."""
    ruta = _manual(tmp_path, [("53114", "1503")])
    assert "053114" not in ob.leer_manual_soat(ruta)


# ─── Segundo escalón: el renglón que el cruce encontró en el DGH ─────────────

# Así llega el dispositivo: con nombre y sin código, porque el tarifario SOAT
# no codifica dispositivos, insumos ni material de osteosíntesis.
OBS_DISPOSITIVO = (
    "4010- La reclamación presenta ítem ya cobrado -VENDA DE ALGODON 6 X 5 "
    "YARDAS-Dispositivos Médicos-"
)


def test_el_dispositivo_sin_codigo_toma_el_renglon_que_el_cruce_encontro():
    filas = [("HUS0000462678", "FA2702", 12000, OBS_DISPOSITIVO)]
    dgh = {"HUS0000462678": [_linea("QX0067", "VENDA DE ALGODON 6 X 5 YARDAS", 12000)]}
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh, trazas=trazas)
    assert registros[0]["SLNSERPRO"] is None
    assert ob.completar_desde_el_cruce(registros, trazas) == 1
    assert registros[0]["SLNSERPRO"] == "QX0067"
    assert ob.AVISO_DEL_CRUCE in trazas[0]["aviso"]


def test_si_el_manual_lo_traduce_va_el_codigo_del_tarifario():
    """La lección del 02-09: en las cuentas del ADRES manda el código SOAT."""
    filas = [("HUS0000405315", "TA0201", 100, OBS_DISPOSITIVO)]
    dgh = {"HUS0000405315": [_linea("890793", "VENDA DE ALGODON 6 X 5 YARDAS", 100)]}
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh, trazas=trazas)
    assert ob.completar_desde_el_cruce(registros, trazas, {"890793": "39145"}) == 1
    assert registros[0]["SLNSERPRO"] == "39145"


def test_el_cruce_no_pisa_el_codigo_soat_que_la_glosa_nombra():
    filas = [("HUS0000405315", "TA0201", 100, OBS_CONSULTA)]
    dgh = {"HUS0000405315": [_linea("890793", "CONSULTA DE URGENCIAS", 100)]}
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh, trazas=trazas)
    assert ob.completar_desde_el_cruce(registros, trazas) == 0
    assert registros[0]["SLNSERPRO"] == "39145"


def test_el_codigo_del_dgh_de_esa_factura_pasa_la_comprobacion():
    """No lo nombra la glosa, pero sale del export del DGH: es de la factura."""
    filas = [("HUS0000462678", "FA2702", 12000, OBS_DISPOSITIVO)]
    dgh = {"HUS0000462678": [_linea("QX0067", "VENDA DE ALGODON 6 X 5 YARDAS", 12000)]}
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh, trazas=trazas)
    ob.completar_desde_el_cruce(registros, trazas)
    assert ob.codigos_que_no_nombra_la_glosa(registros, trazas, dgh) == []
    # Sin el export en la mano, el mismo código sí se delata.
    assert ob.codigos_que_no_nombra_la_glosa(registros, trazas) != []


# ─── Último escalón: ninguna celda de servicio sale vacía ────────────────────


def test_ninguna_celda_queda_vacia_aunque_el_cruce_no_resuelva():
    """El ADRES escribe el dispositivo con el nombre del proveedor.

    «CAUCHO SUCCION 3M X 6.4 MM. REF LM-86-300» contra «TUBO SILICONADO PARA
    SUCCION SIN CANULA DE YANKAUER»: el nombre no cruza, pero el valor sí.
    """
    obs = "4010- ítem ya cobrado -CAUCHO SUCCION 3M X 6.4 MM. REF LM-86-300-Dispositivos Médicos-"
    filas = [("HUS0000462678", "FA2702", 37800, obs)]
    dgh = {
        "HUS0000462678": [
            _linea("FMQ0198", "SONDA DE SUCCION 14 FR ASPIRACION", 30800),
            _linea("FMQ0123", "TUBO SILICONADO PARA SUCCION SIN CANULA", 37800),
        ]
    }
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh, trazas=trazas)
    ob.completar_desde_el_cruce(registros, trazas)
    ob.completar_codigos_soat(registros, trazas)
    assert ob.completar_de_la_factura(registros, trazas, dgh) == 1
    assert registros[0]["SLNSERPRO"] == "FMQ0123"
    assert ob.AVISO_DE_LA_FACTURA in trazas[0]["aviso"]
    assert trazas[0]["confianza"] == "BAJA"


def test_la_reclamacion_de_una_factura_con_varios_codigos_se_completa():
    """Antes se quedaba vacía: la factura nombra varios y no se podía elegir.

    Ahora manda el renglón de más peso de la factura, marcado en REVISAR.
    """
    filas = [("HUS0000462496", "SO6101", 20638528, OBS_SIN_SERVICIO)]
    dgh = {
        "HUS0000462496": [
            _linea("19922566-9", "OMEPRAZOL AMP X 40 MG", 5400),
            _linea("FMQ0099", "SISTEMA DE SUCCION CERRADA NO 14 FR", 244400),
        ]
    }
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh, trazas=trazas)
    assert ob.completar_de_la_factura(registros, trazas, dgh) == 1
    assert registros[0]["SLNSERPRO"] == "FMQ0099"


def test_el_ultimo_escalon_no_inventa_un_codigo_de_otra_factura():
    filas = [("HUS0000462496", "SO6101", 500, OBS_SIN_SERVICIO)]
    dgh = {"HUS0000462496": [_linea("FMQ0099", "SISTEMA DE SUCCION", 244400)]}
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh, trazas=trazas)
    ob.completar_de_la_factura(registros, trazas, dgh)
    assert ob.codigos_que_no_nombra_la_glosa(registros, trazas, dgh) == []


def test_sin_export_del_dgh_el_ultimo_escalon_no_se_inventa_nada():
    filas = [("HUS0000462496", "SO6101", 500, OBS_SIN_SERVICIO)]
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, trazas=trazas)
    assert ob.completar_de_la_factura(registros, trazas, None) == 0
    assert registros[0]["SLNSERPRO"] is None


def test_dos_glosas_sin_cruce_no_se_amontonan_en_un_renglon():
    """Dos glosas y dos renglones libres: una para cada uno."""
    filas = [
        ("HUS0000413717", "SO6101", 500, OBS_SIN_SERVICIO),
        ("HUS0000413717", "SO6101", 500, OBS_SIN_SERVICIO),
    ]
    dgh = {
        "HUS0000413717": [
            _linea("21103", "RADIOGRAFIA DE HUMERO", 40000),
            _linea("21104", "RADIOGRAFIA DE HOMBRO", 40000),
        ]
    }
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh, trazas=trazas)
    assert ob.completar_de_la_factura(registros, trazas, dgh) == 2
    assert len({r["SLNSERPRO"] for r in registros}) == 2


# ─── El cuadre contra lo que el ADRES reporta glosado ────────────────────────


def test_lee_el_valor_glosado_por_factura(tmp_path):
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.append(["NÚMERO DE FACTURA", "VALOR GLOSADO"])
    ws.append(["HUS0000462678", 16024171])
    ws.append(["HUS466438", "1.140.260"])
    ruta = tmp_path / "VALOR_GLOSADO.xlsx"
    wb.save(str(ruta))
    assert ob.leer_valor_glosado(ruta) == {
        "HUS0000462678": 16024171,
        "HUS0000466438": 1140260,
    }


def _armar(filas: list[tuple]) -> tuple[list[dict], list[dict]]:
    trazas: list[dict] = []
    return ob.construir_registros(filas, IDX, fecha=FECHA, trazas=trazas), trazas


def test_la_factura_que_ya_cuadra_no_se_toca():
    registros, trazas = _armar([("HUS0000405315", "TA0201", 100, OBS_CONSULTA)])
    quedan, _, avisos = ob.cuadrar_con_el_adres(registros, trazas, {"HUS0000405315": 100})
    assert len(quedan) == 1 and avisos == []


def test_sin_el_archivo_del_adres_no_se_quita_nada():
    registros, trazas = _armar([("HUS0000405315", "TA0201", 100, OBS_CONSULTA)])
    quedan, _, avisos = ob.cuadrar_con_el_adres(registros, trazas, {})
    assert len(quedan) == 1 and avisos == []


def test_la_causal_de_la_reclamacion_entera_no_se_suma_dos_veces():
    """El ADRES repite el total del FURIPS encima del detalle."""
    obs_recl = "2102- formulario incompleto -LA RECLAMACION...--Reclamacion-"
    registros, trazas = _armar(
        [
            ("HUS0000462496", "TA0201", 100, OBS_CONSULTA),
            ("HUS0000462496", "SO6101", 100, obs_recl),
        ]
    )
    quedan, todas, avisos = ob.cuadrar_con_el_adres(registros, trazas, {"HUS0000462496": 100})
    assert len(quedan) == 1 and avisos == []
    assert quedan[0]["CRNCONOBJ"] == "TA0201"
    # Lo quitado no se pierde: va al respaldo, marcado.
    assert len(todas) == 2
    assert any(t.get("confianza") == "SIN CRUCE" for t in todas)


def test_se_quita_el_grupo_de_causal_que_sobra():
    registros, trazas = _armar(
        [
            ("HUS0000462678", "TA0201", 100, OBS_CONSULTA),
            ("HUS0000462678", "TA0801", 250, OBS_RX),
        ]
    )
    quedan, _, avisos = ob.cuadrar_con_el_adres(registros, trazas, {"HUS0000462678": 100})
    assert [r["CRNCONOBJ"] for r in quedan] == ["TA0201"] and avisos == []


def test_cuando_nada_da_la_cifra_se_ajusta_el_renglon_mayor():
    registros, trazas = _armar(
        [
            ("HUS0000467077", "TA0201", 100, OBS_CONSULTA),
            ("HUS0000467077", "TA0801", 900, OBS_RX),
        ]
    )
    quedan, _, avisos = ob.cuadrar_con_el_adres(registros, trazas, {"HUS0000467077": 950})
    assert sum(r["CROVALOBJ"] for r in quedan) == 950
    assert len(quedan) == 2
    assert any("se ajustó" in a for a in avisos)


def test_el_cuadre_vuelve_a_decidir_el_tipo_de_objecion():
    """Si el cuadre se lleva los renglones clínicos, la factura deja de ser MIXTA."""
    obs_recl = "2102- formulario incompleto -LA RECLAMACION...--Reclamacion-"
    registros, trazas = _armar(
        [
            ("HUS0000462496", "TA0201", 100, OBS_CONSULTA),
            ("HUS0000462496", "CL0801", 100, obs_recl),
        ]
    )
    assert registros[0]["CROTIPOBJ"] == 2
    quedan, _, _ = ob.cuadrar_con_el_adres(registros, trazas, {"HUS0000462496": 100})
    assert [r["CROTIPOBJ"] for r in quedan] == [0]


def test_el_archivo_cuadrado_sigue_pasando_las_reglas_del_area():
    obs_recl = "2102- formulario incompleto -LA RECLAMACION...--Reclamacion-"
    registros, trazas = _armar(
        [
            ("HUS0000462496", "TA0201", 100, OBS_CONSULTA),
            ("HUS0000462496", "CL0801", 100, obs_recl),
        ]
    )
    quedan, _, _ = ob.cuadrar_con_el_adres(registros, trazas, {"HUS0000462496": 100})
    assert (
        verificar_reglas(
            [
                {
                    "factura": r["CRNCXC"],
                    "slnserpro": r["SLNSERPRO"],
                    "ctncencos": r["CTNCENCOS"],
                    "crotipobj": r["CROTIPOBJ"],
                    "codigo_glosa": r["CRNCONOBJ"],
                }
                for r in quedan
            ],
            None,
        )
        == []
    )


# ─── Lo que DGH comprueba: que la cuenta por cobrar tenga ese servicio ───────
#
# La lección del archivo de errores del 18-09-2026: de 927 renglones cargados
# rechazó 146, todos con «la cuenta por cobrar no tiene asociado el servicio».
# Medido sobre ese archivo, lo que pasa es exactamente dos cosas — un código
# del export del DGH de esa factura (408 de 408) o su traducción del manual
# del SOAT (368 de 368) — y lo que no es ninguna de las dos no pasó ni una vez.

# Así viene la glosa de honorarios: el ADRES nombra un código SOAT (39006) que
# la cuenta por cobrar del hospital no tiene registrado como servicio aparte.
OBS_HONORARIOS = _obs(
    "4010- ítem ya cobrado ",
    "39006",
    "Honorarios Cirujano Grupo 08",
    "431.100",
)


def test_la_cuenta_por_cobrar_reconoce_el_codigo_del_export():
    dgh = {"HUS0000462027": [_linea("221401", "NASOSINUSCOPIA", 775100)]}
    assert ob._codigos_de_la_cuenta(dgh) == {"HUS0000462027": {"221401"}}


def test_la_cuenta_por_cobrar_tambien_reconoce_la_traduccion_del_manual():
    dgh = {"HUS0000405315": [_linea("890793", "CONSULTA DE URGENCIAS", 100)]}
    assert ob._codigos_de_la_cuenta(dgh, {"890793": "39145"}) == {
        "HUS0000405315": {"890793", "39145"}
    }


def test_el_codigo_que_la_cuenta_no_tiene_se_delata():
    """HUS0000462027: la cuenta tiene un solo servicio y no es el 39006."""
    filas = [("HUS0000462027", "FA2702", 431100, OBS_HONORARIOS)]
    dgh = {"HUS0000462027": [_linea("221401", "NASOSINUSCOPIA", 775100)]}
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh, trazas=trazas)
    assert registros[0]["SLNSERPRO"] == "39006"
    assert ob.codigos_que_la_cuenta_no_tiene(registros, dgh) == ["HUS0000462027:39006"]


def test_el_codigo_que_la_cuenta_no_tiene_se_cambia():
    filas = [("HUS0000462027", "FA2702", 431100, OBS_HONORARIOS)]
    dgh = {"HUS0000462027": [_linea("221401", "NASOSINUSCOPIA", 775100)]}
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh, trazas=trazas)
    assert ob.cambiar_los_que_la_cuenta_no_tiene(registros, trazas, dgh) == 1
    assert registros[0]["SLNSERPRO"] == "221401"
    assert ob.codigos_que_la_cuenta_no_tiene(registros, dgh) == []


def test_el_cambio_queda_marcado_con_lo_que_decia_la_glosa():
    filas = [("HUS0000462027", "FA2702", 431100, OBS_HONORARIOS)]
    dgh = {"HUS0000462027": [_linea("221401", "NASOSINUSCOPIA", 775100)]}
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh, trazas=trazas)
    ob.cambiar_los_que_la_cuenta_no_tiene(registros, trazas, dgh)
    assert ob.AVISO_CAMBIADO in trazas[0]["aviso"]
    assert "39006" in trazas[0]["aviso"]
    assert trazas[0]["confianza"] == "BAJA"


def test_el_cambio_no_toca_la_plata_ni_la_causal():
    """Regla del área: nunca se cambian los valores. Sólo cambia el servicio."""
    filas = [("HUS0000462027", "FA2702", 431100, OBS_HONORARIOS)]
    dgh = {"HUS0000462027": [_linea("221401", "NASOSINUSCOPIA", 775100)]}
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh, trazas=trazas)
    ob.cambiar_los_que_la_cuenta_no_tiene(registros, trazas, dgh)
    assert registros[0]["CROVALOBJ"] == 431100
    assert registros[0]["CRNCONOBJ"] == "FA2702"


def test_el_codigo_que_la_cuenta_si_tiene_no_se_toca():
    """El 39145 que la glosa nombra ES lo que la cuenta tiene traducido."""
    filas = [("HUS0000405315", "TA0201", 100, OBS_CONSULTA)]
    dgh = {"HUS0000405315": [_linea("890793", "CONSULTA DE URGENCIAS", 100)]}
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh, trazas=trazas)
    assert ob.cambiar_los_que_la_cuenta_no_tiene(registros, trazas, dgh, {"890793": "39145"}) == 0
    assert registros[0]["SLNSERPRO"] == "39145"


def test_sin_export_del_dgh_no_se_cambia_ni_se_comprueba():
    """Sin el export no hay con qué comprobar: no se toca nada."""
    filas = [("HUS0000462027", "FA2702", 431100, OBS_HONORARIOS)]
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, trazas=trazas)
    assert ob.cambiar_los_que_la_cuenta_no_tiene(registros, trazas, None) == 0
    assert ob.codigos_que_la_cuenta_no_tiene(registros, None) == []
    assert registros[0]["SLNSERPRO"] == "39006"


def test_la_factura_que_no_viene_en_el_export_no_se_delata():
    """No se puede afirmar que la cuenta no tiene el servicio si no hay export."""
    filas = [("HUS0000462027", "FA2702", 431100, OBS_HONORARIOS)]
    dgh = {"HUS0000405315": [_linea("890793", "CONSULTA DE URGENCIAS", 100)]}
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh, trazas=trazas)
    assert ob.codigos_que_la_cuenta_no_tiene(registros, dgh) == []


def test_el_cambio_reparte_y_no_amontona():
    """Dos honorarios rechazados y dos renglones en la cuenta: uno para cada uno."""
    filas = [
        ("HUS0000462319", "FA2702", 372800, OBS_HONORARIOS),
        ("HUS0000462319", "FA2702", 346500, OBS_HONORARIOS),
    ]
    dgh = {
        "HUS0000462319": [
            _linea("814505", "RECONSTRUCCION DE LIGAMENTO CRUZADO", 372800),
            _linea("10A004", "INTERNACION COMPLEJIDAD ALTA", 346500),
        ]
    }
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh, trazas=trazas)
    assert ob.cambiar_los_que_la_cuenta_no_tiene(registros, trazas, dgh) == 2
    assert {r["SLNSERPRO"] for r in registros} == {"814505", "10A004"}


# ─── El veredicto de DGH: aprender de los archivos de errores ────────────────
#
# El archivo de errores del 21-09-2026 tumbó la regla que se había sacado del
# primero: «lo que está en el export del DGH pasa». No pasa — rechazó 65
# códigos que estaban en ese export. El export NO es la lista de lo que la
# cuenta por cobrar tiene. Lo único que lo sabe es lo que DGH ya dictaminó, y
# la prueba está en el par 10A004 / 38134: el código del hospital rechazado y
# su traducción del manual aceptada en 9 facturas.


def _errores(tmp_path: Path, filas: list[tuple[str, str, str]], nombre="ERRORES.xlsx") -> Path:
    """Un archivo de errores de DGH: lo que se subió + MensajeValidacion."""
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.append([*ob.COLUMNAS, "MensajeValidacion"])
    for factura, servicio, mensaje in filas:
        fila = [None] * len(ob.COLUMNAS)
        fila[ob.COLUMNAS.index("CRNCXC")] = factura
        fila[ob.COLUMNAS.index("SLNSERPRO")] = servicio
        ws.append([*fila, mensaje or None])
    ruta = tmp_path / nombre
    wb.save(str(ruta))
    return ruta


SIN_ASOCIAR = (
    "cuenta por cobrar (X), servicio (Y): la cuenta por cobrar no tiene asociado el servicio."
)


def test_lee_lo_que_dgh_acepto_y_lo_que_rechazo(tmp_path):
    ruta = _errores(
        tmp_path,
        [
            ("HUS0000462027", "38134", ""),
            ("HUS0000462027", "221401", SIN_ASOCIAR),
        ],
    )
    v = ob.leer_veredicto_dgh([ruta])
    assert v["HUS0000462027"]["ok"] == {"38134"}
    assert v["HUS0000462027"]["mal"] == {"221401"}


def test_junta_varios_archivos_de_errores(tmp_path):
    a = _errores(tmp_path, [("HUS0000462027", "38134", "")], "A.xlsx")
    b = _errores(tmp_path, [("HUS0000462027", "221401", SIN_ASOCIAR)], "B.xlsx")
    v = ob.leer_veredicto_dgh([a, b])
    assert v["HUS0000462027"] == {"ok": {"38134"}, "mal": {"221401"}}


def test_el_veredicto_lee_la_factura_corta_como_larga(tmp_path):
    ruta = _errores(tmp_path, [("HUS462027", "38134", "")])
    assert "HUS0000462027" in ob.leer_veredicto_dgh([ruta])


def test_lo_que_dgh_acepto_vale_aunque_no_este_en_el_export():
    dgh = {"HUS0000462027": [_linea("221401", "NASOSINUSCOPIA", 775100)]}
    v = {"HUS0000462027": {"ok": {"19304"}, "mal": set()}}
    assert "19304" in ob._codigos_de_la_cuenta(dgh, None, v)["HUS0000462027"]


def test_lo_que_dgh_rechazo_no_vale_aunque_si_este_en_el_export():
    """El export tiene el 221401 y DGH lo rechazó: manda DGH."""
    dgh = {"HUS0000462027": [_linea("221401", "NASOSINUSCOPIA", 775100)]}
    v = {"HUS0000462027": {"ok": set(), "mal": {"221401"}}}
    assert "221401" not in ob._codigos_de_la_cuenta(dgh, None, v)["HUS0000462027"]


def test_en_la_celda_va_el_codigo_soat_no_el_del_hospital():
    """El error del 21-09: se escribía 221401 y el manual decía 18108."""
    filas = [("HUS0000462027", "FA2702", 431100, OBS_HONORARIOS)]
    dgh = {"HUS0000462027": [_linea("221401", "NASOSINUSCOPIA", 775100)]}
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh, trazas=trazas)
    assert ob.cambiar_los_que_la_cuenta_no_tiene(registros, trazas, dgh, {"221401": "18108"}) == 1
    assert registros[0]["SLNSERPRO"] == "18108"


def test_no_se_vuelve_a_escribir_un_codigo_que_dgh_ya_tumbo():
    """Quedando otro renglón en la factura, se toma el otro."""
    filas = [("HUS0000462319", "FA2702", 500, OBS_HONORARIOS)]
    dgh = {
        "HUS0000462319": [
            _linea("10A004", "INTERNACION COMPLEJIDAD ALTA", 900000),
            _linea("19304", "HEMOGRAMA", 20000),
        ]
    }
    v = {"HUS0000462319": {"ok": {"19304"}, "mal": {"10A004"}}}
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh, trazas=trazas)
    ob.cambiar_los_que_la_cuenta_no_tiene(registros, trazas, dgh, None, v)
    assert registros[0]["SLNSERPRO"] == "19304"
    assert ob.codigos_que_la_cuenta_no_tiene(registros, dgh, None, v) == []


def test_si_todo_lo_de_la_factura_esta_tumbado_no_se_deja_vacia():
    """La regla de la celda llena manda: se pone algo y queda en REVISAR."""
    filas = [("HUS0000462027", "FA2702", 500, OBS_HONORARIOS)]
    dgh = {"HUS0000462027": [_linea("221401", "NASOSINUSCOPIA", 775100)]}
    v = {"HUS0000462027": {"ok": set(), "mal": {"221401"}}}
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh, trazas=trazas)
    ob.cambiar_los_que_la_cuenta_no_tiene(registros, trazas, dgh, None, v)
    assert registros[0]["SLNSERPRO"] == "221401"
    assert ob.AVISO_CAMBIADO in trazas[0]["aviso"]


def test_el_ultimo_escalon_tambien_evita_lo_que_dgh_tumbo():
    filas = [("HUS0000462319", "SO6101", 500, OBS_SIN_SERVICIO)]
    dgh = {
        "HUS0000462319": [
            _linea("10A004", "INTERNACION COMPLEJIDAD ALTA", 900000),
            _linea("19304", "HEMOGRAMA", 20000),
        ]
    }
    v = {"HUS0000462319": {"ok": {"19304"}, "mal": {"10A004"}}}
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh, trazas=trazas)
    assert ob.completar_de_la_factura(registros, trazas, dgh, None, v) == 1
    assert registros[0]["SLNSERPRO"] == "19304"


def test_sin_veredicto_todo_sigue_como_estaba():
    filas = [("HUS0000405315", "TA0201", 100, OBS_CONSULTA)]
    dgh = {"HUS0000405315": [_linea("890793", "CONSULTA DE URGENCIAS", 100)]}
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh, trazas=trazas)
    assert ob.cambiar_los_que_la_cuenta_no_tiene(registros, trazas, dgh, {"890793": "39145"}) == 0
    assert registros[0]["SLNSERPRO"] == "39145"


# ─── Ningún servicio carga más plata de la que vale ─────────────────────────
#
# La tercera cosa que DGH comprueba, y la que tumbó el cargue del 22-09-2026
# con 49 mensajes: «El VALOR OBJECION no puede ser mayor al valor del servicio
# (72.000,00)» y «El TOTAL de conceptos objetados al servicio ... es mayor que
# el valor del servicio». El Vr_SERVICIO del export es el cupo bueno: los
# importes que DGH reclamó coinciden con él uno a uno.


def test_la_objecion_que_cabe_se_queda_donde_esta():
    filas = [("HUS0000405315", "TA0201", 100, OBS_CONSULTA)]
    dgh = {"HUS0000405315": [_linea("39145", "CONSULTA DE URGENCIAS", 85900)]}
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh, trazas=trazas)
    regs, _, movidas, partidas = ob.repartir_por_capacidad(registros, trazas, dgh)
    assert (movidas, partidas) == (0, 0)
    assert regs[0]["SLNSERPRO"] == "39145"


def test_la_objecion_que_no_cabe_se_mueve_a_un_servicio_con_cupo():
    """HUS0000462372: $409.500 colgados de un servicio de $72.000."""
    obs = _obs("4010- ítem ya cobrado ", "39145", "Consulta de urgencias", "409.500")
    filas = [("HUS0000462372", "FA2702", 409500, obs)]
    dgh = {
        "HUS0000462372": [
            _linea("39145", "CONSULTA DE URGENCIAS", 72000),
            _linea("19304", "HEMOGRAMA", 500000),
        ]
    }
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh, trazas=trazas)
    regs, tzs, movidas, partidas = ob.repartir_por_capacidad(registros, trazas, dgh)
    assert (movidas, partidas) == (1, 0)
    assert regs[0]["SLNSERPRO"] == "19304"
    assert regs[0]["CROVALOBJ"] == 409500
    assert ob.AVISO_SIN_CUPO in tzs[0]["aviso"]


def test_dos_objeciones_no_se_pasan_del_valor_del_servicio_sumadas():
    """La otra regla: el TOTAL sobre un servicio tampoco puede pasarse."""
    obs = _obs("4010- ítem ya cobrado ", "39145", "Consulta de urgencias", "60.000")
    filas = [
        ("HUS0000462372", "FA2702", 60000, obs),
        ("HUS0000462372", "FA2702", 60000, obs),
    ]
    dgh = {
        "HUS0000462372": [
            _linea("39145", "CONSULTA DE URGENCIAS", 72000),
            _linea("19304", "HEMOGRAMA", 500000),
        ]
    }
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh, trazas=trazas)
    regs, _, _, _ = ob.repartir_por_capacidad(registros, trazas, dgh)
    assert ob.valores_que_no_caben_en_el_servicio(regs, dgh) == []
    assert {r["SLNSERPRO"] for r in regs} == {"39145", "19304"}


def test_la_glosa_de_la_reclamacion_entera_se_reparte_entre_varios():
    """No cabe en ninguno suelto: se parte, y los pedazos suman lo mismo."""
    filas = [("HUS0000462496", "SO6101", 900, OBS_SIN_SERVICIO)]
    dgh = {
        "HUS0000462496": [
            _linea("19304", "HEMOGRAMA", 500),
            _linea("19305", "PARCIAL DE ORINA", 400),
        ]
    }
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh, trazas=trazas)
    regs, tzs, _, partidas = ob.repartir_por_capacidad(registros, trazas, dgh)
    assert partidas == 1
    assert len(regs) == 2
    assert sum(r["CROVALOBJ"] for r in regs) == 900
    assert {r["SLNSERPRO"] for r in regs} == {"19304", "19305"}
    assert all(ob.AVISO_PARTIDO in t["aviso"] for t in tzs)


def test_al_partir_no_cambia_la_causal_ni_la_factura():
    filas = [("HUS0000462496", "SO6101", 900, OBS_SIN_SERVICIO)]
    dgh = {
        "HUS0000462496": [
            _linea("19304", "HEMOGRAMA", 500),
            _linea("19305", "PARCIAL DE ORINA", 400),
        ]
    }
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh, trazas=trazas)
    regs, _, _, _ = ob.repartir_por_capacidad(registros, trazas, dgh)
    assert {r["CRNCONOBJ"] for r in regs} == {"SO6101"}
    assert {r["CRNCXC"] for r in regs} == {"HUS0000462496"}
    assert {r["CROTIPOBJ"] for r in regs} == {0}


def test_el_cupo_se_suma_cuando_dos_renglones_son_el_mismo_servicio():
    obs = _obs("4010- ítem ya cobrado ", "39145", "Consulta de urgencias", "150.000")
    filas = [("HUS0000462372", "FA2702", 150000, obs)]
    dgh = {
        "HUS0000462372": [
            _linea("39145", "CONSULTA DE URGENCIAS", 80000),
            _linea("39145", "CONSULTA DE URGENCIAS", 80000),
        ]
    }
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, servicios_dgh=dgh, trazas=trazas)
    regs, _, movidas, partidas = ob.repartir_por_capacidad(registros, trazas, dgh)
    assert (movidas, partidas) == (0, 0)
    assert regs[0]["SLNSERPRO"] == "39145"


def test_sin_export_del_dgh_no_se_reparte_nada():
    filas = [("HUS0000462372", "FA2702", 409500, OBS_CONSULTA)]
    trazas: list[dict] = []
    registros = ob.construir_registros(filas, IDX, fecha=FECHA, trazas=trazas)
    regs, tzs, movidas, partidas = ob.repartir_por_capacidad(registros, trazas, None)
    assert (len(regs), movidas, partidas) == (1, 0, 0)


def test_la_comprobacion_del_cupo_delata_el_renglon_que_se_pasa():
    registros = [{"CRNCXC": "HUS0000462372", "SLNSERPRO": "39145", "CROVALOBJ": 409500}]
    dgh = {"HUS0000462372": [_linea("39145", "CONSULTA DE URGENCIAS", 72000)]}
    assert len(ob.valores_que_no_caben_en_el_servicio(registros, dgh)) == 1


def test_el_cupo_se_mide_sobre_el_codigo_ya_traducido():
    """El export trae 890793 y en la celda va 39145: el cupo es el mismo."""
    registros = [{"CRNCXC": "HUS0000405315", "SLNSERPRO": "39145", "CROVALOBJ": 50}]
    dgh = {"HUS0000405315": [_linea("890793", "CONSULTA DE URGENCIAS", 100)]}
    assert ob.valores_que_no_caben_en_el_servicio(registros, dgh, {"890793": "39145"}) == []


# ─── El homologador tapa los huecos del manual, sin quitarle el mando ───────


def test_el_homologador_trae_lo_que_el_manual_no_tiene(tmp_path):
    """El 053114 del bloqueo simpático no está en el manual; el homologador sí."""
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = "CUPS"
    for _ in range(5):
        ws.append([])
    ws.append(["ORDEN", "CUPS VIGENTE", "DESCRIPCIÓN", "Código SOAT", "Descripción SOAT"])
    ws.append([1, "053114", "BLOQUEO SIMPATICO REGIONAL", "1503", "BLOQUEOS SIMPATICOS"])
    ws.append([2, "814505", "RECONSTRUCCION LIGAMENTO CRUZADO", "13725", "CORRECCION LIGAMENTARIA"])
    ruta = tmp_path / "HOMOLOGADOR.xlsx"
    wb.save(str(ruta))
    assert ob.leer_homologador_cups_soat(ruta) == {"053114": "1503", "814505": "13725"}


# ─── Anclar en los servicios que DGH tiene glosados ─────────────────────────
#
# El cambio de fondo del 22-09-2026. Se venía partiendo de la glosa del ADRES
# y buscándole un servicio; es al revés. En la HUS0000462678, DGH tiene 88
# renglones por $16.024.268 —lo que el ADRES reporta, con $97 de diferencia—
# y el detalle del ADRES traía 111 glosas por $18.933.217: no sobra plata,
# sobran causales repetidas sobre el mismo servicio.


def test_un_renglon_por_servicio_del_dgh_con_su_valor():
    filas = [("HUS0000462678", "FA2702", 97900, OBS_CONSULTA)]
    dgh = {"HUS0000462678": [_linea("39145", "CONSULTA DE URGENCIAS", 97900)]}
    trazas: list[dict] = []
    regs, _ = ob.armar_desde_el_dgh(filas, IDX, fecha=FECHA, servicios_dgh=dgh, trazas=trazas)
    assert len(regs) == 1
    assert regs[0]["SLNSERPRO"] == "39145"
    assert regs[0]["CROVALOBJ"] == 97900


def test_el_valor_es_el_del_servicio_en_dgh():
    """El tope que DGH acepta es el valor del servicio, no el de la glosa."""
    filas = [("HUS0000462678", "FA2702", 409500, OBS_CONSULTA)]
    dgh = {"HUS0000462678": [_linea("39145", "CONSULTA DE URGENCIAS", 72000)]}
    regs, _ = ob.armar_desde_el_dgh(filas, IDX, fecha=FECHA, servicios_dgh=dgh)
    assert regs[0]["CROVALOBJ"] == 72000


def test_el_codigo_del_export_se_traduce_al_que_dgh_muestra():
    """El export trae 873122 y DGH muestra 21101: el manual los amarra."""
    obs = _obs("4308- mayor valor ", "21101", "Antebrazo", "69.700")
    filas = [("HUS0000462678", "TA0801", 69700, obs)]
    dgh = {"HUS0000462678": [_linea("873122", "RADIOGRAFIA DE ANTEBRAZO", 69700)]}
    regs, _ = ob.armar_desde_el_dgh(
        filas, IDX, fecha=FECHA, servicios_dgh=dgh, manual={"873122": "21101"}
    )
    assert regs[0]["SLNSERPRO"] == "21101"


def test_la_causal_repetida_sobre_el_mismo_servicio_no_entra():
    """El hemocultivo venía 2 veces en el ADRES y DGH lo tiene 1 vez."""
    obs = _obs("4010- ítem ya cobrado ", "19514", "Hemocultivo", "97.900")
    filas = [
        ("HUS0000462678", "FA2702", 97900, obs),
        ("HUS0000462678", "SO0801", 97900, obs),
    ]
    dgh = {"HUS0000462678": [_linea("19514", "HEMOCULTIVO", 97900)]}
    regs, avisos = ob.armar_desde_el_dgh(filas, IDX, fecha=FECHA, servicios_dgh=dgh)
    assert len(regs) == 1
    assert any("no entraron" in a for a in avisos)


def test_cada_repeticion_del_dgh_se_lleva_su_glosa():
    """Tres hemocultivos glosados y tres renglones en DGH: uno para cada uno."""
    obs = _obs("4010- ítem ya cobrado ", "19514", "Hemocultivo", "97.900")
    filas = [("HUS0000462678", "FA2702", 97900, obs)] * 3
    dgh = {"HUS0000462678": [_linea("19514", "HEMOCULTIVO", 97900) for _ in range(3)]}
    regs, _ = ob.armar_desde_el_dgh(filas, IDX, fecha=FECHA, servicios_dgh=dgh)
    assert len(regs) == 3
    assert sum(r["CROVALOBJ"] for r in regs) == 293700


def test_el_dispositivo_sin_codigo_se_empareja_por_nombre():
    obs = "4010- ítem ya cobrado -COLLAR CERVICAL PARA INMOVILIZACION TALLA S-Dispositivos Médicos-"
    filas = [("HUS0000462678", "FA2702", 90800, obs)]
    dgh = {"HUS0000462678": [_linea("FMQ0319-S", "COLLAR CERVICAL PARA INMOVILIZACION", 90800)]}
    regs, _ = ob.armar_desde_el_dgh(filas, IDX, fecha=FECHA, servicios_dgh=dgh)
    assert regs[0]["SLNSERPRO"] == "FMQ0319-S"


def test_el_servicio_que_el_adres_no_gloso_no_se_objeta():
    filas = [("HUS0000462678", "FA2702", 97900, OBS_CONSULTA)]
    dgh = {
        "HUS0000462678": [
            _linea("39145", "CONSULTA DE URGENCIAS", 97900),
            _linea("19304", "HEMOGRAMA", 34300),
        ]
    }
    regs, avisos = ob.armar_desde_el_dgh(filas, IDX, fecha=FECHA, servicios_dgh=dgh)
    assert len(regs) == 1
    assert any("sin objetar" in a for a in avisos)


def test_se_completa_hasta_lo_que_el_adres_reporta_glosado():
    """HUS0000462534: el primer paso dejaba $8 millones por fuera."""
    obs = "4010- ítem ya cobrado -ALGO QUE NO CRUZA-Dispositivos Médicos-"
    filas = [
        ("HUS0000462534", "FA2702", 97900, OBS_CONSULTA),
        ("HUS0000462534", "FA2702", 500000, obs),
    ]
    dgh = {
        "HUS0000462534": [
            _linea("39145", "CONSULTA DE URGENCIAS", 97900),
            _linea("1501", "RIZOTOMIA", 500000),
        ]
    }
    regs, _ = ob.armar_desde_el_dgh(
        filas, IDX, fecha=FECHA, servicios_dgh=dgh, glosado={"HUS0000462534": 597900}
    )
    assert sum(r["CROVALOBJ"] for r in regs) == 597900
    assert {r["SLNSERPRO"] for r in regs} == {"39145", "1501"}


def test_el_archivo_anclado_en_el_dgh_pasa_las_tres_comprobaciones():
    obs = _obs("4010- ítem ya cobrado ", "19514", "Hemocultivo", "97.900")
    filas = [
        ("HUS0000462678", "FA2702", 97900, obs),
        ("HUS0000462678", "SO0801", 97900, obs),
    ]
    dgh = {"HUS0000462678": [_linea("19514", "HEMOCULTIVO", 97900)]}
    regs, _ = ob.armar_desde_el_dgh(filas, IDX, fecha=FECHA, servicios_dgh=dgh)
    assert ob.valores_que_no_caben_en_el_servicio(regs, dgh) == []
    assert ob.codigos_que_la_cuenta_no_tiene(regs, dgh) == []
    assert all(r["SLNSERPRO"] for r in regs)


def test_crotipobj_se_decide_con_las_causales_que_quedaron():
    obs = _obs("3209- sin justificación ", "19514", "Hemocultivo", "97.900")
    filas = [("HUS0000462678", "CL0801", 97900, obs)]
    dgh = {"HUS0000462678": [_linea("19514", "HEMOCULTIVO", 97900)]}
    regs, _ = ob.armar_desde_el_dgh(filas, IDX, fecha=FECHA, servicios_dgh=dgh)
    assert regs[0]["CROTIPOBJ"] == 1


# ─── El valor que DGH dijo al grabar manda sobre el del export ──────────────
#
# El cargue del 22-09-2026 dejó 9 facturas por fuera. En la HUS0000466660 la
# bomba de infusión FMQ0158 vale $82.236 en el export y $82.234 en DGH —lo dijo
# DGH al grabar ese mismo día— y se objetó por $82.236.


def _errores_al_grabar(tmp_path: Path, mensajes: list[tuple[str, str]]) -> Path:
    """La hoja VALIDACIONIMPORTACION que DGH devuelve al grabar."""
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = "VALIDACIONIMPORTACION"
    ws.append(["Documento", "Validacion", "MensajeValidacion", "FilaValidacion"])
    for documento, mensaje in mensajes:
        ws.append([documento, f"Detalle Objeción {documento}", mensaje, None])
    ruta = tmp_path / "ERRORES_2.xlsx"
    wb.save(str(ruta))
    return ruta


def _subido(tmp_path: Path, documentos: dict[str, str]) -> Path:
    """El OBJECIONES que se subió: dice qué factura es cada documento."""
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.append(list(ob.COLUMNAS))
    for documento, factura in documentos.items():
        fila = [None] * len(ob.COLUMNAS)
        fila[ob.COLUMNAS.index("CDCONSEC")] = documento
        fila[ob.COLUMNAS.index("CRNCXC")] = factura
        ws.append(fila)
    ruta = tmp_path / "SUBIDO.xlsx"
    wb.save(str(ruta))
    return ruta


VALOR_DGH = (
    "ENTIDAD: (DG.Entidades.Cartera.CRENRecepcionObjecionDetalle)  _x000d_\n"
    "El VALOR OBJECION no puede ser mayor al valor del servicio (82.234,00)."
)
TOTAL_DGH = (
    "ENTIDAD: (DG.Entidades.Cartera.CRENRecepcionObjecionDetalle)  _x000d_\n"
    "El TOTAL de conceptos objetados al servicio 35102 (67.600,00) es mayor que el "
    "valor del servicio(33.800,00)."
)


def test_lee_lo_que_dgh_dice_que_vale_cada_servicio(tmp_path):
    err = _errores_al_grabar(tmp_path, [("31", VALOR_DGH), ("33", TOTAL_DGH)])
    sub = _subido(tmp_path, {"31": "HUS0000466660", "33": "HUS0000467077"})
    assert ob.leer_valores_de_dgh([(err, sub)]) == {
        "HUS0000466660": {82234},
        "HUS0000467077": {33800},
    }


def test_el_documento_que_no_esta_en_el_subido_no_se_inventa(tmp_path):
    err = _errores_al_grabar(tmp_path, [("99", VALOR_DGH)])
    sub = _subido(tmp_path, {"31": "HUS0000466660"})
    assert ob.leer_valores_de_dgh([(err, sub)]) == {}


def test_el_renglon_redondeado_distinto_baja_a_lo_de_dgh():
    dgh = {
        "HUS0000466660": [
            _linea("FMQ0158", "EQUIPO DE BOMBA DE INFUSION", 82236),
            _linea("793711", "REDUCCION ABIERTA DE FRACTURA DE PERONE", 2264000),
        ]
    }
    avisos = ob.ajustar_al_valor_de_dgh(dgh, {"HUS0000466660": {82234}})
    assert [x.valor for x in dgh["HUS0000466660"]] == [82234, 2264000]
    assert any("82,236" in a and "82,234" in a for a in avisos)


def test_si_el_export_ya_trae_el_valor_de_dgh_no_se_toca_nada():
    dgh = {"HUS0000466660": [_linea("FMQ0158", "BOMBA", 82234), _linea("X", "OTRO", 82236)]}
    assert ob.ajustar_al_valor_de_dgh(dgh, {"HUS0000466660": {82234}}) == []
    assert [x.valor for x in dgh["HUS0000466660"]] == [82234, 82236]


def test_nunca_se_sube_un_valor():
    """DGH dice 477.141 y el export 477.140: objetar un peso de menos no se rechaza."""
    dgh = {"HUS0000466916": [_linea("FMQ0168", "FILTROS HMEF", 477140)]}
    assert ob.ajustar_al_valor_de_dgh(dgh, {"HUS0000466916": {477141}}) == []
    assert dgh["HUS0000466916"][0].valor == 477140


def test_si_dos_renglones_podrian_ser_no_se_adivina():
    dgh = {"HUS0000466660": [_linea("A", "UNO", 82236), _linea("B", "DOS", 82240)]}
    avisos = ob.ajustar_al_valor_de_dgh(dgh, {"HUS0000466660": {82234}})
    assert [x.valor for x in dgh["HUS0000466660"]] == [82236, 82240]
    assert any("no se tocó" in a for a in avisos)


def test_lo_que_esta_lejos_no_es_redondeo():
    dgh = {"HUS0000466660": [_linea("FMQ0158", "BOMBA", 90000)]}
    assert ob.ajustar_al_valor_de_dgh(dgh, {"HUS0000466660": {82234}}) == []
    assert dgh["HUS0000466660"][0].valor == 90000


def test_el_archivo_de_grabar_por_errores_avisa_con_que_opcion_va(tmp_path, caplog):
    err = _errores_al_grabar(tmp_path, [("31", VALOR_DGH)])
    with pytest.raises(SystemExit):
        ob.leer_veredicto_dgh([err])
    assert "--errores-al-grabar" in caplog.text


# ─── Cuando DGH rechaza la traducción del manual, va el código de la glosa ──
#
# Cargue del 24-09-2026 (pantalla de Validación Proceso Importación):
# - HUS0000467077, ecografía 881701: DGH rechazó el 31122 del manual; la glosa
#   nombra 31108, que DGH le había aceptado a esa misma cuenta el 21-09.
# - HUS0000462496 y HUS0000463165, catéter yugular 389102: DGH rechazó el
#   37504; la glosa nombra 9185, que DGH aceptó en la HUS0000468465.
# Sin rechazo, la traducción se queda: en la HUS0000465872 la misma ecografía
# entró con 31122.

OBS_ECO_RINON = "4010- ítem ya cobrado -Riñones, bazo, aorta o adrenales-Procedimientos-31108"
OBS_CATETER = (
    "4010- ítem ya cobrado -Colocación catéter venoso central, subclavio, "
    "femoral, yugular o peritoneal por punción-Procedimientos-9185"
)


def _eco(valor: int = 160500, veces: int = 1) -> dict[str, list[LineaDgh]]:
    return {
        "HUS0000467077": [
            _linea("881701", "ECOGRAFIA COMO GUIA PARA PROCEDIMIENTOS", valor) for _ in range(veces)
        ]
    }


def test_si_dgh_rechazo_la_traduccion_va_el_codigo_que_nombra_la_glosa():
    filas = [("HUS0000467077", "FA2702", 160500, OBS_ECO_RINON)]
    v = {"HUS0000467077": {"ok": {"31108"}, "mal": {"31122"}}}
    trazas: list[dict] = []
    regs, _ = ob.armar_desde_el_dgh(
        filas,
        IDX,
        fecha=FECHA,
        servicios_dgh=_eco(),
        manual={"881701": "31122"},
        trazas=trazas,
        veredicto=v,
    )
    assert regs[0]["SLNSERPRO"] == "31108"
    assert "31122" in trazas[0]["aviso"]


def test_vale_el_codigo_que_dgh_acepto_en_otra_cuenta():
    """El 9185 lo aceptó DGH en la 468465; en la 462496 rechazó el 37504."""
    filas = [("HUS0000462496", "SO3601", 173200, OBS_CATETER)]
    dgh = {"HUS0000462496": [_linea("389102", "INSERCION DE CATETER YUGULAR", 173200)]}
    v = {
        "HUS0000462496": {"ok": set(), "mal": {"37504"}},
        "HUS0000468465": {"ok": {"9185"}, "mal": set()},
    }
    regs, _ = ob.armar_desde_el_dgh(
        filas, IDX, fecha=FECHA, servicios_dgh=dgh, manual={"389102": "37504"}, veredicto=v
    )
    assert regs[0]["SLNSERPRO"] == "9185"


def test_sin_rechazo_de_dgh_la_traduccion_se_queda():
    """HUS0000465872: la ecografía entró con 31122 aunque DGH también aceptaba 31108."""
    filas = [("HUS0000465872", "FA2702", 160500, OBS_ECO_RINON)]
    dgh = {"HUS0000465872": [_linea("881701", "ECOGRAFIA COMO GUIA", 160500)]}
    v = {"HUS0000465872": {"ok": {"31108"}, "mal": set()}}
    regs, _ = ob.armar_desde_el_dgh(
        filas, IDX, fecha=FECHA, servicios_dgh=dgh, manual={"881701": "31122"}, veredicto=v
    )
    assert regs[0]["SLNSERPRO"] == "31122"


def test_si_dgh_nunca_acepto_el_de_la_glosa_no_se_cambia_a_ciegas():
    filas = [("HUS0000467077", "FA2702", 160500, OBS_ECO_RINON)]
    v = {"HUS0000467077": {"ok": set(), "mal": {"31122"}}}
    regs, _ = ob.armar_desde_el_dgh(
        filas, IDX, fecha=FECHA, servicios_dgh=_eco(), manual={"881701": "31122"}, veredicto=v
    )
    assert regs[0]["SLNSERPRO"] == "31122"


def test_el_codigo_de_otro_renglon_no_se_le_pone_a_este():
    """Si otro renglón de la cuenta se traduce al código de la glosa, es de él."""
    filas = [("HUS0000467077", "FA2702", 160500, OBS_ECO_RINON)]
    dgh = {
        "HUS0000467077": [
            _linea("881701", "ECOGRAFIA COMO GUIA PARA PROCEDIMIENTOS", 160500),
            _linea("881302", "ECOGRAFIA DE ABDOMEN", 90000),
        ]
    }
    v = {"HUS0000467077": {"ok": {"31108"}, "mal": {"31122"}}}
    regs, _ = ob.armar_desde_el_dgh(
        filas,
        IDX,
        fecha=FECHA,
        servicios_dgh=dgh,
        manual={"881701": "31122", "881302": "31108"},
        veredicto=v,
    )
    assert regs[0]["SLNSERPRO"] == "31122"


def test_el_codigo_de_la_glosa_no_lo_deshacen_los_pasos_de_despues():
    """Ni el reparto por cupo ni el cambio de códigos lo devuelven al 31122."""
    filas = [("HUS0000467077", "FA2702", 160500, OBS_ECO_RINON)] * 2
    dgh = _eco(veces=2)
    v = {"HUS0000467077": {"ok": {"31108"}, "mal": {"31122"}}}
    manual = {"881701": "31122"}
    trazas: list[dict] = []
    regs, _ = ob.armar_desde_el_dgh(
        filas, IDX, fecha=FECHA, servicios_dgh=dgh, manual=manual, trazas=trazas, veredicto=v
    )
    assert ob.cambiar_los_que_la_cuenta_no_tiene(regs, trazas, dgh, manual, v) == 0
    regs, trazas, movidas, partidas = ob.repartir_por_capacidad(regs, trazas, dgh, manual, v)
    assert [r["SLNSERPRO"] for r in regs] == ["31108", "31108"]
    assert (movidas, partidas) == (0, 0)
    assert ob.valores_que_no_caben_en_el_servicio(regs, dgh, manual) == []
    assert ob.codigos_que_la_cuenta_no_tiene(regs, dgh, manual, v) == []
