"""Lo que mostró la batería 1775d4c6 (código del #941, 09-10-2026).

NO LISTO subió de 4 a 9. No empeoró la IA: el freno de soportes nuevo empezó a
ver lo que antes salía LISTO. Pero al revisar los prompts de verdad (armados con
el código del motor, sin llamar a la IA) aparecieron causas del propio motor:

- «RESOLUCIÓN 3047 DE 2008:» se volvía un segundo código de glosa, «DE2008»
  (N13, y desde el 30-09 también B13 y B15 de la primera batería).
- En N24 el bloque 1 le decía a la IA «CUPS: 871121 ← USA ESTE CÓDIGO» para la
  internación del SO0101: era el CUPS de la radiografía del SO0801.
- Con el aviso «ESTA FACTURA NO TIENE SOPORTES A LA VISTA» puesto, el mismo
  prompt le mandaba escribir que la historia clínica «reposa en el archivo
  institucional» y le mostraba un ejemplo del banco que decía «EN EL EXPEDIENTE…
  SE ENCUENTRA LA TOTALIDAD DEL REGISTRO CLÍNICO». N13-2 lo escribió dos veces.
- El detector no veía «SE ENCUENTRAN EN EL EXPEDIENTE» ni «CUENTA CON LA
  EPICRISIS… EN EL EXPEDIENTE» (N08-3, N24-1, N24-2).
- La negación del cobro doble y de la diferencia de cantidades dejaba el escrito
  NO LISTO al final, pero nadie se lo pedía corregir a la IA, y el encabezado de
  Groq la empujaba a negar (N19-2, N19-3).
- Las causales adicionales de un multicódigo no tenían segundo intento (N24).

Las glosas son las de la batería, inventadas, sin pacientes reales.
"""

from __future__ import annotations

import asyncio

import pytest

GLOSA_N13 = (
    "SO0101 - Ausencia o inconsistencia en la epicrisis que soporta la estancia u observación "
    "de urgencias - SE GLOSA POR NO CUMPLIR EL ANEXO TECNICO 5 DE LA RESOLUCION 3047 DE 2008: "
    "NO SE APORTA HOJA DE ATENCION DE URGENCIAS - CUPS 129A02 - INTERNACION GENERAL - Valor "
    "objetado: $ 286.000"
)
GLOSA_N24 = (
    "SO0101 - NO SE EVIDENCIA EPICRISIS DE LA ESTANCIA - CUPS 129A02 - INTERNACION GENERAL - "
    "Valor objetado: $ 200.000. SO0801 - NO SE ADJUNTA LECTURA DE LA RADIOGRAFIA DE TORAX - "
    "CUPS 871121 - RADIOGRAFIA DE TORAX - Valor objetado: $ 50.000"
)
GLOSA_N19 = (
    "FA0101 - Estancia u observación de urgencias: el cargo relacionado en los soportes "
    "presenta diferencia con las cantidades facturadas - SE FACTURAN 5 DIAS DE INTERNACION Y LA "
    "EPICRISIS REGISTRA EGRESO AL TERCER DIA - CUPS 129A02 - INTERNACION GENERAL - Valor "
    "objetado: $ 572.000"
)
GLOSA_COBRO_DOBLE = (
    "FA0201 - SE FACTURAN DOS CONSULTAS DE CONTROL POR ESPECIALISTA EL MISMO DIA CON EL MISMO "
    "PROFESIONAL Y SOLO HAY UNA NOTA DE EVOLUCION - CUPS 890302 - Valor objetado: $ 52.000"
)
# N19-3, tal cual: el molde de Groq («LA AFIRMACIÓN DE LA AUDITORÍA DE QUE…»).
NIEGA_N19 = (
    "ESE HUS NO ACEPTA LA GLOSA FA0101 POR CONCEPTO DE DIFERENCIA EN CANTIDADES. LA AFIRMACIÓN "
    "DE LA AUDITORÍA DE QUE EL CARGO RELACIONADO EN LOS SOPORTES PRESENTA DIFERENCIA CON LAS "
    "CANTIDADES FACTURADAS NO SE AJUSTA A LOS REQUISITOS LEGALMENTE ESTABLECIDOS. SE SOLICITA EL "
    "LEVANTAMIENTO DE LA GLOSA."
)
# Un escrito de largo normal: uno de dos renglones el motor lo toma por vacío.
ESCRITO_SO = (
    "ESE HUS NO ACEPTA LA GLOSA SO0101 POR CONCEPTO DE SOPORTES DE LA ESTANCIA. LA ENTIDAD NO "
    "PRECISA QUÉ DOCUMENTO NI QUÉ FOLIO ECHA DE MENOS, Y LA CAUSAL DEBE SER ESPECÍFICA SEGÚN EL "
    "MANUAL ÚNICO DE GLOSAS. EL HOSPITAL OFRECE LA EPICRISIS Y LA HOJA DE ATENCIÓN DE URGENCIAS "
    "QUE LA ENTIDAD ECHA DE MENOS, Y LE EXIGE PRECISAR CUÁL FALTA. SE SOLICITA EL LEVANTAMIENTO "
    "DE LA GLOSA."
)
NO_NIEGA_N19 = (
    "ESE HUS NO ACEPTA LA GLOSA FA0101 DE PLANO. EL HOSPITAL VERIFICARÁ EL REGISTRO DEL "
    "SERVICIO Y, SI SE CONFIRMA LA DIFERENCIA, RECONOCE ESE VALOR. SE SOLICITA A LA ENTIDAD "
    "PRECISAR EL SOPORTE Y EL LEVANTAMIENTO DE LA GLOSA EN LO QUE NO CORRESPONDA."
)


