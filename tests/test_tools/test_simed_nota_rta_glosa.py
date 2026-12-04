"""La nota crédito de una aceptación va en «Nota Credito Rta Glosa».

14-10-2026, lote DISPENSARIO_RTA_14102026. Las dos notas de aceptación
(NCDGH336292 → HUS552402 y NCDGH336132 → HUS557907) se mandaron con el robot
de notas a «Facturas Conciliadas», y el portal dijo «No se encontraron
registros»: esas notas no salen de un acta, salen de un trámite de objeción.
Yesid mostró dónde van: «EN ESA MISMA PARTE ES DONDE SE CARGARIAN ESTAS NOTAS
CON LOS SOPORTES» — en «Glosas Factura» de la respuesta, campo «Nota Credito
Rta Glosa» y botón «Soportes NC».

El modo `--pantalla rta-glosa` se armó sin el código de esa pantalla (solo un
pantallazo). Estas pruebas fijan lo que sí se sabe: cómo se halla el campo,
que el de conciliación no se confunde con él, y que antes de tocar la nota se
compara el aceptado del portal con el valor de la nota.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import cargar_soportes_simed as bot  # noqa: E402

# Lo esencial de un XML de la DIAN: un AttachedDocument con la nota adentro.
_NOTA = (
    "<CreditNote><cbc:ID>NCDGH336132</cbc:ID>"
    "<cac:LegalMonetaryTotal><cbc:LineExtensionAmount currencyID='COP'>1894519.00"
    "</cbc:LineExtensionAmount><cbc:PayableAmount currencyID='COP'>1894519.00"
    "</cbc:PayableAmount></cac:LegalMonetaryTotal></CreditNote>"
)


def _xml(tmp_path: Path, contenido: str, nombre: str = "XML_336132_HUS557907.xml") -> Path:
    ruta = tmp_path / nombre
    ruta.write_text(contenido, encoding="utf-8")
    return ruta


def test_el_valor_de_la_nota_sale_de_su_xml_con_cdata(tmp_path):
    ruta = _xml(
        tmp_path,
        f"<AttachedDocument><cbc:Description><![CDATA[{_NOTA}]]></cbc:Description>"
        "</AttachedDocument>",
    )
    assert bot.valor_nota_xml(ruta) == 1894519


def test_el_valor_de_la_nota_sale_de_su_xml_escapado(tmp_path):
    escapado = _NOTA.replace("<", "&lt;").replace(">", "&gt;")
    ruta = _xml(tmp_path, f"<AttachedDocument><cbc:Description>{escapado}</cbc:Description>")
    assert bot.valor_nota_xml(ruta) == 1894519


def test_el_punto_del_xml_siempre_es_decimal(tmp_path):
    """«115365.000» son 115.365 pesos, no 115 millones."""
    nota = _NOTA.replace("1894519.00</cbc:PayableAmount>", "115365.000</cbc:PayableAmount>")
    assert bot.valor_nota_xml(_xml(tmp_path, nota)) == 115365


def test_sin_xml_o_sin_valor_no_se_inventa(tmp_path):
    assert bot.valor_nota_xml(None) is None
    assert bot.valor_nota_xml(tmp_path / "no_existe.xml") is None
    assert bot.valor_nota_xml(_xml(tmp_path, "<CreditNote/>")) is None


@pytest.mark.parametrize(
    "texto, valor",
    [
        ("Valor Aceptado Resp. Glosa\t83,00\tValor Ratificado Rta Glosa\t0,00", 83),
        ("Valor Aceptado Resp. Glosa\n1.894.519,00\n", 1894519),
        ("Valor Aceptado Resp Glosa: $ 115.365,00", 115365),
        # Celda vacía: no se toma el número del renglón siguiente.
        ("Valor Aceptado Resp. Glosa\n\nValor Ratificado Rta Glosa 0,00", None),
        ("", None),
    ],
)
def test_el_aceptado_se_lee_de_la_pantalla(texto, valor):
    assert bot.valor_aceptado_en_pantalla(texto) == valor


class _Cuerpo:
    def __init__(self, texto: str):
        self.texto = texto

    def inner_text(self, timeout: int = 0) -> str:
        return self.texto


class _Pagina:
    def __init__(self, texto: str):
        self.cuerpo = _Cuerpo(texto)

    def locator(self, selector: str) -> _Cuerpo:
        assert selector == "body"
        return self.cuerpo


def _info(tmp_path: Path) -> dict:
    return {
        "nota": "336132",
        "factura": "HUS557907",
        "xml": _xml(tmp_path, f"<AttachedDocument><![CDATA[{_NOTA}]]></AttachedDocument>"),
    }


def test_si_el_aceptado_no_es_el_de_la_nota_no_se_carga(tmp_path, monkeypatch):
    """Lo que había en el portal el 14-10: 83 aceptado y una nota de 1.894.519."""
    monkeypatch.setattr(bot, "_screenshot_debug", lambda *a, **k: None)
    pagina = _Pagina("Valor Aceptado Resp. Glosa\t83,00")
    with pytest.raises(bot.ValorNoCuadra) as e:
        bot.comprobar_valor_aceptado(pagina, _info(tmp_path))
    assert "$83" in str(e.value) and "$1.894.519" in str(e.value)


def test_si_el_aceptado_es_el_de_la_nota_sigue(tmp_path):
    bot.comprobar_valor_aceptado(
        _Pagina("Valor Aceptado Resp. Glosa\t1.894.519,00"), _info(tmp_path)
    )


def test_si_no_se_puede_comparar_avisa_y_sigue(tmp_path):
    bot.comprobar_valor_aceptado(_Pagina("otra pantalla"), _info(tmp_path))


def test_la_pantalla_se_elige_por_linea_de_comandos(tmp_path, monkeypatch):
    assert set(bot.PANTALLAS) == {"conciliadas", "rta-glosa"}
    # Sin playwright, main() avisa y sale antes de mirar --destino.
    monkeypatch.setattr(bot, "sync_playwright", lambda: None)
    monkeypatch.setattr(
        sys,
        "argv",
        ["x", "--destino", str(tmp_path / "no"), "--solo", "1", "--pantalla", "rta-glosa"],
    )
    assert bot.main() == 1  # pasa la opción; para porque la carpeta no existe
    monkeypatch.setattr(sys, "argv", ["x", "--destino", "d", "--pantalla", "otra"])
    with pytest.raises(SystemExit):
        bot.main()


# ─── El campo, en un navegador de verdad ─────────────────────────────────────

# Lo que se ve en el pantallazo del 14-10 (HUS557907): el recuadro se titula
# igual que el campo y su primer campo es la fecha. Más un campo de
# conciliación de solo lectura, para comprobar que no se confunde con él.
_GLOSAS_FACTURA = """
<html><body>
<fieldset><legend>Información General</legend>
<table><tr><td>Valor Aceptado Resp. Glosa</td><td>83,00</td></tr></table>
</fieldset>
<fieldset><div class="titulo">Nota Credito Rta Glosa</div>
<table><tr>
  <td>Fecha Rta Glosa IPS</td><td><input id="vFECHA" type="text" value="/ / 00:00"></td>
  <td><span>Nota Credito Rta Glosa</span></td>
  <td><input id="{id_campo}" type="text" value=""></td>
  <td><button>Soportes NC</button></td>
