"""Las notas de un acta del Dispensario, listas para «Facturas Conciliadas».

Caso que lo pidió: acta 910 del 29-10-2026, 6 facturas. El área anotó a la
derecha de cada factura el número de la nota (277060…), que es el número
interno del CRRP, no la Nota Electrónica (DS-25). El bot lee la nota del PDF,
la busca en el share, y solo la deja lista si tiene CUV, es de la misma
factura y vale lo que la IPS acepta en el acta.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import openpyxl
import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import notas_acta_dispensario as nad  # noqa: E402

ENCABEZADOS = [
    "ITEM",
    "RADICADO / ACTA ENTIDAD",
    "NUMERO FACTURA",
    "FECHA FACTURA",
    "TIPO DE GLOSA \nADM - MIX - MED",
    "TIPIFICACION",
    "COD GLOSA",
    "DESCRIPCION GLOSA",
    "VALOR FACTURA",
    "VALOR GLOSA INICIAL",
    "VALOR PENDIENTE POR CONCILIAR",
    "VALOR ACEPTA IPS",
    "VALOR LEVANTA  ENTIDAD",
    "VALOR RATIFICADO",
    "DESCRIPCION DE CONCILIACION",
    "OBSERVACION NOTA CREDITO ",
    "ABOGADO ASIGNADO",
    "VALOR ACEPTADO EN TRAMITE GLOSA INICIAL",
    "CENTRO DE COSTO",
    "CUENTA CONTABLE",
    "VALOR REFACTURAR",
]


def _acta(tmp_path: Path, renglones: list[tuple[str, int, int, int | None]]) -> Path:
    """renglones: (factura, glosa, acepta, nota anotada a la derecha o None).
    Misma anatomía del acta 910: encabezado en la fila 4 desde la columna C, y
    la nota cuatro columnas después de la última del formato."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "ACTA"
    ws["C2"] = "NIT:"
    ws["D2"] = "901541137"
    ws["G2"] = "Razon Social :"
    ws["H2"] = "DISPENSARIO MEDICO BUCARAMANGA"
    ws["U2"] = "NUMERO ACTA"
    ws["V2"] = "910"
    for j, et in enumerate(ENCABEZADOS, start=3):
        ws.cell(row=4, column=j, value=et)
    for i, (fac, glosa, acepta, nota) in enumerate(renglones, start=1):
        fila = 4 + i
        valores = [i, "AR005075", fac, "2026-05-12", "ADMINISTRATIVO", "TARIFAS", "TA0801"]
        valores += ["SE GLOSA MVC", 1_000_000, glosa, glosa, acepta, glosa - acepta, 0, "ACEPTA"]
        for j, v in enumerate(valores, start=3):
            ws.cell(row=fila, column=j, value=v)
        if nota is not None:
            ws.cell(row=fila, column=27, value=nota)
    ruta = tmp_path / "acta.xlsx"
    wb.save(ruta)
    return ruta


def _pdf(carpeta: Path, nombre: str, ne: str, interno: str, factura: str) -> Path:
    from reportlab.pdfgen import canvas

    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / nombre
    c = canvas.Canvas(str(ruta))
    c.drawString(72, 760, "E.S.E. HOSPITAL UNIVERSITARIO DE SANTANDER")
    c.drawString(72, 740, f"NOTA Crédito N° {interno}")
    c.drawString(72, 720, f"Nota Electrónica: {ne}")
    c.drawString(72, 700, f"Factura {factura}")
    c.save()
    return ruta


def _nota_en_share(
    share: Path,
    periodo: str,
    carpeta: str,
    factura_rips: str,
    valor: str,
    cuv_ok: bool = True,
) -> Path:
    c = share / periodo / "FACTURAS_NOTA" / carpeta
    (c / "RIPS").mkdir(parents=True)
    (c / "RIPS" / f"Rips_{carpeta}.json").write_text(
        json.dumps({"numFactura": factura_rips}), encoding="utf-8"
    )
    res = {"ResultState": cuv_ok, "CodigoUnicoValidacion": "cuv-de-prueba" if cuv_ok else ""}
    if not cuv_ok:
        res["ResultadosValidacion"] = [
            {"Clase": "RECHAZADO", "Codigo": "RVC086", "Observaciones": "Diagnostico igual"}
        ]
    (c / "RIPS" / "ResultadosDoker_20261029.json").write_text(json.dumps(res), encoding="utf-8")
    # El AttachedDocument trae la nota adentro, escapada, como el de la DIAN.
    (c / f"ad0900006037{carpeta}.xml").write_text(
        "<AttachedDocument><cbc:Description>&lt;cac:LegalMonetaryTotal&gt;"
        f'&lt;cbc:PayableAmount currencyID="COP"&gt;{valor}&lt;/cbc:PayableAmount&gt;'
        "&lt;/cac:LegalMonetaryTotal&gt;</cbc:Description></AttachedDocument>",
        encoding="utf-8",
    )
    return c


