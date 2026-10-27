"""El diagnóstico de los soportes de un lote del Dispensario (P-117, 27-10-2026).

Qué pasó: el lote del 26-10 (80 facturas) corrió con --sin-cargue y el paso 3b
no halló ningún soporte que nombra la respuesta. 70 facturas salieron «SIN
SOPORTE EN Y:» (la sospecha, sin comprobar: se radicaron en octubre y esa
carpeta no está en la lista; el indexador salta en silencio la carpeta que no
existe), y en HUS0000561312, con 10 PDF, tampoco se halló nada. Antes de
cambiar la búsqueda hay que medir por qué (mandamiento 2).

Lo que se prueba:
- el bot dice qué carpetas de la lista no existen y deja
  `soportes_por_factura_<GI>.json` con los PDF de cada factura del lote;
- `diagnosticar_soportes.py` mide, sin recorrer Y:, qué PDF hay, cuántas páginas
  tienen texto, en qué páginas están los títulos y el CUPS, y por qué la
  búsqueda de hoy no halla el soporte;
- un PDF escaneado (sin texto) se dice como tal;
- si falta el JSON (lote corrido antes de este cambio), lo dice en claro;
- PRIVACIDAD: nada del texto de una página sale al Excel ni a la pantalla.
"""

from __future__ import annotations

import ast
import json
import subprocess
import sys
from pathlib import Path

import pytest
from openpyxl import Workbook, load_workbook

RAIZ = Path(__file__).resolve().parents[2]
CARPETA = RAIZ / "tools" / "glosas_dispensario"
sys.path.insert(0, str(CARPETA))

import bot_lote_dispensario as bot  # noqa: E402
import diagnosticar_soportes as diag  # noqa: E402

GI = "GI-PRUEBA-DIAG"


def _pdf(carpeta: Path, nombre: str, paginas: list[str]) -> Path:
    """Un PDF de prueba; una página con texto vacío queda sin capa de texto."""
    import pymupdf

    carpeta.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()
    for texto in paginas:
        pagina = doc.new_page()
        if texto:
            pagina.insert_text((50, 72), texto)
    ruta = carpeta / nombre
    doc.save(ruta)
    doc.close()
    return ruta


def _linea(factura: str, num: int, code: str, cups: str, tipo: str) -> dict:
    return dict(factura=factura, num=num, code=code, cups=cups, serv="X", tipo=tipo)


def _paquete(tmp_path: Path, lineas: list[dict], pdfs: dict[str, list[Path]], **extra) -> Path:
    """La carpeta del GI tal como la deja el bot del lote."""
    gi = tmp_path / GI
    gi.mkdir(exist_ok=True)
    (gi / f"dump_{GI}.json").write_text(json.dumps(lineas), encoding="utf-8")
    facturas = sorted({d["factura"] for d in lineas})
    datos = {
        "rutas_recorridas": extra.get("recorridas", [str(tmp_path / "Y")]),
        "rutas_que_no_existen": extra.get("no_existen", []),
        "facturas": {f: [str(p) for p in pdfs.get(f, [])] for f in facturas},
        "sin_soporte": [f for f in facturas if not pdfs.get(f)],
    }
    (gi / f"soportes_por_factura_{GI}.json").write_text(json.dumps(datos), encoding="utf-8")
    return gi


def _hoja(ruta: Path, nombre: str) -> list[tuple]:
    return list(load_workbook(ruta)[nombre].iter_rows(min_row=2, values_only=True))


def _todo_el_texto(ruta: Path) -> str:
    wb = load_workbook(ruta)
    return " ".join(
        str(v) for ws in wb.worksheets for fila in ws.iter_rows(values_only=True) for v in fila
    )


# ─── El bot: qué carpetas no existen y qué PDF tiene cada factura ───────────


def test_dice_que_carpetas_de_la_lista_no_existen(tmp_path):
    hay = tmp_path / "9.SEPTIEMBRE - SOPORTES RADICACION"
    hay.mkdir()
    no_hay = str(tmp_path / "10. OCTUBRE - SOPORTES RADICACION")
    archivo = tmp_path / "suelto.pdf"
    archivo.write_bytes(b"%PDF")
    assert bot.rutas_que_no_existen([str(hay), no_hay, str(archivo)]) == [no_hay, str(archivo)]
    assert bot.rutas_que_no_existen([]) == []


def test_el_json_lleva_solo_las_facturas_del_lote_en_el_orden_del_indice(tmp_path):
    fev, hev = tmp_path / "FEV_1_HUS552002.pdf", tmp_path / "HEV_1_HUS552002.pdf"
    indice = {"552002": [fev, hev], "999999": [tmp_path / "otra.pdf"]}
    datos = bot.soportes_por_factura(
        indice, ["HUS0000552002", "HUS0000564260"], ["Y:\\SEP", "Y:\\OCT"], ["Y:\\OCT"]
    )
    assert datos == {
        "rutas_recorridas": ["Y:\\SEP"],
        "rutas_que_no_existen": ["Y:\\OCT"],
        "rutas_que_no_se_pudieron_recorrer": [],
        "carpetas_fuera_de_la_lista": [],
        "subcarpetas_sin_leer": {},
        "facturas": {"HUS0000552002": [str(fev), str(hev)], "HUS0000564260": []},
        "sin_soporte": ["HUS0000564260"],
    }


COLS = [
    "EstadoCxCObjecion",
    "TipoObjecionTramite",
    "FacturaCartera.PlanBeneficio.Contrato.Entidad.NombreEntidad",
    "FacturaCartera.Factura",
    "FacturaCartera.Fecha",
    "ListadoConceptos.ConceptoObjecion.Codigo",
    "ListadoConceptos.ServicioProductoFactura.Codigo",
    "ListadoConceptos.ServicioProductoFactura.Descripcion",
    "ListadoConceptos.ValorObjecion",
    "ValorObjecion",
    "ListadoConceptos.Observaciones",
]


