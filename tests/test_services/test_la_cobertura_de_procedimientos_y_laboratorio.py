"""La cobertura de procedimientos y laboratorio: anexos 2 y 3 de la Res. 2765 de 2025.

Tarea 54, 03-12-2026. FAMISANAR objeta con CO0801 los apoyos diagnósticos «sin
cobertura»: en el lote del 23-11, «SERVICIO SIN COBERTURA MONITORIA FETAL ANTEPARTO CÓDIGO
897011». El motor solo tenía el Anexo 1 (medicamentos), y la IA escribía la cobertura sin
mirarla.

Ahora el motor busca el CUPS:
- en el Anexo 2, por su categoría, con las excepciones de su nota aclaratoria;
- en el Anexo 3, el laboratorio, código por código.

Le dice a la IA lo que encontró (P-253), en las consultas (CO02) y en los apoyos
diagnósticos (CO08). El artículo 6 de la resolución, que dice que los anexos 2 y 3 están
financiados con la UPC, quedó en la biblioteca de normas.

Las glosas son las del lote del 23-11 (sin datos de pacientes).
"""

from __future__ import annotations

import json
import re

import pytest

from app.services import cobertura_pbs as C
from app.services.citation_verifier import verificar_citas
from app.services.glosa_ia_prompts import (
    _CO_ARGUMENTO_CENTRAL_CON_EL_DATO,
    _CO_ARGUMENTO_CENTRAL_DEL_PLAN,
)
from app.services.normativa_completa import RESOLUCIONES
from tests.test_services.test_la_ia_recibe_lo_que_encontro_el_motor import _motor

# La observación de FAMISANAR, tal cual (lote del 23-11-2026).
OBS_FAMISANAR = (
    "CO0801 Los apoyos diagnósticos relacionados en los soportes de cobro no están "
    "incluidos en la respectiva cobertura SERVICIO SIN COBERTURA MONITORIA FETAL ANTEPARTO "
    "CÓDIGO {cups} VALOR UNITARIO FACTURADO POR IPS $ 39,000"
)


def glosa_apoyo(codigo: str, descripcion: str, cups: str | None = None, causal="CO0801") -> str:
    """Un renglón como lo arma la caja de conceptos."""
    obs = OBS_FAMISANAR.format(cups=cups or codigo).replace("CO0801", causal)
    return (
        f"{causal} - Apoyos diagnósticos no incluidos en la cobertura. - CUPS {codigo} - "
        f"{descripcion} - Valor objetado: $ 39.000 - {obs}$39000"
    )


MONITORIA = glosa_apoyo("897011", "MONITORIA FETAL ANTEPARTO")


def _linea(texto: str) -> str:
    dato = C.dato_para_la_ia(texto)
    assert dato.startswith(C.TITULO_DEL_DATO), dato
    assert dato.endswith(C.REGLA_DEL_DATO)
    return dato.split("\n")[1]


