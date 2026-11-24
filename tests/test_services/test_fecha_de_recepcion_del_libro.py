"""La fecha de recepción de verdad, para las glosas que no la tienen (19-11-2026, PN-53).

Yesid, sobre las 3.082 glosas contestadas en «Analizar glosa» sin fecha de
recepción (P-207, punto 2), escogió «Buscarles la fecha real»: «El motor busca
la fecha en los libros de recepción que ya se cargaron y la pone solo donde la
encuentre. A las demás no se les inventa ninguna: quedan en una lista».

Lo que se cuida aquí:
- la fecha sale de una glosa que entró por el libro, con la misma factura (en
  cualquier forma: HUS548170 es HUS0000548170) y la misma etapa;
- una sola fecha se toma; con varias se desempata por el código o el valor, y si
  no, no se adivina;
- no se toma una fecha posterior al escrito ni una futura;
- la fecha guardada a medianoche no se corre un día;
- se anota en el registro, no pisa una fecha que alguien puso, y solo mira las
  glosas en juego.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import AuditLogRecord, GlosaRecord
from app.services import fecha_de_recepcion_del_libro as fr

HOY = date(2026, 11, 19)


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


def _analizada(db, factura="HUS0000548170", codigo="TA0201", valor=300_000.0, **campos):
    """Como las 3.082: contestada en «Analizar glosa», sin fecha de recepción."""
    base = dict(
        eps="MUTUAL SER",
        paciente="P",
        factura=factura,
        codigo_glosa=codigo,
        valor_objetado=valor,
        valor_aceptado=0.0,
        etapa="RESPUESTA A GLOSA",
        estado="RESPONDIDA",
        dictamen="<p>escrito</p>",
        dictamen_generado_en=datetime(2026, 10, 10, 15, 0, tzinfo=timezone.utc),
        modelo_ia="groq/llama",
    )
    base.update(campos)
    g = GlosaRecord(**base)
    db.add(g)
    db.commit()
    return g


def _del_libro(db, factura="HUS548170", fecha=datetime(2026, 10, 3), **campos):
    """Como la deja el importador de recepción: la fecha a medianoche y sin zona."""
    base = dict(
        eps="MUTUAL SER",
        paciente="N/A",
        factura=factura,
        valor_objetado=300_000.0,
        etapa="RESPUESTA A GLOSA",
        estado="PENDIENTE",
        fecha_recepcion=fecha,
        consecutivo_dgh="88123",
        etapa_recepcion="INICIAL",
        modelo_ia="importacion_recepcion",
    )
    base.update(campos)
    g = GlosaRecord(**base)
    db.add(g)
    db.commit()
    return g


def _hallazgo(db, g):
    return fr.buscar(g, fr._del_libro(db), HOY)


class TestDeDondeSaleLaFecha:
    def test_una_sola_fecha_se_toma(self, db):
        g = _analizada(db)
        libro = _del_libro(db)

        h = _hallazgo(db, g)

        assert (h.fecha, h.como, h.de_la_glosa) == ("2026-10-03", fr.POR_LA_FACTURA, libro.id)
        assert h.escrito == "2026-10-10" and h.gemelas == [libro.id]

    def test_la_medianoche_no_se_corre_un_dia(self, db):
        """Pasada a la hora de Bogotá, la medianoche del 3 sería el 2."""
        g = _analizada(db)
        _del_libro(db, fecha=datetime(2026, 10, 3, 0, 0))
        assert _hallazgo(db, g).fecha == "2026-10-03"

    @pytest.mark.parametrize(
        "marca",
        [
            {"consecutivo_dgh": "1", "etapa_recepcion": None, "modelo_ia": "groq"},
            {"consecutivo_dgh": None, "tecnico_recepcion": "T", "etapa_recepcion": None},
            {"consecutivo_dgh": None, "etapa_recepcion": "INICIAL", "modelo_ia": "groq"},
            {
                "consecutivo_dgh": None,
                "etapa_recepcion": None,
                "modelo_ia": "importacion_recepcion",
            },
        ],
    )
    def test_cualquier_marca_del_libro_sirve(self, db, marca):
        g = _analizada(db)
        _del_libro(db, **marca)
        assert _hallazgo(db, g).fecha == "2026-10-03"

    def test_una_glosa_con_fecha_que_no_vino_del_libro_no_cuenta(self, db):
        """Otra «Analizar» de la misma factura, con la fecha escrita a mano."""
        g = _analizada(db)
        _del_libro(db, consecutivo_dgh=None, etapa_recepcion=None, modelo_ia="groq")

        h = _hallazgo(db, g)

        assert h.fecha is None and h.tipo_motivo == "SIN_LIBRO" and h.motivo == fr.SIN_LIBRO


class TestLaEtapa:
    def test_la_respuesta_inicial_no_toma_la_fecha_de_la_ratificada(self, db):
        g = _analizada(db)
        _del_libro(db, etapa_recepcion="RATIFICADA", fecha=datetime(2026, 9, 1))
        assert _hallazgo(db, g).tipo_motivo == "SIN_LIBRO"

    def test_la_ratificada_toma_la_de_su_hoja(self, db):
        g = _analizada(db, etapa="RATIFICACION")
        _del_libro(db, etapa_recepcion="INICIAL", fecha=datetime(2026, 9, 1))
        _del_libro(db, etapa_recepcion="RATIFICADA", fecha=datetime(2026, 10, 3))
        assert _hallazgo(db, g).fecha == "2026-10-03"

    def test_la_del_libro_viejo_sin_hoja_sirve_para_las_dos(self, db):
        g = _analizada(db, etapa="RATIFICACION")
        _del_libro(db, etapa_recepcion=None)
        assert _hallazgo(db, g).fecha == "2026-10-03"


class TestConVariasFechas:
    def test_desempata_el_codigo(self, db):
        g = _analizada(db, codigo="TA0201")
        _del_libro(db, codigo_glosa="TA0201", fecha=datetime(2026, 10, 3))
        _del_libro(db, codigo_glosa="SO0101", fecha=datetime(2026, 10, 5))

        h = _hallazgo(db, g)

        assert (h.fecha, h.como) == ("2026-10-03", fr.POR_EL_CODIGO)

    def test_desempata_el_valor(self, db):
        g = _analizada(db, valor=120_000)
        _del_libro(db, valor_objetado=120_000, fecha=datetime(2026, 10, 3))
        _del_libro(db, valor_objetado=900_000, fecha=datetime(2026, 10, 5))

        h = _hallazgo(db, g)

        assert (h.fecha, h.como) == ("2026-10-03", fr.POR_EL_VALOR)

    def test_sin_desempate_no_se_adivina(self, db):
        g = _analizada(db)
        a = _del_libro(db, fecha=datetime(2026, 10, 3))
        b = _del_libro(db, fecha=datetime(2026, 10, 5))

        h = _hallazgo(db, g)

        assert h.fecha is None and h.tipo_motivo == "VARIAS_FECHAS"
        assert h.motivo == (
            "El libro trae varias fechas para esa factura y no se sabe cuál es: "
            "2026-10-03, 2026-10-05."
        )
        assert h.gemelas == sorted([a.id, b.id])


class TestLoQueNoSeToma:
    def test_una_fecha_posterior_al_escrito(self, db):
        g = _analizada(db)
        _del_libro(db, fecha=datetime(2026, 10, 15))

        h = _hallazgo(db, g)

        assert h.fecha is None and h.tipo_motivo == "DESPUES_DEL_ESCRITO"
        assert "(2026-10-15) es posterior al escrito (2026-10-10)" in h.motivo

    def test_el_mismo_dia_del_escrito_si_sirve(self, db):
        g = _analizada(db)
        _del_libro(db, fecha=datetime(2026, 10, 10))
        assert _hallazgo(db, g).fecha == "2026-10-10"

    def test_una_fecha_futura(self, db):
        g = _analizada(db, dictamen_generado_en=None, creado_en=None)
        _del_libro(db, fecha=datetime(2026, 12, 1))
        assert _hallazgo(db, g).tipo_motivo == "FECHA_FUTURA"


class TestSinNumeroDeFactura:
    """19-11-2026, al correrla en el PC: 2.892 de las 2.921 sin fecha segura no
    tienen número de factura. Sin él, «la misma factura» es cualquier glosa del
    libro que tampoco lo tenga: no se busca, y lo dice."""

    @pytest.mark.parametrize("factura", ["", "N/A", "  ", "n/a"])
    def test_no_toma_la_fecha_de_otra_glosa_del_libro_sin_factura(self, db, factura):
        g = _analizada(db, factura=factura)
        _del_libro(db, factura=factura)

        h = _hallazgo(db, g)

        assert h.fecha is None and h.de_la_glosa is None and h.gemelas == []
        assert (h.tipo_motivo, h.motivo) == ("SIN_FACTURA", fr.SIN_FACTURA)

    def test_una_glosa_del_libro_sin_factura_no_se_usa(self, db):
        _del_libro(db, factura="")
        _del_libro(db, factura="N/A")
        _del_libro(db)
        assert list(fr._del_libro(db)) == ["HUS0000548170"]

    def test_el_diagnostico_lo_cuenta_aparte(self, db):
        _analizada(db, factura="")
        _analizada(db, factura="HUS0000548171")
        _del_libro(db, factura="")

        d = fr.diagnostico(db, hoy=HOY)

        assert d["encontradas"] == 0
        assert d["por_motivo"] == {
            "la glosa no tiene número de factura": 1,
            "no hay glosa del libro con esa factura": 1,
        }

    def test_arreglar_no_le_pone_ninguna(self, db):
        g = _analizada(db, factura="")
        _del_libro(db, factura="")

        assert fr.poner_fechas(db, quien="x", hoy=HOY)["puestas"] == 0
        db.refresh(g)
        assert g.fecha_recepcion is None and db.query(AuditLogRecord).count() == 0


class TestCualesSeMiran:
    def test_solo_las_en_juego_sin_fecha_y_no_ocultas(self, db):
        sin = _analizada(db)
        _analizada(db, factura="HUS0000548171", fecha_recepcion=datetime(2026, 10, 1))
        _analizada(db, factura="HUS0000548172", estado="LEVANTADA")
        _analizada(db, factura="HUS0000548173", estado="DUPLICADA_OCULTA")
        assert [g.id for g in fr.glosas_sin_fecha(db).all()] == [sin.id]


class TestElDiagnostico:
    def test_cuenta_las_encontradas_y_por_que_no_las_demas(self, db):
        _analizada(db)  # se encuentra
        _analizada(db, factura="HUS0000548171")  # sin libro
        _analizada(db, factura="HUS0000548172")
        _del_libro(db, factura="HUS0000548172", fecha=datetime(2026, 10, 3))
        _del_libro(db, factura="HUS0000548172", fecha=datetime(2026, 10, 4))  # varias
        _del_libro(db)

        d = fr.diagnostico(db, hoy=HOY)

        assert (d["sin_fecha"], d["encontradas"], d["no_encontradas"]) == (3, 1, 2)
        assert d["valor_sin_fecha"] == 900_000 and d["valor_encontradas"] == 300_000
        assert d["por_como"][fr.POR_LA_FACTURA] == 1
        assert d["por_motivo"] == {
            fr.MOTIVOS["SIN_LIBRO"]: 1,
            fr.MOTIVOS["VARIAS_FECHAS"]: 1,
        }
        # Recibida el 03-10: los 15 días hábiles se cumplieron hace rato.
        assert d["quedarian_vencidas"] == 1
        assert len(d["hallazgos"]) == 3

    def test_solo_lee(self, db):
        g = _analizada(db)
        _del_libro(db)
        fr.diagnostico(db, hoy=HOY)
        db.refresh(g)
        assert g.fecha_recepcion is None and db.query(AuditLogRecord).count() == 0


class TestPonerLasFechas:
    def test_el_piloto_pone_una_sola(self, db):
        a = _analizada(db)
        b = _analizada(db, factura="HUS0000548171")
        _del_libro(db)
        _del_libro(db, factura="HUS0000548171", fecha=datetime(2026, 10, 4))

        r = fr.poner_fechas(db, quien="herramienta:prueba", solo_una=True, hoy=HOY)

        assert r == {"puestas": 1, "glosas": [a.id], "quedan_por_poner": 1}
        db.refresh(a)
        db.refresh(b)
        assert a.fecha_recepcion.date() == date(2026, 10, 3) and b.fecha_recepcion is None

    def test_arreglar_pone_todas_y_lo_anota(self, db):
        a = _analizada(db)
        sin_libro = _analizada(db, factura="HUS0000548171")
        libro = _del_libro(db)

        r = fr.poner_fechas(db, quien="herramienta:prueba", hoy=HOY)

        assert r["puestas"] == 1
        db.refresh(a)
        db.refresh(sin_libro)
        assert a.fecha_recepcion == datetime(2026, 10, 3)  # a medianoche, como el importador
        assert sin_libro.fecha_recepcion is None
        (nota,) = db.query(AuditLogRecord).all()
        assert (nota.accion, nota.tabla, nota.registro_id, nota.campo) == (
            fr.ACCION,
            "glosas",
            a.id,
            "fecha_recepcion",
        )
        assert (nota.valor_anterior, nota.valor_nuevo) == ("", "2026-10-03")
        assert nota.usuario_email == "herramienta:prueba"
        assert nota.detalle == (
            f"Tomada del libro de recepción, por la factura: la glosa GL-{libro.id} entró "
            "por ese libro con esa fecha (PN-53)."
        )

    def test_correrla_otra_vez_no_cambia_nada(self, db):
        _analizada(db)
        _del_libro(db)
        fr.poner_fechas(db, quien="x", hoy=HOY)

        assert fr.poner_fechas(db, quien="x", hoy=HOY)["puestas"] == 0
        assert db.query(AuditLogRecord).count() == 1

    def test_no_pisa_una_fecha_que_alguien_puso_mientras_tanto(self, db, monkeypatch):
        g = _analizada(db, fecha_recepcion=datetime(2026, 10, 1))
        _del_libro(db)
        # Como si la lista se hubiera leído antes de que alguien la escribiera.
        monkeypatch.setattr(fr, "glosas_sin_fecha", lambda db: db.query(GlosaRecord))

        r = fr.poner_fechas(db, quien="x", hoy=HOY)

        db.refresh(g)
        assert g.fecha_recepcion == datetime(2026, 10, 1)
        assert g.id not in r["glosas"]

    def test_la_auditoria_lo_dice_en_claro(self):
        from app.services.registro_actividad import NOMBRE_DE_LA_ACCION

        assert NOMBRE_DE_LA_ACCION[fr.ACCION] == (
            "Le puso a la glosa la fecha de recepción de su libro"
        )


# ── El comando del PC ─────────────────────────────────────────────────────


@pytest.fixture
def comando(db, monkeypatch, capsys, tmp_path):
    import app.database as _database
    from tools import fecha_de_recepcion_del_libro as herramienta

    monkeypatch.setattr(_database, "SessionLocal", sessionmaker(bind=db.get_bind()))
    lista = tmp_path / "lista.xlsx"

    def correr(*args):
        codigo = herramienta.main(["--lista", str(lista), *args])
        return codigo, capsys.readouterr().out, lista

    return correr


class TestElComando:
    def test_sin_opciones_solo_lee_y_deja_la_lista(self, db, comando):
        from openpyxl import load_workbook

        g = _analizada(db)
        sin = _analizada(db, factura="HUS0000548171")
        libro = _del_libro(db)

        codigo, salida, lista = comando()

        assert codigo == 0 and "Solo se leyó" in salida
        assert "Sin fecha de recepción .................. 2  ($ 600.000)" in salida
        assert "Con fecha en el libro ................... 1  ($ 300.000)" in salida
        db.refresh(g)
        assert g.fecha_recepcion is None
        wb = load_workbook(lista)
        assert wb.sheetnames == ["CON FECHA EN EL LIBRO", "SIN FECHA SEGURA"]
        con = [list(r) for r in wb["CON FECHA EN EL LIBRO"].iter_rows(values_only=True)]
        assert con[1] == [
            f"GL-{g.id}",
            "HUS0000548170",
            "TA0201",
            "MUTUAL SER",
            300000,
            "2026-10-10",
            "2026-10-03",
            fr.POR_LA_FACTURA,
            f"GL-{libro.id}",
        ]
        sin_fila = list(wb["SIN FECHA SEGURA"].iter_rows(values_only=True))[1]
        assert sin_fila[0] == f"GL-{sin.id}" and sin_fila[6] == fr.SIN_LIBRO

    def test_el_piloto_pone_una_y_dice_cual(self, db, comando):
        g = _analizada(db)
        _del_libro(db)

        codigo, salida, _ = comando("--piloto")

        assert codigo == 0 and f"Glosa del piloto: GL-{g.id}" in salida
        db.refresh(g)
        assert g.fecha_recepcion == datetime(2026, 10, 3)

    def test_las_dos_opciones_juntas_no_cambian_nada(self, db, comando):
        g = _analizada(db)
        _del_libro(db)

        codigo, salida, _ = comando("--piloto", "--arreglar")

        assert codigo == 2 and "No se cambió nada" in salida
        db.refresh(g)
        assert g.fecha_recepcion is None

    def test_la_lista_va_fuera_del_repositorio_y_lleva_la_hora(self):
        """Con la hora: el 19-11-2026, un ensayo corrido después de --arreglar pisó
        la lista de lo que se había cambiado, porque las dos llevaban el día (PN-62)."""
        from tools import fecha_de_recepcion_del_libro as herramienta

        ruta = herramienta.ruta_de_la_lista(datetime(2026, 11, 19, 17, 12))
        assert ruta.name == "FECHAS_RECEPCION_DEL_LIBRO_19112026_1712.xlsx"
        assert ruta.parent.name == "Documents"
        otra = herramienta.ruta_de_la_lista(datetime(2026, 11, 19, 17, 40))
        assert otra != ruta


class TestConElImportadorDeVerdad:
    """La glosa del libro la crea el importador de recepción, con sus marcas."""

    def test_encuentra_la_fecha_que_dejo_el_libro(self, db):
        from app.services.recepcion_service import RecepcionService
        from tests.test_services.test_recepcion_dice_la_fila_real import (
            _fila,
            _libro_con_titulo,
        )

        # Contestada antes en «Analizar», sin fecha, con la factura escrita corta.
        g = _analizada(db, factura="HUS700001", valor=125_000)
        r = RecepcionService(db).procesar_excel(
            _libro_con_titulo([_fila("HUS0000700001", "300001", 125000, recepcion="15/04/2026")])
        )
        assert r.creadas == 1
        db.refresh(g)
        assert g.fecha_recepcion is None, "el importador no tocó la glosa de «Analizar»"

        h = _hallazgo(db, g)

        assert (h.fecha, h.como) == ("2026-04-15", fr.POR_LA_FACTURA)
        fr.poner_fechas(db, quien="x", hoy=HOY)
        db.refresh(g)
        assert g.fecha_recepcion.date() == date(2026, 4, 15)
