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
from typing import Optional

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
    assert sum(Decimal(f[5]) for f in datos) == Decimal(total[5])  # el pendiente de pago
    assert {f[7] for f in datos} == {"sin fecha"}  # sin la relación de pagos


def test_la_pantalla_dice_que_el_pago_no_se_estima(base):
    texto = app_.en_pantalla(_informe(base), app_.lb.DESDE_POR_DEFECTO, CORTE)
    assert "«sin fecha»" in texto and "PU-30.4" in texto and "--pagos" in texto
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


# ── P-299: una entidad, un pagador ─────────────────────────────────────────


def test_los_nombres_que_solo_cambian_en_guiones_son_la_misma_entidad():
    assert app_.llave_del_pagador("ADRES-ACCIDENTES DE TRANSITO") == app_.llave_del_pagador(
        "ADRES ACCIDENTES  DE TRANSITO"
    )
    assert app_.llave_del_pagador("NUEVA EPS") != app_.llave_del_pagador("NUEVA EPS SA")


def test_el_nombre_cortado_toma_el_de_la_bandeja_y_el_completo_no_se_toca():
    largo = "DIRECCION DE SANIDAD EJERCITO - DISPENSARIO MEDICO BUCARAMANGA"
    assert app_.nombre_del_pagador("DISPENSARIO MEDICO", largo, None) == largo
    # Sin tercero, el nombre cortado se queda: no se adivina de quién es.
    assert app_.nombre_del_pagador("DISPENSARIO MEDICO", None, None) == "DISPENSARIO MEDICO"
    # Un nombre completo no se cambia por el del contrato: no se parte la entidad.
    assert (
        app_.nombre_del_pagador("FAMISANAR EPS", "FAMISANAR EPS SUBSIDIADO", None)
        == "FAMISANAR EPS"
    )
    assert app_.nombre_del_pagador("", "SALUD TOTAL EPS S.A.", None) == "SALUD TOTAL EPS S.A."


def test_el_informe_junta_la_misma_entidad_con_dos_nombres():
    dia = date(2026, 11, 20)
    glosas = [
        # El primero que aparece es el que menos se usa: sale el que más se usa.
        app_.Glosa("ADRES ACCIDENTES DE TRANSITO", dia, app_.SIN_CONTESTAR, Decimal("400.00")),
        app_.Glosa("ADRES-ACCIDENTES DE TRANSITO", dia, app_.SIN_CONTESTAR, Decimal("100.00")),
        app_.Glosa("ADRES-ACCIDENTES DE TRANSITO", dia, app_.SIN_CONTESTAR, Decimal("200.00")),
    ]
    info = app_.informe(glosas, CORTE)
    assert [(p.nombre, p.total.glosas, p.total.valor) for p in info["pagadores"]] == [
        ("ADRES-ACCIDENTES DE TRANSITO", 3, Decimal("700.00"))  # el nombre que más se usa
    ]


# ── P-296: el pendiente de pago y los días hasta el pago ──────────────────


def _con_factura(eps, llegada, estado, valor, factura, **campos):
    return _glosa(eps, llegada, estado, valor, factura=factura, **campos)


