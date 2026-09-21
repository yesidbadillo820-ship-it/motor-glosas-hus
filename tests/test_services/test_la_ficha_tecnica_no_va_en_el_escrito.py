"""La ficha de campos quedó encima de la argumentación, y la entidad la iba a leer.

17-09-2026, factura **HUS0000548808** concepto 3 (SO4201, FMQ5120, $695.760).
La ARGUMENTACIÓN JURÍDICA salió arrancando así:

    PROCEDIMIENTO QUIRÚRGICO FMQ5120
    440-DIGSA/DMBUG-2025
    SOAT PLENO
    RESOLUCIÓN 2284/2023 | RESOLUCIÓN 1995/1999 | DECRETO 4747/2007
    DEFENDER_TOTAL
    $0
    $ 695.760
    ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE…

Son los **valores de los otros campos** —servicio, contrato, tarifa, normas,
recomendación, aceptado, defendido—. El modelo los escribió sin etiqueta, la
extracción de `<argumento>` no encontró nada, y el motor cayó al respaldo:
tomar la respuesta entera. El escrito sale con la ficha técnica encima, y al
auditor de la entidad eso le dice que el dictamen lo armó una máquina sin que
nadie lo leyera.

El corte va por donde el argumento SIEMPRE abre —«ESE HUS…», que lo exige el
formato de la casa— y sólo si lo de arriba son renglones cortos: **un renglón
largo es prosa**, y prosa arriba significa que el argumento de verdad empieza
antes. En ese caso no se toca nada.
"""

from app.services.glosa_service import (
    _LARGO_DE_UN_CAMPO_SUELTO,
    _quitar_los_campos_sueltos,
)

# Tal cual salió en pantalla.
REAL_548808_C3 = """PROCEDIMIENTO QUIRÚRGICO FMQ5120
440-DIGSA/DMBUG-2025
SOAT PLENO
RESOLUCIÓN 2284/2023 | RESOLUCIÓN 1995/1999 | DECRETO 4747/2007
DEFENDER_TOTAL
$0
$ 695.760
ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE FACTURA DE COMPRA NO RECONOCIBLE CON \
SOBRECOSTO, RESPECTO DEL SERVICIO QUIRÚRGICO FACTURADO. SE SOLICITA EL LEVANTAMIENTO."""


# ── El caso que lo destapó ───────────────────────────────────────────


def test_la_ficha_no_llega_al_escrito():
    salida = _quitar_los_campos_sueltos(REAL_548808_C3)
    assert salida.startswith("ESE HUS NO ACEPTA GLOSA")
    for campo in ("DEFENDER_TOTAL", "SOAT PLENO", "440-DIGSA/DMBUG-2025", "$ 695.760"):
        assert campo not in salida, f"quedó el campo suelto: {campo}"


def test_la_argumentacion_llega_completa():
    """Lo que se corta es lo de ARRIBA; el argumento no se toca ni un carácter."""
    salida = _quitar_los_campos_sueltos(REAL_548808_C3)
    assert salida == REAL_548808_C3[REAL_548808_C3.index("ESE HUS") :].strip()
    assert "SE SOLICITA EL LEVANTAMIENTO." in salida


def test_reconoce_las_formas_de_abrir_de_la_casa():
    for apertura in ("ESE HUS", "LA ESE HUS", "E.S.E. HUS", "E.S.E HUS"):
        texto = f"CAMPO UNO\nCAMPO DOS\n{apertura} NO ACEPTA LA GLOSA."
        salida = _quitar_los_campos_sueltos(texto)
        assert salida.startswith(apertura), f"no reconoció «{apertura}»: {salida!r}"
        assert "CAMPO UNO" not in salida


# ── Dónde NO toca, que es lo que lo hace seguro ──────────────────────


def test_un_argumento_que_ya_arranca_bien_no_se_toca():
    limpio = "ESE HUS NO ACEPTA LA GLOSA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    assert _quitar_los_campos_sueltos(limpio) == limpio


def test_si_hay_prosa_arriba_no_se_corta_nada():
    """Un renglón largo es argumento, y cortarlo se llevaría parte de la defensa."""
    prosa = (
        "EN ATENCIÓN A LA GLOSA RADICADA POR LA ENTIDAD PAGADORA, Y CON FUNDAMENTO EN LA "
        "HISTORIA CLÍNICA QUE OBRA EN EL EXPEDIENTE INSTITUCIONAL, SE MANIFIESTA LO "
        "SIGUIENTE RESPECTO DE CADA UNO DE LOS PUNTOS OBJETADOS.\n"
        "ESE HUS NO ACEPTA LA GLOSA."
    )
    assert len(prosa.splitlines()[0]) > _LARGO_DE_UN_CAMPO_SUELTO
    assert _quitar_los_campos_sueltos(prosa) == prosa


def test_un_texto_sin_la_apertura_de_la_casa_no_se_toca():
    otro = "LA INSTITUCIÓN PRESTADORA RECHAZA LA OBJECIÓN FORMULADA POR LA ENTIDAD."
    assert _quitar_los_campos_sueltos(otro) == otro


def test_vacio_y_nada_no_revientan():
    assert _quitar_los_campos_sueltos("") == ""
    assert _quitar_los_campos_sueltos("   ") == "   "


def test_solo_campos_sin_argumento_se_deja_como_esta():
    """Sin el arranque no hay dónde cortar: mejor dejarlo y que se vea."""
    solo_campos = "PROCEDIMIENTO QUIRÚRGICO FMQ5120\nSOAT PLENO\nDEFENDER_TOTAL"
    assert _quitar_los_campos_sueltos(solo_campos) == solo_campos
