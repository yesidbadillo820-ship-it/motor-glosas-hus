"""«Las mías» con la regla estricta, y con el equipo (PN-70, 20-11-2026).

Yesid, 20-11-2026, a la pregunta P-237: «Estricta, con el equipo (Recomendado)».

Antes, «Mis glosas», «Mi día» y la Bandeja contaban como del gestor también las
glosas cuyo gestor «contenía» su nombre o el comienzo de su correo
(`GlosaRepository._condiciones_de_gestor`). Con un comienzo corto o común, eso
traía glosas de otra persona: en la prueba de F0 del 20-11, «gestor@…» veía las de
«OTRA GESTORA DE PRUEBA». Ahora rige la regla de «Radicar respuestas» (PN-65,
`app/services/asignacion_de_facturas.py`), con el equipo:
- la glosa es suya si el correo asignado es el suyo o el de alguien de su equipo;
- o, si no tiene correo, si su gestor es exactamente el nombre suyo o el de alguien
  de su equipo (sin mayúsculas ni espacios de más, con tildes y eñes).

Las tres pantallas usan la misma regla, y aquí se prueban las tres.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_usuario_actual
from app.core.tz import ahora_utc
from app.database import Base, get_db
from app.models.db import GlosaRecord, UsuarioRecord
from app.repositories.glosa_repository import GlosaRepository

YO = "gestor@prueba.local"
OTRA = "otra@prueba.local"
ANA = "ana.perez@hus.test"
BETO = "beto.ruiz@hus.test"
CARLOS = "carlos.diaz@hus.test"
EQUIPO = "EQUIPO_ASEGURADORAS"


@pytest.fixture
def db():
    eng = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    s = sessionmaker(bind=eng)()
    for i, (correo, nombre, equipo) in enumerate(
        [
            (YO, "Gestor De Prueba", None),
            (OTRA, "OTRA GESTORA DE PRUEBA", None),
            (ANA, "MARÍA PÉREZ", EQUIPO),
            (BETO, "BETO MUÑOZ", EQUIPO),
            (CARLOS, "CARLOS DIAZ", None),
        ],
        start=1,
    ):
        s.add(
            UsuarioRecord(id=i, email=correo, nombre=nombre, rol="AUDITOR", activo=1, equipo=equipo)
        )
    s.commit()
    yield s
    s.close()
    eng.dispose()


@pytest.fixture
def como(db):
    from app.main import app

    cliente = TestClient(app)

    def _como(correo: str) -> TestClient:
        usuario = db.query(UsuarioRecord).filter(UsuarioRecord.email == correo).one()
        app.dependency_overrides[get_db] = lambda: db
        app.dependency_overrides[get_usuario_actual] = lambda: usuario
        return cliente

    yield _como
    app.dependency_overrides.clear()


def _glosa(db, factura: str, correo, nombre) -> int:
    g = GlosaRecord(
        eps="NUEVA EPS",
        paciente="PACIENTE DE PRUEBA",
        factura=factura,
        codigo_glosa="TA0801",
        etapa="RESPUESTA",
        valor_objetado=100000,
        valor_aceptado=0,
        estado="PENDIENTE",
        creado_en=ahora_utc(),
        auditor_email=correo,
        gestor_nombre=nombre,
    )
    db.add(g)
    db.commit()
    return g.id


@pytest.fixture
def glosas(db):
    """Cada una dice de quién es, y por qué."""
    return {
        # Del gestor sin equipo.
        "mia": _glosa(db, "HUS0000700001", YO, "Gestor De Prueba"),
        "mia_correo_en_mayusculas": _glosa(db, "HUS0000700002", " GESTOR@Prueba.local ", None),
        "mia_por_nombre_exacto": _glosa(db, "HUS0000700003", "", "  gestor   de PRUEBA "),
        # Antes le salían: su gestor contiene «gestor», el comienzo de su correo.
        "de_otra_gestora": _glosa(db, "HUS0000700004", None, "OTRA GESTORA DE PRUEBA"),
        # Antes le salían: su gestor contiene el nombre del usuario.
        "nombre_que_lo_contiene": _glosa(db, "HUS0000700005", "", "GESTOR DE PRUEBA Y CIA"),
        # El correo manda sobre el nombre.
        "correo_de_otra_y_mi_nombre": _glosa(db, "HUS0000700006", OTRA, "Gestor De Prueba"),
        # Del equipo de Ana y Beto.
        "de_ana": _glosa(db, "HUS0000800001", ANA, None),
        "de_ana_por_nombre": _glosa(db, "HUS0000800002", "", "MARÍA  PÉREZ"),
        "de_beto_por_nombre": _glosa(db, "HUS0000800003", None, "beto muñoz"),
        "de_beto_sin_tildes": _glosa(db, "HUS0000800004", None, "BETO MUNOZ"),
        "de_carlos": _glosa(db, "HUS0000900001", CARLOS, "CARLOS DIAZ"),
        "de_carlos_por_nombre": _glosa(db, "HUS0000900002", "", "CARLOS DIAZ"),
    }


ESPERADO = {
    YO: {"mia", "mia_correo_en_mayusculas", "mia_por_nombre_exacto"},
    # Ana y Beto ven lo de los dos: el equipo (con tildes y eñes, nombre exacto).
    ANA: {"de_ana", "de_ana_por_nombre", "de_beto_por_nombre"},
    BETO: {"de_ana", "de_ana_por_nombre", "de_beto_por_nombre"},
    CARLOS: {"de_carlos", "de_carlos_por_nombre"},
    OTRA: {"de_otra_gestora", "correo_de_otra_y_mi_nombre"},
}


def _claves(glosas, ids) -> set[str]:
    por_id = {v: k for k, v in glosas.items()}
    return {por_id[i] for i in ids}


@pytest.mark.parametrize("correo", sorted(ESPERADO))
def test_la_bandeja_trae_las_suyas_y_las_del_equipo(como, glosas, correo):
    d = como(correo).get("/bandeja-glosas?pestana=abiertas").json()
    assert d["alcance"] == "mias"
    assert _claves(glosas, [i["id"] for i in d["items"]]) == ESPERADO[correo]


@pytest.mark.parametrize("correo", sorted(ESPERADO))
def test_mis_glosas_dice_lo_mismo(como, glosas, correo):
    r = como(correo).get("/glosas/mis-asignaciones")
    assert r.status_code == 200, r.text
    assert _claves(glosas, [x["id"] for x in r.json()]) == ESPERADO[correo]
    assert r.headers["X-Total-Asignadas"] == str(len(ESPERADO[correo]))


@pytest.mark.parametrize("correo", sorted(ESPERADO))
def test_mi_dia_dice_lo_mismo(db, glosas, correo):
    """«Mi día» usa `listar_por_gestor` con el equipo del usuario (mi_dia.py)."""
    u = db.query(UsuarioRecord).filter(UsuarioRecord.email == correo).one()
    repo = GlosaRepository(db)
    equipo = repo.emails_del_mismo_equipo(u.equipo) if u.equipo else None
    ids = [g.id for g in repo.listar_por_gestor(u.email, u.nombre, emails_equipo=equipo)]
    assert _claves(glosas, ids) == ESPERADO[correo]


def test_el_comienzo_del_correo_ya_no_trae_lo_ajeno(como, glosas):
    """El caso de la prueba de F0 (P-237): «gestor@…» veía las de «OTRA GESTORA»."""
    ids = [i["id"] for i in como(YO).get("/bandeja-glosas?pestana=abiertas").json()["items"]]
    assert glosas["de_otra_gestora"] not in ids
    assert glosas["nombre_que_lo_contiene"] not in ids


def test_sin_correo_ni_nombre_no_ve_nada(db, glosas):
    """Un usuario sin correo ni nombre no ve lo de los demás (antes, el comienzo
    vacío del correo, «%%», le traía todas las que tienen gestor)."""
    condiciones = GlosaRepository(db)._condiciones_de_gestor("", None, None)
    from sqlalchemy import or_

    assert db.query(GlosaRecord).filter(or_(*condiciones)).count() == 0
