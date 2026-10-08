"""08-10-2026, noche: los NO LISTO que quedaban en la batería 55f35501.

Con el #933 la batería bajó de 45 a 16 NO LISTO (de ellos, 3 de N26, que no
trae entidad a propósito). Yesid decidió atacar los 13 restantes uno por uno,
en vez del cambio grande («el motor pone las normas»), que quedó en pausa:

- **N02 (3): falso «responde a otra cosa».** La objeción de la entidad solo
  vuelve a describir el medicamento: «SERVICIO SIN COBERTURA DEXTROSA AL 10%
  (BXT) SOLUCION INYECTABLE BOLSA…». Las únicas palabras que no estaban en el
  renglón del servicio eran SOLUCIÓN e INYECTABLE, la presentación, y el escrito
  que contestaba la cobertura de la dextrosa salía bloqueado por no decirlas.
- **N23-3: falso hallazgo grave.** «LA ENTIDAD RECLAMA… (3) NO SE EVIDENCIA
  EPICRISIS DE LA ESTANCIA» repite las palabras de la glosa; dos revisiones lo
  leían como si el hospital certificara lo que dice la epicrisis.
- **Al segundo intento no llegaban** la tarifa que «coincide» sin una sola
  cifra (N16, N17, N25), la objeción no contestada ni el hecho clínico sin
  soporte (N19-3: «LA EPICRISIS INDICA EGRESO AL TERCER DÍA»).
- **La segunda respuesta se descartaba por empate.** Si quitaba la cita
  inventada pero no nombraba el código, quedaba con el mismo número de defectos
  y ganaba la primera. Ahora pesan primero los que dejan el escrito NO LISTO, y
  si después del segundo intento sigue uno de esos, hay un tercero (nunca más).

Los textos son de la batería: casos inventados, sin pacientes.
"""

from __future__ import annotations

import pytest

GLOSA_N02 = (
    "CO0701 - Los medicamentos o APME relacionados en los soportes de cobro no están "
    "incluidos en la respectiva cobertura - CUPS 1982214-2 - DEXTROSA A.D. AL 10% BOLSA X "
    "500ML - Valor objetado: $ 5.100 - CO0701 SERVICIO SIN COBERTURA DEXTROSA AL 10% (BXT) "
    "SOLUCION INYECTABLE BOLSA POR 500ML CÓDIGO P1982214-02"
)
# N02-1 de la batería 55f35501: contesta la cobertura de la dextrosa.
ESCRITO_N02 = (
    "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE SERVICIO PRESUNTAMENTE NO COBIJADO POR EL PLAN "
    "DE BENEFICIOS, DADO QUE EL ÍTEM FACTURADO CORRESPONDE AL MEDICAMENTO DEXTROSA AL 10% "
    "BOLSA 500ML CON CUM 1982214-2, INCLUIDO EN EL PLAN DE BENEFICIOS EN SALUD CON CARGO A LA "
    "UPC. SI LA OBJECIÓN DE LA ENTIDAD PAGADORA INVOCA UNA EXCLUSIÓN ESPECÍFICA, CORRESPONDE AL "
    "PAGADOR APORTAR LOS FUNDAMENTOS QUE SUSTENTEN DICHA EXCLUSIÓN. LA LEY 1751 DE 2015 "
    "GARANTIZA LA INTEGRALIDAD DEL DERECHO FUNDAMENTAL A LA SALUD Y PROHÍBE FRAGMENTAR LA "
    "ATENCIÓN POR RAZONES DE COBERTURA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO "
    "ÍNTEGRO DE LO FACTURADO."
)
GLOSA_N23 = (
    "SO0101 - Ausencia o inconsistencia en la epicrisis que soporta la estancia - NO SE "
    "EVIDENCIA EPICRISIS - CUPS 129A02 - INTERNACION GENERAL - Valor objetado: $ 90.000 - "
    "SO0101 NO SE EVIDENCIA EPICRISIS DE LA ESTANCIA $90000"
)
# N23-3: repite lo que reclama la entidad.
FRASE_N23 = (
    "ESE HUS NO ACEPTA LA GLOSA SO0101 POR CONCEPTO DE AUSENCIA O INCONSISTENCIA EN LA "
    "EPICRISIS QUE SOPORTA LA ESTANCIA, DADO QUE LA ENTIDAD RECLAMA (1) AUSENCIA DE EPICRISIS, "
    "(2) INCONSISTENCIA DE EPICRISIS, (3) NO SE EVIDENCIA EPICRISIS DE LA ESTANCIA Y (4) VALOR "
    "OBJETADO DE $ 90.000, SIN QUE HAYA PRESENTADO PRUEBA CONCRETA DE TAL FALTA EN EL "
    "EXPEDIENTE."
)
# Una afirmación de verdad sobre un documento que nadie adjuntó.
AFIRMACION = "LA EPICRISIS REGISTRA QUE EL PACIENTE PERMANECIÓ HOSPITALIZADO CINCO DÍAS."


