"""La Resolución 100 estaba cargada y el dictamen no la usaba.

17-09-2026. El motor tiene el acto, el Anexo No. 9 y sus 1.175 precios desde
hace días —pantalla «Tarifas» y `/maos`— y al contestar no los nombraba. Los
catorce dictámenes del Dispensario de esa noche defendieron material de
osteosíntesis con historia clínica y Decreto 4747: argumentos correctos sobre
otra cosa. La entidad objeta EL PRECIO.

Y el precio se defiende solo. En los cuatro renglones de osteosíntesis del
lote, lo objetado es el 25 % CLAVADO de la tarifa del anexo:

    FMO01718  anexo $5.339.200   objetado $1.334.800
    FMO01720  anexo $3.183.700   objetado   $795.925
    FMO00487  anexo   $349.000   objetado    $87.250
    FMO01702  anexo    $36.300   objetado     $9.075

O sea que la entidad liquidó su objeción sobre el mismo precio institucional
que dice no tener soportado.
"""

from datetime import date

import pytest

from app.services import maos

# Los cuatro renglones, tal como llegan del DGH: código, descripción y lo
# objetado. (facturas HUS0000548636 y HUS0000548638)
LOTE = [
    ("FMO01718", "PUNTA DE RADIOFRECUENCIA", 1_334_800, 5_339_200),
    ("FMO01720", "CUCHILLA DE SHAVER", 795_925, 3_183_700),
    ("FMO00487", "TORNILLO CORTICAL AUTORROSCANTE DE 2.7 MM", 87_250, 349_000),
    ("FMO01702", "CLAVO DE KIRSCHNER DOBLE PUNTA 1,0 MM", 9_075, 36_300),
]


def _glosa(codigo: str, desc: str, valor: int) -> str:
    return (
        f"SO0601 - Existe ausencia total, parcial o inconsistencia en los soportes "
        f"de cobro que evidencian los dispositivos médicos - CUPS {codigo} - {desc} - "
        f"Valor objetado: $ {valor:,} - SE GLOSA EL 25 PORCIENTO DISPOSITIVO MEDICO "
        f"NO SOPORTADO CON FACTURA DE COMPRA"
    ).replace(",", ".")


# ── El párrafo que faltaba ───────────────────────────────────────────


@pytest.mark.parametrize("codigo,desc,objetado,anexo", LOTE)
def test_el_parrafo_nombra_el_codigo_el_precio_y_el_acto(codigo, desc, objetado, anexo):
    p = maos.parrafo_para_el_dictamen(_glosa(codigo, desc, objetado), objetado)
    assert codigo in p
    assert f"{anexo:,.0f}".replace(",", ".") in p
    assert "ANEXO No. 9" in p
    assert "100" in p and "6 DE MARZO DE 2026" in p


@pytest.mark.parametrize("codigo,desc,objetado,anexo", LOTE)
def test_el_parrafo_prueba_que_la_entidad_liquido_sobre_ese_precio(codigo, desc, objetado, anexo):
    """Lo objetado es el 25 % exacto de la tarifa del anexo, en los cuatro."""
    assert maos.porcentaje_exacto(objetado, anexo) == 25
    p = maos.parrafo_para_el_dictamen(_glosa(codigo, desc, objetado), objetado)
    assert "25%" in p
    assert "LIQUIDACIÓN DE LA OBJECIÓN SE HIZO SOBRE EL PRECIO INSTITUCIONAL" in p


def test_el_parrafo_acredita_la_publicidad_del_acto():
    """El correo del 10 de marzo es lo que contesta «sin lista de precios»."""
    p = maos.parrafo_para_el_dictamen(_glosa(*LOTE[0][:3]), LOTE[0][2])
    assert "10 DE MARZO DE 2026" in p
    assert "PUBLICIDAD" in p


def test_el_parrafo_no_llama_cotizacion_a_lo_que_es_un_acto_administrativo():
    p = maos.parrafo_para_el_dictamen(_glosa(*LOTE[0][:3]), LOTE[0][2])
    assert "NO ES UNA COTIZACIÓN UNILATERAL" in p
    assert "ACTO ADMINISTRATIVO EN FIRME" in p
    assert "DECRETO 2423 DE 1996" in p


# ── Dónde se calla, que es lo que lo hace confiable ──────────────────


def test_un_insumo_que_no_esta_en_el_anexo_no_recibe_parrafo():
    """FMQ5118 (grapadora) es insumo médico-quirúrgico, no osteosíntesis.

    El parágrafo de la fórmula P.V. = C/(1-0.20) existe, pero aplicarlo exige
    el COSTO, que el motor no tiene. Suponerlo sería inventar una tarifa.
    """
    texto = "SO4201 - CUPS FMQ5118 - GRAPADORA LINEAL CORTANTE - Valor objetado: $ 494.155"
    assert maos.parrafo_para_el_dictamen(texto, 494_155) == ""


