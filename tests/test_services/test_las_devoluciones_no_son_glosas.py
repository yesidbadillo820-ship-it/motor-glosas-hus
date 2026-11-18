"""Las devoluciones del libro no son glosas (18-11-2026, PN-45).

Yesid, al preguntarle si estaba bien contestar como glosa lo marcado como
devolución (P-224): «tiene que identificar las devoluciones y las glosas por eso
el excel biene con sus hojas donde detalla las ratificadas las glosas y las
devoluciones».

Lo que hacía la importación con el libro real del 17-11-2026
(GLOSAS_Y_DEVOLUCIONES, hojas INICIAL, RATIFICADA, DEVOLUCIONES, I, R y D):

- la hoja DEVOLUCIONES (26 facturas) la leía como una hoja de glosas. No
  reconocía su fecha («FECHA NOTIFICACION DEVOLUCION») y sacaba 26 avisos
  «Fila N: fechas VENCE/RECEPCION inválidas»;
- los 26 conceptos de la hoja D (`Factura_Devuelta`, causales DE1601 y DE5601)
  quedaban como «huérfanos». Y si la factura ya tenía una glosa guardada, el
  concepto DE se le colgaba a esa glosa, para que la IA lo contestara.

Aquí el libro es inventado, con los mismos encabezados del real. No hay ningún
dato de pacientes ni de personal.
"""

from __future__ import annotations

from io import BytesIO

import pytest
from openpyxl import Workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import ConceptoGlosaRecord, GlosaRecord
from app.services import recepcion_service as rs
from app.services.recepcion_service import RecepcionService

# Los encabezados, tal como vienen en el libro del 17-11-2026.
INICIAL = [
    "GESTOR",
    "FECHA DE ENTREGA",
    "FECHA RADICACION",
    "FECHA DOCUMENTO DGH",
    "FECHA RECEPCION",
    "ENTIDAD",
    "FACTURA",
    "CONSECUTIVO DGH",
    "VALOR GLOSA",
    "VENCE",
    "DEVOLUCION \nS/N",
    "DIAS \nRADICACION VS RECEPCION",
    "RADICADO",
    "REFERENCIA",
    "OBSERVACION TECNICO",
    "TECNICO QUE RECEPCIONO",
    "TIPO GLOSA",
    "PROFESIONAL(MEDICO)",
]
DEVOLUCIONES = [
    "RESPONSABLE",
    "FECHA ENTREGA",
    "FECHA DE RADICACION",
    "FECHA DE DOCUMENTO (DGH)",
    "FECHA DE FACTURA",
    "FECHA NOTIFICACION DEVOLUCION",
    "EMPRESA",
    "NUMERO DE FACTURA",
    "CONSECUTIVO DGH",
    "VALOR FACTURA",
    "FECHA DE VENCIMIENTO",
    "REFERENCIA",
    "OBSERVACIONES",
    "TECNICO QUE RECEPCIONO",
]
CONCEPTOS = [
    "EstadoCxCObjecion",
    "TipoObjecionTramite",
    "FacturaCartera.Factura",
    "Consecutivo",
    "FacturaCartera.Valor",
    "FacturaCartera.Tercero.Documento",
    "ListadoConceptos.ConceptoObjecion.Codigo",
    "ListadoConceptos.Oid",
    "ListadoConceptos.ConceptoObjecion.Nombre",
    "ListadoConceptos.ServicioProductoFactura.Codigo",
    "ListadoConceptos.ServicioProductoFactura.Descripcion",
    "ListadoConceptos.ValorObjecion",
    "ListadoConceptos.Observaciones",
]
DISPENSARIO = "R240001 - DIRECCION DE SANIDAD EJERCITO - DISPENSARIO MEDICO BUCARAMANGA"
MUTUAL = "S230011 - MUTUAL SER EPS"
DE16 = "La factura corresponde a una persona que pertenecia a otro responsable de pago"
DE56 = "El prestador de servicios de salud radica la factura fuera del plazo"


def _glosa(factura, consecutivo, valor=100000, devolucion="N", entidad=DISPENSARIO):
    return [
        "GESTOR UNO",
        "17/11/2026",
        "20/10/2026",
        "12/11/2026",
        "13/11/2026",
        entidad,
        factura,
        consecutivo,
        valor,
        "04/12/2026",
        devolucion,
        17,
        "",
        "",
        "",
        "TECNICO UNO",
        "Administrativo",
        "",
    ]


def _devolucion(factura, consecutivo, valor=4500000, entidad=MUTUAL):
    return [
        "GESTOR DOS",
        "17/11/2026",
        "01/11/2026",
        "12/11/2026",
        "28/10/2026",
        "13/11/2026",
        entidad,
        factura,
        consecutivo,
        valor,
        "04/12/2026",
        "",
        "",
        "TECNICO UNO",
    ]


