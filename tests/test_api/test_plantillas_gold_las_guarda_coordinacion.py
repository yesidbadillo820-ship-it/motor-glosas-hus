"""Las plantillas Gold las guarda coordinación, sin plata inventada ni repetidas.

Prueba y error de «Analizar glosa», punto 11 (11-11-2026): un gestor guardó
como Gold un texto fijo que la pantalla marcaba «NO RADICAR TODAVÍA». Quedó
activa, con «$ 25.000 recuperados» que nadie había recuperado (era lo objetado
menos lo aceptado), y al guardarla otra vez quedó repetida. Las plantillas Gold
son los ejemplos que la IA imita para ese código y esa entidad.

Yesid, 12-11-2026: «dale, arregle todos y siga con el siguiente botón».
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_utc
from app.database import Base, get_db
from app.models.db import AuditLogRecord, GlosaRecord, PlantillaGoldRecord, UsuarioRecord

ESCRITO = (
    "ESE HUS NO ACEPTA LA GLOSA TA0201 APLICADA POR CONCEPTO DE TARIFAS. LA FACTURACIÓN "
    "SE REALIZÓ BAJO LA TARIFA PACTADA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
DICTAMEN = f"""<table><tr><th>CÓDIGO GLOSA</th></tr><tr><td>TA0201</td></tr></table>
<div><h4>ARGUMENTACIÓN JURÍDICA</h4><div style="white-space:pre-wrap;">{ESCRITO}</div></div>
<div style="border:1px solid #f59e0b;"><b>⚠ RELACIÓN DE SOPORTES — POR VERIFICAR</b>
Antes de radicarlo, anexe la relación real de lo aportado.</div>
<div><b>Nota:</b> Texto fijo del área, sin IA. Verificar antes de radicar ante la EPS.</div>

