"""El reconocimiento de GENESIS para el robot de PROTEGER (G-59, 24-11-2026).

Yesid: «el motor debe tener ese robot porque la idea es que todo absolutamente todo
se radique desde hay sin entrar a otras paginas». El primer paso es el
reconocimiento: las fotos del portal no traen el nombre interno de cada casilla y de
cada botón. Lo que se cuida aquí:
- GUARDAR, ENVIAR, RADICAR y FINALIZAR no hacen nada mientras corre, también en los
  marcos, y vuelven a funcionar al terminar;
- el volcado trae las casillas y los botones con sus nombres, y NO lo escrito en
  ellas (ni una clave);
- el lanzador abre un Chrome aparte, sin cerrar los demás, con finales de línea de
  Windows.

Con un Chromium de verdad, sobre una página armada a propósito. Si el equipo no tiene
Chromium para Playwright, esas pruebas se saltan.
"""

from __future__ import annotations

import json
import sys
import zipfile
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import responder_glosas_genesis as gen  # noqa: E402

LANZADOR = RAIZ / "tools" / "ABRIR_CHROME_GENESIS.cmd"

PAGINA = """<!doctype html><html><body>
<h1>Gestionar Glosa</h1>
<form id="f" onsubmit="window.enviado = true; return false;">
  <label for="va">Valor aceptado IPS</label><input id="va" name="valorAceptado" value="0">
  <label>Observaciones <textarea name="observaciones">ESCRITO DE PRUEBA</textarea></label>
  <input type="password" name="clave" value="secreto-que-no-sale">
  <input type="file" name="archivoZip" accept=".zip">
  <button type="submit" id="guardar">GUARDAR</button>
</form>
<button id="gestionar" onclick="window.gestionado = true">Gestionar</button>
<a href="#" id="enviar" onclick="window.enviadoLink = true; return false;">Enviar</a>
<iframe id="marco" srcdoc="<input name='cuv'><button onclick='window.top.guardadoMarco = true'>Guardar</button>"></iframe>
</body></html>"""


def _lanzar(pw):
    for kw in ({}, {"executable_path": "/opt/pw-browsers/chromium"}):
        try:
            return pw.chromium.launch(**kw)
        except Exception:  # noqa: BLE001
            continue
    pytest.skip("este equipo no tiene Chromium para Playwright")


@pytest.fixture
def pagina(tmp_path):
    playwright = pytest.importorskip("playwright.sync_api")
    archivo = tmp_path / "gestionar.html"
    archivo.write_text(PAGINA, encoding="utf-8")
    with playwright.sync_playwright() as pw:
        browser = _lanzar(pw)
        page = browser.new_page()
        page.goto(archivo.as_uri())
        page.frame_locator("#marco").locator("input").wait_for()
        yield page
        browser.close()


class TestElBloqueo:
    def test_guardar_y_enviar_no_hacen_nada(self, pagina):
        gen.instalar_bloqueo(pagina)
        pagina.click("#guardar")
        pagina.click("#enviar")
        pagina.frame_locator("#marco").locator("button").click()
        assert pagina.evaluate("window.enviado") is None
        assert pagina.evaluate("window.enviadoLink") is None
        assert pagina.evaluate("window.guardadoMarco") is None
        assert "está bloqueado" in pagina.inner_text("#__aviso_motor")

    def test_enter_en_una_casilla_tampoco_envia(self, pagina):
        gen.instalar_bloqueo(pagina)
        pagina.press("#va", "Enter")
        assert pagina.evaluate("window.enviado") is None

    def test_lo_demas_si_funciona(self, pagina):
        gen.instalar_bloqueo(pagina)
        pagina.click("#gestionar")
        assert pagina.evaluate("window.gestionado") is True

    def test_al_terminar_se_quita(self, pagina):
        gen.instalar_bloqueo(pagina)
        gen.quitar_bloqueo(pagina)
        pagina.click("#guardar")
        assert pagina.evaluate("window.enviado") is True
        assert pagina.locator("#__aviso_motor").count() == 0


