"""Los indicadores del encabezado cuentan el mes de Colombia, y usan el índice de fecha.

24-10-2026, inventario con evidencia. `analytics()` filtraba el mes con
extract(year/month) sobre creado_en: con la función sobre la columna, SQLite no
puede usar ix_historial_creado_en y recorre todas las glosas. Lo pide cada
pantalla abierta cada 30 s. Además el mes salía en hora universal: una glosa
creada a las 8 p. m. del último día del mes contaba para el mes siguiente.

11-11-2026 (prueba en vivo de «7 · Informes»). La cuenta pasó a ser la de la
pantalla Gestión (`informe_gestion.cifras_del_mes_de_todo_el_hospital`):
· el mes es «Este mes» de Gestión: del día 1 a hoy, por la fecha de llegada de
  la glosa y, si no la tiene, por cuándo se cargó;
· «recuperado» es lo que las entidades levantaron. Antes era lo glosado menos
  lo aceptado: una glosa sin contestar contaba como recuperada, y el encabezado
  decía «100 %» sin que se hubiera recuperado un peso;
· no entran las duplicadas ocultas ni las anuladas.
"""

from __future__ import annotations

from datetime import datetime

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.core import tz
from app.core.tz import TZ_BOGOTA
from app.database import Base
from app.models.db import GlosaRecord
from app.repositories.glosa_repository import GlosaRepository


@pytest.fixture
def base(tmp_path):
    eng = create_engine(f"sqlite:///{tmp_path / 'motor.db'}")
    Base.metadata.create_all(eng)
    s = sessionmaker(bind=eng)()
    try:
        yield eng, s
    finally:
        s.close()
        eng.dispose()


def _glosa(s, creado_utc: datetime, valor: float, **kw) -> None:
    s.add(
        GlosaRecord(
            eps="X",
            factura=f"HUS{int(valor)}",
            codigo_glosa="TA0201",
            valor_objetado=valor,
            creado_en=creado_utc,
            **kw,
        )
    )


def test_cuenta_el_mes_de_colombia(base, monkeypatch):
    eng, s = base
    # En hora universal, como las guarda el motor.
    _glosa(s, datetime(2026, 10, 1, 4, 59), 1)  # 30-09, 11:59 p. m. en Colombia
    _glosa(s, datetime(2026, 10, 1, 5, 0), 10)  # 01-10, 00:00 en Colombia
    _glosa(s, datetime(2026, 11, 1, 1, 0), 100)  # 31-10, 8:00 p. m. en Colombia
    _glosa(s, datetime(2026, 11, 1, 5, 0), 1000)  # 01-11, 00:00 en Colombia
    s.commit()
    # 11-11-2026: «hoy» es el último día del mes. El mes va del día 1 a hoy,
    # como «Este mes» de Gestión; con hoy el 24, la glosa del 31 todavía no
    # habría llegado.
    monkeypatch.setattr(tz, "ahora_bogota", lambda: datetime(2026, 10, 31, 23, 0, tzinfo=TZ_BOGOTA))
    r = GlosaRepository(s).analytics()
    assert r.glosas_mes == 2
    assert r.valor_objetado_mes == 110


def test_diciembre_pasa_al_año_siguiente(base, monkeypatch):
    _, s = base
    _glosa(s, datetime(2026, 12, 31, 23, 0), 7)  # 31-12, 6 p. m. en Colombia
    _glosa(s, datetime(2027, 1, 1, 6, 0), 70)  # 01-01-2027 en Colombia
    s.commit()
    # «Hoy» es el último día del año (ver la prueba de arriba).
    monkeypatch.setattr(tz, "ahora_bogota", lambda: datetime(2026, 12, 31, 23, 0, tzinfo=TZ_BOGOTA))
    assert GlosaRepository(s).analytics().valor_objetado_mes == 7


def test_usa_el_indice_de_fecha(base):
    eng, s = base
    planes = []

    @event.listens_for(eng, "before_cursor_execute")
    def plan(conn, cursor, sentencia, parametros, *a):
        if "count(historial.id)" in sentencia and sentencia.lstrip().upper().startswith("SELECT"):
            planes.append(
                conn.exec_driver_sql("EXPLAIN QUERY PLAN " + sentencia, parametros).fetchall()
            )

    GlosaRepository(s).analytics()
    assert planes, "no se vio la consulta del mes"
    texto = " ".join(str(fila) for fila in planes[0])
    # 11-11-2026: el mes va por la fecha de llegada (y, sin ella, por la de
    # carga). Lo que importa es lo mismo de antes: que no recorra la tabla.
    assert "SCAN historial" not in texto, texto
    assert "USING INDEX ix_historial_fecha_recepcion" in texto, texto


