"""La cifra que sale de una cuenta bien hecha no se cambia por la frase neutra
(octava revisión en contra, 20-10-2026).

Con 2 días de la incubadora 120B01 a $500.000 (el precio real del papel c22 de
la HUS0000549506), el escrito decía «TOTALIZANDO EL VALOR OBJETADO CONSIGNADO
EN EL EXPEDIENTE» y «RECONOCIMIENTO ÍNTEGRO DEL VALOR FACTURADO (EL VALOR
OBJETADO CONSIGNADO EN EL EXPEDIENTE)»: el papel afirmaba que lo facturado era
lo objetado ($440.200), cuando era $1.000.000. La red de la Ronda 13 ya da por
buena una cifra que sale de una cuenta con las de la glosa (la regla del 07-10,
`_cifras_de_las_cuentas`), pero la de la Ronda 11 corre antes y cambiaba los
$100.000 y $1.000.000 redondos. Ahora recibe también esas cuentas.
"""

from __future__ import annotations

import re
from html import unescape

import pytest

from app.models.db import GlosaRecord
from app.services.glosa_service import GlosaService
from tests.test_api.test_revision_b_plata import (  # noqa: F401 — fixtures
    client,
    db_session,
    llamadas_ia,
)

NEUTRA = "EL VALOR OBJETADO CONSIGNADO EN EL EXPEDIENTE"

# El texto real del caso N06 (tools/bateria_ia_casos_2.json), cambiando solo
# los días y la plata.
N06 = (
    "TA5801 - Los cargos por procedimientos quirúrgicos o intervencionistas que vienen "
    "relacionados o justificados en los soportes de cobro presentan diferencias con los valores "
    "pactados o establecidos por la norma - CUPS 120B01 - SALA ESPECIAL (INCUBADORA III NIVEL) - "
    "Valor objetado: $ {dif_pts} - TA5801 Los cargos por procedimientos quirúrgicos o "
    "intervencionistas que vienen relacionados o justificados en los soportes de cobro presentan "
    "diferencias con los valores pactados o establecidos por la norma SE REALIZA OBJECIÓN POR "
    "MAYOR VALOR COBRADO DE ACUERDO A TARIFA CONTRATADA CON EPS FAMISANAR PARA EL SERVICIO "
    "INTERNACION EN UNIDAD DE CUIDADO BASICO NEONATAL (CUNA O INCUBADORA) CÓDIGO 120B01 SE "
    "RECONOCE LO AUTORIZADO; SE OBJETA DIFERENCIA DE $ {dif} DE {n} UNIDAD(ES), VALOR UNITARIO "
    "CONTRATADO PARA LA FECHA DE PRESTACIÓN DEL SERVICIO CON EPS FAMISANAR 279,900 EQUIVALENTE A "
    "TARIFA SOAT_UVB-2026 + -5%VALOR UNITARIO FACTURADO POR IPS $ {unit_c}${dif}"
)

ARGUMENTO = (
    "ESE HUS NO ACEPTA LA GLOSA TA5801 POR CONCEPTO DE TARIFA. EN PRIMER LUGAR, EL VALOR "
    "FACTURADO CORRESPONDE A {n_txt} UNIDADES DE SALA ESPECIAL (CÓDIGO 120B01) POR $ {unit} CADA "
    "UNA, TOTALIZANDO $ {tot} COMO SE REFLEJA EN LA FACTURA ELECTRÓNICA DE VENTA. LA DIFERENCIA "
    "POR UNIDAD ES DE $ {du} ($ {unit} MENOS $ 279.900). EN SEGUNDO LUGAR, EL DESCUENTO "
    "UNILATERAL NO PUEDE SER IMPUESTO EN VÍA DE GLOSA. POR LO EXPUESTO, SE SOLICITA EL "
    "LEVANTAMIENTO DE LA GLOSA TA5801 Y EL RECONOCIMIENTO ÍNTEGRO DEL VALOR FACTURADO ($ {tot})."
)


