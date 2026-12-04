"""«Re-analizar» deja en el registro cuánto tardó cada parte (04-12-2026).

Desde el 03-12 cada análisis de «Analizar» deja un renglón `[TIEMPOS] …` en el registro
del motor, y `tools\\MEDIR_TIEMPOS_DE_ANALIZAR.cmd` lo lee. «Re-analizar» hace el mismo
recorrido (el índice, los soportes, el mapa de folios, la tarifa, la IA y guardar) y no
dejaba nada: no se podía medir. Ahora deja el suyo, con su número de pedido, y el comando
los cuenta aparte.
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import UsuarioRecord
from app.services import tiempos_del_analisis

RAIZ = Path(__file__).resolve().parents[2]
TEXTO = (
    "TA0201 - SE LIQUIDA A LA TARIFA DEL CONTRATO - CUPS 890302 - CONSULTA DE CONTROL POR "
    "ESPECIALISTA - Valor objetado: $ 16.209"
)


@pytest.fixture
def sesion():
    motor = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(motor)
    s = sessionmaker(bind=motor)()
    try:
        yield s
    finally:
        s.close()
        motor.dispose()


def _glosa(sesion, factura: str = "HUS0000999701"):
    from app.repositories.glosa_repository import GlosaRepository

    g = GlosaRepository(sesion).crear(
        eps="DISPENSARIO MEDICO",
        paciente="N/A",
        codigo_glosa="TA0201",
        valor_objetado=16209.0,
        valor_aceptado=0.0,
        etapa="RESPUESTA A GLOSA",
        estado="RESPONDIDA",
        dictamen="<p>ANTES</p>",
        dias_restantes=10,
        factura=factura,
        texto_glosa_original=TEXTO,
    )
    sesion.commit()
    return g


def _reanalizar(sesion, monkeypatch, glosa_id: int, falla: bool = False) -> tuple[int, list[str]]:
    """El código de la respuesta y lo que el motor escribió en el registro."""
    import app.api.routers.glosas as rg
    import app.services.tarifa_lookup_service as tls
    from app.api.deps import get_auditor_o_superior
    from app.main import app
    from app.services.rate_limit_ia import consumir_cupo_ia

    class _Servicio:
        def __init__(self, **k):
            pass

        async def analizar(self, data, *a, **k):
            if falla:
                raise RuntimeError("la IA no contestó")
            return SimpleNamespace(dictamen="<p>NUEVO</p>", tipo="IA", modelo_ia="stub", score=50.0)

    escrito: list[str] = []
    de_verdad = rg.logger.info

    def _anotar(mensaje, *a, **k):
        escrito.append(str(mensaje))
        return de_verdad(mensaje, *a, **k)

    monkeypatch.setattr(rg, "GlosaService", _Servicio)
    monkeypatch.setattr(tls, "pre_lookup_tarifa", lambda **k: None)
    monkeypatch.setattr(rg.logger, "info", _anotar)
    usuario = UsuarioRecord(id=1, email="prueba@prueba.local", nombre="P", rol="AUDITOR", activo=1)
    app.dependency_overrides[get_db] = lambda: iter([sesion]).__next__()
    app.dependency_overrides[get_auditor_o_superior] = lambda: usuario
    app.dependency_overrides[consumir_cupo_ia] = lambda: None
    try:
        with TestClient(app, raise_server_exceptions=False) as cliente:
            r = cliente.post(f"/glosas/{glosa_id}/reanalizar", json={})
    finally:
        app.dependency_overrides.clear()
    return r.status_code, [m for m in escrito if tiempos_del_analisis.MARCA in m]


def test_deja_un_renglon_con_cada_parte(sesion, monkeypatch):
    g = _glosa(sesion)
    codigo, renglones = _reanalizar(sesion, monkeypatch, g.id)
    assert codigo == 200
    assert len(renglones) == 1
    partes = tiempos_del_analisis.leer_renglon(renglones[0])
    assert partes is not None
    # El mismo recorrido de «Analizar», menos leer lo subido: aquí no se sube nada.
    assert set(partes) == {
        "total",
        "revisar",
        "indice",
        "soportes",
        "folios",
        "tarifa",
        "ia",
        "guardar",
    }
    assert abs(partes["total"] - sum(v for k, v in partes.items() if k != "total")) < 0.5


def test_el_renglon_dice_que_es_de_reanalizar_y_lleva_su_numero(sesion, monkeypatch):
    """Sin número de pedido el comando no lo puede juntar con los demás renglones."""
    g = _glosa(sesion)
    _codigo, renglones = _reanalizar(sesion, monkeypatch, g.id)
    import re

    assert re.match(r"^\[[0-9a-f]{8}\] Re-análisis \[TIEMPOS\] total=\d+\.\ds ", renglones[0])


def test_sin_factura_no_hay_soportes_que_leer(sesion, monkeypatch):
    g = _glosa(sesion, factura="")
    codigo, renglones = _reanalizar(sesion, monkeypatch, g.id)
    assert codigo == 200
    partes = tiempos_del_analisis.leer_renglon(renglones[0])
    assert {"revisar", "tarifa", "ia", "guardar"} <= set(partes)
    assert not {"indice", "soportes", "folios"} & set(partes)


def test_el_que_falla_no_deja_renglon(sesion, monkeypatch):
    """Como en «Analizar»: el renglón es de un escrito que sí salió."""
    g = _glosa(sesion)
    codigo, renglones = _reanalizar(sesion, monkeypatch, g.id, falla=True)
    assert codigo >= 400
    assert renglones == []


def test_el_comando_de_medicion_los_cuenta_aparte(sesion, monkeypatch):
    """El renglón que escribe el motor de verdad, leído por el comando del PC."""
    import json
    from datetime import datetime, timezone

    sys.path.insert(0, str(RAIZ / "tools"))
    import medir_tiempos_de_analizar as medir

    g = _glosa(sesion)
    _codigo, renglones = _reanalizar(sesion, monkeypatch, g.id)
    pedido = renglones[0][1:9]
    registro = [
        json.dumps(
            {
                "timestamp": datetime(2026, 12, 4, 15, 0, tzinfo=timezone.utc).isoformat(),
                "level": "INFO",
                "message": renglones[0],
                "request_id": pedido,
                "glosa_id": g.id,
            }
        )
    ]
    (analisis,) = medir.leer_registro(registro)
    assert analisis.reanalisis is True and analisis.exactos is not None
    assert "De estos, 1 son de «Re-analizar»." in medir.informe([analisis], "data\\servidor.log")
