"""El robot del SIMED tiene que dejar en el portal el valor aceptado del Excel.

14-10-2026, lote DISPENSARIO_RTA_14102026: era la primera vez que el robot
subía un valor aceptado mayor que cero. Lo tecleaba dígito por dígito y el
campo del portal, que le pone los decimales apenas entra el primero, se
tragaba el resto. En el portal quedó:

    HUS557907  objeción 1   822.030  →  82,00
    HUS557907  objeción 2 1.072.489  →   1,00
    HUS552402  objeción 1   115.365  →   1,00

y el botón verde contestó «El valor reportado por el CUV ante el Ministerio de
Salud 0.00, no corresponde al valor aceptado 1.00». Con 0 —un solo dígito—
nunca se había notado.

Ahora el valor se escribe de una vez, se lee lo que quedó y, si no es el del
Excel, la objeción no se confirma. Después de confirmar, si acepta valor, se
compara con la grilla; si quedó otro, la factura no se envía.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from openpyxl import Workbook

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import responder_glosas_simed as bot  # noqa: E402

# ─── Lo que contestó el portal el 14-10-2026 ────────────────────────────────

MSG_552402 = (
    "Información\n \n\n\nEl valor reportado por el CUV ante el Ministerio de Salud 0.00, "
    "no corresponde al valor aceptado 1.00"
)
MSG_557907 = (
    "Información\n \n\n\nEl valor reportado por el CUV ante el Ministerio de Salud 0.00, "
    "no corresponde al valor aceptado 83.00"
)


@pytest.mark.parametrize(
    "leido, esperado, coincide",
    [
        ("822.030,00", 822030, True),
        ("822030", 822030, True),
        ("822,030.00", 822030, True),
        ("$ 1.072.489,00", 1072489, True),
        ("82,00", 822030, False),  # lo que dejó el robot el 14-10
        ("1,00", 1072489, False),
        ("1,00", 115365, False),
        ("0,00", 0, True),
        ("0", 0, True),
        ("", 0, True),  # campo vacío: solo vale como cero
        ("", 115365, False),
        ("115.365,00", 0, False),  # un valor viejo que quedó: no es cero
    ],
)
def test_el_valor_del_campo_se_compara_en_pesos(leido, esperado, coincide):
    assert bot.valor_del_campo_coincide(leido, esperado) is coincide


# ─── El mensaje del botón verde ─────────────────────────────────────────────


def test_sin_nota_credito_el_reporte_dice_falta_nc():
    estado = bot.clasificar_mensaje_final(MSG_552402)
    assert estado.startswith("FALTA_NC")
    assert "$1" in estado  # el aceptado que quedó en el portal, a la vista


def test_con_nota_que_no_cuadra_el_reporte_dice_nc_no_cuadra():
    msg = (
        "Información\nEl valor reportado por el CUV ante el Ministerio de Salud "
        "1894519.00, no corresponde al valor aceptado 83.00"
    )
    estado = bot.clasificar_mensaje_final(msg)
    assert estado.startswith("NC_NO_CUADRA")
    assert "$1.894.519" in estado and "$83" in estado


@pytest.mark.parametrize(
    "msg, inicio",
    [
        ("Información\nRegistro completado", "OK"),
        ("Información\nCantidad de glosas pendientes por contestar de la factura: 1", "PENDIENTES"),
        ("Información", "MENSAJE"),
        ("Datos incompletos", "MENSAJE"),
        (MSG_557907, "FALTA_NC"),
    ],
)
def test_los_demas_mensajes_conservan_su_estado(msg, inicio):
    assert bot.clasificar_mensaje_final(msg).startswith(inicio)


# ─── El Excel: un valor que no se entiende no se vuelve cero ────────────────


def _excel(ruta: Path, aceptados: list) -> Path:
    wb = Workbook()
    ws = wb.active
    ws.title = "Respuestas Glosa"
    ws.append(
        [
            "Factura",
            "# Objeción",
            "Cód.",
            "Servicio",
            "Valor Objetado",
            "Valor Aceptado",
            "Cod Respuesta",
            "Detalle Respuesta",
        ]
    )
    for i, valor in enumerate(aceptados, start=1):
        ws.append(["HUS0000557907", i, "CL0101", "X", 1, valor, "RE9702", "TEXTO"])
    wb.save(ruta)
    return ruta


def test_el_excel_lee_los_valores_como_pesos(tmp_path):
    ruta = _excel(tmp_path / "r.xlsx", [822030, "1.072.489", "822.030", None, 0, "115365,00"])
    objeciones = bot.leer_excel_respuestas(ruta)["557907"]
    # Antes: «1.072.489» se leía 0 y «822.030» se leía 822.
    assert [o["aceptado"] for o in objeciones] == [822030, 1072489, 822030, 0, 0, 115365]


@pytest.mark.parametrize(
    "malo",
    [
        "N/A",
        "#N/D",
        "-",
        # Con algún dígito, pero sin forma de monto (antes: 9702, 2, 0, 15…).
        "RE9702",
        "ver nota 2",
        "100%",
        "#DIV/0!",
        "1.072.489,00,00",
        "1e5",
        "5.000 mil",
        "822.030 (NC 336132)",
    ],
)
def test_un_valor_aceptado_ilegible_detiene_el_cargue(tmp_path, malo):
    ruta = _excel(tmp_path / "r.xlsx", [0, malo])
    with pytest.raises(ValueError, match="objeción 2"):
        bot.leer_excel_respuestas(ruta)


def test_una_fecha_en_el_valor_aceptado_detiene_el_cargue(tmp_path):
    """822030 en una celda con formato de fecha llega como datetime(4150, 8, 21)."""
    from datetime import datetime

    ruta = _excel(tmp_path / "r.xlsx", [datetime(2026, 10, 14)])
    with pytest.raises(ValueError, match="no es un número"):
        bot.leer_excel_respuestas(ruta)


@pytest.mark.parametrize("con_centavos", [115365.7, "115.365,70"])
def test_unos_centavos_detienen_el_cargue(tmp_path, con_centavos):
    """La nota crédito cuadra al peso: truncar en silencio la dejaría sin cuadrar."""
    ruta = _excel(tmp_path / "r.xlsx", [con_centavos])
    with pytest.raises(ValueError, match="centavos"):
        bot.leer_excel_respuestas(ruta)


def test_el_residuo_de_una_formula_no_cuenta_como_centavos(tmp_path):
    ruta = _excel(tmp_path / "r.xlsx", [350000 * 0.7, 100000 * 0.29])
    assert [o["aceptado"] for o in bot.leer_excel_respuestas(ruta)["557907"]] == [245000, 29000]


def test_un_valor_aceptado_negativo_detiene_el_cargue(tmp_path):
    ruta = _excel(tmp_path / "r.xlsx", [-5000])
    with pytest.raises(ValueError, match="negativo"):
        bot.leer_excel_respuestas(ruta)


# ─── En un navegador de verdad, con un campo que se traga los dígitos ───────

# Imita lo que hizo el campo del portal: apenas entra un dígito le pone los
# decimales y deja el cursor al final, así que lo que se teclea después cae en
# los decimales y se pierde. Escribir todo de una vez sí entra completo.
_CAMPO_QUE_TRAGA = """
<html><body>
<label for="vACEPTADO">Valor Aceptado</label>
<input id="vACEPTADO" value="0,00">
<script>
  const el = document.getElementById('vACEPTADO');
  el.addEventListener('input', () => {
    let v = el.value.replace(/[^0-9,]/g, '');
    if (!v.includes(',')) v = v + ',00';
    const partes = v.split(',');
    el.value = partes[0] + ',' + (partes[1] || '').slice(0, 2).padEnd(2, '0');
    el.setSelectionRange(el.value.length, el.value.length);
  });
