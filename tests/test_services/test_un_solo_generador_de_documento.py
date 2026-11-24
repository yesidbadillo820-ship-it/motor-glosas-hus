"""FASE 1 — Un solo generador, y que no se pierda nada por el camino.

21-09-2026. Yesid autorizó matar los generadores redundantes con una condición
escrita: «no me importa que el PDF cambie su aspecto visual, siempre y cuando el
documento resultante contenga absolutamente todos los campos, normativas y
requisitos legales obligatorios para poder radicarlo».

Estas pruebas SON esa condición. No la comprueban de palabra: la miden contra
los 22 escritos reales que el motor ya produjo —los que están guardados en el
juego dorado— y contra el documento que produce el generador del servidor.

LO QUE SE ENCONTRÓ AL MEDIRLO, y que cambió el alcance del trabajo:

El papel que se radicaba hasta hoy ya estaba INCOMPLETO. El botón imprimía desde
el navegador y de todo lo que el dictamen muestra en pantalla sólo llegaba el
párrafo del argumento. No llegaba ninguno de estos, en ninguno de los 22:

    · la RELACIÓN DE SOPORTES APORTADOS con el marco legal de cada documento
    · el FUNDAMENTO NORMATIVO (las tres normas del caso)
    · el servicio objetado con su CUPS
    · el contrato aplicable (llegaba en 1 de 22)
    · el consecutivo del dictamen

Y sí llegaba lo que no debía: «about:blank» impreso en las 23 páginas.

El generador del servidor ya traía los cinco —se comprobó ANTES de escribir una
línea de código, y por eso la Fase 1 resultó ser apuntar botones y no construir
bloques—. El único campo que le faltaba eran los correos institucionales, que se
agregaron.
"""

from __future__ import annotations

import io
import json
import re
from pathlib import Path
from types import SimpleNamespace

import pdfplumber
import pytest

from app.services.dictamen_pdf import generar_pdf_dictamen

RAIZ = Path(__file__).resolve().parents[2]
JUEGO = json.loads((RAIZ / "tests" / "golden" / "casos_glosas.json").read_text(encoding="utf-8"))
PAPELES = JUEGO["papeles_reales"]

# Los adornos que el navegador metía DENTRO del texto al imprimir. No son del
# dictamen: son de la hoja. Se quitan para comparar lo comparable.
_ADORNOS_DEL_NAVEGADOR = (
    re.compile(r"(?m)^\s*about:blank.*$"),
    re.compile(r"(?m)^\s*\d{1,2}/\d{1,2}/\d{2},\s*\d{1,2}:\d{2}.*$"),
)


def _sin_adornos(texto: str) -> str:
    for pat in _ADORNOS_DEL_NAVEGADOR:
        texto = pat.sub("", texto)
    return texto


def _glosa_desde(papel: dict):
    valor = re.sub(r"[^0-9]", "", papel.get("valor_objetado") or "0")
    return SimpleNamespace(
        id=4300,
        factura=papel.get("factura") or "",
        eps=papel.get("eps") or "",
        tercero_nombre=None,
        eps_codigo=None,
        codigo_glosa=papel.get("codigo_glosa") or "",
        valor_objetado=float(valor or 0),
        codigo_respuesta=papel.get("codigo_respuesta") or "",
        paciente="",
        numero_radicado=None,
        dictamen=_sin_adornos(papel["texto"]),
    )


def _texto_pdf(pdf: bytes) -> str:
    with pdfplumber.open(io.BytesIO(pdf)) as doc:
        return "\n".join(p.extract_text() or "" for p in doc.pages)


# Los papeles que sirven para comparar: los que traen su identificación.
_COMPARABLES = [
    p for p in PAPELES if p.get("factura") and p.get("codigo_glosa") not in {"", "N/A", "NA"}
]


