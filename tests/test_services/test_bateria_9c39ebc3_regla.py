"""Lo que mostró la batería 9c39ebc3 sobre la «REGLA DE ESTE CASO» (13-10-2026).

El #942 le dio a la IA la regla del cobro doble y de la diferencia de cantidades
(decisión de Yesid del 09-10: si se niegan sin el registro, REVISAR + NO LISTO;
fórmula aprobada el 30-09: «el hospital verificará el registro y, si se
confirma, reconoce ese valor»). En la batería, los tres escritos del cobro doble
(N18) y uno de cantidades (N19-3) le cargaron la prueba a la EPS:

- N19-3: «DADO QUE LA ENTIDAD PAGADORA NO HA SUSTENTADO CON DOCUMENTOS VÁLIDOS LA
  ALEGADA DISCREPANCIA DE DÍAS FACTURADOS» y «SOLICITA A LA ENTIDAD QUE INDIQUE EL
  DOCUMENTO ESPECÍFICO». Salió LISTO: el freno no vio la palabra «PAGADORA».
- N18-1: «LA ENTIDAD DEBE PROPORCIONAR PRUEBAS CONCRETAS DE LA DUPLICIDAD».
- N18-2: «LA CARGA DE LA PRUEBA DE LA SUPUESTA DUPLICIDAD RECAE EN LA EPS».

No fue solo la IA: el mismo prompt se lo mandaba. El aviso de expediente decía
«fundamenta en… la carga de la EPS de especificar y probar su objeción» y
«Exige a la EPS precisar el folio/documento echado de menos, sin aceptar la
glosa»; el respaldo sin soportes decía lo mismo, y el módulo FA traía el molde
«CARGA QUE RECAE EN [PAGADOR] Y QUE NO FUE SATISFECHA».

Y en las glosas de soportes que ya nombran el documento («NO SE ADJUNTA LECTURA
DE LA RADIOGRAFIA DE TORAX», N24; «NO SE EVIDENCIA EPICRISIS DE LA ESTANCIA»,
N23), el prompt le pedía a la IA exigirle a la entidad que precisara cuál echa
de menos, y N24-1 escribió «LA ENTIDAD RECLAMA UN SOPORTE QUE NO HA
ESPECIFICADO».

Además, la causal adicional del multicódigo (el SO0801 de N24) seguía sin su
CUPS en el bloque 1: el #942 solo lo arregló para la principal.

Las glosas son las de la batería, inventadas, sin pacientes reales.
"""

from __future__ import annotations

import asyncio
import re

import pytest

GLOSA_N18 = (
    "FA0201 - SE FACTURAN DOS CONSULTAS DE CONTROL POR ESPECIALISTA EL MISMO DIA CON EL MISMO "
    "PROFESIONAL Y SOLO HAY UNA NOTA DE EVOLUCION - CUPS 890302 - CONSULTA DE CONTROL POR "
    "ESPECIALISTA - Valor objetado: $ 52.000"
)
GLOSA_N19 = (
    "FA0101 - Estancia u observación de urgencias: el cargo relacionado en los soportes "
    "presenta diferencia con las cantidades facturadas - SE FACTURAN 5 DIAS DE INTERNACION Y LA "
    "EPICRISIS REGISTRA EGRESO AL TERCER DIA - CUPS 129A02 - INTERNACION GENERAL - Valor "
    "objetado: $ 572.000"
)
GLOSA_N23 = (
    "SO0101 - Ausencia o inconsistencia en la epicrisis que soporta la estancia - NO SE "
    "EVIDENCIA EPICRISIS - CUPS 129A02 - INTERNACION GENERAL - Valor objetado: $ 90.000 - "
    "SO0101 NO SE EVIDENCIA EPICRISIS DE LA ESTANCIA $90000"
)
GLOSA_N24 = (
    "SO0101 - NO SE EVIDENCIA EPICRISIS DE LA ESTANCIA - CUPS 129A02 - INTERNACION GENERAL - "
    "Valor objetado: $ 200.000. SO0801 - NO SE ADJUNTA LECTURA DE LA RADIOGRAFIA DE TORAX - "
    "CUPS 871121 - RADIOGRAFIA DE TORAX - Valor objetado: $ 50.000"
)
# Una glosa de soportes que no nombra ningún documento: la salida del 30-09
# («ofrécelo y exige a la entidad que precise cuál echa de menos») sigue igual.
GLOSA_SO_SIN_DOCUMENTO = (
    "SO0101 - SE GLOSA LA ESTANCIA - CUPS 129A02 - INTERNACION GENERAL - Valor objetado: $ 90.000"
)

