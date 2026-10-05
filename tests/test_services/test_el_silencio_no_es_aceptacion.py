"""El silencio de la entidad no es aceptación (aprobado por Yesid el 05-10-2026).

Dos textos fijos que se radican sin pasar por la IA —el de «COINCIDE
EXACTAMENTE CON LA TARIFA PACTADA» (`generar_texto_tarifa_match`) y el del
dictamen directo (`dictamen_directo.generar_dictamen_directo`)— cerraban con
«DE NO HACERLO, OPERARÁ EL SILENCIO A FAVOR DEL PRESTADOR». El propio prompt
del motor lo prohíbe (regla 8.undecies): en el sistema de salud, si la entidad
no responde, el trámite sigue a conciliación o a la Superintendencia; no hay
aceptación automática.

Yesid aprobó el texto exacto: «DE NO HACERLO, SE ACUDIRÁ A LA CONCILIACIÓN Y,
DE SER NECESARIO, A LA SUPERINTENDENCIA NACIONAL DE SALUD».
"""

from __future__ import annotations

import re

APROBADO = (
    "DE NO HACERLO, SE ACUDIRÁ A LA CONCILIACIÓN Y, DE SER NECESARIO, A LA "
    "SUPERINTENDENCIA NACIONAL DE SALUD"
)


def test_el_texto_de_coincide_exactamente():
    from app.services.glosa_service import generar_texto_tarifa_match

    texto = generar_texto_tarifa_match(
        "TA0201",
        6300.0,
        {
            "tarifa_verificada": True,
            "valor_pactado_calc": 17000.0,
            "valor_facturado": 17000.0,
            "tarifa": {
                "eps": "COOSALUD",
                "codigo_cups": "903895",
                "descripcion": "CREATININA EN SUERO",
                "contrato_numero": "68001C00060340-24",
                "modalidad": "VALOR FIJO",
                "fuente_archivo": "coosalud_anexo1.xlsx",
            },
        },
    )
    assert "SILENCIO" not in texto
    assert APROBADO in texto


def test_el_dictamen_directo():
    from app.services.auditor_glosa import auditar
    from app.services.dictamen_directo import generar_dictamen_directo

    auditoria = auditar(
        "TA0801 - CUPS 902210 - Valor objetado: $3.151 - SE GLOSA MVC SIN CONTRATO ENTRE LAS "
        "PARTES SE RECONOCE A SOAT VIGENTE.",
        tiene_contrato=True,
        valor_pactado=33487,
        cups="902210",
        contexto_pdf="X" * 1000,
    )
    xml = generar_dictamen_directo(
        auditoria,
        codigo="TA0801",
        eps="DISPENSARIO MEDICO BUCARAMANGA",
        cups="902210",
        servicio="HEMOGRAMA IV AUTOMATIZADO",
        valor_objetado=3151,
        valor_facturado=33487,
        valor_pactado=33487,
        numero_contrato="440-DIGSA/DMBUG-2025",
    )
    assert xml is not None, "con la frase nueva el texto sigue dentro del largo permitido"
    argumento = re.search(r"<argumento>(.*?)</argumento>", xml, re.DOTALL).group(1)
    assert "SILENCIO" not in argumento
    assert APROBADO in argumento.replace("\n", " ")
