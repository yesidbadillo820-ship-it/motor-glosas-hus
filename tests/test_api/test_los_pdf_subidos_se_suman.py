"""Los PDF que sube el gestor se SUMAN a los soportes del servidor (MP-04).

Yesid, 19-10-2026: «P-75 - se suma». Antes, si lo subido traía más de 1.000
letras, `_extraer_soportes_del_servidor` devolvía vacío y la IA no leía nada
del servidor de radicación. Y aunque se sumara, el bloque de soportes del
prompt se cortaba desde el comienzo (12.000 letras en una glosa simple): con
un PDF subido grande, lo del servidor nunca llegaba. Ahora:

- se leen los dos, primero lo subido;
- un archivo que ya vino subido (mismo nombre) no se lee dos veces;
- el corte le guarda al servidor hasta el 40 % del cupo cuando hay PDF
  subidos; sin PDF subidos el corte es el de siempre.
"""

from __future__ import annotations

import pytest

import app.services.soportes_autodiscovery_service as sas
from app.services.glosa_ia_prompts import recortar_soportes_con_reparto

FACTURA = "HUS0000538275"
SUBIDO = "═══ DOCUMENTO: HC_SUBIDA.pdf ═══\n\n" + "historia subida por el gestor " * 120


@pytest.fixture
def servidor(monkeypatch, tmp_path):
    """Dos soportes en el servidor, con texto propio."""
    soportes = []
    for nombre, tipo in (("EPI_538275.pdf", "EPI"), ("HC_SUBIDA.pdf", "HEV")):
        ruta = tmp_path / nombre
        ruta.write_bytes(b"%PDF-1.4\n" + nombre.encode() * 50)
        soportes.append(
            {
                "nombre_archivo": nombre,
                "ruta": str(ruta),
                "tipo_codigo": tipo,
                "tipo": "epicrisis" if tipo == "EPI" else "historia_clinica",
            }
        )

    class _Indice:
        def lookup(self, factura, auto_rebuild=True):
            return soportes if factura == FACTURA else []

    monkeypatch.setattr(sas, "get_indexer", lambda: _Indice())

    async def _nativo(self, contenido):
        return "texto del servidor " * 60

    async def _con_ocr(self, contenido, **k):
        return await _nativo(self, contenido), "nativo"

    monkeypatch.setattr("app.services.pdf_service.PdfService.extraer", _nativo)
    monkeypatch.setattr("app.services.pdf_service.PdfService.extraer_con_ocr", _con_ocr)
    return soportes


class TestSeLeenLosDos:
    @pytest.mark.asyncio
    async def test_con_mas_de_mil_letras_subidas_el_servidor_igual_se_lee(self, servidor):
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        assert len(SUBIDO) > 1000
        contexto = await _extraer_soportes_del_servidor(FACTURA, SUBIDO, "t", codigo_glosa="CL0101")
        assert "SOPORTE AUTO (EPI): EPI_538275.pdf" in contexto, "antes salía vacío"

    @pytest.mark.asyncio
    async def test_lo_que_ya_vino_subido_no_se_lee_dos_veces(self, servidor):
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        contexto = await _extraer_soportes_del_servidor(FACTURA, SUBIDO, "t", codigo_glosa="CL0101")
        assert "HC_SUBIDA.pdf" not in contexto

    @pytest.mark.asyncio
    async def test_sin_nada_subido_sigue_igual(self, servidor):
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        contexto = await _extraer_soportes_del_servidor(FACTURA, "", "t", codigo_glosa="CL0101")
        assert contexto.count("═══ SOPORTE AUTO") == 2


class TestElCorteLeDejaCupoAlServidor:
    SERVIDOR = (
        "\n\n═══ SOPORTE AUTO (EPI): EPI_538275.pdf ═══\n\n" + "epicrisis del servidor " * 600
    )

    def test_con_un_pdf_subido_grande_el_servidor_llega(self):
        grande = "═══ DOCUMENTO: HC.pdf ═══\n\n" + "subido " * 4000
        texto = recortar_soportes_con_reparto(grande + self.SERVIDOR, 12_000)
        assert len(texto) <= 12_200
        assert "SOPORTE AUTO (EPI)" in texto, "antes el corte desde el comienzo lo dejaba por fuera"
        assert texto.count("epicrisis del servidor") * len("epicrisis del servidor ") >= 4_000

    def test_si_lo_subido_es_corto_el_servidor_usa_el_resto(self):
        corto = "═══ DOCUMENTO: ORDEN.pdf ═══\n\norden médica corta"
        texto = recortar_soportes_con_reparto(corto + self.SERVIDOR, 12_000)
        assert texto.startswith("═══ DOCUMENTO: ORDEN.pdf")
        assert len(texto) >= 11_900

    def test_sin_pdf_subidos_el_corte_es_el_de_siempre(self):
        inventario = "SOPORTES QUE DE VERDAD OBRAN EN EL EXPEDIENTE: EPI\n"
        contexto = inventario + self.SERVIDOR
        assert recortar_soportes_con_reparto(contexto, 12_000) == contexto[:12_000].strip()

    def test_lo_que_cabe_no_se_toca(self):
        contexto = "═══ DOCUMENTO: A.pdf ═══\n\ncorto" + "\n\n═══ SOPORTE AUTO (EPI): B ═══\n\nx"
        assert recortar_soportes_con_reparto(contexto, 12_000) == contexto.strip()
