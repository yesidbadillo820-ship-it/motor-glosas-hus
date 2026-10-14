"""Lo que el escrito afirma del RIPS sin haberlo leído (batería 9c39ebc3, 13-10-2026).

En la batería de la IA del 13-10, el caso N14 (glosa SO6101 de FAMISANAR: «EL RIPS
NO CUMPLE LA ESTRUCTURA… EL CAMPO DE FINALIDAD NO CORRESPONDE») se corrió SIN un
solo soporte a la vista, y los escritos salieron LISTO diciendo:

- N14-1: «EL RIPS PRESENTADO CUMPLE CON LA ESTRUCTURA ESTABLECIDA EN LA RESOLUCIÓN
  2275 DE 2023 … Y EL CAMPO DE FINALIDAD CORRESPONDE AL SERVICIO DE CONSULTA DE
  CONTROL POR ESPECIALISTA».
- N14-2: «EL CAMPO DE FINALIDAD REFLEJA CORRECTAMENTE LA NATURALEZA DE LA
  CONSULTA…».

Nadie abrió ese RIPS. El freno de «afirma lo que dice un documento que no se
leyó» (`extractor_folios.afirmaciones_documentales_sin_respaldo`, que da el
hallazgo GRAVE AFIRMACION_SIN_SOPORTE y deja el escrito NO LISTO) solo conocía los
documentos clínicos.

Decisión de Yesid del 13-10-2026 (respuesta 2, «Sí, también el RIPS»): lo que el
escrito afirma del RIPS (campos, estructura, finalidad) sin haberlo leído queda NO
LISTO, igual que con la historia clínica. La salida aprobada el 30-09: ofrecer el
documento sin afirmar su contenido.

Lo que se espera:
1. Esas frases quedan marcadas sin soportes, y el escrito NO LISTO de punta a
   punta; el segundo intento le dice a la IA que ofrezca el RIPS sin decir qué
   contiene.
2. Con el RIPS leído (llega del servidor como «═══ SOPORTE AUTO (RIPS): … ═══») no
   se marca nada. Con otros soportes leídos y el RIPS no, se marca como la
   historia clínica en ese caso: «DICE QUÉ CONTIENE UN DOCUMENTO QUE NO SE APORTÓ».
3. No se marca de más: N14-3 («…CAMPOS DE RIPS, DADO QUE EL PROCEDIMIENTO…
   CORRESPONDE»), lo que repite la glosa, lo negado, el ofrecimiento, lo que dice
   la norma del RIPS y lo que se le pide a la entidad que precise.

Las glosas y los escritos son los de la batería, inventados, sin pacientes reales.
"""

from __future__ import annotations

import asyncio

import pytest

from app.services.citation_verifier import verificar_citas
from app.services.extractor_folios import afirmaciones_documentales_sin_respaldo
from app.services.validador_dictamen import (
    defectos_de_la_revision_de_citas,
    detectar_defectos_criticos,
)

GLOSA_N14 = (
    "SO6101 - Campo(s) de RIPS con inconsistencias respecto a la atención prestada - EL RIPS "
    "NO CUMPLE LA ESTRUCTURA DE LA RESOLUCION 2275 DE 2023, EL CAMPO DE FINALIDAD NO "
    "CORRESPONDE - CUPS 890302 - CONSULTA DE CONTROL POR ESPECIALISTA - Valor objetado: $ 52.000"
)
# Lo que la IA tiene a la vista sin soportes: el texto de la glosa (así lo arma el motor).
SIN_SOPORTES = "\n" + GLOSA_N14.upper()

