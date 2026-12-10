"""P-262 (09-12-2026): las facturas de PENDIENTES en Horus, cruzadas con el motor.

Yesid, al contestar el informe de decisiones pendientes (G-73): «P-262: a). Liste las 117
con el robot (solo lee) y crúcelas con el motor.»

Lo que se cuida:
  · cada factura de Horus cae en uno de los cinco casos: no está en el motor, falta
    analizar, tiene un escrito NO LISTO, está lista para radicar, o el motor la dio por
    radicada y Horus la sigue mostrando;
  · HUS511575 (Horus) y HUS0000511575 (motor) son la misma factura;
  · las copias ocultas de la caja de conceptos no cuentan;
  · se avisa la factura que el motor tiene con otra entidad;
  · el Excel trae el resumen, el cruce y las que no están;
  · la base del motor queda igual: se abre en solo lectura;
  · un CSV que no es el del robot, o vacío, se dice en claro.

Los nombres, las facturas y los valores son de juguete.
"""

from __future__ import annotations

import csv
import hashlib
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest
from openpyxl import load_workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import cruzar_pendientes_horus as cph  # noqa: E402

from app.database import Base  # noqa: E402
from app.models.db import GlosaRecord  # noqa: E402

FOMAG = "FOMAG - FONDO NACIONAL DE PRESTACIONES SOCIALES DEL MAGISTERIO"


def _glosa(factura: str, **campos) -> GlosaRecord:
    datos = dict(
        eps=FOMAG,
        paciente="PACIENTE DE PRUEBA",
        factura=factura,
        codigo_glosa="TA0201",
        valor_objetado=117300,
        estado="RADICADA",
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
            # Lista para radicar en Horus.
            _glosa("HUS0000511575", veredicto_radicar="LISTO"),
            # Un escrito NO LISTO.
            _glosa("HUS0000511576", veredicto_radicar="NO_LISTO", valor_objetado=89900),
            # Ya se marcó radicada en el motor («Marcar radicada» o el robot).
            _glosa(
                "HUS0000511577",
                veredicto_radicar="LISTO",
                workflow_state="RADICADA_EN_EPS",
                radicado_en=datetime(2026, 11, 27, 15, tzinfo=timezone.utc),
            ),
            # Dos glosas: una sin analizar manda sobre la NO LISTO.
            _glosa("HUS0000511578", codigo_glosa="TA0201", veredicto_radicar="NO_LISTO"),
            _glosa("HUS0000511578", codigo_glosa="SO3401", valor_objetado=50000),
            # Solo una copia oculta de la caja de conceptos: no cuenta.
            _glosa("HUS0000511579", estado="DUPLICADA_OCULTA", veredicto_radicar="LISTO"),
            # Cargada con otra entidad.
            _glosa("HUS0000511580", eps="SALUD TOTAL EPS", veredicto_radicar="LISTO"),
        ]
    )
    s.commit()
    s.close()
    motor.dispose()
    return ruta


def _csv(ruta: Path, facturas: list[tuple[str, str]]) -> Path:
    with ruta.open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=cph.COLUMNAS_DEL_ROBOT)
        w.writeheader()
        for n, (factura, valor) in enumerate(facturas, start=1):
            w.writerow(
                {
                    "nit": "800000000",
                    "fecha_radicacion": "2026-06-10",
                    "radicado": f"R-{n}",
                    "quien_radica": "PRUEBA",
                    "factura": factura,
                    "valor": valor,
                    "estado": "PENDIENTE",
                    "fecha_ratificacion": "",
                    "semaforo": "ROJO",
                }
            )
    return ruta


@pytest.fixture
def pendientes(tmp_path) -> Path:
    return _csv(
        tmp_path / "PENDIENTES_HORUS.csv",
        [
            ("HUS511575", "$ 117.300"),
            ("HUS511576", "$ 117.300"),  # el motor dice $ 89.900: no cuadra
            ("HUS511577", "$ 117.300"),
            ("HUS511578", "$ 167.300"),
            ("HUS511579", "$ 117.300"),
            ("HUS511580", "$ 117.300"),
            ("HUS511581", "$ 89.900"),  # no está en el motor
        ],
    )


def _cruzar(base: Path, pendientes: Path) -> dict[str, cph.Cruce]:
    motor = cph.lb.abrir_en_lectura(f"sqlite:///{base.as_posix()}")
    from sqlalchemy.orm import Session

    try:
        with Session(motor) as db:
            cruces = cph.cruzar(cph.leer_csv(pendientes), cph.glosas_del_motor(db))
    finally:
        motor.dispose()
    return {c.horus["factura"]: c for c in cruces}


def test_cada_factura_cae_en_su_caso(base, pendientes):
    c = _cruzar(base, pendientes)
    assert {f: x.caso for f, x in c.items()} == {
        "HUS511575": cph.LISTA,
        "HUS511576": cph.NO_LISTO,
        "HUS511577": cph.RADICADA,
        "HUS511578": cph.SIN_ANALIZAR,
        "HUS511579": cph.NO_ESTA,
        "HUS511580": cph.LISTA,
        "HUS511581": cph.NO_ESTA,
    }


