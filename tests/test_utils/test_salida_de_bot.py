"""El texto con que se despide un bot de consola, listo para la pantalla.

24-10-2026. Los bots de `tools/` salen con `raise SystemExit("ERROR: …")`; la
pantalla los corre dentro del motor y tiene que mostrarle al auditor ese texto,
sin el «ERROR: », sin las rutas temporales del servidor y diciendo qué hacer.
"""

from __future__ import annotations

from app.utils.salida_de_bot import SIN_MOTIVO, mensaje_de_salida


def test_quita_el_error_del_principio():
    texto = mensaje_de_salida(SystemExit("ERROR: no reconozco el formato del Excel."))
    assert texto == "No reconozco el formato del Excel."


def test_cambia_la_ruta_temporal_por_lo_que_el_auditor_reconoce():
    exc = SystemExit("ERROR: /tmp/objeciones-x1/glosas_001.xlsx no tiene filas con datos.")
    texto = mensaje_de_salida(
        exc, rutas={"/tmp/objeciones-x1/glosas_001.xlsx": "el archivo de la entidad"}
    )
    assert texto == "El archivo de la entidad no tiene filas con datos."


def test_agrega_que_hacer():
    texto = mensaje_de_salida(
        SystemExit("No reconocí el encabezado."), que_hacer="Revise el archivo."
    )
    assert texto == "No reconocí el encabezado. Revise el archivo."


def test_cierra_la_frase_antes_de_decir_que_hacer():
    """El de VCO termina en la lista de encabezados, sin punto."""
    texto = mensaje_de_salida(
        SystemExit("ERROR: no reconozco el formato. Encabezados: ('A', 'B')"),
        que_hacer="Revise el archivo.",
    )
    assert texto == "No reconozco el formato. Encabezados: ('A', 'B'). Revise el archivo."


def test_un_bot_que_sale_con_un_numero_no_deja_la_pantalla_en_blanco():
    """`SystemExit(2)`: el motivo quedó solo en el registro del bot."""
    assert mensaje_de_salida(SystemExit(2)) == SIN_MOTIVO
    assert mensaje_de_salida(SystemExit()) == SIN_MOTIVO
    assert mensaje_de_salida(SystemExit("   ")) == SIN_MOTIVO
    assert "Revise" in SIN_MOTIVO