# ── 1. «DE 2008» no es un código de glosa ────────────────────────────────


class TestElAnioDeLaNormaNoEsUnCodigo:
    @pytest.mark.parametrize(
        "glosa",
        [
            GLOSA_N13,
            "TA0201 - DIFERENCIA EN TARIFA - SEGÚN LA RESOLUCIÓN 2284 DE 2024 - X - CUPS 890201",
            "SO0201 - FALTA EL SOPORTE SEGÚN LA RESOLUCIÓN 3047 DE 2008: ANEXO 5",
        ],
    )
    def test_n13_b13_b15(self, glosa):
        from app.services.glosa_service import codigos_de_glosa
        from app.services.reglas_casos_fno import limpiar_ruido_glosa

        codigos = codigos_de_glosa(limpiar_ruido_glosa(glosa.upper()))
        assert not any(c.startswith("DE20") for c in codigos), codigos

    @pytest.mark.parametrize(
        "glosa, codigo",
        [
            ("TA 08 01 - TARIFA", "TA0801"),  # B26, aprobado el 30-09
            ("TA 0801: TARIFA", "TA0801"),
            ("DE 50 01 - FACTURA DEVUELTA", "DE5001"),
            ("DE 1601 - FACTURA DEVUELTA", "DE1601"),
        ],
    )
    def test_el_codigo_con_espacios_se_sigue_juntando(self, glosa, codigo):
        from app.services.glosa_service import codigos_de_glosa
        from app.services.reglas_casos_fno import limpiar_ruido_glosa

        assert codigos_de_glosa(limpiar_ruido_glosa(glosa)) == [codigo]


# ── 2. El detector de soportes afirmados ─────────────────────────────────


