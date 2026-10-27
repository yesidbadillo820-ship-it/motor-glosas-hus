"""El Dispensario de Bucaramanga se llama por su nombre, y los otros no reciben su contrato.

P-116 (docs/DECISIONES_DEL_AUDITOR.md). Yesid, 26-10-2026: «las de dispensario
deben decir, DISPENSARIO MEDICO BUCARAMANGA porque tambien hay dispensario naval
y aero». El 27-10 dejó que Claude lo determinara («determinar»). Lo que se
determinó (lo propuso Claude): la clave interna «DISPENSARIO MEDICO» no se toca
—la usan la malla, la base y las cláusulas—; cambia lo que se muestra y se
escribe, y al leer se reconocen los dos nombres. Y los otros dispensarios
(Nivel II Bogotá, Bahía Málaga, naval, aéreo…), que tienen NIT propio, dejan de
recibir el contrato 440-DIGSA, el texto fijo y la sigla del de Bucaramanga.
"""

from __future__ import annotations

import pytest

from app.services import pagador_normalizer as pn

BUCARAMANGA = "DISPENSARIO MEDICO BUCARAMANGA"
OTROS = [
    "DISPENSARIO MEDICO NIVEL II BOGOTA",
    "DISPENSARIO MÉDICO BAHÍA MÁLAGA",
    "ESM COMANDO AEREO DE COMBATE NO 3",
    "HOSPITAL NAVAL NIVEL III CARTAGENA",
    "DIRECCION DE SANIDAD ARMADA - DISPENSARIO NAVAL",
]


@pytest.mark.parametrize(
    "nombre", ["DISPENSARIO MEDICO", "DISPENSARIO MÉDICO", "DMBUG", "  dispensario medico "]
)
def test_el_nombre_que_se_ve(nombre):
    assert pn.nombre_visible(nombre) == BUCARAMANGA


@pytest.mark.parametrize("nombre", OTROS + ["OTRA / SIN DEFINIR", "", "COOSALUD"])
def test_lo_demas_no_cambia(nombre):
    assert pn.nombre_visible(nombre) == nombre


def test_los_mismos_nombres():
    assert set(pn.mismos_nombres(BUCARAMANGA)) >= {"DISPENSARIO MEDICO", "DMBUG", BUCARAMANGA}
    assert set(pn.mismos_nombres("DISPENSARIO MEDICO")) == set(pn.mismos_nombres("DMBUG"))
    assert pn.mismos_nombres("COOSALUD") == ["COOSALUD"]


@pytest.mark.parametrize(
    "nombre",
    [
        "DISPENSARIO MEDICO",
        "DMBUG",
        BUCARAMANGA,
        "U220311 - DIRECCION DE SANIDAD EJERCITO - DISPENSARIO MEDICO BUCARAMANG",
        "DIRECCION DE SANIDAD EJERCITO - DISPENSARIO MEDICO BUCARAMANGA",
        "440-DIGSA-DMBUG-2025",
    ],
)
def test_es_el_de_bucaramanga(nombre):
    assert pn.es_el_dmbug(nombre)


@pytest.mark.parametrize("nombre", OTROS + ["COOSALUD", "", "FAMISANAR EPS"])
def test_los_otros_no_son_el_de_bucaramanga(nombre):
    assert not pn.es_el_dmbug(nombre)


# ─── Donde el nombre se ve: el papel, el texto del dictamen, el Excel ───────
# La clave interna sigue siendo «DISPENSARIO MEDICO» (la base, la malla, las
# cláusulas y el anti-duplicado la usan tal cual); lo que lee la entidad dice
# el nombre completo.


@pytest.mark.parametrize("guardado", ["DISPENSARIO MEDICO", "DMBUG"])
def test_el_papel_dice_bucaramanga(guardado):
    from app.services.dictamen_pdf import entidad_para_el_papel

    assert entidad_para_el_papel(guardado) == BUCARAMANGA


def test_el_papel_de_las_demas_no_cambia():
    from app.services.dictamen_pdf import SIN_IDENTIFICAR, entidad_para_el_papel

    assert entidad_para_el_papel("COOSALUD") == "COOSALUD"
    assert entidad_para_el_papel("OTRA / SIN DEFINIR") == SIN_IDENTIFICAR


def test_interpuesta_por_dice_bucaramanga():
    from app.services.glosa_service import generar_texto_tarifa_match

    info = {
        "tarifa": {
            "codigo_cups": "890201",
            "descripcion": "CONSULTA",
            "contrato_numero": "440-DIGSA/DMBUG-2025",
            "modalidad": "EVENTO",
            "eps": "DISPENSARIO MEDICO",
        },
        "valor_pactado_calc": 50000,
        "valor_facturado": 50000,
        "eps": "DISPENSARIO MEDICO",
    }
    texto = generar_texto_tarifa_match("TA0201", 50000, info)
    assert f"INTERPUESTA POR {BUCARAMANGA} POR VALOR" in texto


def test_los_marcadores_de_entidad_dicen_bucaramanga():
    from app.services.glosa_service import _rellenar_placeholders

    assert _rellenar_placeholders("LA [ENTIDAD] OBJETA", eps="DISPENSARIO MEDICO") == (
        f"LA {BUCARAMANGA} OBJETA"
    )


def test_el_contrato_aplicable_dice_bucaramanga():
    from app.services.glosa_service import _parrafo_cobertura_soat

    assert BUCARAMANGA in _parrafo_cobertura_soat("DISPENSARIO MEDICO", con_certificado=False)


def test_la_ia_lee_el_nombre_completo():
    from app.services.glosa_ia_prompts import build_user_prompt

    prompt = build_user_prompt(
        texto_glosa="TA0201 DIFERENCIA EN EL VALOR",
        contexto_pdf="",
        codigo="TA0201",
        eps="DISPENSARIO MEDICO",
    )
    assert f"Entidad pagadora  : {BUCARAMANGA}" in prompt


