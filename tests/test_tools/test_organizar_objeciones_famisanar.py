"""Tests del organizador de objeciones de FAMISANAR
(tools/organizar_objeciones_famisanar.py).

El tool convierte el export de FAMISANAR (4 columnas: NRO_FACTURA,
CODIGO_DEVOLUCION, VALOR DEVOLUCION, OBSERVACION) al formato de trabajo de 16
columnas (hoja OBJECIONES). La particularidad: el código del servicio viene
EMBEBIDO en el texto de la observación ("… CÓDIGO   903867 …") y el tool lo
extrae para SLNSERPRO. Cubre: extracción del código, factura corta→larga,
código de objeción, CRDOBSERV, CDCONSEC por factura, CROTIPOBJ, formatos de
celda y CLI end-to-end.
"""

from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import pytest

# El script vive en tools/ (sin __init__.py): lo importamos por ruta.
_TOOLS = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS))

import organizar_objeciones_famisanar as org  # noqa: E402

openpyxl = pytest.importorskip("openpyxl")


_HEADERS = ["NRO_FACTURA", "CODIGO_DEVOLUCION", "VALOR DEVOLUCION", "OBSERVACION"]

_FECHA = dt.datetime(2026, 8, 13)

# Textos con el formato REAL de FAMISANAR (recortados).
OBS_COBERTURA = (
    "Los medicamentos o APME relacionados en los soportes de cobro no están "
    "incluidos en la respectiva cobertura  SERVICIO SIN COBERTURA    LOSARTAN "
    "(WIN) TABLETA POR 50 MG   CÓDIGO   U19965499-11 VALOR UNITARIO FACTURADO "
    "POR IPS     $        200"
)
OBS_TARIFA = (
    "Los cargos por apoyo diagnóstico que vienen relacionados o justificados "
    "en los soportes de cobro presentan diferencias con los valores pactados "
    "o establecidos por la norma  SE REALIZA OBJECIÓN POR MAYOR VALOR COBRADO "
    "DE ACUERDO A TARIFA CONTRATADA CON EPS FAMISANAR PARA EL SERVICIO "
    "TRANSAMINASA GLUTAMICO OXALACETICA [ASPARTATO AMINO TRANSFERASA]   "
    "CÓDIGO   903867 SE RECONOCE LO AUTORIZADO; SE OBJETA DIFERENCIA DE    "
    "$ 207100   DE   1   UNIDAD(ES)"
)
OBS_AUD_EXTRA = "AUD EXTRA - AUD EXTRA NO JUSTIFICADO EN PARTO. SIN REPORTE"
OBS_CON_PREFIJO = (
    "CO0601  Los dispositivos médicos que vienen relacionados o justificados "
    "en los soportes de cobro no están incluidos en la respectiva cobertura  "
    "SE REALIZA OBJECIÓN DE    3   CANT.   DE   ELECTRODO PARA MONITOREO "
    "ADULTO    CÓDIGO   91017424        A UN VALOR UNITARIO FACTURADO"
)


def _crear_famisanar(ruta: Path, filas: list[list]) -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "DEVYGLOSAS0571393_900006037_202"
    ws.append(_HEADERS)
    for f in filas:
        ws.append(f)
    wb.save(str(ruta))
    return ruta


# ─── extraer_cod_servicio ────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "texto,esperado",
    [
        (OBS_COBERTURA, "U19965499-11"),
        (OBS_TARIFA, "903867"),
        (OBS_CON_PREFIJO, "91017424"),
        ("… CÓDIGO   P32606-02 VALOR …", "P32606-02"),
        ("… CODIGO 91017235 VALOR …", "91017235"),  # sin tilde también
        (OBS_AUD_EXTRA, ""),  # sin código → vacío
        ("", ""),
    ],
)
def test_extraer_cod_servicio(texto, esperado):
    assert org.extraer_cod_servicio(texto) == esperado


# ─── homologar_cod_servicio (FAMISANAR → HUS) ────────────────────────────────


@pytest.mark.parametrize(
    "cod,esperado,regla",
    [
        ("903867", "903867", "igual"),  # CUPS: tal cual
        ("890202", "890202", "igual"),
        ("U20162259-04", "20162259-04", "letra"),  # med: quitar letra FAMISANAR
        ("P32606-02", "32606-02", "letra"),
        ("U53560-05", "53560-05", "letra"),
        # Dispositivos con equivalencia FMQ fija (confirmadas contra LOTE_02).
        ("91017235", "FMQ0112", "mapa"),
        ("91012136", "FMQ0182-1", "mapa"),
        ("91017424", "FMQ0952", "mapa"),
        ("91017278", "FMQ0159", "mapa"),
        # Dispositivo desconocido: sin regla, tal cual.
        ("91099999", "91099999", "igual"),
        ("", "", "vacio"),
    ],
)
def test_homologar_cod_servicio(cod, esperado, regla):
    assert org.homologar_cod_servicio(cod) == (esperado, regla)


def test_homologar_mapa_gana_a_la_regla():
    mapa = {"91017235": "19945678-01", "U53560-05": "OTRO-99"}
    assert org.homologar_cod_servicio("91017235", mapa) == ("19945678-01", "mapa")
    # El mapa también le gana a la regla de la letra.
    assert org.homologar_cod_servicio("U53560-05", mapa) == ("OTRO-99", "mapa")