def _correr(tmp_path: Path, acta: Path, *extra: str) -> tuple[int, Path]:
    destino = tmp_path / "NOTAS"
    codigo = nad.main(
        [
            "--acta",
            str(acta),
            "--pdfs",
            str(tmp_path / "PDF_NC"),
            "--destino",
            str(destino),
            "--share",
            str(tmp_path / "share"),
            *extra,
        ]
    )
    return codigo, destino


def _reporte(destino: Path) -> dict[str, dict]:
    with (destino / "reporte_notas_acta_910.csv").open(encoding="utf-8-sig") as fh:
        return {r["factura"]: r for r in csv.DictReader(fh)}


def test_si_todo_cuadra_deja_las_carpetas_que_lee_el_robot(tmp_path):
    acta = _acta(
        tmp_path,
        [
            ("HUS0000523846", 160952, 160952, 277060),
            ("HUS0000523846", 613979, 600000, None),
            ("HUS0000523882", 3919, 3919, 277065),
        ],
    )
    pdfs = tmp_path / "PDF_NC"
    _pdf(pdfs, "NC277060.pdf", "340110", "277060", "HUS0000523846")
    _pdf(pdfs, "NC277065.pdf", "340115", "277065", "HUS0000523882")
    share = tmp_path / "share"
    _nota_en_share(share, "202610", "340110", "HUS523846", "760952.00")
    _nota_en_share(share, "202610", "340115", "HUS523882", "3919.00")

    codigo, destino = _correr(tmp_path, acta)

    assert codigo == 0
    rep = _reporte(destino)
    assert {r["estado"] for r in rep.values()} == {"LISTA"}
    assert rep["HUS0000523846"]["aceptado_acta"] == "760952"  # suma de sus renglones
    assert rep["HUS0000523846"]["nota_electronica"] == "340110"
    carpeta = destino / "340110"
    assert sorted(p.name for p in carpeta.iterdir()) == [
        "CUV_340110_HUS523846.json",
        "NC_340110_HUS523846.pdf",
        "XML_340110_HUS523846.xml",
    ]
    # El robot del SIMED encuentra lo que se armó, y la lista es la suya.
    import cargar_soportes_simed as css

    lista = css.cargar_lista_notas(destino / "lista_notas_acta_910.csv")
    assert lista == {"340110", "340115"}
    halladas = css.buscar_carpetas(destino, solo_set=lista)
    assert {(h["nota"], h["factura"]) for h in halladas} == {
        ("340110", "HUS523846"),
        ("340115", "HUS523882"),
    }
    assert all(h["xml"] and h["json"] for h in halladas)


def test_una_nota_que_no_vale_lo_aceptado_no_se_prepara(tmp_path):
    acta = _acta(tmp_path, [("HUS0000486731", 45411, 45411, 248222)])
    _pdf(tmp_path / "PDF_NC", "NC248222.pdf", "318222", "248222", "HUS0000486731")
    _nota_en_share(tmp_path / "share", "202604", "318222", "HUS486731", "90822.00")

    codigo, destino = _correr(tmp_path, acta)

    assert codigo == 1
    r = _reporte(destino)["HUS0000486731"]
    assert r["estado"] == "VALOR_NO_CUADRA" and r["valor_nota"] == "90822"
    assert not (destino / "318222").exists()
    with (destino / "lista_notas_acta_910.csv").open(encoding="utf-8-sig") as fh:
        assert list(csv.reader(fh)) == [["NOTA CREDITO", "FACTURA HUS"]]


def test_sin_cuv_no_se_sube(tmp_path):
    acta = _acta(tmp_path, [("HUS0000523847", 157860, 157860, 277064)])
    _pdf(tmp_path / "PDF_NC", "NC277064.pdf", "340114", "277064", "HUS0000523847")
    _nota_en_share(tmp_path / "share", "202610", "340114", "HUS523847", "157860", cuv_ok=False)

    _, destino = _correr(tmp_path, acta)

    r = _reporte(destino)["HUS0000523847"]
    assert r["estado"] == "CUV_RECHAZADO" and r["detalle"].startswith("RVC086")


