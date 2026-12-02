"""Los robots de respuesta nunca dan por enviada una factura que el portal no confirmó.

POR QUÉ EXISTE (A2 del plan del fin de semana, 27-11-2026). Cada uno de los cuatro
robots que contestan glosas en un portal tenía un error callado que decidía si la
glosa quedaba radicada:

- SIMED escribía `OK_SIN_DIALOGO` cuando el portal no decía nada después del botón
  verde, y el radicador la daba por RADICADA porque llevaba «OK». Si «Iniciar subida»
  no se dejaba oprimir, la objeción se guardaba sin soportes y nadie se enteraba
  (le pasó a la HUS564583 el 19-10-2026).
- COOSALUD escribía `TERMINADA_SIN_CARTEL`, que el motor contaba como éxito del lote,
  y `--saltar-csv` la saltaba en la corrida siguiente como si estuviera cerrada.
- FOMAG (ratificadas) contaba el renglón como hecho aunque el ✓ no se hubiera oprimido,
  y daba OK sin mirar si Horus guardó la respuesta.
- DGH escribía `GRABADO_SIN_DIALOGO`, que se lee como «grabado».

Y en SIMED y COOSALUD, si la sesión no volvía, el lote se cortaba sin decir nada: la
factura que iba y las que faltaban desaparecían del reporte.

Aquí no hay navegador ni portal: se imitan, y el portal «se cae» justo donde importa.
"""

from __future__ import annotations

import csv
import sys
import types
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import _sin_confirmar as sc  # noqa: E402
import radicar_glosas_simed as rad_simed  # noqa: E402
import responder_glosas_coosalud as coosalud  # noqa: E402
import responder_glosas_dgh as dgh  # noqa: E402
import responder_glosas_fomag as fomag  # noqa: E402
import responder_glosas_simed as simed  # noqa: E402

SESION_MUERTA = "Error: Target page, context or browser has been closed"


def _leer_reporte(ruta: Path) -> list[dict]:
    with ruta.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


# ─── Lo común ───────────────────────────────────────────────────────────────


def test_el_aviso_dice_la_factura_el_paso_y_el_error(caplog):
    caplog.set_level("WARNING")
    texto = sc.aviso_radicacion(simed.logger, "HUS0000561233", "subir los soportes", "se cayó")
    assert texto == "[RADICACION] factura HUS0000561233: no se pudo subir los soportes: se cayó"
    assert texto in caplog.text


def test_el_resumen_cuenta_las_sin_confirmar_y_las_sin_intentar(caplog):
    caplog.set_level("INFO")
    filas = [
        {"factura": "HUS1", "estado": "OK"},
        {"factura": "HUS2", "estado": sc.NO_CONFIRMADA},
        {"factura": "HUS3", "estado": sc.SIN_INTENTAR},
        {"factura": "HUS4", "estado": sc.NO_CONFIRMADA},
    ]
    assert sc.resumen_sin_confirmar(filas, simed.logger) == 2
    assert "Sin confirmar en el portal: 2" in caplog.text and "HUS2, HUS4" in caplog.text
    assert "Sin intentar (el lote se cortó antes): 1" in caplog.text


def test_sin_nada_pendiente_el_resumen_lo_dice_con_un_cero(caplog):
    caplog.set_level("INFO")
    assert sc.resumen_sin_confirmar([{"factura": "HUS1", "estado": "OK"}], simed.logger) == 0
    assert "Sin confirmar en el portal: 0." in caplog.text


# ─── Un navegador de mentira para los main() ─────────────────────────────────


class _PaginaNada:
    """La página de un navegador que nunca se usa de verdad (los pasos se imitan)."""

    frames: list = []

    def __getattr__(self, nombre):
        return lambda *a, **k: None


class _Navegador:
    def new_context(self, **kw):
        return types.SimpleNamespace(new_page=lambda: _PaginaNada())

    def close(self):
        pass


