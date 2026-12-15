"""Tests del bot de la POLICÍA (tools/organizar_objeciones_policia.py).

La Policía manda la «Certificación de auditoría médica – glosa» en Excel: arriba
el membrete, un cuadro con un renglón por factura y, en MOTIVO DE GLOSA, una o
varias glosas, cada una con su código. El lote real del 14-12-2026 (radicación
4436) trajo 12 facturas por $1.934.400: once con la diferencia de tarifa de la
estancia (TA0101 sobre el 129A02H) y dos con la hoja de gastos ítem por ítem
(FA0602).

Lo que hay que cuidar:
- que una factura con varias glosas o con la hoja de gastos salga en un renglón
  por servicio, pero solo si las piezas suman al peso la columna VR. GLOSA;
- que nunca cambie un valor: si las piezas no suman, va un renglón con la
  columna, y a REVISAR;
- que el servicio vaya con el código que nombra la Policía si la factura lo
  tiene, también sin la H del hospital (129A02H = 129A02), y si no, por el
  nombre y el valor (FMQ01114 por FMQ0114);
- que lo que no cuadra en el texto («* 5 = $43.800») se diga sin tocar el valor;
- que el renglón de totales del pie no entre como objeción y se compare;
- que ninguna celda de SLNSERPRO quede vacía ni con un código inventado (DGH-06).

Los archivos de estas pruebas se arman a propósito, con la forma del real y sin
datos de pacientes.
"""

from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import pytest

_TOOLS = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS))

import _cruce_dgh as cd  # noqa: E402
import organizar_objeciones_policia as bot  # noqa: E402

openpyxl = pytest.importorskip("openpyxl")

_FECHA = dt.datetime(2026, 12, 14)

ENCABEZADOS = [
    "N.",
    "No.FACTURA",
    "FECHA DE FACTURA",
    "NOMBRE PACIENTE",
    "No. IDENTIFICACION",
    "DIAGNOSTICO O PROCEDIMIENTO",
    "VR. FACTURADO",
    "FECHA GLOSA",
    "VR. GLOSA ",
    "VALOR ACEPTADO IPS",
    "VR. A PAGAR",
    "MOTIVO DE GLOSA",
    "RESPUESTA GLOSA",
]

TA_6 = (
    "TA0101 GLOSA POR MVC A COD 129A02H INTERNACIÓN ADULTOS COMPLEJIDAD ALTA HABITACION "
    "MÚLTIPLE VALOR COBRADO $438.400 VR. PACTADO $416.500 DIF. $21.900  * 6 = $ 131.400"
)
FA_ENCABEZADO = (
    "FA0602 GLOSA A MATERIAL INCLUIDO EN MATERIALES Y SUTURAS UTILIZADOS EN PQX, GQ: 7 "
    "SEGÚN ART 49 AL 54 DECRETO 2423/96 ACTUALIZADO Decreto 2644 de 2022, SEGÚN HOJA DE "
    "GASTOS PQX"
)
# La factura con la estancia y la hoja de gastos: $131.400 + $25.300 = $156.700.
MOTIVO_MIXTO = (
    f"{TA_6}\n\n{FA_ENCABEZADO}\n"
    "FMQ0177 JERINGA DESECHABLE 5 ML $ 700 * 5 = $3.500\n"
    "FMQ0179-2 JERINGA DESECHABLE 20 ML $ 1.600 * 13 = $20.800\n"
    "FMQ0891-1 AGUJA DESECHABLE NO. 18 $200 *5 = 1.000 \n\nTOTAL \n$156.700"
)
# Solo la hoja de gastos, con el catéter escrito FMQ01114 (en el DGH es FMQ0114).
MOTIVO_GASTOS = (
    f"{FA_ENCABEZADO}\n\nFMQ01114 CATETER INTRAVENOSO 22 $ 5.800\n"
    "FMQ3652 SISTEMA CERRADO GEL SOLIDIFICANTE $37.400\n\nTOTAL \n$43.200"
)
# El texto dice 5 días, pero los $43.800 son 2: la factura tiene 2.
MOTIVO_DIAS_MAL = TA_6.replace("* 6 = $ 131.400", "* 5 = $43.800")
# Empieza con un salto de renglón, y el DGH tiene la estancia sin la H.
MOTIVO_SIN_H = "\n" + TA_6.replace("* 6 = $ 131.400", "* 4 = $ 87.600")

