"""Los huecos del generador del Dispensario que dejó ver el lote del 30-11-2026.

CASO REAL. Yesid mandó `DETALLE.xlsx`, un export del DGH de 9 columnas con 25
glosas del Dispensario, y pidió: «ayudame a darle una respuesta a estas glosas
que son de dispensario». `gen_lote.py`:

1. no corría: exigía la columna de la entidad y la del ValorObjecion de la
   objeción, que ese export no trae;
2. a la TA0601 del FMQ1352 («SIN LISTADO DE PRECIOS») no la mandaba a PARA
   CONFIRMAR, porque el módulo del 17-09 solo reconocía «LISTA DE PRECIOS»;
3. a las 2 SO6101 por la fecha del RIPS les ponía la plantilla de falta de
   soporte, que no contesta eso, y pedía el levantamiento dos veces.

Además, «ADICIONAL SE GLOSA MAYOR VALOR» no contaba como un segundo motivo: el
mayor valor quedaba sin contestar y el escrito llevaba la cifra (DS-08).

Ese día se corrigió a mano en el Excel. Lo que decidió Yesid el 30-11-2026:
- la plantilla del RIPS es el texto del 30-11 «con la norma según la fecha»
  (DS-29);
- en las plantillas que pedían el levantamiento dos veces, se quita la petición
  de la plantilla y queda la del cierre (DS-30).
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest
from openpyxl import Workbook, load_workbook

RAIZ = Path(__file__).resolve().parents[2]
CARPETA = RAIZ / "tools" / "glosas_dispensario"
GEN = CARPETA / "gen_lote.py"
sys.path.insert(0, str(CARPETA))

import glosa_motor as gm  # noqa: E402
from app.services import factura_de_compra  # noqa: E402

# Tal como llegaron en DETALLE.xlsx (hoja DETALLE, 30-11-2026).
FMQ_LISTADO = (
    "TA0601 TARIFAS-DISPOSITIVOS MÉDICOS - LOS CARGOS POR DISPOSITIVOS MÉDICOS QUE VIENEN RELACIONADOS "
    "O JUSTIFICADOS EN LOS SOPORTES DE COBRO PRESENTAN DIFERENCIAS CON LOS VALORES PACTADOS O "
    "ESTABLECIDOS POR LA NORMA: SE GLOSA INSUMO SIN LISTADO DE PRECIOS PARA VERIFICACION DEL VALOR "
    "FACTURADO$145800"
)
_ENCABEZADO_SO6101 = (
    "SO6101 SOPORTES-REGISTRO INDIVIDUAL DE PRESTACIONES DE SERVICIOS DE SALUD - EN EL CASO DE QUE "
    "UNO O VARIOS CAMPOS DE RIPS PRESENTE INCONSISTENCIAS CON LA ATENCIÓN PRESTADA: "
)
RIPS_570098 = (
    _ENCABEZADO_SO6101 + "SE GLOSA EL TOTAL DE LA FACTURA YA QUE PRESENTA INCONSISTENCIA EN LA "
    "FECHA DE INGRESO REGISTRADA EN RIPS CON LA FECHA DE INGRESO DE LA FACTURA ELECTRONICA "
    "ADJUNTA$80775"
)
RIPS_570064 = (
    _ENCABEZADO_SO6101
    + "SE GLOSA EL TOTAL DE LA FACTURA POR INCONSISTENCIA EN EL RIPS EN LA FECHA "
    "DE INGRESO CON RESPECTO A LA FECHA DE INGRESO EN FACTURA ELECTRONICA ANEXA ADICIONAL SE GLOSA "
    "MAYOR VALOR COBRADO SE RECONOCE SEGÚN ACTA DE RECONOCIMIENTO DEL GASTO A TARIFAS DEL CONTRATO "
    "440 PARA ATENCIONES SIN RESPALDO PRESUPUESTAL SIN MODIFICATORIO PARA INCREMENTO PARA LA "
    "ANUALIDAD 2026 SE AJUSTA LA DIFERENCIA 16209 PESOS$247765"
)
_ENCABEZADO_TA0801 = (
    "TA0801 TARIFAS-APOYO DIAGNÓSTICO - LOS CARGOS POR APOYO DIAGNÓSTICO QUE VIENEN RELACIONADOS O "
    "JUSTIFICADOS EN LOS SOPORTES DE COBRO PRESENTAN DIFERENCIAS CON LOS VALORES PACTADOS O "
    "ESTABLECIDOS POR LA NORMA.: "
)
ACTA_440 = (
    _ENCABEZADO_TA0801
    + "SE GLOSA MAYOR VALOR COBRADO SE RECONOCE SEGÚN ACTA DE RECONOCIMIENTO DEL "
    "GASTO A TARIFAS DEL CONTRATO 440 PARA ATENCIONES SIN RESPALDO PRESUPUESTAL SIN MODIFICATORIO "
    "PARA INCREMENTO PARA LA ANUALIDAD 2026 SE AJUSTA LA DIFERENCIA$19530"
)
SIN_ACUERDO_SOAT = (
    _ENCABEZADO_TA0801 + "SE GLOSA MAYOR VALOR COBRADO IPS SIN ACUERDO DE VOLUNTADES VIGENTE NI "
    "COTIZACIÓN PREVIA FIRMADA POR ORDENADOR DEL GASTO SE RECONOCE SOAT UVB SEGUN DECRETO 1760 DE "
    "2022. SE AJUSTA LA DIFERENCIA$1700"
)

# El cuerpo que Yesid escogió el 30-11 (DS-29), palabra por palabra.
CUERPO_RIPS = (
    "LA OBJECIÓN NO CUESTIONA QUE EL SERVICIO SE HAYA PRESTADO NI SU PERTINENCIA: SE FUNDA EN UNA "
    "DIFERENCIA ENTRE LA FECHA DE INGRESO REGISTRADA EN EL RIPS Y LA DE LA FACTURA ELECTRÓNICA. EL "
    "RIPS ES EL SOPORTE DE INFORMACIÓN DE LA FACTURA ELECTRÓNICA DE VENTA EN SALUD (RESOLUCIÓN 948 DE "
    "2026; PARA LO PRESTADO ANTES DEL 14 DE MAYO DE 2026, RESOLUCIÓN 2275 DE 2023), Y UNA DIFERENCIA "
    "EN UNO DE SUS CAMPOS NO DESVIRTÚA LA PRESTACIÓN DEL SERVICIO NI CONVIERTE EN INDEBIDO SU COBRO. "
    "CORRESPONDE A QUIEN OBJETA MOTIVAR Y SOPORTAR LA GLOSA (RESOLUCIÓN 2284 DE 2023), Y UNA "
    "DIFERENCIA DE FECHA EN UN CAMPO DEL REGISTRO NO MOTIVA EL DESCONOCIMIENTO DEL VALOR TOTAL DE "
    "UNA ATENCIÓN CUYA PRESTACIÓN LA PROPIA OBJECIÓN NO DISCUTE. EL HOSPITAL PONE A DISPOSICIÓN DE LA "
    "ENTIDAD EL RIPS DE LA FACTURA Y EL REGISTRO CLÍNICO DE LA ATENCIÓN."
)
PETICION = "SE SOLICITA EL LEVANTAMIENTO"
CIERRE = "POR LO EXPUESTO, SE SOLICITA EL LEVANTAMIENTO TOTAL DE LA GLOSA Y EL PAGO ÍNTEGRO DE LO FACTURADO."


# ─── 1. «LISTADO DE PRECIOS» ──────────────────────────────────────────────


@pytest.mark.parametrize(
    "obs, es",
    [
        (FMQ_LISTADO, True),
        ("SE GLOSA INSUMO SIN LISTA DE PRECIOS", True),
        ("NO SE ADJUNTA FACTURA DE COMPRA", True),
        (RIPS_570098, False),
        (ACTA_440, False),
    ],
)
def test_el_listado_de_precios_es_de_este_lote(obs, es):
    assert factura_de_compra.es_de_este_lote(obs) is es


def test_el_fmq_sin_listado_de_precios_lleva_el_aviso_del_2_8_8():
    caso = factura_de_compra.clasificar_renglon(
        codigo="FMQ1352",
        descripcion="SISTEMA PARA ADMINISTRACION DE MEDIOS DE CONTRASTE CT 9000 JERINGA X 200ML",
        observacion=gm.lo_que_dice_la_entidad(FMQ_LISTADO),
        causal="TA0601",
        fecha=None,
        objetado=145800,
    )
    assert caso["tipo"] == "FUERA DEL ANEXO"
    assert "2.8.8" in caso["verificar"] and "Costos" in caso["verificar"]


# ─── 2. La SO61 por la fecha del RIPS (DS-29) ─────────────────────────────


@pytest.mark.parametrize("obs", [RIPS_570098, RIPS_570064])
def test_las_dos_so6101_del_30_11_van_con_la_plantilla_del_rips(obs):
    assert gm.clasificar("SO6101", obs) == "RIPS_FECHA"


@pytest.mark.parametrize(
    "code, dice",
    [
        # Un campo del RIPS que no es una fecha: sigue en soporte.
        ("SO6101", "SE GLOSA POR INCONSISTENCIA EN EL CODIGO DEL DIAGNOSTICO REGISTRADO EN RIPS"),
        # Una fecha que no es del RIPS: tampoco.
        ("SO6101", "SE GLOSA POR LA FECHA DE LA ORDEN MEDICA"),
    ],
)
def test_lo_que_no_es_la_fecha_del_rips_sigue_en_soporte(code, dice):
    # El encabezado del DGH ya dice «CAMPOS DE RIPS»: no cuenta.
    assert gm.clasificar(code, _ENCABEZADO_SO6101 + dice + "$1000") == "SOPORTE"


def test_una_so_que_no_es_61_no_va_a_la_plantilla_del_rips():
    obs = "SO4201 SOPORTES-X: SE GLOSA FECHA DE INGRESO DEL RIPS DISTINTA$1000"
    assert gm.clasificar("SO4201", obs) == "SOPORTE"


@pytest.mark.parametrize("con_contrato", [False, True])
def test_el_texto_del_rips_es_el_que_escogio_yesid(con_contrato):
    texto, tipo = gm.redactar(
        "HUS0000570098",
        "SO6101",
        "890348",
        "CONSULTA DE CONTROL O DE SEGUIMIENTO POR ESPECIALISTA EN GENETICA MEDICA",
        80775,
        RIPS_570098,
        con_contrato=con_contrato,
    )
    assert tipo == "RIPS_FECHA"
    assert "OBJETADO BAJO EL CONCEPTO SO6101: " + CUERPO_RIPS + " " + CIERRE in texto
    assert texto.count(PETICION) == 1
    # No es la plantilla de falta de soporte, ni afirma lo que dice el RIPS (MG-03).
    assert "AUSENCIA DE SOPORTE" not in texto and "1995 DE 1999" not in texto
    assert "440" not in texto
    # Es SO, no tarifa: lleva el valor objetado.
    assert "($80.775)" in texto


def test_el_rips_con_mayor_valor_contesta_los_dos_sin_cifras():
    texto, tipo = gm.redactar(
        "HUS0000570064",
        "SO6101",
        "890245H",
        "CONSULTA DE PRIMERA VEZ POR ESPECIALISTA EN ENDOCRINOLOGIA PEDIATRICA",
        247765,
        RIPS_570064,
    )
    assert tipo == "RIPS_FECHA"
    assert CUERPO_RIPS in texto
    assert (
        "EN CUANTO AL MAYOR VALOR QUE LA OBJECIÓN ALEGA ADEMÁS, EL VALOR FACTURADO CORRESPONDE"
        in texto
    )
    assert "$" not in texto  # DS-08: contesta un mayor valor
    assert "440" not in texto
    assert texto.count(PETICION) == 1


@pytest.mark.parametrize(
    "obs, alega",
    [
        (RIPS_570064, True),
        ("SE GLOSA NO LUGAR A COBRO ADEMÁS MVC SEGÚN CONTRATO", True),
        ("SE GLOSA POR INCONSISTENCIA ADICIONALMENTE MAYOR VALOR COBRADO", True),
        (RIPS_570098, False),
        # «Adicional» solo no es un mayor valor.
        ("SE GLOSA COBRO ADICIONAL DE INSUMOS NO PACTADOS", False),
    ],
)
def test_adicional_se_glosa_mayor_valor_es_un_segundo_motivo(obs, alega):
    assert gm.alega_ademas_mvc(obs) is alega


# ─── 3. Una sola petición de levantamiento (DS-30) ────────────────────────


@pytest.mark.parametrize(
    "code, cups, serv, obs, tipo",
    [
        ("SO0701", "224249-2", "IOBITRIDOL", "SO0701 SIN SOPORTE$103000", "SOPORTE"),
        (
            "CL0201",
            "S12101",
            "ESTANCIA",
            "EL DIAGNOSTICO NO GUARDA CORRESPONDENCIA CON LA ESTANCIA FACTURADA",
            "PERTINENCIA",
        ),
        (
            "FA1101",
            "881432",
            "ECOGRAFIA",
            "PROCEDIMIENTO INCLUIDO EN OTRO SERVICIO",
            "PROC_INDEPENDIENTE",
        ),
        (
            "FA0701",
            "224249-2",
            "IOBITRIDOL 300 MG",
            "MEDICAMENTO MEDIO DE CONTRASTE NO SE JUSTIFICA LA CANTIDAD",
            "INSUMO_MEDICAMENTO",
        ),
        ("SO6101", "890348", "CONSULTA", RIPS_570098, "RIPS_FECHA"),
    ],
)
@pytest.mark.parametrize("con_contrato", [False, True])
def test_el_levantamiento_se_pide_una_sola_vez(code, cups, serv, obs, tipo, con_contrato):
    texto, t = gm.redactar("HUS0000000001", code, cups, serv, 1000, obs, con_contrato=con_contrato)
    assert t == tipo
    assert texto.count(PETICION) == 1, texto
    assert CIERRE in texto  # la del cierre de siempre (DS-07)
    assert texto.endswith("GLOSASYDEVOLUCIONES@HUS.GOV.CO.")


# ─── 4. El export DETALLE de 9 columnas ───────────────────────────────────

COLS_DETALLE = [
    "FacturaCartera.Factura",
    "ListadoConceptos.ConceptoObjecion.Codigo",
    "ListadoConceptos.Oid",
    "ListadoConceptos.ConceptoObjecion.Nombre",
    "ListadoConceptos.ServicioProductoFactura.Codigo",
    "ListadoConceptos.ServicioProductoFactura.Descripcion",
    "ListadoConceptos.ValorObjecion",
    "ListadoConceptos.ServicioProductoFactura.CentroCosto.CodigoNombreCentro",
    "ListadoConceptos.Observaciones",
]
_NOMBRE_TA08 = "Los cargos por apoyo diagnóstico … presentan diferencias con los valores pactados"
FILAS_DETALLE = [
    ["HUS0000568995", "TA0801", "1606180", _NOMBRE_TA08, "898015H", "CITOLOGIA", 1700, "734201 - PATOLOGIA", SIN_ACUERDO_SOAT],
    ["HUS0000569247", "TA0801", "1606197", _NOMBRE_TA08, "879301AMB", "TAC DE TORAX", 19530, "734103 - TOMOGRAFIA", ACTA_440],
    ["HUS0000569247", "TA0801", "1606198", _NOMBRE_TA08, "879420AMB", "TAC DE ABDOMEN", 25443, "734103 - TOMOGRAFIA", ACTA_440.replace("$19530", "$25443")],
    ["HUS0000569247", "TA0601", "1606199", "Los cargos por dispositivos médicos …", "FMQ1352", "JERINGA CT 9000 X 200ML", 145800, "734101 - RADIOGRAFIA", FMQ_LISTADO],
    ["HUS0000570064", "SO6101", "1606178", "Campos de RIPS …", "890245H", "CONSULTA ENDOCRINOLOGIA PEDIATRICA", 247765, "731101 - CONSULTA EXTERNA", RIPS_570064],
    ["HUS0000570098", "SO6101", "1606179", "Campos de RIPS …", "890348", "CONSULTA GENETICA MEDICA", 80775, "731101 - CONSULTA EXTERNA", RIPS_570098],
]  # fmt: skip


def _detalle(tmp_path, filas=FILAS_DETALLE, cols=COLS_DETALLE) -> Path:
    src = tmp_path / "DETALLE.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "DETALLE"
    ws.append(cols)
    for f in filas:
        ws.append(f)
    wb.save(src)
    return src


def _gen(tmp_path, src, *extra):
    out = tmp_path / "salida.xlsx"
    r = subprocess.run(
        [sys.executable, str(GEN), str(src), str(out), *extra],
        capture_output=True,
        text=True,
        cwd=tmp_path,
    )
    return r, out


def test_sin_la_entidad_el_bot_no_adivina(tmp_path):
    r, out = _gen(tmp_path, _detalle(tmp_path))
    assert r.returncode != 0
    assert "--todas-del-dispensario" in r.stderr
    assert not out.exists()


def test_el_detalle_del_30_11_sale_completo_con_la_opcion(tmp_path):
    r, out = _gen(tmp_path, _detalle(tmp_path), "--todas-del-dispensario")
    assert r.returncode == 0, r.stderr
    assert "se tomaron todas como del Dispensario" in r.stdout
    assert "Problemas de formato: NINGUNO" in r.stdout
    wb = load_workbook(out)
    filas = list(wb["Respuestas Glosa"].iter_rows(min_row=2, values_only=True))
    assert [(f[0], f[1]) for f in filas] == [
        ("HUS0000568995", 1),
        ("HUS0000569247", 1),
        ("HUS0000569247", 2),
        ("HUS0000569247", 3),
        ("HUS0000570064", 1),
        ("HUS0000570098", 1),
    ]
    assert sum(f[4] for f in filas) == 1700 + 19530 + 25443 + 145800 + 247765 + 80775
    assert all(f[5] == 0 and f[6] == "RE9901" for f in filas)
    for f in filas:
        assert f[7].count(PETICION) == 1, f[7]
        assert "440" not in f[7]
    rips = {f[0]: f[7] for f in filas if f[2] == "SO6101"}
    assert all(CUERPO_RIPS in t for t in rips.values())
    # La TA0601 del FMQ1352 sube con la plantilla del motor y queda en PARA CONFIRMAR.
    assert "ANEXAR" not in filas[3][7]
    pc = list(wb["PARA CONFIRMAR"].iter_rows(min_row=2, values_only=True))
    assert [(p[0], p[1]) for p in pc] == [("HUS0000569247", 3)]
    assert "2.8.8" in pc[0][5]
    assert re.search(r"'RIPS_FECHA': 2", r.stdout)


def test_con_la_columna_de_la_entidad_la_opcion_no_mete_a_otra_entidad(tmp_path):
    cols = COLS_DETALLE + ["FacturaCartera.PlanBeneficio.Contrato.Entidad.NombreEntidad"]
    filas = [
        FILAS_DETALLE[0] + ["DISPENSARIO MEDICO BUCARAMANGA MEBUG"],
        FILAS_DETALLE[5] + ["NUEVA EPS S.A."],
    ]
    r, out = _gen(tmp_path, _detalle(tmp_path, filas, cols), "--todas-del-dispensario")
    assert r.returncode == 0, r.stderr
    assert "se tomaron todas como del Dispensario" not in r.stdout
    filas_salida = list(
        load_workbook(out)["Respuestas Glosa"].iter_rows(min_row=2, values_only=True)
    )
    assert [f[0] for f in filas_salida] == ["HUS0000568995"]
