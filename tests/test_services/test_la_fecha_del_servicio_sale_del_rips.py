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
import re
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
            assert rfa.fechas_del_expediente(FACTURA) is None  # como antes: sin fecha
            assert time.monotonic() - inicio < 2
            # Las demás preguntas del mismo análisis no vuelven a esperar.
            inicio = time.monotonic()
            data = SimpleNamespace(
                fecha_radicacion=None, fecha_recepcion=None, numero_factura=FACTURA
            )
            assert _fecha_del_formulario(data) is None
            assert time.monotonic() - inicio < 0.1
        finally:
            suelta.set()

    def test_tras_un_share_colgado_no_se_espera_por_otra_factura(self, monkeypatch, tmp_path):
        """La revisión midió 9 s con tres facturas: cada una esperaba el tope."""
        otra = "HUS0000538276"
        soportes = {
            FACTURA: [{"tipo": "rips", "ruta": str(tmp_path / "a.json")}],
            otra: [{"tipo": "rips", "ruta": str(tmp_path / "b.json")}],
        }

        class _Dos:
            def lookup(self, factura, auto_rebuild=True):
                return soportes.get(factura, [])

        suelta = threading.Event()
        leidas: list[str] = []

        def _colgado(ruta):
            leidas.append(ruta)
            suelta.wait(30)
            return rfa.FechasAtencion(archivo="tarde.json")

        monkeypatch.setattr(sas, "get_indexer", lambda: _Dos())
        monkeypatch.setattr(rfa, "_leer", _colgado)
        monkeypatch.setattr(rfa, "ESPERA_MAXIMA_S", 0.2)
        try:
            assert rfa.fechas_del_expediente(FACTURA) is None
            inicio = time.monotonic()
            assert rfa.fechas_del_expediente(otra) is None
            assert time.monotonic() - inicio < 0.1
            assert leidas == [str(tmp_path / "a.json")]  # a la otra ni se le preguntó
        finally:
            suelta.set()

    def test_un_rips_de_otra_factura_no_da_fecha(self, monkeypatch, tmp_path):
        """Guarda barata: el índice empareja por el nombre del archivo, y el
        RIPS dice de qué factura es."""
        ajeno = _rips(tmp_path, nombre="RIPS_ajeno.json")
        ajeno.write_text(
            ajeno.read_text(encoding="utf-8").replace(FACTURA, "HUS0000999999"),
            encoding="utf-8",
        )
        monkeypatch.setattr(
            sas, "get_indexer", lambda: _Indice([{"tipo": "rips", "ruta": str(ajeno)}])
        )
        fechas = rfa.fechas_del_expediente(FACTURA)
        assert fechas.fecha_ingreso is None
        assert "HUS0000999999" in fechas.problema
        data = SimpleNamespace(fecha_radicacion=None, fecha_recepcion=None, numero_factura=FACTURA)
        assert _fecha_del_formulario(data) is None


class TestQueFechaManda:
    def test_el_rips_manda_aunque_venga_la_del_formulario(self, expediente):
        # 29-10-2026 — P-45. Yesid, 28-10: «¿la fecha de radicación vale como fecha
        # del servicio? no». Antes mandaba la del formulario.
        data = SimpleNamespace(fecha_radicacion=date(2026, 8, 20), numero_factura=FACTURA)
        assert _fecha_del_formulario(data) == date(2026, 4, 2)

    def test_sin_rips_la_del_formulario(self, monkeypatch):
        monkeypatch.setattr(sas, "get_indexer", lambda: _Indice([]))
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
# Lo que la IA escribe además del argumento en el caso real (GL-4646).
XML_DMBUG = "<contrato>440-DIGSA/DMBUG-2025</contrato><tarifa>SOAT -20%</tarifa>"
# Lo que el motor le pone al recuadro y a la ficha cuando no sabe la fecha.
SIN_FECHA = (
    "VERIFICAR LA FECHA DEL SERVICIO",
    "TARIFA NO DETERMINADA",
    "CONFIRME LA FECHA DE PRESTACI",
    "VIGENCIA TERMINADA",
)


