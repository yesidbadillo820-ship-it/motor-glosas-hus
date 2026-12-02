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

    def test_contesta_continuar_y_el_ok_como_el_portal_de_verdad(self, genesis, archivos, tmp_path):
        """25-11-2026, NG-454-68001: al guardar, GENESIS pidió «Confirmar ¿Guardar gestion
        realizada?» y, ya guardada, dijo «No existen glosas para mostrar». El robot no
        conocía esas dos ventanas: se quedó esperando, el Continuar lo dio Yesid a mano y
        no quedó la foto de la lista. Ahora el robot las contesta y termina RADICADA."""
        page = genesis()
        res = gen.radicar_en_pagina(
            page, _respuesta(archivos), tmp_path / "ev", lambda _: "GUARDAR"
        )
        assert res.estado == "RADICADA", res
        assert page.evaluate("estado.confirmado") is True
        assert page.evaluate("estado.guardado")["ng"] == "NG-454-68001"
        assert any("Continuar" in m for m in res.mensajes)
        assert any("ya no tiene glosas" in m for m in res.mensajes)
        assert [Path(f).name.rsplit("_", 1)[1] for f in res.fotos] == [
            "lleno.png",
            "guardado.png",
            "lista.png",
        ]

    def test_sin_la_pregunta_del_correo_tambien(self, genesis, archivos, tmp_path):
        page = genesis(sincorreo=1)
        res = gen.radicar_en_pagina(
            page, _respuesta(archivos), tmp_path / "ev", lambda _: "GUARDAR"
        )
        assert res.estado == "RADICADA"
        assert page.evaluate("estado.correo") is None
        assert page.evaluate("estado.confirmado") is True

    def test_si_la_casilla_borra_un_signo_para_sin_guardar(self, genesis, archivos, tmp_path):
        """25-11-2026, piloto de la NG-454-68001: GENESIS borró el «$» del escrito. El
        robot para sin guardar, dice qué borró, que no se oprima GUARDAR, y deja la foto."""
        page = genesis(sinpesos=1)
        con_signo = _respuesta(archivos, observaciones="POR VALOR OBJETADO DE $ 1.012.500.")
        with pytest.raises(gen.PortalNoAcepto, match=r"GENESIS borró «\$»") as e:
            gen.radicar_en_pagina(page, con_signo, tmp_path / "ev", lambda _: "GUARDAR")
        assert "No oprima GUARDAR" in str(e.value) and "_sin_guardar.png" in str(e.value)
        assert page.evaluate("estado.guardado") is None

    def test_con_los_signos_en_letras_queda_igual_y_guarda(self, genesis, archivos, tmp_path):
        page = genesis(sinpesos=1)
        texto = gen.texto_para_genesis("POR VALOR OBJETADO DE $ 1.012.500, MÁS EL 15 %.")
        res = gen.radicar_en_pagina(
            page, _respuesta(archivos, observaciones=texto), tmp_path / "ev", lambda _: "GUARDAR"
        )
        assert res.estado == "RADICADA"
        assert page.evaluate("estado.guardado")["observaciones"] == (
            "POR VALOR OBJETADO DE 1.012.500 PESOS, MÁS EL 15 POR CIENTO."
        )


