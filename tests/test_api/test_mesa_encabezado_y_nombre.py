"""El acta de la mesa: encabezado y pie a la escala de los renglones, sin
«_X000D_», y el nombre del archivo como manda SINAC (14-10-2026).

Pedido de Yesid, con el acta 899 de CLINICA CHICAMOCHA y el documento
GESTION_DOCUMENTAL_SINAC_2026:

1. «El Excel, la parte del encabezado sale demasiado grande impidiendo que sea
   legible su lectura.» El modelo se dibujó para renglones en letra 17 (título
   en 34, rótulos en 16 y 17, 470 puntos hasta la tabla); con los renglones en
   Arial 10, el encabezado —que queda fijo— ocupaba casi toda la pantalla.
2. «Igual vea cómo sale la parte de abajo» (las firmas): «Esta acta presta
   mérito…» en 24, el nombre en Bookman 16 y el cargo y el correo en Calibri 11.
3. «Para colocar el nombre cuando descarguen tanto el PDF como el Excel»: la
   gestión documental de SINAC fija «ACTA Nº 859 ESE HUS - PREVISORA.pdf», con
   el símbolo «Nº» y ningún otro.

Además, en el acta 899 la descripción de la glosa decía «…DE LA UNIDAD
DE_X000D_»: el retorno de carro de Excel, que al pasar a MAYÚSCULAS dejó de
esconderse.

Los datos de las pruebas son inventados.
"""

from __future__ import annotations

import io
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import quote

import openpyxl
import pytest

from app.services import mesa_conciliacion as mesa
from app.services.acta_conciliacion_excel import leer_acta, sin_retornos_de_excel
from tests.test_api.test_mesa_conciliacion import cliente, db  # noqa: F401
from tests.test_api.test_mesa_lo_ya_aceptado_y_el_texto import (
    MODELO,
    TITULOS_NUEVA_EPS,
    _abrir_hoja,
    _hoja_nueva_eps,
    _la_factura_del_pantallazo,
)

HTML = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(encoding="utf-8")
MOTIVO = TITULOS_NUEVA_EPS.index("MOTIVO GLOSA INICIAL  ")


def _mesa(cliente, motivo=None):  # noqa: F811
    renglones = _la_factura_del_pantallazo()
    if motivo:
        renglones[0][MOTIVO] = motivo
    m = _abrir_hoja(cliente, _hoja_nueva_eps(*renglones))
    r = cliente.put(
        f"/conciliaciones/mesa/{m['id']}/encabezado",
        json={"razon_social": "CLINICA DE PRUEBA S.A.", "numero_acta": "899"},
    )
    assert r.status_code == 200, r.text
    return m


def _acta(cliente, m):  # noqa: F811
    r = cliente.get(f"/conciliaciones/mesa/{m['id']}/acta.xlsx")
    assert r.status_code == 200, r.text
    return r, openpyxl.load_workbook(io.BytesIO(r.content))["ACTA"]