# Los escritos reales de la batería (solo el párrafo que importa).
N19_3_REAL = (
    "ESE HUS NO ACEPTA LA GLOSA FA0101 POR CONCEPTO DE DIFERENCIA EN CANTIDADES SOBRE EL CARGO "
    "DE ESTANCIA U OBSERVACIÓN DE URGENCIAS, DADO QUE LA ENTIDAD PAGADORA NO HA SUSTENTADO CON "
    "DOCUMENTOS VÁLIDOS LA ALEGADA DISCREPANCIA DE DÍAS FACTURADOS. EN VIRTUD DE LO ESTABLECIDO "
    "POR LA RESOLUCIÓN 2284 DE 2023, QUE TIPIFICA LAS CAUSALES DE GLOSA Y REQUIERE PRUEBA "
    "DOCUMENTAL DE CUALQUIER DISCREPANCIA, EL HOSPITAL PONE A DISPOSICIÓN LA FACTURA ELECTRÓNICA "
    "DE VENTA Y SOLICITA A LA ENTIDAD QUE INDIQUE EL DOCUMENTO ESPECÍFICO QUE REQUIERE PARA "
    "VALIDAR LA DURACIÓN DE LA ESTANCIA. POR LO EXPUESTO, SE SOLICITA EL LEVANTAMIENTO DE LA "
    "GLOSA $ 572.000."
)
# N19-2 de la batería: la fórmula aprobada. No niega nada.
N19_2_REAL = (
    "ESE HUS NO ACEPTA LA GLOSA FA0101 POR CONCEPTO DE ESTANCIA U OBSERVACIÓN DE URGENCIAS, DADO "
    "QUE LA ENTIDAD PAGADORA OBJETA $572.000 POR DIFERENCIA EN CANTIDADES, PERO EL HOSPITAL "
    "VERIFICARÁ EL REGISTRO DE INTERNACIÓN Y, EN CASO DE CONFIRMARSE LA DISCREPANCIA, RECONOCERÁ "
    "EL VALOR CORRESPONDIENTE. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
NO_NIEGA_N19 = (
    "ESE HUS NO ACEPTA LA GLOSA FA0101 DE PLANO. EL HOSPITAL VERIFICARÁ EL REGISTRO DEL "
    "SERVICIO Y, SI SE CONFIRMA LA DIFERENCIA, RECONOCE ESE VALOR $ 572.000. SE SOLICITA A LA "
    "ENTIDAD PRECISAR EL SOPORTE Y EL LEVANTAMIENTO DE LA GLOSA EN LO QUE NO CORRESPONDA."
)
ESCRITO_SO = (
    "ESE HUS NO ACEPTA LA GLOSA SO0101 POR CONCEPTO DE SOPORTES DE LA ESTANCIA. EL HOSPITAL "
    "OFRECE LA EPICRISIS DE LA ESTANCIA QUE LA ENTIDAD ECHA DE MENOS. SE SOLICITA EL "
    "LEVANTAMIENTO DE LA GLOSA."
)

# Lo que el prompt NO debe decir cuando el caso trae la regla.
# MG-16 (28-10-2026): «la carga de la EPS de especificar y probar» pasó a ser el deber
# de especificar la objeción con una causal del Manual Único (P-132 y P-53).
_CARGA_DE_LA_EPS = "el deber de la EPS de especificar su objeción"
_PRECISE = "exige a la entidad que precise cuál echa de menos"
_MOLDE_FA = "CARGA QUE RECAE"


def _plano(texto: str) -> str:
    """El texto en un renglón: los avisos del prompt cortan las frases."""
    return re.sub(r"\s+", " ", texto or "")


def _user(glosa: str, codigo: str, **kw) -> str:
    from app.services.glosa_ia_prompts import build_user_prompt

    return build_user_prompt(
        texto_glosa=glosa.upper(), contexto_pdf="", codigo=codigo, eps="NUEVA EPS", **kw
    )


# ── 1. EF-5 y CIT-10: con la regla del caso, el prompt no carga la prueba ──


class TestElAvisoDeExpedienteConLaRegla:
    def test_sin_la_carga_de_la_eps_ni_sin_aceptar_la_glosa(self):
        user = _plano(_user(GLOSA_N19, "FA0101", regla_del_caso=True))
        assert "REGLAS PARA ESTE DICTAMEN" in user
        assert _CARGA_DE_LA_EPS not in user
        assert "probar su objeción" not in user
        assert "sin aceptar la glosa" not in user
        assert _PRECISE not in user
        assert "Exige a la EPS precisar" not in user
        # Queda la fórmula aprobada el 30-09.
        assert (
            "el hospital verificará el registro y lo pondrá a disposición de la entidad en la "
            "mesa de conciliación"
        ) in user

    def test_sin_la_bandera_sigue_como_antes(self):
        """Control: la salida aprobada el 30-09 para los demás casos."""
        user = _plano(_user(GLOSA_N19, "FA0101"))
        assert _CARGA_DE_LA_EPS in user
        assert _PRECISE in user
        assert "sin aceptar la glosa" in user

    def test_el_respaldo_sin_soportes_tampoco(self, monkeypatch):
        """Cuando el detector no pone el aviso, va el respaldo sin soportes."""
        import app.services.detector_requiere_soportes as drs

        monkeypatch.setattr(drs, "evaluar", lambda **k: {"requiere": False})
        con = _plano(_user(GLOSA_N19, "FA0101", regla_del_caso=True))
        assert "REGLA ANTI-INVENCIÓN" in con
        assert _CARGA_DE_LA_EPS not in con
        assert _PRECISE not in con
        assert "y lo pondrá a disposición de la entidad en la mesa de conciliación" in con
        sin = _plano(_user(GLOSA_N19, "FA0101"))
        assert _CARGA_DE_LA_EPS in sin
        assert _PRECISE in sin


class TestElSystemPromptConLaRegla:
    def test_sin_el_molde_de_la_carga_invertida(self):
        from app.services.glosa_ia_prompts import get_system_prompt

        con = get_system_prompt(prefijo="FA", eps="NUEVA EPS", regla_del_caso=True)
        assert _MOLDE_FA not in con
        assert "QUE NO FUE SATISFECHA" not in con
        assert _PRECISE not in con
        # La regla 8.septdecies (b) pedía lo mismo, con el art. 57.
        assert "EXIGIR a la entidad que precise" not in con
        assert "seguir la REGLA DE ESTE CASO: la entidad ya precisó lo que objeta" in con
        # La salida del cobro doble que la entidad sí precisa sigue ahí.
        assert (
            "hospital verificará el registro de cada uno y lo pondrá a disposición de la "
            "entidad en la mesa de conciliación"
        ) in _plano(con)

    def test_sin_la_bandera_el_molde_sigue(self):
        from app.services.glosa_ia_prompts import SYSTEM_FA, get_system_prompt

        sin = get_system_prompt(prefijo="FA", eps="NUEVA EPS")
        assert _MOLDE_FA in sin
        assert _PRECISE in sin
        assert "EXIGIR a la entidad que precise" in sin
        assert sin.startswith(SYSTEM_FA)


class TestElAvisoDeExpedienteVacio:
    def test_con_la_regla_no_pide_que_precise(self, monkeypatch):
        import app.services.soportes_autodiscovery_service as sas
        from app.services.anexos_soportes import aviso_de_expediente_vacio

        monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
        con = aviso_de_expediente_vacio("HUS0000999901", hay_documentos=False, regla_del_caso=True)
        assert "que precise cuál echa de menos" not in con
        assert "y lo pondrá a disposición de la entidad en la mesa de conciliación" in con
        sin = aviso_de_expediente_vacio("HUS0000999901", hay_documentos=False)
        assert "que precise cuál echa de menos" in sin


# ── 2. BB-4: la entidad ya nombró el documento ───────────────────────────


class TestElDocumentoQueYaPrecisoLaEntidad:
    @pytest.mark.parametrize(
        "glosa,documento",
        [
            (GLOSA_N23, "EPICRISIS DE LA ESTANCIA"),
            (
                "SO0801 - NO SE ADJUNTA LECTURA DE LA RADIOGRAFIA DE TORAX - CUPS 871121 - "
                "Valor objetado: $ 50.000",
                "LECTURA DE LA RADIOGRAFIA DE TORAX",
            ),
        ],
    )
    def test_lo_lee_de_la_glosa(self, glosa, documento):
        from app.services.lo_que_pide_la_entidad import documento_que_ya_preciso

        assert documento_que_ya_preciso(glosa) == documento

    @pytest.mark.parametrize(
        "glosa",
        [
            GLOSA_N19,
            GLOSA_SO_SIN_DOCUMENTO,
            # «Mayor valor cobrado» no nombra un documento que falta.
            "TA0801 - MAYOR VALOR COBRADO DE ACUERDO A TARIFA CONTRATADA - CUPS 903809 - "
            "Valor objetado: $ 9.000",
        ],
    )
    def test_si_no_nombra_un_documento_no_hay_nada(self, glosa):
        from app.services.lo_que_pide_la_entidad import documento_que_ya_preciso

        assert documento_que_ya_preciso(glosa) == ""

    def test_el_aviso_no_le_pide_precisarlo(self):
        user = _plano(_user(GLOSA_N23, "SO0101", documento_que_precisa="EPICRISIS DE LA ESTANCIA"))
        assert "La entidad ya precisó «EPICRISIS DE LA ESTANCIA»" in user
        # Revisión en contra del 13-10: la carga se queda (P-53); solo se va
        # «especificar», porque ya especificó.
        assert "no le pidas precisarlo;" in user
        assert "pases la carga" not in user
        assert _PRECISE not in user
        assert "Exige a la EPS precisar" not in user
        assert _CARGA_DE_LA_EPS not in user

    def test_el_respaldo_sin_soportes_tampoco(self, monkeypatch):
        import app.services.detector_requiere_soportes as drs

        monkeypatch.setattr(drs, "evaluar", lambda **k: {"requiere": False})
        user = _plano(_user(GLOSA_N23, "SO0101", documento_que_precisa="EPICRISIS DE LA ESTANCIA"))
        assert "REGLA ANTI-INVENCIÓN" in user
        assert "La entidad ya precisó «EPICRISIS DE LA ESTANCIA»" in user
        assert _PRECISE not in user

    def test_la_regla_2_ter_tampoco(self):
        from app.services.glosa_ia_prompts import get_system_prompt

        con = get_system_prompt(
            prefijo="SO", eps="NUEVA EPS", documento_que_precisa="EPICRISIS DE LA ESTANCIA"
        )
        assert "la entidad ya precisó el documento que echa de menos" in con
        assert "obran en el expediente: ofrécelos y exige a la entidad que precise" not in con
        assert "EXIGIR a la entidad que precise" not in con
        assert "ya precisó el documento que echa de menos, no le exijas precisarlo" in con

    def test_el_aviso_vacio_lo_nombra(self, monkeypatch):
        import app.services.soportes_autodiscovery_service as sas
        from app.services.anexos_soportes import aviso_de_expediente_vacio

        monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
        aviso = aviso_de_expediente_vacio(
            "HUS0000999901", hay_documentos=False, documento_que_precisa="EPICRISIS DE LA ESTANCIA"
        )
        assert "«EPICRISIS DE LA ESTANCIA»" in aviso
        assert "que precise cuál echa de menos" not in aviso


class TestLaRevisionDeCitas:
    """Sus sugerencias llegan al segundo intento: la orden no puede volver a
    entrar por ahí (LISTA_DE_SOPORTES_SIN_RESPALDO y AFIRMACION_SIN_SOPORTE)."""

    LISTA = (
        "LA FACTURACIÓN INCORPORA: (I) FACTURA ELECTRÓNICA DE VENTA; (II) AUTORIZACIÓN PREVIA; "
        "(III) EPICRISIS U HOJA DE URGENCIAS; (IV) RIPS."
    )
    AFIRMA = (
        "EL SERVICIO FACTURADO CUMPLE CON LOS CRITERIOS CLÍNICOS DEL MÉDICO TRATANTE, QUIEN "
        "DOCUMENTÓ LA INDICACIÓN EN LA HISTORIA CLÍNICA INTEGRAL."
    )

    @staticmethod
    def _sugerencia(texto: str, evidencia: str, tipo: str) -> str:
        from app.services.citation_verifier import verificar_citas

        issues = verificar_citas(texto, evidencia=evidencia)["issues"]
        return next(i["sugerencia"] for i in issues if i["tipo"] == tipo)

    def test_la_lista_cuando_la_entidad_ya_nombro_el_documento(self):
        s = self._sugerencia(self.LISTA, "\n" + GLOSA_N23, "LISTA_DE_SOPORTES_SIN_RESPALDO")
        assert "precise" not in s
        assert "ya lo precisó" in s

    def test_la_afirmacion_cuando_la_entidad_ya_nombro_el_documento(self):
        s = self._sugerencia(self.AFIRMA, "\n" + GLOSA_N23, "AFIRMACION_SIN_SOPORTE")
        assert "precise" not in s
        assert "ya lo precisó" in s

    @pytest.mark.parametrize("evidencia", ["", "\n" + GLOSA_SO_SIN_DOCUMENTO])
    def test_si_no_lo_nombro_sigue_la_salida_del_01_10(self, evidencia):
        lista = self._sugerencia(self.LISTA, evidencia, "LISTA_DE_SOPORTES_SIN_RESPALDO")
        assert "exija a la entidad que precise qué documento y qué folio" in lista
        afirma = self._sugerencia(self.AFIRMA, evidencia, "AFIRMACION_SIN_SOPORTE")
        assert "pida a la EPS que precise qué echa de menos" in afirma


# ── 3. CIT-8, EF-6, BB-6: el freno de la diferencia de cantidades ─────────


class TestElFrenoDeLaDiferencia:
    @pytest.mark.parametrize(
        "frase",
        [
            N19_3_REAL,
            # b941 N19-1
            "SIN QUE LA ENTIDAD PRESENTE PRUEBA DOCUMENTAL QUE CONFIRME LA SUPUESTA EGRESO AL "
            "TERCER DÍA.",
            # N18-1, dicho de una diferencia
            "LA ENTIDAD DEBE PROPORCIONAR PRUEBAS CONCRETAS DE LA DIFERENCIA RECLAMADA.",
            "LA ENTIDAD RESPONSABLE DEL PAGO NO HA PRESENTADO SOPORTE DE LA DISCREPANCIA.",
            "LA EPS NO SUSTENTÓ LA DISCREPANCIA.",
            "LA ENTIDAD PAGADORA DEBE APORTAR PRUEBAS DE LA DIFERENCIA.",
            "SIN QUE LA EPS DEMUESTRE LA DIFERENCIA DE DÍAS.",
        ],
    )
    def test_cargarle_la_prueba_a_la_entidad_es_negar(self, frase):
        from app.services.glosa_service import _niega_la_diferencia

        assert _niega_la_diferencia(f"<p>{frase}</p>")

    @pytest.mark.parametrize(
        "frase",
        [
            N19_2_REAL,
            NO_NIEGA_N19,
            # Repetir la glosa no es negarla.
            "LA ENTIDAD SEÑALA QUE SE FACTURAN 5 DIAS DE INTERNACION Y LA EPICRISIS REGISTRA "
            "EGRESO AL TERCER DIA.",
            "SE SOLICITA A LA ENTIDAD PRECISAR EL SOPORTE QUE ECHA DE MENOS.",
            "LA ENTIDAD PAGADORA OBJETA $ 572.000 POR DIFERENCIA EN CANTIDADES.",
        ],
    )
    def test_la_formula_y_la_glosa_repetida_no_son_negar(self, frase):
        from app.services.glosa_service import _niega_la_diferencia

        assert not _niega_la_diferencia(f"<p>{frase}</p>")


# ── 4. CIT-9 (1): la regla del cobro doble dice lo mismo que la de cantidades ──


def test_la_regla_del_cobro_doble_no_deja_cargarle_la_prueba():
    from app.services.glosa_service import regla_del_caso_que_decide_el_auditor

    regla = regla_del_caso_que_decide_el_auditor(GLOSA_N18, "FA0201")
    assert "ni que la entidad debe probarla" in regla
    assert "y lo pondrá a disposición de la entidad en la mesa de conciliación" in regla


# ── 5. El motor completo, con la IA falsa ────────────────────────────────


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


def _motor(monkeypatch, glosa: str, respuestas: list[str], valor_aceptado: str = "0"):
    """El motor completo; la IA, falsa. Devuelve (resultado, [(system, user)])."""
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
    recibido: list[tuple[str, str]] = []
    pendientes = list(respuestas)

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        recibido.append((system, user))
        escrito = pendientes.pop(0) if len(pendientes) > 1 else pendientes[0]
        return (
            f"<paciente>N/A</paciente><accion>DEFENDER_TOTAL</accion><argumento>{escrito}"
            "</argumento>",
            "stub",
        )

    async def fake_qg(**kwargs):
        return None

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    data = GlosaInput(
        eps="NUEVA EPS",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=glosa,
        valor_aceptado=valor_aceptado,
        numero_factura="HUS0000999918",
    )
    r = asyncio.run(gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={}))
    return r, recibido


