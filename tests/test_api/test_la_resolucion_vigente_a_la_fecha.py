"""P-211 (G-73, 09-12-2026): las resoluciones de tarifas del HUS, una por año.

«RESOLUCIONES CONSOLIDADAS HUS» trae una hoja por año, de 2018 a 2025. El lector solo
reconocía cuatro: las de 2022 a 2025 titulan el valor «VALOR RESOLUCIÓN», y se perdían
1.249 renglones (795 de 2025). Y 102 CUPS salen en resoluciones de años distintos con
precios distintos: no se cargaba ninguno. Yesid, el 09-12-2026: «R: de acuerdo con las
54»; lo propuesto era «Leer esa columna, y que rija la resolución vigente a la fecha del
servicio (no solo la más nueva)».

El Excel se arma aquí con la forma que describen el registro y la bitácora del 13-11;
el archivo real no está en el repositorio. Supuesto que falta comprobar con él: cada
resolución rige desde el 1.° de enero del año de su hoja.
"""

from __future__ import annotations

import io
from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth import get_password_hash
from app.database import Base, get_db
from app.models.db import TarifaContratadaRecord, UsuarioRecord
from app.services.tarifa_lookup_service import (
    evaluar_glosa_tarifa,
    la_de_la_fecha_del_servicio,
    tarifa_pactada_de,
)
from app.services.tarifas_excel_parser import parsear_excel_tarifas

VIEJO = ["CUPS", "DESCRIPCION", "TARIFA 2021"]
NUEVO = ["CUPS", "DESCRIPCIÓN", "VALOR RESOLUCIÓN"]


def _libro(hojas: dict) -> bytes:
    wb = Workbook()
    wb.remove(wb.active)
    for nombre, (encabezado, filas) in hojas.items():
        ws = wb.create_sheet(nombre)
        ws.append(encabezado)
        for fila in filas:
            ws.append(fila)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _resoluciones() -> bytes:
    return _libro(
        {
            "2021": (
                VIEJO,
                [
                    ["890201", "CONSULTA DE PRIMERA VEZ", 30000],
                    ["890202", "CONSULTA ESPECIALIZADA", 40000],
                    ["903841", "GLUCOSA", 5000],
                ],
            ),
            "2022": (
                NUEVO,
                [["890201", "CONSULTA DE PRIMERA VEZ", 32000], ["903841", "GLUCOSA", 5000]],
            ),
            "2025": (
                NUEVO,
                [
                    ["890201", "CONSULTA DE PRIMERA VEZ", 38000],
                    ["890202", "CONSULTA ESPECIALIZADA", 45000],
                    ["902210", "HEMOGRAMA", 12000],
                    ["902210", "HEMOGRAMA", 13000],
                ],
            ),
        }
    )


def _de(resultado: dict, cups: str) -> list[dict]:
    return sorted(
        (f for f in resultado["filas"] if f["codigo_cups"] == cups),
        key=lambda f: f["vigencia_desde"],
    )


class TestElLector:
    def test_lee_la_columna_valor_resolucion(self):
        r = parsear_excel_tarifas(_resoluciones(), "RESOLUCIONES CONSOLIDADAS HUS.xlsx")
        assert r["hojas_detectadas"] == ["SIMPLE_FIJO:2021", "SIMPLE_FIJO:2022", "SIMPLE_FIJO:2025"]

    def test_cada_precio_con_la_vigencia_de_su_resolucion(self):
        r = parsear_excel_tarifas(_resoluciones(), "RESOLUCIONES CONSOLIDADAS HUS.xlsx")
        consulta = _de(r, "890201")
        assert [f["valor_pactado"] for f in consulta] == [30000, 32000, 38000]
        assert [(f["vigencia_desde"], f["vigencia_hasta"]) for f in consulta] == [
            (datetime(2021, 1, 1), datetime(2021, 12, 31)),
            (datetime(2022, 1, 1), datetime(2024, 12, 31)),
            (datetime(2025, 1, 1), None),
        ]
        # La de 2021 rige hasta que sale la siguiente resolución que trae el código.
        especializada = _de(r, "890202")
        assert especializada[0]["vigencia_hasta"] == datetime(2024, 12, 31)

    def test_el_mismo_precio_seguido_queda_en_un_renglon(self):
        r = parsear_excel_tarifas(_resoluciones(), "RESOLUCIONES CONSOLIDADAS HUS.xlsx")
        glucosa = _de(r, "903841")
        assert len(glucosa) == 1
        assert glucosa[0]["vigencia_desde"] == datetime(2021, 1, 1)
        assert glucosa[0]["vigencia_hasta"] is None

    def test_dos_precios_en_el_mismo_anio_siguen_por_fuera(self):
        r = parsear_excel_tarifas(_resoluciones(), "RESOLUCIONES CONSOLIDADAS HUS.xlsx")
        assert _de(r, "902210") == []
        assert any("902210 (2025)" in e for e in r["errores"])
        assert any("P-211" in e and "2 códigos" in e for e in r["errores"])

    def test_un_libro_con_un_solo_anio_no_es_por_resoluciones(self):
        """«TARIFAS ESE HUS 2025» con sus hojas SOAT e INSTITUCIONALES, o un libro con
        una sola hoja de año, sigue como antes: sin vigencia por renglón."""
        r = parsear_excel_tarifas(
            _libro({"2025": (NUEVO, [["890201", "CONSULTA", 38000]])}), "R.xlsx"
        )
        assert r["filas"][0].get("vigencia_desde") is None


