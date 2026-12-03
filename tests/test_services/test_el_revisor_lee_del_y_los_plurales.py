"""El revisor de citas lee «del 2008», «No. 3047» y las enumeraciones en plural (03-12-2026).

LO QUE PASABA. El revisor (`citation_verifier.verificar_citas`) es el freno contra las
normas inventadas: la que no existe deja el escrito NO LISTO. Pero solo contaba como cita
la forma «Resolución 3047 **de** 2008». El 25-11-2026 se vio, y se dejó anotado sin
tocar, que no leía:
- «Resolución 3047 **del** 2008», con «del»;
- el plural «las Resoluciones 4331 de 2012 y 3047 de 2008».

Al escribir estas pruebas apareció un tercero, el más corriente de todos: «Resolución
**No.** 3047 de 2008» (y «Nro.», «Núm.», «Número»). Solo se leían «N°», «Nº», «No» y «N.».

Escrita de cualquiera de esas maneras, una norma inventada («Resolución No. 9999 del
2031») salía con el sello «citas verificadas · 0 hallazgos», y un artículo que no existe
(«el artículo 999 de la Ley 1438 del 2011») también. El filtro de las cláusulas con normas
derogadas (`normas_que_ya_no_regian`) heredaba el hueco.

LA REGLA QUE QUEDA. Lo que el revisor encuentra en un escrito con «de» lo encuentra igual
con «del» o con «No.»: `TestLoMismoEscritoDeOtraManera` lo comprueba en cada una de sus
revisiones (la norma, el artículo y lo que se le atribuye).

LO QUE NO SE TOCÓ. «Circular Externa 048 de 2025» sigue sin leerse: el motor mismo la
nombra (es la fuente de la UVB de 2026) y el catálogo no la tiene; leerla hoy pondría un
aviso en cada escrito de tarifa SOAT. Va con la ficha de esa circular, en el plan de
normativa.
"""

from __future__ import annotations

import re
from datetime import date

import pytest

from app.services import citation_verifier as cv
from app.services import normativa, veredicto_guardado


def revisar(texto: str) -> dict:
    return cv.verificar_citas(texto)


def problemas(texto: str) -> list[tuple[str, str]]:
    return [(i["tipo"], i["cita"]) for i in revisar(texto)["issues"]]


# ─── «del» ────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "escrita, leida",
    [
        ("LA RESOLUCION 9999 DEL 2031", "Resolución 9999 de 2031"),
        ("LA RESOLUCIÓN No. 9999 DEL 2031", "Resolución 9999 de 2031"),
        ("EL DECRETO 9999 DEL 2031", "Decreto 9999 de 2031"),
        ("LA LEY 9999 DEL 2031", "Ley 9999 de 2031"),
        ("EL ACUERDO 9999 DEL 2031", "Acuerdo 9999 de 2031"),
        ("LA CIRCULAR 999 DEL 2031", "Circular 999 de 2031"),
    ],
)
def test_una_norma_inventada_con_del_ya_no_pasa(escrita, leida):
    texto = f"CONFORME A {escrita}, PROCEDE EL PAGO DE LO FACTURADO."
    r = revisar(texto)
    assert r["total_citas"] == 1
    assert ("NORMA_INEXISTENTE", leida) in problemas(texto)
    assert r["tiene_problemas_graves"] is True


def test_una_norma_buena_con_del_se_cuenta_y_pasa():
    r = revisar("SEGUN LA LEY 1438 DEL 2011 Y EL DECRETO 780 DEL 2016, PROCEDE EL PAGO.")
    assert (r["total_citas"], r["ok"], r["issues"]) == (2, 2, [])


def test_con_del_dice_lo_mismo_que_con_de():
    con_de = revisar("SEGUN LA RESOLUCION 3047 DE 2008, LA ENTIDAD DEBE RESPONDER.")
    con_del = revisar("SEGUN LA RESOLUCION 3047 DEL 2008, LA ENTIDAD DEBE RESPONDER.")
    assert con_de["total_citas"] == con_del["total_citas"] == 1
    assert [i["tipo"] for i in con_de["issues"]] == [i["tipo"] for i in con_del["issues"]]


