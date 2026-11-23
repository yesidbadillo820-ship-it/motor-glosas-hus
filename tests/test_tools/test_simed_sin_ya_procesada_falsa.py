"""Después de una falla, el robot de notas del SIMED no da por procesadas
facturas que siguen pendientes.

POR QUÉ EXISTE. 23-11-2026, acta 918 del Dispensario, 17 notas en «Facturas
Conciliadas» con `tools/cargar_soportes_simed.py`. La 338297 terminó en
SIN_CONFIRMACION (botón verde sin mensaje del portal) y la 338298 en TIMEOUT
(«No encontré el input de búsqueda del filtro»). De ahí en adelante, de la
338299 a la 338303, todas salieron YA_PROCESADA: «Factura X no aparece en la
grilla». Una segunda corrida, con sesión nueva, encontró las cinco en la grilla
y las envió con «Registro completado». Eran YA_PROCESADA falsas: la página había
quedado trabada, y el reporte las contaba como bien.

QUÉ SE PRUEBA, sin navegador (las piezas que deciden):
- después de una factura que no termina limpia, el robot vuelve a entrar al
  portal con una sesión nueva (lo que hizo la segunda corrida);
- una factura que «no aparece» se confirma una vez con la grilla recargada;
- las YA_PROCESADA que llegan después de una falla llevan un aviso, todas,
  hasta que una factura salga OK, y se listan en el resumen final.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import cargar_soportes_simed as bot  # noqa: E402


class _Pagina:
    """Una página de mentira: `trabada` imita la que quedó mal tras una falla."""

    def __init__(self, nombre: str, trabada: bool = False):
        self.nombre, self.trabada, self.cerrada = nombre, trabada, False

    def wait_for_timeout(self, ms):
        pass

    def close(self):
        self.cerrada = True

    def set_default_timeout(self, ms):
        pass


def _info(nota: str, factura: str) -> dict:
    return {"nota": nota, "factura": factura, "gestor": "", "carpeta": "x"}


def _lote(monkeypatch, estados_por_nota: dict[str, str], trabar_en: set[str] | None = None):
    """Corre `procesar_lote` con un `procesar_una` de mentira.

    Con la página trabada, toda factura «no aparece en la grilla»
    (YA_PROCESADA), como el 23-11. Las notas de `trabar_en` dejan la página
    trabada.
    """
    trabar_en = trabar_en or set()
    vistas: list[tuple[str, str]] = []

    def procesar_una(page, info, pantalla, evidencias_dir):
        vistas.append((info["nota"], page.nombre))
        if page.trabada:
            estado = "YA_PROCESADA"
            detalle = f"Factura {info['factura']} no aparece en la grilla"
        else:
            estado, detalle = estados_por_nota.get(info["nota"], "OK"), ""
        if info["nota"] in trabar_en:
            page.trabada = True
        return {
            "nota": info["nota"],
            "factura": info["factura"],
            "estado": estado,
            "detalle": detalle,
        }

    monkeypatch.setattr(bot, "procesar_una", procesar_una)
    nuevas: list[_Pagina] = []

    def limpiar(vieja):
        vieja.close()
        nuevas.append(_Pagina(f"nueva{len(nuevas) + 1}"))
        return nuevas[-1]

    return vistas, nuevas, limpiar


def test_el_lote_del_23_11_ya_no_deja_ya_procesadas_falsas(monkeypatch):
    notas = ["338296", "338297", "338298", "338299", "338300", "338301", "338302", "338303"]
    carpetas = [_info(n, f"HUS{n}") for n in notas]
    vistas, nuevas, limpiar = _lote(
        monkeypatch,
        {"338297": "SIN_CONFIRMACION", "338298": "TIMEOUT"},
        trabar_en={"338297", "338298"},
    )
    resultados: list[dict] = []

    bot.procesar_lote(_Pagina("primera"), carpetas, "conciliadas", None, resultados, limpiar)

    estados = {r["nota"]: r["estado"] for r in resultados}
    assert estados["338297"] == "SIN_CONFIRMACION"
    assert estados["338298"] == "TIMEOUT"
    # Las cinco que el 23-11 salieron YA_PROCESADA falsas ahora se procesan.
    assert [estados[n] for n in notas[3:]] == ["OK"] * 5
    assert len(nuevas) == 2  # una sesión nueva después de cada falla
    assert dict(vistas)["338299"] == "nueva2"


def test_sin_fallas_no_se_vuelve_a_entrar(monkeypatch):
    _, nuevas, limpiar = _lote(monkeypatch, {"2": "YA_PROCESADA"})
    resultados: list[dict] = []

    bot.procesar_lote(
        _Pagina("primera"),
        [_info("1", "HUS1"), _info("2", "HUS2")],
        "conciliadas",
        None,
        resultados,
        limpiar,
    )

    assert [r["estado"] for r in resultados] == ["OK", "YA_PROCESADA"]
    assert nuevas == []


def test_si_la_sesion_nueva_no_bastara_el_aviso_cubre_las_cinco(monkeypatch):
    """Control. Con la misma página de siempre (como antes del arreglo), el falso
    da las cinco YA_PROCESADA del 23-11: así se sabe que las reproduce. Y aun
    así ninguna pasaría callada: las cinco llevan el aviso."""
    notas = ["338297", "338298", "338299", "338300", "338301", "338302", "338303"]
    _lote(monkeypatch, {"338297": "SIN_CONFIRMACION", "338298": "TIMEOUT"}, {"338298"})
    resultados: list[dict] = []

    bot.procesar_lote(
        _Pagina("primera"),
        [_info(n, f"HUS{n}") for n in notas],
        "conciliadas",
        None,
        resultados,
        lambda vieja: vieja,  # sin sesión nueva
    )

    falsas = [r for r in resultados if r["nota"] in notas[2:]]
    assert [r["estado"] for r in falsas] == ["YA_PROCESADA"] * 5
    assert all(bot.AVISO_TRAS_FALLA in r["detalle"] for r in falsas)
    assert bot.dudosas_tras_falla(resultados) == [f"HUS{n}" for n in notas[2:]]


def test_el_aviso_sigue_hasta_que_una_factura_sale_ok(monkeypatch):
    estados = {"1": "TIMEOUT", "2": "YA_PROCESADA", "3": "FALTAN_ARCHIVOS", "4": "YA_PROCESADA"}
    estados |= {"5": "OK", "6": "YA_PROCESADA"}
    _, _, limpiar = _lote(monkeypatch, estados)
    resultados: list[dict] = []

    bot.procesar_lote(
        _Pagina("primera"),
        [_info(n, f"HUS{n}") for n in estados],
        "conciliadas",
        None,
        resultados,
        limpiar,
    )

    con_aviso = [r["nota"] for r in resultados if bot.AVISO_TRAS_FALLA in r["detalle"]]
    assert con_aviso == ["2", "4"]  # la 6 llega después de un OK: no es dudosa
    assert bot.dudosas_tras_falla(resultados) == ["HUS2", "HUS4"]


def test_el_aviso_no_borra_lo_que_dijo_el_portal(monkeypatch):
    _, _, limpiar = _lote(monkeypatch, {"1": "TIMEOUT"}, {"1"})
    resultados: list[dict] = []

    bot.procesar_lote(
        _Pagina("primera"),
        [_info("1", "HUS1"), _info("2", "HUS2")],
        "conciliadas",
        None,
        resultados,
        lambda vieja: vieja,
    )

    assert resultados[1]["detalle"] == (
        f"Factura HUS2 no aparece en la grilla {bot.AVISO_TRAS_FALLA}"
    )


def test_sin_fallas_no_hay_dudosas():
    assert bot.dudosas_tras_falla([{"factura": "HUS1", "estado": "OK", "detalle": ""}]) == []
    assert bot.dudosas_tras_falla([{"factura": "HUS1", "estado": "YA_PROCESADA"}]) == []


def test_la_primera_ya_procesada_del_lote_no_lleva_aviso(monkeypatch):
    _, _, limpiar = _lote(monkeypatch, {"1": "YA_PROCESADA"})
    resultados: list[dict] = []

    bot.procesar_lote(
        _Pagina("primera"), [_info("1", "HUS1")], "conciliadas", None, resultados, limpiar
    )

    assert bot.AVISO_TRAS_FALLA not in resultados[0]["detalle"]


# ─── «No aparece en la grilla» se confirma una vez ──────────────────────────


@pytest.fixture
def navegacion(monkeypatch):
    hechas: list[str] = []
    monkeypatch.setattr(bot, "ir_a_pantalla", lambda page, pantalla: hechas.append("grilla"))
    monkeypatch.setattr(
        bot, "filtrar_por_factura", lambda page, factura: hechas.append(f"filtro {factura}")
    )
    return hechas


def test_si_no_aparece_se_recarga_la_grilla_y_se_filtra_otra_vez(monkeypatch, navegacion):
    intentos: list[int] = []

    def abrir(page, factura):
        intentos.append(1)
        if len(intentos) == 1:
            raise bot.FacturaYaProcesada("no aparece en la grilla")

    monkeypatch.setattr(bot, "abrir_factura", abrir)

    bot.abrir_factura_confirmando(_Pagina("p"), "460442", "conciliadas")

    assert len(intentos) == 2
    assert navegacion == ["grilla", "filtro 460442"]


def test_si_sigue_sin_aparecer_ahora_si_es_ya_procesada(monkeypatch, navegacion):
    def abrir(page, factura):
        raise bot.FacturaYaProcesada("no aparece en la grilla")

    monkeypatch.setattr(bot, "abrir_factura", abrir)

    with pytest.raises(bot.FacturaYaProcesada):
        bot.abrir_factura_confirmando(_Pagina("p"), "452537", "conciliadas")
    assert navegacion == ["grilla", "filtro 452537"]  # se confirmó una sola vez


def test_si_aparece_a_la_primera_no_se_recarga_nada(monkeypatch, navegacion):
    monkeypatch.setattr(bot, "abrir_factura", lambda page, factura: None)

    bot.abrir_factura_confirmando(_Pagina("p"), "455491", "conciliadas")

    assert navegacion == []


# ─── La sesión nueva ─────────────────────────────────────────────────────────


class _Contexto:
    def __init__(self, navegador: "_Navegador"):
        self.navegador, self.cerrado = navegador, False
        self.paginas: list[_Pagina] = []

    def new_page(self):
        pagina = _Pagina(f"nueva{len(self.navegador.contextos)}")
        pagina.context = self
        self.paginas.append(pagina)
        return pagina

    def close(self):
        self.cerrado = True


class _Navegador:
    def __init__(self):
        self.contextos: list[_Contexto] = []

    def new_context(self, **kwargs):
        self.contextos.append(_Contexto(self))
        return self.contextos[-1]


def test_la_sesion_nueva_cierra_la_trabada_y_vuelve_a_entrar(monkeypatch):
    """Lo que hizo la segunda corrida del 23-11: navegador limpio y login."""
    entradas: list[tuple] = []
    monkeypatch.setattr(bot, "login", lambda page, u, c: entradas.append((page.nombre, u, c)))
    navegador = _Navegador()
    vieja = _Pagina("vieja", trabada=True)
    vieja.context = _Contexto(navegador)

    nueva = bot.sesion_nueva(navegador, vieja, "usuario", "clave")

    assert vieja.context.cerrado  # se tiran las cookies de la sesión trabada
    assert nueva.context is navegador.contextos[0] and not nueva.trabada
    assert entradas == [("nueva1", "usuario", "clave")]


def test_si_la_sesion_vieja_no_cierra_igual_entra_de_nuevo(monkeypatch):
    class _ContextoQueFalla(_Contexto):
        def close(self):
            raise RuntimeError("el navegador ya la había cerrado")

    entradas: list[str] = []
    monkeypatch.setattr(bot, "login", lambda page, u, c: entradas.append(page.nombre))
    navegador = _Navegador()
    vieja = _Pagina("vieja")
    vieja.context = _ContextoQueFalla(navegador)

    bot.sesion_nueva(navegador, vieja, "usuario", "clave")

    assert entradas == ["nueva1"]


def test_si_no_logra_volver_a_entrar_las_que_faltan_quedan_en_el_reporte(monkeypatch):
    """Portal caído después de la falla: el reporte sigue teniendo todas."""
    vistas, _, _ = _lote(monkeypatch, {"2": "TIMEOUT"})
    resultados: list[dict] = []

    def no_entra(vieja):
        raise bot.PlaywrightTimeout("el portal no respondió")

    bot.procesar_lote(
        _Pagina("primera"),
        [_info(n, f"HUS{n}") for n in ("1", "2", "3", "4")],
        "conciliadas",
        None,
        resultados,
        no_entra,
    )

    assert [n for n, _ in vistas] == ["1", "2"]  # la 3 y la 4 no se tocan
    assert [(r["nota"], r["estado"]) for r in resultados] == [
        ("1", "OK"),
        ("2", "TIMEOUT"),
        ("3", bot.SIN_INTENTAR),
        ("4", bot.SIN_INTENTAR),
    ]
    assert "el portal no respondió" in resultados[2]["detalle"]
    assert "--lista" in resultados[3]["detalle"]
