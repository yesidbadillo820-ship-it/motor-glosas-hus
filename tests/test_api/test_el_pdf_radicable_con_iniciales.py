"""P-158 (Yesid, 09-12-2026, G-73: «E: de acuerdo con la propuesta de cada una»). Lo
propuesto: «quien no ve al paciente baja el PDF con las iniciales, y cada descarga queda
en la auditoría».

`/glosas/{id}/dictamen.pdf` lo bajaba cualquier usuario con sesión, incluido el de
consulta y el gestor de una glosa que no es suya, con el nombre completo del paciente,
aunque en las listas a ellos se les tapa con iniciales (E00, Ley 1581). Y la descarga no
quedaba anotada. El paquete .zip de PDF tenía lo mismo.

El paciente es inventado.
"""

from __future__ import annotations

import io
import zipfile

import fitz
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_utc
from app.database import Base, get_db
from app.models.db import AuditLogRecord, GlosaRecord, UsuarioRecord

PACIENTE = "MARIA FERNANDA PRUEBA TORRES"
INICIALES = "M. F. P. T."
DICTAMEN_HTML = (
    '<table border="1"><tr><th>CÓDIGO GLOSA</th><th>VALOR OBJETADO</th>'
    "<th>CÓDIGO RESPUESTA</th></tr>"
    "<tr><td>TA0801</td><td>$36.402</td><td><b>RE9901</b></td></tr></table>"
    "<div>ARGUMENTACIÓN JURÍDICA<br/>Se objeta la glosa.</div>"
)

CONSULTA = UsuarioRecord(id=1, email="consulta@hus.test", rol="VIEWER", activo=1)
COORDINACION = UsuarioRecord(id=2, email="coord@hus.test", rol="COORDINADOR", activo=1)
OTRO_GESTOR = UsuarioRecord(id=3, email="otro@hus.test", rol="AUDITOR", activo=1)


@pytest.fixture
def db():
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


def _glosa(db, **kw) -> GlosaRecord:
    datos = dict(
        eps="SANITAS",
        paciente=PACIENTE,
        factura="HUS0000990201",
        codigo_glosa="TA0801",
        valor_objetado=36402,
        etapa="OBJECION",
        estado="RESPONDIDA",
        dictamen=DICTAMEN_HTML,
        auditor_email="duenio@hus.test",
        creado_en=ahora_utc(),
    )
    datos.update(kw)
    g = GlosaRecord(**datos)
    db.add(g)
    db.commit()
    db.refresh(g)
    return g


def _cliente(db, usuario):
    from app.api.deps import get_usuario_actual
    from app.main import app

    app.dependency_overrides[get_db] = lambda: iter([db]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    return TestClient(app)


@pytest.fixture(autouse=True)
def _limpiar():
    yield
    from app.main import app

    app.dependency_overrides.clear()


def _texto(pdf: bytes) -> str:
    with fitz.open(stream=pdf, filetype="pdf") as doc:
        return " ".join(p.get_text() for p in doc)


def _descargas(db) -> list[AuditLogRecord]:
    return db.query(AuditLogRecord).filter(AuditLogRecord.accion == "DESCARGAR_PDF_RADICABLE").all()


class TestElPdfSuelto:
    @pytest.mark.parametrize("quien", [CONSULTA, OTRO_GESTOR])
    def test_quien_no_ve_al_paciente_lo_baja_con_iniciales(self, db, quien):
        g = _glosa(db)
        r = _cliente(db, quien).get(f"/glosas/{g.id}/dictamen.pdf")
        assert r.status_code == 200, r.text
        texto = _texto(r.content)
        assert INICIALES in texto
        assert "PRUEBA TORRES" not in texto

    def test_coordinacion_lo_baja_con_el_nombre(self, db):
        g = _glosa(db)
        r = _cliente(db, COORDINACION).get(f"/glosas/{g.id}/dictamen.pdf")
        assert PACIENTE in _texto(r.content)

    def test_cada_descarga_queda_anotada(self, db):
        g = _glosa(db)
        _cliente(db, CONSULTA).get(f"/glosas/{g.id}/dictamen.pdf")
        _cliente(db, COORDINACION).get(f"/glosas/{g.id}/dictamen.pdf")
        filas = _descargas(db)
        assert [(f.usuario_email, f.registro_id) for f in filas] == [
            ("consulta@hus.test", g.id),
            ("coord@hus.test", g.id),
        ]
        assert "con las iniciales del paciente" in filas[0].detalle
        assert "con el nombre del paciente" in filas[1].detalle
        assert "HUS0000990201" in filas[0].detalle

    def test_lo_guardado_no_cambia(self, db):
        """Las iniciales van solo en el PDF: el nombre guardado sigue igual."""
        g = _glosa(db)
        _cliente(db, CONSULTA).get(f"/glosas/{g.id}/dictamen.pdf")
        db.refresh(g)
        assert g.paciente == PACIENTE


class TestElPaquete:
    def test_el_zip_tambien_va_con_iniciales_y_anotado(self, db):
        a = _glosa(db, factura="HUS0000990202")
        b = _glosa(db, factura="HUS0000990203")
        r = _cliente(db, CONSULTA).get(f"/glosas/lote/pdf-zip?ids={a.id},{b.id}")
        assert r.status_code == 200, r.text
        with zipfile.ZipFile(io.BytesIO(r.content)) as zf:
            pdfs = [n for n in zf.namelist() if n.endswith(".pdf")]
            assert len(pdfs) == 2
            for n in pdfs:
                texto = _texto(zf.read(n))
                assert INICIALES in texto and "PRUEBA TORRES" not in texto
        assert sorted(f.registro_id for f in _descargas(db)) == sorted([a.id, b.id])


class TestLoQueVaALaEntidad:
    def test_el_pdf_que_se_envia_lleva_el_nombre(self, db):
        """El que se manda a la entidad (correo, robot, radicar por entidad) no
        cambia: lleva el nombre completo."""
        from app.services.pdf_radicable import pdf_radicable

        g = _glosa(db)
        pdf, _nombre = pdf_radicable(db, g)
        assert PACIENTE in _texto(pdf)
