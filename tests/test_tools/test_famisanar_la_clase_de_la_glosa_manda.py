"""FAMISANAR: la glosa sin código se completa con un servicio de su clase.

CASO REAL (lote FAMISANAR_19_NOV, revisado el 23-11-2026). Yesid: «subi otro
de famisanar y me salio mal». En la HUS0000583140, tres glosas sin código de
servicio traían el mismo texto, «SE GLOSA ESTANCIA HOSPITALARIA NO PERTIENENTE
… POR INOPORTUNIDAD EN VALORACION POR PSIQUIATRIA…»:
- CL0101 por $1.315.200;
- CL0201 por $85.500;
- SO0201 por $85.500.

El botón las completó las tres en la VALORACION POR PSICOLOGO de $35.500,
porque compartían la palabra «VALORACION». El verificador dio ROJO
($1.486.200 en un servicio de $35.500). Eran 3 días de la INTERNACION
($438.400 por día) y la CONSULTA DE URGENCIAS ($85.500).

QUÉ CUIDA ESTA PRUEBA. El código de glosa dice la clase del servicio (Manual
Único: 01 estancia, 02 consulta, 06 dispositivo, 07 medicamento). Si la
factura tiene renglones de esa clase, se escoge entre ellos, y en la clase
pesa tanto que valga lo mismo como que el texto nombre el renglón.
"""

from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import pytest

_TOOLS = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS))

import _cruce_dgh as cd  # noqa: E402
import organizar_objeciones_famisanar as org  # noqa: E402

openpyxl = pytest.importorskip("openpyxl")

FAC = "HUS0000900001"
TEXTO = (
    "AUD EXTRA - SE GLOSA ESTANCIA HOSPITALARIA NO PERTIENENTE DEL 23, 24 Y 25 DE OCTUBRE "
    "POR INOPORTUNIDAD EN VALORACION POR PSIQUIATRIA PARA DEFINIR CONDUCTA Y EGRESO , "
    "ESTANCIA NO JUSTIFICADA, SE GLOSAB TAMBIEN CUIDADOS DIARIOS ESPECIALIZADOS"
)
_LINEAS = [
    ("129A02H", "INTERNACION ADULTOS COMPLEJIDAD ALTA HABITACION MULTIPLE", 5, 2192000),
    ("890208S1", "VALORACION POR PSICOLOGO", 1, 35500),
    ("890750S1", "CONSULTA DE URGENCIAS", 1, 85500),
    ("890484S1", "INTERCONSULTA MEDICA ESPECIALIZADA AMBULATORIA O INTRAHOSPITALARIA", 1, 83000),
    ("906249S1", "SIDA - ANTICUERPOS VIH 1.", 1, 124600),
]


def _servicios() -> list[cd.LineaDgh]:
    return [cd.LineaDgh(c, n, "", "", "", "", "", k, v) for c, n, k, v in _LINEAS]


class TestLaClaseDelCodigo:
    @pytest.mark.parametrize(
        "codigo,clase",
        [
            ("CL0101", "estancia"),
            ("SO0201", "consulta"),
            ("CO0601", "dispositivo"),
            ("CO0701", "medicamento"),
            ("CL0801", None),
            ("", None),
        ],
    )
    def test_la_clase_sale_de_la_tercera_y_cuarta_cifra(self, codigo, clase):
        assert org.clase_de_la_glosa(codigo) == clase

    def test_la_estancia_va_a_la_internacion(self):
        linea, por_que = org.completar_con_la_factura(_servicios(), TEXTO, 1315200, None, "CL0101")
        assert linea.codigo == "129A02H"
        assert "la glosa CL0101 es de estancia" in por_que

    def test_la_consulta_va_a_la_que_vale_lo_mismo(self):
        linea, por_que = org.completar_con_la_factura(_servicios(), TEXTO, 85500, None, "CL0201")
        assert linea.codigo == "890750S1"
        assert "vale lo mismo que lo objetado" in por_que

    def test_sin_la_clase_el_nombre_sigue_mandando(self):
        """Lo que pasaba: sin mirar el código, la palabra «VALORACION» ganaba."""
        linea, _ = org.completar_con_la_factura(_servicios(), TEXTO, 85500)
        assert linea.codigo == "890208S1"

    def test_si_la_factura_no_tiene_de_esa_clase_se_escoge_entre_todos(self):
        sin_consultas = [x for x in _servicios() if not x.codigo.startswith("890")]
        linea, _ = org.completar_con_la_factura(sin_consultas, TEXTO, 85500, None, "CL0201")
        assert linea.codigo in {x.codigo for x in sin_consultas}


def _famisanar(ruta: Path) -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["NRO_FACTURA", "CODIGO_DEVOLUCION", "VALOR DEVOLUCION", "OBSERVACION"])
    for codigo, valor in (("CL0101", 1315200), ("CL0201", 85500), ("SO0201", 85500)):
        ws.append([FAC, codigo, valor, TEXTO])
    wb.save(str(ruta))
    return ruta


def _export(ruta: Path) -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(
        ["SERVICIOS DGH", "DESCRIPCION INSTITUCIONAL", "FACTURA", "CAT_SERVICIOS", "Vr_SERVICIO"]
    )
    for codigo, nombre, cant, valor in _LINEAS:
        ws.append([codigo, nombre, FAC, cant, valor])
    wb.save(str(ruta))
    return ruta


def test_de_punta_a_punta_el_archivo_pasa_las_reglas(tmp_path):
    servicios = cd.leer_servicios_dgh(_export(tmp_path / "dgh.xlsx"))
    trazas: list[dict] = []
    registros = org.construir_registros(
        _famisanar(tmp_path / "fam.xlsx"),
        dt.datetime(2026, 11, 23),
        1,
        "01",
        None,
        servicios_dgh=servicios,
        trazas=trazas,
    )
    assert [r["SLNSERPRO"] for r in registros] == ["129A02H", "890750S1", "890750S1"]
    revision = [
        {
            "factura": r["CRNCXC"],
            "slnserpro": r["SLNSERPRO"],
            "ctncencos": r["CTNCENCOS"],
            "crotipobj": r["CROTIPOBJ"],
            "codigo_glosa": r["CRNCONOBJ"],
            "valor": r["CROVALOBJ"],
        }
        for r in registros
    ]
    assert cd.verificar_reglas(revision, servicios) == []
    # Lo único que queda por mirar es la consulta glosada dos veces (CL0201 y
    # SO0201): eso lo resuelve la regla de los dobles, no el cruce.
    avisos = cd.avisos_de_valor(revision, servicios)
    assert len(avisos) == 1 and "servicio 890750S1" in avisos[0]
