"""El quality gate y el contrato de la propia entidad (10-12-2026, HUS0000580254, FAMISANAR).

Yesid hizo «⚡ Analizar todos» en la glosa #10124 (136 renglones). Quedaron NO LISTO los
renglones de tarifa (TA0101, los dos TA0601 y el TA0701) y el SO5801, con el recuadro
«⛔ EL QUALITY GATE NO APROBÓ ESTE ESCRITO». Todos traían el mismo hallazgo: «1 número(s) de
contrato citado(s) en el dictamen no aparecen en el input ni en las cláusulas:
S-13-1-03-1-04958. Probable fabricación.» Es el contrato de FAMISANAR. El motor lo tiene
en su catálogo (`CONTRATOS_HUS`) y se lo pasa a la IA en el prompt. La revisión lo buscaba
solo en el texto de la glosa. El párrafo de tarifa que agrega el motor lo escribe sin
guiones, «S13103104958», como lo guardó la base.

El TA0601 traía además «1 referencia(s) colgante(s) sin número: «la ley, l…»». Era la cita
del art. 871 del Código de Comercio, entre comillas: «… SEGÚN LA LEY, LA COSTUMBRE O LA
EQUIDAD NATURAL.»

Lo que se cuida:
  · el contrato que el catálogo le da a la misma entidad no es inventado, con guiones o sin
    ellos;
  · se siguen marcando el contrato de otra entidad, el número que no está en el catálogo y
    el que se revisa sin saber la entidad;
  · lo que va entre comillas no cuenta como referencia colgante;
  · la colgante de verdad de esa factura («EN EL ART. EN CUANTO A LA OBJECIÓN TARIFARIA»)
    se sigue marcando.

Los textos de abajo son pedazos de los escritos de la IA en esa factura. No traen datos del
paciente.
"""

from __future__ import annotations

import pytest

from app.services.glosa_ia_prompts import contratos_de_la_entidad, numero_sin_signos
from app.services.quality_gate.post_validator import (
    check_contratos_no_fabricados,
    check_referencias_colgantes,
    post_validar_dictamen,
)

FAMISANAR = "FAMISANAR EPS"

LA_GLOSA_DEL_TA0101 = (
    "TA0101 El cargo por estancias u observación de urgencias, que viene relacionado o "
    "justificado en los soportes de cobro, presenta diferencia con los valores pactados o "
    "establecidos por la norma"
)

# Del TA0101: la frase de la IA y el párrafo de tarifa que agrega el motor.
EL_CONTRATO_DEL_TA0101 = (
    "EL SERVICIO SE FACTURÓ DE ACUERDO CON LA TARIFA ESTABLECIDA EN EL CONTRATO "
    "S-13-1-03-1-04958, APLICABLE A TRAVÉS DE LA MODALIDAD SOAT UVB MENOS CINCO POR CIENTO. "
    "EN CUANTO A LA OBJECIÓN TARIFARIA: ENTRE LAS PARTES SE ENCUENTRA VIGENTE EL CONTRATO "
    "S13103104958 A LA FECHA DE PRESTACIÓN DEL SERVICIO, QUE FIJA LA TARIFA APLICABLE."
)

# Del TA0601: la cita del art. 871 del Código de Comercio, entre comillas.
EL_871_DEL_TA0601 = (
    "«LOS CONTRATOS DEBERÁN CELEBRARSE Y EJECUTARSE DE BUENA FE Y, EN CONSECUENCIA, "
    "OBLIGARÁN NO SÓLO A LO PACTADO EXPRESAMENTE EN ELLOS, SINO A TODO LO QUE CORRESPONDA A "
    "LA NATURALEZA DE LOS MISMOS, SEGÚN LA LEY, LA COSTUMBRE O LA EQUIDAD NATURAL.» "
    "(CÓDIGO DE COMERCIO ART. 871)."
)

# Del TA0701: la que sí cuelga. La IA empezó otra cita y siguió con el párrafo del motor.
LA_COLGANTE_DEL_TA0701 = (
    "EN VIRTUD DE LO ANTERIOR, Y FUNDADO EN EL ART. 1602 DEL CÓDIGO CIVIL «TODO CONTRATO "
    "LEGALMENTE CELEBRADO ES UNA LEY PARA LOS CONTRATANTES», EN EL ART. EN CUANTO A LA "
    "OBJECIÓN TARIFARIA: ENTRE LAS PARTES SE ENCUENTRA VIGENTE EL CONTRATO."
)

LO_QUE_DIJO_EL_GATE = "S-13-1-03-1-04958"


# ── El contrato del catálogo ─────────────────────────────────────────────


def test_el_contrato_de_famisanar_esta_en_el_catalogo_con_y_sin_guiones():
    propios = contratos_de_la_entidad(FAMISANAR)
    assert numero_sin_signos("S-13-1-03-1-04958") in propios
    assert numero_sin_signos("S13103104958") in propios
    assert numero_sin_signos("s-13-1-03-1-04958") == "S13103104958"


