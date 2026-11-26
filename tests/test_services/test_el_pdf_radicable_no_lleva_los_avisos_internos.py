"""El PDF que se radica llevaba impresos los avisos internos del motor.

21-09-2026. Se midió la cobertura del proyecto buscando por dónde empezar a
reforzar las pruebas, y al mirar el PDF radicable —el único papel que la
entidad lee de verdad— apareció esto.

El motor antepone al dictamen unos recuadros de colores para quien lo revisa.
Viven DENTRO del campo `dictamen`, y el PDF imprime ese campo tal cual. O sea
que la entidad recibía, con la firma del hospital encima:

    ⚠️ Conceptos de la glosa SIN responder (la EPS los daría por aceptados)
    ⚠️ Cláusulas del contrato SIN responder (el silencio equivale a concesión
       tácita — refiná con IA antes de radicar)
    ⚠️ Defensa clínica débil
    📋 Tarifa pactada encontrada en el contrato · Defender 100%
       💡 Recomendación: ... La glosa es INJUSTIFICADA
       Fuente: PROPUESTA ECONOMICA CONTRATO 440-DIGSA-DMBUG-2025.XLSX

Son tres daños distintos y los tres graves:

  1. Le entrega al pagador nuestra deliberación interna y hasta el nombre del
     Excel de tarifas del hospital.
  2. Le confiesa por escrito que hay conceptos sin contestar y concesión
     tácita. Es exactamente el argumento con el que ratifica.
  3. Firma como hospital el consejo de un programa («la glosa es
     INJUSTIFICADA»), que no es lenguaje de un escrito jurídico.

El exportador a DGH ya los quitaba (`_HEADERS_BASURA` en exportar_dgh.py).
El PDF no: nadie lo había mirado. Las 22 pruebas que ya existían del PDF
comprobaban que el documento saliera bien armado, no qué se colaba adentro.

Estas pruebas abren el PDF generado y le leen el texto con pdfplumber, que es
lo único que demuestra qué termina viendo la entidad. Y cuidan las dos orillas:
que los avisos NO salgan en el papel, y que SÍ sigan saliendo en pantalla,
porque ahí son justo lo que el auditor necesita antes de radicar.
"""

from __future__ import annotations

import io
import re
from types import SimpleNamespace

import pdfplumber
import pytest

from app.services.dictamen_pdf import generar_pdf_dictamen
from app.utils.html_a_texto import dictamen_a_texto_plano, quitar_cuadros_de_trabajo

_CAJA = (
    "margin-bottom:12px;padding:10px 14px;background:#fef2f2;"
    "border:2px solid #dc2626;border-radius:8px;"
)

AVISO_CONCEPTOS = (
    f'<div style="{_CAJA}">⚠️ <b>Conceptos de la glosa SIN responder</b> (la EPS los '
    "daría por aceptados — revisá y refiná con IA antes de radicar):"
    "<ul><li>FA2301 — $2.407.076</li></ul></div>"
)
AVISO_CLAUSULAS = (
    f'<div style="{_CAJA}">⚠️ <b>Cláusulas del contrato SIN responder</b> (el silencio '
    "equivale a concesión tácita — refiná con IA antes de radicar):"
    "<ul><li>Cláusula quinta — tope tarifario</li></ul></div>"
)
AVISO_CLINICO = (
    f'<div style="{_CAJA}">⚠️ <b>Defensa clínica débil:</b> el dictamen defiende una '
    "tecnología de alto costo sin citar literatura nivel 1A (FDA/NICE/Cochrane/AHA)."
    "</div>"
)
AVISO_EPS = (
    f'<div style="{_CAJA}">⚠️ <b>Entidad pagadora corregida:</b> la glosa decía SANITAS '
    "y la factura es de DISPENSARIO MEDICO.</div>"
)
CUADRO_TARIFA = (
    '<div style="margin:0 0 1rem 0;padding:14px 18px;background:#ecfdf5;'
    'border-left:5px solid #10b981;border-radius:8px;">'
    '<div style="font-weight:700;">📋 Tarifa pactada encontrada en el contrato · '
    "✅ Defender 100% (facturado &lt; pactado)</div>"
    "<table><tr><th>Concepto</th><th>Valor</th></tr>"
    "<tr><td>Tarifa pactada en contrato</td><td>$5.724.748</td></tr>"
    "<tr><td>Valor facturado HUS</td><td>$5.349.321 "
    "(no se leyó de la factura: se supuso igual a lo objetado)</td></tr></table>"
    "<div><b>💡 Recomendación:</b> El hospital facturó $5.349.321, MENOR al pactado. "
    "La glosa es INJUSTIFICADA.</div>"
    "<div>Fuente: PROPUESTA ECONOMICA CONTRATO 440-DIGSA-DMBUG-2025.XLSX</div>"
    "</div>"
)

