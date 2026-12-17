"""Tests del servicio que arma las objeciones para DGH desde la pantalla
(app/services/objeciones_dgh_service.py).

El servicio no reimplementa nada: usa los bots de `tools/`. Lo que se prueba
acá es lo suyo — reconocer de qué entidad es el archivo, normalizar lo que
cada bot devuelve, armar el resumen del cruce y respetar las reglas fijas del
formato (CTNCENCOS vacía, CROTIPOBJ por factura, SLNSERPRO sin inventar y el
100% de los renglones).
"""

from __future__ import annotations

import io
from pathlib import Path

import pytest

from app.services import objeciones_dgh_service as svc

openpyxl = pytest.importorskip("openpyxl")


# ─── Archivos de prueba, con el formato real de cada entidad ────────────────


def _excel(hoja: str, headers: list, filas: list[list]) -> bytes:
    import io

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = hoja
    ws.append(headers)
    for f in filas:
        ws.append(f)
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


_HEADERS_DGH = [
    "SERVICIOS DGH",
    "DESCRIPCION INSTITUCIONAL",
    "SLNSERPRO_CUPS",
    "DESCRIPCION CUPS",
    "CODIGO_MEDICAMENTO",
    "FACTURA",
    "CAT_SERVICIOS",
    "Vr_SERVICIO",
    "SALDO_FACT",
]


def _dgh(filas=None) -> bytes:
    return _excel(
        "DGDATATABLE",
        _HEADERS_DGH,
        filas
        or [
            ["FMQ0113", "CATETER INTRAVENOSO 20", "FMQ0113", "", "", "HUS0000548556", 1, 5800, 90000],
            ["903883H", "GLUCOMETRIA GLUCOSA SEMIAUTOMATIZADA", "903883", "", "", "HUS0000548556", 1, 4700, 90000],
        ],
    )  # fmt: skip


OBS_FAMISANAR = (
    "Los dispositivos médicos que vienen relacionados o justificados en los "
    "soportes de cobro no están incluidos en la respectiva cobertura  SERVICIO "
    "SIN COBERTURA    FMQ0113 CATETER INTRAVENOSO 20   CÓDIGO    VALOR UNITARIO "
    "FACTURADO POR IPS     $      5,800"
)


def _famisanar() -> bytes:
    return _excel(
        "CONSOLIDADO",
        ["NRO_FACTURA", "CODIGO_DEVOLUCION", "VALOR DEVOLUCION", "OBSERVACION"],
        [["HUS0000548556", "CO0601", 5800, OBS_FAMISANAR]],
    )


def _dispensario() -> bytes:
    return _excel(
        "Hoja1",
        [
            "FACTURA",
            "VALOR GLOSA INICIAL",
            "SERVICIO OBJETADO",
            "CODIGO GLOSA INICIAL",
            "DESCRIPCION GLOSA INICIAL",
        ],
        [
            [
                "HUS0000548556",
                4700,
                "GLUCOMETRIA GLUCOSA SEMIAUTOMATIZADA",
                "TA08 01 TARIFAS-APOYO DIAGNÓSTICO - LOS CARGOS…",
                "SE GLOSA MVC",
            ]
        ],
    )


def _savia() -> bytes:
    return _excel(
        "Hoja1",
        [
            "Numero_factura",
            "Cod_Servicio",
            "Servicio",
            "Cantidad_Servicio",
            "Valor_Unitario",
            "Valor_Glosa",
            "Motivo_Esp_Glosa_Valor_A",
            "Observacion_Glosa_A",
        ],
        [["HUS0000548556", "FMQ0113", "CATETER INTRAVENOSO 20", 1, 5800, 5800, "TA0801", "No pactado"]],
    )  # fmt: skip


def _saludtotal() -> bytes:
    return _excel(
        "Hoja1",
        [
            "NumeroFac_",
            "NombreServicio",
            "CantidadFac",
            "ValorGlosaTotalxServ",
            "Observaciones",
            "CodMotvGlosaEspc",
        ],
        [[548556, "CATETER INTRAVENOSO 20", 1, 5800, "sin cobertura", "CO0601"]],
    )


def _sanitas() -> bytes:
    return _excel(
        "Glosa",
        [
            "NUMERO DE FACTURA",
            "NUMERO DE FACTURA",
            "VALOR REAL GLOSA",
            "CODIGO PROCEDIMIENTO",
            "NOMBRE PROCEDIMIENTO",
            "CANTIDAD PROCEDIMIENTO",
            "OBSERVACIONES",
        ],
        [
            [
                "HUS0000548556",
                "CO2301",
                4700,
                "903883",
                "GLUCOMETRIA GLUCOSA SEMIAUTOMATIZADA",
                "1",
                "Glosa Calculada Afiliado",
            ]
        ],
    )


def _vco() -> bytes:
    """Consolidado del acta del portal VCO: 10 columnas, el acta en la primera."""
    return _excel(
        "Hoja1",
        [
            "CROOBSERV",
            "NUMERO FACTURA",
            "VALOR GLOSA",
            "CODIGO GLOSA ESPECIFICA",
            "OBSERVACION",
            "CODIGO SERVICIO",
            "DESCRIPCION SERVICIO",
            "CANTIDAD",
            "VALOR UNITARIO SERVICIO",
            "VALOR TOTAL SERVICIO",
        ],
        [
            [
                "ACTA-77",
                "HUS0000548556",
                5800,
                "TA08 01 TARIFAS-MAYOR VALOR COBRADO",
                "SE OBJETA MAYOR VALOR",
                "",
                "CATETER INTRAVENOSO 20",
                1,
                5800,
                5800,
            ],
            [
                "ACTA-77",
                "HUS0000548556",
                4700,
                "CL0101",
                "SE OBJETA PERTINENCIA",
                "903883",
                "GLUCOMETRIA GLUCOSA SEMIAUTOMATIZADA",
                1,
                4700,
                4700,
            ],
        ],
    )


reportlab = pytest.importorskip("reportlab")
pdfplumber = pytest.importorskip("pdfplumber")


def _pdf_emssanar(ruta, factura: str, renglones: list[tuple], valor_obj: int) -> bytes:
    """Un PDF de objeción de ripslink como los que manda EMSSANAR.

    Se arma con las mismas bandas de columna que calibró el bot contra el PDF
    real: Tecnología | Cantidad | Valor Tec. | Cant. Objetada | Valor Objetado |
    Código Objeción | Observación.
    """
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas

    c = canvas.Canvas(str(ruta), pagesize=letter)
    c.setFont("Helvetica", 8)
    y = 750
    for linea in (
        f"Objeción a Factura N° {factura}",
        "Tipo objeción: Glosa",
        "Fecha de Objeción: 04-09-2026",
        "Valor Factura: $1.000.000",
        f"Valor Objetado: ${valor_obj:,}".replace(",", "."),
    ):
        c.drawString(50, y, linea)
        y -= 14
    y -= 12
    for x, txt in (
        (60, "Tecnología"),
        (150, "Cantidad"),
        (200, "Valor"),
        (290, "Cantidad"),
        (340, "Valor"),
        (420, "Código"),
        (600, "Observación"),
    ):
        c.drawString(x, y, txt)
    y -= 18
    for tec, valor, cod, obs in renglones:
        c.drawString(60, y, tec)
        c.drawString(150, y, "1")
        c.drawString(200, y, f"${valor:,}".replace(",", "."))
        c.drawString(290, y, "1")
        c.drawString(340, y, f"${valor:,}".replace(",", "."))
        c.drawString(420, y, cod)
        c.drawString(600, y, obs)
        y -= 26
    c.save()
    return Path(ruta).read_bytes()


def _adres() -> bytes:
    """Excel de glosas del ADRES: códigos SOAT y causales de cuatro dígitos."""
    return _excel(
        "GLOSAS",
        [
            "FACTURA",
            "COD ELEMENTO",
            "TIPO ELEMENTO",
            "DESCRIPCION ELEMENTO",
            "CANTIDAD",
            "VALOR RECLAMADO",
            "VALOR GLOSADO",
            "VALOR ACEPTADO",
            "CODIGO NUMERICO",
            "DESCRIPCION GLOSA",
            "CLASIFICACION DE LA GLOSA",
        ],
        [
            [
                "HUS0000548556",
                "21705",
                "Procedimientos",
                "CATETER INTRAVENOSO 20",
                1,
                90000,
                5800,
                84200,
                "3202",
                "21705-Procedimientos-3202- No pertinente",
                "PERTINENCIA",
            ],
            [
                "HUS0000548556",
                "29117",
                "Procedimientos",
                "GLUCOMETRIA GLUCOSA SEMIAUTOMATIZADA",
                1,
                90000,
                4700,
                85300,
                "3106",
                "29117-Procedimientos-3106- Falta soporte",
                "SOPORTES",
            ],
        ],
    )


