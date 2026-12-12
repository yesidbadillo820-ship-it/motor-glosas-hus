"""Las rutas que arman un archivo para bajar tienen tope por minuto (Fase 3.4 de la
auditoría, lo que faltó; 11-12-2026).

Yesid auditó el motor el 07-12-2026 (`docs/AUDITORIA_DEL_MOTOR_07122026.md`). El hallazgo
4.8: «Las rutas caras —las que llaman a la IA o generan exportaciones— no tienen tope
propio». El plan, punto 3.4: «Límites por costo en rutas de IA y exportación». La señal de
la sección 7: «Rutas con límite propio: … todas las de IA y exportación». El 07-12 se
pusieron las 13 de IA (`test_las_rutas_de_ia_tienen_tope.py`); las de exportación quedaron
sin tope, y una pestaña en bucle podía tener el motor, que corre en un solo proceso,
armando Excel, PDF y ZIP sin parar.

Desde el 11-12 lo tienen, por persona (`tope_por_minuto`, en `app/core/rate_limit.py`):

- el motor entero, o un informe de muchas entidades: 10 por minuto;
- un paquete de muchos documentos, o una acción que lo arma: 30;
- un documento (el de una glosa, un acta, un oficio): 60, como «Analizar».

Lo propuso Claude: los tres topes y qué ruta va en cuál. Los robots no los alcanzan: el
que más baja, el PDF radicable de cada factura (`tools/radicador_comun.py`), pide uno por
factura, entre los pasos del portal. Las rutas que entregan un archivo ya guardado, los
avisos en vivo y los archivos fijos de la página no llevan tope, y cada una dice por qué en
`EXENTAS`. La guardia de abajo no deja entrar una ruta nueva que entregue un archivo sin su
tope o sin su razón.
"""

from __future__ import annotations

import ast
import functools
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import UsuarioRecord

ROUTERS = Path(__file__).resolve().parents[2] / "app" / "api" / "routers"

TODO_EL_MOTOR = "10/minute"  # el motor entero o un informe de muchas entidades
UN_PAQUETE = "30/minute"  # un paquete de muchos documentos, o una acción que lo arma
UN_DOCUMENTO = "60/minute"  # un documento: el de una glosa, un acta, un oficio

_GUARDADO = "entrega un archivo que ya está guardado: no lo arma en el momento"

