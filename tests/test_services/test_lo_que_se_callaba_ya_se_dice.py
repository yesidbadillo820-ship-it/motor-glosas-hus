"""Lo que el motor se callaba y daba un resultado malo, ahora se dice (28-11-2026).

POR QUÉ EXISTE. Después de los 87 de `tools/`, la guardia de los errores callados tenía
253 sitios que llamaba «adorno» por el nombre de la función. Se revisaron uno por uno.
La mayoría eran de verdad de adorno (probar el formato siguiente, cerrar una conexión) y
llevan su razón. Estos no: daban un resultado malo sin decirlo, y ahora lo dicen.

- El historial y su Excel salían sin el filtro de fechas pedido.
- El acta de conciliación no cuadraba la cantidad de facturas, porque el número no se dejaba
  leer, y no lo decía.
- El paquete de radicación salía de la carpeta de siempre, o sin las facturas de una carpeta
  que no se dejó leer.
- El control del dictamen decía «sin hallazgos» cuando una revisión no había corrido.
- El total del resumen de una automatización salía más bajo.
- El correo salía sin quedar anotado, o sin los médicos auditores de la configuración.
- Una factura salía «sin RIPS» con el RIPS ahí, o sin un PDF en la búsqueda de páginas.
- El texto fijo quedaba sin su código de respuesta, o sin el sello de «la entidad ratificó».

Ninguno cambia lo que hace el motor: ahora se sabe. Datos inventados, sin pacientes.
Con el código de antes, todas fallaban: no había aviso.
"""

from __future__ import annotations

import io
import logging
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base


@pytest.fixture()
def db():
    motor = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=motor)
    ses = sessionmaker(bind=motor, autoflush=False, autocommit=False)()
    yield ses
    ses.close()


# ── El historial y su filtro de fechas ──────────────────────────────────────


def test_una_fecha_del_filtro_que_no_es_fecha_se_dice(db, caplog):
    from app.repositories.glosa_repository import GlosaRepository

    with caplog.at_level(logging.WARNING):
        GlosaRepository(db)._query_con_filtros(fecha_desde="28/11/2026", fecha_hasta="ayer")
    assert "[HISTORIAL] la fecha «desde» ('28/11/2026')" in caplog.text
    assert "[HISTORIAL] la fecha «hasta» ('ayer')" in caplog.text


def test_las_fechas_buenas_no_avisan(db, caplog):
    from app.repositories.glosa_repository import GlosaRepository

    with caplog.at_level(logging.WARNING):
        GlosaRepository(db)._query_con_filtros(fecha_desde="2026-11-01", fecha_hasta="2026-11-28")
    assert "[HISTORIAL]" not in caplog.text


# ── El acta de conciliación ─────────────────────────────────────────────────


def test_la_cantidad_de_facturas_ilegible_sale_en_los_hallazgos():
    from app.services.acta_conciliacion_excel import Acta, revisar

    hallazgos = revisar(Acta(cantidad_facturas_ilegible="CUARENTA"))["hallazgos"]
    problemas = [h["problema"] for h in hallazgos]
    assert "la cantidad de facturas no se dejó leer" in problemas
    detalle = next(h["detalle"] for h in hallazgos if "no se dejó leer" in h["problema"])
    assert "«CUARENTA»" in detalle


def test_leer_el_acta_guarda_la_cantidad_que_no_es_numero():
    import openpyxl

    from app.services.acta_conciliacion_excel import leer_acta

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "ACTA"
    # La anatomía del acta real (como tests/test_api/test_acta_excel.py): el encabezado
    # en la fila 3 y la tabla desde la fila 5, columna C.
    ws["I3"], ws["K3"] = "CANTIDAD FACTURAS", "CUARENTA"
    from tests.test_api.test_acta_excel import ENCABEZADOS

    for j, et in enumerate(ENCABEZADOS, start=3):
        ws.cell(row=5, column=j, value=et)
    salida = io.BytesIO()
    wb.save(salida)
    acta = leer_acta(salida.getvalue())
    # El lector de plata da 0 con un texto sin cifras: con 0, el cuadre no corría.
    assert not acta.cantidad_facturas_declarada
    assert acta.cantidad_facturas_ilegible == "CUARENTA"


