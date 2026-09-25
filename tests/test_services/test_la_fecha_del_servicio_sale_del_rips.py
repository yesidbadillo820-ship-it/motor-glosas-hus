"""La fecha del servicio sale del RIPS del expediente cuando el formulario no la trae.

25-09-2026, AU0602 de la factura HUS0000538275 (GL-4646, cuarta corrida del
lote). El escrito le dijo a la entidad que el contrato «RIGE ÚNICAMENTE SI LA
FECHA DE PRESTACIÓN [ES] ANTERIOR A ESA VIGENCIA, LO CUAL REQUIERE
CONFIRMACIÓN». Era la advertencia que el motor le pone a la ficha del contrato
cuando no sabe la fecha del servicio («VERIFICAR LA FECHA DEL SERVICIO ANTES DE
RADICAR»): una nota para el auditor que la IA pasó al escrito como una duda del
hospital.

El formulario no traía fechas («Fechas no ingresadas»), y la fecha del
servicio está en el RIPS que obra en el expediente de la factura. Decisión de
Yesid: tomarla de ahí. Es un dato, no una red: sin la duda, no hay nada que
copiar. La del formulario sigue mandando cuando viene; sin ninguna de las dos,
todo sigue como antes.
"""

from __future__ import annotations

import json
import threading
import time
from datetime import date, datetime
from types import SimpleNamespace

import pytest

import app.services.soportes_autodiscovery_service as sas
from app.services import rips_fechas_atencion as rfa
from app.services.glosa_service import _fecha_del_formulario

FACTURA = "HUS0000538275"


