"""Lo que salió en la prueba de Pre-auditoría, en el Excel y en el PDF (10-11-2026).

Yesid: «dale, arregle los nueve»
(`bitacora/2026-11-10_1724_prueba-y-error-de-pre-auditoria.md`):

7. «Exportar Excel» del consolidado tardaba 75 s con 36.000 facturas: cada
   celda armaba su propia letra y su alineación. Ahora el formato de cada
   columna se arma una vez y las demás celdas lo copian. El libro sale igual.
9. Menores:
   - en ese Excel, lo que guarda la página (en UTC) salía 5 horas adelantado:
     lo registrado después de las 7:00 p. m. quedaba con la fecha del día
     siguiente. Lo que trajo la importación del consolidado histórico, que
     guardó la fecha del Excel tal cual, no se toca;
   - en el PDF del oficio de devolución, el título «F_FACTURA» salía partido
     en dos renglones.
"""

from __future__ import annotations

from datetime import datetime
from io import BytesIO

from openpyxl import load_workbook
from openpyxl.styles import Font
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import (
    FacturaEventoRecord,
    FacturaPreauditoriaRecord,
    OficioRecepcionRecord,
    RadicacionCuentaRecord,
)
from app.services import oficio_devolucion_pdf as pdf
from app.services import preauditoria_excel as excel
from app.services.preauditoria_service import MARCA_IMPORTACION_HISTORICA
from tests.test_api import test_preauditoria as _base

db_session = _base.db_session
# Las columnas de FACTURAS por su título: desde el P-270 (09-12-2026) la hoja va en
# bloques, y nadie cuenta columnas.
COL = excel.columna

RESULTADOS = (
    ("RADICAR", "RADICADA"),
    ("DEVUELTA", "DEVUELTA_PEND_SUBSANACION"),
    ("PENDIENTE", "NUEVA"),
)


def _oficio(db, radicado="FHUS-AS-I00900-26", recibido=None, creado_por="CLAUDIA"):
    o = OficioRecepcionRecord(
        numero_radicado=radicado,
        fecha_recibido=recibido or datetime(2026, 7, 20, 13, 30),
        creado_por=creado_por,
    )
    db.add(o)
    db.flush()
    return o


def _factura(db, n, oficio, resultado="RADICAR", estado="RADICADA", f_factura=None, **extra):
    numero = f"HUS{9100000 + n:010d}"
    db.add(
        RadicacionCuentaRecord(
            factura=numero,
            envio="700001",
            f_recibido=datetime(2026, 7, 21),
            f_factura=f_factura or datetime(2026, 7, 15, 10, 0),
            valor=100000.0 + n,
            nit="900000010",
            entidad="ENTIDAD FICTICIA P EPS",
        )
    )
    datos = {
        "factura": numero,
        "envio_actual": "700001",
        "oficio_actual_id": oficio.id if oficio else None,
        "oficio_fhus": oficio.numero_radicado if oficio else None,
        "f_recibido": oficio.fecha_recibido if oficio else None,
        "estado": estado,
        "resultado_actual": resultado,
        "ronda_actual": 1,
        "num_subsanacion": 0,
        "num_devoluciones": 1 if resultado == "DEVUELTA" else 0,
        "pendiente_subsanacion": 0,
        "auditor": "CLAUDIA" if resultado != "PENDIENTE" else None,
        "motivo_ultima_devolucion": "FALTA LA EPICRISIS" if resultado == "DEVUELTA" else None,
    }
    datos.update(extra)
    f = FacturaPreauditoriaRecord(**datos)
    db.add(f)
    db.flush()
    return f


def _evento(db, f, tipo="ESCRITA", cuando=None, creado_por="CLAUDIA"):
    db.add(
        FacturaEventoRecord(
            factura_id=f.id,
            factura=f.factura,
            tipo_evento=tipo,
            subsanacion_num=0,
            ronda=1,
            auditor="CLAUDIA",
            creado_en=cuando or datetime(2026, 7, 20, 14, 0),
            creado_por=creado_por,
        )
    )


def _consolidado(db, de_cada_una: int):
    """`de_cada_una` facturas radicadas, devueltas y pendientes, en un oficio."""
    o = _oficio(db)
    n = 0
    for _ in range(de_cada_una):
        for resultado, estado in RESULTADOS:
            n += 1
            _evento(db, _factura(db, n, o, resultado, estado))
    db.commit()


def _hoja_facturas(db):
    return load_workbook(BytesIO(excel.construir_consolidado_excel(db)))["FACTURAS"]


def _formato(celda) -> tuple:
    f, a, r = celda.font, celda.alignment, celda.fill
    return (
        f.name,
        f.sz,
        f.b,
        a.horizontal,
        a.vertical,
        a.wrap_text,
        r.fill_type,
        r.fgColor.rgb if r.fill_type else None,
        celda.number_format,
    )


def _otra_base():
    """Una base en memoria aparte, para armar dos consolidados de distinto tamaño."""
    motor = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(motor)
    return motor, sessionmaker(bind=motor)()


