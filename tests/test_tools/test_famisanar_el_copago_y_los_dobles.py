"""El bot de FAMISANAR con el copago y los dobles, de punta a punta.

CASO REAL (23-11-2026). Los lotes de FAMISANAR del 11-NOV y del 18-NOV
volvieron de DGH con «El VALOR OBJECION no puede ser mayor al valor del
servicio»: las facturas tenían copago. Yesid pidió que el botón ponga solo el
tope con el archivo de errores de DGH, complete lo que no cabe y aplique su
regla de los dobles (DGH-19): «dale, póngaselo al botón de famisanar».

QUÉ CUIDA ESTA PRUEBA. Que `construir_registros` + `ajustar_lo_que_dgh_no_deja`
(lo que corre el botón) y la consola con `--errores-dgh` den lo mismo:
- la factura con copago queda con lo que paga FAMISANAR y lo que baja se
  completa en sus insumos y medicamentos, y el total sigue siendo el glosado;
- el servicio glosado dos veces y facturado una queda una vez, con la nota;
- CROTIPOBJ se vuelve a calcular y las reglas fijas siguen en verde;
- sin el archivo de errores, solo se avisa el copago.
"""

from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import pytest

_TOOLS = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS))

import _cruce_dgh as cd  # noqa: E402
import _topes_dgh as td  # noqa: E402
import organizar_objeciones_famisanar as org  # noqa: E402

openpyxl = pytest.importorskip("openpyxl")

_FECHA = dt.datetime(2026, 11, 23)
F1, F2 = "HUS0000900001", "HUS0000900002"

_DISPOSITIVO = (
    "Los dispositivos médicos que vienen relacionados o justificados en los soportes de cobro "
    "no están incluidos en la respectiva cobertura  SERVICIO SIN COBERTURA    {cod} {nombre}   "
    "CÓDIGO    VALOR UNITARIO FACTURADO POR IPS     $      {unit}"
)
_MEDICAMENTO = (
    "Los medicamentos o APME relacionados en los soportes de cobro no están incluidos en la "
    "respectiva cobertura  SERVICIO SIN COBERTURA    {nombre}   CÓDIGO   U{cod} VALOR UNITARIO "
    "FACTURADO POR IPS     $        {unit}"
)


def _famisanar(ruta: Path) -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["NRO_FACTURA", "CODIGO_DEVOLUCION", "VALOR DEVOLUCION", "OBSERVACION"])
    sonda = _DISPOSITIVO.format(cod="FMQ0215-2", nombre="SONDA NELATON 10 FR", unit="1,200")
    atorva = _MEDICAMENTO.format(
        cod="20194043-10", nombre="ATORVASTATINA TABLETA POR 40 MG", unit="300"
    )
    cateter = _DISPOSITIVO.format(cod="FMQ0113", nombre="CATETER INTRAVENOSO 20", unit="5,800")
    for f in (
        [F1, "CO0601", 1200, sonda],
        [F1, "CO0701", 600, atorva],
        [F2, "CO0601", 5800, cateter],
        [F2, "CO0601", 5800, cateter],
    ):
        ws.append(f)
    wb.save(str(ruta))
    return ruta


def _export(ruta: Path, saldo_f1: int = 77222 - 10000) -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(
        [
            "SERVICIOS DGH",
            "DESCRIPCION INSTITUCIONAL",
            "CODIGO_MEDICAMENTO",
            "FACTURA",
            "CAT_SERVICIOS",
            "Vr_SERVICIO",
            "SALDO_FACT",
        ]
    )
    for f in (
        ["FMQ0215-2", "SONDA NELATON 10 FR", "FMQ0215-2", F1, 1, 1200, saldo_f1],
        ["20194043-10", "ATORVASTATINA TABLETA POR 40 MG", "20194043-10", F1, 2, 600, saldo_f1],
        ["FMQ0977", "HUMIFICADOR DE BAJO FLUJO", "FMQ0977", F1, 1, 13200, saldo_f1],
        ["20084687-22", "HEPARINA ENOXAPARINA 60 MG", "20084687-22", F1, 2, 58222, saldo_f1],
        ["890201", "CONSULTA DE PRIMERA VEZ", "", F1, 1, 4000, saldo_f1],
        ["FMQ0113", "CATETER INTRAVENOSO 20", "FMQ0113", F2, 1, 5800, 5800],
    ):
        ws.append(f)
    wb.save(str(ruta))
    return ruta


def _errores(ruta: Path) -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "VALIDACIONIMPORTACION"
    ws.append(["Documento", "Validacion", "MensajeValidacion", "FilaValidacion"])
    for v in ("1.062,00", "532,00"):
        ws.append(
            [
                "1",
                "Detalle Objeción 1",
                "ENTIDAD: (DG.Entidades.Cartera.CRENRecepcionObjecionDetalle)  _x000d_\nEl VALOR "
                f"OBJECION no puede ser mayor al valor del servicio ({v}).",
                None,
            ]
        )
    wb.save(str(ruta))
    return ruta


def _armar(tmp_path: Path, con_errores: bool = True):
    entrada, dgh = _famisanar(tmp_path / "fam.xlsx"), _export(tmp_path / "dgh.xlsx")
    servicios = cd.leer_servicios_dgh(dgh)
    trazas: list[dict] = []
    registros = org.construir_registros(
        entrada, _FECHA, 1, "01", None, servicios_dgh=servicios, trazas=trazas
    )
    avisos: list[str] = []
    fuera: list[dict] = []
    org.ajustar_lo_que_dgh_no_deja(
        registros,
        trazas,
        servicios,
        ruta_dgh=dgh,
        errores=[_errores(tmp_path / "ERRORES.xlsx")] if con_errores else None,
        avisos=avisos,
        fuera=fuera,
    )
    return registros, trazas, avisos, fuera, servicios


