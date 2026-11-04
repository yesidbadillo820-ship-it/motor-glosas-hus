"""«Mis glosas» no deja por fuera, en silencio, glosas sin responder.

24-10-2026, inventario con evidencia. La lista del gestor tiene un tope de 200
y se ordenaba solo por la columna de días restantes, sin separar abiertas de
cerradas. Con 231 asignadas, las respondidas de pocos días llenaban la lista y
15 glosas SIN RESPONDER quedaban por fuera de la bandeja. Tampoco las encontraba
el buscador, que solo mira las filas ya cargadas, y ningún aviso decía que la
lista estaba incompleta. Una glosa que no se ve no se contesta, y se vence.

Ahora van primero las abiertas, y la respuesta dice cuántas hay en total
(X-Total-Asignadas) para que la pantalla avise.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_utc
from app.database import Base, get_db
from app.models.db import GlosaRecord, UsuarioRecord

GESTOR = "gestor@hus.com"


@pytest.fixture
def db_session():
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
def client(db_session):
    from app.api.deps import get_usuario_actual
    from app.main import app

    gestor = UsuarioRecord(id=7, email=GESTOR, rol="AUDITOR", activo=1, nombre="GESTOR UNO")
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_usuario_actual] = lambda: gestor
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def _sembrar(db, cerradas: int, abiertas: int) -> None:
    n = 0
    for _ in range(cerradas):
        n += 1
        db.add(_glosa(n, estado="RESPONDIDA", dias=1 + n % 5))
    for _ in range(abiertas):
        n += 1
        db.add(_glosa(n, estado="RADICADA", dias=50))
    db.commit()


def _glosa(n: int, estado: str, dias: int) -> GlosaRecord:
    return GlosaRecord(
        eps="SALUD TOTAL",
        paciente="PACIENTE",
        factura=f"HUS{n:07d}",
        codigo_glosa="TA0201",
        valor_objetado=100000.0,
        etapa="INICIAL",
        estado=estado,
        workflow_state=estado,
        creado_en=ahora_utc(),
        dias_restantes=dias,
        auditor_email=GESTOR,
    )


def test_las_abiertas_no_quedan_por_fuera_del_tope(client, db_session):
    _sembrar(db_session, cerradas=200, abiertas=31)
    r = client.get("/glosas/mis-asignaciones")
    assert r.status_code == 200
    estados = [g["estado"] for g in r.json()]
    assert len(estados) == 200
    assert estados.count("RADICADA") == 31  # antes faltaban 15
    assert r.headers["x-total-asignadas"] == "231"
    assert r.headers["x-tope-asignadas"] == "200"


def test_sin_pasar_el_tope_el_total_coincide(client, db_session):
    _sembrar(db_session, cerradas=3, abiertas=2)
    r = client.get("/glosas/mis-asignaciones")
    assert len(r.json()) == 5
    assert r.headers["x-total-asignadas"] == "5"


def test_la_pantalla_avisa_cuando_no_se_ven_todas():
    from pathlib import Path

    html = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(
        encoding="utf-8"
    )
    assert 'id="mis-aviso-tope"' in html
    i = html.index("function misAvisarTope(")
    cuerpo = html[i : html.index("\n}\n", i)]
    assert "X-Total-Asignadas" in cuerpo and "X-Tope-Asignadas" in cuerpo
    assert "Historial" in cuerpo
    carga = html[html.index("async function loadMisGlosas(") :][:2500]
    assert "misAvisarTope(r, data)" in carga
    # Un error del motor ya no se pinta con el texto crudo de la respuesta.
    assert "if(!r.ok){" in carga


class TestElSemaforoEsElDeHoy:
    """24-10-2026, inventario con evidencia: el color y los días de «Mis glosas»
    y el aviso rojo de «vencen en 24 h» se quedaban como el día de la
    importación. Una glosa recibida hace 32 días, guardada como VERDE con 15
    días, salía tranquila en la bandeja y CRÍTICA en Vencimientos."""

    def _vieja(self, db):
        from datetime import timedelta

        g = _glosa(900, estado="RADICADA", dias=15)
        g.prioridad = "VERDE"
        # 04-11-2026: 60 días y no 32. Con 32, según los festivos del mes, a
        # la glosa le podía quedar 1 día o ninguno, y la prueba, que esperaba
        # el 0 del tope de antes, dependía del día en que corriera.
        g.fecha_recepcion = ahora_utc() - timedelta(days=60)
        g.valor_objetado = 7_200_000
        db.add(g)
        db.commit()
        return g

    def test_mis_glosas_la_pinta_con_el_plazo_de_hoy(self, client, db_session):
        g = self._vieja(db_session)
        fila = next(x for x in client.get("/glosas/mis-asignaciones").json() if x["id"] == g.id)
        # Vencida: el número baja de 0 (04-11-2026, antes se topaba en 0).
        assert fila["dias_restantes"] < 0
        assert fila["prioridad"] == "NEGRO"
        assert fila["motivo_prioridad"] == "VENCIDA"
        # Y sale en la vista «Vencen ≤ 24h».
        vista = client.get("/glosas/mis-asignaciones?vista=vencen_hoy").json()
        assert g.id in [x["id"] for x in vista]

    def test_el_aviso_rojo_la_incluye(self, client, db_session):
        g = self._vieja(db_session)
        d = client.get("/glosas/vencen-24h").json()
        assert g.id in [x["id"] for x in d["glosas"]]
        assert d["valor_total_riesgo"] >= 7_200_000

    def test_sin_fechas_se_usa_lo_guardado(self, client, db_session):
        g = _glosa(901, estado="RADICADA", dias=12)
        g.prioridad = "VERDE"
        db_session.add(g)
        db_session.commit()
        fila = next(x for x in client.get("/glosas/mis-asignaciones").json() if x["id"] == g.id)
        assert (fila["dias_restantes"], fila["prioridad"]) == (12, "VERDE")
        assert g.id not in [x["id"] for x in client.get("/glosas/vencen-24h").json()["glosas"]]


class TestElAvisoRojoSoloCuentaLoQueSigueEnJuego:
    """Revisión en contra del 24-10-2026. Desde que el aviso rojo usa el plazo
    de hoy, contaba como «vencen en 24 h» glosas ya respondidas, radicadas en
    la EPS o parcialmente aceptadas: con 15 días guardados no entraban, con el
    plazo vivo dan 0. Su botón «Ver y resolver ahora» abre la vista vencen_hoy,
    que mostraba otra cifra."""

    CASOS = [
        ("RADICADA", "RADICADA", True),
        ("RESPONDIDA", "RESPONDIDA", False),
        ("RESPONDIDA", "RADICADA_EN_EPS", False),
        ("PARCIALMENTE_ACEPTADA", "RESPONDIDA", False),
        ("PARCIALMENTE_ACEPTADA", None, False),
        ("RADICADA", None, True),
    ]

    def _sembrar(self, db):
        from datetime import timedelta

        ids = {}
        for n, (estado, wf, _) in enumerate(self.CASOS):
            g = _glosa(950 + n, estado=estado, dias=15)
            g.workflow_state = wf
            g.fecha_recepcion = ahora_utc() - timedelta(days=60)
            db.add(g)
            db.flush()
            ids[g.id] = self.CASOS[n][2]
        db.commit()
        return ids

    def test_el_aviso_y_su_vista_cuentan_lo_mismo(self, client, db_session):
        ids = self._sembrar(db_session)
        en_juego = {i for i, sigue in ids.items() if sigue}
        aviso = {x["id"] for x in client.get("/glosas/vencen-24h").json()["glosas"]}
        vista = {x["id"] for x in client.get("/glosas/mis-asignaciones?vista=vencen_hoy").json()}
        assert aviso == en_juego
        assert vista == en_juego

    def test_no_carga_las_respondidas_para_descartarlas(self, client, db_session):
        """Se descartan en la base: antes se cargaban todas y se les contaban
        los días una por una (4 s con 10.000 glosas viejas)."""
        from sqlalchemy import event

        self._sembrar(db_session)
        filas = []

        @event.listens_for(db_session, "loaded_as_persistent")
        def cargada(session, instancia):
            filas.append(instancia.estado)

        client.get("/glosas/vencen-24h")
        assert "RESPONDIDA" not in filas and "PARCIALMENTE_ACEPTADA" not in filas, filas


def test_el_conteo_de_dias_se_memoriza_con_la_misma_cifra():
    from datetime import date, timedelta

    from app.services import vencimiento_dinamico as vd
    from app.services.extemporaneidad_texto import _cargar_feriados, _dias_habiles
    from app.services.vencimiento_dinamico import DIAS_HABILES_PARA_CONTESTAR

    hoy = date(2026, 10, 26)
    for atras in range(0, 400, 7):
        base = hoy - timedelta(days=atras)
        # Sin tope en 0 (04-11-2026): lo vencido da negativo. Y el plazo es el
        # del hospital para contestar (15 días, PN-24), no el de la entidad.
        esperado = DIAS_HABILES_PARA_CONTESTAR - _dias_habiles(base, hoy, _cargar_feriados())
        assert vd.dias_restantes_hoy(base, hoy) == esperado
    # La segunda vuelta sale de la memoria, con la misma cifra.
    antes = vd._consumidos.cache_info().hits
    assert vd.dias_restantes_hoy(hoy - timedelta(days=70), hoy) == vd.dias_restantes_hoy(
        hoy - timedelta(days=70), hoy
    )
    assert vd._consumidos.cache_info().hits > antes


def test_el_ultimo_dia_no_es_vencida_y_lo_vencido_si(client, db_session):
    """04-11-2026, arreglo de «Vencidas». Con 0 días, hoy es el último día del
    plazo: vence hoy, en rojo, y no «VENCIDA». Vencida es por debajo de 0, en
    negro: la regla de Vencimientos (`motor_vencimientos.clasificar`)."""
    from datetime import date, datetime, timedelta

    from app.services.vencimiento_dinamico import dias_restantes_hoy

    hoy = date.today()
    base = next(
        hoy - timedelta(days=k)
        for k in range(60)
        if dias_restantes_hoy(hoy - timedelta(days=k)) == 0
    )
    ultimo = _glosa(991, estado="RADICADA", dias=12)
    ultimo.fecha_recepcion = datetime.combine(base, datetime.min.time())
    vencida = _glosa(992, estado="RADICADA", dias=12)
    vencida.fecha_recepcion = datetime.combine(base - timedelta(days=7), datetime.min.time())
    db_session.add_all([ultimo, vencida])
    db_session.commit()
    filas = {x["id"]: x for x in client.get("/glosas/mis-asignaciones").json()}
    assert filas[ultimo.id]["dias_restantes"] == 0
    assert filas[ultimo.id]["prioridad"] == "ROJO"
    assert filas[ultimo.id]["motivo_prioridad"] == "Vence hoy"
    assert filas[vencida.id]["dias_restantes"] < 0
    assert (filas[vencida.id]["prioridad"], filas[vencida.id]["motivo_prioridad"]) == (
        "NEGRO",
        "VENCIDA",
    )


@pytest.mark.parametrize(
    "estado",
    ["RATIFICADA", "ACEPTADA", "PARCIALMENTE_ACEPTADA"],
)
def test_la_respondida_que_la_eps_decidio_no_sale_vencida(client, db_session, estado):
    """Revisión en contra del 24-10-2026 (arreglo 3). La EPS ratifica o acepta
    con PATCH /decision-eps, que cambia solo el estado y deja el flujo en
    RESPONDIDA. Con el plazo vivo (0 días), la regla de VENCIDA, que miraba
    solo el estado, la ponía de primera con «⚡ VENCIDA» y puntaje 100."""
    from datetime import timedelta

    g = _glosa(990, estado=estado, dias=12)
    g.workflow_state = "RESPONDIDA"
    g.fecha_recepcion = ahora_utc() - timedelta(days=60)
    db_session.add(g)
    db_session.commit()
    fila = next(x for x in client.get("/glosas/mis-asignaciones").json() if x["id"] == g.id)
    assert fila["score_urgencia"] < 85
    assert "VENCIDA" not in (fila.get("motivo_prioridad") or "")
    urgentes = client.get("/glosas/mis-asignaciones?vista=urgentes").json()
    assert g.id not in [x["id"] for x in urgentes]


class TestLaGemelaRespondidaGanaAunqueQuedePorFueraDelTope:
    """Revisión en contra del 24-10-2026 (arreglo 4). Con las abiertas primero
    y el tope de 200, la gemela RESPONDIDA de una fila vieja RADICADA (misma
    factura, código, CUPS y etapa, de antes del arreglo contra duplicados)
    quedaba por fuera del corte. El deduplicado ya no tenía con qué comparar y
    la glosa ya contestada salía en Pendientes, de primera y «⚡ VENCIDA»."""

    def _pareja(self, db):
        from datetime import timedelta

        for n in range(200):
            db.add(_glosa(3000 + n, estado="RADICADA", dias=50))
        vieja = _glosa(1, estado="RADICADA", dias=5)
        vieja.factura = "HUSDUP0001"
        vieja.creado_en = ahora_utc() - timedelta(days=41)
        nueva = _glosa(2, estado="RESPONDIDA", dias=5)
        nueva.factura = "HUSDUP0001"
        nueva.workflow_state = "RESPONDIDA"
        for g in (vieja, nueva):
            g.fecha_recepcion = ahora_utc() - timedelta(days=40)
            db.add(g)
        db.commit()
        return vieja, nueva

    def test_la_ya_contestada_no_vuelve_a_pendientes(self, client, db_session):
        vieja, nueva = self._pareja(db_session)
        filas = client.get("/glosas/mis-asignaciones").json()
        de_la_factura = [(x["id"], x["estado"]) for x in filas if x["factura"] == "HUSDUP0001"]
        assert de_la_factura == [(nueva.id, "RESPONDIDA")]
        assert len(filas) <= 200

    def test_la_oculta_por_duplicada_no_cuenta_ni_ocupa_cupo(self, client, db_session):
        oculta = _glosa(7, estado="DUPLICADA_OCULTA", dias=1)
        db_session.add(oculta)
        db_session.add(_glosa(8, estado="RADICADA", dias=9))
        db_session.commit()
        r = client.get("/glosas/mis-asignaciones")
        assert oculta.id not in [x["id"] for x in r.json()]
        assert r.headers["x-total-asignadas"] == "1"


def test_ver_todas_tambien_pone_primero_las_sin_responder(db_session):
    """Revisión en contra del 24-10-2026 (arreglo 5). Con «Ver todas» (solo
    coordinador y administrador), la lista seguía ordenada solo por los días
    guardados con tope de 500, y el aviso decía «primero las que no se han
    respondido». Con 520 respondidas de pocos días, ninguna de las 31 sin
    responder salía."""
    from app.api.deps import get_usuario_actual
    from app.main import app

    for n in range(520):
        g = _glosa(n, estado="RESPONDIDA", dias=1 + n % 5)
        g.auditor_email = "otro@hus.com"
        db_session.add(g)
    for n in range(31):
        g = _glosa(9000 + n, estado="RADICADA", dias=50)
        g.auditor_email = "otro@hus.com"
        db_session.add(g)
    db_session.commit()
    coordinador = UsuarioRecord(id=9, email="coord@hus.com", rol="COORDINADOR", activo=1)
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_usuario_actual] = lambda: coordinador
    try:
        r = TestClient(app).get("/glosas/mis-asignaciones?todas=true")
    finally:
        app.dependency_overrides.clear()
    estados = [x["estado"] for x in r.json()]
    assert len(estados) == 500
    assert estados.count("RADICADA") == 31