⛔ NO RADICAR TODAVÍA: este documento argumenta, pero no prueba."""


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
def entrar(db_session):
    from app.api.deps import get_usuario_actual
    from app.main import app

    clientes = []

    def _entrar(rol: str) -> TestClient:
        usuario = UsuarioRecord(id=3, email=f"{rol.lower()}@ejemplo.test", rol=rol, activo=1)
        app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
        app.dependency_overrides[get_usuario_actual] = lambda: usuario
        c = TestClient(app)
        c.__enter__()
        clientes.append(c)
        return c

    yield _entrar
    for c in clientes:
        c.__exit__(None, None, None)
    app.dependency_overrides.clear()


def _glosa(db, **campos) -> GlosaRecord:
    datos = dict(
        eps="ENTIDAD FICTICIA A",
        paciente="N/A",
        codigo_glosa="TA0201",
        valor_objetado=25_000,
        valor_aceptado=0,
        etapa="RESPUESTA",
        estado="RESPONDIDA",
        factura="HUS0000996003",
        dictamen=DICTAMEN,
        creado_en=ahora_utc(),
    )
    datos.update(campos)
    g = GlosaRecord(**datos)
    db.add(g)
    db.commit()
    db.refresh(g)
    return g


def _plantillas(db) -> list[PlantillaGoldRecord]:
    db.expire_all()
    return db.query(PlantillaGoldRecord).order_by(PlantillaGoldRecord.id).all()


class TestQuienLaGuarda:
    @pytest.mark.parametrize("rol", ["AUDITOR", "VIEWER"])
    def test_el_gestor_y_consulta_no(self, entrar, db_session, rol):
        g = _glosa(db_session)
        r = entrar(rol).post(f"/plantillas-gold/desde-glosa/{g.id}")
        assert r.status_code == 403, r.text
        assert _plantillas(db_session) == []

    @pytest.mark.parametrize("rol", ["COORDINADOR", "SUPER_ADMIN"])
    def test_coordinacion_y_administracion_si(self, entrar, db_session, rol):
        g = _glosa(db_session)
        r = entrar(rol).post(f"/plantillas-gold/desde-glosa/{g.id}")
        assert r.status_code == 200, r.text
        (p,) = _plantillas(db_session)
        assert p.glosa_origen_id == g.id and p.activa == 1
        assert p.creado_por == f"{rol.lower()}@ejemplo.test"

    def test_la_de_escribir_a_mano_tampoco_es_del_gestor(self, entrar, db_session):
        cuerpo = {"eps": "X", "codigo_glosa": "TA0201", "titulo": "t", "argumento": "A" * 80}
        assert entrar("AUDITOR").post("/plantillas-gold/", json=cuerpo).status_code == 403
        assert entrar("COORDINADOR").post("/plantillas-gold/", json=cuerpo).status_code == 201


class TestLaPlataRecuperada:
    def test_sin_decision_de_la_entidad_no_anota_nada(self, entrar, db_session):
        """Antes: objetado menos aceptado = $ 25.000 «recuperados» de una glosa
        que apenas se había contestado."""
        g = _glosa(db_session)
        r = entrar("COORDINADOR").post(f"/plantillas-gold/desde-glosa/{g.id}")
        assert r.json()["valor_recuperado"] == 0
        (p,) = _plantillas(db_session)
        assert float(p.valor_recuperado or 0) == 0.0
        rastro = db_session.query(AuditLogRecord).filter_by(accion="PLANTILLA_GOLD_CREAR").one()
        assert "sin plata recuperada anotada" in rastro.detalle

    def test_con_la_decision_anota_lo_que_quedo_en_la_glosa(self, entrar, db_session):
        g = _glosa(db_session, estado="LEVANTADA", valor_recuperado=18_000)
        r = entrar("COORDINADOR").post(f"/plantillas-gold/desde-glosa/{g.id}")
        assert r.json()["valor_recuperado"] == 18_000
        (p,) = _plantillas(db_session)
        assert float(p.valor_recuperado) == 18_000.0


class TestNoSeRepite:
    def test_la_misma_glosa_dos_veces(self, entrar, db_session):
        g = _glosa(db_session)
        c = entrar("COORDINADOR")
        primera = c.post(f"/plantillas-gold/desde-glosa/{g.id}")
        segunda = c.post(f"/plantillas-gold/desde-glosa/{g.id}")
        assert primera.status_code == 200 and segunda.status_code == 409, segunda.text
        assert f"la #{primera.json()['id']}" in segunda.json()["detail"]
        assert len(_plantillas(db_session)) == 1

    def test_el_mismo_escrito_de_otra_glosa_del_mismo_codigo_y_entidad(self, entrar, db_session):
        uno = _glosa(db_session)
        otro = _glosa(db_session, factura="HUS0000996004")
        c = entrar("COORDINADOR")
        assert c.post(f"/plantillas-gold/desde-glosa/{uno.id}").status_code == 200
        r = c.post(f"/plantillas-gold/desde-glosa/{otro.id}")
        assert r.status_code == 409 and "mismo escrito" in r.json()["detail"]
        assert len(_plantillas(db_session)) == 1

    def test_el_mismo_escrito_para_otra_entidad_si_se_guarda(self, entrar, db_session):
        uno = _glosa(db_session)
        otro = _glosa(db_session, eps="ENTIDAD FICTICIA B", factura="HUS0000996005")
        c = entrar("COORDINADOR")
        assert c.post(f"/plantillas-gold/desde-glosa/{uno.id}").status_code == 200
        assert c.post(f"/plantillas-gold/desde-glosa/{otro.id}").status_code == 200

    def test_una_desactivada_no_estorba(self, entrar, db_session):
        g = _glosa(db_session)
        c = entrar("COORDINADOR")
        primera = c.post(f"/plantillas-gold/desde-glosa/{g.id}").json()["id"]
        assert c.patch(f"/plantillas-gold/{primera}", json={"activa": False}).status_code == 200
        assert c.post(f"/plantillas-gold/desde-glosa/{g.id}").status_code == 200


class TestLoQueQuedaDeEjemplo:
    def test_el_ejemplo_es_el_escrito_sin_los_avisos_para_el_auditor(self, entrar, db_session):
        g = _glosa(db_session)
        entrar("COORDINADOR").post(f"/plantillas-gold/desde-glosa/{g.id}")
        (p,) = _plantillas(db_session)
        assert p.argumento.startswith("ESE HUS NO ACEPTA LA GLOSA TA0201")
        for aviso in ("POR VERIFICAR", "anexe la relación", "NO RADICAR", "Nota:"):
            assert aviso not in p.argumento, aviso