class _Playwright:
    def __init__(self):
        self.chromium = types.SimpleNamespace(
            launch=lambda **kw: _Navegador(),
            launch_persistent_context=lambda **kw: types.SimpleNamespace(
                pages=[_PaginaNada()], new_page=lambda: _PaginaNada(), close=lambda: None
            ),
        )

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _sin_navegador(bot, monkeypatch, entradas: list[int] | None = None):
    """Quita el navegador, las claves y el registro a archivo. `entradas` cuenta los login."""
    entradas = entradas if entradas is not None else []
    monkeypatch.setattr(bot, "_exigir_playwright", lambda: None)
    monkeypatch.setattr(bot, "cargar_credenciales", lambda: ("usuario", "clave"))
    monkeypatch.setattr(bot, "setup_logging", lambda *a, **k: None)
    monkeypatch.setattr(bot, "sync_playwright", lambda: _Playwright())
    return entradas


# ─── SIMED ──────────────────────────────────────────────────────────────────


class _Boton:
    def __init__(self):
        self.clics = 0

    @property
    def first(self):
        return self

    def wait_for(self, **kw):
        pass

    def locator(self, selector):
        return self

    def click(self, **kw):
        self.clics += 1

    def count(self):
        return 1

    def is_visible(self):
        return True


class _PaginaSimed:
    frames: list = []

    def __init__(self):
        self.boton = _Boton()

    def locator(self, selector):
        return self.boton

    def wait_for_timeout(self, ms):
        pass


@pytest.fixture
def simed_sin_portal(monkeypatch):
    """El SIMED imitado: todo funciona hasta el botón verde, y ahí el portal calla."""
    for nombre in (
        "ir_a_respuesta_glosa_web",
        "filtrar_por_factura",
        "abrir_factura",
        "llenar_informacion_glosa",
        "confirmar_modal",
        "verificar_aceptado_guardado",
        "confirmar_form_principal",
        "_screenshot_debug",
        "_screenshot_evidencia",
        "_cerrar_popup_forzado",
    ):
        monkeypatch.setattr(simed, nombre, lambda *a, **k: None)
    monkeypatch.setattr(simed, "abrir_modal_objecion", lambda *a, **k: "ventanita")
    monkeypatch.setattr(simed, "subir_soportes_modal", lambda *a, **k: "")
    monkeypatch.setattr(simed, "leer_mensaje_portal", lambda page, segundos=14: "")


def _objecion(factura: str = "HUS0000561233", num: int = 1) -> dict:
    return {"factura": factura, "num": num, "aceptado": 0, "detalle": "texto", "objetado": None}


def test_simed_sin_mensaje_tras_el_boton_verde_es_no_confirmada(simed_sin_portal, caplog):
    caplog.set_level("WARNING")
    pagina = _PaginaSimed()
    estado = simed.enviar_finalizar(pagina, "561233")
    assert pagina.boton.clics == 1, "el robot sí oprimió el botón verde"
    assert estado == sc.NO_CONFIRMADA
    assert "[RADICACION] factura 561233" in caplog.text


def test_simed_la_factura_queda_no_confirmada_y_dice_que_se_mire(simed_sin_portal):
    reg = simed.procesar_factura(
        _PaginaSimed(), "561233", "HUS0000561233", [_objecion()], [], subir_soportes=False
    )
    assert reg["estado"] == sc.NO_CONFIRMADA
    assert "mírela en el SIMED" in reg["detalle"]


def test_simed_sin_soportes_confirmados_no_queda_como_enviada(simed_sin_portal, monkeypatch):
    """El portal dijo «Registro completado», pero los soportes de la #2 no subieron."""
    monkeypatch.setattr(simed, "enviar_finalizar", lambda *a, **k: "OK")
    motivos = {1: "", 2: "«Iniciar subida» no se dejó oprimir: Timeout 5000ms exceeded"}
    actual = {"num": 0}

    def abrir(page, num, rehacer, objetado=None):
        actual["num"] = num
        return "ventanita"

    monkeypatch.setattr(simed, "abrir_modal_objecion", abrir)
    monkeypatch.setattr(simed, "subir_soportes_modal", lambda *a, **k: motivos[actual["num"]])
    reg = simed.procesar_factura(
        _PaginaSimed(),
        "561233",
        "HUS0000561233",
        [_objecion(num=1), _objecion(num=2)],
        [Path("HUS0000561233.pdf")],
    )
    assert reg["estado"] == sc.NO_CONFIRMADA
    assert "#2" in reg["detalle"] and "#1" not in reg["detalle"]


