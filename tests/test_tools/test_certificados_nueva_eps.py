"""Certificados de radicación de NUEVA EPS (FACTRAMED): el robot que los baja
(tools/descargar_certificados_nueva_eps.py) y el consolidado en Excel
(tools/consolidar_certificados_nueva_eps.py). Lo pidió Yesid el 03-12-2026.

Cuatro clases de pruebas:
- el certificado real del lote 657906 (03-12-2026), como lo lee pdfplumber, sin el
  nombre de quien radicó. Es el caso real del mandamiento 12;
- los tres certificados que no son el de siempre, también reales y del 03-12-2026: el
  vacío (lote 114069), el que trae todas sus facturas como NO RADICADAS (115375) y el de
  notas de ajuste (314755). Al terminar la segunda cuenta no cuadraban 207 de 5.686;
- certificados armados a propósito con reportlab: varias páginas, el valor en el
  renglón de abajo, facturas no radicadas, totales que no cuadran, y la tabla de las
  notas de ajuste con sus celdas;
- el robot completo con un Chromium de verdad contra un portal de mentiras, servido
  en 127.0.0.1 como los pantallazos del 03-12-2026: la entrada a mano, «Confirmo
  lectura», Mis Radicaciones con sus fechas y su tabla por páginas, el «Resumen» con
  «Acciones» y la descarga. Se saltan si no hay playwright.
"""

from __future__ import annotations

import io
import json
import re
import sys
import threading
import time
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import openpyxl
import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import consolidar_certificados_nueva_eps as cons  # noqa: E402
import descargar_certificados_nueva_eps as bot  # noqa: E402
import responder_glosas_nueva_eps as nep  # noqa: E402

# El certificado real del lote 657906 (03-12-2026), páginas 1 a 4, como lo saca
# pdfplumber. Solo se cambió el nombre de quien radicó.
TEXTO_REAL_657906 = (
    "CERTIFICADO DE ENTIDAD: 680010079201\nLOTE: 657906\nRADICACIÓN\nLote radicación 657906\n"
    "Código de habilitación\n680010079201\nFecha radicación\n11/5/2026 7:45:53 AM\n"
    "Cantidad de facturas\n18\nTotal Radicado da955a50-6dbe-4ee0-b3e4-92948cdf4037\n"
    "$ 6,516,200.00\nUsuario radica\n[USUARIO]\n- FACTURAS RADICADAS\n"
    "N. Radicado N. Factrura Razón social Valor Radicado\n"
    "FMED43200375 HUS578845 E.S.E. HOSPITAL UNIVERSITARIO DE $254,500.00\nSANTANDER\n"
    "FMED43200376 HUS578855 E.S.E. HOSPITAL UNIVERSITARIO DE $38,300.00\nSANTANDER\n"
    "FMED43200377 HUS578866 E.S.E. HOSPITAL UNIVERSITARIO DE $38,300.00\nSANTANDER\n"
    "FMED43200378 HUS578877 E.S.E. HOSPITAL UNIVERSITARIO DE $38,300.00\nSANTANDER\n"
    "FMED43200379 HUS578892 E.S.E. HOSPITAL UNIVERSITARIO DE $814,500.00\nSANTANDER\n"
    "FMED43200380 HUS578905 E.S.E. HOSPITAL UNIVERSITARIO DE $814,500.00\nSANTANDER\n"
    "FMED43200381 HUS578909 E.S.E. HOSPITAL UNIVERSITARIO DE $814,500.00\nSANTANDER\n"
    "FMED43200382 HUS578920 E.S.E. HOSPITAL UNIVERSITARIO DE $254,500.00\nSANTANDER\n"
    "FMED43200383 HUS578928 E.S.E. HOSPITAL UNIVERSITARIO DE $254,500.00\nSANTANDER\n"
    "FMED43200384 HUS578932 E.S.E. HOSPITAL UNIVERSITARIO DE $38,300.00\nSANTANDER\n"
    "FMED43200385 HUS578936 E.S.E. HOSPITAL UNIVERSITARIO DE $254,500.00\nSANTANDER\n"
    "Generado: 12/3/2026 9:26:08 AM\n1 de 6\n"
    "CERTIFICADO DE ENTIDAD: 680010079201\nLOTE: 657906\nRADICACIÓN\n"
    "FMED43200386 HUS579157 E.S.E. HOSPITAL UNIVERSITARIO DE $254,500.00\nSANTANDER\n"
    "FMED43200387 HUS579168 E.S.E. HOSPITAL UNIVERSITARIO DE $254,500.00\nSANTANDER\n"
    "FMED43200388 HUS579844 E.S.E. HOSPITAL UNIVERSITARIO DE $254,500.00\nSANTANDER\n"
    "FMED43200389 HUS579855 E.S.E. HOSPITAL UNIVERSITARIO DE $254,500.00\nSANTANDER\n"
    "FMED43200390 HUS579863 E.S.E. HOSPITAL UNIVERSITARIO DE $254,500.00\nSANTANDER\n"
    "FMED43200391 HUS579872 E.S.E. HOSPITAL UNIVERSITARIO DE $814,500.00\nSANTANDER\n"
    "FMED43200392 HUS579889 E.S.E. HOSPITAL UNIVERSITARIO DE $814,500.00\nSANTANDER\n"
    "$6,516,200.00\nGenerado: 12/3/2026 9:26:08 AM\n2 de 6\n"
    "CERTIFICADO DE ENTIDAD: 680010079201\nLOTE: 657906\nRADICACIÓN\n"
    "- FACTURAS NO RADICADAS\nValor Radicado\nN. Factrura Razón social\n"
    "Generado: 12/3/2026 9:26:08 AM\n3 de 6\n"
    "CERTIFICADO DE ENTIDAD: 680010079201\nLOTE: 657906\nRADICACIÓN\n- SOPORTES\n"
    "N. Factura Etiqueta Archivo Fecha Cargue\n"
    "HUS579872 CRC CRC_900006037_HUS579872.pdf 11/5/2026 7:45 AM\n"
    "HUS579889 CRC CRC_900006037_HUS579889.pdf 11/5/2026 7:45 AM\n"
    "Generado: 12/3/2026 9:26:08 AM\n4 de 6"
)
GUID_657906 = "da955a50-6dbe-4ee0-b3e4-92948cdf4037"
NOMBRE_657906 = f"Certificado_Radicacion_657906_{GUID_657906}.pdf"

# Los tres certificados reales que no cuadraban el 03-12-2026, enteros, como los saca
# pdfplumber. Solo se cambió el nombre de quien radicó.
#
# El VACÍO: sin fecha de radicación, sin «Total Radicado» y con las dos tablas en blanco,
# aunque dice «Cantidad de facturas: 12». Así venían 170 de los 192 de la muestra.
TEXTO_REAL_VACIO_114069 = (
    "CERTIFICADO DE ENTIDAD: 680010079201\nLOTE: 114069\nRADICACIÓN\nLote radicación 114069\n"
    "Código de habilitación\n680010079201\nFecha radicación\nCantidad de facturas\n12\n"
    "Total Radicado a23c04c5-c039-4c46-ba5f-50c7f5b8301a\nUsuario radica\n[USUARIO]\n"
    "- FACTURAS RADICADAS\nN. Radicado N. Factrura Razón social Valor Radicado\n"
    "Generado: 12/3/2026 11:20:48 AM\n1 de 3\n"
    "CERTIFICADO DE ENTIDAD: 680010079201\nLOTE: 114069\nRADICACIÓN\n"
    "- FACTURAS NO RADICADAS\nValor Radicado\nN. Factrura Razón social\n"
    "Generado: 12/3/2026 11:20:48 AM\n2 de 3\n"
    "CERTIFICADO DE ENTIDAD: 680010079201\nLOTE: 114069\nRADICACIÓN\n- SOPORTES\n"
    "N. Factura Etiqueta Archivo Fecha Cargue\nGenerado: 12/3/2026 11:20:48 AM\n3 de 3"
)
# El de TODAS NO RADICADAS (20 de los 192): sin fecha y sin total, y su única factura en
# la tabla de abajo. El primer valor en pesos del certificado es el de esa factura.
TEXTO_REAL_NO_RADICADAS_115375 = (
    "CERTIFICADO DE ENTIDAD: 680010079201\nLOTE: 115375\nRADICACIÓN\nLote radicación 115375\n"
    "Código de habilitación\n680010079201\nFecha radicación\nCantidad de facturas\n1\n"
    "Total Radicado 31ed90d4-dbe8-49a8-a24f-2d8c923a8398\nUsuario radica\n[USUARIO]\n"
    "- FACTURAS RADICADAS\nN. Radicado N. Factrura Razón social Valor Radicado\n"
    "Generado: 12/3/2026 11:21:27 AM\n1 de 3\n"
    "CERTIFICADO DE ENTIDAD: 680010079201\nLOTE: 115375\nRADICACIÓN\n"
    "- FACTURAS NO RADICADAS\nValor Radicado\nN. Factrura Razón social\n"
    "HUS440620 E.S.E. HOSPITAL UNIVERSITARIO DE SANTANDER $11,192,771.00\n$11,192,771.00\n"
    "Generado: 12/3/2026 11:21:27 AM\n2 de 3\n"
    "CERTIFICADO DE ENTIDAD: 680010079201\nLOTE: 115375\nRADICACIÓN\n- SOPORTES\n"
    "N. Factura Etiqueta Archivo Fecha Cargue\nGenerado: 12/3/2026 11:21:27 AM\n3 de 3"
)
# El de NOTAS DE AJUSTE (2 de los 192): otro título, y debajo de la factura, «Número
# nota:» y el número, que en la hoja se parte en dos renglones.
TEXTO_REAL_NOTA_314755 = (
    "CERTIFICADO DE\nENTIDAD: 680010079201\nRADICACIÓN\nLOTE: 314755\nNOTAS DE AJUSTE\n"
    "Lote radicación 314755\nCódigo de habilitación\n680010079201\nFecha radicación\n"
    "4/20/2026 8:50:34 AM\nCantidad de facturas\n1\n"
    "Total Radicado c85875c5-b3ab-4375-853f-99fc2b846d2b\n$ 15,575,701.00\n"
    "Usuario radica\n[USUARIO]\n- FACTURAS RADICADAS\n"
    "N. Radicado N. Factrura Razón social Valor Radicado\n"
    "FMED17364227 HUS484375 E.S.E. HOSPITAL UNIVERSITARIO DE $15,575,701.00\n"
    "Número nota: SANTANDER\nDGNA_\n170426082829263\n$15,575,701.00\n"
    "Generado: 12/3/2026 11:11:35 AM\n1 de 3\n"
    "CERTIFICADO DE\nENTIDAD: 680010079201\nRADICACIÓN\nLOTE: 314755\nNOTAS DE AJUSTE\n"
    "- FACTURAS NO RADICADAS\nValor Radicado\nN. Factrura Razón social\n"
    "Generado: 12/3/2026 11:11:35 AM\n2 de 3\n"
    "CERTIFICADO DE\nENTIDAD: 680010079201\nRADICACIÓN\nLOTE: 314755\nNOTAS DE AJUSTE\n"
    "- SOPORTES\nN. Factura Etiqueta Archivo Fecha Cargue\n"
    "Generado: 12/3/2026 11:11:35 AM\n3 de 3"
)
# Las celdas de la tabla de ese certificado, como las saca pdfplumber (extract_tables).
TABLA_REAL_NOTA_314755 = [
    ["N. Radicado", "N. Factrura", "Razón social", "Valor Radicado"],
    [
        "FMED17364227",
        "HUS484375\nNúmero nota:\nDGNA_\n170426082829263",
        "E.S.E. HOSPITAL UNIVERSITARIO DE\nSANTANDER",
        "$15,575,701.00",
    ],
    [None, None, None, "$15,575,701.00"],
]


# ─── El certificado real ────────────────────────────────────────────────────


class TestElCertificadoRealDelLote657906:
    def test_trae_las_18_facturas_con_radicado_factura_y_valor(self):
        cert = cons.leer_texto_certificado(TEXTO_REAL_657906, f"657906/{NOMBRE_657906}")
        assert cert.lote == "657906" and cert.lote_del_nombre == "657906"
        assert len(cert.radicadas) == 18 and cert.cantidad == 18
        primera, ultima = cert.radicadas[0], cert.radicadas[-1]
        assert (primera.radicado, primera.factura, primera.valor) == (
            "FMED43200375",
            "HUS578845",
            Decimal("254500.00"),
        )
        assert (ultima.radicado, ultima.factura, ultima.valor) == (
            "FMED43200392",
            "HUS579889",
            Decimal("814500.00"),
        )
        assert primera.razon_social == "E.S.E. HOSPITAL UNIVERSITARIO DE SANTANDER"

    def test_cuadra_con_el_total_y_la_cantidad_del_certificado(self):
        cert = cons.leer_texto_certificado(TEXTO_REAL_657906, NOMBRE_657906)
        assert cert.total == cert.total_tabla == cert.suma == Decimal("6516200.00")
        assert cert.cuadra and cert.problemas() == []
        assert cert.no_radicadas == [] and cert.sin_entender == []

    def test_la_fecha_viene_mes_dia_y_es_el_5_de_noviembre(self):
        """Mis Radicaciones dice 5/11/2026 para ese lote; el certificado, 11/5/2026 AM."""
        cert = cons.leer_texto_certificado(TEXTO_REAL_657906, NOMBRE_657906)
        assert cert.fecha_texto == "11/5/2026 7:45:53 AM"
        assert cert.fecha == datetime(2026, 11, 5, 7, 45, 53)

    def test_los_demas_datos_del_encabezado(self):
        cert = cons.leer_texto_certificado(TEXTO_REAL_657906, NOMBRE_657906)
        assert cert.codigo_habilitacion == "680010079201"
        assert cert.guid == GUID_657906
        assert cert.usuario == "[USUARIO]"

    def test_los_soportes_no_se_leen_como_facturas(self):
        cert = cons.leer_texto_certificado(TEXTO_REAL_657906, NOMBRE_657906)
        assert not any(f.factura == "HUS579872" and f.valor is None for f in cert.radicadas)
        assert all(f.radicado.startswith("FMED") for f in cert.radicadas)

    def test_es_un_certificado_de_facturas(self):
        cert = cons.leer_texto_certificado(TEXTO_REAL_657906, NOMBRE_657906)
        assert cert.que_es == "Facturas" and not cert.de_notas and not cert.sin_radicadas
        assert not any(f.con_nota or f.nota for f in cert.radicadas)


# ─── Los tres certificados reales que no son el de siempre (03-12-2026) ─────


class TestElCertificadoVacio:
    """Lote 114069: así lo entrega el portal. No es un error de lectura."""

    def test_no_trae_fecha_ni_total_ni_facturas(self):
        cert = cons.leer_texto_certificado(TEXTO_REAL_VACIO_114069, "114069/c.pdf")
        assert cert.lote == "114069" and cert.cantidad == 12
        assert cert.fecha is None and cert.fecha_texto == "" and cert.total is None
        assert cert.radicadas == [] and cert.no_radicadas == [] and cert.sin_entender == []
        assert cert.usuario == "[USUARIO]"

    def test_va_como_vacio_y_no_como_algo_que_no_cuadra(self):
        cert = cons.leer_texto_certificado(TEXTO_REAL_VACIO_114069, "114069/c.pdf")
        assert cert.vacio and cert.sin_radicadas and cert.que_es == "Vacío"
        assert cert.problemas() == [] and cert.cuadra

    def test_con_fecha_y_total_pero_sin_filas_si_es_para_revisar(self):
        """Si el certificado dice que radicó y no se le leyó ninguna factura, eso sí es
        un problema de lectura: no se esconde como «vacío»."""
        texto = TEXTO_REAL_VACIO_114069.replace(
            "Fecha radicación\nCantidad", "Fecha radicación\n4/20/2026 8:50:34 AM\nCantidad"
        ).replace("50c7f5b8301a\nUsuario", "50c7f5b8301a\n$ 5,000.00\nUsuario")
        cert = cons.leer_texto_certificado(texto, "114069/c.pdf")
        assert not cert.vacio and not cert.sin_radicadas
        problemas = cert.problemas()
        assert "no se leyó ninguna factura" in problemas
        assert "el certificado dice 12 facturas y se leyeron 0" in problemas

    def test_solo_con_la_fecha_tambien_es_para_revisar(self):
        texto = TEXTO_REAL_VACIO_114069.replace(
            "Fecha radicación\nCantidad", "Fecha radicación\n4/20/2026 8:50:34 AM\nCantidad"
        )
        cert = cons.leer_texto_certificado(texto, "114069/c.pdf")
        assert not cert.vacio and "no se leyó ninguna factura" in cert.problemas()

    def test_el_usuario_en_blanco_no_toma_el_renglon_de_abajo(self):
        texto = TEXTO_REAL_VACIO_114069.replace("Usuario radica\n[USUARIO]\n", "Usuario radica\n")
        assert cons.leer_texto_certificado(texto, "114069/c.pdf").usuario == ""


class TestElCertificadoConTodasNoRadicadas:
    """Lote 115375. El lector tomaba como «Total Radicado» los $ 11.192.771 de la factura
    NO radicada, y lo marcaba como «el total no cuadra con las filas»."""

    def test_el_total_radicado_no_es_el_valor_de_la_tabla_de_abajo(self):
        cert = cons.leer_texto_certificado(TEXTO_REAL_NO_RADICADAS_115375, "115375/c.pdf")
        assert cert.total is None and cert.fecha is None and cert.radicadas == []
        assert [(f.factura, f.valor) for f in cert.no_radicadas] == [
            ("HUS440620", Decimal("11192771.00"))
        ]

    def test_va_como_todas_no_radicadas_y_cuadra(self):
        cert = cons.leer_texto_certificado(TEXTO_REAL_NO_RADICADAS_115375, "115375/c.pdf")
        assert cert.solo_no_radicadas and cert.sin_radicadas and not cert.vacio
        assert cert.que_es == "Todas no radicadas"
        assert cert.cantidad == 1 and cert.problemas() == []

    def test_si_faltan_facturas_en_la_tabla_se_dice(self):
        texto = TEXTO_REAL_NO_RADICADAS_115375.replace(
            "Cantidad de facturas\n1\n", "Cantidad de facturas\n3\n"
        )
        cert = cons.leer_texto_certificado(texto, "115375/c.pdf")
        assert "el certificado dice 3 facturas y se leyeron 0" in cert.problemas()

    def test_con_total_radicado_y_sin_radicadas_no_cuadra(self):
        texto = TEXTO_REAL_NO_RADICADAS_115375.replace(
            "2d8c923a8398\nUsuario", "2d8c923a8398\n$ 500.00\nUsuario"
        )
        cert = cons.leer_texto_certificado(texto, "115375/c.pdf")
        assert cert.total == Decimal("500.00") and not cert.solo_no_radicadas
        assert "el Total Radicado es $ 500,00 y las filas suman $ 0,00" in cert.problemas()


class TestElCertificadoDeNotasDeAjuste:
    """Lote 314755: «CERTIFICADO DE RADICACIÓN NOTAS DE AJUSTE»."""

    NOTAS = {"FMED17364227": "DGNA_170426082829263"}

    def test_se_reconoce_por_el_titulo(self):
        cert = cons.leer_texto_certificado(TEXTO_REAL_NOTA_314755, "314755/c.pdf", self.NOTAS)
        assert cert.de_notas and cert.que_es == "Notas de ajuste" and cert.lote == "314755"
        assert cert.fecha == datetime(2026, 4, 20, 8, 50, 34)
        assert cert.cantidad == 1 and cert.codigo_habilitacion == "680010079201"
        assert cert.total == cert.total_tabla == cert.suma == Decimal("15575701.00")

    def test_la_fila_trae_radicado_factura_valor_y_el_numero_de_la_nota(self):
        cert = cons.leer_texto_certificado(TEXTO_REAL_NOTA_314755, "314755/c.pdf", self.NOTAS)
        (fila,) = cert.radicadas
        assert (fila.radicado, fila.factura, fila.valor) == (
            "FMED17364227",
            "HUS484375",
            Decimal("15575701.00"),
        )
        assert fila.con_nota and fila.nota == "DGNA_170426082829263"
        assert cons.es_nota(cert, fila)

    def test_el_titulo_y_el_numero_de_la_nota_no_ensucian_nada(self):
        """Antes «NOTAS DE AJUSTE» quedaba como renglón sin entender, y «Número nota:»,
        «DGNA_» y el número se pegaban a la razón social."""
        cert = cons.leer_texto_certificado(TEXTO_REAL_NOTA_314755, "314755/c.pdf", self.NOTAS)
        assert cert.sin_entender == [] and cert.no_radicadas == []
        assert cert.radicadas[0].razon_social == "E.S.E. HOSPITAL UNIVERSITARIO DE SANTANDER"
        assert cert.problemas() == [] and cert.cuadra

    def test_sin_el_numero_de_la_nota_va_a_revisar(self):
        """El número no se arma con los pedazos del texto: o sale de la celda, o se dice."""
        cert = cons.leer_texto_certificado(TEXTO_REAL_NOTA_314755, "314755/c.pdf")
        assert cert.radicadas[0].nota == ""
        assert cert.problemas() == ["notas de ajuste sin el número de la nota: FMED17364227"]

    def test_el_numero_sale_de_la_celda_de_la_tabla(self):
        assert cons._notas_de_las_tablas([TABLA_REAL_NOTA_314755]) == self.NOTAS
        assert cons._notas_de_las_tablas([]) == {}
        assert cons._notas_de_las_tablas([[["FMED1", "HUS1", "X", "$1.00"], ["solo"], None]]) == {}

    def test_dos_notas_seguidas(self):
        """Armado con el mismo orden de renglones del real: la segunda fila corta el
        número de la primera, y el total de la tabla sigue leyéndose."""
        texto = TEXTO_REAL_NOTA_314755.replace(
            "DGNA_\n170426082829263\n$15,575,701.00\n",
            "DGNA_\n170426082829263\n"
            "FMED17364228 HUS484376 E.S.E. HOSPITAL UNIVERSITARIO DE $1,000.00\n"
            "Número nota: SANTANDER\nDGNA_\n170426082829264\n$15,576,701.00\n",
        ).replace("Cantidad de facturas\n1\n", "Cantidad de facturas\n2\n")
        texto = texto.replace("2b846d2b\n$ 15,575,701.00", "2b846d2b\n$ 15,576,701.00")
        notas = {**self.NOTAS, "FMED17364228": "DGNA_170426082829264"}
        cert = cons.leer_texto_certificado(texto, "314755/c.pdf", notas)
        assert [(f.radicado, f.factura, f.valor, f.nota) for f in cert.radicadas] == [
            ("FMED17364227", "HUS484375", Decimal("15575701.00"), "DGNA_170426082829263"),
            ("FMED17364228", "HUS484376", Decimal("1000.00"), "DGNA_170426082829264"),
        ]
        assert cert.total_tabla == Decimal("15576701.00") and cert.problemas() == []

    def test_la_lectura_guardada_conserva_la_nota(self):
        cert = cons.leer_texto_certificado(TEXTO_REAL_NOTA_314755, "314755/c.pdf", self.NOTAS)
        otra = cons._de_json(json.loads(json.dumps(cons._a_json(cert))))
        assert otra == cert and otra.de_notas and otra.radicadas[0].nota == "DGNA_170426082829263"


# ─── Piezas sueltas del consolidado ─────────────────────────────────────────


@pytest.mark.parametrize(
    ("texto", "valor"),
    [
        ("$254,500.00", Decimal("254500.00")),
        ("$ 6,516,200.00", Decimal("6516200.00")),
        ("$ 6.516.200,00", Decimal("6516200.00")),
        ("$1,234", Decimal("1234")),
        ("$1.234", Decimal("1234")),
        ("$12.5", Decimal("12.5")),
        ("$ -1,000.50", Decimal("-1000.50")),
        ("$0.00", Decimal("0.00")),
        ("", None),
        ("$", None),
    ],
)
def test_a_pesos(texto, valor):
    assert cons.a_pesos(texto) == valor


@pytest.mark.parametrize(
    ("factura", "dgh"),
    [("HUS578845", "HUS0000578845"), ("HUS0000578845", "HUS0000578845"), ("FE123", "FE123")],
)
def test_factura_como_en_dinamica(factura, dgh):
    assert cons.factura_dgh(factura) == dgh


@pytest.mark.parametrize(
    ("texto", "generado", "fecha"),
    [
        ("11/5/2026 7:45:53 AM", None, datetime(2026, 11, 5, 7, 45, 53)),
        ("11/5/2026 7:45:53 PM", None, datetime(2026, 11, 5, 19, 45, 53)),
        ("12/25/2025 12:10:00 AM", None, datetime(2025, 12, 25, 0, 10)),
        # Si un número pasa de 12, manda: 25/12 es día/mes aunque el resto sea mes/día.
        ("25/12/2025 8:00:00", None, datetime(2025, 12, 25, 8, 0)),
        # Ambigua, pero el «Generado» prueba día/mes.
        ("3/4/2026 8:00:00", (15, 4), datetime(2026, 4, 3, 8, 0)),
        ("3/4/2026 8:00:00", (4, 15), datetime(2026, 3, 4, 8, 0)),
        ("31/31/2026", None, None),
        ("sin fecha", None, None),
    ],
)
def test_leer_fecha(texto, generado, fecha):
    assert cons.leer_fecha(texto, generado) == fecha


def test_lo_que_no_es_un_certificado_se_dice():
    cert = cons.leer_texto_certificado("FACTURA ELECTRONICA DE VENTA HUS578845", "otro.pdf")
    assert cert.error == "no es un certificado de radicación de FACTRAMED"
    assert cert.problemas() == [cert.error]


def test_lo_que_no_cuadra_queda_dicho():
    texto = TEXTO_REAL_657906.replace(
        "$814,500.00\nSANTANDER\n$6,516,200.00", "$1.00\nSANTANDER\n$6,516,200.00"
    )
    cert = cons.leer_texto_certificado(texto, NOMBRE_657906)
    problemas = " | ".join(cert.problemas())
    assert not cert.cuadra
    assert "el Total Radicado es $ 6.516.200,00 y las filas suman $ 5.701.701,00" in problemas


def test_el_archivo_de_otro_lote_se_dice():
    cert = cons.leer_texto_certificado(TEXTO_REAL_657906, "Certificado_Radicacion_657999_x.pdf")
    assert "el archivo dice lote 657999 y el certificado 657906" in cert.problemas()


# ─── Certificados armados con reportlab ─────────────────────────────────────


def _pesos_us(valor: Decimal) -> str:
    return f"${valor:,.2f}"