F_GASTOS = "HUS0000500001"
F_MIXTO = "HUS0000500002"
F_DIAS = "HUS0000500003"
F_SIN_H = "HUS0000500004"
F_CERO = "HUS0000500005"


def _certificacion(ruta: Path, renglones: list[tuple], *, membrete: bool = True) -> Path:
    """La certificación con la forma de la real: membrete, el cuadro en la fila
    14, el renglón de totales y el pie con la fecha de elaboración."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "CONTRATOS"
    if membrete:
        ws["D1"] = "ADMINISTRACIÓN DE RECURSOS LOGÍSTICOS Y FINANCIEROS "
        ws["A2"] = "Código: 1LF-FR-0131"
        ws["D3"] = "CERTIFICACIÓN DE AUDITORÍA MÉDICA- GLOSA"
        ws["L4"] = "POLICÍA NACIONAL"
        ws["A11"] = "No. RADICACION"
        ws["C11"] = 4436
        ws["D11"] = "DEL"
        ws["E11"] = dt.datetime(2026, 12, 4)
    for j, h in enumerate(ENCABEZADOS, start=1):
        ws.cell(row=14, column=j, value=h)
    fila = 15
    for n, factura, facturado, glosa, motivo in renglones:
        valores = [
            n,
            factura,
            dt.datetime(2026, 11, 1),
            "PACIENTE DE PRUEBA",
            "0",
            "PROCEDIMIENTO",
            facturado,
            None,
            glosa,
            0,
            facturado - glosa,
            motivo,
            0,
        ]
        for j, v in enumerate(valores, start=1):
            ws.cell(row=fila, column=j, value=v)
        fila += 1
    ws.cell(row=fila, column=7, value=sum(r[2] for r in renglones))
    ws.cell(row=fila, column=9, value=sum(r[3] for r in renglones))
    ws.cell(row=fila, column=10, value=0)
    ws.cell(row=fila + 3, column=1, value="Elaborado Por:   ")
    ws.cell(row=fila + 3, column=9, value="Recibido Por: ")
    ws.cell(row=fila + 4, column=3, value="AUDITOR DE PRUEBA")
    ws.cell(row=fila + 6, column=3, value=dt.datetime(2026, 12, 7))
    wb.save(ruta)
    return ruta


# El lote de prueba: la hoja de gastos, la mezcla, los días mal contados, la
# estancia sin la H y una factura sin glosa.
LOTE = [
    (1, "HUS500001", 7_000_000, 43_200, MOTIVO_GASTOS),
    (19, "HUS500002", 13_000_000, 156_700, MOTIVO_MIXTO),
    (40, "HUS500003", 3_800_000, 43_800, MOTIVO_DIAS_MAL),
    (47, "HUS500004", 5_400_000, 87_600, MOTIVO_SIN_H),
    (48, "HUS500005", 1_000_000, 0, ""),
]


def _dgh(ruta: Path) -> Path:
    """El export del DGH de esas facturas, con la estancia por tramos como el real."""
    cab = [
        "SERVICIOS DGH",
        "DESCRIPCION INSTITUCIONAL",
        "SLNSERPRO_CUPS",
        "DESCRIPCION CUPS",
        "CODIGO_MEDICAMENTO",
        "FACTURA",
        "CAT_SERVICIOS",
        "Vr_SERVICIO",
        "SALDO_FACT",
    ]
    estancia = "INTERNACION ADULTOS COMPLEJIDAD ALTA HABITACION MULTIPLE"
    filas = [
        ["FMQ0114", "CATETER INTRAVENOSO 22", "", "", "FMQ0114", F_GASTOS, 1, 5800],
        ["FMQ0114", "CATETER INTRAVENOSO 22", "", "", "FMQ0114", F_GASTOS, 1, 5800],
        ["FMQ0952", "ELECTRODO ECG ADULTO REF 302A", "", "", "FMQ0952", F_GASTOS, 3, 2400],
        [
            "FMQ3652",
            "SISTEMA CERRADO CON GEL SOLIDIFICANTE DESECH DE SUCCION ADULTO",
            "",
            "",
            "FMQ3652",
            F_GASTOS,
            1,
            37400,
        ],
        ["129A02H", estancia, "129A02", estancia, "", F_MIXTO, 1, 438400],
        ["129A02H", estancia, "129A02", estancia, "", F_MIXTO, 4, 1753600],
        ["129A02H", estancia, "129A02", estancia, "", F_MIXTO, 1, 438400],
        ["FMQ0177", "JERINGA DESECHABLES 5ML", "", "", "FMQ0177", F_MIXTO, 5, 3500],
        ["FMQ0179-2", "JERINGA DESECHABLE 20 ML", "", "", "FMQ0179-2", F_MIXTO, 4, 6400],
        ["FMQ0179-2", "JERINGA DESECHABLE 20 ML", "", "", "FMQ0179-2", F_MIXTO, 5, 8000],
        ["FMQ0179-2", "JERINGA DESECHABLE 20 ML", "", "", "FMQ0179-2", F_MIXTO, 4, 6400],
        [
            "FMQ0891-1",
            "AGUJA DESECHABLE NO. 18 X 1 PULGADA HIPODERMICA",
            "",
            "",
            "FMQ0891-1",
            F_MIXTO,
            5,
            1000,
        ],
        ["129A02H", estancia, "129A02", estancia, "", F_DIAS, 2, 876800],
        ["FMQ0113", "CATETER INTRAVENOSO 20", "", "", "FMQ0113", F_DIAS, 1, 5800],
        ["129A02", estancia, "129A02", estancia, "", F_SIN_H, 4, 1753600],
        ["FMQ0113", "CATETER INTRAVENOSO 20", "", "", "FMQ0113", F_SIN_H, 1, 5800],
        ["FMQ0113", "CATETER INTRAVENOSO 20", "", "", "FMQ0113", F_CERO, 1, 5800],
    ]
    saldo: dict[str, int] = {}
    for f in filas:
        saldo[f[5]] = saldo.get(f[5], 0) + f[7]
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "DGDATATABLE"
    ws.append(cab)
    for f in filas:
        ws.append([*f, saldo[f[5]]])
    wb.save(ruta)
    return ruta


@pytest.fixture
def lote(tmp_path) -> dict:
    """La certificación leída, sus objeciones, el export y lo que no entró."""
    omitidos: list[dict] = []
    cert = bot.leer_certificacion(_certificacion(tmp_path / "RADICADO.xlsx", LOTE), omitidos)
    servicios = cd.leer_servicios_dgh(_dgh(tmp_path / "DGH.xlsx"))
    objeciones = bot.objeciones_de(cert)
    trazas: list[dict] = []
    filas = bot.construir_filas(objeciones, _FECHA, servicios, trazas)
    return {
        "cert": cert,
        "omitidos": omitidos,
        "servicios": servicios,
        "objeciones": objeciones,
        "filas": filas,
        "trazas": trazas,
    }


def _de(filas: list[dict], factura: str) -> list[tuple]:
    return [
        (f["CRNCONOBJ"], f["SLNSERPRO"], f["CROVALOBJ"]) for f in filas if f["CRNCXC"] == factura
    ]


# ─── Las piezas del motivo ───────────────────────────────────────────────────


class TestPiezas:
    def test_la_estancia_y_la_hoja_de_gastos_se_parten_si_suman(self):
        piezas, notas, partida = bot.piezas_del_motivo(MOTIVO_MIXTO, 156_700)
        assert partida and notas == []
        assert [(p["codigo"], p["cod"], p["valor"]) for p in piezas] == [
            ("TA0101", "129A02H", 131_400),
            ("FA0602", "FMQ0177", 3_500),
            ("FA0602", "FMQ0179-2", 20_800),
            ("FA0602", "FMQ0891-1", 1_000),
        ]
        assert piezas[0]["nombre"] == "INTERNACIÓN ADULTOS COMPLEJIDAD ALTA HABITACION MÚLTIPLE"
        assert piezas[2]["unitario"] == 1_600 and piezas[2]["cantidad"] == 13

    def test_si_no_suman_va_un_renglon_con_la_columna(self):
        """Nunca se cambia un valor (regla 5): las piezas dan $156.700 y la
        columna $160.000. Va un renglón por $160.000, con el aviso."""
        piezas, notas, partida = bot.piezas_del_motivo(MOTIVO_MIXTO, 160_000)
        assert not partida
        assert len(piezas) == 1 and piezas[0]["valor"] == 160_000
        assert piezas[0]["codigo"] == "TA0101"
        assert any("4 piezas que suman $156.700" in n for n in notas)
        assert any("TOTAL $156.700" in n for n in notas)

    def test_el_texto_que_no_cuadra_se_avisa_y_va_la_columna(self):
        """HUS0000604016 del lote real: «DIF. $21.900 * 5 = $43.800»."""
        piezas, notas, partida = bot.piezas_del_motivo(MOTIVO_DIAS_MAL, 43_800)
        assert [p["valor"] for p in piezas] == [43_800] and not partida
        assert piezas[0]["cantidad"] == 5
        assert notas == [
            "el texto de la Policía no cuadra: $21.900 × 5 son $109.500, y dice = $43.800 "
            "(que son 2 × $21.900)"
        ]

    def test_el_total_sin_signo_pesos(self):
        """«FMQ0891-1 AGUJA DESECHABLE NO. 18 $200 *5 = 1.000», tal como vino."""
        m = bot._RE_ITEM.match("FMQ0891-1 AGUJA DESECHABLE NO. 18 $200 *5 = 1.000")
        assert m and m.group("cod") == "FMQ0891-1"
        assert (m.group("unitario"), m.group("cantidad"), m.group("total")) == ("200", "5", "1.000")

    def test_el_item_mal_multiplicado_se_avisa(self):
        motivo = f"{FA_ENCABEZADO}\nFMQ0177 JERINGA DESECHABLE 5 ML $ 700 * 5 = $3.600"
        piezas, notas, _ = bot.piezas_del_motivo(motivo, 3_600)
        assert [p["valor"] for p in piezas] == [3_600]
        assert any("$700 × 5 son $3.500" in n for n in notas)

    def test_el_renglon_que_no_se_entiende_no_deja_partir(self):
        """Un renglón entre los ítems que el bot no sabe leer puede ser un ítem
        sin valor: no se parte a ciegas."""
        motivo = MOTIVO_GASTOS.replace("\nFMQ3652", "\nOTRO MATERIAL SIN PRECIO\nFMQ3652")
        piezas, notas, partida = bot.piezas_del_motivo(motivo, 43_200)
        assert not partida and len(piezas) == 1 and piezas[0]["valor"] == 43_200
        assert any("OTRO MATERIAL SIN PRECIO" in n for n in notas)

    def test_el_motivo_sin_codigo_de_glosa(self):
        piezas, _, partida = bot.piezas_del_motivo("DIFERENCIA EN LA TARIFA DE LA ESTANCIA", 5_000)
        assert not partida and piezas[0]["codigo"] == "" and piezas[0]["valor"] == 5_000

    def test_una_linea_que_empieza_con_un_ano_no_es_una_glosa(self):
        """«de 2022» al empezar un renglón no es el código DE2022: solo cuentan los
        grupos del Manual (FA, TA, SO, AU, CO, CL, SA) y en mayúscula."""
        bloques, _ = bot._bloques("FA0602 GLOSA A MATERIAL INCLUIDO SEGÚN Decreto 2644\nde 2022")
        assert [b["codigo"] for b in bloques] == ["FA0602"]


# ─── Leer la certificación ───────────────────────────────────────────────────


class TestLeer:
    def test_la_radicacion_y_las_fechas(self, lote):
        cert = lote["cert"]
        assert cert["radicado"] == "4436"
        assert cert["fecha_radicacion"] == dt.datetime(2026, 12, 4)
        assert cert["fecha_elaborado"] == dt.datetime(2026, 12, 7)
        assert bot.fecha_del_lote(cert) == dt.datetime(2026, 12, 4)

    def test_las_facturas_cortas_se_alargan(self, lote):
        assert [f["factura"] for f in lote["cert"]["facturas"]] == [
            F_GASTOS,
            F_MIXTO,
            F_DIAS,
            F_SIN_H,
        ]

    def test_el_renglon_de_totales_no_entra_y_se_compara(self, lote):
        assert [o["motivo"] for o in lote["omitidos"]] == [cd.OMITIDO_TOTAL]
        suma = sum(o["valor"] for o in lote["objeciones"])
        avisos = cd.avisos_de_omitidos(lote["omitidos"], suma)
        assert len(avisos) == 1 and avisos[0].endswith("cuadra.")

    def test_la_factura_sin_glosa_no_entra_y_se_avisa(self, lote):
        assert [f["factura"] for f in lote["cert"]["sin_glosa"]] == [F_CERO]
        avisos = bot.avisos_del_lote(
            lote["cert"], lote["objeciones"], lote["filas"], lote["servicios"]
        )
        assert any("VR. GLOSA en cero" in a and F_CERO in a for a in avisos)

    def test_la_fila_con_glosa_y_sin_factura_no_se_pierde(self, tmp_path):
        ruta = _certificacion(tmp_path / "R.xlsx", [(1, "", 0, 5_000, TA_6)])
        omitidos: list[dict] = []
        cert = bot.leer_certificacion(ruta, omitidos)
        assert cert["facturas"] == []
        assert [o["motivo"] for o in omitidos] == [cd.OMITIDO_SIN_FACTURA, cd.OMITIDO_TOTAL]

    def test_sin_el_cuadro_se_para(self, tmp_path):
        wb = openpyxl.Workbook()
        wb.active.append(["FACTURA", "VALOR"])
        wb.save(tmp_path / "otro.xlsx")
        with pytest.raises(ValueError, match="no encontré el cuadro"):
            bot.leer_certificacion(tmp_path / "otro.xlsx")


# ─── El servicio de cada pieza ───────────────────────────────────────────────


class TestCruce:
    def test_la_hoja_de_gastos_con_el_codigo_del_dgh(self, lote):
        """FMQ01114 no está en la factura: cruza por el nombre y el valor con el
        FMQ0114, y el aviso del lote lo dice."""
        assert _de(lote["filas"], F_GASTOS) == [
            ("FA0602", "FMQ0114", 5_800),
            ("FA0602", "FMQ3652", 37_400),
        ]
        avisos = bot.avisos_del_lote(
            lote["cert"], lote["objeciones"], lote["filas"], lote["servicios"]
        )
        assert any("FMQ01114 de la Policía → FMQ0114 del DGH" in a for a in avisos)

    def test_la_estancia_y_los_items_cada_uno_con_su_servicio(self, lote):
        assert _de(lote["filas"], F_MIXTO) == [
            ("TA0101", "129A02H", 131_400),
            ("FA0602", "FMQ0177", 3_500),
            ("FA0602", "FMQ0179-2", 20_800),
            ("FA0602", "FMQ0891-1", 1_000),
        ]

    def test_la_estancia_sin_la_h_va_con_el_codigo_de_la_factura(self, lote):
        """El 129A02H no está en esa factura y DGH lo rechazaría: va el 129A02."""
        assert _de(lote["filas"], F_SIN_H) == [("TA0101", "129A02", 87_600)]
        traza = next(t for t in lote["trazas"] if t["factura"] == F_SIN_H)
        assert traza["confianza"] == "ALTA" and "sin la H" in traza["motivos"]
        avisos = bot.avisos_del_lote(
            lote["cert"], lote["objeciones"], lote["filas"], lote["servicios"]
        )
        assert any("129A02H de la Policía → 129A02 del DGH" in a for a in avisos)

    def test_los_dias_de_mas_van_a_revisar(self, lote):
        """El valor no cambia; el aviso dice lo que pasa, con los días facturados."""
        assert _de(lote["filas"], F_DIAS) == [("TA0101", "129A02H", 43_800)]
        traza = next(t for t in lote["trazas"] if t["factura"] == F_DIAS)
        assert "$21.900 × 5 son $109.500" in traza["aviso"]
        assert "la Policía cuenta 5 y la factura tiene 2 de 129A02H" in traza["aviso"]

    def test_lo_que_no_cruza_se_completa_con_un_servicio_de_la_factura(self, lote):
        """DGH-06: ninguna celda vacía. Un ítem que la factura no tiene se
        completa con uno de ella, en BAJA y a REVISAR; nunca con uno inventado."""
        o = dict(lote["objeciones"][0], cod_policia="ZZZ999", servicio="NADA PARECIDO", valor=1)
        o["unitario"] = 0
        cruce, aviso = bot.cruzar(o, lote["servicios"][F_GASTOS])
        assert cruce.confianza == "BAJA" and cruce.linea is not None
        assert cruce.linea.codigo in {x.codigo for x in lote["servicios"][F_GASTOS]}
        assert aviso.startswith("lo completó el bot")

    def test_la_factura_que_no_esta_en_el_export(self, lote):
        cruce, aviso = bot.cruzar(lote["objeciones"][0], [])
        assert cruce.linea is None and aviso == bot.AVISO_SIN_FACTURA

    def test_el_archivo_cumple_las_reglas(self, lote):
        filas = lote["filas"]
        assert len(filas) == 2 + 4 + 1 + 1
        assert sum(f["CROVALOBJ"] for f in filas) == 43_200 + 156_700 + 43_800 + 87_600
        assert all(f["SLNSERPRO"] for f in filas)
        assert all(f["CTNCENCOS"] is None for f in filas)
        assert {f["CROTIPOBJ"] for f in filas} == {0}
        # Un consecutivo por factura, de 1 a N.
        assert [f["CDCONSEC"] for f in filas] == ["1", "1", "2", "2", "2", "2", "3", "4"]
        revision = [
            {
                "factura": f["CRNCXC"],
                "slnserpro": f["SLNSERPRO"],
                "ctncencos": f["CTNCENCOS"],
                "crotipobj": f["CROTIPOBJ"],
                "codigo_glosa": f["CRNCONOBJ"],
                "valor": f["CROVALOBJ"],
            }
            for f in filas
        ]
        assert cd.verificar_reglas(revision, lote["servicios"]) == []
        # Las 13 jeringas están en 3 líneas del DGH: DGH mide contra la suma.
        assert cd.avisos_de_valor(revision, lote["servicios"]) == []

    def test_la_observacion_lleva_la_radicacion_y_el_renglon(self, lote):
        f = next(f for f in lote["filas"] if f["SLNSERPRO"] == "FMQ0179-2")
        assert f["CRDOBSERV"].startswith(
            "FA0602 FMQ0179-2 JERINGA DESECHABLE 20 ML: POLICIA rad. 4436 N. 19: GLOSA A MATERIAL"
        )
        assert "($1.600" not in f["CRDOBSERV"] and "$ 1.600 * 13 = $20.800" in f["CRDOBSERV"]
        assert f["CRDOBSERV"].endswith("$20800")


# ─── Reconocer la certificación (la pantalla «Objeciones DGH») ───────────────


class TestReconocer:
    def test_es_la_certificacion(self, tmp_path):
        ruta = _certificacion(tmp_path / "R.xlsx", LOTE)
        assert bot.es_certificacion_policia(ruta.read_bytes())

    def test_sin_el_membrete_no_se_le_atribuye(self, tmp_path):
        """El mismo cuadro sin el membrete de la Policía puede ser de otra
        entidad: no se le roba el archivo a nadie."""
        ruta = _certificacion(tmp_path / "R.xlsx", LOTE, membrete=False)
        assert not bot.es_certificacion_policia(ruta.read_bytes())

    def test_lo_que_no_es_un_excel(self):
        assert not bot.es_certificacion_policia(b"%PDF-1.4 cualquier cosa")
        assert not bot.es_certificacion_policia(b"")


# ─── El vínculo a otro libro (la certificación real trae uno de 87 MB) ────────

_RELACIONES = b"http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def _con_vinculo_a_otro_libro(ruta: Path) -> Path:
    """Le pone al Excel un vínculo a otro libro cuya copia no viene en el archivo.

    La certificación real de la Policía (14-12-2026) trae la copia de uno de
    87 MB, y abrirla con el vínculo tardaba 13 segundos cada vez. Si el vínculo
    se carga, este archivo no abre (falta la copia): así la prueba sabe si se
    cargó.
    """
    import io
    import zipfile

    entrada = zipfile.ZipFile(io.BytesIO(ruta.read_bytes()))
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as z:
        for parte in entrada.infolist():
            datos = entrada.read(parte.filename)
            if parte.filename == "xl/workbook.xml":
                datos = datos.replace(
                    b"</sheets>",
                    b'</sheets><externalReferences><externalReference xmlns:r="'
                    + _RELACIONES
                    + b'" r:id="rIdVinculo"/></externalReferences>',
                )
            elif parte.filename == "xl/_rels/workbook.xml.rels":
                datos = datos.replace(
                    b"</Relationships>",
                    b'<Relationship Id="rIdVinculo" Type="'
                    + _RELACIONES
                    + b'/externalLink" Target="externalLinks/externalLink1.xml"/>'
                    b"</Relationships>",
                )
            z.writestr(parte, datos)
    ruta.write_bytes(salida.getvalue())
    return ruta


class TestVinculoAOtroLibro:
    def test_la_prueba_sabe_si_se_carga(self, tmp_path):
        """Con el vínculo cargado, el archivo de la prueba no abre."""
        ruta = _con_vinculo_a_otro_libro(_certificacion(tmp_path / "R.xlsx", LOTE))
        with pytest.raises(KeyError):
            openpyxl.load_workbook(ruta, read_only=True)

    def test_el_bot_no_lo_carga(self, tmp_path):
        ruta = _con_vinculo_a_otro_libro(_certificacion(tmp_path / "R.xlsx", LOTE))
        assert bot.es_certificacion_policia(ruta.read_bytes())
        assert len(bot.leer_certificacion(ruta)["facturas"]) == 4

    def test_el_aviso_de_hojas_y_celdas_combinadas_tampoco(self, tmp_path):
        """`avisos_del_libro` del motor común (P-19) se calla si el archivo no le
        abre: con el vínculo cargado, el aviso de la celda combinada se perdía."""
        ruta = _certificacion(tmp_path / "R.xlsx", LOTE)
        wb = openpyxl.load_workbook(ruta)
        wb.active.merge_cells("D1:K2")
        wb.save(ruta)
        avisos = cd.avisos_del_libro(_con_vinculo_a_otro_libro(ruta))
        assert len(avisos) == 1 and "D1:K2" in avisos[0]


# ─── Por consola ─────────────────────────────────────────────────────────────


class TestConsola:
    def test_de_punta_a_punta(self, tmp_path, caplog):
        entrada = _certificacion(tmp_path / "RADICADO____4436.xlsx", LOTE)
        dgh = _dgh(tmp_path / "SERVICIOS_DE_FACTURAS_DGH.xlsx")
        caplog.set_level("INFO")
        codigo = bot.main(
            ["--entrada", str(entrada), "--servicios-dgh", str(dgh), "--fecha", "2026-12-14"]
        )
        assert codigo == 0
        # El nombre lleva la fecha de la radicación; adentro va la del cargue (G-01).
        salida = tmp_path / "OBJECIONES_POLICIA_04122026.xlsx"
        assert salida.is_file() and (tmp_path / "CRUCE_POLICIA_04122026.xlsx").is_file()
        filas = list(openpyxl.load_workbook(salida).active.values)
        assert filas[0][0] == "CDCONSEC" and len(filas[0]) == 16
        assert len(filas) - 1 == 8
        assert {f[1] for f in filas[1:]} == {_FECHA} and {f[3] for f in filas[1:]} == {_FECHA}
        assert sum(f[13] for f in filas[1:]) == 331_300
        assert "(cuadra)" in caplog.text

    def test_sin_el_archivo_no_sigue(self, tmp_path):
        dgh = _dgh(tmp_path / "DGH.xlsx")
        assert bot.main(["--entrada", str(tmp_path / "no.xlsx"), "--servicios-dgh", str(dgh)]) == 1
