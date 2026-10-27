"""La factura y el valor se leen por su NOMBRE, nunca por la posición
(FAMISANAR, SAVIA y SALUD TOTAL).

Lo que pasaba hasta el 24-10-2026: si el bot no reconocía el encabezado de una
columna, tomaba en silencio la que estuviera en una posición fija
(`IDX_FALLBACK`) y sólo lo anotaba en el log de depuración, que nadie ve. Si la
entidad renombraba la columna del valor —o metía una antes—, el archivo de
OBJECIONES salía con el número de OTRA columna (el total de la factura, el
valor unitario…) y las reglas fijas pasaban en verde, porque no saben de qué
columna salió cada número. Eso va contra la regla 5 de CLAUDE.md: los valores
de la entidad no se cambian.

Ahora, sin la factura o sin el valor por su nombre, el bot se detiene con un
error que dice qué columnas leyó (igual que el del Dispensario), y el servicio
de la pantalla lo devuelve como un 400 que el auditor puede leer. Las columnas
secundarias (observación, servicio, cantidad…) conservan el respaldo por
posición: no ponen plata en el archivo.
"""

from __future__ import annotations

import datetime as dt
import io
import sys
from pathlib import Path

import pytest

# Los bots viven en tools/ (sin __init__.py): se importan por ruta.
_TOOLS = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS))

import organizar_objeciones_famisanar as famisanar  # noqa: E402
import organizar_objeciones_saludtotal as saludtotal  # noqa: E402
import organizar_objeciones_savia as savia  # noqa: E402

openpyxl = pytest.importorskip("openpyxl")

_FECHA = dt.datetime(2026, 10, 24)

OBS_FAMISANAR = (
    "Los dispositivos médicos que vienen relacionados o justificados en los "
    "soportes de cobro no están incluidos en la respectiva cobertura  SERVICIO "
    "SIN COBERTURA    FMQ0113 CATETER INTRAVENOSO 20   CÓDIGO    VALOR UNITARIO "
    "FACTURADO POR IPS     $      5,800"
)

# Por entidad: el bot, sus encabezados de siempre, un renglón con esos
# encabezados, en qué posición están la factura, el valor y una columna
# secundaria, y lo que se espera en OBJECIONES con el archivo normal.
ENTIDADES = {
    "famisanar": {
        "bot": famisanar,
        "headers": ["NRO_FACTURA", "CODIGO_DEVOLUCION", "VALOR DEVOLUCION", "OBSERVACION"],
        "renglon": ["HUS0000548556", "CO0601", 5800, OBS_FAMISANAR],
        "factura": 0,
        "valor": 2,
        "secundaria": 3,
        "kwargs": {"consecutivo": 1, "codigo_sufijo": "01", "mapa_codigos": None},
        "esperado": {"CRNCXC": "HUS0000548556", "CROVALOBJ": 5800, "CRNCONOBJ": "CO0601"},
    },
    "savia": {
        "bot": savia,
        "headers": [
            "Numero_factura",
            "Cod_Servicio",
            "Servicio",
            "Cantidad_Servicio",
            "Valor_Unitario",
            "Valor_Glosa",
            "Motivo_Esp_Glosa_Valor_A",
            "Observacion_Glosa_A",
        ],
        "renglon": [
            "HUS0000548556",
            "FMQ0113",
            "CATETER INTRAVENOSO 20",
            2,
            5800,
            3100,
            "TA0801",
            "No pactado",
        ],
        "factura": 0,
        "valor": 5,
        "secundaria": 7,
        "kwargs": {"consecutivo": 1, "codigo_sufijo": "01", "mapa_codigos": None},
        "esperado": {"CRNCXC": "HUS0000548556", "CROVALOBJ": 3100, "CRNCONOBJ": "TA0801"},
    },
    "saludtotal": {
        "bot": saludtotal,
        "headers": [
            "NumeroFac_",
            "NombreServicio",
            "CantidadFac",
            "ValorGlosaTotalxServ",
            "Observaciones",
            "CodMotvGlosaEspc",
        ],
        "renglon": [548556, "CATETER INTRAVENOSO 20", 1, 5800, "sin cobertura", "CO0601"],
        "factura": 0,
        "valor": 3,
        "secundaria": 4,
        "kwargs": {"consecutivo": 1},
        "esperado": {"CRNCXC": "HUS0000548556", "CROVALOBJ": 5800, "CRNCONOBJ": "CO0601"},
    },
}