def test_construir_registros_homologa_por_default(tmp_path):
    ruta = _crear_famisanar(
        tmp_path / "F.xlsx",
        [
            ["HUS532670", "CO0701", 33600, "… METOCLOPRAMIDA CÓDIGO   U20162259-04 VALOR …"],
            ["HUS532670", "TA0801", 207100, OBS_TARIFA],
        ],
    )
    regs = org.construir_registros(
        ruta, fecha=_FECHA, consecutivo=1, codigo_sufijo="01", mapa_codigos=None
    )
    assert regs[0]["SLNSERPRO"] == "20162259-04"  # letra U quitada
    assert regs[1]["SLNSERPRO"] == "903867"  # CUPS intacto


def test_construir_registros_sin_homologar(tmp_path):
    ruta = _crear_famisanar(
        tmp_path / "F.xlsx",
        [["HUS532670", "CO0701", 33600, "… CÓDIGO   U20162259-04 VALOR …"]],
    )
    regs = org.construir_registros(
        ruta,
        fecha=_FECHA,
        consecutivo=1,
        codigo_sufijo="01",
        mapa_codigos=None,
        homologar=False,
    )
    assert regs[0]["SLNSERPRO"] == "U20162259-04"  # tal cual FAMISANAR


def test_construir_registros_mapa_servicios(tmp_path):
    ruta = _crear_famisanar(
        tmp_path / "F.xlsx",
        [["HUS532670", "CO0601", 5800, "… CATETER CÓDIGO   91017235 VALOR …"]],
    )
    regs = org.construir_registros(
        ruta,
        fecha=_FECHA,
        consecutivo=1,
        codigo_sufijo="01",
        mapa_codigos=None,
        mapa_servicios={"91017235": "19999999-01"},
    )
    assert regs[0]["SLNSERPRO"] == "19999999-01"


# ─── factura_larga ───────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "entrada,esperado",
    [
        ("HUS532670", "HUS0000532670"),
        ("HUS0000532670", "HUS0000532670"),  # idempotente
        ("hus525618", "HUS0000525618"),
        ("", ""),
        (None, ""),
    ],
)
def test_factura_larga(entrada, esperado):
    assert org.factura_larga(entrada) == esperado


# ─── codigo_objecion ─────────────────────────────────────────────────────────


def test_codigo_objecion_seis_chars_tal_cual():
    # FAMISANAR ya entrega 6 caracteres: no se toca.
    assert org.codigo_objecion("CL0801") == "CL0801"
    assert org.codigo_objecion("FA0705") == "FA0705"


def test_codigo_objecion_completa_cuatro_chars():
    assert org.codigo_objecion("TA08") == "TA0801"


def test_codigo_objecion_mapa_gana():
    assert org.codigo_objecion("CO0701", mapa={"CO0701": "CO0799"}) == "CO0799"


# ─── construir_crdobserv ─────────────────────────────────────────────────────


def test_crdobserv_formato():
    out = org.construir_crdobserv("CO0701", OBS_COBERTURA, 200)
    assert out.startswith("CO0701 Los medicamentos")
    assert out.endswith("$200")


def test_crdobserv_no_duplica_codigo_si_ya_viene():
    out = org.construir_crdobserv("CO0601", OBS_CON_PREFIJO, 2400)
    assert out.startswith("CO0601 Los dispositivos")  # una sola vez
    assert not out.startswith("CO0601 CO0601")


def test_crdobserv_dedup_solo_si_el_monto_es_el_mismo():
    # Monto final IGUAL al valor de la objeción → duplicado genuino, se quita.
    assert org.construir_crdobserv("CO0701", "texto $        200", 200) == "CO0701 texto$200"
    # Monto final DISTINTO (valor unitario facturado) → se CONSERVA: es
    # información real del texto, no un duplicado (hallazgo de la revisión:
    # 18/37 filas del archivo real perdían el unitario).
    out = org.construir_crdobserv(
        "TA0801", "VALOR UNITARIO FACTURADO POR IPS     $    244,800", 207100
    )
    assert out == "TA0801 VALOR UNITARIO FACTURADO POR IPS $ 244,800$207100"


def test_crdobserv_normaliza_espacios_multiples():
    # Los exports de FAMISANAR traen corridas largas de espacios: se colapsan
    # a uno (comportamiento intencional, documentado en el docstring).
    out = org.construir_crdobserv("CO0701", "texto   con    espacios", 500)
    assert out == "CO0701 texto con espacios$500"


# ─── crotipobj_factura ───────────────────────────────────────────────────────


def test_crotipobj():
    assert org.crotipobj_factura({"TA", "CO", "FA"}) == 0
    assert org.crotipobj_factura({"CL"}) == 1
    assert org.crotipobj_factura({"CL", "CO", "TA"}) == 2


# ─── construir_registros (pipeline) ──────────────────────────────────────────


def test_construir_registros_extrae_y_mapea(tmp_path):
    ruta = _crear_famisanar(
        tmp_path / "FAMISANAR.xlsx",
        [
            ["HUS532670", "CL0801", 279900, OBS_AUD_EXTRA],
            ["HUS532670", "CO0701", 200, OBS_COBERTURA],
            ["HUS525618", "TA0801", 207100, OBS_TARIFA],
        ],
    )
    regs = org.construir_registros(
        ruta, fecha=_FECHA, consecutivo=1, codigo_sufijo="01", mapa_codigos=None
    )
    assert len(regs) == 3
    assert list(regs[0].keys()) == list(org.COLUMNAS_DISPENSARIO)

    # AUD EXTRA: sin código de servicio.
    assert regs[0]["CRNCXC"] == "HUS0000532670"
    assert regs[0]["SLNSERPRO"] is None
    assert regs[0]["CRNCONOBJ"] == "CL0801"
    assert regs[0]["CRDOBSERV"] == f"CL0801 {OBS_AUD_EXTRA}$279900"

    # Cobertura: código extraído del texto y homologado (letra U quitada).
    assert regs[1]["SLNSERPRO"] == "19965499-11"
    assert regs[1]["CROVALOBJ"] == 200

    # Tarifa: código CUPS extraído.
    assert regs[2]["SLNSERPRO"] == "903867"

    # CDCONSEC por factura (texto): 532670 aparece primero → 1; 525618 → 2.
    assert [r["CDCONSEC"] for r in regs] == ["1", "1", "2"]

    # CROTIPOBJ: 532670 mezcla CL+CO → 2; 525618 solo TA → 0.
    assert regs[0]["CROTIPOBJ"] == 2
    assert regs[1]["CROTIPOBJ"] == 2
    assert regs[2]["CROTIPOBJ"] == 0

    # Tipos y constantes.
    assert regs[0]["GENUSUARIO4"] == "999"
    assert regs[0]["CROCLAOBJ"] == 0
    assert regs[0]["CDFECDOC"] == _FECHA


