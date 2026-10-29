"""La prueba a mano de Yesid del 28-10-2026: el papel y los textos (grupo 2).

Yesid probó «Analizar glosa» con seis glosas inventadas (ningún paciente real) y
pegó lo que devolvió la pantalla, con la IA groq/openai/gpt-oss-120b y el código
294d4772. Estas pruebas usan como respuesta simulada de la IA el texto EXACTO que
salió en la pantalla y corren el motor completo. Lo que se arregló, en palabras
del área de Cartera:

a) Caso 3 (FAMISANAR, FA0201, sin fechas). Debajo del escrito el papel decía
   «Contrato: SIN CONTRATO PACTADO» y el recuadro de la pantalla «Contrato
   vigente: CONTRATO S-13-1-03-1-04958». Las dos casillas del papel las escribe
   la IA (<contrato> y <tarifa>); el motor le pide dejarlas vacías cuando la
   causal no es de contrato ni de tarifa, pero solo las vaciaba él mismo cuando
   faltaba la fecha y el contrato ya había terminado. Ahora las vacía en toda
   causal que no toca el contrato, y en las que sí lo tocan no deja que la
   casilla diga «sin contrato» cuando el motor tiene un contrato que rige: pone
   el que el motor encontró.
b) Caso 4 (COOSALUD, ratificación). El recuadro ámbar «COMPLETE LA CUENTA DE
   TARIFA» copiaba el texto que el motor le escribe a la IA («úsalo como
   referencia», de tú) y lo cortaba a los 400 caracteres: terminaba en «…ESE
   HUS,». Ahora el recuadro lleva la referencia escrita para Cartera, de usted
   y completa.
c) Caso 2 (POLICÍA, resonancia magnética de cerebro). Yesid escribió «$ 640.00»
   y el motor leyó $ 640. La lectura se deja, pero «Lo que el motor leyó en la
   glosa» avisa que el valor parece bajo para ese CUPS y pregunta si quiso decir
   $ 640.000. No lo cambia solo y no sale en el papel.
d) Caso 1 (NUEVA EPS, SO0801). La IA escribió «ERRORES FORMLES». El corrector de
   palabras inventadas que ya tenía el motor (el paso 10, una lista fija) lleva
   ahora también las erratas que se vieron en los escritos reales del 28-10
   (FORMLES, SULETORIA, DISCUERNE…), sin tocar nombres propios, códigos ni lo que
   va entre comillas. El mismo día se probó a generar las erratas a una letra de
   distancia y cambiaba palabras que existen («HA RESTADO» → «HA PRESTADO»): se
   volvió a la lista fija (test_lo_que_mostraron_los_verificadores_28_10.py).
"""

from __future__ import annotations

import re
from datetime import date

import pytest


def corregir_palabras_mal_escritas(texto: str):
    from app.services.palabras_mal_escritas import corregir_palabras_mal_escritas as c

    return c(texto)


# ═══════════════════════════════════════════════════════════════════════
#  Lo que Yesid pegó en la pantalla (casos.md del 28-10-2026)
# ═══════════════════════════════════════════════════════════════════════

