"""Pruebas del informe de facturas COOSALUD con archivos de otra factura.

Lo pidió Yesid el 10-12-2026, con el robot v5 corriendo en 4 ventanas: «sacame un
informe de las que estan mal que dentro de sus archivos tienen otra factura»
(tools/informe_otra_factura_coosalud.py). Lo que se cuida:
- que salga el XML, el RIPS o el CUV que trae otra factura por dentro, también en
  las facturas ya radicadas (del v1 al v4 el robot no miraba por dentro);
- que un PDF con otro número en el nombre diga si por dentro es de su factura (solo
  el nombre está mal) o de la otra;
- que el PDF que el robot encontró al mandar se vuelva a leer: si el equipo ya lo
  corrigió, no sale;
- que no cambie nada en la carpeta de las facturas ni en el registro;
- que el Word salga con la habilidad oficios-sinac, y que sin ella quede el CSV.
"""

from __future__ import annotations

import csv
import importlib.util
import json
import sys
import zipfile
from pathlib import Path

import pytest

from .replica_portal_coosalud import pdf_simple

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import informe_otra_factura_coosalud as io  # noqa: E402
import radicar_coosalud_portal as rc  # noqa: E402

NIT = rc.NIT
OFICIOS = RAIZ / ".claude" / "skills" / "oficios-sinac" / "scripts" / "armar_oficio.py"


def _factura(env: Path, fac: str, pdfs=None, xml_de: str = "", rips_de: str = "") -> Path:
    """Una carpeta de factura como las de \\\\prime: los PDF en IMG\\HUSnnn y el RIPS en RIPS."""
    carpeta = env / "IMG" / fac
    carpeta.mkdir(parents=True, exist_ok=True)
    for nombre, texto in (pdfs or {f"FEV_{NIT}_{fac}.pdf": f"Factura electronica {fac}"}).items():
        (carpeta / nombre).write_bytes(pdf_simple([texto]))
    rips = env / "RIPS"
    rips.mkdir(parents=True, exist_ok=True)
    (rips / f"{fac}.xml").write_text(f"<Invoice><cbc:ID>{xml_de or fac}</cbc:ID></Invoice>")
    (rips / f"{fac}.json").write_text(
        json.dumps({"numFactura": rips_de or fac, "numDocumentoIdObligado": NIT})
    )
    (rips / f"CUV_{fac}.json").write_text(json.dumps({"ResultState": True}))
    return carpeta


@pytest.fixture
def arbol(tmp_path):
    raiz = tmp_path / "COOSALUD"
    karin, sofia = raiz / "KARIN" / "ENV-239914-", raiz / "SOFIA" / "ENV-240870-"
    _factura(karin, "HUS590001")  # bien: no sale
    _factura(karin, "HUS589652", xml_de="HUS589650")  # el caso real del 10-12
    # Un PDF con el numero de la otra factura en el nombre y por dentro: es de la otra.
    _factura(
        sofia,
        "HUS603303",
        pdfs={
            f"FEV_{NIT}_HUS603303.pdf": "Factura HUS603303",
            f"CRC_{NIT}_HUS603288.pdf": "Comprobante de la factura HUS603288",
        },
    )
    # Un numero mal escrito en el nombre (HUS565401), pero por dentro es de HUS595401.
    # El HEV, como en el informe real del 10-12, no trae ningun numero por dentro.
    _factura(
        sofia,
        "HUS595401",
        pdfs={
            f"FEV_{NIT}_HUS595401.pdf": "Factura HUS595401",
            f"PDX_{NIT}_HUS565401.pdf": "Resultado de la factura HUS595401",
            f"HEV_{NIT}_HUS565401.pdf": "Hoja de evolucion del paciente",
        },
    )
    # Ya radicada (tiene el acuse) con el RIPS de otra factura.
    _factura(karin, "HUS590007", rips_de="HUS590077")
    descargas = raiz / rc.NOMBRE_DESCARGAS
    descargas.mkdir()
    (descargas / "Acuse_HUS590007.pdf").write_bytes(b"%PDF-1.4 acuse")
    # El robot no mando estas dos por un PDF de otra factura; la HUS590009 ya se corrigio.
    _factura(karin, "HUS590008", pdfs={f"PDE_{NIT}_HUS590008.pdf": "Epicrisis HUS590088"})
    _factura(karin, "HUS590009", pdfs={f"PDE_{NIT}_HUS590009.pdf": "Epicrisis HUS590009"})
    salida = tmp_path / "salida"
    salida.mkdir()
    reg = rc.Registro(salida, "1/1", "masivo")
    for fac in ("HUS590008", "HUS590009"):
        f = rc.armar_factura(karin / "IMG" / fac, False)
        otra = "HUS590088" if fac == "HUS590008" else "HUS590099"
        reg.anotar(
            f,
            rc.R_REVISAR,
            detalle=f"NO se envio: el PDF PDE_{NIT}_{fac}.pdf habla de la factura {otra} y no"
            f" de la {fac}: revise que sea de esta factura",
        )
    f7 = rc.armar_factura(karin / "IMG" / "HUS590007", False)
    reg.anotar(f7, rc.R_RADICADA, rad="RAD-42738_20261210_120000")
    rc.olvidar_listados()
    return raiz, salida