def test_construir_registros_ignora_filas_vacias(tmp_path):
    ruta = _crear_famisanar(
        tmp_path / "F.xlsx",
        [
            ["HUS532670", "CO0701", 200, OBS_COBERTURA],
            [None, None, None, None],
        ],
    )
    regs = org.construir_registros(
        ruta, fecha=_FECHA, consecutivo=1, codigo_sufijo="01", mapa_codigos=None
    )
    assert len(regs) == 1


# ─── escritura y CLI ─────────────────────────────────────────────────────────


def test_cli_por_factura_y_formatos(tmp_path):
    ruta = _crear_famisanar(
        tmp_path / "FAMISANAR.xlsx",
        [
            ["HUS532670", "CO0701", 200, OBS_COBERTURA],
            ["HUS525618", "TA0801", 207100, OBS_TARIFA],
        ],
    )
    salida = tmp_path / "out"
    rc = org.main(["--entrada", str(ruta), "--salida", str(salida), "--fecha", "2026-08-13"])
    assert rc == 0
    files = sorted(p.name for p in salida.glob("*.xlsx"))
    assert files == [
        "OBJECIONES_FAMISANAR_HUS0000525618.xlsx",
        "OBJECIONES_FAMISANAR_HUS0000532670.xlsx",
    ]
    ws = openpyxl.load_workbook(str(salida / files[0])).active
    assert ws.title == "OBJECIONES"
    headers = [ws.cell(row=1, column=i).value for i in range(1, 17)]
    assert headers == list(org.COLUMNAS_DISPENSARIO)
    # Standalone: CDCONSEC reinicia en '1'.
    assert ws.cell(row=2, column=1).value == "1"
    # Formatos del archivo real (mismos que fija el test hermano de SAVIA).
    fmt = {
        nombre: ws.cell(row=2, column=i).number_format
        for i, nombre in enumerate(org.COLUMNAS_DISPENSARIO, start=1)
    }
    assert fmt["CDCONSEC"] == "@"
    assert fmt["CDFECDOC"] == "mm-dd-yy"
    assert fmt["CROFECOBJ"] == "mm-dd-yy"
    assert fmt["CRNCXC"] == "@"
    assert fmt["GENUSUARIO4"] == "@"
    assert fmt["CRDOBSERV"] == "@"
    assert fmt["CROTIPOBJ"] == "0"
    assert "#,##0" in fmt["CROVALOBJ"]
    # Columnas vacías del formato quedan en None.
    vals = {
        nombre: ws.cell(row=2, column=i).value
        for i, nombre in enumerate(org.COLUMNAS_DISPENSARIO, start=1)
    }
    for vacia in ("CROREFERE", "CROOBSERV", "CRNCLAOBJ", "IDRIPS", "CTNCENCOS"):
        assert vals[vacia] is None


def test_escribir_por_factura_no_muta_los_registros(tmp_path):
    # Generar por-factura y DESPUÉS el consolidado desde la misma lista debe
    # conservar el 1,2,3… por factura (hallazgo de la revisión adversarial:
    # antes escribir_por_factura pisaba CDCONSEC en los dicts compartidos).
    ruta = _crear_famisanar(
        tmp_path / "F.xlsx",
        [
            ["HUS532670", "CO0701", 200, OBS_COBERTURA],
            ["HUS525618", "TA0801", 207100, OBS_TARIFA],
        ],
    )
    regs = org.construir_registros(
        ruta, fecha=_FECHA, consecutivo=1, codigo_sufijo="01", mapa_codigos=None
    )
    org.escribir_por_factura(regs, tmp_path / "out")
    assert [r["CDCONSEC"] for r in regs] == ["1", "2"]  # intactos
    salida = tmp_path / "todo.xlsx"
    org.escribir_consolidado(regs, salida)
    ws = openpyxl.load_workbook(str(salida), data_only=True).active
    assert [f[0] for f in list(ws.iter_rows(values_only=True))[1:]] == ["1", "2"]


def test_cli_consolidado(tmp_path):
    ruta = _crear_famisanar(
        tmp_path / "FAMISANAR.xlsx",
        [
            ["HUS532670", "CO0701", 200, OBS_COBERTURA],
            ["HUS532670", "CL0801", 279900, OBS_AUD_EXTRA],
            ["HUS525618", "TA0801", 207100, OBS_TARIFA],
        ],
    )
    salida = tmp_path / "todo.xlsx"
    rc = org.main(["--entrada", str(ruta), "--salida", str(salida), "--consolidado"])
    assert rc == 0
    ws = openpyxl.load_workbook(str(salida), data_only=True).active
    filas = list(ws.iter_rows(values_only=True))[1:]
    assert len(filas) == 3
    assert [f[0] for f in filas] == ["1", "1", "2"]  # CDCONSEC por factura


