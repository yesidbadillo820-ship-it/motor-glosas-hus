"""F10 · el aging de las glosas por pagador (plan único, 02-12-2026).

El plan: «tramos 0-30, 31-60, 61-90 y +90 por pagador, con el valor y el promedio de días
hasta el pago. Cuando no hay fecha de pago se marca «sin fecha», no se estima.»

Lo que se cuida:
  · son las glosas de la línea base (el mismo día de llegada, las que cuentan);
  · cada borde de los tramos (30 y 31, 60 y 61, 90 y 91 días) cae donde debe;
  · las tres etapas, con la regla de «respondida» de la línea base;
  · la plata suma exacto por pagador, por tramo y en el CSV;
  · los días hasta el pago dicen «sin fecha» (PU-30.4): no se estima nada;
  · un pagador con un dato personal en el nombre sale con el rótulo de la línea base;
  · la base queda igual y no sale ningún dato personal.

Los nombres, las facturas y los valores son de juguete.
"""

from __future__ import annotations

import csv
import hashlib
import io
import sys
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import aging_por_pagador as app_  # noqa: E402

from app.database import Base  # noqa: E402
from app.models.db import GlosaRecord  # noqa: E402

CORTE = date(2026, 12, 2)
PERSONALES = ("PACIENTE DE PRUEBA", "HUS0000990801", "gestor@hus.test", "1098765432")


def _glosa(eps: str, llegada: date, estado: str, valor: int, **campos) -> GlosaRecord:
    datos = dict(
        eps=eps,
        paciente="PACIENTE DE PRUEBA",
        factura="HUS0000990801",
        auditor_email="gestor@hus.test",
        codigo_glosa="TA2901",
        valor_objetado=valor,
        estado=estado,
        creado_en=datetime(llegada.year, llegada.month, llegada.day, 15, tzinfo=timezone.utc),
        fecha_recepcion=datetime(llegada.year, llegada.month, llegada.day),
    )
    datos.update(campos)
    return GlosaRecord(**datos)


@pytest.fixture
def base(tmp_path) -> Path:
    ruta = tmp_path / "motor_de_prueba.db"
    motor = create_engine(f"sqlite:///{ruta.as_posix()}")
    Base.metadata.create_all(motor)
    s = sessionmaker(bind=motor)()
    s.add_all(
        [
            _glosa("NUEVA EPS", date(2026, 12, 2), "RADICADA", 1_000),  # 0 días, sin contestar
            _glosa("NUEVA EPS", date(2026, 11, 2), "RESPONDIDA", 2_000),  # 30 días
            _glosa(  # 31 días, radicada ante la entidad
                "NUEVA EPS",
                date(2026, 11, 1),
                "RADICADA",
                4_000,
                radicado_en=datetime(2026, 11, 20, tzinfo=timezone.utc),
            ),
            _glosa("FAMISANAR", date(2026, 10, 3), "LEVANTADA", 8_000),  # 60 días
            _glosa("FAMISANAR", date(2026, 10, 2), "RATIFICADA", 16_000),  # 61 días
            _glosa("FAMISANAR", date(2026, 9, 3), "ARCHIVADA", 32_000),  # 90 días
            _glosa("FAMISANAR", date(2026, 9, 2), "RADICADA", 64_000),  # 91 días
            _glosa("PACIENTE 1098765432", date(2026, 11, 20), "RADICADA", 128_000),
            # Fuera: las que no cuentan, las de antes del rango y las de después del corte.
            _glosa("NUEVA EPS", date(2026, 11, 2), "DUPLICADA_OCULTA", 999_999),
            _glosa("NUEVA EPS", date(2026, 11, 2), "ANULADA", 999_999),
            _glosa("NUEVA EPS", date(2025, 12, 1), "RADICADA", 999_999),
            _glosa("NUEVA EPS", date(2026, 12, 10), "RADICADA", 999_999),
        ]
    )
    s.commit()
    s.close()
    motor.dispose()
    return ruta


def _informe(ruta: Path) -> dict:
    motor = app_.lb.abrir_en_lectura(f"sqlite:///{ruta.as_posix()}")
    try:
        with Session(motor) as db:
            glosas = app_.leer(db, app_.lb.DESDE_POR_DEFECTO, CORTE)
    finally:
        motor.dispose()
    return app_.informe(glosas, CORTE)


def _pagador(info: dict, nombre: str):
    return next(p for p in info["pagadores"] if p.nombre == nombre)


# ── Los tramos y las etapas ───────────────────────────────────────────────


@pytest.mark.parametrize(
    "dias,tramo",
    [
        (0, "0-30"),
        (30, "0-30"),
        (31, "31-60"),
        (60, "31-60"),
        (61, "61-90"),
        (90, "61-90"),
        (91, "más de 90"),
        (400, "más de 90"),
    ],
)
def test_cada_borde_cae_en_su_tramo(dias, tramo):
    assert app_.tramo(dias) == tramo


