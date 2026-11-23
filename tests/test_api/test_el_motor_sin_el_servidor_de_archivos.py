"""Cuando el motor no alcanza el servidor de archivos, lo dice (18-11-2026).

Lo que mandó Yesid ese día, a la 1:24 de la tarde, en tres fotos:

- «Soportes»: «El motor tuvo un error inesperado y no terminó lo que pidió…
  GET /soportes-auto/stats»;
- «Contratos y tarifas»: «El motor no alcanza la carpeta de contratos del
  servidor de cartera. Windows contestó: El nombre de la cuenta destino es
  incorrecto»;
- la ficha de una glosa, en «Los soportes que necesita esta glosa»: «No se pudo
  consultar el índice de soportes: [WinError 1396] El nombre de la cuenta
  destino es incorrecto», con la ruta del servidor entre comillas.

Las tres eran lo mismo: el PC del motor había perdido la entrada a `\\\\Prime`.
Solo una lo decía bien. Las otras dos se caían porque `Path.exists()` lanza con
ese error en vez de contestar «no» (`tests/test_core/test_carpetas_del_servidor.py`).

Aquí se pone un servidor de mentira, se arma el índice y después se le quita la
entrada, como pasó. Lo que se cuida:

- ninguna pantalla se cae ni muestra el error crudo;
- todas dicen lo mismo: que el motor no alcanza el servidor y lo que contestó
  Windows;
- lo que el motor ya conocía se sigue viendo (el índice se guarda en el motor),
  y no se dice «no hay» de lo que no se pudo mirar;
- un análisis que no pudo abrir los soportes se lo dice al gestor.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.services import bandeja_glosas
from app.services import soportes_autodiscovery_service as svc
from tests._servidor_caido import MENSAJE, SERVIDOR, error_de_windows, tumbar_el_servidor
from tests.test_api.test_el_indexador_no_pide_que_lo_reinicien import REAL, _seccion
from tests.test_api.test_errores_para_el_auditor import cliente  # noqa: F401 — fixture
from tests.test_api.test_la_ia_lee_lo_que_exige_la_causal import (  # noqa: F401 — fixture
    expediente_en_el_share,
)
from tests.test_api.test_lo_subido_a_mano_no_va_al_servidor import (  # noqa: F401 — fixtures
    carpetas,
    db_session,
    gestor,
)

FACTURA = "HUS900001"
ARCHIVO = "FEV_900006037_HUS900001.pdf"
WINDOWS = f"Windows contestó: {MENSAJE}."
# Lo que salía crudo y no debe volver a ninguna pantalla.
CRUDO = ("WinError", "Errno", "1396", "\\\\\\\\")


def _sin_lo_crudo(texto: str, carpetas=None) -> None:  # noqa: F811
    for trozo in CRUDO:
        assert trozo not in texto, (trozo, texto)
    if carpetas:
        assert str(carpetas["servidor"]) not in texto, texto


@pytest.fixture
def indice(carpetas):  # noqa: F811
    """El índice ya recorrió el servidor, como cada madrugada."""
    idx = svc.get_indexer()
    idx.rebuild()
    assert len(idx.lookup(FACTURA)) == 1
    return idx


@pytest.fixture
def sin_servidor(indice, carpetas, monkeypatch):  # noqa: F811
    """El PC del motor pierde la entrada al servidor, con el índice ya armado."""
    tumbar_el_servidor(monkeypatch, carpetas["servidor"])
    return indice


# ─── El índice de soportes ───────────────────────────────────────────────────


class TestElIndice:
    def test_el_estado_no_se_cae_y_dice_por_que(self, sin_servidor):
        """Era la causa de «Soportes» y de la ficha: `stats()` lanzaba."""
        s = sin_servidor.stats()
        assert s["raiz_existe"] is False
        assert s["raiz_motivo"] == WINDOWS
        assert s["facturas_indexadas"] == 1, "lo que ya conocía sigue ahí"

    def test_con_el_servidor_bien_no_hay_motivo(self, indice):
        s = indice.stats()
        assert s["raiz_existe"] is True and s["raiz_motivo"] == ""

    def test_lo_que_ya_conocia_se_sigue_encontrando(self, sin_servidor):
        assert [s["nombre_archivo"] for s in sin_servidor.lookup(FACTURA)] == [ARCHIVO]
        assert sin_servidor.buscar("900001")[0]["archivos_count"] == 1

    def test_volver_a_recorrerlo_no_se_cae_ni_borra_lo_que_habia(self, sin_servidor):
        """Antes lanzaba sin anotar por qué. Ahora deja el índice como estaba y
        dice qué pasó, con lo que contestó Windows."""
        antes = sin_servidor.stats()["construido_en_epoch"]
        resultado = sin_servidor.rebuild()
        assert resultado["facturas_indexadas"] == 1
        assert resultado["construido_en_epoch"] == antes, "no se da por recorrido"
        error = resultado["ultimo_error"]
        assert error.startswith("El motor no alcanza la carpeta de soportes: ")
        assert error.endswith(WINDOWS)
        assert len(sin_servidor.lookup(FACTURA)) == 1

    def test_con_el_indice_frio_la_consulta_tampoco_se_cae(self, sin_servidor):
        """Pasadas las horas el índice se vuelve a recorrer al consultarlo: con
        el servidor caído se contesta con el de antes."""
        sin_servidor._construido_en = 1.0  # hace años: está frío
        assert len(sin_servidor.lookup(FACTURA)) == 1
        assert sin_servidor.buscar("900001")

    def test_cuando_vuelve_el_servidor_se_recorre_y_se_quita_el_aviso(self, indice, carpetas):  # noqa: F811
        with pytest.MonkeyPatch.context() as mp:
            tumbar_el_servidor(mp, carpetas["servidor"])
            assert indice.rebuild()["ultimo_error"]
        resultado = indice.rebuild()
        assert resultado["ultimo_error"] is None and resultado["raiz_existe"] is True

    def test_la_carpeta_que_no_existe_se_dice_como_siempre(self, tmp_path):
        """Sin nada de red de por medio, el aviso no cambia."""
        idx = svc.SoportesIndexer(raiz=str(tmp_path / "soportes"))
        (tmp_path / "soportes").rmdir()
        resultado = idx.rebuild()
        assert resultado["ultimo_error"] == (
            f"El motor no alcanza la carpeta de soportes: {tmp_path / 'soportes'}"
        )
        assert resultado["raiz_existe"] is False and resultado["raiz_motivo"] == ""

    def test_sin_permiso_lo_dice_en_claro(self, indice, carpetas, monkeypatch):  # noqa: F811
        tumbar_el_servidor(
            monkeypatch,
            carpetas["servidor"],
            codigo=5,
            mensaje="Acceso denegado",
            clase=PermissionError,
            errno=13,
        )
        assert indice.stats()["raiz_motivo"] == (
            "La cuenta con la que corre el motor no tiene permiso sobre esa carpeta."
        )


# ─── Las direcciones de «Soportes» ───────────────────────────────────────────


class TestLasRutasDeSoportes:
    def test_el_estado_contesta_en_vez_de_error_inesperado(self, gestor, sin_servidor):  # noqa: F811
        r = gestor.get("/soportes-auto/stats")
        assert r.status_code == 200, r.text
        s = r.json()
        assert s["raiz_existe"] is False and s["raiz_motivo"] == WINDOWS
        assert s["facturas_indexadas"] == 1

    def test_sin_sesion_dice_que_hay_problema_y_nada_mas(self, sin_servidor, carpetas):  # noqa: F811
        """Antes era un error 500. Y sigue sin decirle a cualquiera la ruta ni
        lo que contestó Windows."""
        from app.main import app

        with TestClient(app) as c:
            r = c.get("/soportes-auto/healthz")
        assert r.status_code == 503
        assert r.json()["detail"] == {
            "status": "degraded",
            "razones_degradacion": ["carpeta_no_accesible"],
        }
        assert MENSAJE not in r.text and "radicacion_2026" not in r.text

    def test_los_soportes_de_la_factura_se_siguen_listando(self, gestor, sin_servidor):  # noqa: F811
        r = gestor.get(f"/soportes-auto/factura/{FACTURA}")
        assert r.status_code == 200, r.text
        assert r.json()["total"] == 1

    def test_el_buscador_sigue_con_lo_que_conocia(self, gestor, sin_servidor):  # noqa: F811
        r = gestor.get("/soportes-auto/buscar", params={"q": "900001"})
        assert r.status_code == 200 and r.json()["total"] == 1

    def test_abrir_un_soporte_dice_que_no_alcanza_el_servidor(self, gestor, sin_servidor, carpetas):  # noqa: F811
        """«No alcanzo el servidor» no es «el archivo ya no está»."""
        r = gestor.get("/soportes-auto/archivo", params={"factura": FACTURA, "nombre": ARCHIVO})
        assert r.status_code == 424, r.text
        detalle = r.json()["detail"]
        assert detalle.startswith("El motor no alcanza el servidor de soportes en este momento")
        assert "no puede abrir el archivo" in detalle and detalle.endswith(WINDOWS)
        _sin_lo_crudo(detalle, carpetas)

    def test_el_archivo_que_de_verdad_ya_no_esta_sigue_diciendo_eso(self, gestor, indice, carpetas):  # noqa: F811
        next(carpetas["servidor"].rglob(ARCHIVO)).unlink()
        r = gestor.get("/soportes-auto/archivo", params={"factura": FACTURA, "nombre": ARCHIVO})
        assert r.status_code == 404
        assert r.json()["detail"] == "El archivo ya no está en la ruta que conocía el índice."

    def test_con_el_servidor_bien_el_archivo_abre(self, gestor, indice):  # noqa: F811
        r = gestor.get("/soportes-auto/archivo", params={"factura": FACTURA, "nombre": ARCHIVO})
        assert r.status_code == 200 and r.content.startswith(b"%PDF")


# ─── La ficha de la glosa, en la bandeja ─────────────────────────────────────


class TestLaFichaDeLaBandeja:
    def test_muestra_los_soportes_que_ya_conocia_y_avisa(self, sin_servidor, carpetas):  # noqa: F811
        """Antes: «No se pudo consultar el índice de soportes: [WinError 1396]…»
        y ningún soporte. El índice sí los tenía: lo que se caía era el estado."""
        d = bandeja_glosas.soportes_de(FACTURA)
        assert [s["nombre"] for s in d["soportes"]] == [ARCHIVO]
        assert d["motivo"] is None
        aviso = d["sin_servidor"]
        assert aviso.startswith("El motor no alcanza el servidor de soportes en este momento.")
        assert WINDOWS in aviso
        assert "los archivos no se pueden abrir hasta que vuelva" in aviso
        _sin_lo_crudo(aviso, carpetas)

    def test_no_dice_que_no_hay_de_lo_que_no_pudo_mirar(self, sin_servidor):
        d = bandeja_glosas.soportes_de("HUS777777")
        assert d["soportes"] == []
        assert d["motivo"] == "En lo que el motor ya conocía no hay soportes de esta factura."
        assert d["sin_servidor"]

    def test_con_el_servidor_bien_todo_sigue_igual(self, indice):
        d = bandeja_glosas.soportes_de(FACTURA)
        assert d["sin_servidor"] is None and len(d["soportes"]) == 1
        vacia = bandeja_glosas.soportes_de("HUS777777")
        assert vacia["motivo"] == "No hay soportes de esta factura en el servidor de radicación."
        assert vacia["sin_servidor"] is None

    def test_sin_factura_no_hay_aviso(self):
        assert bandeja_glosas.soportes_de("")["sin_servidor"] is None

    def test_si_el_indice_mismo_se_cae_se_dice_en_palabras(self, monkeypatch):
        """El aviso crudo que vio Yesid, si volviera a pasar por otro lado."""

        def falla():
            raise error_de_windows(SERVIDOR)

        monkeypatch.setattr(svc, "get_indexer", falla)
        d = bandeja_glosas.soportes_de(FACTURA)
        assert d["motivo"] == f"No se pudo consultar el índice de soportes. {WINDOWS}"
        _sin_lo_crudo(d["motivo"])
        assert "Prime" not in d["motivo"]

    def test_un_error_que_no_es_del_servidor_no_muestra_su_detalle(self, monkeypatch):
        def falla():
            raise RuntimeError("database is locked")

        monkeypatch.setattr(svc, "get_indexer", falla)
        motivo = bandeja_glosas.soportes_de(FACTURA)["motivo"]
        assert motivo == (
            "No se pudo consultar el índice de soportes. El detalle quedó en el registro del motor."
        )

    def test_el_aviso_sale_del_estado_del_indice(self):
        assert bandeja_glosas.aviso_sin_servidor({}) is None
        assert bandeja_glosas.aviso_sin_servidor({"raiz_existe": True}) is None
        sin_motivo = bandeja_glosas.aviso_sin_servidor({"raiz_existe": False})
        assert sin_motivo.startswith("El motor no alcanza el servidor de soportes en este momento.")
        assert "Windows" not in sin_motivo

    def test_la_ruta_de_la_ficha_lo_entrega(self):
        from app.api.routers.bandeja_glosas import SoportesOut

        assert "sin_servidor" in SoportesOut.model_fields
        assert SoportesOut(soportes=[]).sin_servidor is None
        assert SoportesOut(soportes=[], sin_servidor="aviso").sin_servidor == "aviso"


# ─── Diagnóstico ─────────────────────────────────────────────────────────────


class TestDiagnostico:
    CAIDO = {
        **REAL,
        "construyendo": False,
        "construido_hace_seg": 3600,
        "raiz_existe": False,
        "raiz_motivo": WINDOWS,
    }

    def test_la_tarjeta_del_indice_ya_no_queda_en_verde(self, monkeypatch):
        """Con el índice guardado al día, decía «44671 facturas… hace 1,0
        horas» y nada del servidor."""
        s = _seccion(monkeypatch, self.CAIDO)
        assert s["estado"] == "error"
        assert s["mensaje"].startswith("El motor no alcanza el servidor de soportes (")
        assert WINDOWS in s["mensaje"] and "44671" in s["mensaje"]
        assert "los análisis salen sin leerlos" in s["mensaje"]
        assert s["mensaje"].endswith("Avise a sistemas.")

    def test_con_el_servidor_bien_sigue_en_verde(self, monkeypatch):
        s = _seccion(monkeypatch, {**self.CAIDO, "raiz_existe": True, "raiz_motivo": ""})
        assert s["estado"] == "ok" and "no alcanza" not in s["mensaje"]

    def test_el_indice_vacio_sigue_explicando_como_configurarlo(self, monkeypatch):
        """Sin carpeta configurada no hay servidor que se haya caído."""
        s = _seccion(monkeypatch, {**self.CAIDO, "facturas_indexadas": 0})
        assert s["estado"] == "warning" and "soportes_root.txt" in s["mensaje"]


# ─── «Contratos y tarifas», que ya lo decía bien ─────────────────────────────


class TestContratosSigueDiciendoLoMismo:
    """Ahora usa la misma función que las demás (`carpetas_del_servidor.motivo`).
    El aviso que Yesid vio en pantalla no cambia ni una letra."""

    def _aviso(self, error=None) -> str:
        from pathlib import Path

        from app.services.contratos_share import _no_se_alcanza

        return _no_se_alcanza(Path("contratos"), error)["aviso"]

    def test_el_aviso_del_18_11_letra_por_letra(self):
        assert self._aviso(error_de_windows("\\\\Prime\\servidor_cartera_glosas")) == (
            "El motor no alcanza la carpeta de contratos del servidor de cartera. "
            "Windows contestó: El nombre de la cuenta destino es incorrecto. "
            "Revise que el PC del motor tenga acceso a \\\\Prime\\servidor_cartera_glosas "
            "y oprima «Volver a leer el share»."
        )

    def test_sin_permiso(self):
        aviso = self._aviso(PermissionError(13, "Acceso denegado", "x"))
        assert " La cuenta con la que corre el motor no tiene permiso sobre esa carpeta. " in aviso

    def test_la_carpeta_que_no_existe_no_agrega_nada(self):
        base = (
            "El motor no alcanza la carpeta de contratos del servidor de cartera. Revise que el PC"
        )
        assert self._aviso(FileNotFoundError(2, "No such file", "x")).startswith(base)
        assert self._aviso(None).startswith(base)


# ─── El error que ninguna ruta atajó ─────────────────────────────────────────


class TestElErrorSinAtajar:
    """El seguro general: si en otra pantalla queda una lectura del servidor sin
    atajar, el aviso dice que es el servidor y no «error inesperado»."""

    def test_el_texto_dice_que_es_el_servidor(self):
        from app.core.errores_para_el_auditor import respuesta_de_error_no_previsto

        codigo, texto = respuesta_de_error_no_previsto(
            "GET", "/soportes-auto/stats", error_de_windows(SERVIDOR + "ENTIDAD\\HEV_HUS1.pdf")
        )
        assert codigo == 424
        assert texto.startswith("El motor no pudo abrir una carpeta o un archivo del servidor")
        assert WINDOWS in texto and "GET /soportes-auto/stats" in texto and "Hora: " in texto
        assert "error inesperado" not in texto
        _sin_lo_crudo(texto)
        assert "Prime" not in texto and "ENTIDAD" not in texto and "HUS1" not in texto

    def test_lo_demas_sigue_como_error_inesperado(self):
        from app.core.errores_para_el_auditor import respuesta_de_error_no_previsto

        codigo, texto = respuesta_de_error_no_previsto("POST", "/x", RuntimeError("locked"))
        assert codigo == 500 and "error inesperado" in texto and "POST /x" in texto
        # Un archivo del disco del propio PC no es «el servidor».
        local = OSError(28, "No queda espacio", "C:\\motor-glosas\\repo\\data\\x.json")
        assert respuesta_de_error_no_previsto("POST", "/x", local)[0] == 500

    def test_no_es_un_codigo_que_la_pagina_tome_por_motor_caido(self):
        """Con 502, 503 o 504 la página vieja cree que el motor se está
        reiniciando y reintenta el análisis hasta tres minutos; con cualquier
        5xx la nueva muestra un aviso genérico y esconde este."""
        from app.core.errores_para_el_auditor import CODIGO_SIN_SERVIDOR

        assert 400 <= CODIGO_SIN_SERVIDOR < 500
        assert CODIGO_SIN_SERVIDOR not in (401, 403, 404, 422, 428, 429)

    def test_una_ruta_cualquiera_que_se_caiga_por_el_servidor(self, cliente, monkeypatch):  # noqa: F811
        from app.api.routers import glosas_adres

        def falla(*a, **k):
            raise error_de_windows(SERVIDOR + "ADRES\\paquete.xlsx")

        monkeypatch.setattr(glosas_adres.svc, "responder_en_lote", falla)
        r = TestClient(cliente, raise_server_exceptions=False).post(
            "/glosas-adres/glosas/respuesta-en-lote",
            json={"glosa_ids": [1], "observacion_tecnico": "ok"},
        )
        assert r.status_code == 424
        assert r.headers["content-type"].startswith("application/json")
        detalle = r.json()["detail"]
        assert "servidor del hospital" in detalle and WINDOWS in detalle
        assert "POST /glosas-adres/glosas/respuesta-en-lote" in detalle
        _sin_lo_crudo(detalle)
        assert "Prime" not in detalle and "paquete.xlsx" not in detalle

    def test_lo_que_corre_por_detras_usa_el_mismo_texto(self):
        """`por_detras.py` arma su respuesta con la misma función."""
        from pathlib import Path

        fuente = Path("app/core/por_detras.py").read_text(encoding="utf-8")
        assert "respuesta_de_error_no_previsto(trabajo.metodo, trabajo.ruta, e)" in fuente
        assert "texto_de_error_inesperado" not in fuente


# ─── El análisis de una glosa ────────────────────────────────────────────────


class TestElAnalisisLeAvisaAlGestor:
    """Con el servidor caído el análisis seguía saliendo, sin la historia
    clínica, y lo único que quedaba era un renglón en el registro del motor."""

    @pytest.mark.asyncio
    async def test_dice_cuantos_soportes_no_pudo_abrir_y_por_que(
        self,
        expediente_en_el_share,  # noqa: F811
        monkeypatch,
        tmp_path,
    ):
        from app.api.routers.analizar import _extraer_soportes_del_servidor
        from tests.test_api import test_la_ia_lee_lo_que_exige_la_causal as base

        tumbar_el_servidor(monkeypatch, tmp_path)
        avisos: list[str] = []
        contexto = await _extraer_soportes_del_servidor(
            base.FACTURA, "", "t", codigo_glosa="CL0101", avisos=avisos
        )
        assert contexto == "", "no se leyó ninguno"
        assert len(avisos) == 1, "un solo aviso, no uno por archivo"
        aviso = avisos[0]
        assert "soportes de la factura en el servidor de radicación" in aviso
        assert "no lo alcanza en este momento" in aviso and WINDOWS in aviso
        assert "El escrito salió sin leer esos documentos" in aviso
        assert "adjunte los PDF a mano y vuelva a analizar" in aviso
        _sin_lo_crudo(aviso)
        assert str(tmp_path) not in aviso

    @pytest.mark.asyncio
    async def test_con_el_servidor_bien_no_hay_aviso(self, expediente_en_el_share):  # noqa: F811
        from app.api.routers.analizar import _extraer_soportes_del_servidor
        from tests.test_api import test_la_ia_lee_lo_que_exige_la_causal as base

        avisos: list[str] = []
        contexto = await _extraer_soportes_del_servidor(
            base.FACTURA, "", "t", codigo_glosa="CL0101", avisos=avisos
        )
        assert contexto.count("═══ SOPORTE AUTO") == 5 and avisos == []

    @pytest.mark.asyncio
    async def test_el_archivo_que_ya_no_esta_no_dispara_el_aviso(self, monkeypatch, tmp_path):
        """Un archivo que se movió no es el servidor caído: se salta, como antes."""
        from app.api.routers.analizar import _extraer_soportes_del_servidor
        from tests.test_api import test_la_ia_lee_lo_que_exige_la_causal as base

        soportes = base._soportes(tmp_path)
        for s in soportes:
            (tmp_path / s["nombre_archivo"]).unlink()
        base._indice(monkeypatch, soportes)
        avisos: list[str] = []
        assert await _extraer_soportes_del_servidor(base.FACTURA, "", "t", avisos=avisos) == ""
        assert avisos == []

    def test_el_aviso_de_un_solo_documento_lo_nombra(self):
        from app.api.routers.analizar import _aviso_de_lo_que_no_se_alcanzo

        aviso = _aviso_de_lo_que_no_se_alcanzo(["HEV_900006037_HUS1.pdf"], WINDOWS)
        assert "no pudo abrir «HEV_900006037_HUS1.pdf» en el servidor" in aviso
        assert "El escrito salió sin leer ese documento" in aviso
        varios = _aviso_de_lo_que_no_se_alcanzo(["a.pdf", "b.pdf", "c.pdf"], WINDOWS)
        assert "no pudo abrir 3 soportes de la factura" in varios


# ─── El servidor que se cae a mitad del recorrido ────────────────────────────


def _dos_meses(tmp_path, monkeypatch):
    """Un servidor con octubre y noviembre, y su índice ya armado."""
    import os

    monkeypatch.setenv("SOPORTES_INDICE_RUTA", str(tmp_path / "indice.json"))
    raiz = tmp_path / "radicacion_2026"
    for mes, factura in (("10. OCTUBRE 2026", "HUS900001"), ("11. NOVIEMBRE 2026", "HUS900002")):
        carpeta = raiz / f"{mes} - SOPORTES RADICACION" / "EPS FICTICIA" / "ENV-1"
        carpeta.mkdir(parents=True)
        (carpeta / f"HEV_900006037_{factura}.pdf").write_bytes(b"%PDF-1.4 x")
    idx = svc.SoportesIndexer(raiz=str(raiz))
    idx.rebuild()
    assert sorted(idx._indice) == ["900001", "900002"]
    return idx, raiz, os


def _no_dejar_listar(monkeypatch, os, prefijo: str) -> None:
    """La carpeta contesta que existe, pero no se deja listar."""
    real = os.scandir

    def scandir(ruta=".", *a, **k):
        if str(ruta).startswith(prefijo):
            raise error_de_windows(ruta)
        return real(ruta, *a, **k)

    monkeypatch.setattr(os, "scandir", scandir)


class TestElServidorSeCaeAMitadDelRecorrido:
    """Lo que se encontró al revisar el 18-11: una carpeta que no se dejaba
    listar se saltaba en silencio, y el índice nuevo salía sin ella. Si el
    servidor se caía a mitad del recorrido de la madrugada, el motor amanecía sin
    los soportes de esas facturas, sin ningún aviso, y cada escrito decía «no se
    encontró el expediente». «No pude mirar» no es «ya no está»."""

    def test_la_carpeta_que_no_se_dejo_leer_conserva_sus_facturas(self, tmp_path, monkeypatch):
        idx, raiz, os = _dos_meses(tmp_path, monkeypatch)
        with pytest.MonkeyPatch.context() as mp:
            _no_dejar_listar(mp, os, str(raiz / "10. OCTUBRE"))
            resultado = idx.rebuild()
        assert sorted(idx._indice) == ["900001", "900002"], "octubre no se olvida"
        assert resultado["facturas_indexadas"] == 2 and resultado["archivos_indexados"] == 2
        assert resultado["carpetas_no_leidas"] == 1
        assert resultado["ultimo_error"] is None, "el recorrido sí se hizo"

    def test_lo_nuevo_de_las_carpetas_que_si_se_leyeron_entra(self, tmp_path, monkeypatch):
        idx, raiz, os = _dos_meses(tmp_path, monkeypatch)
        nueva = raiz / "11. NOVIEMBRE 2026 - SOPORTES RADICACION" / "EPS FICTICIA" / "ENV-2"
        nueva.mkdir()
        (nueva / "HEV_900006037_HUS900003.pdf").write_bytes(b"%PDF-1.4 x")
        with pytest.MonkeyPatch.context() as mp:
            _no_dejar_listar(mp, os, str(raiz / "10. OCTUBRE"))
            idx.rebuild()
        assert sorted(idx._indice) == ["900001", "900002", "900003"]

    def test_si_ninguna_se_deja_leer_el_indice_no_se_toca_y_se_dice(self, tmp_path, monkeypatch):
        """Antes quedaba vacío, sin error y como recién armado."""
        idx, raiz, os = _dos_meses(tmp_path, monkeypatch)
        antes = idx.stats()
        with pytest.MonkeyPatch.context() as mp:
            _no_dejar_listar(mp, os, str(raiz))
            resultado = idx.rebuild()
        assert sorted(idx._indice) == ["900001", "900002"]
        assert resultado["construido_en_epoch"] == antes["construido_en_epoch"]
        assert resultado["archivos_indexados"] == antes["archivos_indexados"] == 2
        assert resultado["ultimo_error"] == (
            f"El motor no pudo leer la carpeta de soportes: {raiz}. {WINDOWS}"
        )

    def test_cuando_el_servidor_vuelve_lo_que_de_verdad_se_borro_sale(self, tmp_path, monkeypatch):
        """Conservar no es para siempre: en cuanto la carpeta se deja leer, manda
        lo que hay en ella."""
        idx, raiz, os = _dos_meses(tmp_path, monkeypatch)
        with pytest.MonkeyPatch.context() as mp:
            _no_dejar_listar(mp, os, str(raiz / "10. OCTUBRE"))
            idx.rebuild()
        next(raiz.rglob("HEV_900006037_HUS900001.pdf")).unlink()
        resultado = idx.rebuild()
        assert sorted(idx._indice) == ["900002"]
        assert resultado["carpetas_no_leidas"] == 0

    def test_lo_conservado_no_se_relee_si_no_cambio(self, tmp_path, monkeypatch):
        """Se conservan también las huellas: al volver, la carpeta intacta se
        salta como cualquier otra, sin pedirle otra vez cada archivo al servidor."""
        idx, raiz, os = _dos_meses(tmp_path, monkeypatch)
        with pytest.MonkeyPatch.context() as mp:
            _no_dejar_listar(mp, os, str(raiz / "10. OCTUBRE"))
            idx.rebuild()
        resultado = idx.rebuild()
        assert resultado["archivos_escaneados"] == 0, "nada cambió: no se releyó ningún archivo"
        assert sorted(idx._indice) == ["900001", "900002"]

    def test_el_indice_guardado_en_disco_tampoco_pierde_nada(self, tmp_path, monkeypatch):
        """El motor se reinicia varias veces al día y abre con el índice guardado."""
        idx, raiz, os = _dos_meses(tmp_path, monkeypatch)
        with pytest.MonkeyPatch.context() as mp:
            _no_dejar_listar(mp, os, str(raiz / "10. OCTUBRE"))
            idx.rebuild()
        otro = svc.SoportesIndexer(raiz=str(raiz))
        assert sorted(otro._indice) == ["900001", "900002"]

    def test_si_no_alcanza_la_carpeta_las_cuentas_quedan_como_estaban(self, sin_servidor):
        """La pantalla decía «Archivos en el índice: 0» con el índice entero."""
        antes = sin_servidor.stats()["archivos_indexados"]
        assert antes == 1
        assert sin_servidor.rebuild()["archivos_indexados"] == antes
