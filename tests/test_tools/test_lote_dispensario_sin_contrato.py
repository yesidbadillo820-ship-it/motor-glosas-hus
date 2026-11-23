"""El bot de lotes del Dispensario después del 30-07-2026 (26-10-2026).

El Contrato 440-DIGSA/DMBUG-2025 rigió hasta el 30-07-2026, sin prórroga. Para
servicios desde el 31-07-2026 el escrito NO lo menciona (DS-09): decir que
venció es darle el argumento a la entidad, y decir que está vigente es falso.
Las plantillas del bot (`glosa_motor.py`) lo citaban en casi todas sus
respuestas; Yesid ratificó DS-09 el 26-10-2026 para el lote
GLOSAS_Y_DEVOLUCIONES_26_OCTUBRE (237 glosas de tarifas de facturas de
septiembre).

Lo que se prueba:
- por defecto ningún escrito nombra el contrato; `--con-contrato` lo vuelve a
  citar (la plantilla de cada glosa se corrigió en los dos modos);
- las glosas de tarifas van sin una sola cifra, ni siquiera el valor objetado
  (DS-08);
- si la entidad alega que no hay acuerdo de voluntades, va el texto del área,
  literal (`app/services/acuerdo_de_voluntades.py`), y no si la entidad dice
  que sí hay acuerdo de tarifas;
- osteosíntesis con la Resolución 100 de 2026, no la 194 (DS-12);
- la factura de compra de un dispositivo va con el texto del 17-09 (DS-10), y
  lo que ese texto no puede dar por cierto sube igual (DS-04: ninguna glosa
  sin contestar) y queda además en «PARA CONFIRMAR»; el espacio para el acto
  de Costos (P-24) nunca se sube;
- las CL médicas llevan el profesional de la hoja de Cartera (DS-04).
"""

from __future__ import annotations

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
from app.services.acuerdo_de_voluntades import TEXTO as TEXTO_AREA  # noqa: E402

ENT = "DISPENSARIO MEDICO BUCARAMANGA MEBUG"
COLS = [
    "EstadoCxCObjecion",
    "TipoObjecionTramite",
    "FacturaCartera.PlanBeneficio.Contrato.Entidad.NombreEntidad",
    "FacturaCartera.Factura",
    "FacturaCartera.Fecha",
    "ListadoConceptos.ConceptoObjecion.Codigo",
    "ListadoConceptos.ServicioProductoFactura.Codigo",
    "ListadoConceptos.ServicioProductoFactura.Descripcion",
    "ListadoConceptos.ValorObjecion",
    "ValorObjecion",
    "ListadoConceptos.Observaciones",
]

# Observaciones tal como llegaron el 26-10-2026 (export del DGH, hoja I).
SIN_ACUERDO = (
    "TA0201 TARIFAS-CONSULTAS - EL CARGO PRESENTA DIFERENCIAS CON LOS VALORES PACTADOS O "
    "ESTABLECIDOS POR LA NORMA.: IPS SIN CONTRATO ACTUAL IPS NO ANEXA COTIZACION LISTADO DE "
    "PRECIOS INSTITUCIONALES O ACUERDO ENTRE LAS PARTES SE RECONOCEN COSTOS DE MANUAL TARIFARIO "
    "SOAT ACTUALIZADO AL 2026 INDEXADO A UVB 2026 SE OBJETA DIFERENCIA$168665"
)
ACUERDO_DE_TARIFAS = (
    "TA0801 TARIFAS-APOYO DIAGNÓSTICO - LOS CARGOS PRESENTAN DIFERENCIAS CON LOS VALORES PACTADOS "
    "O ESTABLECIDOS POR LA NORMA.: SE GLOSA HEMOGRAMA IV POR MAYOR VALOR COBRADO NO SE TIENE "
    "CONTRATO SE TIENE ACUERDO DE TARIFAS EN EL CUAL EL VALOR ES DE 17.557 SE GLOSA LA DIFERENCIA "
    "EN EL VALOR COBRADO.$4038"
)
GLOSA_TOTAL = (
    "TA2901 TARIFAS-RECARGOS NO PACTADOS - EN LA FACTURA SE ADICIONAN COBROS DE RECARGOS NO "
    "PACTADOS: SE EVIDENCIA QUE EL VALOR FACTURADO EXCEDE EL VALOR ESTABLECIDO POR MANUAL "
    "TARIFARIO UVB VIGENTE PARA LA FECHA DEL SERVICIO VIGENTE PARA EL AÑO 2026 SE GLOSA EL VALOR "
    "TOTAL DE LA FACTURA$80775"
)
COMPRA_ANEXO_9 = (
    "SO0601 SOPORTES-DISPOSITIVOS MÉDICOS - EXISTE AUSENCIA TOTAL PARCIAL O INCONSISTENCIA EN "
    "LOS SOPORTES DE COBRO: SE GLOSA EL 25 PORCIENTO DISPOSITIVO MEDICO NO SOPORTADO CON "
    "FACTURA DE COMPRA$1785100"
)
COMPRA_FMQ = (
    "TA0601 TARIFAS-DISPOSITIVOS MÉDICOS - LOS CARGOS PRESENTAN DIFERENCIAS: SE TIENE TARIFA "
    "PACTADA EN CONTRATO NO SE ENCUENTRA TARIFA EN MANUAL TARIFARIO VIGENTE SOAT VIGENTE UVB NO "
    "SE ADJUNTA COTIZACION O TARIFA PROPIA PARA VERIFICAR VALOR COBRADO SE RECONOCE EL 50 POR "
    "CIENTO DEL VALOR HASTA TANTO ADJUNTEN LISTA DE PRECIOS.$240800"
)


