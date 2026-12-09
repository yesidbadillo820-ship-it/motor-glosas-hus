"""El Excel del consolidado trae los motivos de TODAS las devoluciones que tuvo
cada factura, aunque hoy ya esté radicada (30-11-2026).

Yesid mandó el historial de la HUS0000591400 en la página y el Excel del 30-11:
«necesito que en excel tambien me salga los motivos de devolcion que tuvo su
concepto». La factura se devolvió el 23-11 («1- NO SE EVIDENCIA HEV / 2- LA
TIPIFICACION FEV NO ES VALIDA PARA DOCUMENTOS PDF, SOLO XML») y el 25-11 se
subsanó. Al subsanar, su observación quedó en «SOPORTES OK», y el Excel solo
traía eso: el motivo de la devolución vivía únicamente en el historial de la
página. En el export del 30-11 pasaba con 1.133 facturas.

Ahora FACTURAS trae al final dos columnas (los motivos, con ronda, fecha y
quién la devolvió, y el concepto de cada una) y hay una hoja nueva, HISTORIAL
DE DEVOLUCIONES, con una fila por devolución. Una devolución que se deshizo con
«Dejar pendiente» no cuenta, igual que en el contador de la factura.
"""

from __future__ import annotations

from datetime import datetime
from io import BytesIO

from openpyxl import load_workbook
from sqlalchemy import event

from app.models.db import FacturaEventoRecord, OficioDevolucionRecord
from app.services import preauditoria_excel as excel
from tests.test_services import test_lo_que_salio_en_la_prueba_de_preauditoria_excel as _base

# La base de prueba y las dos ayudas de la prueba del Excel del 10-11.
db_session = _base.db_session
_oficio, _factura = _base._oficio, _base._factura

MOTIVO_HEV = (
    "1- NO SE EVIDENCIA HEV\n\n2- LA TIPIFICACION FEV NO ES VALIDA PARA DOCUMENTOS PDF, SOLO XML"
)
# Por su título: desde el P-270 (09-12-2026) la hoja FACTURAS va en bloques. Las dos
# siguen siendo las últimas, en el bloque «Lo que escribió el gestor».
COL_MOTIVOS = excel.columna("Motivos de las devoluciones que tuvo")
COL_CONCEPTOS = excel.columna("Concepto (causa) de esas devoluciones")


def _ev(db, f, tipo, cuando, ronda=1, auditor="ELIAS CARVAJAL", motivo=None, obs=None, **extra):
    db.add(
        FacturaEventoRecord(
            factura_id=f.id,
            factura=f.factura,
            tipo_evento=tipo,
            subsanacion_num=ronda - 1,
            ronda=ronda,
            auditor=auditor,
            motivo=motivo,
            observaciones=obs,
            oficio_fhus="FHUS-AS-I01939-26",
            envio="239768",
            creado_en=cuando,
            creado_por="CLAUDIA",
            **extra,
        )
    )


def _subsanada(db, n=1):
    """La HUS0000591400 de la captura: devuelta en la ronda 1, subsanada en la 2."""
    o = _oficio(db)
    f = _factura(
        db,
        n,
        o,
        "RADICAR",
        "SUBSANADA",
        ronda_actual=2,
        num_subsanacion=1,
        num_devoluciones=1,
        observaciones="SOPORTES OK",
        auditor="ELIAS CARVAJAL",
    )
    # La página guarda en UTC: 16:27 es 11:27 a. m. en Colombia.
    _ev(db, f, "ESCRITA", datetime(2026, 11, 20, 16, 4))
    _ev(
        db,
        f,
        "RADICADA",
        datetime(2026, 11, 23, 15, 27),
        auditor="VANESA OSPINA",
        obs="SOPORTES OK",
    )
    _ev(
        db,
        f,
        "REVERTIDA",
        datetime(2026, 11, 23, 16, 56),
        auditor="VANESA OSPINA",
        obs="SOPORTES OK",
    )
    _ev(
        db,
        f,
        "DEVUELTA",
        datetime(2026, 11, 23, 16, 58),
        auditor="VANESA OSPINA",
        motivo=MOTIVO_HEV,
    )
    _ev(db, f, "REINGRESO", datetime(2026, 11, 24, 20, 17), ronda=2, auditor="VANESA OSPINA")
    _ev(db, f, "SUBSANADA", datetime(2026, 11, 25, 19, 57), ronda=2, obs="SOPORTES OK")
    return f


def _libro(db):
    return load_workbook(BytesIO(excel.construir_consolidado_excel(db)))


def _fila(hoja, factura):
    for r in range(5, hoja.max_row + 1):
        if hoja.cell(r, excel.columna("Factura")).value == factura:
            return r
    raise AssertionError(f"{factura} no está en FACTURAS")


def _historial(libro, factura=None):
    hoja = libro["HISTORIAL DE DEVOLUCIONES"]
    filas = [[c.value for c in r] for r in hoja.iter_rows(min_row=5)]
    return [f for f in filas if f[0] and (factura is None or f[0] == factura)]


