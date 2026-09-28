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
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

import app.services.soportes_autodiscovery_service as sas
from app.services.auditor_forense import escoger_soportes_para_el_dictamen

FACTURA = "HUS0000538275"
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
                "tipo_codigo": nombre.split("_")[0],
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
        """La glosa de estancia: la historia y la epicrisis van primero."""
        assert _prefijos(escoger_soportes_para_el_dictamen(_soportes(), "CL0101")) == [
            "HEV",
            "EPI",
            "FEV",
            "HAM",
            "DQX",
        ]

    @pytest.mark.parametrize("codigo", ["AU0601", "AU0602"])
    def test_las_de_autorizacion_leen_la_historia_y_la_epicrisis(self, codigo):
        """La historia va primero y la epicrisis entra. La descripción
        quirúrgica (DQX) no tiene tipo propio en el índice («otro»): en este
        expediente entra, pero por el orden alfabético de los anexos, no
        porque la regla la pida."""
        elegidos = _prefijos(escoger_soportes_para_el_dictamen(_soportes(), codigo))
        assert elegidos[0] == "HEV"
        assert "EPI" in elegidos

    @pytest.mark.parametrize("codigo", ["CL0101", "AU0601", "TA0201", ""])
    def test_el_rips_el_xml_y_el_cuv_no_son_relleno(self, codigo):
        tipos = {s["tipo"] for s in escoger_soportes_para_el_dictamen(_soportes(), codigo)}
        assert not tipos & {"rips", "xml_cufe", "cuv"}

    def test_si_la_causal_pide_el_rips_entra(self):
        """FA pide la factura y el RIPS: los dos van primero."""
        assert _prefijos(escoger_soportes_para_el_dictamen(_soportes(), "FA0101"), 2) == [
            "FEV",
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
        caben la historia y la epicrisis; la hoja de medicamentos y la
        descripción quirúrgica quedan por fuera."""
        from app.api.routers.analizar import _extraer_soportes_del_servidor
        from app.services.glosa_ia_prompts import build_user_prompt

        contexto = await _extraer_soportes_del_servidor(FACTURA, "", "t", codigo_glosa="CL0101")
        prompt = build_user_prompt(
            texto_glosa=CL0101, contexto_pdf=contexto, codigo="CL0101", eps="DISPENSARIO MEDICO"
        )
        assert "SOPORTE AUTO (EPI): EPI_900006037_HUS538275.pdf" in prompt
        assert "SOPORTE AUTO (HAM)" not in prompt
        assert "SOPORTE AUTO (DQX)" not in prompt

    @pytest.mark.asyncio
    async def test_el_ocr_solo_para_lo_que_exige_la_causal(self, monkeypatch, tmp_path):
        """Todo escaneado. El OCR se cobra: se le pasa a la historia y a la
        epicrisis, que exige el CL0101; lo demás no se lee."""
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        _indice(monkeypatch, _soportes(tmp_path))
        con_ocr: list[str] = []

        async def _sin_texto_propio(self, contenido):
            return ""

        async def _ocr(self, contenido, **k):
            con_ocr.append(_nombre(contenido).split("_")[0])
            return _nombre(contenido) + " " + "x" * 400, "anthropic-vision"

        monkeypatch.setattr("app.services.pdf_service.PdfService.extraer", _sin_texto_propio)
        monkeypatch.setattr("app.services.pdf_service.PdfService.extraer_con_ocr", _ocr)
        contexto = await _extraer_soportes_del_servidor(FACTURA, "", "t", codigo_glosa="CL0101")
        assert con_ocr == ["HEV", "EPI"]
        assert contexto.count("═══ SOPORTE AUTO") == 2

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

    async def _sin_share(numero_factura, contexto_pdf_existente, req_id, codigo_glosa=""):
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