GLOSA_1 = (
    "SO0801 - Ausencia o inconsistencia en soportes que evidencian la práctica del apoyo "
    "diagnóstico - NO SE ANEXA ORDEN MEDICA NI RESULTADO DEL HEMOGRAMA - CUPS 902210 - "
    "HEMOGRAMA IV - Valor objetado: $ 23.800"
)
ESCRITO_1 = (
    "ESE HUS NO ACEPTA LA GLOSA SO0801 POR CONCEPTO DE AUSENCIA O INCONSISTENCIA EN SOPORTES "
    "QUE EVIDENCIAN LA PRÁCTICA DEL APOYO DIAGNÓSTICO, DADO QUE LA ENTIDAD RECLAMA ORDEN MEDICA "
    "Y RESULTADO DEL HEMOGRAMA. EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA ORDEN MÉDICA Y "
    "EL RESULTADO DEL HEMOGRAMA, CORRESPONDIENTES AL PROCEDIMIENTO FACTURADO CON CUPS 902210 "
    "(HEMOGRAMA IV) POR UN VALOR OBJETADO DE $ 23.800. DE CONFORMIDAD CON LA RESOLUCIÓN 1995 DE "
    "1999 ART. 1, «LA HISTORIA CLÍNICA ES UN DOCUMENTO PRIVADO, OBLIGATORIO Y SOMETIDO A "
    "RESERVA, EN EL CUAL SE REGISTRAN CRONOLÓGICAMENTE LAS CONDICIONES DE SALUD DEL PACIENTE, "
    "LOS ACTOS MÉDICOS Y LOS DEMÁS PROCEDIMIENTOS EJECUTADOS POR EL EQUIPO DE SALUD QUE "
    "INTERVIENE EN SU ATENCIÓN». ADEMÁS, LA RESOLUCIÓN 2284/2023 DEL MINISTERIO DE SALUD "
    "ESTABLECE EL MANUAL ÚNICO DE DEVOLUCIONES Y GLOSAS, DEFINIENDO LOS CÓDIGOS DE GLOSA Y EL "
    "TRÁMITE DE RESPUESTA. EN APLICACIÓN DE LA CIRCULAR 030/2013, LOS ERRORES FORMLES EN LA "
    "PRESENTACIÓN DE SOPORTES SON SUBSANABLES. POR LO EXPUESTO, SE SOLICITA EL LEVANTAMIENTO "
    "DE LA GLOSA."
)

GLOSA_2 = (
    "CO0801 - Apoyos diagnósticos no incluidos en la cobertura - EL ESTUDIO NO ESTA INCLUIDO EN "
    "EL PLAN DE SERVICIOS DE SANIDAD DE LA POLICIA NACIONAL - CUPS 883101 - RESONANCIA "
    "MAGNETICA DE CEREBRO - Valor objetado: $ 640.00"
)

