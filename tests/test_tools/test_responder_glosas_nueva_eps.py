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
import os
import re
import sys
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
    """NE-02: se pegan sin cambiar una letra."""

    def test_cinco_textos_con_su_largo_de_siempre(self):
        largos = {k: len(v) for k, v in TEXTOS.por_agrupador.items()}
        assert largos == {
            "TARIFAS": 874,
            "COBERTURA": 861,
            "SOPORTES": 777,
            "FACTURACIÓN": 828,
            "AUTORIZACIONES": 1047,
        }

    def test_cada_texto_trae_la_nota_y_termina_igual(self):
        for texto in TEXTOS.por_agrupador.values():
            assert texto.startswith("E.S.E. HUS NO ACEPTA GLOSA")
            assert "NOTA: DE CONFORMIDAD CON EL ARTÍCULO 57 DE LA LEY 1438 DE 2011" in texto
            assert texto.endswith("QUEDANDO LA FACTURA EN FIRME PARA SU INMEDIATO PAGO")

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


class TestLoQueTodaviaNo:
    @pytest.fixture
    def sin_navegador(self, monkeypatch):
        def no_debia(*a, **k):
            pytest.fail("no debía llegar al navegador")

        monkeypatch.setattr(bot, "_exigir_playwright", no_debia)
        monkeypatch.setattr(bot, "sync_playwright", no_debia)

    @pytest.mark.parametrize("modo", ["--piloto", "--masivo"])
    def test_guardar_se_niega_y_dice_que_hacer(self, sin_navegador, modo, capsys):
        assert bot.main([modo, "--solo", "HUS564579"]) == 2
        salida = capsys.readouterr().out
        assert "todavía no está habilitado" in salida and "--reconocer" in salida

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
        assert texto.count("--con-cabeza --entrar-a-mano") == 2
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
        for paso in ("Paso 1", "Paso 2", "Paso 3", "Paso 4", "Paso 5"):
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
    "SOPORTES": [["SO0101", "SO0101 - Falta soporte…"]],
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
    ("HUS564087", "g-564087", [("TA0201", False), ("FA0101", False)]),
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
      f.n + '</td><td><a class="btn" target="_blank" href="/cuentas//Auditoria/RespuestaGlosa/' +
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
</script>"""

FACTURA = """<h5>Respuesta a Glosa</h5><div class="card">N. Factura: __FACTURA__</div>
<ul class="nav-tabs"><li><a class="nav-link">1. Radicado</a></li>
<li><a class="nav-link active">2. Glosas</a></li></ul>
<div id="radicado" style="display:none">Paciente: PACIENTE DE PRUEBA PEREZ. Documento 1098765432</div>
<input placeholder="Buscar por código de glosa (101, 202, ...)">
<table id="glosas"><thead><tr><th>#</th><th>Glosa Glosas (__N__)</th><th>Ítem</th><th>Campo</th>
<th>Valor glosado</th></tr></thead><tbody>
<tr class="grupo"><td colspan="5">- Encabezados (0)</td></tr>
<tr class="grupo"><td colspan="5">- Ítems (__N__)</td></tr>
__ITEMS__
</tbody></table>
<button id="guardar" class="btn btn-primary" onclick="guardarRespuesta()">Guardar respuesta</button>
<script>
function guardarRespuesta() { fetch('/cuentas/Auditoria/GuardarRespuesta', {method: 'POST', body: '{}'}); }
document.querySelectorAll('select.respuesta').forEach(s => s.addEventListener('change', () => {
  const j = s.parentElement.querySelector('.justificacion');
  if (j) j.style.display = s.value ? 'block' : 'none';
  fetch('/cuentas/Auditoria/GuardarBorrador', {method: 'POST',
    body: JSON.stringify({item: s.dataset.item, opcion: s.value})}).catch(() => {});
}));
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


def _html_factura(factura: str, items: list[tuple[str, bool]], campo_fijo: bool = False) -> str:
    """campo_fijo: cada ítem trae a la vista un «valor aceptado» y al escoger la opción
    no aparece nada nuevo (para probar que la sonda no escribe donde no debe)."""
    justificacion = (
        '<input type="text" class="valor-aceptado" placeholder="Valor aceptado">'
        if campo_fijo
        else '<div class="justificacion" style="display:none"><textarea maxlength="1000" '
        'class="form-control"></textarea></div>'
    )
    renglones = []
    for n, (codigo, respondido) in enumerate(items, start=1):
        opciones = "".join(
            '<option value="{}"{}>{}</option>'.format(
                i or "", " selected" if respondido and i == 1 else "", o
            )
            for i, o in enumerate(OPCIONES)
        )
        renglones.append(
            f'<tr class="item"><td>{n}</td><td><b>{codigo}</b> - Descripción de la glosa {n}. '
            f"<small>Robot (2026-10-07 04:42:26 am)</small><div>Observaciones del auditor</div>"
            f'<div>Sin observaciones</div><span class="badge">Aprobado Parcial</span>'
            f'<label>Respuesta a glosa</label><select class="respuesta" data-item="43205776{n}">'
            f"{opciones}</select>"
            f"{justificacion}</td><td>43205776{n}</td><td>Valor</td>"
            f"<td>$ {n}96.700</td></tr>"
        )
    return _pagina(
        FACTURA.replace("__FACTURA__", factura)
        .replace("__N__", str(len(items)))
        .replace("__ITEMS__", "".join(renglones))
    )