@pytest.mark.parametrize(
    "texto",
    [
        # Así nombra el motor la resolución de la UVB (`uvb.FUENTE_UVB_POR_VIGENCIA`).
        "RESOLUCIÓN 3488 DEL 31-12-2025 DEL MINISTERIO DE HACIENDA, UVB 2026.",
        "RESOLUCIÓN 3914 DEL 17-12-2024 DEL MINISTERIO DE HACIENDA, UVB 2025.",
        "RES. 3488 DEL 31-12-2025 DEL MINISTERIO DE HACIENDA.",
    ],
)
def test_la_fecha_de_la_resolucion_no_se_lee_como_su_anio(texto):
    """«DEL 31-12-2025» es el día en que se expidió: no es una resolución del año 31."""
    assert revisar(texto)["total_citas"] == 0


# ─── «No.», «Nro.», «Núm.», «Número» ──────────────────────────────────────


@pytest.mark.parametrize(
    "antes_del_numero",
    ["No.", "NO.", "No", "N°", "Nº", "N.º", "N.", "Nro.", "NRO", "Núm.", "NÚMERO", "NUMERO"],
)
@pytest.mark.parametrize(
    "norma, leida",
    [
        ("LA RESOLUCIÓN", "Resolución 9999 de 2031"),
        ("EL DECRETO", "Decreto 9999 de 2031"),
        ("LA LEY", "Ley 9999 de 2031"),
        ("EL ACUERDO", "Acuerdo 9999 de 2031"),
        ("LA CIRCULAR", "Circular 9999 de 2031"),
    ],
)
def test_la_inventada_no_pasa_por_llevar_no_delante(norma, leida, antes_del_numero):
    texto = f"CONFORME A {norma} {antes_del_numero} 9999 DE 2031, PROCEDE EL PAGO."
    assert problemas(texto) == [("NORMA_INEXISTENTE", leida)], texto


def test_la_buena_con_no_delante_se_cuenta_y_pasa():
    r = revisar("SEGUN LA LEY No. 1438 DE 2011 Y EL DECRETO NÚMERO 780 DEL 2016, PROCEDE.")
    assert (r["total_citas"], r["ok"], r["issues"]) == (2, 2, [])


# ─── el artículo de una norma escrita así ─────────────────────────────────


@pytest.mark.parametrize(
    "texto",
    [
        "SEGUN EL ARTICULO 999 DE LA LEY 1438 DEL 2011, PROCEDE EL PAGO.",
        "SEGUN EL ARTICULO 999 DE LA LEY No. 1438 DE 2011, PROCEDE EL PAGO.",
        "SEGUN LA LEY 1438 DEL 2011, ARTICULO 999, PROCEDE EL PAGO.",
        "SEGUN LA LEY No. 1438 DEL 2011, ARTICULO 999, PROCEDE EL PAGO.",
    ],
)
def test_el_articulo_que_no_existe_ya_no_pasa(texto):
    """La Ley 1438 de 2011 termina en el artículo 145 (dato oficial del catálogo)."""
    assert ("ARTICULO_INEXISTENTE_COMO_SUSTENTO", "Art. 999 LEY 1438/2011") in problemas(texto)
    assert revisar(texto)["tiene_problemas_graves"] is True
    # Y el dato que se le da a la IA antes de escribir.
    (hallado,) = cv.articulos_que_no_existen(texto)
    assert (hallado["articulo"], hallado["norma"], hallado["ultimo"]) == (
        "999",
        "LEY 1438 DE 2011",
        145,
    )


def test_el_articulo_no_se_cuelga_de_una_fecha():
    """«DEL 31-12-2025» no es el año: el artículo no queda atado a una resolución del año 31."""
    texto = "EL ARTÍCULO 1 DE LA RESOLUCIÓN 3488 DEL 31-12-2025 FIJA LA UVB DE 2026."
    assert [c for c in cv._citas_de_articulo(texto) if c[1]] == []


