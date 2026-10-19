"""Dos controles del robot del SIMED antes de confirmar una objeción.

19-10-2026, lote DISPENSARIO_RTA_16102026 (30 facturas ya confirmadas en el
DGH, 3 con valor aceptado).

1. **El valor objetado.** El «# Objeción» del Excel sale del orden del detalle
   en el DGH. Que ese orden sea el del SIMED se comprobó una sola vez
   (HUS557907, 14-10-2026). Si no lo fuera, el texto y el aceptado de una
   objeción quedarían en otra, y el portal no se daría cuenta: el total
   aceptado de la factura seguiría cuadrando con la nota crédito. Ahora, si el
   Excel trae «Valor Objetado», el robot lo compara con el «Vl Glosa Inicial»
   de la grilla antes de abrir la objeción. Si no es el mismo, no la contesta
   y la factura no se envía (OBJECION_NO_CUADRA).

2. **El texto completo.** Hasta el 14-10 el texto más largo subido fue de
   1.481 caracteres. Este lote trae cuatro de 2.359 a 2.609. Si el campo del
   portal tiene un tope, el navegador corta el texto sin avisar. Ahora se lee
   lo que quedó y, si está cortado, la objeción no se confirma (TEXTO_CORTADO).
   Antes, además, todo texto de más de 4.000 caracteres se cortaba en
   silencio; ahora detiene la objeción.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from openpyxl import Workbook

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import responder_glosas_simed as bot  # noqa: E402

# ─── El Excel ───────────────────────────────────────────────────────────────

_TITULOS = [
    "Factura",
    "# Objeción",
    "Cód.",
    "Servicio",
    "Valor Objetado",
    "Valor Aceptado",
    "Cod Respuesta",
    "Detalle Respuesta",
]


def _excel(ruta: Path, objetados: list, titulos: list[str] | None = None) -> Path:
    wb = Workbook()
    ws = wb.active
    ws.title = "Respuestas Glosa"
    titulos = titulos or _TITULOS
    ws.append(titulos)
    for i, objetado in enumerate(objetados, start=1):
        fila = dict(zip(_TITULOS, ["HUS0000560489", i, "CL0101", "X", objetado, 0, "RE9901", "T"]))
        ws.append([fila[t] for t in titulos])
    wb.save(ruta)
    return ruta


def test_el_excel_trae_el_valor_objetado(tmp_path):
    ruta = _excel(tmp_path / "r.xlsx", [4613969, "1.279.443"])
    obs = bot.leer_excel_respuestas(ruta)["560489"]
    assert [o["objetado"] for o in obs] == [4613969, 1279443]


def test_sin_la_columna_no_se_compara(tmp_path):
    sin = [t for t in _TITULOS if t != "Valor Objetado"]
    ruta = _excel(tmp_path / "r.xlsx", [4613969], titulos=sin)
    assert bot.leer_excel_respuestas(ruta)["560489"][0]["objetado"] is None


@pytest.mark.parametrize("vacio", [None, " ", "$"])
def test_un_objetado_vacio_no_se_compara(tmp_path, vacio):
    """Una celda en blanco no es un objetado de 0: no se compara."""
    ruta = _excel(tmp_path / "r.xlsx", [vacio])
    assert bot.leer_excel_respuestas(ruta)["560489"][0]["objetado"] is None


@pytest.mark.parametrize("malo", ["RE9901", "4.613.969,00,00", "-5"])
def test_un_objetado_ilegible_detiene_el_cargue(tmp_path, malo):
    ruta = _excel(tmp_path / "r.xlsx", [malo])
    with pytest.raises(ValueError, match="Valor Objetado"):
        bot.leer_excel_respuestas(ruta)


# ─── La grilla «Respuesta Glosa Ips», con un Chromium de verdad ─────────────


def _grilla(objetados: list[str], titulos: list[str] | None = None) -> str:
    titulos = titulos or [
        "",
        "Radicado",
        "# Objeción",
        "# Factura",
        "Vl Glosa Inicial",
        "Vl Aceptado",
        "Fecha Glosa Inicial",
    ]
    filas = "".join(
        f"<tr><td>●</td><td>193894</td>"
        f"<td><span id='W0104FCTOBJSEC_000{i}'>{i}</span></td><td>560489</td>"
        f"<td>{o}</td><td>0,00</td><td>05/10/2026</td></tr>"
        for i, o in enumerate(objetados, start=1)
    )
    ths = "".join(f"<th>{t}</th>" for t in titulos)
    return (
        "<html><body><h3>Respuesta Glosa Ips</h3>"
        f"<table><tr>{ths}</tr>{filas}</table></body></html>"
    )


def test_se_lee_el_objetado_y_no_la_fecha(pagina_real):
    pagina_real.set_content(_grilla(["4.613.969,00", "1.279.443,00"]))
    fila = bot._localizar_fila_objecion(pagina_real, 2)
    assert bot.objetado_de_fila(fila) == 1279443


def test_la_objecion_con_otro_objetado_no_se_abre(pagina_real):
    """HUS560489 con el orden al revés: en el SIMED la #1 sería la de 1.279.443.
    El Excel le pone a la #1 el aceptado de 2.485.566 de la de 4.613.969."""
    pagina_real.set_content(_grilla(["1.279.443,00", "4.613.969,00"]))
    with pytest.raises(bot.ObjecionNoCuadra, match=r"\$1\.279\.443.*\$4\.613\.969"):
        bot.abrir_modal_objecion(pagina_real, 1, objetado=4613969)


