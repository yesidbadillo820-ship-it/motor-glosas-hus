"""El juego dorado no guarda al paciente (05-10-2026).

El juego dorado se versiona en el repositorio, así que el grabador
(`tools/grabar_caso_real.py`) reemplaza el nombre del paciente por una marca
antes de escribir. Pero solo lo buscaba en el rótulo de la pantalla,
«DEFENSA TÉCNICA: <nombre>», y ese rótulo casi nunca cae en la página del
escrito: tres papeles de la HUS0000549506 entraron con el nombre completo dentro
de la frase «…PRESTADO A LA PACIENTE <nombre>, …».

Ahora el nombre se toma del rótulo y de la frase, en el PDF entero, y se borra
de todo el texto: en otro orden, partido en dos renglones, con tildes o sin
ellas. También el número del documento de identidad. Lo que no es un nombre
(«PACIENTE CON DIAGNÓSTICO…», «CARGA DE LA PRUEBA») no se toca.

Los nombres de estas pruebas son inventados.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import grabar_caso_real as g  # noqa: E402

# Inventado a propósito: lleva tildes, apellido compuesto («DE LA HOZ») y una
# palabra que también es común en los escritos («PRUEBA»).
NOMBRE = "ANA LUCÍA DE LA HOZ PRUEBA"


def _sin_rastro(texto: str) -> bool:
    llano = texto.upper().translate(g._SIN_TILDE)
    return not re.search(r"\bLUCIA\b|\bHOZ\b|\bANA\s+LUCIA\b", llano)


def _pagina(cuerpo: str, n: int) -> str:
    return (
        "EMPRESA SOCIAL DEL ESTADO\n"
        f"Pág. {n} / 2\n"
        "FACTURA: HUS0000999999 RADICADO: —\n"
        "EPS / PAGADOR: EPS DE PRUEBA\n"
        f"CONCEPTO: {n} / 2 · CUPS: 890602\n"
        "CO0601 CONSULTA DE CONTROL $ 25.000 RE9901\n"
        "ESE HUS NO ACEPTA LA GLOSA. " + cuerpo + "\n"
        "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.\n"
    )


class TestLaFraseDelEscrito:
    def test_el_caso_del_05_10(self):
        """La frase tal como la escribió la IA, con el nombre partido en dos renglones."""
        t = (
            "EL SERVICIO DE JERINGA DESECHABLE 10 ML PRESTADO A LA PACIENTE ANA LUCÍA\n"
            "DE LA HOZ PRUEBA, DE ACUERDO CON LA CARGA DE LA PRUEBA QUE CORRESPONDE."
        )
        r = g._sin_paciente(t)
        assert "PRESTADO A LA PACIENTE <PACIENTE>, DE ACUERDO" in r
        assert _sin_rastro(r)
        assert "CARGA DE LA PRUEBA" in r, "una palabra suelta del nombre no se toca"

    def test_con_espacio_antes_de_la_coma(self):
        """Así venía en el tercer papel, el que se le escapó al primer arreglo."""
        r = g._sin_paciente("PRESTADO A LA PACIENTE ANA LUCÍA DE LA HOZ PRUEBA\n, CONFORME A")
        assert _sin_rastro(r) and "<PACIENTE>" in r

    def test_con_el_documento_detras(self):
        r = g._sin_paciente("LA PACIENTE ANA LUCÍA HOZ IDENTIFICADA CON C.C. 1.098.765.432 INGRESÓ")
        assert _sin_rastro(r)
        assert "1.098.765.432" not in r and "C.C. <DOCUMENTO>" in r

    @pytest.mark.parametrize(
        "frase",
        [
            "LA SEÑORA ANA LUCÍA DE LA HOZ PRUEBA, QUIEN",
            "EL USUARIO ANA LUCÍA HOZ PRUEBA (CONTRIBUTIVO)",
            "NOMBRE DEL PACIENTE: ANA LUCÍA HOZ PRUEBA.",
            "LA PACIENTE Ana Lucía De La Hoz Prueba, QUIEN",
        ],
    )
    def test_otras_formas_de_nombrarlo(self, frase):
        assert _sin_rastro(g._sin_paciente(frase))


class TestElRotuloDeLaPantalla:
    def test_sigue_saliendo(self):
        r = g._sin_paciente(f"N/A DEFENSA TÉCNICA: {NOMBRE}$ 0.00 RE9901")
        assert r == "N/A DEFENSA TÉCNICA: <PACIENTE>$ 0.00 RE9901"

    def test_y_lo_borra_tambien_del_resto_del_texto(self):
        r = g._sin_paciente(
            f"N/A DEFENSA TÉCNICA: {NOMBRE}$ 0.00 RE9901\n"
            "LOS SERVICIOS DE HOZ PRUEBA ANA LUCIA EN URGENCIAS"
        )
        assert _sin_rastro(r)
        assert "LOS SERVICIOS DE <PACIENTE> EN URGENCIAS" in r


class TestElPdfEntero:
    def test_el_nombre_visto_en_una_pagina_se_borra_en_la_otra(self):
        """La frase cae en la página 1 y la otra mención —sin «PACIENTE»
        delante, en otro orden y sin tildes— en la página 2."""
        pdf = _pagina(f"EL SERVICIO PRESTADO A LA PACIENTE {NOMBRE}, CONFORME AL CONTRATO.", 1)
        pdf += _pagina("LA ATENCIÓN DE HOZ PRUEBA ANA LUCIA CONSTA EN LA HISTORIA CLÍNICA.", 2)
        escritos = g.partir_en_escritos(pdf)
        assert len(escritos) == 2
        for e in escritos:
            assert _sin_rastro(e["texto"]), e["concepto"]
        assert "LA ATENCIÓN DE <PACIENTE> CONSTA" in escritos[1]["texto"]

    def test_lo_demas_del_papel_queda_igual(self):
        pdf = _pagina(f"PRESTADO A LA PACIENTE {NOMBRE}, CONFORME AL CONTRATO.", 1)
        (e,) = g.partir_en_escritos(pdf)
        assert e["factura"] == "HUS0000999999" and e["codigo_glosa"] == "CO0601"
        assert e["valor_objetado"] == "$ 25.000" and e["codigo_respuesta"] == "RE9901"
        assert "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA." in e["texto"]


class TestLoQueNoEsUnNombreNoSeToca:
    @pytest.mark.parametrize(
        "frase",
        [
            "PACIENTE CON DIAGNÓSTICO DE SEPSIS, REQUIRIÓ",
            "PACIENTE EN UCI, CON SOPORTE",
            "PACIENTE DE 45 AÑOS, CON",
            "PACIENTE HOSPITALIZADA, SIN",
            "PACIENTE CRÍTICAMENTE ENFERMO, QUE",
            "USUARIO DE LA ENTIDAD, SEGÚN",
            "AFILIADO AL RÉGIMEN SUBSIDIADO, CONFORME",
            "BENEFICIARIO DEL PLAN DE BENEFICIOS, SEGÚN",
            "EL DOCUMENTO FEV_900006037_HUS549506.PDF ACOMPAÑA LA FACTURA",
            "NIT 900.006.037-4 · Carrera 33 No. 28-126",
            "Elaboró: YESID PEREZ Confirmó: YESID PEREZ",
        ],
    )
    def test_queda_igual(self, frase):
        assert g._sin_paciente(frase) == frase

    def test_dos_veces_da_lo_mismo(self):
        una = g._sin_paciente(f"PRESTADO A LA PACIENTE {NOMBRE}, CON C.C. 63.123.456.")
        assert g._sin_paciente(una) == una


class TestElJuegoDorado:
    def test_ningun_papel_lleva_un_nombre_en_la_frase(self):
        """Lo que el grabador quita hoy tampoco puede estar en lo ya grabado."""
        juego = json.loads((RAIZ / "tests" / "golden" / "casos_glosas.json").read_text("utf-8"))
        for p in juego.get("papeles_reales", []):
            texto = p.get("texto", "")
            m = g._NOMBRE_EN_LA_FRASE.search(texto)
            assert not m, f"{p['id']}: hay un nombre de paciente después de «{m.group(0)[:12]}…»"
            assert not g._DOCUMENTO.search(texto), f"{p['id']}: hay un documento de identidad"


class TestCuandoNoSeSabeQuienEs:
    """26-10-2026 (GL-6763). El rótulo decía «DEFENSA TÉCNICA: PACIENTE NO
    IDENTIFICADO EN LOS SOPORTES», y el grabador tomaba esas palabras como el
    nombre: borraba «EN LOS SOPORTES» y «NO IDENTIFICADO» de todo el escrito."""

    def test_el_relleno_no_es_un_nombre(self):
        t = (
            "DEFENSA TÉCNICA: PACIENTE NO IDENTIFICADO EN LOS SOPORTES\n"
            "ESE HUS NO ACEPTA LA GLOSA: LO FACTURADO CONSTA EN LOS SOPORTES Y NO "
            "IDENTIFICADO NINGÚN DEFECTO, SE SOLICITA EL LEVANTAMIENTO."
        )
        limpio = g._sin_paciente(t)
        assert "CONSTA EN LOS SOPORTES Y NO IDENTIFICADO NINGÚN DEFECTO" in limpio
        assert g._palabras_del_nombre(t) == set()
