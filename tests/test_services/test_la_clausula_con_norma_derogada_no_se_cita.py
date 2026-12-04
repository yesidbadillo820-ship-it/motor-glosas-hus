"""La cláusula del contrato que nombra una norma que ya no regía no se le da a la IA
para citarla (tarea 52, 25-11-2026).

El caso: HUS0000577566 (FAMISANAR, glosa #9456). La IA copió entre comillas la
cláusula SEXTA del contrato S-13-1-03-1-04958, «La facturación, pago, glosas y
devoluciones se realizarán de conformidad con… la Resolución 3047 de 2008 adicionada
y modificada parcialmente por la Resolución 4331 de 2012, la Resolución 2275 de
2023…», en el TA0201 y en el CO0701 (el escrito de varios códigos del 17-11). La
atención empezó el 10-09-2026, cuando esas tres ya no regían, y el revisor de citas
dejó el escrito NO LISTO.

La cláusula sale de las cláusulas semilla (`data/clausulas_contrato_base.json`),
donde va con el tema «NN» (general). Por eso entraba en las glosas de todas las
familias, y dos veces (la lista de cláusulas y el contexto enriquecido), con la orden
de citarla al pie de la letra. Arreglar solo la semilla no alcanza: el PC actualiza
una cláusula solo si cambia su texto (`app/main.py`, siembra de cláusulas).

Las glosas son inventadas, sin pacientes. Las cláusulas son las de la semilla.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import json
from pathlib import Path

import pytest

from app.services.citation_verifier import normas_que_ya_no_regian, verificar_citas
from app.services.glosa_ia_prompts import (
    build_user_prompt,
    clausulas_que_se_pueden_citar,
    get_clausulas_para_glosa,
)

RAIZ = Path(__file__).resolve().parents[2]
SEMILLA = json.loads((RAIZ / "data" / "clausulas_contrato_base.json").read_text(encoding="utf-8"))[
    "clausulas"
]
# La primera atención de la HUS0000577566, según su RIPS (hospitalización).
PRIMER_DIA = dt.datetime(2026, 9, 10)
LAS_TRES = ["Resolución 3047 de 2008", "Resolución 4331 de 2012", "Resolución 2275 de 2023"]
SEXTA_LITERAL = "LA FACTURACIÓN, PAGO, GLOSAS Y DEVOLUCIONES SE REALIZARÁN"
CUARTA_LITERAL = "EL VALOR POR PAGAR AL PRESTADOR POR CONCEPTO DE LOS SERVICIOS"
SEXTA_SIN_TEXTO = "CLÁUSULA Sexta — Trámite de facturación, glosas, pago y devoluciones"
NO_SE_CITAN = "[CLÁUSULAS DEL CONTRATO QUE NO SE CITAN ENTRE COMILLAS]"


def _clausula(eps: str, numero: str) -> dict:
    c = next(c for c in SEMILLA if c["eps"] == eps and c["numero_clausula"] == numero)
    return {k: c.get(k) for k in ("numero_clausula", "tema", "titulo", "texto_literal", "pagina")}


def _de_famisanar() -> list[dict]:
    return [
        _clausula("FAMISANAR", c["numero_clausula"]) for c in SEMILLA if c["eps"] == "FAMISANAR"
    ]


def _nombres(normas) -> list[str]:
    return [n for *_, n in normas]


# ═══════════════════════════════════════════════════════════════════════
#  1 · Qué normas de un texto ya no regían el primer día de la atención
# ═══════════════════════════════════════════════════════════════════════


class TestLasNormasQueYaNoRegian:
    def test_la_sexta_el_10_09_2026(self):
        """La Ley 1438, el Decreto 441 y la Res. 2284 siguen vigentes: no cuentan."""
        sexta = _clausula("FAMISANAR", "Sexta")["texto_literal"]
        assert _nombres(normas_que_ya_no_regian(sexta, PRIMER_DIA)) == LAS_TRES

    @pytest.mark.parametrize(
        "dia,esperadas",
        [
            # Antes del 01-04-2026 regían las tres.
            (dt.date(2026, 3, 15), []),
            # La 3047 y la 4331 se derogaron el 01-04-2026; la 2275, el 14-05-2026.
            (dt.date(2026, 4, 20), LAS_TRES[:2]),
            # El día de la derogatoria ya no regía (la misma regla del revisor).
            (dt.date(2026, 5, 14), LAS_TRES),
            # Sin el primer día de la atención no se sabe.
            (None, []),
        ],
        ids=["antes", "entre_las_dos", "el_dia_de_la_derogatoria", "sin_fecha"],
    )
    def test_la_fecha_manda(self, dia, esperadas):
        sexta = _clausula("FAMISANAR", "Sexta")["texto_literal"]
        assert _nombres(normas_que_ya_no_regian(sexta, dia)) == esperadas

    def test_es_la_misma_regla_del_revisor(self):
        """El escrito que copia la SEXTA: el revisor de citas marca en ALTA, la que deja
        el escrito NO LISTO, justo las normas que el motor ya no le da a la IA."""
        sexta = _clausula("FAMISANAR", "Sexta")["texto_literal"]
        escrito = (
            "ESE HUS NO ACEPTA LA GLOSA TA0201 INTERPUESTA POR FAMISANAR EPS. LA CLÁUSULA "
            f"SEXTA DEL CONTRATO DISPONE: «{sexta.upper()}»"
        )
        r = verificar_citas(escrito, eps="FAMISANAR EPS", primer_dia_del_servicio=PRIMER_DIA)
        altas = {
            i["cita"].upper()
            for i in r["issues"]
            if i["tipo"] == "NORMA_DEROGADA" and i["severidad"] == "ALTA"
        }
        assert r["tiene_problemas_graves"]
        assert altas == {n.upper() for n in _nombres(normas_que_ya_no_regian(escrito, PRIMER_DIA))}
        assert altas == {n.upper() for n in LAS_TRES}


# ═══════════════════════════════════════════════════════════════════════
#  2 · Cuáles cláusulas se le dan a la IA para citar
# ═══════════════════════════════════════════════════════════════════════


class TestLasClausulasQueSePuedenCitar:
    def test_famisanar_el_10_09_2026(self):
        """La SEXTA (trámite) y la QUINTA (forma de pago) nombran la Res. 3047 de 2008;
        la CUARTA y el anexo tarifario, las de una glosa de tarifa, se citan."""
        citables, retenidas = clausulas_que_se_pueden_citar(_de_famisanar(), PRIMER_DIA)
        assert {c["numero_clausula"] for c in retenidas} == {"Sexta", "Quinta"}
        assert {c["numero_clausula"] for c in citables} == {"Anexo Tarifario 2026", "Cuarta"}
        sexta = next(c for c in retenidas if c["numero_clausula"] == "Sexta")
        assert sexta["normas_que_no_regian"] == LAS_TRES

    def test_el_tema_sale_sin_las_normas(self):
        """SALUD MIA: el título de la semilla nombra la Res. 3047/2008."""
        _, [r] = clausulas_que_se_pueden_citar(
            [_clausula("SALUD MIA", "Novena, Parágrafo Sexto")], PRIMER_DIA
        )
        assert r["titulo"] == "Soportes — más soportes no es causal de devolución"
        assert r["normas_que_no_regian"] == ["Resolución 3047 de 2008"]

    @pytest.mark.parametrize("dia", [None, dt.date(2026, 3, 15)], ids=["sin_fecha", "antes"])
    def test_sin_fecha_o_antes_de_las_derogatorias_todo_como_antes(self, dia):
        citables, retenidas = clausulas_que_se_pueden_citar(_de_famisanar(), dia)
        assert retenidas == []
        assert citables == _de_famisanar()


# ═══════════════════════════════════════════════════════════════════════
#  3 · El prompt, con la base del PC
# ═══════════════════════════════════════════════════════════════════════

GLOSA_TA = (
    "TA0201 - DIFERENCIA ENTRE EL VALOR FACTURADO Y EL VALOR PACTADO EN EL CONTRATO - CUPS "
    "890602 - CUIDADO (MANEJO) INTRAHOSPITALARIO POR MEDICINA ESPECIALIZADA - Valor objetado: "
    "$ 435.000"
)
GLOSA_TA_Y_CO = (
    GLOSA_TA + ". CO0801 - EL APOYO DIAGNOSTICO NO ESTA INCLUIDO EN LA RESPECTIVA COBERTURA - "
    "CUPS 903605 - IONOGRAMA [CLORO SODIO POTASIO Y BICARBONATO O CALCIO] - Valor objetado: "
    "$ 21.400"
)


@pytest.fixture
def base_del_pc(monkeypatch):
    """Una base en memoria con el contrato de FAMISANAR y sus cláusulas semilla, como
    las deja la siembra de `app/main.py` (con la clave del contrato, «FAMISANAR EPS»)."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    import app.database as database
    from app.database import Base
    from app.models.db import ClausulaContrato, ContratoRecord

    eng = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    Sesion = sessionmaker(bind=eng)
    s = Sesion()
    s.add(
        ContratoRecord(
            eps="FAMISANAR EPS", detalles="contrato cargado", numero_contrato="S-13-1-03-1-04958"
        )
    )
    for c in _de_famisanar():
        s.add(ClausulaContrato(eps="FAMISANAR EPS", **c))
    s.commit()
    s.close()
    monkeypatch.setattr(database, "SessionLocal", Sesion)
    return Sesion


