"""«Pre-auditoría antes de facturar» después de la prueba y error.

13-11-2026 (PN-37). Lo que salió al probar la pantalla, y aquí se vigila que no
vuelva:

- el menú se la muestra a «consulta», pero el motor le contestaba que no: veía
  «el servidor respondió con error 403 sin explicación», dos veces;
- la hora salía 5 horas corrida (10:26 a. m. → «03:26 p. m.»);
- buscar pedía el número exacto: con «559077» o con «hus559077» no encontraba
  la HUS559077;
- el nombre del modelo de IA le llegaba a cualquiera (solo es de administración),
  y también el correo de quien revisó a mano.
"""

from __future__ import annotations

import json
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import PreAuditoriaEventoRecord, UsuarioRecord

ROLES = ["SUPER_ADMIN", "COORDINADOR", "AUDITOR", "VIEWER"]


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


@pytest.fixture
def entrar(db_session):
    from app.api.deps import get_usuario_actual
    from app.main import app

    def _como(rol: str | None) -> TestClient:
        app.dependency_overrides.clear()
        app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
        if rol:
            quien = UsuarioRecord(
                id=9, email=f"{rol.lower()}@ejemplo.test", nombre=rol, rol=rol, activo=1
            )
            app.dependency_overrides[get_usuario_actual] = lambda: quien
        return TestClient(app)

    yield _como
    app.dependency_overrides.clear()


def _evento(db, factura: str, **campos) -> PreAuditoriaEventoRecord:
    base = dict(
        creado_en=datetime(2026, 11, 13, 15, 26, 0),
        factura=factura,
        eps="ENTIDAD FICTICIA A",
        estado="APROBADO",
        recomendacion_accion="TIMBRAR",
        valor_en_riesgo=0.0,
        valor_factura=68000.0,
        total_alertas=0,
        cruce_clinico_estado="OMITIDO_SIN_NOTAS",
        modelo_utilizado="",
        duracion_ms=12,
        actor="his",
        alertas="[]",
    )
    base.update(campos)
    fila = PreAuditoriaEventoRecord(**base)
    db.add(fila)
    db.commit()
    db.refresh(fila)
    return fila


# ─── Quién lee el tablero ──────────────────────────────────────────────────


@pytest.mark.parametrize("rol", ROLES)
def test_el_tablero_lo_lee_cualquier_sesion(entrar, db_session, rol):
    """A «consulta» el menú se lo muestra y el motor le decía que no."""
    fila = _evento(db_session, "HUS559077")
    c = entrar(rol)
    assert c.get("/pre-auditoria/resumen").status_code == 200
    lista = c.get("/pre-auditoria/eventos")
    assert lista.status_code == 200 and len(lista.json()) == 1
    assert c.get(f"/pre-auditoria/eventos/{fila.id}").status_code == 200


def test_sin_sesion_no_se_lee(entrar, db_session):
    _evento(db_session, "HUS559077")
    c = entrar(None)
    for ruta in ("/pre-auditoria/resumen", "/pre-auditoria/eventos", "/pre-auditoria/eventos/1"):
        assert c.get(ruta).status_code == 401, ruta


def test_quien_solo_consulta_sigue_sin_anotar_una_evaluacion(entrar, db_session):
    """Leer sí; anotar en el libro, no (11-11-2026)."""
    r = entrar("VIEWER").post(
        "/pre-auditoria/evaluar",
        json={"factura": "HUS1", "items": [{"cups": "890201", "valor_total": 1000}]},
    )
    assert r.status_code in (401, 403)
    assert db_session.query(PreAuditoriaEventoRecord).count() == 0


def test_el_evento_que_no_existe_se_dice_en_claro(entrar):
    r = entrar("VIEWER").get("/pre-auditoria/eventos/99999")
    assert r.status_code == 404
    assert r.json()["detail"] == "Ese evento de pre-auditoría no existe."


# ─── La hora ───────────────────────────────────────────────────────────────


def test_la_fecha_viaja_con_su_zona(entrar, db_session):
    """Sin zona la pantalla la tomaba por hora local: 10:26 a. m. → «03:26 p. m.»."""
    fila = _evento(db_session, "HUS559077")
    c = entrar("AUDITOR")
    assert c.get("/pre-auditoria/eventos").json()[0]["creado_en"] == "2026-11-13T15:26:00+00:00"
    detalle = c.get(f"/pre-auditoria/eventos/{fila.id}").json()
    assert detalle["creado_en"] == "2026-11-13T15:26:00+00:00"


