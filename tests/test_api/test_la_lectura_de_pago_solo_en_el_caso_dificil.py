"""P-87 (Yesid, 09-12-2026, G-73: «R: de acuerdo con las 54. Hágalas con su prueba y
en PR en borrador»). Lo propuesto: «La lectura de pago del servidor solo en el caso
complejo (PN-44); en lo demás, lo subido y la lectura gratuita».

Los escaneados del servidor de radicación se leían con Anthropic o Gemini, que se pagan
cuando hay clave, en cualquier glosa. Y el auditor forense mandaba hasta 5 PDF del
servidor a esa misma lectura. Ahora eso es del caso difícil: lo que el administrador
pide con «IA de pago», lo que sube con «Lectura PDF avanzada» y lo que el detector
marca difícil (P-295). En lo demás se lee el texto que los PDF ya traen, y el mapa de
folios lo arma Groq con ese texto.
"""

from __future__ import annotations

import pytest

from app.api.routers import analizar as am
from app.services import auditor_forense, preferencia_ia
from app.services.pdf_service import PdfService

CORRIENTE = "SO3401 SOPORTES INCOMPLETOS. VALOR OBJETADO $85.000"
DIFICIL = "SO3401 SOPORTES INCOMPLETOS. VALOR OBJETADO $12.000.000"


class TestQueEsElCasoDificil:
    def test_la_glosa_corriente_no(self):
        assert am._se_ve_dificil(CORRIENTE) is False

    def test_desde_diez_millones_si(self):
        assert am._se_ve_dificil(DIFICIL) is True

    def test_con_tres_codigos_si(self):
        assert am._se_ve_dificil(CORRIENTE, num_codigos=3) is True

    def test_si_no_se_puede_evaluar_no_se_paga(self, monkeypatch):
        def _revienta(**k):
            raise RuntimeError("detector caído")

        monkeypatch.setattr(
            "app.services.routing_complejidad.detectar_complejidad_critica", _revienta
        )
        assert am._se_ve_dificil(DIFICIL) is False


@pytest.fixture
def lo_que_pasa(monkeypatch):
    """Anota con qué permiso se leyó el servidor, si se pidieron sus PDF para el
    forense y cómo se llamó al forense."""
    visto: dict = {"pdfs_del_servidor": 0}
    preferencia_ia.fijar(None, None, es_admin=False, cadena=[])

    async def _soportes(*a, **kw):
        visto["con_lectura_de_pago"] = kw.get("con_lectura_de_pago")
        return "\n\n═══ SOPORTE AUTO (HEV): HEV_prueba.pdf ═══\n\nTexto propio de la historia."

    async def _pdfs(*a, **kw):
        visto["pdfs_del_servidor"] += 1
        return [("HEV_prueba.pdf", b"%PDF-1.4 prueba")]

    async def _forense(*a, **kw):
        visto["solo_gratis"] = kw.get("solo_gratis")
        visto["pdfs_al_forense"] = len(kw.get("pdfs_raw") or [])
        return {"evidencia": "", "error": "sin mapa"}

    monkeypatch.setattr(am, "_extraer_soportes_del_servidor", _soportes)
    monkeypatch.setattr(am, "_inventario_de_soportes", lambda *a, **k: "")
    monkeypatch.setattr(am, "_pdfs_del_servidor_para_forense", _pdfs)
    monkeypatch.setattr(auditor_forense, "evidencia_para_dictamen", _forense)
    monkeypatch.setenv("GLOSA_AUDITOR_FORENSE_PREPASS", "1")
    yield visto
    preferencia_ia.fijar(None, None, es_admin=False, cadena=[])


async def _sumar(tabla_excel: str, pdfs_raw=None):
    return await am._sumar_los_soportes_del_servidor(
        numero_factura="HUS0000999301",
        tabla_excel=tabla_excel,
        contexto_pdf="",
        archivos_procesados=0,
        pdfs_raw=pdfs_raw,
        huellas_de_lo_subido=None,
        req_id="prueba-p87",
    )


class TestElServidorEnLoCorriente:
    @pytest.mark.asyncio
    async def test_sin_lectura_de_pago_y_el_mapa_lo_arma_groq(self, lo_que_pasa):
        await _sumar(CORRIENTE)
        assert lo_que_pasa["con_lectura_de_pago"] is False
        assert lo_que_pasa["pdfs_del_servidor"] == 0
        assert lo_que_pasa["solo_gratis"] is True
        assert lo_que_pasa["pdfs_al_forense"] == 0

    @pytest.mark.asyncio
    async def test_sin_soportes_del_servidor_no_hay_mapa(self, lo_que_pasa, monkeypatch):
        async def _nada(*a, **kw):
            lo_que_pasa["con_lectura_de_pago"] = kw.get("con_lectura_de_pago")
            return ""

        monkeypatch.setattr(am, "_extraer_soportes_del_servidor", _nada)
        await _sumar(CORRIENTE)
        assert "solo_gratis" not in lo_que_pasa, "sin folios no se gasta ni la llamada a Groq"


