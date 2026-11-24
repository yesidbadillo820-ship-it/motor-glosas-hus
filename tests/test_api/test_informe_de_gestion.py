"""El informe de gestión de la página nueva (29-10-2026, etapa 4 del plan).

La pantalla Informes de `/v2`, con la forma de su maqueta de Stitch. Cada cifra
sale de un campo de la glosa (mandamiento 10), con las reglas de la bandeja:
el gestor ve lo suyo, coordinación y el VIEWER todo, las duplicadas ocultas no
cuentan. Aquí se prueba:
· las sumas: glosado, contestado, aceptado, recuperado y la efectividad;
· qué es «contestada» y qué es «a tiempo», con días hábiles y festivos;
· los filtros: período (con la fecha de llegada), entidad, causal, estado,
  gestor; la fecha al revés; el período anterior para las comparaciones;
· la tabla por gestor, solo para coordinación;
· la línea de tiempo por semanas o por meses;
· el Excel, que queda en la auditoría;
· que pedir el informe cueste las mismas consultas con 3 glosas que con 30.
"""

from __future__ import annotations

from datetime import datetime, timezone
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_utc
from app.database import Base, get_db
from app.models.db import AuditLogRecord, GlosaRecord, UsuarioRecord

GESTOR = dict(id=7, email="gestor.uno@hus.gov.co", nombre="Gestor Uno", rol="AUDITOR", activo=1)
OTRO = dict(id=8, email="gestora.dos@hus.gov.co", nombre="Gestora Dos", rol="AUDITOR", activo=1)
COORDINACION = dict(
    id=9, email="coordinacion@hus.gov.co", nombre="Coordinación", rol="COORDINADOR", activo=1
)
CONSULTA = dict(id=10, email="consulta@hus.gov.co", nombre="Consulta", rol="VIEWER", activo=1)


def _dia(texto: str) -> datetime:
    return datetime.fromisoformat(texto).replace(tzinfo=timezone.utc)


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    s.motor_de_prueba = engine
    for u in (GESTOR, OTRO, COORDINACION, CONSULTA):
        s.add(UsuarioRecord(**u))
    s.commit()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


@pytest.fixture
def como(db_session):
    """como(GESTOR) → un cliente con ese usuario."""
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
        creado_en=ahora_utc(),
        fecha_recepcion=_dia("2026-09-01"),
        auditor_email=GESTOR["email"],
        gestor_nombre="Gestor Uno",
    )
    base.update(kw)
    g = GlosaRecord(**base)
    db.add(g)
    db.commit()
    db.refresh(g)
    return g


# ── Las sumas ────────────────────────────────────────────────────────────


def test_las_cifras_salen_de_los_campos_de_la_glosa(como, db_session):
    _glosa(db_session, factura="F1", valor_objetado=100000)  # abierta
    _glosa(
        db_session,
        factura="F2",
        valor_objetado=200000,
        estado="LEVANTADA",
        valor_recuperado=150000,
        valor_aceptado=50000,
    )
    _glosa(db_session, factura="F2", valor_objetado=50000, estado="ACEPTADA", valor_aceptado=50000)
    _glosa(db_session, factura="F3", valor_objetado=300000, estado="RATIFICADA")
    # Se anuló: no es plata glosada. 11-11-2026 (prueba en vivo de Informes,
    # P-190): hasta ese día contaba en «glosas» y en «glosado» (5 y 720 000).
    # Ahora va aparte, con su número y su valor.
    _glosa(db_session, factura="F4", valor_objetado=70000, estado="ANULADA")
    # La duplicada oculta no cuenta para nada.
    _glosa(db_session, factura="F5", valor_objetado=999999, estado="DUPLICADA_OCULTA")
    d = como(COORDINACION).get("/informes/gestion").json()
    t = d["totales"]
    assert t["glosas"] == 4 and t["facturas"] == 3
    assert t["glosado"] == 650000
    assert d["anuladas"] == {"glosas": 1, "valor": 70000}
    assert t["contestadas"] == 3 and t["valor_contestado"] == 550000
    assert t["aceptado"] == 100000 and t["glosas_con_aceptado"] == 2
    assert t["recuperado"] == 150000 and t["glosas_con_recuperado"] == 1
    assert t["ratificadas"] == 1 and t["valor_ratificado"] == 300000
    assert t["efectividad_pct"] == 60.0  # 150 000 de 250 000
    # Sin fecha de radicado no hay días ni «a tiempo».
    assert t["contestadas_con_fecha"] == 0 and t["dias_habiles_promedio"] is None


