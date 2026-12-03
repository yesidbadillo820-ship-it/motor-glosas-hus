"""Los soportes se leen una sola vez, y solo las hojas que se usan (03-12-2026).

LO QUE PASABA. El 01-12-2026 «⚡ Analizar todos» iba a 1,6 minutos por análisis en la
factura de POSITIVA (163 análisis para 330 renglones) y no alcanzó a terminar antes de
las 5. Al leer el recorrido de un análisis salieron dos cosas que no dependen de la IA:

1. `PdfService` sacaba el texto de TODAS las hojas de cada soporte y se quedaba con unas
   7.000 letras: las dos primeras hojas, el comienzo de las del medio y las dos últimas.
   Medido aquí con un PDF armado de 300 hojas: 24 segundos para quedarse con 7.070 letras.
2. Eso mismo se repetía en cada glosa de la factura: los mismos archivos, leídos enteros
   otra vez, hasta cinco por análisis.

LO QUE CAMBIA. Solo se leen las hojas que entran en el texto, y lo que ya se leyó de un
archivo (los mismos bytes) no se vuelve a leer mientras el motor esté prendido. El texto
que sale es el mismo, letra por letra: lo comprueba `TestEsElMismoTexto` contra la forma
de antes, copiada abajo.
"""

from __future__ import annotations

import asyncio
import io

import pdfplumber
import pytest
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.services import pdf_service
from app.services.pdf_service import PdfService


# Cada prueba arranca sin nada leído: `tests/conftest.py`, `_soportes_sin_recordar`.


def _pdf(hojas: int, renglones: int = 6, con_tabla: bool = False, sello: str = "") -> bytes:
    """Un PDF armado a propósito: `hojas` hojas con `renglones` renglones cada una."""
    buf = io.BytesIO()
    estilos = getSampleStyleSheet()
    cosas = []
    for n in range(1, hojas + 1):
        cosas.append(Paragraph(f"EVOLUCION MEDICA HOJA {n} {sello}", estilos["Heading3"]))
        for k in range(renglones):
            cosas.append(
                Paragraph(
                    f"Renglon {k} de la hoja {n}: paciente estable, se continua manejo.",
                    estilos["BodyText"],
                )
            )
        if con_tabla:
            tabla = Table(
                [["Hora", "TA", "FC"]] + [[f"{h:02d}:00", "120/80", "78"] for h in range(3)]
            )
            tabla.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey)]))
            cosas += [Spacer(1, 6), tabla]
        cosas.append(PageBreak())
    SimpleDocTemplate(buf, pagesize=letter).build(cosas)
    return buf.getvalue()


def _como_antes(file_content: bytes) -> str:
    """La forma de antes del 03-12-2026, copiada tal cual: todas las hojas."""
    paginas = []
    with pdfplumber.open(io.BytesIO(file_content)) as pdf:
        for i, page in enumerate(pdf.pages):
            txt = page.extract_text() or ""
            for table in page.extract_tables() or []:
                for row in table:
                    txt += " | ".join([str(c).replace("\n", " ") if c else "" for c in row]) + "\n"
            paginas.append(f"\n--- PÁG {i + 1} ---\n{txt}")
    if not paginas:
        return ""
    if len(paginas) <= 4:
        return "".join(paginas)
    inicio = "".join(paginas[:2])
    fin = "".join(paginas[-2:])
    medio = "".join(paginas[2:-2])
    return (
        inicio[:3000]
        + "\n...[PÁGINAS INTERMEDIAS OMITIDAS PARA AHORRAR MEMORIA DE IA]...\n"
        + medio[:2000]
        + "\n...\n"
        + fin[:2000]
    )


