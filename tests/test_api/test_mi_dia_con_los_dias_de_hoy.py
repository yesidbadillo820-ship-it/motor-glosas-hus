"""«Mi día» de la página de siempre cuenta con los días de HOY (03-12-2026).

Cinco recuadros de «Mi día» (los que sí llama `static/index.html`) le dicen al gestor qué
tiene contra el reloj: el aviso rojo de críticas, la lista de chequeo, las sugerencias de
orden, los avances rápidos y las observaciones. Los cinco contaban con la columna guardada
`dias_restantes`, que se escribe al analizar o al importar y no se vuelve a contar (P-305):

- una glosa ya vencida que tenía guardado «10» no salía en el aviso rojo;
- una que tenía guardado «1» seguía saliendo crítica con 12 días por delante;
- una ya radicada en la entidad salía «vencida», cuando su plazo ya no corre.

Ahora cuentan con la regla de la Bandeja y de Vencimientos: los días de hoy mientras la
glosa siga en juego (`vencimiento_dinamico.dias_si_corre`, `bandeja_glosas.con_plazo_hasta`),
con el umbral del área para «crítica» (PN-24) y «vencida» por debajo de 0 (PN-23).
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_utc
from app.database import Base, get_db
from app.models.db import GlosaRecord, UsuarioRecord
from app.services import vencimiento_dinamico as vd

RAIZ = Path(__file__).resolve().parents[2]


def recibida_para_que_queden(dias: int) -> datetime:
    dia = date.today()
    for _ in range(400):
        if vd.dias_restantes_hoy(dia) == dias:
            return datetime(dia.year, dia.month, dia.day, 9, 0)
        dia -= timedelta(days=1)
    raise AssertionError(f"no hay una fecha con {dias} días")  # pragma: no cover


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


@pytest.fixture
def cliente(db):
    from app.api.deps import get_usuario_actual
    from app.main import app

    usuario = UsuarioRecord(id=1, email="alice@hus.com", nombre="Alice", rol="AUDITOR", activo=1)
    app.dependency_overrides[get_db] = lambda: iter([db]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def glosa(db, gid, *, guardado, quedan=None, estado="RADICADA", flujo=None, gestor="Alice", **mas):
    datos = dict(
        id=gid,
        eps="NUEVA EPS",
        paciente="X",
        codigo_glosa="TA0201",
        factura=f"HUS{gid:010d}",
        valor_objetado=1_000_000,
        etapa="RESPUESTA A GLOSA",
        estado=estado,
        workflow_state=flujo,
        creado_en=ahora_utc(),
        gestor_nombre=gestor,
        dias_restantes=guardado,
        fecha_recepcion=recibida_para_que_queden(quedan) if quedan is not None else None,
    )
    datos.update(mas)
    db.add(GlosaRecord(**datos))
    db.commit()


def _contra_el_reloj(db):
    """Una de cada clase: lo guardado dice una cosa y la cuenta de hoy, otra."""
    glosa(db, 1, guardado=10, quedan=-4)  # vencida hace 4, guardada como si faltara
    glosa(db, 2, guardado=10, quedan=0)  # vence hoy
    glosa(db, 3, guardado=10, quedan=3)  # en el umbral del área
    glosa(db, 4, guardado=1, quedan=4)  # ya no es crítica, aunque guarde «1»
    glosa(db, 5, guardado=-2, quedan=12)  # con tiempo, aunque guarde «-2»
    glosa(db, 6, guardado=-9, quedan=-30, estado="RESPONDIDA", flujo="RADICADA_EN_EPS")
    glosa(db, 7, guardado=10, quedan=-8, gestor="Bob")  # de otra persona


class TestElAvisoRojoDeCriticas:
    def test_escoge_y_ordena_con_los_dias_de_hoy(self, db, cliente):
        _contra_el_reloj(db)
        d = cliente.get("/usuarios/yo/glosas-criticas").json()
        assert [(x["glosa_id"], x["dias_restantes"]) for x in d["items"]] == [
            (1, -4),
            (2, 0),
            (3, 3),
        ]
        assert d["total_criticas"] == 3 and d["vencidas"] == 1
        assert [x["es_vencida"] for x in d["items"]] == [True, False, False]

    def test_dice_el_umbral_del_area(self, db, cliente):
        _contra_el_reloj(db)
        assert (
            cliente.get("/usuarios/yo/glosas-criticas").json()["umbral_dias"] == vd.umbral_critico()
        )

    def test_el_umbral_lo_manda_el_area_no_un_3_fijo(self, db, cliente, monkeypatch):
        monkeypatch.setenv("VENCIMIENTOS_DIAS_CRITICA", "4")
        _contra_el_reloj(db)
        d = cliente.get("/usuarios/yo/glosas-criticas").json()
        assert d["umbral_dias"] == 4
        assert [x["glosa_id"] for x in d["items"]] == [1, 2, 3, 4]

    def test_sin_fechas_vale_el_numero_guardado(self, db, cliente):
        glosa(db, 1, guardado=2)
        glosa(db, 2, guardado=9)
        d = cliente.get("/usuarios/yo/glosas-criticas").json()
        assert [(x["glosa_id"], x["dias_restantes"]) for x in d["items"]] == [(1, 2)]

    def test_la_pagina_lee_el_umbral(self):
        pagina = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
        assert "a 3 días o menos del vencimiento" not in pagina
        assert "(d.umbral_dias||3)" in pagina


class TestLaListaDeChequeo:
    def test_vencidas_y_criticas_con_los_dias_de_hoy(self, db, cliente):
        _contra_el_reloj(db)
        items = {i["id"]: i for i in cliente.get("/usuarios/yo/checklist-personal").json()["items"]}
        assert (items["vencidas"]["count"], items["vencidas"]["glosa_ids"]) == (1, [1])
        assert (items["criticas"]["count"], sorted(items["criticas"]["glosa_ids"])) == (2, [2, 3])
        assert items["criticas"]["titulo"] == f"Glosas críticas (≤ {vd.umbral_critico()} días)"

    def test_el_umbral_lo_manda_el_area_no_un_3_fijo(self, db, cliente, monkeypatch):
        monkeypatch.setenv("VENCIMIENTOS_DIAS_CRITICA", "4")
        _contra_el_reloj(db)
        items = {i["id"]: i for i in cliente.get("/usuarios/yo/checklist-personal").json()["items"]}
        assert sorted(items["criticas"]["glosa_ids"]) == [2, 3, 4]
        assert items["criticas"]["titulo"] == "Glosas críticas (≤ 4 días)"

    def test_la_radicada_en_la_entidad_no_es_ni_vencida_ni_critica(self, db, cliente):
        glosa(db, 1, guardado=-9, quedan=-30, estado="RESPONDIDA", flujo="RADICADA_EN_EPS")
        glosa(db, 2, guardado=0, quedan=-1, estado="ANULADA")
        items = {i["id"]: i for i in cliente.get("/usuarios/yo/checklist-personal").json()["items"]}
        assert "vencidas" not in items and "criticas" not in items, "la lista solo trae lo que hay"


class TestLasSugerenciasDeOrden:
    def test_el_motivo_dice_los_dias_de_hoy(self, db, cliente):
        _contra_el_reloj(db)
        items = {
            x["glosa_id"]: x
            for x in cliente.get("/usuarios/yo/sugerencias-orden?limit=20").json()["items"]
        }
        assert items[1]["dias_restantes"] == -4 and items[1]["motivo"].startswith("vencida 4d")
        assert items[3]["motivo"].startswith("crítica 3d")
        assert items[4]["motivo"].startswith("próxima 4d")
        assert items[5]["motivo"].startswith("12d restantes")

    def test_la_vencida_va_antes_que_la_que_tiene_tiempo(self, db, cliente):
        _contra_el_reloj(db)
        orden = [
            x["glosa_id"]
            for x in cliente.get("/usuarios/yo/sugerencias-orden?limit=20").json()["items"]
        ]
        assert orden.index(1) < orden.index(5)

    def test_lo_que_ya_no_corre_no_se_sugiere(self, db, cliente):
        _contra_el_reloj(db)
        ids = {
            x["glosa_id"]
            for x in cliente.get("/usuarios/yo/sugerencias-orden?limit=20").json()["items"]
        }
        assert 6 not in ids and 7 not in ids
        assert ids == {1, 2, 3, 4, 5}


class TestLasObservaciones:
    def test_cuenta_las_vencidas_de_hoy(self, db, cliente):
        _contra_el_reloj(db)
        titulos = [i["titulo"] for i in cliente.get("/usuarios/yo/insights").json()["items"]]
        assert "1 glosa(s) vencidas" in titulos

    def test_sin_vencidas_de_verdad_no_asusta(self, db, cliente):
        glosa(db, 1, guardado=-2, quedan=12)  # guardaba «-2» y tiene 12 días
        glosa(db, 2, guardado=-9, quedan=-30, estado="RESPONDIDA", flujo="RADICADA_EN_EPS")
        titulos = [i["titulo"] for i in cliente.get("/usuarios/yo/insights").json()["items"]]
        assert not [t for t in titulos if "vencidas" in t]


class TestLosAvancesRapidos:
    def test_trae_los_dias_de_hoy(self, db, cliente):
        """Entra a «avances rápidos» si su par (entidad, código) se levanta seguido."""
        for n in range(3):  # tres levantadas del mismo par: tasa del 100 %
            glosa(db, 10 + n, guardado=0, estado="LEVANTADA", gestor="Otra")
        glosa(db, 1, guardado=10, quedan=2)
        d = cliente.get("/usuarios/yo/quick-wins?limit=8").json()
        assert [(x["glosa_id"], x["dias_restantes"]) for x in d["items"]] == [(1, 2)]