def pdf_de_certificado(
    lote: str,
    guid: str,
    filas: list[tuple[str, str, Decimal]],
    fecha: str = "11/5/2026 7:45:53 AM",
    no_radicadas: tuple[tuple[str, Decimal], ...] = (),
    valor_abajo: bool = False,
    cantidad: int | None = None,
    por_pagina: int = 12,
    sin_fecha_ni_total: bool = False,
) -> bytes:
    """Un certificado como el de FACTRAMED: renglones en el mismo orden, con encabezado
    y pie en cada página. Con `sin_fecha_ni_total` sale como los del 03-12-2026 que no
    radicaron nada: sin la fecha, sin el «Total Radicado» y sin el total de la tabla."""
    from reportlab.lib.pagesizes import letter  # noqa: PLC0415
    from reportlab.pdfgen import canvas  # noqa: PLC0415

    total = sum((v for _, _, v in filas), Decimal(0))
    salida = io.BytesIO()
    lienzo = canvas.Canvas(salida, pagesize=letter)
    estado = {"y": 740, "pagina": 1}

    def encabezado() -> None:
        for texto in ("CERTIFICADO DE ENTIDAD: 680010079201", f"LOTE: {lote}", "RADICACIÓN"):
            renglon(texto, saltar=False)

    def pie() -> None:
        lienzo.drawString(300, 40, "Generado: 12/3/2026 9:26:08 AM")
        lienzo.drawString(500, 28, f"{estado['pagina']} de 9")

    def renglon(texto: str, saltar: bool = True) -> None:
        if saltar and estado["y"] < 80:
            pie()
            lienzo.showPage()
            estado["y"], estado["pagina"] = 740, estado["pagina"] + 1
            encabezado()
        lienzo.setFont("Helvetica", 9)
        lienzo.drawString(40, estado["y"], texto)
        estado["y"] -= 14

    encabezado()
    for texto in (
        f"Lote radicación {lote}",
        "Código de habilitación",
        "680010079201",
        "Fecha radicación",
        "" if sin_fecha_ni_total else fecha,
        "Cantidad de facturas",
        str(cantidad if cantidad is not None else len(filas) + len(no_radicadas)),
        f"Total Radicado {guid}",
        "" if sin_fecha_ni_total else f"$ {total:,.2f}",
        "Usuario radica",
        "[USUARIO]",
        "- FACTURAS RADICADAS",
        "N. Radicado N. Factrura Razón social Valor Radicado",
    ):
        if texto:
            renglon(texto)
    for i, (radicado, factura, valor) in enumerate(filas, 1):
        if valor_abajo:
            renglon(f"{radicado} {factura} E.S.E. HOSPITAL UNIVERSITARIO DE")
            renglon(f"SANTANDER {_pesos_us(valor)}")
        else:
            renglon(f"{radicado} {factura} E.S.E. HOSPITAL UNIVERSITARIO DE {_pesos_us(valor)}")
            renglon("SANTANDER")
        if i % por_pagina == 0:
            estado["y"] = 70  # fuerza el salto de página
    if not sin_fecha_ni_total:
        renglon(_pesos_us(total))
    renglon("- FACTURAS NO RADICADAS")
    renglon("Valor Radicado")
    renglon("N. Factrura Razón social")
    for factura, valor in no_radicadas:
        renglon(f"{factura} E.S.E. HOSPITAL UNIVERSITARIO DE {_pesos_us(valor)}")
        renglon("SANTANDER")
    if no_radicadas:  # como en el real: el total de la tabla, debajo de la última
        renglon(_pesos_us(sum((v for _, v in no_radicadas), Decimal(0))))
    renglon("- SOPORTES")
    renglon("N. Factura Etiqueta Archivo Fecha Cargue")
    for _, factura, _ in filas[:3]:
        renglon(f"{factura} FEV FEV_900006037_{factura}.pdf 11/5/2026 7:45 AM")
    pie()
    lienzo.save()
    return salida.getvalue()


def pdf_de_notas(
    lote: str,
    guid: str,
    notas: list[tuple[str, str, str, Decimal]],
    fecha: str = "4/20/2026 8:50:34 AM",
) -> bytes:
    """Un certificado de «RADICACIÓN NOTAS DE AJUSTE» como el del lote 314755: la tabla
    con sus rayas y, en la celda de la factura, «Número nota:» y el número partido en dos
    renglones. `notas` es (radicado, factura, número de la nota, valor)."""
    from reportlab.lib import colors  # noqa: PLC0415
    from reportlab.lib.pagesizes import letter  # noqa: PLC0415
    from reportlab.pdfgen import canvas  # noqa: PLC0415
    from reportlab.platypus import Table, TableStyle  # noqa: PLC0415

    total = sum((v for *_, v in notas), Decimal(0))
    salida = io.BytesIO()
    lienzo = canvas.Canvas(salida, pagesize=letter)
    lienzo.setFont("Helvetica", 9)
    y = 740
    for texto in (
        "CERTIFICADO DE",
        "ENTIDAD: 680010079201",
        "RADICACIÓN",
        f"LOTE: {lote}",
        "NOTAS DE AJUSTE",
        f"Lote radicación {lote}",
        "Código de habilitación",
        "680010079201",
        "Fecha radicación",
        fecha,
        "Cantidad de facturas",
        str(len(notas)),
        f"Total Radicado {guid}",
        f"$ {total:,.2f}",
        "Usuario radica",
        "[USUARIO]",
        "- FACTURAS RADICADAS",
    ):
        lienzo.drawString(40, y, texto)
        y -= 14
    celdas = [["N. Radicado", "N. Factrura", "Razón social", "Valor Radicado"]]
    for radicado, factura, numero, valor in notas:
        medio = numero.index("_") + 1
        celdas.append(
            [
                radicado,
                f"{factura}\nNúmero nota:\n{numero[:medio]}\n{numero[medio:]}",
                "E.S.E. HOSPITAL UNIVERSITARIO DE\nSANTANDER",
                _pesos_us(valor),
            ]
        )
    celdas.append(["", "", "", _pesos_us(total)])
    tabla = Table(celdas, colWidths=[80, 110, 240, 100])
    tabla.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -2), 0.5, colors.grey),
                ("BOX", (3, -1), (3, -1), 0.5, colors.grey),
                ("FONT", (0, 0), (-1, -1), "Helvetica", 9),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    _, alto = tabla.wrapOn(lienzo, 530, 400)
    tabla.drawOn(lienzo, 40, y - alto)
    lienzo.drawString(300, 40, "Generado: 12/3/2026 11:11:35 AM")
    lienzo.drawString(500, 28, "1 de 3")
    for pagina, seccion in ((2, "- FACTURAS NO RADICADAS"), (3, "- SOPORTES")):
        lienzo.showPage()
        lienzo.setFont("Helvetica", 9)
        y = 740
        for texto in (
            "CERTIFICADO DE",
            "ENTIDAD: 680010079201",
            "RADICACIÓN",
            f"LOTE: {lote}",
            "NOTAS DE AJUSTE",
            seccion,
        ):
            lienzo.drawString(40, y, texto)
            y -= 14
        lienzo.drawString(300, 40, "Generado: 12/3/2026 11:11:35 AM")
        lienzo.drawString(500, 28, f"{pagina} de 3")
    lienzo.save()
    return salida.getvalue()


def _filas(
    n: int, primera: int = 43200375, factura: int = 578845
) -> list[tuple[str, str, Decimal]]:
    valores = [Decimal("254500.00"), Decimal("38300.00"), Decimal("814500.00")]
    return [(f"FMED{primera + i}", f"HUS{factura + i * 11}", valores[i % 3]) for i in range(n)]


def _poner(base: Path, lote: str, contenido: bytes, guid: str = "") -> Path:
    guid = guid or str(uuid.uuid4())
    ruta = base / lote / f"Certificado_Radicacion_{lote}_{guid}.pdf"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(contenido)
    return ruta


class TestCertificadosArmados:
    def test_varias_paginas_y_el_valor_en_el_renglon_de_abajo(self, tmp_path):
        filas = _filas(30)
        ruta = _poner(
            tmp_path, "700001", pdf_de_certificado("700001", GUID_657906, filas, valor_abajo=True)
        )
        cert = cons.leer_certificado(ruta, tmp_path)
        assert [(f.radicado, f.factura, f.valor) for f in cert.radicadas] == filas
        assert cert.cuadra, cert.problemas()

    def test_las_no_radicadas_van_aparte(self, tmp_path):
        filas = _filas(3)
        pdf = pdf_de_certificado(
            "700002", GUID_657906, filas, no_radicadas=(("HUS590001", Decimal("100.00")),)
        )
        cert = cons.leer_certificado(_poner(tmp_path, "700002", pdf), tmp_path)
        assert len(cert.radicadas) == 3 and cert.cantidad == 4
        assert [(f.factura, f.valor) for f in cert.no_radicadas] == [
            ("HUS590001", Decimal("100.00"))
        ]
        assert cert.cuadra, cert.problemas()

    def test_la_cantidad_que_no_cuadra(self, tmp_path):
        pdf = pdf_de_certificado("700003", GUID_657906, _filas(3), cantidad=5)
        cert = cons.leer_certificado(_poner(tmp_path, "700003", pdf), tmp_path)
        assert "el certificado dice 5 facturas y se leyeron 3" in cert.problemas()

    def test_un_pdf_danado_no_tumba_el_consolidado(self, tmp_path):
        ruta = _poner(tmp_path, "700004", b"%PDF-1.4 esto no es un pdf de verdad")
        cert = cons.leer_certificado(ruta, tmp_path)
        assert cert.error.startswith("no se pudo leer el PDF")

    def test_el_pdf_vacio(self, tmp_path):
        pdf = pdf_de_certificado("700005", GUID_657906, [], cantidad=12, sin_fecha_ni_total=True)
        cert = cons.leer_certificado(_poner(tmp_path, "700005", pdf), tmp_path)
        assert cert.vacio and cert.cantidad == 12 and cert.problemas() == []

    def test_el_pdf_con_todas_no_radicadas(self, tmp_path):
        pdf = pdf_de_certificado(
            "700006",
            GUID_657906,
            [],
            no_radicadas=(("HUS590001", Decimal("100.00")), ("HUS590002", Decimal("250.50"))),
            sin_fecha_ni_total=True,
        )
        cert = cons.leer_certificado(_poner(tmp_path, "700006", pdf), tmp_path)
        assert cert.solo_no_radicadas and cert.total is None and cert.problemas() == []
        assert [(f.factura, f.valor) for f in cert.no_radicadas] == [
            ("HUS590001", Decimal("100.00")),
            ("HUS590002", Decimal("250.50")),
        ]

    def test_el_pdf_de_notas_trae_el_numero_entero_de_la_celda(self, tmp_path):
        """El número va partido en dos renglones dentro de la celda («DGNA_» y los
        dígitos): se lee de la tabla del PDF, no de los renglones sueltos."""
        notas = [
            ("FMED17364227", "HUS484375", "DGNA_170426082829263", Decimal("15575701.00")),
            ("FMED17364228", "HUS484376", "DGNA_170426082829264", Decimal("1000.00")),
        ]
        ruta = _poner(tmp_path, "700007", pdf_de_notas("700007", GUID_657906, notas))
        texto, leidas = cons.leer_pdf(ruta)
        assert "Número nota:" in texto
        assert leidas == {
            "FMED17364227": "DGNA_170426082829263",
            "FMED17364228": "DGNA_170426082829264",
        }
        cert = cons.leer_certificado(ruta, tmp_path)
        assert cert.de_notas and cert.problemas() == [], cert.problemas()
        assert [(f.radicado, f.factura, f.nota, f.valor) for f in cert.radicadas] == notas

    def test_las_tablas_solo_se_sacan_si_hay_notas(self, tmp_path, monkeypatch):
        """Sacar las tablas es lo más lento de leer un PDF: en un certificado de facturas
        no se hace."""
        import pdfplumber.page  # noqa: PLC0415

        def no_debia(self, *a, **k):
            raise AssertionError("sacó las tablas de un certificado sin notas")

        monkeypatch.setattr(pdfplumber.page.Page, "extract_tables", no_debia)
        ruta = _poner(tmp_path, "700008", pdf_de_certificado("700008", GUID_657906, _filas(3)))
        assert cons.leer_certificado(ruta, tmp_path).cuadra

    def test_si_la_tabla_del_pdf_falla_la_nota_queda_para_revisar(self, tmp_path, monkeypatch):
        import pdfplumber.page  # noqa: PLC0415

        def falla(self, *a, **k):
            raise RuntimeError("sin rayas")

        monkeypatch.setattr(pdfplumber.page.Page, "extract_tables", falla)
        notas = [("FMED17364227", "HUS484375", "DGNA_170426082829263", Decimal("500.00"))]
        ruta = _poner(tmp_path, "700009", pdf_de_notas("700009", GUID_657906, notas))
        cert = cons.leer_certificado(ruta, tmp_path)
        assert [(f.radicado, f.factura, f.valor) for f in cert.radicadas] == [
            ("FMED17364227", "HUS484375", Decimal("500.00"))
        ]
        assert cert.problemas() == ["notas de ajuste sin el número de la nota: FMED17364227"]


class TestElExcelConsolidado:
    @pytest.fixture
    def carpeta(self, tmp_path):
        _poner(
            tmp_path,
            "700010",
            pdf_de_certificado(
                "700010",
                "a" * 8 + "-1111-2222-3333-" + "b" * 12,
                _filas(4),
                fecha="11/20/2025 3:15:00 PM",
            ),
        )
        _poner(
            tmp_path,
            "700011",
            pdf_de_certificado(
                "700011",
                str(uuid.uuid4()),
                _filas(2, primera=43300000, factura=600000),
                fecha="1/7/2026 9:00:00 AM",
            ),
        )
        # La misma factura radicada en dos lotes: va a REVISAR.
        _poner(
            tmp_path,
            "700012",
            pdf_de_certificado(
                "700012",
                str(uuid.uuid4()),
                [("FMED43400000", "HUS578845", Decimal("10.00"))],
                fecha="2/1/2026 9:00:00 AM",
            ),
        )
        (tmp_path / "otro.pdf").write_bytes(_pdf_cualquiera())
        return tmp_path

    def test_las_cuatro_columnas_pedidas_y_las_de_rastreo(self, carpeta):
        ruta, consolidado = cons.armar_consolidado(carpeta, carpeta / "c.xlsx")
        libro = openpyxl.load_workbook(ruta)
        assert libro.sheetnames == HOJAS
        hoja = libro["FACTURAS RADICADAS"]
        encabezados = [c.value for c in hoja[1]]
        assert encabezados[:4] == ["LOTE", "N. RADICADO", "N. FACTURA", "VALOR RADICADO"]
        filas = list(hoja.iter_rows(min_row=2, values_only=True))
        assert len(filas) == 7
        # Ordenadas por la fecha de radicación: primero el lote de noviembre de 2025.
        assert filas[0][:6] == (
            700010,
            "FMED43200375",
            "HUS578845",
            254500,
            datetime(2025, 11, 20, 15, 15),
            "HUS0000578845",
        )
        assert filas[-1][0] == 700012
        assert hoja.cell(row=2, column=7).hyperlink.target.startswith(
            "700010/Certificado_Radicacion_700010_"
        )
        assert hoja["D2"].number_format == cons.FORMATO_PESOS

    def test_resumen_y_revisar(self, carpeta):
        ruta, _ = cons.armar_consolidado(carpeta, carpeta / "c.xlsx")
        libro = openpyxl.load_workbook(ruta)
        resumen = list(libro["RESUMEN POR LOTE"].iter_rows(min_row=2, values_only=True))
        assert [(r[0], r[1], r[4], r[5], r[9]) for r in resumen] == [
            (700010, "Facturas", 4, 4, "SÍ"),
            (700011, "Facturas", 2, 2, "SÍ"),
            (700012, "Facturas", 1, 1, "SÍ"),
        ]
        revisar = list(libro["REVISAR"].iter_rows(min_row=2, values_only=True))
        assert revisar[0][0] == "FACTURA EN VARIOS LOTES"
        assert revisar[0][2] == "HUS0000578845: lotes 700010, 700012"
        assert any(r[0] == "NO ES UN CERTIFICADO" for r in revisar)

    def test_la_segunda_vez_no_relee_los_pdf(self, carpeta, monkeypatch):
        cons.armar_consolidado(carpeta, carpeta / "c.xlsx")
        lecturas = carpeta / "_robot" / "lecturas" / cons.VERSION_DEL_LECTOR
        assert len(list(lecturas.glob("*.json"))) == 4

        def no_debia(*a, **k):
            raise AssertionError("releyó un PDF que no cambió")

        monkeypatch.setattr(cons, "leer_pdf", no_debia)
        _, consolidado = cons.armar_consolidado(carpeta, carpeta / "c2.xlsx")
        assert len(consolidado.certificados) == 3

    def test_la_lectura_de_otra_version_no_se_usa_ni_se_pisa(self, carpeta):
        """Mientras una ventana sigue bajando con la versión anterior, el consolidado
        nuevo no le toca sus lecturas: cada versión guarda en su carpeta."""
        vieja = carpeta / "_robot" / "lecturas" / "700010__de-otra-version.json"
        vieja.parent.mkdir(parents=True)
        vieja.write_text('{"version": "03-12-2026-B", "huella": "x"}', encoding="utf-8")
        _, consolidado = cons.armar_consolidado(carpeta, carpeta / "c.xlsx")
        assert len(consolidado.certificados) == 3
        assert vieja.read_text(encoding="utf-8") == '{"version": "03-12-2026-B", "huella": "x"}'
        assert [p.name for p in (carpeta / "_robot" / "lecturas").iterdir() if p.is_dir()] == [
            cons.VERSION_DEL_LECTOR
        ]

    def test_una_version_nueva_del_programa_no_obliga_a_releer_los_pdf(self, carpeta, monkeypatch):
        """Las lecturas se guardan por la versión del LECTOR, no por la del programa. Si
        fueran la misma, cada versión nueva obligaba a releer todos los certificados: con
        7.671 lotes son de 5 a 10 minutos sin necesidad (03-12-2026)."""
        cons.armar_consolidado(carpeta, carpeta / "c.xlsx")
        monkeypatch.setattr(cons, "VERSION", "99-99-9999-Z")

        def no_debia(*a, **k):
            raise AssertionError("releyó un PDF que no cambió")

        monkeypatch.setattr(cons, "leer_pdf", no_debia)
        _, consolidado = cons.armar_consolidado(carpeta, carpeta / "c2.xlsx")
        assert len(consolidado.certificados) == 3

    def test_main_dice_las_cifras(self, carpeta, capsys):
        assert cons.main([str(carpeta)]) == 0
        salida = capsys.readouterr().out
        assert "Certificados leídos: 3" in salida and "Facturas radicadas: 7" in salida
        assert "Facturas que salen en más de un lote: 1" in salida
        assert list(carpeta.glob("CONSOLIDADO_CERTIFICADOS_NUEVA_EPS_*.xlsx"))

    def test_main_sin_certificados(self, tmp_path, capsys):
        assert cons.main([str(tmp_path)]) == 2
        assert "no hay ningún PDF" in capsys.readouterr().out

    def test_las_hojas_nuevas_dicen_que_no_hay_nada(self, carpeta):
        ruta, _ = cons.armar_consolidado(carpeta, carpeta / "c.xlsx")
        libro = openpyxl.load_workbook(ruta)
        assert libro["NOTAS DE AJUSTE"]["E2"].value == "Ningún certificado es de notas de ajuste."
        assert (
            libro["SIN FACTURAS RADICADAS"]["B2"].value
            == "Todos los certificados traen facturas radicadas."
        )


HOJAS = [
    "LEEME",
    "FACTURAS RADICADAS",
    "RESUMEN POR LOTE",
    "NOTAS DE AJUSTE",
    "SIN FACTURAS RADICADAS",
    "CRUCE DE LOTES VACÍOS",
    "FACTURAS DE LOTES SIN RADICAR",
    "NO RADICADAS",
    "REVISAR",
]


class TestElExcelConLosTresTiposDeCertificado:
    """Como quedó la carpeta el 03-12-2026: certificados de facturas, vacíos, con todas
    las facturas no radicadas y de notas de ajuste."""

    @pytest.fixture
    def carpeta(self, tmp_path):
        _poner(
            tmp_path,
            "700010",
            pdf_de_certificado(
                "700010", str(uuid.uuid4()), _filas(4), fecha="11/20/2025 3:15:00 PM"
            ),
        )
        _poner(
            tmp_path,
            "600001",
            pdf_de_certificado(
                "600001", str(uuid.uuid4()), [], cantidad=12, sin_fecha_ni_total=True
            ),
        )
        # HUS578845 sí quedó radicada en el lote 700010; HUS590002 no está en ninguno.
        _poner(
            tmp_path,
            "600002",
            pdf_de_certificado(
                "600002",
                str(uuid.uuid4()),
                [],
                no_radicadas=(("HUS578845", Decimal("100.00")), ("HUS590002", Decimal("250.50"))),
                sin_fecha_ni_total=True,
            ),
        )
        # La nota de ajuste de una factura que está radicada en otro lote.
        _poner(
            tmp_path,
            "700020",
            pdf_de_notas(
                "700020",
                str(uuid.uuid4()),
                [("FMED17364227", "HUS578845", "DGNA_170426082829263", Decimal("5000.00"))],
            ),
        )
        robot = tmp_path / "_robot"
        robot.mkdir()
        (robot / "avance_cuenta-de-prueba.json").write_text(
            json.dumps(
                {
                    "lotes": {
                        "600001": {
                            "lote": "600001",
                            "fecha": "5/11/2026 7:45:15 a. m.",
                            "cantidad": "12",
                            "total": "$ 6.516.200,00",
                        },
                        "700010": {"lote": "700010", "fecha": "20/11/2025 3:15:00 p. m."},
                    }
                }
            ),
            encoding="utf-8",
        )
        (robot / "avance_roto.json").write_text("esto no es json", encoding="utf-8")
        return tmp_path

    @pytest.fixture
    def libro(self, carpeta):
        ruta, _ = cons.armar_consolidado(carpeta, carpeta / "c.xlsx")
        return openpyxl.load_workbook(ruta)

    def test_las_hojas(self, libro):
        assert libro.sheetnames == HOJAS
        assert libro.active.title == "FACTURAS RADICADAS"

    def test_facturas_radicadas_no_trae_las_notas_de_ajuste(self, libro):
        filas = list(libro["FACTURAS RADICADAS"].iter_rows(min_row=2, values_only=True))
        assert [f[0] for f in filas] == [700010] * 4
        assert "FMED17364227" not in [f[1] for f in filas]

    def test_las_notas_de_ajuste_van_en_su_hoja_con_el_numero(self, libro):
        hoja = libro["NOTAS DE AJUSTE"]
        assert [c.value for c in hoja[1]][:5] == [
            "LOTE",
            "N. RADICADO",
            "N. FACTURA",
            "VALOR RADICADO",
            "N. NOTA",
        ]
        filas = list(hoja.iter_rows(min_row=2, values_only=True))
        assert [f[:7] for f in filas] == [
            (
                700020,
                "FMED17364227",
                "HUS578845",
                5000,
                "DGNA_170426082829263",
                datetime(2026, 4, 20, 8, 50, 34),
                "HUS0000578845",
            )
        ]
        assert hoja["D2"].number_format == cons.FORMATO_PESOS
        assert hoja["H2"].hyperlink.target.startswith("700020/Certificado_Radicacion_700020_")

    def test_la_nota_de_una_factura_no_cuenta_como_factura_en_dos_lotes(self, carpeta):
        _, consolidado = cons.armar_consolidado(carpeta, carpeta / "c.xlsx")
        assert consolidado.repetidas() == {}
        assert [(c.lote, f.radicado) for c, f in consolidado.notas()] == [
            ("700020", "FMED17364227")
        ]
        assert all(c.lote == "700010" for c, _ in consolidado.filas())

    def test_sin_facturas_radicadas_con_lo_que_dice_mis_radicaciones(self, libro):
        hoja = libro["SIN FACTURAS RADICADAS"]
        filas = list(hoja.iter_rows(min_row=2, values_only=True))
        assert [f[:9] for f in filas] == [
            (
                600001,
                cons.QUE_TRAE_VACIO,
                12,
                0,
                None,
                datetime(2026, 11, 5, 7, 45, 15),  # Mis Radicaciones: día/mes
                12,
                6516200,
                "[USUARIO]",
            ),
            (600002, cons.QUE_TRAE_NO_RADICADAS, 2, 2, 350.5, None, None, None, "[USUARIO]"),
        ]
        assert hoja["F2"].number_format == cons.FORMATO_FECHA
        assert hoja["H2"].number_format == cons.FORMATO_PESOS
        # Las cuatro columnas del «Resumen» van en blanco: el robot no lo ha leído.
        assert [f[9:13] for f in filas] == [(None, None, None, None)] * 2
        # De las NO RADICADAS del 600002, la HUS578845 quedó radicada en el 700010. El
        # vacío no trae facturas: sus dos columnas van en blanco.
        assert [c.value for c in hoja[1]][13:15] == [
            "NO RADICADAS QUE QUEDARON RADICADAS EN OTRO LOTE",
            "EN QUÉ LOTE QUEDARON",
        ]
        assert [f[13:15] for f in filas] == [(None, None), (1, "lote 700010 (1)")]
        assert hoja["P2"].hyperlink.target.startswith("600001/Certificado_Radicacion_600001_")

    def test_no_radicadas_dice_si_la_factura_quedo_radicada_en_otro_lote(self, libro):
        hoja = libro["NO RADICADAS"]
        assert [c.value for c in hoja[1]][:4] == [
            "LOTE",
            "N. FACTURA",
            "VALOR",
            "¿QUEDÓ RADICADA EN OTRO LOTE?",
        ]
        filas = [f[:4] for f in hoja.iter_rows(min_row=2, values_only=True)]
        assert filas == [
            (600002, "HUS578845", 100, "Sí: lote 700010 (radicado FMED43200375)"),
            (600002, "HUS590002", 250.5, "No, en ningún certificado leído"),
        ]

    def test_el_resumen_dice_que_es_cada_certificado_y_ninguno_queda_en_revisar(self, libro):
        resumen = list(libro["RESUMEN POR LOTE"].iter_rows(min_row=2, values_only=True))
        assert sorted((r[0], r[1], r[9]) for r in resumen) == [
            (600001, "Vacío", "SÍ"),
            (600002, "Todas no radicadas", "SÍ"),
            (700010, "Facturas", "SÍ"),
            (700020, "Notas de ajuste", "SÍ"),
        ]
        revisar = list(libro["REVISAR"].iter_rows(min_row=2, values_only=True))
        assert [r[0] for r in revisar] == ["Nada para revisar"]

    def test_las_cifras_separan_las_notas_y_los_que_no_radicaron(self, carpeta):
        _, consolidado = cons.armar_consolidado(carpeta, carpeta / "c.xlsx")
        assert cons.resumen_en_texto(consolidado) == [
            "Certificados leídos: 4",
            "Facturas radicadas: 4",
            "Valor radicado: $ 1.361.800,00",  # las 4 facturas del lote 700010, sin la nota
            "Notas de ajuste: 1, por $ 5.000,00 (en su hoja; no están en el valor radicado)",
            "Certificados sin facturas radicadas: 2 "
            "(1 vacíos y 1 con todas sus facturas como NO RADICADAS)",
            # De las dos NO RADICADAS del 600002, una quedó radicada en el 700010.
            "Lotes con todas sus facturas como NO RADICADAS: 1. En 0, todas quedaron "
            "radicadas en otro lote",
            "Facturas NO RADICADAS que no están radicadas en ningún lote: 1, por $ 250,50",
            # El vacío 600001 dice 12 facturas y $ 6.516.200: ningún lote radicó eso.
            "Cruce de los lotes vacíos (cantidad de facturas y total, contra los lotes "
            "radicados): 0 con un solo lote que coincide, 0 con varios y 1 con ninguno",
            "Sin lote que coincida: 1 lote vacío, que dice 12 facturas por $ 6.516.200,00",
            "De esos, 0 con una pista (un lote radicado a menos de 24 horas, con la misma "
            "cantidad de facturas y un total parecido), que hay que comprobar, y 1 sin pista",
            "Certificados que no cuadran o no se leyeron: 0",
            "Facturas que salen en más de un lote: 0",
        ]

    def test_el_leeme_explica_las_hojas_nuevas(self, libro):
        texto = "\n".join(str(c.value or "") for c in libro["LEEME"]["A"])
        assert "Notas de ajuste: 1, por $ 5.000,00" in texto
        assert "Certificados sin facturas radicadas: 2 (1 vacíos y 1 con todas" in texto
        for hoja in HOJAS[1:]:
            assert hoja + ":" in texto, hoja