class TestLaSubsanadaYaNoPierdeSuDevolucion:
    def test_facturas_trae_el_motivo_con_ronda_fecha_y_quien(self, db_session):
        f = _subsanada(db_session)
        db_session.commit()
        hoja = _libro(db_session)["FACTURAS"]
        fila = _fila(hoja, f.factura)
        motivos = hoja.cell(fila, COL_MOTIVOS).value
        assert motivos.startswith("R1 · 23/11/2026 · VANESA OSPINA\n"), motivos
        assert "NO SE EVIDENCIA HEV" in motivos and "SOLO XML" in motivos
        assert hoja.cell(fila, COL_CONCEPTOS).value == "R1: " + excel.OTROS
        # Lo de siempre no cambia: la causa de hoy sigue vacía y la observación,
        # la de hoy (una sola columna desde el P-270).
        assert hoja.cell(fila, excel.columna("Por qué se devolvió (causa)")).value in (None, "")
        assert hoja.cell(fila, excel.columna(excel.OBSERVACION)).value == "SOPORTES OK"

    def test_la_radicacion_que_se_revirtio_no_es_una_devolucion(self, db_session):
        """RADICADA → REVERTIDA → DEVUELTA, como en la captura: cuenta una sola."""
        f = _subsanada(db_session)
        db_session.commit()
        filas = _historial(_libro(db_session), f.factura)
        assert len(filas) == 1
        (
            factura,
            _ent,
            _val,
            ronda,
            cuando,
            quien,
            oficio,
            envio,
            _dev,
            motivo,
            concepto,
            hoy,
            estado,
        ) = filas[0]
        assert (ronda, quien, oficio, envio) == (
            "R1",
            "VANESA OSPINA",
            "FHUS-AS-I01939-26",
            "239768",
        )
        assert cuando.date() == datetime(2026, 11, 23).date()
        assert motivo == MOTIVO_HEV and concepto == excel.OTROS
        assert (hoy, estado) == ("RADICAR", "SUBSANADA")


class TestVariasDevoluciones:
    def test_salen_todas_en_orden_con_su_concepto(self, db_session):
        o = _oficio(db_session)
        f = _factura(
            db_session, 2, o, "DEVUELTA", "NUEVAMENTE_DEVUELTA", ronda_actual=2, num_devoluciones=2
        )
        _ev(db_session, f, "DEVUELTA", datetime(2026, 11, 3, 15, 0), motivo="FALTA EL FURIPS")
        _ev(db_session, f, "REINGRESO", datetime(2026, 11, 10, 15, 0), ronda=2)
        _ev(
            db_session,
            f,
            "NUEVAMENTE_DEVUELTA",
            datetime(2026, 11, 12, 15, 0),
            ronda=2,
            motivo="NO SE EVIDENCIA LA EPICRISIS",
        )
        db_session.commit()
        libro = _libro(db_session)
        hoja = libro["FACTURAS"]
        fila = _fila(hoja, f.factura)
        motivos = hoja.cell(fila, COL_MOTIVOS).value
        assert motivos.index("FURIPS") < motivos.index("EPICRISIS")
        assert "R2 · 12/11/2026" in motivos
        assert hoja.cell(fila, COL_CONCEPTOS).value == (
            "R1: Falta FURIPS o SIRAS\nR2: Falta historia clínica o epicrisis"
        )
        assert [r[3] for r in _historial(libro, f.factura)] == ["R1", "R2"]

    def test_la_devolucion_que_se_deshizo_no_cuenta(self, db_session):
        """«Dejar pendiente» descuenta la devolución del contador: aquí tampoco sale."""
        o = _oficio(db_session)
        f = _factura(db_session, 3, o, "RADICAR", "RADICADA", num_devoluciones=0)
        _ev(db_session, f, "DEVUELTA", datetime(2026, 11, 3, 15, 0), motivo="FALTA EL FURIPS")
        _ev(db_session, f, "REVERTIDA", datetime(2026, 11, 3, 15, 5))
        _ev(db_session, f, "RADICADA", datetime(2026, 11, 3, 15, 10), obs="SOPORTES OK")
        db_session.commit()
        libro = _libro(db_session)
        hoja = libro["FACTURAS"]
        fila = _fila(hoja, f.factura)
        assert hoja.cell(fila, COL_MOTIVOS).value in (None, "")
        assert hoja.cell(fila, COL_CONCEPTOS).value in (None, "")
        assert _historial(libro, f.factura) == []


