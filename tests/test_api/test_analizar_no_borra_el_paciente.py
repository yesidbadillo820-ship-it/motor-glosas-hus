"""Analizar no le borra el paciente a la glosa guardada (10-11-2026).

Yesid: «dale, arregle … lo del paciente». Al reutilizar una glosa que ya estaba
(misma factura, código, etapa y CUPS), /analizar le ponía el paciente del
análisis. Cuando el análisis no sabe quién es, ese dato es un relleno: el texto
fijo dice «N/A» y la IA, «PACIENTE NO IDENTIFICADO EN LOS SOPORTES». Con datos
ficticios, una glosa con «JUAN FICTICIO PRUEBA» quedaba así
(`bitacora/2026-11-10_1150_prueba-y-error-de-analizar-glosa.md`).

Corre la ruta de verdad, con la IA reemplazada por un texto fijo. Todo es ficticio.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_utc
from app.database import Base, get_db
from app.models.db import GlosaRecord, UsuarioRecord
from app.services.glosa_service import (
    PACIENTE_SIN_IDENTIFICAR,
    es_paciente_de_relleno,
    paciente_a_guardar,
    paciente_de_la_ficha,
)

FACTURA = "HUS0009200001"
TEXTO = "AU0601 - AUTORIZACION - CUPS 890201 - CONSULTA - Valor objetado: $ 804.000"
NOMBRE = "JUAN FICTICIO PRUEBA"


class TestLaRegla:
    @pytest.mark.parametrize(
        "relleno",
        [
            "",
            None,
            "N/A",
            "N/A (PLANTILLA)",
            "NO IDENTIFICADO",
            PACIENTE_SIN_IDENTIFICAR,
            "Paciente identificado en expediente",
        ],
    )
    def test_lo_que_es_relleno(self, relleno):
        assert es_paciente_de_relleno(relleno)
        assert paciente_a_guardar(relleno, NOMBRE) == NOMBRE

    def test_un_nombre_no_es_relleno(self):
        assert not es_paciente_de_relleno(NOMBRE)

    def test_un_nombre_del_analisis_se_sigue_guardando(self):
        assert paciente_a_guardar("MARIA FICTICIA", NOMBRE) == "MARIA FICTICIA"
        assert paciente_a_guardar("MARIA FICTICIA", "N/A") == "MARIA FICTICIA"

    def test_sin_nombre_en_la_glosa_queda_como_antes(self):
        assert paciente_a_guardar("N/A", None) == "N/A"
        assert paciente_a_guardar("N/A", "") == "N/A"
        assert paciente_a_guardar(PACIENTE_SIN_IDENTIFICAR, "N/A") == PACIENTE_SIN_IDENTIFICAR

    def test_el_de_la_ficha_solo_lo_ve_quien_puede_ver_al_paciente(self):
        """02-12-2026: la cabecera de Analizar dice el paciente de la ficha cuando los
        soportes no lo nombran, con la regla de la Bandeja (E00, Ley 1581 de 2012)."""
        from types import SimpleNamespace

        g = SimpleNamespace(
            paciente=NOMBRE + " CC 1098765432", auditor_email="duena@ejemplo.test", gestor_nombre=""
        )
        coordinacion = SimpleNamespace(rol="COORDINADOR", email="c@ejemplo.test", nombre="C")
        duena = SimpleNamespace(rol="AUDITOR", email="duena@ejemplo.test", nombre="D")
        consulta = SimpleNamespace(rol="VIEWER", email="v@ejemplo.test", nombre="V")
        otro_gestor = SimpleNamespace(rol="AUDITOR", email="otro@ejemplo.test", nombre="O")

        visto = paciente_de_la_ficha(PACIENTE_SIN_IDENTIFICAR, g, coordinacion)
        assert visto.startswith(NOMBRE) and "1098765432" not in visto  # la cédula, tapada
        assert paciente_de_la_ficha("N/A", g, duena) == visto
        assert paciente_de_la_ficha(PACIENTE_SIN_IDENTIFICAR, g, consulta) is None
        assert paciente_de_la_ficha(PACIENTE_SIN_IDENTIFICAR, g, otro_gestor) is None
        # Si el análisis trajo un nombre, o la ficha no tiene uno de verdad, no hace falta.
        assert paciente_de_la_ficha("MARIA FICTICIA", g, coordinacion) is None
        sin_nombre = SimpleNamespace(paciente="N/A", auditor_email="", gestor_nombre="")
        assert paciente_de_la_ficha(PACIENTE_SIN_IDENTIFICAR, sin_nombre, coordinacion) is None


# ─── La ruta de verdad ──────────────────────────────────────────────────────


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
def paciente_de_la_ia():
    """Lo que la IA de prueba dice del paciente («» = no lo dice)."""
    return {"nombre": ""}


@pytest.fixture
def client(db_session, monkeypatch, paciente_de_la_ia):
    from app.api.deps import get_auditor_o_superior, get_usuario_actual
    from app.api.routers import analizar as am
    import app.api.routers.glosas as glosas_mod
    from app.main import app
    from app.services import resultados_analisis as res
    from app.services.glosa_service import GlosaService

    async def _ia(self, system, user, eps="", codigo="", **kw):
        nombre = paciente_de_la_ia["nombre"]
        return (
            (f"<paciente>{nombre}</paciente>" if nombre else "")
            + "<argumento>LA ESE HUS NO ACEPTA LA GLOSA AU0601 PORQUE EL SERVICIO SE PRESTÓ "
            "CON LA AUTORIZACIÓN NÚMERO 123 VIGENTE. SE SOLICITA EL LEVANTAMIENTO TOTAL."
            "</argumento>",
            "prueba/fija",
        )

    async def _sin_cupo():
        return None

    monkeypatch.setattr(GlosaService, "_llamar_ia", _ia)
    usuario = UsuarioRecord(id=1, email="gestor@ejemplo.test", nombre="G", rol="ADMIN", activo=1)
    res._vaciar_para_pruebas()
    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    app.dependency_overrides[get_auditor_o_superior] = lambda: usuario
    app.dependency_overrides[glosas_mod._consumir_cupo_ia] = _sin_cupo
    app.dependency_overrides[am.get_glosa_service] = lambda: GlosaService(
        groq_api_key=None, anthropic_api_key=None
    )
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    res._vaciar_para_pruebas()


def _guardada(db_session, **campos) -> GlosaRecord:
    base = dict(
        eps="COOSALUD",
        codigo_glosa="AU0601",
        valor_objetado=804_000,
        valor_aceptado=0,
        etapa="RESPUESTA",
        estado="PENDIENTE",
        factura=FACTURA,
        cups_servicio="890201",
        texto_glosa_original=TEXTO,
        paciente=NOMBRE,
        creado_en=ahora_utc(),
    )
    base.update(campos)
    g = GlosaRecord(**base)
    db_session.add(g)
    db_session.commit()
    db_session.refresh(g)
    return g


def _analizar(client, **campos):
    datos = dict(
        eps="COOSALUD",
        etapa="RESPUESTA",
        valor_aceptado="0",
        tabla_excel=TEXTO + " - SIN AUTORIZACION",
        numero_factura=FACTURA,
        modo_respuesta="defender",
    )
    datos.update(campos)
    r = client.post("/analizar", data=datos)
    assert r.status_code == 200, r.text[:300]
    return r


def _la_unica(db_session) -> GlosaRecord:
    db_session.expire_all()
    filas = db_session.query(GlosaRecord).all()
    assert len(filas) == 1, "debía reutilizar la glosa guardada"
    return filas[0]


class TestLaRutaDeVerdad:
    def test_la_ia_que_no_sabe_el_paciente_no_lo_borra(self, client, db_session):
        _guardada(db_session)
        _analizar(client)
        g = _la_unica(db_session)
        assert g.modelo_ia == "prueba/fija"
        assert g.paciente == NOMBRE  # antes: «PACIENTE NO IDENTIFICADO EN LOS SOPORTES»

    def test_el_texto_fijo_no_lo_borra(self, client, db_session):
        _guardada(db_session, etapa="RATIFICACION")
        _analizar(client, etapa="RATIFICACION")
        g = _la_unica(db_session)
        assert g.modelo_ia == "texto_fijo"
        assert g.paciente == NOMBRE  # antes: «N/A»

    def test_el_nombre_que_saca_la_ia_si_se_guarda(self, client, db_session, paciente_de_la_ia):
        paciente_de_la_ia["nombre"] = "MARIA FICTICIA"
        _guardada(db_session, paciente="N/A")
        _analizar(client)
        assert _la_unica(db_session).paciente == "MARIA FICTICIA"

    def test_la_cabecera_recibe_el_paciente_de_la_ficha(self, client, db_session):
        """02-12-2026: la cabecera decía «Paciente: no identificado en los soportes»
        con el nombre en la ficha. La respuesta trae ahora el de la ficha."""
        _guardada(db_session)
        d = _analizar(client).json()
        assert es_paciente_de_relleno(d["paciente"])
        assert d["paciente_de_la_ficha"] == NOMBRE

    def test_con_el_nombre_de_la_ia_no_va_el_de_la_ficha(
        self, client, db_session, paciente_de_la_ia
    ):
        paciente_de_la_ia["nombre"] = "MARIA FICTICIA"
        _guardada(db_session)
        assert _analizar(client).json()["paciente_de_la_ficha"] is None