class TestElFormatoSeArmaUnaVezPorColumna:
    def _letras_armadas(self, monkeypatch, de_cada_una: int) -> int:
        """Cuántas letras (Font) arma el libro con ese número de facturas."""
        motor, db = _otra_base()
        veces = {"n": 0}

        def contada(*a, **k):
            veces["n"] += 1
            return Font(*a, **k)

        try:
            _consolidado(db, de_cada_una)
            monkeypatch.setattr(excel, "Font", contada)
            excel.construir_consolidado_excel(db)
        finally:
            db.close()
            motor.dispose()
        return veces["n"]

    def test_no_crece_con_el_numero_de_facturas(self, monkeypatch):
        """Antes eran 27 letras por factura: con 120 facturas, 3.078 de más."""
        con_6 = self._letras_armadas(monkeypatch, 2)
        con_120 = self._letras_armadas(monkeypatch, 40)
        assert con_6 > 0
        assert con_120 == con_6


class TestElLibroSaleIgual:
    """La primera fila de cada clase se viste como siempre; las demás copian."""

    def test_cada_fila_lleva_el_formato_de_la_primera_de_su_clase(self, db_session):
        _consolidado(db_session, 12)
        hoja = _hoja_facturas(db_session)
        primera: dict[str, int] = {}
        for fila in range(5, hoja.max_row + 1):
            resultado = hoja.cell(fila, COL("Resultado")).value
            if resultado not in primera:
                primera[resultado] = fila
                continue
            for col in range(1, 28):
                assert _formato(hoja.cell(fila, col)) == _formato(
                    hoja.cell(primera[resultado], col)
                ), (fila, col)
        assert set(primera) == {"RADICAR", "DEVUELTA", "PENDIENTE"}

    def test_el_formato_de_cada_columna_es_el_de_siempre(self, db_session):
        _consolidado(db_session, 12)
        hoja = _hoja_facturas(db_session)
        ultima = hoja.max_row
        assert ultima == 4 + 36
        assert hoja.cell(ultima, 1).font.name == "Arial" and hoja.cell(ultima, 1).font.sz == 9
        assert hoja.cell(ultima, COL("Valor")).number_format == '"$"#,##0'
        for titulo in ("Recibido", "Fecha factura", "Fecha en que se escribió"):
            assert hoja.cell(ultima, COL(titulo)).number_format == "DD/MM/YYYY", titulo
        for titulo in (
            "Entidad",
            "Razón social",
            "Por qué se devolvió (causa)",
            excel.OBSERVACION,
            "Meses desde el egreso (RIPS)",
            "El envío ya venía en otro oficio",
        ):
            assert hoja.cell(ultima, COL(titulo)).alignment.wrap_text, titulo
        for titulo in (
            "Ronda",
            "Subsanaciones",
            "Devoluciones",
            "Días hábiles desde la factura",
            "Días hábiles que tardó Facturación en enviarla",
            excel.PLAZO_RAD,
            excel.PLAZO_FAC,
        ):
            assert hoja.cell(ultima, COL(titulo)).alignment.horizontal == "center", titulo
        assert hoja.cell(ultima, COL("Resultado")).font.b
        assert not hoja.cell(ultima, COL("Estado")).font.b
        # El color del resultado, fila por fila.
        colores = {"DEVUELTA": excel.ROJO, "RADICAR": excel.VERDE, "PENDIENTE": excel.AMBAR}
        for fila in range(5, ultima + 1):
            c = hoja.cell(fila, COL("Resultado"))
            assert c.fill.fgColor.rgb == "00" + colores[c.value], (fila, c.value)

    def test_la_vencida_para_radicar_sale_en_rojo_y_la_otra_no(self, db_session):
        o = _oficio(db_session)
        vieja = _factura(
            db_session, 1, o, "PENDIENTE", "NUEVA", f_factura=datetime(2026, 1, 15, 10, 0)
        )
        nueva = _factura(
            db_session, 2, o, "RADICAR", "RADICADA", f_factura=datetime(2026, 7, 15, 10, 0)
        )
        otra_vieja = _factura(
            db_session, 3, o, "PENDIENTE", "NUEVA", f_factura=datetime(2026, 1, 16, 10, 0)
        )
        for f in (vieja, nueva, otra_vieja):
            _evento(db_session, f)
        db_session.commit()
        hoja = _hoja_facturas(db_session)
        por_factura = {hoja.cell(f, COL("Factura")).value: f for f in range(5, hoja.max_row + 1)}
        for f in (vieja, otra_vieja):
            celda = hoja.cell(por_factura[f.factura], COL(excel.PLAZO_RAD))
            assert celda.value == "VENCIDA"
            assert celda.fill.fgColor.rgb == "00" + excel.ROJO and celda.font.b, f.factura
        celda = hoja.cell(por_factura[nueva.factura], COL(excel.PLAZO_RAD))
        assert celda.fill.fill_type is None and not celda.font.b

    def test_las_devueltas_al_detalle_tambien(self, db_session):
        _consolidado(db_session, 6)
        libro = load_workbook(BytesIO(excel.construir_consolidado_excel(db_session)))
        hoja = libro["DEVUELTAS AL DETALLE"]
        assert hoja.max_row == 4 + 6
        for fila in range(6, hoja.max_row + 1):
            for col in range(1, 10):
                assert _formato(hoja.cell(fila, col)) == _formato(hoja.cell(5, col)), (fila, col)
        assert hoja.cell(hoja.max_row, 6).number_format == '"$"#,##0'
        assert hoja.cell(hoja.max_row, 7).alignment.wrap_text


