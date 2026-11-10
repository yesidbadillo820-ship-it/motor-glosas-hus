"""Las mallas de conciliación de la entidad, dentro de la mesa (19-10-2026).

Pedido de Yesid, con las 130 mallas de la SECRETARÍA DE SALUD DE SANTANDER:
«necesito unir todos estos 130 exceles y llevarlos a la hoja de trabajo que
estamos manejando nosotros … y colocarle algo para cuando sea así y envíen un
trabajo de estos él abra una mesa de trabajo, rellene los datos y deje lista
el acta solo para descargar y listo».

Lo que estas pruebas cuidan:

  · que las columnas se ubiquen por sus rótulos, y den las letras del formato
    real (FACTURA en O, la financiera en BH:BJ y su conciliación en CE:CH),
    aunque la malla traiga una columna de más;
  · que de cada bloque con glosa salga una decisión, con el sin conciliar
    RECALCULADO (las fórmulas pueden venir sin valor guardado);
  · que lo raro no se calle (segunda instancia, negativos, más aceptado que
    glosado, la misma glosa en dos archivos) y no se escriba solo;
  · que en la mesa se llene lo que cuadra, con la frase de la mesa, y que lo
    decidido a mano, los empates y los descuadres queden para una persona.

Las mallas de estas pruebas se arman aquí, con la MISMA forma de la real
(filas 1 a 12, las mismas columnas, rótulos, celdas combinadas y fórmulas),
y con datos inventados: ningún paciente, factura ni radicado es real.
"""

from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

import openpyxl
import pytest
from openpyxl.utils import column_index_from_string, get_column_letter
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import MESA_CERRADA
from app.services import acta_conciliacion_armar as armador
from app.services import mallas_conciliacion_entidad as mallas
from app.services import mesa_conciliacion as mesa_svc
from app.services.acta_conciliacion_excel import Acta, LineaActa

# ══ La forma de la malla real (rótulos y celdas combinadas, sin datos) ════

_FILA_8 = {
    "A": "DATOS GENERALES",
    "N": "DATOS FACTURA",
    "AA": "ESTADO DE AFILIACION",
    "AP": "OBSERVACIONES / GLOSAS INICIALES POR AUDITORIA",
    "BO": "VALOR INICIAL A RECONOCER       OFERTA          (MENOS  GLOSAS BASE DATOS "
    "-SUBTOTAL GLOSAS INICIALES)",
    "BP": "OBSERVACIONES",
    "BQ": "VALOR ACEPTADO POR LA IPS",
    "BR": "VALOR NO ACEPTADO POR LA IPS",
    "BS": "C O N C I L I A C I O N     DE    G L O S A S",
    "CL": "VALOR A RECONOCER POR CONCILIACION PRIMERA INSTANCIA ACEPTADA SSS",
    "CM": "CRITERIO PARA NO ACEPTACION DE GLOSAS",
    "CO": "VALORES CONCILIACION SEGUNDA INSTANCIA",
    "CR": "CRITERIO PARA NO ACEPTACION DE GLOSAS PARA ENVIAR A SUPERSALUD",
    "CS": "CONCILIACION ULTIMA INSTANCIA A RECONOCER SSS",
    "CT": "GRAN TOTAL A RECONOCER",
    "CU": "OBSERVACIONES",
}
_FILA_9 = {
    "AP": "BASE DE DATOS",
    "AV": "AUDITORIA MEDICA",
    "BB": "AUDITORIA ODONTOLOGICA",
    "BH": "AUDITORIA FINANCIERA",
    "BN": "SUB TOTAL GLOSAS INICIALES (medica,Odon, Financiera)",
    "BS": "CONCILIACION BASE DE DATOS",
    "BW": "CONCILIACION MEDICA",
    "CA": "CONCILIACION ODONTOLIGA",  # así, mal escrito, como en la real
    "CE": "CONCILIACION FINANCIERA",
    "CI": "VALORES CONCILIADOS",
}
_FILA_10 = {
    "A": "CONSECUTIVO",
    "B": "CODIGO DEL PRESTADOR",
    "C": "NUMERO DE CONTRATO",
    "D": "COBERTURA",
    "E": "MODO DE ACCESO AL SERVICIO",
    "F": "GRUPO POBLACIONAL",
    "G": "ETNIA",
    "H": "CONDICION DEL USUARIO",
    "I": "SERVICIO",
    "J": "NIVEL DE COMPLEJIDAD",
    "K": "DIAGNOSTICO",
    "L": "DETALLE DIAGNOSTICO",
    "M": "MUNICIPIO",
    "N": "PREFIJO",
    "O": "FACTURA",
    "P": "FECHA DE FACTURA",
    "Q": "FECHA ATENCION",
    "R": "TIPO DOCUMENTO",
    "S": "DOCUMENTO",
    "T": "NOMBRES Y APELLIDOS",
    "U": "FECHA DE NACIMIENTO",
    "V": "SEXO",
    "W": "VALOR FACTURA",
    "X": "VALOR CUOTA RECUPERACIÓN",
    "Y": "IVA",
    "Z": "SALDO OFERTA",
    "AA": "SISBEN ",
    "AE": "INSTITUCIONALIZADO",
    "AF": "DESPLAZADOS",
    "AH": "ARS",
    "AN": "EPS",
    "AP": "OBSERVACION AUDITADA",
    "AR": "SUB TOTAL GLOSA BASE DATOS",
    "AS": "OBSERVACION INFORMADA",
    "AU": "SUB TOTAL GLOSA BASE DATOS INFORMADA",
    "AV": "OBSERVACION AUDITADA",
    "AX": "SUB TOTAL GLOSA MEDICA",
    "AY": "OBSERVACION INFORMADA",
    "BA": "SUB TOTAL GLOSA MEDICA INFORMADA",
    "BB": "OBSERVACION AUDITADA",
    "BD": "SUBTOTAL  GLOSA ODONTOLOGICA",
    "BE": "OBSRVACIONES INFORMADAS",
    "BG": "SUB TOTAL GLOSA ODONTOLOGICA INFORMADA ",
    "BH": "OBSERVACION AUDITADA",
    "BJ": "SUB TOTAL GLOSA FINANCIERA",
    "BK": "OBSERVACION INFORMADA",
    "BM": "SUBTOTAL GLOSA FINANCIERA INFORMADA",
    "BS": "OBSERVACIO",
    "BT": "VALOR ACEPTADO IPS",
    "BU": "VALOR ACEPTADO SSS",
    "BV": "VALOR SIN CONCILIAR",
    "BW": "OBSERVACION",
    "BX": "VALOR ACEPTADO IPS",
    "BY": "VALOR ACEPTADO SSS",
    "BZ": "VALOR SIN CONCILIAR",
    "CA": "OBSERVACION",
    "CB": "VALOR ACEPTADO POR LA IPS",
    "CC": "VALOR ACEPTADO POR SSS",
    "CD": "VALOR SIN CONCILIAR",
    "CE": "OBSERVACION",
    "CF": "VALOR ACEPTADO IPS",
    "CG": "VALOR ACEPTADO SSS",
    "CH": "VALOR SIN CONCILIAR",
    "CI": "TOTAL GLOSAS ACEPTADAS IPS",
    "CJ": "TOTAL GLOSAS ACEPTADAS  SSS",
    "CK": "TOTAL SIN CONCILIAR",
    "CO": "TOTAL GLOSAS ACEPTADAS IPS",
    "CP": "TOTAL GLOSAS ACEPTADAS  SSS",
    "CQ": "TOTAL SIN CONCILIAR PARA CONCEPTO SUPER",
}
_FILA_11 = {
    "AA": "MUNICIPIO",
    "AB": "NIVEL",
    "AC": "FECHA ENC",
    "AD": "FECHA MODIF",
    "AF": "DPTO",
    "AG": "MUNICIPIO",
    "AH": "MUNICIPIO",
    "AI": "CODIGO",
    "AJ": "TIPO",
    "AK": "FECHA AFIL",
    "AL": "FECHA AFIL ESTADO",
    "AM": "ESTADO",
    "AN": "MUNICIPIO",
    "AO": "CODIGO",
    "AP": "OBJECION GENERAL ",
    "AQ": "OBJECION ESPECIFICA",
    "AS": "OBJECION GENERAL ",
    "AT": "OBJECION ESPECIFICA",
    "AV": "OBJECION GENERAL",
    "AW": "OBJECION ESPECIFICA",
    "AY": "OBJECION GENERAL",
    "AZ": "OBJECION ESPECIFICA",
    "BB": "OBJECION GENERAL",
    "BC": "OBJECION ESPECIFICA",
    "BE": "OBJECION GENERAL",
    "BF": "OBJECION ESPECIFICA",
    "BH": "OBJECION GENERAL",
    "BI": "OBJECION ESPECIFICA",
    "BK": "OBJECION GENERAL",
    "BL": "OBJECION ESPECIFICA",
    "CM": "IPS",
    "CN": "SSS",
}
# Las 95 celdas combinadas de la malla real.
_COMBINADAS = (
    "A10:A11 A8:M9 AA10:AD10 AA8:AO9 AE10:AE11 AF10:AG10 AH10:AM10 AN10:AO10 AP10:AQ10 "
    "AP8:BN8 AP9:AU9 AR10:AR11 AS10:AT10 AU10:AU11 AV10:AW10 AV9:BA9 AX10:AX11 AY10:AZ10 "
    "B10:B11 BA10:BA11 BB10:BC10 BB9:BG9 BD10:BD11 BE10:BF10 BG10:BG11 BH10:BI10 BH9:BM9 "
    "BJ10:BJ11 BK10:BL10 BM10:BM11 BN9:BN11 BO8:BO11 BP8:BP11 BQ8:BQ11 BR8:BR11 BS10:BS11 "
    "BS8:CK8 BS9:BV9 BT10:BT11 BU10:BU11 BV10:BV11 BW10:BW11 BW9:BZ9 BX10:BX11 BY10:BY11 "
    "BZ10:BZ11 C10:C11 CA10:CA11 CA9:CD9 CB10:CB11 CC10:CC11 CD10:CD11 CE10:CE11 CE9:CH9 "
    "CF10:CF11 CG10:CG11 CH10:CH11 CI10:CI11 CI9:CK9 CJ10:CJ11 CK10:CK11 CL8:CL11 CM8:CN10 "
    "CO10:CO11 CO8:CQ9 CP10:CP11 CQ10:CQ11 CR8:CR11 CS8:CS11 CT8:CT11 CU8:CW11 D10:D11 "
    "E10:E11 F10:F11 G10:G11 H10:H11 I10:I11 J10:J11 K10:K11 L10:L11 M10:M11 N10:N11 N8:Z9 "
    "O10:O11 P10:P11 Q10:Q11 R10:R11 S10:S11 T10:T11 U10:U11 V10:V11 W10:W11 X10:X11 "
    "Y10:Y11 Z10:Z11"
).split()