def test_cli_entrada_inexistente(tmp_path):
    rc = org.main(["--entrada", str(tmp_path / "no.xlsx"), "--salida", str(tmp_path / "o")])
    assert rc == 1


# ─── Cruce contra los servicios facturados del DGH ───────────────────────────

_HEADERS_DGH = [
    "SERVICIOS DGH",
    "DESCRIPCION INSTITUCIONAL",
    "SLNSERPRO_CUPS",
    "DESCRIPCION CUPS",
    "CODIGO_MEDICAMENTO",
    "NOMBRE_MEDICAMENTO",
    "NOM_CENTRO_COSTO",
    "FACTURA",
    "CAT_SERVICIOS",
    "Vr_SERVICIO",
    "SALDO_FACT",
]

# Texto real: el código va PEGADO adelante del nombre y la etiqueta CÓDIGO
# queda vacía (por eso antes entraba la palabra "VALOR" a SLNSERPRO).
OBS_COD_ADELANTE = (
    "Los dispositivos médicos que vienen relacionados o justificados en los "
    "soportes de cobro no están incluidos en la respectiva cobertura  SERVICIO "
    "SIN COBERTURA    FMQ0113 CATETER INTRAVENOSO 20   CÓDIGO    VALOR UNITARIO "
    "FACTURADO POR IPS     $      5,800"
)
# FAMISANAR nombra los dispositivos con su propia nomenclatura (IUM).
OBS_IUM = (
    "Los dispositivos médicos que vienen relacionados o justificados en los "
    "soportes de cobro no están incluidos en la respectiva cobertura  SERVICIO "
    "SIN COBERTURA    LINEA INFUSION E INYECCION - JERINGA 1ML 25G x 16 mm   "
    "CÓDIGO   91022534 VALOR UNITARIO FACTURADO POR IPS     $      1,300"
)


def _crear_dgh(ruta: Path, filas: list[list]) -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "DGDATATABLE"
    ws.append(_HEADERS_DGH)
    for f in filas:
        ws.append(f)
    wb.save(str(ruta))
    return ruta


class TestLecturaDelTexto:
    def test_codigo_pegado_adelante_del_nombre(self):
        # La etiqueta CÓDIGO va vacía: el código está delante del nombre.
        assert org.extraer_cod_servicio(OBS_COD_ADELANTE) == ""  # "VALOR" ya no pasa
        assert org.codigo_servicio_del_texto(OBS_COD_ADELANTE) == "FMQ0113"

    def test_codigo_detras_de_la_etiqueta(self):
        assert org.codigo_servicio_del_texto(OBS_COBERTURA) == "U19965499-11"
        assert org.codigo_servicio_del_texto(OBS_TARIFA) == "903867"

    def test_descripcion_de_cada_patron(self):
        assert org.descripcion_del_texto(OBS_COD_ADELANTE) == "CATETER INTRAVENOSO 20"
        assert org.descripcion_del_texto(OBS_COBERTURA) == "LOSARTAN (WIN) TABLETA POR 50 MG"
        assert org.descripcion_del_texto(OBS_TARIFA).startswith("TRANSAMINASA GLUTAMICO")
        assert org.descripcion_del_texto(OBS_CON_PREFIJO) == "ELECTRODO PARA MONITOREO ADULTO"

    def test_valor_unitario_y_cantidad(self):
        assert org.valor_unitario_del_texto(OBS_COD_ADELANTE) == 5800
        assert org.valor_unitario_del_texto(OBS_TARIFA) == 0
        assert org.cantidad_del_texto(OBS_TARIFA) == 1

    def test_texto_vacio(self):
        assert org.codigo_servicio_del_texto("") == ""
        assert org.descripcion_del_texto("") == ""
        assert org.valor_unitario_del_texto("") == 0


