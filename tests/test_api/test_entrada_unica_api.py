"""Las rutas de la entrada única y del buzón (06-11-2026).

El proceso corre en un hilo en el motor de verdad; aquí corre en el mismo hilo
(se cambia `procesos_entrada.lanzar`) sobre una base en memoria, para que la
prueba sea exacta y rápida.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import ProcesoEntradaRecord, SugerenciaRecord, UsuarioRecord
from app.services import procesos_entrada
from tests.test_services.test_entrada_unica import _concepto, _fila_inicial, _libro

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@pytest.fixture
def base(monkeypatch):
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
    return UsuarioRecord(
        id=abs(hash(email)) % 10000 + 1, email=email, nombre=email.split("@")[0], rol=rol, activo=1
    )


GESTOR = _usuario("AUDITOR", "gestor@hus.test")
COORD = _usuario("COORDINADOR", "coord@hus.test")
CONSULTA = _usuario("VIEWER", "consulta@hus.test")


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


def _libro_de_prueba():
    return _libro(
        inicial=[
            _fila_inicial("HUS0000000001", 101, 20000, datetime(2026, 10, 29)),
            _fila_inicial("HUS0000000002", 102, 5000, datetime(2030, 1, 31)),
        ],
        conceptos=[
            _concepto(
                "HUS0000000001",
                101,
                "FA1305",
                "A1",
                10000,
                20000,
                obs="El servicio facturado 890701 no se encuentra habilitado",
            ),
            _concepto(
                "HUS0000000001",
                101,
                "FA1305",
                "A2",
                10000,
                20000,
                obs="El servicio facturado 890602 no se encuentra habilitado",
            ),
            _concepto("HUS0000000002", 102, "TA0201", "B1", 4000, 90000),
        ],
    )


def _subir(c, contenido=None, nombre="GLOSAS_Y_DEVOLUCIONES_PRUEBA.xlsx"):
    return c.post(
        "/entrada-unica/procesos",
        files={
            "archivo": (nombre, contenido if contenido is not None else _libro_de_prueba(), XLSX)
        },
    )


def test_subir_el_libro_y_ver_el_resultado_completo(como):
    c = como(COORD)
    r = _subir(c)
    assert r.status_code == 202
    pid = r.json()["id"]
    assert r.json()["codigo"].startswith("PRC-")
    d = c.get(f"/entrada-unica/procesos/{pid}").json()
    assert d["estado"] == "TERMINADO"
    res = d["resultado"]
    assert res["tipo_archivo"] == "LIBRO_CARTERA"
    reglas = {i["regla"]: i for i in res["incidencias"]}
    assert reglas["CAUSAL_NO_CONCUERDA"]["ocurrencias"] == 2  # dos casos, una incidencia
    assert reglas["VALOR_NO_CUADRA"]["ocurrencias"] == 1  # 5.000 en la lista, 4.000 en DGH
    assert all(i["estado_en_el_buzon"] == "ABIERTA" for i in res["incidencias"])
    assert "hallazgos" not in res and res["hallazgos_total"] >= 3
    acciones = [e["accion"] for e in d["historial"]]
    assert acciones[0] == "RECIBIDO" and acciones[-1] == "TERMINADO"
    assert {"PASO", "REGLAS", "INCIDENCIAS"} <= set(acciones)
    assert all(e["usuario"] == COORD.email for e in d["historial"])


def test_el_mismo_archivo_otra_vez_se_reconoce_y_no_duplica_el_buzon(como, base):
    # Los mismos bytes las dos veces. openpyxl le graba al libro la hora en que
    # se guarda (docProps/core.xml): armarlo dos veces daba otro archivo, con
    # otra huella, cuando las dos subidas caían en segundos distintos. Pasaba
    # en la batería en paralelo (09-11-2026).
    c = como(COORD)
    libro = _libro_de_prueba()
    _subir(c, libro)
    antes = base.query(SugerenciaRecord).count()
    r = _subir(c, libro)
    d = c.get(f"/entrada-unica/procesos/{r.json()['id']}").json()
    recibido = next(e for e in d["historial"] if e["accion"] == "RECIBIDO")
    assert "Es el mismo archivo del proceso" in recibido["detalle"]
    assert base.query(SugerenciaRecord).count() == antes


@pytest.mark.parametrize(
    "nombre,contenido,codigo",
    [("libro.csv", b"a,b", 400), ("libro.xlsx", b"", 400)],
)
def test_lo_que_no_es_un_libro_no_entra(como, nombre, contenido, codigo):
    r = _subir(como(COORD), contenido, nombre)
    assert r.status_code == codigo
    assert r.json()["detail"]


def test_consulta_y_el_gestor_no_suben_ni_ven_los_procesos(como):
    """20-11-2026 (PN-63), Yesid: «Opciones que deben ocultarse al Gestor: Subir
    Excel». Antes el gestor subía el libro y veía los suyos; ahora «Subir Excel»
    es de coordinación y administración, y la ruta se lo dice al gestor."""
    from app.api.deps import NO_ES_DEL_GESTOR

    assert _subir(como(CONSULTA)).status_code == 403
    r = _subir(como(GESTOR))
    assert r.status_code == 403 and r.json()["detail"] == NO_ES_DEL_GESTOR
    pid = _subir(como(COORD)).json()["id"]
    assert como(GESTOR).get(f"/entrada-unica/procesos/{pid}").status_code == 403
    assert como(GESTOR).get("/entrada-unica/procesos").status_code == 403
    assert como(COORD).get(f"/entrada-unica/procesos/{pid}").status_code == 200
    assert len(como(COORD).get("/entrada-unica/procesos").json()["procesos"]) == 1


def test_la_autorizacion_queda_en_el_historial_con_quien(como):
    c = como(COORD)
    pid = _subir(c).json()["id"]
    r = c.post(
        f"/entrada-unica/procesos/{pid}/decisiones",
        json={
            "accion": "IMPORTAR_BANDEJA",
            "datos": {"recepcion_import_id": 42},
            "nota": "libro de prueba",
        },
    )
    assert r.status_code == 200
    aut = [e for e in r.json()["historial"] if e["accion"] == "AUTORIZACION"]
    assert len(aut) == 1 and aut[0]["usuario"] == COORD.email
    assert "N.° 42" in aut[0]["detalle"] and "libro de prueba" in aut[0]["detalle"]
    assert (
        c.post(
            f"/entrada-unica/procesos/{pid}/decisiones", json={"accion": "ENVIAR_TODO"}
        ).status_code
        == 400
    )


def test_el_reporte_en_excel(como):
    c = como(COORD)
    pid = _subir(c).json()["id"]
    r = c.get(f"/entrada-unica/procesos/{pid}/reporte")
    assert r.status_code == 200
    wb = load_workbook(BytesIO(r.content))
    # 06-11-2026 (entrega 2): con una entidad con robot (MUTUAL, en el libro de
    # prueba), la hoja ENVIOS dice cómo va cada factura en su portal.
    assert wb.sheetnames == ["RESUMEN", "ENTIDADES", "INCIDENCIAS", "CASOS", "ENVIOS"]
    assert wb["ENVIOS"]["F2"].value == "Sin revisar en el portal"
    assert wb["CASOS"].max_row >= 4
    assert any(row[0].value == "Proceso" for row in wb["RESUMEN"].iter_rows(min_row=2))


def test_sin_terminar_no_hay_reporte_y_lo_interrumpido_se_dice(como, base):
    viejo = ProcesoEntradaRecord(
        codigo="PRC-PRUEBA",
        usuario_email=COORD.email,
        archivo_nombre="x.xlsx",
        archivo_sha256="0" * 64,
        estado="EN_CURSO",
        creado_en=datetime.now(timezone.utc) - timedelta(minutes=30),
    )
    base.add(viejo)
    base.commit()
    c = como(COORD)
    assert c.get(f"/entrada-unica/procesos/{viejo.id}/reporte").status_code == 409
    assert c.get(f"/entrada-unica/procesos/{viejo.id}").json()["estado"] == "INTERRUMPIDO"


def test_si_el_motor_falla_queda_en_error_y_va_al_buzon(como, base, monkeypatch):
    def revienta(*a, **k):
        raise RuntimeError("falla de prueba")

    monkeypatch.setattr(procesos_entrada, "analizar_libro", revienta)
    c = como(COORD)
    d = c.get(f"/entrada-unica/procesos/{_subir(c).json()['id']}").json()
    assert d["estado"] == "ERROR" and "buzón" in d["error"]
    fila = base.query(SugerenciaRecord).filter(SugerenciaRecord.regla == "ERROR_DEL_MOTOR").one()
    assert fila.categoria == "CODIGO" and fila.gravedad == "ALTA"


def test_el_buzon_es_de_coordinacion(como):
    _subir(como(COORD))
    assert como(GESTOR).get("/buzon").status_code == 403
    c = como(COORD)
    r = c.get("/buzon")
    assert r.status_code == 200
    assert r.json()["resumen"]["abiertas"] >= 2
    assert c.get("/buzon/resumen").json()["abiertas"] == r.json()["resumen"]["abiertas"]
    item = r.json()["items"][0]
    detalle = c.get(f"/buzon/{item['id']}").json()
    assert detalle["detalle"]["ocurrencias"][0]["evidencia"]


def test_cambiar_el_estado_y_volverla_tarea(como):
    _subir(como(COORD))
    c = como(COORD)
    item = c.get("/buzon").json()["items"][0]
    assert c.put(f"/buzon/{item['id']}", json={"estado": "RESUELTA", "nota": ""}).status_code == 400
    r = c.put(
        f"/buzon/{item['id']}", json={"estado": "RESUELTA", "nota": "Cartera corrigió el libro"}
    )
    assert r.status_code == 200 and r.json()["estado"] == "RESUELTA"
    assert COORD.email in r.json()["nota_admin"]
    otro = c.get("/buzon").json()["items"][0]
    t = c.post(f"/buzon/{otro['id']}/tarea", json={"nota": "Revisar la regla"})
    assert t.status_code == 200 and t.json()["es_tarea"] is True
    assert c.post(f"/buzon/{otro['id']}/tarea", json={}).status_code == 400
    assert c.get("/buzon?solo_tareas=true").json()["items"][0]["id"] == otro["id"]


def test_la_ruta_de_siempre_del_buzon_filtra_las_incidencias(como, base):
    _subir(como(COORD))
    admin = _usuario("SUPER_ADMIN", "admin@hus.test")
    r = como(admin).get("/admin/sugerencias?tipo=INCIDENCIA")
    assert r.status_code == 200
    assert r.json()["items"] and all(i["tipo"] == "INCIDENCIA" for i in r.json()["items"])
    assert r.json()["items"][0]["origen"] == "BOT"


def test_la_ocupacion_cuenta_los_procesos_en_curso(como):
    r = como(COORD).get("/sistema/ocupacion")
    assert r.status_code == 200
    assert r.json()["procesos_entrada_en_curso"] == 0


# ── Lo que salió en la prueba en vivo del Buzón (10-11-2026) ─────────────────


def test_las_horas_llegan_con_su_zona_para_que_el_pc_no_las_corra(como):
    """SQLite devuelve la hora UTC sin zona y el navegador la tomaba por la de
    Bogotá: el historial de «Subir Excel» y el buzón salían 5 horas corridos."""
    pid = _subir(como(COORD)).json()["id"]
    d = como(COORD).get(f"/entrada-unica/procesos/{pid}").json()
    assert d["creado_en"].endswith("+00:00") and d["terminado_en"].endswith("+00:00")
    assert d["historial"] and all(e["en"].endswith("+00:00") for e in d["historial"])
    items = como(COORD).get("/buzon").json()["items"]
    assert items and all(i["ultima_vez"].endswith("+00:00") for i in items)
    r = como(COORD).get(f"/entrada-unica/procesos/{pid}/reporte")
    datos = {row[0].value: row[1].value for row in load_workbook(BytesIO(r.content))["RESUMEN"]}
    assert "Fecha (hora de Bogotá)" in datos


def test_la_pantalla_vieja_de_sugerencias_no_borra_el_seguimiento(como, base):
    """La misma fila la trabajan el buzón y «Sugerencias» de Administración.
    Hasta el 10-11-2026, resolver desde ahí con la nota «listo» dejaba solo
    «listo»: se perdía quién la resolvió, cuándo se reabrió y cuándo se verificó."""
    _subir(como(COORD))
    coord = como(COORD)
    item = coord.get("/buzon").json()["items"][0]
    coord.put(f"/buzon/{item['id']}", json={"estado": "EN_REVISION", "nota": ""})
    admin = _usuario("SUPER_ADMIN", "admin@hus.test")
    r = como(admin).put(
        f"/admin/sugerencias/{item['id']}", json={"estado": "RESUELTA", "nota_admin": "listo"}
    )
    assert r.status_code == 200
    nota = como(COORD).get(f"/buzon/{item['id']}").json()["nota_admin"]
    lineas = nota.split("\n")
    assert lineas[0].endswith("coord@hus.test → EN_REVISION")
    assert lineas[1].endswith("admin@hus.test → RESUELTA: listo")


def test_los_avisos_de_plazo_no_van_al_buzon_pero_subir_excel_los_cuenta(como):
    """P-177, 10-11-2026. Yesid: «dale, saque los avisos de plazo del Buzón».
    El resultado de «Subir Excel» y su reporte (hoja CASOS) los siguen contando.
    El libro de prueba se recibió el 20-10-2026: desde el 06-11 sus glosas están
    a 3 días hábiles o menos, o vencidas."""
    plazos = {"VENCIDA", "VENCE_HOY", "POR_VENCER"}
    c = como(COORD)
    pid = _subir(c).json()["id"]
    d = c.get(f"/entrada-unica/procesos/{pid}").json()
    res = d["resultado"]
    venc = res["resumen"]["vencimientos"]
    assert sum(venc.get(k, 0) for k in ("vencidas", "vencen_hoy", "por_vencer")) > 0
    assert not plazos & {i["regla"] for i in res["incidencias"]}
    assert not plazos & {i["regla"] for i in como(COORD).get("/buzon?estado=").json()["items"]}
    evento = next(e for e in d["historial"] if e["accion"] == "INCIDENCIAS")
    assert "no van al buzón: se trabajan en Vencimientos" in evento["detalle"]
    r = c.get(f"/entrada-unica/procesos/{pid}/reporte")
    casos = load_workbook(BytesIO(r.content))["CASOS"]
    assert plazos & {fila[0].value for fila in casos.iter_rows(min_row=2)}
