"""El robot de la Radiografía de cartera, de punta a punta (04-12-2026).

Arma una base SQLite con las tablas del motor, corre el robot como lo corre el PC y lee
el Excel que deja. Fija lo que no se negocia: la base se abre en solo lectura y no
cambia, no cuentan las anuladas ni las copias ocultas, el Excel no lleva el nombre del
paciente y el archivo va a Documentos con la fecha y la hora.

Los datos de este archivo son inventados.
"""

from __future__ import annotations

import hashlib
import sys
from datetime import datetime, timezone
from pathlib import Path

import openpyxl
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import radiografia_de_cartera as robot  # noqa: E402

from app.database import Base  # noqa: E402
from app.models.db import (  # noqa: E402
    ClausulaContrato,
    ConceptoGlosaRecord,
    ContratoRecord,
    ContratoShareConfirmadoRecord,
    GlosaRecord,
    MesaConciliacionRecord,
    MesaLineaRecord,
    TarifaContratadaRecord,
)
from app.services import radiografia_cartera as rc  # noqa: E402

PACIENTE = "PACIENTE DE PRUEBA RADIOGRAFIA"
HOJAS = [
    "Resumen",
    "1 La EPS lee primero",
    "2 Plata escondida",
    "3 Contratos",
    "3b Contratos por vencer",
    "4 Mesa por entidad",
    "4b Glosas para la mesa",
    "5 Tiempos por entidad",
    "5b Tiempos por gestor",
    "Léame",
]


def _glosa(factura: str, **campos) -> GlosaRecord:
    datos = dict(
        eps="NUEVA EPS",
        paciente=PACIENTE,
        factura=factura,
        codigo_glosa="TA0801",
        valor_objetado=100_000.0,
        estado="PENDIENTE",
        gestor_nombre="GESTOR DE PRUEBA",
        creado_en=datetime(2026, 10, 1, 15, tzinfo=timezone.utc),
        fecha_recepcion=datetime(2026, 10, 1),
    )
    datos.update(campos)
    return GlosaRecord(**datos)


@pytest.fixture
def base(tmp_path) -> Path:
    ruta = tmp_path / "motor_de_prueba.db"
    motor = create_engine(f"sqlite:///{ruta.as_posix()}")
    Base.metadata.create_all(motor)
    s = sessionmaker(bind=motor)()
    s.add_all(
        [
            # Vencida sin responder.
            _glosa("HUS0000910001"),
            # Escrito por radicar.
            _glosa(
                "HUS0000910002",
                dictamen="<p>escrito</p>",
                veredicto_radicar="LISTO",
                fecha_recepcion=datetime(2026, 11, 30),
            ),
            # Extemporánea y aceptada.
            _glosa(
                "HUS0000910003",
                dias_radicacion_dgh=35,
                valor_aceptado=30_000.0,
                estado="ACEPTADA",
                numero_nota_credito="NC-77",
                valor_nota_credito=30_000.0,
            ),
            # No cuentan: la anulada y la copia oculta.
            _glosa("HUS0000999998", estado="ANULADA", valor_objetado=9_999_999.0),
            _glosa("HUS0000999999", estado="DUPLICADA_OCULTA", valor_objetado=9_999_999.0),
            # Lo que tiene el motor del contrato de NUEVA EPS.
            ContratoRecord(eps="NUEVA EPS", pdf_path="/data/contratos/nueva_eps.pdf"),
            ClausulaContrato(eps="NUEVA EPS", tema="TA", titulo="Tarifas"),
            ClausulaContrato(eps="NUEVA EPS", tema="SO", titulo="Soportes"),
            TarifaContratadaRecord(eps="NUEVA EPS", codigo_cups="890202", valor_pactado=1.0),
            TarifaContratadaRecord(
                eps="NUEVA EPS", codigo_cups="890203", valor_pactado=1.0, activa=0
            ),
            ContratoShareConfirmadoRecord(
                pagador="NUEVA EPS",
                rol="contrato",
                ruta_relativa="NUEVA EPS/contrato.pdf",
                nombre="contrato.pdf",
                confirmado_por="coordinacion@hus.test",
            ),
            # Una mesa cerrada con NUEVA EPS: el TA0801 salió levantado.
            MesaConciliacionRecord(
                id=50, nit="900156264", razon_social="NUEVA EPS", estado="CERRADA"
            ),
            MesaLineaRecord(
                mesa_id=50,
                factura="HUS0000800001",
                cod_glosa="TA0801",
                glosa_inicial=50_000.0,
                levanta_entidad=50_000.0,
            ),
        ]
    )
    s.commit()
    s.close()
    motor.dispose()
    return ruta