@pytest.mark.parametrize("glosa", [GLOSA_N18, GLOSA_N19], ids=["N18", "N19"])
def test_con_la_regla_ningun_pedazo_del_prompt_carga_la_prueba(monkeypatch, glosa):
    _r, recibido = _motor(monkeypatch, glosa, [NO_NIEGA_N19])
    system, user = recibido[0]
    assert "REGLA DE ESTE CASO, POR ENCIMA DEL MOLDE DE REFUTACIÓN" in system
    assert _MOLDE_FA not in system
    assert "obran en el expediente: ofrécelos y exige" not in system
    assert "exigirle a la entidad que precise" not in _plano(system)
    user = _plano(user)
    assert _CARGA_DE_LA_EPS not in user
    assert "sin aceptar la glosa" not in user
    assert _PRECISE not in user


def test_con_valor_aceptado_el_prompt_sigue_como_hoy(monkeypatch):
    """Lo que escribió el auditor manda (regla del 06-10): sin regla, sin cambios."""
    _r, recibido = _motor(monkeypatch, GLOSA_N19, [NO_NIEGA_N19], valor_aceptado="228800")
    system, user = recibido[0]
    assert "LA ENTIDAD PRECISA UNA DIFERENCIA DE CANTIDADES" not in system
    assert _MOLDE_FA in system
    assert _CARGA_DE_LA_EPS in _plano(user)