GLOSA_3 = (
    "FA0201 - SE FACTURAN DOS CONSULTAS DE CONTROL POR ESPECIALISTA EL MISMO DIA CON EL MISMO "
    "PROFESIONAL Y SOLO HAY UNA NOTA DE EVOLUCION - CUPS 890302 - CONSULTA DE CONTROL POR "
    "ESPECIALISTA - Valor objetado: $ 52.000"
)
ESCRITO_3 = (
    "ESE HUS NO ACEPTA LA GLOSA FA0201 POR CONCEPTO DE FACTURACIÓN, INTERPUESTA POR FAMISANAR "
    "EPS, RESPECTO DEL SERVICIO DE CONSULTA DE CONTROL POR ESPECIALISTA, CUPS 890302, POR VALOR "
    "OBJETADO DE $ 52.000, DADO QUE LA SUPUESTA FACTURACIÓN DE DOS CONSULTAS EL MISMO DÍA CON UN "
    "SOLO INFORME NO SE CORROBORA EN LOS DOCUMENTOS PRESENTADOS Y, POR LO TANTO, NO CONFIGURA "
    "DUPLICIDAD NI INCONSISTENCIA. EN VIRTUD DE LA RESOLUCIÓN 2284/2023 DEL MINISTERIO DE SALUD, "
    "QUE ESTABLECE LOS CRITERIOS DE GLOSA Y RECHAZA LA SUPRESIÓN DE SERVICIOS SIN PRUEBA DE "
    "DUPLICIDAD, Y DE ACUERDO CON EL DECRETO 4747/2007, QUE REGLAMENTA EL PROCEDIMIENTO DE "
    "RECLAMACIÓN Y PROHÍBE EXIGIR DOCUMENTOS NO PREVISTOS, SE RECHAZA LA GLOSA PRESENTADA. "
    "ADICIONALMENTE, LA LEY 1438/2011, EN SU ARTÍCULO 57, GARANTIZA EL DERECHO A UNA RESPUESTA "
    "FUNDADA Y OPORTUNA. POR LO EXPUESTO, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
# Las dos casillas del recuadro del papel, como salieron: «Contrato: SIN CONTRATO
# PACTADO». La casilla de la tarifa no la copió Yesid; con «SIN CONTRATO» la
# etiqueta del papel la llama «Tarifa aplicada» y lo que la acompaña es SOAT pleno.
CASILLAS_3 = "<contrato>SIN CONTRATO PACTADO</contrato><tarifa>SOAT PLENO</tarifa>"

GLOSA_4 = (
    "TA0201 - SE RATIFICA LA GLOSA: LA TARIFA APLICADA CORRESPONDE AL CONTRATO VIGENTE Y SE "
    "CITA A CONCILIACION - CUPS 890302 - CONSULTA DE CONTROL POR ESPECIALISTA - Valor "
    "objetado: $ 9.800"
)

GLOSA_6 = (
    "TA0201 - DIFERENCIA EN EL VALOR DE LA CONSULTA. LA TARIFA FACTURADA NO CORRESPONDE A LA "
    "PACTADA EN EL CONTRATO - CUPS 890202 - CONSULTA DE PRIMERA VEZ POR MEDICINA ESPECIALIZADA "
    "- Valor objetado: $ 85.000"
)
ESCRITO_6 = (
    "ESE HUS NO ACEPTA LA GLOSA TA0201 POR CONCEPTO DE DIFERENCIA EN EL VALOR DE LA CONSULTA, "
    "INTERPUESTA POR FAMISANAR EPS, RESPECTO DEL SERVICIO DE CONSULTA DE PRIMERA VEZ POR "
    "MEDICINA ESPECIALIZADA, CUPS 890202, POR VALOR OBJETADO DE $85.000. DADO QUE EL VALOR "
    "PACTADO EN EL CONTRATO S-13-1-03-1-04958 ES $254.500, CORRESPONDE A LA TARIFA PROPIA DEL "
    "ANEXO TARIFARIO 2026, Y EL TRÁMITE SE REALIZÓ EN 0 DÍAS HÁBILES DENTRO DEL PLAZO, LA "
    "RECLAMACIÓN ES IMPROCEDENTE. EL CÓDIGO DE COMERCIO ART. 871 ESTABLECE QUE LOS CONTRATOS SE "
    "EJECUTAN DE BUENA FE, OBLIGANDO A RESPECTAR LO PACTADO. EL CÓDIGO CIVIL ART. 1602 DISPONE "
    "QUE TODO CONTRATO LEGALMENTE CELEBRADO ES LEY PARA LAS PARTES. ADEMÁS, LA RESOLUCIÓN "
    "2284/2023 DEL MINISTERIO DE SALUD REGULA EL PROCEDIMIENTO DE GLOSAS Y CONFIRMA LA "
    "TIPICIDAD DE LA CAUSAL TA0201. EN VIRTUD DE LO ANTERIOR, SE SOLICITA EL LEVANTAMIENTO DE LA "
    "GLOSA INMEDIATA."
)


# ═══════════════════════════════════════════════════════════════════════
#  El motor completo, con la IA simulada
# ═══════════════════════════════════════════════════════════════════════


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


async def _analizar(monkeypatch, eps, glosa, escrito, casillas="", contratos_db=None, **datos):
    """El motor completo con la IA simulada: devuelve (resultado, [(system, user)]).

    `contratos_db` es la tabla de contratos cargada en el PC: en una glosa de tarifa,
    con ella la escribe la IA; sin ella, el texto fijo de «sin contrato».
    """
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    # P-45 (29-10-2026): la fecha del servicio sale del RIPS, no de la radicación.
    from tests.test_services.rips_de_prueba import rips_de

    _rips = rips_de(datos.get("fecha_radicacion"))
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: _rips)
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    llamadas: list[tuple[str, str]] = []

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        llamadas.append((system, user))
        return (
            f"<paciente>N/A</paciente>{casillas}<argumento>{escrito}</argumento>",
            "groq/openai/gpt-oss-120b",
        )

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    data = GlosaInput(
        eps=eps,
        etapa=datos.pop("etapa", "RESPUESTA A GLOSA"),
        tabla_excel=glosa,
        valor_aceptado="0",
        **datos,
    )
    res = await gs.GlosaService(groq_api_key=None).analizar(data, contratos_db=contratos_db or {})
    return res, llamadas


def _casilla(dictamen: str, etiqueta: str) -> str | None:
    """Lo que dice una casilla del recuadro del servicio, o None si no está."""
    m = re.search(rf"<b>{etiqueta}:</b>\s*([^<]*)</div>", dictamen or "")
    return m.group(1).strip() if m else None


