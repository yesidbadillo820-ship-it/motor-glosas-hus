"""La IA recibe el código que trae el concepto, y el motor no se lo cambia.

24-09-2026, factura HUS0000538275 del Dispensario, lote GL-4639 a GL-4641.

1. EL CÓDIGO QUE RECIBÍA LA IA. Cada concepto del lote llega al motor como un
   renglón «CÓDIGO - causal - CUPS x - servicio - Valor objetado: $ … -
   observación». El extractor de CUPS exigía cuatro cifras seguidas y no leía
   «CUPS FMQ943» (tres cifras) ni «CUPS 129A02H» (una letra en medio): del
   AU0601 tomó 2230, la REFERENCIA del drenaje («SIN CONECTOR-REF: 2230»), y
   del CL0101 no tomó nada. La IA recibió «CUPS: 2230 ← USA ESTE CÓDIGO» y «el
   procedimiento facturado», y defendió lo que le dijeron: un código que no es,
   y un procedimiento en vez de la estancia que objetó la entidad.

2. DOS REDES QUE SE PISABAN. La IA escribió «CONFORME AL CUPS 2230». La red de
   los CUPS lo dejó como «CÓDIGO 2230» —está en el expediente, no en el
   catálogo— y avisó «revise el código 2230». Después, la red que corrige el
   código de la glosa vio «CÓDIGO 2230», lo tomó por la causal mal escrita y lo
   cambió por «CÓDIGO AU0601»; y la última milla del router lo borró por ser la
   causal. En el papel quedó «CONFORME AL Y OBJETADO», con un aviso que decía
   que el código seguía escrito. Así mismo desapareció el 425458 del CL0101.

Se reprodujo letra por letra con el motor completo antes de arreglarlo.

La revisión corta tumbó la primera versión: tomaba el primer «CUPS X» de
cualquier parte del texto, y en la observación de la entidad («SE RECONOCE
COMO … CUPS 890301», «DEBE FACTURARSE CON CUPS 890302») o en «RESOLUCIÓN
CUPS 2641» le ganaba al código facturado. Ahora solo manda el código del
renglón del concepto («CUPS X - servicio - Valor objetado»). Esos formatos
quedan fijados abajo, con el resultado de siempre.
"""

from __future__ import annotations

import re

import pytest

from app.services.glosa_service import (
    _neutralizar_cups_sin_respaldo,
    _normalizar_codigo_dictamen,
    _quitar_causal_propia_del_cuerpo,
)
from app.utils.parsers_glosa import _extraer_cups_servicio

# Los tres renglones como los arma la pantalla del lote (`cargarConceptoDeFactura`).
AU0601 = (
    "AU0601 - El número de dispositivos médicos que vienen relacionados en la factura de "
    "venta en salud presenta diferencia con lo autorizado, sin la debida justificación - "
    "CUPS FMQ943 - DRENAJE DE SILICONA X 19 FR SIN CONECTOR-REF: 2230 - Valor objetado: $ "
    "804.000 - DRENAJE DE SILICONA NO SIEMPRE ES OBLIGATORIO NI RUTINARIO EN CIRUGÍAS "
    "PRIMARIAS SIMPLES"
)
AU0602 = (
    "AU0602 - Los dispositivos médicos que vienen relacionados o justificados en los soportes "
    "de la factura de venta en salud no corresponden a los autorizados, sin la debida "
    "justificación - CUPS FMQ0429 - POLICLIOXANONA 3.0 CON AGUJA CURVA CORTANTE PS-1 REF "
    "PDP683G - Valor objetado: $ 85.000 - POLICLIOXANONA INCLUIDA DENTRO DE LOS MATERIALES "
    "DEL PROCEDIMIENTO LA SUTURA"
)
CL0101 = (
    "CL0101 - El cargo por estancia sea en observación de urgencias o habitación, que viene "
    "relacionado en los soportes de la factura de venta en salud no es pertinente - CUPS "
    "129A02H - INTERNACION ADULTOS COMPLEJIDAD ALTA HABITACION MULTIPLE - Valor objetado: $ "
    "438.400 - INTERNACIÓN ADULTOS COMPLEJIDAD ALTA HABITACION MÚLTIPLE NO PERTIENENTE LA "
    "INTERNACION PROCEDIMIENTO AMBULATORIO"
)


