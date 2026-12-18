"""Tests del bot de la SECRETARÍA DE SALUD (tools/organizar_objeciones_secretaria.py).

La Secretaría manda un Excel con un renglón por factura y, hacia la derecha,
bloques de OBJ. GENERAL (los códigos de glosa), OBJ. ESPECIFICA (el texto de su
auditor, con el servicio y el valor de cada «SE GLOSA») y VALOR. Yesid pidió el
17-12-2026 que cada valor vaya con su servicio del DGH, que entren todos los
códigos y que cada factura sume el VALOR TOTAL GLOSA.

Lo que hay que cuidar:
- los códigos, escritos con espacios por dentro o en el formato viejo;
- que cada valor del texto sea una pieza, sin los subtotales ni lo que se
  reconoce, y que las piezas sumen al peso la columna VALOR del bloque;
- que los códigos se repartan en el orden del texto, sin saltarse ninguno;
- que cada pieza vaya al servicio de la factura que le corresponde, y que lo
  repartido entre varios servicios dé el valor exacto;
- el tope del DGH (DGH-09): lo que sobra de un servicio se completa en otro
  del mismo tipo, y la factura sigue sumando lo que glosó la Secretaría;
- que el resultado no cambie de una corrida a otra;
- que ninguna celda de SLNSERPRO quede vacía ni con un código inventado.

Los archivos de estas pruebas se arman a propósito, con la forma del real y sin
datos de pacientes.
"""

from __future__ import annotations

import datetime as dt
import os
import subprocess
import sys
from pathlib import Path

import pytest

_TOOLS = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS))

import _cruce_dgh as cd  # noqa: E402
import organizar_objeciones_secretaria as bot  # noqa: E402

openpyxl = pytest.importorskip("openpyxl")

_FECHA = dt.datetime(2026, 12, 17)
ESTANCIA = "INTERNACION ADULTOS COMPLEJIDAD ALTA HABITACION MULTIPLE"
INTERMEDIO = "INTERNACION EN UNIDAD DE CUIDADO INTERMEDIO ADULTO"
MANEJO = "CUIDADO (MANEJO) INTRAHOSPITALARIO POR MEDICINA ESPECIALIZADA"


def _linea(codigo: str, descripcion: str, cant: int, valor: float) -> cd.LineaDgh:
    return cd.LineaDgh(codigo, descripcion, "", "", "", "", "", cant, valor)


def _factura(*lineas: tuple) -> bot.Factura:
    return bot.Factura([_linea(*x) for x in lineas])


def _pieza(texto: str) -> bot.Pieza:
    piezas, _, _ = bot.leer_piezas(texto)
    assert len(piezas) == 1, [p.nombre for p in piezas]
    return piezas[0]