</tr></table>
</fieldset>
<input id="W0010FCTNOTCRECONGLO" type="text" value="" readonly>
</body></html>
"""


def test_el_campo_se_halla_por_su_etiqueta(pagina_real):
    pagina_real.set_content(_GLOSAS_FACTURA.replace("{id_campo}", "vCAMPO_DESCONOCIDO"))
    campo = bot.campo_nota_de(pagina_real, "rta-glosa")
    assert campo.get_attribute("id") == "vCAMPO_DESCONOCIDO"


def test_sin_etiqueta_se_halla_por_el_id(pagina_real):
    html = (
        _GLOSAS_FACTURA.replace("{id_campo}", "W0010FCTNOTCRERTAGLO")
        .replace("<span>Nota Credito Rta Glosa</span>", "<span>NC</span>")
        .replace('<div class="titulo">Nota Credito Rta Glosa</div>', "<div>Nota</div>")
    )
    pagina_real.set_content(html)
    campo = bot.campo_nota_de(pagina_real, "rta-glosa")
    assert campo.get_attribute("id") == "W0010FCTNOTCRERTAGLO"


def test_sin_campo_editable_para_y_deja_la_lista_de_campos(pagina_real, tmp_path):
    pagina_real.set_content("<html><body><input id='W0010FCTNOTCRECONGLO' readonly></body></html>")
    with pytest.raises(bot.PlaywrightTimeout, match="Nota Credito Rta Glosa"):
        bot.campo_nota_de(pagina_real, "rta-glosa")
    assert list((tmp_path / "debug_screenshots").glob("*_campos_nota_rta_glosa.txt"))


def test_en_conciliadas_sigue_siendo_el_campo_de_siempre(pagina_real):
    pagina_real.set_content(
        "<html><body><input id='vOTRO'><input id='W0010FCTNOTCRECONGLO'></body></html>"
    )
    campo = bot.campo_nota_de(pagina_real, "conciliadas")
    assert campo.get_attribute("id") == "W0010FCTNOTCRECONGLO"


def test_un_boton_no_es_el_campo_de_la_nota(pagina_real):
    """Con el campo bloqueado, el botón «Soportes NC» (un <input type=button>)
    no puede tomarse por el campo: se para y se deja la lista de campos."""
    pagina_real.set_content(
        "<table><tr><td><span>Nota Credito Rta Glosa</span></td>"
        "<td><input id='vNOTA' type='text' readonly></td>"
        "<td><input id='BTNSOPORTESNC' type='button' value='Soportes NC'></td></tr></table>"
    )
    with pytest.raises(bot.PlaywrightTimeout):
        bot.campo_nota_de(pagina_real, "rta-glosa")


# ─── Los tres soportes de la nota ────────────────────────────────────────────

_TRES = [
    Path("NC_336292_HUS552402.pdf"),
    Path("XML_336292_HUS552402.xml"),
    Path("CUV_336292_HUS552402.json"),
]


def _activo(nombre: str) -> str:
    """Una fila subida, como en el pantallazo de la HUS552402 del 14-10."""
    return f"{nombre}\nRadicación de Factura\n14/10/26 14:48\nActivo"


# Lo que el robot leyó del modal a las 15:19 del 14-10, tal cual.
_LISTA_REAL_1519 = (
    "Nombre original Tipo de Documento Fecha Estado XML_336292_HUS552402.xml "
    "Radicación de Factura 14/10/26 14:48 Activo NC_336292_HUS552402.pdf Radicación "
    "de Factura 14/10/26 14:48 Activo Agregar archivos... Iniciar subida Cancelar "
    "subida NC_336292_HUS552402.pdf 80.74 KB XML_336292_HUS552402.xml 41.36 KB "
    "CUV_336292_HUS552402.json 1.42 KB"
)


def test_lo_de_la_cola_no_cuenta_como_subido_caso_real():
    """Arriba lo subido (PDF y XML «Activo»); después de los botones, la cola."""
    assert bot.soportes_que_faltan(_LISTA_REAL_1519, _TRES) == [_TRES[2]]
    assert bot.soportes_que_faltan("", _TRES) == _TRES


def test_un_nombre_en_cola_no_cuenta_como_subido_por_renglones():
    lista = "\n".join(
        [
            "Nombre original\tTipo de Documento\tFecha\tEstado",
            "XML_336292_HUS552402.xml\tRadicación de Factura\t14/10/26 14:48\tActivo",
            _activo("NC_336292_HUS552402.pdf"),
            "Agregar archivos...",
            "CUV_336292_HUS552402.json",
            "1.42 KB",
        ]
    )
    assert bot.soportes_que_faltan(lista, _TRES) == [_TRES[2]]


def test_el_error_junto_a_un_archivo_se_dice():
    lista = "CUV_336292_HUS552402.json\n1.42 KB\nTipo de archivo no permitido"
    errores = bot.errores_de_subida(lista, [_TRES[2]])
    assert "NO PERMITIDO" in errores["CUV_336292_HUS552402.json"]
    assert bot.errores_de_subida(_activo("NC_336292_HUS552402.pdf"), [_TRES[0]]) == {}


class _Lista:
    """El modal «Cargar Soportes Rta IPS». Como el de verdad: lo agregado se
    queda en cola hasta que se pulsa «Iniciar subida»; ahí queda «Activo»,
    salvo lo que el portal rechace."""

    def __init__(self, ya: list[str], rechaza: tuple[str, ...] = ()):
        self.filas = [_activo(n) for n in ya]
        self.cola: list[str] = []
        self.errores: list[str] = []
        self.rechaza = rechaza
        self.subidos: list[list[str]] = []
        self.inicios = 0

    def locator(self, selector: str):  # iframe.locator(...)
        return self

    @property
    def first(self):
        return self

    def count(self) -> int:
        return 1

    def click(self, timeout: int = 0) -> None:  # «Iniciar subida»
        self.inicios += 1
        for n in self.cola:
            if n in self.rechaza:
                self.errores.append(f"{n}\n1.42 KB\nTipo de archivo no permitido")
            else:
                self.filas.append(_activo(n))
        self.cola = []

    def inner_text(self, timeout: int = 0) -> str:
        botones = "Agregar archivos...\nIniciar subida\nCancelar subida"
        cola = [f"{n}\n1 KB" for n in self.cola] + self.errores
        return "\n".join(
            ["Nombre original\tTipo de Documento\tFecha\tEstado"] + self.filas + [botones] + cola
        )

    def set_input_files(self, rutas: list[str]) -> None:  # el <input type=file>
        nombres = [Path(r).name for r in rutas]
        self.subidos.append(nombres)
        self.cola.extend(nombres)


class _Reloj:
    def wait_for_timeout(self, ms: int) -> None:
        pass


def _info_tres() -> dict:
    return {"pdf": _TRES[0], "xml": _TRES[1], "json": _TRES[2]}


def test_sin_iniciar_subida_nada_sube(caplog):
    """Lo que pasó a las 15:19: los tres se quedaron en cola."""
    lista = _Lista([])
    lista.click = lambda timeout=0: (_ for _ in ()).throw(TimeoutError("no se deja"))
    bot.subir_y_esperar_los_tres(_Reloj(), lista, lista, _info_tres(), segundos=3)
    assert "No quedaron «Activo»" in caplog.text
    assert "Iniciar subida" in caplog.text  # dice que no lo pudo pulsar


def test_se_espera_a_ver_los_tres_activo_antes_de_confirmar(caplog):
    caplog.set_level("INFO", logger="cargar_simed")
    lista = _Lista([])
    bot.subir_y_esperar_los_tres(_Reloj(), lista, lista, _info_tres(), segundos=10)
    assert lista.subidos == [[a.name for a in _TRES]]
    assert lista.inicios >= 1  # se pulsó «Iniciar subida»
    assert "los 3 «Activo»" in caplog.text


def test_al_volver_a_correr_solo_se_sube_lo_que_falta():
    """La 336292 del 14-10: quedaron el PDF y el XML «Activo»; faltaba el CUV."""
    lista = _Lista(["NC_336292_HUS552402.pdf", "XML_336292_HUS552402.xml"])
    bot.subir_y_esperar_los_tres(_Reloj(), lista, lista, _info_tres(), segundos=10)
    assert lista.subidos == [["CUV_336292_HUS552402.json"]]


def test_si_ya_estan_los_tres_no_se_sube_nada():
    lista = _Lista([a.name for a in _TRES])
    bot.subir_y_esperar_los_tres(_Reloj(), lista, lista, _info_tres(), segundos=10)
    assert lista.subidos == []


def test_si_el_portal_rechaza_uno_se_dice_cual_y_por_que(caplog):
    lista = _Lista(
        ["NC_336292_HUS552402.pdf", "XML_336292_HUS552402.xml"],
        rechaza=("CUV_336292_HUS552402.json",),
    )
    bot.subir_y_esperar_los_tres(_Reloj(), lista, lista, _info_tres(), segundos=10)
    assert "El portal no aceptó CUV_336292_HUS552402.json" in caplog.text
    assert "no permitido" in caplog.text
    assert "No quedaron «Activo»: CUV_336292_HUS552402.json" in caplog.text


@pytest.mark.parametrize(
    "texto, exito",
    [
        ("Información\nRegistro completado", True),
        ("Información\nRespuesta cargada con éxito", True),
        ("Información", False),
        ("Información\nDatos incompletos", False),
        ("Información\npendiente por cargar soportes obligatorios", False),
    ],
)
def test_solo_es_exito_lo_que_el_portal_dice_que_lo_es(texto, exito):
    assert bot.mensaje_de_exito(texto) is exito


class _Mensaje:
    def __init__(self, textos: list[str]):
        self.textos = textos

    def locator(self, selector: str):
        return self

    def inner_text(self, timeout: int = 0) -> str:
        return self.textos.pop(0) if len(self.textos) > 1 else self.textos[0]


def test_el_mensaje_final_se_lee_despues_del_titulo():
    msj = _Mensaje(["Información", "Información", "Información\nRegistro completado"])
    assert bot.leer_mensaje_completo(_Reloj(), msj, segundos=2).endswith("Registro completado")


def test_el_campo_de_conciliacion_nunca_se_toma_por_el_de_la_respuesta(pagina_real):
    """Aunque esté editable y justo después de la etiqueta."""
    pagina_real.set_content(
        "<table><tr><td><span>Nota Credito Rta Glosa</span></td>"
        "<td><input id='W0010FCTNOTCRECONGLO' type='text'></td></tr></table>"
    )
    with pytest.raises(bot.PlaywrightTimeout):
        bot.campo_nota_de(pagina_real, "rta-glosa")


def test_la_nota_no_se_toca_si_el_aceptado_no_cuadra(tmp_path, monkeypatch):
    """El caso real del 14-10: 83 aceptado en el portal y una nota de 1.894.519."""
    monkeypatch.setattr(bot, "_screenshot_debug", lambda *a, **k: None)

    def _no_debe_tocarse(*a, **k):
        raise AssertionError("no se debe buscar el campo de la nota")

    monkeypatch.setattr(bot, "campo_nota_de", _no_debe_tocarse)
    pagina = _Pagina("Valor Aceptado Resp. Glosa\t83,00")
    with pytest.raises(bot.ValorNoCuadra):
        bot.ingresar_nota_y_subir(pagina, _info(tmp_path), "rta-glosa")


def test_el_reporte_dice_aceptado_no_cuadra(tmp_path, monkeypatch):
    for nombre in ("ir_a_pantalla", "filtrar_por_factura", "abrir_factura"):
        monkeypatch.setattr(bot, nombre, lambda *a, **k: None)

    def _no_cuadra(page, info, pantalla):
        raise bot.ValorNoCuadra("aceptado $83 y nota $1.894.519")

    monkeypatch.setattr(bot, "ingresar_nota_y_subir", _no_cuadra)
    info = dict(_info(tmp_path), factura_corta="557907", gestor="", carpeta=tmp_path)
    info["pdf"] = info["json"] = tmp_path / "x"
    reg = bot.procesar_una(object(), info, "rta-glosa")
    assert reg["estado"] == "ACEPTADO_NO_CUADRA"
    assert "$1.894.519" in reg["detalle"]


@pytest.mark.parametrize(
    "texto, rechazo",
    [
        (
            "Información\npendiente por cargar soportes obligatorios correspondientes "
            "a la NC. CUV de nota 336292,",
            True,
        ),
        ("Información\nCantidad de glosas pendientes por contestar de la factura: 1", True),
        ("El numero de la NC por el CUV ante el Ministerio de Salud no corresponde", True),
        ("Información\nRegistro completado", False),
    ],
)
def test_pendiente_es_rechazo_en_las_dos_pantallas(texto, rechazo):
    assert bot.mensaje_de_rechazo(texto) is rechazo


# ─── El número de la nota que se escribe ─────────────────────────────────────


def test_en_rta_glosa_va_el_numero_completo_del_xml(tmp_path):
    """14-10-2026: con «336292» el portal dijo «3690 – El Numero de la NC no
    corresponde con el reportado ante el Ministerio – HUS552402»."""
    info = _info(tmp_path)
    assert bot.numero_nota_xml(info["xml"], "336132") == "NCDGH336132"
    assert bot.numero_para_el_portal(info, "rta-glosa") == "NCDGH336132"


def test_en_conciliadas_tambien_va_el_numero_completo(tmp_path):
    """La página de un solo campo de «Facturas Conciliadas» también lo compara con el
    Ministerio (la Armada, 26-11-2026, HUS551353). Ver
    test_simed_pagina_vieja_sube_con_iniciar.py."""
    assert bot.numero_para_el_portal(_info(tmp_path), "conciliadas") == "NCDGH336132"


def test_un_id_que_no_es_el_de_la_nota_no_se_toma(tmp_path):
    xml = _xml(tmp_path, "<x><cbc:ID>HUS557907</cbc:ID><cbc:ID>NCDGH999999</cbc:ID></x>")
    assert bot.numero_nota_xml(xml, "336132") is None
    info = {"nota": "336132", "xml": xml}
    assert bot.numero_para_el_portal(info, "rta-glosa") == "336132"  # avisa y sigue


class _PaginaConPdf(_Reloj):
    def __init__(self, url: str):
        self.frames = [type("F", (), {"url": url})()]


def test_el_pdf_de_errores_del_portal_para_el_cargue(monkeypatch):
    monkeypatch.setattr(bot, "_screenshot_debug", lambda *a, **k: None)
    pagina = _PaginaConPdf("https://auditool25.tool.com.co/archivos/Errores_Archivo_552402.pdf")
    lista = _Lista(["NC_336292_HUS552402.pdf", "XML_336292_HUS552402.xml"])
    lista.click = lambda timeout=0: None  # el portal no lo deja «Activo»
    with pytest.raises(bot.SoporteRechazado, match="RESULTADO DE ERRORES"):
        bot.subir_y_esperar_los_tres(pagina, lista, lista, _info_tres(), segundos=5)


# ─── Soportes con el número completo (lo que pasó el 14-10 a las 15:28) ──────


def _carpeta(base: Path, numero: str, factura: str = "HUS552402") -> Path:
    carpeta = base / "336292"
    carpeta.mkdir(parents=True, exist_ok=True)
    for pref, ext in (("NC", "pdf"), ("XML", "xml"), ("CUV", "json")):
        (carpeta / f"{pref}_{numero}_{factura}.{ext}").write_text(pref, encoding="utf-8")
    return carpeta


def test_la_carpeta_con_el_numero_completo_tambien_se_reconoce(tmp_path):
    _carpeta(tmp_path, "NCDGH336292")
    (info,) = bot.buscar_carpetas(tmp_path, solo="336292")
    assert info["nota"] == "NCDGH336292" and info["xml"] and info["json"]
    assert bot.numero_para_el_portal(info, "rta-glosa") == "NCDGH336292"
    assert bot.numero_para_el_portal(info, "conciliadas") == "NCDGH336292"


def test_la_misma_nota_con_los_dos_nombres_se_carga_una_vez(tmp_path):
    _carpeta(tmp_path, "336292")
    _carpeta(tmp_path, "NCDGH336292")
    assert len(bot.buscar_carpetas(tmp_path, solo_set={"336292"})) == 1


def test_se_suben_copias_con_el_numero_completo_sin_tocar_las_originales(tmp_path):
    carpeta = _carpeta(tmp_path, "336292")
    (info,) = bot.buscar_carpetas(tmp_path, solo="336292")
    copia = bot.soportes_con_numero(info, "NCDGH336292")
    assert [Path(copia[k]).name for k in ("pdf", "xml", "json")] == [
        "NC_NCDGH336292_HUS552402.pdf",
        "XML_NCDGH336292_HUS552402.xml",
        "CUV_NCDGH336292_HUS552402.json",
    ]
    assert Path(copia["json"]).read_text(encoding="utf-8") == "CUV"
    assert sorted(p.name for p in carpeta.iterdir()) == [
        "CUV_336292_HUS552402.json",
        "NC_336292_HUS552402.pdf",
        "XML_336292_HUS552402.xml",
    ]


def test_si_ya_tienen_el_nombre_no_se_copian(tmp_path):
    _carpeta(tmp_path, "NCDGH336292")
    (info,) = bot.buscar_carpetas(tmp_path, solo="336292")
    assert bot.soportes_con_numero(info, "NCDGH336292") is info


def test_al_volver_a_correr_la_552402_no_se_sube_nada(tmp_path):
    """Como quedó a las 15:28: los tres con el número completo, «Activo»."""
    _carpeta(tmp_path, "336292")
    (info,) = bot.buscar_carpetas(tmp_path, solo="336292")
    copia = bot.soportes_con_numero(info, "NCDGH336292")
    lista = _Lista(
        [
            "NC_336292_HUS552402.pdf",
            "XML_336292_HUS552402.xml",
            "CUV_NCDGH336292_HUS552402.json",
            "NC_NCDGH336292_HUS552402.pdf",
            "XML_NCDGH336292_HUS552402.xml",
        ]
    )
    bot.subir_y_esperar_los_tres(_Reloj(), lista, lista, copia, segundos=3)
    assert lista.subidos == []


class _PaginaFoto:
    def screenshot(self, path: str, full_page: bool = False) -> None:
        Path(path).write_bytes(b"png")


def test_el_registro_completado_deja_pantallazo_para_el_gi(tmp_path):
    bot._evidencia_registro(_PaginaFoto(), "552402", tmp_path / "evidencias_glosa")
    (foto,) = (tmp_path / "evidencias_glosa").glob("HUS552402_*.png")
    assert foto.read_bytes() == b"png"
    bot._evidencia_registro(_PaginaFoto(), "552402", None)  # sin carpeta, no se toma
