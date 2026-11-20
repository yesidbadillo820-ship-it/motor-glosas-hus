"""La glosa sin factura toma la del concepto del DGH que nombra su texto (19-11-2026, PN-61).

En el PC, 2.206 de las 2.896 glosas sin factura traían en la segunda columna de
su texto el número interno (Oid) de un concepto del DGH guardado en el motor, de
una sola factura y con el mismo código de glosa. Yesid escogió «Sí, con ensayo y
piloto».

Lo que se cuida aquí:
- la factura se pone solo si el número es el de un concepto guardado, de una sola
  factura y con el mismo código de glosa; si no, no se adivina y se dice por qué;
- la fecha de la glosa del libro se pone si faltaba, salvo que sea posterior al
  escrito o futura (la factura sí);
- cada cambio queda en «Auditoría»; no pisa una factura que alguien puso;
- solo mira las glosas en juego, sin fecha y sin factura;
- el comando del PC solo lee sin opciones, y deja la lista en Excel.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import AuditLogRecord, ConceptoGlosaRecord, GlosaRecord
from app.services import factura_del_concepto_dgh as fc

HOY = date(2026, 11, 19)
TEXTO = "TA0201\t1234567\tTARIFA DIFERENTE\t906625\tGONADOTROPINA\t$ 9.999\t734005 - LAB"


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


def _libro(db, factura="HUS0000548170", fecha=datetime(2026, 10, 3), **campos):
    base = dict(
        eps="FAMISANAR EPS",
        paciente="N/A",
        factura=factura,
        codigo_glosa="TA0201",
        valor_objetado=300_000,
        estado="RADICADA_EN_EPS",
        fecha_recepcion=fecha,
        consecutivo_dgh="88123",
        modelo_ia="importacion_recepcion",
    )
    base.update(campos)
    g = GlosaRecord(**base)
    db.add(g)
    db.commit()
    return g


def _concepto(db, libro, oid="1234567", codigo="TA0201", factura=None):
    c = ConceptoGlosaRecord(
        glosa_id=libro.id,
        oid_dgh=oid,
        consecutivo_dgh="88123",
        factura=factura if factura is not None else libro.factura,
        codigo_glosa=codigo,
    )
    db.add(c)
    db.commit()
    return c


def _sin_factura(db, texto=TEXTO, **campos):
    base = dict(
        eps="FAMISANAR EPS",
        paciente="P",
        factura="",
        codigo_glosa="TA0201",
        valor_objetado=9_999,
        estado="RESPONDIDA",
        dictamen="<p>escrito</p>",
        dictamen_generado_en=datetime(2026, 10, 10, 15, tzinfo=timezone.utc),
        texto_glosa_original=texto,
        modelo_ia="groq/llama",
    )
    base.update(campos)
    g = GlosaRecord(**base)
    db.add(g)
    db.commit()
    return g


def _hallazgo(db, g):
    d = fc.diagnostico(db, hoy=HOY)
    return next(h for h in d["hallazgos"] if h["glosa_id"] == g.id)


class TestLeerElTexto:
    def test_el_numero_de_la_segunda_columna(self):
        assert fc.numero_del_concepto(TEXTO) == "1234567"
        assert fc.numero_del_concepto("TA0201\t 1234567 \tx") == "1234567"

    @pytest.mark.parametrize("texto", ["TA0201 1234567 x", "TA0201\tABC123\tx", "", None, "TA0201"])
    def test_sin_numero_en_la_segunda_columna(self, texto):
        assert fc.numero_del_concepto(texto) is None

    def test_el_codigo_de_la_primera_columna(self):
        assert fc.codigo_de_la_fila("TA 02 01\t1234567") == "TA0201"
        assert fc.codigo_de_la_fila("so4201\tx") == "SO4201"


class TestCuandoSePone:
    def test_la_factura_y_la_fecha_del_libro(self, db):
        libro = _libro(db)
        _concepto(db, libro)
        g = _sin_factura(db)

        h = _hallazgo(db, g)

        assert (h["factura"], h["de_la_glosa"], h["fecha"], h["numero"]) == (
            "HUS0000548170",
            libro.id,
            "2026-10-03",
            "1234567",
        )

    def test_el_numero_con_un_cero_adelante(self, db):
        libro = _libro(db)
        _concepto(db, libro, oid="123456")
        g = _sin_factura(db, texto="TA0201\t0123456\tx")
        assert _hallazgo(db, g)["factura"] == "HUS0000548170"

    def test_la_factura_del_concepto_en_cualquier_forma(self, db):
        libro = _libro(db, factura="HUS548170")
        _concepto(db, libro)
        g = _sin_factura(db)
        assert _hallazgo(db, g)["factura"] == "HUS0000548170"


class TestCuandoNoSePone:
    def test_sin_numero(self, db):
        g = _sin_factura(db, texto="glosa de texto libre sin columnas")
        h = _hallazgo(db, g)
        assert h["factura"] is None and (h["tipo_motivo"], h["motivo"]) == (
            "SIN_NUMERO",
            fc.SIN_NUMERO,
        )

    def test_sin_concepto_con_ese_numero(self, db):
        g = _sin_factura(db)
        h = _hallazgo(db, g)
        assert h["tipo_motivo"] == "SIN_CONCEPTO"
        assert h["motivo"] == (
            "Ningún concepto del DGH guardado en el motor tiene ese número (1234567)."
        )

    def test_el_numero_es_de_varias_facturas(self, db):
        a = _libro(db)
        b = _libro(db, factura="HUS0000548171")
        _concepto(db, a)
        _concepto(db, b)
        g = _sin_factura(db)

        h = _hallazgo(db, g)

        assert h["factura"] is None and h["tipo_motivo"] == "VARIAS_FACTURAS"
        assert "HUS0000548170, HUS0000548171" in h["motivo"]

    def test_el_concepto_tiene_otro_codigo(self, db):
        libro = _libro(db)
        _concepto(db, libro, codigo="SO0101")
        g = _sin_factura(db)

        h = _hallazgo(db, g)

        assert h["factura"] is None and h["tipo_motivo"] == "OTRO_CODIGO"
        assert h["motivo"] == (
            "El concepto 1234567 del DGH tiene otro código de glosa (SO0101); el texto dice TA0201."
        )

    def test_un_concepto_sin_numero_de_factura_no_cuenta(self, db):
        libro = _libro(db)
        _concepto(db, libro, factura="")
        g = _sin_factura(db)
        assert _hallazgo(db, g)["tipo_motivo"] == "SIN_CONCEPTO"


class TestLaFecha:
    def test_posterior_al_escrito_la_factura_si_la_fecha_no(self, db):
        libro = _libro(db, fecha=datetime(2026, 10, 15))
        _concepto(db, libro)
        g = _sin_factura(db)

        h = _hallazgo(db, g)

        assert (h["factura"], h["fecha"]) == ("HUS0000548170", None)
        assert h["sin_fecha_porque"] == (
            "La fecha de la glosa del libro (2026-10-15) es posterior al escrito (2026-10-10): "
            "no se puso."
        )

    def test_futura_la_factura_si_la_fecha_no(self, db):
        libro = _libro(db, fecha=datetime(2026, 12, 1))
        _concepto(db, libro)
        g = _sin_factura(db, dictamen_generado_en=None, creado_en=None)

        h = _hallazgo(db, g)

        assert (h["factura"], h["fecha"]) == ("HUS0000548170", None)
        assert h["sin_fecha_porque"].endswith("es posterior a hoy: no se puso.")

    def test_el_libro_sin_fecha(self, db):
        libro = _libro(db, fecha=None)
        _concepto(db, libro)
        g = _sin_factura(db)

        h = _hallazgo(db, g)

        assert (h["factura"], h["sin_fecha_porque"]) == ("HUS0000548170", fc.LIBRO_SIN_FECHA)


class TestCualesSeMiran:
    def test_solo_las_en_juego_sin_fecha_y_sin_factura(self, db):
        libro = _libro(db)
        _concepto(db, libro)
        sin = _sin_factura(db)
        _sin_factura(db, fecha_recepcion=datetime(2026, 10, 1))
        _sin_factura(db, estado="LEVANTADA")
        _sin_factura(db, factura="HUS0000548170")

        assert [g.id for g in fc.glosas_sin_factura(db)] == [sin.id]

    @pytest.mark.parametrize("factura", ["", "N/A", "  ", None])
    def test_la_factura_vacia_en_cualquier_forma(self, db, factura):
        g = _sin_factura(db, factura=factura)
        assert [x.id for x in fc.glosas_sin_factura(db)] == [g.id]


class TestElDiagnostico:
    def test_cuenta_y_dice_por_que(self, db):
        libro = _libro(db, estado="PENDIENTE")
        _concepto(db, libro)
        _sin_factura(db)  # se encuentra
        _sin_factura(db, texto="texto libre")  # sin número
        _sin_factura(db, texto="TA0201\t7654321\tx")  # sin concepto

        d = fc.diagnostico(db, hoy=HOY)

        assert (d["sin_factura"], d["con_factura"], d["con_fecha"]) == (3, 1, 1)
        assert d["libro_en_juego"] == 1, "la glosa del libro sigue en juego"
        assert d["por_motivo"] == {
            fc.MOTIVOS["SIN_NUMERO"]: 1,
            fc.MOTIVOS["SIN_CONCEPTO"]: 1,
        }

    def test_la_del_libro_ya_cerrada_no_cuenta_como_en_juego(self, db):
        libro = _libro(db)
        _concepto(db, libro)
        _sin_factura(db)
        assert fc.diagnostico(db, hoy=HOY)["libro_en_juego"] == 0

    def test_solo_lee(self, db):
        libro = _libro(db)
        _concepto(db, libro)
        g = _sin_factura(db)
        fc.diagnostico(db, hoy=HOY)
        db.refresh(g)
        assert g.factura == "" and db.query(AuditLogRecord).count() == 0


class TestPonerlas:
    def test_arreglar_pone_factura_y_fecha_y_lo_anota(self, db):
        libro = _libro(db)
        _concepto(db, libro)
        g = _sin_factura(db)

        r = fc.poner_facturas(db, quien="herramienta:prueba", hoy=HOY)

        assert (r["puestas"], r["fechas"], r["glosas"]) == (1, 1, [g.id])
        db.refresh(g)
        assert g.factura == "HUS0000548170"
        assert g.fecha_recepcion == datetime(2026, 10, 3)
        notas = {n.campo: n for n in db.query(AuditLogRecord).all()}
        assert notas["factura"].accion == fc.ACCION
        assert notas["factura"].detalle == (
            "Tomada del concepto 1234567 del DGH, que el texto de la glosa nombra en su "
            f"segunda columna, con el mismo código de glosa; es de la glosa GL-{libro.id} del "
            "libro (PN-61)."
        )
        assert notas["fecha_recepcion"].accion == "FECHA_RECEPCION_DEL_LIBRO"
        assert notas["fecha_recepcion"].detalle == (
            f"Tomada del libro de recepción, por el concepto del DGH: la glosa GL-{libro.id} "
            "entró por ese libro con esa fecha (PN-61)."
        )
        assert {n.usuario_email for n in notas.values()} == {"herramienta:prueba"}

    def test_con_la_fecha_que_no_sirve_pone_solo_la_factura(self, db):
        libro = _libro(db, fecha=datetime(2026, 10, 15))
        _concepto(db, libro)
        g = _sin_factura(db)

        r = fc.poner_facturas(db, quien="x", hoy=HOY)

        db.refresh(g)
        assert (r["puestas"], r["fechas"]) == (1, 0)
        assert g.factura == "HUS0000548170" and g.fecha_recepcion is None
        assert [n.campo for n in db.query(AuditLogRecord).all()] == ["factura"]

    def test_el_piloto_pone_una_sola(self, db):
        libro = _libro(db)
        _concepto(db, libro)
        _concepto(db, libro, oid="7654321")
        a = _sin_factura(db)
        b = _sin_factura(db, texto="TA0201\t7654321\tx")

        r = fc.poner_facturas(db, quien="x", solo_una=True, hoy=HOY)

        assert (r["puestas"], r["glosas"], r["quedan_por_poner"]) == (1, [a.id], 1)
        db.refresh(b)
        assert b.factura == ""

    def test_correrla_otra_vez_no_cambia_nada(self, db):
        libro = _libro(db)
        _concepto(db, libro)
        _sin_factura(db)
        fc.poner_facturas(db, quien="x", hoy=HOY)
        assert fc.poner_facturas(db, quien="x", hoy=HOY)["puestas"] == 0
        assert db.query(AuditLogRecord).count() == 2

    def test_no_pisa_una_factura_que_alguien_puso_mientras_tanto(self, db, monkeypatch):
        libro = _libro(db)
        _concepto(db, libro)
        g = _sin_factura(db)
        vieja = fc.glosas_sin_factura(db)
        g.factura = "HUS0000999999"
        db.commit()
        # Como si la lista se hubiera leído antes de que alguien la escribiera.
        monkeypatch.setattr(fc, "glosas_sin_factura", lambda db: vieja)

        r = fc.poner_facturas(db, quien="x", hoy=HOY)

        db.refresh(g)
        assert g.factura == "HUS0000999999" and r["puestas"] == 0
        assert db.query(AuditLogRecord).count() == 0

    def test_la_auditoria_lo_dice_en_claro(self):
        from app.services.registro_actividad import NOMBRE_DE_LA_ACCION

        assert NOMBRE_DE_LA_ACCION[fc.ACCION] == (
            "Le puso a la glosa la factura del concepto del DGH que nombra su texto"
        )


# ── El comando del PC ─────────────────────────────────────────────────────


@pytest.fixture
def comando(db, monkeypatch, capsys, tmp_path):
    import app.database as _database
    from tools import factura_del_concepto_dgh as herramienta

    monkeypatch.setattr(_database, "SessionLocal", sessionmaker(bind=db.get_bind()))
    lista = tmp_path / "lista.xlsx"

    def correr(*args):
        codigo = herramienta.main(["--lista", str(lista), *args])
        return codigo, capsys.readouterr().out, lista

    return correr


class TestElComando:
    def test_sin_opciones_solo_lee_y_deja_la_lista(self, db, comando):
        from openpyxl import load_workbook

        libro = _libro(db)
        _concepto(db, libro)
        g = _sin_factura(db)
        sin = _sin_factura(db, texto="texto libre")

        codigo, salida, lista = comando()

        assert codigo == 0 and "Solo se leyó" in salida
        assert "Sin factura (y sin fecha) ............... 2  ($ 19.998)" in salida
        assert "Con la factura del concepto del DGH ..... 1  ($ 9.999)" in salida
        db.refresh(g)
        assert g.factura == ""
        wb = load_workbook(lista)
        assert wb.sheetnames == ["CON FACTURA DEL DGH", "SIN FACTURA SEGURA"]
        con = [list(r) for r in wb["CON FACTURA DEL DGH"].iter_rows(values_only=True)]
        assert con[1] == [
            f"GL-{g.id}",
            "FAMISANAR EPS",
            "TA0201",
            9999,
            "2026-10-10",
            "1234567",
            "HUS0000548170",
            f"GL-{libro.id}",
            "2026-10-03",
            None,
        ]
        sin_fila = list(wb["SIN FACTURA SEGURA"].iter_rows(values_only=True))[1]
        assert sin_fila[0] == f"GL-{sin.id}" and sin_fila[5] == fc.SIN_NUMERO

    def test_el_piloto_pone_una_y_dice_cual(self, db, comando):
        libro = _libro(db)
        _concepto(db, libro)
        g = _sin_factura(db)

        codigo, salida, _ = comando("--piloto")

        assert codigo == 0 and f"Glosa del piloto: GL-{g.id}" in salida
        assert "Facturas puestas: 1  (y fechas de recepción: 1)" in salida
        db.refresh(g)
        assert g.factura == "HUS0000548170"

    def test_las_dos_opciones_juntas_no_cambian_nada(self, db, comando):
        libro = _libro(db)
        _concepto(db, libro)
        g = _sin_factura(db)

        codigo, salida, _ = comando("--piloto", "--arreglar")

        assert codigo == 2 and "No se cambió nada" in salida
        db.refresh(g)
        assert g.factura == ""

    def test_la_lista_va_fuera_del_repositorio_y_lleva_la_hora(self):
        """Con la hora: el 19-11-2026, un ensayo corrido después de --arreglar pisó
        la lista de lo que se había cambiado, porque las dos llevaban el día (PN-62)."""
        from tools import factura_del_concepto_dgh as herramienta

        ruta = herramienta.ruta_de_la_lista(datetime(2026, 11, 19, 17, 12))
        assert ruta.name == "FACTURA_DEL_CONCEPTO_DGH_19112026_1712.xlsx"
        assert ruta.parent.name == "Documents"
        otra = herramienta.ruta_de_la_lista(datetime(2026, 11, 19, 17, 40))
        assert otra != ruta
