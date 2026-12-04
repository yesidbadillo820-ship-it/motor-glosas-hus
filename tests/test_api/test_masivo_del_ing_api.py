"""Las rutas del MASIVO para el Ing. Nelson (01-12-2026).

POST /entrada-unica/procesos/{id}/masivo-del-ing  y  POST /entrada-unica/masivo-del-ing.
El proceso corre en el mismo hilo, sobre una base en memoria, como en
`test_entrada_unica_avance_y_control_api.py`. Lo que va y lo que no se prueba en
`tests/test_services/test_masivo_del_ing.py`; aquí, lo que la pantalla necesita.
"""

from __future__ import annotations

import io
import zipfile

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import AuditLogRecord, UsuarioRecord
from app.services import masivo_del_ing, procesos_entrada
from tests.test_services.test_masivo_del_ing import (
    COLUMNAS,
    VENCE,
    _concepto,
    _fila,
    _glosa,
    _libro,
    _listo,
)
from tests.test_services.test_entrada_unica import _fila_inicial

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@pytest.fixture
def base(monkeypatch, tmp_path):
    monkeypatch.setenv("ENTRADA_UNICA_DIR", str(tmp_path / "entrada"))
    monkeypatch.setenv("CARPETA_DE_LOS_GI", str(tmp_path / "gi"))
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    fabrica = sessionmaker(bind=engine)
    monkeypatch.setattr(procesos_entrada, "fabrica_sesion", fabrica)
    monkeypatch.setattr(
        procesos_entrada, "lanzar", lambda pid, contenido: procesos_entrada.correr(pid, contenido)
    )
    s = fabrica()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


def _usuario(rol, email):
    return UsuarioRecord(id=len(email), email=email, nombre=email.split("@")[0], rol=rol, activo=1)


GESTOR = _usuario("AUDITOR", "gestor@hus.test")
COORD = _usuario("COORDINADOR", "coord@hus.test")


@pytest.fixture
def como(base):
    from app.api.deps import get_usuario_actual
    from app.main import app

    def _cliente(usuario):
        app.dependency_overrides[get_db] = lambda: base
        app.dependency_overrides[get_usuario_actual] = lambda: usuario
        return TestClient(app)

    yield _cliente
    app.dependency_overrides.clear()


def _subir(c, base) -> int:
    libro = _libro(
        i=[_fila("HUS0000000001", 101, 1001), _fila("HUS0000000002", 102, 2001)],
        inicial=[
            _fila_inicial("HUS0000000001", 101, 1000, VENCE, entidad="DISPENSARIO MEDICO"),
            _fila_inicial("HUS0000000002", 102, 1000, VENCE, entidad="DISPENSARIO MEDICO"),
        ],
    )
    r = c.post(
        "/entrada-unica/procesos", files={"archivo": ("GLOSAS_Y_DEVOLUCIONES.xlsx", libro, XLSX)}
    )
    assert r.status_code == 202
    g = _glosa(base, "HUS0000000001", 101)
    _listo(base, g)
    _concepto(base, g, 1001)
    return r.json()["id"]


def _nombres(contenido: bytes) -> set[str]:
    with zipfile.ZipFile(io.BytesIO(contenido)) as z:
        return set(z.namelist())


def test_el_masivo_del_libro_baja_en_un_zip_con_sus_cuentas(como, base):
    c = como(COORD)
    pid = _subir(c, base)
    r = c.post(f"/entrada-unica/procesos/{pid}/masivo-del-ing", json={"fecha_cargue": "2026-12-01"})
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/zip"
    codigo = c.get(f"/entrada-unica/procesos/{pid}").json()["codigo"]
    assert r.headers["content-disposition"] == (
        f'attachment; filename="MASIVO ING {codigo} 01122026.zip"'
    )
    assert r.headers["x-masivo-facturas"] == "1"
    assert r.headers["x-masivo-renglones"] == "1"
    assert r.headers["x-masivo-archivos"] == "1"
    assert r.headers["x-masivo-por-revisar"] == "1"
    assert r.headers["x-masivo-facturas-por-revisar"] == "1"
    assert r.headers["x-masivo-ya-salieron"] == "0"
    assert r.headers["x-masivo-quejas"] == "0"
    nombres = _nombres(r.content)
    assert "LEAME - MASIVO 01122026.txt" in nombres
    assert "MASIVO 01122026 - REVISAR (no se sube).xlsx" in nombres
    assert any(n.startswith("MASIVO ") and n.endswith(" 01122026.xlsx") for n in nombres)

    # Queda en el historial del proceso, y la pantalla ve cuántas salieron, no cuáles.
    d = c.get(f"/entrada-unica/procesos/{pid}").json()
    assert any(e["accion"] == masivo_del_ing.ACCION for e in d["historial"])
    (anterior,) = d["resultado"]["masivos_del_ing"]
    assert anterior["facturas"] == 1 and anterior["fecha_cargue"] == "2026-12-01"

    # La segunda vez no repite la factura; si se pide, sí.
    r2 = c.post(f"/entrada-unica/procesos/{pid}/masivo-del-ing", json={})
    assert r2.headers["x-masivo-facturas"] == "0" and r2.headers["x-masivo-ya-salieron"] == "1"
    r3 = c.post(f"/entrada-unica/procesos/{pid}/masivo-del-ing", json={"incluir_ya_salieron": True})
    assert r3.headers["x-masivo-facturas"] == "1"