# ══ 1 y 2. El encabezado y el pie, a la escala de los renglones ═══════════
@pytest.mark.skipif(not MODELO.is_file(), reason="falta el modelo del acta")
class TestElEncabezadoYElPie:
    def test_el_encabezado_ya_no_ocupa_la_pantalla(self, cliente):  # noqa: F811
        _, ws = _acta(cliente, _mesa(cliente))
        alto = sum(ws.row_dimensions[f].height or 15 for f in range(1, 12))
        assert alto < 260  # el modelo: 470 puntos hasta los títulos
        assert ws["H3"].font.sz == 20  # el título (34 en el modelo)
        assert ws["C7"].font.sz == 10 and ws["C9"].font.sz == 10  # los rótulos (16)
        assert ws["C11"].font.sz == 10 and ws["C11"].font.b  # los títulos (17)
        assert ws.row_dimensions[11].height < 60  # 128 en el modelo
        assert ws.sheet_view.zoomScale == 100

    def test_los_logos_se_achican_sin_deformarse(self, cliente):  # noqa: F811
        """En el modelo los logos van de celda a celda: achicar las filas los
        aplastaría. Salen con la misma proporción con que se ven en el modelo."""
        from openpyxl.utils import get_column_letter

        def proporcion_en_el_modelo(hoja, ancla):
            de, a = ancla._from, ancla.to
            ancho = sum(
                (hoja.column_dimensions[get_column_letter(c + 1)].width or 8.43) * 7 + 5
                for c in range(de.col, a.col)
            ) * 9525 + (a.colOff - de.colOff)
            alto = sum(
                (hoja.row_dimensions[f + 1].height or 15) for f in range(de.row, a.row)
            ) * 12700 + (a.rowOff - de.rowOff)
            return ancho / alto

        _, ws = _acta(cliente, _mesa(cliente))
        modelo = openpyxl.load_workbook(MODELO)["ACTA"]
        esperadas = sorted(proporcion_en_el_modelo(modelo, im.anchor) for im in modelo._images)
        filas_del_titulo = sum(ws.row_dimensions[f].height or 15 for f in (3, 4, 5))
        assert filas_del_titulo < 100  # antes: 150 puntos
        obtenidas = []
        for imagen in ws._images:
            ext = imagen.anchor.ext
            assert type(imagen.anchor).__name__ == "OneCellAnchor"
            assert 0 < ext.height <= filas_del_titulo * 12700  # cabe en el título
            obtenidas.append(ext.width / ext.height)
        assert len(obtenidas) == 2
        for obtenida, esperada in zip(sorted(obtenidas), esperadas):
            assert abs(obtenida - esperada) < 0.02

    def test_el_pie_a_la_misma_escala(self, cliente):  # noqa: F811
        m = _mesa(cliente)
        firmas = [{"nombre": "PERSONA DE PRUEBA", "cargo": "TECNICO", "correo": "a@b.co"}]
        cliente.put(f"/conciliaciones/mesa/{m['id']}/firmas", json={"firmas": firmas})
        _, ws = _acta(cliente, m)
        celdas = {
            c.value: c for fila in ws.iter_rows(min_row=18) for c in fila if c.value is not None
        }
        merito = next(c for v, c in celdas.items() if str(v).startswith("Esta acta presta"))
        assert merito.font.sz == 14  # 24 en el modelo
        nombre, cargo, correo = celdas["PERSONA DE PRUEBA"], celdas["TECNICO"], celdas["a@b.co"]
        # Las tres en la misma letra, la del rótulo, sin negrilla (antes el
        # nombre en Bookman 16 y el cargo y el correo en Calibri 11).
        for dato in (nombre, cargo, correo):
            assert (dato.font.name, dato.font.sz, bool(dato.font.b)) == (
                "Bookman Old Style",
                10,
                False,
            )
        assert celdas["NOMBRE: "].font.sz == 10 and celdas["NOMBRE: "].font.b

    def test_ninguna_fila_queda_mas_baja_que_su_letra(self, cliente):  # noqa: F811
        """Revisión del 14-10: en el pie del modelo había filas justas para su
        Bookman 16 (20,25 pt); achicadas ×10/17 quedaban en 11,9 con letra 10."""
        m = _mesa(cliente)
        firmas = [
            {"nombre": f"PERSONA {n}", "cargo": "CARGO DE PRUEBA", "correo": f"{n}@b.co"}
            for n in range(4)
        ]
        cliente.put(f"/conciliaciones/mesa/{m['id']}/firmas", json={"firmas": firmas})
        _, ws = _acta(cliente, m)
        for fila in list(range(1, 12)) + list(range(19, ws.max_row + 1)):
            letras = [float(c.font.sz) for c in ws[fila] if c.value not in (None, "") and c.font.sz]
            alto = ws.row_dimensions[fila].height
            if letras and alto:
                assert alto >= max(letras) * 1.35 - 0.01, (fila, alto, max(letras))

    def test_los_logos_siguen_centrados(self, cliente):  # noqa: F811
        from openpyxl.utils import get_column_letter

        def x(hoja, col, off):
            ancho = lambda c: (
                (hoja.column_dimensions[get_column_letter(c + 1)].width or 8.43) * 7 + 5
            )  # noqa: E731
            return sum(ancho(c) for c in range(col)) * 9525 + off

        modelo = openpyxl.load_workbook(MODELO)["ACTA"]
        centros_modelo = sorted(
            (
                x(modelo, im.anchor._from.col, im.anchor._from.colOff)
                + x(modelo, im.anchor.to.col, im.anchor.to.colOff)
            )
            / 2
            for im in modelo._images
        )
        _, ws = _acta(cliente, _mesa(cliente))
        centros = sorted(
            x(ws, im.anchor._from.col, im.anchor._from.colOff) + im.anchor.ext.width / 2
            for im in ws._images
        )
        for centro, esperado in zip(centros, centros_modelo):
            assert abs(centro - esperado) < 10 * 9525  # menos de 10 píxeles

    def test_el_dato_de_la_firma_a_la_altura_de_su_rotulo(self, cliente):  # noqa: F811
        m = _mesa(cliente)
        firmas = [{"nombre": "PERSONA DE PRUEBA", "cargo": "TECNICO", "correo": "a@b.co"}]
        cliente.put(f"/conciliaciones/mesa/{m['id']}/firmas", json={"firmas": firmas})
        _, ws = _acta(cliente, m)
        celda = next(c for f in ws.iter_rows(min_row=18) for c in f if c.value == "TECNICO")
        rotulo = ws.cell(celda.row, celda.column - 1)
        assert celda.alignment.vertical == rotulo.alignment.vertical

    def test_los_renglones_siguen_en_arial_10(self, cliente):  # noqa: F811
        _, ws = _acta(cliente, _mesa(cliente))
        assert (ws["E12"].font.name, ws["E12"].font.sz) == ("Arial", 10)


