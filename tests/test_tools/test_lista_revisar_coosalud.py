"""Pruebas del Excel de facturas COOSALUD por corregir (tools/lista_revisar_coosalud.py).

Lo pidió Yesid el 10-12-2026, para mandarle al equipo las facturas que el robot
de radicación deja en REVISAR. Lo que se cuida:
- que salgan las que el robot hoy no enviaría, con qué hay que hacer;
- que NO salga una factura ya corregida aunque el registro conserve su renglón
  REVISAR viejo (en la primera corrida real, 450 de las 673 se arreglaron solas
  con el cambio de los .PDF en mayúscula y su renglón REVISAR quedó en el registro);
- que no escriba nada en el registro ni en la carpeta de las facturas;
- v5: que no salgan los nombres que el robot ya corrige solo (.PDF, NIT con digito)
  y que si salgan el XML de otra factura (HUS589652 traia el de la HUS589650) y lo
  que el robot no mando al ver los avisos del portal.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import lista_revisar_coosalud as lr  # noqa: E402
import radicar_coosalud_portal as rc  # noqa: E402

NIT = rc.NIT


def _factura(env: Path, fac: str, nombres=None, xml=True, xml_de: str = "") -> Path:
    carpeta = env / "IMG" / fac
    carpeta.mkdir(parents=True, exist_ok=True)
    for n in nombres or [f"FEV_{NIT}_{fac}.pdf"]:
        (carpeta / n).write_bytes(b"%PDF-1.4 soporte")
    rips = env / "RIPS"
    rips.mkdir(parents=True, exist_ok=True)
    if xml:
        dentro = f"<Invoice><cbc:ID>{xml_de}</cbc:ID></Invoice>" if xml_de else "<xml/>"
        (rips / f"{fac}.xml").write_text(dentro)
    (rips / f"{fac}.json").write_text("{}")
    (rips / f"CUV_{fac}.json").write_text("{}")
    return carpeta


@pytest.fixture
def arbol(tmp_path):
    raiz = tmp_path / "COOSALUD"
    _factura(raiz / "KARIN" / "ENV-1", "HUS1")  # lista: no sale
    _factura(raiz / "KARIN" / "ENV-1", "HUS2", xml=False)  # le falta el XML
    _factura(raiz / "SOFIA" / "ENV-2", "HUS3", xml_de="HUS33")  # el XML es de otra factura
    _factura(raiz / "SOFIA" / "ENV-2", "HUS4", nombres=[f"FEV_{NIT}_HUS44.pdf"])  # PDF de otra
    # El NIT con digito y el .PDF en mayuscula los corrige el robot solo (v5): no sale.
    _factura(raiz / "SOFIA" / "ENV-2", "HUS5", nombres=["FEV_9000060347_HUS5.PDF"])
    salida = tmp_path / "salida"
    salida.mkdir()
    # Renglon REVISAR viejo de HUS1, que ya esta bien: no debe salir en el Excel.
    reg = rc.Registro(salida, "1/1", "revisar")
    f1 = rc.armar_factura(raiz / "KARIN" / "ENV-1" / "IMG" / "HUS1", False)
    reg.anotar(f1, rc.R_REVISAR, detalle="CRC_900006037_HUS1.PDF: PDF sin tipificar")
    rc.olvidar_listados()
    return raiz, salida


def _leer(ruta: Path) -> dict[str, list[list]]:
    from openpyxl import load_workbook

    libro = load_workbook(ruta)
    return {h.title: [list(f) for f in h.iter_rows(values_only=True)] for h in libro.worksheets}


def test_el_excel_trae_las_que_faltan_por_corregir_con_que_hacer(arbol):
    raiz, salida = arbol
    antes = sorted(p.relative_to(raiz) for p in raiz.rglob("*"))
    registro = (salida / "REGISTRO_RADICACION.csv").read_bytes()

    assert lr.main([str(raiz), "--salida", str(salida), "--no-abrir"]) == 0

    excel = list(salida.glob("REVISAR_COOSALUD_*.xlsx"))
    assert len(excel) == 1
    hojas = _leer(excel[0])
    assert list(hojas) == ["RESUMEN", "TODAS", "KARIN", "SOFIA"]
    todas = hojas["TODAS"]
    assert todas[0] == lr.COLUMNAS
    por_factura = {f[2]: f for f in todas[1:]}
    assert sorted(por_factura) == ["HUS2", "HUS3", "HUS4"]  # HUS1 bien; HUS5 la corrige el robot
    assert "Poner el XML" in por_factura["HUS2"][5] and "HUS2.xml" in por_factura["HUS2"][5]
    assert "trae por dentro la factura HUS33" in por_factura["HUS3"][4]
    assert "es de otra factura" in por_factura["HUS3"][5]
    assert "otro número de factura" in por_factura["HUS4"][5]
    assert por_factura["HUS2"][0] == "KARIN" and por_factura["HUS2"][1] == "ENV-1"
    assert por_factura["HUS2"][6].endswith("HUS2")
    assert [f[2] for f in hojas["KARIN"][1:]] == ["HUS2"]
    assert sorted(f[2] for f in hojas["SOFIA"][1:]) == ["HUS3", "HUS4"]
    resumen = {f[0]: f[1] for f in hojas["RESUMEN"] if f and f[0]}
    assert resumen["KARIN"] == 1 and resumen["SOFIA"] == 2 and resumen["TOTAL"] == 3
    # Solo leyo: ni la carpeta ni el registro cambiaron.
    assert sorted(p.relative_to(raiz) for p in raiz.rglob("*")) == antes
    assert (salida / "REGISTRO_RADICACION.csv").read_bytes() == registro


def test_las_rechazadas_por_el_portal_salen_con_su_motivo(arbol):
    raiz, salida = arbol
    reg = rc.Registro(salida, "1/1", "piloto")
    f1 = rc.armar_factura(raiz / "KARIN" / "ENV-1" / "IMG" / "HUS1", False)
    reg.anotar(
        f1,
        rc.R_RECHAZADA,
        "RECHAZADA",
        detalle="El Ministerio de Salud informó que el CUV no es válido",
    )
    rc.olvidar_listados()

    filas = lr.filas_revisar(raiz, salida)

    rechazada = next(x for x in filas if x["Factura"] == "HUS1")
    assert rechazada["Estado"] == "RECHAZADA POR EL PORTAL"
    assert "CUV no es válido" in rechazada["Problema"]
    assert rechazada["Qué hacer"] == lr.RECHAZADA


def test_lo_que_el_robot_no_mando_por_los_avisos_sale_con_el_texto(arbol):
    """v5: los avisos del portal y los PDF de otra factura se ven al mandar; salen del
    registro mientras la factura no se haya mandado."""
    raiz, salida = arbol
    reg = rc.Registro(salida, "1/1", "piloto")
    f1 = rc.armar_factura(raiz / "KARIN" / "ENV-1" / "IMG" / "HUS1", False)
    reg.anotar(
        f1,
        rc.R_REVISAR,
        detalle="NO se envio: el portal mostro Avisos de soportes. Avisos: falta el soporte exigido EPI",
    )
    rc.olvidar_listados()

    filas = {x["Factura"]: x for x in lr.filas_revisar(raiz, salida)}

    assert filas["HUS1"]["Estado"] == "REVISAR (AL MANDAR)"
    assert "falta el soporte exigido EPI" in filas["HUS1"]["Problema"]
    assert "aviso del portal" in filas["HUS1"]["Qué hacer"]


def test_las_carpetas_con_nota_salen_menos_las_autorizadas(tmp_path):
    """v4 (10-12-2026): la factura de una carpeta con nota sale con qué hacer, salvo que
    Yesid ya haya dicho que esa nota va (NOTAS_AUTORIZADAS.txt)."""
    raiz = tmp_path / "COOSALUD"
    _factura(raiz / "KARIN" / "ENV-9-VENCE 7-12-dev. la factura-sacar del envio", "HUS9")
    _factura(raiz / "KARIN" / "ENV-8-V", "HUS8")
    _factura(raiz / "SOFIA" / "ENV-7-OK-C", "HUS7")
    salida = tmp_path / "salida"
    salida.mkdir()
    (salida / rc.ARCHIVO_NOTAS).write_text("SI\tV\n", encoding="utf-8")
    filas = {x["Factura"]: x for x in lr.filas_revisar(raiz, salida)}
    assert sorted(filas) == ["HUS7", "HUS9"]  # la de la «V» ya está autorizada
    assert filas["HUS9"]["Qué hacer"].startswith("No se manda")
    assert "Yesid" in filas["HUS7"]["Qué hacer"]
    assert "OK-C" in filas["HUS7"]["Problema"]


def test_que_hacer_no_repite_la_misma_accion():
    texto = lr.que_hacer(
        "HUS9",
        [
            "FEV_900006037_ HUS9.pdf: PDF sin tipificar (el portal pide PREFIJO_900006037_FACTURA.pdf)",
            "PDE_900006037_ HUS9.pdf: PDF sin tipificar (el portal pide PREFIJO_900006037_FACTURA.pdf)",
            "algo nuevo que el robot no conocia",
        ],
    )
    assert texto.count("Renombrar como") == 1
    assert "Revisar: algo nuevo" in texto


def test_la_que_no_se_mando_y_sigue_igual_dice_que_va_sola_al_corregirla(arbol):
    """v7 (11-12-2026): el robot no repite la factura con avisos mientras su carpeta siga
    igual. En la lista sale con el problema y con que se manda sola al corregirla."""
    raiz, salida = arbol
    reg = rc.Registro(salida, "1/1", "todo")
    f1 = rc.armar_factura(raiz / "KARIN" / "ENV-1" / "IMG" / "HUS1", False)
    reg.anotar(
        f1,
        rc.R_REVISAR,
        detalle="NO se envio: el portal mostro Avisos de soportes. Avisos: falta el soporte exigido EPI",
        subidos=f1.subir,
    )
    reg.anotar_huella(f1, rc.huella_paquete(f1))
    rc.olvidar_listados()

    filas = {x["Factura"]: x for x in lr.filas_revisar(raiz, salida)}

    assert filas["HUS1"]["Estado"] == "REVISAR (AL MANDAR)"
    assert filas["HUS1"]["Problema"].startswith("el portal mostro Avisos de soportes")
    assert "aviso del portal" in filas["HUS1"]["Qué hacer"]
    assert "La carpeta sigue igual que el " in filas["HUS1"]["Qué hacer"]
