"""El aviso cuando el escrito afirma lo que dice un documento que la IA no recibió.

28-09-2026, sexta corrida de la HUS0000538275. El AU0601 (GL-4651) salió con
«A · 81 % · ENVIAR» diciendo que «LA AUTORIZACIÓN EMITIDA POR EL SISTEMA DEL
CONTRATANTE INCLUYE EXPRESAMENTE EL DRENAJE… TAL COMO CONSTA EN LA HOJA DE
ADMINISTRACIÓN DE MEDICAMENTOS». En el expediente no hay ninguna autorización.
El verificador no revisaba esas frases cuando la IA sí había recibido
soportes: «se leyó expediente» no quiere decir «se leyó ESE documento».

Decisión de Yesid: que avise (severidad MEDIA: no bloquea ni borra).

Qué recibió la IA se saca del prompt que se envió: el encabezado de cada
soporte va adentro, y lo que el tope de caracteres cortó no aparece. Según el
registro del PC, en la sexta corrida la IA recibió la historia, la
descripción quirúrgica, la epicrisis, la factura y la hoja de medicamentos. El
AU0601 contó como glosa compleja (tope de 40.000), así que la hoja sí le llegó.
"""

from __future__ import annotations

import pytest

from app.services.citation_verifier import verificar_citas
from app.services.extractor_folios import (
    afirmaciones_de_documentos_no_recibidos,
    documentos_a_la_vista,
)
from app.services.glosa_ia_prompts import build_user_prompt

AU0601_GL4651 = (
    "LA AFIRMACION DE LA AUDITORIA DE QUE EL NÚMERO DE DISPOSITIVOS MÉDICOS FACTURADOS DIFERE "
    "DE LO AUTORIZADO NO SE AJUSTA A LA NORMATIVA VIGENTE PORQUE (I) LA AUTORIZACIÓN EMITIDA "
    "POR EL SISTEMA DEL CONTRATANTE INCLUYE EXPRESAMENTE EL DRENAJE DE SILICONA COMO INSUMO "
    "INDISPENSABLE PARA LA MAMOPLASTIA DE REDUCCIÓN BILATERAL, TAL COMO CONSTA EN LA HOJA DE "
    "ADMINISTRACIÓN DE MEDICAMENTOS Y EN EL REGISTRO DE INSUMOS; (II) LA ENTIDAD NO APORTÓ "
    "EVIDENCIA DOCUMENTAL QUE DEMUESTRE UNA AUTORIZACIÓN DISTINTA."
)
AU0601 = (
    "AU0601 - El número de dispositivos médicos que vienen relacionados en la factura de venta "
    "en salud presenta diferencia con lo autorizado, sin la debida justificación - CUPS FMQ943 - "
    "DRENAJE DE SILICONA X 19 FR SIN CONECTOR-REF: 2230 - Valor objetado: $ 804.000 - DRENAJE DE "
    "SILICONA NO SIEMPRE ES OBLIGATORIO NI RUTINARIO EN CIRUGÍAS PRIMARIAS SIMPLES"
)
AU0602 = (
    "AU0602 - Los dispositivos médicos que vienen relacionados o justificados en los soportes de "
    "la factura de venta en salud no corresponden a los autorizados, sin la debida justificación "
    "- CUPS FMQ0429 - POLICLIOXANONA 3.0 CON AGUJA CURVA CORTANTE PS-1 REF PDP683G - Valor "
    "objetado: $ 85.000 - POLICLIOXANONA INCLUIDA DENTRO DE LOS MATERIALES DEL PROCEDIMIENTO LA "
    "SUTURA"
)
# Los cinco que leyó la sexta corrida, en el orden del registro del PC.
LEIDOS = [
    ("HEV", "HEV_900006037_HUS538275.pdf"),
    ("OTRO", "DQX_900006037_HUS538275.pdf"),
    ("EPI", "EPI_900006037_HUS538275.pdf"),
    ("FEV", "FEV_900006037_HUS538275.pdf"),
    ("HAM", "HAM_900006037_HUS538275.pdf"),
]
SEXTA_CORRIDA = {
    "historia_clinica",
    "descripcion_quirurgica",
    "epicrisis",
    "factura",
    "hoja_administracion_medicamentos",
}