def test_el_estado_radicada_es_el_de_toda_glosa_que_llega():
    """«RADICADA» es el estado con que nace toda glosa (`radicacion_eps`): no quiere decir
    que la respuesta se radicó. Eso lo dice `RADICADA_EN_EPS` o la fecha de radicado."""
    nueva = cph.GlosaDelMotor(1, "HUS1", FOMAG, "TA0201", 1.0, "RADICADA", None, None)
    assert not nueva.radicada
    del_robot = cph.GlosaDelMotor(
        2, "HUS2", FOMAG, "TA0201", 1.0, "", "LISTO", None, "RADICADA_EN_EPS"
    )
    assert del_robot.radicada


def test_lo_que_sigue_en_claro(base, pendientes):
    c = _cruzar(base, pendientes)
    assert c["HUS511575"].que_sigue() == "Radicar en Horus («🤖 Radicar en Horus»)."
    assert c["HUS511578"].que_sigue() == "Analizar en el motor 1 glosa(s) de esta factura."
    assert (
        c["HUS511577"]
        .que_sigue()
        .startswith("El motor la dio por radicada (el 2026-11-27), pero Horus la sigue mostrando")
    )
    assert c["HUS511581"].que_sigue().startswith("Cargar la glosa al motor")


def test_el_valor_y_la_entidad(base, pendientes):
    c = _cruzar(base, pendientes)
    assert c["HUS511575"].valor_horus == 117300 and c["HUS511575"].valor_motor == 117300
    assert c["HUS511576"].valor_motor == 89900
    assert c["HUS511578"].valor_motor == 167300  # las dos glosas de la factura
    assert c["HUS511580"].otra_entidad and not c["HUS511575"].otra_entidad
    assert not c["HUS511581"].otra_entidad


def test_el_programa_deja_el_excel_y_la_base_queda_igual(base, pendientes, capsys):
    huella = hashlib.sha256(base.read_bytes()).hexdigest()
    codigo = cph.main([str(pendientes)], url=f"sqlite:///{base.as_posix()}")
    assert codigo == cph.SALE_BIEN
    assert hashlib.sha256(base.read_bytes()).hexdigest() == huella
    salida = capsys.readouterr().out
    assert "Facturas en el CSV: 7. En el motor: 5. No están: 2." in salida
    assert "1 factura(s) están en el motor con una entidad que no dice FOMAG" in salida
    assert "PACIENTE DE PRUEBA" not in salida

    excel = next(pendientes.parent.glob("CRUCE_PENDIENTES_HORUS_*.xlsx"))
    libro = load_workbook(excel)
    assert libro.sheetnames == ["RESUMEN", "CRUCE", "NO ESTAN EN EL MOTOR"]
    resumen = {f[0]: f[1] for f in libro["RESUMEN"].iter_rows(min_row=6, values_only=True)}
    assert resumen == {
        cph.NO_ESTA: 2,
        cph.SIN_ANALIZAR: 1,
        cph.NO_LISTO: 1,
        cph.LISTA: 2,
        cph.RADICADA: 1,
        "Total": 7,
    }
    cruce = list(libro["CRUCE"].iter_rows(values_only=True))
    assert len(cruce) == 1 + 7
    encabezado = cruce[0]
    fila = dict(zip(encabezado, cruce[2]))  # HUS511576
    assert fila["¿Cuadra el valor?"] == "No"
    assert "NO LISTO" in fila["Las glosas del motor (n.º · código · estado · escrito · radicada)"]
    assert [f[0] for f in libro["NO ESTAN EN EL MOTOR"].iter_rows(min_row=2, values_only=True)] == [
        "HUS511579",
        "HUS511581",
    ]
    for hoja in libro.worksheets:
        for fila in hoja.iter_rows(values_only=True):
            assert "PACIENTE DE PRUEBA" not in " ".join(str(v) for v in fila if v is not None)


def test_un_csv_que_no_es_el_del_robot(base, tmp_path, capsys):
    otro = tmp_path / "otro.csv"
    otro.write_text("numero;valor\n1;2\n", encoding="utf-8")
    assert cph.main([str(otro)], url=f"sqlite:///{base.as_posix()}") == cph.SALE_SIN_BASE
    assert "no trae la columna «factura»" in capsys.readouterr().out


def test_un_csv_sin_facturas(base, tmp_path, capsys):
    vacio = _csv(tmp_path / "vacio.csv", [])
    assert cph.main([str(vacio)], url=f"sqlite:///{base.as_posix()}") == cph.SALE_SIN_FACTURAS
    assert "no trae ninguna factura" in capsys.readouterr().out


def test_sin_la_base_lo_dice(pendientes, tmp_path, capsys):
    url = f"sqlite:///{(tmp_path / 'no_existe.db').as_posix()}"
    assert cph.main([str(pendientes)], url=url) == cph.SALE_SIN_BASE
    assert "No está la base del motor" in capsys.readouterr().out
    assert not (tmp_path / "no_existe.db").exists()


@pytest.mark.parametrize(
    "factura, digitos",
    [("HUS0000511575", "511575"), ("HUS511575", "511575"), ("511575", "511575"), ("", "")],
)
def test_la_misma_factura_con_o_sin_ceros(factura, digitos):
    assert cph.digitos(factura) == digitos


def test_el_cmd_conserva_los_finales_de_windows_y_dice_los_permisos():
    cmd = (RAIZ / "tools" / "CRUZAR_PENDIENTES_HORUS.cmd").read_bytes()
    assert b"\r\n" in cmd and b"\n" not in cmd.replace(b"\r\n", b"")
    assert b"PERMISOS: sesion normal" in cmd
    assert b"tools\\cruzar_pendientes_horus.py %*" in cmd
