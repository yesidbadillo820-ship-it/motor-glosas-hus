"""F8 · el mapa de uso de las rutas del motor (plan único, 02-12-2026).

El plan: «las rutas ordenadas por uso real: cuántas veces se llamó en 30 días y cuáles
nunca. Nada se borra en este frente: se marca «se queda» o «se apaga».»

Lo que se cuida:
  · la ventana: el día 30 hacia atrás entra, el 31 no, y lo de después del corte tampoco;
  · los tres estados: «se usa», «nunca en la ventana» y «ya no está en el motor»;
  · una ruta registrada dos veces se dice (solo atiende la primera);
  · si el motor lleva menos días contando que la ventana, se avisa qué quiere decir «nunca»;
  · el CSV trae todas las rutas, la columna «decision» vacía y el total exacto;
  · la base queda igual, y sin la tabla del uso se dice en claro;
  · las rutas salen del motor de verdad.
"""

from __future__ import annotations

import csv
import hashlib
import io
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import mapa_de_uso as mapa_  # noqa: E402

from app.models.db import UsoRutaRecord  # noqa: E402

CORTE = date(2026, 12, 31)
DESDE = CORTE - timedelta(days=29)  # 30 días con el corte

RUTAS = [
    mapa_.Ruta("GET", "/glosas/{glosa_id}", "app.api.routers.glosas"),
    mapa_.Ruta("GET", "/nadie/la/llama", "app.api.routers.viejo"),
    mapa_.Ruta("POST", "/nadie/la/llama", "app.api.routers.viejo"),
    mapa_.Ruta("GET", "/dos/veces", "app.api.routers.primero"),
    mapa_.Ruta("GET", "/dos/veces", "app.api.routers.segundo"),
]


def _base(tmp_path: Path, filas: list[tuple[date, str, str, int]]) -> Path:
    tmp_path.mkdir(parents=True, exist_ok=True)
    ruta = tmp_path / "motor_de_prueba.db"
    motor = create_engine(f"sqlite:///{ruta.as_posix()}")
    UsoRutaRecord.__table__.create(motor)
    with motor.begin() as c:
        for dia, metodo, plantilla, veces in filas:
            c.execute(
                text("INSERT INTO uso_rutas (fecha, metodo, ruta, veces) VALUES (:f, :m, :r, :v)"),
                {"f": dia.isoformat(), "m": metodo, "r": plantilla, "v": veces},
            )
    motor.dispose()
    return ruta


@pytest.fixture
def base(tmp_path) -> Path:
    return _base(
        tmp_path,
        [
            (CORTE, "GET", "/glosas/{glosa_id}", 5),
            (DESDE, "GET", "/glosas/{glosa_id}", 2),  # el día 30 entra
            (DESDE - timedelta(days=1), "GET", "/glosas/{glosa_id}", 100),  # el 31 no
            (CORTE + timedelta(days=1), "GET", "/glosas/{glosa_id}", 1000),  # después del corte
            (CORTE - timedelta(days=3), "POST", "/ruta/que/ya/no/esta", 4),
            (CORTE - timedelta(days=2), "GET", "/dos/veces", 1),
        ],
    )


def _leer(ruta: Path, desde: date = DESDE, hasta: date = CORTE) -> mapa_.Medicion:
    motor = mapa_.lb.abrir_en_lectura(f"sqlite:///{ruta.as_posix()}")
    try:
        with Session(motor) as db:
            return mapa_.leer(db, desde, hasta)
    finally:
        motor.dispose()


# ── La ventana y los estados ──────────────────────────────────────────────


def test_la_ventana_cuenta_el_dia_30_y_no_el_31_ni_lo_de_despues(base):
    m = _leer(base)
    assert m.uso[("GET", "/glosas/{glosa_id}")] == mapa_.Uso(7, CORTE)
    assert m.dias_con_datos == 4  # el corte, el día 30, y los de las otras dos rutas
    assert m.midiendo_desde == DESDE - timedelta(days=1)


def test_cada_ruta_con_su_estado_y_la_repetida_dicha(base):
    renglones = mapa_.mapa(RUTAS, _leer(base))
    por_ruta = {(x.metodo, x.ruta): x for x in renglones}

    assert [(x.metodo, x.ruta, x.veces) for x in renglones[:3]] == [
        ("GET", "/glosas/{glosa_id}", 7),
        ("POST", "/ruta/que/ya/no/esta", 4),
        ("GET", "/dos/veces", 1),
    ]
    assert por_ruta[("GET", "/glosas/{glosa_id}")].estado == mapa_.SE_USA
    assert por_ruta[("POST", "/ruta/que/ya/no/esta")].estado == mapa_.YA_NO_ESTA
    assert por_ruta[("GET", "/nadie/la/llama")].estado == mapa_.NUNCA
    assert por_ruta[("POST", "/nadie/la/llama")].estado == mapa_.NUNCA
    assert por_ruta[("GET", "/nadie/la/llama")].ultimo_dia is None

    repetida = por_ruta[("GET", "/dos/veces")]
    assert repetida.estado == mapa_.SE_USA
    assert repetida.archivo == "app.api.routers.primero"
    assert repetida.nota == "registrada 2 veces: atiende la de app.api.routers.primero"
    # Cada ruta del motor sale una sola vez, más la que ya no está.
    assert len(renglones) == 5