class PortalDeMentiras:
    """Atiende http://neps.prueba/** con route.fulfill y anota cada petición."""

    def __init__(self, page, exige_codigo: bool = False, campo_fijo: bool = False) -> None:
        self.peticiones: list[tuple[str, str]] = []
        self.campo_fijo = campo_fijo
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
        opciones_agr = "".join(
            f'<option value="{i}">{a}</option>' for i, a in enumerate(AGRUPADORES, 1)
        )
        self.buscador = _pagina(
            BUSCADOR.replace("__AGR__", opciones_agr).replace("__DATOS__", json.dumps(datos))
        )
        page.route(f"{BASE}/**", self._atender)

    def _atender(self, route) -> None:
        req = route.request
        ruta = urlparse(req.url).path
        self.peticiones.append((req.method, ruta))
        if req.method != "GET":
            route.fulfill(status=200, body="{}", content_type="application/json")
            return
        cuerpo = None
        if ruta in ("/cuentas/", "/cuentas"):
            cuerpo = _pagina(LOGIN, menu=False)
        elif ruta == "/cuentas/Home/Index":
            cuerpo = _pagina("<h4>Dashboard</h4>", aviso=True)
        elif ruta == "/cuentas/RespuestaIps/RespuestaGlosaIndividual":
            cuerpo = self.buscador
        elif ruta == "/cuentas/RespuestaIps/RespuestaGlosaMasiva":
            cuerpo = _pagina(MASIVA)
        else:
            m = re.search(r"/Auditoria/RespuestaGlosa/([\w-]+)$", ruta)
            if m:
                for factura, guid, items in FACTURAS:
                    if guid == m.group(1):
                        cuerpo = _html_factura(factura, items, self.campo_fijo)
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
    assert factura["conteos"]["glosas"] == 6 and factura["items_leidos"] == 6
    assert factura["por_decision"] == {
        bot.POR_CONTESTAR: 2,
        bot.NO_SE_CONTESTA: 2,
        bot.YA_RESPONDIDO: 1,
        bot.SIN_REGLA: 1,
        bot.BLOQUEADO: 0,
    }
    sonda = informe["sonda"]
    assert sonda["hecha"] and sonda["opcion"]["ok"]
    assert sonda["item"]["codigo"] == "AU0101"
    assert [c["tag"] for c in sonda["campos_nuevos"]] == ["textarea"]
    # el texto de AUTORIZACIONES (1047 letras) no cabe en un campo de 1000
    assert sonda["texto"] == {
        "letras_del_texto": 1047,
        "letras_que_quedaron": 1000,
        "maxlength": "1000",
        "quedo_completo": False,
    }
    # el portal quiso guardar al escoger la opción: se atajó y nunca llegó
    assert [b["url"] for b in sonda["bloqueadas"]] == ["/cuentas/Auditoria/GuardarBorrador"]
    assert falso.cuantas("POST", r"GuardarBorrador|GuardarRespuesta") == 0
    # después de la prueba la factura se recargó: lo escogido se perdió
    assert falso.cuantas("GET", r"/RespuestaGlosa/g-564579$") >= 2
    assert informe["respuesta_masiva"]["campos_de_archivo"] == 1
    assert "Descargar plantilla" in [e["texto"] for e in informe["respuesta_masiva"]["enlaces"]]

    esqueleto = (carpeta / "esqueleto_05_factura.html").read_text(encoding="utf-8")
    assert "AU0101" in esqueleto and "Subsanada (Glosa o devolución no aceptada)" in esqueleto
    for dato in ("PACIENTE", "PEREZ", "1098765432", "432057761"):
        assert dato not in esqueleto
    scripts = (carpeta / "scripts_05_factura.txt").read_text(encoding="utf-8")
    assert "GuardarRespuesta" in scripts and "GuardarBorrador" in scripts
    items = json.loads((carpeta / "items_HUS564579.json").read_text(encoding="utf-8"))
    assert [i["codigo"] for i in items["items"]] == [
        "AU0101",
        "TA0101",
        "CL0201",
        "SO0101",
        "XX0101",
        "SA0101",
    ]
    assert items["items"][0]["item_portal"] == "432057761"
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
    assert falso.cuantas("POST", r".") == 1  # solo la entrada: el simulacro no escribe

    # Segunda corrida con la misma carpeta: las dos leídas no se vuelven a abrir.
    antes = falso.cuantas("GET", r"/RespuestaGlosa/")
    otra = bot.simulacro(page, carpeta, lista, TEXTOS)
    assert falso.cuantas("GET", r"/RespuestaGlosa/") == antes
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
    assert avance.indice["HUS564087"]["href"].endswith("/RespuestaGlosa/g-564087")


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
    assert "Envíos atajados: 1." in texto
    assert "tiene 1047 letras; el campo se quedó con 1000 (tope del campo: 1000)." in texto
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
