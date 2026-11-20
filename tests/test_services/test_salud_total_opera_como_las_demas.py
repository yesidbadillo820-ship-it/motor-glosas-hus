"""Salud Total opera como las demás entidades (20-11-2026, PN-64).

Yesid: «Salud Total es una entidad que debe operar normalmente, al igual que
las demás entidades que se encuentran en producción dentro del sistema».

Lo que se cuida aquí (Prueba D del encargo):
- el motor la reconoce por su nombre en la radicación: antes caía en
  «DESCONOCIDO», como una entidad que no conocía;
- no tiene robot: se radica por envío (P-218), así que al mandarla al libro
  queda para una persona y el robot nunca la toma;
- las demás entidades siguen igual;
- en el menú está con las demás de «3 · Enviar», sin la marca de prueba (esto
  último lo cuida también test_el_gestor_no_tiene_subir_excel_ni_informes.py).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import RAD_HUMANO_REQUERIDO, GlosaRecord, RadicacionEpsRecord
from app.services import radicacion_eps as svc

DICTAMEN = (
    "<div>ESE HUS NO ACEPTA LA GLOSA. La objeción fue notificada fuera del término "
    "legal y el expediente reposa completo en el archivo institucional. Se sostiene "
    "la defensa técnica en su integridad conforme a la normativa vigente.</div>"
)


@pytest.fixture
def db():
    eng = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    s = sessionmaker(bind=eng)()
    yield s
    s.close()
    eng.dispose()


def _glosa(db, eps: str, factura: str) -> GlosaRecord:
    g = GlosaRecord(
        eps=eps,
        factura=factura,
        codigo_glosa="SO0101",
        etapa="OBJECION",
        valor_objetado=50000.0,
        estado="PENDIENTE",
        workflow_state="RESPONDIDA",
        dictamen=DICTAMEN,
        modelo_ia="texto_fijo_extemporanea",
    )
    db.add(g)
    db.commit()
    return g


class TestLaReconoce:
    @pytest.mark.parametrize(
        "eps", ["SALUD TOTAL EPS S.A.", "salud total", "EPS SALUD TOTAL S A", "SALUD TOTAL EPS-S"]
    )
    def test_por_su_nombre(self, eps):
        assert svc.portal_de(eps) == "SALUD_TOTAL"

    @pytest.mark.parametrize(
        "eps,portal",
        [
            ("COOSALUD EPS-S", "COOSALUD"),
            ("MUTUAL SER EPS", "MUTUAL_SER"),
            ("DISPENSARIO MEDICO BUCARAMANGA", "SIMED"),
            ("FOMAG", "FOMAG"),
            ("NUEVA EPS S.A.", "NUEVA_EPS"),
            ("SANITAS EPS", ""),
            ("FAMISANAR", ""),
        ],
    )
    def test_las_demas_siguen_igual(self, eps, portal):
        assert svc.portal_de(eps) == portal

    def test_no_tiene_robot(self):
        assert "SALUD_TOTAL" not in svc.PORTALES_AUTOMATIZABLES
        assert "SALUD_TOTAL" not in svc.BOT_DEL_PORTAL


class TestEnElLibroDeRadicacion:
    def test_queda_para_una_persona_con_su_nombre(self, db):
        g = _glosa(db, "SALUD TOTAL EPS S.A.", "HUS0000800001")
        parte = svc.encolar(db, [g.id])
        assert parte["humano_requerido"] == 1 and parte["encoladas"] == 0
        fila = db.query(RadicacionEpsRecord).one()
        assert (fila.portal, fila.estado) == ("SALUD_TOTAL", RAD_HUMANO_REQUERIDO)

    def test_el_robot_nunca_la_toma(self, db):
        g = _glosa(db, "SALUD TOTAL EPS S.A.", "HUS0000800002")
        svc.encolar(db, [g.id])
        assert svc.reclamar_una(db, "SALUD_TOTAL", "PC-1") is None
        for portal in svc.PORTALES_AUTOMATIZABLES:
            assert svc.reclamar_una(db, portal, "PC-1") is None

    def test_sale_con_su_nombre_en_lo_listo_para_radicar(self, db):
        _glosa(db, "SALUD TOTAL EPS S.A.", "HUS0000800003")
        _glosa(db, "COOSALUD EPS-S", "HUS0000800004")
        d = svc.listas_para_radicar(db)
        assert d["por_portal"] == {"SALUD_TOTAL": 1, "COOSALUD": 1}
        st = next(x for x in d["glosas"] if x["factura"] == "HUS0000800003")
        assert st["portal"] == "SALUD_TOTAL" and st["automatizable"] is False


class TestPorEntidad:
    def test_el_canal_sale_de_su_ficha_y_nunca_es_el_robot(self):
        from app.services.radicacion_entidades import canal_de

        c = canal_de("SALUD TOTAL EPS S.A.")
        assert c["portal_rpa"] == "SALUD_TOTAL"
        assert c["modo"] not in ("ROBOT", "PERSONA")


class TestElMenu:
    V2 = (Path(__file__).resolve().parents[2] / "static" / "v2" / "v2-base.js").read_text(
        encoding="utf-8"
    )

    def test_va_con_las_demas_de_enviar_sin_marca_de_prueba(self):
        renglon = re.search(r"\{ id: 'salud-total'[^}]*\}", self.V2).group(0)
        assert "g: 'enviar'" in renglon and "gestor: true" in renglon
        assert "prueba: true" not in renglon