class _Lista:
    def __init__(self, elementos):
        self.elementos = list(elementos)

    def count(self):
        return len(self.elementos)

    def nth(self, i):
        return self.elementos[i]

    @property
    def first(self):
        return self.elementos[0] if self.elementos else _Lista([])


class _Marco:
    def __init__(self, encuentra: dict):
        self.encuentra = encuentra

    def locator(self, selector):
        return _Lista(self.encuentra.get(selector, []))


class _PaginaMarcos:
    def __init__(self, *marcos):
        self.frames = list(marcos)

    def wait_for_timeout(self, ms):
        pass


def test_simed_iniciar_subida_que_no_responde_ya_no_se_calla(monkeypatch, caplog):
    """Antes: `except PlaywrightTimeout: pass` y la objeción seguía sin soportes."""

    class _Entrada:
        def set_input_files(self, rutas):
            pass

    class _BotonSordo:
        def is_visible(self):
            return True

        def click(self, timeout=None):
            raise simed.PlaywrightTimeout("Timeout 5000ms exceeded")

    ctx = _Marco(
        {"input[type='file']": [_Entrada()], ".fileupload-buttonbar .start": [_BotonSordo()]}
    )
    monkeypatch.setattr(simed, "_clic_tab", lambda *a, **k: None)
    monkeypatch.setattr(simed, "_ya_tiene_soportes", lambda c: False)
    caplog.set_level("WARNING")
    motivo = simed.subir_soportes_modal(ctx, _PaginaMarcos(ctx), [Path("HUS0000561233.pdf")])
    assert motivo and "Iniciar subida" in motivo
    assert "Iniciar subida" in caplog.text


def test_simed_soportes_que_ya_estaban_no_son_un_problema(monkeypatch):
    monkeypatch.setattr(simed, "_clic_tab", lambda *a, **k: None)
    monkeypatch.setattr(simed, "_ya_tiene_soportes", lambda c: True)
    ctx = _Marco({})
    assert simed.subir_soportes_modal(ctx, _PaginaMarcos(ctx), [Path("x.pdf")]) == ""


@pytest.mark.parametrize(
    "lo_que_dijo",
    [sc.NO_CONFIRMADA, "OK_SIN_DIALOGO", "MENSAJE: Proceso OK, pendiente de soportes"],
)
def test_el_radicador_del_simed_solo_da_por_radicada_la_que_dijo_ok(
    monkeypatch, tmp_path, lo_que_dijo
):
    """Antes bastaba con que el estado llevara «OK» por algún lado."""
    monkeypatch.setattr(simed, "abrir_factura", lambda page, corta: None)
    monkeypatch.setattr(simed, "enviar_finalizar", lambda page, corta, ev: lo_que_dijo)
    rad_simed.radicar.evidencias = str(tmp_path)
    with pytest.raises(RuntimeError, match="no confirmó"):
        rad_simed.radicar(object(), {"factura": "HUS0000561233"})


def test_el_radicador_del_simed_con_ok_si_la_da_por_radicada(monkeypatch, tmp_path):
    monkeypatch.setattr(simed, "abrir_factura", lambda page, corta: None)
    monkeypatch.setattr(simed, "enviar_finalizar", lambda page, corta, ev: "OK")
    rad_simed.radicar.evidencias = str(tmp_path)
    radicado, _ = rad_simed.radicar(object(), {"factura": "HUS0000561233"})
    assert radicado == "SIMED-561233"