class TestEsElMismoTexto:
    @pytest.mark.parametrize("hojas", [1, 2, 3, 4, 5, 6, 7, 12, 40])
    @pytest.mark.parametrize("con_tabla", [False, True])
    def test_letra_por_letra(self, hojas, con_tabla):
        datos = _pdf(hojas, con_tabla=con_tabla)
        assert PdfService()._procesar_pdf_sync(datos) == _como_antes(datos)

    @pytest.mark.parametrize("renglones", [1, 3, 30])
    def test_con_hojas_cortas_y_largas(self, renglones):
        """Con hojas de pocas letras, el medio necesita varias hojas para llenarse; con
        hojas largas, le basta una."""
        datos = _pdf(15, renglones=renglones)
        assert PdfService()._procesar_pdf_sync(datos) == _como_antes(datos)

    def test_el_medio_que_no_alcanza_a_llenarse(self):
        """Seis hojas de un renglón: las dos del medio no llegan a 2.000 letras."""
        datos = _pdf(6, renglones=1)
        texto = PdfService()._procesar_pdf_sync(datos)
        assert texto == _como_antes(datos)
        assert "HOJA 3" in texto and "HOJA 4" in texto


class _Contadas:
    """Cuenta qué hojas se le piden a pdfplumber."""

    def __init__(self, monkeypatch):
        self.hojas: list[int] = []
        original = pdfplumber.page.Page.extract_text
        contadas = self

        def extract_text(pagina, *a, **k):
            contadas.hojas.append(pagina.page_number)
            return original(pagina, *a, **k)

        monkeypatch.setattr(pdfplumber.page.Page, "extract_text", extract_text)


class TestSoloLasHojasQueSeUsan:
    def test_de_cuarenta_hojas_lee_las_que_entran(self, monkeypatch):
        contadas = _Contadas(monkeypatch)
        datos = _pdf(40, renglones=30)
        PdfService()._procesar_pdf_sync(datos)
        # Las dos primeras, la tercera y la cuarta (con ellas el medio ya pasa de 2.000
        # letras) y las dos últimas. Antes eran las 40.
        assert sorted(contadas.hojas) == [1, 2, 3, 4, 39, 40]

    def test_con_hojas_cortas_sigue_hasta_llenar_el_medio(self, monkeypatch):
        contadas = _Contadas(monkeypatch)
        datos = _pdf(40, renglones=3)
        texto = PdfService()._procesar_pdf_sync(datos)
        leidas = sorted(contadas.hojas)
        assert leidas[:2] == [1, 2] and leidas[-2:] == [39, 40]
        assert 5 < len(leidas) < 40  # varias del medio, y no todas
        assert texto == _como_antes(datos)

    def test_hasta_cuatro_hojas_se_leen_todas(self, monkeypatch):
        contadas = _Contadas(monkeypatch)
        PdfService()._procesar_pdf_sync(_pdf(4))
        assert sorted(contadas.hojas) == [1, 2, 3, 4]


class TestLoQueNoSePuedeLeer:
    def test_lo_que_no_es_un_pdf_sale_vacio(self):
        assert PdfService()._procesar_pdf_sync(b"no soy un pdf") == ""

    def test_si_pdfplumber_falla_en_una_hoja_que_se_usa_lee_el_otro_lector(self, monkeypatch):
        """El respaldo de siempre (PyPDF2), ahora también solo con las hojas que entran, y
        sin las hojas repetidas que dejaba el lector que falló a medio camino."""

        def _falla(pagina, *a, **k):
            raise ValueError("hoja dañada")

        monkeypatch.setattr(pdfplumber.page.Page, "extract_text", _falla)
        texto = PdfService()._procesar_pdf_sync(_pdf(12, renglones=30))
        assert texto.count("--- PÁG 1 ---") == 1
        assert "HOJA 1\n" in texto and "HOJA 12\n" in texto
        assert "PÁGINAS INTERMEDIAS OMITIDAS" in texto


