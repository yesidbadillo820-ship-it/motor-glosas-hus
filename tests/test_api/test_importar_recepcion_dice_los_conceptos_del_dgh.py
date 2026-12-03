"""«Importar recepción» dice la verdad cuando el archivo trae solo conceptos del DGH (02-12-2026).

LO QUE PASÓ. La exportación del DGH de una sola factura (hoja
«CRRPRECEPCIONOBJECION») trae los conceptos de una glosa que ya está en el motor,
y ninguna glosa nueva. La importación los pegaba bien, pero la página solo cuenta
glosas: decía «⚠ Importación procesada — 0 glosas detectadas · No se leyó ninguna
fila del archivo», y en «Importaciones recientes», «✗ sin glosas: revise el
archivo… vuelva a subirlo». Subirlo otra vez repetía los conceptos (lo arregla
`tests/test_services/test_conceptos_del_dgh_sin_oid.py`). Le pasó a Yesid con
HUS0000577354 y HUS0000576726 (FAMISANAR).

Aquí se cuida lo que pinta la página: el historial trae los conceptos de la
importación sin glosas (`conceptos_del_dgh`), y el JavaScript de verdad de
static/importar-recepcion.html se corre con Node.
"""

from __future__ import annotations

import asyncio
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from app.models.db import ImportacionRecepcionRecord
from app.services import lotes_recepcion
from app.services.recepcion_service import RecepcionService
from tests.test_api.test_recepcion_la_pagina_no_promete_lo_que_no_hace import (  # noqa: F401 — fixtures
    Session,
    _historial,
    _im,
    _importacion,
    _pintar,
    _registro_limpio,
)
from tests.test_services.test_conceptos_del_dgh_sin_oid import (
    CONCEPTOS,
    FACTURA,
    _del_dgh,
    _lista,
)

PAGINA = (Path(__file__).resolve().parents[2] / "static" / "importar-recepcion.html").read_text(
    encoding="utf-8"
)


def _subir_en_segundo_plano(Session, monkeypatch, tmp_path, rec_id: int, contenido: bytes):  # noqa: F811
    """Lo mismo que hace el botón «Subir»: la importación corre en segundo plano."""
    import app.database as dbmod
    import app.services.email_service as es
    from app.api.routers import glosas as router_glosas

    monkeypatch.setenv("SOPORTES_ROOT", str(tmp_path))
    monkeypatch.setattr(dbmod, "SessionLocal", Session)

    async def _sin_correo(*a, **k):
        return 0

    monkeypatch.setattr(es, "enviar_resumen_importacion_recepcion", _sin_correo)
    s = Session()
    s.add(_importacion([], rec_id=rec_id, estado="PROCESANDO"))
    s.commit()
    s.close()
    asyncio.run(
        router_glosas._procesar_recepcion_bg(rec_id, contenido, "a@hus.com", "AUDITOR", 1, "r")
    )


def _con_la_glosa(Session):  # noqa: F811
    """La lista de Cartera ya subida: la glosa existe, sin conceptos."""
    s = Session()
    try:
        r = RecepcionService(s).procesar_excel(_lista())
        assert r.creadas == 1, r.errores
    finally:
        s.close()


# ─────────────────────────────── El historial ───────────────────────────────