def _correr_simed(monkeypatch, tmp_path, procesar, login=None) -> Path:
    _sin_navegador(simed, monkeypatch)
    monkeypatch.setattr(simed, "login", login or (lambda page, u, p: None))
    monkeypatch.setattr(
        simed,
        "leer_excel_respuestas",
        lambda ruta: {
            "1": [_objecion("HUS0000000001")],
            "2": [_objecion("HUS0000000002")],
            "3": [_objecion("HUS0000000003")],
        },
    )
    monkeypatch.setattr(simed, "procesar_factura", procesar)
    reporte = tmp_path / "reporte.csv"
    argv = ["x", "--excel", str(tmp_path / "x.xlsx"), "--todas", "--sin-soportes"]
    argv += ["--sin-evidencias", "--reporte", str(reporte)]
    monkeypatch.setattr(sys, "argv", argv)
    assert simed.main() == 0
    return reporte


def _reg_simed(larga: str, estado: str, detalle: str = "") -> dict:
    return {"factura": larga, "objeciones": 1, "estado": estado, "detalle": detalle}


def test_simed_el_resumen_del_lote_cuenta_la_no_confirmada(monkeypatch, tmp_path, caplog):
    caplog.set_level("INFO")

    def procesar(page, corta, larga, *a, **k):
        return _reg_simed(larga, sc.NO_CONFIRMADA if corta == "2" else "OK")

    _correr_simed(monkeypatch, tmp_path, procesar)
    assert "Sin confirmar en el portal: 1" in caplog.text
    assert "HUS0000000002" in caplog.text


def test_simed_si_la_sesion_no_vuelve_el_lote_no_se_corta_callado(monkeypatch, tmp_path, caplog):
    """La HUS…01 mata la sesión y el SIMED ya no deja entrar: antes, el reporte quedaba vacío."""
    caplog.set_level("INFO")
    entradas = {"n": 0}

    def login(page, u, p):
        entradas["n"] += 1
        if entradas["n"] > 1:
            raise simed.PlaywrightTimeout("Timeout 15000ms exceeded")

    def procesar(page, corta, larga, *a, **k):
        return _reg_simed(larga, "ERROR", SESION_MUERTA)

    reporte = _correr_simed(monkeypatch, tmp_path, procesar, login)
    filas = _leer_reporte(reporte)
    assert [(f["factura"], f["estado"]) for f in filas] == [
        ("HUS0000000001", "ERROR"),
        ("HUS0000000002", sc.SIN_INTENTAR),
        ("HUS0000000003", sc.SIN_INTENTAR),
    ]
    assert "Sin intentar (el lote se cortó antes): 2" in caplog.text


def test_simed_la_factura_que_mata_la_sesion_dos_veces_sigue_en_el_reporte(monkeypatch, tmp_path):
    """Antes, al segundo intento se volvía a entrar y la factura no se anotaba."""

    def procesar(page, corta, larga, *a, **k):
        return (
            _reg_simed(larga, "ERROR", SESION_MUERTA) if corta == "1" else _reg_simed(larga, "OK")
        )

    filas = _leer_reporte(_correr_simed(monkeypatch, tmp_path, procesar))
    assert [(f["factura"], f["estado"]) for f in filas] == [
        ("HUS0000000001", "ERROR"),
        ("HUS0000000002", "OK"),
        ("HUS0000000003", "OK"),
    ]


# ─── COOSALUD ───────────────────────────────────────────────────────────────


class _BotonCoosalud:
    def click(self, **kw):
        pass


class _PaginaCoosalud:
    """Todo responde hasta «Sí, Terminar!»; el cartel de cierre no sale nunca."""

    def locator(self, selector):
        return selector

    def wait_for_selector(self, selector, timeout=0, **kw):
        if "ha cerrado una cuenta" in selector:
            raise coosalud.PlaywrightTimeout("Timeout 30000ms exceeded")

    def screenshot(self, **kw):
        raise AssertionError("sin el cartel no hay pantallazo de cierre")

    def wait_for_timeout(self, ms):
        pass


@pytest.fixture
def coosalud_sin_cartel(monkeypatch):
    monkeypatch.setattr(coosalud, "_primer_visible", lambda loc: _BotonCoosalud())
    monkeypatch.setattr(coosalud, "_screenshot_debug", lambda *a, **k: None)