# Cada bloque: objeción general, específica, subtotal → observación de la
# conciliación, acepta IPS, acepta SSS, sin conciliar.
_COLUMNAS = {
    "BASE DE DATOS": ("AP", "AQ", "AR", "BS", "BT", "BU", "BV"),
    "MEDICA": ("AV", "AW", "AX", "BW", "BX", "BY", "BZ"),
    "ODONTOLOGICA": ("BB", "BC", "BD", "CA", "CB", "CC", "CD"),
    "FINANCIERA": ("BH", "BI", "BJ", "CE", "CF", "CG", "CH"),
}
_SUBTOTALES_INFORMADOS = ("AU", "BA", "BG", "BM")

FA0603 = "FA06      03 - SE COBRAN DISPOSITIVOS DE PRUEBA - FACTURACION-DISPOSITIVOS"
SO0801 = "SO08      01 - AUSENCIA DE SOPORTES DE PRUEBA - SOPORTES-APOYO DIAGNOSTICO"
VIEJO_302 = "3 02 - Consultas  interconsultas y visitas médicas - SOPORTES"
CL0201 = "CL02      01 - PERTINENCIA DE PRUEBA - PERTINENCIA"


@dataclass
class Glosa:
    general: str
    glosado: float
    acepta_ips: Optional[float] = 0
    acepta_sss: Optional[float] = 0
    observacion: str = ""
    especifica: str = "MOTIVO DE PRUEBA"
    # Un número escrito a mano en «sin conciliar», en vez de la fórmula.
    sin_conciliar_escrito: Optional[float] = None


@dataclass
class Renglon:
    factura: Any = 900001
    bloques: dict[str, Glosa] = field(default_factory=dict)
    prefijo: str = "HUS"
    valor_factura: float = 1_000_000
    segunda: tuple[float, float, float] = (0, 0, 0)
    ultima: Any = 0
    # La respuesta de la IPS a la glosa inicial (BQ, BR de la fila 8).
    respuesta_acepta: float = 0
    respuesta_no_acepta: float = 0


def _malla(
    *renglones: Renglon,
    radicado: Any = "20259999000001",
    columna_de_mas: bool = False,
) -> bytes:
    """Una malla con la forma de la real. `columna_de_mas` mete una columna
    nueva antes de PREFIJO: todo lo de la derecha se corre una letra."""

    def c(letra: str) -> int:
        n = column_index_from_string(letra)
        return n + 1 if columna_de_mas and n >= column_index_from_string("N") else n

    def L(letra: str) -> str:
        return get_column_letter(c(letra))

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Hoja1"
    ws["A1"] = "ESE HOSPITAL DE PRUEBA "
    ws["A3"], ws["B3"] = "CONTRATO: ", "CONTRATO DE PRUEBA"
    ws["A4"], ws["B4"] = "NIT: ", 800000001
    ws["A5"], ws["B5"] = "RADICADO:", radicado
    for fila, rotulos in ((8, _FILA_8), (9, _FILA_9), (10, _FILA_10), (11, _FILA_11)):
        for letra, texto in rotulos.items():
            ws.cell(fila, c(letra), texto)
    if columna_de_mas:
        ws.cell(10, column_index_from_string("N"), "ZONA")
    for rango in _COMBINADAS:
        a, b = rango.split(":")
        la, fa = re.match(r"([A-Z]+)(\d+)", a).groups()
        lb, fb = re.match(r"([A-Z]+)(\d+)", b).groups()
        ws.merge_cells(f"{L(la)}{fa}:{L(lb)}{fb}")

    for i, r in enumerate(renglones):
        f = 12 + i

        def pon(letra: str, valor: Any) -> None:
            ws.cell(f, c(letra), valor)

        pon("A", i + 1)
        pon("N", r.prefijo)
        pon("O", r.factura)
        pon("P", datetime(2025, 1, 2))
        pon("Q", datetime(2025, 1, 1))
        pon("R", "CC")
        pon("S", "99999999")
        pon("T", "PACIENTE DE PRUEBA")
        pon("U", datetime(1990, 1, 1))
        pon("W", r.valor_factura)
        pon("Z", r.valor_factura)
        for letra in _SUBTOTALES_INFORMADOS:
            pon(letra, 0)
        subtotal = 0.0
        for tipo, (gen, esp, sub, obs, ips, sss, sin) in _COLUMNAS.items():
            g = r.bloques.get(tipo)
            pon(sub, g.glosado if g else 0)
            pon(ips, (g.acepta_ips if g else 0))
            pon(sss, (g.acepta_sss if g else 0))
            if g and g.sin_conciliar_escrito is not None:
                pon(sin, g.sin_conciliar_escrito)
            else:
                pon(sin, f"={L(sub)}{f}-{L(ips)}{f}-{L(sss)}{f}")
            if g:
                pon(gen, g.general)
                pon(esp, g.especifica)
                pon(obs, g.observacion or None)
                subtotal += g.glosado
        pon("BN", subtotal)
        pon("BO", f"={L('Z')}{f}-{L('BN')}{f}")
        pon("BQ", r.respuesta_acepta)
        pon("BR", r.respuesta_no_acepta)
        pon("CI", "=" + "+".join(f"{L(x)}{f}" for x in ("BT", "BX", "CB", "CF")))
        pon("CJ", "=" + "+".join(f"{L(x)}{f}" for x in ("BU", "BY", "CC", "CG")))
        pon("CK", "=" + "+".join(f"{L(x)}{f}" for x in ("BV", "BZ", "CD", "CH")))
        pon("CL", 0)
        for letra, valor in zip(("CO", "CP", "CQ"), r.segunda):
            pon(letra, valor)
        pon("CS", r.ultima)
        pon("CT", f"={L('Z')}{f}-{L('BN')}{f}+{L('CJ')}{f}")
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _levanta_todo(factura: Any = 900001, valor: float = 50_000, general: str = FA0603) -> Renglon:
    return Renglon(
        factura=factura,
        bloques={
            "FINANCIERA": Glosa(general, valor, 0, valor, "SSS LEVANTA GLOSA, LA IPS ANEXA SOPORTE")
        },
    )


