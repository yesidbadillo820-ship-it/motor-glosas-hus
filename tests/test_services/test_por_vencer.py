"""Lo que está por vencer, cómo va su escrito y por dónde se radica (04-12-2026).

Yesid, 04-12-2026: «dígame cómo estamos de facturas próximas a vencer y cómo está en el
motor para radicarlas desde allá», y después «pero solo las mías, las de Yesid» (G-70).

Lo que se cuida:
  · son las que siguen contra el reloj, con la regla de Vencimientos: ni las radicadas
    en la entidad ni las copias ocultas, y sí la respondida que falta radicar;
  · los días son los del motor (15 días hábiles desde la recepción, con los festivos), y
    cuando el libro de Cartera trae su VENCE, manda el que venza primero;
  · el escrito dice lo mismo que la lista de la Bandeja (LISTO, NO LISTO, cambió…);
  · el canal es el de la ventana de «Marcar radicada»;
  · con el gestor, solo las suyas, con la regla de dueño del motor (el correo asignado y,
    sin correo, el GESTOR del libro), y diciendo a quiénes incluyó;
  · lo vencido hace mucho no tapa lo que está por vencer;
  · no se hace una consulta por cada factura.

Las facturas, las entidades, los gestores y los valores son de juguete. «Hoy» es el
viernes 04-12-2026; el 16-11 y el 08-12 son festivos.
"""

from __future__ import annotations

from datetime import date, datetime

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import ConceptoGlosaRecord, GlosaRecord, UsuarioRecord
from app.services import por_vencer as pv
from app.services import veredicto_guardado

HOY = date(2026, 12, 4)
ESCRITO = "<p>ESE HUS NO ACEPTA LA GLOSA: el servicio se prestó y está soportado.</p>"
GESTORA = "ANA PRUEBA"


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


def _glosa(db, factura: str, eps: str, recibida: date | None, **campos) -> GlosaRecord:
    datos = dict(
        eps=eps,
        paciente="PACIENTE DE PRUEBA 1098765432",
        factura=factura,
        codigo_glosa="TA0201",
        valor_objetado=100_000.0,
        etapa="INICIAL",
        estado="RADICADA",
        workflow_state="RADICADA",
        gestor_nombre=GESTORA,
        fecha_recepcion=datetime(recibida.year, recibida.month, recibida.day) if recibida else None,
    )
    datos.update(campos)
    g = GlosaRecord(**datos)
    db.add(g)
    db.commit()
    return g


def _calificada(veredicto: str, escrito: str = ESCRITO) -> dict:
    return dict(
        dictamen=escrito,
        veredicto_radicar=veredicto,
        veredicto_huella=veredicto_guardado.huella(escrito),
    )


def _por_factura(db, **kw) -> dict[str, pv.PorVencer]:
    info = pv.lo_que_esta_por_vencer(db, hoy=HOY, **kw)
    return {f.factura: f for f in info["filas"]}


# ── Los días ─────────────────────────────────────────────────────────────


def test_los_dias_del_motor_con_los_festivos(db):
    """Recibida el jueves 12-11: el día 15 hábil es hoy (el 16-11 es festivo). Recibida
    el 11-11: venció ayer. Recibida el 19-11: vence el 11-12, porque el 08-12 es festivo."""
    _glosa(db, "HUS1", "FAMISANAR", date(2026, 11, 12))
    _glosa(db, "HUS2", "FAMISANAR", date(2026, 11, 11))
    _glosa(db, "HUS3", "FAMISANAR", date(2026, 11, 19))
    filas = _por_factura(db)
    assert (filas["HUS1"].dias, filas["HUS1"].vence) == (0, date(2026, 12, 4))
    assert (filas["HUS2"].dias, filas["HUS2"].vence) == (-1, date(2026, 12, 3))
    assert (filas["HUS3"].dias, filas["HUS3"].vence) == (4, date(2026, 12, 11))


