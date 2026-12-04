"""La página de un solo campo sube los soportes igual que las otras dos.

CASO REAL. 26-11-2026, portal de la Armada, nota 338135 (NCDGH338135) de la
HUS551353, acta 920 del Hospital Naval de Cartagena. El robot entró, escribió
la nota en el campo único «Nota Credito Conciliacion» y la guardó. Pero:

    (subida tardó >25s, continuando igual)
    Click Confirmar (verde) del modal de soportes
    ...
    Mensaje del portal: Información pendiente por cargar soportes obligatorios
    correspondientes a la NC. CUV, NC, XML,

La Armada todavía tiene la página de antes, la de un solo campo. El SIMED del
Dispensario la cambió por una tabla el 09-11, y solo la tabla y la respuesta de
glosa subían con «Iniciar subida» y esperaban ver los tres «Activo». La página
de un solo campo:
- metía los tres en la ventanita, donde se quedan en cola;
- esperaba 25 s el nombre «NC_338135_», que las carpetas con el NCDGH no traen
  («NC_NCDGH338135_HUS551353.pdf»);
- y confirmaba sin pulsar «Iniciar subida».

Ya con ese arreglo, a las 11:40 del mismo día, el portal abrió su «RESULTADO DE
ERRORES» al confirmar los soportes (pantallazo
`114053_soporte_rechazado_al_confirmar_338135.png`, que Yesid mandó el 02-12):

    El Numero de la NC no corresponde con el reportado ante el Ministerio - HUS551353

El robot escribía el número solo (338135). Esta página también lo compara con el
Ministerio, como la tabla (09-11) y la respuesta de glosa (14-10): va el completo,
NCDGH338135, y los soportes con ese mismo número.

Aquí no hay navegador: la página y la ventanita se imitan. La ventanita es como
la de verdad: lo agregado se queda en cola hasta «Iniciar subida».
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import cargar_soportes_simed as bot  # noqa: E402


def _activo(nombre: str) -> str:
    return f"{nombre}\nRadicación de Factura\n26/11/26 11:22\nActivo"


class _Ventanita:
    """«Soportes NC»: lo agregado queda en cola hasta «Iniciar subida»."""

    def __init__(self, eventos: list[str]):
        self.eventos = eventos
        self.filas: list[str] = []
        self.cola: list[str] = []
        self.agregados: list[list[str]] = []

    def locator(self, selector: str):
        return self

    @property
    def first(self):
        return self

    def count(self) -> int:
        return 1

    def click(self, timeout: int = 0) -> None:  # «Iniciar subida»
        self.eventos.append("iniciar subida")
        self.filas.extend(_activo(n) for n in self.cola)
        self.cola = []

    def inner_text(self, timeout: int = 0) -> str:
        botones = "Agregar archivos...\nIniciar subida\nCancelar subida"
        return "\n".join(
            ["Nombre original\tTipo de Documento\tFecha\tEstado"]
            + self.filas
            + [botones]
            + [f"{n}\n1 KB" for n in self.cola]
        )

    def set_input_files(self, rutas: list[str]) -> None:
        nombres = [Path(r).name for r in rutas]
        self.agregados.append(nombres)
        self.cola.extend(nombres)


class _CampoNota:
    """El campo único «Nota Credito Conciliacion»."""

    def __init__(self):
        self.valor = ""

    def click(self) -> None:
        pass

    def press(self, tecla: str) -> None:
        if tecla == "Delete":
            self.valor = ""

    def input_value(self) -> str:
        return self.valor

    def evaluate(self, js: str, valor: str) -> None:
        self.valor = valor


class _Teclado:
    def __init__(self, campo: _CampoNota):
        self.campo = campo

    def type(self, texto: str, delay: int = 0) -> None:
        self.campo.valor += texto


class _BotonSoportes:
    def __init__(self, eventos: list[str]):
        self.eventos = eventos

    @property
    def first(self):
        return self

    @property
    def last(self):
        return self

    def wait_for(self, state=None, timeout=None) -> None:
        pass

    def click(self, timeout=None) -> None:
        self.eventos.append("Soportes NC")


class _PaginaVieja:
    """La «Glosas Factura» de la Armada del 26-11: un solo campo para la nota."""

    def __init__(self, eventos: list[str]):
        self.campo = _CampoNota()
        self.keyboard = _Teclado(self.campo)
        self.boton = _BotonSoportes(eventos)
        self.esperado_ms = 0

    def locator(self, selector: str):
        return self.boton

    def wait_for_timeout(self, ms: int) -> None:
        self.esperado_ms += ms


@pytest.fixture
def armada(monkeypatch, tmp_path):
    """La nota 338135 de la HUS551353, con su carpeta NCDGH como la del 26-11."""
    eventos: list[str] = []
    pagina = _PaginaVieja(eventos)
    ventanita = _Ventanita(eventos)
    carpeta = tmp_path / "NCDGH338135"
    carpeta.mkdir()
    info = {"nota": "NCDGH338135", "factura": "HUS551353", "carpeta": carpeta}
    for clave, nombre in (
        ("pdf", "NC_NCDGH338135_HUS551353.pdf"),
        ("xml", "XML_NCDGH338135_HUS551353.xml"),
        ("json", "CUV_NCDGH338135_HUS551353.json"),
    ):
        (carpeta / nombre).write_text(nombre, encoding="utf-8")
        info[clave] = carpeta / nombre

    def confirmar(page, iframe, nota):
        eventos.append("confirmar ventanita")
        assert not iframe.cola, "confirmó con soportes todavía en cola"

    monkeypatch.setattr(bot, "_nota_en_la_tabla", lambda page, nota, ctx: None)
    monkeypatch.setattr(bot, "campo_nota_de", lambda page, pantalla: pagina.campo)
    monkeypatch.setattr(bot, "_cerrar_modal_mensajes", lambda page, contexto="": "")
    monkeypatch.setattr(bot, "_esperar_iframe_soportes", lambda page: ventanita)
    monkeypatch.setattr(bot, "_pdf_de_errores", lambda page: "")
    monkeypatch.setattr(bot, "_confirmar_modal_soportes", confirmar)
    monkeypatch.setattr(
        bot,
        "_revisar_errores_al_confirmar",
        lambda page, nota: eventos.append("revisar resultado de errores"),
    )
    return pagina, ventanita, info, eventos


def test_pulsa_iniciar_subida_y_confirma_con_los_tres_activo(armada):
    pagina, ventanita, info, eventos = armada
    assert bot.ingresar_nota_y_subir(pagina, info, "conciliadas") == "soportes_subidos"
    # El completo: con «338135» el portal dijo «El Numero de la NC no corresponde con el
    # reportado ante el Ministerio - HUS551353» (26-11-2026, 11:40).
    assert pagina.campo.valor == "NCDGH338135"
    assert eventos == [
        "Soportes NC",
        "iniciar subida",
        "confirmar ventanita",
        "revisar resultado de errores",
    ]
    texto = ventanita.inner_text()
    assert texto.count("Activo") == 3


def test_no_se_queda_25_segundos_esperando_un_nombre(armada, caplog):
    caplog.set_level("INFO", logger="cargar_simed")
    pagina, _, info, _ = armada
    bot.ingresar_nota_y_subir(pagina, info, "conciliadas")
    assert "subida tardó" not in caplog.text
    assert "los 3 «Activo»" in caplog.text
    assert pagina.esperado_ms < 10_000


def test_los_soportes_van_con_el_numero_del_campo_sin_tocar_los_originales(armada):
    pagina, ventanita, info, _ = armada
    bot.ingresar_nota_y_subir(pagina, info, "conciliadas")
    assert ventanita.agregados == [
        [
            "NC_NCDGH338135_HUS551353.pdf",
            "XML_NCDGH338135_HUS551353.xml",
            "CUV_NCDGH338135_HUS551353.json",
        ]
    ]
    assert sorted(p.name for p in info["carpeta"].iterdir()) == [
        "CUV_NCDGH338135_HUS551353.json",
        "NC_NCDGH338135_HUS551353.pdf",
        "XML_NCDGH338135_HUS551353.xml",
    ]


def test_si_el_portal_rechaza_al_confirmar_se_para_ahi(armada, monkeypatch):
    """Como el 09-11 en la tabla: el rechazo del CUV sale al confirmar la
    ventanita. Antes, esta página seguía a la pasada 2 y guardaba la nota sin
    soportes."""
    pagina, _, info, _ = armada

    def rechazo(page, nota):
        raise bot.SoporteRechazado("El Numero de la NC no corresponde con el reportado")

    monkeypatch.setattr(bot, "_revisar_errores_al_confirmar", rechazo)
    with pytest.raises(bot.SoporteRechazado):
        bot.ingresar_nota_y_subir(pagina, info, "conciliadas")


def test_al_volver_a_correr_no_sube_otra_vez_lo_que_ya_esta_activo(armada):
    pagina, ventanita, info, _ = armada
    ventanita.filas = [
        _activo(n)
        for n in (
            "NC_NCDGH338135_HUS551353.pdf",
            "XML_NCDGH338135_HUS551353.xml",
            "CUV_NCDGH338135_HUS551353.json",
        )
    ]
    bot.ingresar_nota_y_subir(pagina, info, "conciliadas")
    assert ventanita.agregados == []
