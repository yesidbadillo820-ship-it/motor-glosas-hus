"""El acta en PDF tiene la cara del acta N° 868 (06-10-2026).

Pedido de Yesid, con el PDF del acta N° 868 de COLMENA ARL: «el PDF que se
debe descargar es así como el que le envío». Y después, con el que salía:
«el PDF no se parece en nada al que le había pasado» — era la página web
vieja impresa con Ctrl+P («Acta de conciliación · Entidad»).

El caso de prueba son las cifras del acta 868 tal como vienen en su PDF:
cinco glosas de dos facturas, con sus totales ($5.744.220 a conciliar,
$3.090.716 que acepta la IPS, $2.653.504 que levanta la EPS y $8.619.184 de
valor de facturas, contando cada factura UNA vez). Los nombres de las
personas que firman son de prueba.
"""

from __future__ import annotations

import io
from datetime import date
from pathlib import Path

import pdfplumber
import pytest

from app.services.acta_conciliacion_excel import Acta, LineaActa
from app.services.acta_conciliacion_pdf import (
    COLUMNAS,
    ENTIDAD_HOSPITAL,
    anchos_de_texto,
    logos_del_modelo,
    pdf_acta,
    pesos,
    totales,
)

MODELO = Path(__file__).resolve().parents[2] / "plantillas" / "ACTA_SINAC_2026.xlsx"


def _linea(
    item, factura, fecha, tipo, tipificacion, cod, desc, vfact, glosa, acepta, levanta, texto=""
):
    return LineaActa(
        0,
        item=str(item),
        radicado="SE CONCILIA",
        factura=factura,
        fecha_factura=fecha,
        tipo_glosa=tipo,
        tipificacion=tipificacion,
        cod_glosa=cod,
        descripcion=desc,
        valor_factura=vfact,
        glosa_inicial=glosa,
        pendiente=glosa,
        acepta_ips=acepta,
        levanta_entidad=levanta,
        ratificado=glosa - acepta - levanta,
        texto_conciliacion=texto,
        observacion_nc=texto if acepta else "",
        abogado="GROW",
        centro_costo="N/A",
        cuenta_contable="N/A",
    )


def _la_868(firmas=None) -> Acta:
    f1, f2 = "HUS0000353483", "HUS0000401107"
    return Acta(
        nit="800226175",
        razon_social="COLMENA ARL",
        periodo="23/02/2025 - 21/07/2025",
        numero_acta="868",
        fecha_conciliacion=date(2026, 9, 17),
        lineas=[
            _linea(
                1,
                f1,
                "2025-02-23",
                "MIXTA",
                "PERTINENCIA",
                "CL0801",
                "SE GLOSA 19491 - GLUCOSA",
                8201884,
                819900,
                635100,
                184800,
                "EN CONCILIACION ESE HUS ACEPTA GLOSA PARCIAL",
            ),
            _linea(
                2,
                f1,
                "2025-02-23",
                "MIXTA",
                "AUTORIZACION",
                "AU0101",
                "SE GLOSA 38131 - HABITACION",
                8201884,
                4384600,
                2413296,
                1971304,
                "EN CONCILIACION ESE HUS ACEPTA GLOSA",
            ),
            _linea(
                3,
                f1,
                "2025-02-23",
                "MIXTA",
                "PERTINENCIA",
                "CL0701",
                "HALOPERIDOL 10 MG",
                8201884,
                42320,
                42320,
                0,
                "EN CONCILIACION ESE HUS ACEPTA GLOSA POR VALOR DE $42.320",
            ),
            _linea(
                4,
                f1,
                "2025-02-23",
                "MIXTA",
                "PERTINENCIA",
                "CL0201",
                "INTERCONSULTA",
                8201884,
                181200,
                0,
                181200,
                "EN CONCILIACION ASEGURADORA LEVANTA GLOSA.",
            ),
            _linea(
                5,
                f2,
                "2025-07-21",
                "ADMINISTRATIVO",
                "TARIFAS",
                "TA2301",
                "MVC",
                417300,
                316200,
                0,
                316200,
                "EN CONCILIACION ASEGURADORA LEVANTA GLOSA.",
            ),
        ],
        observaciones=[],
        firmas=firmas
        if firmas is not None
        else [
            {
                "nombre": "TECNICO DE PRUEBA",
                "cargo": "TECNICO EN GLOSAS Y CONCILIACIONES",
                "correo": "glosas@prueba.co",
                "entidad": ENTIDAD_HOSPITAL,
            },
            {
                "nombre": "MEDICA DE PRUEBA",
                "cargo": "AUDITOR MEDICO",
                "correo": "auditoria@prueba.co",
                "entidad": ENTIDAD_HOSPITAL,
            },
        ],
    )


def _texto(pdf: bytes) -> str:
    with pdfplumber.open(io.BytesIO(pdf)) as doc:
        return "\n".join(p.extract_text() or "" for p in doc.pages)


def _paginas(pdf: bytes) -> int:
    with pdfplumber.open(io.BytesIO(pdf)) as doc:
        return len(doc.pages)