def test_con_el_vence_de_cartera_manda_el_que_venza_primero(db):
    """El libro del 30-11: recibida el 19-11, Cartera dice que vence el 09-12 y el motor
    cuenta hasta el 11-12. Se trabaja con el 09-12, que son 2 días hábiles."""
    _glosa(db, "HUS3", "FAMISANAR", date(2026, 11, 19), fecha_vencimiento=datetime(2026, 12, 9))
    (fila,) = _por_factura(db).values()
    assert (fila.dias, fila.vence_cartera, fila.dias_cartera) == (4, date(2026, 12, 9), 2)
    assert (fila.manda, fila.manda_cartera) == (2, True)


def test_si_cartera_vence_despues_manda_el_motor(db):
    _glosa(db, "HUS3", "FAMISANAR", date(2026, 11, 19), fecha_vencimiento=datetime(2026, 12, 15))
    (fila,) = _por_factura(db).values()
    assert (fila.dias, fila.dias_cartera, fila.manda, fila.manda_cartera) == (4, 6, 4, False)


def test_el_vence_de_cartera_ya_pasado(db):
    _glosa(db, "HUS3", "FAMISANAR", date(2026, 11, 19), fecha_vencimiento=datetime(2026, 12, 2))
    (fila,) = _por_factura(db).values()
    # Del 02-12 a hoy van el 3 y el 4: dos días hábiles de vencida.
    assert (fila.dias_cartera, fila.manda) == (-2, -2)


def test_entra_la_que_solo_vence_pronto_por_cartera(db):
    """Recibida el 01-12, al motor le quedan 12 días hábiles: con «a 10 días» no entraría.
    Pero su VENCE de Cartera es el 10-12 (3 días hábiles): entra."""
    _glosa(db, "HUS4", "FAMISANAR", date(2026, 12, 1), fecha_vencimiento=datetime(2026, 12, 10))
    _glosa(db, "HUS5", "FAMISANAR", date(2026, 12, 1))
    filas = _por_factura(db)
    assert set(filas) == {"HUS4"}
    assert (filas["HUS4"].dias, filas["HUS4"].dias_cartera, filas["HUS4"].manda) == (12, 3, 3)


def test_sin_fechas_queda_el_plazo_guardado(db):
    _glosa(db, "HUS9", "FAMISANAR", None, dias_restantes=2)
    _glosa(db, "HUS8", "FAMISANAR", None, dias_restantes=14)
    (fila,) = _por_factura(db).values()
    assert (fila.factura, fila.dias, fila.vence, fila.vence_cartera, fila.manda) == (
        "HUS9",
        2,
        None,
        None,
        2,
    )


def test_solo_las_que_caben_en_los_dias_pedidos(db):
    _glosa(db, "HUS3", "FAMISANAR", date(2026, 11, 19))  # 4 días
    _glosa(db, "HUS4", "FAMISANAR", date(2026, 12, 1))  # 12 días
    assert set(_por_factura(db)) == {"HUS3"}
    assert set(_por_factura(db, dias=3)) == set()
    assert set(_por_factura(db, dias=12)) == {"HUS3", "HUS4"}
    assert set(_por_factura(db, dias=60)) == {"HUS3", "HUS4"}


def test_van_de_la_que_vence_primero_a_la_ultima(db):
    _glosa(db, "HUS3", "FAMISANAR", date(2026, 11, 19))
    _glosa(db, "HUS2", "FAMISANAR", date(2026, 11, 11))
    _glosa(db, "HUS1", "FAMISANAR", date(2026, 11, 12))
    info = pv.lo_que_esta_por_vencer(db, hoy=HOY)
    assert [f.factura for f in info["filas"]] == ["HUS2", "HUS1", "HUS3"]
    assert info["en_juego"] == 3 and info["sin_mirar"] == 0


def test_la_cuenta_exacta_manda_aunque_la_consulta_traiga_de_mas(db, monkeypatch):
    """La consulta escoge las candidatas, y cada una se vuelve a contar. Si mañana la
    consulta cambia y trae de más, lo que no está por vencer no sale."""
    from app.services import bandeja_glosas as bandeja

    _glosa(db, "HUS3", "FAMISANAR", date(2026, 11, 19))  # 4 días
    _glosa(db, "HUS4", "FAMISANAR", date(2026, 12, 1))  # 12 días
    monkeypatch.setattr(bandeja, "con_plazo_hasta", lambda dias, hoy=None: bandeja.en_juego())
    assert set(_por_factura(db)) == {"HUS3"}


