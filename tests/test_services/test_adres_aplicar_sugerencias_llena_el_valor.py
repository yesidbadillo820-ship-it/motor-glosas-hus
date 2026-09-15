"""«Aplicar sugerencias» no puede aceptar por $0 — 19-08-2026.

`aplicar_sugerencias` copiaba la sugerencia a la decisión y no tocaba el valor
aceptado. Cuando la sugerencia aprendida del equipo era «SE ACEPTA», la glosa
quedaba aceptada con valor CERO, y la carta que se radica salía así:

    «SE IDENTIFICAN HALLAZGOS ... POR GLOSA ACEPTADA PARCIAL POR VALOR DE $0»
      3106-SE ACEPTA-OMEPRAZOL CAPSULAS ... POR VALOR DE $100.006

Declaraba aceptar $0 mientras enumeraba ítem por ítem lo que sí aceptaba, y el
hospital perdía el registro de cuánta plata reconoció. Por el camino de a una
glosa la pantalla sí llenaba el valor; por el camino en bloque, nadie.
"""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import GlosaAdresRecord, PaqueteAdresRecord
from app.services.preauditoria_adres import aplicar_sugerencias, consultar_factura


@pytest.fixture
def db():
    eng = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    s = sessionmaker(bind=eng)()
    yield s
    s.close()


def _paquete(db, glosas: list[dict]) -> int:
    paq = PaqueteAdresRecord(numero_paquete="31068", archivo="r.xlsx", importado_por="p")
    db.add(paq)
    db.flush()
    for g in glosas:
        base = dict(
            paquete_id=paq.id,
            factura_clave="311371",
            factura="HUS311371",
            codigo="19942122-09",
            descripcion="OMEPRAZOL CAPSULAS",
            causal_codigo="3106",
            cant_reclamada=3.0,
            cant_aprobada=1.0,
            valor_glosado=100006.0,
            cuenta_valor=True,
        )
        base.update(g)
        db.add(GlosaAdresRecord(**base))
    db.commit()
    return paq.id


class TestAceptarEnBloque:
    def test_aceptar_llena_el_valor_aceptado(self, db):
        pid = _paquete(db, [{"sugerencia": "SE ACEPTA", "confianza": "APRENDIDA"}])
        assert aplicar_sugerencias(db, paquete_id=pid, usuario="coord") == 1
        g = db.query(GlosaAdresRecord).one()
        assert g.decision == "SE ACEPTA"
        assert g.valor_aceptado == 100006.0, "aceptó sin decir cuánta plata"

    def test_aceptar_llena_la_cantidad_glosada_no_la_reclamada(self, db):
        """Reclamó 3, le aprobaron 1: en discusión hay 2, no 3."""
        pid = _paquete(db, [{"sugerencia": "SE ACEPTA", "confianza": "APRENDIDA"}])
        aplicar_sugerencias(db, paquete_id=pid, usuario="coord")
        assert db.query(GlosaAdresRecord).one().cantidad_aceptada == "2"

    def test_el_kpi_de_la_factura_deja_de_decir_cero(self, db):
        pid = _paquete(db, [{"sugerencia": "SE ACEPTA", "confianza": "APRENDIDA"}])
        aplicar_sugerencias(db, paquete_id=pid, usuario="coord")
        d = consultar_factura(db, "HUS311371", paquete_id=pid)
        assert d["resumen"]["valor_aceptado"] == 100006.0

    def test_objetar_o_subsanar_no_reconoce_plata(self, db):
        pid = _paquete(
            db,
            [
                {"sugerencia": "SE OBJETA", "confianza": "REGLA"},
                {"sugerencia": "SE SUBSANA", "confianza": "REGLA", "causal_codigo": "3201"},
            ],
        )
        assert aplicar_sugerencias(db, paquete_id=pid, usuario="coord") == 2
        assert all(not (g.valor_aceptado or 0) for g in db.query(GlosaAdresRecord).all()), (
            "objetar o subsanar no reconoce plata"
        )

    def test_no_pisa_un_valor_que_el_gestor_ya_habia_puesto(self, db):
        """Si el gestor aceptó parcial a mano, el bloque no se lo sube."""
        pid = _paquete(
            db,
            [{"sugerencia": "SE ACEPTA", "confianza": "APRENDIDA", "valor_aceptado": 40000.0}],
        )
        aplicar_sugerencias(db, paquete_id=pid, usuario="coord")
        assert db.query(GlosaAdresRecord).one().valor_aceptado == 40000.0

    def test_glosa_de_tarifa_declara_la_cantidad_reclamada(self, db):
        """1 reclamado y 1 aprobado: no le quitaron ítems, le bajaron el precio."""
        pid = _paquete(
            db,
            [
                {
                    "sugerencia": "SE ACEPTA",
                    "confianza": "APRENDIDA",
                    "cant_reclamada": 1.0,
                    "cant_aprobada": 1.0,
                    "valor_glosado": 100.0,
                }
            ],
        )
        aplicar_sugerencias(db, paquete_id=pid, usuario="coord")
        assert db.query(GlosaAdresRecord).one().cantidad_aceptada == "1"