# ═══════════════════════════════════════════════════════════════════════
#  a) El recuadro del papel no contradice el contrato que tiene el motor
# ═══════════════════════════════════════════════════════════════════════


@pytest.mark.asyncio
async def test_caso_3_el_papel_no_dice_sin_contrato(monkeypatch):
    """FA0201 no es causal de contrato ni de tarifa: las casillas van vacías, con
    fecha o sin ella, como le pide el BLOQUE 1 a la IA (MG-06)."""
    res, llamadas = await _analizar(
        monkeypatch, "FAMISANAR EPS", GLOSA_3, ESCRITO_3, casillas=CASILLAS_3
    )
    assert "Deja vacíos <contrato> y <tarifa>" in llamadas[0][1]
    papel = res.dictamen or ""
    assert "SIN CONTRATO PACTADO" not in papel
    assert _casilla(papel, "Contrato") is None
    assert _casilla(papel, "Tarifa aplicada") is None
    assert _casilla(papel, "Tarifa pactada") is None
    # El servicio sí sigue en el recuadro.
    assert "CUPS 890302" in (_casilla(papel, "Servicio objetado") or "")
    # Y el auditor ve qué se le quitó al recuadro.
    assert any("no es de contrato ni de tarifa" in c for c in res.correcciones or [])


@pytest.mark.asyncio
async def test_caso_3_con_fecha_tampoco(monkeypatch):
    res, _ = await _analizar(
        monkeypatch,
        "FAMISANAR EPS",
        GLOSA_3,
        ESCRITO_3,
        casillas=CASILLAS_3,
        fecha_radicacion=date(2026, 9, 15),
    )
    assert _casilla(res.dictamen, "Contrato") is None
    assert "SIN CONTRATO PACTADO" not in (res.dictamen or "")


@pytest.mark.asyncio
async def test_sin_casillas_no_se_anota_nada(monkeypatch):
    """La IA que obedece (casillas vacías) no deja nota de corrección."""
    res, _ = await _analizar(monkeypatch, "FAMISANAR EPS", GLOSA_3, ESCRITO_3)
    assert _casilla(res.dictamen, "Contrato") is None
    assert not any("no es de contrato ni de tarifa" in c for c in res.correcciones or [])


@pytest.mark.asyncio
async def test_en_una_glosa_de_tarifa_la_casilla_dice_el_contrato_del_motor(monkeypatch):
    """La glosa del caso 6 (TA0201, FAMISANAR), con la fecha: el motor tiene el
    contrato S-13-1-03-1-04958, que rige. Si la IA escribe «SIN CONTRATO PACTADO»
    en la casilla, el papel dice el contrato que el motor encontró, no «sin
    contrato»."""
    res, llamadas = await _analizar(
        monkeypatch,
        "FAMISANAR EPS",
        GLOSA_6,
        ESCRITO_6,
        casillas=CASILLAS_3,
        contratos_db={"FAMISANAR EPS": "CONTRATO S-13-1-03-1-04958"},
        fecha_radicacion=date(2026, 9, 15),
    )
    assert llamadas, "la escribió la IA, como en la pantalla de Yesid"
    papel = res.dictamen or ""
    assert "SIN CONTRATO PACTADO" not in papel
    assert "S-13-1-03-1-04958" in (_casilla(papel, "Contrato") or "")
    tarifa = _casilla(papel, "Tarifa pactada") or ""
    assert "SOAT UVB VIGENTE -5 %" in tarifa
    assert "SOAT PLENO" not in tarifa
    assert any("el motor tiene el contrato" in c for c in res.correcciones or [])


