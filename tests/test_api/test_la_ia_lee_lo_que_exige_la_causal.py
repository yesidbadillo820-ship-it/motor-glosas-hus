"""La IA lee del expediente lo que exige la causal.

28-09-2026, quinta corrida de la HUS0000538275. El CL0101 (GL-4650) es una
glosa de estancia: la entidad dice que el procedimiento era ambulatorio y que
la internación no hacía falta. La respuesta solo defendió la autonomía médica,
sin la razón clínica de la estancia.

El lector de soportes le daba a la IA a lo sumo 3 documentos, en un orden
fijo (historia clínica, RIPS y factura). La epicrisis no estaba en la lista,
aunque la pantalla decía «La causal CL0101 exige la historia clínica y la
epicrisis». Hay otro camino, el pre-pass del auditor forense, que sí lee la
epicrisis con Claude cuando el PC tiene clave de Anthropic y le pasa a la IA
un mapa de folios. Si corrió en esa corrida no se sabe desde aquí.

Decisión de Yesid: primero lo que exige la causal, después el orden del
auditor forense, hasta 5. El RIPS, el XML y el CUV solo entran si la causal
los pide.

Lo que ajustó la revisión del 28-09:
- el OCR, que se cobra, solo para lo que exige la causal;
- los archivos que no son texto no entran;
- el código se saca con la misma limpieza que usa el servicio.

En una glosa «simple» el prompt corta los soportes a 12.000 caracteres, así
que a la IA le caben dos: la historia y la epicrisis.

Lo que ajustó la revisión de la descripción quirúrgica y el XML (28-09):
- del XML se lee uno solo, y solo si es de esta factura;
- una factura escaneada que el OCR no pudo leer no cuenta como leída;
- el resumen del XML dice de qué factura es, pone el total primero y avisa
  cuántos renglones no cupieron;
- la historia clínica paga OCR solo si la causal no pide nada, como antes;
- la factura en XML (FEV_…xml) se lee como el XML de la DIAN, no como el PDF.
"""

from __future__ import annotations

import html
import io
import re
from unittest.mock import AsyncMock, MagicMock

import pytest

import app.services.soportes_autodiscovery_service as sas
from app.services.auditor_forense import escoger_soportes_para_el_dictamen

FACTURA = "HUS0000538275"
AU0601 = (
    "AU0601 - El número de dispositivos médicos que vienen relacionados en la factura de venta "
    "en salud presenta diferencia con lo autorizado, sin la debida justificación - CUPS FMQ943 - "
    "DRENAJE DE SILICONA X 19 FR SIN CONECTOR-REF: 2230 - Valor objetado: $ 804.000 - DRENAJE DE "
    "SILICONA NO SIEMPRE ES OBLIGATORIO NI RUTINARIO EN CIRUGÍAS PRIMARIAS SIMPLES"
)
CL0101 = (
    "CL0101 - El cargo por estancia sea en observación de urgencias o habitación, que viene "
    "relacionado en los soportes de la factura de venta en salud no es pertinente - CUPS "
    "129A02H - INTERNACION ADULTOS COMPLEJIDAD ALTA HABITACION MULTIPLE - Valor objetado: "
    "$ 438.400 - NO PERTIENENTE LA INTERNACION PROCEDIMIENTO AMBULATORIO"
)

# El expediente real de la factura, tal como lo lista la pantalla (28-09).
EXPEDIENTE = [
    ("factura_electronica", "FEV_900006037_HUS538275.pdf"),
    ("historia_clinica", "HEV_900006037_HUS538275.pdf"),
    ("rips", "RIPS_900006037_HUS538275.json"),
    ("comprobante_recibido_cobro", "CRC_900006037_HUS538275.pdf"),
    ("xml_cufe", "XML_900006037_HUS538275.xml"),
    ("cuv", "CUV_900006037_HUS538275.json"),
    ("otro", "DQX_900006037_HUS538275.pdf"),  # descripción quirúrgica
    ("epicrisis", "EPI_900006037_HUS538275.pdf"),
    ("hoja_administracion_medicamentos", "HAM_900006037_HUS538275.pdf"),
    ("otros_procedimientos", "OPF_900006037_HUS538275.pdf"),
    ("pde", "PDE_900006037_HUS538275.pdf"),
    ("pdx", "PDX_900006037_HUS538275.pdf"),
    ("otro", "RAN_900006037_HUS538275.pdf"),  # registro de anestesia
]


def _soportes(carpeta=None, expediente=EXPEDIENTE) -> list[dict]:
    salida = []
    for tipo, nombre in expediente:
        ruta = f"/share/{nombre}"
        if carpeta is not None:
            archivo = carpeta / nombre
            # Más de 100 bytes: el lector salta los archivos vacíos.
            archivo.write_bytes(b"%PDF-1.4\n" + nombre.encode() + b"\n" + b"x" * 200)
            ruta = str(archivo)
        salida.append(
            {
                "tipo": tipo,
                "tipo_codigo": "OTRO" if tipo == "otro" else nombre.split("_")[0],
                "nombre_archivo": nombre,
                "ruta": ruta,
            }
        )
    return salida


