"""El Mando ejecutivo dice lo mismo que las otras pantallas (11-11-2026).

En la prueba en vivo de «7 · Informes» el Mando contaba por su lado y casi
todo le daba distinto: decía 560 pendientes y 188 vencidas cuando Gestión y
Vencimientos decían 3.903 y 3.590; el mes se le iba hasta el mes siguiente a
las 7 de la noche; sumaba las duplicadas ocultas y las anuladas; y su
«detector» se caía en el PC (28 veces anotadas, la última ese mismo día) por
comparar una fecha con zona con otra sin zona, que es lo que entrega SQLite.

Ahora es una sola foto (`GET /dashboard-ejecutivo/vivo`,
`app/services/mando_ejecutivo.py`) y cada cifra es la de otra pantalla:
· el mes, el de Gestión;
· «sin contestar», el filtro de Gestión;
· abiertas, críticas y vencidas, las de Inicio (que son las de Vencimientos).
Estas pruebas corren sobre SQLite, la base del PC, y comparan contra las otras
rutas: si una pantalla cambia su cuenta y el Mando no, se ponen en rojo.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import TZ_BOGOTA, ahora_bogota, ahora_utc
from app.database import Base, get_db
from app.models.db import AuditLogRecord, GlosaRecord, UsuarioRecord

GESTOR = dict(id=7, email="gestor.uno@hus.gov.co", nombre="Gestor Uno", rol="AUDITOR", activo=1)
OTRA = dict(id=8, email="gestora.dos@hus.gov.co", nombre="Gestora Dos", rol="AUDITOR", activo=1)
COORDINACION = dict(
    id=9, email="coordinacion@hus.gov.co", nombre="Coordinación", rol="COORDINADOR", activo=1
)
CONSULTA = dict(id=10, email="consulta@hus.gov.co", nombre="Consulta", rol="VIEWER", activo=1)
ADMIN = dict(id=11, email="admin@hus.gov.co", nombre="Administración", rol="SUPER_ADMIN", activo=1)


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    for u in (GESTOR, OTRA, COORDINACION, CONSULTA, ADMIN):
        s.add(UsuarioRecord(**u))
    s.commit()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


@pytest.fixture
def como(db_session):
    from app.api.deps import get_usuario_actual
    from app.main import app

    app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
    cliente = TestClient(app, raise_server_exceptions=False)

    def _como(usuario: dict):
        app.dependency_overrides[get_usuario_actual] = lambda: UsuarioRecord(**usuario)
        return cliente

    yield _como
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_usuario_actual, None)


def _hoy() -> date:
    return ahora_bogota().date()


def _a_las(dia: date, hora: int = 12) -> datetime:
    """Ese día a esa hora de Colombia, como lo guarda el motor (hora universal)."""
    return datetime.combine(dia, time(hora), tzinfo=TZ_BOGOTA).astimezone(timezone.utc)


def _llegada(dia: date) -> datetime:
    return datetime.combine(dia, time.min)


def _con_dias(dias_habiles: range) -> date:
    """Una fecha de llegada a la que hoy le quedan tantos días hábiles."""
    from app.services.vencimiento_dinamico import dias_restantes_hoy

    hoy, d = _hoy(), _hoy()
    for _ in range(120):
        if dias_restantes_hoy(d, hoy) in dias_habiles:
            return d
        d -= timedelta(days=1)
    raise AssertionError("no hay una fecha con esos días hábiles")


def _glosa(db, **kw) -> GlosaRecord:
    base = dict(
        eps="NUEVA EPS",
        paciente="PACIENTE DE PRUEBA",
        factura="HUS0000999101",
        codigo_glosa="TA0801",
        valor_objetado=100000,
        valor_aceptado=0,
        valor_recuperado=0,
        estado="PENDIENTE",
        workflow_state="RADICADA",
        creado_en=ahora_utc(),
        fecha_recepcion=_llegada(_hoy()),
        auditor_email=GESTOR["email"],
        gestor_nombre="Gestor Uno",
    )
    base.update(kw)
    g = GlosaRecord(**base)
    db.add(g)
    db.commit()
    db.refresh(g)
    return g


def _foto(como, quien=COORDINACION, **params) -> dict:
    r = como(quien).get("/dashboard-ejecutivo/vivo", params=params or None)
    assert r.status_code == 200, r.text
    return r.json()


def _un_poco_de_todo(db):
    """Glosas de este mes y de antes, en todos los desenlaces."""
    hoy = _hoy()
    vencida, critica = _con_dias(range(-60, -5)), _con_dias(range(0, 4))
    _glosa(db, factura="F1", valor_objetado=100000)  # llegó hoy, sin contestar
    _glosa(db, factura="F2", valor_objetado=250000, fecha_recepcion=_llegada(critica))
    _glosa(db, factura="F3", valor_objetado=2_000_000, fecha_recepcion=_llegada(vencida))
    _glosa(  # respondida y sin radicar: sigue corriendo contra el reloj
        db,
        factura="F4",
        valor_objetado=400000,
        estado="RESPONDIDA",
        fecha_recepcion=_llegada(vencida),
        auditor_email=OTRA["email"],
        gestor_nombre="Gestora Dos",
    )
    _glosa(
        db,
        factura="F5",
        valor_objetado=500000,
        estado="LEVANTADA",
        decision_eps="LEVANTADA",
        fecha_decision_eps=ahora_utc(),
        valor_recuperado=500000,
        fecha_recepcion=_llegada(vencida),
    )
    _glosa(
        db,
        factura="F6",
        valor_objetado=300000,
        estado="ACEPTADA",
        decision_eps="ACEPTADA",
        fecha_decision_eps=ahora_utc(),
        valor_aceptado=300000,
    )
    _glosa(db, factura="F7", valor_objetado=70000, estado="ANULADA")
    _glosa(db, factura="F8", valor_objetado=9_999_999, estado="DUPLICADA_OCULTA")
    _glosa(db, factura="F9", valor_objetado=80000, auditor_email=None, gestor_nombre=None)
    return hoy


# ── Las mismas cifras de las otras pantallas ─────────────────────────────


def test_el_mes_es_el_de_gestion(como, db_session):
    hoy = _un_poco_de_todo(db_session)
    primero = hoy.replace(day=1)
    foto = _foto(como)
    gestion = como(COORDINACION).get(f"/informes/gestion?desde={primero}&hasta={hoy}").json()
    t = gestion["totales"]
    assert foto["mes"]["desde"] == str(primero) and foto["mes"]["hasta"] == str(hoy)
    for cifra in ("glosas", "glosado", "recuperado", "aceptado", "efectividad_pct"):
        assert foto["mes"][cifra] == t[cifra], cifra
    assert foto["mes"]["anuladas"] == gestion["anuladas"]["glosas"]
    # Y no es cero por casualidad: hay glosas de este mes.
    assert foto["mes"]["glosas"] >= 3 and foto["mes"]["glosado"] > 0


def test_la_duplicada_oculta_y_la_anulada_no_son_plata_del_mes(como, db_session):
    _glosa(db_session, factura="F1", valor_objetado=100000)
    _glosa(db_session, factura="F2", valor_objetado=70000, estado="ANULADA")
    _glosa(db_session, factura="F3", valor_objetado=9_999_999, estado="DUPLICADA_OCULTA")
    foto = _foto(como)
    assert foto["mes"]["glosas"] == 1 and foto["mes"]["glosado"] == 100000
    assert foto["mes"]["anuladas"] == 1
    # Tampoco salen como trabajo abierto (la duplicada salía en «Dónde se atasca»).
    assert [e["estado"] for e in foto["por_estado"]] == ["PENDIENTE"]


def test_lo_cargado_la_ultima_noche_del_mes_pasado_no_es_de_este_mes(como, db_session):
    """Antes el mes del Mando empezaba a las 7 de la noche del último día."""
    ayer_del_mes = _hoy().replace(day=1) - timedelta(days=1)
    _glosa(db_session, factura="F1", fecha_recepcion=None, creado_en=_a_las(ayer_del_mes, 20))
    _glosa(db_session, factura="F2", fecha_recepcion=None, creado_en=_a_las(_hoy(), 0))
    foto = _foto(como)
    assert foto["mes"]["glosas"] == 1


def test_abiertas_criticas_y_vencidas_son_las_de_inicio(como, db_session):
    _un_poco_de_todo(db_session)
    foto = _foto(como)
    inicio = como(COORDINACION).get("/bandeja-glosas/resumen?alcance=todas").json()
    p = foto["plazos"]
    assert p["abiertas"] == inicio["abiertas"]["glosas"]
    assert p["valor_abiertas"] == inicio["abiertas"]["valor"]
    assert p["por_vencer"] == inicio["por_vencer"]["glosas"]
    assert p["vencidas"] == inicio["por_vencer"]["vencidas"]
    assert p["umbral_dias"] == inicio["por_vencer"]["umbral_dias"]
    # Hay de las tres, para que la igualdad diga algo.
    assert p["abiertas"] >= 4 and p["por_vencer"] == 1 and p["vencidas"] == 2


def test_sin_contestar_es_el_filtro_de_gestion(como, db_session):
    _un_poco_de_todo(db_session)
    foto = _foto(como)
    gestion = como(COORDINACION).get("/informes/gestion?estado=sin_contestar").json()
    assert foto["sin_contestar"]["glosas"] == gestion["totales"]["glosas"] == 4
    assert foto["sin_contestar"]["valor"] == gestion["totales"]["glosado"]


def test_los_repartos_suman_lo_de_las_tarjetas(como, db_session):
    _un_poco_de_todo(db_session)
    foto = _foto(como)
    por_gestor = foto["por_gestor"]
    assert sum(e["glosas"] for e in foto["por_estado"]) == foto["plazos"]["abiertas"]
    assert (
        sum(g["abiertas"] for g in por_gestor) + foto["sin_gestor"]["abiertas"]
        == foto["plazos"]["abiertas"]
    )
    assert (
        sum(g["sin_contestar"] for g in por_gestor) + foto["sin_gestor"]["sin_contestar"]
        == foto["sin_contestar"]["glosas"]
    )
    assert sum(g["vencidas"] for g in por_gestor) == foto["plazos"]["vencidas"]
    assert sum(g["criticas"] for g in por_gestor) == foto["plazos"]["por_vencer"]


# ── Por gestor ───────────────────────────────────────────────────────────


def test_cada_persona_sale_una_sola_vez(como, db_session):
    """El correo de la asignación y el nombre que vino en el Excel son la
    misma persona: antes salía dos veces."""
    _glosa(db_session, factura="F1")
    _glosa(db_session, factura="F2", auditor_email=None, gestor_nombre="GESTOR UNO")
    _glosa(db_session, factura="F3", auditor_email=None, gestor_nombre="Alguien Sin Cuenta")
    foto = _foto(como)
    nombres = sorted(g["gestor"] for g in foto["por_gestor"])
    assert nombres == ["Alguien Sin Cuenta", "Gestor Uno"]
    uno = next(g for g in foto["por_gestor"] if g["gestor"] == "Gestor Uno")
    assert uno["abiertas"] == 2 and uno["correo"] == GESTOR["email"]


def test_las_sin_gestor_van_aparte_y_avisan(como, db_session):
    _glosa(db_session, factura="F1", auditor_email=None, gestor_nombre=None)
    _glosa(db_session, factura="F2", auditor_email="", gestor_nombre="  ")
    foto = _foto(como)
    assert foto["por_gestor"] == []
    assert foto["sin_gestor"] == {"abiertas": 2, "valor": 200000, "sin_contestar": 2}
    aviso = next(a for a in foto["avisos"] if "gestor" in a["titulo"])
    assert aviso["titulo"] == "2 glosas sin contestar no tienen gestor"
    assert "«Reasignar»" in aviso["texto"]


# ── El detector: con la base del PC ya no se cae ─────────────────────────


def test_con_gestores_que_ya_usaron_el_motor_no_se_cae(como, db_session):
    """Lo que tumbaba el detector en el PC: un gestor con glosas pendientes
    que tiene anotaciones en el registro de actividad. SQLite entrega esa
    fecha sin zona, y se comparaba con una que sí la tenía."""
    _glosa(db_session, factura="F1")
    _glosa(db_session, factura="F2", auditor_email=OTRA["email"], gestor_nombre="Gestora Dos")
    hace_diez = ahora_utc() - timedelta(days=10)
    db_session.add_all(
        [
            AuditLogRecord(usuario_email=GESTOR["email"], accion="LOGIN", timestamp=hace_diez),
            AuditLogRecord(usuario_email=OTRA["email"], accion="LOGIN", timestamp=ahora_utc()),
        ]
    )
    db_session.commit()
    foto = _foto(como)
    (quieto,) = foto["sin_entrar"]
    assert quieto["gestor"] == "Gestor Uno" and quieto["dias_sin_entrar"] == 10
    assert quieto["sin_contestar"] == 1
    assert foto["total_sin_entrar"] == 1 and foto["dias_sin_entrar"] == 3


def test_el_que_nunca_ha_entrado_sale_primero_y_sin_dias(como, db_session):
    _glosa(db_session, factura="F1")
    _glosa(db_session, factura="F2", auditor_email=OTRA["email"], gestor_nombre="Gestora Dos")
    db_session.add(
        AuditLogRecord(
            usuario_email=OTRA["email"], accion="LOGIN", timestamp=ahora_utc() - timedelta(days=5)
        )
    )
    db_session.commit()
    foto = _foto(como)
    assert [(g["gestor"], g["dias_sin_entrar"]) for g in foto["sin_entrar"]] == [
        ("Gestor Uno", None),
        ("Gestora Dos", 5),
    ]
    assert foto["sin_entrar"][0]["ultima_vez"] is None


def test_el_que_no_tiene_nada_por_contestar_no_sale_aunque_no_entre(como, db_session):
    _glosa(db_session, factura="F1", estado="LEVANTADA")
    assert _foto(como)["sin_entrar"] == []


def test_las_listas_ya_no_salen_siempre_vacias(como, db_session):
    """«Glosas estancadas» y «Alto valor en riesgo» decían siempre que no
    había ninguna: el mismo error de las fechas se tragaba en silencio."""
    vencida = _con_dias(range(-60, -5))
    g_alto = _glosa(
        db_session, factura="F1", valor_objetado=5_000_000, fecha_recepcion=_llegada(vencida)
    )
    _glosa(db_session, factura="F2", valor_objetado=900000, fecha_recepcion=_llegada(vencida))
    _glosa(db_session, factura="F3", valor_objetado=8_000_000)  # llegó hoy: no está en riesgo
    foto = _foto(como)
    (alto,) = foto["alto_valor"]
    assert alto["id"] == g_alto.id and alto["valor"] == 5_000_000
    assert alto["dias_habiles"] < 0 and alto["gestor"] == "Gestor Uno"
    assert foto["total_alto_valor"] == 1 and foto["valor_alto"] == 1_000_000
    assert [v["factura"] for v in foto["viejas"]] == ["F1", "F2"]  # a igual edad, la de más valor
    assert all(v["hace_dias"] >= 7 for v in foto["viejas"])
    assert foto["total_viejas"] == 2 and foto["dias_de_vieja"] == 7


def test_los_topes_se_pueden_cambiar_y_se_dicen(como, db_session):
    vencida = _con_dias(range(-60, -5))
    _glosa(db_session, factura="F1", valor_objetado=900000, fecha_recepcion=_llegada(vencida))
    foto = _foto(como, valor_alto=500000, dias_de_vieja=200, dias_sin_entrar=30)
    assert foto["total_alto_valor"] == 1 and foto["valor_alto"] == 500000
    assert foto["viejas"] == [] and foto["dias_de_vieja"] == 200
    assert foto["dias_sin_entrar"] == 30


# ── Lo que decidieron las entidades este mes ─────────────────────────────


def test_las_decisiones_van_por_la_fecha_en_que_se_decidio(como, db_session):
    """Una glosa se decide semanas después de llegar. Contando solo las que
    llegaron este mes, «quién recuperó más» salía casi siempre vacío."""
    hace_meses = _llegada(_hoy() - timedelta(days=120))
    _glosa(
        db_session,
        factura="F1",
        fecha_recepcion=hace_meses,
        estado="LEVANTADA",
        decision_eps="LEVANTADA",
        fecha_decision_eps=ahora_utc(),
        valor_recuperado=750000,
    )
    _glosa(  # se decidió hace meses: no es de este mes
        db_session,
        factura="F2",
        fecha_recepcion=hace_meses,
        estado="LEVANTADA",
        decision_eps="LEVANTADA",
        fecha_decision_eps=ahora_utc() - timedelta(days=90),
        valor_recuperado=999999,
    )
    for n in range(5):
        _glosa(
            db_session,
            factura=f"R{n}",
            eps="ENTIDAD QUE RATIFICA",
            fecha_recepcion=hace_meses,
            estado="RATIFICADA",
            decision_eps="RATIFICADA" if n < 4 else "LEVANTADA",
            fecha_decision_eps=ahora_utc(),
        )
    dec = _foto(como)["decisiones_del_mes"]
    assert dec["decisiones"] == 6
    (quien,) = dec["recuperaron"]
    assert quien == {"gestor": "Gestor Uno", "decisiones": 6, "levantadas": 2, "recuperado": 750000}
    (entidad,) = dec["ratifican"]
    assert entidad["decisiones"] == 5 and entidad["ratificadas"] == 4
    assert entidad["ratificadas_pct"] == 80.0
    assert dec["minimo_de_decisiones"] == 5


def test_sin_decisiones_no_hay_ranking_ni_porcentaje_inventado(como, db_session):
    _glosa(db_session, factura="F1")
    foto = _foto(como)
    assert foto["decisiones_del_mes"]["recuperaron"] == []
    assert foto["decisiones_del_mes"]["ratifican"] == []
    assert foto["mes"]["efectividad_pct"] is None  # ni 0 ni 100


# ── Avisos, permisos y lo que se quitó ───────────────────────────────────


def test_los_avisos_dicen_cuantas_y_donde_y_no_aconsejan(como, db_session):
    _un_poco_de_todo(db_session)
    avisos = _foto(como)["avisos"]
    assert [a["nivel"] for a in avisos] == ["critica", "alta", "media"]
    assert avisos[0]["titulo"] == "2 glosas vencidas"
    assert avisos[1]["titulo"] == "1 glosa vence en 3 días hábiles o menos"
    todo = " ".join(a["titulo"] + " " + a["texto"] for a in avisos)
    for consejo in ("FIRME", "jurisprudencia", "Priorizá", "Considerá", "escalalas", "senior"):
        assert consejo not in todo
    assert "Vencimientos" in avisos[0]["texto"]


def test_sin_glosas_la_foto_sale_en_cero_y_sin_avisos(como):
    foto = _foto(como)
    assert foto["mes"]["glosas"] == 0 and foto["plazos"]["abiertas"] == 0
    assert foto["avisos"] == [] and foto["por_estado"] == [] and foto["por_gestor"] == []
    assert foto["sin_contestar"] == {"glosas": 0, "valor": 0}


def test_los_estados_van_escritos_para_leerlos(como, db_session):
    _glosa(db_session, factura="F1", estado="REQUIERE_SOPORTES")
    _glosa(db_session, factura="F2", estado="EXTEMPORANEA")
    _glosa(db_session, factura="F3", estado="EN_REVISION")
    nombres = {e["estado"]: e["nombre"] for e in _foto(como)["por_estado"]}
    assert nombres == {
        "REQUIERE_SOPORTES": "Requiere soportes",
        "EXTEMPORANEA": "Extemporánea",
        "EN_REVISION": "En revisión",
    }


@pytest.mark.parametrize("quien", [GESTOR, CONSULTA])
def test_solo_coordinacion_y_administracion(como, quien):
    assert como(quien).get("/dashboard-ejecutivo/vivo").status_code == 403


def test_administracion_tambien_la_ve(como, db_session):
    _glosa(db_session, factura="F1")
    assert _foto(como, ADMIN)["plazos"]["abiertas"] == 1


@pytest.mark.parametrize(
    "ruta", ["/dashboard-ejecutivo/operacion", "/dashboard-ejecutivo/detector-actividad"]
)
def test_las_dos_rutas_que_contaban_aparte_ya_no_estan(como, ruta):
    assert como(COORDINACION).get(ruta).status_code == 404


def test_pedir_la_foto_cuesta_lo_mismo_con_pocas_que_con_muchas(como, db_session):
    """Sin una consulta por gestor ni por glosa (pilar 3)."""
    from sqlalchemy import event

    def contar():
        n = []
        escucha = lambda *a, **k: n.append(1)  # noqa: E731
        motor = db_session.get_bind()
        event.listen(motor, "before_cursor_execute", escucha)
        try:
            _foto(como)
        finally:
            event.remove(motor, "before_cursor_execute", escucha)
        return len(n)

    _glosa(db_session, factura="F1")
    pocas = contar()
    for n in range(30):
        _glosa(
            db_session,
            factura=f"M{n}",
            auditor_email=f"gestor{n}@hus.gov.co",
            gestor_nombre=f"Gestor {n}",
        )
    assert contar() == pocas


# ── «Pasar a otro»: lo que el Mando le cuenta a un gestor se puede pasar ──


def _pasar(como, quien=COORDINACION, **cuerpo):
    return como(quien).post("/glosas/bulk/reasignar-de-gestor", json=cuerpo)


def _dueno(db, glosa) -> tuple:
    db.expire_all()
    g = db.get(GlosaRecord, glosa.id)
    return g.auditor_email, g.gestor_nombre


def test_pasa_las_sin_contestar_que_el_mando_le_cuenta(como, db_session):
    recien = _glosa(db_session, factura="F1")  # PENDIENTE: con los tres estados de antes no entraba
    solo_nombre = _glosa(db_session, factura="F2", auditor_email=None, gestor_nombre="GESTOR UNO")
    respondida = _glosa(db_session, factura="F3", estado="RESPONDIDA")
    levantada = _glosa(db_session, factura="F4", estado="LEVANTADA")
    ajena = _glosa(db_session, factura="F5", auditor_email=CONSULTA["email"], gestor_nombre="Otro")
    fila = next(g for g in _foto(como)["por_gestor"] if g["gestor"] == "Gestor Uno")
    assert fila["sin_contestar"] == 2

    r = _pasar(como, gestor_origen=fila["clave"], gestor_destino=OTRA["email"])
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["actualizadas"] == 2 and d["quedan"] == 0 and d["valor_movido"] == 200000

    for g in (recien, solo_nombre):
        assert _dueno(db_session, g) == (OTRA["email"], OTRA["email"])
    for g in (respondida, levantada):
        assert _dueno(db_session, g) == (GESTOR["email"], "Gestor Uno")
    assert _dueno(db_session, ajena) == (CONSULTA["email"], "Otro")

    # Queda anotado de quién era cada una, para poder deshacerlo.
    anotadas = (
        db_session.query(AuditLogRecord)
        .filter_by(accion="REASIGNAR_DE_GESTOR")
        .order_by(AuditLogRecord.registro_id)
        .all()
    )
    assert [a.registro_id for a in anotadas] == [recien.id, solo_nombre.id]
    assert anotadas[0].valor_anterior == f"correo={GESTOR['email']}; nombre=Gestor Uno"
    assert anotadas[1].valor_anterior == "correo=; nombre=GESTOR UNO"
    assert {a.valor_nuevo for a in anotadas} == {OTRA["email"]}
    assert {a.usuario_email for a in anotadas} == {COORDINACION["email"]}

    # Y el Mando ya las cuenta en quien las recibió.
    despues = {g["gestor"]: g["sin_contestar"] for g in _foto(como)["por_gestor"]}
    assert despues["Gestora Dos"] == 2 and despues.get("Gestor Uno", 0) == 0


def test_un_correo_mal_escrito_no_deja_las_glosas_sin_dueno(como, db_session):
    """Antes se aceptaba cualquier texto como destino."""
    g = _glosa(db_session, factura="F1")
    r = _pasar(como, gestor_origen=GESTOR["email"], gestor_destino="gestora.dso@hus.gov.co")
    assert r.status_code == 404
    assert "No se movió nada" in r.json()["detail"]
    assert _dueno(db_session, g) == (GESTOR["email"], "Gestor Uno")
    assert db_session.query(AuditLogRecord).filter_by(accion="REASIGNAR_DE_GESTOR").count() == 0


def test_a_una_cuenta_inactiva_tampoco_se_le_pasan(como, db_session):
    db_session.add(
        UsuarioRecord(
            id=20, email="retirada@hus.gov.co", nombre="Retirada", rol="AUDITOR", activo=0
        )
    )
    db_session.commit()
    g = _glosa(db_session, factura="F1")
    r = _pasar(como, gestor_origen=GESTOR["email"], gestor_destino="retirada@hus.gov.co")
    assert r.status_code == 404
    assert _dueno(db_session, g) == (GESTOR["email"], "Gestor Uno")


@pytest.mark.parametrize(
    "cuerpo",
    [
        dict(gestor_origen=GESTOR["email"], gestor_destino=GESTOR["email"].upper()),
        dict(gestor_origen="  ", gestor_destino=OTRA["email"]),
        dict(gestor_origen=GESTOR["email"], gestor_destino=""),
    ],
)
def test_lo_que_no_se_puede_pasar_lo_dice_y_no_mueve_nada(como, db_session, cuerpo):
    g = _glosa(db_session, factura="F1")
    r = _pasar(como, **cuerpo)
    assert r.status_code == 400 and r.json()["detail"]
    assert _dueno(db_session, g) == (GESTOR["email"], "Gestor Uno")


def test_se_pasan_de_a_tantas_las_mas_viejas_primero(como, db_session):
    vieja = _glosa(db_session, factura="F1", creado_en=ahora_utc() - timedelta(days=30))
    nueva = _glosa(db_session, factura="F2", creado_en=ahora_utc())
    d = _pasar(como, gestor_origen=GESTOR["email"], gestor_destino=OTRA["email"], limite=1).json()
    assert d["actualizadas"] == 1 and d["quedan"] == 1
    assert _dueno(db_session, vieja)[0] == OTRA["email"]
    assert _dueno(db_session, nueva)[0] == GESTOR["email"]


def test_con_todas_tambien_van_las_ya_contestadas(como, db_session):
    _glosa(db_session, factura="F1")
    levantada = _glosa(db_session, factura="F2", estado="LEVANTADA")
    d = _pasar(
        como, gestor_origen=GESTOR["email"], gestor_destino=OTRA["email"], solo_pendientes=False
    ).json()
    assert d["actualizadas"] == 2 and d["solo_pendientes"] is False
    assert _dueno(db_session, levantada)[0] == OTRA["email"]


@pytest.mark.parametrize("quien", [GESTOR, CONSULTA])
def test_pasar_glosas_es_de_coordinacion_y_administracion(como, db_session, quien):
    g = _glosa(db_session, factura="F1")
    r = _pasar(como, quien, gestor_origen=GESTOR["email"], gestor_destino=OTRA["email"])
    assert r.status_code == 403
    assert _dueno(db_session, g) == (GESTOR["email"], "Gestor Uno")