class TestElMismoArchivoNoSeLeeDosVeces:
    def _contar_lecturas(self, monkeypatch) -> list[int]:
        lecturas: list[int] = []
        original = PdfService._procesar_pdf_sync

        def _procesar(self_, file_content):
            lecturas.append(len(file_content))
            return original(self_, file_content)

        monkeypatch.setattr(PdfService, "_procesar_pdf_sync", _procesar)
        return lecturas

    def test_la_segunda_vez_no_vuelve_a_leer(self, monkeypatch):
        lecturas = self._contar_lecturas(monkeypatch)
        datos = _pdf(8, renglones=30)
        primera = asyncio.run(PdfService().extraer(datos))
        # Otra glosa de la misma factura: otro `PdfService`, los mismos bytes.
        segunda = asyncio.run(PdfService().extraer(bytes(datos)))
        assert primera == segunda and "HOJA 1\n" in primera
        assert len(lecturas) == 1

    def test_otro_archivo_si_se_lee(self, monkeypatch):
        lecturas = self._contar_lecturas(monkeypatch)
        uno = asyncio.run(PdfService().extraer(_pdf(3, sello="UNO")))
        otro = asyncio.run(PdfService().extraer(_pdf(3, sello="OTRO")))
        assert "UNO" in uno and "OTRO" in otro and "UNO" not in otro
        assert len(lecturas) == 2

    def test_lo_que_salio_vacio_se_vuelve_a_intentar(self, monkeypatch):
        """Un archivo que no se pudo leer no queda recordado como «vacío»."""
        lecturas = self._contar_lecturas(monkeypatch)
        for _ in range(2):
            assert asyncio.run(PdfService().extraer(b"no soy un pdf")) == ""
        assert len(lecturas) == 2

    def test_con_ocr_el_texto_nativo_tampoco_se_repite(self, monkeypatch):
        lecturas = self._contar_lecturas(monkeypatch)
        datos = _pdf(8, renglones=30)
        for _ in range(3):
            texto, metodo = asyncio.run(PdfService().extraer_con_ocr(datos, anthropic_api_key=""))
            assert metodo == "nativo" and "HOJA 1\n" in texto
        assert len(lecturas) == 1

    def test_lo_recordado_tiene_tope(self, monkeypatch):
        monkeypatch.setattr(pdf_service, "_LEIDOS_MAX", 3)
        lecturas = self._contar_lecturas(monkeypatch)
        archivos = [_pdf(2, sello=f"ARCHIVO{n}") for n in range(5)]
        for datos in archivos:
            asyncio.run(PdfService().extraer(datos))
        assert len(pdf_service._LEIDOS) == 3
        # El más viejo salió: si vuelve, se lee otra vez. El más nuevo, no.
        asyncio.run(PdfService().extraer(archivos[-1]))
        assert len(lecturas) == 5
        asyncio.run(PdfService().extraer(archivos[0]))
        assert len(lecturas) == 6


class TestElOcrQueYaSePagoNoSeRepite:
    """Un soporte escaneado: el OCR es una llamada de pago y tarda. El mismo archivo no se
    manda dos veces mientras el motor esté prendido."""

    def _escaneado(self) -> bytes:
        return _pdf(1, renglones=0)  # un solo título: menos de 300 letras

    def test_el_resultado_del_ocr_se_recuerda(self, monkeypatch):
        llamadas: list[int] = []

        async def _ocr(self_, pdf_bytes, api_key, model):
            llamadas.append(len(pdf_bytes))
            return "TEXTO LEIDO POR EL OCR " * 30

        monkeypatch.setattr(PdfService, "_ocr_anthropic", _ocr)
        datos = self._escaneado()
        for _ in range(3):
            texto, metodo = asyncio.run(PdfService().extraer_con_ocr(datos, anthropic_api_key="k"))
            assert metodo == "anthropic-vision" and texto.startswith("TEXTO LEIDO POR EL OCR")
        assert len(llamadas) == 1

    def test_si_el_ocr_no_respondio_se_vuelve_a_intentar(self, monkeypatch):
        """«vacio» no se recuerda: cuando el proveedor vuelva, el soporte se lee."""
        llamadas: list[int] = []

        async def _ocr(self_, pdf_bytes, api_key, model):
            llamadas.append(1)
            raise RuntimeError("HTTP 402 sin saldo")

        monkeypatch.setattr(PdfService, "_ocr_anthropic", _ocr)
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        datos = self._escaneado()
        for _ in range(2):
            _texto, metodo = asyncio.run(PdfService().extraer_con_ocr(datos, anthropic_api_key="k"))
            assert metodo == "vacio"
        assert len(llamadas) == 2

    def test_el_corte_de_red_sigue_deteniendo_la_glosa(self, monkeypatch):
        """El cortacircuito del 03-09-2026 no cambia: un corte en el OCR de Gemini sube."""

        async def _corte(self_, pdf_bytes, api_key, model):
            raise ConnectionResetError("[WinError 10054]")

        monkeypatch.setattr(PdfService, "_ocr_gemini", _corte)
        with pytest.raises(pdf_service.ErrorOCR):
            asyncio.run(PdfService().extraer_con_ocr(self._escaneado(), gemini_api_key="k"))


