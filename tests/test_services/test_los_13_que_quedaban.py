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

    @pytest.mark.parametrize(
        "glosa, debe_exigir",
        [
            (
                "FA0601 - Diferencia en cantidades - CUM 19900123-1 - DICLOFENACO 75MG - Valor "
                "objetado: $ 3.000 - SE FACTURA TABLETA Y SE ADMINISTRO AMPOLLA",
                {"TABLETA", "AMPOLLA"},
            ),
            (
                "CL0201 - Pertinencia - CUM 1234 - OMEPRAZOL 40MG POLVO PARA RECONSTITUIR - "
                "Valor objetado: $ 9.000 - NO PERTINENTE VIA ENDOVENOSA PACIENTE TOLERA VIA ORAL",
                {"ORAL"},
            ),
            # Nombra el producto Y discute la presentación (segunda revisión).
            (
                "FA0601 - Diferencia - CUM 19900123-1 - DICLOFENACO 75MG - Valor objetado: "
                "$ 3.000 - SE FACTURA DICLOFENACO TABLETA Y SE ADMINISTRO DICLOFENACO AMPOLLA",
                {"TABLETA", "AMPOLLA"},
            ),
            (
                "FA0601 - Diferencia - CUM 123 - ENOXAPARINA 40MG JERINGA PRELLENADA - Valor "
                "objetado: $ 3.000 - SE FACTURA JERINGA PRELLENADA Y SE ADMINISTRO AMPOLLA",
                {"AMPOLLA"},
            ),
        ],
    )
    def test_si_lo_objetado_es_la_presentacion_se_sigue_exigiendo(self, glosa, debe_exigir):
        """Revisión del 08-10: como relleno fijo, «TABLETA… AMPOLLA» dejaba solo
        «ADMINISTRÓ» para exigir. Solo se aparta cuando la entidad vuelve a
        nombrar el producto del renglón, como en N02."""
        from app.services.lo_que_pide_la_entidad import lo_que_echa_de_menos

        assert debe_exigir <= set(lo_que_echa_de_menos(glosa).get("claves") or [])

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
        # 14-10-2026 (batería b5dd0fd1, SM-03): sin la glosa también queda libre.
        # Esta línea fijaba que sin la glosa sí se marcaba, y era una marca de más:
        # el verbo es el «NO SE EVIDENCIA» del punto (3), negado y de otra parte de
        # la enumeración, y desde ese día el freno no lo cuenta (MG-03: lo negado
        # no cuenta).
        assert not _afirma_hechos_clinicos_sin_soporte(FRASE_N23, False)

    def test_una_afirmacion_de_verdad_se_sigue_marcando(self):
        from app.services.extractor_folios import afirmaciones_documentales_sin_respaldo
        from app.services.glosa_service import _afirma_hechos_clinicos_sin_soporte

        assert afirmaciones_documentales_sin_respaldo(AFIRMACION, GLOSA_N23) == [AFIRMACION]
        assert _afirma_hechos_clinicos_sin_soporte(AFIRMACION, False, GLOSA_N23)

    @pytest.mark.parametrize(
        "escrito, glosa",
        [
            # El nombre del documento viene de la glosa; el verbo, no.
            (
                "LA EPICRISIS DE LA ESTANCIA REGISTRA QUE EL PACIENTE PERMANECIÓ "
                "HOSPITALIZADO CINCO DÍAS.",
                GLOSA_N23,
            ),
            (
                "LA HISTORIA CLINICA COMPLETA EVIDENCIA QUE EL PACIENTE FUE VALORADO POR "
                "MEDICINA INTERNA EL 3 DE MARZO.",
                "NO SE ANEXA LA HISTORIA CLINICA COMPLETA",
            ),
            # La glosa lo negaba y el escrito le quitó el «NO».
            (
                "SE EVIDENCIA EN LA HISTORIA CLINICA QUE EL PACIENTE REQUIERA ESTANCIA POR "
                "INESTABILIDAD HEMODINAMICA.",
                "NO SE EVIDENCIA EN LA HISTORIA CLINICA QUE EL PACIENTE REQUIERA ESTANCIA",
            ),
            # El «NO» va tres palabras antes del verbo (segunda revisión).
            (
                "EL PROCEDIMIENTO FACTURADO SE ENCUENTRA REGISTRADO EN LA HISTORIA CLINICA.",
                "NO SE ENCUENTRA REGISTRADO EN LA HISTORIA CLINICA EL PROCEDIMIENTO FACTURADO",
            ),
            (
                "SE HA DOCUMENTADO EN LA HISTORIA CLINICA LA INDICACION DEL PROCEDIMIENTO.",
                "NO SE HA DOCUMENTADO EN LA HISTORIA CLINICA LA INDICACION DEL PROCEDIMIENTO",
            ),
            # Copia el verbo de la glosa y le cambia el dato.
            (
                "LA EPICRISIS REGISTRA EGRESO EL DIA 5.",
                "SE GLOSA PORQUE LA EPICRISIS REGISTRA EGRESO EL DIA 3",
            ),
        ],
    )
    def test_lo_que_afirma_el_hospital_se_sigue_marcando(self, escrito, glosa):
        """Revisión del 08-10: tapar todo lo copiado escondía estas tres."""
        from app.services.extractor_folios import afirmaciones_documentales_sin_respaldo

        assert afirmaciones_documentales_sin_respaldo(escrito, glosa)

    def test_repetir_la_negacion_de_la_entidad_no_se_marca(self):
        from app.services.extractor_folios import afirmaciones_documentales_sin_respaldo

        glosa = "NO SE EVIDENCIA EN LA HISTORIA CLINICA QUE EL PACIENTE REQUIERA ESTANCIA"
        escrito = (
            "LA ENTIDAD AFIRMA QUE NO SE EVIDENCIA EN LA HISTORIA CLINICA QUE EL PACIENTE "
            "REQUIERA ESTANCIA."
        )
        assert afirmaciones_documentales_sin_respaldo(escrito, glosa) == []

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
    # 09-10-2026 (batería 71cab92a): lo que se le devuelve es el producto que la
    # entidad objeta, no la causal. Antes decía «la respectiva cobertura… no lo
    # nombra», y la plantilla CO-G01 pasaba con solo decir COBERTURA.
    assert reintentos and "(faltan DEXTROSA)" in reintentos[0]
    assert "DEXTROSA" in (resultado.dictamen or "").upper()


