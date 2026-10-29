"""El PDF del acta (y el de la evidencia del ADRES) no sale «montado».

22-10-2026. Yesid, con el PDF del acta Nº 899 de una clínica (68 glosas):
«arreglar en el motor que cuando descargue un pdf no me salgan montados». En
las hojas 1 y 2 el encabezado azul salía otra vez a mitad de hoja, y la glosa
siguiente quedaba partida: una mitad al pie y la otra, sin número, arriba de la
hoja siguiente. Era el mismo defecto que el 21-10 se arregló en el oficio de
devolución; la tabla común está en app/services/tabla_pdf_entre_hojas.py.

Los datos son inventados, con la forma del acta 899: descripciones de unas 270
letras y frases de conciliación largas en una de cada dos glosas.
"""

from __future__ import annotations

import io
import re
import sys
from datetime import date
from pathlib import Path

import pdfplumber

from app.services.acta_conciliacion_excel import Acta, LineaActa
from app.services.acta_conciliacion_pdf import pdf_acta
from app.services.evidencia_adres_pdf import generar_pdf_evidencia

sys.path.insert(0, str(Path(__file__).parent))
from test_acta_conciliacion_pdf import _la_868  # noqa: E402

DESCRIPCION = (
    "SE GLOSA MAYOR VALOR COBRADO POR COD. 911116 PROCESAMIENTO DE LA UNIDAD DE CONCENTRADO "
    "DE GLOBULOS ROJOS POBRE EN LEUCOCITOS; SE LIQUIDA A VALOR PACTADO Y SE GLOSA LA DIFERENCIA."
)
ACEPTA = (
    "EN CONCILIACION ESE HUS ACEPTA GLOSA TOTAL POR EL VALOR DE $1.437.336 POR CONCEPTO DE, "
    "MAYOR VALOR COBRADO. LO ANTERIOR SE DETERMINA CON BASE EN LA COTIZACION DE PRUEBA "
    "(VIGENTE PARA EL AÑO 2025). ADICIONALMENTE SE PACTA QUE PARA EL PERIODO 2026 RIGE EL "
    "VALOR DE LA MISMA COTIZACION MAS UN PORCENTAJE ADICIONAL DEL +7%."
)
# Cuáles glosas aceptan (frase larga) y cuáles levanta la entidad (corta).
PATRON = (1, 0, 0, 0, 1, 1, 0, 1, 0, 1, 1, 1, 0, 0)


def _linea(i: int) -> LineaActa:
    acepta = PATRON[(i - 1) % len(PATRON)]
    glosa = 1437336.0 if acepta else 417456.0
    return LineaActa(
        0,
        item=str(i),
        factura=f"HUS{900000 + i}",
        fecha_factura="2026-01-06",
        tipo_glosa="ADMINISTRATIVA",
        tipificacion="TARIFAS",
        cod_glosa="TA0801",
        descripcion=DESCRIPCION,
        valor_factura=glosa * 2,
        glosa_inicial=glosa,
        pendiente=glosa,
        acepta_ips=glosa if acepta else 0.0,
        levanta_entidad=0.0 if acepta else glosa,
        texto_conciliacion=ACEPTA if acepta else "EN CONCILIACION EPS LEVANTA GLOSA",
        observacion_nc=ACEPTA if acepta else "",
        abogado="ABOGADO DE PRUEBA",
        centro_costo="N/A",
        cuenta_contable="N/A",
    )


def _acta_como_la_899(glosas: int = 68) -> Acta:
    return Acta(
        nit="900000000",
        razon_social="CLINICA DE PRUEBA S.A.",
        periodo="08/04/2026",
        numero_acta="899",
        fecha_conciliacion=date(2026, 10, 14),
        lineas=[_linea(i) for i in range(1, glosas + 1)],
    )


def _paginas(pdf: bytes) -> list[str]:
    with pdfplumber.open(io.BytesIO(pdf)) as doc:
        return [re.sub(r"\s+", " ", p.extract_text() or "") for p in doc.pages]


class TestElActaDeLaQueja:
    def test_el_encabezado_sale_solo_arriba_de_cada_hoja(self):
        paginas = _paginas(pdf_acta(_acta_como_la_899()))
        assert len(paginas) > 3
        for n, pagina in enumerate(paginas, 1):
            assert pagina.count("TIPIFICACION") == 1, f"hoja {n}"

    def test_ninguna_glosa_queda_partida_entre_dos_hojas(self):
        """Cada descripción empieza y termina en la misma hoja."""
        for n, pagina in enumerate(_paginas(pdf_acta(_acta_como_la_899())), 1):
            empiezan = pagina.count("SE GLOSA MAYOR VALOR")
            terminan = pagina.count("GLOSA LA DIFERENCIA")
            assert empiezan == terminan, f"hoja {n}"

    def test_salen_todas_las_glosas_y_el_total_al_final(self):
        paginas = _paginas(pdf_acta(_acta_como_la_899()))
        texto = " ".join(paginas)
        assert all(f"HUS{900000 + i}" in texto for i in range(1, 69))
        # La fila del total («TOTAL $ …»), una sola vez y en la última hoja.
        assert len(re.findall(r"TOTAL \$ ?[\d.]+", texto)) == 1
        assert re.search(r"TOTAL \$ ?[\d.]+", paginas[-1])


class TestUnaGlosaMasAltaQueUnaHoja:
    """Esa sí se parte: es la única forma de que el PDF salga."""

    def test_sale_entera_y_sin_hojas_repetidas(self):
        acta = _la_868()
        acta.lineas[0].descripcion = "SE GLOSA EL SERVICIO DE PRUEBA " * 400 + "FINDELAGLOSA"
        paginas = _paginas(pdf_acta(acta))
        assert "FINDELAGLOSA" in "".join(paginas).replace(" ", "")
        # Con la tabla de antes salían 10 hojas: la celda centrada en vertical
        # se rellenaba de blanco y el texto se repetía. Ahora caben en 5.
        assert len(paginas) <= 6


class TestLaEvidenciaDelAdres:
    RESPUESTA = "LA ESE HUS NO ACEPTA LA GLOSA PORQUE EL SERVICIO SE PRESTO SEGUN LA NORMA. "

    def _pdf(self, largos: list[int]) -> bytes:
        return generar_pdf_evidencia(
            {
                "factura": "HUS900001",
                "radicacion": "R1",
                "documento_paciente": "CC 0",
                "glosas": [
                    {
                        "valor_glosado": 1000,
                        "descripcion": f"GLOSA {i} DE PRUEBA",
                        "rta_completa": self.RESPUESTA * n + f" FIN{i}",
                        "valor_aceptado": 0,
                    }
                    for i, n in enumerate(largos)
                ],
            }
        )

    def test_el_encabezado_no_se_repite_a_mitad_de_hoja(self):
        for primera in range(1, 25, 4):  # mueve dónde cae el salto de hoja
            paginas = _paginas(self._pdf([primera, 12, 12, 12, 12, 12]))
            for n, pagina in enumerate(paginas, 1):
                assert pagina.count("RTA GLOSA COMPLETA") <= 1, (primera, n)
            assert all(f"FIN{i}" in " ".join(paginas) for i in range(6))
