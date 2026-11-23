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


def _acta(
    tmp_path: Path,
    renglones: list[tuple],
    columna_con_titulo: tuple[str, object] | None = None,
) -> Path:
    """renglones: (factura, glosa, acepta, nota anotada a la derecha o None
    [, texto de la conciliación]). Misma anatomía del acta 910: encabezado en
    la fila 4 desde la columna C, y la nota en AA, sin título."""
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
    if columna_con_titulo is not None:
        ws.cell(row=4, column=25, value=columna_con_titulo[0])
    for i, renglon in enumerate(renglones, start=1):
        fac, glosa, acepta, nota = renglon[:4]
        texto = renglon[4] if len(renglon) > 4 else "EN CONCILIACION LA ESE HUS ACEPTA"
        fila = 4 + i
        valores = [i, "AR005075", fac, "2026-05-12", "ADMINISTRATIVO", "TARIFAS", "TA0801"]
        valores += ["SE GLOSA MVC", 1_000_000, glosa, glosa, acepta, glosa - acepta, 0, texto]
        for j, v in enumerate(valores, start=3):
            ws.cell(row=fila, column=j, value=v)
        if columna_con_titulo is not None:
            ws.cell(row=fila, column=25, value=columna_con_titulo[1])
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
    con_rips: bool = True,
    con_ad: bool = True,
) -> Path:
    c = share / periodo / "FACTURAS_NOTA" / carpeta
    (c / "RIPS").mkdir(parents=True)
    if con_rips:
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
    xml = (
        "<AttachedDocument><cbc:Description>&lt;cac:LegalMonetaryTotal&gt;"
        f'&lt;cbc:PayableAmount currencyID="COP"&gt;{valor}&lt;/cbc:PayableAmount&gt;'
        "&lt;/cac:LegalMonetaryTotal&gt;</cbc:Description></AttachedDocument>"
    )
    nombre = f"ad0900006037{carpeta}.xml" if con_ad else f"nc0900006037{carpeta}.xml"
    (c / nombre).write_text(xml, encoding="utf-8")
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
    """Y desde el 10-11-2026 la carpeta se arma con ese número completo (DS-23:
    «deben quedar como esta el nombre de la carpeta con el NCDGH»)."""
    acta = _acta(tmp_path, [("HUS0000524009", 323900, 73940, 277116)])
    _pdf(tmp_path / "PDF_NC", "NC277116.pdf", "340116", "277116", "HUS0000524009")
    _nota_en_share(tmp_path / "share", "202610", "NCDGH340116", "HUS524009", "73940.00")

    codigo, destino = _correr(tmp_path, acta, "--periodos", "202610,202604")

    assert codigo == 0
    assert sorted(p.name for p in (destino / "NCDGH340116").iterdir()) == [
        "CUV_NCDGH340116_HUS524009.json",
        "NC_NCDGH340116_HUS524009.pdf",
        "XML_NCDGH340116_HUS524009.xml",
    ]
    assert not (destino / "340116").exists()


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


# ── Lo que encontró la revisión del 30-10-2026 ─────────────────────────────
def _una_lista(tmp_path):
    """Una factura que sí cuadra, para ver que las demás no la tumban."""
    _pdf(tmp_path / "PDF_NC", "NC277065.pdf", "340115", "277065", "HUS0000523882")
    _nota_en_share(tmp_path / "share", "202610", "340115", "HUS523882", "3919.00")
    return ("HUS0000523882", 3919, 3919, 277065)


def test_un_pdf_danado_no_tumba_la_corrida(tmp_path):
    acta = _acta(tmp_path, [_una_lista(tmp_path), ("HUS0000523846", 100, 100, 277060)])
    (tmp_path / "PDF_NC" / "NC277060.pdf").write_bytes(b"")

    codigo, destino = _correr(tmp_path, acta)

    assert codigo == 1
    rep = _reporte(destino)
    assert rep["HUS0000523882"]["estado"] == "LISTA"
    assert rep["HUS0000523846"]["estado"] == "SIN_PDF"
    with (destino / "reporte_notas_acta_910.csv").open(encoding="utf-8-sig") as fh:
        ilegibles = [r for r in csv.DictReader(fh) if r["estado"] == "PDF_ILEGIBLE"]
    assert ilegibles and "NC277060.pdf" in ilegibles[0]["detalle"]


