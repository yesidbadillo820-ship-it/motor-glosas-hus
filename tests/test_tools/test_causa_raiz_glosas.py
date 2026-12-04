"""F4 · las tres causas que más plata cuestan, mes a mes, con su área (plan único).

El plan: «informe mensual con las tres causas que más plata cuestan y el área que debe
corregirlas. La suma de las filas tiene que dar exacto el total del CSV congelado.»

Lo que se cuida:
  · son las glosas de la línea base (el mismo rango, las que cuentan);
  · cada glosa se reparte por las causas de sus ítems cuando cuadran, y si no, va entera
    a su causa; la suma da exacto, al centavo;
  · cada mes: sus tres causas, «Las demás», y la suma igual al total del mes;
  · contra el CSV congelado: su rango, solo lo cargado hasta su corte, y cuadra o lo
    dice, y entonces no guarda nada;
  · las devoluciones: la causal DE frente a la hoja DEVOLUCIONES, como pide el plan;
  · el área sale de la tabla que confirmó Yesid (PU-34); una tabla sin confirmar se
    rotula «propuesta»;
  · la base se abre en solo lectura y no sale ningún dato personal.

Las facturas, los nombres y los valores son de juguete, salvo la prueba que lee el CSV
congelado de verdad (`data/linea_base/`), que solo trae cifras.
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

import causa_raiz_glosas as crg  # noqa: E402

from app.database import Base  # noqa: E402
from app.models.db import ConceptoGlosaRecord, GlosaRecord  # noqa: E402

DESDE, HASTA = "2026-01-01", "2026-11-30"
CORTE = "2026-12-02T08:21:36-05:00"  # 13:21:36 en UTC
PERSONALES = ("PACIENTE DE PRUEBA", "HUS0000990801", "gestor@hus.test", "1098765432")
CONGELADA = RAIZ / "data" / "linea_base" / "linea_base_glosas_2026-01-01_a_2026-12-02.csv"


def _glosa(mes: int, codigo, valor, **campos) -> GlosaRecord:
    datos = dict(
        eps="EPS DE PRUEBA",
        paciente="PACIENTE DE PRUEBA 1098765432",
        factura="HUS0000990801",
        auditor_email="gestor@hus.test",
        codigo_glosa=codigo,
        valor_objetado=valor,
        estado="RADICADA",
        creado_en=datetime(2026, mes, 2, 15, tzinfo=timezone.utc),
        fecha_recepcion=datetime(2026, mes, 2),
    )
    datos.update(campos)
    return GlosaRecord(**datos)


def _agregar(ruta: Path, glosa: GlosaRecord, items=()) -> None:
    """Una glosa más, con sus ítems (código, valor), en la base de la prueba."""
    motor = create_engine(f"sqlite:///{ruta.as_posix()}")
    with Session(motor) as s:
        s.add(glosa)
        s.flush()
        for codigo, valor in items:
            s.add(ConceptoGlosaRecord(glosa_id=glosa.id, codigo_glosa=codigo, valor_objetado=valor))
        s.commit()
    motor.dispose()


@pytest.fixture
def base(tmp_path) -> Path:
    ruta = tmp_path / "motor_de_prueba.db"
    motor = create_engine(f"sqlite:///{ruta.as_posix()}")
    Base.metadata.create_all(motor)
    s = sessionmaker(bind=motor)()
    s.add_all(
        [
            # Marzo: tres sueltas y una sin código.
            _glosa(3, "SO3601", 50_000),
            _glosa(3, "FA0101", 20_000),
            _glosa(3, "AU0101", 5_000),
            _glosa(3, None, 1_000),
            # Fuera: las que no cuentan y las de otro rango.
            _glosa(3, "TA0201", 999_999, estado="DUPLICADA_OCULTA"),
            _glosa(3, "TA0201", 999_999, estado="ANULADA"),
            _glosa(12, "TA0201", 999_999),
        ]
    )
    s.commit()
    s.close()
    motor.dispose()
    # Marzo: una glosa del libro con tres ítems (CO, CO, TA) que suman su valor.
    _agregar(
        ruta,
        _glosa(3, None, 100_000),
        [("CO0701", 60_000), ("CO0601", 30_000), ("TA08 01", 10_000)],
    )
    # Abril: una con ítems que no cuadran (va entera a su código).
    _agregar(ruta, _glosa(4, "CL0101", 80_000), [("CL0201", 10)])
    return ruta


def _leer(ruta: Path, corte=None):
    """(glosas, ítems) de la base de la prueba, abierta en solo lectura."""
    motor = crg.lb.abrir_en_lectura(f"sqlite:///{ruta.as_posix()}")
    try:
        with Session(motor) as db:
            return crg.leer(db, date.fromisoformat(DESDE), date.fromisoformat(HASTA), corte)
    finally:
        motor.dispose()


def _informe(ruta: Path, corte=None) -> dict:
    return crg.informe(*_leer(ruta, corte), crg.areas())


def _linea_base(tmp_path: Path, glosas: int, glosado: str) -> Path:
    ruta = tmp_path / "linea_base.csv"
    ruta.write_text(
        "seccion;clave;glosas;valor_objetado;valor_aceptado;valor_recuperado;cifra;unidad;detalle\r\n"
        f"corte;fecha de corte;;;;;;;{CORTE}\r\n"
        f"rango;desde;;;;;;;{DESDE}\r\n"
        f"rango;hasta;;;;;;;{HASTA}\r\n"
        f"total;total de registros;{glosas};{glosado};;;;;\r\n",
        encoding="utf-8-sig",
    )
    return ruta


def _main(base: Path, *args: str) -> int:
    return crg.main(list(args), url=f"sqlite:///{base.as_posix()}")


# ── Cómo se cuenta ───────────────────────────────────────────────────────


def test_son_las_glosas_de_la_linea_base(base):
    info = _informe(base)
    assert info["glosas"] == 6  # sin la oculta, la anulada ni la de diciembre
    assert info["total"] == Decimal("256000.00")


def test_la_glosa_del_libro_se_reparte_por_sus_items(base):
    marzo = [f for f in _informe(base)["filas"] if f.mes == "2026-03"]
    por_causa = {f.causa: f.valor for f in marzo}
    assert por_causa["CO0701"] == Decimal("60000.00")
    assert por_causa["SO3601"] == Decimal("50000.00")
    assert [f.causa for f in marzo if f.puesto] == ["CO0701", "SO3601", "CO0601"]


def test_las_demas_completan_el_mes_y_todo_suma_exacto(base):
    info = _informe(base)
    for mes, total in info["total_por_mes"].items():
        assert sum(f.valor for f in info["filas"] if f.mes == mes) == total
    assert sum(f.valor for f in info["filas"]) == info["total"]
    demas = next(f for f in info["filas"] if f.mes == "2026-03" and f.causa == crg.LAS_DEMAS)
    assert demas.valor == Decimal("36000.00")  # FA 20.000 + TA 10.000 + AU 5.000 + sin código 1.000


def test_los_items_que_no_cuadran_dejan_la_glosa_entera_en_su_causa(base):
    abril = [f for f in _informe(base)["filas"] if f.mes == "2026-04"]
    assert [(f.causa, f.valor) for f in abril] == [("CL0101", Decimal("80000.00"))]


def test_el_codigo_sale_limpio_y_sin_codigo_se_dice():
    assert crg.causa("TA08 01 TARIFAS DIFERENTES") == "TA0801"
    assert crg.causa(" co0701 ") == "CO0701"
    assert crg.causa("TA08") == "TA08"  # solo el concepto general: no se le inventa el resto
    assert crg.causa(None) == crg.SIN_CODIGO
    assert crg.causa("N/A") == crg.SIN_CODIGO  # lo que guarda el motor cuando no halla código
    assert crg.causa("HUS0000990801") == crg.SIN_CODIGO  # una factura no es una causa


def test_el_reparto_siempre_suma_la_glosa():
    partes = crg.repartir(
        Decimal("100.00"), "", [("CO0701", Decimal("33.33")), ("CO0601", Decimal("66.66"))]
    )
    assert sum(v for _c, v in partes) == Decimal("100.00")


# ── El área ──────────────────────────────────────────────────────────────


def test_el_area_sale_de_la_tabla_que_confirmo_yesid(base):
    """PU-34, 02-12-2026: «sí a las áreas». El informe ya no dice que es una propuesta."""
    info = _informe(base)
    co = next(f for f in info["filas"] if f.causa == "CO0701")
    assert co.area == "Contratación (plan de beneficios y contrato)"
    assert info["areas_confirmadas"] is True
    texto = crg.en_pantalla(info, date(2026, 1, 1), date(2026, 11, 30))
    assert "propuesta" not in texto


def test_una_tabla_sin_confirmar_se_rotula_propuesta(base):
    tabla = {**crg.areas(), "confirmada": False}
    info = crg.informe(*_leer(base), tabla)
    assert info["areas_confirmadas"] is False
    texto = crg.en_pantalla(info, date(2026, 1, 1), date(2026, 11, 30))
    assert "Las áreas de la tabla son una propuesta" in texto


def test_un_codigo_con_su_propia_area_manda_sobre_la_familia():
    tabla = {"por_familia": {"CO": "Contratación"}, "por_codigo": {"CO0701": "Farmacia"}}
    assert crg.area_de("CO0701", tabla) == "Farmacia"
    assert crg.area_de("CO0601", tabla) == "Contratación"


def test_cada_familia_del_motor_tiene_area():
    """Las familias que el motor reconoce en una glosa (y las de la línea base) tienen área."""
    tabla = crg.areas()
    for familia in ("FA", "TA", "SO", "AU", "CO", "CL", "SA", "DE"):
        assert tabla["por_familia"].get(familia), familia


def test_la_guia_dice_el_area_de_cada_familia():
    guia = (RAIZ / "docs" / "CAUSA_RAIZ_GLOSAS.md").read_text(encoding="utf-8")
    for familia, area in crg.areas()["por_familia"].items():
        assert f"| {familia} | {area} |" in guia, familia


# ── Las devoluciones (lo pide el plan) ───────────────────────────────────


def test_la_causal_de_frente_a_la_hoja_devoluciones(base):
    # Una del libro con un ítem DE, y una de la hoja DEVOLUCIONES con su propia causal DE.
    _agregar(base, _glosa(5, None, 7_000), [("DE4401", 7_000)])
    _agregar(base, _glosa(5, "DE1601", 2_000, es_devolucion="1"))
    info = _informe(base)
    assert info["devoluciones"] == {
        "causal_de": {"glosas": 2, "valor": Decimal("9000.00")},
        "hoja": {"glosas": 1, "valor": Decimal("2000.00")},
    }
    texto = crg.en_pantalla(info, date(2026, 1, 1), date(2026, 11, 30))
    assert "por la causal DE sale $7.000 más que por la hoja" in texto


def test_el_csv_suma_exacto_y_las_devoluciones_van_aparte(base):
    _agregar(base, _glosa(5, "DE1601", 2_000, es_devolucion="1"))
    filas = list(
        csv.reader(io.StringIO(crg.a_csv(_informe(base)).decode("utf-8-sig")), delimiter=";")
    )
    total = next(f for f in filas if f[0] == "TOTAL")
    meses = [f for f in filas[1:] if f[0] not in ("TOTAL", "aparte")]
    assert sum(Decimal(f[6]) for f in meses) == Decimal(total[6]) == Decimal("258000.00")
    assert [f[2] for f in filas if f[0] == "aparte"] == [
        "causal DE, repartida por los ítems",
        "hoja DEVOLUCIONES",
    ]


# ── Contra el CSV congelado ──────────────────────────────────────────────


def test_lee_el_csv_congelado_de_verdad():
    lb_real = crg.leer_linea_base(CONGELADA)
    assert (lb_real.glosas, lb_real.total) == (7600, Decimal("19681236105.59"))
    assert (lb_real.desde, lb_real.hasta) == (date(2026, 1, 1), date(2026, 12, 2))
    assert crg.corte_en_utc(lb_real.corte) == "2026-12-02 13:21:36"


def test_cuadra_con_la_linea_base(base, tmp_path, capsys):
    codigo = _main(base, "--linea-base", str(_linea_base(tmp_path, 6, "256000.00")))
    assert codigo == crg.lb.SALE_BIEN
    salida = capsys.readouterr().out
    assert "Cuadra con la línea base congelada" in salida
    assert "con lo cargado hasta el 02/12/2026 08:21" in salida


def test_lo_cargado_despues_del_corte_no_estaba_en_la_foto(base, tmp_path, capsys):
    # Llegó el 20-11 (dentro del rango), pero se cargó el 02-12 a las 3 p. m., después del corte.
    tarde = dict(
        creado_en=datetime(2026, 12, 2, 20, tzinfo=timezone.utc),
        fecha_recepcion=datetime(2026, 11, 20),
    )
    _agregar(base, _glosa(11, "TA0201", 777_777, **tarde))
    assert _informe(base)["glosas"] == 7  # sin corte, cuenta
    codigo = _main(base, "--linea-base", str(_linea_base(tmp_path, 6, "256000.00")))
    assert codigo == crg.lb.SALE_BIEN, capsys.readouterr().out


def test_si_no_cuadra_lo_dice_y_no_guarda(base, tmp_path, capsys):
    salida = tmp_path / "salida"
    codigo = _main(
        base,
        "--linea-base",
        str(_linea_base(tmp_path, 6, "300000.00")),
        "--guardar",
        "--salida",
        str(salida),
    )
    assert codigo == crg.lb.SALE_NO_CUADRA
    assert "NO CUADRA" in capsys.readouterr().out
    assert not salida.exists()


def test_una_linea_base_sin_su_corte_no_se_usa(base, tmp_path, capsys):
    mala = tmp_path / "mala.csv"
    mala.write_text(
        "seccion;clave;glosas;valor_objetado;detalle\r\ntotal;total de registros;6;256000.00;\r\n"
    )
    assert _main(base, "--linea-base", str(mala)) == crg.lb.SALE_SIN_BASE
    assert "no trae el renglón rango · desde" in capsys.readouterr().out


# ── Solo lee y no saca datos personales ──────────────────────────────────


def test_la_base_queda_igual_y_los_archivos_no_llevan_datos_personales(base, tmp_path):
    antes = hashlib.sha256(base.read_bytes()).hexdigest()
    salida = tmp_path / "salida"
    codigo = _main(base, "--desde", DESDE, "--hasta", HASTA, "--guardar", "--salida", str(salida))
    assert codigo == crg.lb.SALE_BIEN
    assert hashlib.sha256(base.read_bytes()).hexdigest() == antes
    archivos = sorted(p.name for p in salida.iterdir())
    assert archivos == [
        f"causa_raiz_glosas_{DESDE}_a_{HASTA}.csv",
        f"causa_raiz_glosas_{DESDE}_a_{HASTA}.json",
    ]
    for archivo in salida.iterdir():
        texto = archivo.read_text(encoding="utf-8-sig")
        for dato in PERSONALES:
            assert dato not in texto, (archivo.name, dato)