def _excel(ruta: Path, headers: list, filas: list[list]) -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(headers)
    for f in filas:
        ws.append(f)
    wb.save(str(ruta))
    return ruta


def _renombrar(headers: list, posicion: int, nombre: str) -> list:
    nuevos = list(headers)
    nuevos[posicion] = nombre
    return nuevos


def _leer(entidad: str, ruta: Path) -> list[dict]:
    e = ENTIDADES[entidad]
    return e["bot"].construir_registros(ruta, fecha=_FECHA, **e["kwargs"])


# ─── Con los encabezados de siempre, nada cambia ────────────────────────────


@pytest.mark.parametrize("entidad", list(ENTIDADES))
def test_con_el_encabezado_normal_sale_lo_de_siempre(tmp_path, entidad):
    e = ENTIDADES[entidad]
    ruta = _excel(tmp_path / f"{entidad}.xlsx", e["headers"], [e["renglon"]])
    registros = _leer(entidad, ruta)
    assert len(registros) == 1
    for columna, valor in e["esperado"].items():
        assert registros[0][columna] == valor, columna


# ─── La columna del valor renombrada: se detiene, no adivina ────────────────


@pytest.mark.parametrize("entidad", list(ENTIDADES))
def test_valor_renombrado_detiene_el_bot(tmp_path, entidad):
    e = ENTIDADES[entidad]
    headers = _renombrar(e["headers"], e["valor"], "VLR OBJECION DEFINITIVA")
    ruta = _excel(tmp_path / f"glosas_{entidad}.xlsx", headers, [e["renglon"]])
    with pytest.raises(ValueError, match="no encontré") as err:
        _leer(entidad, ruta)
    mensaje = str(err.value)
    # Dice de qué archivo habla y qué leyó, para que el auditor lo compare.
    assert f"glosas_{entidad}.xlsx" in mensaje
    assert "VLR OBJECION DEFINITIVA" in mensaje


@pytest.mark.parametrize("entidad", list(ENTIDADES))
def test_columna_metida_antes_del_valor_no_pone_otro_numero(tmp_path, entidad):
    """El caso que hacía daño: la entidad mete una columna con otro número
    (el valor facturado) justo donde estaba el valor de la glosa y le cambia el
    nombre a la de la glosa. Con la posición fija, OBJECIONES salía con el
    valor facturado (99.999.999) en vez del glosado, sin ningún aviso."""
    e = ENTIDADES[entidad]
    p = e["valor"]
    headers = e["headers"][:p] + ["VALOR FACTURADO IPS", "VLR GLOSA DEF"] + e["headers"][p + 1 :]
    renglon = e["renglon"][:p] + [99_999_999, e["renglon"][p]] + e["renglon"][p + 1 :]
    ruta = _excel(tmp_path / f"{entidad}.xlsx", headers, [renglon])
    with pytest.raises(ValueError, match="no encontré"):
        _leer(entidad, ruta)


@pytest.mark.parametrize("entidad", list(ENTIDADES))
def test_factura_renombrada_detiene_el_bot(tmp_path, entidad):
    e = ENTIDADES[entidad]
    headers = _renombrar(e["headers"], e["factura"], "NRO CUENTA DE COBRO")
    ruta = _excel(tmp_path / f"{entidad}.xlsx", headers, [e["renglon"]])
    with pytest.raises(ValueError, match="no encontré") as err:
        _leer(entidad, ruta)
    assert "NRO CUENTA DE COBRO" in str(err.value)


@pytest.mark.parametrize("entidad", list(ENTIDADES))
def test_una_columna_secundaria_renombrada_sigue_por_posicion(tmp_path, entidad):
    """La observación no pone plata en el archivo: su respaldo por posición se
    queda, para no frenar un lote por un encabezado de texto."""
    e = ENTIDADES[entidad]
    headers = _renombrar(e["headers"], e["secundaria"], "COMENTARIO EPS")
    ruta = _excel(tmp_path / f"{entidad}.xlsx", headers, [e["renglon"]])
    registros = _leer(entidad, ruta)
    assert len(registros) == 1
    for columna, valor in e["esperado"].items():
        assert registros[0][columna] == valor, columna