def _mutual() -> bytes:
    """Consolidado de MUTUAL SER: la columna «SERVICIO» trae el CÓDIGO, y el
    nombre del servicio va escondido dentro de la observación."""
    return _excel(
        "CONSOLIDADO",
        [
            "Número de factura",
            "SERVICIO",
            "Cantidad facturada",
            "Valor glosado",
            "Concepto de glosa",
            "Código de glosa",
            "Observacion",
        ],
        [
            [
                "HUS0000548556",
                "FMQ0113",
                1,
                "$\xa05.800",
                "Dispositivos médicos - TARIFAS",
                "TA0601",
                "La tecnología FMQ0113 - CATETER INTRAVENOSO 20 no se encuentra "
                "dentro del contrato número 20352.",
            ],
            [
                "HUS0000548556",
                "903883",
                1,
                "$\xa04.700",
                "Recargos no pactados - TARIFAS",
                "TA2901",
                "La tarifa facturada 4700 no coincide con la tarifa 3900 definida "
                "en el contrato para la tecnologia 903883 - GLUCOMETRIA GLUCOSA "
                "SEMIAUTOMATIZADA.",
            ],
        ],
    )


def _homologador() -> bytes:
    """Homologador Gold Standard: código SOAT → CUPS."""
    return _excel("CUPS", ["CUPS", "SOAT"], [["903883", "29117"], ["FMQ0113", "21705"]])


def _mutual_corto() -> bytes:
    """El formato de 5 columnas del 8 de septiembre: «Tecnología» en vez de
    «SERVICIO», y sin cantidad ni concepto de glosa."""
    return _excel(
        "Hoja1",
        [
            "Número de factura",
            "Tecnología",
            "Valor glosado",
            "Código de glosa",
            "Observacion",
        ],
        [
            [
                "HUS0000548556",
                "FMQ0113",
                5800,
                "TA0601",
                "La tecnología FMQ0113 - CATETER INTRAVENOSO 20 no se encuentra "
                "dentro del contrato número 20352.",
            ]
        ],
    )


def _saludtotal_septiembre() -> bytes:
    """El export de SALUD TOTAL de septiembre: rebautizó tres columnas."""
    return _excel(
        "Hoja1",
        ["FACTURA", "NombreServicio", "CantidadFac", "VALOR GLOSA", "Observaciones", "CODIGO"],
        [["HUS0000548556", "CATETER INTRAVENOSO 20", 1, 5800, "sin cobertura", "SO3601"]],
    )


def _capital() -> bytes:
    """Export de CAPITAL SALUD: sin código de servicio y con el código de glosa
    metido dentro de «DescripcionGlosa»."""
    return _excel(
        "Hoja1",
        ["FACTURA", "servicio", "Cantidad", "DescripcionGlosa", "OBSERVACION", "VALOR GLOSA"],
        [
            [
                "HUS0000548556",
                "CATETER-INTRAVENOSO-20",
                1,
                "SO4201 - Existe ausencia total, parcial o inconsistencia de la lista de precios",
                "no adjuntan factura de compra",
                5800,
            ],
        ],
    )


def _familiar() -> bytes:
    """Consolidado de FAMILIAR (lote del 08-10): sólo el NOMBRE del servicio,
    con la categoría pegada, y la glosa al 38 % de cada renglón facturado."""
    concepto = (
        "En la revisión preliminar de la factura y sus anexos se identificaron inconsistencias"
    )
    return _excel(
        "Hoja1",
        ["FACTURA", "NOMBRE", "CANT", "VALOR_GLOSA", "COD_GLOSA", "CONCEPTO"],
        [
            ["HUS0000548556", "Materiales e Insumos-CATETER INTRAVENOSO 20", 1, 2204, "SO4701", concepto],
            ["HUS0000548556", "POS-GLUCOSA SEMIAUTOMATIZADA [GLUCOMETRIA]", 1, 1786, "SO4701", concepto],
        ],
    )  # fmt: skip


def _axa() -> bytes:
    """Glosa de AXA COLPATRIA (lote del 19-10): código SOAT, lo cobrado y lo
    liquidado, la causal en palabras y sin código de glosa."""
    return _excel(
        "GLOSA",
        ["No. factura", "Valor factura", "Código proce. (SOAT)", "Descripción (PDF)",
         "Observaciones de AXA (texto literal del PDF)", "Cobrado", "Liquidado (reconocido AXA)",
         "Tipo de objeción (clasificación de trabajo)", "VALOR GLOSA"],
        [
            ["HUS0000548556", 90000, 777100, "CATETER INTRAVENOSO 20", "SOBRECOSTO MERCADO",
             5800, 1800, "Sobrecosto mercado – OPF / material de osteosíntesis", 4000],
            ["HUS0000548556", 90000, 19412, "GLUCOMETRIA", "NO ES PERTINENTE LA GLUCOMETRIA",
             4700, 0, "Pertinencia – laboratorios", 4700],
        ],
    )  # fmt: skip


MOTIVO_POLICIA = (
    "TA0101 GLOSA POR MVC A COD 903883H GLUCOMETRIA GLUCOSA SEMIAUTOMATIZADA VALOR COBRADO "
    "$4.700 VR. PACTADO $4.000 DIF. $700 * 1 = $700\n\n"
    "FA0602 GLOSA A MATERIAL INCLUIDO EN MATERIALES Y SUTURAS UTILIZADOS EN PQX\n"
    "FMQ01113 CATETER INTRAVENOSO 20 $ 5.800\n\nTOTAL \n$6.500"
)


def _policia(membrete: bool = True) -> bytes:
    """Certificación de glosa de la POLICÍA (radicación 4436, 14-12-2026): el
    membrete arriba, el cuadro en la fila 14 y el renglón de totales al pie. El
    MOTIVO trae la glosa de tarifa y la hoja de gastos ítem por ítem, con el
    catéter escrito FMQ01113 (en el DGH es FMQ0113).

    Sin el membrete, el cuadro queda en la primera fila: son los encabezados que
    lee la pantalla para reconocer a las demás entidades."""
    from datetime import datetime

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "CONTRATOS"
    cuadro = 14
    if membrete:
        ws["D3"] = "CERTIFICACIÓN DE AUDITORÍA MÉDICA- GLOSA"
        ws["L4"] = "POLICÍA NACIONAL"
        ws["A11"] = "No. RADICACION"
        ws["C11"] = 4436
        ws["D11"] = "DEL"
        ws["E11"] = datetime(2026, 12, 4)
    else:
        cuadro = 1
    encabezados = ["N.", "No.FACTURA", "VR. FACTURADO", "VR. GLOSA ", "VALOR ACEPTADO IPS",
                   "MOTIVO DE GLOSA"]  # fmt: skip
    for j, (h, v) in enumerate(
        zip(encabezados, [19, "HUS548556", 90000, 6500, 0, MOTIVO_POLICIA]), start=1
    ):
        ws.cell(row=cuadro, column=j, value=h)
        ws.cell(row=cuadro + 1, column=j, value=v)
    ws.cell(row=cuadro + 2, column=3, value=90000)
    ws.cell(row=cuadro + 2, column=4, value=6500)
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def _secretaria() -> bytes:
    """Glosa de la SECRETARÍA DE SALUD (17-12-2026): un renglón por factura, los
    bloques de tres columnas hacia la derecha y el total al final. Los códigos
    vienen con espacios por dentro, y el texto nombra el servicio y su valor."""
    return _excel(
        "Hoja1",
        ["FACTURA", "OBJ. GENERAL", "OBJ. ESPECIFICA", "VALOR", "OBJ. GENERAL",
         "OBJ. ESPECIFICA", "VALOR", "VALOR TOTAL GLOSA", "VALOR INICIAL A RECONOCER"],
        [["HUS548556",
          "FA06      03 - SE COBRAN DISPOSITIVOS INCLUIDOS",
          "SE GLOSA CATETER INTRAVENOSO 20 INCLUIDO EN LA DOTACION $5.800", 5800,
          "CL08      01 - LOS CARGOS POR APOYO DIAGNOSTICO",
          "SE GLOSA GLUCOMETRIA NO PERTINENTE $4.700", 4700,
          10500, 79500]],
    )  # fmt: skip


