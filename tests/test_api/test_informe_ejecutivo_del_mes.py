"""El informe ejecutivo del mes dice lo mismo que la pantalla Gestión (11-11-2026).

Es la hoja para imprimir que se abre desde Informes → Gestión y desde el
Tablero. En la prueba en vivo de «7 · Informes», con una sola glosa levantada
($ 950 millones), decía:

    Valor recuperado $ 2.256.489.135 · defendido con éxito
    Tasa de éxito 100.0%
    «Tasa global excelente (100.0%). Documentar mejores prácticas del mes»

Llamaba «recuperado» a todo lo glosado que no se había aceptado, sumaba las
duplicadas ocultas y las anuladas, daba el de todo el hospital a cualquier rol,
recomendaba con frases fijas, y escribía el nombre de la entidad sin
protegerlo: una entidad llamada con una etiqueta se ejecutaba en el navegador.

Ahora no suma nada: pide la cuenta a `informe_gestion`
(`app/services/informe_ejecutivo.py`).
"""

from __future__ import annotations

import re
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import AgendaConciliacionRecord, AuditLogRecord, GlosaRecord, UsuarioRecord

GESTOR = dict(id=7, email="gestor.uno@hus.gov.co", nombre="Gestor Uno", rol="AUDITOR", activo=1)
OTRA = dict(id=8, email="gestora.dos@hus.gov.co", nombre="Gestora Dos", rol="AUDITOR", activo=1)
COORDINACION = dict(
    id=9, email="coordinacion@hus.gov.co", nombre="Coordinación", rol="COORDINADOR", activo=1
)
CONSULTA = dict(id=10, email="consulta@hus.gov.co", nombre="Consulta", rol="VIEWER", activo=1)

SEPTIEMBRE = "/informes/ejecutivo-mensual?year=2026&month=9"


def _dia(texto: str) -> datetime:
    return datetime.fromisoformat(texto).replace(tzinfo=timezone.utc)


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    for u in (GESTOR, OTRA, COORDINACION, CONSULTA):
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
        creado_en=_dia("2026-09-10"),
        fecha_recepcion=_dia("2026-09-10"),
        auditor_email=GESTOR["email"],
        gestor_nombre="Gestor Uno",
    )
    base.update(kw)
    g = GlosaRecord(**base)
    db.add(g)
    db.commit()
    return g


def _septiembre(db):
    _glosa(db, factura="F1", valor_objetado=1_000_000)  # nadie la ha contestado
    _glosa(db, factura="F2", valor_objetado=600_000, estado="RESPONDIDA")
    _glosa(
        db,
        factura="F3",
        valor_objetado=500_000,
        estado="LEVANTADA",
        valor_recuperado=500_000,
        auditor_email=OTRA["email"],
        gestor_nombre="Gestora Dos",
    )
    _glosa(db, factura="F4", valor_objetado=300_000, estado="ACEPTADA", valor_aceptado=300_000)
    _glosa(db, factura="F5", valor_objetado=70_000, estado="ANULADA")
    _glosa(db, factura="F6", valor_objetado=9_999_999, estado="DUPLICADA_OCULTA")
    _glosa(db, factura="F7", valor_objetado=40_000, fecha_recepcion=_dia("2026-08-31"))  # de agosto