@pytest.mark.asyncio
async def test_caso_6_sin_fechas_la_casilla_no_afirma_lo_que_se_le_frena_al_escrito(monkeypatch):
    """Caso 6 tal como lo probó Yesid: sin fechas. Al juntar los arreglos del 28-10,
    el papel salía con «Tarifa pactada: SOAT UVB VIGENTE -5 %» en el recuadro y, en
    el mismo papel, NO LISTO porque el escrito afirmaba la tarifa del contrato sin
    la fecha del servicio (MG-12). Sin la fecha, la casilla dice «NO DETERMINADO»,
    ni «sin contrato» ni la tarifa pactada, como con el contrato terminado."""
    from app.services.glosa_ia_prompts import CONTRATO_SIN_FECHA, TARIFA_SIN_FECHA

    res, llamadas = await _analizar(
        monkeypatch,
        "FAMISANAR EPS",
        GLOSA_6,
        ESCRITO_6,
        casillas=CASILLAS_3,
        contratos_db={"FAMISANAR EPS": "CONTRATO S-13-1-03-1-04958"},
    )
    assert llamadas
    papel = res.dictamen or ""
    assert "SIN CONTRATO PACTADO" not in papel
    assert (_casilla(papel, "Contrato") or "").upper() == CONTRATO_SIN_FECHA.upper()
    for etiqueta in ("Tarifa pactada", "Tarifa aplicada"):
        assert "SOAT UVB VIGENTE -5 %" not in (_casilla(papel, etiqueta) or "")
    assert TARIFA_SIN_FECHA.upper() in papel.upper()
    correcciones = res.correcciones or []
    assert not any("el motor tiene el contrato que rige" in c for c in correcciones)
    assert any("S-13-1-03-1-04958" in c and "no se sabe si cubría" in c for c in correcciones)
    # El freno del grupo 1 sigue: el escrito queda NO LISTO por afirmar la tarifa.
    assert any("NO listo para radicar" in c for c in correcciones)


@pytest.mark.asyncio
async def test_sin_fecha_y_con_el_contrato_vencido_sigue_no_determinado(monkeypatch):
    """La regla del 14-10 (MG-12) no cambia: NUEVA EPS, sin fecha y con el
    contrato vencido, en una glosa de tarifa, «NO DETERMINADO», nunca «sin
    contrato»."""
    from app.services.glosa_ia_prompts import CONTRATO_SIN_FECHA

    glosa = GLOSA_6.replace("CUPS 890202", "CUPS 902210")
    res, llamadas = await _analizar(
        monkeypatch,
        "NUEVA EPS",
        glosa,
        ESCRITO_6,
        casillas=CASILLAS_3,
        contratos_db={"NUEVA EPS": "02-01-06-00077-2017"},
    )
    assert llamadas
    assert (_casilla(res.dictamen, "Contrato") or "").upper() == CONTRATO_SIN_FECHA.upper()


# ═══════════════════════════════════════════════════════════════════════
#  b) El recuadro ámbar, de usted y sin cortar
# ═══════════════════════════════════════════════════════════════════════


def _recuadro_ambar(dictamen: str) -> str:
    i = dictamen.index("COMPLETE LA CUENTA")
    fin = dictamen.index("</div>", i)
    return dictamen[i:fin]


@pytest.mark.asyncio
async def test_caso_4_el_recuadro_ambar_es_de_usted_y_completo(monkeypatch):
    res, llamadas = await _analizar(
        monkeypatch,
        "COOSALUD",
        GLOSA_4,
        "NO SE USA: ES TEXTO FIJO",
        etapa="RATIFICACION",
        fecha_radicacion=date(2026, 9, 15),
        fecha_recepcion=date(2026, 10, 28),
    )
    assert res.modelo_ia == "texto_fijo" and llamadas == []
    recuadro = _recuadro_ambar(res.dictamen or "")
    assert "Como referencia, el tarifario oficial da:" in recuadro
    assert "$254.500" in recuadro
    assert "úsalo" not in recuadro
    assert "úselo como referencia" in recuadro
    # Completo: la frase termina, no queda colgando en «…ESE HUS,».
    assert "ESE HUS,</p>" not in recuadro.replace(" ", "")
    assert "y no lo llame tarifa pactada." in recuadro


