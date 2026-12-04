"""Los conceptos del DGH que llegan sin Oid no se repiten al subirlos otra vez (02-12-2026).

LO QUE PASÓ. A Yesid le mandaron dos glosas de FAMISANAR (HUS0000577354 y
HUS0000576726) en dos archivos: la lista de Cartera (factura, valor y fechas) y,
aparte, la exportación del DGH de cada factura (hoja «CRRPRECEPCIONOBJECION»), que
es la que trae los conceptos. La importación ya leía esa hoja, pero la exportación
de una sola factura no trae «ListadoConceptos.Oid», que era con lo que el motor
sabía si un concepto ya estaba. Con los archivos reales, en una base de prueba:
subir dos veces la de la HUS0000577354 dejó 14 conceptos y $ 139.400 en una glosa
de 7 y $ 69.700.

LA REGLA. Sin el Oid, un concepto es su causal, su servicio, su centro de costo y su
valor (`huella_del_concepto`). Si la glosa ya tiene uno con esa huella, se actualiza
en vez de crear otro. Cada concepto guardado se toma una sola vez por hoja: dos
renglones iguales del mismo archivo siguen siendo dos conceptos. Y si después llega
el libro de siempre, con el Oid, el concepto sin Oid lo recibe en vez de repetirse.

Los datos son armados con la forma exacta de los archivos reales (los mismos
encabezados, en el mismo orden); las facturas y los consecutivos son inventados.
"""

from __future__ import annotations

from datetime import datetime
from io import BytesIO

import pytest
from openpyxl import Workbook
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import ConceptoGlosaRecord, GlosaRecord
from app.services.recepcion_service import RecepcionService, huella_del_concepto

FACTURA = "HUS0000900354"
CONSECUTIVO = 900696

# La lista de Cartera, con los encabezados del archivo real (GLOSAS_01_DICIEMBRE).
ENCABEZADOS_DE_LA_LISTA = [
    "RESPONSABLE",
    "FECHA ENTREGA",
    "FECHA DE RADICACION",
    "FECHA DE DOCUMENTO (DGH)",
    "FECHA NOTIFICACION OBJECIÓN",
    "EMPRESA",
    "NUMERO DE FACTURA",
    "CONSECUTIVO DGH",
    " VALOR ",
    "FECHA DE VENCIMIENTO",
    "DEVOLUCION\nSI/NO",
    "DIAS \nRADICACION VS RECEPCION",
    "NUMERO RADICADO",
    "REFERENCIA",
    "OBSERVACION TECNICO",
    "TECNICO QUE RECEPCIONO",
    "TIPO DE GLOSA",
]

# La exportación del DGH de una sola factura, con los 26 encabezados del archivo
# real, en su orden. «Oid» es el de la recepción (el mismo en todos los renglones),
# no el del concepto: «ListadoConceptos.Oid» no viene.
ENCABEZADOS_DEL_DGH = [
    "Referencia",
    "FacturaCartera.PlanBeneficio.CodigoNombrePlanBeneficios",
    "FacturaCartera.PlanBeneficio.CodigoNombreContrato",
    "FechaObjecion",
    "FacturaCartera.Tercero.NombreCompletoAN",
    "FacturaCartera.Tercero.Documento",
    "FacturaCartera.Fecha",
    "FacturaCartera.Valor",
    "EstadoActual",
    "Observaciones",
    "Consecutivo",
    "FechaDocumento",
    "FacturaCartera.Factura",
    "EstadoCxCObjecion",
    "TipoObjecionTramite",
    "UsuarioConfirmacion.Nombre",
    "UsuarioCreacion.Nombre",
    "TotalRecepcionLetras",
    "Oid",
    "ListadoConceptos.ValorObjecion",
    "ListadoConceptos.ConceptoObjecion.Codigo",
    "ListadoConceptos.ConceptoObjecion.Nombre",
    "ListadoConceptos.ServicioProductoFactura.Codigo",
    "ListadoConceptos.ServicioProductoFactura.Descripcion",
    "ListadoConceptos.ServicioProductoFactura.CentroCosto.CodigoNombreCentro",
    "ListadoConceptos.Observaciones",
]

