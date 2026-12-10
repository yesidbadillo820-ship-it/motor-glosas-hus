"""La sugerencia de la mesa sabe que el hospital ya defendió la glosa que el motor
contestó solo (19-11-2026, PN-54).

Yesid, al preguntarle si se arregla que la sugerencia no lo sepa (P-222, tercer
punto), escogió «Sí, que la mesa lo sepa»: «La sugerencia de la mesa también
mira lo que el motor contestó solo. No se le pone a la glosa un código que nadie
escribió».

El contestado automático solo defiende (`auto_responder_service`: «este camino
solo defiende») y no guarda el código de respuesta. Hasta hoy, sin código, la
sugerencia salía del tipo de glosa («Revisar antes de decidir» en una de tarifa)
aunque el hospital ya la hubiera defendido por escrito.

Lo que se cuida aquí:
- con escrito, sin código, sin nada aceptado y RESPONDIDA o RATIFICADA →
  «No aceptar», y la razón dice de qué día es el escrito y por qué no hay código;
- sin escrito, o si la glosa pide soportes, sigue como antes (por el tipo);
- con código, o con algo aceptado, manda lo de siempre;
- la glosa no se toca: no se le escribe ningún código.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import GlosaRecord, MesaConciliacionRecord, MesaLineaRecord
from app.services import acta_conciliacion_armar as armador
from app.services import sugerencia_mesa as sm

SIN = {"estado": "SIN_SOPORTES", "cuantos": 0}


def _glosa(**campos):
    base = {
        "id": 5,
        "factura": "HUS0000515888",
        "codigo_respuesta": "",
        "estado": "RATIFICADA",
        "valor_objetado": 300_000,
        "valor_aceptado": 0.0,
        "numero_nota_credito": "",
        "escrito_en": "2026-10-03T15:20:00+00:00",
    }
    base.update(campos)
    return base


class TestLaQueElMotorContestoSolo:
    @pytest.mark.parametrize("estado", ["RATIFICADA", "RESPONDIDA"])
    def test_se_sostiene_la_respuesta(self, estado):
        s = sm.sugerir("TA0201", 300_000, _glosa(estado=estado), SIN)

        assert s.accion == sm.NO_ACEPTAR
        assert s.razones[0] == (
            "En el trámite, el hospital contestó esta glosa sin aceptar nada (escrito del "
            "2026-10-03), GL-5: la defendió por escrito. El escrito no quedó con código de "
            "respuesta, como pasa cuando el motor la contesta solo. En la mesa se sostiene "
            "esa respuesta."
        )
        assert s.valor_aceptado == 0.0

    def test_antes_salia_por_el_tipo_de_glosa(self):
        """La misma glosa, sin la fecha del escrito: es lo que la mesa veía hasta hoy."""
        s = sm.sugerir("TA0201", 300_000, _glosa(escrito_en=""), SIN)
        assert s.accion == sm.REVISAR and "Glosa de tarifa" in s.razones[0]


class TestLoQueSigueComoAntes:
    @pytest.mark.parametrize("estado", ["REQUIERE_SOPORTES", "PENDIENTE_MANUAL", "PENDIENTE", ""])
    def test_la_que_no_se_contesto_sale_por_el_tipo(self, estado):
        s = sm.sugerir("TA0201", 300_000, _glosa(estado=estado), SIN)
        assert s.accion == sm.REVISAR

    def test_con_codigo_manda_el_codigo(self):
        s = sm.sugerir("TA0201", 300_000, _glosa(codigo_respuesta="RE9901"), SIN)
        assert s.accion == sm.NO_ACEPTAR and "(RE9901)" in s.razones[0]

    def test_con_algo_aceptado_se_revisa_con_lo_aceptado_a_la_vista(self):
        """P-260 (09-12-2026): decía «Aceptar en parte»; ahora «Revisar», y lo que se
        aceptó en el trámite va como dato."""
        s = sm.sugerir("TA0201", 300_000, _glosa(valor_aceptado=50_000), SIN)
        assert s.accion == sm.REVISAR and s.titulo == sm.TITULO_ACEPTADA_EN_PARTE
        assert s.aceptado_en_el_tramite == 50_000

    def test_la_extemporanea_sigue_siendo_extemporanea(self):
        s = sm.sugerir("TA0201", 300_000, _glosa(estado="EXTEMPORANEA"), SIN)
        assert "EXTEMPORÁNEA" in s.razones[0]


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


class TestEnLaMesaDeVerdad:
    def _mesa_con(self, db, glosa):
        mesa = MesaConciliacionRecord(nit="806008394", razon_social="MUTUAL SER", numero_acta="9")
        db.add(mesa)
        db.commit()
        db.add(
            MesaLineaRecord(
                mesa_id=mesa.id,
                glosa_id=glosa.id,
                factura=glosa.factura,
                factura_clave=armador.clave_factura(glosa.factura),
                cod_glosa=glosa.codigo_glosa,
                glosa_inicial=300_000,
            )
        )
        db.commit()
        return mesa

    def test_la_glosa_contestada_por_el_motor_sale_defendida_y_no_se_toca(self, db):
        g = GlosaRecord(
            eps="MUTUAL SER",
            paciente="P",
            factura="HUS0000548170",
            codigo_glosa="TA0201",
            valor_objetado=300_000,
            valor_aceptado=0.0,
            estado="RATIFICADA",
            dictamen="<p>La ESE HUS no acepta la glosa…</p>",
            dictamen_generado_en=datetime(2026, 10, 3, 15, 20, tzinfo=timezone.utc),
            modelo_ia="groq/llama",
        )
        db.add(g)
        db.commit()
        mesa = self._mesa_con(db, g)

        sugerencias = sm.sugerencias_de_la_mesa(db, mesa, {})

        (s,) = sugerencias.values()
        assert s["accion"] == sm.NO_ACEPTAR
        assert "escrito del 2026-10-03" in s["razones"][0]
        db.refresh(g)
        assert g.codigo_respuesta is None, "a la glosa no se le escribe ningún código"


class TestElDiaDelEscrito:
    def test_es_el_dia_en_bogota(self):
        """Las 02:00 del 4 de octubre en hora universal son el 3 en Bogotá."""
        assert sm._dia_del_escrito(datetime(2026, 10, 4, 2, 0, tzinfo=timezone.utc)) == (
            "2026-10-03"
        )

    @pytest.mark.parametrize("raro", [None, "", "ayer"])
    def test_sin_fecha_o_con_una_rara_queda_vacio(self, raro):
        assert sm._dia_del_escrito(raro) == ""


class TestElEscritoSeReconocePorSuTexto:
    """04-12-2026, primera corrida de la Radiografía de cartera en el PC: 5.314 glosas en
    disputa tenían el escrito sin la fecha, y la regla de PN-54 las mandaba por el tipo de
    glosa ($15.131 millones en «Revisar antes de decidir»). Lo propuso Claude: manda el
    texto, y la fecha queda en la razón."""

    def test_con_escrito_y_sin_fecha_se_sostiene(self):
        s = sm.sugerir("TA0201", 300_000, _glosa(escrito_en="", con_escrito=True), SIN)
        assert s.accion == sm.NO_ACEPTAR
        assert "(el motor no guardó la fecha del escrito), GL-5" in s.razones[0]

    def test_el_letrero_no_es_un_escrito_aunque_tenga_fecha(self):
        s = sm.sugerir("TA0201", 300_000, _glosa(con_escrito=False), SIN)
        assert s.accion == sm.REVISAR and "Glosa de tarifa" in s.razones[0]

    @pytest.mark.parametrize(
        "dictamen, hay",
        [
            ("<p>La ESE HUS no acepta la glosa…</p>", True),
            (None, False),
            ("   ", False),
            ("Glosa importada desde recepción. Pendiente de análisis.", False),
            ("GLOSA REQUIERE SOPORTES — pendiente de análisis con IA", False),
        ],
    )
    def test_los_datos_de_la_glosa_lo_dicen_por_el_texto(self, dictamen, hay):
        from types import SimpleNamespace

        g = SimpleNamespace(
            id=7,
            factura="HUS0000515888",
            codigo_glosa="TA0201",
            codigo_respuesta=None,
            estado="RESPONDIDA",
            valor_objetado=300_000,
            valor_aceptado=0.0,
            numero_nota_credito=None,
            dictamen=dictamen,
            dictamen_generado_en=None,
        )
        datos = sm.datos_de_la_glosa(g)
        assert datos["con_escrito"] is hay
        assert "dictamen" not in datos, "el texto no viaja en la sugerencia"
        accion = sm.sugerir("TA0201", 300_000, datos, SIN).accion
        assert accion == (sm.NO_ACEPTAR if hay else sm.REVISAR)

    def test_en_la_mesa_de_verdad_la_contestada_sin_fecha_sale_defendida(self, db):
        g = GlosaRecord(
            eps="MUTUAL SER",
            paciente="P",
            factura="HUS0000548171",
            codigo_glosa="TA0201",
            valor_objetado=300_000,
            valor_aceptado=0.0,
            estado="RESPONDIDA",
            dictamen="<p>La ESE HUS no acepta la glosa: la tarifa es la pactada…</p>",
        )
        db.add(g)
        db.commit()
        mesa = TestEnLaMesaDeVerdad()._mesa_con(db, g)

        (s,) = sm.sugerencias_de_la_mesa(db, mesa, {}).values()
        assert s["accion"] == sm.NO_ACEPTAR
        assert "el motor no guardó la fecha del escrito" in s["razones"][0]
        db.refresh(g)
        assert g.codigo_respuesta is None and g.dictamen_generado_en is None