class TestElEscritoParaGenesis:
    """La casilla de GENESIS borra el «$» (25-11-2026): los signos van en letras."""

    @pytest.mark.parametrize(
        "antes,despues",
        [
            ("DE $ 1.012.500.", "DE 1.012.500 PESOS."),
            ("($ 1.750.905; $ 58.363,50 DIARIOS)", "(1.750.905 PESOS; 58.363,50 PESOS DIARIOS)"),
            ("$1.553.800 POR DÍA", "1.553.800 PESOS POR DÍA"),
            ("DE $ 5 Y", "DE 5 PESOS Y"),
            ("MÁS EL 15 %.", "MÁS EL 15 POR CIENTO."),
            ("EL 15% ADICIONAL", "EL 15 POR CIENTO ADICIONAL"),
            (
                "ART. 23 DEC. 4747/2007; CARTERA@HUS.GOV.CO",
                "ART. 23 DEC. 4747/2007; CARTERA@HUS.GOV.CO",
            ),
        ],
    )
    def test_los_signos_van_en_letras(self, antes, despues):
        assert gen.texto_para_genesis(antes) == despues

    def test_lo_que_cambio_se_dice_en_palabras(self):
        assert gen.lo_que_cambio("DE $ 1.012.500", "DE  1.012.500") == "GENESIS borró «$»."
        assert gen.lo_que_cambio("ABAB", "AB") == "GENESIS lo cortó: quedaron 2 de 4 letras."

    def test_el_robot_avisa_que_los_pone_en_letras(self, capsys, tmp_path, archivos):
        pytest.importorskip("playwright.sync_api")
        txt = tmp_path / "escrito.txt"
        txt.write_text("POR VALOR OBJETADO DE $ 1.012.500.", encoding="utf-8")
        zip_, json_ = archivos
        codigo = gen.main(
            [
                "--radicar",
                "--ng",
                "NG-454-68001",
                "--factura",
                "HUS0000574344",
                "--observaciones-archivo",
                str(txt),
                "--cuv",
                "CUV-DE-PRUEBA-123",
                "--zip",
                str(zip_),
                "--json",
                str(json_),
                "--evidencias",
                str(tmp_path / "fotos"),
                "--cdp",
                "http://127.0.0.1:9",
            ]
        )
        assert codigo == 2  # nadie escucha en ese puerto: no hay Chrome de GENESIS
        assert "la casilla borra el «$»" in capsys.readouterr().out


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


class TestLoQueFaltaSeDiceEnUnaLinea:
    """25-11-2026: el robot recibió una ruta de ejemplo, con corchetes, y soltó un error
    largo de Python. Lo que falta se dice en una línea, y el portal no se abre."""

    def _radicar(self, tmp_path, archivos, escrito, cdp="http://127.0.0.1:9"):
        zip_, json_ = archivos
        return gen.main(
            [
                "--radicar",
                "--ng",
                "NG-454-68001",
                "--factura",
                "HUS0000574344",
                "--observaciones-archivo",
                str(escrito),
                "--cuv",
                "CUV-DE-PRUEBA-123",
                "--zip",
                str(zip_),
                "--json",
                str(json_),
                "--evidencias",
                str(tmp_path / "fotos"),
                "--cdp",
                cdp,
            ]
        )

    def test_sin_el_txt(self, capsys, tmp_path, archivos):
        codigo = self._radicar(tmp_path, archivos, tmp_path / "no_esta.txt")
        assert codigo == 2
        err = capsys.readouterr().err
        assert "No encuentro el escrito (--observaciones-archivo)" in err
        assert "Traceback" not in err and "corchetes" not in err

    def test_con_la_ruta_de_ejemplo(self, capsys, tmp_path, archivos):
        ejemplo = tmp_path / "[ruta del .txt que guardó en el paso 2]"
        assert self._radicar(tmp_path, archivos, ejemplo) == 2
        assert "Esa ruta trae corchetes: es un ejemplo" in capsys.readouterr().err

    def test_un_txt_que_no_esta_en_utf8(self, capsys, tmp_path, archivos):
        ansi = tmp_path / "escrito.txt"
        ansi.write_bytes("ESE HUS NO ACEPTA LA GLOSA. CÓDIGO SOAT 38625.".encode("cp1252"))
        assert self._radicar(tmp_path, archivos, ansi) == 2
        assert "no está en UTF-8" in capsys.readouterr().err

    def test_el_txt_de_powershell_se_lee_sin_la_marca_del_principio(self, tmp_path):
        """Set-Content -Encoding UTF8 (Windows PowerShell) escribe la marca BOM."""
        txt = tmp_path / "escrito.txt"
        txt.write_bytes("﻿ESE HUS NO ACEPTA LA GLOSA.\r\n".encode("utf-8"))
        assert gen.leer_escrito(txt).strip() == "ESE HUS NO ACEPTA LA GLOSA."

    def test_sin_el_chrome_de_genesis(self, capsys, tmp_path, archivos):
        """Nadie escucha en el puerto: el robot dice cómo abrir el Chrome de GENESIS, no
        el puerto 9222 ni la carpeta de Zona Ser del mensaje común."""
        pytest.importorskip("playwright.sync_api")
        txt = tmp_path / "escrito.txt"
        txt.write_text(ESCRITO, encoding="utf-8")
        assert self._radicar(tmp_path, archivos, txt) == 2
        err = capsys.readouterr().err
        assert "No encuentro el Chrome de GENESIS en http://127.0.0.1:9" in err
        assert "ABRIR_CHROME_GENESIS.cmd" in err
        assert "9222" not in err and "zonaser" not in err and "Traceback" not in err