</script>
</body></html>
"""

# Un campo que no se deja cambiar: todo lo que se escriba vuelve a «1,00».
_CAMPO_TERCO = """
<html><body>
<input id="vACEPTADO" value="1,00">
<script>
  const el = document.getElementById('vACEPTADO');
  for (const ev of ['input', 'change', 'blur']) {
    el.addEventListener(ev, () => { el.value = '1,00'; });
  }
</script>
</body></html>
"""


def test_teclear_digito_por_digito_reproduce_el_error_del_14_10(pagina_real):
    """Así escribía el robot hasta el 14-10: el campo no queda en 822.030."""
    pagina_real.set_content(_CAMPO_QUE_TRAGA)
    campo = pagina_real.locator("#vACEPTADO")
    campo.click()
    campo.fill("")
    campo.type("822030", delay=20)
    campo.press("Tab")
    assert not bot.valor_del_campo_coincide(campo.input_value(), 822030)


@pytest.mark.parametrize("valor", [822030, 1072489, 115365, 0])
def test_el_robot_escribe_el_valor_completo(pagina_real, valor):
    pagina_real.set_content(_CAMPO_QUE_TRAGA)
    campo = pagina_real.locator("#vACEPTADO")
    quedo = bot.escribir_valor_aceptado(campo, pagina_real, valor)
    assert bot.valor_del_campo_coincide(quedo, valor)
    assert bot.valor_del_campo_coincide(campo.input_value(), valor)


def test_si_el_campo_no_queda_bien_no_se_confirma(pagina_real):
    pagina_real.set_content(_CAMPO_TERCO)
    campo = pagina_real.locator("#vACEPTADO")
    with pytest.raises(bot.ValorAceptadoMalEscrito, match="822030"):
        bot.escribir_valor_aceptado(campo, pagina_real, 822030)


def test_por_js_no_se_escribe_en_un_campo_bloqueado(pagina_real):
    """Por JS se puede cambiar lo que se ve en un campo de solo lectura, pero eso
    no se guarda: no puede darse por bueno."""
    pagina_real.set_content('<input id="vACEPTADO" value="1,00" readonly>')
    with pytest.raises(bot.ValorAceptadoMalEscrito):
        bot.escribir_valor_aceptado(pagina_real.locator("#vACEPTADO"), pagina_real, 115365)
    assert pagina_real.locator("#vACEPTADO").input_value() == "1,00"


_MODAL = "<textarea></textarea>"


def test_llenar_la_objecion_escribe_el_valor_completo(pagina_real):
    """La pieza que falló el 14-10, completa: el modal con su campo y su texto."""
    pagina_real.set_content(_CAMPO_QUE_TRAGA.replace("<body>", "<body>" + _MODAL))
    bot.llenar_informacion_glosa(pagina_real, pagina_real, 822030, "TEXTO")
    assert bot.valor_del_campo_coincide(pagina_real.locator("#vACEPTADO").input_value(), 822030)
    assert pagina_real.locator("textarea").input_value() == "TEXTO"


def test_llenar_la_objecion_no_se_traga_un_valor_mal_escrito(pagina_real):
    """Si vuelve el «No pude escribir 'Aceptado'; sigo» de antes, esto falla."""
    pagina_real.set_content(_CAMPO_TERCO.replace("<body>", "<body>" + _MODAL))
    with pytest.raises(bot.ValorAceptadoMalEscrito):
        bot.llenar_informacion_glosa(pagina_real, pagina_real, 822030, "TEXTO")


def test_llenar_la_objecion_sin_campo_aceptado_no_sigue_si_acepta_valor(pagina_real):
    pagina_real.set_content("<html><body><textarea></textarea></body></html>")
    with pytest.raises(bot.ValorAceptadoMalEscrito, match="no la confirmo"):
        bot.llenar_informacion_glosa(pagina_real, pagina_real, 115365, "TEXTO")


# ─── La grilla después de confirmar ─────────────────────────────────────────


def _servir(pagina, versiones: list[str]) -> None:
    """Sirve la pantalla desde una URL falsa: cada carga entrega la siguiente
    versión (así una recarga trae lo que el portal tiene guardado)."""
    cola = list(versiones)

    def _responder(ruta):
        html = cola.pop(0) if len(cola) > 1 else cola[0]
        ruta.fulfill(body=html, content_type="text/html")

    pagina.route("http://simed.prueba/**", _responder)
    pagina.goto("http://simed.prueba/glosasfactura.aspx")


def _grilla(aceptados: list[str], titulos: list[str] | None = None) -> str:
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
        f"<tr><td>●</td><td>1214880</td>"
        f"<td><span id='W0104FCTOBJSEC_000{i}'>{i}</span></td><td>557907</td>"
        f"<td>822.030,00</td><td>{a}</td><td>24/09/2026</td></tr>"
        for i, a in enumerate(aceptados, start=1)
    )
    ths = "".join(f"<th>{t}</th>" for t in titulos)
    return (
        "<html><body><h3>Respuesta Glosa Ips</h3>"
        f"<table><tr>{ths}</tr>{filas}</table></body></html>"
    )


def test_la_grilla_dice_lo_que_quedo_guardado(pagina_real):
    pagina_real.set_content(_grilla(["822.030,00", "1,00"]))
    assert bot.aceptado_en_grilla(pagina_real, 1) == 822030
    assert bot.aceptado_en_grilla(pagina_real, 2) == 1


def test_si_la_grilla_no_se_puede_leer_no_se_acusa_nada(pagina_real):
    # Una columna de menos en los títulos: no se adivina cuál es cuál.
    pagina_real.set_content(_grilla(["82,00"], titulos=["Radicado", "# Objeción", "Vl Aceptado"]))
    assert bot.aceptado_en_grilla(pagina_real, 1) is None
    bot.verificar_aceptado_guardado(pagina_real, 1, 822030, segundos=0.3)  # avisa y sigue


def test_un_valor_guardado_distinto_para_la_factura(pagina_real):
    _servir(pagina_real, [_grilla(["82,00"])])  # ni recargando cambia
    with pytest.raises(bot.ValorGuardadoErrado, match=r"\$82"):
        bot.verificar_aceptado_guardado(pagina_real, 1, 822030, segundos=0.3)


def test_si_la_grilla_no_se_refresco_se_recarga_antes_de_acusar(pagina_real):
    """HUS552402, 14-10-2026: el valor quedó en 115.365 y la grilla seguía en 1."""
    _servir(pagina_real, [_grilla(["1,00"]), _grilla(["115.365,00"])])
    bot.verificar_aceptado_guardado(pagina_real, 1, 115365, segundos=0.3)
    assert bot.aceptado_en_grilla(pagina_real, 1) == 115365


def test_un_valor_guardado_igual_pasa(pagina_real):
    pagina_real.set_content(_grilla(["822.030,00"]))
    bot.verificar_aceptado_guardado(pagina_real, 1, 822030, segundos=0.3)


# ─── La factura con un valor errado no se envía ─────────────────────────────


class _PaginaQuieta:
    def wait_for_timeout(self, ms: int) -> None:
        pass


def test_procesar_factura_no_envia_si_quedo_un_valor_errado(monkeypatch):
    llamadas: list[str] = []
    for nombre in ("ir_a_respuesta_glosa_web", "filtrar_por_factura", "abrir_factura"):
        monkeypatch.setattr(bot, nombre, lambda *a, **k: None)
    monkeypatch.setattr(bot, "abrir_modal_objecion", lambda page, num, rehacer, **k: object())
    monkeypatch.setattr(bot, "llenar_informacion_glosa", lambda *a, **k: None)
    monkeypatch.setattr(bot, "confirmar_modal", lambda *a, **k: None)

    def _verificar(page, num, esperado):
        llamadas.append(f"verifica {num}")
        if num == 1:
            raise bot.ValorGuardadoErrado("quedó 82")

    monkeypatch.setattr(bot, "verificar_aceptado_guardado", _verificar)

    def _no_debe_llamarse(*a, **k):
        raise AssertionError("no se debe pulsar Confirmar ni el botón verde")

    monkeypatch.setattr(bot, "confirmar_form_principal", _no_debe_llamarse)
    monkeypatch.setattr(bot, "enviar_finalizar", _no_debe_llamarse)

    objeciones = [
        {"num": 1, "aceptado": 822030, "detalle": "A"},
        {"num": 2, "aceptado": 1072489, "detalle": "B"},
        {"num": 3, "aceptado": 0, "detalle": "C"},
    ]
    reg = bot.procesar_factura(_PaginaQuieta(), "557907", "HUS0000557907", objeciones, [])
    assert reg["estado"] == "VALOR_ERRADO"
    assert "[1]" in reg["detalle"]
    # Solo se verifica en la grilla lo que acepta valor; la objeción en 0 no.
    assert llamadas == ["verifica 1", "verifica 2"]


def test_un_valor_mal_escrito_no_se_confirma(monkeypatch):
    confirmadas: list[int] = []
    for nombre in ("ir_a_respuesta_glosa_web", "filtrar_por_factura", "abrir_factura"):
        monkeypatch.setattr(bot, nombre, lambda *a, **k: None)
    monkeypatch.setattr(bot, "abrir_modal_objecion", lambda page, num, rehacer, **k: num)
    monkeypatch.setattr(bot, "_cerrar_popup_forzado", lambda page: None)
    monkeypatch.setattr(bot, "_screenshot_debug", lambda *a, **k: None)

    def _llenar(ctx, page, aceptado, detalle):
        if aceptado:
            raise bot.ValorAceptadoMalEscrito("quedó 82,00")

    monkeypatch.setattr(bot, "llenar_informacion_glosa", _llenar)
    monkeypatch.setattr(bot, "confirmar_modal", lambda ctx, page: confirmadas.append(ctx))
    monkeypatch.setattr(bot, "confirmar_form_principal", lambda page: None)
    monkeypatch.setattr(bot, "enviar_finalizar", lambda *a, **k: "PENDIENTES: 1")

    objeciones = [
        {"num": 1, "aceptado": 822030, "detalle": "A"},
        {"num": 2, "aceptado": 0, "detalle": "B"},
    ]
    reg = bot.procesar_factura(_PaginaQuieta(), "557907", "HUS0000557907", objeciones, [])
    assert confirmadas == [2]  # la #1 nunca se confirmó, ni en el reintento
    assert "fallaron: [1]" in reg["detalle"]


def test_con_rehacer_una_objecion_no_reescrita_no_se_envia(monkeypatch):
    """Con --rehacer, la que falla conserva su respuesta vieja: no se manda."""
    for nombre in ("ir_a_respuesta_glosa_web", "filtrar_por_factura", "abrir_factura"):
        monkeypatch.setattr(bot, nombre, lambda *a, **k: None)
    monkeypatch.setattr(bot, "abrir_modal_objecion", lambda page, num, rehacer, **k: num)
    monkeypatch.setattr(bot, "_cerrar_popup_forzado", lambda page: None)
    monkeypatch.setattr(bot, "_screenshot_debug", lambda *a, **k: None)
    monkeypatch.setattr(bot, "verificar_aceptado_guardado", lambda *a, **k: None)

    def _llenar(ctx, page, aceptado, detalle):
        if ctx == 2:
            raise bot.ValorAceptadoMalEscrito("quedó 1,00")

    monkeypatch.setattr(bot, "llenar_informacion_glosa", _llenar)
    monkeypatch.setattr(bot, "confirmar_modal", lambda ctx, page: None)

    def _no_debe_llamarse(*a, **k):
        raise AssertionError("no se debe pulsar Confirmar ni el botón verde")

    monkeypatch.setattr(bot, "confirmar_form_principal", _no_debe_llamarse)
    monkeypatch.setattr(bot, "enviar_finalizar", _no_debe_llamarse)
    objeciones = [
        {"num": 1, "aceptado": 822030, "detalle": "A"},
        {"num": 2, "aceptado": 1072489, "detalle": "B"},
    ]
    reg = bot.procesar_factura(
        _PaginaQuieta(), "557907", "HUS0000557907", objeciones, [], rehacer=True
    )
    assert reg["estado"] == "ERROR"
    assert "no se envió" in reg["detalle"] and "[2]" in reg["detalle"]