def test_la_objecion_que_cuadra_sigue(pagina_real):
    pagina_real.set_content(_grilla(["4.613.969,00", "1.279.443,00"]))
    fila = bot._localizar_fila_objecion(pagina_real, 1)
    bot.comprobar_objetado(pagina_real, fila, 1, 4613969)  # no lanza


def test_si_el_objetado_no_se_puede_leer_se_dice_y_se_sigue(pagina_real, caplog):
    # Una columna de menos en los títulos: no se adivina cuál es cuál.
    pagina_real.set_content(_grilla(["1.279.443,00"], titulos=["# Objeción", "Vl Glosa Inicial"]))
    fila = bot._localizar_fila_objecion(pagina_real, 1)
    bot.comprobar_objetado(pagina_real, fila, 1, 4613969)
    assert "No pude leer 'Vl Glosa Inicial'" in caplog.text


# ─── La factura con una objeción que no cuadra no se contesta ───────────────


class _PaginaQuieta:
    def wait_for_timeout(self, ms: int) -> None:
        pass


def _sin_portal(monkeypatch) -> None:
    for nombre in ("ir_a_respuesta_glosa_web", "filtrar_por_factura", "abrir_factura"):
        monkeypatch.setattr(bot, nombre, lambda *a, **k: None)
    monkeypatch.setattr(bot, "_screenshot_debug", lambda *a, **k: None)

    def _no_debe_llamarse(*a, **k):
        raise AssertionError("no se debe pulsar Confirmar ni el botón verde")

    monkeypatch.setattr(bot, "confirmar_form_principal", _no_debe_llamarse)
    monkeypatch.setattr(bot, "enviar_finalizar", _no_debe_llamarse)


def test_procesar_factura_no_contesta_lo_que_no_cuadra(monkeypatch):
    _sin_portal(monkeypatch)
    pedidas: list[tuple[int, int | None]] = []

    def _abrir(page, num, rehacer=False, objetado=None):
        pedidas.append((num, objetado))
        raise bot.ObjecionNoCuadra(f"#{num} con otro objetado")

    def _no_se_llena(*a, **k):
        raise AssertionError("no se debe escribir en una objeción que no cuadra")

    monkeypatch.setattr(bot, "abrir_modal_objecion", _abrir)
    monkeypatch.setattr(bot, "llenar_informacion_glosa", _no_se_llena)
    objeciones = [
        {"num": 1, "aceptado": 2485566, "detalle": "A", "objetado": 4613969},
        {"num": 2, "aceptado": 0, "detalle": "B", "objetado": 1279443},
    ]
    reg = bot.procesar_factura(_PaginaQuieta(), "560489", "HUS0000560489", objeciones, [])
    assert reg["estado"] == "OBJECION_NO_CUADRA"
    assert "no se envió" in reg["detalle"] and "[1, 2]" in reg["detalle"]
    assert pedidas == [(1, 4613969), (2, 1279443)]  # sin reintento


def test_una_objecion_cruzada_entre_otras_buenas_frena_la_factura(monkeypatch):
    """La #1 y la #3 cuadran y se contestan; la #2 no. La factura no se envía."""
    _sin_portal(monkeypatch)
    llenadas: list[int] = []

    def _abrir(page, num, rehacer=False, objetado=None):
        if num == 2:
            raise bot.ObjecionNoCuadra("#2 con otro objetado")
        return num

    monkeypatch.setattr(bot, "abrir_modal_objecion", _abrir)
    monkeypatch.setattr(
        bot, "llenar_informacion_glosa", lambda ctx, page, a, d: llenadas.append(ctx)
    )
    monkeypatch.setattr(bot, "confirmar_modal", lambda ctx, page: None)
    objeciones = [{"num": n, "aceptado": 0, "detalle": "T", "objetado": 1} for n in (1, 2, 3)]
    reg = bot.procesar_factura(_PaginaQuieta(), "561225", "HUS0000561225", objeciones, [])
    assert reg["estado"] == "OBJECION_NO_CUADRA"
    assert "[2]" in reg["detalle"] and "2 respondidas" in reg["detalle"]
    assert llenadas == [1, 3]