def test_con_otro_dia_como_hoy(db):
    """La misma factura, vista el 11-12 (su último día) y el 14-12 (vencida hace uno)."""
    _glosa(db, "HUS3", "FAMISANAR", date(2026, 11, 19))
    (el_11,) = pv.lo_que_esta_por_vencer(db, hoy=date(2026, 12, 11), dias=0)["filas"]
    (el_14,) = pv.lo_que_esta_por_vencer(db, hoy=date(2026, 12, 14), dias=-1)["filas"]
    assert (el_11.dias, el_14.dias) == (0, -1)
    assert pv.lo_que_esta_por_vencer(db, hoy=date(2026, 12, 11), dias=-1)["filas"] == []


@pytest.mark.parametrize(
    "dias, ultimo",
    [
        (0, date(2026, 12, 6)),  # sábado y domingo no gastan día
        (1, date(2026, 12, 8)),  # el lunes 7, y el festivo del 8 no gasta
        (2, date(2026, 12, 9)),
        (4, date(2026, 12, 13)),
        (-1, date(2026, 12, 3)),
        (-2, date(2026, 12, 2)),
    ],
)
def test_el_ultimo_dia_que_queda_a_tantos_dias_habiles(dias, ultimo):
    assert pv.ultimo_dia_a(dias, HOY) == ultimo
    assert pv.dias_habiles_hasta(ultimo, HOY) <= dias


def test_los_dias_habiles_hasta_una_fecha():
    assert pv.dias_habiles_hasta(None, HOY) is None
    assert pv.dias_habiles_hasta(HOY, HOY) == 0
    assert pv.dias_habiles_hasta(date(2026, 12, 9), HOY) == 2
    assert pv.dias_habiles_hasta(date(2026, 11, 30), HOY) == -4


# ── Cuáles entran ────────────────────────────────────────────────────────


def test_cuenta_lo_mismo_que_inicio_y_vencimientos(db):
    """Lo vencido y lo crítico, contra la cuenta de Inicio (`abiertas_y_plazos`), que es la
    de Vencimientos. Las fechas van contra el día de hoy de verdad, porque esa cuenta no
    deja escoger otro."""
    from datetime import timedelta

    from app.repositories.glosa_repository import _NO_OCULTA_POR_DUPLICADA
    from app.services import bandeja_glosas as bandeja
    from app.services.vencimiento_dinamico import umbral_critico

    hoy = date.today()
    for n, hace in enumerate((60, 40, 30, 24, 23, 22, 21, 20, 19, 18, 17, 16, 15, 10, 3, 0)):
        _glosa(db, f"HUS{n}", "FAMISANAR", hoy - timedelta(days=hace), valor_objetado=1000.0 + n)
    _glosa(db, "RESP", "FAMISANAR", hoy - timedelta(days=21), workflow_state="RESPONDIDA")
    _glosa(db, "RADI", "FAMISANAR", hoy - timedelta(days=40), workflow_state="RADICADA_EN_EPS")
    _glosa(db, "OCULTA", "FAMISANAR", hoy - timedelta(days=40), estado="DUPLICADA_OCULTA")
    _glosa(db, "SINFECHA", "FAMISANAR", None, dias_restantes=1)

    umbral = umbral_critico()
    de_inicio = bandeja.abiertas_y_plazos(db.query(GlosaRecord).filter(_NO_OCULTA_POR_DUPLICADA))
    filas = pv.lo_que_esta_por_vencer(db, hoy=hoy, dias=umbral)["filas"]
    vencidas = [f for f in filas if f.manda < 0]
    por_vencer = [f for f in filas if f.manda >= 0]
    assert de_inicio["vencidas"] > 0 and de_inicio["por_vencer"] > 0
    assert (len(vencidas), len(por_vencer)) == (de_inicio["vencidas"], de_inicio["por_vencer"])
    assert sum(f.valor for f in vencidas) == pytest.approx(de_inicio["valor_vencidas"])
    assert sum(f.valor for f in por_vencer) == pytest.approx(de_inicio["valor_por_vencer"])


