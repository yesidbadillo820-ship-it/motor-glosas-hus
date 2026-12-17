"""Una carpeta por factura con lo que se encontró de ella en la acreencia, el recurso y el NAS
de Comparta (auditoría Guane / Comparta, 17-12-2026).

Yesid: «lo que sigue es todo lo que evidenciamos lo saquemos en carpetas, ejemplo si estan
soportes de la factura xxxx enfonces se hace una carpeta con estas para poder refutar lo que
llego en la acreencias». La herramienta es `tools/auditoria_documental/carpetas_de_evidencia.py`.

Lo que se comprueba aquí, con carpetas inventadas (ninguna factura ni paciente de verdad):
- cada glosada con algo en la acreencia, el recurso o el NAS tiene su carpeta, en la de su
  grupo, con la copia de sus PDF (una vez, aunque estén repetidos), sus otros archivos con
  su número y las páginas de otros PDF que la nombran;
- la copia es idéntica al original (la misma huella), y la ficha dice de dónde sale cada
  archivo, qué trae, lo que está en juego y los renglones de las hojas del NAS;
- los originales y la base no se tocan (GC-02);
- el índice tiene una fila por factura, y el resumen para el chat solo trae cifras (GC-03);
- --todas, --solo, --origen, --sin-copiar y --tope-mb;
- (17-12, con el cruce de radicación de Yesid: 62.030 de 77.481 renglones eran de otra IPS)
  la radicación de Comparta va en la ficha, solo con los renglones con el NIT de la Clínica;
  los de otra IPS no van ni dan carpeta, y los sin NIT van aparte, para revisar; con
  --conciliacion, la fecha de la hoja ESCANER; y si al bloque 3 le faltan hojas, se dice;
- la fecha de corte de un informe (una columna con casi todas sus fechas el día 1 del mes) va
  aparte en la ficha y en el índice, y no cuenta como radicación.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import sys
import zipfile
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools" / "auditoria_documental"))
import carpetas_de_evidencia as ce  # noqa: E402
import leer_soportes as ls  # noqa: E402
import que_trae_el_origen as qo  # noqa: E402
import radicacion_comparta as rd  # noqa: E402

from .test_leer_soportes_auditoria import _pdf_de_paginas, _png  # noqa: E402
from .test_que_trae_el_origen_auditoria import _con_el_nas, _correr  # noqa: E402
from .test_radicacion_comparta_auditoria import (  # noqa: E402
    _CSV,
    _con_la_radicacion,
    _informe_de_corte,
    _radicacion,
    _sin_nit,
    _zip,
)
from .test_relacionar_auditoria import _foto  # noqa: E402
from .test_sellos_radicacion_auditoria import _libro as _libro_de_conciliacion  # noqa: E402

openpyxl = pytest.importorskip("openpyxl")
pymupdf = pytest.importorskip("pymupdf")

_ACTA = _pdf_de_paginas(
    [
        ("digital", "ACTA DE ENTREGA DE CUENTAS, INVENTADA PARA LA PRUEBA"),
        ("digital", "SE ENTREGA LA FACTURA 150000 CON SUS SOPORTES COMPLETOS"),
        ("digital", "FIN DEL ACTA"),
    ]
)


@pytest.fixture
def ocr(monkeypatch):
    """El OCR de mentira de las pruebas de la lectura."""

    def falso(pagina, tessdata, dpi=300):
        return json.loads(pagina.parent.metadata.get("keywords") or "{}").get(
            str(pagina.number + 1), ""
        )

    monkeypatch.setattr(ls, "ocr_de_la_pagina", falso)


@pytest.fixture
def auditoria(tmp_path, ocr):
    """Las carpetas inventadas de la acreencia (origen 2), el recurso (origen 1) y el NAS
    (origen 3), pasadas por las etapas 1, 2 y 5 y por el bloque 3. En el NAS van además un
    acta que nombra la 150000 en su segunda página, la imagen de una autorización con su
    número en el nombre, un PDF vacío con su número y las hojas de radicación de las pruebas
    del cruce: la 150000 de la Clínica (tres veces) y de otra IPS, y la 139632 solo en una
    hoja sin NIT."""
    destino, tessdata, nas = _con_el_nas(
        tmp_path,
        {
            "ACTA_ENTREGA_CUENTAS.pdf": _ACTA,
            "AUTORIZACION 150000.png": _png(),
            "150000 vacio.pdf": b"",
            "RADICACION_IPS_2021.xlsx": _radicacion(),
            "RADICADAS_SIN_NIT.xlsx": _sin_nit(),
            "radicacion_2021.zip": _zip({"radicacion_2021.csv": _CSV}),
        },
    )
    assert _correr(destino, tessdata, "--demas") == 0
    assert qo.main(["--destino", str(destino), "--procesos", "1", "--sin-excel"]) == 0
    return destino, tmp_path


def _carpetas(destino: Path, *mas: str) -> tuple[str, Path | None, list[dict]]:
    assert ce.main(["--destino", str(destino), *mas]) == 0
    r = sorted((destino / "00_CONTROL_Y_BITACORA").glob("RESUMEN_PARA_EL_CHAT_EVIDENCIA_*.txt"))
    texto = r[-1].read_text(encoding="utf-8")
    raices = sorted((destino / ce.CARPETA).glob("EVIDENCIA_POR_FACTURA_*"))
    indice = sorted((destino / ce.CARPETA).glob("INDICE_DE_EVIDENCIA_POR_FACTURA_*.xlsx"))
    wb = openpyxl.load_workbook(indice[-1], read_only=True)
    filas = list(wb["Facturas"].iter_rows(values_only=True))
    wb.close()
    return texto, (raices[-1] if raices else None), [dict(zip(filas[0], f)) for f in filas[1:]]


def _de(filas: list[dict], factura: str) -> dict:
    return next(f for f in filas if str(f["factura"]) == factura)


def _ficha(raiz: Path, grupo: str, factura: str) -> str:
    return (raiz / grupo / factura / f"00_FICHA_{factura}.txt").read_text(encoding="utf-8-sig")


def _parte(ficha: str, titulo: str) -> str:
    """La parte de una ficha que empieza con ese título, hasta el renglón en blanco."""
    assert titulo in ficha, titulo
    return ficha.split(titulo, 1)[1].split("\n\n", 1)[0]


def test_cada_glosada_tiene_su_carpeta_con_sus_soportes(auditoria):
    destino, tmp_path = auditoria
    _texto, raiz, filas = _carpetas(destino)
    a = raiz / "A_Con_soportes"
    # La 139632: su PDF está en la acreencia, en un ZIP de adentro del recurso y en el NAS,
    # idéntico. Va una sola vez: el de la acreencia.
    assert sorted(p.name for p in (a / "139632").iterdir()) == [
        "00_FICHA_139632.txt",
        "01_ACREENCIA__D07_804006936_139632.pdf",
    ]
    copia = (a / "139632" / "01_ACREENCIA__D07_804006936_139632.pdf").read_bytes()
    nas = tmp_path / "download_NAS_COMPARTA_ENLACE_01" / "SOPORTES" / "139632.pdf"
    assert copia == nas.read_bytes(), "la copia es idéntica byte por byte"
    # La 150000 no tiene PDF en la acreencia; en el NAS tiene dos, la imagen de su
    # autorización y la página del acta que la nombra.
    assert sorted(p.name for p in (a / "150000").iterdir()) == [
        "00_FICHA_150000.txt",
        "01_NAS_COMPARTA__150000.pdf",
        "02_NAS_COMPARTA__D07_804006936_150000.pdf",
        "03_NAS_COMPARTA__AUTORIZACION 150000.png",
        "04_NAS_COMPARTA__PAGINAS_2__ACTA_ENTREGA_CUENTAS.pdf",
    ]
    suelto = tmp_path / "download_NAS_COMPARTA_ENLACE_01" / "SOPORTES" / "150000.pdf"
    assert (a / "150000" / "01_NAS_COMPARTA__150000.pdf").read_bytes() == suelto.read_bytes()
    with pymupdf.open(a / "150000" / "04_NAS_COMPARTA__PAGINAS_2__ACTA_ENTREGA_CUENTAS.pdf") as d:
        assert d.page_count == 1
        assert "LA FACTURA 150000" in d[0].get_text()
    # Las reclamadas sin la 8.1 no van sin --todas.
    assert {str(f["factura"]) for f in filas} == {"139632", "150000"}
    assert not list(raiz.rglob("139700"))


def test_la_ficha_dice_de_donde_sale_cada_archivo_y_que_trae(auditoria):
    destino, _tmp = auditoria
    _texto, raiz, _filas = _carpetas(destino)
    f = (raiz / "A_Con_soportes" / "139632" / "00_FICHA_139632.txt").read_text(encoding="utf-8-sig")
    huella = hashlib.sha256(
        (raiz / "A_Con_soportes" / "139632" / "01_ACREENCIA__D07_804006936_139632.pdf").read_bytes()
    ).hexdigest()
    assert f.startswith("FACTURA 139632 · CARPETA DE EVIDENCIA (versión ")
    assert "  con la glosa 8.1: sí" in f
    assert "  grupo en GLOSADAS_SOPORTES (sin el NAS): A. con soportes de la atención" in f
    assert "  lo que trae esta carpeta: A. con soportes de la atención" in f
    assert (
        "     de: origen 2 (la acreencia): D07_804006936_SOPORTES.1.zip → DOCUMENTOS SOPORTE DE"
        " LA ACREENCIA/FACTURAS 2019/D07_804006936_139632.pdf"
    ) in f
    assert "     la misma, idéntica, también en: origen 1 (el recurso): " in f
    assert "     la misma, idéntica, también en: origen 3 (el NAS de Comparta): " in f
    assert f"     huella SHA-256 de la copia: {huella}" in f
    assert "trae registros clínicos: sí" in f
    g = (raiz / "A_Con_soportes" / "150000" / "00_FICHA_150000.txt").read_text(encoding="utf-8-sig")
    # Sin el NAS no tenía PDF: el NAS le trae soportes.
    assert "  grupo en GLOSADAS_SOPORTES (sin el NAS): D. sin PDF con su número" in g
    assert "  lo que trae esta carpeta: A. con soportes de la atención" in g
    assert "     páginas que la nombran: 2" in g
    assert "«" in g.split("lo que dice cerca del número: ", 1)[1]
    assert "EN LAS HOJAS DE CÁLCULO Y LOS CORREOS" in g
    assert "  - relacion.csv › (texto) › renglón 2 › columna «FACTURA»" in g
    assert "(un archivo png; " in g
    assert "  (vacío, 0 bytes: no se copió) origen 3: 150000 vacio.pdf" in g


def test_el_indice_y_el_resumen(auditoria):
    destino, _tmp = auditoria
    texto, _raiz, filas = _carpetas(destino)
    p = _de(filas, "139632")
    assert (p["lo que trae la carpeta"], p["PDF copiados"], p["páginas sueltas de otros PDF"]) == (
        "A. con soportes de la atención",
        1,
        0,
    )
    assert p["carpeta"].endswith("A_Con_soportes\\139632") or p["carpeta"].endswith(
        "A_Con_soportes/139632"
    )
    assert p["trae registros clínicos"] == "sí"
    g = _de(filas, "150000")
    assert (g["PDF copiados"], g["páginas sueltas de otros PDF"], g["otros archivos copiados"]) == (
        2,
        1,
        1,
    )
    assert g["grupo en GLOSADAS_SOPORTES (sin el NAS)"] == "D. sin PDF con su número"
    assert g["renglones de hojas de cálculo y correos que la nombran"] >= 2
    lineas = texto.splitlines()
    assert "ORÍGENES: 1 (el recurso) · 2 (la acreencia) · 3 (el NAS de Comparta)" in lineas
    assert "LAS GLOSADAS (8.1): 2" in lineas
    fila = next(x for x in lineas if x.startswith("  A. con soportes de la atención"))
    assert fila.split()[-3:] == ["2", "1", "$81.500"], "2 facturas, 1 radicada por Comparta"
    assert "  sin carpeta: no hay nada en esos orígenes" in "\n".join(lineas)
    i = lineas.index("LA RADICACIÓN DE LAS GLOSADAS, SEGÚN LAS HOJAS DE COMPARTA")
    assert lineas[i + 2].startswith(f"  {rd.RADICADA}  ")
    assert lineas[i + 2].split()[-2:] == ["1", "$30.000"]
    assert lineas[i + 3].startswith(f"  {rd.SOLO_SIN_NIT}  ")
    assert lineas[i + 3].split()[-2:] == ["1", "$51.500"]
    assert "  renglones de otra IPS con el mismo número (no van en las carpetas): 1" in lineas
    assert any(
        x.startswith("ARCHIVOS COPIADOS: 3 PDF enteros · 1 PDF con páginas sueltas · 1 otros")
        for x in lineas
    )
    assert "  archivos vacíos (0 bytes), que no se copian: 1" in lineas
    for prohibido in (
        "139632",
        "150000",
        "JUAN",
        "PEREZ",
        ".pdf",
        ".xlsx",
        ".csv",
        "ACTA",
        "D07_",
        "1001",
        "900111222",
    ):
        assert prohibido not in texto, prohibido
    assert [x for x in lineas if len(x) > 98] == []


def test_no_toca_los_originales_ni_la_base(auditoria):
    destino, tmp_path = auditoria
    base = destino / "14_BASE_DE_DATOS" / "auditoria.db"
    antes = hashlib.sha256(base.read_bytes()).hexdigest()
    originales = {
        o: _foto(tmp_path / o) for o in ("recurso", "acreencia", "download_NAS_COMPARTA_ENLACE_01")
    }
    _carpetas(destino)
    assert hashlib.sha256(base.read_bytes()).hexdigest() == antes
    for o, foto in originales.items():
        assert _foto(tmp_path / o) == foto, o


def test_con_todas_con_solo_y_con_otros_origenes(auditoria):
    destino, _tmp = auditoria
    _texto, raiz, filas = _carpetas(destino, "--todas")
    assert {str(f["factura"]) for f in filas} == {"139632", "150000", "139700", "CGU-183132"}
    # Aquí la etapa 5 no leyó los PDF de las reclamadas sin la 8.1 (corrió sin --todas): van
    # aparte, y la ficha dice que falta leerlos.
    sin_leer = raiz / "F_Sin_leer" / "CGU-183132"
    assert (sin_leer / "01_ACREENCIA__D07_804006936_CGU_183132.pdf").exists()
    ficha = (sin_leer / "00_FICHA_CGU-183132.txt").read_text(encoding="utf-8-sig")
    assert "  Sus PDF no se han leído: se corre LEER_SOPORTES_AUDITORIA.cmd." in ficha
    assert "  con la glosa 8.1: no" in ficha
    # El piloto: solo la que se pide.
    _texto, raiz, filas = _carpetas(destino, "--solo", "139632")
    assert [str(f["factura"]) for f in filas] == ["139632"]
    assert [p.name for p in raiz.iterdir()] == ["A_Con_soportes"]
    assert ce.main(["--destino", str(destino), "--solo", "999999"]) == 2
    # Solo con el recurso: allí está la 139632 (en un ZIP de adentro); las demás, nada.
    _texto, raiz, filas = _carpetas(destino, "--todas", "--origen", "1")
    con = {str(f["factura"]): f for f in filas}
    assert con["139632"]["PDF copiados"] == 1
    assert con["139700"]["lo que trae la carpeta"] == "sin carpeta: no hay nada"
    assert con["139700"]["carpeta"] in (None, "")
    copia = raiz / "A_Con_soportes" / "139632"
    assert [p.name for p in sorted(copia.iterdir())] == [
        "00_FICHA_139632.txt",
        "01_RECURSO__D07_804006936_139632.pdf",
    ]
    # Sin el NAS no hay hojas de radicación: la ficha no dice nada de ellas.
    assert "LA RADICACIÓN" not in _ficha(raiz, "A_Con_soportes", "139632")
    assert con["139632"]["radicación, según las hojas de Comparta"] in (None, "")


def test_sin_copiar_y_lo_muy_grande(auditoria):
    destino, _tmp = auditoria
    texto, raiz, filas = _carpetas(destino, "--sin-copiar")
    assert raiz is None, "con --sin-copiar no se crea ninguna carpeta"
    assert "  CON --sin-copiar: no se copió nada; las cifras dicen lo que se copiaría." in texto
    assert _de(filas, "150000")["bytes copiados"] > 0
    texto, raiz, filas = _carpetas(destino, "--tope-mb", "0")
    g = _de(filas, "150000")
    assert g["PDF copiados"] == 0 and g["páginas sueltas de otros PDF"] == 1
    assert "no se copió: pesa " in g["no se copiaron"]
    ficha = (raiz / "A_Con_soportes" / "150000" / "00_FICHA_150000.txt").read_text(
        encoding="utf-8-sig"
    )
    assert "no se copió: pesa " in ficha
    assert not (raiz / "A_Con_soportes" / "150000" / "01_NAS_COMPARTA__150000.pdf").exists()


# ═══════════════════════════════════════════════════════════════════════
#  Las piezas
# ═══════════════════════════════════════════════════════════════════════


@pytest.mark.parametrize(
    "paginas, rango",
    [([2], "2"), ([3, 4, 5, 8], "3-5_8"), ([8, 3, 4, 4], "3-4_8"), ([1, 3, 5], "1_3_5"), ([], "")],
)
def test_el_rango_de_paginas(paginas, rango):
    assert ce._rango(paginas) == rango


def test_un_nombre_que_windows_acepta():
    assert ce._nombre_para_la_carpeta('01_NAS__HC: "JUAN"/A?.pdf') == "01_NAS__HC_ _JUAN_A_.pdf"
    largo = ce._nombre_para_la_carpeta("A" * 200 + ".pdf")
    assert len(largo) == ce.LARGO_DEL_NOMBRE and largo.endswith(".pdf")
    assert ce._nombre_para_la_carpeta("  .  ") == "archivo"


def test_sacar_paginas():
    datos, puestas = ce.sacar_paginas(_ACTA, [2, 9])
    assert puestas == [2]
    with pymupdf.open(stream=datos, filetype="pdf") as d:
        assert d.page_count == 1 and "150000" in d[0].get_text()
    assert ce.sacar_paginas(_ACTA, [9]) == (b"", [])


def test_la_huella_es_la_de_la_copia_en_el_disco(tmp_path):
    """La huella que dice la ficha es la del archivo copiado, leído otra vez del disco."""
    origen = tmp_path / "origen"
    origen.mkdir()
    (origen / "suelto.pdf").write_bytes(b"%PDF-1.4 un pdf de prueba")
    with zipfile.ZipFile(origen / "lote.zip", "w") as z:
        z.writestr("CARPETA/adentro.pdf", b"%PDF-1.4 otro pdf de prueba")
    raices = {1: origen}
    suelto = {"origen": 1, "archivo": "suelto.pdf", "ruta_interna": ""}
    adentro = {"origen": 1, "archivo": "lote.zip", "ruta_interna": "CARPETA/adentro.pdf"}
    for d, datos in (
        (suelto, b"%PDF-1.4 un pdf de prueba"),
        (adentro, b"%PDF-1.4 otro pdf de prueba"),
    ):
        destino = tmp_path / f"copia_{d['archivo']}.pdf"
        assert ce.copiar_entero(raices, d, destino) == (
            len(datos),
            hashlib.sha256(datos).hexdigest(),
        )
        assert destino.read_bytes() == datos
        with pytest.raises(FileExistsError):
            ce.copiar_entero(raices, d, destino)  # nunca pisa lo que ya está


def test_una_copia_que_no_es_igual_al_original_se_dice(auditoria, monkeypatch):
    destino, _tmp = auditoria
    monkeypatch.setattr(ce, "_huella_del_archivo", lambda ruta: (1, "0" * 64))
    _texto, _raiz, filas = _carpetas(destino, "--solo", "139632")
    p = _de(filas, "139632")
    assert p["PDF copiados"] == 0
    assert "la copia no tiene la misma huella del original: revisar" in p["no se copiaron"]


# ═══════════════════════════════════════════════════════════════════════
#  La radicación de Comparta (17-12-2026)
# ═══════════════════════════════════════════════════════════════════════


def test_la_ficha_trae_la_radicacion_de_comparta_sin_los_renglones_de_otra_ips(auditoria):
    destino, tmp_path = auditoria
    _texto, raiz, filas = _carpetas(destino)
    g = _ficha(raiz, "A_Con_soportes", "150000")
    rad = _parte(g, "LA RADICACIÓN, SEGÚN LAS HOJAS DE COMPARTA").splitlines()
    nas = tmp_path / "download_NAS_COMPARTA_ENLACE_01"
    huella = hashlib.sha256((nas / "RADICACION_IPS_2021.xlsx").read_bytes()).hexdigest()
    for renglon in (
        f"  lo que dicen: {rd.RADICADA}",
        "  fecha de radicación: 24/09/2021 · 30/09/2021",
        "  fecha de recepción: 20/09/2021",
        "  consecutivo de radicación: 1001 · 1007",
        "  renglones con el NIT de la Clínica: 3",
        "  - 121101ESSCOMPARTASALUDSubs.xlsx › RADICACION › renglón 3",
        "  - RADICACION_IPS_2021.xlsx › RADICADAS › renglón 2",
        "  - radicacion_2021.zip → radicacion_2021.csv › (texto) › renglón 2",
        f"      huella SHA-256 del archivo de Comparta: {huella}",
        "  renglones con el mismo número y el NIT de otra IPS: 1",
    ):
        assert renglon in rad, renglon
    # El renglón de la otra IPS, con sus fechas, no va en ninguna parte de la ficha.
    for de_otra in ("900111222", "OTRA IPS", "02/01/2020", "05/01/2020"):
        assert de_otra not in g, de_otra
    # Los renglones de radicación no se repiten entre los de las hojas de cálculo; los de
    # una hoja que no es de radicación (sin fechas) sí van allí.
    hojas = _parte(g, "EN LAS HOJAS DE CÁLCULO Y LOS CORREOS")
    assert "› RADICADAS ›" not in hojas and "› RADICACION ›" not in hojas
    assert "  - RADICACION_IPS_2021.xlsx › ESTADOS › renglón 2 › columna «Factura»" in hojas
    assert (
        "  (aquí no se mira el NIT: un renglón puede ser de otra IPS con el mismo número)" in hojas
    )
    assert "  - La fecha de radicación dice cuándo recibió Comparta la factura, no qué" in g
    # La 139632 solo está en una hoja sin NIT: va aparte, para revisarla, y sin fechas.
    p = _parte(_ficha(raiz, "A_Con_soportes", "139632"), "LA RADICACIÓN, SEGÚN LAS HOJAS DE")
    assert f"  lo que dicen: {rd.SOLO_SIN_NIT}" in p
    assert "  renglones sin NIT (pueden ser de otra IPS con el mismo número: revisar): 1" in p
    assert "  - RADICADAS_SIN_NIT.xlsx › Hoja1 › renglón 2" in p
    assert "fecha de radicación:" not in p, "sin el NIT de la Clínica no hay fecha de Comparta"
    # En el índice.
    g, p = _de(filas, "150000"), _de(filas, "139632")
    assert g["radicación, según las hojas de Comparta"] == rd.RADICADA
    assert g["fecha de radicación de Comparta"] == "24/09/2021 · 30/09/2021"
    assert g["consecutivo de radicación"] == "1001 · 1007"
    assert g["fecha de recepción de Comparta"] == "20/09/2021"
    assert g["renglones de otra IPS con el mismo número (no van)"] == 1
    assert p["radicación, según las hojas de Comparta"] == rd.SOLO_SIN_NIT
    assert p["fecha de radicación de Comparta"] in (None, "")
    assert p["renglones de otra IPS con el mismo número (no van)"] == 0


def test_los_renglones_de_otra_ips_no_dan_carpeta(auditoria, monkeypatch):
    """La 139700 no tiene en el NAS más que sus renglones de radicación. Con el NIT de la
    Clínica tiene carpeta; si todos fueran de otra IPS, no: con el mismo número, no es su
    evidencia."""
    destino, _tmp = auditoria
    _texto, raiz, filas = _carpetas(destino, "--todas", "--origen", "3")
    assert _de(filas, "139700")["radicación, según las hojas de Comparta"] == rd.RADICADA
    sola = _ficha(raiz, "D_Sin_PDF", "139700")
    assert f"  lo que dicen: {rd.RADICADA}" in sola
    assert "  fecha de radicación: 03/05/2019 · 24/09/2021" in sola
    assert "  renglones sin NIT (pueden ser de otra IPS con el mismo número: revisar): 1" in sola
    # La CGU-183132 no tiene en el NAS más que renglones con el NIT de la Clínica (con el
    # dígito de verificación y sin él): con eso solo, también tiene carpeta.
    cgu = _ficha(raiz, "D_Sin_PDF", "CGU-183132")
    assert "  fecha de radicación: 15/07/2020 · 01/08/2020 · 24/09/2021" in cgu
    assert "  renglones con el NIT de la Clínica: 3" in cgu
    assert "renglones sin NIT" not in cgu
    monkeypatch.setattr(rd, "es_de_la_clinica", lambda valor, nit: False)
    _texto, raiz, filas = _carpetas(destino, "--todas", "--origen", "3")
    f = _de(filas, "139700")
    assert f["lo que trae la carpeta"] == "sin carpeta: no hay nada"
    assert f["radicación, según las hojas de Comparta"] == rd.SOLO_OTRA_IPS
    assert f["renglones de otra IPS con el mismo número (no van)"] == 3
    assert not list(raiz.rglob("139700"))
    # La 150000 sí tiene carpeta (sus PDF del NAS), pero sin ninguno de esos renglones.
    g = _ficha(raiz, "A_Con_soportes", "150000")
    assert f"  lo que dicen: {rd.SOLO_OTRA_IPS}" in g
    assert "  renglones con el mismo número y el NIT de otra IPS: 4" in g
    assert "› RADICADAS ›" not in g and "› RADICACION ›" not in g
    assert "fecha de radicación:" not in g
    # El piloto lo cuenta igual: 2 carpetas de 4. Ninguna tiene radicación de la Clínica, y
    # se escoge entre las que tienen algo: la de más plata en juego.
    texto, _raiz, filas = _carpetas(destino, "--todas", "--origen", "3", "--piloto")
    assert "  Con todas: 2 carpetas de 4 facturas · 5 archivos · 0,00 GB" in texto.splitlines()
    assert [str(f["factura"]) for f in filas] == ["139632"]


def test_con_la_hoja_escaner_de_la_clinica(auditoria):
    destino, tmp_path = auditoria
    libro = _libro_de_conciliacion(
        tmp_path / "CONCILIACION GUANE.xlsx",
        [
            (150000, dt.datetime(2021, 9, 24), ""),  # el día de su radicación en Comparta
            ("CGU139632", "NO REPORTA", ""),
        ],
    )
    texto, raiz, filas = _carpetas(destino, "--conciliacion", str(libro))
    g = _parte(_ficha(raiz, "A_Con_soportes", "150000"), "LA RADICACIÓN, SEGÚN LAS HOJAS DE")
    assert "  en la hoja ESCANER de la Clínica: 24/09/2021" in g
    assert f"    frente a la radicación de Comparta: {rd.LA_MISMA}" in g
    assert "    frente a la recepción de Comparta: 4 días antes" in g
    p = _parte(_ficha(raiz, "A_Con_soportes", "139632"), "LA RADICACIÓN, SEGÚN LAS HOJAS DE")
    assert "  en la hoja ESCANER de la Clínica: sin fecha (NO REPORTA)" in p
    f = _de(filas, "150000")
    assert (f["fecha de la hoja ESCANER (Clínica)"], f["ESCANER frente a la radicación"]) == (
        "24/09/2021",
        rd.LA_MISMA,
    )
    assert _de(filas, "139632")["fecha de la hoja ESCANER (Clínica)"] == "NO REPORTA"
    assert (
        f"  la hoja ESCANER frente a la radicación: {rd.LA_MISMA}: 1 · {rd.SIN_FECHA_ESC}: 1"
        in texto.splitlines()
    )
    assert "PACIENTE" not in texto
    no_esta = tmp_path / "no_esta.xlsx"
    assert ce.main(["--destino", str(destino), "--conciliacion", str(no_esta)]) == 2


def test_si_al_bloque_3_le_faltan_hojas_se_dice(auditoria):
    destino, _tmp = auditoria
    leidas = destino / "14_BASE_DE_DATOS" / qo.LEIDAS
    relacion = hashlib.sha256(b"FACTURA;ESTADO\r\n150000;RECIBIDA\r\n").hexdigest()
    lineas = leidas.read_text(encoding="utf-8").splitlines(keepends=True)
    quedan = [x for x in lineas if json.loads(x)["clave"] != relacion]
    assert len(quedan) == len(lineas) - 1
    leidas.write_text("".join(quedan), encoding="utf-8")
    texto, raiz, _filas = _carpetas(destino)
    ojo = "a QUE_TRAE_EL_ORIGEN le faltaba 1 hoja de cálculo del NAS por leer:"
    assert f"  OJO: {ojo}" in texto.splitlines()
    g = _ficha(raiz, "A_Con_soportes", "150000")
    assert f"  - {ojo}" in g.splitlines()
    assert "relacion.csv" not in g, "lo que no se ha leído no está"
    # Sin el bloque 3: ni los renglones de las hojas ni la radicación, y se dice.
    leidas.unlink()
    texto, raiz, filas = _carpetas(destino)
    assert (
        "  OJO: QUE_TRAE_EL_ORIGEN (el bloque 3) no se había corrido: no van los renglones de"
        in texto.splitlines()
    )
    g = _ficha(raiz, "A_Con_soportes", "150000")
    assert "LA RADICACIÓN" not in g and "EN LAS HOJAS DE CÁLCULO" not in g
    assert _de(filas, "150000")["radicación, según las hojas de Comparta"] in (None, "")
    assert "LA RADICACIÓN DE LAS GLOSADAS" not in texto


def test_el_piloto_arma_una_y_dice_cuanto_seria_con_todas(auditoria):
    """G-31: el piloto arma una sola, la de más plata en juego con archivos que copiar y
    radicación de la Clínica. Es la 150000: la 139632 tiene más plata en juego, pero solo
    está en una hoja sin NIT. Y dice cuánto se copiaría con todas."""
    destino, _tmp = auditoria
    texto, raiz, filas = _carpetas(destino, "--piloto")
    assert [str(f["factura"]) for f in filas] == ["150000"]
    assert [p.name for p in raiz.rglob("00_FICHA_*.txt")] == ["00_FICHA_150000.txt"]
    lineas = texto.splitlines()
    assert (
        "  PILOTO: se armó solo una, la de más plata en juego con archivos y radicación." in lineas
    )
    assert "  Con todas: 2 carpetas de 2 facturas · 5 archivos · 0,00 GB" in lineas
    # Con todas las reclamadas, entre las que tienen archivos y radicación de la Clínica,
    # la de más plata en juego.
    _texto, _raiz, filas = _carpetas(destino, "--piloto", "--todas")
    assert [(str(f["factura"]), f["en juego"]) for f in filas] == [("CGU-183132", 2413535)]
    # Con un tope de 0 MB, ningún archivo entero se copiaría: se dice cuántos.
    texto, _raiz, _filas = _carpetas(destino, "--piloto", "--tope-mb", "0")
    assert (
        "  4 archivos pasan de 0 MB: no se copiarían, y la ficha diría dónde están"
        in texto.splitlines()
    )


def test_la_fecha_de_corte_va_aparte_en_la_ficha(tmp_path, ocr):
    """Con el informe de Comparta que trae el día 1 del mes en toda su columna «FECHA
    RADICA»: la ficha da las fechas de radicación sin esas, y las dice aparte."""
    destino, _nas = _con_la_radicacion(tmp_path, {"INFORME_CORTE.xlsx": _informe_de_corte()})
    _texto, raiz, filas = _carpetas(destino)
    g = _parte(_ficha(raiz, "A_Con_soportes", "150000"), "LA RADICACIÓN, SEGÚN LAS HOJAS DE")
    assert "  fecha de radicación: 24/09/2021 · 30/09/2021" in g.splitlines()
    assert "  fecha de recepción: 20/09/2021" in g.splitlines()
    assert "  fecha de corte de un informe de Comparta: 01/12/2019 · 01/01/2020 · 01/09/2021" in g
    assert "  renglones con el NIT de la Clínica: 7" in g, "los del informe también se muestran"
    p = _parte(_ficha(raiz, "A_Con_soportes", "139632"), "LA RADICACIÓN, SEGÚN LAS HOJAS DE")
    assert f"  lo que dicen: {rd.SOLO_CORTE}" in p
    assert "fecha de radicación:" not in p
    f = _de(filas, "150000")
    assert f["fecha de radicación de Comparta"] == "24/09/2021 · 30/09/2021"
    corte = "fecha de corte de un informe (día 1 del mes; no es la radicación)"
    assert f[corte] == "01/12/2019 · 01/01/2020 · 01/09/2021"
    assert _de(filas, "139632")["radicación, según las hojas de Comparta"] == rd.SOLO_CORTE