class TestElVolcado:
    def test_trae_las_casillas_y_los_botones_con_su_nombre(self, pagina, tmp_path):
        r = gen.volcar_pantalla(pagina, tmp_path / "v", "paso3_gestionar")
        assert len(r["marcos"]) == 2
        inventario = json.loads((tmp_path / "v" / "paso3_gestionar.json").read_text("utf-8"))
        principal = inventario[0]
        nombres = {c["atributos"].get("name") for c in principal["campos"]}
        assert {"valorAceptado", "observaciones", "clave", "archivoZip"} <= nombres
        etiquetas = {c["atributos"].get("name"): c["etiqueta"] for c in principal["campos"]}
        assert etiquetas["valorAceptado"] == "Valor aceptado IPS"
        assert "GUARDAR" in {b["texto"] for b in principal["botones"]}
        assert {c["atributos"].get("name") for c in inventario[1]["campos"]} == {"cuv"}
        assert (tmp_path / "v" / "paso3_gestionar.png").stat().st_size > 0

    def test_no_saca_lo_escrito_ni_la_clave(self, pagina, tmp_path):
        pagina.fill("#va", "1012500")
        gen.volcar_pantalla(pagina, tmp_path / "v", "paso3")
        todo = "".join(p.read_text("utf-8") for p in (tmp_path / "v").glob("*.html"))
        todo += (tmp_path / "v" / "paso3.json").read_text("utf-8")
        assert "secreto-que-no-sale" not in todo
        assert "ESCRITO DE PRUEBA" not in todo
        assert "1012500" not in todo


class TestElReconocimientoGuiado:
    def test_de_punta_a_punta_deja_el_zip(self, tmp_path, monkeypatch):
        playwright = pytest.importorskip("playwright.sync_api")
        import radicador_comun

        archivo = tmp_path / "gestionar.html"
        archivo.write_text(PAGINA, encoding="utf-8")

        def _chrome_del_auditor(pw, url):  # noqa: ARG001
            browser = _lanzar(pw)
            browser.new_context().new_page().goto(archivo.as_uri())
            return browser

        monkeypatch.setattr(radicador_comun, "conectar_cdp", _chrome_del_auditor)
        respuestas = iter(["", "", "", "FIN"])
        assert playwright  # el import de arriba
        hecho = gen.explorar(
            "http://127.0.0.1:9224", tmp_path / "salida", lambda _: next(respuestas)
        )
        assert hecho.suffix == ".zip" and hecho.parent == tmp_path / "salida"
        with zipfile.ZipFile(hecho) as z:
            nombres = set(z.namelist())
        for paso in ("paso1_lista", "paso2_detalle", "paso3_gestionar"):
            assert {f"{paso}.json", f"{paso}.png", f"{paso}_marco0.html"} <= nombres
        assert "LEAME.txt" in nombres


class TestLaOrden:
    def test_sin_orden_no_hace_nada(self, capsys):
        with pytest.raises(SystemExit):
            gen.main([])
        err = capsys.readouterr().err
        assert "--explorar" in err and "--radicar" in err

    def test_la_salida_no_va_dentro_del_repositorio(self, capsys):
        with pytest.raises(SystemExit):
            gen.main(["--explorar", "--salida", str(RAIZ / "data" / "x")])
        assert "dentro del repositorio" in capsys.readouterr().err


class TestElLanzador:
    def test_finales_de_windows(self):
        datos = LANZADOR.read_bytes()
        assert b"\r\n" in datos and b"\n" not in datos.replace(b"\r\n", b"")

    def test_abre_un_chrome_aparte_sin_cerrar_los_demas(self):
        texto = LANZADOR.read_text("utf-8")
        assert "--remote-debugging-port=%PUERTO%" in texto and 'set "PUERTO=9224"' in texto
        assert "genesis.protegereps.com" in texto
        assert r"D:\USUARIO CARTERA\Documents\GENESIS CHROME" in texto
        assert "taskkill" not in texto.lower()
        assert gen.CDP_POR_DEFECTO.endswith(":9224")

    def test_dice_como_se_corre_el_robot(self):
        texto = LANZADOR.read_text("utf-8")
        assert r"venv\Scripts\python.exe tools\responder_glosas_genesis.py --explorar" in texto
        assert "sin administrador" in texto


# ── v1: radicar UNA glosa, sobre la copia de GENESIS armada a propósito ──────
# `genesis_de_prueba.html` tiene la estructura y los nombres internos del
# reconocimiento del 24-11-2026 (GENESIS_RECONOCIMIENTO_20261124_171338).

