"""El oficio de devolución imprime la observación COMPLETA (21-10-2026).

Yesid, con la factura de un oficio del ADRES en pantalla: el auditor escribió
cinco observaciones separadas con «//», y el PDF sacó la segunda así:
«…Y EL… [texto recortado: 84 letras más en el sistema]». Sus palabras: «pero
el pdf me lo saca asi pero no es mucho y la idea es que salga todo».

La causa: desde el 16-09 cada observación tenía un tope de 1.200 letras
repartido por partes iguales; con cinco, 240 cada una. Ese tope se había puesto
porque una fila más alta que la hoja tumbaba el PDF entero. El arreglo de fondo
es que la fila se parta entre hojas, y así ya no hace falta recortar.

El texto de abajo tiene la misma forma que el real (cinco observaciones, la
segunda de unas 320 letras), pero con datos inventados: el real traía la
dirección del paciente.
"""

from __future__ import annotations

import re
from datetime import datetime
from io import BytesIO

from app.services.oficio_devolucion_pdf import (
    MAX_LETRAS_MOTIVO,
    generar_pdf_oficio_devolucion,
    motivo_para_pdf,
    partes_del_motivo,
)

CINCO_OBSERVACIONES = (
    "VERIFICAR Y CORREGIR QUE DE ACUERDO AL SERVICIO DE LA FACTURA “SI” SE PRESTÓ UCI DE "
    "2 DIAS, MIENTRAS EN EL FURIPS COLUMNA 42 ESTÁ MARCADO EN CERO (0) QUE LO CODIFICA "
    "“NO” HABERSE PRESTADO UCI // CORREGIR LA DIRECCION DEL PACIENTE EN EL CAMPO 15 DEL "
    "FURIPS Y LA FACTURA, PUES SOLO REGISTRA LA CIUDAD “CIUDAD EJEMPLO” DE LOS CUALES AL "
    "REVISAR SOPORTES QUE SUSTENTAN EL SERVICIO COMO EL CERTIFICADO DE ATENCION DE "
    "VICTIMAS DE ACCIDENTE Y EL INGRESO 100000 FOLIO 1 LA UBICACIÓN DEL PACIENTE ES "
    "CALLE 1 # 2- 3 BARRIO EJEMPLO // VERIFICAR Y CORREGIR EN EL CAMPO 50 DEL FURIPS LA "
    "DIRECCION DE RESIDENCIA DEL PROPIETARIO PUESTO QUE SOLO REGISTRA COMO “CIUDAD "
    "EJEMPLO” //VERIFICAR LOS DATOS DEL CERTIFICADO DE AGOTAMIENTO DE LA POLIZA QUE SE "
    "ADJUNTA, DIFIERE TOTALMENTE EN LA INFORMACION REQUERIDA, ADJUNTAR EL CERTIFICADO DE "
    "AGOTAMIENTO CORRESPONDIENTE // FALTA ADJUNTAR LAS IMPRESIONES DE SOLICITUDES "
    "CORRESPONDIENTE A LOS LABORATORIOS E IMAGENOLOGIA."
)


def _factura(n: int, motivo: str) -> dict:
    return {
        "envio": "200000",
        "factura": f"HUS{900000 + n}",
        "fecha_factura": datetime(2025, 9, 25),
        "valor": 20392732.0,
        "nit": "901037916",
        "entidad": "ADMINISTRADORA DE LOS RECURSOS DEL SISTEMA GENERAL DE SEGURIDAD SOCIAL EN SALUD",
        "oficio": "FHUS-AS-I00000-26",
        "auditor_codigo": "carterahus02",
        "motivo_devolucion": motivo,
    }


def _pdf(motivos: list[str]) -> bytes:
    return generar_pdf_oficio_devolucion(
        consecutivo="DEV-PRE-AUD-0001-2026",
        fecha_generado=datetime(2026, 10, 21, 11, 0),
        numero_radicado="FHUS-AS-I00000-26",
        facturas=[_factura(i, m) for i, m in enumerate(motivos)],
        generado_por="PRUEBA",
        fecha_recibido=datetime(2026, 10, 20, 9, 0),
    )