def _prefijos(soportes: list[dict], n: int = 5) -> list[str]:
    return [s["nombre_archivo"].split("_")[0] for s in soportes[:n]]


def _nombre(contenido: bytes) -> str:
    return contenido.decode("utf-8", "ignore").split("\n")[1]


class TestQueSeLeeSegunLaCausal:
    def test_el_cl0101_lee_la_epicrisis(self):
        """La glosa de estancia: la historia y la epicrisis van primero, y
        después la descripción quirúrgica (decisión de Yesid, 28-09)."""
        assert _prefijos(escoger_soportes_para_el_dictamen(_soportes(), "CL0101")) == [
            "HEV",
            "EPI",
            "DQX",
            "FEV",
            "HAM",
        ]

    @pytest.mark.parametrize("codigo", ["AU0601", "AU0602"])
    def test_las_de_autorizacion_leen_la_descripcion_quirurgica(self, codigo):
        """El drenaje y la sutura están en la descripción quirúrgica: va
        justo después de la historia (decisión de Yesid, 28-09)."""
        elegidos = _prefijos(escoger_soportes_para_el_dictamen(_soportes(), codigo))
        assert elegidos[:2] == ["HEV", "DQX"]

    def test_la_dqx_no_depende_del_orden_alfabetico(self):
        """La revisión del 28-09: con otro anexo «otro» cuyo nombre fuera
        antes (CIN_…), la DQX salía del top 5. Ahora la reconoce su nombre."""
        expediente = EXPEDIENTE + [("otro", "CIN_900006037_HUS538275.pdf")]
        for codigo in ("AU0601", "AU0602", "CL0101"):
            elegidos = _prefijos(
                escoger_soportes_para_el_dictamen(_soportes(None, expediente), codigo)
            )
            assert "DQX" in elegidos, codigo

    @pytest.mark.parametrize("codigo", ["CL0101", "AU0601", ""])
    def test_el_rips_el_xml_y_el_cuv_no_son_relleno(self, codigo):
        tipos = {s["tipo"] for s in escoger_soportes_para_el_dictamen(_soportes(), codigo)}
        assert not tipos & {"rips", "xml_cufe", "cuv"}

    def test_en_tarifas_el_xml_es_el_respaldo_de_la_factura(self):
        """Decisión de Yesid (28-09): el XML va justo detrás del PDF de la
        factura; quien lee lo salta si la factura sí se leyó."""
        elegidos = escoger_soportes_para_el_dictamen(_soportes(), "TA0201")
        assert _prefijos(elegidos, 2) == ["FEV", "XML"]
        assert "rips" not in {s["tipo"] for s in elegidos}

    def test_si_la_causal_pide_el_rips_entra(self):
        """FA pide la factura y el RIPS: van primero, con el XML de respaldo
        de la factura entre los dos."""
        assert _prefijos(escoger_soportes_para_el_dictamen(_soportes(), "FA0101"), 3) == [
            "FEV",
            "XML",
            "RIPS",
        ]

    def test_sin_codigo_manda_el_orden_del_forense(self):
        assert _prefijos(escoger_soportes_para_el_dictamen(_soportes(), ""), 2) == ["HEV", "EPI"]

    def test_un_soporte_sin_ruta_no_se_ofrece(self):
        sin_ruta = [{"tipo": "epicrisis", "nombre_archivo": "EPI_x.pdf", "ruta": ""}]
        assert escoger_soportes_para_el_dictamen(sin_ruta, "CL0101") == []


def _indice(monkeypatch, soportes):
    class _Indice:
        def lookup(self, factura, auto_rebuild=True):
            return soportes if factura == FACTURA else []

    monkeypatch.setattr(sas, "get_indexer", lambda: _Indice())


@pytest.fixture
def expediente_en_el_share(monkeypatch, tmp_path):
    """Los 13 archivos de la factura, con texto propio (no escaneados): cada
    uno le da a la IA su nombre seguido de algo más de 5.000 caracteres."""
    _indice(monkeypatch, _soportes(tmp_path))

    async def _nativo(self, contenido):
        return _nombre(contenido) + " " + "texto clínico " * 400

    async def _con_ocr(self, contenido, **k):
        return await _nativo(self, contenido), "nativo"

    monkeypatch.setattr("app.services.pdf_service.PdfService.extraer", _nativo)
    monkeypatch.setattr("app.services.pdf_service.PdfService.extraer_con_ocr", _con_ocr)