CABECERA = (
    '<table border="1"><tr><th>CÓDIGO GLOSA</th><th>VALOR OBJETADO</th>'
    "<th>CÓDIGO RESPUESTA</th></tr>"
    "<tr><td>TA2301</td><td>$5.349.321</td><td><b>RE9901</b></td></tr></table>"
)
ESCRITO = (
    "<div><h4>ARGUMENTACIÓN JURÍDICA</h4>"
    "<div>ESE HUS NO ACEPTA LA GLOSA POR CONCEPTO DE TARIFAS INTERPUESTA POR DMBUG. "
    "EL VALOR FACTURADO CORRESPONDE A LA TARIFA PACTADA EN EL CONTRATO "
    "440-DIGSA/DMBUG-2025.<br/>SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.</div></div>"
)

TODOS_LOS_AVISOS = AVISO_EPS + AVISO_CONCEPTOS + AVISO_CLAUSULAS + AVISO_CLINICO + CUADRO_TARIFA


def _glosa(dictamen: str):
    return SimpleNamespace(
        id=4311,
        factura="HUS0000548808",
        eps="DISPENSARIO MEDICO",
        tercero_nombre=None,
        eps_codigo=None,
        codigo_glosa="TA2301",
        valor_objetado=5_349_321.0,
        codigo_respuesta="RE9901",
        paciente="",
        numero_radicado=None,
        dictamen=dictamen,
    )


def _texto_pdf(pdf: bytes) -> str:
    with pdfplumber.open(io.BytesIO(pdf)) as doc:
        return "\n".join(p.extract_text() or "" for p in doc.pages)


class TestLoQueLaEntidadNoDebeLeer:
    """Cada frase de estas, impresa, es un argumento que le regalamos."""

    @pytest.fixture(scope="class")
    def papel(self):
        return _texto_pdf(generar_pdf_dictamen(_glosa(TODOS_LOS_AVISOS + CABECERA + ESCRITO)))

    @pytest.mark.parametrize(
        "frase",
        [
            "Conceptos de la glosa SIN responder",
            "daría por aceptados",
            "Cláusulas del contrato SIN responder",
            "concesión tácita",
            "Defensa clínica débil",
            "Entidad pagadora corregida",
            "refiná con IA",
        ],
        ids=[
            "conceptos-sin-responder",
            "los-daria-por-aceptados",
            "clausulas-sin-responder",
            "concesion-tacita",
            "defensa-clinica-debil",
            "entidad-corregida",
            "refina-con-ia",
        ],
    )
    def test_ningun_aviso_interno_llega_al_papel(self, papel, frase):
        assert frase.lower() not in papel.lower(), (
            f"«{frase}» salió impreso en el PDF que se radica ante la entidad."
        )

    @pytest.mark.parametrize(
        "frase",
        [
            "Tarifa pactada encontrada",
            "Recomendación",
            "INJUSTIFICADA",
            "PROPUESTA ECONOMICA",
            "no se leyó de la factura",
            "5.724.748",
        ],
        ids=[
            "titulo-del-cuadro",
            "la-recomendacion-de-la-maquina",
            "el-veredicto",
            "el-nombre-de-nuestro-excel",
            "el-supuesto-del-facturado",
            "la-tarifa-del-contrato",
        ],
    )
    def test_el_cuadro_de_la_tarifa_tampoco(self, papel, frase):
        assert frase.lower() not in papel.lower(), (
            f"«{frase}» es trabajo interno y salió en el papel radicado."
        )

    def test_el_emoji_del_recuadro_no_queda_suelto(self, papel):
        for emoji in ("⚠", "📋", "💡", "✅"):
            assert emoji not in papel, f"Quedó el {emoji} de un recuadro en el PDF."