# ─── Buscar ────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "busca, encuentra",
    [
        ("HUS559077", ["HUS559077"]),
        ("559077", ["HUS559077"]),
        ("hus559077", ["HUS559077"]),
        ("  559077  ", ["HUS559077"]),
        ("5590", ["HUS559099", "HUS559077"]),
        ("NOEXISTE", []),
        ("%", []),
        ("_", []),
        ("HUS5590__", []),
    ],
)
def test_se_busca_por_un_pedazo_del_numero(entrar, db_session, busca, encuentra):
    """Pedía el número exacto. Y un «%» no debe traerlo todo."""
    _evento(db_session, "HUS559077")
    _evento(db_session, "HUS559099")
    _evento(db_session, "CE900101")
    r = entrar("COORDINADOR").get("/pre-auditoria/eventos", params={"factura": busca})
    assert r.status_code == 200
    assert [e["factura"] for e in r.json()] == encuentra


def test_la_busqueda_y_el_resultado_se_combinan(entrar, db_session):
    _evento(db_session, "HUS559077", estado="BLOQUEO")
    _evento(db_session, "HUS559077", estado="APROBADO")
    _evento(db_session, "HUS559099", estado="BLOQUEO")
    r = entrar("AUDITOR").get(
        "/pre-auditoria/eventos", params={"factura": "559077", "estado": "bloqueo"}
    )
    assert [(e["factura"], e["estado"]) for e in r.json()] == [("HUS559077", "BLOQUEO")]


def test_sin_filtros_trae_lo_mas_nuevo_primero_y_respeta_el_tope(entrar, db_session):
    for n in range(5):
        _evento(db_session, f"HUS55900{n}")
    r = entrar("AUDITOR").get("/pre-auditoria/eventos", params={"limite": 3})
    assert [e["factura"] for e in r.json()] == ["HUS559004", "HUS559003", "HUS559002"]


# ─── Lo que no le llega a todos ────────────────────────────────────────────


@pytest.mark.parametrize("rol", ["COORDINADOR", "AUDITOR", "VIEWER"])
def test_el_modelo_de_ia_solo_le_llega_a_administracion(entrar, db_session, rol):
    """El proveedor y el modelo solo los ve el administrador (regla del 06-10)."""
    fila = _evento(
        db_session,
        "HUS559077",
        cruce_clinico_estado="COMPLETO",
        modelo_utilizado="modelo-secreto-9000",
    )
    c = entrar(rol)
    lista = c.get("/pre-auditoria/eventos")
    detalle = c.get(f"/pre-auditoria/eventos/{fila.id}")
    for r in (lista, detalle):
        assert "modelo-secreto-9000" not in r.text
    e = lista.json()[0]
    assert e["modelo_utilizado"] == "" and e["con_ia"] is True

    admin = entrar("SUPER_ADMIN").get("/pre-auditoria/eventos").json()[0]
    assert admin["modelo_utilizado"] == "modelo-secreto-9000" and admin["con_ia"] is True


@pytest.mark.parametrize("rol", ROLES)
def test_el_correo_de_quien_reviso_a_mano_no_viaja(entrar, db_session, rol):
    a_mano = _evento(db_session, "HUS970001", actor="gestora@ejemplo.test")
    _evento(db_session, "HUS559077", actor="his")
    c = entrar(rol)
    lista = c.get("/pre-auditoria/eventos")
    assert "gestora@ejemplo.test" not in lista.text
    por_factura = {e["factura"]: e for e in lista.json()}
    assert por_factura["HUS970001"]["actor"] == "persona"
    assert por_factura["HUS970001"]["a_mano"] is True
    assert por_factura["HUS559077"]["actor"] == "his"
    assert por_factura["HUS559077"]["a_mano"] is False
    detalle = c.get(f"/pre-auditoria/eventos/{a_mano.id}")
    assert "gestora@ejemplo.test" not in detalle.text


def test_el_detalle_trae_los_reparos_como_se_contestaron(entrar, db_session):
    reparos = [
        {
            "codigo_glosa": "FA2702",
            "titulo": "El mismo servicio aparece más de una vez",
            "detalle": "902210 se factura 2 veces el 04/11/2026.",
            "severidad": "ADVERTENCIA",
            "origen": "REGLA_DURA",
            "valor_en_riesgo": 21000.0,
        }
    ]
    fila = _evento(
        db_session,
        "CE900104",
        estado="BLOQUEO",
        total_alertas=1,
        valor_en_riesgo=21000.0,
        alertas=json.dumps(reparos),
    )
    d = entrar("VIEWER").get(f"/pre-auditoria/eventos/{fila.id}").json()
    assert d["estado"] == "BLOQUEO" and d["alertas"] == reparos


def test_un_libro_con_los_reparos_dañados_no_revienta(entrar, db_session):
    fila = _evento(db_session, "CE900105", alertas="{esto no es una lista")
    r = entrar("AUDITOR").get(f"/pre-auditoria/eventos/{fila.id}")
    assert r.status_code == 200 and r.json()["alertas"] == []