def test_coosalud_sin_el_cartel_de_cierre_es_no_confirmada(coosalud_sin_cartel, tmp_path, caplog):
    caplog.set_level("WARNING")
    estado = coosalud.terminar_respuesta(_PaginaCoosalud(), "HUS0000531879", tmp_path)
    assert estado == sc.NO_CONFIRMADA
    assert "[RADICACION] factura HUS0000531879" in caplog.text


def test_coosalud_la_factura_no_dice_evidencia_capturada(
    coosalud_sin_cartel, monkeypatch, tmp_path
):
    monkeypatch.setattr(coosalud, "abrir_factura", lambda page, factura: None)
    monkeypatch.setattr(coosalud, "preparar_grilla", lambda page: None)
    monkeypatch.setattr(coosalud, "esperar_glosas", lambda page, **kw: {"1": "RESPONDIDA"})
    monkeypatch.setattr(coosalud, "leer_pendientes_accionables", lambda page: set())
    reg = coosalud.procesar_factura(
        _PaginaCoosalud(), "HUS0000531879", [], 0, {}, tmp_path, solo_terminar=True
    )
    assert reg["estado"] == sc.NO_CONFIRMADA
    assert "evidencia capturada" not in reg["detalle"]
    assert "mírela en el portal" in reg["detalle"]


def _correr_coosalud(monkeypatch, tmp_path, procesar, login=None, extra=()) -> Path:
    _sin_navegador(coosalud, monkeypatch)
    monkeypatch.setattr(coosalud, "login", login or (lambda page, u, p: None))
    monkeypatch.setattr(coosalud.time, "sleep", lambda s: None)
    monkeypatch.setattr(coosalud, "procesar_factura", procesar)
    reporte = tmp_path / "reporte.csv"
    argv = ["x", "--solo-terminar", "--facturas", "HUS0000000001,HUS0000000002,HUS0000000003"]
    argv += ["--reporte", str(reporte), "--evidencias", str(tmp_path / "ev"), *extra]
    monkeypatch.setattr(sys, "argv", argv)
    assert coosalud.main() == 0
    return reporte


def _reg_coosalud(factura: str, estado: str, detalle: str = "") -> dict:
    return {"factura": factura, "grupos": 0, "glosas": 0, "estado": estado, "detalle": detalle}


def test_coosalud_el_resumen_del_lote_cuenta_la_no_confirmada(monkeypatch, tmp_path, caplog):
    caplog.set_level("INFO")

    def procesar(page, factura, *a, **k):
        return _reg_coosalud(factura, sc.NO_CONFIRMADA if factura.endswith("3") else "OK")

    _correr_coosalud(monkeypatch, tmp_path, procesar)
    assert "Sin confirmar en el portal: 1" in caplog.text
    assert "HUS0000000003" in caplog.text


def test_coosalud_si_la_sesion_no_vuelve_el_lote_no_se_corta_callado(monkeypatch, tmp_path, caplog):
    caplog.set_level("INFO")
    entradas = {"n": 0}

    def login(page, u, p):
        entradas["n"] += 1
        if entradas["n"] > 1:
            raise RuntimeError("el portal no carga")

    def procesar(page, factura, *a, **k):
        return _reg_coosalud(factura, "ERROR", SESION_MUERTA)

    filas = _leer_reporte(_correr_coosalud(monkeypatch, tmp_path, procesar, login))
    assert [(f["factura"], f["estado"]) for f in filas] == [
        ("HUS0000000001", "ERROR"),
        ("HUS0000000002", sc.SIN_INTENTAR),
        ("HUS0000000003", sc.SIN_INTENTAR),
    ]
    assert "Sin intentar (el lote se cortó antes): 2" in caplog.text