def _contexto(leidos=LEIDOS) -> str:
    return "".join(
        f"\n\n═══ SOPORTE AUTO ({tipo}): {nombre} ═══\n\n--- PÁG 1 ---\n" + "texto clínico " * 355
        for tipo, nombre in leidos
    )


class TestQueRecibioLaIA:
    def test_los_encabezados_del_prompt(self):
        assert documentos_a_la_vista(_contexto()) == SEXTA_CORRIDA

    def test_en_una_glosa_simple_el_tope_deja_por_fuera_la_hoja(self):
        """AU0602 contó como simple: el prompt corta en 12.000 caracteres y la
        hoja de medicamentos, el quinto documento, no cabe."""
        prompt = build_user_prompt(
            texto_glosa=AU0602,
            contexto_pdf=_contexto(),
            codigo="AU0602",
            eps="DISPENSARIO MEDICO",
            valor_objetado="$ 85.000",
        )
        vistos = documentos_a_la_vista(prompt)
        assert {"historia_clinica", "descripcion_quirurgica"} <= vistos
        assert "hoja_administracion_medicamentos" not in vistos

    def test_en_una_glosa_compleja_la_hoja_si_llega(self):
        """AU0601 ($804.000) contó como compleja: tope de 40.000."""
        prompt = build_user_prompt(
            texto_glosa=AU0601,
            contexto_pdf=_contexto(),
            codigo="AU0601",
            eps="DISPENSARIO MEDICO",
            valor_objetado="$ 804.000",
        )
        assert documentos_a_la_vista(prompt) == SEXTA_CORRIDA

    def test_el_inventario_no_cuenta_como_leido(self):
        inventario = (
            "═══ SOPORTES QUE DE VERDAD OBRAN EN EL EXPEDIENTE ═══\n"
            "- la hoja de administración de medicamentos (HAM_900006037_HUS538275.pdf)\n"
            "═══ FIN DEL INVENTARIO ═══\n"
        )
        vistos = documentos_a_la_vista(inventario + _contexto(LEIDOS[:1]))
        assert vistos == {"historia_clinica"}

    def test_con_mapa_forense_no_se_opina(self):
        """El mapa nombra los documentos por su tipo y la IA pudo saber de ellos
        por ahí aunque el tope cortara su texto (revisión del 28-09)."""
        mapa = (
            "═══ EVIDENCIA FORENSE (folios auditados de los soportes) ═══\n"
            "EPI_900006037_HUS538275.pdf — folio 1: epicrisis del 12-07-2026.\n"
            "Documentos esperables que NO se encuentran: la autorización.\n"
            "═══ FIN EVIDENCIA FORENSE ═══\n"
        )
        assert documentos_a_la_vista(mapa + _contexto(LEIDOS[:1])) is None

    def test_con_pdf_subidos_a_mano_no_se_opina(self):
        """Pueden ir enteros a la IA (vía multimodal) y su nombre no dice qué
        traen: «FACTURA … CON SOPORTES.pdf» (revisión del 28-09)."""
        for nombre in ("scan0001.pdf", "Epicrisis paciente.pdf", "FACTURA 538275 CON SOPORTES.pdf"):
            assert documentos_a_la_vista(f"═══ DOCUMENTO: {nombre} ═══\n\n" + "texto " * 80) is None

    def test_un_soporte_cortado_por_el_tope_no_cuenta(self):
        """Del documento solo llegó el encabezado y unas letras."""
        prompt = (
            _contexto(LEIDOS[:1])
            + "\n\n═══ SOPORTE AUTO (HAM): HAM_900006037_HUS538275.pdf ═══\n\nENOXAPA"
        )
        assert documentos_a_la_vista(prompt) == {"historia_clinica"}

    def test_sin_soportes(self):
        assert documentos_a_la_vista("") == set()