class TestElDetectorDeSoportes:
    @pytest.mark.parametrize(
        "frase",
        [
            # N08-3
            "Y LOS SOPORTES REQUERIDOS SE ENCUENTRAN EN EL EXPEDIENTE INSTITUCIONAL.",
            # N24-2
            "LA HISTORIA CLÍNICA ES DOCUMENTO DE PLENA PRUEBA, Y SE ENCUENTRA EN EL EXPEDIENTE "
            "INSTITUCIONAL.",
            # N24-1
            "EL SERVICIO, POR VALOR OBJETADO $200.000, CUENTA CON LA EPICRISIS Y EL CONJUNTO DE "
            "DOCUMENTOS REQUERIDOS EN EL EXPEDIENTE.",
            # N18-3 (batería 71cab92a)
            "SIEMPRE QUE EXISTA EVIDENCIA DOCUMENTAL, LA CUAL SE ENCUENTRA EN EL EXPEDIENTE.",
            # El ejemplo SO del banco del prompt
            "TODA VEZ QUE EN EL EXPEDIENTE ENVIADO Y AVALADO MEDIANTE EL CÓDIGO ÚNICO DE "
            "VALIDACIÓN (CUV) SE ENCUENTRA LA TOTALIDAD DEL REGISTRO CLÍNICO.",
            "EL COMPENDIO DOCUMENTAL APORTADO INCLUYE DIAGNÓSTICOS.",
        ],
    )
    def test_lo_que_salio_listo(self, frase):
        from app.services.few_shot_gold import afirma_soportes

        assert afirma_soportes(frase)

    @pytest.mark.parametrize(
        "frase",
        [
            "LA ENTIDAD AFIRMA QUE LA EPICRISIS NO SE ENCUENTRA EN EL EXPEDIENTE.",
            "LA EPS ALEGA QUE LA HOJA DE ATENCIÓN NO ESTÁ EN EL EXPEDIENTE.",
            "EN EL EXPEDIENTE QUE RECIBIÓ LA EPS NO SE ENCUENTRA LA HOJA, SEGÚN ELLA.",
            "EL HOSPITAL OFRECE LA EPICRISIS Y EXIGE A LA ENTIDAD QUE PRECISE CUÁL ECHA DE MENOS.",
            "LA VALIDACIÓN DEL MINISTERIO (CUV) ACREDITA LA RECEPCIÓN DEL EXPEDIENTE.",
            NO_NIEGA_N19,
        ],
    )
    def test_negar_pedir_u_ofrecer_no_es_afirmar(self, frase):
        from app.services.few_shot_gold import afirma_soportes

        assert not afirma_soportes(frase)


# ── 3. El prompt ya no manda afirmar soportes que nadie leyó ─────────────


class TestElPromptSinSoportes:
    def test_el_banco_no_sirve_el_ejemplo_que_los_afirma(self):
        from app.services.banco_respuestas_hus import bloque_banco_respuestas

        con = bloque_banco_respuestas("SO0101")
        sin = bloque_banco_respuestas("SO0101", sin_soportes=True)
        assert "SE ENCUENTRA LA TOTALIDAD DEL REGISTRO CLÍNICO" in con
        assert "SE ENCUENTRA LA TOTALIDAD DEL REGISTRO CLÍNICO" not in sin
        assert "RESPUESTAS DE REFERENCIA" in sin  # las demás siguen

    def test_la_regla_3_del_aviso_de_expediente(self):
        from app.services.glosa_ia_prompts import build_user_prompt

        sin = build_user_prompt(
            texto_glosa=GLOSA_N13.upper(), contexto_pdf="", codigo="SO0101", eps="NUEVA EPS"
        )
        assert "REGLAS PARA ESTE DICTAMEN" in sin
        assert "reposa en el archivo" not in sin
        assert "reposan en el archivo" not in sin
        assert "SE ENCUENTRA LA TOTALIDAD DEL REGISTRO CLÍNICO" not in sin
        assert "exige a la entidad que precise cuál echa de menos" in sin

    def test_con_soportes_la_regla_3_sigue_igual(self):
        from app.services.glosa_ia_prompts import build_user_prompt

        con = build_user_prompt(
            texto_glosa=GLOSA_N13.upper(),
            contexto_pdf="═══ DOCUMENTO: EPICRISIS.PDF ═══\nEGRESO EL 12-09-2026.",
            codigo="SO0101",
            eps="NUEVA EPS",
        )
        assert "reposa en el archivo\n     institucional a disposición de la entidad" in con

    def test_las_reglas_del_system_prompt(self):
        from app.services.glosa_ia_prompts import (
            FALLBACK_SIN_SOPORTES,
            SYSTEM_BASE,
            SYSTEM_SO,
        )

        assert "escribe que los soportes obran en el expediente institucional" not in SYSTEM_BASE
        assert "la historia clínica reposa en el archivo institucional" not in SYSTEM_BASE
        assert "Los soportes exigidos (historia clínica, RIPS, órdenes) obran" not in SYSTEM_SO
        assert "reposan en el archivo institucional" not in FALLBACK_SIN_SOPORTES
        assert "exige a la entidad que precise cuál echa de menos" in FALLBACK_SIN_SOPORTES

    def test_el_encabezado_de_groq_cede_ante_la_regla_del_caso(self):
        import inspect
        import re

        import app.services.glosa_service as gs

        fuente = inspect.getsource(gs)
        inicio = fuente.index("_ANTI_COPIA_PREFIX = (")
        prefijo = fuente[inicio : fuente.index("system_reforzado =", inicio)]
        prefijo = re.sub(r'"\s*\n\s*(?:#[^\n]*\n\s*)*f?"', "", prefijo)
        # 13-10-2026 (revisión en contra de la batería 9c39ebc3, R1-16): con el
        # rótulo entero; «REGLA DE ESTE CASO» a secas es también el del aviso sin
        # soportes y el del inventario de soportes.
        assert (
            "Si el caso trae la 'REGLA DE ESTE CASO, POR ENCIMA DEL MOLDE DE REFUTACIÓN' "
            "(cobro doble o diferencia de cantidades), esa manda sobre este molde." in prefijo
        )