def test_coosalud_saltar_csv_no_salta_las_que_no_se_confirmaron(monkeypatch, tmp_path):
    """Una NO_CONFIRMADA (o la vieja TERMINADA_SIN_CARTEL) se vuelve a mirar; una OK no."""
    previo = tmp_path / "previo.csv"
    previo.write_text(
        "factura,grupos,glosas,estado,detalle\n"
        f"HUS0000000001,0,0,{sc.NO_CONFIRMADA},\n"
        "HUS0000000002,0,0,TERMINADA_SIN_CARTEL,\n"
        "HUS0000000003,0,0,OK,\n",
        encoding="utf-8",
    )
    vistas: list[str] = []

    def procesar(page, factura, *a, **k):
        vistas.append(factura)
        return _reg_coosalud(factura, "OK")

    _correr_coosalud(monkeypatch, tmp_path, procesar, extra=("--saltar-csv", str(previo)))
    assert vistas == ["HUS0000000001", "HUS0000000002"]


# ─── FOMAG (ratificadas) ────────────────────────────────────────────────────


class _BotonGuardarRespuesta:
    def __init__(self, cierra: bool):
        self.cierra, self.visible, self.clics = cierra, True, 0

    def click(self, **kw):
        self.clics += 1
        if self.cierra:
            self.visible = False  # Horus volvió a la lista

    def is_visible(self):
        return self.visible


class _ListaHorus:
    def __init__(self, boton):
        self.boton = boton

    def count(self):
        return 1

    def nth(self, i):
        return self.boton


class _PaginaHorus:
    def __init__(self, cierra: bool):
        self.boton = _BotonGuardarRespuesta(cierra)

    def locator(self, selector):
        assert "GUARDAR RESPUESTA" in selector
        return _ListaHorus(self.boton)

    def screenshot(self, **kw):
        pass

    def wait_for_timeout(self, ms):
        pass


class _Celda:
    def evaluate(self, js):
        return "RE9901"


@pytest.fixture
def horus(monkeypatch):
    """Un formulario de un renglón; cada prueba decide qué falla."""
    caja = {"guardar_fila": "guardada", "tamano": "", "ilegibles": []}

    def filas(tabla, ilegibles=None):
        if ilegibles is not None:
            ilegibles.extend(caja["ilegibles"])
        return ["renglón 1"]

    monkeypatch.setattr(fomag, "abrir_respuesta", lambda page, factura: True)
    monkeypatch.setattr(fomag, "_set_page_size_max", lambda page: caja["tamano"])
    monkeypatch.setattr(fomag, "_tabla_formulario", lambda page: object())
    monkeypatch.setattr(
        fomag,
        "_headers_formulario",
        lambda tabla: ["Cod Rta2 RAT", "Detalle Rta 2 prestador", "Archivo", "Guardar"],
    )
    monkeypatch.setattr(fomag, "_filas_formulario", filas)
    monkeypatch.setattr(fomag, "_celda", lambda fila, idx: _Celda())
    monkeypatch.setattr(fomag, "_elegir_codigo_en_celda", lambda page, celda, cod: True)
    monkeypatch.setattr(fomag, "_cargar_detalle_en_celda", lambda page, celda, texto: True)
    monkeypatch.setattr(fomag, "_guardar_fila", lambda page, fila, idx: caja["guardar_fila"])
    monkeypatch.setattr(fomag, "_screenshot_debug", lambda *a, **k: None)
    monkeypatch.setattr(fomag, "ESPERA_DEL_GUARDADO_S", 0)
    return caja


def _responder(pagina, tmp_path):
    return fomag.responder_glosa(pagina, "HUS511575", "RE9901", "texto", tmp_path)


def test_fomag_guardar_respuesta_sin_que_horus_vuelva_a_la_lista_es_no_confirmada(
    horus, tmp_path, caplog
):
    caplog.set_level("WARNING")
    pagina = _PaginaHorus(cierra=False)  # el portal se cayó al oprimir GUARDAR RESPUESTA
    reg = _responder(pagina, tmp_path)
    assert pagina.boton.clics == 1
    assert reg["estado"] == sc.NO_CONFIRMADA
    assert "[RADICACION] factura HUS511575" in caplog.text


def test_fomag_cuando_horus_vuelve_a_la_lista_es_ok(horus, tmp_path):
    reg = _responder(_PaginaHorus(cierra=True), tmp_path)
    assert reg["estado"] == "OK"