@pytest.mark.asyncio
async def test_la_tarifa_sin_cifra_se_le_devuelve_a_la_ia(monkeypatch):
    """Cuando el motor no tiene la cuenta (sin anexo ni fecha), nadie la pone:
    el segundo intento le pide a la IA quitar la afirmación."""
    import app.services.glosa_service as gs

    monkeypatch.setattr(gs, "_parrafo_de_tarifa_del_motor", lambda *a, **k: ("", None))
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
    assert reintentos and "no muestra ninguna cuenta" in reintentos[0]
    # No se le piden cifras: el system prompt le prohíbe escribir plata y la red
    # de valores inventados borraría las que escriba (revisión del 08-10).
    assert "no escribas cifras de tarifa" in reintentos[0]


@pytest.mark.asyncio
async def test_si_el_motor_pone_la_cuenta_no_se_le_pide_a_la_ia(monkeypatch):
    """Con el párrafo de tarifa del motor (que se pega después), el escrito final
    trae la cuenta: no hay por qué gastar un segundo intento (revisión del 08-10)."""
    import app.services.glosa_service as gs

    monkeypatch.setattr(
        gs,
        "_parrafo_de_tarifa_del_motor",
        lambda *a, **k: (
            "LA TARIFA DEL SERVICIO CONSTA EN EL ANEXO TARIFARIO DEL CONTRATO: $ 1.300.000. "
            "EL VALOR FACTURADO, $ 1.234.500, NO LA SUPERA.",
            None,
        ),
    )
    glosa = (
        "TA0801 - EL VALOR FACTURADO SUPERA LA TARIFA PACTADA - CUPS 883101 - RESONANCIA "
        "MAGNETICA DE CEREBRO - Valor objetado: $ 1.234.500"
    )
    sin_cifra = (
        "ESE HUS NO ACEPTA LA GLOSA TA0801 POR $ 1.234.500, DADO QUE EL VALOR FACTURADO "
        "COINCIDE CON LA TARIFA SOAT PLENA DE LA RESONANCIA. SE SOLICITA EL LEVANTAMIENTO DE LA "
        "GLOSA."
    )
    _, reintentos = await _motor(
        monkeypatch,
        [sin_cifra],
        eps="FAMISANAR EPS",
        glosa=glosa,
        contratos={"FAMISANAR EPS": "CONTRATO 2026"},
    )
    assert not any("no muestra ninguna cuenta" in r for r in reintentos)


