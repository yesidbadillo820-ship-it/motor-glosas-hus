"""Las cuatro mejoras que aprobó Yesid el 30-09-2026 («¿lo implemento?»: sí a las cuatro).

1. «SE ANEXAN» con el expediente vacío: el aviso «sin soportes a la vista»
   dice «no cierres con SE ANEXAN» y el bloque de soportes del mismo prompt
   ordenaba lo contrario (comprobado en el prompt real del caso 5).
2. El cobro doble: la entidad precisa el mismo servicio dos veces, el mismo
   día o con un solo informe, y el escrito salió «sin duplicidad» y
   «defender 100 %» (FA0801 del caso 5). Ahora la regla del módulo FA no
   manda negarlo, el motor recomienda REVISAR y dice qué mirar, y si el
   escrito lo niega sin un soporte leído, queda NO LISTO.
3. El código con espacios («TA 08 01»): no se reconocía (lo encontró el
   ensayo de la batería de prueba, caso B26).
4. El revisor de citas sugería «(ej: T-760/2008)» también en los regímenes
   donde el motor la prohíbe.

Las glosas son inventadas, sin pacientes reales.
"""

from __future__ import annotations

import pytest

GLOSA_COBRO_DOBLE = (
    "FA0801 - SE FACTURAN 2 RADIOGRAFIAS DE TORAX CUPS 871121 EL MISMO DIA Y A LA MISMA HORA, "
    "SOLO HAY UN REPORTE DE LECTURA - Valor objetado: $ 86.750"
)
NIEGA = (
    "ESE HUS NO ACEPTA LA GLOSA FA0801 POR CONCEPTO DE FACTURACIÓN, DADO QUE LA FACTURACIÓN SE "
    "REALIZÓ CONFORME A LO PACTADO, SIN DUPLICIDAD NI INCONSISTENCIAS, Y CADA ESTUDIO "
    "CORRESPONDE A UN ACTO CLÍNICO DEBIDAMENTE PRESCRITO POR EL MÉDICO TRATANTE. SE SOLICITA EL "
    "LEVANTAMIENTO DE LA GLOSA Y EL PAGO ÍNTEGRO DE LO FACTURADO."
)
NO_NIEGA = (
    "ESE HUS NO ACEPTA LA GLOSA FA0801 DE PLANO. EL HOSPITAL VERIFICARÁ EL REGISTRO DE CADA "
    "ESTUDIO Y, SI SE CONFIRMA EL DOBLE COBRO, RECONOCE ESE VALOR; DE LO CONTRARIO, APORTARÁ EL "
    "REGISTRO DE CADA UNO. SE SOLICITA A LA ENTIDAD PRECISAR EL SOPORTE QUE ECHA DE MENOS Y EL "
    "LEVANTAMIENTO DE LA GLOSA EN LO QUE NO CORRESPONDA."
)


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


async def _motor(monkeypatch, glosa: str, escrito: str, eps: str = "COMPENSAR"):
    """El motor completo; la IA, falsa (devuelve `escrito`)."""
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.multi_codigo as mc
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    prompts: list[str] = []

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        prompts.append(user)
        return (
            f"<paciente>N/A</paciente><accion>DEFENDER_TOTAL</accion><argumento>{escrito}</argumento>",
            "stub",
        )

    async def fake_qg(**kwargs):
        return None

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    data = GlosaInput(
        eps=eps,
        etapa="RESPUESTA A GLOSA",
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS0000999918",
    )
    resultado = await gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={})
    return resultado, prompts


# ── 1. «SE ANEXAN» con el expediente vacío ───────────────────────────────
# Con soportes en el servidor, su inventario siempre entra en el texto de los
# soportes (`analizar._inventario_de_soportes`): así llega «con soportes».
_INVENTARIO = (
    "═══ SOPORTES QUE DE VERDAD OBRAN EN EL EXPEDIENTE ═══\n"
    "Verificado en el servidor de radicación para la factura HUS0000999918. "
    "Son estos 1, ni uno más:\n  1. Historia clínica (HC_HUS0000999918.pdf)\n"
    "═══ FIN DEL INVENTARIO ═══\n"
)


def _prompt(sin_soportes: bool, contexto_pdf: str = "") -> str:
    from app.services.glosa_ia_prompts import build_user_prompt

    return build_user_prompt(
        texto_glosa=(
            "CO0801 - Servicio no incluido en el plan de beneficios - CUPS 871121 - "
            "RADIOGRAFIA DE TORAX - Valor objetado: $ 86.750"
        ),
        contexto_pdf=contexto_pdf,
        codigo="CO0801",
        eps="FAMISANAR EPS",
        valor_objetado="$ 86.750",
        sin_soportes=sin_soportes,
    )


def test_sin_soportes_no_se_ordena_cerrar_con_se_anexan():
    prompt = _prompt(sin_soportes=True)
    assert "SOPORTES QUE DEBES ANEXAR" not in prompt
    assert "SE ANEXAN: ..." not in prompt


def test_con_soportes_la_lista_sigue_como_antes():
    prompt = _prompt(sin_soportes=False, contexto_pdf=_INVENTARIO)
    assert "SOPORTES QUE DEBES ANEXAR" in prompt
    assert "SE ANEXAN: ..." in prompt


