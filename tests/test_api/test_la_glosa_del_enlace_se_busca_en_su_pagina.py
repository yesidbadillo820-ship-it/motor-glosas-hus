"""La glosa de un enlace se busca en su página (T2.3 del encargo del 23-11-2026).

El encargo del 23-11-2026, bloque 2 («La bandeja que se navega sola»), T2.3: si el
enlace trae `pagina=1&glosa=9999` y esa glosa está en la página 4, la ficha se abría
pero la fila no se veía ni se resaltaba. Ahora el motor dice en qué página cae una
glosa con los mismos filtros de la lista (`GET /bandeja-glosas/ubicacion`), y la
bandeja va a esa página.

Para que la página que dice el motor no se aparte nunca de la que muestra la lista:
- los filtros salen de la misma función (`_consulta_de_la_bandeja`);
- el orden también (`_orden_de_la_bandeja`).

Aquí se recorre la lista página por página y se comprueba, glosa por glosa, que
`ubicacion()` diga la página en que de verdad sale. Las glosas inventadas tienen
fechas repetidas, unas sin recepción (cuenta la radicación de la factura) y otras sin
ninguna fecha (van al final). Si no está en esa lista, la página es 0.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_usuario_actual
from app.core.tz import ahora_utc
from app.database import Base, get_db
from app.models.db import GlosaRecord, UsuarioRecord
from app.services import bandeja_glosas as svc

COORD = "coord@prueba.local"
YO = "gestor@prueba.local"
OTRA = "otra@prueba.local"


@pytest.fixture
def db():
    eng = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    s = sessionmaker(bind=eng)()
    for i, (correo, nombre, rol) in enumerate(
        [
            (COORD, "COORDINACION DE PRUEBA", "COORDINADOR"),
            (YO, "GESTOR DE PRUEBA", "AUDITOR"),
            (OTRA, "OTRA GESTORA DE PRUEBA", "AUDITOR"),
        ],
        start=1,
    ):
        s.add(UsuarioRecord(id=i, email=correo, nombre=nombre, rol=rol, activo=1))
    s.commit()
    yield s
    s.close()
    eng.dispose()


def _usuario(db, correo: str) -> UsuarioRecord:
    return db.query(UsuarioRecord).filter(UsuarioRecord.email == correo).one()


@pytest.fixture
def glosas(db) -> dict[str, list[int]]:
    """47 glosas inventadas. Las fechas se repiten de a tres, para que cuente el
    desempate por número."""
    ids: dict[str, list[int]] = {"todas": [], "cerradas": [], "de_otra": []}
    hoy = datetime(2026, 11, 2, 12, 0)

    def una(n: int, **kw) -> int:
        datos = dict(
            eps="COOSALUD" if n % 2 else "SANITAS",
            paciente="PACIENTE DE PRUEBA",
            factura=f"HUS0000950{n:03d}",
            codigo_glosa="TA0201" if n % 3 else "SO0101",
            etapa="RESPUESTA",
            valor_objetado=1000 + n,
            valor_aceptado=0,
            estado="PENDIENTE",
            creado_en=ahora_utc(),
            auditor_email=YO,
        )
        datos.update(kw)
        g = GlosaRecord(**datos)
        db.add(g)
        db.flush()
        ids["todas"].append(g.id)
        return g.id

    for n in range(1, 37):  # 36 con recepción, de a tres por día
        una(n, fecha_recepcion=hoy - timedelta(days=n // 3))
    for n in range(37, 42):  # 5 sin recepción: cuenta la radicación de la factura
        una(n, fecha_recepcion=None, fecha_radicacion_factura=hoy - timedelta(days=n % 7))
    for n in range(42, 44):  # 2 sin ninguna fecha: al final
        una(n, fecha_recepcion=None, fecha_radicacion_factura=None)
    for n in range(44, 46):  # 2 cerradas
        ids["cerradas"].append(una(n, estado="LEVANTADA", fecha_recepcion=hoy))
    for n in range(46, 48):  # 2 de otra gestora
        ids["de_otra"].append(una(n, auditor_email=OTRA, fecha_recepcion=hoy))
    db.commit()
    return ids


def _paginas_de_la_lista(db, usuario, por_pagina: int, **filtros) -> dict[int, int]:
    """En qué página sale cada glosa, recorriendo la lista de verdad."""
    donde: dict[int, int] = {}
    pagina = 1
    while True:
        d = svc.lista(db, usuario, pagina=pagina, por_pagina=por_pagina, **filtros)
        for g in d["items"]:
            donde[g["id"]] = pagina
        if pagina * por_pagina >= d["total"]:
            return donde
        pagina += 1


@pytest.mark.parametrize(
    "filtros",
    [
        {"alcance": "todas", "vista": "todas"},
        {"alcance": "todas", "vista": "abiertas"},
        {"alcance": "todas", "vista": "todas", "entidad": "COOSALUD"},
        {"alcance": "todas", "vista": "todas", "causal": "SO"},
        {"alcance": "todas", "vista": "todas", "q": "HUS00009500"},
    ],
    ids=["todas", "abiertas", "una-entidad", "una-causal", "lo-buscado"],
)
def test_la_pagina_de_cada_glosa_es_la_de_la_lista(db, glosas, filtros):
    coord = _usuario(db, COORD)
    donde = _paginas_de_la_lista(db, coord, 5, **filtros)
    assert len(set(donde.values())) >= 3, "con 5 por página, tienen que ser varias páginas"
    for gid, pagina in donde.items():
        u = svc.ubicacion(db, coord, gid, por_pagina=5, **filtros)
        assert u["pagina"] == pagina, f"glosa {gid}: el motor dice {u['pagina']}, la lista {pagina}"
        assert u["total"] == len(donde) and u["por_pagina"] == 5


def test_la_que_no_esta_en_esa_lista_da_cero(db, glosas):
    coord = _usuario(db, COORD)
    cerrada = glosas["cerradas"][0]
    assert svc.ubicacion(db, coord, cerrada, alcance="todas", vista="abiertas")["pagina"] == 0
    assert svc.ubicacion(db, coord, cerrada, alcance="todas", vista="todas")["pagina"] > 0
    assert svc.ubicacion(db, coord, 999999, alcance="todas", vista="todas")["pagina"] == 0


def test_el_gestor_no_ubica_la_de_otra(db, glosas):
    yo = _usuario(db, YO)
    de_otra = glosas["de_otra"][0]
    assert svc.ubicacion(db, yo, de_otra, alcance="todas", vista="todas")["pagina"] == 0
    mia = glosas["todas"][0]
    assert svc.ubicacion(db, yo, mia, alcance="mias", vista="todas")["pagina"] >= 1


def test_la_ruta_contesta_con_los_mismos_filtros(db, glosas):
    from app.main import app

    coord = _usuario(db, COORD)
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_usuario_actual] = lambda: coord
    try:
        cliente = TestClient(app)
        ultima = _paginas_de_la_lista(db, coord, 10, alcance="todas", vista="todas")
        gid = max(ultima, key=lambda k: ultima[k])
        r = cliente.get(
            f"/bandeja-glosas/ubicacion?glosa={gid}&alcance=todas&vista=todas&por_pagina=10"
        )
        assert r.status_code == 200, r.text
        assert r.json() == {"pagina": ultima[gid], "total": len(ultima), "por_pagina": 10}
        assert (
            cliente.get("/bandeja-glosas/ubicacion?alcance=todas").status_code == 422
        )  # sin glosa
        # La lista de siempre no cambió de contrato.
        assert cliente.get("/bandeja-glosas?alcance=todas&vista=todas&pagina=1").status_code == 200
    finally:
        app.dependency_overrides.clear()