def test_no_entran_las_radicadas_ni_las_copias_ocultas(db):
    _glosa(db, "HUS1", "FAMISANAR", date(2026, 11, 12))
    _glosa(db, "HUS5", "FAMISANAR", date(2026, 11, 12), workflow_state="RADICADA_EN_EPS")
    _glosa(db, "HUS6", "FAMISANAR", date(2026, 11, 12), estado="DUPLICADA_OCULTA")
    _glosa(db, "HUS7", "FAMISANAR", date(2026, 11, 12), estado="LEVANTADA")
    info = pv.lo_que_esta_por_vencer(db, hoy=HOY)
    assert [f.factura for f in info["filas"]] == ["HUS1"]
    assert info["en_juego"] == 1


def test_la_respondida_sin_radicar_sigue_contra_el_reloj(db):
    """La vista «abiertas» de la Bandeja la deja por fuera; Vencimientos e Inicio no. Es la
    que está lista para salir: si no saliera aquí, el informe no serviría."""
    _glosa(
        db,
        "HUS1",
        "FAMISANAR",
        date(2026, 11, 12),
        estado="RESPONDIDA",
        workflow_state="RESPONDIDA",
        **_calificada(veredicto_guardado.LISTO),
    )
    (fila,) = _por_factura(db).values()
    assert fila.respondida is True and fila.escrito == pv.LISTO


def test_lo_vencido_hace_mucho_no_tapa_lo_que_esta_por_vencer(db):
    """Con el tope se leen primero las más nuevas: lo que se queda por fuera es lo
    vencido hace más tiempo, y el informe dice cuántas fueron."""
    for n in range(4):
        _glosa(db, f"VIEJA{n}", "FAMISANAR", date(2026, 3, 2 + n))
    _glosa(db, "HUS1", "FAMISANAR", date(2026, 11, 12))
    _glosa(db, "HUS3", "FAMISANAR", date(2026, 11, 19))
    info = pv.lo_que_esta_por_vencer(db, hoy=HOY, tope=3)
    assert {f.factura for f in info["filas"]} == {"HUS1", "HUS3", "VIEJA3"}
    assert (info["en_juego"], info["sin_mirar"]) == (6, 3)
    completo = pv.lo_que_esta_por_vencer(db, hoy=HOY)
    assert (len(completo["filas"]), completo["sin_mirar"]) == (6, 0)


# ── De quién es cada factura ─────────────────────────────────────────────


def test_con_el_gestor_solo_las_suyas(db):
    _glosa(db, "HUS1", "FAMISANAR", date(2026, 11, 12))
    _glosa(db, "HUS2", "FAMISANAR", date(2026, 11, 12), gestor_nombre="OTRO GESTOR")
    _glosa(db, "HUS3", "FAMISANAR", date(2026, 11, 12), gestor_nombre=None)
    info = pv.lo_que_esta_por_vencer(db, hoy=HOY, gestor="ana")
    assert [f.factura for f in info["filas"]] == ["HUS1"]
    assert (info["entran"], info["gestores"], info["en_juego"]) == ([(GESTORA, 1)], [], 1)
    assert set(_por_factura(db, gestor="OTRO")) == {"HUS2"}
    assert set(_por_factura(db)) == {"HUS1", "HUS2", "HUS3"}


def test_el_nombre_se_busca_sin_tildes_ni_mayusculas(db):
    _glosa(db, "HUS1", "FAMISANAR", date(2026, 11, 12), gestor_nombre="MARÍA  GÓMEZ PEÑA")
    assert set(_por_factura(db, gestor="maria gomez")) == {"HUS1"}
    assert set(_por_factura(db, gestor="  GÓMEZ ")) == {"HUS1"}
    info = pv.lo_que_esta_por_vencer(db, hoy=HOY, gestor="María Gómez")
    assert info["entran"] == [("MARÍA GÓMEZ PEÑA", 1)]