class TestElServidorEnElCasoDificil:
    @pytest.mark.asyncio
    async def test_por_el_detector(self, lo_que_pasa):
        await _sumar(DIFICIL)
        assert lo_que_pasa["con_lectura_de_pago"] is True
        assert lo_que_pasa["pdfs_del_servidor"] == 1
        assert lo_que_pasa["solo_gratis"] is False
        assert lo_que_pasa["pdfs_al_forense"] == 1

    @pytest.mark.asyncio
    async def test_por_la_ia_de_pago_del_administrador(self, lo_que_pasa):
        preferencia_ia.fijar(preferencia_ia.PAGO, None, es_admin=True, cadena=[])
        await _sumar(CORRIENTE)
        assert lo_que_pasa["con_lectura_de_pago"] is True
        assert lo_que_pasa["pdfs_del_servidor"] == 1

    @pytest.mark.asyncio
    async def test_con_los_pdf_subidos_capturados(self, lo_que_pasa):
        """«Lectura PDF avanzada» (o el caso difícil con PDF subidos) deja `pdfs_raw`:
        el forense lee esos, y el servidor puede pagar su lectura."""
        await _sumar(CORRIENTE, pdfs_raw=[("subido.pdf", b"%PDF-1.4 subido")])
        assert lo_que_pasa["con_lectura_de_pago"] is True
        assert lo_que_pasa["pdfs_del_servidor"] == 0
        assert lo_que_pasa["pdfs_al_forense"] == 1


class TestElForenseSoloGratis:
    @pytest.mark.asyncio
    async def test_no_llama_a_los_que_se_pagan(self, monkeypatch):
        pagados: list[str] = []

        async def _forense_de_pago(**kw):
            pagados.append("auditar_forense")
            return {"html": "<p>mapa</p>"}

        async def _groq(factura, pregunta, texto):
            return {"texto": "- HEV folio 3: nota de ingreso", "modelo": "groq", "cache_hit": False}

        monkeypatch.setattr(auditor_forense, "auditar_forense", _forense_de_pago)
        monkeypatch.setattr("app.services.forense_con_groq.mapa_con_groq", _groq)
        ev = await auditor_forense.evidencia_para_dictamen(
            factura="HUS0000999301",
            texto_glosa=CORRIENTE,
            pdfs_raw=[],
            contexto_pdf_texto="Texto propio de la historia.",
            solo_gratis=True,
        )
        assert pagados == []
        assert ev["respaldo_texto"] is True
        assert "folio 3" in ev["evidencia"]
        assert "P-87" in ev["error"]


class TestElOcrSinPago:
    @pytest.mark.asyncio
    async def test_un_escaneado_no_se_manda_a_leer(self, monkeypatch):
        from app.services import pdf_service

        pdf_service.olvidar_lo_leido()
        pagados: list[str] = []

        async def _sin_texto(self, contenido):
            return ""

        async def _anthropic(self, *a, **k):
            pagados.append("anthropic")
            return "texto leído"

        async def _gemini(self, *a, **k):
            pagados.append("gemini")
            return "texto leído"

        monkeypatch.setattr(PdfService, "extraer", _sin_texto)
        monkeypatch.setattr(PdfService, "_ocr_anthropic", _anthropic)
        monkeypatch.setattr(PdfService, "_ocr_gemini", _gemini)
        texto, metodo = await PdfService().extraer_con_ocr(
            b"%PDF-1.4 escaneado p87",
            anthropic_api_key="clave-de-prueba",
            gemini_api_key="clave-de-prueba",
            con_pago=False,
        )
        assert (texto, metodo) == ("", "vacio")
        assert pagados == []

    @pytest.mark.asyncio
    async def test_lo_que_ya_se_leyo_si_sirve(self, monkeypatch):
        """Si el mismo archivo ya se leyó en un caso difícil, ese texto no se vuelve a
        pagar, y sirve también en lo corriente."""
        from app.services import pdf_service

        pdf_service.olvidar_lo_leido()

        async def _sin_texto(self, contenido):
            return ""

        async def _anthropic(self, *a, **k):
            return "HISTORIA CLINICA LEIDA " * 20

        monkeypatch.setattr(PdfService, "extraer", _sin_texto)
        monkeypatch.setattr(PdfService, "_ocr_anthropic", _anthropic)
        contenido = b"%PDF-1.4 escaneado ya leido p87"
        await PdfService().extraer_con_ocr(contenido, anthropic_api_key="clave-de-prueba")
        texto, metodo = await PdfService().extraer_con_ocr(contenido, con_pago=False)
        assert metodo == "anthropic-vision"
        assert texto.startswith("HISTORIA CLINICA LEIDA")
        pdf_service.olvidar_lo_leido()