def _retocar(contenido: bytes, cambio: Any) -> bytes:
    """La malla con un cambio a mano en su hoja (una celda, una combinada)."""
    wb = openpyxl.load_workbook(io.BytesIO(contenido))
    cambio(wb["Hoja1"])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _zip(archivos: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for nombre, datos in archivos.items():
            z.writestr(nombre, datos)
    return buf.getvalue()


def _leer(*mallas_: bytes, nombres: Optional[list[str]] = None) -> mallas.Lectura:
    nombres = nombres or [f"RAD {i} DE 2025.xlsx" for i in range(1, len(mallas_) + 1)]
    return mallas.leer_mallas(list(zip(nombres, mallas_)))


# ══ 1. Dónde está cada cosa ═════════════════════════════════════════════
class TestLasColumnasSeUbicanPorSusRotulos:
    def _formato(self, contenido: bytes) -> dict:
        ws = openpyxl.load_workbook(io.BytesIO(contenido), data_only=True)["Hoja1"]
        return mallas.ubicar_columnas(ws).letras()

    def test_con_el_formato_real_dan_las_letras_de_siempre(self):
        f = self._formato(_malla(_levanta_todo()))
        assert (f["prefijo"], f["factura"], f["radicado"]) == ("N", "O", "B5")
        assert f["segunda_instancia"] == ["CO", "CP", "CQ"]
        assert f["ultima_instancia"] == ["CS"]
        for tipo, letras in _COLUMNAS.items():
            b = f["bloques"][tipo]
            assert (
                b["general"],
                b["especifica"],
                b["subtotal"],
                b["observacion"],
                b["acepta_ips"],
                b["acepta_sss"],
                b["sin_conciliar"],
            ) == letras, tipo

    def test_una_columna_de_mas_no_corre_los_valores(self):
        f = self._formato(_malla(_levanta_todo(), columna_de_mas=True))
        assert f["factura"] == "P"
        assert f["bloques"]["FINANCIERA"]["subtotal"] == "BK"
        assert f["bloques"]["FINANCIERA"]["acepta_sss"] == "CH"
        d = _leer(_malla(_levanta_todo(valor=70_000), columna_de_mas=True)).decisiones
        assert [(x.factura, x.valor_glosado, x.levanta_entidad) for x in d] == [
            ("HUS0000900001", 70_000, 70_000)
        ]


# ══ 2. Leer las decisiones ══════════════════════════════════════════════
class TestLasDecisiones:
    def test_levanta_todo(self):
        lec = _leer(_malla(_levanta_todo()))
        assert lec.archivos_leidos == ["RAD 1 DE 2025.xlsx"]
        (d,) = lec.decisiones
        assert d.factura == "HUS0000900001" and d.factura_clave == "900001"
        assert d.radicado == "20259999000001"
        assert (d.bloque, d.cod_glosa, d.tipificacion) == ("FINANCIERA", "FA0603", "FACTURACION")
        assert (d.valor_glosado, d.acepta_ips, d.levanta_entidad, d.sin_conciliar) == (
            50_000,
            0,
            50_000,
            0,
        )
        assert d.observacion == "SSS LEVANTA GLOSA, LA IPS ANEXA SOPORTE"
        assert d.motivo == "MOTIVO DE PRUEBA"
        assert d.avisos == [] and d.bloqueo == ""

    def test_acepta_parcial_y_levanta_el_resto(self):
        r = Renglon(bloques={"FINANCIERA": Glosa(FA0603, 50_000, 10_000, 40_000, "MAYOR VALOR")})
        (d,) = _leer(_malla(r)).decisiones
        assert (d.acepta_ips, d.levanta_entidad, d.sin_conciliar) == (10_000, 40_000, 0)

    def test_lo_que_queda_sin_conciliar_es_lo_ratificado(self):
        r = Renglon(bloques={"FINANCIERA": Glosa(SO0801, 50_000, 0, 20_000, "SSS RATIFICA")})
        (d,) = _leer(_malla(r)).decisiones
        assert d.cod_glosa == "SO0801"
        assert (d.acepta_ips, d.levanta_entidad, d.sin_conciliar) == (0, 20_000, 30_000)

    def test_dos_bloques_con_glosa_en_el_mismo_renglon_son_dos_decisiones(self):
        r = Renglon(
            bloques={
                "MEDICA": Glosa(CL0201, 30_000, 0, 30_000, "SSS LEVANTA"),
                "FINANCIERA": Glosa(FA0603, 20_000, 5_000, 15_000, "SE ACEPTA"),
            }
        )
        d = _leer(_malla(r)).decisiones
        assert [(x.bloque, x.cod_glosa, x.valor_glosado) for x in d] == [
            ("MEDICA", "CL0201", 30_000),
            ("FINANCIERA", "FA0603", 20_000),
        ]

    def test_dos_renglones(self):
        d = _leer(_malla(_levanta_todo(900001), _levanta_todo(900002, 7_000))).decisiones
        assert [(x.factura, x.fila, x.valor_glosado) for x in d] == [
            ("HUS0000900001", 12, 50_000),
            ("HUS0000900002", 13, 7_000),
        ]

    def test_las_formulas_sin_valor_guardado_se_recalculan(self):
        """openpyxl no guarda el valor de las fórmulas: «sin conciliar» viene
        vacío. Se recalcula: glosado − aceptado IPS − aceptado SSS."""
        contenido = _malla(Renglon(bloques={"FINANCIERA": Glosa(FA0603, 9_000, 1_000, 3_000, "X")}))
        ws = openpyxl.load_workbook(io.BytesIO(contenido), data_only=True)["Hoja1"]
        assert ws["CH12"].value is None  # la fórmula, sin valor guardado
        (d,) = _leer(contenido).decisiones
        assert d.sin_conciliar == 5_000 and d.bloqueo == ""

    def test_un_subtotal_con_formula_sin_valor_se_calcula(self):
        contenido = _malla(_levanta_todo(valor=8_000))
        wb = openpyxl.load_workbook(io.BytesIO(contenido))
        wb["Hoja1"]["BJ12"] = "=4000+AR12+4000"
        buf = io.BytesIO()
        wb.save(buf)
        (d,) = _leer(buf.getvalue()).decisiones
        assert d.valor_glosado == 8_000 and d.bloqueo == ""

    @pytest.mark.parametrize(
        "radicado",
        [20259999000002, 20259999000002.0, "20259999000002", " 20259999000002 "],
    )
    def test_el_radicado_como_numero_o_como_texto(self, radicado):
        (d,) = _leer(_malla(_levanta_todo(), radicado=radicado)).decisiones
        assert d.radicado == "20259999000002"

    def test_codigo_del_manual_anterior(self):
        (d,) = _leer(_malla(_levanta_todo(general=VIEJO_302))).decisiones
        assert (d.cod_glosa, d.tipificacion) == ("302", "SOPORTES")

    @pytest.mark.parametrize(
        "texto,codigo",
        [
            (FA0603, "FA0603"),
            ("SO08 01 - ALGO", "SO0801"),
            ("ta08 01 tarifas", "TA0801"),
            (VIEJO_302, "302"),
            ("208", "208"),
            ("SE GLOSA EL TOTAL", ""),
            ("1500 PESOS", ""),
        ],
    )
    def test_el_codigo_sale_de_la_objecion_general(self, texto, codigo):
        assert mallas.codigo_de_la_objecion(texto) == codigo

    def test_una_factura_numero_decimal_no_gana_un_cero(self):
        (d,) = _leer(_malla(_levanta_todo(factura=900001.0))).decisiones
        assert d.factura_clave == "900001"


# ══ 3. Lo raro no se calla ══════════════════════════════════════════════
class TestLosAvisos:
    def test_segunda_instancia_con_valor(self):
        r = _levanta_todo()
        r.segunda = (0, 1_000, 0)
        (d,) = _leer(_malla(r)).decisiones
        assert "segunda o última instancia" in d.bloqueo
        assert "CP" in d.bloqueo

    def test_ultima_instancia_con_valor(self):
        r = _levanta_todo()
        r.ultima = 2_000
        (d,) = _leer(_malla(r)).decisiones
        assert "segunda o última instancia" in d.bloqueo

    def test_acepta_y_levanta_mas_de_lo_glosado(self):
        r = Renglon(bloques={"FINANCIERA": Glosa(FA0603, 10_000, 5_000, 6_000, "X")})
        (d,) = _leer(_malla(r)).decisiones
        assert "pasa de lo glosado" in d.bloqueo

    def test_valores_negativos(self):
        r = Renglon(bloques={"FINANCIERA": Glosa(FA0603, 10_000, -1_000, 11_000, "X")})
        (d,) = _leer(_malla(r)).decisiones
        assert "negativos" in d.bloqueo

    def test_sin_conciliar_escrito_que_no_cuadra(self):
        r = Renglon(
            bloques={"FINANCIERA": Glosa(FA0603, 10_000, 0, 6_000, "X", sin_conciliar_escrito=0)}
        )
        (d,) = _leer(_malla(r)).decisiones
        assert d.sin_conciliar == 4_000
        assert "sin conciliar $0" in d.bloqueo

    def test_sin_conciliar_escrito_que_si_cuadra_no_avisa(self):
        r = Renglon(
            bloques={
                "FINANCIERA": Glosa(FA0603, 10_000, 0, 6_000, "X", sin_conciliar_escrito=4_000)
            }
        )
        (d,) = _leer(_malla(r)).decisiones
        assert d.bloqueo == ""

    def test_una_conciliacion_en_blanco_no_se_da_por_ratificada(self):
        r = Renglon(bloques={"FINANCIERA": Glosa(FA0603, 10_000, None, None, "")})
        (d,) = _leer(_malla(r)).decisiones
        assert "en blanco" in d.bloqueo

    def test_la_misma_glosa_en_dos_archivos(self):
        lec = _leer(_malla(_levanta_todo()), _malla(_levanta_todo()))
        assert len(lec.decisiones) == 2
        assert lec.decisiones[0].tambien_en == ["RAD 2 DE 2025.xlsx"]
        assert "también en «RAD 1 DE 2025.xlsx»" in lec.decisiones[1].avisos[0]

    def test_una_malla_sin_renglones(self):
        lec = _leer(_malla())
        assert lec.archivos_leidos == ["RAD 1 DE 2025.xlsx"]
        assert lec.decisiones == []
        assert "no trae renglones" in lec.avisos[0]["motivo"]

    def test_un_renglon_sin_glosa(self):
        lec = _leer(_malla(Renglon()))
        assert lec.decisiones == []
        assert "no trae valor glosado" in lec.avisos[0]["motivo"]


# ══ 4. Lo que se sube ═══════════════════════════════════════════════════
class TestLoQueSeSube:
    def test_zip_con_carpetas_pdf_y_temporales(self):
        contenido = _zip(
            {
                "RAD 1 DE 2025 ok/RAD 1 DE 2025_RTA.xlsx": _malla(_levanta_todo(900001)),
                "RAD 1 DE 2025 ok/RAD 1 DE 2025.pdf": b"%PDF-1.4 prueba",
                "RAD 2 DE 2025 OK/RAD 2 DE 2025_RTA.xlsx": _malla(_levanta_todo(900002)),
                "RAD 2 DE 2025 OK/~$RAD 2 DE 2025_RTA.xlsx": b"basura de Excel abierto",
                "__MACOSX/RAD 2 DE 2025 OK/._RAD 2 DE 2025_RTA.xlsx": b"basura de Mac",
            }
        )
        lec = mallas.leer_mallas([("MALLAS.zip", contenido)])
        assert lec.archivos_leidos == [
            "RAD 1 DE 2025 ok/RAD 1 DE 2025_RTA.xlsx",
            "RAD 2 DE 2025 OK/RAD 2 DE 2025_RTA.xlsx",
        ]
        assert [d.factura_clave for d in lec.decisiones] == ["900001", "900002"]
        assert lec.saltados == 1  # el PDF
        assert lec.no_mallas == []

    def test_zip_vacio(self):
        lec = mallas.leer_mallas([("VACIO.zip", _zip({}))])
        assert lec.archivos_leidos == []
        assert "no trae ningún Excel" in lec.no_mallas[0]["motivo"]

    def test_zip_danado(self):
        lec = mallas.leer_mallas([("MALO.zip", b"esto no es un zip")])
        assert "dañado" in lec.no_mallas[0]["motivo"]

    def test_zip_demasiado_grande(self, monkeypatch):
        monkeypatch.setattr(mallas, "MAX_BYTES_ZIP", 100)
        with pytest.raises(mallas.ArchivoMuyGrande):
            mallas.leer_mallas([("GRANDE.zip", _zip({"a.xlsx": _malla(_levanta_todo())}))])

    def test_zip_con_demasiadas_entradas(self, monkeypatch):
        monkeypatch.setattr(mallas, "MAX_ENTRADAS_ZIP", 2)
        contenido = _zip({f"{i}.pdf": b"x" for i in range(3)})
        with pytest.raises(mallas.ArchivoMuyGrande):
            mallas.leer_mallas([("MUCHOS.zip", contenido)])

    def test_zip_que_se_desinfla_de_mas(self, monkeypatch):
        monkeypatch.setattr(mallas, "MAX_DESCOMPRIMIDO_ZIP", 1_000)
        contenido = _zip({"a.xlsx": b"0" * 5_000})
        with pytest.raises(mallas.ArchivoMuyGrande):
            mallas.leer_mallas([("BOMBA.zip", contenido)])

    def test_un_archivo_que_no_es_malla(self):
        wb = openpyxl.Workbook()
        wb.active.append(["CARTERA DE PRUEBA"])
        wb.active.append(["FACTURA", "VALOR"])
        wb.active.append([900001, 1000])
        buf = io.BytesIO()
        wb.save(buf)
        lec = mallas.leer_mallas([("OTRA COSA.xlsx", buf.getvalue())])
        assert lec.archivos_leidos == []
        assert "C O N C I L I A C I O N" in lec.no_mallas[0]["motivo"]
        assert "Ninguno de los archivos" in mallas.mensaje_ninguna_malla(lec)

    def test_una_hoja_sin_encabezados(self):
        wb = openpyxl.Workbook()
        wb.active.append(["NADA QUE VER"])
        buf = io.BytesIO()
        wb.save(buf)
        lec = mallas.leer_mallas([("OTRA.xlsx", buf.getvalue())])
        assert "columna FACTURA" in lec.no_mallas[0]["motivo"]

    def test_un_excel_viejo(self):
        lec = mallas.leer_mallas([("RAD 9.xls", b"\xd0\xcf\x11\xe0" + b"\x00" * 100)])
        assert lec.archivos_leidos == []
        assert ".xlsx" in lec.no_mallas[0]["motivo"]

    def test_un_pdf_suelto(self):
        lec = mallas.leer_mallas([("RAD 9.pdf", b"%PDF-1.4")])
        assert "No es un Excel" in lec.no_mallas[0]["motivo"]

    def test_un_excel_danado(self):
        lec = mallas.leer_mallas([("RAD 9.xlsx", b"PK no es un libro")])
        assert "No se pudo abrir" in lec.no_mallas[0]["motivo"]


# ══ 5. En la mesa ═══════════════════════════════════════════════════════
@pytest.fixture
def db():
    eng = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    s = sessionmaker(bind=eng)()
    try:
        yield s
    finally:
        s.close()
        eng.dispose()


def _mesa(db, *renglones: tuple, razon_social: str = "SECRETARIA DE SALUD DE PRUEBA"):
    """Una mesa con renglones (factura, código, glosa[, aceptado en glosa
    inicial[, radicado]])."""
    lineas = []
    for i, r in enumerate(renglones, 1):
        factura, cod, glosa = r[:3]
        aceptado = r[3] if len(r) > 3 else 0.0
        radicado = r[4] if len(r) > 4 else ""
        lineas.append(
            LineaActa(
                fila_excel=0,
                item=str(i),
                radicado=radicado,
                factura=armador.factura_larga(factura),
                cod_glosa=cod,
                tipificacion=armador.TIPIFICACION_POR_FAMILIA.get(cod[:2], ""),
                tipo_glosa="ADMINISTRATIVA",
                descripcion="MOTIVO DE PRUEBA",
                valor_factura=1_000_000,
                glosa_inicial=glosa,
                pendiente=glosa - aceptado,
                valor_aceptado_tramite=aceptado,
            )
        )
    enc = armador.Encabezado(nit="800000001", razon_social=razon_social, numero_acta="9001")
    resultado = armador.Resultado(acta=Acta(nit=enc.nit, razon_social=razon_social, lineas=lineas))
    return mesa_svc.abrir_con(db, resultado, enc, usuario="prueba@hus")


def _aplicar(db, mesa, *mallas_: bytes, **kw):
    return mallas.aplicar_a_mesa(db, mesa.id, _leer(*mallas_, **kw), usuario="prueba@hus")


class TestEnLaMesa:
    def test_levanta_todo_con_la_frase_de_la_mesa(self, db):
        m = _mesa(db, (900001, "FA0603", 50_000))
        p = _aplicar(db, m, _malla(_levanta_todo()))
        assert p["aplicadas"] == 1 and p["total_revisar"] == 0
        (x,) = mesa_svc.lineas_de(db, m.id)
        assert (x.acepta_ips, x.levanta_entidad, x.ratificado) == (0, 50_000, 0)
        assert mesa_svc.texto_del_acta(x, mesa_svc.tipo_de_entidad(m)) == (
            mesa_svc.FRASE_EPS_LEVANTA
        )
        assert x.concepto_conciliacion == "SSS LEVANTA GLOSA, LA IPS ANEXA SOPORTE"
        assert p["totales_aplicado"] == {
            "acepta_ips": 0,
            "levanta_entidad": 50_000,
            "ratificado": 0,
        }
        assert p["totales_mesa"]["pendiente"] == 0

    def test_acepta_parcial_y_levanta_el_resto(self, db):
        m = _mesa(db, (900001, "FA0603", 50_000))
        r = Renglon(bloques={"FINANCIERA": Glosa(FA0603, 50_000, 10_000, 40_000, "mayor valor")})
        _aplicar(db, m, _malla(r))
        (x,) = mesa_svc.lineas_de(db, m.id)
        assert (x.acepta_ips, x.levanta_entidad, x.ratificado) == (10_000, 40_000, 0)
        assert mesa_svc.texto_del_acta(x) == (
            "EN CONCILIACION ESE HUS ACEPTA GLOSA PARCIAL POR EL VALOR DE $10.000 POR "
            "CONCEPTO DE, MAYOR VALOR. EPS LEVANTA LA DIFERENCIA POR EL VALOR DE $40.000."
        )

    def test_lo_sin_conciliar_queda_ratificado(self, db):
        m = _mesa(db, (900001, "SO0801", 50_000))
        r = Renglon(bloques={"FINANCIERA": Glosa(SO0801, 50_000, 0, 0, "SSS RATIFICA GLOSA")})
        p = _aplicar(db, m, _malla(r))
        (x,) = mesa_svc.lineas_de(db, m.id)
        assert x.ratificado == 50_000
        assert mesa_svc.texto_del_acta(x) == mesa_svc.FRASE_RATIFICA
        assert p["totales_aplicado"]["ratificado"] == 50_000

    def test_con_aseguradora_la_frase_lo_dice(self, db):
        m = _mesa(db, (900001, "FA0603", 50_000), razon_social="COMPAÑIA DE SEGUROS DE PRUEBA")
        _aplicar(db, m, _malla(_levanta_todo()))
        (x,) = mesa_svc.lineas_de(db, m.id)
        assert mesa_svc.texto_del_acta(x, mesa_svc.tipo_de_entidad(m)) == (
            mesa_svc.FRASE_ASEGURADORA_LEVANTA
        )

    def test_el_codigo_del_manual_anterior_cruza_con_el_de_la_hoja(self, db):
        """La hoja de trabajo real trae «SO0302» donde la malla dice «3 02 -
        … - SOPORTES»; y a veces «302», tal cual."""
        m = _mesa(db, (900001, "SO0302", 50_000), (900002, "302", 7_000))
        p = _aplicar(
            db,
            m,
            _malla(_levanta_todo(900001, general=VIEJO_302)),
            _malla(_levanta_todo(900002, 7_000, general=VIEJO_302)),
        )
        assert p["aplicadas"] == 2 and p["total_revisar"] == 0

    def test_el_codigo_viejo_no_cruza_con_otra_familia(self):
        assert mallas.codigos_compatibles("302", "SOPORTES", "SO0302")
        assert not mallas.codigos_compatibles("302", "SOPORTES", "TA0302")
        assert not mallas.codigos_compatibles("302", "", "SO0303")
        assert mallas.codigos_compatibles("", "", "FA0603")

    def test_sin_la_tipificacion_escrita_los_digitos_solos_no_bastan(self):
        """El «3» del manual anterior es SOPORTES, no TARIFAS: «302» y
        «TA0302» solo coinciden en los dígitos. Sin la tipificación escrita
        no se acepta la equivalencia, en ninguna de las dos direcciones."""
        assert not mallas.codigos_compatibles("302", "", "TA0302")
        assert not mallas.codigos_compatibles("302", "", "FA0302")
        assert not mallas.codigos_compatibles("TA0302", "", "302")
        assert not mallas.codigos_compatibles("SO0302", "", "302")
        # Con la tipificación del renglón de la mesa, la familia decide.
        assert mallas.codigos_compatibles("SO0302", "", "302", "SOPORTES")
        assert not mallas.codigos_compatibles("TA0302", "", "302", "SOPORTES")
        assert not mallas.codigos_compatibles("SO0302", "", "302", "◄ DEFINIR")

    def test_la_unica_glosa_de_ese_valor_cruza_aunque_el_codigo_sea_otro(self, db):
        """Caso real (SSS, 19-10-2026): 21 de 131 glosas traían el código del
        manual anterior con la clasificación de la Secretaría («6 08 - AYUDAS…»
        donde la hoja dice CL0801). Si la factura tiene UNA sola glosa de ese
        valor, es esa: el código solo escoge entre dos del mismo valor. El
        parte dice el código de la malla."""
        m = _mesa(db, (900001, "TA0302", 50_000))
        sin_tipificacion = "3 02 - Consultas  interconsultas y visitas médicas"
        p = _aplicar(db, m, _malla(_levanta_todo(general=sin_tipificacion)))
        assert (p["aplicadas"], p["total_revisar"]) == (1, 0)
        assert p["aplicadas_detalle"][0]["cod_glosa_malla"] == "302"
        (x,) = mesa_svc.lineas_de(db, m.id)
        assert x.levanta_entidad == 50_000

    def test_dos_glosas_del_mismo_valor_y_ninguna_con_el_codigo_no_se_adivina(self, db):
        m = _mesa(db, (900001, "TA0302", 50_000), (900001, "TA0801", 50_000))
        sin_tipificacion = "3 02 - Consultas  interconsultas y visitas médicas"
        p = _aplicar(db, m, _malla(_levanta_todo(general=sin_tipificacion)))
        assert (p["aplicadas"], p["total_revisar"]) == (0, 1)
        assert "ninguna con el código de la malla" in p["revisar"][0]["motivo"]
        assert not any(mesa_svc._decidido(x) for x in mesa_svc.lineas_de(db, m.id))

    def test_dos_glosas_de_las_mallas_por_el_unico_renglon_no_se_escribe_ninguna(self, db):
        m = _mesa(db, (900001, "TA0101", 50_000))
        dos = Renglon(
            bloques={
                "MEDICA": Glosa(CL0201, 50_000, 0, 50_000, "SSS LEVANTA GLOSA"),
                "FINANCIERA": Glosa(FA0603, 50_000, 0, 50_000, "SSS LEVANTA GLOSA"),
            }
        )
        p = _aplicar(db, m, _malla(dos))
        assert p["aplicadas"] == 0 and p["total_revisar"] == 2
        (x,) = mesa_svc.lineas_de(db, m.id)
        assert not mesa_svc._decidido(x)

    def test_no_pisa_lo_decidido_a_mano(self, db):
        m = _mesa(db, (900001, "FA0603", 50_000))
        (x,) = mesa_svc.lineas_de(db, m.id)
        mesa_svc.guardar_linea(db, m.id, x.id, {"acepta_ips": 5_000, "texto_conciliacion": "a"})
        p = _aplicar(db, m, _malla(_levanta_todo()))
        assert p["aplicadas"] == 0
        assert p["total_ya_decididos"] == 1
        dec = p["ya_decididos"][0]
        assert dec["en_la_mesa"]["acepta_ips"] == 5_000
        assert dec["en_la_malla"]["levanta_entidad"] == 50_000
        db.refresh(x)
        assert (x.acepta_ips, x.levanta_entidad) == (5_000, 0)

    def test_si_ya_estaba_igual_no_se_vuelve_a_escribir(self, db):
        m = _mesa(db, (900001, "FA0603", 50_000))
        _aplicar(db, m, _malla(_levanta_todo()))
        p = _aplicar(db, m, _malla(_levanta_todo()))
        assert (p["aplicadas"], p["ya_igual"], p["total_ya_decididos"]) == (0, 1, 0)

    def test_empate_sin_codigo_no_se_adivina(self, db):
        m = _mesa(db, (900001, "TA0101", 45_000), (900001, "TA0801", 45_000))
        sin_codigo = _levanta_todo(valor=45_000, general="SE GLOSA SIN CODIGO")
        p = _aplicar(db, m, _malla(sin_codigo))
        assert p["aplicadas"] == 0 and p["total_revisar"] == 1
        assert "No se adivina" in p["revisar"][0]["motivo"]
        assert p["total_sin_malla"] == 0  # los dos están en «revisar»
        assert not any(mesa_svc._decidido(x) for x in mesa_svc.lineas_de(db, m.id))

    def test_el_codigo_resuelve_el_empate(self, db):
        m = _mesa(db, (900001, "TA0101", 45_000), (900001, "FA0603", 45_000))
        p = _aplicar(db, m, _malla(_levanta_todo(valor=45_000)))
        assert p["aplicadas"] == 1
        a, b = mesa_svc.lineas_de(db, m.id)
        assert (a.levanta_entidad, b.levanta_entidad) == (0, 45_000)

    def test_otro_codigo_con_el_mismo_valor_cruza_si_es_el_unico_renglon(self, db):
        m = _mesa(db, (900001, "TA0101", 50_000))
        p = _aplicar(db, m, _malla(_levanta_todo()))
        assert p["aplicadas"] == 1
        assert p["aplicadas_detalle"][0]["cod_glosa_malla"] == "FA0603"

    def test_descuadre_con_lo_aceptado_en_la_glosa_inicial(self, db):
        m = _mesa(db, (900001, "FA0603", 50_000, 10_000))
        p = _aplicar(db, m, _malla(_levanta_todo()))
        assert p["aplicadas"] == 0
        rev = p["revisar"][0]
        assert rev["por_conciliar"] == 40_000
        assert rev["aceptado_en_glosa_inicial"] == 10_000
        assert "$40.000" in rev["motivo"] and "$50.000" in rev["motivo"]
        (x,) = mesa_svc.lineas_de(db, m.id)
        assert not mesa_svc._decidido(x)

    def test_lo_que_tiene_aviso_no_se_escribe(self, db):
        m = _mesa(db, (900001, "FA0603", 50_000))
        r = _levanta_todo()
        r.segunda = (0, 50_000, 0)
        p = _aplicar(db, m, _malla(r))
        assert p["aplicadas"] == 0
        assert "segunda o última instancia" in p["revisar"][0]["motivo"]

    def test_la_misma_glosa_en_dos_archivos_con_las_mismas_cifras(self, db):
        m = _mesa(db, (900001, "FA0603", 50_000))
        p = _aplicar(db, m, _malla(_levanta_todo()), _malla(_levanta_todo()))
        assert (p["aplicadas"], p["total_repetidas"], p["total_revisar"]) == (1, 1, 0)

    def test_la_misma_glosa_en_dos_archivos_con_cifras_distintas(self, db):
        m = _mesa(db, (900001, "FA0603", 50_000))
        otra = Renglon(bloques={"FINANCIERA": Glosa(FA0603, 50_000, 50_000, 0, "SE ACEPTA")})
        p = _aplicar(db, m, _malla(_levanta_todo()), _malla(otra))
        assert (p["aplicadas"], p["total_revisar"]) == (0, 2)

    def test_mesa_cerrada_no_se_toca(self, db):
        m = _mesa(db, (900001, "FA0603", 50_000))
        m.estado = MESA_CERRADA
        db.commit()
        p = _aplicar(db, m, _malla(_levanta_todo()))
        assert p["estado"] == "cerrada"
        (x,) = mesa_svc.lineas_de(db, m.id)
        assert not mesa_svc._decidido(x) and not x.radicado

    def test_llena_el_radicado_vacio_y_no_pisa_el_que_tiene(self, db):
        m = _mesa(db, (900001, "FA0603", 50_000), (900002, "FA0603", 7_000, 0, "RAD-HOJA"))
        p = _aplicar(
            db,
            m,
            _malla(_levanta_todo(900001)),
            _malla(_levanta_todo(900002, 7_000), radicado=20259999000009),
        )
        a, b = mesa_svc.lineas_de(db, m.id)
        assert a.radicado == "20259999000001"
        assert b.radicado == "RAD-HOJA"
        assert p["radicados_llenados"] == 1

    def test_lo_que_no_cruza_se_dice(self, db):
        m = _mesa(db, (900001, "FA0603", 50_000), (900003, "SO0801", 9_000))
        p = _aplicar(
            db,
            m,
            _malla(_levanta_todo(900001, 49_000)),
            _malla(_levanta_todo(900004)),
        )
        motivos = sorted(x["motivo"] for x in p["sin_renglon"])
        assert motivos == [
            "La factura está en la mesa, pero ninguna de sus glosas vale $49.000. En la mesa: "
            "ítem 1 FA0603 $50.000.",
            "La factura no está en la mesa.",
        ]
        # La 900001 SÍ viene en una malla (con otro valor): no es «sin malla».
        assert [x["factura"] for x in p["sin_malla"]] == ["HUS0000900003"]

    def test_la_malla_que_junta_dos_glosas_levantadas_del_todo_llena_las_dos(self, db):
        """Caso real (SSS, 19-10-2026): en 11 facturas la malla trae UNA glosa
        que es la suma exacta de 2 o 3 renglones de la mesa, y la Secretaría
        la levanta al 100 %. No hay nada que repartir: cada renglón queda
        levantado completo, y el parte muestra la suma."""
        m = _mesa(db, (900001, "TA0101", 45_900), (900001, "TA0801", 67_800))
        p = _aplicar(db, m, _malla(_levanta_todo(valor=113_700, general="TA08 01 - TARIFAS")))
        assert (p["aplicadas"], p["total_sin_renglon"], p["total_sin_malla"]) == (2, 0, 0)
        assert p["aplicadas_detalle"][0]["junta"] == (
            "ítem 1 TA0101 $45.900 + ítem 2 TA0801 $67.800 = $113.700"
        )
        a, b = mesa_svc.lineas_de(db, m.id)
        assert (a.levanta_entidad, b.levanta_entidad) == (45_900, 67_800)
        assert mesa_svc.texto_del_acta(a) == mesa_svc.FRASE_EPS_LEVANTA
        assert a.radicado == b.radicado == "20259999000001"

    def test_la_malla_que_junta_y_todo_es_sin_conciliar_ratifica_los_dos(self, db):
        m = _mesa(db, (900001, "TA0101", 45_900), (900001, "TA0801", 67_800))
        r = Renglon(bloques={"FINANCIERA": Glosa(FA0603, 113_700, 0, 0, "SSS RATIFICA GLOSA")})
        p = _aplicar(db, m, _malla(r))
        assert p["aplicadas"] == 2
        a, b = mesa_svc.lineas_de(db, m.id)
        assert (a.ratificado, b.ratificado) == (45_900, 67_800)

    def test_la_malla_que_junta_y_parte_la_plata_no_se_reparte(self, db):
        """Si la malla junta glosas y además parte la plata (acepta una parte,
        levanta el resto), repartirla entre los renglones es decidir plata:
        lo hace una persona."""
        m = _mesa(db, (900001, "TA0101", 45_900), (900001, "TA0801", 67_800))
        r = Renglon(bloques={"FINANCIERA": Glosa(FA0603, 113_700, 10_000, 103_700, "MAYOR VALOR")})
        p = _aplicar(db, m, _malla(r))
        assert (p["aplicadas"], p["total_sin_renglon"], p["total_sin_malla"]) == (0, 1, 0)
        motivo = p["sin_renglon"][0]["motivo"]
        assert "ítem 1 TA0101 $45.900 + ítem 2 TA0801 $67.800 = $113.700" in motivo
        assert "lo decide una persona" in motivo
        assert not any(mesa_svc._decidido(x) for x in mesa_svc.lineas_de(db, m.id))

    def test_la_malla_que_junta_no_pisa_un_renglon_decidido(self, db):
        m = _mesa(db, (900001, "TA0101", 45_900), (900001, "TA0801", 67_800))
        primero = mesa_svc.lineas_de(db, m.id)[0]
        mesa_svc.guardar_linea(db, m.id, primero.id, {"acepta_ips": 45_900})
        p = _aplicar(db, m, _malla(_levanta_todo(valor=113_700)))
        assert p["aplicadas"] == 0
        assert "ya tiene algo decidido" in p["sin_renglon"][0]["motivo"]
        a, b = mesa_svc.lineas_de(db, m.id)
        assert (a.acepta_ips, a.levanta_entidad, b.levanta_entidad) == (45_900, 0, 0)

    def test_la_malla_que_junta_con_aceptado_en_glosa_inicial_no_se_llena(self, db):
        m = _mesa(db, (900001, "TA0101", 45_900, 5_000), (900001, "TA0801", 67_800))
        p = _aplicar(db, m, _malla(_levanta_todo(valor=113_700)))
        assert p["aplicadas"] == 0
        assert "aceptado en la glosa inicial" in p["sin_renglon"][0]["motivo"]


# ══ 6. Lo que encontró la revisión del 19-10-2026 ═══════════════════════
class TestNoSeAdivina:
    """Una glosa sin código no se ubica por descarte, y el resultado no
    depende del orden en que se suben los archivos."""

    def test_vacio_con_vacio_no_es_una_coincidencia(self, db):
        m = _mesa(db, (900001, "FA0603", 50_000), (900001, "", 50_000))
        sin_codigo = _levanta_todo(general="SE GLOSA EL TOTAL DE LA FACTURA")
        p = _aplicar(db, m, _malla(sin_codigo))
        assert (p["aplicadas"], p["total_revisar"]) == (0, 1)
        assert "no trae código" in p["revisar"][0]["motivo"]
        assert not any(mesa_svc._decidido(x) for x in mesa_svc.lineas_de(db, m.id))

    def _orden(self, db, *mallas_: bytes) -> tuple:
        m = _mesa(db, (900001, "FA0603", 50_000), (900001, "TA0801", 50_000))
        p = _aplicar(db, m, *mallas_, nombres=[f"RAD {i}.xlsx" for i in range(len(mallas_))])
        lineas = [
            (x.cod_glosa, x.acepta_ips, x.levanta_entidad, x.ratificado)
            for x in mesa_svc.lineas_de(db, m.id)
        ]
        return p["aplicadas"], p["total_revisar"], lineas

    def test_el_orden_de_los_archivos_no_cambia_el_resultado(self, db):
        """Antes: en el orden [A, B] la glosa médica SIN código de B caía por
        descarte en el renglón TA0801 («ESE HUS ACEPTA GLOSA TOTAL»), una
        glosa de tarifas que la malla nunca nombró; en el orden [B, A] iba a
        revisar."""
        a = _malla(_levanta_todo())  # FA0603, levanta $50.000
        b = _malla(
            Renglon(bloques={"MEDICA": Glosa("SIN CODIGO", 50_000, 50_000, 0, "IPS ACEPTA")})
        )
        uno, otro = self._orden(db, a, b), self._orden(db, b, a)
        assert uno == otro
        assert uno[:2] == (1, 1)
        assert uno[2] == [("FA0603", 0, 50_000, 0), ("TA0801", 0, 0, 0)]

    def test_un_renglon_que_les_sirve_a_dos_glosas_no_es_de_ninguna(self, db):
        m = _mesa(db, (900001, "FA0603", 50_000))
        con_codigo = _malla(_levanta_todo())
        sin_codigo = _malla(_levanta_todo(general="SE GLOSA EL TOTAL"))
        for orden in ((con_codigo, sin_codigo), (sin_codigo, con_codigo)):
            p = _aplicar(db, m, *orden)
            assert (p["aplicadas"], p["total_revisar"]) == (0, 2)
            assert "les sirve a 2 glosas" in p["revisar"][0]["motivo"]
        (x,) = mesa_svc.lineas_de(db, m.id)
        assert not mesa_svc._decidido(x)


class TestLasRepetidasConAviso:
    def test_una_copia_con_segunda_instancia_no_deja_escribir_ninguna(self, db):
        m = _mesa(db, (900001, "FA0603", 50_000))
        con_ultima = _levanta_todo()
        con_ultima.ultima = 50_000
        p = _aplicar(db, m, _malla(_levanta_todo()), _malla(con_ultima))
        assert (p["aplicadas"], p["total_repetidas"], p["total_revisar"]) == (0, 0, 2)
        assert all("segunda o última instancia" in x["motivo"] for x in p["revisar"])
        assert all("CS: $50.000" in x["motivo"] for x in p["revisar"])
        (x,) = mesa_svc.lineas_de(db, m.id)
        assert not mesa_svc._decidido(x)

    def test_la_repetida_dice_de_cual_archivo_se_tomo(self, db):
        m = _mesa(db, (900001, "FA0603", 50_000))
        p = _aplicar(db, m, _malla(_levanta_todo()), _malla(_levanta_todo()))
        assert "se tomó la de «RAD 1 DE 2025.xlsx» (fila 12)" in p["repetidas"][0]["motivo"]


class TestLaObservacionContraLosValores:
    @pytest.mark.parametrize(
        "observacion,acepta,levanta,aviso",
        [
            ("SSS LEVANTA GLOSA, LA IPS ANEXA SOPORTE", 0, 0, "toda la glosa quedaría"),
            ("IPS ACEPTA GLOSA POR INSUMO NO FACTURABLE", 0, 0, "toda la glosa quedaría"),
            ("SSS LEVANTA GLOSA", 20_000, 0, "lo aceptado por la SSS está en $0"),
            ("IPS ACEPTA GLOSA PARCIAL", 0, 20_000, "lo aceptado por la IPS está en $0"),
        ],
    )
    def test_dice_levanta_o_acepta_y_el_valor_esta_en_cero(
        self, observacion, acepta, levanta, aviso
    ):
        r = Renglon(bloques={"FINANCIERA": Glosa(FA0603, 50_000, acepta, levanta, observacion)})
        (d,) = _leer(_malla(r)).decisiones
        assert aviso in d.bloqueo

    @pytest.mark.parametrize(
        "observacion",
        [
            "SSS RATIFICA GLOSA",
            "SSS NO LEVANTA GLOSA, NO ANEXA SOPORTE",
            "IPS NO ACEPTA GLOSA",
            "SE RATIFICA, PACIENTE EN ESPERA DE ACEPTACION",
        ],
    )
    def test_lo_que_dice_ratifica_no_avisa(self, observacion):
        r = Renglon(bloques={"FINANCIERA": Glosa(FA0603, 50_000, 0, 0, observacion)})
        (d,) = _leer(_malla(r)).decisiones
        assert d.bloqueo == ""

    def test_en_la_mesa_no_se_escribe_ratificado(self, db):
        m = _mesa(db, (900001, "FA0603", 50_000))
        r = Renglon(bloques={"FINANCIERA": Glosa(FA0603, 50_000, 0, 0, "SSS LEVANTA GLOSA")})
        p = _aplicar(db, m, _malla(r))
        assert (p["aplicadas"], p["total_revisar"]) == (0, 1)
        (x,) = mesa_svc.lineas_de(db, m.id)
        assert not mesa_svc._decidido(x)

    def test_la_observacion_que_empieza_por_en_conciliacion_entra_como_concepto(self, db):
        """Si entrara tal cual, la mesa la tomaría como texto escrito a mano y
        el acta diría lo de la entidad, sin los $10.000 que acepta el HUS."""
        m = _mesa(db, (900001, "FA0603", 50_000))
        obs = "EN CONCILIACION SSS LEVANTA GLOSA, LA IPS ANEXA SOPORTE"
        r = Renglon(bloques={"FINANCIERA": Glosa(FA0603, 50_000, 10_000, 40_000, obs)})
        p = _aplicar(db, m, _malla(r))
        assert p["aplicadas"] == 1
        (x,) = mesa_svc.lineas_de(db, m.id)
        assert mesa_svc.texto_del_acta(x) == (
            "EN CONCILIACION ESE HUS ACEPTA GLOSA PARCIAL POR EL VALOR DE $10.000 POR "
            "CONCEPTO DE, SSS LEVANTA GLOSA, LA IPS ANEXA SOPORTE. EPS LEVANTA LA "
            "DIFERENCIA POR EL VALOR DE $40.000."
        )

    @pytest.mark.parametrize(
        "obs,concepto",
        [
            ("EN CONCILIACION SSS LEVANTA", "SSS LEVANTA"),
            ("En conciliación, la IPS acepta", "la IPS acepta"),
            ("SSS LEVANTA", "SSS LEVANTA"),
            # Caso real de la Secretaría (MC-18): la frase ya dice «ESE HUS ACEPTA
            # GLOSA … POR CONCEPTO DE,»; no se repite.
            ("IPS ACEPTA GLOSA POR INSUMO NO FACTURABLE", "INSUMO NO FACTURABLE"),
            ("EN CONCILIACION IPS ACEPTA LA GLOSA, MAYOR VALOR", "MAYOR VALOR"),
            ("IPS ACEPTA GLOSA", "IPS ACEPTA GLOSA"),
        ],
    )
    def test_concepto_de_la_observacion(self, obs, concepto):
        assert mallas.concepto_de_la_observacion(obs) == concepto


class TestLoQueNoSeLeiaYSeCallaba:
    def test_un_libro_con_dos_hojas_de_malla_se_lee_entero(self):
        def segunda_hoja(ws):
            otra = openpyxl.load_workbook(io.BytesIO(_malla(_levanta_todo(900002, 7_000))))
            destino = ws.parent.create_sheet("Hoja2")
            for fila in otra["Hoja1"].iter_rows():
                for c in fila:
                    destino.cell(c.row, c.column, c.value)
            for rango in otra["Hoja1"].merged_cells.ranges:
                destino.merge_cells(str(rango))

        lec = _leer(_retocar(_malla(_levanta_todo()), segunda_hoja), nombres=["DOS HOJAS.xlsx"])
        assert lec.archivos_leidos == ["DOS HOJAS.xlsx (hoja Hoja1)", "DOS HOJAS.xlsx (hoja Hoja2)"]
        assert [(d.factura_clave, d.valor_glosado) for d in lec.decisiones] == [
            ("900001", 50_000),
            ("900002", 7_000),
        ]

    def _dos_filas(self) -> bytes:
        return _malla(
            _levanta_todo(),
            Renglon(
                factura=None,
                prefijo=None,
                bloques={"MEDICA": Glosa(CL0201, 30_000, 0, 30_000, "SSS LEVANTA")},
            ),
        )

    def test_la_factura_combinada_con_la_fila_de_arriba(self):
        def combinar(ws):
            ws.merge_cells("O12:O13")
            ws.merge_cells("N12:N13")

        lec = _leer(_retocar(self._dos_filas(), combinar))
        assert [(d.fila, d.bloque, d.factura) for d in lec.decisiones] == [
            (12, "FINANCIERA", "HUS0000900001"),
            (13, "MEDICA", "HUS0000900001"),
        ]
        assert lec.avisos == []

    def test_una_fila_con_glosa_y_sin_factura_se_dice(self):
        lec = _leer(self._dos_filas())
        assert [d.fila for d in lec.decisiones] == [12]
        (aviso,) = lec.avisos
        assert aviso["fila"] == 13
        assert "trae glosa ($30.000) pero no trae número de factura" in aviso["motivo"]

    def test_lo_que_la_ips_acepto_al_responder_la_glosa_no_se_vuelve_ratificado(self, db):
        r = Renglon(bloques={"FINANCIERA": Glosa(FA0603, 50_000, 0, 40_000, "SSS LEVANTA")})
        r.respuesta_acepta, r.respuesta_no_acepta = 10_000, 40_000
        contenido = _malla(r)
        ws = openpyxl.load_workbook(io.BytesIO(contenido), data_only=True)["Hoja1"]
        letras = mallas.ubicar_columnas(ws).letras()
        assert (letras["respuesta_acepta_ips"], letras["respuesta_no_acepta_ips"]) == ("BQ", "BR")
        (d,) = _leer(contenido).decisiones
        assert d.aceptado_en_respuesta == 10_000
        # La hoja no trae nada aceptado en la glosa inicial: no se escribe.
        m = _mesa(db, (900001, "FA0603", 50_000))
        p = _aplicar(db, m, contenido)
        assert (p["aplicadas"], p["total_revisar"]) == (0, 1)
        assert "aceptó $10.000 al responder la glosa" in p["revisar"][0]["motivo"]
        (x,) = mesa_svc.lineas_de(db, m.id)
        assert not mesa_svc._decidido(x)

    def test_el_radicado_es_la_casilla_de_al_lado_y_nada_mas(self):
        def rotulo_mas_alla(ws):
            ws["D5"], ws["E5"] = "FECHA RADICACION:", "2025-03-01"

        lec = _leer(_retocar(_malla(_levanta_todo(), radicado=None), rotulo_mas_alla))
        (d,) = lec.decisiones
        assert d.radicado == ""
        assert any("no trae el radicado" in a["motivo"] and "B5" in a["motivo"] for a in lec.avisos)

    def test_un_subtotal_ilegible_da_un_solo_aviso(self):
        lec = _leer(_retocar(_malla(_levanta_todo()), lambda ws: ws.__setitem__("BJ12", "84,100")))
        assert lec.decisiones == []
        (aviso,) = lec.avisos
        assert "No se pudo leer el valor glosado de FINANCIERA" in aviso["motivo"]

    def test_un_texto_en_la_ultima_instancia_no_se_toma_como_cero(self):
        r = _levanta_todo()
        r.ultima = "VER ACTA 2DA INSTANCIA $ 50.000 X"
        (d,) = _leer(_malla(r)).decisiones
        assert "No se pudo leer la casilla de segunda o última instancia CS12" in d.bloqueo


class TestElRadicadoSoloDondeSeEscribio:
    def test_no_se_llena_en_lo_decidido_a_mano_ni_en_lo_que_va_a_revisar(self, db):
        m = _mesa(db, (900001, "FA0603", 50_000), (900002, "FA0603", 7_000))
        uno, _ = mesa_svc.lineas_de(db, m.id)
        mesa_svc.guardar_linea(db, m.id, uno.id, {"acepta_ips": 5_000, "texto_conciliacion": "a"})
        con_segunda = _levanta_todo(900002, 7_000)
        con_segunda.segunda = (0, 7_000, 0)
        p = _aplicar(db, m, _malla(_levanta_todo()), _malla(con_segunda, radicado="20259999000002"))
        assert (p["aplicadas"], p["total_ya_decididos"], p["total_revisar"]) == (0, 1, 1)
        assert p["radicados_llenados"] == 0
        assert [x.radicado or "" for x in mesa_svc.lineas_de(db, m.id)] == ["", ""]


class TestElTopeEsDeTodoElEnvio:
    def test_varios_zip_que_pasan_cada_uno_no_suman_sin_tope(self, monkeypatch):
        # El tope se mide con los mismos bytes que van en el zip. openpyxl le
        # graba al libro la hora en que se arma, y el mismo libro armado dos
        # veces puede medir hasta 4 bytes más o menos (7.189 a 7.193 el
        # 10-11-2026): tres de ellos pasaban el margen de 10 y la prueba fallaba
        # de vez en cuando, en la batería completa.
        libro = _malla(_levanta_todo())
        un_zip = _zip({"a.xlsx": libro})
        desinflado = len(libro)
        monkeypatch.setattr(mallas, "MAX_TOTAL_ENVIO", desinflado * 3 + 10)
        assert len(mallas.leer_mallas([(f"{i}.zip", un_zip) for i in range(3)]).decisiones) == 3
        with pytest.raises(mallas.ArchivoMuyGrande, match="de una vez"):
            mallas.leer_mallas([(f"{i}.zip", un_zip) for i in range(4)])

    def test_los_excel_sueltos_tambien_cuentan(self, monkeypatch):
        libro = _malla(_levanta_todo())
        monkeypatch.setattr(mallas, "MAX_TOTAL_ENVIO", len(libro) + 10)
        with pytest.raises(mallas.ArchivoMuyGrande):
            mallas.leer_mallas([("a.xlsx", libro), ("b.xlsx", libro)])


# ══ 7. Las mallas de 2022 a 2024 (lote de 194 facturas, 20-10-2026) ══════
class TestLoAceptadoAlResponderVaDentroDeLaMalla:
    """Esas mallas reparten TODA la glosa: lo que la IPS aceptó al responderla
    (BQ) va dentro de su «VALOR ACEPTADO IPS». A la mesa entra solo lo que
    falta, así que se descuenta lo aceptado en la glosa inicial de la hoja."""

    def test_se_descuenta_lo_aceptado_en_la_glosa_inicial(self, db):
        # Caso real: glosa $27.500, ya aceptado $21.900; la malla dice IPS
        # $21.900 y SSS $5.600.
        m = _mesa(db, (900001, "FA0603", 27_500, 21_900))
        r = Renglon(bloques={"FINANCIERA": Glosa(FA0603, 27_500, 21_900, 5_600, "SSS LEVANTA")})
        r.respuesta_acepta = 21_900
        p = _aplicar(db, m, _malla(r))
        assert (p["aplicadas"], p["total_revisar"], p["total_respuesta_distinta"]) == (1, 0, 0)
        (x,) = mesa_svc.lineas_de(db, m.id)
        assert (x.acepta_ips, x.levanta_entidad, x.ratificado) == (0, 5_600, 0)
        assert mesa_svc.texto_del_acta(x) == mesa_svc.FRASE_EPS_LEVANTA

    def test_acepta_mas_de_lo_ya_aceptado_queda_como_aceptado_en_la_mesa(self, db):
        m = _mesa(db, (900001, "FA0603", 4_072_400, 104_400))
        r = Renglon(
            bloques={
                "FINANCIERA": Glosa(FA0603, 4_072_400, 383_160, 1_587_440, "IPS ACEPTA GLOSA X")
            }
        )
        r.respuesta_acepta = 104_400
        p = _aplicar(db, m, _malla(r))
        assert p["aplicadas"] == 1
        (x,) = mesa_svc.lineas_de(db, m.id)
        assert (x.acepta_ips, x.levanta_entidad, x.ratificado) == (278_760, 1_587_440, 2_101_800)
        assert x.pendiente == 0

    def test_lo_aceptado_completo_en_la_glosa_inicial_no_se_escribe(self, db):
        m = _mesa(db, (900001, "FA0603", 104_400, 104_400))
        r = Renglon(bloques={"FINANCIERA": Glosa(FA0603, 104_400, 104_400, 0, "IPS ACEPTA GLOSA")})
        r.respuesta_acepta = 104_400
        p = _aplicar(db, m, _malla(r))
        assert (p["aplicadas"], p["ya_aceptadas_en_glosa_inicial"], p["total_revisar"]) == (0, 1, 0)
        (x,) = mesa_svc.lineas_de(db, m.id)
        assert not mesa_svc._decidido(x)
        assert x.radicado == "20259999000001"

    def test_si_la_malla_acepta_menos_de_lo_ya_aceptado_va_a_revisar(self, db):
        m = _mesa(db, (900001, "FA0603", 50_000, 20_000))
        r = Renglon(bloques={"FINANCIERA": Glosa(FA0603, 50_000, 10_000, 40_000, "SSS LEVANTA")})
        r.respuesta_acepta = 20_000
        p = _aplicar(db, m, _malla(r))
        assert (p["aplicadas"], p["total_revisar"]) == (0, 1)
        (x,) = mesa_svc.lineas_de(db, m.id)
        assert not mesa_svc._decidido(x)

    def test_si_la_malla_y_la_hoja_dicen_distinto_lo_aceptado_se_avisa(self, db):
        """Caso real HUS…290350: la malla dice que la IPS aceptó $639.500 al
        responder y la hoja trae $1.639.500. En la mesa vale lo de la hoja (la
        suma cierra con ella) y el parte lo dice."""
        m = _mesa(db, (900001, "FA0603", 4_076_400, 1_609_500), (900001, "SO0801", 174_139, 30_000))
        r = Renglon(
            bloques={
                "FINANCIERA": Glosa(FA0603, 4_076_400, 2_727_900, 1_348_500, "IPS ACEPTA GLOSA X"),
                "BASE DE DATOS": Glosa(SO0801, 174_139, 174_139, 0, "IPS ACEPTA GLOSA Y"),
            }
        )
        r.respuesta_acepta = 639_500
        p = _aplicar(db, m, _malla(r))
        assert p["aplicadas"] == 2
        (aviso,) = p["respuesta_distinta"]
        assert (aviso["en_la_malla"], aviso["en_la_hoja"]) == (639_500, 1_639_500)
        a, b = mesa_svc.lineas_de(db, m.id)
        assert (a.acepta_ips, a.levanta_entidad) == (1_118_400, 1_348_500)
        assert (b.acepta_ips, b.levanta_entidad) == (144_139, 0)


class TestElRadicadoDentroDelRotulo:
    @pytest.mark.parametrize(
        "rotulo,radicado",
        [
            ("Radicado: 20240000000646     Lote: OG000020001", "20240000000646"),
            ("Radicado: 2022P000000091     Lote: OG000022172", "2022P000000091"),
            ("Radicado: 2023P000000636 PART2     Lote: OG000020165", "2023P000000636 PART2"),
        ],
    )
    def test_se_lee_de_la_misma_casilla_del_rotulo(self, rotulo, radicado):
        def en_el_rotulo(ws):
            ws["A5"], ws["B5"] = rotulo, None

        lec = _leer(_retocar(_malla(_levanta_todo(), radicado=None), en_el_rotulo))
        (d,) = lec.decisiones
        assert d.radicado == radicado
        assert not any("no trae el radicado" in a["motivo"] for a in lec.avisos)


class TestElVeredictoEsLaPrimeraFrase:
    """La observación trae después la historia de las respuestas; el
    veredicto de la entidad es lo que va antes de la primera coma o punto."""

    def test_la_historia_no_confunde_el_veredicto(self):
        obs = (
            "SSS RATIFICA GLOSA TOTAL $50.000. USUARIO CON REGISTRO EN SISBEN. "
            "116 ESE HUS NO ACEPTA GLOSA // 2DA RESPUESTA EN CONCILIACION ESE HUS ACEPTA "
            "GLOSA POR $10.000"
        )
        r = Renglon(bloques={"FINANCIERA": Glosa(FA0603, 50_000, 0, 0, obs)})
        (d,) = _leer(_malla(r)).decisiones
        assert d.bloqueo == ""
        assert d.sin_conciliar == 50_000

    def test_el_valor_de_un_item_en_la_frase_no_frena(self):
        """«IPS ACEPTA GLOSA $58500 1 INTERCONSULTA…» en un bloque que acepta
        $328.500: el valor es de un ítem; las casillas mandan."""
        obs = "IPS ACEPTA GLOSA $58500 1 INTERCONSULTA POR CARDIOLOGIA"
        r = Renglon(bloques={"FINANCIERA": Glosa(FA0603, 909_000, 328_500, 580_500, obs)})
        (d,) = _leer(_malla(r)).decisiones
        assert d.bloqueo == ""

    def test_ratifica_sin_nada_sin_conciliar_va_a_revisar(self):
        r = Renglon(bloques={"FINANCIERA": Glosa(FA0603, 50_000, 0, 50_000, "SSS RATIFICA GLOSA")})
        (d,) = _leer(_malla(r)).decisiones
        assert "no queda nada sin conciliar" in d.bloqueo


class TestElConceptoSinLaHistoria:
    def test_los_tramos_de_la_ips_son_el_concepto(self):
        obs = (
            "IPS ACEPTA GLOSA PARCIAL $621000 POR MVC EN PIPERACILINA. SE RECONOCE SEGUN "
            "TARIFAS. GLOSA $1.552.500, SSS LEVANTA LA DIFERENCIA $931500.// IPS ACEPTA GLOSA "
            "$418.000 LAS TRASFUSIONES NO FACTURABLES. RESPUESTA MEDICA: SE RATIFICA"
        )
        assert mallas.concepto_de_la_observacion(obs) == (
            "$621000 POR MVC EN PIPERACILINA; $418.000 LAS TRASFUSIONES NO FACTURABLES"
        )

    def test_una_observacion_larga_sin_tramo_de_la_ips_no_se_vuelve_concepto(self, db):
        obs = "SSS RATIFICA GLOSA $1.045.600 ELEMENTOS DE PROTECCION. RESPUESTA MEDICA: " + (
            "SE RATIFICA GLOSA POR INSUMOS " * 10
        )
        assert mallas.concepto_de_la_observacion(obs) == ""
        m = _mesa(db, (900001, "FA0603", 50_000))
        r = Renglon(bloques={"FINANCIERA": Glosa(FA0603, 50_000, 10_000, 20_000, obs)})
        _aplicar(db, m, _malla(r))
        (x,) = mesa_svc.lineas_de(db, m.id)
        assert mesa_svc.estado_del_texto(x)["falta_concepto"]
        assert "POR CONCEPTO DE" not in mesa_svc.texto_del_acta(x)