def test_el_mismo_nombre_con_espacios_de_mas_es_una_sola_persona(db):
    """El libro guarda el GESTOR tal cual: «ANA  PRUEBA» es «ANA PRUEBA». Salen las dos
    facturas, y ninguna se pierde por el espacio."""
    _glosa(db, "HUS1", "FAMISANAR", date(2026, 11, 12), gestor_nombre="ANA PRUEBA")
    _glosa(db, "HUS2", "FAMISANAR", date(2026, 11, 12), gestor_nombre=" ANA  PRUEBA ")
    _glosa(
        db,
        "HUS3",
        "FAMISANAR",
        date(2026, 11, 12),
        gestor_nombre="ANA PRUEBA",
        auditor_email="  ",
    )
    info = pv.lo_que_esta_por_vencer(db, hoy=HOY, gestor="ana prueba")
    assert info["entran"] == [("ANA PRUEBA", 3)]
    assert {f.factura for f in info["filas"]} == {"HUS1", "HUS2", "HUS3"}
    assert info["en_juego"] == 3


def test_las_que_no_tienen_gestor_se_piden_por_su_letrero(db):
    _glosa(db, "HUS1", "FAMISANAR", date(2026, 11, 12))
    _glosa(db, "HUS2", "FAMISANAR", date(2026, 11, 12), gestor_nombre=None)
    _glosa(db, "HUS3", "FAMISANAR", date(2026, 11, 12), gestor_nombre="   ")
    info = pv.lo_que_esta_por_vencer(db, hoy=HOY, gestor="sin gestor")
    assert info["entran"] == [(pv.SIN_GESTOR, 2)]
    assert {f.factura for f in info["filas"]} == {"HUS2", "HUS3"}


def test_los_renglones_se_piden_por_tandas(db, monkeypatch):
    """Con más facturas que una tanda, ninguna se queda sin sus renglones."""
    monkeypatch.setattr(pv, "TANDA", 2)
    for n in range(5):
        g = _glosa(db, f"HUS{n}", "FAMISANAR", date(2026, 11, 12))
        db.add(ConceptoGlosaRecord(glosa_id=g.id, factura=g.factura, codigo_glosa="CO0701"))
    db.commit()
    filas = _por_factura(db)
    assert {f.renglones for f in filas.values()} == {1} and len(filas) == 5


def test_si_nadie_coincide_no_lista_nada_y_dice_quienes_hay(db):
    _glosa(db, "HUS1", "FAMISANAR", date(2026, 11, 12))
    _glosa(db, "HUS2", "FAMISANAR", date(2026, 11, 12))
    _glosa(db, "HUS3", "FAMISANAR", date(2026, 11, 12), gestor_nombre="OTRO GESTOR")
    _glosa(db, "HUS4", "FAMISANAR", date(2026, 11, 12), gestor_nombre="")
    info = pv.lo_que_esta_por_vencer(db, hoy=HOY, gestor="NADIE")
    assert (info["filas"], info["entran"], info["en_juego"]) == ([], [], 0)
    assert info["gestores"] == [(GESTORA, 2), ("OTRO GESTOR", 1), (pv.SIN_GESTOR, 1)]


def test_un_pedazo_de_nombre_que_coincide_con_dos_lo_dice(db):
    _glosa(db, "HUS1", "FAMISANAR", date(2026, 11, 12), gestor_nombre="ANA PRUEBA")
    _glosa(db, "HUS2", "FAMISANAR", date(2026, 11, 12), gestor_nombre="ANA OTRA")
    info = pv.lo_que_esta_por_vencer(db, hoy=HOY, gestor="ANA")
    assert info["entran"] == [("ANA OTRA", 1), ("ANA PRUEBA", 1)]
    assert len(info["filas"]) == 2
    uno = pv.lo_que_esta_por_vencer(db, hoy=HOY, gestor="ANA PRUEBA")
    assert uno["entran"] == [("ANA PRUEBA", 1)] and len(uno["filas"]) == 1


def test_la_asignada_en_el_motor_se_encuentra_por_el_usuario_y_por_el_correo(db):
    """Sin GESTOR del libro, la glosa es de quien tiene el correo asignado (PN-65)."""
    db.add(UsuarioRecord(nombre="Ana Prueba", email="Ana.P@hus.test", rol="AUDITOR", activo=1))
    db.commit()
    _glosa(
        db,
        "HUS1",
        "FAMISANAR",
        date(2026, 11, 12),
        gestor_nombre=None,
        auditor_email="ana.p@hus.test ",
    )
    por_nombre = pv.lo_que_esta_por_vencer(db, hoy=HOY, gestor="prueba")
    assert por_nombre["entran"] == [("Ana Prueba", 1)]
    assert [f.factura for f in por_nombre["filas"]] == ["HUS1"]
    assert set(_por_factura(db, gestor="ana.p@")) == {"HUS1"}