class TestLasCifrasDeLaActa868:
    def test_los_totales_son_los_del_acta(self):
        t = totales(_la_868())
        assert t["glosa_inicial"] == 5744220
        assert t["acepta_ips"] == 3090716
        assert t["levanta_entidad"] == 2653504
        assert t["ratificado"] == 0
        assert t["valor_factura"] == 8619184  # cada factura una sola vez
        assert t["facturas"] == 2

    def test_salen_en_el_pdf_como_en_la_868(self):
        texto = _texto(pdf_acta(_la_868()))
        for cifra in ("$ 5.744.220", "$ 3.090.716", "$ 2.653.504", "$ 8.619.184", "$ 819.900"):
            assert cifra in texto, cifra

    @pytest.mark.parametrize(
        "valor,escrito", [(0, "$ -"), (25100, "$ 25.100"), (8619184, "$ 8.619.184"), (-5, "$ -5")]
    )
    def test_la_plata_se_escribe_como_en_el_acta(self, valor, escrito):
        assert pesos(valor) == escrito


class TestLaCaraDelActa:
    def test_titulo_encabezado_y_las_21_columnas(self):
        texto = _texto(pdf_acta(_la_868()))
        assert "FORMATO DE ACTA DE CONCILIACION DE CUENTAS" in texto
        for dato in ("800226175", "COLMENA ARL", "17/09/2026", "868", "23/02/2025 - 21/07/2025"):
            assert dato in texto, dato
        assert len(COLUMNAS) == 21
        # Los rótulos van partidos en dos líneas dentro de su casilla.
        for rotulo in (
            "CONCILIAR",
            "ACEPTA IPS",
            "LEVANTA",
            "RATIFICADO",
            "REFACTURAR",
            "TOTAL",
        ):
            assert rotulo in texto, rotulo

    def test_las_fechas_van_dia_mes_anio(self):
        assert "23/02/2025" in _texto(pdf_acta(_la_868()))

    def test_trae_el_merito_ejecutivo_y_las_firmas_con_su_entidad(self):
        texto = _texto(pdf_acta(_la_868()))
        assert "merito ejecutivo" in texto
        assert "TECNICO DE PRUEBA" in texto and "MEDICA DE PRUEBA" in texto
        assert texto.count("SINAC S.C - ESE HOSPITAL UNIVERSITARIO DE SANTANDER") >= 2

    def test_la_firma_de_la_eps_lleva_su_entidad(self):
        firmas = _la_868().firmas + [{"nombre": "PERSONA DE LA EPS", "entidad": "COLMENA ARL"}]
        texto = _texto(pdf_acta(_la_868(firmas)))
        assert "PERSONA DE LA EPS" in texto

    def test_sin_firmas_quedan_los_espacios_para_firmar_a_mano(self):
        texto = _texto(pdf_acta(_la_868(firmas=[])))
        assert texto.count("NOMBRE:") == 2

    @pytest.mark.skipif(not MODELO.is_file(), reason="falta el modelo del acta")
    def test_lleva_los_dos_logos_del_modelo(self):
        izq, der = logos_del_modelo(MODELO.read_bytes())
        assert izq and der and izq != der
        with pdfplumber.open(io.BytesIO(pdf_acta(_la_868(), MODELO.read_bytes()))) as doc:
            assert len(doc.pages[0].images) == 2

    def test_sin_modelo_igual_sale_sin_logos(self):
        assert logos_del_modelo(None) == (None, None)
        assert logos_del_modelo(b"no es un excel") == (None, None)
        assert _paginas(pdf_acta(_la_868(), None)) == 1


class TestActasLargas:
    def test_la_868_cabe_en_una_hoja(self):
        assert _paginas(pdf_acta(_la_868())) == 1

    def test_cien_renglones_siguen_con_los_titulos_en_cada_hoja(self):
        acta = _la_868()
        acta.lineas = acta.lineas * 40
        pdf = pdf_acta(acta)
        with pdfplumber.open(io.BytesIO(pdf)) as doc:
            assert len(doc.pages) > 1
            for pagina in doc.pages:
                assert "DESCRIPCION GLOSA" in (pagina.extract_text() or "")

    def test_un_renglon_mas_alto_que_una_hoja_no_tumba_el_pdf(self):
        """En el acta real NUEVA_1 hay una descripción de 570 puntos de alto:
        el PDF se caía con LayoutError. Ahora el renglón se parte."""
        acta = _la_868()
        acta.lineas[0].descripcion = "SE GLOSA EL SERVICIO DE PRUEBA " * 400
        assert _paginas(pdf_acta(acta)) >= 2

    def test_el_texto_largo_no_se_corta(self):
        acta = _la_868()
        # La última palabra, de una sola pieza: si el renglón se cortara
        # (como en la hoja impresa de la 868), no aparecería.
        acta.lineas[0].texto_conciliacion = "ACUERDO " * 60 + "FINALDELACUERDO"
        assert "FINALDELACUERDO" in _texto(pdf_acta(acta))

    def test_la_columna_con_mas_texto_se_lleva_mas_ancho(self):
        acta = _la_868()
        for ln in acta.lineas:
            ln.descripcion = "X" * 400
            ln.texto_conciliacion = ""
            ln.observacion_nc = ""
        anchos = anchos_de_texto(acta, 200)
        assert anchos[7] > anchos[14] and anchos[7] > anchos[15]
        assert round(sum(anchos.values()), 6) == 200
        assert min(anchos.values()) >= 200 * 0.2 - 1e-6