@pytest.mark.asyncio
async def test_una_segunda_sin_escrito_no_le_gana_a_la_primera(monkeypatch):
    """Revisión del 08-10: «ESE HUS NO ACEPTA LA GLOSA.» pesaba menos que un
    escrito completo con una cita mala, se quedaba, y el análisis se caía."""
    resultado, reintentos = await _motor(monkeypatch, [CON_CITA, "ESE HUS NO ACEPTA LA GLOSA."])
    assert reintentos
    assert "ECOCARDIOGRAMA" in (resultado.dictamen or "").upper()


def test_la_sugerencia_del_hecho_clinico_no_lleva_al_mismo_freno():
    """La sugerencia vieja («pide que precise qué documento y qué folio echa de
    menos») llevaba a una frase que el freno vuelve a marcar."""
    from app.services.glosa_service import _afirma_hechos_clinicos_sin_soporte

    vieja = (
        "SE SOLICITA A LA ENTIDAD QUE PRECISE QUÉ FOLIO DE LA HISTORIA CLÍNICA ECHA DE MENOS, "
        "PUES SU GLOSA NO LO INDICA."
    )
    nueva = (
        "SE SOLICITA A LA ENTIDAD QUE PRECISE QUÉ SOPORTE ECHA DE MENOS, PUES SU GLOSA NO LO "
        "INDICA."
    )
    # 14-10-2026 (batería b5dd0fd1, SM-03): fijaba que el freno marcaba la vieja
    # por «…DE LA HISTORIA CLÍNICA… SU GLOSA NO LO INDICA». Era una marca de más
    # (el «INDICA» va negado y habla de la glosa), y desde ese día el freno no la
    # cuenta. Lo que cuida la prueba sigue: la nueva no lleva al mismo freno.
    assert not _afirma_hechos_clinicos_sin_soporte(vieja, False)
    assert not _afirma_hechos_clinicos_sin_soporte(nueva, False)


@pytest.mark.asyncio
async def test_el_reintento_del_hecho_clinico_pide_el_soporte_sin_nombrar_el_documento(
    monkeypatch,
):
    glosa = (
        "SO0101 - Ausencia de epicrisis - CUPS 129A02 - INTERNACION GENERAL - Valor objetado: "
        "$ 90.000"
    )
    con_hecho = (
        "ESE HUS NO ACEPTA LA GLOSA SO0101 POR $ 90.000. LA EPICRISIS REGISTRA QUE EL PACIENTE "
        "PERMANECIÓ HOSPITALIZADO CINCO DÍAS. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    _, reintentos = await _motor(monkeypatch, [con_hecho], eps="NUEVA EPS", glosa=glosa)
    assert reintentos
    pedido = reintentos[0].split(MARCA_REINTENTO)[-1]
    # Revisión en contra del 13-10: la SO0101 ya dice cuál es (la epicrisis), y
    # el prompt del caso dice «no le pidas precisarlo». El pedido dice lo mismo:
    # ofrecerla por su nombre, sin un verbo clínico al lado.
    # 14-10-2026 (batería b5dd0fd1, SM-05): fijaba «ofrece «epicrisis» por su
    # nombre», que la IA copiaba en el escrito; ahora la oración que la ofrece.
    assert "pone a disposición de la entidad la epicrisis" in pedido.lower()
    assert "por su nombre" not in pedido.lower()
    assert "precise qué" not in pedido
    assert "exige a la EPS que precise" not in pedido
    assert "qué documento y qué folio" not in pedido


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
    """Órdenes del mismo prompt que se contradecían: la lista de chequeo contra
    la REGLA DURA, y el encabezado de Groq contra las dos."""

    def test_la_lista_de_chequeo_no_pide_lo_que_la_regla_dura_prohibe(self):
        from app.services.glosa_ia_prompts import SYSTEM_BASE

        assert "al menos 3 normas" not in SYSTEM_BASE
        assert "escalera procesal y contacto" not in SYSTEM_BASE

    def test_el_encabezado_de_groq_no_pide_los_correos(self):
        import inspect

        import app.services.glosa_service as gs

        import re

        fuente = inspect.getsource(gs)
        inicio = fuente.index("_ANTI_COPIA_PREFIX = (")
        prefijo = fuente[inicio : fuente.index("system_reforzado =", inicio)]
        # Sin los cortes de renglón que ruff pone entre pedazos de la cadena.
        prefijo = re.sub(r'"\s*\n\s*(?:#[^\n]*\n\s*)*f?"', "", prefijo)
        assert "10 DIAS HABILES" not in prefijo
        # Los correos, solo en ratificada o extemporánea: el validador los exige
        # ahí, y las ratificadas de aseguradoras y ARL las escribe la IA.
        assert "Solo si el caso es una glosa RATIFICADA o EXTEMPORANEA" in prefijo
        # Antes de la petición: lo de después lo corta `truncar_despues_de_levantamiento`.
        assert "justo ANTES de esa peticion" in prefijo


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


@pytest.mark.asyncio
async def test_en_la_auditoria_previa_no_se_pide_contestar_la_objecion(monkeypatch):
    """El freno «no contesta» del final solo mira una defensa. El segundo
    intento tampoco le pide a la IA contestar la objeción si no está
    defendiendo (revisión del 08-10)."""
    import app.services.glosa_service as gs

    pedidos: list[str] = []

    async def fake(self, system, user, eps="", codigo="", **k):
        pedidos.append(user)
        return "<paciente>N/A</paciente><argumento>" + (
            "ESE HUS NO ACEPTA LA GLOSA CO0701 POR $ 5.100. LA FACTURA SE RADICÓ DENTRO DEL "
            "PLAZO Y CON SUS SOPORTES. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        ) + "</argumento>", "stub"

    import app.services.dictamen_directo as dd
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(sas, "get_indexer", lambda: _Indice())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake)
    data = GlosaInput(
        eps="NUEVA EPS",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=GLOSA_N02,
        valor_aceptado="0",
        numero_factura="HUS9950302000",
        modo_respuesta="auditoria_previa",
    )
    await gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={})
    # 09-10-2026 (batería 71cab92a): el reclamo de N02 sale ahora de la
    # observación (el producto), y su aviso dice «no lo contesta», no «no lo
    # nombra». Se miran las dos formas para que la prueba no pase en vacío.
    assert not any("no lo nombra" in u or "no lo contesta" in u for u in pedidos)