def _con_vinculo_a_otro_libro(datos: bytes) -> bytes:
    """El Excel con un vínculo a otro libro cuya copia no viene en el archivo: si
    alguien carga el vínculo, no abre. La certificación real de la Policía trae
    la copia de uno de 87 MB, y cargarla tardaba 13 segundos cada vez."""
    import zipfile

    relaciones = b"http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    entrada = zipfile.ZipFile(io.BytesIO(datos))
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as z:
        for parte in entrada.infolist():
            contenido = entrada.read(parte.filename)
            if parte.filename == "xl/workbook.xml":
                contenido = contenido.replace(
                    b"</sheets>",
                    b'</sheets><externalReferences><externalReference xmlns:r="'
                    + relaciones
                    + b'" r:id="rIdVinculo"/></externalReferences>',
                )
            elif parte.filename == "xl/_rels/workbook.xml.rels":
                contenido = contenido.replace(
                    b"</Relationships>",
                    b'<Relationship Id="rIdVinculo" Type="'
                    + relaciones
                    + b'/externalLink" Target="externalLinks/externalLink1.xml"/>'
                    b"</Relationships>",
                )
            z.writestr(parte, contenido)
    return salida.getvalue()


# ─── De quién es el archivo ─────────────────────────────────────────────────


class TestDetectarEntidad:
    def test_famisanar(self):
        assert svc.detectar_entidad(_famisanar()).id == "famisanar"

    def test_dispensario(self):
        assert svc.detectar_entidad(_dispensario()).id == "dispensario"

    def test_savia(self):
        assert svc.detectar_entidad(_savia()).id == "savia"

    def test_saludtotal(self):
        assert svc.detectar_entidad(_saludtotal()).id == "saludtotal"

    def test_sanitas(self):
        assert svc.detectar_entidad(_sanitas()).id == "sanitas"

    def test_vco(self):
        assert svc.detectar_entidad(_vco()).id == "vco"

    def test_adres(self):
        assert svc.detectar_entidad(_adres()).id == "adres"

    def test_mutual(self):
        assert svc.detectar_entidad(_mutual()).id == "mutual"

    def test_mutual_no_le_roba_el_archivo_a_sanitas(self):
        """Las dos tienen una columna «NUMERO DE FACTURA»: gana la que más señas
        tenga, no la primera del catálogo."""
        assert svc.detectar_entidad(_sanitas()).id == "sanitas"
        assert svc.detectar_entidad(_adres()).id == "adres"

    def test_mutual_en_su_formato_corto(self):
        """Aunque cambie las columnas entre lotes, sigue siendo MUTUAL."""
        assert svc.detectar_entidad(_mutual_corto()).id == "mutual"

    def test_capital(self):
        assert svc.detectar_entidad(_capital()).id == "capital"

    def test_familiar(self):
        assert svc.detectar_entidad(_familiar()).id == "familiar"

    def test_familiar_no_le_roba_el_archivo_a_nadie(self):
        """FAMILIAR comparte FACTURA con varias y VALOR_GLOSA con SAVIA: cada
        archivo se tiene que seguir yendo a su entidad."""
        for armar, esperado in [
            (_famisanar, "famisanar"),
            (_dispensario, "dispensario"),
            (_savia, "savia"),
            (_saludtotal, "saludtotal"),
            (_saludtotal_septiembre, "saludtotal"),
            (_sanitas, "sanitas"),
            (_vco, "vco"),
            (_adres, "adres"),
            (_mutual, "mutual"),
            (_mutual_corto, "mutual"),
            (_capital, "capital"),
        ]:
            assert svc.detectar_entidad(armar()).id == esperado

    def test_axa(self):
        assert svc.detectar_entidad(_axa()).id == "axa"

    def test_axa_no_le_roba_el_archivo_a_nadie(self):
        """AXA comparte VALOR GLOSA con NORSALUD y CAPITAL: cada archivo se
        tiene que seguir yendo a su entidad."""
        for armar, esperado in [
            (_famisanar, "famisanar"),
            (_dispensario, "dispensario"),
            (_savia, "savia"),
            (_saludtotal, "saludtotal"),
            (_saludtotal_septiembre, "saludtotal"),
            (_sanitas, "sanitas"),
            (_vco, "vco"),
            (_adres, "adres"),
            (_mutual, "mutual"),
            (_mutual_corto, "mutual"),
            (_capital, "capital"),
            (_familiar, "familiar"),
        ]:
            assert svc.detectar_entidad(armar()).id == esperado

    def test_policia(self):
        """Su primer renglón es el membrete, no los encabezados, y aquí viene en
        blanco: la pantalla decía «está vacío». Se reconoce por el membrete
        (radicación 4436, 14-12-2026)."""
        assert svc.detectar_entidad(_policia()).id == "policia"

    def test_policia_sin_el_membrete_no_se_procesa_a_ciegas(self):
        """Sin el membrete puede ser de otra entidad: no se adivina."""
        with pytest.raises(svc.ErrorObjeciones, match="No reconozco"):
            svc.detectar_entidad(_policia(membrete=False))

    def test_policia_con_un_vinculo_a_otro_libro(self):
        """La certificación real trae la copia de otro libro de 87 MB: reconocerla
        tardaba 25 segundos. Ni los encabezados ni el bot cargan el vínculo."""
        assert svc.detectar_entidad(_con_vinculo_a_otro_libro(_policia())).id == "policia"

    def test_policia_no_le_roba_el_archivo_a_nadie(self):
        """La Policía se busca solo cuando los encabezados no reconocen a nadie:
        cada archivo se sigue yendo a su entidad."""
        for armar, esperado in [
            (_famisanar, "famisanar"),
            (_dispensario, "dispensario"),
            (_savia, "savia"),
            (_saludtotal, "saludtotal"),
            (_saludtotal_septiembre, "saludtotal"),
            (_sanitas, "sanitas"),
            (_vco, "vco"),
            (_adres, "adres"),
            (_mutual, "mutual"),
            (_mutual_corto, "mutual"),
            (_capital, "capital"),
            (_familiar, "familiar"),
            (_axa, "axa"),
        ]:
            assert svc.detectar_entidad(armar()).id == esperado

    def test_secretaria(self):
        """OBJ. GENERAL y OBJ. ESPECIFICA no los trae ninguna otra entidad."""
        assert svc.detectar_entidad(_secretaria()).id == "secretaria"

    def test_secretaria_no_le_roba_el_archivo_a_nadie(self):
        """Comparte FACTURA con el Dispensario, FAMILIAR y CAPITAL: cada archivo se
        tiene que seguir yendo a su entidad."""
        for armar, esperado in [
            (_famisanar, "famisanar"),
            (_dispensario, "dispensario"),
            (_savia, "savia"),
            (_saludtotal, "saludtotal"),
            (_saludtotal_septiembre, "saludtotal"),
            (_sanitas, "sanitas"),
            (_vco, "vco"),
            (_adres, "adres"),
            (_mutual, "mutual"),
            (_mutual_corto, "mutual"),
            (_capital, "capital"),
            (_familiar, "familiar"),
            (_axa, "axa"),
            (_policia, "policia"),
        ]:
            assert svc.detectar_entidad(armar()).id == esperado

    def test_saludtotal_con_los_encabezados_nuevos(self):
        """En septiembre cambió NumeroFac_ → FACTURA, ValorGlosaTotalxServ →
        VALOR GLOSA y CodMotvGlosaEspc → CODIGO, y dejó de reconocerse."""
        assert svc.detectar_entidad(_saludtotal_septiembre()).id == "saludtotal"

    def test_el_formato_nuevo_de_saludtotal_no_se_confunde_con_capital(self):
        """Los dos traen FACTURA y VALOR GLOSA: cada uno debe irse al suyo."""
        assert svc.detectar_entidad(_saludtotal_septiembre()).id == "saludtotal"
        assert svc.detectar_entidad(_capital()).id == "capital"

    def test_un_pdf_es_de_emssanar(self, tmp_path):
        """Es la única entidad que no manda Excel."""
        datos = _pdf_emssanar(
            tmp_path / "o.pdf",
            "HUS 548556",
            [("FMQ0113 - CATETER 20", 5800, "TA0801 - X", "n")],
            5800,
        )
        assert svc.detectar_entidad(datos).id == "emssanar"
        assert svc.es_pdf(datos) and not svc.es_pdf(_vco())

    def test_archivo_desconocido_no_se_procesa_a_ciegas(self):
        otro = _excel("Hoja1", ["COSA", "OTRA COSA"], [["a", "b"]])
        with pytest.raises(svc.ErrorObjeciones, match="No reconozco"):
            svc.detectar_entidad(otro)

    def test_archivo_que_no_es_excel(self):
        with pytest.raises(svc.ErrorObjeciones, match="Excel"):
            svc.detectar_entidad(b"esto no es un xlsx")

    def test_entidad_por_id(self):
        assert svc.entidad_por_id("sanitas").nombre == "SANITAS"
        with pytest.raises(svc.ErrorObjeciones):
            svc.entidad_por_id("no-existe")

    def test_catalogo(self):
        ids = {e["id"] for e in svc.catalogo_entidades()}
        assert {
            "famisanar",
            "dispensario",
            "savia",
            "saludtotal",
            "sanitas",
            "vco",
            "emssanar",
            "adres",
            "mutual",
        } <= ids


