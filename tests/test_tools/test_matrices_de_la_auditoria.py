"""Las cinco matrices de GC-05 y el Excel de factura por factura (auditoría Guane / Comparta,
17-12-2026).

La herramienta es `tools/auditoria_documental/matrices_de_la_auditoria.py`. No vuelve a leer
los orígenes: junta, factura por factura, los Excel que dejaron las demás herramientas.

Lo que se comprueba aquí, con las carpetas inventadas de las pruebas de las carpetas de
evidencia, pasadas por todas las herramientas (ninguna factura ni paciente de verdad):
- salen las cinco matrices en sus carpetas de GC-01 y el Excel de factura por factura en
  10_INFORMES_POR_FACTURA, cada una con su Léame y sus fuentes con la huella;
- la maestra trae una fila por reclamada, con su ID interno y lo de cada fuente;
- la de soportes y la de pruebas traen una por glosada, y «lo que falta» sale de los datos;
- la económica cuadra con el cruce por factura, y los hallazgos con sus facturas;
- el Excel de factura por factura tiene el formato del de SIIFA que mandó Yesid: RESUMEN con
  totales en fórmulas y una hoja por grupo, con lo que se evidenció en palabras;
- ningún nombre de paciente pasa a las matrices (GC-03), y las fuentes no se tocan (GC-02);
- del índice de las carpetas toma el más completo, no el de un piloto;
- sin una fuente, sigue y dice cuál falta; sin el cruce por factura, no sigue.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools" / "auditoria_documental"))
import carpetas_de_evidencia as ce  # noqa: E402
import glosadas_soportes as gs  # noqa: E402
import leer_soportes as ls  # noqa: E402
import matrices_de_la_auditoria as mt  # noqa: E402
import que_trae_el_origen as qo  # noqa: E402
import radicacion_comparta as rd  # noqa: E402
import relacionar as rl  # noqa: E402
import sellos_radicacion as sr  # noqa: E402
import subsanar_factura_por_factura as sb  # noqa: E402

from .test_carpetas_de_evidencia_auditoria import _ACTA  # noqa: E402
from .test_leer_soportes_auditoria import _png  # noqa: E402
from .test_que_trae_el_origen_auditoria import _con_el_nas, _correr as _leer  # noqa: E402
from .test_radicacion_comparta_auditoria import _CSV, _radicacion, _sin_nit, _zip  # noqa: E402
from .test_sellos_radicacion_auditoria import _NO_DEBE_SALIR, _libro  # noqa: E402

openpyxl = pytest.importorskip("openpyxl")
pytest.importorskip("pymupdf")


@pytest.fixture
def ocr(monkeypatch):
    """El OCR de mentira de las pruebas de la lectura."""

    def falso(pagina, tessdata, dpi=300):
        return json.loads(pagina.parent.metadata.get("keywords") or "{}").get(
            str(pagina.number + 1), ""
        )

    monkeypatch.setattr(ls, "ocr_de_la_pagina", falso)


@pytest.fixture
def todo(tmp_path, ocr):
    """El caso inventado de las carpetas de evidencia (la acreencia, el recurso y el NAS en el
    origen 3, con el acta que nombra la 150000, la imagen de su autorización, un PDF vacío y
    las hojas de radicación de las pruebas del cruce), pasado por la lectura, el bloque 3, el
    cruce por factura, las glosadas, los sellos y la radicación (con el libro de conciliación),
    el NAS con su Excel y las carpetas de evidencia."""
    destino, tessdata, _nas = _con_el_nas(
        tmp_path,
        {
            "ACTA_ENTREGA_CUENTAS.pdf": _ACTA,
            "AUTORIZACION 150000.png": _png(),
            "150000 vacio.pdf": b"",
            "RADICACION_IPS_2021.xlsx": _radicacion(),
            "RADICADAS_SIN_NIT.xlsx": _sin_nit(),
            "radicacion_2021.zip": _zip({"radicacion_2021.csv": _CSV}),
        },
    )
    assert _leer(destino, tessdata, "--demas") == 0
    assert qo.main(["--destino", str(destino), "--procesos", "1"]) == 0
    libro = _libro(
        tmp_path / "CONCILIACION GUANE.xlsx",
        [(150000, "30/09/2021", ""), (139632, "10/03/2020", "DEVOLUCION")],
    )
    assert rl.main(["--destino", str(destino)]) == 0
    assert gs.main(["--destino", str(destino)]) == 0
    assert sr.main(["--destino", str(destino), "--conciliacion", str(libro)]) == 0
    assert rd.main(["--destino", str(destino), "--conciliacion", str(libro)]) == 0
    assert ce.main(["--destino", str(destino), "--conciliacion", str(libro)]) == 0
    return destino


def _correr(destino: Path) -> tuple[int, str]:
    codigo = mt.main(["--destino", str(destino)])
    r = sorted((destino / "00_CONTROL_Y_BITACORA").glob("RESUMEN_PARA_EL_CHAT_MATRICES_*.txt"))
    return codigo, (r[-1].read_text(encoding="utf-8") if r else "")


def _excel(destino: Path, clave: str) -> Path:
    carpeta, nombre = mt.MATRICES[clave]
    hay = sorted((destino / carpeta).glob(f"{nombre}_*.xlsx"))
    assert hay, f"no salió {nombre}"
    return hay[-1]


def _hoja(ruta: Path, hoja: str, fila_de_titulos: int = 1) -> list[dict]:
    wb = openpyxl.load_workbook(ruta, read_only=True)
    filas = list(wb[hoja].iter_rows(values_only=True))
    wb.close()
    titulos = filas[fila_de_titulos - 1]
    return [dict(zip(titulos, f)) for f in filas[fila_de_titulos:]]


def _de(filas: list[dict], factura: str, columna: str = "factura") -> dict:
    return next(f for f in filas if str(f[columna]) == factura)


def test_salen_las_cinco_matrices_y_el_de_factura_por_factura(todo):
    codigo, resumen = _correr(todo)
    assert codigo == 0
    for clave, (carpeta, nombre) in mt.MATRICES.items():
        ruta = _excel(todo, clave)
        assert ruta.parent == todo / carpeta
        wb = openpyxl.load_workbook(ruta, read_only=True)
        hojas = wb.sheetnames
        wb.close()
        if clave == "evidencia":
            assert hojas[0] == "RESUMEN"
            continue
        if clave == "subsanar":
            assert hojas[:2] == ["INICIO", "0_TODAS"] and hojas[-1] == "FUENTES"
            continue
        assert hojas[0] == "Léame" and hojas[-1] == "Fuentes"
        fuentes = {f["fuente"]: f for f in _hoja(ruta, "Fuentes")}
        assert set(fuentes) == set(mt.FUENTES)
        for f in fuentes.values():
            assert f["archivo"] != "NO ESTÁ" and len(f["huella SHA-256"]) == 64
    assert "LO QUE SE ENTREGA" in resumen
    assert "MATRIZ_MAESTRA_FACTURAS_" in resumen and "EVIDENCIA_FACTURA_POR_FACTURA_" in resumen
    assert "SUBSANAR_FACTURA_POR_FACTURA_" in resumen and "LO QUE SE PUEDE SUBSANAR" in resumen
    assert "NO ESTÁ" not in resumen
    bitacora = (todo / "00_CONTROL_Y_BITACORA" / "BITACORA_PROCESAMIENTO.md").read_text(
        encoding="utf-8"
    )
    assert "Matrices de la auditoría" in bitacora
    copias = list((todo / "13_HERRAMIENTAS_Y_SCRIPTS").glob("matrices_de_la_auditoria_*.py"))
    assert copias
    assert list((todo / "13_HERRAMIENTAS_Y_SCRIPTS").glob("subsanar_factura_por_factura_*.py"))


def test_la_maestra_trae_cada_reclamada_con_su_id_y_lo_de_cada_fuente(todo):
    assert _correr(todo)[0] == 0
    filas = _hoja(_excel(todo, "maestra"), "Facturas")
    relacion = _hoja(
        sorted((todo / mt.CRUCE).glob("RELACION_FACTURA_SOPORTE_*.xlsx"))[-1], "Facturas"
    )
    assert [f["factura"] for f in filas] == [r["factura"] for r in relacion]
    assert [f["ID"] for f in filas] == [f"F-{k:04d}" for k in range(1, len(filas) + 1)]
    f = _de(filas, "150000")
    assert f["glosa 8.1"] == "sí"
    assert f["grupo por el PDF de la acreencia"] == "D. sin PDF con su número"
    assert f["radicación según las hojas de Comparta"] == rd.RADICADA
    assert f["fecha de radicación de Comparta (la primera)"] == "24/09/2021"
    assert f["consecutivo de radicación"] == "1001 · 1007"
    assert f["ESCANER frente a la radicación"] == "la misma fecha"
    assert f["lo que hay en el NAS"].startswith("su PDF")
    assert f["carpeta de evidencia"].endswith("150000")
    assert f["PDF con su número en el NAS de Comparta (origen 3)"] == 1
    assert f["PDF con su número en la acreencia (origen 2)"] == 0
    f = _de(filas, "139632")
    assert f["grupo por el PDF de la acreencia"] == "A. con soportes de la atención"
    assert f["radicación según las hojas de Comparta"] == rd.SOLO_SIN_NIT
    assert f["sello de recibido"] == "SIN SELLO EN EL TEXTO"
    f = _de(filas, "CGU-183132")
    assert f["glosa 8.1"] == "no" and f["grupo por el PDF de la acreencia"] in (None, "")
    assert f["radicación según las hojas de Comparta"] == rd.RADICADA


def test_soportes_y_pruebas_traen_una_por_glosada_y_lo_que_falta(todo):
    assert _correr(todo)[0] == 0
    soportes = _hoja(_excel(todo, "soportes"), "Glosadas")
    assert sorted(f["factura"] for f in soportes) == ["139632", "150000"]
    f = _de(soportes, "139632")
    assert "historia clínica" in f["PDF de la acreencia: qué trae y en qué página (preliminar)"]
    assert f["carpeta de evidencia: trae registros clínicos"] == "sí"
    assert f["lo que pide el Anexo Técnico 5 para el servicio"] == mt.SIN_CALIFICAR
    assert f["revisión a mano (la llena el auditor)"] in (None, "")
    pruebas = _hoja(_excel(todo, "pruebas"), "Pruebas_por_glosada")
    f = _de(pruebas, "139632")
    assert f["lo que falta"] == "la radicación con el NIT de la Clínica en las hojas de Comparta"
    f = _de(pruebas, "150000")
    assert f["lo que falta"] == "los soportes de la atención en el PDF de la acreencia"
    assert f["2. la radicación: lo que dicen las hojas de Comparta"] == rd.RADICADA
    assert "RADICACION" in f["2. la radicación: dónde consta (hasta 3)"]
    expediente = _hoja(_excel(todo, "pruebas"), "Expediente")
    assert expediente == []  # el caso inventado no trae el índice de SAMAI


def test_la_economica_cuadra_con_el_cruce_por_factura(todo):
    assert _correr(todo)[0] == 0
    ruta = _excel(todo, "economica")
    relacion = _hoja(
        sorted((todo / mt.CRUCE).glob("RELACION_FACTURA_SOPORTE_*.xlsx"))[-1], "Facturas"
    )
    cuadro = {f["parte"]: f for f in _hoja(ruta, "Cuadro")}
    total = cuadro["total"]
    assert total["facturas"] == len(relacion)
    assert total["valor reclamado"] == sum(r["valor reclamado"] for r in relacion)
    assert total["valor de la factura"] == sum(r["valor de la factura"] for r in relacion)
    assert cuadro["con la glosa 8.1"]["facturas"] == 2
    assert (
        cuadro["con la glosa 8.1"]["valor reclamado"] + cuadro["sin la 8.1"]["valor reclamado"]
        == total["valor reclamado"]
    )
    por_factura = _hoja(ruta, "Por_factura")
    f = _de(por_factura, "139700")
    assert f["reclamado menos en juego"] == f["valor reclamado"] - f["en juego"] > 0
    assert "se reclamó más que el saldo que registra Comparta" in f["qué revisar"]
    distintas = _hoja(ruta, "Glosado_y_reclamado")
    assert all(d["glosado menos reclamado"] for d in distintas)
    assert {d["factura"] for d in distintas} == {
        p["factura"] for p in por_factura if p["glosado menos reclamado"]
    }
    por_grupo = {
        f["grupo por el PDF de la acreencia"]: f for f in _hoja(ruta, "Glosadas_por_grupo")
    }
    assert por_grupo["D. sin PDF con su número"]["radicadas por Comparta"] == 1
    assert (
        por_grupo["A. con soportes de la atención"]["sin radicación con el NIT de la Clínica"] == 1
    )


def test_los_hallazgos_con_sus_facturas(todo):
    assert _correr(todo)[0] == 0
    ruta = _excel(todo, "hallazgos")
    hallados = {h["hallazgo"]: h for h in _hoja(ruta, "Hallazgos")}
    assert set(hallados) == {f"H{k:02d}" for k in range(1, 18)}
    detalle = _hoja(ruta, "Facturas_por_hallazgo")
    for h in hallados.values():
        de_este = [d for d in detalle if d["hallazgo"] == h["hallazgo"]]
        assert h["facturas"] == len(de_este)
        assert h["plata"] == sum(d["plata del hallazgo"] or 0 for d in de_este)
    assert {d["factura"] for d in detalle if d["hallazgo"] == "H01"} == {"139632"}
    assert {d["factura"] for d in detalle if d["hallazgo"] == "H03"} == {"150000"}
    assert {d["factura"] for d in detalle if d["hallazgo"] == "H04"} == {"150000"}
    assert {d["factura"] for d in detalle if d["hallazgo"] == "H07"} == {"139632"}
    # La 139632 también: el NAS trae una copia idéntica del PDF de la acreencia.
    nas = {d["factura"]: d["el dato"] for d in detalle if d["hallazgo"] == "H12"}
    assert set(nas) == {"139632", "150000"}
    assert nas["139632"].endswith("hay algo nuevo") or "copia" in nas["139632"]


def test_el_de_factura_por_factura_tiene_el_formato_del_de_siifa(todo):
    assert _correr(todo)[0] == 0
    ruta = _excel(todo, "evidencia")
    wb = openpyxl.load_workbook(ruta)
    assert wb.sheetnames == ["RESUMEN", "A_CON_SOPORTES", "D_SIN_PDF", "TODAS"]
    ws = wb["RESUMEN"]
    assert ws["A1"].value.startswith("GLOSADAS POR LA 8.1: 2 facturas")
    assert ws["A1"].font.bold and ws["A1"].font.color.rgb.endswith(mt.AZUL)
    assert ws["A2"].value == "Lo que trae el PDF de la acreencia"
    assert ws["A2"].fill.fgColor.rgb.endswith(mt.AZUL) and ws["A2"].font.color.rgb.endswith(
        "FFFFFF"
    )
    assert ws["A3"].value == "A. con soportes de la atención" and ws["C3"].value == 1
    assert "Detalle en la hoja A_CON_SOPORTES" in ws["B3"].value
    assert ws["A5"].value == "Total" and ws["C5"].value == "=SUM(C3:C4)"
    assert ws["D5"].number_format == mt.PESOS
    textos = [c.value for fila in ws.iter_rows() for c in fila if isinstance(c.value, str)]
    assert any(t.startswith("LA RADICACIÓN, SEGÚN LAS HOJAS DE COMPARTA") for t in textos)
    assert any(t.startswith("LAS RECLAMADAS SIN LA 8.1: 2 facturas") for t in textos)
    d = wb["D_SIN_PDF"]
    assert d["A3"].value == "N.º" and d.freeze_panes == "A4" and d.auto_filter.ref == "A3:K4"
    assert d["B4"].value == "150000" and d["D4"].number_format == mt.PESOS
    evidencia = d["H4"].value
    assert "Su PDF no está en la descarga de la acreencia, sino en otro origen" in evidencia
    assert (
        "Comparta la radicó el 24/09/2021 (consecutivo 1001 · 1007); la recibió el 20/09/2021."
        in (evidencia)
    )
    assert "Registro de la Clínica (ESCANER): 30/09/2021, la misma fecha." in evidencia
    assert "NAS de Comparta: su PDF, con soportes de la atención (preliminar)." in evidencia
    assert d.row_dimensions[4].height >= 15 * 4
    t = wb["TODAS"]
    assert t["C3"].value == "Grupo"
    assert [t.cell(row=r, column=2).value for r in (4, 5)] == ["139632", "150000"]
    wb.close()


def test_ningun_nombre_de_paciente_pasa_a_las_matrices(todo):
    assert _correr(todo)[0] == 0
    for clave in mt.MATRICES:
        wb = openpyxl.load_workbook(_excel(todo, clave), read_only=True)
        for ws in wb.worksheets:
            for fila in ws.iter_rows(values_only=True):
                for v in fila:
                    if isinstance(v, str):
                        assert "PEREZ" not in v.upper() and _NO_DEBE_SALIR not in v, (clave, v)
        wb.close()


def _huellas(destino: Path) -> dict[str, str]:
    return {
        str(p.relative_to(destino)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in destino.rglob("*")
        if p.is_file() and p.suffix in (".xlsx", ".db")
    }


def test_no_toca_las_fuentes_ni_la_base(todo):
    antes = _huellas(todo)
    assert _correr(todo)[0] == 0
    despues = _huellas(todo)
    assert {k: v for k, v in despues.items() if k in antes} == antes


def test_del_indice_toma_el_mas_completo_y_no_el_de_un_piloto(todo):
    assert ce.main(["--destino", str(todo), "--piloto"]) == 0
    indices = sorted((todo / mt.POR_FACTURA).glob("INDICE_DE_EVIDENCIA_POR_FACTURA_*.xlsx"))
    assert len(indices) == 2
    completo, piloto = indices
    assert len(_hoja(piloto, "Facturas")) == 1  # el del piloto es el más nuevo
    # Y otro piloto más viejo que el completo: no vale ni el más nuevo ni el más viejo.
    viejo = piloto.with_name("INDICE_DE_EVIDENCIA_POR_FACTURA_20000101_000000.xlsx")
    viejo.write_bytes(piloto.read_bytes())
    assert _correr(todo)[0] == 0
    fuentes = {f["fuente"]: f for f in _hoja(_excel(todo, "maestra"), "Fuentes")}
    assert fuentes["indice"]["archivo"] == completo.name
    filas = _hoja(_excel(todo, "maestra"), "Facturas")
    assert all(f["carpeta de evidencia"] for f in filas if f["glosa 8.1"] == "sí"), (
        "las dos glosadas tienen carpeta en el índice completo"
    )


def test_sin_una_fuente_sigue_y_dice_cual_falta(todo):
    for p in (todo / mt.CRUCE).glob("SELLOS_DE_RADICACION_*.xlsx"):
        p.unlink()
    codigo, resumen = _correr(todo)
    assert codigo == 0
    assert "sellos     NO ESTÁ: se saca con SELLOS_RADICACION_AUDITORIA.cmd" in resumen
    assert "OJO: faltan fuentes" in resumen
    filas = _hoja(_excel(todo, "maestra"), "Facturas")
    assert all(f["sello de recibido"] in (None, "") for f in filas)


def test_sin_el_cruce_por_factura_no_sigue(todo, capsys):
    for p in (todo / mt.CRUCE).glob("RELACION_FACTURA_SOPORTE_*.xlsx"):
        p.unlink()
    assert mt.main(["--destino", str(todo)]) == 2
    salida = capsys.readouterr().out
    assert "[NO SE PUEDE SEGUIR] falta el cruce por factura" in salida
    assert "RELACIONAR_AUDITORIA.cmd" in salida
    assert not list((todo / "04_BASE_MAESTRA_FACTURAS").glob("MATRIZ_MAESTRA_FACTURAS_*.xlsx"))


def test_sin_la_carpeta_de_resultados_no_sigue(tmp_path):
    assert mt.main(["--destino", str(tmp_path / "no_existe")]) == 2


@pytest.mark.parametrize(
    "factura,clave",
    [("139632", "139632"), ("CGU-183132", "183132"), (183478, "183478"), (None, "")],
)
def test_la_clave_de_la_factura(factura, clave):
    assert mt.clave_de(factura) == clave


def test_toma_el_mas_nuevo_por_la_fecha_del_nombre(tmp_path):
    carpeta = tmp_path / mt.CRUCE
    carpeta.mkdir()
    for nombre in (
        "SELLOS_DE_RADICACION_20261210_135621.xlsx",
        "SELLOS_DE_RADICACION_20261210_135621_2.xlsx",
        "SELLOS_DE_RADICACION_20261209_090000.xlsx",
        "SELLOS_DE_RADICACION_viejo.xlsx",
        "OTRO_SELLOS_DE_RADICACION_20261231_000000.xlsx",
    ):
        (carpeta / nombre).write_bytes(b"")
    assert [p.name for p in mt.candidatos(tmp_path, "sellos", None)] == [
        "SELLOS_DE_RADICACION_20261209_090000.xlsx",
        "SELLOS_DE_RADICACION_20261210_135621.xlsx",
        "SELLOS_DE_RADICACION_20261210_135621_2.xlsx",
    ]
    assert mt.candidatos(tmp_path, "nas", None) == []


def test_lee_la_hoja_que_sigue_en_otra(tmp_path):
    wb = openpyxl.Workbook()
    wb.active.title = "Resumen"
    for nombre, filas in (("Glosadas", [["1"], ["2"]]), ("Glosadas_2", [["3"]]), ("Otra", [["9"]])):
        ws = wb.create_sheet(nombre)
        ws.append(["factura"])
        for f in filas:
            ws.append(f)
    ruta = tmp_path / "libro.xlsx"
    wb.save(ruta)
    hojas = mt.leer_hojas(ruta, ("Glosadas",))
    assert [f["factura"] for f in hojas["Glosadas"]] == ["1", "2", "3"]
    (tmp_path / "dañado.xlsx").write_bytes(b"no es un excel")
    assert mt.leer_hojas(tmp_path / "dañado.xlsx", ("Glosadas",)).startswith("no se deja abrir")


def test_el_bot_de_windows_busca_el_python_del_motor_y_conserva_crlf():
    crudo = (RAIZ / "tools" / "MATRICES_AUDITORIA.cmd").read_bytes()
    assert not crudo.replace(b"\r\n", b"").count(b"\n")
    texto = crudo.decode("ascii")
    assert "venv\\Scripts\\python.exe" in texto
    assert "tools\\auditoria_documental\\matrices_de_la_auditoria.py %*" in texto
    assert "sesion normal" in texto.lower()
    assert "pause" in texto


# ═══════════════════════════════════════════════════════════════════════
#  Lo que se puede subsanar, factura por factura (GC-14 y GC-15, 18-12-2026)
# ═══════════════════════════════════════════════════════════════════════


def _subsanar(destino: Path) -> dict[str, dict]:
    """La hoja 0_TODAS del Excel de lo que se puede subsanar, por factura."""
    return {str(f["Factura"]): f for f in _hoja(_excel(destino, "subsanar"), "0_TODAS", 3)}


def test_lo_que_se_puede_subsanar_trae_todas_con_su_razon_y_su_archivo(todo):
    assert _correr(todo)[0] == 0
    filas = _subsanar(todo)
    assert set(filas) == {"139632", "150000", "139700", "CGU-183132"}
    f = filas["139632"]
    assert f["¿Se puede subsanar?"] == "SÍ" and f["Glosa"] == "8.1"
    assert (
        f["En pocas palabras"] == "Soportes de la atención en el PDF que se envió con la acreencia"
    )
    assert f["La prueba: archivo y lo que trae"].startswith(
        "«D07_804006936_139632.pdf» (acreencia)"
    )
    assert (
        "Se evidencia que el archivo «D07_804006936_139632.pdf», de la descarga de la acreencia,"
        in f["Detalle: todo lo que se evidencia"]
    )
    assert (
        "Con eso se puede controvertir lo que dice la resolución"
        in f["Detalle: todo lo que se evidencia"]
    )
    assert f["Historia clínica"] == "✓ A·N" and f["Autorización"] == "✓ A·N"
    assert f["RIPS"] == "✗" and f["Contrato"] == "✗"
    # La 150000 no tiene PDF en la acreencia: sus soportes están en el NAS de Comparta.
    g = filas["150000"]
    assert g["¿Se puede subsanar?"] == "SÍ"
    assert g["En pocas palabras"] == "Comparta tiene en su NAS el PDF con los soportes"
    assert g["Historia clínica"] == "✓ N" and g["Factura y detalle"] == "✓ N"
    assert "aparece radicada el 24/09/2021" in g["Detalle: todo lo que se evidencia"]
    # Las que no tienen la 8.1 no se discuten por soportes.
    assert filas["CGU-183132"]["¿Se puede subsanar?"] == "YA RECONOCIDA"
    assert (
        filas["CGU-183132"]["En pocas palabras"]
        == "Comparta la reconoció en el recurso: $2.413.535"
    )
    h = filas["139700"]
    assert h["¿Se puede subsanar?"] == "DEPENDE DE LOS PAGOS" and h["Glosa"] == "sin la 8.1"
    assert h["Historia clínica"] == "—" and h["Factura y detalle"] == "—"
    assert (
        "Su PDF está en la descarga de la acreencia: «D07_804006936_139700.pdf»."
        in h["Detalle: todo lo que se evidencia"]
    )
    # Va de la de mejor prueba a la que no tiene nada.
    orden = [f["Factura"] for f in _hoja(_excel(todo, "subsanar"), "0_TODAS", 3)]
    assert orden == ["139632", "150000", "CGU-183132", "139700"]


def test_lo_que_se_puede_subsanar_tiene_portada_semaforo_y_enlaces(todo, tmp_path):
    copia = tmp_path / "E" / "NAS_COMPARTA" / "SOPORTES"
    assert mt.main(["--destino", str(todo), "--copia-en", str(copia)]) == 0
    wb = openpyxl.load_workbook(_excel(todo, "subsanar"))
    ws = wb["INICIO"]
    assert ws["A5"].value == "4" and ws["B5"].value == "2" and ws["F5"].value == "2"
    # La tabla de las de la 8.1: una fila por razón, el total en fórmulas y el enlace a su hoja.
    assert ws["B12"].value == "SÍ" and ws["B12"].fill.fgColor.rgb.endswith("C6EFCE")
    assert ws["C14"].value == "=SUM(C12:C13)" and ws["D14"].value == "=SUM(D12:D13)"
    assert ws["G12"].hyperlink.location == "'1_SI'!A1"
    assert set(wb.sheetnames) >= {"1_SI", "7_YA_RECONOCIDA", "8_DEPENDE_DE_LOS_PAGOS", "PUNTO_POR_PUNTO",
                                   "POR_GRUPO_Y_AÑO", "DONDE_ESTA_LA_PLATA", "COMO_LEER"}  # fmt: skip
    # «Abrir carpeta» abre la carpeta de evidencia donde quedó la copia (GC-12).
    todas = wb["0_TODAS"]
    titulos = [c.value for c in todas[3]]
    col = titulos.index("Carpeta de evidencia") + 1
    celda = todas.cell(4, col)
    assert celda.value == "Abrir carpeta"
    assert celda.hyperlink.target.startswith(str(copia / "EVIDENCIA_POR_FACTURA_"))
    marca = todas.cell(4, titulos.index("Historia clínica") + 1)
    assert marca.fill.fgColor.rgb.endswith("E2EFDA")
    wb.close()
    # Los dos Excel de factura por factura quedan también allá, iguales por su huella.
    for clave in ("evidencia", "subsanar"):
        origen = _excel(todo, clave)
        copiado = copia / origen.name
        assert (
            hashlib.sha256(copiado.read_bytes()).digest()
            == hashlib.sha256(origen.read_bytes()).digest()
        )
    resumen = sorted((todo / "00_CONTROL_Y_BITACORA").glob("RESUMEN_PARA_EL_CHAT_MATRICES_*.txt"))[
        -1
    ]
    assert resumen.read_text(encoding="utf-8").count("igual, por su huella") == 2


def test_sin_copia_el_enlace_va_a_la_carpeta_de_resultados(todo):
    assert _correr(todo)[0] == 0
    wb = openpyxl.load_workbook(_excel(todo, "subsanar"))
    todas = wb["0_TODAS"]
    titulos = [c.value for c in todas[3]]
    celda = todas.cell(4, titulos.index("Carpeta de evidencia") + 1)
    assert celda.hyperlink.target.startswith(
        str(todo / "10_INFORMES_POR_FACTURA" / "EVIDENCIA_POR_FACTURA_")
    )
    wb.close()


def test_si_no_se_puede_copiar_lo_dice_y_sigue(todo, tmp_path):
    estorbo = tmp_path / "no_es_carpeta"
    estorbo.write_text("x", encoding="utf-8")
    assert mt.main(["--destino", str(todo), "--copia-en", str(estorbo / "SOPORTES")]) == 0
    resumen = sorted((todo / "00_CONTROL_Y_BITACORA").glob("RESUMEN_PARA_EL_CHAT_MATRICES_*.txt"))[
        -1
    ]
    assert resumen.read_text(encoding="utf-8").count("OJO: no se pudo copiar") == 2


def _x(con_81=True, rad="", sello="", nas="", otros="", aceptado=0, reclamado=100, en_juego=100):
    return {
        "con_81": con_81,
        "rad": {"lo que dicen las hojas de radicación": rad},
        "sello": {"sello": sello},
        "nas": {
            "lo que hay en este origen": nas,
            "otros archivos con su número en el nombre": otros,
        },
        "aceptado": aceptado,
        "reclamado": reclamado,
        "en_juego": en_juego,
    }


_HISTORIA = {"historia clínica": "pág. 2"}
_SOLO_FACTURA = {"factura": "pág. 1"}


@pytest.mark.parametrize(
    "x, pdfs, esperada",
    [
        (_x(rad=mt.RADICADA), [(sb.ACREENCIA, "r", "a.pdf", _HISTORIA)], 1),
        (_x(), [(sb.RECURSO, "r", "a.pdf", {"epicrisis": "pág. 1"})], 2),
        (_x(), [(sb.NAS, "r", "a.pdf", _HISTORIA), (sb.CLINICA, "r", "b.pdf", _HISTORIA)], 3),
        (_x(rad=mt.RADICADA), [(sb.ACREENCIA, "r", "a.pdf", _SOLO_FACTURA), (sb.CLINICA, "r", "b.pdf", _HISTORIA)], 4),
        (_x(rad=mt.RADICADA), [(sb.ACREENCIA, "r", "a.pdf", _SOLO_FACTURA)], 5),
        (_x(sello=mt.SELLOS[1]), [], 5),
        (_x(nas="su PDF, solo la factura"), [], 5),
        (_x(nas="la nombra el texto de un documento (no una lista)"), [], 6),
        (_x(otros="AUTORIZACION 1.png (un archivo png)"), [], 6),
        (_x(rad="solo con el NIT de otra IPS"), [(sb.ACREENCIA, "r", "a.pdf", _SOLO_FACTURA)], 7),
        (_x(rad="solo en renglones sin NIT: revisar"), [], 8),
        (_x(con_81=False, aceptado=50), [], 9),
        (_x(con_81=False, en_juego=0), [], 10),
        (_x(con_81=False), [], 11),
    ],
)  # fmt: skip
def test_la_razon_de_cada_factura_va_de_la_mas_fuerte_a_la_mas_debil(x, pdfs, esperada):
    assert sb.razon(x, mt, pdfs) == esperada


def test_lee_lo_que_trae_cada_pdf_y_el_nombre_de_su_archivo():
    assert sb.clases("factura: pág. 1 · historia clínica: págs. 2-3 · RIPS: PDF 1, pág. 4") == {
        "factura": "pág. 1",
        "historia clínica": "págs. 2-3",
        "RIPS": "PDF 1, pág. 4",
    }
    assert sb.clases("") == {}
    assert sb.partes("a.pdf | b.pdf || c.pdf") == ["a.pdf", "b.pdf", "c.pdf"]
    assert (
        sb.nombre_del_archivo("S.1.zip → DOCS/FACTURAS 2019/D07_1_139632.pdf") == "D07_1_139632.pdf"
    )
    assert sb.nombre_del_archivo("SOPORTES/139632.pdf (copia del origen 1)") == "139632.pdf"
    assert sb.nombre_del_archivo("SoportesDetalle\\D07.2\\D07_1_171701.pdf") == "D07_1_171701.pdf"