def test_la_referencia_para_cartera_no_tutea():
    from app.services.tarifas_oficiales import contexto_de_los_cups_del_texto

    tuteo = re.compile(
        r"\b(?:úsalo|usa|escribe|afirmes|mezcles|indica|aplica|lleva|muestra|escribas|"
        r"compáralos|dilo)\b",
        re.IGNORECASE,
    )
    # Tarifa propia y SOAT (883101), por niveles y cirugía si las hay, y varios CUPS.
    for texto in (GLOSA_4, GLOSA_2, "TA0201 CUPS 883101 Y CUPS 902210 Y CUPS 890302", "740001"):
        auditor = contexto_de_los_cups_del_texto(texto, para_el_auditor=True)
        assert auditor, texto
        assert not tuteo.search(auditor), (texto, tuteo.search(auditor).group(0))
        # Lo que se le entrega a la IA no cambia: el motor lee sus totales.
        ia = contexto_de_los_cups_del_texto(texto)
        assert ia != auditor


def test_la_referencia_para_cartera_trae_las_mismas_cifras():
    from app.services.tarifas_oficiales import (
        contexto_de_los_cups_del_texto,
        totales_soat_del_bloque,
    )

    for texto in (GLOSA_2, "740001"):
        ia = contexto_de_los_cups_del_texto(texto)
        auditor = contexto_de_los_cups_del_texto(texto, para_el_auditor=True)
        cifras = set(re.findall(r"\$[\d.]+", ia))
        assert cifras and cifras == set(re.findall(r"\$[\d.]+", auditor)), texto
        assert totales_soat_del_bloque(ia) == totales_soat_del_bloque(auditor)


# ═══════════════════════════════════════════════════════════════════════
#  c) El valor objetado que parece bajo para el servicio
# ═══════════════════════════════════════════════════════════════════════


def test_caso_2_el_aviso_del_valor_bajo():
    from app.services.tarifas_oficiales import aviso_valor_objetado_bajo

    aviso = aviso_valor_objetado_bajo(640, "883101")
    assert aviso.startswith("Revise el valor objetado: $ 640 parece bajo para ")
    assert "RESONANCIA MAGNETICA DE CEREBRO" in aviso.upper()
    assert "$ 3.924.200" in aviso  # la tarifa SOAT plena 2026 del CUPS
    assert "¿Quiso decir $ 640.000?" in aviso
    assert "El motor no lo cambió" in aviso


@pytest.mark.parametrize(
    "valor,cups",
    [
        (23_800, "902210"),  # caso 1: hemograma
        (640_000, "883101"),  # caso 2 bien escrito
        (52_000, "890302"),  # caso 3
        (9_800, "890302"),  # caso 4: diferencia de tarifa, es una parte
        (66_000, "890202"),  # caso 5
        (85_000, "890202"),  # caso 6
        (3, "883101"),  # un ajuste al peso: ni con los miles sería la resonancia
        (0, "883101"),
        (640, ""),  # sin CUPS no hay con qué comparar
        (640, "999999"),  # CUPS que el motor no conoce
    ],
)
def test_sin_aviso_cuando_no_hay_motivo(valor, cups):
    from app.services.tarifas_oficiales import aviso_valor_objetado_bajo

    assert aviso_valor_objetado_bajo(valor, cups) == ""


def test_con_el_facturado_compara_contra_lo_facturado():
    from app.services.tarifas_oficiales import aviso_valor_objetado_bajo

    aviso = aviso_valor_objetado_bajo(640, "", valor_facturado=640_000)
    assert "lo facturado" in aviso and "$ 640.000" in aviso
    assert "¿Quiso decir $ 640.000?" in aviso
    # Lo objetado nunca pasa lo facturado: ahí no se sugiere los miles.
    assert aviso_valor_objetado_bajo(640, "", valor_facturado=50_000) == ""
    assert aviso_valor_objetado_bajo(64_000, "", valor_facturado=640_000) == ""


