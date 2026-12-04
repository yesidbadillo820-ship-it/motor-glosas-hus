"""«Subir Excel»: el botón «Quitar» solo lo ve coordinación (17-11-2026).

Yesid: «quiero aca colocar la opcion de poder quitar lo que se ha subido y que
los gestores no puedan ver esta opcion porque como se ve un gestor subio tres
veces la misma informacion».

El motor ya no deja que un gestor quite un proceso
(`tests/test_api/test_quitar_un_proceso_de_subir_excel.py`). Aquí se cuida la
pantalla: lo que pinta para cada quien, con las funciones de la pantalla
corridas en node, y no solo que el texto esté escrito en el archivo.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
JS = (RAIZ / "static" / "v2" / "v2-entrada.js").read_text(encoding="utf-8")
CSS = (RAIZ / "static" / "v2" / "v2.css").read_text(encoding="utf-8")


def _funcion(nombre: str) -> str:
    i = JS.index(f"  function {nombre}(")
    return JS[i : JS.index("\n  }\n", i) + 5]


# Lo mínimo de la página que usan esas funciones: el escape, los números y las fechas.
_ENTORNO = """
function esc(t){return String(t==null?'':t).replace(/&/g,'&amp;').replace(/</g,'&lt;')
  .replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;');}
var V2 = {num: function(n){ return String(n); }};
function fechaHora(iso){ return iso ? 'FECHA(' + iso + ')' : '—'; }
function estadoTag(e){ return '<span class="tag">' + e + '</span>'; }
"""


def _correr(expresion: str):
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    # Desde el 03-12 (CO-32) la tabla marca el paquete de COOSALUD con `esPaquete`.
    i = JS.index("  var PAQUETE = ")
    guion = (
        _ENTORNO
        + JS[i : JS.index("\n  function esPaquete(", i)]
        + "".join(
            _funcion(n)
            for n in (
                "esPaquete",
                "procesoFilaHtml",
                "procesosTablaHtml",
                "procesosPieHtml",
                "avisoMismoLibroHtml",
                "avisoQuitadoHtml",
            )
        )
        + f"process.stdout.write(JSON.stringify({expresion}));"
    )
    r = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=60, encoding="utf-8"
    )
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def _proceso(**mas) -> dict:
    return {
        "id": 7,
        "codigo": "PRC-20261117-aaa111",
        "archivo_nombre": "GLOSAS Y DEVOLUCIONES.xlsx",
        "usuario_nombre": "GESTOR DE PRUEBA",
        "creado_en": "2026-11-17T20:17:00+00:00",
        "estado": "TERMINADO",
        "resumen": {"facturas": 176},
        "incidencias": 4,
        "mismo_libro_que": None,
        **mas,
    }


REPETIDO = {"id": 5, "codigo": "PRC-20261117-bbb222", "creado_en": "2026-11-17T20:10:00+00:00"}
COORD = {"puedeQuitar": True, "quitados": False, "cuantosQuitados": 2}
GESTOR = {"puedeQuitar": False, "quitados": False, "cuantosQuitados": None}


def _tabla(procesos, op) -> str:
    return _correr(f"procesosTablaHtml({json.dumps(procesos)}, {json.dumps(op)})")


def _columnas(html: str) -> int:
    return len(re.findall(r"<th[ >]", html))


class TestElGestorNoVeLaOpcion:
    def test_su_tabla_no_tiene_el_boton_ni_la_columna(self):
        html = _tabla([_proceso()], GESTOR)
        assert "data-quitar" not in html and ">Quitar<" not in html
        assert _columnas(html) == 7, "las siete columnas de siempre"
        assert html.count("<td") == 7

    def test_tampoco_ve_los_quitados(self):
        assert _correr(f"procesosPieHtml({json.dumps(GESTOR)})") == ""
        # Aunque el motor le mandara un número, sin permiso no se pinta nada.
        con_numero = {**GESTOR, "cuantosQuitados": 3}
        assert _correr(f"procesosPieHtml({json.dumps(con_numero)})") == ""

    def test_lo_que_ve_la_pantalla_lo_decide_el_motor(self):
        """El permiso llega en la respuesta (`puede_quitar`); la pantalla no lo
        deduce del rol guardado en el navegador, que se puede cambiar a mano."""
        cargar = _funcion("cargarProcesos")
        assert "puedeQuitar: !!r.puede_quitar" in cargar
        assert "esCoordinacion" not in cargar


class TestCoordinacionSiLaVe:
    def test_cada_proceso_trae_su_boton(self):
        html = _tabla([_proceso(), _proceso(id=8, codigo="PRC-20261117-ccc333")], COORD)
        assert html.count('data-quitar="') == 2 and 'data-quitar="7"' in html
        assert _columnas(html) == 8
        assert "Quitarlo de esta lista (no se borra)" in html

    def test_el_que_todavia_revisa_el_libro_no_se_puede_quitar(self):
        html = _tabla([_proceso(estado="EN_CURSO")], COORD)
        assert 'data-quitar="7" disabled' in html
        assert "Todavía está revisando el libro" in html

    def test_el_enlace_a_los_quitados_dice_cuantos(self):
        assert "Ver los 2 procesos quitados" in _correr(f"procesosPieHtml({json.dumps(COORD)})")
        uno = {**COORD, "cuantosQuitados": 1}
        assert "Ver el proceso quitado" in _correr(f"procesosPieHtml({json.dumps(uno)})")
        ninguno = {**COORD, "cuantosQuitados": 0}
        assert _correr(f"procesosPieHtml({json.dumps(ninguno)})") == ""

    def test_el_boton_no_abre_el_proceso_al_hacer_clic(self):
        """El renglón entero abre el proceso: el clic de «Quitar» no debe llegar a él."""
        assert "e.stopPropagation(); // el clic del renglón abre el proceso" in _funcion(
            "cargarProcesos"
        )


class TestLosQuitados:
    QUITADO = _proceso(
        quitado_por="COORDINADOR DE PRUEBA",
        quitado_en="2026-11-17T21:00:00+00:00",
        quitado_motivo="Se subió repetido",
    )
    OP = {"puedeQuitar": True, "quitados": True, "cuantosQuitados": 1}

    def test_dicen_quien_cuando_y_por_que_y_se_pueden_devolver(self):
        html = _tabla([self.QUITADO], self.OP)
        assert "<th>Lo quitó</th><th>Motivo</th>" in html
        assert "COORDINADOR DE PRUEBA" in html and "FECHA(2026-11-17T21:00:00+00:00)" in html
        assert "Se subió repetido" in html
        assert 'data-devolver="7"' in html and ">Devolver<" in html
        assert "data-quitar" not in html and "data-proceso" not in html

    def test_sin_motivo_lo_dice(self):
        html = _tabla([{**self.QUITADO, "quitado_motivo": None}], self.OP)
        assert "Sin motivo escrito" in html

    def test_el_pie_explica_que_no_se_borraron(self):
        pie = _correr(f"procesosPieHtml({json.dumps(self.OP)})")
        assert "No se borraron" in pie and "Volver a los procesos" in pie


class TestElLibroRepetidoLoDice:
    def test_en_el_renglon(self):
        html = _tabla([_proceso(mismo_libro_que=REPETIDO)], GESTOR)
        assert "Mismo libro que PRC-20261117-bbb222" in html
        assert "Mismo libro que" not in _tabla([_proceso()], GESTOR)

    def test_en_el_resultado_y_a_cada_quien_lo_suyo(self):
        d = _proceso(mismo_libro_que={**REPETIDO, "usuario_nombre": "GESTOR DE PRUEBA"})
        gestor = _correr(f"avisoMismoLibroHtml({json.dumps(d)}, false)")
        assert "Este mismo libro ya se había subido" in gestor
        assert "PRC-20261117-bbb222" in gestor and "subido por GESTOR DE PRUEBA" in gestor
        assert "el buzón no se duplica" in gestor
        assert "avísele a coordinación" in gestor and "quítelo" not in gestor
        coord = _correr(f"avisoMismoLibroHtml({json.dumps(d)}, true)")
        assert "quítelo en «Procesos anteriores»" in coord

    def test_sin_repetido_no_hay_aviso(self):
        assert _correr(f"avisoMismoLibroHtml({json.dumps(_proceso())}, true)") == ""
        assert "avisoMismoLibroHtml(d, V2.esCoordinacion())" in _funcion("pintarResultado")


class TestLoQueVieneDeUnaPersonaVaEscapado:
    def test_el_nombre_del_archivo_y_el_motivo(self):
        malo = '<img src=x onerror="alert(1)">'
        html = _tabla(
            [
                _proceso(
                    archivo_nombre=malo,
                    quitado_motivo=malo,
                    quitado_por=malo,
                    quitado_en="2026-11-17T21:00:00+00:00",
                )
            ],
            {"puedeQuitar": True, "quitados": True},
        )
        assert "<img" not in html and html.count("&lt;img") == 3


class TestLaVentanaDeQuitar:
    VENTANA = _funcion("quitarProceso")

    def test_dice_que_no_se_borra_y_que_no_toca(self):
        assert "sale de esta lista para todos" in self.VENTANA
        assert "<b>No se borra:</b>" in self.VENTANA and "se puede devolver" in self.VENTANA
        assert "No toca las glosas de la bandeja ni las incidencias del buzón" in self.VENTANA

    def test_el_motivo_es_opcional_y_el_repetido_ya_viene_escrito(self):
        assert "Motivo (opcional)" in self.VENTANA
        assert "Se subió repetido: es el mismo libro del " in self.VENTANA

    def test_el_error_del_motor_se_muestra_y_deja_reintentar(self):
        assert "err.textContent = (ex && ex.message) || String(ex);" in self.VENTANA
        assert "b.disabled = false;" in self.VENTANA

    def test_llama_la_ruta_de_quitar(self):
        assert "'/entrada-unica/procesos/' + p.id + '/quitar'" in self.VENTANA
        assert "'/entrada-unica/procesos/' + p.id + '/devolver'" in _funcion("devolverProceso")


def test_la_columna_del_boton_tiene_su_propia_clase():
    """El 17-11 se le puso `eu-accion`, que ya era la clase de las tarjetas de
    «Qué sigue»: la celda quedó como caja flexible, el botón se salía de la tabla y
    las tarjetas heredaban el ancho de la columna. Se vio al medir en el navegador."""
    assert 'class="eu-col-boton"' in _funcion("procesoFilaHtml")
    assert '<td class="eu-accion"' not in JS
    reglas = re.findall(r"^([^{\n]*\.eu-col-boton[^{\n]*)\{", CSS, flags=re.M)
    assert len(reglas) == 2, reglas
    regla = CSS[CSS.index(".eu-col-boton {") :].split("}", 1)[0]
    # A 1100 de ancho la tabla no cabe: el botón se queda pegado a la derecha.
    assert "position: sticky" in regla and "right: 0" in regla


def test_el_aviso_usa_los_colores_del_sistema():
    regla = CSS[CSS.index(".v2-estado-aviso {") :].split("}", 1)[0]
    for token in ("var(--st-ambar-fondo)", "var(--st-ambar-borde)", "var(--st-ambar)"):
        assert token in regla
    assert "#" not in regla


class TestElQuitadoNoLanzaElRobot:
    """El motor no deja (`_no_si_esta_quitado`); la pantalla no ofrece los botones
    y dice por qué, en vez de dejar que el gestor los oprima y reciba el error."""

    ENVIOS = _funcion("pintarEnvios")

    def test_los_botones_del_robot_no_salen(self):
        assert "var quitado = !!d.quitado_en;" in self.ENVIOS
        assert "var puede = V2.puedeEditar() && !quitado;" in self.ENVIOS
        # Todo lo del robot cuelga de `puede`: casillas, «Enviar…» y «Revisión previa».
        for boton in ("data-escoger=", "data-enviar=", "data-revisar="):
            i = self.ENVIOS.index(boton)
            assert "(puede" in self.ENVIOS[max(0, i - 400) : i], boton

    def test_y_lo_dice(self):
        assert "<b>Este proceso se quitó de la lista:</b>" in self.ENVIOS
        assert "desde él no se lanza el robot" in self.ENVIOS
        assert "notaQuitado +" in self.ENVIOS

    def test_a_quien_solo_consulta_no_le_sale_la_nota(self):
        """No tenía botones antes: la nota de que faltan le sobra."""
        assert "var notaQuitado = quitado && V2.puedeEditar()" in self.ENVIOS


class TestElAvisoDelProcesoQuitado:
    """Lo ve quien lo tenía abierto y recarga: quién lo quitó, cuándo y por qué."""

    QUITADO = dict(
        quitado_en="2026-11-17T22:37:00+00:00",
        quitado_por="COORDINADOR DE PRUEBA",
        quitado_motivo="Se subió repetido",
    )

    def _aviso(self, **mas) -> str:
        return _correr(f"avisoQuitadoHtml({json.dumps(_proceso(**mas))})")

    def test_dice_quien_cuando_y_por_que(self):
        html = self._aviso(**self.QUITADO)
        assert "<b>Este proceso se quitó de la lista.</b>" in html
        assert (
            "Lo quitó COORDINADOR DE PRUEBA (FECHA(2026-11-17T22:37:00+00:00)). "
            "Motivo: Se subió repetido.</div>" in html
        )

    def test_sin_motivo_no_deja_el_rotulo_suelto(self):
        html = self._aviso(**{**self.QUITADO, "quitado_motivo": None})
        assert "Motivo" not in html
        assert html.endswith("(FECHA(2026-11-17T22:37:00+00:00)).</div>")

    def test_no_sale_con_dos_puntos_seguidos(self):
        """La hora termina en «p. m.» y el motivo puede traer su punto: el aviso
        salía «10:37 p. m.. Motivo: …» (visto en el navegador el 17-11)."""
        html = self._aviso(**{**self.QUITADO, "quitado_motivo": "Se subió repetido. "})
        assert ".." not in html
        assert "Motivo: Se subió repetido.</div>" in html

    def test_el_que_sigue_en_la_lista_no_lo_trae(self):
        assert self._aviso() == ""
        assert "avisoQuitadoHtml(d)" in _funcion("pintarResultado")

    def test_el_motivo_va_escapado(self):
        html = self._aviso(**{**self.QUITADO, "quitado_motivo": "<b>x</b>"})
        assert "<b>x</b>" not in html and "&lt;b&gt;x&lt;/b&gt;" in html

    def test_al_quitado_ya_no_se_le_dice_que_lo_quiten(self):
        d = _proceso(mismo_libro_que=REPETIDO, **self.QUITADO)
        for puede in ("true", "false"):
            html = _correr(f"avisoMismoLibroHtml({json.dumps(d)}, {puede})")
            assert "Este mismo libro ya se había subido" in html
            assert "quítelo" not in html and "avísele a coordinación" not in html