def _filas(salida: Path) -> list[dict]:
    (ruta,) = salida.glob("OTRA_FACTURA_COOSALUD_*.csv")
    with open(ruta, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh, delimiter=";"))


def _texto_word(ruta: Path) -> str:
    with zipfile.ZipFile(ruta) as z:
        return z.read("word/document.xml").decode("utf-8")


def test_salen_las_que_traen_otra_factura_y_nada_mas(arbol):
    raiz, salida = arbol
    antes = sorted((p.relative_to(raiz), p.stat().st_size) for p in raiz.rglob("*"))
    registro = {p.name: p.read_bytes() for p in salida.glob("REGISTRO_RADICACION*.csv")}

    assert io.main([str(raiz), "--salida", str(salida), "--no-abrir", "--oficios", "no-hay"]) == 0

    filas = {(x["Factura"], x["Archivo"]): x for x in _filas(salida)}
    assert set(filas) == {
        ("HUS589652", "HUS589652.xml"),
        ("HUS603303", f"CRC_{NIT}_HUS603288.pdf"),
        ("HUS595401", f"PDX_{NIT}_HUS565401.pdf"),
        ("HUS595401", f"HEV_{NIT}_HUS565401.pdf"),
        ("HUS590007", "HUS590007.json"),
        ("HUS590008", f"PDE_{NIT}_HUS590008.pdf"),
    }
    xml = filas[("HUS589652", "HUS589652.xml")]
    assert (xml["Dónde"], xml["Otra factura"], xml["Ya se mandó al portal"]) == (
        io.DENTRO,
        "HUS589650",
        "NO",
    )
    assert xml["Qué hacer"] == "Poner el XML de HUS589652 (el que está es de HUS589650)."
    # El nombre dice otra factura: por dentro se sabe si es de la otra o si solo esta mal escrito.
    otra = filas[("HUS603303", f"CRC_{NIT}_HUS603288.pdf")]
    assert (otra["Dónde"], otra["Qué trae por dentro"]) == (io.NOMBRE, "Es de HUS603288")
    assert otra["Qué hacer"] == "Sacarlo de la carpeta y poner el de HUS603303."
    mal_escrito = filas[("HUS595401", f"PDX_{NIT}_HUS565401.pdf")]
    assert mal_escrito["Qué trae por dentro"] == "Es de HUS595401: solo el nombre está mal"
    assert mal_escrito["Qué hacer"] == "Corregir el nombre: cambiar HUS565401 por HUS595401."
    # Sin numero por dentro puede ser de cualquiera de las dos: van las dos salidas. En el
    # informe real del 10-12 solo iba la primera, y el HAU de la HUS602989 se llama
    # HUS602988, que es la factura de al lado.
    sin_numero = filas[("HUS595401", f"HEV_{NIT}_HUS565401.pdf")]
    assert sin_numero["Qué trae por dentro"] == "No trae número de factura"
    assert sin_numero["Qué hacer"] == (
        "Abrirlo: si es de HUS595401, corregir el nombre (cambiar HUS565401 por HUS595401);"
        " si es de HUS565401, cambiarlo por el de HUS595401."
    )
    # Ya radicada con el RIPS de otra factura: lo decide el auditor.
    rips = filas[("HUS590007", "HUS590007.json")]
    assert (rips["Ya se mandó al portal"], rips["Estado"]) == ("SI", "Radicada (tiene el acuse)")
    assert rips["Qué hacer"].startswith(
        "Ya se mandó al portal con este archivo: lo decide el auditor"
    )
    # El PDF que el robot encontro al mandar, leido otra vez hoy.
    pdf = filas[("HUS590008", f"PDE_{NIT}_HUS590008.pdf")]
    assert (pdf["Dónde"], pdf["Otra factura"], pdf["Estado"]) == (
        io.PDF,
        "HUS590088",
        "No se envió (REVISAR)",
    )
    # Si el PDF si es de su factura (el numero quedo mal escrito por dentro, como el PDE de
    # la HUS593881 que habla de la HUS5993881), no se arregla con el nombre: lo decide el
    # auditor. En el informe real del 10-12 esa salida no estaba.
    assert pdf["Qué hacer"] == (
        "Abrirlo: si es de HUS590088, cambiarlo por el de HUS590008; si es de HUS590008, lo"
        " decide el auditor (el robot no lo manda así)."
    )
    # Solo lee: la carpeta y el registro quedan iguales.
    assert sorted((p.relative_to(raiz), p.stat().st_size) for p in raiz.rglob("*")) == antes
    assert {p.name: p.read_bytes() for p in salida.glob("REGISTRO_RADICACION*.csv")} == registro