def test_una_cantidad_que_si_es_numero_no_avisa():
    import openpyxl

    from app.services.acta_conciliacion_excel import leer_acta
    from tests.test_api.test_acta_excel import ENCABEZADOS

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "ACTA"
    ws["I3"], ws["K3"] = "CANTIDAD FACTURAS", 40
    for j, et in enumerate(ENCABEZADOS, start=3):
        ws.cell(row=5, column=j, value=et)
    salida = io.BytesIO()
    wb.save(salida)
    acta = leer_acta(salida.getvalue())
    assert acta.cantidad_facturas_declarada == 40 and acta.cantidad_facturas_ilegible == ""


# ── El paquete de radicación ────────────────────────────────────────────────


def test_la_carpeta_de_los_paquetes_que_no_se_deja_leer_se_dice(monkeypatch, caplog):
    from app.services import armar_paquete as ap

    original_is_file, original_read = Path.is_file, Path.read_text

    def is_file(self):
        return True if self.name == "radicacion_paquetes_root.txt" else original_is_file(self)

    def read_text(self, *a, **k):
        if self.name == "radicacion_paquetes_root.txt":
            raise PermissionError("sin permiso")
        return original_read(self, *a, **k)

    monkeypatch.setattr(Path, "is_file", is_file)
    monkeypatch.setattr(Path, "read_text", read_text)
    with caplog.at_level(logging.WARNING):
        assert ap.carpeta_paquetes() == Path(ap.RUTA_DEFECTO)
    assert "[PAQUETE] no se pudo leer radicacion_paquetes_root.txt" in caplog.text


def test_la_carpeta_de_un_dia_que_no_se_deja_leer_se_dice(tmp_path, monkeypatch, caplog):
    from app.services import armar_paquete as ap

    (tmp_path / "pdf" / "2026" / "11" / "05").mkdir(parents=True)
    original = ap.os.scandir

    def scandir(ruta):
        if str(ruta).endswith("05"):
            raise PermissionError("sin permiso")
        return original(ruta)

    monkeypatch.setattr(ap.os, "scandir", scandir)
    with caplog.at_level(logging.WARNING):
        assert ap._indice_mes(str(tmp_path), 2026, 11, {}) == {}
    assert "[PAQUETE] no se pudo leer" in caplog.text and "05" in caplog.text


def test_el_mes_sin_carpeta_no_avisa(tmp_path, caplog):
    from app.services import armar_paquete as ap

    with caplog.at_level(logging.WARNING):
        assert ap._indice_mes(str(tmp_path), 2026, 11, {}) == {}
    assert "[PAQUETE]" not in caplog.text


# ── El control del dictamen ─────────────────────────────────────────────────


def test_la_revision_que_no_corre_no_se_vuelve_sin_hallazgos(monkeypatch, caplog):
    import app.services.dictamen_stale as ds
    from app.services import auditor_dictamen as ad

    def se_cae(*a, **k):
        raise RuntimeError("el catálogo no respondió")

    monkeypatch.setattr(ds, "_eps_tiene_tarifas", se_cae)
    glosa = SimpleNamespace(
        id=1, codigo_respuesta="RE9602", codigo_glosa="TA0201", eps="EPS DE PRUEBA",
        tercero_nombre="", dictamen="<p>escrito</p>" * 50, etapa="RESPUESTA A GLOSA",
        estado="RESPONDIDA", valor_objetado=1000, valor_aceptado=0, modelo_ia="ia",
        texto_glosa_original="TA0201 prueba", factura="HUS0000000001",
    )  # fmt: skip
    with caplog.at_level(logging.WARNING):
        ad.auditar_dictamen(glosa, None)
    assert "[AUDITOR-DICTAMEN] la revisión «RE9602 con contrato existente» no corrió" in caplog.text


# ── El resumen de una automatización ────────────────────────────────────────


def test_el_total_del_resumen_dice_lo_que_no_sumo(caplog):
    import openpyxl

    from app.services.automatizaciones import _resumir_excel

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "OBJECIONES"
    ws.append(["CRNCXC", "CROVALOBJ"])
    ws.append(["HUS1", 1000])
    ws.append(["HUS2", "mil"])
    salida = io.BytesIO()
    wb.save(salida)
    with caplog.at_level(logging.WARNING):
        resumen = _resumir_excel(salida.getvalue())
    assert resumen["valor_total"] == 1000 and resumen["filas"] == 2
    assert "[AUTOMATIZACION] 1 valor(es) del Excel no son un número" in caplog.text


