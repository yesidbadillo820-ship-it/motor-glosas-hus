"""El dictamen escribía un código que no existe en ninguna parte.

17-09-2026. El auditor analizó cuatro facturas del DISPENSARIO MEDICO
BUCARAMANGA y en los dos renglones de tarifa el escrito salió diciendo:

    «EN CUANTO A LA TARIFA INSTITUCIONAL REQUERIDA: EL CÓDIGO TA2301H
     (MOVILIZACION DE INTESTINO GRUESO VIA ABIERTA) SE ENCUENTRA TARIFADO
     EN $6.296.900…»                            (factura HUS0000548808)

    «…EL CÓDIGO TA2301H (MAMOPLASTIA DE REDUCCION BILATERAL)…»
                                                (factura HUS0000555368)

`TA2301H` no existe: TA2301 es la CAUSAL de la entidad y la «H» es lo que
quedó del código real del hospital —468013H y 853104H—. El motor lo escribió
solo, no la IA: los dos dictámenes salieron por plantilla (`texto_fijo`).

Y cae justo donde más duele. Del acta de conciliación del 2 y 3 de
septiembre —146 renglones, $211.374.401 objetados, cero levantados— el
motivo más repetido del auditor de la EPS fue «NO SE ANEXA TARIFA
INSTITUCIONAL». La frase que aporta esa tarifa es precisamente la que salía
con el código roto, y el propio motor le advierte al gestor cómo lo tumban:
«Cruzo el CUPS. Si no existe, o es un código institucional suyo presentado
como CUPS, ratifico la glosa completa».

De dónde salía: `_PAT_CODIGO_EN_DICTAMEN` capturaba `\\d{1,8}` sin mirar qué
venía detrás, así que de «EL CÓDIGO 468013H» se llevaba «468013», lo daba por
número inventado y lo cambiaba por la causal, dejando la «H» huérfana pegada.
"""

from app.services.glosa_service import _normalizar_codigo_dictamen
from app.services.tarifas_oficiales import frase_de_la_tarifa_institucional

# Los dos renglones de tarifa que el auditor vio en pantalla.
FRASE_548808 = (
    "EN CUANTO A LA TARIFA INSTITUCIONAL REQUERIDA: EL CÓDIGO 468013H "
    "(MOVILIZACION DE INTESTINO GRUESO VIA ABIERTA) SE ENCUENTRA TARIFADO EN "
    "$6.296.900 EN EL MANUAL DE TARIFAS PROPIAS DE LA ESE HOSPITAL "
    "UNIVERSITARIO DE SANTANDER."
)
FRASE_555368 = (
    "EN CUANTO A LA TARIFA INSTITUCIONAL REQUERIDA: EL CÓDIGO 853104H "
    "(MAMOPLASTIA DE REDUCCION BILATERAL) SE ENCUENTRA TARIFADO EN $6.883.400."
)


# ── Lo que estaba mal ────────────────────────────────────────────────


def test_el_codigo_del_hospital_no_se_convierte_en_la_causal():
    """468013H sigue siendo 468013H, no «TA2301H»."""
    salida = _normalizar_codigo_dictamen(FRASE_548808, "TA2301")
    assert "468013H" in salida
    assert "TA2301H" not in salida
    assert salida == FRASE_548808


def test_la_mamoplastia_tampoco_pierde_su_codigo():
    salida = _normalizar_codigo_dictamen(FRASE_555368, "TA2301")
    assert "853104H" in salida
    assert "TA2301H" not in salida


def test_nunca_queda_una_letra_huerfana_pegada_a_la_causal():
    """Lo que delataba el defecto: causal + el resto del código real."""
    for frase, causal in ((FRASE_548808, "TA2301"), (FRASE_555368, "TA2301")):
        salida = _normalizar_codigo_dictamen(frase, causal)
        assert f"{causal}H" not in salida


def test_un_cups_de_digitos_puros_tampoco_se_reemplaza():
    """898201 es un CUPS real (estudio de coloración básica).

    Sin la comprobación contra el catálogo, el dictamen de la factura
    HUS0000555368 lo habría cambiado por «SO0801», que es la causal.
    """
    texto = "SE FACTURÓ EL CÓDIGO 898201 CORRESPONDIENTE AL ESTUDIO DE COLORACIÓN."
    salida = _normalizar_codigo_dictamen(texto, "SO0801")
    assert "898201" in salida
    assert "SO0801" not in salida


def test_la_sutura_de_menisco_conserva_su_cups():
    """814712, el renglón de $1.342.375 de la factura HUS0000548636."""
    texto = "EL CÓDIGO 814712 FACTURADO POR $1.342.375."
    salida = _normalizar_codigo_dictamen(texto, "SO0601")
    assert "814712" in salida


# ── Lo que tiene que seguir funcionando ──────────────────────────────


def test_el_numero_inventado_se_sigue_corrigiendo():
    """Caso 12 (Compensar): «CÓDIGO 12345» no está en ningún catálogo."""
    salida = _normalizar_codigo_dictamen(
        "GLOSA SOBRE EL CÓDIGO 12345 INTERPUESTA POR LA ENTIDAD", "CL0801"
    )
    assert "CL0801" in salida
    assert "12345" not in salida


def test_el_numero_de_la_factura_se_sigue_corrigiendo():
    """Caso 13 (NUEVA EPS): el 118800 era la factura, no un código."""
    salida = _normalizar_codigo_dictamen("EL CÓDIGO 118800 DE LA FACTURA", "TA0201")
    assert "TA0201" in salida
    assert "118800" not in salida


def test_el_codigo_corto_se_sigue_corrigiendo():
    salida = _normalizar_codigo_dictamen("SOBRE EL CÓDIGO 001 INTERPUESTA", "CL0801")
    assert "CL0801" in salida
    assert "001" not in salida


def test_el_na_se_sigue_corrigiendo():
    salida = _normalizar_codigo_dictamen("GLOSA SOBRE EL CÓDIGO N/A INTERPUESTA", "DE0101")
    assert "DE0101" in salida
    assert "N/A" not in salida


def test_la_causal_ajena_se_sigue_corrigiendo():
    """Si el escrito cita OTRA causal, esa sí se cambia por la real."""
    salida = _normalizar_codigo_dictamen("GLOSA SOBRE EL CÓDIGO CL0801 INTERPUESTA", "TA0201")
    assert "TA0201" in salida
    assert "CL0801" not in salida


# ── De punta a punta: la frase de la tarifa llega entera ──────────────


def test_la_frase_de_la_tarifa_institucional_llega_intacta_al_escrito():
    """Se genera con el catálogo y se pasa por la red: no cambia ni un carácter."""
    frase = frase_de_la_tarifa_institucional(
        "TA2301 - CUPS 468013H - MOVILIZACIÓN DE INTESTINO GRUESO VÍA ABIERTA"
    )
    assert "468013H" in frase
    assert _normalizar_codigo_dictamen(frase, "TA2301") == frase


def test_un_numero_largo_no_queda_mutilado():
    """Nueve dígitos no son un código: se deja como está, no se recorta."""
    texto = "EL CÓDIGO 123456789 NO ES UN CÓDIGO."
    salida = _normalizar_codigo_dictamen(texto, "TA0201")
    assert "123456789" in salida
    assert "TA02019" not in salida
