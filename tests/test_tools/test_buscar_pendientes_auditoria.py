"""La búsqueda de las facturas pendientes por otros caminos (auditoría Guane / Comparta, 20-11).

Yesid lo pidió así: «revisar bien en esta rutas [las partes D07_804006936_SOPORTES.1 a .5
y el PDF suelto de SoportesDetalle] si de esas 609 que quedaron pendientes se puede
encontrar algo cualquier archivo y con nombre de su pdf nos sirve». La herramienta es
`tools/auditoria_documental/buscar_pendientes.py`. Solo lee la base de las etapas 1, 2 y 5.

Lo que se comprueba aquí, con carpetas inventadas (ninguna factura ni paciente de verdad):
- las pendientes son las de la 8.1 sin un PDF con su número en la descarga de la
  acreencia; con --todas, todas las que no lo tienen;
- el número se encuentra en cualquier nombre: un PDF con otro nombre, una carpeta de
  adentro del ZIP, una carpeta dentro de un ZIP de adentro;
- se encuentra en el texto, también dentro del PDF de otra factura, y lo que sale en
  una lista (la resolución, un listado) se cuenta aparte;
- un PDF con forma de factura y un número parecido se anota como posible error de
  digitación;
- el inventario de los archivos de la descarga de la acreencia;
- no toca los originales ni la base, y el resumen para el chat no trae nombres (GC-03);
- (16-12) el número que Chrome pone en «Sin confirmar 123456.crdownload» no es una factura.
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools" / "auditoria_documental"))
import buscar_pendientes as bp  # noqa: E402
import procesar as pr  # noqa: E402
import reconocimiento as rc  # noqa: E402

from .test_relacionar_auditoria import (  # noqa: E402
    _PACIENTE,
    _csv,
    _cuentas_de_la_base,
    _foto,
    _pdf,
    _sabana,
    _zip,
)

pymupdf = pytest.importorskip("pymupdf")
openpyxl = pytest.importorskip("openpyxl")

_ENERO_2022 = (2022, 1, 15, 10, 0, 0)
_VARIOS = "EPICRISIS DE PRUEBA\nPACIENTE DE PRUEBA\nCORRESPONDE A LA FACTURA No. 150000"


def _escaneado() -> bytes:
    """Un PDF que solo trae una imagen: no tiene texto digital."""
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 20, 20), False)
    pix.clear_with(200)
    doc = pymupdf.open()
    doc.new_page().insert_image(pymupdf.Rect(50, 50, 250, 250), stream=pix.tobytes("png"))
    return doc.tobytes()


def _armar(
    tmp_path: Path, con_139700: bool = True, con_139632_en_la_acreencia: bool = True
) -> tuple[Path, Path, Path]:
    """Las dos descargas, inventadas y pasadas por las etapas 1 y 2.
    - 139632 (8.1): su PDF en el recurso y en la parte SOPORTES.1 de la acreencia: no
      queda pendiente, salvo que `con_139632_en_la_acreencia` sea falso.
    - 150000 (8.1): sin PDF con su número. En la parte SOPORTES.3 hay un PDF con su
      número en otro nombre y una carpeta con su número. En la SOPORTES.4, un ZIP de
      adentro con su número, que trae una carpeta con su número y un PDF sin él. Suelto,
      un PDF con su número en otro nombre. El PDF de la CGU-183132 lo nombra en el texto.
      Hay un PDF suelto con la forma de factura y el número 150001.
    - 139700 (sin 8.1): con su PDF, salvo que `con_139700` sea falso.
    - El listado de radicación del recurso nombra las cuatro."""
    o1, o2 = tmp_path / "recurso", tmp_path / "acreencia"
    o1.mkdir()
    o2.mkdir()
    (o1 / "FUPRR__R07-000999.pdf").write_bytes(_pdf())
    (o1 / "D07_804006936_carpeta_08-34-58.csv").write_bytes(_csv())
    _sabana(o1 / "Sabana Calificacion Acreencia -R07-000999.xlsx", "R07-000999", True)
    (o1 / "D07_804006936_RADICACION_CUENTAS (1).zip").write_bytes(
        _zip(
            {
                "D07_804006936_139632.pdf": _pdf(2),
                "RADICACION CUENTAS_1.pdf": _pdf(
                    1, "RELACION DE FACTURAS RADICADAS: 139632 - 139700 - 150000 - CGU 183132"
                ),
            }
        )
    )
    (o2 / "FUPD_D07-000999.pdf").write_bytes(_pdf())
    (o2 / "D07_804006936_carpeta_08-33-05.csv").write_bytes(_csv())
    _sabana(o2 / "Sabana Calificacion Acreencia -D07-000999.xlsx", "D07-000999", False)
    detalle = o2 / "SoportesDetalle"
    detalle.mkdir()
    parte1 = {"D07_804006936_CGU_183132.pdf": _pdf(1, _VARIOS)}
    if con_139632_en_la_acreencia:
        parte1["D07_804006936_139632.pdf"] = _pdf(3)
    if con_139700:
        parte1["D07_804006936_139700.pdf"] = _pdf(1)
    (detalle / "D07_804006936_SOPORTES.1.zip").write_bytes(_zip(parte1, fecha=_ENERO_2022))
    (detalle / "D07_804006936_SOPORTES.3.zip").write_bytes(
        _zip(
            {
                f"FACTURAS 2021/HISTORIA 150000 {_PACIENTE}.pdf": _pdf(2),
                "FACTURAS 2021/150000/EPICRISIS.pdf": _pdf(1),
                "FACTURAS 2021/ESCANEADO.pdf": _escaneado(),
            },
            fecha=_ENERO_2022,
        )
    )
    (detalle / "D07_804006936_SOPORTES.4.zip").write_bytes(
        _zip(
            {"ANEXOS 150000.zip": _zip({"ORDEN.pdf": _pdf(1), "150000_HC/NOTA.pdf": _pdf(1)})},
            fecha=_ENERO_2022,
        )
    )
    (detalle / "D07_804006936_150001.pdf.pdf").write_bytes(_pdf(1))
    (detalle / "SOPORTE FACTURA 150000.pdf").write_bytes(_pdf(1, "VALOR 150000 PESOS DE PRUEBA"))
    # Un ZIP con el nombre de un paciente: en el chat sale enmascarado (GC-03).
    (detalle / f"{_PACIENTE}.zip").write_bytes(_zip({"NOTA.pdf": _pdf(1)}, fecha=_ENERO_2022))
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
    assert pr.main(["--destino", str(destino), "--sin-excel"]) == 0
    return o1, o2, destino


@pytest.fixture
def caso(tmp_path):
    return _armar(tmp_path)


def _resumen(destino: Path) -> str:
    r = sorted((destino / "00_CONTROL_Y_BITACORA").glob("RESUMEN_PARA_EL_CHAT_PENDIENTES_*.txt"))
    assert r
    return r[-1].read_text(encoding="utf-8")


def _hoja(destino: Path, nombre: str) -> list[dict]:
    excel = sorted(
        (destino / "08_CRUCE_DEMANDA_FACTURAS_SOPORTES").glob("PENDIENTES_BUSQUEDA_*.xlsx")
    )
    assert excel
    wb = openpyxl.load_workbook(excel[-1], read_only=True)
    filas = list(wb[nombre].iter_rows(values_only=True))
    wb.close()
    return [dict(zip(filas[0], f)) for f in filas[1:]]


def _correr(destino: Path, *mas: str) -> int:
    return bp.main(["--destino", str(destino), *mas])


# ═══════════════════════════════════════════════════════════════════════
#  1 · Las piezas
# ═══════════════════════════════════════════════════════════════════════


def test_saca_los_numeros_de_un_nombre_o_de_un_texto():
    assert [n for n, _i, _f in bp.numeros_en("FE0150000-1.pdf")] == ["150000", "1"]
    # Un valor con puntos no es un número de factura.
    assert "150000" not in [n for n, _i, _f in bp.numeros_en("TOTAL $150.000")]


@pytest.mark.parametrize(
    "numero, candidatos, esperado",
    [
        ("150001", {"150000"}, [("150000", "un dígito cambiado")]),
        ("161171", {"161117"}, [("161117", "dos dígitos al revés")]),
        ("1611710", {"161171"}, [("161171", "un dígito de más en el nombre")]),
        ("16117", {"161171"}, [("161171", "un dígito de menos en el nombre")]),
        ("999999", {"161171"}, []),
        ("161171", {"161171"}, []),  # el mismo número no es «parecido»
    ],
)
def test_los_numeros_parecidos_son_un_error_de_digitacion(numero, candidatos, esperado):
    assert bp.parecidos(numero, candidatos) == esperado


def test_el_nombre_para_el_chat_deja_ver_solo_lo_de_comparta():
    nit = "804006936"
    assert (
        bp.nombre_para_el_chat("SoportesDetalle/D07_804006936_SOPORTES.3.zip", nit)
        == "SoportesDetalle/D07_804006936_SOPORTES.3.zip"
    )
    assert (
        bp.nombre_para_el_chat(f"FACTURAS 2021/HISTORIA 150000 {_PACIENTE}.pdf", nit)
        == "FACTURAS 2021/AAAAAAAA 999999 AAAA AAAAA.pdf"
    )


# ═══════════════════════════════════════════════════════════════════════
#  2 · La corrida
# ═══════════════════════════════════════════════════════════════════════


def test_las_pendientes_son_las_de_la_81_sin_pdf_en_la_acreencia(caso):
    _o1, _o2, destino = caso
    assert _correr(destino) == 0
    filas = _hoja(destino, "Pendientes")
    assert [str(f["factura"]) for f in filas] == ["150000"]
    assert filas[0]["en juego"] == 30000
    lineas = _resumen(destino).splitlines()
    assert "LAS PENDIENTES: 1 facturas con la glosa 8.1" in lineas
    assert "  sin un PDF con su número en la descarga de la acreencia (origen 2)" in lineas


def test_con_todas_busca_tambien_las_que_no_tienen_la_81(tmp_path):
    _o1, _o2, destino = _armar(tmp_path, con_139700=False)
    assert _correr(destino) == 0
    assert [str(f["factura"]) for f in _hoja(destino, "Pendientes")] == ["150000"]
    assert _correr(destino, "--todas") == 0
    assert sorted(str(f["factura"]) for f in _hoja(destino, "Pendientes")) == ["139700", "150000"]


def test_encuentra_el_numero_en_cualquier_nombre(caso):
    _o1, _o2, destino = caso
    assert _correr(destino) == 0
    hallados = {(str(h["adentro del ZIP"]), h["qué es"]) for h in _hoja(destino, "Por_el_nombre")}
    assert hallados == {
        (f"FACTURAS 2021/HISTORIA 150000 {_PACIENTE}.pdf", "un PDF con otro nombre"),
        ("FACTURAS 2021/150000/EPICRISIS.pdf", "dentro de una carpeta con su número"),
        ("ANEXOS 150000.zip", "un ZIP con su número"),
        # Lo de adentro del ZIP se busca en su ruta dentro de él: ORDEN.pdf no cuenta.
        ("ANEXOS 150000.zip!/150000_HC/NOTA.pdf", "dentro de una carpeta con su número"),
        ("None", "un PDF con otro nombre"),  # el suelto, fuera de los ZIP
    }
    fila = _hoja(destino, "Pendientes")[0]
    assert fila["archivos con su número en el nombre"] == 5
    assert fila["estado"] == "HAY ALGO CON SU NÚMERO: abrir y revisar"
    texto = _resumen(destino)
    assert "  facturas pendientes con algún archivo que lleva su número: 1 (en juego $30.000)" in (
        texto.splitlines()
    )


def test_la_que_tiene_su_pdf_solo_en_el_recurso_sigue_pendiente(tmp_path):
    """El PDF de la descarga del recurso no prueba lo que se entregó con la acreencia."""
    _o1, _o2, destino = _armar(tmp_path, con_139632_en_la_acreencia=False)
    assert _correr(destino) == 0
    filas = {str(f["factura"]): f for f in _hoja(destino, "Pendientes")}
    assert sorted(filas) == ["139632", "150000"]
    assert filas["139632"]["PDF con su número en otro origen"] == "origen 1"
    assert filas["139632"]["estado"] == "TIENE SU PDF EN OTRO ORIGEN: revisar si sirve"
    assert "  con su PDF (forma de factura) en otro origen: 1 (origen 1: 1)" in (
        _resumen(destino).splitlines()
    )


def test_un_numero_muy_corto_no_se_busca(caso, monkeypatch):
    """Un número corto sale en cualquier nombre o fecha: no se busca, y se dice."""
    _o1, _o2, destino = caso
    monkeypatch.setattr(bp, "MIN_CIFRAS", 7)
    assert _correr(destino) == 0
    assert _hoja(destino, "Por_el_nombre") == []
    assert (
        "  con un número de menos de 7 cifras, que no se busca porque sale en cualquier parte: 1"
        in _resumen(destino).splitlines()
    )


def test_encuentra_el_numero_en_el_texto_y_dice_de_que_factura_es_el_pdf(caso):
    _o1, _o2, destino = caso
    assert _correr(destino) == 0
    filas = [f for f in _hoja(destino, "En_el_texto") if f["es una lista"] == "no"]
    del_183132 = [f for f in filas if f["el documento es el PDF de la factura"] == "183132"]
    assert len(del_183132) == 1
    assert del_183132[0]["«factura» al lado del número"] == "sí"
    assert del_183132[0]["página"] == 1
    assert "FACTURA NO. 150000" in del_183132[0]["el texto alrededor del número"]
    # El mismo número como un valor, sin «factura» al lado: sale, pero marcado.
    (valor,) = [f for f in filas if f["nombre"] == "SOPORTE FACTURA 150000.pdf"]
    assert valor["«factura» al lado del número"] == "no"
    assert "con la palabra «factura» al lado del número: 1" in _resumen(destino)


def test_lo_que_sale_en_una_lista_se_cuenta_aparte(caso, monkeypatch):
    """El listado de radicación nombra las cuatro facturas: con el umbral en 3 es una
    lista, no un soporte."""
    _o1, _o2, destino = caso
    assert _correr(destino) == 0
    sin_umbral = [
        f for f in _hoja(destino, "En_el_texto") if f["nombre"] == "RADICACION CUENTAS_1.pdf"
    ]
    assert [f["es una lista"] for f in sin_umbral] == ["no"]
    monkeypatch.setattr(bp, "LISTA_DESDE", 3)
    assert _correr(destino) == 0
    del_listado = [
        f for f in _hoja(destino, "En_el_texto") if f["nombre"] == "RADICACION CUENTAS_1.pdf"
    ]
    assert [f["es una lista"] for f in del_listado] == ["sí (resolución, listado o relación)"]
    assert del_listado[0]["facturas reclamadas que nombra el documento"] == 4
    assert (
        "  listas (documentos que nombran 3 o más facturas reclamadas): 1"
        in _resumen(destino).splitlines()
    )


def test_un_numero_parecido_queda_como_posible_error_de_digitacion(caso):
    _o1, _o2, destino = caso
    assert _correr(destino) == 0
    (p,) = _hoja(destino, "Parecidos")
    assert (str(p["factura buscada"]), str(p["número del nombre"]), p["la diferencia"]) == (
        "150000",
        "150001",
        "un dígito cambiado",
    )
    assert "SoportesDetalle/D07_804006936_150001.pdf.pdf" in p["dónde"]
    assert "posible error de digitación): tocan 1 pendientes" in _resumen(destino)


def test_hace_el_inventario_de_los_archivos_de_la_acreencia(caso):
    _o1, _o2, destino = caso
    assert _correr(destino) == 0
    filas = {f["archivo"]: f for f in _hoja(destino, "Archivos_de_los_origenes")}
    assert filas["SoportesDetalle/D07_804006936_SOPORTES.4.zip"]["archivos adentro"] == 3
    parte3 = filas["SoportesDetalle/D07_804006936_SOPORTES.3.zip"]
    assert parte3["archivos adentro"] == 3
    assert parte3["PDF con otro nombre"] == 3
    assert parte3["facturas buscadas por el nombre"] == 1
    parte1 = filas["SoportesDetalle/D07_804006936_SOPORTES.1.zip"]
    assert parte1["PDF de factura reclamada"] == 3
    suelto = filas["SoportesDetalle/D07_804006936_150001.pdf.pdf"]
    assert suelto["PDF con forma de factura, no reclamada"] == 1
    lineas = _resumen(destino).splitlines()
    i = lineas.index("  SoportesDetalle/D07_804006936_SOPORTES.3.zip")
    assert lineas[i + 1 : i + 5] == [
        "      3 archivos adentro (3 distintos) · vacíos: 0",
        "      PDF de facturas reclamadas: 0 · de números fuera de la lista: 0 · con otro nombre: 3",
        "      fecha adentro del ZIP: 2022-01: 3",
        "      pendientes por el nombre: 1 · con un número parecido en el nombre: 0",
    ]
    # El PDF suelto con forma de factura y un número que no está en la lista (en el chat
    # sale enmascarado) se parece al de una pendiente.
    j = lineas.index("  SoportesDetalle/D07_804006936_999999.pdf.pdf")
    assert lineas[j + 1 : j + 3] == [
        "      suelto: PDF con forma de factura, de un número que no está en la lista",
        "      vacío: no · pendientes por el nombre: 0 · se parece al de una pendiente: sí",
    ]


def test_dice_donde_no_se_pudo_buscar_por_falta_de_texto(caso):
    _o1, _o2, destino = caso
    assert _correr(destino) == 0
    sin_texto = _hoja(destino, "Sin_texto")
    assert [f["nombre"] for f in sin_texto] == ["ESCANEADO.pdf"]
    assert "  páginas sin texto, donde no se pudo buscar: 1, de 1 documentos (hoja Sin_texto)" in (
        _resumen(destino).splitlines()
    )


def test_no_toca_los_originales_ni_la_base(caso):
    o1, o2, destino = caso
    antes = (_foto(o1), _foto(o2), _cuentas_de_la_base(destino))
    assert _correr(destino) == 0
    assert (_foto(o1), _foto(o2), _cuentas_de_la_base(destino)) == antes


def test_el_resumen_para_el_chat_no_trae_nombres_ni_numeros(caso):
    _o1, _o2, destino = caso
    assert _correr(destino) == 0
    texto = _resumen(destino)
    for prohibido in (_PACIENTE, "HISTORIA", "EPICRISIS.pdf", "ANEXOS 150000", "150000", "150001"):
        assert prohibido not in texto, prohibido
    assert "  SoportesDetalle/AAAA AAAAA.zip" in texto.splitlines()
    # La pantalla del PC tiene unas 100 columnas. La ruta de la base depende del PC.
    assert all(len(x) <= 100 for x in texto.splitlines() if not x.startswith("Base: "))
    assert all(x == x.rstrip() for x in texto.splitlines())


def test_sin_la_etapa_2_no_sigue(tmp_path, capsys):
    o1 = tmp_path / "recurso"
    o1.mkdir()
    (o1 / "D07_804006936_carpeta.csv").write_bytes(_csv())
    destino = tmp_path / "AUDITORIA"
    assert (
        rc.main(
            [
                "--origen",
                str(o1),
                "--destino",
                str(destino),
                "--sin-excel",
                "--muestra-lectura-mb",
                "1",
            ]
        )
        == 0
    )
    assert _correr(destino) == 2
    assert "falta la etapa 2" in capsys.readouterr().out


def test_deja_la_bitacora_y_la_copia_de_los_programas(caso):
    _o1, _o2, destino = caso
    assert _correr(destino) == 0
    bitacora = (destino / "00_CONTROL_Y_BITACORA" / "BITACORA_PROCESAMIENTO.md").read_text(
        encoding="utf-8"
    )
    assert "Etapa 4, segunda parte: las facturas pendientes, por otros caminos" in bitacora
    copias = {p.name.split("_")[0] for p in (destino / "13_HERRAMIENTAS_Y_SCRIPTS").glob("*.py")}
    assert {"buscar", "relacionar", "leer", "reconocimiento"} <= copias


def test_el_bot_de_windows_busca_el_python_del_motor_y_conserva_crlf():
    crudo = (RAIZ / "tools" / "BUSCAR_PENDIENTES_AUDITORIA.cmd").read_bytes()
    assert not crudo.replace(b"\r\n", b"").count(b"\n")
    texto = crudo.decode("ascii")
    assert "venv\\Scripts\\python.exe" in texto
    assert "tools\\auditoria_documental\\buscar_pendientes.py %*" in texto
    assert "sesion normal" in texto.lower()
    assert "pause" in texto


def test_la_base_se_abre_en_modo_de_solo_consulta(caso):
    _o1, _o2, destino = caso
    import relacionar as rl

    con = rl.abrir_para_consultar(destino)
    assert not isinstance(con, str)
    with pytest.raises(sqlite3.OperationalError):
        con.execute("CREATE TABLE prueba (x)")
    con.close()


@pytest.mark.parametrize(
    "nombre, cuenta",
    [
        ("Sin confirmar 150000.crdownload", False),
        ("Unconfirmed 150000.crdownload", False),
        ("sin confirmar 150000.CRDOWNLOAD", False),
        ("HISTORIA 150000.xlsx.crdownload", True),
        ("ANEXOS 150000.zip", True),
    ],
)
def test_el_numero_que_pone_chrome_no_es_una_factura(nombre, cuenta):
    """Del NAS de Comparta llegaron 281 descargas con el nombre que Chrome le pone a lo que
    nadie confirmó. Ese número lo pone Chrome al azar: no se busca como factura."""
    zip_ = {
        "archivo_id": 1,
        "origen": 5,
        "archivo": f"ENLACE_01/{nombre}",
        "ruta_interna": "",
        "nombre": nombre,
        "extension": "zip",
        "tamano": 10,
        "nivel": 0,
        "es_zip": True,
    }
    hallados = bp.por_el_nombre([], [zip_], {"150000"}, "804006936")
    assert bool(hallados) is cuenta