#: Cada ruta que arma un archivo, y su tope por minuto.
TOPES = {
    ("admin.py", "admin_exportar_usuarios_csv"): TODO_EL_MOTOR,
    ("admin.py", "admin_snapshot_json"): TODO_EL_MOTOR,
    ("admin.py", "admin_exportar_glosas_csv"): TODO_EL_MOTOR,
    ("admin.py", "admin_reporte_mensual_csv"): TODO_EL_MOTOR,
    ("admin.py", "descargar_backup_db"): TODO_EL_MOTOR,
    ("audit.py", "exportar_audit_excel"): TODO_EL_MOTOR,
    ("audit.py", "exportar_audit_csv"): TODO_EL_MOTOR,
    ("agenda_conciliaciones.py", "exportar"): TODO_EL_MOTOR,
    ("consulta_normativa.py", "exportar_normas"): TODO_EL_MOTOR,
    ("contratos.py", "exportar_contratos_csv"): TODO_EL_MOTOR,
    ("exportar.py", "exportar_formato_dgh"): TODO_EL_MOTOR,
    ("glosas.py", "exportar_json"): TODO_EL_MOTOR,
    ("glosas.py", "exportar_xlsx"): TODO_EL_MOTOR,
    ("glosas.py", "exportar_resumen_eps_csv"): TODO_EL_MOTOR,
    ("glosas_adres.py", "informe_xlsx"): TODO_EL_MOTOR,
    ("informes.py", "informe_de_gestion_excel"): TODO_EL_MOTOR,
    ("plantillas_gold.py", "exportar_plantillas_gold"): TODO_EL_MOTOR,
    ("preauditoria.py", "exportar_consolidado"): TODO_EL_MOTOR,
    ("preauditoria.py", "informe_gestion"): TODO_EL_MOTOR,
    ("entrada_unica.py", "bajar_control_de_envios"): TODO_EL_MOTOR,
    ("radicar_facturas.py", "revisar_excel"): TODO_EL_MOTOR,
    ("informe_radicacion_y.py", "asistente_excel"): TODO_EL_MOTOR,
    ("glosas.py", "exportar_paquete_multi_zip"): UN_PAQUETE,
    ("glosas.py", "descargar_consolidado_de_la_factura"): UN_PAQUETE,
    ("glosas.py", "exportar_pdfs_radicables_zip"): UN_PAQUETE,
    ("glosas.py", "bulk_exportar_csv"): UN_PAQUETE,
    ("glosas.py", "exportar_lote_csv"): UN_PAQUETE,
    ("glosas.py", "descargar_excel_respuesta_recepcion"): UN_PAQUETE,
    ("glosas.py", "descargar_excel_radicable_recepcion"): UN_PAQUETE,
    ("glosas_adres.py", "evidencias_zip"): UN_PAQUETE,
    ("entrada_unica.py", "paquete_para_el_pc"): UN_PAQUETE,
    ("informe_radicacion_y.py", "paquete_informe"): UN_PAQUETE,
    ("informe_radicacion_y.py", "paquete_todo"): UN_PAQUETE,
    ("radicacion.py", "marcar_radicadas_de_la_entidad"): UN_PAQUETE,
    ("automatizaciones.py", "ejecutar_automatizacion"): UN_PAQUETE,
    ("salud_total.py", "procesar_glosas"): UN_PAQUETE,
    ("validador_adres.py", "buscar_autorizaciones"): UN_PAQUETE,
    ("dictamen_pdf.py", "descargar_pdf_dictamen"): UN_DOCUMENTO,
    ("glosas.py", "carpeta_del_gi"): UN_DOCUMENTO,
    ("glosas.py", "archivo_de_salud_total"): UN_DOCUMENTO,
    ("glosas.py", "excel_de_sanitas"): UN_DOCUMENTO,
    ("glosas.py", "descargar_plantilla_masiva"): UN_DOCUMENTO,
    ("glosas.py", "descargar_paquete_evidencia"): UN_DOCUMENTO,
    ("glosas.py", "descargar_dictamen_txt"): UN_DOCUMENTO,
    ("glosas.py", "descargar_dictamen_pdf_radicable"): UN_DOCUMENTO,
    ("glosas.py", "descargar_dictamen_markdown"): UN_DOCUMENTO,
    ("glosas.py", "resumen_pdf_glosa"): UN_DOCUMENTO,
    ("glosas.py", "exportar_evidencia_zip"): UN_DOCUMENTO,
    ("conciliacion.py", "pdf_acta_desacuerdo"): UN_DOCUMENTO,
    ("conciliacion.py", "mesa_descargar"): UN_DOCUMENTO,
    ("conciliacion.py", "mesa_descargar_pdf"): UN_DOCUMENTO,
    ("conciliacion.py", "mesa_descargar_optimizada"): UN_DOCUMENTO,
    ("conciliacion.py", "acta_excel_armar"): UN_DOCUMENTO,
    ("conciliacion.py", "acta_excel_optimizar"): UN_DOCUMENTO,
    ("conciliacion.py", "acta_excel_pdf"): UN_DOCUMENTO,
    ("glosas_adres.py", "evidencia_pdf"): UN_DOCUMENTO,
    ("preauditoria.py", "exportar_oficio_adres"): UN_DOCUMENTO,
    ("preauditoria.py", "descargar_pdf_oficio_devolucion"): UN_DOCUMENTO,
    ("radicacion.py", "pdf_para_el_portal"): UN_DOCUMENTO,
    ("entrada_unica.py", "bajar_reporte"): UN_DOCUMENTO,
    ("objeciones_dgh.py", "descargar_paquete"): UN_DOCUMENTO,
}