class TestLoQueRecibeLaIA:
    @pytest.mark.asyncio
    async def test_el_cl0101_recibe_la_epicrisis_y_no_el_rips(self, expediente_en_el_share):
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        contexto = await _extraer_soportes_del_servidor(FACTURA, "", "t", codigo_glosa="CL0101")
        assert contexto.count("═══ SOPORTE AUTO") == 5
        assert "SOPORTE AUTO (EPI): EPI_900006037_HUS538275.pdf" in contexto
        assert "SOPORTE AUTO (HEV)" in contexto
        assert "(RIPS)" not in contexto and "(CUV)" not in contexto

    @pytest.mark.asyncio
    async def test_sin_codigo_la_epicrisis_tambien_llega(self, expediente_en_el_share):
        """Sin código se usa el orden del forense, que ya tenía la epicrisis
        adelante. Lo que no puede volver es el orden fijo de 3."""
        from app.api.routers.analizar import MAX_SOPORTES_AUTO, _extraer_soportes_del_servidor

        assert MAX_SOPORTES_AUTO == 5
        contexto = await _extraer_soportes_del_servidor(FACTURA, "", "t")
        assert "SOPORTE AUTO (EPI)" in contexto

    @pytest.mark.asyncio
    async def test_en_una_glosa_simple_la_epicrisis_llega_al_prompt(self, expediente_en_el_share):
        """Lo que de verdad lee la IA: el prompt corta los soportes a 12.000
        caracteres en una glosa «simple» (GLOSA_SOPORTES_MAX_CHARS_SIMPLE). Le
        caben la historia y la epicrisis, la descripción quirúrgica entra a
        medias, y la factura y la hoja de medicamentos quedan por fuera."""
        from app.api.routers.analizar import _extraer_soportes_del_servidor
        from app.services.glosa_ia_prompts import build_user_prompt

        contexto = await _extraer_soportes_del_servidor(FACTURA, "", "t", codigo_glosa="CL0101")
        prompt = build_user_prompt(
            texto_glosa=CL0101, contexto_pdf=contexto, codigo="CL0101", eps="DISPENSARIO MEDICO"
        )
        assert "SOPORTE AUTO (EPI): EPI_900006037_HUS538275.pdf" in prompt
        # La tercera, la descripción quirúrgica, alcanza a entrar a medias.
        assert "DQX_900006037_HUS538275.pdf" in prompt
        assert "SOPORTE AUTO (FEV)" not in prompt
        assert "SOPORTE AUTO (HAM)" not in prompt

    @pytest.mark.asyncio
    async def test_en_una_de_autorizacion_la_descripcion_quirurgica_llega_al_prompt(
        self, expediente_en_el_share
    ):
        """AU0601 (el drenaje): la historia y la descripción quirúrgica."""
        from app.api.routers.analizar import _extraer_soportes_del_servidor
        from app.services.glosa_ia_prompts import build_user_prompt

        contexto = await _extraer_soportes_del_servidor(FACTURA, "", "t", codigo_glosa="AU0601")
        prompt = build_user_prompt(
            texto_glosa=AU0601, contexto_pdf=contexto, codigo="AU0601", eps="DISPENSARIO MEDICO"
        )
        assert "SOPORTE AUTO (HEV)" in prompt
        assert "SOPORTE AUTO (OTRO): DQX_900006037_HUS538275.pdf" in prompt

    @pytest.mark.asyncio
    async def test_el_ocr_solo_para_lo_que_exige_la_causal(self, monkeypatch, tmp_path):
        """Todo escaneado. El OCR se cobra: se le pasa a la historia, a la
        epicrisis y a la descripción quirúrgica, que se piden en el CL0101; lo
        demás no se lee."""
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        _indice(monkeypatch, _soportes(tmp_path))
        con_ocr: list[str] = []

        async def _sin_texto_propio(self, contenido):
            return ""

        async def _ocr(self, contenido, **k):
            if k.get("con_pago") is False:  # P-87: sin la lectura de pago
                return "", "vacio"
            con_ocr.append(_nombre(contenido).split("_")[0])
            return _nombre(contenido) + " " + "x" * 400, "anthropic-vision"

        monkeypatch.setattr("app.services.pdf_service.PdfService.extraer", _sin_texto_propio)
        monkeypatch.setattr("app.services.pdf_service.PdfService.extraer_con_ocr", _ocr)
        # P-87: en el caso difícil, que es cuando se paga la lectura.
        contexto = await _extraer_soportes_del_servidor(
            FACTURA, "", "t", codigo_glosa="CL0101", con_lectura_de_pago=True
        )
        assert con_ocr == ["HEV", "EPI", "DQX"]
        assert contexto.count("═══ SOPORTE AUTO") == 3

    @pytest.mark.asyncio
    async def test_un_archivo_que_no_es_texto_no_entra(self, monkeypatch, tmp_path):
        """Una imagen con el número de la factura en el nombre queda como
        «otro» en el índice: al prompt entraría basura binaria."""
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        expediente = [
            ("otro", "AAA_900006037_HUS538275.jpg"),
            ("historia_clinica", "HEV_900006037_HUS538275.pdf"),
        ]
        _indice(monkeypatch, _soportes(tmp_path, expediente))

        async def _nativo(self, contenido):
            return _nombre(contenido) + " " + "texto clínico " * 40

        async def _con_ocr(self, contenido, **k):
            return await _nativo(self, contenido), "nativo"

        monkeypatch.setattr("app.services.pdf_service.PdfService.extraer", _nativo)
        monkeypatch.setattr("app.services.pdf_service.PdfService.extraer_con_ocr", _con_ocr)
        contexto = await _extraer_soportes_del_servidor(FACTURA, "", "t", codigo_glosa="CL0101")
        assert ".jpg" not in contexto
        assert contexto.count("═══ SOPORTE AUTO") == 1


