"""Vencimientos dice cuándo el plazo no se contó desde la recepción (P-95, 09-12-2026).

LA PREGUNTA (P-95, 20-10-2026). Una glosa que trae la fecha de radicación de la factura
pero no la de recepción (analizada con solo «F. Radicación»): ¿qué se hace? Hoy se cuenta
desde la radicación y puede salir CRÍTICA antes de tiempo, del lado prudente. Las otras
opciones eran no calcularle plazo (no avisaría nunca) o mostrarla aparte con «sin fecha
de recepción».

LO QUE SE DECIDIÓ. Yesid, 09-12-2026 (G-73): «R: de acuerdo con las 54. Hágalas con su
prueba y en PR en borrador». P-95 se queda así, con el rótulo «sin fecha de recepción».

LO QUE HACE. La cuenta no cambia: sigue saliendo de `dias_restantes_de`, con la
recepción y, sin ella, la radicación. Lo nuevo es un dato: cada glosa en riesgo dice de
qué fecha salió su plazo (`plazo_contado_desde`: «recepcion», «radicacion» o
«guardado»), y las dos pantallas del tablero (la de siempre y «Lo que vence» de la
página nueva) ponen el rótulo debajo de la fecha cuando no fue la recepción.

No es una red: no toca el texto de ningún escrito.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Optional

import pytest

from app.services.motor_vencimientos import Umbrales, evaluar
from app.services.vencimiento_dinamico import (
    CONTADO_CON_LO_GUARDADO,
    CONTADO_DESDE_LA_RADICACION,
    CONTADO_DESDE_LA_RECEPCION,
    dias_restantes_de,
    dias_restantes_hoy,
    desde_donde_se_conto,
)

RAIZ = Path(__file__).resolve().parents[2]
UMB = Umbrales(preventivo=1000, alta=5, critica=2)


@dataclass
class G:
    id: int = 1
    dias_restantes: Optional[int] = 3
    estado: str = "PENDIENTE"
    workflow_state: str = "RADICADA"
    auditor_email: str = ""
    valor_objetado: float = 100_000.0
    factura: str = "HUS0000000001"
    eps: str = "COOSALUD"
    codigo_glosa: str = "SO0101"
    fecha_recepcion: Optional[datetime] = None
    fecha_radicacion_factura: Optional[datetime] = None
    fecha_vencimiento: Optional[datetime] = None


# ── La regla ──────────────────────────────────────────────────────────────


class TestDesdeDondeSeConto:
    def test_con_recepcion_se_cuenta_desde_la_recepcion(self):
        g = G(fecha_recepcion=datetime(2026, 12, 1), fecha_radicacion_factura=datetime(2026, 9, 1))
        assert desde_donde_se_conto(g) == CONTADO_DESDE_LA_RECEPCION == "recepcion"

    def test_sin_recepcion_se_cuenta_desde_la_radicacion(self):
        g = G(fecha_radicacion_factura=datetime(2026, 11, 20))
        assert desde_donde_se_conto(g) == CONTADO_DESDE_LA_RADICACION == "radicacion"

    def test_sin_ninguna_de_las_dos_manda_lo_guardado(self):
        assert desde_donde_se_conto(G()) == CONTADO_CON_LO_GUARDADO == "guardado"

    def test_una_fecha_vacia_no_cuenta_como_fecha(self):
        g = G(fecha_recepcion="", fecha_radicacion_factura=datetime(2026, 11, 20))
        assert desde_donde_se_conto(g) == "radicacion"

    def test_la_cuenta_no_cambio_sigue_saliendo_de_la_radicacion(self):
        """Se queda así: sin recepción, los días salen de la radicación de la factura."""
        hoy = date(2026, 12, 9)
        g = G(fecha_radicacion_factura=datetime(2026, 11, 20))
        assert dias_restantes_de(g, hoy) == dias_restantes_hoy(datetime(2026, 11, 20), hoy)

    def test_mira_las_mismas_fechas_que_la_cuenta(self):
        """Si la cuenta cambia de fecha base, el rótulo tiene que cambiar con ella."""
        import inspect

        from app.services import vencimiento_dinamico as vd

        cuenta = inspect.getsource(vd.dias_restantes_de)
        rotulo = inspect.getsource(vd.desde_donde_se_conto)
        for campo in ("fecha_recepcion", "fecha_radicacion_factura"):
            assert campo in cuenta and campo in rotulo
        assert cuenta.index("fecha_recepcion") < cuenta.index("fecha_radicacion_factura")
        assert rotulo.index("fecha_recepcion") < rotulo.index("fecha_radicacion_factura")


# ── El tablero ────────────────────────────────────────────────────────────


class TestElTableroLoDice:
    def _fila(self, g) -> dict:
        r = evaluar([g], UMB).como_dict()
        assert len(r["glosas"]) == 1, r
        return r["glosas"][0]

    def test_la_recibida_dice_recepcion(self):
        g = G(fecha_recepcion=datetime(2026, 12, 4))
        assert self._fila(g)["plazo_contado_desde"] == "recepcion"

    def test_la_que_solo_trae_la_radicacion_dice_radicacion(self):
        g = G(fecha_radicacion_factura=datetime(2026, 11, 3))
        fila = self._fila(g)
        assert fila["plazo_contado_desde"] == "radicacion"
        # La fecha de la tabla es la de la misma cuenta, desde la radicación.
        assert fila["fecha_vencimiento"] is not None

    def test_la_que_no_trae_fechas_dice_guardado(self):
        fila = self._fila(G(dias_restantes=1))
        assert fila["plazo_contado_desde"] == "guardado"

    def test_el_dato_no_lleva_el_nombre_del_paciente(self):
        """El mismo diccionario alimenta los correos (Ley 1581/2012)."""
        g = G(fecha_radicacion_factura=datetime(2026, 11, 3))
        g.paciente = "Carlos Alberto Ruiz"
        assert "Carlos" not in json.dumps(self._fila(g), default=str)


def test_la_ruta_del_tablero_lo_devuelve(monkeypatch):
    """/alertas/vencimientos trae el dato en cada glosa."""
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from app.api.deps import get_usuario_actual
    from app.database import Base, get_db
    from app.main import app
    from app.models.db import GlosaRecord, UsuarioRecord

    monkeypatch.setenv("VENCIMIENTOS_DIAS_PREVENTIVO", "1000")
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    db.add(
        GlosaRecord(
            factura="HUS0000000002",
            eps="COOSALUD",
            estado="PENDIENTE",
            valor_objetado=50_000,
            fecha_radicacion_factura=datetime(2026, 11, 3),
        )
    )
    db.add(
        GlosaRecord(
            factura="HUS0000000003",
            eps="COOSALUD",
            estado="PENDIENTE",
            valor_objetado=60_000,
            fecha_recepcion=datetime(2026, 12, 4),
        )
    )
    db.commit()
    coordinadora = UsuarioRecord(
        id=1, email="ana@hus.com", nombre="Ana", rol="COORDINADOR", activo=1
    )
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_usuario_actual] = lambda: coordinadora
    try:
        with TestClient(app) as c:
            d = c.get("/alertas/vencimientos").json()
    finally:
        app.dependency_overrides.clear()
        db.close()
        engine.dispose()
    por_factura = {g["factura"]: g["plazo_contado_desde"] for g in d["glosas"]}
    assert por_factura == {"HUS0000000002": "radicacion", "HUS0000000003": "recepcion"}


# ── Las dos pantallas ─────────────────────────────────────────────────────

HTML = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
V2 = (RAIZ / "static" / "v2" / "v2-pantallas.js").read_text(encoding="utf-8")


def _funcion(fuente: str, nombre: str) -> str:
    """El texto de una función, con la sangría que tenga."""
    m = re.search(r"^([ \t]*)function " + re.escape(nombre) + r"\(", fuente, re.M)
    assert m, nombre
    cierre = "\n" + m.group(1) + "}\n"
    return fuente[m.start() : fuente.index(cierre, m.start()) + len(cierre)]


def _en_node(codigo: str, nombre: str, filas: list[dict]) -> list[str]:
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    guion = (
        codigo
        + f"var filas = {json.dumps(filas)};"
        + f"console.log(JSON.stringify(filas.map({nombre})));"
    )
    r = subprocess.run(["node", "-e", guion], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


FILAS = [
    {"plazo_contado_desde": "recepcion"},
    {"plazo_contado_desde": "radicacion"},
    {"plazo_contado_desde": "guardado"},
    {},  # un servidor viejo, sin el dato: nada
]


@pytest.mark.parametrize(
    "fuente,nombre",
    [(HTML, "vencRotuloDelPlazo"), (V2, "rotuloDelPlazo")],
    ids=["tablero de siempre", "lo que vence (v2)"],
)
def test_la_pantalla_pone_el_rotulo(fuente, nombre):
    dicho = _en_node(_funcion(fuente, nombre), nombre, FILAS)
    con_recepcion, desde_radicacion, guardado, sin_dato = dicho
    assert con_recepcion == "" and sin_dato == ""
    for rotulo in (desde_radicacion, guardado):
        assert ">sin fecha de recepción<" in rotulo
    assert "desde la radicación de la factura" in desde_radicacion
    assert "plazo guardado" in guardado


def test_el_rotulo_va_en_la_celda_de_la_fecha():
    tabla = _funcion(HTML, "vencPintarTabla")
    assert "escHtml(fv)+vencRotuloDelPlazo(g)" in tabla
    celda = _funcion(V2, "celdaVence")
    assert "V2.fechaDia(g.fecha_vencimiento) + rotuloDelPlazo(g)" in celda


def test_el_rotulo_tiene_su_estilo_en_las_dos_pantallas():
    assert ".venc-sin-recep{" in HTML
    css = (RAIZ / "static" / "v2" / "v2.css").read_text(encoding="utf-8")
    assert ".pl-sin-recep {" in css
