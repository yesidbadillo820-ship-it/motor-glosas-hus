"""El liquidador muestra la tarifa REALMENTE pactada del contrato — 18-08-2026.

Cierra Consulta Normativa. Los catálogos SOAT/Propias dicen lo que el Manual
dice que vale un código; pero lo que el hospital cobra es lo que quedó pactado
en el contrato, y eso vive en la base de datos (las 6.655 tarifas de FAMISANAR,
etc.). El liquidador nunca la miraba.

El caso que lo demuestra: la colecistectomía. El cálculo por grupo da
$3.157.500, pero el contrato la pactó por TARIFA PROPIA a $6.296.900 — más del
doble. Sin leer la BD, esa cifra no aparecía.
"""

from __future__ import annotations

import pytest

from app.services import tarifas_oficiales as TO
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_usuario_actual
from app.database import Base, get_db
from app.models.db import TarifaContratadaRecord, UsuarioRecord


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
                eps="FAMISANAR EPS",
                contrato_numero="S-13-1-03-1-04958",
                codigo_cups="512101",
                descripcion="COLECISTECTOMIA VIA ABIERTA",
                valor_pactado=6_296_900,
                modalidad="TARIFA PROPIA",
                tipo_tarifa="VALOR_FIJO",
                activa=1,
            ),
            TarifaContratadaRecord(
                eps="FAMISANAR EPS",
                contrato_numero="S-13-1-03-1-04958",
                codigo_cups="471102",
                descripcion="APENDICECTOMIA VIA ABIERTA",
                valor_pactado=1_885_300,
                modalidad="UVB POR GRUPOS",
                tipo_tarifa="VALOR_FIJO",
                activa=1,
            ),
            # 27-10-2026: un contrato «SOAT −5 %» (se guarda en $0 y se calcula).
            TarifaContratadaRecord(
                eps="FAMISANAR EPS",
                contrato_numero="S-13-1-03-1-04958",
                codigo_cups="906223",
                descripcion="HEPATITIS B ANTICUERPO SUPERFICIE",
                valor_pactado=0.0,
                modalidad="SOAT UVB VIGENTE",
                tipo_tarifa="SOAT_PORCENTAJE",
                factor_ajuste=-5,
                activa=1,
            ),
            # 28-10-2026: la ureterografía 877831 «SOAT −5 %». Ya no tiene base SOAT
            # (decisión de Yesid, P-123): sin cifra, con la razón.
            TarifaContratadaRecord(
                eps="EPS DE PRUEBA",
                contrato_numero="C-URETERO",
                codigo_cups="877831",
                descripcion="URETEROGRAFIA RETROGRADA A TRAVES DE CATETER O URETEROSTOMIA",
                valor_pactado=0.0,
                modalidad="SOAT UVB VIGENTE",
                tipo_tarifa="SOAT_PORCENTAJE",
                factor_ajuste=-5,
                activa=1,
            ),
            # Una tarifa inactiva no debe aparecer.
            TarifaContratadaRecord(
                eps="SANITAS",
                contrato_numero="VIEJO",
                codigo_cups="512101",
                descripcion="COLECISTECTOMIA (contrato vencido)",
                valor_pactado=9_999_999,
                modalidad="X",
                tipo_tarifa="VALOR_FIJO",
                activa=0,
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


class TestLaTarifaPactada:
    def test_la_colecistectomia_muestra_su_tarifa_propia(self, client):
        """$6.296.900 pactado, NO los $3.157.500 del cálculo por grupo."""
        d = client.get("/tarifa-liquidador/buscar?q=512101&modalidad=SOAT&pct=-5").json()
        assert d["total_pactadas"] == 1
        pact = d["resultados"][0]
        assert pact["catalogo"] == "PACTADO"
        assert pact["valor_pesos"] == 6_296_900
        assert pact["eps"] == "FAMISANAR EPS"
        assert pact["tipo_tarifa"] == "VALOR_FIJO"

    def test_lo_pactado_va_de_primero(self, client):
        """El valor autoritativo se ve antes que la referencia SOAT."""
        d = client.get("/tarifa-liquidador/buscar?q=471102&modalidad=SOAT").json()
        assert d["resultados"][0]["catalogo"] == "PACTADO"

    def test_convive_con_la_referencia_soat(self, client):
        """Se muestran los dos: lo pactado y el cálculo del Manual."""
        d = client.get("/tarifa-liquidador/buscar?q=512101&modalidad=SOAT").json()
        catalogos = {r["catalogo"] for r in d["resultados"]}
        assert "PACTADO" in catalogos
        assert "CIRUGIA_POR_GRUPO" in catalogos

    def test_no_muestra_la_tarifa_inactiva(self, client):
        """El contrato vencido de SANITAS no aparece."""
        d = client.get("/tarifa-liquidador/buscar?q=512101&modalidad=SOAT").json()
        for r in d["resultados"]:
            if r["catalogo"] == "PACTADO":
                assert r["valor_pesos"] != 9_999_999

    def test_filtra_por_eps(self, client):
        d = client.get("/tarifa-liquidador/buscar?q=512101&modalidad=SOAT&eps=FAMISANAR").json()
        assert d["total_pactadas"] == 1
        vacio = client.get("/tarifa-liquidador/buscar?q=512101&modalidad=SOAT&eps=COOSALUD").json()
        assert vacio["total_pactadas"] == 0

    def test_un_codigo_sin_contrato_no_trae_pactado(self, client):
        d = client.get("/tarifa-liquidador/buscar?q=19001&modalidad=SOAT").json()
        assert d["total_pactadas"] == 0

    def test_el_pactado_no_rompe_el_calculo_soat(self, client):
        """La referencia SOAT sigue igual que sin BD."""
        d = client.get("/tarifa-liquidador/buscar?q=471102&modalidad=SOAT&pct=-5").json()
        cir = next(r for r in d["resultados"] if r["catalogo"] == "CIRUGIA_POR_GRUPO")
        assert (
            cir["valor_pesos"] == 1_885_300
        )  # 05-10-2026: igual a la base del PC (regla de Yesid)


def _pactada(client, **params):
    r = client.get(
        "/tarifa-liquidador/buscar", params={"q": "906223", "modalidad": "SOAT", **params}
    )
    assert r.status_code == 200, r.text
    return next(x for x in r.json()["resultados"] if x["catalogo"] == "PACTADO")


class TestLaPactadaSoatPorcentajeDelAnio:
    """27-10-2026, revisión en contra (alta): con Año = 2025 la pactada «SOAT −5 %»
    se calculaba con la tabla y la UVB de 2026 y salía bajo «Valor 2025».

    CUPS 906223 → SOAT 19547, 13,62 UVB (Circular 047, pág. 11; Circular 025, pág. 9):
      - 2026: 13,62 × $12.110 = $164.938,2 → $164.900; × 95 % = $156.655 → $156.700.
      - 2025: la Circular 025 imprime $157.400, y se usa ese (decisión de Yesid del
        27-10-2026): × 95 % = $149.530 → $149.500. La cuenta con la UVB va al lado:
        13,62 × $11.552 = $157.338,24 → $157.300; × 95 % = $149.435 → $149.400.
    """

    def test_2025_con_el_valor_impreso_de_la_circular_025(self, client):
        pact = _pactada(client, anio=2025)
        assert pact["valor_pesos"] == 149_500
        assert pact["anio_del_valor"] == 2025
        assert "$157.400" in pact["formula"] and "$149.500" in pact["formula"]
        assert "$164.900" not in pact["formula"] and "$156.700" not in pact["formula"]
        assert "2025" in pact["formula"] and "Circular 025 de 2024" in pact["formula"]
        # La pantalla busca el año de la tabla en «SOAT plena NNNN».
        assert "SOAT plena 2025" in pact["formula"]

    def test_2025_dice_la_cuenta_al_lado_y_ya_no_pregunta(self, client):
        pact = _pactada(client, anio=2025)
        assert (
            "Se usa el valor impreso en la Circular 025 de 2024 (decisión del auditor del "
            "27-10-2026); la cuenta con la UVB da $149.400" in pact["formula"]
        )
        assert "decide el auditor" not in pact["formula"]
        assert pact["valor_formula"] == 149_400
        a25 = next(x for x in pact["por_anio"] if x["anio"] == 2025)
        assert a25["estado"] == "difiere_de_la_circular"
        assert a25["valor_pesos"] == 149_500
        assert a25["valor_formula"] == 149_400
        assert a25["valor_circular"] == 157_400
        assert a25["valor_circular_con_porcentaje"] == 149_500

    def test_el_otro_anio_al_lado(self, client):
        pact = _pactada(client, anio=2025)
        a26 = next(x for x in pact["por_anio"] if x["anio"] == 2026)
        assert a26["valor_pesos"] == 156_700 and a26["estado"] == "verificado"

    def test_2026_sigue_igual(self, client):
        pact = _pactada(client, anio=2026)
        assert pact["valor_pesos"] == 156_700
        assert pact["anio_del_valor"] == 2026
        assert "$164.900" in pact["formula"] and "$156.700" in pact["formula"]
        assert pact["valor_formula"] == 156_700

    def test_sin_la_tabla_2025_va_sin_cifra_con_el_porcentaje_y_la_razon(self, client, monkeypatch):
        monkeypatch.setattr(TO, "_RUTA_SOAT_2025", "/no/existe/soat_uvb_2025.json.gz")
        TO.olvidar_catalogos_soat()
        try:
            pact = _pactada(client, anio=2025)
        finally:
            TO.olvidar_catalogos_soat()
        assert pact["valor_pesos"] is None
        assert "SOAT −5 %" in pact["formula"]
        assert "no está cargada y verificada" in pact["formula"]
        assert "$156.700" not in pact["formula"] and "$164.900" not in pact["formula"]


class TestLaUreterografiaSinBaseSoat:
    """28-10-2026, decisión de Yesid («Quitárselo al 877831 (Recomendado)», P-123): el
    CUPS 877831 no lleva la base SOAT 21403 (la uretrografía 877871 sí). Una pactada
    «SOAT −5 %» de ese CUPS sale sin cifra, y dice por qué: no «aplique el porcentaje a
    la referencia SOAT de las filas de abajo», porque abajo no hay ninguna."""

    @pytest.mark.parametrize("anio", [2025, 2026])
    def test_sale_sin_cifra_y_con_la_razon(self, client, anio):
        r = client.get(
            "/tarifa-liquidador/buscar", params={"q": "877831", "modalidad": "SOAT", "anio": anio}
        )
        assert r.status_code == 200, r.text
        pact = next(x for x in r.json()["resultados"] if x.get("contrato_numero") == "C-URETERO")
        assert pact["catalogo"] == "PACTADO" and pact["valor_pesos"] is None
        assert "SOAT −5 %" in pact["formula"] and "28-10-2026" in pact["formula"]
        assert "filas de abajo" not in pact["formula"]
        assert "$192.500" not in pact["formula"] and "$183.700" not in pact["formula"]
        assert "por_anio" not in pact
        # 28-10-2026 (segunda revisión en contra): la fórmula remitía a «los valores SOAT de
        # abajo», y abajo no hay ninguno. La columna lleva la razón, no «ver la fórmula».
        assert "de abajo" not in pact["formula"], pact["formula"]
        assert "derecho a cobrar" not in pact["formula"], pact["formula"]
        assert pact["motivo_sin_cifra"] == (
            "Sin cifra: el auditor descartó la equivalencia SOAT de este CUPS."
        )
        soat = [x for x in r.json()["resultados"] if x["catalogo"] != "PACTADO"]
        assert all(x.get("valor_pesos") is None for x in soat), soat

    def test_una_pactada_con_cifra_no_lleva_motivo_sin_cifra(self, client):
        pact = _pactada(client, anio=2026)
        assert pact["valor_pesos"] is not None and pact.get("motivo_sin_cifra") is None