DISPOSITIVOS = (
    "Los dispositivos médicos que vienen relacionados o justificados en los soportes "
    "de cobro no están incluidos en la respectiva cobertura"
)
MEDICAMENTOS = (
    "Los medicamentos o APME relacionados en los soportes de cobro no están incluidos "
    "en la respectiva cobertura"
)
URGENCIAS = "730102 - URGENCIAS ADULTOS"

# (valor, causal, nombre de la causal, servicio, descripción, centro de costo)
CONCEPTOS = [
    (1200, "CO0601", DISPOSITIVOS, "FMQ0215-2", "SONDA NELATON 10 FR", URGENCIAS),
    (5800, "CO0601", DISPOSITIVOS, "FMQ0113", "CATETER INTRAVENOSO 20", URGENCIAS),
    (42800, "CO0601", DISPOSITIVOS, "FMQ0158", "EQUIPO DE BOMBA DE INFUSION", URGENCIAS),
    (200, "CO0701", MEDICAMENTOS, "41072-10", "OMEPRAZOL CAP X 20 MG", URGENCIAS),
    (10500, "CO0701", MEDICAMENTOS, "29523-5", "SOLUCION SALINA NORMAL X 500 ML", URGENCIAS),
]
TOTAL = sum(c[0] for c in CONCEPTOS)  # 60.500


@pytest.fixture
def motor():
    eng = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(eng)
    yield eng
    eng.dispose()


@pytest.fixture
def db(motor):
    s = sessionmaker(bind=motor)()
    try:
        yield s
    finally:
        s.close()


def _bytes(wb: Workbook) -> bytes:
    out = BytesIO()
    wb.save(out)
    return out.getvalue()


def _lista(valor: float = TOTAL) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Hoja1"
    ws.append(ENCABEZADOS_DE_LA_LISTA)
    ws.append(
        [
            "EQUIPO ASEGURADORAS",
            datetime(2026, 11, 24),
            datetime(2026, 10, 28),
            datetime(2026, 11, 12),
            datetime(2026, 11, 12),
            "C260043 - ENTIDAD PROMOTORA DE SALUD FAMISANAR S A S  CONTRIBUTIVO",
            FACTURA,
            CONSECUTIVO,
            valor,
            datetime(2026, 12, 2),
            "N",
            10,
            None,
            None,
            None,
            "TECNICO DE PRUEBA",
            "Administrativo",
        ]
    )
    return _bytes(wb)


def _renglon(valor, causal, nombre, servicio, descripcion, centro) -> list:
    return [
        None,
        "C260043 - ENTIDAD PROMOTORA DE SALUD FAMISANAR S A S  CONTRIBUTIVO",
        "C26004 - ENTIDAD PROMOTORA DE SALUD FAMISANAR S A S",
        datetime(2026, 11, 12),
        "ENTIDAD PROMOTORA DE SALUD FAMISANAR SAS",
        "830003564",
        datetime(2026, 10, 17, 7, 19, 3),
        942900,
        "Confirmado",
        None,
        CONSECUTIVO,
        datetime(2026, 11, 12),
        FACTURA,
        "Glosa_Inicial",
        "Administrativo",
        "FPD",
        "FPD",
        "SESENTA MIL QUINIENTOS PESOS",
        642334,  # el Oid de la recepción: el mismo en todos los renglones
        valor,
        causal,
        nombre,
        servicio,
        descripcion,
        centro,
        f"{causal} {nombre} SERVICIO SIN COBERTURA {servicio} {descripcion} "
        f"VALOR UNITARIO FACTURADO POR IPS${valor}_x000d_\n",
    ]


def _del_dgh(conceptos=CONCEPTOS) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "CRRPRECEPCIONOBJECION"
    ws.append(ENCABEZADOS_DEL_DGH)
    for c in conceptos:
        ws.append(_renglon(*c))
    return _bytes(wb)