# ── 4. La regla del caso: cobro doble y cantidades ───────────────────────


class TestLaReglaDelCaso:
    def test_cantidades_con_las_cifras_de_la_glosa(self):
        from app.services.glosa_service import regla_del_caso_que_decide_el_auditor

        regla = regla_del_caso_que_decide_el_auditor(GLOSA_N19, "FA0101")
        assert "«SE FACTURAN 5 DIAS DE INTERNACION»" in regla
        assert "«LA EPICRISIS REGISTRA EGRESO AL TERCER DIA»" in regla
        assert "REGLA DE ESTE CASO" in regla
        assert "y lo pondrá a disposición de la entidad en la mesa de conciliación" in regla

    def test_cobro_doble_con_la_formula_del_30_09(self):
        from app.services.glosa_service import regla_del_caso_que_decide_el_auditor

        regla = regla_del_caso_que_decide_el_auditor(GLOSA_COBRO_DOBLE, "FA0201")
        # 13-10-2026 (batería 9c39ebc3, EF-7): son dos consultas, no dos estudios.
        assert "verificará el registro de cada consulta" in regla
        assert "y lo pondrá a disposición de la entidad en la mesa de conciliación" in regla

    def test_las_demas_glosas_no_la_llevan(self):
        from app.services.glosa_service import regla_del_caso_que_decide_el_auditor

        assert regla_del_caso_que_decide_el_auditor(GLOSA_N13, "SO0101") == ""


# ── 5. El motor completo, con la IA falsa ────────────────────────────────


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


class _ConSoportes:
    """El servidor de radicación conoce la epicrisis de la factura (su texto no se leyó)."""

    def lookup(self, factura, auto_rebuild=True):
        return [{"nombre_archivo": "EPICRISIS_HUS0000999916.pdf", "tipo": "epicrisis"}]

    def stats(self):
        return {}


class _IndiceArmandose:
    """El índice se está reconstruyendo: «todavía no sé», no hay aviso."""

    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {"construyendo": True}


def _motor(
    monkeypatch,
    glosa: str,
    respuestas: list[str],
    valor_aceptado: str = "0",
    indice=None,
    gold: list[str] | None = None,
):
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
    pedidos_gold: list[dict] = []

    def _gold(*a, **k):
        pedidos_gold.append(k)
        return list(gold or [])

    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", _gold)
    monkeypatch.setattr(sas, "get_indexer", lambda: indice or _SinExpediente())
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
        numero_factura="HUS0000999916",
    )
    r = asyncio.run(gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={}))
    _motor.pedidos_gold = pedidos_gold
    return r, recibido


