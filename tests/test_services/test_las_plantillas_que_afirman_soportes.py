"""Sin soportes a la vista, no van las plantillas que afirman soportes (aprobado el 30-09-2026).

Catorce plantillas del banco HUS afirman que un documento del caso está: «LA
HISTORIA CLÍNICA… FUE EFECTIVAMENTE REMITIDA» (SO-G01), «LA FACTURA FUE
RADICADA ACOMPAÑADA DE LA TOTALIDAD DE LOS SOPORTES» (SO-G02), «CONSTA EN EL
INFORME ANEXO» (TA-G11)… Cuando la factura no tiene ningún soporte a la vista,
el aviso de expediente vacío (GL-4683) le prohíbe a la IA justo eso, y en modo
plantilla la misma IA recibía la orden de copiarlas palabra por palabra. En la
batería del 30-09 el SO salió enumerando «(I)… (IX)» documentos que nadie vio.

Yesid aprobó no usarlas sin soportes («Plantillas SO sin soportes»). Con el
mismo criterio salen también la SO-G09 («EL HUS APORTÓ LA TOTALIDAD DE LOS
SOPORTES») y la SO-G03 («EL HUS CUENTA CON LA AUTORIZACIÓN PREVIA»). Con
soportes, todo sigue como antes.

El 01-10 Yesid aprobó apartar también la SO-G10 («EL PRESUNTO SOPORTE FALTANTE
PUEDE ENCONTRARSE EN FOLIO DISTINTO… O EN OTRA SECCIÓN DEL EXPEDIENTE»): con el
expediente vacío insinúa un documento que nadie ha visto. Sin soportes ya no
queda ninguna plantilla SO del banco: la IA contesta con las reglas del módulo
y el aviso de expediente vacío.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.test_services.test_la_arl_sin_el_regimen_de_salud import _prompts_del_motor

RAIZ = Path(__file__).resolve().parents[2]
_BANCO = {
    p["codigo_glosa"]: p["argumento"]
    for p in json.loads((RAIZ / "data" / "plantillas_hus_base.json").read_text(encoding="utf-8"))[
        "plantillas"
    ]
}
# Las catorce que encontró la revisión del 30-09 (bitácora, PENDIENTE).
CATORCE = {
    "SO-G01",
    "SO-G02",
    "SO-G04",
    "SO-G05",
    "SO-G06",
    "SO-G07",
    "SO-G08",
    "CO-G03",
    "CO-G09",
    "FA-G03",
    "CL-G03",
    "CL-G05",
    "CL-G08",
    "TA-G11",
}
GLOSA_SO = (
    "SO0101 - NO SE EVIDENCIA EPICRISIS DE LA HOSPITALIZACION - CUPS 890602 - "
    "Valor objetado: $ 312.000"
)


def test_se_reconocen_las_catorce_y_las_que_dicen_lo_mismo():
    from app.services.few_shot_gold import afirma_soportes

    afirman = {c for c, texto in _BANCO.items() if afirma_soportes(texto)}
    # La SO-G10, desde el 01-10: lo insinúa («PUEDE ENCONTRARSE EN… OTRA SECCIÓN
    # DEL EXPEDIENTE»). La CO-G08, desde el 09-10 (batería 1775d4c6): «EL
    # TRASLADO FACTURADO CUENTA CON LA ORDEN MÉDICA, EL FORMATO DE REMISIÓN…».
    assert afirman == CATORCE | {"SO-G09", "SO-G03", "SO-G10", "CO-G08"}


def test_las_demas_no_se_tocan():
    """«La entidad no ha aportado…», «el anexo técnico…», «servicios
    efectivamente prestados» no afirman que un documento del caso esté."""
    from app.services.few_shot_gold import afirma_soportes

    for codigo in ("TA-G02", "TA-G07", "TA-G08", "TA-G10", "FA-G04", "CO-G01"):
        assert not afirma_soportes(_BANCO[codigo]), codigo


def _ejemplos(Sesion, codigo: str, sin_soportes: bool) -> list[str]:
    from app.services.few_shot_gold import obtener_ejemplos_gold

    db = Sesion()
    try:
        ejemplos = obtener_ejemplos_gold(
            db, "NUEVA EPS", codigo, texto_glosa=GLOSA_SO, sin_soportes=sin_soportes
        )
    finally:
        db.close()
    return [e["argumento"] for e in ejemplos]


def test_sin_soportes_no_se_sirven(banco_hus):
    from app.services.few_shot_gold import afirma_soportes

    ejemplos = _ejemplos(banco_hus, "SO0101", sin_soportes=True)
    assert not any(afirma_soportes(e) for e in ejemplos)
    # Ni la SO-G10, la única SO que quedaba (01-10).
    assert not any(e.startswith(_BANCO["SO-G10"][:80]) for e in ejemplos)


def test_con_soportes_va_la_de_su_documento(banco_hus):
    """Con soportes a la vista. Hasta el 28-10 se servían las tres SO más usadas
    (SO-G01, SO-G02 y SO-G03), hablara la glosa de lo que hablara. Desde MG-14
    (Yesid, 28-10-2026: «dale, arregla el 1 y el 2»), a una glosa por la
    epicrisis le va la de la epicrisis."""
    ejemplos = _ejemplos(banco_hus, "SO0101", sin_soportes=False)
    assert [e[:80] for e in ejemplos] == [_BANCO["SO-G06"][:80]]


def test_la_que_se_aparta_deja_su_lugar_a_la_siguiente(banco_hus):
    """Antes se tomaban las tres primeras y después se filtraba: una familia
    podía quedarse con una sola plantilla que no venía al caso."""
    ejemplos = _ejemplos(banco_hus, "CL0101", sin_soportes=True)
    assert len(ejemplos) == 3


@pytest.mark.asyncio
async def test_el_prompt_sin_soportes(monkeypatch, banco_hus):
    """El motor completo: la factura no tiene ningún soporte (el índice no la
    encuentra y no se adjuntó nada)."""
    _, user = await _prompts_del_motor(monkeypatch, banco_hus, "NUEVA EPS", GLOSA_SO)
    assert "FUE EFECTIVAMENTE REMITIDA" not in user
    assert "RADICADA ACOMPAÑADA DE LA TOTALIDAD" not in user


# Un ejemplo de la pantalla que no afirma ni insinúa soportes: exige que la
# entidad precise qué echa de menos.
NEUTRO = (
    "ESE HUS NO ACEPTA LA GLOSA, POR CUANTO LA ENTIDAD NO PRECISA QUÉ DOCUMENTO NI QUÉ FOLIO "
    "ECHA DE MENOS, COMO LO EXIGE EL MANUAL ÚNICO DE GLOSAS. SE SOLICITA EL LEVANTAMIENTO DE "
    "LA GLOSA."
)


@pytest.mark.asyncio
async def test_los_ejemplos_de_la_pantalla_tambien(monkeypatch, banco_hus):
    pista = "PISTA DEL GESTOR: FRASES CORTAS."
    system, _ = await _prompts_del_motor(
        monkeypatch,
        banco_hus,
        "NUEVA EPS",
        GLOSA_SO,
        few_shots=[_BANCO["SO-G01"], _BANCO["SO-G10"], NEUTRO],
        hint_gestor=pista,
    )
    assert "FUE EFECTIVAMENTE REMITIDA" not in system
    assert "PUEDE ENCONTRARSE EN FOLIO DISTINTO" not in system
    assert NEUTRO[:80] in system
    assert pista in system
