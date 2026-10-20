"""El CUPS de una fila pegada de Excel sale de la columna del servicio, no del
consecutivo.

20-10-2026 (caso real de Yesid, FA5802 de FAMISANAR). La glosa se pegó como una
fila de Excel con columnas separadas por tabulador:

    FA5802 ⇥ 1512177 ⇥ «Se facturan separadamente…» ⇥ 039101H ⇥
    INYECCIÓN DE ANESTESIA EN CANAL ESPINAL ⇥ $ 1.738.100 ⇥ …

El motor tomaba como CUPS **1512177** (la 2.ª columna, que es el consecutivo de
la glosa) y lo metía en el escrito que va a la EPS («CÓDIGO DE OTRO SISTEMA
1512177»). El código real del servicio es **039101H** (4.ª columna, pegada al
nombre del servicio y al valor).
"""

from app.utils.parsers_glosa import _extraer_cups_servicio

FILA_FA5802 = (
    "FA5802\t1512177\tSe facturan separadamente procedimientos quirúrgicos o "
    "intervencionistas incluidos en otro\t039101H\t"
    "INYECCIÓN DE ANESTESIA EN CANAL ESPINAL\t $ 1.738.100 \t"
    "734901 - FISIOTERAPIA Y REHABILITACION\tFA5802 AUD EXTRA - SE GLOSA LA "
    "TOTALIDAD DEL VALOR FACTURADO POR CONCEPTO DE INYECCIÓN DE ANESTESIA EN EL "
    "CANAL ESPINAL. SEGÚN LA NOTA DE EVOLUCIÓN DEL PARTO, EL PROCEDIMIENTO SE "
    "REALIZÓ BAJO ANESTESIA LOCAL POR INFILTRACIÓN. SUJETO A VALIDACION Y "
    "PERTINENCIA EN CONCILIACION.$1738100"
)


def test_el_cups_sale_de_la_columna_del_servicio_no_del_consecutivo():
    cups, _ = _extraer_cups_servicio(FILA_FA5802, "")
    assert cups == "039101H", f"debía tomar el CUPS del servicio, tomó {cups!r}"
    assert cups != "1512177", "1512177 es el consecutivo de la columna 2, no el CUPS"


def test_otra_fila_con_cups_de_6_digitos():
    fila = (
        "CO0301\t512345\tdiferencia en el valor facturado por el servicio\t"
        "903809\tHEMOGRAMA IV\t$ 4.500"
    )
    cups, _ = _extraer_cups_servicio(fila, "")
    assert cups == "903809"


def test_fila_sin_columna_de_valor_no_revienta():
    # Sin la columna de valor, el paso de la fila no aplica; cae a los pasos
    # de siempre y no debe lanzar excepción.
    fila = "FA5802\t1512177\tconcepto\t039101H\tINYECCION DE ANESTESIA"
    cups, _ = _extraer_cups_servicio(fila, "")
    assert isinstance(cups, str)


def test_texto_libre_no_cambia():
    # En texto corrido (sin columnas) el comportamiento es el de siempre.
    libre = "SO0101 - el CUPS 890602 fue facturado conforme a la norma. SE SOLICITA PAGO."
    cups, _ = _extraer_cups_servicio(libre, "")
    assert cups == "890602"


def test_el_consecutivo_solo_no_entra_como_cups():
    # La 2.ª columna (consecutivo) va seguida del concepto en minúsculas, así
    # que nunca debe ganar la posición del CUPS.
    cups, _ = _extraer_cups_servicio(FILA_FA5802, "")
    assert cups != "1512177"
