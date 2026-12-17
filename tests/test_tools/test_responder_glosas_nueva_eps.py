"""Robot de NUEVA EPS (FACTRAMED): tools/responder_glosas_nueva_eps.py.

Dos clases de pruebas.

- Sin navegador, corren en todas partes (también en el CI): los textos tal
  cual (NE-02), la lista de facturas (NE-03), qué se haría con cada ítem
  (NE-01, NE-04), el Excel del plan, el avance para retomar, la carpeta de
  salida, las claves y los modos que todavía se niegan.
- Con un Chromium de verdad contra un portal de mentiras armado como los
  pantallazos del Word de Yesid del 19-11-2026: la entrada, el aviso
  «Confirmo lectura», el buscador con su tabla por páginas, la factura con sus
  ítems y la «Respuesta Masiva Glosas». Se saltan si no hay playwright.

Mandamiento 12: esta copia prueba la lógica. Que encaja con FACTRAMED de
verdad lo dice el reconocimiento que corra el auditor.
"""

from __future__ import annotations

import json
import logging
import os
import re
import sys
import time
from dataclasses import asdict
from pathlib import Path
from urllib.parse import urlparse

import openpyxl
import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import responder_glosas_nueva_eps as bot  # noqa: E402

TEXTOS = bot.cargar_textos()


# ─── Sin navegador ──────────────────────────────────────────────────────────


class TestLosTextosVanTalCual:
    """NE-02: se pegan sin cambiar una letra. NE-06: sin la NOTA, y AUTORIZACIONES en su
    versión corta, porque «Justificación» admite 500 letras en el portal."""

    def test_cinco_textos_que_caben_en_el_campo(self):
        largos = {k: len(v) for k, v in TEXTOS.por_agrupador.items()}
        assert largos == {
            "TARIFAS": 457,
            "COBERTURA": 444,
            "SOPORTES": 360,
            "FACTURACIÓN": 411,
            "AUTORIZACIONES": 496,
        }
        assert TEXTOS.tope == 500 and TEXTOS.demasiado_largos() == []
        assert TEXTOS.demasiado_largos(400) == [
            ("TARIFAS", 457),
            ("COBERTURA", 444),
            ("FACTURACIÓN", 411),
            ("AUTORIZACIONES", 496),
        ]

    def test_ninguno_lleva_la_nota_de_la_aceptacion_tacita(self):
        for texto in TEXTOS.por_agrupador.values():
            assert texto.startswith("E.S.E. HUS NO ACEPTA GLOSA")
            assert "NOTA:" not in texto and "ACEPTACIÓN TÁCITA" not in texto

    def test_autorizaciones_corto_solo_quita_lo_que_se_aprobo(self):
        texto = TEXTOS.por_agrupador["AUTORIZACIONES"]
        for quitado in (
            "(INFORME DE ATENCIÓN INICIAL DE URGENCIAS)",
            "(SOLICITUD DE AUTORIZACIÓN)",
            "A CABALIDAD",
            "PARA GARANTIZAR EL PRINCIPIO DE ATENCIÓN INTEGRAL",
        ):
            assert quitado not in texto
        assert (
            "LAS NOTIFICACIONES DE LOS ANEXOS TÉCNICOS 2 Y 3 MEDIANTE LOS ENVÍOS 1, 2, 3 Y 4."
            in texto
        )
        assert texto.endswith(
            "EN CONCORDANCIA CON EL DECRETO 4747 DE 2007 Y LA RESOLUCIÓN 3047 DE 2008."
        )

    def test_lo_que_dicto_el_area_sin_corregir(self):
        # «ESTANCIA.TODA» sin espacio y la Res. 3047 de 2008: así lo pidió (NE-02).
        assert "ESTANCIA.TODA LA ATENCION" in TEXTOS.por_agrupador["FACTURACIÓN"]
        assert "RESOLUCIÓN 3047 DE 2008" in TEXTOS.por_agrupador["AUTORIZACIONES"]

    def test_la_opcion_y_lo_que_no_se_contesta(self):
        assert TEXTOS.opcion == "Subsanada (Glosa o devolución no aceptada)"
        assert TEXTOS.sin_texto == ("CALIDAD", "SEGUIMIENTO A LOS ACUERDOS")
        assert set(TEXTOS.prefijos) == {"AU", "CL", "CO", "FA", "SA", "SO", "TA"}

    def test_un_archivo_de_textos_roto_no_arranca(self, tmp_path):
        roto = tmp_path / "textos.json"
        roto.write_text('{"opcion_respuesta": "x", "textos": {}}', encoding="utf-8")
        with pytest.raises(bot.ErrorDeConfiguracion, match="le falta una parte"):
            bot.cargar_textos(roto)
        sin_destino = tmp_path / "textos2.json"
        sin_destino.write_text(
            json.dumps(
                {
                    "opcion_respuesta": "x",
                    "textos": {"TARIFAS": "t"},
                    "sin_texto": [],
                    "prefijo_a_agrupador": {"TA": "TARIFAS", "CL": "CALIDAD"},
                }
            ),
            encoding="utf-8",
        )
        with pytest.raises(bot.ErrorDeConfiguracion, match="CALIDAD"):
            bot.cargar_textos(sin_destino)
        with pytest.raises(bot.ErrorDeConfiguracion, match="No encuentro"):
            bot.cargar_textos(tmp_path / "no_existe.json")


class TestNumeroDeFactura:
    @pytest.mark.parametrize(
        ("valor", "esperada"),
        [
            ("HUS0000564579", "HUS564579"),
            ("HUS564579", "HUS564579"),
            ("564579", "HUS564579"),
            (564579, "HUS564579"),
            (564579.0, "HUS564579"),
            ("564579.0", "HUS564579"),
            (" hus 564579 ", "HUS564579"),
            ("FMED39111074", None),
            ("HUS0000000000", None),
            ("564579.5", None),
            ("", None),
            (None, None),
            (True, None),
        ],
    )
    def test_con_y_sin_ceros(self, valor, esperada):
        assert bot.clave_factura(valor) == esperada

    def test_igual_que_el_consolidado_de_coosalud(self):
        import consolidar_coosalud as cc

        for valor in ("HUS0000564579", "HUS564579", "564579", "HUS0000000496207"):
            assert bot.clave_factura(valor) == cc.norm_factura(valor)


class TestLaLista:
    def test_txt_con_saltos_comas_repetidas_y_basura(self, tmp_path):
        ruta = tmp_path / "lista.txt"
        ruta.write_bytes("\ufeffHUS564579\r\nHUS0000564087, 561840;HUS564579\n\nTOTAL\n".encode())
        lista = bot.leer_lista_facturas(ruta)
        assert lista.facturas == ["HUS564579", "HUS564087", "HUS561840"]
        assert lista.repetidas == 1
        assert lista.descartadas == ["TOTAL"]

    def test_excel_con_titulo_en_la_tercera_fila(self, tmp_path):
        ruta = tmp_path / "lista.xlsx"
        libro = openpyxl.Workbook()
        hoja = libro.active
        hoja.title = "PARA RESPONDER"
        hoja.append(["FACTURAS NUEVA EPS"])
        hoja.append([])
        hoja.append(["Item", "Fecha", "N. Factura", "Valor"])
        hoja.append([1, "2026-11-19", "HUS0000564579", 1000])
        hoja.append([2, "2026-11-19", 564087.0, 2000])
        hoja.append([None, None, "Total", 3000])
        libro.create_sheet("OTRA").append(["HUS999999"])
        libro.save(ruta)
        lista = bot.leer_lista_facturas(ruta)
        assert lista.facturas == ["HUS564579", "HUS564087"]
        assert "columna C" in lista.origen and "PARA RESPONDER" in lista.origen
        assert "2 hojas" in lista.origen  # avisa que no leyó la otra hoja
        assert bot.leer_lista_facturas(ruta, hoja="otra").facturas == ["HUS999999"]
        with pytest.raises(bot.ErrorDeConfiguracion, match="no tiene la hoja"):
            bot.leer_lista_facturas(ruta, hoja="NINGUNA")

    def test_excel_sin_titulo_toma_la_columna_de_las_facturas(self, tmp_path):
        ruta = tmp_path / "lista.xlsx"
        libro = openpyxl.Workbook()
        for fila in (["x", "HUS564579"], ["y", "HUS564087"], ["z", "HUS561840"]):
            libro.active.append(fila)
        libro.save(ruta)
        assert bot.leer_lista_facturas(ruta).facturas == ["HUS564579", "HUS564087", "HUS561840"]

    def test_xls_viejo_y_archivo_que_no_existe(self, tmp_path):
        viejo = tmp_path / "lista.xls"
        viejo.write_bytes(b"x")
        with pytest.raises(bot.ErrorDeConfiguracion, match="xlsx"):
            bot.leer_lista_facturas(viejo)
        with pytest.raises(bot.ErrorDeConfiguracion, match="No encuentro"):
            bot.leer_lista_facturas(tmp_path / "nada.txt")


def _item(codigo: str, elegida: str = "Seleccione", **otros) -> bot.Item:
    return bot.Item(indice=0, codigo=codigo, elegida=elegida, **otros)


class TestQueSeHariaConCadaItem:
    @pytest.mark.parametrize(
        ("codigo", "agrupador"),
        [
            ("AU0101", "AUTORIZACIONES"),
            ("CO0101", "COBERTURA"),
            ("FA0101", "FACTURACIÓN"),
            ("SO0101", "SOPORTES"),
            ("TA0801", "TARIFAS"),
        ],
    )
    def test_se_contesta_con_la_opcion_y_el_texto_de_su_agrupador(self, codigo, agrupador):
        d = bot.decidir(_item(codigo), TEXTOS)
        assert d.estado == bot.POR_CONTESTAR
        assert d.agrupador == agrupador
        assert d.opcion == "Subsanada (Glosa o devolución no aceptada)"
        assert d.texto == TEXTOS.por_agrupador[agrupador]

    @pytest.mark.parametrize(
        ("codigo", "quien"), [("CL0201", "médicas"), ("SA0101", "no tiene texto")]
    )
    def test_calidad_y_seguimiento_no_se_contestan(self, codigo, quien):
        d = bot.decidir(_item(codigo), TEXTOS)
        assert d.estado == bot.NO_SE_CONTESTA and d.texto == "" and quien in d.motivo

    def test_lo_que_ya_tiene_respuesta_no_se_pisa(self):
        d = bot.decidir(_item("AU0101", "No aceptada glosa o devolución injustificada"), TEXTOS)
        assert d.estado == bot.YA_RESPONDIDO and d.texto == ""

    def test_so3701_no_se_contesta_porque_pide_el_id_de_entrega(self):
        d = bot.decidir(_item("SO3701"), TEXTOS)
        assert d.estado == bot.REQUIERE_ID_ENTREGA and d.texto == "" and "MIPRES" in d.motivo

    def test_sin_codigo_codigo_raro_y_lista_bloqueada(self):
        assert bot.decidir(_item(""), TEXTOS).estado == bot.SIN_REGLA
        assert bot.decidir(_item("XX0101"), TEXTOS).estado == bot.SIN_REGLA
        assert bot.decidir(_item("AU0101", deshabilitado=True), TEXTOS).estado == bot.BLOQUEADO

    def test_el_codigo_sale_del_renglon_del_item(self):
        renglon = "1 AU0101 - El número de días … Código de servicio 129A02 Diferencia 5 432057769"
        assert bot.codigo_de(renglon) == "AU0101"
        assert bot.codigo_de("Sin observaciones") == ""


