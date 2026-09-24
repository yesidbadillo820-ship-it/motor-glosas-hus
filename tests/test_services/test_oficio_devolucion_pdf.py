"""Tests del PDF del oficio de devolución de pre-auditoría.

Cubre el encabezado de trazabilidad que pidió el auditor: cuándo se recibió
el oficio (con hora), cuándo se generó el documento y cuántos días completos
pasaron entre lo uno y lo otro.
"""

from __future__ import annotations

import re
from datetime import datetime
from io import BytesIO

from app.core.tz import TZ_BOGOTA
from app.services.oficio_devolucion_pdf import generar_pdf_oficio_devolucion


def _texto(pdf: bytes) -> str:
    """Texto del PDF con los espacios normalizados.

    reportlab parte las líneas donde le conviene, así que sin normalizar
    'Oficio recibido: 22/07/2026 14:35' puede salir cortado y las
    comparaciones fallarían por un salto de línea.
    """
    from PyPDF2 import PdfReader

    crudo = "".join(p.extract_text() or "" for p in PdfReader(BytesIO(pdf)).pages)
    return re.sub(r"\s+", " ", crudo)


FACTURAS = [
    {
        "envio": "231323",
        "factura": "HUS0000533983",
        "fecha_factura": datetime(2026, 7, 6),
        "valor": 767000,
        "nit": "860002180",
        "entidad": "SEGUROS COMERCIALES BOLIVAR S.A.",
        "oficio": "FHUS-AS-I01054-26",
        "motivo_devolucion": "SIN SOPORTES",
    }
]


def _pdf(recibido, generado):
    return generar_pdf_oficio_devolucion(
        consecutivo="DEV-PRE-AUD-0001-2026",
        fecha_generado=generado,
        numero_radicado="FHUS-AS-I01054-26",
        facturas=FACTURAS,
        generado_por="YESID PEREZ",
        fecha_recibido=recibido,
    )


class TestEncabezadoTrazabilidad:
    def test_muestra_recepcion_generacion_y_dias(self):
        """El caso del oficio real: 22/07 2:35 p.m. → 24/07 11:23 a.m."""
        pdf = _pdf(
            datetime(2026, 7, 22, 14, 35, tzinfo=TZ_BOGOTA),
            datetime(2026, 7, 24, 11, 23, tzinfo=TZ_BOGOTA),
        )
        t = _texto(pdf)
        assert "Oficio recibido: 22/07/2026 14:35" in t
        assert "Generado: 24/07/2026 11:23" in t
        # 44h 48m = 1 día completo, no 2 (aunque el calendario cambió dos veces)
        assert "Transcurridos: 1 día" in t

    def test_menos_de_24_horas_dice_cero_dias(self):
        pdf = _pdf(
            datetime(2026, 7, 20, 23, 0, tzinfo=TZ_BOGOTA),
            datetime(2026, 7, 21, 8, 0, tzinfo=TZ_BOGOTA),
        )
        assert "Transcurridos: 0 días" in _texto(pdf)

    def test_plural_con_varios_dias(self):
        pdf = _pdf(
            datetime(2026, 7, 1, 8, 0, tzinfo=TZ_BOGOTA),
            datetime(2026, 7, 11, 9, 0, tzinfo=TZ_BOGOTA),
        )
        assert "Transcurridos: 10 días" in _texto(pdf)

    def test_sin_fecha_de_recepcion_no_inventa_dias(self):
        """Oficios viejos sin hora de recibido: se omiten las dos líneas en
        vez de imprimir un cero que no significa nada."""
        pdf = _pdf(None, datetime(2026, 7, 24, 11, 23, tzinfo=TZ_BOGOTA))
        t = _texto(pdf)
        assert "Oficio recibido:" not in t
        assert "Transcurridos:" not in t
        assert "Generado: 24/07/2026 11:23" in t

    def test_el_resto_del_oficio_sigue_igual(self):
        """El encabezado nuevo no desplazó ni rompió el contenido."""
        pdf = _pdf(
            datetime(2026, 7, 22, 14, 35, tzinfo=TZ_BOGOTA),
            datetime(2026, 7, 24, 11, 23, tzinfo=TZ_BOGOTA),
        )
        t = _texto(pdf)
        assert "DEV-PRE-AUD-0001-2026" in t
        assert "HUS0000533983" in t
        assert "SIN SOPORTES" in t
        assert "YUDY ALEXANDRA AMAYA GUTIERREZ" in t
        assert "YESID PEREZ" in t


class TestColumnaAuditorPorFactura:
    """23-09-2026: un oficio puede juntar facturas que auditó gente distinta
    — el código de `generado_por` es solo de quien GENERA el documento
    completo, no de quien decidió cada factura. Cada fila lleva su propio
    `auditor_codigo`, ya resuelto por quien llama (este módulo solo lo
    imprime, igual que ya hace con nit/entidad/valor)."""

    def _pdf_dos_facturas(self, codigo_1, codigo_2):
        facturas = [
            dict(FACTURAS[0], factura="HUS0000521070", auditor_codigo=codigo_1),
            dict(FACTURAS[0], factura="HUS0000521680", auditor_codigo=codigo_2),
        ]
        return generar_pdf_oficio_devolucion(
            consecutivo="DEV-PRE-AUD-0001-2026",
            fecha_generado=datetime(2026, 7, 24, 11, 23, tzinfo=TZ_BOGOTA),
            numero_radicado="FHUS-AS-I01054-26",
            facturas=facturas,
            generado_por="COORDINADOR",
            fecha_recibido=None,
        )

    def test_trae_la_columna_auditor(self):
        t = _texto(self._pdf_dos_facturas("glosashus11", "glosashus09"))
        assert "AUDITOR" in t

    def test_cada_factura_lleva_el_codigo_de_quien_la_audito_a_ella(self):
        """No el de quien generó el oficio: cada fila, el suyo."""
        t = self._texto_ordenado("glosashus11", "glosashus09")
        # HUS...070 la auditó glosashus11; HUS...680 la auditó glosashus09.
        # Las dos filas están, cada código pegado a SU factura, en orden.
        i_f1 = t.index("HUS0000521070")
        i_c1 = t.index("glosashus11")
        i_f2 = t.index("HUS0000521680")
        i_c2 = t.index("glosashus09")
        assert i_f1 < i_c1 < i_f2 < i_c2

    def _texto_ordenado(self, codigo_1, codigo_2):
        return _texto(self._pdf_dos_facturas(codigo_1, codigo_2))

    def test_sin_codigo_no_deja_la_celda_vacia(self):
        """Si no se pudo resolver el código, quien llama pasa el nombre tal
        cual (mismo respaldo que ya usa `generado_por`) — nunca nada vacío.
        La columna es angosta a propósito (los códigos son cortos): un
        nombre completo puede partirse ahí en varias líneas —incluso a
        media palabra—, así que solo se comprueba que el arranque del
        nombre aparece, no el texto exacto de un tirón."""
        t = _texto(self._pdf_dos_facturas("glosashus11", "EQUIPO ASEGURADORAS"))
        assert "EQUIPO" in t
