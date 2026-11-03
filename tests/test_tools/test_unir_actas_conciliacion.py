"""Pruebas de tools/unir_actas_conciliacion.py — las 130 actas en un solo Excel.

Se arman actas sintéticas con la misma forma que las del portal: bandas de
colores combinadas arriba, la fila de nombres de columna que arranca en
CONSECUTIVO, una subfila de OBJECION GENERAL / ESPECIFICA y debajo una fila por
factura. Se comprueba que el consolidado respeta el dato (montos como números,
fechas como fechas), que el encabezado viaja con su formato, y sobre todo que
lo que no cuadra NO entra en silencio.
"""

from __future__ import annotations

import importlib.util
from datetime import datetime
from pathlib import Path

import pytest

openpyxl = pytest.importorskip("openpyxl")

_RAIZ = Path(__file__).resolve().parents[2]
_MOTOR = _RAIZ / "tools" / "unir_actas_conciliacion.py"


def _cargar_modulo():
    spec = importlib.util.spec_from_file_location("unir_actas_conciliacion", _MOTOR)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mod = _cargar_modulo()


def _acta(
    ruta: Path,
    filas: list[list],
    *,
    titulos: list[str] | None = None,
    columna_extra: bool = False,
) -> None:
    """Escribe un acta con la forma real: bandas, nombres de columna y datos."""
    from openpyxl.styles import Font, PatternFill

    ruta.parent.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "ACTA"

    # Renglón 1: las bandas de colores, combinadas.
    ws["A1"] = "DATOS GENERALES"
    ws.merge_cells("A1:C1")
    ws["A1"].fill = PatternFill("solid", fgColor="FFFF00")
    ws["A1"].font = Font(bold=True)
    ws["D1"] = "DATOS FACTURA"
    ws.merge_cells("D1:E1")
    ws["F1"] = "OBSERVACIONES / GLOSAS"
    ws.merge_cells("F1:G1")

    # Renglón 2: la subbanda.
    ws["F2"] = "AUDITORIA MEDICA"
    ws.merge_cells("F2:G2")

    # Renglón 3: los nombres de columna.
    nombres = titulos or [
        "CONSECUTIVO",
        "FACTURA",
        "VALOR FACTURA",
        "FECHA FACTURA",
        "NOMBRES Y APELLIDOS",
        None,
        None,
    ]
    if columna_extra:
        nombres = list(nombres) + ["COLUMNA NUEVA"]
    for j, nombre in enumerate(nombres, start=1):
        ws.cell(3, j, nombre)
    ws.cell(3, 1).font = Font(bold=True)

    # Renglón 4: la subfila de las objeciones.
    ws.cell(4, 6, "OBJECION GENERAL")
    ws.cell(4, 7, "OBJECION ESPECIFICA")

    ws.column_dimensions["A"].width = 15
    for i, fila in enumerate(filas, start=5):
        for j, valor in enumerate(fila, start=1):
            ws.cell(i, j, valor)
    wb.save(ruta)


FILA_1 = [1, "348441", 84100, datetime(2025, 2, 7), "MARTINEZ LEWIS", "3 02", "SOPORTES"]
FILA_2 = [2, "348448", 795900, datetime(2025, 2, 7), "URBINA OSCAR", None, None]


def _abrir(ruta: Path):
    return openpyxl.load_workbook(ruta)


def _salida(tmp_path: Path) -> Path:
    return tmp_path / "unidas.xlsx"


