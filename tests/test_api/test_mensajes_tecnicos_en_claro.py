"""Los errores que el auditor ve, dichos en su idioma (24-10-2026).

Cuatro avisos le llegaban a la pantalla tal cual los escribe Python:

(a) Un Excel con contraseña, un .xls viejo o una descarga a medias, subidos a
    la mesa de conciliación o a Glosas ADRES, decían «No se pudo leer el
    archivo: File is not a zip file». Un Excel con contraseña es un archivo
    cifrado del formato viejo, y su primera firma es la del .xls
    (D0 CF 11 E0 A1 B1 1A E1): por eso las pruebas suben esos bytes con nombre
    de .xlsx, que es lo que de verdad le pasa al auditor.
(b) «Re-analizar» pegaba el error de Pydantic en inglés, con un enlace:
    «No se pudo reconstruir el GlosaInput: 1 validation error for GlosaInput…».
(c) Un análisis caído mostraba «Error procesando análisis: <el error interno>».
(d) Objeciones para DGH decía «Revisá el log del servidor», que el auditor no
    tiene cómo ver.

Ahora cada uno dice qué pasó y qué hacer, y el detalle técnico se queda en el
registro del servidor. Las bases de datos de estas pruebas van EN DISCO, como
la del PC de cartera.
"""

from __future__ import annotations

import io
import logging
import time
import zipfile
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import openpyxl
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.api import deps
from app.database import Base, get_db
from app.main import app
from app.models.db import PaqueteAdresRecord, UsuarioRecord
from tests.test_services.test_la_hoja_de_trabajo_del_22_10 import _hoja, _renglon

# La firma de un Excel con contraseña (y de un .xls viejo), con relleno.
EXCEL_CON_CONTRASENA = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 4096

HOJA = _hoja(
    _renglon(1, "HUS0000100001", "OBS A", "SERV A", 1000),
    _renglon(2, "HUS0000100002", "OBS B", "SERV B", 2000),
)


def _excel(filas: list[list]) -> bytes:
    wb = openpyxl.Workbook()
    for fila in filas:
        wb.active.append(fila)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


LISTA = _excel([["HUS0000100001"]])
CONSOLIDADO_EPS = _excel(
    [
        ["FACTURA", "CODIGO CONCEPTO DE GLOSA", "VALOR OBJETADO", "MOTIVO DE GLOSA"],
        ["HUS0000100001", "TA0201", 1000, "TARIFA"],
    ]
)


def _dice_que_hacer(detalle: str, nombre: str) -> None:
    """El aviso nuevo: nombra el archivo, dice por qué pasa y qué hacer."""
    assert f"«{nombre}»" in detalle, detalle
    assert "contraseña" in detalle, detalle
    assert ".xlsx" in detalle, detalle
    assert "Guardar como" in detalle, detalle
    assert "zip" not in detalle.lower(), detalle


