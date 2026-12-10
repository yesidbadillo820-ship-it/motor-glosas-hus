"""Pruebas del bot que carga las respuestas en SIIFA.

Lo que se cuida acá es lo más delicado de todo el flujo: que cada respuesta
entre por la puerta que le corresponde. Una DEVOLUCIÓN se responde en otro
endpoint y con otra lista de códigos que una glosa; el identificador, en
cambio, es el mismo (idSeguimientoFactura). Meter una devolución por la
puerta de las glosas es lo que hacía que SIIFA rechazara el código RE9701
diciendo que «no pertenece al grupo RESPUESTA».
"""

from __future__ import annotations

import csv
import logging
import os
import subprocess
import sys
from pathlib import Path

import pytest
from openpyxl import Workbook

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

import responder_glosas_siifa as bot  # noqa: E402
from siifa_client import SiifaClient  # noqa: E402

COLS = [
    "ID_SEGUIMIENTO_FACTURA_GLOSA",
    "ID_SEGUIMIENTO_FACTURA_DEVOLUCION",
    "NUMERO_FACTURA",
    "TIPO",
    "CODIGO_RESPUESTA",
    "FECHA_RESPUESTA",
    "OBSERVACION_RESPUESTA",
]


class ClienteFalso:
    """Anota por dónde y con qué id se mandó cada respuesta."""

    def __init__(self):
        self.glosas: list[tuple] = []
        self.devoluciones: list[tuple] = []
        self.reiteraciones: list[tuple] = []

    def responder_glosa(self, ident, codigo, observacion=None, fecha=None):
        self.glosas.append((ident, codigo, observacion, fecha))
        return {}

    def responder_devolucion(self, ident, codigo, observacion=None, fecha=None):
        self.devoluciones.append((ident, codigo, observacion, fecha))
        return {}

    def responder_reiteracion_glosa(self, ident, codigo, observacion=None, fecha=None):
        self.reiteraciones.append((ident, codigo, observacion, fecha))
        return {}


def _excel(tmp_path: Path, filas: list[dict], cols=COLS) -> Path:
    wb = Workbook()
    ws = wb.active
    ws.title = "RESPUESTAS"
    ws.append(cols)
    for f in filas:
        ws.append([f.get(c) for c in cols])
    ruta = tmp_path / "respuestas.xlsx"
    wb.save(ruta)
    return ruta


def _fila(ident, tipo="GLOSA", id_dev=None, codigo="RE9901"):
    return {
        "ID_SEGUIMIENTO_FACTURA_GLOSA": ident,
        "ID_SEGUIMIENTO_FACTURA_DEVOLUCION": id_dev,
        "NUMERO_FACTURA": "HUS454747",
        "TIPO": tipo,
        "CODIGO_RESPUESTA": codigo,
        "FECHA_RESPUESTA": "2026-05-11",
        "OBSERVACION_RESPUESTA": "ESE HUS NO ACEPTA.",
    }


