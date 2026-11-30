"""Las cifras que pone el motor no se cambian por la frase neutra (novena revisión, 20-10-2026).

Las dos redes que cambian la plata que la IA se inventa —la de la Ronda 11
(`_neutralizar_alucinaciones_prompt`, los $100.000 y $1.000.000 del prompt
viejo) y la de la Ronda 13 (`_neutralizar_valores_inventados`)— reciben una
lista con las cifras que no inventó nadie: las de la glosa, lo facturado, lo
pactado, lo aceptado, las cláusulas y el párrafo de tarifa del motor
(`_parr_tar`). No recibían los otros tres textos que arma el motor:

1. El bloque «LA CUENTA YA ESTÁ HECHA — ÚSALA» (`ctx_oficial`), con la
   liquidación SOAT de la cirugía, que se le da a la IA con la orden de
   escribirla. En la cesárea 740001 de FAMISANAR el papel decía «180,12 UVB ×
   $12.110 = EL VALOR OBJETADO CONSIGNADO EN EL EXPEDIENTE»: que el total SOAT
   ($2.181.300) era lo objetado ($300.000).
2. El párrafo de la Resolución 100 con el precio del Anexo No. 9
   (`_parr_maos`): «CUYO PRECIO DE VENTA UNITARIO ES DEL VALOR OBJETADO…», y el
   paréntesis del 25 % se borraba.
3. El párrafo de la partición por dosis (`_particion_por_dosis`): «OBJETA 15
   DOSIS POR EL VALOR OBJETADO…» y «ACEPTA … 3 DOSIS … EQUIVALENTES AL VALOR
   OBJETADO…», cuando son $1.650.000 y $330.000.

El arreglo es un dato, no una red nueva: esos textos entran en las dos listas,
solo cuando existen (con `locals().get`, como `_parr_tar`).

4. Con la plata escrita con centavos («2.800,00»), las cuentas que dan por
   buena una cifra (`_cifras_de_las_cuentas`) se armaban con los centavos
   pegados (280000): un $100.000 inventado pasaba (280000 − 180000) y un total
   bien hecho con «500.000,00» se cambiaba. Ahora las cuentas se arman con las
   cifras sin centavos. Sin centavos, todo queda igual.

Corre el motor de verdad, con la IA reemplazada por un texto fijo (el arnés de
test_revision_b_plata.py).
"""

from __future__ import annotations

import re
from html import unescape

import pytest

from app.models.db import GlosaRecord
from app.services.glosa_service import (
    _DIGITOS_CONSTANTES_LEGITIMOS,
    GlosaService,
    _cifras_de_las_cuentas,
    _conjunto_digitos_legitimos,
    _montos_sin_centavos,
    _neutralizar_valores_inventados,
)
from tests.test_api.test_revision_b_plata import (  # noqa: F401 — fixtures
    client,
    db_session,
    llamadas_ia,
)
from tests.test_api.test_revision_h_cifra import ARGUMENTO, N06
from tests.test_api.test_revision_h_cifra import _analizar as _analizar_famisanar

NEUTRA = "EL VALOR OBJETADO CONSIGNADO EN EL EXPEDIENTE"


def _plano(html: str | None) -> str:
    t = unescape(re.sub(r"<[^>]+>", " ", html or ""))
    return re.sub(r"\s+", " ", t).strip().upper()


def _papel(client, db_session, monkeypatch, argumento: str, **datos) -> str:  # noqa: F811
    async def _ia(self, system, user, eps="", codigo="", **kw):
        return (f"<argumento>{argumento}</argumento>", "prueba/fija")

    monkeypatch.setattr(GlosaService, "_llamar_ia", _ia)
    base = dict(etapa="RESPUESTA", valor_aceptado="0", modo_respuesta="defender")
    base.update(datos)
    r = client.post("/analizar", data=base)
    assert r.status_code == 200, r.text[:300]
    g = db_session.query(GlosaRecord).order_by(GlosaRecord.id.desc()).first()
    db_session.refresh(g)
    return _plano(g.dictamen)


