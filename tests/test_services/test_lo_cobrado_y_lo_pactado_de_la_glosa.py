"""Lo cobrado y lo pactado que escribe la propia entidad (MG-13 pieza 3a, 26-10-2026).

Caso real GL-6763 (ASMET SALUD): «se glosa mayor valor cobrado en radiografia de
cadera se cobra $50.000 y esta pactado en $80.000». Según la propia entidad, lo
cobrado está por DEBAJO de lo pactado: no hay mayor valor cobrado. El motor no lo
leía —el lector de valores devolvía todo en cero— y el dictamen discutió otra
cosa. Yesid escogió el 26-10 que el motor lo detecte («Pieza 3a ya»).

Es un DATO de entrada, no una red sobre el escrito: lee las dos cifras por su
etiqueta y solo afirma algo si hay una de cada una.
"""

from __future__ import annotations

import pytest

from app.utils.parsers_glosa import cobrado_y_pactado_de_la_glosa as leer


@pytest.mark.parametrize(
    "texto,cobrado,pactado,relacion,se_contradice",
    [
        (
            "se glosa mayor valor cobrado en radiografia de cadera se cobra $50.000 "
            "y esta pactado en $80.000",
            50000,
            80000,
            "MENOR",
            True,
        ),
        (
            "TA0901 873420 RADIOGRAFIA DE CADERA se glosa mayor valor cobrado se cobra "
            "$50.000 y esta pactado en $80.000",
            50000,
            80000,
            "MENOR",
            True,
        ),
        ("SE FACTURA $ 50.000 Y LA TARIFA CONTRATADA ES $ 80.000", 50000, 80000, "MENOR", False),
        ("VALOR COBRADO $50.000,00 TARIFA PACTADA $80.000,00", 50000, 80000, "MENOR", False),
        ("se cobra 50,000 y esta pactado en 80,000", 50000, 80000, "MENOR", False),
        (
            "se glosa mayor valor cobrado en radiografia de cadera se cobra $80.000 y esta "
            "pactado en $50.000",
            80000,
            50000,
            "MAYOR",
            False,
        ),
        (
            "TA0201 - El cargo por consulta presenta diferencias con los valores pactados - "
            "CUPS 890750 - Valor objetado: $24.900 - SE REALIZA OBJECIÓN POR MAYOR VALOR "
            "COBRADO DE ACUERDO A TARIFA CONTRATADA CON EPS FAMISANAR. SE OBJETA DIFERENCIA "
            "DE $ 24900, VALOR UNITARIO CONTRATADO PARA LA FECHA DE PRESTACIÓN DEL SERVICIO "
            "CON EPS FAMISANAR 90,000 EQUIVALENTE A TARIFA VALOR UNITARIO FACTURADO POR IPS "
            "$ 114,900",
            114900,
            90000,
            "MAYOR",
            False,
        ),
        (
            "TA0201 $185.000 CONSULTA DE PRIMERA VEZ 890201 - VALOR FACTURADO $185.000 "
            "SUPERIOR AL PACTADO $157.250 SEGUN CONTRATO SOAT -15%. SE OBJETA LA DIFERENCIA.",
            185000,
            157250,
            "MAYOR",
            False,
        ),
        ("se cobra $1.250.000,50 y esta pactado en $1.300.000", 1250000.5, 1300000, "MENOR", False),
        (
            "se glosa mayor valor: se cobró 50 mil y está pactado en 80 mil",
            50000,
            80000,
            "MENOR",
            True,
        ),
        (
            "TA0901 se glosa mayor valor cobrado, se cobra $50.000 y esta pactado en $80.000. "
            "valor objetado $30.000",
            50000,
            80000,
            "MENOR",
            True,
        ),
        (
            "VALOR FACTURADO $50.000 INFERIOR A LA TARIFA PACTADA $80.000",
            50000,
            80000,
            "MENOR",
            False,
        ),
        ("se cobro $50.000 cuando lo contratado es $80.000", 50000, 80000, "MENOR", False),
        (
            "mayor valor cobrado: se cobra $80.000 y esta pactado en $80.000",
            80000,
            80000,
            "IGUAL",
            True,
        ),
    ],
)
def test_lee_las_dos_cifras_por_su_etiqueta(texto, cobrado, pactado, relacion, se_contradice):
    r = leer(texto)
    assert r is not None
    assert (r["cobrado"], r["pactado"], r["relacion"]) == (cobrado, pactado, relacion)
    assert r["se_contradice"] is se_contradice
    assert r["diferencia"] == abs(cobrado - pactado)


