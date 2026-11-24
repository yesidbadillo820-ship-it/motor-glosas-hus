"""El escrito le concedía a la entidad que no había contrato.

17-09-2026. El Dispensario Médico objeta servicios y consultas diciendo que no
existiría un acuerdo de voluntades vigente con el hospital — facturas
HUS0000548558 y HUS0000548778 — y con esa premisa descuenta la diferencia
entre la tarifa institucional y el manual SOAT que impone por su cuenta.

Y el motor le daba la razón sin querer: la plantilla de tarifas abría con «NO
EXISTE CONTRATO PACTADO ENTRE LAS PARTES QUE CONTEMPLE UNA TARIFA CONVENIDA
DISTINTA». Concedida la premisa, el resto del argumento no tiene de dónde
agarrarse — y es la propia lista de flancos del motor: «el documento se
contradice solo: leo las dos mitades y tumbo sin entrar en el fondo».

El texto de la respuesta lo fijó el área de Cartera y va literal.
"""

from app.services import acuerdo_de_voluntades as adv
from app.services.glosa_service import (
    _con_el_acuerdo_de_voluntades,
    generar_texto_injustificada,
)

# El párrafo tal como lo entregó el área, carácter por carácter. Si alguien lo
# cambia sin que Cartera lo pida, esta prueba se cae — que es lo que queremos.
TEXTO_DEL_AREA = (
    "La objeción se fundamenta en que no existiría un acuerdo de voluntades "
    "vigente. Frente a esta afirmación, la E.S.E. Hospital Universitario de "
    "Santander aclara que la relación contractual se ha mantenido activa y de "
    "mutuo acuerdo mediante adiciones presupuestales sucesivas destinadas a "
    "garantizar la continuidad en la prestación de los servicios. Esta "
    "inyección reiterada de recursos ampara las atenciones prestadas y "
    "convalida la aplicación de las tarifas institucionales del hospital, "
    "invalidando cualquier ajuste unilateral o imposición de manuales "
    "tarifarios externos (SOAT) no pactados. Si la pagadora afirma que no hay "
    "tarifa convenida, no existe entonces título que la habilite para fijar "
    "unilateralmente el valor del servicio ni para descontar diferencia alguna "
    "sobre lo facturado. Por lo expuesto, se solicita el levantamiento de la "
    "glosa y el reconocimiento íntegro del valor facturado."
)

GLOSA_548558 = (
    "TA0101 - Los cargos por consulta presentan diferencias con los valores pactados - "
    "CUPS 890201 - CONSULTA DE CONTROL POR MEDICINA ESPECIALIZADA - Valor objetado: "
    "$ 120.000 - SE OBJETA MAYOR VALOR COBRADO IPS SIN ACUERDO DE VOLUNTADES VIGENTE "
    "SE RECONOCE SEGUN MANUAL SOAT"
)


# ── El texto va literal ──────────────────────────────────────────────


def test_el_parrafo_es_exactamente_el_que_entrego_cartera():
    assert adv.TEXTO == TEXTO_DEL_AREA
    assert adv.parrafo() == TEXTO_DEL_AREA


def test_el_parrafo_trae_las_cuatro_piezas_del_argumento():
    t = adv.parrafo()
    assert "adiciones presupuestales sucesivas" in t
    assert "tarifas institucionales del hospital" in t
    assert "manuales tarifarios externos (SOAT) no pactados" in t
    assert "no existe entonces título que la habilite para fijar" in t


# ── Cuándo se reconoce el pretexto ───────────────────────────────────


def test_reconoce_como_lo_escribe_el_dispensario():
    assert adv.objeta_falta_de_contrato(GLOSA_548558)
    assert adv.objeta_falta_de_contrato("SE OBJETA IPS SIN ACUERDO DE VOLUNTADES VIGENTE")