def test_el_listado_del_portal_se_lee_de_los_avances(tmp_path, capsys):
    robot = tmp_path / "_robot"
    robot.mkdir()
    (robot / "avance_a.json").write_text(
        json.dumps(
            {
                "lotes": {
                    "1": {"fecha": "5/11/2026 7:45:15 a. m.", "cantidad": "18", "total": "$ 10,00"},
                    "2": {"fecha": "", "cantidad": "", "total": ""},
                    "3": "no es un registro",
                }
            }
        ),
        encoding="utf-8",
    )
    (robot / "avance_b.json").write_text(
        json.dumps({"lotes": {"1": {"cantidad": "99"}, "4": {"cantidad": "7"}}}), encoding="utf-8"
    )
    (robot / "avance_c.json").write_text("[1, 2]", encoding="utf-8")
    listado = cons.listado_del_portal(tmp_path)
    assert listado["1"] == {
        "fecha_texto": "5/11/2026 7:45:15 a. m.",
        "fecha": datetime(2026, 11, 5, 7, 45, 15),
        "cantidad": 18,
        "total": Decimal("10.00"),
    }
    assert listado["2"] == {"fecha_texto": "", "fecha": None, "cantidad": None, "total": None}
    assert set(listado) == {"1", "2", "4"} and listado["4"]["cantidad"] == 7
    # El avance que no se pudo leer se dice: sus lotes salen sin lo de Mis Radicaciones.
    salida = capsys.readouterr().out
    assert "no pude leer avance_c.json" in salida
    assert "van sin lo de Mis Radicaciones" in salida
    assert "avance_a.json" not in salida and "avance_b.json" not in salida
    assert cons.listado_del_portal(tmp_path / "no-existe") == {}
    assert capsys.readouterr().out == ""


class TestLaLecturaRepartidaEntreProcesos:
    """Cambiar el lector obliga a releer todos los PDF. De uno en uno, los 5.686 del
    03-12-2026 serían unos veinte minutos; se reparten entre varios procesos."""

    @pytest.fixture
    def carpeta(self, tmp_path):
        for i in range(5):
            lote = str(700030 + i)
            _poner(
                tmp_path,
                lote,
                pdf_de_certificado(lote, str(uuid.uuid4()), _filas(2 + i, factura=600000 + 50 * i)),
            )
        _poner(
            tmp_path,
            "700040",
            pdf_de_notas(
                "700040",
                str(uuid.uuid4()),
                [("FMED17364227", "HUS484375", "DGNA_170426082829263", Decimal("900.00"))],
            ),
        )
        return tmp_path

    def test_lee_lo_mismo_que_de_a_uno_y_deja_las_lecturas_guardadas(
        self, carpeta, monkeypatch, capsys
    ):
        de_a_uno = [cons.leer_certificado(r, carpeta) for r in cons.buscar_certificados(carpeta)]
        monkeypatch.setattr(cons, "MIN_PARA_REPARTIR", 2)
        monkeypatch.setattr(cons, "_procesos", lambda: 2)
        consolidado = cons.consolidar(carpeta)
        assert consolidado.certificados == de_a_uno
        assert (
            "Certificados por leer: 6 de 6, entre 2 procesos a la vez." in capsys.readouterr().out
        )
        assert [c.radicadas[0].nota for c in consolidado.certificados if c.de_notas] == [
            "DGNA_170426082829263"
        ]
        lecturas = carpeta / "_robot" / "lecturas" / cons.VERSION_DEL_LECTOR
        assert len(list(lecturas.glob("*.json"))) == 6

        # La segunda vez no hay nada por leer: ni procesos ni PDF.
        def no_debia(*a, **k):
            raise AssertionError("volvió a leer lo que ya estaba leído")

        monkeypatch.setattr(cons, "_leer_repartido", no_debia)
        monkeypatch.setattr(cons, "leer_pdf", no_debia)
        assert cons.consolidar(carpeta).certificados == de_a_uno
        assert "por leer" not in capsys.readouterr().out

    def test_si_no_se_pueden_abrir_procesos_se_lee_de_a_uno(self, carpeta, monkeypatch, capsys):
        import multiprocessing  # noqa: PLC0415

        def sin_procesos(_metodo):
            raise OSError("el antivirus no dejó abrir procesos")

        monkeypatch.setattr(multiprocessing, "get_context", sin_procesos)
        monkeypatch.setattr(cons, "MIN_PARA_REPARTIR", 2)
        monkeypatch.setattr(cons, "_procesos", lambda: 2)
        consolidado = cons.consolidar(carpeta)
        assert len(consolidado.certificados) == 6
        assert all(c.cuadra for c in consolidado.certificados)
        salida = capsys.readouterr().out
        assert "no pude repartir la lectura entre procesos" in salida
        assert "el antivirus no dejó abrir procesos" in salida

    def test_con_pocos_pdf_o_un_solo_nucleo_no_se_reparte(self, carpeta, monkeypatch):
        def no_debia(*a, **k):
            raise AssertionError("repartió una lectura que no lo necesitaba")

        monkeypatch.setattr(cons, "_leer_repartido", no_debia)
        assert cons.MIN_PARA_REPARTIR > 6
        assert len(cons.consolidar(carpeta).certificados) == 6
        monkeypatch.setattr(cons, "MIN_PARA_REPARTIR", 2)
        monkeypatch.setattr(cons, "_procesos", lambda: 1)
        for lectura in (carpeta / "_robot" / "lecturas" / cons.VERSION_DEL_LECTOR).glob("*.json"):
            lectura.unlink()
        assert len(cons.consolidar(carpeta).certificados) == 6

    def test_los_procesos_dejan_un_nucleo_libre(self, monkeypatch):
        import os  # noqa: PLC0415

        for nucleos, procesos in ((None, 1), (1, 1), (2, 1), (4, 3), (8, 6), (32, 6)):
            monkeypatch.setattr(os, "cpu_count", lambda n=nucleos: n)
            assert cons._procesos() == procesos, nucleos


def _consolidado_de(n_certificados: int, por_certificado: int = 3) -> cons.Consolidado:
    certificados = []
    numero = 500000
    for i in range(n_certificados):
        lote = str(600000 + i)
        filas = []
        for _ in range(por_certificado):
            numero += 1
            filas.append(cons.FilaRadicada(f"FMED{numero}", f"HUS{numero}", Decimal("1000.00")))
        certificados.append(
            cons.Certificado(
                archivo=f"{lote}\\Certificado_Radicacion_{lote}_x.pdf",
                lote=lote,
                lote_del_nombre=lote,
                fecha_texto="11/5/2026 7:45:53 AM",
                fecha=datetime(2026, 11, 5, 7, 45, 53),
                cantidad=por_certificado,
                total=Decimal(1000 * por_certificado),
                radicadas=filas,
            )
        )
    return cons.Consolidado(base=Path("x"), certificados=certificados, no_son=[])


def test_el_excel_no_vuelve_a_contar_las_filas_en_cada_renglon(tmp_path, monkeypatch):
    """`hoja.max_row` recorre todas las celdas cada vez que se le pregunta. Preguntarle
    en cada fila hizo que el Excel de 57.188 facturas tardara seis minutos, callado
    (03-12-2026). Las veces que se le pregunta no pueden crecer con las filas."""
    from openpyxl.worksheet.worksheet import Worksheet  # noqa: PLC0415

    original = Worksheet.max_row
    veces = {"n": 0}

    def contada(self):
        veces["n"] += 1
        return original.fget(self)

    monkeypatch.setattr(Worksheet, "max_row", property(contada))
    cuentas = []
    for n in (2, 40):
        veces["n"] = 0
        cons.escribir_excel(_consolidado_de(n), tmp_path / f"c{n}.xlsx")
        cuentas.append(veces["n"])
    assert cuentas[0] == cuentas[1], cuentas


def test_con_mas_filas_que_enlaces_admite_excel_el_enlace_va_por_formula(tmp_path, monkeypatch):
    """Excel admite 65.530 enlaces por hoja y pide «reparar» el libro que trae más. Con
    las tres cuentas, FACTURAS RADICADAS pasa de ahí."""
    monkeypatch.setattr(cons, "MAX_ENLACES_POR_HOJA", 5)
    ruta = cons.escribir_excel(_consolidado_de(2), tmp_path / "grande.xlsx")  # 6 facturas
    libro = openpyxl.load_workbook(ruta)
    hoja = libro["FACTURAS RADICADAS"]
    archivo = "600000\\Certificado_Radicacion_600000_x.pdf"
    assert hoja["G2"].value == f'=HYPERLINK("{archivo}","{archivo}")'
    assert [fila[6].hyperlink for fila in hoja.iter_rows(min_row=2)] == [None] * 6
    # La hoja de dos lotes sigue con el enlace de siempre.
    assert libro["RESUMEN POR LOTE"]["Q2"].hyperlink.target == archivo.replace("\\", "/")
    assert libro["RESUMEN POR LOTE"]["Q2"].value == archivo


def test_con_pocas_filas_el_enlace_es_el_de_siempre(tmp_path):
    ruta = cons.escribir_excel(_consolidado_de(2), tmp_path / "chico.xlsx")
    hoja = openpyxl.load_workbook(ruta)["FACTURAS RADICADAS"]
    assert hoja["G2"].hyperlink.target == "600000/Certificado_Radicacion_600000_x.pdf"
    assert all(fila[6].hyperlink is not None for fila in hoja.iter_rows(min_row=2))
    assert hoja["G2"].value == "600000\\Certificado_Radicacion_600000_x.pdf"
    assert cons.MAX_ENLACES_POR_HOJA < 65530


def _pdf_cualquiera() -> bytes:
    from reportlab.pdfgen import canvas  # noqa: PLC0415

    buf = io.BytesIO()
    lienzo = canvas.Canvas(buf)
    lienzo.drawString(40, 700, "FACTURA ELECTRONICA DE VENTA HUS578845")
    lienzo.save()
    return buf.getvalue()


# ─── Piezas sueltas del robot ───────────────────────────────────────────────


def test_meses_del_periodo():
    assert bot.meses(date(2025, 11, 20), date(2026, 1, 3)) == [
        (date(2025, 11, 20), date(2025, 11, 30)),
        (date(2025, 12, 1), date(2025, 12, 31)),
        (date(2026, 1, 1), date(2026, 1, 3)),
    ]
    assert bot.partir(date(2025, 1, 1), date(2025, 1, 31)) == [
        (date(2025, 1, 1), date(2025, 1, 16)),
        (date(2025, 1, 17), date(2025, 1, 31)),
    ]


def test_fecha_de_mis_radicaciones_es_dia_mes():
    assert bot.fecha_del_portal("5/11/2026 7:45:15 a. m.") == datetime(2026, 11, 5, 7, 45, 15)
    assert bot.fecha_del_portal("5/11/2026 3:05:00 p. m.") == datetime(2026, 11, 5, 15, 5)
    assert bot.fecha_del_portal("12/11/2026 12:05:00 a. m.") == datetime(2026, 11, 12, 0, 5)
    assert bot.fecha_del_portal("31/2/2026") is None
    assert bot.fecha_del_portal("") is None
    # Una sola regla para el robot y para el consolidado.
    assert bot.fecha_del_portal is cons.fecha_del_portal


@pytest.mark.parametrize(
    ("texto", "dice"),
    [
        pytest.param(TEXTO_REAL_657906, "18 facturas", id="facturas"),
        pytest.param(TEXTO_REAL_VACIO_114069, "certificado VACÍO: sin facturas", id="vacio"),
        pytest.param(
            TEXTO_REAL_NO_RADICADAS_115375, "1 facturas, todas NO RADICADAS", id="no-radicadas"
        ),
        pytest.param(
            TEXTO_REAL_NOTA_314755,
            "1 notas de ajuste, NO CUADRA (ver el consolidado)",
            id="nota-sin-numero",
        ),
    ],
)
def test_el_registro_dice_que_trajo_cada_certificado(tmp_path, monkeypatch, texto, dice):
    """Lo que sale en la pantalla al bajar cada lote. La nota sin su número (aquí no hay
    PDF de donde leer la celda) se dice como lo que no cuadra."""
    lote = re.search(r"LOTE: (\d+)", texto).group(1)
    ruta = tmp_path / lote / f"Certificado_Radicacion_{lote}_x.pdf"
    ruta.parent.mkdir()
    ruta.write_bytes(b"%PDF-1.4")
    monkeypatch.setattr(cons, "leer_pdf", lambda _ruta: (texto, {}))
    monkeypatch.setattr(bot, "HAY_LECTOR_DE_PDF", True)
    lectura = bot.comprobar_y_leer(ruta, lote, tmp_path)
    assert bot.lo_que_trae(lectura) == dice
    assert bot.lo_que_trae({"leido": False}) == "sin leer"


def test_el_atajo_solo_se_usa_con_dos_confirmaciones():
    atajo = bot.Atajo()
    url = "https://x/cuentas/Radicacion/DescargarCertificado?id={}"
    atajo.aprender(url.format(GUID_657906.upper()), GUID_657906, "657906")
    assert atajo.plantilla == url.format("{guid}") and not atajo.listo
    otro = str(uuid.uuid4())
    atajo.aprender(url.format(otro), otro, "657921")
    assert atajo.listo
    assert atajo.url({"guid": "g-1", "lote": "1"}) == url.format("g-1")
    # Sin el guid ni el número del lote en la dirección, no hay atajo.
    nuevo = bot.Atajo()
    nuevo.aprender("https://x/cuentas/Radicacion/Certificado", GUID_657906, "657906")
    assert nuevo.plantilla == ""
    # Tres fallas seguidas lo apagan.
    for _ in range(3):
        atajo.fallo()
    assert not atajo.listo


def test_el_atajo_con_el_numero_del_lote():
    atajo = bot.Atajo()
    atajo.aprender("https://x/Cert?lote=657906&t=1", "", "657906")
    atajo.aprender("https://x/Cert?lote=657921&t=1", "", "657921")
    assert atajo.listo and atajo.sirve_para({"lote": "7"})
    assert atajo.url({"lote": "7"}) == "https://x/Cert?lote=7&t=1"


@pytest.mark.parametrize(
    ("cabecera", "nombre"),
    [
        (f'attachment; filename="{NOMBRE_657906}"', NOMBRE_657906),
        (f"attachment; filename*=UTF-8''{NOMBRE_657906}", NOMBRE_657906),
        ("inline", ""),
    ],
)
def test_nombre_de_la_descarga(cabecera, nombre):
    assert bot.nombre_de_la_descarga(cabecera) == nombre


def test_nombre_del_pdf_siempre_lleva_el_lote():
    assert bot.nombre_del_pdf(NOMBRE_657906, "657906") == NOMBRE_657906
    assert bot.nombre_del_pdf("certificado.pdf", "657906") == "Certificado_Radicacion_657906.pdf"
    assert bot.nombre_del_pdf("..\\..\\657906 malo:.pdf", "657906") == "657906 malo_.pdf"
    assert bot.nombre_del_pdf("../a/657906.pdf", "657906") == "657906.pdf"


def test_el_avance_sabe_que_meses_faltan(tmp_path):
    avance = bot.Avance(tmp_path / "a.json", "x")
    assert avance.falta_listar(date(2025, 9, 1), date(2025, 9, 30))
    avance.mes_listado(date(2025, 9, 1), date(2025, 9, 30), 3)
    avance.mes_listado(date(2026, 12, 1), date(2026, 12, 3), 1)
    avance.guardar()
    avance.mes_listado(date(2099, 12, 1), date(2099, 12, 3), 1)
    avance.guardar()
    otra_vez = bot.Avance(tmp_path / "a.json", "x")
    assert not otra_vez.falta_listar(date(2025, 9, 1), date(2025, 9, 30))
    # Revisado solo hasta el 3: si ahora se pide hasta el 10, se vuelve a mirar.
    assert otra_vez.falta_listar(date(2026, 12, 1), date(2026, 12, 10))
    # Revisado antes de que el mes terminara (el mes en curso): se vuelve a mirar.
    assert otra_vez.falta_listar(date(2099, 12, 1), date(2099, 12, 3))


def test_el_piloto_toma_el_mas_nuevo_sin_bajar(tmp_path):
    filas = [{"lote": "657906"}, {"lote": "658322"}, {"lote": "658163"}]
    assert bot.lote_del_piloto(filas, tmp_path)["lote"] == "658322"
    _poner(tmp_path, "658322", pdf_de_certificado("658322", GUID_657906, _filas(1)))
    assert bot.lote_del_piloto(filas, tmp_path)["lote"] == "658163"


def test_los_carteles_fijos_del_portal_no_son_un_aviso_de_rango():
    fijo = "Recuerde que FACTRAMED solo recibirá facturas con fecha de inicio de prestación igual o posterior al 1 de septiembre de 2025"
    assert bot.RE_AVISO_FIJO.search(fijo)
    assert bot.RE_AVISO_DE_RANGO.search("El rango de fechas no puede ser mayor a 31 días")


# ─── El lanzador y la guía ──────────────────────────────────────────────────

LANZADOR = RAIZ / "tools" / "DESCARGAR_CERTIFICADOS_NUEVA_EPS.cmd"
GUIA = RAIZ / "tools" / "LEEME_certificados_nueva_eps.txt"


def test_el_lanzador_va_en_crlf_y_sin_administrador():
    crudo = LANZADOR.read_bytes()
    assert b"\r\n" in crudo and b"\n" not in crudo.replace(b"\r\n", b"")
    texto = crudo.decode("utf-8")
    for archivo in (
        "descargar_certificados_nueva_eps.py",
        "consolidar_certificados_nueva_eps.py",
        "responder_glosas_nueva_eps.py",
        "_dinero.py",
    ):
        assert archivo in texto
    assert "pdfplumber" in texto and "-m playwright install chromium" in texto
    assert "sin administrador" in texto.lower()
    for opcion in ("--piloto", "--todos", "--lotes", "--consolidar", "--vacios --max-lotes 1"):
        assert opcion in texto
    # Cada número del menú lleva a su parte, y cada parte existe.
    destinos = dict(re.findall(r'if "%OPC%"=="(\d)" goto (\w+)', texto))
    assert destinos == {
        "1": "piloto",
        "2": "todos",
        "3": "lotes",
        "4": "consolidado",
        "5": "vacios_piloto",
        "6": "vacios",
        "7": "fin",
    }
    for numero, destino in destinos.items():
        assert f"[{numero}]" in texto and f"\r\n:{destino}\r\n" in texto


def test_la_guia_dice_los_pasos_y_no_trae_usuarios():
    texto = GUIA.read_text(encoding="utf-8")
    for frase in (
        "DESCARGAR_CERTIFICADOS_NUEVA_EPS.cmd",
        "NUEVA EPS CERTIFICADOS DE RADICACION",
        "CONSOLIDADO_CERTIFICADOS_NUEVA_EPS",
        f"Versión del robot: {bot.VERSION}.",
        f"Versión del consolidado: {cons.VERSION}.",
        "LOS LOTES VACÍOS (opciones 5 y 6)",
        "FACTURAS DE LOTES SIN RADICAR",
        "_robot\\mapa_resumen",
        "EL CRUCE DE LOS LOTES VACÍOS (lo hace el consolidado, sin el portal)",
        "CRUCE DE LOTES VACÍOS: un renglón por lote vacío",
        "FACTURAS DEL CRUCE: las facturas radicadas del lote que coincide",
    ):
        assert frase in texto
    crudo = GUIA.read_bytes()
    assert b"\n" not in crudo.replace(b"\r\n", b"")  # la abre el Bloc de notas
    # Los usuarios de las cuentas no se escriben en el repositorio (CLAUDE.md).
    assert not re.search(r"Radica\d|GlosasyDevoluci", texto, re.I)


# ─── El robot completo contra un portal de mentiras ─────────────────────────

USUARIO = "usuario-de-prueba-41"
CLAVE = "Clave-De-Prueba-7731"
HOY = date.today()


@pytest.fixture(scope="module")
def chromium():
    pytest.importorskip("playwright.sync_api")
    return True


class PortalDeMentiras:
    """FACTRAMED de mentiras en 127.0.0.1, como los pantallazos del 03-12-2026."""

    def __init__(
        self,
        lotes: list[dict],
        limite_dias: int | None = None,
        formulario: bool = False,
        cerrar_sesion_tras: int | None = None,
        por_pagina: int = 10,
        cerrar_sesion_al_filtrar: int | None = None,
        aviso_raro_en: str = "",
        hasta_excluye_el_dia: bool = False,
        futuro: str = "",
        pestanas: str = "en-la-pagina",
        cerrar_sesion_en_resumen: int | None = None,
    ) -> None:
        self.lotes = lotes
        # Las pestañas del «Resumen» (Lote, Detalle, Facturas): "en-la-pagina" ya vienen
        # con su contenido; "se-piden" piden las facturas al oprimir la pestaña;
        # "con-cuenta" dicen cuántas hay («Facturas (7)»); "de-adorno" no hacen nada al
        # oprimirlas (el robot no reconoce las facturas).
        self.pestanas = pestanas
        # Al abrir el N.º «Resumen», la sesión se cae.
        self.cerrar_sesion_en_resumen = cerrar_sesion_en_resumen
        self.resumenes: list[str] = []
        self.facturas_pedidas: list[str] = []
        # El «Hasta» compara contra las 00:00 de ese día: sus lotes quedan por fuera.
        self.hasta_excluye_el_dia = hasta_excluye_el_dia
        # Qué hace con un «Hasta» posterior a hoy: "" lo acepta, "aviso" saca un cartel y
        # no filtra, "campo" le devuelve la fecha de hoy al campo.
        self.futuro = futuro
        self.limite_dias = limite_dias
        self.formulario = formulario
        self.cerrar_sesion_tras = cerrar_sesion_tras
        self.por_pagina = por_pagina
        # Con el formulario (la página se recarga): al filtrar por N.a vez, la sesión se cae.
        self.cerrar_sesion_al_filtrar = cerrar_sesion_al_filtrar
        # Con el formulario: al filtrar ese mes (AAAA-MM), el portal saca un aviso raro.
        self.aviso_raro_en = aviso_raro_en
        self.sesiones: set[str] = set()
        self.descargas: list[str] = []
        self.filtrados: list[str] = []
        self.entradas = 0
        portal = self

        class Atiende(BaseHTTPRequestHandler):
            def log_message(self, *a):  # noqa: D102
                pass

            def do_GET(self):  # noqa: N802
                portal.atender(self, "GET")

            def do_POST(self):  # noqa: N802
                portal.atender(self, "POST")

        self.servidor = ThreadingHTTPServer(("127.0.0.1", 0), Atiende)
        self.base = f"http://127.0.0.1:{self.servidor.server_address[1]}"
        threading.Thread(target=self.servidor.serve_forever, daemon=True).start()

    def cerrar(self) -> None:
        self.servidor.shutdown()

    # — respuestas —
    def _enviar(
        self, h, cuerpo: bytes | str, tipo="text/html; charset=utf-8", estado=200, cabeceras=None
    ):
        datos = cuerpo.encode("utf-8") if isinstance(cuerpo, str) else cuerpo
        h.send_response(estado)
        h.send_header("Content-Type", tipo)
        h.send_header("Content-Length", str(len(datos)))
        for k, v in (cabeceras or {}).items():
            h.send_header(k, v)
        h.end_headers()
        h.wfile.write(datos)

    def _a(self, h, destino: str, cabeceras=None):
        self._enviar(h, b"", estado=302, cabeceras={"Location": destino, **(cabeceras or {})})

    def _sesion(self, h) -> bool:
        m = re.search(r"sesion=([\w-]+)", h.headers.get("Cookie", ""))
        return bool(m and m.group(1) in self.sesiones)

    def atender(self, h, metodo: str) -> None:
        url = urlparse(h.path)
        ruta, query = url.path, parse_qs(url.query)
        if ruta == "/cuentas/Account/Login" and metodo == "POST":
            largo = int(h.headers.get("Content-Length", "0"))
            datos = parse_qs(h.rfile.read(largo).decode())
            assert datos.get("usuario") == [USUARIO] and datos.get("clave") == [CLAVE]
            token = uuid.uuid4().hex
            self.sesiones.add(token)
            self.entradas += 1
            self._a(h, "/cuentas/Home/Index", {"Set-Cookie": f"sesion={token}; Path=/"})
            return
        if ruta in ("/cuentas/", "/cuentas"):
            if self._sesion(h):
                self._a(h, "/cuentas/Home/Index")
            else:
                self._enviar(h, ENTRADA)
            return
        if not self._sesion(h):
            self._a(h, "/cuentas/")
            return
        if ruta == "/cuentas/Home/Index":
            self._enviar(h, TABLERO)
        elif ruta == "/cuentas/Radicacion/Index":
            if "desde" in query and self.cerrar_sesion_al_filtrar:
                if len(self.filtrados) + 1 == self.cerrar_sesion_al_filtrar:
                    self.filtrados.append("sesión cerrada")
                    self.sesiones.clear()
                    self._a(h, "/cuentas/")
                    return
            self._enviar(h, self.mis_radicaciones(query))
        elif ruta.startswith("/cuentas//Radicacion/ResumenRadicadoMasivo/"):
            guid = ruta.rsplit("/", 1)[-1]
            lote = next((x for x in self.lotes if x["guid"] == guid), None)
            if lote is None:
                self._enviar(h, "no existe", estado=404)
                return
            self.resumenes.append(lote["lote"])
            if len(self.resumenes) == self.cerrar_sesion_en_resumen:
                self.sesiones.clear()
                self._a(h, "/cuentas/")
                return
            self._enviar(h, self.resumen(lote))
        elif ruta == "/cuentas/Radicacion/FacturasDelLote":
            guid = query.get("id", [""])[0]
            lote = next((x for x in self.lotes if x["guid"] == guid), None)
            if lote is None:
                self._enviar(h, "no existe", estado=404)
                return
            self.facturas_pedidas.append(lote["lote"])
            time.sleep(0.4)  # el portal tarda en contestar
            self._enviar(h, json.dumps(self.en_la_pestana(lote)), tipo="application/json")
        elif ruta == "/cuentas/Radicacion/DescargarCertificado":
            guid = query.get("id", [""])[0]
            lote = next(
                (x for x in self.lotes if x["guid"] == guid and x.get("certificado", True)), None
            )
            if lote is None:
                self._enviar(h, "no existe", estado=404)
                return
            self.descargas.append(lote["lote"])
            nombre = f"Certificado_Radicacion_{lote['lote']}_{guid}.pdf"
            self._enviar(
                h,
                lote["pdf"],
                tipo="application/pdf",
                cabeceras={"Content-Disposition": f'attachment; filename="{nombre}"'},
            )
            if self.cerrar_sesion_tras and len(self.descargas) == self.cerrar_sesion_tras:
                self.sesiones.clear()
        else:
            self._enviar(h, "no existe", estado=404)

    def mis_radicaciones(self, query: dict) -> str:
        datos = [
            {
                "lote": x["lote"],
                "guid": x["guid"],
                "fecha": x["fecha"].isoformat(),
                "texto": f"{x['fecha'].day}/{x['fecha'].month}/{x['fecha'].year} 7:45:15 a. m.",
                "cantidad": x.get("cantidad", len(x["filas"])),
                "total": "$ "
                + f"{sum(v for *_, v in x['filas']):,.2f}".replace(",", "X")
                .replace(".", ",")
                .replace("X", "."),
            }
            for x in self.lotes
        ]
        desde = query.get("desde", [(HOY - timedelta(days=30)).isoformat()])[0]
        hasta = query.get("hasta", [f"{HOY:%d/%m/%Y}"])[0]
        if self.formulario and "desde" in query:
            self.filtrados.append(f"{desde}|{hasta}")
        aviso = ""
        if self.formulario and self.aviso_raro_en and desde.startswith(self.aviso_raro_en):
            aviso = '<div class="alert alert-danger">Error consultando la información, intente de nuevo</div>'
        pagina = (
            MIS_RADICACIONES.replace("__AVISO__", aviso)
            .replace("__DATOS__", json.dumps(datos))
            .replace("__DESDE__", desde)
            .replace("__HASTA__", hasta)
            .replace("__LIMITE__", json.dumps(self.limite_dias))
            .replace("__FORMULARIO__", json.dumps(self.formulario))
            .replace("__POR_PAGINA__", str(self.por_pagina))
            .replace("__EXCLUYE__", json.dumps(self.hasta_excluye_el_dia))
            .replace("__FUTURO__", json.dumps(self.futuro))
            .replace("__HOY__", HOY.isoformat())
        )
        return pagina

    def resumen(self, lote: dict) -> str:
        opciones = (
            f'<a class="dropdown-item" href="/cuentas/Radicacion/DescargarCertificado?id={lote["guid"]}">Descargar certificado</a>'
            if lote.get("certificado", True)
            else ""
        )
        if self.pestanas == "de-adorno":
            return RESUMEN_SIN_PESTANAS.replace("__LOTE__", lote["lote"]).replace(
                "__OPCIONES__", opciones
            )
        total = _plata_del_portal(sum((v for *_, v in lote["filas"]), Decimal(0)))
        return (
            RESUMEN.replace("__LOTE__", lote["lote"])
            .replace("__OPCIONES__", opciones)
            .replace("__GUID__", lote["guid"])
            .replace("__FECHA__", f"{lote['fecha']:%d/%m/%Y} 7:45:15 a. m.")
            .replace("__CANTIDAD__", str(lote.get("cantidad", len(lote["filas"]))))
            .replace("__TOTAL__", total)
            .replace("__RADICADO__", total)
            .replace("__DETALLE__", lote.get("detalle", "<p>Sin novedades en este lote.</p>"))
            .replace("__SE_PIDEN__", json.dumps(self.pestanas == "se-piden"))
            .replace(
                "__ROTULO_FACTURAS__",
                f"Facturas ({len(self.en_la_pestana(lote))})"
                if self.pestanas == "con-cuenta"
                else "Facturas",
            )
            .replace(
                "__FACTURAS__",
                json.dumps([] if self.pestanas == "se-piden" else self.en_la_pestana(lote)),
            )
        )

    @staticmethod
    def en_la_pestana(lote: dict) -> list[list[str]]:
        """Lo que la pestaña «Facturas» muestra de ese lote: N. Factura, Valor, Estado y
        N. Radicado. De un lote normal, las de su certificado."""
        if "en_pestana" in lote:
            return lote["en_pestana"]
        return [[f, _plata_del_portal(v), "Radicada", r] for r, f, v in lote["filas"]]