# ══ El «_X000D_» de Excel ═════════════════════════════════════════════════
class TestElRetornoDeExcel:
    @pytest.mark.parametrize(
        "crudo, limpio",
        [
            ("DE LA UNIDAD DE_x000D_\nCONCENTRADO", "DE LA UNIDAD DE\nCONCENTRADO"),
            ("DE LA UNIDAD DE_X000D_\nCONCENTRADO", "DE LA UNIDAD DE\nCONCENTRADO"),
            ("UNO\r\nDOS\rTRES", "UNO\nDOS\nTRES"),
            ("UNO_X000A_DOS_x0009_TRES", "UNO\nDOS\tTRES"),
            # El salto que se pega desde Word, y otros códigos de control.
            ("FALTA SOPORTE_x000B_DE LA ORDEN", "FALTA SOPORTE\nDE LA ORDEN"),
            ("UNO_x0001_DOS", "UNO DOS"),
            ("SIN NADA", "SIN NADA"),
        ],
    )
    def test_se_quita(self, crudo, limpio):
        assert sin_retornos_de_excel(crudo) == limpio

    @pytest.mark.skipif(not MODELO.is_file(), reason="falta el modelo del acta")
    def test_no_sale_en_el_acta_ni_en_la_mesa(self, cliente):  # noqa: F811
        m = _mesa(cliente, motivo="SE GLOSA DE LA UNIDAD DE_x000D_\nCONCENTRADO")
        assert m["lineas"][0]["descripcion"] == "SE GLOSA DE LA UNIDAD DE\nCONCENTRADO"
        r, ws = _acta(cliente, m)
        assert ws["J12"].value == "SE GLOSA DE LA UNIDAD DE\nCONCENTRADO"
        assert "_X000D_" not in leer_acta(r.content).lineas[0].descripcion

    def test_en_mayuscula_los_codigos_de_excel_no_se_rompen(self):
        from app.services.acta_conciliacion_excel import en_mayuscula_para_excel

        assert en_mayuscula_para_excel("dato_x00e9_fin") == "DATO_x00E9_FIN"
        assert en_mayuscula_para_excel("falta_x000B_orden") == "FALTA\nORDEN"

    def test_el_panel_del_renglon_tambien_sale_limpio(self, cliente, db):  # noqa: F811
        """Una mesa abierta antes del arreglo tiene el «_x000D_» guardado."""
        from app.models.db import MesaLineaRecord

        m = _mesa(cliente)
        renglon = db.query(MesaLineaRecord).filter_by(id=m["lineas"][0]["id"]).first()
        renglon.descripcion = "SE GLOSA DE LA UNIDAD DE_x000D_\nCONCENTRADO"
        db.commit()
        r = cliente.get(f"/conciliaciones/mesa/{m['id']}/linea/{m['lineas'][0]['id']}")
        assert r.json()["descripcion"] == "SE GLOSA DE LA UNIDAD DE\nCONCENTRADO"

    def test_un_acta_que_ya_lo_trae_en_mayuscula_se_lee_limpia(self):
        """El acta 899 salió del motor con «_X000D_»: al volver a subirla, se
        limpia."""
        from app.services.acta_conciliacion_excel import _texto

        assert _texto("UNIDAD DE_X000D_\nCONCENTRADO") == "UNIDAD DE\nCONCENTRADO"