@pytest.mark.asyncio
async def test_el_tercer_intento_sigue_pidiendo_la_razon_clinica(monkeypatch):
    """Revisión del 08-10: si la segunda quita la cita pero sigue sin la razón
    clínica, el tercer pedido llevaba solo los defectos de la segunda —sin la
    regla ④— y la IA no se enteraba de que faltaba."""
    from tests.test_services.test_la_plantilla_cl_con_la_razon_clinica import (
        CL0101_GL4653,
        CON_PARRAFO_Y_LA_OBJECION,
        _motor_con_la_ia,
    )

    pura_con_cita = CL0101_GL4653.replace(
        " SE SOLICITA EL LEVANTAMIENTO",
        f' LA RESOLUCIÓN 1995 DE 1999 DISPONE: "{CITA}". SE SOLICITA EL LEVANTAMIENTO',
    )
    assert pura_con_cita != CL0101_GL4653
    _, llamadas = await _motor_con_la_ia(
        monkeypatch, [pura_con_cita, CL0101_GL4653, CON_PARRAFO_Y_LA_OBJECION]
    )
    # El segundo pedido ya llevaba la regla ④. La segunda quitó la cita y no trajo
    # nada nuevo: el tercer pedido sería idéntico y no se paga (segunda revisión;
    # cuando sí hay tercero, ver `test_el_tercer_pedido_conserva_lo_pedido…`).
    assert len(llamadas) == 2
    assert "Agrega ANTES del cierre un párrafo" in llamadas[1].split(MARCA_REINTENTO)[-1]


@pytest.mark.asyncio
async def test_el_tercer_pedido_conserva_lo_pedido_aunque_la_segunda_se_acepte(monkeypatch):
    """Segunda revisión: si la segunda mejoraba, el tercer pedido llevaba solo
    sus defectos y dejaba de pedir la razón clínica que pidió el segundo."""
    from tests.test_services.test_la_plantilla_cl_con_la_razon_clinica import (
        CL0101_GL4653,
        CON_PARRAFO_Y_LA_OBJECION,
        _motor_con_la_ia,
    )

    def con(texto, cita):
        return texto.replace(
            " SE SOLICITA EL LEVANTAMIENTO",
            f' LA RESOLUCIÓN 1995 DE 1999 DISPONE: "{cita}". SE SOLICITA EL LEVANTAMIENTO',
        )

    primera = con(CL0101_GL4653, CITA)  # sin razón clínica, con cita y sin «ambulatorio»
    segunda = con(
        CON_PARRAFO_Y_LA_OBJECION, "EL PLAN DE BENEFICIOS ES DE OBLIGATORIO RECONOCIMIENTO"
    )
    _, llamadas = await _motor_con_la_ia(monkeypatch, [primera, segunda, CON_PARRAFO_Y_LA_OBJECION])
    assert len(llamadas) == 3
    tercero = llamadas[2].split(MARCA_REINTENTO)[-1]
    assert "Agrega ANTES del cierre un párrafo" in tercero
    assert "OBLIGATORIO RECONOCIMIENTO" in tercero  # lo nuevo de la segunda