def _prompt(codigo: str, glosa: str, primer_dia) -> str:
    return build_user_prompt(
        glosa,
        "",
        codigo,
        "FAMISANAR EPS",
        valor_objetado="$ 435.000",
        fecha_hecho=PRIMER_DIA.date(),
        clausulas_contrato=get_clausulas_para_glosa("FAMISANAR EPS", codigo),
        primer_dia_del_servicio=primer_dia,
    )


class TestElPrompt:
    def test_la_tarifa_no_recibe_la_sexta_para_citar(self, base_del_pc):
        """El TA0201 de la HUS0000577566: ni en la lista ni en el contexto enriquecido."""
        p = _prompt("TA0201", GLOSA_TA, PRIMER_DIA).upper()
        assert SEXTA_LITERAL not in p
        assert SEXTA_SIN_TEXTO.upper() in p
        assert NO_SE_CITAN in p
        # La que sirve para una glosa de tarifa sigue, para citarla.
        assert CUARTA_LITERAL in p

    def test_control_sin_el_primer_dia_la_sexta_sigue(self, base_del_pc):
        """Control: así le llegaba a la IA. Sin el RIPS no se sabe, y todo sigue igual."""
        p = _prompt("TA0201", GLOSA_TA, None).upper()
        assert SEXTA_LITERAL in p
        assert NO_SE_CITAN not in p


