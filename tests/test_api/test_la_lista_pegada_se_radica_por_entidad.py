"""La lista pegada en la Bandeja se radica por entidad (E3 del lote, 16-12-2026).

Yesid, 16-12-2026: que el motor «lea el excel, identifique el problema de cada glosa,
encuentre la solución y radique por lote». El E1 deja pegar la lista de facturas en la
Bandeja y el E2 la analiza. El E3 abre «Radicar respuestas por entidad» con esa lista:
cada entidad muestra solo lo de esas facturas, y de ahí salen el paquete, el correo, el
libro y «Ya las radiqué», que usan lo que trae el detalle de la entidad.

Las facturas y las entidades de aquí son inventadas.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import GlosaRecord, UsuarioRecord
from app.services import radicacion_entidades as re_

COORD = UsuarioRecord(id=1, email="coord@hus.gov.co", nombre="Coord", rol="COORDINADOR", activo=1)
FAMISANAR = "ENTIDAD PROMOTORA DE SALUD FAMISANAR SAS"
RAIZ = Path(__file__).resolve().parents[2]
RADICACION = (RAIZ / "static" / "v2" / "v2-radicacion.js").read_text(encoding="utf-8")
BANDEJA = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")


@pytest.fixture
def db():
    eng = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    s = sessionmaker(bind=eng)()

    def g(i, eps, ver=None, factura=None):
        return GlosaRecord(
            id=i,
            eps=eps,
            factura=factura or f"HUS{i:010d}",
            codigo_glosa="SO4201",
            valor_objetado=100000,
            estado="RESPONDIDA",
            veredicto_radicar=ver,
            fecha_vencimiento=datetime(2026, 12, 18),
            dictamen="<p>escrito</p>",
            creado_en=datetime(2026, 12, 1),
        )

    s.add_all(
        [
            g(1, FAMISANAR, "LISTO"),
            g(2, FAMISANAR, "NO_LISTO"),
            g(5, FAMISANAR, "LISTO"),  # LISTO, pero no está en la lista de hoy
            g(3, "COOSALUD EPS S.A.", "LISTO"),
            # Guardada sin los ceros: la lista la reconoce igual.
            g(6, "EPS SANITAS S.A.S.", "LISTO", factura="HUS6"),
        ]
    )
    s.commit()
    yield s
    s.close()


def _entidades(r):
    return {e["entidad"].upper(): e for e in r}


def _de(r, nombre):
    return next(v for k, v in _entidades(r).items() if nombre in k)


LISTA = "HUS0000000001\nHUS0000000002\nHUS0000000006"


class TestElResumenConLaLista:
    def test_solo_las_entidades_de_la_lista(self, db):
        r = re_.resumen(db, COORD, "todas", LISTA)
        assert not any("COOSALUD" in k for k in _entidades(r))
        fam = _de(r, "FAMISANAR")
        # La 5 es LISTO de FAMISANAR, pero no está en la lista: no cuenta.
        assert fam["abiertas"] == 2 and fam["listas"] == 1 and fam["valor_listas"] == 100000
        assert _de(r, "SANITAS")["listas"] == 1

    def test_sin_lista_es_como_siempre(self, db):
        r = re_.resumen(db, COORD, "todas")
        assert _de(r, "FAMISANAR")["listas"] == 2
        assert any("COOSALUD" in k for k in _entidades(r))

    def test_lo_pegado_sin_ninguna_factura_no_muestra_todo(self, db):
        """Si lo pegado no trae ni una factura, no se ofrece radicar lo que no se pidió."""
        assert re_.resumen(db, COORD, "todas", "hola, esto no es una factura") == []


class TestElDetalleDeLaEntidadConLaLista:
    def test_la_tabla_y_lo_listo_son_solo_de_la_lista(self, db):
        lote = re_.lote(db, COORD, "FAMISANAR", "todas", LISTA)
        assert sorted(g["id"] for g in lote["glosas"]) == [1, 2]
        # De aquí salen el paquete, el correo, el libro y «Ya las radiqué».
        assert [g["id"] for g in lote["listas"]] == [1]

    def test_sin_lista_trae_todo_lo_listo(self, db):
        lote = re_.lote(db, COORD, "FAMISANAR", "todas")
        assert sorted(g["id"] for g in lote["listas"]) == [1, 5]

    def test_la_lista_sin_facturas_de_la_entidad(self, db):
        lote = re_.lote(db, COORD, "COOSALUD", "todas", LISTA)
        assert lote["glosas"] == [] and lote["listas"] == []

    def test_lo_pegado_sin_ninguna_factura_no_trae_nada(self, db):
        lote = re_.lote(db, COORD, "FAMISANAR", "todas", "sin facturas")
        assert lote["glosas"] == [] and lote["listas"] == []


@pytest.fixture
def cliente(db):
    from fastapi.testclient import TestClient

    from app.api.deps import get_usuario_actual
    from app.database import get_db
    from app.main import app

    app.dependency_overrides[get_db] = lambda: iter([db]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: COORD
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


class TestLasRutas:
    def test_el_resumen_recibe_la_lista(self, cliente):
        r = cliente.get("/radicacion/entidades", params={"facturas": LISTA}).json()["entidades"]
        assert _de(r, "FAMISANAR")["listas"] == 1
        assert not any("COOSALUD" in k for k in _entidades(r))

    def test_el_detalle_recibe_la_lista(self, cliente):
        lote = cliente.get(
            "/radicacion/entidades/lote",
            params={"entidad": "FAMISANAR", "facturas": "HUS0000000005"},
        ).json()
        assert [g["id"] for g in lote["glosas"]] == [5] and [g["id"] for g in lote["listas"]] == [5]

    def test_sin_lista_como_siempre(self, cliente):
        r = cliente.get("/radicacion/entidades").json()["entidades"]
        assert _de(r, "FAMISANAR")["listas"] == 2

    def test_una_lista_demasiado_larga_se_rechaza(self, cliente):
        larga = ",".join(f"HUS{i:010d}" for i in range(1, 400))
        assert cliente.get("/radicacion/entidades", params={"facturas": larga}).status_code == 422


class TestLaPagina:
    def test_la_bandeja_ofrece_radicar_la_lista(self):
        f = BANDEJA[BANDEJA.index("  function pintarListaPegada(") :]
        assert 'id="bj-lote-radicar"' in f and "Radicar estas por entidad" in f
        assert "V2.ir('#/radicar-entidades?facturas=' + encodeURIComponent(filtros.facturas));" in f

    def test_la_pagina_de_radicar_lee_la_lista_de_la_direccion(self):
        assert "function mostrar(cont, params) {" in RADICACION
        assert "lista = (params && params.get('facturas')) || '';" in RADICACION

    def test_la_lista_va_al_resumen_y_al_detalle(self):
        assert "api('/radicacion/entidades' + conLaLista('?'))" in RADICACION
        assert "encodeURIComponent(ent.entidad) + conLaLista('&'))" in RADICACION

    def test_la_pagina_dice_que_es_solo_lo_de_la_lista(self):
        assert "Solo las facturas de la lista pegada en la Bandeja" in RADICACION
        assert 'href="#/radicar-entidades"' in RADICACION  # para ver todas otra vez
        assert "Ninguna factura de la lista tiene glosas abiertas" in RADICACION