# ── El correo ───────────────────────────────────────────────────────────────


def test_el_envio_que_no_queda_anotado_se_dice(monkeypatch, caplog):
    from app.services import email_service as es

    def se_cae(*a, **k):
        raise RuntimeError("la base no respondió")

    monkeypatch.setattr(es, "_anotar_envio", se_cae)
    with caplog.at_level(logging.WARNING):
        es._anotar("glosas@entidad-de-prueba.co", "Respuesta", True)
    assert "[CORREO] el envío no quedó anotado en el registro" in caplog.text


def test_la_lista_de_medicos_auditores_que_no_se_lee_se_dice(monkeypatch, caplog):
    from app.services import email_service as es

    def se_cae():
        raise RuntimeError("configuración rota")

    monkeypatch.setattr(es, "get_settings", se_cae)
    with caplog.at_level(logging.WARNING):
        assert es.emails_de_medicos_auditores(None) == []
    assert "[CORREO] la lista de médicos auditores de la configuración no se leyó" in caplog.text


# ── El RIPS y los PDF de la factura ─────────────────────────────────────────


def test_la_carpeta_del_rips_que_no_se_deja_leer_se_dice(tmp_path, monkeypatch, caplog):
    from app.services import rips_localizador as rl

    original = Path.iterdir

    def iterdir(self):
        if self == tmp_path:
            raise PermissionError("sin permiso")
        return original(self)

    monkeypatch.setattr(Path, "iterdir", iterdir)
    with caplog.at_level(logging.WARNING):
        assert rl._rips_en(tmp_path) is None
    assert "[RIPS] no se pudo leer" in caplog.text


def test_el_pdf_que_no_se_deja_leer_se_dice(tmp_path, caplog):
    from app.services.ubicacion_soportes import leer_pdfs

    with caplog.at_level(logging.WARNING):
        assert leer_pdfs([str(tmp_path / "FEV_900006037_HUS0000000001.pdf")]) == []
    assert "[SOPORTES-PAGINAS] no se pudo leer FEV_900006037_HUS0000000001.pdf" in caplog.text


# ── El texto fijo ───────────────────────────────────────────────────────────


def _ratificada():
    return SimpleNamespace(
        id=7, eps="EPS DE PRUEBA", factura="F-1", estado="RATIFICADA", workflow_state="RADICADA",
        radicado_info="", referencia="", nota_workflow="", tipo_glosa_excel="",
        observacion_tecnico="", dias_radicacion_dgh=0, fecha_radicacion_factura=None,
        fecha_documento_dgh=None, dictamen="", modelo_ia="", decision_eps=None,
        fecha_decision_eps=None, valor_objetado=1_000_000.0, valor_recuperado=0.0,
        codigo_respuesta="",
    )  # fmt: skip


def test_el_sello_de_la_ratificacion_que_no_se_pone_se_dice(monkeypatch, caplog):
    import app.repositories.glosa_repository as gr
    from app.services.texto_fijo_detector import aplicar_texto_fijo_si_corresponde

    def se_cae(*a, **k):
        raise RuntimeError("no se pudo sellar")

    monkeypatch.setattr(gr, "sellar_veredicto_eps", se_cae)
    with caplog.at_level(logging.WARNING):
        clase = aplicar_texto_fijo_si_corresponde(_ratificada())
    assert clase and clase["tipo"] == "RATIFICADA"
    assert "[TEXTO-FIJO] GL-7: no se pudo anotar que la entidad ratificó" in caplog.text


def test_el_codigo_del_texto_fijo_que_no_se_pone_se_dice(monkeypatch, caplog):
    from app.services import texto_fijo_detector as tf

    monkeypatch.setattr(tf, "CODIGO_DEL_TEXTO_FIJO", {})
    g = _ratificada()
    with caplog.at_level(logging.WARNING):
        tf.aplicar_texto_fijo_si_corresponde(g)
    assert g.codigo_respuesta == ""
    assert "[TEXTO-FIJO] GL-7: no se pudo poner el código de respuesta" in caplog.text