def test_sin_glosas_todo_en_cero_y_sin_efectividad(como):
    d = como(COORDINACION).get("/informes/gestion?desde=2026-09-01&hasta=2026-09-30").json()
    assert d["totales"]["glosas"] == 0 and d["totales"]["glosado"] == 0
    assert d["totales"]["efectividad_pct"] is None
    assert d["por_entidad"] == [] and d["por_causal"] == []
    assert d["en_el_tiempo"]["puntos"] == []
    assert d["por_gestor"] == []
    assert d["anterior"]["glosas"] == 0


def test_glosa_en_cero_o_sin_valor_no_tumba_las_sumas(como, db_session):
    _glosa(db_session, factura="F1", valor_objetado=0)
    _glosa(
        db_session, factura="F2", valor_objetado=None, valor_aceptado=None, valor_recuperado=None
    )
    d = como(COORDINACION).get("/informes/gestion").json()
    assert d["totales"]["glosas"] == 2 and d["totales"]["glosado"] == 0
    assert d["por_causal"][0]["pct"] == 0.0


# ── Contestada y a tiempo ────────────────────────────────────────────────


def test_a_tiempo_cuenta_dias_habiles_con_la_regla_de_vencimientos(como, db_session):
    # Recibida el martes 1-sep-2026, radicada el viernes 4: tres días hábiles.
    _glosa(db_session, factura="F1", radicado_en=_dia("2026-09-04"), estado="RESPONDIDA")
    # Radicada el 15-oct: pasan más de 20 días hábiles (con el festivo del 12).
    _glosa(db_session, factura="F2", radicado_en=_dia("2026-10-15"))
    # Contestada sin fecha de radicado: cuenta como contestada, no en los días.
    _glosa(db_session, factura="F3", workflow_state="RESPONDIDA")
    t = como(COORDINACION).get("/informes/gestion").json()["totales"]
    assert t["contestadas"] == 3
    assert t["contestadas_con_fecha"] == 2 and t["a_tiempo"] == 1
    from app.services.vencimiento_dinamico import dias_habiles_entre

    tarde = dias_habiles_entre(_dia("2026-09-01"), _dia("2026-10-15"))
    assert tarde > 20
    assert t["dias_habiles_promedio"] == round((3 + tarde) / 2, 1)


def test_dias_habiles_entre_saltan_fines_de_semana_y_festivos():
    from datetime import date

    from app.services.vencimiento_dinamico import dias_habiles_entre

    assert dias_habiles_entre(date(2026, 9, 4), date(2026, 9, 7)) == 1  # viernes → lunes
    assert dias_habiles_entre(date(2026, 10, 9), date(2026, 10, 13)) == 1  # el 12 es festivo
    assert dias_habiles_entre(date(2026, 9, 7), date(2026, 9, 7)) == 0
    assert dias_habiles_entre(date(2026, 9, 8), date(2026, 9, 7)) == 0  # al revés
    assert dias_habiles_entre(None, date(2026, 9, 7)) is None


# ── Quién ve qué ─────────────────────────────────────────────────────────


def test_el_gestor_no_tiene_el_informe_y_consulta_si(como, db_session):
    """20-11-2026 (PN-63), Yesid: «Opciones que deben ocultarse al Gestor: Subir
    Excel. Informes.» Antes el gestor veía su parte del informe; ahora la ruta se
    lo niega aunque la llame a mano. El VIEWER ve las cifras de todos, sin la
    tabla de gestores, como antes."""
    from app.api.deps import NO_ES_DEL_GESTOR

    _glosa(db_session, factura="F1", valor_objetado=100000)
    _glosa(
        db_session,
        factura="F2",
        valor_objetado=900000,
        auditor_email=OTRO["email"],
        gestor_nombre="Gestora Dos",
    )
    for ruta in ("/informes/gestion", "/informes/gestion?gestor=" + OTRO["email"]):
        r = como(GESTOR).get(ruta)
        assert r.status_code == 403 and r.json()["detail"] == NO_ES_DEL_GESTOR, ruta
    d = como(CONSULTA).get("/informes/gestion").json()
    assert d["totales"]["glosado"] == 1000000 and d["por_gestor"] is None