# ─── El armado ──────────────────────────────────────────────────────────────


class TestProcesar:
    def test_familiar_de_punta_a_punta(self):
        """El lote real del 08-10 no lo reconocía el botón. Ahora: cada glosa
        es el 38 % de un renglón, y eso basta para ubicar el servicio."""
        r = svc.procesar(_familiar(), _dgh(), fecha="2026-10-08")
        assert r.entidad_id == "familiar"
        assert r.objeciones == 2 and r.valor_total == 2204 + 1786
        assert r.reglas_ok
        assert r.confianza["SIN CRUCE"] == 0
        assert r.nombre_objeciones == "OBJECIONES_FAMILIAR_08102026.xlsx"
        assert r.nombre_cruce == "CRUCE_FAMILIAR_08102026.xlsx"
        assert any("38 %" in a for a in r.avisos), "la pantalla dice cómo glosó FAMILIAR"
        filas = list(openpyxl.load_workbook(io.BytesIO(r.objeciones_xlsx)).active.values)
        assert [f[10] for f in filas[1:]] == ["FMQ0113", "903883H"]

    def test_policia_de_punta_a_punta(self):
        """La certificación de la Policía (14-12-2026): la glosa de tarifa con el
        código que nombra, y la hoja de gastos ítem por ítem con el código del
        DGH (FMQ01113 → FMQ0113). El renglón de totales del pie no entra, y cuadra."""
        r = svc.procesar(_policia(), _dgh(), fecha="2026-12-14")
        assert r.entidad_id == "policia"
        assert r.objeciones == 2 and r.valor_total == 6500
        assert r.reglas_ok
        assert r.confianza["SIN CRUCE"] == 0
        assert r.nombre_objeciones == "OBJECIONES_POLICIA_14122026.xlsx"
        assert r.nombre_cruce == "CRUCE_POLICIA_14122026.xlsx"
        assert any(a.endswith("cuadra.") for a in r.avisos)
        assert any("FMQ01113 de la Policía → FMQ0113 del DGH" in a for a in r.avisos)
        filas = list(openpyxl.load_workbook(io.BytesIO(r.objeciones_xlsx)).active.values)
        assert [(f[9], f[10], f[12], f[13], f[15]) for f in filas[1:]] == [
            ("TA0101", "903883H", None, 700, 0),
            ("FA0602", "FMQ0113", None, 5800, 0),
        ]

    def test_secretaria_de_punta_a_punta(self):
        """La glosa de la Secretaría (17-12-2026): todos los códigos de los dos
        bloques, cada valor con el servicio que nombra el texto, y la factura
        suma su VALOR TOTAL GLOSA."""
        r = svc.procesar(_secretaria(), _dgh(), fecha="2026-12-17")
        assert r.entidad_id == "secretaria"
        assert r.objeciones == 2 and r.valor_total == 10500
        assert r.reglas_ok
        assert r.confianza["SIN CRUCE"] == 0
        assert r.nombre_objeciones == "OBJECIONES_SECRETARIA_17122026.xlsx"
        assert r.nombre_cruce == "CRUCE_SECRETARIA_17122026.xlsx"
        assert not any("NO CUADRA" in a for a in r.avisos), r.avisos
        filas = list(openpyxl.load_workbook(io.BytesIO(r.objeciones_xlsx)).active.values)
        assert [(f[9], f[10], f[12], f[13], f[15]) for f in filas[1:]] == [
            ("FA0603", "FMQ0113", None, 5800, 2),
            ("CL0801", "903883H", None, 4700, 2),
        ]

    def test_axa_de_punta_a_punta(self):
        """El lote real del 19-10 no lo reconocía el botón. Ahora: el material
        con el código del DGH y el laboratorio con su código SOAT (P-80: el
        cargue del 19-10 rechazó el código del DGH en los procedimientos),
        código de glosa por la causal aprobada y CROTIPOBJ MIXTA (TA con CL).
        Las reglas pasan: el SOAT que nombra AXA no es un código inventado."""
        r = svc.procesar(_axa(), _dgh(), fecha="2026-10-19")
        assert r.entidad_id == "axa"
        assert r.objeciones == 2 and r.valor_total == 4000 + 4700
        assert r.reglas_ok
        assert r.nombre_objeciones == "OBJECIONES_AXA_19102026.xlsx"
        assert r.nombre_cruce == "CRUCE_AXA_19102026.xlsx"
        assert any(a.endswith("cuadra.") for a in r.avisos)
        filas = list(openpyxl.load_workbook(io.BytesIO(r.objeciones_xlsx)).active.values)
        assert [(f[9], f[10], f[15]) for f in filas[1:]] == [
            ("TA0601", "FMQ0113", 2),
            ("CL0801", "19412", 2),
        ]

    def test_famisanar_de_punta_a_punta(self):
        r = svc.procesar(_famisanar(), _dgh(), fecha="2026-09-04")
        assert r.entidad_id == "famisanar"
        assert r.objeciones == 1 and r.facturas == 1
        assert r.valor_total == 5800
        assert r.confianza["ALTA"] == 1
        assert r.reglas_ok and not r.fallas_reglas
        assert r.nombre_objeciones == "OBJECIONES_FAMISANAR_04092026.xlsx"
        assert r.nombre_cruce == "CRUCE_FAMISANAR_04092026.xlsx"
        assert r.objeciones_xlsx[:2] == b"PK" and r.cruce_xlsx[:2] == b"PK"

    def test_dispensario_de_punta_a_punta(self):
        r = svc.procesar(_dispensario(), _dgh(), fecha="2026-09-04")
        assert r.entidad_id == "dispensario"
        assert r.objeciones == 1
        assert r.nombre_objeciones == "OBJECIONES_DISPENSARIO_04092026.xlsx"

    def test_savia_de_punta_a_punta(self):
        r = svc.procesar(_savia(), _dgh(), fecha="2026-09-04")
        assert r.entidad_id == "savia"
        assert r.objeciones == 1
        assert r.confianza["ALTA"] == 1
        assert r.reglas_ok
        # El nombre del archivo usa la primera palabra: SAVIA SALUD → SAVIA.
        assert r.nombre_objeciones == "OBJECIONES_SAVIA_04092026.xlsx"

    def test_saludtotal_de_punta_a_punta(self):
        """SALUD TOTAL no manda código: el servicio se ubica por nombre y valor."""
        r = svc.procesar(_saludtotal(), _dgh(), fecha="2026-09-04")
        assert r.entidad_id == "saludtotal"
        assert r.objeciones == 1
        assert r.confianza["ALTA"] == 1
        assert r.reglas_ok
        # La factura viene pelada (548556) y se completa a HUS0000548556.
        assert r.por_factura[0]["factura"] == "HUS0000548556"
        assert r.nombre_objeciones == "OBJECIONES_SALUDTOTAL_04092026.xlsx"

    def test_cada_entidad_nombra_sus_archivos_como_su_bot(self):
        """El nombre corto es el del bot, no la primera palabra del nombre."""
        cortos = {e["id"]: e["corto"] for e in svc.catalogo_entidades()}
        assert cortos["saludtotal"] == "SALUDTOTAL"  # no "SALUD"
        assert cortos["savia"] == "SAVIA"

    def test_sanitas_de_punta_a_punta(self):
        r = svc.procesar(_sanitas(), _dgh(), fecha="2026-09-04")
        assert r.entidad_id == "sanitas"
        assert r.objeciones == 1
        assert r.nombre_objeciones == "OBJECIONES_SANITAS_04092026.xlsx"

    def test_vco_de_punta_a_punta(self):
        """El acta del portal VCO (COOSALUD, FIDUPREVISORA, SAVIA…)."""
        r = svc.procesar(_vco(), _dgh(), fecha="2026-09-04")
        assert r.entidad_id == "vco"
        assert r.objeciones == 2 and r.facturas == 1
        assert r.valor_total == 10500
        assert r.confianza["ALTA"] == 2
        assert r.reglas_ok and not r.fallas_reglas
        assert r.nombre_objeciones == "OBJECIONES_VCO_04092026.xlsx"
        assert r.nombre_cruce == "CRUCE_VCO_04092026.xlsx"

    def test_vco_mezcla_clinica_y_administrativa_es_tipo_2(self):
        r = svc.procesar(_vco(), _dgh(), fecha="2026-09-04")
        assert r.por_factura[0]["tipo"] == 2

    def test_emssanar_de_punta_a_punta(self, tmp_path):
        """EMSSANAR manda PDF, uno por factura: se suben todos de una vez."""
        pdfs = [
            _pdf_emssanar(
                tmp_path / "a.pdf",
                "HUS 548556",
                [("FMQ0113 - CATETER 20", 5800, "TA0801 - EL CARGO", "tarifa")],
                5800,
            ),
            _pdf_emssanar(
                tmp_path / "b.pdf",
                "HUS 548557",
                [("903883 - GLUCOMETRIA", 4700, "CL0801 - NO PERTINENTE", "sin")],
                4700,
            ),
        ]
        dgh = _dgh(
            [
                ["FMQ0113", "CATETER 20", "FMQ0113", "", "", "HUS0000548556", 1, 5800, 90000],
                ["903883H", "GLUCOMETRIA", "903883", "", "", "HUS0000548557", 1, 4700, 90000],
            ]
        )
        r = svc.procesar(pdfs, dgh, fecha="2026-09-04")
        assert r.entidad_id == "emssanar"
        assert r.objeciones == 2 and r.facturas == 2
        assert r.valor_total == 10500
        assert r.reglas_ok and not r.fallas_reglas
        assert r.nombre_objeciones == "OBJECIONES_EMSSANAR_04092026.xlsx"
        # Una factura sólo administrativa (0) y otra sólo clínica (1).
        assert sorted(f["tipo"] for f in r.por_factura) == [0, 1]

    def test_emssanar_no_inventa_el_codigo_con_la_tabla_cups(self, tmp_path):
        """Sin el export, la tabla CUPS_A_DGH escribiría 876802H igual."""
        pdf = _pdf_emssanar(
            tmp_path / "a.pdf",
            "HUS 548556",
            [("876802 - RX TORAX", 20300, "TA0801 - EL CARGO", "tarifa")],
            20300,
        )
        r = svc.procesar([pdf], _dgh(), fecha="2026-09-04")
        assert r.objeciones == 1  # el renglón NO se borra
        assert r.pendientes == 1  # pero queda en REVISAR
        # Ningún código inventado; la celda queda vacía y la revisión lo dice
        # (DGH-06: el DGH devuelve el archivo así), desde el 10-11-2026.
        assert not r.reglas_ok
        assert len(r.fallas_reglas) == 1, r.fallas_reglas
        assert r.fallas_reglas[0].startswith("SLNSERPRO: 1 renglón(es) sin el código")

    def test_adres_de_punta_a_punta(self):
        """El ADRES tiene motor propio (SOAT↔CUPS, topes, lotes de 300)."""
        r = svc.procesar(_adres(), _dgh(), fecha="2026-09-04")
        assert r.entidad_id == "adres"
        assert r.objeciones == 2 and r.facturas == 1
        assert r.valor_total == 10500
        assert r.reglas_ok and not r.fallas_reglas
        assert r.nombre_objeciones == "OBJECIONES_ADRES_04092026.xlsx"

    def test_adres_es_mixta_por_la_clasificacion_no_por_el_codigo(self):
        """Sus códigos (3202, 3106) no dicen el grupo: lo dice la columna
        CLASIFICACION. Pertinencia + soportes = mixta."""
        r = svc.procesar(_adres(), _dgh(), fecha="2026-09-04")
        assert r.por_factura[0]["tipo"] == 2

    def test_adres_deja_ctncencos_vacia_aunque_el_dgh_sepa_el_centro(self):
        import io

        r = svc.procesar(_adres(), _dgh(), fecha="2026-09-04")
        ws = openpyxl.load_workbook(io.BytesIO(r.objeciones_xlsx)).active
        cols = [c.value for c in ws[1]]
        assert "_grupos" not in cols  # el dato interno no baja al archivo
        for fila in ws.iter_rows(min_row=2, values_only=True):
            assert dict(zip(cols, fila))["CTNCENCOS"] is None

    def test_adres_acepta_el_homologador_como_segundo_archivo(self):
        r = svc.procesar([_adres(), _homologador()], _dgh(), fecha="2026-09-04")
        assert r.objeciones == 2 and r.reglas_ok

    def test_adres_no_acepta_un_tercer_archivo(self):
        with pytest.raises(svc.ErrorObjeciones, match="uno o dos archivos"):
            svc.procesar([_adres(), _homologador(), _adres()], _dgh(), fecha="2026-09-04")

    def test_adres_sin_glosas_avisa_claro(self):
        vacio = _excel(
            "GLOSAS",
            ["COD ELEMENTO", "VALOR GLOSADO", "VALOR ACEPTADO", "CODIGO NUMERICO"],
            [],
        )
        with pytest.raises(svc.ErrorObjeciones, match="ninguna glosa"):
            svc.procesar(vacio, _dgh(), entidad_id="adres", fecha="2026-09-04")

    def test_mutual_de_punta_a_punta(self):
        r = svc.procesar(_mutual(), _dgh(), fecha="2026-09-07")
        assert r.entidad_id == "mutual"
        assert r.objeciones == 2 and r.facturas == 1
        assert r.valor_total == 10500
        assert r.confianza["ALTA"] == 2
        assert r.reglas_ok and not r.fallas_reglas
        assert r.nombre_objeciones == "OBJECIONES_MUTUAL_07092026.xlsx"
        assert r.nombre_cruce == "CRUCE_MUTUAL_07092026.xlsx"

    def test_mutual_no_cuenta_dos_veces_la_misma_glosa(self):
        """La pantalla tiene que dar lo MISMO que la consola.

        MUTUAL lista el mismo servicio bajo dos conceptos (TA0201 y TA0601)
        pero en su total lo cuenta una vez. En el lote del 7-sep, sumar las dos
        filas daba $26.636.056 cuando la entidad reportó $24.462.346.
        """
        doble = _excel(
            "CONSOLIDADO",
            [
                "Número de factura",
                "SERVICIO",
                "Cantidad facturada",
                "Valor glosado",
                "Concepto de glosa",
                "Código de glosa",
                "Observacion",
            ],
            [
                [
                    "HUS0000548556",
                    "FMQ0113",
                    1,
                    "$\xa05.800",
                    "Consultas, interconsultas y atenciones (visitas) domiciliarias - TARIFAS",
                    "TA0201",
                    "La tecnología FMQ0113 - CATETER INTRAVENOSO 20 no se encuentra "
                    "dentro del contrato número 20352.",
                ],
                [
                    "HUS0000548556",
                    "FMQ0113",
                    1,
                    "$\xa05.800",
                    "Dispositivos médicos - TARIFAS",
                    "TA0601",
                    "La tecnología FMQ0113 - CATETER INTRAVENOSO 20 no se encuentra "
                    "dentro del contrato número 20352.",
                ],
            ],
        )
        r = svc.procesar(doble, _dgh(), fecha="2026-09-07")
        assert r.objeciones == 1
        assert r.valor_total == 5800  # no 11.600
        assert r.reglas_ok
        # Y la pantalla lo dice, con la diferencia exacta (24-09: el auditor
        # encontró sumando a mano una diferencia que la pantalla no mostraba).
        doble_glosa = [a for a in r.avisos if a.startswith("Doble glosa")]
        assert len(doble_glosa) == 1
        assert "suman $11.600; el archivo, $5.800: $5.800 menos" in doble_glosa[0]
        assert "FMQ0113 (TA0601 $5.800)" in doble_glosa[0]

    def test_mutual_la_glosa_medica_no_se_junta(self):
        """Lote real del 24-09: la estancia 10A004 por tarifa (TA2901) y por
        inoportunidad quirúrgica (CL0101). Las dos van, cada una con su valor,
        y no hay aviso de doble glosa porque no se juntó nada."""
        lote = _excel(
            "Sheet1",
            ["Número de factura", "Tecnología", "Valor glosado", "Código de glosa", "Observacion"],
            [
                [
                    "HUS0000548556",
                    "FMQ0113",
                    5800,
                    "TA2901",
                    "La tarifa facturada 5800 no coincide con la tarifa 1000 definida en el "
                    "contrato para la tecnologia FMQ0113 - CATETER INTRAVENOSO 20.",
                ],
                [
                    "HUS0000548556",
                    "FMQ0113",
                    4700,
                    "CL0101",
                    "*GCM CL0101: SE OBJETA EL CATETER POR NO PERTINENTE.",
                ],
            ],
        )
        r = svc.procesar(lote, _dgh(), entidad_id="mutual", fecha="2026-09-24")
        assert r.objeciones == 2
        assert r.valor_total == 10500
        assert not any(a.startswith("Doble glosa") for a in r.avisos)

    def test_mutual_ubica_el_servicio_por_el_nombre_de_la_observacion(self):
        """El DGH tiene la glucometría como 903883H; MUTUAL manda 903883 y el
        nombre sólo aparece dentro del texto de la observación."""
        import io

        r = svc.procesar(_mutual(), _dgh(), fecha="2026-09-07")
        ws = openpyxl.load_workbook(io.BytesIO(r.objeciones_xlsx))["OBJECIONES"]
        cols = [c.value for c in ws[1]]
        filas = [dict(zip(cols, f)) for f in ws.iter_rows(min_row=2, values_only=True)]
        assert [f["SLNSERPRO"] for f in filas] == ["FMQ0113", "903883H"]
        assert {f["CTNCENCOS"] for f in filas} == {None}
        assert {f["CROTIPOBJ"] for f in filas} == {0}

    def test_mutual_corto_de_punta_a_punta(self):
        """El lote del 8 de septiembre: la pantalla lo rechazaba por el nombre
        de la columna del servicio."""
        r = svc.procesar(_mutual_corto(), _dgh(), fecha="2026-09-08")
        assert r.entidad_id == "mutual"
        assert r.objeciones == 1
        assert r.valor_total == 5800
        assert r.reglas_ok and not r.fallas_reglas
        assert r.nombre_objeciones == "OBJECIONES_MUTUAL_08092026.xlsx"

    def test_saludtotal_septiembre_de_punta_a_punta(self):
        r = svc.procesar(_saludtotal_septiembre(), _dgh(), fecha="2026-09-09")
        assert r.entidad_id == "saludtotal"
        assert r.objeciones == 1 and r.valor_total == 5800
        assert r.reglas_ok and not r.fallas_reglas
        assert r.nombre_objeciones == "OBJECIONES_SALUDTOTAL_09092026.xlsx"

    def test_capital_de_punta_a_punta(self):
        """CAPITAL no manda código de servicio: se ubica por nombre y valor.
        El nombre viene con guiones y hay que igualarlos a espacios."""
        r = svc.procesar(_capital(), _dgh(), fecha="2026-09-09")
        assert r.entidad_id == "capital"
        assert r.objeciones == 1 and r.facturas == 1
        assert r.valor_total == 5800
        assert r.confianza["ALTA"] == 1
        assert r.reglas_ok and not r.fallas_reglas
        assert r.nombre_objeciones == "OBJECIONES_CAPITAL_SALUD_09092026.xlsx"
        assert r.nombre_cruce == "CRUCE_CAPITAL_SALUD_09092026.xlsx"

    def test_capital_saca_el_codigo_de_glosa_de_la_descripcion(self):
        import io

        r = svc.procesar(_capital(), _dgh(), fecha="2026-09-09")
        ws = openpyxl.load_workbook(io.BytesIO(r.objeciones_xlsx)).active
        cols = [c.value for c in ws[1]]
        fila = dict(zip(cols, [c.value for c in ws[2]], strict=True))
        assert fila["CRNCONOBJ"] == "SO4201"
        assert fila["SLNSERPRO"] == "FMQ0113"
        assert fila["CTNCENCOS"] is None
        assert fila["CROTIPOBJ"] == 0

    def test_un_pdf_que_no_es_una_objecion(self, tmp_path):
        with pytest.raises(svc.ErrorObjeciones, match="PDF"):
            svc.procesar([b"%PDF-1.4 cualquier cosa"], _dgh(), fecha="2026-09-04")

    def test_las_entidades_de_excel_no_aceptan_dos_archivos(self):
        with pytest.raises(svc.ErrorObjeciones, match="un solo Excel"):
            svc.procesar([_famisanar(), _famisanar()], _dgh(), fecha="2026-09-04")

    def test_vco_no_acepta_un_archivo_ya_armado(self):
        """Si suben el OBJECIONES de 16 columnas en vez del acta, se avisa."""
        ya_armado = _excel(
            "OBJECIONES", list(svc._cargar("organizar_objeciones_vco").COLUMNAS_CARGUE), []
        )
        with pytest.raises(svc.ErrorObjeciones):
            svc.procesar(ya_armado, _dgh(), entidad_id="vco", fecha="2026-09-04")

    def test_el_excel_sale_con_las_16_columnas_y_las_reglas(self):
        import io

        r = svc.procesar(_famisanar(), _dgh(), fecha="2026-09-04")
        ws = openpyxl.load_workbook(io.BytesIO(r.objeciones_xlsx))["OBJECIONES"]
        headers = [c.value for c in ws[1]]
        assert len(headers) == 16 and headers[0] == "CDCONSEC"
        fila = dict(zip(headers, [c.value for c in ws[2]], strict=True))
        assert fila["CTNCENCOS"] is None  # regla fija
        assert fila["CRNCONOBJ"] == "CO0601"
        assert fila["SLNSERPRO"] == "FMQ0113"
        assert fila["CROTIPOBJ"] == 0

    def test_el_cruce_trae_la_hoja_revisar(self):
        import io

        r = svc.procesar(_famisanar(), _dgh(), fecha="2026-09-04")
        wb = openpyxl.load_workbook(io.BytesIO(r.cruce_xlsx))
        assert wb.sheetnames == ["CRUCE", "REVISAR", "RESUMEN"]

    def test_entidad_forzada_a_mano(self):
        r = svc.procesar(_sanitas(), _dgh(), entidad_id="sanitas", fecha="2026-09-04")
        assert r.entidad_id == "sanitas"

    def test_lo_que_no_cruza_va_a_revisar_pero_no_se_borra(self):
        """Regla fija: el archivo lleva el 100% de los renglones. Desde el
        04-11-2026 (regla 3, DGH-06) lo que el cruce no resuelve se completa con un
        servicio de la misma factura, en BAJA, y va igual a REVISAR."""
        entidad = _excel(
            "CONSOLIDADO",
            ["NRO_FACTURA", "CODIGO_DEVOLUCION", "VALOR DEVOLUCION", "OBSERVACION"],
            [
                ["HUS0000548556", "CO0601", 5800, OBS_FAMISANAR],
                ["HUS0000548556", "SO0101", 999999, "Existe ausencia total en la epicrisis"],
            ],
        )
        r = svc.procesar(entidad, _dgh(), fecha="2026-09-04")
        assert r.objeciones == 2  # no se pierde ninguna
        assert r.confianza["SIN CRUCE"] == 0
        assert r.confianza["BAJA"] == 1
        assert r.pendientes == 1
        assert r.revisar[0]["codigo_glosa"] == "SO0101"
        # Nunca vacío (DGH rechaza el archivo así), y siempre de la factura.
        assert r.revisar[0]["codigo_dgh"] in {"FMQ0113", "903883H"}
        assert "COMPLETADO" in r.revisar[0]["aviso"]

    def test_resumen_por_factura(self):
        r = svc.procesar(_famisanar(), _dgh(), fecha="2026-09-04")
        assert r.por_factura[0]["factura"] == "HUS0000548556"
        assert r.por_factura[0]["objeciones"] == 1
        assert r.por_factura[0]["valor"] == 5800
        assert r.por_factura[0]["revisar"] == 0

    def test_resumen_no_lleva_los_archivos(self):
        r = svc.procesar(_famisanar(), _dgh(), fecha="2026-09-04")
        assert "objeciones_xlsx" not in r.resumen()
        assert r.resumen()["objeciones"] == 1