class TestNoSePierdeNadaDelPapelViejo:
    """Cada campo que el documento del navegador traía, el del servidor lo trae."""

    @pytest.mark.parametrize("papel", _COMPARABLES, ids=lambda p: p["id"])
    def test_los_datos_de_identificacion_sobreviven(self, papel):
        nuevo = _texto_pdf(generar_pdf_dictamen(_glosa_desde(papel)))
        assert papel["factura"] in nuevo, "se perdió el número de factura"
        assert papel["codigo_glosa"] in nuevo, "se perdió el código de la glosa"
        primera = papel["eps"].split()[0]
        assert primera.lower() in nuevo.lower(), "se perdió la entidad pagadora"

    @pytest.mark.parametrize("papel", _COMPARABLES[:6], ids=lambda p: p["id"])
    def test_la_argumentacion_llega_entera(self, papel):
        nuevo = _texto_pdf(generar_pdf_dictamen(_glosa_desde(papel)))
        assert "ESE HUS NO ACEPTA" in nuevo.upper()

    @pytest.mark.parametrize("papel", _COMPARABLES[:6], ids=lambda p: p["id"])
    def test_lo_que_el_papel_viejo_tenia_el_nuevo_lo_tiene(self, papel):
        """La invariante de verdad: comparar VIEJO contra NUEVO, no contra una
        lista fija mía.

        La primera versión de esta prueba exigía la petición de levantamiento a
        todos los papeles, y falló. No era el generador: el concepto 1 de la
        549506 **nunca la pidió** — cierra con «SE REAFIRMA QUE LA COBERTURA ES
        INTEGRAL» y no pide nada. Exigirle al papel nuevo algo que el viejo no
        traía no mide si se perdió algo; mide mi suposición.
        """
        viejo = _sin_adornos(papel["texto"]).upper()
        nuevo = _texto_pdf(generar_pdf_dictamen(_glosa_desde(papel))).upper()
        for frase in ("LEVANTAMIENTO", "RECONOCIMIENTO", "SE SOLICITA"):
            if frase in viejo:
                assert frase in nuevo, f"el papel viejo decía «{frase}» y el nuevo la perdió"


class TestLoQueElPapelNuevoYaNoLleva:
    """Los adornos del navegador desaparecen porque ya no hay navegador."""

    @pytest.mark.parametrize("papel", _COMPARABLES[:6], ids=lambda p: p["id"])
    def test_sin_about_blank_ni_fecha_del_navegador(self, papel):
        nuevo = _texto_pdf(generar_pdf_dictamen(_glosa_desde(papel)))
        assert "about:blank" not in nuevo.lower()
        assert not re.search(r"\d{1,2}/\d{1,2}/\d{2},\s*\d{1,2}:\d{2}", nuevo), (
            "quedó el encabezado de impresión del navegador"
        )


# Un dictamen como los que guarda el motor, con los cinco bloques que el papel
# viejo perdía. Si alguno deja de llegar, estas pruebas lo dicen.
DICTAMEN_COMPLETO = (
    '<table border="1"><tr><th>CÓDIGO GLOSA</th><th>VALOR OBJETADO</th>'
    "<th>CÓDIGO RESPUESTA</th></tr>"
    "<tr><td>TA0801</td><td>$ 13.500</td><td><b>RE9901</b></td></tr></table>"
    "<div><h4>ARGUMENTACIÓN JURÍDICA</h4><div>ESE HUS NO ACEPTA LA GLOSA TA0801. "
    "SE SOLICITA EL LEVANTAMIENTO.</div></div>"
    "<div><b>Servicio objetado:</b> BILIRRUBINAS TOTAL Y DIRECTA (CUPS 903809)</div>"
    "<div><b>Contrato:</b> S-13-1-03-1-04958</div>"
    "<div><b>Tarifa pactada:</b> UVB POR GRUPOS</div>"
    "<h4>FUNDAMENTO NORMATIVO — 3 normas más relevantes para este caso:</h4>"
    "<ul><li>LEY 1438 DE 2011 ART. 56</li><li>RESOLUCIÓN 2284 DE 2023</li></ul>"
    "<h4>RELACIÓN DE SOPORTES APORTADOS</h4>"
    "<table><tr><th>#</th><th>Documento</th><th>Marco legal</th></tr>"
    "<tr><td>1</td><td>Factura electrónica FEV_900006037_HUS549506.pdf</td>"
    "<td>Res. 948/2026</td></tr></table>"
)