def test_el_bot_avisa_lo_que_no_existe_y_deja_el_json(tmp_path, monkeypatch, capsys):
    """El bot completo con --sin-cargue: una carpeta de la lista no existe, una
    factura tiene PDF en la que sí y la otra no tiene nada."""
    ent = "DISPENSARIO MEDICO BUCARAMANGA MEBUG"
    src = tmp_path / "export.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "I"
    ws.append(COLS)
    for fac in ("HUS0000552002", "HUS0000564260"):
        ws.append(["Glosa_Inicial", "Administrativo", ent, fac, "2026-09-21", "SO0101",
                   "903841", "GLUCOSA", 9000, 9000, "SO0101 NO SE ANEXA SOPORTE$9000"])  # fmt: skip
    wb.save(src)
    y = tmp_path / "Y" / "9.SEPTIEMBRE - SOPORTES RADICACION"
    carpeta_fac = y / "DISPENSARIO" / "LILIANA" / "ENV-1-OK" / "HUS552002"
    fev = _pdf(carpeta_fac, "FEV_900006037_HUS552002.pdf", ["FACTURA ELECTRONICA 903841"])
    no_hay = str(tmp_path / "Y" / "10. OCTUBRE - SOPORTES RADICACION")

    monkeypatch.setattr(bot, "asegurar_dependencias", lambda: None)
    argv = ["bot_lote_dispensario.py", "--excel", str(src), "--gi", GI, "--base", str(tmp_path)]
    argv += ["--sin-cargue", "--rutas-soportes", str(y), no_hay]
    argv += ["--tarifario-servicios", str(tmp_path / "no.xlsx")]
    argv += ["--tarifario-medicamentos", str(tmp_path / "no.xlsx")]
    monkeypatch.setattr(sys, "argv", argv)
    assert bot.main() == 0

    salida = capsys.readouterr().out
    assert f"      (no existe: {no_hay})" in salida
    datos = json.loads(
        (tmp_path / GI / f"soportes_por_factura_{GI}.json").read_text(encoding="utf-8")
    )
    assert datos == {
        "rutas_recorridas": [str(y)],
        "rutas_que_no_existen": [no_hay],
        "rutas_que_no_se_pudieron_recorrer": [],
        "carpetas_fuera_de_la_lista": [],
        "subcarpetas_sin_leer": {},
        "facturas": {"HUS0000552002": [str(fev)], "HUS0000564260": []},
        "sin_soporte": ["HUS0000564260"],
    }


# ─── El diagnóstico ──────────────────────────────────────────────────────────


def test_el_catalogo_de_codigos_es_el_mismo_de_radicar_facturacion():
    """La copia del mapa no se puede separar del original (se lee sin importarlo)."""
    arbol = ast.parse((RAIZ / "tools" / "radicar_facturacion.py").read_text(encoding="utf-8"))
    original = next(
        ast.literal_eval(n.value)
        for n in arbol.body
        if isinstance(n, ast.AnnAssign) and getattr(n.target, "id", "") == "CODIGOS_SOPORTE"
    )
    assert diag.CODIGOS_SOPORTE == original


@pytest.mark.parametrize(
    "nombre, codigo",
    [
        ("HEV_900006037_HUS552002.pdf", "HEV"),
        ("fev_900006037_HUS552002.pdf", "FEV"),
        ("OPF_1.pdf", "OPF"),
        ("XYZ_1.pdf", ""),
        ("HUS552002.pdf", ""),
    ],
)
def test_el_codigo_sale_del_prefijo_del_nombre(nombre, codigo):
    assert diag.codigo_del_prefijo(nombre) == codigo


def test_los_digitos_iniciales_del_cups():
    assert diag.digitos_iniciales("890275H") == "890275"
    assert diag.digitos_iniciales("224249-2") == "224249"
    assert diag.digitos_iniciales("903841") == ""
    assert diag.digitos_iniciales("") == ""


def _lote_de_prueba(tmp_path: Path) -> Path:
    y = tmp_path / "Y" / "HUS552002"
    hev = _pdf(
        y,
        "HEV_900006037_HUS552002.pdf",
        # Cada página con el membrete, como las reales: una página con menos de
        # 30 letras cuenta como escaneada (revisión del 27-10).
        [
            f"{t} - HOSPITAL UNIVERSITARIO DE SANTANDER"
            for t in (
                "NOTA DE INGRESO",
                "ORDEN MEDICA 903841 GLUCOSA",
                "DESCRIPCION QUIRURGICA 471102",
                "KARDEX",
            )
        ],
    )
    epi = _pdf(y, "EPI_900006037_HUS552002.pdf", [""])  # escaneado
    lineas = [
        _linea("HUS0000552002", 1, "FA1905", "903841", "MISCODIFICACION"),
        _linea("HUS0000552002", 2, "SO0101", "903841", "SOPORTE"),
        _linea("HUS0000552002", 3, "TA0801", "890275H", "TARIFA"),
        _linea("HUS0000552003", 1, "SO0101", "903841", "SOPORTE"),
        _linea("HUS0000552004", 1, "SO0601", "FMO1", "FACTURA DE COMPRA (X) -> MATERIALES"),
        _linea("HUS0000552005", 1, "TA0201", "890201", "TARIFA"),
    ]
    return _paquete(tmp_path, lineas, {"HUS0000552002": [hev, epi]})


