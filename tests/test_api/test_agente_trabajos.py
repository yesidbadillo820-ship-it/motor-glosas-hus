"""Rutas para ver un trabajo del agente (17-12-2026, Fase 1 del agente):
`GET /agente/trabajos/{id}` y `GET /agente/trabajos/{id}/evidencias`, y las de la
aprobación y la radicación (Fase 4).

Las ve quien puede ver la glosa (su gestor y coordinación); un auditor que no es el
gestor recibe 403; un trabajo que no existe, 404. Lo que devuelven no trae al paciente.
Un usuario sin rol de auditor no aprueba, ni libera, ni radica (prueba 114 del prompt
maestro), y lo que no se puede hacer se contesta en español, con su código.
"""

from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from jose import jwt
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.database import Base, get_db, registrar_pragmas_sqlite
from app.main import app
from app.models.db import (
    AgenteEvidenciaRecord,
    AgentePasoRecord,
    AgenteTrabajoRecord,
    GlosaRecord,
    UsuarioRecord,
)

GESTORA = "gestora@hus.gov.co"
OTRA = "otra@hus.gov.co"
COORDINACION = "coordinacion@hus.gov.co"
VISOR = "visor@hus.gov.co"


def _token(correo: str) -> dict:
    cfg = get_settings()
    return {
        "Authorization": "Bearer "
        + jwt.encode({"sub": correo}, cfg.secret_key, algorithm=cfg.algorithm)
    }