def test_coordinacion_ve_la_tabla_de_gestores_con_su_nombre(como, db_session):
    _glosa(db_session, factura="F1", veredicto_radicar="LISTO")
    _glosa(db_session, factura="F2", veredicto_radicar="NO_LISTO")
    _glosa(
        db_session,
        factura="F3",
        valor_objetado=500000,
        auditor_email=OTRO["email"],
        gestor_nombre="",
        estado="LEVANTADA",
        valor_recuperado=500000,
    )
    _glosa(db_session, factura="F4", auditor_email=None, gestor_nombre="Gestor Viejo")
    _glosa(db_session, factura="F5", auditor_email=None, gestor_nombre=None)
    filas = {
        g["gestor"]: g for g in como(COORDINACION).get("/informes/gestion").json()["por_gestor"]
    }
    assert filas["Gestor Uno"]["glosas"] == 2
    assert filas["Gestor Uno"]["listos"] == 1 and filas["Gestor Uno"]["no_listos"] == 1
    # El nombre sale de los usuarios aunque la glosa no lo traiga.
    assert filas["Gestora Dos"]["correo"] == OTRO["email"]
    assert filas["Gestora Dos"]["efectividad_pct"] == 100.0
    assert filas["Gestor Viejo"]["correo"] is None
    assert "Sin asignar" in filas
    # El filtro por gestor, para coordinación.
    d = como(COORDINACION).get("/informes/gestion?gestor=" + OTRO["email"]).json()
    assert d["totales"]["glosas"] == 1 and d["totales"]["glosado"] == 500000


# ── Filtros ──────────────────────────────────────────────────────────────


def test_el_periodo_va_por_la_llegada_de_la_glosa_y_trae_el_anterior(como, db_session):
    _glosa(db_session, factura="F1", fecha_recepcion=_dia("2026-09-10"), valor_objetado=100)
    _glosa(db_session, factura="F2", fecha_recepcion=_dia("2026-08-20"), valor_objetado=20)
    # Sin fecha de recepción cuenta cuándo se cargó.
    _glosa(
        db_session,
        factura="F3",
        fecha_recepcion=None,
        creado_en=_dia("2026-09-15"),
        valor_objetado=3,
    )
    d = como(COORDINACION).get("/informes/gestion?desde=2026-09-01&hasta=2026-09-30").json()
    assert d["totales"]["glosado"] == 103
    assert d["anterior"]["desde"] == "2026-08-02" and d["anterior"]["hasta"] == "2026-08-31"
    assert d["anterior"]["glosado"] == 20
    # La fecha al revés se endereza.
    al_reves = como(COORDINACION).get("/informes/gestion?desde=2026-09-30&hasta=2026-09-01").json()
    assert al_reves["totales"]["glosado"] == 103 and al_reves["desde"] == "2026-09-01"
    # Sin período cerrado no hay comparación.
    assert como(COORDINACION).get("/informes/gestion").json()["anterior"] is None


def test_filtros_de_entidad_causal_y_estado(como, db_session):
    _glosa(db_session, factura="F1", eps="NUEVA EPS", codigo_glosa="TA0801")
    _glosa(db_session, factura="F2", eps="COOSALUD", codigo_glosa="SO3405", estado="RATIFICADA")
    # Marcada radicada: el flujo queda en RADICADA y sigue abierta en la
    # bandeja mientras la entidad decide, pero ya está contestada.
    _glosa(
        db_session,
        factura="F3",
        eps="COOSALUD",
        codigo_glosa="so0101",
        radicado_en=_dia("2026-09-03"),
        workflow_state="RADICADA",
    )
    # Sin estado ni flujo: sin contestar (el vacío no se pierde en el NOT).
    _glosa(db_session, factura="F4", eps="SANITAS", estado=None, workflow_state=None)
    _glosa(db_session, factura="F5", eps="SANITAS", estado="ANULADA")
    c = como(COORDINACION)
    assert c.get("/informes/gestion?entidad=coosalud").json()["totales"]["glosas"] == 2
    assert c.get("/informes/gestion?familia=SO").json()["totales"]["glosas"] == 2
    assert c.get("/informes/gestion?estado=sin_contestar").json()["totales"]["glosas"] == 2
    assert c.get("/informes/gestion?estado=ratificadas").json()["totales"]["glosas"] == 1
    assert c.get("/informes/gestion?estado=contestadas").json()["totales"]["glosas"] == 2
    assert c.get("/informes/gestion?estado=cualquiera").status_code == 422