# ── 1. La liquidación SOAT de la cirugía (bloque «LA CUENTA YA ESTÁ HECHA») ──
CESAREA = (
    "TA5801 - Los cargos por procedimientos quirúrgicos presentan diferencias con los valores "
    "pactados - CUPS 740001 - CESAREA SEGMENTARIA TRANSPERITONEAL - Valor objetado: $ 300.000 - "
    "SE REALIZA OBJECIÓN POR MAYOR VALOR COBRADO DE ACUERDO A TARIFA CONTRATADA. "
    "VALOR FACTURADO POR IPS $ 2.072.235"
)
# Lo que el bloque le pide a la IA: el grupo, cada componente, las UVB y el total.
LA_CUENTA_DEL_BLOQUE = (
    "ESE HUS NO ACEPTA LA GLOSA TA5801. LA CESÁREA SEGMENTARIA TRANSPERITONEAL (CUPS 740001) "
    "SE LIQUIDA POR EL GRUPO QUIRÚRGICO 8 DEL MANUAL TARIFARIO SOAT: DERECHOS DE SALA "
    "$845.300, HONORARIOS DEL CIRUJANO $476.800, AYUDANTÍA $124.900, ANESTESIÓLOGO $281.600 "
    "Y MATERIALES $452.800, PARA UN TOTAL DE 180,12 UVB × $12.110 = $2.181.300. LO FACTURADO "
    "($2.072.235) NO SUPERA ESE TOTAL. POR LO ANTERIOR SE SOLICITA EL LEVANTAMIENTO TOTAL DE "
    "LA GLOSA."
)
COMPONENTES = ("$845.300", "$476.800", "$124.900", "$281.600", "$452.800")


def _cesarea(client, db_session, monkeypatch, argumento):  # noqa: F811
    return _papel(
        client,
        db_session,
        monkeypatch,
        argumento,
        eps="FAMISANAR EPS",
        tabla_excel=CESAREA,
        numero_factura="HUS0000549506",
        fecha_radicacion="2026-09-15",
    )


def test_la_liquidacion_soat_de_la_cesarea_se_queda(client, db_session, monkeypatch):  # noqa: F811
    papel = _cesarea(client, db_session, monkeypatch, LA_CUENTA_DEL_BLOQUE)
    assert "180,12 UVB × $12.110 = $2.181.300" in papel
    for cifra in COMPONENTES:
        assert cifra in papel, cifra
    assert NEUTRA not in papel


def test_en_la_cesarea_una_cifra_que_no_esta_en_el_bloque_se_sigue_cambiando(
    client,  # noqa: F811
    db_session,  # noqa: F811
    monkeypatch,
):
    """Control: el bloque no salva cualquier cifra. $3.456.700 no está en la
    glosa ni en la liquidación ni sale de una cuenta con ellas."""
    papel = _cesarea(
        client,
        db_session,
        monkeypatch,
        LA_CUENTA_DEL_BLOQUE.replace(
            "LO FACTURADO", "EL CONTRATO FIJA UN TOPE DE $3.456.700. LO FACTURADO"
        ),
    )
    assert "$3.456.700" not in papel
    assert "$2.181.300" in papel


# ── 2. El precio del Anexo No. 9 (párrafo de la Resolución 100) ──────────
MAOS = (
    "IN0201 - DIFERENCIA EN VALOR DE INSUMOS - FMO01718 PUNTA DE RADIOFRECUENCIA - "
    "Valor objetado: $ 1.334.800"
)
SIN_CIFRAS = (
    "ESE HUS NO ACEPTA LA GLOSA. EL MATERIAL FACTURADO TIENE TARIFA INSTITUCIONAL FIJADA POR "
    "ACTO ADMINISTRATIVO DEL HOSPITAL, Y LA ENTIDAD NO SEÑALA CUÁL SERÍA EL PRECIO QUE "
    "CONSIDERA CORRECTO. POR LO ANTERIOR SE SOLICITA EL LEVANTAMIENTO TOTAL DE LA GLOSA."
)