def _concepto(estado, factura, consecutivo, codigo, oid, nombre, valor=100000):
    return [
        estado,
        "Administrativo",
        factura,
        consecutivo,
        4500000,
        "900006037",
        codigo,
        oid,
        nombre,
        "890201",
        "CONSULTA DE URGENCIAS",
        valor,
        "Observación de la entidad",
    ]


def _libro(inicial=(), devoluciones=(), hoja_i=(), hoja_d=(), nombre_dev="DEVOLUCIONES") -> bytes:
    wb = Workbook()
    h = wb.active
    h.title = "INICIAL"
    h.append(["ENTREGA GLOSA INICIAL"])  # el título que trae el libro real
    h.append(INICIAL)
    for fila in inicial:
        h.append(fila)
    if devoluciones is not None:
        h = wb.create_sheet(nombre_dev)
        h.append(DEVOLUCIONES)
        for fila in devoluciones:
            h.append(fila)
    h = wb.create_sheet("I")
    h.append(CONCEPTOS)
    for fila in hoja_i:
        h.append(fila)
    if hoja_d:
        h = wb.create_sheet("D")
        h.append(CONCEPTOS)
        for fila in hoja_d:
            h.append(fila)
    salida = BytesIO()
    wb.save(salida)
    return salida.getvalue()


@pytest.fixture
def db():
    motor = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(motor)
    sesion = sessionmaker(bind=motor)()
    yield sesion
    sesion.close()


def _como_el_del_17_11() -> bytes:
    """Dos glosas (una marcada «S»), dos devoluciones con su causal."""
    return _libro(
        inicial=[
            _glosa("HUS0000570001", "200001"),
            _glosa("HUS0000570002", "200002", devolucion="S"),
        ],
        devoluciones=[
            _devolucion("HUS0000560001", "300001"),
            _devolucion("HUS0000560002", "300002", valor=1250000, entidad=DISPENSARIO),
        ],
        hoja_i=[
            _concepto("Glosa_Inicial", "HUS0000570001", "200001", "TA0801", "9001", "Tarifa"),
            _concepto("Glosa_Inicial", "HUS0000570002", "200002", "TA0201", "9002", "Tarifa"),
        ],
        hoja_d=[
            _concepto("Factura_Devuelta", "HUS0000560001", "300001", "DE1601", "9101", DE16),
            _concepto("Factura_Devuelta", "HUS0000560002", "300002", "DE5601", "9102", DE56),
        ],
    )


class TestLaHojaDeDevolucionesNoEsDeGlosas:
    def test_no_sale_un_aviso_de_fechas_por_cada_devolucion(self, db):
        """Las fechas de la hoja están bien: lo que pasaba era que el motor
        buscaba «FECHA RECEPCION» y la hoja trae «FECHA NOTIFICACION DEVOLUCION»."""
        r = RecepcionService(db).procesar_excel(_como_el_del_17_11())
        assert not [e for e in r.errores if "fechas VENCE/RECEPCION" in e], r.errores
        assert r.errores == []

    def test_las_devoluciones_no_entran_a_la_bandeja(self, db):
        r = RecepcionService(db).procesar_excel(_como_el_del_17_11())
        assert (r.total, r.creadas) == (2, 2)
        facturas = {g.factura for g in db.query(GlosaRecord).all()}
        assert facturas == {"HUS0000570001", "HUS0000570002"}

    def test_el_resumen_dice_cuantas_son_y_con_que_causal(self, db):
        d = RecepcionService(db).procesar_excel(_como_el_del_17_11()).to_dict()
        assert d["devoluciones"] == 2
        assert d["devoluciones_aviso"] == (
            "El libro trae 2 devoluciones (hoja DEVOLUCIONES). Causales: DE1601 (1), DE5601 (1). "
            "No son glosas: no entraron a la bandeja y el motor no les arma respuesta de glosa. "
            "Se trabajan aparte."
        )
        assert d["devoluciones_aviso"] in d["advertencias"]

    def test_cada_devolucion_trae_su_fila_su_valor_sus_fechas_y_su_causal(self, db):
        """Cada dato se puede buscar en el libro: la hoja y la fila del Excel."""
        d = RecepcionService(db).procesar_excel(_como_el_del_17_11()).to_dict()
        primera, segunda = d["devoluciones_detalle"]
        assert primera == {
            "hoja": "DEVOLUCIONES",
            "fila": 2,
            "factura": "HUS0000560001",
            "consecutivo": "300001",
            "entidad": MUTUAL,
            "gestor": "GESTOR DOS",
            "valor_factura": 4500000.0,
            "fecha_notificacion": "2026-11-13",
            "vence": "2026-12-04",
            "causal": "DE1601",
            "causal_nombre": DE16,
        }
        assert (segunda["fila"], segunda["causal"], segunda["valor_factura"]) == (
            3,
            "DE5601",
            1250000.0,
        )

    def test_los_conceptos_de_la_hoja_d_no_salen_huerfanos(self, db):
        r = RecepcionService(db).procesar_excel(_como_el_del_17_11())
        assert r.conceptos_huerfanos == []
        assert r.conceptos_creados == 2  # los de las dos glosas, de la hoja I

    def test_la_causal_de_una_devolucion_no_se_le_cuelga_a_una_glosa_de_esa_factura(self, db):
        """Lo más grave: la factura devuelta ya tenía una glosa guardada, y el
        concepto DE1601 se le colgaba a esa glosa. La IA lo habría contestado."""
        servicio = RecepcionService(db)
        servicio.procesar_excel(
            _libro(
                inicial=[_glosa("HUS0000560001", "250000")],
                devoluciones=None,
                hoja_i=[
                    _concepto(
                        "Glosa_Inicial", "HUS0000560001", "250000", "TA0801", "8001", "Tarifa"
                    )
                ],
            )
        )
        db.commit()
        r = RecepcionService(db).procesar_excel(
            _libro(
                devoluciones=[_devolucion("HUS0000560001", "300001")],
                hoja_d=[
                    _concepto("Factura_Devuelta", "HUS0000560001", "300001", "DE1601", "9101", DE16)
                ],
            )
        )
        db.commit()
        codigos = {c.codigo_glosa for c in db.query(ConceptoGlosaRecord).all()}
        assert codigos == {"TA0801"}
        (glosa,) = db.query(GlosaRecord).all()
        assert glosa.consecutivo_dgh == "250000"  # tampoco le cambia el consecutivo
        assert r.to_dict()["devoluciones"] == 1 and r.conceptos_huerfanos == []