class TestElShareDeRadicacion:
    """25-11-2026: en la sesión de Yesid, el CUV de la HUS0000574344 no abrió por
    \\\\Prime ([Errno 22]), y la misma carpeta por Y: sí. El índice de soportes del motor
    guarda las rutas con \\\\Prime. El robot prueba la otra vía solo."""

    @pytest.fixture(autouse=True)
    def sin_unidades_del_pc(self, monkeypatch):
        """Las letras mapeadas del PC donde corre la prueba no se meten en el resultado."""
        import radicador_comun as rc

        monkeypatch.setattr(rc, "unidades_de_red", lambda: {})

    PRIME = r"\\Prime\radicacion_2026\10. OCTUBRE 2026 - SOPORTES RADICACION\PROTEGER\x.json"
    EN_Z = r"Z:\10. OCTUBRE 2026 - SOPORTES RADICACION\PROTEGER\x.json"

    @pytest.mark.parametrize(
        "unidades,esperada",
        [
            # El PC de cartera (25-11-2026): el share de radicación es Z:.
            ({"Z:": r"\\Prime\radicacion_2026"}, EN_Z),
            # La letra mapeada con el número del servidor, no con su nombre (uno de ejemplo).
            ({"Z:": r"\\192.0.2.10\radicacion_2026"}, EN_Z),
            # Una letra mapeada a una carpeta de adentro.
            (
                {"W:": r"\\Prime\radicacion_2026\10. OCTUBRE 2026 - SOPORTES RADICACION"},
                r"W:\PROTEGER\x.json",
            ),
        ],
    )
    def test_la_letra_que_windows_tiene_mapeada(self, monkeypatch, unidades, esperada):
        import radicador_comun as rc

        monkeypatch.setattr(rc, "unidades_de_red", lambda: unidades)
        rutas = rc.rutas_equivalentes(self.PRIME)
        assert rutas[:2] == [self.PRIME, esperada]
        assert rutas[-1].startswith("Y:")  # la tabla, de respaldo y al final

    def test_otra_carpeta_de_red_no_es_la_del_share(self, monkeypatch):
        import radicador_comun as rc

        monkeypatch.setattr(rc, "unidades_de_red", lambda: {"Q:": r"\\Prime\otra_carpeta"})
        assert not any(r.startswith("Q:") for r in rc.rutas_equivalentes(self.PRIME))

    def test_de_la_letra_a_la_carpeta_de_red(self, monkeypatch):
        import radicador_comun as rc

        monkeypatch.setattr(rc, "unidades_de_red", lambda: {"Z:": r"\\Prime\radicacion_2026"})
        assert rc.rutas_equivalentes(self.EN_Z)[:2] == [self.EN_Z, self.PRIME]

    def test_las_dos_vias_del_share(self):
        import radicador_comun as rc

        prime = r"\\Prime\radicacion_2026\10. OCTUBRE 2026 - SOPORTES RADICACION\PROTEGER\x.json"
        letra = r"Y:\10. OCTUBRE 2026 - SOPORTES RADICACION\PROTEGER\x.json"
        assert rc.rutas_equivalentes(prime) == [prime, letra]
        assert rc.rutas_equivalentes(letra) == [letra, prime]
        assert rc.rutas_equivalentes(r"\\PRIME\RADICACION_2026\x")[1] == r"Y:\x"
        assert rc.rutas_equivalentes("\\\\Prime\\servidor_radicación\\a.pdf")[1] == r"X:\a.pdf"
        # Otra carpeta que empieza igual no es la del share; una de D: no tiene otra vía.
        assert rc.rutas_equivalentes(r"\\Prime\radicacion_2026_vieja\x") == [
            r"\\Prime\radicacion_2026_vieja\x"
        ]
        assert rc.rutas_equivalentes(r"D:\USUARIO CARTERA\x.txt") == [r"D:\USUARIO CARTERA\x.txt"]

    def test_la_misma_tabla_que_el_bot_de_coosalud(self):
        """clasificar_regimen_coosalud.py se copia solo junto al Excel y no puede importar
        radicador_comun: las dos copias de la tabla tienen que decir lo mismo."""
        import clasificar_regimen_coosalud as cr
        import radicador_comun as rc

        assert cr._EQUIV_RADICACION == rc.EQUIVALENCIAS_DE_RADICACION

    @pytest.fixture
    def share(self, tmp_path, monkeypatch):
        """Un «\\\\Prime» que no abre y su «Y:» con los archivos."""
        import radicador_comun as rc

        prime, letra = tmp_path / "prime", tmp_path / "Y"
        envio = letra / "HUS574344"
        envio.mkdir(parents=True)
        (envio / "ResultadosDoker_HUS574344_1.json").write_text(
            '{"CodigoUnicoValidacion": "abc123"}', encoding="utf-8"
        )
        (envio / "Rips_HUS574344.json").write_text('{"numFactura": "x"}', encoding="utf-8")
        (envio / "respuesta.pdf").write_bytes(b"%PDF")
        monkeypatch.setattr(rc, "EQUIVALENCIAS_DE_RADICACION", ((str(prime), str(letra)),))
        return prime / "HUS574344", envio

    def test_si_no_abre_por_prime_usa_la_letra(self, share, capsys):
        prime, letra = share
        assert gen.ruta_que_abre(prime / "Rips_HUS574344.json") == letra / "Rips_HUS574344.json"
        assert "no abrió; uso" in capsys.readouterr().out

    def test_si_no_abre_por_ninguna_lo_dice(self, share, capsys):
        prime, _ = share
        assert gen.ruta_que_abre(prime / "no_esta.json") == prime / "no_esta.json"
        assert "no abre, ni por" in capsys.readouterr().err

    def test_de_punta_a_punta_con_las_rutas_del_indice(self, share, tmp_path, capsys):
        """Con las rutas de \\\\Prime, el robot lee el CUV, el RIPS y el adjunto por la
        letra, arma el .zip y llega hasta el Chrome."""
        pytest.importorskip("playwright.sync_api")
        prime, _ = share
        txt = tmp_path / "escrito.txt"
        txt.write_text(ESCRITO, encoding="utf-8")
        codigo = gen.main(
            [
                "--radicar",
                "--ng",
                "NG-454-68001",
                "--factura",
                "HUS0000574344",
                "--observaciones-archivo",
                str(txt),
                "--cuv-de",
                str(prime / "ResultadosDoker_HUS574344_1.json"),
                "--json",
                str(prime / "Rips_HUS574344.json"),
                "--adjuntos",
                str(prime / "respuesta.pdf"),
                "--evidencias",
                str(tmp_path / "fotos"),
                "--cdp",
                "http://127.0.0.1:9",
            ]
        )
        assert codigo == 2
        salida = capsys.readouterr()
        assert salida.out.count("no abrió; uso") == 3
        assert "Armé el .zip con 1 archivo(s)" in salida.out
        assert "No encuentro el Chrome de GENESIS" in salida.err


def test_las_letras_de_windows():
    """En Windows, las letras mapeadas con su carpeta de red; fuera de Windows, nada."""
    import os
    import re

    import radicador_comun as rc

    unidades = rc.unidades_de_red()
    if os.name != "nt":
        assert unidades == {}
    else:
        assert all(re.fullmatch(r"[A-Z]:", k) and v for k, v in unidades.items())