def _avance_de_ejemplo(tmp_path: Path) -> bot.Avance:
    avance = bot.Avance(tmp_path / "avance.json")
    items = []
    ya_respondido = "Subsanada (Glosa o devolución no aceptada)"
    ejemplo = [
        ("AU0101", ""),
        ("TA0101", ""),
        ("CL0201", ""),
        ("SO0101", ya_respondido),
        ("XX0101", ""),
    ]
    for n, (codigo, elegida) in enumerate(ejemplo, start=1):
        it = bot.Item(indice=n - 1, numero=str(n), codigo=codigo, elegida=elegida, valor="$ 1.000")
        d = bot.decidir(it, TEXTOS)
        items.append(
            {**asdict(it), "decision": d.estado, "agrupador": d.agrupador, "motivo": d.motivo}
        )
    avance.anotar(
        "HUS564579", {"estado": bot.LEIDA, "conteos": {"glosas": 6}, "alerta": "x", "items": items}
    )
    avance.anotar("HUS999999", {"estado": bot.NO_ENCONTRADA, "detalle": "no aparece"})
    return avance


class TestElPlanYElAvance:
    def test_el_excel_del_plan_cuadra_con_los_items(self, tmp_path):
        avance = _avance_de_ejemplo(tmp_path)
        ruta = tmp_path / "PLAN.xlsx"
        cifras = bot.escribir_plan(ruta, ["HUS564579", "HUS999999", "HUS111111"], avance, TEXTOS)
        assert cifras["leidas"] == 1 and cifras["no_encontradas"] == 2
        assert cifras[bot.POR_CONTESTAR] == 2 and cifras[bot.NO_SE_CONTESTA] == 1
        assert cifras[bot.YA_RESPONDIDO] == 1 and cifras[bot.SIN_REGLA] == 1
        libro = openpyxl.load_workbook(ruta)
        assert libro.sheetnames == [
            "RESUMEN",
            "ITEMS",
            "NO_SE_CONTESTAN",
            "NO_ENCONTRADAS",
            "TEXTOS",
        ]
        items = list(libro["ITEMS"].iter_rows(min_row=2, values_only=True))
        assert [(f[2], f[4]) for f in items] == [
            ("AU0101", bot.POR_CONTESTAR),
            ("TA0101", bot.POR_CONTESTAR),
            ("CL0201", bot.NO_SE_CONTESTA),
            ("SO0101", bot.YA_RESPONDIDO),
            ("XX0101", bot.SIN_REGLA),
        ]
        assert items[0][5] == TEXTOS.opcion and items[2][5] in (None, "")
        aparte = list(libro["NO_SE_CONTESTAN"].iter_rows(min_row=2, values_only=True))
        assert [f[2] for f in aparte] == ["CL0201"]
        faltan = {
            f[0]: f[1] for f in libro["NO_ENCONTRADAS"].iter_rows(min_row=2, values_only=True)
        }
        assert faltan == {"HUS999999": bot.NO_ENCONTRADA, "HUS111111": "SIN LEER"}
        textos = {f[0]: f[2] for f in libro["TEXTOS"].iter_rows(min_row=2, values_only=True)}
        assert textos["AUTORIZACIONES"] == TEXTOS.por_agrupador["AUTORIZACIONES"]  # tal cual

    def test_el_avance_se_retoma_y_uno_danado_se_aparta(self, tmp_path):
        avance = _avance_de_ejemplo(tmp_path)
        otra_vez = bot.Avance.cargar(avance.ruta)
        assert otra_vez.hecha("HUS564579") and not otra_vez.hecha("HUS999999")
        avance.ruta.write_text("{ esto no es json", encoding="utf-8")
        de_cero = bot.Avance.cargar(avance.ruta)
        assert de_cero.facturas == {}
        assert list(tmp_path.glob("avance.danado-*.json"))


class TestCarpetaDeSalida:
    def test_la_de_cartera_si_existe_y_si_no_documentos(self, tmp_path):
        from datetime import datetime

        hoy = datetime(2026, 11, 19)
        cartera, documentos = tmp_path / "cartera", tmp_path / "docs"
        documentos.mkdir()
        assert (
            bot.carpeta_de_salida(hoy, [cartera, documentos]) == documentos / "NUEVA EPS 19-11-2026"
        )
        cartera.mkdir()
        assert bot.carpeta_de_salida(hoy, [cartera, documentos]) == cartera / "NUEVA EPS 19-11-2026"

    def test_sin_ninguna_la_carpeta_actual(self, tmp_path, monkeypatch):
        from datetime import datetime

        monkeypatch.chdir(tmp_path)
        salida = bot.carpeta_de_salida(datetime(2026, 11, 19), [tmp_path / "no"])
        assert salida == tmp_path / "NUEVA EPS 19-11-2026"


class TestClaves:
    def test_de_las_variables_de_entorno(self, monkeypatch):
        monkeypatch.setenv(bot.VAR_USUARIO, " alguien ")
        monkeypatch.setenv(bot.VAR_CLAVE, "secreta")
        assert bot.cargar_credenciales(preguntar=False) == ("alguien", "secreta")

    def test_sin_ventana_dice_el_setx_sin_ningun_valor(self, monkeypatch, capsys):
        monkeypatch.delenv(bot.VAR_USUARIO, raising=False)
        monkeypatch.delenv(bot.VAR_CLAVE, raising=False)
        with pytest.raises(SystemExit) as salida:
            bot.cargar_credenciales(preguntar=False)
        assert salida.value.code == 2
        err = capsys.readouterr().err
        assert f'setx {bot.VAR_USUARIO} "<usuario>"' in err
        assert f'setx {bot.VAR_CLAVE} "<contraseña>"' in err

    def test_con_ventana_las_pregunta_y_la_clave_no_se_ve(self, monkeypatch):
        monkeypatch.delenv(bot.VAR_USUARIO, raising=False)
        monkeypatch.delenv(bot.VAR_CLAVE, raising=False)
        monkeypatch.setattr("builtins.input", lambda _: "alguien")
        monkeypatch.setattr(bot.getpass, "getpass", lambda _: "secreta")
        assert bot.cargar_credenciales(preguntar=True) == ("alguien", "secreta")


class TestLosSegurosDelGuardado:
    @pytest.fixture
    def sin_navegador(self, monkeypatch):
        def no_debia(*a, **k):
            pytest.fail("no debía llegar al navegador")

        monkeypatch.setattr(bot, "_exigir_playwright", no_debia)
        monkeypatch.setattr(bot, "sync_playwright", no_debia)

    def test_el_masivo_sin_piloto_del_dia_se_niega(self, sin_navegador, tmp_path, capsys):
        assert bot.main(["--masivo", "--solo", "HUS564579", "--salida", str(tmp_path)]) == 2
        salida = capsys.readouterr().out
        assert "piloto_ok.json" in salida and "--piloto" in salida

    def test_el_piloto_es_de_una_sola_factura(self, sin_navegador, capsys):
        assert bot.main(["--piloto", "--facturas", "HUS564579,HUS564087"]) == 2
        assert "UNA sola factura" in capsys.readouterr().out

    def test_un_texto_que_no_cabe_no_deja_arrancar(self, sin_navegador, tmp_path, capsys):
        largo = tmp_path / "textos.json"
        datos = json.loads(bot.ARCHIVO_TEXTOS.read_text(encoding="utf-8"))
        datos["textos"]["TARIFAS"] = "E.S.E. HUS NO ACEPTA GLOSA " + "X" * 600
        largo.write_text(json.dumps(datos), encoding="utf-8")
        argumentos = ["--piloto", "--solo", "HUS564579", "--textos", str(largo)]
        assert bot.main(argumentos) == 2
        assert "no caben" in capsys.readouterr().out

    def test_el_simulacro_pide_la_lista(self, sin_navegador, capsys):
        assert bot.main(["--simulacro"]) == 2
        assert "NE-03" in capsys.readouterr().out

    def test_entrar_a_mano_pide_ver_la_ventana(self, monkeypatch, tmp_path):
        monkeypatch.setattr(bot, "_exigir_playwright", lambda: None)
        monkeypatch.setattr(bot, "sync_playwright", lambda: pytest.fail("no debía abrirlo"))
        monkeypatch.setattr(bot, "cargar_credenciales", lambda *a: pytest.fail("no debía pedirlas"))
        assert bot.main(["--reconocer", "--entrar-a-mano", "--salida", str(tmp_path)]) == 2

    def test_una_lista_sin_facturas_no_arranca(self, sin_navegador, tmp_path, capsys):
        vacia = tmp_path / "lista.txt"
        vacia.write_text("TOTAL\n", encoding="utf-8")
        assert bot.main(["--simulacro", "--lista", str(vacia)]) == 2
        assert "ningún número de factura" in capsys.readouterr().out

    def test_sin_modo_argparse_lo_dice(self, sin_navegador):
        with pytest.raises(SystemExit) as salida:
            bot.main([])
        assert salida.value.code == 2


class TestElLanzador:
    CMD = RAIZ / "tools" / "RESPONDER_NUEVA_EPS.cmd"

    def test_crlf_permisos_pausa_y_lo_que_instala(self):
        crudo = self.CMD.read_bytes()
        assert b"\r\n" in crudo and b"\n" not in crudo.replace(b"\r\n", b"")
        texto = crudo.decode("utf-8")
        assert "PERMISOS: sesion normal" in texto
        assert "pause" in texto.lower()
        assert "-m pip install --user" in texto and "playwright openpyxl" in texto
        assert "-m playwright install chromium" in texto
        # La persona entra en la ventana: la consola no pide la clave (19-11-2026).
        assert texto.count("--con-cabeza --entrar-a-mano") == 5
        assert "--piloto --solo" in texto and "--masivo --lista" in texto
        # Versión D: el masivo en varias ventanas, cada una con su parte.
        assert '--parte "%KPART%/%NPART%"' in texto
        assert 'if "%OPC%"=="5" goto partes' in texto and 'if "%OPC%"=="6" goto fin' in texto
        assert "Python.Python.3.12" in texto  # instala Python si falta, sin administrador
        assert "responder_glosas_nueva_eps.py" in texto
        assert "textos_respuesta_nueva_eps.json" in texto

    def test_no_trae_usuarios_ni_claves(self):
        for ruta in (
            self.CMD,
            RAIZ / "tools" / "responder_glosas_nueva_eps.py",
            RAIZ / "tools" / "LEEME_robot_nueva_eps.txt",
        ):
            texto = ruta.read_text(encoding="utf-8")
            for linea in texto.splitlines():
                if "setx" in linea and "NUEVAEPS_FACTRAMED" in linea:
                    assert re.search(r"setx \w+ \"<(usuario|contraseña)>\"", linea), linea

    def test_la_guia_dice_los_pasos_y_los_comandos(self):
        guia = (RAIZ / "tools" / "LEEME_robot_nueva_eps.txt").read_text(encoding="utf-8")
        for paso in ("Paso 1", "Paso 2", "Paso 3", "Paso 4", "Paso 5", "Paso 6", "Paso 7"):
            assert paso in guia
        assert "py -m pip install --user --upgrade playwright openpyxl" in guia
        assert "py -m playwright install chromium" in guia
        assert "sin administrador" in guia.lower()