def test_el_aviso_dice_que_quiere_decir_nunca(tmp_path, base):
    # La tabla tiene datos de antes de la ventana: no hay aviso.
    assert mapa_.aviso_de_dias(_leer(base)) == ""

    # El motor empezó a contar hace 5 días.
    nueva = _base(tmp_path / "nueva", [(CORTE - timedelta(days=4), "GET", "/glosas/{glosa_id}", 1)])
    aviso = mapa_.aviso_de_dias(_leer(nueva))
    assert "lleva 5 de los 30 días" in aviso
    assert "«no en 5 días»" in aviso

    vacia = _base(tmp_path / "vacia", [])
    assert "todavía no ha guardado ningún conteo" in mapa_.aviso_de_dias(_leer(vacia))

    despues = _base(tmp_path / "despues", [(CORTE + timedelta(days=2), "GET", "/b", 1)])
    assert "después del último día" in mapa_.aviso_de_dias(_leer(despues))


# ── Lo que sale ───────────────────────────────────────────────────────────


def test_el_csv_trae_todas_las_rutas_la_decision_vacia_y_el_total(base):
    datos = mapa_.a_csv(mapa_.mapa(RUTAS, _leer(base)))
    assert datos.startswith("﻿".encode("utf-8"))
    filas = list(csv.reader(io.StringIO(datos.decode("utf-8-sig")), delimiter=";"))
    assert filas[0] == [
        "metodo",
        "ruta",
        "archivo",
        "veces",
        "ultimo_dia",
        "estado",
        "nota",
        "decision",
    ]
    cuerpo, total = filas[1:-1], filas[-1]
    assert len(cuerpo) == 5
    assert all(f[7] == "" for f in cuerpo)
    assert total[0] == "TOTAL" and int(total[3]) == sum(int(f[3]) for f in cuerpo) == 12
    assert ["GET", "/glosas/{glosa_id}", "app.api.routers.glosas", "7", "2026-12-31"] == cuerpo[0][
        :5
    ]


def test_en_pantalla_las_cuentas_y_lo_que_ya_no_esta(base):
    texto = mapa_.en_pantalla(mapa_.mapa(RUTAS, _leer(base)), _leer(base))
    assert "Rutas del motor: 4 · se usan: 2 · nunca en la ventana: 2" in texto
    assert "ya no están en el motor: 1" in texto
    assert "Llamadas en la ventana: 12" in texto
    assert "POST    /ruta/que/ya/no/esta (4 veces)" in texto
    assert "app.api.routers.viejo" in texto  # el archivo con rutas sin uso
    assert "registrada 2 veces" in texto
    assert "OJO" not in texto


def test_main_guarda_el_csv_y_no_toca_la_base(base, tmp_path, capsys):
    antes = hashlib.sha256(base.read_bytes()).hexdigest()
    salida = tmp_path / "salida"
    codigo = mapa_.main(
        ["--corte", CORTE.isoformat(), "--guardar", "--salida", str(salida)],
        url=f"sqlite:///{base.as_posix()}",
        rutas=RUTAS,
    )
    assert codigo == mapa_.lb.SALE_BIEN
    assert (salida / "mapa_de_uso_2026-12-02_a_2026-12-31.csv").is_file()
    assert hashlib.sha256(base.read_bytes()).hexdigest() == antes
    assert "solo lectura" in capsys.readouterr().out


def test_sin_la_tabla_del_uso_lo_dice_en_claro(tmp_path, capsys):
    ruta = tmp_path / "sin_tabla.db"
    motor = create_engine(f"sqlite:///{ruta.as_posix()}")
    with motor.begin() as c:
        c.execute(text("CREATE TABLE otra (id INTEGER)"))
    motor.dispose()
    codigo = mapa_.main(
        ["--corte", CORTE.isoformat()], url=f"sqlite:///{ruta.as_posix()}", rutas=[]
    )
    assert codigo == mapa_.SALE_SIN_MEDICION
    assert "todavía no tiene la tabla del uso de las rutas" in capsys.readouterr().out


def test_sin_base_y_con_dias_imposibles_sale_con_su_codigo(tmp_path, capsys):
    url = f"sqlite:///{(tmp_path / 'no_existe.db').as_posix()}"
    assert mapa_.main([], url=url, rutas=[]) == mapa_.lb.SALE_SIN_BASE
    assert mapa_.main(["--dias", "0"], url=url, rutas=[]) == mapa_.lb.SALE_SIN_BASE
    assert "--dias tiene que ser 1 o más" in capsys.readouterr().out


# ── Las rutas del motor de verdad ─────────────────────────────────────────


def test_las_rutas_salen_del_motor_de_verdad():
    rutas = mapa_.rutas_del_motor()
    assert len(rutas) > 300
    assert mapa_.Ruta("POST", "/uso/pantalla", "app.api.routers.uso_pantallas") in rutas
    assert not any(r.metodo in ("HEAD", "OPTIONS") for r in rutas)
    assert not any(r.ruta.startswith("/static") for r in rutas)
