"""La página de «Facturas Conciliadas» del SIMED cambió: la nota va en una tabla.

09-11-2026, acta 910 del Dispensario. El piloto de la nota 337442 se paró con
TIMEOUT: el robot buscaba el campo único «Nota Credito Conciliacion»
(`FCTNOTCRECONGLO`) y la página ahora trae una tabla, «Nota Credito
Conciliación Glosa», con una fila por nota y un botón de soportes en cada una.

Los nombres salen del volcado que Yesid hizo en el PC, en la HUS404136:

    tr    Gridlevel1ContainerRow_0001
    input FCTNCNRO_0001      ← la nota
    img   vCSOPORTES_0001    ← su botón de soportes
    span  Gridlevel1Container_NewRow  «[Nueva fila]»

Aquí no hay navegador, así que la página se imita con esos mismos nombres.
Lo que importa probar: en qué fila se escribe, que nunca se escribe encima de
otra nota, que no se duplica la que ya está, y que los soportes se abren desde
ESA fila.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import cargar_soportes_simed as bot  # noqa: E402

F = bot.FilaNota


# ─── La decisión: en qué fila va la nota ─────────────────────────────────────


def test_la_tabla_vacia_usa_la_primera_fila():
    filas = [F("0001", "", True), F("0002", "", True), F("0003", "", True)]
    assert bot.escoger_fila(filas, "337442") == ("0001", False)


def test_nunca_escribe_encima_de_otra_nota():
    """El caso de la captura de Yesid: la fila 1 tenía la 306287."""
    filas = [F("0001", "306287", True), F("0002", "", True)]
    assert bot.escoger_fila(filas, "337442") == ("0002", False)


def test_si_la_nota_ya_esta_no_la_vuelve_a_escribir():
    """Si una corrida anterior ya la guardó, se usa esa fila: no se duplica."""
    filas = [F("0001", "337442", False), F("0002", "", True)]
    assert bot.escoger_fila(filas, "337442") == ("0001", True)


def test_la_misma_nota_escrita_igual_se_reusa():
    filas = [F("0001", "NCDGH337442", False), F("0002", "", True)]
    assert bot.escoger_fila(filas, "NCDGH337442") == ("0001", True)
    assert bot.escoger_fila(filas, "ncdgh337442") == ("0001", True)


def test_la_fila_con_la_nota_sin_prefijo_para_el_robot():
    """La HUS523897 del 09-11: la fila 1 quedó con «337442» y el CUV no le
    cuadra. El robot no la reusa, no escribe otra al lado y no la borra:
    para y dice qué hacer."""
    filas = [F("0001", "337442", True), F("0002", "", True)]
    with pytest.raises(bot.NotaConOtroNumero) as e:
        bot.escoger_fila(filas, "NCDGH337442")
    assert (e.value.sufijo, e.value.valor, e.value.nota) == ("0001", "337442", "NCDGH337442")
    assert "Bórrela a mano con la X" in str(e.value)


def test_si_el_robot_no_tiene_el_numero_completo_no_manda_a_borrar():
    """Al revés: la fila tiene el número bueno y al robot le faltó el XML."""
    with pytest.raises(bot.NotaConOtroNumero) as e:
        bot.escoger_fila([F("0001", "NCDGH337442", False)], "337442")
    assert "Bórrela" not in str(e.value)
    assert "XML" in str(e.value)


def test_una_fila_vacia_que_no_se_deja_escribir_se_salta():
    filas = [F("0001", "", False), F("0002", "", True)]
    assert bot.escoger_fila(filas, "337442") == ("0002", False)


def test_si_todas_tienen_otra_nota_hay_que_pedir_nueva_fila():
    filas = [F(f"000{i}", f"30000{i}", True) for i in range(1, 6)]
    assert bot.escoger_fila(filas, "337442") is None


def test_un_numero_parecido_no_es_la_misma_nota():
    """337442 no es 3374420 ni 33744: se compara el número entero."""
    filas = [F("0001", "3374420", True), F("0002", "33744", True), F("0003", "", True)]
    assert bot.escoger_fila(filas, "337442") == ("0003", False)


# ─── Los nombres son los del volcado real ────────────────────────────────────


def test_los_nombres_son_los_que_trae_la_pagina():
    assert bot._sel_nota_fila("0001") == "#FCTNCNRO_0001"
    assert bot._sel_soportes_fila("0003") == "#vCSOPORTES_0003"
    assert "FCTNCNRO_" in bot._SEL_NOTA_TABLA
    assert "Gridlevel1Container_NewRow" in bot._SEL_NUEVA_FILA


# ─── Una página de mentiras con la misma tabla ───────────────────────────────


class _Campo:
    def __init__(self, ident: str, valor: str = "", editable: bool = True, visible: bool = True):
        self.ident, self.valor, self.editable, self.visible = ident, valor, editable, visible

    def is_visible(self):
        return self.visible

    def get_attribute(self, nombre):
        return self.ident if nombre == "id" else None

    def input_value(self, timeout=None):
        return self.valor

    def is_editable(self):
        return self.editable


class _Grupo:
    def __init__(self, pagina: _Pagina, sel: str):
        self.pagina, self.sel = pagina, sel

    def _todos(self):
        return self.pagina.campos if self.sel == bot._SEL_NOTA_TABLA else []

    def count(self):
        return len(self._todos())

    def nth(self, i):
        return self._todos()[i]

    @property
    def first(self):
        return self

    def filter(self, **_):
        return self

    def wait_for(self, state=None, timeout=None):
        if not self._todos():
            raise bot.PlaywrightTimeout("la página no tiene la tabla")

    def click(self, timeout=None):
        self.pagina.clics.append(self.sel)
        if self.sel == bot._SEL_NUEVA_FILA:
            n = len(self.pagina.campos) + 1
            self.pagina.campos.append(_Campo(f"FCTNCNRO_{n:04d}"))


class _Pagina:
    def __init__(self, campos):
        self.campos = list(campos)
        self.clics: list[str] = []

    def locator(self, sel):
        return _Grupo(self, sel)

    def wait_for_timeout(self, ms):
        pass

    def wait_for_selector(self, *a, **k):
        pass

    def wait_for_url(self, *a, **k):
        pass

    def wait_for_load_state(self, *a, **k):
        pass


def _tabla(*valores):
    return _Pagina(_Campo(f"FCTNCNRO_{i:04d}", v) for i, v in enumerate(valores, start=1))


@pytest.fixture
def escritas(monkeypatch):
    """Lo que el robot escribió, y en qué casilla."""
    hechas: list[tuple[str, str]] = []
    monkeypatch.setattr(
        bot, "_escribir_en", lambda page, campo, nota, ctx: hechas.append((campo.sel, nota))
    )
    return hechas


def test_sin_la_tabla_se_usa_el_campo_de_antes():
    """Una factura que todavía muestre la página vieja sigue por el camino de siempre."""
    assert bot.fila_de_la_nota(_Pagina([]), "337442") is None


def test_escribe_en_la_primera_libre_y_no_toca_la_otra(escritas):
    pagina = _tabla("306287", "", "", "", "")
    assert bot._nota_en_la_tabla(pagina, "337442", "pasada 1") == "0002"
    assert escritas == [("#FCTNCNRO_0002", "337442")]


def test_la_que_ya_esta_no_se_escribe(escritas):
    pagina = _tabla("337442", "", "", "", "")
    assert bot._nota_en_la_tabla(pagina, "337442", "pasada 2") == "0001"
    assert escritas == []


def test_con_las_cinco_ocupadas_pide_nueva_fila(escritas):
    pagina = _tabla("300001", "300002", "300003", "300004", "300005")
    assert bot._nota_en_la_tabla(pagina, "337442", "pasada 1") == "0006"
    assert bot._SEL_NUEVA_FILA in pagina.clics
    assert escritas == [("#FCTNCNRO_0006", "337442")]


def test_si_ni_la_nueva_fila_aparece_se_para(monkeypatch, escritas):
    pagina = _tabla("300001")
    monkeypatch.setattr(_Grupo, "click", lambda self, timeout=None: None)  # la fila nunca aparece
    monkeypatch.setattr(bot, "_screenshot_debug", lambda *a, **k: None)
    with pytest.raises(bot.PlaywrightTimeout):
        bot._nota_en_la_tabla(pagina, "337442", "pasada 1")
    assert escritas == []


# ─── Los soportes se abren desde ESA fila ────────────────────────────────────


def test_los_soportes_se_abren_desde_la_fila_de_la_nota(monkeypatch):
    pagina = _tabla("306287", "337442")
    subidos: list[dict] = []

    class _Iframe:
        def locator(self, sel):
            return self

        @property
        def first(self):
            return self

    monkeypatch.setattr(bot, "_cerrar_modal_mensajes", lambda *a, **k: "")
    monkeypatch.setattr(bot, "_esperar_iframe_soportes", lambda page: _Iframe())
    monkeypatch.setattr(bot, "soportes_con_numero", lambda info, nota: info)
    monkeypatch.setattr(
        bot, "subir_y_esperar_los_tres", lambda page, ifr, fi, info: subidos.append(info)
    )
    monkeypatch.setattr(bot, "_confirmar_modal_soportes", lambda *a, **k: None)
    info = {"nota": "337442", "factura": "HUS523897"}

    assert bot._soportes_de_la_fila(pagina, info, "337442", "0002") == "soportes_subidos"
    assert pagina.clics == ["#vCSOPORTES_0002"], "abrió los soportes de otra fila"
    assert subidos == [info], "no subió los tres con la espera de «Activo»"


# ─── Las dos pasadas van por la tabla, y la respuesta de glosa no cambia ─────


def test_la_pasada_1_va_por_la_tabla_en_conciliadas(monkeypatch):
    llamadas = []
    monkeypatch.setattr(bot, "_nota_en_la_tabla", lambda page, nota, ctx: "0002")
    monkeypatch.setattr(
        bot,
        "_soportes_de_la_fila",
        lambda page, info, nota, suf: llamadas.append((nota, suf)) or "ok",
    )
    info = {"nota": "337442", "factura": "HUS523897"}
    assert bot.ingresar_nota_y_subir(_Pagina([]), info, "conciliadas") == "ok"
    assert llamadas == [("337442", "0002")]


def test_la_respuesta_de_glosa_no_mira_la_tabla(monkeypatch):
    def no_debia(*a, **k):
        raise AssertionError("la pantalla de respuesta de glosa no tiene esta tabla")

    class _Alto(Exception):
        pass

    def alto(*a, **k):
        raise _Alto

    monkeypatch.setattr(bot, "_nota_en_la_tabla", no_debia)
    monkeypatch.setattr(bot, "numero_para_el_portal", lambda info, p: "NCDGH336292")
    monkeypatch.setattr(bot, "comprobar_valor_aceptado", lambda page, info: None)
    monkeypatch.setattr(bot, "campo_nota_de", alto)
    with pytest.raises(_Alto):
        bot.ingresar_nota_y_subir(_Pagina([]), {"nota": "336292"}, "rta-glosa")


def test_la_pasada_2_no_reescribe_la_nota_guardada_y_confirma(monkeypatch):
    viejo = []
    monkeypatch.setattr(bot, "_nota_en_la_tabla", lambda page, nota, ctx: "0001")
    monkeypatch.setattr(bot, "_retipear_campo_viejo", lambda *a: viejo.append(a))
    pagina = _Pagina([])
    bot.guardar_nc_segunda_pasada(pagina, {"nota": "337442"}, "conciliadas")
    assert viejo == [], "usó el campo de antes estando la tabla"
    assert pagina.clics, "no pulsó Confirmar para guardar"


def test_la_pasada_2_sin_tabla_usa_el_campo_de_antes(monkeypatch):
    viejo = []
    monkeypatch.setattr(bot, "_nota_en_la_tabla", lambda page, nota, ctx: None)
    monkeypatch.setattr(bot, "_retipear_campo_viejo", lambda *a: viejo.append(a))
    bot.guardar_nc_segunda_pasada(_Pagina([]), {"nota": "337442"}, "conciliadas")
    assert len(viejo) == 1


# ─── 09-11, segundo piloto: el número completo y el rechazo al Confirmar ─────
#
# Con «337442» en la fila, el PDF y el XML quedaron «Activo» (10:58) pero el CUV
# no: al Confirmar la ventanita, el portal abrió su «RESULTADO DE ERRORES»:
# «El Numero de la NC no corresponde con el reportado ante el Ministerio -
# HUS523897». El Ministerio la tiene como «NCDGH337442».


def _xml_de_la_nota(tmp_path: Path, numero: str = "NCDGH337442") -> Path:
    xml = tmp_path / "XML_337442_HUS523897.xml"
    xml.write_text(
        f"<CreditNote><cbc:ID>HUS523897</cbc:ID><cbc:ID>{numero}</cbc:ID></CreditNote>",
        encoding="utf-8",
    )
    return xml


def test_el_numero_completo_sale_del_xml(tmp_path):
    info = {"nota": "337442", "xml": _xml_de_la_nota(tmp_path)}
    assert bot.numero_completo(info) == "NCDGH337442"


def test_si_la_carpeta_ya_trae_el_numero_completo_ese(tmp_path):
    assert bot.numero_completo({"nota": "ncdgh337442", "xml": None}) == "NCDGH337442"


def test_sin_el_numero_en_el_xml_avisa_y_deja_el_numero_solo(tmp_path, caplog):
    xml = tmp_path / "XML.xml"
    xml.write_text("<x><cbc:ID>HUS523897</cbc:ID></x>", encoding="utf-8")
    assert bot.numero_completo({"nota": "337442", "xml": xml}) == "337442"
    assert bot.numero_completo({"nota": "337442", "xml": None}) == "337442"
    assert "No hallé en el XML el número completo" in caplog.text


def test_en_el_campo_de_antes_tambien_va_el_numero_completo(tmp_path):
    """La página de un solo campo (la que sigue teniendo la Armada) también lo compara
    con el Ministerio: con «338135» dijo «El Numero de la NC no corresponde con el
    reportado ante el Ministerio - HUS551353» (26-11-2026). Las actas 858 y 869 se
    cargaron con el número solo, antes de que el portal lo comparara."""
    info = {"nota": "337442", "xml": _xml_de_la_nota(tmp_path)}
    assert bot.numero_para_el_portal(info, "conciliadas") == "NCDGH337442"


def test_la_pasada_1_escribe_en_la_tabla_el_numero_completo(monkeypatch, tmp_path):
    escrito, soportes = [], []
    monkeypatch.setattr(
        bot, "_nota_en_la_tabla", lambda page, nota, ctx: escrito.append(nota) or "0002"
    )
    monkeypatch.setattr(
        bot,
        "_soportes_de_la_fila",
        lambda page, info, nota, suf: soportes.append((nota, suf)) or "ok",
    )
    info = {"nota": "337442", "factura": "HUS523897", "xml": _xml_de_la_nota(tmp_path)}
    assert bot.ingresar_nota_y_subir(_Pagina([]), info, "conciliadas") == "ok"
    assert escrito == ["NCDGH337442"]
    assert soportes == [("NCDGH337442", "0002")], "los soportes deben llevar el mismo número"


def test_la_pasada_2_busca_la_fila_con_el_numero_completo(monkeypatch, tmp_path):
    buscado = []
    monkeypatch.setattr(
        bot, "_nota_en_la_tabla", lambda page, nota, ctx: buscado.append(nota) or "0002"
    )
    monkeypatch.setattr(bot, "_retipear_campo_viejo", lambda *a: None)
    info = {"nota": "337442", "factura": "HUS523897", "xml": _xml_de_la_nota(tmp_path)}
    bot.guardar_nc_segunda_pasada(_Pagina([]), info, "conciliadas")
    assert buscado == ["NCDGH337442"]


def test_en_la_hus523897_el_robot_para_sin_tocar_nada(monkeypatch, tmp_path, escritas):
    """Como quedó la HUS523897: fila 1 con «337442». No se escribe nada."""
    monkeypatch.setattr(bot, "_screenshot_debug", lambda *a, **k: None)
    info = {"nota": "337442", "factura": "HUS523897", "xml": _xml_de_la_nota(tmp_path)}
    with pytest.raises(bot.NotaConOtroNumero):
        bot.ingresar_nota_y_subir(_tabla("337442", "", "", "", ""), info, "conciliadas")
    assert escritas == []


def test_el_reporte_dice_nota_con_otro_numero(monkeypatch, tmp_path):
    for paso in ("ir_a_pantalla", "filtrar_por_factura", "abrir_factura"):
        monkeypatch.setattr(bot, paso, lambda *a, **k: None)
    monkeypatch.setattr(bot, "_screenshot_debug", lambda *a, **k: None)

    def para(page, info, pantalla):
        raise bot.NotaConOtroNumero("0001", "337442", "NCDGH337442")

    monkeypatch.setattr(bot, "ingresar_nota_y_subir", para)
    info = {
        "nota": "337442",
        "factura": "HUS523897",
        "factura_corta": "523897",
        "gestor": "DISPENSARIO",
        "carpeta": tmp_path,
        "xml": tmp_path / "x.xml",
        "json": tmp_path / "x.json",
    }
    registro = bot.procesar_una(_Pagina([]), info, "conciliadas")
    assert registro["estado"] == "NOTA_CON_OTRO_NUMERO"
    assert "337442" in registro["detalle"] and "NCDGH337442" in registro["detalle"]


# ─── El rechazo sale al Confirmar la ventanita, no mientras sube ─────────────


class _Marco:
    def __init__(self, url: str):
        self.url = url


def test_el_resultado_de_errores_al_confirmar_para_la_nota(monkeypatch):
    monkeypatch.setattr(bot, "_screenshot_debug", lambda *a, **k: None)
    pagina = _Pagina([])
    pagina.frames = [_Marco("https://auditool25.tool.com.co/archivos/Errores_Ar523897.pdf")]
    with pytest.raises(bot.SoporteRechazado, match="RESULTADO DE ERRORES") as e:
        bot._revisar_errores_al_confirmar(pagina, "337442")
    assert "Nota escrita: 337442" in str(e.value)


def test_si_la_ventanita_se_cierra_sin_error_se_sigue(monkeypatch):
    esperas = []
    pagina = _Pagina([])
    pagina.frames = [_Marco("https://auditool25.tool.com.co/wfacturasconciliadas.aspx")]
    pagina.wait_for_timeout = lambda ms: esperas.append(ms)
    bot._revisar_errores_al_confirmar(pagina, "NCDGH337442")
    assert len(esperas) == 1, "esperó de más con la ventanita ya cerrada"


def test_los_soportes_de_la_fila_paran_si_el_portal_rechaza_al_confirmar(monkeypatch):
    pagina = _tabla("NCDGH337442")
    pagina.frames = [_Marco("https://auditool25.tool.com.co/archivos/Errores_Ar523897.pdf")]
    monkeypatch.setattr(bot, "_screenshot_debug", lambda *a, **k: None)
    monkeypatch.setattr(bot, "_cerrar_modal_mensajes", lambda *a, **k: "")
    monkeypatch.setattr(bot, "_esperar_iframe_soportes", lambda page: _Pagina([]))
    monkeypatch.setattr(bot, "soportes_con_numero", lambda info, nota: info)
    monkeypatch.setattr(bot, "subir_y_esperar_los_tres", lambda *a, **k: None)
    monkeypatch.setattr(bot, "_confirmar_modal_soportes", lambda *a, **k: None)
    with pytest.raises(bot.SoporteRechazado):
        bot._soportes_de_la_fila(pagina, {"nota": "337442"}, "NCDGH337442", "0001")


# ─── La cola de la ventanita: subido no es «Activo» ──────────────────────────

_NC = Path("NC_NCDGH337442_HUS523897.pdf")
_XML = Path("XML_NCDGH337442_HUS523897.xml")
_CUV = Path("CUV_NCDGH337442_HUS523897.json")


def test_lo_agregado_queda_en_cola_y_lo_subido_pasa_a_descargas():
    filas = [
        ("template-upload fade in", "NC_NCDGH337442_HUS523897.pdf\n80.74 KB"),
        ("template-download fade in", "XML_NCDGH337442_HUS523897.xml\n41.36 KB"),
    ]
    en_cola, subidos = bot.estado_de_la_cola(filas, [_NC, _XML, _CUV])
    assert en_cola == [_NC]
    assert subidos == [_XML]


def test_una_fila_subida_con_error_no_cuenta_como_subida():
    filas = [("template-download fade in", "CUV_NCDGH337442_HUS523897.json 1.42 KB Error")]
    assert bot.estado_de_la_cola(filas, [_CUV]) == ([], [])


class _Fila:
    def __init__(self, clase: str, texto: str):
        self.clase, self.texto = clase, texto

    def get_attribute(self, nombre):
        return self.clase if nombre == "class" else None

    def inner_text(self, timeout=None):
        return self.texto


class _Ventanita:
    """La ventanita de soportes del 09-11: el cargador de jQuery. Lo subido
    pasa a «template-download», pero «Activo» no sale hasta el Confirmar."""

    def __init__(self, se_sube: bool = True):
        self.filas: list[_Fila] = []
        self.se_sube = se_sube
        self.inicios: list[str] = []
        self.sel = ""

    def locator(self, sel):
        self.sel = sel
        return self

    @property
    def first(self):
        return self

    def count(self):
        if self.sel.startswith("tr."):
            return len(self.filas)
        return 1 if self.sel == "button.start:not([disabled])" else 0

    def nth(self, i):
        return self.filas[i]

    def click(self, timeout=None):
        self.inicios.append(self.sel)
        if self.se_sube:
            for f in self.filas:
                f.clase = f.clase.replace("template-upload", "template-download")

    def inner_text(self, timeout=None):
        return "Nombre original Tipo de Documento Fecha Estado Agregar archivos..."

    def set_input_files(self, rutas):
        self.filas += [_Fila("template-upload fade in", f"{Path(r).name} 1 KB") for r in rutas]


def test_subidos_los_tres_no_se_espera_un_minuto_a_un_activo_que_no_llega(caplog):
    caplog.set_level("INFO", logger="cargar_simed")
    esperas = []
    reloj = type("R", (), {"wait_for_timeout": lambda self, ms: esperas.append(ms)})()
    ventanita = _Ventanita()
    info = {"pdf": _NC, "xml": _XML, "json": _CUV}
    bot.subir_y_esperar_los_tres(reloj, ventanita, ventanita, info, segundos=60)
    assert len(esperas) == 1
    assert ventanita.inicios == ["button.start:not([disabled])"], "el botón azul sin letrero"
    assert "Quedan «Activo» al Confirmar" in caplog.text
    assert "No quedaron «Activo»" not in caplog.text


def test_si_siguen_en_cola_vuelve_a_pulsar_iniciar_subida(caplog):
    ventanita = _Ventanita(se_sube=False)
    info = {"pdf": _NC, "xml": _XML, "json": _CUV}
    bot.subir_y_esperar_los_tres(_Pagina([]), ventanita, ventanita, info, segundos=12)
    assert len(ventanita.inicios) == 2
    assert "No quedaron «Activo»" in caplog.text


# ─── La nota ya guardada no es una casilla (23-11-2026, acta 918) ────────────
# HUS456714, nota NCDGH338198. La primera corrida la guardó (pasada 2) y paró en
# el botón verde. En la segunda, la página mostraba la fila 1 como texto,
# «x NCDGH338198», con su casilla escondida, y las filas 2 a 6 como casillas
# vacías (foto de Yesid). El robot solo miraba las casillas visibles: no la
# veía, y pudo haberla escrito otra vez en la fila 2.


class _Boton:
    def __init__(self, ident: str):
        self.ident = ident

    def get_attribute(self, nombre):
        return self.ident if nombre == "id" else None


class _Renglon:
    def __init__(self, texto: str):
        self.texto = texto

    def count(self):
        return 1

    @property
    def first(self):
        return self

    def inner_text(self, timeout=None):
        return self.texto


class _GrupoConBotones(_Grupo):
    def _todos(self):
        if self.sel == bot._SEL_SOPORTES_TABLA:
            return self.pagina.botones
        return super()._todos()


class _PaginaGuardada(_Pagina):
    """La tabla con los renglones como se leen en pantalla: {sufijo: texto}."""

    def __init__(self, campos, renglones: dict[str, str]):
        super().__init__(campos)
        self.renglones = renglones
        self.botones = [_Boton(f"vCSOPORTES_{s}") for s in sorted(renglones)]

    def locator(self, sel):
        if sel.startswith("#Gridlevel1ContainerRow_"):
            return _Renglon(self.renglones.get(sel.rsplit("_", 1)[-1], ""))
        return _GrupoConBotones(self, sel)


def _vacias(desde: int = 2, hasta: int = 6):
    return [_Campo(f"FCTNCNRO_{i:04d}") for i in range(desde, hasta + 1)]


def test_la_nota_guardada_en_una_casilla_escondida_no_se_escribe_otra_vez(escritas):
    pagina = _Pagina(
        [_Campo("FCTNCNRO_0001", "NCDGH338198", editable=False, visible=False), *_vacias()]
    )
    assert bot._nota_en_la_tabla(pagina, "NCDGH338198", "pasada 1") == "0001"
    assert escritas == []


def test_la_nota_guardada_como_texto_del_renglon_no_se_escribe_otra_vez(escritas):
    """La foto de la HUS456714: la fila 1 dice «x NCDGH338198» y no tiene casilla."""
    pagina = _PaginaGuardada(
        _vacias(), {"0001": "x NCDGH338198", **{f"{i:04d}": "" for i in range(2, 7)}}
    )
    assert bot._nota_en_la_tabla(pagina, "NCDGH338198", "pasada 1") == "0001"
    assert escritas == []


def test_otra_nota_guardada_como_texto_no_se_pisa(escritas):
    pagina = _PaginaGuardada(_vacias(), {"0001": "x NCDGH300001", "0002": ""})
    assert bot._nota_en_la_tabla(pagina, "NCDGH338198", "pasada 1") == "0002"
    assert escritas == [("#FCTNCNRO_0002", "NCDGH338198")]


def test_la_misma_nota_guardada_sin_prefijo_para_el_robot(escritas):
    pagina = _PaginaGuardada(_vacias(), {"0001": "x 338198", "0002": ""})
    with pytest.raises(bot.NotaConOtroNumero):
        bot._nota_en_la_tabla(pagina, "NCDGH338198", "pasada 1")
    assert escritas == []


def test_la_tabla_se_espera_aunque_la_primera_casilla_este_escondida():
    """Esperar a VER la casilla de la fila 1 dejaba al robot sin tabla, y se iba
    al campo de antes, que ya no existe: TIMEOUT del segundo intento del 23-11."""
    estados: list[str | None] = []

    class _Espera(_Grupo):
        def wait_for(self, state=None, timeout=None):
            estados.append(state)

    class _PaginaEspera(_Pagina):
        def locator(self, sel):
            return _Espera(self, sel)

    pagina = _PaginaEspera([_Campo("FCTNCNRO_0001", "NCDGH338198", False, False), *_vacias()])
    assert bot.fila_de_la_nota(pagina, "NCDGH338198") == ("0001", True)
    assert estados and "visible" not in estados


# ─── El filtro de la grilla que el portal aplica solo (23-11-2026) ───────────


class _Elemento:
    def __init__(self, esta: bool = True, clic_falla: bool = False):
        self.esta, self.clic_falla = esta, clic_falla

    def count(self):
        return 1 if self.esta else 0

    def locator(self, sel):
        return _Uno(_Elemento())

    def click(self, timeout=None):
        if self.clic_falla or not self.esta:
            raise bot.PlaywrightTimeout("no hay a qué darle clic")

    def wait_for(self, state=None, timeout=None):
        if not self.esta:
            raise bot.PlaywrightTimeout("no está")


class _Uno:
    def __init__(self, elemento):
        self.elemento = elemento

    @property
    def first(self):
        return self.elemento

    def filter(self, **_):
        return self


class _Buscador(_Elemento):
    """La casilla del filtro: al escribir, el portal filtra solo y la cierra."""

    def __init__(self):
        super().__init__()
        self.visible, self.texto = True, ""

    def fill(self, texto):
        self.texto, self.visible = texto, False

    def is_visible(self):
        return self.visible

    def press(self, tecla):
        raise bot.PlaywrightTimeout("Locator.press: Timeout 20000ms exceeded.")


class _PaginaFiltro:
    def __init__(self):
        self.buscador = _Buscador()

    def locator(self, sel):
        if sel.startswith(".dropdown-menu input"):
            return _Uno(self.buscador)
        if sel.startswith("img[src*='ApplyFilter']"):
            return _Uno(_Elemento(clic_falla=True))
        if sel == "th":
            return _Uno(_Elemento())
        return _Uno(_Elemento(esta=False))

    def wait_for_timeout(self, ms):
        pass

    def wait_for_load_state(self, *a, **k):
        pass


def test_si_el_portal_aplica_el_filtro_solo_no_se_queda_esperando():
    """El primer intento del 23-11: la grilla quedó filtrada en la HUS456714 (foto
    de Yesid) y el robot paró con «Locator.press: Timeout 20000ms exceeded»."""
    pagina = _PaginaFiltro()
    bot.filtrar_por_factura(pagina, "456714")
    assert pagina.buscador.texto == "456714"
