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
    html = _GLOSAS_FACTURA.replace("{id_campo}", "W0010FCTNOTCRERTAGLO").replace(
        "<span>Nota Credito Rta Glosa</span>", "<span>NC</span>"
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