def test_si_el_libro_y_el_motor_la_llaman_distinto_salen_los_dos_nombres(db):
    db.add(UsuarioRecord(nombre="Ana P. Coordinación", email="ana@hus.test", rol="AUDITOR"))
    db.commit()
    _glosa(db, "HUS1", "FAMISANAR", date(2026, 11, 12), auditor_email="ana@hus.test")
    info = pv.lo_que_esta_por_vencer(db, hoy=HOY, gestor="ANA PRUEBA")
    assert info["entran"] == [("ANA PRUEBA (en el motor: Ana P. Coordinación)", 1)]
    assert len(info["filas"]) == 1


def test_la_reasignada_en_el_motor_es_de_quien_tiene_el_correo(db):
    """Dos glosas con el mismo GESTOR del libro y asignadas en el motor a dos personas.
    Por la persona sale solo la suya. Por el nombre del libro salen las dos, y el informe
    dice de quién es cada una en el motor."""
    db.add(UsuarioRecord(nombre="Ana Prueba", email="ana@hus.test", rol="AUDITOR"))
    db.add(UsuarioRecord(nombre="Beto Prueba", email="beto@hus.test", rol="AUDITOR"))
    db.commit()
    libro = "GESTOR DEL LIBRO"
    _glosa(
        db,
        "HUS1",
        "FAMISANAR",
        date(2026, 11, 12),
        gestor_nombre=libro,
        auditor_email="ana@hus.test",
    )
    _glosa(
        db,
        "HUS2",
        "FAMISANAR",
        date(2026, 11, 12),
        gestor_nombre=libro,
        auditor_email="beto@hus.test",
    )
    de_beto = pv.lo_que_esta_por_vencer(db, hoy=HOY, gestor="beto")
    assert [f.factura for f in de_beto["filas"]] == ["HUS2"]
    assert de_beto["entran"] == [("GESTOR DEL LIBRO (en el motor: Beto Prueba)", 1)]
    del_libro = pv.lo_que_esta_por_vencer(db, hoy=HOY, gestor="gestor del libro")
    assert {f.factura for f in del_libro["filas"]} == {"HUS1", "HUS2"}
    assert del_libro["entran"] == [
        ("GESTOR DEL LIBRO (en el motor: Ana Prueba)", 1),
        ("GESTOR DEL LIBRO (en el motor: Beto Prueba)", 1),
    ]


def test_quien_le_cambio_el_estado_no_es_el_dueno(db):
    """`responsable` guarda quién movió el estado, no de quién es la factura."""
    _glosa(
        db,
        "HUS1",
        "FAMISANAR",
        date(2026, 11, 12),
        gestor_nombre="OTRO GESTOR",
        responsable="ana.prueba@hus.test",
    )
    info = pv.lo_que_esta_por_vencer(db, hoy=HOY, gestor="ANA")
    assert (info["filas"], info["entran"]) == ([], [])


def test_el_gestor_de_cada_renglon(db):
    _glosa(db, "HUS1", "FAMISANAR", date(2026, 11, 12), gestor_nombre=" ANA   PRUEBA ")
    _glosa(db, "HUS2", "FAMISANAR", date(2026, 11, 12), gestor_nombre=None, auditor_email="x@y")
    _glosa(db, "HUS3", "FAMISANAR", date(2026, 11, 12), gestor_nombre=None)
    filas = _por_factura(db)
    assert {k: f.gestor for k, f in filas.items()} == {
        "HUS1": "ANA PRUEBA",
        "HUS2": "x@y",
        "HUS3": pv.SIN_GESTOR,
    }


# ── El escrito ───────────────────────────────────────────────────────────


