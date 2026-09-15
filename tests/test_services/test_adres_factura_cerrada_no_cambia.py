"""Una factura CERRADA conserva las cifras con las que se respondió.

15-09-2026, pedido de Yesid mientras se estaba haciendo el arreglo del tope:

    «LO QUE YA ESTA EN EL SISTEMA DEJARLO ASI PORQUE YA HAY UN PAQUETE DE
     FACTURAS QUE TODAS ESTAN CERRADAS Y SI ESO SE VUELVE A CORREGIR YA NOS
     QUEDARIA MAL LO QUE TENEMOS ENTONCES LA IDEA ES ARREGLAR PAQUETES SUBIDOS
     QUE NO ESTEN COMPLETOS»

Tiene toda la razón, y es lo que hace delicado este arreglo: el tope no solo
manda de ahora en adelante, también **vuelve a calcular** lo que ya estaba.
Una factura cerrada ya se respondió y se radicó; si el sistema le cambia la
cifra, el papel que tiene el ADRES deja de coincidir con el que tiene el
hospital, y el que queda mal es el hospital.

Entonces: **CERRADA se queda como está. Abierta se arregla.**
"""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import FacturaAdresRecord, GlosaAdresRecord, PaqueteAdresRecord
from app.services.preauditoria_adres import consultar_factura, texto_respuesta_factura

# El caso real: el FACTOR RH de la HUS405985, glosado por dos causales sobre un
# servicio facturado una sola vez, con las dos aceptadas.
RH = dict(
    factura_clave="405985",
    factura="HUS405985",
    codigo="19399",
    descripcion="Factor Rh anti D o factor D",
    cant_reclamada=1.0,
    cant_aprobada=0.0,
    valor_glosado=104300.0,
    valor_aceptado=104300.0,
    decision="SE ACEPTA",
    cantidad_aceptada="1",
    # Así quedan en la base las 18 filas de esa factura: la marca se calcula en
    # el cargue mirando renglones seguidos, y ahí vienen salteados.
    cuenta_valor=True,
)


@pytest.fixture
def db():
    eng = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    s = sessionmaker(bind=eng)()
    yield s
    s.close()


def _paquete(db, estado: str) -> int:
    paq = PaqueteAdresRecord(numero_paquete="31078", archivo="r.xlsx", importado_por="coord")
    db.add(paq)
    db.flush()
    for causal in ("4308", "3209"):
        db.add(GlosaAdresRecord(paquete_id=paq.id, causal_codigo=causal, **RH))
    db.add(
        FacturaAdresRecord(
            paquete_id=paq.id,
            factura_clave="405985",
            factura="HUS405985",
            estado=estado,
            cerrada_por="gestor@hus.gov.co" if estado == "CERRADA" else None,
        )
    )
    db.commit()
    return paq.id


class TestLaFacturaCerrada:
    def test_conserva_el_total_con_el_que_se_respondio(self, db):
        """$208.600: la cifra de ese día. Equivocada, pero es la que se radicó."""
        pid = _paquete(db, "CERRADA")
        d = consultar_factura(db, "HUS405985", paquete_id=pid)
        assert d["resumen"]["valor_aceptado"] == 208600.0

    def test_la_carta_sale_igual_que_el_dia_que_se_radico(self, db):
        pid = _paquete(db, "CERRADA")
        encabezado = texto_respuesta_factura(db, "HUS405985", paquete_id=pid).split("\n")[0]
        assert "$208.600" in encabezado, encabezado

    def test_pero_el_aviso_si_le_dice_al_gestor_que_el_servicio_viene_repetido(self, db):
        """No se le cambia la cifra, pero tampoco se le esconde el problema."""
        pid = _paquete(db, "CERRADA")
        avisos = consultar_factura(db, "HUS405985", paquete_id=pid)["items_repetidos"]
        assert len(avisos) == 1
        assert avisos[0]["codigo"] == "19399"
        assert avisos[0]["servicios"] == 1


class TestLaFacturaQueSIGUEABIERTA:
    @pytest.mark.parametrize("estado", ["PENDIENTE", "EN PROCESO"])
    def test_se_arregla(self, db, estado):
        pid = _paquete(db, estado)
        d = consultar_factura(db, "HUS405985", paquete_id=pid)
        assert d["resumen"]["valor_aceptado"] == 104300.0

    @pytest.mark.parametrize("estado", ["PENDIENTE", "EN PROCESO"])
    def test_y_la_carta_tambien(self, db, estado):
        pid = _paquete(db, estado)
        encabezado = texto_respuesta_factura(db, "HUS405985", paquete_id=pid).split("\n")[0]
        assert "$104.300" in encabezado, encabezado
        assert "$208.600" not in encabezado


class TestAlReabrirla:
    def test_una_factura_reabierta_ya_se_arregla(self, db):
        """Reabrir es decir «hay que corregir algo»: ahí sí entra el arreglo."""
        pid = _paquete(db, "CERRADA")
        ficha = db.query(FacturaAdresRecord).one()
        ficha.estado = "EN PROCESO"
        ficha.reabierta_por = "gestor@hus.gov.co"
        db.commit()
        d = consultar_factura(db, "HUS405985", paquete_id=pid)
        assert d["resumen"]["valor_aceptado"] == 104300.0
