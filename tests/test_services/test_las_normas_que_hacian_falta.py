"""P-189 (G-73, 09-12-2026): el ámbito de las sentencias y las normas que hacían falta.

Yesid, el 09-12-2026: «R: de acuerdo con las 54»; lo propuesto era «Las carpetas se
quedan (funcionan); Claude verifica y carga las normas que hagan falta y corrige el
ámbito de las sentencias en un cambio aparte, con la batería».

1. El 24-08-2026 se verificaron las sentencias contra la relatoría de la Corte y se les
   corrigió el título, la regla y a qué aplican, pero once quedaron con el «ámbito»
   viejo: la T-385 de 2023 decía «Defensa de prestadores frente a EPS» y es un caso de
   nacionalidad de una niña. Ese dato le llega a la IA y a «las normas que más se citan».
2. De las 132 entradas de la lista retirada el 11-11, hacían falta las que el motor le
   pide citar a la IA y la biblioteca no tenía: el art. 29 de la Constitución y el
   art. 617 del Estatuto Tributario (texto de la Secretaría del Senado). Y la Res. 1043
   de 2006, que cita la plantilla CO-G08: derogada desde el 11-05-2013 (normograma de la
   Supersalud).
"""

from __future__ import annotations

import pytest

from app.services import normativa_completa as nc
from app.services.biblioteca_normas import buscar

ONCE = {
    "SENTENCIA T-024 DE 2009": "Custodia de un menor",
    "SENTENCIA T-744 DE 2009": "privada de la libertad",
    "SENTENCIA T-940 DE 2009": "Hemodiálisis sin contrato vigente",
    "SENTENCIA T-117 DE 2013": "providencia judicial",
    "SENTENCIA T-307 DE 2017": "Pensión de sobrevivientes",
    "SENTENCIA T-126 DE 2018": "violencia sexual",
    "SENTENCIA T-401 DE 1994": "Consentimiento idóneo",
    "SENTENCIA T-1198 DE 2003": "Continuidad del servicio",
    "SENTENCIA T-076 DE 2008": "Derecho al diagnóstico",
    "SENTENCIA SU-1023 DE 2001": "Mesadas pensionales",
    "SENTENCIA T-385 DE 2023": "Nacionalidad",
}
VIEJOS = (
    "Defensa de prestadores",
    "Glosas y mora",
    "Glosa parcial",
    "interrupción de tratamiento por glosa",
    "MIPRES y recobros",
    "Soportes de glosa",
    "contención mecánica",
    "Glosas dilatorias",
    "afiliación posterior al nacimiento",
    "UPC y compensación",
)


class TestElAmbitoDeLasSentencias:
    @pytest.mark.parametrize("clave, tema", ONCE.items())
    def test_dice_de_que_trata_la_sentencia(self, clave, tema):
        assert tema in nc.JURISPRUDENCIA[clave]["ambito"]

    def test_ninguna_conserva_el_ambito_viejo(self):
        for clave in ONCE:
            ambito = nc.JURISPRUDENCIA[clave]["ambito"]
            assert not any(v in ambito for v in VIEJOS), (clave, ambito)

    def test_la_materia_ajena_lo_dice(self):
        for clave, ficha in nc.JURISPRUDENCIA.items():
            # Las que no traen ámbito (la T-235 de 1998) no tienen qué contradecir.
            if ficha.get("ambito") and "materia ajena" in str(ficha.get("aplica_a")).lower():
                assert "materia ajena" in ficha["ambito"], clave


class TestLasNormasQueHacianFalta:
    def test_el_art_29_de_la_constitucion(self):
        f = nc._TODAS_LAS_NORMAS["CONSTITUCION POLITICA - ARTICULO 29"]
        assert f["vigente"] is True
        assert f["texto"].startswith(
            "El debido proceso se aplicará a toda clase de actuaciones judiciales y "
            "administrativas."
        )
        assert (
            "Es nula, de pleno derecho, la prueba obtenida con violación del debido "
            in (f["texto"])
        )
        assert "Concordancias" not in f["texto"]  # las notas de la página no se copian
        assert "09-12-2026" in f["verificada"] and "Senado" in f["verificada"]

    def test_el_art_617_del_estatuto_tributario(self):
        f = nc._TODAS_LAS_NORMAS["ESTATUTO TRIBUTARIO - ARTICULO 617"]
        assert f["vigente"] is True
        assert "a. Estar denominada expresamente como factura de venta." in f["texto"]
        assert "g. Valor total de la operación." in f["texto"]
        assert "09-12-2026" in f["verificada"]

    def test_la_res_1043_de_2006_esta_derogada(self):
        f = nc._TODAS_LAS_NORMAS["RESOLUCION 1043 DE 2006"]
        assert f["vigente"] is False
        assert "artículo 19 de la Resolución 1441 de 2013" in f["derogada_por"]
        assert f["derogada_desde"] == "2013-05-11"

    @pytest.mark.parametrize(
        "pregunta, clave",
        [
            ("debido proceso", "CONSTITUCION POLITICA - ARTICULO 29"),
            ("requisitos de la factura de venta", "ESTATUTO TRIBUTARIO - ARTICULO 617"),
            ("resolución 1043 de 2006", "RESOLUCION 1043 DE 2006"),
        ],
    )
    def test_la_biblioteca_las_encuentra(self, pregunta, clave):
        claves = [r["clave"] for r in buscar(pregunta)["resultados"]]
        assert claves and claves[0] == clave


class TestLaPlantillaQueCitaLaDerogada:
    def test_el_mapa_de_defensa_lo_marca(self):
        from app.services.mapa_de_defensa import MAPAS

        hallazgos = [
            h
            for familia in MAPAS.values()
            for h in familia.get("lo_que_hoy_dice_el_motor", [])
            if h["donde"] == {"plantilla": "CO-G08"}
        ]
        assert len(hallazgos) == 1 and hallazgos[0]["estado"] == "DEROGADA"
        assert "11-05-2013" in hallazgos[0]["que_falta"]
        assert "lo decide el auditor" in hallazgos[0]["que_falta"]

    def test_el_revisor_de_citas_la_frena_si_ya_no_regia(self):
        from app.services.citation_verifier import normas_que_ya_no_regian

        texto = "CONFORME A LA RESOLUCIÓN 1043 DE 2006, EL TRASLADO HACE PARTE DEL PLAN."
        assert [n for _, _, n in normas_que_ya_no_regian(texto, "2026-03-01")]
        # Antes de la derogatoria, la regía: no se marca.
        assert normas_que_ya_no_regian(texto, "2012-03-01") == []
