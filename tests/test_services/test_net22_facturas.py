"""Las facturas expedidas, leídas de net22 (RF-01, 04-11-2026).

La forma de las carpetas es la de la revisión de octubre del 04-11: una carpeta
por factura en `<AAAAMM>\\FACTURAS_SALUD`, con los archivos de la DIAN (`fv`,
`ad`, `ar`) y una subcarpeta `RIPS` con el JSON y el resultado del validador
(`ResultadosDoker`, el CUV). Los datos son inventados.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from app.services import net22_facturas as n22


def factura_xml(numero: str, fecha: str, nit: str, nombre: str, valor: str) -> str:
    """Una factura de la DIAN con dos trampas: una fecha dentro de la firma y el
    NIT del hospital como vendedor."""
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
 xmlns:cac="urn:cac" xmlns:cbc="urn:cbc" xmlns:ext="urn:ext">
<ext:UBLExtensions><ext:UBLExtension><ext:ExtensionContent>
<cbc:IssueDate>2020-01-01</cbc:IssueDate><cbc:ID>FIRMA</cbc:ID>
</ext:ExtensionContent></ext:UBLExtension></ext:UBLExtensions>
<cbc:ID>{numero}</cbc:ID>
<cbc:IssueDate>{fecha}</cbc:IssueDate>
<cac:AccountingSupplierParty><cac:Party><cac:PartyTaxScheme>
<cbc:RegistrationName>E.S.E. HOSPITAL UNIVERSITARIO DE SANTANDER</cbc:RegistrationName>
<cbc:CompanyID schemeID="4" schemeName="31">900006037</cbc:CompanyID>
</cac:PartyTaxScheme></cac:Party></cac:AccountingSupplierParty>
<cac:AccountingCustomerParty><cac:Party><cac:PartyTaxScheme>
<cbc:RegistrationName>{nombre}</cbc:RegistrationName>
<cbc:CompanyID schemeID="1" schemeName="31">{nit}</cbc:CompanyID>
</cac:PartyTaxScheme></cac:Party></cac:AccountingCustomerParty>
<cac:LegalMonetaryTotal><cbc:PayableAmount currencyID="COP">{valor}</cbc:PayableAmount>
</cac:LegalMonetaryTotal>
<cac:InvoiceLine><cbc:ID>1</cbc:ID></cac:InvoiceLine>
</Invoice>"""


def _armar(raiz: Path, mes: str, numero: str, *, rips=True, cuv=True, pdf=True, xml=None):
    c = raiz / mes / "FACTURAS_SALUD" / numero
    c.mkdir(parents=True)
    if pdf:
        (c / "fv09000060370002600600464.pdf").write_bytes(b"%PDF-1.4")
    if xml is not None:
        (c / "fv09000060370002600600464.xml").write_text(xml, encoding="utf-8")
    (c / "ad09000060370002600600464.xml").write_text("<AttachedDocument/>", encoding="utf-8")
    (c / "ar09000060370002600600464.xml").write_text("<ApplicationResponse/>", encoding="utf-8")
    if rips:
        r = c / "RIPS"
        r.mkdir()
        (r / f"{numero}.json").write_text("{}", encoding="utf-8")
        (r / f"EnvioDoker_{numero}.json").write_text("{}", encoding="utf-8")
        if cuv:
            (r / f"ResultadosDoker_{numero}_1.json").write_text("{}", encoding="utf-8")
    return c


class TestLaCabeceraDelXml:
    def test_saca_fecha_comprador_y_total_sin_caer_en_las_trampas(self, tmp_path):
        ruta = tmp_path / "fv.xml"
        ruta.write_text(
            factura_xml(
                "HUS910001",
                "2026-10-30",
                "900156264",
                "NUEVA EMPRESA PROMOTORA DE SALUD S.A.",
                "100000.00",
            ),
            encoding="utf-8",
        )
        cab = n22.cabecera_de_la_factura(ruta)
        assert cab == {
            "numero": "HUS910001",
            "fecha": "2026-10-30",
            "nit": "900156264",
            "nombre": "NUEVA EMPRESA PROMOTORA DE SALUD S.A.",
            "valor": 100000.0,
        }

    def test_lo_que_no_trae_no_se_inventa(self, tmp_path):
        ruta = tmp_path / "fv.xml"
        ruta.write_text("<Invoice><cbc:ID>HUS1</cbc:ID></Invoice>", encoding="utf-8")
        assert n22.cabecera_de_la_factura(ruta) == {"numero": "HUS1"}

    def test_archivo_que_no_existe(self, tmp_path):
        assert "error" in n22.cabecera_de_la_factura(tmp_path / "no.xml")

    def test_el_nit_sin_digito_de_verificacion(self):
        assert n22.solo_digitos_nit("900.156.264-2") == "900156264"