def test_la_grafica_de_tendencias_cuadra_con_la_tarjeta_del_mes(base, monkeypatch):
    """Revisión en contra del 24-10-2026 (arreglo 7). La tarjeta del mes ya
    contaba por el mes de Colombia y la gráfica de al lado seguía con el mes en
    hora universal: una glosa de las 10 p. m. del 31-10 caía en noviembre en la
    gráfica y en octubre en la tarjeta."""
    from datetime import timedelta, timezone

    _, s = base
    hoy = datetime.now(TZ_BOGOTA)
    primero = hoy.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    # Las 10 p. m. del último día del mes anterior en Colombia (03:00 UTC del 1).
    noche = (primero - timedelta(hours=2)).astimezone(timezone.utc).replace(tzinfo=None)
    _glosa(s, noche, 5)
    _glosa(s, primero.astimezone(timezone.utc).replace(tzinfo=None) + timedelta(hours=1), 50)
    s.commit()
    tarjeta = GlosaRepository(s).analytics()
    puntos = {p["mes"]: p for p in GlosaRepository(s).tendencias_mensuales()}
    este_mes = puntos[hoy.strftime("%Y-%m")]
    assert (este_mes["count"], este_mes["objetado"]) == (
        tarjeta.glosas_mes,
        tarjeta.valor_objetado_mes,
    )
    anterior = (primero - timedelta(days=1)).strftime("%Y-%m")
    assert puntos[anterior]["objetado"] == 5


# ── 11-11-2026: la cuenta es la de Gestión ───────────────────────────────


def test_recuperado_es_lo_que_la_entidad_levanto(base, monkeypatch):
    """Antes: recuperado = glosado − aceptado. Tres glosas por $ 600, una sola
    levantada por $ 100, y el encabezado decía «$ 550 recuperados, 91,7 %»."""
    _, s = base
    hoy = datetime(2026, 10, 20, 10, 0)
    _glosa(s, hoy, 100, estado="LEVANTADA", valor_recuperado=100)
    _glosa(s, hoy, 200, estado="ACEPTADA", valor_aceptado=50)
    _glosa(s, hoy, 300, estado="PENDIENTE")  # nadie la ha contestado
    s.commit()
    monkeypatch.setattr(tz, "ahora_bogota", lambda: datetime(2026, 10, 24, 11, 0, tzinfo=TZ_BOGOTA))
    r = GlosaRepository(s).analytics()
    assert (r.glosas_mes, r.valor_objetado_mes) == (3, 600)
    assert r.valor_recuperado_mes == 100
    assert r.valor_aceptado_mes == 50
    assert r.efectividad_pct == 66.7  # 100 de 150 ya decididos
    assert r.tasa_exito_pct == 66.7


def test_sin_nada_decidido_no_hay_porcentaje(base, monkeypatch):
    """El caso del PC el 11-11-2026: 967 glosas del mes, $ 1.302 millones
    objetados, nada recuperado ni aceptado. La pantalla decía «100 %»."""
    _, s = base
    _glosa(s, datetime(2026, 10, 20, 10, 0), 300, estado="RESPONDIDA")
    s.commit()
    monkeypatch.setattr(tz, "ahora_bogota", lambda: datetime(2026, 10, 24, 11, 0, tzinfo=TZ_BOGOTA))
    r = GlosaRepository(s).analytics()
    assert r.valor_recuperado_mes == 0
    assert r.efectividad_pct is None


def test_no_entran_la_duplicada_oculta_ni_la_anulada(base, monkeypatch):
    _, s = base
    hoy = datetime(2026, 10, 20, 10, 0)
    _glosa(s, hoy, 100)
    _glosa(s, hoy, 9000, estado="DUPLICADA_OCULTA")
    _glosa(s, hoy, 70, estado="ANULADA")
    s.commit()
    monkeypatch.setattr(tz, "ahora_bogota", lambda: datetime(2026, 10, 24, 11, 0, tzinfo=TZ_BOGOTA))
    r = GlosaRepository(s).analytics()
    assert (r.glosas_mes, r.valor_objetado_mes) == (1, 100)


def test_el_mes_es_el_de_la_llegada_de_la_glosa(base, monkeypatch):
    """Una glosa que llegó en septiembre y se cargó en octubre es de
    septiembre, como en Gestión. Antes contaba el día de la carga."""
    _, s = base
    _glosa(s, datetime(2026, 10, 5, 15, 0), 1, fecha_recepcion=datetime(2026, 9, 28))
    _glosa(s, datetime(2026, 11, 3, 15, 0), 10, fecha_recepcion=datetime(2026, 10, 30))
    _glosa(s, datetime(2026, 10, 6, 15, 0), 100)  # sin fecha de llegada: la de carga
    s.commit()
    monkeypatch.setattr(tz, "ahora_bogota", lambda: datetime(2026, 10, 31, 23, 0, tzinfo=TZ_BOGOTA))
    r = GlosaRepository(s).analytics()
    assert (r.glosas_mes, r.valor_objetado_mes) == (2, 110)