class TestLoQueAfirmaElEscrito:
    def test_la_autorizacion_que_no_esta_en_el_expediente(self):
        hallazgos = afirmaciones_de_documentos_no_recibidos(AU0601_GL4651, SEXTA_CORRIDA)
        assert [d for d, _ in hallazgos] == ["la autorización"]
        assert "INCLUYE EXPRESAMENTE EL DRENAJE" in hallazgos[0][1]

    def test_si_no_hubiera_llegado_ni_la_hoja_ni_la_historia(self):
        """La hoja de medicamentos es parte de la historia clínica: solo se
        avisa si no llegó ninguna de las dos."""
        recibidos = {"descripcion_quirurgica", "factura"}
        documentos = {
            d for d, _ in afirmaciones_de_documentos_no_recibidos(AU0601_GL4651, recibidos)
        }
        assert documentos == {"la autorización", "la hoja de administración de medicamentos"}

    def test_segun_la_epicrisis(self):
        frase = "SEGÚN LA EPICRISIS, PÁG. 1, LA PACIENTE REQUIRIÓ VIGILANCIA DE LOS DRENES."
        assert not afirmaciones_de_documentos_no_recibidos(frase, {"epicrisis"})
        # El servidor rotula el HEV como «historia clínica / epicrisis».
        assert not afirmaciones_de_documentos_no_recibidos(frase, {"historia_clinica"})
        assert afirmaciones_de_documentos_no_recibidos(frase, {"factura"})

    def test_ofrecer_un_documento_no_es_afirmar_lo_que_dice(self):
        frase = "SE APORTA LA HISTORIA CLÍNICA Y LA EPICRISIS COMO SOPORTE DE LA PERTINENCIA."
        assert not afirmaciones_de_documentos_no_recibidos(frase, {"factura"})

    def test_sin_saber_que_se_leyo_no_opina(self):
        assert not afirmaciones_de_documentos_no_recibidos(AU0601_GL4651, set())
        assert not afirmaciones_de_documentos_no_recibidos(AU0601_GL4651, None)


class TestLoQueNoDebeAvisar:
    """Frases típicas que la primera versión marcaba (revisión del 28-09: 12
    de 15). Ninguna afirma lo que dice un documento que la IA no recibió."""

    @pytest.mark.parametrize(
        "frase, recibidos",
        [
            (
                "NO REQUIERE AUTORIZACIÓN PREVIA, TAL COMO CONSTA EN LA HOJA DE ATENCIÓN DE "
                "URGENCIAS DEL 11-07-2026.",
                {"hoja_atencion_urgencias"},
            ),
            ("EL NÚMERO DE AUTORIZACIÓN 5251-316003877 CONSTA EN LA FACTURA.", {"factura"}),
            (
                "SE SOLICITA EL PAGO DE ACUERDO CON LA AUTORIZACIÓN POR SILENCIO "
                "ADMINISTRATIVO POSITIVO QUE OPERÓ ANTE LA FALTA DE RESPUESTA.",
                {"historia_clinica"},
            ),
            (
                "NO SE ENCONTRÓ EVIDENCIA DE LA AUTORIZACIÓN EN LOS SOPORTES DE LA ENTIDAD.",
                {"factura"},
            ),
            (
                "LA ENTIDAD NO DEMUESTRA QUE EL SERVICIO NO ESTUVIERA INCLUIDO EN LA "
                "AUTORIZACIÓN INTEGRAL DEL EVENTO.",
                {"historia_clinica"},
            ),
            (
                "LA HISTORIA CLÍNICA, EN LA CUAL SE REGISTRAN CRONOLÓGICAMENTE LAS CONDICIONES "
                "DE SALUD DEL PACIENTE, ES UN DOCUMENTO PRIVADO Y SOMETIDO A RESERVA.",
                {"factura"},
            ),
            (
                "SE ANEXAN LA EPICRISIS, EL REGISTRO DE LA DESCRIPCIÓN QUIRÚRGICA Y LA FACTURA.",
                {"epicrisis", "factura"},
            ),
            (
                "LA EVOLUCIÓN MÉDICA REGISTRA LA INDICACIÓN DE LA ESTANCIA.",
                {"epicrisis"},
            ),
        ],
    )
    def test_no_avisa(self, frase, recibidos):
        assert not afirmaciones_de_documentos_no_recibidos(frase, recibidos)

    def test_en_el_hus_la_autorizacion_viene_en_el_pde_o_el_opf(self):
        frase = "LA AUTORIZACIÓN N° 5251-316003877 INCLUYE EL DRENAJE."
        assert not afirmaciones_de_documentos_no_recibidos(frase, {"pde"})
        assert not afirmaciones_de_documentos_no_recibidos(frase, {"otros_procedimientos"})
        assert afirmaciones_de_documentos_no_recibidos(frase, {"historia_clinica"})

    @pytest.mark.parametrize(
        "frase",
        [
            "LA DESCRIPCIÓN QUIRÚRGICA, PÁG. 2, REGISTRA EL USO DE DOS DRENES.",
            "LA AUTORIZACIÓN N°. 5251-316003877 INCLUYE EL DRENAJE.",
        ],
    )
    def test_el_punto_de_una_abreviatura_no_corta_la_frase(self, frase):
        assert afirmaciones_de_documentos_no_recibidos(frase, {"factura"})