class TestLosDatos:
    @pytest.fixture(scope="class")
    def dos(self):
        with open(C._DATOS / C.ARCHIVO_DEL_ANEXO_2, encoding="utf-8") as fh:
            return json.load(fh)

    @pytest.fixture(scope="class")
    def tres(self):
        with open(C._DATOS / C.ARCHIVO_DEL_ANEXO_3, encoding="utf-8") as fh:
            return json.load(fh)

    def test_el_anexo_2_completo(self, dos):
        """2.576 categorías, de la página 76 a la 122. Las 113 excepciones son cada una
        de su propia categoría."""
        categorias = dos["categorias"]
        assert len(categorias) == 2576
        assert list(categorias) == sorted(categorias, key=lambda k: [int(p) for p in k.split(".")])
        assert all(re.fullmatch(r"\d{2}\.\d\.\d", k) for k in categorias)
        assert all(76 <= c["pagina"] <= 122 for c in categorias.values())
        salvo = [(k, s) for k, c in categorias.items() for s in c.get("salvo", {})]
        assert len(salvo) == 113
        assert all(s.startswith(k + ".") for k, s in salvo)
        assert not any(k.startswith("90.") for k in categorias), "el laboratorio va en el 3"

    def test_las_tres_categorias_que_el_escaneo_escondia(self, dos):
        """«__ 49.2.1.», «'  77.6.1.» y «B3.9.9.»: las tres se habían perdido."""
        assert dos["categorias"]["49.2.1"]["descripcion"] == "ANOSCOPIA"
        assert dos["categorias"]["77.6.1"]["pagina"] == 105
        assert dos["categorias"]["83.9.9"]["pagina"] == 112

    def test_lo_que_queda_para_revisar_es_la_nota_copiada(self, dos):
        """La nota de la anoscopia nombra la categoría 45.6.5 (error del documento)."""
        assert dos["para_revisar"] == [
            {
                "codigo": "49.2.1",
                "por": "la nota de esta categoría nombra la 45.6.5; cada subcategoría de la "
                "nota va a la categoría de su propio código",
            }
        ]
        assert dos["categorias"]["49.2.1"]["salvo"] == {"49.2.1.02": "Anoscopia de alta resolución"}

    def test_las_correcciones_quedan_escritas(self, dos, tres):
        """Doce dígitos mal leídos, corregidos con el orden del anexo y la tabla CUPS."""
        assert tres["correcciones"] == []
        assert {(c["leido"], c["corregido"]) for c in dos["correcciones"]} == {
            ("12.7.6", "12.7.5"),
            ("52.8.3", "82.8.3"),
            ("52.9.5", "52.9.6"),
            ("53.6.2", "83.6.2"),
            ("61.9.1", "51.9.1"),
            ("68.0.0", "58.0.0"),
            ("77.7.3", "77.7.8"),
            ("85.2.2", "88.2.2"),
            ("86.1.3", "85.1.3"),
            ("93.5.3", "93.8.3"),
            ("97.8.5", "97.8.8"),
            ("99.5.3", "99.6.3"),
        }
        for c in dos["correcciones"]:
            assert c["corregido"] in dos["categorias"], c

    def test_el_anexo_3_completo(self, tres):
        procedimientos = tres["procedimientos"]
        assert len(procedimientos) == 1275
        assert all(re.fullmatch(r"90\.\d\.\d\.\d{2}", k) for k in procedimientos)
        assert all(122 <= p["pagina"] <= 149 for p in procedimientos.values())
        assert tres["para_revisar"] == []

    def test_la_unica_condicion_es_la_del_sars(self, tres):
        con = {k: p["condicion"] for k, p in tres["procedimientos"].items() if "condicion" in p}
        assert con == {
            "90.8.8.56": "Está financiado con recursos de la UPC exclusivamente para SARS Cov2."
        }

    def test_la_fuente_y_la_vigencia(self, dos, tres):
        for anexo in (dos, tres):
            assert anexo["rige"] == "2026-01-01"
            assert "R_MSPS_2765_2025.pdf" in anexo["fuente"]
            assert "manda el código" in anexo["advertencia"]


class TestElCodigo:
    @pytest.mark.parametrize(
        "codigo, cups",
        [
            ("897011", "897011"),
            ("89.7.0.11", "897011"),
            ("897011-01", "897011"),
            (" 903859 ", "903859"),
            ("890282H", None),  # código propio del hospital
            ("897011S1", None),  # el del DGH
            ("S12101", None),
            ("8970111", None),
            ("", None),
            (None, None),
        ],
    )
    def test_codigo_cups(self, codigo, cups):
        assert C.codigo_cups(codigo) == cups

    def test_con_el_codigo_propio_vale_el_cups_que_nombra_la_glosa(self):
        """El DGH tiene la monitoría como 897011S1; FAMISANAR la nombra «CÓDIGO 897011»."""
        r = {"codigo": "897011S1", "observacion": OBS_FAMISANAR.format(cups="897011")}
        assert C.cups_del_renglon(r) == ("897011", True)
        r = {"codigo": "897011", "observacion": OBS_FAMISANAR.format(cups="903859")}
        assert C.cups_del_renglon(r) == ("897011", False), "manda el de la factura"
        r = {"codigo": "890282H", "observacion": "SERVICIO SIN COBERTURA CONSULTA"}
        assert C.cups_del_renglon(r) == (None, False)


