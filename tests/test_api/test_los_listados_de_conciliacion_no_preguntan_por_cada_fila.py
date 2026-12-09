"""Los listados de conciliación, agenda y radicación no preguntan una vez por cada fila
(Fase 4.3 de la auditoría, segunda parte, 08-12-2026).

La primera parte (`test_los_listados_no_preguntan_por_cada_glosa.py`) contó los listados de
glosas y ninguno crecía. Quedaban los de los otros módulos. Se contaron igual, con 10 y con
40 filas inventadas, y uno sí crecía: la lista de mesas de conciliación
(`GET /conciliaciones/mesa`) pedía los renglones de cada mesa por aparte para sacar sus
cifras. Hacía 12 consultas con 10 mesas y 42 con 40. Ahora las saca todas con una sola
consulta (`mesa_conciliacion.resumenes`), y cada mesa sale con las mismas cifras de antes
(`mesa_conciliacion.resumen`): las dos cosas las comprueba esta prueba.

Lo que esta prueba NO dice: cuánto tarda cada listado con los datos de verdad. Eso es la
medición 4.2, que necesita el PC.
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
from app.models.db import (
    AgendaConciliacionRecord,
    ConciliacionRecord,
    GlosaRecord,
    MesaConciliacionRecord,
    MesaLineaRecord,
    RadicacionEpsRecord,
    UsuarioRecord,
)

POCAS, MAS = 10, 40

# (dirección, dónde vienen las filas: None si no es una lista que crezca con los datos)
LISTADOS = [
    ("/conciliaciones/?per_page=100", "items"),
    ("/conciliaciones/estadisticas", None),
    ("/conciliaciones/mesa?limite=200", ""),
    ("/agenda-conciliaciones", "mesas"),
    ("/agenda-conciliaciones/entidades", None),
    ("/radicacion/cola", "filas"),
    ("/radicacion/listas", "glosas"),
    ("/radicacion/asistente", None),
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
    hoy = ahora_utc().date()
    for i in range(n):
        glosa = GlosaRecord(
            eps="COOSALUD EPS",
            paciente="X",
            codigo_glosa="TA0201",
            factura=f"HUS00000{i:05d}",
            valor_objetado=1000 + i,
            etapa="RESPUESTA",
            estado="RESPONDIDA",
            workflow_state="RESPONDIDA",
            dictamen="<p>Se sustenta la factura con el contrato vigente y sus anexos.</p>",
            creado_en=ahora_utc() - timedelta(days=i % 20),
            auditor_email="coord@hus.gov.co",
        )
        sesion.add(glosa)
        sesion.flush()
        sesion.add(
            ConciliacionRecord(
                glosa_id=glosa.id, creado_por="coord@hus.gov.co", resultado="PENDIENTE"
            )
        )
        mesa = MesaConciliacionRecord(
            estado="ABIERTA",
            razon_social=f"EPS {i % 5}",
            numero_acta=f"A-{i}",
            creado_por="coord@hus.gov.co",
        )
        sesion.add(mesa)
        sesion.flush()
        for k in range(3):
            sesion.add(
                MesaLineaRecord(
                    mesa_id=mesa.id,
                    orden=k,
                    factura=f"HUS00000{i:05d}",
                    factura_clave=f"{i:05d}",
                    cod_glosa="TA0201",
                    glosa_inicial=100.0 * (k + 1),
                )
            )
        sesion.add(
            AgendaConciliacionRecord(
                fecha=hoy.replace(day=1 + i % 25).isoformat(),
                entidad=f"EPS {i % 5}",
                tipo="GLOSAS",
                estado="PROGRAMADA",
            )
        )
        # Las del libro van con otras glosas: si fueran las mismas, «/radicacion/listas»
        # las descontaría y vendría vacía.
        sesion.add(
            RadicacionEpsRecord(
                glosa_id=100000 + i,
                clave_idempotencia=f"prueba-{i}",
                eps="COOSALUD EPS",
                portal="COOSALUD",
                estado="PENDIENTE",
            )
        )
    sesion.commit()
    return motor, sesion


def _filas(cuerpo, lista: str) -> int:
    if lista == "":
        return len(cuerpo)
    return len(cuerpo[lista])


def _pedir(direccion: str, n: int):
    """(consultas, cuerpo) del listado con n filas de cada cosa."""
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
    return consultas["n"], respuesta.json()


@pytest.mark.parametrize("direccion,_lista", LISTADOS, ids=[d for d, _ in LISTADOS])
def test_el_listado_hace_las_mismas_consultas_con_mas_filas(direccion, _lista):
    con_pocas, _ = _pedir(direccion, POCAS)
    con_mas, _ = _pedir(direccion, MAS)
    assert con_mas == con_pocas, (
        f"{direccion} hace {con_mas - con_pocas} consultas de más con {MAS} filas que con "
        f"{POCAS} ({con_pocas} → {con_mas}): pregunta a la base dentro del bucle (un N+1)."
    )


def test_los_listados_si_traen_mas_filas_con_mas_datos():
    """Sin esto, la prueba de arriba podría pasar porque el listado viene vacío."""
    for direccion, lista in LISTADOS:
        if lista is None:
            continue
        _, pocas = _pedir(direccion, POCAS)
        _, mas = _pedir(direccion, MAS)
        assert _filas(pocas, lista) == POCAS, (direccion, _filas(pocas, lista))
        assert _filas(mas, lista) == MAS, (direccion, _filas(mas, lista))


# ── Las cifras de la lista de mesas son las mismas de antes ─────────────────────────


def _mesas_variadas(sesion) -> list[int]:
    """Mesas con los casos que cambian las cifras: sin renglones, con renglones en blanco,
    repartidas de más, con aviso, sin cuenta contable, con nota crédito y con el mismo
    orden repetido."""
    ids = []
    for nombre, renglones in [
        ("Sin renglones", []),
        (
            "Con todo",
            [
                dict(orden=1, factura_clave="F1", glosa_inicial=1000.55, acepta_ips=200.10),
                dict(
                    orden=2,
                    factura_clave="F1",
                    glosa_inicial=500.0,
                    valor_aceptado_tramite=100.0,
                    levanta_entidad=50.0,
                    ratificado=25.25,
                    aviso="Revisar el valor",
                    cuenta_contable="41050501",
                ),
                dict(
                    orden=3,
                    factura_clave="F2",
                    glosa_inicial=300.0,
                    acepta_ips=400.0,
                    nota_credito_previa="NC-77",
                    valor_refacturar=12.5,
                ),
                dict(orden=3, factura_clave="F3", glosa_inicial=None, cuenta_contable=""),
            ],
        ),
        (
            "Repartida justa",
            [dict(orden=0, factura_clave="F9", glosa_inicial=80.0, levanta_entidad=80.0)],
        ),
    ]:
        mesa = MesaConciliacionRecord(estado="ABIERTA", razon_social=nombre, creado_por="x")
        sesion.add(mesa)
        sesion.flush()
        for r in renglones:
            sesion.add(MesaLineaRecord(mesa_id=mesa.id, cod_glosa="TA0201", **r))
        ids.append(mesa.id)
    sesion.commit()
    return ids


def test_las_cifras_de_varias_mesas_son_las_de_cada_mesa():
    from app.services import mesa_conciliacion as svc_mesa

    motor, sesion = _base_con(0)
    try:
        ids = _mesas_variadas(sesion)
        juntas = svc_mesa.resumenes(sesion, ids)
        assert sorted(juntas) == sorted(ids)
        for mesa_id in ids:
            assert juntas[mesa_id] == svc_mesa.resumen(sesion, mesa_id), mesa_id
        # La mesa sin renglones sale en cero, no falta.
        assert juntas[ids[0]]["lineas"] == 0
        assert juntas[ids[1]]["de_mas"] == 1 and juntas[ids[1]]["con_aviso"] == 1
        assert svc_mesa.resumenes(sesion, []) == {}
        # Solo las mesas pedidas: la lista no trae las eliminadas, y los renglones de una
        # mesa que no se pidió (aquí, la que tiene cuatro) no se pueden colar.
        pedidas = [ids[0], ids[2]]
        assert svc_mesa.resumenes(sesion, pedidas) == {i: juntas[i] for i in pedidas}
    finally:
        sesion.close()
        motor.dispose()


def test_la_lista_de_mesas_no_trae_los_textos_largos_de_los_renglones():
    """Con 50 o 200 mesas juntas, los textos de cada renglón (la descripción, los datos de
    la consulta, el texto de la conciliación) pesarían en memoria, y las cifras no los
    usan."""
    from app.api.deps import get_usuario_actual
    from app.main import app

    motor, sesion = _base_con(3)
    sentencias: list[str] = []

    @event.listens_for(motor, "before_cursor_execute")
    def _anotar(_conexion, _cursor, sentencia, *_a, **_k):
        sentencias.append(sentencia)

    usuario = sesion.get(UsuarioRecord, 1)
    app.dependency_overrides[get_db] = lambda: sesion
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    try:
        respuesta = TestClient(app).get("/conciliaciones/mesa")
    finally:
        app.dependency_overrides.clear()
        sesion.close()
        motor.dispose()
    assert respuesta.status_code == 200, respuesta.text[:300]
    de_los_renglones = [s for s in sentencias if "mesa_conciliacion_lineas" in s]
    assert de_los_renglones, "la lista no consultó los renglones de las mesas"
    for columna in ("descripcion", "datos_consulta", "texto_conciliacion", "concepto_conciliacion"):
        assert all(columna not in s for s in de_los_renglones), columna


def test_la_lista_de_mesas_muestra_las_mismas_cifras_que_cada_mesa():
    from app.api.deps import get_usuario_actual
    from app.main import app
    from app.services import mesa_conciliacion as svc_mesa

    motor, sesion = _base_con(0)
    ids = _mesas_variadas(sesion)
    usuario = sesion.get(UsuarioRecord, 1)
    app.dependency_overrides[get_db] = lambda: sesion
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    try:
        respuesta = TestClient(app).get("/conciliaciones/mesa")
        assert respuesta.status_code == 200, respuesta.text[:300]
        por_id = {m["id"]: m["resumen"] for m in respuesta.json()}
        assert sorted(por_id) == sorted(ids)
        for mesa_id in ids:
            assert por_id[mesa_id] == svc_mesa.resumen(sesion, mesa_id), mesa_id
    finally:
        app.dependency_overrides.clear()
        sesion.close()
        motor.dispose()
