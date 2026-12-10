"""P-83 (Yesid, 09-12-2026, G-73: «E: de acuerdo con la propuesta de cada una»). Lo
propuesto: «Que salgan, con su código y su valor. En una hoja aparte «ACEPTADAS», para
que no se pierdan y no se mezclen con lo defendido».

El Formato DGH traía solo las RESPONDIDAS y LEVANTADAS. Las ACEPTADAS y PARCIALMENTE
ACEPTADAS, que son justo las que llevan RE9702 o RE9801 y el valor aceptado, no salían en
ninguna parte del Excel. Ahora van en la hoja «ACEPTADAS», con las mismas columnas.

Las facturas y los valores son de prueba.
"""

from __future__ import annotations

from datetime import datetime, timezone
from io import BytesIO

import openpyxl
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import GlosaRecord, UsuarioRecord
from app.services import exportar_dgh

DEFENSA = (
    "<h4>ARGUMENTACIÓN JURÍDICA</h4><p>ESE HUS NO ACEPTA LA GLOSA. La tarifa facturada es la "
    "pactada en el contrato vigente para la fecha del servicio.</p>"
)
ACEPTA = "<p>ESE HUS ACEPTA GLOSA $ 40.000 POR DIFERENCIA EN LA TARIFA DEL MEDICAMENTO.</p>"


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


def _glosa(db, factura, estado, codigo, aceptado, dictamen, objetado=100_000.0) -> GlosaRecord:
    g = GlosaRecord(
        eps="ENTIDAD DE PRUEBA EPS",
        factura=factura,
        consecutivo_dgh="777001",
        codigo_glosa="TA0201",
        valor_objetado=objetado,
        estado=estado,
        dictamen=dictamen,
        codigo_respuesta=codigo,
        valor_aceptado=aceptado,
        dictamen_generado_en=datetime(2026, 12, 9, 12, tzinfo=timezone.utc),
    )
    db.add(g)
    db.commit()
    return g


def _hojas(buf: BytesIO) -> dict:
    wb = openpyxl.load_workbook(buf)
    salida = {}
    for ws in wb.worksheets:
        filas = list(ws.iter_rows(values_only=True))
        cab = list(filas[0])
        salida[ws.title] = [dict(zip(cab, f)) for f in filas[1:]]
    return salida


class TestElArchivo:
    def test_las_aceptadas_van_en_su_hoja_con_codigo_y_valor(self, db):
        defendida = _glosa(db, "HUS0000990101", "RESPONDIDA", "RE9901", 0.0, DEFENSA)
        total = _glosa(db, "HUS0000990102", "ACEPTADA", "RE9702", 100_000.0, ACEPTA)
        parcial = _glosa(db, "HUS0000990103", "PARCIALMENTE_ACEPTADA", "RE9801", 40_000.0, ACEPTA)
        hojas = _hojas(exportar_dgh.generar_excel_dgh(db, [defendida], aceptadas=[total, parcial]))
        assert list(hojas) == ["Glosas_DGH", "ACEPTADAS"]
        assert [f["FacturaCartera.Factura"] for f in hojas["Glosas_DGH"]] == ["HUS0000990101"]
        por_factura = {f["FacturaCartera.Factura"]: f for f in hojas["ACEPTADAS"]}
        assert por_factura["HUS0000990102"]["CODIGO RESPUESTA"] == "RE9702"
        assert float(por_factura["HUS0000990102"]["VALOR ACEPTADO"]) == 100_000
        assert por_factura["HUS0000990103"]["CODIGO RESPUESTA"] == "RE9801"
        assert float(por_factura["HUS0000990103"]["VALOR ACEPTADO"]) == 40_000

    def test_sin_aceptadas_no_hay_hoja(self, db):
        defendida = _glosa(db, "HUS0000990101", "RESPONDIDA", "RE9901", 0.0, DEFENSA)
        hojas = _hojas(exportar_dgh.generar_excel_dgh(db, [defendida], aceptadas=[]))
        assert list(hojas) == ["Glosas_DGH"]

    def test_las_dos_hojas_llevan_las_mismas_columnas(self, db):
        defendida = _glosa(db, "HUS0000990101", "RESPONDIDA", "RE9901", 0.0, DEFENSA)
        total = _glosa(db, "HUS0000990102", "ACEPTADA", "RE9702", 100_000.0, ACEPTA)
        wb = openpyxl.load_workbook(
            exportar_dgh.generar_excel_dgh(db, [defendida], aceptadas=[total])
        )
        cab = [[c.value for c in ws[1]] for ws in wb.worksheets]
        assert cab[0] == cab[1] == exportar_dgh.COLUMNAS_DGH


def _descargar(db, **params):
    from app.api.deps import get_usuario_actual
    from app.main import app

    usuario = UsuarioRecord(id=1, email="coord@hus.test", rol="COORDINADOR", activo=1)
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    try:
        return TestClient(app).get("/exportar/dgh", params=params)
    finally:
        app.dependency_overrides.clear()


class TestLaDescarga:
    def test_con_el_filtro_de_siempre_salen_las_aceptadas(self, db):
        _glosa(db, "HUS0000990101", "RESPONDIDA", "RE9901", 0.0, DEFENSA)
        _glosa(db, "HUS0000990102", "ACEPTADA", "RE9702", 100_000.0, ACEPTA)
        r = _descargar(db)
        assert r.status_code == 200, r.text
        hojas = _hojas(BytesIO(r.content))
        assert [f["FacturaCartera.Factura"] for f in hojas["ACEPTADAS"]] == ["HUS0000990102"]
        assert r.headers["x-glosas-en-el-archivo"] == "1", "la cuenta es de la hoja principal"

    def test_con_un_estado_escogido_no_se_repiten(self, db):
        _glosa(db, "HUS0000990102", "ACEPTADA", "RE9702", 100_000.0, ACEPTA)
        r = _descargar(db, estado="ACEPTADA")
        hojas = _hojas(BytesIO(r.content))
        assert list(hojas) == ["Glosas_DGH"]
        assert [f["FacturaCartera.Factura"] for f in hojas["Glosas_DGH"]] == ["HUS0000990102"]

    def test_la_entidad_del_filtro_vale_para_las_aceptadas(self, db):
        _glosa(db, "HUS0000990101", "RESPONDIDA", "RE9901", 0.0, DEFENSA)
        otra = _glosa(db, "HUS0000990109", "ACEPTADA", "RE9702", 100_000.0, ACEPTA)
        otra.eps = "OTRA ENTIDAD"
        db.commit()
        r = _descargar(db, eps="ENTIDAD DE PRUEBA")
        assert "ACEPTADAS" not in _hojas(BytesIO(r.content))
