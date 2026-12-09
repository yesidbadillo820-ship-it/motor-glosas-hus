"""Los listados no le preguntan a la base una vez por cada glosa (Fase 4.3, 08-12-2026).

La auditoría del 07-12-2026 (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, hallazgo 4.6) contó
911 lugares donde se consulta la base dentro de un bucle, y el plan pide «atacar los N+1 de
los 10 listados más pesados». Un N+1 es un listado que hace una consulta más por cada fila:
con 40 glosas hace 40 consultas más que con 0. No hace falta la base del PC para verlo:
basta contar las consultas con pocas glosas y con más.

El 08-12-2026 se contaron los listados que más llama la página, con 10 y con 40 glosas
inventadas (cada una con su concepto). Ninguno crece: hacen las mismas consultas con 10 que
con 40. Esta prueba lo deja así. Si un cambio mete una consulta dentro del bucle de un
listado, aquí sale cuál y cuántas consultas de más hace.

Lo que esta prueba NO dice: cuánto tarda cada listado con los datos de verdad. Eso es la
medición 4.2, que necesita el PC (`tools/medir_bandeja.py --copiar-de`).
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_utc
from app.database import Base, get_db
from app.models.db import ConceptoGlosaRecord, GlosaRecord, UsuarioRecord

POCAS, MAS = 10, 40

# (dirección, cuántas filas trae como mucho la página: None si no es una lista de glosas)
LISTADOS = [
    ("/bandeja-glosas?limite=100", "items"),
    ("/bandeja-glosas/resumen", None),
    ("/glosas/alertas", None),
    ("/glosas/historial-paginado?limit=100", "items"),
    ("/glosas/historial?limit=100", "lista"),
    ("/glosas/vencen-24h", None),
    ("/glosas/stats/dashboard-cobranza", None),
    ("/glosas/stats/dashboard-mensual-completo", None),
    ("/informes/gestion", None),
    ("/informes/ejecutivo-mensual", None),
]


def _base_con(n: int):
    motor = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(motor)
    sesion = sessionmaker(bind=motor)()
    sesion.add(
        UsuarioRecord(
            id=1,
            email="coord@hus.gov.co",
            nombre="Coordinación",
            rol="COORDINADOR",
            activo=1,
            password_hash="x",
        )
    )
    for i in range(n):
        glosa = GlosaRecord(
            eps=f"EPS {i % 3}",
            paciente="X",
            codigo_glosa="TA0201",
            factura=f"HUS00000{i:05d}",
            valor_objetado=1000 + i,
            etapa="RESPUESTA",
            estado="RADICADA",
            creado_en=ahora_utc() - timedelta(days=i % 20),
            dias_restantes=(i % 15) - 2,
            auditor_email="coord@hus.gov.co",
        )
        sesion.add(glosa)
        sesion.flush()
        sesion.add(
            ConceptoGlosaRecord(glosa_id=glosa.id, codigo_glosa="TA0201", valor_objetado=1000 + i)
        )
    sesion.commit()
    return motor, sesion


def _filas(cuerpo) -> int:
    if isinstance(cuerpo, list):
        return len(cuerpo)
    if isinstance(cuerpo, dict):
        return max([len(v) for v in cuerpo.values() if isinstance(v, list)] or [0])
    return 0


def _contar(direccion: str, n: int) -> tuple[int, int]:
    """(consultas, filas) que hace el listado con n glosas."""
    from app.api.deps import get_usuario_actual
    from app.main import app

    motor, sesion = _base_con(n)
    consultas = {"n": 0}

    @event.listens_for(motor, "before_cursor_execute")
    def _una_mas(*_a, **_k):
        consultas["n"] += 1

    usuario = sesion.get(UsuarioRecord, 1)
    app.dependency_overrides[get_db] = lambda: sesion
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    try:
        respuesta = TestClient(app).get(direccion)
    finally:
        app.dependency_overrides.clear()
        sesion.close()
        motor.dispose()
    assert respuesta.status_code == 200, (direccion, respuesta.status_code, respuesta.text[:300])
    # El informe ejecutivo no contesta JSON (es una página): ahí solo se cuentan las
    # consultas.
    es_json = "json" in respuesta.headers.get("content-type", "")
    return consultas["n"], _filas(respuesta.json()) if es_json else 0


@pytest.mark.parametrize("direccion,_lista", LISTADOS, ids=[d for d, _ in LISTADOS])
def test_el_listado_hace_las_mismas_consultas_con_mas_glosas(direccion, _lista):
    con_pocas, filas_pocas = _contar(direccion, POCAS)
    con_mas, filas_mas = _contar(direccion, MAS)
    assert con_mas == con_pocas, (
        f"{direccion} hace {con_mas - con_pocas} consultas de más con {MAS} glosas que con "
        f"{POCAS} ({con_pocas} → {con_mas}): pregunta a la base dentro del bucle (un N+1)."
    )


def test_los_listados_de_glosas_si_traen_mas_filas_con_mas_glosas():
    """Sin esto, la prueba de arriba podría pasar porque el listado viene vacío."""
    for direccion, lista in LISTADOS:
        if lista is None:
            continue
        _, filas_pocas = _contar(direccion, POCAS)
        _, filas_mas = _contar(direccion, MAS)
        assert filas_pocas == POCAS, (direccion, filas_pocas)
        assert filas_mas > filas_pocas, (direccion, filas_pocas, filas_mas)