def _fila(fac, code, cups, serv, valor, obs, tipo="Administrativo"):
    return ["Glosa_Inicial", tipo, ENT, fac, "2026-09-21", code, cups, serv, valor, valor, obs]


def _correr(tmp_path, filas, *extra, inicial=None, columnas_inicial=None):
    src, out = tmp_path / "export.xlsx", tmp_path / "salida.xlsx"
    wb = Workbook()
    if inicial is not None:
        ini = wb.active
        ini.title = "INICIAL"
        ini.append(columnas_inicial or ["GESTOR", "FACTURA", "PROFESIONAL(MEDICO)"])
        for f in inicial:
            ini.append(f)
        ws = wb.create_sheet("I")
    else:
        ws = wb.active
        ws.title = "I"
    ws.append(COLS)
    for f in filas:
        ws.append(f)
    wb.save(src)
    # Desde otra carpeta, como lo corre bot_lote_dispensario.py.
    r = subprocess.run(
        [sys.executable, str(GEN), str(src), str(out), *extra],
        capture_output=True,
        text=True,
        cwd=tmp_path,
    )
    assert r.returncode == 0, r.stderr
    return load_workbook(out), r.stdout


def _respuestas(wb):
    return list(wb["Respuestas Glosa"].iter_rows(min_row=2, values_only=True))


LOTE = [
    _fila("HUS0000565903", "TA0201", "39143A-10", "CONSULTA", 168665, SIN_ACUERDO),
    _fila("HUS0000565903", "TA0801", "902210", "HEMOGRAMA IV", 4038, ACUERDO_DE_TARIFAS),
    _fila("HUS0000565794", "TA2901", "898101", "BIOPSIA", 80775, GLOSA_TOTAL),
    _fila("HUS0000565794", "SO0701", "224249-2", "IOBITRIDOL", 103000, "SO0701 SIN SOPORTE$103000"),
]


def test_por_defecto_ningun_escrito_nombra_el_contrato(tmp_path):
    wb, stdout = _correr(tmp_path, LOTE)
    textos = [r[7] for r in _respuestas(wb)]
    assert len(textos) == 4
    assert not any("440" in t or "CONTRATO" in t for t in textos)
    assert "Sin nombrar el contrato (DS-09)" in stdout
    assert "Problemas de formato: NINGUNO" in stdout


def test_con_contrato_salen_los_textos_de_antes(tmp_path):
    wb, _ = _correr(tmp_path, LOTE[:1], "--con-contrato")
    texto = _respuestas(wb)[0][7]
    assert "CONTRATO INTERADMINISTRATIVO NO. 440-DIGSA/DMBUG-2025" in texto
    assert (
        texto
        == gm.redactar(
            "HUS0000565903",
            "TA0201",
            "39143A-10",
            "CONSULTA",
            168665,
            SIN_ACUERDO,
            con_contrato=True,
        )[0]
    )


def test_las_glosas_de_tarifas_van_sin_cifras(tmp_path):
    wb, _ = _correr(tmp_path, LOTE)
    filas = _respuestas(wb)
    for f in filas:
        if f[2].startswith("TA"):
            assert "$" not in f[7], f[1]
        else:
            assert "($103.000)" in f[7]  # las demás conservan el valor objetado