def _hoja_i_con_oid(conceptos=CONCEPTOS, primer_oid: int = 7_000_001) -> bytes:
    """El libro de siempre: la hoja «I» del DGH, con el Oid de cada concepto."""
    wb = Workbook()
    ws = wb.active
    ws.title = "I"
    ws.append(ENCABEZADOS_DEL_DGH + ["ListadoConceptos.Oid"])
    for k, c in enumerate(conceptos):
        ws.append(_renglon(*c) + [str(primer_oid + k)])
    return _bytes(wb)


def _importar(db, contenido: bytes):
    r = RecepcionService(db).procesar_excel(contenido)
    assert r.errores == [], r.errores
    return r


def _glosa(db) -> GlosaRecord:
    g = db.query(GlosaRecord).filter(GlosaRecord.factura == FACTURA).one()
    return g


def _conceptos(db) -> list[ConceptoGlosaRecord]:
    g = _glosa(db)
    return (
        db.query(ConceptoGlosaRecord)
        .filter(ConceptoGlosaRecord.glosa_id == g.id)
        .order_by(ConceptoGlosaRecord.id)
        .all()
    )


def _suma(db) -> float:
    return sum(c.valor_objetado or 0 for c in _conceptos(db))


# ─────────────────────────── El caso de Yesid ───────────────────────────


class TestLaExportacionDeUnaFactura:
    def test_la_lista_sola_deja_la_glosa_sin_conceptos(self, db):
        """Lo que vio Yesid: «Causal sin nombre», «sin motivo», «sin servicio»."""
        r = _importar(db, _lista())
        assert r.creadas == 1
        assert _conceptos(db) == []

    def test_la_exportacion_le_pone_sus_conceptos(self, db):
        _importar(db, _lista())
        r = _importar(db, _del_dgh())
        assert (r.conceptos_creados, r.conceptos_actualizados) == (len(CONCEPTOS), 0)
        assert r.conceptos_huerfanos == []
        assert r.creadas == 0 and r.total == 0  # no trae glosas nuevas
        assert r.to_dict()["conceptos_facturas"] == [FACTURA]
        assert _suma(db) == TOTAL == _glosa(db).valor_objetado
        cups = sorted(c.cups_codigo for c in _conceptos(db))
        assert cups == sorted(c[3] for c in CONCEPTOS)

    def test_subirla_otra_vez_no_repite_los_conceptos(self, db):
        """Antes: 14 conceptos y el doble de la plata."""
        _importar(db, _lista())
        _importar(db, _del_dgh())
        ids_antes = [c.id for c in _conceptos(db)]

        r = _importar(db, _del_dgh())

        assert (r.conceptos_creados, r.conceptos_actualizados) == (0, len(CONCEPTOS))
        assert [c.id for c in _conceptos(db)] == ids_antes
        assert _suma(db) == TOTAL

    def test_la_tercera_vez_tampoco(self, db):
        _importar(db, _lista())
        for _ in range(3):
            _importar(db, _del_dgh())
        assert len(_conceptos(db)) == len(CONCEPTOS)
        assert _suma(db) == TOTAL

    def test_la_respuesta_del_concepto_no_se_toca(self, db):
        """Lo que el gestor ya contestó en un concepto sigue ahí después de subir
        el archivo otra vez."""
        _importar(db, _lista())
        _importar(db, _del_dgh())
        c = _conceptos(db)[0]
        c.dictamen_html = "<p>Respuesta del gestor</p>"
        c.respondido_por = "gestor@hus.gov.co"
        db.commit()

        _importar(db, _del_dgh())

        db.expire_all()
        c = _conceptos(db)[0]
        assert c.dictamen_html == "<p>Respuesta del gestor</p>"
        assert c.respondido_por == "gestor@hus.gov.co"