def test_une_las_actas_en_una_sola_tabla(tmp_path):
    raiz = tmp_path / "130 actas"
    _acta(raiz / "RAD 1098 DE 2024" / "acta.xlsx", [FILA_1, FILA_2])
    _acta(raiz / "RAD 1024 DE 2025" / "acta.xlsx", [FILA_1])
    salida = _salida(tmp_path)

    assert mod.main([str(raiz), "--salida", str(salida)]) == 0
    hoja = _abrir(salida)["ACTAS"]

    # El encabezado viaja completo, corrido 3 columnas por las de rastreo.
    assert hoja["D1"].value == "DATOS GENERALES"
    assert "D1:F1" in [str(r) for r in hoja.merged_cells.ranges]
    assert hoja["D1"].fill.fgColor.rgb.endswith("FFFF00")
    assert hoja["D3"].value == "CONSECUTIVO"
    assert hoja["I4"].value == "OBJECION GENERAL"
    assert [hoja.cell(3, i).value for i in (1, 2, 3)] == ["RADICADO", "ARCHIVO", "FILA_ORIGEN"]

    # Las 3 filas quedan debajo del encabezado (que ocupa 4 renglones).
    # Orden por año y número de radicado: 2024 antes que 2025.
    assert [hoja.cell(f, 1).value for f in (5, 6, 7)] == [
        "RAD 1098 DE 2024",
        "RAD 1098 DE 2024",
        "RAD 1024 DE 2025",
    ]
    # Cada fila sabe de qué renglón del acta salió.
    assert [hoja.cell(f, 3).value for f in (5, 6, 7)] == [5, 6, 5]
    assert hoja.cell(8, 1).value is None  # no hay más


def test_los_montos_siguen_siendo_numeros_y_las_fechas_fechas(tmp_path):
    """El consolidado se tiene que poder sumar y filtrar: nada se vuelve texto."""
    raiz = tmp_path / "actas"
    _acta(raiz / "RAD 160 DE 2025" / "a.xlsx", [FILA_1])
    salida = _salida(tmp_path)
    assert mod.main([str(raiz), "--salida", str(salida)]) == 0

    hoja = _abrir(salida)["ACTAS"]
    assert hoja.cell(5, 6).value == 84100
    assert isinstance(hoja.cell(5, 6).value, int)
    assert hoja.cell(5, 7).value == datetime(2025, 2, 7)
    assert hoja.cell(5, 8).value == "MARTINEZ LEWIS"


def test_un_acta_con_otras_columnas_no_se_apila(tmp_path):
    """Apilar columnas corridas daña los números: esa acta va a REVISAR."""
    raiz = tmp_path / "actas"
    _acta(raiz / "RAD 160 DE 2025" / "a.xlsx", [FILA_1])
    _acta(raiz / "RAD 164 DE 2025" / "b.xlsx", [FILA_1 + ["extra"]], columna_extra=True)
    salida = _salida(tmp_path)

    assert mod.main([str(raiz), "--salida", str(salida)]) == 0
    libro = _abrir(salida)
    hoja = libro["ACTAS"]
    # Solo entró el acta buena.
    assert hoja.cell(5, 1).value == "RAD 160 DE 2025"
    assert hoja.cell(6, 1).value is None
    # Y la otra queda explicada en REVISAR.
    revisar = [tuple(f) for f in libro["REVISAR"].iter_rows(min_row=2, values_only=True)]
    assert any("RAD 164 DE 2025" == f[0] and "NO se apiló" in f[2] for f in revisar)
    assert any("8 columnas" in f[2] for f in revisar)


def test_un_acta_con_otro_nombre_de_columna_no_se_apila(tmp_path):
    """Mismo número de columnas pero otro nombre: tampoco se arriesga."""
    raiz = tmp_path / "actas"
    _acta(raiz / "RAD 160 DE 2025" / "a.xlsx", [FILA_1])
    _acta(
        raiz / "RAD 164 DE 2025" / "b.xlsx",
        [FILA_1],
        titulos=[
            "CONSECUTIVO",
            "FACTURA",
            "VALOR TOTAL",  # antes decía VALOR FACTURA
            "FECHA FACTURA",
            "NOMBRES Y APELLIDOS",
            None,
            None,
        ],
    )
    salida = _salida(tmp_path)

    assert mod.main([str(raiz), "--salida", str(salida)]) == 0
    libro = _abrir(salida)
    assert libro["ACTAS"].cell(6, 1).value is None
    revisar = [tuple(f) for f in libro["REVISAR"].iter_rows(min_row=2, values_only=True)]
    aviso = next(f[2] for f in revisar if f[0] == "RAD 164 DE 2025")
    assert "VALOR TOTAL" in aviso and "VALOR FACTURA" in aviso