# ─── Con navegador: el portal de mentiras ───────────────────────────────────

BASE = "http://neps.prueba"
OPCIONES = [
    "Seleccione",
    "Subsanada (Glosa o devolución no aceptada)",
    "Subsanada parcial (Glosa o devolución parcialmente aceptada)",
    "No subsanada (Glosa o devolución totalmente aceptada)",
    "No aceptada glosa o devolución injustificada",
    "Glosa o devolución Extemporánea",
]
AGRUPADORES = [
    "AUTORIZACIONES",
    "CALIDAD",
    "COBERTURA",
    "FACTURACIÓN",
    "SEGUIMIENTO A LOS ACUERDOS",
    "SOPORTES",
    "TARIFAS",
]
PREFIJOS = {
    "AUTORIZACIONES": "AU",
    "CALIDAD": "CL",
    "COBERTURA": "CO",
    "FACTURACIÓN": "FA",
    "SEGUIMIENTO A LOS ACUERDOS": "SA",
    "SOPORTES": "SO",
    "TARIFAS": "TA",
}
CODIGOS = {
    "AUTORIZACIONES": [
        ["AU0101", "AU0101 - El número de días en habitación…"],
        ["AU0102", "AU0102 - El servicio de internación…"],
    ],
    "CALIDAD": [["CL0201", "CL0201 - Pertinencia…"]],
    "COBERTURA": [["CO0101", "CO0101 - Servicio no cubierto…"]],
    "FACTURACIÓN": [["FA0101", "FA0101 - Estancia…"]],
    "SEGUIMIENTO A LOS ACUERDOS": [["SA0101", "SA0101 - Incumplimiento…"]],
    "SOPORTES": [["SO0101", "SO0101 - Falta soporte…"], ["SO3701", "SO3701 - ID de entrega…"]],
    "TARIFAS": [["TA0101", "TA0101 - El cargo por estancias…"], ["TA0201", "TA0201 - Tarifa…"]],
}
# (factura, guid, ítems: (código, ya respondido))
FACTURAS = [
    (
        "HUS564579",
        "g-564579",
        [
            ("AU0101", False),
            ("TA0101", False),
            ("CL0201", False),
            ("SO0101", True),
            ("XX0101", False),
            ("SA0101", False),
        ],
    ),
    ("HUS564087", "g-564087", [("TA0201", False), ("FA0101", False), ("SO3701", False)]),
    ("HUS561840", "g-561840", [("AU0102", False)]),
] + [(f"HUS57000{n}", f"g-57000{n}", [("AU0101", False)]) for n in range(10)]

MENU = """<nav id="menu"><a href="#" class="menu-padre">Respuestas IPS</a>
<ul style="display:none">
<li><a href="/cuentas/RespuestaIps/Dashboard">Dashboard</a></li>
<li><a href="/cuentas/RespuestaIps/RespuestaGlosaIndividual">Respuesta Individual Glosas</a></li>
<li><a href="/cuentas/RespuestaIps/RespuestaGlosaMasiva">Respuesta Masiva Glosas</a></li>
</ul></nav>
<div class="alert alert-warning">Recuerde que FACTRAMED solo recibirá facturas con fecha de
inicio de prestación igual o posterior al 1 de septiembre de 2025</div>"""

AVISO = """<div class="modal" id="aviso" style="display:block;position:fixed;top:20%;left:20%;
background:#fff;border:1px solid #999;padding:10px">
<div class="modal-body">Estimado prestador: se confirma actualización de la Plataforma.</div>
<label for="confirmo"><input type="checkbox" id="confirmo"> Confirmo lectura</label>
<button id="aceptar" disabled>Aceptar</button></div>
<script>
document.getElementById('confirmo').onchange = e => {
  document.getElementById('aceptar').disabled = !e.target.checked; };
document.getElementById('aceptar').onclick = () => {
  document.getElementById('aviso').style.display = 'none'; };
</script>"""

LOGIN = """<div class="alert alert-warning">Estimado prestador, si la factura a presentar tiene fecha
de inicio de prestación anterior al 1 de septiembre de 2025. Por favor proceder a radicar sus RIPS y
soportes en las plataformas habituales definidas por Nueva EPS.</div>
<h3>Ingresar al sistema</h3>
<label>Usuario</label><input type="text" id="usuario">
<label>Contraseña</label><input type="password" id="clave">
<input type="checkbox" id="recordar"> ¿Recordar cuenta?
<button id="ingresar" type="button">Ingresar</button>
<div id="error" class="alert alert-danger" style="display:none">Usuario o contraseña inválidos, o usuario inactivo.</div>
<script>
document.getElementById('ingresar').onclick = async () => {
  const u = document.getElementById('usuario').value;
  if (u === 'malo') { document.getElementById('error').style.display = 'block'; return; }
  await fetch('/cuentas/Login', {method: 'POST', body: 'u=' + encodeURIComponent(u)});
  location.href = '/cuentas/Home/Index';
};
</script>"""

# Como el equipo cargado del 17-12-2026: justo cuando oprimen «Ingresar», la página se queda
# ocupada más tiempo del que el robot espera el clic.
OCUPADO_AL_INGRESAR = """<script>
document.getElementById('ingresar').addEventListener('mousedown', () => {
  const hasta = Date.now() + __MS__;
  while (Date.now() < hasta) {}
});
</script>"""

BUSCADOR = """<h4>Respuesta Individual a Glosas</h4>
<label>Agrupador:</label><select id="agrupador"><option value="">Seleccione</option>__AGR__</select>
<label>Codigo:</label><select id="codigo"><option value="">Seleccione</option></select>
<button id="buscar" type="button">Buscar <i class="fa fa-search"></i></button>
<label>Buscar: <input type="search"></label>
<table id="tabla"><thead><tr><th></th><th><input type="checkbox"></th><th># LoteRadicado</th>
<th>Radicado</th><th>N. Factura</th><th>Cantidad Glosas</th><th>Glosas Pendientes</th>
<th>Acciones</th></tr></thead>
<tbody><tr><td colspan="8">No hay datos disponibles en la tabla</td></tr></tbody></table>
<div class="dataTables_info" id="info">No hay datos para mostrar</div>
<a class="paginate_button previous disabled">Anterior</a>
<a class="paginate_button next disabled" id="sig">Siguiente</a>
<div class="swal2-popup" id="swal" style="display:none">Debe seleccionar un código
<button class="swal2-confirm" onclick="this.parentElement.style.display='none'">OK</button></div>
<script>
const D = __DATOS__;
let filas = [], pagina = 0;
const agr = document.getElementById('agrupador'), cod = document.getElementById('codigo');
agr.onchange = () => {
  cod.innerHTML = '<option value="">Seleccione</option>';
  const a = agr.options[agr.selectedIndex].text;
  setTimeout(() => { for (const [c, t] of (D.codigos[a] || [])) {
    const o = document.createElement('option'); o.value = c; o.text = t; cod.appendChild(o); } }, 300);
};
function pintar() {
  const tb = document.querySelector('#tabla tbody');
  const desde = pagina * 10, hasta = Math.min(filas.length, desde + 10);
  tb.innerHTML = !filas.length ? '<tr><td colspan="8">No hay datos disponibles en la tabla</td></tr>'
    : filas.slice(desde, hasta).map(f => '<tr><td><input type="checkbox"></td><td>&#9873;</td><td>' +
      f.lote + '</td><td>' + f.radicado + '</td><td>' + f.factura + '</td><td>' + f.n + '</td><td>' +
      f.n + '</td><td><a class="btn" target="_blank" href="/cuentas//Auditoria/RespustaGlosa/' +
      f.guid + '">Responder</a> <a class="btn" href="/cuentas//Auditoria/SubsanarGlosa/' + f.guid +
      '">Subsanar</a></td></tr>').join('');
  document.getElementById('info').innerText = filas.length ?
    'Mostrando ' + (desde + 1) + ' a ' + hasta + ' de ' + filas.length + ' entradas' : 'No hay datos para mostrar';
  document.getElementById('sig').className = 'paginate_button next' + (hasta >= filas.length ? ' disabled' : '');
}
document.getElementById('sig').onclick = () => {
  if (!document.getElementById('sig').className.includes('disabled')) { pagina++; pintar(); } };
document.getElementById('buscar').onclick = () => {
  const a = agr.options[agr.selectedIndex].text, c = cod.value;
  // Como el portal: el cartel queda hasta que alguien oprime OK, y la tabla no se toca.
  if (D.exige_codigo && !c) { document.getElementById('swal').style.display = 'block'; return; }
  setTimeout(() => {
    const p = D.prefijos[a];
    const sirve = x => c ? x === c : x.startsWith(p);
    filas = D.facturas.filter(f => f.codigos.some(sirve)).map(f => Object.assign({}, f, {n: f.codigos.filter(sirve).length}));
    pagina = 0; pintar();
  }, 300);
};
// Como el equipo cargado del 14-12-2026: justo cuando oprimen «Buscar», la página se
// queda ocupada más tiempo del que el robot espera el clic (una sola vez).
document.getElementById('buscar').addEventListener('mousedown', () => {
  const hasta = Date.now() + D.ocupado_ms;
  D.ocupado_ms = 0;
  while (Date.now() < hasta) {}
});
</script>"""

