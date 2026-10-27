"""El liquidador dice lo que cuesta, con la misma cuenta y la misma fuente del dictamen.

27-10-2026. Yesid pidió trabajar la pantalla «Consulta Normativa y Liquidador de
Tarifas». La revisión encontró, comprobado:

- una tarifa pactada «SOAT −5 %» salía en $0, resaltada como «lo que el hospital
  tiene derecho a cobrar», y la de un contrato vencido salía como pactada;
- de las 84 tarifas propias escritas a mano, 76 salían recalculadas con el SMDLV
  aproximado y no con el valor oficial de la Resolución, que es el que usa el
  dictamen (hasta $6.900 de diferencia); la cardioversión salía dos veces;
- la fórmula mostrada («(1 + -5.0/100)») no reproducía la cifra;
- al buscar el SOAT 21102 salía también la iridotomía 121102;
- el 890302 salía con la descripción de otro CUPS y las filas de la Res. 283 no
  decían de qué resolución eran.

Nada de esto pide una decisión: se reutiliza lo que ya usa el dictamen
(`pactado_soat`, `base_soat_2026_de_un_cups`, el valor oficial de la tupla) y se
aplica MG-06 (con el contrato vencido, nunca se llama «pactada»).
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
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
                codigo_cups="873420",
                descripcion="RADIOGRAFIA DE RODILLA",
                valor_pactado=0.0,
                modalidad="SOAT UVB VIGENTE",
                tipo_tarifa="SOAT_PORCENTAJE",
                factor_ajuste=-5,
                activa=1,
            ),
            TarifaContratadaRecord(
                eps="FAMISANAR EPS",
                contrato_numero="S-13-1-03-1-04958",
                codigo_cups="890202",
                descripcion="CONSULTA DE PRIMERA VEZ",
                valor_pactado=0.0,
                modalidad="SOAT UVB VIGENTE",
                tipo_tarifa="SOAT_PORCENTAJE",
                factor_ajuste=-5,
                activa=1,
            ),
            TarifaContratadaRecord(
                eps="COOSALUD EPS",
                contrato_numero="VIEJO-2020",
                codigo_cups="19001",
                descripcion="HEMOGRAMA",
                valor_pactado=58_000,
                modalidad="TARIFA PROPIA",
                tipo_tarifa="VALOR_FIJO",
                vigencia_desde=datetime(2020, 1, 1, tzinfo=timezone.utc),
                vigencia_hasta=datetime(2021, 12, 31, tzinfo=timezone.utc),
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
        id=1, email="a@b.c", rol="AUDITOR", activo=1, nombre="X"
    )
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _buscar(client, **params):
    r = client.get("/tarifa-liquidador/buscar", params=params)
    assert r.status_code == 200, r.text
    return r.json()


class TestLoPactado:
    def test_el_soat_menos_5_no_sale_en_cero(self, client):
        d = _buscar(client, q="873420", modalidad="SOAT")
        pact = next(r for r in d["resultados"] if r["catalogo"] == "PACTADO")
        # 8,25 UVB × $12.110 = $99.907,5 → $99.900; × 95 % = $94.905 → $94.900.
        assert pact["valor_pesos"] == 94_900
        assert pact["factor_texto"] == "SOAT −5 %"
        assert "$99.900" in pact["formula"] and "$94.900" in pact["formula"]

    def test_sin_una_sola_equivalencia_soat_no_se_inventa_la_cifra(self, client):
        d = _buscar(client, q="890202", modalidad="SOAT")
        pact = next(r for r in d["resultados"] if r["catalogo"] == "PACTADO")
        assert pact["valor_pesos"] is None
        assert "SOAT −5 %" in pact["formula"]

    def test_el_contrato_vencido_no_se_llama_pactado(self, client):
        d = _buscar(client, q="19001", modalidad="SOAT")
        assert d["total_pactadas"] == 0
        viejo = next(r for r in d["resultados"] if r.get("contrato_numero") == "VIEJO-2020")
        assert viejo["catalogo"] == "CONTRATO_VENCIDO"
        assert "derecho a cobrar" not in viejo["formula"]
        assert "31-12-2021" in viejo["formula"]
        assert d["resultados"][0]["catalogo"] != "CONTRATO_VENCIDO"


class TestLasPropias:
    def test_sale_el_valor_oficial_de_la_resolucion(self, client):
        d = _buscar(client, q="890202H1", modalidad="PROPIA")
        fila = next(r for r in d["resultados"] if r["codigo"] == "890202H1")
        assert fila["valor_pesos"] == 109_000  # Res. 124/2026; 1,86 × 58.375 daría 108.600
        assert "Resolución 124 de 2026" in fila["norma"]
        assert "RES_124_2026" not in fila["norma"]

    def test_la_cardioversion_sale_una_vez(self, client):
        d = _buscar(
            client, q="cardioversion electrica a torax cerrado electiva", modalidad="PROPIA"
        )
        valores = [
            r["valor_pesos"]
            for r in d["resultados"]
            if r["catalogo"] == "PROPIA_HUS" and r["codigo"].startswith("996101")
        ]
        assert valores == [836_200]

    def test_el_890302_con_su_descripcion(self, client):
        d = _buscar(client, q="890302", modalidad="PROPIA")
        fila = next(r for r in d["resultados"] if r["codigo"] == "890302")
        assert "PRIMERA VEZ" not in fila["descripcion"].upper()

    def test_la_res_283_se_nombra(self, client):
        d = _buscar(client, q="012101", modalidad="PROPIA")
        fila = next(r for r in d["resultados"] if r["codigo"] == "012101")
        assert "Resolución 283 de 2026" in fila["norma"]


class TestLaCuentaYLaBusqueda:
    def test_la_formula_reproduce_la_cifra(self, client):
        d = _buscar(client, q="21102", modalidad="SOAT", pct=-5)
        fila = next(r for r in d["resultados"] if r["codigo"] == "21102")
        assert fila["valor_pesos"] == 94_900
        assert "(1 +" not in fila["formula"]
        assert "$99.900" in fila["formula"] and "$94.900" in fila["formula"]

    def test_el_codigo_se_busca_por_el_principio(self, client):
        d = _buscar(client, q="21102", modalidad="AMBOS")
        assert not any(r["codigo"] == "121102" for r in d["resultados"])
        assert any(r["codigo"] == "21102" for r in d["resultados"])


def test_la_nota_de_la_cirugia_no_dice_que_las_lineas_suman_el_total():
    """471102 con −5 %: las líneas suman $1.885.500 y el total es $1.885.300. El
    total es el bueno (regla del 05-10, base de FAMISANAR); la nota decía «es la
    suma de los cinco componentes»."""
    from app.services.liquidador_cirugias import liquidar_cirugia

    cir = liquidar_cirugia("471102", -5, 2026)
    assert cir["total_pesos"] == 1_885_300
    assert "ES LA SUMA" not in cir["nota"].upper()
    assert "SUMA DE LAS UVB" in cir["nota"].upper()
    assert "SOBRE LA UVB" not in cir["nota"].upper()
