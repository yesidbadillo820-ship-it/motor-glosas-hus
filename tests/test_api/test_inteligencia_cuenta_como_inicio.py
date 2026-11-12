"""«Inteligencia» cuenta lo vencido con la misma regla de Inicio y de la Bandeja.

12-11-2026 (PN-36), de la prueba y error de «Expediente». «Inteligencia» se abre
desde ahí y llevaba caída desde el 19-08. Al devolverle sus dos piezas volvió a
cargar, pero contaba por su lado: miraba los días **guardados** al importar, con
su propio plazo de «5 días». En la copia de prueba decía 4.728 vencidas cuando
Inicio, la Bandeja y «Vencimientos» decían 3.417: más vencidas que glosas
abiertas (3.787).

Ahora pide la cuenta de ellas (`bandeja_glosas.abiertas_y_plazos`, PN-22 y
PN-24): el plazo **vivo**, en días hábiles, y con su mismo umbral de «críticas».
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import ROL_SUPER_ADMIN, GlosaRecord, UsuarioRecord
from app.services import bandeja_glosas
from app.services import centro_inteligencia as ci
from app.services.vencimiento_dinamico import umbral_critico

ADMINISTRACION = UsuarioRecord(
    id=1, email="admin@ejemplo.test", nombre="Administración", rol=ROL_SUPER_ADMIN, activo=1
)
HOY = datetime.now(timezone.utc)


@pytest.fixture
def db():
    motor = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(motor)
    s = sessionmaker(bind=motor)()
    try:
        yield s
    finally:
        s.close()
        motor.dispose()


def _glosa(db, *, guardados=None, recibida_hace=None, valor=1_000_000, **mas) -> GlosaRecord:
    """`guardados`: los días que quedaron escritos al importar. `recibida_hace`:
    hace cuántos días corridos llegó (de ahí sale el plazo vivo)."""
    datos = {
        "eps": "ENTIDAD FICTICIA A",
        "codigo_glosa": "TA0601",
        "valor_objetado": valor,
        "estado": "PENDIENTE",
        "etapa": "RESPUESTA A GLOSA",
        "dias_restantes": guardados,
    }
    if recibida_hace is not None:
        datos["fecha_recepcion"] = HOY - timedelta(days=recibida_hace)
    datos.update(mas)
    g = GlosaRecord(**datos)
    db.add(g)
    db.commit()
    if guardados is None:
        # La columna nace con «0» (que se lee «vence hoy»): para una glosa SIN
        # plazo hay que dejarla vacía a propósito.
        db.query(GlosaRecord).filter(GlosaRecord.id == g.id).update({"dias_restantes": None})
        db.commit()
    return g


def _vencidas(db) -> dict:
    return next((a for a in ci._vencimientos(db) if "VENCIDAS" in a["titulo"]), {})


def _por_vencer(db) -> dict:
    return next((a for a in ci._vencimientos(db) if "vence" in a["titulo"]), {})


class TestCuentaConElPlazoVivo:
    def test_los_dias_guardados_ya_no_mandan(self, db):
        """La columna guardada se escribe al importar y queda congelada."""
        # Llegó hoy: le quedan sus 15 días hábiles, diga lo que diga lo guardado.
        _glosa(db, guardados=-3, recibida_hace=0)
        # Llegó hace dos meses: está vencida, aunque lo guardado diga «10».
        vieja = _glosa(db, guardados=10, recibida_hace=60, valor=2_500_000)

        vencidas = _vencidas(db)

        assert vencidas["cantidad"] == 1
        assert vencidas["ids"] == [vieja.id]
        assert vencidas["valor_en_juego"] == 2_500_000

    def test_la_que_vence_hoy_no_esta_vencida(self, db):
        """Con «0 días» la daba por vencida; hoy es su último día."""
        ultima = _glosa(db, guardados=0)

        assert _vencidas(db) == {}
        assert _por_vencer(db)["ids"] == [ultima.id]

    def test_por_vencer_es_el_umbral_de_las_criticas_y_no_cinco_dias(self, db):
        umbral = umbral_critico()
        en_el_borde = _glosa(db, guardados=umbral)
        _glosa(db, guardados=umbral + 1)  # antes entraba: su plazo era «5 días»

        por_vencer = _por_vencer(db)

        assert por_vencer["cantidad"] == 1 and por_vencer["ids"] == [en_el_borde.id]
        assert f"vencen en {umbral} día(s) hábil(es) o menos" in por_vencer["titulo"]

    def test_la_cerrada_por_su_escrito_no_compite_contra_el_reloj(self, db):
        """Solo miraba el estado: una glosa ya radicada ante la entidad seguía
        saliendo como vencida."""
        _glosa(db, guardados=-9, workflow_state="RADICADA_EN_EPS")
        _glosa(db, guardados=-9, estado="LEVANTADA")
        _glosa(db, guardados=-9, estado="DUPLICADA_OCULTA")

        assert ci._vencimientos(db) == []


class TestEsLaMismaCuentaDeInicio:
    def test_dan_lo_mismo_con_el_mismo_juego_de_glosas(self, db):
        _glosa(db, guardados=-3, recibida_hace=0)
        _glosa(db, guardados=10, recibida_hace=60, valor=2_500_000)
        _glosa(db, guardados=9, recibida_hace=45, valor=700_000)
        _glosa(db, guardados=0, valor=300_000)
        _glosa(db, guardados=2, valor=40_000)
        _glosa(db, guardados=5)
        _glosa(db, guardados=-9, estado="ACEPTADA")
        _glosa(db, guardados=-9, estado="DUPLICADA_OCULTA")
        _glosa(db, guardados=None)  # sin plazo: no cuenta en ninguna

        inicio = bandeja_glosas.resumen(db, ADMINISTRACION, alcance="todas")["por_vencer"]
        vencidas, por_vencer = _vencidas(db), _por_vencer(db)

        assert (vencidas["cantidad"], vencidas["valor_en_juego"]) == (
            inicio["vencidas"],
            inicio["valor_vencidas"],
        )
        assert (por_vencer["cantidad"], por_vencer["valor_en_juego"]) == (
            inicio["glosas"],
            inicio["valor"],
        )
        assert (vencidas["cantidad"], por_vencer["cantidad"]) == (2, 2)

    def test_nunca_dice_mas_vencidas_que_abiertas(self, db):
        for _ in range(4):
            _glosa(db, guardados=-5)
        for _ in range(6):
            _glosa(db, guardados=-5, estado="LEVANTADA")

        abiertas = bandeja_glosas.resumen(db, ADMINISTRACION, alcance="todas")["abiertas"]

        assert _vencidas(db)["cantidad"] == 4 <= abiertas["glosas"]


class TestLoQueDice:
    def test_los_miles_van_con_punto_como_en_inicio(self):
        assert ci._miles(3417) == "3.417"
        assert ci._miles(186) == "186"
        assert ci._miles(1_234_567) == "1.234.567"

    def test_nombra_diez_y_empieza_por_la_mas_atrasada(self, db):
        """Mandaba el número de todas las vencidas (miles) en cada consulta."""
        numeros = [_glosa(db, guardados=-dias).id for dias in range(1, 16)]

        ids = _vencidas(db)["ids"]

        assert ids == list(reversed(numeros))[:10]
        assert _vencidas(db)["cantidad"] == 15

    def test_sin_nada_contra_el_reloj_no_inventa_frentes(self, db):
        _glosa(db, guardados=12)
        _glosa(db, guardados=None)

        assert ci._vencimientos(db) == []

    def test_abiertas_y_plazos_no_manda_los_numeros_si_no_se_los_piden(self, db):
        """Inicio y el Mando ejecutivo la piden sin ellos: su respuesta no cambia."""
        _glosa(db, guardados=-5)
        todas = db.query(GlosaRecord)

        assert "ids_vencidas" not in bandeja_glosas.abiertas_y_plazos(todas)
        con = bandeja_glosas.abiertas_y_plazos(todas, con_ids=3)
        assert len(con["ids_vencidas"]) == 1 and con["ids_por_vencer"] == []