def test_el_nombre_del_archivo_no_reemplaza_lo_que_dice_el_pdf(tmp_path):
    """DS-25: un NC277065.pdf que por dentro es la 277099 no pasa por el nombre."""
    acta = _acta(tmp_path, [("HUS0000523882", 3919, 3919, 277065)])
    _pdf(tmp_path / "PDF_NC", "NC277065.pdf", "340199", "277099", "HUS0000523882")
    _nota_en_share(tmp_path / "share", "202610", "340199", "HUS523882", "3919.00")

    _, destino = _correr(tmp_path, acta)

    assert _reporte(destino)["HUS0000523882"]["estado"] == "NOTA_DISTINTA_AL_ACTA"


def test_sin_rips_no_se_da_por_buena_la_factura(tmp_path):
    acta = _acta(tmp_path, [("HUS0000523882", 3919, 3919, 277065)])
    _pdf(tmp_path / "PDF_NC", "NC277065.pdf", "340115", "277065", "HUS0000523882")
    _nota_en_share(tmp_path / "share", "202610", "340115", "", "3919.00", con_rips=False)

    _, destino = _correr(tmp_path, acta)

    assert _reporte(destino)["HUS0000523882"]["estado"] == "SIN_RIPS"
    assert not (destino / "340115").exists()


def test_una_nota_de_una_factura_sin_aceptado_se_senala(tmp_path):
    acta = _acta(tmp_path, [("HUS0000523847", 1607097, 0, None)])
    _pdf(tmp_path / "PDF_NC", "NC277064.pdf", "340114", "277064", "HUS0000523847")
    (tmp_path / "share" / "202610").mkdir(parents=True)

    codigo, destino = _correr(tmp_path, acta)

    assert codigo == 1
    r = _reporte(destino)["HUS0000523847"]
    assert r["estado"] == "NOTA_SIN_ACEPTADO_EN_EL_ACTA" and "NC277064.pdf" in r["pdf"]


def test_un_peso_de_diferencia_no_cuadra(tmp_path):
    acta = _acta(tmp_path, [("HUS0000523882", 3919, 3919, 277065)])
    _pdf(tmp_path / "PDF_NC", "NC277065.pdf", "340115", "277065", "HUS0000523882")
    _nota_en_share(tmp_path / "share", "202610", "340115", "HUS523882", "3920.00")

    _, destino = _correr(tmp_path, acta)

    r = _reporte(destino)["HUS0000523882"]
    assert r["estado"] == "VALOR_NO_CUADRA" and "$3.920" in r["detalle"]


def test_sin_attached_document_no_se_sube_el_xml_crudo(tmp_path):
    acta = _acta(tmp_path, [("HUS0000523882", 3919, 3919, 277065)])
    _pdf(tmp_path / "PDF_NC", "NC277065.pdf", "340115", "277065", "HUS0000523882")
    _nota_en_share(tmp_path / "share", "202610", "340115", "HUS523882", "3919", con_ad=False)

    _, destino = _correr(tmp_path, acta)

    assert _reporte(destino)["HUS0000523882"]["estado"] == "SIN_XML"


def test_la_nota_de_un_tramite_anterior_avisa_y_no_es_el_piloto(tmp_path, capsys):
    """Acta 910: la HUS0000486731 «YA FUE ACEPTADO EN TRAMITE INICIAL … NC 248222»."""
    texto = (
        "SE EVIDENCIA QUE ELVALOR FUE ACEPTADO EN TRAMITE INICIAL Nº 165334 DE 20/04/2026, "
        "SEGÚN LA NC Nº 248222 DEL 20/04/2026"
    )
    acta = _acta(
        tmp_path,
        [("HUS0000486731", 45411, 45411, 248222, texto), _una_lista(tmp_path)],
    )
    _pdf(tmp_path / "PDF_NC", "NC248222.pdf", "318222", "248222", "HUS0000486731")
    _nota_en_share(tmp_path / "share", "202604", "318222", "HUS486731", "45411.00")

    codigo, destino = _correr(tmp_path, acta)

    assert codigo == 0
    r = _reporte(destino)["HUS0000486731"]
    assert r["estado"] == "LISTA" and "TRAMITE INICIAL" in r["aviso"]
    salida = capsys.readouterr().out
    assert "OJO:" in salida
    assert "Piloto sugerido (la de menor valor sin avisos): nota 340115" in salida


def test_la_misma_factura_escrita_de_dos_formas_suma_junta(tmp_path):
    acta = _acta(
        tmp_path,
        [("HUS0000523882", 3919, 3919, 277065), ("HUS523882", 4038, 4038, None)],
    )
    _pdf(tmp_path / "PDF_NC", "NC277065.pdf", "340115", "277065", "HUS0000523882")
    _nota_en_share(tmp_path / "share", "202610", "340115", "HUS523882", "7957.00")

    codigo, destino = _correr(tmp_path, acta)

    assert codigo == 0
    assert _reporte(destino)["HUS0000523882"]["aceptado_acta"] == "7957"