# ── 1. N02: la presentación del medicamento no es lo que se objeta ───────
class TestN02LaPresentacionNoEsLaObjecion:
    def test_el_escrito_que_contesta_la_cobertura_contesta(self):
        from app.services.lo_que_pide_la_entidad import el_escrito_contesta, lo_que_echa_de_menos

        reclamo = lo_que_echa_de_menos(GLOSA_N02)
        assert "SOLUCION" not in (reclamo.get("claves") or [])
        assert "INYECTABLE" not in (reclamo.get("claves") or [])
        assert el_escrito_contesta(ESCRITO_N02, reclamo)

    def test_un_escrito_que_habla_de_otra_cosa_sigue_sin_contestar(self):
        from app.services.lo_que_pide_la_entidad import el_escrito_contesta, lo_que_echa_de_menos

        otro = (
            "ESE HUS NO ACEPTA LA GLOSA CO0701. LA FACTURA SE RADICÓ DENTRO DEL PLAZO Y CON SUS "
            "SOPORTES. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        assert not el_escrito_contesta(otro, lo_que_echa_de_menos(GLOSA_N02))


# ── 2. N23-3: repetir a la entidad no es certificar un documento ─────────
class TestN23LasPalabrasDeLaGlosa:
    def test_la_revision_de_citas_no_lo_marca(self):
        from app.services.extractor_folios import afirmaciones_documentales_sin_respaldo

        assert afirmaciones_documentales_sin_respaldo(FRASE_N23, GLOSA_N23) == []
        # Sin la glosa (como antes), sí lo marcaba.
        assert afirmaciones_documentales_sin_respaldo(FRASE_N23, "")

    def test_el_freno_de_hechos_clinicos_no_lo_marca(self):
        from app.services.glosa_service import _afirma_hechos_clinicos_sin_soporte

        assert not _afirma_hechos_clinicos_sin_soporte(FRASE_N23, False, GLOSA_N23)
        assert _afirma_hechos_clinicos_sin_soporte(FRASE_N23, False)

    def test_una_afirmacion_de_verdad_se_sigue_marcando(self):
        from app.services.extractor_folios import afirmaciones_documentales_sin_respaldo
        from app.services.glosa_service import _afirma_hechos_clinicos_sin_soporte

        assert afirmaciones_documentales_sin_respaldo(AFIRMACION, GLOSA_N23) == [AFIRMACION]
        assert _afirma_hechos_clinicos_sin_soporte(AFIRMACION, False, GLOSA_N23)

    def test_menos_de_cuatro_palabras_seguidas_no_tapan_nada(self):
        from app.services.extractor_folios import _sin_lo_que_dice_la_glosa

        frase = "LA EPICRISIS REGISTRA EL EGRESO."
        assert _sin_lo_que_dice_la_glosa(frase, "LA EPICRISIS REGISTRA OTRA COSA") == frase


# ── 3. El segundo y el tercer intento, con el motor completo ─────────────
MARCA_REINTENTO = "TU RESPUESTA ANTERIOR TUVO DEFECTOS CRÍTICOS"
GLOSA_CO = (
    "CO0801 - Apoyos diagnósticos no incluidos en la cobertura - SE GLOSA POR SER UN "
    "SERVICIO NO INCLUIDO EN EL PLAN DE BENEFICIOS EN SALUD - CUPS 881202 - "
    "ECOCARDIOGRAMA TRANSTORACICO - Valor objetado: $ 310.000"
)
LIMPIO = (
    "ESE HUS NO ACEPTA LA GLOSA CO0801 POR CONCEPTO DE APOYOS DIAGNÓSTICOS NO INCLUIDOS EN LA "
    "COBERTURA, DADO QUE EL ECOCARDIOGRAMA TRANSTORÁCICO CON CUPS 881202, VALOR OBJETADO $ "
    "310.000, ESTÁ INCLUIDO EN EL PLAN DE BENEFICIOS EN SALUD CON CARGO A LA UPC Y LA ENTIDAD NO "
    "PRECISA LA EXCLUSIÓN QUE INVOCA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO ÍNTEGRO "
    "DE LO FACTURADO."
)
CITA = "LA HISTORIA CLÍNICA CONSTITUYE DOCUMENTO DE PLENA PRUEBA MÉDICO-LEGAL"
CON_CITA = LIMPIO.replace(
    " SE SOLICITA", f' LA RESOLUCIÓN 1995 DE 1999 DISPONE: "{CITA}". SE SOLICITA'
)
# Quita la cita pero no nombra el código (un defecto que no bloquea).
SIN_CITA_SIN_CODIGO = LIMPIO.replace("LA GLOSA CO0801 POR", "LA GLOSA POR")


class _Indice:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {"construyendo": False}


async def _motor(
    monkeypatch, respuestas: list[str], *, eps="SANITAS", glosa=GLOSA_CO, contratos=None
):
    """El motor completo. La IA contesta `respuestas[0]` la primera vez y, en cada
    reintento, la siguiente de la lista (la última se repite)."""
    import app.services.dictamen_directo as dd
    import app.services.glosa_service as gs
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(sas, "get_indexer", lambda: _Indice())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    pedidos: list[str] = []

    async def fake(self, system, user, eps="", codigo="", **k):
        pedidos.append(user)
        n = sum(1 for u in pedidos if MARCA_REINTENTO in u)
        texto = respuestas[min(n, len(respuestas) - 1)]
        return f"<paciente>N/A</paciente><argumento>{texto}</argumento>", "stub"

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake)
    data = GlosaInput(
        eps=eps,
        etapa="RESPUESTA A GLOSA",
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS9950302000",
    )
    resultado = await gs.GlosaService(groq_api_key=None).analizar(
        data, contratos_db=contratos or {}
    )
    return resultado, [u for u in pedidos if MARCA_REINTENTO in u]