@pytest.mark.parametrize(
    "texto",
    [
        "se glosa mayor valor cobrado en radiografia de cadera se cobra $50.000",
        "se glosa mayor valor cobrado, esta pactado en $80.000",
        "MAYOR VALOR COBRADO, ESTÁ PACTADO EN $80.000",
        "se cobra $50.000 y $60.000 y esta pactado en $80.000",
        "",
        None,
    ],
)
def test_sin_una_cifra_de_cada_clase_no_afirma_nada(texto):
    assert leer(texto) is None


def test_con_unidades_no_afirma_la_contradiccion():
    """Regla de Yesid del 05-10 (GL-4919): se compara una sola unidad. Si el texto
    trae unidades, lo cobrado puede ser el total y lo pactado el de una."""
    r = leer("mayor valor cobrado: 3 UNIDADES, se cobra $50.000 y esta pactado en $80.000")
    assert r["relacion"] == "MENOR" and r["hay_unidades"] and not r["se_contradice"]


def test_un_codigo_no_se_lee_como_plata():
    assert leer("se cobra FMQ6476 y esta pactado en $80.000") is None


GL_6763 = "se glosa mayor valor cobrado en radiografia de cadera se cobra $50.000 y esta pactado en $80.000"


def test_es_el_primer_punto_que_la_ia_debe_contestar():
    from app.services.analizador_motivo_eps import bloque_puntos_a_refutar, extraer_puntos_eps

    puntos = extraer_puntos_eps(GL_6763)
    assert puntos["cifras_de_la_entidad"]["relacion"] == "MENOR"
    b = bloque_puntos_a_refutar(puntos)
    assert "PUNTOS DE LA EPS A REFUTAR" in b
    uno = b.split("  1. ", 1)[1].split("\n  2. ", 1)[0]
    assert "$50.000" in uno and "$80.000" in uno
    assert "NO HAY MAYOR VALOR COBRADO" in uno.upper()


def test_con_la_glosa_coherente_no_hay_ese_punto():
    from app.services.analizador_motivo_eps import extraer_puntos_eps

    puntos = extraer_puntos_eps(
        "se glosa mayor valor cobrado se cobra $80.000 y esta pactado en $50.000"
    )
    assert puntos["cifras_de_la_entidad"] is None


def test_el_bloque_1_no_le_prohibe_a_la_ia_citar_lo_que_escribe_la_entidad():
    from app.services.glosa_ia_prompts import build_user_prompt

    p = build_user_prompt(GL_6763, "", "TA0201", "ASMET SALUD", valor_objetado="$ 50.000")
    renglon = next(l for l in p.splitlines() if l.startswith("• Valor facturado"))
    assert "no escribas un valor facturado" not in renglon
    assert "$50.000" in renglon and "$80.000" in renglon and "entidad" in renglon


def test_la_vista_previa_lo_muestra_y_no_multiplica_por_cien():
    import asyncio

    from app.api.routers.analizar import preview_glosa

    async def correr(texto):
        return await preview_glosa(
            request=None, payload={"texto": texto, "eps": "ASMET SALUD"}, current_user=None, db=None
        )

    r = asyncio.run(correr(GL_6763))
    assert r["cifras_de_la_entidad"]["cobrado"] == 50000
    assert r["cifras_de_la_entidad"]["se_contradice"] is True
    r = asyncio.run(correr("se glosa por la radiografia $50.000,00"))
    assert r["valor_objetado"] == 50000