class TestElHistorialDiceLosConceptos:
    def test_la_importacion_sin_glosas_trae_sus_conceptos(self, Session, monkeypatch, tmp_path):  # noqa: F811
        _con_la_glosa(Session)
        _subir_en_segundo_plano(Session, monkeypatch, tmp_path, 50, _del_dgh())

        s = Session()
        assert s.get(ImportacionRecepcionRecord, 50).estado == lotes_recepcion.SIN_GLOSAS
        s.close()
        imp = _historial(Session)[50]
        assert imp["conceptos_del_dgh"] == {
            "nuevos": len(CONCEPTOS),
            "ya_estaban": 0,
            "sin_glosa": 0,
            "facturas": [FACTURA],
            "facturas_total": 1,
        }

    def test_al_subirla_otra_vez_dice_que_ya_estaban(self, Session, monkeypatch, tmp_path):  # noqa: F811
        _con_la_glosa(Session)
        _subir_en_segundo_plano(Session, monkeypatch, tmp_path, 50, _del_dgh())
        _subir_en_segundo_plano(Session, monkeypatch, tmp_path, 51, _del_dgh())
        imp = _historial(Session)[51]
        assert imp["conceptos_del_dgh"]["nuevos"] == 0
        assert imp["conceptos_del_dgh"]["ya_estaban"] == len(CONCEPTOS)

    def test_sin_la_glosa_dice_cuantos_quedaron_sin_ella(self, Session, monkeypatch, tmp_path):  # noqa: F811
        _subir_en_segundo_plano(Session, monkeypatch, tmp_path, 52, _del_dgh())
        imp = _historial(Session)[52]
        assert imp["conceptos_del_dgh"]["sin_glosa"] == len(CONCEPTOS)
        assert imp["conceptos_del_dgh"]["nuevos"] == 0

    def test_un_excel_ilegible_no_trae_conceptos(self, Session, monkeypatch, tmp_path):  # noqa: F811
        """Lo de siempre no cambia: un archivo dañado sigue diciendo por qué."""
        _subir_en_segundo_plano(Session, monkeypatch, tmp_path, 53, b"esto no es un excel")
        imp = _historial(Session)[53]
        assert imp["conceptos_del_dgh"] is None
        assert "inválido" in (imp["motivo_sin_glosas"] or "")


class TestConceptosDelResumen:
    def test_sin_conceptos_es_none(self):
        assert lotes_recepcion.conceptos_del_dgh({}) is None
        assert lotes_recepcion.conceptos_del_dgh({"conceptos_creados": 0}) is None
        assert lotes_recepcion.conceptos_del_dgh(None) is None  # type: ignore[arg-type]

    def test_un_resumen_viejo_sin_las_cuentas_nuevas_igual_se_lee(self):
        """Los resúmenes de antes del 02-12 no traen `conceptos_facturas` ni el total
        de huérfanos: se cuenta la lista que sí traen."""
        c = lotes_recepcion.conceptos_del_dgh(
            {"conceptos_creados": 3, "conceptos_huerfanos": [{"factura": "X"}]}
        )
        assert c == {
            "nuevos": 3,
            "ya_estaban": 0,
            "sin_glosa": 1,
            "facturas": [],
            "facturas_total": 0,
        }


# ─────────────────────── La lista «Importaciones recientes» ───────────────────────


def _sin_glosas(**kw) -> dict:
    return _im(
        id=60,
        estado="SIN_GLOSAS",
        total_glosas=0,
        dictamenes_pendientes=0,
        sin_respuesta=0,
        por_retomar=0,
        retomar_minutos_aprox=0,
        **kw,
    )


class TestLaListaNoMandaASubirloOtraVez:
    def test_con_conceptos_dice_cuantos_y_no_dice_sin_glosas(self):
        html = _pintar(
            [
                _sin_glosas(
                    conceptos_del_dgh={
                        "nuevos": 7,
                        "ya_estaban": 0,
                        "sin_glosa": 0,
                        "facturas": ["HUS0000900354"],
                        "facturas_total": 1,
                    }
                )
            ]
        )
        assert "✓ conceptos del DGH: 7 nuevos" in html
        assert "sin glosas" not in html
        assert "vuelva a subirlo" not in html
        assert "no hace falta volver a subirlo" in html
        assert "HUS0000900354" in html

    def test_la_segunda_vez_dice_que_ya_estaban(self):
        html = _pintar(
            [_sin_glosas(conceptos_del_dgh={"nuevos": 0, "ya_estaban": 7, "sin_glosa": 0})]
        )
        assert "✓ conceptos del DGH: 0 nuevos, 7 ya estaban" in html

    def test_sin_su_glosa_lo_dice_en_ambar(self):
        html = _pintar(
            [_sin_glosas(conceptos_del_dgh={"nuevos": 0, "ya_estaban": 0, "sin_glosa": 7})]
        )
        assert "⚠ conceptos sin su glosa" in html
        assert "Suba primero la lista de Cartera" in html
        assert "sin glosas: revise el archivo" not in html

    def test_sin_conceptos_sigue_diciendo_sin_glosas(self):
        html = _pintar([_sin_glosas(motivo_sin_glosas="Archivo Excel inválido")])
        assert "sin glosas" in html

    def test_la_factura_no_entra_como_html(self):
        html = _pintar(
            [
                _sin_glosas(
                    conceptos_del_dgh={
                        "nuevos": 1,
                        "ya_estaban": 0,
                        "sin_glosa": 0,
                        "facturas": ['<img src=x onerror="alert(1)">'],
                    }
                )
            ]
        )
        assert "<img" not in html