FACTURA = r"""<h5>Respuesta a Glosa</h5><div class="card">N. Factura: __FACTURA__</div>
<ul class="nav-tabs"><li><a class="nav-link">1. Radicado</a></li>
<li><a class="nav-link active">2. Glosas</a></li></ul>
<div id="radicado" style="display:none">Paciente: PACIENTE DE PRUEBA PEREZ. Documento 1098765432</div>
<span id="c-glosas" style="display:none">Glosas (__N__)</span>
<input id="buscar_glosas" placeholder="Buscar por código de glosa (101, 202, ...)">
<table id="tabla_items"><thead><tr><th>#</th><th>Glosa</th><th>Ítem</th><th>Campo</th>
<th>Valor glosado</th></tr></thead><tbody>
<tr class="grupo"><td colspan="5">- Encabezados (0)</td></tr>
<tr class="grupo"><td colspan="5">- Ítems (__N__)</td></tr>
__ITEMS__
</tbody></table>
<div class="modal" id="modal_xlarge" style="display:none"><div class="modal-dialog"><div class="modal-content">
<div class="modal-header"><h5 class="modal-title"></h5>
<button type="button" class="btn-close" onclick="cerrarModal()">x</button></div>
<div class="modal-body"></div></div></div></div>
<div id="toast-container"></div>
<input type="hidden" name="__RequestVerificationToken" value="tok-prueba">
<script>
window.__tope = __TOPE__;
window.__sin_repetir = __SIN_REPETIR__;
function cerrarModal() { const m = document.getElementById('modal_xlarge'); m.style.display = 'none'; m.classList.remove('show'); }
function toast(tipo, msg) {
  // Como toastr con preventDuplicates: un aviso igual al que está a la vista no se repite.
  if (window.__sin_repetir && [...document.querySelectorAll('#toast-container .toast-message')]
      .some(x => x.textContent === msg)) return;
  const d = document.createElement('div'); d.className = 'toast toast-' + tipo;
  d.innerHTML = '<div class="toast-message">' + msg + '</div>';
  document.getElementById('toast-container').appendChild(d); setTimeout(() => d.remove(), 1500);
}
function abrirJustificacionGlosa(sel, id, valor_glosa, codigo) {
  const no_acepta = ['996', '998', '999', '995'];
  const m = document.getElementById('modal_xlarge');
  if (no_acepta.indexOf(sel.value) !== -1) {
    const extra = codigo === 'SO3701' ? '<input id="id_entrega" required>' : '';
    m.querySelector('.modal-title').innerHTML = 'Justificar respuesta';
    m.querySelector('.modal-body').innerHTML = '<form onsubmit="guardarRespuestaGlosa(\'' + id + '\', \'' + sel.value + '\'); return false;">' +
      '<label>Justificación</label><textarea class="form-control" required maxLength="' + window.__tope + '" id="justifi_respuesta"></textarea>' +
      '<label>Valor justificado (Glosado: $' + valor_glosa + ')</label><input type="number" step="0.01" class="form-control" required id="valor_justificado" max="' + valor_glosa + '" min="0">' +
      extra + '<label>Soporte</label><input type="file" id="sop" accept=".pdf"><hr>' +
      '<button type="submit" class="btn btn-primary">Guardar</button></form>';
  } else {
    window.__abrio_confirmar = (window.__abrio_confirmar || 0) + 1;
    m.querySelector('.modal-title').innerHTML = 'Confirmar glosa';
    m.querySelector('.modal-body').innerHTML = '<form action="javascript:aceptarGlosa(\'' + id + '\')"><button type="submit" class="btn btn-primary">Aceptar glosa</button></form>';
  }
  m.style.display = 'block'; m.classList.add('show');
}
async function guardarRespuestaGlosa(id, codigo) {
  // Como el de verdad: el formulario se arma ANTES del try, leyendo la ventana (y el
  // archivo del soporte, que sin escoger queda «undefined»).
  const m = document.getElementById('modal_xlarge');
  const fd = new FormData();
  fd.append('__RequestVerificationToken', document.querySelector("[name='__RequestVerificationToken']").value);
  fd.append('id', id);
  fd.append('justificacion', m.querySelector('textarea#justifi_respuesta').value);
  fd.append('valor_justificado', m.querySelector('#valor_justificado').value);
  fd.append('codigo_respuesta', codigo);
  fd.append('ar', m.querySelector('#sop').files[0]);
  if (document.querySelector('#id_entrega') != null) fd.append('id_entrega', document.querySelector('#id_entrega').value);
  try {
    const r = await fetch('/cuentas//Auditoria/GuardarRespuestaGlosa', {method: 'POST', body: fd});
    if (!r.ok) throw new Error('HTTP ' + r.status);
    await r.text();
    document.getElementById('op_respuesta_glosa_' + id).innerHTML = '<hr><strong>Respuesta a glosa: ' + codigo + '</strong><br><small>' + fd.get('justificacion') + '</small>';
    toast('success', 'Se ha guardado la respuesta a la glosa');
    cerrarModal();
    m.querySelector('.modal-title').innerHTML = ''; m.querySelector('.modal-body').innerHTML = '';
  } catch (e) { toast('error', 'Error al guardar la respuesta a la glosa'); }
}
function aceptarGlosa(id) { fetch('/cuentas//Servicios/Index', {method: 'POST', body: 'guardar_respuesta_glosa&v=' + id}); }
// Como el portal: revisa la sesión cada tanto (POST /Account/Autenticado).
setInterval(() => { fetch('/cuentas//Account/Autenticado', {method: 'POST'}).catch(() => {}); }, 300);
</script>"""

MASIVA = """<h4>Respuesta Masiva Glosas</h4>
<a href="/cuentas/Content/Plantillas/PlantillaRespuestaGlosas.xlsx">Descargar plantilla</a>
<input type="file" id="archivo" accept=".xlsx"><button id="cargar">Cargar</button>"""


def _pagina(cuerpo: str, menu: bool = True, aviso: bool = False) -> str:
    return (
        '<!doctype html><html><head><meta charset="utf-8"><title>Nueva EPS</title></head><body>'
        + (MENU if menu else "")
        + cuerpo
        + (AVISO if aviso else "")
        + "</body></html>"
    )


VALORES = [2192000, 196700, 156000, 800, 7192, 50000]


def _id_item(guid: str, n: int) -> str:
    return f"{guid}-i{n}"


def _html_factura(
    factura: str,
    guid: str,
    items: list[tuple[str, bool]],
    respuestas: dict[str, dict],
    campo_fijo: bool = False,
    valor_cambiado: bool = False,
    tope: int = 500,
    sin_repetir: bool = False,
) -> str:
    """Como «Respuesta a Glosa» de verdad (revisar_respuesta_glosa.js, 19-11-2026): cada
    ítem tiene su caja op_respuesta_glosa_<id>, con la lista o con lo ya respondido.
    campo_fijo: el ítem trae a la vista un «valor aceptado» (la sonda no debe escribir ahí).
    valor_cambiado: la opción «Subsanada…» viene con el valor 997 (el robot no debe tocarla).
    sin_repetir: los avisos no se repiten iguales (toastr con preventDuplicates)."""
    valores = ["", "999", "998", "997", "996", "995"]
    if valor_cambiado:
        valores[1] = "997"
    renglones = []
    for n, (codigo, respondido) in enumerate(items, start=1):
        id_item = _id_item(guid, n)
        valor = VALORES[(n - 1) % len(VALORES)]
        guardada = respuestas.get(id_item)
        if respondido or guardada:
            caja = (
                f"<hr><strong>Respuesta a glosa: {(guardada or {}).get('codigo_respuesta', '999')}"
                f"</strong><br><small>{(guardada or {}).get('justificacion', 'texto anterior')}</small>"
                '<br><button class="btn btn-sm btn-primary">Ver soporte</button>'
            )
        else:
            opciones = "".join(
                f'<option value="{valores[i]}"{" selected disabled" if i == 0 else ""}>{o}</option>'
                for i, o in enumerate(OPCIONES)
            )
            caja = (
                '<hr><strong>Respuesta a glosa</strong><br><select class="form-control" '
                f"onchange=\"abrirJustificacionGlosa(this, '{id_item}', {valor}, '{codigo}')\">"
                f"{opciones}</select>"
            )
        fijo = (
            '<input type="text" class="valor-aceptado" placeholder="Valor aceptado">'
            if campo_fijo
            else ""
        )
        renglones.append(
            f'<tr class="glosas"><td>{n}</td><td><b>{codigo}</b> - Descripción de la glosa {n}. '
            f"<small>Robot (2026-10-07 04:42:26 am)</small><div>Observaciones del auditor</div>"
            f'<div>Sin observaciones</div><span class="badge">Aprobado Parcial</span>'
            f'<div id="op_respuesta_glosa_{id_item}">{caja}</div>{fijo}</td>'
            f"<td>43205776{n}</td><td>Valor</td><td>$ {valor}</td></tr>"
        )
    return _pagina(
        FACTURA.replace("__FACTURA__", factura)
        .replace("__N__", str(len(items)))
        .replace("__TOPE__", str(tope))
        .replace("__SIN_REPETIR__", "true" if sin_repetir else "false")
        .replace("__ITEMS__", "".join(renglones))
    )


def _campos_del_formulario(cuerpo: bytes) -> dict[str, str]:
    texto = cuerpo.decode("utf-8", errors="replace")
    return dict(re.findall(r'name="([^"]+)"\r\n\r\n(.*?)\r\n--', texto, flags=re.S))


class PortalDeMentiras:
    """Atiende http://neps.prueba/** con route.fulfill y anota cada petición."""

    def __init__(
        self,
        page,
        exige_codigo: bool = False,
        campo_fijo: bool = False,
        valor_cambiado: bool = False,
        falla_guardar: bool = False,
        tope: int = 500,
        avisos_sin_repetir: bool = False,
        sesion_se_cierra: bool = False,
        buscar_ocupado_ms: int = 0,
        ingresar_ocupado_ms: int = 0,
    ) -> None:
        self.peticiones: list[tuple[str, str]] = []
        # La primera vez que se abre el buscador, oprimir «Buscar» deja la página ocupada
        # tantos milisegundos, como con el equipo cargado (0: nunca).
        self.buscar_ocupado_ms = buscar_ocupado_ms
        # Lo mismo con «Ingresar», la primera vez que se abre la entrada.
        self.ingresar_ocupado_ms = ingresar_ocupado_ms
        self.campo_fijo = campo_fijo
        self.valor_cambiado = valor_cambiado
        self.falla_guardar = falla_guardar
        self.tope = tope
        self.avisos_sin_repetir = avisos_sin_repetir
        # Al primer guardado la sesión «se cierra»: el portal desvía a la entrada.
        self.sesion_se_cierra = sesion_se_cierra
        self.sin_sesion = False
        self.respuestas: dict[str, dict] = {}  # lo que el portal guardó, por ítem
        self.intentos_de_guardar = 0
        datos = {
            "codigos": CODIGOS,
            "prefijos": PREFIJOS,
            "exige_codigo": exige_codigo,
            "facturas": [
                {
                    "factura": f,
                    "guid": g,
                    "radicado": f"FMED3911{i:04d}",
                    "lote": "581905",
                    "codigos": [c for c, _ in items],
                }
                for i, (f, g, items) in enumerate(FACTURAS)
            ],
        }
        self._datos = datos
        self._opciones_agr = "".join(
            f'<option value="{i}">{a}</option>' for i, a in enumerate(AGRUPADORES, 1)
        )
        page.route(f"{BASE}/**", self._atender)

    def _buscador(self) -> str:
        datos = dict(self._datos, ocupado_ms=self.buscar_ocupado_ms)
        self.buscar_ocupado_ms = 0  # solo la primera vez
        return _pagina(
            BUSCADOR.replace("__AGR__", self._opciones_agr).replace("__DATOS__", json.dumps(datos))
        )

    def _entrada(self) -> str:
        ocupado = self.ingresar_ocupado_ms
        self.ingresar_ocupado_ms = 0  # solo la primera vez
        extra = OCUPADO_AL_INGRESAR.replace("__MS__", str(ocupado)) if ocupado else ""
        return _pagina(LOGIN + extra, menu=False)

    def _atender(self, route) -> None:
        req = route.request
        ruta = urlparse(req.url).path
        self.peticiones.append((req.method, ruta))
        if req.method != "GET":
            if ruta.endswith("/Auditoria/GuardarRespuestaGlosa"):
                self.intentos_de_guardar += 1
                if self.sesion_se_cierra or self.sin_sesion:
                    self.sin_sesion = True
                    route.fulfill(status=302, headers={"Location": f"{BASE}/cuentas/"})
                    return
                campos = _campos_del_formulario(req.post_data_buffer or b"")
                # Como ASP.NET: sin la marca de la página (antiforgery) no guarda.
                if self.falla_guardar or campos.get("__RequestVerificationToken") != "tok-prueba":
                    route.fulfill(status=500, body="error", content_type="text/plain")
                    return
                self.respuestas[campos["id"]] = campos
            route.fulfill(status=200, body="{}", content_type="application/json")
            return
        cuerpo = None
        if ruta in ("/cuentas/", "/cuentas"):
            cuerpo = self._entrada()
        elif ruta == "/cuentas/Home/Index":
            cuerpo = _pagina("<h4>Dashboard</h4>", aviso=True)
        elif ruta == "/cuentas/RespuestaIps/RespuestaGlosaIndividual":
            cuerpo = self._buscador()
        elif ruta == "/cuentas/RespuestaIps/RespuestaGlosaMasiva":
            cuerpo = _pagina(MASIVA)
        else:
            m = re.search(r"/Auditoria/Respue?staGlosa/([\w-]+)$", ruta)
            if m and self.sin_sesion:
                cuerpo = _pagina(LOGIN, menu=False)
            elif m:
                for factura, guid, items in FACTURAS:
                    if guid == m.group(1):
                        cuerpo = _html_factura(
                            factura,
                            guid,
                            items,
                            self.respuestas,
                            self.campo_fijo,
                            self.valor_cambiado,
                            self.tope,
                            self.avisos_sin_repetir,
                        )
        if cuerpo is None:
            route.fulfill(status=404, body="no existe", content_type="text/plain")
        else:
            route.fulfill(status=200, body=cuerpo, content_type="text/html; charset=utf-8")

    def cuantas(self, metodo: str, patron: str) -> int:
        return sum(1 for m, r in self.peticiones if m == metodo and re.search(patron, r))


