"""Pruebas del robot de radicación en el portal nuevo de COOSALUD.

`tools/radicar_coosalud_portal.py` (Yesid, 10-12-2026). Lo que se cuida:

- que arme el paquete de cada factura igual que la prueba manual de Yesid:
  XML, JSON de RIPS, CUV y los PDF tipificados. La copia con solo el número
  no se sube si la factura tiene FEV_, y lo que no sigue la norma de nombres
  deja la factura en REVISAR;
- que el acuse se baje a COOSALUD\\DESCARGAS DE ACUSE, y que ORGANIZAR lo pase
  a la carpeta de su ENV sin pisar nada (v8, 14-12-2026: en DESCARGAS solo
  quedan los que hay que revisar);
- que lo que el robot ya mandó una vez se busque en el portal antes de volver
  a mandarlo;
- y, con un navegador de verdad contra la réplica del portal, que el simulacro
  y después el piloto, con el mismo perfil del navegador, bajen el acuse. Ahí
  se cayó el robot el 10-12-2026: el navegador se cerraba solo en la primera
  descarga de la corrida si el perfil guardaba descargas de una corrida
  anterior;
- que el detalle de la factura se abra aunque el «Ver» no reciba el clic. En el
  portal real el número de la factura es un enlace estirado sobre toda la fila,
  y el simulacro de Yesid del 10-12-2026 se cayó esperando el clic del «Ver»;
- que el soporte con la extensión en mayúscula (CRC_900006037_HUS590704.PDF, de
  la primera corrida real) no deje la factura en REVISAR: se sube como .pdf y en
  la carpeta no se cambia nada;
- v7 (11-12-2026): que la factura que no se mandó (avisos del portal, un archivo de
  otra factura) no se vuelva a intentar mientras su carpeta siga igual, y que el
  modo TODO abra las otras ventanas de a una y vuelva a leer todo hasta que no
  quede nada.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import os
import sqlite3
import sys
import time
import zipfile
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import radicar_coosalud_portal as rc  # noqa: E402

NIT = rc.NIT


@pytest.fixture(autouse=True)
def _listados_frescos():
    """El robot guarda el listado de cada carpeta una vez por corrida."""
    rc.olvidar_listados()
    yield
    rc.olvidar_listados()


def _coosalud(base: Path) -> Path:
    c = (
        base
        / "prime"
        / "RADICACION_2026"
        / "12. DICIEMBRE  2026 - SOPORTES RADICACION"
        / "COOSALUD"
    )
    c.mkdir(parents=True, exist_ok=True)
    return c


def _factura(
    env: Path, fac: str, pdfs=("FEV",), rips_en: str | None = "RIPS", con_cuv=True, extra=()
) -> Path:
    """ENV/IMG/<fac> con sus PDF, y el XML, el RIPS y el CUV en ENV/RIPS (o en la carpeta de la factura)."""
    carpeta = env / "IMG" / fac
    carpeta.mkdir(parents=True, exist_ok=True)
    for pre in pdfs:
        (carpeta / f"{pre}_{NIT}_{fac}.pdf").write_bytes(b"%PDF-1.4 soporte")
    for nombre in extra:
        (carpeta / nombre).write_bytes(b"%PDF-1.4 otro")
    donde = env / rips_en if rips_en else carpeta
    donde.mkdir(parents=True, exist_ok=True)
    (donde / f"{fac}.xml").write_text("<xml/>")
    (donde / f"{fac}.json").write_text("{}")
    if con_cuv:
        (donde / f"CUV_{fac}.json").write_text("{}")
    return carpeta


def _nombres(f: rc.Factura) -> list[str]:
    return [p.name for p in f.subir]


# ---------------------------------------------------------------------------
# Los nombres de los soportes (guía del portal, paso 2)
# ---------------------------------------------------------------------------


class TestNombresDeLosSoportes:
    @pytest.mark.parametrize(
        "nombre, esperado",
        [
            (f"FEV_{NIT}_HUS1.pdf", "TIPIFICADO"),
            (f"CRC_{NIT}_HUS1.PDF", "TIPIFICADO"),  # extensión en mayúscula (corrida del 10-12)
            (f"EPI_{NIT}_HUS1_CC_1000000.pdf", "TIPIFICADO"),  # factura de varios usuarios
            ("HUS1.pdf", "COPIA"),
            ("HUS0001.pdf", "COPIA"),  # los ceros de adelante no hacen otra factura
            ("Acuse_HUS1.pdf", "ACUSE"),
            ("RESUMEN DE ATENCION.pdf", "SIN_TIPIFICAR"),
            (f"FEV_{NIT}_HUS2.pdf", "OTRA_FACTURA"),
            (f"FEV_{NIT}4_HUS1.pdf", "NIT_DISTINTO"),  # el NIT va sin dígito de verificación
            (f"XYZ_{NIT}_HUS1.pdf", "PREFIJO_DESCONOCIDO"),
        ],
    )
    def test_clasifica_como_dice_la_guia(self, nombre, esperado):
        assert rc.clasificar_pdf(nombre, "HUS1") == esperado

    def test_los_17_prefijos_de_la_guia(self):
        assert len(rc.PREFIJOS) == 17
        assert {"FEV", "CRC", "PDE", "PDX", "HEV", "EPI"} <= set(rc.PREFIJOS)


# ---------------------------------------------------------------------------
# El paquete de cada factura
# ---------------------------------------------------------------------------


class TestArmarElPaquete:
    def test_como_la_prueba_manual_de_yesid(self, tmp_path):
        env = _coosalud(tmp_path) / "KARIN" / "ENV-239689-"
        carpeta = _factura(env, "HUS588117", pdfs=("FEV", "CRC", "PDE", "PDX"))
        f = rc.armar_factura(carpeta)
        assert f.lista, f.revisar
        assert _nombres(f)[:3] == ["HUS588117.xml", "HUS588117.json", "CUV_HUS588117.json"]
        assert sorted(_nombres(f)[3:]) == sorted(
            f"{p}_{NIT}_HUS588117.pdf" for p in ("FEV", "CRC", "PDE", "PDX")
        )
        assert f.env == env
        assert f.gestor == "KARIN"

    def test_el_pdf_con_la_extension_en_mayuscula_se_sube_y_no_va_a_revisar(self, tmp_path):
        """El caso real del 10-12: CRC_900006037_HUS590704.PDF salía «PDF sin tipificar»."""
        env = _coosalud(tmp_path) / "KARIN" / "ENV-239872-"
        carpeta = _factura(
            env, "HUS590704", extra=(f"CRC_{NIT}_HUS590704.PDF", f"PDE_{NIT}_HUS590704.PDF")
        )
        f = rc.armar_factura(carpeta)
        assert f.lista, f.revisar
        assert f"CRC_{NIT}_HUS590704.PDF" in _nombres(f)
        assert any("minuscula" in n and "CRC_" in n for n in f.notas)
        assert rc.nombre_portal(f"CRC_{NIT}_HUS590704.PDF") == f"CRC_{NIT}_HUS590704.pdf"
        assert rc.nombre_portal("HUS1.XML") == "HUS1.xml"
        assert rc.nombre_portal(f"FEV_{NIT}_HUS1.pdf") == f"FEV_{NIT}_HUS1.pdf"

    def test_se_sube_una_copia_en_minuscula_y_el_original_no_se_toca(self, tmp_path):
        carpeta = tmp_path / "HUS1"
        carpeta.mkdir()
        mayus = carpeta / f"CRC_{NIT}_HUS1.PDF"
        mayus.write_bytes(b"%PDF-1.4 crc")
        normal = carpeta / f"FEV_{NIT}_HUS1.pdf"
        normal.write_bytes(b"%PDF-1.4 fev")
        portal = rc.Portal(None, "http://127.0.0.1:1", tmp_path / "salida")
        rutas = portal.rutas_para_subir([normal, mayus])
        assert rutas[0] == str(normal)  # el que ya está bien se sube desde su carpeta
        copia = Path(rutas[1])
        assert copia.name == f"CRC_{NIT}_HUS1.pdf"
        assert copia.parent == tmp_path / "salida" / "tmp" / "renombrados"
        assert copia.read_bytes() == b"%PDF-1.4 crc"
        assert mayus.exists() and sorted(p.name for p in carpeta.iterdir()) == [
            f"CRC_{NIT}_HUS1.PDF",
            f"FEV_{NIT}_HUS1.pdf",
        ]
        # Si el navegador no lee del servidor, todo va a tmp\subir con el nombre del portal.
        todo = [Path(r) for r in portal.rutas_para_subir([normal, mayus], todo_local=True)]
        assert [p.name for p in todo] == [f"FEV_{NIT}_HUS1.pdf", f"CRC_{NIT}_HUS1.pdf"]
        assert all(p.parent.name == "subir" for p in todo)

    def test_la_copia_con_solo_el_numero_no_se_sube_si_hay_fev(self, tmp_path):
        env = _coosalud(tmp_path) / "KARIN" / "ENV-239689-"
        f = rc.armar_factura(_factura(env, "HUS589221", extra=("HUS589221.pdf",)))
        assert f.lista
        assert "HUS589221.pdf" not in _nombres(f)
        assert any("copia sin tipificar" in n for n in f.notas)

    def test_la_copia_sin_fev_deja_la_factura_en_revisar(self, tmp_path):
        env = _coosalud(tmp_path) / "LILIANA" / "ENV-239606-"
        f = rc.armar_factura(_factura(env, "HUS588011", pdfs=("CRC",), extra=("HUS588011.pdf",)))
        assert not f.lista
        assert any("solo lleva el numero" in r for r in f.revisar)

    def test_un_pdf_sin_tipificar_deja_la_factura_en_revisar(self, tmp_path):
        env = _coosalud(tmp_path) / "LILIANA" / "ENV-239606-"
        f = rc.armar_factura(_factura(env, "HUS588009", extra=("RESUMEN DE ATENCION.pdf",)))
        assert not f.lista
        assert any("RESUMEN DE ATENCION.pdf" in r for r in f.revisar)

    def test_con_la_opcion_si_se_sube_el_pdf_sin_tipificar(self, tmp_path):
        env = _coosalud(tmp_path) / "LILIANA" / "ENV-239606-"
        f = rc.armar_factura(_factura(env, "HUS588009", extra=("RESUMEN DE ATENCION.pdf",)), True)
        assert f.lista
        assert "RESUMEN DE ATENCION.pdf" in _nombres(f)

    def test_sin_cuv_no_se_envia(self, tmp_path):
        env = _coosalud(tmp_path) / "LILIANA" / "ENV-239606-"
        f = rc.armar_factura(_factura(env, "HUS588010", con_cuv=False))
        assert not f.lista
        assert any("CUV" in r for r in f.revisar)

    def test_los_rips_pueden_estar_en_la_carpeta_de_la_factura(self, tmp_path):
        env = _coosalud(tmp_path) / "LILIANA" / "ENV-239606-"
        f = rc.armar_factura(_factura(env, "HUS588008", rips_en=None))
        assert f.lista, f.revisar
        assert _nombres(f)[:3] == ["HUS588008.xml", "HUS588008.json", "CUV_HUS588008.json"]

    def test_lo_que_no_es_pdf_xml_ni_json_va_a_revisar_y_thumbs_no(self, tmp_path):
        env = _coosalud(tmp_path) / "KARIN" / "ENV-239689-"
        carpeta = _factura(env, "HUS588180")
        (carpeta / "nota.docx").write_bytes(b"x")
        (carpeta / "Thumbs.db").write_bytes(b"x")
        f = rc.armar_factura(carpeta)
        assert not f.lista
        assert [r for r in f.revisar if "nota.docx" in r]
        assert not [r for r in f.revisar if "Thumbs" in r]

    def test_sin_ningun_pdf_tipificado_no_se_envia(self, tmp_path):
        env = _coosalud(tmp_path) / "KARIN" / "ENV-239689-"
        f = rc.armar_factura(_factura(env, "HUS588181", pdfs=()))
        assert not f.lista
        assert any("ningun PDF" in r for r in f.revisar)


# ---------------------------------------------------------------------------
# Las carpetas: ENV, gestor y DESCARGAS DE ACUSE
# ---------------------------------------------------------------------------


class TestCarpetas:
    def test_el_env_y_el_gestor_con_un_nombre_largo(self, tmp_path):
        env = _coosalud(tmp_path) / "KARIN" / "ENV-239690-VENCE 7-12-dev. la factu"
        carpeta = _factura(env, "HUS590001")
        assert rc.carpeta_env(carpeta) == env
        assert rc.gestor_de(carpeta) == "KARIN"

    def test_descargas_de_acuse_va_en_coosalud_aunque_se_corra_un_gestor_o_un_env(self, tmp_path):
        coo = _coosalud(tmp_path)
        env = coo / "KARIN" / "ENV-239689-"
        carpeta = _factura(env, "HUS588117")
        esperado = coo / "DESCARGAS DE ACUSE"
        for raiz in (coo, coo / "KARIN", env, carpeta):
            assert rc.carpeta_descargas(raiz) == esperado

    def test_sin_coosalud_en_la_ruta_queda_dentro_de_la_carpeta_que_se_corre(self, tmp_path):
        assert rc.carpeta_descargas(tmp_path / "OTRA") == tmp_path / "OTRA" / "DESCARGAS DE ACUSE"

    def test_buscar_no_entra_a_rips_ni_a_descargas_de_acuse(self, tmp_path):
        coo = _coosalud(tmp_path)
        env = coo / "KARIN" / "ENV-239689-"
        _factura(env, "HUS588117")
        (env / "RIPS" / "HUS999").mkdir(parents=True)
        (coo / "DESCARGAS DE ACUSE" / "HUS998").mkdir(parents=True)
        assert [p.name for p in rc.buscar_facturas(coo)] == ["HUS588117"]

    def test_el_acuse_puede_estar_en_descargas_o_en_el_env(self, tmp_path):
        coo = _coosalud(tmp_path)
        env = coo / "KARIN" / "ENV-239688"
        f = rc.armar_factura(_factura(env, "HUS587764"))
        f.descargas = coo / "DESCARGAS DE ACUSE"
        assert f.acuse == coo / "DESCARGAS DE ACUSE" / "Acuse_HUS587764.pdf"
        assert not f.tiene_acuse()
        (env / "Acuse_HUS587764.pdf").write_bytes(b"%PDF")
        rc.olvidar_listados()
        assert f.tiene_acuse()  # el que Yesid dejó a mano en el ENV
        (env / "Acuse_HUS587764.pdf").unlink()
        f.descargas.mkdir()
        (f.descargas / "acuse_hus587764.PDF").write_bytes(b"%PDF")
        rc.olvidar_listados()
        assert f.tiene_acuse()  # sin mirar mayúsculas


# ---------------------------------------------------------------------------
# Las huellas SHA-256 del acuse
# ---------------------------------------------------------------------------

# La tabla ARCHIVOS RECIBIDOS del acuse real de HUS587764 (10-12-2026), como la lee
# pypdf: la huella sale partida en 50 + 14 letras. Las huellas son las de verdad; el
# CUV y el CUFE de arriba se cambiaron por otros de la misma forma.
TABLA_ACUSE_REAL = """ARCHIVOS RECIBIDOS
Nombre Tipo SHA-256
CRC_900006037_HUS587764.pdf Soporte 47e504055f57f6f121116d8c83ecd7be8ba9055eff558d3351
fd22ee85519c12
CUV_HUS587764.json CUV 55d7a9b4aede5d8364986e6bf4cb9b23b9bcff080bbe6fe3af
01a6db94e535c7
FEV_900006037_HUS587764.pdf Soporte d8f95f0b9ba09f3c502851e2a65f43c15e0b0eecfd0945f96d
0f14ab602b73d9
HUS587764.json RIPS af453846890861efb27c9daf75eba5ce93b48479187c55c204
6090829488aa3d
HUS587764.xml Factura electrónica
(XML)
2683972e1fd319a9f02abbd355deff3d7d6c5715ed44b3db50
503a17e5139cf1
PDE_900006037_HUS587764.pdf Soporte ccd0f43cd563471ac9475ffc77993aaf264c1470791c3f4abb
47afb608b48300
PDX_900006037_HUS587764.pdf Soporte a2c646d315a13f9fcf7b2f05617553bd05a9cde041d55e82a5
a6f82d0a24abde
Documento generado automáticamente por Radicación Coosalud Código de verificación: 9619FEDBDA Página 1 de 1"""
CABEZA_ACUSE = """Acuse de radicación
Generado el 10/12/2026 11:24 (hora de Bogotá)
Radicada
Número único de radicación
RAD-33917_20261210_112403
NIT 900006037 Llave 900006037|HUS587764
Cód. habilitación 6800100792 CUV 0123456789abcdef0123456789abcdef0
123456789abcdef0123456789abcdef01
23456789abcdef0123456789abcdef
Factura HUS587764 CUFE fedcba9876543210fedcba9876543210fe
"""


class TestHuellasDelAcuse:
    def test_lee_la_tabla_del_acuse_real(self):
        info = rc.leer_texto_acuse(CABEZA_ACUSE + TABLA_ACUSE_REAL)
        assert info["error"] == ""
        assert info["rad"] == "RAD-33917_20261210_112403"
        assert info["codigo"] == "9619FEDBDA"
        assert len(info["archivos"]) == 7
        assert all(len(h) == 64 for h in info["archivos"].values())
        assert info["archivos"]["CRC_900006037_HUS587764.pdf"] == (
            "47e504055f57f6f121116d8c83ecd7be8ba9055eff558d3351fd22ee85519c12"
        )
        assert info["archivos"]["HUS587764.xml"] == (
            "2683972e1fd319a9f02abbd355deff3d7d6c5715ed44b3db50503a17e5139cf1"
        )

    def test_lee_el_pdf_con_pypdf(self, tmp_path):
        pytest.importorskip("pypdf")
        from .replica_portal_coosalud import pdf_simple

        sin_tildes = (CABEZA_ACUSE + TABLA_ACUSE_REAL).encode("ascii", "ignore").decode()
        ruta = tmp_path / "Acuse_HUS587764.pdf"
        ruta.write_bytes(pdf_simple(sin_tildes.splitlines()))
        info = rc.leer_acuse(ruta)
        assert info["error"] == ""
        assert info["archivos"] == rc.leer_texto_acuse(CABEZA_ACUSE + TABLA_ACUSE_REAL)["archivos"]

    def test_un_pie_de_pagina_en_medio_de_una_huella_no_la_dana(self):
        h = "ab" * 32
        texto = (
            "ARCHIVOS RECIBIDOS\nNombre Tipo SHA-256\n"
            f"FEV_900006037_HUS1.pdf Soporte {h[:50]}\n"
            "Documento generado automaticamente por Radicacion Coosalud "
            "Codigo de verificacion: 9619FEDBDA Pagina 1 de 2\n"
            f"Nombre Tipo SHA-256\n{h[50:]}\n"
        )
        assert rc.leer_texto_acuse(texto)["archivos"]["FEV_900006037_HUS1.pdf"] == h

    def test_compara_por_la_huella_y_dice_que_cambio(self, tmp_path):
        fev = tmp_path / f"FEV_{NIT}_HUS1.pdf"
        fev.write_bytes(b"fev")
        xml = tmp_path / "HUS1.xml"
        xml.write_bytes(b"<xml/>")
        crc = tmp_path / f"CRC_{NIT}_HUS1.PDF"  # en la carpeta en mayúscula; en el acuse, .pdf
        crc.write_bytes(b"crc")
        info = {
            "error": "",
            "archivos": {
                f"FEV_{NIT}_HUS1.pdf": rc.huella(fev),
                "HUS1.xml": rc.huella(xml),
                f"CRC_{NIT}_HUS1.pdf": rc.huella(crc),
            },
        }
        assert rc.comparar_huellas(info, [xml, fev, crc]) == (
            rc.HUELLAS_IGUALES,
            "3 de 3 archivos con la misma huella SHA-256",
        )
        fev.write_bytes(b"otra fev")
        ver, det = rc.comparar_huellas(info, [xml, fev, crc])
        assert ver == rc.HUELLAS_DISTINTAS and f"fev_{NIT}_hus1.pdf: CAMBIO" in det
        fev.write_bytes(b"fev")
        pde = tmp_path / f"PDE_{NIT}_HUS1.pdf"
        pde.write_bytes(b"pde")
        ver, det = rc.comparar_huellas(info, [xml, fev, crc, pde])
        assert ver == rc.HUELLAS_DISTINTAS and f"pde_{NIT}_hus1.pdf: NO LLEGO" in det
        ver, det = rc.comparar_huellas(info, [xml, fev])
        assert f"crc_{NIT}_hus1.pdf: NO ESTA EN LA CARPETA" in det
        # Subido a mano con otro nombre: la huella lo encuentra entre los demás de la carpeta.
        otro = tmp_path / "RESUMEN DE ATENCION.pdf"
        otro.write_bytes(b"crc")
        assert rc.comparar_huellas(info, [xml, fev], [otro])[0] == rc.HUELLAS_IGUALES

    def test_si_no_se_puede_leer_no_se_inventa(self, tmp_path):
        malo = tmp_path / "Acuse_HUS1.pdf"
        malo.write_bytes(b"no es un pdf")
        ver, det = rc.comparar_huellas(rc.leer_acuse(malo), [malo])
        assert ver == rc.HUELLAS_SIN and det
        sin_tabla = rc.leer_texto_acuse("Acuse de radicacion RAD-1_20261210_000000")
        assert rc.comparar_huellas(sin_tabla, [malo])[0] == rc.HUELLAS_SIN


# ---------------------------------------------------------------------------
# La revisión previa con el Excel de «Mis facturas»
# ---------------------------------------------------------------------------


class _PortalConExcel:
    """Hace de portal: el Excel que «baja» es el archivo que se le da."""

    def __init__(self, ruta: Path | None):
        self.ruta = ruta

    def bajar_excel_facturas(self, destino: Path) -> Path:
        if self.ruta is None:
            raise rc.CambioPortal("no encontre el boton Descargar Excel en Mis facturas")
        return self.ruta

    def cerrado(self) -> bool:
        return False


class TestExcelDeMisFacturas:
    def test_lee_las_facturas_aunque_el_encabezado_no_este_arriba(self, tmp_path):
        openpyxl = pytest.importorskip("openpyxl")
        libro = openpyxl.Workbook()
        hoja = libro.active
        for fila in (
            ["Mis facturas · Radicación Coosalud"],
            [],
            ["Factura", "Intento", "Estado", "Número único"],
            ["HUS587764", "Intento 1 de 1", "Radicada · pendiente de auditoría", "RAD-33917_x"],
            ["HUS0588535", "Intento 2 de 2", "Radicada · pendiente de auditoría", "RAD-31232_x"],
            ["HUS588535", "Intento 1 de 2", "Rechazada · no radicada", None],
        ):
            hoja.append(fila)
        ruta = tmp_path / "Mis_facturas.xlsx"
        libro.save(ruta)
        assert rc.leer_excel_facturas(ruta) == ({"HUS587764", "HUS588535"}, 3)

    def test_un_csv_tambien_sirve_y_el_xls_viejo_se_avisa(self, tmp_path):
        csv_ = tmp_path / "mis.csv"
        csv_.write_text("Factura;Estado\nHUS1;Radicada\nHUS2;En validación\n", encoding="utf-8")
        assert rc.leer_excel_facturas(csv_) == ({"HUS1", "HUS2"}, 2)
        viejo = tmp_path / "mis.xls"
        viejo.write_bytes(b"\xd0\xcf\x11\xe0" + b"\0" * 64)
        with pytest.raises(ValueError, match="xls"):
            rc.leer_excel_facturas(viejo)

    def test_solo_se_usa_si_trae_lo_que_ya_esta_en_el_portal(self, tmp_path, monkeypatch):
        reg = rc.Registro(tmp_path, "1/1", "piloto")
        f = rc.Factura(numero="HUS9", carpeta=tmp_path, env=tmp_path, gestor="KARIN")
        monkeypatch.setattr(rc, "ahora", lambda: "10-12-2026 06:00:00")  # radicada hace rato
        reg.anotar(f, rc.R_RADICADA, rad="RAD-1_20261210_000000")
        monkeypatch.undo()
        args = type("A", (), {"factura_prueba": "HUS587764"})()
        xl = tmp_path / "mis.csv"
        xl.write_text("Factura;Estado\nHUS587764;Radicada\nHUS1;Radicada\n", encoding="utf-8")
        mis = rc.actualizar_mis_facturas(_PortalConExcel(xl), reg, args, tmp_path)
        assert not mis.confiable and "HUS9" in mis.motivo
        assert not mis.no_esta("HUS5")  # sin Excel confiable se busca todo
        xl.write_text("Factura;Estado\nHUS587764;Radicada\nHUS9;Radicada\n", encoding="utf-8")
        mis = rc.actualizar_mis_facturas(_PortalConExcel(xl), reg, args, tmp_path)
        assert mis.confiable
        assert mis.no_esta("HUS5") and not mis.no_esta("HUS0009")

    def test_lo_que_otra_ventana_acaba_de_radicar_no_lo_tumba(self, tmp_path):
        """10-12-2026: con 4 ventanas, lo radicado mientras se bajaba el Excel no venia en
        el, el Excel quedaba "no sirve" y la ventana buscaba todo una por una."""
        otra = rc.Registro(tmp_path, "2/4", "masivo")
        f = rc.Factura(numero="HUS9", carpeta=tmp_path, env=tmp_path, gestor="KARIN")
        otra.anotar(f, rc.R_RADICADA, rad="RAD-1_20261210_000000")  # hace un instante
        reg = rc.Registro(tmp_path, "1/4", "masivo")
        args = type("A", (), {"factura_prueba": "HUS587764"})()
        xl = tmp_path / "mis.csv"
        xl.write_text("Factura;Estado\nHUS587764;Radicada\nHUS1;Radicada\n", encoding="utf-8")
        mis = rc.actualizar_mis_facturas(_PortalConExcel(xl), reg, args, tmp_path)
        assert mis.confiable and mis.no_esta("HUS5")

    def test_una_sola_pagina_o_sin_boton_no_sirve(self, tmp_path):
        mis = rc.MisFacturas(presentes={f"HUS{i}" for i in range(99)} | {"HUS587764"}, filas=100)
        assert not rc.evaluar_excel(mis, {"HUS587764"}).confiable
        reg = rc.Registro(tmp_path, "1/1", "piloto")
        args = type("A", (), {"factura_prueba": "HUS587764"})()
        mis = rc.actualizar_mis_facturas(_PortalConExcel(None), reg, args, tmp_path)
        assert not mis.confiable and "Descargar Excel" in mis.motivo


class TestRepartirYPaquetes:
    def _facturas(self, tmp_path) -> list[rc.Factura]:
        coo = _coosalud(tmp_path)
        salida = []
        for e in range(3):
            env = coo / "KARIN" / f"ENV-{e}"
            for n in range(2):
                salida.append(rc.armar_factura(_factura(env, f"HUS{e}{n}")))
        return salida

    def test_cada_env_queda_entero_en_una_sola_ventana(self, tmp_path):
        todas = self._facturas(tmp_path)
        partes = [rc.repartir(todas, k, 2) for k in (1, 2)]
        assert sorted(f.numero for p in partes for f in p) == sorted(f.numero for f in todas)
        envs = [{str(f.env) for f in p} for p in partes]
        assert not (envs[0] & envs[1])

    def test_una_carpeta_env_nueva_no_cambia_de_ventana_a_las_demas(self, tmp_path):
        """Con el puesto en la lista, una ENV nueva corria el reparto (10-12-2026).

        Dos ventanas abiertas con minutos de diferencia podian tomar la misma ENV
        y radicar dos veces la misma factura. Ahora la ventana sale del nombre.
        """
        coo = _coosalud(tmp_path)
        nombres = [f"ENV-2397{n:02d}-V" for n in range(40)]
        antes = {n: rc.ventana_de(coo / "KARIN" / n, 4) for n in nombres}
        assert set(antes.values()) == {1, 2, 3, 4}  # las 4 ventanas tienen trabajo
        facturas = []
        for n in ["ENV-000000-NUEVA", *nombres]:
            facturas.append(
                rc.Factura(
                    numero=f"HUS{len(facturas)}", carpeta=coo, env=coo / "KARIN" / n, gestor="KARIN"
                )
            )
        for k in (1, 2, 3, 4):
            for f in rc.repartir(facturas, k, 4):
                if f.env.name in antes:
                    assert antes[f.env.name] == k
        # Da igual como se escribio la ruta (\\prime o una letra de unidad, mayusculas).
        assert rc.ventana_de(r"\\prime\X\KARIN\ENV-239701-V", 4) == rc.ventana_de(
            r"Y:\x\karin\env-239701-v\\", 4
        )

    def test_un_envio_por_env_con_tope(self, tmp_path):
        todas = self._facturas(tmp_path)
        assert [len(x) for x in rc.paquetes(todas, False)] == [1] * 6
        assert [len(x) for x in rc.paquetes(todas, True)] == [2, 2, 2]
        assert [len(x) for x in rc.paquetes(todas, True, tope=1)] == [1] * 6


# ---------------------------------------------------------------------------
# El registro: no mandar dos veces
# ---------------------------------------------------------------------------


class TestRegistro:
    def test_manda_el_ultimo_renglon_y_lo_enviado_no_se_olvida(self, tmp_path):
        f = rc.Factura(numero="HUS1", carpeta=tmp_path, env=tmp_path, gestor="KARIN")
        reg = rc.Registro(tmp_path, "1/1", "piloto")
        reg.anotar(f, rc.R_ENVIANDO)
        reg.anotar(f, rc.R_ERROR, detalle="el navegador se cerro")
        otra = rc.Registro(tmp_path, "1/1", "piloto")
        assert otra.ultimos["HUS1"]["Resultado"] == rc.R_ERROR
        assert "HUS1" in otra.enviadas

    def test_antes_de_cada_envio_ve_lo_que_mando_otra_ventana(self, tmp_path):
        """Lo que otra ventana mando despues de que esta arranco se busca antes de mandarlo."""
        f = rc.Factura(numero="HUS7", carpeta=tmp_path, env=tmp_path, gestor="KARIN")
        esta = rc.Registro(tmp_path, "2/4", "masivo")
        otra = rc.Registro(tmp_path, "1/4", "masivo")
        assert esta.refrescar() == 0  # todavia no hay registros
        otra.anotar(f, rc.R_ENVIANDO)
        assert "HUS7" not in esta.enviadas
        assert esta.refrescar() == 1
        assert "HUS7" in esta.enviadas
        assert esta.refrescar() == 0  # sin cambios no vuelve a leer
        otra.anotar(f, rc.R_RADICADA, rad="RAD-7_20261210_131313")
        esta.refrescar()
        assert esta.ultimos["HUS7"]["Resultado"] == rc.R_RADICADA
        # Un renglon a medio escribir (otra ventana escribiendo) se salta.
        with open(otra.ruta, "a", encoding="utf-8", newline="") as fh:
            fh.write("10-12-2026 13:14:00;1/4;masivo;KARIN;X;HUS8;ENVIA")
        esta.refrescar()
        assert "HUS8" not in esta.enviadas

    def test_lee_los_registros_de_todas_las_ventanas(self, tmp_path):
        f1 = rc.Factura(numero="HUS1", carpeta=tmp_path, env=tmp_path, gestor="KARIN")
        f2 = rc.Factura(numero="HUS2", carpeta=tmp_path, env=tmp_path, gestor="SOFIA")
        rc.Registro(tmp_path, "1/2", "masivo").anotar(
            f1, rc.R_RADICADA, rad="RAD-1_20261210_101010"
        )
        rc.Registro(tmp_path, "2/2", "masivo").anotar(f2, rc.R_RECHAZADA)
        assert (tmp_path / "REGISTRO_RADICACION_ventana2de2.csv").exists()
        ultimos = rc.leer_registros(tmp_path)
        assert ultimos["HUS1"]["Numero_radicacion"] == "RAD-1_20261210_101010"
        assert ultimos["HUS2"]["Resultado"] == rc.R_RECHAZADA

    def test_el_candado_no_deja_dos_ventanas_con_el_mismo_numero(self, tmp_path):
        try:
            assert rc.tomar_ventana(tmp_path, 1, 4) == ""
            assert rc.tomar_ventana(tmp_path, 2, 4) == ""
            assert "ya hay otra ventana 2 de 4" in rc.tomar_ventana(tmp_path, 2, 4)
            # Una "1 de 1" (que hace todo) no corre junto a las "de 4", ni al reves.
            assert "repartida de otra manera" in rc.tomar_ventana(tmp_path, 1, 1)
            assert "repartida de otra manera" in rc.tomar_ventana(tmp_path, 3, 2)
        finally:
            rc.soltar_ventanas()
        # Cuando las ventanas terminan (o se caen), se puede volver a arrancar.
        try:
            assert rc.tomar_ventana(tmp_path, 1, 1) == ""
        finally:
            rc.soltar_ventanas()

    def test_el_piloto_de_hoy(self, tmp_path):
        f = rc.Factura(numero="HUS1", carpeta=tmp_path, env=tmp_path, gestor="KARIN")
        reg = rc.Registro(tmp_path, "1/1", "piloto")
        assert not rc.hubo_piloto_hoy(reg)
        reg.anotar(f, rc.R_RADICADA)
        assert rc.hubo_piloto_hoy(reg)

    def test_el_csv_abre_en_columnas_en_excel(self, tmp_path):
        f = rc.Factura(numero="HUS1", carpeta=tmp_path, env=tmp_path, gestor="KARIN")
        rc.Registro(tmp_path, "1/1", "piloto").anotar(
            f, rc.R_REVISAR, detalle="falta el CUV; y algo mas"
        )
        crudo = (tmp_path / "REGISTRO_RADICACION.csv").read_bytes()
        assert crudo.startswith(b"\xef\xbb\xbf")  # utf-8 con BOM: Excel respeta las tildes
        with open(tmp_path / "REGISTRO_RADICACION.csv", encoding="utf-8-sig", newline="") as fh:
            filas = list(csv.DictReader(fh, delimiter=";"))
        assert filas[0]["Detalle"] == "falta el CUV; y algo mas"


# ---------------------------------------------------------------------------
# Las notas en el nombre de las carpetas (v4, 10-12-2026)
# ---------------------------------------------------------------------------

SACAR = "ENV-239690-VENCE 7-12-dev. la factura-sacar del envio"


def _args_notas(si: bool = False):
    return type("A", (), {"si": si, "parte": 1, "partes": 4})()


class TestNotasEnLasCarpetas:
    """El 10-12-2026 el robot radicó 9 facturas de KARIN\\ENV-239690-VENCE 7-12-dev. la
    factura-sacar del envio y otras 9 de dos carpetas terminadas en «-V»: no leía las
    notas que el equipo escribe en el nombre de las carpetas."""

    @pytest.mark.parametrize(
        "nombre,nota,no_va",
        [
            (SACAR, "VENCE 7-12-dev. la factura-sacar del envio", True),
            ("ENV-239689-", "", False),
            ("ENV-239688", "", False),
            ("ENV-239778-V", "V", False),
            ("ENV-239789-V-REFACTURACION", "V-REFACTURACION", False),
            ("ENV-237885-OK-C", "OK-C", False),
        ],
    )
    def test_los_nombres_reales_del_servidor(self, tmp_path, nombre, nota, no_va):
        f = rc.armar_factura(_factura(_coosalud(tmp_path) / "KARIN" / nombre, "HUS1"))
        assert f.nota == nota
        assert rc.nota_no_va(nota) is no_va
        if nota:
            assert rc.retencion(nota) in f.revisar and not f.lista
            assert ("no se manda" in rc.retencion(nota)) is no_va
        else:
            assert f.lista, f.revisar

    def test_una_carpeta_entre_la_env_y_la_factura_tambien_es_nota(self, tmp_path):
        env = _coosalud(tmp_path) / "KARIN" / "ENV-1-"
        assert rc.nota_de_carpeta(env / "NO ENVIAR" / "HUS1", env) == "NO ENVIAR"
        assert rc.nota_de_carpeta(env / "IMG" / "HUS1", env) == ""  # IMG no es nota
        v = _coosalud(tmp_path) / "KARIN" / "ENV-2-V"
        assert rc.nota_de_carpeta(v / "PENDIENTE" / "IMG" / "HUS2", v) == "V / PENDIENTE"
        suelta = tmp_path / "otra" / "ENV-3-OK-C"  # fuera de COOSALUD
        assert rc.nota_de_carpeta(suelta / "IMG" / "HUS3", suelta) == "OK-C"

    @pytest.mark.parametrize(
        "nota,no_va",
        [
            ("Sacar del envío", True),
            ("no se envía", True),
            ("NO-RADICAR", True),
            ("ANULADA", True),
            ("retirar", True),
            ("NO VA", True),
            ("V", False),
            ("REFACTURACION", False),
            ("NOVEDAD", False),
            ("OK-C", False),
        ],
    )
    def test_que_nota_dice_que_no_va(self, nota, no_va):
        assert rc.nota_no_va(nota) is no_va

    def test_un_si_escrito_a_mano_no_suelta_una_nota_que_dice_que_no_va(self, tmp_path):
        coo = _coosalud(tmp_path)
        sacar = rc.armar_factura(_factura(coo / "KARIN" / SACAR, "HUS1"))
        v = rc.armar_factura(_factura(coo / "KARIN" / "ENV-2-V", "HUS2"))
        salida = tmp_path / "salida"
        salida.mkdir()
        (salida / rc.ARCHIVO_NOTAS).write_text(
            f"# a mano\nSI\t{sacar.nota}\nsi\tv\nNO\tOK-C\nSI\tOK-C\n", encoding="utf-8"
        )
        decididas = rc.leer_notas(salida)
        assert decididas == {rc.clave_nota(sacar.nota): True, "V": True, "OK-C": True}
        assert rc.soltar_notas([sacar, v], decididas) == 1
        assert not sacar.lista and v.lista
        # Vale el último renglón de cada nota.
        with open(salida / rc.ARCHIVO_NOTAS, "a", encoding="utf-8") as fh:
            fh.write("NO\tV\n")
        assert rc.leer_notas(salida)["V"] is False

    def _tres_carpetas(self, tmp_path):
        coo = _coosalud(tmp_path)
        fs = [
            rc.armar_factura(_factura(coo / "KARIN" / "ENV-239778-V", "HUS1")),
            rc.armar_factura(_factura(coo / "SOFIA" / "ENV-237885-OK-C", "HUS2")),
            rc.armar_factura(_factura(coo / "KARIN" / SACAR, "HUS3")),
        ]
        salida = tmp_path / "salida"
        salida.mkdir()
        return fs, salida

    def test_pregunta_una_vez_y_las_otras_ventanas_no_vuelven_a_preguntar(
        self, tmp_path, monkeypatch
    ):
        fs, salida = self._tres_carpetas(tmp_path)
        respuestas = iter(["9", "x", "1"])  # dos que no entiende y después la 1 (OK-C)
        preguntas = []

        def teclado(texto=""):
            preguntas.append(texto)
            return next(respuestas)

        monkeypatch.setattr("builtins.input", teclado)
        decididas = rc.preguntar_notas(fs, {}, None, salida, _args_notas())
        assert len(preguntas) == 3
        assert decididas == {"OK-C": True, "V": False}
        assert rc.leer_notas(salida) == decididas
        renglones = [
            x
            for x in (salida / rc.ARCHIVO_NOTAS).read_text(encoding="utf-8-sig").splitlines()
            if not x.startswith("#")
        ]
        assert [x.split("\t")[:2] for x in renglones] == [["SI", "OK-C"], ["NO", "V"]]
        assert all(x.endswith("ventana 1/4") for x in renglones)
        assert rc.soltar_notas(fs, decididas) == 1
        assert [f.lista for f in fs] == [False, True, False]  # la de SACAR nunca se pregunta
        # Otra ventana: ya está todo contestado y no pregunta.
        monkeypatch.setattr("builtins.input", lambda *_: pytest.fail("no debía preguntar"))
        assert rc.preguntar_notas(fs, rc.leer_notas(salida), None, salida, _args_notas()) == {
            "OK-C": True,
            "V": False,
        }

    def test_sin_teclado_o_con_si_no_va_ninguna_y_no_se_anota(self, tmp_path, monkeypatch):
        fs, salida = self._tres_carpetas(tmp_path)
        assert rc.preguntar_notas(fs, {}, None, salida, _args_notas(si=True)) == {}

        def sin_teclado(*_):
            raise EOFError

        monkeypatch.setattr("builtins.input", sin_teclado)
        assert rc.preguntar_notas(fs, {}, None, salida, _args_notas()) == {}
        assert not (salida / rc.ARCHIVO_NOTAS).exists()
        assert rc.soltar_notas(fs, {}) == 0
        assert not any(f.lista for f in fs)
        # Solo Enter: no va ninguna, y queda anotado para no volver a preguntar.
        monkeypatch.setattr("builtins.input", lambda *_: "")
        assert rc.preguntar_notas(fs, {}, None, salida, _args_notas()) == {
            "OK-C": False,
            "V": False,
        }
        assert rc.leer_notas(salida) == {"OK-C": False, "V": False}


# ---------------------------------------------------------------------------
# Justo antes de mandar (v4, 10-12-2026)
# ---------------------------------------------------------------------------


def _args_paquete():
    return type("A", (), {"sin_revisar_portal": True, "modo": "masivo", "espera": 1})()


def _historia(reg: rc.Registro, fac: str) -> list[str]:
    with open(reg.ruta, encoding="utf-8-sig", newline="") as fh:
        return [x["Resultado"] for x in csv.DictReader(fh, delimiter=";") if x["Factura"] == fac]


class _PortalQueNoLee:
    """Contesta «No se pudo preparar el paquete» las primeras `fallas` veces."""

    def __init__(self, fallas: int):
        self.fallas = fallas
        self.enviar_veces = 0
        self.cargar_veces = 0
        self.buscadas: list[str] = []

    def captura(self, nombre):
        return ""

    def en_envio(self):
        return False

    def _pausa(self, segundos):
        self.pausas = getattr(self, "pausas", 0) + 1

    def buscar(self, fac):
        self.buscadas.append(fac)
        return []

    def cargar(self, facturas):
        self.cargar_veces += 1
        return [], []

    def enviar(self):
        self.enviar_veces += 1
        if self.enviar_veces <= self.fallas:
            raise rc.PaqueteNoSalio(
                "el portal dijo: No se pudo preparar el paquete: un archivo elegido ya no se"
                " puede leer."
            )
        return "http://x/facturas/envios/1"

    def resultado(self, url, facturas, espera):
        return "ENV-1", {f.numero: ("RADICADA", "RAD-1_20261210_140000", "") for f in facturas}

    def abrir_desde_envio(self, url, fac):
        return False

    def abrir_ver(self, fac):
        return False


class TestAntesDeMandar:
    def test_la_carpeta_renombrada_o_sin_un_archivo_no_se_manda(self, tmp_path):
        env = _coosalud(tmp_path) / "KARIN" / "ENV-1-"
        f = rc.armar_factura(_factura(env, "HUS1", pdfs=("FEV", "CRC")))
        assert rc.carpeta_cambio(f) == ""
        (f.carpeta / f"CRC_{NIT}_HUS1.pdf").unlink()
        assert f"CRC_{NIT}_HUS1.pdf" in rc.carpeta_cambio(f)
        env.rename(env.with_name("ENV-1-sacar del envio"))
        assert "ya no esta" in rc.carpeta_cambio(f)

    def test_no_manda_una_carpeta_que_renombraron_mientras_corria(self, tmp_path):
        env = _coosalud(tmp_path) / "KARIN" / "ENV-1-"
        f = rc.armar_factura(_factura(env, "HUS1"))
        env.rename(env.with_name("ENV-1-SACAR"))
        salida = tmp_path / "salida"
        salida.mkdir()
        reg = rc.Registro(salida, "1/1", "masivo")
        # Sin portal (None): si intentara buscarla o mandarla, fallaría.
        assert rc.procesar_paquete(None, reg, [f], _args_paquete()) == {"HUS1": rc.R_REVISAR}
        assert "ya no esta" in reg.ultimos["HUS1"]["Detalle"]
        assert "HUS1" not in reg.enviadas

    def test_el_aviso_del_portal_real(self):
        aviso = (
            "No se pudo preparar el paquete: un archivo elegido ya no se puede leer."
            " Quítalo, vuelve a cargarlo y envía de nuevo."
        )
        pagina = "Envío\nFacturas completas 1\n" + aviso + "\nEl plazo de 22 días hábiles"
        assert rc.RE_NO_SALIO.search(pagina).group(0) == aviso
        assert not rc.RE_NO_SALIO.search("Se habilita cuando eliges la sede")

    def test_si_el_portal_no_pudo_preparar_el_paquete_lo_repite_una_vez(self, tmp_path):
        """Pantallazo de Yesid del 10-12-2026 (HUS587651): el robot se quedaba 20
        minutos en «Enviar paquete» con el aviso rojo en pantalla."""
        f = rc.armar_factura(_factura(_coosalud(tmp_path) / "KARIN" / "ENV-1-", "HUS1"))
        salida = tmp_path / "salida"
        salida.mkdir()
        reg = rc.Registro(salida, "1/1", "masivo")
        portal = _PortalQueNoLee(fallas=1)
        res = rc.procesar_paquete(portal, reg, [f], _args_paquete())
        assert res == {"HUS1": rc.R_RADICADA_SIN_ACUSE}
        assert portal.enviar_veces == 2 and portal.cargar_veces == 2
        # Antes de repetir la buscó en el portal (y otra vez para abrir el detalle).
        assert portal.buscadas == ["HUS1", "HUS1"]
        assert _historia(reg, "HUS1") == [
            rc.R_ENVIANDO,
            rc.R_ERROR,
            rc.R_ENVIANDO,
            rc.R_RADICADA_SIN_ACUSE,
        ]

    def test_si_falla_dos_veces_queda_en_error_sin_enviar(self, tmp_path):
        f = rc.armar_factura(_factura(_coosalud(tmp_path) / "KARIN" / "ENV-1-", "HUS1"))
        salida = tmp_path / "salida"
        salida.mkdir()
        reg = rc.Registro(salida, "1/1", "masivo")
        portal = _PortalQueNoLee(fallas=99)
        assert rc.procesar_paquete(portal, reg, [f], _args_paquete()) == {"HUS1": rc.R_ERROR}
        assert portal.enviar_veces == 2  # una vez mas, no para siempre
        assert reg.ultimos["HUS1"]["Detalle"].startswith("NO se envio")

    def test_cada_ventana_tiene_su_carpeta_tmp(self, tmp_path):
        """La causa del atasco del 10-12-2026: con una sola salida\\tmp, cada ventana
        borraba tmp\\renombrados antes de su paquete, y con eso la copia .pdf que otra
        ventana ya había escogido. El portal ya no la pudo leer."""
        carpeta = tmp_path / "HUS1"
        carpeta.mkdir()
        uno_pdf = carpeta / f"CRC_{NIT}_HUS1.PDF"
        uno_pdf.write_bytes(b"%PDF-1.4 uno")
        dos_pdf = carpeta / f"CRC_{NIT}_HUS2.PDF"
        dos_pdf.write_bytes(b"%PDF-1.4 dos")
        salida = tmp_path / "salida"
        uno = rc.Portal(None, "http://127.0.0.1:1", salida, "ventana_1de2")
        dos = rc.Portal(None, "http://127.0.0.1:1", salida, "ventana_2de2")
        copia = Path(uno.rutas_para_subir([uno_pdf])[0])
        dos.rutas_para_subir([dos_pdf])  # la otra ventana arma su paquete
        assert copia.read_bytes() == b"%PDF-1.4 uno"  # y la copia de la ventana 1 sigue
        assert copia.parent == salida / "tmp" / "ventana_1de2" / "renombrados"


# ---------------------------------------------------------------------------
# El perfil del navegador (la falla del 10-12-2026)
# ---------------------------------------------------------------------------


class TestPerfilDelNavegador:
    def _historia(self, perfil: Path) -> Path:
        h = perfil / "Default" / "History"
        h.parent.mkdir(parents=True)
        con = sqlite3.connect(h)
        con.execute("CREATE TABLE downloads (id INTEGER PRIMARY KEY, target_path TEXT)")
        con.execute("CREATE TABLE downloads_url_chains (id INTEGER, chain_index INTEGER, url TEXT)")
        con.execute("CREATE TABLE urls (id INTEGER PRIMARY KEY, url TEXT)")
        con.execute("INSERT INTO downloads VALUES (1, '/tmp/playwright-artifacts-x/viejo')")
        con.execute("INSERT INTO downloads_url_chains VALUES (1, 0, 'blob:x')")
        con.execute("INSERT INTO urls VALUES (1, 'https://ctamedicas.coosalud.com/tablero')")
        con.commit()
        con.close()
        return h

    def test_borra_las_descargas_viejas_y_deja_lo_demas(self, tmp_path):
        h = self._historia(tmp_path / "perfil")
        rc.limpiar_descargas_del_perfil(tmp_path / "perfil")
        con = sqlite3.connect(h)
        assert con.execute("SELECT COUNT(*) FROM downloads").fetchone()[0] == 0
        assert con.execute("SELECT COUNT(*) FROM downloads_url_chains").fetchone()[0] == 0
        assert con.execute("SELECT COUNT(*) FROM urls").fetchone()[0] == 1
        con.close()

    def test_un_perfil_nuevo_no_estorba(self, tmp_path):
        rc.limpiar_descargas_del_perfil(tmp_path / "no-existe")


# ---------------------------------------------------------------------------
# Guardar y organizar los acuses
# ---------------------------------------------------------------------------


class TestGuardarSinPisar:
    def test_nunca_pisa_un_acuse(self, tmp_path):
        origen = tmp_path / "nuevo.pdf"
        origen.write_bytes(b"%PDF nuevo")
        destino = tmp_path / "ENV" / "Acuse_HUS1.pdf"
        destino.parent.mkdir()
        destino.write_bytes(b"%PDF viejo")
        ruta, aviso = rc.guardar_sin_pisar(origen, destino, tmp_path / "respaldo")
        assert "no se piso" in aviso
        assert destino.read_bytes() == b"%PDF viejo"

    def test_crea_la_carpeta_y_no_deja_parciales(self, tmp_path):
        origen = tmp_path / "nuevo.pdf"
        origen.write_bytes(b"%PDF nuevo")
        destino = tmp_path / "DESCARGAS DE ACUSE" / "Acuse_HUS1.pdf"
        ruta, aviso = rc.guardar_sin_pisar(origen, destino, tmp_path / "respaldo")
        assert (ruta, aviso) == (str(destino), "")
        assert destino.read_bytes() == b"%PDF nuevo"
        assert not list(destino.parent.glob("*.parcial"))


class TestOrganizarAcuses:
    """v8 (Yesid, 14-12-2026: «en sus respectivas carpetas como se habia acordado,
    dejandolos solo asi»): el acuse pasa a su ENV y sale de DESCARGAS DE ACUSE."""

    def _armar(self, tmp_path):
        coo = _coosalud(tmp_path)
        env1 = coo / "KARIN" / "ENV-1-"
        env2 = coo / "KARIN" / "ENV-2-"
        env3 = coo / "LILIANA" / "ENV-3-"
        for env, fac in ((env1, "HUS1"), (env2, "HUS2"), (env3, "HUS3")):
            _factura(env, fac)
        bajados = coo / "DESCARGAS DE ACUSE"
        bajados.mkdir()
        for fac in ("HUS1", "HUS2", "HUS3", "HUS9"):
            (bajados / f"Acuse_{fac}.pdf").write_bytes(b"%PDF acuse " + fac.encode())
        (env2 / "Acuse_HUS2.pdf").write_bytes(b"%PDF acuse HUS2")  # ya estaba, igual
        (env3 / "Acuse_HUS3.pdf").write_bytes(b"%PDF otro acuse distinto")  # ya estaba, distinto
        salida = tmp_path / "salida"
        salida.mkdir()
        return coo, bajados, salida, (env1, env2, env3)

    def _lista(self, salida: Path) -> dict[str, dict]:
        (ruta,) = salida.glob("ORGANIZAR_ACUSES_*.csv")
        with open(ruta, encoding="utf-8-sig", newline="") as fh:
            return {f["Factura"]: f for f in csv.DictReader(fh, delimiter=";")}

    def test_pasa_al_env_sin_pisar_y_deja_solo_lo_de_revisar(self, tmp_path):
        coo, bajados, salida, (env1, env2, env3) = self._armar(tmp_path)
        assert (
            rc.organizar_acuses(coo, bajados, salida, rc.Registro(salida, "1/1", "organizar")) == 0
        )
        assert (env1 / "Acuse_HUS1.pdf").read_bytes() == b"%PDF acuse HUS1"
        assert not (bajados / "Acuse_HUS1.pdf").exists()  # se paso: ya no esta en DESCARGAS
        # El que ya estaba igual en el ENV sale de DESCARGAS y queda guardado en la salida.
        assert (env2 / "Acuse_HUS2.pdf").read_bytes() == b"%PDF acuse HUS2"
        guardado = salida / "ACUSES_QUITADOS_DE_DESCARGAS" / "Acuse_HUS2.pdf"
        assert guardado.read_bytes() == b"%PDF acuse HUS2"
        # El distinto no se pisa, y en DESCARGAS solo queda lo que hay que revisar.
        assert (env3 / "Acuse_HUS3.pdf").read_bytes() == b"%PDF otro acuse distinto"
        assert sorted(p.name for p in bajados.iterdir()) == ["Acuse_HUS3.pdf", "Acuse_HUS9.pdf"]
        lista = self._lista(salida)
        assert lista["HUS1"]["Resultado"] == "MOVIDO AL ENV"
        assert lista["HUS1"]["Hacia"] == str(env1 / "Acuse_HUS1.pdf")
        assert lista["HUS2"]["Resultado"] == "QUITADO DE DESCARGAS - YA ESTABA IGUAL EN EL ENV"
        assert str(guardado) in lista["HUS2"]["Detalle"]
        assert lista["HUS3"]["Resultado"] == "REVISAR - EN EL ENV HAY OTRO DISTINTO"
        assert lista["HUS9"]["Resultado"] == "SIN CARPETA DE FACTURA"

    def test_el_mismo_tamano_no_basta_para_quitarlo(self, tmp_path):
        """Hasta la v7 se comparaba el tamano. Ahora que el de DESCARGAS sale, se compara la
        huella SHA-256: un acuse distinto del mismo tamano no se quita."""
        coo, bajados, salida, (_, env2, _) = self._armar(tmp_path)
        (env2 / "Acuse_HUS2.pdf").write_bytes(b"%PDF acuse HUSX")  # mismo tamano, otro acuse
        rc.organizar_acuses(coo, bajados, salida, rc.Registro(salida, "1/1", "organizar"))
        assert self._lista(salida)["HUS2"]["Resultado"] == "REVISAR - EN EL ENV HAY OTRO DISTINTO"
        assert (bajados / "Acuse_HUS2.pdf").read_bytes() == b"%PDF acuse HUS2"
        assert (env2 / "Acuse_HUS2.pdf").read_bytes() == b"%PDF acuse HUSX"

    def test_correrlo_dos_veces_no_cambia_nada(self, tmp_path):
        coo, bajados, salida, _ = self._armar(tmp_path)
        reg = rc.Registro(salida, "1/1", "organizar")
        rc.organizar_acuses(coo, bajados, salida, reg)

        def foto() -> dict[str, bytes]:
            carpetas = (coo, salida / "ACUSES_QUITADOS_DE_DESCARGAS")
            return {str(p): p.read_bytes() for c in carpetas for p in c.rglob("*") if p.is_file()}

        antes = foto()
        for viejo in salida.glob("ORGANIZAR_ACUSES_*.csv"):
            viejo.unlink()
        rc.olvidar_listados()
        rc.organizar_acuses(coo, bajados, salida, reg)
        assert foto() == antes
        assert sorted(self._lista(salida)) == ["HUS3", "HUS9"]  # solo lo que sigue para revisar

    def test_el_guardado_tampoco_se_pisa(self, tmp_path):
        coo, bajados, salida, _ = self._armar(tmp_path)
        respaldo = salida / "ACUSES_QUITADOS_DE_DESCARGAS"
        respaldo.mkdir()
        (respaldo / "Acuse_HUS2.pdf").write_bytes(b"%PDF guardado otro dia")
        rc.organizar_acuses(coo, bajados, salida, rc.Registro(salida, "1/1", "organizar"))
        assert (respaldo / "Acuse_HUS2.pdf").read_bytes() == b"%PDF guardado otro dia"
        assert (respaldo / "Acuse_HUS2_2.pdf").read_bytes() == b"%PDF acuse HUS2"
        assert not (bajados / "Acuse_HUS2.pdf").exists()

    def test_si_el_servidor_no_deja_renombrar_copia_compara_y_quita(self, tmp_path, monkeypatch):
        """Otro disco, o el servidor no deja: se copia entero, se compara la huella y solo
        entonces sale de DESCARGAS."""
        coo, bajados, salida, (env1, _, _) = self._armar(tmp_path)

        def no_deja(*_a, **_k):
            raise OSError("el servidor no deja")

        monkeypatch.setattr(rc.os, "link", no_deja)
        monkeypatch.setattr(rc.os, "rename", no_deja)
        rc.organizar_acuses(coo, bajados, salida, rc.Registro(salida, "1/1", "organizar"))
        assert (env1 / "Acuse_HUS1.pdf").read_bytes() == b"%PDF acuse HUS1"
        assert not (bajados / "Acuse_HUS1.pdf").exists()
        assert not list(env1.glob("*.parcial"))
        assert self._lista(salida)["HUS1"]["Resultado"] == "MOVIDO AL ENV"

    def test_si_no_se_puede_quitar_de_descargas_lo_dice(self, tmp_path, monkeypatch):
        coo, bajados, salida, (env1, _, _) = self._armar(tmp_path)
        real = os.unlink

        def unlink(ruta, *a, **k):
            if Path(ruta).parent == bajados:
                raise PermissionError("el PDF esta abierto en otro programa")
            return real(ruta, *a, **k)

        monkeypatch.setattr(rc.os, "unlink", unlink)
        rc.organizar_acuses(coo, bajados, salida, rc.Registro(salida, "1/1", "organizar"))
        lista = self._lista(salida)
        assert lista["HUS1"]["Resultado"] == "COPIADO AL ENV, PERO NO SE PUDO QUITAR DE DESCARGAS"
        assert lista["HUS2"]["Resultado"] == (
            "YA ESTABA IGUAL EN EL ENV, PERO NO SE PUDO QUITAR DE DESCARGAS"
        )
        assert (env1 / "Acuse_HUS1.pdf").read_bytes() == b"%PDF acuse HUS1"
        assert (bajados / "Acuse_HUS1.pdf").exists() and (bajados / "Acuse_HUS2.pdf").exists()

    def test_mover_sin_pisar_nunca_pisa(self, tmp_path):
        a, b = tmp_path / "a.pdf", tmp_path / "b.pdf"
        a.write_bytes(b"%PDF A")
        b.write_bytes(b"%PDF B")
        with pytest.raises(FileExistsError):
            rc.mover_sin_pisar(a, b)
        assert (a.read_bytes(), b.read_bytes()) == (b"%PDF A", b"%PDF B")

    def test_la_factura_en_dos_env_va_al_que_dice_el_registro(self, tmp_path):
        coo = _coosalud(tmp_path)
        env_a = coo / "KARIN" / "ENV-A"
        env_b = coo / "FACTURAS DEVUELTAS" / "ENV-B"
        _factura(env_a, "HUS5")
        _factura(env_b, "HUS5")
        bajados = coo / "DESCARGAS DE ACUSE"
        bajados.mkdir()
        (bajados / "Acuse_HUS5.pdf").write_bytes(b"%PDF")
        salida = tmp_path / "salida"
        salida.mkdir()
        reg = rc.Registro(salida, "1/1", "masivo")
        reg.anotar(
            rc.Factura(
                numero="HUS5",
                carpeta=env_b / "IMG" / "HUS5",
                env=env_b,
                gestor="FACTURAS DEVUELTAS",
            ),
            rc.R_RADICADA,
        )
        rc.organizar_acuses(coo, bajados, salida, rc.Registro(salida, "1/1", "organizar"))
        assert (env_b / "Acuse_HUS5.pdf").exists()
        assert not (env_a / "Acuse_HUS5.pdf").exists()

    def test_sin_registro_y_en_dos_env_no_adivina(self, tmp_path):
        coo = _coosalud(tmp_path)
        _factura(coo / "KARIN" / "ENV-A", "HUS5")
        _factura(coo / "SOFIA" / "ENV-B", "HUS5")
        bajados = coo / "DESCARGAS DE ACUSE"
        bajados.mkdir()
        (bajados / "Acuse_HUS5.pdf").write_bytes(b"%PDF")
        salida = tmp_path / "salida"
        salida.mkdir()
        rc.organizar_acuses(coo, bajados, salida, rc.Registro(salida, "1/1", "organizar"))
        assert self._lista(salida)["HUS5"]["Resultado"] == "REVISAR - ESTA EN VARIOS ENV"

    def test_sin_carpeta_de_descargas_avisa(self, tmp_path):
        coo = _coosalud(tmp_path)
        salida = tmp_path / "salida"
        salida.mkdir()
        assert (
            rc.organizar_acuses(
                coo, coo / "DESCARGAS DE ACUSE", salida, rc.Registro(salida, "1/1", "o")
            )
            == 1
        )


class TestMenu:
    def _correr(self, monkeypatch, respuestas):
        entradas = iter(respuestas)
        monkeypatch.setattr("builtins.input", lambda *_: next(entradas))
        vistos = {}
        monkeypatch.setattr(rc, "correr", lambda args: vistos.setdefault("args", args) and 0)
        return rc.main([]), vistos.get("args")

    def test_salir_cierra_la_ventana_del_lanzador(self, monkeypatch):
        codigo, args = self._correr(monkeypatch, ["x", "9"])  # algo que no es opción, y luego Salir
        assert codigo == rc.SALIR
        assert args is None

    def test_la_opcion_0_es_todo_en_uno(self, monkeypatch):
        """v7 (Yesid, 11-12-2026: «todos esos paso en un solo comando»)."""
        codigo, args = self._correr(monkeypatch, ["0", ""])
        assert args.modo == "todo" and args.carpeta == rc.CARPETA_DEF
        assert (args.parte, args.partes) == (1, 1)  # no pregunta ventanas: las decide el robot

    def test_enter_en_la_carpeta_es_coosalud_completo(self, monkeypatch):
        codigo, args = self._correr(monkeypatch, ["1", ""])
        assert args.modo == "revisar"
        assert args.carpeta == rc.CARPETA_DEF
        assert "DICIEMBRE  2026" in rc.CARPETA_DEF  # con los dos espacios de la ruta real

    def test_las_opciones_7_y_8_corrigen_y_deshacen(self, monkeypatch):
        codigo, args = self._correr(monkeypatch, ["7", ""])
        assert args.modo == "corregir" and args.carpeta == rc.CARPETA_DEF
        codigo, args = self._correr(monkeypatch, ["8"])  # deshacer no pregunta la carpeta
        assert args.modo == "deshacer"

    def test_la_ventana_2_de_varias_no_hace_otro_piloto(self, monkeypatch):
        codigo, args = self._correr(monkeypatch, ["4", r"\\prime\x\COOSALUD\KARIN", "3", "2"])
        assert (args.modo, args.por_env, args.parte, args.partes) == ("masivo", True, 2, 3)
        assert args.carpeta == r"\\prime\x\COOSALUD\KARIN"


# ---------------------------------------------------------------------------
# Con un navegador de verdad, contra la réplica del portal
# ---------------------------------------------------------------------------


def _chromium_para_el_robot() -> list[str]:
    """Los argumentos para que el robot halle un Chromium; salta la prueba si no hay."""
    sync_api = pytest.importorskip("playwright.sync_api")
    candidatos = [""]
    base = os.environ.get("PLAYWRIGHT_BROWSERS_PATH", "")
    if base and os.path.exists(os.path.join(base, "chromium")):
        candidatos.append(os.path.join(base, "chromium"))
    errores: list[str] = []
    elegido = None
    try:
        motor = sync_api.sync_playwright().start()
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"playwright no arranca aquí: {e}")
    try:
        for ruta in candidatos:
            try:
                nav = (
                    motor.chromium.launch(executable_path=ruta) if ruta else motor.chromium.launch()
                )
                nav.close()
                elegido = ruta
                break
            except Exception as e:  # noqa: BLE001
                errores.append((str(e).splitlines() or [""])[0])
    finally:
        motor.stop()
    if elegido is None:
        pytest.skip("sin Chromium para playwright: " + " | ".join(errores))
    return ["--chromium-ruta", elegido] if elegido else []


@pytest.fixture
def replica():
    from .replica_portal_coosalud import ESTADO, arrancar

    srv, url = arrancar(rechazar=["HUS700002"], previas=["HUS700003"], validacion_s=0.3)
    yield url, ESTADO
    srv.shutdown()
    srv.server_close()


class TestContraLaReplicaDelPortal:
    def test_simulacro_piloto_masivo_y_organizar_con_el_mismo_perfil(
        self, tmp_path, replica, capsys
    ):
        chromium = _chromium_para_el_robot()
        url, estado = replica
        coo = _coosalud(tmp_path)
        env1 = coo / "KARIN" / "ENV-700-"
        env2 = coo / "SOFIA" / "ENV-701-"
        # PDE con la extensión en mayúscula, como en el servidor (corrida del 10-12-2026).
        _factura(env1, "HUS700001", pdfs=("FEV", "CRC"), extra=(f"PDE_{NIT}_HUS700001.PDF",))
        _factura(env1, "HUS700002")  # el portal la rechaza (CUV no válido)
        _factura(env1, "HUS700003")  # ya estaba radicada en el portal
        _factura(env2, "HUS700004", pdfs=("FEV",), extra=(f"EPI_{NIT}_HUS700004_CC_1000000.pdf",))
        salida = tmp_path / "salida"
        base = [
            "--carpeta",
            str(coo),
            "--salida",
            str(salida),
            "--portal",
            url,
            "--sin-cabeza",
            *chromium,
        ]
        bajados = coo / "DESCARGAS DE ACUSE"

        # 1) Simulacro: no envía, pero baja el acuse de prueba con el perfil del navegador.
        assert rc.main(["--modo", "simulacro", *base]) == 0
        assert (salida / "PRUEBA_ACUSE" / "Acuse_HUS587764.pdf").read_bytes().startswith(b"%PDF")
        assert len([x for x in estado["intentos"] if x["envio"]]) == 0
        assert not bajados.exists()

        # 2) Piloto y masivo con el MISMO perfil: antes de arreglarlo, aquí se cerraba el navegador.
        assert rc.main(["--modo", "piloto", "--si", "--espera", "20", *base]) == 0
        ultimos = rc.leer_registros(salida)
        assert ultimos["HUS700001"]["Resultado"] == rc.R_RADICADA
        assert ultimos["HUS700002"]["Resultado"] == rc.R_RECHAZADA
        assert ultimos["HUS700003"]["Resultado"] == rc.R_YA_RADICADA
        assert ultimos["HUS700004"]["Resultado"] == rc.R_RADICADA
        for fac in ("HUS700001", "HUS700003", "HUS700004"):
            assert (bajados / f"Acuse_{fac}.pdf").read_bytes().startswith(b"%PDF"), fac
            assert ultimos[fac]["Numero_radicacion"].startswith("RAD-"), fac
        assert not (bajados / "Acuse_HUS700002.pdf").exists()
        # El .PDF del servidor llegó al portal como .pdf y, desde la v5, también se
        # corrigió en la carpeta (Yesid, 10-12-2026), con su renglón para deshacerlo.
        intento1 = next(x for x in estado["intentos"] if x["numero"] == "HUS700001" and x["envio"])
        assert f"PDE_{NIT}_HUS700001.pdf" in {a[0] for a in intento1["archivos"]}
        assert f"PDE_{NIT}_HUS700001.pdf" in os.listdir(env1 / "IMG" / "HUS700001")
        assert f"PDE_{NIT}_HUS700001.PDF" not in os.listdir(env1 / "IMG" / "HUS700001")
        with open(salida / "CORRECCIONES_EN_PRIME.csv", encoding="utf-8-sig") as fh:
            cambios = list(csv.DictReader(fh, delimiter=";"))
        assert [(x["Factura"], x["Accion"]) for x in cambios] == [("HUS700001", rc.A_RENOMBRADO)]
        assert f"PDE_{NIT}_HUS700001.pdf" in ultimos["HUS700001"]["Archivos_subidos"]
        # Las huellas SHA-256 del acuse son las de los archivos de la carpeta.
        for fac in ("HUS700001", "HUS700004"):
            assert ultimos[fac]["Detalle"].startswith(rc.HUELLAS_IGUALES), ultimos[fac]["Detalle"]
        # Con el Excel de Mis facturas, lo que no estaba en el portal se mandó sin buscarlo.
        assert list(salida.glob("MIS_FACTURAS_*.xlsx"))
        assert "HUS700003" in estado["buscadas"]
        assert not {"HUS700001", "HUS700002", "HUS700004"} & set(estado["buscadas"])
        enviados = sorted(x["numero"] for x in estado["intentos"] if x["envio"])
        assert enviados == [
            "HUS700001",
            "HUS700002",
            "HUS700004",
        ]  # la ya radicada no se volvió a mandar

        # 3) Otra corrida: nada se manda dos veces y ni abre el portal.
        capsys.readouterr()
        assert rc.main(["--modo", "piloto", "--si", "--espera", "20", *base]) == 0
        assert "no abro el portal" in capsys.readouterr().out
        assert sorted(x["numero"] for x in estado["intentos"] if x["envio"]) == enviados

        # 4) Organizar: cada acuse pasa a la carpeta de su ENV y sale de DESCARGAS (v8).
        #    Antes, alguien cambia la FEV de HUS700004: las huellas lo deben decir.
        (env2 / "IMG" / "HUS700004" / f"FEV_{NIT}_HUS700004.pdf").write_bytes(b"%PDF-1.4 otra")
        assert rc.main(["--modo", "organizar", *base]) == 0
        assert (env1 / "Acuse_HUS700001.pdf").exists()
        assert (env1 / "Acuse_HUS700003.pdf").exists()
        assert (env2 / "Acuse_HUS700004.pdf").exists()
        assert not list(bajados.glob("Acuse_*.pdf"))
        with open(next(salida.glob("ORGANIZAR_ACUSES_*.csv")), encoding="utf-8-sig") as fh:
            lista = {x["Factura"]: x for x in csv.DictReader(fh, delimiter=";")}
        assert lista["HUS700001"]["Huellas"] == rc.HUELLAS_IGUALES
        assert lista["HUS700004"]["Huellas"] == rc.HUELLAS_DISTINTAS
        assert f"fev_{NIT}_hus700004.pdf: CAMBIO" in lista["HUS700004"]["Detalle"]

    def test_notas_de_las_carpetas_y_paquete_que_el_portal_no_pudo_leer(
        self, tmp_path, replica, monkeypatch, capsys
    ):
        """Lo del 10-12-2026, con un navegador de verdad: la carpeta que dice «sacar del
        envio» no se manda aunque NOTAS_AUTORIZADAS.txt diga SI; la «V» autorizada sí; y
        si otra ventana borra un archivo ya escogido, el robot lee el aviso rojo del
        portal, no se queda esperando, y la vuelve a mandar una sola vez."""
        chromium = _chromium_para_el_robot()
        url, estado = replica
        coo = _coosalud(tmp_path)
        _factura(coo / "KARIN" / "ENV-702-VENCE 7-12-dev. la factura-sacar del envio", "HUS700005")
        _factura(coo / "LILIANA" / "ENV-703-V", "HUS700006")
        _factura(coo / "LILIANA" / "ENV-704-", "HUS700007", extra=(f"PDE_{NIT}_HUS700007.PDF",))
        salida = tmp_path / "salida"
        salida.mkdir()
        (salida / rc.ARCHIVO_NOTAS).write_text(
            "SI\tV\nSI\tVENCE 7-12-dev. la factura-sacar del envio\n", encoding="utf-8"
        )
        original = rc.Portal.enviar
        borrada = []

        def otra_ventana_borra_la_copia(self):
            copia = self.tmp / "renombrados" / f"PDE_{NIT}_HUS700007.pdf"
            if copia.exists() and not borrada:
                copia.unlink()  # como la otra ventana con la misma carpeta tmp
                borrada.append(copia)
            return original(self)

        monkeypatch.setattr(rc.Portal, "enviar", otra_ventana_borra_la_copia)
        # Con --sin-corregir, el .PDF se sube con una copia .pdf en tmp (como en la v4).
        base = ["--carpeta", str(coo), "--salida", str(salida), "--portal", url, "--sin-cabeza"]
        base.append("--sin-corregir")
        assert rc.main(["--modo", "piloto", "--si", "--espera", "20", *base, *chromium]) == 0
        ultimos = rc.leer_registros(salida)
        assert ultimos["HUS700005"]["Resultado"] == rc.R_REVISAR
        assert "dice que no se manda" in ultimos["HUS700005"]["Detalle"]
        assert ultimos["HUS700006"]["Resultado"] == rc.R_RADICADA
        assert ultimos["HUS700007"]["Resultado"] == rc.R_RADICADA
        assert borrada and "No se pudo preparar el paquete" in capsys.readouterr().out
        enviados = sorted(x["numero"] for x in estado["intentos"] if x["envio"])
        assert enviados == ["HUS700006", "HUS700007"]  # la HUS700007 salió una sola vez
        assert (salida / "tmp" / "ventana_1de1" / "renombrados").is_dir()


# ---------------------------------------------------------------------------
# v5 (10-12-2026): corregir en el servidor, mirar por dentro y no quedarse pegado
# ---------------------------------------------------------------------------
# Yesid: «revisar los avisos y corregirlos ejemplo si tienen .PDF pasarlo a .pdf si
# tiene 920000_xxxx_xxxx pasarlo a 900006037_xxxx_xxx osea corregir todos los
# errores que salgan»; «si que los corrija tan en //prime y de paso buscar todas
# las inconsistencias ejemplo si salen HUSxxxx.pdf quitarlas»; «mirar que los pdf
# que se estan enviando si sean los de esa factura».


class TestCorregirNombre:
    @pytest.mark.parametrize(
        "nombre, esperado",
        [
            (f"CRC_{NIT}_HUS1.PDF", f"CRC_{NIT}_HUS1.pdf"),
            ("FEV_920000_HUS1.pdf", f"FEV_{NIT}_HUS1.pdf"),  # otro NIT (el ejemplo de Yesid)
            (f"FEV_{NIT}4_HUS1.pdf", f"FEV_{NIT}_HUS1.pdf"),  # con dígito pegado
            (f"FEV_{NIT}-4_HUS1.pdf", f"FEV_{NIT}_HUS1.pdf"),  # con dígito y guion
            (f"fev_{NIT}_hus1.pdf", f"FEV_{NIT}_HUS1.pdf"),
            (f"FEV_{NIT}_ HUS1.pdf", f"FEV_{NIT}_HUS1.pdf"),  # un espacio
            (f"FEV {NIT} HUS1.pdf", f"FEV_{NIT}_HUS1.pdf"),
            (f"FEV_{NIT}_HUS0001.pdf", f"FEV_{NIT}_HUS1.pdf"),  # ceros de adelante
            (f"FEV_{NIT}_HUS1.pdf.pdf", f"FEV_{NIT}_HUS1.pdf"),
            ("FEV_HUS1.pdf", f"FEV_{NIT}_HUS1.pdf"),  # sin NIT
            (f"FEV_{NIT}_HUS1 (1).pdf", f"FEV_{NIT}_HUS1.pdf"),  # copia de Windows
            (f"EPI_{NIT}_HUS1_cc_1000000.pdf", f"EPI_{NIT}_HUS1_CC_1000000.pdf"),
        ],
    )
    def test_corrige_lo_que_se_puede_sin_adivinar(self, nombre, esperado):
        nuevo, motivo = rc.corregir_nombre(nombre, "HUS1")
        assert nuevo == esperado and motivo

    @pytest.mark.parametrize(
        "nombre",
        [
            "RESUMEN DE ATENCION.pdf",  # sin prefijo
            f"XYZ_{NIT}_HUS1.pdf",  # prefijo que no está en la lista del portal
            f"FEV_{NIT}_HUS2.pdf",  # de otra factura
            f"FEV_{NIT}_HUS1_COPIA BUENA.pdf",  # algo de más que no se entiende
            f"FEV_{NIT}_HUS1.docx",
        ],
    )
    def test_lo_que_no_se_entiende_no_se_toca(self, nombre):
        assert rc.corregir_nombre(nombre, "HUS1") == ("", "")

    def test_lo_que_ya_esta_bien_no_cambia(self):
        assert rc.corregir_nombre(f"FEV_{NIT}_HUS1.pdf", "HUS1") == (f"FEV_{NIT}_HUS1.pdf", "")


class TestCorregirEnElServidor:
    def _armar(self, tmp_path):
        env = _coosalud(tmp_path) / "KARIN" / "ENV-1-"
        carpeta = _factura(env, "HUS1", pdfs=())
        (carpeta / "FEV_920000_HUS1.PDF").write_bytes(b"%PDF-1.4 factura")
        (carpeta / "HUS1.pdf").write_bytes(b"%PDF-1.4 copia de la factura")
        (carpeta / f"CRC_{NIT}_HUS1.pdf").write_bytes(b"%PDF-1.4 crc")
        (carpeta / f"CRC_{NIT}_HUS1 (1).pdf").write_bytes(b"%PDF-1.4 crc")  # igual: sobra
        return env, carpeta

    def test_armar_dice_que_corregir_y_que_quitar(self, tmp_path):
        env, carpeta = self._armar(tmp_path)
        f = rc.armar_factura(carpeta)
        assert f.lista, f.revisar
        cambios = {o.name: nuevo for o, nuevo, _ in f.correcciones}
        assert cambios == {"FEV_920000_HUS1.PDF": f"FEV_{NIT}_HUS1.pdf"}
        assert sorted(o.name for o, _ in f.quitar) == [f"CRC_{NIT}_HUS1 (1).pdf", "HUS1.pdf"]
        assert sorted(f.nombre_de(p) for p in f.subir) == sorted(
            ["HUS1.xml", "HUS1.json", "CUV_HUS1.json", f"CRC_{NIT}_HUS1.pdf", f"FEV_{NIT}_HUS1.pdf"]
        )

    def test_dos_archivos_distintos_para_el_mismo_soporte_no_se_adivinan(self, tmp_path):
        env = _coosalud(tmp_path) / "KARIN" / "ENV-1-"
        carpeta = _factura(env, "HUS1")
        (carpeta / f"FEV_{NIT}_HUS1 (1).pdf").write_bytes(b"%PDF-1.4 otra factura distinta")
        f = rc.armar_factura(carpeta)
        assert not f.lista and "dos archivos distintos" in f.revisar[0]
        assert not f.quitar

    def test_corrige_quita_guarda_y_deshace(self, tmp_path):
        env, carpeta = self._armar(tmp_path)
        antes = sorted(os.listdir(carpeta))
        salida = tmp_path / "salida"
        f = rc.armar_factura(carpeta)
        r = rc.aplicar_correcciones(f, salida, "1/1")
        assert (r["renombrados"], r["quitados"], r["fallas"]) == (1, 2, 0)
        assert sorted(os.listdir(carpeta)) == [
            f"CRC_{NIT}_HUS1.pdf",
            f"FEV_{NIT}_HUS1.pdf",
        ]
        guardados = salida / rc.NOMBRE_QUITADOS / "KARIN" / "ENV-1-" / "HUS1"
        assert (guardados / "HUS1.pdf").read_bytes() == b"%PDF-1.4 copia de la factura"
        # Armada otra vez, ya no hay nada que corregir.
        rc.olvidar_listados()
        g = rc.armar_factura(carpeta)
        assert g.lista and not g.correcciones and not g.quitar
        # La opción 8 lo deja como estaba.
        assert rc.deshacer_correcciones(salida) == 0
        assert sorted(os.listdir(carpeta)) == antes
        assert list(salida.glob("DESHACER_CORRECCIONES_*.csv"))
        assert not list(salida.glob("CORRECCIONES_EN_PRIME.csv"))  # ya no se deshace dos veces

    def test_si_no_puede_renombrar_lo_anota_y_la_sube_igual(self, tmp_path, monkeypatch):
        env, carpeta = self._armar(tmp_path)
        f = rc.armar_factura(carpeta)

        def sin_permiso(*a, **k):
            raise PermissionError("Acceso denegado")

        monkeypatch.setattr(rc.os, "rename", sin_permiso)
        r = rc.aplicar_correcciones(f, tmp_path / "salida", "1/1")
        assert r["renombrados"] == 0 and r["fallas"] == 1
        assert "FEV_920000_HUS1.PDF" in os.listdir(carpeta)
        assert any("no se pudo renombrar" in m for m in r["mensajes"])
        with open(tmp_path / "salida" / "CORRECCIONES_EN_PRIME.csv", encoding="utf-8-sig") as fh:
            acciones = [x["Accion"] for x in csv.DictReader(fh, delimiter=";")]
        assert rc.A_NO_RENOMBRADO in acciones

    def test_opcion_7_corrige_y_hace_la_lista_y_la_1_no_cambia_nada(self, tmp_path, capsys):
        coo = _coosalud(tmp_path)
        env, carpeta = self._armar(tmp_path)
        otra = _factura(coo / "SOFIA" / "ENV-2-", "HUS2")
        (otra.parent.parent / "RIPS" / "HUS2.xml").write_text(
            "<Invoice><cbc:ID>HUS589650</cbc:ID></Invoice>"
        )
        salida = tmp_path / "salida"
        foto = sorted(str(p.relative_to(coo)) for p in coo.rglob("*"))
        base = ["--carpeta", str(coo), "--salida", str(salida)]
        assert rc.main(["--modo", "revisar", *base]) == 0
        assert sorted(str(p.relative_to(coo)) for p in coo.rglob("*")) == foto
        assert "corrigen en el servidor 1 nombre(s) y quitan 2" in capsys.readouterr().out

        assert rc.main(["--modo", "corregir", *base]) == 0
        assert f"FEV_{NIT}_HUS1.pdf" in os.listdir(carpeta)
        with open(next(salida.glob("INCONSISTENCIAS_*.csv")), encoding="utf-8-sig") as fh:
            lista = {x["Factura"]: x for x in csv.DictReader(fh, delimiter=";")}
        assert lista["HUS2"]["Estado"].startswith("REVISAR")
        assert "trae por dentro la factura HUS589650" in lista["HUS2"]["Que_hacer"]
        assert lista["HUS1"]["Estado"] == "LISTA (con notas)"
        assert "corregido en el servidor" in lista["HUS1"]["Notas"]


class TestMirarPorDentro:
    def test_el_xml_de_otra_factura_no_se_manda(self, tmp_path):
        """HUS589652, 10-12-2026: su carpeta tenía el XML de la HUS589650."""
        env = _coosalud(tmp_path) / "KARIN" / "ENV-1-"
        carpeta = _factura(env, "HUS589652")
        (env / "RIPS" / "HUS589652.xml").write_text(
            "<AttachedDocument><cbc:ParentDocumentID>HUS589650</cbc:ParentDocumentID>"
            "</AttachedDocument>"
        )
        f = rc.armar_factura(carpeta)
        problemas, _ = rc.revisar_contenido(f)
        assert problemas and "trae por dentro la factura HUS589650" in problemas[0]
        salida = tmp_path / "salida"
        salida.mkdir()
        reg = rc.Registro(salida, "1/1", "masivo")
        # Sin portal (None): si la cargara o la mandara, fallaría.
        assert rc.procesar_paquete(None, reg, [f], _args_paquete()) == {"HUS589652": rc.R_REVISAR}
        assert reg.ultimos["HUS589652"]["Detalle"].startswith("NO se envio")
        assert "HUS589652" not in reg.enviadas

    def test_rips_cuv_y_pdf_de_otra_factura(self, tmp_path):
        from .replica_portal_coosalud import pdf_simple

        env = _coosalud(tmp_path) / "KARIN" / "ENV-1-"
        carpeta = _factura(env, "HUS1")
        (env / "RIPS" / "HUS1.json").write_text(
            '{"numFactura": "HUS2", "numDocumentoIdObligado": "900006037"}'
        )
        (env / "RIPS" / "CUV_HUS1.json").write_text('{"ResultState": false, "NumFactura": "HUS1"}')
        (carpeta / f"FEV_{NIT}_HUS1.pdf").write_bytes(pdf_simple(["FACTURA ELECTRONICA HUS589650"]))
        (carpeta / f"CRC_{NIT}_HUS1.pdf").write_bytes(b"no soy un pdf")
        f = rc.armar_factura(carpeta)
        problemas, _ = rc.revisar_contenido(f)
        texto = " | ".join(problemas)
        assert "trae por dentro la factura HUS2" in texto
        assert "no valido el RIPS" in texto
        assert "habla de la factura HUS589650" in texto
        assert "no es un PDF" in texto
        # Sin los PDF (opción 7) solo quedan el RIPS y el CUV.
        assert len(rc.revisar_contenido(f, pdfs=False)[0]) == 2

    def test_el_pdf_que_nombra_su_propia_factura_esta_bien(self, tmp_path):
        from .replica_portal_coosalud import pdf_simple

        env = _coosalud(tmp_path) / "KARIN" / "ENV-1-"
        carpeta = _factura(env, "HUS589652")
        (carpeta / f"FEV_{NIT}_HUS589652.pdf").write_bytes(
            pdf_simple(["Factura HUS 589652 - nota credito de la HUS589650"])
        )
        assert rc.revisar_contenido(rc.armar_factura(carpeta))[0] == []


class TestContadoresDeCargarPaquete:
    """El 11-12-2026 el portal cambió «Facturas completas» por «Facturas para enviar»
    (pantallazo de Yesid, HUS591699). El robot no veía el número y dejó en REVISAR, en
    las 4 ventanas, todas las que cargó: «el portal dice None factura(s) completa(s)»."""

    # El recuadro «Envío» tal como lo copió el navegador del portal el 11-12-2026.
    NUEVO = (
        "Envío\nSede\n680010079201 · HOSPITAL UNIVERSITARIO DE SANTANDER · Bucaramanga\n"
        "Facturas para enviar\n1\nFacturas pendientes\n0\nArchivos sin asociar\n0\n"
        "Enviar paquete\nSe habilita cuando eliges la sede, al menos una factura trae su XML"
        " y no hay archivos leyéndose o subiéndose. Los avisos de soportes no impiden enviar."
    )

    def test_lee_el_letrero_nuevo(self):
        assert rc.Portal._contadores(None, self.NUEVO) == {
            "completas": 1,
            "pendientes": 0,
            "sin_asociar": 0,
        }

    def test_sigue_leyendo_el_letrero_viejo(self):
        viejo = "Facturas completas 2\nFacturas pendientes 1\nArchivos sin asociar 3"
        assert rc.Portal._contadores(None, viejo) == {
            "completas": 2,
            "pendientes": 1,
            "sin_asociar": 3,
        }

    def test_sin_el_letrero_no_inventa_un_numero(self):
        assert rc.Portal._contadores(None, "Envío\nEnviar paquete")["completas"] is None

    def test_la_ayuda_nueva_no_es_un_aviso(self):
        assert not rc.RE_AVISOS.search(self.NUEVO)
        assert rc.lineas_de_aviso(self.NUEVO) == []


class TestAvisosDeSoportes:
    def test_el_texto_fijo_de_la_pagina_no_es_un_aviso(self):
        fijo = (
            "Se habilita cuando eliges la sede, al menos una factura está completa y no hay"
            " archivos leyéndose o subiéndose. Los avisos de soportes no impiden enviar."
        )
        assert not rc.RE_AVISOS.search(fijo)
        assert rc.lineas_de_aviso(fijo) == []
        recuadro = (
            "Avisos de soportes\nEstas facturas tienen avisos en sus soportes. Puedes enviarlas"
            " así o volver a las facturas para corregirlas.\nFactura HUS1: falta el soporte exigido EPI"
        )
        assert rc.RE_AVISOS.search(recuadro)
        assert rc.lineas_de_aviso(recuadro) == ["Factura HUS1: falta el soporte exigido EPI"]

    def test_la_pregunta_del_navegador_con_avisos_no_se_acepta(self):
        class Dialogo:
            def __init__(self, tipo, mensaje):
                self.type, self.message, self.hecho = tipo, mensaje, ""

            def accept(self):
                self.hecho = "aceptado"

            def dismiss(self):
                self.hecho = "cancelado"

        con = Dialogo("confirm", "Estas facturas tienen avisos en sus soportes. ¿Enviar así?")
        rc.atender_dialogo(con)
        sin = Dialogo("confirm", "¿Enviar el paquete?")
        rc.atender_dialogo(sin)
        assert (con.hecho, sin.hecho) == ("cancelado", "aceptado")


class _PortalDeLaRondaFinal(_PortalQueNoLee):
    def __init__(self):
        super().__init__(fallas=0)

    def buscar(self, fac):
        self.buscadas.append(fac)
        return [{"estado": "RADICADA", "rad": "RAD-9", "texto": ""}]


def test_la_ronda_final_baja_los_acuses_que_quedaron_validando(tmp_path):
    f = rc.armar_factura(_factura(_coosalud(tmp_path) / "KARIN" / "ENV-1-", "HUS1"))
    salida = tmp_path / "salida"
    salida.mkdir()
    reg = rc.Registro(salida, "1/1", "masivo")
    reg.anotar(f, rc.R_ENVIANDO)
    reg.anotar(f, rc.R_PENDIENTE)
    cuenta = {rc.R_PENDIENTE: 1}
    portal = _PortalDeLaRondaFinal()
    rc.ronda_final(portal, reg, _args_paquete(), None, [f], cuenta)
    assert portal.buscadas == ["HUS1"] and portal.pausas == 1
    assert cuenta == {rc.R_RADICADA_SIN_ACUSE: 1}  # el detalle no abre en este portal de mentiras


def test_si_excel_tiene_abierto_el_registro_no_se_pierde_el_renglon(tmp_path, monkeypatch):
    """De noche nadie cierra el Excel: el renglón va a un CSV al lado que todos leen."""
    salida = tmp_path / "salida"
    salida.mkdir()
    reg = rc.Registro(salida, "1/1", "masivo")
    f = rc.Factura(numero="HUS1", carpeta=tmp_path, env=tmp_path, gestor="KARIN")
    real_open = open

    def abrir(ruta, *a, **k):
        if Path(ruta) == reg.ruta:
            raise PermissionError("Excel lo tiene abierto")
        return real_open(ruta, *a, **k)

    monkeypatch.setattr("builtins.open", abrir)
    monkeypatch.setattr(rc.time, "sleep", lambda s: None)
    reg.anotar(f, rc.R_ENVIANDO)
    monkeypatch.undo()
    assert "HUS1" in rc.leer_enviadas(salida)
    assert list(salida.glob("REGISTRO_RADICACION_EXCEL_LO_TENIA_ABIERTO.csv"))


@pytest.fixture
def replica_v5():
    from .replica_portal_coosalud import ESTADO, arrancar

    srv, url = arrancar(avisos=["HUS700010"], validacion_s=0.3)
    yield url, ESTADO
    srv.shutdown()
    srv.server_close()


class TestV5ContraLaReplica:
    def test_avisos_xml_de_otra_y_nombres_corregidos_sin_quedarse_pegado(
        self, tmp_path, replica_v5, capsys
    ):
        chromium = _chromium_para_el_robot()
        url, estado = replica_v5
        coo = _coosalud(tmp_path)
        env = coo / "KARIN" / "ENV-710-"
        _factura(env, "HUS700010")  # el portal le pone avisos
        c11 = _factura(env, "HUS700011", pdfs=())
        (c11 / f"FEV_{NIT}4_HUS700011.PDF").write_bytes(b"%PDF-1.4 factura 11")
        (c11 / "HUS700011.pdf").write_bytes(b"%PDF-1.4 copia sin tipificar")
        _factura(env, "HUS700012")
        (env / "RIPS" / "HUS700012.xml").write_text("<Invoice><cbc:ID>HUS700099</cbc:ID></Invoice>")
        salida = tmp_path / "salida"
        base = ["--carpeta", str(coo), "--salida", str(salida), "--portal", url, "--sin-cabeza"]
        t0 = time.time()
        assert rc.main(["--modo", "piloto", "--si", *base, *chromium]) == 0
        assert time.time() - t0 < 120  # antes: 20 minutos en «Enviar paquete»
        ultimos = rc.leer_registros(salida)
        # 1) Avisos: no se mandó, y el registro trae el texto del recuadro.
        assert ultimos["HUS700010"]["Resultado"] == rc.R_REVISAR
        assert "falta el soporte exigido EPI" in ultimos["HUS700010"]["Detalle"]
        # 2) El XML de otra factura no llegó ni a cargarse.
        assert ultimos["HUS700012"]["Resultado"] == rc.R_REVISAR
        assert "HUS700099" in ultimos["HUS700012"]["Detalle"]
        # 3) La del NIT con dígito y .PDF: corregida en la carpeta, sin la copia, y radicada.
        assert ultimos["HUS700011"]["Resultado"] == rc.R_RADICADA
        assert sorted(os.listdir(c11)) == [f"FEV_{NIT}_HUS700011.pdf"]
        enviados = sorted(x["numero"] for x in estado["intentos"] if x["envio"])
        assert enviados == ["HUS700011"]
        # 4) La opción 8 deja la carpeta como estaba.
        assert rc.main(["--modo", "deshacer", "--salida", str(salida)]) == 0
        assert sorted(os.listdir(c11)) == sorted([f"FEV_{NIT}4_HUS700011.PDF", "HUS700011.pdf"])

    def test_el_clic_que_el_portal_no_oye_no_deja_pegado_al_robot(
        self, tmp_path, replica_v5, monkeypatch
    ):
        chromium = _chromium_para_el_robot()
        url, estado = replica_v5
        from .replica_portal_coosalud import CONFIG

        CONFIG["clic_perdido"] = 1  # el primer clic en «Enviar paquete» no hace nada
        monkeypatch.setattr(rc, "QUIETO_S", 3)
        coo = _coosalud(tmp_path)
        _factura(coo / "KARIN" / "ENV-711-", "HUS700013")
        salida = tmp_path / "salida"
        base = ["--carpeta", str(coo), "--salida", str(salida), "--portal", url, "--sin-cabeza"]
        assert rc.main(["--modo", "piloto", "--si", *base, *chromium]) == 0
        ultimos = rc.leer_registros(salida)
        assert ultimos["HUS700013"]["Resultado"] == rc.R_RADICADA
        assert [x["numero"] for x in estado["intentos"] if x["envio"]] == ["HUS700013"]

    def test_tres_errores_seguidos_espera_sigue_y_los_repite_al_final(
        self, tmp_path, replica_v5, monkeypatch, capsys
    ):
        chromium = _chromium_para_el_robot()
        url, estado = replica_v5
        coo = _coosalud(tmp_path)
        env = coo / "KARIN" / "ENV-712-"
        for fac in ("HUS700020", "HUS700021", "HUS700022", "HUS700023", "HUS700024"):
            _factura(env, fac)
        salida = tmp_path / "salida"
        base = ["--carpeta", str(coo), "--salida", str(salida), "--portal", url, "--sin-cabeza"]
        # Primero un piloto bien, para que la corrida de prueba sea la masiva de la noche.
        assert rc.main(["--modo", "piloto", "--si", "--max", "1", *base, *chromium]) == 0
        original = rc.procesar_paquete
        fallas = []

        def portal_caido(portal, reg, paquete, args, mis=None, reintento=False):
            if len(fallas) < 3:
                fallas.append(paquete[0].numero)
                raise rc.CambioPortal("el portal no contesta (prueba)")
            return original(portal, reg, paquete, args, mis, reintento)

        monkeypatch.setattr(rc, "procesar_paquete", portal_caido)
        monkeypatch.setattr(rc, "PAUSAS_ERRORES_S", (1, 1, 1))
        assert rc.main(["--modo", "masivo", *base, *chromium]) == 0
        salida_txt = capsys.readouterr().out
        assert "Tres errores seguidos" in salida_txt and "RONDA FINAL" in salida_txt
        ultimos = rc.leer_registros(salida)
        for fac in ("HUS700020", "HUS700021", "HUS700022", "HUS700023", "HUS700024"):
            assert ultimos[fac]["Resultado"] == rc.R_RADICADA, (fac, ultimos[fac])
        enviados = [x["numero"] for x in estado["intentos"] if x["envio"]]
        assert sorted(enviados) == sorted(set(enviados))  # ninguna dos veces


CON_AVISOS = [f"HUS70003{i}" for i in range(6)]


@pytest.fixture
def replica_muchos_avisos():
    from .replica_portal_coosalud import ESTADO, arrancar

    srv, url = arrancar(avisos=CON_AVISOS, validacion_s=0.3)
    yield url, ESTADO
    srv.shutdown()
    srv.server_close()


class TestElPilotoNoParaPorLasQueNoSeMandan:
    """11-12-2026, 08:48: el piloto de Yesid paró en la sexta factura sin mandar nada
    (5 con «Avisos de soportes» y 1 con el PDE de otra factura). Tenía tope de 5, y
    ninguna de esas se manda: el piloto sigue hasta la primera que el portal reciba."""

    def test_seis_con_avisos_y_la_septima_se_radica(self, tmp_path, replica_muchos_avisos):
        chromium = _chromium_para_el_robot()
        url, estado = replica_muchos_avisos
        env = _coosalud(tmp_path) / "KARIN" / "ENV-713-"
        for fac in [*CON_AVISOS, "HUS700039"]:  # en ese orden las toma el robot
            _factura(env, fac)
        salida = tmp_path / "salida"
        base = ["--carpeta", str(_coosalud(tmp_path)), "--salida", str(salida)]
        assert (
            rc.main(["--modo", "piloto", "--si", *base, "--portal", url, "--sin-cabeza", *chromium])
            == 0
        )
        ultimos = rc.leer_registros(salida)
        for fac in CON_AVISOS:
            assert ultimos[fac]["Resultado"] == rc.R_REVISAR, (fac, ultimos[fac])
            assert "Avisos de soportes" in ultimos[fac]["Detalle"], fac
        assert ultimos["HUS700039"]["Resultado"] == rc.R_RADICADA
        # Ninguna con avisos llegó a mandarse.
        assert [x["numero"] for x in estado["intentos"] if x["envio"]] == ["HUS700039"]


# ---------------------------------------------------------------------------
# v6: lo que el robot arregla solo (Yesid, 11-12-2026: «me las renombre me las deje
# listas para enviar»). Los nombres son los de la corrida real de esa mañana.
# ---------------------------------------------------------------------------


def _xml_de(fac: str) -> str:
    return (
        f"<AttachedDocument><cbc:ParentDocumentID>{fac}</cbc:ParentDocumentID></AttachedDocument>"
    )


def _factura_pdf(fac: str, cufe: bool = True) -> bytes:
    from .replica_portal_coosalud import pdf_simple

    renglones = ["HOSPITAL UNIVERSITARIO DE SANTANDER", f"FACTURA ELECTRONICA DE VENTA No. {fac}"]
    if cufe:
        renglones.append("CUFE: 4f1a2b3c")
    return pdf_simple(renglones)


class TestV6ArreglaSolo:
    def test_en_la_lista_del_portal_no_hay_dos_prefijos_con_las_mismas_letras(self):
        assert len({"".join(sorted(p)) for p in rc.PREFIJOS}) == len(rc.PREFIJOS)

    def test_prefijo_con_las_letras_en_otro_orden(self):
        assert rc.corregir_nombre(f"OFP_{NIT}_HUS592855.pdf", "HUS592855") == (
            f"OPF_{NIT}_HUS592855.pdf",
            "prefijo OFP -> OPF (las mismas letras en otro orden)",
        )
        assert rc.corregir_nombre(f"PED_{NIT}_HUS601345.pdf", "HUS601345")[0] == (
            f"PDE_{NIT}_HUS601345.pdf"
        )
        nuevo, motivo = rc.corregir_nombre("PED_90000603_HUS601343.pdf", "HUS601343")
        assert nuevo == f"PDE_{NIT}_HUS601343.pdf"
        assert "PED -> PDE" in motivo and "NIT 90000603 -> 900006037" in motivo

    def test_una_letra_distinta_no_se_adivina(self):
        assert rc.corregir_nombre(f"TAB_{NIT}_HUS592253.PDF", "HUS592253") == ("", "")
        assert rc.prefijo_volteado("TAB") == ""

    def test_armar_corrige_los_prefijos_de_la_corrida_real(self, tmp_path):
        env = _coosalud(tmp_path) / "SOFIA" / "ENV-240711-"
        carpeta = _factura(
            env, "HUS601343", extra=(f"OFP_{NIT}_HUS601343.pdf", "PED_90000603_HUS601343.pdf")
        )
        f = rc.armar_factura(carpeta)
        assert f.lista, f.revisar
        cambios = {o.name: nuevo for o, nuevo, _ in f.correcciones}
        assert cambios == {
            f"OFP_{NIT}_HUS601343.pdf": f"OPF_{NIT}_HUS601343.pdf",
            "PED_90000603_HUS601343.pdf": f"PDE_{NIT}_HUS601343.pdf",
        }

    def test_el_pdf_que_es_la_factura_se_tipifica_fev(self, tmp_path):
        """HUS601282.pdf sin FEV_ (corrida del 11-12-2026)."""
        env = _coosalud(tmp_path) / "KARIN" / "ENV-240808-"
        carpeta = _factura(env, "HUS601282", pdfs=("HEV",))
        (carpeta / "HUS601282.pdf").write_bytes(_factura_pdf("HUS601282"))
        f = rc.armar_factura(carpeta)
        assert f.lista, f.revisar
        assert [(o.name, n) for o, n, _ in f.correcciones] == [
            ("HUS601282.pdf", f"FEV_{NIT}_HUS601282.pdf")
        ]
        assert f"FEV_{NIT}_HUS601282.pdf" in [f.nombre_de(p) for p in f.subir]
        assert not f.quitar

    def test_sin_cufe_ni_factura_electronica_no_se_tipifica(self, tmp_path):
        from .replica_portal_coosalud import pdf_simple

        env = _coosalud(tmp_path) / "KARIN" / "ENV-240808-"
        carpeta = _factura(env, "HUS601282", pdfs=("HEV",))
        (carpeta / "HUS601282.pdf").write_bytes(pdf_simple(["Epicrisis del paciente HUS601282"]))
        f = rc.armar_factura(carpeta)
        assert not f.correcciones
        assert any("no dice que sea la factura electronica" in r for r in f.revisar), f.revisar

    def test_la_nota_credito_no_se_toma_por_la_factura(self, tmp_path):
        from .replica_portal_coosalud import pdf_simple

        env = _coosalud(tmp_path) / "KARIN" / "ENV-240808-"
        carpeta = _factura(env, "HUS601282", pdfs=("HEV",))
        (carpeta / "HUS601282.pdf").write_bytes(
            pdf_simple(["NOTA CREDITO ELECTRONICA NC1234", "Factura HUS601282", "CUFE: 4f1a"])
        )
        f = rc.armar_factura(carpeta)
        assert not f.correcciones
        assert any("nota credito o debito" in r for r in f.revisar), f.revisar

    def test_el_escaneado_sigue_en_revisar_y_dice_por_que(self, tmp_path):
        env = _coosalud(tmp_path) / "KARIN" / "ENV-240808-"
        carpeta = _factura(env, "HUS597577", pdfs=())
        (carpeta / "HUS597577.pdf").write_bytes(b"%PDF-1.4 escaneado sin texto")
        f = rc.armar_factura(carpeta)
        assert not f.correcciones and not f.lista
        assert any(
            r.startswith("HUS597577.pdf: solo lleva el numero") and "escaneado" in r
            for r in f.revisar
        ), f.revisar

    def test_numero_cambiado_en_el_nombre_pero_por_dentro_es_esta(self, tmp_path):
        """HUS599093.pdf (y su XML) en la carpeta HUS599053: por dentro son de la HUS599053."""
        env = _coosalud(tmp_path) / "LILIANA" / "ENV-241076"
        carpeta = _factura(env, "HUS599053", pdfs=("HEV",), rips_en=None)
        (carpeta / "HUS599053.xml").unlink()
        (carpeta / "HUS599093.xml").write_text(_xml_de("HUS599053"))
        (carpeta / "HUS599093.pdf").write_bytes(_factura_pdf("HUS599053"))
        f = rc.armar_factura(carpeta)
        assert f.lista, f.revisar
        assert {o.name: n for o, n, _ in f.correcciones} == {
            "HUS599093.pdf": f"FEV_{NIT}_HUS599053.pdf",
            "HUS599093.xml": "HUS599053.xml",
        }
        assert "HUS599053.xml" in [f.nombre_de(p) for p in f.subir]

    def test_si_por_dentro_es_otra_factura_lo_dice_y_no_la_manda(self, tmp_path):
        """HUS597091.pdf en la carpeta HUS597051, y por dentro es la HUS597091."""
        env = _coosalud(tmp_path) / "KARIN" / "ENV-240645-"
        carpeta = _factura(env, "HUS597051", pdfs=("HEV",), rips_en=None)
        (carpeta / "HUS597051.xml").unlink()
        (carpeta / "HUS597091.xml").write_text(_xml_de("HUS597091"))
        (carpeta / "HUS597091.pdf").write_bytes(_factura_pdf("HUS597091"))
        f = rc.armar_factura(carpeta)
        assert not f.lista and not f.correcciones
        texto = " | ".join(f.revisar)
        assert "falta el XML (HUS597051.xml)" in texto
        assert "HUS597091.xml: por dentro es el XML de la factura HUS597091" in texto
        assert "por dentro es la factura HUS597091, no la HUS597051" in texto

    def test_la_factura_con_los_nombres_de_la_dian(self, tmp_path):
        """fv0900006037...pdf y ad0900006037...xml (HUS601641, corrida del 11-12-2026)."""
        env = _coosalud(tmp_path) / "KARIN" / "ENV-241582-"
        carpeta = _factura(env, "HUS601641", pdfs=("HEV",), rips_en=None)
        (carpeta / "HUS601641.xml").unlink()
        (carpeta / "ad09000060370002600635276.xml").write_text(_xml_de("HUS601641"))
        (carpeta / "fv09000060370002600635276.pdf").write_bytes(_factura_pdf("HUS601641"))
        f = rc.armar_factura(carpeta)
        assert f.lista, f.revisar
        assert {o.name: n for o, n, _ in f.correcciones} == {
            "fv09000060370002600635276.pdf": f"FEV_{NIT}_HUS601641.pdf",
            "ad09000060370002600635276.xml": "HUS601641.xml",
        }

    def test_el_xml_de_la_dian_en_la_carpeta_rips_se_usa_sin_renombrarlo(self, tmp_path):
        env = _coosalud(tmp_path) / "KARIN" / "ENV-241583-"
        carpeta = _factura(env, "HUS601700", rips_en="RIPS")
        (env / "RIPS" / "HUS601700.xml").unlink()
        (env / "RIPS" / "ad09000060370002600699999.xml").write_text(_xml_de("HUS601700"))
        (env / "RIPS" / "ad09000060370002600688888.xml").write_text(_xml_de("HUS601701"))
        f = rc.armar_factura(carpeta)
        assert f.lista, f.revisar
        assert not f.correcciones  # lo de la carpeta del ENV no se renombra
        xml = [p for p in f.subir if p.suffix == ".xml"]
        assert [p.name for p in xml] == ["ad09000060370002600699999.xml"]
        assert f.nombre_de(xml[0]) == "HUS601700.xml"

    def test_el_cuv_del_ministerio_con_su_nombre_largo(self, tmp_path):
        import json

        env = _coosalud(tmp_path) / "LILIANA" / "ENV-241076"
        carpeta = _factura(env, "HUS598962", con_cuv=False)
        cuv = {"ResultState": True, "NumFactura": "HUS598962", "CodigoUnicoValidacion": "abc"}
        (env / "RIPS" / "ResultadosMSPS_HUS598962_ID123_A_CUV.json").write_text(json.dumps(cuv))
        otro = dict(cuv, NumFactura="HUS598963")
        (env / "RIPS" / "ResultadosMSPS_HUS598963_ID124_A_CUV.json").write_text(json.dumps(otro))
        f = rc.armar_factura(carpeta)
        assert f.lista, f.revisar
        nombres = {p.name: f.nombre_de(p) for p in f.subir}
        assert nombres["ResultadosMSPS_HUS598962_ID123_A_CUV.json"] == "CUV_HUS598962.json"

    def test_el_rips_con_otro_nombre_se_reconoce_por_dentro(self, tmp_path):
        import json

        env = _coosalud(tmp_path) / "LILIANA" / "ENV-241076"
        carpeta = _factura(env, "HUS598970")
        (env / "RIPS" / "HUS598970.json").unlink()
        rips = {"numDocumentoIdObligado": NIT, "numFactura": "HUS598970", "usuarios": []}
        (env / "RIPS" / "HUS598970_RIPS.json").write_text(json.dumps(rips))
        f = rc.armar_factura(carpeta)
        assert f.lista, f.revisar
        assert "HUS598970.json" in [f.nombre_de(p) for p in f.subir]

    def test_un_cuv_rechazado_y_otro_valido_usa_el_valido(self, tmp_path):
        import json

        env = _coosalud(tmp_path) / "LILIANA" / "ENV-241076"
        carpeta = _factura(env, "HUS598980", con_cuv=False)
        base = {"NumFactura": "HUS598980", "CodigoUnicoValidacion": "x"}
        (env / "RIPS" / "ResultadosMSPS_HUS598980_ID1_R_CUV.json").write_text(
            json.dumps(dict(base, ResultState=False))
        )
        (env / "RIPS" / "ResultadosMSPS_HUS598980_ID2_A_CUV.json").write_text(
            json.dumps(dict(base, ResultState=True))
        )
        f = rc.armar_factura(carpeta)
        assert f.lista, f.revisar
        assert "ResultadosMSPS_HUS598980_ID2_A_CUV.json" in _nombres(f)

    def test_dos_cuv_validos_distintos_no_se_adivinan(self, tmp_path):
        import json

        env = _coosalud(tmp_path) / "LILIANA" / "ENV-241076"
        carpeta = _factura(env, "HUS598981", con_cuv=False)
        for i in (1, 2):
            datos = {"ResultState": True, "NumFactura": "HUS598981", "CodigoUnicoValidacion": i}
            (env / "RIPS" / f"ResultadosMSPS_HUS598981_ID{i}_A_CUV.json").write_text(
                json.dumps(datos)
            )
        f = rc.armar_factura(carpeta)
        assert not f.lista
        assert any("2 archivos distintos" in r and "CUV" in r for r in f.revisar), f.revisar

    def test_el_cuv_en_pdf_sobra_si_esta_el_json(self, tmp_path):
        env = _coosalud(tmp_path) / "SOFIA" / "ENV-240707-"
        carpeta = _factura(env, "HUS600120", extra=(f"CUV_{NIT}_HUS600120.pdf",))
        f = rc.armar_factura(carpeta)
        assert f.lista, f.revisar
        assert [o.name for o, _ in f.quitar] == [f"CUV_{NIT}_HUS600120.pdf"]
        assert f"CUV_{NIT}_HUS600120.pdf" not in _nombres(f)

    def test_el_cuv_en_pdf_sin_el_json_queda_en_revisar(self, tmp_path):
        env = _coosalud(tmp_path) / "SOFIA" / "ENV-240707-"
        carpeta = _factura(env, "HUS600121", con_cuv=False, extra=(f"CUV_{NIT}_HUS600121.pdf",))
        f = rc.armar_factura(carpeta)
        assert not f.quitar
        assert any("el CUV se sube en JSON, no en PDF" in r for r in f.revisar), f.revisar

    def test_la_copia_de_la_fev_con_otro_numero_se_quita_si_es_igual(self, tmp_path):
        env = _coosalud(tmp_path) / "KARIN" / "ENV-240808-"
        carpeta = _factura(env, "HUS594896", pdfs=())
        (carpeta / f"FEV_{NIT}_HUS594896.pdf").write_bytes(b"%PDF-1.4 la factura")
        (carpeta / "HUS594869.pdf").write_bytes(b"%PDF-1.4 la factura")
        f = rc.armar_factura(carpeta)
        assert f.lista, f.revisar
        assert [o.name for o, _ in f.quitar] == ["HUS594869.pdf"]

    def test_corrige_en_el_servidor_y_la_opcion_8_lo_deshace(self, tmp_path):
        env = _coosalud(tmp_path) / "KARIN" / "ENV-241582-"
        carpeta = _factura(env, "HUS601641", pdfs=("HEV",), rips_en=None)
        (carpeta / "HUS601641.xml").unlink()
        (carpeta / "ad09000060370002600635276.xml").write_text(_xml_de("HUS601641"))
        (carpeta / "fv09000060370002600635276.pdf").write_bytes(_factura_pdf("HUS601641"))
        (carpeta / f"OFP_{NIT}_HUS601641.pdf").write_bytes(b"%PDF-1.4 orden")
        (carpeta / f"CUV_{NIT}_HUS601641.pdf").write_bytes(b"%PDF-1.4 cuv impreso")
        antes = sorted(p.name for p in carpeta.iterdir())
        salida = tmp_path / "salida"
        f = rc.armar_factura(carpeta)
        r = rc.aplicar_correcciones(f, salida, "1/1")
        assert (r["renombrados"], r["quitados"], r["fallas"]) == (3, 1, 0)
        nf = rc.armar_factura(carpeta)
        assert nf.lista and not nf.correcciones and not nf.quitar, nf.revisar
        assert sorted(p.name for p in carpeta.iterdir()) == sorted(
            [
                "HUS601641.xml",
                "HUS601641.json",
                "CUV_HUS601641.json",
                f"HEV_{NIT}_HUS601641.pdf",
                f"FEV_{NIT}_HUS601641.pdf",
                f"OPF_{NIT}_HUS601641.pdf",
            ]
        )
        assert rc.deshacer_correcciones(salida) == 0
        assert sorted(p.name for p in carpeta.iterdir()) == antes


# ---------------------------------------------------------------------------
# v6, revisión del 11-12-2026 con la corrida real de las 08:45: lo que quedó en REVISAR
# aunque la v6 lo podía arreglar, y lo que no debe tomarse por la factura.
# ---------------------------------------------------------------------------


def _pdf(*renglones: str) -> bytes:
    from .replica_portal_coosalud import pdf_simple

    return pdf_simple(list(renglones))


class TestV6ConLaFevYaPuesta:
    """HUS599053 (HUS599093.pdf) y HUS601641 (fv0900...pdf) ya tenían su FEV_: la v6 no
    miraba por dentro el PDF de más, y quedaban en REVISAR sin decir por qué."""

    def _carpeta(self, tmp_path, fac: str, extra: str, contenido: bytes) -> Path:
        env = _coosalud(tmp_path) / "LILIANA" / "ENV-241136"
        carpeta = _factura(env, fac, pdfs=("HEV",))
        (carpeta / f"FEV_{NIT}_{fac}.pdf").write_bytes(_factura_pdf(fac))
        (carpeta / extra).write_bytes(contenido)
        return carpeta

    @pytest.mark.parametrize(
        "fac, extra",
        [("HUS599053", "HUS599093.pdf"), ("HUS601641", "fv09000060370002600635276.pdf")],
    )
    def test_la_otra_copia_de_la_factura_se_quita_y_la_opcion_8_la_devuelve(
        self, tmp_path, fac, extra
    ):
        # Otra copia de la misma factura, pero no igual byte a byte (la de la DIAN).
        copia = _pdf("REPRESENTACION GRAFICA", f"FACTURA ELECTRONICA DE VENTA No. {fac}", "CUFE: 9")
        carpeta = self._carpeta(tmp_path, fac, extra, copia)
        f = rc.armar_factura(carpeta)
        assert f.lista, f.revisar
        assert [(o.name, m) for o, m in f.quitar] == [
            (extra, "otra copia de esta factura: ya tiene su FEV_")
        ]
        assert not f.correcciones
        assert extra not in _nombres(f)
        salida = tmp_path / "salida"
        r = rc.aplicar_correcciones(f, salida, "1/1")
        assert (r["renombrados"], r["quitados"], r["fallas"]) == (0, 1, 0)
        assert not (carpeta / extra).exists()
        guardado = salida / rc.NOMBRE_QUITADOS / "LILIANA" / "ENV-241136" / fac / extra
        assert guardado.read_bytes() == copia
        assert rc.deshacer_correcciones(salida) == 0
        assert (carpeta / extra).read_bytes() == copia

    def test_si_por_dentro_es_otra_factura_lo_dice(self, tmp_path):
        carpeta = self._carpeta(tmp_path, "HUS599053", "HUS599093.pdf", _factura_pdf("HUS599093"))
        f = rc.armar_factura(carpeta)
        assert not f.lista and not f.quitar
        assert any(
            r.startswith("HUS599093.pdf: PDF sin tipificar")
            and "por dentro es la factura HUS599093, no la HUS599053" in r
            for r in f.revisar
        ), f.revisar

    def test_si_la_fev_no_se_puede_leer_no_se_quita_nada(self, tmp_path):
        carpeta = self._carpeta(tmp_path, "HUS599053", "HUS599093.pdf", _factura_pdf("HUS599053"))
        (carpeta / f"FEV_{NIT}_HUS599053.pdf").write_bytes(b"%PDF-1.4 escaneada")
        f = rc.armar_factura(carpeta)
        assert not f.lista and not f.quitar
        assert any("no pude confirmar que la FEV_" in r for r in f.revisar), f.revisar

    def test_si_la_copia_esta_escaneada_lo_dice(self, tmp_path):
        carpeta = self._carpeta(tmp_path, "HUS601641", "fv09000060370002600635276.pdf", b"%PDF-1.4")
        f = rc.armar_factura(carpeta)
        assert not f.lista and not f.quitar
        assert any("escaneado" in r for r in f.revisar), f.revisar


class TestV6LoQueNoEsLaFactura:
    def test_el_pdf_que_nombra_varias_facturas_no_se_tipifica(self, tmp_path):
        env = _coosalud(tmp_path) / "KARIN" / "ENV-240808-"
        carpeta = _factura(env, "HUS601282", pdfs=("HEV",))
        (carpeta / "HUS601282.pdf").write_bytes(
            _pdf("RELACION DE ENVIO", "FACTURA ELECTRONICA DE VENTA HUS601282 CUFE 1", "HUS601283")
        )
        f = rc.armar_factura(carpeta)
        assert not f.correcciones and not f.lista
        assert any("nombra tambien otras facturas (HUS601283)" in r for r in f.revisar), f.revisar

    def test_el_cuv_impreso_con_el_numero_por_nombre_no_es_la_factura(self, tmp_path):
        env = _coosalud(tmp_path) / "KARIN" / "ENV-240808-"
        carpeta = _factura(env, "HUS600120", pdfs=("HEV",))
        (carpeta / "HUS600120.pdf").write_bytes(
            _pdf("Codigo Unico de Validacion", "Factura HUS600120", "CUFE: 4f1a")
        )
        f = rc.armar_factura(carpeta)
        assert not f.correcciones and not f.lista
        assert any("parece el CUV del Ministerio" in r for r in f.revisar), f.revisar

    @pytest.mark.parametrize("nota", [{"tipoNota": "NC", "numNota": "NC123"}, {"numNota": "1"}])
    def test_el_rips_de_una_nota_credito_no_es_el_de_la_factura(self, tmp_path, nota):
        import json

        env = _coosalud(tmp_path) / "LILIANA" / "ENV-241588"
        carpeta = _factura(env, "HUS606819")
        (env / "RIPS" / "HUS606819.json").unlink()
        rips = {"numDocumentoIdObligado": NIT, "numFactura": "HUS606819", "usuarios": []}
        (carpeta / "NC_HUS606819.json").write_text(json.dumps({**rips, **nota}))
        f = rc.armar_factura(carpeta)
        assert any(r == "falta el JSON de RIPS (HUS606819.json)" for r in f.revisar), f.revisar
        # El de la factura (con tipoNota y numNota vacíos) sí se reconoce.
        (carpeta / "NC_HUS606819.json").unlink()
        sin_nota = {**rips, "tipoNota": None, "numNota": None}
        (carpeta / "HUS606819_RIPS.json").write_text(json.dumps(sin_nota))
        rc.olvidar_listados()
        assert rc.armar_factura(carpeta).lista

    def test_el_cuv_de_una_nota_no_es_el_de_la_factura(self, tmp_path):
        import json

        env = _coosalud(tmp_path) / "SOFIA" / "ENV-240712-"
        carpeta = _factura(env, "HUS597254", con_cuv=False)
        cuv = {"ResultState": True, "NumFactura": "HUS597254", "NumNota": "NC9"}
        (env / "RIPS" / "ResultadosMSPS_HUS597254_ID9_A_CUV.json").write_text(json.dumps(cuv))
        f = rc.armar_factura(carpeta)
        assert any(r == "falta el CUV (CUV_HUS597254.json)" for r in f.revisar), f.revisar

    @pytest.mark.parametrize(
        "xml",
        [
            # El acuse de la DIAN (ApplicationResponse) nombra la factura en un <ID>.
            "<ApplicationResponse><cbc:ID>12345</cbc:ID><cac:DocumentReference>"
            "<cbc:ID>HUS598654</cbc:ID></cac:DocumentReference></ApplicationResponse>",
            # El AttachedDocument de una nota credito.
            "<AttachedDocument><cbc:ParentDocumentID>HUS598654</cbc:ParentDocumentID>"
            "<![CDATA[<CreditNote xmlns='x'><cbc:ID>NC1</cbc:ID></CreditNote>]]></AttachedDocument>",
        ],
    )
    def test_el_xml_que_no_es_la_factura_no_se_usa(self, tmp_path, xml):
        env = _coosalud(tmp_path) / "SOFIA" / "ENV-240738-"
        carpeta = _factura(env, "HUS598654")
        (env / "RIPS" / "HUS598654.xml").unlink()
        (carpeta / "ar09000060370002600611111.xml").write_text(xml)
        f = rc.armar_factura(carpeta)
        assert any(r == "falta el XML (HUS598654.xml)" for r in f.revisar), f.revisar
        assert not f.correcciones

    def test_el_attached_document_y_el_invoice_si_son_el_xml(self, tmp_path):
        for raiz in ("AttachedDocument", "Invoice"):
            base = tmp_path / raiz
            env = _coosalud(base) / "SOFIA" / "ENV-240738-"
            carpeta = _factura(env, "HUS598654")
            (env / "RIPS" / "HUS598654.xml").unlink()
            (carpeta / "ad09000060370002600611111.xml").write_text(
                f'<?xml version="1.0"?><!-- DIAN --><{raiz} xmlns="x">'
                f"<cbc:ParentDocumentID>HUS598654</cbc:ParentDocumentID></{raiz}>"
            )
            assert rc.armar_factura(carpeta).lista, raiz


# ---------------------------------------------------------------------------
# v7 (11-12-2026): lo que no se mandó no se repite si su carpeta sigue igual, y el
# modo TODO en un solo comando. Yesid: «que no se detenga [...] apenas termina vuelva
# otra vez a leer todo hasta que ya todo salga okay».
# ---------------------------------------------------------------------------

AVISO = (
    "NO se envio: el portal mostro Avisos de soportes y pedia confirmar para mandarla asi."
    " NO se mando. Avisos: Factura HUS700090: falta el soporte exigido EPI"
)


def _otra_vez(carpeta: Path) -> rc.Factura:
    """La factura como la arma la corrida siguiente: con lo que hay hoy en la carpeta."""
    rc.olvidar_listados()
    return rc.armar_factura(carpeta, False)


def _args_resumen(**cambios) -> argparse.Namespace:
    return argparse.Namespace(
        **{"reintentar_rechazadas": False, "reintentar_revisar": False, **cambios}
    )


class TestV7LaCarpetaSigueIgual:
    def _armar(self, tmp_path):
        env = _coosalud(tmp_path) / "KARIN" / "ENV-740-"
        carpeta = _factura(env, "HUS700090", extra=(f"PDE_{NIT}_HUS700090.pdf",))
        salida = tmp_path / "salida"
        salida.mkdir()
        return env, carpeta, salida

    def test_la_huella_cambia_con_cualquier_cambio_de_la_carpeta(self, tmp_path):
        env, carpeta, _ = self._armar(tmp_path)
        f = _otra_vez(carpeta)
        assert f.lista, f.revisar
        vistas = [rc.huella_paquete(f)]
        assert vistas[0] and rc.huella_paquete(_otra_vez(carpeta)) == vistas[0]

        nuevo = carpeta / f"EPI_{NIT}_HUS700090_CC_1000000.pdf"
        nuevo.write_bytes(b"%PDF-1.4 epi")  # el equipo pone un soporte
        vistas.append(rc.huella_paquete(_otra_vez(carpeta)))
        nuevo.write_bytes(b"%PDF-1.4 epi corregida")  # lo reemplaza por otro
        vistas.append(rc.huella_paquete(_otra_vez(carpeta)))
        nuevo.rename(carpeta / f"HEV_{NIT}_HUS700090.pdf")  # le cambia el nombre
        vistas.append(rc.huella_paquete(_otra_vez(carpeta)))
        xml = env / "RIPS" / "HUS700090.xml"  # el XML de la carpeta RIPS, del mismo tamano
        st = xml.stat()
        os.utime(xml, ns=(st.st_atime_ns, st.st_mtime_ns + 10**9))
        vistas.append(rc.huella_paquete(_otra_vez(carpeta)))
        (carpeta / f"HEV_{NIT}_HUS700090.pdf").unlink()  # y lo quita
        vistas.append(rc.huella_paquete(_otra_vez(carpeta)))
        assert len(set(vistas)) == len(vistas), vistas

    def test_sin_la_carpeta_no_hay_huella(self, tmp_path):
        _, carpeta, _ = self._armar(tmp_path)
        f = _otra_vez(carpeta)
        for p in carpeta.iterdir():
            p.unlink()
        carpeta.rmdir()
        assert rc.huella_paquete(f) == ""

    def test_no_se_vuelve_a_intentar_mientras_la_carpeta_siga_igual(self, tmp_path):
        _, carpeta, salida = self._armar(tmp_path)
        f = _otra_vez(carpeta)
        reg = rc.Registro(salida, "1/2", "todo")
        reg.anotar(f, rc.R_REVISAR, detalle=AVISO, subidos=f.subir)
        reg.anotar_huella(f, rc.huella_paquete(f))
        assert (salida / "HUELLAS_DE_REVISAR_ventana1de2.csv").exists()

        # La corrida siguiente lee el registro y las huellas de todas las ventanas.
        reg2 = rc.Registro(salida, "1/1", "piloto")
        assert rc.sin_cambios(_otra_vez(carpeta), reg2)
        grupos = rc.resumen_local([_otra_vez(carpeta)], reg2, _args_resumen())
        assert [x.numero for x in grupos["sin_cambio"]] == ["HUS700090"]
        assert not grupos["enviar"]
        assert rc.lo_que_falta(grupos) == {"enviar": 0, "acuse": 0, "equipo": 0, "sin_cambio": 1}
        # Con --reintentar-revisar se intenta igual.
        grupos = rc.resumen_local(
            [_otra_vez(carpeta)], reg2, _args_resumen(reintentar_revisar=True)
        )
        assert [x.numero for x in grupos["enviar"]] == ["HUS700090"]

        # El equipo pone el soporte que pedia el aviso: se manda sola otra vez.
        (carpeta / f"EPI_{NIT}_HUS700090_CC_1000000.pdf").write_bytes(b"%PDF-1.4 epi")
        assert not rc.sin_cambios(_otra_vez(carpeta), reg2)

    def test_solo_cuenta_lo_que_no_se_mando_por_un_problema(self, tmp_path):
        _, carpeta, salida = self._armar(tmp_path)
        f = _otra_vez(carpeta)
        reg = rc.Registro(salida, "1/1", "piloto")
        huella = rc.huella_paquete(f)
        # El portal no la vio lista: eso puede ser del portal, y se intenta otra vez.
        reg.anotar(f, rc.R_REVISAR, detalle="el portal no la vio lista: faltan archivos")
        reg.anotar_huella(f, huella)
        assert not rc.sin_cambios(f, reg)
        # Un error no es un problema de la carpeta.
        reg.anotar(f, rc.R_ERROR, detalle="NO se envio: el portal dijo que no salio nada")
        assert not rc.sin_cambios(f, reg)
        # Una huella de antes del renglon no cuenta: es de otra vez que no se mando.
        reg.anotar(f, rc.R_REVISAR, detalle="NO se envio: el XML trae por dentro la factura HUS1")
        reg.huellas[f.numero] = ("01-01-2026 08:00:00", huella)
        assert not rc.sin_cambios(f, reg)

    def test_los_avisos_de_antes_de_la_v7_no_tienen_huella(self, tmp_path):
        """La corrida del 11-12-2026 dejo 574 intentos con avisos sin huella: cuentan si se
        subieron los mismos archivos y ninguno se puso o cambio despues."""
        _, carpeta, salida = self._armar(tmp_path)
        f = _otra_vez(carpeta)
        reg = rc.Registro(salida, "1/1", "piloto")
        subidos = f"{len(f.subir)}: " + " | ".join(f.nombre_de(p) for p in f.subir)

        def renglon(minutos: int, archivos: str = subidos, detalle: str = AVISO) -> dict:
            cuando = dt.datetime.now() + dt.timedelta(minutes=minutos)
            return {
                "Fecha_hora": cuando.strftime("%d-%m-%Y %H:%M:%S"),
                "Factura": f.numero,
                "Resultado": rc.R_REVISAR,
                "Detalle": detalle,
                "Archivos_subidos": archivos,
            }

        reg.ultimos[f.numero] = renglon(5)  # el intento fue despues de poner los archivos
        assert rc.sin_cambios(f, reg)
        reg.ultimos[f.numero] = renglon(5, archivos="1: FEV_900006037_HUS700090.pdf")
        assert not rc.sin_cambios(f, reg)  # se subieron otros archivos
        reg.ultimos[f.numero] = renglon(-10)
        assert not rc.sin_cambios(f, reg)  # alguien puso o cambio un archivo despues
        reg.ultimos[f.numero] = renglon(5, detalle="NO se envio: el XML es de la factura HUS1")
        assert not rc.sin_cambios(f, reg)  # sin huella, el problema de contenido va una vez mas


class _Proceso:
    """Lo que devuelve abrir_ventana: poll() es None mientras la ventana sigue abierta."""

    def __init__(self) -> None:
        self.codigo = None

    def poll(self):
        return self.codigo


class _PortalQueEspera:
    def __init__(self, al_esperar) -> None:
        self.pausas = 0
        self.idas: list[str] = []
        self.al_esperar = al_esperar

    def cerrado(self) -> bool:
        return False

    def ir(self, ruta: str, esperar=None) -> None:
        self.idas.append(ruta)

    def _pausa(self, segundos: float) -> None:
        self.pausas += 1
        if self.pausas == 2:
            self.al_esperar()


class TestV7Ventanas:
    def _args(self, tmp_path, **cambios) -> argparse.Namespace:
        valores = {
            "carpeta": str(tmp_path / "COOSALUD"),
            "salida": str(tmp_path / "salida"),
            "portal": "https://portal.de.prueba",
            "factura_prueba": "HUS587764",
            "acuses": "",
            "espera": None,
            "navegador": None,
            "chromium_ruta": "",
            "por_env": False,
            "sin_corregir": False,
            "sin_revisar_portal": False,
            "enviar_sin_tipificar": False,
            "reintentar_rechazadas": False,
            "reintentar_revisar": False,
            "sin_cabeza": False,
            "si": False,
        }
        valores.update(cambios)
        return argparse.Namespace(**valores)

    @pytest.mark.parametrize(
        "facturas, ventanas",
        [(0, 1), (1, 1), (30, 1), (31, 2), (60, 2), (61, 3), (90, 3), (91, 4), (900, 4)],
    )
    def test_una_ventana_por_cada_30_facturas(self, facturas, ventanas):
        assert rc.ventanas_para(facturas) == ventanas

    def test_la_ventana_que_abre_el_modo_todo_arranca_sola_como_masivo(self, tmp_path, monkeypatch):
        args = self._args(
            tmp_path, si=True, espera=20, chromium_ruta="/x/chrome", reintentar_revisar=True
        )
        cmd = rc.comando_hija(args, 3, 4)
        assert cmd[0] == sys.executable and Path(cmd[1]).name == "radicar_coosalud_portal.py"
        vistos = []

        def correr_falso(a):
            vistos.append(a)
            assert rc.leer_estado(Path(a.salida), 3, 4)[0] == "ARRANCANDO"
            return 0

        monkeypatch.setattr(rc, "correr", correr_falso)
        assert rc.main(cmd[2:]) == 0
        a = vistos[0]
        assert (a.modo, a.hija, a.parte, a.partes) == ("masivo", True, 3, 4)
        assert (a.carpeta, a.salida, a.portal) == (args.carpeta, args.salida, args.portal)
        assert a.si and a.reintentar_revisar and a.espera == 20
        assert a.chromium_ruta == "/x/chrome" and not a.por_env
        estado = rc.leer_estado(tmp_path / "salida", 3, 4)
        assert estado[0] == "TERMINO" and estado[-1] == str(os.getpid())

        def correr_que_se_cae(a):
            raise RuntimeError("se cayo el portal")

        monkeypatch.setattr(rc, "correr", correr_que_se_cae)
        assert rc.main(cmd[2:]) == 1
        assert rc.leer_estado(tmp_path / "salida", 3, 4)[0] == "SE DETUVO"

    def test_abre_las_ventanas_de_a_una(self, tmp_path, monkeypatch):
        """Una ventana no se abre hasta que la anterior entro al portal: asi no llegan
        varios codigos al correo a la vez. Si en 25 minutos no entra, abre la siguiente."""
        salida = tmp_path / "salida"
        abiertas: dict[int, _Proceso] = {}

        def abrir(cmd, parte):
            assert cmd[cmd.index("--parte") + 1] == str(parte)
            assert cmd[cmd.index("--partes") + 1] == "4"
            abiertas[parte] = _Proceso()
            return abiertas[parte]

        monkeypatch.setattr(rc, "abrir_ventana", abrir)
        orq = rc.Orquestador(self._args(tmp_path), salida)
        orq.arrancar(4)
        assert list(abiertas) == [2]
        orq.revisar()
        assert list(abiertas) == [2]  # la 2 todavia no entra al portal
        rc.escribir_estado(salida, 2, 4, "ADENTRO")
        orq.revisar()
        assert list(abiertas) == [2, 3]
        orq.abierta[3] -= rc.ESPERA_VENTANA_S + 1  # la 3 lleva 25 minutos sin entrar
        orq.revisar()
        assert list(abiertas) == [2, 3, 4]
        assert orq.faltan() == [2, 3, 4]
        rc.escribir_estado(salida, 2, 4, "TRABAJANDO", 4, 10)
        assert "ventana 2: TRABAJANDO 4 de 10" in orq.como_van()
        rc.escribir_estado(salida, 2, 4, "TERMINO")
        rc.escribir_estado(salida, 4, 4, "SE DETUVO")
        abiertas[3].codigo = 1  # la 3 se cerro sin decir como le fue
        assert orq.faltan() == []
        assert orq.como_van() == "ventana 2: TERMINO; ventana 3: CERRADA; ventana 4: SE DETUVO"

    def test_si_una_ventana_no_abre_sigue_con_la_siguiente(self, tmp_path, monkeypatch):
        salida = tmp_path / "salida"
        abiertas = []

        def abrir(cmd, parte):
            if parte == 2:
                raise OSError("sin permiso")
            abiertas.append(parte)
            return _Proceso()

        monkeypatch.setattr(rc, "abrir_ventana", abrir)
        orq = rc.Orquestador(self._args(tmp_path), salida)
        orq.arrancar(3)
        assert abiertas == [3]
        assert rc.leer_estado(salida, 2, 3)[0] == "NO SE ABRIO"
        assert orq.faltan() == [3]

    def test_espera_a_las_otras_sin_que_se_caiga_la_sesion(self, tmp_path, monkeypatch):
        salida = tmp_path / "salida"
        monkeypatch.setattr(rc, "abrir_ventana", lambda cmd, parte: _Proceso())
        monkeypatch.setattr(rc, "SESION_VIVA_S", 0)
        orq = rc.Orquestador(self._args(tmp_path), salida)
        orq.arrancar(2)
        portal = _PortalQueEspera(lambda: rc.escribir_estado(salida, 2, 2, "TERMINO"))
        orq.esperar(portal)
        assert portal.pausas == 2 and "/tablero" in portal.idas

    def test_el_zip_lleva_lo_que_claude_necesita(self, tmp_path):
        salida = tmp_path / "salida"
        salida.mkdir()
        van = [
            "REGISTRO_RADICACION.csv",
            "REGISTRO_RADICACION_ventana2de2.csv",
            "CORRECCIONES_EN_PRIME.csv",
            "HUELLAS_DE_REVISAR_ventana2de2.csv",
            rc.ARCHIVO_NOTAS,
            "MIS_FACTURAS_11122026_1010.xlsx",
        ]
        for nombre in [*van, "MIS_FACTURAS_11122026_0800.xlsx", "otra_cosa.txt"]:
            (salida / nombre).write_text("x")
        hace_rato = time.time() - 3600
        os.utime(salida / "MIS_FACTURAS_11122026_0800.xlsx", (hace_rato, hace_rato))
        revisar = salida / "REVISAR_COOSALUD_11122026_1015.xlsx"
        revisar.write_text("x")
        destino = rc.armar_zip(salida, revisar)
        assert destino == salida / rc.NOMBRE_ZIP
        with zipfile.ZipFile(destino) as z:
            assert sorted(z.namelist()) == sorted([*van, revisar.name])
        assert not list(salida.glob("*.parcial"))


@pytest.fixture
def replica_v7():
    from .replica_portal_coosalud import CONFIG, ESTADO, arrancar

    srv, url = arrancar(avisos=["HUS700061", "HUS700081"], validacion_s=0.3)
    yield url, ESTADO, CONFIG
    srv.shutdown()
    srv.server_close()


def _anotar_cargues(monkeypatch) -> list[str]:
    """Las facturas que el robot pone en el portal (Cargar paquete), en orden."""
    cargadas: list[str] = []
    original = rc.Portal.cargar

    def cargar(self, facturas):
        cargadas.extend(f.numero for f in facturas)
        return original(self, facturas)

    monkeypatch.setattr(rc.Portal, "cargar", cargar)
    return cargadas


def _enviadas(estado) -> list[str]:
    return [x["numero"] for x in estado["intentos"] if x["envio"]]


class TestV7ContraLaReplica:
    def test_la_que_tuvo_avisos_no_se_intenta_otra_vez_si_su_carpeta_sigue_igual(
        self, tmp_path, replica_v7, monkeypatch, capsys
    ):
        chromium = _chromium_para_el_robot()
        url, estado, config = replica_v7
        env = _coosalud(tmp_path) / "KARIN" / "ENV-741-"
        _factura(env, "HUS700080")
        _factura(env, "HUS700081")  # el portal le pone avisos
        salida = tmp_path / "salida"
        base = [
            "--carpeta",
            str(_coosalud(tmp_path)),
            "--salida",
            str(salida),
            "--portal",
            url,
            "--sin-cabeza",
            *chromium,
        ]
        assert rc.main(["--modo", "piloto", "--si", *base]) == 0
        assert rc.leer_registros(salida)["HUS700081"]["Resultado"] == rc.R_REVISAR
        assert "HUS700081" in rc.leer_huellas(salida)

        # Otra corrida: no hay nada que mandar, ni se abre el portal.
        cargadas = _anotar_cargues(monkeypatch)
        capsys.readouterr()
        assert rc.main(["--modo", "piloto", "--si", *base]) == 0
        texto = capsys.readouterr().out
        assert "no abro el portal" in texto and "su carpeta sigue igual:       1" in texto
        assert cargadas == []

        # Con --reintentar-revisar se intenta, y el portal la vuelve a parar.
        assert rc.main(["--modo", "piloto", "--si", "--reintentar-revisar", *base]) == 0
        assert cargadas == ["HUS700081"]

        # El equipo pone el soporte que pedia el aviso: va sola en la corrida siguiente.
        (env / "IMG" / "HUS700081" / f"EPI_{NIT}_HUS700081_CC_1000000.pdf").write_bytes(
            b"%PDF-1.4 epi"
        )
        config["avisos"].discard("HUS700081")
        assert rc.main(["--modo", "piloto", "--si", *base]) == 0
        assert cargadas == ["HUS700081", "HUS700081"]
        assert rc.leer_registros(salida)["HUS700081"]["Resultado"] == rc.R_RADICADA
        assert sorted(_enviadas(estado)) == ["HUS700080", "HUS700081"]

    def test_todo_vuelve_a_leer_las_carpetas_hasta_que_no_queda_nada(
        self, tmp_path, replica_v7, monkeypatch, capsys
    ):
        """Una sola ventana (pocas facturas). La vuelta 1 radica la que esta lista y deja
        dos para el equipo; entre vuelta y vuelta el equipo las corrige, y el robot las
        manda solo, sin volver a intentar la que sigue igual."""
        chromium = _chromium_para_el_robot()
        url, estado, config = replica_v7
        coo = _coosalud(tmp_path)
        env = coo / "KARIN" / "ENV-742-"
        _factura(env, "HUS700060")
        _factura(env, "HUS700061")  # el portal le pone avisos
        _factura(env, "HUS700062", con_cuv=False)  # le falta el CUV
        salida = tmp_path / "salida"
        cargadas = _anotar_cargues(monkeypatch)
        esperas: list[float] = []

        def el_equipo_corrige(portal, segundos):
            esperas.append(segundos)
            if len(esperas) == 1:  # pone el CUV que faltaba
                (env / "RIPS" / "CUV_HUS700062.json").write_text("{}")
            elif len(esperas) == 2:  # y despues el soporte que pedia el aviso
                (env / "IMG" / "HUS700061" / f"EPI_{NIT}_HUS700061_CC_1000000.pdf").write_bytes(
                    b"%PDF-1.4 epi"
                )
                config["avisos"].discard("HUS700061")

        monkeypatch.setattr(rc, "esperar_vuelta", el_equipo_corrige)
        argumentos = ["--modo", "todo", "--si", "--vueltas", "6", "--carpeta", str(coo)]
        argumentos += ["--salida", str(salida), "--portal", url, "--sin-cabeza", *chromium]
        assert rc.main(argumentos) == 0
        texto = capsys.readouterr().out

        assert "VUELTA 3" in texto and "VUELTA 4" not in texto and "TODO LISTO" in texto
        assert esperas == [rc.VUELTA_CON_CAMBIOS_S, rc.VUELTA_CON_CAMBIOS_S]
        # La del aviso se intento en la vuelta 1 y en la 3, no en la 2 (seguia igual).
        assert cargadas == ["HUS700060", "HUS700061", "HUS700062", "HUS700061"]
        ultimos = rc.leer_registros(salida)
        for fac in ("HUS700060", "HUS700061", "HUS700062"):
            assert ultimos[fac]["Resultado"] == rc.R_RADICADA, (fac, ultimos[fac])
            assert ultimos[fac]["Modo"] == "todo", fac
            assert (env / f"Acuse_{fac}.pdf").exists(), fac  # copiado a su ENV
        assert sorted(_enviadas(estado)) == ["HUS700060", "HUS700061", "HUS700062"]
        assert list(salida.glob("REVISAR_COOSALUD_*.xlsx"))
        with zipfile.ZipFile(salida / rc.NOMBRE_ZIP) as z:
            assert "REGISTRO_RADICACION.csv" in z.namelist()
        assert "RESUMEN DEL DIA" in texto


@pytest.fixture
def replica_rechaza():
    from .replica_portal_coosalud import ESTADO, arrancar

    srv, url = arrancar(rechazar=["HUS700073"], validacion_s=0.3)
    yield url, ESTADO
    srv.shutdown()
    srv.server_close()


class TestV7DosVentanas:
    def test_la_ventana_1_hace_el_piloto_abre_la_2_y_espera_a_que_termine(
        self, tmp_path, replica_rechaza, monkeypatch, capsys
    ):
        """Con un robot de verdad en la otra ventana (otro proceso, como en el PC)."""
        chromium = _chromium_para_el_robot()
        url, estado = replica_rechaza
        coo = _coosalud(tmp_path)
        env1 = coo / "KARIN" / "ENV-721-"  # la trabaja la ventana 1 de 2
        env2 = coo / "KARIN" / "ENV-720-"  # la trabaja la ventana 2 de 2
        assert (rc.ventana_de(env1, 2), rc.ventana_de(env2, 2)) == (1, 2)
        for env, facs in ((env1, ("HUS700070", "HUS700071")), (env2, ("HUS700072", "HUS700073"))):
            for fac in facs:
                _factura(env, fac)
        salida = tmp_path / "salida"
        procesos = []
        original_abrir = rc.abrir_ventana

        def abrir(cmd, parte):
            procesos.append(original_abrir(cmd, parte))
            return procesos[-1]

        monkeypatch.setattr(rc, "abrir_ventana", abrir)
        inicio = time.time()
        original_estado = rc.Orquestador.estado

        def estado_con_tope(self, k):
            if time.time() - inicio > 240:  # para que la prueba no se quede esperando
                for p in self.hijas.values():
                    p.kill()
            return original_estado(self, k)

        monkeypatch.setattr(rc.Orquestador, "estado", estado_con_tope)
        argumentos = ["--modo", "todo", "--ventanas", "2", "--vueltas", "3", "--si"]
        argumentos += ["--carpeta", str(coo), "--salida", str(salida), "--portal", url]
        try:
            assert rc.main([*argumentos, "--sin-cabeza", *chromium]) == 0
        finally:
            for p in procesos:
                if p.poll() is None:
                    p.kill()
                p.wait(30)
        texto = capsys.readouterr().out
        hija = (salida / "VENTANAS" / "ventana_2.txt").read_text(errors="replace")

        assert len(procesos) == 1 and "ABRI LA VENTANA 2 DE 2" in texto
        assert rc.leer_estado(salida, 2, 2)[0] == "TERMINO", hija
        assert "TODO LISTO" in texto, texto[-3000:]
        ultimos = rc.leer_registros(salida)
        for fac in ("HUS700070", "HUS700071", "HUS700072"):
            assert ultimos[fac]["Resultado"] == rc.R_RADICADA, (fac, ultimos[fac], hija)
        assert ultimos["HUS700073"]["Resultado"] == rc.R_RECHAZADA, hija
        # El piloto lo hizo la ventana 1, y la 2 mando lo de su ENV sin otro piloto.
        assert ultimos["HUS700072"]["Ventana"] == "1/2"
        assert ultimos["HUS700073"]["Ventana"] == "2/2"
        assert "piloto de 1 factura (G-31)" not in hija
        enviadas = _enviadas(estado)
        assert sorted(enviadas) == ["HUS700070", "HUS700071", "HUS700072", "HUS700073"]
        assert (env1 / "Acuse_HUS700070.pdf").exists() and (env2 / "Acuse_HUS700072.pdf").exists()
        with zipfile.ZipFile(salida / rc.NOMBRE_ZIP) as z:
            assert {
                "REGISTRO_RADICACION_ventana1de2.csv",
                "REGISTRO_RADICACION_ventana2de2.csv",
            } <= set(z.namelist())
        from openpyxl import load_workbook

        revisar = max(salida.glob("REVISAR_COOSALUD_*.xlsx"), key=lambda p: p.stat().st_mtime)
        filas = list(load_workbook(revisar)["TODAS"].iter_rows(values_only=True))[1:]
        assert [(x[2], x[3]) for x in filas] == [("HUS700073", "RECHAZADA POR EL PORTAL")]


# ---------------------------------------------------------------------------
# v9 (15-12-2026): la lista de sedes de «Cargar paquete». Ese día el portal puso
# en «Sede (código de habilitación)» las dos sedes del HUS, sin ninguna escogida, y
# el robot fallaba en 2 segundos con «no veo la sede 680010079201» (piloto de Yesid,
# LORENA ENV-240996: entró HUS594401 y fallaron HUS594408, HUS594432 y HUS594982).
# ---------------------------------------------------------------------------


def _rips(*codigos: str, fac: str = "HUS1") -> dict:
    """Un RIPS con un servicio por cada codPrestador (van dentro de cada servicio)."""
    return {
        "numDocumentoIdObligado": NIT,
        "numFactura": fac,
        "usuarios": [
            {
                "servicios": {
                    "consultas": [{"codPrestador": c, "codConsulta": "890201"} for c in codigos],
                    "medicamentos": [{"codPrestador": c} for c in codigos[:1]],
                }
            }
        ],
    }


def _con_sede(env: Path, fac: str, *codigos: str) -> Path:
    """Una factura cuyo RIPS trae esos codPrestador."""
    import json

    carpeta = _factura(env, fac)
    (env / "RIPS" / f"{fac}.json").write_text(json.dumps(_rips(*codigos, fac=fac)))
    return carpeta


class TestSedeDelRips:
    def test_lee_el_codprestador_de_cada_servicio(self):
        assert rc.sedes_del_rips(_rips("680010079201", "680010079201")) == {"680010079201"}
        assert rc.sedes_del_rips({"usuarios": []}) == set()
        assert rc.sedes_del_rips([{"CodPrestador": " 68001-0079203 "}]) == {"680010079203"}

    def test_una_sede_la_de_siempre_otra_del_portal_dos_o_una_que_no_esta(self):
        assert rc.sede_del_rips(_rips("680010079201"), "HUS1.json") == ("680010079201", "", "")
        # Sin codPrestador: la de siempre (así se radicó todo hasta el 15-12-2026).
        assert rc.sede_del_rips({}, "HUS1.json") == (rc.SEDE, "", "")
        sede, problema, nota = rc.sede_del_rips(_rips("680010079203"), "HUS1.json")
        assert (sede, problema) == ("680010079203", "")
        assert "Unidad Ambulatoria de Rehabilitacion" in nota
        # Dos sedes, o una que el portal no ofrece: no se adivina.
        sede, problema, nota = rc.sede_del_rips(_rips("680010079201", "680010079203"), "HUS1.json")
        assert (sede, nota) == ("", "")
        assert "trae servicios de 2 sedes (680010079201, 680010079203)" in problema
        sede, problema, _ = rc.sede_del_rips(_rips("680010079299"), "HUS1.json")
        assert sede == ""
        assert "es de la sede 680010079299, y el portal solo ofrece" in problema

    def test_revisar_contenido_deja_la_sede_y_lleva_a_revisar_la_que_no_se_puede(self, tmp_path):
        coo = _coosalud(tmp_path)
        env = coo / "KARIN" / "ENV-900-"
        # Las tres carpetas primero: el robot guarda el listado de cada carpeta una vez.
        c1 = _con_sede(env, "HUS900001", "680010079203")
        c2 = _con_sede(env, "HUS900002", "680010079201", "680010079203")
        c3 = _factura(env, "HUS900003")  # el RIPS de las pruebas: {}
        f1 = rc.armar_factura(c1)
        problemas, notas = rc.revisar_contenido(f1, pdfs=False)
        assert (problemas, f1.sede) == ([], "680010079203")
        assert any("680010079203" in n for n in notas)
        f2 = rc.armar_factura(c2)
        problemas, _ = rc.revisar_contenido(f2, pdfs=False)
        assert f2.sede == "" and "2 sedes" in problemas[0]
        f3 = rc.armar_factura(c3)
        assert rc.revisar_contenido(f3, pdfs=False)[0] == []
        assert f3.sede == rc.SEDE

    def test_los_dos_informes_entienden_los_mensajes_nuevos(self):
        import informe_errores_coosalud as ie
        import lista_revisar_coosalud as lr

        dos = rc.sede_del_rips(_rips("680010079201", "680010079203"), "HUS1.json")[1]
        otra = rc.sede_del_rips(_rips("680010079299"), "HUS1.json")[1]
        for problema, tipo in (
            (dos, "RIPS con servicios de dos sedes (el portal pide una)"),
            (otra, "RIPS de una sede que el portal no ofrece"),
            ("no veo la sede 680010079201 en Cargar paquete: no la pude escoger", None),
            ("antes de enviar, la sede escogida era la 680010079203 y no la 680010079201", None),
        ):
            regla = next((r for r in ie.REGLAS if r[0].search(problema)), None)
            assert regla is not None, problema
            if tipo:
                assert regla[2] == tipo
        assert "no adivina la sede" in lr.que_hacer("HUS1", [dos])
        assert "Unidad Ambulatoria de Rehabilitación" in lr.que_hacer("HUS1", [otra])

    @pytest.mark.parametrize(
        "texto, sede",
        [
            # El panel Envío del portal (11-12 y 15-12-2026).
            (
                "Envío\nSede\n680010079201 · HOSPITAL UNIVERSITARIO DE SANTANDER · Bucaramanga",
                "680010079201",
            ),
            ("Envío\nSede\t680010079203 · Unidad Ambulatoria de Rehabilitación", "680010079203"),
            ("Envío\nSede 680010079201 · HOSPITAL UNIVERSITARIO DE SANTANDER", "680010079201"),
            # Sin escoger: la lista abierta también muestra los códigos, y eso no cuenta.
            (
                "Sede (código de habilitación)\nElige la sede\n680010079201 · HOSPITAL\n"
                "680010079203 · Unidad\nEnvío\nFacturas para enviar 0",
                "",
            ),
        ],
    )
    def test_la_sede_escogida_se_lee_en_el_panel_envio(self, texto, sede):
        m = rc.RE_SEDE_ELEGIDA.search(texto)
        assert (m.group(1) if m else "") == sede


@pytest.fixture
def replica_sedes():
    from .replica_portal_coosalud import ESTADO, arrancar

    srv, url = arrancar(validacion_s=0.3, sede_ui="lista", sede_tarde_ms=1500)
    yield url, ESTADO
    srv.shutdown()
    srv.server_close()


class TestV9LaListaDeSedes:
    def _correr(self, tmp_path, url, *extra):
        salida = tmp_path / "salida"
        base = [
            "--carpeta",
            str(_coosalud(tmp_path)),
            "--salida",
            str(salida),
            "--portal",
            url,
            "--sin-cabeza",
        ]
        assert rc.main(["--modo", "piloto", "--si", *base, *extra]) == 0
        return rc.leer_registros(salida)

    def test_escoge_la_sede_de_cada_factura_en_la_lista_y_radica(self, tmp_path, replica_sedes):
        chromium = _chromium_para_el_robot()
        url, estado = replica_sedes
        env = _coosalud(tmp_path) / "LORENA" / "ENV-240996"
        _factura(env, "HUS594408")  # RIPS sin codPrestador: la 680010079201 de siempre
        _con_sede(env, "HUS594432", "680010079201")
        _con_sede(env, "HUS594982", "680010079203")  # la Unidad Ambulatoria
        ultimos = self._correr(tmp_path, url, *chromium)
        for fac in ("HUS594408", "HUS594432", "HUS594982"):
            assert ultimos[fac]["Resultado"] == rc.R_RADICADA, ultimos[fac]
        sedes = {
            it["numero"]: estado["envios"][it["envio"]]["sede"]
            for it in estado["intentos"]
            if it["envio"]
        }
        assert sedes == {
            "HUS594408": "680010079201",
            "HUS594432": "680010079201",
            "HUS594982": "680010079203",
        }

    def test_la_lista_hecha_con_select_tambien(self, tmp_path, replica_sedes):
        chromium = _chromium_para_el_robot()
        url, estado = replica_sedes
        from .replica_portal_coosalud import CONFIG

        CONFIG["sede_ui"] = "select"
        _con_sede(_coosalud(tmp_path) / "LORENA" / "ENV-240997", "HUS594995", "680010079201")
        ultimos = self._correr(tmp_path, url, *chromium)
        assert ultimos["HUS594995"]["Resultado"] == rc.R_RADICADA
        envio = next(it["envio"] for it in estado["intentos"] if it["envio"])
        assert estado["envios"][envio]["sede"] == "680010079201"

    def test_si_la_lista_no_trae_la_sede_no_manda_nada_y_dice_que_vio(
        self, tmp_path, replica_sedes, monkeypatch
    ):
        chromium = _chromium_para_el_robot()
        url, estado = replica_sedes
        from .replica_portal_coosalud import CONFIG

        CONFIG["sedes"] = [["680010079203", "Unidad Ambulatoria de Rehabilitación"]]
        monkeypatch.setattr(rc, "ESPERA_SEDE_S", 8)  # la lista sale a los 1,5 s
        _factura(_coosalud(tmp_path) / "LORENA" / "ENV-240998", "HUS595453")
        ultimos = self._correr(tmp_path, url, *chromium)
        fila = ultimos["HUS595453"]
        assert fila["Resultado"] == rc.R_ERROR
        assert "no veo la sede 680010079201" in fila["Detalle"]
        assert "la lista solo trae 680010079203" in fila["Detalle"]
        assert not [x for x in estado["intentos"] if x["envio"]]