# ─── la regla: lo mismo, escrito de otra manera ───────────────────────────

# Con «de», cada una enciende hoy una revisión distinta del revisor. Salen de las baterías
# (GL-190, GL-2694, L001 de la sexta corrida, N09-C) y de las pruebas de arriba.
ESCRITAS_CON_DE = [
    "CONFORME A LA RESOLUCIÓN 9999 DE 2031, PROCEDE EL PAGO.",
    "SEGUN EL ARTICULO 999 DE LA LEY 1438 DE 2011, PROCEDE EL PAGO.",
    "SEGUN LA LEY 1438 DE 2011, ARTICULO 999, PROCEDE EL PAGO.",
    "SE RESPONDE CONFORME AL ARTÍCULO 57 DE LA LEY 1438 DE 2011, QUE ESTABLECE QUE LAS "
    "DECISIONES DE FACTURACIÓN SON DEFINITIVAS Y NO ADMITEN RECURSO ALGUNO.",
    "LA LEY 1438 DE 2011, EN SU ARTÍCULO 57, ESTABLECE QUE CORRESPONDE A LA IPS DEMOSTRAR "
    "LA EXISTENCIA DE DOS ATENCIONES DISTINTAS.",
    "EN VIRTUD DE LA LEY 1438 DE 2011, EL ARTÍCULO 57 ESTABLECE QUE CORRESPONDE A LA IPS "
    "DEMOSTRAR LA EXISTENCIA DE DOS ATENCIONES DISTINTAS.",
    "LA LEY 1438 DE 2011, ARTICULO 56, DISPONE QUE LA ENTIDAD NO PODRA EXIGIR SOPORTES "
    "ADICIONALES A LOS DEL MANUAL UNICO.",
    "EL DECRETO 4747 DE 2007 ARTÍCULO 22, QUE PROHÍBE A LAS ENTIDADES EXIGIR SOPORTES "
    "ADICIONALES, RESPALDA LA FACTURA.",
    "DE CONFORMIDAD CON EL ARTÍCULO 57 DE LA LEY 1438 DE 2011, CORRESPONDE A LA ENTIDAD LA "
    "CARGA DE LA PRUEBA.",
    # Las que pasan limpias también tienen que seguir pasando limpias.
    "LA LEY 1438 DE 2011, EL ARTÍCULO 57 ESTABLECE QUE LAS ENTIDADES RESPONSABLES DEL PAGO "
    "DEBEN NOTIFICAR LAS GLOSAS DENTRO DE LOS VEINTE DÍAS HÁBILES SIGUIENTES.",
    "SEGUN LA LEY 1438 DE 2011 Y EL DECRETO 780 DE 2016, PROCEDE EL PAGO.",
    # Derogadas el día de la atención (GL-4917).
    "SEGUN LA RESOLUCION 3047 DE 2008, LA ENTIDAD DEBE RESPONDER.",
    "LA COBERTURA ES LA DE LA RESOLUCIÓN 2641 DE 2024.",
]


def _con_del(texto: str) -> str:
    return re.sub(r"(\d{1,5}) DE (\d{4})", r"\1 DEL \2", texto)


def _con_no(texto: str) -> str:
    return re.sub(r"\b(LEY|DECRETO|RESOLUCI[ÓO]N) (\d)", r"\1 No. \2", texto)


def _con_numero(texto: str) -> str:
    return re.sub(r"\b(LEY|DECRETO|RESOLUCI[ÓO]N) (\d)", r"\1 NÚMERO \2", texto)


def _lo_que_encuentra(texto: str) -> tuple:
    r = cv.verificar_citas(texto, primer_dia_del_servicio="2026-07-31")
    return (
        r["total_citas"],
        r["ok"],
        sorted((i["tipo"], i["severidad"], i["cita"]) for i in r["issues"]),
    )