def test_n23_el_prompt_ofrece_la_epicrisis_por_su_nombre(monkeypatch):
    _r, recibido = _motor(monkeypatch, GLOSA_N23, [ESCRITO_SO])
    system, user = recibido[0]
    user = _plano(user)
    assert "La entidad ya precisó «EPICRISIS DE LA ESTANCIA»" in user
    assert _PRECISE not in user
    assert "la entidad ya precisó el documento que echa de menos" in system
    assert "exigirle a la entidad que precise" not in _plano(system)


def test_n19_3_pide_el_segundo_intento(monkeypatch):
    """El escrito real de N19-3 ya no pasa: se le pide a la IA no negarla."""
    r, recibido = _motor(monkeypatch, GLOSA_N19, [N19_3_REAL, NO_NIEGA_N19])
    assert len(recibido) >= 2
    _system, user_retry = recibido[1]
    assert "El escrito niega la diferencia de cantidades que precisa la entidad" in user_retry
    assert "Niega la diferencia de cantidades" not in " ".join(r.motivos_bloqueo or [])


def test_n19_3_si_insiste_queda_no_listo(monkeypatch):
    r, _ = _motor(monkeypatch, GLOSA_N19, [N19_3_REAL])
    assert r.bloqueado_para_radicar
    assert (
        "Niega la diferencia de cantidades que precisa la entidad sin un registro que lo pruebe"
        in (r.motivos_bloqueo or [])
    )