def test_fomag_el_renglon_sin_su_check_no_cuenta_como_hecho(horus, tmp_path, caplog):
    """Antes: «no pude dar el ✓» y el renglón contaba; salía OK con GUARDAR RESPUESTA."""
    horus["guardar_fila"] = ""
    caplog.set_level("WARNING")
    pagina = _PaginaHorus(cierra=True)
    reg = _responder(pagina, tmp_path)
    assert reg["ok"] == 0 and reg["estado"] != "OK"
    assert pagina.boton.clics == 0, "con ningún renglón guardado no se oprime GUARDAR RESPUESTA"
    assert "[RADICACION] factura HUS511575" in caplog.text


def test_fomag_el_check_sin_el_aviso_de_guardado_queda_no_confirmada(horus, tmp_path):
    horus["guardar_fila"] = "sin aviso"
    reg = _responder(_PaginaHorus(cierra=True), tmp_path)
    assert reg["estado"] == sc.NO_CONFIRMADA
    assert "renglón 1" in reg["detalle"]


def test_fomag_sin_poder_ver_todos_los_renglones_queda_no_confirmada(horus, tmp_path):
    horus["tamano"] = "el selector no respondió"
    reg = _responder(_PaginaHorus(cierra=True), tmp_path)
    assert reg["estado"] == sc.NO_CONFIRMADA
    assert "Rows per page" in reg["detalle"]


def test_fomag_un_renglon_que_no_se_dejo_leer_queda_no_confirmada(horus, tmp_path):
    horus["ilegibles"] = [2]
    reg = _responder(_PaginaHorus(cierra=True), tmp_path)
    assert reg["estado"] == sc.NO_CONFIRMADA
    assert "renglones [2]" in reg["detalle"]


class _Cuadro:
    """El cuadro del detalle de Horus: el campo se llena; su Guardar no se deja oprimir."""

    def __init__(self, elementos):
        self.elementos = elementos

    def count(self):
        return len(self.elementos)

    def nth(self, i):
        return self.elementos[i]


class _Campo:
    def is_visible(self):
        return True

    def fill(self, texto):
        self.texto = texto

    def dispatch_event(self, evento):
        pass


class _GuardarFueraDeLaPantalla:
    def is_visible(self):
        return True

    def inner_text(self):
        return "GUARDAR"

    def click(self, **kw):
        raise fomag.PlaywrightTimeout("element is outside of the viewport")


class _PaginaDelDetalle:
    def __init__(self):
        self.campo = _Campo()

    def locator(self, selector):
        if "textarea" in selector:
            return _Cuadro([self.campo])
        if "Guardar" in selector:
            return _Cuadro([_GuardarFueraDeLaPantalla()])
        return _Cuadro([])

    def wait_for_timeout(self, ms):
        pass


class _CeldaDelLapiz:
    def locator(self, selector):
        return _Cuadro([types.SimpleNamespace(is_visible=lambda: True, click=lambda **k: None)])


def test_fomag_el_detalle_sin_su_guardar_no_cuenta_como_cargado(monkeypatch, caplog):
    """Antes se callaba y el ✓ guardaba el renglón sin el escrito."""
    monkeypatch.setattr(fomag, "_disparar_eventos", lambda *a, **k: None)
    caplog.set_level("WARNING")
    assert fomag._cargar_detalle_en_celda(_PaginaDelDetalle(), _CeldaDelLapiz(), "texto") is False
    assert "Guardar del cuadro del detalle" in caplog.text