def test_el_pdf_de_otra_nota_que_la_del_acta_no_pasa(tmp_path):
    acta = _acta(tmp_path, [("HUS0000523897", 55802, 55802, 277115)])
    _pdf(tmp_path / "PDF_NC", "NC277999.pdf", "340199", "277999", "HUS0000523897")
    _nota_en_share(tmp_path / "share", "202610", "340199", "HUS523897", "55802")

    _, destino = _correr(tmp_path, acta)

    assert _reporte(destino)["HUS0000523897"]["estado"] == "NOTA_DISTINTA_AL_ACTA"


def test_la_carpeta_del_share_puede_traer_el_prefijo(tmp_path):
    acta = _acta(tmp_path, [("HUS0000524009", 323900, 73940, 277116)])
    _pdf(tmp_path / "PDF_NC", "NC277116.pdf", "340116", "277116", "HUS0000524009")
    _nota_en_share(tmp_path / "share", "202610", "NCDGH340116", "HUS524009", "73940.00")

    codigo, destino = _correr(tmp_path, acta, "--periodos", "202610,202604")

    assert codigo == 0
    assert (destino / "340116" / "XML_340116_HUS524009.xml").is_file()


def test_si_el_rips_es_de_otra_factura_no_pasa(tmp_path):
    acta = _acta(tmp_path, [("HUS0000523882", 3919, 3919, None)])
    _pdf(tmp_path / "PDF_NC", "NC277065.pdf", "340115", "277065", "HUS0000523882")
    _nota_en_share(tmp_path / "share", "202610", "340115", "HUS999999", "3919")

    _, destino = _correr(tmp_path, acta)

    assert _reporte(destino)["HUS0000523882"]["estado"] == "FACTURA_NO_CUADRA"


def test_falta_un_pdf_sobra_otro_y_la_que_no_acepta_no_lleva_nota(tmp_path):
    acta = _acta(
        tmp_path,
        [
            ("HUS0000523846", 100, 100, None),
            ("HUS0000523847", 1607097, 0, None),
        ],
    )
    _pdf(tmp_path / "PDF_NC", "NC555555.pdf", "340999", "555555", "HUS0000999999")
    (tmp_path / "share" / "202610").mkdir(parents=True)

    codigo, destino = _correr(tmp_path, acta)

    assert codigo == 1
    rep = _reporte(destino)
    assert rep["HUS0000523846"]["estado"] == "SIN_PDF"
    assert rep["HUS0000523847"]["estado"] == "SIN_ACEPTADO"
    assert rep["HUS0000999999"]["estado"] == "PDF_SIN_FACTURA_EN_EL_ACTA"


def test_sin_share_no_inventa_nada(tmp_path, capsys):
    acta = _acta(tmp_path, [("HUS0000523846", 100, 100, None)])
    (tmp_path / "PDF_NC").mkdir()

    codigo, _ = _correr(tmp_path, acta)

    assert codigo == 2
    assert "¿está conectado el share?" in capsys.readouterr().out


@pytest.mark.parametrize("valor", [277060, "277060", " 277060 ", "277060.0", "NC277060"])
def test_lee_el_numero_de_la_nota_que_anota_el_area(tmp_path, valor):
    acta = _acta(tmp_path, [("HUS0000523846", 100, 100, valor)])
    numero, facturas = nad.leer_acta_y_notas(acta)
    assert numero == "910"
    assert facturas[0].nota_acta == "277060"


def test_cada_pdf_se_lee_una_vez_aunque_la_extension_venga_en_mayusculas(tmp_path):
    """En Windows «*.pdf» y «*.PDF» devuelven los mismos archivos: con dos
    búsquedas cada nota salía dos veces y todas quedaban en VARIOS_PDF."""
    acta = _acta(tmp_path, [("HUS0000523882", 3919, 3919, 277065)])
    _pdf(tmp_path / "PDF_NC", "NC277065.PDF", "340115", "277065", "HUS0000523882")
    _nota_en_share(tmp_path / "share", "202610", "340115", "HUS523882", "3919.00")

    codigo, destino = _correr(tmp_path, acta)

    assert codigo == 0
    assert _reporte(destino)["HUS0000523882"]["estado"] == "LISTA"