def test_si_alega_que_no_hay_acuerdo_va_el_texto_del_area_literal(tmp_path):
    wb, _ = _correr(tmp_path, LOTE)
    sin_acuerdo, con_acuerdo = _respuestas(wb)[0][7], _respuestas(wb)[1][7]
    assert " ".join(TEXTO_AREA.split()).upper() in sin_acuerdo
    # El texto del área trae su propia petición: no se repite.
    assert sin_acuerdo.count("SE SOLICITA EL LEVANTAMIENTO") == 1
    # La entidad dijo que SÍ hay acuerdo de tarifas: el texto del área diría
    # lo que ella no dijo.
    assert "NO EXISTIRÍA UN ACUERDO DE VOLUNTADES" not in con_acuerdo
    assert "UN VALOR TOMADO DE OTRO DOCUMENTO" in con_acuerdo
    # Ni el hospital dice que no hay acuerdo, ni que el de tarifas es viejo.
    for texto in (sin_acuerdo, con_acuerdo):
        assert "SIN ACUERDO DE LAS PARTES" not in texto
        assert "REFERENCIA ANTERIOR" not in texto


def test_la_glosa_por_el_total_de_la_factura_no_habla_de_diferencia(tmp_path):
    wb, _ = _correr(tmp_path, LOTE)
    total = _respuestas(wb)[2][7]
    assert "DESCUENTA EL VALOR TOTAL DE LO FACTURADO" in total
    assert "NO PROCEDE EL DESCUENTO DEL VALOR GLOSADO" in total
    assert "DIFERENCIA GLOSADA" not in total


@pytest.mark.parametrize("tipo", sorted(gm._SIN_CONTRATO) + ["TARIFA", "TARIFA_SALDO"])
def test_cada_plantilla_tiene_su_version_sin_contrato(tipo):
    texto, _ = gm.arg_sin_contrato(tipo, "SE GLOSA MAYOR VALOR")
    assert "440" not in texto and "CONTRATO" not in texto.upper()


def test_osteosintesis_con_la_resolucion_100():
    texto, _ = gm.arg_sin_contrato("TARIFA_DISPOSITIVO")
    assert "Resolución 100 de 2026 con su Anexo No. 9" in texto
    assert "194" not in texto


def test_si_la_plantilla_cambia_no_se_sube_con_el_contrato(monkeypatch):
    """El reemplazo es exacto: si alguien cambia la plantilla y la cita ya no
    calza, se para en vez de dejar pasar el contrato."""
    monkeypatch.setitem(gm._SIN_CONTRATO, "AUTORIZACION", ("UNA CITA QUE YA NO ESTÁ", "x"))
    with pytest.raises(ValueError, match="AUTORIZACION"):
        gm.arg_sin_contrato("AUTORIZACION")


def test_la_factura_de_compra_de_un_dispositivo_va_con_el_texto_del_17_09(tmp_path):
    # FMO01648 COMPONENTE FEMORAL, del Anexo 9 de la Res. 100: se objeta
    # exactamente el 25 % de su tarifa, para que el módulo no tenga qué avisar.
    from app.services import maos

    ficha = maos.buscar("FMO01648", "2026-09-21")
    objetado = ficha["precio"] * 25 // 100
    obs = COMPRA_ANEXO_9.replace("$1785100", f"${objetado}")
    wb, _ = _correr(
        tmp_path,
        [_fila("HUS0000567047", "SO0601", "FMO01648", "COMPONENTE FEMORAL", objetado, obs)],
    )
    filas = _respuestas(wb)
    assert len(filas) == 1
    assert "PARA CONFIRMAR" not in wb.sheetnames  # nada que avisar
    texto = filas[0][7]
    assert texto.startswith("ESE HUS NO ACEPTA LA GLOSA APLICADA A LA FACTURA HUS0000567047")
    assert "ANEXO NO. 9" in texto and "RESOLUCIÓN NO. 100 DEL 6 DE MARZO DE 2026" in texto
    assert "CARTERA@HUS.GOV.CO" in texto