class TestElEscritoQuedaIntacto:
    """Quitar de más es tan malo como no quitar: el 17-09 un recorte a ciegas
    partió una frase por la mitad y salió «REQUERIDO.OS MEDICU…» al papel."""

    @pytest.fixture(scope="class")
    def papel(self):
        return _texto_pdf(generar_pdf_dictamen(_glosa(TODOS_LOS_AVISOS + CABECERA + ESCRITO)))

    def test_la_argumentacion_llega_completa(self, papel):
        assert "ESE HUS NO ACEPTA LA GLOSA" in papel
        assert "440-DIGSA/DMBUG-2025" in papel
        assert "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA" in papel

    def test_la_tabla_de_cabecera_sobrevive(self, papel):
        """El cuadro de la tarifa trae su propia tabla. Si se cuela, el motor
        la toma por la cabecera y el PDF pierde CÓDIGO GLOSA / VALOR / RESP.
        Desde el 24-11-2026 la cabecera es el detalle como el del DGH."""
        assert "Concepto de la objeción" in papel
        assert "TA2301" in papel
        assert "RE9901" in papel
        assert "5.349.321" in papel

    def test_no_queda_media_palabra_pegada_a_un_punto(self, papel):
        rabo = re.search(r"\.[A-ZÁÉÍÓÚÑ]{1,3}(?=\s)", papel)
        if rabo:
            pytest.fail(
                "El recorte partió una frase: "
                f"«{papel[max(0, rabo.start() - 40) : rabo.start() + 40]}»"
            )

    def test_sigue_siendo_un_pdf_de_verdad(self):
        pdf = generar_pdf_dictamen(_glosa(TODOS_LOS_AVISOS + CABECERA + ESCRITO))
        assert pdf[:4] == b"%PDF"
        assert len(pdf) > 1000


class TestEnPantallaLosAvisosSIGuenSaliendo:
    """La otra orilla. Se quitan del papel, no del motor: en pantalla son lo
    que el auditor necesita ver ANTES de radicar."""

    def test_el_conversor_de_pantalla_no_los_toca(self):
        texto = dictamen_a_texto_plano(TODOS_LOS_AVISOS + CABECERA + ESCRITO)
        assert "Conceptos de la glosa SIN responder" in texto
        assert "Tarifa pactada encontrada" in texto
        assert "Defensa clínica débil" in texto


class TestElLimpiador:
    """El recorte cuenta la anidación de <div>. No corta por caracteres."""

    def test_un_dictamen_sin_avisos_no_se_toca(self):
        html = CABECERA + ESCRITO
        assert quitar_cuadros_de_trabajo(html) == html

    def test_el_escrito_puede_hablar_de_la_tarifa_pactada_sin_que_lo_borren(self):
        """El argumento dice «la tarifa pactada en el contrato» a diario. Eso
        NO es el recuadro «Tarifa pactada ENCONTRADA en el contrato»."""
        limpio = quitar_cuadros_de_trabajo(CABECERA + ESCRITO)
        assert "TARIFA PACTADA EN EL CONTRATO" in limpio

    def test_se_lleva_el_recuadro_entero_y_nada_mas(self):
        limpio = quitar_cuadros_de_trabajo(AVISO_CONCEPTOS + ESCRITO)
        assert "SIN responder" not in limpio
        assert "FA2301" not in limpio, "Quedó el contenido del recuadro suelto."
        assert "<ul>" not in limpio and "<li>" not in limpio
        assert "ESE HUS NO ACEPTA LA GLOSA" in limpio

    def test_no_deja_divs_descompensados(self):
        limpio = quitar_cuadros_de_trabajo(TODOS_LOS_AVISOS + CABECERA + ESCRITO)
        assert limpio.lower().count("<div") == limpio.lower().count("</div")

    def test_un_aviso_anidado_dentro_del_escrito_sale_sin_llevarse_el_escrito(self):
        """El caso que casi me cuesta la respuesta entera.

        Si el aviso queda ANIDADO, el bloque de afuera también contiene la
        marca. La primera versión de este limpiador lo borraba todo: quitaba
        el aviso y el dictamen con él. Ahora, cuando un bloque trae la marca
        pero también el escrito, no se borra — se mira adentro.
        """
        html = (
            "<div><h4>ARGUMENTACIÓN JURÍDICA</h4>"
            f"{AVISO_CLINICO}"
            "<p>ESE HUS NO ACEPTA LA GLOSA.</p></div>"
        )
        limpio = quitar_cuadros_de_trabajo(html)
        assert "Defensa clínica débil" not in limpio
        assert "ARGUMENTACIÓN JURÍDICA" in limpio
        assert "ESE HUS NO ACEPTA LA GLOSA." in limpio

    def test_un_div_sin_cerrar_no_se_come_el_resto(self):
        """Si el HTML viene roto no se adivina dónde termina el recuadro:
        se deja tal cual antes que borrar el escrito."""
        html = f'<div style="{_CAJA}">⚠️ Defensa clínica débil' + ESCRITO
        limpio = quitar_cuadros_de_trabajo(html)
        assert "ESE HUS NO ACEPTA LA GLOSA" in limpio

    @pytest.mark.parametrize("vacio", ["", None])
    def test_vacio_no_rompe(self, vacio):
        assert quitar_cuadros_de_trabajo(vacio) == vacio