def test_n24_el_principal_recibe_su_propio_cups(monkeypatch):
    _r, recibido = _motor(
        monkeypatch,
        GLOSA_N24,
        [ESCRITO_SO],
    )
    _system, user = recibido[0]
    assert "• CUPS              : 129A02" in user
    assert "• CUPS              : 871121" not in user


def test_n13_un_solo_codigo_en_el_papel(monkeypatch):
    r, _ = _motor(
        monkeypatch,
        GLOSA_N13,
        [ESCRITO_SO],
    )
    assert "DE2008" not in r.dictamen


def test_n19_la_ia_recibe_la_regla_del_caso(monkeypatch):
    _r, recibido = _motor(monkeypatch, GLOSA_N19, [NO_NIEGA_N19])
    system, _user = recibido[0]
    assert "LA ENTIDAD PRECISA UNA DIFERENCIA DE CANTIDADES" in system
    assert "«SE FACTURAN 5 DIAS DE INTERNACION»" in system


def test_n19_el_segundo_intento_pide_no_negar_la_diferencia(monkeypatch):
    r, recibido = _motor(monkeypatch, GLOSA_N19, [NIEGA_N19, NO_NIEGA_N19])
    assert len(recibido) >= 2
    _system, user_retry = recibido[1]
    assert "El escrito niega la diferencia de cantidades que precisa la entidad" in user_retry
    assert "y lo pondrá a disposición de la entidad en la mesa de conciliación" in user_retry
    # Se quedó con la segunda, que ya no niega: REVISAR y sin el NO LISTO.
    assert r.accion_ia == "REVISAR"
    assert "Niega la diferencia de cantidades" not in " ".join(r.motivos_bloqueo or [])


def test_lo_que_escribio_el_auditor_manda_tambien_en_el_segundo_intento(monkeypatch):
    """Con «Valor aceptado» la regla del 06-10 manda: ni regla del caso ni
    segundo intento por la negación."""
    _r, recibido = _motor(monkeypatch, GLOSA_N19, [NIEGA_N19], valor_aceptado="228800")
    for system, user in recibido:
        assert "LA ENTIDAD PRECISA UNA DIFERENCIA DE CANTIDADES" not in system
        assert "El escrito niega la diferencia de cantidades" not in user


# ── 6. Las causales adicionales del multicódigo también tienen segundo intento ──


def test_n24_la_seccion_adicional_pide_quitar_la_afirmacion(monkeypatch):
    import app.services.glosa_service as gs
    import app.services.multi_codigo as mc
    import app.services.soportes_autodiscovery_service as sas
    from app.services.quality_gate.orchestrator import QualityGateResult

    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    monkeypatch.setattr(mc, "registrar_estadistica_qg", lambda r: None)
    pedidos: list[str] = []
    escritos = [
        # N24-1, la sección del SO0801
        "ESE HUS NO ACEPTA LA GLOSA SO0801, DADO QUE EL PROCEDIMIENTO HA SIDO RESPALDADO POR EL "
        "INFORME DE RADIOLOGÍA INTEGRADO EN EL EXPEDIENTE INSTITUCIONAL. SE SOLICITA EL "
        "LEVANTAMIENTO DE LA GLOSA.",
        "ESE HUS NO ACEPTA LA GLOSA SO0801. LA ENTIDAD NO PRECISA QUÉ FOLIO ECHA DE MENOS; EL "
        "HOSPITAL OFRECE LA LECTURA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.",
    ]

    async def fake_qg(**kwargs):
        pedidos.append(kwargs["user_prompt"])
        return QualityGateResult(
            estado="APROBADO", dictamen_final=escritos[len(pedidos) - 1], score_final=90
        )

    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    html = asyncio.run(
        mc._generar_seccion_codigo(
            servicio=None,
            codigo="SO0801",
            codigo_principal="SO0101",
            todos_los_codigos=["SO0101", "SO0801"],
            texto_glosa=GLOSA_N24.upper(),
            eps="FAMISANAR EPS",
            valor_objetado="$ 200.000",
            contexto_pdf="",
            numero_factura="HUS0000999917",
            numero_radicado=None,
            dias_habiles=0,
            es_extemporanea=False,
            es_ratificacion=False,
            tono="conciliador",
            proveedores_disponibles={"groq"},
        )
    )
    assert len(pedidos) == 2
    assert "nadie lo ha visto" in pedidos[1]
    assert "INTEGRADO EN EL EXPEDIENTE" not in html
    assert "EL HOSPITAL OFRECE LA LECTURA" in html


