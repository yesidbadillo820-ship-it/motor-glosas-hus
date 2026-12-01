"""El grabador lee el papel radicable de hoy, una hoja por concepto (01-12-2026).

Caso real: HUS0000577180 (SALUD MIA). Desde el 23-11 (MG-27, PN-82) el papel radicable
lleva una portada con una fila por concepto y una hoja por concepto que arranca con
«RESPUESTA A GLOSA / OBJECIÓN». El grabador (`tools/grabar_caso_real.py`) solo conocía
el consolidado de septiembre («EMPRESA SOCIAL DEL ESTADO», «CONCEPTO: n / m · CUPS:»), y
con este PDF sacó un solo escrito sin factura, sin código y sin CUPS:
`real_SIN_FACTURA_SINCOD_SINCUPS`. Desde el 23-11 ningún papel real se podía grabar bien.

Peor: en este papel el nombre del paciente va en su propio renglón, «Paciente <nombre>»,
y el grabador no lo veía. Habría entrado al repositorio.

Los nombres y las facturas de estas pruebas son inventados.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import grabar_caso_real as g  # noqa: E402

from tests.golden import evaluador  # noqa: E402

NOMBRE = "ANA LUCÍA DE LA HOZ PRUEBA"

PORTADA = (
    "ESE HOSPITAL UNIVERSITARIO DE SANTANDER\n"
    "NIT 900.006.037-4 · Bucaramanga, Santander\n"
    "RESPUESTA CONSOLIDADA A GLOSAS\n"
    "N° Factura HUS0000999997\n"
    "# Código Objetado Aceptado No aceptado Respuesta Consecutivo\n"
    "1 FA0101 $ 438.400 $ 0 $ 438.400 RE9901 GL-90001\n"
    "2 CL0701 $ 25.880 $ 12.940 $ 12.940 RE9801 GL-90002\n"
    "TOTAL $ 464.280 $ 12.940 $ 451.340\n"
)
# Las tablas de las hojas salen así de pdfplumber: con las columnas revueltas.
TABLA_FA = (
    "INTERNACION ADULTOS\n"
    "FA0101 — Estancia u\n"
    "observación de urgencias: el RE9901 — GLOSA NO\n"
    "cargo relacionado/justificado en ACEPTADA - SUBSANADA $ 438.400 $ 0\n"
    "(CUPS 129A02; CÓDIGO\n"
    "PROPIO DEL HUS\n"
    "129A02H)"
)
TABLA_CL = (
    "HEPARINA DE BAJO\n"
    "RE9801 — GLOSA\n"
    "CL0701 — Medicamentos o PESO MOLECULAR\n"
    "ACEPTADA Y SUBSANADA $ 25.880 $ 12.940\n"
    "APME no son pertinentes. ENOXAPARINA AMP X"
)
# Como en el caso real, el escrito no nombra a la paciente («LA PACIENTE INGRESÓ…»): el
# nombre solo va en el renglón «Paciente», que es justo lo que el grabador no veía.
DEFENSA = (
    "ESE HUS NO ACEPTA LA GLOSA FA0101 POR CONCEPTO DE ESTANCIA, CUPS 129A02H. LA PACIENTE "
    "INGRESÓ EL 8 DE OCTUBRE Y PERMANECIÓ TRES DÍAS. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
LA_DE_LA_MEDICA = (
    "ESE HUS ACEPTA GLOSA $ 12.940 DEL MEDICAMENTO: LA ORDEN MÉDICA INDICA UNA AMPOLLA DIARIA."
)


def _hoja(consecutivo: str, tabla: str, escrito: str) -> str:
    return (
        "ESE HOSPITAL UNIVERSITARIO DE SANTANDER\n"
        "NIT 900.006.037-4 · Bucaramanga, Santander\n"
        "RESPUESTA A GLOSA / OBJECIÓN\n"
        "Bucaramanga, 1 de diciembre de 2026\n"
        "Entidad EPS DE PRUEBA CONTRIBUTIVO\n"
        "Factura HUS0000999997\n"
        f"Paciente {NOMBRE}\n"
        "N° Radicado GI-33-0000-2026\n"
        f"Consecutivo {consecutivo}\n"
        "Valor Valor\n"
        "Concepto de la objeción Concepto de la respuesta Servicio\n"
        "objetado aceptado\n"
        f"{tabla}\n"
        "RESPUESTA DEL HOSPITAL\n"
        f"{escrito}\n"
        "FUNDAMENTO NORMATIVO\n"
        "1. RESOLUCIÓN 2284/2023\n"
        "RELACIÓN DE SOPORTES APORTADOS\n"
        "Firma y sello — ESE HUS Fecha de radicación ante la entidad\n"
    )


PDF = PORTADA + _hoja("GL-90001", TABLA_FA, DEFENSA) + _hoja("GL-90002", TABLA_CL, LA_DE_LA_MEDICA)


def _sin_rastro(texto: str) -> bool:
    llano = texto.upper().translate(g._SIN_TILDE)
    return not re.search(r"\bLUCIA\b|\bHOZ\b", llano)


class TestElPapelDeHoy:
    def test_saca_una_hoja_por_concepto_con_lo_de_la_portada(self):
        es = g.partir_en_escritos(PDF)
        assert [e["concepto"] for e in es] == [1, 2]
        assert [e["codigo_glosa"] for e in es] == ["FA0101", "CL0701"]
        assert [e["valor_objetado"] for e in es] == ["$ 438.400", "$ 25.880"]
        assert [e["codigo_respuesta"] for e in es] == ["RE9901", "RE9801"]
        assert [e["consecutivo"] for e in es] == ["GL-90001", "GL-90002"]
        assert {e["factura"] for e in es} == {"HUS0000999997"}
        assert {e["eps"] for e in es} == {"EPS DE PRUEBA CONTRIBUTIVO"}
        assert [e["cups"] for e in es] == ["129A02", ""]

    def test_el_nombre_del_renglon_no_queda_en_ninguna_parte(self):
        for e in g.partir_en_escritos(PDF):
            assert "Paciente <PACIENTE>" in e["texto"]
            assert _sin_rastro(e["texto"]), e["texto"]

    def test_si_el_escrito_tambien_lo_nombra_se_borra_igual(self):
        escrito = DEFENSA.replace("LA PACIENTE INGRESÓ", f"LA PACIENTE {NOMBRE}, INGRESÓ")
        (e,) = g.partir_en_escritos(_hoja("GL-90001", TABLA_FA, escrito))
        assert _sin_rastro(e["texto"]), e["texto"]

    def test_sin_portada_lo_saca_de_la_hoja(self):
        (e,) = g.partir_en_escritos(_hoja("GL-90002", TABLA_CL, LA_DE_LA_MEDICA))
        assert e["concepto"] is None
        assert e["codigo_glosa"] == "CL0701", "el código de la respuesta no es el de la glosa"
        assert e["codigo_respuesta"] == "RE9801"
        assert e["valor_objetado"] == "$ 25.880"

    def test_el_cups_de_la_tabla_revuelta(self):
        """En el SO0801 de la 577180, lo que seguía a «(CUPS» era otra columna."""
        tabla = (
            "GLUCOMETRIA GLUCOSA\n"
            "SO0801 — Soportes de apoyo RE9901 — GLOSA NO\n"
            "diagnóstico (CUPS\n"
            "ACEPTADA - SUBSANADA $ 23.500 $ 0"
        )
        escrito = (
            "ESE HUS NO ACEPTA LA GLOSA SO0801 DEL SERVICIO GLUCOMETRIA, CUPS 903883H. SE "
            "SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        (e,) = g.partir_en_escritos(_hoja("GL-90003", tabla, escrito))
        assert e["cups"] == "903883H"

    def test_la_hoja_sin_escrito_no_se_guarda(self):
        assert g.partir_en_escritos(PORTADA + _hoja("GL-90001", TABLA_FA, "SIN ESCRITO.")) == []


class TestElPapelDeSeptiembre:
    def test_se_sigue_leyendo_igual(self):
        viejo = (
            "EMPRESA SOCIAL DEL ESTADO\n"
            "FACTURA: HUS0000999999 RADICADO: —\n"
            "EPS / PAGADOR: EPS DE PRUEBA\n"
            "CONCEPTO: 1 / 1 · CUPS: 890602\n"
            "CO0601 CONSULTA DE CONTROL $ 25.000 RE9901\n"
            "ESE HUS NO ACEPTA LA GLOSA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.\n"
        )
        (e,) = g.partir_en_escritos(viejo)
        assert (e["factura"], e["codigo_glosa"], e["cups"], e["codigo_respuesta"]) == (
            "HUS0000999999",
            "CO0601",
            "890602",
            "RE9901",
        )


class TestLosDefectosDeUnPapelQueAcepta:
    def _papel(self, **mas) -> dict:
        base = {
            "codigo_glosa": "CL0701",
            "codigo_respuesta": "RE9801",
            "valor_objetado": "$ 25.880",
            "eps": "EPS DE PRUEBA",
            "texto": LA_DE_LA_MEDICA,
        }
        return {**base, **mas}

    def test_la_de_la_medica_no_tiene_defectos(self):
        assert g.defectos_del_papel(self._papel()) == []

    def test_aceptar_fuera_de_una_cl_queda_declarado(self):
        assert g.defectos_del_papel(self._papel(codigo_glosa="TA0201")) == [
            "acepta_solo_en_pertinencia"
        ]

    def test_la_defensa_sin_levantamiento_sigue_declarada(self):
        malos = g.defectos_del_papel(
            self._papel(
                codigo_glosa="FA0101", codigo_respuesta="RE9901", texto="ESE HUS NO ACEPTA."
            )
        )
        assert malos == ["pide_el_levantamiento"]

    def test_los_codigos_que_aceptan_son_los_mismos_del_juego_dorado(self):
        assert g._CODIGOS_QUE_ACEPTAN == evaluador._CODIGOS_QUE_ACEPTAN


class TestElCasoReal:
    """La HUS0000577180, grabada con este grabador el 01-12-2026."""

    def _papeles(self) -> dict:
        juego = json.loads((RAIZ / "tests" / "golden" / "casos_glosas.json").read_text("utf-8"))
        return {p["id"]: p for p in juego["papeles_reales"] if p["id"].startswith("real_577180_")}

    def test_estan_las_cinco_hojas(self):
        assert sorted(self._papeles()) == [
            "real_577180_c01_FA0101_129A02",
            "real_577180_c02_SO5801_662201",
            "real_577180_c03_FA0802_898201",
            "real_577180_c04_SO0801_903883H",
            "real_577180_c05_CL0701_SINCUPS",
        ]

    def test_la_de_la_medica_va_con_lo_que_acepta(self):
        cl = self._papeles()["real_577180_c05_CL0701_SINCUPS"]
        assert cl["codigo_respuesta"] == "RE9801"
        assert "ESE HUS ACEPTA GLOSA $ 12.940" in cl["texto"]
        assert cl["defectos_conocidos"] == []

    def test_ninguna_lleva_el_nombre(self):
        for p in self._papeles().values():
            assert "Paciente <PACIENTE>" in p["texto"]