def test_sin_la_habilidad_de_oficios_queda_el_csv(arbol, capsys):
    raiz, salida = arbol
    assert io.main([str(raiz), "--salida", str(salida), "--no-abrir", "--oficios", "no-hay"]) == 0
    assert list(salida.glob("OTRA_FACTURA_COOSALUD_*.csv"))
    assert not list(salida.glob("INFORME_OTRA_FACTURA_COOSALUD_*.docx"))
    assert "Mande el CSV al chat" in capsys.readouterr().out


@pytest.mark.skipif(not OFICIOS.exists(), reason="sin la habilidad oficios-sinac")
def test_el_word_sale_con_el_membrete_y_la_tabla_por_gestor(arbol):
    raiz, salida = arbol
    assert (
        io.main([str(raiz), "--salida", str(salida), "--no-abrir", "--oficios", str(OFICIOS)]) == 0
    )
    (word,) = salida.glob("INFORME_OTRA_FACTURA_COOSALUD_*.docx")
    texto = _texto_word(word)
    for esperado in (
        "INFORME DE FACTURAS COOSALUD CON ARCHIVOS DE OTRA FACTURA",
        "KARIN: 3 facturas",
        "SOFIA: 2 facturas",
        "HUS589650",
        "Ya se mandó: Radicada (tiene el acuse) RAD-42738",
        "HUS595401 (ENV-240870-)",
        "[Nombre de quien firma]",
        "SINAC SC SAS",
    ):
        assert esperado in texto, esperado
    # El membrete de la plantilla viaja en el Word (encabezado con el logo).
    with zipfile.ZipFile(word) as z:
        assert any(n.startswith("word/header") for n in z.namelist())


@pytest.mark.skipif(not OFICIOS.exists(), reason="sin la habilidad oficios-sinac")
def test_en_las_tablas_del_word_no_se_parte_ninguna_palabra(arbol):
    """La primera version tenia cinco columnas: el nombre del PDF, que no se puede partir,
    no dejaba espacio y en el Word salian «Estad o» y «HUS595 401» (10-12-2026)."""
    spec = importlib.util.spec_from_file_location("armar_oficio", OFICIOS)
    ofi = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ofi)
    raiz, salida = arbol
    salen, total = io.hallazgos(raiz, salida)
    texto = io.contenido_informe(
        salen, total, raiz, io.dt.datetime(2026, 12, 10, 21, 31), "x.csv", False
    )
    tablas = [b.splitlines() for b in texto.split("\n\n") if b.startswith("|")]
    assert len(tablas) == 3  # el resumen, KARIN y SOFIA
    for renglones in tablas:
        filas = [ofi._celdas(r) for r in renglones if not ofi._FILA_SEPARADORA.match(r.strip())]
        anchos = ofi.anchos_de_columnas(filas, True)
        for n, fila in enumerate(filas):
            for celda, ancho in zip(fila, anchos, strict=True):
                for palabra in ofi._PALABRA.findall(ofi._visible(celda)):
                    largo = ofi.medida(palabra, negrita=n == 0) * ofi._HOLGURA
                    assert round(largo) + 2 * ofi.MARGEN_CELDA <= ancho, (palabra, ancho)


def test_sin_hallazgos_el_informe_lo_dice(tmp_path):
    raiz = tmp_path / "COOSALUD"
    _factura(raiz / "KARIN" / "ENV-1", "HUS590001")
    texto = io.contenido_informe([], 1, raiz, io.dt.datetime(2026, 12, 10, 18, 5), "x.csv", False)
    assert "No se encontró ninguna factura con archivos de otra factura." in texto
    assert "10 de diciembre de 2026, a las 18:05, se revisaron las 1 carpetas" in texto


def test_los_miles_llevan_punto_y_la_fecha_queda_intacta(tmp_path):
    texto = io.contenido_informe(
        [], 4430, tmp_path, io.dt.datetime(2026, 12, 10, 18, 5), "x.csv", False
    )
    assert "El 10 de diciembre de 2026, a las 18:05, se revisaron las 4.430 carpetas" in texto
