"""La ficha de la Bandeja: «vence» sale de la misma cuenta que los días (02-12-2026).

La bitácora del 30-11 lo dejó anotado con la HUS0000577180: la ficha decía «vence
30/11/2026» junto a «2 días». La fecha era el VENCE del libro de Cartera; los días, la
cuenta del motor (PN-24: 15 días hábiles desde la recepción, sin festivos), que desde
el 10-11 da el 2-12 (el 16 de noviembre es festivo). Vencimientos ya mostraba la fecha
del motor desde el 10-11, con la de Cartera aparte (PN-23).

Lo que se cuida:
  · la fecha de la ficha es la del motor, y la de Cartera llega aparte, como dato;
  · sin fecha de recepción ni de radicación, queda la de Cartera (con esa se cuentan los
    días en ese caso);
  · Vencimientos sigue dando lo mismo que antes (la regla salió de ahí);
  · la pantalla muestra «Cartera: …» solo cuando dice otra fecha.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import GlosaRecord
from app.services import bandeja_glosas
from app.services.motor_vencimientos import GlosaEnRiesgo, Urgencia
from app.services.vencimiento_dinamico import vence_para_mostrar

RAIZ = Path(__file__).resolve().parents[2]
RECEPCION = datetime(2026, 11, 10, tzinfo=timezone.utc)
CARTERA = datetime(2026, 11, 30, tzinfo=timezone.utc)
COORDINADOR = SimpleNamespace(
    id=1, email="coord@prueba.local", nombre="COORD", rol="SUPER_ADMIN", equipo=None
)


def _glosa(**campos) -> SimpleNamespace:
    datos = dict(fecha_recepcion=None, fecha_radicacion_factura=None, fecha_vencimiento=None)
    datos.update(campos)
    return SimpleNamespace(**datos)


def test_la_fecha_es_la_del_motor_y_la_de_cartera_va_aparte():
    vence, cartera = vence_para_mostrar(
        _glosa(fecha_recepcion=RECEPCION, fecha_vencimiento=CARTERA)
    )
    assert vence == "2026-12-02"  # 15 días hábiles desde el 10-11, sin el festivo del 16
    assert cartera == "2026-11-30"


def test_sin_fechas_queda_la_de_cartera_y_sin_nada_no_se_inventa():
    vence, cartera = vence_para_mostrar(_glosa(fecha_vencimiento=CARTERA))
    assert vence.startswith("2026-11-30") and cartera == "2026-11-30"
    assert vence_para_mostrar(_glosa(fecha_recepcion=RECEPCION)) == ("2026-12-02", None)
    assert vence_para_mostrar(_glosa()) == (None, None)
    # Sin recepción, cuenta desde la radicación de la factura, como los días.
    assert (
        vence_para_mostrar(_glosa(fecha_radicacion_factura=date(2026, 11, 10)))[0] == "2026-12-02"
    )


def test_vencimientos_sigue_dando_lo_mismo():
    g = _glosa(
        id=7,
        factura="HUS0000990801",
        eps="ENTIDAD DE PRUEBA",
        codigo_glosa="CL0701",
        valor_objetado=1000,
        auditor_email="",
        gestor_nombre="",
        estado="RADICADA",
        fecha_recepcion=RECEPCION,
        fecha_vencimiento=CARTERA,
        dias_restantes=None,
    )
    fila = GlosaEnRiesgo(g, Urgencia.CRITICA, 2).como_dict()
    assert fila["fecha_vencimiento"] == "2026-12-02"
    assert fila["vence_cartera"] == "2026-11-30"


@pytest.fixture()
def db():
    motor = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=motor)
    ses = sessionmaker(bind=motor, autoflush=False, autocommit=False)()
    yield ses
    ses.close()


def test_la_ficha_de_la_bandeja_manda_las_dos_fechas(db):
    g = GlosaRecord(
        eps="ENTIDAD DE PRUEBA",
        factura="HUS0000990801",
        codigo_glosa="CL0701",
        valor_objetado=1000,
        estado="RADICADA",
        fecha_recepcion=RECEPCION,
        fecha_vencimiento=CARTERA,
    )
    db.add(g)
    db.commit()
    caso = bandeja_glosas.ficha(db, COORDINADOR, g.id)["caso"]
    assert caso["fecha_vencimiento"] == "2026-12-02"
    assert caso["vence_cartera"] == "2026-11-30"


# ── La pantalla ───────────────────────────────────────────────────────────

JS = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")
BASE = (RAIZ / "static" / "v2" / "v2-base.js").read_text(encoding="utf-8")


def _trozo(texto: str, inicio: str, fin: str) -> str:
    i = texto.index(inicio)
    return texto[i : texto.index(fin, i) + len(fin)]


def _vence(caso: dict) -> str:
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    guion = (
        "var window = {}; var V2 = {};"
        + _trozo(BASE, "V2.fechaDia = function", "\n  };")
        + _trozo(JS, "function venceDeLaFicha(", "\n  }")
        + f"console.log(JSON.stringify(venceDeLaFicha({json.dumps(caso)})));"
    )
    r = subprocess.run(["node", "-e", guion], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_la_pantalla_dice_cartera_solo_cuando_es_otra_fecha():
    distinta = _vence({"fecha_vencimiento": "2026-12-02", "vence_cartera": "2026-11-30"})
    assert "vence 02/12/2026" in distinta and "Cartera: 30/11/2026" in distinta
    igual = _vence({"fecha_vencimiento": "2026-12-02", "vence_cartera": "2026-12-02"})
    assert "vence 02/12/2026" in igual and "Cartera" not in igual
    assert _vence({"fecha_vencimiento": None, "vence_cartera": "2026-11-30"}) == ""
    assert "venceDeLaFicha(c)" in JS