def _plata_del_portal(valor: Decimal) -> str:
    """6516200 → «$6.516.200,00», como lo escribe el «Resumen» del portal."""
    return "$" + f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


ENTRADA = f"""<!doctype html><html><body>
<div class="alert alert-warning">Estimado prestador, si la factura a presentar tiene fecha de inicio
de prestación anterior al 1 de septiembre de 2025...</div>
<h3>Ingresar al sistema</h3>
<form method="post" action="/cuentas/Account/Login">
  <label>Usuario</label><input type="text" name="usuario" id="usuario">
  <label>Contraseña</label><input type="password" name="clave" id="clave">
  <button type="submit">Ingresar</button>
</form>
<script>
  // La persona que entra a mano: escribe el usuario, después la clave, y oprime Ingresar.
  setTimeout(() => {{ document.getElementById('usuario').value = '{USUARIO}'; }}, 300);
  setTimeout(() => {{ document.getElementById('clave').value = '{CLAVE}'; document.forms[0].submit(); }}, 1500);
</script></body></html>"""

TABLERO = """<!doctype html><html><body>
<div class="alert alert-warning">Recuerde que FACTRAMED solo recibirá facturas con fecha de inicio de prestación igual o posterior al 1 de septiembre de 2025</div>
<nav><a href="#">Radicación</a><a href="/cuentas/Radicacion/Index">Mis Radicaciones</a><a href="#">Respuestas IPS</a></nav>
<h4>Dashboard</h4>
<div class="modal show" id="aviso" style="display:block">
  <div class="modal-body">Estimado prestador: A partir de la fecha, se confirma actualización de Plataforma FACTRAMED...</div>
  <label><input type="checkbox" id="conf"> Confirmo lectura</label>
  <button id="acep" disabled>Aceptar</button>
</div>
<script>
  conf.onchange = () => { acep.disabled = !conf.checked; };
  acep.onclick = () => { aviso.style.display = 'none'; };
</script></body></html>"""

MIS_RADICACIONES = """<!doctype html><html><body>
<div class="alert alert-warning">Recuerde que FACTRAMED solo recibirá facturas con fecha de inicio de prestación igual o posterior al 1 de septiembre de 2025</div>
<nav><a href="#">Radicación</a><a href="/cuentas/Radicacion/Index">Mis Radicaciones</a></nav>
<h4>Mis Radicaciones</h4>
<form id="f" method="get" action="/cuentas/Radicacion/Index" onsubmit="return enviar()">
  <div><label for="desde">Desde:</label><input type="date" id="desde" name="desde" value="__DESDE__"></div>
  <div><label>Hasta:</label><input type="text" id="hasta" name="hasta" value="__HASTA__"></div>
  <button type="submit" id="filtrar">Filtrar</button>
</form>
<button>Exportar a Excel</button>
<div id="avisos">__AVISO__</div>
<label>Buscar: <input type="search"></label>
<table id="t"><thead><tr><th>Número de Lote</th><th>Fecha Radicación</th><th>Cantidad de Facturas</th><th>Total Facturado</th><th></th></tr></thead>
<tbody></tbody></table>
<div class="dataTables_paginate"><a class="paginate_button next" id="sig">Siguiente</a></div>
<script>
  const DATOS = __DATOS__, LIMITE = __LIMITE__, FORMULARIO = __FORMULARIO__, POR_PAGINA = __POR_PAGINA__;
  const EXCLUYE = __EXCLUYE__, FUTURO = __FUTURO__, HOY = '__HOY__';
  let filas = [], pagina = 0;
  const iso = v => /^\\d{4}-/.test(v) ? v : v.split('/').reverse().join('-');
  function filtrarDatos() {
    const d = iso(document.getElementById('desde').value), h = iso(document.getElementById('hasta').value);
    // EXCLUYE: el «Hasta» son las 00:00 de ese día, y sus lotes quedan por fuera.
    filas = DATOS.filter(x => x.fecha.slice(0, 10) >= d &&
      (EXCLUYE ? x.fecha.slice(0, 10) < h : x.fecha.slice(0, 10) <= h));
    pagina = 0;
  }
  if (FUTURO === 'campo') {
    // El campo no deja una fecha posterior a hoy: la devuelve a hoy.
    document.getElementById('hasta').addEventListener('change', e => {
      if (iso(e.target.value) > HOY) e.target.value = HOY.split('-').reverse().join('/');
    });
  }
  function pintar() {
    const tb = document.querySelector('#t tbody');
    const ver = filas.slice(pagina * POR_PAGINA, (pagina + 1) * POR_PAGINA);
    tb.innerHTML = ver.length ? ver.map(x => `<tr><td>${x.lote}</td><td>${x.texto}</td><td>${x.cantidad}</td><td>${x.total}</td>` +
      `<td><a class="btn btn-primary" href="/cuentas//Radicacion/ResumenRadicadoMasivo/${x.guid}">Resumen <i></i></a></td></tr>`).join('')
      : '<tr><td colspan="5" class="dataTables_empty">Ningún dato disponible en esta tabla</td></tr>';
    const ultima = (pagina + 1) * POR_PAGINA >= filas.length;
    document.getElementById('sig').className = 'paginate_button next' + (ultima ? ' disabled' : '');
  }
  function enviar() {
    document.getElementById('avisos').innerHTML = '';
    const d = new Date(iso(document.getElementById('desde').value)), h = new Date(iso(document.getElementById('hasta').value));
    if (FUTURO === 'aviso' && iso(document.getElementById('hasta').value) > HOY) {
      setTimeout(() => {
        document.getElementById('avisos').innerHTML = '<div class="alert alert-danger">La fecha final no puede ser mayor a la fecha actual</div>';
      }, 100);
      return false;
    }
    if (LIMITE && (h - d) / 86400000 + 1 > LIMITE) {
      setTimeout(() => {
        document.getElementById('avisos').innerHTML = `<div class="alert alert-danger">El rango de fechas no puede ser mayor a ${LIMITE} días</div>`;
      }, 100);
      return false;
    }
    if (FORMULARIO) return true;  // recarga la página con ?desde=&hasta=
    setTimeout(() => { filtrarDatos(); pintar(); }, 150);
    return false;
  }
  document.getElementById('sig').onclick = () => {
    if ((pagina + 1) * POR_PAGINA < filas.length) { pagina++; setTimeout(pintar, 50); }
  };
  filtrarDatos(); pintar();
</script></body></html>"""

# El «Resumen» como el pantallazo del 03-12-2026: tres pestañas (Lote, Detalle, Facturas).
# En «Lote», el botón «Acciones» y los campos. Lo de «Detalle» y «Facturas» es inventado:
# esas dos pestañas no se habían visto por dentro al escribir estas pruebas. En el menú
# hay un renglón que también se llama «Facturas»: el robot no puede confundirlo.
RESUMEN = """<!doctype html><html><body>
<div class="alert alert-warning">Recuerde que FACTRAMED solo recibirá facturas con fecha de inicio de prestación igual o posterior al 1 de septiembre de 2025</div>
<nav><a href="#">Radicación</a><a href="/cuentas/Radicacion/Index">Mis Radicaciones</a><a href="#" id="menu-facturas" onclick="window.__seOprimioElMenu = true">Facturas</a></nav>
<h4>Resumen lote de radicación__LOTE__</h4>
<ul class="nav nav-pills" id="pestanas">
  <li class="nav-item"><a class="nav-link active" href="#p-lote">Lote</a></li>
  <li class="nav-item"><a class="nav-link" href="#p-detalle">Detalle</a></li>
  <li class="nav-item"><a class="nav-link" href="#p-facturas">__ROTULO_FACTURAS__</a></li>
</ul>
<div class="tab-content">
<div class="tab-pane active" id="p-lote">
  <h5>Lote</h5>
  <div class="dropdown">
    <button class="btn btn-success dropdown-toggle" id="acc">Acciones</button>
    <div class="dropdown-menu" id="menu" style="display:none">
      __OPCIONES__
      <a class="dropdown-item" href="#">Descargar registro de información transaccional</a>
      <a class="dropdown-item" href="#">Descargar liquidaciones</a>
    </div>
  </div>
  <div><label>N. Lote</label><input readonly value="__LOTE__"></div>
  <div><label>Fecha del lote</label><input readonly value="__FECHA__"></div>
  <div><label>Cantidad facturas</label><input readonly value="__CANTIDAD__"></div>
  <div><label>Valor Total RIPS</label><input readonly value="__TOTAL__"></div>
  <div><label>Valor Servicios RIPS</label><input readonly value="__TOTAL__"></div>
  <div><label>Valor Recaudo RIPS</label><input readonly value="$0,00"></div>
  <div><label>Valor Total Radicado</label><input readonly value="__RADICADO__"></div>
</div>
<div class="tab-pane" id="p-detalle" style="display:none"><h5>Detalle</h5>__DETALLE__</div>
<div class="tab-pane" id="p-facturas" style="display:none"><h5>Facturas</h5><div id="caja"></div></div>
</div>
<script>
  const FACTURAS = __FACTURAS__, SE_PIDEN = __SE_PIDEN__, GUID = '__GUID__', POR_PAGINA = 5;
  acc.onclick = () => { menu.style.display = menu.style.display === 'none' ? 'block' : 'none'; };
  let filas = [], pagina = 0;
  function pintar() {
    const caja = document.getElementById('caja');
    if (!caja.querySelector('table')) {
      caja.innerHTML = '<table id="tf"><thead><tr><th>N. Factura</th><th>Valor</th><th>Estado</th><th>N. Radicado</th></tr></thead><tbody></tbody></table>' +
        '<div class="dataTables_paginate"><a class="paginate_button previous">Anterior</a><a class="paginate_button next" id="sigf">Siguiente</a></div>';
      document.getElementById('sigf').onclick = () => {
        if ((pagina + 1) * POR_PAGINA < filas.length) { pagina++; setTimeout(pintar, 50); }
      };
    }
    const ver = filas.slice(pagina * POR_PAGINA, (pagina + 1) * POR_PAGINA);
    caja.querySelector('tbody').innerHTML = ver.length
      ? ver.map(f => '<tr>' + f.map(c => `<td>${c}</td>`).join('') + '</tr>').join('')
      : '<tr><td colspan="4" class="dataTables_empty">Ningún dato disponible en esta tabla</td></tr>';
    const ultima = (pagina + 1) * POR_PAGINA >= filas.length;
    document.getElementById('sigf').className = 'paginate_button next' + (ultima ? ' disabled' : '');
  }
  function abrir(id) {
    document.querySelectorAll('.tab-pane').forEach(p => {
      p.style.display = p.id === id ? 'block' : 'none';
      p.classList.toggle('active', p.id === id);
    });
    document.querySelectorAll('#pestanas a').forEach(a => a.classList.toggle('active', a.getAttribute('href') === '#' + id));
    if (id !== 'p-facturas') return;
    if (SE_PIDEN) {
      document.getElementById('caja').innerHTML = 'Cargando…';
      fetch('/cuentas/Radicacion/FacturasDelLote?id=' + GUID).then(r => r.json())
        .then(d => { filas = d; pagina = 0; pintar(); });
    } else { filas = FACTURAS; pagina = 0; pintar(); }
  }
  document.querySelectorAll('#pestanas a').forEach(a => {
    a.onclick = e => { e.preventDefault(); abrir(a.getAttribute('href').slice(1)); };
  });
</script>
</body></html>"""

# Con las pestañas de adorno: se ven, pero al oprimirlas no pasa nada.
RESUMEN_SIN_PESTANAS = """<!doctype html><html><body>
<div class="alert alert-warning">Recuerde que FACTRAMED solo recibirá facturas con fecha de inicio de prestación igual o posterior al 1 de septiembre de 2025</div>
<nav><a href="#">Radicación</a><a href="/cuentas/Radicacion/Index">Mis Radicaciones</a></nav>
<h4>Resumen lote de radicación__LOTE__</h4>
<ul><li>Lote</li><li>Detalle</li><li>Facturas</li></ul>
<div class="dropdown">
  <button class="btn btn-success dropdown-toggle" id="acc">Acciones</button>
  <div class="dropdown-menu" id="menu" style="display:none">
    __OPCIONES__
    <a class="dropdown-item" href="#">Descargar registro de información transaccional</a>
    <a class="dropdown-item" href="#">Descargar liquidaciones</a>
  </div>
</div>
<script>acc.onclick = () => { menu.style.display = menu.style.display === 'none' ? 'block' : 'none'; };</script>
</body></html>"""


def _lotes_de_prueba(con_fin_de_mes: bool = False) -> list[dict]:
    """Doce lotes en tres meses (sep-2025, nov-2026 y dic-2026). El 658040 no tiene
    certificado en el portal. Con `con_fin_de_mes`, tres más: uno del último día de
    septiembre de 2025, uno del último día de noviembre de 2026 y uno de hoy."""
    fechas = (
        [datetime(2025, 9, 10 + i, 8, 0) for i in range(3)]
        + [datetime(2026, 11, 5, 7, 45) + timedelta(hours=i) for i in range(7)]
        + [datetime(2026, 12, 1, 9, 0), datetime(2026, 12, 2, 9, 0)]
    )
    if con_fin_de_mes:
        fechas += [
            datetime(2025, 9, 30, 16, 0),
            datetime(2026, 11, 30, 10, 0),
            datetime(HOY.year, HOY.month, HOY.day, 0, 30),
        ]
    lotes = []
    for i, cuando in enumerate(fechas):
        numero = str(657900 + i * 20)
        guid = str(uuid.uuid4())
        filas = _filas(2 + i % 3, primera=43200000 + i * 10, factura=578000 + i * 40)
        lotes.append(
            {
                "lote": numero,
                "guid": guid,
                "fecha": cuando,
                "filas": filas,
                "pdf": pdf_de_certificado(
                    numero,
                    guid,
                    filas,
                    fecha=f"{cuando.month}/{cuando.day}/{cuando.year} 7:45:53 AM",
                ),
                "certificado": numero != "658040",
            }
        )
    return lotes


@pytest.fixture
def portal(chromium):
    creados: list[PortalDeMentiras] = []

    def crear(lotes: list[dict] | None = None, **variantes) -> PortalDeMentiras:
        p = PortalDeMentiras(lotes or _lotes_de_prueba(), **variantes)
        creados.append(p)
        return p

    yield crear
    for p in creados:
        p.cerrar()


def _abrir_sin_ventana(p, args):
    """Reemplaza abrir_navegador: el Chromium de verdad, sin ventana."""
    try:
        navegador = p.chromium.launch()
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"sin Chromium para playwright: {(str(e).splitlines() or [''])[0]}")
    contexto = navegador.new_context(accept_downloads=True)
    return navegador, contexto, contexto.new_page(), False


@pytest.fixture
def correr(monkeypatch, tmp_path):
    for nombre, valor in (
        ("ESPERA_A_MANO_S", 20.0),
        ("ESPERA_PANTALLA_S", 10.0),
        ("ESPERA_TABLA_S", 10.0),
        ("ESPERA_DESCARGA_S", 15.0),
        ("ESPERA_SIN_PEDIDO_S", 3.0),
        ("PAUSA_TRAS_FALLAS_S", 0.5),
    ):
        monkeypatch.setattr(bot, nombre, valor)
    monkeypatch.setattr(nep, "PAUSA_S", 0.1)
    monkeypatch.setattr(nep, "ESPERA_AVISO_S", 3.0)
    monkeypatch.setattr(nep, "abrir_navegador", _abrir_sin_ventana)
    nep._AVISO["revisado"] = False

    def correr_contra(falso: PortalDeMentiras, *argumentos: str) -> int:
        monkeypatch.setattr(bot, "PORTAL_BASE", falso.base)
        return bot.main(
            [
                *argumentos,
                "--desde",
                "01-09-2025",
                "--hasta",
                f"{HOY:%d-%m-%Y}",
                "--salida",
                str(tmp_path),
                "--sin-ventana",
            ]
        )

    correr_contra.salida = tmp_path  # type: ignore[attr-defined]
    return correr_contra


def _avance(salida: Path) -> dict:
    (archivo,) = (salida / "_robot").glob("avance_*.json")
    return json.loads(archivo.read_text(encoding="utf-8"))


def _sin_la_clave(salida: Path) -> None:
    """El robot nunca lee la clave: no puede quedar escrita en ninguna parte."""
    for archivo in salida.rglob("*"):
        if archivo.is_file() and archivo.suffix in (".json", ".log", ".txt", ".xlsx"):
            assert CLAVE.encode() not in archivo.read_bytes(), archivo.name


def test_todos_baja_cada_lote_en_su_carpeta_y_arma_el_consolidado(portal, correr):
    falso = portal()
    assert correr(falso, "--todos") == 1  # 1: hay un lote sin certificado, para mirar
    salida = correr.salida
    lotes = {x["lote"]: x for x in falso.lotes}
    for numero, lote in lotes.items():
        pdfs = list((salida / numero).glob("*.pdf")) if (salida / numero).exists() else []
        if lote["certificado"]:
            assert [p.name for p in pdfs] == [f"Certificado_Radicacion_{numero}_{lote['guid']}.pdf"]
            assert pdfs[0].read_bytes() == lote["pdf"]
        else:
            assert pdfs == []
    avance = _avance(salida)
    estados = {k: v["estado"] for k, v in avance["lotes"].items()}
    assert estados.pop("658040") == bot.SIN_CERTIFICADO
    assert set(estados.values()) == {bot.BAJADO} and len(estados) == 11
    # Los dos primeros con el botón; después, el atajo.
    comos = [
        avance["lotes"][x["lote"]]["como"]
        for x in sorted(falso.lotes, key=lambda x: x["fecha"])
        if x["certificado"]
    ]
    assert comos[:2] == ["boton", "boton"] and set(comos[2:]) == {"directo"}
    assert "avance_usuario-de-prueba-41.json" in [
        p.name for p in (salida / "_robot").glob("*.json")
    ]
    (excel,) = salida.glob("CONSOLIDADO_CERTIFICADOS_NUEVA_EPS_*.xlsx")
    filas = list(
        openpyxl.load_workbook(excel)["FACTURAS RADICADAS"].iter_rows(min_row=2, values_only=True)
    )
    assert len(filas) == sum(len(x["filas"]) for x in falso.lotes if x["certificado"])
    assert (salida / "LEEME - CERTIFICADOS NUEVA EPS.txt").exists()
    _sin_la_clave(salida)


def test_si_se_corta_sigue_donde_iba_sin_volver_a_bajar(portal, correr):
    falso = portal(formulario=True)
    assert correr(falso, "--todos", "--max-lotes", "3") == 0
    assert len(falso.descargas) == 3
    meses_filtrados = len(falso.filtrados)
    assert correr(falso, "--todos") == 1
    assert len(falso.descargas) == 11 and len(set(falso.descargas)) == 11
    # La segunda vez solo se vuelve a filtrar el mes en curso (el mes y su último día).
    assert len(falso.filtrados) - meses_filtrados == 2


def test_el_piloto_baja_solo_el_mas_reciente(portal, correr):
    falso = portal()
    assert correr(falso, "--piloto") == 0
    mas_nuevo = max(falso.lotes, key=lambda x: int(x["lote"]))
    assert falso.descargas == [mas_nuevo["lote"]]
    assert list((correr.salida / mas_nuevo["lote"]).glob("*.pdf"))


def test_el_mes_que_el_portal_no_deja_filtrar_se_parte(portal, correr):
    falso = portal(limite_dias=20)
    assert correr(falso, "--lotes", "657900,658120") == 0
    assert sorted(falso.descargas) == ["657900", "658120"]


def test_la_tabla_en_el_tope_parte_el_mes(portal, correr, monkeypatch):
    monkeypatch.setattr(bot, "TOPE_SOSPECHOSO", 4)
    falso = portal(por_pagina=3)
    assert correr(falso, "--todos", "--sin-atajo") == 1
    assert len(set(falso.descargas)) == 11


def test_si_el_portal_cierra_la_sesion_espera_que_vuelvan_a_entrar(portal, correr):
    falso = portal(cerrar_sesion_tras=4)
    assert correr(falso, "--todos", "--sin-atajo") == 1
    assert len(set(falso.descargas)) == 11 and falso.entradas == 2


@pytest.mark.parametrize("cual", [3, 2], ids=["en-el-filtro-del-mes", "en-el-del-ultimo-dia"])
def test_si_la_sesion_se_cae_mientras_filtra_vuelve_a_filtrar_ese_mes(portal, correr, cual):
    falso = portal(formulario=True, cerrar_sesion_al_filtrar=cual)
    assert correr(falso, "--todos", "--sin-atajo") == 1
    assert len(set(falso.descargas)) == 11 and falso.entradas == 2
    # Ese filtro se cayó y el mes se repitió entero: ninguno quedó sin revisar. Cada mes
    # son dos filtros: el del mes y el de su último día.
    assert "sesión cerrada" in falso.filtrados
    de_mas = 1 if cual == 3 else 2  # el filtro caído, y el del mes si ya se había hecho
    assert len(falso.filtrados) == 2 * len(bot.meses(date(2025, 9, 1), HOY)) + de_mas
    assert all("ultimo_dia_aparte" in mes for mes in _avance(correr.salida)["meses"].values())


def test_el_mes_con_un_aviso_raro_se_vuelve_a_revisar(portal, correr):
    falso = portal(formulario=True, aviso_raro_en="2025-10")
    assert correr(falso, "--todos", "--max-lotes", "1") == 0
    antes = len(falso.filtrados)
    assert correr(falso, "--todos", "--max-lotes", "1") == 0
    # La segunda vez: el mes en curso y octubre de 2025, que dejó la duda. Cada uno con
    # sus dos filtros.
    segunda = falso.filtrados[antes:]
    assert len(segunda) == 4 and sum(f.startswith("2025-10") for f in segunda) == 2


def _todos_bajados(falso: PortalDeMentiras, salida: Path) -> dict:
    """Cada lote con certificado quedó en su carpeta, una sola vez. Devuelve el avance."""
    con_certificado = [x["lote"] for x in falso.lotes if x["certificado"]]
    assert sorted(falso.descargas) == sorted(con_certificado)
    for numero in con_certificado:
        assert len(list((salida / numero).glob("*.pdf"))) == 1, numero
    avance = _avance(salida)
    assert sorted(avance["lotes"]) == sorted(x["lote"] for x in falso.lotes)
    return avance


@pytest.mark.parametrize("formulario", [True, False], ids=["recarga-la-pagina", "sin-recargar"])
def test_con_un_hasta_que_no_incluye_el_dia_no_se_pierde_ningun_lote(portal, correr, formulario):
    """El portal compara el «Hasta» contra las 00:00: los lotes del último día de cada mes
    y los de hoy solo salen si se filtra hasta el día siguiente."""
    falso = portal(
        _lotes_de_prueba(con_fin_de_mes=True), formulario=formulario, hasta_excluye_el_dia=True
    )
    assert correr(falso, "--todos") == 1  # 1: el 658040 no tiene certificado
    avance = _todos_bajados(falso, correr.salida)
    assert len(avance["lotes"]) == 15
    assert avance["hasta_incluye_el_dia"] == "no"
    assert avance["meses"]["2025-09"]["lotes"] == 4 and avance["meses"]["2026-11"]["lotes"] == 8
    assert avance["meses"][f"{HOY:%Y-%m}"]["ultimo_dia_aparte"] is True
    registro = max((correr.salida / "_robot").glob("registro_*.log")).read_text(encoding="utf-8")
    assert "El «Hasta» del portal NO incluye ese día" in registro


def test_con_un_hasta_que_si_incluye_el_dia_nada_se_baja_dos_veces(portal, correr):
    falso = portal(_lotes_de_prueba(con_fin_de_mes=True), formulario=True)
    assert correr(falso, "--todos") == 1
    avance = _todos_bajados(falso, correr.salida)
    assert avance["hasta_incluye_el_dia"] == "si"
    assert avance["meses"]["2025-09"]["lotes"] == 4 and avance["meses"]["2026-11"]["lotes"] == 8
    # Dos filtros por mes: el del mes, como siempre, y el de su último día al siguiente.
    esperados = []
    for ini, fin in bot.meses(date(2025, 9, 1), HOY):
        esperados.append(f"{ini.isoformat()}|{fin:%d/%m/%Y}")
        esperados.append(f"{fin.isoformat()}|{fin + timedelta(days=1):%d/%m/%Y}")
    assert falso.filtrados == esperados


@pytest.mark.parametrize(
    ("futuro", "formulario"),
    [("aviso", True), ("campo", True), ("aviso", False), ("campo", False)],
    ids=["aviso-recarga", "campo-recarga", "aviso-sin-recargar", "campo-sin-recargar"],
)
def test_si_el_portal_no_acepta_filtrar_hasta_manana_filtra_hasta_hoy(
    portal, correr, futuro, formulario
):
    falso = portal(_lotes_de_prueba(con_fin_de_mes=True), formulario=formulario, futuro=futuro)
    assert correr(falso, "--todos") == 1
    avance = _todos_bajados(falso, correr.salida)
    # El mes en curso quedó revisado: el cartel de «mañana» no lo deja con dudas.
    assert f"{HOY:%Y-%m}" in avance["meses"]
    registro = max((correr.salida / "_robot").glob("registro_*.log")).read_text(encoding="utf-8")
    assert "El portal no aceptó filtrar hasta mañana" in registro
    assert "se volverá a revisar en la próxima corrida" not in registro