@pytest.mark.asyncio
async def test_la_segunda_que_quita_la_cita_gana_aunque_no_nombre_el_codigo(monkeypatch):
    resultado, reintentos = await _motor(monkeypatch, [CON_CITA, SIN_CITA_SIN_CODIGO])
    assert len(reintentos) == 1  # la segunda no deja nada que bloquee: no hay tercera
    assert CITA not in (resultado.dictamen or "")


@pytest.mark.asyncio
async def test_si_la_segunda_sigue_con_la_cita_hay_una_tercera(monkeypatch):
    otra = CON_CITA.replace(CITA, "EL PLAN DE BENEFICIOS ES DE OBLIGATORIO RECONOCIMIENTO")
    resultado, reintentos = await _motor(monkeypatch, [CON_CITA, otra, LIMPIO])
    assert len(reintentos) == 2
    assert CITA not in (resultado.dictamen or "")
    assert "OBLIGATORIO RECONOCIMIENTO" not in (resultado.dictamen or "")
    assert not any("GRAVE" in m for m in (resultado.motivos_bloqueo or []))


@pytest.mark.asyncio
async def test_la_objecion_no_contestada_se_le_devuelve_a_la_ia(monkeypatch):
    otro = (
        "ESE HUS NO ACEPTA LA GLOSA CO0701 POR $ 5.100. LA FACTURA SE RADICÓ DENTRO DEL PLAZO Y "
        "CON SUS SOPORTES. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    resultado, reintentos = await _motor(
        monkeypatch, [otro, ESCRITO_N02], eps="NUEVA EPS", glosa=GLOSA_N02
    )
    assert reintentos and "«la respectiva cobertura» y el escrito no lo nombra" in reintentos[0]
    assert "DEXTROSA" in (resultado.dictamen or "").upper()


