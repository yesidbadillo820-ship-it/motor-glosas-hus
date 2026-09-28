"""El auditor forense cuando Anthropic y Gemini no responden.

28-09-2026, sexta corrida de la HUS0000538275. Registro del PC, en las tres
glosas: el auditor forense leyó 5 PDF del servidor y luego

    [AUDITOR-FORENSE] Error red Anthropic:
    [AUDITOR-FORENSE] Gemini-PDF: Gemini HTTP 402: … prepayment credits are depleted …
    [AUDITOR-FORENSE] Gemini-IMG fallo: Gemini HTTP 402: …

Anthropic: la red del hospital corta la conexión en el saludo TLS
(«curl: (35) Recv failure: Connection was reset»). Gemini: sin saldo. El
dictamen salió sin el mapa de folios y la pantalla no lo dijo.

Decisiones de Yesid (28-09):
- avisarlo en «Revisado»;
- no insistir: si Gemini dice «sin saldo» con el PDF, no se prueba con
  imágenes (la misma cuenta), y el pre-pass no vuelve a probar en 10 minutos
  el proveedor que falló por red, saldo o clave;
- si fallan los dos, el mapa lo arma Groq con el texto ya extraído.
"""

from __future__ import annotations

import httpx
import pytest

import app.services.auditor_forense as af

# El error combinado tal como lo arma `auditar_forense` con lo de la sexta corrida.
ERROR_SEXTA_CORRIDA = (
    "Anthropic: Error red Anthropic: ConnectError: . "
    "Gemini-PDF: Gemini-PDF: Gemini HTTP 402: {'error': {'code': 402, 'message': "
    "'Your prepayment credits are depleted.', 'status': 'RESOURCE_EXHAUSTED'}}. "
    "Gemini-IMG: Gemini HTTP 402: RESOURCE_EXHAUSTED"
)
PDFS = [("EPI_900006037_HUS538275.pdf", b"%PDF-1.4\n" + b"x" * 2048)]
# Menos de 5 letras, el auditor forense no pregunta nada a nadie.
PREGUNTA = "mapa de folios de los soportes"


@pytest.fixture(autouse=True)
def _sin_memoria(monkeypatch):
    af._olvidar_proveedores_caidos()
    monkeypatch.setattr(af, "_buscar_cache_forense", lambda clave: None)
    monkeypatch.setattr(af, "_guardar_cache_forense", lambda *a, **k: None)
    yield
    af._olvidar_proveedores_caidos()


class TestElMotivoParaElAuditor:
    def test_lo_de_la_sexta_corrida(self):
        assert (
            af.motivo_legible(ERROR_SEXTA_CORRIDA) == "Anthropic: sin conexión; Gemini: sin saldo"
        )

    def test_cuando_no_se_volvio_a_intentar(self):
        error = (
            "Todos los proveedores con vision/PDF fallaron. Anthropic: sin intentar: sin "
            "conexión hace menos de 10 minutos. Gemini-PDF: sin intentar: sin saldo hace "
            "menos de 10 minutos. Gemini-IMG: no intentado."
        )
        assert af.motivo_legible(error) == (
            "Anthropic: sin conexión, no se volvió a intentar; "
            "Gemini: sin saldo, no se volvió a intentar"
        )

    def test_sin_claves_y_otros_errores(self):
        assert af.motivo_legible("Anthropic: no configurado. Gemini-PDF: no intentado.") == (
            "Anthropic: sin clave; Gemini: sin clave"
        )
        assert af.motivo_legible("Sin soportes disponibles para esta factura") == (
            "Sin soportes disponibles para esta factura"
        )

    def test_anthropic_sin_saldo_y_clave_rechazada(self):
        assert "Anthropic: sin saldo" in af.motivo_legible(
            "Anthropic: HTTP 400: Your credit balance is too low. Gemini-PDF: no intentado."
        )
        assert "Anthropic: clave rechazada" in af.motivo_legible(
            "Anthropic: HTTP 401: invalid x-api-key. Gemini-PDF: no intentado."
        )