# ── 6. La sección adicional del multicódigo ──────────────────────────────


def _seccion(monkeypatch, codigo: str, principal: str, codigos: list[str], glosa: str, **kw):
    """Arma la sección de una causal adicional; devuelve (system, user)."""
    import app.services.glosa_service as gs
    import app.services.multi_codigo as mc
    import app.services.soportes_autodiscovery_service as sas
    from app.services.quality_gate.orchestrator import QualityGateResult

    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    monkeypatch.setattr(mc, "registrar_estadistica_qg", lambda r: None)
    pedidos: list[tuple[str, str]] = []

    async def fake_qg(**kwargs):
        pedidos.append((kwargs["system_prompt"], kwargs["user_prompt"]))
        return QualityGateResult(estado="APROBADO", dictamen_final=NO_NIEGA_N19, score_final=90)

    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    asyncio.run(
        mc._generar_seccion_codigo(
            servicio=None,
            codigo=codigo,
            codigo_principal=principal,
            todos_los_codigos=codigos,
            texto_glosa=glosa.upper(),
            eps="FAMISANAR EPS",
            valor_objetado="$ 250.000",
            contexto_pdf="",
            numero_factura="HUS0000999919",
            numero_radicado=None,
            dias_habiles=0,
            es_extemporanea=False,
            es_ratificacion=False,
            tono="conciliador",
            proveedores_disponibles={"groq"},
            **kw,
        )
    )
    return pedidos[0]