def test_son_las_glosas_de_la_linea_base(base):
    info = _informe(base)
    assert info["total"].glosas == 8  # sin la oculta, la anulada, la de 2025 ni la futura
    assert info["total"].valor == Decimal("255000.00")


def test_la_plata_de_cada_pagador_por_tramo(base):
    info = _informe(base)
    nueva = _pagador(info, "NUEVA EPS")
    assert (nueva.por_tramo["0-30"].glosas, nueva.por_tramo["0-30"].valor) == (
        2,
        Decimal("3000.00"),
    )
    assert nueva.por_tramo["31-60"].valor == Decimal("4000.00")
    fami = _pagador(info, "FAMISANAR")
    assert fami.por_tramo["31-60"].valor == Decimal("8000.00")
    assert (fami.por_tramo["61-90"].glosas, fami.por_tramo["61-90"].valor) == (
        2,
        Decimal("48000.00"),
    )
    assert fami.por_tramo["más de 90"].valor == Decimal("64000.00")
    # El orden: el que más plata tiene primero.
    assert [p.nombre for p in info["pagadores"]][0] == app_.lb.SUSTITUTO_DEL_PAGADOR


def test_las_tres_etapas(base):
    pet = _informe(base)["por_etapa_tramo"]
    assert pet[(app_.SIN_CONTESTAR, "0-30")].valor == Decimal("129000.00")  # 1.000 + 128.000
    assert pet[(app_.SIN_CONTESTAR, "más de 90")].valor == Decimal("64000.00")
    assert pet[(app_.CONTESTADA, "0-30")].valor == Decimal("2000.00")  # RESPONDIDA
    assert pet[(app_.CONTESTADA, "31-60")].valor == Decimal("4000.00")  # con fecha de radicado
    assert pet[(app_.CON_DECISION, "31-60")].valor == Decimal("8000.00")  # LEVANTADA
    assert pet[(app_.CON_DECISION, "61-90")].valor == Decimal("48000.00")  # RATIFICADA y ARCHIVADA


def test_un_pagador_con_un_dato_personal_sale_con_el_rotulo(base):
    nombres = [p.nombre for p in _informe(base)["pagadores"]]
    assert app_.lb.SUSTITUTO_DEL_PAGADOR in nombres
    assert not any("1098765432" in n for n in nombres)


# ── Lo que sale ───────────────────────────────────────────────────────────


def test_el_csv_suma_exacto_y_dice_sin_fecha(base):
    info = _informe(base)
    filas = list(csv.reader(io.StringIO(app_.a_csv(info).decode("utf-8-sig")), delimiter=";"))
    total = next(f for f in filas if f[0] == "TOTAL")
    datos = [f for f in filas[1:] if f[0] != "TOTAL"]
    assert sum(Decimal(f[4]) for f in datos) == Decimal(total[4]) == Decimal("255000.00")
    assert {f[5] for f in datos} == {"sin fecha"}


def test_la_pantalla_dice_que_el_pago_no_se_estima(base):
    texto = app_.en_pantalla(_informe(base), app_.lb.DESDE_POR_DEFECTO, CORTE)
    assert "«sin fecha»" in texto and "PU-30.4" in texto and "P-296" in texto
    assert "días hasta el pago: sin fecha" in texto


def test_el_rango_despues_del_corte_no_se_acepta(base, capsys):
    codigo = app_.main(
        ["--corte", "2026-12-02", "--hasta", "2026-12-31"], url=f"sqlite:///{base.as_posix()}"
    )
    assert codigo == app_.lb.SALE_SIN_BASE
    assert "después del corte" in capsys.readouterr().out


def test_la_base_queda_igual_y_los_archivos_no_llevan_datos_personales(base, tmp_path):
    huella = hashlib.sha256(base.read_bytes()).hexdigest()
    salida = tmp_path / "salida"
    codigo = app_.main(
        ["--corte", "2026-12-02", "--guardar", "--salida", str(salida)],
        url=f"sqlite:///{base.as_posix()}",
    )
    assert codigo == app_.lb.SALE_BIEN
    assert hashlib.sha256(base.read_bytes()).hexdigest() == huella
    archivos = sorted(p.name for p in salida.iterdir())
    assert archivos == [
        "aging_por_pagador_corte_2026-12-02.csv",
        "aging_por_pagador_corte_2026-12-02.json",
    ]
    for archivo in salida.iterdir():
        texto = archivo.read_text(encoding="utf-8-sig")
        for dato in PERSONALES:
            assert dato not in texto, (archivo.name, dato)