#: Las que entregan un archivo y no llevan tope, y por qué.
EXENTAS = {
    ("adjuntos.py", "descargar"): _GUARDADO,
    (
        "analizar.py",
        "masivo_resultado",
    ): "entrega el Excel que el masivo ya armó (el masivo tiene su tope de 6)",
    ("bandeja_glosas.py", "archivo_de_la_norma"): _GUARDADO,
    ("bandeja_glosas.py", "archivo_de_la_respuesta"): _GUARDADO,
    ("conciliacion.py", "mesa_archivo_de_la_respuesta"): _GUARDADO,
    ("conciliacion.py", "mesa_bajar_soporte"): _GUARDADO,
    ("entrada_unica.py", "bajar_el_paquete"): _GUARDADO,
    ("entrada_unica.py", "bajar_un_archivo_del_paquete"): _GUARDADO,
    ("entrada_unica.py", "bajar_los_objeciones"): _GUARDADO,
    ("entrada_unica.py", "bajar_un_archivo_de_los_objeciones"): _GUARDADO,
    ("entrada_unica.py", "bajar_el_masivo"): _GUARDADO,
    ("entrada_unica.py", "bajar_un_archivo_del_masivo"): _GUARDADO,
    ("entrada_unica.py", "bajar_un_archivo_del_gi"): _GUARDADO,
    ("entrada_unica.py", "bajar_evidencia"): _GUARDADO,
    ("entrada_unica.py", "libro_para_el_robot"): _GUARDADO,
    ("entrada_unica.py", "excel_del_gi_para_el_robot"): _GUARDADO,
    ("eventos_live.py", "sse_importar"): "avisos en vivo de la pantalla, no un archivo",
    ("eventos_live.py", "sse_analizar"): "avisos en vivo de la pantalla, no un archivo",
    ("eventos_live.py", "sse_ping"): "avisos en vivo de la pantalla, no un archivo",
    ("informe_radicacion_y.py", "descargar"): _GUARDADO,
    ("informe_radicacion_y.py", "paquete_zip"): _GUARDADO,
    ("informe_radicacion_y.py", "paquete_validacion"): _GUARDADO,
    ("pwa.py", "pwa_manifest"): "archivo fijo de la página",
    ("pwa.py", "pwa_service_worker"): "archivo fijo de la página",
    ("pwa.py", "presentacion_ia"): "archivo fijo de la página",
    ("radicar_facturas.py", "armar_lista"): _GUARDADO,
    ("soportes.py", "descargar_soporte"): _GUARDADO + " (el visor pide varios seguidos)",
    ("validador_adres.py", "descargar_informe"): _GUARDADO,
}

# Lo que delata que una ruta entrega un archivo.
_ENTREGA_UN_ARCHIVO = re.compile(
    r"FileResponse\(|StreamingResponse\(|[\"']Content-Disposition[\"']\s*:|"
    r"application/zip|application/pdf|spreadsheetml|text/csv"
)


@functools.lru_cache(maxsize=1)
def _rutas() -> dict[tuple[str, str], tuple[list[str], str]]:
    """Cada función de ruta: el texto de sus decoradores y el de la función entera (se lee
    una vez por corrida: son más de cien archivos)."""
    salida = {}
    for archivo in sorted(ROUTERS.glob("*.py")):
        fuente = archivo.read_text(encoding="utf-8")
        for nodo in ast.walk(ast.parse(fuente)):
            if not isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            decoradores = [ast.get_source_segment(fuente, d) or "" for d in nodo.decorator_list]
            if not any(re.match(r"router\.(get|post|put|patch|delete)\(", d) for d in decoradores):
                continue
            salida[(archivo.name, nodo.name)] = (
                decoradores,
                ast.get_source_segment(fuente, nodo) or "",
            )
    return salida


def _de_ruta(decoradores: list[str]) -> list[str]:
    return [d for d in decoradores if re.match(r"router\.(get|post|put|patch|delete)\(", d)]


def _tiene_tope(decoradores: list[str]) -> bool:
    return any("tope_por_minuto(" in d or d.startswith("limiter.limit(") for d in decoradores)