def test_con_forzar_se_apila_igual_pero_queda_el_aviso(tmp_path):
    """La decisión es del auditor; lo que no se hace es ocultarla."""
    raiz = tmp_path / "actas"
    _acta(raiz / "RAD 160 DE 2025" / "a.xlsx", [FILA_1])
    _acta(raiz / "RAD 164 DE 2025" / "b.xlsx", [FILA_1 + ["extra"]], columna_extra=True)
    salida = _salida(tmp_path)

    assert mod.main([str(raiz), "--salida", str(salida), "--forzar"]) == 0
    libro = _abrir(salida)
    assert libro["ACTAS"].cell(6, 1).value == "RAD 164 DE 2025"
    revisar = [tuple(f) for f in libro["REVISAR"].iter_rows(min_row=2, values_only=True)]
    assert any("--forzar" in f[2] for f in revisar)


def test_la_fila_de_total_se_apila_pero_se_avisa(tmp_path):
    """Nunca se borra una fila; pero el renglón de TOTAL se marca para que el
    auditor decida si debe sumar o no."""
    raiz = tmp_path / "actas"
    _acta(
        raiz / "RAD 160 DE 2025" / "a.xlsx",
        [FILA_1, FILA_2, ["TOTAL", None, 880000, None, None, None, None]],
    )
    salida = _salida(tmp_path)

    assert mod.main([str(raiz), "--salida", str(salida)]) == 0
    libro = _abrir(salida)
    hoja = libro["ACTAS"]
    assert hoja.cell(7, 4).value == "TOTAL"  # sigue ahí, no se borró
    assert hoja.cell(7, 6).value == 880000
    revisar = [tuple(f) for f in libro["REVISAR"].iter_rows(min_row=2, values_only=True)]
    assert any("sin número de consecutivo" in f[2] for f in revisar)


def test_formula_sin_resultado_guardado_se_cuenta_y_se_avisa(tmp_path, capsys):
    """Si Excel no dejó guardado el resultado, la casilla sale vacía: se dice,
    no se inventa el número."""
    raiz = tmp_path / "actas"
    _acta(raiz / "RAD 160 DE 2025" / "a.xlsx", [FILA_1, FILA_2])
    # Se le mete una fórmula sin resultado en cache (openpyxl nunca calcula).
    libro = openpyxl.load_workbook(raiz / "RAD 160 DE 2025" / "a.xlsx")
    libro["ACTA"].cell(5, 3, "=1+1")
    libro.save(raiz / "RAD 160 DE 2025" / "a.xlsx")
    salida = _salida(tmp_path)

    assert mod.main([str(raiz), "--salida", str(salida)]) == 0
    texto = capsys.readouterr().out
    assert "fórmula sin resultado guardado" in texto
    revisar = [tuple(f) for f in _abrir(salida)["REVISAR"].iter_rows(min_row=2, values_only=True)]
    assert any("fórmula que el archivo guardó SIN resultado" in f[2] for f in revisar)


def test_sin_revisar_formulas_no_avisa_de_ellas(tmp_path, capsys):
    raiz = tmp_path / "actas"
    _acta(raiz / "RAD 160 DE 2025" / "a.xlsx", [FILA_1])
    libro = openpyxl.load_workbook(raiz / "RAD 160 DE 2025" / "a.xlsx")
    libro["ACTA"].cell(5, 3, "=1+1")
    libro.save(raiz / "RAD 160 DE 2025" / "a.xlsx")
    salida = _salida(tmp_path)

    assert mod.main([str(raiz), "--salida", str(salida), "--sin-revisar-formulas"]) == 0
    assert "fórmula sin resultado guardado" not in capsys.readouterr().out


def test_la_hoja_origen_dice_de_donde_salio_cada_fila(tmp_path):
    raiz = tmp_path / "actas"
    _acta(raiz / "RAD 1098 DE 2024" / "a.xlsx", [FILA_1, FILA_2])
    _acta(raiz / "RAD 1024 DE 2025" / "b.xlsx", [FILA_1])
    salida = _salida(tmp_path)

    assert mod.main([str(raiz), "--salida", str(salida)]) == 0
    origen = [tuple(f) for f in _abrir(salida)["ORIGEN"].iter_rows(min_row=2, values_only=True)]
    assert origen == [
        ("RAD 1098 DE 2024", "a.xlsx", 2, 5, 6),
        ("RAD 1024 DE 2025", "b.xlsx", 1, 7, 7),
    ]