@pytest.mark.asyncio
async def test_la_tarifa_sin_cifra_se_le_devuelve_a_la_ia(monkeypatch):
    glosa = (
        "TA0801 - EL VALOR FACTURADO SUPERA LA TARIFA PACTADA - CUPS 883101 - RESONANCIA "
        "MAGNETICA DE CEREBRO - Valor objetado: $ 1.234.500"
    )
    sin_cifra = (
        "ESE HUS NO ACEPTA LA GLOSA TA0801 POR $ 1.234.500, DADO QUE EL VALOR FACTURADO "
        "COINCIDE CON LA TARIFA SOAT PLENA DE LA RESONANCIA. SE SOLICITA EL LEVANTAMIENTO DE LA "
        "GLOSA."
    )
    sin_afirmar = (
        "ESE HUS NO ACEPTA LA GLOSA TA0801 POR $ 1.234.500. LA ENTIDAD NO EXHIBE LA "
        "LIQUIDACIÓN CON LA QUE CALCULA QUE EL VALOR FACTURADO SUPERA LO PACTADO NI SEÑALA LA "
        "CLÁUSULA QUE FIJA ESE TOPE. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    _, reintentos = await _motor(
        monkeypatch,
        [sin_cifra, sin_afirmar],
        eps="FAMISANAR EPS",
        glosa=glosa,
        contratos={"FAMISANAR EPS": "CONTRATO 2026"},
    )
    assert reintentos and "no escribes ninguna cuenta" in reintentos[0]


@pytest.mark.asyncio
async def test_sin_nada_que_bloquee_no_hay_tercera(monkeypatch):
    """La segunda solo deja un detalle que no bloquea: no se gasta otra llamada."""
    _, reintentos = await _motor(monkeypatch, [SIN_CITA_SIN_CODIGO, SIN_CITA_SIN_CODIGO])
    assert len(reintentos) == 1


@pytest.mark.asyncio
async def test_el_correo_no_gasta_un_segundo_intento_en_una_defensa_normal(monkeypatch):
    """El validador pedía el correo de Cartera en todo escrito; el prompt lo
    prohíbe y el motor lo borra en una defensa normal. En la batería 55f35501
    era el único defecto en 24 primeras respuestas: 24 llamadas de más."""
    sin_correo = LIMPIO.replace(
        "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO ÍNTEGRO DE LO FACTURADO.",
        "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.",
    )
    assert sin_correo != LIMPIO
    _, reintentos = await _motor(monkeypatch, [sin_correo])
    assert reintentos == []


# ── 4. Las órdenes que se contradecían en el prompt ──────────────────────
class TestElPromptNoSeContradice:
    """La IA recibía a la vez «PROHIBIDO: cálculos aritméticos visibles» y, en
    tarifa, «LA CUENTA YA ESTÁ HECHA — ÚSALA… las UVB, la multiplicación y el
    total». Los 5 NO LISTO de tarifa de la batería 55f35501 (N16, N17, N25)
    tenían la cuenta en el prompt y no la escribieron."""

    def test_la_regla_general_ya_no_prohibe_escribir_la_cuenta(self):
        from app.services.glosa_ia_prompts import SYSTEM_BASE, SYSTEM_TA

        for prompt in (SYSTEM_BASE, SYSTEM_TA):
            assert "Cálculos aritméticos visibles" not in prompt
            assert "LA CUENTA YA ESTÁ HECHA» SÍ se escribe" in prompt

    def test_la_lista_de_chequeo_no_pide_lo_que_la_regla_dura_prohibe(self):
        from app.services.glosa_ia_prompts import SYSTEM_BASE

        assert "al menos 3 normas" not in SYSTEM_BASE
        assert "escalera procesal y contacto" not in SYSTEM_BASE

    def test_el_encabezado_de_groq_no_pide_los_correos(self):
        import inspect

        import app.services.glosa_service as gs

        fuente = inspect.getsource(gs)
        inicio = fuente.index("_ANTI_COPIA_PREFIX = (")
        prefijo = fuente[inicio : fuente.index("system_reforzado =", inicio)]
        assert "@HUS.GOV.CO" not in prefijo
        assert "10 DIAS HABILES" not in prefijo


class TestElBloqueDeLaTarifa:
    def test_sin_factor_no_dice_none_y_los_pesos_van_a_la_colombiana(self):
        from app.services.tarifas_oficiales import contexto_tarifa_oficial

        bloque = contexto_tarifa_oficial("883101")  # N17: RM de cerebro
        assert "None" not in bloque
        assert "$662.400" in bloque
        assert "$662,400" not in bloque

    def test_con_factor_lo_sigue_mostrando(self):
        from app.services.tarifas_oficiales import contexto_tarifa_oficial

        bloque = contexto_tarifa_oficial("890202H1")
        assert "Factor: 1.86 SMDLV → Valor oficial 2026: $109.000" in bloque