class TestNoSeDeclaraDobleNiEnBloque:
    def test_el_mismo_item_en_dos_causales_se_acepta_una_vez(self, db):
        """El caso del TAC, pero llegando por el botón de aplicar sugerencias."""
        pid = _paquete(
            db,
            [
                {"sugerencia": "SE ACEPTA", "confianza": "APRENDIDA", "causal_codigo": "3209"},
                {
                    "sugerencia": "SE ACEPTA",
                    "confianza": "APRENDIDA",
                    "causal_codigo": "3106",
                    "cuenta_valor": False,
                },
            ],
        )
        aplicar_sugerencias(db, paquete_id=pid, usuario="coord")
        d = consultar_factura(db, "HUS311371", paquete_id=pid)
        assert d["resumen"]["valor_aceptado"] == 100006.0, "se declaró el doble"
        assert d["resumen"]["valor_aceptado"] <= d["resumen"]["valor_glosado"]


class TestNoLlenaDosVecesElMismoServicio:
    """15-09-2026. El botón masivo escribía la plata dos veces él solo.

    Factura HUS405985: el CUPS 19399 (FACTOR RH ANTI D, $104.300) viene glosado
    con la causal 4308 y otra vez con la 3209, sobre un servicio que el hospital
    facturó UNA sola vez. Un clic en «aplicar sugerencias» le ponía $104.300 a
    cada renglón. La doble declaración no la escribía la persona: la escribía el
    sistema.
    """

    def _rh(self, db, **cambios):
        comun = dict(
            factura_clave="405985",
            factura="HUS405985",
            codigo="19399",
            descripcion="Factor Rh anti D o factor D",
            cant_reclamada=1.0,
            cant_aprobada=0.0,
            valor_glosado=104300.0,
            sugerencia="SE ACEPTA",
            confianza="APRENDIDA",
        )
        return _paquete(
            db,
            [
                {**comun, "causal_codigo": "4308", **cambios.get("a", {})},
                {**comun, "causal_codigo": "3209", **cambios.get("b", {})},
            ],
        )

    def test_solo_un_renglon_se_lleva_la_plata(self, db):
        pid = self._rh(db)
        aplicar_sugerencias(db, paquete_id=pid, usuario="coord")
        valores = sorted(g.valor_aceptado or 0 for g in db.query(GlosaAdresRecord).all())
        assert valores == [0.0, 104300.0], valores

    def test_las_dos_quedan_decididas_igual(self, db):
        """No se le quita el trabajo a nadie: las dos quedan SE ACEPTA."""
        pid = self._rh(db)
        aplicar_sugerencias(db, paquete_id=pid, usuario="coord")
        assert {g.decision for g in db.query(GlosaAdresRecord).all()} == {"SE ACEPTA"}

    def test_si_la_medica_ya_acepto_en_su_causal_no_se_vuelve_a_escribir(self, db):
        """El caso real: la médica aceptó primero, el gestor aplica después."""
        pid = self._rh(db, a={"decision": "SE ACEPTA", "valor_aceptado": 104300.0})
        aplicar_sugerencias(db, paquete_id=pid, usuario="coord")
        total = sum(g.valor_aceptado or 0 for g in db.query(GlosaAdresRecord).all())
        assert total == 104300.0

    def test_al_adres_se_le_declara_el_servicio_una_sola_vez(self, db):
        pid = self._rh(db)
        aplicar_sugerencias(db, paquete_id=pid, usuario="coord")
        d = consultar_factura(db, "HUS405985", paquete_id=pid)
        assert d["resumen"]["valor_aceptado"] == 104300.0

    def test_con_la_causal_repetida_si_se_llenan_las_dos(self, db):
        """Dos renglones con la MISMA causal pueden ser dos servicios de verdad.

        Ahí el sistema no adivina: llena las dos y el aviso de la pantalla le
        dice al gestor que lo revise contra el detallado.
        """
        pid = self._rh(db, b={"causal_codigo": "4308"})
        aplicar_sugerencias(db, paquete_id=pid, usuario="coord")
        valores = sorted(g.valor_aceptado or 0 for g in db.query(GlosaAdresRecord).all())
        assert valores == [104300.0, 104300.0]
