"""El cruce de la auditoría Guane / Comparta: qué PDF hay de cada factura (19-11-2026).

Es la primera parte de la etapa 4 y de la pregunta central (GC-07, sección 5.12 de
`docs/DECISIONES_DEL_AUDITOR.md`): de cada factura reclamada, ¿hay un PDF con su
número, y en qué origen? La herramienta es `tools/auditoria_documental/relacionar.py`
y corre sobre la base del reconocimiento.

Lo que se comprueba aquí, con carpetas inventadas (ninguna factura ni paciente de
verdad):
- los nombres D07_<NIT>_[<prefijo>_]<número>[_<parte>].pdf se leen bien, también con
  «.pdf.pdf», y lo que no tiene esa forma no se toma por factura;
- la lista de facturas sale del CSV de la acreencia, y si hay dos listas distintas
  no se adivina: se pide --facturas;
- las sábanas de Comparta se leen por el título de cada columna;
- cada factura queda con sus PDF de cada origen, aunque estén en un ZIP de adentro;
- los demás archivos de un ZIP de una sola factura se le anotan a ella;
- con la etapa 2, salen las páginas y la fecha de cada PDF dentro de su ZIP;
- los originales y la base no cambian;
- el resumen para el chat no trae nombres de archivo (GC-03).
"""

from __future__ import annotations

import csv
import hashlib
import io
import os
import re
import sqlite3
import sys
import zipfile
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools" / "auditoria_documental"))
import procesar as pr  # noqa: E402
import reconocimiento as rc  # noqa: E402
import relacionar as rl  # noqa: E402

pymupdf = pytest.importorskip("pymupdf")
openpyxl = pytest.importorskip("openpyxl")

_PACIENTE = "JUAN PEREZ"
_NIT = "804006936"
_ACREENCIA = (2021, 9, 23, 22, 30, 0)
_RECURSO = (2022, 11, 8, 10, 0, 0)


def _pdf(paginas: int = 1, texto: str = "DOCUMENTO DE PRUEBA INVENTADO") -> bytes:
    doc = pymupdf.open()
    for i in range(paginas):
        doc.new_page().insert_text((72, 72), f"{texto} {i + 1}", fontsize=11)
    return doc.tobytes()


def _zip(miembros: dict[str, bytes], fecha=_RECURSO) -> bytes:
    datos = io.BytesIO()
    with zipfile.ZipFile(datos, "w") as z:
        for nombre, contenido in miembros.items():
            z.writestr(zipfile.ZipInfo(nombre, date_time=fecha), contenido)
    return datos.getvalue()


_FACTURAS = [
    # prefijo, número, fecha, valor, reclamado
    ("", "139632", "2/01/2019", 51500, 51500),
    ("", "139700", "3/01/2019", 20000, 20000),
    ("CGU", "183132", "31/07/2021", 43471170, 2413535),
    ("", "150000", "5/05/2021", 30000, 30000),
]


def _csv(facturas=_FACTURAS) -> bytes:
    salida = io.StringIO()
    w = csv.writer(salida, delimiter=";", lineterminator="\r\n")
    w.writerow(
        [
            "TipoReclamacion",
            "TipoIdentificacion",
            "NumeroIdentificacion",
            "DigitoVerificacion",
            "NombreRazonSocial",
            "PrefijoNumeroFactura",
            "NumeroFactura",
            "FechaFactura",
            "ValorFactura",
            "ValorReclamado",
        ]
    )
    for prefijo, numero, fecha, valor, reclamado in facturas:
        w.writerow(
            ["D07", "NI", _NIT, "2", "CLINICA DE PRUEBA", prefijo, numero, fecha, valor, reclamado]
        )
    return salida.getvalue().encode("utf-8")


# Lo que dice la sábana del recurso de cada factura: pagos, glosas, aceptado, código, observación.
_RECURSO_POR_FACTURA = {
    "139632": (
        0,
        51500,
        0,
        "8.1",
        "2. OBSERVACIÓN RECURSO CA. TÉCNICA: SE EVIDENCIA QUE EL ACREEDOR APORTA SOPORTES, LOS CUALES CORRESPODEN A LISTADOS DE RADICACION MAS NO APORTAN LOS DOCUMENTOS REQUERIDOS",
    ),
    "139700": (
        20000,
        0,
        0,
        "",
        "2. OBSERVACIÓN RECURSO CA. TÉCNICA: DESDE EL AREA TECNICA NO SE EMITE NINGUN PRONUNCIAMIENTO RESPECTO AL ITEM",
    ),
    "183132": (
        0,
        0,
        2413535,
        "",
        "2. OBSERVACIÓN RECURSO CA. TÉCNICA: DESDE EL AREA TECNICA NO SE EMITE NINGUN PRONUNCIAMIENTO RESPECTO AL ITEM",
    ),
    "150000": (
        0,
        30000,
        0,
        "8.1",
        "SI BIEN EL ACREEDOR PRESENTO RECURSO DE REPOSICION CONTRA LA CALIFICACION Y GRADUACION, PARA ESTE ITEM NO FUERON APORTADOS SOPORTES PARA SU ESTUDIO Y VALIDACION",
    ),
}