def test_las_causales_llevan_el_nombre_del_catalogo(como, db_session):
    _glosa(db_session, factura="F1", codigo_glosa="TA0801", valor_objetado=300)
    _glosa(db_session, factura="F2", codigo_glosa="SO3405", valor_objetado=100)
    _glosa(db_session, factura="F3", codigo_glosa=None, valor_objetado=100)
    causales = como(COORDINACION).get("/informes/gestion").json()["por_causal"]
    assert [(c["familia"], c["nombre"], c["pct"]) for c in causales] == [
        ("TA", "Tarifas", 60.0),
        ("SO", "Soportes", 20.0),
        ("", "Sin código", 20.0),
    ]


def test_por_entidad_va_de_mayor_a_menor_y_tiene_tope(como, db_session):
    for k in range(10):
        _glosa(db_session, factura=f"F{k}", eps=f"ENTIDAD {k}", valor_objetado=1000 * (k + 1))
    d = como(COORDINACION).get("/informes/gestion").json()
    assert d["total_entidades"] == 10 and len(d["por_entidad"]) == 8
    assert d["por_entidad"][0]["glosado"] == 10000


# ── La línea de tiempo ───────────────────────────────────────────────────


def test_la_linea_de_tiempo_va_por_semanas_y_con_un_periodo_largo_por_meses(como, db_session):
    _glosa(db_session, factura="F1", fecha_recepcion=_dia("2026-09-02"))
    _glosa(
        db_session, factura="F2", fecha_recepcion=_dia("2026-09-09"), radicado_en=_dia("2026-09-10")
    )
    corto = como(COORDINACION).get("/informes/gestion?desde=2026-09-01&hasta=2026-09-30").json()
    t = corto["en_el_tiempo"]
    assert t["paso"] == "semana"
    assert [p["desde"] for p in t["puntos"]][:2] == ["2026-08-31", "2026-09-07"]
    assert [p["recibidas"] for p in t["puntos"]][:2] == [1, 1]
    assert [p["contestadas"] for p in t["puntos"]][:2] == [0, 1]
    largo = como(COORDINACION).get("/informes/gestion?desde=2026-01-01&hasta=2026-12-31").json()
    assert largo["en_el_tiempo"]["paso"] == "mes"
    assert len(largo["en_el_tiempo"]["puntos"]) == 12
    assert largo["en_el_tiempo"]["puntos"][8]["recibidas"] == 2


# ── El Excel ─────────────────────────────────────────────────────────────


def test_el_excel_trae_las_hojas_y_queda_en_la_auditoria(como, db_session):
    from openpyxl import load_workbook

    _glosa(db_session, factura="F1")
    r = como(COORDINACION).get("/informes/gestion.xlsx?desde=2026-09-01&hasta=2026-09-30")
    assert r.status_code == 200
    libro = load_workbook(BytesIO(r.content))
    assert libro.sheetnames == [
        "Resumen",
        "Por entidad",
        "Por causal",
        "En el tiempo",
        "Por gestor",
        "Cómo se cuenta",
    ]
    assert db_session.query(AuditLogRecord).filter_by(accion="INFORME_GESTION_EXCEL").count() == 1
    # El de consulta no lleva la hoja de los gestores (el gestor ya no lo baja, PN-63).
    r = como(CONSULTA).get("/informes/gestion.xlsx")
    assert "Por gestor" not in load_workbook(BytesIO(r.content)).sheetnames


# ── Rendimiento ──────────────────────────────────────────────────────────