class TestDosRenglonesIguales:
    """El DGH puede listar dos veces el mismo servicio con la misma causal y el mismo
    valor (dos unidades, dos días). Son dos conceptos, y siguen siendo dos."""

    REPETIDO = (4200, "CO0701", MEDICAMENTOS, "32606-2", "LACTATO DE RINGER X 500ML", URGENCIAS)

    def test_dos_renglones_iguales_son_dos_conceptos(self, db):
        _importar(db, _lista(valor=8400))
        r = _importar(db, _del_dgh([self.REPETIDO, self.REPETIDO]))
        assert r.conceptos_creados == 2
        assert len(_conceptos(db)) == 2

    def test_y_al_subirlos_otra_vez_siguen_siendo_dos(self, db):
        _importar(db, _lista(valor=8400))
        _importar(db, _del_dgh([self.REPETIDO, self.REPETIDO]))
        r = _importar(db, _del_dgh([self.REPETIDO, self.REPETIDO]))
        assert (r.conceptos_creados, r.conceptos_actualizados) == (0, 2)
        assert len(_conceptos(db)) == 2
        assert _suma(db) == 8400

    def test_un_renglon_igual_de_mas_entra_como_concepto_nuevo(self, db):
        """Cada concepto guardado se toma una sola vez por hoja: si la segunda
        exportación trae un renglón igual de más, ese sí es nuevo."""
        _importar(db, _lista(valor=8400))
        _importar(db, _del_dgh([self.REPETIDO]))
        r = _importar(db, _del_dgh([self.REPETIDO, self.REPETIDO]))
        assert (r.conceptos_creados, r.conceptos_actualizados) == (1, 1)
        assert len(_conceptos(db)) == 2

    def test_el_mismo_servicio_en_otro_centro_de_costo_es_otro_concepto(self, db):
        """Como el lactato de la HUS0000576726: sala de partos y hospitalización."""
        otro_centro = self.REPETIDO[:5] + ("732001 - HOSPITALIZACION GINECOOBSTETRICIA",)
        _importar(db, _lista(valor=8400))
        _importar(db, _del_dgh([self.REPETIDO, otro_centro]))
        r = _importar(db, _del_dgh([self.REPETIDO, otro_centro]))
        assert (r.conceptos_creados, r.conceptos_actualizados) == (0, 2)
        assert len(_conceptos(db)) == 2


class TestElOidQueLlegaDespues:
    def test_el_libro_de_siempre_despues_no_repite_y_pone_el_oid(self, db):
        """Primero la exportación de la factura (sin Oid) y después el libro de
        siempre (hoja I, con Oid): los conceptos reciben su Oid, no se repiten."""
        _importar(db, _lista())
        _importar(db, _del_dgh())
        ids_antes = [c.id for c in _conceptos(db)]

        r = _importar(db, _hoja_i_con_oid())

        assert (r.conceptos_creados, r.conceptos_actualizados) == (0, len(CONCEPTOS))
        conceptos = _conceptos(db)
        assert [c.id for c in conceptos] == ids_antes
        assert sorted(c.oid_dgh for c in conceptos) == [
            str(7_000_001 + k) for k in range(len(CONCEPTOS))
        ]
        assert _suma(db) == TOTAL

    def test_la_exportacion_despues_del_libro_no_le_borra_el_oid(self, db):
        """Al revés: primero el libro con Oid y después la exportación sin Oid."""
        _importar(db, _lista())
        _importar(db, _hoja_i_con_oid())

        r = _importar(db, _del_dgh())

        assert (r.conceptos_creados, r.conceptos_actualizados) == (0, len(CONCEPTOS))
        db.expire_all()
        conceptos = _conceptos(db)
        assert len(conceptos) == len(CONCEPTOS)
        assert all(c.oid_dgh for c in conceptos), [c.oid_dgh for c in conceptos]
        assert all(c.consecutivo_dgh == str(CONSECUTIVO) for c in conceptos)

    def test_un_oid_distinto_no_se_pega_a_un_concepto_que_ya_tiene_otro(self, db):
        """El Oid es del DGH: un concepto con otro Oid es otro concepto, aunque se
        parezca. Se crea, como siempre."""
        _importar(db, _lista())
        _importar(db, _hoja_i_con_oid(primer_oid=7_000_001))
        r = _importar(db, _hoja_i_con_oid(primer_oid=8_000_001))
        assert r.conceptos_creados == len(CONCEPTOS)
        assert len(_conceptos(db)) == 2 * len(CONCEPTOS)


