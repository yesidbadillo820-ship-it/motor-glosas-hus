"""Lo que está por vencer, cómo va su escrito y por dónde se radica (04-12-2026).

Yesid, 04-12-2026: «dígame cómo estamos de facturas próximas a vencer y cómo está en el
motor para radicarlas desde allá», y después «pero solo las mías, las de Yesid» (G-70).

Lo que se cuida:
  · son las que siguen contra el reloj, con la regla de Vencimientos: ni las radicadas
    en la entidad ni las copias ocultas, y sí la respondida que falta radicar;
  · los días son los del motor (15 días hábiles desde la recepción del DGH, con los
    festivos), y son los que mandan (P-293). El VENCE del libro de Cartera es el margen:
    una factura con el margen en los días pedidos entra, aunque al motor le queden más;
  · lo vencido se cuenta todo, por entidad; en detalle, solo lo de los últimos días;
  · el escrito dice lo mismo que la lista de la Bandeja (LISTO, NO LISTO, cambió…);
  · el canal es el de la ventana de «Marcar radicada»;
  · con el gestor, solo las suyas, con la regla de dueño del motor (el correo asignado y,
    sin correo, el GESTOR del libro), y diciendo a quiénes incluyó;
  · lo vencido hace mucho no tapa lo que está por vencer;
  · no se hace una consulta por cada factura;
  · de una factura que se pida por su número dice cómo está, aunque ya no corra: contra
    el reloj, radicada (con la cuenta del control de envíos), cerrada de otra manera o
    que no está en el motor.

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
from app.models.db import ConceptoGlosaRecord, EnvioFacturaRecord, GlosaRecord, UsuarioRecord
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


def test_manda_la_cuenta_del_motor_y_cartera_es_el_margen(db):
    """P-293 (Yesid, 02-12-2026): «Manda el DGH. El 9/12 queda como margen: la respuesta se
    radica antes de esa fecha». Recibida el 19-11: el motor cuenta hasta el 11-12 y el
    libro dice 09-12."""
    _glosa(db, "HUS3", "FAMISANAR", date(2026, 11, 19), fecha_vencimiento=datetime(2026, 12, 9))
    (fila,) = _por_factura(db).values()
    assert (fila.dias, fila.vence) == (4, date(2026, 12, 11))
    assert (fila.vence_cartera, fila.dias_cartera) == (date(2026, 12, 9), 2)
    assert (fila.manda, fila.primero, fila.separacion) == (4, 2, 2)
    assert (fila.margen_pasado, fila.fechas_lejos) == (False, False)


def test_si_cartera_vence_despues_tambien_manda_el_motor(db):
    _glosa(db, "HUS3", "FAMISANAR", date(2026, 11, 19), fecha_vencimiento=datetime(2026, 12, 15))
    (fila,) = _por_factura(db).values()
    assert (fila.dias, fila.dias_cartera, fila.manda, fila.primero) == (4, 6, 4, 4)
    assert (fila.margen_pasado, fila.fechas_lejos) == (False, False)


def test_el_margen_de_cartera_ya_pasado_no_la_da_por_vencida(db):
    """El caso real del 04-12-2026: una factura lista que el motor daba por vencer ESE día
    y cuyo margen de Cartera había pasado el 02-12. La primera versión la llamaba «ya
    vencida hace 2 días», contra P-293. Vence hoy, y el margen ya pasó."""
    _glosa(db, "HUS1", "FAMISANAR", date(2026, 11, 12), fecha_vencimiento=datetime(2026, 12, 2))
    (fila,) = _por_factura(db).values()
    assert (fila.dias, fila.dias_cartera) == (0, -2)
    assert (fila.manda, fila.primero, fila.margen_pasado) == (0, -2, True)


def test_dos_fechas_que_se_llevan_mucho_se_avisan(db):
    """El otro caso real del 04-12: Cartera decía 03/12 y el motor 16/12. Entre las dos van
    8 días hábiles (el 8 es festivo); lo normal son 2. Una recepción está mal."""
    _glosa(
        db, "HUS9", "MUTUAL SER EPS", date(2026, 11, 24), fecha_vencimiento=datetime(2026, 12, 3)
    )
    (fila,) = _por_factura(db).values()
    assert (fila.vence, fila.dias, fila.dias_cartera) == (date(2026, 12, 16), 7, -1)
    assert (fila.separacion, fila.fechas_lejos, fila.margen_pasado) == (8, True, True)


@pytest.mark.parametrize("separacion, lejos", [(None, False), (0, False), (3, False), (4, True)])
def test_cuanto_es_lejos(separacion, lejos):
    fila = pv.PorVencer(
        glosa_id=1,
        factura="HUS1",
        entidad="X",
        gestor="",
        valor=0.0,
        renglones=0,
        contestados=0,
        dias=5,
        vence=None,
        vence_cartera=None,
        dias_cartera=None,
        separacion=separacion,
        escrito=pv.SIN_ESCRITO,
        respondida=False,
        estado="",
        canal="",
        desde_la_bandeja=False,
    )
    assert fila.fechas_lejos is lejos


def test_entra_la_que_tiene_el_margen_de_cartera_cerca(db):
    """Recibida el 01-12, al motor le quedan 12 días hábiles: con «a 10 días» no entraría.
    Pero su margen de Cartera es el 10-12 (3 días hábiles): entra, con los 12 del motor."""
    _glosa(db, "HUS4", "FAMISANAR", date(2026, 12, 1), fecha_vencimiento=datetime(2026, 12, 10))
    _glosa(db, "HUS5", "FAMISANAR", date(2026, 12, 1))
    filas = _por_factura(db)
    assert set(filas) == {"HUS4"}
    fila = filas["HUS4"]
    assert (fila.dias, fila.dias_cartera, fila.manda, fila.primero) == (12, 3, 12, 3)


def test_con_el_mismo_plazo_va_primero_la_del_margen_mas_cerca(db):
    _glosa(db, "HUS3", "FAMISANAR", date(2026, 11, 19))
    _glosa(db, "HUS4", "FAMISANAR", date(2026, 11, 19), fecha_vencimiento=datetime(2026, 12, 9))
    _glosa(
        db,
        "HUS5",
        "ASMET SALUD EPS SAS",
        date(2026, 11, 19),
        fecha_vencimiento=datetime(2026, 12, 7),
    )
    info = pv.lo_que_esta_por_vencer(db, hoy=HOY)
    assert [f.factura for f in info["filas"]] == ["HUS5", "HUS4", "HUS3"]


def test_la_que_el_motor_no_puede_contar_entra_con_la_fecha_de_cartera(db):
    """Sin recepción ni plazo guardado, lo único que hay es el VENCE del libro. El motor
    guarda 0 cuando no se le da plazo, así que esto pasa solo en glosas viejas, de antes
    de esa columna: aquí se les quita a mano."""
    from sqlalchemy import update

    _glosa(db, "HUS6", "FAMISANAR", None, fecha_vencimiento=datetime(2026, 12, 9))
    _glosa(db, "HUS7", "FAMISANAR", None, fecha_vencimiento=datetime(2026, 12, 2))
    _glosa(db, "HUS8", "FAMISANAR", None, fecha_vencimiento=datetime(2026, 10, 1))
    _glosa(db, "HUS9", "FAMISANAR", None, fecha_vencimiento=datetime(2027, 1, 20))
    _glosa(db, "HUS0", "FAMISANAR", None)
    db.execute(update(GlosaRecord).values(dias_restantes=None))
    db.commit()
    filas = _por_factura(db)
    assert {k: (f.dias, f.manda) for k, f in filas.items()} == {
        "HUS6": (None, 2),
        "HUS7": (None, -2),
    }
    assert filas["HUS6"].margen_pasado is False and filas["HUS6"].separacion is None


def test_la_condicion_de_la_que_no_tiene_plazo_que_contar(db):
    """Ni fecha base ni número guardado. La condición vive en `bandeja_glosas`, con la
    cuenta del plazo: este informe no nombra el número guardado (el candado de P-305, que
    la batería del 04-12-2026 hizo cumplir)."""
    from sqlalchemy import update

    from app.services import bandeja_glosas as bandeja

    _glosa(db, "SIN-NADA", "FAMISANAR", None)
    _glosa(db, "CON-NUMERO", "FAMISANAR", None, dias_restantes=3)
    _glosa(db, "CON-FECHA", "FAMISANAR", date(2026, 11, 19))
    db.execute(
        update(GlosaRecord).where(GlosaRecord.factura != "CON-NUMERO").values(dias_restantes=None)
    )
    db.commit()
    halladas = db.query(GlosaRecord.factura).filter(bandeja.sin_plazo_que_contar()).all()
    assert [f for (f,) in halladas] == ["SIN-NADA"]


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
    de_verdad = bandeja.con_plazo_hasta
    monkeypatch.setattr(
        bandeja,
        "con_plazo_hasta",
        # «Por vencer» trae todo; lo de «hace cuánto venció» queda como es.
        lambda dias, hoy=None: bandeja.en_juego() if dias >= 0 else de_verdad(dias, hoy),
    )
    assert set(_por_factura(db)) == {"HUS3"}


def test_la_cuenta_exacta_tambien_manda_hacia_atras(db, monkeypatch):
    """Lo mismo con lo vencido hace mucho: aunque la consulta lo trajera, no sale."""
    from sqlalchemy import false

    from app.services import bandeja_glosas as bandeja

    _glosa(db, "VIEJA", "FAMISANAR", date(2026, 3, 2))
    _glosa(db, "HUS2", "FAMISANAR", date(2026, 11, 11))  # venció ayer
    de_verdad = bandeja.con_plazo_hasta
    monkeypatch.setattr(
        bandeja,
        "con_plazo_hasta",
        # «Venció hace más de tantos días» no encuentra ninguna: la consulta trae todas.
        lambda dias, hoy=None: false() if dias < -1 else de_verdad(dias, hoy),
    )
    assert set(_por_factura(db)) == {"HUS2"}


def test_con_otro_dia_como_hoy(db):
    """La misma factura, vista el 11-12 (su último día) y el 14-12 (vencida hace uno)."""
    _glosa(db, "HUS3", "FAMISANAR", date(2026, 11, 19))
    el_dia_11 = pv.lo_que_esta_por_vencer(db, hoy=date(2026, 12, 11), dias=0)
    el_dia_14 = pv.lo_que_esta_por_vencer(db, hoy=date(2026, 12, 14), dias=-1)
    (el_11,), (el_14,) = el_dia_11["filas"], el_dia_14["filas"]
    assert (el_11.dias, el_14.dias) == (0, -1)
    # La cuenta de todo lo vencido también es la de ese día.
    assert (el_dia_11["vencidas"]["cuantas"], el_dia_14["vencidas"]["cuantas"]) == (0, 1)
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
    info = pv.lo_que_esta_por_vencer(db, hoy=hoy, dias=umbral, atras=pv.DIAS_MAXIMOS)
    vencidas = [f for f in info["filas"] if f.manda < 0]
    por_vencer = [f for f in info["filas"] if f.manda >= 0]
    assert de_inicio["vencidas"] > 0 and de_inicio["por_vencer"] > 0
    # Todo lo vencido, contado en la consulta…
    assert info["vencidas"]["cuantas"] == de_inicio["vencidas"]
    assert info["vencidas"]["valor"] == pytest.approx(de_inicio["valor_vencidas"])
    # …y factura por factura, cuando se piden todos los días hacia atrás.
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


def _recibida_con(dias: int) -> date:
    """Un día de recepción al que hoy el motor le cuenta esos días."""
    from datetime import timedelta

    from app.services.vencimiento_dinamico import dias_restantes_hoy

    d = HOY
    for _ in range(400):
        if d.weekday() < 5 and dias_restantes_hoy(d, HOY) == dias:
            return d
        d -= timedelta(days=1)
    raise AssertionError(f"no hay recepción con {dias} días")


def test_lo_vencido_hace_mucho_solo_se_cuenta(db):
    """El caso real del 04-12-2026: 4.401 glosas contra el reloj de un gestor, casi todas
    vencidas hace meses. En detalle salen las de los últimos días; las demás se cuentan."""
    for n in range(4):
        _glosa(db, f"VIEJA{n}", "COOSALUD EPS", date(2026, 3, 2 + n), valor_objetado=1000.0)
    _glosa(db, "HUS2", "FAMISANAR", date(2026, 11, 11))
    _glosa(db, "HUS1", "FAMISANAR", date(2026, 11, 12))
    _glosa(db, "HUS3", "FAMISANAR", date(2026, 11, 19))
    info = pv.lo_que_esta_por_vencer(db, hoy=HOY)
    assert [f.factura for f in info["filas"]] == ["HUS2", "HUS1", "HUS3"]
    assert (info["en_juego"], info["sin_mirar"], info["atras"]) == (7, 0, pv.ATRAS_POR_DEFECTO)
    assert info["vencidas"] == {
        "cuantas": 5,
        "valor": 104_000.0,
        "por_entidad": [("COOSALUD EPS", 4, 4000.0), ("FAMISANAR", 1, 100_000.0)],
    }
    con_todas = pv.lo_que_esta_por_vencer(db, hoy=HOY, atras=pv.DIAS_MAXIMOS)
    assert len(con_todas["filas"]) == 7 and con_todas["vencidas"] == info["vencidas"]


def test_cuantos_dias_hacia_atras_salen_en_detalle(db):
    _glosa(db, "HACE10", "FAMISANAR", _recibida_con(-10))
    _glosa(db, "HACE11", "FAMISANAR", _recibida_con(-11))
    _glosa(db, "HACE3", "FAMISANAR", _recibida_con(-3))
    assert set(_por_factura(db)) == {"HACE10", "HACE3"}
    assert set(_por_factura(db, atras=2)) == set()
    assert set(_por_factura(db, atras=3)) == {"HACE3"}
    assert set(_por_factura(db, atras=11)) == {"HACE11", "HACE10", "HACE3"}
    # Lo vencido se cuenta todo, salga o no en detalle.
    assert pv.lo_que_esta_por_vencer(db, hoy=HOY, atras=0)["vencidas"]["cuantas"] == 3


def test_el_tope_deja_por_fuera_lo_mas_viejo_y_lo_dice(db):
    for dias in (-1, -2, -3, -4):
        _glosa(db, f"HACE{-dias}", "FAMISANAR", _recibida_con(dias))
    for n in range(2):  # vencidas hace meses: ni se leen ni cuentan como «sin leer»
        _glosa(db, f"VIEJA{n}", "FAMISANAR", date(2026, 3, 2 + n))
    _glosa(db, "HUS1", "FAMISANAR", date(2026, 11, 12))
    _glosa(db, "HUS3", "FAMISANAR", date(2026, 11, 19))
    info = pv.lo_que_esta_por_vencer(db, hoy=HOY, tope=3)
    assert {f.factura for f in info["filas"]} == {"HUS3", "HUS1", "HACE1"}
    assert (info["en_juego"], info["sin_mirar"]) == (8, 3)
    # El tope no cambia la cuenta de todo lo vencido.
    assert info["vencidas"]["cuantas"] == 6
    assert pv.lo_que_esta_por_vencer(db, hoy=HOY)["sin_mirar"] == 0


def test_lo_vencido_se_cuenta_por_entidad_con_el_nombre_de_la_bandeja(db):
    _glosa(db, "A1", "COOSALUD EPS", _recibida_con(-1), valor_objetado=10.0)
    _glosa(db, "A2", "COOSALUD EPS", _recibida_con(-30), valor_objetado=20.0)
    _glosa(db, "A3", "COOSALUD EPS", _recibida_con(-90), valor_objetado=30.0)
    _glosa(db, "B1", "FOMAG", _recibida_con(-2), valor_objetado=500.0)
    _glosa(db, "C1", "FAMISANAR", date(2026, 11, 12), valor_objetado=7.0)  # vence hoy: no cuenta
    _glosa(db, "D1", "FOMAG", _recibida_con(-5), workflow_state="RADICADA_EN_EPS")
    vencidas = pv.lo_que_esta_por_vencer(db, hoy=HOY)["vencidas"]
    assert vencidas == {
        "cuantas": 4,
        "valor": 560.0,
        "por_entidad": [("COOSALUD EPS", 3, 60.0), ("FOMAG", 1, 500.0)],
    }


def test_con_la_entidad_solo_las_suyas(db):
    _glosa(db, "A1", "COOSALUD EPS", _recibida_con(-1))
    _glosa(db, "A2", "COOSALUD EPS", date(2026, 11, 19))
    _glosa(db, "B1", "FOMAG", _recibida_con(-2))
    info = pv.lo_que_esta_por_vencer(db, hoy=HOY, entidad="coosalud")
    assert [f.factura for f in info["filas"]] == ["A1", "A2"]
    assert (info["entidad"], info["en_juego"], info["vencidas"]["cuantas"]) == ("coosalud", 2, 1)
    assert pv.lo_que_esta_por_vencer(db, hoy=HOY, entidad="NO ESTA")["filas"] == []


def test_con_el_gestor_y_la_entidad_cuenta_solo_lo_de_los_dos(db):
    """«Contra el reloj» es lo del gestor en esa entidad, no todo lo del gestor."""
    _glosa(db, "A1", "COOSALUD EPS", _recibida_con(-1))
    _glosa(db, "A2", "FOMAG", _recibida_con(-1))
    _glosa(db, "B1", "COOSALUD EPS", _recibida_con(-1), gestor_nombre="OTRO GESTOR")
    info = pv.lo_que_esta_por_vencer(db, hoy=HOY, gestor="ana", entidad="coosalud")
    assert [f.factura for f in info["filas"]] == ["A1"]
    assert (info["en_juego"], info["vencidas"]["cuantas"], info["entran"]) == (
        1,
        1,
        [(GESTORA, 2)],
    )


def test_lo_vencido_de_un_gestor_no_cuenta_lo_de_otro(db):
    _glosa(db, "A1", "COOSALUD EPS", _recibida_con(-1))
    _glosa(db, "A2", "COOSALUD EPS", _recibida_con(-40))
    _glosa(db, "B1", "COOSALUD EPS", _recibida_con(-40), gestor_nombre="OTRO GESTOR")
    info = pv.lo_que_esta_por_vencer(db, hoy=HOY, gestor="ana")
    assert (info["en_juego"], info["vencidas"]["cuantas"]) == (2, 2)
    assert pv.lo_que_esta_por_vencer(db, hoy=HOY)["vencidas"]["cuantas"] == 3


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
        # 09-12-2026 (P-263): PROTEGER tiene su robot de GENESIS desde la ventana.
        ("PROTEGER EPS", "901543211", "robot de GENESIS (PROTEGER), desde", True),
        # La de PROTEGER que la ficha halla por el NIT y cuyo nombre no lo dice.
        ("CAJACOPI EPS S.A.S.", "901543211", "a mano en GENESIS: el nombre", False),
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
    # Cuántas hay, todo lo vencido por entidad, las que vencen y sus renglones.
    assert con_tres == con_treinta == 4


def test_con_el_gestor_tampoco(db):
    con_tres = _consultas(db, 3, gestor="ANA")
    con_treinta = _consultas(db, 30, gestor="ANA")
    # Los dueños, los usuarios, cuántas hay, todo lo vencido, las que vencen y sus renglones.
    assert con_tres == con_treinta == 6


def test_no_trae_el_nombre_del_paciente(db):
    _glosa(db, "HUS1", "FAMISANAR", date(2026, 11, 12))
    (fila,) = _por_factura(db).values()
    assert "PACIENTE" not in repr(fila) and "1098765432" not in repr(fila)


# ── Cómo está una factura que se pide por su número ──────────────────────


def _radicada(**campos) -> dict:
    """Los datos que deja «Marcar radicada» cuando el motor envía el correo."""
    datos = dict(
        estado="RESPONDIDA",
        workflow_state="RADICADA_EN_EPS",
        numero_radicado="GI-33-9784-2026",
        radicado_en=datetime(2026, 11, 30, 15, 0),
        radicado_por="ana@hus.test",
        radicado_observacion="Enviado por el motor desde glosas@hus.test a la entidad.",
    )
    datos.update(campos)
    return datos


def _fichas(db, *facturas: str) -> dict[str, pv.DeLaFactura]:
    return {f.factura: f for f in pv.como_estan(db, list(facturas), hoy=HOY)["facturas"]}


def test_la_que_sigue_contra_el_reloj_trae_la_ficha_del_informe(db):
    """La misma ficha que saldría en el informe: los días, el escrito y el canal."""
    _glosa(db, "HUS0000970942", "FAMISANAR", date(2026, 11, 19), **_calificada("LISTO"))
    (ficha,) = _fichas(db, "HUS0000970942").values()
    assert ficha.situacion == pv.CONTRA_EL_RELOJ
    (fila,) = ficha.corren
    assert (fila.factura, fila.dias, fila.vence) == ("HUS0000970942", 4, date(2026, 12, 11))
    assert (fila.escrito, fila.gestor) == (pv.LISTO, GESTORA)
    assert fila == _por_factura(db)["HUS0000970942"]
    assert (ficha.radicadas, ficha.cerradas, ficha.ocultas) == ([], [], 0)


def test_la_radicada_dice_cuando_con_que_gi_y_por_donde(db):
    """Ya no sale en el informe, y es la que el plan llama «sin constancia»: aquí se ve
    la fecha, el GI y el canal, con la cuenta del control de envíos."""
    _glosa(db, "HUS0000970465", "SANITAS EPS", date(2026, 11, 10), **_radicada())
    (ficha,) = _fichas(db, "HUS0000970465").values()
    assert ficha.situacion == pv.RADICADA
    assert (ficha.corren, ficha.cerradas) == ([], [])
    (envio,) = ficha.radicadas
    assert (envio.fecha, envio.gi) == (date(2026, 11, 30), "GI-33-9784-2026")
    assert envio.canal == "Correo, desde el motor"
    assert envio.valor_glosado == 100_000.0


def test_la_radicada_a_mano_y_sin_gi_lo_dice_tal_cual(db):
    """Lo que no está escrito sale vacío: no se inventa un GI ni una fecha."""
    _glosa(
        db,
        "HUS0000970786",
        "MUNDIAL DE SEGUROS",
        date(2026, 11, 10),
        **_radicada(numero_radicado="12345", radicado_en=None, radicado_observacion="en el portal"),
    )
    (envio,) = _fichas(db, "HUS0000970786")["HUS0000970786"].radicadas
    assert (envio.fecha, envio.gi, envio.radicado_de_la_entidad) == (None, "", "12345")
    assert envio.canal == "A mano, con «Marcar radicada»"


def test_la_que_envio_el_robot_de_subir_excel_sale_aunque_su_glosa_siga_corriendo(db):
    """El robot de «Subir Excel» (MUTUAL SER) no marca la glosa: en el motor sigue contra
    el reloj. La ficha trae las dos cosas, para que se vea que falta marcarla."""
    _glosa(db, "HUS0000972027", "MUTUAL SER EPS", date(2026, 11, 24))
    db.add(
        EnvioFacturaRecord(
            entidad="MUTUAL SER",
            factura="HUS972027",
            estado="ENVIADA",
            valor=398_600.0,
            enviada_en=datetime(2026, 12, 2, 16, 0),
        )
    )
    db.commit()
    (ficha,) = _fichas(db, "HUS0000972027").values()
    assert ficha.situacion == pv.CONTRA_EL_RELOJ
    assert [f.factura for f in ficha.corren] == ["HUS0000972027"]
    (envio,) = ficha.radicadas
    assert (envio.fecha, envio.glosa) == (date(2026, 12, 2), None)
    assert envio.canal == "Robot del portal, desde «Subir Excel»"


def test_la_que_el_robot_dejo_a_medias_no_cuenta_como_enviada(db):
    _glosa(db, "HUS0000972027", "MUTUAL SER EPS", date(2026, 11, 24))
    db.add(EnvioFacturaRecord(entidad="MUTUAL SER", factura="HUS0000972027", estado="LLENADA"))
    db.commit()
    assert _fichas(db, "HUS0000972027")["HUS0000972027"].radicadas == []


@pytest.mark.parametrize(
    "campos, estado",
    [
        (dict(estado="LEVANTADA"), "LEVANTADA"),
        (dict(workflow_state="CONCILIADA"), "CONCILIADA"),
        (dict(estado="anulada "), "ANULADA"),
        # Con los dos, se dice el del flujo de trabajo, que es el más reciente.
        (dict(estado="LEVANTADA", workflow_state="CONCILIADA"), "CONCILIADA"),
    ],
)
def test_la_cerrada_de_otra_manera_dice_el_estado_que_la_cierra(db, campos, estado):
    _glosa(db, "HUS0000960001", "FAMISANAR", date(2026, 10, 1), valor_objetado=55_000.0, **campos)
    (ficha,) = _fichas(db, "HUS0000960001").values()
    assert ficha.situacion == pv.CERRADA
    (cerrada,) = ficha.cerradas
    assert (cerrada.estado, cerrada.valor) == (estado, 55_000.0)
    assert cerrada.entidad and "PACIENTE" not in repr(cerrada)
    assert (ficha.corren, ficha.radicadas) == ([], [])


def test_la_que_no_esta_en_el_motor(db):
    _glosa(db, "HUS0000970942", "FAMISANAR", date(2026, 11, 19))
    (ficha,) = _fichas(db, "HUS0000999999").values()
    assert (ficha.factura, ficha.situacion, ficha.ocultas) == ("HUS0000999999", pv.NO_ESTA, 0)


def test_las_copias_ocultas_no_cuentan_pero_se_dicen(db):
    """Las copias viejas de la caja de conceptos van ocultas (P-267): no son la glosa."""
    _glosa(db, "HUS0000970942", "FAMISANAR", date(2026, 11, 19), estado="DUPLICADA_OCULTA")
    _glosa(db, "HUS0000970942", "FAMISANAR", date(2026, 11, 19), estado="DUPLICADA_OCULTA")
    (ficha,) = _fichas(db, "HUS0000970942").values()
    assert (ficha.situacion, ficha.ocultas) == (pv.NO_ESTA, 2)
    _glosa(db, "HUS0000970942", "FAMISANAR", date(2026, 11, 19))
    (ficha,) = _fichas(db, "HUS0000970942").values()
    assert (ficha.situacion, len(ficha.corren), ficha.ocultas) == (pv.CONTRA_EL_RELOJ, 1, 2)


@pytest.mark.parametrize("escrita", ["HUS0000970942", "HUS970942", "970942", " hus0000970942 "])
def test_la_misma_factura_escrita_de_varias_maneras(db, escrita):
    """Y sin confundirla con otra que termina igual: la 1970942 no es la 970942."""
    _glosa(db, "HUS0000970942", "FAMISANAR", date(2026, 11, 19))
    _glosa(db, "HUS0001970942", "FAMISANAR", date(2026, 11, 19))
    (ficha,) = _fichas(db, escrita).values()
    assert ficha.factura == "HUS0000970942"
    assert [f.factura for f in ficha.corren] == ["HUS0000970942"]


def test_las_pedidas_van_como_las_guarda_el_motor_sin_repetir_y_en_su_orden():
    escritas = ["HUS970942", "970942", " hus0000970942 ", "", "HUS0000970465", "  ", "abc"]
    assert pv.las_pedidas(escritas) == ["HUS0000970942", "HUS0000970465", "ABC"]


def test_la_consulta_por_factura_con_otro_dia_como_hoy(db):
    """Recibida el 19-11: el 04-12 le quedan 4 días hábiles; el 09-12, 2 (el 8 es festivo)."""
    _glosa(db, "HUS0000970942", "FAMISANAR", date(2026, 11, 19))
    info = pv.como_estan(db, ["HUS0000970942"], hoy=date(2026, 12, 9))
    assert (info["hoy"], info["facturas"][0].corren[0].dias) == (date(2026, 12, 9), 2)


def test_la_guardada_sin_ceros_tambien_se_encuentra(db):
    _glosa(db, "HUS970942", "FAMISANAR", date(2026, 11, 19))
    (ficha,) = _fichas(db, "HUS0000970942").values()
    assert [f.factura for f in ficha.corren] == ["HUS970942"]


def test_salen_en_el_orden_en_que_se_pidieron_y_sin_repetir(db):
    _glosa(db, "HUS0000970942", "FAMISANAR", date(2026, 11, 19))
    _glosa(db, "HUS0000970465", "SANITAS EPS", date(2026, 11, 10), **_radicada())
    info = pv.como_estan(
        db, ["HUS0000999999", "970465", "HUS0000970942", "HUS970465", "", "  "], hoy=HOY
    )
    assert [(f.factura, f.situacion) for f in info["facturas"]] == [
        ("HUS0000999999", pv.NO_ESTA),
        ("HUS0000970465", pv.RADICADA),
        ("HUS0000970942", pv.CONTRA_EL_RELOJ),
    ]
    assert info["hoy"] == HOY


def test_con_una_radicada_y_otra_corriendo_la_factura_sigue_contra_el_reloj(db):
    """La respuesta inicial ya salió y llegó la ratificación: manda la que corre."""
    _glosa(db, "HUS0000970465", "SANITAS EPS", date(2026, 10, 10), **_radicada())
    _glosa(db, "HUS0000970465", "SANITAS EPS", date(2026, 11, 19), etapa="RATIFICADA")
    (ficha,) = _fichas(db, "HUS0000970465").values()
    assert ficha.situacion == pv.CONTRA_EL_RELOJ
    assert (len(ficha.corren), len(ficha.radicadas), ficha.cerradas) == (1, 1, [])


def test_no_filtra_por_gestor_y_dice_de_quien_es_cada_una(db):
    _glosa(db, "HUS0000970942", "FAMISANAR", date(2026, 11, 19))
    _glosa(db, "HUS0000970943", "FAMISANAR", date(2026, 11, 19), gestor_nombre="LUIS OTRO")
    fichas = _fichas(db, "HUS0000970942", "HUS0000970943")
    assert [f.corren[0].gestor for f in fichas.values()] == [GESTORA, "LUIS OTRO"]


def test_sin_facturas_no_consulta_nada(db):
    _glosa(db, "HUS0000970465", "SANITAS EPS", date(2026, 11, 10), **_radicada())
    hechas = []
    motor = db.get_bind()

    def contar(conn, cursor, statement, parameters, context, executemany):
        hechas.append(statement)

    event.listen(motor, "before_cursor_execute", contar)
    try:
        info = pv.como_estan(db, ["", "  "], hoy=HOY)
    finally:
        event.remove(motor, "before_cursor_execute", contar)
    assert info == {"hoy": HOY, "facturas": []}
    assert hechas == []


def test_muchas_facturas_se_buscan_por_tandas(db, monkeypatch):
    monkeypatch.setattr(pv, "FACTURAS_POR_CONSULTA", 2)
    monkeypatch.setattr(pv, "TANDA", 2)
    numeros = [f"HUS00009709{n:02d}" for n in range(7)]
    for numero in numeros:
        _glosa(db, numero, "FAMISANAR", date(2026, 11, 19))
    fichas = _fichas(db, *numeros)
    assert [f.situacion for f in fichas.values()] == [pv.CONTRA_EL_RELOJ] * 7
    assert [f.corren[0].factura for f in fichas.values()] == numeros


def _consultas_por_factura(db, cuantas: int) -> int:
    numeros = [f"HUS00006{cuantas:02d}{n:03d}" for n in range(cuantas)]
    for n, numero in enumerate(numeros):
        campos = _radicada() if n % 3 == 0 else {}
        _glosa(db, numero, "FAMISANAR", date(2026, 11, 19), **campos)
    hechas = []
    motor = db.get_bind()

    def contar(conn, cursor, statement, parameters, context, executemany):
        hechas.append(statement)

    event.listen(motor, "before_cursor_execute", contar)
    try:
        info = pv.como_estan(db, numeros, hoy=HOY)
    finally:
        event.remove(motor, "before_cursor_execute", contar)
    assert all(f.situacion != pv.NO_ESTA for f in info["facturas"])
    return len(hechas)


def test_la_consulta_por_factura_tampoco_hace_una_por_cada_una(db):
    assert _consultas_por_factura(db, 3) == _consultas_por_factura(db, 30)


def test_la_consulta_por_factura_no_trae_el_nombre_del_paciente(db):
    _glosa(db, "HUS0000970942", "FAMISANAR", date(2026, 11, 19))
    _glosa(db, "HUS0000970465", "SANITAS EPS", date(2026, 11, 10), **_radicada())
    _glosa(db, "HUS0000960001", "FAMISANAR", date(2026, 10, 1), estado="LEVANTADA")
    info = pv.como_estan(db, ["HUS0000970942", "HUS0000970465", "HUS0000960001"], hoy=HOY)
    assert "PACIENTE" not in repr(info) and "1098765432" not in repr(info)