def test_el_informe_cuesta_lo_mismo_con_3_que_con_30_glosas(como, db_session):
    def contar(n: int) -> int:
        db_session.query(GlosaRecord).delete()
        db_session.commit()
        for k in range(n):
            _glosa(
                db_session,
                factura=f"F{k}",
                eps=f"ENTIDAD {k % 4}",
                auditor_email=(GESTOR, OTRO)[k % 2]["email"],
            )
        consultas = []

        def anotar(*_a, **_k):
            consultas.append(1)

        event.listen(db_session.motor_de_prueba, "before_cursor_execute", anotar)
        try:
            url = "/informes/gestion?desde=2026-09-01&hasta=2026-09-30"
            assert como(COORDINACION).get(url).status_code == 200
        finally:
            event.remove(db_session.motor_de_prueba, "before_cursor_execute", anotar)
        return len(consultas)

    assert contar(3) == contar(30)


# ── 11-11-2026: lo que salió en la prueba en vivo de «7 · Informes» ───────
# Punto 9 de esa evaluación (lo que le faltaba a Gestión) y lo que Gestión
# ahora les presta a las otras pantallas: una sola cuenta.


def test_las_fechas_al_reves_se_voltean_y_se_avisa(como, db_session):
    """Antes las volteaba y contaba bien, pero no lo decía: las casillas se
    quedaban como se escribieron."""
    _glosa(db_session, factura="F1")
    c = como(COORDINACION)
    al_reves = c.get("/informes/gestion?desde=2026-09-30&hasta=2026-09-01").json()
    assert al_reves["fechas_volteadas"] is True
    assert (al_reves["desde"], al_reves["hasta"]) == ("2026-09-01", "2026-09-30")
    assert (
        c.get("/informes/gestion?desde=2026-09-01&hasta=2026-09-30").json()["fechas_volteadas"]
        is False
    )
    assert c.get("/informes/gestion").json()["fechas_volteadas"] is False


def test_la_parcialmente_aceptada_ya_esta_contestada(como, db_session):
    """En el PC hay una glosa en ese estado, con su decisión, y el informe la
    contaba «sin contestar» (Vencimientos ya la daba por resuelta)."""
    _glosa(db_session, factura="F1", estado="PARCIALMENTE_ACEPTADA", valor_aceptado=40000)
    c = como(COORDINACION)
    assert c.get("/informes/gestion").json()["totales"]["contestadas"] == 1
    assert c.get("/informes/gestion?estado=sin_contestar").json()["totales"]["glosas"] == 0
    assert c.get("/informes/gestion?estado=contestadas").json()["totales"]["glosas"] == 1


def test_cada_persona_sale_una_vez_en_por_gestor(como, db_session):
    """La misma persona salía dos veces: una por el correo con que se le
    asignó y otra por el nombre que vino en el Excel de Cartera («Gestor de
    prueba» con 881 glosas y otra vez con 50)."""
    _glosa(db_session, factura="F1", valor_objetado=100)
    _glosa(
        db_session, factura="F2", valor_objetado=20, auditor_email=None, gestor_nombre="GESTOR UNO"
    )
    _glosa(
        db_session, factura="F3", valor_objetado=3, auditor_email="", gestor_nombre="  gestor uno "
    )
    _glosa(
        db_session, factura="F4", valor_objetado=7, auditor_email=None, gestor_nombre="Sin Cuenta"
    )
    filas = como(COORDINACION).get("/informes/gestion").json()["por_gestor"]
    por_nombre = {f["gestor"]: f for f in filas}
    assert sorted(por_nombre) == ["Gestor Uno", "Sin Cuenta"]
    uno = por_nombre["Gestor Uno"]
    assert (uno["glosas"], uno["glosado"]) == (3, 123)
    assert uno["correo"] == GESTOR["email"] and uno["clave"] == GESTOR["email"]
    # El que solo está por el nombre del Excel también tiene con qué filtrarse.
    assert por_nombre["Sin Cuenta"]["correo"] is None
    assert por_nombre["Sin Cuenta"]["clave"] == "sin cuenta"


def test_el_filtro_de_gestor_trae_lo_mismo_que_su_fila(como, db_session):
    """El filtro solo ofrecía a los que tienen correo (8 de 20 renglones)."""
    _glosa(db_session, factura="F1")
    _glosa(db_session, factura="F2", auditor_email=None, gestor_nombre="GESTOR UNO")
    _glosa(db_session, factura="F3", auditor_email=None, gestor_nombre="Sin Cuenta")
    _glosa(db_session, factura="F4", auditor_email=OTRO["email"], gestor_nombre="Gestora Dos")
    c = como(COORDINACION)
    for fila in c.get("/informes/gestion").json()["por_gestor"]:
        filtrado = c.get("/informes/gestion", params={"gestor": fila["clave"]}).json()
        assert filtrado["totales"]["glosas"] == fila["glosas"], fila["gestor"]
        assert [f["clave"] for f in filtrado["por_gestor"]] == [fila["clave"]]