class TestElVerificador:
    def test_avisa_sin_bloquear(self):
        r = verificar_citas(
            AU0601_GL4651,
            eps="DISPENSARIO MEDICO",
            evidencia=_contexto(),
            documentos_recibidos=SEXTA_CORRIDA,
        )
        avisos = [i for i in r["issues"] if i["tipo"] == "AFIRMACION_DE_DOCUMENTO_NO_RECIBIDO"]
        assert len(avisos) == 1
        assert avisos[0]["severidad"] == "MEDIA"
        assert "la autorización" in avisos[0]["detalle"]
        assert not r["tiene_problemas_graves"]

    def test_sin_la_lista_de_recibidos_no_cambia_nada(self):
        """Los otros llamadores (la limpieza que borra oraciones, el quality
        gate) no la pasan: para ellos el verificador sigue igual."""
        r = verificar_citas(AU0601_GL4651, eps="DISPENSARIO MEDICO", evidencia=_contexto())
        assert not [i for i in r["issues"] if i["tipo"] == "AFIRMACION_DE_DOCUMENTO_NO_RECIBIDO"]


@pytest.mark.asyncio
async def test_el_motor_completo_con_el_au0601(monkeypatch):
    """El análisis de verdad, con la IA de mentiras contestando lo del GL-4651:
    el aviso llega a lo que ve la pantalla."""
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.validador_dictamen as vd
    from app.models.schemas import GlosaInput
    from app.services.glosa_service import GlosaService

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(vd, "detectar_defectos_criticos", lambda *a, **k: [])
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])

    async def fake(self, system, user, eps="", codigo="", **k):
        cuerpo = (
            "ESE HUS NO ACEPTA LA GLOSA APLICADA POR CONCEPTO DE AUTORIZACIÓN. " + AU0601_GL4651
        )
        return (
            f"<paciente>N/A</paciente><argumento>{cuerpo} SE SOLICITA EL LEVANTAMIENTO DE LA "
            "GLOSA.</argumento>",
            "groq/prueba",
        )

    monkeypatch.setattr(GlosaService, "_llamar_ia", fake)
    data = GlosaInput(
        eps="DISPENSARIO MEDICO", etapa="RESPUESTA A GLOSA", tabla_excel=AU0601, valor_aceptado="0"
    )
    resultado = await GlosaService(groq_api_key=None).analizar(
        data, contexto_pdf=_contexto(LEIDOS[:3]), contratos_db={}
    )
    avisos = [
        i
        for i in (resultado.verificacion_citas or {}).get("issues", [])
        if i["tipo"] == "AFIRMACION_DE_DOCUMENTO_NO_RECIBIDO"
    ]
    assert [a["detalle"].split(" lo que dice ")[1].split(",")[0] for a in avisos] == [
        "la autorización"
    ]