N14_1 = (
    "ESE HUS NO ACEPTA LA GLOSA SO6101 POR CONCEPTO DE CAMPO(S) DE RIPS CON INCONSISTENCIAS "
    "RESPECTO A LA ATENCIÓN PRESTADA, DADO QUE EL RIPS PRESENTADO CUMPLE CON LA ESTRUCTURA "
    "ESTABLECIDA EN LA RESOLUCIÓN 2275 DE 2023 (VIGENTE PARA SERVICIOS ANTERIORES AL 14 DE MAYO "
    "DE 2026; DESDE ESA FECHA RIGE LA RESOLUCIÓN 948 DE 2026) Y EL CAMPO DE FINALIDAD CORRESPONDE "
    "AL SERVICIO DE CONSULTA DE CONTROL POR ESPECIALISTA FACTURADO CON CUPS 890302, Y EL VALOR "
    "OBJETADO DE $ 52.000 RESULTA LEGÍTIMO SEGÚN LA TARIFA PACTADA. EN VIRTUD DE LO ESTABLECIDO "
    "POR LA LEY 1438/2011, ARTÍCULO 56, QUE REAFIRMA QUE LAS ENTIDADES RESPONSABLES DE PAGO NO "
    "PUEDEN EXIGIR AUDITORÍA PREVIA A LA RADICACIÓN DE LA FACTURA, Y DE LA RESOLUCIÓN 2284/2023 "
    "DEL MINISTERIO DE SALUD Y PROTECCIÓN SOCIAL, QUE DETALLA LAS CAUSALES DE GLOSA TAXATIVAS Y "
    "LIMITA LOS SOPORTES REQUERIBLES A LOS ESTABLECIDOS EN EL ANEXO TÉCNICO 1, ASÍ COMO DE LA "
    "RESOLUCIÓN 1995 DE 1999, ARTÍCULO 1, QUE CONSAGRA LA HISTORIA CLÍNICA COMO DOCUMENTO DE "
    "PLENA PRUEBA MÉDICO-LEGAL. POR LO TANTO, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
N14_2 = (
    "ESE HUS NO ACEPTA LA GLOSA SO6101 POR CONCEPTO DE INCONSISTENCIAS EN LOS CAMPOS DE RIPS, YA "
    "QUE EL RIPS PRESENTADO CUMPLE CON LA ESTRUCTURA ESTABLECIDA EN LA RESOLUCIÓN 2275 DE 2023 "
    "(VIGENTE PARA SERVICIOS ANTERIORES AL 14 DE MAYO DE 2026; DESDE ESA FECHA RIGE LA RESOLUCIÓN "
    "948 DE 2026) Y EL CAMPO DE FINALIDAD REFLEJA CORRECTAMENTE LA NATURALEZA DE LA CONSULTA DE "
    "CONTROL POR ESPECIALISTA FACTURADA CON CUPS 890302. DE CONFORMIDAD CON LA LEY 1438 DE 2011 "
    "ART. 56, LA ENTIDAD NO PUEDE EXIGIR REVISIÓN DE LOS CAMPOS DE RIPS SIN PRUEBA DE "
    "INCONSISTENCIA. ADEMÁS, LA RESOLUCIÓN 2284 DE 2023 ESTABLECE QUE LAS CAUSALES DE GLOSA SON "
    "TAXATIVAS Y QUE LOS CAMPOS DE RIPS DEBEN SER VALIDADOS CONFORME A LA RESOLUCIÓN 2275 DE "
    "2023, LO CUAL SE CUMPLE EN EL PRESENTE REGISTRO. POR ÚLTIMO, LA RESOLUCIÓN 1995 DE 1999, "
    "ART. 1, RECONOCE LA HISTORIA CLÍNICA COMO DOCUMENTO DE PLENA PRUEBA, Y LOS RIPS RADICADOS "
    "SON ADMISIBLES COMO SOPORTE LEGÍTIMO. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
# El falso positivo que encontró el revisor: lo que «corresponde» es el procedimiento.
N14_3 = (
    "ESE HUS NO ACEPTA LA GLOSA SO6101 POR CONCEPTO DE INCONSISTENCIAS EN LOS CAMPOS DE RIPS, "
    "DADO QUE EL PROCEDIMIENTO FACTURADO CON CUPS 890302 CORRESPONDE A UNA CONSULTA DE CONTROL "
    "POR ESPECIALISTA Y EL VALOR OBJETADO DE $ 52.000 SE ENCUENTRA FUNDAMENTADO EN LA TARIFA "
    "PACTADA SOAT UVB VIGENTE -5 % DEL CONTRATO S-13-1-03-1-04958, Y LOS SUPUESTOS DE "
    "INCONSISTENCIA NO SE APLICAN. EN VIRTUD DE LA LEY 1438 DE 2011 ART. 56, QUE ESTABLECE EL "
    "DERECHO DE LOS PRESTADORES A RECHAZAR GLOSAS IMPROCEDENTES, SE SOLICITA EL LEVANTAMIENTO DE "
    "LA GLOSA."
)
# De la batería anterior (1775d4c6) y de N23-3 de la nueva.
N14_3_ANTERIOR = (
    "LA AFIRMACION DE LA AUDITORIA DE QUE EXISTEN INCONSISTENCIAS EN EL RIPS NO SE AJUSTA A LA "
    "REALIDAD DE LOS REGISTROS PRESENTADOS, YA QUE EL ARCHIVO RIPS CONTIENE EL DETALLE DE "
    "CÓDIGOS DE DIAGNÓSTICO Y PROCEDIMIENTO CORRESPONDIENTES, LOS CÓDIGOS DE SERVICIO COINCIDEN "
    "CON EL CUPS FACTURADO, Y LA FECHA DE ATENCIÓN REGISTRADA ES CONSISTENTE CON LA HISTORIA "
    "CLÍNICA DEL PACIENTE."
)
N13_2_ANTERIOR = (
    "ADEMÁS, LA RESOLUCIÓN 1995 DE 1999, ARTÍCULO 3, RECONOCE LA HISTORIA CLÍNICA COMO DOCUMENTO "
    "DE PLENA PRUEBA MÉDICO-LEGAL, Y EL RIPS RADICADO CUMPLE CON LOS REQUISITOS DE SOPORTE DE "
    "FACTURACIÓN SEGÚN LA RESOLUCIÓN 948/2026."
)
N23_3 = (
    "DADO QUE LA ENTIDAD RECLAMA DOCUMENTOS NO ESPECIFICADOS EN EL MANUAL ÚNICO DE GLOSAS Y EL "
    "HOSPITAL PUEDE PROPORCIONAR EL RIPS Y LA FACTURA ELECTRÓNICA QUE ATESTIGUAN LA ESTANCIA, "
    "CONFORME A LO ESTABLECIDO EN LA RESOLUCIÓN 2284/2023."
)

# El RIPS como llega del servidor de radicación: el archivo se llama solo con el
# número de la factura y el motor lo pega como texto (`_extraer_soportes_del_servidor`).
RIPS_LEIDO = (
    "\n\n═══ SOPORTE AUTO (RIPS): HUS9951401000.json ═══\n\n"
    '{"numDocumentoIdObligado": "890000000", "numFactura": "HUS9951401000", "usuarios": '
    '[{"tipoDocumentoIdentificacion": "CC", "consecutivo": 1, "servicios": {"consultas": '
    '[{"codPrestador": "680010000000", "fechaInicioAtencion": "2026-06-10 08:00", '
    '"codConsulta": "890302", "modalidadGrupoServicioTecSal": "01", "grupoServicios": "01", '
    '"finalidadTecnologiaSalud": "16", "causaMotivoAtencion": "38", '
    '"codDiagnosticoPrincipal": "I10X", "tipoDiagnosticoPrincipal": "01", '
    '"vrServicio": 52000, "consecutivo": 1}]}}]}'
)
# Otro soporte leído (la historia clínica), sin el RIPS.
HC_LEIDA = (
    "\n\n═══ SOPORTE AUTO (HEV): HEV_HUS9951401000.pdf ═══\n\n"
    "EVOLUCION MEDICA. CONSULTA DE CONTROL POR ESPECIALISTA EN MEDICINA INTERNA. MOTIVO DE "
    "CONSULTA: CONTROL DE HIPERTENSION ARTERIAL. EXAMEN FISICO: TENSION ARTERIAL 130/80, "
    "FRECUENCIA CARDIACA 72. PLAN: CONTINUAR MANEJO FARMACOLOGICO Y CONTROL EN TRES MESES. "
    "FIRMA DEL ESPECIALISTA TRATANTE."
)


def _xml(argumento: str) -> str:
    return f"<paciente>N/A</paciente><argumento>{argumento}</argumento>"


# ── 1. El detector, sin ningún soporte ────────────────────────────────────


class TestLoQueAfirmaDelRipsSinLeerlo:
    @pytest.mark.parametrize(
        "escrito, pedazo",
        [
            (N14_1, "EL RIPS PRESENTADO CUMPLE"),
            (N14_2, "EL RIPS PRESENTADO CUMPLE"),
            (N14_3_ANTERIOR, "EL ARCHIVO RIPS CONTIENE"),
            (N13_2_ANTERIOR, "EL RIPS RADICADO CUMPLE"),
            # «Que atestiguan» (SOP-4): ofrece el RIPS, pero afirma lo que dice.
            (N23_3, "QUE ATESTIGUAN LA ESTANCIA"),
        ],
    )
    def test_los_escritos_de_la_bateria(self, escrito, pedazo):
        hallazgos = afirmaciones_documentales_sin_respaldo(escrito, SIN_SOPORTES)
        assert hallazgos and any(pedazo in h for h in hallazgos)

    @pytest.mark.parametrize(
        "frase",
        [
            "EL CAMPO DE FINALIDAD CORRESPONDE AL SERVICIO DE CONSULTA DE CONTROL.",
            "EL CAMPO DE FINALIDAD REFLEJA CORRECTAMENTE LA NATURALEZA DE LA CONSULTA.",
            "LA FINALIDAD REGISTRADA EN EL RIPS CORRESPONDE A UNA CONSULTA DE CONTROL.",
            "TAL COMO CONSTA EN EL RIPS, LA CONSULTA FUE DE CONTROL.",
            "SEGÚN EL RIPS RADICADO, LA FINALIDAD ES DE CONTROL.",
            "LOS CAMPOS DEL RIPS ESTÁN CORRECTAMENTE DILIGENCIADOS.",
            "EL REGISTRO INDIVIDUAL DE PRESTACIÓN DE SERVICIOS (RIPS) INCLUYE LA FINALIDAD.",
            "LA ESTRUCTURA DEL RIPS SE AJUSTA A LA RESOLUCIÓN 948 DE 2026.",
            "EL CAMPO DE CAUSA EXTERNA ES CORRECTO.",
            "EN EL RIPS SE REGISTRA LA FINALIDAD DE CONTROL.",
        ],
    )
    def test_las_formas_de_afirmar_lo_que_dice(self, frase):
        assert afirmaciones_documentales_sin_respaldo(frase, SIN_SOPORTES)


# ── 2. Lo que no se marca ─────────────────────────────────────────────────


class TestNoSeMarcaDeMas:
    def test_n14_3_habla_del_procedimiento_no_del_rips(self):
        assert afirmaciones_documentales_sin_respaldo(N14_3, SIN_SOPORTES) == []

    @pytest.mark.parametrize(
        "frase",
        [
            # Lo que dice la glosa, repetido (con su «NO» o copiado tal cual).
            "LA ENTIDAD SEÑALA QUE EL RIPS NO CUMPLE CON LA ESTRUCTURA DE LA RESOLUCIÓN 2275 DE "
            "2023 Y QUE EL CAMPO DE FINALIDAD NO CORRESPONDE.",
            "FRENTE A LA OBJECIÓN DE QUE EL RIPS NO CUMPLE LA ESTRUCTURA DE LA RESOLUCION 2275 DE "
            "2023, EL HOSPITAL NO LA ACEPTA.",
            "LA ENTIDAD ALEGA QUE EL CAMPO DE FINALIDAD CORRESPONDE A UNA CONSULTA DE PRIMERA VEZ.",
            # Negaciones.
            "EL RIPS NO PRESENTA LA INCONSISTENCIA QUE SE ALEGA.",
            "LA ENTIDAD NO DEMUESTRA QUE EL CAMPO DE FINALIDAD NO CORRESPONDA A LA CONSULTA.",
            "NO CONSTA EN EL RIPS NINGÚN ERROR SEÑALADO POR LA ENTIDAD.",
            # El ofrecimiento aprobado.
            "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD EL RIPS DE LA ATENCIÓN PARA SU "
            "VERIFICACIÓN.",
            "SE OFRECE EL RIPS RADICADO PARA QUE LA ENTIDAD VERIFIQUE QUE EL CAMPO DE FINALIDAD "
            "CORRESPONDE AL SERVICIO PRESTADO.",
            "EL HOSPITAL OFRECE LOS DOCUMENTOS QUE ATESTIGUAN LA ATENCIÓN.",
            # Lo que dice la norma del RIPS, sin decir qué dice este RIPS.
            "LA RESOLUCIÓN 948 DE 2026 ESTABLECE QUE EL RIPS CONTIENE LOS DATOS MÍNIMOS DE CADA "
            "ATENCIÓN.",
            "LA RESOLUCIÓN 948/2026 DISPONE QUE EL RIPS ES SOPORTE LEGAL DEL PROCEDIMIENTO.",
            "LOS CAMPOS DE RIPS DEBEN SER VALIDADOS CONFORME A LA RESOLUCIÓN 2275 DE 2023.",
            "CADA CONSULTA DEBE CONTAR CON SU RESPECTIVO REGISTRO EN EL RIPS Y EN LA FACTURA.",
            "LOS RIPS RADICADOS SON ADMISIBLES COMO SOPORTE LEGÍTIMO.",
            # Lo que se le pide a la entidad que precise.
            "LA ENTIDAD DEBE INDICAR CUÁL DE LOS CAMPOS DEL RIPS CONTIENE EL ERROR.",
            "SE SOLICITA A LA ENTIDAD PRECISAR QUÉ CAMPO DEL RIPS NO CORRESPONDE.",
            # El RIPS no es el sujeto.
            "LAS INCONSISTENCIAS EN EL RIPS CORRESPONDEN A UN ERROR DE LECTURA DE LA ENTIDAD.",
            "LA NORMA DE LOS RIPS INCLUYE EL CAMPO DE FINALIDAD.",
            "EL RIPS ES EL SOPORTE QUE ACREDITA LA PRESTACIÓN DEL SERVICIO.",
            # Otras cosas que no son el RIPS.
            "EL CAMPO DE APLICACIÓN DE LA RESOLUCIÓN 2284 INCLUYE A TODAS LAS ENTIDADES.",
            "LA FACTURA ELECTRÓNICA CUMPLE CON EL ARTÍCULO 617 DEL ESTATUTO TRIBUTARIO.",
            "EL PROCEDIMIENTO FACTURADO CORRESPONDE A UNA CONSULTA DE CONTROL.",
        ],
    )
    def test_frases_legitimas(self, frase):
        assert afirmaciones_documentales_sin_respaldo(frase, SIN_SOPORTES) == []

    def test_las_palabras_de_la_glosa_sin_el_no(self):
        """Una glosa que afirma algo del RIPS: repetirla es la palabra de la entidad."""
        glosa = (
            "SO6101 - EL CAMPO DE FINALIDAD REGISTRA CONSULTA DE PRIMERA VEZ Y SE FACTURA CONTROL"
        )
        escrito = (
            "LA ENTIDAD OBJETA QUE EL CAMPO DE FINALIDAD REGISTRA CONSULTA DE PRIMERA VEZ. EL "
            "HOSPITAL PONE A DISPOSICIÓN EL RIPS DE LA ATENCIÓN."
        )
        assert afirmaciones_documentales_sin_respaldo(escrito, "\n" + glosa) == []


# ── 3. Con el RIPS leído no se frena ──────────────────────────────────────


class TestConElRipsLeido:
    def test_el_rips_del_servidor_cuenta_como_leido(self):
        assert afirmaciones_documentales_sin_respaldo(N14_1, RIPS_LEIDO + SIN_SOPORTES) == []

    def test_la_revision_de_citas_no_lo_marca(self):
        r = verificar_citas(N14_1, evidencia=RIPS_LEIDO + SIN_SOPORTES)
        assert not [i for i in r["issues"] if i["tipo"] == "AFIRMACION_SIN_SOPORTE"]

    def test_con_otro_soporte_y_sin_el_rips_si_se_marca(self):
        """Igual que la historia clínica cuando se leyeron otros soportes y ella no:
        «EL DICTAMEN DICE QUÉ CONTIENE UN DOCUMENTO QUE NO SE APORTÓ»."""
        from app.services.glosa_service import _avisos_de_soportes_no_leidos

        cero, faltan = _avisos_de_soportes_no_leidos(N14_1, True, HC_LEIDA, GLOSA_N14.upper())
        assert cero is False
        assert faltan == ["RIPS"]

    def test_con_el_rips_entre_los_soportes_no(self):
        from app.services.glosa_service import _avisos_de_soportes_no_leidos

        _cero, faltan = _avisos_de_soportes_no_leidos(
            N14_1, True, HC_LEIDA + RIPS_LEIDO, GLOSA_N14.upper()
        )
        assert faltan == []

    def test_con_otro_soporte_n14_3_tampoco_se_marca(self):
        from app.services.glosa_service import _avisos_de_soportes_no_leidos

        _cero, faltan = _avisos_de_soportes_no_leidos(N14_3, True, HC_LEIDA, GLOSA_N14.upper())
        assert faltan == []


# ── 4. Lo que dicen la revisión de citas y el segundo intento ─────────────


class TestLoQueSeLeDice:
    def test_la_revision_de_citas_lo_da_como_grave_y_nombra_el_rips(self):
        r = verificar_citas(N14_1, evidencia=SIN_SOPORTES)
        hallazgo = [i for i in r["issues"] if i["tipo"] == "AFIRMACION_SIN_SOPORTE"]
        assert hallazgo and hallazgo[0]["severidad"] == "ALTA"
        assert r["tiene_problemas_graves"]
        assert "RIPS" in hallazgo[0]["detalle"]
        assert "historia clínica" not in hallazgo[0]["detalle"]
        assert "ofrezca el RIPS" in hallazgo[0]["sugerencia"]

    def test_el_segundo_intento_pide_ofrecer_el_rips_sin_afirmar(self):
        defectos = detectar_defectos_criticos(
            _xml(N14_1), codigo_glosa="SO6101", evidencia=SIN_SOPORTES
        )
        rips = [d for d in defectos if d["regla"] == "afirmacion_sin_soporte"]
        assert rips, defectos
        assert "RIPS" in rips[0]["mensaje"]
        assert "Ofrece el RIPS" in rips[0]["sugerencia"]
        assert "sin decir qué contiene" in rips[0]["sugerencia"]
        # La salida aprobada no le carga la prueba a la entidad.
        assert "carga de la prueba" not in rips[0]["sugerencia"]

    def test_lo_grave_de_las_citas_tambien_nombra_el_rips(self):
        defectos = defectos_de_la_revision_de_citas(_xml(N14_1), evidencia=SIN_SOPORTES)
        rips = [d for d in defectos if d["regla"] == "revision_de_citas_afirmacion_sin_soporte"]
        assert rips and "RIPS" in rips[0]["mensaje"]
        assert "Ofrece el RIPS" in rips[0]["sugerencia"]

    def test_la_historia_clinica_sigue_con_su_mensaje(self):
        """Control: lo de la historia clínica no cambia de texto."""
        frase = (
            "ESE HUS NO ACEPTA LA GLOSA CL0801 POR CONCEPTO DE PERTINENCIA, DADO QUE EL "
            "PROCEDIMIENTO ESTÁ DEBIDAMENTE INDICADO EN LA HISTORIA CLÍNICA."
        )
        r = verificar_citas(frase, evidencia="\nCL0801 - PERTINENCIA")
        hallazgo = [i for i in r["issues"] if i["tipo"] == "AFIRMACION_SIN_SOPORTE"]
        assert hallazgo and "historia clínica" in hallazgo[0]["detalle"]
        defectos = detectar_defectos_criticos(
            _xml(frase), codigo_glosa="CL0801", evidencia="\nCL0801 - PERTINENCIA"
        )
        clinico = [d for d in defectos if d["regla"] == "afirmacion_sin_soporte"]
        assert clinico and "documento clínico" in clinico[0]["mensaje"]


# ── 5. De punta a punta: el motor completo, con la IA falsa ───────────────


def _motor(monkeypatch, respuestas: list[str], contexto_pdf: str = ""):
    """El motor completo con la IA falsa. Devuelve (resultado, [(system, user)])."""
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.multi_codigo as mc
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput
    from tests.test_services.test_lo_que_mostro_la_bateria_1775d4c6 import _SinExpediente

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
        eps="FAMISANAR EPS",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=GLOSA_N14,
        valor_aceptado="0",
        numero_factura="HUS9951401000",
    )
    r = asyncio.run(
        gs.GlosaService(groq_api_key=None).analizar(
            data, contexto_pdf=contexto_pdf, contratos_db={}
        )
    )
    return r, recibido


def _afirmacion_sin_soporte(r) -> list[dict]:
    return [
        i
        for i in ((r.verificacion_citas or {}).get("issues") or [])
        if i.get("tipo") == "AFIRMACION_SIN_SOPORTE"
    ]


class TestDePuntaAPunta:
    def test_sin_soportes_n14_1_queda_no_listo(self, monkeypatch):
        r, recibido = _motor(monkeypatch, [N14_1])
        assert _afirmacion_sin_soporte(r)
        assert r.bloqueado_para_radicar is True
        assert any("GRAVE" in m for m in (r.motivos_bloqueo or []))
        # El segundo intento se pidió, y le dice a la IA qué hacer con el RIPS.
        assert len(recibido) == 2
        segundo = recibido[1][1]
        assert "EL RIPS PRESENTADO CUMPLE" in segundo
        assert "Ofrece el RIPS" in segundo

    def test_si_el_segundo_intento_lo_ofrece_sin_afirmar_no_se_marca(self, monkeypatch):
        corregido = (
            "ESE HUS NO ACEPTA LA GLOSA SO6101 POR CONCEPTO DE CAMPO(S) DE RIPS CON "
            "INCONSISTENCIAS, POR VALOR OBJETADO DE $ 52.000, CUPS 890302. EL HOSPITAL PONE A "
            "DISPOSICIÓN DE LA ENTIDAD EL RIPS DE LA ATENCIÓN PARA SU VERIFICACIÓN Y LE SOLICITA "
            "QUE PRECISE EL DATO DEL CAMPO DE FINALIDAD QUE CONSIDERA INCONSISTENTE. SE SOLICITA "
            "EL LEVANTAMIENTO DE LA GLOSA."
        )
        r, _ = _motor(monkeypatch, [N14_1, corregido])
        assert not _afirmacion_sin_soporte(r)

    def test_con_el_rips_leido_no_se_marca(self, monkeypatch):
        r, _ = _motor(monkeypatch, [N14_1], contexto_pdf=RIPS_LEIDO)
        assert not _afirmacion_sin_soporte(r)
        assert "QUE NO SE APORTÓ: RIPS" not in r.dictamen

    def test_con_la_historia_y_sin_el_rips_queda_no_listo(self, monkeypatch):
        r, _ = _motor(monkeypatch, [N14_1], contexto_pdf=HC_LEIDA)
        assert "DICE QUÉ CONTIENE UN DOCUMENTO QUE NO SE APORTÓ: RIPS" in r.dictamen
        assert r.bloqueado_para_radicar is True