def test_el_diagnostico_mide_archivos_titulos_cups_y_palabras(tmp_path, capsys):
    gi = _lote_de_prueba(tmp_path)
    assert diag.main(["--gi-carpeta", str(gi)]) == 0
    salida = capsys.readouterr().out
    excel = gi / f"DIAGNOSTICO_SOPORTES_{GI}.xlsx"
    assert excel.is_file() and str(excel) in salida

    # Por defecto, solo las facturas con glosas que nombran soportes.
    assert "1/3 HUS0000552002: 2 PDF, 1 con texto" in salida
    assert "2/3 HUS0000552003: 0 PDF, 0 con texto" in salida
    assert "3/3 HUS0000552004" in salida and "HUS0000552005" not in salida

    archivos = _hoja(excel, "ARCHIVOS")
    assert archivos[0][:4] == ("HUS0000552002", 1, "HEV_900006037_HUS552002.pdf", "HEV")
    assert archivos[0][5:] == (diag.CON_TEXTO, 4, 4)
    assert archivos[1][3] == "EPI" and archivos[1][5:] == (diag.SIN_TEXTO, 1, 0)

    documentos = {r[2]: r for r in _hoja(excel, "DOCUMENTOS")}
    assert documentos["LA ORDEN MÉDICA"][3:] == ("2", "ORDEN MEDICA", 1)
    assert documentos["LA DESCRIPCIÓN QUIRÚRGICA"][3:5] == ("3", "DESCRIPCION QUIRURGICA")
    assert documentos["EL REGISTRO DE ADMINISTRACIÓN"][3:5] == ("4", "KARDEX")
    assert "EL REPORTE DE RESULTADO" not in documentos

    lineas = {(r[1], r[5]): r for r in _hoja(excel, "LINEAS") if r[0] == "HUS0000552002"}
    assert lineas[(1, "HEV_900006037_HUS552002.pdf")][6:8] == ("2", 1)
    assert lineas[(3, "HEV_900006037_HUS552002.pdf")][4] == "890275H"
    # Una celda vacía vuelve de openpyxl como None.
    assert lineas[(3, "HEV_900006037_HUS552002.pdf")][7:] == (0, "890275", None, 0)
    assert not any(r[5].startswith("EPI") for r in _hoja(excel, "LINEAS"))  # sin texto

    palabras = {(r[1], r[2]): r[3] for r in _hoja(excel, "PALABRAS")}
    assert palabras[("HEV_900006037_HUS552002.pdf", "KARDEX")] == 1
    assert palabras[("HEV_900006037_HUS552002.pdf", "INGRESO")] == 1
    assert palabras[("HEV_900006037_HUS552002.pdf", "EPICRISIS")] == 0

    resumen = {(r[0], r[1]): r for r in _hoja(excel, "RESUMEN")}
    assert set(resumen) == {
        ("HUS0000552002", 1),
        ("HUS0000552002", 2),
        ("HUS0000552003", 1),
        ("HUS0000552004", 1),
    }
    miscod = resumen[("HUS0000552002", 1)]
    assert miscod[9].startswith("LA ORDEN MÉDICA: HEV_900006037_HUS552002.pdf p. 2")
    # Una de las 5 páginas no tiene texto: no se culpa a los títulos (revisión del 27-10).
    assert "EL REPORTE DE RESULTADO: ningún PDF con texto trae" in miscod[10]
    assert "1 de 5 páginas no tienen texto" in miscod[10]
    soporte = resumen[("HUS0000552002", 2)]
    assert soporte[6] == "SÍ" and soporte[9] == "nada"
    assert "ninguna de esas páginas nombra el CUPS 903841" in soporte[10]
    assert (
        "LA DESCRIPCIÓN QUIRÚRGICA: el título está (HEV_900006037_HUS552002.pdf p. 3)"
        in (soporte[10])
    )
    assert "no tiene PDF" in resumen[("HUS0000552003", 1)][10]
    assert resumen[("HUS0000552004", 1)][3] == "MATERIALES"


def test_lo_que_halla_el_diagnostico_es_lo_que_halla_el_bot(tmp_path):
    """El RESUMEN repite la búsqueda del paso 3b con los mismos PDF y en el mismo
    orden: si dice «nada», el bot tampoco halló nada."""
    gi = _lote_de_prueba(tmp_path)
    datos = json.loads((gi / f"soportes_por_factura_{GI}.json").read_text(encoding="utf-8"))
    rutas = [Path(p) for p in datos["facturas"]["HUS0000552002"]]
    import ubicar_pruebas as up

    esperado = up.ubicar_pruebas("MISCODIFICACION", up.leer_pdfs(rutas), "903841")
    r = diag.diagnosticar_factura(
        "HUS0000552002",
        datos["facturas"]["HUS0000552002"],
        [_linea("HUS0000552002", 1, "FA1905", "903841", "MISCODIFICACION")],
    )
    assert r["filas"]["RESUMEN"][0][9] == diag._halla_hoy(esperado)
    assert (r["invocan"], r["resueltas"]) == (1, 1)


def test_con_facturas_mira_solo_esas_y_acepta_el_numero_corto(tmp_path, capsys):
    gi = _lote_de_prueba(tmp_path)
    assert diag.main(["--gi-carpeta", str(gi), "--facturas", "552003", "HUS0000999999"]) == 0
    salida = capsys.readouterr().out
    assert "1/1 HUS0000552003: 0 PDF" in salida
    assert "HUS0000999999 no está en el lote" in salida
    excel = gi / f"DIAGNOSTICO_SOPORTES_{GI}.xlsx"
    assert {r[0] for r in _hoja(excel, "RESUMEN")} == {"HUS0000552003"}


def test_un_pdf_sin_texto_se_dice_escaneado(tmp_path, capsys):
    y = tmp_path / "Y"
    scan = _pdf(y, "HEV_900006037_HUS561312.pdf", ["", "", ""])
    gi = _paquete(
        tmp_path,
        [_linea("HUS0000561312", 1, "FA1905", "903841", "MISCODIFICACION")],
        {"HUS0000561312": [scan]},
    )
    assert diag.main(["--gi-carpeta", str(gi)]) == 0
    assert "1/1 HUS0000561312: 1 PDF, 0 con texto" in capsys.readouterr().out
    excel = gi / f"DIAGNOSTICO_SOPORTES_{GI}.xlsx"
    assert _hoja(excel, "ARCHIVOS")[0][5:] == (diag.SIN_TEXTO, 3, 0)
    assert "escaneados" in _hoja(excel, "RESUMEN")[0][10]
    assert _hoja(excel, "DOCUMENTOS") == [] and _hoja(excel, "PALABRAS") == []