# ─── Casos borde ────────────────────────────────────────────────────────────


class TestCasosBorde:
    def test_sin_archivo_de_la_entidad(self):
        with pytest.raises(svc.ErrorObjeciones, match="Falta el archivo"):
            svc.procesar(b"", _dgh())

    def test_sin_export_del_dgh(self):
        with pytest.raises(svc.ErrorObjeciones, match="export de servicios"):
            svc.procesar(_famisanar(), b"")

    def test_export_del_dgh_que_no_lo_es(self):
        malo = _excel("Hoja1", ["COSA"], [["x"]])
        with pytest.raises(svc.ErrorObjeciones, match="export de servicios del DGH"):
            svc.procesar(_famisanar(), malo)

    def test_archivo_de_la_entidad_sin_renglones(self):
        vacio = _excel(
            "CONSOLIDADO",
            ["NRO_FACTURA", "CODIGO_DEVOLUCION", "VALOR DEVOLUCION", "OBSERVACION"],
            [],
        )
        with pytest.raises(svc.ErrorObjeciones, match="ninguna objeción"):
            svc.procesar(vacio, _dgh())

    def test_archivo_demasiado_grande(self):
        with pytest.raises(svc.ErrorObjeciones, match="pesa más"):
            svc.procesar(b"x" * (svc.MAX_BYTES + 1), _dgh())

    def test_fecha_al_reves(self):
        with pytest.raises(svc.ErrorObjeciones, match="Fecha inválida"):
            svc.procesar(_famisanar(), _dgh(), fecha="04-09-2026")

    def test_sin_fecha_usa_hoy(self):
        from app.core.tz import ahora_bogota

        r = svc.procesar(_famisanar(), _dgh())
        assert r.fecha == ahora_bogota().strftime("%Y-%m-%d")

    def test_sin_fecha_es_hoy_en_bogota_tambien_de_noche(self, monkeypatch):
        """A las 8:30 p. m. de Bogotá ya es mañana en UTC (10-11-2026)."""
        from datetime import datetime, timezone

        from app.core.tz import TZ_BOGOTA

        noche = datetime(2026, 11, 11, 1, 30, tzinfo=timezone.utc).astimezone(TZ_BOGOTA)
        monkeypatch.setattr(svc, "ahora_bogota", lambda: noche)
        r = svc.procesar(_famisanar(), _dgh())
        assert r.fecha == "2026-11-10"
        assert r.nombre_objeciones == "OBJECIONES_FAMISANAR_10112026.xlsx"

    def test_factura_glosada_que_no_esta_en_el_dgh(self):
        """No se inventa el código: el renglón sale igual, con la celda vacía."""
        entidad = _excel(
            "CONSOLIDADO",
            ["NRO_FACTURA", "CODIGO_DEVOLUCION", "VALOR DEVOLUCION", "OBSERVACION"],
            [["HUS0000999999", "CO0601", 5800, OBS_FAMISANAR]],
        )
        r = svc.procesar(entidad, _dgh(), fecha="2026-09-04")
        assert r.objeciones == 1
        assert r.confianza["SIN CRUCE"] == 1
        assert "no está en el export del DGH" in r.revisar[0]["aviso"]

    def test_sin_codigo_en_el_texto_ni_factura_en_el_dgh_la_revision_lo_dice(self):
        """El caso de la prueba en vivo del 10-11-2026: la celda del servicio queda
        vacía (no se inventa) y la pantalla decía «✓ Reglas verificadas». El DGH
        devuelve el archivo así (DGH-06): ahora es una regla incumplida."""
        entidad = _excel(
            "CONSOLIDADO",
            ["NRO_FACTURA", "CODIGO_DEVOLUCION", "VALOR DEVOLUCION", "OBSERVACION"],
            [["HUS0000999999", "SO0101", 25000, "AUD EXTRA - FALTA SOPORTE (ficticio)"]],
        )
        r = svc.procesar(entidad, _dgh(), fecha="2026-09-04")
        assert r.objeciones == 1  # el renglón no se borra
        assert r.por_factura[0]["sin_codigo"] == 1
        assert not r.reglas_ok
        (falla,) = r.fallas_reglas
        assert falla.startswith("SLNSERPRO: 1 renglón(es) sin el código del servicio")
        assert "HUS0000999999" in falla


