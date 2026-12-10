"""El SMDLV que el motor le enseña a la IA no se cambia por la frase neutra
(décima revisión en contra, 20-10-2026).

Desde el 09-12-2026 el SMDLV 2026 es el del decreto, $58.364 (P-100), y el prompt ya
no le pide a la IA escribir la multiplicación: cita la resolución (P-104).

El motor le daba a la IA el SMDLV 2026 de `app/services/uvb.py` (entonces $58.375): en
`SYSTEM_BASE` (glosa_ia_prompts.py) y en el bloque del agente tarifario
(multi_agente.py, «$58,375»), y le pide escribir la multiplicación de la tarifa
propia (Res. 124/2026 de la ESE HUS). Pero la red de la Ronda 13
(`_neutralizar_valores_inventados`) solo respetaba las constantes escritas a
mano en `_DIGITOS_CONSTANTES_LEGITIMOS`, y ahí el SMDLV «2026» era otro
(47.450). En el Holter 895001 de COOSALUD el papel y la OBSERVACION del DGH
quedaban «8,56 SMDLV × EL VALOR OBJETADO CONSIGNADO EN EL EXPEDIENTE = $500.000»:
que el SMDLV valía lo objetado ($60.000).

El arreglo es un dato: la lista toma el SMDLV y la UVB de `uvb.py`, por
vigencia, sin quitar ninguna de las que ya tenía. Así el prompt, el agente
tarifario y la red usan el mismo número. Un SMDLV inventado se sigue cambiando.

Corre el motor de verdad, con la IA reemplazada por un texto fijo (el arnés de
test_revision_b_plata.py).
"""

from __future__ import annotations

import re
from html import unescape

import pytest

from app.models.db import GlosaRecord
from app.services import uvb
from app.services.glosa_service import (
    _DIGITOS_CONSTANTES_LEGITIMOS,
    GlosaService,
    _neutralizar_valores_inventados,
)
from tests.test_api.test_revision_b_plata import (  # noqa: F401 — fixtures
    client,
    db_session,
    llamadas_ia,
)

NEUTRA = "EL VALOR OBJETADO CONSIGNADO EN EL EXPEDIENTE"

# El Holter de la Res. 124/2026 (app/services/tarifas_oficiales.py, 895001H:
# factor 8,56 SMDLV, valor oficial $500.000), facturado por lo oficial.
HOLTER = (
    "TA0201 - DIFERENCIA EN TARIFA - CUPS 895001 - MONITOREO ELECTROCARDIOGRAFICO CONTINUO "
    "(HOLTER) - VALOR FACTURADO: $ 500.000 - VALOR OBJETADO: $ 60.000"
)
INICIO = (
    "ESE HUS NO ACEPTA LA GLOSA TA0201. EL MONITOREO ELECTROCARDIOGRÁFICO CONTINUO (HOLTER, "
    "CUPS 895001) TIENE TARIFA PROPIA FIJADA EN LA RESOLUCIÓN 124 DE 2026 DE LA ESE HUS: "
)
FIN = (
    ", QUE ES EXACTAMENTE LO FACTURADO. POR LO ANTERIOR SE SOLICITA EL LEVANTAMIENTO TOTAL "
    "DE LA GLOSA."
)
MULTIPLICACION = "8,56 SMDLV × $58.364 (SMDLV 2026) = $500.000"
A_RAZON = "8,56 SMDLV, A RAZÓN DE $58.364 POR SMDLV EN 2026, PARA UN TOTAL DE $500.000"
# Con coma de miles, como lo escribe el bloque del agente tarifario.
CON_COMA = "FACTOR 8,56 × SMDLV 2026 ($58,364) = $500.000"
INVENTADO = "8,56 SMDLV × $61.234 (SMDLV 2026) = $500.000"


def _plano(texto: str | None) -> str:
    t = unescape(re.sub(r"<[^>]+>", " ", texto or ""))
    return re.sub(r"\s+", " ", t).strip().upper()


