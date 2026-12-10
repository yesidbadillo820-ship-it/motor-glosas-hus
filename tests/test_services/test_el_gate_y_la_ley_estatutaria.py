"""El quality gate y la «Ley Estatutaria 1751» (10-12-2026, HUS0000580254, FAMISANAR).

Yesid pegó la pantalla de la glosa. El CL0101 (tres renglones, $ 2.237.200) tenía este
recuadro: «⛔ EL QUALITY GATE NO APROBÓ ESTE ESCRITO … 1 referencia(s) colgante(s) sin
número: «DE LA LEY E…»». La IA había escrito «ARTÍCULO 17 DE LA LEY ESTATUTARIA 1751 DE
2015». La cita tiene número, pero la revisión de referencias colgantes lo esperaba justo
después de «LEY». El gate pidió el escrito tres veces y lo dejó NO LISTO.

Pasa lo mismo con lo que copia la IA de los textos oficiales: «DECRETO NÚMERO 780 DE 2016»,
«CIRCULAR EXTERNA 047 DE 2025». Y con «el acuerdo de voluntades», que es el contrato y no
una norma.

Además, la médica ya había contestado ese CL0101 en su trámite de DGH (MG-26). Si se
pegaba su texto con «✍ Corregir a mano», el recuadro rojo del gate se quedaba en el
dictamen. Con él se quedaba la marca, y el renglón seguía NO LISTO aunque el escrito de
la IA ya no estuviera.

Lo que se cuida:
  · las citas con una palabra entre la norma y su número no son colgantes;
  · las colgantes de verdad se siguen marcando («EL ART. EN ESTE SENTIDO»);
  · el escrito que cambia una persona sale sin el recuadro del gate, y su renglón queda
    LISTO si los frenos de «Corregir a mano» no encuentran nada;
  · el aviso de una sección de varios códigos no se toca, porque puede ser de otra.

El texto de la médica y los datos del paciente no van aquí. Se usa solo la parte de ley
del escrito de la IA, que es la misma en todas las glosas CL.
"""

from __future__ import annotations

import pytest

from app.services import quality_gate_adapter as qga
from app.services import veredicto_guardado as vg
from app.services.escrito_a_mano import dictamen_con_el_escrito
from app.services.escrito_del_dictamen import escrito_del_dictamen
from app.services.glosa_service import _bloqueos_para_radicar
from app.services.marcas_de_bloqueo import (
    MARCA_QUALITY_GATE_NO_APROBO,
    MOTIVO_QUALITY_GATE_NO_APROBO,
)
from app.services.quality_gate.post_validator import check_referencias_colgantes
from tests.test_services.test_quality_gate_f6 import _no_aprobado
from tests.test_tools.test_pegar_escritos_en_el_motor import (  # noqa: F401  (fixtures)
    ESCRITO_IA,
    ESCRITO_NUEVO,
    _datos,
    _dictamen,
    _respuestas,
    db,
    factura,
    herramienta,
)

# La parte de ley del CL0101 que escribió la IA en la HUS0000580254, tal cual.
LA_LEY_DEL_CL0101 = (
    "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE PRESUNTA NO PERTINENCIA CLÍNICA DEL SERVICIO "
    "PRESTADO, DADO QUE LA PRESCRIPCIÓN Y EJECUCIÓN DEL SERVICIO OBEDECIÓ AL CRITERIO DEL "
    "MÉDICO TRATANTE EN EJERCICIO DE SU AUTONOMÍA PROFESIONAL, GARANTIZADA POR EL ARTÍCULO "
    '17 DE LA LEY ESTATUTARIA 1751 DE 2015: "SE GARANTIZA LA AUTONOMÍA DE LOS PROFESIONALES '
    "DE LA SALUD PARA ADOPTAR DECISIONES SOBRE EL DIAGNÓSTICO Y TRATAMIENTO DE LOS PACIENTES "
    'QUE TIENEN A SU CARGO". DICHA AUTONOMÍA ESTÁ TAMBIÉN AMPARADA POR EL ARTÍCULO 17 DE LA '
    "LEY 23 DE 1981 (CÓDIGO DE ÉTICA MÉDICA), LA LEY 1164 DE 2007 Y RATIFICADA POR LA CORTE "
    "CONSTITUCIONAL EN SENTENCIA C-313 DE 2014."
)

LO_QUE_DIJO_EL_GATE = "1 referencia(s) colgante(s) sin número: «DE LA LEY E…»"


def _recuadro() -> str:
    return qga.recuadro_no_aprobado(_no_aprobado(("ERROR", LO_QUE_DIJO_EL_GATE)))


# ── Las citas con número no son colgantes ────────────────────────────────


def test_la_ley_estatutaria_del_cl0101_no_es_colgante():
    r = check_referencias_colgantes(LA_LEY_DEL_CL0101)
    assert r.ok, r.razon