def test_un_pdf_que_ya_no_esta_se_dice_sin_inventar(tmp_path):
    gi = _paquete(
        tmp_path,
        [_linea("HUS0000561312", 1, "FA1905", "903841", "MISCODIFICACION")],
        {"HUS0000561312": [tmp_path / "Y" / "no_esta.pdf"]},
    )
    assert diag.main(["--gi-carpeta", str(gi)]) == 0
    excel = gi / f"DIAGNOSTICO_SOPORTES_{GI}.xlsx"
    assert _hoja(excel, "ARCHIVOS")[0][5:] == (diag.NO_ESTA, None, None)


def test_si_falta_el_json_del_bot_lo_dice_y_no_recorre_nada(tmp_path, capsys):
    gi = tmp_path / GI
    gi.mkdir()
    (gi / f"dump_{GI}.json").write_text(
        json.dumps([_linea("HUS0000561312", 1, "FA1905", "903841", "MISCODIFICACION")]),
        encoding="utf-8",
    )
    assert diag.main(["--gi-carpeta", str(gi)]) == 1
    salida = capsys.readouterr().out
    assert f"soportes_por_factura_{GI}.json" in salida and "--sin-cargue" in salida
    assert not (gi / f"DIAGNOSTICO_SOPORTES_{GI}.xlsx").exists()


def test_si_falta_el_dump_o_la_carpeta_lo_dice(tmp_path, capsys):
    assert diag.main(["--gi-carpeta", str(tmp_path / "NO-EXISTE")]) == 1
    assert "No encuentro la carpeta" in capsys.readouterr().out
    gi = tmp_path / GI
    gi.mkdir()
    assert diag.main(["--gi-carpeta", str(gi)]) == 1
    assert f"dump_{GI}.json" in capsys.readouterr().out


def test_privacidad_nada_del_texto_de_la_pagina_sale(tmp_path, capsys):
    y = tmp_path / "Y"
    hev = _pdf(
        y,
        "HEV_900006037_HUS552002.pdf",
        ["PACIENTE: JUAN PEREZ GOMEZ - ORDEN MEDICA 903841", "DESCRIPCION QUIRURGICA"],
    )
    gi = _paquete(
        tmp_path,
        [
            _linea("HUS0000552002", 1, "FA1905", "903841", "MISCODIFICACION"),
            _linea("HUS0000552002", 2, "SO0101", "903841", "SOPORTE"),
        ],
        {"HUS0000552002": [hev]},
    )
    assert diag.main(["--gi-carpeta", str(gi)]) == 0
    salida = capsys.readouterr().out
    texto = _todo_el_texto(gi / f"DIAGNOSTICO_SOPORTES_{GI}.xlsx")
    assert "ORDEN MEDICA" in texto  # el término buscado sí sale
    for dato in ("JUAN", "PEREZ", "GOMEZ"):
        assert dato not in texto and dato not in salida, dato


def test_corre_como_comando_desde_la_raiz(tmp_path):
    """Como lo corre el auditor: `py tools\\glosas_dispensario\\diagnosticar_soportes.py`."""
    gi = _lote_de_prueba(tmp_path)
    r = subprocess.run(
        [sys.executable, str(CARPETA / "diagnosticar_soportes.py"), "--gi-carpeta", str(gi)],
        capture_output=True,
        text=True,
        cwd=RAIZ,
    )
    assert r.returncode == 0, r.stderr
    assert "El detalle quedó en:" in r.stdout


# ─── La revisión en contra del 27-10 ─────────────────────────────────────────


def test_la_libreria_de_pdf_no_imprime_palabras_de_la_pagina(tmp_path, capfd):
    """Con una página mal escrita, MuPDF imprimía cada palabra que no entendía
    («MuPDF error: syntax error: unknown keyword: 'ZACARIAS'»): texto de la
    página, con nombres de pacientes, en la pantalla."""
    import pymupdf

    from app.services.ubicacion_soportes import paginas_planas

    doc = pymupdf.open()
    pagina = doc.new_page()
    pagina.insert_text((50, 72), "X")
    xref = pagina.get_contents()[0]
    doc.update_stream(
        xref, b"BT /helv 12 Tf 50 700 Td (DX: FRACTURA) TIBIA PACIENTE ZACARIAS) Tj ET"
    )
    datos = doc.tobytes()
    doc.close()
    # En un proceso nuevo los mensajes de MuPDF están prendidos; aquí otro
    # módulo pudo apagarlos antes, así que se prenden para probar de verdad.
    antes = pymupdf.TOOLS.mupdf_display_errors()
    pymupdf.TOOLS.mupdf_display_errors(True)
    try:
        capfd.readouterr()
        paginas_planas(datos)
        salida = capfd.readouterr()
    finally:
        pymupdf.TOOLS.mupdf_display_errors(antes)
    assert "ZACARIAS" not in salida.out + salida.err


def test_si_hay_paginas_escaneadas_no_culpa_a_los_titulos(tmp_path):
    y = tmp_path / "Y"
    fev = _pdf(y, "FEV_900006037_HUS561312.pdf", ["FACTURA ELECTRONICA DE VENTA 903841"])
    hev = _pdf(y, "HEV_900006037_HUS561312.pdf", ["", "", ""])
    lineas = [_linea("HUS0000561312", 1, "FA1905", "903841", "MISCODIFICACION")]
    gi = _paquete(tmp_path, lineas, {"HUS0000561312": [fev, hev]})
    assert diag.main(["--gi-carpeta", str(gi)]) == 0
    motivo = _hoja(gi / f"DIAGNOSTICO_SOPORTES_{GI}.xlsx", "RESUMEN")[0][10]
    assert "3 de 4 páginas no tienen texto" in motivo
    assert "ningún PDF trae" not in motivo


