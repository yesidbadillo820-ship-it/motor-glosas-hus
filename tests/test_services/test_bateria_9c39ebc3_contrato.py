"""Batería 9c39ebc3 (13-10-2026), grupo «contrato»: lo que quedó del contrato fuera del BLOQUE 1.

El grupo «bloque 1» arregló lo que el BLOQUE 1 del prompt le dice a la IA sobre el
contrato y la tarifa, y dejó anotadas cuatro cosas que seguían diciendo lo
contrario. Las glosas de estas pruebas son las de la batería (casos inventados,
sin pacientes reales) y la base del hospital se simula con el contrato cargado,
como queda en el PC al subir el PDF del contrato.

1. El contexto contractual enriquecido (`ContextoContractual.a_bloque_prompt`)
   ponía «[CONTRATO VIGENTE — DATOS AUDITABLES]» y «USO OBLIGATORIO: cita el
   número de contrato…» siempre que la base tuviera el registro del contrato, sin
   mirar la fecha ni la causal. Salió en N13 (soportes de NUEVA EPS, contrato
   vencido el 31-03-2026), N16, N17, N12 (autorización) y N25 (Dispensario desde
   el 31-07-2026, que por DS-09 no menciona el contrato). Y las cláusulas del
   contrato vencido iban con «CITA UNA O DOS» y «USO OBLIGATORIO». Ahora siguen
   las mismas condiciones del BLOQUE 1.

1.bis (control del 44f12f37). Con esas condiciones, la AU0602 del Dispensario
   («POLICLIOXANONA INCLUIDA DENTRO DE LOS MATERIALES DEL PROCEDIMIENTO LA
   SUTURA») se quedaba sin su contrato vigente: decir que algo ya está incluido en
   el procedimiento o en el paquete es hablar de lo que cubre la tarifa.

2. La sección de la causal adicional (multicódigo) se armaba sin la fecha del
   servicio: tomaba la de hoy y, con NUEVA EPS, decía «FALTA LA FECHA» mientras la
   sección principal nombraba el contrato vencido.

3. `malla_contractual.premisa_contractual`, fuera del plazo, escogía entre los
   contratos de todos los pagadores que encajan: a la Policía de oncología le
   nombraba el contrato general.

4. La pantalla y el lote (`plantillas_gold.obtener_few_shot`) no tenían el freno
   del contrato: a FAMISANAR le servían la TA-G01 («EN AUSENCIA DE CONTRATO»).

30-11-2026, la malla del 18-11-2026: prorrogó el contrato de NUEVA EPS hasta el
31-03-2027, así que ya no sirve de ejemplo del contrato terminado. Ese papel lo hace
SUMIMEDICAL (FPS23-050, terminó el 31-07-2026). Y la Policía de oncología tiene un
contrato nuevo (068-5-200171-26, del 09-09 al 15-11-2026): sin la fecha, la premisa
nombra ese, que sigue sin ser el general.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import json
import re
from pathlib import Path

import pytest

from app.services.glosa_ia_prompts import (
    NO_AFIRMAR_SIN_FECHA,
    _la_glosa_toca_contrato_o_tarifa,
    build_user_prompt,
)

RAIZ = Path(__file__).resolve().parents[2]
DIA_DE_LA_BATERIA = dt.date(2026, 9, 15)  # la fecha de radicación de los casos
CUANDO_REGIA_EL_440 = dt.date(2026, 4, 2)  # el RIPS de la AU0602 (GL-4646)

N12 = (
    "AU2302 - Procedimiento no quirúrgico no corresponde al autorizado - PACIENTE "
    "INGRESA POR URGENCIAS CON TRIAGE II, SE REALIZA ELECTROCARDIOGRAMA SIN "
    "AUTORIZACION - CUPS 895100 - ELECTROCARDIOGRAMA DE RITMO O DE SUPERFICIE - "
    "Valor objetado: $ 38.200"
)
N13 = (
    "SO0101 - Ausencia o inconsistencia en la epicrisis que soporta la estancia u "
    "observación de urgencias - SE GLOSA POR NO CUMPLIR EL ANEXO TECNICO 5 DE LA "
    "RESOLUCION 3047 DE 2008: NO SE APORTA HOJA DE ATENCION DE URGENCIAS - CUPS 129A02 - "
    "INTERNACION GENERAL - Valor objetado: $ 286.000"
)
N16 = (
    "TA0201 - DIFERENCIA ENTRE EL VALOR FACTURADO Y EL VALOR PACTADO - SE FACTURAN "
    "$ 57.300, SE RECONOCEN $ 45.000 Y SE OBJETAN $ 12.300 - CUPS 890202 - CONSULTA DE "
    "PRIMERA VEZ POR ESPECIALISTA - Valor objetado: $ 12.300"
)
N22 = (
    "TA0801 - SE RECONOCE TARIFA SOAT MENOS 5% SEGUN CONTRATO - CUPS 871121 - "
    "RADIOGRAFIA DE TORAX (P.A. O A.P. Y LATERAL) - Valor objetado: $ 5.500"
)
N25 = (
    "TA0801 - SE LIQUIDA A TARIFA SOAT SMLV SEGUN CONTRATO, SE FACTURA A OTRA TARIFA - "
    "CUPS 871121 - RADIOGRAFIA DE TORAX (P.A. O A.P. Y LATERAL) - Valor objetado: $ 7.200"
)
AU0602 = (
    "AU0602 - Los dispositivos médicos que vienen relacionados o justificados en los soportes "
    "de la factura de venta en salud no corresponden a los autorizados, sin la debida "
    "justificación - CUPS FMQ0429 - POLICLIOXANONA 3.0 CON AGUJA CURVA CORTANTE PS-1 REF "
    "PDP683G - Valor objetado: $ 85.000 - POLICLIOXANONA INCLUIDA DENTRO DE LOS MATERIALES "
    "DEL PROCEDIMIENTO LA SUTURA"
)

# Lo que el contexto enriquecido decía siempre que la base tuviera el contrato.
CONTRATO_VIGENTE = "[CONTRATO VIGENTE — DATOS AUDITABLES]"
USO_DEL_NUMERO = "USO OBLIGATORIO: cita el número de contrato"
CLAUSULAS_LEGADAS = "CLÁUSULAS LITERALES DEL CONTRATO CON"
CLAUSULAS_ENRIQUECIDAS = "[CLÁUSULAS DEL CONTRATO PARA CITAR LITERALMENTE]"

# El contrato como queda en la base del PC al subir su PDF (números de la malla).
_CONTRATOS_DEL_PC = {
    "NUEVA EPS": "02-01-06-00077-2017",
    "SUMIMEDICAL": "FPS23-050",
    "DISPENSARIO MEDICO": "440-DIGSA/DMBUG-2025",
    "FAMISANAR EPS": "S-13-1-03-1-04958",
    "FOMAG": "12076-359-2025",
}
_CLAUSULA = {
    "numero_clausula": "Segunda",
    "titulo": "Tarifa pactada",
    "texto_literal": "Las tarifas aplicables al presente contrato corresponderán a SOAT menos "
    "veinte por ciento.",
    "pagina": 2,
}


@pytest.fixture
def base_del_pc(monkeypatch):
    """Una base en memoria con el registro de cada contrato y una cláusula de tarifa."""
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
    for eps, numero in _CONTRATOS_DEL_PC.items():
        s.add(ContratoRecord(eps=eps, detalles="contrato cargado", numero_contrato=numero))
        for tema in ("TA", "SO", "AU"):
            s.add(
                ClausulaContrato(
                    eps=eps,
                    numero_clausula=f"{_CLAUSULA['numero_clausula']} {tema}",
                    tema=tema,
                    titulo=_CLAUSULA["titulo"],
                    texto_literal=_CLAUSULA["texto_literal"],
                    pagina=2,
                )
            )
    s.commit()
    s.close()
    monkeypatch.setattr(database, "SessionLocal", Sesion)
    return Sesion


def _prompt(glosa: str, codigo: str, eps: str, fecha=DIA_DE_LA_BATERIA) -> str:
    valor = glosa.rsplit("Valor objetado:", 1)[1].split(" - ")[0].strip()
    return build_user_prompt(
        glosa,
        "",
        codigo,
        eps,
        valor_objetado=valor,
        fecha_hecho=fecha,
        clausulas_contrato=[dict(_CLAUSULA)],
    )


def _bloque_1(prompt: str) -> str:
    i = prompt.index("BLOQUE 1")
    return prompt[i : prompt.index("REGLA CRÍTICA DE DATOS", i)]


# ═══════════════════════════════════════════════════════════════════════
#  1 · El contexto contractual sigue las condiciones del BLOQUE 1
# ═══════════════════════════════════════════════════════════════════════


class TestElContextoContractualSigueAlBloque1:
    def test_n13_soportes_de_nueva_eps_sin_contrato_vigente(self, base_del_pc):
        """N13: SO0101, NUEVA EPS con el contrato vencido. El BLOQUE 1 dice «NO
        APLICA A ESTA CAUSAL»; el contexto enriquecido decía «CONTRATO VIGENTE» y
        le ordenaba citar el número."""
        p = _prompt(N13, "SO0101", "NUEVA EPS")
        assert "NO APLICA A ESTA CAUSAL" in _bloque_1(p)
        assert CONTRATO_VIGENTE not in p
        assert USO_DEL_NUMERO not in p
        assert "02-01-06-00077-2017" not in p

    def test_n16_tarifa_con_el_contrato_vencido(self, base_del_pc):
        """N16: el BLOQUE 1 dice que el contrato terminó; el enriquecido decía
        «CONTRATO VIGENTE», y la cláusula del contrato vencido iba con «CITA UNA O
        DOS». (Era NUEVA EPS, que terminaba el 31/03/2026; desde la malla del 18-11
        es SUMIMEDICAL, que terminó el 31/07/2026.)"""
        p = _prompt(N16, "TA0201", "SUMIMEDICAL")
        assert "su plazo terminó el 31/07/2026" in _bloque_1(p)
        assert CONTRATO_VIGENTE not in p
        assert USO_DEL_NUMERO not in p
        assert CLAUSULAS_LEGADAS not in p
        assert CLAUSULAS_ENRIQUECIDAS not in p
        assert "SOAT menos veinte por ciento" not in p

    def test_n25_el_dispensario_desde_el_31_07_no_nombra_el_contrato(self, base_del_pc):
        """DS-09: desde el 31-07-2026 el escrito no menciona el contrato del
        Dispensario. Ni el número ni sus cláusulas."""
        p = _prompt(N25, "TA0801", "DISPENSARIO MEDICO")
        assert "NO NOMBRES EL CONTRATO" in _bloque_1(p)
        assert "440" not in p
        assert CONTRATO_VIGENTE not in p
        assert CLAUSULAS_LEGADAS not in p
        assert CLAUSULAS_ENRIQUECIDAS not in p

    def test_sin_fecha_y_con_el_contrato_de_hoy_vencido(self, base_del_pc):
        """Decisión del 09-10: sin la fecha del servicio la IA no recibe contrato
        ni tarifa para afirmarlos. Tampoco por el contexto enriquecido."""
        p = _prompt(N16, "TA0201", "SUMIMEDICAL", fecha=None)
        # 19-11-2026: el aviso de la fecha, sin la marca (la IA la copiaba).
        assert "⚠ FALTA LA FECHA DEL SERVICIO" in _bloque_1(p)
        assert NO_AFIRMAR_SIN_FECHA not in p
        assert CONTRATO_VIGENTE not in p
        assert "FPS23-050" not in p
        assert CLAUSULAS_LEGADAS not in p

    def test_n12_autorizacion_con_contrato_vigente_sin_el_numero(self, base_del_pc):
        """N12: FOMAG, contrato vigente, causal de autorización. El número no va;
        la cláusula sí, como lo deja el BLOQUE 1 («si usas una cláusula…»)."""
        p = _prompt(N12, "AU2302", "FOMAG", fecha=None)
        assert "NO APLICA A ESTA CAUSAL" in _bloque_1(p)
        assert CONTRATO_VIGENTE not in p
        assert "12076-359-2025" not in p
        assert CLAUSULAS_LEGADAS in p

    def test_control_n22_contrato_vigente_en_una_tarifa(self, base_del_pc):
        """Control: FAMISANAR, TA0801, contrato vigente el día del servicio. Todo
        sigue: el contrato, su «USO OBLIGATORIO» y las cláusulas."""
        p = _prompt(N22, "TA0801", "FAMISANAR EPS")
        assert CONTRATO_VIGENTE in p
        assert USO_DEL_NUMERO in p
        assert "S-13-1-03-1-04958" in p
        assert CLAUSULAS_LEGADAS in p
        assert CLAUSULAS_ENRIQUECIDAS in p

    def test_control_el_dispensario_cuando_regia_el_440(self, base_del_pc):
        """Control: con el servicio dentro del plazo (DS-09, hasta el 30-07-2026)."""
        p = _prompt(N25, "TA0801", "DISPENSARIO MEDICO", fecha=CUANDO_REGIA_EL_440)
        assert "440-DIGSA/DMBUG-2025" in _bloque_1(p)
        assert CONTRATO_VIGENTE in p
        assert USO_DEL_NUMERO in p


class TestElBloqueSinElContrato:
    def _ctx(self, **k):
        from app.services.contexto_contractual_enriquecido import ContextoContractual

        return ContextoContractual(
            contrato_metadata={"numero_contrato": "X-123", "__hint_motivo": "IPS SIN CONTRATO"},
            **k,
        )

    def test_si_solo_tenia_el_contrato_no_sale(self):
        assert self._ctx().a_bloque_prompt(sin_el_contrato=True) == ""

    def test_sin_el_contrato_tampoco_la_doctrina_ni_las_tarifas_pactadas(self):
        """La doctrina de agotamiento dice «AÚN SIN CONTRATO VIGENTE… SOAT PLENO»
        y que los actos del pagador reconocen la vigencia del vínculo."""
        ctx = self._ctx(
            tarifas_pactadas=[{"codigo_cups": "871121", "valor_pactado": 50000}],
            cups_detectados=["871121"],
        )
        b = ctx.a_bloque_prompt(sin_el_contrato=True)
        assert "DOCTRINA CONTRACTUAL" not in b
        assert "TARIFAS PACTADAS EN EL CONTRATO" not in b
        assert "871121" in b  # el CUPS queda, a secas

    def test_control_con_el_contrato_como_antes(self):
        b = self._ctx().a_bloque_prompt()
        assert CONTRATO_VIGENTE in b and "X-123" in b and "DOCTRINA CONTRACTUAL" in b

    def test_sin_las_clausulas(self):
        ctx = self._ctx(clausulas=[dict(_CLAUSULA, tema="TA")], regimen_especial="Régimen X")
        b = ctx.a_bloque_prompt(sin_el_contrato=True, sin_las_clausulas=True)
        assert CLAUSULAS_ENRIQUECIDAS not in b
        assert "Régimen X" in b  # lo que no es del contrato sigue


# ═══════════════════════════════════════════════════════════════════════
#  1.bis · Lo incluido en otro cobro sí toca la tarifa (control del 44f12f37)
# ═══════════════════════════════════════════════════════════════════════


def _codigos(glosa: str) -> list[str]:
    return list(
        dict.fromkeys(
            re.sub(r"\s+", "", m.group(0))
            for m in re.finditer(r"\b(TA|SO|AU|CO|CL|PE|FA|SE|IN|ME|EX)\s*\d{2,4}\b", glosa.upper())
        )
    )


def _toca(glosa: str, codigo: str, concepto: str = "") -> bool:
    return _la_glosa_toca_contrato_o_tarifa(codigo[:2], _codigos(glosa), concepto, glosa)


class TestLoIncluidoEnOtroCobro:
    @pytest.mark.parametrize(
        "frase",
        [
            "POLICLIOXANONA INCLUIDA DENTRO DE LOS MATERIALES DEL PROCEDIMIENTO LA SUTURA",
            "EL MEDICAMENTO ESTA INCLUIDO EN EL PAQUETE QUIRURGICO",
            "LA CONSULTA HACE PARTE DEL PROCEDIMIENTO",
            "SERVICIO INCLUIDO EN LA ESTANCIA",
            "INSUMO INCLUIDO EN LOS DERECHOS DE SALA",
            "SE CANCELA POR PAQUETE",
        ],
    )
    def test_cuenta_como_tarifa(self, frase):
        assert _toca(f"AU0602 - {frase} - Valor objetado: $ 85.000", "AU0602")

    @pytest.mark.parametrize(
        "frase",
        [
            "SE GLOSA POR SER UN SERVICIO NO INCLUIDO EN EL PLAN DE BENEFICIOS EN SALUD",
            "EL ESTUDIO NO ESTA INCLUIDO EN EL PLAN DE SERVICIOS DE SANIDAD",
            "NO ESTÁN INCLUIDOS EN LA RESPECTIVA COBERTURA",
            "EL PROCEDIMIENTO NO ESTA INCLUIDO EN LA AUTORIZACION DEL PROCEDIMIENTO",
            "LA EPICRISIS NO ESTA INCLUIDA EN LOS SOPORTES DEL PROCEDIMIENTO",
            "NUMERO DE AUTORIZACION NO ESTA INCLUIDO EN EL RIPS",
        ],
    )
    def test_control_cobertura_soportes_y_autorizacion_no(self, frase):
        assert not _toca(f"SO0101 - {frase} - Valor objetado: $ 85.000", "SO0101")

    def test_la_au0602_del_dispensario_recibe_su_contrato_vigente(self, base_del_pc):
        p = _prompt(AU0602, "AU0602", "DISPENSARIO MEDICO", fecha=CUANDO_REGIA_EL_440)
        assert "440-DIGSA/DMBUG-2025" in _bloque_1(p)
        assert "NO APLICA A ESTA CAUSAL" not in p
        assert CONTRATO_VIGENTE in p

    def test_en_la_bateria_solo_las_de_tarifa(self):
        """Medido sobre los 26 casos de la batería: la regla no vuelve a meter el
        contrato en N13 ni en las de soportes, autorización o cobertura."""
        from app.services.catalogo_glosas import obtener_concepto

        casos = json.loads((RAIZ / "tools" / "bateria_ia_casos_2.json").read_text())["casos"]
        tocan = {
            c["id"]
            for c in casos
            if _toca(c["glosa"], c["codigos"][0], obtener_concepto(c["codigos"][0]) or "")
        }
        assert tocan == {"N05", "N06", "N07", "N16", "N17", "N20", "N22", "N25", "N26"}


# ═══════════════════════════════════════════════════════════════════════
#  2 · La sección de la causal adicional, con la fecha del servicio
# ═══════════════════════════════════════════════════════════════════════

GLOSA_DOS_CAUSALES = (
    "SO0101 - NO SE EVIDENCIA EPICRISIS DE LA ESTANCIA - CUPS 129A02 - INTERNACION GENERAL - "
    "Valor objetado: $ 200.000. TA0201 - DIFERENCIA ENTRE EL VALOR FACTURADO Y EL VALOR "
    "PACTADO - CUPS 890202 - CONSULTA DE PRIMERA VEZ POR ESPECIALISTA - Valor objetado: $ 12.300"
)


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


def _secciones(monkeypatch, fecha_radicacion: str | None) -> list[tuple[str, str]]:
    """El motor completo con la IA falsa; devuelve el (system, user) de cada sección."""
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.multi_codigo as mc
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput
    from app.services.quality_gate.orchestrator import QualityGateResult

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setenv("MULTI_CODIGO_DICTAMENES", "1")
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    monkeypatch.setattr(mc, "registrar_estadistica_qg", lambda r: None)
    escrito = (
        "ESE HUS NO ACEPTA LA GLOSA POR CUANTO LA ATENCIÓN FUE PRESTADA AL USUARIO EN LA "
        "INSTITUCIÓN Y FACTURADA CONFORME A LA NORMA VIGENTE. LA ENTIDAD NO PRECISA EL HECHO "
        "CONCRETO QUE SUSTENTA SU OBJECIÓN NI EL DOCUMENTO QUE ECHA DE MENOS, Y EL HOSPITAL "
        "OFRECE EL REGISTRO DE LA ATENCIÓN PARA SU VERIFICACIÓN CONJUNTA EN LA MESA DE "
        "CONCILIACIÓN. POR LO EXPUESTO Y CON BASE EN LA RESOLUCIÓN 2284 DE 2023, SE SOLICITA EL "
        "LEVANTAMIENTO DE LA GLOSA."
    )

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        return (f"<accion>DEFENDER_TOTAL</accion><argumento>{escrito}</argumento>", "stub")

    secciones: list[tuple[str, str]] = []

    async def fake_qg(**kwargs):
        secciones.append((kwargs["system_prompt"], kwargs["user_prompt"]))
        return QualityGateResult(estado="APROBADO", dictamen_final=escrito, score_final=90)

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    data = GlosaInput(
        eps="SUMIMEDICAL",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=GLOSA_DOS_CAUSALES,
        valor_aceptado="0",
        numero_factura="HUS0000999931",
        fecha_radicacion=fecha_radicacion,
    )
    asyncio.run(gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={}))
    return secciones


class TestLaSeccionAdicionalConLaFecha:
    def test_la_seccion_ta_recibe_la_fecha_del_principal(self, monkeypatch):
        """Servicio del 15-09-2026, con el contrato terminado (SUMIMEDICAL desde la
        malla del 18-11; antes NUEVA EPS). Sin la fecha, la sección TA0201 se armaba
        con la de hoy y decía «FALTA LA FECHA DEL SERVICIO»."""
        secciones = _secciones(monkeypatch, DIA_DE_LA_BATERIA.isoformat())
        assert secciones, "la causal adicional no generó su sección"
        _system, user = secciones[0]
        assert "TA0201" in user
        assert NO_AFIRMAR_SIN_FECHA not in _bloque_1(user)
        assert "FALTA LA FECHA DEL SERVICIO" not in user
        assert "su plazo terminó el 31/07/2026" in _bloque_1(user)

    def test_control_sin_fecha_sigue_sin_afirmar(self, monkeypatch):
        secciones = _secciones(monkeypatch, None)
        assert secciones
        _system, user = secciones[0]
        # 19-11-2026: el aviso de la fecha, sin la marca (la IA la copiaba).
        assert "⚠ FALTA LA FECHA DEL SERVICIO" in _bloque_1(user)
        assert NO_AFIRMAR_SIN_FECHA not in user


# ═══════════════════════════════════════════════════════════════════════
#  3 · La premisa del contrato habla del contrato del pagador más específico
# ═══════════════════════════════════════════════════════════════════════

ONCOLOGIA = "068-5-200006-26"  # 04-03-2026 al 31-07-2026
GENERAL = "068-5-200004-26"  # 21-02-2026 al 15-08-2026
# La malla del 18-11-2026: el de oncología que siguió y el general nuevo.
ONCOLOGIA_NUEVO = "068-5-200171-26"  # 09-09-2026 al 15-11-2026
GENERAL_NUEVO = "068-5-200226-26"  # 13-11-2026 al 31-03-2027


class TestLaPremisaDelPagadorMasEspecifico:
    @pytest.mark.parametrize(
        "pagador",
        [
            "POLICIA NACIONAL ONCOLOGIA",
            "DIRECCION DE SANIDAD POLICIA NACIONAL - SERVICIO ONCOLOGIA",
        ],
    )
    @pytest.mark.parametrize(
        "fecha, fecha_escrita, oncologia",
        [
            (dt.date(2026, 8, 20), "31/07/2026", ONCOLOGIA),  # los dos ya terminaron
            (dt.date(2026, 1, 15), "04/03/2026", ONCOLOGIA),  # ninguno había empezado
            # Sin la fecha, el de oncología más nuevo (desde la malla del 18-11-2026).
            (None, None, ONCOLOGIA_NUEVO),
        ],
    )
    def test_oncologia_no_recibe_el_contrato_general(
        self, pagador, fecha, fecha_escrita, oncologia
    ):
        from app.services.malla_contractual import premisa_contractual

        premisa = premisa_contractual(pagador, fecha)
        assert oncologia in premisa
        assert GENERAL not in premisa
        assert GENERAL_NUEVO not in premisa
        if fecha_escrita:
            assert fecha_escrita in premisa

    def test_la_misma_que_el_bloque_1(self):
        from app.services.glosa_ia_prompts import _contrato_que_no_regia
        from app.services.malla_contractual import premisa_contractual

        dia = dt.date(2026, 8, 20)
        nota = _contrato_que_no_regia("POLICIA NACIONAL ONCOLOGIA", dia)
        assert nota and ONCOLOGIA in nota["vinculo"]
        assert ONCOLOGIA in premisa_contractual("POLICIA NACIONAL ONCOLOGIA", dia)

    @pytest.mark.parametrize(
        "pagador, fecha, esperado",
        [
            ("POLICIA NACIONAL", dt.date(2026, 8, 20), GENERAL),
            ("NUEVA EPS", DIA_DE_LA_BATERIA, "02-01-06-00077-2017"),
            # Dentro del plazo. Después del 30-07-2026 rige DS-09 (abajo).
            ("DISPENSARIO MEDICO", dt.date(2026, 3, 1), "440-DIGSA/DMBUG-2025"),
            ("FAMISANAR", dt.date(2026, 3, 1), "S13103104958"),
        ],
    )
    def test_control_los_demas_como_antes(self, pagador, fecha, esperado):
        from app.services.malla_contractual import premisa_contractual

        assert esperado in premisa_contractual(pagador, fecha)

    def test_el_dispensario_despues_del_plazo_no_nombra_el_contrato(self):
        """DS-09 (revisión en contra del 13-10): desde el 31-07-2026, ni el número
        ni el vencimiento, en el párrafo que pega el motor igual que en el BLOQUE 1."""
        from app.services.malla_contractual import premisa_contractual

        premisa = premisa_contractual("DISPENSARIO MEDICO", DIA_DE_LA_BATERIA)
        assert "440-DIGSA" not in premisa
        assert "NO SE NIEGA EL VÍNCULO CONTRACTUAL" in premisa


# ═══════════════════════════════════════════════════════════════════════
#  4 · La pantalla y el lote, con el freno del contrato
# ═══════════════════════════════════════════════════════════════════════


def _servidas(Sesion, eps: str, codigo: str, glosa: str = "", limite: int = 20) -> list[str]:
    from app.api.routers.plantillas_gold import obtener_few_shot

    db = Sesion()
    try:
        return [
            p.codigo_glosa
            for p in obtener_few_shot(db, eps, codigo, limite=limite, texto_glosa=glosa)
        ]
    finally:
        db.close()


class TestLaPantallaYElLoteConElFrenoDelContrato:
    def test_famisanar_no_recibe_la_ta_g01(self, banco_hus):
        """La TA-G01 dice «EN AUSENCIA DE CONTRATO BILATERAL FORMAL»; la malla
        tiene el contrato de FAMISANAR. Nunca se niega un contrato que existe."""
        assert "TA-G01" not in _servidas(banco_hus, "FAMISANAR EPS", "TA0801", N22)

    def test_su_puesto_lo_toma_la_siguiente(self, banco_hus):
        """Con dos puestos, la TA-G01 ya no ocupa uno que `analizar` vaciaba."""
        servidas = _servidas(banco_hus, "FAMISANAR EPS", "TA0801", N22, limite=2)
        assert "TA-G01" not in servidas
        assert len(servidas) == 2

    def test_el_dispensario_tampoco(self, banco_hus):
        """Con un CUPS sin código SOAT, DS-11 no la aparta; el freno del contrato sí."""
        glosa = N25.replace("871121 - RADIOGRAFIA DE TORAX (P.A. O A.P. Y LATERAL)", "053203")
        assert "TA-G01" not in _servidas(banco_hus, "DISPENSARIO MEDICO", "TA0801", glosa)

    def test_control_un_pagador_que_la_malla_no_conoce(self, banco_hus):
        """Sin contrato en la malla, la TA-G01 sigue: es la defensa que hay."""
        glosa = N22.replace("SEGUN CONTRATO", "")
        assert "TA-G01" in _servidas(banco_hus, "SANITAS", "TA0801", glosa)

    def test_control_sin_el_texto_como_antes(self, banco_hus):
        """`/sugerencias` (la lista para el gestor) no manda el texto."""
        assert "TA-G01" in _servidas(banco_hus, "FAMISANAR EPS", "TA0801")