def test_dos_cuentas_con_el_mismo_nombre_no_se_adivinan(como, db_session):
    db_session.add(
        UsuarioRecord(
            id=30, email="otro.uno@hus.gov.co", nombre="Gestor Uno", rol="AUDITOR", activo=1
        )
    )
    db_session.commit()
    _glosa(db_session, factura="F1", auditor_email=None, gestor_nombre="Gestor Uno")
    (fila,) = como(COORDINACION).get("/informes/gestion").json()["por_gestor"]
    # Queda por el nombre: no se le carga a ninguna de las dos cuentas.
    assert fila["correo"] is None and fila["clave"] == "gestor uno"


def test_el_excel_trae_todas_las_entidades_y_dice_de_que_es(como, db_session):
    """La pantalla decía «Se ven las 8 con más glosado de 27. El Excel las trae
    todas», y el Excel traía las mismas ocho. Y no decía con qué filtros se
    había sacado."""
    from openpyxl import load_workbook

    for k in range(10):
        _glosa(db_session, factura=f"F{k}", eps=f"ENTIDAD {k}", valor_objetado=1000 * (k + 1))
    _glosa(db_session, factura="FA", eps="ENTIDAD 1", valor_objetado=70000, estado="ANULADA")
    r = como(COORDINACION).get(
        "/informes/gestion.xlsx?desde=2026-09-01&hasta=2026-09-30&familia=TA&estado=sin_contestar"
    )
    assert r.status_code == 200
    libro = load_workbook(BytesIO(r.content))
    entidades = [f[0] for f in libro["Por entidad"].iter_rows(min_row=2, values_only=True)]
    assert len(entidades) == 10
    resumen = {f[0]: f[1] for f in libro["Resumen"].iter_rows(min_row=2, values_only=True)}
    assert resumen["Período (por la fecha de llegada de la glosa)"] == "01/09/2026 a 30/09/2026"
    assert resumen["Entidad"] == "Todas" and resumen["Gestor"] == "Todos"
    assert resumen["Causal"] == "TA · Tarifas" and resumen["Estado"] == "Sin contestar"
    assert resumen["Lo que ve"] == "Todas"
    assert resumen["Glosas"] == 10
    como_se_cuenta = [f[0] for f in libro["Cómo se cuenta"].iter_rows(min_row=2, values_only=True)]
    assert "Anuladas" in como_se_cuenta and "Por gestor" in como_se_cuenta


def test_el_excel_dice_las_anuladas_aparte(como, db_session):
    from openpyxl import load_workbook

    _glosa(db_session, factura="F1", valor_objetado=1000)
    _glosa(db_session, factura="F2", valor_objetado=70000, estado="ANULADA")
    r = como(COORDINACION).get("/informes/gestion.xlsx")
    resumen = {
        f[0]: f[1]
        for f in load_workbook(BytesIO(r.content))["Resumen"].iter_rows(min_row=2, values_only=True)
    }
    assert resumen["Glosado"] == 1000
    assert resumen["Anuladas (van aparte: no entran en lo de arriba)"] == 1
    assert resumen["Valor de las anuladas"] == 70000


def test_el_excel_del_gestor_ya_no_sale(como, db_session):
    """20-11-2026 (PN-63): el gestor no tiene «Informes», tampoco su Excel."""
    from app.api.deps import NO_ES_DEL_GESTOR

    _glosa(db_session, factura="F1")
    r = como(GESTOR).get("/informes/gestion.xlsx")
    assert r.status_code == 403 and r.json()["detail"] == NO_ES_DEL_GESTOR