@pytest.mark.parametrize("eps", ["", None, "OTRA / SIN DEFINIR", "SIN DEFINIR"])
def test_sin_entidad_identificada_no_hay_contratos_propios(eps):
    assert contratos_de_la_entidad(eps) == set()


def test_el_contrato_de_la_misma_entidad_no_es_inventado():
    r = check_contratos_no_fabricados(
        EL_CONTRATO_DEL_TA0101, texto_glosa_input=LA_GLOSA_DEL_TA0101, eps=FAMISANAR
    )
    assert r.ok, r.razon


def test_sin_saber_la_entidad_se_sigue_marcando():
    r = check_contratos_no_fabricados(EL_CONTRATO_DEL_TA0101, texto_glosa_input=LA_GLOSA_DEL_TA0101)
    assert not r.ok and r.severidad == "ERROR"
    assert LO_QUE_DIJO_EL_GATE in r.razon


@pytest.mark.parametrize("otra", ["DISPENSARIO MEDICO", "NUEVA EPS", "OTRA / SIN DEFINIR"])
def test_en_la_glosa_de_otra_entidad_se_sigue_marcando(otra):
    r = check_contratos_no_fabricados(
        EL_CONTRATO_DEL_TA0101, texto_glosa_input=LA_GLOSA_DEL_TA0101, eps=otra
    )
    assert not r.ok and r.severidad == "ERROR"
    assert LO_QUE_DIJO_EL_GATE in r.razon


def test_un_numero_que_no_esta_en_el_catalogo_se_sigue_marcando():
    dictamen = "LA TARIFA DEL CONTRATO S-99-9-99-9-99999 VIGENTE. SE SOLICITA EL LEVANTAMIENTO."
    r = check_contratos_no_fabricados(
        dictamen, texto_glosa_input=LA_GLOSA_DEL_TA0101, eps=FAMISANAR
    )
    assert not r.ok
    assert "S-99-9-99-9-99999" in r.razon


# ── Lo que va entre comillas ─────────────────────────────────────────────


def test_la_cita_del_871_entre_comillas_no_es_colgante():
    r = check_referencias_colgantes(EL_871_DEL_TA0601)
    assert r.ok, r.razon


@pytest.mark.parametrize(
    "cita",
    [
        # Como la vio el gate, antes de que el motor pase el escrito a mayúsculas.
        "obligarán a todo lo que corresponda a la naturaleza de los mismos, «según la ley, la "
        "costumbre o la equidad natural» (C. Co., art. 871).",
        "obligarán a todo lo que corresponda a la naturaleza de los mismos, “según la ley, la "
        "costumbre o la equidad natural” (C. Co., art. 871).",
        'obligarán a todo lo que corresponda a la naturaleza de los mismos, "según la ley, la '
        'costumbre o la equidad natural" (C. Co., art. 871).',
    ],
)
def test_ninguna_clase_de_comillas_cuenta(cita):
    r = check_referencias_colgantes(cita)
    assert r.ok, r.razon


def test_la_colgante_del_ta0701_se_sigue_marcando():
    r = check_referencias_colgantes(LA_COLGANTE_DEL_TA0701)
    assert not r.ok and r.severidad == "ERROR"
    assert "EL ART. E" in r.razon


@pytest.mark.parametrize(
    "texto",
    [
        "«TODO CONTRATO ES UNA LEY PARA LOS CONTRATANTES». EL ART. EN ESTE SENTIDO ES CLARO",
        'EL ART. EN ESTE SENTIDO DICE "LO PACTADO"',
        "Conforme a la Ley, la afirmación de la EPS no procede. «Texto de la norma».",
    ],
)
def test_lo_de_afuera_de_las_comillas_se_sigue_leyendo(texto):
    r = check_referencias_colgantes(texto)
    assert not r.ok and r.severidad == "ERROR"


# ── Los dos juntos, como los corre el gate ───────────────────────────────


def test_el_gate_ya_no_frena_el_escrito_por_el_contrato_ni_por_el_871():
    dictamen = (
        "ESE HUS NO ACEPTA LA GLOSA TA0601 POR CONCEPTO DE TARIFAS, INTERPUESTA POR FAMISANAR "
        f"EPS. {EL_CONTRATO_DEL_TA0101} {EL_871_DEL_TA0601} SE SOLICITA EL LEVANTAMIENTO DE "
        "LA GLOSA."
    )
    resultado = post_validar_dictamen(
        dictamen,
        eps=FAMISANAR,
        texto_glosa_input=LA_GLOSA_DEL_TA0101,
        valor_objetado_input=8680,
    )
    assert resultado.checks["contratos_fabricados"].ok, resultado.checks[
        "contratos_fabricados"
    ].razon
    assert resultado.checks["referencias_colgantes"].ok, resultado.checks[
        "referencias_colgantes"
    ].razon
    assert resultado.checks["contrato_otra_eps"].ok