def test_n24_la_seccion_recibe_su_cups(monkeypatch):
    """EF-14: el SO0801 de N24 decía «NO hay CUPS confiable»."""
    _system, user = _seccion(monkeypatch, "SO0801", "SO0101", ["SO0101", "SO0801"], GLOSA_N24)
    assert "• CUPS              : 871121" in user
    assert "NO hay CUPS confiable" not in user


def test_con_el_cups_antes_del_codigo_la_seccion_no_toma_el_del_renglon_siguiente(monkeypatch):
    """Control (la guarda del #942): el pedazo del SO0801 termina con el CUPS del
    renglón del TA0801; ese no es el suyo."""
    glosa = (
        "882298 ECOGRAFIA DE ABDOMEN VALOR FACTURADO $ 100.000 - SO0801 - NO SE ADJUNTA "
        "LECTURA - Valor objetado: $ 50.000\n871121 RADIOGRAFIA DE TORAX VALOR FACTURADO "
        "$ 40.000 - TA0801 - DIFERENCIA EN TARIFA - Valor objetado: $ 20.000\nTOTAL OBJETADO "
        "$ 70.000"
    )
    _system, user = _seccion(monkeypatch, "SO0801", "TA0801", ["SO0801", "TA0801"], glosa)
    assert "• CUPS              : 871121" not in user