def test_dice_las_carpetas_de_y_que_no_estan_en_la_lista(tmp_path):
    y = tmp_path / "Y"
    sep = y / "9.SEPTIEMBRE - SOPORTES RADICACION"
    octu = y / "10. OCTUBRE 2026 - SOPORTES RADICACION"
    for c in (sep, octu, y / "contratos"):
        c.mkdir(parents=True)
    assert bot.carpetas_fuera_de_la_lista([str(sep)]) == [str(octu)]
    assert bot.carpetas_fuera_de_la_lista([str(sep), str(octu)]) == []


def test_la_lista_trae_la_carpeta_de_octubre():
    """Listado del PC, 27-10-2026 (G-10): ahí estaba la HUS0000565194."""
    assert r"Y:\10. OCTUBRE 2026 - SOPORTES RADICACION" in bot.RUTAS_SOPORTES_DEFECTO


def test_una_carpeta_que_no_se_pudo_recorrer_no_se_da_por_recorrida(tmp_path, monkeypatch):
    sep = tmp_path / "SEP"
    sep.mkdir()

    def walk(top, *a, onerror=None, **k):
        if onerror:
            onerror(OSError(59, "WinError 59", str(sep)))
        return iter(())

    monkeypatch.setattr(bot.os, "walk", walk)
    no_recorridas: list[str] = []
    assert bot.indexar_soportes([str(sep)], no_recorridas=no_recorridas) == {}
    assert no_recorridas == [str(sep)]
    datos = bot.soportes_por_factura({}, ["HUS1"], [str(sep)], [], no_recorridas=no_recorridas)
    assert datos["rutas_recorridas"] == []
    assert datos["rutas_que_no_se_pudieron_recorrer"] == [str(sep)]


def test_el_paso_3b_no_llama_con_texto_a_un_pdf_escaneado(tmp_path, capsys):
    sys.path.insert(0, str(CARPETA))
    import glosa_motor as gm

    hev = _pdf(tmp_path / "Y", "HEV_1_HUS552002.pdf", ["", ""])
    texto, tipo = gm.redactar("HUS0000552002", "SO0101", "903841", "GLUCOSA", 9000, "NO SE ANEXA")
    wb = Workbook()
    ws = wb.active
    ws.title = "Respuestas Glosa"
    ws.append(["Factura", "#", "Cód.", "S", "V", "A", "C", "Detalle"])
    ws.append(["HUS0000552002", 1, "SO0101", "x", 1, 0, "RE9901", texto])
    ruta = tmp_path / "r.xlsx"
    wb.save(ruta)
    lineas = [_linea("HUS0000552002", 1, "SO0101", "903841", tipo)]
    bot.poner_pruebas_en_excel(ruta, lineas, {"552002": [hev]})
    assert "1 PDF abiertos, 0 con texto" in capsys.readouterr().out


def test_una_factura_que_no_esta_en_el_json_es_de_otra_corrida(tmp_path, capsys):
    lineas = [_linea("HUS0000564260", 1, "SO0101", "903841", "SOPORTE")]
    gi = _paquete(tmp_path, lineas, {})
    datos = json.loads((gi / f"soportes_por_factura_{GI}.json").read_text(encoding="utf-8"))
    datos["facturas"] = {}
    (gi / f"soportes_por_factura_{GI}.json").write_text(json.dumps(datos), encoding="utf-8")
    assert diag.main(["--gi-carpeta", str(gi)]) == 0
    assert "otra corrida" in capsys.readouterr().out
    motivo = _hoja(gi / f"DIAGNOSTICO_SOPORTES_{GI}.xlsx", "RESUMEN")[0][10]
    assert "otra corrida" in motivo


def test_si_ninguna_factura_pedida_esta_lo_dice_asi(tmp_path, capsys):
    lineas = [_linea("HUS0000561312", 1, "SO0101", "903841", "SOPORTE")]
    gi = _paquete(tmp_path, lineas, {})
    assert diag.main(["--gi-carpeta", str(gi), "--facturas", "HUS000561321"]) == 1
    salida = capsys.readouterr().out
    assert "Ninguna de las facturas pedidas está en el lote" in salida
    assert "ninguna glosa del lote nombra soportes" not in salida


def test_sin_el_json_propone_otra_carpeta_para_no_reescribir_el_paquete(tmp_path, capsys):
    gi = tmp_path / GI
    gi.mkdir()
    (gi / f"dump_{GI}.json").write_text("[]", encoding="utf-8")
    assert diag.main(["--gi-carpeta", str(gi)]) == 1
    salida = capsys.readouterr().out
    assert "--base" in salida and "reescribe" in salida


def test_la_ruta_con_la_comilla_pegada_al_final_se_limpia(tmp_path):
    """PowerShell 5.1 con «"D:\\...\\GI\\"» entrega la ruta con la comilla al final."""
    lineas = [_linea("HUS0000561312", 1, "SO0101", "903841", "SOPORTE")]
    gi = _paquete(tmp_path, lineas, {})
    assert diag.main(["--gi-carpeta", str(gi) + '"']) == 0


def test_el_readme_no_trae_corchetes_en_el_comando():
    readme = (CARPETA / "README.md").read_text(encoding="utf-8")
    assert "[--facturas" not in readme


