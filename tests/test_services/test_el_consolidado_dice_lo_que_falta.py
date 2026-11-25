"""El consolidado perdía el concepto más caro de la factura, en silencio.

21-09-2026, Fase 1. Yesid regeneró la factura HUS0000549506 y mandó el PDF. La
pantalla decía «✓ Lote completado — 21 dictámenes generados» con visto bueno, y
la portada del documento declaraba:

    Conceptos: 21
    Valor total objetado: $ 1.531.368

La entidad había objetado **$6.169.368**. Faltaba el concepto 16 —SO0101,
INTERNACIÓN EN UNIDAD DE CUIDADO INTERMEDIO NEONATAL, **$4.638.000**, el 75 % de
la plata de la factura— y **en ninguna parte del papel decía que faltaba**.

Lo que no se contesta, la entidad lo da por aceptado. Radicar ese PDF era
regalarle $4.638.000.

No era un error de cálculo: era la guarda del 15-09 funcionando. Cuando el motor
no puede garantizar que un dictamen es de ese renglón, lo descarta antes que
darle el de otro —que es lo correcto—. Lo que nadie manejó fue la consecuencia:
el documento salía incompleto presentándose como completo.

Estas pruebas fijan la regla: **el consolidado dice lo que trae y lo que no
trae.** Se miden sobre los 21 escritos reales de esa misma factura, guardados en
el juego dorado.
"""

from __future__ import annotations

import io
import json
import re
from pathlib import Path
from types import SimpleNamespace

import pdfplumber
import pytest

from app.services.dictamen_pdf import generar_pdf_consolidado, nombre_archivo_consolidado

RAIZ = Path(__file__).resolve().parents[2]
JUEGO = json.loads((RAIZ / "tests" / "golden" / "casos_glosas.json").read_text(encoding="utf-8"))

# Los adornos que el navegador metía dentro del texto al imprimir.
_ADORNO = re.compile(r"(?m)^\s*(about:blank|\d{1,2}/\d{1,2}/\d{2},\s*\d{1,2}:\d{2}|Nº OBJECIÓN).*$")

# El concepto que el consolidado del navegador perdió en silencio.
EL_QUE_FALTABA = {
    "codigo_glosa": "SO0101",
    "cups": "105M01",
    "descripcion": "INTERNACION EN UNIDAD DE CUIDADO INTERMEDIO NEONATAL",
    "valor_objetado": 4_638_000.0,
}


def _glosas_de_la_549506() -> list:
    salida = []
    papeles = [p for p in JUEGO["papeles_reales"] if p.get("factura") == "HUS0000549506"]
    for i, p in enumerate(papeles):
        salida.append(
            SimpleNamespace(
                id=4338 + i,
                factura=p["factura"],
                eps=p["eps"],
                tercero_nombre=None,
                eps_codigo=None,
                codigo_glosa=p["codigo_glosa"],
                valor_objetado=float(re.sub(r"[^0-9]", "", p["valor_objetado"]) or 0),
                codigo_respuesta=p["codigo_respuesta"],
                paciente="",
                numero_radicado=None,
                dictamen=_ADORNO.sub("", p["texto"]),
            )
        )
    return salida


def _texto(pdf: bytes) -> str:
    with pdfplumber.open(io.BytesIO(pdf)) as doc:
        return "\n".join(p.extract_text() or "" for p in doc.pages)


def _portada(pdf: bytes) -> str:
    """El texto de la portada, con los espacios normalizados.

    Sin normalizar, una frase que el PDF parte en dos renglones no se encuentra
    —le pasó a la primera versión de estas pruebas—. Lo que se comprueba es qué
    DICE la portada, no dónde el renderizador decidió cortar la línea.
    """
    with pdfplumber.open(io.BytesIO(pdf)) as doc:
        return re.sub(r"\s+", " ", doc.pages[0].extract_text() or "")


class TestLaPortadaDiceLoQueFalta:
    """El caso exacto de la 549506."""

    @pytest.fixture(scope="class")
    def portada(self):
        return _portada(
            generar_pdf_consolidado(_glosas_de_la_549506(), [EL_QUE_FALTABA], "YESID PEREZ")
        )

    def test_dice_cuantos_conceptos_tiene_la_factura(self, portada):
        assert "Conceptos de la factura 22" in portada, (
            "La portada no dice que la factura tiene 22 conceptos."
        )

    def test_dice_cuantos_trae_el_documento(self, portada):
        assert "Conceptos en este documento 21" in portada

    def test_nombra_el_concepto_que_falta(self, portada):
        assert "SO0101" in portada
        assert "INTERNACION EN UNIDAD DE CUIDADO INTERMEDIO NEONATAL" in portada

    def test_dice_cuanta_plata_queda_sin_responder(self, portada):
        assert "4.638.000" in portada, "No dice los $4.638.000 que quedan sin responder."

    def test_avisa_que_lo_no_contestado_se_da_por_aceptado(self, portada):
        assert "no se contesta la entidad lo da por aceptado" in portada.lower()

    def test_la_cuenta_cuadra_con_lo_que_objeto_la_entidad(self, portada):
        """1.531.368 respondidos + 4.638.000 sin responder = 6.169.368."""
        assert "1.531.368" in portada
        assert "4.638.000" in portada


