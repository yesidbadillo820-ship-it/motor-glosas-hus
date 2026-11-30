"""Los frenos del escrito de la IA, sin IA (25-11-2026, tarea 55).

Yesid, 25-11-2026: «como se supone que yo no se nada si estuviera en estos mismos
momentos trabajando en el motor hubiera enviado eso que salio a la entidad». El TA0201
de la HUS0000577566 (FAMISANAR, glosa #9456, concepto 42) traía dos cosas que el motor
no vio:
- «PRIMERO, LA EPS APLICÓ UN CÓDIGO SOAT DIFERENTE AL CUPS FACTURADO (CÓDIGO 39130)».
  El 39130 se lo dio el motor a la IA, en la homologación CUPS → SOAT: es el SOAT del
  mismo servicio (lo muestra `test_el_39130_lo_dio_el_motor`). Lo falso es atribuírselo
  a la entidad, cuando su glosa no lo trae;
- «TERCERO, EL DOCUMENTO SOLICITADO, FEV_…, SE ENCUENTRA ADJUNTO», cuando la glosa de
  tarifa no pidió ningún documento.

Y el bicarbonato salió sin la fila del Anexo 1 que el motor le había dado a la IA.

El escrito de abajo es el que escribió la IA ese día, sin la cláusula SEXTA (tarea 52)
y sin datos del paciente: el argumento no los trae. El texto de la glosa no lo
tenemos: la de las pruebas es inventada, y no nombra el 39130.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from types import SimpleNamespace

import pytest

from app.services import cobertura_pbs as C
from app.services import frenos_del_escrito as F
from app.utils.html_a_texto import quitar_cuadros_de_trabajo
from tests.test_services.test_la_cobertura_del_plan_de_beneficios import glosa_med

ESCRITO_DEL_TA0201 = (
    "ESE HUS NO ACEPTA LA GLOSA TA0201 POR CONCEPTO DE TARIFAS, INTERPUESTA POR FAMISANAR "
    "EPS, RESPECTO DEL SERVICIO ATENCION DIARIA INTRAHOSPITALARIA - POR EL ESPECIALISTA "
    "TRATANTE - DEL PACIENTE NO QUIRURGICO U OBSTETRICO, POR VALOR OBJETADO DE $ 435.000. EL "
    "VALOR FACTURADO ES $ 522.000 Y EL VALOR PACTADO SEGÚN EL ANEXO TARIFARIO ES $ 609.600. LA "
    "AFIRMACION DE LA AUDITORIA DE QUE EL CARGO PRESENTA DIFERENCIAS CON LOS VALORES PACTADOS "
    "NO SE AJUSTA A LA REALIDAD CONTRACTUAL, CONFIGURANDO UN VICIO DE MODIFICACION UNILATERAL "
    "DEL CONTRATO. PRIMERO, LA EPS APLICÓ UN CÓDIGO SOAT DIFERENTE AL CUPS FACTURADO (CÓDIGO "
    "39130) SIN FUNDAMENTO CONTRACTUAL. SEGUNDO, EL VALOR RECONOCIDO DE $ 87.000 ES INFERIOR AL "
    "VALOR PACTADO DE $ 609.600, LO QUE REPRESENTA UNA REDUCCIÓN UNILATERAL NO AUTORIZADA. "
    "TERCERO, EL DOCUMENTO SOLICITADO, FEV_900006037_HUS577566.PDF, SE ENCUENTRA ADJUNTO Y "
    "CUMPLE CON LO REQUERIDO POR LA ENTIDAD. LA TARIFA DEL SERVICIO CUIDADO (MANEJO) "
    "INTRAHOSPITALARIO POR MEDICINA ESPECIALIZADA (CÓDIGO 890602) CONSTA EN EL ANEXO "
    "TARIFARIO DEL CONTRATO. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO DE LOS "
    "$ 435.000 OBJETADOS."
)
# Una glosa de tarifa inventada, con el CUPS institucional y sin pedir documentos.
GLOSA_TA = (
    "TA0201 - DIFERENCIA ENTRE EL VALOR FACTURADO Y EL VALOR PACTADO EN EL CONTRATO - CUPS "
    "890602S1 - ATENCION DIARIA INTRAHOSPITALARIA - POR EL ESPECIALISTA TRATANTE - DEL "
    "PACIENTE NO QUIRURGICO U OBSTETRICO - Valor objetado: $ 435.000"
)
BICARBONATO_TABLETA = glosa_med(
    "20004032-4",
    "BICARBONATO DE SODIO TAB X 500 MG",
    "BICARBONATO DE SODIO (PRC) TABLETA POR 500MG",
)


# ═══════════════════════════════════════════════════════════════════════
#  1 · El código sin fuente
# ═══════════════════════════════════════════════════════════════════════


# Lo que el motor le dio a la IA en el prompt del TA0201 (visto con el motor completo).
HOMOLOGACION = (
    "═══ HOMOLOGACIÓN OFICIAL CUPS → SOAT (Manual Único Res. 2775) ═══ El CUPS 890602S1 "
    "(CUIDADO (MANEJO) INTRAHOSPITALARIO POR MEDICINA ESPECIALIZADA) corresponde "
    "oficialmente a los siguientes código(s) SOAT del Manual Tarifario: • SOAT 39130 — "
    "ATENCION DIARIA INTRAHOSPITALARIA - POR EL ESPECIALISTA TRATANTE - DEL PACIENTE NO "
    "QUIRURGICO U OBSTETRICO"
)


class TestElCodigoSinFuente:
    def test_el_39130_sale_de_lo_que_el_motor_le_dio_a_la_ia(self):
        """Con la homologación en las fuentes no hay código sin fuente. El 890602 sale de
        la glosa: es el CUPS del código institucional 890602S1."""
        assert F.codigos_sin_fuente(ESCRITO_DEL_TA0201, GLOSA_TA + HOMOLOGACION) == []

    def test_sin_ninguna_fuente_frena(self):
        assert F.codigos_sin_fuente(ESCRITO_DEL_TA0201, GLOSA_TA) == ["39130"]

    @pytest.mark.parametrize(
        "frase,fuente,sin_fuente",
        [
            # El CUM con otro dígito de control sigue siendo el de la factura.
            ("ESTÁ EN EL CUM 20004032-04", "CUPS 20004032-4", []),
            ("EL CÓDIGO ÚNICO DE MEDICAMENTOS 20004032-4", "20004032-4", []),
            ("CON EL CÓDIGO INSTITUCIONAL FMQ0177", "CUPS FMQ0177-1", []),
            ("FACTURADO CON CUPS 890702", "CUPS 890602S1", ["890702"]),
            # Los códigos de glosa y de respuesta los pone el motor.
            ("CON EL CÓDIGO TA0201 Y EL CÓDIGO RE9901", "", []),
            # No son códigos.
            ("EL ARTÍCULO 1602 DEL CÓDIGO CIVIL Y EL 871 DEL CÓDIGO DE COMERCIO", "", []),
            ("LA FACTURA CUMPLE 1438 VECES", "", []),
            ("EL CÓDIGO 12 DE LA LISTA", "", []),
            ("A LA TARIFA SOAT VIGENTE EN 2026", "", []),
            # 27-11-2026 (la recalificación del PC): el año pegado a «SOAT» no es un
            # código. Un SOAT tiene 5 cifras: el 20201 sí lo es.
            ("CON EL MANUAL TARIFARIO SOAT 2026.", "", []),
            ("CON EL MANUAL TARIFARIO SOAT 2026 AL CÓDIGO SOAT 20201", "", ["20201"]),
        ],
        ids=[
            "cum_con_otro_control",
            "cum_por_su_nombre",
            "institucional",
            "cups_cambiado",
            "glosa_y_respuesta",
            "codigos_de_ley",
            "cumple_no_es_cum",
            "pocos_digitos",
            "soat_vigente",
            "soat_del_anio",
            "el_anio_y_un_soat",
        ],
    )
    def test_que_cuenta_como_codigo(self, frase, fuente, sin_fuente):
        assert F.codigos_sin_fuente(frase, fuente) == sin_fuente


class TestElCodigoQueLeAtribuyeALaEntidad:
    def test_la_eps_aplico_el_39130_y_la_glosa_no_lo_trae(self):
        assert F.codigos_que_le_atribuye(ESCRITO_DEL_TA0201, GLOSA_TA) == ["39130"]

    def test_si_la_glosa_lo_trae_no_frena(self):
        glosa = GLOSA_TA + " - SE LIQUIDA CON CODIGO SOAT 39130 SEGUN CONTRATO"
        assert F.codigos_que_le_atribuye(ESCRITO_DEL_TA0201, glosa) == []

    @pytest.mark.parametrize(
        "escrito",
        [
            # El código lo nombra el hospital, no la entidad.
            "EL HOSPITAL FACTURÓ EL SERVICIO CON EL CÓDIGO SOAT 39130.",
            # La entidad hizo algo, pero la oración no le atribuye un código.
            "LA ENTIDAD RECONOCIÓ $ 87.000. EL CÓDIGO SOAT 39130 ES EL DEL MISMO SERVICIO.",
            # El código que sí está en la glosa.
            "LA EPS LIQUIDÓ EL CUPS 890602 CON OTRA TARIFA.",
        ],
        ids=["lo_nombra_el_hospital", "otra_oracion", "el_de_la_glosa"],
    )
    def test_cuando_no_se_le_atribuye_o_la_glosa_lo_trae(self, escrito):
        assert F.codigos_que_le_atribuye(escrito, GLOSA_TA) == []

    def test_el_anio_del_manual_no_es_un_codigo_de_la_entidad(self):
        """27-11-2026: la recalificación del PC dio NO LISTO a escritos que decían «LA
        ENTIDAD LIQUIDÓ CON EL MANUAL TARIFARIO SOAT 2026». El 2026 es el año."""
        escrito = "LA ENTIDAD LIQUIDÓ CON EL MANUAL TARIFARIO SOAT 2026 SIN CONTRATO."
        assert F.codigos_que_le_atribuye(escrito, GLOSA_TA) == []

    @pytest.mark.parametrize(
        "escrito,codigos",
        [
            ("LA EPS APLICÓ EL CÓDIGO SOAT 39143 SIN FUNDAMENTO.", ["39143"]),
            ("LA EPS LIQUIDÓ CON EL MANUAL SOAT 2026 AL CÓDIGO SOAT 20201.", ["20201"]),
        ],
        ids=["el_39143", "el_anio_no_tapa_el_20201"],
    )
    def test_el_codigo_de_verdad_sigue_frenando(self, escrito, codigos):
        assert F.codigos_que_le_atribuye(escrito, GLOSA_TA) == codigos


# ═══════════════════════════════════════════════════════════════════════
#  2 · El documento que nadie pidió
# ═══════════════════════════════════════════════════════════════════════


class TestElDocumentoQueNadiePidio:
    def test_el_documento_solicitado_del_ta0201(self):
        frase = F.documento_que_nadie_pidio(ESCRITO_DEL_TA0201, GLOSA_TA, "TA0201")
        assert frase == "EL DOCUMENTO SOLICITADO"

    def test_el_anexo_tarifario_no_es_pedir_un_documento(self):
        glosa = GLOSA_TA + " - SE RECONOCE SEGUN ANEXO TARIFARIO DEL CONTRATO"
        assert F.documento_que_nadie_pidio(ESCRITO_DEL_TA0201, glosa, "TA0201")

    @pytest.mark.parametrize(
        "glosa,codigo",
        [
            # La causal es de soportes: el documento lo pide la causal.
            (GLOSA_TA, "SO0101"),
            (GLOSA_TA, "AU0201"),
            # La glosa sí habla de un documento.
            (GLOSA_TA + " - NO SE ANEXA SOPORTE DE LA TARIFA", "TA0201"),
            (GLOSA_TA + " - SE SOLICITA COPIA DEL ACUERDO", "TA0201"),
            (GLOSA_TA + " - FALTA LA ORDEN MEDICA", "TA0201"),
        ],
        ids=["soportes", "autorizacion", "no_se_anexa", "solicita_copia", "falta_la_orden"],
    )
    def test_cuando_la_glosa_lo_pide_no_frena(self, glosa, codigo):
        assert F.documento_que_nadie_pidio(ESCRITO_DEL_TA0201, glosa, codigo) == ""

    def test_lo_que_exige_la_norma_no_es_lo_que_pidio_la_entidad(self):
        escrito = "LA FACTURA SE RADICÓ CON LOS SOPORTES REQUERIDOS POR LA RESOLUCIÓN 2284 DE 2023."
        assert F.documento_que_nadie_pidio(escrito, GLOSA_TA, "TA0201") == ""


# ═══════════════════════════════════════════════════════════════════════
#  3 · La fila del plan que el escrito no nombra
# ═══════════════════════════════════════════════════════════════════════


class TestLaFilaQueNoNombra:
    FILA = [(974, "SODIO BICARBONATO")]

    def test_la_nombra(self):
        escrito = "ESTÁ EN EL ANEXO 1, SECCIÓN A1, N.° 974: SODIO BICARBONATO."
        assert F.filas_que_no_nombra(escrito, self.FILA) == []

    def test_no_la_nombra(self):
        escrito = "EL MEDICAMENTO ESTÁ FINANCIADO CON RECURSOS DE LA UPC."
        assert F.filas_que_no_nombra(escrito, self.FILA) == self.FILA

    def test_el_numero_dentro_de_una_cifra_no_cuenta(self):
        assert F.filas_que_no_nombra("POR $ 974.000 EN 1974", self.FILA) == self.FILA

    def test_las_filas_que_se_le_dieron_a_la_ia(self):
        """La tableta: «SE PUEDE AFIRMAR SOLO CON ESA CONDICIÓN» (P-253)."""
        assert C.filas_que_se_le_dieron(BICARBONATO_TABLETA) == [(974, "SODIO BICARBONATO")]

    def test_lo_que_el_motor_no_encontro_no_tiene_fila(self):
        raro = glosa_med("99999-1", "PRODUCTO RARO TAB", "PRODUCTO RARO (XX) TABLETA")
        assert C.filas_que_se_le_dieron(raro) == []


# ═══════════════════════════════════════════════════════════════════════
#  4 · El motor completo, con la IA de mentira
# ═══════════════════════════════════════════════════════════════════════


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


def _analizar(monkeypatch, glosa: str, escrito: str, prompts: list | None = None):
    """El resultado del motor con la IA de mentira que contesta `escrito`. Si se da
    `prompts`, ahí quedan los (system, user) que recibió la IA."""
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    momento = datetime(2026, 9, 10)
    rips = SimpleNamespace(
        primera_fecha=momento,
        fecha_ingreso=momento,
        tipo_atencion="HOSPITALIZACION",
        archivo="RIPS.json",
    )
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: rips)
    monkeypatch.setattr(gs, "_primera_fecha_del_rips", lambda data: momento)
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        if prompts is not None:
            prompts.append((system, user))
        return (f"<accion>DEFENDER_TOTAL</accion><argumento>{escrito}</argumento>", "stub")

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    data = GlosaInput(
        eps="FAMISANAR EPS",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS0000999931",
        fecha_radicacion="2026-10-20",
    )
    return asyncio.run(gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={}))


def _motivos(r) -> list[str]:
    return list(getattr(r, "motivos_bloqueo", None) or [])


class TestElMotorCompleto:
    def test_el_39130_lo_dio_el_motor(self, monkeypatch):
        """Lo comprobado el 25-11: el prompt del TA0201 trae la homologación oficial del
        CUPS 890602 al SOAT 39130. No es un código inventado: es el mismo servicio."""
        prompts: list = []
        _analizar(monkeypatch, GLOSA_TA, ESCRITO_DEL_TA0201, prompts)
        assert prompts
        user = prompts[0][1]
        assert "HOMOLOGACIÓN OFICIAL CUPS → SOAT" in user
        assert "SOAT 39130 — ATENCION DIARIA INTRAHOSPITALARIA" in user

    def test_el_ta0201_queda_no_listo_con_sus_dos_motivos(self, monkeypatch):
        r = _analizar(monkeypatch, GLOSA_TA, ESCRITO_DEL_TA0201)
        assert r.bloqueado_para_radicar
        assert F.MOTIVO_CODIGO_DE_LA_ENTIDAD in _motivos(r)
        assert F.MOTIVO_DOCUMENTO_QUE_NADIE_PIDIO in _motivos(r)
        # El 39130 tiene fuente (la homologación del motor): ese freno no sale.
        assert F.MOTIVO_CODIGO_SIN_FUENTE not in _motivos(r)
        assert "39130" in r.dictamen and "EL DOCUMENTO SOLICITADO" in r.dictamen
        # El papel que se radica no lleva los recuadros, y sí el escrito.
        papel = quitar_cuadros_de_trabajo(r.dictamen)
        assert F.MARCA_CODIGO_DE_LA_ENTIDAD not in papel
        assert F.MARCA_DOCUMENTO_QUE_NADIE_PIDIO not in papel
        assert "SIN FUNDAMENTO CONTRACTUAL" in papel

    def test_un_codigo_que_no_sale_de_ninguna_parte(self, monkeypatch):
        escrito = ESCRITO_DEL_TA0201.replace("(CÓDIGO 890602)", "(CÓDIGO 890702)")
        r = _analizar(monkeypatch, GLOSA_TA, escrito)
        assert F.MOTIVO_CODIGO_SIN_FUENTE in _motivos(r)
        assert "890702" in r.dictamen

    def test_control_sin_esas_frases_no_salen(self, monkeypatch):
        escrito = ESCRITO_DEL_TA0201.replace(
            " PRIMERO, LA EPS APLICÓ UN CÓDIGO SOAT DIFERENTE AL CUPS FACTURADO (CÓDIGO "
            "39130) SIN FUNDAMENTO CONTRACTUAL.",
            "",
        ).replace(
            " TERCERO, EL DOCUMENTO SOLICITADO, FEV_900006037_HUS577566.PDF, SE ENCUENTRA "
            "ADJUNTO Y CUMPLE CON LO REQUERIDO POR LA ENTIDAD.",
            "",
        )
        assert "39130" not in escrito and "SOLICITADO" not in escrito
        r = _analizar(monkeypatch, GLOSA_TA, escrito)
        assert F.MOTIVO_CODIGO_SIN_FUENTE not in _motivos(r)
        assert F.MOTIVO_CODIGO_DE_LA_ENTIDAD not in _motivos(r)
        assert F.MOTIVO_DOCUMENTO_QUE_NADIE_PIDIO not in _motivos(r)

    def test_la_tableta_sin_su_fila(self, monkeypatch):
        """La IA recibió la fila 974 (P-253) y el escrito no la nombra."""
        escrito = (
            "ESE HUS NO ACEPTA LA GLOSA CO0701 INTERPUESTA POR FAMISANAR EPS. EL MEDICAMENTO "
            "ESTÁ FINANCIADO CON RECURSOS DE LA UPC, Y EL HOSPITAL VERIFICARÁ LA CONDICIÓN CON "
            "LA ENTIDAD EN LA MESA DE CONCILIACIÓN. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        r = _analizar(monkeypatch, BICARBONATO_TABLETA, escrito)
        assert F.MOTIVO_FILA_QUE_NO_NOMBRA in _motivos(r)
        assert "n.° 974 (SODIO BICARBONATO)" in r.dictamen

    def test_control_la_tableta_con_su_fila(self, monkeypatch):
        escrito = (
            "ESE HUS NO ACEPTA LA GLOSA CO0701 INTERPUESTA POR FAMISANAR EPS. EL SODIO "
            "BICARBONATO ESTÁ EN EL ANEXO 1, SECCIÓN A1, N.° 974, DE LA RESOLUCIÓN 2765 DE 2025, "
            "EN LAS FORMAS FARMACÉUTICAS NO EFERVESCENTES, Y EL HOSPITAL VERIFICARÁ LA CONDICIÓN "
            "CON LA ENTIDAD EN LA MESA DE CONCILIACIÓN. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        r = _analizar(monkeypatch, BICARBONATO_TABLETA, escrito)
        assert F.MOTIVO_FILA_QUE_NO_NOMBRA not in _motivos(r)


def test_las_marcas_estan_en_la_lista_del_freno():
    """El NO LISTO lo deciden las marcas de `marcas_de_bloqueo`; el papel radicable
    quita los recuadros con la misma lista."""
    from app.services.marcas_de_bloqueo import MARCAS_DE_BLOQUEO, MOTIVOS_QUE_SON_DATOS

    pares = dict(MARCAS_DE_BLOQUEO)
    for marca, motivo in (
        (F.MARCA_CODIGO_SIN_FUENTE, F.MOTIVO_CODIGO_SIN_FUENTE),
        (F.MARCA_CODIGO_DE_LA_ENTIDAD, F.MOTIVO_CODIGO_DE_LA_ENTIDAD),
        (F.MARCA_DOCUMENTO_QUE_NADIE_PIDIO, F.MOTIVO_DOCUMENTO_QUE_NADIE_PIDIO),
        (F.MARCA_FILA_QUE_NO_NOMBRA, F.MOTIVO_FILA_QUE_NO_NOMBRA),
    ):
        assert pares[marca] == motivo
        # Son defectos del texto, no datos que falten.
        assert motivo not in MOTIVOS_QUE_SON_DATOS