# ─────────────────────── El resultado, al terminar de subir ───────────────────────


def _funcion(nombre: str) -> str:
    i = PAGINA.index(f"function {nombre}(")
    return PAGINA[i : PAGINA.index("\n}\n", i) + 3]


def _aviso(resumen: dict) -> str:
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    guion = (
        _funcion("esc")
        + _funcion("htmlConceptosDelDgh")
        + f"process.stdout.write(JSON.stringify(htmlConceptosDelDgh({json.dumps(resumen)})));"
    )
    r = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=60, encoding="utf-8"
    )
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


class TestElResultadoDiceLaVerdad:
    def _resumenes(self, Session):  # noqa: F811
        """Los resúmenes de verdad de subir la exportación dos veces."""
        _con_la_glosa(Session)
        s = Session()
        try:
            primero = RecepcionService(s).procesar_excel(_del_dgh()).to_dict()
            segundo = RecepcionService(s).procesar_excel(_del_dgh()).to_dict()
        finally:
            s.close()
        return primero, segundo

    def test_la_primera_vez_dice_la_factura_y_cuantos_entraron(self, Session):  # noqa: F811
        primero, _ = self._resumenes(Session)
        html = _aviso(primero)
        assert html.startswith('<div id="warn-cero"')
        assert f"la factura {FACTURA}, que ya estaba en el motor" in html
        assert f"{len(CONCEPTOS)} conceptos nuevos" in html
        assert "No hace falta volver a subirlo" in html
        assert "No se leyó ninguna fila" not in html

    def test_la_segunda_vez_dice_que_no_se_repitieron(self, Session):  # noqa: F811
        _, segundo = self._resumenes(Session)
        html = _aviso(segundo)
        assert f"{len(CONCEPTOS)} ya estaban: se actualizaron, no se repitieron." in html
        assert "conceptos nuevos" not in html

    def test_sin_la_glosa_lo_dice_y_dice_que_hacer(self, Session):  # noqa: F811
        s = Session()
        try:
            resumen = RecepcionService(s).procesar_excel(_del_dgh()).to_dict()
        finally:
            s.close()
        html = _aviso(resumen)
        assert f"{len(CONCEPTOS)} conceptos no encontraron su glosa" in html
        assert "Suba primero la lista de Cartera" in html
        assert "--sds-amber" in html

    def test_sin_conceptos_no_pinta_nada(self):
        assert _aviso({"total": 0, "conceptos_creados": 0}) == ""

    def test_las_facturas_no_entran_como_html(self):
        html = _aviso(
            {
                "conceptos_creados": 1,
                "conceptos_facturas": ["<b>X</b>", "<i>Y</i>"],
                "conceptos_facturas_total": 2,
            }
        )
        assert "<b>X</b>" not in html and "&lt;b&gt;X&lt;/b&gt;" in html
        assert "2 facturas que ya estaban en el motor" in html

    def test_va_antes_del_aviso_de_archivo_ilegible(self):
        """El aviso de «0 glosas detectadas» sigue para el archivo que de verdad no
        se pudo leer, pero ya no le gana al de los conceptos."""
        i = PAGINA.index("function mostrarResultado(d){")
        cuerpo = PAGINA[i : PAGINA.index("\n}\n", i)]
        assert "totalNum === 0 && duplicadas > 0" in cuerpo
        assert (
            cuerpo.index("totalNum === 0 && duplicadas > 0")
            < cuerpo.index("totalNum === 0 && htmlConceptosDelDgh(d)")
            < cuerpo.index("0 glosas detectadas")
        )

    def test_usa_los_colores_del_sistema_de_diseno(self):
        css = (Path(__file__).resolve().parents[2] / "static" / "sinac-ds.css").read_text(
            encoding="utf-8"
        )
        aviso = _funcion("htmlConceptosDelDgh")
        for token in ("--sds-success", "--sds-success-bg", "--sds-amber", "--sds-amber-bg"):
            assert f"var({token}," in aviso and f"{token}:" in css
