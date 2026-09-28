"""La IA lee del expediente lo que exige la causal.

28-09-2026, quinta corrida de la HUS0000538275. El CL0101 (GL-4650) es una
glosa de estancia: la entidad dice que el procedimiento era ambulatorio y que
la internación no hacía falta. La respuesta solo defendió la autonomía médica,
sin la razón clínica de la estancia.

La causa estaba en qué documentos lee la IA: a lo sumo 3, en un orden fijo
(historia clínica, RIPS y factura), y la epicrisis no estaba en la lista. La
pantalla decía «La causal CL0101 exige la historia clínica y la epicrisis», y
la epicrisis nunca se le entregó.

Decisión de Yesid: primero lo que exige la causal, después el orden del
auditor forense, hasta 5. El RIPS, el XML y el CUV solo entran si la causal
los pide.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

import app.services.soportes_autodiscovery_service as sas
from app.services.auditor_forense import escoger_soportes_para_el_dictamen

FACTURA = "HUS0000538275"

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


def _soportes(carpeta=None) -> list[dict]:
    salida = []
    for tipo, nombre in EXPEDIENTE:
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
    def test_las_de_autorizacion_leen_la_descripcion_quirurgica(self, codigo):
        """El drenaje y la sutura están en la descripción quirúrgica (DQX)."""
        elegidos = _prefijos(escoger_soportes_para_el_dictamen(_soportes(), codigo))
        assert elegidos[0] == "HEV"
        assert "DQX" in elegidos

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


@pytest.fixture
def expediente_en_el_share(monkeypatch, tmp_path):
    """El índice de soportes con los 13 archivos de la factura, y un lector de
    PDF que devuelve el nombre del archivo como texto."""
    soportes = _soportes(tmp_path)

    class _Indice:
        def lookup(self, factura, auto_rebuild=True):
            return soportes if factura == FACTURA else []

    async def _leer(self, contenido, **k):
        return contenido.decode("utf-8", "ignore").split("\n")[1], "nativo"

    monkeypatch.setattr(sas, "get_indexer", lambda: _Indice())
    monkeypatch.setattr("app.services.pdf_service.PdfService.extraer_con_ocr", _leer)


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
    async def test_antes_la_epicrisis_no_llegaba(self, expediente_en_el_share):
        """Sin código se usa el orden del forense, que ya tenía la epicrisis
        adelante. Lo que no puede volver es el orden fijo de 3."""
        from app.api.routers.analizar import MAX_SOPORTES_AUTO, _extraer_soportes_del_servidor

        assert MAX_SOPORTES_AUTO == 5
        contexto = await _extraer_soportes_del_servidor(FACTURA, "", "t")
        assert "SOPORTE AUTO (EPI)" in contexto


@pytest.mark.asyncio
async def test_la_ruta_le_pasa_el_codigo_de_la_glosa(client, monkeypatch):
    """La ruta de análisis saca el código del texto de la glosa y se lo pasa
    a quien escoge los documentos."""
    from app.api.deps import get_usuario_actual
    from app.api.routers import analizar as ruta
    from app.main import app
    from app.models.db import UsuarioRecord
    from app.models.schemas import GlosaResult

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
                "tabla_excel": (
                    "CL0101 - El cargo por estancia no es pertinente - CUPS 129A02H - "
                    "Valor objetado: $ 438.400"
                ),
                "numero_factura": FACTURA,
            },
        )
    finally:
        app.dependency_overrides.pop(get_usuario_actual, None)
        app.dependency_overrides.pop(ruta.get_glosa_service, None)
    assert resp.status_code == 200, resp.text
    assert pedidos == ["CL0101"]