# ─── Un Excel que el bot no reconoce no apaga el motor ──────────────────────
#
# 24-10-2026. Los bots de consola se despiden con `raise SystemExit("ERROR: …")`
# cuando no reconocen el Excel (el de VCO, si le cambiaron un título o si la
# hoja llegó sin filas). La pantalla corre esos bots dentro del mismo proceso
# del motor, y SystemExit no es un error común: pasaba de largo por el
# `except ValueError` del servicio y por el `except Exception` de la ruta, y
# tumbaba el servidor para todos los que estuvieran trabajando. Ahora es un
# error que el auditor lee en pantalla, con el texto del bot.


def _vco_con_encabezados(encabezados: list[str]) -> bytes:
    fila = ["ACTA-77", "HUS0000548556", 5800, "TA0801", "SE OBJETA", "", "CATETER", 1, 5800, 5800]
    return _excel("Hoja1", encabezados, [fila])


_VCO_VR_GLOSA = [
    "CROOBSERV",
    "NUMERO FACTURA",
    "VR GLOSA",  # el título que el bot espera es «VALOR GLOSA»
    "CODIGO GLOSA ESPECIFICA",
    "OBSERVACION",
    "CODIGO SERVICIO",
    "DESCRIPCION SERVICIO",
    "CANTIDAD",
    "VALOR UNITARIO SERVICIO",
    "VALOR TOTAL SERVICIO",
]