def test_reconoce_las_demas_formas_de_decir_lo_mismo():
    for frase in (
        "NO EXISTE ACUERDO DE VOLUNTADES ENTRE LAS PARTES",
        "AUSENCIA DE ACUERDO DE VOLUNTADES",
        "ATENCION SIN CONTRATO",
        "NO EXISTE CONTRATO CON LA IPS",
        "AUSENCIA DE CONTRATO",
        "SIN CONVENIO SUSCRITO",
        "IPS NO CONTRATADA",
        "PRESTADOR NO CONTRATADO",
    ):
        assert adv.objeta_falta_de_contrato(frase), frase


def test_no_se_dispara_con_una_glosa_normal():
    assert not adv.objeta_falta_de_contrato(
        "TA2301 - MAYOR VALOR COBRADO SEGUN TARIFA PACTADA EN EL CONTRATO"
    )
    assert not adv.objeta_falta_de_contrato("SO0601 - AUSENCIA DE SOPORTES DE COBRO")
    assert not adv.objeta_falta_de_contrato("")


# ── Primero se quita la concesión, después entra la respuesta ────────


def test_quita_la_frase_con_la_que_el_motor_concedia_la_premisa():
    arg = (
        "ESE HUS NO ACEPTA LA GLOSA APLICADA POR CONCEPTO DE TARIFAS. "
        "NO EXISTE CONTRATO PACTADO ENTRE LAS PARTES QUE CONTEMPLE UNA TARIFA "
        "CONVENIDA DISTINTA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    limpio = adv.sin_la_concesion(arg)
    assert "NO EXISTE CONTRATO PACTADO" not in limpio
    assert "ESE HUS NO ACEPTA LA GLOSA APLICADA POR CONCEPTO DE TARIFAS." in limpio
    assert "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA." in limpio


def test_una_frase_que_rebate_no_es_una_concesion_y_no_se_toca():
    """«No hay contrato… PERO las adiciones lo mantuvieron vivo» es la defensa."""
    arg = (
        "LA ENTIDAD AFIRMA QUE NO EXISTE CONTRATO, PERO LA RELACIÓN SE HA MANTENIDO "
        "ACTIVA MEDIANTE ADICIONES PRESUPUESTALES SUCESIVAS."
    )
    assert adv.sin_la_concesion(arg) == arg


def test_no_se_lleva_por_delante_una_frase_larga_con_argumento_adentro():
    larga = (
        "AUNQUE NO EXISTE CONTRATO ESCRITO PARA ESTE PERÍODO, EL SERVICIO SE PRESTÓ EN "
        "CONDICIONES DE URGENCIA VITAL CONFORME AL ARTÍCULO 168 DE LA LEY 100 DE 1993 Y "
        "AL DECRETO 4747 DE 2007, NORMAS QUE OBLIGAN A LA ATENCIÓN INICIAL SIN EXIGIR "
        "VÍNCULO CONTRACTUAL PREVIO NI AUTORIZACIÓN DE LA ENTIDAD RESPONSABLE DE PAGO."
    )
    assert adv.sin_la_concesion(larga) == larga


def test_un_escrito_sin_la_concesion_se_devuelve_igual():
    arg = "ESE HUS NO ACEPTA LA GLOSA. SE SOLICITA EL LEVANTAMIENTO."
    assert adv.sin_la_concesion(arg) == arg
    assert adv.sin_la_concesion("") == ""


# ── El escrito completo ──────────────────────────────────────────────


def test_la_plantilla_de_tarifas_ya_no_concede_y_trae_la_respuesta():
    out = generar_texto_injustificada("DISPENSARIO MEDICO", "TA0101", "$ 120.000", GLOSA_548558)
    assert "NO EXISTE CONTRATO PACTADO" not in out
    assert TEXTO_DEL_AREA in out


def test_una_glosa_de_tarifa_corriente_no_cambia():
    normal = "TA2301 - MAYOR VALOR COBRADO FRENTE A LA TARIFA PACTADA - $ 500.000"
    out = generar_texto_injustificada("DISPENSARIO MEDICO", "TA2301", "$ 500.000", normal)
    assert TEXTO_DEL_AREA not in out


def test_el_parrafo_no_se_pega_dos_veces():
    arg = "ESE HUS NO ACEPTA LA GLOSA. " + TEXTO_DEL_AREA
    salida, toco = _con_el_acuerdo_de_voluntades(arg, GLOSA_548558)
    assert not toco
    assert salida.count("adiciones presupuestales sucesivas") == 1


def test_el_helper_avisa_cuando_toco_el_escrito():
    salida, toco = _con_el_acuerdo_de_voluntades("ESE HUS NO ACEPTA LA GLOSA.", GLOSA_548558)
    assert toco
    assert TEXTO_DEL_AREA in salida
    salida2, toco2 = _con_el_acuerdo_de_voluntades("ESE HUS NO ACEPTA.", "SO0601 - FALTA LA HC")
    assert not toco2
    assert salida2 == "ESE HUS NO ACEPTA."


# ── Solo si el motor le conoce un contrato a la entidad (24-11-2026) ──
#
# Decisión de Yesid con UISALUD (factura HUS0000550157), con la que no hay
# contrato: «Sale cuando la malla o coordinación tienen un contrato con esa
# entidad. Si no tiene ninguno, no sale.» El párrafo dice que «la relación
# contractual se ha mantenido activa»: sin contrato, eso es inventarlo.

UISALUD = "UNIVERSIDAD INDUSTRIAL DE SANTANDER UISALUD"


def test_la_entidad_tiene_contrato():
    for eps in ("DISPENSARIO MEDICO", "DISPENSARIO MEDICO BUCARAMANGA MEBUG", "NUEVA EPS"):
        assert adv.la_entidad_tiene_contrato(eps), eps
    for eps in (UISALUD, "UISALUD", "SANITAS"):
        assert not adv.la_entidad_tiene_contrato(eps), eps
    # Sin entidad (el bot del Dispensario, la consulta de precios), como antes.
    assert adv.la_entidad_tiene_contrato(None)
    assert adv.la_entidad_tiene_contrato("")
    # Sin definir no se sabe si tiene contrato: como antes (lo propuso Claude). La
    # GL-4961 del 06-10 era del Dispensario con la entidad sin definir.
    assert adv.la_entidad_tiene_contrato("OTRA / SIN DEFINIR")


def test_sin_un_contrato_conocido_el_parrafo_no_va():
    salida, toco = _con_el_acuerdo_de_voluntades(
        "ESE HUS NO ACEPTA LA GLOSA.", GLOSA_548558, UISALUD
    )
    assert not toco
    assert TEXTO_DEL_AREA not in salida
    # Con el Dispensario, que tiene contrato, sigue saliendo.
    _, toco = _con_el_acuerdo_de_voluntades(
        "ESE HUS NO ACEPTA LA GLOSA.", GLOSA_548558, "DISPENSARIO MEDICO"
    )
    assert toco


def test_sin_un_contrato_conocido_la_premisa_cierta_se_queda():
    out = generar_texto_injustificada(UISALUD, "TA0101", "$ 120.000", GLOSA_548558)
    assert TEXTO_DEL_AREA not in out
    assert "NO EXISTE CONTRATO PACTADO" in out


# ── La excepción de osteosíntesis ────────────────────────────────────


def test_la_osteosintesis_del_anexo_se_defiende_con_la_resolucion_100():
    """Ésa es defensa de TARIFA; la del acuerdo, de CONTRATO. Se estorban."""
    osteo = (
        "SO0601 - CUPS FMO01718 - PUNTA DE RADIOFRECUENCIA - Valor objetado: $ 1.334.800 - "
        "SE OBJETA INSUMO EN ATENCION SIN CONTRATO SIN AUTORIZACION"
    )
    # La entidad usa el mismo pretexto...
    assert adv.objeta_falta_de_contrato(osteo)
    # ...pero acá manda el Anexo No. 9.
    salida, toco = _con_el_acuerdo_de_voluntades("ESE HUS NO ACEPTA LA GLOSA.", osteo)
    assert not toco
    assert TEXTO_DEL_AREA not in salida


def test_un_insumo_que_no_esta_en_el_anexo_si_recibe_el_parrafo():
    """FMQ5118 no es osteosíntesis del anexo: no hay Resolución 100 que lo cubra."""
    fmq = (
        "SO4201 - CUPS FMQ5118 - GRAPADORA LINEAL CORTANTE - Valor objetado: $ 494.155 - "
        "SE OBJETA INSUMO EN ATENCION SIN CONTRATO SIN AUTORIZACION"
    )
    salida, toco = _con_el_acuerdo_de_voluntades("ESE HUS NO ACEPTA LA GLOSA.", fmq)
    assert toco
    assert TEXTO_DEL_AREA in salida


# ── El defecto que no cazó ninguna prueba: DÓNDE se inyecta ──────────
#
# 17-09-2026, segunda vuelta. Yesid reanalizó las facturas 548808 y 555368 y
# el panel decía «Quité esa frase y puse la respuesta del área» mientras la
# ARGUMENTACIÓN JURÍDICA salía sin una palabra del párrafo.
#
# El párrafo se agregaba justo después de leer el <argumento> de la IA, y más
# abajo el pase de refinamiento hace `arg_ia = _arg_refinado` —le vuelve a
# pedir el argumento al modelo y reemplaza el string entero—, así que se lo
# llevaba por delante. El aviso al gestor sí quedaba: el panel decía una cosa
# y el escrito otra.
#
# Ya había pasado antes, con el párrafo del contrato ajeno, y el propio código
# lo tiene escrito en un comentario. Volvió a pasar porque no había prueba.
# Ésta lo es: comprueba el ORDEN en el archivo, que es lo único que lo evita.

import re as _re
from pathlib import Path as _Path

_FUENTE = (
    _Path(__file__).resolve().parents[2] / "app" / "services" / "glosa_service.py"
).read_text(encoding="utf-8")


def _donde(marca: str) -> int:
    i = _FUENTE.find(marca)
    assert i > 0, f"ya no existe en el código: {marca}"
    return i


def test_los_parrafos_del_motor_se_agregan_despues_del_refinamiento():
    """Después de `arg_ia = _arg_refinado` nada vuelve a reemplazar el texto."""
    refinamiento = _donde("arg_ia = _arg_refinado")
    for marca in (
        '"[CONTRATO-AJENO] refutación inyectada al inicio"',
        '"[MAOS] párrafo de la Resolución 100 inyectado"',
        '"[ACUERDO-VOLUNTADES] párrafo del área inyectado"',
    ):
        assert _donde(marca) > refinamiento, (
            f"{marca} se inyecta ANTES del refinamiento: el escrito saldrá sin él "
            "y el panel dirá que sí se puso."
        )


def test_los_parrafos_del_motor_se_agregan_despues_de_los_recortes():
    """`truncar_despues_de_levantamiento` corta lo que venga tras el cierre."""
    recorte = _donde("truncar_despues_de_levantamiento(arg_ia)")
    for marca in (
        '"[MAOS] párrafo de la Resolución 100 inyectado"',
        '"[ACUERDO-VOLUNTADES] párrafo del área inyectado"',
    ):
        assert _donde(marca) > recorte, f"{marca} se inyecta antes de un recorte que se lo lleva"


def test_cada_parrafo_inyectado_avisa_al_gestor():
    """Si el motor mete un párrafo, el gestor tiene que verlo en «lo corregido».

    Es la otra mitad de la lección: un párrafo sin aviso es invisible, y un
    aviso sin párrafo —lo que pasó— es peor, porque miente.
    """
    for marca in (
        '"[MAOS] párrafo de la Resolución 100 inyectado"',
        '"[ACUERDO-VOLUNTADES] párrafo del área inyectado"',
    ):
        i = _donde(marca)
        vecindad = _FUENTE[max(0, i - 1400) : i]
        assert "_correcciones_previas.append" in vecindad, (
            f"{marca} no deja constancia para el gestor"
        )
        assert _re.search(r"arg_ia\s*=\s*arg_ia\.rstrip\(\)|arg_ia,\s*_puso_adv", vecindad), (
            f"{marca} avisa sin tocar el argumento"
        )