def test_fomag_el_resumen_del_lote_cuenta_la_no_confirmada(monkeypatch, tmp_path, caplog):
    caplog.set_level("INFO")
    _sin_navegador(fomag, monkeypatch)
    monkeypatch.setattr(fomag, "login", lambda page, u, p: None)
    monkeypatch.setattr(fomag, "ir_a_pestana", lambda page, tab: None)

    def responder(page, factura, *a, **k):
        estado = sc.NO_CONFIRMADA if factura == "HUS2" else "OK"
        return {"factura": factura, "filas": 1, "ok": 1, "estado": estado, "detalle": ""}

    monkeypatch.setattr(fomag, "responder_glosa", responder)
    argv = ["x", "--responder", "--facturas", "HUS1,HUS2", "--perfil", str(tmp_path / "perfil")]
    argv += ["--reporte", str(tmp_path / "rep.csv"), "--evidencias", str(tmp_path / "ev")]
    monkeypatch.setattr(sys, "argv", argv)
    assert fomag.main() == 0
    assert "Sin confirmar en el portal: 1" in caplog.text and "HUS2" in caplog.text


# ─── DGH ────────────────────────────────────────────────────────────────────


@pytest.fixture
def dgh_sin_ventana(monkeypatch):
    """DGH imitado: el modal se llena por coordenadas y GRABAR se oprime."""
    teclado = types.ModuleType("pywinauto.keyboard")
    teclado.send_keys = lambda *a, **k: None
    paquete = types.ModuleType("pywinauto")
    paquete.keyboard = teclado
    monkeypatch.setitem(sys.modules, "pywinauto", paquete)
    monkeypatch.setitem(sys.modules, "pywinauto.keyboard", teclado)
    monkeypatch.setattr(dgh.time, "sleep", lambda s: None)
    monkeypatch.setattr(dgh, "_rect_modal", lambda hwnd: (0, 0, 800, 600))
    monkeypatch.setattr(
        dgh,
        "_targets_modal",
        lambda rect: {
            k: (1, 1) for k in ("check_fila", "concepto", "observaciones", "aplicar", "grabar")
        },
    )
    monkeypatch.setattr(dgh, "_click_abs", lambda x, y: None)


def test_dgh_grabar_sin_leer_el_dialogo_es_no_confirmada(dgh_sin_ventana):
    assert (
        dgh._responder_modal(1, "RE9901", "texto", grabar=True, dump_al_fallar=False)
        == sc.NO_CONFIRMADA
    )


def test_dgh_la_factura_grabada_deja_el_aviso_con_su_numero(dgh_sin_ventana, monkeypatch, caplog):
    fila = types.SimpleNamespace(double_click_input=lambda: None)
    monkeypatch.setattr(dgh, "_abrir_editor", lambda win, dump: None)
    monkeypatch.setattr(dgh, "_cargar_factura", lambda win, factura, dump: None)
    monkeypatch.setattr(dgh, "_esperar_autocargue", lambda win, espera: object())
    monkeypatch.setattr(dgh, "_buscar", lambda *a, **k: fila)
    monkeypatch.setattr(dgh, "_hwnds_modal", lambda: [1])
    caplog.set_level("WARNING")
    estado = dgh.procesar_factura(
        object(), "HUS0000516474", [{"detalle": "texto"}], "RE9901", True, False, False
    )
    assert estado == sc.NO_CONFIRMADA
    assert "[RADICACION] factura HUS0000516474" in caplog.text


def test_dgh_el_resumen_cuenta_la_no_confirmada(monkeypatch, tmp_path, caplog):
    caplog.set_level("INFO")
    monkeypatch.setattr(dgh.sys, "platform", "win32")
    monkeypatch.setitem(sys.modules, "pywinauto", types.ModuleType("pywinauto"))
    monkeypatch.setattr(dgh, "setup_logging", lambda verbose: None)
    monkeypatch.setattr(
        dgh, "leer_excel_respuestas", lambda ruta: {"516474": [{"factura": "HUS0000516474"}]}
    )
    monkeypatch.setattr(dgh, "_pid_dg", lambda *a: 4242)
    monkeypatch.setattr(dgh, "_conectar", lambda pid: object())
    monkeypatch.setattr(dgh, "procesar_factura", lambda *a, **k: sc.NO_CONFIRMADA)
    monkeypatch.setattr(
        sys, "argv", ["x", "--excel", str(tmp_path / "x.xlsx"), "--todas", "--grabar"]
    )
    assert dgh.main() == 0
    assert "Sin confirmar en el portal: 1" in caplog.text and "HUS0000516474" in caplog.text
