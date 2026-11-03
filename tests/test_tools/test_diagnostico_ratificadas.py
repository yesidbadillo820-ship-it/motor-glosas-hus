"""El diagnóstico de las ratificadas (P-154, 29-10-2026).

Cuenta, sin datos de pacientes, cuántas glosas ratificadas traen el motivo de
la entidad y guardan el escrito que la entidad no aceptó. Datos inventados.
"""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import ConceptoGlosaRecord, DictamenVersionRecord, GlosaRecord
from tools import diagnostico_ratificadas as d

ESCRITO = "<p>" + "LA E.S.E. HUS NO ACEPTA LA GLOSA POR LO SIGUIENTE. " * 12 + "</p>"
FIJO = "<h4>RESPUESTA A GLOSA RATIFICADA</h4><p>ESE HUS NO ACEPTA GLOSA RATIFICADA</p>"


@pytest.fixture
def db():
    motor = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(motor)
    s = sessionmaker(bind=motor)()
    yield s
    s.close()


def _glosa(db, **kw):
    base = dict(
        eps="NUEVA EPS",
        factura="HUS1",
        codigo_glosa="SO0101",
        estado="PENDIENTE",
        valor_objetado=100,
    )
    base.update(kw)
    g = GlosaRecord(**base)
    db.add(g)
    db.commit()
    return g


def test_cuenta_lo_que_sirve_para_aprender(db):
    # 1. Ratificada con su motivo y una versión vieja del escrito: sirve.
    r1 = _glosa(
        db,
        factura="HUS1",
        estado="RATIFICADA",
        dictamen=FIJO,
        texto_glosa_original="[CONCEPTOS GLOSADOS] la HC no soporta",
    )
    db.add(DictamenVersionRecord(glosa_id=r1.id, dictamen_html=ESCRITO, accion="CREAR"))
    # 2. Ratificada sin motivo, pero con la glosa inicial escrita de la misma factura y causal.
    _glosa(db, factura="HUS2", codigo_glosa="TA0201", dictamen=ESCRITO, estado="RESPONDIDA")
    _glosa(
        db, factura="HUS2", codigo_glosa="TA0201", numero_radicado="RAD 9 RATIFICADA", dictamen=FIJO
    )
    # 3. Ratificada con la observación en el concepto y sin escrito guardado.
    r3 = _glosa(db, factura="HUS3", eps="SANITAS", estado="RATIFICADA", dictamen=FIJO)
    db.add(
        ConceptoGlosaRecord(
            glosa_id=r3.id,
            codigo_glosa="SO0101",
            observacion_eps="sigue sin soporte",
            valor_objetado=1,
        )
    )
    # 4. No es ratificada.
    _glosa(db, factura="HUS4", dictamen=ESCRITO)
    db.commit()

    filas = d.leer(db)
    assert len(filas) == 3
    r = d.resumir(filas)
    assert r["entidad"]["NUEVA EPS"] == [2, 1, 2, 1]
    assert r["entidad"]["SANITAS"] == [1, 1, 0, 0]
    assert r["familia"]["SO"] == [2, 2, 1, 1] and r["familia"]["TA"] == [1, 0, 1, 0]


def test_el_texto_fijo_no_cuenta_como_escrito():
    assert not d.es_escrito_de_verdad(FIJO + "x" * 500)
    assert not d.es_escrito_de_verdad("<p>Pendiente de análisis</p>" + "x" * 500)
    assert d.es_escrito_de_verdad(ESCRITO)


def test_no_saca_datos_del_paciente():
    fuente = (d.RAIZ / "tools" / "diagnostico_ratificadas.py").read_text(encoding="utf-8")
    consulta = fuente[fuente.index("def leer(db)") : fuente.index("def _tabla")]
    assert "G.paciente" not in consulta
    salida = fuente[fuente.index("def main(") :]
    assert "factura" not in salida.lower().replace("ningún paciente, factura ni texto", "")