@pytest.fixture
def portal(pagina_real, monkeypatch):
    monkeypatch.setattr(bot, "PORTAL_BASE", BASE)
    for nombre, valor in (
        ("ESPERA_LOGIN_S", 8.0),
        ("ESPERA_AVISO_S", 2.0),
        ("ESPERA_PANTALLA_S", 8.0),
        ("ESPERA_TABLA_S", 8.0),
        ("ESPERA_ITEMS_S", 8.0),
        ("ESPERA_TRAS_OPCION_S", 0.6),
        ("PAUSA_S", 0.1),
    ):
        monkeypatch.setattr(bot, nombre, valor)
    pagina_real.set_default_timeout(10000)
    falso = PortalDeMentiras(pagina_real)
    pagina_real.on("dialog", bot._politica_de_avisos([]))
    return pagina_real, falso


def _entrar(page) -> None:
    bot.iniciar_sesion(page, "bueno", "clave")
    assert bot.atender_aviso(page) is True


def test_entra_y_atiende_el_aviso_confirmo_lectura(portal):
    page, falso = portal
    _entrar(page)
    assert bot.hay_sesion(page)
    assert falso.cuantas("POST", r"/cuentas/Login$") == 1
    assert not page.locator("#aviso").is_visible()


def test_con_clave_mala_dice_lo_que_dijo_el_portal(portal, monkeypatch):
    page, _ = portal
    monkeypatch.setattr(bot, "ESPERA_LOGIN_S", 2.0)
    with pytest.raises(bot.ErrorPortal, match="Usuario o contraseña inválidos") as error:
        bot.iniciar_sesion(page, "malo", "clave")
    # El 19-11 el mensaje traía pegado el cartel amarillo de los RIPS: ya no.
    assert "Estimado prestador" not in str(error.value)


_LA_PERSONA_ENTRA = """
if (location.pathname === '/cuentas/') setTimeout(() => {
  document.getElementById('usuario').value = 'bueno';
  document.getElementById('clave').value = 'x';
  document.getElementById('ingresar').click();
}, __MS__);
"""


def test_entrar_a_mano_espera_a_que_la_persona_entre(portal, monkeypatch):
    """--entrar-a-mano: el robot no escribe nada; la persona entra en la ventana."""
    page, falso = portal
    monkeypatch.setattr(bot, "ESPERA_A_MANO_S", 10.0)
    page.add_init_script(_LA_PERSONA_ENTRA.replace("__MS__", "1200"))
    bot.iniciar_sesion(page, a_mano=True)
    assert bot.hay_sesion(page)
    assert falso.cuantas("POST", r"/cuentas/Login$") == 1


def test_si_la_clave_no_sirve_espera_que_la_corrijan_en_la_ventana(portal, monkeypatch):
    """El 19-11 la primera prueba falló por una letra de más en el usuario y el robot se
    cerró. Con la ventana a la vista, ahora espera a que la persona lo corrija."""
    page, _ = portal
    monkeypatch.setattr(bot, "ESPERA_LOGIN_S", 1.5)
    monkeypatch.setattr(bot, "ESPERA_A_MANO_S", 12.0)
    page.add_init_script(_LA_PERSONA_ENTRA.replace("__MS__", "5000"))
    bot.iniciar_sesion(page, "malo", "clave", puede_esperar=True)
    assert bot.hay_sesion(page)


def test_reconocer_toma_nota_y_no_deja_guardar_nada(portal, tmp_path):
    page, falso = portal
    _entrar(page)
    red = bot.Red()
    page.on("request", red.al_pedir)
    carpeta = tmp_path / "RECONOCIMIENTO"
    informe = bot.reconocer(page, carpeta, TEXTOS, red)

    assert informe["agrupadores_del_portal"] == ["Seleccione", *AGRUPADORES]
    # 12 facturas con glosa de AUTORIZACIONES, en dos páginas de la tabla
    assert informe["busqueda_sin_codigo"]["filas"] == 12
    assert informe["codigos_del_agrupador"] == ["AU0101", "AU0102"]
    factura = informe["factura"]
    assert factura["numero"] == "HUS564579"
    # 6 glosas: 5 con su lista y la SO0101, que ya estaba respondida y no trae lista
    assert factura["conteos"]["glosas"] == 6 and factura["items_leidos"] == 5
    assert factura["por_decision"] == {
        bot.POR_CONTESTAR: 2,
        bot.NO_SE_CONTESTA: 2,
        bot.YA_RESPONDIDO: 0,
        bot.SIN_REGLA: 1,
        bot.BLOQUEADO: 0,
    }
    sonda = informe["sonda"]
    assert sonda["hecha"] and sonda["opcion"]["ok"]
    assert sonda["item"]["codigo"] == "AU0101" and sonda["item"]["valor_glosa"] == "2192000"
    # Como en el portal de verdad: la opción abre «Justificar respuesta», fuera del ítem.
    assert sonda["campos_nuevos"] == [] and "texto" not in sonda
    assert sonda["ventana"]["titulo"] == "Justificar respuesta" and sonda["ventana"]["tope"] == 500
    # lo que el portal mandó mientras tanto (el revisor de la sesión) se atajó y no llegó
    assert sonda["bloqueadas"]
    assert {b["url"] for b in sonda["bloqueadas"]} == {"/cuentas//Account/Autenticado"}
    assert falso.cuantas("POST", r"GuardarRespuestaGlosa|Servicios/Index") == 0
    # después de la prueba la factura se recargó: lo escogido se perdió
    assert falso.cuantas("GET", r"/RespustaGlosa/g-564579$") >= 2
    assert informe["respuesta_masiva"]["campos_de_archivo"] == 1
    assert "Descargar plantilla" in [e["texto"] for e in informe["respuesta_masiva"]["enlaces"]]

    esqueleto = (carpeta / "esqueleto_05_factura.html").read_text(encoding="utf-8")
    assert "AU0101" in esqueleto and "Subsanada (Glosa o devolución no aceptada)" in esqueleto
    for dato in ("PACIENTE", "PEREZ", "1098765432", "432057761"):
        assert dato not in esqueleto
    scripts = (carpeta / "scripts_05_factura.txt").read_text(encoding="utf-8")
    assert "GuardarRespuestaGlosa" in scripts and "abrirJustificacionGlosa" in scripts
    items = json.loads((carpeta / "items_HUS564579.json").read_text(encoding="utf-8"))
    assert [i["codigo"] for i in items["items"]] == [
        "AU0101",
        "TA0101",
        "CL0201",
        "XX0101",
        "SA0101",
    ]
    assert items["items"][0]["item_portal"] == "432057761"
    assert items["items"][0]["id_glosa"] == "g-564579-i1"
    for nombre in (
        "02_buscador.png",
        "05_factura.png",
        "06_opcion_escogida.png",
        "estructura_05_factura.json",
        "08_respuesta_masiva.png",
    ):
        assert (carpeta / nombre).is_file(), nombre


def test_simulacro_arma_el_plan_sigue_donde_iba_y_no_escribe(portal, tmp_path):
    page, falso = portal
    _entrar(page)
    carpeta = tmp_path / "SIMULACRO"
    lista = bot.facturas_de_texto("HUS0000564579, HUS564087, HUS999999")
    cifras = bot.simulacro(page, carpeta, lista, TEXTOS)

    assert cifras["leidas"] == 2 and cifras["no_encontradas"] == 1 and cifras["con_error"] == 0
    assert cifras[bot.POR_CONTESTAR] == 4  # AU0101 y TA0101; TA0201 y FA0101
    assert cifras[bot.NO_SE_CONTESTA] == 2 and cifras[bot.YA_RESPONDIDO] == 1
    libro = openpyxl.load_workbook(cifras["plan"])
    faltan = [f[0] for f in libro["NO_ENCONTRADAS"].iter_rows(min_row=2, values_only=True)]
    assert faltan == ["HUS999999"]
    assert cifras[bot.REQUIERE_ID_ENTREGA] == 1  # la SO3701 de la HUS564087
    assert falso.intentos_de_guardar == 0  # el simulacro no escribe nada

    # Segunda corrida con la misma carpeta: las dos leídas no se vuelven a abrir.
    antes = falso.cuantas("GET", r"/RespustaGlosa/")
    otra = bot.simulacro(page, carpeta, lista, TEXTOS)
    assert falso.cuantas("GET", r"/RespustaGlosa/") == antes
    assert otra["leidas"] == 2


def test_si_el_buscador_exige_codigo_busca_codigo_por_codigo(pagina_real, monkeypatch, tmp_path):
    monkeypatch.setattr(bot, "PORTAL_BASE", BASE)
    for nombre, valor in (
        ("ESPERA_AVISO_S", 2.0),
        ("ESPERA_PANTALLA_S", 8.0),
        ("ESPERA_TABLA_S", 4.0),
        ("ESPERA_ITEMS_S", 8.0),
        ("PAUSA_S", 0.1),
    ):
        monkeypatch.setattr(bot, nombre, valor)
    PortalDeMentiras(pagina_real, exige_codigo=True)
    _entrar(pagina_real)
    avance = bot.Avance(tmp_path / "avance.json")
    bot.construir_indice(pagina_real, TEXTOS, ["HUS561840", "HUS564087"], avance)
    assert avance.indice["HUS561840"]["codigo"] == "AU0102"
    assert avance.indice["HUS564087"]["href"].endswith("/RespustaGlosa/g-564087")