class TestLoQueNoSeAdivina:
    def test_un_valor_distinto_es_otro_concepto(self, db):
        """Sin Oid no hay cómo saber que el DGH corrigió el valor: el renglón con
        otro valor entra como concepto aparte. La cuenta se ve en la ficha."""
        _importar(db, _lista())
        _importar(db, _del_dgh())
        corregido = [(1300,) + CONCEPTOS[0][1:]] + CONCEPTOS[1:]
        r = _importar(db, _del_dgh(corregido))
        assert (r.conceptos_creados, r.conceptos_actualizados) == (1, len(CONCEPTOS) - 1)

    def test_sin_la_glosa_los_conceptos_quedan_huerfanos(self, db):
        """Sin la lista de Cartera antes, no hay glosa a la cual pegarlos."""
        r = _importar(db, _del_dgh())
        assert r.conceptos_creados == 0
        assert len(r.conceptos_huerfanos) == len(CONCEPTOS)
        assert r.to_dict()["conceptos_huerfanos_total"] == len(CONCEPTOS)
        assert r.to_dict()["conceptos_facturas"] == []


class TestLaHuella:
    def test_no_le_importan_los_espacios_las_mayusculas_ni_las_tildes(self):
        assert huella_del_concepto(
            " co0601 ", "fmq0158", "730102 -  Urgencias   Adultos", 42800
        ) == huella_del_concepto("CO0601", "FMQ0158", "730102 - URGENCIAS ADULTOS", 42800.0)
        assert huella_del_concepto("CO0701", "X", "HOSPITALIZACIÓN", 1) == huella_del_concepto(
            "CO0701", "X", "HOSPITALIZACION", 1
        )

    def test_el_valor_cuenta_al_centavo(self):
        assert huella_del_concepto("TA0801", "903828", "", 100) != huella_del_concepto(
            "TA0801", "903828", "", 100.5
        )
        assert huella_del_concepto("TA0801", "903828", "", "100") == huella_del_concepto(
            "TA0801", "903828", "", 100.0
        )

    def test_lo_vacio_no_revienta(self):
        assert huella_del_concepto(None, None, None, None) == ("", "", "", 0)
        assert huella_del_concepto("", "", "", "no es número")[3] == 0


class TestUnaConsultaPorGlosa:
    def test_los_conceptos_guardados_se_leen_una_vez_por_glosa(self, db, motor):
        """Pilar 3: sin consultas dentro del bucle. 40 renglones de la misma glosa
        leen sus conceptos guardados con una sola consulta."""
        muchos = [
            (100 + k, "CO0601", DISPOSITIVOS, f"FMQ{k:04d}", f"DISPOSITIVO {k}", URGENCIAS)
            for k in range(40)
        ]
        _importar(db, _lista(valor=sum(c[0] for c in muchos)))
        _importar(db, _del_dgh(muchos))

        lecturas = []

        def _contar(conn, cursor, sentencia, parametros, contexto, varios):
            s = " ".join(sentencia.split()).lower()
            if s.startswith("select") and "from conceptos_glosa" in s:
                lecturas.append(s)

        event.listen(motor, "before_cursor_execute", _contar)
        try:
            r = _importar(db, _del_dgh(muchos))
        finally:
            event.remove(motor, "before_cursor_execute", _contar)

        assert (r.conceptos_creados, r.conceptos_actualizados) == (0, 40)
        por_glosa = [s for s in lecturas if "conceptos_glosa.glosa_id =" in s]
        assert len(por_glosa) <= 2, por_glosa  # la de la huella y la del texto de la glosa