class TestComoSeReconoceLaHoja:
    def test_por_su_fecha_aunque_la_hoja_se_llame_de_otra_forma(self, db):
        d = (
            RecepcionService(db)
            .procesar_excel(
                _libro(devoluciones=[_devolucion("HUS0000560001", "300001")], nombre_dev="Hoja3")
            )
            .to_dict()
        )
        assert d["devoluciones"] == 1 and d["errores"] == []

    def test_la_hoja_inicial_no_se_confunde_aunque_traiga_la_columna_devolucion(self, db):
        """«DEVOLUCION S/N» es una columna de la hoja de glosas. El 08-10-2026
        el informe de Y: leía una hoja INICIAL entera como devoluciones por eso."""
        r = RecepcionService(db).procesar_excel(
            _libro(inicial=[_glosa("HUS0000570001", "200001")], devoluciones=None)
        )
        assert (r.creadas, r.to_dict()["devoluciones"]) == (1, 0)

    def test_una_devolucion_que_solo_esta_en_la_hoja_d_tambien_se_cuenta(self, db):
        d = (
            RecepcionService(db)
            .procesar_excel(
                _libro(
                    devoluciones=None,
                    hoja_d=[
                        _concepto(
                            "Factura_Devuelta", "HUS0000560009", "300009", "DE5601", "9109", DE56
                        )
                    ],
                )
            )
            .to_dict()
        )
        assert d["devoluciones"] == 1
        (una,) = d["devoluciones_detalle"]
        assert (una["factura"], una["causal"], una["fila"]) == ("560009", "DE5601", None)

    def test_una_devolucion_sin_su_renglon_en_la_hoja_d_dice_que_no_trae_causal(self, db):
        d = (
            RecepcionService(db)
            .procesar_excel(_libro(devoluciones=[_devolucion("HUS0000560001", "300001")]))
            .to_dict()
        )
        assert d["devoluciones_detalle"][0]["causal"] == ""
        assert "Causales: sin causal en la hoja D (1)." in d["devoluciones_aviso"]
        assert d["devoluciones_aviso"].startswith("El libro trae 1 devolución (hoja DEVOLUCIONES).")

    def test_la_causal_se_cruza_aunque_la_factura_venga_escrita_distinto(self, db):
        """La hoja de Cartera dice HUS0000560001 y el DGH, a veces, HUS560001."""
        d = (
            RecepcionService(db)
            .procesar_excel(
                _libro(
                    devoluciones=[_devolucion("HUS0000560001", "300001")],
                    hoja_d=[
                        _concepto("Factura_Devuelta", "HUS560001", "300001", "DE1601", "9101", DE16)
                    ],
                )
            )
            .to_dict()
        )
        assert d["devoluciones"] == 1 and d["devoluciones_detalle"][0]["causal"] == "DE1601"

    @pytest.mark.parametrize(
        ("estado", "codigo", "es"),
        [
            ("Factura_Devuelta", "DE1601", True),
            ("Factura_Devuelta", "", True),
            ("", "DE5601", True),
            ("Glosa_Inicial", "DE16", True),
            ("Glosa_Inicial", "TA0801", False),
            ("Glosa_Total", "TA0201", False),
            ("Glosa_Ratificada", "SO0101", False),
            # «DE» sola, o una palabra que empieza por DE, no es una causal.
            ("Glosa_Inicial", "DE", False),
            ("Glosa_Inicial", "DEVOLUCION", False),
            ("", "423", False),
        ],
    )
    def test_que_es_un_concepto_de_devolucion(self, estado, codigo, es):
        assert rs.es_concepto_de_devolucion(estado, codigo) is es