def test_una_glosa_sin_codigo_del_anexo_no_recibe_parrafo():
    assert maos.parrafo_para_el_dictamen("TA2301 - CUPS 468013H - MOVILIZACION", 5_349_321) == ""
    assert maos.parrafo_para_el_dictamen("", 100) == ""


def test_si_el_texto_trae_dos_codigos_del_anexo_no_se_adivina():
    """Regla 6 del proyecto: si no se sabe cuál se objeta, no se escribe."""
    texto = "Glosa sobre FMO01718 y también FMO01720 - Valor objetado: $ 1.334.800"
    assert maos.parrafo_para_el_dictamen(texto, 1_334_800) == ""


def test_sin_valor_objetado_sale_el_precio_pero_no_la_cuenta():
    p = maos.parrafo_para_el_dictamen(_glosa(*LOTE[0][:3]), None)
    assert "FMO01718" in p
    assert "%" not in p


def test_un_valor_que_no_da_porcentaje_exacto_no_inventa_la_cuenta():
    """Un peso de diferencia y la cuenta ya no cuadra: mejor no escribirla."""
    p = maos.parrafo_para_el_dictamen(_glosa("FMO01718", "PUNTA", 1_334_801), 1_334_801)
    assert "FMO01718" in p
    assert "EQUIVALE EXACTAMENTE" not in p


# ── El acto que regía en la fecha del servicio ───────────────────────


def test_un_servicio_anterior_al_7_de_marzo_cita_la_resolucion_que_regia():
    """Para un servicio de 2025 el acto aplicable ERA la Resolución 194."""
    p = maos.parrafo_para_el_dictamen(
        _glosa("FMO01720", "CUCHILLA DE SHAVER", 795_925), None, date(2025, 6, 1)
    )
    assert "194" in p
    assert "100" not in p.split("ANEXO No. 9")[1][:80]


def test_un_servicio_de_hoy_cita_la_resolucion_100():
    p = maos.parrafo_para_el_dictamen(
        _glosa("FMO01720", "CUCHILLA DE SHAVER", 795_925), None, date(2026, 9, 17)
    )
    assert "100" in p


# ── Un dato que no se entiende no se radica ──────────────────────────


def test_el_anexo_vigente_no_tiene_una_sola_descripcion_ilegible():
    """La Res. 100 se revisó contra el PDF: 1.175 códigos, ninguno roto."""
    cat = maos._catalogo_de(maos.RES_100_2026["archivo"])
    rotas = [c for c, f in cat.items() if maos.descripcion_dudosa(f["descripcion"])]
    assert rotas == []


def test_el_anexo_derogado_tiene_renglones_que_no_se_pueden_leer():
    """8 con la cabecera de la página metida dentro, 47 vacías.

    Queda documentado acá porque el arreglo exige el PDF de la Resolución 194,
    que no está a la vista. Reconstruir el texto sería inventarlo.
    """
    cat = maos._catalogo_de(maos.RES_194_2025["archivo"])
    rotas = [c for c, f in cat.items() if maos.descripcion_dudosa(f["descripcion"])]
    assert "FMO01718" in rotas
    assert len(rotas) >= 8


def test_el_escrito_se_abstiene_cuando_la_descripcion_no_es_legible():
    """FMO01718 en el anexo derogado sale «PUNTA DE RADIOFAR. ESCUUMEINNICSITARO…»."""
    p = maos.parrafo_para_el_dictamen(
        _glosa("FMO01718", "PUNTA DE RADIOFRECUENCIA", 1_334_800), None, date(2025, 6, 1)
    )
    assert p == ""


def test_descripcion_dudosa_reconoce_la_cabecera_y_el_vacio():
    assert maos.descripcion_dudosa("")
    assert maos.descripcion_dudosa("   ")
    assert maos.descripcion_dudosa(
        "PUNTA DE RADIOFAR. ESCUUMEINNICSITARO DE MATERIAL DE OSTEOSINTESIS, ACCESORIOS E INSUMOS"
    )
    assert not maos.descripcion_dudosa("CUCHILLA DE SHAVER")
    assert not maos.descripcion_dudosa("TORNILLO CORTICAL AUTORROSCANTE 2.7MM")


# ── La cuenta del porcentaje ─────────────────────────────────────────


def test_porcentaje_exacto_solo_devuelve_numeros_redondos():
    assert maos.porcentaje_exacto(842_610, 2_808_700) == 30
    assert maos.porcentaje_exacto(1_334_800, 5_339_200) == 25
    assert maos.porcentaje_exacto(1_334_801, 5_339_200) is None
    assert maos.porcentaje_exacto(5_339_200, 5_339_200) is None  # el 100% no es objeción parcial
    assert maos.porcentaje_exacto(6_000_000, 5_339_200) is None  # más que el precio
    assert maos.porcentaje_exacto(0, 5_339_200) is None
    assert maos.porcentaje_exacto(-100, 5_339_200) is None
    assert maos.porcentaje_exacto("no es plata", 5_339_200) is None
    assert maos.porcentaje_exacto(100, 0) is None
    assert maos.porcentaje_exacto(None, None) is None
