"""La cita «textual» inventada con la referencia detrás (caso 5 de la prueba, 30-09-2026).

El escrito de POSITIVA traía tres citas entre comillas, las tres inventadas:

    SE CITAN TEXTUALMENTE LAS NORMAS APLICABLES: “EL DERECHO A LA SALUD ES UN
    DERECHO FUNDAMENTAL QUE DEBE SER GARANTIZADO POR EL ESTADO” (ART. 2 LEY 1751
    DE 2015). “LOS PLANES DE BENEFICIOS DEBEN INCLUIR…” (ART. 48 LEY 100 DE
    1993). “LOS PROCEDIMIENTOS INCLUIDOS EN EL CUPS…” (ART. 12 RESOLUCIÓN 2641
    DE 2024).

El revisor no dijo nada de ninguna: solo reconocía las comillas dobles con el
verbo delante («ESTABLECE: “…”») o con la norma adentro («“EL ARTÍCULO 56…”»).

La primera versión del arreglo (revisión adversarial del mismo día) tenía dos
problemas, y por eso la forma nueva se revisa así:
- **Solo en la revisión final**, la que ve el auditor y la que bloquea, que es
  la única que recibe la evidencia (la glosa y los soportes). La limpieza de
  citas borra las oraciones que nombran la norma de una cita marcada —también
  las correctas— y el Quality Gate reintenta: ninguno de los dos la ve.
- **Solo con un artículo en el paréntesis**, «(ART. 2 …)», y sin marcar lo que
  se transcribe de la glosa o de los soportes: el prompt manda citar entre
  comillas la confesión del auditor y la descripción del CUPS con su
  resolución.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.services.citation_verifier import PAT_CITA_REFERIDA_DETRAS, verificar_citas

RAIZ = Path(__file__).resolve().parents[2]

GLOSA_CASO5 = (
    "CO0801 - SERVICIO NO INCLUIDO EN EL PLAN DE BENEFICIOS - CUPS 871121 - RADIOGRAFIA DE "
    "TORAX - ACCIDENTE DE TRABAJO - VALOR OBJETADO: $ 86.750"
)
INVENTADAS_CASO5 = (
    "EN APOYO A LO ANTERIOR, SE CITAN TEXTUALMENTE LAS NORMAS APLICABLES: “EL DERECHO A LA "
    "SALUD ES UN DERECHO FUNDAMENTAL QUE DEBE SER GARANTIZADO POR EL ESTADO” (ART. 2 LEY 1751 "
    "DE 2015). “LOS PLANES DE BENEFICIOS DEBEN INCLUIR LA TOTALIDAD DE LOS SERVICIOS DE SALUD "
    "OBLIGATORIOS” (ART. 48 LEY 100 DE 1993). “LOS PROCEDIMIENTOS INCLUIDOS EN EL CUPS DEBEN SER "
    "FACTURADOS CONFORME AL CONTENIDO DE LA RESOLUCIÓN 2641 DE 2024” (ART. 12 RESOLUCIÓN 2641 DE "
    "2024). SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)


def _falsas(reporte: dict) -> list[str]:
    return [i["cita"] for i in reporte["issues"] if i["tipo"] == "CITA_LITERAL_FALSA"]


# ── 1. Lo que se marca ────────────────────────────────────────────────────
def test_las_tres_citas_inventadas_del_caso_5_se_marcan_graves():
    reporte = verificar_citas(INVENTADAS_CASO5, eps="POSITIVA", evidencia=GLOSA_CASO5)
    falsas = _falsas(reporte)
    assert len(falsas) == 3, falsas
    assert any("GARANTIZADO POR EL ESTADO" in f for f in falsas)
    assert any("LOS PLANES DE BENEFICIOS DEBEN INCLUIR" in f for f in falsas)
    assert any("LOS PROCEDIMIENTOS INCLUIDOS EN EL CUPS" in f for f in falsas)
    assert reporte["tiene_problemas_graves"]


def test_el_escrito_queda_no_listo():
    from app.services.glosa_service import _bloqueos_para_radicar

    reporte = verificar_citas(INVENTADAS_CASO5, eps="POSITIVA", evidencia=GLOSA_CASO5)
    assert any("GRAVE" in m for m in _bloqueos_para_radicar("", reporte))


def test_en_los_papeles_reales_marca_la_inventada():
    """El juego dorado: la c15 real trae la misma forma, inventada."""
    casos = json.loads((RAIZ / "tests" / "golden" / "casos_glosas.json").read_text("utf-8"))
    por_id = {c["id"]: c for c in casos["papeles_reales"]}
    c15 = next(c for i, c in por_id.items() if i.startswith("real_549506_c15"))
    assert any(
        "GARANTIZADO POR EL ARTÍCULO 2 DE LA LEY 1751" in f
        for f in _falsas(verificar_citas(c15["texto"], eps=c15["eps"], evidencia=""))
    )
    c14 = next(c for i, c in por_id.items() if i.startswith("real_549506_c14"))
    # 01-12-2026 (Fase 0, MG-36): la c14 copió el art. 2 de la Ley 1751 como lo tenía
    # el motor, «COMPRENDE LOS SERVICIOS DE SALUD…». El texto oficial dice «comprende EL
    # ACCESO A los servicios de salud»: con el catálogo corregido, esa cita se marca, y
    # es la única falsa del papel.
    [falsa] = _falsas(verificar_citas(c14["texto"], eps=c14["eps"], evidencia=""))
    assert "COMPRENDE LOS SERVICIOS DE SALUD" in falsa


# ── 2. Lo que NO se marca ─────────────────────────────────────────────────
def test_la_cita_fiel_del_articulo_no_se_marca():
    """El texto real del art. 2 de la Ley 1751, con la referencia detrás."""
    texto = (
        "EN LOS TÉRMINOS DE LA LEY ESTATUTARIA: “EL DERECHO FUNDAMENTAL A LA SALUD ES AUTÓNOMO "
        "E IRRENUNCIABLE EN LO INDIVIDUAL Y EN LO COLECTIVO.” (ART. 2 LEY 1751 DE 2015)."
    )
    assert PAT_CITA_REFERIDA_DETRAS.findall(texto), "la forma sí se reconoce"
    assert _falsas(verificar_citas(texto, eps="FAMISANAR EPS", evidencia="")) == []


def test_lo_que_se_transcribe_de_la_glosa_no_se_marca():
    """El prompt manda transcribir entre comillas la confesión del auditor."""
    glosa = (
        "SO3401 - NO SE EVIDENCIA SOPORTE DE LA ATENCION PRESTADA EN LA FECHA FACTURADA - "
        "VALOR OBJETADO: $ 120.000"
    )
    texto = (
        "LA PROPIA AUDITORÍA RECONOCE QUE “NO SE EVIDENCIA SOPORTE DE LA ATENCION PRESTADA EN LA "
        "FECHA FACTURADA” (ART. 22 DECRETO 4747 DE 2007), SIN PRECISAR EL DOCUMENTO QUE ECHA DE "
        "MENOS."
    )
    assert PAT_CITA_REFERIDA_DETRAS.findall(texto)
    assert _falsas(verificar_citas(texto, eps="FAMISANAR EPS", evidencia=glosa)) == []


def test_sin_un_articulo_en_el_parentesis_no_se_toca():
    """El CUPS con su resolución, un sistema con su decreto, una cláusula."""
    for texto in (
        "EL CUPS 871121 CORRESPONDE A “RADIOGRAFIA DE TORAX (P.A. O A.P. Y LATERAL)” "
        "(RESOLUCIÓN 2706 DE 2025).",
        "EL HOSPITAL CUMPLE EL “SISTEMA OBLIGATORIO DE GARANTÍA DE CALIDAD EN SALUD” "
        "(DECRETO 1011 DE 2006).",
        "LA TARIFA SALE DEL “ANEXO TÉCNICO DE TARIFAS Y SERVICIOS DEL CONTRATO” (CLÁUSULA "
        "TERCERA).",
        "LA ENTIDAD AFIRMA QUE “SE GLOSAN 3 DIAS DE ESTANCIA DEL 10/08/2026 AL 13/08/2026” "
        "(GLOSA CL0101).",
    ):
        assert PAT_CITA_REFERIDA_DETRAS.findall(texto) == [], texto


def test_la_cita_anidada_con_chevrones_la_revisa_la_otra_red():
    """Así salió la c14 real: “«…»” (ART. 1 LEY 1751 DE 2015)."""
    texto = (
        "Y EN LOS ARTÍCULOS “«LA PRESENTE LEY TIENE POR OBJETO GARANTIZAR EL DERECHO "
        "FUNDAMENTAL A LA SALUD, REGULARLO Y ESTABLECER SUS MECANISMOS DE PROTECCIÓN.»” "
        "(ART. 1 LEY 1751 DE 2015)."
    )
    assert PAT_CITA_REFERIDA_DETRAS.findall(texto) == []


def test_con_un_espacio_despues_de_la_comilla_se_cuenta_una_vez():
    """La otra red ya la reconoce (la norma va adentro); no se cuenta dos veces."""
    texto = (
        "“ EL ARTÍCULO 56 DE LA LEY 1438 DE 2011 ESTABLECE QUE LA IPS TIENE DERECHO A RESPONDER "
        "A LAS GLOSAS SIN RESTRICCIONES INDEBIDAS” (ART. 56 LEY 1438 DE 2011)."
    )
    assert PAT_CITA_REFERIDA_DETRAS.findall(texto), "la forma nueva sí la reconoce"
    reporte = verificar_citas(texto, eps="FAMISANAR EPS", evidencia="")
    assert len(_falsas(reporte)) == 1, _falsas(reporte)


# ── 3. Ninguna red borra ni reescribe por ella ────────────────────────────
# Un escrito del largo de uno real: la limpieza nunca borra más del 60 %, así
# que con uno corto la prueba no mostraría nada.
ESCRITO_CON_LA_NORMA_ADENTRO = (
    "ESE HUS NO ACEPTA LA GLOSA CL0101 POR CONCEPTO DE PERTINENCIA DE LA ESTANCIA, DADO QUE LA "
    "DECISIÓN DE MANTENER AL PACIENTE HOSPITALIZADO CORRESPONDIÓ AL MÉDICO TRATANTE. EL TRATANTE "
    "DECIDIÓ LA ESTANCIA EN EJERCICIO DE LA AUTONOMÍA PROFESIONAL QUE PROTEGE EL ARTÍCULO 17 DE "
    "LA LEY 1751/2015. LA ENTIDAD NO PRECISA QUÉ CRITERIO CLÍNICO SE INCUMPLIÓ NI APORTA EL "
    "CONCEPTO DE UN PAR DE LA MISMA ESPECIALIDAD. EN ESE SENTIDO, “LA AUTONOMÍA DEL MÉDICO NO "
    "PUEDE SER DESCONOCIDA POR EL AUDITOR SEGÚN LA LEY 1751/2015” (ART. 17 LEY 1751/2015). LA "
    "HISTORIA CLÍNICA REPOSA EN EL ARCHIVO INSTITUCIONAL A DISPOSICIÓN DE LA ENTIDAD. POR LO "
    "ANTERIOR, LA OBJECIÓN CARECE DE SUSTENTO TÉCNICO SUFICIENTE PARA MANTENERSE. SE SOLICITA EL "
    "LEVANTAMIENTO DE LA GLOSA Y EL PAGO ÍNTEGRO DE LO FACTURADO."
)


def test_sin_la_evidencia_no_se_mira():
    """El Quality Gate y la limpieza de citas llaman al revisor sin evidencia."""
    assert _falsas(verificar_citas(INVENTADAS_CASO5, eps="POSITIVA")) == []


def test_la_limpieza_de_citas_no_borra_la_oracion_correcta():
    """Lo que encontró la revisión: con la cita marcada ahí, la limpieza borraba
    también «…QUE PROTEGE EL ARTÍCULO 17 DE LA LEY 1751/2015.»"""
    from app.services.dictamen_postprocesor import quitar_citas_invalidas_dinamico

    limpio = quitar_citas_invalidas_dinamico(ESCRITO_CON_LA_NORMA_ADENTRO, eps="NUEVA EPS")
    assert "QUE PROTEGE EL ARTÍCULO 17 DE LA LEY 1751/2015." in limpio


def test_la_red_que_quita_comillas_no_la_reescribe():
    """Se marca y nada más: cómo se corrige lo decide el auditor."""
    from app.services.glosa_service import _descomillar_citas_falsas

    reporte = verificar_citas(INVENTADAS_CASO5, eps="POSITIVA", evidencia=GLOSA_CASO5)
    assert _descomillar_citas_falsas(INVENTADAS_CASO5, reporte["issues"]) == INVENTADAS_CASO5


# ── 4. Lo que encontró la segunda revisión (30-09) ───────────────────────
def test_otra_cita_que_empieza_igual_no_se_reescribe():
    """La red que quita comillas compara por los primeros caracteres: una cita
    de la forma nueva marcada le hacía borrar o reescribir OTRA cita que
    empezara igual. Ahora esa red no usa los avisos de la forma nueva."""
    from app.services.glosa_service import _descomillar_citas_falsas

    for texto in (
        # Una cita corta que empieza igual: se borraba la oración entera.
        "LA DEFENSA SE FUNDA EN «EL DERECHO A LA SALUD», QUE LA ENTIDAD DESCONOCE. ADEMÁS, "
        "“EL DERECHO A LA SALUD ES UN DERECHO FUNDAMENTAL QUE DEBE SER GARANTIZADO POR EL "
        "ESTADO” (ART. 2 LEY 1751 DE 2015). SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.",
        # Una cita verdadera que empieza igual: quedaba «EN LOS TÉRMINOS DE…».
        "LA LEY ESTATUTARIA AMPARA AL PACIENTE AL SEÑALAR QUE «EL DERECHO FUNDAMENTAL A LA "
        "SALUD ES AUTÓNOMO», Y ADEMÁS QUE “EL DERECHO FUNDAMENTAL A LA SALUD ES AUTÓNOMO Y "
        "OBLIGA A LA ENTIDAD A PAGAR SIN DILACIONES” (ART. 2 LEY 1751 DE 2015).",
    ):
        reporte = verificar_citas(texto, eps="FAMISANAR EPS", evidencia=GLOSA_CASO5)
        marcadas = [i for i in reporte["issues"] if i.get("forma") == "referencia_detras"]
        assert marcadas, "la forma nueva sí se marca"
        assert _descomillar_citas_falsas(texto, reporte["issues"]) == texto


def test_la_transcripcion_con_cortes_o_sic_no_se_marca():
    glosa = (
        "SO3401 - NO SE EVIDENCIA SOPORTE DE LA ATENCION PRESTADA EN LA FECHA FACTURADA - "
        "VALOR OBJETADO: $ 120.000"
    )
    for cita in (
        "“NO SE EVIDENCIA SOPORTE […] EN LA FECHA FACTURADA”",
        "“NO SE EVIDENCIA SOPORTE DE LA ATENCION PRESTADA (SIC) EN LA FECHA FACTURADA”",
    ):
        texto = f"LA AUDITORÍA DICE {cita} (ART. 22 DECRETO 4747 DE 2007), SIN PRECISAR QUÉ FALTA."
        assert PAT_CITA_REFERIDA_DETRAS.findall(texto), cita
        assert _falsas(verificar_citas(texto, eps="NUEVA EPS", evidencia=glosa)) == [], cita


def test_la_misma_cita_inventada_dos_veces_cuenta_dos():
    cita = (
        "“LOS PLANES DE BENEFICIOS DEBEN INCLUIR LA TOTALIDAD DE LOS SERVICIOS DE SALUD "
        "OBLIGATORIOS” (ART. 48 LEY 100 DE 1993)"
    )
    texto = f"PRIMERO, {cita}. SEGUNDO, SE REITERA QUE {cita}."
    reporte = verificar_citas(texto, eps="POSITIVA", evidencia=GLOSA_CASO5)
    (aviso,) = [i for i in reporte["issues"] if i["tipo"] == "CITA_LITERAL_FALSA"]
    assert aviso["veces"] == 2