def test_el_diagnostico_dice_lo_mismo_que_el_paso_3b_del_bot(tmp_path):
    """Con el índice del bot y su paso 3b de verdad: un caso que halla (la
    orden médica con su CUPS) y otro que no (SOPORTE: el título está, pero la
    página no nombra el CUPS)."""
    sys.path.insert(0, str(CARPETA))
    import glosa_motor as gm

    raiz = tmp_path / "Y" / "9.SEPTIEMBRE - SOPORTES RADICACION" / "HUS552002"
    _pdf(
        raiz,
        "HEV_900006037_HUS552002.pdf",
        ["ORDEN MEDICA 903841", "DESCRIPCION QUIRURGICA 471102"],
    )
    indice = bot.indexar_soportes([str(tmp_path / "Y" / "9.SEPTIEMBRE - SOPORTES RADICACION")])
    t1, tipo1 = gm.redactar(
        "HUS0000552002", "FA1905", "903841", "GLUCOSA", 9000, "MALA CLASIFICACION CUPS"
    )
    t2, tipo2 = gm.redactar(
        "HUS0000552002", "SO0101", "903841", "GLUCOSA", 9000, "NO SE ANEXA SOPORTE"
    )
    wb = Workbook()
    ws = wb.active
    ws.title = "Respuestas Glosa"
    ws.append(["Factura", "#", "Cód.", "S", "V", "A", "C", "Detalle"])
    ws.append(["HUS0000552002", 1, "FA1905", "x", 1, 0, "RE9901", t1])
    ws.append(["HUS0000552002", 2, "SO0101", "x", 1, 0, "RE9901", t2])
    excel = tmp_path / "r.xlsx"
    wb.save(excel)
    lineas = [
        _linea("HUS0000552002", 1, "FA1905", "903841", tipo1),
        _linea("HUS0000552002", 2, "SO0101", "903841", tipo2),
    ]
    bot.poner_pruebas_en_excel(excel, lineas, indice)
    citados = {
        (r[1], r[3]): (r[4], r[5])
        for r in load_workbook(excel)["SOPORTES CITADOS"].iter_rows(min_row=2, values_only=True)
    }
    gi = tmp_path / GI
    gi.mkdir()
    (gi / f"dump_{GI}.json").write_text(json.dumps(lineas), encoding="utf-8")
    (gi / f"soportes_por_factura_{GI}.json").write_text(
        json.dumps(bot.soportes_por_factura(indice, ["HUS0000552002"], [], [])), encoding="utf-8"
    )
    assert diag.main(["--gi-carpeta", str(gi)]) == 0
    resumen = {r[1]: r[9] for r in _hoja(gi / f"DIAGNOSTICO_SOPORTES_{GI}.xlsx", "RESUMEN")}
    assert citados[(1, "LA ORDEN MÉDICA")] == ("HEV_900006037_HUS552002.pdf", 1)
    assert "LA ORDEN MÉDICA: HEV_900006037_HUS552002.pdf p. 1" in resumen[1]
    assert all(v == (None, None) for (num, _d), v in citados.items() if num == 2)
    assert resumen[2] == "nada"


# ─── Segunda revisión en contra del 27-10 ────────────────────────────────────


def test_la_lectura_ocr_del_paso_3_tampoco_imprime_palabras_de_la_pagina(tmp_path):
    """El paso 3 lee el FEV con OCR cuando no trae texto, y MuPDF imprimía las
    palabras de una página mal escrita antes de que el 3b las apagara. Se prueba
    en un proceso nuevo, como corre el bot en el PC: dentro de pytest otro módulo
    puede haber cambiado ya adónde van los mensajes de MuPDF."""
    guion = tmp_path / "ocr.py"
    guion.write_text(
        "import sys, types, pathlib, pymupdf\n"
        f"sys.path.insert(0, {str(CARPETA)!r})\n"
        "doc = pymupdf.open(); p = doc.new_page(); p.insert_text((50, 72), 'X')\n"
        "doc.update_stream(p.get_contents()[0], "
        "b'BT /helv 12 Tf 50 700 Td (DX) PACIENTE ZACARIAS) Tj ET')\n"
        f"ruta = pathlib.Path({str(tmp_path / 'FEV_1_HUS1.pdf')!r}); doc.save(ruta); doc.close()\n"
        "sys.modules['pytesseract'] = types.SimpleNamespace(image_to_string=lambda *a, **k: '')\n"
        "import extraer_factura_pdf as ext\n"
        "ext._con_ocr(ruta)\n",
        encoding="utf-8",
    )
    r = subprocess.run(
        [sys.executable, str(guion)], capture_output=True, text=True, cwd=RAIZ, timeout=120
    )
    assert r.returncode == 0, r.stderr
    assert "ZACARIAS" not in r.stdout + r.stderr


def test_una_subcarpeta_que_no_se_pudo_leer_se_dice(tmp_path, monkeypatch, capsys):
    """Desde Python 3.12, rglob se traga el error de una subcarpeta: la factura
    salía «sin soporte» sin ningún aviso."""
    import os

    sep = tmp_path / "SEP"
    (sep / "OK" / "HUS552002").mkdir(parents=True)
    _pdf(sep / "OK" / "HUS552002", "FEV_900006037_HUS552002.pdf", ["X"])
    real = os.walk

    def walk(top, *a, onerror=None, **k):
        for raiz, dirs, archivos in real(top, *a, onerror=onerror, **k):
            yield raiz, dirs, archivos
        if onerror:
            onerror(OSError(59, "red caída", str(sep / "MARTHA")))

    monkeypatch.setattr(bot.os, "walk", walk)
    sin_leer: dict = {}
    indice = bot.indexar_soportes([str(sep)], subcarpetas_sin_leer=sin_leer)
    assert "552002" in indice
    assert sin_leer == {str(sep): 1}
    assert "1 subcarpeta(s) no se pudieron leer" in capsys.readouterr().out