class TestElCodigoDelRenglon:
    def test_el_drenaje_es_fmq943_y_no_su_referencia(self):
        assert _extraer_cups_servicio(AU0601, "")[0] == "FMQ943"

    def test_la_estancia_es_129a02h(self):
        assert _extraer_cups_servicio(CL0101, "")[0] == "129A02H"

    def test_la_sutura_sigue_siendo_fmq0429(self):
        assert _extraer_cups_servicio(AU0602, "")[0] == "FMQ0429"

    def test_en_mayusculas_como_llega_al_motor(self):
        assert _extraer_cups_servicio(AU0601.upper(), "")[0] == "FMQ943"
        assert _extraer_cups_servicio(CL0101.upper(), "")[0] == "129A02H"

    def test_el_renglon_manda_sobre_un_numero_suelto_anterior(self):
        texto = "TA0801 - 12345 - CUPS 890602 - CONSULTA - Valor objetado: $ 36.402"
        assert _extraer_cups_servicio(texto, "")[0] == "890602"

    def test_en_minusculas_sale_en_mayusculas(self):
        texto = "au0601 - cups fmq943 - drenaje de silicona - valor objetado: $ 804.000 - x"
        assert _extraer_cups_servicio(texto, "")[0] == "FMQ943"

    def test_sin_rotulo_sigue_leyendo_como_antes(self):
        texto = "TA0801 - 890602 - CONSULTA - VALOR OBJETADO $36.402"
        assert _extraer_cups_servicio(texto, "")[0] == "890602"


class TestElRotuloNoVuelveCodigoLoQueNoLoEs:
    """El rótulo solo cambia cuántas cifras se exigen: los filtros de siempre
    siguen mandando."""

    @pytest.mark.parametrize(
        "texto",
        [
            "SO0101 - NO SE ADJUNTA EPICRISIS - CUPS DETALLADO EN LA FACTURA - VALOR $500.000",
            "TA0801 CUPS 2026-04 SE RECONOCE TARIFA",
            "FA0202 - CUPS HUS0000522871 - VALOR OBJETADO $ 10.000",
            "AU0601 - CUPS AU0601 - DRENAJE",
            "SO5801 - CUPS 100000 - VALOR GLOSADO 100000",
            "TA0801 - CUPS 12 - CONSULTA",
        ],
    )
    def test_no_se_toma(self, texto):
        assert _extraer_cups_servicio(texto, "")[0] == ""


class TestFueraDelRenglonNadaCambia:
    """Los casos con que la revisión corta tumbó la primera versión. Fuera del
    renglón del concepto, el extractor da lo mismo que antes."""

    @pytest.mark.parametrize(
        "texto,codigo",
        [
            (
                "TA0101 - 890201 - CONSULTA DE PRIMERA VEZ POR MEDICINA GENERAL - VALOR "
                "OBJETADO $ 15.000 - SE RECONOCE COMO CONSULTA DE CONTROL CUPS 890301 SEGUN "
                "CONTRATO",
                "890201",
            ),
            (
                "FA0202 VALOR GLOSADO 15000 CONSULTA DE PRIMERA VEZ POR MEDICINA "
                "ESPECIALIZADA 890202 EL CODIGO FACTURADO NO CORRESPONDE, DEBE FACTURARSE "
                "CON CUPS 890302",
                "890202",
            ),
            (
                "SO0101 - 39147B-18 - CONSULTA - VALOR OBJETADO: $168.563 - NO SE ADJUNTA "
                "SOPORTE. SE PAGA COMO CUPS 39143",
                "39147B-18",
            ),
            (
                "SO0101 - 890201 - CONSULTA DE PRIMERA VEZ - VALOR OBJETADO $ 20.000 - NO SE "
                "ADJUNTA HISTORIA, SEGUN RESOLUCION CUPS 2641 DE 2024",
                "890201",
            ),
            (
                "AU0201 - 890202 CONSULTA ESPECIALIZADA - VALOR OBJETADO $ 40.000 - LA "
                "AUTORIZACION APORTADA ES PARA CUPS 890201",
                "890202",
            ),
            (
                "SO0101 - CUPS 890201-CONSULTA DE PRIMERA VEZ - VALOR OBJETADO $ 20.000 - NO "
                "SE ADJUNTA",
                "890201",
            ),
            ("FECHA\tCUPS\n15-04-2026\t890201\tCONSULTA\tTA0801", "890201"),
        ],
    )
    def test_gana_el_codigo_facturado(self, texto, codigo):
        assert _extraer_cups_servicio(texto, "")[0] == codigo