def test_un_excel_que_no_es_acta_no_tumba_la_corrida(tmp_path):
    """Un archivo suelto sin CONSECUTIVO se reporta y el resto se procesa."""
    raiz = tmp_path / "actas"
    _acta(raiz / "RAD 160 DE 2025" / "a.xlsx", [FILA_1])
    otro = openpyxl.Workbook()
    otro.active["A1"] = "esto no es un acta"
    (raiz / "suelto").mkdir(parents=True, exist_ok=True)
    otro.save(raiz / "suelto" / "otra_cosa.xlsx")
    salida = _salida(tmp_path)

    assert mod.main([str(raiz), "--salida", str(salida)]) == 0
    libro = _abrir(salida)
    assert libro["ACTAS"].cell(5, 1).value == "RAD 160 DE 2025"
    revisar = [tuple(f) for f in libro["REVISAR"].iter_rows(min_row=2, values_only=True)]
    assert any("CONSECUTIVO" in f[2] for f in revisar)


def test_acta_sin_filas_de_datos_se_reporta(tmp_path):
    raiz = tmp_path / "actas"
    _acta(raiz / "RAD 160 DE 2025" / "a.xlsx", [FILA_1])
    _acta(raiz / "RAD 164 DE 2025" / "vacia.xlsx", [])
    salida = _salida(tmp_path)

    assert mod.main([str(raiz), "--salida", str(salida)]) == 0
    revisar = [tuple(f) for f in _abrir(salida)["REVISAR"].iter_rows(min_row=2, values_only=True)]
    assert any("no trae ninguna fila de datos" in f[2] for f in revisar)


def test_simulacro_no_escribe_nada(tmp_path, capsys):
    raiz = tmp_path / "actas"
    _acta(raiz / "RAD 160 DE 2025" / "a.xlsx", [FILA_1])
    salida = _salida(tmp_path)

    assert mod.main([str(raiz), "--salida", str(salida), "--simulacro"]) == 0
    assert not salida.exists()
    assert "SIMULACRO" in capsys.readouterr().out


def test_sin_salida_el_consolidado_queda_en_la_carpeta_raiz(tmp_path):
    raiz = tmp_path / "actas"
    _acta(raiz / "RAD 160 DE 2025" / "a.xlsx", [FILA_1])
    assert mod.main([str(raiz)]) == 0
    assert len(list(raiz.glob("ACTAS_UNIDAS_*.xlsx"))) == 1


def test_una_segunda_corrida_no_se_come_su_propio_consolidado(tmp_path):
    """El consolidado queda en la misma carpeta: no puede entrar como acta."""
    raiz = tmp_path / "actas"
    _acta(raiz / "RAD 160 DE 2025" / "a.xlsx", [FILA_1, FILA_2])
    assert mod.main([str(raiz)]) == 0
    assert mod.main([str(raiz)]) == 0
    salida = next(iter(raiz.glob("ACTAS_UNIDAS_*.xlsx")))
    hoja = _abrir(salida)["ACTAS"]
    assert [hoja.cell(f, 3).value for f in (5, 6)] == [5, 6]
    assert hoja.cell(7, 1).value is None  # no se duplicó


def test_carpeta_sin_excel_avisa_y_no_revienta(tmp_path, capsys):
    raiz = tmp_path / "vacia"
    raiz.mkdir()
    assert mod.main([str(raiz)]) == 1
    assert "No se encontró ningún Excel" in capsys.readouterr().out


def test_ruta_inexistente_devuelve_error(tmp_path):
    assert mod.main([str(tmp_path / "no_existe")]) == 2


def test_las_actas_quedan_por_ano_y_numero_de_radicado(tmp_path):
    """Alfabético pondría `RAD 1024` antes que `RAD 105`: no es como se lee."""
    raiz = tmp_path / "130 actas"
    for carpeta in ("RAD 1024 DE 2025", "RAD 105 DE 2025", "RAD 1098 DE 2024", "RAD 4186 DE2025"):
        _acta(raiz / carpeta / "a.xlsx", [FILA_1])
    salida = _salida(tmp_path)

    assert mod.main([str(raiz), "--salida", str(salida)]) == 0
    origen = [f[0] for f in _abrir(salida)["ORIGEN"].iter_rows(min_row=2, values_only=True)]
    assert origen == ["RAD 1098 DE 2024", "RAD 105 DE 2025", "RAD 1024 DE 2025", "RAD 4186 DE2025"]