def test_como_va_el_escrito(db):
    _glosa(db, "SIN", "FAMISANAR", date(2026, 11, 12))
    _glosa(db, "LISTO", "FAMISANAR", date(2026, 11, 12), **_calificada(veredicto_guardado.LISTO))
    _glosa(db, "NO", "FAMISANAR", date(2026, 11, 12), **_calificada(veredicto_guardado.NO_LISTO))
    _glosa(db, "SINCAL", "FAMISANAR", date(2026, 11, 12), dictamen=ESCRITO)
    cambiada = _calificada(veredicto_guardado.LISTO)
    cambiada["dictamen"] = ESCRITO + "<p>Otro párrafo, escrito después.</p>"
    _glosa(db, "CAMBIO", "FAMISANAR", date(2026, 11, 12), **cambiada)
    filas = _por_factura(db)
    assert {k: f.escrito for k, f in filas.items()} == {
        "SIN": pv.SIN_ESCRITO,
        "LISTO": pv.LISTO,
        "NO": pv.NO_LISTO,
        "SINCAL": pv.SIN_CALIFICAR,
        "CAMBIO": pv.CAMBIO,
    }


def test_el_escrito_dice_lo_mismo_que_la_lista_de_la_bandeja(db):
    """El veredicto de cada factura, contra el de la lista de la Bandeja."""
    from app.services import bandeja_glosas as bandeja

    _glosa(db, "LISTO", "FAMISANAR", date(2026, 11, 12), **_calificada(veredicto_guardado.LISTO))
    _glosa(db, "NO", "FAMISANAR", date(2026, 11, 12), **_calificada(veredicto_guardado.NO_LISTO))
    cambiada = _calificada(veredicto_guardado.LISTO)
    cambiada["dictamen"] = ESCRITO + "<p>Otro párrafo.</p>"
    _glosa(db, "CAMBIO", "FAMISANAR", date(2026, 11, 12), **cambiada)
    coordinacion = UsuarioRecord(rol="COORDINADOR", email="c@hus.test", nombre="C")
    de_la_lista = {
        i["factura"]: i["veredicto"]
        for i in bandeja.lista(db, coordinacion, alcance="todas")["items"]
    }
    nombres = {
        veredicto_guardado.LISTO: pv.LISTO,
        veredicto_guardado.NO_LISTO: pv.NO_LISTO,
        veredicto_guardado.ESCRITO_CAMBIO: pv.CAMBIO,
    }
    filas = _por_factura(db)
    assert {k: f.escrito for k, f in filas.items()} == {
        k: nombres[v] for k, v in de_la_lista.items()
    }


def test_los_renglones_y_los_que_ya_tienen_respuesta(db):
    g = _glosa(db, "HUS1", "FAMISANAR", date(2026, 11, 12))
    for n in range(3):
        db.add(
            ConceptoGlosaRecord(
                glosa_id=g.id,
                factura="HUS1",
                codigo_glosa="CO0701",
                valor_objetado=1000,
                respondido_en=datetime(2026, 12, 1) if n < 2 else None,
            )
        )
    db.commit()
    (fila,) = _por_factura(db).values()
    assert (fila.renglones, fila.contestados) == (3, 2)
    # Con renglones contestados hay escrito, aunque la cabecera no tenga el suyo.
    assert fila.escrito == pv.SIN_CALIFICAR


# ── Por dónde sale ───────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "eps, nit, dice, con_boton",
    [
        ("FAMISANAR", "830003564", "correo desde el motor", True),
        ("SANITAS S.A.S. EPS CONTRIBUTIVO", "800251440", "con el Excel de SANITAS", True),
        ("DISPENSARIO MEDICO BUCARAMANGA", "", "robot de SIMED", True),
        ("FOMAG", "", "robot de Horus", True),
        ("SALUD TOTAL EPS", "", "Subir a Salud Total", True),
        (
            "MUTUAL SER EPS",
            "",
            "robot de MUTUAL SER con el Excel, desde «Radicar respuestas»",
            False,
        ),
        ("COOSALUD EPS", "", "robot de COOSALUD con el Excel", False),
        ("SALUD MIA EPS", "", "por correo desde el motor si la plataforma no deja", False),
        ("ASMET SALUD EPS SAS", "", "correo desde el motor", True),
        ("NUEVA EPS", "", "a mano en NUEVA EPS: pide captcha o token", False),
        ("PROTEGER EPS", "901543211", "GENESIS", False),
        ("SEGUROS DEL ESTADO S.A.", "", "a mano en su portal", False),
        ("ENTIDAD QUE NO ESTA EN LA FICHA", "", "no dice por dónde", False),
    ],
)
def test_el_canal_es_el_de_la_ventana(db, eps, nit, dice, con_boton):
    _glosa(db, "HUS1", eps, date(2026, 11, 12), tercero_nit=nit or None)
    (fila,) = _por_factura(db).values()
    assert dice in fila.canal, fila.canal
    assert fila.desde_la_bandeja is con_boton