class TestLasDosRedesYaNoSePisan:
    ARG = (
        "ESE HUS NO ACEPTA LA GLOSA APLICADA POR CONCEPTO DE AUTORIZACIÓN, RESPECTO DEL "
        "PROCEDIMIENTO FACTURADO CONFORME AL CUPS 2230 Y OBJETADO POR UN VALOR DE $804.000."
    )

    def test_la_red_de_los_cups_dice_que_rotulo(self):
        rotulados: list[str] = []
        salida = _neutralizar_cups_sin_respaldo(self.ARG, AU0601.upper(), "AU0601", rotulados)
        assert rotulados == ["2230"]
        assert "CONFORME AL CÓDIGO 2230 Y OBJETADO" in salida

    def test_lo_rotulado_no_se_vuelve_la_causal(self):
        texto = "RESPECTO DEL PROCEDIMIENTO FACTURADO CONFORME AL CÓDIGO 2230 Y OBJETADO."
        assert _normalizar_codigo_dictamen(texto, "AU0601", None, ["2230"]) == texto

    def test_facturado_con_codigo_tampoco(self):
        texto = "DEL SERVICIO FACTURADO CON CÓDIGO 425458 POR UN VALOR DE $ 438.400."
        assert _normalizar_codigo_dictamen(texto, "CL0101", None, ["425458"]) == texto

    @pytest.mark.parametrize(
        "texto",
        [
            "ESE HUS NO ACEPTA LA GLOSA CÓDIGO 2230 INTERPUESTA POR LA ENTIDAD.",
            "ESE HUS NO ACEPTA LA GLOSA CON CÓDIGO 2230 INTERPUESTA POR LA ENTIDAD.",
        ],
    )
    def test_puesto_como_codigo_de_la_glosa_se_corrige_igual(self, texto):
        """Revisión corta: la excepción es para el código del servicio, no
        para el de la glosa."""
        salida = _normalizar_codigo_dictamen(texto, "AU0601", None, ["2230"])
        assert "CÓDIGO AU0601" in salida and "2230" not in salida

    def test_lo_de_antes_sigue_igual(self):
        """Sin rótulo de por medio, la red corrige como siempre (caso 12 de junio:
        «CÓDIGO 12345» inventado)."""
        salida = _normalizar_codigo_dictamen("LA GLOSA CON CÓDIGO 12345 SE RESPONDE.", "CL0801")
        assert "CÓDIGO CL0801" in salida

    def test_sin_la_lista_la_funcion_se_usa_como_antes(self):
        salida = _neutralizar_cups_sin_respaldo(self.ARG, AU0601.upper(), "AU0601")
        assert "CÓDIGO 2230" in salida


# ── El motor completo, con la respuesta de la IA escrita a mano ──────────────


def _preparar(monkeypatch, argumento: str, capturado: dict):
    import app.services.dictamen_directo as dd
    import app.services.validador_dictamen as vd
    from app.services.glosa_service import GlosaService

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(vd, "detectar_defectos_criticos", lambda *a, **k: [])
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)

    async def fake(self, system, user, eps="", codigo="", **k):
        # Solo el prompt principal: si hay clave de Anthropic en el entorno, el
        # motor hace después la llamada de auto-crítica, que no trae la ficha.
        if "BLOQUE 1: DATOS DEL CASO" in user:
            capturado["user"] = user
        return (f"<paciente>N/A</paciente><argumento>{argumento}</argumento>", "stub")

    monkeypatch.setattr(GlosaService, "_llamar_ia", fake)