@pytest.fixture
def entorno(tmp_path):
    eng = create_engine(
        f"sqlite:///{tmp_path / 'motor.db'}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )
    registrar_pragmas_sqlite(eng)
    Base.metadata.create_all(eng)
    Sesion = sessionmaker(bind=eng)
    s = Sesion()
    s.add_all(
        [
            UsuarioRecord(
                email=GESTORA, nombre="Gestora", rol="AUDITOR", activo=1, must_change_password=0
            ),
            UsuarioRecord(
                email=OTRA, nombre="Otra", rol="AUDITOR", activo=1, must_change_password=0
            ),
            UsuarioRecord(
                email=COORDINACION,
                nombre="Coordinación",
                rol="COORDINADOR",
                activo=1,
                must_change_password=0,
            ),
            UsuarioRecord(
                email=VISOR, nombre="Visor", rol="VIEWER", activo=1, must_change_password=0
            ),
        ]
    )
    g = GlosaRecord(
        eps="ENTIDAD FICTICIA",
        paciente="JUAN PEREZ GOMEZ",
        factura="HUS000123456",
        codigo_glosa="TA0201",
        valor_objetado=120000,
        estado="RADICADA",
        workflow_state="PENDIENTE_APROBACION_HUMANA",
        auditor_email=GESTORA,
        gestor_nombre="Gestora",
        fecha_recepcion=datetime(2026, 12, 1, tzinfo=timezone.utc),
    )
    s.add(g)
    s.flush()
    t = AgenteTrabajoRecord(
        glosa_id=g.id,
        modo="asistido",
        estado="ESPERANDO_APROBACION",
        activo=0,
        resultado_json='{"estado": "lista_para_revision", "resumen": "Se revisó la glosa TA0201."}',
        plan_json='{"pasos": [{"paso": "estado_del_trabajo", "de": "RECIBIDO", "a": "VALIDANDO"}]}',
    )
    s.add(t)
    s.flush()
    s.add(
        AgentePasoRecord(
            trabajo_id=t.id,
            orden=1,
            herramienta="leer_glosa",
            estado="ok",
            duracion_ms=3,
            resultado_resumen='{"causales": ["TA0201"]}',
        )
    )
    s.add(
        AgenteEvidenciaRecord(
            trabajo_id=t.id,
            tipo="hecho_glosa",
            fuente="La glosa registrada en el motor",
            referencia=f"glosa:{g.id}",
            afirmacion_que_sustenta="La entidad objeta TA0201 por $ 120.000.",
            verificada=1,
        )
    )
    s.commit()
    trabajo_id = t.id
    s.close()

    def _db():
        d = Sesion()
        try:
            yield d
        finally:
            d.close()

    app.dependency_overrides[get_db] = _db
    try:
        with TestClient(app) as cliente:
            yield SimpleNamespace(cliente=cliente, trabajo_id=trabajo_id)
    finally:
        app.dependency_overrides.clear()
        eng.dispose()


def test_la_gestora_ve_su_trabajo_con_pasos_y_resultado(entorno):
    r = entorno.cliente.get(f"/agente/trabajos/{entorno.trabajo_id}", headers=_token(GESTORA))
    assert r.status_code == 200, r.text
    datos = r.json()
    assert datos["estado"] == "ESPERANDO_APROBACION"
    assert datos["resultado"]["estado"] == "lista_para_revision"
    assert datos["transiciones"][0]["a"] == "VALIDANDO"
    assert datos["pasos"] == [
        {
            "orden": 1,
            "herramienta": "leer_glosa",
            "estado": "ok",
            "duracion_ms": 3,
            "resumen": {"causales": ["TA0201"]},
            "error_codigo": None,
            "error_mensaje": None,
        }
    ]
    assert datos["evidencias"] == 1
    assert "PEREZ" not in r.text


def test_la_evidencia_sale_sin_el_paciente(entorno):
    r = entorno.cliente.get(
        f"/agente/trabajos/{entorno.trabajo_id}/evidencias", headers=_token(COORDINACION)
    )
    assert r.status_code == 200, r.text
    (e,) = r.json()["evidencias"]
    assert e["tipo"] == "hecho_glosa" and e["verificada"] is True
    assert "PEREZ" not in r.text


def test_otra_auditora_no_ve_el_trabajo(entorno):
    for ruta in (
        f"/agente/trabajos/{entorno.trabajo_id}",
        f"/agente/trabajos/{entorno.trabajo_id}/evidencias",
    ):
        r = entorno.cliente.get(ruta, headers=_token(OTRA))
        assert r.status_code == 403, r.text


def test_un_trabajo_que_no_existe(entorno):
    r = entorno.cliente.get("/agente/trabajos/999999", headers=_token(COORDINACION))
    assert r.status_code == 404


def test_sin_sesion_no_hay_trabajo(entorno):
    assert entorno.cliente.get(f"/agente/trabajos/{entorno.trabajo_id}").status_code == 401


# ─── Fase 4: aprobar, liberar, rechazar, preparar y radicar ─────────────────────


def _rutas_de_la_fase_4(trabajo_id: int) -> list[tuple[str, str, dict]]:
    base = f"/agente/trabajos/{trabajo_id}"
    token = {"token": "x" * 40}
    return [
        ("get", f"{base}/aprobacion", {}),
        ("post", f"{base}/aprobar", {"accion": "liberar_borrador", "huella": "0" * 64}),
        ("post", f"{base}/liberar", token),
        ("post", f"{base}/rechazar", {"motivo": "No sirve."}),
        ("post", f"{base}/preparar-radicacion", {}),
        ("post", f"{base}/radicar", {**token, "gi": "GI-33-5882-2026"}),
        ("post", f"{base}/seguimiento", {}),
    ]


def test_sin_rol_de_auditor_no_se_aprueba_ni_se_libera_ni_se_radica(entorno):
    for metodo, ruta, cuerpo in _rutas_de_la_fase_4(entorno.trabajo_id):
        pedir = getattr(entorno.cliente, metodo)
        r = pedir(ruta, headers=_token(VISOR), **({"json": cuerpo} if metodo == "post" else {}))
        assert r.status_code == 403, (ruta, r.text)
        r = pedir(ruta, headers=_token(OTRA), **({"json": cuerpo} if metodo == "post" else {}))
        assert r.status_code == 403, (ruta, r.text)


def test_la_vista_de_aprobacion_sin_el_paciente(entorno):
    r = entorno.cliente.get(
        f"/agente/trabajos/{entorno.trabajo_id}/aprobacion", headers=_token(GESTORA)
    )
    assert r.status_code == 200, r.text
    datos = r.json()
    assert len(datos["huella"]) == 64
    assert datos["acciones"]["liberar_borrador"]["puede"] is True
    assert "PEREZ" not in r.text


def test_lo_que_no_se_puede_se_dice_en_espanol_con_su_codigo(entorno):
    base = f"/agente/trabajos/{entorno.trabajo_id}"
    r = entorno.cliente.post(
        f"{base}/aprobar",
        json={"accion": "liberar_borrador", "huella": "0" * 64},
        headers=_token(GESTORA),
    )
    assert r.status_code == 409, r.text
    assert r.json()["detail"]["codigo"] == "CAMBIO_EL_ESCRITO"
    assert "escrito cambió" in r.json()["detail"]["mensaje"]
    r = entorno.cliente.post(f"{base}/liberar", json={"token": "x" * 40}, headers=_token(GESTORA))
    assert r.status_code == 403 and "acción" in r.json()["detail"]
    r = entorno.cliente.post(
        f"{base}/radicar",
        json={"token": "x" * 40, "gi": "GI-33-5882-2026"},
        headers=_token(GESTORA),
    )
    assert r.status_code == 409 and "liberar" in r.json()["detail"]["mensaje"]
    r = entorno.cliente.post(
        f"{base}/aprobar",
        json={"accion": "enviar_correo", "huella": "0" * 64},
        headers=_token(GESTORA),
    )
    assert r.status_code == 422


# ─── Fase 5: la lista, las diferencias y las métricas ────────────────────────────


def test_la_gestora_ve_la_lista_de_sus_trabajos_sin_el_paciente(entorno):
    r = entorno.cliente.get("/agente/trabajos?grupo=por_aprobar", headers=_token(GESTORA))
    assert r.status_code == 200, r.text
    (fila,) = r.json()["trabajos"]
    assert fila["trabajo_id"] == entorno.trabajo_id and fila["factura"] == "HUS000123456"
    assert "PEREZ" not in r.text
    assert entorno.cliente.get("/agente/trabajos", headers=_token(OTRA)).json()["total"] == 0
    r = entorno.cliente.get("/agente/trabajos?grupo=inventado", headers=_token(GESTORA))
    assert r.status_code == 422


def test_las_metricas_son_de_coordinacion(entorno):
    r = entorno.cliente.get("/agente/trabajos/metricas?dias=30", headers=_token(COORDINACION))
    assert r.status_code == 200, r.text
    assert r.json()["trabajos"]["total"] >= 1
    assert "PEREZ" not in r.text
    for quien in (GESTORA, VISOR):
        assert (
            entorno.cliente.get("/agente/trabajos/metricas", headers=_token(quien)).status_code
            == 403
        )


def test_las_diferencias_de_un_trabajo(entorno):
    base = f"/agente/trabajos/{entorno.trabajo_id}/diferencias"
    r = entorno.cliente.get(base, headers=_token(GESTORA))
    assert r.status_code == 200, r.text
    assert r.json()["hay_borrador"] is False
    assert entorno.cliente.get(base, headers=_token(OTRA)).status_code == 403
