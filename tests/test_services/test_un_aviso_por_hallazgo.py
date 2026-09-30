"""El revisor de citas avisa una vez por hallazgo (caso 5 de la prueba del auditor, 30-09-2026).

El escrito de POSITIVA citó cinco veces la Resolución 2641 de 2024, derogada
desde el 01-01-2026, y el recuadro «Verificación de citas legales» mostró el
mismo aviso cinco veces, palabra por palabra: «6 problema(s) detectado(s)»
cuando eran dos. El gestor que ve cinco veces lo mismo deja de leer el
recuadro (ya se había visto el 25-08: 21 avisos iguales por la Res. 2275).

Ahora sale un aviso por hallazgo, con cuántas veces aparece en el escrito —la
regla que ya seguían las citas de artículo y las citas vacías—. Las cifras no
cambian: las citas buenas y el descuento del puntaje siguen contando cada
aparición.

El texto es el argumento real del CO0801 del caso 5 (sin paciente).
"""

from __future__ import annotations

from app.services.citation_verifier import verificar_citas

ESCRITO_CASO5 = (
    "ESE HUS NO ACEPTA LA GLOSA APLICADA POR CONCEPTO DE SERVICIO PRESUNTAMENTE NO COBIJADO "
    "POR EL PLAN DE BENEFICIOS, SOBRE EL CÓDIGO DEL PROCEDIMIENTO FACTURADO, INTERPUESTA POR LA "
    "ENTIDAD, RESPECTO DEL PROCEDIMIENTO FACTURADO POR EL VALOR FACTURADO CONSIGNADO EN EL "
    "EXPEDIENTE, QUE CORRESPONDE A UNA ATENCIÓN INCLUIDA EN LA COBERTURA CONTRACTUAL. LA "
    "AFIRMACIÓN DE LA AUDITORÍA DE QUE EL SERVICIO NO ESTÁ CUBIERTO NO SE AJUSTA A LA NORMATIVA "
    "VIGENTE NI A LOS CRITERIOS TÉCNICOS DEL CONTRATO. PRIMERO, EL PROCEDIMIENTO ESTÁ "
    "CLASIFICADO DENTRO DEL CATÁLOGO DE SERVICIOS OBLIGATORIOS SEGÚN LA RESOLUCIÓN 2641 DE 2024. "
    "SEGUNDO, LA HISTORIA CLÍNICA EVIDENCIA LA NECESIDAD CLÍNICA Y LA PRESCRIPCIÓN DEL MÉDICO "
    "TRATANTE REGISTRADO EN LA HISTORIA CLÍNICA. TERCERO, LA ENTIDAD NO HA PRESENTADO EVIDENCIA "
    "DOCUMENTAL QUE JUSTIFIQUE LA EXCLUSIÓN, VULNERANDO EL PRINCIPIO DE CARGA DINÁMICA DE LA "
    "PRUEBA. EN APOYO A LO ANTERIOR, SE CITAN TEXTUALMENTE LAS NORMAS APLICABLES: “EL DERECHO A "
    "LA SALUD ES UN DERECHO FUNDAMENTAL QUE DEBE SER GARANTIZADO POR EL ESTADO” (ART. 2 LEY 1751 "
    "DE 2015). “LOS PLANES DE BENEFICIOS DEBEN INCLUIR LA TOTALIDAD DE LOS SERVICIOS DE SALUD "
    "OBLIGATORIOS” (ART. 48 LEY 100 DE 1993). “LOS PROCEDIMIENTOS INCLUIDOS EN EL CUPS DEBEN SER "
    "FACTURADOS CONFORME AL CONTENIDO DE LA RESOLUCIÓN 2641 DE 2024” (ART. 12 RESOLUCIÓN 2641 DE "
    "2024). ESTAS DISPOSICIONES OBLIGAN AL PAGADOR A RECONOCER LA COBERTURA SIN REQUERIR "
    "JUSTIFICACIÓN ADICIONAL. EN ESE ORDEN DE IDEAS, SE SOLICITA RESPETUOSAMENTE EL "
    "LEVANTAMIENTO DE LA GLOSA Y EL RECONOCIMIENTO ÍNTEGRO DEL VALOR FACTURADO.\n"
    "FUNDAMENTO NORMATIVO — 3 normas más relevantes para este caso:\n"
    "RESOLUCIÓN 2641 DE 2024\nLEY 1751 DE 2015\nRESOLUCIÓN 2641 DE 2024"
)


