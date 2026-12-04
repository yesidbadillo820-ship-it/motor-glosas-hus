"""Cada análisis deja en el registro cuánto tardó cada parte (03-12-2026).

El 01-12-2026 «⚡ Analizar todos» iba a 1,6 minutos por análisis y nadie podía decir en
qué se iba el tiempo: el motor no lo anotaba. Ahora cada análisis deja un renglón
`[TIEMPOS] total=… soportes=… ia=…` en `data\\servidor.log`, y
`tools\\MEDIR_TIEMPOS_DE_ANALIZAR.cmd` los lee.
"""

from __future__ import annotations

import asyncio
import logging
import re

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import UsuarioRecord
from app.services import tiempos_del_analisis as tiempos


class _Reloj:
    def __init__(self):
        self.ahora = 100.0

    def __call__(self) -> float:
        return self.ahora

    def pasan(self, segundos: float) -> None:
        self.ahora += segundos


class TestElCronometro:
    def test_cada_parte_es_lo_que_paso_desde_la_marca_anterior(self):
        reloj = _Reloj()
        c = tiempos.Cronometro(reloj)
        reloj.pasan(0.2)
        c.tramo("revisar")
        reloj.pasan(41.3)
        c.tramo("soportes")
        reloj.pasan(33.9)
        c.tramo("ia")
        assert c.tramos == pytest.approx({"revisar": 0.2, "soportes": 41.3, "ia": 33.9})
        assert c.total() == pytest.approx(75.4)

    def test_el_renglon_va_en_el_orden_del_analisis(self):
        reloj = _Reloj()
        c = tiempos.Cronometro(reloj)
        for nombre, segundos in (("ia", 33.94), ("soportes", 41.26), ("revisar", 0.04)):
            reloj.pasan(segundos)
            c.tramo(nombre)
        assert c.renglon() == "[TIEMPOS] total=75.2s revisar=0.0s soportes=41.3s ia=33.9s"

    def test_una_parte_marcada_dos_veces_se_suma(self):
        reloj = _Reloj()
        c = tiempos.Cronometro(reloj)
        reloj.pasan(1.0)
        c.tramo("ia")
        reloj.pasan(2.5)
        c.tramo("ia")
        assert c.renglon() == "[TIEMPOS] total=3.5s ia=3.5s"

    def test_una_parte_que_no_esta_en_la_lista_sale_al_final(self):
        reloj = _Reloj()
        c = tiempos.Cronometro(reloj)
        reloj.pasan(1.0)
        c.tramo("otra_cosa")
        reloj.pasan(2.0)
        c.tramo("ia")
        assert c.renglon() == "[TIEMPOS] total=3.0s ia=2.0s otra_cosa=1.0s"


class TestElRenglonSeVuelveALeer:
    def test_ida_y_vuelta(self):
        leido = tiempos.leer_renglon(
            "[a1b2c3d4] [TIEMPOS] total=96.2s revisar=0.1s soportes=41.3s folios=20.1s ia=33.9s guardar=0.8s"
        )
        assert leido == {
            "total": 96.2,
            "revisar": 0.1,
            "soportes": 41.3,
            "folios": 20.1,
            "ia": 33.9,
            "guardar": 0.8,
        }

    def test_lo_que_no_es_un_renglon_de_tiempos(self):
        assert tiempos.leer_renglon("[a1b2c3d4] Análisis completado | modelo=groq/x") is None
        assert tiempos.leer_renglon("") is None
        assert tiempos.leer_renglon("[TIEMPOS] sin nada") is None


class TestSinCronometroNoPasaNada:
    def test_marcar_sin_haber_empezado(self):
        tiempos.terminar()
        tiempos.tramo("soportes")  # «Re-analizar» pasa por aquí sin cronómetro

    def test_dos_analisis_a_la_vez_no_se_mezclan(self):
        """Cada tarea tiene el suyo: lo que marca una no le suma a la otra."""

        async def _uno(nombre: str, espera: float) -> dict:
            c = tiempos.empezar()
            await asyncio.sleep(espera)
            tiempos.tramo(nombre)
            return dict(c.tramos)

        async def _los_dos():
            return await asyncio.gather(_uno("soportes", 0.02), _uno("ia", 0.01))

        a, b = asyncio.run(_los_dos())
        assert list(a) == ["soportes"] and list(b) == ["ia"]


class TestTodasLasPartesTienenSuExplicacion:
    def test_las_que_marca_el_analisis_estan_en_la_lista(self):
        """Lo que el motor marca y lo que la herramienta sabe explicar son lo mismo."""
        from pathlib import Path

        fuente = (
            Path(__file__).resolve().parents[2] / "app" / "api" / "routers" / "analizar.py"
        ).read_text(encoding="utf-8")
        marcadas = set(re.findall(r'tiempos_del_analisis\.tramo\("([a-z_]+)"\)', fuente))
        assert marcadas == set(tiempos.TRAMOS)


# ─── La ruta de verdad ────────────────────────────────────────────────────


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
def client(db_session, monkeypatch):
    """La ruta de verdad, con la IA reemplazada por un texto fijo. Todo es ficticio."""
    import app.api.routers.glosas as glosas_mod
    from app.api.deps import get_auditor_o_superior, get_usuario_actual
    from app.api.routers import analizar as am
    from app.main import app
    from app.services import resultados_analisis as res
    from app.services.glosa_service import GlosaService

    async def _ia(self, system, user, eps="", codigo="", **kw):
        return (
            "<argumento>LA ESE HUS NO ACEPTA LA GLOSA AU0601 PORQUE EL SERVICIO SE PRESTÓ CON "
            "LA AUTORIZACIÓN NÚMERO 123 VIGENTE. SE SOLICITA EL LEVANTAMIENTO TOTAL.</argumento>",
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


class TestElAnalisisDejaSuRenglon:
    def _analizar(self, client, caplog) -> list[dict]:
        caplog.set_level(logging.INFO, logger="motor_glosas")
        r = client.post(
            "/analizar",
            data=dict(
                eps="COOSALUD",
                etapa="RESPUESTA",
                valor_aceptado="0",
                tabla_excel=(
                    "AU0601 - AUTORIZACION - CUPS 890201 - CONSULTA - Valor objetado: $ 804.000 "
                    "- SIN AUTORIZACION"
                ),
                numero_factura="HUS0009200077",
                modo_respuesta="defender",
            ),
        )
        assert r.status_code == 200, r.text[:300]
        return [
            leido
            for registro in caplog.records
            if (leido := tiempos.leer_renglon(registro.getMessage())) is not None
        ]

    def test_un_renglon_por_analisis_con_todas_sus_partes(self, client, caplog):
        (renglon,) = self._analizar(client, caplog)
        assert set(renglon) == {"total", *tiempos.TRAMOS}
        # Las partes suman el total (cada una es lo que pasó desde la marca anterior).
        partes = sum(v for k, v in renglon.items() if k != "total")
        assert partes == pytest.approx(renglon["total"], abs=0.5)

    def test_el_renglon_no_lleva_nada_de_la_glosa(self, client, caplog):
        """Solo segundos: ni la factura, ni el paciente, ni el texto."""
        self._analizar(client, caplog)
        (mensaje,) = [r.getMessage() for r in caplog.records if tiempos.MARCA in r.getMessage()]
        assert "HUS0009200077" not in mensaje and "AU0601" not in mensaje
        # Detrás de la marca, solo «parte=segundos».
        assert re.fullmatch(r"(?: [a-z_]+=\d+\.\ds)+", mensaje.split(tiempos.MARCA)[1])
