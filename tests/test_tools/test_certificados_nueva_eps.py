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
        lecturas = carpeta / "_robot" / "lecturas" / cons.VERSION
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
            cons.VERSION
        ]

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
        assert hoja["J2"].hyperlink.target.startswith("600001/Certificado_Radicacion_600001_")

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
        lecturas = carpeta / "_robot" / "lecturas" / cons.VERSION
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
        for lectura in (carpeta / "_robot" / "lecturas" / cons.VERSION).glob("*.json"):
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
    assert libro["RESUMEN POR LOTE"]["N2"].hyperlink.target == archivo.replace("\\", "/")
    assert libro["RESUMEN POR LOTE"]["N2"].value == archivo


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
    for opcion in ("--piloto", "--todos", "--lotes", "--consolidar"):
        assert opcion in texto


def test_la_guia_dice_los_pasos_y_no_trae_usuarios():
    texto = GUIA.read_text(encoding="utf-8")
    for frase in (
        "DESCARGAR_CERTIFICADOS_NUEVA_EPS.cmd",
        "NUEVA EPS CERTIFICADOS DE RADICACION",
        "CONSOLIDADO_CERTIFICADOS_NUEVA_EPS",
    ):
        assert frase in texto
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
    ) -> None:
        self.lotes = lotes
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
            else:
                self._enviar(h, self.resumen(lote))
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
                "cantidad": len(x["filas"]),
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
        return RESUMEN.replace("__LOTE__", lote["lote"]).replace("__OPCIONES__", opciones)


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

RESUMEN = """<!doctype html><html><body>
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