# Una factura electrónica como la envía la DIAN: el documento adjunto con la
# firma digital adelante, el número de la factura (ParentDocumentID) y la
# factura embebida en un CDATA. Sintética.
RENGLONES_538275 = (
    ("FMQ943", "DRENAJE DE SILICONA X 19 FR SIN CONECTOR", "2", "804000.00"),
    ("FMQ0429", "POLICLIOXANONA 3.0 CON AGUJA CURVA CORTANTE", "1", "85000.00"),
)


def _renglones_xml(renglones) -> str:
    return "".join(
        f"""
  <cac:InvoiceLine>
    <cbc:InvoicedQuantity unitCode="94">{cantidad}</cbc:InvoicedQuantity>
    <cbc:LineExtensionAmount currencyID="COP">{valor}</cbc:LineExtensionAmount>
    <cac:Item>
      <cbc:Description>{descripcion}</cbc:Description>
      <cac:StandardItemIdentification><cbc:ID schemeID="999">{codigo}</cbc:ID></cac:StandardItemIdentification>
    </cac:Item>
  </cac:InvoiceLine>"""
        for codigo, descripcion, cantidad, valor in renglones
    )


def _factura_embebida(numero: str, renglones, total: str) -> str:
    return (
        f"<Invoice>\n  <cbc:ID>{numero}</cbc:ID>{_renglones_xml(renglones)}\n"
        "  <cac:LegalMonetaryTotal>"
        f'<cbc:PayableAmount currencyID="COP">{total}</cbc:PayableAmount>'
        "</cac:LegalMonetaryTotal>\n</Invoice>"
    )


def _xml_factura(
    numero: str = "HUS538275", renglones=RENGLONES_538275, total: str = "1327400.00"
) -> str:
    return (
        """<?xml version="1.0" encoding="utf-8"?>
<AttachedDocument xmlns:cac="urn:cac" xmlns:cbc="urn:cbc">
  <ext:UBLExtensions><ds:Signature>"""
        + ("MIIF" * 1500)
        + f"""</ds:Signature></ext:UBLExtensions>
  <cbc:ParentDocumentID>{numero}</cbc:ParentDocumentID>
  <cac:Attachment><cac:ExternalReference><cbc:Description><![CDATA[<?xml version="1.0"?>
{_factura_embebida(numero, renglones, total)}]]></cbc:Description></cac:ExternalReference></cac:Attachment>
</AttachedDocument>"""
    )


XML_FACTURA = _xml_factura()