class TestDondeEsta:
    @pytest.mark.parametrize(
        "codigo, anexo, donde, pagina, financiado",
        [
            ("897011", 2, "89.7.0", 117, True),  # la monitoría fetal de FAMISANAR
            ("890201", 2, "89.0.2", 116, True),  # una consulta
            ("903859", 3, "90.3.8.59", 130, True),
            ("902210", 3, "90.2.2.10", 125, True),
            ("040301", 2, "04.0.3", 77, True),
            ("040302", 2, "04.0.3", 77, False),  # la excepción de la nota
            ("492102", 2, "49.2.1", 94, False),  # la de la nota copiada
            ("492101", 2, "49.2.1", 94, True),
            ("839901", 2, "83.9.9", 112, True),
            ("776101", 2, "77.6.1", 105, True),
        ],
    )
    def test_en_el_plan(self, codigo, anexo, donde, pagina, financiado):
        p = C.procedimiento_en_el_plan(codigo)
        assert (p.anexo, p.codigo, p.pagina, p.financiado, p.condicion) == (
            anexo,
            donde,
            pagina,
            financiado,
            "",
        )

    def test_el_examen_con_condicion(self):
        p = C.procedimiento_en_el_plan("908856")
        assert (p.anexo, p.financiado) == (3, True)
        assert "exclusivamente para SARS Cov2" in p.condicion

    @pytest.mark.parametrize(
        "codigo",
        [
            "890282H",  # código propio del hospital
            "074401",  # reparación de glándula suprarrenal: su categoría no está
            "901239",  # cultivo de tricomonas: no está en el Anexo 3
            "",
        ],
    )
    def test_lo_que_no_esta(self, codigo):
        assert C.procedimiento_en_el_plan(codigo) is None


class TestLoQueRecibeLaIA:
    def test_la_monitoria_fetal_de_famisanar(self):
        linea = _linea(MONITORIA)
        assert linea.startswith("- MONITORIA FETAL ANTEPARTO, CÓDIGO 897011 DE LA FACTURA:")
        assert "su categoría 89.7.0 está en el Anexo 2" in linea
        assert "artículo 6, parágrafo 1" in linea
        assert linea.endswith("SE PUEDE AFIRMAR que está financiado con la UPC.")

    def test_con_el_codigo_del_dgh_busca_el_cups_de_la_glosa(self):
        linea = _linea(glosa_apoyo("897011S1", "MONITORIA FETAL ANTEPARTO - SESION", "897011"))
        assert "CÓDIGO 897011S1 DE LA FACTURA (LA GLOSA LO NOMBRA CON EL CUPS 897011)" in linea
        assert linea.endswith("SE PUEDE AFIRMAR que está financiado con la UPC.")

    def test_el_laboratorio_del_anexo_3(self):
        linea = _linea(glosa_apoyo("903859", "HEMOGLOBINA GLICOSILADA"))
        assert "está en el Anexo 3 (laboratorio clínico) con el código 90.3.8.59" in linea
        assert linea.endswith("SE PUEDE AFIRMAR que está financiado con la UPC.")

    def test_el_examen_con_condicion(self):
        linea = _linea(glosa_apoyo("908856", "IDENTIFICACION DE OTRO VIRUS POR PCR"))
        assert "exclusivamente para SARS Cov2" in linea
        assert linea.endswith("SE PUEDE AFIRMAR SOLO CON ESA CONDICIÓN, si lo facturado la cumple.")

    def test_la_excepcion_de_la_nota(self):
        linea = _linea(glosa_apoyo("040302", "SECCION DE OTRO NERVIO CRANEAL"))
        assert "la nota aclaratoria de esa categoría lo deja por fuera" in linea
        assert linea.endswith("NO SE PUEDE AFIRMAR que esté financiado con la UPC.")

    def test_lo_que_no_encuentra(self):
        linea = _linea(glosa_apoyo("901239", "TRICHOMONA CULTIVO"))
        assert "no lo encontró por su código CUPS en los anexos 2 y 3" in linea
        assert linea.endswith("NO SE PUEDE AFIRMAR que esté financiado con la UPC.")

    def test_la_consulta_con_el_codigo_propio_y_sin_cups_en_la_glosa(self):
        texto = (
            "CO0201 - Consulta/interconsulta/atención domiciliaria no incluida en la cobertura. "
            "- CUPS 890282H - CONSULTA DE CONTROL - Valor objetado: $ 50.000 - CO0201 SERVICIO "
            "SIN COBERTURA$50000"
        )
        linea = _linea(texto)
        assert "CÓDIGO 890282H DE LA FACTURA: el motor no lo encontró" in linea
        assert "NO SE PUEDE AFIRMAR" in linea

    def test_la_consulta_con_cups(self):
        linea = _linea(glosa_apoyo("890201", "CONSULTA DE PRIMERA VEZ", causal="CO0201"))
        assert "su categoría 89.0.2 está en el Anexo 2" in linea

    def test_la_definicion_del_manual_no_es_objetar_los_soportes(self):
        """La definición del CO08 habla de «los soportes de cobro»: no es objetar los
        soportes. Sin quitarla, la monitoría de FAMISANAR se quedaba sin dato."""
        assert C.observacion_de_cobertura(OBS_FAMISANAR.format(cups="897011"))
        assert not C.observacion_de_cobertura(
            "CO0801 NO SE EVIDENCIAN LOS SOPORTES DEL EXAMEN EN LA HISTORIA CLINICA"
        )

    def test_si_objeta_otra_cosa_no_hay_dato(self):
        texto = (
            "CO0801 - Apoyos diagnósticos no incluidos en la cobertura. - CUPS 897011 - "
            "MONITORIA FETAL ANTEPARTO - Valor objetado: $ 39.000 - CO0801 SE OBJETA LA "
            "TARIFA DEL EXAMEN$39000"
        )
        assert C.dato_para_la_ia(texto) == ""

    def test_otra_causal_no_trae_el_dato(self):
        """Un TA no es cobertura, aunque diga «sin cobertura»."""
        assert C.dato_para_la_ia(MONITORIA.replace("CO0801", "TA0801")) == ""

    def test_sin_la_pagina_ni_la_descripcion_del_anexo(self):
        """La descripción del anexo sale del escaneo y puede traer errores; la página la
        lee el control de citas como un folio inventado (G-60)."""
        dato = C.dato_para_la_ia(glosa_apoyo("839901", "INFILTRACION DE BURSA"))
        assert "112" not in dato and "PÁGINA" not in dato.upper().replace("LA PÁGINA", "")
        assert "FASCIA" not in dato

    def test_la_regla_habla_de_los_tres_anexos(self):
        assert "ANEXOS 1, 2 Y 3" in C.TITULO_DEL_DATO
        assert "con su código o su categoría de los anexos 2 o 3" in C.REGLA_DEL_DATO
        assert "anexos 1, 2 y 3 de la Res. 2765/2025" in _CO_ARGUMENTO_CENTRAL_CON_EL_DATO


