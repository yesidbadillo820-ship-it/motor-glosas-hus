"""El robot de GENESIS desde la cola del motor (P-263, 09-12-2026).

Yesid, 09-12-2026 (G-73): «Se construye, como el de Horus». El robot de consola
(`responder_glosas_genesis.py`) radicó la NG-454-68001 el 25-11 con la NG, el CUV y el
.json dados a mano. Este (`radicar_glosas_genesis.py`) los toma del motor. Lo que se cuida:
- la NG: la busca abriendo el detalle de cada NG pendiente; si la factura sale en dos,
  dos veces en la misma, o en ninguna, no escoge. Tampoco se pierde por el filtro que dejó
  la glosa anterior ni por la lista de a varias páginas;
- el ensayo llena «Gestionar Glosa» y no guarda; la página queda recargada, sin el
  formulario lleno en el Chrome de la persona;
- radicar avisa al motor justo antes de guardar, y nada de lo que falla por los datos
  (el escrito, lo aceptado, el CUV, el valor de GENESIS, los servicios) pasa después;
- después de guardar, si la NG sigue pendiente, queda dudosa.

Con un Chromium de verdad, sobre la copia de GENESIS de las pruebas
(`genesis_de_prueba.html`). Si el equipo no tiene Chromium para Playwright, esas pruebas
se saltan. Las glosas son inventadas, sin pacientes.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import radicar_glosas_genesis as rgg  # noqa: E402
import responder_glosas_genesis as gen  # noqa: E402
from radicador_comun import RequierePersona, SesionNoDisponible  # noqa: E402

COPIA = Path(__file__).resolve().parent / "genesis_de_prueba.html"
ESCRITO = "ESE HUS NO ACEPTA LA GLOSA TA0101 por $ 1.012.500. " + "EL ACUERDO 03 DE 2018. " * 20


def _lanzar(pw):
    for kw in ({}, {"executable_path": "/opt/pw-browsers/chromium"}):
        try:
            return pw.chromium.launch(**kw)
        except Exception:  # noqa: BLE001
            continue
    pytest.skip("este equipo no tiene Chromium para Playwright")


@pytest.fixture
def genesis():
    """Abre la copia de GENESIS con las variantes que se pidan."""
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as pw:
        browser = _lanzar(pw)

        def _abrir(**variantes):
            page = browser.new_page()
            consulta = "&".join(f"{k}={v}" for k, v in variantes.items())
            page.goto(COPIA.as_uri() + (f"?{consulta}" if consulta else ""))
            return page

        yield _abrir
        browser.close()


@pytest.fixture
def archivos(tmp_path):
    """El CUV (resultado del validador), el RIPS y el PDF radicable, como los da el motor."""
    cuv = tmp_path / "ResultadosDoker_HUS574344_1.json"
    cuv.write_text(json.dumps({"CodigoUnicoValidacion": "CUV-DE-PRUEBA-123"}), encoding="utf-8")
    rips = tmp_path / "Rips_HUS574344.json"
    rips.write_text('{"numFactura": "HUS0000574344", "usuarios": []}', encoding="utf-8")
    pdf = tmp_path / "HUS0000574344.pdf"
    pdf.write_bytes(b"%PDF-1.4 de prueba")
    return SimpleNamespace(cuv=cuv, rips=rips, pdf=pdf)


def _fila(archivos, **cambios) -> dict:
    """Lo que el motor le da al robot de una glosa de PROTEGER (`lo_que_lleva_el_robot`)."""
    fila = {
        "radicacion_id": 7,
        "glosa_id": 41,
        "factura": "HUS0000574344",
        "valor_objetado": 1012500.0,
        "renglones": [
            {
                "concepto_id": 1,
                "codigo_glosa": "TA0101",
                "valor_objetado": 1012500.0,
                "valor_aceptado": 0,
                "codigo_respuesta": "RE9901",
                "texto": ESCRITO,
                "motivo": "",
            }
        ],
        "archivos": {"cuv": str(archivos.cuv), "rips": str(archivos.rips), "problema": ""},
    }
    fila.update(cambios)
    return fila


@pytest.fixture
def sin_motor(monkeypatch, tmp_path, archivos):
    """El PDF radicable sin el motor: el que bajaría `bajar_pdf_radicable`."""

    class _Cola:
        def cerrar(self):
            pass

    monkeypatch.setattr(rgg, "_la_cola", lambda: _Cola())
    monkeypatch.setattr(rgg, "bajar_pdf_radicable", lambda cola, gid, fac, carpeta: archivos.pdf)
    monkeypatch.setattr(rgg.radicar, "evidencias", str(tmp_path / "ev"))


@pytest.fixture
def lo_que_quedo_lleno(monkeypatch):
    """Lo que había en el formulario justo antes de que el robot recargue la página."""
    vistos: list[dict] = []
    original = rgg._sin_dejar_nada_lleno

    def mirar(page, evidencias, corta, etapa):
        vistos.append(
            page.evaluate(
                """() => {
                  const t = document.querySelector('textarea[ng-model="x.COMENTARIO"]');
                  const c = document.querySelector('input[ng-model="modalGestion.cuv"]');
                  const v = document.getElementById('Valor_Glosar_IPS_0');
                  return {etapa: null, guardado: window.estado.guardado,
                          observaciones: t ? t.value : null, cuv: c ? c.value : null,
                          valor: v ? v.value : null,
                          abierto: document.getElementById('modalGestion').style.display !== 'none'};
                }"""
            )
            | {"etapa": etapa}
        )
        return original(page, evidencias, corta, etapa)

    monkeypatch.setattr(rgg, "_sin_dejar_nada_lleno", mirar)
    return vistos


# ─── La NG de la factura ────────────────────────────────────────────────


class TestLaNg:
    def test_abre_el_detalle_de_cada_ng_y_la_encuentra(self, genesis):
        page = genesis()
        assert rgg.buscar_la_ng(page, "HUS0000570392") == "NG-456-68001"
        assert rgg.buscar_la_ng(page, "HUS0000574344") == "NG-454-68001"

    def test_la_que_no_esta_va_a_una_persona(self, genesis):
        with pytest.raises(RequierePersona, match="no está en ninguna de las 2 NG"):
            rgg.buscar_la_ng(genesis(), "HUS0000999999")

    def test_dos_glosas_de_la_factura_en_la_misma_ng_no_escoge(self, genesis):
        with pytest.raises(RequierePersona, match="NG-454-68001 la HUS574344 trae 2 glosas"):
            rgg.buscar_la_ng(genesis(dos=1), "HUS0000574344")

    def test_el_filtro_de_la_glosa_anterior_no_la_esconde(self, genesis):
        """Al radicar, el robot deja escrita la NG en «Buscar en la tabla». La siguiente
        factura no se puede perder por eso."""
        page = genesis()
        page.fill('input[ng-model="filtroNotificaciones"]', "NG-456")
        assert page.locator(gen.LISTA_FILAS).count() == 1
        assert rgg.buscar_la_ng(page, "HUS0000574344") == "NG-454-68001"

    def test_la_lista_de_varias_paginas_se_mira_entera(self, genesis):
        """La lista de GENESIS va de a varias por página («limitTo: pageSize»): la NG de
        la segunda página también se encuentra."""
        page = genesis(paginado=1)
        assert page.locator(gen.LISTA_FILAS).count() == 2
        ngs, total = rgg.ngs_pendientes(page)
        assert total == 3 and ngs == ["NG-454-68001", "NG-456-68001", "NG-457-68001"]
        assert rgg.buscar_la_ng(page, "HUS0000580001") == "NG-457-68001"


# ─── El ensayo ──────────────────────────────────────────────────────────


class TestElEnsayo:
    def test_llena_y_no_guarda(self, genesis, archivos, tmp_path, lo_que_quedo_lleno):
        page = genesis()
        assert rgg.ensayar(page, _fila(archivos), tmp_path / "ev", archivos.pdf) == 0
        (lleno,) = lo_que_quedo_lleno
        assert lleno["etapa"] == "ENSAYO" and lleno["abierto"] is True
        assert lleno["guardado"] is None
        assert lleno["observaciones"] == gen.texto_para_genesis(ESCRITO.strip())
        assert "1.012.500 PESOS" in lleno["observaciones"]  # sin el «$» (25-11-2026)
        assert lleno["cuv"] == "CUV-DE-PRUEBA-123" and lleno["valor"] == "0"
        # Recargada: el formulario lleno no queda en el Chrome de la persona.
        assert not page.locator("#modalGestion").is_visible()
        assert page.evaluate("window.estado.guardado") is None
        fotos = [f.name for f in (tmp_path / "ev").glob("*.png")]
        assert any(f.endswith("_ENSAYO.png") for f in fotos), fotos

    def test_lo_que_no_radicaria_lo_dice_y_no_deja_nada_lleno(
        self, genesis, archivos, tmp_path, lo_que_quedo_lleno, caplog
    ):
        caplog.set_level("INFO", logger="radicador.genesis")
        page = genesis(servicios=2)
        assert rgg.ensayar(page, _fila(archivos), tmp_path / "ev", archivos.pdf) == 1
        assert "2 servicios en GENESIS" in caplog.text
        assert lo_que_quedo_lleno[0]["etapa"] == "ENSAYO_no"
        assert not page.locator("#modalGestion").is_visible()

    def test_si_algo_se_cae_dice_que_no_guardo_nada(self, genesis, archivos, tmp_path, caplog):
        caplog.set_level("INFO", logger="radicador.genesis")

        def cae(page, factura):
            raise TimeoutError("Timeout 30000ms exceeded.\n  - waiting 500ms")

        page = genesis()
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(rgg, "buscar_la_ng", cae)
            assert rgg.ensayar(page, _fila(archivos), tmp_path / "ev", archivos.pdf) == 1
        assert "El ensayo no terminó (TimeoutError: Timeout 30000ms exceeded.)" in caplog.text
        assert "GENESIS no guardó nada" in caplog.text and "waiting 500ms" not in caplog.text


# ─── Radicar ────────────────────────────────────────────────────────────


class TestRadicar:
    def test_de_punta_a_punta(self, genesis, archivos, sin_motor):
        page = genesis()
        avisos = []
        ng, foto = rgg.radicar(page, _fila(archivos), lambda: avisos.append("antes de guardar"))
        assert ng == "NG-454-68001" and foto.endswith("_guardado.png")
        assert avisos == ["antes de guardar"]
        guardado = page.evaluate("estado.guardado")
        assert guardado["ng"] == "NG-454-68001" and guardado["glosa"] == "FD-1139-68001"
        assert guardado["valor"] == "0"
        assert guardado["observaciones"] == gen.texto_para_genesis(ESCRITO.strip())
        assert guardado["cuv"] == "CUV-DE-PRUEBA-123"
        assert guardado["zip"].startswith("HUS574344_RESPUESTA_") and guardado["zip"].endswith(
            ".zip"
        )
        assert guardado["json"] == "Rips_HUS574344.json"
        # A «¿Desea actualizar su correo…?» se le dice Cancelar.
        assert page.evaluate("estado.correo") is False

    def test_el_valor_de_genesis_tiene_que_ser_el_del_motor(self, genesis, archivos, sin_motor):
        page = genesis()
        avisos = []
        with pytest.raises(
            RequierePersona,
            match=r"GENESIS la glosa es de \$1\.012\.500 y en el motor de \$900\.000",
        ):
            rgg.radicar(page, _fila(archivos, valor_objetado=900000.0), lambda: avisos.append(1))
        assert avisos == [] and page.evaluate("estado.guardado") is None
        assert not page.locator("#modalGestion").is_visible()

    def test_varios_servicios_van_a_una_persona_sin_avisar(self, genesis, archivos, sin_motor):
        page = genesis(servicios=2)
        avisos = []
        with pytest.raises(RequierePersona, match="2 servicios"):
            rgg.radicar(page, _fila(archivos), lambda: avisos.append(1))
        assert avisos == [] and page.evaluate("estado.guardado") is None

    def test_si_genesis_no_lee_el_archivo_va_a_una_persona(self, genesis, archivos, sin_motor):
        page = genesis(nolee=1)
        avisos = []
        with pytest.raises(RequierePersona, match="visto verde"):
            rgg.radicar(page, _fila(archivos), lambda: avisos.append(1))
        assert avisos == [] and page.evaluate("estado.guardado") is None
        assert not page.locator("#modalGestion").is_visible()

    def test_si_la_ng_sigue_pendiente_queda_dudosa(self, genesis, archivos, sin_motor):
        page = genesis(nosequita=1)
        avisos = []
        with pytest.raises(RuntimeError, match="radicar dos veces"):
            rgg.radicar(page, _fila(archivos), lambda: avisos.append(1))
        # Ya se había avisado: el motor la deja dudosa, no la vuelve a mandar.
        assert avisos == [1] and page.evaluate("estado.guardado")["ng"] == "NG-454-68001"


# ─── Lo que el motor le da ──────────────────────────────────────────────


class TestLoQueDaElMotor:
    def test_escritos_distintos_no_se_escoge(self):
        renglones = [{"texto": "UNO"}, {"texto": "DOS"}]
        with pytest.raises(RequierePersona, match="2 escritos distintos"):
            rgg.escrito_y_aceptado(renglones)

    def test_el_mismo_escrito_en_varios_conceptos_suma_lo_aceptado(self):
        renglones = [
            {"texto": "ESE HUS  NO ACEPTA", "valor_aceptado": 100},
            {"texto": "ESE HUS NO ACEPTA", "valor_aceptado": 50.4},
        ]
        assert rgg.escrito_y_aceptado(renglones) == ("ESE HUS  NO ACEPTA", 150)

    def test_el_renglon_que_el_motor_no_deja_va_a_una_persona(self):
        with pytest.raises(RequierePersona, match="junta varios códigos"):
            rgg.escrito_y_aceptado([{"texto": "", "motivo": "el escrito junta varios códigos"}])

    def test_sin_renglones_o_sin_escrito(self):
        with pytest.raises(RequierePersona, match="ningún renglón"):
            rgg.escrito_y_aceptado([])
        with pytest.raises(RequierePersona, match="vacío"):
            rgg.escrito_y_aceptado([{"texto": "  "}])

    def test_lo_aceptado_no_pasa_de_lo_objetado(self, archivos, tmp_path):
        fila = _fila(archivos)
        fila["renglones"][0]["valor_aceptado"] = 2_000_000
        with pytest.raises(RequierePersona, match="pasa de lo objetado"):
            rgg._la_respuesta(None, fila, tmp_path, archivos.pdf)

    def test_sin_el_cuv_dice_lo_que_encontro_el_motor(self):
        datos = {
            "archivos": {
                "cuv": "",
                "rips": "",
                "problema": "En el servidor de radicación hay 2 RIPS: … El motor no escoge.",
            }
        }
        with pytest.raises(RequierePersona) as e:
            rgg.archivos_del_motor(datos)
        assert str(e.value).startswith(
            "El motor no encontró el CUV (resultado del validador) y el RIPS (.json) de la factura."
        )
        assert "hay 2 RIPS" in str(e.value)

    def test_un_resultado_del_validador_sin_cuv(self, tmp_path):
        sin = tmp_path / "ResultadosDoker_HUS1.json"
        sin.write_text('{"ResultState": false}', encoding="utf-8")
        rips = tmp_path / "HUS1.json"
        rips.write_text("{}", encoding="utf-8")
        with pytest.raises(RequierePersona, match="no trae el CUV"):
            rgg.archivos_del_motor({"archivos": {"cuv": str(sin), "rips": str(rips)}})

    def test_lo_objetado_de_la_glosa_o_de_sus_renglones(self):
        assert rgg.objetado_del_motor({"valor_objetado": 1012500.0}) == 1012500
        renglones = [{"valor_objetado": 100.4}, {"valor_objetado": 50}]
        assert rgg.objetado_del_motor({"valor_objetado": None, "renglones": renglones}) == 150

    @pytest.mark.parametrize(
        "texto, valor",
        [("$1.012.500,00", 1012500), ("$ 117.300", 117300), ("1012500", 1012500), ("", None)],
    )
    def test_el_valor_como_lo_escribe_genesis(self, texto, valor):
        assert rgg.valor_de_genesis(texto) == valor

    def test_los_pesos_en_el_aviso(self):
        assert rgg.pesos(1012500) == "$1.012.500" and rgg.pesos(0) == "$0"


# ─── La sesión y la consola ─────────────────────────────────────────────


class TestLaSesion:
    def test_sin_el_chrome_de_genesis_va_a_una_persona(self, monkeypatch):
        def no_esta(pw, cdp):
            raise gen.DatoMalo("No encuentro el Chrome de GENESIS en http://127.0.0.1:9224.")

        monkeypatch.setattr(gen, "conectar_a_genesis", no_esta)
        with pytest.raises(SesionNoDisponible, match="No encuentro el Chrome"):
            rgg.abrir_sesion(None, SimpleNamespace(cdp=gen.CDP_POR_DEFECTO))

    def test_una_pestana_que_no_es_genesis(self, monkeypatch):
        pagina = SimpleNamespace(url="https://www.google.com/")
        monkeypatch.setattr(gen, "conectar_a_genesis", lambda pw, cdp: object())
        monkeypatch.setattr(gen, "_pagina_de_genesis", lambda browser: pagina)
        with pytest.raises(SesionNoDisponible, match="no está en GENESIS"):
            rgg.abrir_sesion(None, SimpleNamespace(cdp=gen.CDP_POR_DEFECTO))

    def test_la_de_genesis_no_se_cierra_al_terminar(self, monkeypatch):
        pagina = SimpleNamespace(url="https://genesis.protegereps.com/#/notglosa")
        monkeypatch.setattr(gen, "conectar_a_genesis", lambda pw, cdp: object())
        monkeypatch.setattr(gen, "_pagina_de_genesis", lambda browser: pagina)
        page, cerrar = rgg.abrir_sesion(None, SimpleNamespace(cdp=gen.CDP_POR_DEFECTO))
        assert page is pagina and cerrar() is None

    def test_el_ensayo_sin_factura(self, capsys):
        assert rgg.main(["--ensayo"]) == 2
        assert "--factura HUS0000574344" in capsys.readouterr().err

    def test_el_ensayo_sin_la_llave_del_motor(self, monkeypatch, capsys):
        monkeypatch.delenv("AGENTE_LOTES_TOKEN", raising=False)
        assert rgg.main(["--ensayo", "--factura", "HUS0000574344"]) == 2
        assert "AGENTE_LOTES_TOKEN" in capsys.readouterr().err