def _plano(html):
    t = unescape(re.sub(r"<[^>]+>", " ", html or ""))
    return re.sub(r"\s+", " ", t).strip().upper()


def _analizar(client, db_session, monkeypatch, argumento, texto):  # noqa: F811
    async def _ia(self, system, user, eps="", codigo="", **kw):
        return (f"<argumento>{argumento}</argumento>", "prueba/fija")

    monkeypatch.setattr(GlosaService, "_llamar_ia", _ia)
    r = client.post(
        "/analizar",
        data=dict(
            eps="FAMISANAR EPS",
            etapa="RESPUESTA",
            valor_aceptado="0",
            tabla_excel=texto,
            numero_factura="HUS0000549506",
            fecha_radicacion="2026-09-15",
            modo_respuesta="defender",
        ),
    )
    assert r.status_code == 200, r.text[:300]
    g = db_session.query(GlosaRecord).order_by(GlosaRecord.id.desc()).first()
    db_session.refresh(g)
    return _plano(g.dictamen)


@pytest.mark.parametrize(
    "n,n_txt,unit,unit_c,tot,du,dif,dif_pts",
    [
        # El caso real: 3 × $500.000 = $1.500.000 (ya salía bien: sirve de control).
        pytest.param(
            3, "TRES", "500.000", "500,000", "1.500.000", "220.100", 660300, "660.300", id="real"
        ),
        # 2 × $500.000 = $1.000.000 redondo.
        pytest.param(
            2, "DOS", "500.000", "500,000", "1.000.000", "220.100", 440200, "440.200", id="1000000"
        ),
    ],
)
def test_el_total_de_la_cuenta_se_queda(
    client,  # noqa: F811
    db_session,  # noqa: F811
    monkeypatch,
    n,
    n_txt,
    unit,
    unit_c,
    tot,
    du,
    dif,
    dif_pts,
):
    papel = _analizar(
        client,
        db_session,
        monkeypatch,
        ARGUMENTO.format(n_txt=n_txt, unit=unit, tot=tot, du=du),
        N06.format(dif=dif, dif_pts=dif_pts, n=n, unit_c=unit_c),
    )
    assert f"TOTALIZANDO $ {tot}" in papel
    assert f"FACTURADO ($ {tot})" in papel
    assert NEUTRA not in papel


def test_la_diferencia_por_unidad_de_100000_se_queda(client, db_session, monkeypatch):  # noqa: F811
    """$379.900 facturados contra $279.900 pactados: $100.000 por unidad."""
    papel = _analizar(
        client,
        db_session,
        monkeypatch,
        ARGUMENTO.format(n_txt="DOS", unit="379.900", tot="759.800", du="100.000"),
        N06.format(dif=200000, dif_pts="200.000", n=2, unit_c="379,900"),
    )
    assert "LA DIFERENCIA POR UNIDAD ES DE $ 100.000" in papel
    assert NEUTRA not in papel


def test_un_millon_que_no_sale_de_ninguna_cuenta_se_sigue_cambiando(
    client,  # noqa: F811
    db_session,  # noqa: F811
    monkeypatch,
):
    """Control: con 3 × $500.000, un «$ 1.000.000» no sale de ninguna cuenta con
    las cifras de la glosa: lo inventó la IA y se sigue cambiando."""
    argumento = ARGUMENTO.format(
        n_txt="TRES", unit="500.000", tot="1.500.000", du="220.100"
    ).replace("EN SEGUNDO LUGAR,", "EL CONTRATO FIJA UN TOPE DE $ 1.000.000. EN SEGUNDO LUGAR,")
    papel = _analizar(
        client,
        db_session,
        monkeypatch,
        argumento,
        N06.format(dif=660300, dif_pts="660.300", n=3, unit_c="500,000"),
    )
    assert "$ 1.000.000" not in papel
    assert "TOTALIZANDO $ 1.500.000" in papel