@pytest.fixture
def base_pagos(tmp_path) -> Path:
    ruta = tmp_path / "motor_pagos.db"
    motor = create_engine(f"sqlite:///{ruta.as_posix()}")
    Base.metadata.create_all(motor)
    s = sessionmaker(bind=motor)()
    s.add_all(
        [
            # Levantada el 20-10: el pago del 10-10 es de antes y no cuenta; el del 04-11 sí.
            _con_factura(
                "NUEVA EPS",
                date(2026, 10, 1),
                "LEVANTADA",
                10_000,
                "HUS0000990811",
                decision_eps="LEVANTADA",
                fecha_decision_eps=datetime(2026, 10, 20, 15, tzinfo=timezone.utc),
            ),
            # Levantada sin fecha de decisión: cuenta desde la llegada.
            _con_factura("NUEVA EPS", date(2026, 11, 1), "LEVANTADA", 20_000, "HUS0000990812"),
            # Contestada: la entidad no ha dicho que paga; un pago de la factura no es de ella.
            _con_factura("NUEVA EPS", date(2026, 11, 1), "RESPONDIDA", 40_000, "HUS0000990813"),
            # Levantada con su pago después del corte: todavía no está pagada.
            _con_factura("NUEVA EPS", date(2026, 11, 1), "LEVANTADA", 80_000, "HUS0000990814"),
            # Lo que el HUS aceptó no se cobra; las aceptadas, archivadas y resueltas, tampoco.
            _con_factura(
                "NUEVA EPS",
                date(2026, 11, 1),
                "PARCIALMENTE_ACEPTADA",
                1_000,
                "HUS0000990815",
                valor_aceptado=400,
            ),
            _con_factura(
                "NUEVA EPS", date(2026, 11, 1), "ACEPTADA", 2_000, "HUS0000990816", valor_aceptado=0
            ),
            _con_factura("NUEVA EPS", date(2026, 11, 1), "ARCHIVADA", 3_000, "HUS0000990817"),
            _con_factura("NUEVA EPS", date(2026, 11, 1), "RESUELTA", 5_000, "HUS0000990818"),
        ]
    )
    s.commit()
    s.close()
    motor.dispose()
    return ruta


SUITE = [
    "NIT",
    "IPS",
    "NUM FACTURA",
    "FECHA DE PAGO",
    "COMPROBANTE DE EGRESO",
    "VALOR PAGADO",
    "_ORIGEN_CORREO",
    "_ORIGEN_ADJUNTO",
    "_FECHA_ENVIO_CORREO",
    "_POSIBLE_DUPLICADO",
]


def _relacion(tmp_path: Path, filas: list, encabezados=SUITE, nombre="CONSOLIDADO_PAGOS.xlsx"):
    import openpyxl

    libro = openpyxl.Workbook()
    hoja = libro.active
    hoja.title = "CONSOLIDADO"
    hoja.append(encabezados)
    for fila in filas:
        hoja.append(fila)
    ruta = tmp_path / nombre
    libro.save(ruta)
    return ruta


def _pago(factura, fecha):
    return ["900006037", "IPS X", factura, fecha, "CE1", 1000, "a.msg", "a.xlsx", "", "-"]


@pytest.fixture
def relacion(tmp_path) -> Path:
    return _relacion(
        tmp_path,
        [
            _pago("HUS0000990811", datetime(2026, 10, 10)),  # antes de la decisión
            _pago("990811", datetime(2026, 11, 4)),  # el pago de la glosa: 34 días
            _pago("HUS 990812", datetime(2026, 11, 11)),  # 10 días
            _pago("HUS0000990813", datetime(2026, 11, 15)),  # de una que no está levantada
            _pago("HUS0000990814", datetime(2026, 12, 10)),  # después del corte
            _pago(None, datetime(2026, 11, 15)),  # sin factura
        ],
    )


def _informe_pagos(ruta_base: Path, ruta_pagos: Optional[Path]) -> dict:
    motor = app_.lb.abrir_en_lectura(f"sqlite:///{ruta_base.as_posix()}")
    try:
        with Session(motor) as db:
            glosas = app_.leer(db, app_.lb.DESDE_POR_DEFECTO, CORTE)
    finally:
        motor.dispose()
    pagos = app_.leer_pagos(ruta_pagos) if ruta_pagos else None
    return app_.informe(glosas, CORTE, pagos)


def test_el_pendiente_es_lo_objetado_menos_lo_aceptado_sin_las_cerradas(base_pagos):
    info = _informe_pagos(base_pagos, None)
    # 10.000 + 20.000 + 40.000 + 80.000 (sin pagos) + 600 (1.000 − 400); nada de las cerradas.
    assert info["total"].pendiente == Decimal("150600.00")
    assert info["total"].pagadas == 0