def test_la_sonda_no_escribe_en_un_campo_que_ya_estaba(pagina_real, monkeypatch, tmp_path):
    """Si al escoger la opción no aparece nada nuevo, no se escribe en el «valor
    aceptado» (ni en ningún campo que ya estaba): solo se anota."""
    monkeypatch.setattr(bot, "PORTAL_BASE", BASE)
    for nombre, valor in (
        ("ESPERA_AVISO_S", 0.5),
        ("ESPERA_PANTALLA_S", 8.0),
        ("ESPERA_ITEMS_S", 8.0),
        ("ESPERA_TRAS_OPCION_S", 0.5),
        ("PAUSA_S", 0.1),
    ):
        monkeypatch.setattr(bot, nombre, valor)
    falso = PortalDeMentiras(pagina_real, campo_fijo=True)
    href = f"{BASE}/cuentas//Auditoria/RespuestaGlosa/g-564579"
    bot.abrir_factura(pagina_real, href, "HUS564579", TEXTOS.opcion)
    items = bot.leer_items(pagina_real, TEXTOS)
    escrito: list[str] = []
    pagina_real.expose_function("__anotar", lambda valor: escrito.append(valor))
    pagina_real.evaluate(
        "() => document.querySelectorAll('.valor-aceptado').forEach(i => "
        "i.addEventListener('input', () => window.__anotar(i.value)))"
    )
    resultado = bot._sonda(pagina_real, tmp_path, href, items[0], TEXTOS, bot.Red())
    assert resultado["opcion"]["ok"] and resultado["campos_nuevos"] == []
    assert "texto" not in resultado and "no apareció ningún campo nuevo" in resultado["nota"]
    assert escrito == []
    assert falso.cuantas("POST", r"GuardarBorrador") == 0  # igual se atajó


@pytest.mark.parametrize(
    ("botones", "cerrado", "oprimido"),
    [
        ('<button class="swal2-confirm">OK</button>', True, "OK"),
        (
            '<button class="swal2-confirm">Sí, guardar</button>'
            '<button class="swal2-cancel">Cancelar</button>',
            True,
            "Cancelar",
        ),
        ('<button class="swal2-confirm">Guardar</button>', False, ""),
    ],
)
def test_cerrar_un_cartel_nunca_confirma_nada(pagina_real, botones, cerrado, oprimido):
    pagina_real.set_content(
        '<div class="swal2-popup" id="c">Mensaje del portal ' + botones + "</div><script>"
        "window.__oprimido = ''; document.querySelectorAll('#c button').forEach(b => "
        "b.onclick = () => { window.__oprimido = b.innerText; "
        "document.getElementById('c').style.display = 'none'; });</script>"
    )
    pagina_real.evaluate(bot.JS_CERRAR_AVISOS)
    assert pagina_real.evaluate("() => window.__oprimido") == oprimido
    assert (not pagina_real.locator("#c").is_visible()) is cerrado


# ─── main() de punta a punta, como lo corre RESPONDER_NUEVA_EPS.cmd ─────────

USUARIO_DE_PRUEBA = "usuario-de-prueba-77"
CLAVE_DE_PRUEBA = "Clave-De-Prueba-9931"


def _abrir_con_portal(p, args):
    """Reemplaza abrir_navegador: el Chromium de verdad, con el portal de mentiras."""
    rutas: list[str | None] = [None]
    base = os.environ.get("PLAYWRIGHT_BROWSERS_PATH", "")
    if base and os.path.exists(os.path.join(base, "chromium")):
        rutas.append(os.path.join(base, "chromium"))
    errores = []
    for ruta in rutas:
        try:
            nav = p.chromium.launch(executable_path=ruta) if ruta else p.chromium.launch()
            break
        except Exception as e:  # noqa: BLE001
            errores.append((str(e).splitlines() or [""])[0])
    else:
        pytest.skip("sin Chromium para playwright: " + " | ".join(errores))
    contexto = nav.new_context()
    page = contexto.new_page()
    PortalDeMentiras(page)
    return nav, contexto, page, False


@pytest.fixture
def main_contra_el_portal(monkeypatch, tmp_path):
    pytest.importorskip("playwright.sync_api")
    monkeypatch.setattr(bot, "PORTAL_BASE", BASE)
    for nombre, valor in (
        ("ESPERA_LOGIN_S", 8.0),
        ("ESPERA_AVISO_S", 2.0),
        ("ESPERA_PANTALLA_S", 8.0),
        ("ESPERA_TABLA_S", 8.0),
        ("ESPERA_ITEMS_S", 8.0),
        ("ESPERA_TRAS_OPCION_S", 0.6),
        ("PAUSA_S", 0.1),
    ):
        monkeypatch.setattr(bot, nombre, valor)
    monkeypatch.setattr(bot, "abrir_navegador", _abrir_con_portal)
    monkeypatch.setenv(bot.VAR_USUARIO, USUARIO_DE_PRUEBA)
    monkeypatch.setenv(bot.VAR_CLAVE, CLAVE_DE_PRUEBA)
    return tmp_path


def _ni_usuario_ni_clave_en(carpeta: Path) -> None:
    for archivo in carpeta.rglob("*"):
        if archivo.is_file():
            crudo = archivo.read_bytes()
            for dato in (USUARIO_DE_PRUEBA, CLAVE_DE_PRUEBA):
                assert dato.encode() not in crudo, f"{dato} quedó escrito en {archivo.name}"


def test_main_reconocer_deja_informe_leeme_y_registro(main_contra_el_portal):
    salida = main_contra_el_portal
    assert bot.main(["--reconocer", "--salida", str(salida)]) == 0
    carpeta = salida / "RECONOCIMIENTO"
    (leeme,) = carpeta.glob("LEEME - Reconocimiento NUEVA EPS *.txt")
    texto = leeme.read_text(encoding="utf-8")
    assert "NO GUARDÓ NADA" in texto
    assert "Envíos atajados:" in texto
    assert "Se abrió «Justificar respuesta», con un campo de 500 letras." in texto
    (registro,) = carpeta.glob("robot_nueva_eps_*.log")
    assert f"versión {bot.VERSION}" in registro.read_text(encoding="utf-8")
    informe = json.loads((carpeta / "informe_reconocimiento.json").read_text(encoding="utf-8"))
    assert informe["sonda"]["hecha"] and informe["factura"]["numero"] == "HUS564579"
    _ni_usuario_ni_clave_en(salida)


def test_main_simulacro_arma_el_plan_y_su_leeme(main_contra_el_portal):
    salida = main_contra_el_portal
    argumentos = ["--simulacro", "--facturas", "HUS0000564579,HUS999999", "--salida", str(salida)]
    assert bot.main(argumentos) == 0
    carpeta = salida / "SIMULACRO"
    (plan,) = carpeta.glob("PLAN_NUEVA_EPS_*.xlsx")
    resumen = {
        f[0]: f[1]
        for f in openpyxl.load_workbook(plan)["RESUMEN"].iter_rows(values_only=True)
        if f[0]
    }
    assert resumen["HUS564579"] == bot.LEIDA and resumen["HUS999999"] == bot.NO_ENCONTRADA
    (leeme,) = carpeta.glob("LEEME - Simulacro NUEVA EPS *.txt")
    texto = leeme.read_text(encoding="utf-8")
    assert "Leídas: 1. Sin encontrar: 1. Con error: 0." in texto
    assert "Por contestar (opción NE-01 y el texto de su agrupador): 2." in texto
    assert "No se contestan (CALIDAD y SEGUIMIENTO A LOS ACUERDOS, NE-04): 2." in texto
    _ni_usuario_ni_clave_en(salida)


# ─── Guardar: piloto y masivo (versiones C y D, 19-11-2026) ─────────────────


@pytest.fixture(autouse=True)
def _aviso_sin_revisar():
    """El aviso «Confirmo lectura» se revisa en cada corrida: no queda de una prueba a otra."""
    bot._AVISO["revisado"] = False
    yield
    bot._AVISO["revisado"] = False


# Las dos formas de guardar pasan por las mismas pruebas: la de la ventana (versión C)
# y la rápida, dentro de la página (versión D).
FORMAS = [bot.GUARDAR_VENTANA, bot.GUARDAR_RAPIDO]
GUARDADORES = {bot.GUARDAR_VENTANA: bot.guardar_item, bot.GUARDAR_RAPIDO: bot.guardar_item_rapido}


def _portal_para_guardar(pagina_real, monkeypatch, **variantes) -> PortalDeMentiras:
    monkeypatch.setattr(bot, "PORTAL_BASE", BASE)
    for nombre, valor in (
        ("ESPERA_LOGIN_S", 8.0),
        ("ESPERA_AVISO_S", 1.0),
        ("ESPERA_PANTALLA_S", 8.0),
        ("ESPERA_TABLA_S", 8.0),
        ("ESPERA_ITEMS_S", 8.0),
        ("ESPERA_VENTANA_S", 5.0),
        ("ESPERA_GUARDADO_S", 5.0),
        ("PAUSA_S", 0.1),
    ):
        monkeypatch.setattr(bot, nombre, valor)
    pagina_real.set_default_timeout(10000)
    falso = PortalDeMentiras(pagina_real, **variantes)
    pagina_real.on("dialog", bot._politica_de_avisos([]))
    _entrar(pagina_real)
    return falso


@pytest.mark.parametrize("forma", FORMAS)
def test_piloto_guarda_un_item_y_lo_confirma_al_recargar(pagina_real, monkeypatch, tmp_path, forma):
    falso = _portal_para_guardar(pagina_real, monkeypatch)
    cifras = bot.piloto(pagina_real, tmp_path / "PILOTO", tmp_path, "HUS564579", TEXTOS, 1, forma)
    assert cifras["piloto_ok"] and cifras[bot.GUARDADO] == 1
    # Lo que recibió el portal: la marca de la página, la opción 999, el texto del agrupador
    # (NE-06), el valor glosado completo (NE-07) y el soporte vacío, como cuando una persona
    # oprime «Guardar» sin adjuntar nada.
    assert list(falso.respuestas.values()) == [
        {
            "__RequestVerificationToken": "tok-prueba",
            "id": "g-564579-i1",
            "justificacion": TEXTOS.por_agrupador["AUTORIZACIONES"],
            "valor_justificado": "2192000",
            "codigo_respuesta": "999",
            "ar": "undefined",
        }
    ]
    ok = json.loads((tmp_path / "piloto_ok.json").read_text(encoding="utf-8"))
    assert ok["factura"] == "HUS564579" and ok["items_guardados"] == 1
    assert ok["modo_guardar"] == forma and ok["version"] == bot.VERSION
    assert (tmp_path / "PILOTO" / "EVIDENCIA" / "HUS564579_cierre.png").is_file()
    filas = list(
        openpyxl.load_workbook(cifras["informe"])["ITEMS"].iter_rows(min_row=2, values_only=True)
    )
    assert [(f[2], f[6]) for f in filas] == [("AU0101", bot.GUARDADO)]