def test_el_avance_de_una_version_anterior_se_vuelve_a_listar_solo(portal, correr):
    """Las cuentas del 03-12-2026 se listaron con las versiones A y D, que no pedían
    aparte el último día. Con un «Hasta» que no lo incluye les faltan lotes: la versión
    nueva vuelve a filtrar esos meses sin que nadie le pida --relistar, y baja solo lo
    que faltaba."""
    falso = portal(
        _lotes_de_prueba(con_fin_de_mes=True), formulario=True, hasta_excluye_el_dia=True
    )
    assert correr(falso, "--todos") == 1
    archivo = next((correr.salida / "_robot").glob("avance_*.json"))
    avance = json.loads(archivo.read_text(encoding="utf-8"))
    # Como lo dejó la versión anterior: sin la marca y sin los lotes del último día.
    for mes in avance["meses"].values():
        mes.pop("ultimo_dia_aparte")
    for x in falso.lotes[-3:]:
        avance["lotes"].pop(x["lote"])
        for pdf in (correr.salida / x["lote"]).glob("*.pdf"):
            pdf.unlink()
    archivo.write_text(json.dumps(avance), encoding="utf-8")
    bajados_antes = len(falso.descargas)
    filtros_antes = len(falso.filtrados)
    assert correr(falso, "--todos") == 1
    assert len(falso.filtrados) - filtros_antes == 32  # todos los meses, otra vez
    assert sorted(falso.descargas[bajados_antes:]) == sorted(x["lote"] for x in falso.lotes[-3:])
    assert len(_avance(correr.salida)["lotes"]) == 15


# ─── Lo que el portal de mentiras no alcanza a imitar ───────────────────────


class _PaginaQuieta:
    def wait_for_timeout(self, ms):
        pass


def test_un_lote_que_falla_con_un_error_del_navegador_no_tumba_la_corrida(tmp_path, monkeypatch):
    """Un error de Playwright en un lote (un tiempo de espera, un clic que no entra) se
    anota en ese lote y la corrida sigue con los demás."""

    def bajar(page, contexto, registro, carpeta, diagnostico):
        if registro["lote"] == "2":
            raise nep.PlaywrightError("Timeout 30000ms exceeded.\n=== logs ===\n- waiting")
        ruta = _poner(carpeta.parent, registro["lote"], _pdf_cualquiera(), GUID_657906)
        return {"estado": bot.BAJADO, "ruta": ruta, "url": "", "como": "boton", "bytes": 1}

    monkeypatch.setattr(bot, "bajar_con_clic", bajar)
    monkeypatch.setattr(bot, "HAY_LECTOR_DE_PDF", False)
    avance = bot.Avance(tmp_path / "_robot" / "avance_x.json", "x")
    registros = [{"lote": n, "href": f"h{n}", "estado": ""} for n in ("1", "2", "3")]
    for r in registros:
        avance.lotes[r["lote"]] = r
    cifras = bot.descargar(
        _PaginaQuieta(),
        None,
        avance,
        registros,
        tmp_path,
        bot.Atajo(activo=False),
        bot.Diagnostico(tmp_path / "diag"),
    )
    assert cifras.bajados == 2 and cifras.errores == 1
    assert avance.lotes["2"]["estado"] == bot.ERROR
    # Solo el primer renglón del error: sin el registro de Playwright.
    assert "Timeout 30000ms exceeded." in avance.lotes["2"]["nota"]
    assert "=== logs ===" not in avance.lotes["2"]["nota"]


def test_si_se_cierra_el_navegador_se_detiene_y_lo_dice(tmp_path, monkeypatch):
    def bajar(*a, **k):
        raise nep.PlaywrightError("Target page, context or browser has been closed")

    monkeypatch.setattr(bot, "bajar_con_clic", bajar)
    avance = bot.Avance(tmp_path / "a.json", "x")
    registros = [{"lote": "1", "href": "h1", "estado": ""}]
    with pytest.raises(bot.Parar, match="Se cerró la ventana del navegador"):
        bot.descargar(
            _PaginaQuieta(),
            None,
            avance,
            registros,
            tmp_path,
            bot.Atajo(activo=False),
            bot.Diagnostico(tmp_path / "diag"),
        )


def test_el_filtro_que_no_se_aplico_deja_el_mes_por_revisar(monkeypatch):
    ini, fin = date(2026, 11, 1), date(2026, 11, 30)
    fuera = {"lote": "1", "fecha": "3/12/2026 9:00:00 a. m."}
    dentro = {"lote": "2", "fecha": "5/11/2026 7:45:15 a. m."}
    # Los del filtro aparte del último día (30 de noviembre y 1 de diciembre) sí son de
    # lo que se pidió.
    del_ultimo = {"lote": "3", "fecha": "30/11/2026 9:00:00 a. m."}
    del_siguiente = {"lote": "4", "fecha": "1/12/2026 9:00:00 a. m."}

    def filtrar(page, a, b, hasta=None):
        if hasta is None:  # el filtro del mes: el portal no respondió y dejó otra tabla
            return bot.Filtrado(a, b, [fuera, dentro], {"hay_tabla": True}, "", respondio=False)
        return bot.Filtrado(a, b, [del_ultimo, del_siguiente], {"hay_tabla": True}, hasta=hasta)

    monkeypatch.setattr(bot, "filtrar", filtrar)
    dudas: list[str] = []
    filas = bot.listar_periodo(object(), ini, fin, dudas)
    # Se anotan igual: son lotes de la cuenta.
    assert filas == [fuera, dentro, del_ultimo, del_siguiente]
    assert len(dudas) == 2
    assert any("no respondió a «Filtrar»" in d for d in dudas)
    assert any("lotes de otras fechas (1)" in d for d in dudas)


# ─── El último día de cada mes (03-12-2026) ─────────────────────────────────
#
# Con las tres cuentas listadas (7.671 lotes, 46 meses), ningún lote caía en el último
# día de ningún mes, ni en ese mismo 3 de diciembre; el día 1 traía hasta 65. Es lo que
# pasa si el «Hasta» del portal no incluye ese día. El robot filtra cada mes como
# siempre, pide aparte su último día (de ese día al siguiente) y deduce, de lo que el
# portal devuelve, si el «Hasta» lo incluye o no.


def _fila(lote: int, dia: date) -> dict:
    return {"lote": str(lote), "fecha": f"{dia.day}/{dia.month}/{dia.year} 7:45:15 a. m."}


class _PortalDeFechas:
    """Lo que devolvería «Filtrar» según el «Hasta» incluya su día o no."""

    def __init__(self, lotes: list[dict], incluye: bool, hay_tabla: bool = True) -> None:
        self.lotes, self.incluye, self.hay_tabla = lotes, incluye, hay_tabla
        self.pedidos: list[tuple[date, date]] = []

    def filtrar(self, page, inicio, fin, hasta=None):
        hasta = hasta or fin
        self.pedidos.append((inicio, hasta))
        filas = [
            dict(f)
            for f in self.lotes
            if inicio <= bot.dia_de(f)
            and (bot.dia_de(f) <= hasta if self.incluye else bot.dia_de(f) < hasta)
        ]
        return bot.Filtrado(inicio, fin, filas, {"hay_tabla": self.hay_tabla}, "", hasta=hasta)


LOTES_DE_FIN_DE_MES = [
    _fila(1, date(2026, 9, 15)),
    _fila(2, date(2026, 9, 30)),  # último día de septiembre
    _fila(3, date(2026, 9, 30)),
    _fila(4, date(2026, 10, 1)),  # primer día de octubre
    _fila(5, date(2026, 10, 31)),  # último día de octubre
    _fila(6, date(2026, 11, 2)),
]


@pytest.fixture
def listar_sin_portal(monkeypatch, tmp_path):
    """`listar` contra un portal de fechas, sin navegador."""

    def con(portal: _PortalDeFechas, hasta: date = date(2026, 11, 30), **mas):
        monkeypatch.setattr(bot, "ir_a_mis_radicaciones", lambda page: None)
        monkeypatch.setattr(bot, "pide_clave", lambda page: False)
        monkeypatch.setattr(bot, "filtrar", portal.filtrar)
        avance = bot.Avance(tmp_path / "_robot" / "avance_x.json", "x")
        encontrados = bot.listar(object(), avance, date(2026, 9, 1), hasta, **mas)
        return avance, encontrados

    return con


@pytest.mark.parametrize("incluye", [False, True], ids=["hasta-no-incluye", "hasta-incluye"])
def test_el_ultimo_dia_de_cada_mes_queda_listado(listar_sin_portal, incluye):
    portal = _PortalDeFechas(LOTES_DE_FIN_DE_MES, incluye)
    avance, encontrados = listar_sin_portal(portal)
    # Cada mes como siempre, y aparte su último día: nunca un rango más largo que el mes.
    assert portal.pedidos == [
        (date(2026, 9, 1), date(2026, 9, 30)),
        (date(2026, 9, 30), date(2026, 10, 1)),
        (date(2026, 10, 1), date(2026, 10, 31)),
        (date(2026, 10, 31), date(2026, 11, 1)),
        (date(2026, 11, 1), date(2026, 11, 30)),
        (date(2026, 11, 30), date(2026, 12, 1)),
    ]
    assert sorted(avance.lotes, key=int) == ["1", "2", "3", "4", "5", "6"]
    # Cada lote se cuenta una sola vez, en su mes.
    assert [f["lote"] for f in encontrados] == ["1", "2", "3", "4", "5", "6"]
    assert {mes: v["lotes"] for mes, v in avance.datos["meses"].items()} == {
        "2026-09": 3,
        "2026-10": 2,
        "2026-11": 1,
    }
    assert all(v["ultimo_dia_aparte"] for v in avance.datos["meses"].values())
    assert avance.datos["hasta_incluye_el_dia"] == ("si" if incluye else "no")


def test_sin_pedir_aparte_el_ultimo_dia_se_perdia(listar_sin_portal, monkeypatch):
    """La prueba de que el arreglo hace falta: con un «Hasta» que no incluye su día, y sin
    el filtro aparte, los lotes 2, 3 y 5 (los del último día) no salen en ningún mes."""
    portal = _PortalDeFechas(LOTES_DE_FIN_DE_MES, incluye=False)
    monkeypatch.setattr(bot, "filtrar_el_ultimo_dia", lambda page, fin, dudas: [])
    avance, _ = listar_sin_portal(portal)
    assert sorted(avance.lotes, key=int) == ["1", "4", "6"]


def test_un_mes_sin_la_tabla_de_lotes_no_se_da_por_revisado(listar_sin_portal, caplog):
    """Si el portal contesta con una página de error, cero lotes leídos no son cero
    lotes: el mes queda por revisar y no se anota como listado."""
    caplog.set_level("WARNING", logger="responder_nueva_eps")
    portal = _PortalDeFechas([], incluye=True, hay_tabla=False)
    avance, _ = listar_sin_portal(portal)
    assert avance.datos["meses"] == {}
    assert "no apareció la tabla de lotes" in caplog.text
    assert "se volverá a revisar en la próxima corrida" in caplog.text


def test_el_robot_dice_si_el_hasta_incluye_el_dia(listar_sin_portal, caplog):
    caplog.set_level("INFO", logger="responder_nueva_eps")
    listar_sin_portal(_PortalDeFechas(LOTES_DE_FIN_DE_MES, incluye=False))
    assert "El «Hasta» del portal NO incluye ese día: en 1 día(s) de cambio de mes" in caplog.text
    assert "Por eso el último día de cada mes se pide aparte." in caplog.text
    caplog.clear()
    listar_sin_portal(_PortalDeFechas(LOTES_DE_FIN_DE_MES, incluye=True), relistar=True)
    assert "El «Hasta» del portal SÍ incluye ese día (comprobado con 1 día(s)" in caplog.text


def test_la_pista_del_hasta():
    pista = bot.PistaDelHasta()
    assert pista.veredicto() == "" and pista.dias() == []
    # Septiembre no trae nada del 1 de octubre; octubre trae 2 lotes de ese día.
    pista.anotar(date(2026, 9, 1), date(2026, 9, 30), [_fila(1, date(2026, 9, 30))])
    assert pista.veredicto() == ""  # falta octubre para comparar
    octubre = [
        _fila(2, date(2026, 10, 1)),
        _fila(3, date(2026, 10, 1)),
        _fila(4, date(2026, 11, 1)),
    ]
    pista.anotar(date(2026, 10, 1), date(2026, 10, 31), octubre)
    assert pista.dias() == [date(2026, 10, 1)] and pista.veredicto() == "no"
    # Noviembre trae 3 lotes del día 1, y con octubre solo llegó 1: a medias.
    noviembre = [_fila(n, date(2026, 11, 1)) for n in (4, 5, 6)]
    pista.anotar(date(2026, 11, 1), date(2026, 11, 30), noviembre)
    assert pista.veredicto() == "a medias"
    assert (
        "OJO: el «Hasta» del portal trajo solo una parte de ese día (1 de 5 lotes"
        in pista.en_palabras()
    )
    # Un día 1 sin lotes no sirve de pista.
    otra = bot.PistaDelHasta()
    otra.anotar(date(2026, 9, 1), date(2026, 9, 30), [])
    otra.anotar(date(2026, 10, 1), date(2026, 10, 31), [_fila(9, date(2026, 10, 15))])
    assert otra.veredicto() == ""


def test_el_mes_listado_sin_su_ultimo_dia_aparte_se_vuelve_a_listar(tmp_path):
    """Los avances de las versiones A a D no traen la marca: al correr la versión nueva,
    todos sus meses se vuelven a filtrar solos, sin --relistar."""
    ruta = tmp_path / "avance_x.json"
    hace_un_ano = "2026-01-15T10:00:00"
    ruta.write_text(
        json.dumps(
            {
                "lotes": {},
                "meses": {
                    "2025-10": {
                        "desde": "2025-10-01",
                        "hasta": "2025-10-31",
                        "lotes": 5,
                        "cuando": hace_un_ano,
                    },
                    "2025-11": {
                        "desde": "2025-11-01",
                        "hasta": "2025-11-30",
                        "lotes": 7,
                        "cuando": hace_un_ano,
                        "ultimo_dia_aparte": True,
                    },
                },
            }
        ),
        encoding="utf-8",
    )
    avance = bot.Avance(ruta, "x")
    assert avance.falta_listar(date(2025, 10, 1), date(2025, 10, 31))
    assert not avance.falta_listar(date(2025, 11, 1), date(2025, 11, 30))
    avance.mes_listado(date(2025, 10, 1), date(2025, 10, 31), 6)
    assert avance.datos["meses"]["2025-10"]["ultimo_dia_aparte"] is True
    assert not avance.falta_listar(date(2025, 10, 1), date(2025, 10, 31))


class TestElUltimoDiaPedidoAparte:
    """`filtrar_el_ultimo_dia`: del último día del periodo al siguiente. Si ese siguiente
    es mañana y el portal no lo acepta, no pasa nada; si es un día pasado, queda la duda."""

    HOY = date.today()
    PASADO = date(2026, 10, 31)

    @pytest.fixture
    def vueltas(self, monkeypatch):
        """Las veces que el robot volvió a entrar a Mis Radicaciones."""
        veces = []
        monkeypatch.setattr(bot, "ir_a_mis_radicaciones", lambda page: veces.append(1))
        return veces

    def _portal(self, monkeypatch, **respuesta):
        pedidos = []

        def filtrar(page, a, b, hasta=None):
            pedidos.append((a, b, hasta))
            if respuesta.get("error"):
                raise bot.ErrorPortal(respuesta["error"])
            info = {"hay_tabla": respuesta.get("hay_tabla", True)}
            return bot.Filtrado(
                a,
                b,
                respuesta.get("filas", []),
                info,
                respuesta.get("aviso", ""),
                respondio=respuesta.get("respondio", True),
                hasta=hasta,
            )

        monkeypatch.setattr(bot, "filtrar", filtrar)
        return pedidos

    def test_pide_del_ultimo_dia_al_siguiente_y_devuelve_lo_que_llega(self, monkeypatch, vueltas):
        filas = [_fila(1, self.PASADO), _fila(2, self.PASADO + timedelta(days=1))]
        pedidos = self._portal(monkeypatch, filas=filas)
        dudas: list[str] = []
        assert bot.filtrar_el_ultimo_dia(object(), self.PASADO, dudas) == filas
        assert pedidos == [(self.PASADO, self.PASADO, date(2026, 11, 1))]
        assert dudas == [] and vueltas == []

    @pytest.mark.parametrize(
        ("respuesta", "motivo"),
        [
            ({"aviso": "La fecha final no puede ser mayor a la fecha actual"}, "el portal dijo"),
            ({"respondio": False}, "el portal no respondió a «Filtrar»"),
            ({"hay_tabla": False}, "no apareció la tabla de lotes"),
            (
                {"error": "No pude poner las fechas en «Desde» y «Hasta»"},
                "No pude poner las fechas",
            ),
        ],
        ids=["cartel", "no-respondio", "pagina-de-error", "el-campo-no-deja"],
    )
    def test_si_el_portal_no_acepta_manana_no_queda_ninguna_duda(
        self, monkeypatch, vueltas, caplog, respuesta, motivo
    ):
        caplog.set_level("INFO", logger="responder_nueva_eps")
        self._portal(monkeypatch, **respuesta)
        dudas: list[str] = []
        assert bot.filtrar_el_ultimo_dia(object(), self.HOY, dudas) == []
        assert dudas == []
        assert "El portal no aceptó filtrar hasta mañana" in caplog.text and motivo in caplog.text
        # Lo que ese filtro dejó en la pantalla no estorba el siguiente.
        assert vueltas == [1]

    @pytest.mark.parametrize(
        "respuesta",
        [
            {"aviso": "Error consultando"},
            {"respondio": False},
            {"hay_tabla": False},
            {"error": "x"},
        ],
        ids=["cartel", "no-respondio", "pagina-de-error", "error"],
    )
    def test_si_falla_el_de_un_dia_pasado_el_mes_queda_por_revisar(
        self, monkeypatch, vueltas, respuesta
    ):
        self._portal(monkeypatch, **respuesta)
        dudas: list[str] = []
        assert bot.filtrar_el_ultimo_dia(object(), self.PASADO, dudas) == []
        assert len(dudas) == 1 and "no se pudo filtrar aparte el 31-10-2026" in dudas[0]
        assert vueltas == [1]

    def test_los_lotes_de_otras_fechas_dejan_la_duda(self, monkeypatch, vueltas):
        filas = [_fila(1, self.PASADO), _fila(2, date(2026, 10, 5))]
        self._portal(monkeypatch, filas=filas)
        dudas: list[str] = []
        assert bot.filtrar_el_ultimo_dia(object(), self.PASADO, dudas) == filas
        assert len(dudas) == 1 and "lotes de otras fechas (2)" in dudas[0]


# ─── Los lotes con el certificado vacío: el «Resumen» del portal ────────────
#
# Lo pidió Yesid el 03-12-2026 («si arregla el bot para los lotes vacios»). De 7.671
# lotes, 204 traen el certificado vacío. El robot abre el «Resumen» de cada uno y anota
# lo que muestran las pestañas «Detalle» y «Facturas».


def _resumen_leido(lote: str, facturas: list[list[str]] | None, **mas) -> dict:
    """Lo que el robot deja en _robot\\resumenes\\<lote>.json."""
    tablas = []
    if facturas is not None:
        tablas = [
            {
                "encabezados": ["N. Factura", "Valor", "Estado", "N. Radicado"],
                "filas": facturas,
                "vacia": "" if facturas else "Ningún dato disponible en esta tabla",
                "total": None,
                "cuadra": True,
            }
        ]
    return {
        "lote": lote,
        "version": bot.VERSION,
        "cuando": "2026-12-03T14:05:11",
        "campos": [["N. Lote", lote], ["Valor Total Radicado", "$0,00"]],
        "pestanas": [
            {
                "nombre": "Detalle",
                "hallada": True,
                "tablas": mas.get("detalle", []),
                "texto": mas.get("texto_detalle", ""),
            },
            {"nombre": "Facturas", "hallada": True, "tablas": tablas, "texto": "Facturas"},
        ],
        "notas": [],
        "avisos": [],
        "ok": True,
    }


class TestLaColumnaDeLaFactura:
    def test_la_factura_con_su_prefijo(self):
        assert cons.clave_de_factura("HUS578845") == ("HUS", "578845")
        assert cons.clave_de_factura(" hus-0000578845 ") == ("HUS", "578845")
        assert cons.clave_de_factura("578845") == ("", "578845")
        for no_es in ("$ 178.682,00", "Rechazada", "12", "", None, "5/11/2026"):
            assert cons.clave_de_factura(no_es) is None, no_es

    def test_no_se_confunde_con_el_radicado(self):
        """El radicado («FMED172621») también son letras y números: se distingue porque
        las facturas ya conocidas son HUS."""
        tabla = cons.facturas_del_resumen(
            _resumen_leido("1", [["FMED172621", "HUS415697"], ["FMED172622", "HUS415960"]]) | {},
            {"HUS"},
        )
        assert tabla is not None
        # Los encabezados de _resumen_leido dicen «N. Factura» en la primera columna: aquí
        # manda lo que traen las celdas, no el encabezado.
        assert tabla.columna == 1
        assert tabla.facturas == ["HUS0000415697", "HUS0000415960"]

    def test_sin_prefijos_conocidos_manda_el_encabezado(self):
        resumen = _resumen_leido("1", None)
        resumen["pestanas"][1]["tablas"] = [
            {
                "encabezados": ["N. Radicado", "Número"],
                "filas": [["FMED172621", "HUS415697"], ["FMED172622", "HUS415960"]],
            }
        ]
        assert cons.facturas_del_resumen(resumen).columna == 1

    def test_el_numero_sin_prefijo_solo_si_el_encabezado_dice_factura(self):
        resumen = _resumen_leido("1", None)
        resumen["pestanas"][1]["tablas"] = [
            {
                "encabezados": ["Prefijo", "Número factura", "Valor factura", "Cantidad"],
                "filas": [["HUS", "415697", "736173", "100"], ["HUS", "415960", "721532", "200"]],
            }
        ]
        tabla = cons.facturas_del_resumen(resumen, {"HUS"})
        assert (tabla.columna, tabla.columna_prefijo) == (1, 0)
        assert tabla.facturas == ["HUS0000415697", "HUS0000415960"]
        # Sin un encabezado que lo diga, un número suelto puede ser cualquier cosa.
        resumen["pestanas"][1]["tablas"][0]["encabezados"] = ["A", "B", "C", "D"]
        assert cons.facturas_del_resumen(resumen, {"HUS"}) is None

    def test_el_renglon_de_totales_no_es_una_factura(self):
        tabla = cons.facturas_del_resumen(
            _resumen_leido(
                "1", [["HUS415697", "$ 1,00"], ["HUS415960", "$ 2,00"], ["Total", "$ 3"]]
            ),
            {"HUS"},
        )
        assert len(tabla.filas) == 3 and tabla.facturas == ["HUS0000415697", "HUS0000415960"]

    def test_la_tabla_vacia_se_reconoce_por_el_encabezado(self):
        tabla = cons.facturas_del_resumen(_resumen_leido("1", []), {"HUS"})
        assert tabla is not None and tabla.facturas == []
        assert tabla.vacia == "Ningún dato disponible en esta tabla"

    def test_sin_tabla_de_facturas(self):
        assert cons.facturas_del_resumen(_resumen_leido("1", None), {"HUS"}) is None
        assert cons.facturas_del_resumen(None) is None
        assert cons.facturas_del_resumen({"pestanas": []}) is None

    def test_los_nombres_de_las_columnas(self):
        assert cons.nombres_de_columnas(["A", "", "A"], 4) == [
            "A",
            "(columna 2)",
            "A (2)",
            "(columna 4)",
        ]


