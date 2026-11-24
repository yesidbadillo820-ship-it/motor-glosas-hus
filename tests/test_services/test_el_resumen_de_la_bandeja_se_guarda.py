"""El resumen de la bandeja se guarda 30 segundos (T4.3 del encargo del 23-11-2026).

El resumen (las cifras de las pestañas y de Inicio) se pide al abrir la bandeja, al abrir
Inicio y en cada cambio de filtro, y cada vez contaba todo. Ahora se guarda 30 segundos en
la memoria del proceso (`bandeja_glosas.resumen`). Lo que se cuida aquí:
- veinte pedidos seguidos dan lo mismo que el primero, y solo el primero cuenta;
- un cambio a una glosa que pasa por el motor (responder, radicar, borrar, en lote) se ve
  de inmediato: los oyentes borran lo guardado al confirmarse;
- cada quien tiene sus cifras: la llave lleva el usuario (el gestor ve lo suyo aun en
  «Todas»), y dos bases no comparten cifras;
- a los 30 segundos se vuelve a contar;
- si mientras se contaba se confirmó un cambio, eso que se contó no se guarda.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine, update
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import GlosaRecord, UsuarioRecord
from app.services import bandeja_glosas as svc

COORD = "coord@prueba.local"
YO = "gestor@prueba.local"
OTRA = "otra@prueba.local"


def _base():
    eng = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    s = sessionmaker(bind=eng)()
    for i, (correo, rol) in enumerate(
        [(COORD, "COORDINADOR"), (YO, "AUDITOR"), (OTRA, "AUDITOR")], start=1
    ):
        s.add(UsuarioRecord(id=i, email=correo, nombre=correo.upper(), rol=rol, activo=1))
    hoy = datetime(2026, 11, 20, 12, 0)
    for n in range(1, 13):
        s.add(
            GlosaRecord(
                eps="COOSALUD" if n % 2 else "SANITAS",
                paciente="PACIENTE DE PRUEBA",
                factura=f"HUS0000960{n:03d}",
                codigo_glosa="TA0201",
                etapa="RESPUESTA",
                valor_objetado=1000 * n,
                valor_aceptado=0,
                estado="PENDIENTE",
                auditor_email=YO if n <= 8 else OTRA,
                fecha_recepcion=hoy - timedelta(days=n),
            )
        )
    s.commit()
    return eng, s


@pytest.fixture
def db():
    eng, s = _base()
    yield s
    s.close()
    eng.dispose()


def _usuario(db, correo):
    return db.query(UsuarioRecord).filter(UsuarioRecord.email == correo).one()


def _contar_las_veces(monkeypatch) -> list[int]:
    veces: list[int] = []
    original = svc._resumen_sin_cache

    def contando(*a, **k):
        veces.append(1)
        return original(*a, **k)

    monkeypatch.setattr(svc, "_resumen_sin_cache", contando)
    return veces


def test_veinte_pedidos_seguidos_cuentan_una_sola_vez(db, monkeypatch):
    veces = _contar_las_veces(monkeypatch)
    coord = _usuario(db, COORD)
    primero = svc.resumen(db, coord, alcance="todas")
    for _ in range(19):
        assert svc.resumen(db, coord, alcance="todas") == primero
    assert len(veces) == 1
    assert primero["abiertas"]["glosas"] == 12


def test_lo_guardado_no_se_puede_dañar_desde_afuera(db):
    coord = _usuario(db, COORD)
    primero = svc.resumen(db, coord, alcance="todas")
    primero["abiertas"]["glosas"] = 999
    assert svc.resumen(db, coord, alcance="todas")["abiertas"]["glosas"] == 12


def test_un_cambio_a_una_glosa_se_ve_de_inmediato(db):
    coord = _usuario(db, COORD)
    assert svc.resumen(db, coord, alcance="todas")["abiertas"]["glosas"] == 12
    g = db.query(GlosaRecord).first()
    g.estado = "LEVANTADA"  # la entidad la levantó: ya no está abierta
    db.commit()
    assert svc.resumen(db, coord, alcance="todas")["abiertas"]["glosas"] == 11


def test_un_cambio_en_lote_tambien(db):
    coord = _usuario(db, COORD)
    assert svc.resumen(db, coord, alcance="todas")["abiertas"]["glosas"] == 12
    db.execute(update(GlosaRecord).where(GlosaRecord.eps == "SANITAS").values(estado="ACEPTADA"))
    db.commit()
    assert svc.resumen(db, coord, alcance="todas")["abiertas"]["glosas"] == 6


def test_una_glosa_que_llega_o_se_borra_se_ve(db):
    coord = _usuario(db, COORD)
    assert svc.resumen(db, coord, alcance="todas")["abiertas"]["glosas"] == 12
    db.add(
        GlosaRecord(
            eps="COOSALUD",
            paciente="PACIENTE DE PRUEBA",
            factura="HUS0000961001",
            codigo_glosa="SO0101",
            etapa="RESPUESTA",
            valor_objetado=5000,
            valor_aceptado=0,
            estado="PENDIENTE",
            auditor_email=YO,
            fecha_recepcion=datetime(2026, 11, 21),
        )
    )
    db.commit()
    assert svc.resumen(db, coord, alcance="todas")["abiertas"]["glosas"] == 13
    db.delete(db.query(GlosaRecord).filter(GlosaRecord.factura == "HUS0000961001").one())
    db.commit()
    assert svc.resumen(db, coord, alcance="todas")["abiertas"]["glosas"] == 12


def test_lo_que_se_deshace_no_cambia_las_cifras(db, monkeypatch):
    coord = _usuario(db, COORD)
    primero = svc.resumen(db, coord, alcance="todas")
    g = db.query(GlosaRecord).first()
    g.estado = "LEVANTADA"
    db.flush()
    db.rollback()
    veces = _contar_las_veces(monkeypatch)
    assert svc.resumen(db, coord, alcance="todas") == primero
    assert veces == [], "nada cambió: sigue lo guardado"


def test_cada_quien_tiene_sus_cifras(db):
    """La llave lleva el usuario: el gestor ve lo suyo aun en «Todas»."""
    coord = _usuario(db, COORD)
    yo = _usuario(db, YO)
    otra = _usuario(db, OTRA)
    assert svc.resumen(db, coord, alcance="todas")["abiertas"]["glosas"] == 12
    assert svc.resumen(db, yo, alcance="mias")["abiertas"]["glosas"] == 8
    assert svc.resumen(db, otra, alcance="mias")["abiertas"]["glosas"] == 4
    # Y otra vez, ya guardadas: cada una sigue siendo la suya.
    assert svc.resumen(db, yo, alcance="mias")["abiertas"]["glosas"] == 8
    assert svc.resumen(db, coord, alcance="todas")["abiertas"]["glosas"] == 12


def test_la_entidad_es_parte_de_la_llave(db):
    coord = _usuario(db, COORD)
    assert svc.resumen(db, coord, alcance="todas", entidad="COOSALUD")["abiertas"]["glosas"] == 6
    assert svc.resumen(db, coord, alcance="todas")["abiertas"]["glosas"] == 12


def test_dos_bases_no_comparten_cifras():
    eng1, s1 = _base()
    eng2, s2 = _base()
    try:
        s2.query(GlosaRecord).filter(GlosaRecord.eps == "SANITAS").delete()
        s2.commit()
        svc.olvidar_resumen()
        c1, c2 = _usuario(s1, COORD), _usuario(s2, COORD)
        assert svc.resumen(s1, c1, alcance="todas")["abiertas"]["glosas"] == 12
        assert svc.resumen(s2, c2, alcance="todas")["abiertas"]["glosas"] == 6
    finally:
        s1.close()
        s2.close()
        eng1.dispose()
        eng2.dispose()


def test_a_los_30_segundos_se_vuelve_a_contar(db, monkeypatch):
    import time

    reloj = [1000.0]
    monkeypatch.setattr(time, "monotonic", lambda: reloj[0])
    veces = _contar_las_veces(monkeypatch)
    coord = _usuario(db, COORD)
    svc.resumen(db, coord, alcance="todas")
    reloj[0] += svc.RESUMEN_SEGUNDOS - 1
    svc.resumen(db, coord, alcance="todas")
    assert len(veces) == 1
    reloj[0] += 2
    svc.resumen(db, coord, alcance="todas")
    assert len(veces) == 2


def test_lo_contado_durante_un_cambio_no_se_guarda(db, monkeypatch):
    """Si un cambio se confirma mientras se cuenta, eso que se contó ya es viejo: se
    devuelve, pero no queda guardado."""
    coord = _usuario(db, COORD)
    original = svc._resumen_sin_cache

    def con_un_cambio_en_medio(*a, **k):
        datos = original(*a, **k)
        svc.olvidar_resumen()  # lo que hace el oyente cuando otro confirma un cambio
        return datos

    monkeypatch.setattr(svc, "_resumen_sin_cache", con_un_cambio_en_medio)
    svc.resumen(db, coord, alcance="todas")
    veces = _contar_las_veces(monkeypatch)
    svc.resumen(db, coord, alcance="todas")
    assert len(veces) == 1, "no había nada guardado: volvió a contar"
