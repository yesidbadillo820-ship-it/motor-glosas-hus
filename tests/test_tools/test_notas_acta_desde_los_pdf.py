"""Las notas de un acta del Dispensario, sacadas de sus PDF, sin ningún Excel.

POR QUÉ EXISTE. 23-11-2026, acta 918. Yesid mandó un Excel suyo (NOTAS.xlsx)
y 22 PDF CRRPNota, uno por nota. El Excel no traía el formato del acta ni el
del reporte del DGH, y hubo que armar a mano un reporte para el bot. Los PDF
ya traen todo lo que el bot usa del reporte: el consecutivo, el estado, la
naturaleza, el valor, la factura y la observación que nombra el acta. Yesid:
«si hagalo, que lea las notas de los PDF».

Esa misma tarde llegó además un CRRPNota.pdf con 120 notas en 137 hojas, y
hubo que partirlo a mano, una nota por PDF. El bot ahora lo parte solo: cada
hoja del reporte repite el consecutivo de su nota.

Los PDF de las pruebas imitan el texto que sacan pdfplumber (el del PC) y pypdf
de los PDF del acta 918, con la etiqueta «Observaciones:» metida a mitad de la
observación, como la deja pdfplumber.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import notas_acta_dispensario as nad  # noqa: E402

from .test_notas_acta_dispensario import (  # noqa: E402
    ACTA_918,
    _con_id_en_el_xml,
    _nota_en_share,
    _reporte_dgh,
)

DISPENSARIO = "901541137"


def _pesos(valor: int) -> str:
    return f"{valor:,}".replace(",", ".") + ",00"


def _hoja(c, nota: dict, hoja: int, de: int) -> None:
    """Una hoja del CRRPNota, renglón por renglón, como la lee pdfplumber."""
    renglones = [
        f"Página {hoja}/{de}",
        "NIT 900.006.037-4",
        f"Confirmó : USUARIO DE PRUEBA Nota Electronica: {nota['ne']}",
        f"NOTA Credito N° {nota['consecutivo']}",
        f"Consecutivo: {nota['consecutivo']} Estado: {nota.get('estado', 'Confirmado')}",
        f"Tercero: {nota.get('tercero', DISPENSARIO)} "
        f"{nota.get('nombre_tercero', 'DISPENSARIO MEDICO BUCARAMANGA')}",
        f"Fecha: 23/11/2026 Naturaleza: {nota.get('naturaleza', 'Credito')}",
        f"Estado {nota.get('estado', 'Confirmado')} Valor: $ {_pesos(nota['valor'])}",
        *nota["observacion"],
        "CONCEPTOS",
        "Concepto Cuenta Centro de Costo Naturaleza Valor",
        f"063 43126101 735401 Debito $ {_pesos(nota['valor'])}",
        "FACTURAS",
        "Factura Fecha Nota Electronica Vencimiento Cuenta Valor",
        f"{nota['factura']} 19/01/2026 {nota['ne']} 18/02/2026 13191501 $ {_pesos(nota['valor'])}",
        "Nombre reporte: CRRPNota Usuario Id. :PRUEBA",
    ]
    y = 770
    for r in renglones:
        c.drawString(40, y, r)
        y -= 16


def _crrpnota(carpeta: Path, nombre: str, notas: list[dict]) -> Path:
    """Un PDF CRRPNota con una o varias notas; una nota puede ocupar varias hojas."""
    from reportlab.pdfgen import canvas

    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / nombre
    c = canvas.Canvas(str(ruta))
    for nota in notas:
        hojas = nota.get("hojas", 1)
        for h in range(1, hojas + 1):
            _hoja(c, nota, h, hojas)
            c.showPage()
    c.save()
    return ruta


def _del_918(ne: str, consecutivo: str, factura: str, valor: int, **extra) -> dict:
    """Una nota del acta 918. La etiqueta «Observaciones:» cae en medio de la
    mención del acta, como la deja pdfplumber en los PDF del 23-11."""
    return {
        "ne": ne,
        "consecutivo": consecutivo,
        "factura": factura,
        "valor": valor,
        "observacion": [
            "VIGENCIA ACTUAL | ADMINISTRATIVO | SE REALIZA NC SEGÚN ACTA DE",
            f"Observaciones:CONCILIACION Nº 918 DEL 18/11/2026 | EN CONCILIACION LA ESE HUS "
            f"ACEPTA ${valor:,}".replace(",", "."),
        ],
        **extra,
    }


ANULACION = {
    "ne": "337900",
    "consecutivo": "277500",
    "factura": "HUS0000460001",
    "valor": 9000,
    "observacion": ["Observaciones:Anulación de Factura Nº:HUS0000460001"],
}


def _correr(tmp_path: Path, *extra: str) -> tuple[int, Path]:
    destino = tmp_path / "NOTAS"
    codigo = nad.main(
        [
            "--desde-los-pdf",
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
    with (destino / "reporte_notas_acta_918.csv").open(encoding="utf-8-sig") as fh:
        return {r["factura"]: r for r in csv.DictReader(fh)}


def _en_share(tmp_path: Path, numero: str, factura_corta: str, valor: str) -> None:
    _con_id_en_el_xml(
        _nota_en_share(tmp_path / "share", "202611", numero, factura_corta, valor), numero
    )


def _hojas(pdf: Path) -> list[str]:
    import pdfplumber

    with pdfplumber.open(str(pdf)) as d:
        return [p.extract_text() or "" for p in d.pages]


def test_sin_ningun_excel_la_lista_sale_de_los_pdf(tmp_path, capsys):
    """Un CRRPNota.pdf con cuatro notas (una de dos hojas, una anulación y una
    en «Registrado») y un PDF suelto, como los 22 del acta 918."""
    pdfs = tmp_path / "PDF_NC"
    _crrpnota(
        pdfs,
        "CRRPNota.pdf",
        [
            _del_918("338306", "277942", "HUS0000465618", 101344),
            _del_918("338307", "277943", "HUS0000465823", 2320600, hojas=2),
            ANULACION,
            _del_918("338311", "277999", "HUS0000460000", 5000, estado="Registrado"),
        ],
    )
    _crrpnota(
        pdfs, "NC 277946-FRA466783.pdf", [_del_918("338310", "277946", "HUS0000466783", 62772)]
    )
    _en_share(tmp_path, "NCDGH338306", "HUS465618", "101344.00")
    _en_share(tmp_path, "NCDGH338307", "HUS465823", "2320600.00")
    _en_share(tmp_path, "NCDGH338310", "HUS466783", "62772.00")

    codigo, destino = _correr(tmp_path, "--numero-acta", "918")

    salida = capsys.readouterr().out
    assert codigo == 0, salida
    assert (
        "Los PDF del DGH: 5 notas en 2 archivo(s). Acta 918: 3 facturas con nota confirmada, "
        "por $2.484.716." in salida
    )
    assert "OJO: La nota 277999 (HUS0000460000) es del acta 918 y está Registrado" in salida
    assert "La otra nota de los PDF no nombra el acta 918." in salida
    rep = _reporte(destino)
    assert set(rep) == {"HUS0000465618", "HUS0000465823", "HUS0000466783"}
    assert {r["estado"] for r in rep.values()} == {"LISTA"}
    assert "su PDF del DGH" in rep["HUS0000465618"]["detalle"]
    assert rep["HUS0000465823"]["pdf"].endswith("CRRPNota.pdf (hojas 2 a 3)")
    # A cada carpeta van solo las hojas de su nota (DS-23).
    una = _hojas(destino / "NCDGH338306" / "NC_NCDGH338306_HUS465618.pdf")
    dos = _hojas(destino / "NCDGH338307" / "NC_NCDGH338307_HUS465823.pdf")
    suelta = _hojas(destino / "NCDGH338310" / "NC_NCDGH338310_HUS466783.pdf")
    assert len(una) == 1 and "Nota Electronica: 338306" in una[0]
    assert len(dos) == 2 and all("Consecutivo: 277943" in h for h in dos)
    assert len(suelta) == 1 and "Nota Electronica: 338310" in suelta[0]
    import cargar_soportes_simed as css

    lista = css.cargar_lista_notas(destino / "lista_notas_acta_918.csv")
    assert lista == {"NCDGH338306", "NCDGH338307", "NCDGH338310"}
    assert "Piloto sugerido (la de menor valor sin avisos): nota 338310" in salida


def test_el_valor_que_no_cuadra_con_su_pdf_lo_dice(tmp_path):
    _crrpnota(
        tmp_path / "PDF_NC", "NC.pdf", [_del_918("338306", "277942", "HUS0000465618", 101344)]
    )
    _en_share(tmp_path, "NCDGH338306", "HUS465618", "101345.00")

    codigo, destino = _correr(tmp_path, "--numero-acta", "918")

    assert codigo == 1
    r = _reporte(destino)["HUS0000465618"]
    assert r["estado"] == "VALOR_NO_CUADRA"
    assert r["detalle"] == "La nota vale $101.345 y su PDF del DGH dice $101.344 en esta factura."
    assert not (destino / "NCDGH338306").exists()


def test_una_nota_de_otro_tercero_no_entra(tmp_path, capsys):
    """El bot es del Dispensario: una nota de otra entidad que nombra un acta 918
    no se sube al SIMED (DS-01)."""
    _crrpnota(
        tmp_path / "PDF_NC",
        "NC.pdf",
        [_del_918("338306", "277942", "HUS0000465618", 101344, tercero="800000000")],
    )
    (tmp_path / "share").mkdir()

    codigo, _ = _correr(tmp_path, "--numero-acta", "918")

    salida = capsys.readouterr().out
    assert codigo == 1
    assert "es del tercero 800000000, no del Dispensario (901541137): no entra." in salida
    assert "Ninguna nota confirmada de los PDF nombra el acta 918." in salida


def test_si_ninguna_nota_nombra_el_acta_lo_dice(tmp_path, capsys):
    _crrpnota(tmp_path / "PDF_NC", "NC.pdf", [ANULACION])
    (tmp_path / "share").mkdir()

    codigo, _ = _correr(tmp_path, "--numero-acta", "919")

    salida = capsys.readouterr().out
    assert codigo == 1
    assert "Ninguna nota confirmada de los PDF nombra el acta 919." in salida


def test_la_misma_nota_dos_veces_se_avisa_y_se_usa_una(tmp_path, capsys):
    nota = _del_918("338306", "277942", "HUS0000465618", 101344)
    _crrpnota(tmp_path / "PDF_NC", "A.pdf", [nota])
    _crrpnota(tmp_path / "PDF_NC", "B.pdf", [nota])
    _en_share(tmp_path, "NCDGH338306", "HUS465618", "101344.00")

    codigo, destino = _correr(tmp_path, "--numero-acta", "918")

    salida = capsys.readouterr().out
    assert codigo == 0, salida
    assert "La nota 277942 viene dos veces (A.pdf y B.pdf): se usa la primera." in salida
    assert _reporte(destino)["HUS0000465618"]["estado"] == "LISTA"


def test_un_pdf_que_no_abre_queda_en_el_reporte_y_no_tumba_la_corrida(tmp_path):
    """Puede ser una nota del acta que no se pudo leer: no se calla."""
    _crrpnota(
        tmp_path / "PDF_NC", "NC.pdf", [_del_918("338306", "277942", "HUS0000465618", 101344)]
    )
    (tmp_path / "PDF_NC" / "roto.pdf").write_bytes(b"")
    _en_share(tmp_path, "NCDGH338306", "HUS465618", "101344.00")

    codigo, destino = _correr(tmp_path, "--numero-acta", "918")

    assert codigo == 1
    with (destino / "reporte_notas_acta_918.csv").open(encoding="utf-8-sig") as fh:
        filas = list(csv.DictReader(fh))
    assert {(r["estado"], r["factura"]) for r in filas} == {
        ("LISTA", "HUS0000465618"),
        ("PDF_ILEGIBLE", ""),
    }
    assert any("roto.pdf" in r["detalle"] for r in filas)


def test_desde_los_pdf_pide_el_numero_del_acta(tmp_path, capsys):
    (tmp_path / "PDF_NC").mkdir()

    codigo, _ = _correr(tmp_path)

    assert codigo == 2
    assert "Con --desde-los-pdf hace falta --numero-acta" in capsys.readouterr().out


def test_un_pdf_de_varias_notas_tambien_sirve_con_el_reporte(tmp_path):
    """Partir el CRRPNota.pdf vale para las tres formas de correr el bot."""
    reporte = _reporte_dgh(
        tmp_path, [(277838, "NCDGH338198", "HUS0000456714", 31110, "Confirmado", ACTA_918)]
    )
    _crrpnota(
        tmp_path / "PDF_NC",
        "CRRPNota.pdf",
        [ANULACION, _del_918("338198", "277838", "HUS0000456714", 31110)],
    )
    _en_share(tmp_path, "NCDGH338198", "HUS456714", "31110.00")

    codigo = nad.main(
        [
            "--reporte-dgh",
            str(reporte),
            "--numero-acta",
            "918",
            "--pdfs",
            str(tmp_path / "PDF_NC"),
            "--destino",
            str(tmp_path / "NOTAS"),
            "--share",
            str(tmp_path / "share"),
        ]
    )

    assert codigo == 0
    hojas = _hojas(tmp_path / "NOTAS" / "NCDGH338198" / "NC_NCDGH338198_HUS456714.pdf")
    assert len(hojas) == 1 and "Consecutivo: 277838" in hojas[0]


# ─── El texto que de verdad saca pdfplumber de un PDF del acta 918 ──────────

# La NCDGH338308 del 23-11-2026, como la leyó pdfplumber 0.11.5 (el del PC),
# sin el nombre de quien la elaboró ni su CUDE.
TEXTO_338308 = """Fecha Actual : lunes, 23 noviembre 2026
Página 1/1
NIT 900.006.037-4
Elaboró : USUARIO DE PRUEBA
Confirmó : USUARIO DE PRUEBA Nota Electronica: 338308
cude-de-prueba
NOTA Credito N° 277944
Consecutivo: 277944 Estado: Confirmado
Tercero: 901541137 DISPENSARIO MEDICO BUCARAMANGA
Fecha: 23/11/2026 Naturaleza: Credito
Estado Confirmado Valor: $ 2.677.455,00
VIGENCIA ACTUAL | ADMINISTRATIVO | SE REALIZA NC SEGÚN ACTA DE CONCILIACION Nº 918 DEL 18/11/2026 | EN
CONCILIACION LA ESE HUS ACEPTA GLOSA PARCIAL POR VALOR DE $979.289 SEGÚN FACTURA DE COMPRA. LA EPS LEVANTA LA
DIFERENCIA // VIGENCIA ACTUAL | ADMINISTRATIVO | SE REALIZA NC SEGÚN ACTA DE CONCILIACION Nº 918 DEL
Observaciones:18/11/2026 | EN CONCILIACION LA ESE HUS ACEPTA GLOSA PARCIAL POR VALOR DE $230.597 SEGÚN FACTURA DE COMPRA. LA
EPS LEVANTA LA DIFERENCIA.
Valor: DOS MILLONES SEISCIENTOS SETENTA Y SIETE MIL CUATROCIENTOS CINCUENTA Y CINCO PESOS CON CERO CTVS M/Cte.
CONCEPTOS
Concepto Cuenta Centro de Costo Naturaleza Valor
GLOSA VIGENCIA REFACTURACION FACT
220 48089008 510215 Debito $ 2.677.455,00
ACTUAL-MVC VIG ANTERIOR
FACTURAS
Factura Fecha Nota Electronica Vencimiento Cuenta Valor
HUS0000465836 20/01/2026 338308 19/02/2026 13191501 $ 2.677.455,00
Nombre reporte: CRRPNota Usuario Id. :PRUEBA"""


def test_lee_la_nota_338308_como_la_saca_pdfplumber():
    nota = nad._nota_del_texto(Path("NC 277944-FRA465836.pdf"), TEXTO_338308)

    assert (nota.ne, nota.nota_credito, nota.consecutivo) == ("338308", "277944", "277944")
    assert (nota.estado, nota.naturaleza, nota.tercero) == ("Confirmado", "Credito", DISPENSARIO)
    assert nota.valor == 2_677_455  # no el «Debito» del renglón del concepto
    assert nota.facturas == [("HUS0000465836", 2_677_455)]
    assert "Observaciones" not in nota.texto
    assert nad._nombra_el_acta("918").search(nota.texto)
    assert not nad._nombra_el_acta("91").search(nota.texto)


@pytest.mark.parametrize("naturaleza", ["Credito", "Crédito", "CREDITO"])
def test_la_naturaleza_se_lee_con_o_sin_tilde(tmp_path, naturaleza):
    _crrpnota(
        tmp_path / "PDF_NC",
        "NC.pdf",
        [_del_918("338306", "277942", "HUS0000465618", 101344, naturaleza=naturaleza)],
    )
    pdfs = nad.leer_pdfs(tmp_path / "PDF_NC")

    _, facturas, avisos, del_acta = nad.leer_notas_de_los_pdf(pdfs, "918")

    assert [f.factura for f in facturas] == ["HUS0000465618"] and not avisos
    assert [p.consecutivo for p in del_acta] == ["277942"]


# ── Otra entidad del mismo programa: el Hospital Naval de Cartagena (24-11-2026) ──
# Yesid pidió subir la nota 277775 (acta 920) al portal de la Armada
# (armada.tool.com.co), el mismo programa del SIMED. La nota es del tercero
# 901541021, y sin --tercero el bot la dejaba por fuera, como manda DS-01 para
# el Dispensario.

HONAC = "901541021"


def _del_920(ne: str, consecutivo: str, factura: str, valor: int) -> dict:
    """Una nota del acta 920 con la observación del PDF de la 277775."""
    pesos = f"{valor:,}".replace(",", ".")
    return {
        "ne": ne,
        "consecutivo": consecutivo,
        "factura": factura,
        "valor": valor,
        "tercero": HONAC,
        "nombre_tercero": "HOSPITAL NAVAL NIVEL III DE CARTAGENA",
        "observacion": [
            "Observaciones:VIGENCIA ACTUAL | ADMINISTRATIVO | SE REALIZA NC SEGUN ACTA DE",
            "CONCILIACION Nº 920 DE 19/11/2026 | EN CONCILIACION LA ESE HUS ACEPTA GLOSA TOTAL",
            f"POR VALOR DE ${pesos}, POR CONCEPTO DE MVC EN EL SERVICIO.",
        ],
    }


def test_la_nota_del_hospital_naval_entra_con_su_tercero(tmp_path, capsys):
    _crrpnota(
        tmp_path / "PDF_NC",
        "NOTA_277775.pdf",
        [_del_920("338135", "277775", "HUS0000551353", 215700)],
    )
    _en_share(tmp_path, "NCDGH338135", "HUS551353", "215700.00")

    codigo, destino = _correr(tmp_path, "--numero-acta", "920", "--tercero", HONAC)

    assert codigo == 0, capsys.readouterr().out
    carpeta = destino / "NCDGH338135"
    for nombre in (
        "NC_NCDGH338135_HUS551353.pdf",
        "XML_NCDGH338135_HUS551353.xml",
        "CUV_NCDGH338135_HUS551353.json",
    ):
        assert (carpeta / nombre).is_file(), nombre
    with (destino / "reporte_notas_acta_920.csv").open(encoding="utf-8-sig") as fh:
        reporte = {r["factura"]: r for r in csv.DictReader(fh)}
    assert reporte["HUS0000551353"]["estado"] == "LISTA"
    import cargar_soportes_simed as css

    assert css.cargar_lista_notas(destino / "lista_notas_acta_920.csv") == {"NCDGH338135"}
    halladas = css.buscar_carpetas(destino, solo="338135")
    assert [(h["nota"], h["factura"]) for h in halladas] == [("NCDGH338135", "HUS551353")]


def test_sin_tercero_la_del_hospital_naval_no_entra(tmp_path, capsys):
    _crrpnota(
        tmp_path / "PDF_NC",
        "NOTA_277775.pdf",
        [_del_920("338135", "277775", "HUS0000551353", 215700)],
    )
    (tmp_path / "share").mkdir()

    codigo, _ = _correr(tmp_path, "--numero-acta", "920")

    salida = capsys.readouterr().out
    assert codigo == 1
    assert "es del tercero 901541021, no del Dispensario (901541137): no entra." in salida


def test_con_el_tercero_del_hospital_naval_la_del_dispensario_no_entra(tmp_path, capsys):
    _crrpnota(
        tmp_path / "PDF_NC", "NC.pdf", [_del_918("338306", "277942", "HUS0000465618", 101344)]
    )
    (tmp_path / "share").mkdir()

    codigo, _ = _correr(tmp_path, "--numero-acta", "918", "--tercero", HONAC)

    salida = capsys.readouterr().out
    assert codigo == 1
    assert (
        "es del tercero 901541137, no del Hospital Naval de Cartagena (901541021): no entra."
        in salida
    )


def test_un_tercero_que_no_se_conoce_se_nombra_por_su_nit(tmp_path, capsys):
    _crrpnota(
        tmp_path / "PDF_NC", "NC.pdf", [_del_918("338306", "277942", "HUS0000465618", 101344)]
    )
    (tmp_path / "share").mkdir()

    _correr(tmp_path, "--numero-acta", "918", "--tercero", "800000000")

    assert "no del tercero pedido (800000000): no entra." in capsys.readouterr().out


def test_el_tercero_tiene_que_ser_un_nit(tmp_path, capsys):
    (tmp_path / "PDF_NC").mkdir()

    codigo, _ = _correr(tmp_path, "--numero-acta", "920", "--tercero", "armada")

    assert codigo == 2
    assert "--tercero tiene que ser un NIT, por ejemplo 901541021." in capsys.readouterr().out