def test_dice_lo_mismo_que_la_ventana_de_marcar_radicada(db):
    """Si sale con un botón, contra lo que arma de verdad la ventana para esa glosa."""
    from app.services import bandeja_glosas as bandeja

    entidades = ("FAMISANAR", "FOMAG", "NUEVA EPS", "SALUD TOTAL EPS", "MUTUAL SER EPS")
    for n, eps in enumerate(entidades):
        g = _glosa(db, f"HUS{n}", eps, date(2026, 11, 12))
        correo = bandeja.correo_de_la_glosa(g, None, con_el_motor=False)
        canal = bandeja.canal_para_la_ventana(db, g, correo)
        fila = _por_factura(db)[f"HUS{n}"]
        assert fila.desde_la_bandeja is bool(
            canal["robot"] or canal["salud_total"] or (correo and not correo.get("opcional"))
        ), eps


@pytest.mark.parametrize(
    "canal, correo, dice, con_boton",
    [
        (None, None, "no se pudo saber el canal", False),
        ({"modo": "FISICO"}, None, "en físico", False),
        ({"modo": "CORREO"}, None, "correo a mano", False),
        ({"modo": "PORTAL", "portal": "X"}, {"opcional": True}, "si la plataforma no deja", False),
        ({"modo": "CORREO", "sanitas": False}, {"para": ["a"]}, "correo desde el motor", True),
        # Con robot manda el robot, aunque la entidad también tenga correo.
        (
            {"modo": "ROBOT", "portal": "FOMAG", "robot": {"nombre": "Horus (FOMAG)"}},
            {"para": ["a"]},
            "robot de Horus (FOMAG), desde «Marcar radicada»",
            True,
        ),
        # Un robot sin nombre propio se llama como su portal.
        (
            {"modo": "ROBOT", "portal": "X", "robot": {"portal": "X"}},
            None,
            "robot de X, desde",
            True,
        ),
    ],
)
def test_como_sale_en_pocas_palabras(canal, correo, dice, con_boton):
    frase, boton = pv.como_sale(canal, correo)
    assert dice in frase and boton is con_boton


# ── Sin una consulta por factura ─────────────────────────────────────────


def _consultas(db, cuantas: int, **kw) -> int:
    for n in range(cuantas):
        entidad = ("FAMISANAR", "FOMAG", "DISPENSARIO MEDICO BUCARAMANGA")[n % 3]
        _glosa(db, f"HUS{cuantas}-{n}", entidad, date(2026, 11, 12))
    hechas = []
    motor = db.get_bind()

    def contar(conn, cursor, statement, parameters, context, executemany):
        hechas.append(statement)

    event.listen(motor, "before_cursor_execute", contar)
    try:
        info = pv.lo_que_esta_por_vencer(db, hoy=HOY, **kw)
    finally:
        event.remove(motor, "before_cursor_execute", contar)
    assert len(info["filas"]) >= cuantas
    return len(hechas)


def test_no_hace_una_consulta_por_cada_factura(db):
    con_tres = _consultas(db, 3)
    con_treinta = _consultas(db, 30)
    assert con_tres == con_treinta == 3  # cuántas hay, las que vencen y sus renglones


def test_con_el_gestor_tampoco(db):
    con_tres = _consultas(db, 3, gestor="ANA")
    con_treinta = _consultas(db, 30, gestor="ANA")
    assert con_tres == con_treinta == 4  # los dueños, los usuarios, las que vencen, renglones


def test_no_trae_el_nombre_del_paciente(db):
    _glosa(db, "HUS1", "FAMISANAR", date(2026, 11, 12))
    (fila,) = _por_factura(db).values()
    assert "PACIENTE" not in repr(fila) and "1098765432" not in repr(fila)