def test_ninguna_glosa_queda_sin_contestar_y_el_espacio_de_costos_no_se_sube(tmp_path):
    """Un insumo fuera del Anexo 9 (FMQ): el texto del 17-09 trae el espacio
    para el acto de Costos (P-24), que no puede llegar así al SIMED. DS-04: la
    glosa sube igual, con la plantilla del motor, y queda marcada aparte."""
    wb, stdout = _correr(
        tmp_path,
        [
            _fila("HUS0000566774", "TA0601", "FMQ0193", "SUTURA DE ANCLAJE", 240800, COMPRA_FMQ),
            # Un corchete del nombre del servicio no es un espacio por llenar.
            _fila(
                "HUS0000566774", "TA0201", "877201H", "FLEBOGRAFIA [VENOGRAFIA]", 1880, SIN_ACUERDO
            ),
        ],
    )
    assert "Problemas de formato: NINGUNO" in stdout
    filas = _respuestas(wb)
    assert [(r[0], r[1]) for r in filas] == [("HUS0000566774", 1), ("HUS0000566774", 2)]
    assert "ANEXAR EL ACTO" not in filas[0][7]
    assert "440" not in filas[0][7] and "$" not in filas[0][7]
    pc = list(wb["PARA CONFIRMAR"].iter_rows(min_row=2, values_only=True))
    assert [(r[0], r[1]) for r in pc] == [("HUS0000566774", 1)]
    assert "TARIFA_DISPOSITIVO" in pc[0][6]
    assert "ANEXAR EL ACTO ADMINISTRATIVO" in pc[0][7]
    assert "PARA CONFIRMAR: 1 objeciones" in stdout
    control = list(wb["CONTROL"].iter_rows(min_row=2, values_only=True))
    assert "PARA CONFIRMAR" in control[0][6]


def test_un_procedimiento_que_nombra_la_lista_de_precios_no_es_factura_de_compra(tmp_path):
    obs = (
        "TA5801 TARIFAS-PROCEDIMIENTOS: SE GLOSA POR MVC SE RECONOCE A TARIFA SOAT UVB POR NO "
        "HABER ACUERDO CONTRACTUAL ENTRE LAS PARTES NI LISTA DE PRECIOS DE SERVICIOS SE GLOSA LA "
        "DIFERENCIA$1472479"
    )
    wb, _ = _correr(tmp_path, [_fila("HUS0000566795", "TA5801", "864201H", "PROC", 1472479, obs)])
    texto = _respuestas(wb)[0][7]
    assert "FACTURA DE COMPRA" not in texto
    assert "NO EXISTIRÍA UN ACUERDO DE VOLUNTADES" in texto  # «POR NO HABER ACUERDO»


def test_las_cl_medicas_llevan_su_profesional_y_todo_queda_en_control(tmp_path):
    wb, _ = _correr(
        tmp_path,
        [
            _fila("HUS0000568218", "CL0801", "903895", "CREATININA", 21595, "CL0801 NO", "Mixta"),
            _fila("HUS0000568218", "TA0201", "890202", "CONSULTA", 1880, SIN_ACUERDO, "Mixta"),
        ],
        inicial=[["IVAN ARCINIEGAS", "HUS0000568218", "LAURA DIAZ"]],
    )
    med = list(wb["PARA GESTION MEDICA"].iter_rows(min_row=2, values_only=True))
    assert med[0][0] == "HUS0000568218" and med[0][1] == 1 and med[0][6] == "LAURA DIAZ"
    assert [r[1] for r in _respuestas(wb)] == [2]  # conserva su número de grilla
    control = list(wb["CONTROL"].iter_rows(min_row=2, values_only=True))
    assert [(r[1], r[5]) for r in control] == [(1, "PARA GESTION MEDICA"), (2, "Respuestas Glosa")]


# ── El bot del paquete GI (bot_lote_dispensario.py) ─────────────────────────
def _bot_sin_cargue(tmp_path, monkeypatch, *extra, filas=LOTE):
    """Corre el bot completo con --sin-cargue, con un anexo 6.2 que sí trae el
    hemograma: es el caso en el que antes pegaba el párrafo del 440."""
    import bot_lote_dispensario as bot

    src = tmp_path / "export.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "I"
    ws.append(COLS)
    for f in filas:
        ws.append(f)
    wb.save(src)
    serv = tmp_path / "serv.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "SERVICIOS DE PROCEDIMIENTOS"
    ws.append(["ITEM", "CUPS", "DESCRIPCION CUPS", "CODIGO IPS", "DESCRIPCION IPS",
               "PRECIO DE REFERENCIA", "TARIFA A LA QUE CORRESPONDE"])  # fmt: skip
    ws.append([1, "902210", "HEMOGRAMA IV", "902210", "HEMOGRAMA IV", 17557, "PROPIA"])
    wb.save(serv)
    monkeypatch.setattr(bot, "asegurar_dependencias", lambda: None)
    argv = ["bot_lote_dispensario.py", "--excel", str(src), "--gi", "GI-PRUEBA"]
    argv += ["--base", str(tmp_path), "--sin-cargue", "--rutas-soportes"]
    argv += ["--tarifario-servicios", str(serv)]
    argv += ["--tarifario-medicamentos", str(tmp_path / "no_existe.xlsx"), *extra]
    monkeypatch.setattr(sys, "argv", argv)
    assert bot.main() == 0
    wb = load_workbook(tmp_path / "GI-PRUEBA" / "respuestas_glosa_GI-PRUEBA.xlsx")
    return {r[2]: r[7] for r in _respuestas(wb)}