def _derogadas(reporte: dict) -> list[dict]:
    return [i for i in reporte["issues"] if i["tipo"] == "NORMA_DEROGADA"]


def test_la_2641_citada_cinco_veces_es_un_solo_aviso():
    reporte = verificar_citas(ESCRITO_CASO5, eps="POSITIVA")
    (aviso,) = _derogadas(reporte)
    assert aviso["cita"] == "Resolución 2641 de 2024"
    assert aviso["veces"] == 5


def _uno_por_aparicion(reporte: dict) -> list[dict]:
    """La lista como salía antes de juntar: un aviso por cada aparición."""
    return [
        {k: v for k, v in i.items() if k != "veces"}
        for i in reporte["issues"]
        for _ in range(i.get("veces", 1))
    ]


def test_las_citas_buenas_siguen_contando_cada_aparicion():
    """Cada aparición de una cita con problema sigue sin contar como buena."""
    reporte = verificar_citas(ESCRITO_CASO5, eps="POSITIVA")
    assert reporte["ok"] == reporte["total_citas"] - len(_uno_por_aparicion(reporte))


def test_el_descuento_del_puntaje_sigue_contando_cada_cita():
    from app.services.glosa_service import _ajustar_score_por_evidencia

    reporte = verificar_citas(ESCRITO_CASO5, eps="POSITIVA")
    antes = {"issues": _uno_por_aparicion(reporte)}
    assert _ajustar_score_por_evidencia(90.0, reporte, None) == _ajustar_score_por_evidencia(
        90.0, antes, None
    )
    # Y no es un empate por casualidad: las cinco de la 2641 descuentan 3 cada una.
    sin_la_2641 = {"issues": [i for i in reporte["issues"] if i["tipo"] != "NORMA_DEROGADA"]}
    assert _ajustar_score_por_evidencia(90.0, reporte, None) == (
        _ajustar_score_por_evidencia(90.0, sin_la_2641, None) - 15.0
    )


def test_un_hallazgo_que_no_se_repite_queda_como_antes():
    reporte = verificar_citas(
        "SE APLICA LA RESOLUCIÓN 2641 DE 2024 AL SERVICIO FACTURADO.", eps="POSITIVA"
    )
    (aviso,) = _derogadas(reporte)
    assert "veces" not in aviso


def test_dos_hallazgos_distintos_no_se_juntan():
    texto = (
        "SEGÚN LA RESOLUCIÓN 2641 DE 2024 Y LA RESOLUCIÓN 2275 DE 2023, EL SERVICIO SE "
        "FACTURÓ BIEN. LA RESOLUCIÓN 2641 DE 2024 LO INCLUYE."
    )
    citas = sorted(
        (i["cita"], i.get("veces", 1)) for i in _derogadas(verificar_citas(texto, eps="POSITIVA"))
    )
    assert citas == [("Resolución 2275 de 2023", 1), ("Resolución 2641 de 2024", 2)]


def test_la_pantalla_dice_cuantas_veces():
    from pathlib import Path

    html = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(
        encoding="utf-8"
    )
    inicio = html.index("function renderVerificacionCitas")
    funcion = html[inicio : html.index("\n}\n", inicio)]
    assert "i.veces > 1" in funcion and "veces en el escrito" in funcion


def test_la_herramienta_que_repite_glosas_cuenta_cada_aparicion():
    """Lo que encontró la revisión: `repeticion_glosas` comparaba los avisos sin
    mirar `veces`. El mismo escrito, grabado antes del 30-09, salía «cambió»; y
    una cita inventada que ahora aparece dos veces no salía «peor»."""
    from app.services.repeticion_glosas import _graves, _hallazgos

    aviso = {"severidad": "ALTA", "tipo": "CITA_LITERAL_FALSA", "cita": "«X»"}
    grabado = {"issues": [dict(aviso), dict(aviso)]}
    hoy = {"issues": [dict(aviso, veces=2)]}
    assert _graves(hoy) == _graves(grabado) == 2
    assert _hallazgos(hoy) == _hallazgos(grabado)
    assert _graves({"issues": [dict(aviso, veces=3)]}) > _graves(grabado)