def _rips(carpeta, ingreso="2026-04-02 07:30", egreso="2026-04-03 10:00", nombre=None):
    ruta = carpeta / (nombre or f"RIPS_900006037_{FACTURA[3:].lstrip('0')}.json")
    ruta.write_text(
        json.dumps(
            {
                "numFactura": FACTURA,
                "usuarios": [
                    {
                        "tipoDocumentoIdentificacion": "CC",
                        "numDocumentoIdentificacion": "1",
                        "codSexo": "F",
                        "servicios": {
                            "hospitalizacion": [
                                {"fechaInicioAtencion": ingreso, "fechaEgreso": egreso}
                            ]
                        },
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    return ruta


class _Indice:
    def __init__(self, soportes):
        self.soportes = soportes

    def lookup(self, factura, auto_rebuild=True):
        assert auto_rebuild is False, "no se reconstruye el índice por una fecha"
        return self.soportes if factura == FACTURA else []


@pytest.fixture(autouse=True)
def _sin_memoria():
    """Cada prueba empieza sin nada leído: lo leído se recuerda por factura."""
    rfa._olvidar_lo_leido()
    yield
    rfa._olvidar_lo_leido()


@pytest.fixture
def expediente(monkeypatch, tmp_path):
    """Un expediente con su RIPS, como lo deja el índice de soportes."""
    ruta = _rips(tmp_path)
    soportes = [
        {"tipo": "factura_electronica", "ruta": str(tmp_path / "FEV.pdf"), "nombre_archivo": "FEV"},
        {"tipo": "rips", "ruta": str(ruta), "nombre_archivo": ruta.name},
    ]
    monkeypatch.setattr(sas, "get_indexer", lambda: _Indice(soportes))
    return ruta


class TestElRipsDelExpediente:
    def test_trae_la_fecha_de_ingreso(self, expediente):
        fechas = rfa.fechas_del_expediente(FACTURA)
        assert fechas.fecha_ingreso == datetime(2026, 4, 2, 7, 30)
        assert fechas.archivo == expediente.name

    def test_sin_rips_en_el_expediente(self, monkeypatch):
        monkeypatch.setattr(sas, "get_indexer", lambda: _Indice([]))
        assert rfa.fechas_del_expediente(FACTURA) is None

    def test_sin_indice(self, monkeypatch):
        def _caido():
            raise OSError("share caído")

        monkeypatch.setattr(sas, "get_indexer", _caido)
        assert rfa.fechas_del_expediente(FACTURA) is None

    def test_sin_factura(self):
        assert rfa.fechas_del_expediente("") is None

    def test_si_facturacion_cambia_el_archivo_se_vuelve_a_leer(
        self, expediente, tmp_path, monkeypatch
    ):
        assert rfa.fechas_del_expediente(FACTURA).fecha_ingreso.day == 2
        _rips(tmp_path, ingreso="2026-04-05 09:00", nombre=expediente.name)
        monkeypatch.setattr(rfa, "VIGENCIA_S", 0.0)  # pasaron los minutos que se recuerda
        assert rfa.fechas_del_expediente(FACTURA).fecha_ingreso.day == 5


class TestElShareDeSoportes:
    """El RIPS vive en \\\\Prime\\radicacion_2026 y se lee en medio del análisis."""

    def test_un_mismo_analisis_va_al_share_una_sola_vez(self, expediente, monkeypatch):
        leidas: list[str] = []
        leer = rfa._leer

        def _contando(ruta):
            leidas.append(ruta)
            return leer(ruta)

        monkeypatch.setattr(rfa, "_leer", _contando)
        for _ in range(5):  # el análisis pregunta la fecha hasta cinco veces
            assert rfa.fechas_del_expediente(FACTURA).fecha_ingreso.day == 2
        assert leidas == [str(expediente)]

    def test_un_share_colgado_no_congela_el_motor(self, expediente, monkeypatch):
        """Sin tope, el análisis entero esperaría lo que tarde Windows en rendirse."""
        suelta = threading.Event()

        def _colgado(ruta):
            suelta.wait(30)
            return rfa.FechasAtencion(archivo="tarde.json")

        monkeypatch.setattr(rfa, "_leer", _colgado)
        monkeypatch.setattr(rfa, "ESPERA_MAXIMA_S", 0.2)
        try:
            inicio = time.monotonic()
            fechas = rfa.fechas_del_expediente(FACTURA)
            assert time.monotonic() - inicio < 2
            assert fechas.fecha_ingreso is None
            assert "no respondió" in fechas.problema
            # Las demás preguntas del mismo análisis no vuelven a esperar.
            inicio = time.monotonic()
            data = SimpleNamespace(
                fecha_radicacion=None, fecha_recepcion=None, numero_factura=FACTURA
            )
            assert _fecha_del_formulario(data) is None  # como antes: sin fecha
            assert time.monotonic() - inicio < 0.1
        finally:
            suelta.set()


class TestQueFechaManda:
    def test_la_del_formulario_manda(self, expediente):
        data = SimpleNamespace(fecha_radicacion=date(2026, 8, 20), numero_factura=FACTURA)
        assert _fecha_del_formulario(data) == date(2026, 8, 20)

    def test_sin_formulario_la_del_rips(self, expediente):
        data = SimpleNamespace(fecha_radicacion=None, fecha_recepcion=None, numero_factura=FACTURA)
        assert _fecha_del_formulario(data) == date(2026, 4, 2)

    def test_sin_ninguna_como_antes(self, monkeypatch):
        monkeypatch.setattr(sas, "get_indexer", lambda: _Indice([]))
        data = SimpleNamespace(fecha_radicacion=None, fecha_recepcion=None, numero_factura=FACTURA)
        assert _fecha_del_formulario(data) is None

    def test_un_rips_sin_fechas_no_inventa_una(self, monkeypatch, tmp_path):
        vacio = tmp_path / "RIPS_vacio.json"
        vacio.write_text(json.dumps({"numFactura": FACTURA, "usuarios": []}), encoding="utf-8")
        monkeypatch.setattr(
            sas, "get_indexer", lambda: _Indice([{"tipo": "rips", "ruta": str(vacio)}])
        )
        data = SimpleNamespace(fecha_radicacion=None, fecha_recepcion=None, numero_factura=FACTURA)
        assert _fecha_del_formulario(data) is None


AU0602 = (
    "AU0602 - Los dispositivos médicos que vienen relacionados o justificados en los soportes "
    "de la factura de venta en salud no corresponden a los autorizados, sin la debida "
    "justificación - CUPS FMQ0429 - POLICLIOXANONA 3.0 CON AGUJA CURVA CORTANTE PS-1 REF "
    "PDP683G - Valor objetado: $ 85.000 - POLICLIOXANONA INCLUIDA DENTRO DE LOS MATERIALES "
    "DEL PROCEDIMIENTO LA SUTURA"
)
ARGUMENTO = (
    "ESE HUS NO ACEPTA LA GLOSA AU0602. EL MATERIAL SE USÓ EN LA CIRUGÍA. EN ESE ORDEN DE "
    "IDEAS, SE SOLICITA RESPETUOSAMENTE EL LEVANTAMIENTO DE LA GLOSA AU0602."
)


async def _analizar(monkeypatch):
    """El motor completo sin fechas en el formulario; devuelve (prompt, correcciones).

    La ficha del contrato va en el prompt del caso (BLOQUE 1), no en el de sistema."""
    import app.services.dictamen_directo as dd
    import app.services.validador_dictamen as vd
    from app.models.schemas import GlosaInput
    from app.services.glosa_service import GlosaService

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(vd, "detectar_defectos_criticos", lambda *a, **k: [])
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    capturado: dict = {}

    async def fake(self, system, user, eps="", codigo="", **k):
        if "BLOQUE 1: DATOS DEL CASO" in user:
            capturado["user"] = user
        return (f"<argumento>{ARGUMENTO}</argumento>", "groq/openai/gpt-oss-120b")

    monkeypatch.setattr(GlosaService, "_llamar_ia", fake)
    data = GlosaInput(
        eps="DISPENSARIO MEDICO",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=AU0602,
        valor_aceptado="0",
        numero_factura=FACTURA,
    )
    r = await GlosaService(groq_api_key=None).analizar(data, contexto_pdf="", contratos_db={})
    return capturado["user"], " ".join(r.correcciones or [])


@pytest.mark.asyncio
async def test_con_el_rips_la_ficha_del_contrato_ya_no_pide_verificar(monkeypatch, expediente):
    prompt, correcciones = await _analizar(monkeypatch)
    assert "VERIFICAR LA FECHA DEL SERVICIO" not in prompt
    assert "440-DIGSA/DMBUG-2025" in prompt
    # El gestor ve, en lo que corrigió el motor, de dónde salió la fecha.
    assert "RIPS del expediente" in correcciones
    assert expediente.name in correcciones
    assert "02-04-2026" in correcciones


@pytest.mark.asyncio
async def test_sin_rips_todo_sigue_como_antes(monkeypatch):
    monkeypatch.setattr(sas, "get_indexer", lambda: _Indice([]))
    prompt, correcciones = await _analizar(monkeypatch)
    assert "VERIFICAR LA FECHA DEL SERVICIO" in prompt
    assert "RIPS del expediente" not in correcciones