def test_el_bot_del_paquete_tampoco_nombra_el_contrato(tmp_path, monkeypatch):
    textos = _bot_sin_cargue(tmp_path, monkeypatch)
    assert len(textos) == 4
    assert not any("440" in t or "CONTRATO" in t for t in textos.values())
    assert "$" not in textos["TA0801"]


def test_el_bot_del_paquete_con_contrato_cita_el_anexo(tmp_path, monkeypatch):
    textos = _bot_sin_cargue(tmp_path, monkeypatch, "--con-contrato")
    assert "ANEXO TARIFARIO DEL CONTRATO 440-DIGSA-DMBUG-2025" in textos["TA0801"]


# ── Lo que encontró la revisión del lote del 26-10-2026 ─────────────────────
def _obs(texto):
    return "TA0201 TARIFAS-CONSULTAS: " + texto


@pytest.mark.parametrize(
    "obs, alega",
    [
        # La entidad dice que SÍ hay convenio de tarifas (HUS0000565074 #7).
        ("NO SE TIENE CONTRATO SE TIENE CONVENIO DE TARIFAS CUYO VALOR ES DE 398.580", False),
        # «No cuenta con una contratación actual» es alegar que no hay contrato,
        # y la «tarifa pactada» que viene negada no lo desmiente (HUS0000565598).
        ("LA IPS NO CUENTA CON UNA CONTRATACION ACTUAL O TARIFA PACTADA NO SOPORTA", True),
        ("IPS SIN CONTRATO NO SE TIENE TARIFA PACTADA", True),
        ("NO SE TIENE CONTRATO SE TIENE ACUERDO DE TARIFAS EN EL CUAL", False),
        # La negación también cuenta delante del acuerdo (revisión del 26-10).
        ("IPS SIN CONTRATO NI ACUERDO DE TARIFAS VIGENTE", True),
        ("NO EXISTE ACUERDO DE TARIFAS ENTRE LAS PARTES", True),
        ("NO SE TIENE ACUERDO DE VOLUNTADES VIGENTE", True),
    ],
)
def test_que_alega_la_entidad_sobre_el_acuerdo(obs, alega):
    assert gm.alega_sin_acuerdo(_obs(obs)) is alega


@pytest.mark.parametrize(
    "obs",
    [
        "SE OBJETA EXCEDENTE POR MVC EN INTERNACIÓN SEGÚN UVB TARIFA NO INCLUIDA EN CONTRATO NO. 440",
        "SE OBJETA DIFERENCIA SE HOMOLOGA SOAT NO SE TIENE TARIFA PACTADA EN CONTRATO",
        "SE OBJETA MAYOR VALOR NO SE EVIDENCIA TARIFA PACTADA SE RECONOCE SOAT UVB",
    ],
)
def test_lo_negado_no_cuenta_como_un_valor_de_otro_documento(obs):
    texto, _ = gm.arg_tarifa_sin_contrato(_obs(obs))
    assert "OTRO DOCUMENTO" not in texto.upper()