class TestDosGlosasDeLaMismaFactura:
    """Lo que pasa en «Analizar todos»: cada glosa de la factura pide los mismos soportes
    del servidor. La segunda ya no los vuelve a leer."""

    FACTURA = "HUS0000990077"

    @pytest.fixture
    def servidor(self, monkeypatch, tmp_path):
        import app.services.soportes_autodiscovery_service as sas

        soportes = []
        for nombre, tipo, hojas in (("HEV_990077.pdf", "HEV", 30), ("EPI_990077.pdf", "EPI", 6)):
            ruta = tmp_path / nombre
            ruta.write_bytes(_pdf(hojas, renglones=30, sello=nombre))
            soportes.append(
                {
                    "nombre_archivo": nombre,
                    "ruta": str(ruta),
                    "tipo_codigo": tipo,
                    "tipo": "historia_clinica" if tipo == "HEV" else "epicrisis",
                }
            )

        class _Indice:
            def lookup(self_, factura, auto_rebuild=True):
                return soportes if factura == self.FACTURA else []

        monkeypatch.setattr(sas, "get_indexer", lambda: _Indice())
        return soportes

    def test_la_segunda_glosa_no_vuelve_a_leer_los_soportes(self, servidor, monkeypatch):
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        lecturas: list[int] = []
        original = PdfService._procesar_pdf_sync

        def _procesar(self_, file_content):
            lecturas.append(len(file_content))
            return original(self_, file_content)

        monkeypatch.setattr(PdfService, "_procesar_pdf_sync", _procesar)

        async def _dos_glosas():
            una = await _extraer_soportes_del_servidor(
                self.FACTURA, "", "r1", codigo_glosa="CL0101"
            )
            otra = await _extraer_soportes_del_servidor(
                self.FACTURA, "", "r2", codigo_glosa="SO0101"
            )
            return una, otra

        una, otra = asyncio.run(_dos_glosas())
        assert "SOPORTE AUTO (HEV): HEV_990077.pdf" in una and "SOPORTE AUTO (EPI)" in una
        # Los dos archivos, una vez cada uno: antes eran cuatro lecturas.
        assert len(lecturas) == 2
        # Y a la segunda glosa le llega el mismo texto de cada soporte.
        for nombre in ("HEV_990077.pdf", "EPI_990077.pdf"):
            trozo = f"EVOLUCION MEDICA HOJA 1 {nombre}"
            assert trozo in una and trozo in otra

    def test_si_el_archivo_cambia_en_el_servidor_se_lee_el_nuevo(self, servidor, monkeypatch):
        from pathlib import Path

        from app.api.routers.analizar import _extraer_soportes_del_servidor

        async def _leer():
            return await _extraer_soportes_del_servidor(
                self.FACTURA, "", "r", codigo_glosa="CL0101"
            )

        antes = asyncio.run(_leer())
        Path(servidor[0]["ruta"]).write_bytes(_pdf(30, renglones=30, sello="CORREGIDA"))
        despues = asyncio.run(_leer())
        assert "CORREGIDA" not in antes and "CORREGIDA" in despues