def _maos(client, db_session, monkeypatch, argumento):  # noqa: F811
    return _papel(
        client,
        db_session,
        monkeypatch,
        argumento,
        eps="SANITAS EPS",
        tabla_excel=MAOS,
        numero_factura="HUS0000548636",
        fecha_radicacion="2026-09-15",
    )


def test_el_precio_del_anexo_9_se_queda(client, db_session, monkeypatch):  # noqa: F811
    papel = _maos(client, db_session, monkeypatch, SIN_CIFRAS)
    assert "EL MATERIAL DE OSTEOSÍNTESIS OBJETADO" in papel, "no se pegó el párrafo del anexo"
    assert "CUYO PRECIO DE VENTA UNITARIO ES DE $5.339.200" in papel
    # El paréntesis del 25 %: antes se borraba entero.
    assert "PARA ESTE CÓDIGO ($5.339.200)" in papel
    assert NEUTRA not in papel


def test_con_el_anexo_9_una_cifra_inventada_se_sigue_cambiando(
    client,  # noqa: F811
    db_session,  # noqa: F811
    monkeypatch,
):
    papel = _maos(
        client,
        db_session,
        monkeypatch,
        SIN_CIFRAS.replace(
            "POR LO ANTERIOR", "EL PRECIO DE MERCADO ES DE $7.777.700. POR LO ANTERIOR"
        ),
    )
    assert "$7.777.700" not in papel
    assert "$5.339.200" in papel


