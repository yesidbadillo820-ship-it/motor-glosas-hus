"""«Facturas sin enviar» de Pre-auditoría: las mismas cifras, sin cargar 190.000 filas.

24-10-2026, inventario con evidencia. Cada vez que se abría Pre-auditoría, y en
cada cambio de página, el motor traía todas las facturas de Radicación que no
han llegado a un oficio (unas 190.000 en el PC), calculaba el plazo de cada una
en Python y ordenaba, para mostrar 50. Medido con 193.025 filas en disco: 4,4 s
por pedido, con el hilo del motor ocupado.

Ahora el total, las vencidas y el valor vencido se cuentan en la base, y solo
se arma la página pedida. La prueba compara contra la versión de antes, copiada
acá tal cual, con fechas que caen en sábado, domingo, festivo, justo en 12 y en
13 días hábiles, en el futuro y sin fecha (unas 800 pendientes).
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models.db import FacturaPreauditoriaRecord, RadicacionCuentaRecord
from app.services import preauditoria_service as svc
from app.services.festivos_colombia import dias_habiles_entre


def _como_antes(db, hoy):
    """La versión del 23-09-2026, copiada tal cual (con el corte de la ruta)."""
    from app.services.plazo_envio_facturacion import dictamen_envio

    sin_llegar = (
        db.query(RadicacionCuentaRecord)
        .outerjoin(
            FacturaPreauditoriaRecord,
            FacturaPreauditoriaRecord.factura == RadicacionCuentaRecord.factura,
        )
        .filter(FacturaPreauditoriaRecord.id.is_(None))
        .all()
    )
    filas = []
    for r in sin_llegar:
        plazo = dictamen_envio(r.f_factura, hoy=hoy)
        filas.append(
            {
                "envio": r.envio,
                "factura": r.factura,
                "f_factura": r.f_factura.date().isoformat() if r.f_factura else None,
                "valor": r.valor or 0.0,
                "nit": r.nit,
                "entidad": r.entidad,
                "dias_habiles": plazo["dias_habiles"],
                "vencida": plazo["vencida"],
                "texto": plazo["texto"],
            }
        )
    filas.sort(key=lambda f: (f["dias_habiles"] is None, -(f["dias_habiles"] or 0)))
    vencidas = [f for f in filas if f["vencida"] is True]
    return {
        "filas": filas,
        "total": len(filas),
        "vencidas": len(vencidas),
        "valor_vencido": sum(f["valor"] or 0 for f in vencidas),
    }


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


# Un lunes después de un puente festivo (el 12-10-2026 es festivo).
HOY = date(2026, 10, 26)


def _fechas_de_borde() -> list[datetime | None]:
    fechas: list[datetime | None] = [None, None]
    for atras in range(0, 70):
        d = HOY - timedelta(days=atras)
        fechas.append(datetime(d.year, d.month, d.day))
        fechas.append(datetime(d.year, d.month, d.day, 17, 45))  # con hora
    # Las que quedan justo en 12 y en 13 días hábiles.
    for d in (HOY - timedelta(days=n) for n in range(40)):
        if dias_habiles_entre(d, HOY) in (12, 13):
            fechas.append(datetime(d.year, d.month, d.day, 8, 0))
    fechas += [datetime(2026, 11, 3), datetime(2027, 1, 2)]  # en el futuro
    fechas += [datetime(2023, 3, 1), datetime(2025, 12, 31, 23, 59)]
    return fechas


def _sembrar(s, repetir: int = 6) -> None:
    n = 0
    for vuelta in range(repetir):
        for f in _fechas_de_borde():
            n += 1
            s.add(
                RadicacionCuentaRecord(
                    factura=f"HUS{n:07d}",
                    envio=f"E{n % 17}",
                    f_factura=f,
                    valor=1000.5 * (n % 13) + vuelta,
                    nit="900",
                    entidad="EPS",
                )
            )
    # Las que ya llegaron a un oficio no son pendientes.
    for k in range(1, n, 9):
        s.add(FacturaPreauditoriaRecord(factura=f"HUS{k:07d}"))
    s.commit()


def test_las_cifras_son_las_mismas_de_antes(base):
    _, s = base
    _sembrar(s)
    antes = _como_antes(s, HOY)
    assert antes["total"] > 700 and 0 < antes["vencidas"] < antes["total"]

    ahora = svc.pendientes_de_facturacion_paginadas(s, hoy=HOY, pagina=1, por_pagina=50)
    assert ahora["total"] == antes["total"]
    assert ahora["vencidas"] == antes["vencidas"]
    assert ahora["valor_vencido"] == pytest.approx(antes["valor_vencido"], abs=0.01)


def test_todas_las_paginas_traen_lo_mismo_y_en_orden(base):
    _, s = base
    _sembrar(s, repetir=2)
    antes = _como_antes(s, HOY)
    juntas = []
    pagina = 1
    while True:
        d = svc.pendientes_de_facturacion_paginadas(s, hoy=HOY, pagina=pagina, por_pagina=37)
        if not d["items"]:
            break
        juntas += d["items"]
        pagina += 1
    # Cada factura con sus mismos datos.
    por_factura = {f["factura"]: f for f in antes["filas"]}
    assert len(juntas) == len(por_factura)
    for f in juntas:
        assert f == por_factura[f["factura"]]
    # La más atrasada primero; las que no traen fecha, al final.
    claves = [(f["dias_habiles"] is None, -(f["dias_habiles"] or 0)) for f in juntas]
    assert claves == sorted(claves)


def test_no_trae_todas_las_filas_para_armar_una_pagina(base):
    eng, s = base
    _sembrar(s, repetir=2)
    filas_leidas = []

    @event.listens_for(eng, "after_cursor_execute")
    def contar(conn, cursor, sentencia, *a):
        if "preaud_fuente_radicacion" in sentencia and sentencia.lstrip().upper().startswith(
            "SELECT"
        ):
            filas_leidas.append(sentencia)

    d = svc.pendientes_de_facturacion_paginadas(s, hoy=HOY, pagina=2, por_pagina=50)
    assert len(d["items"]) == 50
    assert any("LIMIT" in x.upper() for x in filas_leidas), filas_leidas


def test_sin_pendientes(base):
    _, s = base
    d = svc.pendientes_de_facturacion_paginadas(s, hoy=HOY, pagina=1, por_pagina=50)
    assert (d["items"], d["total"], d["vencidas"], d["valor_vencido"]) == ([], 0, 0, 0)