class TestElExcelConLosLotesVacios:
    """El consolidado con lo que el robot leyó en el «Resumen» de los lotes vacíos."""

    @pytest.fixture
    def carpeta(self, tmp_path):
        _poner(tmp_path, "700010", pdf_de_certificado("700010", str(uuid.uuid4()), _filas(4)))
        for lote in ("600001", "600003", "600004"):
            _poner(
                tmp_path,
                lote,
                pdf_de_certificado(
                    lote, str(uuid.uuid4()), [], cantidad=3, sin_fecha_ni_total=True
                ),
            )
        _poner(
            tmp_path,
            "600002",
            pdf_de_certificado(
                "600002",
                str(uuid.uuid4()),
                [],
                no_radicadas=(("HUS578845", Decimal("100.00")),),
                sin_fecha_ni_total=True,
            ),
        )
        resumenes = tmp_path / "_robot" / "resumenes"
        resumenes.mkdir(parents=True)
        # 600001: tres renglones. La HUS578845 quedó radicada en el 700010; la HUS990001
        # no está en ningún certificado; el tercero es el de los totales.
        leido = _resumen_leido(
            "600001",
            [
                ["HUS578845", "$254.500,00", "Rechazada", ""],
                ["HUS990001", "$38.300,00", "Rechazada", ""],
                ["Total", "$292.800,00", "", ""],
            ],
            detalle=[
                {
                    "encabezados": ["Validación", "Resultado"],
                    "filas": [["Estructura del RIPS", "=Rechazado: formato anterior"]],
                }
            ],
        )
        (resumenes / "600001.json").write_text(json.dumps(leido), encoding="utf-8")
        # 600003: la pestaña no trae facturas. 600004: no se reconoció ninguna tabla.
        (resumenes / "600003.json").write_text(
            json.dumps(_resumen_leido("600003", [], texto_detalle="Lote anulado por el prestador")),
            encoding="utf-8",
        )
        (resumenes / "600004.json").write_text(
            json.dumps(_resumen_leido("600004", None)), encoding="utf-8"
        )
        # El lote de comparación (uno normal) no es un lote sin facturas radicadas.
        (resumenes / "700010.json").write_text(
            json.dumps(_resumen_leido("700010", [["HUS578845", "$1", "Radicada", "FMED1"]])),
            encoding="utf-8",
        )
        (resumenes / "roto.json").write_text("esto no es json", encoding="utf-8")
        return tmp_path

    @pytest.fixture
    def libro(self, carpeta):
        ruta, _ = cons.armar_consolidado(carpeta, carpeta / "c.xlsx")
        return openpyxl.load_workbook(ruta)

    def test_las_hojas(self, libro):
        assert libro.sheetnames == [
            "LEEME",
            "FACTURAS RADICADAS",
            "RESUMEN POR LOTE",
            "NOTAS DE AJUSTE",
            "SIN FACTURAS RADICADAS",
            "CRUCE DE LOTES VACÍOS",
            "FACTURAS DE LOTES SIN RADICAR",
            "DETALLE DE LOTES SIN RADICAR",
            "NO RADICADAS",
            "REVISAR",
        ]

    def test_el_resumen_que_no_se_puede_leer_se_dice(self, carpeta, capsys):
        resumenes = cons.resumenes_del_portal(carpeta)
        assert sorted(resumenes) == ["600001", "600003", "600004", "700010"]
        assert "no pude leer roto.json" in capsys.readouterr().out

    def test_las_facturas_de_cada_lote_y_donde_quedaron_radicadas(self, libro):
        hoja = libro["FACTURAS DE LOTES SIN RADICAR"]
        assert [c.value for c in hoja[1]] == [
            "LOTE",
            "QUÉ TRAE EL CERTIFICADO",
            "N. FACTURA",
            "¿QUEDÓ RADICADA EN OTRO LOTE?",
            "EN EL PORTAL: N. Factura",
            "EN EL PORTAL: Valor",
            "EN EL PORTAL: Estado",
            "EN EL PORTAL: N. Radicado",
            "LEÍDO EN EL PORTAL EL",
            "CERTIFICADO",
        ]
        filas = [f[:8] for f in hoja.iter_rows(min_row=2, values_only=True)]
        assert filas == [
            (
                600001,
                "Vacío",
                "HUS578845",
                "Sí: lote 700010 (radicado FMED43200375)",
                "HUS578845",
                "$254.500,00",
                "Rechazada",
                None,
            ),
            (
                600001,
                "Vacío",
                "HUS990001",
                "No, en ningún certificado leído",
                "HUS990001",
                "$38.300,00",
                "Rechazada",
                None,
            ),
            (
                600001,
                "Vacío",
                None,
                "Este renglón no trae el número de una factura",
                "Total",
                "$292.800,00",
                None,
                None,
            ),
            (
                600003,
                "Vacío",
                None,
                "La pestaña «Facturas» no trae facturas: Ningún dato disponible en esta tabla",
                None,
                None,
                None,
                None,
            ),
            (
                600004,
                "Vacío",
                None,
                "No se reconoció una tabla de facturas en la pestaña «Facturas»: Facturas",
                None,
                None,
                None,
                None,
            ),
        ]
        assert hoja["I2"].value == datetime(2026, 12, 3, 14, 5, 11)
        assert hoja["I2"].number_format == cons.FORMATO_FECHA
        assert hoja["J2"].hyperlink.target.startswith("600001/Certificado_Radicacion_600001_")

    def test_la_pestana_detalle_va_tal_cual(self, libro):
        filas = list(libro["DETALLE DE LOTES SIN RADICAR"].iter_rows(values_only=True))
        assert filas[0][:6] == (
            "LOTE",
            "QUÉ TRAE EL CERTIFICADO",
            "TABLA",
            "LO QUE DICE LA PESTAÑA, SI NO TRAE TABLAS",
            "EN EL PORTAL: Validación",
            "EN EL PORTAL: Resultado",
        )
        # Un texto del portal que empieza por «=» no puede volverse una fórmula.
        assert filas[1][:6] == (
            600001,
            "Vacío",
            1,
            None,
            "Estructura del RIPS",
            " =Rechazado: formato anterior",
        )
        assert filas[2][:6] == (600003, "Vacío", None, "Lote anulado por el prestador", None, None)
        assert len(filas) == 3

    def test_sin_facturas_radicadas_trae_lo_del_resumen(self, libro):
        filas = {
            f[0]: f[9:13]
            for f in libro["SIN FACTURAS RADICADAS"].iter_rows(min_row=2, values_only=True)
        }
        cuando = datetime(2026, 12, 3, 14, 5, 11)
        assert filas == {
            600001: (0, 2, 1, cuando),
            600002: (None, None, None, None),  # el robot no ha leído su «Resumen»
            600003: (0, 0, 0, cuando),
            600004: (0, None, None, cuando),  # leído, pero sin una tabla de facturas
        }

    def test_las_cifras(self, carpeta, libro):
        consolidado = cons.consolidar(carpeta)
        cifras = cons.cifras_de(consolidado)
        assert (
            cifras.resumenes_leidos,
            cifras.facturas_de_resumenes,
            cifras.de_resumenes_radicadas,
        ) == (3, 2, 1)
        texto = "\n".join(cons.resumen_en_texto(consolidado))
        assert (
            "Lotes vacíos con el «Resumen» leído en el portal: 3 de 3. Traían 2 facturas: 1 "
            "radicadas en otro lote y 1 sin radicar en ninguno" in texto
        )
        leeme = " ".join(str(f[0] or "") for f in libro["LEEME"].iter_rows(values_only=True))
        assert "De los 3 vacíos, el robot leyó en el portal el «Resumen» de 3." in leeme
        assert "FACTURAS DE LOTES SIN RADICAR:" in leeme

    def test_mientras_el_robot_no_lea_nada_la_hoja_lo_dice(self, tmp_path):
        _poner(tmp_path, "700010", pdf_de_certificado("700010", str(uuid.uuid4()), _filas(2)))
        _poner(
            tmp_path,
            "600001",
            pdf_de_certificado(
                "600001", str(uuid.uuid4()), [], cantidad=3, sin_fecha_ni_total=True
            ),
        )
        ruta, consolidado = cons.armar_consolidado(tmp_path, tmp_path / "c.xlsx")
        libro = openpyxl.load_workbook(ruta)
        assert "DETALLE DE LOTES SIN RADICAR" not in libro.sheetnames
        assert libro["FACTURAS DE LOTES SIN RADICAR"]["D2"].value == (
            "El robot todavía no ha leído en el portal el «Resumen» de los lotes vacíos (1): "
            "opciones 5 y 6 del robot."
        )
        assert not any("«Resumen» leído" in x for x in cons.resumen_en_texto(consolidado))

    def test_si_el_portal_muestra_la_factura_sin_prefijo_se_busca_por_el_numero(self, tmp_path):
        _poner(tmp_path, "700010", pdf_de_certificado("700010", str(uuid.uuid4()), _filas(2)))
        _poner(
            tmp_path,
            "600001",
            pdf_de_certificado(
                "600001", str(uuid.uuid4()), [], cantidad=2, sin_fecha_ni_total=True
            ),
        )
        leido = _resumen_leido("600001", [["578845", "1"], ["990001", "2"]])
        resumenes = tmp_path / "_robot" / "resumenes"
        resumenes.mkdir(parents=True)
        (resumenes / "600001.json").write_text(json.dumps(leido), encoding="utf-8")
        (lote,) = cons.consolidar(tmp_path).de_los_sin_radicar()
        assert [(f.factura, f.por_numero, bool(f.radicada_en)) for f in lote.filas] == [
            ("578845", True, True),
            ("990001", True, False),
        ]
        assert cons._en_otro_lote_del_resumen(lote.filas[0]) == (
            "Sí, por el número (el portal la muestra sin prefijo): lote 700010 (radicado "
            "FMED43200375)"
        )


# ─── El cruce de los lotes vacíos con los que sí quedaron radicados ─────────
#
# Los 204 lotes vacíos vienen sin facturas también en el «Resumen» del portal (03-12-2026).
# De cada uno solo se sabe lo de Mis Radicaciones: la fecha, la cantidad de facturas y el
# total. Con la cantidad y el total se busca el lote que sí quedó radicado con esas dos
# cifras. El caso real: el lote vacío 23866 («8/10/2025 3:04:52 p. m.», 24 facturas,
# $ 6.840.642,00) y el 23852, radicado el «10/8/2025 3:18:39 PM» con 24 facturas y
# $ 6,840,642.00. Esas cifras y esas fechas son las del portal; los números de las
# facturas y de los radicados son de prueba.
#
# El cruce se corrió el 03-12-2026 con los 7.671 lotes de verdad. En el PC, que conoce lo
# de Mis Radicaciones de todos los lotes, los 204 vacíos coincidieron: 193 con un solo
# lote radicado y 11 con varios. Sin lo de Mis Radicaciones de los lotes radicados (así se
# corrió primero aquí, con el Excel de Yesid), 24 de esos no coincidían con ninguno: el
# certificado de su lote suma otro total que el «Total Facturado» (el 121254 radicó
# $ 693.402.147 y Mis Radicaciones dice $ 679.827.467). De ahí salen los otros casos
# reales de estas pruebas (121277, 622479, 718393).

FECHA_23866 = "8/10/2025 3:04:52 p. m."
FECHA_23852 = "10/8/2025 3:18:39 PM"
TOTAL_23866 = Decimal("6840642.00")


def _las_24_del_23852() -> list[tuple[str, str, Decimal]]:
    valores = [Decimal("254500.00")] * 23 + [Decimal("987142.00")]
    assert sum(valores) == TOTAL_23866
    return [(f"FMED{172000 + i}", f"HUS{415000 + i * 7}", v) for i, v in enumerate(valores)]


def _del_portal(fecha: str, cantidad: int | None, total: str | None) -> dict:
    """Un lote como lo deja `listado_del_portal`."""
    return {
        "fecha_texto": fecha,
        "fecha": cons.fecha_del_portal(fecha),
        "cantidad": cantidad,
        "total": Decimal(total) if total is not None else None,
    }


def _cert_de_prueba(
    lote: str,
    radicadas: tuple[str, ...] = (),
    no_radicadas: tuple[str | None, ...] = (),
    fecha: datetime | None = None,
    facturas_de: str = "",
    **mas,
) -> cons.Certificado:
    """Un certificado ya leído. Sin facturas y sin fecha es uno vacío. Con `facturas_de`,
    sus NO RADICADAS llevan los números de las facturas que radicó ese otro lote."""
    filas = [
        cons.FilaRadicada(f"FMED{lote}{i}", f"HUS{lote}{i}", Decimal(v))
        for i, v in enumerate(radicadas)
    ]
    return cons.Certificado(
        archivo=f"{lote}\\Certificado_Radicacion_{lote}_x.pdf",
        lote=lote,
        lote_del_nombre=lote,
        fecha=fecha,
        fecha_texto=f"{fecha:%m/%d/%Y}" if fecha else "",
        cantidad=len(radicadas) + len(no_radicadas) or None,
        total=sum((f.valor for f in filas), Decimal(0)) if filas else None,
        radicadas=filas,
        no_radicadas=[
            cons.FilaNoRadicada(
                f"HUS{facturas_de}{i}" if facturas_de else f"HUS9{lote}{i}",
                Decimal(v) if v is not None else None,
            )
            for i, v in enumerate(no_radicadas)
        ],
        **mas,
    )


def _consolidado_con(certificados: list, listado: dict | None = None) -> cons.Consolidado:
    return cons.Consolidado(
        base=Path("."), certificados=certificados, no_son=[], listado=listado or {}
    )


class TestLaClaveDeUnCargue:
    def test_la_cantidad_y_el_total(self):
        assert cons.clave_de_cargue(24, Decimal("6840642.00")) == (24, Decimal("6840642"))
        assert cons.clave_de_cargue("24", "6840642") == (24, Decimal("6840642"))
        # Las dos formas de escribir el mismo total son la misma clave en un diccionario.
        assert {cons.clave_de_cargue(24, Decimal("6840642.00")): 1}[(24, Decimal("6840642"))] == 1

    @pytest.mark.parametrize(
        ("cantidad", "total"),
        [
            (None, Decimal("10")),
            (24, None),
            (0, Decimal("10")),
            (-3, Decimal("10")),
            (24, Decimal("0")),
            (24, Decimal("-5")),
            (24, "sin dato"),
            ("", ""),
            (24, Decimal("NaN")),
            (24, Decimal("Infinity")),
        ],
    )
    def test_sin_las_dos_cifras_no_hay_clave(self, cantidad, total):
        assert cons.clave_de_cargue(cantidad, total) is None

    def test_los_centavos_cuentan(self):
        assert cons.clave_de_cargue(1, Decimal("10.25")) != cons.clave_de_cargue(1, Decimal("10"))


class TestElCruceDeLosLotesVacios:
    def test_el_caso_real_del_lote_23866(self):
        radicado = _cert_de_prueba(
            "23852",
            tuple(str(v) for _, _, v in _las_24_del_23852()),
            fecha=cons.leer_fecha(FECHA_23852),
        )
        consolidado = _consolidado_con(
            [radicado, _cert_de_prueba("23866")],
            {"23866": _del_portal(FECHA_23866, 24, "6840642.00")},
        )
        (cruce,) = consolidado.cruce_de_vacios()
        assert cruce.que_salio == cons.CRUCE_UNO
        assert (cruce.fecha, cruce.cantidad, cruce.total) == (
            datetime(2025, 10, 8, 15, 4, 52),
            24,
            TOTAL_23866,
        )
        lote = cruce.unico
        assert lote.cert.lote == "23852" and lote.fecha == datetime(2025, 10, 8, 15, 18, 39)
        assert lote.dias == 0 and lote.segundos == 13 * 60 + 47
        assert len(lote.facturas) == 24 and lote.suma == TOTAL_23866

    def test_la_misma_cantidad_con_otro_total_no_coincide(self):
        consolidado = _consolidado_con(
            [_cert_de_prueba("1", ("100", "200")), _cert_de_prueba("2"), _cert_de_prueba("3")],
            {
                "2": _del_portal("1/1/2026 8:00:00 a. m.", 2, "301"),  # otro total
                "3": _del_portal("1/1/2026 8:00:00 a. m.", 3, "300"),  # otra cantidad
            },
        )
        assert [c.que_salio for c in consolidado.cruce_de_vacios()] == [cons.CRUCE_NINGUNO] * 2

    def test_sin_lo_de_mis_radicaciones_no_se_cruza(self):
        consolidado = _consolidado_con(
            [
                _cert_de_prueba("1", ("100",)),
                _cert_de_prueba("2"),
                _cert_de_prueba("3"),
                _cert_de_prueba("4"),
            ],
            {
                "3": _del_portal("1/1/2026 8:00:00 a. m.", 1, "0"),
                "4": _del_portal("", None, "100"),
            },
        )
        cruces = consolidado.cruce_de_vacios()
        assert [c.que_salio for c in cruces] == [cons.CRUCE_SIN_DATOS] * 3
        assert not any(c.se_pudo or c.coinciden or c.vacios_iguales for c in cruces)

    def test_varios_lotes_el_mas_cercano_en_fecha_va_primero(self):
        consolidado = _consolidado_con(
            [
                _cert_de_prueba("10", ("38300",), fecha=datetime(2025, 11, 20, 15, 15)),
                _cert_de_prueba("11", ("38300",), fecha=datetime(2025, 12, 1, 8, 0)),
                _cert_de_prueba("12", ("38300",)),  # sin ninguna fecha: al final
                _cert_de_prueba("9"),
            ],
            {"9": _del_portal("30/11/2025 9:00:00 a. m.", 1, "38300")},
        )
        (cruce,) = consolidado.cruce_de_vacios()
        assert cruce.que_salio == cons.CRUCE_VARIOS and cruce.unico is None
        assert [(l.cert.lote, l.dias) for l in cruce.coinciden] == [
            ("11", 1),
            ("10", -10),
            ("12", None),
        ]
        assert cons._los_otros(cruce.coinciden[1:]) == (
            "lote 10 (radicado el 20/11/2025, 10 días antes); lote 12"
        )

    def test_el_lote_radicado_sin_fecha_en_el_certificado_usa_la_de_mis_radicaciones(self):
        consolidado = _consolidado_con(
            [_cert_de_prueba("10", ("38300",)), _cert_de_prueba("9")],
            {
                "9": _del_portal("30/11/2025 9:00:00 a. m.", 1, "38300"),
                "10": _del_portal("2/12/2025 7:00:00 a. m.", 1, "38300"),
            },
        )
        (cruce,) = consolidado.cruce_de_vacios()
        assert cruce.unico.fecha == datetime(2025, 12, 2, 7, 0) and cruce.unico.dias == 2

    def test_las_tres_formas_de_contar_un_lote_radicado(self):
        """Un lote que radicó 2 facturas y dejó 1 sin radicar: es el cargue de 2 que
        radicó, el de 3 que subió y lo que Mis Radicaciones diga de él."""
        consolidado = _consolidado_con(
            [
                _cert_de_prueba("50", ("100", "200"), ("50",)),
                _cert_de_prueba("60"),
                _cert_de_prueba("61"),
                _cert_de_prueba("62"),
                _cert_de_prueba("63"),
            ],
            {
                "50": _del_portal("1/1/2026 8:00:00 a. m.", 4, "999"),
                "60": _del_portal("1/1/2026 9:00:00 a. m.", 2, "300"),  # lo que radicó
                "61": _del_portal("1/1/2026 9:00:00 a. m.", 3, "350"),  # lo que subió
                "62": _del_portal("1/1/2026 9:00:00 a. m.", 4, "999"),  # Mis Radicaciones
                "63": _del_portal("1/1/2026 9:00:00 a. m.", 3, "300"),  # una mezcla: no
            },
        )
        assert [(c.cert.lote, c.que_salio) for c in consolidado.cruce_de_vacios()] == [
            ("60", cons.CRUCE_UNO),
            ("61", cons.CRUCE_UNO),
            ("62", cons.CRUCE_UNO),
            ("63", cons.CRUCE_NINGUNO),
        ]

    def test_una_no_radicada_sin_valor_no_arma_el_cargue_completo(self):
        consolidado = _consolidado_con(
            [_cert_de_prueba("50", ("100", "200"), (None,)), _cert_de_prueba("61")],
            {"61": _del_portal("1/1/2026 9:00:00 a. m.", 3, "300")},
        )
        assert [c.que_salio for c in consolidado.cruce_de_vacios()] == [cons.CRUCE_NINGUNO]

    def test_las_notas_de_ajuste_y_los_que_no_radicaron_no_son_el_lote_que_coincide(self):
        de_notas = _cert_de_prueba("20", ("38300",), tipo=cons.TIPO_NOTAS)
        con_nota = _cert_de_prueba("21", ("38300",))
        con_nota.radicadas[0].con_nota = True
        sin_radicar = _cert_de_prueba("22", (), ("38300",))
        no_se_leyo = _cert_de_prueba("23", ("38300",), error="no se pudo leer el PDF")
        consolidado = _consolidado_con(
            [de_notas, con_nota, sin_radicar, no_se_leyo, _cert_de_prueba("9")],
            {"9": _del_portal("30/11/2025 9:00:00 a. m.", 1, "38300")},
        )
        assert sin_radicar.solo_no_radicadas
        (cruce,) = consolidado.cruce_de_vacios()
        assert cruce.cert.lote == "9" and cruce.que_salio == cons.CRUCE_NINGUNO

    def test_el_lote_que_esta_en_dos_archivos_cuenta_una_vez(self):
        consolidado = _consolidado_con(
            [
                _cert_de_prueba("10", ("38300",)),
                _cert_de_prueba("10", ("38300",)),
                _cert_de_prueba("9"),
                _cert_de_prueba("9"),
            ],
            {"9": _del_portal("30/11/2025 9:00:00 a. m.", 1, "38300")},
        )
        (cruce,) = consolidado.cruce_de_vacios()
        assert cruce.que_salio == cons.CRUCE_UNO and cruce.vacios_iguales == []

    def test_los_lotes_vacios_iguales_son_el_mismo_cargue(self):
        consolidado = _consolidado_con(
            [_cert_de_prueba(lote) for lote in ("1", "2", "3", "4")],
            {
                "1": _del_portal("2/12/2025 10:00:00 a. m.", 5, "999999"),
                "2": _del_portal("2/12/2025 10:05:00 a. m.", 5, "999999.00"),
                "3": _del_portal("2/12/2025 10:09:00 a. m.", 5, "999999"),
                "4": _del_portal("2/12/2025 11:00:00 a. m.", 2, "1000"),
            },
        )
        cruces = {c.cert.lote: c for c in consolidado.cruce_de_vacios()}
        assert cruces["1"].vacios_iguales == ["2", "3"]
        assert cruces["2"].vacios_iguales == ["1", "3"]
        assert cruces["4"].vacios_iguales == []
        cifras = cons.cifras_de(consolidado)
        assert (cifras.cruce_ninguno, cifras.cargues_sin_lote) == (4, 2)
        # Tres lotes vacíos del mismo cargue se cuentan una sola vez.
        assert (cifras.facturas_sin_lote, cifras.valor_sin_lote) == (7, Decimal("1000999"))
        assert cons.lineas_del_cruce(cifras)[1] == (
            "Sin lote que coincida: 4 lotes vacíos, que son 2 cargues distintos y dicen "
            "7 facturas por $ 1.000.999,00"
        )

    def test_sin_lotes_vacios_no_hay_cruce(self):
        consolidado = _consolidado_con([_cert_de_prueba("1", ("100",))])
        assert consolidado.cruce_de_vacios() == []
        assert cons.lineas_del_cruce(cons.cifras_de(consolidado)) == []

    def test_lo_que_dice_el_cruce(self):
        def frases(**cifras) -> list[str]:
            base = dict(
                certificados=10,
                facturas=0,
                valor=Decimal(0),
                notas=0,
                valor_notas=Decimal(0),
                vacios=5,
                solo_no_radicadas=0,
                no_cuadran=0,
                repetidas=0,
                no_son=0,
            )
            return cons.lineas_del_cruce(cons.Cifras(**(base | cifras)))

        assert frases(cruce_sin_datos=5) == [
            "Cruce de los lotes vacíos: no se pudo. De los 5 falta lo que Mis Radicaciones "
            "dice de cada uno (lo anota el robot al listar los lotes)"
        ]
        assert frases(cruce_uno=3, cruce_varios=1, cruce_sin_datos=1) == [
            "Cruce de los lotes vacíos (cantidad de facturas y total, contra los lotes "
            "radicados): 3 con un solo lote que coincide, 1 con varios y 0 con ninguno; de 1 "
            "falta lo de Mis Radicaciones"
        ]
        assert frases(
            cruce_uno=2,
            cruce_ninguno=3,
            cargues_sin_lote=1,
            facturas_sin_lote=1,
            valor_sin_lote=Decimal("38300"),
        )[1] == (
            "Sin lote que coincida: 3 lotes vacíos, que son el mismo cargue y dicen 1 factura "
            "por $ 38.300,00"
        )

    def test_a_cuantos_dias(self):
        assert [cons._a_cuantos_dias(d) for d in (None, 0, 1, -1, 12, -1200)] == [
            "",
            "el mismo día",
            "1 día después",
            "1 día antes",
            "12 días después",
            "1.200 días antes",
        ]

    def test_muchos_lotes_que_coinciden_caben_en_una_celda(self):
        lotes = [
            cons.LoteQueCoincide(_cert_de_prueba(str(n), ("1",)), None, None, None)
            for n in range(1, 14)
        ]
        texto = cons._los_otros(lotes)
        assert texto.startswith("lote 1; lote 2; ") and texto.endswith("lote 10; y 3 más")


class TestLasNoRadicadasDeUnLote:
    """De un lote que trae sus facturas como NO RADICADAS sí se sabe cuáles son: se
    buscan por el número, entre las radicadas de los demás lotes."""

    def test_el_caso_real_del_23897_son_las_24_que_radico_el_23852(self):
        valores = tuple(str(v) for _, _, v in _las_24_del_23852())
        radicado = _cert_de_prueba("23852", valores, fecha=cons.leer_fecha(FECHA_23852))
        sin_radicar = _cert_de_prueba("23897", (), valores, facturas_de="23852")
        consolidado = _consolidado_con([radicado, sin_radicar])
        assert consolidado.donde_quedaron(sin_radicar) == (24, [("23852", 24)])
        cifras = cons.cifras_de(consolidado)
        assert (cifras.solo_no_radicadas, cifras.solo_no_radicadas_en_otro_lote) == (1, 1)
        assert (cifras.no_radicadas_en_ninguno, cifras.valor_no_radicadas_en_ninguno) == (0, 0)
        assert cons.lineas_de_no_radicadas(cifras) == [
            "Lotes con todas sus facturas como NO RADICADAS: 1. En 1, todas quedaron "
            "radicadas en otro lote",
            "Facturas NO RADICADAS que no están radicadas en ningún lote: 0, por $ 0,00",
        ]

    def test_repartidas_en_varios_lotes_y_alguna_en_ninguno(self):
        uno = _cert_de_prueba("10", ("100", "200", "300"))
        otro = _cert_de_prueba("11", ("400",))
        sin_radicar = _cert_de_prueba("20", (), ("1", "2", "3"), facturas_de="10")
        sin_radicar.no_radicadas[2].factura = "HUS110"  # la que radicó el 11
        sin_radicar.no_radicadas.append(cons.FilaNoRadicada("HUS999", Decimal("50")))
        consolidado = _consolidado_con([uno, otro, sin_radicar])
        assert consolidado.donde_quedaron(sin_radicar) == (3, [("10", 2), ("11", 1)])
        assert cons._en_que_lotes([("10", 2), ("11", 1)]) == "lote 10 (2); lote 11 (1)"
        cifras = cons.cifras_de(consolidado)
        assert cifras.solo_no_radicadas_en_otro_lote == 0
        assert (cifras.no_radicadas_en_ninguno, cifras.valor_no_radicadas_en_ninguno) == (
            1,
            Decimal("50"),
        )

    def test_el_mismo_lote_no_cuenta_como_otro(self):
        """Un lote que radicó la factura en un renglón y la trae como no radicada en otro."""
        parcial = _cert_de_prueba("10", ("100",), ("100",), facturas_de="10")
        consolidado = _consolidado_con([parcial])
        assert consolidado.donde_quedaron(parcial) == (0, [])

    def test_la_no_radicada_que_sale_en_dos_lotes_se_cuenta_una_vez(self):
        primero = _cert_de_prueba("20", (), ("50",), facturas_de="X")
        segundo = _cert_de_prueba("21", (), ("70",), facturas_de="X")
        cifras = cons.cifras_de(_consolidado_con([primero, segundo]))
        # Vale el valor del lote de número más alto.
        assert (cifras.no_radicadas_en_ninguno, cifras.valor_no_radicadas_en_ninguno) == (
            1,
            Decimal("70"),
        )

    def test_sin_no_radicadas_no_se_dice_nada(self):
        cifras = cons.cifras_de(_consolidado_con([_cert_de_prueba("1", ("100",))]))
        assert cons.lineas_de_no_radicadas(cifras) == []

    def test_en_ninguno_y_muchos_lotes(self):
        assert cons._en_que_lotes([]) == "En ninguno"
        texto = cons._en_que_lotes([(str(n), 1) for n in range(1, 13)])
        assert texto.startswith("lote 1 (1); ") and texto.endswith("lote 10 (1); y 2 más")