# ── 3. La partición por dosis (PRUEBA 4 del 01-09) ───────────────────────
DOSIS = (
    "SO0102 | HUS0000602741 | ALIANZA MEDELLIN ANTIOQUIA EPS SAS\n"
    "FALTA SOPORTE DE LA ATENCION. NO SE EVIDENCIA REGISTRO DE ADMINISTRACION\n"
    "DEL MEDICAMENTO MEROPENEM 1G FACTURADO POR 18 DOSIS. LA HISTORIA CLINICA\n"
    "APORTADA NO REGISTRA LA APLICACION. SE GLOSA EL TOTAL DEL MEDICAMENTO.\n"
    "VALOR FACTURADO: $3.870.000  VALOR GLOSADO: $1.980.000"
)
KARDEX = (
    "ESE HUS NO ACEPTA LA GLOSA SO0102. EL KARDEX DE ENFERMERÍA DETALLA QUINCE (15) DOSIS DE "
    "MEROPENEM 1 G ADMINISTRADAS Y REGISTRADAS, LO QUE DESVIRTÚA LA PREMISA DE LA ENTIDAD "
    "SOBRE LA AUSENCIA DE REGISTRO. POR LO ANTERIOR SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)


def _dosis(client, db_session, monkeypatch, argumento):  # noqa: F811
    return _papel(
        client,
        db_session,
        monkeypatch,
        argumento,
        eps="ALIANZA MEDELLIN ANTIOQUIA EPS SAS",
        tabla_excel=DOSIS,
        numero_factura="HUS0000602741",
    )


def test_las_cifras_de_la_particion_por_dosis_se_quedan(client, db_session, monkeypatch):  # noqa: F811
    """Desde el 26-11-2026 (MG-25, P-251) el párrafo ya no lleva plata: dice cuántas
    dosis prueban los soportes y que el hospital verificará las restantes. Esas
    cifras son del motor y se quedan; la plata va en el aviso para el auditor."""
    papel = _dosis(client, db_session, monkeypatch, KARDEX)
    assert "DE ACUERDO CON LOS SOPORTES APORTADOS" in papel, "no se pegó el párrafo de dosis"
    assert "SE DEMUESTRAN 15 DOSIS" in papel and "FRENTE A 18 DOSIS FACTURADAS" in papel
    assert "LAS 3 DOSIS RESTANTES" in papel
    # `_papel` es el dictamen entero: la plata sale en el aviso, no en el párrafo.
    assert "EQUIVALENTES A $330.000" not in papel
    assert "OBJETA 15 DOSIS POR $1.650.000" not in papel
    assert NEUTRA not in papel


def test_con_la_particion_una_cifra_inventada_se_sigue_cambiando(
    client,  # noqa: F811
    db_session,  # noqa: F811
    monkeypatch,
):
    papel = _dosis(
        client,
        db_session,
        monkeypatch,
        KARDEX.replace("POR LO ANTERIOR", "CADA DOSIS VALE $987.600. POR LO ANTERIOR"),
    )
    assert "$987.600" not in papel
    assert "SE DEMUESTRAN 15 DOSIS" in papel


# ── 4. La plata con centavos («2.800,00») ────────────────────────────────
@pytest.mark.parametrize(
    "texto",
    [
        "VALOR FACTURADO: $ 2.800 - Valor objetado: $ 1.800",
        "SE OBJETA DIFERENCIA DE $ 660300 DE 3 UNIDAD(ES) VALOR UNITARIO FACTURADO $ 500,000",
        "TA0201 → 19944526-1 → ACETAMINOFEN → 15.300 → 14.300 → HUS0000549506",
    ],
)
def test_sin_centavos_las_cuentas_salen_iguales_que_antes(texto):
    """Los montos con que se arman las cuentas, sin centavos de por medio, son
    los mismos que daba `_conjunto_digitos_legitimos` (menos las constantes del
    prompt, que las cuentas nunca usaron)."""
    antes = _conjunto_digitos_legitimos("", texto, ()) - _DIGITOS_CONSTANTES_LEGITIMOS
    assert _montos_sin_centavos("", texto) == antes
    assert _cifras_de_las_cuentas(_montos_sin_centavos("", texto), "", texto) == (
        _cifras_de_las_cuentas(_conjunto_digitos_legitimos("", texto, ()), "", texto)
    )


def test_con_centavos_los_montos_van_sin_los_centavos():
    texto = "VALOR FACTURADO: $ 2.800,00 - Valor objetado: $ 1.800,00"
    assert _conjunto_digitos_legitimos("", texto, ()) >= {"280000", "180000"}  # lo de antes
    assert _montos_sin_centavos("", texto) == {"2800", "1800"}
    assert "100000" not in _cifras_de_las_cuentas(_montos_sin_centavos("", texto), "", texto)


TRAMADOL = (
    "CO0701 - MEDICAMENTO NO INCLUIDO - CUPS 19822142 - TRAMADOL 50 MG/ML - "
    "VALOR FACTURADO: $ 2.800{c} - Valor objetado: $ 1.800{c}"
)
CIEN_MIL_INVENTADOS = (
    "ESE HUS NO ACEPTA LA GLOSA CO0701. EL MEDICAMENTO TRAMADOL FUE FACTURADO POR $100.000 "
    "CONFORME A LA ORDEN MEDICA Y SE ENCUENTRA INCLUIDO EN EL PLAN DE BENEFICIOS. SE SOLICITA "
    "EL LEVANTAMIENTO TOTAL DE LA GLOSA."
)


@pytest.mark.parametrize("centavos", [",00", ""], ids=["con-centavos", "sin-centavos"])
def test_un_cien_mil_inventado_con_la_plata_en_centavos_se_cambia(
    client,  # noqa: F811
    db_session,  # noqa: F811
    monkeypatch,
    centavos,
):
    """Lo facturado fue $2.800 y lo objetado $1.800: el $100.000 lo inventó la
    IA. Con los centavos pegados, 280000 − 180000 daba 100000 y pasaba."""
    papel = _papel(
        client,
        db_session,
        monkeypatch,
        CIEN_MIL_INVENTADOS,
        eps="FAMISANAR EPS",
        tabla_excel=TRAMADOL.format(c=centavos),
        numero_factura="HUS0000549506",
        fecha_radicacion="2026-09-15",
    )
    assert "$100.000" not in papel
    assert "FACTURADO POR " + NEUTRA in papel


@pytest.mark.parametrize(
    "n,n_txt,tot,dif,dif_pts",
    [
        pytest.param(2, "DOS", "1.000.000", "440.200,00", "440.200,00", id="2-con-centavos"),
        pytest.param(2, "DOS", "1.000.000", "440200", "440.200", id="2-diferencia-sin-centavos"),
        pytest.param(3, "TRES", "1.500.000", "660.300,00", "660.300,00", id="3-con-centavos"),
    ],
)
def test_el_total_bien_hecho_con_la_plata_en_centavos_se_queda(
    client,  # noqa: F811
    db_session,  # noqa: F811
    monkeypatch,
    n,
    n_txt,
    tot,
    dif,
    dif_pts,
):
    """El caso de la octava revisión (test_revision_h_cifra), con el precio
    unitario escrito «500.000,00»."""
    papel = _analizar_famisanar(
        client,
        db_session,
        monkeypatch,
        ARGUMENTO.format(n_txt=n_txt, unit="500.000", tot=tot, du="220.100"),
        N06.format(dif=dif, dif_pts=dif_pts, n=n, unit_c="500.000,00"),
    )
    assert f"TOTALIZANDO $ {tot}" in papel
    assert f"FACTURADO ($ {tot})" in papel
    assert NEUTRA not in papel


def test_con_centavos_un_millon_que_no_sale_de_ninguna_cuenta_se_sigue_cambiando(
    client,  # noqa: F811
    db_session,  # noqa: F811
    monkeypatch,
):
    """Control: con 3 × «500.000,00», un «$ 1.000.000» no sale de ninguna cuenta."""
    argumento = ARGUMENTO.format(
        n_txt="TRES", unit="500.000", tot="1.500.000", du="220.100"
    ).replace("EN SEGUNDO LUGAR,", "EL CONTRATO FIJA UN TOPE DE $ 1.000.000. EN SEGUNDO LUGAR,")
    papel = _analizar_famisanar(
        client,
        db_session,
        monkeypatch,
        argumento,
        N06.format(dif="660.300,00", dif_pts="660.300,00", n=3, unit_c="500.000,00"),
    )
    assert "$ 1.000.000" not in papel
    assert "TOTALIZANDO $ 1.500.000" in papel


# ── 5. La IA copia los centavos («$ 1.000,00», décima revisión) ──────────
# 20-10-2026 (décima revisión en contra). Las cuentas ya se arman sin centavos
# (punto 4), pero la cifra del escrito se seguía comparando con los centavos
# pegados: «$ 1.500.000,00» quedaba 150000000 y no coincidía con el 1500000 de
# la cuenta. La cuenta bien hecha que la IA escribe con «,00», como viene en la
# glosa, salía con la frase neutra. Antes del punto 4 pasaba de casualidad,
# porque las cuentas también tenían los centavos pegados; la cifra sin centavos,
# en cambio, se cambiaba. El papel c22 volvía a decir que lo facturado era lo
# objetado, y salía LISTO.
N06_3_CON_CENTAVOS = N06.format(dif="660.300,00", dif_pts="660.300,00", n=3, unit_c="500.000,00")
N06_3_SIN_CENTAVOS = N06.format(dif=660300, dif_pts="660.300", n=3, unit_c="500,000")


@pytest.mark.parametrize("centavos", [",00", ""], ids=["glosa-con-centavos", "glosa-sin-centavos"])
@pytest.mark.parametrize(
    "escrito",
    [
        pytest.param("UNA DIFERENCIA DE $ 1.000,00 SIN RAZON.", id="escrito-con-centavos"),
        pytest.param("UNA DIFERENCIA DE $ 1.000,00.", id="escrito-con-centavos-y-punto"),
        pytest.param("UNA DIFERENCIA DE $ 1.000 SIN RAZON.", id="escrito-sin-centavos"),
    ],
)
def test_la_diferencia_bien_hecha_se_queda_escrita_como_sea(escrito, centavos):
    """$2.800 − $1.800 = $1.000, se escriba con «,00» o sin él, y aunque cierre
    la oración (la cifra que se lee del escrito trae ese punto pegado)."""
    assert _neutralizar_valores_inventados(escrito, "", TRAMADOL.format(c=centavos)) == escrito


@pytest.mark.parametrize(
    "glosa", [N06_3_CON_CENTAVOS, N06_3_SIN_CENTAVOS], ids=["con-centavos", "sin-centavos"]
)
@pytest.mark.parametrize(
    "escrito",
    [
        "TOTALIZANDO $ 1.500.000,00 Y $ 220.100,00 POR UNIDAD.",
        "TOTALIZANDO $ 1.500.000 Y $ 220.100 POR UNIDAD.",
    ],
    ids=["escrito-con-centavos", "escrito-sin-centavos"],
)
def test_el_total_y_la_diferencia_por_unidad_se_quedan_escritos_como_sea(escrito, glosa):
    """3 × $500.000 = $1.500.000 y $660.300 ÷ 3 = $220.100 (el papel c22)."""
    assert _neutralizar_valores_inventados(escrito, "", glosa) == escrito


@pytest.mark.parametrize("centavos", [",00", ""], ids=["glosa-con-centavos", "glosa-sin-centavos"])
@pytest.mark.parametrize(
    "escrito",
    [
        "FUE FACTURADO POR $ 100.000 SIN RAZON.",
        "FUE FACTURADO POR $ 100.000,00 SIN RAZON.",
        "FUE FACTURADO POR $ 100.000,00.",
    ],
    ids=["sin-centavos", "con-centavos", "con-centavos-y-punto"],
)
def test_control_un_cien_mil_inventado_se_sigue_cambiando_escrito_como_sea(escrito, centavos):
    """Control: 100000 no sale de ninguna cuenta con $2.800 y $1.800."""
    resultado = _neutralizar_valores_inventados(escrito, "", TRAMADOL.format(c=centavos))
    assert "100.000" not in resultado
    assert "FACTURADO POR " + NEUTRA in resultado


@pytest.mark.parametrize(
    "glosa", [N06_3_CON_CENTAVOS, N06_3_SIN_CENTAVOS], ids=["con-centavos", "sin-centavos"]
)
@pytest.mark.parametrize("cifra", ["$ 1.000.000", "$ 1.000.000,00"])
def test_control_con_3_unidades_un_millon_se_sigue_cambiando_escrito_como_sea(cifra, glosa):
    resultado = _neutralizar_valores_inventados(f"UN TOPE DE {cifra} SIN RAZON.", "", glosa)
    assert "1.000.000" not in resultado


# Por /analizar, con el motor de verdad: pasan las dos redes (Ronda 11 y Ronda 13).
DIFERENCIA_CON_CENTAVOS = (
    "ESE HUS NO ACEPTA LA GLOSA CO0701. EL MEDICAMENTO FUE FACTURADO POR $ 2.800,00 Y LA ENTIDAD "
    "OBJETA $ 1.800,00, DE MODO QUE RECONOCE UNA DIFERENCIA DE $ 1.000,00 SIN EXPLICAR LA RAZÓN. "
    "SE SOLICITA EL LEVANTAMIENTO TOTAL DE LA GLOSA."
)


@pytest.mark.parametrize("centavos", [",00", ""], ids=["glosa-con-centavos", "glosa-sin-centavos"])
def test_la_diferencia_con_centavos_que_escribe_la_ia_se_queda(
    client,  # noqa: F811
    db_session,  # noqa: F811
    monkeypatch,
    centavos,
):
    """El TRAMADOL: la IA copia la plata como viene en la glosa, con «,00»."""
    papel = _papel(
        client,
        db_session,
        monkeypatch,
        DIFERENCIA_CON_CENTAVOS,
        eps="FAMISANAR EPS",
        tabla_excel=TRAMADOL.format(c=centavos),
        numero_factura="HUS0000549506",
        fecha_radicacion="2026-09-15",
    )
    assert "UNA DIFERENCIA DE $ 1.000,00 SIN EXPLICAR" in papel
    assert NEUTRA not in papel


@pytest.mark.parametrize(
    "n,n_txt,tot,glosa",
    [
        pytest.param(3, "TRES", "1.500.000,00", N06_3_CON_CENTAVOS, id="c22-3-con-centavos"),
        pytest.param(
            2,
            "DOS",
            "1.000.000,00",
            N06.format(dif="440.200,00", dif_pts="440.200,00", n=2, unit_c="500.000,00"),
            id="2-con-centavos",
        ),
        pytest.param(3, "TRES", "1.500.000,00", N06_3_SIN_CENTAVOS, id="3-glosa-sin-centavos"),
    ],
)
def test_el_total_con_centavos_que_escribe_la_ia_se_queda(
    client,  # noqa: F811
    db_session,  # noqa: F811
    monkeypatch,
    n,
    n_txt,
    tot,
    glosa,
):
    """El papel c22 de la incubadora, con la IA escribiendo «,00» en el total y
    en la diferencia por unidad. Salía «TOTALIZANDO EL VALOR OBJETADO
    CONSIGNADO EN EL EXPEDIENTE» y «…ES DEL VALOR OBJETADO…»."""
    papel = _analizar_famisanar(
        client,
        db_session,
        monkeypatch,
        ARGUMENTO.format(n_txt=n_txt, unit="500.000,00", tot=tot, du="220.100,00"),
        glosa,
    )
    assert f"TOTALIZANDO $ {tot} COMO" in papel
    assert "LA DIFERENCIA POR UNIDAD ES DE $ 220.100,00" in papel
    assert f"FACTURADO ($ {tot})" in papel
    assert NEUTRA not in papel


def test_control_por_analizar_un_cien_mil_con_centavos_inventado_se_cambia(
    client,  # noqa: F811
    db_session,  # noqa: F811
    monkeypatch,
):
    papel = _papel(
        client,
        db_session,
        monkeypatch,
        CIEN_MIL_INVENTADOS.replace("$100.000", "$100.000,00"),
        eps="FAMISANAR EPS",
        tabla_excel=TRAMADOL.format(c=",00"),
        numero_factura="HUS0000549506",
        fecha_radicacion="2026-09-15",
    )
    assert "100.000" not in papel
    assert "FACTURADO POR " + NEUTRA in papel


def test_control_por_analizar_un_millon_con_centavos_inventado_se_cambia(
    client,  # noqa: F811
    db_session,  # noqa: F811
    monkeypatch,
):
    """Con 3 × «500.000,00», un «$ 1.000.000,00» no sale de ninguna cuenta."""
    argumento = ARGUMENTO.format(
        n_txt="TRES", unit="500.000,00", tot="1.500.000,00", du="220.100,00"
    ).replace("EN SEGUNDO LUGAR,", "EL CONTRATO FIJA UN TOPE DE $ 1.000.000,00. EN SEGUNDO LUGAR,")
    papel = _analizar_famisanar(client, db_session, monkeypatch, argumento, N06_3_CON_CENTAVOS)
    assert "1.000.000" not in papel
    assert "TOTALIZANDO $ 1.500.000,00 COMO" in papel