def _holter(client, db_session, monkeypatch, cuenta: str, prompts: list | None = None):  # noqa: F811
    """El papel guardado, la OBSERVACION del DGH y la glosa del Holter de COOSALUD."""
    from app.services.exportar_dgh import generar_filas_dgh

    async def _ia(self, system, user, eps="", codigo="", **kw):
        if prompts is not None:
            prompts.append(f"{system}\n{user}")
        return (f"<argumento>{INICIO}{cuenta}{FIN}</argumento>", "prueba/fija")

    monkeypatch.setattr(GlosaService, "_llamar_ia", _ia)
    r = client.post(
        "/analizar",
        data=dict(
            eps="COOSALUD",
            etapa="RESPUESTA",
            valor_aceptado="0",
            modo_respuesta="defender",
            tabla_excel=HOLTER,
            numero_factura="HUS0000549506",
            fecha_radicacion="2026-09-15",
        ),
    )
    assert r.status_code == 200, r.text[:300]
    g = db_session.query(GlosaRecord).order_by(GlosaRecord.id.desc()).first()
    db_session.refresh(g)
    filas = generar_filas_dgh(db_session, [g])
    assert len(filas) == 1
    return _plano(g.dictamen), _plano(filas[0]["OBSERVACION"]), g


@pytest.mark.parametrize(
    "cuenta",
    [
        pytest.param(MULTIPLICACION, id="multiplicacion"),
        pytest.param(A_RAZON, id="a-razon-de"),
        pytest.param(CON_COMA, id="parentesis-con-coma"),
    ],
)
def test_el_smdlv_del_motor_se_queda_en_el_papel_y_en_el_dgh(
    client,  # noqa: F811
    db_session,  # noqa: F811
    monkeypatch,
    cuenta,
):
    prompts: list[str] = []
    papel, observacion, g = _holter(client, db_session, monkeypatch, cuenta, prompts)
    assert INICIO.strip().upper() in papel, "no escribió la IA"
    # 09-12-2026 (P-104): el prompt ya no le enseña la multiplicación; le dice que
    # cite la resolución sin ella. Si la IA igual escribe el SMDLV del motor (el del
    # decreto, P-100), la red no lo cambia.
    assert any("NO escribas la multiplicación del factor por el SMDLV" in p for p in prompts)
    assert not any("58.375" in p for p in prompts)
    for texto, donde in ((papel, "papel"), (observacion, "OBSERVACION")):
        assert cuenta.upper() in texto, f"{donde}: {texto[:1500]}"
        assert NEUTRA not in texto, f"{donde}: {texto[:1500]}"
    # La plata de la glosa no cambia.
    assert (g.estado, float(g.valor_objetado), float(g.valor_aceptado or 0)) == (
        "RESPONDIDA",
        60_000.0,
        0.0,
    )


def test_un_smdlv_inventado_se_sigue_cambiando(client, db_session, monkeypatch):  # noqa: F811
    """Control: $61.234 no es el SMDLV de uvb.py, ni está en la glosa, ni sale
    de una cuenta con sus cifras."""
    papel, observacion, _ = _holter(client, db_session, monkeypatch, INVENTADO)
    for texto in (papel, observacion):
        assert "61.234" not in texto, texto[:1500]
        assert "8,56 SMDLV × " + NEUTRA in texto, texto[:1500]
        assert "= $500.000" in texto


def test_la_lista_tiene_las_unidades_de_uvb_py_y_las_que_ya_tenia():
    """El dato: cada UVB y cada SMDLV de uvb.py, por vigencia, están en la lista
    de cifras que la red nunca cambia, y las escritas a mano no se quitaron."""
    for valor in (*uvb.UVB_POR_VIGENCIA.values(), *uvb.SMDLV_POR_VIGENCIA.values()):
        assert str(valor) in _DIGITOS_CONSTANTES_LEGITIMOS, valor
    # P-100: el SMDLV 2026 es el del decreto (58.364; con centavos, 58.363,50), y los
    # salarios de 2025 y 2026 salen de uvb.SMLMV_POR_VIGENCIA.
    assert {"58364", "5836350", "1750905", "1423500", "47450"} <= _DIGITOS_CONSTANTES_LEGITIMOS
    a_mano = {"12110", "11552", "11078", "10500", "1300000", "1160000"}
    assert a_mano | {"43333", "200000", "249095"} <= _DIGITOS_CONSTANTES_LEGITIMOS


@pytest.mark.parametrize(
    "escrito",
    [MULTIPLICACION, A_RAZON, CON_COMA],
    ids=["multiplicacion", "a-razon-de", "parentesis-con-coma"],
)
def test_la_red_respeta_el_smdlv_de_uvb_py_sin_el_resto_del_motor(escrito):
    """La red sola, con la glosa del Holter y nada más."""
    assert _neutralizar_valores_inventados(escrito, "", HOLTER) == escrito


def test_la_red_sola_sigue_cambiando_el_smdlv_inventado():
    resultado = _neutralizar_valores_inventados(INVENTADO, "", HOLTER)
    assert "61.234" not in resultado
    assert "$500.000" in resultado