def test_sin_ningun_soporte_leido_tampoco():
    """09-10-2026 (batería 1775d4c6): sin el aviso —el servidor todavía no
    contestó— pero sin un solo soporte leído, el «SE ANEXAN: …» deja el escrito
    NO LISTO al final (decisión de Yesid del 09-10). El prompt no lo pide."""
    prompt = _prompt(sin_soportes=False, contexto_pdf="")
    assert "SOPORTES QUE DEBES ANEXAR" not in prompt
    assert "SE ANEXAN: ..." not in prompt


# ── 2. El cobro doble ─────────────────────────────────────────────────────
@pytest.mark.parametrize(
    "glosa, concreto",
    [
        (GLOSA_COBRO_DOBLE, True),
        ("TA0801 - CONSULTA COBRADA DOS VECES EN LA MISMA FACTURA", True),
        # Sin datos, la carga de probarlo es de la entidad: se defiende como antes.
        ("FA0801 - DUPLICIDAD EN LA FACTURACION", False),
        # Una diferencia de cantidades no es un cobro doble.
        ("FA0201 - SE FACTURAN 10 AMPOLLAS DE DIPIRONA, LA HOJA REGISTRA 6", False),
    ],
)
def test_se_reconoce_el_cobro_doble_concreto(glosa, concreto):
    from app.services.glosa_service import _cobro_doble_concreto

    assert _cobro_doble_concreto(glosa) is concreto


def test_la_regla_del_modulo_fa_ya_no_manda_negarlo():
    from app.services.glosa_ia_prompts import get_system_prompt

    sistema = get_system_prompt(prefijo="FA", eps="COMPENSAR")
    assert "SI LA ENTIDAD SÍ LO PRECISA" in sistema
    assert "NO niegues la duplicidad" in sistema


@pytest.mark.asyncio
async def test_el_motor_deja_la_decision_al_auditor(monkeypatch):
    resultado, _ = await _motor(monkeypatch, GLOSA_COBRO_DOBLE, NO_NIEGA)
    assert resultado.accion_ia == "REVISAR"
    assert "COBRO DOBLE SEÑALADO" in resultado.dictamen
    assert not any("cobro doble" in m.lower() for m in (resultado.motivos_bloqueo or []))


@pytest.mark.asyncio
async def test_si_el_escrito_lo_niega_sin_prueba_queda_no_listo(monkeypatch):
    resultado, _ = await _motor(monkeypatch, GLOSA_COBRO_DOBLE, NIEGA)
    assert resultado.accion_ia == "REVISAR"
    assert resultado.bloqueado_para_radicar
    assert any("cobro doble" in m.lower() for m in (resultado.motivos_bloqueo or []))


@pytest.mark.asyncio
async def test_una_glosa_sin_cobro_doble_queda_como_antes(monkeypatch):
    resultado, _ = await _motor(
        monkeypatch,
        "FA0801 - DUPLICIDAD EN LA FACTURACION - CUPS 871121 - Valor objetado: $ 86.750",
        NIEGA,
    )
    assert resultado.accion_ia != "REVISAR"
    assert "COBRO DOBLE SEÑALADO" not in resultado.dictamen


# ── 3. El código con espacios ─────────────────────────────────────────────
@pytest.mark.parametrize(
    "texto, esperado",
    [
        ("TA 08 01 - TARIFA SUPERIOR", "TA0801 - TARIFA SUPERIOR"),
        ("TA 0801: TARIFA", "TA0801: TARIFA"),
        ("FA 08 01 – DUPLICIDAD", "FA0801 – DUPLICIDAD"),
        # Palabras, no códigos: sin guion ni dos puntos detrás no se tocan.
        ("SE 20 30 DIAS", "SE 20 30 DIAS"),
        ("RANGO DE 10 20 MG", "RANGO DE 10 20 MG"),
    ],
)
def test_el_codigo_con_espacios_se_junta(texto, esperado):
    from app.services.reglas_casos_fno import limpiar_ruido_glosa

    assert limpiar_ruido_glosa(texto) == esperado


@pytest.mark.asyncio
async def test_el_motor_lee_el_codigo_con_espacios(monkeypatch):
    """El caso B26 de la batería: el escrito salía sin código."""
    resultado, _ = await _motor(
        monkeypatch,
        "TA 08 01 - TARIFA SUPERIOR A LA PACTADA EN EL CONTRATO - CUPS 890302 - CONSULTA DE "
        "CONTROL POR ESPECIALISTA - Valor objetado: $ 45.600",
        NO_NIEGA.replace("FA0801", "TA0801"),
        eps="FAMISANAR EPS",
    )
    assert resultado.codigo_glosa == "TA0801"


# ── 4. La sugerencia de la T-760 ──────────────────────────────────────────
def test_el_revisor_ya_no_sugiere_la_t760():
    from app.services.citation_verifier import verificar_citas

    reporte = verificar_citas(
        "LA CORTE LO DIJO EN LA SENTENCIA T-999 DE 2031, QUE AMPARA AL PACIENTE.",
        eps="DISPENSARIO MEDICO",
    )
    sugerencias = " ".join(str(i.get("sugerencia") or "") for i in reporte["issues"])
    assert reporte["issues"], "la sentencia inventada sí se marca"
    assert "T-760" not in sugerencias