# ── El cargue y la búsqueda ─────────────────────────────────────────────────


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


@pytest.fixture
def client(db_session):
    from app.api.deps import get_coordinador_o_admin
    from app.main import app

    coordinador = UsuarioRecord(
        id=1,
        email="coord@hus.gov.co",
        nombre="Coordinador",
        rol="COORDINADOR",
        activo=1,
        password_hash=get_password_hash("xxxx"),
    )
    db_session.add(coordinador)
    db_session.commit()
    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_coordinador_o_admin] = lambda: coordinador
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _cargar(client) -> dict:
    r = client.post(
        "/tarifas-contratadas/import-excel?eps_override=COOSALUD&contrato_override=C-123",
        files={
            "archivo": (
                "RESOLUCIONES CONSOLIDADAS HUS.xlsx",
                _resoluciones(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert r.status_code == 200, r.text
    return r.json()


class TestElCargueYLaBusqueda:
    def test_cada_resolucion_es_su_propio_renglon(self, client, db_session):
        _cargar(client)
        filas = (
            db_session.query(TarifaContratadaRecord)
            .filter_by(codigo_cups="890201")
            .order_by(TarifaContratadaRecord.vigencia_desde)
            .all()
        )
        assert [f.valor_pactado for f in filas] == [30000, 32000, 38000]
        assert filas[0].vigencia_desde.strftime("%Y-%m-%d") == "2021-01-01"
        assert filas[1].vigencia_hasta.strftime("%Y-%m-%d") == "2024-12-31"
        assert filas[2].vigencia_hasta is None

    def test_volver_a_cargar_no_duplica(self, client, db_session):
        _cargar(client)
        _cargar(client)
        assert db_session.query(TarifaContratadaRecord).filter_by(codigo_cups="890201").count() == 3

    def test_sin_fecha_va_la_mas_nueva_con_las_demas_al_lado(self, client, db_session):
        _cargar(client)
        info = evaluar_glosa_tarifa(db_session, eps="COOSALUD", cups="890201")
        assert info["encontrada"] and info["tarifa"]["valor_pactado"] == 38000
        assert [v["info"]["tarifa"]["valor_pactado"] for v in info["por_vigencia"]] == [
            30000,
            32000,
            38000,
        ]
        assert tarifa_pactada_de(db_session, "COOSALUD", "890201")["valor_pactado"] == 38000

    @pytest.mark.parametrize(
        "dia, valor",
        [
            (date(2021, 6, 1), 30000),
            (date(2023, 5, 10), 32000),
            (date(2024, 12, 31), 32000),
            (date(2025, 1, 1), 38000),
            (datetime(2026, 3, 2, 8, 30), 38000),
            ("2022-02-01", 32000),
        ],
    )
    def test_con_la_fecha_rige_la_que_estaba_vigente(self, client, db_session, dia, valor):
        _cargar(client)
        info = evaluar_glosa_tarifa(db_session, eps="COOSALUD", cups="890201")
        escogida = la_de_la_fecha_del_servicio(info, dia)
        assert escogida["tarifa"]["valor_pactado"] == valor
        assert len(escogida["por_vigencia"]) == 3

    def test_antes_de_la_primera_o_sin_fecha_queda_la_mas_nueva(self, client, db_session):
        _cargar(client)
        info = evaluar_glosa_tarifa(db_session, eps="COOSALUD", cups="890201")
        assert la_de_la_fecha_del_servicio(info, date(2019, 1, 1)) is info
        assert la_de_la_fecha_del_servicio(info, None) is info

    def test_una_tarifa_de_un_solo_renglon_no_cambia(self, client, db_session):
        _cargar(client)
        info = evaluar_glosa_tarifa(db_session, eps="COOSALUD", cups="903841")
        assert "por_vigencia" not in info
        assert la_de_la_fecha_del_servicio(info, date(2023, 1, 1)) is info


def test_el_analisis_escoge_antes_de_revisar_la_vigencia():
    """En el análisis, la resolución del día se escoge antes de la regla que aparta la
    fila de un contrato que no regía (la que mira la vigencia del renglón)."""
    from pathlib import Path

    fuente = Path("app/services/glosa_service.py").read_text(encoding="utf-8")
    escoge = fuente.index("la_de_la_fecha_del_servicio(info_tarifa, _fecha_servicio)")
    aparta = fuente.index("info_tarifa, _aviso_fila_apartada = _sin_fila_que_no_regia(")
    assert escoge < aparta