# ═══════════════════════════════════════════════════════════════════════
#  4 · El motor completo: la causal principal y la adicional
# ═══════════════════════════════════════════════════════════════════════


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


def _prompts_del_analisis(monkeypatch, rips) -> list[tuple[str, str]]:
    """(código, user prompt) de cada llamada a la IA: la principal y las secciones."""
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.multi_codigo as mc
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput
    from app.services.quality_gate.orchestrator import QualityGateResult

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("MULTI_CODIGO_DICTAMENES", "1")
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: rips)
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    monkeypatch.setattr(mc, "registrar_estadistica_qg", lambda r: None)
    escrito = (
        "ESE HUS NO ACEPTA LA GLOSA. LA ENTIDAD NO PRECISA EL HECHO CONCRETO QUE SUSTENTA SU "
        "OBJECIÓN. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO DEL VALOR OBJETADO."
    )
    prompts: list[tuple[str, str]] = []

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        prompts.append((codigo, user))
        return (f"<accion>DEFENDER_TOTAL</accion><argumento>{escrito}</argumento>", "stub")

    async def fake_qg(**kwargs):
        prompts.append(("seccion", kwargs["user_prompt"]))
        return QualityGateResult(estado="APROBADO", dictamen_final=escrito, score_final=90)

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    data = GlosaInput(
        eps="FAMISANAR EPS",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=GLOSA_TA_Y_CO,
        valor_aceptado="0",
        numero_factura="HUS0000999931",
        fecha_radicacion="2026-10-20",
    )
    asyncio.run(gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={}))
    return prompts


def _rips(primera_fecha):
    from app.services.rips_fechas_atencion import FechasAtencion

    return FechasAtencion(
        factura="HUS0000999931",
        fecha_ingreso=PRIMER_DIA,
        tipo_atencion="HOSPITALIZACION",
        archivo="RIPS.json",
        primera_fecha=primera_fecha,
    )


class TestElMotorCompleto:
    def test_ni_la_principal_ni_la_adicional_reciben_la_sexta(self, base_del_pc, monkeypatch):
        prompts = _prompts_del_analisis(monkeypatch, _rips(PRIMER_DIA))
        assert len(prompts) >= 2, prompts and [c for c, _ in prompts]
        for codigo, user in prompts:
            assert SEXTA_LITERAL not in user.upper(), codigo
        # La sección del CO0801 (la del escrito de varios códigos del 17-11).
        seccion = next(u for c, u in prompts if c == "seccion")
        assert "CO0801" in seccion
        assert SEXTA_SIN_TEXTO.upper() in seccion.upper()

    def test_control_sin_la_primera_fecha_del_rips(self, base_del_pc, monkeypatch):
        """Control: con el RIPS sin su primera fecha, la SEXTA llega como antes."""
        prompts = _prompts_del_analisis(monkeypatch, _rips(None))
        assert any(SEXTA_LITERAL in u.upper() for _, u in prompts)