@pytest.mark.parametrize("forma", FORMAS)
def test_masivo_contesta_la_lista_y_sigue_donde_iba(pagina_real, monkeypatch, tmp_path, forma):
    falso = _portal_para_guardar(pagina_real, monkeypatch)
    (tmp_path / "piloto_ok.json").write_text("{}", encoding="utf-8")
    lista = bot.facturas_de_texto("HUS564579, HUS564087, HUS999999")
    cifras = bot.masivo(pagina_real, tmp_path / "MASIVO", tmp_path, lista, TEXTOS, 0, forma)
    assert cifras[bot.RESPONDIDA] == 2 and cifras["no_encontradas"] == 1 and not cifras["detenido"]
    assert cifras[bot.GUARDADO] == 4 and cifras[bot.NO_GUARDADO] == 0
    assert cifras[bot.REQUIERE_ID_ENTREGA] == 1 and cifras[bot.NO_SE_CONTESTA] == 2
    assert cifras["ya_respondidos"] == 1
    textos = {r["id"]: r["justificacion"] for r in falso.respuestas.values()}
    assert textos == {
        "g-564579-i1": TEXTOS.por_agrupador["AUTORIZACIONES"],
        "g-564579-i2": TEXTOS.por_agrupador["TARIFAS"],
        "g-564087-i1": TEXTOS.por_agrupador["TARIFAS"],
        "g-564087-i2": TEXTOS.por_agrupador["FACTURACIÓN"],
    }
    assert {r["codigo_respuesta"] for r in falso.respuestas.values()} == {"999"}
    # La segunda corrida no vuelve a guardar nada: lo respondido no se toca.
    antes = falso.intentos_de_guardar
    bot.masivo(pagina_real, tmp_path / "MASIVO", tmp_path, lista, TEXTOS, 0, forma)
    assert falso.intentos_de_guardar == antes


@pytest.mark.parametrize("forma", FORMAS)
def test_un_texto_que_no_cabe_en_el_campo_no_se_guarda(pagina_real, monkeypatch, tmp_path, forma):
    falso = _portal_para_guardar(pagina_real, monkeypatch, tope=300)
    cifras = bot.piloto(pagina_real, tmp_path / "PILOTO", tmp_path, "HUS564087", TEXTOS, 1, forma)
    assert not cifras["piloto_ok"] and falso.intentos_de_guardar == 0
    assert not (tmp_path / "piloto_ok.json").exists()
    filas = list(
        openpyxl.load_workbook(cifras["informe"])["ITEMS"].iter_rows(min_row=2, values_only=True)
    )
    assert filas[0][6] == bot.NO_GUARDADO and "admite 300 letras" in filas[0][7]


@pytest.mark.parametrize("forma", FORMAS)
def test_si_el_portal_no_guarda_se_detiene_y_lo_dice(pagina_real, monkeypatch, tmp_path, forma):
    falso = _portal_para_guardar(pagina_real, monkeypatch, falla_guardar=True)
    monkeypatch.setattr(bot, "MAX_ERRORES_SEGUIDOS", 2)
    (tmp_path / "piloto_ok.json").write_text("{}", encoding="utf-8")
    lista = bot.facturas_de_texto("HUS564579, HUS564087")
    cifras = bot.masivo(pagina_real, tmp_path / "MASIVO", tmp_path, lista, TEXTOS, 0, forma)
    assert "2 ítems seguidos sin guardar" in cifras["detenido"]
    assert "Error al guardar la respuesta a la glosa" in cifras["detenido"]
    assert falso.intentos_de_guardar == 2 and falso.respuestas == {}
    assert cifras[bot.RESPONDIDA] == 0 and cifras[bot.PARCIAL] == 1
    assert falso.cuantas("GET", r"/RespustaGlosa/g-564087$") == 0  # ni abrió la segunda


def test_rapido_reconoce_el_error_aunque_el_portal_no_repita_el_aviso(
    pagina_real, monkeypatch, tmp_path
):
    """toastr puede no repetir un aviso igual al que está a la vista. El guardado rápido
    reconoce igual el error: la respuesta del portal llegó y el ítem no cambió."""
    falso = _portal_para_guardar(
        pagina_real, monkeypatch, falla_guardar=True, avisos_sin_repetir=True
    )
    monkeypatch.setattr(bot, "ESPERA_GUARDADO_S", 30.0)
    monkeypatch.setattr(bot, "MAX_ERRORES_SEGUIDOS", 2)
    (tmp_path / "piloto_ok.json").write_text("{}", encoding="utf-8")
    lista = bot.facturas_de_texto("HUS564579")
    inicio = time.monotonic()
    cifras = bot.masivo(pagina_real, tmp_path / "MASIVO", tmp_path, lista, TEXTOS)
    assert time.monotonic() - inicio < 25  # no esperó los 30 s del segundo ítem
    assert "2 ítems seguidos sin guardar" in cifras["detenido"]
    assert "contestó (estado 500)" in cifras["detenido"]
    assert falso.intentos_de_guardar == 2 and falso.respuestas == {}


# El 14-12-2026, con el equipo muy cargado, el navegador no confirmó en 10 s el clic en
# «Buscar»: Playwright se rindió («Timeout 10000ms exceeded … performing click action») y se
# cayeron el simulacro y el masivo. El clic sí había llegado: la búsqueda corrió apenas el
# navegador se desocupó. Aquí la página se queda ocupada al oprimir «Buscar» más que los
# 10 s que estas pruebas esperan un clic. Sin el arreglo, las dos fallan con ese mensaje.
OCUPADO_MS = 12000
NO_CONFIRMO = "El navegador no confirmó a tiempo el clic en «Buscar»"


def test_simulacro_sigue_aunque_el_navegador_tarde_en_atender_buscar(
    pagina_real, monkeypatch, tmp_path, caplog
):
    falso = _portal_para_guardar(pagina_real, monkeypatch, buscar_ocupado_ms=OCUPADO_MS)
    lista = bot.facturas_de_texto("HUS0000564579, HUS564087, HUS999999")
    with caplog.at_level(logging.INFO, logger=bot.logger.name):
        cifras = bot.simulacro(pagina_real, tmp_path / "SIMULACRO", lista, TEXTOS)
    assert NO_CONFIRMO in caplog.text  # la demora sí ocurrió
    assert cifras["leidas"] == 2 and cifras["no_encontradas"] == 1 and cifras["con_error"] == 0
    assert cifras[bot.POR_CONTESTAR] == 4 and falso.intentos_de_guardar == 0


def test_masivo_sigue_aunque_el_navegador_tarde_en_atender_buscar(
    pagina_real, monkeypatch, tmp_path, caplog
):
    falso = _portal_para_guardar(
        pagina_real, monkeypatch, falla_guardar=True, buscar_ocupado_ms=OCUPADO_MS
    )
    monkeypatch.setattr(bot, "MAX_ERRORES_SEGUIDOS", 2)
    (tmp_path / "piloto_ok.json").write_text("{}", encoding="utf-8")
    lista = bot.facturas_de_texto("HUS564579, HUS564087")
    with caplog.at_level(logging.INFO, logger=bot.logger.name):
        cifras = bot.masivo(
            pagina_real, tmp_path / "MASIVO", tmp_path, lista, TEXTOS, 0, bot.GUARDAR_RAPIDO
        )
    assert NO_CONFIRMO in caplog.text
    assert "2 ítems seguidos sin guardar" in cifras["detenido"]
    assert falso.intentos_de_guardar == 2 and cifras[bot.PARCIAL] == 1


class _BotonQueNoConfirma:
    """Un «Buscar» cuyo clic se vence las primeras `veces` veces."""

    def __init__(self, veces: int) -> None:
        self.veces, self.clics = veces, 0

    def click(self) -> None:
        self.clics += 1
        if self.clics <= self.veces:
            raise bot.PlaywrightTimeout("Locator.click: Timeout 10000ms exceeded.")


def test_buscar_sin_confirmar_mira_antes_de_oprimir_otra_vez(monkeypatch):
    # La búsqueda corrió aunque el clic no se confirmó: no se oprime otra vez.
    monkeypatch.setattr(bot, "_esperar_cambio", lambda *args: True)
    boton = _BotonQueNoConfirma(veces=99)
    bot._oprimir_buscar(None, boton, {}, [], "AUTORIZACIONES")
    assert boton.clics == 1

    # No corrió: se oprime otra vez, y el segundo clic sí se confirma.
    monkeypatch.setattr(bot, "_esperar_cambio", lambda *args: False)
    boton = _BotonQueNoConfirma(veces=1)
    bot._oprimir_buscar(None, boton, {}, [], "AUTORIZACIONES")
    assert boton.clics == 2

    # Nunca corre: después de los intentos se detiene y lo dice.
    boton = _BotonQueNoConfirma(veces=99)
    with pytest.raises(bot.ErrorPortal, match=r"\(TARIFAS / TA0101\): lo oprimí 3 veces"):
        bot._oprimir_buscar(None, boton, {}, [], "TARIFAS / TA0101")
    assert boton.clics == bot.INTENTOS_BUSCAR == 3


# El 17-12-2026 pasó lo mismo con «Ingresar», en la verificación de lo fusionado ese día:
# test_masivo_contesta_la_lista_y_sigue_donde_iba[ventana] falló al entrar con «Locator.click:
# Timeout 10000ms exceeded … performing click action», y corrida sola pasó tres de tres veces.
# Aquí la página se queda ocupada al oprimir «Ingresar» más que los 10 s que estas pruebas
# esperan un clic. Sin el arreglo, falla con ese mensaje.
NO_CONFIRMO_INGRESAR = "El navegador no confirmó a tiempo el clic en «Ingresar»"


def test_entra_aunque_el_navegador_tarde_en_atender_ingresar(pagina_real, monkeypatch, caplog):
    with caplog.at_level(logging.INFO, logger=bot.logger.name):
        falso = _portal_para_guardar(pagina_real, monkeypatch, ingresar_ocupado_ms=OCUPADO_MS)
    assert NO_CONFIRMO_INGRESAR in caplog.text  # la demora sí ocurrió
    assert bot.hay_sesion(pagina_real)
    # El clic llegó cuando el navegador se desocupó: una sola entrada, sin volver a oprimir.
    assert falso.cuantas("POST", r"/cuentas/Login$") == 1


def test_si_no_entra_dice_que_el_clic_no_se_confirmo(pagina_real, monkeypatch):
    # Con la clave mala el portal no deja entrar: el mensaje dice también lo del clic, para
    # que no se busque el problema solo en el usuario y la clave.
    monkeypatch.setattr(bot, "PORTAL_BASE", BASE)
    monkeypatch.setattr(bot, "ESPERA_LOGIN_S", 1.0)
    pagina_real.set_default_timeout(10000)
    falso = PortalDeMentiras(pagina_real, ingresar_ocupado_ms=OCUPADO_MS)
    with pytest.raises(bot.ErrorPortal, match="no había confirmado el clic en «Ingresar»"):
        bot.iniciar_sesion(pagina_real, "malo", "clave")
    assert falso.cuantas("POST", r"/cuentas/Login$") == 0


class _EntradaQueNoConfirma:
    """Un «Ingresar» (o la clave, para Enter) cuyo clic se vence, o no."""

    def __init__(self, confirma: bool) -> None:
        self.confirma, self.veces = confirma, 0

    def click(self, **_) -> None:
        self.veces += 1
        if not self.confirma:
            raise bot.PlaywrightTimeout("Locator.click: Timeout 10000ms exceeded.")

    def press(self, tecla: str) -> None:
        assert tecla == "Enter"
        self.click()