async def _analizar(monkeypatch, tabla=AU0602, eps="DISPENSARIO MEDICO", xml="", directo=False):
    """El motor completo sin fechas en el formulario; devuelve (prompt del caso, resultado).

    La ficha del contrato va en el prompt del caso (BLOQUE 1), no en el de sistema."""
    import app.services.dictamen_directo as dd
    import app.services.validador_dictamen as vd
    from app.models.schemas import GlosaInput
    from app.services.glosa_service import GlosaService

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(vd, "detectar_defectos_criticos", lambda *a, **k: [])
    if not directo:
        monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    capturado: dict = {"user": ""}

    async def fake(self, system, user, eps="", codigo="", **k):
        if "BLOQUE 1: DATOS DEL CASO" in user:
            capturado["user"] = user
        return (f"<argumento>{ARGUMENTO}</argumento>{xml}", "groq/openai/gpt-oss-120b")

    monkeypatch.setattr(GlosaService, "_llamar_ia", fake)
    data = GlosaInput(
        eps=eps,
        etapa="RESPUESTA A GLOSA",
        tabla_excel=tabla,
        valor_aceptado="0",
        numero_factura=FACTURA,
    )
    r = await GlosaService(groq_api_key=None).analizar(data, contexto_pdf="", contratos_db={})
    return capturado["user"], r


def _texto(r) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", r.dictamen or "")).upper()


def _revisado(r) -> str:
    return " ".join(r.correcciones or [])


@pytest.mark.asyncio
async def test_con_el_rips_la_ficha_del_contrato_ya_no_pide_verificar(monkeypatch, expediente):
    prompt, r = await _analizar(monkeypatch, xml=XML_DMBUG)
    assert "VERIFICAR LA FECHA DEL SERVICIO" not in prompt
    assert "440-DIGSA/DMBUG-2025" in prompt
    # El gestor ve, en lo que corrigió el motor, de dónde salió la fecha.
    assert "RIPS del expediente" in _revisado(r)
    assert expediente.name in _revisado(r)
    assert "02-04-2026" in _revisado(r)
    assert "ingreso a hospitalización" in _revisado(r)
    # Y la constancia del expediente recibe esa misma fecha.
    assert r.fecha_servicio_rips == date(2026, 4, 2)


@pytest.mark.asyncio
async def test_con_el_rips_el_recuadro_tampoco(monkeypatch, expediente):
    """Revisión del 25-09 (B): la red de vigencia seguía con la fecha del
    formulario —sin ella, la de hoy— y el recuadro del dictamen, que llega a
    DGH, decía «CONTRATO CON VIGENCIA TERMINADA … VERIFICAR LA FECHA DEL
    SERVICIO» mientras «Revisado» decía que la fecha salió del RIPS."""
    from app.services.exportar_dgh import limpiar_dictamen_para_dgh

    _, r = await _analizar(monkeypatch, xml=XML_DMBUG)
    for frase in SIN_FECHA:
        assert frase not in _texto(r), frase
    dgh = limpiar_dictamen_para_dgh(r.dictamen, SimpleNamespace(modelo_ia=r.modelo_ia))
    assert "VERIFICAR LA FECHA DEL SERVICIO" not in dgh.upper()
    assert "vigencia ya terminó" not in _revisado(r)


@pytest.mark.asyncio
async def test_sin_rips_todo_sigue_como_antes(monkeypatch):
    monkeypatch.setattr(sas, "get_indexer", lambda: _Indice([]))
    prompt, r = await _analizar(monkeypatch, xml=XML_DMBUG)
    # Desde el 07-10 la ficha nombra el contrato vencido sin darle una orden al
    # auditor dentro del papel («VERIFICAR LA FECHA DEL SERVICIO ANTES DE
    # RADICAR»); que falta la fecha lo avisa el motor aparte, en las de tarifa.
    # 09-10-2026 (batería 71cab92a, C07): la ficha sigue en el recuadro del
    # papel, pero a la IA ya no le llega como dato para afirmar: sin la fecha
    # no se sabe qué contrato regía.
    # 14-10-2026 (decisión de Yesid del 14-10, H17): el recuadro ya no lleva la
    # ficha, dice «NO DETERMINADO (FALTA LA FECHA DEL SERVICIO)»; «VIGENCIA
    # TERMINADA» lo sigue diciendo el aviso del auditor, que no se radica.
    from app.services.glosa_ia_prompts import NO_AFIRMAR_SIN_FECHA

    assert "VIGENCIA TERMINADA" not in prompt
    # 19-11-2026: el aviso de la fecha, sin la marca (la IA la copiaba).
    assert "⚠ FALTA LA FECHA DEL SERVICIO" in prompt
    assert NO_AFIRMAR_SIN_FECHA not in prompt
    assert "VIGENCIA TERMINADA" in _texto(r)
    assert "VERIFICAR LA FECHA DEL SERVICIO" not in _texto(r)
    assert "RIPS del expediente" not in _revisado(r)
    assert r.fecha_servicio_rips is None


