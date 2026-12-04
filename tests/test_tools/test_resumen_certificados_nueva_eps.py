"""El Excel resumido de los certificados de radicación de NUEVA EPS
(tools/resumen_certificados_nueva_eps.py). Lo pidió Yesid el 03-12-2026: «que sea mas
entendible y sin tantas hojas ojala con una buena tabla dinamica».

El consolidado de estas pruebas lo arma el consolidado de verdad
(tools/consolidar_certificados_nueva_eps.py), con certificados ya leídos: así, si el
consolidado cambia una hoja o una columna, estas pruebas lo dicen.

Los lotes 23852, 23866 y 23897 son reales, del 03-12-2026: el vacío, el que sí quedó
radicado con sus 24 facturas y $ 6.840.642, y el que las trae como NO RADICADAS. El
24293 también: su certificado suma $ 26.490.307 y Mis Radicaciones dice $ 23.304.783.
Los nombres de quienes radicaron no van: aquí son «[USUARIO]».
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import openpyxl
import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import consolidar_certificados_nueva_eps as cons  # noqa: E402
import descargar_certificados_nueva_eps as bot  # noqa: E402
import resumen_certificados_nueva_eps as resumen  # noqa: E402

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
USUARIO = "[USUARIO]"


def _cert(
    lote: str,
    radicadas: list | None = None,
    no_radicadas: list[tuple[str, str]] | None = None,
    fecha: datetime | None = None,
    **mas,
) -> cons.Certificado:
    """Un certificado ya leído. Sin facturas y sin fecha es uno vacío."""
    filas = [
        fila
        if isinstance(fila, cons.FilaRadicada)
        else cons.FilaRadicada(f"FMED{lote}{i}", fila[0], Decimal(fila[1]))
        for i, fila in enumerate(radicadas or [])
    ]
    fuera = [
        cons.FilaNoRadicada(factura, Decimal(valor), f"{factura} E.S.E. HOSPITAL $ {valor}")
        for factura, valor in (no_radicadas or [])
    ]
    datos = dict(
        archivo=f"{lote}\\Certificado_Radicacion_{lote}_x.pdf",
        lote=lote,
        lote_del_nombre=lote,
        fecha=fecha,
        fecha_texto=f"{fecha:%m/%d/%Y}" if fecha else "",
        cantidad=len(filas) + len(fuera) or None,
        total=sum((f.valor for f in filas), Decimal(0)) if filas else None,
        usuario=USUARIO,
        radicadas=filas,
        no_radicadas=fuera,
    )
    return cons.Certificado(**{**datos, **mas})


def _en_el_portal(fecha: str, cantidad: int, total: str) -> dict:
    """Un lote como lo anota el robot al leer Mis Radicaciones."""
    return {
        "fecha_texto": fecha,
        "fecha": cons.fecha_del_portal(fecha),
        "cantidad": cantidad,
        "total": Decimal(total),
    }


LAS_24 = [(f"HUS{415000 + i * 7}", "254500.00") for i in range(23)] + [("HUS415990", "987142.00")]


def _los_certificados() -> tuple[list, dict]:
    certificados = [
        # El caso real: el 23852 radicó las 24; el 23866 vino vacío y el 23897 las trae
        # todas como NO RADICADAS.
        _cert("23852", LAS_24, fecha=datetime(2025, 10, 8, 15, 18, 39)),
        _cert("23866", cantidad=24),
        _cert("23897", no_radicadas=LAS_24),
        # Su certificado suma más que el Total Facturado de Mis Radicaciones (real).
        _cert("24293", [("HUS421300", "26490307.00")], fecha=datetime(2025, 10, 8, 16, 45, 24)),
        # Dos lotes de una sola consulta de $ 38.300 y un vacío con esas dos cifras.
        _cert("700030", [("HUS600001", "38300.00")], fecha=datetime(2025, 11, 20, 15, 15)),
        _cert("700031", [("HUS600002", "38300.00")], fecha=datetime(2025, 12, 1, 8, 0)),
        _cert("600010", cantidad=1),
        # Un vacío que no coincide con ninguno.
        _cert("600011", cantidad=5),
        # Radicó 2 y dejó 1 sin radicar, que no está en ningún otro lote. Con centavos.
        _cert(
            "700050",
            [("HUS600010", "254500.00"), ("HUS600011", "52333533.25")],
            [("HUS600012", "814500.00")],
            fecha=datetime(2026, 11, 5, 7, 45, 53),
        ),
        # Todas NO RADICADAS y en ningún otro lote (como el 718245 del 02-12-2026).
        _cert("718245", no_radicadas=[("HUS594733", "254500.00"), ("HUS594735", "254500.00")]),
        # Notas de ajuste (como el 314755).
        _cert(
            "314755",
            fecha=datetime(2026, 4, 20, 8, 50, 34),
            tipo=cons.TIPO_NOTAS,
            total=Decimal("15575701.00"),
            cantidad=1,
            radicadas=[
                cons.FilaRadicada(
                    "FMED17364227",
                    "HUS484375",
                    Decimal("15575701.00"),
                    con_nota=True,
                    nota="DGNA_1",
                )
            ],
        ),
    ]
    listado = {
        "23852": _en_el_portal("8/10/2025 3:18:39 p. m.", 24, "6840642.00"),
        "23866": _en_el_portal("8/10/2025 3:04:52 p. m.", 24, "6840642.00"),
        "23897": _en_el_portal("8/10/2025 3:11:46 p. m.", 24, "6840642.00"),
        "24293": _en_el_portal("8/10/2025 4:45:24 p. m.", 1, "23304783.00"),
        "700030": _en_el_portal("20/11/2025 3:15:00 p. m.", 1, "38300.00"),
        "700031": _en_el_portal("1/12/2025 8:00:00 a. m.", 1, "38300.00"),
        "600010": _en_el_portal("21/11/2025 9:00:00 a. m.", 1, "38300.00"),
        "600011": _en_el_portal("22/11/2025 9:00:00 a. m.", 5, "999.00"),
        "700050": _en_el_portal("5/11/2026 7:45:53 a. m.", 3, "53402533.25"),
        "718245": _en_el_portal("2/12/2026 7:33:15 a. m.", 2, "509000.00"),
        "314755": _en_el_portal("20/4/2026 8:50:34 a. m.", 1, "15575701.00"),
    }
    return certificados, listado


def _consolidado(carpeta: Path, certificados: list, listado: dict | None = None) -> Path:
    """El Excel del consolidado, escrito por el consolidado de verdad."""
    consolidado = cons.Consolidado(
        base=carpeta, certificados=certificados, no_son=[], listado=listado or {}
    )
    return cons.escribir_excel(consolidado, carpeta / f"{cons.PREFIJO_EXCEL}_03122026.xlsx")


@pytest.fixture(scope="module")
def carpeta(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp("resumen")


@pytest.fixture(scope="module")
def consolidado(carpeta) -> Path:
    return _consolidado(carpeta, *_los_certificados())


@pytest.fixture(scope="module")
def armado(consolidado) -> tuple[Path, resumen.Datos]:
    return resumen.armar_resumen(consolidado)


@pytest.fixture(scope="module")
def datos(armado) -> resumen.Datos:
    return armado[1]


@pytest.fixture(scope="module")
def ruta(armado) -> Path:
    return armado[0]


@pytest.fixture(scope="module")
def libro(ruta):
    return openpyxl.load_workbook(ruta)


@pytest.fixture(scope="module")
def calculado(ruta):
    """El libro con lo que quedó guardado en cada fórmula."""
    return openpyxl.load_workbook(ruta, data_only=True)


def _lote(datos: resumen.Datos, numero: int) -> resumen.Lote:
    return next(x for x in datos.lotes if x.lote == numero)


def _parte(ruta: Path, nombre: str) -> str:
    with zipfile.ZipFile(ruta) as z:
        return z.read(nombre).decode("utf-8")


def _formulas(hoja) -> dict[str, str]:
    return {
        c.coordinate: c.value
        for fila in hoja.iter_rows()
        for c in fila
        if isinstance(c.value, str) and c.value.startswith("=")
    }


class TestEnQueQuedoCadaLote:
    def test_cada_lote_con_su_estado(self, datos):
        assert {x.lote: x.estado for x in datos.lotes} == {
            23852: resumen.E_RADICADO,
            23866: resumen.E_VACIO_REPETIDO,
            23897: resumen.E_EN_OTRO,
            24293: resumen.E_RADICADO,
            700030: resumen.E_RADICADO,
            700031: resumen.E_RADICADO,
            600010: resumen.E_VACIO_VARIOS,
            600011: resumen.E_VACIO_SIN,
            700050: resumen.E_PARTE,
            718245: resumen.E_SIN_RADICAR,
            314755: resumen.E_NOTAS,
        }
        assert datos.avisos == []

    def test_el_vacio_dice_con_que_lote_coincide_y_que_es_una_coincidencia(self, datos):
        vacio = _lote(datos, 23866)
        assert vacio.quedaron_en == 23852
        assert vacio.fecha == datetime(2025, 10, 8, 15, 4, 52)  # la de Mis Radicaciones
        assert (vacio.radicadas, vacio.valor, vacio.pendientes) == (0, Decimal(0), 0)
        assert vacio.como == (
            "Certificado vacío. En Mis Radicaciones el lote dice 24 facturas y "
            "$ 6.840.642,00: lo mismo que el lote 23852, que quedó radicado el 08-10-2025, el "
            "mismo día. Es una coincidencia de cantidad y total; el portal no lo dice."
        )

    def test_el_que_coincide_con_varios_no_dice_en_cual_quedo(self, datos):
        varios = _lote(datos, 600010)
        assert varios.quedaron_en is None
        assert "coincide con 2 lotes radicados" in varios.como
        assert "no se puede saber con cuál" in varios.como

    def test_el_que_no_coincide_con_ninguno(self, datos):
        assert "ningún lote radicado tiene esas dos cifras" in _lote(datos, 600011).como

    def test_las_no_radicadas_que_quedaron_en_otro_lote_no_son_pendientes(self, datos):
        lote = _lote(datos, 23897)
        assert (lote.no_radicadas, lote.pendientes, lote.quedaron_en) == (24, 0, 23852)
        assert lote.como == (
            "El certificado trae sus 24 facturas como NO RADICADAS. Todas quedaron radicadas "
            "en el lote 23852."
        )

    def test_las_que_no_estan_en_ningun_lote_son_las_pendientes(self, datos):
        assert _lote(datos, 718245).pendientes == 2
        assert _lote(datos, 700050).pendientes == 1
        assert _lote(datos, 700050).como == (
            "El certificado trae 2 radicadas y 1 como NO RADICADA. Esa no está radicada en "
            "ningún lote (hoja PENDIENTES)."
        )
        assert [(p[0], p[3], p[4], p[5]) for p in datos.pendientes] == [
            (700050, "HUS600012", "HUS0000600012", 814500),
            (718245, "HUS594733", "HUS0000594733", 254500),
            (718245, "HUS594735", "HUS0000594735", 254500),
        ]
        assert datos.valor_pendiente() == Decimal("1323500")

    def test_las_notas_de_ajuste_no_suman_en_el_valor_radicado(self, datos):
        notas = _lote(datos, 314755)
        assert (notas.radicadas, notas.valor) == (0, Decimal(0))
        assert notas.como == (
            "Certificado de notas de ajuste: 1 nota por $ 15.575.701,00. No son facturas radicadas."
        )
        assert datos.notas == [
            (
                314755,
                "FMED17364227",
                "HUS484375",
                15575701,
                "DGNA_1",
                datetime(2026, 4, 20, 8, 50, 34),
            )
        ]

    def test_el_certificado_contra_el_total_facturado(self, datos):
        assert _lote(datos, 24293).comparacion == resumen.SUMA_MAS
        assert _lote(datos, 24293).diferencia == 3185524
        assert _lote(datos, 23852).comparacion == resumen.SUMA_IGUAL
        assert _lote(datos, 23866).comparacion == resumen.SIN_COMPARAR  # vacío: no hay qué comparar

    def test_las_cifras_cuadran_al_centavo(self, datos):
        assert len(datos.facturas) == 29
        assert datos.valor() == Decimal("85995582.25")
        assert sum(x.radicadas for x in datos.lotes) == 29

    def test_por_mes_es_lo_que_muestra_la_tabla_dinamica(self, datos):
        assert resumen.por_mes(datos) == [
            ("2025-10", 4, 25, Decimal("33330949.00"), 0),
            ("2025-11", 3, 1, Decimal("38300.00"), 0),
            ("2025-12", 1, 1, Decimal("38300.00"), 0),
            ("2026-04", 1, 0, Decimal(0), 0),
            ("2026-11", 1, 2, Decimal("52588033.25"), 1),
            ("2026-12", 1, 0, Decimal(0), 2),
        ]


class TestElExcel:
    def test_son_cinco_hojas_y_abre_en_el_resumen(self, libro):
        assert libro.sheetnames == resumen.HOJAS
        assert libro.sheetnames == ["RESUMEN", "TABLA DINÁMICA", "LOTES", "FACTURAS", "PENDIENTES"]
        assert libro.active.title == "RESUMEN"

    def test_facturas_trae_primero_las_cuatro_columnas_pedidas(self, libro):
        hoja = libro["FACTURAS"]
        assert [c.value for c in hoja[1]][:4] == [
            "LOTE",
            "N. RADICADO",
            "N. FACTURA",
            "VALOR RADICADO",
        ]
        assert [c.value for c in hoja[2]] == [
            23852,
            "FMED238520",
            "HUS415000",
            254500,
            datetime(2025, 10, 8, 15, 18, 39),
            "2025-10",
            "HUS0000415000",
        ]
        assert hoja.max_row == 30
        assert hoja["D2"].number_format == cons.FORMATO_PESOS

    def test_las_tres_hojas_de_datos_son_tablas_con_nombre(self, libro):
        tablas = {t.displayName: t.ref for h in libro.worksheets for t in h.tables.values()}
        assert tablas == {"Lotes": "A1:Q12", "Facturas": "A1:G30", "Pendientes": "A1:H4"}

    def test_lotes_un_renglon_por_lote_con_el_enlace_al_pdf(self, libro):
        hoja = libro["LOTES"]
        assert [c.value for c in hoja[1]] == resumen.COLUMNAS_LOTES
        assert hoja.max_row == 12
        fila = next(f for f in hoja.iter_rows(min_row=2) if f[0].value == 23866)
        assert [c.value for c in fila[:15]] == [
            23866,
            "Vacío: repetido de otro lote",
            datetime(2025, 10, 8, 15, 4, 52),
            2025,
            "2025-10",
            USUARIO,
            0,
            0,
            0,
            0,
            24,
            6840642,
            None,
            "No se compara",
            23852,
        ]
        assert fila[16].value == "23866\\Certificado_Radicacion_23866_x.pdf"
        assert fila[16].hyperlink.target == "23866/Certificado_Radicacion_23866_x.pdf"

    def test_los_lotes_van_por_fecha(self, libro):
        fechas = [f[2] for f in libro["LOTES"].iter_rows(min_row=2, values_only=True)]
        assert fechas == sorted(fechas)

    def test_pendientes_trae_las_facturas_sin_radicar(self, libro):
        filas = list(libro["PENDIENTES"].iter_rows(min_row=2, values_only=True))
        assert [(f[0], f[1], f[3], f[5]) for f in filas] == [
            (700050, "Radicado en parte", "HUS600012", 814500),
            (718245, "Sin radicar", "HUS594733", 254500),
            (718245, "Sin radicar", "HUS594735", 254500),
        ]

    def test_toda_la_letra_es_arial(self, ruta):
        estilos = _parte(ruta, "xl/styles.xml")
        assert "Calibri" not in estilos
        assert set(re.findall(r'<name val="([^"]+)"', estilos)) == {"Arial"}

    def test_no_trae_nombres_de_columnas_repetidos(self, libro):
        for hoja in ("LOTES", "FACTURAS", "PENDIENTES"):
            titulos = [c.value for c in libro[hoja][1]]
            assert len(set(titulos)) == len(titulos)


class TestLasFormulasDelResumen:
    def test_las_cifras_son_formulas_sobre_las_otras_hojas(self, libro):
        hoja = libro["RESUMEN"]
        assert hoja["A5"].value == "=COUNTA(FACTURAS!$C$2:$C$30)"
        assert hoja["C5"].value == "=SUM(FACTURAS!$D$2:$D$30)"
        assert hoja["E5"].value == "=COUNTA(LOTES!$A$2:$A$12)"
        assert hoja["G5"].value == "=SUM(LOTES!$I$2:$I$12)"
        assert hoja["B10"].value == "=COUNTIFS(LOTES!$B$2:$B$12,$A10)"

    def test_cada_formula_queda_con_su_valor_guardado(self, libro, calculado):
        formulas = _formulas(libro["RESUMEN"])
        assert len(formulas) > 60
        assert [k for k in formulas if calculado["RESUMEN"][k].value is None] == []

    def test_lo_guardado_es_lo_que_se_espera(self, calculado, datos):
        hoja = calculado["RESUMEN"]
        assert (hoja["A5"].value, hoja["C5"].value, hoja["E5"].value, hoja["G5"].value) == (
            29,
            85995582.25,
            11,
            3,
        )
        assert hoja["A6"].value == 5  # lotes con facturas radicadas
        assert hoja["E6"].value == datetime(2025, 10, 8, 15, 18, 39)
        assert hoja["F6"].value == datetime(2026, 11, 5, 7, 45, 53)
        assert hoja["G6"].value == 1323500
        estados = {
            f[0]: f[1:5]
            for f in hoja.iter_rows(min_row=10, max_row=17, max_col=5, values_only=True)
        }
        assert estados == {
            "Radicado": (4, 27, 33407549, 0),
            "Radicado en parte": (1, 2, 52588033.25, 1),
            "Notas de ajuste": (1, 0, 0, 0),
            "Vacío: repetido de otro lote": (1, 0, 0, 0),
            "Vacío: coincide con varios lotes": (1, 0, 0, 0),
            "Vacío: no coincide con ninguno": (1, 0, 0, 0),
            "No radicado: quedó en otro lote": (1, 0, 0, 0),
            "Sin radicar": (1, 0, 0, 2),
        }
        assert [c.value for c in hoja[18]][:5] == ["TOTAL", 11, 29, 85995582.25, 3]
        assert hoja["F18"].value == resumen.SI_CUADRAN

    def test_la_tabla_por_mes_y_su_total(self, calculado):
        hoja = calculado["RESUMEN"]
        filas = [f for f in hoja.iter_rows(min_row=22, max_row=28, max_col=4, values_only=True)]
        assert filas == [
            ("2025-10", 4, 25, 33330949),
            ("2025-11", 3, 1, 38300),
            ("2025-12", 1, 1, 38300),
            ("2026-04", 1, 0, 0),
            ("2026-11", 1, 2, 52588033.25),
            ("2026-12", 1, 0, 0),
            ("TOTAL", 11, 29, 85995582.25),
        ]

    def test_para_tener_en_cuenta(self, calculado, libro):
        hoja = calculado["RESUMEN"]
        fila = next(f[0].row for f in hoja.iter_rows() if f[0].value == "PARA TENER EN CUENTA")
        cosas = {
            f[0]: (f[1], f[2])
            for f in hoja.iter_rows(min_row=fila + 2, max_row=fila + 8, values_only=True)
        }
        assert cosas == {
            "Facturas sin radicar en ningún lote": (3, 1323500),
            "Lotes donde el certificado suma más que el Total Facturado": (1, 3185524),
            "Lotes donde el certificado suma menos que el Total Facturado": (0, 0),
            "Lotes vacíos que coinciden con varios lotes radicados": (1, None),
            "Lotes vacíos que no coinciden con ningún lote radicado": (1, None),
            "Certificados para revisar (no cuadran o no se leyeron)": (0, None),
            "Notas de ajuste": (1, 15575701),
        }
        # La cuenta de las notas apunta a los renglones donde de verdad están.
        de_notas = next(
            f for f in libro["RESUMEN"].iter_rows(min_row=fila) if f[0].value == "Notas de ajuste"
        )
        m = re.fullmatch(r"=COUNTA\(C(\d+):C(\d+)\)", de_notas[1].value)
        assert m and m.group(1) == m.group(2)
        assert [c.value for c in hoja[int(m.group(1))]][:4] == [
            314755,
            "FMED17364227",
            "HUS484375",
            15575701,
        ]

    def test_el_resumen_dice_de_donde_salio_y_como_leerlo(self, libro):
        textos = " ".join(
            str(c.value) for f in libro["RESUMEN"].iter_rows() for c in f if c.value is not None
        )
        assert f"consolidar_certificados_nueva_eps.py, versión {cons.VERSION}" in textos
        assert f"resumen_certificados_nueva_eps.py, versión {resumen.VERSION}" in textos
        assert "es una coincidencia de dos números, no algo que diga el portal" in textos
        assert "Las tablas se llaman Lotes, Facturas y Pendientes." in textos

    @pytest.mark.skipif(shutil.which("soffice") is None, reason="no hay LibreOffice")
    def test_libreoffice_calcula_lo_mismo_que_quedo_guardado(
        self, consolidado, tmp_path, calculado
    ):
        """Lo que se guarda junto a cada fórmula lo calcula este programa, no Excel. Aquí
        se arma el mismo libro sin esos valores, LibreOffice hace las cuentas con las
        fórmulas, y tienen que dar lo mismo."""
        datos = resumen.leer_consolidado(consolidado)
        sin_valores = tmp_path / "sin_valores.xlsx"
        libro = openpyxl.Workbook()
        libro.remove(libro.active)
        e = resumen._Estilos()
        resumen._hoja_resumen(libro, datos, e)
        resumen._hoja_lotes(libro, datos, e)
        resumen._hoja_facturas(libro, datos, e)
        resumen._hoja_pendientes(libro, datos, e)
        libro.save(sin_valores)
        salida = tmp_path / "calculado"
        hecho = subprocess.run(
            [
                "soffice",
                f"-env:UserInstallation=file://{tmp_path / 'perfil'}",
                "--headless",
                "--convert-to",
                "xlsx:Calc MS Excel 2007 XML",
                "--outdir",
                str(salida),
                str(sin_valores),
            ],
            capture_output=True,
            timeout=180,
            check=False,
        )
        convertido = salida / "sin_valores.xlsx"
        if not convertido.is_file():
            pytest.skip(f"LibreOffice no convirtió el libro: {hecho.stderr[-200:]!r}")
        de_libreoffice = openpyxl.load_workbook(convertido, data_only=True)["RESUMEN"]
        guardado = calculado["RESUMEN"]
        formulas = _formulas(openpyxl.load_workbook(sin_valores)["RESUMEN"])
        distintas = []
        for celda in formulas:
            aqui, alla = guardado[celda].value, de_libreoffice[celda].value
            iguales = (
                abs(aqui - alla) < 0.005
                if isinstance(aqui, int | float) and isinstance(alla, int | float)
                else aqui == alla
            )
            if not iguales:
                distintas.append((celda, formulas[celda], aqui, alla))
        assert distintas == []


class TestLaTablaDinamica:
    def test_es_una_tabla_dinamica_de_verdad_sobre_la_hoja_lotes(self, ruta):
        with zipfile.ZipFile(ruta) as z:
            nombres = z.namelist()
        assert "xl/pivotTables/pivotTable1.xml" in nombres
        assert "xl/pivotCache/pivotCacheDefinition1.xml" in nombres
        cache = _parte(ruta, "xl/pivotCache/pivotCacheDefinition1.xml")
        assert '<worksheetSource ref="A1:N12" sheet="LOTES"' in cache
        # Excel la calcula al abrir: no se guarda una copia de los datos.
        assert 'refreshOnLoad="1"' in cache and 'saveData="0"' in cache
        assert not [n for n in nombres if "pivotCacheRecords" in n]
        assert re.findall(r'<cacheField name="([^"]+)"', cache) == resumen.COLUMNAS_LOTES[:14]
        # El libro apunta a la caché de la tabla. Se lee como XML y no como texto: dónde
        # queda escrito `xmlns:r` depende de si el equipo tiene lxml. Sin lxml, openpyxl
        # lo deja en la raíz del libro, y buscando «<pivotCache xmlns:r=» la batería salía
        # en ROJO en un equipo recién armado (04-12-2026).
        from xml.etree import ElementTree as ET

        libro = ET.fromstring(_parte(ruta, "xl/workbook.xml"))
        (apunta,) = libro.findall("m:pivotCaches/m:pivotCache", NS)
        relacion = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
        assert apunta.get("cacheId") == "1" and apunta.get(relacion, "").startswith("rId")

    def test_los_meses_en_las_filas_dos_filtros_y_cuatro_valores(self, ruta):
        from xml.etree import ElementTree as ET

        raiz = ET.fromstring(_parte(ruta, "xl/pivotTables/pivotTable1.xml"))
        campos = raiz.findall("m:pivotFields/m:pivotField", NS)
        assert len(campos) == 14
        ejes = {i: c.get("axis") for i, c in enumerate(campos) if c.get("axis")}
        assert ejes == {1: "axisPage", 4: "axisRow", 5: "axisPage"}
        assert campos[4].get("sortType") == "ascending"
        assert [f.get("x") for f in raiz.findall("m:rowFields/m:field", NS)] == ["4"]
        assert [f.get("fld") for f in raiz.findall("m:pageFields/m:pageField", NS)] == ["1", "5"]
        valores = [
            (d.get("name"), d.get("fld"), d.get("subtotal"), d.get("numFmtId"))
            for d in raiz.findall("m:dataFields/m:dataField", NS)
        ]
        assert valores == [
            ("N.º de lotes", "0", "count", "3"),
            ("Total de facturas radicadas", "6", "sum", "3"),
            ("Total del valor radicado", "9", "sum", "4"),
            ("Total sin radicar en ningún lote", "8", "sum", "3"),
        ]
        assert {i for i, c in enumerate(campos) if c.get("dataField") == "1"} == {0, 6, 8, 9}
        # Un valor no puede llamarse igual que una columna: Excel no lo admite.
        assert not {v[0].upper() for v in valores} & {c.upper() for c in resumen.COLUMNAS_LOTES}

    def test_no_lleva_el_atributo_que_excel_no_admite(self, ruta):
        """openpyxl le escribe un «r:id» a la tabla dinámica. El formato de Excel no lo
        trae ahí (se vio al validar el archivo contra el esquema, el 03-12-2026)."""
        raiz = _parte(ruta, "xl/pivotTables/pivotTable1.xml").split(">", 1)[0]
        assert ":id=" not in raiz
        assert 'name="LotesPorMes"' in raiz and 'cacheId="1"' in raiz

    def test_las_celdas_van_escritas_con_lo_que_excel_calcula(self, libro, ruta, datos):
        hoja = libro["TABLA DINÁMICA"]
        assert [(hoja["A4"].value, hoja["B4"].value), (hoja["A5"].value, hoja["B5"].value)] == [
            ("ESTADO DEL LOTE", "(Todas)"),
            ("USUARIO QUE RADICÓ", "(Todas)"),
        ]
        filas = list(hoja.iter_rows(min_row=7, max_row=14, max_col=5, values_only=True))
        assert filas[0] == (
            "MES",
            "N.º de lotes",
            "Total de facturas radicadas",
            "Total del valor radicado",
            "Total sin radicar en ningún lote",
        )
        assert filas[1:7] == [
            (mes, lotes, facturas, float(valor), pendientes)
            for mes, lotes, facturas, valor, pendientes in resumen.por_mes(datos)
        ]
        assert filas[7] == ("Total general", 11, 29, 85995582.25, 3)
        tabla = _parte(ruta, "xl/pivotTables/pivotTable1.xml")
        assert (
            '<location ref="A7:E14" firstHeaderRow="0" firstDataRow="1" firstDataCol="1"' in tabla
        )
        assert 'rowPageCount="2" colPageCount="1"' in tabla

    def test_la_grafica_es_de_una_sola_serie_y_sin_leyenda(self, ruta):
        grafica = _parte(ruta, "xl/charts/chart1.xml")
        assert grafica.count("<ser>") == 1 and "<legend>" not in grafica
        assert "Valor radicado por mes (millones de pesos)" in grafica
        assert "'RESUMEN'!$D$22:$D$27" in grafica or "RESUMEN!$D$22:$D$27" in grafica


class TestLosCasosBorde:
    def test_un_solo_lote_radicado_y_nada_mas(self, tmp_path):
        consolidado = _consolidado(
            tmp_path,
            [_cert("100", [("HUS1", "1000.00")], fecha=datetime(2026, 1, 15, 8, 0))],
            {"100": _en_el_portal("15/1/2026 8:00:00 a. m.", 1, "1000.00")},
        )
        ruta, datos = resumen.armar_resumen(consolidado)
        assert [x.estado for x in datos.lotes] == [resumen.E_RADICADO]
        assert datos.pendientes == [] and datos.notas == []
        libro = openpyxl.load_workbook(ruta, data_only=True)
        assert libro["RESUMEN"]["A5"].value == 1 and libro["RESUMEN"]["G5"].value == 0
        assert libro["RESUMEN"]["G6"].value == 0
        # La hoja de pendientes dice que no hay, y no cuenta como una factura.
        assert [c.value for c in libro["PENDIENTES"][2]][6].startswith("Ninguna")
        assert "NOTAS DE AJUSTE" not in [
            f[0].value for f in libro["RESUMEN"].iter_rows() if f[0].value
        ]

    def test_sin_ninguna_factura_radicada(self, tmp_path):
        consolidado = _consolidado(
            tmp_path,
            [_cert("200", cantidad=3)],
            {"200": _en_el_portal("1/2/2026 8:00:00 a. m.", 3, "500.00")},
        )
        ruta, datos = resumen.armar_resumen(consolidado)
        assert [x.estado for x in datos.lotes] == [resumen.E_VACIO_SIN]
        assert datos.facturas == [] and datos.valor() == Decimal(0)
        libro = openpyxl.load_workbook(ruta, data_only=True)
        hoja = libro["RESUMEN"]
        assert (hoja["A5"].value, hoja["C5"].value, hoja["E5"].value) == (0, 0, 1)
        assert hoja["F11"].value == resumen.SI_CUADRAN

    def test_el_vacio_que_se_bajo_a_mano_no_se_puede_cruzar(self, tmp_path):
        consolidado = _consolidado(tmp_path, [_cert("300", cantidad=3)])
        _, datos = resumen.armar_resumen(consolidado)
        assert datos.lotes[0].estado == resumen.E_VACIO_SIN
        assert datos.lotes[0].mes == resumen.SIN_FECHA
        assert "falta lo que Mis Radicaciones dice del lote" in datos.lotes[0].como
        assert datos.meses() == [resumen.SIN_FECHA]

    def test_el_certificado_que_no_cuadra_va_para_revisar(self, tmp_path):
        malo = _cert("400", [("HUS4", "1000.00")], fecha=datetime(2026, 3, 1, 8, 0))
        malo.total = Decimal("9999.00")
        consolidado = _consolidado(
            tmp_path,
            [malo, cons.Certificado(archivo="x\\dañado.pdf", error="no se pudo abrir el PDF")],
        )
        _, datos = resumen.armar_resumen(consolidado)
        assert [x.estado for x in datos.lotes] == [resumen.E_REVISAR, resumen.E_REVISAR]
        assert "el Total Radicado es $ 9.999,00" in _lote(datos, 400).como
        sin_numero = next(x for x in datos.lotes if x.lote == "(sin número)")
        assert "no se pudo abrir el PDF" in sin_numero.como

    def test_unas_no_radicadas_en_otro_lote_y_otras_en_ninguno(self, tmp_path):
        consolidado = _consolidado(
            tmp_path,
            [
                _cert("500", [("HUS51", "100.00")], fecha=datetime(2026, 5, 1, 8, 0)),
                _cert(
                    "501",
                    [("HUS52", "200.00")],
                    [("HUS51", "100.00"), ("HUS53", "300.00"), ("HUS54", "400.00")],
                    fecha=datetime(2026, 5, 2, 8, 0),
                ),
            ],
        )
        _, datos = resumen.armar_resumen(consolidado)
        lote = _lote(datos, 501)
        assert (lote.estado, lote.no_radicadas, lote.pendientes) == (resumen.E_PARTE, 3, 2)
        assert lote.quedaron_en == 500
        assert lote.como == (
            "El certificado trae 1 radicada y 3 como NO RADICADAS. De esas, 1 quedaron "
            "radicadas en el lote 500 y 2 no están radicadas en ningún lote (hoja PENDIENTES)."
        )

    def test_el_excel_que_no_es_el_consolidado(self, tmp_path):
        otro = tmp_path / "otro.xlsx"
        libro = openpyxl.Workbook()
        libro.active.title = "Hoja1"
        libro.save(otro)
        with pytest.raises(
            resumen.ConsolidadoIlegible, match="le falta la hoja «FACTURAS RADICADAS»"
        ):
            resumen.leer_consolidado(otro)
        basura = tmp_path / "basura.xlsx"
        basura.write_bytes(b"esto no es un Excel")
        with pytest.raises(resumen.ConsolidadoIlegible, match="no se pudo abrir"):
            resumen.leer_consolidado(basura)

    def test_el_consolidado_de_una_version_anterior(self, consolidado, tmp_path):
        viejo = tmp_path / "viejo.xlsx"
        libro = openpyxl.load_workbook(consolidado)
        hoja = libro["RESUMEN POR LOTE"]
        columna = next(c.column for c in hoja[1] if c.value == "FACTURAS EN MIS RADICACIONES")
        hoja.delete_cols(columna)
        libro.save(viejo)
        with pytest.raises(
            resumen.ConsolidadoIlegible,
            match="a la hoja «RESUMEN POR LOTE» le falta la columna «FACTURAS EN MIS RADICACIONES»",
        ):
            resumen.leer_consolidado(viejo)

    def test_una_columna_de_mas_en_el_consolidado_no_lo_daña(self, consolidado, tmp_path, datos):
        """Las columnas se buscan por el título, no por la posición."""
        corrido = tmp_path / "corrido.xlsx"
        libro = openpyxl.load_workbook(consolidado)
        libro["RESUMEN POR LOTE"].insert_cols(2)
        libro["RESUMEN POR LOTE"]["B1"] = "UNA COLUMNA NUEVA"
        libro["FACTURAS RADICADAS"].insert_cols(1)
        libro.save(corrido)
        otra_vez = resumen.leer_consolidado(corrido)
        assert [(x.lote, x.estado, x.valor) for x in otra_vez.lotes] == [
            (x.lote, x.estado, x.valor) for x in datos.lotes
        ]


class TestCuandoElConsolidadoNoCuadra:
    """Un consolidado al que le falta un lote en RESUMEN POR LOTE: sus facturas sí
    están. El resumen lo dice, no lo tapa."""

    @pytest.fixture(scope="class")
    def cojo(self, consolidado, tmp_path_factory) -> Path:
        ruta = tmp_path_factory.mktemp("cojo") / "CONSOLIDADO_CERTIFICADOS_NUEVA_EPS_03122026.xlsx"
        libro = openpyxl.load_workbook(consolidado)
        hoja = libro["RESUMEN POR LOTE"]
        hoja.delete_rows(next(f[0].row for f in hoja.iter_rows(min_row=2) if f[0].value == 24293))
        libro.save(ruta)
        return ruta

    def test_avisa_que_hay_facturas_de_un_lote_que_no_esta(self, cojo, capsys):
        ruta, datos = resumen.armar_resumen(cojo)
        assert datos.avisos == [
            "Hay facturas radicadas de 1 lote que no está(n) en RESUMEN POR LOTE: 24293."
        ]
        hoja = openpyxl.load_workbook(ruta, data_only=True)["RESUMEN"]
        assert hoja["A5"].value == 29 and hoja["E5"].value == 10
        assert hoja["C5"].value == 85995582.25  # lo que suman las facturas
        total = next(f for f in hoja.iter_rows(min_row=10) if f[0].value == "TOTAL")
        assert [c.value for c in total[:4]] == ["TOTAL", 10, 28, 59505275.25]  # lo de los lotes
        assert total[5].value == resumen.NO_CUADRAN
        assert datos.avisos[0] in [f[0].value for f in hoja.iter_rows()]
        # Y el consolidado, al armarlo, lo dice en la pantalla.
        cons.armar_el_resumen(cojo)
        assert "OJO: Hay facturas radicadas de 1 lote" in capsys.readouterr().out


class TestLosValoresGuardados:
    def test_pone_numeros_textos_y_fechas_y_deja_lo_demas(self, tmp_path):
        ruta = tmp_path / "f.xlsx"
        libro = openpyxl.Workbook()
        hoja = libro.active
        hoja["A1"], hoja["A2"] = 2, 3.25
        hoja["B1"], hoja["B2"], hoja["B3"], hoja["B4"] = (
            "=A1+A2",
            '=IF(A1>1,"a<b","no")',
            "=A1",
            "=A2",
        )
        hoja["B2"].font = openpyxl.styles.Font(bold=True)
        libro.save(ruta)
        puestas = resumen.poner_valores(
            ruta,
            hoja.path[1:],
            {"B1": Decimal("5.25"), "B2": "a<b & c", "B3": datetime(2026, 12, 3)},
        )
        assert puestas == 3
        con_valores = openpyxl.load_workbook(ruta, data_only=True).active
        assert [con_valores[c].value for c in ("B1", "B2", "B3", "B4")] == [
            5.25,
            "a<b & c",
            46359,
            None,
        ]
        con_formulas = openpyxl.load_workbook(ruta).active
        assert con_formulas["B2"].value == '=IF(A1>1,"a<b","no")'
        assert con_formulas["B2"].font.bold and con_formulas["A2"].value == 3.25

    def test_un_numero_como_lo_guarda_excel(self):
        assert resumen._como_numero(7671) == "7671"
        assert resumen._como_numero(Decimal("339421754551.25")) == "339421754551.25"
        assert resumen._como_numero(Decimal("24123605.00")) == "24123605"
        assert resumen._como_numero(datetime(2025, 9, 16, 12, 0)) == "45916.5"


class TestElPrograma:
    def test_el_nombre_lleva_la_fecha_del_consolidado(self, tmp_path):
        de = resumen.nombre_del_resumen
        # Una fecha que no es la de hoy: el resumen lleva la del consolidado.
        assert de(tmp_path / "CONSOLIDADO_CERTIFICADOS_NUEVA_EPS_15012025.xlsx").name == (
            "RESUMEN_CERTIFICADOS_NUEVA_EPS_15012025.xlsx"
        )
        # El consolidado que quedó con la hora, porque el del día estaba abierto.
        assert de(tmp_path / "CONSOLIDADO_CERTIFICADOS_NUEVA_EPS_15012025_161500.xlsx").name == (
            "RESUMEN_CERTIFICADOS_NUEVA_EPS_15012025.xlsx"
        )
        assert de(tmp_path / "mi consolidado.xlsx").name == (
            f"RESUMEN_CERTIFICADOS_NUEVA_EPS_{datetime.now():%d%m%Y}.xlsx"
        )

    def test_toma_el_consolidado_mas_nuevo_y_no_los_temporales(self, tmp_path):
        import os

        assert resumen.el_mas_nuevo(tmp_path) is None
        for nombre, hace in (
            ("CONSOLIDADO_CERTIFICADOS_NUEVA_EPS_01122026.xlsx", 300),
            ("CONSOLIDADO_CERTIFICADOS_NUEVA_EPS_03122026.xlsx", 200),
            ("CONSOLIDADO_CERTIFICADOS_NUEVA_EPS_03122026.13512.tmp.xlsx", 100),
            ("~$CONSOLIDADO_CERTIFICADOS_NUEVA_EPS_03122026.xlsx", 50),
            ("RESUMEN_CERTIFICADOS_NUEVA_EPS_03122026.xlsx", 10),
        ):
            archivo = tmp_path / nombre
            archivo.write_bytes(b"x")
            cuando = datetime.now().timestamp() - hace
            os.utime(archivo, (cuando, cuando))
        assert resumen.el_mas_nuevo(tmp_path).name == (
            "CONSOLIDADO_CERTIFICADOS_NUEVA_EPS_03122026.xlsx"
        )

    def test_corre_con_la_ruta_y_dice_donde_quedo(self, consolidado, tmp_path, capsys):
        salida = tmp_path / "sale.xlsx"
        assert resumen.main([str(consolidado), "--salida", str(salida)]) == 0
        dicho = capsys.readouterr().out
        assert salida.is_file() and str(salida) in dicho
        assert "Lotes: 11" in dicho and "Valor radicado: $ 85.995.582,25" in dicho
        assert "Facturas sin radicar en ningún lote: 3, por $ 1.323.500,00" in dicho

    def test_sin_consolidado_avisa_y_no_arma_nada(self, tmp_path, capsys):
        assert resumen.main([str(tmp_path / "no_existe.xlsx")]) == 2
        assert "no encontré el consolidado" in capsys.readouterr().out
        otro = tmp_path / "otro.xlsx"
        openpyxl.Workbook().save(otro)
        assert resumen.main([str(otro)]) == 2
        assert "ese Excel no sirve para el resumen" in capsys.readouterr().out
        assert not list(tmp_path.glob("RESUMEN_*"))

    def test_si_el_resumen_de_hoy_esta_abierto_queda_otro_con_la_hora(
        self, consolidado, tmp_path, monkeypatch, datos
    ):
        destino = tmp_path / "RESUMEN_CERTIFICADOS_NUEVA_EPS_03122026.xlsx"
        destino.write_bytes(b"abierto en Excel")
        de_siempre = Path.replace

        def ocupado(self, otro):
            if Path(otro) == destino:
                raise PermissionError("abierto en Excel")
            return de_siempre(self, otro)

        monkeypatch.setattr(Path, "replace", ocupado)
        quedo = resumen.escribir_resumen(datos, destino)
        assert quedo != destino and quedo.name.startswith(destino.stem + "_")
        assert openpyxl.load_workbook(quedo, data_only=True)["RESUMEN"]["A5"].value == 29
        assert destino.read_bytes() == b"abierto en Excel"


class TestElConsolidadoArmaElResumen:
    def test_el_consolidado_lo_arma_al_terminar(self, consolidado, capsys):
        quedo = cons.armar_el_resumen(consolidado)
        assert quedo == consolidado.with_name("RESUMEN_CERTIFICADOS_NUEVA_EPS_03122026.xlsx")
        assert quedo.is_file()
        dicho = capsys.readouterr().out
        assert "armando el resumen" in dicho and str(quedo) in dicho

    def test_si_el_resumen_falla_el_consolidado_no_se_daña(self, tmp_path, capsys):
        roto = tmp_path / "CONSOLIDADO_CERTIFICADOS_NUEVA_EPS_03122026.xlsx"
        openpyxl.Workbook().save(roto)
        antes = roto.read_bytes()
        assert cons.armar_el_resumen(roto) is None
        assert "AVISO: no se pudo armar el resumen" in capsys.readouterr().out
        assert roto.read_bytes() == antes
        assert not list(tmp_path.glob("RESUMEN_*"))


def test_la_guia_explica_el_resumen():
    crudo = (RAIZ / "tools" / "LEEME_certificados_nueva_eps.txt").read_bytes()
    assert b"\n" not in crudo.replace(b"\r\n", b"")  # la abre el Bloc de notas
    texto = crudo.decode("utf-8")
    for frase in (
        f"Versión del resumen: {resumen.VERSION}.",
        "EL RESUMEN (cinco hojas y una tabla dinámica)",
        "RESUMEN_CERTIFICADOS_NUEVA_EPS_<DDMMAAAA>.xlsx",
        "pulse «Habilitar edición»",
        "Las tablas se llaman Lotes, Facturas y Pendientes.",
        "py tools\\resumen_certificados_nueva_eps.py",
        *resumen.ESTADOS,
        *resumen.HOJAS,
    ):
        assert frase in texto, frase


def test_el_consolidado_arma_el_resumen_al_terminar_de_correr(tmp_path, monkeypatch, capsys):
    """El programa del consolidado, de principio a fin, deja los dos Excel. Aquí no se
    leen PDF: los certificados van ya leídos."""
    certificados, listado = _los_certificados()
    monkeypatch.setattr(cons, "_exigir_pdfplumber", lambda: None)
    monkeypatch.setattr(cons, "buscar_certificados", lambda base: [base / "uno.pdf"])
    monkeypatch.setattr(
        cons,
        "consolidar",
        lambda base: cons.Consolidado(
            base=base, certificados=certificados, no_son=[], listado=listado
        ),
    )
    assert cons.main([str(tmp_path)]) == 0
    hoy = f"{datetime.now():%d%m%Y}"
    assert (tmp_path / f"CONSOLIDADO_CERTIFICADOS_NUEVA_EPS_{hoy}.xlsx").is_file()
    el_resumen = tmp_path / f"RESUMEN_CERTIFICADOS_NUEVA_EPS_{hoy}.xlsx"
    assert el_resumen.is_file()
    dicho = capsys.readouterr().out
    assert dicho.index("Listo. El Excel quedó en:") < dicho.index("armando el resumen")
    assert str(el_resumen) in dicho
    assert openpyxl.load_workbook(el_resumen, data_only=True)["RESUMEN"]["A5"].value == 29


def test_el_robot_tambien_arma_el_resumen_al_terminar(tmp_path, monkeypatch):
    """El robot arma el consolidado por su lado (al final de cada corrida y con la opción
    4 del lanzador). Por ahí también tiene que salir el resumen: el 03-12-2026 solo salía
    al correr el consolidado a mano."""
    certificados, listado = _los_certificados()
    monkeypatch.setattr(
        cons,
        "consolidar",
        lambda base: cons.Consolidado(
            base=base, certificados=certificados, no_son=[], listado=listado
        ),
    )
    dicho: list[str] = []
    monkeypatch.setattr(bot.logger, "info", lambda texto, *a, **k: dicho.append(str(texto)))
    excel = bot.consolidar_al_final(tmp_path)
    hoy = f"{datetime.now():%d%m%Y}"
    assert excel == tmp_path / f"CONSOLIDADO_CERTIFICADOS_NUEVA_EPS_{hoy}.xlsx"
    el_resumen = tmp_path / f"RESUMEN_CERTIFICADOS_NUEVA_EPS_{hoy}.xlsx"
    assert el_resumen.is_file()
    assert any("armando el resumen" in t for t in dicho)
    assert any(str(el_resumen) in t for t in dicho)
    # Y la guía que el robot deja en la carpeta lo nombra.
    guia = bot.escribir_leeme(tmp_path, "cuenta-de-prueba", None, excel).read_text(encoding="utf-8")
    assert "RESUMEN_CERTIFICADOS_NUEVA_EPS_<fecha>.xlsx" in guia