# ══ 3. El nombre del archivo ══════════════════════════════════════════════
class TestElNombreDelArchivo:
    @pytest.mark.parametrize(
        "razon, corto",
        [
            ("CLINICA CHICAMOCHA S.A.", "CLINICA CHICAMOCHA"),
            ("SOS S.A.S", "SOS"),
            ("LA PREVISORA S.A. COMPAÑIA DE SEGUROS", "LA PREVISORA COMPAÑIA DE SEGUROS"),
            ("Clínica Ltda.", "CLÍNICA"),
        ],
    )
    def test_el_nombre_corto_sugerido_quita_la_forma_legal(self, razon, corto):
        assert mesa.nombre_corto_sugerido(razon) == corto

    @pytest.mark.parametrize(
        "numero, corto, razon, nombre",
        [
            ("899", "CHICAMOCHA", "", "ACTA Nº 899 ESE HUS - CHICAMOCHA"),
            ("899", "", "CLINICA CHICAMOCHA S.A.", "ACTA Nº 899 ESE HUS - CLINICA CHICAMOCHA"),
            # Solo «Nº»: lo que se haya escrito delante del número sobra.
            ("N° 899", "previsora", "", "ACTA Nº 899 ESE HUS - PREVISORA"),
            ("# 427", "X", "", "ACTA Nº 427 ESE HUS - X"),
            ("", "", "", "ACTA Nº SIN NUMERO ESE HUS - ENTIDAD"),
            # Lo que Windows no deja en un nombre de archivo.
            ("12/3", 'A:B"C', "", "ACTA Nº 12 3 ESE HUS - A B C"),
        ],
    )
    def test_como_manda_sinac(self, numero, corto, razon, nombre):
        m = SimpleNamespace(numero_acta=numero, nombre_corto=corto, razon_social=razon)
        assert mesa.nombre_del_archivo(m) == nombre

    def test_un_nombre_largo_no_pierde_el_optimizada(self):
        nombre = mesa.nombre_de_archivo_del_acta(
            "899",
            "UNION TEMPORAL " + "SERVICIOS DE SALUD INTEGRALES " * 6 + "S.A.S.",
            "",
            "OPTIMIZADA",
        )
        assert nombre.endswith(" - OPTIMIZADA") and len(nombre) <= 150
        assert nombre.startswith("ACTA Nº 899 ESE HUS - UNION TEMPORAL")

    def test_el_pdf_no_repite_el_simbolo(self, cliente):  # noqa: F811
        if not MODELO.is_file():
            pytest.skip("falta el modelo del acta")
        import pdfplumber

        m = _mesa(cliente)
        r = cliente.put(
            f"/conciliaciones/mesa/{m['id']}/encabezado", json={"numero_acta": "N° 899"}
        )
        assert cliente.get(f"/conciliaciones/mesa/{m['id']}").json()["numero_acta"] == "899"
        r = cliente.get(f"/conciliaciones/mesa/{m['id']}/acta.pdf")
        with pdfplumber.open(io.BytesIO(r.content)) as doc:
            texto = doc.pages[0].extract_text() or ""
        assert "Acta Nº 899 · página 1" in texto and "N° 899" not in texto

    def test_armar_y_descargar_acta_tambien(self):
        armar = HTML[HTML.index("/conciliaciones/acta-excel/armar'") :][:2000]
        assert "a.download = mesaNombreDescarga(r," in armar

    def test_el_excel_el_pdf_y_el_optimizado(self, cliente):  # noqa: F811
        if not MODELO.is_file():
            pytest.skip("falta el modelo del acta")
        m = _mesa(cliente)
        r = cliente.put(
            f"/conciliaciones/mesa/{m['id']}/encabezado", json={"nombre_corto": "chicamocha"}
        )
        assert r.json()["nombre_del_archivo"] == "ACTA Nº 899 ESE HUS - CHICAMOCHA"
        base = quote("ACTA Nº 899 ESE HUS - CHICAMOCHA")
        for ruta, final in (
            ("acta.xlsx", base + ".xlsx"),
            ("acta.pdf", base + ".pdf"),
            ("acta-optimizada.xlsx", base + quote(" - OPTIMIZADA") + ".xlsx"),
        ):
            cd = cliente.get(f"/conciliaciones/mesa/{m['id']}/{ruta}").headers[
                "content-disposition"
            ]
            assert cd.endswith("filename*=UTF-8''" + final), cd
            # Y uno en ASCII para el navegador que no lea filename*.
            assert 'filename="ACTA No 899 ESE HUS - CHICAMOCHA' in cd

    def test_la_mesa_trae_el_nombre(self, cliente):  # noqa: F811
        m = _mesa(cliente)
        datos = cliente.get(f"/conciliaciones/mesa/{m['id']}").json()
        assert datos["nombre_del_archivo"] == "ACTA Nº 899 ESE HUS - CLINICA DE PRUEBA"
        assert datos["nombre_corto_sugerido"] == "CLINICA DE PRUEBA"
        assert datos["nombre_corto"] == ""