@pytest.mark.asyncio
async def test_el_dictamen_directo_escoge_el_contrato_con_la_fecha_del_rips(monkeypatch, tmp_path):
    """Revisión del 25-09 (A). COMPENSAR, atención del 15-09-2025 (rige el
    CSS009-2024, vencido el 03-04-2026). Con el RIPS el motor ya sabe que hay
    contrato y se va por el dictamen directo, que buscaba el contrato con la
    fecha de hoy y escribía «CONTRATO CON VIGENCIA TERMINADA… VERIFICAR LA
    FECHA DEL SERVICIO» dentro del argumento."""
    ruta = _rips(tmp_path, ingreso="2025-09-15 07:30", egreso="2025-09-16 10:00")
    monkeypatch.setattr(sas, "get_indexer", lambda: _Indice([{"tipo": "rips", "ruta": str(ruta)}]))
    tabla = (
        "TA0201 - SE LIQUIDA POR TARIFA SOAT VIGENTE, NO EXISTE CONTRATO CON LA IPS - "
        "CUPS 890701 CONSULTA DE URGENCIAS - DIFERENCIA - Valor objetado: $ 168.563"
    )
    _, r = await _analizar(monkeypatch, tabla=tabla, eps="COMPENSAR", directo=True)
    assert r.modelo_ia == "directo_auditor"  # el camino que tenía el defecto
    assert "CSS009-2024" in _texto(r)
    for frase in SIN_FECHA:
        assert frase not in _texto(r), frase
    assert "RIPS del expediente" in _revisado(r)


@pytest.mark.asyncio
async def test_el_texto_canonico_del_dispensario_mira_la_fecha_del_rips(monkeypatch, tmp_path):
    """Revisión del 25-09 (C). Atención del 15-08-2026, fuera del plazo del
    contrato del Dispensario (hasta el 30-07-2026): el texto canónico afirmaba
    el contrato «VIGENTE A LA FECHA DE PRESTACIÓN». Con la misma fecha puesta
    en el formulario, el motor ya se iba a la IA; con la del RIPS, también."""
    ruta = _rips(tmp_path, ingreso="2026-08-15 07:30", egreso="2026-08-16 10:00")
    monkeypatch.setattr(sas, "get_indexer", lambda: _Indice([{"tipo": "rips", "ruta": str(ruta)}]))
    tabla = (
        "TA0201 - SE LIQUIDA POR TARIFA SOAT POR AGOTAMIENTO PRESUPUESTAL DEL CONTRATO - "
        "CUPS 890701 CONSULTA DE URGENCIAS - Valor objetado: $ 50.000"
    )
    prompt, r = await _analizar(monkeypatch, tabla=tabla)
    assert prompt, "fuera del plazo va por la IA, no por el texto canónico"
    assert "VIGENTE A LA FECHA DE PRESTACIÓN DE LOS SERVICIOS" not in _texto(r)


@pytest.mark.asyncio
async def test_el_texto_fijo_tambien_avisa_de_donde_salio_la_fecha(monkeypatch, expediente):
    """Revisión del 25-09 (D): la nota de «Revisado» solo salía cuando
    escribía la IA; el texto fijo de tarifas escoge el contrato igual."""
    tabla = (
        "TA0201 - DIFERENCIA EN EL VALOR DE LA CONSULTA DE URGENCIAS CUPS 890701 - "
        "Valor objetado: $ 50.000"
    )
    # 30-11-2026: era NUEVA EPS, sin contrato el 02-04-2026 con la malla vieja. La del
    # 18-11-2026 prorrogó ese contrato; FAMISANAR no tenía (el suyo empezó el
    # 15-04-2026).
    prompt, r = await _analizar(monkeypatch, tabla=tabla, eps="FAMISANAR EPS")
    assert r.modelo_ia == "texto_fijo" and not prompt
    assert "RIPS del expediente" in _revisado(r)
    assert "02-04-2026" in _revisado(r)
