"""La fecha de recepción ya no es obligatoria: el motor la toma del libro (19-11-2026, PN-60).

Yesid, después del piloto de la fecha real (PN-53): «quitar lo de las fechas
mejor que no sea obligatorio colocarla en su lugar como yo subo el excel ya
deberia leer la fecha y traerla automaticamente».

Aquí se cuida la búsqueda para UNA glosa, la que se contesta ahora
(`fecha_para`): las mismas reglas de PN-53, con una consulta solo de esa
factura. Las rutas que la usan están en
`tests/test_api/test_la_fecha_de_recepcion_no_se_pide.py`.
"""

from __future__ import annotations

from datetime import date, datetime

import pytest

from app.services import fecha_de_recepcion_del_libro as fr
from tests.test_services.test_fecha_de_recepcion_del_libro import (  # noqa: F401
    HOY,
    _del_libro,
    db,
)


class TestUnaGlosa:
    def test_la_factura_en_cualquier_forma(self, db):  # noqa: F811
        libro = _del_libro(db, factura="HUS548170")

        h = fr.fecha_para(db, factura="HUS0000548170", etapa="INICIAL", hoy=HOY)

        assert (h.fecha, h.como, h.de_la_glosa) == ("2026-10-03", fr.POR_LA_FACTURA, libro.id)

    @pytest.mark.parametrize("factura", ["", None, "N/A", "  "])
    def test_sin_numero_de_factura_no_busca(self, db, factura):  # noqa: F811
        _del_libro(db, factura="")

        h = fr.fecha_para(db, factura=factura, hoy=HOY)

        assert h.fecha is None and h.tipo_motivo == "SIN_FACTURA"

    def test_otra_factura_que_contiene_el_mismo_numero_no_cuenta(self, db):  # noqa: F811
        _del_libro(db, factura="HUS0001548170", fecha=datetime(2026, 9, 1))

        h = fr.fecha_para(db, factura="HUS0000548170", hoy=HOY)

        assert h.fecha is None and h.tipo_motivo == "SIN_LIBRO"

    def test_la_ratificada_no_toma_la_de_la_inicial(self, db):  # noqa: F811
        _del_libro(db, etapa_recepcion="INICIAL", fecha=datetime(2026, 9, 1))
        _del_libro(db, etapa_recepcion="RATIFICADA", fecha=datetime(2026, 10, 3))

        assert fr.fecha_para(db, factura="HUS548170", etapa="RATIFICADA", hoy=HOY).fecha == (
            "2026-10-03"
        )
        assert fr.fecha_para(db, factura="HUS548170", etapa="INICIAL", hoy=HOY).fecha == (
            "2026-09-01"
        )

    def test_con_varias_fechas_desempata_el_codigo_y_si_no_no_adivina(self, db):  # noqa: F811
        _del_libro(db, codigo_glosa="TA0201", fecha=datetime(2026, 10, 3))
        _del_libro(db, codigo_glosa="SO0101", fecha=datetime(2026, 10, 5))

        con_codigo = fr.fecha_para(db, factura="HUS548170", codigo_glosa="TA0201", hoy=HOY)
        sin_codigo = fr.fecha_para(db, factura="HUS548170", hoy=HOY)

        assert (con_codigo.fecha, con_codigo.como) == ("2026-10-03", fr.POR_EL_CODIGO)
        assert sin_codigo.fecha is None and sin_codigo.tipo_motivo == "VARIAS_FECHAS"

    def test_desempata_el_valor_aunque_llegue_como_texto(self, db):  # noqa: F811
        _del_libro(db, valor_objetado=120_000, fecha=datetime(2026, 10, 3))
        _del_libro(db, valor_objetado=900_000, fecha=datetime(2026, 10, 5))

        h = fr.fecha_para(db, factura="HUS548170", valor_objetado="120000", hoy=HOY)

        assert (h.fecha, h.como) == ("2026-10-03", fr.POR_EL_VALOR)

    def test_una_fecha_futura_no_se_toma(self, db):  # noqa: F811
        _del_libro(db, fecha=datetime(2026, 12, 1))
        assert fr.fecha_para(db, factura="HUS548170", hoy=HOY).tipo_motivo == "FECHA_FUTURA"

    def test_la_de_hoy_si(self, db):  # noqa: F811
        _del_libro(db, fecha=datetime(2026, 11, 19))
        assert fr.fecha_para(db, factura="HUS548170", hoy=HOY).fecha == "2026-11-19"

    def test_un_libro_sin_fecha_no_cuenta(self, db):  # noqa: F811
        _del_libro(db, fecha=None)
        assert fr.fecha_para(db, factura="HUS548170", hoy=HOY).tipo_motivo == "SIN_LIBRO"


class TestLaConsultaDeUnaFactura:
    def test_trae_solo_esa_factura(self, db):  # noqa: F811
        a = _del_libro(db, factura="HUS548170")
        b = _del_libro(db, factura="548170")
        _del_libro(db, factura="HUS0000548171")

        assert {c.id for c in fr._del_libro(db, factura="HUS0000548170")["HUS0000548170"]} == {
            a.id,
            b.id,
        }
        assert list(fr._del_libro(db, factura="HUS0000548170")) == ["HUS0000548170"]

    def test_sin_factura_no_consulta_nada(self, db):  # noqa: F811
        _del_libro(db, factura="")
        assert fr._del_libro(db, factura="N/A") == {}


class TestLosTextos:
    def test_la_nota_de_auditoria_dice_la_regla(self):
        h = fr.Hallazgo(
            glosa_id=7,
            factura="HUS0000548170",
            codigo_glosa="TA0201",
            eps="X",
            valor_objetado=1.0,
            escrito="",
            fecha="2026-10-03",
            de_la_glosa=3,
            como=fr.POR_LA_FACTURA,
        )
        nota = fr.nota_de_la_fecha(7, h, quien="auditor@hus.com", regla="PN-60")
        assert (nota.registro_id, nota.valor_nuevo, nota.usuario_email) == (
            7,
            "2026-10-03",
            "auditor@hus.com",
        )
        assert nota.detalle == (
            "Tomada del libro de recepción, por la factura: la glosa GL-3 entró por ese libro "
            "con esa fecha (PN-60)."
        )

    def test_lo_que_se_le_dice_a_quien_contesta(self):
        assert fr.TOMADA_DEL_LIBRO.format(fecha="03/10/2026", de_la_glosa=3) == (
            "La fecha de recepción (03/10/2026) la tomó el motor del libro de recepción: la "
            "glosa GL-3 de esa factura entró por él con esa fecha."
        )
        assert fr.QUEDA_SIN_FECHA.format(motivo=fr.SIN_LIBRO) == (
            "La glosa queda sin fecha de recepción, y sin ella no se le cuenta el plazo. No hay "
            "en el motor una glosa de esa factura que haya entrado por el libro de recepción. "
            "Si la sabe, escríbala en «F. Recepción»."
        )


def test_no_cambia_nada(db):  # noqa: F811
    from app.models.db import AuditLogRecord

    _del_libro(db)
    fr.fecha_para(db, factura="HUS548170", hoy=date(2026, 11, 19))
    assert db.query(AuditLogRecord).count() == 0