@pytest.mark.asyncio
async def test_dos_respuestas_sin_escrito_abren_el_tercer_intento(monkeypatch):
    """Una respuesta sin escrito (cortada) se vuelve a pedir, aunque el pedido
    sea el mismo: la tercera trae el escrito y el análisis no se cae."""
    resultado, reintentos = await _motor(
        monkeypatch, ["ESE HUS NO ACEPTA LA GLOSA.", "ESE HUS NO ACEPTA LA GLOSA.", LIMPIO]
    )
    assert len(reintentos) == 2
    assert "ECOCARDIOGRAMA" in (resultado.dictamen or "").upper()


@pytest.mark.asyncio
async def test_una_respuesta_cortada_no_cuenta_con_el_parrafo_del_motor(monkeypatch):
    """Segunda revisión: el párrafo de tarifa del motor solo se pega si la
    respuesta trae su <argumento>. Si viene cortada, la tarifa sin cifras se le
    pide a la IA aunque el motor tenga la cuenta."""
    import app.services.dictamen_directo as dd
    import app.services.glosa_service as gs
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(sas, "get_indexer", lambda: _Indice())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    monkeypatch.setattr(
        gs,
        "_parrafo_de_tarifa_del_motor",
        lambda *a, **k: ("CONSTA EN EL ANEXO: $ 1.300.000. EL FACTURADO, $ 1.234.500.", None),
    )
    pedidos: list[str] = []

    async def fake(self, system, user, eps="", codigo="", **k):
        pedidos.append(user)
        # Sin </argumento>: la respuesta se cortó por largo.
        return (
            "<argumento>ESE HUS NO ACEPTA LA GLOSA TA0801 POR $ 1.234.500, DADO QUE EL VALOR "
            "FACTURADO COINCIDE CON LA TARIFA SOAT PLENA DE LA RESONANCIA. SE SOLICITA EL "
            "LEVANTAMIENTO DE LA GLOSA.",
            "stub",
        )

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake)
    data = GlosaInput(
        eps="FAMISANAR EPS",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=(
            "TA0801 - EL VALOR FACTURADO SUPERA LA TARIFA PACTADA - CUPS 883101 - RESONANCIA "
            "MAGNETICA DE CEREBRO - Valor objetado: $ 1.234.500"
        ),
        valor_aceptado="0",
        numero_factura="HUS9950302000",
    )
    try:
        await gs.GlosaService(groq_api_key=None).analizar(
            data, contratos_db={"FAMISANAR EPS": "CONTRATO 2026"}
        )
    except Exception:  # noqa: BLE001 — aquí solo importa qué se le pidió a la IA
        pass
    reintentos = [u for u in pedidos if MARCA_REINTENTO in u]
    assert any("no muestra ninguna cuenta" in u for u in reintentos)


def test_si_el_parrafo_falla_la_cuenta_queda(monkeypatch):
    """Segunda revisión: `_cuenta_tarifa` se lee más abajo; si el armado del
    párrafo falla, la cuenta tiene que seguir ahí."""
    import app.services.generador.tarifas as tarifas
    import app.services.glosa_service as gs

    centinela = object()
    monkeypatch.setattr(tarifas, "cuenta_de_tarifa", lambda *a, **k: centinela)

    def revienta(*a, **k):
        raise RuntimeError("sin contrato")

    monkeypatch.setattr(gs, "_parrafo_tarifario_determinista", revienta)
    parrafo, cuenta = gs._parrafo_de_tarifa_del_motor(
        "TA0801", None, "TA0801", eps="X", fecha_servicio=None, valor_objetado="1"
    )
    assert parrafo == "" and cuenta is centinela