class TestLosCincoBloquesQueElPapelViejoPerdia:
    @pytest.fixture(scope="class")
    def papel_nuevo(self):
        g = SimpleNamespace(
            id=4359,
            factura="HUS0000549506",
            eps="FAMISANAR EPS",
            tercero_nombre=None,
            eps_codigo=None,
            codigo_glosa="TA0801",
            valor_objetado=13500.0,
            codigo_respuesta="RE9901",
            paciente="",
            numero_radicado=None,
            dictamen=DICTAMEN_COMPLETO,
        )
        return _texto_pdf(generar_pdf_dictamen(g))

    @pytest.mark.parametrize(
        "bloque,aguja",
        [
            ("la relación de soportes", "RELACIÓN DE SOPORTES"),
            ("el nombre del soporte", "FEV_900006037"),
            # 24-11-2026: la columna «Marco legal» de cada soporte ya no va al papel.
            # Yesid, con el PDF de PROTEGER: «cosas que no pueden salir porque debe
            # salir un texto limpio tipo como el que saca DGH». No es un requisito
            # para radicar; el fundamento normativo del caso sí va, entero.
            ("el fundamento normativo", "FUNDAMENTO NORMATIVO"),
            ("la norma citada", "1438"),
            ("el servicio objetado", "BILIRRUBINAS"),
            ("su CUPS", "903809"),
            ("el contrato", "S-13-1-03-1-04958"),
            ("la tarifa pactada", "UVB POR GRUPOS"),
        ],
    )
    def test_el_bloque_llega_al_papel(self, papel_nuevo, bloque, aguja):
        assert aguja.lower() in papel_nuevo.lower(), f"No llegó {bloque} al papel radicable."


class TestElPieDelDocumento:
    @pytest.fixture(scope="class")
    def pie(self):
        g = SimpleNamespace(
            id=4359,
            factura="HUS1",
            eps="FAMISANAR",
            tercero_nombre=None,
            eps_codigo=None,
            codigo_glosa="TA0801",
            valor_objetado=1.0,
            codigo_respuesta="RE9901",
            paciente="",
            numero_radicado=None,
            dictamen="<div>ESE HUS NO ACEPTA.</div>",
        )
        return _texto_pdf(generar_pdf_dictamen(g))

    def test_trae_los_correos_institucionales(self, pie):
        """Único campo que el papel del navegador traía y éste no. Sin ellos la
        entidad no sabe a dónde contestar la glosa."""
        assert "cartera@hus.gov.co" in pie
        assert "glosasydevoluciones@hus.gov.co" in pie

    def test_trae_el_espacio_de_firma(self, pie):
        assert "Firma y sello" in pie

    def test_no_trae_los_avisos_del_gestor(self, pie):
        """24-11-2026. Yesid: «debe salir un texto limpio tipo como el que saca DGH».
        «Verificar antes de radicar» es para el gestor, no para la entidad."""
        assert "verificar antes de radicar" not in pie.lower()
        assert "Generado por IA" not in pie

    def test_trae_el_consecutivo_real(self, pie):
        assert "GL-4359" in pie
        assert "Glosa interna" not in pie
        assert "hora Colombia" not in pie


class TestElBotonUsaElGeneradorDelServidor:
    """El cableado. Si alguien vuelve a imprimir desde el navegador, se avisa."""

    @pytest.fixture(scope="class")
    def pagina(self) -> str:
        return (RAIZ / "static" / "index.html").read_text(encoding="utf-8", errors="ignore")

    def _cuerpo(self, pagina: str) -> str:
        return pagina[
            pagina.index("function imprimirDictamen(") : pagina.index(
                "function imprimirDictamenModal("
            )
        ]

    def test_el_boton_llama_al_servidor(self, pagina):
        cuerpo = self._cuerpo(pagina)
        # 13-11-2026: la llamada lleva además `{noListo: …}`, para el aviso de un
        # escrito NO LISTO. Lo que se vigila sigue igual: el PDF de esta glosa se le
        # pide al servidor.
        assert re.search(r"descargarPdfRespuesta\(lastResult\.glosa_id\s*[,)]", cuerpo)

    def test_y_lo_hace_antes_de_abrir_ninguna_ventana(self, pagina):
        cuerpo = self._cuerpo(pagina)
        assert cuerpo.index("descargarPdfRespuesta(") < cuerpo.index("window.open("), (
            "El botón abre la ventana del navegador antes de pedirle el PDF al servidor."
        )

    def test_sin_glosa_guardada_no_saca_papel(self, pagina):
        cuerpo = self._cuerpo(pagina)
        assert "la glosa no está guardada" in cuerpo
