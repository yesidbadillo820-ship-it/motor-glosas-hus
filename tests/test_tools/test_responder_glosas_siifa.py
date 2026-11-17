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
import sys
from pathlib import Path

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
