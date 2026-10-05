"""El lote aguanta un reinicio del servidor (05-10-2026, factura HUS0000549506).

Yesid corrió «Analizar todos» sobre los 22 conceptos de FAMISANAR y salieron
2. El autodespliegue reinició el servidor en plena corrida (llevaba una hora
esperando un hueco y aplicó igual): el concepto 3 se perdió a medias («no quedó
registrado») y del 4 al 22 cada uno falló en dos segundos con «Error
desconocido», porque el túnel contestaba con su página de error y no el motor.

Lo que aprobó Yesid, y lo que prueba este archivo del lado del servidor:

  · el mismo análisis no corre dos veces aunque la pantalla reintente el envío;
  · el dictamen que terminó no se pierde con el reinicio (queda en disco), así
    que la pantalla solo repite lo que de verdad quedó a medias;
  · el autodespliegue sabe cuántos análisis están corriendo y los espera.

La parte de la pantalla (esperar al servidor, repetir una vez, detener el lote)
está en tests/test_frontend/test_el_lote_espera_al_servidor.py.
"""

from __future__ import annotations

import time
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.models.db import UsuarioRecord
from app.models.schemas import GlosaResult
from app.services import resultados_analisis as res


@pytest.fixture
def db_session():
    from sqlalchemy.pool import StaticPool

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
def service_mock():
    svc = MagicMock()
    svc.analizar = AsyncMock(
        return_value=GlosaResult(
            tipo="RESPUESTA RE9901",
            resumen="Defensa técnica generada",
            dictamen="<div>Dictamen del concepto</div>",
            codigo_glosa="CO0601",
            valor_objetado="$ 2.000",
            paciente="N/A",
            mensaje_tiempo="EN TÉRMINOS",
            color_tiempo="green",
            score=85.0,
            dias_restantes=10,
            modelo_ia="mock/test",
        )
    )
    return svc


@pytest.fixture
def client(db_session, service_mock):
    from app.api.deps import get_usuario_actual
    from app.api.routers.analizar import get_glosa_service
    from app.main import app

    usuario = UsuarioRecord(id=1, email="a@hus.gov.co", nombre="A", rol="AUDITOR", activo=1)
    res._vaciar_para_pruebas()
    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    app.dependency_overrides[get_glosa_service] = lambda: service_mock
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    res._vaciar_para_pruebas()


DATOS = {
    "eps": "FAMISANAR EPS",
    "etapa": "RESPUESTA",
    "valor_aceptado": "0",
    "tabla_excel": "CO0601 - CUPS FMQ0178-5 - JERINGA DESECHABLE 10 ML - Valor objetado: $ 2.000",
    "trace_id": "lote-549506-concepto-1",
}


def _esperar(client: TestClient, tid: str) -> dict:
    fin = time.time() + 8
    while time.time() < fin:
        e = client.get(f"/analizar/resultado/{tid}").json()
        if e.get("estado") != "en_curso":
            return e
        time.sleep(0.05)
    return e


class TestElMismoAnalisisNoCorreDosVeces:
    def test_el_envio_repetido_no_arranca_otro(self, client, service_mock, db_session):
        from app.models.db import GlosaRecord

        r1 = client.post("/analizar/async", data=DATOS)
        assert _esperar(client, DATOS["trace_id"])["estado"] == "listo"
        r2 = client.post("/analizar/async", data=DATOS)
        assert r1.status_code == r2.status_code == 202
        assert r2.json() == {"trace_id": DATOS["trace_id"], "estado": "listo"}
        assert service_mock.analizar.await_count == 1
        assert db_session.query(GlosaRecord).count() == 1, "un solo dictamen guardado"

    def test_otro_numero_de_analisis_si_arranca(self, client, service_mock):
        client.post("/analizar/async", data=DATOS)
        _esperar(client, DATOS["trace_id"])
        client.post("/analizar/async", data={**DATOS, "trace_id": "otro"})
        _esperar(client, "otro")
        assert service_mock.analizar.await_count == 2


