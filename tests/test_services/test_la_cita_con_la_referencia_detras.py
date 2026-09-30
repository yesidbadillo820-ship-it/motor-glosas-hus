"""La cita «textual» inventada con la referencia detrás (caso 5 de la prueba, 30-09-2026).

El escrito de POSITIVA traía tres citas entre comillas, las tres inventadas:

    SE CITAN TEXTUALMENTE LAS NORMAS APLICABLES: “EL DERECHO A LA SALUD ES UN
    DERECHO FUNDAMENTAL QUE DEBE SER GARANTIZADO POR EL ESTADO” (ART. 2 LEY 1751
    DE 2015). “LOS PLANES DE BENEFICIOS DEBEN INCLUIR…” (ART. 48 LEY 100 DE
    1993). “LOS PROCEDIMIENTOS INCLUIDOS EN EL CUPS…” (ART. 12 RESOLUCIÓN 2641
    DE 2024).

El revisor no dijo nada de ninguna: solo reconocía las comillas dobles con el
verbo delante («ESTABLECE: “…”») o con la norma adentro («“EL ARTÍCULO 56…”»).
Ahora reconoce también la referencia detrás, entre paréntesis. Nada se
reescribe: la red que quita comillas no toca esta forma. El hallazgo es grave
y el escrito queda «no listo» hasta que el auditor lo corrija.

Probado contra los 22 papeles reales del juego dorado: marca dos citas más, y
las dos son inventadas (la c15, y la «cláusula sexta» de la c08, que no dice lo
que dice el contrato cargado).
"""

from __future__ import annotations

import json
from pathlib import Path

from app.services.citation_verifier import PAT_CITA_REFERIDA_DETRAS, verificar_citas

RAIZ = Path(__file__).resolve().parents[2]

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


def test_las_tres_citas_inventadas_del_caso_5_se_marcan_graves():
    reporte = verificar_citas(INVENTADAS_CASO5, eps="POSITIVA")
    falsas = _falsas(reporte)
    assert len(falsas) == 3, falsas
    assert any("GARANTIZADO POR EL ESTADO" in f for f in falsas)
    assert any("LOS PLANES DE BENEFICIOS DEBEN INCLUIR" in f for f in falsas)
    assert any("LOS PROCEDIMIENTOS INCLUIDOS EN EL CUPS" in f for f in falsas)
    assert reporte["tiene_problemas_graves"]


def test_el_escrito_queda_no_listo():
    from app.services.glosa_service import _bloqueos_para_radicar

    reporte = verificar_citas(INVENTADAS_CASO5, eps="POSITIVA")
    assert any("GRAVE" in m for m in _bloqueos_para_radicar("", reporte))


def test_la_red_que_quita_comillas_no_la_reescribe():
    """Solo se marca: la decisión de cómo corregirla es del auditor."""
    from app.services.glosa_service import _descomillar_citas_falsas

    reporte = verificar_citas(INVENTADAS_CASO5, eps="POSITIVA")
    assert _descomillar_citas_falsas(INVENTADAS_CASO5, reporte["issues"]) == INVENTADAS_CASO5


def test_la_cita_fiel_del_articulo_no_se_marca():
    """El texto real del art. 2 de la Ley 1751, con la referencia detrás."""
    texto = (
        "EN LOS TÉRMINOS DE LA LEY ESTATUTARIA: “EL DERECHO FUNDAMENTAL A LA SALUD ES AUTÓNOMO "
        "E IRRENUNCIABLE EN LO INDIVIDUAL Y EN LO COLECTIVO.” (ART. 2 LEY 1751 DE 2015)."
    )
    assert _falsas(verificar_citas(texto, eps="FAMISANAR EPS")) == []


def test_la_frase_de_la_glosa_con_otra_cosa_en_el_parentesis_no_se_toca():
    texto = (
        "LA ENTIDAD AFIRMA QUE “SE GLOSAN 3 DIAS DE ESTANCIA DEL 10/08/2026 AL 13/08/2026” "
        "(GLOSA CL0101), LO QUE NO SE AJUSTA A LA EVOLUCIÓN DEL PACIENTE."
    )
    assert PAT_CITA_REFERIDA_DETRAS.findall(texto) == []
    assert _falsas(verificar_citas(texto, eps="DISPENSARIO MEDICO")) == []


def test_la_cita_anidada_con_chevrones_no_se_cuenta_dos_veces():
    """Así salió la c14 real: “«…»” (ART. 1 LEY 1751 DE 2015). La revisa la red
    de chevrones; esta no la vuelve a contar."""
    texto = (
        "Y EN LOS ARTÍCULOS “«LA PRESENTE LEY TIENE POR OBJETO GARANTIZAR EL DERECHO "
        "FUNDAMENTAL A LA SALUD, REGULARLO Y ESTABLECER SUS MECANISMOS DE PROTECCIÓN.»” "
        "(ART. 1 LEY 1751 DE 2015)."
    )
    assert PAT_CITA_REFERIDA_DETRAS.findall(texto) == []


def test_en_los_papeles_reales_marca_solo_las_inventadas():
    """El juego dorado: las dos que marca de más son citas inventadas."""
    casos = json.loads((RAIZ / "tests" / "golden" / "casos_glosas.json").read_text("utf-8"))
    por_id = {c["id"]: c for c in casos["papeles_reales"]}
    c15 = next(c for i, c in por_id.items() if i.startswith("real_549506_c15"))
    assert any(
        "GARANTIZADO POR EL ARTÍCULO 2 DE LA LEY 1751" in f
        for f in _falsas(verificar_citas(c15["texto"], eps=c15["eps"]))
    )
    c14 = next(c for i, c in por_id.items() if i.startswith("real_549506_c14"))
    assert _falsas(verificar_citas(c14["texto"], eps=c14["eps"])) == []
