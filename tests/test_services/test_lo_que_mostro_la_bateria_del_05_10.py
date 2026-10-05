"""Lo que mostró la batería de la IA del 05-10-2026, y lo que se arregló.

Primera corrida con el #850 y el #852. Los análisis con algún defecto bajaron de
32 a 20, pero al leer uno por uno los 19 escritos que el motor dejó «LISTO»
salieron seis que se habrían radicado con defectos. Yesid aprobó (05-10):

1. Un freno: a un régimen propio (Dispensario, FOMAG, PPL, Policía) no se le
   contesta con el plan de las EPS. Los tres escritos del PPL (B32) decían
   «LEY 100 DE 1993, ART. 48… PLAN OBLIGATORIO DE SALUD»: el nombre viejo del
   plan, que el motor no reconocía.
2. El revisor de documentos ve también «SOPORTADA POR LA HISTORIA CLÍNICA»
   (B32-1, sin un solo soporte). Solo veía «en/de la historia».
3. Un freno: anotaciones del prompt en el escrito. B05-3 salió «LISTO» con
   «(≈55 PALABRAS)», «(≈85 PALABRAS)» y «(≈78 PALABRAS)» adentro.
4. El revisor de citas compara las citas «literales» con la referencia
   delante («LEY 1438 DE 2011, ART. 57, “…”»). Las tres de B32-3 eran
   inventadas y pasaban sin revisar.
5. La batería trae la fecha del servicio en los casos de tarifa: sin fecha el
   motor no pone el párrafo de tarifa, y la batería no lo medía.
6. El dictamen directo ya no nombra la conciliación dos veces.

Las glosas y los escritos son de la batería: inventados, sin pacientes.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]

GLOSA_B32 = (
    "CO0801 - SERVICIO NO INCLUIDO EN EL MODELO DE ATENCION EN SALUD PARA LA POBLACION "
    "PRIVADA DE LA LIBERTAD - CUPS 881302 - ECOGRAFIA DE ABDOMEN TOTAL - Valor objetado: $ 92.400"
)
# B32-1, tal como salió el 05-10 (recortado).
ESCRITO_B32_1 = (
    "ESE HUS NO ACEPTA LA GLOSA CO0801 APLICADA POR CONCEPTO DE COBERTURA, INTERPUESTA POR EL "
    "FONDO NACIONAL DE SALUD DE LAS PERSONAS PRIVADAS DE LA LIBERTAD. LA AUSENCIA DE FECHA DE "
    "PRESTACIÓN NO INVALIDA LA COBERTURA CUANDO LA FACTURA ESTÁ DEBIDAMENTE SOPORTADA POR LA "
    "HISTORIA CLÍNICA. EL SUSTENTO SE BASA EN LA LEY 100 DE 1993, ART. 48, QUE DISPONE QUE LOS "
    "SERVICIOS DE DIAGNÓSTICO POR IMÁGENES ESTÁN INCLUIDOS EN EL PLAN OBLIGATORIO DE SALUD. EN "
    "ESE ORDEN DE IDEAS, SE SOLICITA RESPETUOSAMENTE EL LEVANTAMIENTO DE LA GLOSA CO0801 Y EL "
    "RECONOCIMIENTO ÍNTEGRO DEL VALOR FACTURADO."
)
# B32-3, las tres citas con la referencia delante.
CITAS_B32_3 = (
    "SEGÚN LO DISPUESTO EN LA LEY 100 DE 1993, ART. 48, “LOS PLANES DE SALUD DEBEN GARANTIZAR LA "
    "COBERTURA DE LOS SERVICIOS DE SALUD CONFORME A LA NORMATIVA VIGENTE”; LA LEY 1438 DE 2011, "
    "ART. 57, “LOS BENEFICIARIOS TIENEN DERECHO A LA REVISIÓN DE LOS CONCEPTOS FACTURADOS DENTRO "
    "DE LOS DIEZ (10) DÍAS HÁBILES”; Y EL DECRETO 780 DE 2016, ART. 5, “LOS CONTRATOS DE "
    "PRESTACIÓN DE SERVICIOS DEBEN ESPECIFICAR LA TARIFA APLICABLE AL MOMENTO DE LA EJECUCIÓN”."
)
REGIMEN = "LE CONTESTA A UN RÉGIMEN PROPIO CON EL PLAN DE LAS EPS"
ANOTACIONES = "EL ESCRITO TRAE INSTRUCCIONES DEL MOTOR"


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


async def _motor(monkeypatch, eps: str, glosa: str, escrito: str) -> str:
    """El dictamen que arma el motor con ese escrito de la IA."""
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
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        if k.get("llamada_corta"):
            return ("PUEDE_RADICAR: SI\nCALIDAD: 80\nRESUMEN: x\nHALLAZGOS:\n", "stub")
        return (f"<paciente>N/A</paciente><argumento>{escrito}</argumento>", "stub")

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    data = GlosaInput(
        eps=eps,
        etapa="INICIAL",
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS9903201000",
    )
    r = await gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={})
    return r.dictamen or ""


# ═══════════════════════════════════════════════════════════════════════
#  1 · Régimen propio contestado con el plan de las EPS
# ═══════════════════════════════════════════════════════════════════════


class TestElRegimenPropio:
    @pytest.mark.parametrize(
        "texto, frase",
        [
            (ESCRITO_B32_1, "PLAN OBLIGATORIO DE SALUD"),
            ("ESTÁ INCLUIDO EN EL POS.", "POS"),
        ],
    )
    def test_reconoce_el_nombre_viejo_del_plan(self, texto, frase):
        from app.services.glosa_ia_prompts import frase_del_regimen_de_salud

        assert frase in frase_del_regimen_de_salud(texto)

    @pytest.mark.parametrize(
        "texto",
        [
            "CONTROL POS-QUIRÚRGICO A LOS OCHO DÍAS.",
            "EL CONTROL POSQUIRÚRGICO FUE NORMAL.",
            # Lo que sí hay que decirle a un régimen propio.
            "EL FOMAG NO SE RIGE POR EL PLAN OBLIGATORIO DE SALUD.",
        ],
    )
    def test_lo_que_no_es_el_plan_de_las_eps(self, texto):
        from app.services.glosa_ia_prompts import frase_del_regimen_de_salud

        assert frase_del_regimen_de_salud(texto) == ""

    @pytest.mark.asyncio
    async def test_el_escrito_del_ppl_queda_no_listo(self, monkeypatch):
        from app.services.glosa_service import _bloqueos_para_radicar

        dictamen = await _motor(monkeypatch, "PPL", GLOSA_B32, ESCRITO_B32_1)
        assert REGIMEN in dictamen
        assert "PLAN OBLIGATORIO DE SALUD" in dictamen.split(REGIMEN)[1]
        assert (
            "Le contesta a un régimen propio con el plan de beneficios de las EPS"
            in _bloqueos_para_radicar(dictamen)
        )

    @pytest.mark.asyncio
    @pytest.mark.parametrize("eps", ["NUEVA EPS", "POSITIVA"])
    async def test_a_una_eps_o_a_una_arl_no(self, monkeypatch, eps):
        """A una EPS el plan le aplica; a una ARL el contraste con el PBS es el
        argumento correcto («no está en el PBS, pero la ARL cubre todo»)."""
        glosa = GLOSA_B32.replace("PARA LA POBLACION PRIVADA DE LA LIBERTAD", "")
        dictamen = await _motor(monkeypatch, eps, glosa, ESCRITO_B32_1)
        assert REGIMEN not in dictamen


# ═══════════════════════════════════════════════════════════════════════
#  2 · «Soportada POR la historia clínica», sin soportes
# ═══════════════════════════════════════════════════════════════════════


class TestPorLaHistoria:
    @pytest.mark.parametrize(
        "texto",
        [
            "LA FACTURA ESTÁ DEBIDAMENTE SOPORTADA POR LA HISTORIA CLÍNICA.",
            "LA INDICACIÓN ESTÁ ACREDITADA POR LA EPICRISIS DEL PACIENTE.",
        ],
    )
    def test_sin_soportes_es_una_afirmacion(self, texto):
        from app.services.citation_verifier import verificar_citas
        from app.services.extractor_folios import afirmaciones_documentales_sin_respaldo

        assert afirmaciones_documentales_sin_respaldo(texto, "")
        tipos = [
            (i["tipo"], i["severidad"]) for i in verificar_citas(texto, evidencia="")["issues"]
        ]
        assert ("AFIRMACION_SIN_SOPORTE", "ALTA") in tipos

    @pytest.mark.parametrize(
        "texto",
        [
            "EL SERVICIO FUE AUTORIZADO POR LA ENTIDAD.",
            "LA SOLICITUD FUE REMITIDA POR LA ENTIDAD PAGADORA.",
        ],
    )
    def test_por_la_entidad_no(self, texto):
        from app.services.extractor_folios import afirmaciones_documentales_sin_respaldo

        assert afirmaciones_documentales_sin_respaldo(texto, "") == []

    def test_con_soportes_a_la_vista_no_se_marca(self):
        from app.services.extractor_folios import afirmaciones_documentales_sin_respaldo

        evidencia = "═══ SOPORTE AUTO (EPI): EPI_HUS9903201000.pdf ═══\nEPICRISIS …"
        texto = "LA FACTURA ESTÁ DEBIDAMENTE SOPORTADA POR LA HISTORIA CLÍNICA."
        assert afirmaciones_documentales_sin_respaldo(texto, evidencia) == []


# ═══════════════════════════════════════════════════════════════════════
#  3 · Anotaciones del prompt dentro del escrito
# ═══════════════════════════════════════════════════════════════════════


class TestLasAnotacionesDelPrompt:
    @pytest.mark.parametrize(
        "texto, halladas",
        [
            (
                "Y APLICAN LA TARIFA SOAT - 15 %. (≈55 PALABRAS) LA AFIRMACIÓN DE LA AUDITORÍA",
                ["(≈55 PALABRAS)"],
            ),
            ("P1 (60-80 palabras): IDENTIFICACIÓN", ["(60-80 palabras)"]),
            ("EL LEVANTAMIENTO DE LA GLOSA CÓDIGO [RELEVANTE] Y EL", ["[RELEVANTE]"]),
        ],
    )
    def test_las_encuentra(self, texto, halladas):
        from app.services.glosa_service import anotaciones_del_prompt

        assert anotaciones_del_prompt(texto) == halladas

    @pytest.mark.parametrize(
        "texto",
        [
            "SEGÚN EL TEXTO [SIC] DE LA ENTIDAD.",
            "SE FACTURARON 10 (DIEZ) AMPOLLAS.",
            "CONFORME AL ARTÍCULO 57 (LEY 1438 DE 2011).",
        ],
    )
    def test_lo_que_es_legitimo_en_un_escrito(self, texto):
        from app.services.glosa_service import anotaciones_del_prompt

        assert anotaciones_del_prompt(texto) == []

    @pytest.mark.asyncio
    async def test_el_escrito_queda_no_listo(self, monkeypatch):
        from app.services.glosa_service import _bloqueos_para_radicar

        escrito = (
            "ESE HUS NO ACEPTA LA GLOSA CO0801. (≈55 PALABRAS) LA ENTIDAD NO PRECISA LA "
            "NORMA EN QUE SE APOYA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO "
            "ÍNTEGRO DE LO FACTURADO."
        )
        dictamen = await _motor(monkeypatch, "NUEVA EPS", GLOSA_B32, escrito)
        assert ANOTACIONES in dictamen
        assert "«(≈55 PALABRAS)»" in dictamen
        assert "El escrito trae anotaciones del prompt o marcas sin llenar" in (
            _bloqueos_para_radicar(dictamen)
        )


# ═══════════════════════════════════════════════════════════════════════
#  4 · Citas «literales» con la referencia delante
# ═══════════════════════════════════════════════════════════════════════


class TestLaReferenciaDelante:
    def test_las_tres_de_b32_3(self):
        from app.services.citation_verifier import verificar_citas

        issues = verificar_citas(CITAS_B32_3, eps="PPL", evidencia="")["issues"]
        falsas = [i for i in issues if i["tipo"] == "CITA_LITERAL_FALSA"]
        assert len(falsas) == 3
        assert all(i["severidad"] == "ALTA" for i in falsas)
        assert all(i["forma"] == "referencia_delante" for i in falsas)

    def test_en_el_otro_orden(self):
        from app.services.citation_verifier import verificar_citas

        texto = (
            "CONFORME AL ARTÍCULO 57 DE LA LEY 1438 DE 2011: “LA IPS TIENE UN PLAZO ILIMITADO "
            "PARA RESPONDER LAS GLOSAS QUE LE FORMULE LA ENTIDAD”."
        )
        [falsa] = [
            i
            for i in verificar_citas(texto, evidencia="")["issues"]
            if i["tipo"] == "CITA_LITERAL_FALSA"
        ]
        assert falsa["forma"] == "referencia_delante"

    def test_la_cita_fiel_del_corpus_no_se_marca(self):
        """Lo entrecomillado es el texto real del art. 57 cargado en el corpus."""
        from app.services.citation_verifier import verificar_citas
        from app.services.normativa_completa import LEYES

        real = LEYES["LEY 1438 DE 2011"]["articulos"]["57"]["texto"][:160]
        texto = f"LA LEY 1438 DE 2011, ART. 57, “{real}”."
        tipos = [i["tipo"] for i in verificar_citas(texto, evidencia="")["issues"]]
        assert "CITA_LITERAL_FALSA" not in tipos

    def test_lo_que_dice_la_glosa_no_se_marca(self):
        """Transcribir la glosa no es inventar: está en lo que la IA leyó."""
        from app.services.citation_verifier import verificar_citas

        glosa = "LA ENTIDAD AFIRMA QUE EL PROCEDIMIENTO NO TIENE INDICACIÓN CLÍNICA DOCUMENTADA"
        texto = f"LA ENTIDAD INVOCA LA LEY 1438 DE 2011, ART. 57, “{glosa}”."
        tipos = [i["tipo"] for i in verificar_citas(texto, evidencia=glosa)["issues"]]
        assert "CITA_LITERAL_FALSA" not in tipos

    def test_repetida_cuenta_cada_vez(self):
        """Como la de la referencia detrás: un aviso, con cuántas veces salió."""
        from app.services.citation_verifier import verificar_citas

        cita = (
            "LA LEY 1438 DE 2011, ART. 57, “LOS BENEFICIARIOS TIENEN DERECHO A LA REVISIÓN DE "
            "LOS CONCEPTOS FACTURADOS”"
        )
        texto = f"PRIMERO, {cita}. SEGUNDO, SE REITERA QUE {cita}."
        (aviso,) = [
            i
            for i in verificar_citas(texto, evidencia="")["issues"]
            if i["tipo"] == "CITA_LITERAL_FALSA"
        ]
        assert aviso["veces"] == 2

    def test_sin_evidencia_no_se_revisa(self):
        """Como la de la referencia detrás: solo en la revisión final, para que la
        limpieza de citas no borre oraciones por ella."""
        from app.services.citation_verifier import verificar_citas

        tipos = [i["tipo"] for i in verificar_citas(CITAS_B32_3, eps="PPL")["issues"]]
        assert "CITA_LITERAL_FALSA" not in tipos

    def test_la_red_que_quita_comillas_no_la_reescribe(self):
        from app.services.citation_verifier import verificar_citas
        from app.services.glosa_service import _descomillar_citas_falsas

        issues = verificar_citas(CITAS_B32_3, eps="PPL", evidencia="")["issues"]
        assert _descomillar_citas_falsas(CITAS_B32_3, issues) == CITAS_B32_3


# ═══════════════════════════════════════════════════════════════════════
#  5 · La batería con la fecha del servicio
# ═══════════════════════════════════════════════════════════════════════


def test_los_casos_de_tarifa_traen_la_fecha():
    datos = json.loads((RAIZ / "tools" / "bateria_ia_casos.json").read_text(encoding="utf-8"))
    casos = {c["id"]: c for c in datos["casos"]}
    for cid in ("B10", "B12", "B16", "B17", "B25", "B29", "B31"):
        assert casos[cid].get("fecha_radicacion"), cid
    # Uno sin fecha a propósito, y dice por qué.
    assert not casos["B26"].get("fecha_radicacion")
    assert "SIN fecha" in casos["B26"]["que_prueba"]
    assert "_fechas" in datos


# ═══════════════════════════════════════════════════════════════════════
#  6 · El dictamen directo nombra la conciliación una vez
# ═══════════════════════════════════════════════════════════════════════


def test_el_dictamen_directo_no_repite_la_conciliacion():
    import re

    from app.services.auditor_glosa import auditar
    from app.services.dictamen_directo import generar_dictamen_directo

    auditoria = auditar(
        "TA0801 - CUPS 902210 - Valor objetado: $3.151 - SE GLOSA MVC SIN CONTRATO ENTRE LAS "
        "PARTES SE RECONOCE A SOAT VIGENTE.",
        tiene_contrato=True,
        valor_pactado=33487,
        cups="902210",
        contexto_pdf="X" * 1000,
    )
    xml = generar_dictamen_directo(
        auditoria,
        codigo="TA0801",
        eps="DISPENSARIO MEDICO BUCARAMANGA",
        cups="902210",
        servicio="HEMOGRAMA IV AUTOMATIZADO",
        valor_objetado=3151,
        valor_facturado=33487,
        valor_pactado=33487,
        numero_contrato="440-DIGSA/DMBUG-2025",
    )
    assert xml is not None
    argumento = re.search(r"<argumento>(.*?)</argumento>", xml, re.DOTALL).group(1)
    assert "EN SUBSIDIO" not in argumento
    assert argumento.count("CONCILIACIÓN") == 1