def _proveedores_caidos(monkeypatch) -> dict:
    """Anthropic corta la conexión y Gemini responde sin saldo, como en el PC."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-prueba")
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-prueba")
    llamadas = {"anthropic": 0, "gemini": 0, "imagenes": 0}

    async def _post(self, url, **k):
        llamadas["anthropic"] += 1
        raise httpx.ConnectError("")

    async def _completar(self, **k):
        llamadas["gemini"] += 1
        raise RuntimeError(
            "Gemini HTTP 402: Your prepayment credits are depleted. RESOURCE_EXHAUSTED"
        )

    def _a_imagenes(*a, **k):
        llamadas["imagenes"] += 1
        return [b"png"]

    monkeypatch.setattr(httpx.AsyncClient, "post", _post)
    monkeypatch.setattr("app.services.gemini_service.GeminiService.completar", _completar)
    monkeypatch.setattr("app.services.pdf_to_images.pdfs_a_imagenes_combinadas", _a_imagenes)
    return llamadas


class TestNoInsistir:
    @pytest.mark.asyncio
    async def test_sin_saldo_no_se_prueba_con_imagenes(self, monkeypatch):
        llamadas = _proveedores_caidos(monkeypatch)
        res = await af.auditar_forense("HUS0000538275", PREGUNTA, pdfs_raw=PDFS)
        assert llamadas == {"anthropic": 1, "gemini": 1, "imagenes": 0}
        assert "Gemini-IMG: no intentado, la misma cuenta ya falló (sin saldo)" in res["error"]
        assert "ConnectError" in res["error"]  # el registro ya dice qué pasó

    @pytest.mark.asyncio
    async def test_el_pre_pass_no_vuelve_a_probar_en_10_minutos(self, monkeypatch):
        llamadas = _proveedores_caidos(monkeypatch)
        await af.auditar_forense("HUS0000538275", PREGUNTA, pdfs_raw=PDFS, saltar_caidos=True)
        segunda = await af.auditar_forense(
            "HUS0000538275", PREGUNTA, pdfs_raw=PDFS, saltar_caidos=True
        )
        assert llamadas == {"anthropic": 1, "gemini": 1, "imagenes": 0}
        assert af.motivo_legible(segunda["error"]) == (
            "Anthropic: sin conexión, no se volvió a intentar; "
            "Gemini: sin saldo, no se volvió a intentar"
        )

    @pytest.mark.asyncio
    async def test_el_panel_de_preguntas_siempre_intenta(self, monkeypatch):
        llamadas = _proveedores_caidos(monkeypatch)
        await af.auditar_forense("HUS0000538275", PREGUNTA, pdfs_raw=PDFS, saltar_caidos=True)
        await af.auditar_forense("HUS0000538275", "¿hay epicrisis?", pdfs_raw=PDFS)
        assert llamadas["anthropic"] == 2 and llamadas["gemini"] == 2

    @pytest.mark.asyncio
    async def test_pasados_los_10_minutos_se_vuelve_a_probar(self, monkeypatch):
        llamadas = _proveedores_caidos(monkeypatch)
        await af.auditar_forense("HUS0000538275", PREGUNTA, pdfs_raw=PDFS, saltar_caidos=True)
        ahora = af.time.time()
        monkeypatch.setattr(af.time, "time", lambda: ahora + af.ESPERA_TRAS_FALLA_S + 1)
        await af.auditar_forense("HUS0000538275", PREGUNTA, pdfs_raw=PDFS, saltar_caidos=True)
        assert llamadas["anthropic"] == 2

    @pytest.mark.asyncio
    async def test_una_demora_no_marca_al_proveedor_como_caido(self, monkeypatch):
        """Un tiempo de espera agotado no es la red cortada: el siguiente
        análisis vuelve a intentar."""
        monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-prueba")
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)

        async def _lento(self, url, **k):
            raise httpx.ReadTimeout("")

        monkeypatch.setattr(httpx.AsyncClient, "post", _lento)
        await af.auditar_forense("HUS0000538275", PREGUNTA, pdfs_raw=PDFS, saltar_caidos=True)
        assert af._sigue_caido("anthropic") == ""


def _groq(monkeypatch, contenido: str | None, llamadas: list | None = None):
    """Anthropic y Gemini caídos (por `auditar_forense`) y Groq respondiendo."""
    monkeypatch.setenv("GROQ_API_KEY", "gsk-prueba")

    async def _fallan(**k):
        return {"html": "", "error": ERROR_SEXTA_CORRIDA}

    monkeypatch.setattr(af, "auditar_forense", _fallan)

    async def _post(self, url, **k):
        if llamadas is not None:
            llamadas.append(k["json"])
        if contenido is None:
            raise httpx.ConnectError("")
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": contenido}}]},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", _post)


TEXTO_EXTRAIDO = (
    "═══ SOPORTE AUTO (EPI): EPI_900006037_HUS538275.pdf ═══\n\n--- PÁG 1 ---\n"
    "EPICRISIS. MAMOPLASTIA DE REDUCCIÓN BILATERAL. SE DEJAN DRENES BILATERALES."
)


class TestElMapaConGroq:
    @pytest.mark.asyncio
    async def test_si_fallan_los_dos_el_mapa_lo_arma_groq(self, monkeypatch):
        llamadas: list = []
        _groq(
            monkeypatch,
            "<h3>2. EVIDENCIA CLÍNICA Y DOCUMENTAL</h3><ul><li>EPI_900006037_HUS538275.pdf, "
            "PÁG 1: mamoplastia de reducción bilateral con drenes.</li></ul>",
            llamadas,
        )
        ev = await af.evidencia_para_dictamen(
            "HUS0000538275", "CL0101 - estancia", pdfs_raw=PDFS, contexto_pdf_texto=TEXTO_EXTRAIDO
        )
        assert "mamoplastia de reducción bilateral con drenes" in ev["evidencia"]
        assert ev["respaldo_texto"] is True
        assert "groq/" in ev["modelo"] and "forense-texto" in ev["modelo"]
        # Por qué salió del texto: se conserva para la pantalla.
        assert af.motivo_legible(ev["error"]) == "Anthropic: sin conexión; Gemini: sin saldo"
        # A Groq le va el texto ya extraído, con la aclaración de las páginas.
        mensaje = llamadas[0]["messages"][1]["content"]
        assert "EPICRISIS. MAMOPLASTIA" in mensaje
        assert "no un folio impreso" in mensaje

    @pytest.mark.asyncio
    async def test_el_mapa_de_groq_no_se_come_el_espacio_de_los_soportes(self, monkeypatch):
        renglones = "".join(
            f"<li>EPI, PÁG {i}: hallazgo número {i} del expediente.</li>" for i in range(400)
        )
        _groq(monkeypatch, f"<h3>2. EVIDENCIA CLÍNICA Y DOCUMENTAL</h3><ul>{renglones}</ul>")
        ev = await af.evidencia_para_dictamen(
            "HUS0000538275", "CL0101", pdfs_raw=PDFS, contexto_pdf_texto=TEXTO_EXTRAIDO
        )
        assert len(ev["evidencia"]) <= af._TOPE_MAPA_CON_GROQ + 100
        assert ev["evidencia"].endswith("para no quitarle espacio a los soportes)")

    @pytest.mark.asyncio
    async def test_si_groq_tambien_falla_se_dice(self, monkeypatch):
        _groq(monkeypatch, None)
        ev = await af.evidencia_para_dictamen(
            "HUS0000538275", "CL0101", pdfs_raw=PDFS, contexto_pdf_texto=TEXTO_EXTRAIDO
        )
        assert ev["evidencia"] == ""
        assert "Groq: ConnectError" in ev["error"]

    @pytest.mark.asyncio
    async def test_sin_texto_no_hay_con_que(self, monkeypatch):
        llamadas: list = []
        _groq(monkeypatch, "<p>no debería llamarse</p>", llamadas)
        ev = await af.evidencia_para_dictamen("HUS0000538275", "CL0101", pdfs_raw=PDFS)
        assert ev["evidencia"] == "" and not llamadas
        assert "sin texto extraído" in ev["error"]