class TestConstruirRegistrosConCruce:
    def _archivos(self, tmp_path):
        entrada = _crear_famisanar(
            tmp_path / "FAMISANAR.xlsx",
            [
                ["HUS549272", "CO0601", 5800, OBS_COD_ADELANTE],
                ["HUS549272", "CO0601", 1300, OBS_IUM],
                ["HUS549272", "CL0801", 279900, OBS_AUD_EXTRA],
            ],
        )
        dgh = _crear_dgh(
            tmp_path / "DGH.xlsx",
            [
                [
                    "FMQ0113",
                    "CATETER INTRAVENOSO 20",
                    "FMQ0113",
                    "CATETER INTRAVENOSO 20",
                    "",
                    "",
                    "URGENCIAS ADULTOS",
                    "HUS0000549272",
                    1,
                    5800,
                    100000,
                ],
                [
                    "FMQ3616-1",
                    "JERINGA 1ML + TAPON PARA DOSIS UNITARIA",
                    "FMQ3616-1",
                    "",
                    "",
                    "",
                    "SALA DE PARTOS",
                    "HUS0000549272",
                    1,
                    1300,
                    100000,
                ],
            ],
        )
        return entrada, dgh

    def test_slnserpro_queda_con_el_codigo_del_hospital(self, tmp_path):
        entrada, dgh = self._archivos(tmp_path)
        servicios = org.leer_servicios_dgh(dgh)
        trazas: list[dict] = []
        regs = org.construir_registros(
            entrada,
            fecha=_FECHA,
            consecutivo=1,
            codigo_sufijo="01",
            mapa_codigos=None,
            servicios_dgh=servicios,
            trazas=trazas,
        )
        assert regs[0]["SLNSERPRO"] == "FMQ0113"
        # El código IUM de FAMISANAR (91022534) queda con el del hospital.
        assert regs[1]["SLNSERPRO"] == "FMQ3616-1"
        # AUD EXTRA sin servicio: el cruce no adivina, y la regla 3 (DGH-06,
        # 17-09-2026: «no puede ir ninguna celda de SLNSERPRO vacía») la completa
        # con un servicio DE ESA MISMA FACTURA y la manda a REVISAR (04-11-2026).
        codigos = {x.codigo for x in servicios["HUS0000549272"]}
        assert regs[2]["SLNSERPRO"] in codigos
        assert trazas[2]["confianza"] == "BAJA"
        assert "COMPLETADO" in trazas[2]["aviso"]

    def test_ctncencos_va_siempre_vacia(self, tmp_path):
        """Regla del área: en el archivo de FAMISANAR esa columna va en blanco,
        aunque el cruce sepa el centro de costo (el export sólo trae el nombre
        y la columna es de código). El dato sí queda en el reporte de cruce."""
        entrada, dgh = self._archivos(tmp_path)
        trazas: list[dict] = []
        regs = org.construir_registros(
            entrada,
            fecha=_FECHA,
            consecutivo=1,
            codigo_sufijo="01",
            mapa_codigos=None,
            servicios_dgh=org.leer_servicios_dgh(dgh),
            trazas=trazas,
        )
        assert all(reg["CTNCENCOS"] is None for reg in regs)
        assert trazas[0]["centro_costo"] == "URGENCIAS ADULTOS"

    def test_los_registros_conservan_las_16_columnas(self, tmp_path):
        entrada, dgh = self._archivos(tmp_path)
        regs = org.construir_registros(
            entrada,
            fecha=_FECHA,
            consecutivo=1,
            codigo_sufijo="01",
            mapa_codigos=None,
            servicios_dgh=org.leer_servicios_dgh(dgh),
            trazas=[],
        )
        assert list(regs[0].keys()) == list(org.COLUMNAS_DISPENSARIO)

    def test_sin_export_del_dgh_se_comporta_como_antes(self, tmp_path):
        entrada, _ = self._archivos(tmp_path)
        regs = org.construir_registros(
            entrada, fecha=_FECHA, consecutivo=1, codigo_sufijo="01", mapa_codigos=None
        )
        assert regs[0]["CTNCENCOS"] is None
        assert regs[1]["SLNSERPRO"] == "91022534"  # el código de FAMISANAR, tal cual

    def test_export_del_dgh_que_no_lo_es(self, tmp_path):
        malo = _crear_famisanar(tmp_path / "otro.xlsx", [["HUS1", "CO0601", 100, "x"]])
        with pytest.raises(ValueError, match="export de servicios del DGH"):
            org.leer_servicios_dgh(malo)


class TestCliCruce:
    def test_end_to_end_con_export_del_dgh(self, tmp_path):
        entrada = _crear_famisanar(
            tmp_path / "FAMISANAR.xlsx", [["HUS549272", "CO0601", 5800, OBS_COD_ADELANTE]]
        )
        dgh = _crear_dgh(
            tmp_path / "DGH.xlsx",
            [
                [
                    "FMQ0113",
                    "CATETER INTRAVENOSO 20",
                    "FMQ0113",
                    "",
                    "",
                    "",
                    "URGENCIAS ADULTOS",
                    "HUS0000549272",
                    1,
                    5800,
                    100000,
                ]
            ],
        )
        salida = tmp_path / "OBJECIONES.xlsx"
        reporte = tmp_path / "CRUCE.xlsx"
        assert (
            org.main(
                [
                    "--entrada",
                    str(entrada),
                    "--servicios-dgh",
                    str(dgh),
                    "--salida",
                    str(salida),
                    "--consolidado",
                    "--reporte-cruce",
                    str(reporte),
                    "--fecha",
                    "2026-09-01",
                ]
            )
            == 0
        )
        wb = openpyxl.load_workbook(str(salida))
        ws = wb["OBJECIONES"]
        headers = [c.value for c in ws[1]]
        fila = dict(zip(headers, [c.value for c in ws[2]], strict=True))
        assert fila["SLNSERPRO"] == "FMQ0113"
        assert fila["CTNCENCOS"] is None
        assert reporte.is_file()

    def test_reporte_sin_export_del_dgh_avisa(self, tmp_path):
        entrada = _crear_famisanar(
            tmp_path / "FAMISANAR.xlsx", [["HUS549272", "CO0601", 5800, OBS_COD_ADELANTE]]
        )
        assert (
            org.main(
                [
                    "--entrada",
                    str(entrada),
                    "--salida",
                    str(tmp_path / "OBJECIONES.xlsx"),
                    "--consolidado",
                    "--reporte-cruce",
                    str(tmp_path / "CRUCE.xlsx"),
                ]
            )
            == 1
        )


# ─── «SE GLOSA»: el tercer verbo con el que FAMISANAR nombra el servicio ─────
#
# Texto real del lote del 04-09-2026 (FA0701 por $51.800): el lector conocía
# «SE OBJETA» y «SE RECONOCE» pero no «SE GLOSA», así que se quedaba sin el
# nombre del servicio y el renglón cruzaba SÓLO por valor — confianza BAJA y
# a la hoja REVISAR, aunque el servicio estuviera bien identificado.
OBS_SE_GLOSA = "SE GLOSA ACETAMINOFEN 1000MG/100ML"

# Un texto que no nombra ningún servicio: con él el cruce no tiene con qué
# desempatar y la celda debe quedar vacía (regla 6 del área: no se adivina).
OBS_SIN_NOMBRE = "GLOSA POR SOPORTE INCOMPLETO SEGUN NORMATIVIDAD VIGENTE"

_MED_ACETAMINOFEN = "ACETAMINOFEN 1000MG/100ML SOLUCION INYECTABLE"
_MED_DIPIRONA = "DIPIRONA 1G/2ML SOLUCION INYECTABLE"