def _reparto(partes: bot.Partes) -> list[tuple[str, int]]:
    """[(código del DGH, pesos)] de lo que devolvió `homologar`."""
    return [(s.codigo if s else "", v // 100) for s, v, *_ in partes]


# ─── Los códigos de glosa ───────────────────────────────────────────────────


class TestCodigos:
    def test_con_espacios_por_dentro(self):
        codigos, avisos = bot.codigos_de_glosa(
            "CL08      01 - LOS CARGOS POR APOYO DIAGNÓSTICO NO PERTINENTES FA06      03 - SE "
            "COBRAN DISPOSITIVOS INCLUIDOS EN OTRO SERVICIO"
        )
        assert codigos == ["CL0801", "FA0603"] and avisos == []

    def test_el_mismo_codigo_dos_veces_va_dos_veces(self):
        """Dos glosas con el mismo código en un bloque: «se tiene que ingresar
        todos los códigos»."""
        codigos, _ = bot.codigos_de_glosa("FA06 03 - VENDAS FA06 03 - EQUIPOS")
        assert codigos == ["FA0603", "FA0603"]

    def test_el_formato_viejo_de_la_res_3047(self):
        codigos, avisos = bot.codigos_de_glosa("5         06 - Materiales - COBERTURA")
        assert codigos == ["CO0601"]
        assert any("código viejo" in a for a in avisos)

    def test_sin_codigos(self):
        assert bot.codigos_de_glosa("")[0] == []


# ─── Las piezas del texto ───────────────────────────────────────────────────


class TestPiezas:
    def test_cada_valor_es_una_pieza_y_el_total_no(self):
        piezas, _, _ = bot.leer_piezas(
            "SE GLOSA EQUIPO EXTENSION DE ANESTESIA INCLUIDO EN LA DOTACION $8.000 SE GLOSA "
            "EQUIPO EN Y PARA IRRIGACION 128.800 TOTAL GLOSA $136.800"
        )
        assert [p.valor for p in piezas] == [800_000, 12_880_000]
        assert piezas[0].nombre.startswith("SE GLOSA EQUIPO EXTENSION DE ANESTESIA")

    def test_lo_que_se_reconoce_no_es_pieza(self):
        piezas, _, _ = bot.leer_piezas(
            "SE GLOSA MAYOR VALOR FACTURADO EN ALBUMINA AL 20 % X 50 ML SE RECONOCE PRECIO "
            "PROMEDIO MERCADO $268.000 AMPOLLA SE OBJETA LA DIFERENCIA GLOSA $2183.500"
        )
        assert [p.valor for p in piezas] == [218_350_000]
        assert piezas[0].reconoce == 268_000

    def test_la_cantidad_del_texto(self):
        assert _pieza("SE GLOSAN 37 TERAPIAS RESPIRATORIAS $1.494.800").cantidad == 37
        assert _pieza("SE GLOSAN DOS DIAS DE ESTANCIA $853.000").cantidad == 2

    def test_el_concepto_lo_dice_el_comienzo(self):
        """«SE GLOSAN 27 DÍAS DE ESTANCIA… PARA QUE AUTORIZARAN MATERIALES DE
        OSTEOSÍNTESIS» es estancia, no material."""
        p = _pieza(
            "SE GLOSAN 27 DIAS DE ESTANCIA DEL 19 DE DICIEMBRE AL 14 DE ENERO POR "
            "INOPORTUNIDAD EN REALIZAR EL PROCEDIMIENTO EN ESPERA DE QUE LA EPS AUTORIZARA "
            "LOS MATERIALES DE OSTEOSINTESIS $11.515.500"
        )
        assert p.principal == "01"


# ─── Que el bloque sume la columna VALOR ────────────────────────────────────


class TestCuadrar:
    def test_las_piezas_sin_valor_se_deducen(self):
        """HUS0000499658 del lote real: solo la estancia trae su valor. La
        decorticación va completa y la pleurectomía con lo que no se reconoce."""
        fac = _factura(
            ("326101", "DECORTICACION PULMONAR", 1, 11_745_100),
            ("324001", "PLEURECTOMIA", 1, 4_348_900),
            (
                "129A01",
                "INTERNACION ADULTOS COMPLEJIDAD ALTA HABITACION UNIPERSONAL",
                35,
                26_330_500,
            ),
        )
        texto = (
            "SE GLOSA LA DECORTICACIÓN NO PERTINENTE EL COBRO NO FACTURABLE YA QUE SEGÚN EL "
            "DECRETO 2423 EN EL CÓDIGO 6120 SE ENCUENTRA INCLUIDO EN LA PLEURECTOMIA TAMBIÉN SE "
            "GLOSA MVC EN LA PLEURECTOMIA SEGÚN CÓDIGO 6120 SE RECONOCE A 3.776.000 Y SE GLOSA LA "
            "DIFERENCIA. SE GLOSA MVC EN LA ESTANCIA DE HABITACIÓN UNIPERSONAL SE RECONOCE A "
            "DECRETO 2423 MENOS EL 10% 2.633.050"
        )
        piezas, ments, _ = bot.leer_piezas(texto)
        bot.cuadrar(piezas, ments, 1_495_105_000, fac)
        assert [p.valor // 100 for p in piezas] == [11_745_100, 572_900, 2_633_050]
        assert piezas[0].deducido and piezas[1].deducido and not piezas[2].deducido

    def test_dos_digitos_cambiados_de_puesto(self):
        fac = _factura(("FMO00854", "CLAVO DE ENTRADA EN LA PUNTA DEL TROCANTER", 1, 3_732_300))
        piezas, ments, _ = bot.leer_piezas(
            "SE GLOSA MAYOR VALOR COBRADO EN MATERIAL DE OSTEOSINTESIS GLOSA $3.128.028"
        )
        bot.cuadrar(piezas, ments, 302_812_800, fac)
        assert [p.valor for p in piezas] == [302_812_800]
        assert any("escribió $3.128.028" in a for a in piezas[0].avisos)

    def test_si_nada_explica_la_diferencia_va_al_mayor_y_se_dice(self):
        fac = _factura(("129A02", ESTANCIA, 8, 3_412_000), ("890602", MANEJO, 8, 844_000))
        piezas, ments, _ = bot.leer_piezas(
            "SE GLOSAN 2 DIAS DE ESTANCIA $853.000 SE GLOSAN 2 DIAS DE MANEJO DIARIO $211.000"
        )
        bot.cuadrar(piezas, ments, 106_400_020, fac)  # $1.064.000,20
        assert [p.valor for p in piezas] == [85_300_020, 21_100_000]
        assert piezas[0].avisos and not piezas[1].avisos


# ─── El código de cada pieza ────────────────────────────────────────────────


class TestRepartirCodigos:
    def test_cada_pieza_con_el_codigo_de_su_concepto(self):
        asignado, sobran = bot.repartir_codigos(
            [{"06"}, {"08"}, {"01"}], ["FA0603", "CL0801", "CL0101"]
        )
        assert asignado == [0, 1, 2] and sobran == []

    def test_dos_piezas_seguidas_comparten_un_codigo(self):
        asignado, sobran = bot.repartir_codigos([{"06"}, {"06"}, {"01"}], ["FA0603", "CL0101"])
        assert asignado == [0, 0, 1] and sobran == []

    def test_el_codigo_que_sobra_se_dice(self):
        asignado, sobran = bot.repartir_codigos([{"01"}], ["CL0101", "TA0101"])
        assert asignado == [0] and sobran == [1]

    def test_la_causal_del_texto_desempata(self):
        """Dos códigos del mismo concepto: «MAYOR VALOR» es tarifa (TA)."""
        asignado, sobran = bot.repartir_codigos(
            [{"01"}], ["CL0101", "TA0101"], ["SE GLOSA MAYOR VALOR COBRADO EN LA ESTANCIA"]
        )
        assert asignado == [1] and sobran == [0]


# ─── El servicio de cada pieza ──────────────────────────────────────────────


class TestHomologar:
    def test_el_nombre_y_las_unidades(self):
        fac = _factura(("19980025-6", "ALBUMINA HUMANA AL 20% X 50 ML", 10, 7_269_000))
        partes = bot.homologar(_pieza("SE GLOSAN 6 AMPOLLAS DE ALBUMINA $4.361.400"), fac)
        assert _reparto(partes) == [("19980025-6", 4_361_400)]
        assert partes[0][2] == "ALTA"

    def test_estancia_con_manejo_diario_va_en_los_dos(self):
        """HUS0000523952: 15 × ($426.500 de la habitación + $105.500 del manejo)."""
        fac = _factura(("129A02", ESTANCIA, 22, 9_383_000), ("890602", MANEJO, 23, 2_426_500))
        pieza = _pieza(
            "SE GLOSAN 15 DIAS DE ESTANCIA CON 15 DIAS DE MANEJO DIARIO NO PERTINENTE $7.980.000"
        )
        assert sorted(_reparto(bot.homologar(pieza, fac))) == [
            ("129A02", 6_397_500),
            ("890602", 1_582_500),
        ]

    def test_todo_el_material_de_osteosintesis(self):
        fac = _factura(
            ("FMO00488", "TORNILLO CORTICAL AUTORROSCANTE 3.5MM", 11, 1_172_600),
            ("FMO00537", "ARANDELAS 7 - 13 MM", 1, 55_000),
            ("FMO00540", "PLACA TERCIO DE CAÑA NO BLOQUEADA", 1, 150_100),
            ("FMQ3652", "SISTEMA CERRADO CON GEL SOLIDIFICANTE", 2, 74_800),
        )
        partes = bot.homologar(_pieza("SE GLOSA MATERIAL DE OTS POR VALOR DE $1.377.700"), fac)
        assert _reparto(partes) == [
            ("FMO00488", 1_172_600),
            ("FMO00537", 55_000),
            ("FMO00540", 150_100),
        ]

    def test_el_porcentaje_del_mots_va_en_cada_material(self):
        fac = _factura(
            ("FMO01294", "MINIPLACA RECTA DE ARNETT CON PUENTE", 3, 5_027_700),
            ("FMO01332", "TORNILLO MAXDRIVE DEL SISTEMA 2.0MM", 15, 4_209_000),
            ("FMO01367", "PLACA ORBITAL PERFIL 0.7 MM", 1, 1_853_000),
        )
        pieza = _pieza(
            "SE GLOSA EL 30% DEL MOTS YA QUE NO ANEXAN FACTURA DE COMPRA DONDE SE RECONOCE A "
            "FACTURA DE COMPRA MAS EL 5% $3.326.910"
        )
        assert _reparto(bot.homologar(pieza, fac)) == [
            ("FMO01294", 1_508_310),
            ("FMO01332", 1_262_700),
            ("FMO01367", 555_900),
        ]

    def test_la_diferencia_de_tarifa_por_dia(self):
        """HUS0000479964: los 12 días de cuidado intermedio se reconocen como
        habitación. No es la AMPUTACIÓN que nombra la explicación."""
        fac = _factura(
            ("107M01", INTERMEDIO, 25, 35_092_500),
            ("129A02", ESTANCIA, 9, 3_838_500),
            ("841701", "AMPUTACION POR ENCIMA DE RODILLA SOD", 1, 2_866_300),
        )
        pieza = _pieza(
            "SE GLOSAN 12 DÍAS DE ESTANCIA DEL 29 DE ENERO AL 10 DE FEBRERO NO PERTINENTE "
            "PACIENTE HEMODINAMICAMENTE ESTABLE EN ESPERA DE AMPUTACIÓN $11.726.400"
        )
        partes = bot.homologar(pieza, fac)
        assert _reparto(partes) == [("107M01", 11_726_400)]
        assert "12 × ($1.403.700 − $426.500)" in partes[0][3]

    def test_un_servicio_de_otro_concepto_no_es_la_estancia(self):
        """HUS0000529064: la colangiorresonancia es la razón, no lo glosado."""
        fac = _factura(
            ("129A02", ESTANCIA, 15, 6_397_500),
            ("883434", "COLANGIORESONANCIA", 1, 5_017_500),
        )
        pieza = _pieza(
            "SE GLOSA ESTANCIA POR 9 DÍAS DE ESTANCIA DEL 29 DE MAYO AL 6 DE JUNIO POR FALTA "
            "DE OPORTUNIDAD EN REPORTE DE COLANGIORESONANCIA $3.838.500"
        )
        assert _reparto(bot.homologar(pieza, fac)) == [("129A02", 3_838_500)]

    def test_mayor_valor_en_las_dos(self):
        fac = _factura(
            ("31124H", "ECOGRAFIA DOPPLER DE ARTERIAS UTERINAS", 1, 313_700),
            ("31125H", "ECOGRAFÍA DOPPLER OBSTETRICA CON EVALUACION DE CIRCULACION", 1, 313_700),
        )
        pieza = _pieza(
            "SE REALIZA GLOSA POR MVC EN ECOGRAFIA DOPPLER DE ARTERIAS UTERINAS Y ECOGRAFIA "
            "DOPPLER OBSTETRICA CON EVALUACION DE CIRCULACION SE AJUSTA MVC EN LAS DOS $62.200"
        )
        assert sorted(_reparto(bot.homologar(pieza, fac))) == [
            ("31124H", 31_100),
            ("31125H", 31_100),
        ]

    def test_vih_es_el_virus_de_inmunodeficiencia_humana(self):
        fac = _factura(
            ("906250", "VIRUS DE INMUNODEFICIENCIA HUMANA PRUEBA CONFIRMATORIA", 3, 2_196_900),
            ("FMQ4056", "EQUIPO PARA IRRIGACION DE UNA SOLA VIA", 1, 14_300),
        )
        pieza = _pieza("SE GLOSAN 2 PRUEBAS DE VIH EL DX SE CONFIRMA CON UNA SOLA GLOSA $1.464.600")
        partes = bot.homologar(pieza, fac)
        assert _reparto(partes) == [("906250", 1_464_600)] and partes[0][2] == "ALTA"

    def test_sin_el_dgh_de_la_factura_no_se_inventa_nada(self):
        partes = bot.homologar(_pieza("SE GLOSA UNA ECOGRAFIA $407.900"), bot.Factura([]))
        assert partes[0][0] is None and partes[0][2] == "SIN CRUCE"


# ─── El tope del DGH (DGH-09) ───────────────────────────────────────────────


class TestTope:
    def _renglon(self, pieza: bot.Pieza, fac: bot.Factura, codigo: str, valor: int):
        s = next(x for x in fac.servicios if x.codigo == codigo)
        return bot.Renglon("HUS0000500001", 1, pieza, valor, s, "MEDIA", "nombre", [], "FA0603")

    def test_las_vendas_se_completan_en_otra_venda_y_no_en_una_placa(self):
        fac = _factura(
            ("FMQ0052", "VENDA ELASTICA 3 X 5 YARDAS", 3, 9_300),
            ("QX0071", "VENDA ELASTICA 6 X 5 YARDAS", 2, 14_520),
            ("FMO00545", "PLACA LC-DCP DE 3.5 MM BAJO CONTACTO", 1, 423_700),
        )
        pieza = _pieza("SE GLOSAN TODOS LOS VENDAJES ELASTICOS $23.820")
        renglones = [self._renglon(pieza, fac, "FMQ0052", 2_382_000)]
        bot.topar(renglones, fac)
        assert [(r.servicio.codigo, r.valor // 100, r.confianza) for r in renglones] == [
            ("FMQ0052", 9_300, "MEDIA"),
            ("QX0071", 14_520, "BAJA"),
        ]
        assert renglones[1].codigo == "FA0603"

    def test_el_material_de_quirofano_es_06(self):
        assert bot.servicios_de([_linea("QX0071", "VENDA ELASTICA 6 X 5 YARDAS", 2, 14_520)])[
            0
        ].conceptos == {"06"}

    def test_si_no_cabe_en_ningun_servicio_se_dice_y_no_se_pierde(self):
        fac = _factura(("FMQ0052", "VENDA ELASTICA 3 X 5 YARDAS", 3, 9_300))
        pieza = _pieza("SE GLOSAN TODOS LOS VENDAJES ELASTICOS $10.000")
        renglones = [self._renglon(pieza, fac, "FMQ0052", 1_000_000)]
        bot.topar(renglones, fac)
        assert sum(r.valor for r in renglones) == 1_000_000
        assert any("no caben" in a for a in renglones[0].avisos)


# ─── Pesos enteros (DGH no recibe centavos) ─────────────────────────────────


class TestPesosEnteros:
    def test_sin_centavos_no_cambia_nada(self):
        assert bot.pesos_enteros([100_000, 250_000]) == [1_000, 2_500]

    def test_la_factura_pierde_solo_sus_centavos(self):
        """$1.000,60 + $2.000,60 = $3.001,20: van $3.001, no $3.000 (un peso
        por renglón), y el peso que juntan va en el de más centavos."""
        assert bot.pesos_enteros([100_060, 200_060]) == [1_000, 2_001]
        assert bot.pesos_enteros([100_070, 200_060]) == [1_001, 2_000]

    def test_lo_glosado_del_lote(self):
        facturas = [{"total": 85_300_020}, {"total": 100_060}, {"total": 200_060}]
        assert bot.lo_glosado_en_pesos(facturas) == 853_000 + 1_000 + 2_000


# ─── El lote completo ───────────────────────────────────────────────────────

F_MIXTA = "HUS0000500101"
F_CENTAVOS = "HUS0000500102"
CABECERA = [
    "FACTURA",
    "OBJ. GENERAL",
    "OBJ. ESPECIFICA",
    "VALOR",
    "OBJ. GENERAL",
    "OBJ. ESPECIFICA",
    "VALOR",
    "VALOR TOTAL GLOSA",
    "VALOR INICIAL A RECONOCER",
]
LOTE = [
    [
        "HUS500101",
        "FA06      03 - SE COBRAN DISPOSITIVOS INCLUIDOS CL01      01 - ESTANCIA NO PERTINENTE",
        "SE GLOSA EQUIPO EXTENSION DE ANESTESIA INCLUIDO EN LA DOTACION $8.000 "
        "SE GLOSAN 3 DIAS DE ESTANCIA $1.279.500",
        1_287_500,
        "TA06      01 - TARIFA DE DISPOSITIVOS",
        "SE GLOSA MAOS NO VIENE ADJUNTA FACTURA DE COMPRA PARA ESTABLECER EL VALOR GLOSA "
        "$1.048.900",
        1_048_900,
        2_336_400,
        9_000_000,
    ],
    [
        "HUS500102",
        "CL01      01 - ESTANCIA NO PERTINENTE",
        "SE GLOSAN 2 DIAS DE ESTANCIA $853.000",
        853_000.2,
        None,
        None,
        None,
        853_000.2,
        1_000_000,
    ],
]


def _secretaria(ruta: Path) -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Hoja1"
    ws.append(CABECERA)
    for fila in LOTE:
        ws.append(fila)
    wb.save(ruta)
    return ruta


def _dgh(ruta: Path) -> Path:
    filas = [
        ["FMQ0163-1", "EQUIPO EXTENSION DE ANESTESIA", F_MIXTA, 1, 8_000],
        ["129A02", ESTANCIA, F_MIXTA, 5, 2_132_500],
        ["FMO00488", "TORNILLO CORTICAL AUTORROSCANTE 3.5MM", F_MIXTA, 6, 625_200],
        ["FMO00545", "PLACA LC-DCP DE 3.5 MM BAJO CONTACTO", F_MIXTA, 1, 423_700],
        ["QX0071", "VENDA ELASTICA 6 X 5 YARDAS", F_MIXTA, 2, 14_520],
        ["129A02", ESTANCIA, F_CENTAVOS, 4, 1_706_000],
        ["890602", MANEJO, F_CENTAVOS, 4, 422_000],
    ]
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "DGDATATABLE"
    ws.append(
        [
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
    )
    for cod, desc, fac, cant, valor in filas:
        ws.append([cod, desc, "", "", "", fac, cant, valor, 0])
    wb.save(ruta)
    return ruta


@pytest.fixture
def archivos(tmp_path) -> dict:
    return {
        "entrada": _secretaria(tmp_path / "SECRETRIA_CARGAR.xlsx"),
        "dgh": _dgh(tmp_path / "SERVICIOS_FACTURADOS_DGH.xlsx"),
        "salida": tmp_path / "OBJECIONES_SECRETARIA_17122026.xlsx",
    }


def _correr(archivos: dict) -> int:
    return bot.main(
        [
            "--entrada",
            str(archivos["entrada"]),
            "--servicios-dgh",
            str(archivos["dgh"]),
            "--fecha",
            "2026-12-17",
            "--salida",
            str(archivos["salida"]),
        ]
    )


def _renglones(ruta: Path) -> list[tuple]:
    wb = openpyxl.load_workbook(ruta, read_only=True)
    try:
        return list(wb["OBJECIONES"].iter_rows(values_only=True))
    finally:
        wb.close()


class TestLote:
    def test_la_lectura(self, archivos):
        facturas, avisos = bot.leer_secretaria(archivos["entrada"])
        assert [f["factura"] for f in facturas] == [F_MIXTA, F_CENTAVOS]
        assert [len(f["bloques"]) for f in facturas] == [2, 1]
        assert facturas[0]["bloques"][0]["codigos"] == ["FA0603", "CL0101"]
        assert facturas[1]["total"] == 85_300_020
        assert avisos == []

    def test_el_archivo_para_el_dgh(self, archivos):
        assert _correr(archivos) == 0
        filas = _renglones(archivos["salida"])
        assert list(filas[0]) == [
            "CDCONSEC",
            "CDFECDOC",
            "CRNCXC",
            "CROFECOBJ",
            "CROREFERE",
            "CROOBSERV",
            "CROCLAOBJ",
            "CRNCLAOBJ",
            "GENUSUARIO4",
            "CRNCONOBJ",
            "SLNSERPRO",
            "IDRIPS",
            "CTNCENCOS",
            "CROVALOBJ",
            "CRDOBSERV",
            "CROTIPOBJ",
        ]
        datos = [dict(zip(filas[0], f)) for f in filas[1:]]
        por_factura: dict[str, float] = {}
        for d in datos:
            por_factura[d["CRNCXC"]] = por_factura.get(d["CRNCXC"], 0) + d["CROVALOBJ"]
            assert d["SLNSERPRO"], d  # DGH-06: ninguna vacía
            assert d["CTNCENCOS"] is None  # DGH-04
            assert d["CDFECDOC"] == _FECHA and d["CROFECOBJ"] == _FECHA  # G-01
            assert d["CROCLAOBJ"] == 0 and d["GENUSUARIO4"] == "999"
        # Cada factura suma su VALOR TOTAL GLOSA, sin los centavos: DGH solo
        # recibe pesos enteros, y el formato de la celda los escondía.
        assert por_factura == {F_MIXTA: 2_336_400, F_CENTAVOS: 853_000}
        assert all(isinstance(d["CROVALOBJ"], int) for d in datos)
        # Todos los códigos, cada uno con su servicio.
        mixta = sorted((d["CRNCONOBJ"], d["SLNSERPRO"], d["CROVALOBJ"]) for d in datos[:4])
        assert mixta == [
            ("CL0101", "129A02", 1_279_500),
            ("FA0603", "FMQ0163-1", 8_000),
            ("TA0601", "FMO00488", 625_200),
            ("TA0601", "FMO00545", 423_700),
        ]
        assert {d["CRNCXC"]: d["CROTIPOBJ"] for d in datos} == {F_MIXTA: 2, F_CENTAVOS: 1}
        assert {d["CRNCXC"]: d["CDCONSEC"] for d in datos} == {F_MIXTA: "1", F_CENTAVOS: "2"}

    def test_los_centavos_se_avisan_y_el_lote_cuadra(self, archivos, caplog):
        caplog.set_level("INFO")
        assert _correr(archivos) == 0
        assert "glosó con centavos en HUS0000500102" in caplog.text
        assert "(cuadra, sin los $0,20 de centavos" in caplog.text
        assert "NO CUADRA" not in caplog.text

    def test_el_cruce_trae_la_hoja_revisar(self, archivos):
        _correr(archivos)
        reporte = archivos["salida"].with_name("CRUCE_SECRETARIA_17122026.xlsx")
        wb = openpyxl.load_workbook(reporte, read_only=True)
        try:
            assert "REVISAR" in wb.sheetnames
        finally:
            wb.close()

    def test_el_resultado_no_cambia_de_una_corrida_a_otra(self, archivos, tmp_path):
        """Dos servicios que el texto nombra igual: con otro orden de los
        conjuntos de Python ganaba uno u otro (lo vio el lote del 17-12-2026)."""
        salidas = []
        for semilla in ("1", "2"):
            salida = tmp_path / f"OBJECIONES_SECRETARIA_{semilla}.xlsx"
            env = {**os.environ, "PYTHONHASHSEED": semilla}
            r = subprocess.run(
                [
                    sys.executable,
                    str(_TOOLS / "organizar_objeciones_secretaria.py"),
                    "--entrada",
                    str(archivos["entrada"]),
                    "--servicios-dgh",
                    str(archivos["dgh"]),
                    "--fecha",
                    "2026-12-17",
                    "--salida",
                    str(salida),
                ],
                env=env,
                capture_output=True,
                text=True,
                timeout=120,
            )
            assert r.returncode == 0, r.stdout + r.stderr
            salidas.append(_renglones(salida))
        assert salidas[0] == salidas[1]