def test_una_columna_de_apoyo_con_titulo_no_se_toma_como_la_nota(tmp_path):
    acta = _acta(
        tmp_path,
        [("HUS0000523846", 100, 100, 277060)],
        columna_con_titulo=("CTA CONTABLE NC2", 41050501),
    )
    _, facturas = nad.leer_acta_y_notas(acta)
    assert facturas[0].nota_acta == "277060"


def test_con_periodos_y_sin_share_avisa_que_no_hay_share(tmp_path, capsys):
    acta = _acta(tmp_path, [("HUS0000523846", 100, 100, None)])
    (tmp_path / "PDF_NC").mkdir()

    codigo, _ = _correr(tmp_path, acta, "--periodos", "202610")

    assert codigo == 2
    assert "¿está conectado el share?" in capsys.readouterr().out


def test_si_no_puede_copiar_sigue_con_las_demas(tmp_path):
    acta = _acta(
        tmp_path,
        [("HUS0000523846", 100, 100, 277060), _una_lista(tmp_path)],
    )
    _pdf(tmp_path / "PDF_NC", "NC277060.pdf", "340110", "277060", "HUS0000523846")
    _nota_en_share(tmp_path / "share", "202610", "340110", "HUS523846", "100.00")
    # Un archivo «abierto»: en su lugar hay una carpeta con el mismo nombre.
    (tmp_path / "NOTAS" / "340110" / "NC_340110_HUS523846.pdf").mkdir(parents=True)

    codigo, destino = _correr(tmp_path, acta)

    assert codigo == 1
    rep = _reporte(destino)
    assert rep["HUS0000523846"]["estado"] == "ERROR_COPIA"
    assert rep["HUS0000523882"]["estado"] == "LISTA"


# ── DS-23: la carpeta con el número completo de la nota (10-11-2026) ────────
def _con_id_en_el_xml(carpeta_share: Path, numero: str) -> None:
    """El AttachedDocument de verdad trae el número de la nota en su cbc:ID."""
    xml = next(carpeta_share.glob("ad*.xml"))
    texto = xml.read_text(encoding="utf-8")
    xml.write_text(
        texto.replace("<AttachedDocument>", f"<AttachedDocument><cbc:ID>{numero}</cbc:ID>"),
        encoding="utf-8",
    )


def test_la_carpeta_lleva_el_numero_completo_del_xml(tmp_path):
    acta = _acta(tmp_path, [("HUS0000523882", 3919, 3919, 277065)])
    _pdf(tmp_path / "PDF_NC", "NC277065.pdf", "340115", "277065", "HUS0000523882")
    c = _nota_en_share(tmp_path / "share", "202610", "340115", "HUS523882", "3919.00")
    _con_id_en_el_xml(c, "NCDGH340115")

    codigo, destino = _correr(tmp_path, acta)

    assert codigo == 0
    assert (destino / "NCDGH340115" / "NC_NCDGH340115_HUS523882.pdf").is_file()
    import cargar_soportes_simed as css

    lista = css.cargar_lista_notas(destino / "lista_notas_acta_910.csv")
    assert lista == {"NCDGH340115"}
    halladas = css.buscar_carpetas(destino, solo="340115")
    assert [(h["nota"], h["factura"]) for h in halladas] == [("NCDGH340115", "HUS523882")]
    assert halladas[0]["xml"] and halladas[0]["json"]


# ── Sin el Excel del acta: el reporte de notas del DGH (23-11-2026) ─────────
# Yesid, con el acta 918: «no tengo el excel del acta, hagalo con el reporte».
# El reporte CRRPNOTA trae cada nota en un renglón de factura y otro de concepto.
COLUMNAS_CRRPNOTA = [
    "UsuarioCreacion.CodigoNombreUsuario",
    "UsuarioConfirmacion.CodigoNombreUsuario",
    "Consecutivo",
    "Estado",
    "Tercero.Documento",
    "Tercero.NombreCompleto",
    "Fecha",
    "Naturaleza",
    "Valor",
    "Observaciones",
    "ValorLetras",
    "Facturas.Cude",
    "Facturas.QrImpresion",
    "Facturas.CxC.Factura",
    "Facturas.CxC.Fecha",
    "Facturas.CxC.FechaVencimiento",
    "Facturas.CxC.Cuenta.Codigo",
    "Facturas.Valor",
    "Facturas.Cuotas.Oid",
    "Conceptos.Concepto.Codigo",
    "Conceptos.Concepto.Nombre",
    "Conceptos.Cuenta.Codigo",
    "Conceptos.Cuenta.Nombre",
    "Conceptos.CentroCosto.Codigo",
    "Conceptos.Naturaleza",
    "Conceptos.Valor",
    "Conceptos.ValorLetras",
]
ACTA_918 = (
    "VIGENCIA ANTERIOR | ADMINISTRATIVO | SE REALIZA NC SEGÚN ACTA DE CONCILIACION Nº 918 DEL "
    "18/11/2026 | EN CONCILIACION LA ESE HUS ACEPTA GLOSA PARCIAL POR VALOR DE $31.110"
)


