"""Cuenta la glosa del libro; la del concepto le entrega su respuesta a su concepto (20-11-2026, PN-62).

En el PC, 2.214 glosas contestadas concepto por concepto en «Analizar glosa»
($ 451.451.758) seguían en juego encima de sus 413 glosas del libro
($ 666.552.717): la misma plata contada dos veces. Yesid escogió «La del libro
(Recomendado)».

Lo que se cuida aquí:
- es «del concepto» solo la que cumple las reglas de PN-61 y tiene su glosa del
  libro en el motor; la que tiene otra factura que su concepto no se toca;
- su respuesta pasa al concepto sin pisar la que tenía; de las repetidas, la más
  reciente;
- la glosa del concepto deja de contarse aparte (queda oculta, no se borra), y la
  plata en juego cuenta la glosa una sola vez;
- no se toca la glosa del libro, ni la plata, ni la factura;
- cada cambio queda en «Auditoría», y `deshacer` lo devuelve;
- el comando del PC solo lee sin opciones, y la lista lleva la hora en el nombre.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import AuditLogRecord, ConceptoGlosaRecord, GlosaRecord
from app.services import concepto_en_su_glosa_del_libro as cl

TEXTO = "TA0201\t1234567\tTARIFA DIFERENTE\t906625\tGONADOTROPINA\t$ 9.999\t734005 - LAB"
ESCRITO = "<p>" + "La E.S.E. Hospital Universitario de Santander no acepta la glosa. " * 2 + "</p>"
OTRO_ESCRITO = "<p>" + "Se ratifica la respuesta: el servicio se prestó y se facturó. " * 2 + "</p>"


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


def _libro(db, factura="HUS0000548170", **campos):
    base = dict(
        eps="FAMISANAR EPS",
        paciente="N/A",
        factura=factura,
        codigo_glosa="TA0201",
        valor_objetado=300_000,
        estado="RESPONDIDA",
        fecha_recepcion=datetime(2026, 10, 3),
        consecutivo_dgh="88123",
        modelo_ia="importacion_recepcion",
    )
    base.update(campos)
    g = GlosaRecord(**base)
    db.add(g)
    db.commit()
    return g


def _concepto(db, libro_id, oid="1234567", codigo="TA0201", factura="HUS0000548170", **campos):
    c = ConceptoGlosaRecord(
        glosa_id=libro_id,
        oid_dgh=oid,
        consecutivo_dgh="88123",
        factura=factura,
        codigo_glosa=codigo,
        valor_objetado=9_999,
        **campos,
    )
    db.add(c)
    db.commit()
    return c


def _del_concepto(db, texto=TEXTO, **campos):
    base = dict(
        eps="FAMISANAR EPS",
        paciente="P",
        factura="HUS0000548170",
        codigo_glosa="TA0201",
        valor_objetado=9_999,
        estado="RESPONDIDA",
        dictamen=ESCRITO,
        dictamen_generado_en=datetime(2026, 10, 10, 15, tzinfo=timezone.utc),
        texto_glosa_original=texto,
        fecha_recepcion=datetime(2026, 10, 3),
        modelo_ia="groq/llama",
        auditor_email="gestor@ejemplo.test",
        score=82.0,
    )
    base.update(campos)
    g = GlosaRecord(**base)
    db.add(g)
    db.commit()
    return g


def _union(db, g):
    d = cl.diagnostico(db)
    return next(u for u in d["uniones"] if u["glosa_id"] == g.id)


def _plata_en_juego(db) -> float:
    """La cuenta de la plata en juego: la regla de la bandeja y de «Vencimientos»."""
    from app.repositories.glosa_repository import _NO_OCULTA_POR_DUPLICADA
    from app.services import bandeja_glosas

    filas = (
        db.query(GlosaRecord.valor_objetado)
        .filter(_NO_OCULTA_POR_DUPLICADA)
        .filter(bandeja_glosas.en_juego())
        .all()
    )
    return sum(float(v or 0) for (v,) in filas)


# ── Cuál es «del concepto» ───────────────────────────────────────────────


class TestCualEsDelConcepto:
    def test_la_que_nombra_un_concepto_de_su_libro(self, db):
        libro = _libro(db)
        c = _concepto(db, libro.id)
        g = _del_concepto(db)

        u = _union(db, g)

        assert (u["de_la_glosa"], u["concepto_id"], u["factura"]) == (
            libro.id,
            c.id,
            "HUS0000548170",
        )
        assert u["motivo"] == "" and u["pasa_al_concepto"] is True
        assert u["respuesta"] == cl.PASA_AL_CONCEPTO

    @pytest.mark.parametrize("factura", ["", "N/A", "HUS548170", "548170"])
    def test_sin_factura_o_con_la_del_concepto_en_cualquier_forma(self, db, factura):
        libro = _libro(db)
        _concepto(db, libro.id)
        g = _del_concepto(db, factura=factura)

        assert _union(db, g)["motivo"] == ""

    def test_con_otra_factura_no_se_toca(self, db):
        libro = _libro(db)
        _concepto(db, libro.id)
        g = _del_concepto(db, factura="511001")

        u = _union(db, g)

        assert u["tipo_motivo"] == "OTRA_FACTURA"
        assert u["motivo"] == cl.OTRA_FACTURA.format(suya="511001", del_concepto="HUS0000548170")

    def test_el_numero_de_varias_facturas_no_se_adivina(self, db):
        a = _libro(db)
        b = _libro(db, factura="HUS0000600001", consecutivo_dgh="88124")
        _concepto(db, a.id)
        _concepto(db, b.id, factura="HUS0000600001")
        g = _del_concepto(db, factura="")

        assert _union(db, g)["tipo_motivo"] == "VARIAS_FACTURAS"

    def test_el_concepto_con_otro_codigo_no_se_adivina(self, db):
        libro = _libro(db)
        _concepto(db, libro.id, codigo="SO0101")
        g = _del_concepto(db)

        assert _union(db, g)["tipo_motivo"] == "OTRO_CODIGO"

    def test_la_que_no_nombra_un_concepto_guardado_no_es_del_concepto(self, db):
        libro = _libro(db)
        _concepto(db, libro.id)
        g = _del_concepto(db, texto="TA0201\t7654321\tOTRA COSA")
        libre = _del_concepto(db, texto="texto libre, sin columnas")

        ids = {u["glosa_id"] for u in cl.diagnostico(db)["uniones"]}

        assert g.id not in ids and libre.id not in ids

    def test_la_propia_glosa_del_libro_no(self, db):
        """Una glosa que tiene sus propios conceptos es del libro, aunque su texto
        nombre uno de ellos."""
        libro = _libro(db, texto_glosa_original=TEXTO)
        _concepto(db, libro.id)

        assert cl.diagnostico(db)["uniones"] == []

    @pytest.mark.parametrize("estado", ["RADICADA_EN_EPS", "LEVANTADA", cl.OCULTA])
    def test_la_que_no_esta_en_juego_no(self, db, estado):
        libro = _libro(db)
        _concepto(db, libro.id)
        _del_concepto(db, estado=estado)

        assert cl.diagnostico(db)["uniones"] == []

    def test_la_del_libro_oculta_no(self, db):
        libro = _libro(db, estado=cl.OCULTA)
        _concepto(db, libro.id)
        g = _del_concepto(db)

        assert _union(db, g)["tipo_motivo"] == "LIBRO_OCULTO"

    def test_sin_su_glosa_del_libro_en_el_motor(self, db):
        _concepto(db, 9_999)
        g = _del_concepto(db)

        u = _union(db, g)

        assert u["tipo_motivo"] == "SIN_LIBRO"
        assert u["motivo"] == cl.SIN_LIBRO.format(libro=9_999)

    def test_con_su_glosa_del_libro_ya_cerrada_tambien(self, db):
        """Cuenta la del libro: si ella ya está cerrada, la del concepto tampoco
        queda en juego aparte."""
        libro = _libro(db, estado="RADICADA_EN_EPS")
        _concepto(db, libro.id)
        g = _del_concepto(db)

        u = _union(db, g)

        assert u["motivo"] == "" and u["libro_en_juego"] is False
        assert cl.diagnostico(db)["libro_cerrado"] == 1


# ── La respuesta ─────────────────────────────────────────────────────────


class TestLaRespuesta:
    def test_pasa_al_concepto_si_no_tenia(self, db):
        libro = _libro(db)
        c = _concepto(db, libro.id)
        g = _del_concepto(db)

        r = cl.unir(db, quien="herramienta:prueba")

        assert (r["unidas"], r["respuestas"]) == (1, 1)
        db.refresh(c)
        assert c.dictamen_html == ESCRITO
        assert c.score == 82.0
        assert c.respondido_por == "gestor@ejemplo.test"
        assert c.respondido_en is not None
        db.refresh(g)
        assert g.dictamen == ESCRITO, "la glosa del concepto conserva su escrito"

    def test_no_pisa_la_que_el_concepto_tenia(self, db):
        libro = _libro(db)
        suya = "<p>" + "Respuesta escrita en el concepto de la glosa del libro. " * 2 + "</p>"
        c = _concepto(db, libro.id, dictamen_html=suya)
        g = _del_concepto(db)

        assert _union(db, g)["respuesta"] == cl.YA_TIENE
        r = cl.unir(db, quien="herramienta:prueba")

        assert (r["unidas"], r["respuestas"]) == (1, 0)
        db.refresh(c)
        assert c.dictamen_html == suya
        db.refresh(g)
        assert g.estado == cl.OCULTA

    def test_de_las_repetidas_queda_la_mas_reciente(self, db):
        libro = _libro(db)
        c = _concepto(db, libro.id)
        vieja = _del_concepto(db, dictamen_generado_en=datetime(2026, 10, 10, tzinfo=timezone.utc))
        nueva = _del_concepto(
            db,
            dictamen=OTRO_ESCRITO,
            dictamen_generado_en=datetime(2026, 10, 20, tzinfo=timezone.utc),
        )

        assert _union(db, nueva)["pasa_al_concepto"] is True
        assert _union(db, vieja)["respuesta"] == cl.OTRA_MAS_RECIENTE.format(otra=nueva.id)
        d = cl.diagnostico(db)
        assert (d["pasa_al_concepto"], d["repetidas"]) == (1, 1)

        cl.unir(db, quien="herramienta:prueba")

        db.refresh(c)
        assert c.dictamen_html == OTRO_ESCRITO
        for g in (vieja, nueva):
            db.refresh(g)
            assert g.estado == cl.OCULTA

    def test_sin_escrito_solo_deja_de_contarse(self, db):
        libro = _libro(db)
        c = _concepto(db, libro.id)
        g = _del_concepto(db, dictamen="")

        assert _union(db, g)["respuesta"] == cl.SIN_ESCRITO
        r = cl.unir(db, quien="herramienta:prueba")

        assert (r["unidas"], r["respuestas"]) == (1, 0)
        db.refresh(c)
        assert c.dictamen_html is None


# ── Unir ─────────────────────────────────────────────────────────────────


class TestUnir:
    def test_la_plata_en_juego_cuenta_la_glosa_una_sola_vez(self, db):
        libro = _libro(db)
        _concepto(db, libro.id)
        _del_concepto(db)
        assert _plata_en_juego(db) == 300_000 + 9_999

        cl.unir(db, quien="herramienta:prueba")

        assert _plata_en_juego(db) == 300_000

    def test_no_toca_la_glosa_del_libro_ni_la_plata_ni_la_factura(self, db):
        libro = _libro(db)
        _concepto(db, libro.id)
        g = _del_concepto(db, factura="")

        cl.unir(db, quien="herramienta:prueba")

        db.refresh(libro)
        db.refresh(g)
        assert (libro.estado, libro.valor_objetado, libro.dictamen) == ("RESPONDIDA", 300_000, None)
        assert (g.valor_objetado, g.factura) == (9_999, "")
        assert db.query(GlosaRecord).count() == 2, "no se borra nada"

    def test_lo_anota_en_auditoria(self, db):
        libro = _libro(db)
        c = _concepto(db, libro.id)
        g = _del_concepto(db)

        cl.unir(db, quien="herramienta:prueba")

        notas = {n.campo: n for n in db.query(AuditLogRecord).filter_by(accion=cl.ACCION).all()}
        estado = notas["estado"]
        assert (estado.tabla, estado.registro_id) == ("glosas", g.id)
        assert (estado.valor_anterior, estado.valor_nuevo) == ("RESPONDIDA", cl.OCULTA)
        assert estado.usuario_email == "herramienta:prueba"
        assert estado.detalle == (
            f"Es el concepto 1234567 del DGH de la glosa GL-{libro.id} del libro: cuenta la "
            f"glosa del libro y esta deja de contarse aparte. {cl.QUEDO_EN_EL_CONCEPTO} (PN-62)"
        )
        respuesta = notas["dictamen_html"]
        assert (respuesta.tabla, respuesta.registro_id) == ("conceptos_glosa", c.id)
        assert respuesta.valor_nuevo == f"GL-{g.id}"

    def test_el_piloto_hace_una_sola(self, db):
        libro = _libro(db)
        _concepto(db, libro.id)
        _concepto(db, libro.id, oid="1234568")
        _del_concepto(db)
        _del_concepto(db, texto=TEXTO.replace("1234567", "1234568"))

        r = cl.unir(db, quien="herramienta:prueba", solo_una=True)

        assert (r["unidas"], r["quedan_por_unir"]) == (1, 1)
        assert cl.diagnostico(db)["del_concepto"] == 1

    def test_correrla_otra_vez_no_cambia_nada(self, db):
        libro = _libro(db)
        _concepto(db, libro.id)
        _del_concepto(db)
        cl.unir(db, quien="herramienta:prueba")

        r = cl.unir(db, quien="herramienta:prueba")

        assert r["unidas"] == 0
        assert db.query(AuditLogRecord).filter_by(accion=cl.ACCION).count() == 2

    def test_si_la_cerraron_mientras_tanto_no_se_toca(self, db, monkeypatch):
        libro = _libro(db)
        _concepto(db, libro.id)
        g = _del_concepto(db)
        vistas = cl._todo(db)
        g.estado = "RADICADA_EN_EPS"
        db.commit()
        monkeypatch.setattr(cl, "_todo", lambda _db: vistas)

        r = cl.unir(db, quien="herramienta:prueba")

        assert r["unidas"] == 0
        db.refresh(g)
        assert g.estado == "RADICADA_EN_EPS"

    def test_no_pisa_una_respuesta_que_el_concepto_recibio_mientras_tanto(self, db, monkeypatch):
        libro = _libro(db)
        c = _concepto(db, libro.id)
        _del_concepto(db)
        vistas = cl._todo(db)
        c.dictamen_html = OTRO_ESCRITO
        db.commit()
        monkeypatch.setattr(cl, "_todo", lambda _db: vistas)

        r = cl.unir(db, quien="herramienta:prueba")

        assert (r["unidas"], r["respuestas"]) == (1, 0)
        db.refresh(c)
        assert c.dictamen_html == OTRO_ESCRITO


# ── Deshacer ─────────────────────────────────────────────────────────────


class TestDeshacer:
    def test_devuelve_el_estado_y_suelta_la_respuesta(self, db):
        libro = _libro(db)
        c = _concepto(db, libro.id)
        g = _del_concepto(db)
        cl.unir(db, quien="herramienta:prueba")

        r = cl.deshacer(db, quien="herramienta:prueba")

        assert r == {"devueltas": 1, "respuestas_soltadas": 1}
        db.refresh(g)
        db.refresh(c)
        assert g.estado == "RESPONDIDA"
        assert (c.dictamen_html, c.respondido_en, c.respondido_por) == (None, None, None)
        assert _plata_en_juego(db) == 300_000 + 9_999
        assert db.query(AuditLogRecord).filter_by(accion=cl.ACCION_DESHECHA).count() == 2

    def test_no_suelta_una_respuesta_que_cambiaron_despues(self, db):
        libro = _libro(db)
        c = _concepto(db, libro.id)
        g = _del_concepto(db)
        cl.unir(db, quien="herramienta:prueba")
        c.dictamen_html = OTRO_ESCRITO
        db.commit()

        r = cl.deshacer(db, quien="herramienta:prueba")

        assert r == {"devueltas": 1, "respuestas_soltadas": 0}
        db.refresh(c)
        assert c.dictamen_html == OTRO_ESCRITO
        db.refresh(g)
        assert g.estado == "RESPONDIDA"

    def test_deshacer_dos_veces_no_cambia_nada(self, db):
        libro = _libro(db)
        _concepto(db, libro.id)
        _del_concepto(db)
        cl.unir(db, quien="herramienta:prueba")
        cl.deshacer(db, quien="herramienta:prueba")

        assert cl.deshacer(db, quien="herramienta:prueba") == {
            "devueltas": 0,
            "respuestas_soltadas": 0,
        }

    def test_se_puede_volver_a_unir_y_a_deshacer(self, db):
        libro = _libro(db)
        _concepto(db, libro.id)
        g = _del_concepto(db)
        cl.unir(db, quien="herramienta:prueba")
        cl.deshacer(db, quien="herramienta:prueba")

        assert cl.unir(db, quien="herramienta:prueba")["unidas"] == 1
        assert cl.deshacer(db, quien="herramienta:prueba")["devueltas"] == 1
        db.refresh(g)
        assert g.estado == "RESPONDIDA"

    def test_una_glosa_que_ocultaron_por_otra_razon_no_se_devuelve(self, db):
        """Solo deshace lo suyo: una duplicada que ocultó otra herramienta sigue oculta."""
        libro = _libro(db)
        _concepto(db, libro.id)
        otra = _del_concepto(db, texto="texto libre", estado=cl.OCULTA)

        cl.deshacer(db, quien="herramienta:prueba")

        db.refresh(otra)
        assert otra.estado == cl.OCULTA


def test_la_auditoria_lo_dice_en_claro():
    from app.services.registro_actividad import NOMBRE_DE_LA_ACCION

    assert NOMBRE_DE_LA_ACCION[cl.ACCION] == (
        "Pasó la glosa del concepto a su glosa del libro: deja de contarse aparte"
    )
    assert NOMBRE_DE_LA_ACCION[cl.ACCION_DESHECHA] == (
        "Deshizo el paso de la glosa del concepto a su glosa del libro"
    )


# ── El comando del PC ─────────────────────────────────────────────────────


@pytest.fixture
def comando(db, monkeypatch, capsys, tmp_path):
    import app.database as _database
    from tools import concepto_en_su_glosa_del_libro as herramienta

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
        _concepto(db, libro.id)
        g = _del_concepto(db)
        otra = _del_concepto(db, factura="511001")

        codigo, salida, lista = comando()

        assert codigo == 0 and "Solo se leyó" in salida
        assert "Glosas del concepto, contadas aparte ...... 1  ($ 9.999)" in salida
        assert "Sus glosas del libro (las que cuentan) .... 1  ($ 300.000)" in salida
        assert "No se tocan (van a la lista) .............. 1" in salida
        db.refresh(g)
        assert g.estado == "RESPONDIDA"
        wb = load_workbook(lista)
        assert wb.sheetnames == ["SE UNEN A SU LIBRO", "NO SE TOCAN"]
        fila = list(list(wb["SE UNEN A SU LIBRO"].iter_rows(values_only=True))[1])
        assert fila == [
            f"GL-{g.id}",
            "FAMISANAR EPS",
            "TA0201",
            9999,
            "2026-10-10",
            "1234567",
            "HUS0000548170",
            f"GL-{libro.id}",
            "RESPONDIDA",
            300000,
            cl.PASA_AL_CONCEPTO,
        ]
        no = list(wb["NO SE TOCAN"].iter_rows(values_only=True))[1]
        assert no[0] == f"GL-{otra.id}" and no[5] == "511001"

    def test_el_piloto_hace_una_y_dice_como_mirarla(self, db, comando):
        libro = _libro(db)
        _concepto(db, libro.id)
        g = _del_concepto(db)

        codigo, salida, _ = comando("--piloto")

        assert codigo == 0
        assert (
            f"Glosa del piloto: GL-{g.id}, el concepto 1234567 de la glosa GL-{libro.id} del "
            "libro (factura HUS0000548170)."
        ) in salida
        assert "Glosas que dejan de contarse aparte: 1" in salida
        db.refresh(g)
        assert g.estado == cl.OCULTA

    def test_arreglar_y_deshacer(self, db, comando):
        libro = _libro(db)
        _concepto(db, libro.id)
        g = _del_concepto(db)

        assert comando("--arreglar")[0] == 0
        db.refresh(g)
        assert g.estado == cl.OCULTA

        codigo, salida, _ = comando("--deshacer")

        assert codigo == 0
        assert "Glosas que vuelven a contarse aparte: 1" in salida
        db.refresh(g)
        assert g.estado == "RESPONDIDA"

    def test_dos_opciones_juntas_no_cambian_nada(self, db, comando):
        libro = _libro(db)
        _concepto(db, libro.id)
        g = _del_concepto(db)

        codigo, salida, _ = comando("--arreglar", "--deshacer")

        assert codigo == 2 and "No se cambió nada" in salida
        db.refresh(g)
        assert g.estado == "RESPONDIDA"

    def test_la_lista_va_fuera_del_repositorio_y_lleva_la_hora(self):
        from tools import concepto_en_su_glosa_del_libro as herramienta

        ruta = herramienta.ruta_de_la_lista(datetime(2026, 11, 20, 8, 20))
        assert ruta.name == "CONCEPTO_EN_SU_GLOSA_DEL_LIBRO_20112026_0820.xlsx"
        assert ruta.parent.name == "Documents"
