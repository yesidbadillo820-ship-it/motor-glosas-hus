"""P-120 (G-73, 09-12-2026): en el liquidador manda la malla.

Lo pactado «SOAT ± %» salía solo de la tabla de tarifas que se carga por Excel, sin
mirar la malla contractual. Yesid, el 09-12-2026: «R: de acuerdo con las 54»; lo
propuesto era «Manda la malla (como MG-28), y la casilla «Entidad» llena sola el
porcentaje del contrato vigente; si la tabla dice otra cosa, se avisa».

Las cifras: CUPS 906223 → SOAT 19547, $164.900 en 2026 (Circular 047). Con −5 %:
$156.655 → $156.700; con −10 %: $148.410 → $148.400.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_usuario_actual
from app.database import Base, get_db
from app.models.db import TarifaContratadaRecord, UsuarioRecord
from app.services.ficha_liquidador import porcentaje_del_contrato

HOY = date(2026, 12, 9)


class TestElPorcentajeDeLaMalla:
    def test_famisanar_soat_uvb_menos_5(self):
        d = porcentaje_del_contrato("FAMISANAR", 2026, hoy=HOY)
        assert d["pct"] == -5.0
        assert d["contrato"] == "S13103104958"
        assert "vigente del 15-04-2026 al 14-04-2027" in d["nota"]

    def test_mixta_dice_que_lo_demas_va_con_las_propias(self):
        d = porcentaje_del_contrato("COOSALUD EPS", 2026, hoy=HOY)
        assert d["pct"] == -15.0
        assert "tarifas institucionales o propias" in d["nota"]

    def test_un_anio_pasado_mira_el_31_de_diciembre(self):
        d = porcentaje_del_contrato("NUEVA EPS", 2025, hoy=HOY)
        assert d["pct"] == -20.0 and d["dia"] == "2025-12-31"

    def test_sin_contrato_ese_anio_no_hay_porcentaje(self):
        d = porcentaje_del_contrato("FAMISANAR", 2025, hoy=HOY)
        assert d["pct"] is None
        assert "no tiene un contrato" in d["nota"]

    def test_el_soat_en_salarios_minimos_no_se_llena(self):
        """El Dispensario terminó el 30-07-2026: en 2026 rigió solo ese, y pacta el SOAT
        en SMLV; el liquidador liquida con la UVB."""
        d = porcentaje_del_contrato("DISPENSARIO MEDICO", 2026, hoy=HOY)
        assert d["pct"] is None and d["contrato"] == "440-DIGSA/DMBUG-2025"
        assert "salarios mínimos (SMLV)" in d["nota"]

    def test_tarifas_pactadas_no_son_un_porcentaje(self):
        d = porcentaje_del_contrato("COLMENA", 2026, hoy=HOY)
        assert d["pct"] is None and "no es un porcentaje sobre el SOAT" in d["nota"]

    def test_una_entidad_que_no_esta_en_la_malla(self):
        assert porcentaje_del_contrato("EPS DE PRUEBA", 2026, hoy=HOY)["pct"] is None


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    s.add_all(
        [
            # La tabla dice −10 %; la malla de FAMISANAR, −5 %.
            TarifaContratadaRecord(
                eps="FAMISANAR EPS",
                contrato_numero="S-13-1-03-1-04958",
                codigo_cups="906223",
                descripcion="HEPATITIS B ANTICUERPO SUPERFICIE",
                valor_pactado=0.0,
                modalidad="SOAT UVB VIGENTE",
                tipo_tarifa="SOAT_PORCENTAJE",
                factor_ajuste=-10,
                activa=1,
            ),
            # Una entidad que la malla no tiene: manda la tabla, como antes.
            TarifaContratadaRecord(
                eps="EPS DE PRUEBA",
                contrato_numero="C-PRUEBA",
                codigo_cups="906223",
                descripcion="HEPATITIS B ANTICUERPO SUPERFICIE",
                valor_pactado=0.0,
                modalidad="SOAT UVB VIGENTE",
                tipo_tarifa="SOAT_PORCENTAJE",
                factor_ajuste=-10,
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


def _pactadas(client, **params) -> dict:
    r = client.get(
        "/tarifa-liquidador/buscar",
        params={"q": "906223", "modalidad": "SOAT", "anio": 2026, **params},
    )
    assert r.status_code == 200, r.text
    return {x["eps"]: x for x in r.json()["resultados"] if x["catalogo"] == "PACTADO"}


class TestLoPactadoDelLiquidador:
    def test_manda_la_malla_y_se_avisa(self, client):
        fam = _pactadas(client)["FAMISANAR EPS"]
        assert fam["valor_pesos"] == 156_700  # −5 % de la malla, no −10 % de la tabla
        assert fam["aviso_porcentaje"] == (
            "La tabla de tarifas cargada dice SOAT −10 % y la malla, SOAT −5 % (contrato "
            "S13103104958): manda la malla."
        )
        assert "manda la malla" in fam["formula"]

    def test_sin_la_entidad_en_la_malla_manda_la_tabla(self, client):
        otra = _pactadas(client)["EPS DE PRUEBA"]
        assert otra["valor_pesos"] == 148_400  # −10 % de la tabla
        assert otra["aviso_porcentaje"] is None

    def test_la_entidad_filtra_lo_pactado(self, client):
        assert set(_pactadas(client, eps="FAMISANAR")) == {"FAMISANAR EPS"}

    def test_la_ruta_del_porcentaje(self, client):
        r = client.get(
            "/tarifa-liquidador/porcentaje-del-contrato", params={"eps": "FAMISANAR", "anio": 2026}
        )
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["pct"] == -5.0 and d["contrato"] == "S13103104958"

    def test_la_ruta_de_las_entidades(self, client):
        r = client.get("/tarifa-liquidador/entidades")
        assert r.status_code == 200
        assert "FAMISANAR" in r.json()["entidades"]


class TestLaPantalla:
    HTML = Path("static/index.html").read_text(encoding="utf-8")

    def test_la_casilla_entidad_con_las_de_la_malla(self):
        assert 'id="liq-eps"' in self.HTML and 'list="liq-eps-lista"' in self.HTML
        assert "fetch('/tarifa-liquidador/entidades'" in self.HTML

    def test_la_entidad_llena_el_porcentaje(self):
        i = self.HTML.index("async function liqEntidadCambio(")
        cuerpo = self.HTML[i : i + 2500]
        assert "/tarifa-liquidador/porcentaje-del-contrato?eps=" in cuerpo
        assert "document.getElementById('liq-pct').value = String(d.pct)" in cuerpo
        assert "El % contractual no se cambió." in cuerpo

    def test_la_busqueda_lleva_la_entidad_y_muestra_el_aviso(self):
        assert "url += '&eps=' + encodeURIComponent(epsLiq)" in self.HTML
        assert "r.aviso_porcentaje" in self.HTML
