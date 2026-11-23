"""Pruebas de `tools/expedientes_adres.py`: el expediente de cada factura del ADRES.

17-11-2026, paquete 31112. Yesid pidió dejar cada factura con sus archivos
finales «sin modificar las carpetas originales», en «una carpeta de resultados
separada», y no dar nada por bueno sin comprobarlo.

Todo lo de aquí es inventado: pacientes, documentos, facturas y CUFE. Los PDF se
arman en la prueba, con la misma forma de los de verdad:

- el folio que une el gestor con PDFsam abre con una hoja de índice
  («2 HISTORIA CLINICA ____ 2»);
- las hojas de la historia clínica traen el documento del paciente;
- la factura trae su número y su CUFE; el detallado, su número y su total.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

_TOOLS = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS))

fitz = pytest.importorskip("pymupdf")
openpyxl = pytest.importorskip("openpyxl")

import expedientes_adres as ex  # noqa: E402
from _dinero import a_numero  # noqa: E402

NIT = "680010079201"
PACIENTE = "1098000111"
OTRO_PACIENTE = "1007000222"
CUFE = "ab12" * 24


# ─── Con qué se arma un paquete de mentiras ──────────────────────────────────


def _pdf(ruta: Path, paginas: list[str], productor: str = "") -> Path:
    doc = fitz.open()
    for texto in paginas:
        pagina = doc.new_page()
        y = 72
        for linea in texto.split("\n"):
            pagina.insert_text((60, y), linea, fontsize=7)
            y += 12
    if productor:
        doc.set_metadata({"producer": productor, "creator": "PDFsam Basic v5.2.9"})
    ruta.parent.mkdir(parents=True, exist_ok=True)
    doc.save(ruta)
    doc.close()
    return ruta


def hojas(etiqueta: str, cuantas: int, paciente: str = PACIENTE) -> list[str]:
    """Hojas de historia clínica, distintas entre sí, con el documento del paciente."""
    return [
        f"Fecha y Hora de Impresión Página {i}/{cuantas} EVOLUCION MEDICA\n"
        f"HISTORIA CLINICA : 192851 {paciente} INGRESO: 25/09/2024\n"
        f"PACIENTE: PRUEBA DE MENTIRAS - {etiqueta} - hoja {i} de {cuantas}"
        for i in range(1, cuantas + 1)
    ]


def soporte(ruta: Path, etiqueta: str, cuantas: int, paciente: str = PACIENTE) -> Path:
    return _pdf(ruta, hojas(etiqueta, cuantas, paciente))


def portada_vieja(entradas: list[list]):
    """El índice que deja PDFsam, con las medidas del folio real de la HUS461890:
    «2 HISTORIA CLINICA ____ 2», sin punto, en letra de 13,17 y el número en 508."""
    doc = fitz.open()
    pagina = doc.new_page(width=612, height=792)
    y = 68.0
    for titulo, numero in entradas:
        pagina.insert_text((67, y), titulo, fontname="helv", fontsize=13.17)
        pagina.insert_text((508, y), f"  {numero}", fontname="helv", fontsize=13.17)
        y += 23
    return doc


def folio_del_gestor(
    ruta: Path, entradas: list[list], paginas: list[str], nueva: bool = False
) -> Path:
    """Un folio ya unido: la hoja de índice y después los soportes.

    Por defecto con la portada VIEJA, la de PDFsam, que es como venían las
    carpetas «…-OK» del 31112. Con `nueva`, con la portada que hace el bot.
    """
    doc = ex.hoja_de_portada(entradas) if nueva else portada_vieja(entradas)
    cuerpo = fitz.open(_pdf(ruta.with_suffix(".cuerpo.pdf"), paginas))
    doc.insert_pdf(cuerpo)
    cuerpo.close()
    ruta.with_suffix(".cuerpo.pdf").unlink()
    doc.set_metadata({"producer": "SAMBox 3.0.18", "creator": "PDFsam Basic v5.2.9"})
    doc.save(ruta)
    doc.close()
    return ruta


def cufe_de(factura: str) -> str:
    return hashlib.sha384(factura.encode()).hexdigest()


def hoja_factura(factura: str, cufe: str = CUFE) -> str:
    return f"FACTURA ELECTRONICA DE VENTA No. {factura}\nE.S.E. HOSPITAL - ADRES\nCUFE {cufe}"


def hoja_dian(factura: str, cufe: str = CUFE) -> str:
    return f"Representación Gráfica {factura}\nCódigo Único de Factura - CUFE {cufe}"


def hoja_detallado(factura: str, total: str = "604.200,00", nota: str = "") -> str:
    return (
        f"DETALLADO DE FACTURA {factura}\nCLIENTE ADRES{nota}\n29112 TERAPIA FISICA 19,00\n"
        f"VALOR SUBTOTAL DE SERVICIOS PRESTADOS 1 $ {total}\n"
        f"VALOR TOTAL ORDEN DE SERVICIO $ {total}\nTOTAL:"
    )


def factura_pdf(ruta: Path, factura: str, cufe: str = CUFE, dian: bool = True) -> Path:
    paginas = [hoja_factura(factura, cufe)]
    if dian:
        paginas.append(hoja_dian(factura, cufe))
    return _pdf(ruta, paginas)


def detallado_pdf(ruta: Path, factura: str, total: str = "604.200,00") -> Path:
    return _pdf(ruta, [hoja_detallado(factura, total)])


def xml(ruta: Path, factura: str, paciente: str = PACIENTE, cufe: str = CUFE) -> Path:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(
        '<?xml version="1.0" encoding="utf-8"?><AttachedDocument>'
        f"<cbc:ParentDocumentID>{factura}</cbc:ParentDocumentID>"
        f'<cbc:UUID schemeName="CUFE-SHA384">{cufe}</cbc:UUID>'
        f'<cac:Person><cbc:ID schemeID="Cédula de ciudadanía">{paciente}</cbc:ID></cac:Person>'
        '<cbc:PayableAmount currencyID="COP">604200.00</cbc:PayableAmount>'
        "</AttachedDocument>",
        encoding="utf-8",
    )
    return ruta


class PaqueteDePrueba:
    def __init__(self, raiz: Path):
        self.raiz = raiz / "PAQ" / "7.PAQUETE 99999-  Prueba 18"
        self.soportes = self.raiz / "4. SOPORTES"
        self.facturas = self.raiz / "2.FACTURA-XML"
        self.detallados = self.raiz / "DETALLADOS"
        self.salida = raiz / "RESULTADOS"
        for carpeta in (self.soportes, self.facturas, self.detallados):
            carpeta.mkdir(parents=True)
        self.esperado: dict[str, float] = {}

    def origen(self, factura: str, paciente: str = PACIENTE, total: str = "604.200,00") -> None:
        """Lo que hay de la factura fuera de la carpeta del gestor."""
        cufe = cufe_de(factura)
        factura_pdf(self.facturas / f"{NIT}_{factura}_FACTURA.pdf", factura, cufe)
        xml(self.facturas / f"{NIT}_{factura}_FACTURA.xml", factura, paciente, cufe)
        detallado_pdf(self.detallados / "DETALLADOS_PDF" / f"{factura}.pdf", factura, total)
        self.esperado[factura] = a_numero(total)

    def cuadre(self) -> None:
        libro = openpyxl.Workbook()
        hoja = libro.active
        hoja.title = "CUADRE"
        hoja.append(["FACTURA", "ESTADO", "DETALLADO QUE QUEDA (lo que se sigue reclamando)"])
        for factura, valor in self.esperado.items():
            hoja.append([factura, "CERRADA", valor])
        libro.save(self.detallados / "CUADRE_SIN_ACEPTADO_99999.xlsx")

    def carpeta(self, responsable: str, nombre: str) -> Path:
        carpeta = self.soportes / responsable / nombre
        carpeta.mkdir(parents=True, exist_ok=True)
        return carpeta

    def correr(self, *extra: str) -> int:
        return ex.main(
            [
                "--paquete",
                str(self.raiz.parent / "7.PAQUETE 99999*"),
                "--salida",
                str(self.salida),
                *extra,
            ]
        )

    def inventario(self) -> dict:
        datos = json.loads((self.salida / ex.NOMBRE_INVENTARIO).read_text(encoding="utf-8"))
        return {e["factura"]: e for e in datos["expedientes"]}

    def control(self) -> dict[str, dict]:
        hoja = openpyxl.load_workbook(self.salida / ex.NOMBRE_CONTROL)["CONTROL"]
        filas = list(hoja.iter_rows(values_only=True))
        return {f[2]: dict(zip(filas[0], f, strict=True)) for f in filas[1:]}

    def final(self, responsable: str, factura: str, tipo: str) -> Path:
        return self.salida / responsable / factura / f"{NIT}_{factura}_{tipo}"

    def huella(self) -> str:
        """Todo lo que hay en el paquete: nombres y contenido."""
        h = hashlib.sha1()  # noqa: S324
        for ruta in sorted(self.raiz.rglob("*")):
            h.update(str(ruta.relative_to(self.raiz)).encode())
            if ruta.is_file():
                h.update(ruta.read_bytes())
        return h.hexdigest()


@pytest.fixture()
def paq(tmp_path: Path) -> PaqueteDePrueba:
    return PaqueteDePrueba(tmp_path)


def textos(ruta: Path) -> list[str]:
    doc = fitz.open(ruta)
    try:
        return [" ".join(p.get_text().split()) for p in doc]
    finally:
        doc.close()


def con_sueltos(paq: PaqueteDePrueba, factura: str = "HUS100002", responsable: str = "CAROLINA"):
    """Una factura con dos soportes numerados por el gestor."""
    paq.origen(factura)
    carpeta = paq.carpeta(responsable, factura)
    soporte(carpeta / "2 HISTORIA CLINICA.pdf", "historia", 5)
    soporte(carpeta / "6 OTROS.pdf", "otros", 2)
    return carpeta


# ─── Los originales no se tocan ──────────────────────────────────────────────


class TestLosOriginalesNoSeTocan:
    def test_despues_de_armar_el_paquete_queda_identico(self, paq):
        con_sueltos(paq)
        (paq.soportes / "CAROLINA" / "apuntes del paquete.txt").write_text("pendientes", "utf-8")
        antes = paq.huella()
        assert paq.correr("--aplicar") == 0
        assert paq.huella() == antes
        assert paq.final("CAROLINA", "HUS100002", "EPICRIS.pdf").exists()

    def test_el_control_no_se_guarda_encima_de_un_archivo_del_paquete(self, paq):
        """El error que salió en las pruebas del 17-11: una variable repetida
        mandaba el Excel de control a la ruta del último archivo sin asociar."""
        con_sueltos(paq)
        suelto = paq.soportes / "CAROLINA" / "apuntes del paquete.txt"
        suelto.write_text("pendientes", "utf-8")
        assert paq.correr() == 0
        assert suelto.read_text("utf-8") == "pendientes"
        assert (paq.salida / ex.NOMBRE_CONTROL).exists()

    def test_la_zona_no_deja_escribir_fuera_de_los_resultados(self, paq, tmp_path):
        zona = ex.Zona(paq.salida)
        with pytest.raises(ex.FueraDeLaSalida):
            zona.texto(paq.soportes / "intruso.txt", "no")
        with pytest.raises(ex.FueraDeLaSalida):
            zona.copiar(tmp_path / "x", paq.salida / ".." / "PAQ" / "intruso.pdf")
        assert not (paq.soportes / "intruso.txt").exists()

    def test_los_resultados_no_pueden_quedar_dentro_del_paquete(self, paq):
        con_sueltos(paq)
        dentro = paq.raiz / "RESULTADOS"
        assert ex.main(["--paquete", str(paq.raiz), "--salida", str(dentro)]) == 2
        assert not dentro.exists()

    def test_ni_el_paquete_dentro_de_los_resultados(self, paq):
        con_sueltos(paq)
        assert ex.main(["--paquete", str(paq.raiz), "--salida", str(paq.raiz.parent)]) == 2

    def test_la_simulacion_no_arma_ningun_folio(self, paq):
        con_sueltos(paq)
        assert paq.correr() == 0
        assert not list(paq.salida.rglob("*.pdf"))
        assert not list(paq.salida.rglob("*.xml"))
        assert paq.control()["HUS100002"]["Estado final"] == "LISTA PARA ARMAR"


# ─── El folio de los soportes ────────────────────────────────────────────────


class TestElFolioDeLosSoportes:
    def test_la_portada_numera_de_seguido_aunque_el_gestor_los_hubiera_numerado(self, paq):
        """«6 OTROS» era de la portada vieja: en la nueva los renglones van 1, 2, 3."""
        con_sueltos(paq)
        paq.correr("--aplicar")
        final = paq.final("CAROLINA", "HUS100002", "EPICRIS.pdf")
        datos = ex.mirar_pdf(final)
        assert datos.portada == [["1.HISTORIA CLINICA", 2], ["2.OTROS", 7]]
        assert datos.paginas == 1 + 5 + 2
        assert "historia - hoja 1 de 5" in textos(final)[1]
        assert "otros - hoja 1 de 2" in textos(final)[6]
        fila = paq.control()["HUS100002"]
        assert fila["Estado inicial"] == ex.ESTADO_SEPARADOS
        assert fila["Estado final"] == "COMPLETO"
        assert fila["¿Tiene portada?"] == "SÍ, se le puso"
        assert fila["Páginas del PDF de soportes"] == 8

    def test_los_soportes_sin_numero_van_en_el_orden_de_la_hoja_del_area(self, paq):
        paq.origen("HUS100003")
        carpeta = paq.carpeta("OSCAR", "HUS100003")
        soporte(carpeta / "OTROS.pdf", "otros", 1)
        soporte(carpeta / "HC.pdf", "historia", 3)
        soporte(carpeta / "EPI.pdf", "epicrisis", 2)
        paq.correr("--aplicar")
        datos = ex.mirar_pdf(paq.final("OSCAR", "HUS100003", "EPICRIS.pdf"))
        assert datos.portada == [["1.EPICRISIS", 2], ["2.HISTORIA CLINICA", 4], ["3.OTROS", 7]]

    def test_al_folio_de_una_carpeta_ok_se_le_cambia_la_portada_vieja_por_la_nueva(self, paq):
        """«quitarle la portada vieja que tienen las carpetas que tienen ok y dejar
        las nuevas» (Yesid, 17-11-2026)."""
        paq.origen("HUS100004")
        carpeta = paq.carpeta("CAROLINA", "HUS100004-OK")
        folio_del_gestor(
            carpeta / f"{NIT}_HUS100004_EPICRIS.pdf",
            [["2 HISTORIA CLINICA", 2], ["6 OTROS", 6]],
            hojas("historia", 4) + hojas("otros", 2),
        )
        antes = paq.huella()
        paq.correr("--aplicar")
        assert paq.huella() == antes  # el folio del gestor sigue igual en su carpeta
        final = paq.final("CAROLINA", "HUS100004", "EPICRIS.pdf")
        datos = ex.mirar_pdf(final)
        assert datos.portada == [["1.HISTORIA CLINICA", 2], ["2.OTROS", 6]]
        assert datos.paginas == 1 + 4 + 2
        paginas = textos(final)
        assert "6 OTROS" not in paginas[0]  # la portada vieja no quedó
        assert "historia - hoja 1 de 4" in paginas[1] and "otros - hoja 2 de 2" in paginas[6]
        fila = paq.control()["HUS100004"]
        assert fila["¿Tiene portada?"] == "Traía la vieja: se le puso la nueva"
        assert fila["Estado inicial"] == ex.ESTADO_SIN_PORTADA
        assert fila["Estado final"] == "COMPLETO"

    def test_el_folio_que_ya_trae_la_portada_nueva_se_copia_igual(self, paq):
        paq.origen("HUS100104")
        carpeta = paq.carpeta("CAROLINA", "HUS100104-OK")
        folio = folio_del_gestor(
            carpeta / f"{NIT}_HUS100104_EPICRIS.pdf",
            [["1.HISTORIA CLINICA", 2], ["2.OTROS", 6]],
            hojas("historia", 4) + hojas("otros", 2),
            nueva=True,
        )
        paq.correr("--aplicar")
        final = paq.final("CAROLINA", "HUS100104", "EPICRIS.pdf")
        assert final.read_bytes() == folio.read_bytes()
        fila = paq.control()["HUS100104"]
        assert fila["¿Tiene portada?"] == "SÍ, ya traía la nueva"
        assert fila["Estado inicial"] == ex.ESTADO_FALTA_FACTURA
        assert fila["Estado final"] == "COMPLETO"

    def test_los_sueltos_que_ya_estan_en_el_folio_no_se_repiten(self, paq):
        paq.origen("HUS100005")
        carpeta = paq.carpeta("CAROLINA", "HUS100005")
        soporte(carpeta / "2 HISTORIA CLINICA.pdf", "historia", 4)
        soporte(carpeta / "6 OTROS.pdf", "otros", 2)
        folio_del_gestor(
            carpeta / f"{NIT}_HUS100005_EPICRIS.pdf",
            [["2 HISTORIA CLINICA", 2], ["6 OTROS", 6]],
            hojas("historia", 4) + hojas("otros", 2),
        )
        paq.correr("--aplicar")
        assert ex.mirar_pdf(paq.final("CAROLINA", "HUS100005", "EPICRIS.pdf")).paginas == 7
        usos = {f["archivo"]: f["uso"] for f in paq.inventario()["HUS100005"]["fuentes"]}
        assert "no se repite" in usos["2 HISTORIA CLINICA.pdf"]
        assert "no se repite" in usos["6 OTROS.pdf"]

    def test_el_soporte_suelto_que_el_folio_no_traia_entra_al_folio_nuevo(self, paq):
        paq.origen("HUS100006")
        carpeta = paq.carpeta("CAROLINA", "HUS100006")
        soporte(carpeta / "3 AYUDAS DIAGNOSTICAS.pdf", "laboratorios", 2)
        folio_del_gestor(
            carpeta / f"{NIT}_HUS100006_EPICRIS.pdf",
            [["2 HISTORIA CLINICA", 2]],
            hojas("historia", 4),
        )
        paq.correr("--aplicar")
        datos = ex.mirar_pdf(paq.final("CAROLINA", "HUS100006", "EPICRIS.pdf"))
        assert datos.portada == [["1.HISTORIA CLINICA", 2], ["2.AYUDAS DIAGNOSTICAS", 6]]
        assert datos.paginas == 1 + 4 + 2
        fila = paq.control()["HUS100006"]
        assert fila["Estado final"] == "COMPLETO"
        assert "3 AYUDAS DIAGNOSTICAS.pdf" in fila["Observaciones"]

    def test_unido_sin_portada_se_arma_desde_los_sueltos_sin_repetir(self, paq):
        paq.origen("HUS100007")
        carpeta = paq.carpeta("OSCAR", "HUS100007")
        soporte(carpeta / "HC.pdf", "historia", 4)
        soporte(carpeta / "OTROS.pdf", "otros", 2)
        _pdf(
            carpeta / f"{NIT}_HUS100007_EPICRIS.pdf",
            hojas("historia", 4) + hojas("otros", 2),
            productor="SAMBox 3.0.18",
        )
        paq.correr("--aplicar")
        datos = ex.mirar_pdf(paq.final("OSCAR", "HUS100007", "EPICRIS.pdf"))
        assert datos.paginas == 1 + 4 + 2
        assert datos.portada == [["1.HISTORIA CLINICA", 2], ["2.OTROS", 6]]
        assert paq.control()["HUS100007"]["Estado inicial"] == ex.ESTADO_SIN_PORTADA

    def test_unido_sin_portada_y_sin_sueltos_queda_pendiente(self, paq):
        paq.origen("HUS100008")
        carpeta = paq.carpeta("OSCAR", "HUS100008")
        _pdf(carpeta / f"{NIT}_HUS100008_EPICRIS.pdf", hojas("todo", 6), productor="SAMBox 3.0.18")
        paq.correr("--aplicar")
        fila = paq.control()["HUS100008"]
        assert fila["Estado inicial"] == ex.ESTADO_SIN_PORTADA
        assert fila["Estado final"] == "PENDIENTE"
        assert "sin portada" in fila["Motivo por el que quedó pendiente"]
        assert not paq.final("OSCAR", "HUS100008", "EPICRIS.pdf").exists()

    def test_unido_sin_portada_con_hojas_de_mas_queda_pendiente(self, paq):
        paq.origen("HUS100009")
        carpeta = paq.carpeta("OSCAR", "HUS100009")
        soporte(carpeta / "HC.pdf", "historia", 3)
        _pdf(
            carpeta / f"{NIT}_HUS100009_EPICRIS.pdf",
            hojas("historia", 3) + hojas("lo que ya no está suelto", 2),
            productor="SAMBox 3.0.18",
        )
        paq.correr("--aplicar")
        fila = paq.control()["HUS100009"]
        assert fila["Estado final"] == "PENDIENTE"
        assert "2 página(s)" in fila["Motivo por el que quedó pendiente"]

    def test_dos_copias_del_mismo_soporte_entran_una_sola_vez(self, paq):
        paq.origen("HUS100010")
        carpeta = paq.carpeta("OSCAR", "HUS100010")
        soporte(carpeta / "HC.pdf", "historia", 3)
        soporte(carpeta / "HC (2).pdf", "historia", 3)
        paq.correr("--aplicar")
        assert ex.mirar_pdf(paq.final("OSCAR", "HUS100010", "EPICRIS.pdf")).paginas == 1 + 3

    def test_el_soporte_de_otro_paciente_no_se_une(self, paq):
        paq.origen("HUS100011")
        paq.origen("HUS100012", paciente=OTRO_PACIENTE)
        soporte(paq.carpeta("OSCAR", "HUS100011") / "HC.pdf", "historia", 2)
        soporte(paq.carpeta("OSCAR", "HUS100012") / "HC.pdf", "ajena", 2, paciente=PACIENTE)
        paq.correr("--aplicar")
        control = paq.control()
        assert control["HUS100011"]["Estado final"] == "COMPLETO"
        assert control["HUS100012"]["Estado final"] == "PENDIENTE"
        assert control["HUS100012"]["Estado inicial"] == ex.ESTADO_INCOMPLETO
        assert "HUS100011" in control["HUS100012"]["Motivo por el que quedó pendiente"]
        assert not paq.final("OSCAR", "HUS100012", "EPICRIS.pdf").exists()

    def test_la_respuesta_a_glosa_va_de_primera_y_en_la_portada(self, paq, tmp_path):
        """«y esa va en la portada debe ir»: 1.RESPUESTA A GLOSA, 2.HISTORIA CLINICA…"""
        paq.origen("HUS100013")
        carpeta = paq.carpeta("CAROLINA", "HUS100013-OK")
        folio_del_gestor(
            carpeta / f"{NIT}_HUS100013_EPICRIS.pdf",
            [["2 HISTORIA CLINICA", 2], ["6 OTROS", 5]],
            hojas("historia", 3) + hojas("otros", 1),
        )
        respuestas = tmp_path / "RESPUESTAS"
        _pdf(
            respuestas / "RTA_ADRES_HUS100013.pdf",
            [f"RESPUESTA A GLOSA HUS100013 hoja {i} " * 4 for i in (1, 2)],
        )
        paq.correr("--aplicar", "--respuestas", str(respuestas))
        final = paq.final("CAROLINA", "HUS100013", "EPICRIS.pdf")
        datos = ex.mirar_pdf(final)
        assert datos.portada == [
            ["1.RESPUESTA A GLOSA", 2],
            ["2.HISTORIA CLINICA", 4],
            ["3.OTROS", 7],
        ]
        assert datos.paginas == 1 + 2 + 3 + 1
        assert "RESPUESTA A GLOSA HUS100013 hoja 1" in textos(final)[1]
        assert paq.control()["HUS100013"]["¿Trae la respuesta a glosa?"] == "SÍ"

    def test_un_pdf_danado_deja_pendiente_esa_factura_y_no_tumba_las_demas(self, paq):
        con_sueltos(paq, "HUS100014")
        paq.origen("HUS100015")
        carpeta = paq.carpeta("OSCAR", "HUS100015")
        soporte(carpeta / "HC.pdf", "historia", 2)
        (carpeta / "OTROS.pdf").write_bytes(b"esto no es un PDF")
        assert paq.correr("--aplicar") == 0
        control = paq.control()
        assert control["HUS100014"]["Estado final"] == "COMPLETO"
        assert control["HUS100015"]["Estado final"] == "PENDIENTE"
        assert "OTROS.pdf" in control["HUS100015"]["Motivo por el que quedó pendiente"]


# ─── El folio de la factura y el XML ─────────────────────────────────────────


class TestElFolioDeLaFactura:
    def test_el_detallado_va_de_segundo_y_la_dian_de_tercera(self, paq):
        con_sueltos(paq)
        paq.correr("--aplicar")
        paginas = textos(paq.final("CAROLINA", "HUS100002", "FACTURA.pdf"))
        assert len(paginas) == 3
        assert paginas[0].startswith("FACTURA ELECTRONICA DE VENTA No. HUS100002")
        assert paginas[1].startswith("DETALLADO DE FACTURA HUS100002")
        assert paginas[2].startswith("Representación Gráfica HUS100002")

    def test_el_detallado_que_no_suma_lo_del_cuadre_no_entra(self, paq):
        """El de antes de quitarle lo aceptado no puede colarse en el folio."""
        con_sueltos(paq)
        paq.esperado["HUS100002"] = 500_000.0
        paq.cuadre()
        paq.correr("--aplicar")
        fila = paq.control()["HUS100002"]
        assert fila["Estado final"] == "PENDIENTE"
        assert "CUADRE" in fila["Motivo por el que quedó pendiente"]
        assert not paq.final("CAROLINA", "HUS100002", "FACTURA.pdf").exists()

    def test_sin_cuadre_el_detallado_entra_pero_queda_el_aviso(self, paq):
        """Sin el CUADRE no hay con qué saber si es el de sin lo aceptado: se dice."""
        con_sueltos(paq)
        paq.correr("--aplicar")
        fila = paq.control()["HUS100002"]
        assert fila["Estado final"] == "COMPLETO"
        assert fila["Resultado de la validación"] == "OK, CON AVISOS"
        assert "no se comprobó que el detallado" in fila["Observaciones"]

    def test_entre_dos_detallados_vale_el_que_suma_lo_del_cuadre(self, paq):
        con_sueltos(paq)
        detallado_pdf(paq.detallados / "VIEJOS" / "HUS100002.pdf", "HUS100002", "700.000,00")
        paq.cuadre()
        paq.correr("--aplicar")
        assert paq.control()["HUS100002"]["Estado final"] == "COMPLETO"
        assert "604.200,00" in textos(paq.final("CAROLINA", "HUS100002", "FACTURA.pdf"))[1]

    def test_dos_detallados_distintos_sin_cuadre_quedan_pendientes(self, paq):
        con_sueltos(paq)
        detallado_pdf(paq.detallados / "VIEJOS" / "HUS100002.pdf", "HUS100002", "700.000,00")
        paq.correr("--aplicar")
        assert (
            "2 detallados distintos"
            in paq.control()["HUS100002"]["Motivo por el que quedó pendiente"]
        )

    def test_el_detallado_de_otra_factura_no_entra(self, paq):
        con_sueltos(paq)
        detallado_pdf(paq.detallados / "DETALLADOS_PDF" / "HUS100002.pdf", "HUS999999")
        paq.correr("--aplicar")
        fila = paq.control()["HUS100002"]
        assert fila["Estado final"] == "PENDIENTE"
        assert not paq.final("CAROLINA", "HUS100002", "FACTURA.pdf").exists()

    def test_el_folio_de_la_factura_que_ya_armo_el_gestor_se_copia_igual(self, paq):
        paq.origen("HUS100016")
        carpeta = paq.carpeta("CAROLINA", "HUS100016-OK")
        folio_del_gestor(
            carpeta / f"{NIT}_HUS100016_EPICRIS.pdf",
            [["1.HISTORIA CLINICA", 2]],
            hojas("historia", 3),
            nueva=True,
        )
        (carpeta / f"{NIT}_HUS100016_FACTURA.xml").write_bytes(
            (paq.facturas / f"{NIT}_HUS100016_FACTURA.xml").read_bytes()
        )
        armado = fitz.open()
        for origen, desde, hasta in (
            (paq.facturas / f"{NIT}_HUS100016_FACTURA.pdf", 0, 0),
            (paq.detallados / "DETALLADOS_PDF" / "HUS100016.pdf", 0, 0),
            (paq.facturas / f"{NIT}_HUS100016_FACTURA.pdf", 1, 1),
        ):
            doc = fitz.open(origen)
            armado.insert_pdf(doc, from_page=desde, to_page=hasta)
            doc.close()
        armado.save(carpeta / f"{NIT}_HUS100016_FACTURA.pdf")
        armado.close()
        paq.correr("--aplicar")
        fila = paq.control()["HUS100016"]
        assert fila["Estado inicial"] == ex.ESTADO_COMPLETO
        assert fila["Estado final"] == "COMPLETO"
        assert (
            paq.final("CAROLINA", "HUS100016", "FACTURA.pdf").read_bytes()
            == (carpeta / f"{NIT}_HUS100016_FACTURA.pdf").read_bytes()
        )

    def test_la_factura_que_nombra_otra_no_entra(self, paq):
        con_sueltos(paq)
        factura_pdf(paq.facturas / f"{NIT}_HUS100002_FACTURA.pdf", "HUS888888")
        paq.correr("--aplicar")
        assert "nombra otra" in paq.control()["HUS100002"]["Motivo por el que quedó pendiente"]

    def test_el_xml_se_copia_tal_cual(self, paq):
        con_sueltos(paq)
        paq.correr("--aplicar")
        original = paq.facturas / f"{NIT}_HUS100002_FACTURA.xml"
        assert (
            paq.final("CAROLINA", "HUS100002", "FACTURA.xml").read_bytes() == original.read_bytes()
        )

    def test_el_xml_de_otra_factura_deja_la_factura_pendiente(self, paq):
        con_sueltos(paq)
        xml(paq.facturas / f"{NIT}_HUS100002_FACTURA.xml", "HUS777777")
        paq.correr("--aplicar")
        fila = paq.control()["HUS100002"]
        assert fila["Estado final"] == "PENDIENTE"
        assert "HUS777777" in fila["Motivo por el que quedó pendiente"]
        assert not list(paq.salida.rglob("*.xml"))

    def test_sin_carpeta_de_soportes_queda_pendiente_con_su_motivo(self, paq):
        paq.origen("HUS100017")
        paq.correr("--aplicar")
        fila = paq.control()["HUS100017"]
        assert fila["Estado inicial"] == ex.ESTADO_INCOMPLETO
        assert fila["Estado final"] == "PENDIENTE"
        assert "no tiene carpeta de soportes" in fila["Motivo por el que quedó pendiente"]


# ─── Volver a correr, y el informe ───────────────────────────────────────────


class TestVolverACorrer:
    def test_la_segunda_corrida_deja_lo_mismo(self, paq):
        con_sueltos(paq)
        paq.correr("--aplicar")
        primera = ex.mirar_pdf(paq.final("CAROLINA", "HUS100002", "EPICRIS.pdf")).huellas
        paq.correr("--aplicar")
        assert ex.mirar_pdf(paq.final("CAROLINA", "HUS100002", "EPICRIS.pdf")).huellas == primera
        assert paq.control()["HUS100002"]["Estado final"] == "COMPLETO"

    def test_no_pisa_un_resultado_que_alguien_cambio(self, paq):
        con_sueltos(paq)
        paq.correr("--aplicar")
        final = paq.final("CAROLINA", "HUS100002", "EPICRIS.pdf")
        soporte(final, "lo que el gestor dejó aquí a mano", 1)
        a_mano = final.read_bytes()
        paq.correr("--aplicar")
        assert final.read_bytes() == a_mano
        assert "no se pisó" in paq.control()["HUS100002"]["Motivo por el que quedó pendiente"]

    def test_solo_arma_las_facturas_que_se_le_piden(self, paq):
        con_sueltos(paq, "HUS100018")
        con_sueltos(paq, "HUS100019")
        paq.correr("--aplicar", "--solo", "HUS100019")
        assert not (paq.salida / "CAROLINA" / "HUS100018").exists()
        assert paq.final("CAROLINA", "HUS100019", "EPICRIS.pdf").exists()

    def test_el_piloto_arma_unas_pocas_y_deja_las_demas_sin_armar(self, paq):
        for n in range(20, 24):
            con_sueltos(paq, f"HUS1000{n}")
        paq.cuadre()
        paq.correr("--aplicar", "--piloto", "1")
        assert len(list(paq.salida.rglob("*_EPICRIS.pdf"))) == 1
        estados = [f["Resultado de la validación"] for f in paq.control().values()]
        assert estados.count("OK") == 1
        assert estados.count("SIN ARMAR") == 3


class TestElInforme:
    def test_el_control_trae_las_columnas_que_pidio_yesid(self, paq):
        con_sueltos(paq)
        paq.correr()
        fila = paq.control()["HUS100002"]
        assert fila["Responsable"] == "CAROLINA"
        assert fila["Número de factura"] == "100002"
        assert fila["Identificador HUS"] == "HUS100002"
        assert (fila["¿Está la factura?"], fila["¿Está el XML?"], fila["¿Está el detallado?"]) == (
            "SÍ",
        ) * 3
        assert fila["Soportes encontrados"] == 2
        for columna in (
            "Estado inicial",
            "Estado final",
            "Resultado de la validación",
            "Observaciones",
        ):
            assert columna in fila

    def test_el_resumen_cuenta_cada_estado(self, paq):
        con_sueltos(paq, "HUS100024")
        paq.origen("HUS100025")
        paq.correr("--aplicar")
        hoja = openpyxl.load_workbook(paq.salida / ex.NOMBRE_CONTROL)["RESUMEN"]
        cuentas = {fila[0]: fila[1] for fila in hoja.iter_rows(values_only=True)}
        assert cuentas["Facturas encontradas"] == 2
        assert cuentas["Tenían los soportes separados (estado 3)"] == 1
        assert cuentas["Incompletas o con inconsistencias (estado 5)"] == 1
        assert cuentas["Completas: armadas y comprobadas"] == 1
        assert cuentas["Listas para armar (todavía sin armar)"] == 0
        assert cuentas["Pendientes de revisión"] == 1

    def test_lo_que_no_es_de_ninguna_factura_sale_en_su_hoja(self, paq):
        con_sueltos(paq)
        soporte(paq.soportes / "CAROLINA" / "suelto sin dueño.pdf", "x", 1)
        paq.correr()
        hoja = openpyxl.load_workbook(paq.salida / ex.NOMBRE_CONTROL)["SIN ASOCIAR"]
        assert any(f[0] == "suelto sin dueño.pdf" for f in hoja.iter_rows(values_only=True))


# ─── Las piezas sueltas ──────────────────────────────────────────────────────


class TestLasPiezas:
    def test_una_hoja_de_resultados_no_pasa_por_portada(self, tmp_path):
        ruta = _pdf(
            tmp_path / "lab.pdf",
            ["LABORATORIO CLINICO resultados del paciente\nSodio 140\nPotasio 4"],
        )
        assert ex.mirar_pdf(ruta).portada == []

    def test_el_indice_del_gestor_si(self, tmp_path):
        ruta = folio_del_gestor(
            tmp_path / "f.pdf", [["2 HISTORIA CLINICA", 2], ["6 OTROS", 4]], hojas("a", 3)
        )
        datos = ex.mirar_pdf(ruta)
        assert datos.portada == [["2 HISTORIA CLINICA", 2], ["6 OTROS", 4]]
        assert datos.paginas_portada == 1
        assert len(datos.cuerpo()) == 3

    def test_un_indice_que_apunta_fuera_del_pdf_no_es_portada(self, tmp_path):
        ruta = folio_del_gestor(
            tmp_path / "f.pdf", [["2 HISTORIA CLINICA", 2], ["6 OTROS", 40]], hojas("a", 3)
        )
        assert ex.mirar_pdf(ruta).portada == []

    @pytest.mark.parametrize(
        ("texto", "valor"),
        [("999.871,00", 999871.0), ("999,871.00", 999871.0), ("1.138.561,17", 1138561.17)],
    )
    def test_el_total_del_detallado_se_lee_en_los_dos_formatos(self, tmp_path, texto, valor):
        """La plata la lee el único lector de pesos del repositorio (`_dinero.py`)."""
        ruta = detallado_pdf(tmp_path / "d.pdf", "HUS100030", texto)
        assert ex.mirar_pdf(ruta).total_orden == valor

    def test_el_xml_dice_su_factura_su_cufe_y_su_paciente(self, tmp_path):
        datos = ex.mirar_xml(xml(tmp_path / "f.xml", "HUS100030"))
        assert (datos.factura, datos.cufe, datos.paciente, datos.total) == (
            "HUS100030",
            CUFE,
            PACIENTE,
            604200.0,
        )

    def test_el_paquete_se_puede_dar_con_asterisco(self, paq):
        assert ex.resolver_paquete(str(paq.raiz.parent / "7.PAQUETE 99999*")) == paq.raiz
        with pytest.raises(ValueError, match="una sola"):
            ex.resolver_paquete(str(paq.raiz.parent / "8.NO EXISTE*"))

    def test_las_carpetas_del_paquete_se_hallan_aunque_cambie_el_numero(self, paq):
        assert ex.buscar_carpeta(paq.raiz, ex.CARPETA_SOPORTES) == paq.soportes
        assert ex.buscar_carpeta(paq.raiz, ex.CARPETA_FACTURAS) == paq.facturas
        assert ex.buscar_carpeta(paq.raiz, ex.CARPETA_DETALLADOS) == paq.detallados


class TestLasRutasDelServidor:
    def test_en_windows_una_ruta_larga_de_red_lleva_su_prefijo(self, monkeypatch):
        monkeypatch.setattr(ex.os, "name", "nt")
        larga = "\\\\Prime\\servidor\\" + "carpeta larga\\" * 18 + "HUS461890_EPICRIS.pdf"
        assert ex.ruta_larga(larga).startswith("\\\\?\\UNC\\Prime\\servidor\\")
        en_disco = "D:\\" + "carpeta larga\\" * 18 + "x.pdf"
        assert ex.ruta_larga(en_disco).startswith("\\\\?\\D:\\")

    def test_una_ruta_corta_no_se_toca(self, monkeypatch):
        monkeypatch.setattr(ex.os, "name", "nt")
        assert ex.ruta_larga("D:\\USUARIO CARTERA\\x.pdf") == "D:\\USUARIO CARTERA\\x.pdf"

    def test_fuera_de_windows_tampoco(self):
        larga = "/" + "carpeta/" * 60 + "x.pdf"
        assert ex.ruta_larga(larga) == larga


class TestLaFacturaEscaneada:
    def test_avisa_que_no_se_pudo_leer_por_dentro(self, paq):
        con_sueltos(paq)
        escaneada = fitz.open()
        pagina = escaneada.new_page()
        imagen = fitz.Pixmap(fitz.csGRAY, fitz.IRect(0, 0, 40, 40), False)
        imagen.clear_with(200)
        pagina.insert_image(pagina.rect, pixmap=imagen)
        escaneada.save(paq.facturas / f"{NIT}_HUS100002_FACTURA.pdf")
        escaneada.close()
        paq.correr("--aplicar")
        fila = paq.control()["HUS100002"]
        assert fila["Estado final"] == "COMPLETO"
        assert fila["Resultado de la validación"] == "OK, CON AVISOS"
        assert "es una imagen" in fila["Observaciones"]
        assert len(textos(paq.final("CAROLINA", "HUS100002", "FACTURA.pdf"))) == 2


# ─── Lo que salió de la revisión del 17-11, antes de correrlo en el servidor ──


def pdf_con_dibujo(ruta: Path, texto: str, x: float) -> Path:
    """Un formato llenado a mano: el mismo texto, y un dibujo en otro sitio."""
    doc = fitz.open()
    pagina = doc.new_page()
    y = 72
    for linea in texto.split("\n"):
        pagina.insert_text((60, y), linea, fontsize=7)
        y += 12
    pagina.draw_rect(fitz.Rect(x, 300, x + 90, 340), color=(0, 0, 0), fill=(0, 0, 0))
    ruta.parent.mkdir(parents=True, exist_ok=True)
    doc.save(ruta)
    doc.close()
    return ruta


class TestQueNoSeMezcleNiSePierdaNada:
    def test_sin_el_xml_no_hay_folio_de_la_factura_pero_si_el_de_los_soportes(self, paq):
        """Cada folio va por su lado: lo que le falta a uno no deja sin armar el otro."""
        con_sueltos(paq)
        (paq.facturas / f"{NIT}_HUS100002_FACTURA.xml").unlink()
        paq.correr("--aplicar")
        fila = paq.control()["HUS100002"]
        assert fila["Estado final"] == "PENDIENTE"
        assert "no está el XML" in fila["Motivo por el que quedó pendiente"]
        assert fila["Resultado de la validación"] == "ARMADO SOLO LOS SOPORTES"
        assert fila["PDF final de los soportes"] == f"{NIT}_HUS100002_EPICRIS.pdf"
        assert fila["PDF final de la factura"] in ("", None)
        assert [a.name for a in (paq.salida / "CAROLINA" / "HUS100002").iterdir()] == [
            f"{NIT}_HUS100002_EPICRIS.pdf"
        ]

    def test_la_factura_que_no_tiene_nada_sano_no_deja_nada_en_los_resultados(self, paq):
        con_sueltos(paq)
        (paq.facturas / f"{NIT}_HUS100002_FACTURA.xml").unlink()
        (paq.soportes / "CAROLINA" / "HUS100002" / "foto.jpg").write_bytes(b"una imagen")
        paq.correr("--aplicar")
        fila = paq.control()["HUS100002"]
        assert fila["Estado final"] == "PENDIENTE"
        assert fila["Resultado de la validación"] == "NO SE ARMÓ"
        assert not (paq.salida / "CAROLINA").exists()

    def test_si_el_folio_no_pasa_la_comprobacion_no_queda_con_su_nombre(self, paq, monkeypatch):
        """Un archivo con el nombre final es un archivo comprobado."""
        con_sueltos(paq)
        de_verdad = ex.armar_pdf

        def mal_armado(plan, destino, titulo, zona):
            de_verdad(plan, destino, titulo, zona)
            doc = fitz.open(stream=Path(destino).read_bytes(), filetype="pdf")
            doc.delete_page(doc.page_count - 1)
            doc.save(str(destino))
            doc.close()

        monkeypatch.setattr(ex, "armar_pdf", mal_armado)
        assert paq.correr("--aplicar") == 0
        fila = paq.control()["HUS100002"]
        assert fila["Estado final"] == "PENDIENTE"
        assert fila["Resultado de la validación"] == "NO PASÓ"
        assert "páginas" in fila["Motivo por el que quedó pendiente"]
        for patron in ("*.pdf", "*.xml", f"*{ex.SUFIJO_TEMPORAL}"):
            assert not list(paq.salida.rglob(patron))

    def test_un_soporte_entero_dentro_de_otro_no_se_repite_ni_queda_pendiente(self, paq):
        paq.origen("HUS100031")
        carpeta = paq.carpeta("OSCAR", "HUS100031")
        _pdf(carpeta / "HC.pdf", hojas("evoluciones", 2) + hojas("historia", 3))
        soporte(carpeta / "EVOLUCIONES.pdf", "evoluciones", 2)
        paq.correr("--aplicar")
        fila = paq.control()["HUS100031"]
        assert fila["Estado inicial"] == ex.ESTADO_SEPARADOS
        assert fila["Estado final"] == "COMPLETO"
        assert ex.mirar_pdf(paq.final("OSCAR", "HUS100031", "EPICRIS.pdf")).paginas == 1 + 5
        usos = {f["archivo"]: f["uso"] for f in paq.inventario()["HUS100031"]["fuentes"]}
        assert "no se repite" in usos["EVOLUCIONES.pdf"]

    def test_unido_sin_portada_con_un_suelto_repetido_no_lo_mete_dos_veces(self, paq):
        paq.origen("HUS100032")
        carpeta = paq.carpeta("OSCAR", "HUS100032")
        soporte(carpeta / "HC.pdf", "historia", 3)
        soporte(carpeta / "HC (2).pdf", "historia", 3)
        soporte(carpeta / "OTROS.pdf", "otros", 1)
        _pdf(
            carpeta / f"{NIT}_HUS100032_EPICRIS.pdf",
            hojas("historia", 3) + hojas("otros", 1),
            productor="SAMBox 3.0.18",
        )
        paq.correr("--aplicar")
        datos = ex.mirar_pdf(paq.final("OSCAR", "HUS100032", "EPICRIS.pdf"))
        assert datos.paginas == 1 + 3 + 1
        assert datos.portada == [["1.HISTORIA CLINICA", 2], ["2.OTROS", 5]]

    def test_la_epicrisis_que_salio_del_sistema_no_se_toma_por_un_folio_unido(self, paq):
        """`…_EPICRIS.pdf` es el nombre con que viene la epicrisis desde la radicación."""
        paq.origen("HUS100033")
        carpeta = paq.carpeta("OSCAR", "HUS100033")
        soporte(carpeta / f"{NIT}_HUS100033_EPICRIS.pdf", "epicrisis", 2)
        soporte(carpeta / "HC.pdf", "historia", 3)
        paq.correr("--aplicar")
        datos = ex.mirar_pdf(paq.final("OSCAR", "HUS100033", "EPICRIS.pdf"))
        assert datos.portada == [["1.EPICRISIS", 2], ["2.HISTORIA CLINICA", 4]]
        fila = paq.control()["HUS100033"]
        assert (fila["Estado inicial"], fila["Estado final"]) == (ex.ESTADO_SEPARADOS, "COMPLETO")

    def test_una_hoja_de_otro_paciente_dentro_de_un_soporte_bueno_lo_detiene(self, paq):
        paq.origen("HUS100034")
        paq.origen("HUS100035", paciente=OTRO_PACIENTE)
        soporte(paq.carpeta("OSCAR", "HUS100035") / "HC.pdf", "suya", 2, paciente=OTRO_PACIENTE)
        _pdf(
            paq.carpeta("OSCAR", "HUS100034") / "HC.pdf",
            hojas("propia", 2) + hojas("ajena", 1, paciente=OTRO_PACIENTE),
        )
        paq.correr("--aplicar")
        control = paq.control()
        motivo = control["HUS100034"]["Motivo por el que quedó pendiente"]
        assert control["HUS100034"]["Estado final"] == "PENDIENTE"
        assert "página(s) 3" in motivo and "HUS100035" in motivo
        assert control["HUS100035"]["Estado final"] == "COMPLETO"
        # Lo que frena es el folio de los soportes; el de la factura sí se arma.
        assert not paq.final("OSCAR", "HUS100034", "EPICRIS.pdf").exists()
        assert paq.final("OSCAR", "HUS100034", "FACTURA.pdf").exists()
        assert control["HUS100034"]["Resultado de la validación"] == "ARMADO SOLO LA FACTURA"

    def test_dos_hojas_que_dicen_lo_mismo_pero_no_se_ven_iguales_entran_las_dos(self, paq):
        """Dos formatos iguales llenados a mano no son el mismo documento."""
        paq.origen("HUS100036")
        carpeta = paq.carpeta("OSCAR", "HUS100036")
        texto = (
            f"CONSENTIMIENTO INFORMADO del paciente {PACIENTE}\nAutorizo el procedimiento descrito"
        )
        pdf_con_dibujo(carpeta / "OTROS 1.pdf", texto, 100)
        pdf_con_dibujo(carpeta / "OTROS 2.pdf", texto, 320)
        paq.correr("--aplicar")
        fila = paq.control()["HUS100036"]
        assert fila["Estado final"] == "COMPLETO"
        assert ex.mirar_pdf(paq.final("OSCAR", "HUS100036", "EPICRIS.pdf")).paginas == 1 + 2
        assert "no se ven iguales" in fila["Observaciones"]

    def test_un_archivo_con_el_nombre_de_otra_factura_no_se_usa(self, paq):
        carpeta = con_sueltos(paq, "HUS100037")
        soporte(carpeta / "HUS100099 HISTORIA CLINICA.pdf", "colado", 1)
        paq.correr("--aplicar")
        fila = paq.control()["HUS100037"]
        assert fila["Estado inicial"] == ex.ESTADO_INCOMPLETO
        assert fila["Estado final"] == "PENDIENTE"
        assert "su nombre dice HUS100099" in fila["Motivo por el que quedó pendiente"]
        assert not (paq.salida / "CAROLINA").exists()

    def test_la_carpeta_de_otra_factura_metida_adentro_no_se_mezcla(self, paq):
        carpeta = con_sueltos(paq, "HUS100038")
        soporte(carpeta / "HUS100098" / "HC.pdf", "de otra factura", 1)
        paq.correr("--aplicar")
        control = paq.control()
        assert "HUS100098" not in control
        assert control["HUS100038"]["Estado final"] == "PENDIENTE"
        assert (
            "carpeta de otra factura" in control["HUS100038"]["Motivo por el que quedó pendiente"]
        )
        hoja = openpyxl.load_workbook(paq.salida / ex.NOMBRE_CONTROL)["SIN ASOCIAR"]
        motivos = {f[0]: f[1] for f in hoja.iter_rows(values_only=True)}
        assert "HUS100098" in motivos["HC.pdf"]

    def test_un_soporte_en_imagen_deja_la_factura_pendiente(self, paq):
        carpeta = con_sueltos(paq, "HUS100039")
        (carpeta / "foto de la cedula.jpg").write_bytes(b"\xff\xd8\xff\xe0 no importa")
        paq.correr("--aplicar")
        fila = paq.control()["HUS100039"]
        assert fila["Estado inicial"] == ex.ESTADO_SEPARADOS
        assert fila["Estado final"] == "PENDIENTE"
        assert "foto de la cedula.jpg" in fila["Motivo por el que quedó pendiente"]

    def test_el_soporte_que_nombra_otra_factura_del_paquete_no_se_une(self, paq):
        paq.origen("HUS100041")
        carpeta = con_sueltos(paq, "HUS100040")
        _pdf(
            carpeta / "7 OTROS.pdf",
            [f"FURIPS de la reclamación de la factura HUS100041\nPaciente {PACIENTE} " + "x" * 40],
        )
        paq.correr("--aplicar")
        fila = paq.control()["HUS100040"]
        assert fila["Estado final"] == "PENDIENTE"
        assert "nombra la factura HUS100041" in fila["Motivo por el que quedó pendiente"]

    def test_dos_facturas_del_mismo_paciente_quedan_anotadas(self, paq):
        con_sueltos(paq, "HUS100042")
        con_sueltos(paq, "HUS100043")
        paq.correr()
        assert "HUS100043" in paq.control()["HUS100042"]["Observaciones"]
        assert "mismo paciente" in paq.control()["HUS100043"]["Observaciones"]

    def test_una_carpeta_que_no_abre_no_se_calla(self, paq, monkeypatch):
        carpeta = con_sueltos(paq, "HUS100044")
        soporte(carpeta / "ANEXOS" / "7 OTROS.pdf", "anexos", 1)
        de_verdad = ex.os.scandir

        def scandir(ruta):
            if str(ruta).endswith("ANEXOS"):
                raise PermissionError(13, "Acceso denegado", str(ruta))
            return de_verdad(ruta)

        monkeypatch.setattr(ex.os, "scandir", scandir)
        paq.correr("--aplicar")
        fila = paq.control()["HUS100044"]
        assert fila["Estado final"] == "PENDIENTE"
        assert "no se pudo abrir la carpeta ANEXOS" in fila["Motivo por el que quedó pendiente"]

    def test_una_factura_que_se_dana_al_revisarla_no_tumba_las_demas(self, paq, monkeypatch):
        con_sueltos(paq, "HUS100045")
        con_sueltos(paq, "HUS100046", "OSCAR")
        de_verdad = ex.planear_clinico

        def falla(exp, paquete, mirador):
            if exp.factura == "HUS100045":
                raise RuntimeError("se dañó algo por dentro")
            return de_verdad(exp, paquete, mirador)

        monkeypatch.setattr(ex, "planear_clinico", falla)
        assert paq.correr("--aplicar") == 0
        control = paq.control()
        assert "no se pudo revisar" in control["HUS100045"]["Motivo por el que quedó pendiente"]
        assert control["HUS100046"]["Estado final"] == "COMPLETO"


class TestElDetalladoQueTraePegadoLaFactura:
    """En el paquete 31068 la factura traía pegados la factura, el detallado, la
    representación gráfica y la nota crédito. El detallado pegado es el de ANTES
    de quitarle lo aceptado."""

    def _base(self, paq, factura: str, hojas_: list[str]) -> Path:
        return _pdf(paq.facturas / f"{NIT}_{factura}_FACTURA.pdf", hojas_)

    def test_si_no_es_el_vigente_en_su_lugar_va_el_vigente(self, paq):
        factura = "HUS100050"
        con_sueltos(paq, factura)
        cufe = cufe_de(factura)
        self._base(
            paq,
            factura,
            [
                hoja_factura(factura, cufe),
                hoja_detallado(factura, "700.000,00"),
                hoja_dian(factura, cufe),
            ],
        )
        paq.cuadre()
        paq.correr("--aplicar")
        paginas = textos(paq.final("CAROLINA", factura, "FACTURA.pdf"))
        assert len(paginas) == 3
        assert paginas[0].startswith("FACTURA ELECTRONICA DE VENTA")
        assert "604.200,00" in paginas[1]
        assert paginas[2].startswith("Representación Gráfica")
        assert "700.000,00" not in " ".join(paginas)
        fila = paq.control()[factura]
        assert fila["Estado final"] == "COMPLETO"
        assert "no es el vigente" in fila["Observaciones"]
        assert fila["¿Está el detallado?"] == "SÍ"

    def test_si_suma_lo_del_cuadre_la_factura_se_copia_igual(self, paq):
        factura = "HUS100051"
        con_sueltos(paq, factura)
        cufe = cufe_de(factura)
        base = self._base(
            paq,
            factura,
            [
                hoja_factura(factura, cufe),
                hoja_detallado(factura, "604.200,00", nota=" (impreso del sistema)"),
                hoja_dian(factura, cufe),
            ],
        )
        paq.cuadre()
        paq.correr("--aplicar")
        final = paq.final("CAROLINA", factura, "FACTURA.pdf")
        assert final.read_bytes() == base.read_bytes()
        fila = paq.control()[factura]
        assert fila["Estado final"] == "COMPLETO"
        assert fila["¿Está el detallado?"] == "SÍ, pegado en la factura"
        assert "ya trae adentro el detallado vigente" in fila["Observaciones"]

    def test_si_viene_al_final_se_sube_al_segundo_puesto(self, paq):
        factura = "HUS100052"
        con_sueltos(paq, factura)
        cufe = cufe_de(factura)
        self._base(
            paq,
            factura,
            [hoja_factura(factura, cufe), hoja_dian(factura, cufe), hoja_detallado(factura)],
        )
        paq.cuadre()
        paq.correr("--aplicar")
        paginas = textos(paq.final("CAROLINA", factura, "FACTURA.pdf"))
        assert [p.split()[0] for p in paginas] == ["FACTURA", "DETALLADO", "Representación"]
        assert paq.control()[factura]["Estado final"] == "COMPLETO"

    def test_vale_aunque_en_detallados_no_este_su_pdf(self, paq):
        factura = "HUS100053"
        con_sueltos(paq, factura)
        cufe = cufe_de(factura)
        (paq.detallados / "DETALLADOS_PDF" / f"{factura}.pdf").unlink()
        base = self._base(
            paq,
            factura,
            [hoja_factura(factura, cufe), hoja_detallado(factura), hoja_dian(factura, cufe)],
        )
        paq.cuadre()
        paq.correr("--aplicar")
        fila = paq.control()[factura]
        assert fila["Estado final"] == "COMPLETO"
        assert fila["¿Está el detallado?"] == "SÍ, pegado en la factura"
        assert paq.final("CAROLINA", factura, "FACTURA.pdf").read_bytes() == base.read_bytes()

    def test_sin_cuadre_y_sin_pdf_en_detallados_no_se_da_por_bueno(self, paq):
        factura = "HUS100054"
        con_sueltos(paq, factura)
        cufe = cufe_de(factura)
        (paq.detallados / "DETALLADOS_PDF" / f"{factura}.pdf").unlink()
        self._base(
            paq,
            factura,
            [hoja_factura(factura, cufe), hoja_detallado(factura), hoja_dian(factura, cufe)],
        )
        paq.correr("--aplicar")
        fila = paq.control()[factura]
        assert fila["Estado final"] == "PENDIENTE"
        assert "sin el CUADRE" in fila["Motivo por el que quedó pendiente"]

    def test_la_hoja_que_sigue_al_total_no_se_va_con_el_detallado_viejo(self, paq):
        factura = "HUS100055"
        con_sueltos(paq, factura)
        cufe = cufe_de(factura)
        self._base(
            paq,
            factura,
            [
                hoja_factura(factura, cufe),
                hoja_detallado(factura, "700.000,00"),
                "ANEXO DE LA ORDEN: una hoja sin marca propia, que no es del detallado ni se quita",
                hoja_dian(factura, cufe),
            ],
        )
        paq.cuadre()
        paq.correr("--aplicar")
        paginas = textos(paq.final("CAROLINA", factura, "FACTURA.pdf"))
        assert len(paginas) == 4
        assert "604.200,00" in paginas[1]
        assert paginas[2].startswith("ANEXO DE LA ORDEN")
        assert paginas[3].startswith("Representación Gráfica")

    def test_el_folio_del_gestor_con_el_detallado_impreso_de_otra_forma_se_respeta(self, paq):
        factura = "HUS100056"
        paq.origen(factura)
        cufe = cufe_de(factura)
        carpeta = paq.carpeta("CAROLINA", f"{factura}-OK")
        folio_del_gestor(
            carpeta / f"{NIT}_{factura}_EPICRIS.pdf",
            [["1.HISTORIA CLINICA", 2]],
            hojas("historia", 3),
            nueva=True,
        )
        (carpeta / f"{NIT}_{factura}_FACTURA.xml").write_bytes(
            (paq.facturas / f"{NIT}_{factura}_FACTURA.xml").read_bytes()
        )
        del_gestor = _pdf(
            carpeta / f"{NIT}_{factura}_FACTURA.pdf",
            [
                hoja_factura(factura, cufe),
                hoja_detallado(factura, "604.200,00", nota=" impreso por el gestor"),
                hoja_dian(factura, cufe),
            ],
        )
        paq.cuadre()
        paq.correr("--aplicar")
        fila = paq.control()[factura]
        assert (fila["Estado inicial"], fila["Estado final"]) == (ex.ESTADO_COMPLETO, "COMPLETO")
        final = paq.final("CAROLINA", factura, "FACTURA.pdf")
        assert final.read_bytes() == del_gestor.read_bytes()


class TestLaCarpetaDeFacturas:
    def test_la_poliza_que_vive_al_lado_no_se_toma_por_la_factura(self, paq):
        con_sueltos(paq, "HUS100060")
        _pdf(
            paq.facturas / f"{NIT}_HUS100060_INFOPOL.pdf",
            ["INFORMACION DE LA POLIZA SOAT del vehículo, que no es la factura " * 2],
        )
        paq.correr("--aplicar")
        assert paq.control()["HUS100060"]["Estado final"] == "COMPLETO"
        paginas = textos(paq.final("CAROLINA", "HUS100060", "FACTURA.pdf"))
        assert paginas[0].startswith("FACTURA ELECTRONICA DE VENTA")
        assert "POLIZA" not in " ".join(paginas)
        otros = {f["archivo"]: f["uso"] for f in paq.inventario()["HUS100060"]["de_otras_carpetas"]}
        assert "no es la factura" in otros[f"{NIT}_HUS100060_INFOPOL.pdf"]

    def test_la_factura_se_halla_aunque_su_nombre_no_diga_factura(self, paq):
        con_sueltos(paq, "HUS100061")
        (paq.facturas / f"{NIT}_HUS100061_FACTURA.pdf").rename(paq.facturas / "HUS100061.pdf")
        paq.correr("--aplicar")
        assert paq.control()["HUS100061"]["Estado final"] == "COMPLETO"
        assert paq.final("CAROLINA", "HUS100061", "FACTURA.pdf").exists()

    def test_el_numero_de_la_factura_vale_aunque_venga_sin_el_hus(self, tmp_path):
        ruta = _pdf(
            tmp_path / "f.pdf",
            ["FACTURA ELECTRONICA DE VENTA Prefijo HUS Numero 100062, reemplaza a la HUS100063"],
        )
        datos = ex.mirar_pdf(ruta, conocidas=frozenset({"100062"}))
        assert datos.nombradas() == {"HUS100063"}
        assert datos.nombra("HUS100062")
        assert datos.es_de_otra("HUS100062") == set()
        assert ex.mirar_pdf(ruta).es_de_otra("HUS100062") == {"HUS100063"}

    def test_lo_que_no_dice_de_que_factura_es_sale_en_su_hoja(self, paq):
        con_sueltos(paq)
        _pdf(paq.facturas / "relacion de envio.pdf", ["RELACION DE ENVIO del paquete, sin factura"])
        paq.correr()
        hoja = openpyxl.load_workbook(paq.salida / ex.NOMBRE_CONTROL)["SIN ASOCIAR"]
        motivos = {f[0]: f[1] for f in hoja.iter_rows(values_only=True)}
        assert "carpeta de facturas" in motivos["relacion de envio.pdf"]


class TestVolverACorrerSinPerderNada:
    def test_lo_que_ya_esta_armado_no_se_arma_otra_vez(self, paq):
        con_sueltos(paq)
        paq.correr("--aplicar")
        finales = [paq.final("CAROLINA", "HUS100002", t) for t in ("EPICRIS.pdf", "FACTURA.pdf")]
        antes = [(f.read_bytes(), f.stat().st_mtime_ns) for f in finales]
        paq.correr("--aplicar")
        assert [(f.read_bytes(), f.stat().st_mtime_ns) for f in finales] == antes
        assert paq.control()["HUS100002"]["Estado final"] == "COMPLETO"

    def test_una_simulacion_despues_de_armar_sigue_diciendo_la_verdad(self, paq):
        con_sueltos(paq)
        paq.cuadre()
        paq.correr("--aplicar")
        armado = paq.control()["HUS100002"]["Armado el"]
        paq.correr()
        fila = paq.control()["HUS100002"]
        assert fila["Estado final"] == "COMPLETO"
        assert fila["Resultado de la validación"] == "OK"
        assert fila["Páginas del PDF de soportes"] == 8
        assert fila["Armado el"] == armado != ""

    def test_si_cambia_lo_del_servidor_avisa_y_con_aplicar_arma_de_nuevo(self, paq):
        carpeta = con_sueltos(paq)
        paq.correr("--aplicar")
        final = paq.final("CAROLINA", "HUS100002", "EPICRIS.pdf")
        soporte(carpeta / "3 AYUDAS DIAGNOSTICAS.pdf", "laboratorios", 1)
        paq.correr()
        fila = paq.control()["HUS100002"]
        assert fila["Estado final"] == "LISTA PARA ARMAR"
        assert "corrida anterior" in fila["Observaciones"]
        assert ex.mirar_pdf(final).paginas == 8
        paq.correr("--aplicar")
        assert ex.mirar_pdf(final).paginas == 9
        assert paq.control()["HUS100002"]["Estado final"] == "COMPLETO"

    def test_la_que_estaba_armada_y_ahora_queda_pendiente_avisa_que_no_se_use(self, paq):
        carpeta = con_sueltos(paq)
        paq.correr("--aplicar")
        (carpeta / "foto.jpg").write_bytes(b"\xff\xd8\xff")
        paq.correr("--aplicar")
        fila = paq.control()["HUS100002"]
        assert fila["Estado final"] == "PENDIENTE"
        assert "no lo use" in fila["Observaciones"]
        assert paq.final("CAROLINA", "HUS100002", "EPICRIS.pdf").exists()

    def test_con_solo_el_control_trae_todo_el_paquete(self, paq):
        con_sueltos(paq, "HUS100070")
        con_sueltos(paq, "HUS100071")
        paq.correr("--aplicar", "--solo", "HUS100071")
        control = paq.control()
        assert control["HUS100070"]["Estado final"] == "LISTA PARA ARMAR"
        assert control["HUS100071"]["Estado final"] == "COMPLETO"

    def test_la_segunda_corrida_no_vuelve_a_abrir_los_pdf(self, paq, monkeypatch):
        con_sueltos(paq)
        paq.correr()
        abiertos: list[str] = []
        de_verdad = ex.mirar_pdf

        def contar(ruta, *resto, **mas):
            abiertos.append(Path(ruta).name)
            return de_verdad(ruta, *resto, **mas)

        monkeypatch.setattr(ex, "mirar_pdf", contar)
        paq.correr()
        assert abiertos == []

    def test_si_el_control_esta_abierto_queda_otro_al_lado(self, paq):
        con_sueltos(paq)
        (paq.salida / ex.NOMBRE_CONTROL).mkdir(parents=True)  # no se puede escribir encima
        assert paq.correr() == 0
        assert len(list(paq.salida.glob("CONTROL_EXPEDIENTES_*.xlsx"))) == 1

    def test_la_carpeta_de_resultados_trae_su_leeme(self, paq):
        """G-32: quien abra la carpeta sin el chat tiene que entender qué es."""
        con_sueltos(paq, "HUS100072")
        con_sueltos(paq, "HUS100073", "OSCAR")
        (paq.facturas / f"{NIT}_HUS100073_FACTURA.xml").unlink()
        paq.correr("--aplicar")
        leeme = (paq.salida / ex.NOMBRE_LEEME).read_text(encoding="utf-8")
        assert "Completas: armadas y comprobadas" in leeme
        assert "HUS100073 (OSCAR)" in leeme and "no está el XML de la factura" in leeme
        assert "HUS100072 (CAROLINA)" not in leeme  # la completa no sale entre las pendientes
        assert "tools\\expedientes_adres.py --paquete" in leeme and "--aplicar" in leeme

    def test_solo_se_quitan_los_archivos_a_medio_armar(self, paq):
        zona = ex.Zona(paq.salida)
        bueno = paq.salida / "CAROLINA" / "folio.pdf"
        zona.texto(bueno, "un folio ya publicado")
        with pytest.raises(ex.FueraDeLaSalida):
            zona.quitar_temporal(bueno)
        with pytest.raises(ex.FueraDeLaSalida):
            zona.quitar_temporal(paq.soportes / f"x{ex.SUFIJO_TEMPORAL}")
        assert bueno.exists()


class TestLaPortadaYLasCarpetas:
    def test_una_hoja_que_solo_dice_pagina_1_de_2_no_es_portada(self, tmp_path):
        for x in (60, 480):
            doc = fitz.open()
            doc.new_page().insert_text((x, 72), "Página 1 de 2", fontsize=9)
            doc.new_page().insert_text((60, 72), "la segunda hoja, con su texto", fontsize=9)
            doc.save(tmp_path / f"p{x}.pdf")
            doc.close()
            assert ex.mirar_pdf(tmp_path / f"p{x}.pdf").portada == []

    def test_un_indice_que_no_arranca_en_la_hoja_siguiente_no_es_portada(self, tmp_path):
        ruta = folio_del_gestor(
            tmp_path / "f.pdf", [["2 HISTORIA CLINICA", 5], ["6 OTROS", 6]], hojas("a", 6)
        )
        assert ex.mirar_pdf(ruta).portada == []

    def test_la_caratula_del_bot_de_siempre_tambien_es_portada(self, tmp_path):
        pytest.importorskip("reportlab")
        import unir_soportes_adres as de_siempre

        caratula = tmp_path / "caratula.pdf"
        entradas = [("1.RESPUESTA A GLOSA", 2), ("2.HISTORIA CLINICA", 4)]
        assert de_siempre.escribir_caratula(entradas, caratula)
        folio = fitz.open(caratula)
        cuerpo = fitz.open(_pdf(tmp_path / "cuerpo.pdf", hojas("a", 4)))
        folio.insert_pdf(cuerpo)
        folio.save(tmp_path / "folio.pdf")
        datos = ex.mirar_pdf(tmp_path / "folio.pdf")
        assert datos.portada == [["1.RESPUESTA A GLOSA", 2], ["2.HISTORIA CLINICA", 4]]
        assert datos.paginas_portada == 1

    def test_un_nombre_muy_largo_cabe_en_la_portada_y_se_vuelve_a_leer(self, tmp_path):
        largo = "2.HISTORIA CLINICA " + "CON UN NOMBRE MUY LARGO " * 5 + "FIN"
        ruta = folio_del_gestor(tmp_path / "f.pdf", [[largo, 2]], hojas("a", 2), nueva=True)
        assert ex.mirar_pdf(ruta).portada == [[largo, 2]]

    def test_manda_la_carpeta_que_se_llama_como_la_nombro_yesid(self, paq):
        (paq.raiz / "SOPORTES").mkdir()  # la vieja, que también estaba en el 31112
        assert ex.buscar_carpeta(paq.raiz, ex.CARPETA_SOPORTES) == paq.soportes

    def test_con_otro_numero_adelante_tambien_se_hallan(self, tmp_path):
        for nombre in ("3. SOPORTES", "4.FACTURAS CON XML", "5. DETALLADOS PDF"):
            (tmp_path / nombre).mkdir()
        assert ex.buscar_carpeta(tmp_path, ex.CARPETA_SOPORTES).name == "3. SOPORTES"
        assert ex.buscar_carpeta(tmp_path, ex.CARPETA_FACTURAS).name == "4.FACTURAS CON XML"
        assert ex.buscar_carpeta(tmp_path, ex.CARPETA_DETALLADOS).name == "5. DETALLADOS PDF"

    def test_si_hay_dos_parecidas_y_ninguna_exacta_no_adivina(self, tmp_path):
        for nombre in ("SOPORTES", "3. SOPORTES"):
            (tmp_path / nombre).mkdir()
        with pytest.raises(ValueError, match="--soportes"):
            ex.buscar_carpeta(tmp_path, ex.CARPETA_SOPORTES)

    def test_la_carpeta_de_lo_anterior_que_deja_el_bot_no_es_otra_de_soportes(self, tmp_path):
        """Paquete 31126 (20-11-2026): la carpeta se llama «4.SOPORTES RADICA INICIAL»,
        no «4. SOPORTES». Después del piloto con --publicar quedó a su lado la de «…
        - ANTERIOR 20-11-2026», y el bot ya no sabía cuál de las dos era la de soportes."""
        soportes = tmp_path / "4.SOPORTES RADICA INICIAL"
        soportes.mkdir()
        ex.carpeta_de_lo_anterior(soportes).mkdir()
        (tmp_path / "4.SOPORTES RADICA INICIAL - ANTERIOR 18-11-2026").mkdir()  # la de otro día
        assert ex.buscar_carpeta(tmp_path, ex.CARPETA_SOPORTES) == soportes

    def test_despues_del_piloto_la_corrida_siguiente_halla_sola_los_soportes(self, paq):
        """Lo que pasó de verdad: el piloto pasó, y la corrida de las demás se frenaba con
        «hay 2 carpetas que pueden ser «4. SOPORTES»» sin armar nada."""
        con_sueltos(paq, "HUS100003")
        con_sueltos(paq, "HUS100004")
        paq.cuadre()
        nueva = paq.raiz / "4.SOPORTES RADICA INICIAL"
        paq.soportes.rename(nueva)
        paq.soportes = nueva
        assert paq.correr("--solo", "HUS100003", "--aplicar", "--publicar", "--limpiar") == 0
        assert ex.carpeta_de_lo_anterior(nueva).is_dir()
        assert paq.correr("--solo", "HUS100004", "--aplicar", "--publicar", "--limpiar") == 0
        assert paq.control()["HUS100004"]["Estado final"] == "COMPLETO"

    def test_la_carpeta_se_puede_dar_por_su_nombre_dentro_del_paquete(self, paq):
        con_sueltos(paq)
        assert paq.correr("--soportes", "4. SOPORTES", "--aplicar") == 0
        assert paq.control()["HUS100002"]["Estado final"] == "COMPLETO"

    def test_los_rangos_de_paginas_se_dicen_cortos(self):
        assert ex.rangos([7, 1, 2, 3, 3]) == "1-3, 7"

    def test_lo_que_excel_no_deja_escribir_se_quita(self):
        assert ex._celda("HISTORIA\x01 CLINICA\x0b") == "HISTORIA CLINICA"
        assert ex._celda(8) == 8


class TestLaRespuestaAGlosaYElXml:
    @staticmethod
    def _hoja(factura: str, version: str = "") -> str:
        return f"RESPUESTA A GLOSA {factura} {version} — el hospital no acepta la glosa " * 2

    def _respuesta(self, carpeta: Path, factura: str, version: str = "") -> Path:
        return _pdf(carpeta / f"RTA_ADRES_{factura}.pdf", [self._hoja(factura, version)])

    def test_dos_respuestas_distintas_dejan_la_factura_pendiente(self, paq, tmp_path):
        carpeta = con_sueltos(paq, "HUS100090")
        _pdf(
            carpeta / "1 RESPUESTA A GLOSA.pdf",
            ["RESPUESTA A GLOSA HUS100090, el borrador viejo que dejó el gestor en su carpeta"],
        )
        self._respuesta(tmp_path / "RESPUESTAS", "HUS100090", "la definitiva")
        paq.correr("--aplicar", "--respuestas", str(tmp_path / "RESPUESTAS"))
        fila = paq.control()["HUS100090"]
        assert fila["Estado final"] == "PENDIENTE"
        assert "más de una respuesta a glosa" in fila["Motivo por el que quedó pendiente"]

    def test_el_folio_que_ya_trae_otra_respuesta_no_recibe_una_segunda(self, paq, tmp_path):
        paq.origen("HUS100091")
        carpeta = paq.carpeta("CAROLINA", "HUS100091-OK")
        folio_del_gestor(
            carpeta / f"{NIT}_HUS100091_EPICRIS.pdf",
            [["1 RESPUESTA A GLOSA", 2], ["2 HISTORIA CLINICA", 3]],
            ["RESPUESTA A GLOSA HUS100091, la que el gestor ya había unido en su folio antes"]
            + hojas("historia", 2),
        )
        self._respuesta(tmp_path / "RESPUESTAS", "HUS100091", "otra distinta")
        paq.correr("--aplicar", "--respuestas", str(tmp_path / "RESPUESTAS"))
        fila = paq.control()["HUS100091"]
        assert fila["Estado final"] == "PENDIENTE"
        assert "más de una respuesta a glosa" in fila["Motivo por el que quedó pendiente"]

    def test_la_misma_respuesta_que_ya_esta_en_el_folio_no_se_repite(self, paq, tmp_path):
        paq.origen("HUS100092")
        carpeta = paq.carpeta("CAROLINA", "HUS100092-OK")
        self._respuesta(tmp_path / "RESPUESTAS", "HUS100092")
        folio_del_gestor(
            carpeta / f"{NIT}_HUS100092_EPICRIS.pdf",
            [["1 RESPUESTA A GLOSA", 2], ["2 HISTORIA CLINICA", 3]],
            [self._hoja("HUS100092"), *hojas("historia", 2)],
        )
        paq.cuadre()
        paq.correr("--aplicar", "--respuestas", str(tmp_path / "RESPUESTAS"))
        fila = paq.control()["HUS100092"]
        assert fila["Estado final"] == "COMPLETO"
        assert fila["¿Trae la respuesta a glosa?"] == "SÍ"
        assert ex.mirar_pdf(paq.final("CAROLINA", "HUS100092", "EPICRIS.pdf")).paginas == 4

    def test_el_xml_con_otro_nombre_se_copia_igual_con_el_nombre_del_folio(self, paq):
        con_sueltos(paq, "HUS100093")
        original = paq.facturas / f"{NIT}_HUS100093_FACTURA.xml"
        contenido = original.read_bytes()
        original.rename(paq.facturas / "HUS100093 factura electronica.xml")
        paq.correr("--aplicar")
        fila = paq.control()["HUS100093"]
        assert fila["Estado final"] == "COMPLETO"
        assert paq.final("CAROLINA", "HUS100093", "FACTURA.xml").read_bytes() == contenido
        assert "con el nombre del folio" in fila["Observaciones"]


class TestLosSoportesSueltosEnLaCarpetaDelGestor:
    """En la carpeta del gestor los soportes se van quedando sueltos, al lado de
    las carpetas: `HUS392861-MEDICAMENTOS.pdf`. El nombre dice de qué factura son."""

    def test_el_que_esta_al_lado_de_la_carpeta_de_su_factura_entra_al_folio(self, paq):
        carpeta = con_sueltos(paq, "HUS100100")
        soporte(carpeta.parent / "HUS100100-AYUDAS DIAGNOSTICAS.pdf", "laboratorios", 1)
        antes = paq.huella()
        paq.correr("--aplicar")
        assert paq.huella() == antes
        datos = ex.mirar_pdf(paq.final("CAROLINA", "HUS100100", "EPICRIS.pdf"))
        assert datos.portada == [
            ["1.HISTORIA CLINICA", 2],
            ["2.AYUDAS DIAGNOSTICAS", 7],
            ["3.OTROS", 8],
        ]
        fila = paq.control()["HUS100100"]
        assert fila["Estado final"] == "COMPLETO"
        assert "estaban sueltos" in fila["Observaciones"]

    def test_la_factura_que_solo_tiene_soportes_sueltos_tambien_se_arma(self, paq):
        paq.origen("HUS100101")
        soporte(paq.soportes / "OSCAR" / "HUS100101 HC.pdf", "historia", 2)
        soporte(paq.soportes / "OSCAR" / "HUS100101-OTROS.pdf", "otros", 1)
        paq.correr("--aplicar")
        fila = paq.control()["HUS100101"]
        assert fila["Responsable"] == "OSCAR"
        assert (fila["Estado inicial"], fila["Estado final"]) == (ex.ESTADO_SEPARADOS, "COMPLETO")
        assert "OSCAR" in fila["Carpeta de origen"]
        assert ex.mirar_pdf(paq.final("OSCAR", "HUS100101", "EPICRIS.pdf")).paginas == 1 + 3

    def test_el_que_esta_con_otro_responsable_no_se_usa_y_deja_la_factura_pendiente(self, paq):
        con_sueltos(paq, "HUS100102")
        soporte(paq.soportes / "OSCAR" / "HUS100102 EPICRISIS.pdf", "epicrisis", 1)
        paq.correr("--aplicar")
        fila = paq.control()["HUS100102"]
        assert fila["Estado final"] == "PENDIENTE"
        assert "con otro responsable" in fila["Motivo por el que quedó pendiente"]

    def test_un_apunte_suelto_no_inventa_una_factura(self, paq):
        con_sueltos(paq)
        (paq.soportes / "OSCAR").mkdir()
        (paq.soportes / "OSCAR" / "HUS100199 pendiente.txt").write_text("llamar", "utf-8")
        paq.correr()
        assert "HUS100199" not in paq.control()
        hoja = openpyxl.load_workbook(paq.salida / ex.NOMBRE_CONTROL)["SIN ASOCIAR"]
        assert any(f[0] == "HUS100199 pendiente.txt" for f in hoja.iter_rows(values_only=True))

    def test_una_pagina_que_no_se_pudo_dibujar_no_cuenta_como_repetida(self):
        grande = ex.DatosPdf(ruta="grande.pdf", huellas=["xabc", "p123"])
        assert not ex._dentro_de(ex.DatosPdf(ruta="chico.pdf", huellas=["xabc"]), grande)
        assert ex._dentro_de(ex.DatosPdf(ruta="chico.pdf", huellas=["p123"]), grande)

    def test_las_carpetas_que_dan_vueltas_no_dejan_al_bot_colgado(self, tmp_path, monkeypatch):
        monkeypatch.setattr(ex, "HONDURA_MAXIMA", 3)
        honda = tmp_path / "a" / "b" / "c" / "d" / "e"
        honda.mkdir(parents=True)
        (tmp_path / "a" / "arriba.pdf").write_bytes(b"x")
        arbol = ex.recorrer(tmp_path)
        assert [a.name for a in arbol.archivos] == ["arriba.pdf"]
        assert any("demasiadas carpetas" in error for _c, error in arbol.errores)


class TestElAntivirusDelPc:
    """En el PC de cartera el antivirus abre cada archivo recién escrito y, por
    un instante, Windows contesta «Acceso denegado». En el paquete 31068 eso
    tumbaba una factura distinta en cada corrida."""

    def test_si_estorba_al_dar_el_nombre_final_se_vuelve_a_intentar(self, paq, monkeypatch):
        con_sueltos(paq)
        paq.cuadre()
        monkeypatch.setattr(ex.time, "sleep", lambda _segundos: None)
        de_verdad = ex.os.replace
        negados: list[str] = []

        def replace(origen, destino):
            if str(destino).endswith("_EPICRIS.pdf") and len(negados) < 3:
                negados.append(str(destino))
                raise PermissionError(13, "Acceso denegado", str(origen), None, str(destino))
            return de_verdad(origen, destino)

        monkeypatch.setattr(ex.os, "replace", replace)
        paq.correr("--aplicar")
        assert len(negados) == 3
        fila = paq.control()["HUS100002"]
        assert (fila["Estado final"], fila["Resultado de la validación"]) == ("COMPLETO", "OK")
        assert not list(paq.salida.rglob(f"*{ex.SUFIJO_TEMPORAL}"))

    def test_si_estorba_al_comprobar_se_vuelve_a_mirar(self, paq, monkeypatch):
        con_sueltos(paq)
        paq.cuadre()
        monkeypatch.setattr(ex.time, "sleep", lambda _segundos: None)
        de_verdad = ex.leer
        negados: list[str] = []

        def leer(ruta):
            if str(ruta).endswith(ex.SUFIJO_TEMPORAL) and len(negados) < 2:
                negados.append(str(ruta))
                raise PermissionError(13, "Acceso denegado", str(ruta))
            return de_verdad(ruta)

        monkeypatch.setattr(ex, "leer", leer)
        paq.correr("--aplicar")
        assert len(negados) == 2
        assert paq.control()["HUS100002"]["Estado final"] == "COMPLETO"

    def test_lo_publicado_se_reconoce_como_propio_en_la_corrida_siguiente(self, paq, monkeypatch):
        """La huella se anota del archivo que se comprobó: después de publicarlo
        no se vuelve a leer, que es justo cuando el antivirus lo tiene."""
        con_sueltos(paq)
        de_verdad = ex._sha1
        leidos: list[str] = []

        def sha1(ruta):
            leidos.append(Path(ruta).name)
            return de_verdad(ruta)

        monkeypatch.setattr(ex, "_sha1", sha1)
        paq.correr("--aplicar")
        assert f"{NIT}_HUS100002_EPICRIS.pdf" not in leidos  # el recién publicado no se releyó
        monkeypatch.undo()
        final = paq.final("CAROLINA", "HUS100002", "EPICRIS.pdf")
        antes = final.stat().st_mtime_ns
        paq.correr("--aplicar")
        assert final.stat().st_mtime_ns == antes
        assert paq.control()["HUS100002"]["Estado final"] == "COMPLETO"


class TestLaRespuestaDeRtaAdresEvidencias:
    """17-11-2026, Yesid: «aca en esta ruta esta la repsuesta de la glosa
    …\\RTA_ADRES_EVIDENCIAS», «y esa va en la portada debe ir», y «quitarle la
    portada vieja que tienen las carpetas que tienen ok y dejar las nuevas con
    su repsuesta y todo»."""

    @staticmethod
    def _hoja(factura: str, version: str = "") -> str:
        return f"REPORTE RTA ADRES {factura} {version} — el hospital no acepta la glosa " * 2

    def _respuesta(self, paq, factura: str, version: str = "") -> Path:
        carpeta = paq.raiz / "RTA_ADRES_EVIDENCIAS"
        (carpeta / f"Reporte_Factura_{factura}_CAROLINA.docx").parent.mkdir(exist_ok=True)
        (carpeta / f"Reporte_Factura_{factura}_CAROLINA.docx").write_bytes(
            b"el Word de la respuesta"
        )
        return _pdf(carpeta / f"RTA_ADRES_{factura}.pdf", [self._hoja(factura, version)])

    def test_la_carpeta_se_halla_sola_y_la_respuesta_va_de_primera(self, paq):
        con_sueltos(paq, "HUS100110")
        self._respuesta(paq, "HUS100110")
        paq.cuadre()
        antes = paq.huella()
        paq.correr("--aplicar")
        assert paq.huella() == antes
        final = paq.final("CAROLINA", "HUS100110", "EPICRIS.pdf")
        datos = ex.mirar_pdf(final)
        assert datos.portada == [
            ["1.RESPUESTA A GLOSA", 2],
            ["2.HISTORIA CLINICA", 3],
            ["3.OTROS", 8],
        ]
        assert "REPORTE RTA ADRES HUS100110" in textos(final)[1]
        fila = paq.control()["HUS100110"]
        assert (fila["Estado final"], fila["Resultado de la validación"]) == ("COMPLETO", "OK")
        assert fila["¿Trae la respuesta a glosa?"] == "SÍ"
        otros = {f["archivo"]: f["uso"] for f in paq.inventario()["HUS100110"]["de_otras_carpetas"]}
        assert "entra al folio como «1.RESPUESTA A GLOSA»" in otros["RTA_ADRES_HUS100110.pdf"]
        assert otros["Reporte_Factura_HUS100110_CAROLINA.docx"] == "no se usó"

    def test_la_factura_sin_su_respuesta_queda_pendiente(self, paq):
        con_sueltos(paq, "HUS100111")
        con_sueltos(paq, "HUS100112", "OSCAR")
        self._respuesta(paq, "HUS100111")
        paq.correr("--aplicar")
        control = paq.control()
        assert control["HUS100111"]["Estado final"] == "COMPLETO"
        assert control["HUS100112"]["Estado final"] == "PENDIENTE"
        motivo = control["HUS100112"]["Motivo por el que quedó pendiente"]
        assert "no está su respuesta a glosa en la carpeta RTA_ADRES_EVIDENCIAS" in motivo
        assert not paq.final("OSCAR", "HUS100112", "EPICRIS.pdf").exists()
        assert paq.final("OSCAR", "HUS100112", "FACTURA.pdf").exists()

    def test_a_la_carpeta_ok_se_le_quita_la_portada_vieja_y_queda_con_su_respuesta(self, paq):
        paq.origen("HUS100113")
        carpeta = paq.carpeta("CAROLINA", "HUS100113-OK")
        del_gestor = folio_del_gestor(
            carpeta / f"{NIT}_HUS100113_EPICRIS.pdf",
            [["2 HISTORIA CLINICA", 2], ["6 OTROS", 5]],
            hojas("historia", 3) + hojas("otros", 2),
        )
        como_estaba = del_gestor.read_bytes()
        self._respuesta(paq, "HUS100113")
        paq.correr("--aplicar")
        assert del_gestor.read_bytes() == como_estaba  # el del gestor no se toca
        final = paq.final("CAROLINA", "HUS100113", "EPICRIS.pdf")
        datos = ex.mirar_pdf(final)
        assert datos.portada == [
            ["1.RESPUESTA A GLOSA", 2],
            ["2.HISTORIA CLINICA", 3],
            ["3.OTROS", 6],
        ]
        assert datos.paginas == 1 + 1 + 3 + 2
        paginas = textos(final)
        assert paginas[0].startswith("1.RESPUESTA A GLOSA")
        assert "6 OTROS" not in " ".join(paginas)  # la portada vieja ya no está
        fila = paq.control()["HUS100113"]
        assert fila["¿Tiene portada?"] == "Traía la vieja: se le puso la nueva"
        assert fila["Estado final"] == "COMPLETO"

    def test_dos_respuestas_distintas_en_la_carpeta_no_se_escoge_ninguna(self, paq):
        con_sueltos(paq, "HUS100114")
        self._respuesta(paq, "HUS100114")
        _pdf(
            paq.raiz / "RTA_ADRES_EVIDENCIAS" / "viejas" / "RTA_ADRES_HUS100114.pdf",
            [self._hoja("HUS100114", "la de la semana pasada")],
        )
        paq.correr("--aplicar")
        fila = paq.control()["HUS100114"]
        assert fila["Estado final"] == "PENDIENTE"
        assert "2 respuestas a glosa distintas" in fila["Motivo por el que quedó pendiente"]

    def test_la_respuesta_metida_en_otro_renglon_del_folio_viejo_no_se_da_por_buena(self, paq):
        paq.origen("HUS100115")
        carpeta = paq.carpeta("CAROLINA", "HUS100115-OK")
        folio_del_gestor(
            carpeta / f"{NIT}_HUS100115_EPICRIS.pdf",
            [["2 HISTORIA CLINICA", 2]],
            [self._hoja("HUS100115"), *hojas("historia", 2)],
        )
        self._respuesta(paq, "HUS100115")
        paq.correr("--aplicar")
        fila = paq.control()["HUS100115"]
        assert fila["Estado final"] == "PENDIENTE"
        assert "no en su propio renglón" in fila["Motivo por el que quedó pendiente"]

    def test_la_portada_tiene_las_medidas_de_la_caratula_del_bot_de_siempre(self, tmp_path):
        """Es la portada de la imagen que mandó Yesid: «1.RESPUESTA A GLOSA ____ 2»."""
        pytest.importorskip("reportlab")
        import unir_soportes_adres as de_siempre

        entradas = [
            ("1.RESPUESTA A GLOSA", 2),
            ("2.HISTORIA CLINICA", 3),
            ("3.AYUDAS DIAGNOSTICAS", 5),
        ]
        assert de_siempre.escribir_caratula(entradas, tmp_path / "de_siempre.pdf")
        nueva = ex.hoja_de_portada([list(e) for e in entradas])
        nueva.save(tmp_path / "nueva.pdf")

        def medidas(ruta: Path) -> tuple[list, list]:
            pagina = fitz.open(ruta)[0]
            palabras = [(w[4], *(round(v, 1) for v in w[:4])) for w in pagina.get_text("words")]
            lineas = [
                tuple(round(v, 1) for punto in d["items"][0][1:3] for v in punto)
                for d in pagina.get_drawings()
            ]
            return palabras, lineas

        assert medidas(tmp_path / "nueva.pdf") == medidas(tmp_path / "de_siempre.pdf")

    def test_la_carpeta_de_respuestas_se_reconoce_por_su_nombre(self, paq, tmp_path):
        (paq.raiz / "RTA_ADRES_EVIDENCIAS").mkdir()
        (paq.raiz / "RTA GLOSA MACRO").mkdir()  # otra que se parece: manda el nombre exacto
        assert ex.buscar_carpeta(paq.raiz, ex.CARPETA_RESPUESTAS).name == "RTA_ADRES_EVIDENCIAS"
        (tmp_path / "RESPUESTAS A GLOSA").mkdir()
        assert ex.buscar_carpeta(tmp_path, ex.CARPETA_RESPUESTAS).name == "RESPUESTAS A GLOSA"
        assert ex.buscar_carpeta(paq.soportes, ex.CARPETA_RESPUESTAS) is None


# ─── El piloto de verdad del 17-11-2026 ──────────────────────────────────────

GRUPO_RGB = "<</S/Transparency/CS/DeviceRGB/I true>>"


def con_transparencias(ruta: Path, paginas: list[str], grupo: str = GRUPO_RGB) -> Path:
    """Un PDF como los de verdad: figuras transparentes (un logo, un sello) y,
    en cada página, el `/Group` que dice en qué colores se mezclan."""
    doc = fitz.open()
    for n, texto in enumerate(paginas):
        pagina = doc.new_page()
        y = 72
        for linea in texto.split("\n"):
            pagina.insert_text((60, y), linea, fontsize=7)
            y += 12
        for i in range(8):
            caja = fitz.Rect(60 + i * 40, 300 + i * 20 + n * 15, 300 + i * 40, 480 + i * 20)
            pagina.draw_rect(
                caja,
                color=(0.1 * (i % 5), 0.7, 0.3),
                fill=(0.9 - 0.08 * i, 0.3, 0.2 * (i % 4)),
                fill_opacity=0.4 + 0.05 * i,
            )
        if grupo:
            doc.xref_set_key(pagina.xref, "Group", grupo)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    doc.save(ruta)
    doc.close()
    return ruta


def grupo_de(ruta: Path, pagina: int) -> tuple[str, str]:
    doc = fitz.open(ruta)
    try:
        return doc.xref_get_key(doc.page_xref(pagina), "Group")
    finally:
        doc.close()


class TestLasPaginasConTransparencias:
    """El piloto del 17-11-2026 en el PC de cartera armó tres facturas y ninguna
    pasó la comprobación: «las páginas del folio no son las de los originales».
    La causa que se reprodujo en laboratorio: al copiar una página no se
    copiaba su `/Group`, y la página quedaba dibujada apenas distinta. El bot
    frenó y no dejó nada; faltaba copiar ese dato para que quede IGUAL."""

    def _factura_con_logo(self, paq: PaqueteDePrueba, factura: str) -> Path:
        con_sueltos(paq, factura)
        cufe = cufe_de(factura)
        return con_transparencias(
            paq.facturas / f"{NIT}_{factura}_FACTURA.pdf",
            [hoja_factura(factura, cufe), hoja_dian(factura, cufe)],
        )

    def test_la_factura_con_logo_transparente_queda_igual_a_la_original(self, paq):
        original = self._factura_con_logo(paq, "HUS100120")
        antes = paq.huella()
        paq.correr("--aplicar")
        assert paq.huella() == antes
        fila = paq.control()["HUS100120"]
        assert fila["Estado final"] == "COMPLETO"
        final = paq.final("CAROLINA", "HUS100120", "FACTURA.pdf")
        # La factura, el detallado y la representación gráfica: la 1 y la 3 son
        # del mismo PDF, copiado en dos tramos, y las dos conservan su grupo.
        assert grupo_de(final, 0) == ("dict", GRUPO_RGB)
        assert grupo_de(final, 2) == ("dict", GRUPO_RGB)
        de_antes, de_ahora = ex.mirar_pdf(original).huellas, ex.mirar_pdf(final).huellas
        assert [de_ahora[0], de_ahora[2]] == de_antes

    def test_sin_el_grupo_la_comprobacion_frena_y_dice_cuales_paginas(self, paq, monkeypatch):
        """Lo que pasó en el PC: así se sabe que la comprobación sí lo nota."""
        self._factura_con_logo(paq, "HUS100121")
        monkeypatch.setattr(ex, "copiar_grupos", lambda *a, **k: None)
        paq.correr("--aplicar")
        fila = paq.control()["HUS100121"]
        assert fila["Estado final"] == "PENDIENTE"
        motivo = fila["Motivo por el que quedó pendiente"]
        assert "no son las de los originales" in motivo
        assert "páginas 1, 3" in motivo
        assert f"{NIT}_HUS100121_FACTURA.pdf" in motivo
        assert "dicen lo mismo, pero no se ven igual" in motivo
        assert not list(paq.salida.rglob("*FACTURA.pdf"))
        assert not list(paq.salida.rglob("*.xml"))
        assert fila["Resultado de la validación"] == "NO PASÓ; QUEDÓ SOLO LOS SOPORTES"
        assert paq.final("CAROLINA", "HUS100121", "EPICRIS.pdf").exists()

    def test_el_soporte_con_transparencias_entra_igual_al_folio_de_soportes(self, paq):
        carpeta = con_sueltos(paq, "HUS100122")
        original = con_transparencias(carpeta / "3 AYUDAS DIAGNOSTICAS.pdf", hojas("lab", 2))
        paq.correr("--aplicar")
        assert paq.control()["HUS100122"]["Estado final"] == "COMPLETO"
        final = paq.final("CAROLINA", "HUS100122", "EPICRIS.pdf")
        datos = ex.mirar_pdf(final)
        assert datos.portada == [
            ["1.HISTORIA CLINICA", 2],
            ["2.AYUDAS DIAGNOSTICAS", 7],
            ["3.OTROS", 9],
        ]
        assert datos.huellas[6:8] == ex.mirar_pdf(original).huellas
        assert grupo_de(final, 6) == ("dict", GRUPO_RGB)
        assert grupo_de(final, 1)[0] == "null"  # la que no lo traía sigue sin él

    def test_el_grupo_con_perfil_de_color_se_copia_con_su_perfil_y_una_sola_vez(self, tmp_path):
        """El grupo puede apuntar a un perfil de color que comparten las páginas."""
        perfil = b"perfil de color de mentiras " * 20
        origen = fitz.open()
        for n in range(2):
            origen.new_page().insert_text((60, 72), f"hoja {n} con perfil de color")
        flujo = origen.get_new_xref()
        origen.update_object(flujo, "<</N 3/Alternate/DeviceRGB>>")
        origen.update_stream(flujo, perfil)
        colores = origen.get_new_xref()
        origen.update_object(colores, f"[/ICCBased {flujo} 0 R]")
        grupo = origen.get_new_xref()
        origen.update_object(grupo, f"<</Type/Group/S/Transparency/CS {colores} 0 R>>")
        for n in range(2):
            origen.xref_set_key(origen.page_xref(n), "Group", f"{grupo} 0 R")
        destino = fitz.open()
        destino.new_page()  # la portada: lo copiado no empieza en la primera página
        destino.insert_pdf(origen)
        ex.copiar_grupos(origen, destino, 0, 1, 1, {})
        destino.save(tmp_path / "copia.pdf", garbage=3, deflate=True)
        destino.close()
        origen.close()

        copia = fitz.open(tmp_path / "copia.pdf")
        assert copia.xref_get_key(copia.page_xref(0), "Group")[0] == "null"
        suyos = [copia.xref_get_key(copia.page_xref(n), "Group") for n in (1, 2)]
        assert suyos[0] == suyos[1] and suyos[0][0] == "xref"
        del_grupo = copia.xref_object(int(suyos[0][1].split()[0]), compressed=True)
        assert "/S/Transparency" in del_grupo
        de_colores = copia.xref_object(int(del_grupo.split("/CS ")[1].split()[0]), compressed=True)
        assert de_colores.startswith("[/ICCBased ")
        del_perfil = int(de_colores.split()[1])
        assert copia.xref_stream(del_perfil) == perfil
        assert "/N 3" in copia.xref_object(del_perfil, compressed=True)
        copia.close()

    def test_un_grupo_demasiado_enredado_no_tumba_el_armado(self, tmp_path):
        """Si no se puede copiar, se sigue: la comprobación dirá si hacía falta."""
        origen = fitz.open()
        origen.new_page().insert_text((60, 72), "hoja")
        anterior = "/DeviceRGB"
        for _ in range(12):  # una cadena de objetos más honda de lo que se acepta
            nuevo = origen.get_new_xref()
            origen.update_object(nuevo, f"[{anterior}]")
            anterior = f"{nuevo} 0 R"
        origen.xref_set_key(origen.page_xref(0), "Group", f"<</S/Transparency/CS {anterior}>>")
        destino = fitz.open()
        destino.insert_pdf(origen)
        ex.copiar_grupos(origen, destino, 0, 0, 0, {})
        assert destino.xref_get_key(destino.page_xref(0), "Group")[0] == "null"
        destino.close()
        origen.close()


# ─── El XML que no es el de la factura ───────────────────────────────────────

HOSPITAL = ("E.S.E. HOSPITAL DE MENTIRAS", "900111222")
PROVEEDOR = ("PROVEEDOR DE MENTIRAS S.A.S.", "800333444")


def xml_dian(
    ruta: Path,
    numero: str,
    raiz: str = "Invoice",
    emisor: tuple[str, str] = HOSPITAL,
    referida: str = "",
    escapado: bool = False,
    sobre: bool = True,
) -> Path:
    """El XML con la forma del de la DIAN: el sobre (`AttachedDocument`) con quien
    lo expide, y adentro el documento (factura o nota), embebido o escapado."""
    import html

    nombre, nit = emisor
    de_quien = (
        f"<cac:PartyTaxScheme><cbc:RegistrationName>{nombre}</cbc:RegistrationName>"
        f'<cbc:CompanyID schemeID="4" schemeName="31">{nit}</cbc:CompanyID></cac:PartyTaxScheme>'
    )
    referencia = (
        "<cac:BillingReference><cac:InvoiceDocumentReference>"
        f"<cbc:ID>{referida}</cbc:ID></cac:InvoiceDocumentReference></cac:BillingReference>"
        if referida
        else ""
    )
    documento = (
        f'<{raiz} xmlns="urn:oasis"><ext:UBLExtensions><cbc:ID>la firma</cbc:ID>'
        f"</ext:UBLExtensions><cbc:ID>{numero}</cbc:ID>"
        f'<cbc:UUID schemeName="CUFE-SHA384">{cufe_de(numero)}</cbc:UUID>{referencia}'
        f"<cac:AccountingSupplierParty><cac:Party>{de_quien}</cac:Party>"
        "</cac:AccountingSupplierParty>"
        f'<cac:Person><cbc:ID schemeID="CC">{PACIENTE}</cbc:ID></cac:Person>'
        f'<cbc:PayableAmount currencyID="COP">604200.00</cbc:PayableAmount></{raiz}>'
    )
    if sobre:
        adentro = html.escape(documento, quote=False) if escapado else f"<![CDATA[{documento}]]>"
        documento = (
            "<AttachedDocument><cbc:DocumentType>Contenedor de Factura Electrónica"
            f"</cbc:DocumentType><cbc:ParentDocumentID>{numero}</cbc:ParentDocumentID>"
            f"<cac:SenderParty>{de_quien}</cac:SenderParty><cac:Attachment>"
            f"<cac:ExternalReference><cbc:Description>{adentro}</cbc:Description>"
            "</cac:ExternalReference></cac:Attachment></AttachedDocument>"
        )
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text('<?xml version="1.0" encoding="utf-8"?>' + documento, encoding="utf-8")
    return ruta


DIAN = ("Unidad Especial DIAN de mentiras", "800197268")
PAGADOR = ("ADMINISTRADORA DE MENTIRAS", "901000111")


def respuesta_xml(
    ruta: Path,
    numero: str,
    sobre: str,
    emisor: tuple[str, str] = DIAN,
    dice: str = "Documento validado por la DIAN",
    con_sobre: bool = False,
) -> Path:
    """Una respuesta (`ApplicationResponse`): la validación de la DIAN o un acuse
    de recibo. Nombra la factura sobre la que es, pero no es la factura."""
    nombre, nit = emisor
    de_quien = (
        f"<cac:SenderParty><cac:PartyTaxScheme><cbc:RegistrationName>{nombre}"
        f'</cbc:RegistrationName><cbc:CompanyID schemeID="4">{nit}</cbc:CompanyID>'
        "</cac:PartyTaxScheme></cac:SenderParty>"
    )
    documento = (
        '<ApplicationResponse xmlns="urn:oasis"><ext:UBLExtensions><cbc:ID>la firma</cbc:ID>'
        "</ext:UBLExtensions><cbc:UBLVersionID>UBL 2.1</cbc:UBLVersionID>"
        f"<cbc:ID>{numero}</cbc:ID>{de_quien}<cac:DocumentResponse><cac:Response>"
        f"<cbc:ResponseCode>02</cbc:ResponseCode><cbc:Description>{dice}</cbc:Description>"
        f"</cac:Response><cac:DocumentReference><cbc:ID>{sobre}</cbc:ID>"
        f'<cbc:UUID schemeName="CUFE-SHA384">{cufe_de(sobre)}</cbc:UUID>'
        "</cac:DocumentReference></cac:DocumentResponse></ApplicationResponse>"
    )
    if con_sobre:
        documento = (
            f"<AttachedDocument><cbc:ParentDocumentID>{numero}</cbc:ParentDocumentID>"
            f"{de_quien}<cac:Attachment><cac:ExternalReference><cbc:Description>"
            f"<![CDATA[{documento}]]></cbc:Description></cac:ExternalReference>"
            "</cac:Attachment></AttachedDocument>"
        )
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text('<?xml version="1.0" encoding="utf-8"?>' + documento, encoding="utf-8")
    return ruta


class TestElXmlQueNoEsElDeLaFactura:
    """La simulación de verdad del 17-11-2026 dejó 5 facturas pendientes con «el
    XML … dice ser de PR…»: en la carpeta había un segundo XML que no era el de
    la factura. No todos son un error, y de cada uno se dice qué es."""

    def _con_xml(self, paq: PaqueteDePrueba, factura: str) -> Path:
        con_sueltos(paq, factura)
        return xml_dian(paq.facturas / f"{NIT}_{factura}_FACTURA.xml", factura)

    def test_el_xml_dice_que_documento_es_y_quien_lo_expide(self, tmp_path):
        de_factura = ex.mirar_xml(xml_dian(tmp_path / "f.xml", "HUS100130"))
        assert (de_factura.tipo, de_factura.factura) == (ex.XML_FACTURA, "HUS100130")
        assert (de_factura.emisor, de_factura.nit_emisor) == HOSPITAL
        assert (de_factura.cufe, de_factura.paciente, de_factura.total) == (
            cufe_de("HUS100130"),
            PACIENTE,
            604200.0,
        )
        nota = ex.mirar_xml(
            xml_dian(tmp_path / "n.xml", "NC332660", "CreditNote", referida="HUS100130")
        )
        assert (nota.tipo, nota.factura, nota.referida) == (
            ex.XML_NOTA_CREDITO,
            "NC332660",
            "HUS100130",
        )
        assert ex.describir_xml(nota) == (
            "la nota crédito NC332660 (sobre la factura HUS100130), de E.S.E. HOSPITAL DE "
            "MENTIRAS (NIT 900111222)"
        )
        debito = ex.mirar_xml(
            xml_dian(tmp_path / "d.xml", "ND17", "DebitNote", referida="HUS100130")
        )
        assert (debito.tipo, debito.referida) == (ex.XML_NOTA_DEBITO, "HUS100130")

    def test_el_documento_escapado_o_sin_sobre_se_lee_igual(self, tmp_path):
        escapado = ex.mirar_xml(
            xml_dian(
                tmp_path / "e.xml", "NC332661", "CreditNote", referida="HUS100131", escapado=True
            )
        )
        assert (escapado.tipo, escapado.referida) == (ex.XML_NOTA_CREDITO, "HUS100131")
        assert escapado.cufe == cufe_de("NC332661")
        solo = ex.mirar_xml(xml_dian(tmp_path / "s.xml", "PR5512", emisor=PROVEEDOR, sobre=False))
        # Sin el sobre, el número es el primer ID después de la firma.
        assert (solo.tipo, solo.factura) == (ex.XML_FACTURA, "PR5512")
        assert (solo.emisor, solo.nit_emisor) == PROVEEDOR

    def test_el_nit_con_el_digito_de_verificacion_pegado_es_el_mismo(self):
        assert ex._mismo_nit("900111222", "9001112224")
        assert ex._mismo_nit("900111222", "900111222")
        assert not ex._mismo_nit("900111222", "800333444")
        assert not ex._mismo_nit("900111222", "")

    def test_la_factura_de_un_proveedor_no_frena_y_no_se_copia(self, paq):
        """El gestor deja de soporte la factura del proveedor, con su XML."""
        propio = self._con_xml(paq, "HUS100132")
        xml_dian(paq.facturas / f"{NIT}_HUS100132_PROVEEDOR.xml", "PR5512", emisor=PROVEEDOR)
        paq.correr("--aplicar")
        fila = paq.control()["HUS100132"]
        assert fila["Estado final"] == "COMPLETO"
        assert fila["Resultado de la validación"] == "OK, CON AVISOS"
        assert (
            "la factura PR5512, de PROVEEDOR DE MENTIRAS S.A.S. (NIT 800333444)"
            in fila["Observaciones"]
        )
        copiados = list(paq.salida.rglob("*.xml"))
        assert [c.read_bytes() for c in copiados] == [propio.read_bytes()]
        usos = {f["archivo"]: f["uso"] for f in paq.inventario()["HUS100132"]["de_otras_carpetas"]}
        assert "no se copia" in usos[f"{NIT}_HUS100132_PROVEEDOR.xml"]

    def test_el_xml_ajeno_en_la_carpeta_del_gestor_dice_lo_mismo_en_la_hoja_de_archivos(self, paq):
        self._con_xml(paq, "HUS100133")
        xml_dian(
            paq.soportes / "CAROLINA" / "HUS100133" / "factura material.xml",
            "PR5513",
            emisor=PROVEEDOR,
        )
        paq.correr()
        fila = paq.control()["HUS100133"]
        assert fila["Estado final"] == "LISTA PARA ARMAR"
        usos = {f["archivo"]: f["uso"] for f in paq.inventario()["HUS100133"]["fuentes"]}
        assert "la factura PR5513, de PROVEEDOR DE MENTIRAS" in usos["factura material.xml"]

    def test_otra_factura_del_mismo_hospital_si_frena(self, paq):
        self._con_xml(paq, "HUS100134")
        xml_dian(paq.facturas / f"{NIT}_HUS100134_OTRA.xml", "HUS777777")
        paq.correr("--aplicar")
        fila = paq.control()["HUS100134"]
        assert fila["Estado final"] == "PENDIENTE"
        assert fila["Estado inicial"] == ex.ESTADO_INCOMPLETO
        assert (
            "es la factura HUS777777, de E.S.E. HOSPITAL DE MENTIRAS"
            in fila["Motivo por el que quedó pendiente"]
        )
        assert not list(paq.salida.rglob("*.xml"))

    def test_un_xml_que_no_dice_quien_lo_expide_frena(self, paq):
        """Sin el NIT no se puede saber que es de otra empresa: no se supone."""
        self._con_xml(paq, "HUS100135")
        xml(paq.facturas / f"{NIT}_HUS100135_RARO.xml", "PR5514")
        paq.correr()
        fila = paq.control()["HUS100135"]
        assert fila["Estado final"] == "PENDIENTE"
        assert "es el documento PR5514" in fila["Motivo por el que quedó pendiente"]

    def test_la_nota_credito_de_la_factura_no_frena_y_se_avisa_si_falta_su_pdf(self, paq):
        self._con_xml(paq, "HUS100136")
        xml_dian(
            paq.facturas / f"{NIT}_HUS100136_NC.xml", "NC332662", "CreditNote", referida="HUS100136"
        )
        paq.correr("--aplicar")
        fila = paq.control()["HUS100136"]
        assert fila["Estado final"] == "COMPLETO"
        assert (
            "el XML de la nota crédito NC332662 (sobre la factura HUS100136)"
            in fila["Observaciones"]
        )
        assert "pero no su PDF" in fila["Observaciones"]
        assert len(list(paq.salida.rglob("*.xml"))) == 1

    def test_con_el_pdf_de_la_nota_el_folio_la_lleva_y_no_se_avisa(self, paq):
        self._con_xml(paq, "HUS100137")
        xml_dian(
            paq.facturas / f"{NIT}_HUS100137_NC.xml", "NC332663", "CreditNote", referida="HUS100137"
        )
        _pdf(
            paq.facturas / f"{NIT}_HUS100137_NC.pdf",
            ["NOTA CREDITO NC332663 sobre la factura HUS100137, por el valor aceptado " * 2],
        )
        paq.correr("--aplicar")
        fila = paq.control()["HUS100137"]
        assert fila["Estado final"] == "COMPLETO"
        assert "pero no su PDF" not in fila["Observaciones"]
        paginas = textos(paq.final("CAROLINA", "HUS100137", "FACTURA.pdf"))
        assert paginas[-1].startswith("NOTA CREDITO NC332663")

    def test_la_nota_credito_de_otra_factura_si_frena(self, paq):
        self._con_xml(paq, "HUS100138")
        xml_dian(
            paq.facturas / f"{NIT}_HUS100138_NC.xml", "NC332664", "CreditNote", referida="HUS999999"
        )
        paq.correr()
        fila = paq.control()["HUS100138"]
        assert fila["Estado final"] == "PENDIENTE"
        assert (
            "la nota crédito NC332664 (sobre la factura HUS999999)"
            in fila["Motivo por el que quedó pendiente"]
        )

    def test_la_respuesta_que_nombra_la_factura_no_pasa_por_el_xml_de_la_factura(self, paq):
        """La validación de la DIAN nombra la factura, pero no es la factura."""
        con_sueltos(paq, "HUS100143")
        respuesta_xml(paq.facturas / f"{NIT}_HUS100143_FACTURA.xml", "27712345", "HUS100143")
        paq.correr("--aplicar")
        fila = paq.control()["HUS100143"]
        assert fila["Estado final"] == "PENDIENTE"
        assert fila["¿Está el XML?"] == "NO"
        assert fila["Motivo por el que quedó pendiente"] == "no está el XML de la factura"
        assert (
            "el documento de respuesta 27712345 («Documento validado por la DIAN», sobre la "
            "factura HUS100143)" in fila["Observaciones"]
        )
        assert not list(paq.salida.rglob("*.xml"))

    def test_el_acuse_de_recibo_de_la_factura_no_frena(self, paq):
        propio = self._con_xml(paq, "HUS100144")
        respuesta_xml(
            paq.facturas / f"{NIT}_HUS100144_ACUSE.xml",
            "PR8801",
            "HUS100144",
            PAGADOR,
            "Acuse de recibo de Factura Electrónica de Venta",
            con_sobre=True,
        )
        paq.cuadre()  # con el CUADRE no queda ningún aviso: el acuse no es uno
        paq.correr("--aplicar")
        fila = paq.control()["HUS100144"]
        assert fila["Estado final"] == "COMPLETO"
        assert fila["Resultado de la validación"] == "OK"
        assert (
            "el documento de respuesta PR8801 («Acuse de recibo de Factura Electrónica de "
            "Venta», sobre la factura HUS100144), de ADMINISTRADORA DE MENTIRAS"
            in fila["Observaciones"]
        )
        assert [c.read_bytes() for c in paq.salida.rglob("*.xml")] == [propio.read_bytes()]

    def test_la_respuesta_sobre_otra_factura_del_hospital_si_frena(self, paq):
        self._con_xml(paq, "HUS100145")
        respuesta_xml(
            paq.facturas / f"{NIT}_HUS100145_ACUSE.xml",
            "PR8802",
            "HUS999999",
            PAGADOR,
            con_sobre=True,
        )
        paq.correr()
        fila = paq.control()["HUS100145"]
        assert fila["Estado final"] == "PENDIENTE"
        assert "no es de esta factura" in fila["Motivo por el que quedó pendiente"]
        assert "sobre la factura HUS999999" in fila["Motivo por el que quedó pendiente"]

    def test_si_solo_esta_el_xml_ajeno_la_factura_queda_pendiente(self, paq):
        con_sueltos(paq, "HUS100139")
        xml_dian(paq.facturas / f"{NIT}_HUS100139_FACTURA.xml", "PR5515", emisor=PROVEEDOR)
        paq.correr("--aplicar")
        fila = paq.control()["HUS100139"]
        assert fila["Estado final"] == "PENDIENTE"
        assert fila["¿Está el XML?"] == "NO"
        motivo = fila["Motivo por el que quedó pendiente"]
        assert "no está el XML de la factura" in motivo
        assert "es la factura PR5515, de PROVEEDOR DE MENTIRAS" in motivo
        assert not list(paq.salida.rglob("*.xml"))


class TestLoQueNoEntraNoSeCalla:
    def test_un_pdf_desconocido_en_la_carpeta_de_facturas_se_avisa(self, paq):
        con_sueltos(paq, "HUS100140")
        _pdf(
            paq.facturas / f"{NIT}_HUS100140_PR5512.pdf",
            ["FACTURA ELECTRONICA DE VENTA PR5512 del proveedor del material " * 2],
        )
        paq.correr("--aplicar")
        fila = paq.control()["HUS100140"]
        assert fila["Estado final"] == "COMPLETO"
        assert (
            f"{NIT}_HUS100140_PR5512.pdf está en la carpeta de facturas y no entró"
            in fila["Observaciones"]
        )
        assert "dice «factura electrónica de venta»" in fila["Observaciones"]
        assert "PR5512" not in " ".join(textos(paq.final("CAROLINA", "HUS100140", "FACTURA.pdf")))

    def test_la_poliza_no_se_avisa_porque_siempre_esta(self, paq):
        con_sueltos(paq, "HUS100141")
        _pdf(paq.facturas / f"{NIT}_HUS100141_INFOPOL.pdf", ["INFORMACION DE LA POLIZA SOAT " * 3])
        paq.correr()
        assert "INFOPOL" not in paq.control()["HUS100141"]["Observaciones"]

    def test_la_nota_credito_que_nombra_otra_factura_no_entra_al_folio(self, paq):
        con_sueltos(paq, "HUS100142")
        _pdf(
            paq.facturas / f"{NIT}_HUS100142_NC.pdf",
            ["NOTA CREDITO NC332665 sobre la factura HUS999999, por el valor aceptado " * 2],
        )
        paq.correr("--aplicar")
        fila = paq.control()["HUS100142"]
        assert fila["Estado final"] == "PENDIENTE"
        assert "nombra otra factura (HUS999999)" in fila["Motivo por el que quedó pendiente"]
        assert not list(paq.salida.rglob("*FACTURA.pdf"))


class TestLaPantallaYLasCuentas:
    def test_la_pantalla_trae_el_numero_primero_y_lo_pendiente_con_su_motivo(self, paq, capsys):
        """En el PC el número quedaba en el renglón de abajo, y para saber por qué
        quedó pendiente una factura había que abrir el Excel."""
        con_sueltos(paq, "HUS100150")
        paq.origen("HUS100151")  # sin carpeta de soportes: queda pendiente
        _pdf(paq.facturas / f"{NIT}_HUS100150_PR5512.pdf", ["un papel que nadie reconoce " * 4])
        paq.correr()
        pantalla = capsys.readouterr().out.splitlines()
        assert "     2  Facturas encontradas" in pantalla
        assert "     1  Pendientes de revisión" in pantalla
        cuentas = [r for r in pantalla if r.startswith("  ") and r[2:6].strip().isdigit()]
        assert cuentas and all(not r.rstrip()[-1].isdigit() for r in cuentas if "#" not in r)
        donde = pantalla.index("  PENDIENTES, CON SU MOTIVO")
        assert pantalla[donde + 1].strip() == "HUS100151 (sin responsable)"
        assert "no tiene carpeta de soportes" in pantalla[donde + 2]
        avisos = pantalla.index("  AVISOS (no frenan la factura; mírelos en el control)")
        assert "no entró a ningún folio" in " ".join(pantalla[avisos:])
        assert "en: HUS100150" in " ".join(pantalla[avisos:])

    def test_las_cuentas_dicen_cuantas_traian_la_portada_vieja(self, paq):
        con_sueltos(paq, "HUS100152")
        paq.origen("HUS100153")
        folio_del_gestor(
            paq.carpeta("CAROLINA", "HUS100153-OK") / f"{NIT}_HUS100153_EPICRIS.pdf",
            [["2 HISTORIA CLINICA", 2], ["6 OTROS", 6]],
            hojas("historia", 4) + hojas("otros", 2),
        )
        paq.correr()
        cuentas = dict(ex.resumen(ex.inventariar(paq.soportes, paq.facturas, paq.detallados)[0]))
        assert cuentas["Necesitan la portada nueva en el folio de soportes"] == 2
        assert cuentas["    de esas, traían la portada vieja (se les cambia por la nueva)"] == 1
        assert cuentas["Necesitan unir sus soportes"] == 1


# ─── Lo que mostró el paquete de verdad al armarlo entero (17-11-2026) ───────


def hoja_nota(vieja: str, numero: str = "265386") -> str:
    return (
        f"NOTA CREDITO No. {numero}\nE.S.E. HOSPITAL - ADRES\n"
        f"Factura que se anula: {vieja} - por valor total, para volver a facturar"
    )


def folio_factura_del_gestor(
    ruta: Path, factura: str, vieja: str, total_viejo: str = "700.000,00", con_nota: bool = True
) -> Path:
    """El `…_FACTURA.pdf` que arma el gestor: la factura, el detallado, la
    representación gráfica y, de última, la nota crédito de la factura vieja."""
    cufe = cufe_de(factura)
    paginas = [
        hoja_factura(factura, cufe) + "\n(impresa por el gestor)",
        hoja_detallado(factura, total_viejo),
        hoja_dian(factura, cufe) + "\n(impresa por el gestor)",
    ]
    if con_nota:
        paginas.append(hoja_nota(vieja))
    return _pdf(ruta, paginas, productor="SAMBox 3.0.18")


class TestElFolioDeLaFacturaComoLoArmanLosGestores:
    """En el 31112 cada gestor armó su `…_FACTURA.pdf` con la factura, el
    detallado, la representación gráfica y, al final, la nota crédito de la
    factura anterior. El folio nuevo se armaba sin esa nota: salieron 20
    facturas «completas» que no la llevaban."""

    def test_la_nota_credito_del_folio_del_gestor_va_al_final_del_folio_nuevo(self, paq):
        carpeta = con_sueltos(paq, "HUS100160")
        folio_factura_del_gestor(carpeta / f"{NIT}_HUS100160_FACTURA.pdf", "HUS100160", "HUS300001")
        paq.cuadre()
        antes = paq.huella()
        paq.correr("--aplicar")
        assert paq.huella() == antes
        fila = paq.control()["HUS100160"]
        assert fila["Estado final"] == "COMPLETO"
        paginas = textos(paq.final("CAROLINA", "HUS100160", "FACTURA.pdf"))
        assert [p.split()[0] for p in paginas] == ["FACTURA", "DETALLADO", "Representación", "NOTA"]
        assert "HUS300001" in paginas[3]
        assert "604.200,00" in paginas[1] and "700.000,00" not in " ".join(paginas)
        assert "impresa por el gestor" not in " ".join(paginas)  # la factura sale de su carpeta
        assert "la nota crédito sale del folio que armó el gestor" in fila["Observaciones"]
        assert "que nombra la HUS300001" in fila["Observaciones"]

    def test_la_nota_suelta_que_ya_trae_el_folio_del_gestor_no_frena_ni_se_repite(self, paq):
        carpeta = con_sueltos(paq, "HUS100161", "OSCAR")
        folio_factura_del_gestor(carpeta / f"{NIT}_HUS100161_FACTURA.pdf", "HUS100161", "HUS300002")
        _pdf(carpeta / "265386.pdf", [hoja_nota("HUS300002") + "\n(la misma nota, suelta)"])
        paq.correr("--aplicar")
        fila = paq.control()["HUS100161"]
        assert fila["Estado final"] == "COMPLETO"
        paginas = textos(paq.final("OSCAR", "HUS100161", "FACTURA.pdf"))
        assert sum(p.startswith("NOTA CREDITO") for p in paginas) == 1
        usos = {f["archivo"]: f["uso"] for f in paq.inventario()["HUS100161"]["fuentes"]}
        assert "no se repite" in usos["265386.pdf"]

    def test_la_nota_suelta_de_otra_factura_sin_folio_que_la_traiga_deja_pendiente(self, paq):
        carpeta = con_sueltos(paq, "HUS100162")
        folio_factura_del_gestor(
            carpeta / f"{NIT}_HUS100162_FACTURA.pdf", "HUS100162", "", con_nota=False
        )
        _pdf(carpeta / "265326.pdf", [hoja_nota("HUS300003")])
        paq.correr("--aplicar")
        fila = paq.control()["HUS100162"]
        assert fila["Estado final"] == "PENDIENTE"
        assert (
            "265326.pdf nombra otra factura (HUS300003)"
            in fila["Motivo por el que quedó pendiente"]
        )

    def test_la_nota_suelta_que_no_es_la_del_folio_se_avisa_y_no_entra(self, paq):
        carpeta = con_sueltos(paq, "HUS100163", "OSCAR")
        folio_factura_del_gestor(carpeta / f"{NIT}_HUS100163_FACTURA.pdf", "HUS100163", "HUS300004")
        _pdf(carpeta / "CRRPNota.pdf", [hoja_nota("HUS300005", "265999")])
        paq.correr("--aplicar")
        fila = paq.control()["HUS100163"]
        assert fila["Estado final"] == "COMPLETO"
        assert "CRRPNota.pdf es una nota crédito de la HUS300005" in fila["Observaciones"]
        paginas = " ".join(textos(paq.final("OSCAR", "HUS100163", "FACTURA.pdf")))
        assert "HUS300004" in paginas and "HUS300005" not in paginas

    def test_la_nota_del_folio_que_nombra_una_hermana_del_paquete_frena(self, paq):
        carpeta = con_sueltos(paq, "HUS100164")
        con_sueltos(paq, "HUS100165", "OSCAR")
        folio_factura_del_gestor(carpeta / f"{NIT}_HUS100164_FACTURA.pdf", "HUS100164", "HUS100165")
        paq.correr("--aplicar")
        fila = paq.control()["HUS100164"]
        assert fila["Estado final"] == "PENDIENTE"
        assert (
            "nombra otra factura de este paquete (HUS100165)"
            in fila["Motivo por el que quedó pendiente"]
        )
        assert paq.control()["HUS100165"]["Estado final"] == "COMPLETO"

    def test_la_factura_que_trae_hojas_de_una_hermana_queda_pendiente(self, paq):
        """La HUS461890 de verdad traía la representación gráfica de la HUS461980."""
        con_sueltos(paq, "HUS100166")
        con_sueltos(paq, "HUS100167", "OSCAR")
        _pdf(
            paq.facturas / f"{NIT}_HUS100166_FACTURA.pdf",
            [
                hoja_factura("HUS100166", cufe_de("HUS100166")),
                hoja_dian("HUS100167", cufe_de("HUS100167")),
            ],
        )
        paq.correr("--aplicar")
        fila = paq.control()["HUS100166"]
        assert fila["Estado final"] == "PENDIENTE"
        motivo = fila["Motivo por el que quedó pendiente"]
        assert (
            "trae en la(s) página(s) 2 hojas de otra factura de este paquete (HUS100167)" in motivo
        )
        assert not list((paq.salida / "CAROLINA").rglob("*FACTURA.pdf"))
        assert paq.final("CAROLINA", "HUS100166", "EPICRIS.pdf").exists()

    def test_los_renglones_que_escribieron_los_gestores_van_a_su_renglon(self, paq):
        paq.origen("HUS100168")
        carpeta = paq.carpeta("OSCAR", "HUS100168")
        folio_del_gestor(
            carpeta / f"{NIT}_HUS100168_EPICRIS.pdf",
            [["2 ORDEN MEDICA", 2], ["3 INTERCONSULTAS", 3], ["4 AYUDA DIAGNOSTICO", 4]],
            hojas("orden", 1) + hojas("interconsulta", 1) + hojas("examen", 2),
        )
        paq.correr("--aplicar")
        fila = paq.control()["HUS100168"]
        assert fila["Estado final"] == "COMPLETO"
        assert "no se reconoció" not in fila["Observaciones"]
        datos = ex.mirar_pdf(paq.final("OSCAR", "HUS100168", "EPICRIS.pdf"))
        assert [t for t, _n in datos.portada] == [
            "1.HISTORIA CLINICA - EVOLUCIONES",
            "2.HISTORIA CLINICA",
            "3.AYUDAS DIAGNOSTICAS",
        ]


class TestLaFacturaDelProveedor:
    """`…_FACOSTE.pdf` y `…_FACOSTE.xml`: la factura del proveedor del material de
    osteosíntesis. En la corrida de verdad el PDF se metió dentro del folio de la
    factura, o dejó la factura pendiente por nombrar otro número."""

    def _con_facoste(self, paq: PaqueteDePrueba, factura: str, donde: Path) -> tuple[Path, Path]:
        xml_dian(paq.facturas / f"{NIT}_{factura}_FACTURA.xml", factura)
        pdf = _pdf(
            donde / f"{NIT}_{factura}_FACOSTE.pdf",
            ["Representación Gráfica de la factura PR5512 del proveedor - orden HUS2014669 " * 2],
        )
        del_xml = xml_dian(donde / f"{NIT}_{factura}_FACOSTE.xml", "PR5512", emisor=PROVEEDOR)
        return pdf, del_xml

    @pytest.mark.parametrize("en_facturas", [False, True])
    def test_el_facoste_se_copia_tal_cual_y_no_entra_a_ningun_folio(self, paq, en_facturas):
        carpeta = con_sueltos(paq, "HUS100170")
        pdf, del_xml = self._con_facoste(paq, "HUS100170", paq.facturas if en_facturas else carpeta)
        paq.cuadre()
        antes = paq.huella()
        paq.correr("--aplicar")
        assert paq.huella() == antes
        fila = paq.control()["HUS100170"]
        assert fila["Estado final"] == "COMPLETO"
        assert fila["Resultado de la validación"] == "OK"
        assert "lleva la factura del proveedor, copiada tal cual" in fila["Observaciones"]
        assert "PR5512, de PROVEEDOR DE MENTIRAS" in fila["Observaciones"]
        final = paq.salida / "CAROLINA" / "HUS100170"
        assert (final / pdf.name).read_bytes() == pdf.read_bytes()
        assert (final / del_xml.name).read_bytes() == del_xml.read_bytes()
        assert sorted(a.name for a in final.iterdir()) == sorted(
            [
                f"{NIT}_HUS100170_EPICRIS.pdf",
                f"{NIT}_HUS100170_FACOSTE.pdf",
                f"{NIT}_HUS100170_FACOSTE.xml",
                f"{NIT}_HUS100170_FACTURA.pdf",
                f"{NIT}_HUS100170_FACTURA.xml",
            ]
        )
        for folio in ("EPICRIS.pdf", "FACTURA.pdf"):
            assert "PR5512" not in " ".join(textos(paq.final("CAROLINA", "HUS100170", folio)))

    def test_al_volver_a_correr_el_facoste_ya_esta_y_no_se_arma_de_nuevo(self, paq, caplog):
        carpeta = con_sueltos(paq, "HUS100171")
        self._con_facoste(paq, "HUS100171", carpeta)
        paq.correr("--aplicar")
        caplog.clear()
        with caplog.at_level("INFO"):
            paq.correr("--aplicar")
        assert "ya estaba armada: se comprobó de nuevo" in caplog.text


class TestLasPaginasQueNoSeDejabanCopiarIgual:
    def test_un_pdf_largo_con_un_grupo_por_pagina_queda_igual_entero(self, tmp_path):
        """En la HUS465872 de verdad fallaron 36 páginas salteadas de una historia
        de 550: el tope de objetos era de todo el archivo y se acababa a la mitad."""
        origen = fitz.open()
        for n in range(130):
            pagina = origen.new_page()
            pagina.insert_text((60, 80), f"HISTORIA CLINICA hoja {n} del paciente de mentiras " * 2)
            if n % 2 == 0:
                suyo = origen.get_new_xref()
                origen.update_object(suyo, "<</Type/Group/S/Transparency/CS/DeviceRGB>>")
                origen.xref_set_key(pagina.xref, "Group", f"{suyo} 0 R")
        origen.save(tmp_path / "larga.pdf")
        destino = fitz.open()
        destino.insert_pdf(origen)
        ex.copiar_grupos(origen, destino, 0, 129, 0, {})
        destino.save(tmp_path / "copia.pdf", garbage=3, deflate=True)
        destino.close()
        origen.close()
        assert (
            ex.mirar_pdf(tmp_path / "copia.pdf").huellas
            == ex.mirar_pdf(tmp_path / "larga.pdf").huellas
        )

    @staticmethod
    def _con_notas_agrupadas(ruta: Path, paginas: list[str]) -> Path:
        """Una nota pegada a otra (una respuesta, un recuadro agrupado): la librería
        no la copia, y la página queda sin ella."""
        doc = fitz.open()
        for texto in paginas:
            pagina = doc.new_page()
            y = 72
            for linea in texto.split("\n"):
                pagina.insert_text((60, y), linea, fontsize=7)
                y += 12
            una = pagina.add_freetext_annot(fitz.Rect(320, 120, 560, 180), "revisado", fontsize=12)
            otra = pagina.add_rect_annot(fitz.Rect(320, 200, 560, 260))
            doc.xref_set_key(otra.xref, "IRT", f"{una.xref} 0 R")
            doc.xref_set_key(otra.xref, "RT", "/Group")
        ruta.parent.mkdir(parents=True, exist_ok=True)
        doc.save(ruta)
        doc.close()
        return ruta

    def test_la_pagina_con_notas_agrupadas_queda_igual_al_segundo_intento(self, paq):
        carpeta = con_sueltos(paq, "HUS100180")
        original = self._con_notas_agrupadas(carpeta / "3 AYUDAS DIAGNOSTICAS.pdf", hojas("lab", 2))
        antes = paq.huella()
        paq.correr("--aplicar")
        assert paq.huella() == antes
        fila = paq.control()["HUS100180"]
        assert fila["Estado final"] == "COMPLETO"
        assert (
            "2 página(s) de 3 AYUDAS DIAGNOSTICAS.pdf traían notas o campos"
            in fila["Observaciones"]
        )
        final = ex.mirar_pdf(paq.final("CAROLINA", "HUS100180", "EPICRIS.pdf"))
        assert final.huellas[6:8] == ex.mirar_pdf(original).huellas

    def test_si_tampoco_asi_queda_igual_el_motivo_dice_que_trae_la_pagina(self, paq, monkeypatch):
        con_sueltos(paq, "HUS100181")
        cufe = cufe_de("HUS100181")
        con_transparencias(
            paq.facturas / f"{NIT}_HUS100181_FACTURA.pdf",
            [hoja_factura("HUS100181", cufe), hoja_dian("HUS100181", cufe)],
        )
        monkeypatch.setattr(ex, "copiar_grupos", lambda *a, **k: None)
        paq.correr("--aplicar")
        motivo = paq.control()["HUS100181"]["Motivo por el que quedó pendiente"]
        assert "no son las de los originales" in motivo
        assert f"[la página 1 de {NIT}_HUS100181_FACTURA.pdf trae anotaciones: ninguna" in motivo
        assert "grupo: sí" in motivo
        assert not list(paq.salida.rglob("*FACTURA.pdf"))


class TestDejarLosFinalesEnLaCarpetaDelGestor:
    """«necesito que los cambios queden aca» (Yesid, 17-11-2026, con la ruta de
    `4. SOPORTES`). Con `--publicar` los finales de cada factura completa quedan
    en su carpeta, y lo que reemplazan se guarda al lado: no se borra nada."""

    def _carpeta_ok(self, paq: PaqueteDePrueba, factura: str) -> Path:
        paq.origen(factura)
        carpeta = paq.carpeta("CAROLINA", f"{factura}-OK")
        folio_del_gestor(
            carpeta / f"{NIT}_{factura}_EPICRIS.pdf",
            [["2 HISTORIA CLINICA", 2], ["6 OTROS", 6]],
            hojas("historia", 4) + hojas("otros", 2),
        )
        folio_factura_del_gestor(carpeta / f"{NIT}_{factura}_FACTURA.pdf", factura, "HUS300010")
        xml(carpeta / f"{NIT}_{factura}_FACTURA.xml", factura, cufe=cufe_de(factura))
        soporte(carpeta / f"{factura}_DX 1.pdf", "examen nuevo", 1)
        (carpeta / "apuntes.txt").write_text("llamar al gestor", "utf-8")
        return carpeta

    @staticmethod
    def _anterior(paq: PaqueteDePrueba) -> Path:
        return ex.carpeta_de_lo_anterior(paq.soportes)

    def test_los_finales_quedan_en_la_carpeta_y_lo_reemplazado_se_guarda(self, paq):
        carpeta = self._carpeta_ok(paq, "HUS100190")
        de_antes = {a.name: a.read_bytes() for a in carpeta.iterdir()}
        assert paq.correr("--aplicar", "--publicar") == 0
        fila = paq.control()["HUS100190"]
        assert fila["Estado final"] == "COMPLETO"
        assert fila["¿Quedó en la carpeta del gestor?"] == "SÍ"
        for tipo in ("EPICRIS.pdf", "FACTURA.pdf", "FACTURA.xml"):
            nombre = f"{NIT}_HUS100190_{tipo}"
            assert (carpeta / nombre).read_bytes() == paq.final(
                "CAROLINA", "HUS100190", tipo
            ).read_bytes()
        # El folio nuevo abre con la portada nueva; el del gestor quedó guardado, igual.
        assert ex.mirar_pdf(carpeta / f"{NIT}_HUS100190_EPICRIS.pdf").portada[0][0].startswith("1.")
        guardado = self._anterior(paq) / "CAROLINA" / "HUS100190-OK"
        assert sorted(a.name for a in guardado.iterdir()) == [
            f"{NIT}_HUS100190_EPICRIS.pdf",
            f"{NIT}_HUS100190_FACTURA.pdf",
        ]
        for archivo in guardado.iterdir():
            assert archivo.read_bytes() == de_antes[archivo.name]
        # Lo demás de la carpeta no se tocó, y no quedó nada a medias.
        for nombre in (f"{NIT}_HUS100190_FACTURA.xml", "HUS100190_DX 1.pdf", "apuntes.txt"):
            assert (carpeta / nombre).read_bytes() == de_antes[nombre]
        assert sorted(a.name for a in carpeta.iterdir()) == sorted(de_antes)
        assert "se guardaron" not in fila["Observaciones"] or "ANTERIOR" in fila["Observaciones"]

    def test_al_correr_otra_vez_no_se_mueve_nada_y_la_factura_ya_esta_completa(self, paq):
        carpeta = self._carpeta_ok(paq, "HUS100191")
        paq.correr("--aplicar", "--publicar")
        despues = paq.huella()
        guardado = self._anterior(paq)
        de_lo_guardado = sorted(str(a.relative_to(guardado)) for a in guardado.rglob("*"))
        assert paq.correr("--aplicar", "--publicar") == 0
        assert paq.huella() == despues
        assert sorted(str(a.relative_to(guardado)) for a in guardado.rglob("*")) == de_lo_guardado
        fila = paq.control()["HUS100191"]
        assert fila["Estado inicial"] == ex.ESTADO_COMPLETO
        assert fila["Estado final"] == "COMPLETO"
        assert fila["¿Quedó en la carpeta del gestor?"] == "SÍ"
        assert not list(carpeta.glob("*" + ex.SUFIJO_PUBLICANDO))

    def test_el_folio_pendiente_no_se_publica_y_el_otro_si(self, paq):
        """Una imagen suelta frena el folio de los soportes; el de la factura sale."""
        carpeta = self._carpeta_ok(paq, "HUS100192")
        (carpeta / "foto.jpg").write_bytes(b"una imagen que deja pendiente el folio de soportes")
        de_antes = {a.name: a.read_bytes() for a in carpeta.iterdir()}
        paq.correr("--aplicar", "--publicar")
        fila = paq.control()["HUS100192"]
        assert fila["Estado final"] == "PENDIENTE"
        assert fila["¿Quedó en la carpeta del gestor?"] == "SOLO LA FACTURA"
        epicris, factura = f"{NIT}_HUS100192_EPICRIS.pdf", f"{NIT}_HUS100192_FACTURA.pdf"
        assert (carpeta / epicris).read_bytes() == de_antes[epicris]  # sigue el del gestor
        nueva = paq.final("CAROLINA", "HUS100192", "FACTURA.pdf").read_bytes()
        assert (carpeta / factura).read_bytes() == nueva
        guardado = self._anterior(paq) / "CAROLINA" / "HUS100192-OK"
        assert [a.name for a in guardado.iterdir()] == [factura]
        assert (guardado / factura).read_bytes() == de_antes[factura]

    def test_la_factura_que_no_tiene_nada_armado_no_se_publica(self, paq):
        carpeta = self._carpeta_ok(paq, "HUS100198")
        (carpeta / "foto.jpg").write_bytes(b"una imagen")
        (paq.facturas / f"{NIT}_HUS100198_FACTURA.xml").unlink()
        (carpeta / f"{NIT}_HUS100198_FACTURA.xml").unlink()
        antes = paq.huella()
        paq.correr("--aplicar", "--publicar")
        assert paq.control()["HUS100198"]["¿Quedó en la carpeta del gestor?"] == "NO"
        assert paq.huella() == antes
        assert not self._anterior(paq).exists()

    def test_sin_publicar_la_carpeta_del_gestor_no_se_toca(self, paq):
        self._carpeta_ok(paq, "HUS100193")
        antes = paq.huella()
        paq.correr("--aplicar")
        assert paq.huella() == antes
        assert paq.control()["HUS100193"]["¿Quedó en la carpeta del gestor?"] == "NO"

    def test_publicar_pide_aplicar(self, paq):
        self._carpeta_ok(paq, "HUS100194")
        antes = paq.huella()
        assert paq.correr("--publicar") == 2
        assert paq.huella() == antes

    def test_con_el_piloto_solo_se_publican_las_del_piloto(self, paq):
        una = self._carpeta_ok(paq, "HUS100195")
        otra = self._carpeta_ok(paq, "HUS100196")
        paq.correr("--aplicar", "--publicar", "--solo", "HUS100195")
        assert ex.mirar_pdf(una / f"{NIT}_HUS100195_EPICRIS.pdf").portada[0][0].startswith("1.")
        assert ex.mirar_pdf(otra / f"{NIT}_HUS100196_EPICRIS.pdf").portada[0][0].startswith("2 ")

    def test_lo_guardado_nunca_se_pisa(self, tmp_path):
        libre = tmp_path / "a" / "folio.pdf"
        assert ex._sin_pisar(libre) == libre
        libre.parent.mkdir()
        libre.write_text("el primero que se guardó", "utf-8")
        assert ex._sin_pisar(libre).name == "folio (2).pdf"
        (libre.parent / "folio (2).pdf").write_text("el segundo", "utf-8")
        assert ex._sin_pisar(libre).name == "folio (3).pdf"

    def test_si_el_archivo_del_gestor_esta_abierto_no_se_pierde_nada(self, paq, monkeypatch):
        carpeta = self._carpeta_ok(paq, "HUS100197")
        de_antes = {a.name: a.read_bytes() for a in carpeta.iterdir()}
        de_verdad = ex.os.rename

        def ocupado(origen, destino):
            if str(origen).endswith("_EPICRIS.pdf"):
                raise PermissionError(13, "El proceso no tiene acceso al archivo")
            return de_verdad(origen, destino)

        monkeypatch.setattr(ex.os, "rename", ocupado)
        monkeypatch.setattr(ex.time, "sleep", lambda _s: None)
        paq.correr("--aplicar", "--publicar")
        fila = paq.control()["HUS100197"]
        assert fila["¿Quedó en la carpeta del gestor?"] == "NO"
        assert "no se pudieron dejar sus finales" in fila["Observaciones"]
        # El folio del gestor sigue en su sitio, entero, y no quedó nada a medias.
        assert (carpeta / f"{NIT}_HUS100197_EPICRIS.pdf").read_bytes() == de_antes[
            f"{NIT}_HUS100197_EPICRIS.pdf"
        ]
        assert not list(carpeta.glob("*" + ex.SUFIJO_PUBLICANDO))


# ─── Lo que faltaba después de publicar las 33 (17-11-2026) ──────────────────


class TestLaPaginaPorLoQueEs:
    """Cuatro facturas del 31112 no pasaban porque el dibujo con que se compara una
    página no salía idéntico, aunque la página fuera la misma. Cuando el dibujo no
    coincide, se compara lo que la página ES: pieza por pieza."""

    def test_una_pagina_bien_copiada_tiene_las_mismas_piezas(self, tmp_path):
        original = con_transparencias(tmp_path / "o.pdf", hojas("lab", 3))
        plan = ex.Plan("ARMAR", piezas=[ex.Pieza(original, 1, 3, "X")])
        ex.armar_pdf(plan, tmp_path / "copia.pdf", "prueba", ex.Zona(tmp_path))
        uno, otro = fitz.open(original), fitz.open(tmp_path / "copia.pdf")
        for n in range(3):
            assert ex.partes_de_la_pagina(uno, n, {}) == ex.partes_de_la_pagina(otro, n, {})
        # Y dos páginas distintas no las tienen.
        assert ex.partes_de_la_pagina(uno, 0, {}) != ex.partes_de_la_pagina(uno, 1, {})
        uno.close()
        otro.close()

    def test_si_el_dibujo_no_sale_identico_pero_la_pagina_es_la_misma_pasa(self, paq, monkeypatch):
        """Lo que pasaba en el PC con las hojas que traen firmas: se ve «apenas
        distinto» sin que la página haya cambiado."""
        carpeta = con_sueltos(paq, "HUS100200")
        soporte(carpeta / "3 AYUDAS DIAGNOSTICAS.pdf", "examen", 3)
        de_verdad = ex._huella

        def con_ruido(pagina, texto):
            huella, de_texto = de_verdad(pagina, texto)
            armado = ex.MARCA_FOLIO in ((pagina.parent.metadata or {}).get("producer") or "")
            if armado and "examen - hoja 2 de 3" in texto:
                return "p" + "0" * 32, de_texto  # el dibujo de control salió distinto
            return huella, de_texto

        monkeypatch.setattr(ex, "_huella", con_ruido)
        paq.correr("--aplicar")
        fila = paq.control()["HUS100200"]
        assert fila["Estado final"] == "COMPLETO"
        assert (
            "1 página(s) de 3 AYUDAS DIAGNOSTICAS.pdf se comprobaron pieza por pieza"
            in fila["Observaciones"]
        )

    def test_la_pagina_comprobada_pieza_por_pieza_no_hace_repetir_el_soporte(
        self, paq, monkeypatch
    ):
        """El defecto que se encontró antes de entregar. Publicado el folio, a la
        corrida siguiente el soporte suelto parecía no estar adentro —por esa
        sola página— y volvía a entrar: la historia clínica quedaba dos veces."""
        carpeta = con_sueltos(paq, "HUS100202")
        de_verdad = ex._huella

        def con_ruido(pagina, texto):
            huella, de_texto = de_verdad(pagina, texto)
            armado = ex.MARCA_FOLIO in ((pagina.parent.metadata or {}).get("producer") or "")
            if armado and "historia - hoja 2 de 5" in texto:
                return "p" + "0" * 32, de_texto
            return huella, de_texto

        monkeypatch.setattr(ex, "_huella", con_ruido)
        paq.correr("--aplicar", "--publicar")
        folio = carpeta / f"{NIT}_HUS100202_EPICRIS.pdf"
        como_quedo = folio.read_bytes()
        assert ex.mirar_pdf(folio).paginas == 8  # la portada, 5 de historia y 2 de otros

        paq.correr("--aplicar", "--publicar")  # los soportes sueltos siguen en la carpeta
        fila = paq.control()["HUS100202"]
        assert fila["Estado inicial"] == ex.ESTADO_COMPLETO
        assert fila["Estado final"] == "COMPLETO"
        assert folio.read_bytes() == como_quedo
        assert "no venían en él" not in (fila["Observaciones"] or "")

    def test_un_soporte_nuevo_que_dice_lo_mismo_pero_no_es_el_mismo_si_entra(self, paq):
        """Pieza por pieza no es «dice lo mismo»: dos hojas con el mismo texto y
        distinto dibujo (un formato llenado a mano) siguen siendo dos hojas."""
        carpeta = con_sueltos(paq, "HUS100203")
        paq.correr("--aplicar", "--publicar")
        folio = carpeta / f"{NIT}_HUS100203_EPICRIS.pdf"
        assert ex.mirar_pdf(folio).paginas == 8
        # Llega después un soporte que dice lo mismo que una hoja del folio, con una firma.
        doc = fitz.open(carpeta / "6 OTROS.pdf")
        nuevo = fitz.open()
        nuevo.insert_pdf(doc, from_page=0, to_page=0)
        nuevo[0].draw_line((60, 400), (300, 430), color=(0, 0, 1), width=2)
        nuevo.save(carpeta / "7 OTROS FIRMADO.pdf")
        nuevo.close()
        doc.close()
        paq.correr("--aplicar", "--publicar")
        assert ex.mirar_pdf(folio).paginas == 9
        assert "7 OTROS FIRMADO.pdf" in paq.control()["HUS100203"]["Observaciones"]

    def test_si_ademas_la_pagina_cambio_no_pasa_y_dice_que_le_cambia(self, paq, monkeypatch):
        con_sueltos(paq, "HUS100201")
        cufe = cufe_de("HUS100201")
        con_transparencias(
            paq.facturas / f"{NIT}_HUS100201_FACTURA.pdf",
            [hoja_factura("HUS100201", cufe), hoja_dian("HUS100201", cufe)],
        )
        monkeypatch.setattr(ex, "copiar_grupos", lambda *a, **k: None)
        paq.correr("--aplicar")
        motivo = paq.control()["HUS100201"]["Motivo por el que quedó pendiente"]
        assert "[cambia su grupo de transparencia]" in motivo

    def test_un_archivo_con_capas_no_se_da_por_bueno_por_sus_piezas(self, tmp_path):
        """Al copiar una página, una capa apagada queda a la vista."""
        doc = fitz.open()
        pagina = doc.new_page()
        pagina.insert_text((60, 72), "una hoja con una capa apagada " * 3)
        pagina.insert_text((60, 300), "NO SE VE", fontsize=20, oc=doc.add_ocg("oculta", on=False))
        doc.save(tmp_path / "capas.pdf")
        doc.close()
        plan = ex.Plan("ARMAR", piezas=[ex.Pieza(tmp_path / "capas.pdf", 1, 1, "X")])
        ex.armar_pdf(plan, tmp_path / "copia.pdf", "prueba", ex.Zona(tmp_path))
        malas = [(0, tmp_path / "capas.pdf", 1, True)]
        assert ex.las_mismas_por_contenido(tmp_path / "copia.pdf", malas) == (
            set(),
            "el archivo tiene capas",
        )


class TestCadaFolioPorSuLado:
    """Yesid abrió dos carpetas que seguían con la portada vieja: sus facturas
    estaban pendientes por algo del folio de la factura, y por eso tampoco se les
    había armado el de los soportes."""

    def test_si_falla_el_de_la_factura_el_de_los_soportes_se_arma_y_se_publica(self, paq):
        paq.origen("HUS100210")
        carpeta = paq.carpeta("CAROLINA", "HUS100210-OK")
        del_gestor = folio_del_gestor(
            carpeta / f"{NIT}_HUS100210_EPICRIS.pdf",
            [["2 HISTORIA CLINICA", 2], ["6 OTROS", 6]],
            hojas("historia", 4) + hojas("otros", 2),
        )
        vieja = folio_factura_del_gestor(
            carpeta / f"{NIT}_HUS100210_FACTURA.pdf", "HUS100210", "", con_nota=False
        )
        como_estaba = vieja.read_bytes()
        _pdf(carpeta / "265326.pdf", [hoja_nota("HUS300020")])  # frena el folio de la factura
        paq.correr("--aplicar", "--publicar")
        fila = paq.control()["HUS100210"]
        assert fila["Estado final"] == "PENDIENTE"
        assert fila["Resultado de la validación"] == "ARMADO SOLO LOS SOPORTES"
        assert fila["¿Quedó en la carpeta del gestor?"] == "SOLO LOS SOPORTES"
        assert ex.mirar_pdf(del_gestor).portada[0][0].startswith("1.")  # ya tiene la nueva
        assert vieja.read_bytes() == como_estaba  # el de la factura sigue como lo dejó el gestor
        hoja = openpyxl.load_workbook(paq.salida / ex.NOMBRE_CONTROL)["RESUMEN"]
        cuentas = {fila[0]: fila[1] for fila in hoja.iter_rows(values_only=True)}
        assert cuentas["    de esas, con un folio ya armado (el otro es el pendiente)"] == 1

    def test_la_pantalla_dice_cual_folio_quedo_y_cual_no(self, paq, caplog):
        carpeta = con_sueltos(paq, "HUS100211")
        _pdf(carpeta / "265326.pdf", [hoja_nota("HUS300021")])
        with caplog.at_level("INFO"):
            paq.correr("--aplicar")
        assert (
            "se armó solo el folio de los soportes (8 págs.): el de la factura quedó" in caplog.text
        )


class TestDejarLaCarpetaLimpia:
    """«cuando ya quede todo okay dejar todo limpio y solo dejar los archivos que
    pedi y eliminar el resto» (Yesid, 17-11-2026). Lo demás no se borra: pasa a la
    carpeta de lo anterior, y él la elimina cuando dé todo por bueno."""

    def _carpeta(self, paq: PaqueteDePrueba, factura: str) -> Path:
        carpeta = con_sueltos(paq, factura)
        folio_factura_del_gestor(carpeta / f"{NIT}_{factura}_FACTURA.pdf", factura, "HUS300030")
        xml(carpeta / f"{NIT}_{factura}_FACTURA.xml", factura, cufe=cufe_de(factura))
        _pdf(carpeta / "265386.pdf", [hoja_nota("HUS300030") + "\n(suelta)"])
        (carpeta / "sub").mkdir()
        soporte(carpeta / "sub" / "4 MEDICAMENTOS.pdf", "medicamentos", 1)
        (carpeta / "apuntes.txt").write_text("llamar al gestor", "utf-8")
        return carpeta

    def test_en_la_carpeta_quedan_solo_los_finales_y_lo_demas_se_guarda(self, paq):
        carpeta = self._carpeta(paq, "HUS100220")
        de_antes = {
            str(a.relative_to(carpeta)): a.read_bytes() for a in carpeta.rglob("*") if a.is_file()
        }
        assert paq.correr("--aplicar", "--publicar", "--limpiar") == 0
        fila = paq.control()["HUS100220"]
        assert fila["Estado final"] == "COMPLETO"
        assert sorted(a.name for a in carpeta.iterdir()) == [
            f"{NIT}_HUS100220_EPICRIS.pdf",
            f"{NIT}_HUS100220_FACTURA.pdf",
            f"{NIT}_HUS100220_FACTURA.xml",
        ]
        guardado = ex.carpeta_de_lo_anterior(paq.soportes) / "CAROLINA" / "HUS100220"
        de_ahora = {
            str(a.relative_to(guardado)): a.read_bytes() for a in guardado.rglob("*") if a.is_file()
        }
        # Todo lo que había sigue existiendo, idéntico, salvo el XML (que es el mismo final).
        del de_antes[f"{NIT}_HUS100220_FACTURA.xml"]
        assert de_ahora == de_antes
        assert fila["Archivos sacados de su carpeta"] == 5
        hoja = openpyxl.load_workbook(paq.salida / ex.NOMBRE_CONTROL)["LIMPIEZA"]
        sacados = {f[2] for f in list(hoja.iter_rows(values_only=True))[1:]}
        assert sacados == {
            "2 HISTORIA CLINICA.pdf",
            "6 OTROS.pdf",
            "265386.pdf",
            "4 MEDICAMENTOS.pdf",
            "apuntes.txt",
        }

    def test_al_correr_otra_vez_la_carpeta_limpia_sigue_completa_y_no_se_mueve_nada(self, paq):
        carpeta = self._carpeta(paq, "HUS100221")
        paq.correr("--aplicar", "--publicar", "--limpiar")
        despues = paq.huella()
        assert paq.correr("--aplicar", "--publicar", "--limpiar") == 0
        assert paq.huella() == despues
        fila = paq.control()["HUS100221"]
        assert fila["Estado inicial"] == ex.ESTADO_COMPLETO
        assert fila["Estado final"] == "COMPLETO"
        assert len(list(carpeta.iterdir())) == 3

    def test_la_factura_pendiente_no_se_limpia(self, paq):
        carpeta = self._carpeta(paq, "HUS100222")
        (carpeta / "foto.jpg").write_bytes(b"una imagen: el folio de los soportes queda pendiente")
        paq.correr("--aplicar", "--publicar", "--limpiar")
        fila = paq.control()["HUS100222"]
        assert fila["Estado final"] == "PENDIENTE"
        assert fila["Archivos sacados de su carpeta"] in ("", None)
        assert (carpeta / "2 HISTORIA CLINICA.pdf").exists() and (carpeta / "foto.jpg").exists()

    def test_sin_limpiar_los_soportes_sueltos_siguen_en_la_carpeta(self, paq):
        carpeta = self._carpeta(paq, "HUS100223")
        paq.correr("--aplicar", "--publicar")
        assert (carpeta / "2 HISTORIA CLINICA.pdf").exists()
        assert (carpeta / "sub" / "4 MEDICAMENTOS.pdf").exists()

    def test_limpiar_pide_publicar(self, paq):
        self._carpeta(paq, "HUS100224")
        antes = paq.huella()
        assert paq.correr("--aplicar", "--limpiar") == 2
        assert paq.huella() == antes

    def test_con_la_carpeta_de_otra_factura_adentro_no_se_toca_nada(self, paq):
        """La factura queda pendiente, y una pendiente no se publica ni se limpia."""
        carpeta = self._carpeta(paq, "HUS100225")
        ajena = carpeta / "HUS100226"
        ajena.mkdir()
        soporte(ajena / "HC.pdf", "de la otra", 2)
        paq.origen("HUS100226")
        antes = paq.huella()
        paq.correr("--aplicar", "--publicar", "--limpiar")
        assert paq.control()["HUS100225"]["Estado final"] == "PENDIENTE"
        assert paq.huella() == antes
        assert not ex.carpeta_de_lo_anterior(paq.soportes).exists()

    def test_lo_que_ya_estaba_publicado_se_limpia_en_la_corrida_siguiente(self, paq):
        """Lo de las 33 del paquete 31112: se publicaron sin limpiar, y la limpieza
        llegó después. La carpeta «…-OK» traía el folio del gestor con la portada
        vieja y, al lado, los mismos soportes sueltos."""
        factura = "HUS100227"
        paq.origen(factura)
        carpeta = paq.carpeta("CAROLINA", f"{factura}-OK")
        soporte(carpeta / "2 HISTORIA CLINICA.pdf", "historia", 5)
        soporte(carpeta / "6 OTROS.pdf", "otros", 2)
        folio_del_gestor(
            carpeta / f"{NIT}_{factura}_EPICRIS.pdf",
            [["2 HISTORIA CLINICA", 2], ["6 OTROS", 7]],
            hojas("historia", 5) + hojas("otros", 2),
        )
        folio_factura_del_gestor(carpeta / f"{NIT}_{factura}_FACTURA.pdf", factura, "HUS300030")
        xml(carpeta / f"{NIT}_{factura}_FACTURA.xml", factura, cufe=cufe_de(factura))
        los_del_gestor = {
            a.name: a.read_bytes() for a in carpeta.iterdir() if a.name.startswith(NIT)
        }

        assert paq.correr("--aplicar", "--publicar") == 0  # como se corrió ese día
        assert (carpeta / "2 HISTORIA CLINICA.pdf").exists()
        publicados = {a.name: a.read_bytes() for a in carpeta.iterdir() if a.name.startswith(NIT)}
        assert ex.mirar_pdf(carpeta / f"{NIT}_{factura}_EPICRIS.pdf").portada[0][0].startswith("1.")

        assert paq.correr("--aplicar", "--publicar", "--limpiar") == 0  # la corrida de la limpieza
        fila = paq.control()[factura]
        assert fila["Estado final"] == "COMPLETO"
        assert fila["Archivos sacados de su carpeta"] == 2
        # En la carpeta quedan los tres finales, los mismos que ya estaban publicados.
        assert {a.name: a.read_bytes() for a in carpeta.iterdir()} == publicados
        # Y en lo anterior, todo lo del gestor: sus dos folios y sus dos soportes sueltos.
        guardado = ex.carpeta_de_lo_anterior(paq.soportes) / "CAROLINA" / f"{factura}-OK"
        assert sorted(a.name for a in guardado.iterdir()) == [
            "2 HISTORIA CLINICA.pdf",
            "6 OTROS.pdf",
            f"{NIT}_{factura}_EPICRIS.pdf",
            f"{NIT}_{factura}_FACTURA.pdf",
        ]
        for nombre in (f"{NIT}_{factura}_EPICRIS.pdf", f"{NIT}_{factura}_FACTURA.pdf"):
            assert (guardado / nombre).read_bytes() == los_del_gestor[nombre]

    def test_el_leeme_y_las_cuentas_dicen_lo_que_se_hizo_en_el_servidor(self, paq):
        """El papel que queda no puede decir «no se movió nada» si se movió."""
        self._carpeta(paq, "HUS100229")
        con_sueltos(paq, "HUS100230", "OSCAR")
        paq.correr("--aplicar")
        leeme = (paq.salida / ex.NOMBRE_LEEME).read_text(encoding="utf-8")
        assert "solo se leyeron: no se movió, renombró ni cambió" in leeme
        assert "LO QUE SE HIZO EN EL SERVIDOR" not in leeme

        paq.correr("--aplicar", "--publicar", "--limpiar")
        leeme = (paq.salida / ex.NOMBRE_LEEME).read_text(encoding="utf-8")
        assert "solo se leyeron" not in leeme
        assert "LO QUE SE HIZO EN EL SERVIDOR (la corrida llevó --publicar)" in leeme
        assert str(ex.carpeta_de_lo_anterior(paq.soportes)) in leeme
        assert "la hoja LIMPIEZA del control dice dónde quedó cada uno" in leeme
        hoja = openpyxl.load_workbook(paq.salida / ex.NOMBRE_CONTROL)["RESUMEN"]
        cuentas = {fila[0]: fila[1] for fila in hoja.iter_rows(values_only=True)}
        assert cuentas["Completas: armadas y comprobadas"] == 2
        assert cuentas["    de esas, con sus finales en la carpeta del gestor"] == 2
        assert cuentas["    de esas, con la carpeta limpia (solo los finales)"] == 2

    def test_si_un_final_de_la_carpeta_no_es_el_comprobado_no_se_limpia(self, paq, monkeypatch):
        """Antes de sacar algo se mira que lo que queda sea lo que se comprobó."""
        carpeta = self._carpeta(paq, "HUS100228")
        de_verdad = ex.publicar

        def publicar_y_danar(exp, soportes, anterior):
            dicho = de_verdad(exp, soportes, anterior)
            (carpeta / f"{NIT}_HUS100228_EPICRIS.pdf").write_bytes(b"%PDF-1.4 otro archivo")
            return dicho

        monkeypatch.setattr(ex, "publicar", publicar_y_danar)
        paq.correr("--aplicar", "--publicar", "--limpiar")
        fila = paq.control()["HUS100228"]
        assert fila["Archivos sacados de su carpeta"] in ("", None)
        assert "no se terminó de limpiar" in fila["Observaciones"]
        assert (carpeta / "2 HISTORIA CLINICA.pdf").exists()
        assert (carpeta / "sub" / "4 MEDICAMENTOS.pdf").exists()


class TestElFolioQueElBotYaArmoSeReconoce:
    """La HUS468465 del paquete 31112 (17-11-2026, la primera corrida de verdad
    con el folio ya publicado). Su detallado tiene tres hojas, y la última ya no
    trae la marca del detallado: el total lo cierra en la segunda. A la corrida
    siguiente el bot no reconocía como completo el folio que él mismo había
    armado: salía «le faltaba la factura o el detallado» y lo armaba otra vez."""

    @staticmethod
    def _detallado_de_tres_hojas(paq: PaqueteDePrueba, factura: str) -> Path:
        total = "604.200,00"
        return _pdf(
            paq.detallados / "DETALLADOS_PDF" / f"{factura}.pdf",
            [
                f"DETALLADO DE FACTURA {factura}\nCLIENTE ADRES\n29112 TERAPIA FISICA 19,00",
                f"39145 CONSULTA 1,00\nVALOR SUBTOTAL DE SERVICIOS PRESTADOS 2 $ {total}\n"
                f"VALOR TOTAL ORDEN DE SERVICIO $ {total}\nTOTAL:",
                "Observaciones de la cuenta\nElaboró: facturación",
            ],
        )

    def test_con_un_detallado_de_tres_hojas_sale_completo_a_la_corrida_siguiente(self, paq):
        factura = "HUS100240"
        carpeta = con_sueltos(paq, factura)
        self._detallado_de_tres_hojas(paq, factura)
        folio_factura_del_gestor(carpeta / f"{NIT}_{factura}_FACTURA.pdf", factura, "HUS300040")
        xml(carpeta / f"{NIT}_{factura}_FACTURA.xml", factura, cufe=cufe_de(factura))

        paq.correr("--aplicar", "--publicar")
        folio = carpeta / f"{NIT}_{factura}_FACTURA.pdf"
        como_quedo = folio.read_bytes()
        datos = ex.mirar_pdf(folio)
        assert datos.paginas == 6  # la factura, las 3 del detallado, la DIAN y la nota
        assert "RESTO" in datos.partes()  # la tercera hoja ya no trae la marca: es el caso
        despues = paq.huella()

        paq.correr("--aplicar", "--publicar")
        fila = paq.control()[factura]
        assert fila["Estado inicial"] == ex.ESTADO_COMPLETO
        assert fila["Estado final"] == "COMPLETO"
        assert folio.read_bytes() == como_quedo
        assert paq.huella() == despues  # no se armó ni se guardó nada otra vez


class TestLaNotaCreditoDeLaFacturaAnulada:
    """La hoja «NUEVA - ANTIU» del `ReporteGlosasReclamPJ…` de la carpeta `SOPORTES`
    del paquete dice qué factura anulada reemplaza cada factura nueva. Con ella
    se sabe de cuál tiene que ser la nota crédito del folio de la factura. Lo
    mostró el cruce del 17-11-2026 en el paquete 31112: la HUS464163 tenía su
    nota suelta y quedaba pendiente; la HUS462372 llevaba la nota de la anulada
    de otra factura; tres folios no traían nota."""

    @staticmethod
    def _hoja(paq: PaqueteDePrueba, pares: dict[str, str], carpeta: Path | None = None) -> Path:
        """El reporte como lo deja el área: primero la hoja GLOSA, después la de anuladas."""
        carpeta = carpeta or paq.raiz / "SOPORTES"
        carpeta.mkdir(parents=True, exist_ok=True)
        libro = openpyxl.Workbook()
        glosa = libro.active
        glosa.title = "GLOSA"
        glosa.append(["Número Factura", "Código Glosa", "Valor Glosa"])
        glosa.append(["HUS0000999999", "1010", 1000])
        hoja = libro.create_sheet("NUEVA - ANTIU")
        hoja.append(
            [
                "Número Factura nueva",
                "ALOR FACT",
                "ANTIGUA FACTURA ANULADA",
                "VALOR FACT",
                "DIFERENCIA ENTRE LA NUEVA FACTURA Y LA ANTIGUA FACTURA",
                "APLICAR NOTAS CREDITOS DIFERENCIAS",
            ]
        )
        for nueva, vieja in pares.items():
            hoja.append(
                [
                    nueva.replace("HUS", "HUS0000"),
                    604200,
                    vieja.replace("HUS", "HUS0000"),
                    604200,
                    0,
                ]
            )
        ruta = carpeta / "ReporteGlosasReclamPJ_PAQUETE 99999.xlsx"
        libro.save(ruta)
        return ruta

    @staticmethod
    def _carpeta(paq: PaqueteDePrueba, factura: str, vieja: str = "", nota: bool = True) -> Path:
        carpeta = con_sueltos(paq, factura)
        folio_factura_del_gestor(
            carpeta / f"{NIT}_{factura}_FACTURA.pdf", factura, vieja or "HUS300000", con_nota=nota
        )
        xml(carpeta / f"{NIT}_{factura}_FACTURA.xml", factura, cufe=cufe_de(factura))
        return carpeta

    @staticmethod
    def _notas_del_folio(ruta: Path) -> set[str]:
        """Las facturas que nombran las hojas de nota crédito del folio."""
        datos = ex.mirar_pdf(ruta)
        desde, hasta = datos.partes().get("NOTAS", (0, -1))
        return (
            {f for pagina in datos.facturas[desde - 1 : hasta] for f in pagina} if desde else set()
        )

    def test_la_hoja_se_lee_con_los_ceros_y_en_la_hoja_que_la_trae(self, paq, tmp_path):
        ruta = self._hoja(paq, {"HUS464163": "HUS258036", "HUS462372": "HUS325617"})
        assert ex.leer_anuladas(ruta) == {"HUS464163": "HUS258036", "HUS462372": "HUS325617"}
        # El reporte original del ADRES no trae esa hoja: no da nada.
        libro = openpyxl.Workbook()
        libro.active.append(["Número Factura", "Código Glosa"])
        libro.active.append(["HUS0000464163", "1010"])
        libro.save(tmp_path / "original.xlsx")
        assert ex.leer_anuladas(tmp_path / "original.xlsx") == {}

    def test_la_relacion_de_facturas_anteriores_del_31126_tambien_se_lee(self, tmp_path):
        """Paquete 31126 (20-11-2026): el área no dejó la hoja «NUEVA - ANTIU» sino
        la «RELACION FACT. ANTERIOR PAQUETE 31126.xlsx», con las columnas
        «FACT. ANTERIOR» y «NUEVA FACTURA». El bot no la reconocía y armaba los
        folios sin saber de qué factura viene cada una."""
        libro = openpyxl.Workbook()
        hoja = libro.active
        for fila in (
            [],
            ["RELACION FACTURAS PAQUETE 31126"],
            ["RADICADO OCTUBRE 15/2026"],
            ["N°", "FACT. ANTERIOR ", "V/R FACTURA", "NUEVA FACTURA", "V/R REFACTURA", "N° NC"],
            ["1", "HUS267378", "3811315", "HUS0000473958", "3811315", "160017"],
            [None, None, None, None, None, "219141"],  # otra nota de la misma factura
            ["2", None, None, "HUS0000473966", "1420000", None],  # sin factura anterior
            ["3", "HUS286915", "19575983", "HUS0000474005", "19575983", "219139"],
            ["8", "PAGO TOTAL ADRES", None, "HUS0000474043", "3197900", None],
            [None, "Etiquetas de fila", "Suma de Valor Reclamado", "Suma de Valor Aprobado"],
            [None, "HUS473958", "3811315", "0"],  # la tabla dinámica de abajo
        ):
            hoja.append(fila)
        ruta = tmp_path / "RELACION FACT. ANTERIOR PAQUETE 31126.xlsx"
        libro.save(ruta)
        assert ex.leer_anuladas(ruta) == {"HUS473958": "HUS267378", "HUS474005": "HUS286915"}

    def test_la_nota_suelta_de_su_anulada_entra_al_folio(self, paq):
        """HUS464163: sin la hoja quedaba pendiente; con ella, su nota entra."""
        carpeta = self._carpeta(paq, "HUS100300", nota=False)
        _pdf(carpeta / "265326.pdf", [hoja_nota("HUS300300", "265326")])
        paq.correr("--aplicar")
        assert paq.control()["HUS100300"]["Estado final"] == "PENDIENTE"

        self._hoja(paq, {"HUS100300": "HUS300300"})
        paq.correr("--aplicar", "--publicar", "--limpiar")
        fila = paq.control()["HUS100300"]
        assert fila["Estado final"] == "COMPLETO"
        assert (
            "265326.pdf es la nota crédito de su factura anulada (HUS300300)"
            in (fila["Observaciones"])
        )
        folio = carpeta / f"{NIT}_HUS100300_FACTURA.pdf"
        assert self._notas_del_folio(folio) == {"HUS300300"}
        assert not (carpeta / "265326.pdf").exists()  # ya está adentro: salió con la limpieza

    def test_la_nota_del_folio_que_es_de_otra_anulada_no_entra(self, paq):
        """HUS462372: su folio traía la nota de la anulada de OTRA factura."""
        carpeta = self._carpeta(paq, "HUS100310", vieja="HUS300399")
        self._hoja(paq, {"HUS100310": "HUS300310"})
        paq.correr("--aplicar", "--publicar")
        fila = paq.control()["HUS100310"]
        assert fila["Estado final"] == "COMPLETO"
        assert (
            "es de la HUS300399, y la factura anulada de esta es la HUS300310: no entró, y el "
            "folio de la factura va sin nota crédito" in fila["Observaciones"]
        )
        folio = carpeta / f"{NIT}_HUS100310_FACTURA.pdf"
        assert self._notas_del_folio(folio) == set()  # la nota ajena ya no está adentro
        guardado = ex.carpeta_de_lo_anterior(paq.soportes) / "CAROLINA" / "HUS100310"
        assert self._notas_del_folio(guardado / folio.name) == {"HUS300399"}  # no se perdió
        hoja = openpyxl.load_workbook(paq.salida / ex.NOMBRE_CONTROL)["RESUMEN"]
        cuentas = {f[0]: f[1] for f in hoja.iter_rows(values_only=True)}
        assert cuentas["Sin la nota crédito de su factura anulada (folio de la factura)"] == 1

        # Aparece la suya, suelta en la carpeta: entra, y la ajena sigue por fuera.
        _pdf(carpeta / "265999.pdf", [hoja_nota("HUS300310", "265999")])
        paq.correr("--aplicar", "--publicar")
        assert paq.control()["HUS100310"]["Estado final"] == "COMPLETO"
        assert self._notas_del_folio(folio) == {"HUS300310"}

    def test_si_la_suya_esta_suelta_va_la_suya_y_no_la_ajena(self, paq):
        carpeta = self._carpeta(paq, "HUS100315", vieja="HUS300398")
        _pdf(carpeta / "265315.pdf", [hoja_nota("HUS300315", "265315")])
        self._hoja(paq, {"HUS100315": "HUS300315"})
        paq.correr("--aplicar")
        fila = paq.control()["HUS100315"]
        assert fila["Estado final"] == "COMPLETO"
        assert (
            "es de la HUS300398, y la factura anulada de esta es la HUS300315: en el folio va la suya"
            in (fila["Observaciones"])
        )
        assert self._notas_del_folio(paq.final("CAROLINA", "HUS100315", "FACTURA.pdf")) == {
            "HUS300315"
        }

    def test_sin_nota_se_avisa_y_se_cuenta(self, paq):
        """HUS465452, HUS465590 y HUS465872: el gestor no dejó la nota."""
        self._carpeta(paq, "HUS100320", nota=False)
        self._hoja(paq, {"HUS100320": "HUS300320"})
        paq.correr("--aplicar")
        fila = paq.control()["HUS100320"]
        assert fila["Estado final"] == "COMPLETO"
        assert fila["Resultado de la validación"] == "OK, CON AVISOS"
        assert "no trae la nota crédito de su factura anulada (HUS300320)" in fila["Observaciones"]
        hoja = openpyxl.load_workbook(paq.salida / ex.NOMBRE_CONTROL)["RESUMEN"]
        cuentas = {f[0]: f[1] for f in hoja.iter_rows(values_only=True)}
        assert cuentas["Sin la nota crédito de su factura anulada (folio de la factura)"] == 1

    def test_la_nota_del_folio_que_si_es_la_de_su_anulada_lo_dice(self, paq):
        self._carpeta(paq, "HUS100330", vieja="HUS300330")
        self._hoja(paq, {"HUS100330": "HUS300330"})
        paq.correr("--aplicar")
        fila = paq.control()["HUS100330"]
        assert fila["Estado final"] == "COMPLETO"
        assert "(es su factura anulada, según la hoja de anuladas)" in fila["Observaciones"]
        assert "no trae la nota crédito" not in (fila["Observaciones"] or "")

    def test_una_nota_suelta_de_otra_factura_ya_no_frena_si_se_sabe_la_anulada(self, paq):
        """Sin la hoja no se sabía si era de esta: quedaba pendiente. Con ella se sabe que no."""
        carpeta = self._carpeta(paq, "HUS100340", nota=False)
        _pdf(carpeta / "CRRPNota.pdf", [hoja_nota("HUS300349", "999")])
        self._hoja(paq, {"HUS100340": "HUS300340"})
        paq.correr("--aplicar")
        fila = paq.control()["HUS100340"]
        assert fila["Estado final"] == "COMPLETO"
        assert (
            "CRRPNota.pdf es una nota crédito de la HUS300349, y la factura anulada de esta es "
            "la HUS300340: no entró" in fila["Observaciones"]
        )
        assert self._notas_del_folio(paq.final("CAROLINA", "HUS100340", "FACTURA.pdf")) == set()

    def test_el_reporte_se_halla_solo_y_tambien_se_puede_dar(self, paq, tmp_path):
        self._carpeta(paq, "HUS100350", nota=False)
        self._hoja(paq, {"HUS100350": "HUS300350"})
        paq.correr("--aplicar")
        leeme = (paq.salida / ex.NOMBRE_LEEME).read_text(encoding="utf-8")
        assert "Anuladas   : " in leeme and "ReporteGlosasReclamPJ_PAQUETE 99999.xlsx" in leeme
        crudo = json.loads((paq.salida / ex.NOMBRE_INVENTARIO).read_text(encoding="utf-8"))
        assert crudo["anuladas"].endswith("ReporteGlosasReclamPJ_PAQUETE 99999.xlsx")
        assert paq.inventario()["HUS100350"]["factura_anulada"] == "HUS300350"

        aparte = self._hoja(paq, {"HUS100350": "HUS300351"}, tmp_path / "APARTE")
        paq.correr("--aplicar", "--anuladas", str(aparte))
        assert "(HUS300351)" in paq.control()["HUS100350"]["Observaciones"]
        assert paq.correr("--anuladas", str(tmp_path / "no existe.xlsx")) == 2

    def test_con_la_hoja_lo_ya_publicado_y_correcto_no_se_toca(self, paq):
        """Las 31 del 31112 cuya nota sí es la de su anulada: ya están publicadas y
        limpias, y con la hoja no se arma ni se mueve nada."""
        carpeta = self._carpeta(paq, "HUS100370", vieja="HUS300370")
        paq.correr("--aplicar", "--publicar", "--limpiar")
        assert len(list(carpeta.iterdir())) == 3
        self._hoja(paq, {"HUS100370": "HUS300370"})
        antes = paq.huella()
        paq.correr("--aplicar", "--publicar", "--limpiar")
        fila = paq.control()["HUS100370"]
        assert fila["Estado inicial"] == ex.ESTADO_COMPLETO
        assert fila["Estado final"] == "COMPLETO"
        assert paq.huella() == antes

    def test_sin_la_hoja_todo_sigue_como_antes(self, paq):
        self._carpeta(paq, "HUS100360", nota=False)
        paq.correr("--aplicar")
        fila = paq.control()["HUS100360"]
        assert fila["Estado final"] == "COMPLETO"
        assert "nota crédito de su factura anulada" not in (fila["Observaciones"] or "")
        assert "Anuladas   : (no hay" in (paq.salida / ex.NOMBRE_LEEME).read_text("utf-8")


class TestLoQuePasoAlCorrerOtraVez:
    """Las dos cosas que mostró la corrida completa del 17-11-2026 en la tarde,
    con todo ya publicado:

    1. La HUS462496 volvió a quedar pendiente: su nota crédito de lo aceptado
       (N° 277294) nombra esta factura y, dentro del texto de una respuesta a
       glosa, también la HUS464255. Ya publicada, esa nota está dentro del folio,
       y el bot frenaba la nota del folio que nombra otra factura del paquete.
    2. Facturas ya completas en el servidor salían «listas para armar», o se
       armaban otra vez, porque la nota de su folio sale del folio que el mismo
       bot publicó."""

    @staticmethod
    def _con_nota_de_lo_aceptado(paq: PaqueteDePrueba, factura: str, otra: str) -> Path:
        carpeta = con_sueltos(paq, factura)
        paq.origen(otra)
        con_sueltos(paq, otra)
        cufe = cufe_de(factura)
        hojas = [
            hoja_factura(factura, cufe) + "\n(impresa por el gestor)",
            hoja_detallado(factura, "700.000,00"),
            hoja_dian(factura, cufe) + "\n(impresa por el gestor)",
            hoja_nota("HUS300800"),
            f"NOTA CREDITO N 277294\nFactura {factura}\nObservaciones: SE OBJETA, LA FACTURA "
            f"ANTERIOR HUS300800 ... CORRESPONDE A LA FACTURA HUS {otra[3:]}\nValor: CUATROCIENTOS",
        ]
        _pdf(carpeta / f"{NIT}_{factura}_FACTURA.pdf", hojas, productor="SAMBox 3.0.18")
        xml(carpeta / f"{NIT}_{factura}_FACTURA.xml", factura, cufe=cufe)
        return carpeta

    def test_la_nota_que_nombra_esta_factura_y_otra_entra_con_aviso(self, paq):
        carpeta = self._con_nota_de_lo_aceptado(paq, "HUS100800", "HUS100801")
        paq.correr("--aplicar", "--publicar", "--limpiar")
        fila = paq.control()["HUS100800"]
        assert fila["Estado final"] == "COMPLETO", fila["Motivo por el que quedó pendiente"]
        assert "nombra también la HUS100801" in fila["Observaciones"]
        folio = ex.mirar_pdf(carpeta / f"{NIT}_HUS100800_FACTURA.pdf")
        assert folio.partes()["NOTAS"] == (4, 5)
        # Y a la corrida siguiente, ya publicada adentro del folio, sigue igual.
        antes = paq.huella()
        paq.correr("--aplicar", "--publicar", "--limpiar")
        assert paq.control()["HUS100800"]["Estado final"] == "COMPLETO"
        assert paq.huella() == antes

    def test_la_hoja_que_nombra_solo_otra_factura_del_paquete_sigue_frenando(self, paq):
        """Lo de la HUS462678: su hoja 18 era de la HUS465872 y no la nombraba a ella."""
        carpeta = con_sueltos(paq, "HUS100810")
        paq.origen("HUS100811")
        con_sueltos(paq, "HUS100811")
        cufe = cufe_de("HUS100810")
        hojas = [
            hoja_factura("HUS100810", cufe),
            hoja_detallado("HUS100810", "700.000,00"),
            hoja_dian("HUS100810", cufe),
            hoja_nota("HUS300810"),
            "NOTA CREDITO N 999\nFactura HUS100811\nValor: DOS MIL PESOS",
        ]
        _pdf(carpeta / f"{NIT}_HUS100810_FACTURA.pdf", hojas, productor="SAMBox 3.0.18")
        xml(carpeta / f"{NIT}_HUS100810_FACTURA.xml", "HUS100810", cufe=cufe)
        paq.correr("--aplicar")
        fila = paq.control()["HUS100810"]
        assert fila["Estado final"] == "PENDIENTE"
        assert "la hoja 5" in fila["Motivo por el que quedó pendiente"]
        assert "HUS100811" in fila["Motivo por el que quedó pendiente"]

    def test_lo_publicado_no_sale_lista_para_armar_en_la_corrida_siguiente(self, paq):
        """Corrida con --solo de otra factura: la ya publicada tiene que seguir COMPLETO."""
        con_sueltos(paq, "HUS100820")
        carpeta = paq.soportes / "CAROLINA" / "HUS100820"
        folio_factura_del_gestor(carpeta / f"{NIT}_HUS100820_FACTURA.pdf", "HUS100820", "HUS300820")
        xml(carpeta / f"{NIT}_HUS100820_FACTURA.xml", "HUS100820", cufe=cufe_de("HUS100820"))
        con_sueltos(paq, "HUS100821")
        paq.correr("--aplicar", "--publicar", "--limpiar")
        assert paq.control()["HUS100820"]["Estado final"] == "COMPLETO"
        paq.correr("--aplicar", "--publicar", "--limpiar", "--solo", "HUS100821")
        fila = paq.control()["HUS100820"]
        assert fila["Estado final"] == "COMPLETO", fila["Observaciones"]
        assert "lo que hay en el servidor cambió" not in (fila["Observaciones"] or "")

    def test_lo_publicado_no_se_vuelve_a_armar_ni_a_publicar(self, paq, caplog):
        con_sueltos(paq, "HUS100830")
        carpeta = paq.soportes / "CAROLINA" / "HUS100830"
        folio_factura_del_gestor(carpeta / f"{NIT}_HUS100830_FACTURA.pdf", "HUS100830", "HUS300830")
        xml(carpeta / f"{NIT}_HUS100830_FACTURA.xml", "HUS100830", cufe=cufe_de("HUS100830"))
        paq.correr("--aplicar", "--publicar", "--limpiar")
        caplog.clear()
        with caplog.at_level("INFO"):
            paq.correr("--aplicar", "--publicar", "--limpiar")
        assert "HUS100830: ya estaba armada: se comprobó de nuevo" in caplog.text
        assert "HUS100830: se armó" not in caplog.text

    def test_con_una_hoja_comprobada_pieza_por_pieza_tampoco(self, paq, monkeypatch, caplog):
        """Si una hoja de la factura pasó por sus piezas y no por el dibujo, el folio
        publicado no es «igual» al plan por el dibujo: igual hay que reconocerlo."""
        con_sueltos(paq, "HUS100840")
        carpeta = paq.soportes / "CAROLINA" / "HUS100840"
        folio_factura_del_gestor(carpeta / f"{NIT}_HUS100840_FACTURA.pdf", "HUS100840", "HUS300840")
        xml(carpeta / f"{NIT}_HUS100840_FACTURA.xml", "HUS100840", cufe=cufe_de("HUS100840"))
        de_verdad = ex._huella

        def con_ruido(pagina, texto):
            huella, de_texto = de_verdad(pagina, texto)
            armado = ex.MARCA_FOLIO in ((pagina.parent.metadata or {}).get("producer") or "")
            if armado and "Representación Gráfica" in texto:
                return "p" + "0" * 32, de_texto
            return huella, de_texto

        monkeypatch.setattr(ex, "_huella", con_ruido)
        paq.correr("--aplicar", "--publicar", "--limpiar")
        assert paq.control()["HUS100840"]["Estado final"] == "COMPLETO"
        antes = paq.huella()
        caplog.clear()
        with caplog.at_level("INFO"):
            paq.correr("--aplicar", "--publicar", "--limpiar")
        assert paq.huella() == antes
        assert "HUS100840: ya estaba armada: se comprobó de nuevo" in caplog.text