@pytest.mark.asyncio
async def test_el_aviso_no_sale_en_el_papel(monkeypatch):
    escrito = (
        "ESE HUS NO ACEPTA LA GLOSA CO0801 POR CONCEPTO DE COBERTURA, RESPECTO DEL ESTUDIO DE "
        "RESONANCIA MAGNÉTICA DE CEREBRO CON CUPS 883101, POR VALOR OBJETADO DE $ 640. SE "
        "SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    res, _ = await _analizar(monkeypatch, "POLICIA NACIONAL", GLOSA_2, escrito)
    assert "Quiso decir" not in (res.dictamen or "")


# ═══════════════════════════════════════════════════════════════════════
#  d) Las palabras mal escritas que se vieron de verdad
# ═══════════════════════════════════════════════════════════════════════


@pytest.mark.asyncio
async def test_caso_1_el_papel_dice_errores_formales(monkeypatch):
    res, _ = await _analizar(monkeypatch, "NUEVA EPS", GLOSA_1, ESCRITO_1)
    papel = res.dictamen or ""
    assert "FORMLES" not in papel
    assert "LOS ERRORES FORMALES EN LA PRESENTACIÓN DE SOPORTES SON SUBSANABLES" in papel
    assert any("FORMLES" in c and "FORMALES" in c for c in res.correcciones or [])


@pytest.mark.parametrize(
    "mal,bien",
    [
        ("LOS ERRORES FORMLES", "LOS ERRORES FORMALES"),  # caso 1 de la prueba a mano
        ("LOS ERRORES FORMLES DE LA GLOSA SO0801", "LOS ERRORES FORMALES DE LA GLOSA SO0801"),
        ("LA RESOLUCON 2284", "LA RESOLUCIÓN 2284"),
        ("los errores formles", "los errores formales"),  # en minúscula
    ],
)
def test_corrige_las_erratas_de_la_lista(mal, bien):
    texto, cambios = corregir_palabras_mal_escritas(mal)
    assert texto == bien
    assert len(cambios) == 1


@pytest.mark.parametrize(
    "texto",
    [
        # Nombres propios, entidades y códigos
        "FAMISANAR EPS, COOSALUD, SANITAS, NUEVA EPS, POLICIA NACIONAL, ASMET SALUD",
        "SO0801 TA0201 CUPS 902210 CONTRATO S-13-1-03-1-04958 HUS0000999931 890302H",
        "Clinica Chicamocha y Fundacion Oftalmologica de Santander",  # nombre propio
        # Palabras que existen y están a una letra de una palabra frecuente
        "LA FORMA DEL ESCRITO",
        "EL HOSPITAL SOPORTA LA CARGA",
        "LAS GLOSAS Y LA GLOSA",
        "EL SOPORTE Y LOS SOPORTES",
        "LAS NORMAS Y LA NORMA",
        "LA CIRCULAR QUE CIRCULA",
        "LA RESPUESTA REPUESTA",
        "EL ERROR FORMAL",
        "LA RESOLUCION SIN TILDE Y EL ARTICULO SIN TILDE",
        # Una errata que no está en la lista no se adivina (GLOSA o GLOSAS)
        "LA GLOSSA SO0801",
        # Lo que va entre comillas es una cita: no se toca
        "«LOS ERRORES FORMLES SON SUBSANABLES»",
        '"LOS ERRORES FORMLES SON SUBSANABLES"',
        # Ni lo que va dentro de una etiqueta
        '<div style="FORMLES">X</div>',
    ],
)
def test_no_toca_lo_que_esta_bien(texto):
    assert corregir_palabras_mal_escritas(texto) == (texto, [])


def test_el_diccionario_de_siempre_sigue():
    """La lista fija del paso 10 («Typos inventados por la IA») se mudó, no se fue."""
    texto, _ = corregir_palabras_mal_escritas(
        "LA NORMA DISPUSIO QUE EL PAGO SE HAGA REINTEGRAMENTE, CONFIGURANDO UN INCUMPLIMIENTO"
    )
    assert texto == "LA NORMA DISPONE QUE EL PAGO SE HAGA ÍNTEGRAMENTE, CONFIGURA UN INCUMPLIMIENTO"


def test_no_cambia_nada_en_los_papeles_reales_del_juego_dorado():
    """Mandamiento 12: contra lo que de verdad salió del motor. Ninguna palabra de
    los papeles reales grabados cambia, salvo erratas que de verdad lo son."""
    import json
    from pathlib import Path

    raiz = Path(__file__).resolve().parents[2]
    dorado = json.loads((raiz / "tests" / "golden" / "casos_glosas.json").read_text("utf-8"))
    cambios_vistos: set[tuple[str, str]] = set()
    for papel in dorado["papeles_reales"]:
        texto = json.dumps(papel, ensure_ascii=False)
        _, cambios = corregir_palabras_mal_escritas(texto)
        cambios_vistos |= set(cambios)
    assert cambios_vistos == set(), cambios_vistos


class _Indice:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {"construyendo": False}


@pytest.mark.asyncio
async def test_la_autocritica_tampoco_deja_la_errata(monkeypatch):
    """La autocrítica reescribe el escrito y vuelve a pasar las limpiezas: esta
    también, porque la errata puede llegar en la versión reescrita."""
    import app.services.dictamen_directo as dd
    import app.services.glosa_service as gs
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    debil = (
        "ESE HUS NO ACEPTA LA GLOSA CO0801 POR CONCEPTO DE APOYOS DIAGNÓSTICOS NO INCLUIDOS EN "
        "LA COBERTURA, RESPECTO DEL ECOCARDIOGRAMA TRANSTORÁCICO CON CUPS 881202 POR $ 310.000. "
        "EL HOSPITAL NO COMPARTE LA OBJECIÓN. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    refinada = debil.replace(
        " SE SOLICITA",
        " LA LEY 1751 DE 2015 GARANTIZA LA INTEGRALIDAD DE LA ATENCIÓN Y LOS ERRORES FORMLES "
        "SON SUBSANABLES. SE SOLICITA",
    )
    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(sas, "get_indexer", lambda: _Indice())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    pedidos: list[str] = []

    async def fake(self, system, user, eps="", codigo="", **k):
        if "El dictamen que generaste tiene un score de calidad" in user:
            pedidos.append(user)
            return f"<paciente>N/A</paciente><argumento>{refinada}</argumento>", "groq"
        return f"<paciente>N/A</paciente><argumento>{debil}</argumento>", "groq"

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake)
    servicio = gs.GlosaService(groq_api_key=None)
    servicio.groq = object()  # como en el PC: hay IA, la autocrítica corre
    data = GlosaInput(
        eps="SANITAS",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=(
            "CO0801 - Apoyos diagnósticos no incluidos en la cobertura - SE GLOSA POR SER UN "
            "SERVICIO NO INCLUIDO EN EL PLAN DE BENEFICIOS EN SALUD - CUPS 881202 - "
            "ECOCARDIOGRAMA TRANSTORACICO - Valor objetado: $ 310.000"
        ),
        valor_aceptado="0",
        numero_factura="HUS9950303000",
    )
    res = await servicio.analizar(data, contratos_db={})
    assert pedidos, "la autocrítica no corrió"
    papel = (res.dictamen or "").upper()
    assert "GARANTIZA LA INTEGRALIDAD" in papel, "se quedó el escrito anterior"
    assert "FORMLES" not in papel and "LOS ERRORES FORMALES SON SUBSANABLES" in papel