def _fila_dgh(codigo: str, nombre: str, factura: str, cant: int, valor: int) -> list:
    """Un renglón de medicamento del export del DGH (mismo orden que _HEADERS_DGH)."""
    return [codigo, nombre, "", "", codigo, nombre, "FARMACIA", factura, cant, valor, 100000]


class TestVerboSeGlosa:
    """El lector de texto de FAMISANAR reconoce «SE GLOSA»."""

    def test_saca_el_nombre_del_servicio(self):
        assert org.descripcion_del_texto(OBS_SE_GLOSA) == "ACETAMINOFEN 1000MG/100ML"

    def test_tambien_en_plural_y_cortando_donde_empieza_la_cantidad(self):
        assert (
            org.descripcion_del_texto("SE GLOSAN ELECTRODOS PARA MONITOREO ADULTO CANT. 3")
            == "ELECTRODOS PARA MONITOREO ADULTO"
        )

    def test_no_le_quita_nada_a_los_verbos_que_ya_conocia(self):
        assert org.descripcion_del_texto("SE OBJETA CATETER INTRAVENOSO 18") == (
            "CATETER INTRAVENOSO 18"
        )
        assert org.descripcion_del_texto("SE RECONOCE LO AUTORIZADO") == "LO AUTORIZADO"
        assert org.descripcion_del_texto(OBS_TARIFA).startswith("TRANSAMINASA GLUTAMICO")
        assert org.descripcion_del_texto(OBS_COBERTURA) == "LOSARTAN (WIN) TABLETA POR 50 MG"
        assert org.descripcion_del_texto(OBS_CON_PREFIJO) == "ELECTRODO PARA MONITOREO ADULTO"

    def test_no_saca_codigo_de_donde_no_lo_hay(self):
        """El verbo sólo aporta el NOMBRE: SLNSERPRO se sigue llenando con el
        código que el DGH tiene en esa factura (regla 3: no se inventan códigos)."""
        assert org.codigo_servicio_del_texto(OBS_SE_GLOSA) == ""

    def test_con_el_nombre_el_renglon_deja_de_ser_un_cruce_debil(self, tmp_path):
        """El caso del 04-09: un solo servicio con ese valor en la factura.
        Antes cruzaba por valor y salía BAJA («cruce débil: verificar antes de
        subir»); con el nombre leído el cruce queda en ALTA."""
        entrada = _crear_famisanar(
            tmp_path / "FAMISANAR.xlsx", [["HUS549272", "FA0701", 51800, OBS_SE_GLOSA]]
        )
        dgh = _crear_dgh(
            tmp_path / "DGH.xlsx",
            [
                _fila_dgh("20099563-3", _MED_ACETAMINOFEN, "HUS0000549272", 1, 51800),
                _fila_dgh("20011111-1", _MED_DIPIRONA, "HUS0000549272", 1, 9300),
            ],
        )
        trazas: list[dict] = []
        regs = org.construir_registros(
            entrada,
            fecha=_FECHA,
            consecutivo=1,
            codigo_sufijo="01",
            mapa_codigos=None,
            servicios_dgh=org.leer_servicios_dgh(dgh),
            trazas=trazas,
        )
        assert regs[0]["SLNSERPRO"] == "20099563-3"
        assert trazas[0]["confianza"] == "ALTA"
        assert trazas[0]["aviso"] == ""
        # Se mira el RESULTADO, no cómo se llame la señal por dentro: el motor
        # de cruce rebautizó «nombre N%» como «palabras propias N%» el 12-09 y
        # esta prueba se caía sin que nada estuviera mal.
        motivos = trazas[0]["motivos"]
        assert "nombre" in motivos or "palabras propias" in motivos, motivos

    def test_cuando_dos_servicios_valen_lo_mismo_el_nombre_desempata(self, tmp_path):
        """Regla 6 del área: si varios servicios de la factura empatan en valor,
        el nombre manda; y si el texto no nombra ninguno, el cruce no adivina.
        Desde el 04-11-2026 la regla 3 (DGH-06) completa esa celda con un servicio
        de la misma factura —el que sigue libre— y la manda a REVISAR."""
        entrada = _crear_famisanar(
            tmp_path / "FAMISANAR.xlsx",
            [
                ["HUS549272", "FA0701", 51800, OBS_SE_GLOSA],
                ["HUS549272", "FA0701", 51800, OBS_SIN_NOMBRE],
            ],
        )
        dgh = _crear_dgh(
            tmp_path / "DGH.xlsx",
            [
                _fila_dgh("20099563-3", _MED_ACETAMINOFEN, "HUS0000549272", 1, 51800),
                _fila_dgh("20011111-1", _MED_DIPIRONA, "HUS0000549272", 1, 51800),
            ],
        )
        trazas: list[dict] = []
        regs = org.construir_registros(
            entrada,
            fecha=_FECHA,
            consecutivo=1,
            codigo_sufijo="01",
            mapa_codigos=None,
            servicios_dgh=org.leer_servicios_dgh(dgh),
            trazas=trazas,
        )
        assert regs[0]["SLNSERPRO"] == "20099563-3"
        # El ACETAMINOFEN ya tiene su glosa: se completa con el que sigue libre.
        assert regs[1]["SLNSERPRO"] == "20011111-1"
        assert trazas[1]["confianza"] == "BAJA"
        assert "COMPLETADO" in trazas[1]["aviso"]