class TestLaPistaDeUnLoteVacioSinLoteIgual:
    def test_el_caso_real_del_121299_sin_lo_de_mis_radicaciones_del_lote_radicado(self):
        """04-12-2025: el 121277 trae 9 facturas como NO RADICADAS por $ 679.827.467; los
        vacíos 121299 y 121332 dicen esas mismas dos cifras; y el 121254 radicó esas 9
        facturas por $ 693.402.147. Sin lo que Mis Radicaciones dice del 121254, el cruce
        no lo halla y la pista sí. Con ello, coincide (la prueba de más abajo)."""
        radicado = _cert_de_prueba(
            "121254",
            ("77044683",) * 8 + ("77044683",),
            fecha=datetime(2025, 12, 4, 17, 3, 34),
        )
        radicado.radicadas[-1].valor = Decimal("693402147") - Decimal("77044683") * 8
        assert radicado.suma == Decimal("693402147")
        sin_radicar = _cert_de_prueba("121277", (), ("75536385",) * 9, facturas_de="121254")
        sin_radicar.no_radicadas[-1].valor = Decimal("679827467") - Decimal("75536385") * 8
        consolidado = _consolidado_con(
            [radicado, sin_radicar, _cert_de_prueba("121299"), _cert_de_prueba("121332")],
            {
                "121277": _del_portal("4/12/2025 4:14:21 p. m.", 9, "679827467"),
                "121299": _del_portal("4/12/2025 4:17:04 p. m.", 9, "679827467"),
                "121332": _del_portal("4/12/2025 4:20:19 p. m.", 9, "679827467"),
            },
        )
        primero, segundo = consolidado.cruce_de_vacios()
        assert (primero.cert.lote, primero.que_salio) == ("121299", cons.CRUCE_NINGUNO)
        assert primero.vacios_iguales == ["121332"] and segundo.vacios_iguales == ["121299"]
        assert primero.sin_radicar_iguales == ["121277"]
        assert [(p.cert.lote, p.dias) for p in primero.pistas] == [("121254", 0)]
        assert cons._las_pistas(primero) == (
            "lote 121254 (radicado el 04/12/2025 17:03, $ 693.402.147,00: 2,00 % más)"
        )
        cifras = cons.cifras_de(consolidado)
        assert (cifras.cruce_ninguno, cifras.cruce_ninguno_con_pista) == (2, 2)
        assert cifras.cruce_con_no_radicadas == 2 and cifras.solo_no_radicadas_en_otro_lote == 1
        assert cons.lineas_del_cruce(cifras)[1:] == [
            "Sin lote que coincida: 2 lotes vacíos, que son el mismo cargue y dicen 9 facturas "
            "por $ 679.827.467,00",
            "De esos, 2 con una pista (un lote radicado a menos de 24 horas, con la misma "
            "cantidad de facturas y un total parecido), que hay que comprobar, y 0 sin pista",
            "Lotes vacíos con las dos cifras de un lote que lista sus facturas como NO "
            "RADICADAS: 2 (ahí se ve cuáles eran)",
        ]

    def test_el_caso_real_del_622479_la_diferencia_va_en_pesos(self):
        """20-10-2026: el vacío dice 9 facturas y $ 50.130.740; el 622462 radicó 9 por
        $ 50.128.879 seis minutos después. $ 1.861 de diferencia no llega al 0,01 %."""
        radicado = _cert_de_prueba(
            "622462", ("5569875",) * 8 + ("5569879",), fecha=datetime(2026, 10, 20, 16, 12, 7)
        )
        assert radicado.suma == Decimal("50128879")
        consolidado = _consolidado_con(
            [radicado, _cert_de_prueba("622479")],
            {"622479": _del_portal("20/10/2026 4:06:21 p. m.", 9, "50130740")},
        )
        (cruce,) = consolidado.cruce_de_vacios()
        assert cruce.que_salio == cons.CRUCE_NINGUNO
        assert cons._las_pistas(cruce) == (
            "lote 622462 (radicado el 20/10/2026 16:12, $ 50.128.879,00: $ 1.861,00 menos)"
        )

    def test_la_pista_puede_ser_falsa_el_caso_real_del_718393(self):
        """02-12-2026: las 17 facturas del 718393 no están radicadas en ningún lote, pero
        el 717557 radicó otras 17 el día anterior por un total 1,21 % menor. Con un lote
        vacío de esas dos cifras, la pista lo señalaría: por eso es solo una pista."""
        otro = _cert_de_prueba(
            "717557", ("165758",) * 16 + ("165772",), fecha=datetime(2026, 12, 1, 16, 1, 59)
        )
        assert otro.suma == Decimal("2817900")
        consolidado = _consolidado_con(
            [otro, _cert_de_prueba("718400")],
            {"718400": _del_portal("2/12/2026 8:22:11 a. m.", 17, "2852411")},
        )
        (cruce,) = consolidado.cruce_de_vacios()
        assert cruce.que_salio == cons.CRUCE_NINGUNO
        assert cons._las_pistas(cruce) == (
            "lote 717557 (radicado el 01/12/2026 16:01, $ 2.817.900,00: 1,21 % menos)"
        )

    def test_solo_a_menos_de_24_horas_con_la_misma_cantidad_y_un_total_parecido(self):
        cuando = datetime(2026, 1, 10, 12, 0)
        consolidado = _consolidado_con(
            [
                _cert_de_prueba("1", ("500", "540"), fecha=cuando + timedelta(hours=1)),  # +4 %
                _cert_de_prueba("2", ("500", "495"), fecha=cuando - timedelta(hours=23)),  # −0,5 %
                _cert_de_prueba("3", ("500", "600"), fecha=cuando + timedelta(hours=2)),  # +10 %
                _cert_de_prueba("4", ("500", "601"), fecha=cuando + timedelta(hours=2)),  # +10,1 %
                _cert_de_prueba("5", ("500", "510"), fecha=cuando + timedelta(hours=25)),  # tarde
                _cert_de_prueba("6", ("1010",), fecha=cuando),  # otra cantidad
                _cert_de_prueba("7", ("500", "505")),  # sin ninguna fecha
                _cert_de_prueba("8", ("500", "501"), fecha=cuando, tipo=cons.TIPO_NOTAS),
                _cert_de_prueba("9"),
            ],
            {"9": _del_portal("10/1/2026 12:00:00 p. m.", 2, "1000")},
        )
        (cruce,) = consolidado.cruce_de_vacios()
        # Del total más parecido al menos parecido, y no más de tres.
        assert [p.cert.lote for p in cruce.pistas] == ["2", "1", "3"]
        assert cons._las_pistas(cruce) == (
            "lote 2 (radicado el 09/01/2026 13:00, $ 995,00: 0,50 % menos); "
            "lote 1 (radicado el 10/01/2026 13:00, $ 1.040,00: 4,00 % más); "
            "lote 3 (radicado el 10/01/2026 14:00, $ 1.100,00: 10,00 % más)"
        )

    def test_un_total_que_se_aleja_mas_de_10_por_ciento_no_es_pista(self):
        """Sin ese tope, la pista traía lotes de la mitad o del doble del valor."""
        cuando = datetime(2026, 1, 10, 12, 0)
        consolidado = _consolidado_con(
            [
                _cert_de_prueba("4", ("500", "601"), fecha=cuando + timedelta(hours=2)),  # +10,1 %
                _cert_de_prueba("5", ("500", "350"), fecha=cuando + timedelta(hours=3)),  # −15 %
                _cert_de_prueba("6", ("500", "1500"), fecha=cuando),  # el doble
                _cert_de_prueba("9"),
            ],
            {"9": _del_portal("10/1/2026 12:00:00 p. m.", 2, "1000")},
        )
        (cruce,) = consolidado.cruce_de_vacios()
        assert cruce.que_salio == cons.CRUCE_NINGUNO and cruce.pistas == []
        assert cons.cifras_de(consolidado).cruce_ninguno_con_pista == 0

    def test_no_mas_de_tres_pistas(self):
        cuando = datetime(2026, 1, 10, 12, 0)
        consolidado = _consolidado_con(
            [
                _cert_de_prueba(str(n), ("500", str(500 + n * 10)), fecha=cuando)
                for n in (1, 2, 3, 4, 5)
            ]
            + [_cert_de_prueba("9")],
            {"9": _del_portal("10/1/2026 12:00:00 p. m.", 2, "1000")},
        )
        (cruce,) = consolidado.cruce_de_vacios()
        assert [p.cert.lote for p in cruce.pistas] == ["1", "2", "3"]

    def test_si_un_lote_coincide_no_hay_pista(self):
        cuando = datetime(2026, 1, 10, 12, 0)
        consolidado = _consolidado_con(
            [
                _cert_de_prueba("1", ("500", "500"), fecha=cuando),
                _cert_de_prueba("2", ("500", "501"), fecha=cuando),
                _cert_de_prueba("9"),
            ],
            {"9": _del_portal("10/1/2026 12:00:00 p. m.", 2, "1000")},
        )
        (cruce,) = consolidado.cruce_de_vacios()
        assert cruce.que_salio == cons.CRUCE_UNO and cruce.pistas == []
        assert cons._las_pistas(cruce) == ""

    def test_sin_la_fecha_del_lote_vacio_no_hay_pista(self):
        consolidado = _consolidado_con(
            [
                _cert_de_prueba("1", ("500", "501"), fecha=datetime(2026, 1, 10)),
                _cert_de_prueba("9"),
            ],
            {"9": _del_portal("", 2, "1000")},
        )
        (cruce,) = consolidado.cruce_de_vacios()
        assert cruce.que_salio == cons.CRUCE_NINGUNO and cruce.pistas == []
        cifras = cons.cifras_de(consolidado)
        assert cons.lineas_del_cruce(cifras)[-1].endswith("que hay que comprobar, y 1 sin pista")

    def test_cuanto_mas_y_cuanto_menos(self):
        assert cons._cuanto_mas(Decimal("693402147"), Decimal("679827467")) == "2,00 % más"
        assert cons._cuanto_mas(Decimal("94.47"), Decimal("100")) == "5,53 % menos"
        assert cons._cuanto_mas(Decimal("50128879"), Decimal("50130740")) == "$ 1.861,00 menos"
        assert cons._cuanto_mas(Decimal("100.5"), Decimal("100")) == "0,50 % más"


class TestLosDosTotalesDeUnLote:
    """El «Total Facturado» de Mis Radicaciones y lo que suma el certificado de un mismo
    lote no siempre son iguales (03-12-2026: 11 lotes, $ 36.651.237 de más)."""

    def test_el_caso_real_del_121254_como_salio_en_el_pc(self):
        """Mis Radicaciones dice del 121254 lo mismo que de los vacíos: 9 facturas y
        $ 679.827.467. Su certificado suma $ 693.402.147. Con eso el cruce coincide, y el
        Excel muestra las dos cifras del lote."""
        radicado = _cert_de_prueba(
            "121254", ("77044683",) * 9, fecha=datetime(2025, 12, 4, 17, 3, 34)
        )
        sin_radicar = _cert_de_prueba("121277", (), ("75536385",) * 9, facturas_de="121254")
        sin_radicar.no_radicadas[-1].valor = Decimal("679827467") - Decimal("75536385") * 8
        consolidado = _consolidado_con(
            [radicado, sin_radicar, _cert_de_prueba("121299"), _cert_de_prueba("121332")],
            {
                "121254": _del_portal("4/12/2025 4:10:02 p. m.", 9, "679827467"),
                "121277": _del_portal("4/12/2025 4:14:21 p. m.", 9, "679827467"),
                "121299": _del_portal("4/12/2025 4:17:04 p. m.", 9, "679827467"),
                "121332": _del_portal("4/12/2025 4:20:19 p. m.", 9, "679827467"),
            },
        )
        primero, segundo = consolidado.cruce_de_vacios()
        assert primero.que_salio == segundo.que_salio == cons.CRUCE_UNO
        assert primero.unico.cert.lote == "121254" and primero.pistas == []
        assert primero.unico.suma == Decimal("693402147")
        assert consolidado.diferencia_con_lo_facturado(radicado) == Decimal("13574680")
        assert consolidado.diferencia_con_lo_facturado(sin_radicar) == 0
        cifras = cons.cifras_de(consolidado)
        assert (cifras.lotes_comparados, cifras.lotes_de_mas, cifras.lotes_de_menos) == (2, 1, 0)
        assert cons.lineas_de_los_dos_totales(cifras) == [
            "Lotes donde el certificado no suma el Total Facturado de Mis Radicaciones: 1 de 2 "
            "comparados. En 1 suma de más ($ 13.574.680,00) y en 0 de menos ($ 0,00)"
        ]
        # El examen: las 9 del 121277 quedaron en el 121254, y el cruce llega a ese.
        assert cifras.examen == cons.Examen(lotes=1, acierta=1)
        assert cons.lineas_del_examen(cifras) == [
            "El cruce, puesto a prueba en 1 lote donde sí se conocen las facturas (los que las "
            "traen como NO RADICADAS): halló el lote correcto en 1, se equivocó en 0 y no halló "
            "nada en 0"
        ]

    def test_lo_radicado_mas_lo_no_radicado_contra_el_total_facturado(self):
        parcial = _cert_de_prueba("10", ("100", "200"), ("50",))
        consolidado = _consolidado_con(
            [parcial], {"10": _del_portal("1/1/2026 8:00:00 a. m.", 3, "350")}
        )
        assert consolidado.diferencia_con_lo_facturado(parcial) == 0
        consolidado.listado["10"]["total"] = Decimal("400")
        assert consolidado.diferencia_con_lo_facturado(parcial) == Decimal("-50")
        cifras = cons.cifras_de(consolidado)
        assert (cifras.lotes_de_mas, cifras.lotes_de_menos, cifras.valor_de_menos) == (
            0,
            1,
            Decimal("50"),
        )

    def test_lo_que_no_se_puede_comparar(self):
        # Un certificado de notas no se compara, aunque traiga una nota como no radicada.
        de_notas = _cert_de_prueba("20", ("100",), ("90",), tipo=cons.TIPO_NOTAS)
        sin_valor = _cert_de_prueba("21", ("100",), (None,))
        no_se_leyo = _cert_de_prueba("22", ("100",), error="no se pudo leer el PDF")
        solo_notas = _cert_de_prueba("26", ("100",))
        solo_notas.radicadas[0].con_nota = True
        certificados = [
            _cert_de_prueba("1", ("100",)),  # el robot no lo listó
            _cert_de_prueba("2", ("100",)),  # el portal dice $ 0
            _cert_de_prueba("3"),  # vacío
            de_notas,
            sin_valor,
            no_se_leyo,
            solo_notas,
        ]
        listado = {
            lote: _del_portal("1/1/2026 8:00:00 a. m.", 1, "90")
            for lote in ("3", "20", "21", "22", "26")
        }
        listado["2"] = _del_portal("1/1/2026 8:00:00 a. m.", 1, "0")
        consolidado = _consolidado_con(certificados, listado)
        assert [consolidado.diferencia_con_lo_facturado(c) for c in certificados] == [None] * 7
        cifras = cons.cifras_de(consolidado)
        assert cifras.lotes_comparados == 0 and cons.lineas_de_los_dos_totales(cifras) == []

    def test_si_todos_cuadran_se_dice_cuantos_se_compararon(self):
        consolidado = _consolidado_con(
            [_cert_de_prueba("1", ("100", "200"))],
            {"1": _del_portal("1/1/2026 8:00:00 a. m.", 2, "300.00")},
        )
        assert cons.lineas_de_los_dos_totales(cons.cifras_de(consolidado)) == [
            "Lotes donde el certificado no suma el Total Facturado de Mis Radicaciones: 0 de 1 "
            "comparados"
        ]


class TestElExamenDelCruce:
    """El cruce se pone a prueba en los lotes de los que sí se saben las facturas."""

    def _examinar(self, certificados, listado) -> cons.Examen:
        return _consolidado_con(certificados, listado).examen_del_cruce()

    def test_halla_un_solo_lote_y_es_el_correcto(self):
        examen = self._examinar(
            [
                _cert_de_prueba("10", ("100", "200")),
                _cert_de_prueba("20", (), ("100", "200"), facturas_de="10"),
            ],
            {"20": _del_portal("1/1/2026 8:00:00 a. m.", 2, "300")},
        )
        assert examen == cons.Examen(lotes=1, acierta=1)

    def test_el_correcto_esta_entre_varios(self):
        examen = self._examinar(
            [
                _cert_de_prueba("10", ("300",)),
                _cert_de_prueba("11", ("300",)),
                _cert_de_prueba("20", (), ("300",), facturas_de="10"),
            ],
            {"20": _del_portal("1/1/2026 8:00:00 a. m.", 1, "300")},
        )
        assert examen == cons.Examen(lotes=1, entre_varios=1)

    def test_halla_un_lote_que_no_es(self):
        """Sus facturas quedaron en el 10, pero el de las dos cifras es el 11."""
        examen = self._examinar(
            [
                _cert_de_prueba("10", ("100", "250")),
                _cert_de_prueba("11", ("100", "200")),
                _cert_de_prueba("20", (), ("100", "200"), facturas_de="10"),
            ],
            {"20": _del_portal("1/1/2026 8:00:00 a. m.", 2, "300")},
        )
        assert examen == cons.Examen(lotes=1, falla=1)

    def test_halla_un_lote_y_sus_facturas_no_quedaron_en_ninguno(self):
        examen = self._examinar(
            [_cert_de_prueba("11", ("100", "200")), _cert_de_prueba("20", (), ("100", "200"))],
            {"20": _del_portal("1/1/2026 8:00:00 a. m.", 2, "300")},
        )
        assert examen == cons.Examen(lotes=1, falla=1)

    def test_no_halla_el_lote_donde_quedaron(self):
        """El caso del 121277 sin lo de Mis Radicaciones del 121254: otro total."""
        examen = self._examinar(
            [
                _cert_de_prueba("10", ("100", "250")),
                _cert_de_prueba("20", (), ("100", "200"), facturas_de="10"),
            ],
            {"20": _del_portal("1/1/2026 8:00:00 a. m.", 2, "300")},
        )
        assert examen == cons.Examen(lotes=1, no_halla=1)

    def test_no_quedaron_en_ninguno_y_el_cruce_tampoco_halla(self):
        """Los lotes 718245 y 718393 del 02-12-2026."""
        examen = self._examinar(
            [_cert_de_prueba("10", ("999",)), _cert_de_prueba("20", (), ("100", "200"))],
            {"20": _del_portal("1/1/2026 8:00:00 a. m.", 2, "300")},
        )
        assert examen == cons.Examen(lotes=1, sin_lote=1)

    def test_repartidas_en_dos_lotes_no_hay_un_lote_correcto(self):
        sin_radicar = _cert_de_prueba("20", (), ("100", "200"), facturas_de="10")
        sin_radicar.no_radicadas[1].factura = "HUS110"
        examen = self._examinar(
            [_cert_de_prueba("10", ("100", "999")), _cert_de_prueba("11", ("200",)), sin_radicar],
            {"20": _del_portal("1/1/2026 8:00:00 a. m.", 2, "300")},
        )
        assert examen == cons.Examen(lotes=1, sin_lote=1)

    def test_sin_lo_de_mis_radicaciones_el_lote_no_se_examina(self):
        examen = self._examinar(
            [
                _cert_de_prueba("10", ("100",)),
                _cert_de_prueba("20", (), ("100",), facturas_de="10"),
            ],
            {},
        )
        assert examen == cons.Examen()
        assert cons.lineas_del_examen(cons.Cifras(**_CIFRAS_VACIAS)) == []

    def test_la_frase_con_todo(self):
        cifras = cons.Cifras(
            **_CIFRAS_VACIAS,
            examen=cons.Examen(
                lotes=25, acierta=20, entre_varios=1, falla=0, no_halla=2, sin_lote=2
            ),
        )
        assert cons.lineas_del_examen(cifras) == [
            "El cruce, puesto a prueba en 25 lotes donde sí se conocen las facturas (los que "
            "las traen como NO RADICADAS): halló el lote correcto en 20, se equivocó en 0 y no "
            "halló nada en 2; en 1 el correcto está entre varios que coinciden. En 2 las "
            "facturas no quedaron todas en un lote, y el cruce tampoco halló ninguno"
        ]


_CIFRAS_VACIAS = dict(
    certificados=0,
    facturas=0,
    valor=Decimal(0),
    notas=0,
    valor_notas=Decimal(0),
    vacios=0,
    solo_no_radicadas=0,
    no_cuadran=0,
    repetidas=0,
    no_son=0,
)


class TestElLoteDeNoRadicadasConLasCifrasDelVacio:
    def test_las_dos_formas_de_contarlo(self):
        con_valores = _cert_de_prueba("20", (), ("100", "200"), facturas_de="X")
        sin_un_valor = _cert_de_prueba("21", (), ("100", None), facturas_de="Y")
        consolidado = _consolidado_con(
            [con_valores, sin_un_valor, _cert_de_prueba("30"), _cert_de_prueba("31")],
            {
                "21": _del_portal("1/1/2026 8:00:00 a. m.", 2, "450"),
                "30": _del_portal("1/1/2026 9:00:00 a. m.", 2, "300"),  # lo que suma el 20
                "31": _del_portal(
                    "1/1/2026 9:00:00 a. m.", 2, "450"
                ),  # lo que el portal dice del 21
            },
        )
        assert consolidado.sin_radicar_por_cargue() == {
            (2, Decimal("300")): ["20"],
            (2, Decimal("450")): ["21"],
        }
        assert [(c.cert.lote, c.sin_radicar_iguales) for c in consolidado.cruce_de_vacios()] == [
            ("30", ["20"]),
            ("31", ["21"]),
        ]


class TestElExcelConElCruceDeLosVacios:
    """Del PDF al Excel: el caso del 23866, un lote con varios que coinciden, uno con
    ninguno y uno del que el robot no anotó nada."""

    @pytest.fixture(scope="class")
    def carpeta(self, tmp_path_factory):
        base = tmp_path_factory.mktemp("cruce")
        _poner(
            base,
            "23852",
            pdf_de_certificado("23852", str(uuid.uuid4()), _las_24_del_23852(), fecha=FECHA_23852),
        )
        for lote in ("23866", "23877", "23884"):
            _poner(
                base,
                lote,
                pdf_de_certificado(
                    lote, str(uuid.uuid4()), [], cantidad=24, sin_fecha_ni_total=True
                ),
            )
        # Dos lotes de una sola consulta de $ 38.300: el mismo total por casualidad.
        _poner(
            base,
            "700030",
            pdf_de_certificado(
                "700030",
                str(uuid.uuid4()),
                [("FMED500001", "HUS600001", Decimal("38300.00"))],
                fecha="11/20/2025 3:15:00 PM",
            ),
        )
        _poner(
            base,
            "700031",
            pdf_de_certificado(
                "700031",
                str(uuid.uuid4()),
                [("FMED500002", "HUS600002", Decimal("38300.00"))],
                fecha="12/1/2025 8:00:00 AM",
            ),
        )
        # Radicó 2 y dejó 1 sin radicar: Mis Radicaciones dice las 3.
        _poner(
            base,
            "700050",
            pdf_de_certificado(
                "700050",
                str(uuid.uuid4()),
                [
                    ("FMED500010", "HUS600010", Decimal("254500.00")),
                    ("FMED500011", "HUS600011", Decimal("38300.00")),
                ],
                fecha="11/5/2026 7:45:53 AM",
                no_radicadas=(("HUS600012", Decimal("814500.00")),),
            ),
        )
        for lote, cantidad in (
            ("600010", 1),
            ("600011", 5),
            ("600013", 9),
            ("600014", 7),
            ("600015", 3),
        ):
            _poner(
                base,
                lote,
                pdf_de_certificado(
                    lote, str(uuid.uuid4()), [], cantidad=cantidad, sin_fecha_ni_total=True
                ),
            )
        # Todas no radicadas: no es un lote vacío y no entra al cruce.
        _poner(
            base,
            "600020",
            pdf_de_certificado(
                "600020",
                str(uuid.uuid4()),
                [],
                no_radicadas=(("HUS600001", Decimal("38300.00")),),
                sin_fecha_ni_total=True,
            ),
        )
        robot = base / "_robot"
        robot.mkdir()
        total = "$ 6.840.642,00"
        (robot / "avance_cuenta-de-prueba.json").write_text(
            json.dumps(
                {
                    "lotes": {
                        "23866": {"fecha": FECHA_23866, "cantidad": "24", "total": total},
                        "23877": {
                            "fecha": "8/10/2025 3:07:09 p. m.",
                            "cantidad": "24",
                            "total": total,
                        },
                        "23884": {
                            "fecha": "8/10/2025 3:09:18 p. m.",
                            "cantidad": "24",
                            "total": total,
                        },
                        "600010": {
                            "fecha": "30/11/2025 9:00:00 a. m.",
                            "cantidad": "1",
                            "total": "$ 38.300,00",
                        },
                        "600011": {
                            "fecha": "2/12/2025 10:00:00 a. m.",
                            "cantidad": "5",
                            "total": "$ 999.999,00",
                        },
                        # 600013: el robot no lo listó. 600014: el portal dice $ 0.
                        "600014": {
                            "fecha": "3/12/2025 8:00:00 a. m.",
                            "cantidad": "7",
                            "total": "$ 0,00",
                        },
                        "600015": {
                            "fecha": "5/11/2026 7:50:00 a. m.",
                            "cantidad": "3",
                            "total": "$ 1.107.300,00",
                        },
                        "700050": {
                            "fecha": "5/11/2026 7:45:15 a. m.",
                            "cantidad": "3",
                            "total": "$ 1.107.300,00",
                        },
                        # El lote con todas no radicadas: se examina con él el cruce.
                        "600020": {
                            "fecha": "21/11/2025 9:00:00 a. m.",
                            "cantidad": "1",
                            "total": "$ 38.300,00",
                        },
                        # Mis Radicaciones dice $ 38.000 del 700030, y su certificado
                        # suma $ 38.300: los dos totales de un lote no son iguales.
                        "700030": {
                            "fecha": "20/11/2025 3:10:00 p. m.",
                            "cantidad": "1",
                            "total": "$ 38.000,00",
                        },
                    }
                }
            ),
            encoding="utf-8",
        )
        return base

    @pytest.fixture(scope="class")
    def armado(self, carpeta):
        return cons.armar_consolidado(carpeta, carpeta / "c.xlsx")

    @pytest.fixture(scope="class")
    def libro(self, armado):
        return openpyxl.load_workbook(armado[0])

    def test_las_hojas(self, libro):
        assert libro.sheetnames == [
            "LEEME",
            "FACTURAS RADICADAS",
            "RESUMEN POR LOTE",
            "NOTAS DE AJUSTE",
            "SIN FACTURAS RADICADAS",
            "CRUCE DE LOTES VACÍOS",
            "FACTURAS DEL CRUCE",
            "FACTURAS DE LOTES SIN RADICAR",
            "NO RADICADAS",
            "REVISAR",
        ]
        assert all(len(nombre) <= 31 for nombre in libro.sheetnames)  # el tope de Excel

    def test_el_cruce_lote_por_lote(self, libro):
        hoja = libro["CRUCE DE LOTES VACÍOS"]
        assert [c.value for c in hoja[1]] == [
            "LOTE VACÍO",
            "FECHA EN MIS RADICACIONES",
            "FACTURAS EN MIS RADICACIONES",
            "TOTAL FACTURADO EN MIS RADICACIONES",
            "QUÉ SALIÓ DEL CRUCE",
            "LOTES RADICADOS CON ESA CANTIDAD Y ESE TOTAL",
            "LOTE QUE COINCIDE (EL MÁS CERCANO EN FECHA)",
            "RADICADO EL",
            "DÍAS ENTRE LOS DOS",
            "FACTURAS RADICADAS EN ESE LOTE",
            "TOTAL RADICADO DE ESE LOTE",
            "NO RADICADAS EN ESE LOTE",
            "ESE LOTE EN MIS RADICACIONES: FACTURAS",
            "ESE LOTE EN MIS RADICACIONES: TOTAL FACTURADO",
            "LOS OTROS LOTES QUE COINCIDEN",
            "OTROS LOTES VACÍOS CON ESA CANTIDAD Y ESE TOTAL",
            "LOTES CON TODAS NO RADICADAS, CON ESA CANTIDAD Y ESE TOTAL",
            "PISTA: RADICADOS A MENOS DE 24 HORAS, CON LA MISMA CANTIDAD Y UN TOTAL PARECIDO",
            "CERTIFICADO DEL LOTE QUE COINCIDE",
        ]
        todas = {f[0]: f for f in hoja.iter_rows(min_row=2, values_only=True)}
        # El 600020 trae como NO RADICADA la consulta de $ 38.300 que radicó el 700030:
        # tiene las dos cifras del vacío 600010, y su certificado sí dice cuál era.
        assert {lote: f[16] for lote, f in todas.items() if f[16]} == {
            600010: "600020 (sus facturas quedaron en: lote 700030 (1))"
        }
        # El 600011 no coincide con ninguno y no hay un lote parecido ese día: sin pista.
        assert {lote: f[17] for lote, f in todas.items() if f[17]} == {}
        # Lo que Mis Radicaciones dice del lote que coincide: del 23852 y del 700031 el
        # robot no anotó nada; del 700050, las 3 facturas y el total que lo hacen coincidir.
        assert {lote: f[12:14] for lote, f in todas.items() if f[12] is not None} == {
            600015: (3, 1107300)
        }
        # Sin esas dos columnas, como eran antes: de la fecha a los otros lotes vacíos.
        filas = {lote: f[1:12] + f[14:16] for lote, f in todas.items()}
        assert list(filas) == [23866, 23877, 23884, 600010, 600011, 600013, 600014, 600015]
        radicado_el = datetime(2025, 10, 8, 15, 18, 39)
        assert filas[23866] == (
            datetime(2025, 10, 8, 15, 4, 52),
            24,
            6840642,
            cons.CRUCE_UNO,
            1,
            23852,
            radicado_el,
            0,
            24,
            6840642,
            0,
            None,
            "23877; 23884",
        )
        assert filas[23884][3:8] == (cons.CRUCE_UNO, 1, 23852, radicado_el, 0)
        assert filas[23884][12] == "23866; 23877"
        # Una consulta de $ 38.300: dos lotes radicaron eso. Primero el más cercano.
        assert filas[600010][3:13] == (
            cons.CRUCE_VARIOS,
            2,
            700031,
            datetime(2025, 12, 1, 8, 0),
            1,
            1,
            38300,
            0,
            "lote 700030 (radicado el 20/11/2025, 10 días antes)",
            None,
        )
        assert filas[600011][3:13] == (cons.CRUCE_NINGUNO, 0) + (None,) * 8
        # Del 600013 el robot no anotó nada, y del 600014 el portal dice $ 0.
        assert filas[600013] == (None, None, None, cons.CRUCE_SIN_DATOS) + (None,) * 9
        assert filas[600014][:5] == (datetime(2025, 12, 3, 8, 0), 7, 0, cons.CRUCE_SIN_DATOS, None)
        # El 700050 radicó 2 de las 3 que dice Mis Radicaciones.
        assert filas[600015][3:11] == (
            cons.CRUCE_UNO,
            1,
            700050,
            datetime(2026, 11, 5, 7, 45, 53),
            0,
            2,
            292800,
            1,
        )

    def test_los_formatos_el_enlace_y_el_amarillo(self, libro):
        hoja = libro["CRUCE DE LOTES VACÍOS"]
        assert hoja["B2"].number_format == cons.FORMATO_FECHA
        assert hoja["H2"].number_format == cons.FORMATO_FECHA
        assert hoja["D2"].number_format == cons.FORMATO_PESOS
        assert hoja["K2"].number_format == cons.FORMATO_PESOS
        assert hoja["N2"].number_format == cons.FORMATO_PESOS
        assert hoja["S2"].hyperlink.target.startswith("23852/Certificado_Radicacion_23852_")
        por_lote = {fila[0].value: fila for fila in hoja.iter_rows(min_row=2)}
        # El que no coincide con ninguno no lleva enlace: no hay certificado que mostrar.
        assert por_lote[600011][18].value is None and por_lote[600011][18].hyperlink is None
        amarillos = {
            lote for lote, fila in por_lote.items() if fila[4].fill.fgColor.rgb == "00FFF2CC"
        }
        assert amarillos == {600010, 600011, 600013, 600014}

    def test_las_facturas_del_lote_que_coincide(self, libro):
        hoja = libro["FACTURAS DEL CRUCE"]
        assert [c.value for c in hoja[1]] == [
            "LOTE VACÍO",
            "LOTE QUE COINCIDE",
            "N. RADICADO",
            "N. FACTURA",
            "VALOR RADICADO",
            "FECHA RADICACIÓN",
            "FACTURA COMO EN DINÁMICA",
            "CERTIFICADO DEL LOTE QUE COINCIDE",
        ]
        filas = list(hoja.iter_rows(min_row=2, values_only=True))
        # Las 24 del 23852, una vez por cada lote vacío de ese cargue, y las 2 del 700050.
        # Del lote con varios que coinciden no se lista ninguna: no se sabe cuál es.
        assert [(f[0], f[1]) for f in filas] == (
            [(23866, 23852)] * 24
            + [(23877, 23852)] * 24
            + [(23884, 23852)] * 24
            + [(600015, 700050)] * 2
        )
        assert filas[0][2:7] == (
            "FMED172000",
            "HUS415000",
            254500,
            datetime(2025, 10, 8, 15, 18, 39),
            "HUS0000415000",
        )
        assert sum(f[4] for f in filas[:24]) == 6840642
        assert [f[3] for f in filas[-2:]] == ["HUS600010", "HUS600011"]
        assert hoja["E2"].number_format == cons.FORMATO_PESOS
        assert hoja["H2"].hyperlink.target.startswith("23852/Certificado_Radicacion_23852_")

    def test_las_cifras_y_las_frases(self, armado, libro):
        cifras = cons.cifras_de(armado[1])
        assert (cifras.vacios, cifras.solo_no_radicadas) == (8, 1)
        assert (
            cifras.cruce_uno,
            cifras.cruce_varios,
            cifras.cruce_ninguno,
            cifras.cruce_sin_datos,
        ) == (4, 1, 1, 2)
        assert cifras.cruzados == 6
        del_cruce = [
            "Cruce de los lotes vacíos (cantidad de facturas y total, contra los lotes "
            "radicados): 4 con un solo lote que coincide, 1 con varios y 1 con ninguno; de 2 "
            "falta lo de Mis Radicaciones",
            "Sin lote que coincida: 1 lote vacío, que dice 5 facturas por $ 999.999,00",
        ]
        del_cruce += [
            "De esos, 0 con una pista (un lote radicado a menos de 24 horas, con la misma "
            "cantidad de facturas y un total parecido), que hay que comprobar, y 1 sin pista",
            "Lotes vacíos con las dos cifras de un lote que lista sus facturas como NO "
            "RADICADAS: 1 (ahí se ve cuáles eran)",
        ]
        # El 600020 tiene su única factura radicada en el 700030, y la NO RADICADA del
        # 700050 (HUS600012) no está radicada en ningún lote.
        de_no_radicadas = [
            "Lotes con todas sus facturas como NO RADICADAS: 1. En 1, todas quedaron "
            "radicadas en otro lote",
            "Facturas NO RADICADAS que no están radicadas en ningún lote: 1, por $ 814.500,00",
        ]
        # El examen: la factura del 600020 quedó en el 700030, que es uno de los dos lotes
        # de una consulta de $ 38.300. Y Mis Radicaciones dice $ 38.000 del 700030.
        examen = (
            "El cruce, puesto a prueba en 1 lote donde sí se conocen las facturas (los que las "
            "traen como NO RADICADAS): halló el lote correcto en 0, se equivocó en 0 y no halló "
            "nada en 0; en 1 el correcto está entre varios que coinciden"
        )
        dos_totales = (
            "Lotes donde el certificado no suma el Total Facturado de Mis Radicaciones: 1 de 3 "
            "comparados. En 1 suma de más ($ 300,00) y en 0 de menos ($ 0,00)"
        )
        consola = cons.resumen_en_texto(armado[1])
        assert consola[4:12] == de_no_radicadas + del_cruce + [examen, dos_totales]
        leeme = [str(f[0] or "") for f in libro["LEEME"].iter_rows(values_only=True)]
        assert del_cruce[0] + ". Está en la hoja CRUCE DE LOTES VACÍOS." in leeme
        for linea in de_no_radicadas + del_cruce[1:] + [examen]:
            assert linea + "." in leeme, linea
        assert dos_totales + ". Están en la hoja RESUMEN POR LOTE." in leeme
        junto = " ".join(leeme)
        assert "CRUCE DE LOTES VACÍOS: cada lote vacío contra los lotes" in junto
        assert "FACTURAS DEL CRUCE: las facturas radicadas del lote que coincide" in junto
        assert "no lo dice el portal" in junto and "el lote vacío 23866 dice 24 facturas" in junto
        assert "Con ellos el cruce se pone a prueba cada vez que se arma este Excel" in junto
        assert "Los dos totales de un lote." in junto and "Es solo una pista" in junto

    def test_el_resumen_por_lote_compara_con_mis_radicaciones(self, libro):
        hoja = libro["RESUMEN POR LOTE"]
        assert [c.value for c in hoja[1]][13:17] == [
            "FACTURAS EN MIS RADICACIONES",
            "TOTAL FACTURADO EN MIS RADICACIONES",
            "LO DEL CERTIFICADO MENOS EL TOTAL FACTURADO",
            "CERTIFICADO",
        ]
        filas = {f[0]: f[13:16] for f in hoja.iter_rows(min_row=2, values_only=True)}
        # El 700030 radicó $ 38.300 y Mis Radicaciones dice $ 38.000: $ 300 de más.
        assert filas[700030] == (1, 38000, 300)
        # El 700050: lo radicado y lo no radicado suman el Total Facturado.
        assert filas[700050] == (3, 1107300, 0)
        assert filas[600020] == (1, 38300, 0)
        # Del 23852 el robot no anotó nada; en un vacío no hay qué comparar.
        assert filas[23852] == (None, None, None)
        assert filas[23866] == (24, 6840642, None)
        por_lote = {fila[0].value: fila for fila in hoja.iter_rows(min_row=2)}
        assert por_lote[700030][14].number_format == cons.FORMATO_PESOS
        assert por_lote[700030][15].number_format == cons.FORMATO_PESOS
        assert por_lote[700030][16].hyperlink.target.startswith("700030/Certificado_")

    def test_el_cruce_no_cambia_las_facturas_radicadas(self, armado, libro):
        """Las facturas del cruce son una vista: no se suman al valor radicado."""
        assert len(armado[1].filas()) == 24 + 1 + 1 + 2
        assert libro["FACTURAS RADICADAS"].max_row == 1 + 28
        assert armado[1].repetidas() == {}