@pytest.mark.parametrize(
    "code, obs, tipo",
    [
        # Liquidación de procedimientos múltiples, no pertinencia (HUS0000565790 #17).
        (
            "TA5801",
            "SE GLOSA MVC EN PLEURECTOMIA NO PERTINENTE COMO SE FACTURO SE TRATO DE IGUAL VÍA E "
            "IGUAL CIRUJANO POR LO TANTO SOLO APLICA 50%",
            "PROC_INDEPENDIENTE",
        ),
        # Inclusión de un servicio en otro.
        (
            "FA0802",
            "SE OBJETA RH NO LUGAR A COBRO INCLUIDO EN PRUEBAS CRUZADAS",
            "PROC_INDEPENDIENTE",
        ),
        (
            "FA0203",
            "SE OBJETA IC POR M.INTERNA NO LUGAR A COBRO CORRESPONDE A SERVICIO TRATANTE",
            "PROC_INDEPENDIENTE",
        ),
        (
            "FA5703",
            "SE OBJETA CURACIONES NO LUGAR A COBRO SERVICIO INCLUIDO EN ESTANCIA",
            "PROC_INDEPENDIENTE",
        ),
        # Inclusión de un medicamento o un dispositivo.
        (
            "FA0705",
            "SE OBJETA KETAMINA ANESTESICO INCLUIDO EN VALOR INTEGRAL DEL PROCEDIMIENTO",
            "MATERIALES",
        ),
        ("FA0603", "SE OBJETA INSUMO NO FACTURABLE INCLUIDO EN LABORATORIO", "MATERIALES"),
        # La remisión del paciente es pertinencia.
        (
            "FA0203",
            "SE OBJETA CONSULTA DE URGENCIAS NO LUGAR A COBRO EN PACIENTE REMITIDO",
            "PERTINENCIA",
        ),
    ],
)
def test_la_glosa_va_con_la_plantilla_que_contesta_su_motivo(code, obs, tipo):
    assert gm.clasificar(code, obs) == tipo


def test_el_mayor_valor_que_se_alega_ademas_tambien_se_contesta_sin_cifras():
    obs = "FA0802 SE OBJETA RH NO LUGAR A COBRO INCLUIDO EN PRUEBAS CRUZADAS ADEMAS MVC SEGÚN CONTRATO"
    texto, tipo = gm.redactar("HUS0000568218", "FA0802", "911013", "RH", 31478, obs)
    assert tipo == "PROC_INDEPENDIENTE"
    assert "EN CUANTO AL MAYOR VALOR QUE LA OBJECIÓN ALEGA ADEMÁS" in texto
    assert "$" not in texto and "440" not in texto


def test_si_alega_que_no_hay_acuerdo_el_texto_del_area_va_en_cualquier_plantilla():
    # Tal como llegó (HUS0000566795 #2): la desagregación la decide «INCLUYE …
    # PROCEDIMIENTOS», y el escrito contestaba solo eso.
    obs = (
        "FA5801 FACTURACION-PROCEDIMIENTOS QUIRÚRGICOS E INTERVENCIONISTAS - LOS CARGOS PRESENTAN "
        "DIFERENCIAS CON LAS CANTIDADES QUE FUERON FACTURADAS.: SE GLOSA POR MVC SE RECONOCE A "
        "TARIFA SOAT UVB POR NO HABER ACUERDO CONTRACTUAL ENTRE LAS PARTES NI LISTA DE PRECIOS DE "
        "SERVICIOS SE GLOSA LA DIFERENCIA EL MANUAL INCLUYE LA RESECCION DE AREA ESPECIAL INCLUYE "
        "EL COLGAJO$942453"
    )
    texto, tipo = gm.redactar("HUS0000566795", "FA5801", "867202", "COLGAJO", 942453, obs)
    assert tipo == "PROC_INDEPENDIENTE"
    assert " ".join(TEXTO_AREA.split()).upper() in texto


def test_una_glosa_parcial_no_se_contesta_como_glosa_total():
    texto, _ = gm.arg_sin_contrato("LISTA_PRECIOS")
    assert "GLOSA TOTAL" not in texto.upper()


def test_si_alega_que_no_hay_acuerdo_tampoco_lleva_la_cifra():
    obs = "FA5801 SE GLOSA POR MVC SE RECONOCE A TARIFA SOAT POR NO HABER ACUERDO CONTRACTUAL"
    texto, _ = gm.redactar("HUS0000566795", "FA5801", "867202", "COLGAJO", 942453, obs)
    assert "$" not in texto


def test_la_devolucion_de_la_hoja_de_cartera_queda_a_la_vista(tmp_path):
    wb, stdout = _correr(
        tmp_path,
        [_fila("HUS0000561870", "TA0801", "954629", "POTENCIALES", 200000, SIN_ACUERDO)],
        inicial=[["IVAN ARCINIEGAS", "HUS0000561870", None, "S"]],
        columnas_inicial=["GESTOR", "FACTURA", "PROFESIONAL(MEDICO)", "DEVOLUCION \nS/N"],
    )
    assert [r[1] for r in _respuestas(wb)] == [1]  # se responde como glosa
    control = list(wb["CONTROL"].iter_rows(min_row=2, values_only=True))
    assert "DEVOLUCIÓN" in control[0][6]
    assert "MARCADAS COMO DEVOLUCIÓN" in stdout and "HUS0000561870" in stdout