class TestCuandoNoFaltaNada:
    """Sin faltantes, la portada no inventa una alarma."""

    @pytest.fixture(scope="class")
    def portada(self):
        return _portada(generar_pdf_consolidado(_glosas_de_la_549506(), [], "YESID PEREZ"))

    def test_no_sale_el_bloque_de_faltantes(self, portada):
        assert "NO RESPONDE" not in portada.upper()
        assert "Valor SIN responder" not in portada

    def test_los_conceptos_cuadran(self, portada):
        assert "Conceptos de la factura 21" in portada
        assert "Conceptos en este documento 21" in portada


class TestElDocumentoCompleto:
    @pytest.fixture(scope="class")
    def pdf(self):
        return generar_pdf_consolidado(_glosas_de_la_549506(), [EL_QUE_FALTABA], "YESID PEREZ")

    def test_trae_una_pagina_de_portada_mas_los_conceptos(self, pdf):
        with pdfplumber.open(io.BytesIO(pdf)) as doc:
            assert len(doc.pages) >= 22, "Faltan páginas: la portada más un concepto cada una."

    @pytest.mark.parametrize(
        "adorno", ["about:blank", "Respuesta consolidada · Factura HUS", "Math.random"]
    )
    def test_ya_no_lleva_los_adornos_del_navegador(self, pdf, adorno):
        assert adorno.lower() not in _texto(pdf).lower()

    @pytest.mark.parametrize(
        "bloque,aguja",
        [
            ("la argumentación", "ESE HUS NO ACEPTA"),
            ("el espacio de firma", "Firma y sello"),
            ("los correos institucionales", "glosasydevoluciones@hus.gov.co"),
            ("el consecutivo real", "GL-4338"),
        ],
    )
    def test_cada_concepto_hereda_lo_del_generador_unico(self, pdf, bloque, aguja):
        """No se copió una línea del generador: se usa el mismo. Por eso el
        consolidado hereda gratis cada arreglo del botón individual."""
        assert aguja.lower() in _texto(pdf).lower(), f"No llegó {bloque}."

    def test_el_indice_lista_cada_concepto_con_su_consecutivo(self, pdf):
        portada = _portada(pdf)
        assert "CONCEPTOS RESPONDIDOS EN ESTE DOCUMENTO" in portada
        assert "GL-4338" in portada


class TestLoQueNoSeArma:
    def test_sin_ningun_dictamen_no_se_arma_un_documento_vacio(self):
        vacias = [
            SimpleNamespace(
                id=1,
                factura="HUS1",
                eps="X",
                tercero_nombre=None,
                eps_codigo=None,
                codigo_glosa="TA0801",
                valor_objetado=1.0,
                codigo_respuesta="RE9901",
                paciente="",
                numero_radicado=None,
                dictamen="",
            )
        ]
        with pytest.raises(ValueError, match="nada que radicar"):
            generar_pdf_consolidado(vacias, [], "YESID")

    def test_el_nombre_del_archivo_es_el_de_la_factura(self):
        """25-11-2026: como lo recibe FAMISANAR (P-160) y como va en la carpeta del GI
        (OT-10). Antes, `respuesta-consolidada-HUS0000549506.pdf`."""
        assert nombre_archivo_consolidado("HUS0000549506") == "HUS0000549506.pdf"

    def test_sin_factura_el_nombre_no_queda_roto(self):
        assert nombre_archivo_consolidado("") == "respuesta-consolidada-sin-factura.pdf"


class TestElBotonPideElConsolidadoAlServidor:
    @pytest.fixture(scope="class")
    def pagina(self) -> str:
        return (RAIZ / "static" / "index.html").read_text(encoding="utf-8", errors="ignore")

    def test_el_boton_llama_al_endpoint(self, pagina):
        assert "/glosas/lote/consolidado.pdf?ids=" in pagina

    def test_ya_no_arma_el_documento_en_el_navegador(self, pagina):
        cuerpo = pagina[
            pagina.index("async function imprimirLoteConsolidado(") : pagina.index(
                "function _imprimirLoteConsolidadoNavegadorViejo("
            )
        ]
        assert "window.open(" not in cuerpo, "Sigue abriendo una ventana para imprimir."
        assert "Math.random" not in cuerpo
