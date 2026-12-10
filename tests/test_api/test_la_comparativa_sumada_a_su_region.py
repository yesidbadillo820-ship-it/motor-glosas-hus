"""P-121 (G-73, 09-12-2026): la radiografía comparativa va sumada a su región.

El SOAT 21106 de la Circular dice «Comparativas de las regiones anteriores; al valor
de la región agregar». Yesid, el 09-12-2026: «R: de acuerdo con las 54»; lo propuesto
era «Sumado al de la región, con la cuenta a la vista: es lo que dice el texto del
manual». Antes el motor tomaba los $45.200 del 21106, sueltos, como la tarifa plena
del CUPS.

Las cifras salen de las tablas del motor (Circular 047 de 2025 y Circular 025 de 2024):

| CUPS   | región | 2026                          | 2025 (lo impreso)            |
|--------|--------|-------------------------------|------------------------------|
| 873412 | 21105  | $84.900 + $45.200 = $130.100  | $80.900 + $43.100 = $124.000 |
| 873422 | 21102  | $99.900 + $45.200 = $145.100  | $95.400 + $43.100 = $138.500 |
| 873303 | 21103  | $99.400 + $45.200 = $144.600  | $94.800 + $43.100 = $137.900 |

Los CUPS 873123, 873202 y 873443 no dicen la región (cabe en la 21101 o en la 21102):
quedan sin base, y el motor dice por qué.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_usuario_actual
from app.database import Base, get_db
from app.models.db import TarifaContratadaRecord, UsuarioRecord
from app.services import soat_sin_contrato
from app.services import tarifas_oficiales as TO

CIERTAS = [
    ("873412", "21105", 84_900, 130_100, 124_000),
    ("873422", "21102", 99_900, 145_100, 138_500),
    ("873303", "21103", 99_400, 144_600, 137_900),
]
SIN_REGION = ["873123", "873202", "873443"]


class TestLaBaseDelCups:
    @pytest.mark.parametrize("cups, region, valor_region, total_2026, total_2025", CIERTAS)
    def test_sumada_a_su_region_con_la_cuenta(
        self, cups, region, valor_region, total_2026, total_2025
    ):
        b = TO.base_soat_de_un_cups(cups, 2026)
        assert b["codigo_soat"] == f"{region} + 21106"
        assert b["codigo_region"] == region
        assert b["valor_region"] == valor_region and b["valor_comparativa"] == 45_200
        assert b["valor_pleno"] == total_2026 == valor_region + 45_200
        assert "al valor de la región agregar" in b["cuenta"]
        assert "$45.200" in b["cuenta"] and f"{total_2026:,}".replace(",", ".") in b["cuenta"]
        assert b["uvb"] == round(b["uvb_region"] + b["uvb_comparativa"], 3)

    @pytest.mark.parametrize("cups, region, valor_region, total_2026, total_2025", CIERTAS)
    def test_en_2025_con_lo_impreso(self, cups, region, valor_region, total_2026, total_2025):
        b = TO.base_soat_de_un_cups(cups, 2025)
        assert b["valor_pleno"] == total_2025
        assert b["valor_circular"] == total_2025

    def test_la_cuenta_con_la_uvb_da_lo_mismo_en_2026(self):
        """La suma de los dos valores y la de las UVB × $12.110 a la centena coinciden en
        las tres: el escrito puede decir «10,74 UVB × $12.110 = $130.100»."""
        from app.services.uvb import calcular_valor_pesos

        for cups, *_ in CIERTAS:
            b = TO.base_soat_de_un_cups(cups, 2026)
            assert calcular_valor_pesos(b["uvb"], 2026) == b["valor_pleno"], cups

    @pytest.mark.parametrize("cups", SIN_REGION)
    def test_sin_region_no_hay_base_y_se_dice_por_que(self, cups):
        assert TO.base_soat_de_un_cups(cups, 2026) is None
        assert TO.base_soat_2026_de_un_cups(cups) is None
        texto = TO.comparativa_sin_region(cups)
        assert "21101 ($77.000 en 2026)" in texto and "21102 ($99.900 en 2026)" in texto
        assert "21106 ($45.200 en 2026)" in texto and "Sume a mano" in texto

    def test_el_texto_sin_region_usa_la_tabla_del_anio(self):
        texto = TO.comparativa_sin_region("873123", 2025)
        assert "($43.100 en 2025)" in texto and "$45.200" not in texto

    def test_lo_demas_no_cambia(self):
        b = TO.base_soat_de_un_cups("873420", 2026)  # radiografía de rodilla
        assert b["codigo_soat"] == "21102" and b["valor_pleno"] == 99_900
        assert "cuenta" not in b and "codigo_region" not in b
        assert TO.comparativa_sin_region("873420") is None
        assert TO.comparativa_sin_region("873412") is None


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    s.add_all(
        [
            TarifaContratadaRecord(
                eps="EPS DE PRUEBA",
                contrato_numero="C-CADERA",
                codigo_cups="873412",
                descripcion="RADIOGRAFIA DE CADERA COMPARATIVA",
                valor_pactado=0.0,
                modalidad="SOAT UVB VIGENTE",
                tipo_tarifa="SOAT_PORCENTAJE",
                factor_ajuste=-5,
                activa=1,
            ),
            TarifaContratadaRecord(
                eps="EPS DE PRUEBA",
                contrato_numero="C-EXTREMIDADES",
                codigo_cups="873123",
                descripcion="RADIOGRAFIAS COMPARATIVAS DE EXTREMIDADES SUPERIORES",
                valor_pactado=0.0,
                modalidad="SOAT UVB VIGENTE",
                tipo_tarifa="SOAT_PORCENTAJE",
                factor_ajuste=-5,
                activa=1,
            ),
        ]
    )
    s.commit()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


@pytest.fixture
def client(db_session):
    from app.main import app

    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: UsuarioRecord(
        id=1, email="a@b.c", rol="SUPER_ADMIN", activo=1, nombre="X"
    )
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _buscar(client, q, **params):
    r = client.get("/tarifa-liquidador/buscar", params={"q": q, "modalidad": "SOAT", **params})
    assert r.status_code == 200, r.text
    return r.json()["resultados"]


class TestElLiquidador:
    def test_la_busqueda_por_el_cups_trae_la_suma(self, client):
        filas = [f for f in _buscar(client, "873412") if f["catalogo"] != "PACTADO"]
        fila = next(f for f in filas if f.get("codigo_cups") == "873412")
        assert fila["codigo"] == "21105 + 21106"
        assert fila["valor_pesos"] == 130_100
        assert fila["catalogo"] == "CUPS_HOMOLOGADO_SOAT"
        assert "$84.900" in fila["formula"] and "$45.200" in fila["formula"]
        assert "al valor de la región agregar" in fila["formula"]
        # Ya no sale el 21106 suelto como la tarifa del CUPS.
        assert not any(f.get("codigo") == "21106" and f.get("valor_pesos") == 45_200 for f in filas)
        a25 = next(x for x in fila["por_anio"] if x["anio"] == 2025)
        assert a25["valor_pesos"] == 124_000

    def test_con_el_porcentaje_sobre_la_suma(self, client):
        fila = next(
            f
            for f in _buscar(client, "873412", pct=-5)
            if f.get("codigo_cups") == "873412" and f["catalogo"] != "PACTADO"
        )
        assert fila["valor_pesos"] == 123_600  # $130.100 × 95 % = $123.595 → $123.600
        assert "$123.600" in fila["formula"]

    def test_sin_region_sale_sin_cifra_y_con_la_razon(self, client):
        filas = [f for f in _buscar(client, "873123") if f["catalogo"] != "PACTADO"]
        fila = next(f for f in filas if f.get("codigo_cups") == "873123")
        assert fila["catalogo"] == "CUPS_SIN_BASE_SOAT" and fila["valor_pesos"] is None
        assert "21101" in fila["formula"] and "21102" in fila["formula"]
        assert not any(f.get("valor_pesos") == 45_200 for f in filas)

    def test_lo_pactado_soat_menos_5_sobre_la_suma(self, client):
        pact = next(f for f in _buscar(client, "873412", anio=2026) if f["catalogo"] == "PACTADO")
        assert pact["valor_pesos"] == 123_600
        assert "$130.100" in pact["formula"] and "21105" in pact["formula"]
        a25 = next(x for x in pact["por_anio"] if x["anio"] == 2025)
        assert a25["valor_pesos"] == 117_800  # $124.000 × 95 % = $117.800

    def test_lo_pactado_en_2025(self, client):
        pact = next(f for f in _buscar(client, "873412", anio=2025) if f["catalogo"] == "PACTADO")
        assert pact["valor_pesos"] == 117_800 and pact["anio_del_valor"] == 2025
        assert "$124.000" in pact["formula"]

    def test_lo_pactado_sin_region_sin_cifra(self, client):
        pact = next(f for f in _buscar(client, "873123", anio=2026) if f["catalogo"] == "PACTADO")
        assert pact["valor_pesos"] is None
        assert "21106 se suma" in pact["motivo_sin_cifra"]
        assert "Sume a mano" in pact["formula"]
        assert not pact.get("por_anio")


class TestElEscritoYLosAvisos:
    def test_el_escrito_dice_los_dos_codigos_y_la_cuenta(self):
        from app.services.generador.tarifas import CuentaDeTarifa

        base = {**TO.base_soat_2026_de_un_cups("873412"), "factor_pct": -5.0}
        cuenta = CuentaDeTarifa(
            aviso="",
            decide_el_auditor=False,
            contrato="C-CADERA",
            servicio="DEL SERVICIO RADIOGRAFIA DE CADERA COMPARATIVA",
            vigencia="",
            pactado=123_600,
            comparaciones=(),
            soat=base,
        )
        texto = cuenta._la_cuenta_soat(mismo=False)
        assert "A LOS CÓDIGOS SOAT 21105 Y 21106, QUE SE SUMAN" in texto
        assert "«AL VALOR DE LA REGIÓN AGREGAR»" in texto
        assert "7,01 + 3,73 = 10,74 UVB" in texto
        assert "$ 130.100" in texto and "$ 123.600" in texto

    def test_el_cuadro_del_auditor_trae_la_cuenta(self):
        from app.services.tarifa_lookup_service import _la_tabla_soat

        texto = _la_tabla_soat(TO.base_soat_2026_de_un_cups("873412"), -5.0)
        assert "radiografía comparativa" in texto
        assert "$84.900 + SOAT 21106: $45.200 = $130.100" in texto
        assert "$123.600" in texto

    def test_el_soat_sin_contrato_ya_no_ve_un_sobrecobro(self):
        """Facturada en $130.100 y la entidad reconoce $45.200: antes el motor decía
        que lo facturado pasaba el SOAT en $84.900. La cuenta del manual da $130.100."""
        glosa = (
            "(SO4201) MVC SOAT UVB: 873412 RADIOGRAFIA DE CADERA COMPARATIVA CT 1 "
            "VR FACTURADO $130.100 VR A RECONOCER $45.200 VR GLOSA $84.900"
        )
        assert soat_sin_contrato.la_cuenta("873412", 2026, glosa) is None

    def test_el_soat_sin_contrato_cuenta_con_la_suma(self):
        glosa = (
            "(SO4201) MVC SOAT UVB: 873412 RADIOGRAFIA DE CADERA COMPARATIVA CT 1 "
            "VR FACTURADO $150.000 VR A RECONOCER $130.100 VR GLOSA $19.900"
        )
        c = soat_sin_contrato.la_cuenta("873412", 2026, glosa)
        assert c["valor_pleno"] == 130_100 and c["diferencia"] == 19_900