class TestLoMismoEscritoDeOtraManera:
    @pytest.mark.parametrize("escrita", ESCRITAS_CON_DE)
    @pytest.mark.parametrize(
        "de_otra_manera",
        [_con_del, _con_no, _con_numero, lambda t: _con_no(_con_del(t))],
        ids=["del", "No.", "Número", "No. y del"],
    )
    def test_el_revisor_encuentra_lo_mismo(self, escrita, de_otra_manera):
        otra = de_otra_manera(escrita)
        assert otra != escrita
        assert _lo_que_encuentra(otra) == _lo_que_encuentra(escrita), otra

    def test_las_frases_de_la_prueba_encienden_cada_revision(self):
        """Si un día dejan de encenderlas, la prueba de arriba no estaría comparando nada."""
        tipos = {t for f in ESCRITAS_CON_DE for t, _s, _c in _lo_que_encuentra(f)[2]}
        assert {
            "NORMA_INEXISTENTE",
            "ARTICULO_INEXISTENTE_COMO_SUSTENTO",
            "ATRIBUCION_FALSA",
            "NORMA_DEROGADA",
        } <= tipos


# ─── las enumeraciones en plural ──────────────────────────────────────────


def test_cada_norma_de_la_lista_se_cuenta():
    r = revisar("SEGUN LAS LEYES 100 DE 1993, 1122 DE 2007 Y 1438 DE 2011, PROCEDE EL PAGO.")
    assert (r["total_citas"], r["ok"], r["issues"]) == (3, 3, [])


def test_las_inventadas_de_una_lista_ya_no_pasan():
    texto = "CONFORME A LAS RESOLUCIONES 9999 DE 2031 Y 8888 DEL 2030, PROCEDE EL PAGO."
    assert problemas(texto) == [
        ("NORMA_INEXISTENTE", "Resolución 9999 de 2031"),
        ("NORMA_INEXISTENTE", "Resolución 8888 de 2030"),
    ]


def test_en_la_lista_la_buena_pasa_y_la_inventada_no():
    texto = "SEGUN LOS DECRETOS 9999 DE 2031 Y 780 DE 2016, PROCEDE EL PAGO."
    r = revisar(texto)
    assert (r["total_citas"], r["ok"]) == (2, 1)
    assert problemas(texto) == [("NORMA_INEXISTENTE", "Decreto 9999 de 2031")]


@pytest.mark.parametrize(
    "plural, leida",
    [
        ("LOS ACUERDOS 9999 DE 2031 Y 9998 DE 2031", "Acuerdo 9999 de 2031"),
        ("LAS CIRCULARES 999 DE 2031 Y 998 DE 2031", "Circular 999 de 2031"),
    ],
)
def test_los_otros_plurales_tambien(plural, leida):
    assert ("NORMA_INEXISTENTE", leida) in problemas(f"SEGUN {plural}, PROCEDE EL PAGO.")


@pytest.mark.parametrize("numeros", ["Nos.", "NOS", "NROS.", "NÚMEROS", "NUMEROS", "NÚMS."])
def test_la_lista_con_nos_delante(numeros):
    texto = f"CONFORME A LAS RESOLUCIONES {numeros} 9999 DE 2031 Y 8888 DE 2030, PROCEDE."
    assert problemas(texto) == [
        ("NORMA_INEXISTENTE", "Resolución 9999 de 2031"),
        ("NORMA_INEXISTENTE", "Resolución 8888 de 2030"),
    ]


def test_cada_una_de_la_lista_con_su_no():
    texto = "CONFORME A LAS RESOLUCIONES No. 9999 DE 2031 Y No. 8888 DE 2030, PROCEDE."
    assert [c for _t, c in problemas(texto)] == [
        "Resolución 9999 de 2031",
        "Resolución 8888 de 2030",
    ]


def test_la_lista_termina_donde_empieza_otra_clase_de_norma():
    """«…Y EL DECRETO 780 DE 2016» lo lee el patrón del decreto: no se cuenta dos veces."""
    r = revisar("SEGUN LAS LEYES 100 DE 1993 Y 1438 DE 2011 Y EL DECRETO 780 DE 2016, PROCEDE.")
    assert (r["total_citas"], r["ok"], r["issues"]) == (3, 3, [])


