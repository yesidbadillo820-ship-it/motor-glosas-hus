"""GL-4683, 30-09-2026: el escrito afirmaba soportes que el servidor no tenía.

Es la HUS0000411355 del ADRES, el mismo CL0601 de la GL-4681 (FMQ0158, equipo
de bomba de infusión, $72.000), analizado otra vez después del #836. En la
pantalla:

- **El panel decía:** «Hay en el expediente: Ninguno encontrado en el
  servidor» y «Se adjuntó en este análisis: Ningún PDF adjunto».
- **La relación de soportes del mismo escrito decía:** «No se encontró el
  expediente de la factura… No se afirma haber remitido documentos que no se
  verificaron».
- **Y la argumentación decía:**

    «…EL PROTOCOLO CLÍNICO DE REEMPLAZO DE FLUIDOS, INTEGRADO EN EL PLAN DE
     MANEJO DEL PACIENTE, JUSTIFICA LA UTILIZACIÓN DE LA BOMBA DE INFUSIÓN, Y
     DICHO PROTOCOLO ESTÁ INCLUIDO EN LOS SOPORTES CLÍNICOS QUE OBRAN EN EL
     EXPEDIENTE INSTITUCIONAL.»

Nadie vio ese protocolo. La IA no sabía que no había ningún soporte, y dos
instrucciones del motor le mandaban escribir justo eso:

- la regla 2.ter: «si no recibes ese bloque… escribe que los soportes obran en
  el expediente institucional»;
- la salida de respaldo de la regla ④: «…se sustenta en los soportes clínicos
  que obran en el expediente».

El arreglo es un dato, no una red. Cuando el servidor contestó que no hay
nada y no se adjuntó nada, el aviso `aviso_de_expediente_vacio` va en las
instrucciones del caso.

Los textos son los de la pantalla. No llevan datos del paciente.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from app.services.anexos_soportes import TITULO_SIN_SOPORTES, aviso_de_expediente_vacio
from app.services.few_shot_gold import bloque_few_shot_para_prompt, tiene_razon_clinica

RAIZ = Path(__file__).resolve().parents[2]
FACTURA = "HUS0000411355"
# El título solo también está en la regla 2.ter del prompt de siempre: lo que
# dice que el aviso llegó es su encabezado.
ENCABEZADO = f"═══ {TITULO_SIN_SOPORTES} ═══"

# La glosa, con la observación una sola vez (la GL-4681 ya prueba las seis).
GLOSA = (
    "CL0601 - Los cargos por dispositivos médicos que vienen relacionados en los soportes de "
    "cobro no son pertinentes - CUPS FMQ0158 - EQUIPO DE BOMBA DE INFUSION (ESTANDAR) REF 14001 "
    "- Valor objetado: $ 72.000 - 3206- El material no esta justificado-MATERIAL (EQUIPO DE "
    "BOMBA DE INFUSION (ESTANDAR) REF 14001) NO ESTÁ JUSTIFICADO, SE GLOSA CANTIDAD (10), DE "
    "ACUERDO A DIAS DE ESTANCIA Y PROTOCOLO DE RECAMBIO. -EQUIPO DE BOMBA DE INFUSION "
    "(ESTANDAR) REF 14001--Dispositivos Médicos--2017DM-0017403"
)

# La argumentación de la pantalla, tal cual.
ESCRITO_GL4683 = (
    "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE PERTINENCIA CLÍNICA DEL SERVICIO PRESTADO, YA QUE "
    "LA ENTIDAD ADRES-ACCIDENTES DE TRÁNSITO INTERPONE LA GLOSA CL0601 SOBRE LA FACTURA "
    "HUS0000411355 POR UN VALOR OBJETADO DE $ 72.000. EL SERVICIO FACTURADO CORRESPONDE AL "
    "EQUIPO DE BOMBA DE INFUSIÓN (ESTÁNDAR) REF 14001, CÓDIGO FMQ0158, CONFORME A LA TARIFA "
    "SOAT PLENO Y SIN CONTRATO PACTADO QUE REGULE SU PAGO. LA AFIRMACIÓN DE LA AUDITORÍA DE QUE "
    "EL MATERIAL NO ESTÁ JUSTIFICADO NO SE AJUSTA A LOS REQUISITOS LEGALMENTE ESTABLECIDOS, "
    "CONFIGURANDO UN VICIO DE AUSENCIA DE CONCEPTO TÉCNICO ESPECIALIZADO, PUES LA CAUSAL CL0601 "
    "EXIGE LA PRESENTACIÓN DE UN CONCEPTO TÉCNICO DE LA MISMA ESPECIALIDAD QUE RESPALDE LA "
    "PERTINENCIA DEL DISPOSITIVO, REQUISITO QUE LA ENTIDAD NO HA APORTADO. ADICIONALMENTE, EL "
    "PROTOCOLO CLÍNICO DE REEMPLAZO DE FLUIDOS, INTEGRADO EN EL PLAN DE MANEJO DEL PACIENTE, "
    "JUSTIFICA LA UTILIZACIÓN DE LA BOMBA DE INFUSIÓN, Y DICHO PROTOCOLO ESTÁ INCLUIDO EN LOS "
    "SOPORTES CLÍNICOS QUE OBRAN EN EL EXPEDIENTE INSTITUCIONAL. SE SOLICITA EL LEVANTAMIENTO "
    "DE LA GLOSA Y EL PAGO ÍNTEGRO DE LO FACTURADO."
)

# Lo que se le pide ahora a la IA sin soportes: el párrafo con el código y el
# valor, sin razón clínica y sin nombrar documentos.
PARRAFO_SIN_SOPORTES = (
    "FRENTE A LA GLOSA CL0601 POR $ 72.000, EL EQUIPO DE BOMBA DE INFUSIÓN (ESTÁNDAR) REF "
    "14001 SE FACTURÓ POR LA CANTIDAD QUE LA ENTIDAD OBJETA, Y LA HISTORIA CLÍNICA DEL "
    "PACIENTE REPOSA EN EL ARCHIVO INSTITUCIONAL DEL HOSPITAL, A DISPOSICIÓN DE LA ENTIDAD. "
)

_BANCO = json.loads((RAIZ / "data" / "plantillas_hus_base.json").read_text(encoding="utf-8"))
# La plantilla CL del banco que usó la GL-4681 para este mismo concepto.
(PLANTILLA_CL,) = [
    p["argumento"]
    for p in _BANCO["plantillas"]
    if p["argumento"].startswith(
        "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE PRESUNTA NO PERTINENCIA CLÍNICA"
    )
]
BANCO_HUS = [{"fuente": "BANCO_HUS", "argumento": PLANTILLA_CL, "id": 40}]


class _Indice:
    """El índice del servidor de radicación, con lo que se le diga."""

    def __init__(self, soportes=None, construyendo=False, stats_revienta=False):
        self.soportes = soportes or []
        self.construyendo = construyendo
        self.stats_revienta = stats_revienta

    def lookup(self, factura, auto_rebuild=True):
        return list(self.soportes)

    def stats(self):
        if self.stats_revienta:
            raise RuntimeError("sin estado")
        return {"construyendo": self.construyendo}


_UN_SOPORTE = [{"nombre_archivo": "HEV_900006037_HUS0000411355.pdf", "tipo": "historia_clinica"}]


@pytest.fixture
def indice(monkeypatch):
    """Instala un índice falso; devuelve el objeto para ajustarlo en la prueba."""
    import app.services.soportes_autodiscovery_service as sas

    idx = _Indice()
    monkeypatch.setattr(sas, "get_indexer", lambda: idx)
    return idx


# ── 1. El aviso sale solo cuando se sabe que no hay nada ─────────────────
class TestElAviso:
    def test_servidor_vacio_y_nada_adjunto(self, indice):
        aviso = aviso_de_expediente_vacio(FACTURA, hay_documentos=False)
        assert TITULO_SIN_SOPORTES in aviso
        assert FACTURA in aviso
        assert "no encontró ningún soporte" in aviso

    def test_prohibe_lo_que_escribio_la_gl4683(self, indice):
        aviso = aviso_de_expediente_vacio(FACTURA, hay_documentos=False)
        for dicho in ("obra en el expediente", "está en los soportes", "protocolo"):
            assert dicho in aviso, f"el aviso no nombra «{dicho}»"
        assert "POR ENCIMA DE CUALQUIER OTRA INSTRUCCIÓN SOBRE SOPORTES" in aviso

    def test_no_choca_con_el_archivo_institucional(self, indice):
        """El prompt ya dice, sin soportes, que la historia clínica reposa en el
        archivo institucional. El aviso no puede contradecirlo."""
        aviso = aviso_de_expediente_vacio(FACTURA, hay_documentos=False)
        assert "reposa en el archivo institucional" in aviso
        assert "sin decir qué contiene" in aviso

    def test_con_soportes_en_el_servidor_no_sale(self, indice):
        indice.soportes = _UN_SOPORTE
        assert aviso_de_expediente_vacio(FACTURA, hay_documentos=False) == ""

    def test_con_el_indice_a_medio_armar_no_sale(self, indice):
        """«Todavía no sé» no es «no hay»."""
        indice.construyendo = True
        assert aviso_de_expediente_vacio(FACTURA, hay_documentos=False) == ""

    def test_con_algo_adjunto_no_sale(self, indice):
        assert aviso_de_expediente_vacio(FACTURA, hay_documentos=True) == ""

    @pytest.mark.parametrize("factura", ["", None, "   "])
    def test_sin_factura_no_sale(self, indice, factura):
        assert aviso_de_expediente_vacio(factura, hay_documentos=False) == ""

    def test_sin_indice_no_sale(self, monkeypatch):
        import app.services.soportes_autodiscovery_service as sas

        def _explota():
            raise RuntimeError("el share no responde")

        monkeypatch.setattr(sas, "get_indexer", _explota)
        assert aviso_de_expediente_vacio(FACTURA, hay_documentos=False) == ""

    def test_sin_estado_del_indice_cuenta_como_no_hay(self, indice):
        """Lo mismo que hace la relación de soportes del escrito."""
        indice.stats_revienta = True
        assert TITULO_SIN_SOPORTES in aviso_de_expediente_vacio(FACTURA, hay_documentos=False)

    def test_no_se_confunde_con_un_documento_leido(self, indice):
        """Si algún día el aviso llega a la evidencia, no puede pasar por un
        soporte: con esas marcas los controles creerían que hubo documentos."""
        from app.services.extractor_folios import se_leyo_expediente
        from app.services.glosa_service import GlosaService

        aviso = aviso_de_expediente_vacio(FACTURA, hay_documentos=False)
        assert not se_leyo_expediente(aviso)
        assert GlosaService._documentos_adjuntos(aviso) == []
        assert "═══ SOPORTE" not in aviso and "═══ DOCUMENTO" not in aviso


# ── 2. Las instrucciones que mandaban escribir la frase ──────────────────
class TestLasInstruccionesDelPrompt:
    def test_la_regla_2ter_conoce_el_aviso(self):
        from app.services.glosa_ia_prompts import SYSTEM_BASE

        assert f"«{TITULO_SIN_SOPORTES}»" in SYSTEM_BASE
        assert "no escribas que alguno obra en el expediente" in SYSTEM_BASE
        # Lo de siempre, cuando no llegó ni el inventario ni el aviso.
        assert "Si no recibes ni ese bloque ni ese aviso, NO enumeres documentos" in SYSTEM_BASE
        assert "GL-4683" in SYSTEM_BASE

    def test_el_argumento_central_de_soportes_tiene_la_excepcion(self):
        from app.services.glosa_ia_prompts import SYSTEM_SO

        i = SYSTEM_SO.index("ARGUMENTO CENTRAL")
        assert f"salvo que recibas el aviso «{TITULO_SIN_SOPORTES}»" in SYSTEM_SO[i : i + 400]


class TestLaRegla4SinSoportes:
    def test_pide_el_parrafo_sin_razon_clinica_ni_su_respaldo(self):
        bloque = bloque_few_shot_para_prompt(BANCO_HUS, codigo="CL0601", sin_soportes=True)
        assert f"«{TITULO_SIN_SOPORTES}»" in bloque
        # El párrafo sigue: lleva el código y el valor, y ahí se contesta la
        # observación de la entidad.
        assert "«FRENTE A LA GLOSA <código de la glosa> POR <valor objetado>, …»" in bloque
        assert "NO inventes la razón clínica, no nombres ningún documento" in bloque
        # Lo que era imposible o falso sin soportes, no va.
        assert "clínicos que obran en el expediente, nombrando" not in bloque
        assert "nombra el documento, la página y la fecha" not in bloque
        assert "Y el párrafo de la razón clínica del caso (regla ④)" not in bloque
        assert "el párrafo de la razón clínica (regla ④)" not in bloque
        # La plantilla se sigue copiando.
        assert "COPIA TODO EL CUERPO LEGAL VERBATIM" in bloque
        assert PLANTILLA_CL in bloque

    def test_no_choca_con_lo_que_pide_la_entidad(self):
        """La instrucción de la observación manda contestarla, en CL, en el
        párrafo «FRENTE A LA GLOSA…». Sin soportes ese párrafo tiene que seguir."""
        from app.services.lo_que_pide_la_entidad import instruccion_para_la_ia

        obs = instruccion_para_la_ia({"origen": "observacion", "objeto": "SE GLOSA CANTIDAD"})
        assert "el que empieza «FRENTE A LA GLOSA…»" in obs
        bloque = bloque_few_shot_para_prompt(BANCO_HUS, codigo="CL0601", sin_soportes=True)
        assert "empiézalo exactamente así: «FRENTE A LA GLOSA" in bloque

    def test_con_soportes_queda_como_estaba(self):
        con = bloque_few_shot_para_prompt(BANCO_HUS, codigo="CL0601")
        assert bloque_few_shot_para_prompt(BANCO_HUS, codigo="CL0601", sin_soportes=False) == con
        assert "clínicos que obran en el expediente, nombrando" in con
        assert TITULO_SIN_SOPORTES not in con

    @pytest.mark.parametrize("codigo", ["SO0101", "TA0201", "AU0601", "FA0101"])
    def test_fuera_de_cl_no_cambia_nada(self, codigo):
        assert bloque_few_shot_para_prompt(
            BANCO_HUS, codigo=codigo, sin_soportes=True
        ) == bloque_few_shot_para_prompt(BANCO_HUS, codigo=codigo)

    def test_la_frase_de_la_gl4683_no_es_razon_clinica_sin_soportes(self):
        """Con soportes, la salida de respaldo cuenta. Sin ninguno, es la
        afirmación falsa, y no puede apagar el aviso de «Revisado»."""
        assert tiene_razon_clinica(ESCRITO_GL4683)
        assert not tiene_razon_clinica(ESCRITO_GL4683, sin_soportes=True)


# ── 3. El motor completo, con la glosa de la pantalla ────────────────────
async def _motor(monkeypatch, *, soportes=None, escrito=PLANTILLA_CL, pdfs_raw=None):
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: list(BANCO_HUS))
    idx = _Indice(soportes=soportes)
    monkeypatch.setattr(sas, "get_indexer", lambda: idx)
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    llamadas: list[tuple[str, str]] = []

    async def fake(self, system, user, eps="", codigo="", **k):
        if "PLANTILLA(S) JURÍDICA(S) BASE" in user:
            llamadas.append((system, user))
        return f"<paciente>N/A</paciente><argumento>{escrito}</argumento>", "stub"

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake)
    data = GlosaInput(
        eps="ADRES-ACCIDENTES DE TRANSITO",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=GLOSA,
        valor_aceptado="0",
        numero_factura=FACTURA,
    )
    resultado = await gs.GlosaService(groq_api_key=None).analizar(
        data, contratos_db={}, pdfs_raw_para_multimodal=pdfs_raw
    )
    return resultado, llamadas


@pytest.mark.asyncio
async def test_la_ia_sabe_que_no_hay_ningun_soporte(monkeypatch):
    _, llamadas = await _motor(monkeypatch)
    assert llamadas, "el prompt no llevó la plantilla del banco"
    system, user = llamadas[0]
    assert ENCABEZADO in system
    assert FACTURA in system[system.index(ENCABEZADO) :]
    # La regla ④ sin soportes, y no la que pedía su salida de respaldo.
    assert "NO inventes la razón clínica, no nombres ningún documento" in user
    assert "clínicos que obran en el expediente, nombrando" not in user


@pytest.mark.asyncio
async def test_el_aviso_no_llena_el_texto_de_los_soportes(monkeypatch):
    """Va en las instrucciones, no en los soportes: el prompt sigue diciendo
    que no hay texto de soportes a la vista."""
    _, llamadas = await _motor(monkeypatch)
    _, user = llamadas[0]
    assert ENCABEZADO not in user
    assert "SIN TEXTO OCR DE SOPORTES" in user or "AVISO DE EXPEDIENTE" in user


@pytest.mark.asyncio
async def test_sin_soportes_no_se_gasta_un_reintento_en_la_razon_clinica(monkeypatch):
    """La IA copia la plantilla pura. Sin documentos, reintentar para pedirle
    la razón clínica no puede salir bien, y la instrucción del reintento le
    pedía la frase falsa. El aviso de «Revisado» sí sale."""
    resultado, llamadas = await _motor(monkeypatch)
    assert not any("Agrega ANTES del cierre un párrafo" in u for _, u in llamadas)
    assert any("no trae la razón clínica" in c for c in (resultado.correcciones or []))


@pytest.mark.asyncio
async def test_si_la_ia_obedece_no_hay_reintento_y_el_revisado_lo_dice(monkeypatch):
    """La IA escribe el párrafo con el código y el valor y sin documentos: el
    motor no la llama otra vez (ni por la regla ④ ni por el código o el valor
    que la plantilla no trae), no queda la frase falsa, y «Revisado» dice que
    falta la razón clínica."""
    escrito = PLANTILLA_CL.replace(
        " SE SOLICITA EL LEVANTAMIENTO", " " + PARRAFO_SIN_SOPORTES + "SE SOLICITA EL LEVANTAMIENTO"
    )
    resultado, llamadas = await _motor(monkeypatch, escrito=escrito)
    assert len(llamadas) == 1, "se gastó un reintento"
    assert "FRENTE A LA GLOSA CL0601 POR $ 72.000" in (resultado.dictamen or "")
    assert "OBRAN EN EL EXPEDIENTE" not in (resultado.dictamen or "").upper()
    assert any("no trae la razón clínica" in c for c in (resultado.correcciones or []))


@pytest.mark.asyncio
async def test_si_la_ia_igual_escribe_la_frase_el_revisado_lo_dice(monkeypatch):
    """El escrito de la pantalla: la frase de respaldo ya no apaga el aviso de
    que falta la razón clínica cuando no había ningún soporte."""
    resultado, _ = await _motor(monkeypatch, escrito=ESCRITO_GL4683)
    assert any("no trae la razón clínica" in c for c in (resultado.correcciones or []))


@pytest.mark.asyncio
async def test_con_soportes_en_el_servidor_todo_sigue_igual(monkeypatch):
    resultado, llamadas = await _motor(monkeypatch, soportes=_UN_SOPORTE)
    system, user = llamadas[0]
    assert ENCABEZADO not in system
    assert "clínicos que obran en el expediente, nombrando" in user
    # La plantilla pura sí pide la razón clínica en el reintento.
    assert any("Agrega ANTES del cierre un párrafo" in u for _, u in llamadas)


@pytest.mark.asyncio
async def test_con_un_pdf_para_lectura_directa_no_hay_aviso(monkeypatch):
    """Un PDF que va directo a la IA, sin texto extraído, también es un
    documento que la IA tiene a la vista."""
    _, llamadas = await _motor(monkeypatch, pdfs_raw=[("HC.pdf", b"%PDF-1.4 ...")])
    system, _ = llamadas[0]
    assert ENCABEZADO not in system


# ── 4. Los códigos adicionales de un dictamen de varios códigos ─────────
@pytest.mark.asyncio
async def test_la_seccion_de_otro_codigo_tambien_lo_sabe(monkeypatch, indice):
    import app.services.glosa_service as gs
    import app.services.multi_codigo as mc

    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    sistemas: list[str] = []

    async def fake_qg(**kwargs):
        sistemas.append(kwargs["system_prompt"])
        return None

    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)

    class _Servicio:
        anthropic_key = None

    for contexto, espera in (("", True), ("═══ DOCUMENTO: HC.pdf ═══\nEPICRISIS…", False)):
        sistemas.clear()
        try:
            await mc._generar_seccion_codigo(
                servicio=_Servicio(),
                codigo="SO0101",
                codigo_principal="CL0601",
                todos_los_codigos=["CL0601", "SO0101"],
                texto_glosa=GLOSA,
                eps="ADRES-ACCIDENTES DE TRANSITO",
                valor_objetado="$ 72.000",
                contexto_pdf=contexto,
                numero_factura=FACTURA,
                numero_radicado=None,
                dias_habiles=0,
                es_extemporanea=False,
                es_ratificacion=False,
                tono="conciliador",
                proveedores_disponibles=set(),
            )
        except Exception:  # noqa: BLE001 — el resultado falso del QG no importa aquí
            pass
        assert sistemas, "la sección no llegó a llamar a la IA"
        assert (ENCABEZADO in sistemas[0]) is espera


def test_el_escrito_de_la_pantalla_tenia_la_frase():
    """La prueba de que el caso es el de la pantalla."""
    texto = re.sub(r"\s+", " ", ESCRITO_GL4683)
    assert "INCLUIDO EN LOS SOPORTES CLÍNICOS QUE OBRAN EN EL EXPEDIENTE INSTITUCIONAL" in texto
