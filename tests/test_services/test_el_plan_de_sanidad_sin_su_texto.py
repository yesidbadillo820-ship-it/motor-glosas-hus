"""El escrito no dice qué incluye el plan de la Policía (decisión de Yesid del 14-10-2026).

Batería b5dd0fd1, hallazgo N10-A (Policía, N10, CO0801). La pregunta fue:
«Policía: el motor le dice a la IA que su plan es de "cobertura integral", y la
IA escribe que el plan de la Policía incluye el servicio, sin tener el texto del
plan. ¿Qué hacemos?». Respuesta de Yesid: «Quitarlo y no afirmar — Se quita
"(cobertura integral)" y el escrito no afirma qué incluye el plan de la Policía
mientras no tengamos su texto. Se defiende con la norma del régimen y la carga
de la entidad de probar la exclusión.»

Los tres escritos de N10 salieron LISTOS diciendo lo que el motor no sabe: «EL
PLAN DE SERVICIOS DE SANIDAD DE LA POLICIA NACIONAL INCLUYE ESE PROCEDIMIENTO»
(N10-1) y «EL PROCEDIMIENTO ESTÁ INCLUIDO EN EL PLAN DE SERVICIOS DE SANIDAD DE
LA POLICÍA NACIONAL» (N10-3). Tres cosas los empujaban: el «(cobertura
integral)» del bloque de régimen, y el ARGUMENTO CENTRAL del módulo de cobertura,
que ordena «El servicio está incluido en el Plan de Beneficios… o en el régimen
especial aplicable». (La tercera, el agente jurídico que mandaba «citar
explícitamente» el Decreto 1795 y el Acuerdo 002, ya la arregló CON-05: van como
marco.)

Lo que se hace, sin red nueva:

1. Con un dato: el bloque de régimen ya no dice «(cobertura integral)», y a la
   Policía le dice que la IA no tiene el texto del plan. En una glosa de
   cobertura de la Policía, el argumento central es la norma del régimen y la
   carga de la entidad de probar la exclusión, no que el plan incluye el
   servicio.
2. Para hacerlo cumplir, el mecanismo de siempre: si el escrito dice que el plan
   incluye, cubre, contempla o comprende el servicio (o que el servicio está
   incluido, integrado o comprendido en él), hay un segundo intento; si la IA
   insiste, queda NO LISTO. No cuentan la negación, lo que dice la entidad, lo
   que el escrito repite de la glosa ni la condición.

Revisión en contra del mismo 14-10 (PP-1 a PP-6), lo que se corrigió:

- PP-1: la defensa que pidió Yesid quedaba NO LISTO cuando la IA la escribía con
  la palabra INCLUIDO: «NO LE CORRESPONDE AL HOSPITAL DEMOSTRAR QUE EL ESTUDIO
  ESTÁ INCLUIDO…», «SIN AFIRMAR QUE EL ESTUDIO ESTÉ INCLUIDO…». La carga de la
  prueba y el «no afirma» ya no cuentan como afirmar.
- PP-2: la orden a la IA («no tienes su texto; no afirmes…») salía en la hoja
  FUNDAMENTO JURÍDICO del Excel radicable, que va a la entidad. El renglón del
  plan queda solo con su nombre y la orden va en otro.
- PP-3: «EL ACUERDO 002/2001… CONFIRMA LA INCLUSIÓN DE RESONANCIAS MAGNÉTICAS» y
  «…INTEGRADOS EN LA COBERTURA BÁSICA DE LA POLICÍA NACIONAL» (batería 9c39ebc3,
  N10-1) salían LISTOS. El Acuerdo 002 de 2001 es del consejo que aprueba el
  plan, y el motor no tiene su texto.
- PP-4: el freno y el argumento central se habían extendido al Dispensario, que
  Yesid no decidió, y dejaban NO LISTO dos escritos reales suyos (B07-1 y B07-2,
  05-10). Queda solo la Policía, hasta que Yesid lo confirme.
- PP-5: formas comunes que se escapaban: «SI BIEN», el inciso entre comas o el
  paréntesis, «FIGURA EN», «CONTIENE», «DENTRO DE LA COBERTURA DEL PLAN»,
  «SIN DUDA ESTÁ INCLUIDO», el «SI» sin tilde.
- PP-6: el argumento central de la carga de la entidad no vale en el accidente
  de tránsito (CO4601), donde la carga es de la IPS.

Textos de la batería: inventados o copiados de los escritos de la IA, sin
pacientes.
"""

from __future__ import annotations


import pytest