def _procesar(tmp_path: Path, excel: Path, cliente, accion="respuesta") -> list[dict]:
    filas = bot.leer_excel(excel, None)
    reporte = tmp_path / "reporte.csv"
    with open(reporte, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "id_seguimiento_factura_glosa",
                "numero_factura",
                "estado",
                "detalle",
                "fecha_hora",
            ],
        )
        writer.writeheader()
        bot.procesar(cliente, filas, accion, set(), writer)
    with open(reporte, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_una_glosa_va_por_la_puerta_de_las_glosas(tmp_path):
    cliente = ClienteFalso()
    excel = _excel(tmp_path, [_fila(15110544)])

    _procesar(tmp_path, excel, cliente)

    assert cliente.glosas == [(15110544, "RE9901", "ESE HUS NO ACEPTA.", "2026-05-11T12:00:00Z")]
    assert cliente.devoluciones == []


def test_una_devolucion_va_por_su_puerta(tmp_path):
    """Si el archivo trae un id de devolución explícito, ese manda."""
    cliente = ClienteFalso()
    excel = _excel(tmp_path, [_fila(15110544, tipo="DEVOLUCION", id_dev=7788, codigo="RE9701")])

    _procesar(tmp_path, excel, cliente)

    assert cliente.devoluciones == [(7788, "RE9701", "ESE HUS NO ACEPTA.", "2026-05-11T12:00:00Z")]
    assert cliente.glosas == [], "una devolución nunca puede irse por la puerta de las glosas"


def test_una_devolucion_usa_el_id_del_seguimiento(tmp_path):
    """No hay dos ids: hay uno solo.

    El volcado crudo de la API (factura HUS494196, 05-08-2026) mostró que un
    seguimiento de tipo DEVOLUCION trae idSeguimientoFactura y nada más. Lo
    que cambia entre glosa y devolución es la puerta y la lista de códigos,
    no el identificador. Por eso los archivos ya generados sirven tal cual.
    """
    cliente = ClienteFalso()
    excel = _excel(tmp_path, [_fila(17888681, tipo="DEVOLUCION", id_dev=None, codigo="RE9701")])

    _procesar(tmp_path, excel, cliente)

    assert cliente.devoluciones == [
        (17888681, "RE9701", "ESE HUS NO ACEPTA.", "2026-05-11T12:00:00Z")
    ]
    assert cliente.glosas == [], "una devolución nunca puede irse por la puerta de las glosas"


def test_sin_columna_tipo_todo_sigue_yendo_como_glosa(tmp_path):
    """Compatibilidad: los archivos viejos no traen la columna TIPO."""
    cliente = ClienteFalso()
    cols = [c for c in COLS if c not in ("TIPO", "ID_SEGUIMIENTO_FACTURA_DEVOLUCION")]
    excel = _excel(tmp_path, [_fila(15110544)], cols=cols)

    _procesar(tmp_path, excel, cliente)

    assert len(cliente.glosas) == 1
    assert cliente.devoluciones == []


def test_la_subsanacion_sigue_yendo_por_su_endpoint(tmp_path):
    cliente = ClienteFalso()
    excel = _excel(tmp_path, [_fila(15110544)])

    _procesar(tmp_path, excel, cliente, accion="reiteracion-respuesta")

    assert len(cliente.reiteraciones) == 1
    assert cliente.glosas == []
    assert cliente.devoluciones == []


def test_el_reporte_deja_la_devolucion_identificada(tmp_path):
    """Para poder reintentar hay que saber de qué fila se trata."""
    cliente = ClienteFalso()
    excel = _excel(tmp_path, [_fila(15110544, tipo="DEVOLUCION", id_dev=7788, codigo="RE9701")])

    reporte = _procesar(tmp_path, excel, cliente)

    assert reporte[0]["estado"] == "OK"
    assert reporte[0]["id_seguimiento_factura_glosa"] == "15110544"
    assert reporte[0]["numero_factura"] == "HUS454747"


def test_una_devolucion_nunca_entra_por_la_subsanacion(tmp_path):
    """La subsanación sólo existe para glosas: una devolución ahí se iría por
    la puerta equivocada, con el id equivocado, y el reporte diría OK.

    Ese OK falso es lo peor del caso: --saltar-csv y la verificación darían
    por buena una escritura puesta sobre otro registro de la plataforma.
    """
    cliente = ClienteFalso()
    excel = _excel(tmp_path, [_fila(15110544, tipo="DEVOLUCION", id_dev=7788, codigo="RE9701")])

    reporte = _procesar(tmp_path, excel, cliente, accion="reiteracion-respuesta")

    assert cliente.reiteraciones == [], "una devolución no puede irse por la subsanación de glosas"
    assert cliente.glosas == []
    assert cliente.devoluciones == []
    assert reporte[0]["estado"] == "ERROR"
    assert "DEVOLUCIÓN" in reporte[0]["detalle"]


def test_el_cliente_falso_calza_con_el_cliente_real():
    """Si alguien renombra o reordena un método del cliente, esto lo detecta.

    Sin esta prueba, renombrar responder_devolucion en siifa_client.py deja
    toda la suite en verde y revienta en la primera devolución del cargue
    —con las glosas ya subidas—, o peor: reordenar los parámetros mandaría la
    observación en el campo de la fecha sin que nadie se entere.
    """
    import inspect

    for metodo in ("responder_glosa", "responder_devolucion", "responder_reiteracion_glosa"):
        real = getattr(SiifaClient, metodo, None)
        assert real is not None, f"el cliente real ya no tiene {metodo}()"
        falso = getattr(ClienteFalso, metodo)
        params_reales = list(inspect.signature(real).parameters)[1:]  # sin self
        params_falsos = list(inspect.signature(falso).parameters)[1:]
        assert len(params_reales) == len(params_falsos), (
            f"{metodo}(): el real recibe {params_reales} y el falso {params_falsos}"
        )


def test_el_texto_llega_a_siifa_sin_la_marca_del_salto_de_linea(tmp_path):
    """Excel guarda el salto de línea como «_x000D_» y openpyxl lo entrega escrito.

    Pasó con las respuestas del HUS sacadas de Dinámica el 28-10: 89 de 150
    lo traían, y SIIFA no deja corregir una respuesta enviada.
    """
    fila = _fila(15110544)
    fila["OBSERVACION_RESPUESTA"] = (
        "ESE HUS NO ACEPTA._x000D_\nSE SOLICITA_x000d_  EL LEVANTAMIENTO.\r\n"
    )
    cliente = ClienteFalso()

    _procesar(tmp_path, _excel(tmp_path, [fila]), cliente)

    assert cliente.glosas[0][2] == "ESE HUS NO ACEPTA. SE SOLICITA EL LEVANTAMIENTO."


def test_limpiar_observacion_no_toca_un_texto_limpio():
    assert bot.limpiar_observacion("ESE HUS NO ACEPTA.") == "ESE HUS NO ACEPTA."
    assert bot.limpiar_observacion(None) == ""


# ── La fecha de respuesta (17-11-2026) ─────────────────────────────────────
# Ese día, SIIFA rechazó «La fecha de respuesta no puede ser superior a la
# fecha actual» a la hora UTC del momento y a «hoy a las 12:00 UTC», a las
# 10:49 de la mañana de Colombia. Hasta el 03-11 las dos pasaban.


def test_una_fecha_pasada_sigue_yendo_a_las_doce_utc():
    """Así entraron las fechas de Dinámica del HUS el 28-10: no se cambia."""
    from datetime import date

    from siifa_client import fecha_respuesta_iso

    assert fecha_respuesta_iso(date(2026, 5, 11), hoy=date(2026, 11, 17)) == "2026-05-11T12:00:00Z"


def test_la_fecha_de_hoy_va_a_la_medianoche_de_colombia():
    """05:00 UTC es la medianoche de Colombia: ya pasó y sigue siendo el mismo
    día, lea SIIFA la hora como UTC o como hora de Colombia."""
    from datetime import date

    from siifa_client import fecha_respuesta_iso

    assert fecha_respuesta_iso(date(2026, 11, 17), hoy=date(2026, 11, 17)) == "2026-11-17T05:00:00Z"


def test_una_fecha_futura_no_se_disfraza_de_hoy():
    """SIIFA debe rechazarla, y la revisión previa la aparta antes."""
    from datetime import date

    from siifa_client import fecha_respuesta_iso

    assert fecha_respuesta_iso(date(2026, 11, 20), hoy=date(2026, 11, 17)) == "2026-11-20T12:00:00Z"


def test_sin_fecha_en_el_archivo_va_la_de_hoy_en_colombia():
    """Antes iba la hora UTC del momento, que a partir de las 7 de la noche ya
    es el día siguiente, y que el 17-11 SIIFA empezó a ver «en el futuro»."""
    from datetime import datetime

    import siifa_client

    hoy = datetime.now(siifa_client.COLOMBIA).date()
    assert siifa_client._ahora_iso() == f"{hoy:%Y-%m-%d}T05:00:00Z"


def test_el_bot_manda_la_fecha_de_hoy_del_excel_a_la_medianoche_de_colombia(tmp_path):
    from datetime import datetime

    import siifa_client

    hoy = datetime.now(siifa_client.COLOMBIA).date()
    assert bot._fecha_iso(hoy.isoformat()) == f"{hoy:%Y-%m-%d}T05:00:00Z"
    assert bot._fecha_iso(datetime(2026, 5, 11, 0, 0)) == "2026-05-11T12:00:00Z"


# ── La reanudación del cargue (07-12-2026) ──────────────────────────────────
# Un cargue largo se corta: se cierra la ventana, se cae la red, se va la luz.
# Al relanzarlo, lo que ya está en SIIFA no se puede mandar otra vez, y el
# reporte de lo cargado no se puede perder. Dos veces pasó lo contrario:
#
# - Socorro, 18 y 19-08-2026, 48.766 respuestas: «una corrida interrumpida pisó
#   el reporte del cargue grande y el informe solo veía 1.271 filas».
# - Socorro, 18-09-2026: en el reintento, la glosa del piloto salió con «ya
#   tiene un registro previo». Es lo que hace el bot cuando el reporte trae la
#   del piloto como YA_OK_PREVIO, porque solo saltaba los OK. Así quedó en el
#   reporte real del cargue del ISABU del 07-12-2026, que se usa abajo.
#
# Estas pruebas corren el bot entero (`main`), como lo lanza el auditor, contra
# un SIIFA de mentira que rechaza lo que le mandan dos veces.

NIT_HUS = "900006037"

# Lo que SIIFA contesta cuando el seguimiento ya tiene respuesta, tal como
# quedó en la pantalla del auditor el 07-12-2026 (cargue del ISABU): el de la
# glosa 26718769 y el de las devoluciones 16093708, 17769641 y 14028195.
YA_TIENE_GLOSA = (
    "Errores de validación — [{'field': 'IdSeguimientoFacturaGlosa', 'error': 'El seguimiento "
    "de factura con glosa especificado ya tiene un registro previo de respuesta y no se puede "
    "modificar.'}]"
)
YA_TIENE_DEVOLUCION = (
    "Se produjeron uno o más errores de validación. — {'IdSeguimientoFacturaDevolucion': "
    "['El seguimiento de factura con devolución especificado ya tiene un registro previo de "
    "respuesta y no se puede modificar.']}"
)


class SiifaDeMentira:
    """Hace de SIIFA durante una corrida completa del bot.

    Recuerda lo que ya le respondieron y rechaza lo que le mandan dos veces,
    como la plataforma: «ya tiene un registro previo».
    """

    def __init__(self):
        self.recibidas: list[int] = []  # todo lo que le mandaron, entrara o no
        self.respondidas: set[int] = set()
        self.subsanadas: set[int] = set()
        self.sin_red: set[int] = set()  # ids en los que la conexión se cae
        self.antes_de_recibir = None  # para mirar el disco a mitad del cargue
        # Para cuando después se le pregunta qué quedó (la verificación):
        self.guardado: dict[int, dict] = {}  # la respuesta que tiene cada seguimiento
        self.factura_de: dict[int, str] = {}  # de qué factura es cada seguimiento
        self.consultadas: list[str] = []  # las facturas por las que le preguntaron

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return None

    def login(self, usuario, password):
        return "token-de-prueba"

    def nit_entidad(self):
        return NIT_HUS

    def _recibir(
        self, ident, ya_tiene: set[int], rechazo: str = YA_TIENE_GLOSA, respuesta=None
    ) -> dict:
        if self.antes_de_recibir:
            self.antes_de_recibir(ident)
        self.recibidas.append(ident)
        if ident in self.sin_red:
            raise bot.SiifaApiError(0, "No hubo respuesta de SIIFA tras 3 intentos.")
        if ident in ya_tiene:
            raise bot.SiifaApiError(400, rechazo)
        ya_tiene.add(ident)
        if respuesta:
            self.guardado[ident] = respuesta
        return {}

    def responder_glosa(self, ident, codigo, observacion=None, fecha=None):
        lo_que_llega = {"codigo": codigo, "texto": observacion, "fecha": fecha}
        return self._recibir(ident, self.respondidas, respuesta=lo_que_llega)

    def responder_devolucion(self, ident, codigo, observacion=None, fecha=None):
        lo_que_llega = {"codigo": codigo, "texto": observacion, "fecha": fecha}
        return self._recibir(ident, self.respondidas, YA_TIENE_DEVOLUCION, lo_que_llega)

    def responder_reiteracion_glosa(self, ident, codigo, observacion=None, fecha=None):
        return self._recibir(ident, self.subsanadas)

    def listar_seguimientos(
        self,
        tipo_seguimiento=None,
        tiene_respuesta=None,
        numero_factura=None,
        fecha_creacion_inicio=None,
        fecha_creacion_final=None,
        registros_por_pagina=None,
    ):
        """Lo que SIIFA tiene de una factura, con los nombres que trae la API."""
        self.consultadas.append(numero_factura)
        for ident, factura in self.factura_de.items():
            if factura != numero_factura:
                continue
            tiene = self.guardado.get(ident, {})
            yield {
                "idSeguimientoFactura": ident,
                "tipoSeguimiento": "GLOSA",
                "factura": {"numeroFactura": factura},
                "idSeguimientoTipoCodigoRespuesta": tiene.get("codigo"),
                "observacionRespuesta": tiene.get("texto"),
                "fechaRespuesta": tiene.get("fecha"),
            }


def _leer(reporte: Path) -> list[dict]:
    with open(reporte, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _estados(filas: list[dict]) -> list[tuple[str, str]]:
    return [(f["id_seguimiento_factura_glosa"], f["estado"]) for f in filas]


def _correr(monkeypatch, siifa, excel: Path, reporte: Path, *mas) -> list[dict]:
    """Una corrida del bot, tal como la lanza el auditor."""
    monkeypatch.setattr(bot, "SiifaClient", lambda: siifa)
    monkeypatch.setenv("SIIFA_USER_HUS", "usuario-de-prueba")
    monkeypatch.setenv("SIIFA_PASSWORD_HUS", "clave-de-prueba")
    orden = ["responder_glosas_siifa.py", "--ips", "HUS", "--excel", str(excel)]
    orden += ["--reporte", str(reporte), *(str(m) for m in mas)]
    monkeypatch.setattr(sys, "argv", orden)
    bot.main()
    return _leer(reporte)


def _guardados(carpeta: Path, nombre: str = "reporte") -> list[Path]:
    return sorted(carpeta.glob(f"{nombre}_anterior_*.csv"))


def test_el_siifa_de_mentira_calza_con_el_cliente_real():
    """Lo mismo que cuida la prueba del ClienteFalso, para la corrida completa."""
    import inspect

    for metodo in (
        "login",
        "nit_entidad",
        "responder_glosa",
        "responder_devolucion",
        "responder_reiteracion_glosa",
        "listar_seguimientos",
    ):
        real = getattr(SiifaClient, metodo, None)
        assert real is not None, f"el cliente real ya no tiene {metodo}()"
        de_mentira = getattr(SiifaDeMentira, metodo)
        assert len(inspect.signature(real).parameters) == len(
            inspect.signature(de_mentira).parameters
        ), f"{metodo}() ya no recibe lo mismo en el cliente real"


# Los tres primeros renglones son los del reporte real del cargue de glosas del
# ISABU del 07-12-2026 (1.532 renglones, 0 errores). El cuarto, con error, es
# inventado para la prueba, con un número que no existe: ese cargue no tuvo
# ninguno.
REPORTE_ISABU = (
    "id_seguimiento_factura_glosa,numero_factura,estado,detalle,fecha_hora\r\n"
    "25891143,ISFE7127226,YA_OK_PREVIO,saltada por --saltar-csv,2026-12-07T10:09:08\r\n"
    "32914366,ISFE7186289,OK,,2026-12-07T10:09:08\r\n"
    "32914362,ISFE7186289,OK,,2026-12-07T10:09:08\r\n"
    "99000001,FACTURA0001,ERROR,HTTP 0: No hubo respuesta de SIIFA,2026-12-07T10:12:53\r\n"
)
CARGADAS_ISABU = {25891143, 32914366, 32914362}


def test_lo_que_una_corrida_salto_la_siguiente_tambien_lo_salta(tmp_path):
    """La glosa del piloto quedó como YA_OK_PREVIO: esa corrida la saltó porque ya
    estaba cargada. Si el cargue se relanza con ese reporte, sigue cargada."""
    reporte = tmp_path / "glosas_cargue.csv"
    reporte.write_text(REPORTE_ISABU, encoding="utf-8", newline="")

    assert bot.ids_ya_procesados([str(reporte)]) == CARGADAS_ISABU


def test_los_cuatro_que_leen_el_reporte_cuentan_lo_mismo_como_cargado(tmp_path):
    """El bot, el verificador, el informe y el corrector leen el mismo reporte.

    Con el reporte real del ISABU, el informe y el corrector contaban 1.532
    cargadas, y el bot y el verificador, 1.531: no contaban la del piloto. El bot
    la habría mandado otra vez y el verificador la dejaba sin comprobar.
    """
    import siifa_corregir_rechazadas as corrector
    import siifa_informe_del_cargue as informe
    import siifa_verificar_cargue as verificador

    reporte = tmp_path / "glosas_cargue.csv"
    reporte.write_text(REPORTE_ISABU, encoding="utf-8", newline="")

    assert bot.ids_ya_procesados([str(reporte)]) == CARGADAS_ISABU
    assert verificador.ids_del_reporte(reporte) == CARGADAS_ISABU
    assert corrector.ids_subidos([str(reporte)]) == CARGADAS_ISABU
    del_informe = informe.leer_reportes([reporte])
    assert {i for i, r in del_informe.items() if r["ok"]} == CARGADAS_ISABU


def test_el_reintento_no_vuelve_a_mandar_la_glosa_del_piloto(tmp_path, monkeypatch):
    """El flujo del doble clic (CARGAR_SIIFA.cmd): piloto, cargue y reintento.

    Cada paso recibe en --saltar-csv solo el reporte del paso anterior.
    """
    siifa = SiifaDeMentira()
    excel = _excel(tmp_path, [_fila(101), _fila(102), _fila(103)])

    _correr(monkeypatch, siifa, excel, tmp_path / "piloto.csv", "--piloto", 1)
    siifa.sin_red = {103}
    cargue = _correr(
        monkeypatch, siifa, excel, tmp_path / "cargue.csv", "--saltar-csv", tmp_path / "piloto.csv"
    )
    siifa.sin_red = set()
    reintento = _correr(
        monkeypatch,
        siifa,
        excel,
        tmp_path / "cargue_2.csv",
        "--saltar-csv",
        tmp_path / "cargue.csv",
    )

    assert _estados(cargue) == [("101", "YA_OK_PREVIO"), ("102", "OK"), ("103", "ERROR")]
    assert siifa.recibidas == [101, 102, 103, 103], "solo se repite la que había fallado"
    assert _estados(reintento) == [("101", "YA_OK_PREVIO"), ("102", "YA_OK_PREVIO"), ("103", "OK")]


def test_cada_renglon_esta_en_el_disco_antes_de_mandar_la_respuesta_siguiente(
    tmp_path, monkeypatch
):
    """El reporte es lo que la corrida siguiente salta. Si se queda en la memoria
    del programa, lo último que subió se pierde con solo cerrar la ventana."""
    siifa = SiifaDeMentira()
    excel = _excel(tmp_path, [_fila(101), _fila(102), _fila(103)])
    reporte = tmp_path / "reporte.csv"
    en_disco: dict[int, list] = {}
    siifa.antes_de_recibir = lambda ident: en_disco.update({ident: _estados(_leer(reporte))})

    _correr(monkeypatch, siifa, excel, reporte)

    assert en_disco == {
        101: [],
        102: [("101", "OK")],
        103: [("101", "OK"), ("102", "OK")],
    }


_SE_CIERRA_LA_VENTANA = """
import os
import sys

tools, excel, reporte = sys.argv[1:4]
sys.path.insert(0, tools)
import responder_glosas_siifa as bot


class Siifa:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return None

    def login(self, usuario, password):
        return "token"

    def nit_entidad(self):
        return "900006037"

    def responder_glosa(self, ident, codigo, observacion=None, fecha=None):
        if ident == 103:
            os._exit(9)  # el programa muere ahí mismo, sin cerrar ni guardar nada
        return {}


bot.SiifaClient = Siifa
sys.argv = ["responder_glosas_siifa.py", "--ips", "HUS", "--excel", excel, "--reporte", reporte]
bot.main()
"""


def test_si_el_programa_muere_a_la_mitad_el_reporte_tiene_lo_que_ya_subio(tmp_path):
    """La prueba de verdad: se mata el programa a la mitad, en otro proceso, sin
    dejarlo cerrar el archivo. Así queda cuando se cierra la ventana."""
    excel = _excel(tmp_path, [_fila(101), _fila(102), _fila(103), _fila(104)])
    reporte = tmp_path / "reporte.csv"
    entorno = dict(os.environ, SIIFA_USER_HUS="usuario-de-prueba", SIIFA_PASSWORD_HUS="clave")
    # En Windows, la pantalla del otro proceso no siempre puede escribir «—» o
    # una tilde: sin esto moriría antes de tiempo, por algo que no es la prueba.
    entorno["PYTHONIOENCODING"] = "utf-8"

    fin = subprocess.run(
        [sys.executable, "-c", _SE_CIERRA_LA_VENTANA, str(TOOLS), str(excel), str(reporte)],
        env=entorno,
        capture_output=True,
        timeout=120,
    )

    assert fin.returncode == 9, fin.stderr.decode("utf-8", "replace")[-2000:]
    assert _estados(_leer(reporte)) == [("101", "OK"), ("102", "OK")]


def test_relanzar_el_mismo_comando_no_borra_el_reporte_y_sigue_donde_quedo(
    tmp_path, monkeypatch, caplog
):
    """El cargue se corta y se lanza otra vez el mismo comando.

    El reporte de la primera corrida no se pisa, y lo que ya subió no se manda
    otra vez. En Socorro, el 18 y 19-08-2026, una corrida interrumpida pisó el
    reporte del cargue grande.
    """
    siifa = SiifaDeMentira()
    excel = _excel(tmp_path, [_fila(101), _fila(102), _fila(103), _fila(104)])
    reporte = tmp_path / "reporte.csv"

    def se_corta_en_la_tercera(ident):
        if ident == 103:
            raise KeyboardInterrupt

    siifa.antes_de_recibir = se_corta_en_la_tercera
    with pytest.raises(KeyboardInterrupt):
        _correr(monkeypatch, siifa, excel, reporte)
    siifa.antes_de_recibir = None

    with caplog.at_level(logging.WARNING):
        filas = _correr(monkeypatch, siifa, excel, reporte)

    assert siifa.recibidas == [101, 102, 103, 104], "ninguna se manda dos veces"
    assert _estados(filas) == [
        ("101", "YA_OK_PREVIO"),
        ("102", "YA_OK_PREVIO"),
        ("103", "OK"),
        ("104", "OK"),
    ]
    (guardado,) = _guardados(tmp_path)
    assert _estados(_leer(guardado)) == [("101", "OK"), ("102", "OK")]
    assert guardado.name in caplog.text, "dice dónde quedó el reporte anterior"


def test_tres_corridas_con_el_mismo_reporte_no_pierden_ninguno(tmp_path, monkeypatch):
    """Dos copias guardadas en el mismo segundo no se pisan entre ellas."""
    siifa = SiifaDeMentira()
    excel = _excel(tmp_path, [_fila(101), _fila(102), _fila(103)])
    reporte = tmp_path / "reporte.csv"

    siifa.sin_red = {102, 103}
    _correr(monkeypatch, siifa, excel, reporte)
    siifa.sin_red = {103}
    _correr(monkeypatch, siifa, excel, reporte)
    siifa.sin_red = set()
    filas = _correr(monkeypatch, siifa, excel, reporte)

    assert siifa.recibidas == [101, 102, 103, 102, 103, 103]
    assert _estados(filas) == [("101", "YA_OK_PREVIO"), ("102", "YA_OK_PREVIO"), ("103", "OK")]
    assert sorted(_estados(_leer(g))[1] for g in _guardados(tmp_path)) == [
        ("102", "ERROR"),
        ("102", "OK"),
    ]


def test_en_la_subsanacion_el_reporte_anterior_se_guarda_pero_no_se_salta_solo(
    tmp_path, monkeypatch, caplog
):
    """La subsanación responde LAS MISMAS glosas que ya tienen respuesta.

    Si el reporte de las respuestas se llamaba igual y el bot lo saltara solo,
    la subsanación quedaría sin mandar y anotada como cargada, con el plazo de
    7 días hábiles corriendo.
    """
    siifa = SiifaDeMentira()
    excel = _excel(tmp_path, [_fila(101), _fila(102)])
    reporte = tmp_path / "reporte.csv"
    _correr(monkeypatch, siifa, excel, reporte)

    with caplog.at_level(logging.WARNING):
        filas = _correr(monkeypatch, siifa, excel, reporte, "--accion", "reiteracion-respuesta")

    assert siifa.subsanadas == {101, 102}
    assert _estados(filas) == [("101", "OK"), ("102", "OK")]
    (guardado,) = _guardados(tmp_path)
    assert _estados(_leer(guardado)) == [("101", "OK"), ("102", "OK")]
    assert "--saltar-csv" in caplog.text, "dice cómo saltarlas si era la misma subsanación"


def test_un_reporte_de_otro_cargue_se_guarda_y_no_se_salta_nada(tmp_path, monkeypatch, caplog):
    """El doble clic usa siempre los mismos nombres: el reporte del lote pasado
    está ahí cuando llega el lote nuevo. Se guarda, y no hay nada que avisar."""
    siifa = SiifaDeMentira()
    reporte = tmp_path / "reporte.csv"
    viejo = tmp_path / "lote_viejo"
    viejo.mkdir()
    _correr(monkeypatch, siifa, _excel(viejo, [_fila(201), _fila(202)]), reporte)

    with caplog.at_level(logging.WARNING):
        filas = _correr(monkeypatch, siifa, _excel(tmp_path, [_fila(101), _fila(102)]), reporte)

    assert siifa.recibidas == [201, 202, 101, 102]
    assert _estados(filas) == [("101", "OK"), ("102", "OK")]
    (guardado,) = _guardados(tmp_path)
    assert _estados(_leer(guardado)) == [("201", "OK"), ("202", "OK")]
    assert "OJO" not in caplog.text


def test_si_el_archivo_cambio_de_orden_no_se_adivina_y_se_dice_como_saltar(
    tmp_path, monkeypatch, caplog
):
    """Mismo nombre de reporte, pero las filas ya no son las mismas ni van en el
    mismo orden: no se puede asegurar que sea el mismo cargue. No se salta
    solo; se avisa cuántas se repiten y con qué --saltar-csv evitarlo."""
    siifa = SiifaDeMentira()
    reporte = tmp_path / "reporte.csv"
    antes = tmp_path / "antes"
    antes.mkdir()
    _correr(monkeypatch, siifa, _excel(antes, [_fila(101), _fila(102)]), reporte)

    with caplog.at_level(logging.WARNING):
        filas = _correr(
            monkeypatch, siifa, _excel(tmp_path, [_fila(103), _fila(101), _fila(102)]), reporte
        )

    assert _estados(filas) == [
        ("103", "OK"),
        ("101", "YA_TENIA_RESPUESTA"),
        ("102", "YA_TENIA_RESPUESTA"),
    ]
    assert "registro previo" in filas[1]["detalle"], "SIIFA la rechaza: no se cargó dos veces"
    (guardado,) = _guardados(tmp_path)
    assert "OJO" in caplog.text and f'--saltar-csv "{guardado}"' in caplog.text


def test_el_piloto_repetido_despues_del_cargue_tampoco_se_manda_otra_vez(tmp_path, monkeypatch):
    """El reporte que había trae MÁS filas que las de hoy, y empieza igual: es
    este mismo archivo."""
    siifa = SiifaDeMentira()
    excel = _excel(tmp_path, [_fila(101), _fila(102), _fila(103)])
    reporte = tmp_path / "reporte.csv"
    _correr(monkeypatch, siifa, excel, reporte)

    filas = _correr(monkeypatch, siifa, excel, reporte, "--piloto", 1)

    assert siifa.recibidas == [101, 102, 103]
    assert _estados(filas) == [("101", "YA_OK_PREVIO")]


def test_relanzar_despues_de_puros_errores_lo_manda_todo_y_guarda_el_reporte(tmp_path, monkeypatch):
    """Si en la corrida anterior no entró ninguna, no hay nada que saltar. El
    reporte con los errores se guarda igual: dice por qué falló cada una."""
    siifa = SiifaDeMentira()
    excel = _excel(tmp_path, [_fila(101), _fila(102)])
    reporte = tmp_path / "reporte.csv"
    siifa.sin_red = {101, 102}
    _correr(monkeypatch, siifa, excel, reporte)
    siifa.sin_red = set()

    filas = _correr(monkeypatch, siifa, excel, reporte)

    assert _estados(filas) == [("101", "OK"), ("102", "OK")]
    (guardado,) = _guardados(tmp_path)
    assert _estados(_leer(guardado)) == [("101", "ERROR"), ("102", "ERROR")]


def test_un_saltar_csv_que_no_existe_se_dice_antes_de_mandar_nada(tmp_path, monkeypatch):
    siifa = SiifaDeMentira()
    excel = _excel(tmp_path, [_fila(101)])

    with pytest.raises(SystemExit) as fin:
        _correr(
            monkeypatch, siifa, excel, tmp_path / "reporte.csv", "--saltar-csv", tmp_path / "no.csv"
        )

    assert siifa.recibidas == []
    assert "no.csv" in str(fin.value)


def test_la_subsanacion_cortada_se_retoma_con_saltar_csv_y_sin_alarma(
    tmp_path, monkeypatch, caplog
):
    """La forma de seguir una subsanación que se cortó: decirle qué saltar. El
    reporte que había se guarda igual, y no hay de qué avisar: ya se le pidió."""
    siifa = SiifaDeMentira()
    excel = _excel(tmp_path, [_fila(101), _fila(102), _fila(103)])
    reporte = tmp_path / "subsanacion.csv"
    siifa.sin_red = {103}
    _correr(monkeypatch, siifa, excel, reporte, "--accion", "reiteracion-respuesta")
    siifa.sin_red = set()

    with caplog.at_level(logging.WARNING):
        filas = _correr(
            monkeypatch,
            siifa,
            excel,
            reporte,
            "--accion",
            "reiteracion-respuesta",
            "--saltar-csv",
            reporte,
        )

    assert siifa.recibidas == [101, 102, 103, 103]
    assert _estados(filas) == [("101", "YA_OK_PREVIO"), ("102", "YA_OK_PREVIO"), ("103", "OK")]
    assert len(_guardados(tmp_path, "subsanacion")) == 1
    assert "OJO" not in caplog.text


def test_un_reporte_cortado_a_media_linea_tambien_sirve_para_seguir(tmp_path, monkeypatch):
    """Así dejaba el reporte el bot de antes cuando se cerraba la ventana:
    escribía por bloques, y el último renglón quedaba a medias. El número
    cortado no puede hacer creer que es otro cargue."""
    siifa = SiifaDeMentira()
    siifa.respondidas = {101, 102}
    excel = _excel(tmp_path, [_fila(101), _fila(102), _fila(103)])
    reporte = tmp_path / "reporte.csv"
    reporte.write_text(
        "id_seguimiento_factura_glosa,numero_factura,estado,detalle,fecha_hora\r\n"
        "101,HUS454747,OK,,2026-12-07T10:09:08\r\n"
        "10",
        encoding="utf-8",
        newline="",
    )

    filas = _correr(monkeypatch, siifa, excel, reporte)

    assert siifa.recibidas == [102, 103], "la 101 no se manda otra vez"
    assert _estados(filas) == [
        ("101", "YA_OK_PREVIO"),
        ("102", "YA_TENIA_RESPUESTA"),
        ("103", "OK"),
    ]
    assert "registro previo" in filas[1]["detalle"], "la del renglón cortado sí había entrado"
    assert len(_guardados(tmp_path)) == 1


def test_un_reporte_de_cero_bytes_se_vuelve_a_usar_sin_estorbar(tmp_path, monkeypatch):
    """El otro rastro del bot de antes: si la ventana se cerraba antes de juntar
    el primer bloque, el reporte quedaba en cero bytes. No hay nada que guardar
    ni que saltar, y no puede impedir que se lance el cargue otra vez."""
    siifa = SiifaDeMentira()
    excel = _excel(tmp_path, [_fila(101)])
    reporte = tmp_path / "reporte.csv"
    reporte.write_bytes(b"")

    filas = _correr(monkeypatch, siifa, excel, reporte)

    assert _estados(filas) == [("101", "OK")]
    assert _guardados(tmp_path) == []


def test_un_reporte_que_solo_tiene_el_encabezado_no_deja_copia(tmp_path, monkeypatch):
    """No hay nada que guardar: una copia sería un archivo más para confundirse."""
    siifa = SiifaDeMentira()
    excel = _excel(tmp_path, [_fila(101)])
    reporte = tmp_path / "reporte.csv"
    reporte.write_text(
        "id_seguimiento_factura_glosa,numero_factura,estado,detalle,fecha_hora\r\n",
        encoding="utf-8",
        newline="",
    )

    filas = _correr(monkeypatch, siifa, excel, reporte)

    assert _estados(filas) == [("101", "OK")]
    assert _guardados(tmp_path) == []


@pytest.mark.parametrize(
    "contenido",
    [
        b"PK\x03\x04\x14\x00\x06\x00\x08\x00\xff\xfe\x8f\x9d un Excel",
        "factura;valor\r\nHUS1;1000\r\n".encode(),
    ],
    ids=["un-excel", "otro-csv"],
)
def test_un_archivo_que_no_es_un_reporte_del_bot_no_se_pisa(tmp_path, monkeypatch, contenido):
    """Con la ruta de otro archivo en --reporte, el bot lo dejaba en blanco."""
    siifa = SiifaDeMentira()
    excel = _excel(tmp_path, [_fila(101)])
    otro = tmp_path / "otro_archivo.csv"
    otro.write_bytes(contenido)

    with pytest.raises(SystemExit) as fin:
        _correr(monkeypatch, siifa, excel, otro)

    assert otro.read_bytes() == contenido
    assert siifa.recibidas == [], "no se manda nada si no hay dónde anotarlo"
    assert "otro_archivo.csv" in str(fin.value)


def test_el_excel_de_cargue_no_se_pisa_si_se_escribe_en_reporte(tmp_path, monkeypatch):
    """El error de dedo más caro: --reporte con la ruta del mismo Excel."""
    siifa = SiifaDeMentira()
    excel = _excel(tmp_path, [_fila(101)])
    antes = excel.read_bytes()

    with pytest.raises(SystemExit):
        _correr(monkeypatch, siifa, excel, excel)

    assert excel.read_bytes() == antes
    assert siifa.recibidas == []


def test_si_el_reporte_anterior_no_se_deja_mover_no_se_manda_nada(tmp_path, monkeypatch):
    """En Windows, un reporte abierto en Excel no se deja mover ni escribir."""
    siifa = SiifaDeMentira()
    excel = _excel(tmp_path, [_fila(101), _fila(102)])
    reporte = tmp_path / "reporte.csv"
    _correr(monkeypatch, siifa, excel, reporte, "--piloto", 1)
    antes = reporte.read_bytes()

    def abierto_en_excel(self, destino):
        raise PermissionError(13, "El proceso no tiene acceso al archivo")

    monkeypatch.setattr(Path, "rename", abierto_en_excel)
    with pytest.raises(SystemExit) as fin:
        _correr(monkeypatch, siifa, excel, reporte)

    assert reporte.read_bytes() == antes
    assert siifa.recibidas == [101], "solo la del piloto: la segunda corrida no mandó nada"
    assert "Excel" in str(fin.value)


def test_un_saltar_csv_que_no_se_entiende_detiene_el_cargue(tmp_path, monkeypatch):
    """Guardado desde Excel, el reporte queda separado por punto y coma.

    El bot no encontraba la columna «estado», no saltaba nada y lo mandaba todo
    otra vez, sin decir por qué.
    """
    siifa = SiifaDeMentira()
    excel = _excel(tmp_path, [_fila(101), _fila(102)])
    de_excel = tmp_path / "cargue_guardado_en_excel.csv"
    de_excel.write_text(REPORTE_ISABU.replace(",", ";"), encoding="utf-8", newline="")

    with pytest.raises(SystemExit) as fin:
        _correr(monkeypatch, siifa, excel, tmp_path / "reporte.csv", "--saltar-csv", de_excel)

    assert siifa.recibidas == []
    assert "cargue_guardado_en_excel.csv" in str(fin.value)
    assert not (tmp_path / "reporte.csv").exists(), "tampoco se empieza un reporte"


def test_un_saltar_csv_vacio_avisa_que_no_hay_nada_que_saltar(tmp_path, caplog):
    """Un reporte de cero bytes es el de una corrida que murió antes de anotar."""
    vacio = tmp_path / "piloto.csv"
    vacio.write_bytes(b"")

    with caplog.at_level(logging.WARNING):
        assert bot.ids_ya_procesados([str(vacio)]) == set()

    assert "piloto.csv" in caplog.text and "vacío" in caplog.text


def test_lo_saltado_dice_en_el_reporte_que_ya_estaba_cargado(tmp_path, monkeypatch):
    """El detalle no puede decir «por --saltar-csv» de lo que el bot saltó solo."""
    siifa = SiifaDeMentira()
    excel = _excel(tmp_path, [_fila(101), _fila(102)])
    reporte = tmp_path / "reporte.csv"
    _correr(monkeypatch, siifa, excel, reporte, "--piloto", 1)

    filas = _correr(monkeypatch, siifa, excel, reporte)

    assert filas[0]["estado"] == "YA_OK_PREVIO"
    assert "ya estaba cargada" in filas[0]["detalle"]
    assert "saltar-csv" not in filas[0]["detalle"]


# ── Lo que SIIFA ya tenía respondido no es un error (07-12-2026) ────────────
# SIIFA no deja cambiar una respuesta. Si el seguimiento ya tiene una, rechaza
# la nueva con «ya tiene un registro previo de respuesta y no se puede
# modificar». El bot lo anotaba como ERROR, y como reintentar no sirve, volvía
# a salir como error cada vez.
#
# En el cargue del ISABU de ese día pasó cuatro veces en 54.000 respuestas: una
# glosa y tres devoluciones, las tres entre las 10:59 y las 11:03, cuando SIIFA
# se quedó sin conexiones a su base de datos. El 24-11 ninguna tenía respuesta.
# Lo más probable es que la respuesta haya entrado y SIIFA haya devuelto un
# error. Pero «ya tiene un registro previo» solo dice que hay UNA respuesta, no
# que sea la de este archivo: por eso no se anota como OK, y hay que verificar.


def _mensajes(caplog) -> str:
    return "\n".join(r.getMessage() for r in caplog.records)


def test_una_glosa_que_siifa_ya_tenia_respondida_no_queda_como_error(tmp_path, monkeypatch, caplog):
    siifa = SiifaDeMentira()
    siifa.respondidas = {102}
    excel = _excel(tmp_path, [_fila(101), _fila(102), _fila(103)])

    with caplog.at_level(logging.INFO):
        filas = _correr(monkeypatch, siifa, excel, tmp_path / "reporte.csv")

    assert _estados(filas) == [("101", "OK"), ("102", "YA_TENIA_RESPUESTA"), ("103", "OK")]
    assert YA_TIENE_GLOSA in filas[1]["detalle"], "queda lo que dijo SIIFA, tal cual"
    pantalla = _mensajes(caplog)
    assert "2 OK, 0 con error" in pantalla
    assert "Hubo errores" not in pantalla, "no hay nada que reintentar"


def test_una_devolucion_que_siifa_ya_tenia_respondida_tampoco(tmp_path, monkeypatch):
    siifa = SiifaDeMentira()
    siifa.respondidas = {202}
    excel = _excel(
        tmp_path,
        [
            _fila(201, tipo="DEVOLUCION", codigo="RE9601"),
            _fila(202, tipo="DEVOLUCION", codigo="RE9601"),
        ],
    )

    filas = _correr(monkeypatch, siifa, excel, tmp_path / "reporte.csv")

    assert _estados(filas) == [("201", "OK"), ("202", "YA_TENIA_RESPUESTA")]
    assert YA_TIENE_DEVOLUCION in filas[1]["detalle"]


def test_la_pantalla_dice_cuantas_ya_tenia_siifa_y_como_comprobarlas(tmp_path, monkeypatch, caplog):
    """No se anota como OK porque no se sabe si la respuesta que quedó es la de
    este archivo. El bot dice con qué comando se comprueba."""
    siifa = SiifaDeMentira()
    siifa.respondidas = {101, 103}
    excel = _excel(tmp_path, [_fila(101), _fila(102), _fila(103)])
    reporte = tmp_path / "reporte.csv"

    with caplog.at_level(logging.INFO):
        _correr(monkeypatch, siifa, excel, reporte)

    pantalla = _mensajes(caplog)
    assert "1 OK, 0 con error" in pantalla
    assert "2 que SIIFA ya tenía respondidas" in pantalla
    assert "siifa_verificar_cargue.py" in pantalla and "--solo-ya-tenian" in pantalla
    assert str(excel) in pantalla and str(reporte) in pantalla


def _comando_de_verificar(pantalla: str) -> list[str]:
    """El comando que el bot deja escrito, partido como lo parte la consola."""
    import re

    (linea,) = [r for r in pantalla.splitlines() if "siifa_verificar_cargue.py" in r and "py " in r]
    piezas = [a or b for a, b in re.findall(r'"([^"]*)"|(\S+)', linea.strip())]
    assert piezas[:2] == ["py", "tools\\siifa_verificar_cargue.py"]
    return piezas[2:]


def test_el_comando_que_deja_el_bot_comprueba_solo_las_que_siifa_ya_tenia(
    tmp_path, monkeypatch, caplog, capsys
):
    """Se corre el comando tal cual lo deja escrito el bot. Pregunta solo por
    las facturas de las que SIIFA rechazó, y la hoja dice de cada una si la
    respuesta que quedó es la de este archivo.

    La 102 es el caso común: la respuesta entró y SIIFA contestó tarde. La 103
    la respondió alguien más, con otro código y otro día.
    """
    import siifa_verificar_cargue as verificador
    from openpyxl import load_workbook

    siifa = SiifaDeMentira()
    siifa.factura_de = {101: "ISFE1", 102: "ISFE2", 103: "ISFE3"}
    siifa.respondidas = {102, 103}
    siifa.guardado = {
        102: {"codigo": "RE9901", "texto": "ESE HUS NO ACEPTA.", "fecha": "2026-05-11T12:00:00Z"},
        103: {"codigo": "RE9702", "texto": "SE ACEPTA LA GLOSA.", "fecha": "2026-12-01T12:00:00Z"},
    }
    filas = [dict(_fila(i), NUMERO_FACTURA=siifa.factura_de[i]) for i in (101, 102, 103)]
    excel = _excel(tmp_path, filas)
    reporte = tmp_path / "reporte.csv"

    with caplog.at_level(logging.INFO):
        _correr(monkeypatch, siifa, excel, reporte, "--hoja", "RESPUESTAS")
    orden = _comando_de_verificar(_mensajes(caplog))
    assert orden[orden.index("--hoja") + 1] == "RESPUESTAS", "la misma hoja que se cargó"

    monkeypatch.setattr(verificador, "SiifaClient", lambda: siifa)
    monkeypatch.setattr(sys, "argv", ["siifa_verificar_cargue.py", *orden])
    verificador.main()

    assert siifa.consultadas == ["ISFE2", "ISFE3"], "no vuelve a consultar todo el cargue"
    salida = Path(orden[orden.index("--salida") + 1])
    assert salida.parent == tmp_path and salida.name == "ya_tenian_respuesta_reporte.xlsx"
    hoja = load_workbook(salida).active
    titulos = [c.value for c in hoja[1]]
    quedo = {
        f[titulos.index("ID_SEGUIMIENTO_FACTURA_GLOSA")]: dict(zip(titulos, f))
        for f in hoja.iter_rows(min_row=2, values_only=True)
    }
    assert sorted(quedo) == [102, 103]
    assert quedo[102]["RESULTADO"] == verificador.REGISTRADA
    assert quedo[103]["RESULTADO"] == verificador.CON_DIFERENCIAS
    assert "RE9702" in quedo[103]["DIFERENCIAS"] and "2026-12-01" in quedo[103]["DIFERENCIAS"]
    assert quedo[103]["OBSERVACION_EN_SIIFA"] == "SE ACEPTA LA GLOSA.", "el texto queda a la vista"
    assert "OBSERVACION_EN_SIIFA" in capsys.readouterr().out, "y dice dónde leerlo"


def test_el_comando_de_comprobar_lleva_la_ips_del_cargue(tmp_path, monkeypatch, caplog):
    """El auditor trabaja varias IPS a la vez. Si el comando no dijera cuál, la
    verificación entraría a SIIFA como el HUS, que es la de por defecto."""
    isabu = bot.perfiles.buscar("ISABU")
    siifa = SiifaDeMentira()
    siifa.nit_entidad = lambda: isabu.nit
    siifa.respondidas = {101}
    excel = _excel(tmp_path, [_fila(101)])
    monkeypatch.setattr(bot, "SiifaClient", lambda: siifa)
    monkeypatch.setenv(isabu.var_usuario, "usuario-de-prueba")
    monkeypatch.setenv(isabu.var_password, "clave-de-prueba")
    orden = ["responder_glosas_siifa.py", "--ips", "ISABU", "--excel", str(excel)]
    monkeypatch.setattr(sys, "argv", [*orden, "--reporte", str(tmp_path / "reporte.csv")])

    with caplog.at_level(logging.INFO):
        bot.main()

    comando = _comando_de_verificar(_mensajes(caplog))
    assert comando[comando.index("--ips") + 1] == "ISABU"
    assert "--hoja" not in comando, "sin --hoja en el cargue, tampoco en la comprobación"


def test_un_error_de_verdad_sigue_siendo_error_y_se_reintenta(tmp_path, monkeypatch, caplog):
    """El otro caso del 07-12: SIIFA se quedó sin conexiones, la respuesta no
    entró y al relanzar entró."""
    siifa = SiifaDeMentira()
    siifa.sin_red = {102}
    excel = _excel(tmp_path, [_fila(101), _fila(102)])
    reporte = tmp_path / "reporte.csv"

    with caplog.at_level(logging.INFO):
        primera = _correr(monkeypatch, siifa, excel, reporte)
    assert _estados(primera) == [("101", "OK"), ("102", "ERROR")]
    assert "1 OK, 1 con error" in _mensajes(caplog)
    assert "Hubo errores" in _mensajes(caplog)

    siifa.sin_red = set()
    segunda = _correr(monkeypatch, siifa, excel, reporte)

    assert siifa.recibidas == [101, 102, 102]
    assert _estados(segunda) == [("101", "YA_OK_PREVIO"), ("102", "OK")]


def test_lo_que_siifa_ya_tenia_no_se_manda_otra_vez_al_relanzar(tmp_path, monkeypatch, caplog):
    """Ni con el mismo comando ni con --saltar-csv. Y en el reporte nuevo sigue
    diciendo lo que es: no pasa a contarse como cargada por el bot."""
    siifa = SiifaDeMentira()
    siifa.respondidas = {102}
    excel = _excel(tmp_path, [_fila(101), _fila(102), _fila(103)])
    reporte = tmp_path / "reporte.csv"
    _correr(monkeypatch, siifa, excel, reporte)
    assert siifa.recibidas == [101, 102, 103]

    with caplog.at_level(logging.INFO):
        mismo_comando = _correr(monkeypatch, siifa, excel, reporte)
    otro_reporte = _correr(
        monkeypatch, siifa, excel, tmp_path / "reporte_2.csv", "--saltar-csv", reporte
    )

    assert siifa.recibidas == [101, 102, 103], "ninguna se volvió a mandar"
    esperado = [("101", "YA_OK_PREVIO"), ("102", "YA_TENIA_RESPUESTA"), ("103", "YA_OK_PREVIO")]
    assert _estados(mismo_comando) == esperado
    assert _estados(otro_reporte) == esperado
    assert "0 OK, 0 con error" in _mensajes(caplog)
    assert "Hubo errores" not in _mensajes(caplog)


# Dos renglones del reporte real de la PARTE_3 de devoluciones del ISABU del
# 07-12-2026, tal cual: así lo anotaba el bot hasta ese día, como ERROR.
REPORTE_VIEJO = (
    "id_seguimiento_factura_glosa,numero_factura,estado,detalle,fecha_hora\r\n"
    "16093707,ISFE7140549,OK,,2026-12-07T10:59:50\r\n"
    '16093708,ISFE7140549,ERROR,"HTTP 400: Se produjeron uno o más errores de validación. — '
    "{'IdSeguimientoFacturaDevolucion': ['El seguimiento de factura con devolución especificado "
    "ya tiene un registro previo de respuesta y no se puede modificar.']}\","
    "2026-12-07T10:59:50\r\n"
    '16679054,ISFE7140714,ERROR,"HTTP 500: Timeout expired.  The timeout period elapsed prior '
    "to obtaining a connection from the pool.  This may have occurred because all pooled "
    'connections were in use and max pool size was reached.",2026-12-07T10:59:18\r\n'
)


def test_los_reportes_de_antes_tambien_se_entienden(tmp_path, monkeypatch):
    """El auditor tiene reportes de hoy con esos renglones en ERROR. Al relanzar
    con ellos, lo que SIIFA ya tenía no se manda; lo que de verdad falló, sí."""
    siifa = SiifaDeMentira()
    siifa.respondidas = {16093707, 16093708}
    filas = [_fila(i, tipo="DEVOLUCION", codigo="RE9601") for i in (16093707, 16093708, 16679054)]
    excel = _excel(tmp_path, filas)
    viejo = tmp_path / "dev_PARTE_3.csv"
    viejo.write_text(REPORTE_VIEJO, encoding="utf-8", newline="")

    nuevo = _correr(
        monkeypatch, siifa, excel, tmp_path / "dev_PARTE_3_b.csv", "--saltar-csv", viejo
    )

    assert siifa.recibidas == [16679054], "solo la que no había entrado"
    assert _estados(nuevo) == [
        ("16093707", "YA_OK_PREVIO"),
        ("16093708", "YA_TENIA_RESPUESTA"),
        ("16679054", "OK"),
    ]


def test_si_un_reporte_la_trae_cargada_por_el_bot_eso_es_lo_que_vale(tmp_path, monkeypatch):
    """Cargada en la primera corrida y mandada otra vez por error en la segunda:
    SIIFA la rechaza, pero se sabe que es la del bot."""
    siifa = SiifaDeMentira()
    excel = _excel(tmp_path, [_fila(101), _fila(102)])
    _correr(monkeypatch, siifa, excel, tmp_path / "primera.csv")
    de_mas = tmp_path / "otra_carpeta"
    de_mas.mkdir()
    repetida = _correr(monkeypatch, siifa, _excel(de_mas, [_fila(102)]), tmp_path / "segunda.csv")
    assert _estados(repetida) == [("102", "YA_TENIA_RESPUESTA")]

    filas = _correr(
        monkeypatch,
        siifa,
        excel,
        tmp_path / "tercera.csv",
        "--saltar-csv",
        tmp_path / "primera.csv",
        "--saltar-csv",
        tmp_path / "segunda.csv",
    )

    assert _estados(filas) == [("101", "YA_OK_PREVIO"), ("102", "YA_OK_PREVIO")]
    los_dos = [str(tmp_path / "primera.csv"), str(tmp_path / "segunda.csv")]
    assert bot.leer_previos(los_dos) == ({101, 102}, set())
    assert bot.leer_previos(los_dos[::-1]) == ({101, 102}, set()), "sin importar el orden"


def test_un_seguimiento_repetido_en_el_archivo_queda_como_cargado_por_el_bot(tmp_path, monkeypatch):
    """El bot no quita los repetidos del Excel: el primero entra y al segundo
    SIIFA le contesta «ya tiene un registro previo». Los dos renglones quedan en
    el mismo reporte, y al leerlo vale el primero: esa respuesta la puso el bot.
    """
    siifa = SiifaDeMentira()
    excel = _excel(tmp_path, [_fila(101), _fila(101), _fila(102)])
    reporte = tmp_path / "reporte.csv"

    primera = _correr(monkeypatch, siifa, excel, reporte)

    assert _estados(primera) == [("101", "OK"), ("101", "YA_TENIA_RESPUESTA"), ("102", "OK")]
    assert bot.ids_que_no_se_mandan(primera, reporte.name) == ({101, 102}, set())

    otra_vez = _correr(monkeypatch, siifa, excel, reporte)

    assert siifa.recibidas == [101, 101, 102], "al relanzar no se manda nada"
    assert _estados(otra_vez) == [
        ("101", "YA_OK_PREVIO"),
        ("101", "YA_OK_PREVIO"),
        ("102", "YA_OK_PREVIO"),
    ]


def test_los_cuatro_lectores_tratan_igual_lo_que_siifa_ya_tenia(tmp_path):
    """Ninguno la manda, la corrige ni la da por perdida; el verificador la
    comprueba, y el informe la cuenta según lo que SIIFA tenga."""
    import siifa_corregir_rechazadas as corrector
    import siifa_informe_del_cargue as informe
    import siifa_verificar_cargue as verificador

    nuevo = tmp_path / "nuevo.csv"
    nuevo.write_text(
        "id_seguimiento_factura_glosa,numero_factura,estado,detalle,fecha_hora\r\n"
        "1,ISFE1,OK,,2026-12-07T10:00:00\r\n"
        f'2,ISFE1,YA_TENIA_RESPUESTA,"HTTP 400: {YA_TIENE_GLOSA}",2026-12-07T10:00:01\r\n'
        "3,ISFE1,ERROR,HTTP 0: No hubo respuesta de SIIFA tras 3 intentos.,2026-12-07T10:00:02\r\n",
        encoding="utf-8",
        newline="",
    )
    viejo = tmp_path / "viejo.csv"
    viejo.write_text(REPORTE_VIEJO, encoding="utf-8", newline="")

    for reporte, cargadas, ya_tenia in ((nuevo, {1}, {2}), (viejo, {16093707}, {16093708})):
        assert bot.ids_ya_procesados([str(reporte)]) == cargadas
        assert bot.leer_previos([str(reporte)]) == (cargadas, ya_tenia)
        assert verificador.ids_del_reporte(reporte) == cargadas | ya_tenia
        assert corrector.ids_subidos([str(reporte)]) == cargadas | ya_tenia
        del_informe = informe.leer_reportes([reporte])
        assert {i for i, r in del_informe.items() if r["ok"]} == cargadas
        segs = [{"id_seguimiento_factura_glosa": i, "tiene_respuesta": "SI"} for i in del_informe]
        cruzadas = {c["id_seguimiento_factura_glosa"]: c for c in informe.cruzar(del_informe, segs)}
        for ident in ya_tenia:
            assert cruzadas[ident]["estado"] == informe.REGISTRADA