class TestElBotonDeFamisanar:
    def test_la_factura_con_copago_sigue_dando_lo_glosado(self, tmp_path):
        registros, trazas, avisos, fuera, _ = _armar(tmp_path)
        de_f1 = [r for r in registros if r["CRNCXC"] == F1]
        assert sum(r["CROVALOBJ"] for r in de_f1) == 1800
        valores = {(r["SLNSERPRO"], r["CRNCONOBJ"]): r["CROVALOBJ"] for r in de_f1}
        assert valores == {
            ("FMQ0215-2", "CO0601"): 1062,
            ("20194043-10", "CO0701"): 532,
            # La SONDA (insumo) completa en el HUMIFICADOR; la ATORVASTATINA
            # (medicamento) en la HEPARINA. Nunca en la CONSULTA.
            ("FMQ0977", "CO0601"): 138,
            ("20084687-22", "CO0701"): 68,
        }
        assert len(trazas) == len(registros)
        assert any("el paciente pagó el 11,5 %" in a for a in avisos)

    def test_el_servicio_glosado_dos_veces_queda_una_con_la_nota(self, tmp_path):
        registros, _, avisos, fuera, _ = _armar(tmp_path)
        de_f2 = [r for r in registros if r["CRNCXC"] == F2]
        assert [r["CROVALOBJ"] for r in de_f2] == [5800]
        assert "no se encuentra facturada la cantidad necesaria.$5800" in de_f2[0]["CRDOBSERV"]
        assert [t["factura"] for t in fuera] == [F2]
        assert any("$5.800 por debajo de lo que glosó FAMISANAR" in a for a in avisos)

    def test_lo_nuevo_va_con_su_factura_y_su_consecutivo(self, tmp_path):
        registros, *_ = _armar(tmp_path)
        assert [r["CRNCXC"] for r in registros] == [F1] * 4 + [F2]
        assert {r["CDCONSEC"] for r in registros if r["CRNCXC"] == F1} == {"1"}
        assert {r["CROTIPOBJ"] for r in registros} == {0}

    def test_las_reglas_fijas_siguen_en_verde(self, tmp_path):
        registros, _, _, _, servicios = _armar(tmp_path)
        fallas = cd.verificar_reglas(
            [
                {
                    "factura": r["CRNCXC"],
                    "slnserpro": r["SLNSERPRO"],
                    "ctncencos": r["CTNCENCOS"],
                    "crotipobj": r["CROTIPOBJ"],
                    "codigo_glosa": r["CRNCONOBJ"],
                    "valor": r["CROVALOBJ"],
                }
                for r in registros
            ],
            servicios,
        )
        assert fallas == []

    def test_sin_el_archivo_de_errores_solo_se_avisa(self, tmp_path):
        registros, _, avisos, _, _ = _armar(tmp_path, con_errores=False)
        assert sum(r["CROVALOBJ"] for r in registros if r["CRNCXC"] == F1) == 1800
        assert not any(td.MARCA_COMPLETADO in r["CRDOBSERV"] for r in registros)
        copago = [a for a in avisos if a.startswith(f"{F1} tiene copago")]
        assert copago and "$10.000" in copago[0]

    def test_la_consola_da_lo_mismo(self, tmp_path):
        entrada, dgh = _famisanar(tmp_path / "fam.xlsx"), _export(tmp_path / "dgh.xlsx")
        errores = _errores(tmp_path / "ERRORES.xlsx")
        salida, reporte = tmp_path / "OBJECIONES.xlsx", tmp_path / "CRUCE.xlsx"
        codigo = org.main(
            [
                "--entrada",
                str(entrada),
                "--servicios-dgh",
                str(dgh),
                "--errores-dgh",
                str(errores),
                "--consolidado",
                "--salida",
                str(salida),
                "--reporte-cruce",
                str(reporte),
                "--fecha",
                "2026-11-23",
            ]
        )
        assert codigo == 0
        ws = openpyxl.load_workbook(salida).worksheets[0]
        filas = [[c.value for c in f] for f in ws.iter_rows(min_row=2)]
        col = org.COLUMNAS_DISPENSARIO.index("CROVALOBJ")
        assert sum(f[col] for f in filas) == 1800 + 5800
        assert len(filas) == 5
        revisar = [[c.value for c in f] for f in openpyxl.load_workbook(reporte)["REVISAR"]]
        avisos = [str(f[13] or "") for f in revisar[1:]]
        assert sum(a.startswith(td.AVISO_NO_VA) for a in avisos) == 1
        assert sum(a.startswith(td.AVISO_COMPLETADO) for a in avisos) == 2

    def test_la_consola_pide_el_consolidado_con_los_errores(self, tmp_path):
        entrada, dgh = _famisanar(tmp_path / "fam.xlsx"), _export(tmp_path / "dgh.xlsx")
        errores = _errores(tmp_path / "ERRORES.xlsx")
        codigo = org.main(
            [
                "--entrada",
                str(entrada),
                "--servicios-dgh",
                str(dgh),
                "--errores-dgh",
                str(errores),
                "--salida",
                str(tmp_path / "salida"),
            ]
        )
        assert codigo == 1