def _paginas(pdf: bytes) -> list[str]:
    from PyPDF2 import PdfReader

    return [re.sub(r"\s+", " ", p.extract_text() or "") for p in PdfReader(BytesIO(pdf)).pages]


def _todo(pdf: bytes) -> str:
    return re.sub(r"\s+", " ", " ".join(_paginas(pdf)))


class TestElCasoDeYesid:
    def test_la_segunda_observacion_ya_no_se_recorta(self):
        partes = partes_del_motivo(CINCO_OBSERVACIONES)
        assert len(partes) == 5 and len(partes[1]) > 300  # la que se recortaba
        salida = motivo_para_pdf(CINCO_OBSERVACIONES)
        assert "texto recortado" not in salida
        assert "CALLE 1 # 2- 3 BARRIO EJEMPLO" in salida

    def test_el_pdf_trae_las_cinco_observaciones_enteras(self):
        texto = _todo(_pdf([CINCO_OBSERVACIONES]))
        assert "texto recortado" not in texto
        for n, parte in enumerate(partes_del_motivo(CINCO_OBSERVACIONES), 1):
            limpia = re.sub(r"\s+", " ", parte)
            assert f"{n}- {limpia}" in texto


class TestLoLargoSigueEnLaHojaSiguiente:
    """Lo que antes obligaba a recortar: filas más altas que la hoja."""

    def test_doce_facturas_de_2500_letras_salen_enteras(self):
        motivos = [("FALTA EL SOPORTE COMPLETO. " * 93) + f"FIN{n}" for n in range(12)]
        texto = _todo(_pdf(motivos))
        assert "texto recortado" not in texto
        assert all(f"FIN{n}" in texto for n in range(12))

    def test_una_observacion_de_ocho_mil_letras_sale_entera(self):
        texto = _todo(_pdf(["FALTA EL SOPORTE COMPLETO. " * 300 + "ULTIMA PALABRA"]))
        assert "ULTIMA PALABRA" in texto and "texto recortado" not in texto

    def test_una_palabra_sin_espacios_no_tumba_el_oficio(self):
        assert _pdf(["A" * 5000]).startswith(b"%PDF")

    def test_el_encabezado_sale_una_vez_por_hoja(self):
        """Partiendo primero entre filas, la librería repetía el encabezado azul a
        mitad de hoja, antes de la factura siguiente. Eso confunde al que recibe."""
        motivos = [("FALTA EL SOPORTE COMPLETO. " * 93) + f"FIN{n}" for n in range(3)]
        paginas = _paginas(_pdf(motivos))
        assert len(paginas) > 2
        # «ENTIDAD» y no «F_FACTURA»: esa celda es angosta y el PDF la parte en
        # dos renglones («F_FACTUR A»), así que nunca aparece entera.
        assert sum(pagina.count("ENTIDAD") for pagina in paginas) >= len(paginas) - 1
        for pagina in paginas:
            assert pagina.count("ENTIDAD") <= 1

    def test_las_facturas_cortas_no_cambian(self):
        motivos = ["FALTA FURIPS FIRMADO", "FALTA EPICRISIS // FALTA FACTURA ELECTRONICA"]
        texto = _todo(_pdf(motivos))
        assert "FALTA FURIPS FIRMADO" in texto
        assert "1- FALTA EPICRISIS" in texto and "2- FALTA FACTURA ELECTRONICA" in texto


class TestSoloUnDatoAbsurdoSeRecorta:
    def test_el_tope_es_de_veinte_mil_letras(self):
        assert MAX_LETRAS_MOTIVO == 20000

    def test_y_cuando_recorta_lo_dice(self):
        texto = _todo(_pdf(["DATO " * 5000]))
        assert "texto recortado" in texto