class TestCadaExportacionTieneSuTope:
    @pytest.mark.parametrize("ruta, tope", sorted(TOPES.items()))
    def test_tiene_el_tope(self, ruta, tope):
        """El tope va en cada dirección de la ruta (las actas de la mesa tienen dos: .xlsx
        y .xlsm)."""
        rutas = _rutas()
        assert ruta in rutas, f"ya no existe la ruta {ruta}"
        decoradores, _ = rutas[ruta]
        for d in _de_ruta(decoradores):
            assert f'tope_por_minuto("{tope}")' in d, d

    def test_ninguna_ruta_nueva_entrega_un_archivo_sin_tope(self):
        """Si alguien agrega una ruta que entrega un archivo, tiene que llevar su tope (y
        entrar en `TOPES`) o decir en `EXENTAS` por qué no lo lleva."""
        sin_tope = sorted(
            f"{archivo} · {funcion}"
            for (archivo, funcion), (decoradores, texto) in _rutas().items()
            if _ENTREGA_UN_ARCHIVO.search(texto)
            and not _tiene_tope(decoradores)
            and (archivo, funcion) not in EXENTAS
        )
        assert not sin_tope, f"Rutas que entregan un archivo sin tope ni razón: {sin_tope}"

    @pytest.mark.parametrize("ruta", sorted(EXENTAS))
    def test_las_exentas_existen_dicen_por_que_y_no_tienen_tope(self, ruta):
        rutas = _rutas()
        assert ruta in rutas, f"ya no existe la ruta {ruta}: sáquela de EXENTAS"
        assert EXENTAS[ruta].strip()
        decoradores, _ = rutas[ruta]
        assert not _tiene_tope(decoradores), f"{ruta} ya tiene tope: pásela a TOPES"

    def test_las_dos_listas_no_se_cruzan(self):
        assert not set(TOPES) & set(EXENTAS)


@pytest.fixture
def client():
    from app.api.deps import get_usuario_actual
    from app.main import app

    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    usuario = UsuarioRecord(id=7, email="coordinacion@hus.gov.co", rol="COORDINADOR", activo=1)
    app.dependency_overrides[get_db] = lambda: iter([s]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    try:
        with TestClient(app) as c:
            yield c
    finally:
        app.dependency_overrides.clear()
        s.close()
        engine.dispose()


def _veces(client, url: str, n: int) -> list[int]:
    return [client.get(url).status_code for _ in range(n)]


class TestElTopeSiFrena:
    def test_el_undecimo_excel_de_todas_las_glosas_en_un_minuto_ya_no_se_arma(self, client):
        """Exportar todas las glosas a Excel, diez veces por minuto: la undécima responde
        429, dice qué hacer y cuándo volver."""
        estados = _veces(client, "/glosas/exportar-xlsx", 10)
        assert all(e == 200 for e in estados), estados
        r = client.get("/glosas/exportar-xlsx")
        assert r.status_code == 429
        assert r.headers.get("retry-after") == "60"
        assert "Espere un minuto" in r.json()["detail"]

    def test_cada_ruta_lleva_su_propia_cuenta(self, client):
        """Gastar el tope del Excel no frena el NDJSON de las mismas glosas."""
        _veces(client, "/glosas/exportar-xlsx", 11)
        assert client.get("/glosas/exportar-json").status_code == 200

    def test_se_borra_con_el_reset_del_limiter(self, client):
        """Las pruebas borran los topes entre una y otra con `limiter.reset()`
        (`tests/conftest.py`): el de las descargas se borra igual."""
        from app.core.rate_limit import limiter

        _veces(client, "/glosas/exportar-xlsx", 11)
        limiter.reset()
        assert client.get("/glosas/exportar-xlsx").status_code == 200

    def test_con_el_limiter_apagado_no_frena(self, client):
        from app.core.rate_limit import limiter

        antes = limiter.enabled
        limiter.enabled = False
        try:
            assert all(e == 200 for e in _veces(client, "/glosas/exportar-xlsx", 12))
        finally:
            limiter.enabled = antes

    def test_la_plantilla_publica_cuenta_por_la_direccion(self, client):
        """La plantilla del masivo no pide sesión: sin token, cuenta por la dirección, y el
        tope de un documento (60) frena la 61.ª."""
        estados = _veces(client, "/glosas/importar-masiva/plantilla.csv", 61)
        assert all(e == 200 for e in estados[:60]), estados[:60]
        assert estados[60] == 429