def test_rutas_extra_agrega_sin_reemplazar_la_lista(tmp_path):
    parser_args = bot._rutas_del_paso_3(["Y:\\SEP"], ["Y:\\OCT"])
    assert parser_args == ["Y:\\SEP", "Y:\\OCT"]
    assert bot._rutas_del_paso_3(["Y:\\SEP"], None) == ["Y:\\SEP"]


def test_el_aviso_de_carpeta_fuera_de_la_lista_dice_rutas_extra(tmp_path, monkeypatch, capsys):
    y = tmp_path / "Y"
    sep = y / "9.SEPTIEMBRE - SOPORTES RADICACION"
    octu = y / "10. OCTUBRE 2026 - SOPORTES RADICACION"
    for c in (sep, octu):
        c.mkdir(parents=True)
    assert bot.carpetas_fuera_de_la_lista([str(y)]) == []  # la raíz ya las recorre
    assert bot.carpetas_fuera_de_la_lista([str(sep)]) == [str(octu)]
    fuente = (CARPETA / "bot_lote_dispensario.py").read_text(encoding="utf-8")
    assert "agréguela con --rutas-extra" in fuente
    assert "agréguela con --rutas-soportes" not in fuente


def test_un_pdf_que_no_se_leyo_no_deja_culpar_a_los_titulos(tmp_path):
    y = tmp_path / "Y"
    fev = _pdf(y, "FEV_900006037_HUS561312.pdf", ["FACTURA ELECTRONICA DE VENTA 903841 " * 3])
    hev = y / "HEV_900006037_HUS561312.pdf"  # está en el JSON, pero ya no en la ruta
    lineas = [_linea("HUS0000561312", 1, "FA1905", "903841", "MISCODIFICACION")]
    gi = _paquete(tmp_path, lineas, {"HUS0000561312": [fev, hev]})
    assert diag.main(["--gi-carpeta", str(gi)]) == 0
    motivo = _hoja(gi / f"DIAGNOSTICO_SOPORTES_{GI}.xlsx", "RESUMEN")[0][10]
    assert "1 PDF no se pudo leer" in motivo
    assert "ningún PDF trae" not in motivo


def test_una_pagina_escaneada_con_solo_un_pie_cuenta_como_sin_texto(tmp_path):
    y = tmp_path / "Y"
    hev = _pdf(y, "HEV_900006037_HUS561312.pdf", ["Pag. 1", "Pag. 2", "Pag. 3"])
    lineas = [_linea("HUS0000561312", 1, "FA1905", "903841", "MISCODIFICACION")]
    gi = _paquete(tmp_path, lineas, {"HUS0000561312": [hev]})
    assert diag.main(["--gi-carpeta", str(gi)]) == 0
    archivo = _hoja(gi / f"DIAGNOSTICO_SOPORTES_{GI}.xlsx", "ARCHIVOS")[0]
    assert archivo[5].startswith("SIN TEXTO")


def test_la_factura_de_otra_corrida_no_se_cuenta_sin_pdf(tmp_path, capsys):
    y = tmp_path / "Y"
    fev = _pdf(y, "FEV_1_HUS0000561312.pdf", ["ORDEN MEDICA 903841"])
    lineas = [
        _linea("HUS0000561312", 1, "FA1905", "903841", "MISCODIFICACION"),
        _linea("HUS0000564260", 1, "FA1905", "903841", "MISCODIFICACION"),
    ]
    gi = _paquete(tmp_path, lineas, {"HUS0000561312": [fev]})
    datos = json.loads((gi / f"soportes_por_factura_{GI}.json").read_text(encoding="utf-8"))
    del datos["facturas"]["HUS0000564260"]
    (gi / f"soportes_por_factura_{GI}.json").write_text(json.dumps(datos), encoding="utf-8")
    assert diag.main(["--gi-carpeta", str(gi)]) == 0
    salida = capsys.readouterr().out
    assert "Facturas sin PDF: 0 de 2" in salida
    assert "de otra corrida: 1" in salida


def test_el_mensaje_sin_json_dice_que_carpeta_pasar(tmp_path, capsys):
    gi = tmp_path / GI
    gi.mkdir()
    (gi / f"dump_{GI}.json").write_text("[]", encoding="utf-8")
    assert diag.main(["--gi-carpeta", str(gi)]) == 1
    assert "la carpeta <base>\\<GI>" in capsys.readouterr().out


def test_lo_que_queda_pegado_a_la_ruta_se_avisa(tmp_path, capsys):
    lineas = [_linea("HUS0000561312", 1, "SO0101", "903841", "SOPORTE")]
    gi = _paquete(tmp_path, lineas, {})
    assert diag.main(["--gi-carpeta", str(gi) + '" --facturas HUS0000561312']) == 0
    assert "se ignoró" in capsys.readouterr().out


def test_el_readme_apunta_a_la_corrida_con_el_json():
    readme = (CARPETA / "README.md").read_text(encoding="utf-8")
    assert "REVISION_SOPORTES_26OCT_B" in readme


def test_el_diagnostico_cuenta_el_archivo_de_la_res_2284(tmp_path):
    """Segunda corrida del lote del 26-10: la descripción quirúrgica titula la
    página 1 del DQX y nombra el CUPS en la 3."""
    y = tmp_path / "Y"
    dqx = _pdf(
        y,
        "DQX_900006037_HUS568235.pdf",
        [
            "HISTORIA CLINICA - DESCRIPCION QUIRURGICA - CIRUJANO",
            "HISTORIA CLINICA - HALLAZGOS DEL PROCEDIMIENTO",
            "HISTORIA CLINICA - PROCEDIMIENTOS 772905 813104",
        ],
    )
    lineas = [
        _linea("HUS0000568235", 1, "SO5801", "772905", "SOPORTE"),
        _linea("HUS0000568235", 2, "SO5801", "999999", "SOPORTE"),
    ]
    gi = _paquete(tmp_path, lineas, {"HUS0000568235": [dqx]})
    assert diag.main(["--gi-carpeta", str(gi)]) == 0
    resumen = _hoja(gi / f"DIAGNOSTICO_SOPORTES_{GI}.xlsx", "RESUMEN")
    assert resumen[0][9] == (
        "LA DESCRIPCIÓN QUIRÚRGICA: DQX_900006037_HUS568235.pdf p. 3 "
        "(Archivo DQX de la Res. 2284/2023 y la página nombra el CUPS)"
    )
    assert not resumen[0][10]  # halló: no hay porqué (la celda vacía vuelve como None)
    assert resumen[1][9] == "nada"
    assert "DQX_900006037_HUS568235.pdf no nombra el CUPS" in resumen[1][10]