def test_el_convenio_de_tarifas_es_otro_documento_como_el_acuerdo():
    """HUS0000565074: #1 a #6 dicen «ACUERDO DE TARIFAS» y #7 «CONVENIO DE
    TARIFAS»; la misma factura no puede quedar con dos respuestas."""
    acuerdo, _ = gm.arg_tarifa_sin_contrato(
        _obs("NO SE TIENE CONTRATO SE TIENE ACUERDO DE TARIFAS")
    )
    convenio, _ = gm.arg_tarifa_sin_contrato(
        _obs("NO SE TIENE CONTRATO SE TIENE CONVENIO DE TARIFAS")
    )
    assert acuerdo == convenio and "OTRO DOCUMENTO" in convenio.upper()


def test_el_bot_sin_contrato_agrega_solo_lo_leido_en_el_pdf(tmp_path, monkeypatch):
    """Sin la bandera, lo leído en el PDF sigue entrando (no nombra el 440),
    pero no en las de tarifas, que van sin cifras, ni en el texto del 17-09,
    que va tal cual (revisión del 26-10-2026)."""
    import bot_lote_dispensario as bot

    from app.services import maos

    precio = maos.buscar("FMO01648", "2026-09-21")["precio"]
    compra = _fila(
        "HUS0000567047",
        "SO0601",
        "FMO01648",
        "COMPONENTE FEMORAL",
        precio * 25 // 100,
        COMPRA_ANEXO_9.replace("$1785100", f"${precio * 25 // 100}"),
    )
    monkeypatch.setattr(bot, "parrafo_evidencia", lambda *a, **k: "EVIDENCIA LEIDA DEL PDF.")
    textos = _bot_sin_cargue(tmp_path, monkeypatch, filas=[*LOTE, compra])
    assert "EVIDENCIA LEIDA DEL PDF" in textos["SO0701"]
    for code in ("TA0201", "TA0801", "TA2901", "SO0601"):
        assert "EVIDENCIA LEIDA DEL PDF" not in textos[code], code
    assert textos["SO0601"].startswith("ESE HUS NO ACEPTA LA GLOSA")


def test_el_bot_con_contrato_no_toca_el_texto_del_17_09(tmp_path, monkeypatch):
    import bot_lote_dispensario as bot

    from app.services import maos

    precio = maos.buscar("FMO01648", "2026-09-21")["precio"]
    compra = _fila(
        "HUS0000567047",
        "SO0601",
        "FMO01648",
        "COMPONENTE FEMORAL",
        precio * 25 // 100,
        COMPRA_ANEXO_9.replace("$1785100", f"${precio * 25 // 100}"),
    )
    monkeypatch.setattr(bot, "parrafo_evidencia", lambda *a, **k: "EVIDENCIA LEIDA DEL PDF.")
    textos = _bot_sin_cargue(tmp_path, monkeypatch, "--con-contrato", filas=[compra])
    assert textos["SO0601"].startswith("ESE HUS NO ACEPTA LA GLOSA")
    assert "EVIDENCIA LEIDA DEL PDF" not in textos["SO0601"]


def test_aceptar_contra_el_440_sin_la_bandera_no_se_permite(tmp_path, monkeypatch, capsys):
    import bot_lote_dispensario as bot

    argv = ["bot_lote_dispensario.py", "--excel", str(tmp_path / "x.xlsx"), "--gi", "GI-X"]
    monkeypatch.setattr(sys, "argv", [*argv, "--redactar-aceptacion"])
    assert bot.main() == 1
    assert "solo sirve con --con-contrato" in capsys.readouterr().out


def test_materiales_nombra_el_item_del_grupo_quirurgico_y_no_afirma_sin_cotejo():
    """FA0602 «incluido en el ítem de materiales IGOR grupo quirúrgico»
    (HUS0000568235, HUS0000568779): la respuesta lo nombra, y no afirma que el
    insumo no figura en un listado que nadie cotejó."""
    texto, _ = gm.arg_sin_contrato("MATERIALES")
    assert "ítem de materiales del grupo quirúrgico" in texto
    assert "no figura en los listados" not in texto


