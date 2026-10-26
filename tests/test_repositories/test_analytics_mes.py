"""Los indicadores del encabezado cuentan el mes de Colombia, y usan el índice de fecha.

24-10-2026, inventario con evidencia. `analytics()` filtraba el mes con
extract(year/month) sobre creado_en: con la función sobre la columna, SQLite no
puede usar ix_historial_creado_en y recorre todas las glosas. Lo pide cada
pantalla abierta cada 30 s. Además el mes salía en hora universal: una glosa
creada a las 8 p. m. del último día del mes contaba para el mes siguiente.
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


def _glosa(s, creado_utc: datetime, valor: float) -> None:
    s.add(
        GlosaRecord(
            eps="X",
            factura=f"HUS{int(valor)}",
            codigo_glosa="TA0201",
            valor_objetado=valor,
            creado_en=creado_utc,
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
    monkeypatch.setattr(tz, "ahora_bogota", lambda: datetime(2026, 10, 24, 11, 0, tzinfo=TZ_BOGOTA))
    r = GlosaRepository(s).analytics()
    assert r.glosas_mes == 2
    assert r.valor_objetado_mes == 110


def test_diciembre_pasa_al_año_siguiente(base, monkeypatch):
    _, s = base
    _glosa(s, datetime(2026, 12, 31, 23, 0), 7)  # 31-12, 6 p. m. en Colombia
    _glosa(s, datetime(2027, 1, 1, 6, 0), 70)  # 01-01-2027 en Colombia
    s.commit()
    monkeypatch.setattr(tz, "ahora_bogota", lambda: datetime(2026, 12, 15, tzinfo=TZ_BOGOTA))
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
    assert "ix_historial_creado_en" in texto, texto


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