@pytest.mark.asyncio
async def test_p135_sin_fechas_la_casilla_no_afirma_el_contrato_que_escribio_la_ia(monkeypatch):
    """P-135 (MG-16: Yesid delegó en Claude las preguntas abiertas, 28-10-2026). Sin
    ninguna fecha del servicio y con el contrato de hoy vigente, aunque la IA haya
    escrito el contrato y su tarifa en las casillas, el recuadro dice «NO
    DETERMINADO», como con el contrato terminado."""
    from app.services.glosa_ia_prompts import CONTRATO_SIN_FECHA, TARIFA_SIN_FECHA

    res, llamadas = await _analizar(
        monkeypatch,
        "FAMISANAR EPS",
        GLOSA_6,
        ESCRITO_6,
        casillas=(
            "<contrato>CONTRATO S-13-1-03-1-04958</contrato><tarifa>SOAT UVB VIGENTE -5 %</tarifa>"
        ),
        contratos_db={"FAMISANAR EPS": "CONTRATO S-13-1-03-1-04958"},
    )
    assert llamadas
    papel = res.dictamen or ""
    assert (_casilla(papel, "Contrato") or "").upper() == CONTRATO_SIN_FECHA.upper()
    for etiqueta in ("Tarifa pactada", "Tarifa aplicada"):
        assert "SOAT UVB VIGENTE -5 %" not in (_casilla(papel, etiqueta) or "")
    assert TARIFA_SIN_FECHA.upper() in papel.upper()