def test_sin_fecha_va_la_de_hoy(como, base, monkeypatch):
    from app.api.routers import entrada_unica as router
    from datetime import date

    monkeypatch.setattr(router, "_hoy", lambda: date(2026, 12, 2))
    c = como(COORD)
    pid = _subir(c, base)
    r = c.post(f"/entrada-unica/procesos/{pid}/masivo-del-ing")
    assert r.status_code == 200
    assert r.headers["content-disposition"].endswith(' 02122026.zip"')


def test_el_masivo_espera_a_que_termine_y_al_libro(como, base):
    c = como(COORD)
    p = procesos_entrada.crear(
        base, usuario=COORD, archivo_nombre="LIBRO.xlsx", contenido=_libro(inicial=[])
    )
    r = c.post(f"/entrada-unica/procesos/{p.id}/masivo-del-ing", json={})
    assert r.status_code == 409 and "termina" in r.json()["detail"]

    pid = _subir(c, base)
    procesos_entrada.ruta_del_libro(base.get(type(p), pid)).unlink()
    r = c.post(f"/entrada-unica/procesos/{pid}/masivo-del-ing", json={})
    assert r.status_code == 409 and "ya no está guardado" in r.json()["detail"]


def test_el_gestor_no_tiene_el_masivo(como, base):
    pid = _subir(como(COORD), base)
    c = como(GESTOR)
    assert c.post(f"/entrada-unica/procesos/{pid}/masivo-del-ing", json={}).status_code == 403
    assert (
        c.post(
            "/entrada-unica/masivo-del-ing", files={"archivo": ("export.xlsx", b"x", XLSX)}
        ).status_code
        == 403
    )


def _export(filas, columnas=COLUMNAS) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = masivo_del_ing.HOJA
    ws.append(columnas)
    for f in filas:
        ws.append(f)
    salida = io.BytesIO()
    wb.save(salida)
    return salida.getvalue()


def test_con_un_export_subido_aparte(como, base):
    g = _glosa(base, "HUS0000000031", 131)
    _listo(base, g)
    _concepto(base, g, 31001)
    c = como(COORD)
    r = c.post(
        "/entrada-unica/masivo-del-ing",
        files={"archivo": ("export.xlsx", _export([_fila("HUS0000000031", 131, 31001)]), XLSX)},
        data={"fecha_cargue": "2026-12-01"},
    )
    assert r.status_code == 200, r.text
    assert r.headers["content-disposition"] == 'attachment; filename="MASIVO ING 01122026.zip"'
    assert r.headers["x-masivo-facturas"] == "1"
    auditoria = base.query(AuditLogRecord).filter(AuditLogRecord.accion == masivo_del_ing.ACCION)
    assert "export.xlsx" in auditoria.one().detalle


def test_el_export_sin_oid_o_que_no_es_excel_se_dice(como, base):
    c = como(COORD)
    r = c.post(
        "/entrada-unica/masivo-del-ing", files={"archivo": ("export.csv", b"a,b", "text/csv")}
    )
    assert r.status_code == 400 and "SEGUIMIENTO" in r.json()["detail"]
    sin_oid = [x for x in COLUMNAS if x != "ListadoConceptos.Oid"]
    fila = _fila("HUS0000000031", 131, 31001)
    del fila[COLUMNAS.index("ListadoConceptos.Oid")]
    r = c.post(
        "/entrada-unica/masivo-del-ing",
        files={"archivo": ("export.xlsx", _export([fila], sin_oid), XLSX)},
    )
    assert r.status_code == 400
    assert "«export.xlsx»" in r.json()["detail"] and "ListadoConceptos.Oid" in r.json()["detail"]