class TestLasMarcadasEnLaHojaDeGlosas:
    """En el libro del 17-11, 30 filas de la hoja INICIAL traen «S» en
    «DEVOLUCION S/N» (29 del Dispensario). En el DGH son glosas de tarifas, y
    ninguna está en la hoja DEVOLUCIONES. Qué quiere decir esa marca lo decide
    Cartera (P-227): mientras tanto entran como glosas, como antes, y se dice."""

    def test_entra_como_glosa_con_su_marca(self, db):
        RecepcionService(db).procesar_excel(_como_el_del_17_11())
        db.commit()
        marcada = db.query(GlosaRecord).filter(GlosaRecord.factura == "HUS0000570002").one()
        assert marcada.es_devolucion == "S" and marcada.estado == "RADICADA"

    def test_el_resumen_dice_cuantas_vienen_marcadas(self, db):
        d = RecepcionService(db).procesar_excel(_como_el_del_17_11()).to_dict()
        assert d["marcadas_devolucion_en_glosas"] == 1
        assert d["marcadas_devolucion_aviso"] == (
            "1 fila de la hoja de glosas viene marcada «S» en «DEVOLUCION S/N» (así marca "
            "Cartera lo que tiene como devolución). Entró como glosa, porque viene en la hoja de "
            "glosas y no en la de devoluciones: revísela antes de enviarla."
        )
        assert d["marcadas_devolucion_aviso"] in d["advertencias"]

    def test_con_varias_el_aviso_va_en_plural(self, db):
        d = (
            RecepcionService(db)
            .procesar_excel(
                _libro(
                    inicial=[
                        _glosa("HUS0000570001", "200001", devolucion="S"),
                        _glosa("HUS0000570002", "200002", devolucion="s"),
                        _glosa("HUS0000570003", "200003", devolucion="N"),
                    ],
                    devoluciones=None,
                )
            )
            .to_dict()
        )
        assert d["marcadas_devolucion_en_glosas"] == 2
        assert d["marcadas_devolucion_aviso"].startswith(
            "2 filas de la hoja de glosas vienen marcadas «S»"
        )
        assert d["marcadas_devolucion_aviso"].endswith("revíselas antes de enviarlas.")

    def test_sin_ninguna_no_se_dice_nada(self, db):
        d = (
            RecepcionService(db)
            .procesar_excel(_libro(inicial=[_glosa("HUS0000570001", "200001")], devoluciones=None))
            .to_dict()
        )
        assert d["marcadas_devolucion_en_glosas"] == 0 and d["marcadas_devolucion_aviso"] == ""
        assert d["devoluciones_aviso"] == ""
        assert not [a for a in d["advertencias"] if "evoluc" in a.lower()]


class TestLoQueNoCambia:
    def test_un_libro_sin_devoluciones_se_importa_igual(self, db):
        r = RecepcionService(db).procesar_excel(
            _libro(
                inicial=[_glosa("HUS0000570001", "200001"), _glosa("HUS0000570002", "200002")],
                devoluciones=None,
                hoja_i=[
                    _concepto("Glosa_Inicial", "HUS0000570001", "200001", "TA0801", "9001", "T"),
                    _concepto("Glosa_Total", "HUS0000570002", "200002", "SO0101", "9002", "S"),
                ],
            )
        )
        assert (r.creadas, r.conceptos_creados, r.errores) == (2, 2, [])

    def test_el_concepto_de_una_glosa_sin_su_glosa_sigue_saliendo_huerfano(self, db):
        """Lo que se quitó de los huérfanos es lo de las devoluciones, nada más."""
        r = RecepcionService(db).procesar_excel(
            _libro(
                inicial=[_glosa("HUS0000570001", "200001")],
                devoluciones=None,
                hoja_i=[
                    _concepto("Glosa_Inicial", "HUS0000999999", "999999", "TA0801", "9009", "T")
                ],
            )
        )
        assert len(r.conceptos_huerfanos) == 1
        assert r.conceptos_huerfanos[0]["codigo_glosa"] == "TA0801"