def test_los_decretos_leyes_no_son_leyes():
    """Como en singular («DECRETO-LEY 1795 DE 2000»): no se inventa la «Ley 1295 de 1994»."""
    citas = [
        c for _, c in problemas("SEGUN LOS DECRETOS LEYES 1295 DE 1994 Y 1795 DE 2000, PROCEDE.")
    ]
    assert not [c for c in citas if c.startswith("Ley ")]


def test_cada_norma_de_la_lista_dice_donde_esta():
    texto = "CONFORME A LAS RESOLUCIONES 4331 DE 2012 Y 3047 DEL 2008, PROCEDE."
    plural = next(
        p
        for p, tipo in cv._PATRONES_DE_NORMA
        if tipo == "Resolución" and p is not cv.PAT_RESOLUCION
    )
    halladas = list(plural.finditer(texto))
    assert [texto[m.start() : m.end()] for m in halladas] == ["4331 DE 2012", "3047 DEL 2008"]
    assert [m.groups() for m in halladas] == [("4331", "2012"), ("3047", "2008")]
    assert plural.search(texto).groups() == ("4331", "2012")
    assert plural.search("NO HAY NORMAS AQUI") is None


def test_el_singular_no_se_cuenta_dos_veces():
    assert revisar("SEGUN LA LEY 1438 DE 2011, PROCEDE EL PAGO.")["total_citas"] == 1


# ─── lo que heredaba el hueco ─────────────────────────────────────────────


@pytest.mark.parametrize(
    "texto",
    [
        "LA COBERTURA ES LA DE LA RESOLUCIÓN 2641 DEL 2024.",
        "LA COBERTURA ES LA DE LAS RESOLUCIONES 2641 DE 2024 Y 2765 DE 2025.",
    ],
)
def test_la_norma_derogada_se_encuentra_escrita_de_las_dos_maneras(texto):
    """La Res. 2641 de 2024 se derogó el 1-1-2026 (GL-4917): antes de armar el prompt hay
    que saber que una cláusula que la nombra no se puede citar entre comillas."""
    halladas = cv.normas_que_ya_no_regian(texto, date(2026, 7, 31))
    assert [nombre for _, _, nombre in halladas] == ["Resolución 2641 de 2024"]
    inicio, fin, _ = halladas[0]
    assert texto[inicio:fin].startswith("2641") or "2641" in texto[inicio:fin]


def test_el_sello_sabe_que_un_escrito_con_normas_en_plural_cita_normas():
    escrito = "<p>SEGUN LAS LEYES 100 DE 1993 Y 1438 DE 2011, PROCEDE EL PAGO.</p>"
    assert veredicto_guardado._cita_norma_o_clausula(escrito) is True
    assert veredicto_guardado._cita_norma_o_clausula("<p>PROCEDE EL PAGO.</p>") is False


def test_las_etiquetas_de_la_ficha_leen_del():
    assert normativa.extraer_citas("SEGUN LA LEY 1438 DEL 2011 Y EL DECRETO 4747 DE 2007.") == [
        "LEY 1438/2011",
        "DECRETO 4747/2007",
    ]


# ─── lo que se dejó como estaba ───────────────────────────────────────────


def test_la_circular_externa_sigue_sin_leerse_hasta_que_tenga_su_ficha():
    """Si esto cambia, la «Circular Externa 048 de 2025» debe estar ya en el catálogo: el
    motor la nombra en cada escrito de tarifa SOAT de 2026 (`uvb.py`)."""
    from app.services.normativa_completa import _TODAS_LAS_NORMAS as normas

    assert revisar("SEGUN LA CIRCULAR EXTERNA 048 DE 2025, PROCEDE.")["total_citas"] == 0
    assert cv._buscar_clave_norma("cir", "048", "2025", normas) is None