def test_la_tarifa_contractual_documentada_tambien_es_otro_documento():
    """HUS0000561312: #3 y #5 citan la «propuesta económica» y #4 la «tarifa
    contractual documentada»; las tres llevan la misma respuesta."""
    propuesta, _ = gm.arg_tarifa_sin_contrato(
        _obs("SE OBJETA LA DIFERENCIA FRENTE A LA PROPUESTA ECONOMICA")
    )
    documentada, _ = gm.arg_tarifa_sin_contrato(
        _obs("SE OBJETA LA DIFERENCIA FRENTE A LA TARIFA CONTRACTUAL DOCUMENTADA")
    )
    assert propuesta == documentada and "OTRO DOCUMENTO" in documentada.upper()


# ─── Lote del 23-11-2026 (ENTREGA_GLOSAS_YESID, 58 facturas) ───────────────
# Tal como llegaron en el export del DGH (hoja «detallado»).
CONTRATO_VF_440 = (
    "TA0801 TARIFAS-APOYO DIAGNÓSTICO - LOS CARGOS POR APOYO DIAGNÓSTICO QUE VIENEN RELACIONADOS O "
    "JUSTIFICADOS EN LOS SOPORTES DE COBRO PRESENTAN DIFERENCIAS CON LOS VALORES PACTADOS O "
    "ESTABLECIDOS POR LA NORMA.: SE GLOSA MVC EN TIROXINA LIBRE. EXCEDE VALOR PACTADO EN CONTRATO VF "
    "440 DE 2025 EL CUAL SE ENCUENTRA VIGENTE$4417"
)
TROCAR_REUTILIZABLE = (
    "TA0601 TARIFAS-DISPOSITIVOS MÉDICOS - LOS CARGOS POR DISPOSITIVOS MÉDICOS QUE VIENEN "
    "RELACIONADOS O JUSTIFICADOS EN LOS SOPORTES DE COBRO PRESENTAN DIFERENCIAS CON LOS VALORES "
    "PACTADOS O ESTABLECIDOS POR LA NORMA: SE GLOSA VALOR COMPLETO E TROCAR DE 5.5 X 100MM "
    "DISPOSITIVO MEDICO REUTILIZABLE SE RECONODE LA TERERA PARTE DEL VALOR FACTURADO. SE GLOSA LA "
    "DIFERENCIA$719733"
)


def test_el_contrato_vf_440_tambien_es_otro_documento():
    """38 glosas del 23-11 dicen «CONTRATO VF 440 DE 2025»: es el mismo caso de
    «CONTRATO 440», y el escrito sigue sin nombrar el contrato (DS-09)."""
    texto, tipo = gm.redactar(
        "HUS0000575779", "TA0801", "904921", "TIROXINA LIBRE", 4417, CONTRATO_VF_440
    )
    assert tipo == "TARIFA"
    assert "OTRO DOCUMENTO" in texto
    assert "440" not in texto and "$" not in texto


def test_el_contrato_vf_440_negado_no_cuenta_como_otro_documento():
    texto, _ = gm.arg_tarifa_sin_contrato(
        _obs("SE OBJETA EXCEDENTE POR MVC TARIFA NO INCLUIDA EN CONTRATO VF 440")
    )
    assert "OTRO DOCUMENTO" not in texto.upper()


@pytest.mark.parametrize("con_contrato", [False, True])
def test_el_dispositivo_reutilizable_se_contesta(con_contrato):
    """HUS0000576393 #4 y #5: la entidad reconoce un tercio de un trocar porque
    dice que es reutilizable. Se contesta lo que la objeción no trae, sin
    afirmar que el trocar sea de un solo uso, porque nadie lo cotejó."""
    texto, tipo = gm.redactar(
        "HUS0000576393",
        "TA0601",
        "FMQ3493",
        "TROCAR DE 5.5X100MM",
        719733,
        TROCAR_REUTILIZABLE,
        con_contrato=con_contrato,
    )
    assert tipo == "TARIFA_DISPOSITIVO"
    assert "AFIRMA QUE EL DISPOSITIVO ES REUTILIZABLE" in texto
    assert "UN SOLO USO" not in texto and "$" not in texto
    assert ("440" in texto) is con_contrato


def test_sin_la_palabra_reutilizable_la_plantilla_de_dispositivos_queda_igual():
    obs = "TA0601 TARIFAS-DISPOSITIVOS MÉDICOS: SE GLOSA MAYOR VALOR EN TROCAR$719733"
    texto, _ = gm.redactar("HUS0000576393", "TA0601", "FMQ3493", "TROCAR", 719733, obs)
    assert "REUTILIZABLE" not in texto
    assert gm.argumento("TARIFA_DISPOSITIVO", obs) == gm.argumento("TARIFA_DISPOSITIVO")