class TestLoQueTraeCadaDevolucion:
    def test_sin_motivo_usa_la_observacion_y_sin_nada_lo_dice(self, db_session):
        o = _oficio(db_session)
        con_obs = _factura(db_session, 4, o, "DEVUELTA", "DEVUELTA_PEND_SUBSANACION")
        _ev(
            db_session,
            con_obs,
            "DEVUELTA",
            datetime(2026, 11, 3, 15, 0),
            obs="// FALTA EL FURIPS //",
        )
        vacia = _factura(db_session, 5, o, "DEVUELTA", "DEVUELTA_PEND_SUBSANACION")
        _ev(db_session, vacia, "DEVUELTA", datetime(2026, 11, 3, 15, 0))
        db_session.commit()
        libro = _libro(db_session)
        assert _historial(libro, con_obs.factura)[0][9] == "// FALTA EL FURIPS //"
        sin = _historial(libro, vacia.factura)[0]
        assert (sin[9], sin[10]) == ("(sin motivo escrito)", excel.SIN_TEXTO)
        hoja = libro["FACTURAS"]
        assert "(sin motivo escrito)" in hoja.cell(_fila(hoja, vacia.factura), COL_MOTIVOS).value

    def test_trae_el_oficio_de_devolucion_en_que_salio(self, db_session):
        o = _oficio(db_session)
        dev = OficioDevolucionRecord(
            consecutivo="DEV-PRE-AUD-0330-2026", anio=2026, numero=330, oficio_recepcion_id=o.id
        )
        db_session.add(dev)
        db_session.flush()
        f = _factura(db_session, 6, o, "DEVUELTA", "DEVUELTA_PEND_SUBSANACION")
        _ev(
            db_session,
            f,
            "DEVUELTA",
            datetime(2026, 11, 3, 15, 0),
            motivo="FALTA EL FURIPS",
            oficio_devolucion_id=dev.id,
        )
        db_session.commit()
        libro = _libro(db_session)
        assert _historial(libro, f.factura)[0][8] == "DEV-PRE-AUD-0330-2026"
        hoja = libro["FACTURAS"]
        assert "· DEV-PRE-AUD-0330-2026\n" in hoja.cell(_fila(hoja, f.factura), COL_MOTIVOS).value

    def test_un_texto_gigante_no_revienta_la_celda(self):
        """Excel no guarda más de 32.767 letras en una celda."""
        largo = [
            {
                "ronda": r,
                "cuando": None,
                "auditor": "",
                "oficio_devolucion": "",
                "motivo": "X" * 20000,
            }
            for r in (1, 2)
        ]
        texto = excel.devoluciones_en_texto(largo)
        assert len(texto) < 32767 and texto.endswith(
            "[…sigue en la hoja HISTORIAL DE DEVOLUCIONES]"
        )


class TestElLibro:
    def test_las_de_las_devoluciones_van_al_final_y_el_filtro_las_cubre(self, db_session):
        _subsanada(db_session)
        db_session.commit()
        hoja = _libro(db_session)["FACTURAS"]
        assert (COL_MOTIVOS, COL_CONCEPTOS) == (28, 29)
        assert hoja.cell(4, COL_MOTIVOS).value == "Motivos de las devoluciones que tuvo"
        assert hoja.cell(4, COL_CONCEPTOS).value == "Concepto (causa) de esas devoluciones"
        assert hoja.auto_filter.ref.startswith("A4:AC")
        assert hoja.cell(5, COL_MOTIVOS).alignment.wrap_text

    def test_la_hoja_nueva_va_despues_de_las_devueltas(self, db_session):
        _subsanada(db_session)
        db_session.commit()
        nombres = _libro(db_session).sheetnames
        assert (
            nombres.index("HISTORIAL DE DEVOLUCIONES") == nombres.index("DEVUELTAS AL DETALLE") + 1
        )
        assert nombres[-1] == "FACTURAS"

    def test_sin_facturas_el_libro_sale_igual(self, db_session):
        libro = _libro(db_session)
        assert "HISTORIAL DE DEVOLUCIONES" in libro.sheetnames
        assert _historial(libro) == []

    def test_no_hace_una_consulta_por_factura(self, db_session):
        """Con 2 o con 12 facturas devueltas, las mismas consultas a la base."""
        motor = db_session.get_bind()

        def consultas(n_facturas: int, desde: int) -> int:
            o = _oficio(db_session, radicado=f"FHUS-AS-I0{desde}-26")
            for k in range(n_facturas):
                f = _factura(db_session, desde + k, o, "DEVUELTA", "DEVUELTA_PEND_SUBSANACION")
                _ev(
                    db_session,
                    f,
                    "DEVUELTA",
                    datetime(2026, 11, 3, 15, 0),
                    motivo="FALTA EL FURIPS",
                )
            db_session.commit()
            cuenta = []
            escuchar = lambda *a, **k: cuenta.append(1)  # noqa: E731
            event.listen(motor, "before_cursor_execute", escuchar)
            try:
                excel.construir_consolidado_excel(db_session)
            finally:
                event.remove(motor, "before_cursor_execute", escuchar)
            return len(cuenta)

        assert consultas(2, 100) == consultas(10, 200)