def _excel_sin_filas() -> bytes:
    wb = openpyxl.Workbook()
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


class TestUnExcelQueElBotNoReconoce:
    def test_vco_con_el_encabezado_cambiado_lo_dice_el_bot(self):
        with pytest.raises(svc.ErrorObjeciones) as error:
            svc.procesar(
                _vco_con_encabezados(_VCO_VR_GLOSA), _dgh(), entidad_id="vco", fecha="2026-09-04"
            )
        texto = str(error.value)
        assert "no reconozco el formato del excel" in texto.lower()
        assert "VALOR GLOSA" in texto  # le dice qué columna se esperaba
        assert not texto.startswith("ERROR")  # el «ERROR: » de la consola sobra
        assert "Revise" in texto  # y qué hacer

    def test_vco_sin_filas_lo_dice_el_bot(self):
        with pytest.raises(svc.ErrorObjeciones) as error:
            svc.procesar(_excel_sin_filas(), _dgh(), entidad_id="vco", fecha="2026-09-04")
        texto = str(error.value)
        assert "no tiene filas con datos" in texto
        assert not texto.startswith("ERROR")
        # La carpeta temporal del servidor no le dice nada al auditor.
        assert "objeciones-" not in texto and "glosas_001" not in texto
        assert texto.startswith("El archivo de la entidad")


def _pedir(hacer):
    """Hace la petición, pero no espera para siempre.

    Hasta el 24-10-2026, el SystemExit del bot mataba el servidor de prueba y la
    petición no volvía nunca: la prueba se quedaba colgada en vez de fallar.
    """
    import threading

    resultado: dict = {}

    def correr():
        try:
            resultado["respuesta"] = hacer()
        except BaseException as exc:  # noqa: BLE001 - se le muestra a la prueba
            resultado["error"] = exc

    hilo = threading.Thread(target=correr, daemon=True)
    hilo.start()
    hilo.join(60)
    if hilo.is_alive():
        pytest.fail("La ruta no respondió en 60 s: el bot apagó el servidor.")
    if "error" in resultado:
        raise resultado["error"]
    return resultado["respuesta"]