COPIA = Path(__file__).resolve().parent / "genesis_de_prueba.html"
ESCRITO = "ESE HUS NO ACEPTA LA GLOSA TA0101 " + "POR EL ACUERDO 03 DE 2018. " * 40


@pytest.fixture
def archivos(tmp_path):
    zip_ = tmp_path / "HUS574344_RESPUESTA.zip"
    gen.armar_zip([Path(__file__)], zip_)
    json_ = tmp_path / "Rips_HUS574344.json"
    json_.write_text('{"numFactura": "HUS0000574344", "usuarios": []}', encoding="utf-8")
    return zip_, json_


def _respuesta(archivos, **cambios):
    zip_, json_ = archivos
    datos = dict(
        ng="NG-454-68001",
        factura="HUS0000574344",
        observaciones=ESCRITO,
        cuv="CUV-DE-PRUEBA-123",
        zip=zip_,
        json=json_,
    )
    datos.update(cambios)
    return gen.Respuesta(**datos)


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


class TestRadicar:
    def test_de_punta_a_punta_con_la_ventana_del_correo(self, genesis, archivos, tmp_path):
        page = genesis()
        res = gen.radicar_en_pagina(
            page, _respuesta(archivos), tmp_path / "ev", lambda _: "GUARDAR"
        )
        assert res.estado == "RADICADA", res
        guardado = page.evaluate("estado.guardado")
        assert guardado["ng"] == "NG-454-68001" and guardado["glosa"] == "FD-1139-68001"
        assert guardado["valor"] == "0"
        assert guardado["observaciones"] == ESCRITO.strip()
        assert guardado["cuv"] == "CUV-DE-PRUEBA-123"
        assert guardado["zip"] == "HUS574344_RESPUESTA.zip"
        assert guardado["json"] == "Rips_HUS574344.json"
        # A «¿Desea actualizar su correo…?» se le dice Cancelar.
        assert page.evaluate("estado.correo") is False
        assert any("correctamente" in m for m in res.mensajes)

    def test_las_fotos_llevan_el_nombre_del_dispensario(self, genesis, archivos, tmp_path):
        import re

        res = gen.radicar_en_pagina(
            genesis(), _respuesta(archivos), tmp_path / "ev", lambda _: "GUARDAR"
        )
        nombres = [Path(f).name for f in res.fotos]
        assert [n.rsplit("_", 1)[1] for n in nombres] == ["lleno.png", "guardado.png", "lista.png"]
        # El mismo patrón con que armar_gi_notificacion.py busca la evidencia (G-53).
        from armar_gi_notificacion import RE_SIMED

        assert all(RE_SIMED.match(n) for n in nombres), nombres
        assert all(re.match(r"^HUS574344_\d{8}_\d{6}_", n) for n in nombres)

    def test_con_la_ventana_del_navegador_tambien_cancela(self, genesis, archivos, tmp_path):
        page = genesis(pregunta="nativa")
        res = gen.radicar_en_pagina(
            page, _respuesta(archivos), tmp_path / "ev", lambda _: "GUARDAR"
        )
        assert res.estado == "RADICADA"
        assert page.evaluate("estado.correo") is False
        assert any("correo" in m for m in res.mensajes)

    def test_sin_escribir_guardar_queda_lleno_y_sin_guardar(self, genesis, archivos, tmp_path):
        page = genesis()
        res = gen.radicar_en_pagina(page, _respuesta(archivos), tmp_path / "ev", lambda _: "")
        assert res.estado == "SIN_GUARDAR"
        assert page.evaluate("estado.guardado") is None
        assert [Path(f).name.rsplit("_", 1)[1] for f in res.fotos] == ["lleno.png"]
        assert page.locator("#modalGestion").is_visible()

    def test_si_la_ng_sigue_pendiente_queda_por_verificar(self, genesis, archivos, tmp_path):
        res = gen.radicar_en_pagina(
            genesis(nosequita=1), _respuesta(archivos), tmp_path / "ev", lambda _: "GUARDAR"
        )
        assert res.estado == "POR_VERIFICAR"
        assert "radicar dos veces" in res.detalle

    def test_si_el_portal_no_lee_el_archivo_no_guarda(self, genesis, archivos, tmp_path):
        page = genesis(nolee=1)
        with pytest.raises(RuntimeError, match="visto verde"):
            gen.radicar_en_pagina(page, _respuesta(archivos), tmp_path / "ev", lambda _: "GUARDAR")
        assert page.evaluate("estado.guardado") is None

    def test_varios_servicios_van_a_mano_por_ahora(self, genesis, archivos, tmp_path):
        page = genesis(servicios=2)
        with pytest.raises(gen.DatoMalo, match="2 servicios"):
            gen.radicar_en_pagina(page, _respuesta(archivos), tmp_path / "ev", lambda _: "GUARDAR")
        assert page.evaluate("estado.guardado") is None

    def test_una_ng_que_no_esta(self, genesis, archivos, tmp_path):
        with pytest.raises(gen.DatoMalo, match="no está en la lista"):
            gen.radicar_en_pagina(
                genesis(),
                _respuesta(archivos, ng="NG-999-68001"),
                tmp_path / "ev",
                lambda _: "GUARDAR",
            )

    def test_dos_glosas_de_la_misma_factura_no_se_adivina(self, genesis, archivos, tmp_path):
        page = genesis(dos=1)
        with pytest.raises(gen.DatoMalo, match="no escoge"):
            gen.radicar_en_pagina(page, _respuesta(archivos), tmp_path / "ev", lambda _: "GUARDAR")
        page = genesis(dos=1)
        res = gen.radicar_en_pagina(
            page, _respuesta(archivos, glosa="FD-1141-68001"), tmp_path / "ev", lambda _: "GUARDAR"
        )
        assert page.evaluate("estado.guardado")["glosa"] == "FD-1141-68001"
        assert res.estado in {"RADICADA", "POR_VERIFICAR"}