def test_con_soportes_la_seccion_no_se_vuelve_a_pedir(monkeypatch):
    import app.services.glosa_service as gs
    import app.services.multi_codigo as mc
    from app.services.quality_gate.orchestrator import QualityGateResult

    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    monkeypatch.setattr(mc, "registrar_estadistica_qg", lambda r: None)
    pedidos: list[str] = []

    async def fake_qg(**kwargs):
        pedidos.append(kwargs["user_prompt"])
        return QualityGateResult(
            estado="APROBADO",
            dictamen_final="LA LECTURA SE ENCUENTRA EN EL EXPEDIENTE, FOLIO 3.",
            score_final=90,
        )

    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    asyncio.run(
        mc._generar_seccion_codigo(
            servicio=None,
            codigo="SO0801",
            codigo_principal="SO0101",
            todos_los_codigos=["SO0101", "SO0801"],
            texto_glosa=GLOSA_N24.upper(),
            eps="FAMISANAR EPS",
            valor_objetado="$ 200.000",
            contexto_pdf="═══ DOCUMENTO: LECTURA_RX.PDF ═══\nFOLIO 3: TÓRAX SIN HALLAZGOS.",
            numero_factura="HUS0000999917",
            numero_radicado=None,
            dias_habiles=0,
            es_extemporanea=False,
            es_ratificacion=False,
            tono="conciliador",
            proveedores_disponibles={"groq"},
        )
    )
    assert len(pedidos) == 1


# ── 7. Lo que encontró la revisión en contra (09-10) ─────────────────────


def test_cups_en_tabla_antes_del_codigo_sigue_como_antes(monkeypatch):
    """El pedazo del SO0801 arranca en el código y termina con el CUPS del
    renglón siguiente: sin un renglón propio, el CUPS sale de la glosa entera."""
    glosa = (
        "882298 ECOGRAFIA DE ABDOMEN VALOR FACTURADO $ 100.000 - SO0801 - NO SE ADJUNTA "
        "LECTURA - Valor objetado: $ 50.000\n871121 RADIOGRAFIA DE TORAX VALOR FACTURADO "
        "$ 40.000 - TA0801 - DIFERENCIA EN TARIFA - Valor objetado: $ 20.000\nTOTAL OBJETADO "
        "$ 70.000"
    )
    _r, recibido = _motor(monkeypatch, glosa, [ESCRITO_SO])
    _system, user = recibido[0]
    assert "• CUPS              : 882298" in user


def test_el_cobro_doble_de_otra_causal_va_en_la_seccion_de_esa_otra(monkeypatch):
    """Con SO0101 y FA0201 en la misma glosa, el SO0101 no recibe la regla del
    cobro doble: «reconoce ese valor» serían sus $ 200.000."""
    glosa = (
        "SO0101 - NO SE EVIDENCIA EPICRISIS DE LA ESTANCIA - CUPS 129A02 - INTERNACION GENERAL "
        "- Valor objetado: $ 200.000. FA0201 - SE FACTURAN DOS CONSULTAS DE CONTROL EL MISMO "
        "DIA Y SOLO HAY UNA NOTA DE EVOLUCION - CUPS 890302 - Valor objetado: $ 52.000"
    )
    _r, recibido = _motor(monkeypatch, glosa, [ESCRITO_SO])
    system, _user = recibido[0]
    assert "LA ENTIDAD PRECISA UN COBRO DOBLE" not in system