class TestLoQueTerminoNoSePierdeConElReinicio:
    @pytest.fixture
    def con_disco(self, monkeypatch, tmp_path):
        monkeypatch.setenv("RESULTADOS_ANALISIS_EN_DISCO", "1")
        monkeypatch.setenv("RESULTADOS_ANALISIS_DIR", str(tmp_path))
        res._vaciar_para_pruebas()
        yield tmp_path
        res._vaciar_para_pruebas()

    def test_despues_del_reinicio_el_dictamen_sigue_ahi(self, con_disco):
        res.abrir("t-ok")
        res.cerrar_ok("t-ok", {"dictamen": "<div>listo</div>"}, glosa_id=4917)
        res._vaciar_para_pruebas()  # lo que hace un reinicio: la memoria queda vacía
        e = res.consultar("t-ok")
        assert e and e["estado"] == "listo" and e["glosa_id"] == 4917
        assert e["resultado"] == {"dictamen": "<div>listo</div>"}

    def test_lo_que_quedo_a_medias_no_aparece(self, con_disco):
        """Eso es justo lo que la pantalla repite."""
        res.abrir("t-medias")
        res._vaciar_para_pruebas()
        assert res.consultar("t-medias") is None

    def test_un_numero_raro_no_escribe_fuera_de_la_carpeta(self, con_disco):
        res.cerrar_ok("../fuera", {"x": 1})
        assert not (con_disco.parent / "fuera.json").exists()
        assert list(con_disco.glob("*.json")) == []

    def test_lo_viejo_se_borra(self, con_disco):
        import os

        res.cerrar_ok("t-viejo", {"x": 1})
        viejo = con_disco / "t-viejo.json"
        hace_una_hora = time.time() - 3600
        os.utime(viejo, (hace_una_hora, hace_una_hora))
        res._vaciar_para_pruebas()
        assert res.consultar("t-viejo") is None, "vencido: 30 minutos"
        res.cerrar_ok("t-nuevo", {"x": 2})
        assert not viejo.exists()

    def test_en_las_pruebas_va_apagado(self, tmp_path, monkeypatch):
        """tests/conftest.py lo apaga: miles de análisis simulados no van al PC."""
        monkeypatch.setenv("RESULTADOS_ANALISIS_DIR", str(tmp_path))
        res.cerrar_ok("t-apagado", {"x": 1})
        assert list(tmp_path.glob("*.json")) == []


class TestElAutodespliegueSabeQueHayUnAnalisisCorriendo:
    def test_cuenta_los_que_estan_corriendo(self):
        res._vaciar_para_pruebas()
        res.abrir("a")
        res.abrir("b")
        res.cerrar_ok("b", {})
        assert res.en_curso() == 1
        res._vaciar_para_pruebas()

    def test_la_ocupacion_lo_dice_y_cuenta_como_gente_trabajando(self, monkeypatch):
        from app.api.routers import sistema
        from app.services import actividad

        monkeypatch.setattr(actividad, "hay_gente_trabajando", lambda: False)
        res._vaciar_para_pruebas()
        assert sistema.ocupacion()["analisis_en_curso"] == 0
        assert sistema.ocupacion()["hay_gente_trabajando"] is False
        res.abrir("corriendo")
        d = sistema.ocupacion()
        assert d["analisis_en_curso"] == 1
        assert d["hay_gente_trabajando"] is True
        res._vaciar_para_pruebas()


class TestLoQueEncontroLaRevision:
    def test_dos_envios_a_la_vez_registran_un_solo_analisis(self):
        """Antes se consultaba, se leían los PDF (cediendo el turno) y solo
        después se registraba: dos envíos seguidos arrancaban dos análisis."""
        res._vaciar_para_pruebas()
        assert res.abrir_si_no_existe("doble") is True
        assert res.abrir_si_no_existe("doble") is False
        res._vaciar_para_pruebas()

    def test_lo_que_ya_termino_en_disco_tampoco_se_vuelve_a_abrir(self, monkeypatch, tmp_path):
        monkeypatch.setenv("RESULTADOS_ANALISIS_EN_DISCO", "1")
        monkeypatch.setenv("RESULTADOS_ANALISIS_DIR", str(tmp_path))
        res._vaciar_para_pruebas()
        res.cerrar_ok("hecho", {"dictamen": "x"})
        res._vaciar_para_pruebas()  # el reinicio
        assert res.abrir_si_no_existe("hecho") is False
        res._vaciar_para_pruebas()

    def test_el_disco_se_limpia_aunque_el_motor_este_quieto(self, monkeypatch, tmp_path):
        """El autodespliegue pregunta cada 5 minutos cuántos análisis corren:
        con eso basta para que lo vencido se borre, también los .tmp."""
        import os

        monkeypatch.setenv("RESULTADOS_ANALISIS_EN_DISCO", "1")
        monkeypatch.setenv("RESULTADOS_ANALISIS_DIR", str(tmp_path))
        res._vaciar_para_pruebas()
        viejo_json, viejo_tmp = tmp_path / "viejo.json", tmp_path / "roto.tmp"
        viejo_json.write_text("{}", encoding="utf-8")
        viejo_tmp.write_text("{", encoding="utf-8")
        hace_una_hora = time.time() - 3600
        for f in (viejo_json, viejo_tmp):
            os.utime(f, (hace_una_hora, hace_una_hora))
        res.en_curso()
        assert not viejo_json.exists() and not viejo_tmp.exists()