class TestElMotorCompleto:
    def test_la_monitoria_va_a_la_ia_con_el_dato(self, monkeypatch):
        _r, llamadas = _motor(monkeypatch, MONITORIA)
        assert llamadas, "el escrito de un apoyo diagnóstico lo escribe la IA"
        system = llamadas[0][0]
        assert C.TITULO_DEL_DATO in system
        assert "su categoría 89.7.0 está en el Anexo 2" in system
        assert _CO_ARGUMENTO_CENTRAL_CON_EL_DATO in system
        assert _CO_ARGUMENTO_CENTRAL_DEL_PLAN not in system

    def test_la_consulta_va_a_la_ia_con_el_dato(self, monkeypatch):
        _r, llamadas = _motor(
            monkeypatch, glosa_apoyo("890201", "CONSULTA DE PRIMERA VEZ", causal="CO0201")
        )
        assert llamadas
        assert "su categoría 89.0.2 está en el Anexo 2" in llamadas[0][0]

    def test_con_el_servicio_de_2025_no_hay_dato(self, monkeypatch):
        """Para 2025 rige la Res. 2718 de 2024, que el motor no tiene."""
        _r, llamadas = _motor(monkeypatch, MONITORIA, anio=2025)
        assert llamadas
        assert C.TITULO_DEL_DATO not in llamadas[0][0]


class TestLaNorma:
    def test_el_articulo_6_esta_en_la_biblioteca(self):
        art = RESOLUCIONES["RESOLUCION 2765 DE 2025"]["articulos"]["6"]
        assert art["texto"].startswith("Los procedimientos incluidos en el presente acto")
        assert "Anexos Nos. 2 y 3" in art["texto"]
        assert "salvo aquellas referidas como no financiadas en la nota aclaratoria" in art["texto"]

    def test_el_control_de_citas_lo_reconoce(self):
        """Antes del 03-12 decía «el sistema solo tiene cargados 7 artículos, y el 6 no
        está entre ellos»."""
        r = verificar_citas("ESTÁ FINANCIADO SEGÚN EL ARTÍCULO 6 DE LA RESOLUCIÓN 2765 DE 2025.")
        assert r["issues"] == []