def _huella(ruta: Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def _correr(base: Path, tmp_path: Path, *extra: str) -> Path:
    salida = tmp_path / "salida"
    codigo = robot.main(
        ["--salida", str(salida), "--hoy", "2026-12-04", *extra], url=f"sqlite:///{base.as_posix()}"
    )
    assert codigo == 0
    (excel,) = salida.glob("RADIOGRAFIA_DE_CARTERA_*.xlsx")
    return excel


def _celdas(libro) -> list[str]:
    return [
        str(c.value)
        for hoja in libro.worksheets
        for fila in hoja.iter_rows()
        for c in fila
        if c.value is not None
    ]


class TestElExcel:
    def test_trae_todas_las_hojas_con_sus_columnas(self, base, tmp_path):
        libro = openpyxl.load_workbook(_correr(base, tmp_path))
        assert libro.sheetnames == HOJAS
        hoja = libro["2 Plata escondida"]
        assert [c.value for c in hoja[1]] == [c.titulo for c in rc.COLUMNAS_HALLAZGOS]
        tipos = {fila[0] for fila in hoja.iter_rows(min_row=2, values_only=True)}
        assert {rc.VENCIDA, rc.EXT_ACEPTADA} <= tipos
        por_radicar = libro["1 La EPS lee primero"]
        assert por_radicar["B2"].value == "HUS0000910002"
        assert por_radicar["E2"].number_format == '"$"#,##0'

    def test_la_base_no_cambia(self, base, tmp_path):
        antes = _huella(base)
        _correr(base, tmp_path)
        assert _huella(base) == antes

    def test_no_cuentan_las_anuladas_ni_las_copias_ocultas(self, base, tmp_path):
        celdas = _celdas(openpyxl.load_workbook(_correr(base, tmp_path)))
        assert not any("99999" in c for c in celdas)
        assert any("Glosas leídas: 3" in c for c in celdas)

    def test_no_lleva_el_nombre_del_paciente(self, base, tmp_path):
        celdas = _celdas(openpyxl.load_workbook(_correr(base, tmp_path)))
        assert not any(PACIENTE in c for c in celdas)

    def test_lo_que_tiene_el_motor_del_contrato(self, base, tmp_path):
        hoja = openpyxl.load_workbook(_correr(base, tmp_path))["3 Contratos"]
        titulos = [c.value for c in hoja[1]]
        fila = dict(zip(titulos, next(hoja.iter_rows(min_row=2, values_only=True)), strict=True))
        assert fila["Entidad"] == "NUEVA EPS"
        assert fila["PDF del contrato en el motor"] == "Sí"
        assert fila["Cláusulas extraídas"] == 2
        assert fila["Tarifas pactadas cargadas"] == 1  # la archivada no cuenta
        assert fila["Documentos confirmados del share"] == 1

    def test_el_historial_de_la_mesa_cerrada_llega(self, base, tmp_path):
        hoja = openpyxl.load_workbook(_correr(base, tmp_path))["4 Mesa por entidad"]
        historial = hoja.cell(row=2, column=len(rc.COLUMNAS_MESA)).value
        assert historial == "1 renglones de los mismos códigos: 1 levantadas."

    def test_desde_deja_por_fuera_las_que_llegaron_antes(self, base, tmp_path):
        celdas = _celdas(openpyxl.load_workbook(_correr(base, tmp_path, "--desde", "2026-11-01")))
        assert any("Glosas leídas: 1 (las que llegaron desde el 01/11/2026)" in c for c in celdas)

    def test_si_el_excel_esta_abierto_se_guarda_con_otro_nombre(self, base, tmp_path, monkeypatch):
        from openpyxl import Workbook

        original = Workbook.save
        intentos = []

        def guardar(self, ruta):
            intentos.append(Path(ruta))
            if len(intentos) == 1:
                raise PermissionError("abierto en Excel")
            return original(self, ruta)

        monkeypatch.setattr(Workbook, "save", guardar)
        excel = _correr(base, tmp_path)
        assert len(intentos) == 2 and excel == intentos[1] and excel.stem != intentos[0].stem


ESCRITO = (
    "<p>La E.S.E. Hospital Universitario de Santander no acepta la glosa: la tarifa "
    "cobrada es la pactada en el contrato vigente.</p>"
)
LETRERO = "Glosa importada desde recepción. Pendiente de análisis."


@pytest.fixture
def base_con_libro(tmp_path) -> Path:
    """Lo que mostró el diagnóstico del PC (04-12-2026): la glosa del libro, sin código
    ni escrito propios, con la respuesta en sus conceptos; y una recién importada, con el
    letrero del importador."""
    ruta = tmp_path / "motor_con_libro.db"
    motor = create_engine(f"sqlite:///{ruta.as_posix()}")
    Base.metadata.create_all(motor)
    s = sessionmaker(bind=motor)()
    libro = _glosa("HUS0000920001", codigo_glosa=None, dictamen=LETRERO, estado="RESPONDIDA")
    importada = _glosa("HUS0000920002", dictamen=LETRERO, estado="RADICADA")
    s.add_all([libro, importada])
    s.commit()
    for i in range(2):
        concepto = ConceptoGlosaRecord(
            glosa_id=libro.id,
            factura=libro.factura,
            codigo_glosa="TA0801",
            valor_objetado=50_000.0,
            dictamen_html=ESCRITO,
        )
        s.add(concepto)
        s.commit()
        s.add(
            _glosa(
                libro.factura,
                estado="DUPLICADA_OCULTA",
                responde_concepto_id=concepto.id,
                codigo_respuesta="RE9901",
                dictamen=ESCRITO,
                valor_objetado=50_000.0,
            )
        )
        s.commit()
    s.close()
    motor.dispose()
    return ruta


def _filas(hoja) -> list[dict]:
    titulos = [c.value for c in hoja[1]]
    return [dict(zip(titulos, f, strict=True)) for f in hoja.iter_rows(min_row=2, values_only=True)]


class TestLaGlosaDelLibroYLosLetreros:
    def test_el_libro_se_lee_con_sus_conceptos_y_el_letrero_no_es_escrito(
        self, base_con_libro, tmp_path
    ):
        libro = openpyxl.load_workbook(_correr(base_con_libro, tmp_path))
        assert any("Glosas leídas: 2" in c for c in _celdas(libro)), "sin las copias ocultas"

        # Ninguna de las dos es un escrito por radicar: una ya se contestó y la otra solo
        # tiene el letrero.
        assert [c.value for c in libro["1 La EPS lee primero"]["A"]][1:] == [
            "Sin casos con los datos de hoy."
        ]

        vencidas = {
            f["Factura"]: f["Hallazgo"]
            for f in _filas(libro["2 Plata escondida"])
            if str(f["Hallazgo"]).startswith("Plazo del HUS vencido")
        }
        assert vencidas == {
            "HUS0000920001": rc.VENCIDA_SIN_RADICAR,
            "HUS0000920002": rc.VENCIDA,
        }

        mesa = {f["Factura"]: f for f in _filas(libro["4b Glosas para la mesa"])}
        assert mesa["HUS0000920001"]["Sugerencia (decide el auditor)"].startswith("No aceptar")
        assert "(RE9901)" in mesa["HUS0000920001"]["Por qué"]
        assert mesa["HUS0000920002"]["Sugerencia (decide el auditor)"] == "Revisar antes de decidir"

    def test_la_base_no_cambia(self, base_con_libro, tmp_path):
        antes = _huella(base_con_libro)
        _correr(base_con_libro, tmp_path)
        assert _huella(base_con_libro) == antes


class TestDondeQueda:
    def test_sin_salida_va_a_documentos_con_fecha_y_hora(self, monkeypatch, tmp_path):
        monkeypatch.setattr(robot, "carpeta_documentos", lambda: tmp_path)
        ruta = robot.ruta_de_salida(None, datetime(2026, 12, 4, 16, 5))
        assert ruta == tmp_path / "RADIOGRAFIA_DE_CARTERA_04122026_1605.xlsx"

    def test_una_carpeta_o_un_archivo(self, tmp_path):
        momento = datetime(2026, 12, 4, 16, 5)
        carpeta = robot.ruta_de_salida(str(tmp_path / "X"), momento)
        assert carpeta == tmp_path / "X" / "RADIOGRAFIA_DE_CARTERA_04122026_1605.xlsx"
        archivo = robot.ruta_de_salida(str(tmp_path / "mio.xlsx"), momento)
        assert archivo == tmp_path / "mio.xlsx"

    def test_sin_base_lo_dice_y_no_la_crea(self, tmp_path, capsys):
        falta = tmp_path / "no_existe.db"
        assert robot.main(["--salida", str(tmp_path)], url=f"sqlite:///{falta.as_posix()}") == 2
        assert "No está la base del motor" in capsys.readouterr().out
        assert not falta.exists()

    def test_una_fecha_mal_escrita_se_rechaza(self, tmp_path):
        with pytest.raises(SystemExit):
            robot.main(["--hoy", "04/12/2026"], url="sqlite:///x.db")


class TestLaEntidad:
    def test_el_nombre_de_la_malla_junta_las_variantes(self):
        assert robot.canonico("nueva eps s.a.") == robot.canonico("NUEVA EPS")

    def test_el_pagador_como_la_bandeja(self):
        from types import SimpleNamespace

        g = SimpleNamespace(
            eps="ADRES-ACCIDENTES DE TRANSITO", tercero_nombre=None, eps_codigo=None
        )
        assert robot.pagador_de(g) == "ADRES ACCIDENTES DE TRANSITO"


def test_la_ficha_del_centro_de_robots():
    from app.services.bots_hus import CATALOGO_BOTS

    (ficha,) = [b for b in CATALOGO_BOTS if b.id == "radiografia-cartera"]
    assert ficha.archivo == "tools/radiografia_de_cartera.py"
    assert (RAIZ / ficha.archivo).is_file()
    assert {c.bandera for c in ficha.campos} == {"--salida", "--hoy", "--desde"}