def _sabana(ruta: Path, acreencia: str, del_recurso: bool) -> None:
    """Una sábana inventada con la misma forma que las de Comparta."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append([f"Reporte Sabana de Calificacion Acreencia Número: {acreencia}"])
    ws.append([])
    ws.append(
        [
            "Acreencia:",
            acreencia,
            "Tipo de Deuda:",
            "D07 - DEUDAS PRESTADORES DE SERVICIOS DE SALUD",
        ]
    )
    ws.append(["Nombre:", "CLINICA DE PRUEBA", "Dirección:", "CALLE INVENTADA"])
    ws.append(["Identificación:", _NIT, "Ciudad:", "CIUDAD DE PRUEBA"])
    ws.append([])
    ws.append([])
    ws.append(
        [
            "Item",
            "Concepto",
            "Valor Titulo",
            "Valor Reclamado",
            "Glosas Medicas Contabilizadas",
            "Descuentos Financieros",
            None,
            None,
            "Valor Pagos",
            "Valor Glosas",
            "Valor Aceptado",
            "Codigo Glosas",
            "Observacion",
        ]
    )
    ws.append([None, None, None, None, None, "Tipo", "Comprobante", "Fecha"])
    for item, (prefijo, numero, _fecha, valor, reclamado) in enumerate(_FACTURAS, 1):
        concepto = f"{prefijo}-{numero}" if prefijo else numero
        if del_recurso:
            pagos, glosas, aceptado, codigo, observacion = _RECURSO_POR_FACTURA[numero]
        else:
            pagos, glosas, aceptado, codigo, observacion = (1000, 0, 0, None, None)
        ws.append(
            [
                item,
                concepto,
                valor,
                reclamado,
                0,
                "PAGO",
                f"G-{item}",
                "07/09/2020",
                pagos,
                glosas,
                aceptado,
                codigo,
                observacion,
            ]
        )
        ws.append([None, None, None, None, None, "RETENCION", f"RT-{numero}", "01/01/2019"])
    ws.append([])
    ws.append(["Valor Titulo o Factura:", None, None, None, None, sum(f[3] for f in _FACTURAS)])
    ws.append(["Valor Aceptado:", None, None, None, None, 2413535 if del_recurso else 0])
    wb.save(ruta)


@pytest.fixture
def auditoria(tmp_path):
    """Dos orígenes inventados como las dos descargas del caso, ya pasados por el
    reconocimiento: el 1, del recurso, y el 2, de la acreencia."""
    o1, o2 = tmp_path / "recurso", tmp_path / "acreencia"
    o1.mkdir()
    o2.mkdir()
    (o1 / "FUPRR__R07-000999.pdf").write_bytes(_pdf())
    (o1 / "D07_804006936_carpeta_08-34-58.csv").write_bytes(_csv())
    # La sábana del recurso llega dentro de un ZIP, con la notificación, como en el
    # caso real. El ZIP está dos veces.
    _sabana(tmp_path / "sabana_r07.xlsx", "R07-000999", True)
    notificacion = _zip(
        {
            "ANEXO_Sabana Calificacion Acreencia -R07-000999.xlsx": (
                tmp_path / "sabana_r07.xlsx"
            ).read_bytes()
        }
    )
    (o1 / "D07_804006936_NOTIFICACION (1).zip").write_bytes(notificacion)
    (o1 / "D07_804006936_NOTIFICACION (2).zip").write_bytes(notificacion)
    (o1 / "D07_804006936_RADICACION_CUENTAS (1).zip").write_bytes(
        _zip(
            {
                "D07_804006936_139632.pdf": _pdf(2),
                "RADICACION CUENTAS_1.pdf": _pdf(3),
                "RADICACION CUENTAS_2.pdf": _pdf(1),
                f"HISTORIA {_PACIENTE}.pdf": _pdf(1),
            }
        )
    )
    (o1 / "D07_804006936_RADICACION_CUENTAS (2).zip").write_bytes(
        _zip(
            {
                "D07_804006936_CGU_183132.pdf": _pdf(1),
                "D07_804006936_CGU_183132_1.pdf": _pdf(4),
                "D07_804006936_RADICACION_CUENTAS-2 (9).zip": _zip(
                    {"D07_804006936_139700.pdf": _pdf(1)}
                ),
            }
        )
    )
    (o1 / "D07_804006936_RADICACION_CUENTAS (3).zip").write_bytes(
        _zip(
            {
                "D07_804006936_999999.pdf": _pdf(1),
                "D07_900000000_139632.pdf": _pdf(1),
                "D07_804006936_CGU183132.pdf": _pdf(1),
                f"PACIENTE {_PACIENTE} 1098628110/D07_804006936_888888.pdf": _pdf(1),
            }
        )
    )
    # Un ZIP del recurso que no trae ningún PDF con número de factura, y una copia
    # idéntica de él, como las del caso real (4.454 ZIP, casi todos repetidos).
    sin_factura = _zip({"RADICACION CUENTAS_1.pdf": _pdf(2)})
    (o1 / "D07_804006936_RADICACION_CUENTAS (4).zip").write_bytes(sin_factura)
    (o1 / "D07_804006936_RADICACION_CUENTAS (5).zip").write_bytes(sin_factura)
    (o2 / "FUPD_D07-000999.pdf").write_bytes(_pdf())
    (o2 / "D07_804006936_carpeta_08-33-05.csv").write_bytes(_csv())
    _sabana(o2 / "Sabana Calificacion Acreencia -D07-000999.xlsx", "D07-000999", False)
    # Dos facturas distintas con el mismo PDF, byte por byte.
    compartido = _pdf(1)
    carpeta = "DOCUMENTOS SOPORTE DE LA ACREENCIA/FACTURAS 2019"
    (o2 / "D07_804006936_SOPORTES.1.zip").write_bytes(
        _zip(
            {
                f"{carpeta}/D07_804006936_139632.pdf.pdf": compartido,
                f"{carpeta}/D07_804006936_139700.pdf.pdf": compartido,
                "DOCUMENTOS SOPORTE DE LA ACREENCIA/D07_804006936_carpeta.csv": b"a;b\r\n",
            },
            fecha=_ACREENCIA,
        )
    )
    destino = tmp_path / "AUDITORIA"
    assert (
        rc.main(
            [
                "--origen",
                str(o1),
                "--origen",
                str(o2),
                "--destino",
                str(destino),
                "--muestra-lectura-mb",
                "1",
                "--sin-excel",
            ]
        )
        == 0
    )
    return o1, o2, destino


def _foto(carpeta: Path) -> dict:
    salida = {}
    for raiz, _carpetas, archivos in os.walk(carpeta):
        for a in archivos:
            p = os.path.join(raiz, a)
            salida[p] = (os.stat(p).st_mtime_ns, hashlib.sha256(Path(p).read_bytes()).hexdigest())
    return salida


def _cuentas_de_la_base(destino: Path) -> dict:
    con = sqlite3.connect(destino / "14_BASE_DE_DATOS" / rc.NOMBRE_BASE)
    tablas = [n for (n,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    cuentas = {t: con.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0] for t in tablas}
    con.close()
    return cuentas


def _resumen(destino: Path) -> str:
    r = sorted((destino / "00_CONTROL_Y_BITACORA").glob("RESUMEN_PARA_EL_CHAT_CRUCE_*.txt"))
    assert r
    return r[-1].read_text(encoding="utf-8")


def _hoja(destino: Path, nombre: str) -> list[dict]:
    excel = sorted((destino / rl.CARPETA_SALIDA).glob("RELACION_FACTURA_SOPORTE_*.xlsx"))
    assert excel
    wb = openpyxl.load_workbook(excel[-1], read_only=True)
    filas = list(wb[nombre].iter_rows(values_only=True))
    wb.close()
    return [dict(zip(filas[0], f)) for f in filas[1:]]


def _por_factura(destino: Path) -> dict[str, dict]:
    return {str(f["factura"]): f for f in _hoja(destino, "Facturas")}


def _tabla_de_origenes(texto: str) -> list[tuple[str, list[str]]]:
    """Las filas de «FACTURAS SEGÚN EN QUÉ ORÍGENES…»: (combinación, cifras)."""
    lineas = texto.splitlines()
    i = lineas.index("FACTURAS SEGÚN EN QUÉ ORÍGENES HAY UN PDF CON SU NÚMERO")
    filas = []
    for ln in lineas[i + 2 :]:
        if not ln.strip():
            break
        etiqueta, *cifras = re.split(r"\s{2,}", ln.strip())
        filas.append((etiqueta, cifras))
    return filas


# ═══════════════════════════════════════════════════════════════════════
#  1 · Los nombres, la plata y la lista de facturas
# ═══════════════════════════════════════════════════════════════════════


@pytest.mark.parametrize(
    "nombre, numero, prefijo, parte, doble",
    [
        ("D07_804006936_139632.pdf", "139632", "", None, False),
        ("D07_804006936_CGU_183132.pdf", "183132", "CGU", None, False),
        ("D07_804006936_CGU_183132_1.pdf", "183132", "CGU", 1, False),
        ("D07_804006936_166136.pdf.pdf", "166136", "", None, True),
        ("d07_804006936_cgu_183132.PDF", "183132", "CGU", None, False),
        ("CARPETA/SUB/D07_804006936_000139632.pdf", "139632", "", None, False),
    ],
)
def test_lee_el_numero_de_factura_del_nombre(nombre, numero, prefijo, parte, doble):
    dato = rl.factura_del_nombre(nombre)
    assert dato is not None
    assert (
        dato["nit"],
        dato["numero"],
        dato["prefijo"],
        dato["parte"],
        dato["doble_extension"],
    ) == (
        _NIT,
        numero,
        prefijo,
        parte,
        doble,
    )


@pytest.mark.parametrize(
    "nombre",
    [
        "D07_804006936_FACTURAS2019.pdf.pdf",
        "D07_804006936_CEDULARECLAMANTE.pdf.pdf",
        "D07_804006936_CGU183132.pdf",
        "RADICACION CUENTAS_1.pdf",
        "D07_804006936_RADICACION_CUENTAS (1).zip",
        "D07_804006936_139632.docx",
        f"HISTORIA {_PACIENTE}.pdf",
    ],
)
def test_lo_que_no_tiene_la_forma_no_se_toma_por_factura(nombre):
    assert rl.factura_del_nombre(nombre) is None


@pytest.mark.parametrize(
    "valor, pesos",
    [
        (49400, 49400),
        ("49400", 49400),
        ("49.400", 49400),
        ("$ 585,828,601", 585828601),
        ("49400,00", 49400),
        ("", None),
        ("abc", 0),
    ],
)
def test_lee_la_plata_como_venga(valor, pesos):
    assert rl._plata(valor) == pesos


def test_lee_la_lista_de_facturas_del_csv():
    facturas, alertas = rl.leer_facturas_reclamadas(_csv())
    assert alertas == []
    assert [f["numero"] for f in facturas] == ["139632", "139700", "183132", "150000"]
    cgu = facturas[2]
    assert (cgu["prefijo"], cgu["fecha_iso"], cgu["valor"], cgu["reclamado"], cgu["nit"]) == (
        "CGU",
        "2021-07-31",
        43471170,
        2413535,
        _NIT,
    )


def test_un_csv_que_no_es_la_lista_no_se_toma():
    assert rl.leer_facturas_reclamadas(b"factura;valor\r\nGUA123;100\r\n") == ([], [])


def test_avisa_si_una_factura_sale_dos_veces():
    facturas, alertas = rl.leer_facturas_reclamadas(_csv(_FACTURAS + [_FACTURAS[0]]))
    assert len(facturas) == 5
    assert alertas == ["1 números de factura aparecen más de una vez"]


# ═══════════════════════════════════════════════════════════════════════
#  2 · Las sábanas de Comparta
# ═══════════════════════════════════════════════════════════════════════


def test_lee_la_sabana_por_el_titulo_de_cada_columna(tmp_path):
    ruta = tmp_path / "sabana.xlsx"
    _sabana(ruta, "R07-000999", True)
    s = rl.leer_sabana(str(ruta))
    assert s["acreencia"] == "R07-000999"
    assert set(s["facturas"]) == {"139632", "139700", "183132", "150000"}
    cgu = s["facturas"]["183132"]
    assert (
        cgu["concepto"],
        cgu["titulo"],
        cgu["reclamado"],
        cgu["aceptado"],
        cgu["descuentos"],
    ) == (
        "CGU-183132",
        43471170,
        2413535,
        2413535,
        2,
    )
    assert s["facturas"]["139632"]["codigos"] == "8.1"
    assert s["pie"]["Valor Aceptado"] == 2413535
    assert s["alertas"] == []


def test_un_excel_que_no_es_sabana_no_se_toma(tmp_path):
    ruta = tmp_path / "otro.xlsx"
    wb = openpyxl.Workbook()
    wb.active.append(["factura", "valor"])
    wb.save(ruta)
    assert rl.leer_sabana(str(ruta)) is None


@pytest.mark.parametrize(
    "observacion, dijo",
    [
        (_RECURSO_POR_FACTURA["139632"][4], "listados de radicación, no los soportes del Anexo 5"),
        (_RECURSO_POR_FACTURA["150000"][4], "no se aportó nada para esta factura"),
        (_RECURSO_POR_FACTURA["139700"][4], "sin glosa técnica"),
        ("OTRA COSA", "otro (leer la observación de la sábana)"),
        ("", ""),
    ],
)
def test_resume_lo_que_dijo_comparta_en_el_recurso(observacion, dijo):
    assert rl.lo_que_dijo_en_el_recurso(observacion) == dijo


# ═══════════════════════════════════════════════════════════════════════
#  3 · El cruce completo
# ═══════════════════════════════════════════════════════════════════════


def test_cada_factura_queda_con_sus_pdf_de_cada_origen(auditoria):
    o1, o2, destino = auditoria
    assert rl.main(["--destino", str(destino)]) == 0
    f = _por_factura(destino)
    assert set(f) == {"139632", "139700", "CGU-183132", "150000"}
    # La 139632 está en las dos descargas: en la del recurso y, con «.pdf.pdf», en la de la acreencia.
    assert (
        f["139632"]["origen 1: PDF con su número"],
        f["139632"]["origen 2: PDF con su número"],
    ) == (1, 1)
    # La CGU-183132 tiene dos partes en el mismo ZIP del recurso.
    assert f["CGU-183132"]["origen 1: PDF con su número"] == 2
    assert f["CGU-183132"]["origen 2: PDF con su número"] == 0
    # La 139700 del recurso está en un ZIP de adentro.
    assert f["139700"]["origen 1: PDF con su número"] == 1
    assert "!/D07_804006936_139700.pdf" in f["139700"]["origen 1: dónde está (el primero)"]
    # La 150000 no está en ninguna parte, y eso se dice.
    assert f["150000"]["estado"].startswith("PENDIENTE")
    assert f["139632"]["estado"].startswith("RELACIONADO")


def test_los_demas_archivos_de_un_zip_de_una_sola_factura_se_le_anotan(auditoria):
    _o1, _o2, destino = auditoria
    assert rl.main(["--destino", str(destino)]) == 0
    f = _por_factura(destino)
    # El ZIP (1) trae la 139632 y tres archivos más.
    assert f["139632"]["origen 1: acompañantes en el mismo ZIP"] == 3
    # El ZIP de la acreencia trae dos facturas: el CSV de adentro no se le anota a ninguna.
    assert f["139632"]["origen 2: acompañantes en el mismo ZIP"] == 0
    assert f["139700"]["origen 2: acompañantes en el mismo ZIP"] == 0
    acompanantes = _hoja(destino, "Acompanantes")
    assert {a["nombre"] for a in acompanantes if a["factura"] == "139632"} == {
        "RADICACION CUENTAS_1.pdf",
        "RADICACION CUENTAS_2.pdf",
        f"HISTORIA {_PACIENTE}.pdf",
    }


def test_trae_lo_que_dijo_comparta_de_cada_factura(auditoria):
    _o1, _o2, destino = auditoria
    assert rl.main(["--destino", str(destino)]) == 0
    f = _por_factura(destino)
    assert f["139632"]["recurso: códigos de glosa"] == "8.1"
    assert f["139632"]["recurso: lo que dijo Comparta"].startswith("listados de radicación")
    assert f["150000"]["recurso: lo que dijo Comparta"] == "no se aportó nada para esta factura"
    assert f["CGU-183132"]["recurso: aceptado"] == 2413535
    assert f["139632"]["acreencia: pagos y retenciones"] == 1000
    assert f["139632"]["acreencia: saldo (título − pagos)"] == 50500


def test_lo_que_no_se_reclamo_o_es_de_otro_nit_queda_aparte(auditoria):
    _o1, _o2, destino = auditoria
    assert rl.main(["--destino", str(destino)]) == 0
    assert sorted(str(x["número en el nombre"]) for x in _hoja(destino, "PDF_sin_reclamar")) == [
        "888888",
        "999999",
    ]
    assert [x["nombre"] for x in _hoja(destino, "Con_el_NIT_sin_forma")] == [
        "D07_804006936_CGU183132.pdf"
    ]
    texto = _resumen(destino)
    assert "con otro NIT: origen 1: 1" in texto
    assert "con el número de una factura que no está en la lista: origen 1: 2" in texto


def test_el_resumen_cuenta_por_origen_y_por_la_glosa_81(auditoria):
    _o1, _o2, destino = auditoria
    assert rl.main(["--destino", str(destino)]) == 0
    texto = _resumen(destino)
    assert "FACTURAS RECLAMADAS: 4" in texto
    assert "con la glosa 8.1 (soportes): 2" in texto
    assert "trae el FUPRR: el recurso" in texto
    assert "trae el FUPD: la acreencia" in texto
    # facturas, con 8.1, sin 8.1; «en ninguno» va al final.
    assert _tabla_de_origenes(texto) == [
        ("origen 1 y origen 2", ["2", "1", "1"]),
        ("origen 1", ["1", "0", "1"]),
        ("en ninguno", ["1", "1", "0"]),
    ]
    assert "Etapa 2: no ha corrido" in texto


def test_cuenta_los_zip_que_no_traen_ningun_pdf_de_factura(auditoria):
    _o1, _o2, destino = auditoria
    assert rl.main(["--destino", str(destino)]) == 0
    texto = _resumen(destino)
    assert (
        "origen 1: 3 ZIP con una factura, 1 con varias, 4 sin ningún PDF de factura"
        " (4 archivos adentro)" in texto
    )
    assert "origen 2: 0 ZIP con una factura, 1 con varias, 0 sin ningún PDF de factura" in texto


def test_con_la_etapa_2_salen_las_paginas_y_la_fecha_de_adentro_del_zip(auditoria):
    _o1, _o2, destino = auditoria
    assert pr.main(["--destino", str(destino), "--sin-excel"]) == 0
    assert rl.main(["--destino", str(destino)]) == 0
    f = _por_factura(destino)
    assert f["139632"]["origen 1: páginas"] == 2
    assert f["139632"]["origen 1: páginas de los acompañantes"] == 5
    assert f["139632"]["origen 2: fecha en el ZIP (primera)"] == "2021-09-23 22:30:00"
    assert f["139632"]["origen 1: fecha en el ZIP (primera)"] == "2022-11-08 10:00:00"
    assert f["CGU-183132"]["origen 1: páginas"] == 5
    texto = _resumen(destino)
    assert "origen 2: 2021-09: 2" in texto
    assert "origen 1: 2022-11: 4" in texto


def test_con_la_etapa_2_cuenta_los_distintos_y_avisa_el_pdf_compartido(auditoria):
    _o1, _o2, destino = auditoria
    assert pr.main(["--destino", str(destino), "--sin-excel"]) == 0
    assert rl.main(["--destino", str(destino)]) == 0
    f = _por_factura(destino)
    assert f["139632"]["origen 2: distintos por la huella"] == 1
    assert f["CGU-183132"]["origen 1: distintos por la huella"] == 2
    # La 139632 y la 139700 traen en la acreencia el mismo PDF, byte por byte.
    assert f["139632"]["PDF idéntico al de otra factura"] == "sí: 139700"
    assert f["139700"]["PDF idéntico al de otra factura"] == "sí: 139632"
    assert not f["CGU-183132"]["PDF idéntico al de otra factura"]
    texto = _resumen(destino)
    assert (
        "PDF idénticos bajo números de factura distintos: 1 contenidos, que tocan 2 facturas"
        in texto
    )
    assert "origen 2: 2021-09: 2 (1 distintos)" in texto
    assert "2 PDF de 2 facturas reclamadas; distintos por la huella: 1" in texto
    # Los siete ZIP del recurso son cinco distintos: el (5) es copia del (4), y la
    # notificación está dos veces.
    assert "los ZIP del origen: 7, distintos por la huella: 5" in texto
    assert (
        "un mismo PDF con 2 números de factura (2 reclamadas): " in texto
        and "en el origen 2" in texto
    )


def test_sin_la_etapa_2_no_habla_de_huellas(auditoria):
    _o1, _o2, destino = auditoria
    assert rl.main(["--destino", str(destino)]) == 0
    texto = _resumen(destino)
    assert "distintos por la huella" not in texto
    assert "PDF idénticos bajo números" not in texto
    f = _por_factura(destino)
    assert f["139632"]["origen 2: distintos por la huella"] is None
    assert not f["139632"]["PDF idéntico al de otra factura"]


def test_no_toca_los_originales_ni_la_base(auditoria):
    o1, o2, destino = auditoria
    antes = (_foto(o1), _foto(o2), _cuentas_de_la_base(destino))
    assert rl.main(["--destino", str(destino)]) == 0
    assert (_foto(o1), _foto(o2), _cuentas_de_la_base(destino)) == antes


def test_la_base_se_abre_en_modo_de_solo_consulta(auditoria):
    """Así puede correr mientras la etapa 2 escribe, sin riesgo de dañarle nada."""
    _o1, _o2, destino = auditoria
    con = rl.abrir_para_consultar(destino)
    assert not isinstance(con, str)
    with pytest.raises(sqlite3.OperationalError):
        con.execute("CREATE TABLE prueba (x)")
    con.close()


def test_el_resumen_para_el_chat_no_trae_nombres_de_archivo(auditoria):
    _o1, _o2, destino = auditoria
    assert rl.main(["--destino", str(destino)]) == 0
    texto = _resumen(destino)
    for prohibido in (
        _PACIENTE,
        "1098628110",
        "HISTORIA",
        "RADICACION CUENTAS_1",
        "139632.pdf",
        "CGU_183132",
        "SOPORTES.1",
    ):
        assert prohibido not in texto, prohibido
    assert "A99_999999999_AAA999999.pdf" in texto  # la forma, sin el nombre
    # La carpeta con nombre de paciente sale enmascarada.
    assert "AAAAAAAA AAAA AAAAA 9999999999: 1 PDF de 0 facturas reclamadas" in texto


def _tabla(texto: str, titulo: str) -> list[list[str]]:
    """Las filas de una tabla del resumen: la línea de títulos y las de cifras."""
    lineas = texto.splitlines()
    i = next(n for n, ln in enumerate(lineas) if ln.startswith(titulo))
    filas = []
    for ln in lineas[i + 1 :]:
        if not ln.strip():
            break
        filas.append(re.split(r"\s{2,}", ln.strip()))
    return filas


def test_encuentra_la_sabana_del_recurso_dentro_de_un_zip_y_la_lee_una_vez(auditoria):
    _o1, _o2, destino = auditoria
    assert rl.main(["--destino", str(destino)]) == 0
    texto = _resumen(destino)
    assert "sábana del recurso (R07-000999): 4 facturas, 4 cruzan con la lista" in texto
    assert "dos sábanas distintas" not in texto
    assert "con la glosa 8.1 (soportes): 2" in texto


def test_cuenta_los_pdf_de_factura_por_la_carpeta_de_adentro_del_zip(auditoria):
    _o1, _o2, destino = auditoria
    assert rl.main(["--destino", str(destino)]) == 0
    texto = _resumen(destino)
    assert (
        "DOCUMENTOS SOPORTE DE LA ACREENCIA/FACTURAS 2019: 2 PDF de 2 facturas reclamadas" in texto
    )
    # En el recurso: 139632, las dos partes de la CGU-183132, la 139700 del ZIP de
    # adentro y la 999999, que no se reclamó.
    assert "(en la raíz del ZIP): 5 PDF de 3 facturas reclamadas" in texto


def test_la_glosa_81_segun_el_pdf_de_la_acreencia_y_lo_que_dijo_en_el_recurso(auditoria):
    """La 139632 tiene PDF en la acreencia y en el recurso llegaron listados; la 150000
    no tiene PDF y en el recurso no llegó nada. Lo reclamado y el saldo salen de la
    sábana del recurso (pagos 0 en las dos)."""
    _o1, _o2, destino = auditoria
    assert rl.main(["--destino", str(destino)]) == 0
    texto = _resumen(destino)
    assert "LA GLOSA 8.1, SEGÚN SI HAY PDF CON SU NÚMERO EN LA DESCARGA DE LA ACREENCIA" in texto
    lineas = texto.splitlines()
    i = lineas.index("  con PDF · listados de radicación, no los soportes del Anexo 5")
    assert lineas[i + 1].split() == [
        "1",
        "facturas",
        "·",
        "reclamado",
        "$51.500",
        "·",
        "en",
        "juego",
        "$51.500",
    ]
    i = lineas.index("  sin PDF · no se aportó nada para esta factura")
    assert "$30.000" in lineas[i + 1]
    assert "  total: 2 facturas · reclamado $81.500 · en juego $81.500" in lineas


def test_la_tabla_por_el_anio_de_la_factura(auditoria):
    _o1, _o2, destino = auditoria
    assert rl.main(["--destino", str(destino)]) == 0
    filas = _tabla(_resumen(destino), "FACTURAS SEGÚN EL AÑO DE LA FACTURA")
    assert filas[0] == [
        "año",
        "reclamadas",
        "origen 1",
        "origen 2",
        "sin PDF",
        "con 8.1",
        "8.1 sin PDF",
    ]
    assert filas[1:] == [
        ["2019", "2", "2", "2", "0", "1", "0"],
        ["2021", "2", "1", "0", "1", "1", "1"],
    ]


def test_la_tabla_por_anio_cabe_en_la_pantalla_del_pc():
    """Con tres orígenes y la 8.1 son siete columnas: con el ancho fijo de antes, la tabla
    pasaba de 100 columnas y se partía en la pantalla del PC (19-11)."""
    titulos = [
        "reclamadas",
        "origen 1",
        "origen 2",
        "origen 3",
        "sin PDF",
        "con 8.1",
        "8.1 sin PDF",
    ]
    filas = [
        ("2019", [622, 519, 519, 0, 103, 202, 96]),
        ("2020", [2118, 687, 684, 0, 1431, 567, 469]),
        ("sin fecha", [3, 0, 0, 0, 3, 0, 0]),
    ]
    lineas = rl.tabla_de_cifras("año", titulos, filas)
    assert max(len(x) for x in lineas) <= 100
    assert [re.split(r"\s{2,}", x.strip()) for x in lineas] == [
        ["año", *titulos],
        ["2019", "622", "519", "519", "0", "103", "202", "96"],
        ["2020", "2.118", "687", "684", "0", "1.431", "567", "469"],
        ["sin fecha", "3", "0", "0", "0", "3", "0", "0"],
    ]


def test_deja_la_bitacora_y_la_copia_del_programa(auditoria):
    _o1, _o2, destino = auditoria
    assert rl.main(["--destino", str(destino)]) == 0
    bitacora = (destino / "00_CONTROL_Y_BITACORA" / "BITACORA_PROCESAMIENTO.md").read_text(
        encoding="utf-8"
    )
    assert "Etapa 4, primera parte: qué PDF hay de cada factura" in bitacora
    assert list((destino / "13_HERRAMIENTAS_Y_SCRIPTS").glob(f"relacionar_{rl.VERSION}_*.py"))


# ═══════════════════════════════════════════════════════════════════════
#  4 · Cuando no se puede seguir
# ═══════════════════════════════════════════════════════════════════════


def test_si_hay_dos_listas_distintas_no_adivina(auditoria, capsys):
    o1, o2, destino = auditoria
    (o1 / "D07_804006936_carpeta_08-34-58.csv").write_bytes(_csv(_FACTURAS[:2]))
    assert rl.main(["--destino", str(destino)]) == 2
    assert "listas de facturas distintas" in capsys.readouterr().out
    assert not list((destino / rl.CARPETA_SALIDA).glob("RELACION_FACTURA_SOPORTE_*"))
    lista = o2 / "D07_804006936_carpeta_08-33-05.csv"
    assert rl.main(["--destino", str(destino), "--facturas", str(lista)]) == 0
    assert "FACTURAS RECLAMADAS: 4" in _resumen(destino)


def test_sin_la_lista_de_facturas_no_sigue(auditoria, capsys):
    o1, o2, destino = auditoria
    for o in (o1, o2):
        for c in o.glob("*.csv"):
            c.write_bytes(b"otra;cosa\r\n1;2\r\n")
    assert rl.main(["--destino", str(destino)]) == 2
    assert "--facturas" in capsys.readouterr().out


def test_sin_la_base_del_reconocimiento_no_hace_nada(tmp_path, capsys):
    destino = tmp_path / "VACIO"
    destino.mkdir()
    assert rl.main(["--destino", str(destino)]) == 2
    assert "Primero se corre RECONOCIMIENTO_AUDITORIA" in capsys.readouterr().out
    assert list(destino.iterdir()) == []


def test_sin_sabanas_hace_el_cruce_igual(auditoria):
    o1, o2, destino = auditoria
    for o in (o1, o2):
        for s in [*o.glob("*Sabana*.xlsx"), *o.glob("*NOTIFICACION*.zip")]:
            s.unlink()
    assert rl.main(["--destino", str(destino)]) == 0
    texto = _resumen(destino)
    assert "sábana del recurso: no se encontró" in texto
    assert "con la glosa 8.1" not in texto
    assert _por_factura(destino)["139632"]["origen 1: PDF con su número"] == 1


def test_el_bot_de_windows_busca_el_python_del_motor_y_conserva_crlf():
    crudo = (RAIZ / "tools" / "RELACIONAR_AUDITORIA.cmd").read_bytes()
    assert not crudo.replace(b"\r\n", b"").count(b"\n")
    texto = crudo.decode("utf-8")
    assert "venv\\Scripts\\python.exe" in texto
    assert "tools\\auditoria_documental\\relacionar.py %*" in texto
    assert "sesion normal" in texto.lower()
    assert "pause" in texto


# ── El archivo de facturación de la Clínica (09-12-2026) ─────────────────────


@pytest.mark.parametrize(
    "nombre,numero",
    [
        ("139632.pdf", "139632"),
        ("CGU183478.pdf", "183478"),
        ("cgu-183478_2.pdf", "183478"),
        ("CGU 183478.PDF", "183478"),
        ("CONSOLIDADO FACTURACION/FACTURAS/139632.pdf", "139632"),
        ("139632.pdf.pdf", "139632"),
        # La forma de la acreencia no es del archivo de la Clínica: la cuenta `relacionar`.
        ("D07_804006936_139632.pdf", None),
        ("D07_804006936_CGU_183132_1.pdf", None),
        # Ni otros nombres que traen un número.
        ("RADICACION CUENTAS_1.pdf", None),
        ("HISTORIA 150000.pdf", None),
        ("1396321.pdf", None),
        ("13963.pdf", None),
        ("139632.zip", None),
    ],
)
def test_reconoce_el_pdf_con_solo_el_numero_de_la_factura(nombre, numero):
    assert rl.factura_con_solo_el_numero(nombre) == numero


def test_los_pdf_con_solo_el_numero_son_los_de_fuera_de_la_acreencia():
    def doc(nombre, origen, tamano=10, extension="pdf"):
        return {"nombre": nombre, "origen": origen, "tamano": tamano, "extension": extension}

    docs = [
        doc("139632.pdf", 4),
        doc("CGU183478.pdf", 4),
        doc("150000.pdf", 2),  # en la descarga de la acreencia: no es de la Clínica
        doc("139700.pdf", 4),  # no está entre las buscadas
        doc("183479.pdf", 4, tamano=0),  # vacío
        doc("D07_804006936_139632.pdf", 4),  # la forma de la acreencia
    ]
    hallados = rl.pdfs_con_solo_el_numero(docs, {"139632", "183478", "150000", "183479"}, {2})
    assert {n: [d["nombre"] for d in v] for n, v in hallados.items()} == {
        "139632": ["139632.pdf"],
        "183478": ["CGU183478.pdf"],
    }