def test_el_reporte_dice_todo_lo_que_freno_la_factura(monkeypatch):
    """Revisión del 19-10: un valor errado no puede quedar tapado por otro
    motivo, porque en la corrida siguiente esa objeción saldría «ya contestada»."""
    _sin_portal(monkeypatch)
    monkeypatch.setattr(bot, "abrir_modal_objecion", lambda page, num, rehacer, **k: num)
    monkeypatch.setattr(bot, "_cerrar_popup_forzado", lambda page: None)
    monkeypatch.setattr(bot, "confirmar_modal", lambda ctx, page: None)

    def _llenar(ctx, page, aceptado, detalle):
        if ctx == 2:
            raise bot.TextoCortado("quedó con 2000 de 2609 caracteres")

    def _verificar(page, num, esperado):
        raise bot.ValorGuardadoErrado("quedó 82")

    monkeypatch.setattr(bot, "llenar_informacion_glosa", _llenar)
    monkeypatch.setattr(bot, "verificar_aceptado_guardado", _verificar)
    objeciones = [
        {"num": 1, "aceptado": 822030, "detalle": "A"},
        {"num": 2, "aceptado": 0, "detalle": "B"},
    ]
    reg = bot.procesar_factura(_PaginaQuieta(), "557907", "HUS0000557907", objeciones, [])
    assert reg["estado"] == "VALOR_ERRADO"
    assert "[1]" in reg["detalle"] and "--rehacer" in reg["detalle"]
    assert "[2]" in reg["detalle"] and "cortado" in reg["detalle"]


def test_con_rehacer_tambien_se_compara_el_objetado(pagina_real):
    """Una objeción ya contestada que se rehace pasa por la misma comparación."""
    html = _grilla(["1.279.443,00"]).replace(
        "<td>●</td>", "<td>●<span id='W0104FCTOBJEST_0001'>Contestado</span></td>"
    )
    pagina_real.set_content(html)
    assert bot.abrir_modal_objecion(pagina_real, 1, rehacer=False, objetado=4613969) == (
        "YA_CONTESTADA"
    )
    with pytest.raises(bot.ObjecionNoCuadra):
        bot.abrir_modal_objecion(pagina_real, 1, rehacer=True, objetado=4613969)


# ─── El texto que el portal corta no se confirma ────────────────────────────

# El texto de 2.609 caracteres de la HUS561288 (TA0201), en largo.
_TEXTO_LARGO = ("ESE HUS NO ACEPTA LA GLOSA TA0201 POR CONCEPTO DE TARIFAS " * 50)[:2609].strip()


def test_un_texto_cortado_por_el_portal_no_se_confirma(pagina_real):
    pagina_real.set_content('<textarea id="vDETALLE" maxlength="2000"></textarea>')
    with pytest.raises(bot.TextoCortado, match=r"2000 de 2609.*admite 2000"):
        bot.llenar_informacion_glosa(pagina_real, pagina_real, 0, _TEXTO_LARGO)


def test_un_texto_largo_sin_tope_queda_completo(pagina_real):
    pagina_real.set_content('<textarea id="vDETALLE"></textarea>')
    bot.llenar_informacion_glosa(pagina_real, pagina_real, 0, _TEXTO_LARGO)
    assert pagina_real.locator("#vDETALLE").input_value() == _TEXTO_LARGO


def test_mas_de_4000_caracteres_no_se_escriben(pagina_real):
    """Antes se cortaba en 4.000 sin avisar."""
    pagina_real.set_content('<textarea id="vDETALLE"></textarea>')
    with pytest.raises(bot.TextoCortado, match="4001 caracteres"):
        bot.llenar_informacion_glosa(pagina_real, pagina_real, 0, "A" * 4001)
    assert pagina_real.locator("#vDETALLE").input_value() == ""


def test_procesar_factura_con_texto_cortado_no_reintenta_ni_envia(monkeypatch):
    _sin_portal(monkeypatch)
    llenadas: list[int] = []
    cerradas: list[str] = []
    monkeypatch.setattr(bot, "abrir_modal_objecion", lambda page, num, rehacer, **k: num)
    monkeypatch.setattr(bot, "_cerrar_popup_forzado", lambda page: cerradas.append("x"))

    def _llenar(ctx, page, aceptado, detalle):
        llenadas.append(ctx)
        if ctx == 2:
            raise bot.TextoCortado("quedó con 2000 de 2609 caracteres")

    def _confirmar(ctx, page):
        if ctx == 2:
            raise AssertionError("no se confirma una objeción con el texto cortado")

    monkeypatch.setattr(bot, "llenar_informacion_glosa", _llenar)
    monkeypatch.setattr(bot, "confirmar_modal", _confirmar)
    objeciones = [
        {"num": 1, "aceptado": 0, "detalle": "A"},
        {"num": 2, "aceptado": 0, "detalle": "B"},
    ]
    reg = bot.procesar_factura(_PaginaQuieta(), "561288", "HUS0000561288", objeciones, [])
    assert reg["estado"] == "TEXTO_CORTADO"
    assert "[2]" in reg["detalle"] and "1 respondidas" in reg["detalle"]
    assert llenadas == [1, 2]  # la #2 una sola vez
    assert cerradas == ["x"]  # se cerró sin guardar