@pytest.mark.parametrize(
    "cita",
    [
        # Lo que la IA copia de los textos oficiales del corpus.
        "CONFORME AL ARTÍCULO 2.5.3.4.5 DEL DECRETO NÚMERO 780 DE 2016, LAS ENTIDADES",
        "DE LA RESOLUCIÓN NÚMERO 2808 DE 2022, ACTO ADMINISTRATIVO",
        "LA CIRCULAR EXTERNA 047 DE 2025 DEL MINISTERIO DE SALUD",
        "la Circular Externa número 047 de 2025",
        "la Circular Externa Conjunta 34 del 22 de julio",
        "DEL DECRETO LEY 1281 DE 2002",
        "EL DECRETO ÚNICO REGLAMENTARIO 780 DE 2016",
        "LA RESOLUCIÓN No. 2284 DE 2023 DISPONE",
        "LA RESOLUCIÓN N.° 2284 DE 2023 DISPONE",
        # El contrato no es una norma sin número.
        "LA TARIFA PACTADA EN EL ACUERDO DE VOLUNTADES SUSCRITO ENTRE LAS PARTES",
        "EL ACUERDO CONTRACTUAL VIGENTE FIJA LA TARIFA",
        # Las de siempre.
        "Según el Art. 168 de la Ley 100 de 1993, la atención es obligatoria.",
        "NOTA: DE ACUERDO AL ARTÍCULO 57 DE LA LEY 1438 DE 2011, DE NO OBTENERSE RATIFICACIÓN",
    ],
)
def test_la_cita_con_numero_no_es_colgante(cita):
    r = check_referencias_colgantes(cita)
    assert r.ok, r.razon


@pytest.mark.parametrize(
    "colgante",
    [
        "PORQUE EL ART. EN ESTE SENTIDO QUEDA CLARO QUE NO PROCEDE",
        "EL ART. LA AFIRMACIÓN DE LA EPS NO TIENE SUSTENTO",
        "Conforme a la Ley, la afirmación de la EPS no procede.",
        "DE LA CIRCULAR CONJUNTA EL OBJETIVO ES CLARO",
        "DE LA LEY ESTATUTARIA EN ESTE SENTIDO",
        "EL ACUERDO EN ESTE SENTIDO",
    ],
)
def test_la_colgante_de_verdad_se_sigue_marcando(colgante):
    r = check_referencias_colgantes(colgante)
    assert not r.ok and r.severidad == "ERROR"


# ── El escrito que cambia una persona sale sin el recuadro ───────────────


def test_el_recuadro_se_quita_y_el_aviso_de_una_seccion_no():
    escrito = _dictamen(LA_LEY_DEL_CL0101)
    seccion = qga.nota_de_seccion_no_aprobada("SO0101", _no_aprobado(("ERROR", "cifra inventada")))
    con = escrito + _recuadro() + seccion
    assert MOTIVO_QUALITY_GATE_NO_APROBO in _bloqueos_para_radicar(escrito + _recuadro())

    sin = qga.sin_el_recuadro_no_aprobado(con)
    assert sin == escrito + seccion
    assert "⛔" not in sin and LO_QUE_DIJO_EL_GATE not in sin
    assert MOTIVO_QUALITY_GATE_NO_APROBO not in _bloqueos_para_radicar(escrito)


def test_sin_el_recuadro_el_dictamen_queda_igual():
    escrito = _dictamen(LA_LEY_DEL_CL0101)
    assert qga.sin_el_recuadro_no_aprobado(escrito) == escrito
    assert qga.sin_el_recuadro_no_aprobado("") == ""


def test_corregir_a_mano_quita_el_recuadro_del_escrito_de_la_ia():
    nuevo, que_cambio = dictamen_con_el_escrito(_dictamen(ESCRITO_IA) + _recuadro(), ESCRITO_NUEVO)
    assert que_cambio == "el escrito"
    assert escrito_del_dictamen(nuevo).strip() == ESCRITO_NUEVO
    assert MARCA_QUALITY_GATE_NO_APROBO not in nuevo


def test_el_texto_pegado_deja_el_renglon_listo(db, factura):  # noqa: F811
    # Como el CL0101 de la HUS0000580254: el gate no aprobó el escrito de la IA, y se
    # pega el de una persona (aquí, con la herramienta que usa el mismo código que
    # «Corregir a mano» y la «📋 Respuesta de DGH»).
    for g in _respuestas(db, factura):
        g.dictamen = _dictamen(ESCRITO_IA) + _recuadro()
        g.veredicto_radicar = vg.NO_LISTO
    db.commit()

    resultados, _ = herramienta.pegar(db, _datos(), aplicar=True)

    assert [r.que_hace for r in resultados] == ["pega"]
    assert resultados[0].despues == "LISTO"
    for g in _respuestas(db, factura):
        db.refresh(g)
        assert escrito_del_dictamen(g.dictamen).strip() == ESCRITO_NUEVO
        assert MARCA_QUALITY_GATE_NO_APROBO not in g.dictamen
        assert g.veredicto_radicar == vg.LISTO