async def _analizar(fila: str, contexto_pdf: str = ""):
    from app.models.schemas import GlosaInput
    from app.services.glosa_service import GlosaService

    data = GlosaInput(
        eps="DISPENSARIO MEDICO",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=fila,
        valor_aceptado="0",
        numero_factura="HUS0000538275",
    )
    return await GlosaService(groq_api_key=None).analizar(
        data, contexto_pdf=contexto_pdf, contratos_db={}
    )


def _argumento(dictamen: str) -> str:
    i = dictamen.index("white-space:pre-wrap;")
    return dictamen[dictamen.index(">", i) + 1 : dictamen.index("</div>", i)]


RELLENO = "EL SERVICIO FUE PRESTADO POR INDICACIÓN DEL EQUIPO TRATANTE. " * 3
PETICION = "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."


class TestElMotorCompleto:
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "fila,codigo",
        [(AU0601, "FMQ943"), (AU0602, "FMQ0429"), (CL0101, "129A02H")],
    )
    async def test_el_prompt_lleva_el_codigo_del_concepto(self, monkeypatch, fila, codigo):
        capturado: dict = {}
        _preparar(monkeypatch, "ESE HUS NO ACEPTA LA GLOSA. " + RELLENO + PETICION, capturado)
        await _analizar(fila)
        renglon = re.search(r"•\s*CUPS\s*:\s*(\S+)", capturado["user"])
        assert renglon and renglon.group(1) == codigo, renglon and renglon.group(0)

    @pytest.mark.asyncio
    async def test_conforme_al_y_objetado_ya_no_sale(self, monkeypatch):
        """El texto que escribió la IA en el GL-4639, con la cadena completa:
        motor + última milla del router."""
        arg = (
            "ESE HUS NO ACEPTA LA GLOSA APLICADA POR CONCEPTO DE AUTORIZACIÓN, INTERPUESTA POR "
            "DISPENSARIO MEDICO, RESPECTO DEL PROCEDIMIENTO FACTURADO CONFORME AL CUPS 2230 Y "
            "OBJETADO POR UN VALOR DE $804.000, CON FACTURA HUS0000538275. " + RELLENO + PETICION
        )
        _preparar(monkeypatch, arg, {})
        r = await _analizar(AU0601)
        final = _quitar_causal_propia_del_cuerpo(r.dictamen, "AU0601")
        assert "CONFORME AL CÓDIGO 2230 Y OBJETADO" in _argumento(final)
        assert "CONFORME AL Y" not in final
        # El aviso dice la verdad: el código que nombra está en el escrito.
        assert "REVISE EL CÓDIGO ANTES DE RADICAR: 2230" in final

    @pytest.mark.asyncio
    async def test_el_425458_del_cl0101_no_desaparece(self, monkeypatch):
        arg = (
            "ESE HUS NO ACEPTA GLOSA CL0101 POR CONCEPTO DE PRESUNTA NO PERTINENCIA, DADO QUE LA "
            "EJECUCIÓN DEL SERVICIO FACTURADO CON CUPS 425458 POR UN VALOR DE $ 438.400 OBEDECIÓ "
            "AL CRITERIO DEL MÉDICO TRATANTE. " + RELLENO + PETICION
        )
        _preparar(monkeypatch, arg, {})
        r = await _analizar(
            CL0101, "═══ DOCUMENTO: FEV_900006037_HUS538275.pdf ═══\nSERVICIO 425458\n"
        )
        final = _quitar_causal_propia_del_cuerpo(r.dictamen, "CL0101")
        assert "FACTURADO CON CÓDIGO 425458 POR UN VALOR" in _argumento(final)
        assert "REVISE EL CÓDIGO ANTES DE RADICAR: 425458" in final