class TestLaPantalla:
    def test_la_casilla_del_nombre_corto(self):
        assert 'id="mesa-d-corto"' in HTML and "['mesa-d-corto', 'nombre_corto']" in HTML
        assert 'id="mesa-d-archivo"' in HTML
        pintar = HTML[HTML.index("function mesaPintarDatosActa") :][:600]
        assert "mesaPintarNombreDelArchivo()" in pintar

    def test_las_descargas_usan_el_nombre_del_servidor(self):
        for funcion in ("mesaDescargar", "mesaDescargarPdf", "mesaDescargarOptimizada"):
            cuerpo = HTML[HTML.index(f"async function {funcion}(") :][:1300]
            assert "a.download = mesaNombreDescarga(r," in cuerpo, funcion
        lector = HTML[HTML.index("function mesaNombreDescarga") :][:500]
        assert "filename\\*=UTF-8''" in lector and "decodeURIComponent" in lector


def test_el_pdf_usa_el_simbolo_de_sinac():
    """«Para hacer referencia al número de acta, se debe utilizar
    exclusivamente el símbolo (Nº)»."""
    fuente = (
        Path(__file__).resolve().parents[2] / "app" / "services" / "acta_conciliacion_pdf.py"
    ).read_text(encoding="utf-8")
    assert 'f"Acta Nº {numero} · página {doc.page}"' in fuente