def test_la_seccion_del_cobro_doble_recibe_la_regla(monkeypatch):
    import app.services.glosa_service as gs
    import app.services.multi_codigo as mc
    import app.services.soportes_autodiscovery_service as sas
    from app.services.quality_gate.orchestrator import QualityGateResult

    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    monkeypatch.setattr(mc, "registrar_estadistica_qg", lambda r: None)
    systems: list[str] = []

    async def fake_qg(**kwargs):
        systems.append(kwargs["system_prompt"])
        return QualityGateResult(estado="APROBADO", dictamen_final=NO_NIEGA_N19, score_final=90)

    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    glosa = (
        "SO0101 - NO SE EVIDENCIA EPICRISIS - CUPS 129A02 - INTERNACION GENERAL - Valor "
        "objetado: $ 200.000. FA0201 - SE FACTURAN DOS CONSULTAS DE CONTROL EL MISMO DIA Y SOLO "
        "HAY UNA NOTA DE EVOLUCION - CUPS 890302 - Valor objetado: $ 52.000"
    ).upper()
    kwargs = dict(
        servicio=None,
        codigo="FA0201",
        codigo_principal="SO0101",
        todos_los_codigos=["SO0101", "FA0201"],
        texto_glosa=glosa,
        eps="NUEVA EPS",
        valor_objetado="$ 252.000",
        contexto_pdf="",
        numero_factura="HUS0000999917",
        numero_radicado=None,
        dias_habiles=0,
        es_extemporanea=False,
        es_ratificacion=False,
        tono="conciliador",
        proveedores_disponibles={"groq"},
    )
    asyncio.run(mc._generar_seccion_codigo(**kwargs, con_regla_del_auditor=True))
    assert "LA ENTIDAD PRECISA UN COBRO DOBLE" in systems[-1]
    # Con «Valor aceptado» (lo que escribió el auditor), sin la regla.
    asyncio.run(mc._generar_seccion_codigo(**kwargs))
    assert "LA ENTIDAD PRECISA UN COBRO DOBLE" not in systems[-1]


@pytest.mark.parametrize(
    "frase",
    [
        # La fórmula aprobada, dicha con otras palabras: es una condición.
        "EL HOSPITAL VERIFICARÁ SI EL REGISTRO DEL SERVICIO ESTÁ EN EL EXPEDIENTE Y, SI SE "
        "CONFIRMA LA DIFERENCIA, RECONOCE ESE VALOR.",
        "EL HOSPITAL VERIFICARÁ EN EL EXPEDIENTE SI CONSTA EL REGISTRO DEL SERVICIO.",
        "SI LA EPICRISIS SE ENCUENTRA EN EL EXPEDIENTE, LA REMITIRÁ.",
        # No son soportes del caso.
        "EL MEDICAMENTO CUENTA CON EL REGISTRO SANITARIO INVIMA.",
        "LA TARIFA CUENTA CON EL SOPORTE CONTRACTUAL DEL ANEXO.",
        "EL CUPS CUENTA CON LA DESCRIPCIÓN DEL MANUAL.",
        "LA OBJECIÓN CARECE DE SOPORTE DOCUMENTAL APORTADO POR LA ENTIDAD.",
    ],
)
def test_lo_que_el_freno_no_debe_tomar_por_afirmacion(frase):
    from app.services.few_shot_gold import afirma_soportes

    assert not afirma_soportes(frase)


def test_con_el_indice_armandose_tampoco_van_ejemplos_que_afirman(monkeypatch):
    """Sin el aviso («todavía no sé») pero sin un solo soporte leído ni conocido,
    los ejemplos del banco del gestor se piden sin los que afirman soportes."""
    _motor(monkeypatch, GLOSA_N13, [ESCRITO_SO], indice=_IndiceArmandose())
    assert _motor.pedidos_gold and all(k.get("sin_soportes") for k in _motor.pedidos_gold)