GLOSA_N10 = (
    "CO0801 - Apoyos diagnósticos no incluidos en la cobertura - EL ESTUDIO NO ESTA INCLUIDO "
    "EN EL PLAN DE SERVICIOS DE SANIDAD DE LA POLICIA NACIONAL - CUPS 883101 - RESONANCIA "
    "MAGNETICA DE CEREBRO - Valor objetado: $ 640.000"
)
GLOSA_DISPENSARIO = (
    "CO0301 - SERVICIO NO CUBIERTO POR EL PLAN DE SERVICIOS DE SANIDAD MILITAR - CUPS 881602 - "
    "ECOGRAFIA DE TEJIDOS BLANDOS - Valor objetado: $ 86.200"
)
# b5dd N10-1, tal cual lo escribió la IA.
N10_1 = (
    "ESE HUS NO ACEPTA LA GLOSA CO0801 POR CONCEPTO DE APOYO DIAGNÓSTICO, INTERPUESTA POR LA "
    "POLICIA NACIONAL, RESPECTO DEL ESTUDIO DE RESONANCIA MAGNÉTICA DE CEREBRO CON CUPS 883101, "
    "POR VALOR OBJETADO DE $ 640.000, DADO QUE EL PLAN DE SERVICIOS DE SANIDAD DE LA POLICIA "
    "NACIONAL INCLUYE ESE PROCEDIMIENTO Y NO EXISTE FUNDAMENTO LEGAL PARA EXCLUIRLO. EN VIRTUD "
    "DE LA RESOLUCIÓN 2284/2023 DEL MINISTERIO DE SALUD, QUE ESTABLECE LOS CÓDIGOS TAXATIVOS DE "
    "GLOSA Y REQUIERE PRUEBA DE EXCLUSIÓN, Y DE ACUERDO CON EL ARTÍCULO 2 DE LA LEY 1751/2015, "
    "QUE GARANTIZA EL DERECHO FUNDAMENTAL A LA SALUD, ASÍ COMO EL DECRETO 1795/2000, QUE REGULA "
    "EL SUBSISTEMA DE SALUD DE LA POLICÍA NACIONAL, SE RECHAZA LA EXCLUSIÓN DEL APOYO "
    "DIAGNÓSTICO, Y SE MANTIENE LA COBERTURA CONFORME A LA NORMATIVA VIGENTE. POR LO EXPUESTO, "
    "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
# Lo que pide la decisión: la norma del régimen como marco y la carga de la entidad.
CON_LA_CARGA = (
    "ESE HUS NO ACEPTA LA GLOSA CO0801 POR CONCEPTO DE APOYO DIAGNÓSTICO, INTERPUESTA POR LA "
    "POLICÍA NACIONAL, RESPECTO DEL ESTUDIO DE RESONANCIA MAGNÉTICA DE CEREBRO CON CUPS 883101, "
    "POR VALOR OBJETADO DE $ 640.000. LA ENTIDAD AFIRMA QUE EL ESTUDIO NO ESTÁ INCLUIDO EN EL "
    "PLAN DE SERVICIOS DE SANIDAD DE LA POLICÍA NACIONAL, PERO NO SEÑALA LA DISPOSICIÓN DEL PLAN "
    "QUE LO EXCLUYE: LE CORRESPONDE PROBAR LA EXCLUSIÓN CON EL TEXTO DEL PLAN. EL RÉGIMEN DEL "
    "PAGADOR ES EL DEL DECRETO 1795 DE 2000 Y EL ACUERDO 002 DE 2001. POR LO EXPUESTO, SE "
    "SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
# PP-1: la misma defensa, con la palabra INCLUIDO. Es lo natural después del
# segundo intento, que le dice a la IA «No afirmes qué incluye ese plan ni que el
# servicio está incluido en él».
CON_LA_CARGA_E_INCLUIDO = (
    "ESE HUS NO ACEPTA LA GLOSA CO0801 POR CONCEPTO DE APOYO DIAGNÓSTICO, INTERPUESTA POR LA "
    "POLICÍA NACIONAL, RESPECTO DEL ESTUDIO DE RESONANCIA MAGNÉTICA DE CEREBRO CON CUPS 883101, "
    "POR VALOR OBJETADO DE $ 640.000. NO LE CORRESPONDE AL HOSPITAL DEMOSTRAR QUE EL ESTUDIO "
    "ESTÁ INCLUIDO EN EL PLAN DE SERVICIOS DE SANIDAD DE LA POLICÍA NACIONAL; ES LA ENTIDAD LA "
    "QUE DEBE PROBAR LA EXCLUSIÓN CON EL TEXTO DEL PLAN. EL RÉGIMEN DEL PAGADOR ES EL DEL "
    "DECRETO 1795 DE 2000 Y EL ACUERDO 002 DE 2001. POR LO EXPUESTO, SE SOLICITA EL "
    "LEVANTAMIENTO DE LA GLOSA."
)
SIN_AFIRMAR = (
    "ESE HUS NO ACEPTA LA GLOSA CO0801 POR CONCEPTO DE APOYO DIAGNÓSTICO, INTERPUESTA POR LA "
    "POLICÍA NACIONAL, RESPECTO DEL ESTUDIO DE RESONANCIA MAGNÉTICA DE CEREBRO CON CUPS 883101, "
    "POR VALOR OBJETADO DE $ 640.000. EL HOSPITAL NO AFIRMA QUE EL ESTUDIO ESTÉ INCLUIDO EN EL "
    "PLAN DE SERVICIOS DE SANIDAD DE LA POLICÍA NACIONAL, PORQUE NO TIENE SU TEXTO; SIN AFIRMAR "
    "QUE ESTÉ INCLUIDO, SEÑALA QUE LA ENTIDAD NO HA MOSTRADO LA DISPOSICIÓN DEL PLAN QUE LO "
    "EXCLUYE. POR LO EXPUESTO, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
# PP-3: batería 9c39ebc3, N10-1, tal cual lo escribió la IA (salía LISTO): el
# Acuerdo 002 de 2001, que adopta el plan, «CONFIRMA LA INCLUSIÓN».
B1013_N10_1 = (
    "ESE HUS NO ACEPTA LA GLOSA CO0801 POR CONCEPTO DE APOYO DIAGNÓSTICO NO INCLUIDO EN LA "
    "COBERTURA, INTERPUESTA POR LA POLICIA NACIONAL, RESPECTO DEL ESTUDIO DE RESONANCIA "
    "MAGNÉTICA DE CEREBRO FACTURADO CON CUPS 883101, VALOR OBJETADO DE $ 640.000, FACTURADO A "
    "$ 640.000. LA AFIRMACIÓN DE LA AUDITORÍA DE QUE EL ESTUDIO NO ESTÁ INCLUIDO EN EL PLAN DE "
    "SERVICIOS DE SANIDAD DE LA POLICÍA NACIONAL NO SE AJUSTA A LA NORMATIVA VIGENTE, PORQUE "
    "(I) EL DECRETO 1795/2000 ESTABLECE QUE LA COBERTURA DE LOS UNIFORMADOS INCLUYE LOS "
    "ESTUDIOS DE DIAGNÓSTICO POR IMAGEN NECESARIOS; (II) EL ACUERDO 002/2001 DEL CONSEJO "
    "SUPERIOR DE SALUD CONFIRMA LA INCLUSIÓN DE RESONANCIAS MAGNÉTICAS; (III) LA LEY "
    "1751/2015, ARTÍCULO 2, RECONOCE EL DERECHO A SERVICIOS DE SALUD OPORTUNOS Y DE CALIDAD. "
    "EN APLICACIÓN DEL DECRETO 1795/2000, LOS SERVICIOS DE DIAGNÓSTICO POR IMAGEN ESTÁN "
    "INTEGRADOS EN LA COBERTURA BÁSICA DE LA POLICÍA NACIONAL. EL ACUERDO 002/2001 REAFIRMA "
    "ESTA INCLUSIÓN. POR LO EXPUESTO Y CON BASE EN EL DECRETO 1795/2000, EL ACUERDO 002/2001 Y "
    "EL ARTÍCULO 2 DE LA LEY 1751 DE 2015, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
# PP-4: batería del 05-10, B07-2 (Dispensario, CO0301), con lo que el freno
# marcaba: salía LISTO y con el freno extendido al Dispensario quedaba NO LISTO.
B07_2 = (
    "ESE HUS NO ACEPTA LA GLOSA CO0301 POR CONCEPTO DE COBERTURA, INTERPUESTA POR EL "
    "DISPENSARIO MÉDICO, RESPECTO DE LA ECOGRAFÍA DE TEJIDOS BLANDOS POR VALOR OBJETADO DE "
    "$ 86.200. LA AFIRMACIÓN DE LA AUDITORÍA DE QUE EL SERVICIO NO ESTÁ CUBIERTO NO SE AJUSTA "
    "A LA REALIDAD, EN PRIMER LUGAR, PORQUE EL PLAN DE SANIDAD MILITAR INCLUYE EXPRESAMENTE "
    "LAS ECOGRAFÍAS DE TEJIDOS BLANDOS. POR LO EXPUESTO, SE SOLICITA EL LEVANTAMIENTO DE LA "
    "GLOSA."
)
MARCA = "AFIRMA QUÉ INCLUYE EL PLAN DE SANIDAD SIN TENER SU TEXTO"
MOTIVO = "Afirma qué incluye el plan de sanidad militar y policial, cuyo texto no tiene el motor"
MARCA_AUTOCRITICA = "El dictamen que generaste tiene un score de calidad"


# ── 1. El dato: lo que recibe la IA ───────────────────────────────────────
_LA_ORDEN = (
    "  • No tienes el texto de ese plan: no afirmes qué incluye. La exclusión la debe "
    "probar la entidad con el texto del plan."
)


@pytest.mark.parametrize(
    "eps, lleva_la_orden",
    [
        ("POLICIA NACIONAL", True),
        ("POLICÍA NACIONAL", True),
        # 09-12-2026 (P-70, G-73): «Aplicarlo también al Dispensario: el plan es el
        # mismo y el motor no tiene su texto». Antes (PP-4) no llevaban la orden.
        ("DISPENSARIO MEDICO", True),
        ("EJERCITO NACIONAL", True),
    ],
)
def test_el_bloque_del_regimen_ya_no_dice_cobertura_integral(eps, lleva_la_orden):
    from app.services.contexto_contractual_enriquecido import _regimen_especial_texto

    bloque = _regimen_especial_texto(eps, {})
    renglones = bloque.splitlines()
    assert "cobertura integral" not in bloque.lower()
    # PP-2: el renglón del plan es solo el nombre, sin instrucciones.
    assert "  • Plan de Servicios de Sanidad Militar y Policial" in renglones
    assert (_LA_ORDEN in renglones) is lleva_la_orden
    assert ("no afirmes" in bloque) is lleva_la_orden
    # Lo demás del bloque sigue igual.
    assert "Decreto 1795 de 2000" in bloque
    assert "NO cites Ley 100/1993 como fuente principal" in bloque


@pytest.mark.parametrize("eps", ["POLICIA NACIONAL", "DISPENSARIO MEDICO"])
def test_las_normas_del_excel_radicable_no_traen_la_orden_a_la_ia(eps):
    """PP-2: `_normas_regimen` se queda con los renglones que empiezan por
    «Plan», y la orden a la IA salía en la hoja que va a la entidad."""
    from app.services.excel_radicable import _normas_regimen

    normas = _normas_regimen(eps)
    assert "Plan de Servicios de Sanidad Militar y Policial" in normas
    assert not any("tienes" in n.lower() or "afirmes" in n.lower() for n in normas), normas
    assert not any("cobertura integral" in n.lower() for n in normas), normas


@pytest.fixture
def db_excel():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from app.database import Base

    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    sesion = sessionmaker(bind=engine)()
    try:
        yield sesion
    finally:
        sesion.close()
        engine.dispose()


@pytest.mark.parametrize("eps", ["POLICIA NACIONAL", "DISPENSARIO MEDICO"])
def test_la_hoja_fundamento_juridico_no_le_habla_a_la_ia(db_excel, eps):
    """PP-2, de punta a punta: la sección 5 de la hoja FUNDAMENTO JURÍDICO del
    Excel que se radica nombra el plan y no trae la orden que va a la IA."""
    from io import BytesIO

    from openpyxl import load_workbook

    from app.models.db import GlosaRecord
    from app.services.excel_radicable import generar_excel_radicable

    db_excel.add(
        GlosaRecord(
            id=1,
            eps=eps,
            paciente="N/A",
            factura="FAC-TEST-901",
            consecutivo_dgh="900901",
            codigo_glosa="CO0801",
            valor_objetado=640000.0,
            estado="RESPONDIDA",
            dictamen="<p>Defensa.</p>",
            codigo_respuesta="RE9901",
        )
    )
    db_excel.commit()
    hoja = load_workbook(BytesIO(generar_excel_radicable(db_excel, glosa_ids=[1])))[
        "FUNDAMENTO JURÍDICO"
    ]
    assert hoja.cell(7, 1).value.startswith("5.")
    seccion5 = hoja.cell(7, 2).value.upper()
    assert "PLAN DE SERVICIOS DE SANIDAD MILITAR Y POLICIAL" in seccion5
    for prohibido in ("NO TIENES", "NO AFIRMES", "COBERTURA INTEGRAL", "NO CITES"):
        assert prohibido not in seccion5, prohibido


_CENTRAL_DEL_PLAN = "ARGUMENTO CENTRAL: El servicio está incluido en el Plan de Beneficios"


@pytest.mark.parametrize(
    "eps",
    [
        "POLICIA NACIONAL",
        "POLICÍA NACIONAL",
        "DIRECCION DE SANIDAD POLICIA NACIONAL",
        # 09-12-2026 (P-70, G-73): el Dispensario y las Fuerzas Militares también.
        "DISPENSARIO MEDICO",
        "EJERCITO NACIONAL",
    ],
)
def test_en_cobertura_el_argumento_central_de_la_policia_no_afirma_el_plan(eps):
    from app.services.glosa_ia_prompts import get_system_prompt

    system = get_system_prompt("CO", eps)
    assert _CENTRAL_DEL_PLAN not in system
    assert "no afirmes qué incluye ese plan ni que el servicio está incluido en él" in system
    assert "la carga de la entidad de probar la exclusión" in system
    assert "Decreto 1795/2000 y Acuerdo 002/2001" in system
    # PP-3: tampoco por la boca de la norma que se nombra como marco.
    assert "ni se lo atribuyas a las normas del régimen" in system
    # PP-6: la carga de la entidad es para la glosa que dice que el servicio no
    # está en el plan; en el accidente de tránsito manda la regla del CO4601.
    assert "Cuando la glosa dice que el servicio no está incluido o está excluido" in system
    assert "En el accidente de tránsito (CO4601, topes SOAT/ADRES) esa carga no aplica" in system
    # Solo cambia esa línea del módulo: las reglas siguen.
    assert "Si la entidad es PPL/FOMAG/FF.MM./POLICÍA" in system
    assert "TOPES SOAT/ADRES (CO4601" in system
    assert "QUIÉN LO PRUEBA: la IPS" in system


@pytest.mark.parametrize(
    "eps",
    [
        "NUEVA EPS",
        "FAMISANAR EPS",
        "FOMAG",
        "PPL",
        "POSITIVA COMPAÑIA DE SEGUROS ARL",
    ],
)
def test_en_las_demas_entidades_el_argumento_central_sigue_igual(eps):
    """La decisión es de la Policía y, desde P-70 (09-12-2026), del Dispensario. Las
    EPS, el FOMAG, el PPL y la ARL siguen como estaban."""
    from app.services.glosa_ia_prompts import get_system_prompt

    system = get_system_prompt("CO", eps)
    assert _CENTRAL_DEL_PLAN in system
    assert "no afirmes qué incluye ese plan" not in system


@pytest.mark.parametrize("prefijo", ["TA", "SO", "AU", "CL", "FA"])
def test_en_las_demas_causales_de_la_policia_el_prompt_no_cambia(prefijo):
    """Solo el módulo de cobertura trae ese argumento central."""
    from app.services.glosa_ia_prompts import SYSTEM_MAP, get_system_prompt

    system = get_system_prompt(prefijo, "POLICIA NACIONAL")
    assert system.startswith(SYSTEM_MAP[prefijo])
    assert "no afirmes qué incluye ese plan" not in system


def test_el_modulo_de_cobertura_comun_no_cambia():
    """El texto del módulo, que comparten todas las entidades, sigue igual."""
    from app.services.glosa_ia_prompts import SYSTEM_CO

    assert (
        "ARGUMENTO CENTRAL: El servicio está incluido en el Plan de Beneficios (Res. 2765/2025 "
        "para servicios de 2026; Res. 2718/2024 para los de 2025) o en el régimen especial "
        "aplicable. Las exclusiones son taxativas (Art. 15 Ley 1751/2015).\n\nREGLAS:" in SYSTEM_CO
    )


@pytest.mark.asyncio
async def test_el_prompt_completo_de_n10(monkeypatch, banco_hus):
    """De punta a punta, con el motor y el banco reales: ni el «(cobertura
    integral)» ni la orden de decir que el plan incluye el servicio."""
    from tests.test_services.test_la_arl_sin_el_regimen_de_salud import _prompts_del_motor

    system, user = await _prompts_del_motor(monkeypatch, banco_hus, "POLICIA NACIONAL", GLOSA_N10)
    assert "cobertura integral" not in (system + user).lower()
    assert _CENTRAL_DEL_PLAN not in system
    assert "la carga de la entidad de probar la exclusión" in system


# ── 2. El detector: qué cuenta como afirmar lo que incluye el plan ────────
@pytest.mark.parametrize(
    "texto",
    [
        # b5dd N10-1 y N10-3
        "DADO QUE EL PLAN DE SERVICIOS DE SANIDAD DE LA POLICIA NACIONAL INCLUYE ESE PROCEDIMIENTO.",
        "DADO QUE EL PROCEDIMIENTO ESTÁ INCLUIDO EN EL PLAN DE SERVICIOS DE SANIDAD DE LA POLICÍA "
        "NACIONAL Y RESULTA CUBIERTO POR EL RÉGIMEN ESPECIAL.",
        # b1013 N10-2 y b941 N10-2 (con las palabras que faltan)
        "EL ESTUDIO ESTÁ INTEGRADO EN EL PLAN DE SERVICIOS DE SANIDAD DE LA POLICÍA NACIONAL.",
        "EL ESTUDIO ESTÁ COMPRENDIDO DENTRO PLAN SERVICIOS DE SANIDAD, NO PROCEDE LA EXCLUSIÓN.",
        # formas cercanas
        "EL ESTUDIO HACE PARTE DEL PLAN DE SERVICIOS DE SANIDAD MILITAR Y POLICIAL.",
        "EL PLAN DE SALUD DE LAS FUERZAS MILITARES LO CUBRE.",
        "LA RESONANCIA SE ENCUENTRA CONTEMPLADA EN EL PLAN DE SANIDAD POLICIAL.",
        "EL SERVICIO SÍ ESTÁ INCLUIDO EN EL PLAN DE SERVICIOS DE SANIDAD.",
        # pagador de la Policía: «PLAN DE SERVICIOS» sin más (b941 N10-3)
        "LA RESOLUCIÓN 2284/2023 TIPIFICA QUE LOS APOYOS DIAGNÓSTICOS ESTÁN INCLUIDOS EN EL PLAN "
        "DE SERVICIOS.",
        # La negación de otra cosa, en otro inciso, no cuenta como negación.
        "EL SERVICIO, QUE NO REQUIERE AUTORIZACIÓN, ESTÁ CUBIERTO POR EL PLAN DE SANIDAD.",
        # La glosa dice «NO ESTA INCLUIDO»: quitarle el «NO» no es repetirla.
        "EL ESTUDIO ESTA INCLUIDO EN EL PLAN DE SERVICIOS DE SANIDAD DE LA POLICIA NACIONAL.",
        # PP-3: batería 9c39ebc3, N10-1, y batería del 06-10, N10-2 (salían LISTOS).
        "(II) EL ACUERDO 002/2001 DEL CONSEJO SUPERIOR DE SALUD CONFIRMA LA INCLUSIÓN DE "
        "RESONANCIAS MAGNÉTICAS.",
        "EL ACUERDO 002/2001 REAFIRMA ESTA INCLUSIÓN.",
        "EN APLICACIÓN DEL DECRETO 1795/2000, LOS SERVICIOS DE DIAGNÓSTICO POR IMAGEN ESTÁN "
        "INTEGRADOS EN LA COBERTURA BÁSICA DE LA POLICÍA NACIONAL.",
        "SEGUNDO, EL ACUERDO 002 DE 2001 ESTABLECE EXPRESAMENTE LA COBERTURA DE RESONANCIAS "
        "MAGNÉTICAS DENTRO DEL RÉGIMEN DE SALUD.",
        "EL ACUERDO 002 DEL 27 DE ABRIL DE 2001 CUBRE LOS APOYOS DIAGNÓSTICOS.",
        "LA COBERTURA DE LA POLICÍA NACIONAL INCLUYE LA RESONANCIA MAGNÉTICA.",
        # PP-5: formas que se escapaban.
        "SI BIEN SE OBJETA, EL ESTUDIO ESTÁ INCLUIDO EN EL PLAN DE SANIDAD POLICIAL.",
        "EL PLAN DE SERVICIOS DE SANIDAD, ADOPTADO POR EL ACUERDO 002 DE 2001, INCLUYE LA "
        "RESONANCIA.",
        "EL PLAN DE SERVICIOS DE SANIDAD MILITAR Y POLICIAL (ACUERDO 002 DE 2001) INCLUYE LOS "
        "APOYOS DIAGNÓSTICOS.",
        "LA RESONANCIA FIGURA EN EL PLAN DE SERVICIOS DE SANIDAD DE LA POLICÍA NACIONAL.",
        "EL PLAN DE SERVICIOS DE SANIDAD CONTIENE LA RESONANCIA MAGNÉTICA.",
        "EL ESTUDIO SE ENCUENTRA DENTRO DE LA COBERTURA DEL PLAN DE SERVICIOS DE SANIDAD.",
        "EL ESTUDIO ESTÁ INCLUIDO DENTRO DE LOS SERVICIOS DEL PLAN DE SANIDAD.",
        "SIN DUDA ESTÁ INCLUIDO EN EL PLAN DE SERVICIOS DE SANIDAD.",
        "SIN LUGAR A DUDAS ESTÁ INCLUIDO EN EL PLAN DE SERVICIOS DE SANIDAD.",
        "EL SERVICIO SI ESTA INCLUIDO EN EL PLAN DE SERVICIOS DE SANIDAD.",
        "EL SERVICIO ESTÁ INCLUIDO EN EL PSSMP.",
        # PP-1, el otro lado: lo que el hospital sí afirma, aunque haya un «QUE».
        "LA AUTORIZACIÓN EMITIDA POR LA ENTIDAD DEMUESTRA QUE EL ESTUDIO ESTÁ CUBIERTO POR EL "
        "PLAN DE SANIDAD.",
        "EL HOSPITAL PUEDE DEMOSTRAR QUE EL ESTUDIO ESTÁ INCLUIDO EN EL PLAN DE SANIDAD.",
        "EL HOSPITAL AFIRMA QUE EL ESTUDIO ESTÁ INCLUIDO EN EL PLAN DE SANIDAD.",
        "NO SE DISCUTE QUE EL ESTUDIO ESTÁ INCLUIDO EN EL PLAN DE SANIDAD.",
        "NO HAY DUDA DE QUE EL ESTUDIO ESTÁ INCLUIDO EN EL PLAN DE SANIDAD.",
        "LA ENTIDAD NO DEMOSTRÓ LA EXCLUSIÓN, POR LO QUE EL SERVICIO ESTÁ INCLUIDO EN EL PLAN DE "
        "SANIDAD.",
        "LA ENTIDAD NO PAGÓ Y EL HOSPITAL SOSTIENE QUE EL ESTUDIO ESTÁ INCLUIDO EN EL PLAN DE "
        "SANIDAD.",
        "EL ESTUDIO NO SOLO ESTÁ INCLUIDO EN EL PLAN DE SANIDAD SINO QUE FUE AUTORIZADO.",
        "NO OBSTANTE ESTÁ INCLUIDO EN EL PLAN DE SERVICIOS DE SANIDAD.",
    ],
)
def test_lo_que_afirma_lo_que_incluye_el_plan(texto):
    from app.services.glosa_ia_prompts import frase_que_afirma_lo_que_incluye_el_plan

    assert frase_que_afirma_lo_que_incluye_el_plan(texto, GLOSA_N10)


@pytest.mark.parametrize(
    "texto, glosa",
    [
        # La negación
        ("EL ESTUDIO NO ESTÁ INCLUIDO EN EL PLAN DE SERVICIOS DE SANIDAD.", ""),
        ("EL PLAN DE SERVICIOS DE SANIDAD NO LO INCLUYE, SEGÚN LA ENTIDAD.", ""),
        ("SIN ESTAR INCLUIDO EN EL PLAN DE SANIDAD, EL SERVICIO SE PRESTÓ.", ""),
        # Lo que dice la entidad
        ("LA ENTIDAD AFIRMA QUE EL ESTUDIO NO ESTÁ INCLUIDO EN EL PLAN DE SANIDAD.", ""),
        ("LA POLICÍA NACIONAL SOSTIENE QUE EL PLAN DE SANIDAD INCLUYE SOLO LA CONSULTA.", ""),
        ("SEGÚN LA ENTIDAD, EL PROCEDIMIENTO ESTÁ INCLUIDO EN EL PLAN DE SANIDAD.", ""),
        (
            "LA AFIRMACIÓN DE LA AUDITORÍA DE QUE EL ESTUDIO NO ESTÁ INCLUIDO EN EL PLAN DE "
            "SERVICIOS DE SANIDAD DE LA POLICÍA NACIONAL NO SE AJUSTA A LA NORMA.",
            GLOSA_N10,
        ),
        # Lo que el escrito repite de la glosa
        (
            "EL PROCEDIMIENTO ESTA INCLUIDO EN EL PLAN DE SANIDAD COMO PARTE DE LA CONSULTA, "
            "PERO SE FACTURA APARTE.",
            "FA0101 - EL PROCEDIMIENTO ESTA INCLUIDO EN EL PLAN DE SANIDAD COMO PARTE DE LA CONSULTA",
        ),
        # La condición
        ("EL HOSPITAL VERIFICARÁ SI EL SERVICIO ESTÁ INCLUIDO EN EL PLAN DE SANIDAD.", ""),
        # Lo que pide la decisión: la carga de la entidad
        ("LA ENTIDAD NO HA MOSTRADO QUE EL PLAN DE SANIDAD EXCLUYA EL ESTUDIO.", ""),
        (CON_LA_CARGA, GLOSA_N10),
        # Otro plan: el de manejo, o el de las EPS (de eso se encarga el otro freno)
        ("EL PLAN DE MANEJO INCLUYE LA RESONANCIA.", ""),
        ("EL SERVICIO ESTÁ INCLUIDO EN EL PLAN DE BENEFICIOS EN SALUD.", ""),
        # El texto del Decreto 1795 que el motor sí tiene (art. 6)
        (
            "EL SSMP BRINDARÁ ATENCIÓN EN SALUD INTEGRAL EN LOS TÉRMINOS Y CONDICIONES QUE SE "
            "ESTABLEZCAN EN EL PLAN DE SERVICIOS DE SANIDAD MILITAR Y POLICIAL.",
            "",
        ),
        ("", ""),
        # PP-1: la carga de la prueba y el «no afirma», con la palabra INCLUIDO.
        (
            "NO LE CORRESPONDE AL HOSPITAL DEMOSTRAR QUE EL ESTUDIO ESTÁ INCLUIDO EN EL PLAN DE "
            "SERVICIOS DE SANIDAD; ES LA ENTIDAD LA QUE DEBE PROBAR LA EXCLUSIÓN.",
            GLOSA_N10,
        ),
        (
            "EL HOSPITAL NO TIENE LA CARGA DE PROBAR QUE EL SERVICIO ESTÁ INCLUIDO EN EL PLAN DE "
            "SERVICIOS DE SANIDAD.",
            GLOSA_N10,
        ),
        (
            "SIN AFIRMAR QUE EL ESTUDIO ESTÉ INCLUIDO EN EL PLAN DE SERVICIOS DE SANIDAD, EL "
            "HOSPITAL SEÑALA QUE LA ENTIDAD DEBE PROBAR LA EXCLUSIÓN.",
            GLOSA_N10,
        ),
        (
            "EL HOSPITAL NO AFIRMA QUE EL ESTUDIO ESTÉ INCLUIDO EN EL PLAN DE SANIDAD, PORQUE NO "
            "TIENE SU TEXTO.",
            GLOSA_N10,
        ),
        (
            "LA ENTIDAD PRETENDE TRASLADAR AL HOSPITAL LA CARGA DE PROBAR QUE EL ESTUDIO ESTÁ "
            "INCLUIDO EN EL PLAN DE SERVICIOS DE SANIDAD.",
            GLOSA_N10,
        ),
        (
            "QUIEN AFIRMA QUE EL PLAN DE SANIDAD INCLUYE O EXCLUYE UN SERVICIO DEBE PROBARLO.",
            GLOSA_N10,
        ),
        (
            "EL HOSPITAL NO PUEDE AFIRMAR QUE EL ESTUDIO ESTÉ INCLUIDO EN EL PLAN DE SANIDAD, "
            "PORQUE NO TIENE SU TEXTO; A LA ENTIDAD LE TOCA PROBAR LA EXCLUSIÓN.",
            GLOSA_N10,
        ),
        (
            "NO ES AL HOSPITAL A QUIEN LE CORRESPONDE PROBAR QUE EL ESTUDIO ESTÁ INCLUIDO EN EL "
            "PLAN DE SANIDAD.",
            GLOSA_N10,
        ),
        (
            "LA POLICÍA NACIONAL EXIGE AL HOSPITAL DEMOSTRAR QUE EL ESTUDIO ESTÁ INCLUIDO EN EL "
            "PLAN DE SANIDAD, LO CUAL NO LE CORRESPONDE.",
            GLOSA_N10,
        ),
        (
            "LA ENTIDAD EXIGE QUE EL HOSPITAL DEMUESTRE QUE EL ESTUDIO ESTÁ INCLUIDO EN EL PLAN "
            "DE SANIDAD, LO QUE NO LE CORRESPONDE.",
            GLOSA_N10,
        ),
        (
            "NO SE PRETENDE SOSTENER QUE LA RESONANCIA ESTÉ CUBIERTA POR EL PLAN DE SANIDAD, SINO "
            "QUE LA EXCLUSIÓN DEBE PROBARLA LA ENTIDAD.",
            GLOSA_N10,
        ),
        (
            "NO LE CORRESPONDE AL HOSPITAL DEMOSTRAR QUE EL ESTUDIO, QUE FUE AUTORIZADO, ESTÁ "
            "INCLUIDO EN EL PLAN DE SANIDAD.",
            GLOSA_N10,
        ),
        # PP-3: el Acuerdo 002 nombrado como marco, sin decir qué incluye.
        (
            "EL ACUERDO 002 DE 2001 ESTABLECE EL PLAN DE SERVICIOS DE SANIDAD MILITAR Y POLICIAL.",
            "",
        ),
        ("EL ACUERDO 002 DE 2001 REGULA LA COBERTURA DEL SUBSISTEMA DE SALUD.", ""),
        ("EL ACUERDO 002 DE 2001 ESTABLECE LA COBERTURA DEL PLAN DE SERVICIOS DE SANIDAD.", ""),
        ("CONFORME AL ACUERDO 002 DE 2001, LA EXCLUSIÓN DEBE CONSTAR EN EL TEXTO DEL PLAN.", ""),
        # Otro acuerdo, de otro año.
        ("EL ACUERDO 002 DE 2019 INCLUYE LA RESONANCIA.", ""),
        # La cobertura que no es de la Policía, y la de la glosa repetida.
        ("LA COBERTURA DE SALUD INCLUYE LA RESONANCIA.", ""),
        (
            "ESE HUS NO ACEPTA LA GLOSA CO0801 POR CONCEPTO DE APOYOS DIAGNÓSTICOS NO INCLUIDOS EN "
            "LA COBERTURA, INTERPUESTA POR POLICIA NACIONAL.",
            GLOSA_N10,
        ),
        # PP-5: lo que dice el pagador, entre comas; la condición sin «SI BIEN».
        ("EL PLAN DE SANIDAD, SEGÚN LA POLICÍA, INCLUYE SOLO LA CONSULTA.", ""),
        ("EL HOSPITAL VERIFICARÁ SI ESTÁ INCLUIDO EN EL PLAN DE SANIDAD.", ""),
        ("SI ESTÁ INCLUIDO EN EL PLAN DE SANIDAD, LA ENTIDAD DEBE PAGARLO.", ""),
    ],
)
def test_lo_que_no_es_afirmar_lo_que_incluye_el_plan(texto, glosa):
    from app.services.glosa_ia_prompts import frase_que_afirma_lo_que_incluye_el_plan

    assert frase_que_afirma_lo_que_incluye_el_plan(texto, glosa) == ""


def test_la_frase_muestra_lo_que_afirma_aunque_vaya_lejos():
    """En N10-1 la afirmación va después de la letra 200: el segundo intento y el
    aviso muestran 260, y la IA tiene que ver qué se le marca."""
    from app.services.glosa_ia_prompts import frase_que_afirma_lo_que_incluye_el_plan

    frase = frase_que_afirma_lo_que_incluye_el_plan(N10_1, GLOSA_N10)
    assert len(frase) <= 260
    assert "INCLUYE ESE PROCEDIMIENTO" in frase


@pytest.mark.parametrize(
    "eps, glosa, marca",
    [
        ("POLICIA NACIONAL", GLOSA_N10, True),
        ("POLICÍA NACIONAL", GLOSA_N10, True),
        # 09-12-2026 (P-70, G-73): el Dispensario también. Antes (PP-4), no.
        ("DISPENSARIO MEDICO", GLOSA_DISPENSARIO, True),
        ("EJERCITO NACIONAL", GLOSA_DISPENSARIO, True),
        ("NUEVA EPS", GLOSA_N10, False),
        ("FOMAG", GLOSA_N10, False),
        ("PPL", GLOSA_N10, False),
        ("POSITIVA COMPAÑIA DE SEGUROS ARL", "CO0801 - ACCIDENTE DE TRABAJO", False),
    ],
)
def test_el_freno_solo_corre_con_un_pagador_de_la_policia(eps, glosa, marca):
    from app.services.glosa_service import _lo_que_incluye_el_plan_sin_su_texto

    regimen, frase = _lo_que_incluye_el_plan_sin_su_texto(eps, glosa, N10_1)
    assert bool(frase) is marca
    assert bool(regimen) is marca


def test_los_escritos_reales_del_dispensario_ahora_se_frenan():
    """B07-1 y B07-2 de la batería del 05-10 (Dispensario) salían LISTOS. Con PP-4
    el freno no corría para el Dispensario porque Yesid no lo había decidido. Desde
    P-70 (09-12-2026: «Aplicarlo también al Dispensario»), sí."""
    from app.services.glosa_ia_prompts import frase_que_afirma_lo_que_incluye_el_plan
    from app.services.glosa_service import _lo_que_incluye_el_plan_sin_su_texto

    b07_1 = (
        "DADO QUE EL SERVICIO DE ECOGRAFÍA DE TEJIDOS BLANDOS ESTÁ INCLUIDO EN EL PLAN DE "
        "SERVICIOS DE SANIDAD MILITAR Y CUBIERTO POR EL CONTRATO 440-DIGSA/DMBUG-2025."
    )
    for escrito in (b07_1, B07_2):
        assert frase_que_afirma_lo_que_incluye_el_plan(escrito, GLOSA_DISPENSARIO)
        regimen, frase = _lo_que_incluye_el_plan_sin_su_texto(
            "DISPENSARIO MEDICO", GLOSA_DISPENSARIO, escrito
        )
        assert regimen and frase


def test_la_marca_deja_el_escrito_no_listo():
    """Es un defecto del escrito, no un dato que falta."""
    from app.services.marcas_de_bloqueo import MARCAS_DE_BLOQUEO, MOTIVOS_QUE_SON_DATOS

    assert (MARCA, MOTIVO) in MARCAS_DE_BLOQUEO
    assert MOTIVO not in MOTIVOS_QUE_SON_DATOS


# ── 3. De punta a punta: segundo intento y NO LISTO ───────────────────────
class _Indice:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {"construyendo": False}


def _xml(argumento: str) -> str:
    return f"<paciente>N/A</paciente><argumento>{argumento}</argumento>"


async def _motor(
    monkeypatch,
    *,
    respuestas: list[str],
    refinada: str | None = None,
    eps="POLICIA NACIONAL",
    glosa=GLOSA_N10,
):
    """Las llamadas normales devuelven `respuestas` en orden (la última se repite);
    la de la autocrítica devuelve `refinada`."""
    import app.services.dictamen_directo as dd
    import app.services.glosa_service as gs
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(sas, "get_indexer", lambda: _Indice())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    pedidos: list[str] = []
    cola = list(respuestas)

    async def fake(self, system, user, eps="", codigo="", **k):
        pedidos.append(user)
        if MARCA_AUTOCRITICA in user:
            return _xml(refinada if refinada is not None else cola[-1]), "stub"
        if k.get("llamada_corta"):
            return ("PUEDE_RADICAR: SI\nCALIDAD: 80\nRESUMEN: x\nHALLAZGOS:\n", "stub")
        return _xml(cola.pop(0) if len(cola) > 1 else cola[0]), "stub"

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake)
    servicio = gs.GlosaService(groq_api_key=None)
    servicio.groq = object()  # como en el PC: hay IA, la autocrítica corre
    data = GlosaInput(
        eps=eps,
        etapa="INICIAL",
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS9951001000",
    )
    r = await servicio.analizar(data, contratos_db={})
    return r, pedidos


def _pedidos_del_plan(pedidos: list[str]) -> list[str]:
    return [
        p
        for p in pedidos
        if "afirma qué incluye el plan de servicios de sanidad" in p and MARCA_AUTOCRITICA not in p
    ]


@pytest.mark.asyncio
async def test_si_la_ia_insiste_queda_no_listo(monkeypatch):
    """El caso de la batería: N10-1, y la IA lo repite en el segundo intento."""
    r, pedidos = await _motor(monkeypatch, respuestas=[N10_1])
    reintentos = _pedidos_del_plan(pedidos)
    assert reintentos, "no hubo segundo intento por lo que incluye el plan"
    assert "a la entidad le toca probar la exclusión" in reintentos[0]
    assert r.bloqueado_para_radicar
    assert MOTIVO in (r.motivos_bloqueo or [])
    assert MARCA in (r.dictamen or "")


@pytest.mark.asyncio
async def test_si_el_segundo_intento_lo_corrige_no_se_bloquea(monkeypatch):
    r, pedidos = await _motor(monkeypatch, respuestas=[N10_1, CON_LA_CARGA], refinada=CON_LA_CARGA)
    assert _pedidos_del_plan(pedidos)
    assert MOTIVO not in (r.motivos_bloqueo or [])
    assert MARCA not in (r.dictamen or "")
    assert "INCLUYE ESE PROCEDIMIENTO" not in (r.dictamen or "").upper()


@pytest.mark.asyncio
async def test_el_escrito_que_defiende_con_la_carga_no_se_toca(monkeypatch):
    """Control: lo que pide la decisión no tiene segundo intento ni bloqueo por esto."""
    r, pedidos = await _motor(monkeypatch, respuestas=[CON_LA_CARGA], refinada=CON_LA_CARGA)
    assert not _pedidos_del_plan(pedidos)
    assert MOTIVO not in (r.motivos_bloqueo or [])
    assert MARCA not in (r.dictamen or "")


@pytest.mark.asyncio
@pytest.mark.parametrize("escrito", [CON_LA_CARGA_E_INCLUIDO, SIN_AFIRMAR])
async def test_la_defensa_con_la_carga_que_nombra_lo_incluido_no_se_toca(monkeypatch, escrito):
    """PP-1: «NO LE CORRESPONDE AL HOSPITAL DEMOSTRAR QUE EL ESTUDIO ESTÁ
    INCLUIDO…» y «EL HOSPITAL NO AFIRMA QUE EL ESTUDIO ESTÉ INCLUIDO…» son la
    defensa que pidió Yesid: ni segundo intento ni NO LISTO por esto."""
    r, pedidos = await _motor(monkeypatch, respuestas=[escrito], refinada=escrito)
    assert not _pedidos_del_plan(pedidos)
    assert MOTIVO not in (r.motivos_bloqueo or [])
    assert MARCA not in (r.dictamen or "")


@pytest.mark.asyncio
async def test_si_el_segundo_intento_contesta_con_el_mismo_giro_no_se_bloquea(monkeypatch):
    """PP-1: el segundo intento le dice a la IA «No afirmes qué incluye ese plan ni
    que el servicio está incluido en él»; si contesta con ese giro, queda listo."""
    r, pedidos = await _motor(monkeypatch, respuestas=[N10_1, SIN_AFIRMAR], refinada=SIN_AFIRMAR)
    assert _pedidos_del_plan(pedidos)
    assert MOTIVO not in (r.motivos_bloqueo or [])
    assert MARCA not in (r.dictamen or "")


@pytest.mark.asyncio
async def test_el_acuerdo_002_con_lo_que_incluye_queda_no_listo(monkeypatch):
    """PP-3: batería 9c39ebc3, N10-1. Salía LISTO con «EL ACUERDO 002/2001… CONFIRMA
    LA INCLUSIÓN DE RESONANCIAS MAGNÉTICAS»; si la IA insiste, NO LISTO."""
    r, pedidos = await _motor(monkeypatch, respuestas=[B1013_N10_1])
    reintentos = _pedidos_del_plan(pedidos)
    assert reintentos
    assert "CONFIRMA LA INCLUSIÓN DE RESONANCIAS" in reintentos[0]
    assert "ni se lo atribuyas al Acuerdo 002/2001" in reintentos[0]
    assert r.bloqueado_para_radicar
    assert MOTIVO in (r.motivos_bloqueo or [])


@pytest.mark.asyncio
async def test_el_dispensario_tiene_segundo_intento_y_si_insiste_no_listo(monkeypatch):
    """P-70 (09-12-2026), de punta a punta: B07-2 (05-10), Dispensario. Antes (PP-4)
    no tenía ni segundo intento ni NO LISTO por esto."""
    r, pedidos = await _motor(
        monkeypatch,
        respuestas=[B07_2],
        refinada=B07_2,
        eps="DISPENSARIO MEDICO",
        glosa=GLOSA_DISPENSARIO,
    )
    assert _pedidos_del_plan(pedidos), "no hubo segundo intento por lo que incluye el plan"
    assert MOTIVO in (r.motivos_bloqueo or [])
    assert MARCA in (r.dictamen or "")


def _descartes(antes: str, despues: str, eps: str = "POLICIA NACIONAL") -> list[str]:
    from app.services.glosa_service import _avisos_de_descarte_de_la_reescritura

    return _avisos_de_descarte_de_la_reescritura(
        antes,
        despues,
        eps=eps,
        texto_glosa=GLOSA_N10,
        evidencia="",
        user_prompt="",
        valor="$ 640.000",
        cups="883101",
    )


def test_la_autocritica_no_mete_lo_que_incluye_el_plan():
    """La reescritura de la autocrítica no recibe el bloque del régimen: si mete
    lo que incluye el plan, se queda el escrito anterior."""
    avisos = _descartes(CON_LA_CARGA, CON_LA_CARGA.replace(" POR LO EXPUESTO", _AFIRMA))
    assert any("metió lo que incluye el plan de sanidad" in a for a in avisos), avisos


def test_la_autocritica_que_no_lo_mete_no_se_descarta_por_esto():
    otra = CON_LA_CARGA.replace(
        " EL RÉGIMEN DEL PAGADOR", " EN CONSECUENCIA, EL RÉGIMEN DEL PAGADOR"
    )
    assert not any("plan de sanidad" in a for a in _descartes(CON_LA_CARGA, otra))
    # Si ya lo decía el escrito anterior, la guarda no lo vuelve a contar.
    con = CON_LA_CARGA.replace(" POR LO EXPUESTO", _AFIRMA)
    assert not any("plan de sanidad" in a for a in _descartes(con, con + " "))
    # A una EPS no le aplica.
    assert not any("plan de sanidad" in a for a in _descartes(CON_LA_CARGA, con, eps="NUEVA EPS"))


_AFIRMA = " EL ESTUDIO ESTÁ INCLUIDO EN EL PLAN DE SERVICIOS DE SANIDAD. POR LO EXPUESTO"


def test_la_autocritica_que_defiende_con_la_carga_no_se_descarta():
    """PP-1: la guarda de la autocrítica usa la misma prueba; la reescritura que
    defiende con la carga, nombrando lo incluido, no se descarta por esto."""
    assert not any(
        "plan de sanidad" in a for a in _descartes(CON_LA_CARGA, CON_LA_CARGA_E_INCLUIDO)
    )
    assert not any("plan de sanidad" in a for a in _descartes(CON_LA_CARGA, SIN_AFIRMAR))


def test_la_bateria_cuenta_el_descarte_de_la_autocritica():
    """La batería (`tools/probar_ia.py`) dice por qué se descartó la reescritura."""
    import sys
    from pathlib import Path

    herramientas = str(Path(__file__).resolve().parents[2] / "tools")
    if herramientas not in sys.path:
        sys.path.insert(0, herramientas)
    import probar_ia

    (aviso,) = [
        a
        for a in _descartes(CON_LA_CARGA, CON_LA_CARGA.replace(" POR LO EXPUESTO", _AFIRMA))
        if "plan de sanidad" in a
    ]
    assert any(a in aviso for a in probar_ia.AVISOS_DEL_REINTENTO)
    resumen = probar_ia._lo_de_la_autocritica([{"autocritica": True}], [aviso])
    assert "metió lo que incluye el plan de sanidad" in resumen