# ─── La entidad que se lee en el texto: la clave, no la sigla ────────────────
# Antes, con el desplegable en OTRA y el texto «DISPENSARIO MEDICO…», el motor
# ponía «DMBUG»: así se guardaba y así salía impreso, y portal_de('DMBUG') da
# '' (la glosa no se encolaba para SIMED).


@pytest.mark.parametrize(
    "texto",
    [
        "DISPENSARIO MEDICO BUCARAMANGA · TA0201 DIFERENCIA",
        "DISPENSARIO MEDICO · FA0801 SIN SOPORTE",
        "DMBUG TA0201",
    ],
)
def test_el_texto_lleva_a_la_clave(texto):
    from app.services.glosa_ia_prompts import resolver_eps_efectiva
    from app.services.radicacion_eps import portal_de

    eps, corregida, _ = resolver_eps_efectiva("OTRA / SIN DEFINIR", texto)
    assert corregida
    assert eps == "DISPENSARIO MEDICO"
    assert portal_de(eps) == "SIMED"
    assert pn.nombre_visible(eps) == BUCARAMANGA


def test_el_desplegable_largo_no_es_una_contradiccion():
    from app.services.glosa_ia_prompts import resolver_eps_efectiva

    largo = "DIRECCION DE SANIDAD EJERCITO - DISPENSARIO MEDICO BUCARAMANGA"
    eps, corregida, alerta = resolver_eps_efectiva(largo, "DISPENSARIO MEDICO TA0201")
    assert (eps, corregida, alerta) == (largo, False, "")


def test_famisanar_con_texto_del_dispensario_se_sigue_corrigiendo():
    from app.services.glosa_ia_prompts import resolver_eps_efectiva

    eps, corregida, alerta = resolver_eps_efectiva("FAMISANAR EPS", "DISPENSARIO MEDICO FA0801")
    assert corregida and eps == "DISPENSARIO MEDICO" and alerta


# ─── El desplegable: el valor sigue siendo la clave; lo que se lee, el nombre ─


def test_la_pantalla_muestra_el_mismo_nombre():
    """El desplegable manda la clave (la que esperan la base y los contratos) y
    muestra el nombre completo. La tabla de la pantalla es una sola línea; esta
    prueba la amarra a la de Python para que no se separen."""
    from pathlib import Path

    html = Path("static/index.html").read_text(encoding="utf-8")
    assert f"var NOMBRE_VISIBLE_ENTIDAD = {{'DISPENSARIO MEDICO': '{BUCARAMANGA}'" in html
    assert "etiquetaEntidad(nombre)" in html


# ─── Paso 2: los otros dispensarios no reciben lo del de Bucaramanga ─────────
# Comprobado antes del cambio (lector del 27-10): a «DISPENSARIO MEDICO NIVEL II
# BOGOTA» y «DISPENSARIO MÉDICO BAHÍA MÁLAGA» la malla les daba el 440-DIGSA, el
# Excel la sigla DMBUG, y al de Bogotá el texto fijo de tarifas del DMBUG.

LOS_DE_BUCARAMANGA = [
    "DISPENSARIO MEDICO",
    BUCARAMANGA,
    "DIRECCION DE SANIDAD EJERCITO - DISPENSARIO MEDICO BUCARAMANGA",
    "U220311 - DIRECCION DE SANIDAD EJERCITO - DISPENSARIO MEDICO BUCARAMANG",
]


@pytest.mark.parametrize("nombre", OTROS)
def test_la_malla_no_les_da_el_contrato_del_dmbug(nombre):
    from app.services import malla_contractual as malla

    numeros = [c.numero for c in malla.contratos_de(nombre)]
    assert not any("DMBUG" in n for n in numeros), numeros


@pytest.mark.parametrize("nombre", LOS_DE_BUCARAMANGA)
def test_la_malla_si_se_lo_da_al_de_bucaramanga(nombre):
    from app.services import malla_contractual as malla

    numeros = [c.numero for c in malla.contratos_de(nombre)]
    assert any("DMBUG" in n for n in numeros), numeros


@pytest.mark.parametrize("nombre", OTROS)
def test_no_les_cae_el_texto_fijo_del_dmbug(nombre):
    from app.services.glosa_service import _es_dispensario_medico

    assert not _es_dispensario_medico(nombre)


@pytest.mark.parametrize("nombre", LOS_DE_BUCARAMANGA + ["DMBUG"])
def test_al_de_bucaramanga_si(nombre):
    from app.services.glosa_service import _es_dispensario_medico

    assert _es_dispensario_medico(nombre)


@pytest.mark.parametrize("nombre", OTROS)
def test_su_sigla_no_es_dmbug(nombre):
    from app.services.excel_radicable import _entidad_corta

    assert _entidad_corta(nombre) != "DMBUG"


@pytest.mark.parametrize("nombre", LOS_DE_BUCARAMANGA)
def test_la_sigla_del_de_bucaramanga(nombre):
    from app.services.excel_radicable import _entidad_corta

    assert _entidad_corta(nombre) == "DMBUG"


@pytest.mark.parametrize("nombre", OTROS)
def test_la_importacion_no_los_vuelve_el_dmbug(nombre):
    from app.api.routers.glosas import _normalizar_eps

    assert _normalizar_eps(nombre) != "DISPENSARIO MEDICO"


@pytest.mark.parametrize("nombre", LOS_DE_BUCARAMANGA)
def test_la_importacion_del_de_bucaramanga(nombre):
    from app.api.routers.glosas import _normalizar_eps

    assert _normalizar_eps(nombre) == "DISPENSARIO MEDICO"