# ─── Lote del 28-10-2026 (04-11-2026): la Ó dañada y la regla 3 ───────────────
#
# Yesid mandó el OBJECIONES del lote ya armado por el botón (760 renglones) con
# 62 SLNSERPRO vacíos. Causa: parte del texto de FAMISANAR llegó con «C DIGO»
# en vez de «CÓDIGO», y el bot no veía ni el código ni el nombre. Lo que el
# texto no identifica se completa con un servicio de la misma factura (DGH-06).
# Textos armados a propósito, con la forma de los del lote; sin pacientes.

OBS_O_DANADA = (
    "Los medicamentos o APME relacionados en los soportes de cobro no est n incluidos "
    "en la respectiva cobertura SERVICIO SIN COBERTURA CLORURO DE SODIO AL 0.9% USP "
    "(BTX) SOLUCION INYECTABLE BOLSA POR 500ML C DIGO P29523-05 VALOR UNITARIO "
    "FACTURADO POR IPS $ 3,500"
)
OBS_ESTANCIA = (
    "El cargo por estancias u observación de urgencias, que viene relacionado o "
    "justificado en los soportes de cobro, presenta diferencia con los valores "
    "pactados o establecidos por la norma"
)
OBS_GUANTES = (
    "AUD EXTRA - SE OBJETA GUANTES ESTERILES CANTIDAD TOTAL FACTURADA 25 NO LUGAR A "
    "RECONOCER INCLUIDO EN ITEMS MATERIALES QUIRURGICO"
)
_FACT = "HUS0000570538"


def _objeciones(ruta: Path, filas: list[tuple]) -> Path:
    """Un OBJECIONES de 16 columnas como el que sale de la pantalla: (código de
    glosa, SLNSERPRO, valor, texto, factura)."""
    registros = []
    for codigo, slnserpro, valor, texto, *factura in filas:
        registros.append(
            {
                "CDCONSEC": "1",
                "CDFECDOC": dt.datetime(2026, 10, 28),
                "CRNCXC": factura[0] if factura else _FACT,
                "CROFECOBJ": dt.datetime(2026, 10, 28),
                "CROCLAOBJ": 0,
                "GENUSUARIO4": "999",
                "CRNCONOBJ": codigo,
                "SLNSERPRO": slnserpro,
                "CROVALOBJ": valor,
                "CRDOBSERV": org.construir_crdobserv(codigo, texto, valor),
                "CROTIPOBJ": 0,
            }
        )
    org._escribir_hoja(registros, ruta)
    return ruta


def _dgh_del_lote(tmp_path: Path) -> Path:
    filas = [
        _fila_dgh("29523-5", "SOLUCION SALINA NORMAL BOLSA X 500 ML", _FACT, 1, 3500),
        _fila_dgh("32606-2", "SOLUCION LACTATO DE RINGER BOLSA X 500 ML", _FACT, 1, 3500),
        _fila_dgh("903841H", "GLUCOSA EN SUERO U OTRO FLUIDO DIFERENTE A ORINA", _FACT, 1, 12500),
        # Como en el export real: SERVICIOS DGH con la H y el CUPS sin ella.
        [
            "129A02H",
            "INTERNACION ADULTOS COMPLEJIDAD ALTA HABITACION MULTIPLE",
            "129A02",
            "INTERNACION ADULTOS COMPLEJIDAD ALTA HABITACION MULTIPLE",
            "",
            "",
            "HOSPITALIZACION",
            _FACT,
            2,
            876800,
            100000,
        ],
    ]
    for cod, talla in (("FMQ0918-5", "6.5"), ("FMQ0920-3", "7"), ("FMQ0919-3", "7.5")):
        filas.append(_fila_dgh(cod, f"GUANTES ESTERILES N°. {talla} LATEX", _FACT, 1, 20000))
    return _crear_dgh(tmp_path / "DGH.xlsx", filas)