def test_la_cuenta_que_se_presta_es_la_misma_de_la_pantalla(como, db_session):
    """El Mando, el Tablero, el encabezado y el informe ejecutivo no suman por
    su lado: piden estas funciones. Aquí se comprueba que den lo de la pantalla."""
    from datetime import date

    from app.services import informe_gestion as gestion

    _glosa(db_session, factura="F1", valor_objetado=100, fecha_recepcion=_dia("2026-09-10"))
    _glosa(
        db_session,
        factura="F2",
        valor_objetado=200,
        fecha_recepcion=_dia("2026-09-12"),
        estado="LEVANTADA",
        valor_recuperado=150,
        valor_aceptado=50,
    )
    _glosa(db_session, factura="F3", valor_objetado=9, fecha_recepcion=_dia("2026-08-30"))
    _glosa(
        db_session,
        factura="F4",
        valor_objetado=70,
        fecha_recepcion=_dia("2026-09-12"),
        estado="ANULADA",
    )
    _glosa(
        db_session,
        factura="F5",
        valor_objetado=999,
        fecha_recepcion=_dia("2026-09-12"),
        estado="DUPLICADA_OCULTA",
    )
    pantalla = como(COORDINACION).get("/informes/gestion?desde=2026-09-01&hasta=2026-09-30").json()
    coordinacion = UsuarioRecord(**COORDINACION)
    prestada = gestion.cifras_del_periodo(
        db_session, coordinacion, date(2026, 9, 1), date(2026, 9, 30)
    )
    assert prestada["totales"] == pantalla["totales"]
    assert prestada["anuladas"] == pantalla["anuladas"] == {"glosas": 1, "valor": 70}

    del_mes = gestion.cifras_del_mes_de_todo_el_hospital(db_session, hoy=date(2026, 9, 30))
    t = pantalla["totales"]
    assert (del_mes["glosas"], del_mes["glosado"]) == (t["glosas"], t["glosado"]) == (2, 300)
    assert (
        (del_mes["recuperado"], del_mes["aceptado"])
        == (t["recuperado"], t["aceptado"])
        == (150, 50)
    )
    assert del_mes["efectividad_pct"] == t["efectividad_pct"] == 75.0

    meses = gestion.por_mes(db_session, coordinacion, meses=3, hasta=date(2026, 9, 30))
    assert [(m["mes"], m["glosas"], m["glosado"]) for m in meses] == [
        ("2026-07", 0, 0.0),
        ("2026-08", 1, 9.0),
        ("2026-09", 2, 300.0),
    ]
    assert meses[-1]["etiqueta"] == "sep 2026" and meses[-1]["recuperado"] == 150


def test_el_mes_de_colombia_va_del_dia_uno_a_hoy():
    from datetime import date

    from app.services import informe_gestion as gestion

    assert gestion.mes_de_colombia(date(2026, 11, 11)) == (date(2026, 11, 1), date(2026, 11, 11))
    assert gestion.mes_de_colombia(date(2026, 1, 1)) == (date(2026, 1, 1), date(2026, 1, 1))


def test_sin_contestar_es_una_sola_regla_en_la_consulta_y_fila_por_fila(como, db_session):
    """La pantalla filtra con la condición de la base y el Mando cuenta fila
    por fila: tienen que decir lo mismo de cada glosa."""
    from app.services import informe_gestion as gestion

    casos = [
        dict(estado="PENDIENTE", workflow_state="RADICADA"),
        dict(estado="REQUIERE_SOPORTES"),
        dict(estado=None, workflow_state=None),
        dict(estado="RESPONDIDA"),
        dict(estado="PENDIENTE", workflow_state="RESPONDIDA"),
        dict(estado="RADICADA", radicado_en=_dia("2026-09-03")),
        dict(estado="LEVANTADA"),
        dict(estado="PARCIALMENTE_ACEPTADA"),
        dict(estado="RATIFICADA"),
        dict(estado="ANULADA"),
        dict(estado="ARCHIVADA"),
    ]
    for n, caso in enumerate(casos):
        _glosa(db_session, factura=f"F{n}", **caso)
    segun_la_base = {
        f for (f,) in db_session.query(GlosaRecord.factura).filter(gestion.sin_contestar()).all()
    }
    fila_por_fila = {
        g.factura
        for g in db_session.query(GlosaRecord).all()
        if gestion.esta_sin_contestar(g.estado, g.workflow_state, g.radicado_en)
    }
    assert segun_la_base == fila_por_fila == {"F0", "F1", "F2"}
