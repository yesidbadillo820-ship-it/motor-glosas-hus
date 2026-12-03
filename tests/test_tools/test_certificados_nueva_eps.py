"""Certificados de radicación de NUEVA EPS (FACTRAMED): el robot que los baja
(tools/descargar_certificados_nueva_eps.py) y el consolidado en Excel
(tools/consolidar_certificados_nueva_eps.py). Lo pidió Yesid el 03-12-2026.

Tres clases de pruebas:
- el certificado real del lote 657906 (03-12-2026), como lo lee pdfplumber, sin el
  nombre de quien radicó. Es el caso real del mandamiento 12;
- certificados armados a propósito con reportlab: varias páginas, el valor en el
  renglón de abajo, facturas no radicadas, totales que no cuadran;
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
) -> bytes:
    """Un certificado como el de FACTRAMED: renglones en el mismo orden, con encabezado
    y pie en cada página."""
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
        fecha,
        "Cantidad de facturas",
        str(cantidad if cantidad is not None else len(filas) + len(no_radicadas)),
        f"Total Radicado {guid}",
        f"$ {total:,.2f}",
        "Usuario radica",
        "[USUARIO]",
        "- FACTURAS RADICADAS",
        "N. Radicado N. Factrura Razón social Valor Radicado",
    ):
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
    renglon(_pesos_us(total))
    renglon("- FACTURAS NO RADICADAS")
    renglon("Valor Radicado")
    renglon("N. Factrura Razón social")
    for factura, valor in no_radicadas:
        renglon(f"{factura} E.S.E. HOSPITAL UNIVERSITARIO DE {_pesos_us(valor)}")
        renglon("SANTANDER")
    renglon("- SOPORTES")
    renglon("N. Factura Etiqueta Archivo Fecha Cargue")
    for _, factura, _ in filas[:3]:
        renglon(f"{factura} FEV FEV_900006037_{factura}.pdf 11/5/2026 7:45 AM")
    pie()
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
        assert libro.sheetnames == [
            "LEEME",
            "FACTURAS RADICADAS",
            "RESUMEN POR LOTE",
            "NO RADICADAS",
            "REVISAR",
        ]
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
        assert [(r[0], r[3], r[4], r[8]) for r in resumen] == [
            (700010, 4, 4, "SÍ"),
            (700011, 2, 2, "SÍ"),
            (700012, 1, 1, "SÍ"),
        ]
        revisar = list(libro["REVISAR"].iter_rows(min_row=2, values_only=True))
        assert revisar[0][0] == "FACTURA EN VARIOS LOTES"
        assert revisar[0][2] == "HUS0000578845: lotes 700010, 700012"
        assert any(r[0] == "NO ES UN CERTIFICADO" for r in revisar)

    def test_la_segunda_vez_no_relee_los_pdf(self, carpeta, monkeypatch):
        cons.armar_consolidado(carpeta, carpeta / "c.xlsx")
        assert len(list((carpeta / "_robot" / "lecturas").glob("*.json"))) == 4

        def no_debia(*a, **k):
            raise AssertionError("releyó un PDF que no cambió")

        monkeypatch.setattr(cons, "texto_del_pdf", no_debia)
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
    assert bot.fecha_del_portal("") is None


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
    ) -> None:
        self.lotes = lotes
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
  let filas = [], pagina = 0;
  const iso = v => /^\\d{4}-/.test(v) ? v : v.split('/').reverse().join('-');
  function filtrarDatos() {
    const d = iso(document.getElementById('desde').value), h = iso(document.getElementById('hasta').value);
    filas = DATOS.filter(x => x.fecha.slice(0, 10) >= d && x.fecha.slice(0, 10) <= h);
    pagina = 0;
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


def _lotes_de_prueba() -> list[dict]:
    """Doce lotes en tres meses (sep-2025, nov-2026 y dic-2026). El 658040 no tiene
    certificado en el portal."""
    fechas = (
        [datetime(2025, 9, 10 + i, 8, 0) for i in range(3)]
        + [datetime(2026, 11, 5, 7, 45) + timedelta(hours=i) for i in range(7)]
        + [datetime(2026, 12, 1, 9, 0), datetime(2026, 12, 2, 9, 0)]
    )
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

    def crear(**variantes) -> PortalDeMentiras:
        p = PortalDeMentiras(_lotes_de_prueba(), **variantes)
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
    # La segunda vez solo se vuelve a filtrar el mes en curso.
    assert len(falso.filtrados) - meses_filtrados == 1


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


def test_si_la_sesion_se_cae_mientras_filtra_vuelve_a_filtrar_ese_mes(portal, correr):
    falso = portal(formulario=True, cerrar_sesion_al_filtrar=3)
    assert correr(falso, "--todos", "--sin-atajo") == 1
    assert len(set(falso.descargas)) == 11 and falso.entradas == 2
    # El tercer filtro se cayó y se repitió: ningún mes quedó sin revisar.
    assert "sesión cerrada" in falso.filtrados
    assert len(falso.filtrados) == len(bot.meses(date(2025, 9, 1), HOY)) + 1


def test_el_mes_con_un_aviso_raro_se_vuelve_a_revisar(portal, correr):
    falso = portal(formulario=True, aviso_raro_en="2025-10")
    assert correr(falso, "--todos", "--max-lotes", "1") == 0
    antes = len(falso.filtrados)
    assert correr(falso, "--todos", "--max-lotes", "1") == 0
    # La segunda vez: el mes en curso y octubre de 2025, que dejó la duda.
    segunda = falso.filtrados[antes:]
    assert len(segunda) == 2 and any(f.startswith("2025-10") for f in segunda)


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
    monkeypatch.setattr(
        bot,
        "filtrar",
        lambda page, a, b: bot.Filtrado(a, b, [fuera, dentro], {}, "", respondio=False),
    )
    dudas: list[str] = []
    filas = bot.listar_periodo(object(), ini, fin, dudas)
    assert filas == [fuera, dentro]  # se anotan igual: son lotes de la cuenta
    assert any("no respondió a «Filtrar»" in d for d in dudas)
    assert any("lotes de otras fechas (1)" in d for d in dudas)