def _reporte_dgh(tmp_path: Path, notas: list[tuple]) -> Path:
    """notas: (consecutivo, nota electrónica, factura, valor, estado, observación[, naturaleza])."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "CRRPNOTA"
    ws.append(COLUMNAS_CRRPNOTA)
    ix = {h: i for i, h in enumerate(COLUMNAS_CRRPNOTA)}
    for consecutivo, ne, factura, valor, estado, obs, *resto in notas:
        naturaleza = resto[0] if resto else "Credito"
        comun = [None] * len(COLUMNAS_CRRPNOTA)
        for k, v in (
            ("Consecutivo", consecutivo),
            ("Estado", estado),
            ("Tercero.NombreCompleto", "DISPENSARIO MEDICO BUCARAMANGA   "),
            ("Naturaleza", naturaleza),
            ("Valor", valor),
            ("Observaciones", obs),
        ):
            comun[ix[k]] = v
        de_factura = list(comun)
        de_factura[ix["Facturas.QrImpresion"]] = f"NUMFAC:{ne} VALFAC:{valor}.00" if ne else None
        de_factura[ix["Facturas.CxC.Factura"]] = factura
        de_factura[ix["Facturas.Valor"]] = valor
        de_concepto = list(comun)
        de_concepto[ix["Conceptos.Concepto.Codigo"]] = "999"
        de_concepto[ix["Conceptos.Valor"]] = valor
        ws.append(de_factura)
        ws.append(de_concepto)
    ruta = tmp_path / "notas_dispensario.xlsx"
    wb.save(ruta)
    return ruta


def _correr_con_reporte(tmp_path: Path, reporte: Path, *extra: str) -> tuple[int, Path]:
    destino = tmp_path / "NOTAS"
    codigo = nad.main(
        [
            "--reporte-dgh",
            str(reporte),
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


def test_sin_el_acta_lo_hace_con_el_reporte_del_dgh(tmp_path, capsys):
    reporte = _reporte_dgh(
        tmp_path,
        [
            (277838, "NCDGH338198", "HUS0000456714", 31110, "Confirmado", ACTA_918),
            (277929, "NCDGH338293", "HUS0000457467", 1288699, "Confirmado", ACTA_918),
            # De otra acta, en «Registrado» y una anulación: no entran.
            (
                277064,
                "NCDGH337388",
                "HUS0000523847",
                1051720,
                "Confirmado",
                "SE REALIZA NC SEGÚN ACTA DE CONCILIACION N.º 910 DEL 29/10/2026",
            ),
            (277999, None, "HUS0000460000", 5000, "Registrado", ACTA_918),
            (
                277500,
                "NCDGH337900",
                "HUS0000460001",
                9000,
                "Confirmado",
                "Anulación de Factura Nº:HUS0000460001",
            ),
        ],
    )
    pdfs = tmp_path / "PDF_NC"
    _pdf(pdfs, "NC277838.pdf", "338198", "277838", "HUS0000456714")
    _pdf(pdfs, "NC277929.pdf", "338293", "277929", "HUS0000457467")
    share = tmp_path / "share"
    _con_id_en_el_xml(
        _nota_en_share(share, "202611", "NCDGH338198", "HUS456714", "31110.00"), "NCDGH338198"
    )
    _con_id_en_el_xml(
        _nota_en_share(share, "202611", "NCDGH338293", "HUS457467", "1288699.00"), "NCDGH338293"
    )

    codigo, destino = _correr_con_reporte(tmp_path, reporte, "--numero-acta", "918")

    assert codigo == 0
    salida = capsys.readouterr().out
    assert "Reporte del DGH, acta 918: 2 facturas con nota confirmada, por $1.319.809" in salida
    assert "no con lo que acepta el acta" in salida
    assert "OJO: La nota 277999 (HUS0000460000) es del acta 918 y está Registrado" in salida
    with (destino / "reporte_notas_acta_918.csv").open(encoding="utf-8-sig") as fh:
        rep = {r["factura"]: r for r in csv.DictReader(fh)}
    assert set(rep) == {"HUS0000456714", "HUS0000457467"}
    assert {r["estado"] for r in rep.values()} == {"LISTA"}
    assert rep["HUS0000456714"]["nota_en_el_acta"] == "277838"
    assert "reporte del DGH" in rep["HUS0000456714"]["detalle"]
    assert (destino / "NCDGH338198" / "CUV_NCDGH338198_HUS456714.json").is_file()
    import cargar_soportes_simed as css

    lista = css.cargar_lista_notas(destino / "lista_notas_acta_918.csv")
    assert lista == {"NCDGH338198", "NCDGH338293"}
    assert "Piloto sugerido (la de menor valor sin avisos): nota 338198" in salida


def test_con_el_reporte_el_valor_que_no_cuadra_lo_dice(tmp_path):
    reporte = _reporte_dgh(
        tmp_path, [(277838, "NCDGH338198", "HUS0000456714", 31110, "Confirmado", ACTA_918)]
    )
    _pdf(tmp_path / "PDF_NC", "NC277838.pdf", "338198", "277838", "HUS0000456714")
    _nota_en_share(tmp_path / "share", "202611", "NCDGH338198", "HUS456714", "31111.00")

    codigo, destino = _correr_con_reporte(tmp_path, reporte, "--numero-acta", "918")

    assert codigo == 1
    with (destino / "reporte_notas_acta_918.csv").open(encoding="utf-8-sig") as fh:
        r = next(csv.DictReader(fh))
    assert r["estado"] == "VALOR_NO_CUADRA"
    assert r["detalle"] == "La nota vale $31.111 y el reporte del DGH dice $31.110 en esta factura."
    assert not (destino / "NCDGH338198").exists()


def test_el_pdf_de_otra_nota_que_la_del_reporte_no_pasa(tmp_path):
    reporte = _reporte_dgh(
        tmp_path, [(277838, "NCDGH338198", "HUS0000456714", 31110, "Confirmado", ACTA_918)]
    )
    _pdf(tmp_path / "PDF_NC", "NC277999.pdf", "338199", "277999", "HUS0000456714")
    _nota_en_share(tmp_path / "share", "202611", "NCDGH338199", "HUS456714", "31110.00")

    _, destino = _correr_con_reporte(tmp_path, reporte, "--numero-acta", "918")

    with (destino / "reporte_notas_acta_918.csv").open(encoding="utf-8-sig") as fh:
        r = next(csv.DictReader(fh))
    assert r["estado"] == "NOTA_DISTINTA_AL_ACTA"
    assert r["detalle"].startswith("El reporte del DGH dice nota 277838")


def test_el_reporte_pide_el_numero_del_acta(tmp_path, capsys):
    reporte = _reporte_dgh(tmp_path, [])
    (tmp_path / "PDF_NC").mkdir()

    codigo, _ = _correr_con_reporte(tmp_path, reporte)

    assert codigo == 2
    assert "hace falta --numero-acta" in capsys.readouterr().out


def test_un_excel_que_no_es_el_reporte_lo_dice(tmp_path, capsys):
    acta = _acta(tmp_path, [("HUS0000523846", 100, 100, None)])
    (tmp_path / "PDF_NC").mkdir()

    codigo, _ = _correr_con_reporte(tmp_path, acta, "--numero-acta", "918")

    assert codigo == 2
    assert "no parece el reporte de notas del DGH" in capsys.readouterr().out


@pytest.mark.parametrize("opcion", ["--acta", "--reporte-dgh"])
def test_un_archivo_que_no_esta_lo_dice_sin_caerse(tmp_path, capsys, opcion):
    """23-11-2026: «py tools\\notas_acta_dispensario.py --acta …\\ACTA_918.xlsx» sin
    el archivo terminaba en un FileNotFoundError de Python."""
    (tmp_path / "PDF_NC").mkdir()
    falta = tmp_path / "ACTA_918.xlsx"

    codigo = nad.main(
        [
            opcion,
            str(falta),
            "--numero-acta",
            "918",
            "--pdfs",
            str(tmp_path / "PDF_NC"),
            "--destino",
            str(tmp_path / "NOTAS"),
        ]
    )

    assert codigo == 2
    assert f"No encuentro el archivo {falta}" in capsys.readouterr().out


def test_sin_la_carpeta_de_los_pdf_lo_dice(tmp_path, capsys):
    reporte = _reporte_dgh(tmp_path, [])

    codigo, _ = _correr_con_reporte(tmp_path, reporte, "--numero-acta", "918")

    assert codigo == 2
    assert "No encuentro la carpeta de los PDF" in capsys.readouterr().out