def test_los_dias_hasta_el_pago_salen_de_la_relacion_de_pagos(base_pagos, relacion):
    info = _informe_pagos(base_pagos, relacion)
    total = info["total"]
    assert total.pagadas == 2  # 34 y 10 días
    assert total.promedio_al_pago() == Decimal("22.0")
    # Las dos pagadas ya no están pendientes; la contestada sí, aunque su factura tenga pago.
    assert total.pendiente == Decimal("120600.00")
    assert info["levantadas_sin_pago"] == 1  # la del pago después del corte
    assert info["pagos"].columna_fecha == "FECHA DE PAGO"
    assert info["pagos"].sin_factura_o_fecha == 1


def test_sin_columna_de_fecha_de_pago_usa_la_fecha_del_correo(base_pagos, tmp_path):
    encabezados = [h for h in SUITE if h != "FECHA DE PAGO"]
    filas = [
        [
            "900006037",
            "IPS X",
            "HUS0000990812",
            "CE1",
            1000,
            "a.msg",
            "a.xlsx",
            "2026-11-21 09:30",
            "-",
        ]
    ]
    ruta = _relacion(tmp_path, filas, encabezados, "SIN_FECHA.xlsx")
    info = _informe_pagos(base_pagos, ruta)
    assert info["pagos"].columna_fecha == "_FECHA_ENVIO_CORREO"
    assert info["total"].pagadas == 1 and info["total"].promedio_al_pago() == Decimal("20.0")


def test_una_relacion_sin_factura_o_que_no_es_excel_se_dice_en_claro(base_pagos, tmp_path, capsys):
    sin_factura = _relacion(
        tmp_path, [["900006037", datetime(2026, 11, 4)]], ["NIT", "FECHA DE PAGO"]
    )
    url = f"sqlite:///{base_pagos.as_posix()}"
    assert app_.main(["--pagos", str(sin_factura)], url=url) == app_.lb.SALE_SIN_BASE
    assert "columna de factura" in capsys.readouterr().out
    falso = tmp_path / "no_es_excel.xlsx"
    falso.write_text("hola", encoding="utf-8")
    assert app_.main(["--pagos", str(falso)], url=url) == app_.lb.SALE_SIN_BASE
    assert "No se pudo abrir" in capsys.readouterr().out
    assert app_.main(["--pagos", str(tmp_path / "no_esta.xlsx")], url=url) == app_.lb.SALE_SIN_BASE


def test_con_la_relacion_la_pantalla_y_los_archivos_lo_dicen_sin_facturas(
    base_pagos, relacion, tmp_path, capsys
):
    salida = tmp_path / "salida"
    codigo = app_.main(
        ["--corte", "2026-12-02", "--pagos", str(relacion), "--guardar", "--salida", str(salida)],
        url=f"sqlite:///{base_pagos.as_posix()}",
    )
    assert codigo == app_.lb.SALE_BIEN
    texto = capsys.readouterr().out
    assert "columna «FECHA DE PAGO»" in texto and "CONSOLIDADO_PAGOS.xlsx" in texto
    assert "2 glosas levantadas con su pago, en promedio 22,0 días" in texto
    assert "pendiente de pago: $120.600" in texto
    filas = list(
        csv.reader(
            io.StringIO((salida / "aging_por_pagador_corte_2026-12-02.csv").read_text("utf-8-sig")),
            delimiter=";",
        )
    )
    total = next(f for f in filas if f[0] == "TOTAL")
    assert (total[5], total[6], total[7]) == ("120600.00", "2", "22.0")
    for archivo in salida.iterdir():
        contenido = archivo.read_text(encoding="utf-8-sig")
        assert "99081" not in contenido, archivo.name  # ninguna factura sale