@pytest.fixture
def cliente_en_disco(tmp_path):
    """La aplicación entera, con su base en un archivo SQLite de verdad."""
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from app.api.deps import get_usuario_actual
    from app.database import Base, get_db
    from app.main import app
    from app.models.db import UsuarioRecord

    engine = create_engine(
        f"sqlite:///{tmp_path / 'motor.db'}", connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    sesion = sessionmaker(bind=engine)()
    auditor = UsuarioRecord(id=7, email="auditor@hus.com", rol="AUDITOR", activo=1)
    app.dependency_overrides[get_db] = lambda: sesion
    app.dependency_overrides[get_usuario_actual] = lambda: auditor
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()
        sesion.close()
        engine.dispose()


class TestLaRutaSigueViva:
    def _subir(self, cliente, entidad: bytes):
        return _pedir(
            lambda: cliente.post(
                "/objeciones-dgh/procesar",
                files={
                    "archivo_entidad": ("glosas.xlsx", entidad),
                    "archivo_dgh": ("dgh.xlsx", _dgh()),
                },
                data={"entidad": "vco", "fecha": "2026-09-04"},
            )
        )

    def test_encabezado_cambiado_es_un_400_y_el_motor_sigue(self, cliente_en_disco):
        r = self._subir(cliente_en_disco, _vco_con_encabezados(_VCO_VR_GLOSA))
        assert r.status_code == 400
        assert "no reconozco el formato del excel" in r.json()["detail"].lower()
        # El motor sigue atendiendo: la siguiente subida, ya buena, sale.
        r = self._subir(cliente_en_disco, _vco())
        assert r.status_code == 200, r.text
        assert r.json()["objeciones"] == 2

    def test_hoja_sin_filas_es_un_400_y_el_motor_sigue(self, cliente_en_disco):
        r = self._subir(cliente_en_disco, _excel_sin_filas())
        assert r.status_code == 400
        assert "no tiene filas con datos" in r.json()["detail"]
        assert _pedir(lambda: cliente_en_disco.get("/objeciones-dgh/entidades")).status_code == 200


# ─── Valores negativos o en cero: se avisan, no se tocan ────────────────────


class TestValoresNegativosOEnCero:
    def _famisanar_con(self, valor) -> bytes:
        return _excel(
            "CONSOLIDADO",
            ["NRO_FACTURA", "CODIGO_DEVOLUCION", "VALOR DEVOLUCION", "OBSERVACION"],
            [["HUS0000548556", "CO0601", valor, OBS_FAMISANAR]],
        )

    def test_un_valor_negativo_deja_un_aviso(self):
        r = svc.procesar(self._famisanar_con(-5800), _dgh(), fecha="2026-09-04")
        aviso = [a for a in r.avisos if "negativo" in a]
        assert len(aviso) == 1
        assert "HUS0000548556" in aviso[0]
        assert "DGH" in aviso[0]

    def test_el_renglon_negativo_no_se_toca(self):
        """Regla 5: ni se borra la fila ni se cambia el valor."""
        r = svc.procesar(self._famisanar_con(-5800), _dgh(), fecha="2026-09-04")
        assert r.objeciones == 1
        assert r.valor_total == -5800
        ws = openpyxl.load_workbook(io.BytesIO(r.objeciones_xlsx))["OBJECIONES"]
        headers = [c.value for c in ws[1]]
        fila = dict(zip(headers, [c.value for c in ws[2]], strict=True))
        assert fila["CROVALOBJ"] == -5800

    def test_un_valor_en_cero_tambien_deja_el_aviso(self):
        r = svc.procesar(self._famisanar_con(0), _dgh(), fecha="2026-09-04")
        assert r.objeciones == 1  # tampoco se saca
        assert any("en cero" in a and "HUS0000548556" in a for a in r.avisos)

    def test_varios_renglones_se_cuentan_y_se_nombran_sus_facturas(self):
        entidad = _excel(
            "CONSOLIDADO",
            ["NRO_FACTURA", "CODIGO_DEVOLUCION", "VALOR DEVOLUCION", "OBSERVACION"],
            [
                ["HUS0000548556", "CO0601", -5800, OBS_FAMISANAR],
                ["HUS0000548556", "CO0601", 5800, OBS_FAMISANAR],
                ["HUS0000999999", "CO0601", -100, OBS_FAMISANAR],
            ],
        )
        r = svc.procesar(entidad, _dgh(), fecha="2026-09-04")
        assert r.objeciones == 3
        aviso = [a for a in r.avisos if "negativo" in a]
        assert aviso == [
            "2 renglones con valor negativo o en cero (facturas HUS0000548556, "
            "HUS0000999999): aclárelos con la entidad antes de subir el archivo a DGH."
        ]

    def test_un_lote_sano_no_lleva_ese_aviso(self):
        r = svc.procesar(_famisanar(), _dgh(), fecha="2026-09-04")
        assert not any("negativo" in a for a in r.avisos)


# ─── El archivo de errores de DGH y los dobles (FAMISANAR, 23-11-2026) ───────


def _errores_dgh(documento: str = "1", valor: str = "5.133,00") -> bytes:
    return _excel(
        "VALIDACIONIMPORTACION",
        ["Documento", "Validacion", "MensajeValidacion", "FilaValidacion"],
        [
            [
                documento,
                f"Detalle Objeción {documento}",
                f"El VALOR OBJECION no puede ser mayor al valor del servicio ({valor}).",
                None,
            ]
        ],
    )


def _dgh_con_copago() -> bytes:
    """El catéter y un insumo que FAMISANAR no glosó; el saldo tiene copago."""
    return _dgh(
        [
            ["FMQ0113", "CATETER INTRAVENOSO 20", "FMQ0113", "", "FMQ0113", "HUS0000548556", 1, 5800, 15000],
            ["FMQ0977", "HUMIFICADOR", "FMQ0977", "", "FMQ0977", "HUS0000548556", 1, 13200, 15000],
        ]
    )  # fmt: skip


class TestLoQueDghNoDejaObjetar:
    def test_con_el_archivo_de_errores_el_total_sigue_siendo_el_glosado(self):
        r = svc.procesar(
            _famisanar(), _dgh_con_copago(), fecha="2026-11-23", errores=[_errores_dgh()]
        )
        assert (r.objeciones, r.valor_total, r.reglas_ok) == (2, 5800, True)
        completado = [f for f in r.revisar if f["aviso"].startswith("COMPLETADO POR EL COPAGO")]
        assert [(f["codigo_dgh"], f["valor"]) for f in completado] == [("FMQ0977", 667)]

    def test_sin_el_archivo_de_errores_solo_se_avisa(self):
        r = svc.procesar(_famisanar(), _dgh_con_copago(), fecha="2026-11-23")
        assert r.valor_total == 5800 and r.objeciones == 1
        assert any(a.startswith("HUS0000548556 tiene copago") for a in r.avisos)

    def test_el_doble_sale_y_se_ve_en_revisar(self):
        entidad = _excel(
            "CONSOLIDADO",
            ["NRO_FACTURA", "CODIGO_DEVOLUCION", "VALOR DEVOLUCION", "OBSERVACION"],
            [["HUS0000548556", "CO0601", 5800, OBS_FAMISANAR]] * 2,
        )
        r = svc.procesar(entidad, _dgh(), fecha="2026-11-23")
        assert (r.objeciones, r.valor_total) == (1, 5800)
        assert sum(f["aviso"].startswith("NO VA EN EL OBJECIONES") for f in r.revisar) == 1
        import openpyxl

        revisar = openpyxl.load_workbook(io.BytesIO(r.cruce_xlsx))["REVISAR"]
        assert any(str(c.value or "").startswith("NO VA EN EL") for c in revisar["N"])

    def test_otra_entidad_no_recibe_el_archivo_de_errores(self):
        with pytest.raises(svc.ErrorObjeciones, match="solo lo usa FAMISANAR"):
            svc.procesar(_sanitas(), _dgh(), fecha="2026-11-23", errores=[_errores_dgh()])

    def test_un_documento_que_no_es_del_lote_se_avisa_y_no_se_usa(self):
        r = svc.procesar(
            _famisanar(), _dgh_con_copago(), fecha="2026-11-23", errores=[_errores_dgh("7")]
        )
        assert r.valor_total == 5800 and r.objeciones == 1
        assert any("trae el documento 7, que no está en este lote" in a for a in r.avisos)