def _pdf(paginas: int = 1, texto: str = "") -> bytes:
    """Un PDF de verdad. Sin texto es como un escaneado: no trae letras que
    leer, solo la imagen."""
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    hoja = canvas.Canvas(buf)
    for _ in range(paginas):
        for i in range(0, len(texto), 90):
            hoja.drawString(40, 800 - (i // 90) * 14, texto[i : i + 90])
        hoja.showPage()
    hoja.save()
    return buf.getvalue()


def _sin_claves_de_ocr(monkeypatch):
    """El OCR no puede correr: sin clave de Anthropic ni de Gemini (o sin saldo)."""
    from app.api.routers import analizar as ruta

    monkeypatch.setattr(ruta.cfg, "anthropic_api_key", "", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)


class TestElXmlDeRespaldo:
    """Decisión de Yesid (28-09): en tarifas, sin el PDF de la factura, el XML.
    Sus primeros miles de caracteres son la firma digital; se leen los
    renglones y el total."""

    def test_saca_los_renglones_y_el_total(self, tmp_path):
        from app.services.factura_xml import resumen_de_la_factura_xml

        ruta = tmp_path / "XML_900006037_HUS538275.xml"
        ruta.write_text(XML_FACTURA, encoding="utf-8")
        resumen = resumen_de_la_factura_xml(ruta)
        assert "FMQ943 · DRENAJE DE SILICONA X 19 FR SIN CONECTOR · cantidad 2" in resumen
        assert "valor 804000.00" in resumen
        assert "POLICLIOXANONA" in resumen
        assert "Total a pagar: 1327400.00" in resumen
        assert "MIIF" not in resumen  # nada de la firma

    def test_dice_de_que_factura_es_y_el_total_va_primero(self, tmp_path):
        from app.services.factura_xml import resumen_de_la_factura_xml

        ruta = tmp_path / "ad09000060370002600000002.xml"
        ruta.write_text(XML_FACTURA, encoding="utf-8")
        primera, segunda = resumen_de_la_factura_xml(ruta, factura=FACTURA).split("\n")[:2]
        assert primera == "Factura electrónica HUS538275, leída de su XML."
        assert segunda == "Total a pagar: 1327400.00"

    def test_el_xml_de_otra_factura_no_se_usa(self, tmp_path):
        """El índice le pega a una factura los XML sueltos de su carpeta, que
        pueden ser de otra (revisión del 28-09)."""
        from app.services.factura_xml import resumen_de_la_factura_xml

        ruta = tmp_path / "ad09000060370002600000001.xml"
        ruta.write_text(_xml_factura("HUS538999"), encoding="utf-8")
        assert resumen_de_la_factura_xml(ruta, factura=FACTURA) == ""
        assert resumen_de_la_factura_xml(ruta, factura="HUS0000538999")

    def test_sin_numero_no_se_puede_comprobar_que_sea_de_esta_factura(self, tmp_path):
        from app.services.factura_xml import resumen_de_la_factura_xml

        ruta = tmp_path / "sin_numero.xml"
        ruta.write_text(f"<Invoice>{_renglones_xml(RENGLONES_538275)}</Invoice>", encoding="utf-8")
        assert resumen_de_la_factura_xml(ruta, factura=FACTURA) == ""
        assert "FMQ943" in resumen_de_la_factura_xml(ruta)

    def test_una_factura_larga_se_corta_por_renglones_y_lo_dice(self, tmp_path):
        """120 renglones, el glosado en el puesto 100. Antes el corte a 5.000
        caracteres se llevaba el total y podía partir un valor, sin avisar."""
        from app.services.factura_xml import resumen_de_la_factura_xml

        renglones = [
            (
                f"INS{i:03d}",
                f"INSUMO NUMERO {i} DE LA CIRUGIA DE LA PACIENTE",
                "1",
                f"{1000 + i}.00",
            )
            for i in range(1, 121)
        ]
        renglones[99] = ("FMQ943", "DRENAJE DE SILICONA X 19 FR SIN CONECTOR", "2", "804000.00")
        ruta = tmp_path / "larga.xml"
        ruta.write_text(_xml_factura(renglones=renglones), encoding="utf-8")
        resumen = resumen_de_la_factura_xml(ruta, 5000, factura=FACTURA)
        assert len(resumen) <= 5000
        assert resumen.split("\n")[1] == "Total a pagar: 1327400.00"
        leidos = [r for r in resumen.split("\n") if r.startswith("- ")]
        assert 0 < len(leidos) < 120
        assert all(re.search(r"· valor \d+\.\d{2}$", r) for r in leidos)  # ninguno partido
        assert f"(Faltan {120 - len(leidos)} de los 120 renglones: no cupieron." in resumen
        assert "no quiere decir que no esté facturado" in resumen

    @pytest.mark.parametrize("forma", ["escapada", "sin prefijo", "con otro prefijo"])
    def test_la_factura_escapada_o_con_otros_prefijos(self, tmp_path, forma):
        """Como las lee tools/adres/factura_lectura.py (revisión del 28-09)."""
        from app.services.factura_xml import resumen_de_la_factura_xml

        embebida = _factura_embebida("HUS538275", RENGLONES_538275, "1327400.00")
        if forma == "escapada":
            texto = (
                "<AttachedDocument><cbc:ParentDocumentID>HUS538275</cbc:ParentDocumentID>"
                "<cac:Attachment><cac:ExternalReference><cbc:Description>"
                + html.escape(embebida)
                + "</cbc:Description></cac:ExternalReference></cac:Attachment></AttachedDocument>"
            )
        elif forma == "sin prefijo":
            texto = re.sub(r"<(/?)(?:cac|cbc):", r"<\1", embebida)
        else:
            texto = re.sub(r"<(/?)(?:cac|cbc):", r"<\1ns2:", embebida)
        ruta = tmp_path / "factura.xml"
        ruta.write_text(texto, encoding="utf-8")
        resumen = resumen_de_la_factura_xml(ruta, factura=FACTURA)
        assert "FMQ943 · DRENAJE DE SILICONA X 19 FR SIN CONECTOR · cantidad 2" in resumen
        assert "Total a pagar: 1327400.00" in resumen

    def test_sin_renglones_no_inventa_nada(self, tmp_path):
        from app.services.factura_xml import resumen_de_la_factura_xml

        ruta = tmp_path / "vacio.xml"
        ruta.write_text("<Invoice><cbc:ID>1</cbc:ID></Invoice>", encoding="utf-8")
        assert resumen_de_la_factura_xml(ruta) == ""
        assert resumen_de_la_factura_xml(tmp_path / "no_existe.xml") == ""

    @pytest.mark.asyncio
    async def test_con_la_factura_no_se_lee_el_xml(self, expediente_en_el_share, tmp_path):
        """El XML es de verdad: sin el salto, sus renglones entrarían."""
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        (tmp_path / "XML_900006037_HUS538275.xml").write_text(XML_FACTURA, encoding="utf-8")
        contexto = await _extraer_soportes_del_servidor(FACTURA, "", "t", codigo_glosa="TA0201")
        assert "FEV_900006037_HUS538275.pdf" in contexto
        assert "XML_900006037" not in contexto
        assert "Renglones de la factura electrónica" not in contexto

    @pytest.mark.asyncio
    async def test_sin_la_factura_se_leen_los_renglones_del_xml(self, monkeypatch, tmp_path):
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        (tmp_path / "FEV_900006037_HUS538275.pdf").write_bytes(b"")  # 0 KB, como los hay
        (tmp_path / "XML_900006037_HUS538275.xml").write_text(XML_FACTURA, encoding="utf-8")
        hev = tmp_path / "HEV_900006037_HUS538275.pdf"
        hev.write_bytes(b"%PDF-1.4\nHEV_900006037_HUS538275.pdf\n" + b"x" * 200)
        _indice(
            monkeypatch,
            [
                {"tipo": t, "tipo_codigo": c, "nombre_archivo": n, "ruta": str(tmp_path / n)}
                for t, c, n in (
                    ("factura_electronica", "FEV", "FEV_900006037_HUS538275.pdf"),
                    ("xml_cufe", "AD", "XML_900006037_HUS538275.xml"),
                    ("historia_clinica", "HEV", "HEV_900006037_HUS538275.pdf"),
                )
            ],
        )

        async def _nativo(self, contenido):
            return _nombre(contenido) + " " + "texto clínico " * 40

        async def _con_ocr(self, contenido, **k):
            return await _nativo(self, contenido), "nativo"

        monkeypatch.setattr("app.services.pdf_service.PdfService.extraer", _nativo)
        monkeypatch.setattr("app.services.pdf_service.PdfService.extraer_con_ocr", _con_ocr)
        contexto = await _extraer_soportes_del_servidor(FACTURA, "", "t", codigo_glosa="TA0201")
        assert "Factura electrónica HUS538275, leída de su XML." in contexto
        assert "Renglones de la factura electrónica (del XML)" in contexto
        assert "FMQ943 · DRENAJE DE SILICONA" in contexto
        assert "MIIF" not in contexto
        assert "SOPORTE AUTO (HEV)" in contexto


def _texto_de_prueba(monkeypatch):
    async def _nativo(self, contenido):
        return _nombre(contenido) + " " + "texto clínico " * 40

    async def _con_ocr(self, contenido, **k):
        return await _nativo(self, contenido), "nativo"

    monkeypatch.setattr("app.services.pdf_service.PdfService.extraer", _nativo)
    monkeypatch.setattr("app.services.pdf_service.PdfService.extraer_con_ocr", _con_ocr)


class TestLoQueAjustoLaRevisionDelXml:
    """Revisión del 28-09 de la descripción quirúrgica y el XML."""

    @pytest.mark.asyncio
    async def test_el_xml_de_otra_factura_de_la_carpeta_no_entra(self, monkeypatch, tmp_path):
        """Con el índice de verdad: los ad….xml sin número en el nombre se le
        pegan a todas las facturas de su carpeta. En una carpeta con dos, el
        de la otra no puede llegar a la IA."""
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        raiz = tmp_path / "share"
        env = raiz / "8. AGOSTO 2026 - SOPORTES RADICACION" / "1. DD FACTURACION"
        env = env / "ESCANEO" / "DISPENSARIO MEDICO" / "ENV-225060-OK"
        env.mkdir(parents=True)
        (env / "FEV_900006037_HUS538275.pdf").write_bytes(b"")  # 0 KB
        (env / "HEV_900006037_HUS538275.pdf").write_bytes(
            b"%PDF-1.4\nHEV_900006037_HUS538275.pdf\n" + b"x" * 200
        )
        (env / "FEV_900006037_HUS538999.pdf").write_bytes(
            b"%PDF-1.4\nFEV_900006037_HUS538999.pdf\n" + b"x" * 200
        )
        otra = (("OTRA001", "RESONANCIA DE OTRO PACIENTE", "1", "7777777.00"),)
        (env / "ad09000060370002600000001.xml").write_text(
            _xml_factura("HUS538999", otra, "7777777.00"), encoding="utf-8"
        )
        (env / "ad09000060370002600000002.xml").write_text(XML_FACTURA, encoding="utf-8")
        monkeypatch.setattr(sas.SoportesIndexer, "_ruta_cache", lambda self: tmp_path / "i.json")
        indice = sas.SoportesIndexer(raiz=str(raiz))
        indice.rebuild()
        monkeypatch.setattr(sas, "get_indexer", lambda: indice)
        assert sum(s["tipo"] == "xml_cufe" for s in indice.lookup(FACTURA)) == 2
        _texto_de_prueba(monkeypatch)

        contexto = await _extraer_soportes_del_servidor(FACTURA, "", "t", codigo_glosa="TA0201")
        assert "RESONANCIA DE OTRO PACIENTE" not in contexto
        assert contexto.count("Renglones de la factura electrónica") == 1
        assert "Factura electrónica HUS538275, leída de su XML." in contexto

    @pytest.mark.asyncio
    async def test_se_lee_un_solo_xml(self, monkeypatch, tmp_path):
        """Dos XML de la misma factura: los renglones no van dos veces ni
        gastan dos de los cinco cupos."""
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        for nombre in ("ad09000060370002600000002.xml", "HUS538275.xml"):
            (tmp_path / nombre).write_text(XML_FACTURA, encoding="utf-8")
        _indice(
            monkeypatch,
            [
                {
                    "tipo": "xml_cufe",
                    "tipo_codigo": "AD",
                    "nombre_archivo": n,
                    "ruta": str(tmp_path / n),
                }
                for n in ("ad09000060370002600000002.xml", "HUS538275.xml")
            ],
        )
        _texto_de_prueba(monkeypatch)
        contexto = await _extraer_soportes_del_servidor(FACTURA, "", "t", codigo_glosa="TA0201")
        assert contexto.count("Renglones de la factura electrónica") == 1

    @pytest.mark.asyncio
    async def test_una_factura_escaneada_sin_ocr_no_le_cierra_el_paso_al_xml(
        self, monkeypatch, tmp_path
    ):
        """La factura en PDF es solo imagen y el OCR no puede correr. El lector
        de PDF de verdad devuelve las marcas de página, nada más: eso no es
        haberla leído, y entra el XML."""
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        _sin_claves_de_ocr(monkeypatch)
        (tmp_path / "FEV_900006037_HUS538275.pdf").write_bytes(_pdf())
        (tmp_path / "HUS538275.xml").write_text(XML_FACTURA, encoding="utf-8")
        _indice(
            monkeypatch,
            [
                {"tipo": t, "tipo_codigo": c, "nombre_archivo": n, "ruta": str(tmp_path / n)}
                for t, c, n in (
                    ("factura_electronica", "FEV", "FEV_900006037_HUS538275.pdf"),
                    ("xml_cufe", "AD", "HUS538275.xml"),
                )
            ],
        )
        contexto = await _extraer_soportes_del_servidor(FACTURA, "", "t", codigo_glosa="TA0201")
        assert "SOPORTE AUTO (FEV)" not in contexto
        assert "FMQ943 · DRENAJE DE SILICONA" in contexto

    @pytest.mark.asyncio
    async def test_un_escaneado_largo_no_entra_por_sus_marcas_de_pagina(
        self, monkeypatch, tmp_path
    ):
        """20 páginas sin texto: las marcas «--- PÁG n ---» sumaban más de 300
        caracteres y el documento entraba sin decir nada."""
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        _sin_claves_de_ocr(monkeypatch)
        (tmp_path / "HEV_900006037_HUS538275.pdf").write_bytes(
            _pdf(1, "EVOLUCION MEDICA PACIENTE EN POSOPERATORIO " * 12)
        )
        (tmp_path / "HAM_900006037_HUS538275.pdf").write_bytes(_pdf(20))
        _indice(
            monkeypatch,
            [
                {"tipo": t, "tipo_codigo": c, "nombre_archivo": n, "ruta": str(tmp_path / n)}
                for t, c, n in (
                    ("historia_clinica", "HEV", "HEV_900006037_HUS538275.pdf"),
                    ("hoja_administracion_medicamentos", "HAM", "HAM_900006037_HUS538275.pdf"),
                )
            ],
        )
        contexto = await _extraer_soportes_del_servidor(FACTURA, "", "t", codigo_glosa="CL0101")
        assert "SOPORTE AUTO (HEV)" in contexto
        assert "SOPORTE AUTO (HAM)" not in contexto

    @pytest.mark.asyncio
    @pytest.mark.parametrize("codigo, con_ocr", [("TA0201", ["FEV"]), ("", ["HEV"])])
    async def test_la_historia_paga_ocr_solo_si_la_causal_no_pide_nada(
        self, monkeypatch, tmp_path, codigo, con_ocr
    ):
        """Todo escaneado. En tarifas se paga el OCR de la factura, no el de la
        historia; sin causal, el de la historia, como antes del 28-09."""
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        _indice(monkeypatch, _soportes(tmp_path))
        pagados: list[str] = []

        async def _sin_texto_propio(self, contenido):
            return ""

        async def _ocr(self, contenido, **k):
            if k.get("con_pago") is False:  # P-87: sin la lectura de pago
                return "", "vacio"
            pagados.append(_nombre(contenido).split("_")[0])
            return _nombre(contenido) + " " + "x" * 400, "anthropic-vision"

        monkeypatch.setattr("app.services.pdf_service.PdfService.extraer", _sin_texto_propio)
        monkeypatch.setattr("app.services.pdf_service.PdfService.extraer_con_ocr", _ocr)
        # P-87: en el caso difícil, que es cuando se paga la lectura.
        await _extraer_soportes_del_servidor(
            FACTURA, "", "t", codigo_glosa=codigo, con_lectura_de_pago=True
        )
        assert pagados == con_ocr

    @pytest.mark.asyncio
    async def test_en_lo_corriente_no_se_paga_ninguna_lectura(self, monkeypatch, tmp_path):
        """P-87 (Yesid, 09-12-2026, G-73): «La lectura de pago del servidor solo en el
        caso complejo (PN-44); en lo demás, lo subido y la lectura gratuita». Todo
        escaneado y sin caso difícil: no se paga nada, y se dice qué no se leyó."""
        from app.api.routers.analizar import (
            _LECTURA_SOLO_EN_EL_CASO_DIFICIL,
            _extraer_soportes_del_servidor,
        )

        _indice(monkeypatch, _soportes(tmp_path))
        pagados: list[str] = []
        pedidos_sin_pago: list[str] = []

        async def _sin_texto_propio(self, contenido):
            return ""

        async def _ocr(self, contenido, **k):
            if k.get("con_pago") is False:
                pedidos_sin_pago.append(_nombre(contenido).split("_")[0])
                return "", "vacio"
            pagados.append(_nombre(contenido).split("_")[0])
            return _nombre(contenido) + " " + "x" * 400, "anthropic-vision"

        monkeypatch.setattr("app.services.pdf_service.PdfService.extraer", _sin_texto_propio)
        monkeypatch.setattr("app.services.pdf_service.PdfService.extraer_con_ocr", _ocr)
        avisos: list[str] = []
        no_leidos: list[tuple[str, str]] = []
        contexto = await _extraer_soportes_del_servidor(
            FACTURA, "", "t", codigo_glosa="CL0101", avisos=avisos, no_leidos=no_leidos
        )
        assert pagados == []
        assert pedidos_sin_pago == ["HEV", "EPI", "DQX"]
        assert "═══ SOPORTE AUTO" not in contexto
        assert [m for _n, m in no_leidos] == [_LECTURA_SOLO_EN_EL_CASO_DIFICIL] * 3
        assert len(avisos) == 1 and "P-87" in avisos[0] and "3 escaneados" in avisos[0]

    def test_un_fev_en_xml_es_el_respaldo_no_la_factura(self):
        """tools/radicar_facturacion.py nombra el XML FEV_…xml en ADRES y en
        DISPENSARIO_HUS_CORTO, y el índice lo toma por la factura."""
        expediente = EXPEDIENTE + [("factura_electronica", "FEV_900006037_HUS538275.xml")]
        tarifas = escoger_soportes_para_el_dictamen(_soportes(None, expediente), "TA0201")
        assert [(s["nombre_archivo"], s["tipo_para_la_ia"]) for s in tarifas[:2]] == [
            ("FEV_900006037_HUS538275.pdf", "factura_electronica"),
            ("FEV_900006037_HUS538275.xml", "xml_cufe"),
        ]
        estancia = escoger_soportes_para_el_dictamen(_soportes(None, expediente), "CL0101")
        assert "FEV_900006037_HUS538275.xml" not in [s["nombre_archivo"] for s in estancia]

    @pytest.mark.asyncio
    async def test_la_firma_del_fev_en_xml_no_llega_a_la_ia(self, monkeypatch, tmp_path):
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        (tmp_path / "FEV_900006037_HUS538275.pdf").write_bytes(
            b"%PDF-1.4\nFEV_900006037_HUS538275.pdf\n" + b"x" * 200
        )
        (tmp_path / "FEV_900006037_HUS538275.xml").write_text(XML_FACTURA, encoding="utf-8")
        _indice(
            monkeypatch,
            [
                {
                    "tipo": "factura_electronica",
                    "tipo_codigo": "FEV",
                    "nombre_archivo": n,
                    "ruta": str(tmp_path / n),
                }
                for n in ("FEV_900006037_HUS538275.pdf", "FEV_900006037_HUS538275.xml")
            ],
        )
        _texto_de_prueba(monkeypatch)
        contexto = await _extraer_soportes_del_servidor(FACTURA, "", "t", codigo_glosa="TA0201")
        assert contexto.count("═══ SOPORTE AUTO") == 1
        assert "MIIF" not in contexto


@pytest.mark.parametrize(
    "texto",
    [
        CL0101,
        # Con ruido, como el caso K: el servicio lo limpia antes de sacar el
        # código, y la ruta tiene que sacar el mismo.
        "&&&GLOSA///CL0101_ESTANCIA NO PERTINENTE - Valor objetado: $ 438.400",
    ],
)
def test_la_ruta_le_pasa_el_codigo_de_la_glosa(client, monkeypatch, texto):
    """La ruta de análisis saca el código del texto de la glosa y se lo pasa a
    quien escoge los documentos. Sin tocar el share ni el auditor forense: una
    factura que no existe, el índice vacío y el pre-pass apagado."""
    from app.api.deps import get_usuario_actual
    from app.api.routers import analizar as ruta
    from app.main import app
    from app.models.db import UsuarioRecord
    from app.models.schemas import GlosaResult

    monkeypatch.setenv("GLOSA_AUDITOR_FORENSE_PREPASS", "0")
    _indice(monkeypatch, [])
    servicio = MagicMock()
    servicio.analizar = AsyncMock(
        return_value=GlosaResult(
            tipo="RESPUESTA RE9901",
            resumen="Defensa técnica",
            dictamen="<div>Dictamen</div>",
            codigo_glosa="CL0101",
            valor_objetado="$ 438.400",
            paciente="N/A",
            mensaje_tiempo="EN TÉRMINOS",
            color_tiempo="green",
            score=80.0,
            dias_restantes=10,
            modelo_ia="mock/test",
        )
    )
    pedidos: list[str] = []

    async def _sin_share(
        numero_factura, contexto_pdf_existente, req_id, codigo_glosa="", avisos=None, **k
    ):
        pedidos.append(codigo_glosa)
        return ""

    monkeypatch.setattr(ruta, "_extraer_soportes_del_servidor", _sin_share)
    app.dependency_overrides[get_usuario_actual] = lambda: UsuarioRecord(
        id=1, email="auditor@hus.gov.co", nombre="Auditor", rol="AUDITOR", activo=1
    )
    app.dependency_overrides[ruta.get_glosa_service] = lambda: servicio
    try:
        resp = client.post(
            "/analizar",
            data={
                "eps": "DISPENSARIO MEDICO",
                "etapa": "RESPUESTA",
                "valor_aceptado": "0",
                "tabla_excel": texto,
                "numero_factura": "HUS0000000001",
            },
        )
    finally:
        app.dependency_overrides.pop(get_usuario_actual, None)
        app.dependency_overrides.pop(ruta.get_glosa_service, None)
    assert resp.status_code == 200, resp.text
    assert pedidos == ["CL0101"]
