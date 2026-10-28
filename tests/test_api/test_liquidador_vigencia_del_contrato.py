"""La vigencia del contrato se compara con el año del servicio, no con hoy (27-10-2026).

Revisión en contra del 27-10-2026, ahora que el liquidador deja escoger 2025. Con el
CUPS 906223 y Año = 2025:
  - un contrato que rige solo en 2026 salía «PACTADO… Es lo que el hospital tiene
    derecho a cobrar», para un servicio de 2025 en que ese contrato no existía;
  - uno que rigió todo 2025 salía «CONTRATO VENCIDO», porque se comparaba con hoy.

Regla MG-06 de Yesid: sin un contrato que cubra la fecha del servicio, nunca se llama
«pactada». El liquidador solo sabe el año del servicio, así que:
  - si la vigencia cubre todo el año → pactada;
  - si no se cruza con ese año → no aplica para ese año: sin «PACTADO» y sin cifra de
    ese año, y lo dice;
  - si lo cubre en parte → la cifra, con el aviso «el contrato rige solo desde/hasta …:
    revise la fecha del servicio»;
  - sin vigencia registrada, como antes.

Las cifras (906223 → SOAT 19547, 13,62 UVB):
  - 2025: la Circular 025 imprime $157.400 (pág. 9), y se usa ese (decisión de Yesid del
    27-10-2026). × 95 % = $149.530 → $149.500; × 92 % = $144.808 → $144.800.
  - 2026: 13,62 × $12.110 = $164.938,2 → $164.900. × 92 % = $151.708 → $151.700.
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


def _dia(a, m, d):
    return datetime(a, m, d, tzinfo=timezone.utc)


def _soat(eps, contrato, pct, desde=None, hasta=None, cups="906223"):
    return TarifaContratadaRecord(
        eps=eps,
        contrato_numero=contrato,
        codigo_cups=cups,
        descripcion="HEPATITIS B ANTICUERPO SUPERFICIE",
        valor_pactado=0.0,
        modalidad="SOAT UVB VIGENTE",
        tipo_tarifa="SOAT_PORCENTAJE",
        factor_ajuste=pct,
        vigencia_desde=desde,
        vigencia_hasta=hasta,
        activa=1,
    )


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    s.add_all(
        [
            _soat("EPS DE 2025", "C-2025", -5, _dia(2025, 1, 1), _dia(2025, 12, 31)),
            _soat("EPS DE 2026", "C-2026", -8, _dia(2026, 1, 1), _dia(2026, 12, 31)),
            _soat("EPS A MEDIAS", "C-MEDIO", -5, _dia(2025, 7, 1), _dia(2026, 6, 30)),
            _soat("EPS SIN FECHAS", "C-SIN", -5),
            # 28-10-2026: las fechas al revés (desde después de hasta).
            _soat("EPS AL REVES", "C-REVES", -5, _dia(2025, 12, 31), _dia(2025, 1, 1)),
            TarifaContratadaRecord(
                eps="EPS FIJA 2026",
                contrato_numero="F-2026",
                codigo_cups="906223",
                descripcion="HEPATITIS B ANTICUERPO SUPERFICIE",
                valor_pactado=150_000,
                modalidad="TARIFA PROPIA",
                tipo_tarifa="VALOR_FIJO",
                vigencia_desde=_dia(2026, 1, 1),
                vigencia_hasta=_dia(2026, 12, 31),
                activa=1,
            ),
            TarifaContratadaRecord(
                eps="EPS FIJA MEDIO",
                contrato_numero="F-MEDIO",
                codigo_cups="906223",
                descripcion="HEPATITIS B ANTICUERPO SUPERFICIE",
                valor_pactado=140_000,
                modalidad="TARIFA PROPIA",
                tipo_tarifa="VALOR_FIJO",
                vigencia_desde=_dia(2025, 7, 1),
                vigencia_hasta=_dia(2026, 6, 30),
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


def _buscar(client, anio):
    r = client.get(
        "/tarifa-liquidador/buscar", params={"q": "906223", "modalidad": "SOAT", "anio": anio}
    )
    assert r.status_code == 200, r.text
    return r.json()


def _del_contrato(d, contrato):
    return next(r for r in d["resultados"] if r.get("contrato_numero") == contrato)


class TestUnContratoDe2025:
    def test_pedido_2025_es_pactado(self, client):
        """Antes salía «CONTRATO VENCIDO» porque se comparaba con hoy."""
        fila = _del_contrato(_buscar(client, 2025), "C-2025")
        assert fila["catalogo"] == "PACTADO"
        assert fila["vigencia_del_contrato"] == "todo_el_anio"
        assert fila["valor_pesos"] == 149_500
        assert fila["anio_del_valor"] == 2025
        assert "derecho a cobrar" in fila["formula"]

    def test_pedido_2026_no_aplica(self, client):
        fila = _del_contrato(_buscar(client, 2026), "C-2025")
        assert fila["catalogo"] == "CONTRATO_VENCIDO"
        assert fila["vigencia_del_contrato"] == "fuera_del_anio"
        assert fila["valor_pesos"] is None and fila["anio_del_valor"] is None
        assert "31-12-2025" in fila["formula"] and "2026" in fila["formula"]
        assert "derecho a cobrar" not in fila["formula"]

    def test_la_columna_de_2025_si_es_del_contrato(self, client):
        """El valor de 2025 va en `por_anio`, con la marca de que el contrato lo cubre."""
        fila = _del_contrato(_buscar(client, 2026), "C-2025")
        a25 = next(a for a in fila["por_anio"] if a["anio"] == 2025)
        a26 = next(a for a in fila["por_anio"] if a["anio"] == 2026)
        assert a25["vigencia_del_contrato"] == "todo_el_anio" and a25["valor_pesos"] == 149_500
        assert a26["vigencia_del_contrato"] == "fuera_del_anio"


class TestUnContratoDe2026:
    def test_pedido_2025_no_se_llama_pactado(self, client):
        """Antes: «PACTADO… derecho a cobrar», con $149.400, para un servicio de 2025."""
        d = _buscar(client, 2025)
        fila = _del_contrato(d, "C-2026")
        assert fila["catalogo"] == "CONTRATO_NO_VIGENTE"
        assert fila["catalogo"] != "PACTADO"
        assert fila["vigencia_del_contrato"] == "fuera_del_anio"
        assert fila["valor_pesos"] is None
        assert "01-01-2026" in fila["formula"] and "2025" in fila["formula"]
        assert "derecho a cobrar" not in fila["formula"]
        assert "C-2026" not in [r.get("contrato_numero") for r in d["resultados"][:3]]

    def test_pedido_2026_es_pactado(self, client):
        fila = _del_contrato(_buscar(client, 2026), "C-2026")
        assert fila["catalogo"] == "PACTADO"
        assert fila["valor_pesos"] == 151_700
        assert fila["anio_del_valor"] == 2026

    def test_la_vigencia_va_en_campos(self, client):
        fila = _del_contrato(_buscar(client, 2025), "C-2026")
        assert fila["vigencia_desde"] == "2026-01-01"
        assert fila["vigencia_hasta"] == "2026-12-31"

    def test_el_de_valor_fijo_tampoco(self, client):
        """Un valor fijo de un contrato de 2026 no es lo pactado para un servicio de
        2025: sin cifra de ese año; el valor del contrato se dice en el texto."""
        fila = _del_contrato(_buscar(client, 2025), "F-2026")
        assert fila["catalogo"] == "CONTRATO_NO_VIGENTE"
        assert fila["valor_pesos"] is None
        assert "$150.000" in fila["formula"]
        fila26 = _del_contrato(_buscar(client, 2026), "F-2026")
        assert fila26["catalogo"] == "PACTADO" and fila26["valor_pesos"] == 150_000
        assert fila26["anio_del_valor"] == 2026


class TestUnContratoQueCubreParteDelAnio:
    def test_pedido_2025_avisa_desde_cuando(self, client):
        fila = _del_contrato(_buscar(client, 2025), "C-MEDIO")
        assert fila["catalogo"] == "PACTADO"
        assert fila["vigencia_del_contrato"] == "parte_del_anio"
        assert fila["valor_pesos"] == 149_500
        aviso = "el contrato rige solo desde el 01-07-2025: revise la fecha del servicio"
        assert fila["aviso_vigencia"] == aviso
        # 28-10-2026: una sola vez por fila. La pantalla lo pone junto a la cifra; la
        # fórmula (la descripción de la fila) ya no lo repite.
        assert "rige solo" not in fila["formula"], fila["formula"]
        assert "derecho a cobrar" in fila["formula"]

    def test_pedido_2026_avisa_hasta_cuando(self, client):
        fila = _del_contrato(_buscar(client, 2026), "C-MEDIO")
        aviso = "el contrato rige solo hasta el 30-06-2026: revise la fecha del servicio"
        assert fila["aviso_vigencia"] == aviso
        assert "rige solo" not in fila["formula"], fila["formula"]


class TestSinVigenciaRegistrada:
    @pytest.mark.parametrize("anio,valor", [(2025, 149_500), (2026, 156_700)])
    def test_como_antes(self, client, anio, valor):
        fila = _del_contrato(_buscar(client, anio), "C-SIN")
        assert fila["catalogo"] == "PACTADO"
        assert fila["vigencia_del_contrato"] == "sin_vigencia"
        assert fila["valor_pesos"] == valor
        assert fila["aviso_vigencia"] is None
        assert fila["vigencia_desde"] is None and fila["vigencia_hasta"] is None


class TestLosConteos:
    def test_solo_se_cuentan_como_pactadas_las_que_cubren_el_anio(self, client):
        d = _buscar(client, 2025)
        pactadas = {r["contrato_numero"] for r in d["resultados"] if r["catalogo"] == "PACTADO"}
        assert pactadas == {"C-2025", "C-MEDIO", "C-SIN", "F-MEDIO"}
        assert d["total_pactadas"] == 4
        assert d["total_contratos_no_vigentes"] == 2
        assert d["total_contratos_vencidos"] == 0
        assert d["total_contratos_fechas_al_reves"] == 1


class TestLasFechasAlReves:
    """28-10-2026, revisión en contra. Un contrato cargado desde el 31-12-2025 hasta el
    01-01-2025 no cubre ningún día. Antes, con Año = 2025 salía «PACTADO» en $149.500
    («rige solo del 31-12-2025 al 01-01-2025: revise la fecha del servicio»), y con
    2026, «CONTRATO VENCIDO» con $149.500 en su columna 2025. Lo que hay que revisar
    es el contrato, no la fecha del servicio: sin cifra en ninguna columna."""

    @pytest.mark.parametrize("anio", [2025, 2026])
    def test_avisa_y_no_lo_llama_pactado_ni_vencido(self, client, anio):
        fila = _del_contrato(_buscar(client, anio), "C-REVES")
        assert fila["catalogo"] == "CONTRATO_FECHAS_AL_REVES"
        assert fila["vigencia_del_contrato"] == "fechas_al_reves"
        assert fila["aviso_vigencia"] == (
            "las fechas del contrato están al revés: revise el contrato"
        )
        assert fila["valor_pesos"] is None and fila["anio_del_valor"] is None
        formula = fila["formula"]
        assert "derecho a cobrar" not in formula and "venció" not in formula, formula
        assert "revise la fecha del servicio" not in formula, formula
        # 28-10-2026 (segunda revisión en contra): el aviso va una sola vez por fila, en
        # `aviso_vigencia` (la pantalla lo pone en la columna del año); no en la fórmula.
        assert "al revés" not in formula, formula
        assert "no cubre ningún día" in formula, formula
        assert "$" not in formula, formula

    @pytest.mark.parametrize("anio", [2025, 2026])
    def test_sin_cifra_en_ninguna_columna(self, client, anio):
        fila = _del_contrato(_buscar(client, anio), "C-REVES")
        for a in fila["por_anio"]:
            assert a["vigencia_del_contrato"] == "fechas_al_reves", a
            assert a["valor_pesos"] is None and a["valor_formula"] is None, a
            assert a["valor_circular_con_porcentaje"] is None, a
            # 28-10-2026 (segunda revisión en contra): la fórmula, la nota y el valor
            # impreso seguían con cifras («… → $149.500», «imprime $157.400»).
            assert a["formula"] is None and a["nota"] is None, a
            assert a["valor_circular"] is None and a["uvb"] is None, a
            assert "$" not in str(a), a

    @pytest.mark.parametrize("anio", [2025, 2026])
    def test_el_de_valor_fijo_al_reves_tampoco_lleva_cifras(self, client, db_session, anio):
        db_session.add(
            TarifaContratadaRecord(
                eps="EPS FIJA AL REVES",
                contrato_numero="F-REVES",
                codigo_cups="906223",
                descripcion="HEPATITIS B ANTICUERPO SUPERFICIE",
                valor_pactado=150_000,
                modalidad="TARIFA PROPIA",
                tipo_tarifa="VALOR_FIJO",
                vigencia_desde=_dia(2026, 12, 31),
                vigencia_hasta=_dia(2026, 1, 1),
                activa=1,
            )
        )
        db_session.commit()
        fila = _del_contrato(_buscar(client, anio), "F-REVES")
        assert fila["catalogo"] == "CONTRATO_FECHAS_AL_REVES" and fila["valor_pesos"] is None
        assert "$" not in fila["formula"] and "al revés" not in fila["formula"], fila
        for a in fila["por_anio"]:
            assert a["valor_pesos"] is None and "$" not in str(a), a

    def test_el_mismo_dia_no_esta_al_reves(self, client, db_session):
        """Un contrato de un solo día (desde = hasta) es válido."""
        db_session.add(_soat("EPS UN DIA", "C-DIA", -5, _dia(2025, 3, 3), _dia(2025, 3, 3)))
        db_session.commit()
        fila = _del_contrato(_buscar(client, 2025), "C-DIA")
        assert fila["catalogo"] == "PACTADO"
        assert fila["vigencia_del_contrato"] == "parte_del_anio"


class TestElValorFijoPorAnio:
    """28-10-2026, revisión en contra. La pactada de valor fijo no traía `por_anio`, y
    la pantalla dejaba «—» en la otra columna, con el texto «el contrato no trae una
    cifra para ese año», aunque el contrato fija $150.000 para todo 2026. Ahora trae la
    cifra de cada año que el contrato cubre, y la marca de los que no cubre."""

    def test_un_valor_fijo_de_2026_pedido_2025_trae_la_cifra_de_2026(self, client):
        fila = _del_contrato(_buscar(client, 2025), "F-2026")
        assert fila["catalogo"] == "CONTRATO_NO_VIGENTE" and fila["valor_pesos"] is None
        a25 = next(a for a in fila["por_anio"] if a["anio"] == 2025)
        a26 = next(a for a in fila["por_anio"] if a["anio"] == 2026)
        assert a25["vigencia_del_contrato"] == "fuera_del_anio" and a25["valor_pesos"] is None
        assert a26["vigencia_del_contrato"] == "todo_el_anio" and a26["valor_pesos"] == 150_000

    def test_pedido_2026_la_columna_2025_dice_que_no_lo_cubre(self, client):
        fila = _del_contrato(_buscar(client, 2026), "F-2026")
        assert fila["catalogo"] == "PACTADO" and fila["valor_pesos"] == 150_000
        a25 = next(a for a in fila["por_anio"] if a["anio"] == 2025)
        assert a25["vigencia_del_contrato"] == "fuera_del_anio" and a25["valor_pesos"] is None

    def test_el_que_cubre_parte_de_los_dos_anios(self, client):
        fila = _del_contrato(_buscar(client, 2025), "F-MEDIO")
        assert fila["catalogo"] == "PACTADO" and fila["valor_pesos"] == 140_000
        for a in fila["por_anio"]:
            assert a["valor_pesos"] == 140_000 and a["vigencia_del_contrato"] == "parte_del_anio"


class TestSinLaTabla2025:
    """28-10-2026, revisión en contra: sin la tabla 2025, la pactada de 2025 decía «el valor
    de 2026 va en su columna» aunque el contrato no cubriera 2026, y esa columna decía «el
    contrato no cubre un servicio prestado en 2026». Solo se remite a la columna del año
    que el contrato cubre."""

    @pytest.fixture
    def sin_2025(self, monkeypatch):
        from app.services import tarifas_oficiales as TO

        monkeypatch.setattr(TO, "_RUTA_SOAT_2025", "/no/existe/soat_uvb_2025.json.gz")
        TO.olvidar_catalogos_soat()
        yield
        monkeypatch.undo()
        TO.olvidar_catalogos_soat()

    def test_el_de_2025_no_remite_a_la_columna_de_2026(self, client, sin_2025):
        fila = _del_contrato(_buscar(client, 2025), "C-2025")
        assert fila["valor_pesos"] is None
        assert "no está cargada y verificada" in fila["formula"]
        assert "el valor de 2026 va en su columna" not in fila["formula"], fila["formula"]

    def test_el_de_medio_anio_si(self, client, sin_2025):
        fila = _del_contrato(_buscar(client, 2025), "C-MEDIO")
        assert "el valor de 2026 va en su columna" in fila["formula"], fila["formula"]