def test_el_cruce_sin_lotes_vacios_lo_dice_la_hoja(tmp_path):
    _poner(tmp_path, "700010", pdf_de_certificado("700010", str(uuid.uuid4()), _filas(2)))
    ruta, consolidado = cons.armar_consolidado(tmp_path, tmp_path / "c.xlsx")
    libro = openpyxl.load_workbook(ruta)
    assert libro["CRUCE DE LOTES VACÍOS"]["E2"].value == (
        "Ningún certificado vino vacío: no hay nada que cruzar."
    )
    assert "FACTURAS DEL CRUCE" not in libro.sheetnames
    assert not any("Cruce" in linea for linea in cons.resumen_en_texto(consolidado))


def test_los_vacios_leidos_en_el_portal_sin_facturas_se_dicen_asi(tmp_path):
    """Lo que pasó con los 204 de verdad: el «Resumen» de todos vino sin facturas."""
    _poner(tmp_path, "700010", pdf_de_certificado("700010", str(uuid.uuid4()), _filas(2)))
    for lote in ("600001", "600003"):
        _poner(
            tmp_path,
            lote,
            pdf_de_certificado(lote, str(uuid.uuid4()), [], cantidad=3, sin_fecha_ni_total=True),
        )
    resumenes = tmp_path / "_robot" / "resumenes"
    resumenes.mkdir(parents=True)
    for lote in ("600001", "600003"):
        (resumenes / f"{lote}.json").write_text(
            json.dumps(_resumen_leido(lote, [])), encoding="utf-8"
        )
    ruta, consolidado = cons.armar_consolidado(tmp_path, tmp_path / "c.xlsx")
    consola = cons.resumen_en_texto(consolidado)
    assert (
        "Lotes vacíos con el «Resumen» leído en el portal: 2 de 2. Ninguno trae facturas en el "
        "portal (esa pestaña solo lista las radicadas)" in consola
    )
    # Sin lo de Mis Radicaciones (aquí no hay avance del robot), el cruce no se puede.
    assert (
        "Cruce de los lotes vacíos: no se pudo. De los 2 falta lo que Mis Radicaciones dice de "
        "cada uno (lo anota el robot al listar los lotes)" in consola
    )
    leeme = " ".join(
        str(f[0] or "") for f in openpyxl.load_workbook(ruta)["LEEME"].iter_rows(values_only=True)
    )
    assert (
        "De los 2 vacíos, el robot leyó en el portal el «Resumen» de 2. Ninguno trae facturas: "
        "su pestaña «Facturas» solo lista las radicadas" in leeme
    )


class _AvanceDePrueba:
    def __init__(self, lotes: dict[str, dict]) -> None:
        self.lotes = lotes


class TestCualesLotesSeLeen:
    @pytest.fixture
    def consolidado(self, tmp_path):
        _poner(tmp_path, "700010", pdf_de_certificado("700010", GUID_657906, _filas(3)))
        _poner(
            tmp_path,
            "700030",
            pdf_de_certificado("700030", str(uuid.uuid4()), _filas(2, 43300000, 600100)),
        )
        for lote in ("600001", "600005"):
            _poner(
                tmp_path,
                lote,
                pdf_de_certificado(
                    lote, str(uuid.uuid4()), [], cantidad=3, sin_fecha_ni_total=True
                ),
            )
        return cons.consolidar(tmp_path)

    def test_solo_los_vacios_de_la_cuenta_con_la_que_se_entro(self, consolidado):
        avance = _AvanceDePrueba(
            {
                "600001": {"lote": "600001", "fecha": "5/11/2026 7:45:15 a. m.", "guid": "g-1"},
                "700010": {"lote": "700010", "fecha": "4/11/2026 7:45:15 a. m.", "href": "x"},
            }
        )
        (registro,) = bot.lotes_vacios_de_la_cuenta(consolidado, avance)
        assert registro["lote"] == "600001"  # el 600005 es de otra cuenta
        assert registro["href"].endswith("/Radicacion/ResumenRadicadoMasivo/g-1")
        assert "href" not in avance.lotes["600001"]  # no se toca el avance

    def test_el_lote_de_comparacion_es_el_mas_nuevo_con_certificado_normal(self, consolidado):
        avance = _AvanceDePrueba(
            {
                "600001": {"lote": "600001", "href": "v"},
                "700010": {"lote": "700010", "href": "a"},
                "700030": {"lote": "700030", "href": "b"},
            }
        )
        registro, cert = bot.lote_de_comparacion(consolidado, avance)
        assert (registro["lote"], cert.lote, len(cert.radicadas)) == ("700030", "700030", 2)
        assert bot.lote_de_comparacion(consolidado, _AvanceDePrueba({"600001": {}})) is None

    def test_la_comparacion_con_el_certificado(self, consolidado):
        cert = next(c for c in consolidado.certificados if c.lote == "700010")
        facturas = [[f.factura, "$1", "Radicada", f.radicado] for f in cert.radicadas]
        igual = bot.comparar_con_el_certificado(_resumen_leido("700010", facturas), cert, {"HUS"})
        assert (
            igual["reconocio"],
            igual["en_pestana"],
            igual["en_certificado"],
            igual["iguales"],
        ) == (
            True,
            3,
            3,
            3,
        )
        # El portal las muestra sin el prefijo: se comparan por el número.
        sin_prefijo = [[f.factura[3:], "$1", "Radicada", f.radicado] for f in cert.radicadas]
        por_numero = bot.comparar_con_el_certificado(
            _resumen_leido("700010", sin_prefijo), cert, {"HUS"}
        )
        assert (por_numero["reconocio"], por_numero["iguales"]) == (True, 3)
        # Si falta una, se dice cuál.
        falta = bot.comparar_con_el_certificado(
            _resumen_leido("700010", facturas[:2]), cert, {"HUS"}
        )
        assert falta["reconocio"] and falta["iguales"] == 2
        assert falta["solo_en_certificado"] == [cons.factura_dgh(cert.radicadas[2].factura)]
        # Ninguna coincide: esa columna no es la de las facturas.
        otras = bot.comparar_con_el_certificado(
            _resumen_leido("700010", [["HUS111111", "$1"], ["HUS222222", "$2"]]), cert, {"HUS"}
        )
        assert not otras["reconocio"] and otras["solo_en_pestana"] == [
            "HUS0000111111",
            "HUS0000222222",
        ]
        nada = bot.comparar_con_el_certificado(_resumen_leido("700010", None), cert, {"HUS"})
        assert not nada["reconocio"] and nada["en_pestana"] == 0

    def test_lo_que_trajo_el_resumen_en_una_linea(self):
        leido = _resumen_leido("1", [["HUS1001", "$1"], ["HUS1002", "$2"]])
        assert bot.lo_que_trajo_el_resumen(leido, {"HUS"}) == (
            "«Detalle»: sin tablas; «Facturas»: 2 fila(s) en 1 tabla(s); 2 factura(s) reconocida(s)"
        )
        leido["pestanas"][0]["hallada"] = False
        assert bot.lo_que_trajo_el_resumen(leido, {"HUS"}).startswith("«Detalle»: no está; ")

    def test_el_resumen_que_quedo_a_medias_se_vuelve_a_leer(self, tmp_path):
        leido = _resumen_leido("600001", [])
        bot.guardar_resumen(tmp_path, leido)
        assert bot.resumen_guardado(tmp_path, "600001") == leido
        bot.guardar_resumen(tmp_path, leido | {"ok": False, "notas": ["no encontré la pestaña"]})
        assert bot.resumen_guardado(tmp_path, "600001") is None
        assert bot.resumen_guardado(tmp_path, "999") is None
        assert not list((tmp_path / "_robot" / "resumenes").glob("*.tmp"))

    def test_las_cifras_de_la_corrida(self):
        cifras = bot.CifrasVacios(vacios=5, leidos=3, ya_estaban=2, facturas=40, comparacion="x")
        assert cifras.texto() == [
            "Lotes vacíos de esta cuenta: 5",
            "Leídos ahora: 3",
            "Ya estaban leídos: 2",
            "Con error: 0",
            "Facturas que traían, según la pestaña «Facturas»: 40",
            "Lote de comparación: x",
        ]


def _lotes_con_vacios() -> list[dict]:
    """Los doce lotes de siempre y tres con el certificado vacío. La pestaña «Facturas»
    del 660001 trae siete facturas (dos páginas): dos quedaron radicadas en otro lote.
    La del 660002 no trae ninguna. La del 660003 trae dos, y Mis Radicaciones dice 3."""
    lotes = _lotes_de_prueba()
    radicadas = [(r, f) for r, f, _ in lotes[3]["filas"]][:2]
    en_pestana = {
        "660001": [[f, "$254.500,00", "Rechazada", ""] for _, f in radicadas]
        + [[f"HUS99000{i}", "$38.300,00", "Rechazada", ""] for i in range(1, 6)],
        "660002": [],
        "660003": [
            ["HUS990010", "$1.000,00", "Devuelta", ""],
            ["HUS990011", "$2.000,00", "Devuelta", ""],
        ],
    }
    cantidades = {"660001": 7, "660002": 12, "660003": 3}
    detalle = (
        "<table><thead><tr><th>Validación</th><th>Resultado</th></tr></thead><tbody>"
        "<tr><td>Estructura del RIPS</td><td>Rechazado</td></tr></tbody></table>"
    )
    for i, numero in enumerate(en_pestana):
        guid = str(uuid.uuid4())
        lotes.append(
            {
                "lote": numero,
                "guid": guid,
                "fecha": datetime(2026, 11, 6, 9, i),
                "filas": [],
                "pdf": pdf_de_certificado(
                    numero, guid, [], cantidad=cantidades[numero], sin_fecha_ni_total=True
                ),
                "certificado": True,
                "cantidad": cantidades[numero],
                "en_pestana": en_pestana[numero],
                "detalle": detalle,
            }
        )
    return lotes


def _resumen_en_disco(salida: Path, lote: str) -> dict:
    return json.loads((salida / "_robot" / "resumenes" / f"{lote}.json").read_text("utf-8"))


@pytest.mark.parametrize("pestanas", ["en-la-pagina", "se-piden", "con-cuenta"])
def test_vacios_lee_las_pestanas_de_cada_lote_vacio(portal, correr, pestanas, caplog):
    falso = portal(_lotes_con_vacios(), pestanas=pestanas)
    assert correr(falso, "--todos") == 1  # 1: el 658040 no tiene certificado
    salida = correr.salida
    abiertos_antes = len(falso.resumenes)
    caplog.clear()
    assert correr(falso, "--vacios") == 0
    # Abrió cuatro «Resumen»: el de comparación (el lote normal más nuevo) y los tres vacíos.
    assert falso.resumenes[abiertos_antes:] == ["658120", "660001", "660002", "660003"]
    assert sorted(p.stem for p in (salida / "_robot" / "resumenes").glob("*.json")) == [
        "658120",
        "660001",
        "660002",
        "660003",
    ]
    lotes = {x["lote"]: x for x in falso.lotes}

    # El lote de comparación: la pestaña trae las mismas facturas de su certificado.
    comparacion = _resumen_en_disco(salida, "658120")
    assert comparacion["comparacion"]["reconocio"]
    assert comparacion["comparacion"]["iguales"] == len(lotes["658120"]["filas"])
    assert "BIEN: la pestaña «Facturas» trae las mismas" in caplog.text

    # 660001: las siete facturas, con las dos páginas de la tabla.
    leido = _resumen_en_disco(salida, "660001")
    assert leido["ok"] and leido["notas"] == [] and leido["avisos"] == []
    assert dict(leido["campos"])["N. Lote"] == "660001"
    assert dict(leido["campos"])["Cantidad facturas"] == "7"
    assert dict(leido["campos"])["Valor Total Radicado"] == "$0,00"
    detalle, facturas = leido["pestanas"]
    assert (detalle["nombre"], facturas["nombre"]) == ("Detalle", "Facturas")
    assert detalle["tablas"][0]["encabezados"] == ["Validación", "Resultado"]
    assert detalle["tablas"][0]["filas"] == [["Estructura del RIPS", "Rechazado"]]
    (tabla,) = facturas["tablas"]
    assert tabla["encabezados"] == ["N. Factura", "Valor", "Estado", "N. Radicado"]
    assert tabla["filas"] == lotes["660001"]["en_pestana"]
    assert "Siguiente" in tabla["modo"]
    # 660002: la pestaña no trae ninguna.
    (vacia,) = _resumen_en_disco(salida, "660002")["pestanas"][1]["tablas"]
    assert vacia["filas"] == [] and vacia["vacia"] == "Ningún dato disponible en esta tabla"
    # 660003: trae dos y Mis Radicaciones dice tres. Se anota, y queda leído.
    tercero = _resumen_en_disco(salida, "660003")
    assert tercero["ok"] and tercero["avisos"] == [
        "Mis Radicaciones dice 3 facturas y la pestaña «Facturas» trae 2"
    ]
    if pestanas == "se-piden":
        assert falso.facturas_pedidas == ["658120", "660001", "660002", "660003"]

    # La pantalla del lote de comparación y la del primer vacío quedan guardadas.
    mapa = sorted(p.name for p in (salida / "_robot" / "mapa_resumen").iterdir())
    for lote in ("658120", "660001"):
        for parte in ("1_lote", "2_detalle", "3_facturas"):
            assert f"lote_{lote}_{parte}.png" in mapa
            assert f"esqueleto_lote_{lote}_{parte}.html" in mapa
    assert not any("660002" in nombre or "660003" in nombre for nombre in mapa)
    # El esqueleto guarda cómo está armada la pestaña, sin los datos: los encabezados
    # quedan, y las facturas y los valores van tapados.
    esqueleto = (
        salida / "_robot" / "mapa_resumen" / "esqueleto_lote_660001_3_facturas.html"
    ).read_text("utf-8")
    assert '<table id="tf"' in esqueleto and "N. Factura" in esqueleto
    assert "HUS990001" not in esqueleto and "38.300" not in esqueleto

    # El consolidado lo pasa al Excel.
    (excel,) = salida.glob("CONSOLIDADO_CERTIFICADOS_NUEVA_EPS_*.xlsx")
    libro = openpyxl.load_workbook(excel)
    filas = list(libro["FACTURAS DE LOTES SIN RADICAR"].iter_rows(min_row=2, values_only=True))
    del_660001 = [f for f in filas if f[0] == 660001]
    assert [f[2] for f in del_660001] == [f[0] for f in lotes["660001"]["en_pestana"]]
    radicado, factura, _ = lotes["657960"]["filas"][0]
    assert del_660001[0][3] == f"Sí: lote 657960 (radicado {radicado})"
    assert del_660001[0][2] == factura
    assert [f[3] for f in del_660001[2:]] == ["No, en ningún certificado leído"] * 5
    assert [f[3] for f in filas if f[0] == 660002] == [
        "La pestaña «Facturas» no trae facturas: Ningún dato disponible en esta tabla"
    ]
    assert len([f for f in filas if f[0] == 660003]) == 2
    assert len(list(libro["DETALLE DE LOTES SIN RADICAR"].iter_rows(min_row=2))) == 3
    assert (
        "Lotes vacíos con el «Resumen» leído en el portal: 3 de 3. Traían 9 facturas: 2 radicadas"
        in caplog.text
    )
    assert "Lotes vacíos de esta cuenta: 3" in caplog.text
    _sin_la_clave(salida)


def test_vacios_no_oprime_el_renglon_del_menu_que_se_llama_igual(portal, correr, monkeypatch):
    """En el menú hay un renglón «Facturas». La pestaña es la que está junto a «Lote» y
    «Detalle»: el robot no puede oprimir el del menú."""
    falso = portal(_lotes_con_vacios())
    assert correr(falso, "--todos") == 1
    oprimio: list[bool] = []
    original = bot.leer_tablas_visibles

    def mirar(page):
        oprimio.append(bool(page.evaluate("() => !!window.__seOprimioElMenu")))
        return original(page)

    monkeypatch.setattr(bot, "leer_tablas_visibles", mirar)
    assert correr(falso, "--vacios") == 0
    assert oprimio and not any(oprimio)


def test_vacios_sigue_donde_iba(portal, correr, caplog):
    falso = portal(_lotes_con_vacios())
    assert correr(falso, "--todos") == 1
    salida = correr.salida
    inicio = len(falso.resumenes)
    # El piloto: el lote de comparación y un solo lote vacío.
    assert correr(falso, "--vacios", "--max-lotes", "1") == 0
    assert falso.resumenes[inicio:] == ["658120", "660001"]
    # Después, los que faltan. El de comparación se lee otra vez; su pantalla no se
    # guarda de nuevo, ni la de otro lote vacío.
    mapa_antes = sorted(p.name for p in (salida / "_robot" / "mapa_resumen").iterdir())
    assert correr(falso, "--vacios") == 0
    assert falso.resumenes[inicio + 2 :] == ["658120", "660002", "660003"]
    assert sorted(p.name for p in (salida / "_robot" / "mapa_resumen").iterdir()) == mapa_antes
    # Con todo leído no vuelve a abrir ningún «Resumen».
    caplog.clear()
    hasta_aqui = len(falso.resumenes)
    assert correr(falso, "--vacios") == 0
    assert len(falso.resumenes) == hasta_aqui
    assert "Los lotes vacíos de esta cuenta ya estaban leídos." in caplog.text
    assert "Ya estaban leídos: 3" in caplog.text


def test_vacios_si_no_reconoce_las_facturas_deja_las_pantallas_y_para(portal, correr, caplog):
    """Las pestañas de «Detalle» y «Facturas» no se habían visto por dentro al escribir el
    robot. Si no reconoce las facturas del lote de comparación, no recorre los 204: lee
    uno, deja las pantallas y para."""
    falso = portal(_lotes_con_vacios(), pestanas="de-adorno")
    assert correr(falso, "--todos") == 1
    salida = correr.salida
    inicio = len(falso.resumenes)
    caplog.clear()
    assert correr(falso, "--vacios") == 1
    assert falso.resumenes[inicio:] == ["658120", "660001"]
    assert not _resumen_en_disco(salida, "658120")["comparacion"]["reconocio"]
    assert (
        "no reconocí las facturas en la pestaña «Facturas» del lote de comparación" in caplog.text
    )
    assert "mande esa carpeta para ajustar el robot" in caplog.text
    mapa = sorted(p.name for p in (salida / "_robot" / "mapa_resumen").iterdir())
    assert "lote_658120_1_lote.png" in mapa and "lote_660001_1_lote.png" in mapa
    assert "esqueleto_lote_660001_3_facturas.html" in mapa
    # El esqueleto guarda cómo está armada la pantalla, que es lo que hace falta para
    # ajustar el robot.
    esqueleto = (
        salida / "_robot" / "mapa_resumen" / "esqueleto_lote_658120_3_facturas.html"
    ).read_text("utf-8")
    assert 'data-robot-pestana="FACTURAS"' in esqueleto
    assert "oprimí la pestaña «Facturas» y la pantalla no cambió" in caplog.text


def test_vacios_si_se_cae_la_sesion_vuelve_a_entrar(portal, correr):
    falso = portal(_lotes_con_vacios())
    assert correr(falso, "--todos") == 1
    entradas = falso.entradas
    falso.cerrar_sesion_en_resumen = len(falso.resumenes) + 3  # al abrir el segundo vacío
    assert correr(falso, "--vacios") == 0
    assert falso.entradas == entradas + 2  # la de la corrida y la de volver a entrar
    assert _resumen_en_disco(correr.salida, "660002")["ok"]
    assert _resumen_en_disco(correr.salida, "660003")["ok"]


def test_vacios_sin_certificados_vacios_no_abre_el_navegador(portal, correr, capsys):
    falso = portal()
    assert correr(falso, "--todos") == 1
    entradas = falso.entradas
    assert correr(falso, "--vacios") == 0
    assert falso.entradas == entradas
    assert "Ningún certificado de la carpeta está vacío" in capsys.readouterr().out


def test_vacios_sin_certificados_en_la_carpeta(portal, correr, capsys):
    assert correr(portal(), "--vacios") == 2
    assert "en esa carpeta no hay certificados" in capsys.readouterr().out