def test_con_el_archivo_en_el_servidor_nombrarlo_no_es_afirmar_sin_probar(monkeypatch):
    """Cargue masivo o respuesta automática: el texto no se leyó, pero el servidor
    tiene la epicrisis y el motor le pide a la IA nombrarla. Ese escrito no queda
    «AFIRMA SIN PROBAR», y el prompt no le dice que no tiene soportes."""
    escrito = (
        "ESE HUS NO ACEPTA LA GLOSA SO0101 POR CONCEPTO DE SOPORTES DE LA ESTANCIA. LA "
        "EPICRISIS DE LA ESTANCIA SE ENCUENTRA EN EL EXPEDIENTE RADICADO, ARCHIVO "
        "«EPICRISIS_HUS0000999916.PDF», Y LA ENTIDAD NO PRECISA QUÉ FOLIO ECHA DE MENOS. LA "
        "CAUSAL DEBE SER ESPECÍFICA SEGÚN EL MANUAL ÚNICO DE GLOSAS. SE SOLICITA EL "
        "LEVANTAMIENTO DE LA GLOSA."
    )
    glosa = (
        "SO0101 - NO SE EVIDENCIA EPICRISIS DE LA ESTANCIA - CUPS 129A02 - INTERNACION GENERAL "
        "- Valor objetado: $ 286.000"
    )
    r, recibido = _motor(monkeypatch, glosa, [escrito], indice=_ConSoportes())
    _system, user = recibido[0]
    assert "No tienes ningún soporte de este caso a la vista" not in user
    assert "AFIRMA SIN PROBAR" not in r.dictamen
    assert "Dice que aportó soportes pero no señala ninguno" not in (r.motivos_bloqueo or [])


def test_la_seccion_no_pide_otra_vez_por_lo_que_la_limpieza_corta(monkeypatch):
    """«SE ANEXAN…» después de la petición lo corta la limpieza: no vale otra
    llamada a la IA."""
    import app.services.glosa_service as gs
    import app.services.multi_codigo as mc
    import app.services.soportes_autodiscovery_service as sas
    from app.services.quality_gate.orchestrator import QualityGateResult

    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    monkeypatch.setattr(mc, "registrar_estadistica_qg", lambda r: None)
    pedidos: list[str] = []

    async def fake_qg(**kwargs):
        pedidos.append(kwargs["user_prompt"])
        return QualityGateResult(
            estado="APROBADO",
            dictamen_final=(
                "ESE HUS NO ACEPTA LA GLOSA SO0801. LA ENTIDAD NO PRECISA QUÉ FOLIO ECHA DE "
                "MENOS. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA. SE ANEXAN: LECTURA DE LA "
                "RADIOGRAFÍA."
            ),
            score_final=90,
        )

    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    asyncio.run(
        mc._generar_seccion_codigo(
            servicio=None,
            codigo="SO0801",
            codigo_principal="SO0101",
            todos_los_codigos=["SO0101", "SO0801"],
            texto_glosa=GLOSA_N24.upper(),
            eps="FAMISANAR EPS",
            valor_objetado="$ 200.000",
            contexto_pdf="",
            numero_factura="HUS0000999917",
            numero_radicado=None,
            dias_habiles=0,
            es_extemporanea=False,
            es_ratificacion=False,
            tono="conciliador",
            proveedores_disponibles={"groq"},
        )
    )
    assert len(pedidos) == 1


def test_la_regla_del_caso_deja_nombrar_el_registro_si_esta_a_la_vista():
    from app.services.glosa_service import regla_del_caso_que_decide_el_auditor

    regla = regla_del_caso_que_decide_el_auditor(GLOSA_N19, "FA0101")
    assert "2. Sin ese registro, escribe que" in regla
    assert "Si lo tienes a la vista, nómbralo con su folio." in regla