def test_ingresar_sin_confirmar_no_se_oprime_otra_vez(caplog):
    boton = _EntradaQueNoConfirma(confirma=False)
    with caplog.at_level(logging.INFO, logger=bot.logger.name):
        assert bot._oprimir_ingresar(boton, None) is False
    assert boton.veces == 1 and NO_CONFIRMO_INGRESAR in caplog.text
    # Sin botón se oprime Enter en la clave, y pasa lo mismo.
    clave = _EntradaQueNoConfirma(confirma=False)
    assert bot._oprimir_ingresar(None, clave) is False and clave.veces == 1
    # Confirmado a tiempo: una vez.
    boton = _EntradaQueNoConfirma(confirma=True)
    assert bot._oprimir_ingresar(boton, None) is True and boton.veces == 1


@pytest.mark.parametrize("forma", FORMAS)
def test_nunca_escoge_una_opcion_que_abriria_aceptar_la_glosa(
    pagina_real, monkeypatch, tmp_path, forma
):
    """Si «Subsanada…» no trae el valor 999, el robot no la escoge: otro valor abre
    «Confirmar glosa», que acepta la glosa."""
    falso = _portal_para_guardar(pagina_real, monkeypatch, valor_cambiado=True)
    href = f"{BASE}/cuentas//Auditoria/RespustaGlosa/g-564579"
    bot.abrir_factura(pagina_real, href, "HUS564579", TEXTOS.opcion)
    item = bot.leer_items(pagina_real, TEXTOS)[0]
    guardar = GUARDADORES[forma]
    resultado = guardar(pagina_real, item, bot.decidir(item, TEXTOS), TEXTOS)
    assert resultado["resultado"] == bot.NO_GUARDADO and "997" in resultado["detalle"]
    assert pagina_real.evaluate("() => window.__abrio_confirmar || 0") == 0
    assert falso.intentos_de_guardar == 0


def test_rapido_si_se_abre_otra_ventana_la_cierra_sin_oprimir_y_se_detiene(
    pagina_real, monkeypatch, tmp_path
):
    """Si el portal abriera «Confirmar glosa» con el 999, el robot no oprime nada."""
    falso = _portal_para_guardar(pagina_real, monkeypatch)
    href = f"{BASE}/cuentas//Auditoria/RespustaGlosa/g-564579"
    bot.abrir_factura(pagina_real, href, "HUS564579", TEXTOS.opcion)
    # El portal «cambia»: la lista abre siempre la ventana que acepta la glosa.
    pagina_real.evaluate(
        """() => { const viejo = window.abrirJustificacionGlosa;
        window.abrirJustificacionGlosa = (sel, id, v, c) => {
          const o = sel.value; sel.value = '1'; viejo(sel, id, v, c); sel.value = o; }; }"""
    )
    item = bot.leer_items(pagina_real, TEXTOS)[0]
    with pytest.raises(bot.ErrorPortal, match="Confirmar glosa"):
        bot.guardar_item_rapido(pagina_real, item, bot.decidir(item, TEXTOS), TEXTOS)
    assert pagina_real.evaluate("() => window.__abrio_confirmar || 0") == 1
    assert falso.cuantas("POST", r"Servicios/Index|GuardarRespuestaGlosa") == 0
    assert not pagina_real.locator("#modal_xlarge").is_visible()


# ─── El masivo en varias ventanas (versión D) ───────────────────────────────


class TestLasPartes:
    @pytest.mark.parametrize(
        "texto, esperada",
        [("2/3", (2, 3)), ("2de3", (2, 3)), (" 1 de 4 ", (1, 4)), ("1/1", (1, 1))],
    )
    def test_se_escribe_como_se_dice(self, texto, esperada):
        assert bot.leer_parte(texto) == esperada

    @pytest.mark.parametrize("texto", ["0/3", "4/3", "1/7", "tres", "", "1-3"])
    def test_lo_que_no_es_una_parte(self, texto):
        with pytest.raises(bot.ErrorDeConfiguracion):
            bot.leer_parte(texto)

    @pytest.mark.parametrize("total", [0, 1, 5, 7, 1189])
    @pytest.mark.parametrize("cuantas", [1, 2, 3, 4, 6])
    def test_entre_todas_cubren_la_lista_sin_repetir(self, total, cuantas):
        lista = [f"HUS{570000 + i}" for i in range(total)]
        partes = [bot.facturas_de_la_parte(lista, (k, cuantas)) for k in range(1, cuantas + 1)]
        assert sum(partes, []) == lista  # todas, una sola vez y en el orden de la lista
        tamanos = [len(p) for p in partes]
        assert max(tamanos) - min(tamanos) <= 1

    def test_sin_parte_es_la_lista_entera(self):
        assert bot.facturas_de_la_parte(["HUS1", "HUS2"], None) == ["HUS1", "HUS2"]


@pytest.fixture
def sin_navegador(monkeypatch):
    def no_debia(*a, **k):
        pytest.fail("no debía llegar al navegador")

    monkeypatch.setattr(bot, "_exigir_playwright", no_debia)
    monkeypatch.setattr(bot, "sync_playwright", no_debia)


class TestElMasivoPideSuPiloto:
    def test_parte_solo_en_el_masivo(self, sin_navegador, capsys):
        assert bot.main(["--piloto", "--solo", "HUS564579", "--parte", "1/2"]) == 2
        assert "solo para el masivo" in capsys.readouterr().out

    def test_una_parte_que_no_existe(self, sin_navegador, tmp_path, capsys):
        argumentos = [
            "--masivo",
            "--solo",
            "HUS564579",
            "--salida",
            str(tmp_path),
            "--parte",
            "4/3",
        ]
        assert bot.main(argumentos) == 2
        assert "--parte 4/3" in capsys.readouterr().out

    def test_el_piloto_de_la_version_c_no_sirve_para_el_rapido(
        self, sin_navegador, tmp_path, capsys
    ):
        # El piloto_ok.json de la C no dice cómo guardó: guardaba con el ratón («ventana»).
        (tmp_path / "piloto_ok.json").write_text('{"version": "19-11-2026-C"}', encoding="utf-8")
        assert bot.main(["--masivo", "--solo", "HUS564579", "--salida", str(tmp_path)]) == 2
        salida = capsys.readouterr().out
        assert "«ventana»" in salida and "«rapido»" in salida and "--piloto" in salida

    def test_un_piloto_rapido_no_sirve_para_guardar_con_la_ventana(
        self, sin_navegador, tmp_path, capsys
    ):
        (tmp_path / "piloto_ok.json").write_text('{"modo_guardar": "rapido"}', encoding="utf-8")
        argumentos = [
            "--masivo",
            "--solo",
            "HUS1",
            "--salida",
            str(tmp_path),
            "--guardar",
            "ventana",
        ]
        assert bot.main(argumentos) == 2
        assert "--guardar ventana" in capsys.readouterr().out

    def test_por_defecto_guarda_rapido_y_el_piloto_es_de_tres_items(self):
        args = bot.construir_parser().parse_args(["--piloto", "--solo", "HUS564579"])
        assert args.guardar == bot.GUARDAR_RAPIDO and args.max_items == 3 == bot.MAX_ITEMS_PILOTO


def test_masivo_por_partes_cada_ventana_con_su_avance(pagina_real, monkeypatch, tmp_path):
    falso = _portal_para_guardar(pagina_real, monkeypatch)
    lista = bot.facturas_de_texto("HUS564579, HUS561840")
    carpeta = tmp_path / "MASIVO"
    uno = bot.masivo(pagina_real, carpeta, tmp_path, lista, TEXTOS, parte=(1, 2))
    assert uno[bot.RESPONDIDA] == 1 and uno["facturas"] == 1 and uno[bot.GUARDADO] == 2
    assert (carpeta / "avance_masivo_parte1de2.json").is_file()
    assert Path(uno["informe"]).name.endswith("_parte1de2.xlsx")
    # La primera ventana dejó ubicada, de paso, la factura de la segunda: la segunda no
    # vuelve a recorrer el buscador.
    indice = json.loads((tmp_path / "indice_facturas.json").read_text(encoding="utf-8"))
    assert indice["HUS561840"]["href"].endswith("/g-561840")
    busquedas = falso.cuantas("GET", r"RespuestaGlosaIndividual$")
    dos = bot.masivo(pagina_real, carpeta, tmp_path, lista, TEXTOS, parte=(2, 2))
    assert dos[bot.RESPONDIDA] == 1 and dos[bot.GUARDADO] == 1
    assert falso.cuantas("GET", r"RespuestaGlosaIndividual$") == busquedas
    assert set(falso.respuestas) == {"g-564579-i1", "g-564579-i2", "g-561840-i1"}


def test_una_ventana_no_reabre_lo_que_otra_corrida_ya_respondio(pagina_real, monkeypatch, tmp_path):
    falso = _portal_para_guardar(pagina_real, monkeypatch)
    lista = bot.facturas_de_texto("HUS561840")
    carpeta = tmp_path / "MASIVO"
    bot.masivo(pagina_real, carpeta, tmp_path, lista, TEXTOS)  # sin partes: avance_masivo.json
    abiertas = falso.cuantas("GET", r"/RespustaGlosa/g-561840$")
    cifras = bot.masivo(pagina_real, carpeta, tmp_path, lista, TEXTOS, parte=(1, 1))
    assert falso.cuantas("GET", r"/RespustaGlosa/g-561840$") == abiertas
    assert cifras[bot.RESPONDIDA] == 1 and cifras[bot.GUARDADO] == 0  # la guardó la otra
    avance = json.loads((carpeta / "avance_masivo_parte1de1.json").read_text(encoding="utf-8"))
    assert "avance_masivo.json" in avance["facturas"]["HUS561840"]["detalle"]


def test_rapido_si_se_cierra_la_sesion_no_da_nada_por_guardado_y_lo_dice(
    pagina_real, monkeypatch, tmp_path
):
    """Con la sesión cerrada, el portal desvía el guardado a la página de entrada. Pase lo
    que pase con ese guardado, la recarga de la factura muestra la entrada: el robot no da
    nada por guardado y se detiene diciendo qué pasó (puede pasar con varias ventanas del
    mismo usuario). Ojo: aquí el desvío sale como error del guardado; el aviso de «desvió»
    de JS_GUARDAR_RAPIDO (redirectEnd) solo se ve contra el portal de verdad."""
    falso = _portal_para_guardar(pagina_real, monkeypatch, sesion_se_cierra=True)
    (tmp_path / "piloto_ok.json").write_text("{}", encoding="utf-8")
    lista = bot.facturas_de_texto("HUS564579, HUS564087")
    cifras = bot.masivo(pagina_real, tmp_path / "MASIVO", tmp_path, lista, TEXTOS)
    assert "se cerró la sesión" in cifras["detenido"]
    assert falso.respuestas == {} and cifras[bot.GUARDADO] == 0
    assert cifras[bot.RESPONDIDA] == 0 and cifras["con_error"] == 1
    assert falso.cuantas("GET", r"/RespustaGlosa/g-564087$") == 0  # ni abrió la segunda