class TestLaHoraDeLoQueGuardaLaPagina:
    def test_lo_recibido_a_las_7_30_de_la_noche_no_pasa_al_dia_siguiente(self, db_session):
        """La página guarda en UTC: las 7:30 p. m. del 10 son las 00:30 del 11."""
        o = _oficio(db_session, recibido=datetime(2026, 11, 11, 0, 30))
        f = _factura(db_session, 1, o, "PENDIENTE", "NUEVA")
        _evento(db_session, f, cuando=datetime(2026, 11, 11, 0, 40))
        db_session.commit()
        hoja = _hoja_facturas(db_session)
        assert hoja.cell(5, COL("Recibido")).value == datetime(2026, 11, 10, 19, 30)
        assert hoja.cell(5, COL("Fecha en que se escribió")).value == datetime(2026, 11, 10, 19, 40)

    def test_lo_del_consolidado_historico_no_se_corre_un_dia(self, db_session):
        """La importación guardó la fecha del Excel tal cual, sin zona."""
        o = _oficio(
            db_session,
            radicado="HIST-2026-06-01",
            recibido=datetime(2026, 6, 1, 8, 0),
            creado_por=MARCA_IMPORTACION_HISTORICA,
        )
        f = _factura(db_session, 1, o, f_recibido=datetime(2026, 6, 1, 0, 0))
        _evento(
            db_session, f, cuando=datetime(2026, 6, 1, 0, 0), creado_por=MARCA_IMPORTACION_HISTORICA
        )
        db_session.commit()
        hoja = _hoja_facturas(db_session)
        assert hoja.cell(5, COL("Recibido")).value == datetime(2026, 6, 1, 0, 0)
        assert hoja.cell(5, COL("Fecha en que se escribió")).value == datetime(2026, 6, 1, 0, 0)

    def test_la_que_no_esta_en_ningun_oficio_se_deja_como_viene(self, db_session):
        f = _factura(db_session, 1, None, "PENDIENTE", "NUEVA", f_recibido=datetime(2026, 6, 1))
        _evento(db_session, f)
        db_session.commit()
        assert _hoja_facturas(db_session).cell(5, COL("Recibido")).value == datetime(2026, 6, 1)

    def test_las_dos_ayudas(self):
        utc = datetime(2026, 11, 11, 0, 30)
        assert excel._hora_de_colombia(utc) == datetime(2026, 11, 10, 19, 30)
        assert excel._del_proceso(utc, historico=False) == datetime(2026, 11, 10, 19, 30)
        assert excel._del_proceso(utc, historico=True) == utc
        assert excel._hora_de_colombia(None) is None


class TestElOficioDeDevolucion:
    FACTURAS = [
        {
            "envio": "990001",
            "factura": "HUS0009400002",
            "fecha_factura": datetime(2026, 11, 3),
            "valor": 380500,
            "nit": "900000010",
            "entidad": "ENTIDAD FICTICIA P EPS",
            "oficio": "FHUS-AS-I09001-26",
            "auditor_codigo": "radicadevoluciones",
            "motivo_devolucion": "1- FALTA LA AUTORIZACION // 2- LA EPICRISIS NO TRAE FIRMA",
        }
    ]

    def test_el_titulo_f_factura_cabe_en_su_columna(self):
        from reportlab.lib.units import cm
        from reportlab.pdfbase.pdfmetrics import stringWidth

        margenes = 4 + 4  # los de la tabla, a cada lado
        titulo = stringWidth("F_FACTURA", "Helvetica-Bold", 7.5)
        assert pdf.ANCHO_F_FACTURA_CM * cm - margenes >= titulo
        assert 1.75 * cm - margenes < titulo, "con el ancho de antes no cabía"

    def test_en_el_pdf_sale_en_un_solo_renglon(self):
        import pdfplumber

        contenido = pdf.generar_pdf_oficio_devolucion(
            "DEV-PRE-AUD-0089-2026",
            datetime(2026, 11, 10, 17, 4),
            "FHUS-AS-I09001-26",
            self.FACTURAS,
            generado_por="prueba",
            fecha_recibido=datetime(2026, 11, 10, 8, 30),
        )
        with pdfplumber.open(BytesIO(contenido)) as libro:
            texto = libro.pages[0].extract_text()
        assert "No. ENVIO FACTURA F_FACTURA VALOR NIT ENTIDAD OFICIO AUDITOR MOTIVO" in texto
        # Y lo demás sigue en su sitio: el código más largo no se parte.
        assert "radicadevoluciones" in texto and "FHUS-AS-I09001-26" in texto