class TestLaCarpetaDeLaFactura:
    def test_completa(self, tmp_path):
        c = _armar(tmp_path, "202611", "HUS910001", xml="<Invoice/>")
        rev = n22.revisar_carpeta(str(c))
        assert all(rev[k] for k in ("pdf", "xml", "adjunto", "respuesta", "rips", "cuv"))
        assert n22.faltan(rev) == []

    def test_sin_la_carpeta_rips(self, tmp_path):
        c = _armar(tmp_path, "202611", "HUS910002", rips=False, xml="<Invoice/>")
        assert n22.faltan(n22.revisar_carpeta(str(c))) == [
            "el RIPS",
            "el resultado del validador (CUV)",
        ]

    def test_con_rips_y_sin_el_resultado_del_validador(self, tmp_path):
        c = _armar(tmp_path, "202611", "HUS910003", cuv=False, xml="<Invoice/>")
        assert n22.faltan(n22.revisar_carpeta(str(c))) == ["el resultado del validador (CUV)"]

    def test_solo_el_xml_como_la_hus571133(self, tmp_path):
        c = tmp_path / "202610" / "FACTURAS_SALUD" / "HUS571133"
        c.mkdir(parents=True)
        (c / "fv09000060370002600600483.xml").write_text("<Invoice/>", encoding="utf-8")
        assert n22.faltan(n22.revisar_carpeta(str(c))) == [
            "el PDF de la factura",
            "el documento adjunto de la DIAN",
            "la respuesta de la DIAN",
            "el RIPS",
            "el resultado del validador (CUV)",
        ]


class TestLosMeses:
    def test_de_un_mes_a_otro(self):
        assert n22.meses_entre(date(2025, 11, 3), date(2026, 2, 1)) == [
            "202511",
            "202512",
            "202601",
            "202602",
        ]

    def test_sin_fechas(self):
        assert n22.meses_entre(None, date(2026, 1, 1)) == []


class TestLeerNet22:
    def _servidor(self, tmp_path):
        raiz = tmp_path / "net22"
        _armar(
            raiz,
            "202611",
            "HUS910001",
            xml=factura_xml("HUS910001", "2026-11-03", "900156264", "NUEVA EPS", "100000"),
        )
        _armar(raiz, "202611", "HUS0000910002", rips=False, xml="<Invoice/>")
        (raiz / "202611" / "FACTURAS_SALUD" / "OTRA_COSA").mkdir()
        return raiz

    def test_lee_las_facturas_del_mes(self, tmp_path):
        facturas, meta = n22.leer_net22(
            str(self._servidor(tmp_path)), ["202611", "202612"], ruta_cache=tmp_path / "c.json"
        )
        assert set(facturas) == {"910001", "910002"}
        f = facturas["910001"]
        assert (f["fecha"], f["nit"], f["valor"], f["mes"]) == (
            "2026-11-03",
            "900156264",
            100000.0,
            "202611",
        )
        assert facturas["910002"]["faltan"] == ["el RIPS", "el resultado del validador (CUV)"]
        assert meta["meses"] == ["202611"] and meta["sin_carpeta"] == ["202612"]

    def test_el_xml_se_lee_una_sola_vez(self, tmp_path, monkeypatch):
        raiz, cache = self._servidor(tmp_path), tmp_path / "c.json"
        n22.leer_net22(str(raiz), ["202611"], ruta_cache=cache)
        assert "910001" in json.loads(cache.read_text(encoding="utf-8"))
        llamadas = []
        original = n22.cabecera_de_la_factura
        monkeypatch.setattr(
            n22, "cabecera_de_la_factura", lambda r, *a: llamadas.append(r) or original(r)
        )
        facturas, _ = n22.leer_net22(str(raiz), ["202611"], ruta_cache=cache)
        assert llamadas == []
        assert facturas["910001"]["nit"] == "900156264"

    def test_sin_carpeta_configurada_lo_dice(self, tmp_path):
        facturas, meta = n22.leer_net22("", ["202611"], ruta_cache=tmp_path / "c.json")
        assert facturas == {} and not meta["leida"] and meta["motivo"]


class TestLaCarpetaPdf:
    """Listado de Yesid del 04-11-2026: `pdf\\2026\\10\\01\\HUS571114\\HUS571114.zip`
    y `ArchivosAdicionales.zip`, una carpeta por día."""

    def test_se_sabe_el_dia_y_se_marca_la_que_no_tiene(self, tmp_path):
        raiz = tmp_path / "net22"
        _armar(raiz, "202610", "HUS571114", xml="<Invoice/>")
        _armar(raiz, "202610", "HUS571115", xml="<Invoice/>")
        dia = raiz / "pdf" / "2026" / "10" / "01" / "HUS571114"
        dia.mkdir(parents=True)
        (dia / "HUS571114.zip").write_bytes(b"PK")
        (dia / "ArchivosAdicionales.zip").write_bytes(b"PK")
        facturas, meta = n22.leer_net22(str(raiz), ["202610"], ruta_cache=tmp_path / "c.json")
        assert facturas["571114"]["dia_pdf"] == "01"
        assert facturas["571114"]["faltan"] == []
        assert facturas["571115"]["faltan"] == ["su carpeta en net22\\pdf (los ZIP de la factura)"]
        assert meta["meses_sin_pdf"] == []

    def test_sin_la_carpeta_pdf_del_mes_no_se_marca_nada(self, tmp_path):
        raiz = tmp_path / "net22"
        _armar(raiz, "202610", "HUS571114", xml="<Invoice/>")
        facturas, meta = n22.leer_net22(str(raiz), ["202610"], ruta_cache=tmp_path / "c.json")
        assert facturas["571114"]["faltan"] == []
        assert meta["meses_sin_pdf"] == ["202610"]