@pytest.mark.parametrize("entidad", list(ENTIDADES))
def test_al_detenerse_deja_el_excel_cerrado(tmp_path, entidad, monkeypatch):
    """En el PC de cartera (Windows) un Excel abierto no deja borrar la carpeta
    temporal de la pantalla: el aviso de «no encontré» se perdía detrás de un
    error 500 por no poder borrar el archivo. El bot lo cierra antes de avisar."""
    abiertos: list[object] = []
    cerrados: list[object] = []
    original = openpyxl.load_workbook

    def espia(*args, **kwargs):
        wb = original(*args, **kwargs)
        cerrar = wb.close

        def close():
            cerrados.append(wb)
            cerrar()

        wb.close = close
        abiertos.append(wb)
        return wb

    monkeypatch.setattr(openpyxl, "load_workbook", espia)
    e = ENTIDADES[entidad]
    headers = _renombrar(e["headers"], e["valor"], "VLR OBJECION DEFINITIVA")
    ruta = _excel(tmp_path / f"{entidad}.xlsx", headers, [e["renglon"]])
    with pytest.raises(ValueError, match="no encontré"):
        _leer(entidad, ruta)
    assert abiertos and len(cerrados) == len(abiertos)


# ─── Por consola: mensaje claro, sin el volcado de Python ───────────────────


@pytest.mark.parametrize("entidad", list(ENTIDADES))
def test_por_consola_sale_con_error_y_sin_archivo(tmp_path, entidad, caplog):
    e = ENTIDADES[entidad]
    headers = _renombrar(e["headers"], e["valor"], "VLR OBJECION DEFINITIVA")
    ruta = _excel(tmp_path / f"{entidad}.xlsx", headers, [e["renglon"]])
    salida = tmp_path / "OBJECIONES"
    with caplog.at_level("ERROR"):
        rc = e["bot"].main(["--entrada", str(ruta), "--salida", str(salida), "--consolidado"])
    assert rc == 1
    assert "no encontré" in caplog.text
    assert not salida.exists()


# ─── Desde la pantalla: el servicio lo devuelve como error legible ──────────


def _bytes(headers: list, filas: list[list]) -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(headers)
    for f in filas:
        ws.append(f)
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def _dgh() -> bytes:
    return _bytes(
        [
            "SERVICIOS DGH",
            "DESCRIPCION INSTITUCIONAL",
            "SLNSERPRO_CUPS",
            "DESCRIPCION CUPS",
            "CODIGO_MEDICAMENTO",
            "FACTURA",
            "CAT_SERVICIOS",
            "Vr_SERVICIO",
            "SALDO_FACT",
        ],
        [["FMQ0113", "CATETER INTRAVENOSO 20", "FMQ0113", "", "", "HUS0000548556", 1, 5800, 90000]],
    )


@pytest.mark.parametrize("entidad", list(ENTIDADES))
def test_el_servicio_lo_devuelve_como_error_del_auditor(entidad):
    from app.services import objeciones_dgh_service as svc

    e = ENTIDADES[entidad]
    headers = _renombrar(e["headers"], e["valor"], "VLR OBJECION DEFINITIVA")
    with pytest.raises(svc.ErrorObjeciones, match="no encontré"):
        svc.procesar(
            _bytes(headers, [e["renglon"]]), _dgh(), entidad_id=entidad, fecha="2026-10-24"
        )


class TestElAvisoLlegaSinRepetirse:
    """Revisión en contra del 24-10-2026 (arreglo 16): el aviso le llega a la
    pantalla Automatizaciones, y en la consola no sale dos veces."""

    def test_por_consola_no_se_repite(self, capsys, monkeypatch):
        import logging
        import sys

        from _cruce_dgh import avisar_a_la_pantalla

        consola = logging.StreamHandler(sys.stdout)
        monkeypatch.setattr(logging.getLogger(), "handlers", [consola])
        avisar_a_la_pantalla("no encontré la(s) columna(s) ['valor_glosa']")
        assert capsys.readouterr().err == ""

    def test_desde_la_pantalla_se_escribe(self, capsys, monkeypatch):
        import io
        import logging

        from _cruce_dgh import avisar_a_la_pantalla

        registro_del_motor = logging.StreamHandler(io.StringIO())
        monkeypatch.setattr(logging.getLogger(), "handlers", [registro_del_motor])
        avisar_a_la_pantalla("no encontré la(s) columna(s) ['valor_glosa']")
        assert capsys.readouterr().err == "ERROR: no encontré la(s) columna(s) ['valor_glosa']\n"