@pytest.fixture
def motor(tmp_path):
    eng = create_engine(
        f"sqlite:///{tmp_path / 'motor.db'}", connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(eng)
    Sesion = sessionmaker(bind=eng)
    try:
        yield Sesion
    finally:
        eng.dispose()


@pytest.fixture
def cliente(motor):
    usuario = UsuarioRecord(id=1, email="aud@hus.gov.co", rol="COORDINADOR", activo=1)

    def _db():
        s = motor()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[deps.get_auditor_o_superior] = lambda: usuario
    app.dependency_overrides[deps.get_usuario_actual] = lambda: usuario
    app.dependency_overrides[deps.get_coordinador_o_admin] = lambda: usuario
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


# ─── (a) El Excel que no abre ──────────────────────────────────────────────


class TestLaFuncionQueTraduce:
    def test_reconoce_el_zip_dañado(self):
        from app.services.errores_de_archivo import mensaje_al_leer_excel

        m = mensaje_al_leer_excel(
            zipfile.BadZipFile("File is not a zip file"), "hoja.xlsx", "texto de hoy"
        )
        _dice_que_hacer(m, "hoja.xlsx")

    def test_reconoce_el_xls_viejo_de_openpyxl(self):
        from openpyxl.utils.exceptions import InvalidFileException

        from app.services.errores_de_archivo import mensaje_al_leer_excel

        m = mensaje_al_leer_excel(
            InvalidFileException("openpyxl does not support the old .xls file format"),
            "viejo.xls",
            "texto de hoy",
        )
        _dice_que_hacer(m, "viejo.xls")

    def test_reconoce_el_zip_que_no_es_un_libro(self):
        """Un .zip con nombre de Excel: le faltan las partes del libro."""
        from app.services.errores_de_archivo import mensaje_al_leer_excel

        e = KeyError("There is no item named '[Content_Types].xml' in the archive")
        _dice_que_hacer(mensaje_al_leer_excel(e, "hoja.xlsx", "texto de hoy"), "hoja.xlsx")

    def test_otro_error_deja_el_texto_de_hoy(self):
        """Un KeyError del propio motor NO es un archivo dañado."""
        from app.services.errores_de_archivo import mensaje_al_leer_excel

        assert mensaje_al_leer_excel(KeyError("valor"), "h.xlsx", "el de hoy") == "el de hoy"
        assert mensaje_al_leer_excel(RuntimeError("x"), "h.xlsx", "el de hoy") == "el de hoy"

    def test_sin_nombre_no_queda_un_hueco(self):
        from app.services.errores_de_archivo import mensaje_al_leer_excel

        m = mensaje_al_leer_excel(zipfile.BadZipFile("x"), "", "hoy")
        assert "«»" not in m and m.startswith("El archivo que subió no se puede abrir")


class TestLaMesaDeConciliacion:
    def test_abrir_la_mesa_con_un_excel_con_contrasena(self, cliente):
        r = cliente.post(
            "/conciliaciones/mesa/abrir",
            files={"facturas": ("hoja.xlsx", EXCEL_CON_CONTRASENA)},
            data={"numero_acta": "900"},
        )
        assert r.status_code == 400, r.text
        _dice_que_hacer(r.json()["detail"], "hoja.xlsx")

    def test_armar_el_acta_con_un_excel_con_contrasena(self, cliente):
        r = cliente.post(
            "/conciliaciones/acta-excel/armar",
            files={"facturas": ("hoja.xlsx", EXCEL_CON_CONTRASENA)},
        )
        assert r.status_code == 400, r.text
        _dice_que_hacer(r.json()["detail"], "hoja.xlsx")

    def test_el_consolidado_de_la_eps_con_contrasena(self, cliente):
        """Con dos archivos, el aviso dice cuál de los dos es el que no abre."""
        r = cliente.post(
            "/conciliaciones/acta-excel/armar",
            files={
                "facturas": ("lista.xlsx", LISTA),
                "archivo_eps": ("consolidado EPS.xlsx", EXCEL_CON_CONTRASENA),
            },
        )
        assert r.status_code == 400, r.text
        _dice_que_hacer(r.json()["detail"], "consolidado EPS.xlsx")

    def test_la_lista_de_facturas_con_contrasena(self, cliente):
        r = cliente.post(
            "/conciliaciones/acta-excel/armar",
            files={
                "facturas": ("lista.xlsx", EXCEL_CON_CONTRASENA),
                "archivo_eps": ("consolidado EPS.xlsx", CONSOLIDADO_EPS),
            },
        )
        assert r.status_code == 400, r.text
        _dice_que_hacer(r.json()["detail"], "lista.xlsx")

    def test_completar_la_mesa_con_una_hoja_con_contrasena(self, cliente):
        mesa = cliente.post(
            "/conciliaciones/mesa/abrir",
            files={"facturas": ("hoja.xlsx", HOJA)},
            data={"numero_acta": "900"},
        )
        assert mesa.status_code == 201, mesa.text
        r = cliente.post(
            f"/conciliaciones/mesa/{mesa.json()['id']}/completar-con-hoja",
            files={"archivo": ("hoja del 22-10.xlsx", EXCEL_CON_CONTRASENA)},
        )
        assert r.status_code == 400, r.text
        _dice_que_hacer(r.json()["detail"], "hoja del 22-10.xlsx")


class TestGlosasADRES:
    def test_el_reporte_con_contrasena(self, cliente):
        r = cliente.post(
            "/glosas-adres/importar",
            files={"archivo": ("ReporteGlosasReclamPAQUETE 31068.xlsx", EXCEL_CON_CONTRASENA)},
        )
        assert r.status_code == 400, r.text
        _dice_que_hacer(r.json()["detail"], "ReporteGlosasReclamPAQUETE 31068.xlsx")

    def test_el_reparto_con_contrasena(self, cliente, motor):
        """Antes no lo atajaba nadie: salía «Internal Server Error» pelado y la
        pantalla decía «Error: Unexpected token…»."""
        s = motor()
        paquete = PaqueteAdresRecord(numero_paquete="31068", archivo="r.xlsx")
        s.add(paquete)
        s.commit()
        paquete_id = paquete.id
        s.close()
        r = cliente.post(
            "/glosas-adres/importar-reparto",
            data={"paquete_id": str(paquete_id)},
            files={"archivo": ("reparto.xlsx", EXCEL_CON_CONTRASENA)},
        )
        assert r.status_code == 400, r.text
        _dice_que_hacer(r.json()["detail"], "reparto.xlsx")


# ─── (b) Re-analizar con lo que la glosa tiene guardado ────────────────────


def test_reanalizar_una_glosa_que_no_se_puede_reconstruir(motor, monkeypatch, caplog):
    """La glosa guardada sin EPS: el GlosaInput exige al menos dos letras."""
    import app.api.routers.glosas as rg
    import app.services.tarifa_lookup_service as tls
    from app.repositories.glosa_repository import GlosaRepository
    from app.services.rate_limit_ia import consumir_cupo_ia

    s = motor()
    g = GlosaRepository(s).crear(
        eps="",
        paciente="N/A",
        codigo_glosa="TA0201",
        valor_objetado=16209.0,
        valor_aceptado=0.0,
        etapa="RESPUESTA A GLOSA",
        estado="RESPONDIDA",
        dictamen="<p>ANTES</p>",
        dias_restantes=10,
        factura="HUS0000999701",
        texto_glosa_original=(
            "TA0201 - SE LIQUIDA A LA TARIFA DEL CONTRATO - CUPS 890302 - CONSULTA DE "
            "CONTROL POR ESPECIALISTA - Valor objetado: $ 16.209"
        ),
    )
    glosa_id = g.id

    class _Servicio:
        def __init__(self, **k):
            pass

        async def analizar(self, data, *a, **k):  # pragma: no cover - no debe llegar
            return SimpleNamespace(dictamen="<p>NUEVO</p>", tipo="IA", modelo_ia="stub", score=1)

    monkeypatch.setattr(rg, "GlosaService", _Servicio)
    monkeypatch.setattr(tls, "pre_lookup_tarifa", lambda **k: None)
    usuario = UsuarioRecord(id=1, email="aud@hus.gov.co", nombre="P", rol="AUDITOR", activo=1)
    app.dependency_overrides[get_db] = lambda: iter([s]).__next__()
    app.dependency_overrides[deps.get_auditor_o_superior] = lambda: usuario
    app.dependency_overrides[consumir_cupo_ia] = lambda: None
    caplog.set_level(logging.WARNING, logger="motor_glosas")
    try:
        with TestClient(app) as c:
            r = c.post(f"/glosas/{glosa_id}/reanalizar", json={})
    finally:
        app.dependency_overrides.clear()
        s.close()

    assert r.status_code == 422, r.text
    detalle = r.json()["detail"]
    assert detalle.startswith(
        f"La glosa #{glosa_id} no se puede re-analizar con lo que tiene guardado."
    ), detalle
    assert "«EPS / Entidad pagadora»" in detalle, detalle
    for tecnico in ("GlosaInput", "validation error", "pydantic", "http"):
        assert tecnico not in detalle, detalle
    # El detalle técnico no se pierde: queda en el registro del servidor.
    assert "validation error for GlosaInput" in caplog.text


# ─── (c) El análisis que se cae por dentro ─────────────────────────────────

ERROR_INTERNO = "KeyError: 'dictamen_html' en glosa_service línea 4123"
TEXTO_DEL_ANALISIS = (
    "El motor tuvo un error interno al analizar esta glosa; no es un problema de lo "
    "que usted escribió. Vuelva a intentar una vez; si se repite, mande al chat un "
    "pantallazo de este aviso."
)
DATOS = {
    "eps": "FAMISANAR",
    "etapa": "RESPUESTA",
    "valor_aceptado": "0",
    "tabla_excel": (
        "TA0201 — Diferencia tarifa CUPS 890750 valor objetado $168.563 según contrato vigente."
    ),
}


@pytest.fixture
def cliente_analisis(motor):
    from app.api.routers.analizar import get_glosa_service
    from app.services import resultados_analisis as res

    usuario = UsuarioRecord(id=1, email="aud@hus.gov.co", nombre="A", rol="AUDITOR", activo=1)
    svc = MagicMock()
    svc.analizar = AsyncMock(side_effect=RuntimeError(ERROR_INTERNO))

    def _db():
        s = motor()
        try:
            yield s
        finally:
            s.close()

    res._vaciar_para_pruebas()
    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[deps.get_usuario_actual] = lambda: usuario
    app.dependency_overrides[get_glosa_service] = lambda: svc
    try:
        with TestClient(app) as c:
            yield c
    finally:
        app.dependency_overrides.clear()
        res._vaciar_para_pruebas()


def test_el_analisis_caido_dice_que_hacer(cliente_analisis, monkeypatch, caplog):
    import app.services.progreso_analisis as progreso

    publicado: list[tuple] = []
    monkeypatch.setattr(
        progreso, "publicar", lambda tid, etapa, datos: publicado.append((etapa, datos))
    )
    caplog.set_level(logging.ERROR, logger="motor_glosas")

    r = cliente_analisis.post("/analizar", data={**DATOS, "trace_id": "t-caido"})

    assert r.status_code == 500, r.text
    assert r.json()["detail"] == TEXTO_DEL_ANALISIS
    # La barra de progreso tampoco muestra el error interno.
    errores = [d for etapa, d in publicado if etapa == "error"]
    assert errores and all(ERROR_INTERNO not in str(d) for d in errores), errores
    assert any(TEXTO_DEL_ANALISIS in str(d) for d in errores), errores
    # El error de verdad queda en el registro, con su causa.
    assert ERROR_INTERNO in caplog.text


def test_el_analisis_por_detras_caido_dice_que_hacer(cliente_analisis, monkeypatch, caplog):
    """El camino asíncrono: lo que se cae fuera de `_analizar_impl`."""
    import app.api.routers.analizar as ra

    async def _se_cae(**k):
        raise RuntimeError(ERROR_INTERNO)

    monkeypatch.setattr(ra, "_analizar_impl", _se_cae)
    caplog.set_level(logging.ERROR, logger="motor_glosas")

    tid = cliente_analisis.post("/analizar/async", data=DATOS).json()["trace_id"]
    fin = time.time() + 8
    e: dict = {}
    while time.time() < fin:
        e = cliente_analisis.get(f"/analizar/resultado/{tid}").json()
        if e.get("estado") != "en_curso":
            break
        time.sleep(0.05)

    assert e.get("estado") == "error", e
    assert e.get("status") == 500
    assert e.get("detail") == TEXTO_DEL_ANALISIS
    assert ERROR_INTERNO in caplog.text


# ─── (d) Objeciones para DGH ───────────────────────────────────────────────


def test_objeciones_dgh_con_un_error_inesperado(cliente, monkeypatch, caplog):
    from app.services import objeciones_dgh_service as svc

    def _se_cae(*a, **k):
        raise KeyError("CRNCXC")

    monkeypatch.setattr(svc, "procesar", _se_cae)
    caplog.set_level(logging.ERROR, logger="motor_glosas")
    r = cliente.post(
        "/objeciones-dgh/procesar",
        files={
            "archivo_entidad": ("glosas.xlsx", LISTA),
            "archivo_dgh": ("dgh.xlsx", LISTA),
        },
        data={"fecha": date(2026, 10, 24).isoformat()},
    )

    assert r.status_code == 500, r.text
    assert r.json()["detail"] == (
        "No se armó el archivo de OBJECIONES: el motor tuvo un error inesperado con estos "
        "archivos. No quedó nada para subir a DGH. Mande al chat un pantallazo de este "
        "aviso y los archivos que subió."
    )
    assert "log" not in r.json()["detail"]
    assert "CRNCXC" in caplog.text