def test_n24_la_seccion_ofrece_la_lectura_por_su_nombre(monkeypatch):
    """BB-4: N24-1 escribió «LA ENTIDAD RECLAMA UN SOPORTE QUE NO HA ESPECIFICADO»."""
    system, user = _seccion(monkeypatch, "SO0801", "SO0101", ["SO0101", "SO0801"], GLOSA_N24)
    user = _plano(user)
    assert "La entidad ya precisó «LECTURA DE LA RADIOGRAFIA DE TORAX»" in user
    assert _PRECISE not in user
    # La de la otra causal no se cuela en esta sección.
    assert "EPICRISIS DE LA ESTANCIA»: no le pidas" not in user
    assert "la entidad ya precisó el documento que echa de menos" in system


def test_la_seccion_del_cobro_doble_no_carga_la_prueba(monkeypatch):
    glosa = (
        "SO0101 - NO SE EVIDENCIA EPICRISIS - CUPS 129A02 - INTERNACION GENERAL - Valor "
        "objetado: $ 200.000. FA0201 - SE FACTURAN DOS CONSULTAS DE CONTROL EL MISMO DIA Y SOLO "
        "HAY UNA NOTA DE EVOLUCION - CUPS 890302 - Valor objetado: $ 52.000"
    )
    system, user = _seccion(
        monkeypatch, "FA0201", "SO0101", ["SO0101", "FA0201"], glosa, con_regla_del_auditor=True
    )
    assert "LA ENTIDAD PRECISA UN COBRO DOBLE" in system
    assert _MOLDE_FA not in system
    assert _CARGA_DE_LA_EPS not in _plano(user)
    assert "sin aceptar la glosa" not in _plano(user)
    # Con «Valor aceptado» (sin la regla), como hoy.
    system, user = _seccion(monkeypatch, "FA0201", "SO0101", ["SO0101", "FA0201"], glosa)
    assert "LA ENTIDAD PRECISA UN COBRO DOBLE" not in system
    assert _MOLDE_FA in system
    assert _CARGA_DE_LA_EPS in _plano(user)