class TestLoteDel28De10:
    def test_la_o_danada_no_esconde_el_codigo_ni_el_nombre(self):
        assert org.codigo_servicio_del_texto(OBS_O_DANADA) == "P29523-05"
        assert org.descripcion_del_texto(OBS_O_DANADA).startswith("CLORURO DE SODIO AL 0.9%")
        con_reemplazo = OBS_O_DANADA.replace("C DIGO", "C�DIGO")
        assert org.codigo_servicio_del_texto(con_reemplazo) == "P29523-05"
        # Lo de siempre sigue igual.
        assert org.codigo_servicio_del_texto(OBS_TARIFA) == "903867"

    def test_la_estancia_no_se_completa_en_una_glucosa(self, tmp_path):
        """Las dos TA0101 del lote caían en la GLUCOSA por una «u» suelta."""
        lineas = org.leer_servicios_dgh(_dgh_del_lote(tmp_path))[_FACT]
        linea, por_que = org.completar_con_la_factura(lineas, OBS_ESTANCIA, 158496)
        assert linea.codigo == "129A02H"
        assert "estancia" in por_que

    def test_los_guantes_van_uno_por_talla(self, tmp_path):
        """Cinco glosas de guantes de $20.000 no caen todas en el mismo código:
        DGH no deja pasar lo facturado del código (cada talla vale $20.000)."""
        entrada = _crear_famisanar(
            tmp_path / "FAMISANAR.xlsx", [["HUS570538", "FA0502", 20000, OBS_GUANTES]] * 3
        )
        regs = org.construir_registros(
            entrada,
            fecha=_FECHA,
            consecutivo=1,
            codigo_sufijo="01",
            mapa_codigos=None,
            servicios_dgh=org.leer_servicios_dgh(_dgh_del_lote(tmp_path)),
            trazas=[],
        )
        assert sorted(r["SLNSERPRO"] for r in regs) == ["FMQ0918-5", "FMQ0919-3", "FMQ0920-3"]

    def test_completar_no_toca_lo_que_ya_viene_lleno(self, tmp_path):
        ruta = _objeciones(
            tmp_path / "OBJECIONES.xlsx",
            [
                ("CO0701", "32606-2", 3500, "SERVICIO SIN COBERTURA LACTATO DE RINGER"),
                ("CO0701", None, 3500, OBS_O_DANADA),
                ("TA0101", None, 158496, OBS_ESTANCIA),
            ],
        )
        trazas: list[dict] = []
        servicios = org.leer_servicios_dgh(_dgh_del_lote(tmp_path))
        regs = org.completar_objeciones_armadas(ruta, servicios, trazas=trazas)
        assert [r["SLNSERPRO"] for r in regs] == ["32606-2", "29523-5", "129A02H"]
        assert [r["CROVALOBJ"] for r in regs] == [3500, 3500, 158496]
        assert [t["confianza"] for t in trazas] == ["ALTA", "BAJA"]
        assert "COMPLETADO" in trazas[1]["aviso"]

    def test_lo_que_venia_lleno_y_no_cuadra_va_a_revisar_sin_tocarlo(self, tmp_path):
        """El texto nombra el CLORURO y la celda trae el LACTATO: no se pisa, se
        dice (regla de oro: lo que el auditor llenó no se sobrescribe)."""
        ruta = _objeciones(
            tmp_path / "OBJECIONES.xlsx", [("CO0701", "32606-2", 3500, OBS_O_DANADA)]
        )
        trazas: list[dict] = []
        regs = org.completar_objeciones_armadas(
            ruta, org.leer_servicios_dgh(_dgh_del_lote(tmp_path)), trazas=trazas
        )
        assert regs[0]["SLNSERPRO"] == "32606-2"
        assert len(trazas) == 1 and trazas[0]["confianza"] == "YA VENÍA"
        assert "la celda trae 32606-2" in trazas[0]["aviso"]

    def test_recruzar_corrige_y_dice_que_traia(self, tmp_path):
        ruta = _objeciones(
            tmp_path / "OBJECIONES.xlsx", [("CO0701", "32606-2", 3500, OBS_O_DANADA)]
        )
        trazas: list[dict] = []
        regs = org.completar_objeciones_armadas(
            ruta, org.leer_servicios_dgh(_dgh_del_lote(tmp_path)), trazas=trazas, recruzar=True
        )
        assert regs[0]["SLNSERPRO"] == "29523-5"
        assert "CAMBIÓ: el archivo traía 32606-2 y ahora va 29523-5" in trazas[0]["aviso"]

    def test_recruzar_deja_lo_que_traia_si_el_cruce_no_lo_identifica(self, tmp_path):
        """Cambiar una adivinanza por otra no sirve: se queda lo que traía, con
        la forma del código del DGH (129A02 → 129A02H)."""
        ruta = _objeciones(tmp_path / "OBJECIONES.xlsx", [("TA0101", "129A02", 600, OBS_ESTANCIA)])
        trazas: list[dict] = []
        regs = org.completar_objeciones_armadas(
            ruta, org.leer_servicios_dgh(_dgh_del_lote(tmp_path)), trazas=trazas, recruzar=True
        )
        assert regs[0]["SLNSERPRO"] == "129A02H"
        assert trazas[0]["confianza"] == "YA VENÍA"
        assert org.AVISO_DEJADO in trazas[0]["aviso"]

    def test_la_misma_glosa_dos_veces_en_un_servicio_se_avisa_sin_tocar_la_plata(self, tmp_path):
        ruta = _objeciones(
            tmp_path / "OBJECIONES.xlsx",
            [
                ("CL0801", None, 12500, "SE OBJETA GLUCOSA EN SUERO NO PERTINENTE"),
                ("SO0801", None, 12500, "SE OBJETA GLUCOSA EN SUERO SIN SOPORTE"),
            ],
        )
        trazas: list[dict] = []
        regs = org.completar_objeciones_armadas(
            ruta, org.leer_servicios_dgh(_dgh_del_lote(tmp_path)), trazas=trazas
        )
        assert [r["CROVALOBJ"] for r in regs] == [12500, 12500]
        assert all("DOS VECES EL MISMO SERVICIO" in t["aviso"] for t in trazas)

    def test_completar_pide_un_objeciones_de_16_columnas(self, tmp_path):
        entrada = _crear_famisanar(tmp_path / "FAMISANAR.xlsx", [["HUS1", "CO0701", 1, "x"]])
        with pytest.raises(ValueError, match="16 columnas"):
            org.completar_objeciones_armadas(entrada, {})

    def test_la_linea_de_comandos(self, tmp_path):
        dgh = _dgh_del_lote(tmp_path)
        ruta = _objeciones(tmp_path / "OBJECIONES.xlsx", [("CO0701", None, 3500, OBS_O_DANADA)])
        salida, cruce = tmp_path / "OBJ_OK.xlsx", tmp_path / "CRUCE.xlsx"
        assert org.main(["--completar", str(ruta), "--salida", str(salida)]) == 1
        assert org.main(["--entrada", str(ruta), "--recruzar", "--salida", str(salida)]) == 1
        assert (
            org.main(["--entrada", str(ruta), "--completar", str(ruta), "--salida", str(salida)])
            == 1
        )
        codigo = org.main(
            [
                "--completar",
                str(ruta),
                "--servicios-dgh",
                str(dgh),
                "--salida",
                str(salida),
                "--reporte-cruce",
                str(cruce),
            ]
        )
        assert codigo == 0
        ws = openpyxl.load_workbook(salida).active
        assert ws.title == "OBJECIONES" and ws.cell(row=2, column=11).value == "29523-5"
        assert "REVISAR" in openpyxl.load_workbook(cruce).sheetnames