def _texto(html: str) -> str:
    sin_estilo = re.sub(r"<style.*?</style>", " ", html, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", sin_estilo))


def test_las_cifras_son_las_de_gestion_para_ese_mes(como, db_session):
    _septiembre(db_session)
    r = como(COORDINACION).get(SEPTIEMBRE)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    hoja = _texto(r.text)
    t = (
        como(COORDINACION)
        .get("/informes/gestion?desde=2026-09-01&hasta=2026-09-30")
        .json()["totales"]
    )
    assert (t["glosas"], t["glosado"], t["recuperado"], t["aceptado"]) == (
        4,
        2_400_000,
        500_000,
        300_000,
    )
    assert "Septiembre de 2026" in hoja
    assert "Valor glosado $ 2.400.000 4 glosas en 4 facturas" in hoja
    assert "Recuperado $ 500.000 Lo que la entidad levantó, en 1 glosa" in hoja
    assert "Aceptado por el hospital $ 300.000" in hoja
    assert "Efectividad 62,5 %" in hoja  # 500 de 800 ya decididos
    # Lo que el de antes escondía: cuánto sigue sin decidir.
    assert "Sin decidir todavía $ 1.600.000" in hoja
    # Las anuladas van aparte y la duplicada oculta no está.
    assert "Anuladas 1 Por $ 70.000" in hoja
    assert "9.999.999" not in hoja
    # Con la cuenta de antes: «recuperado» 2.100.000 más lo anulado y lo duplicado.
    assert "2.100.000" not in hoja


def test_no_recomienda_ni_califica(como, db_session):
    _septiembre(db_session)
    hoja = _texto(como(COORDINACION).get(SEPTIEMBRE).text)
    for frase in (
        "Tasa de éxito",
        "defendido con éxito",
        "excelente",
        "mejores prácticas",
        "Recomenda",
        "objetivo 60",
        "Reforzar",
        "gestor senior",
    ):
        assert frase not in hoja, frase
    assert "Cómo se cuenta" in hoja


def test_sin_nada_decidido_no_hay_porcentaje(como, db_session):
    """El caso del PC el 11-11-2026: 967 glosas del mes, nada recuperado ni
    aceptado. El de antes decía «Tasa de éxito 100.0%»."""
    _glosa(db_session, factura="F1", estado="RESPONDIDA")
    hoja = _texto(como(COORDINACION).get(SEPTIEMBRE).text)
    assert "Efectividad — " in hoja
    assert "100" not in hoja.split("Efectividad")[1][:40]
    assert "Recuperado $ 0" in hoja and "Sin decidir todavía $ 100.000" in hoja


def test_el_nombre_de_la_entidad_va_como_texto(como, db_session):
    _glosa(db_session, factura="F1", eps="<img src=x onerror=alert(1)>")
    _glosa(db_session, factura="F2", eps="A & B <b>SALUD</b>", codigo_glosa="<i>TA</i>0801")
    html = como(COORDINACION).get(SEPTIEMBRE).text
    assert "<img src=x" not in html and "<b>SALUD</b>" not in html
    assert "&lt;img src=x onerror=alert(1)&gt;" in html
    assert "A &amp; B &lt;b&gt;SALUD&lt;/b&gt;" in html


def test_el_nombre_de_quien_lo_saca_tambien_va_como_texto(como, db_session):
    _glosa(db_session, factura="F1")
    raro = dict(COORDINACION, nombre="<script>alert(1)</script>")
    html = como(raro).get(SEPTIEMBRE).text
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html


def test_cada_uno_saca_lo_que_puede_ver(como, db_session):
    """En Gestión el gestor ve lo suyo, pero el informe ejecutivo de la misma
    pantalla le daba el de todo el hospital."""
    _septiembre(db_session)
    de_coordinacion = _texto(como(COORDINACION).get(SEPTIEMBRE).text)
    del_gestor = _texto(como(GESTOR).get(SEPTIEMBRE).text)
    de_consulta = _texto(como(CONSULTA).get(SEPTIEMBRE).text)
    assert "Todas las glosas del hospital" in de_coordinacion
    assert "Valor glosado $ 2.400.000" in de_coordinacion
    assert "Solo las glosas de Gestor Uno" in del_gestor
    assert "Valor glosado $ 1.900.000 3 glosas" in del_gestor  # sin la de Gestora Dos
    assert "Recuperado $ 0" in del_gestor
    # El de solo consulta ve todo, como en Gestión.
    assert "Todas las glosas del hospital" in de_consulta
    assert "Valor glosado $ 2.400.000" in de_consulta
    # Dice el nombre, no el correo, y la hora de Colombia.
    assert GESTOR["email"] not in del_gestor
    assert "(hora de Colombia) por Gestor Uno" in del_gestor


def test_trae_los_ultimos_seis_meses_con_lo_recuperado_de_verdad(como, db_session):
    _septiembre(db_session)
    hoja = _texto(como(COORDINACION).get(SEPTIEMBRE).text)
    tabla = hoja[hoja.index("4. Los últimos 6 meses") : hoja.index("5. Conciliaciones")]
    assert "abr 2026" in tabla and "sep 2026" in tabla
    assert re.search(r"ago 2026 1 \$ 40\.000 \$ 0 \$ 0", tabla)
    assert re.search(r"sep 2026 4 \$ 2\.400\.000 \$ 500\.000 \$ 300\.000", tabla)


def test_las_conciliaciones_salen_de_la_agenda(como, db_session):
    """Contaba en una tabla vieja: decía 0 con dos mesas en la agenda."""
    db_session.add_all(
        [
            AgendaConciliacionRecord(fecha="2026-09-08", entidad="ENTIDAD A", estado="PROGRAMADA"),
            AgendaConciliacionRecord(
                fecha="2026-09-15", entidad="ENTIDAD B", estado="REALIZADA", mesa_id=4
            ),
            AgendaConciliacionRecord(fecha="2026-09-20", entidad="ENTIDAD C", estado="CANCELADA"),
            AgendaConciliacionRecord(fecha="2026-10-02", entidad="ENTIDAD D", estado="PROGRAMADA"),
        ]
    )
    db_session.commit()
    _glosa(db_session, factura="F1")
    hoja = _texto(como(COORDINACION).get(SEPTIEMBRE).text)
    mesas = hoja[hoja.index("5. Conciliaciones") : hoja.index("6. Cómo se cuenta")]
    assert "Mesas en la agenda 2" in mesas  # la cancelada y la de octubre no cuentan
    assert "Con acta 1" in mesas and "Canceladas 1" in mesas


def test_un_mes_sin_glosas_lo_dice(como):
    hoja = _texto(como(COORDINACION).get(SEPTIEMBRE).text)
    assert "Valor glosado $ 0 0 glosas en 0 facturas" in hoja
    assert "No hay glosas en este mes." in hoja


@pytest.mark.parametrize(
    ("consulta", "aviso"),
    [
        ("year=2026&month=13", "«Mes» es muy alto: lo máximo es 12."),
        ("year=2026&month=0", "«Mes» es muy bajo: lo mínimo es 1."),
        ("year=2026&month=trece", "«Mes» debe ser un número."),
        ("year=1900&month=9", "«Año» es muy bajo: lo mínimo es 2020."),
    ],
)
def test_un_mes_o_un_ano_mal_escritos_dicen_por_que(como, consulta, aviso):
    """Con el mes en letras contestaba «No se pudo generar», sin decir por qué."""
    r = como(COORDINACION).get("/informes/ejecutivo-mensual?" + consulta)
    assert r.status_code == 422
    assert r.json()["detail"] == aviso


def test_queda_anotado_quien_lo_saco(como, db_session):
    _glosa(db_session, factura="F1")
    como(COORDINACION).get(SEPTIEMBRE)
    (anotado,) = db_session.query(AuditLogRecord).filter_by(accion="INFORME_EJECUTIVO").all()
    assert anotado.usuario_email == COORDINACION["email"]
    assert anotado.detalle == "Informe Septiembre de 2026"