def test_el_porque_del_archivo_no_olvida_las_paginas_escaneadas(tmp_path):
    """Revisión en contra del 27-10: «ni lo nombra» de un DQX con una página sin
    texto culpaba al archivo cuando nadie pudo leer esa página."""
    y = tmp_path / "Y"
    dqx = _pdf(
        y,
        "DQX_900006037_HUS568235.pdf",
        [
            "HISTORIA CLINICA - DESCRIPCION QUIRURGICA - CIRUJANO",
            "HISTORIA CLINICA - HALLAZGOS DEL PROCEDIMIENTO",
            "",
        ],
    )
    lineas = [_linea("HUS0000568235", 1, "SO5801", "772905", "SOPORTE")]
    gi = _paquete(tmp_path, lineas, {"HUS0000568235": [dqx]})
    assert diag.main(["--gi-carpeta", str(gi)]) == 0
    motivo = _hoja(gi / f"DIAGNOSTICO_SOPORTES_{GI}.xlsx", "RESUMEN")[0][10]
    assert "DQX_900006037_HUS568235.pdf no nombra el CUPS" in motivo
    assert "1 de sus 3 páginas no tiene texto: puede estar ahí" in motivo


def test_el_porque_del_archivo_dice_si_el_cups_esta_en_la_hoja_de_gasto(tmp_path):
    y = tmp_path / "Y"
    dqx = _pdf(
        y,
        "DQX_900006037_HUS565790.pdf",
        [
            "HISTORIA CLINICA DESCRIPCION QUIRURGICA 471102 CIRUJANO",
            "HOJA DE GASTO SUTURAS Y GASAS DEL PROCEDIMIENTO",
            "FMQ1672 FMQ0540 TOTAL DE LOS INSUMOS USADOS",
        ],
    )
    lineas = [_linea("HUS0000565790", 22, "SO0601", "FMQ1672", "SOPORTE")]
    gi = _paquete(tmp_path, lineas, {"HUS0000565790": [dqx]})
    assert diag.main(["--gi-carpeta", str(gi)]) == 0
    motivo = _hoja(gi / f"DIAGNOSTICO_SOPORTES_{GI}.xlsx", "RESUMEN")[0][10]
    assert (
        "DQX_900006037_HUS565790.pdf lo nombra en p. 3, pero con el título de otro "
        "documento o dentro de la hoja de gasto"
    ) in motivo


@pytest.mark.parametrize("caso", ["pagina", "orden"])
def test_el_diagnostico_sigue_al_bot_en_la_pagina_y_en_el_orden(tmp_path, caso):
    """La prueba de equivalencia no detectaba que el diagnóstico perdiera el CUPS
    o cambiara el orden de los PDF (revisión del 27-10)."""
    sys.path.insert(0, str(CARPETA))
    import glosa_motor as gm

    raiz = tmp_path / "Y" / "SEP" / "HUS552002"
    if caso == "pagina":
        _pdf(raiz, "HEV_900006037_HUS552002.pdf", ["ORDEN MEDICA 890201", "ORDEN MEDICA 903841"])
    else:
        _pdf(raiz, "HEV_900006037_HUS552002.pdf", ["ORDEN MEDICA 890201"])
        _pdf(raiz, "OPF_900006037_HUS552002.pdf", ["ORDEN MEDICA 903841"])
    indice = bot.indexar_soportes([str(tmp_path / "Y" / "SEP")])
    texto, tipo = gm.redactar(
        "HUS0000552002", "FA1905", "903841", "GLUCOSA", 9000, "MALA CLASIFICACION CUPS"
    )
    wb = Workbook()
    ws = wb.active
    ws.title = "Respuestas Glosa"
    ws.append(["Factura", "#", "Cód.", "S", "V", "A", "C", "Detalle"])
    ws.append(["HUS0000552002", 1, "FA1905", "x", 1, 0, "RE9901", texto])
    excel = tmp_path / "r.xlsx"
    wb.save(excel)
    lineas = [_linea("HUS0000552002", 1, "FA1905", "903841", tipo)]
    bot.poner_pruebas_en_excel(excel, lineas, indice)
    citado = next(
        (r[4], r[5])
        for r in load_workbook(excel)["SOPORTES CITADOS"].iter_rows(min_row=2, values_only=True)
        if r[3] == "LA ORDEN MÉDICA"
    )
    gi = tmp_path / GI
    gi.mkdir()
    (gi / f"dump_{GI}.json").write_text(json.dumps(lineas), encoding="utf-8")
    (gi / f"soportes_por_factura_{GI}.json").write_text(
        json.dumps(bot.soportes_por_factura(indice, ["HUS0000552002"], [], [])), encoding="utf-8"
    )
    assert diag.main(["--gi-carpeta", str(gi)]) == 0
    halla = _hoja(gi / f"DIAGNOSTICO_SOPORTES_{GI}.xlsx", "RESUMEN")[0][9]
    assert f"LA ORDEN MÉDICA: {citado[0]} p. {citado[1]}" in halla
    esperado = (
        ("HEV_900006037_HUS552002.pdf", 2)
        if caso == "pagina"
        else ("OPF_900006037_HUS552002.pdf", 1)
    )
    assert citado == esperado
