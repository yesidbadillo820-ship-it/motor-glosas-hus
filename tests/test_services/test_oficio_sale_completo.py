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
    SEPARADOR_OBSERVACIONES,
    generar_pdf_oficio_devolucion,
    motivo_para_pdf,
    partes_del_motivo,
)
from app.services.tabla_pdf_entre_hojas import MINIMO_AL_PARTIR, clase_tabla_entre_hojas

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
        pdf = _pdf(motivos)
        texto = _todo(pdf)
        assert "texto recortado" not in texto
        assert all(f"FIN{n}" in texto for n in range(12))
        # La tabla se parte en muchas hojas: el total, la nota y las firmas
        # salen una sola vez, después de la última factura (12 x 20.392.732).
        ultima = _paginas(pdf)[-1]
        assert "TOTAL — 12 factura(s) $ 244.712.784" in ultima
        assert "NOTA:" in ultima and "RECIBIDO" in ultima
        assert texto.count("TOTAL —") == 1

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
    """El tope es para la factura entera, no un cupo por observación.

    El defecto de Yesid fue justamente el reparto por partes iguales: el texto
    entero cabía, pero a cada observación le tocaba un pedazo. Subir el tope sin
    quitar el reparto dejaba el mismo defecto con 10 o más observaciones.
    """

    def test_cinco_observaciones_de_tres_mil_letras_salen_enteras(self):
        partes = [("FALTA EL SOPORTE. " * 166) + f"FIN{n}" for n in range(5)]
        salida = motivo_para_pdf(SEPARADOR_OBSERVACIONES.join(partes))
        assert "texto recortado" not in salida
        assert all(f"FIN{n}" in salida for n in range(5))

    def test_diez_observaciones_con_una_larga_salen_enteras(self):
        partes = [f"FALTA EL SOPORTE {n}" for n in range(9)]
        partes.append(("REVISAR EL MENSAJE DEL SIA. " * 80) + "FINLARGA")
        motivo = SEPARADOR_OBSERVACIONES.join(partes)
        assert 2000 < len(motivo) < MAX_LETRAS_MOTIVO
        assert "texto recortado" not in motivo_para_pdf(motivo)
        assert "FINLARGA" in _todo(_pdf([motivo]))

    def test_y_cuando_recorta_lo_dice(self):
        texto = _todo(_pdf(["DATO " * 5000]))
        assert "texto recortado" in texto

    def test_cuenta_y_corta_lo_que_escribio_el_auditor_no_el_texto_escapado(self):
        """Antes se cortaba el texto ya escapado: un «&» contaba como cinco
        letras y el corte podía caer dentro de un «&amp;» («AAAA&a;…»)."""
        original = "A" * (MAX_LETRAS_MOTIVO - 2) + "&&&&&"
        salida = motivo_para_pdf(original)
        sobran = len(original) - MAX_LETRAS_MOTIVO
        assert f"[texto recortado: {sobran} letras más en el sistema]" in salida
        corte = salida.split("…")[0]
        assert corte.endswith("A&amp;&amp;")
        assert "&a…" not in salida and "&am…" not in salida


ENTIDAD_LARGA = "ADMINISTRADORA DE LOS RECURSOS DEL SISTEMA GENERAL DE SEGURIDAD SOCIAL EN SALUD"


class TestUnaFacturaQueCabeEnUnaHojaNoSeParte:
    """La revisión en contra del 21-10 lo encontró en el primer arreglo: partiendo
    cualquier fila, una factura corta del ADRES dejaba «EN SALUD» suelto arriba
    de la hoja siguiente, sin número de factura. Pasaba en 18 de 64 oficios de
    facturas normales que ocupaban dos hojas."""

    def test_las_facturas_cortas_pasan_enteras_a_la_hoja_siguiente(self):
        for palabras in range(0, 320, 20):  # mueve dónde cae el salto de hoja
            primera = " ".join(f"P{i:04d}" for i in range(palabras))
            motivos = [primera] + ["FALTA FURIPS FIRMADO"] * 20
            for n, pagina in enumerate(_paginas(_pdf(motivos)), 1):
                assert pagina.count("ADMINISTRADORA") == pagina.count("EN SALUD"), (palabras, n)
                assert pagina.count("ENTIDAD") <= 1, (palabras, n)


class TestLaContinuacionNoQuedaDeUnRenglon:
    """Lo que sigue de una factura partida trae por lo menos tres renglones.

    reportlab solo protege el pedazo de arriba (`splitInRow`); el de abajo podía
    quedar de una sola frase, sin número de factura, arriba de la hoja
    siguiente. Se prueba la tabla directamente, cortándola a todas las alturas.
    """

    def test_a_cualquier_altura(self):
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.platypus import Paragraph

        st = ParagraphStyle("c", fontName="Helvetica", fontSize=7.5, leading=9)
        Tabla = clase_tabla_entre_hojas(530.0)
        larga = Paragraph("VERIFICAR Y CORREGIR EL CAMPO DEL FURIPS. " * 120, st)
        filas = [
            [Paragraph("No.", st), Paragraph("MOTIVO", st)],
            [Paragraph("1", st), Paragraph("FALTA FURIPS", st)],
            [Paragraph("2", st), larga],
            [Paragraph("TOTAL", st), Paragraph("", st)],
        ]
        partidas = 0
        for alto in range(60, 530, 3):
            t = Tabla(
                filas,
                colWidths=[40, 180],
                repeatRows=1,
                splitByRow=0,
                splitInRow=MINIMO_AL_PARTIR,
            )
            partes = t.split(220, alto)
            resto = t._continuacion(partes)
            if resto is not None:
                partidas += 1
                assert resto >= MINIMO_AL_PARTIR, alto
        assert partidas > 50  # de verdad se partió en casi todas las alturas


class TestElColorEsDeLaFactura:
    """Una factura partida conserva su color en las dos hojas.

    ROWBACKGROUNDS vuelve a empezar en cada hoja: la factura 2 salía azul en la
    primera y blanca en la continuación, y parecía otra factura."""

    AZUL = (0xEE / 255, 0xF3 / 255, 0xFB / 255)

    def _azul_en(self, pagina) -> bool:
        return any(
            d.get("fill") and all(abs(a - b) < 0.01 for a, b in zip(d["fill"], self.AZUL))
            for d in pagina.get_drawings()
        )

    def test_la_continuacion_de_una_factura_azul_sigue_azul(self):
        import pymupdf

        larga = ("VERIFICAR Y CORREGIR EL CAMPO DEL FURIPS. " * 110) + "FIN-DOS"
        pdf = _pdf(["FALTA FURIPS FIRMADO", larga])
        hojas = list(pymupdf.open(stream=pdf))
        assert len(hojas) >= 2
        assert "FIN-DOS" in "".join(h.get_text() for h in hojas)
        assert "HUS900001" not in hojas[1].get_text()  # la hoja 2 es la continuación
        assert self._azul_en(hojas[1])