class TestLosDatos:
    def test_lo_que_esta_bien_pasa(self, archivos):
        assert gen.validar(_respuesta(archivos)) == []

    @pytest.mark.parametrize(
        "cambio,dice",
        [
            ({"ng": "454"}, "no tiene la forma"),
            ({"factura": "ABC123"}, "no es del hospital"),
            ({"observaciones": "  "}, "vacío"),
            ({"observaciones": "X" * 4001}, "4000"),
            ({"cuv": ""}, "Falta el CUV"),
            ({"valor_aceptado": -1}, "negativo"),
            ({"zip": Path("/no/existe.zip")}, "No encuentro el .zip"),
        ],
    )
    def test_lo_que_no_sirve_se_dice(self, archivos, cambio, dice):
        assert any(dice in m for m in gen.validar(_respuesta(archivos, **cambio)))

    def test_el_json_tiene_que_ser_json(self, archivos, tmp_path):
        otro = tmp_path / "Rips.txt"
        otro.write_text("{}", encoding="utf-8")
        assert any("no es .json" in m for m in gen.validar(_respuesta(archivos, json=otro)))

    def test_el_cuv_sale_de_la_respuesta_del_ministerio(self, tmp_path):
        ruta = tmp_path / "ResultadosDoker_HUS574344_1.json"
        ruta.write_text(
            '{"ResultState": true, "CodigoUnicoValidacion": "abc123"}', encoding="utf-8"
        )
        assert gen.leer_cuv(ruta) == "abc123"
        ruta.write_text('{"ResultState": false}', encoding="utf-8")
        with pytest.raises(gen.DatoMalo, match="no trae el CUV"):
            gen.leer_cuv(ruta)

    def test_el_zip_lleva_los_adjuntos_sin_carpetas(self, tmp_path):
        a = tmp_path / "sub" / "respuesta.pdf"
        a.parent.mkdir()
        a.write_bytes(b"%PDF")
        hecho = gen.armar_zip([a], tmp_path / "x.zip")
        with zipfile.ZipFile(hecho) as z:
            assert z.namelist() == ["respuesta.pdf"]

    def test_la_factura_corta_como_la_escribe_genesis(self):
        assert gen.factura_corta("HUS0000574344") == "HUS574344"
        assert gen.factura_corta("hus574344") == "HUS574344"

    def test_con_datos_malos_no_abre_el_portal(self, capsys, tmp_path):
        codigo = gen.main(
            [
                "--radicar",
                "--ng",
                "454",
                "--factura",
                "HUS0000574344",
                "--evidencias",
                str(tmp_path),
            ]
        )
        assert codigo == 2
        err = capsys.readouterr().err
        assert "No se radica" in err and "no tiene la forma" in err and "Falta el CUV" in err
