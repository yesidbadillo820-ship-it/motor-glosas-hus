"""La factura sale una vez en la bandeja, con lo último de cada concepto (PN-82).

23-11-2026. La HUS0000574652 (SURA ARL, tres conceptos del DGH) salía tres veces
en la bandeja: su glosa del libro y dos glosas que había creado «Analizar». El
lote creó otras tres. Yesid: «me sale tres veces en la bandeja deberia ser una
sola asi yo la hubiese reanalizado mil veces asi la hubiera subido por error 10
veces el motor debe reconocer la factura no duplicarla y siempre dejar el
concepto mas reciente».

Aquí, con una factura inventada parecida (ninguna cifra, nombre ni texto es de
un paciente):
  - el mismo concepto analizado varias veces deja UNA glosa que lo contesta,
    oculta, y el concepto con el escrito más reciente;
  - la bandeja muestra la glosa del libro, una vez;
  - las que ya salían aparte con el mismo texto se ocultan; si dos conceptos dan
    el mismo texto, no se adivina;
  - lo que se le cambia después al escrito pasa al concepto;
  - la glosa del libro queda RESPONDIDA cuando todos sus conceptos tienen
    respuesta, y LISTO solo si todos lo están;
  - el PDF de la glosa del libro y el consolidado del lote no dicen que falta un
    concepto que sí va, y salen con la entidad de la glosa del libro.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.routers import analizar as router
from app.database import Base
from app.models.db import AuditLogRecord, ConceptoGlosaRecord, GlosaRecord
from app.models.schemas import GlosaInput, GlosaResult
from app.services import bandeja_glosas, respuesta_del_concepto

RAIZ = Path(__file__).resolve().parents[2]
FACTURA = "HUS0000990001"
ENTIDAD = "SEGUROS DE VIDA DE PRUEBA S.A. ARL"
OCULTA = "DUPLICADA_OCULTA"
USUARIO = SimpleNamespace(
    id=7, email="gestor@prueba.local", nombre="GESTOR DE PRUEBA", rol="AUDITOR"
)
COORDINADOR = SimpleNamespace(
    id=1, email="coord@prueba.local", nombre="COORD", rol="SUPER_ADMIN", equipo=None
)

CONCEPTOS = [
    # código, nombre, CUPS, servicio, valor, motivo de la entidad, Oid del DGH
    ("CL0101", "Estancia", "S12101", "SALA DE OBSERVACION", 210100.0, "NO JUSTIFICA LA OBSERVACION", "70001"),
    ("CL0801", "Laboratorio", "906915", "PRUEBA NO TREPONEMICA", 26700.0, "NO PERTINENTE", "70002"),
    ("CL0801", "Laboratorio", "906915", "PRUEBA NO TREPONEMICA", 26700.0, "NO PERTINENTE", "70003"),
]  # fmt: skip


def _texto_de_la_caja(c: ConceptoGlosaRecord) -> str:
    """El que arma la caja de conceptos de la pantalla (`cargarConceptoDeFactura`)."""
    return " - ".join(
        [
            c.codigo_glosa,
            c.nombre_glosa,
            "CUPS " + c.cups_codigo,
            c.cups_descripcion,
            f"Valor objetado: $ {int(c.valor_objetado):,}".replace(",", "."),
            c.observacion_eps,
        ]
    )


@pytest.fixture()
def db():
    motor = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=motor)
    ses = sessionmaker(bind=motor, autoflush=False, autocommit=False)()
    yield ses
    ses.close()


@pytest.fixture()
def libro(db):
    """La glosa del libro: entra por el libro de recepción, con sus conceptos del DGH."""
    g = GlosaRecord(
        eps=ENTIDAD,
        tercero_nombre=ENTIDAD,
        factura=FACTURA,
        numero_radicado="198000",
        codigo_glosa="CL0101",
        valor_objetado=263500.0,
        etapa="INICIAL",
        estado="RADICADA",
        workflow_state="RADICADA",
        paciente="PACIENTE DE PRUEBA",
        fecha_recepcion=datetime(2026, 11, 9),
    )
    db.add(g)
    db.commit()
    for cod, nom, cups, serv, valor, motivo, oid in CONCEPTOS:
        db.add(
            ConceptoGlosaRecord(
                glosa_id=g.id,
                oid_dgh=oid,
                factura=FACTURA,
                codigo_glosa=cod,
                nombre_glosa=nom,
                cups_codigo=cups,
                cups_descripcion=serv,
                valor_objetado=valor,
                observacion_eps=motivo,
            )
        )
    db.commit()
    return g


def _conceptos(db, libro) -> list[ConceptoGlosaRecord]:
    return (
        db.query(ConceptoGlosaRecord)
        .filter(ConceptoGlosaRecord.glosa_id == libro.id)
        .order_by(ConceptoGlosaRecord.id)
        .all()
    )


def _resultado(codigo: str, valor: float, dictamen: str, *, bloqueado=False, motivos=None):
    return GlosaResult(
        tipo="RESPUESTA RE9901",
        resumen="defensa",
        dictamen=dictamen,
        codigo_glosa=codigo,
        valor_objetado=f"$ {int(valor):,}".replace(",", "."),
        paciente="PACIENTE DE PRUEBA",
        mensaje_tiempo="",
        color_tiempo="",
        bloqueado_para_radicar=bloqueado,
        motivos_bloqueo=list(motivos or []),
        verificacion_citas={"verificado": True, "total_citas": 0, "issues": []},
    )


def _escrito(n: int, cual: str = "") -> str:
    return (
        f"<p>ESE HUS NO ACEPTA LA GLOSA. RESPUESTA NÚMERO {n} {cual}. "
        "EL SERVICIO SE PRESTÓ CON PERTINENCIA Y CONSTA EN LA HISTORIA CLÍNICA.</p>"
    )


def _analizar(db, concepto, dictamen, *, concepto_id=True, texto=None, bloqueado=False,
              motivos=None, factura=FACTURA):  # fmt: skip
    texto = texto if texto is not None else _texto_de_la_caja(concepto)
    data = GlosaInput(
        eps=ENTIDAD,
        etapa="INICIAL",
        tabla_excel=texto,
        numero_factura=factura,
        valor_aceptado="0",
    )
    return asyncio.run(
        router._persistir_y_responder(
            db,
            _resultado(
                concepto.codigo_glosa,
                concepto.valor_objetado,
                dictamen,
                bloqueado=bloqueado,
                motivos=motivos,
            ),
            ENTIDAD,
            "INICIAL",
            "0",
            texto,
            "",
            factura,
            None,
            data,
            USUARIO,
            "prueba-pn82",
            concepto_id=str(concepto.id) if concepto_id else None,
        )
    )


def _de_la_factura(db) -> list[GlosaRecord]:
    return db.query(GlosaRecord).filter(GlosaRecord.factura == FACTURA).all()


def _ids_en_la_bandeja(db) -> list[int]:
    r = bandeja_glosas.lista(db, COORDINADOR, alcance="todas", vista="todas", q=FACTURA)
    return [i["id"] for i in r["items"]]


# ── 1. El mismo concepto, mil veces: una sola glosa ──────────────────────────


class TestElMismoConceptoVariasVeces:
    def test_queda_una_sola_glosa_que_lo_contesta(self, db, libro):
        c1 = _conceptos(db, libro)[0]
        ids = {_analizar(db, c1, _escrito(n)).glosa_id for n in range(1, 5)}
        assert len(ids) == 1, ids
        copias = db.query(GlosaRecord).filter(GlosaRecord.responde_concepto_id == c1.id).all()
        assert [g.id for g in copias] == list(ids)

    def test_esa_glosa_queda_oculta(self, db, libro):
        c1 = _conceptos(db, libro)[0]
        r = _analizar(db, c1, _escrito(1))
        assert db.get(GlosaRecord, r.glosa_id).estado == OCULTA

    def test_el_concepto_queda_con_lo_mas_reciente(self, db, libro):
        c1 = _conceptos(db, libro)[0]
        for n in range(1, 4):
            _analizar(db, c1, _escrito(n))
        db.refresh(c1)
        assert "RESPUESTA NÚMERO 3" in c1.dictamen_html
        assert c1.respondido_por == USUARIO.email

    def test_en_la_bandeja_la_factura_sale_una_vez(self, db, libro):
        for c in _conceptos(db, libro):
            for n in range(1, 3):
                _analizar(db, c, _escrito(n, c.oid_dgh))
        assert _ids_en_la_bandeja(db) == [libro.id]

    def test_la_pantalla_dice_donde_quedo(self, db, libro):
        c2 = _conceptos(db, libro)[1]
        r = _analizar(db, c2, _escrito(1))
        assert r.glosa_del_libro is not None
        assert (r.glosa_del_libro.id, r.glosa_del_libro.concepto, r.glosa_del_libro.de) == (
            libro.id,
            2,
            3,
        )
        assert r.glosa_del_libro.contestados == 1

    def test_queda_en_auditoria_una_vez(self, db, libro):
        c1 = _conceptos(db, libro)[0]
        for n in range(1, 3):
            r = _analizar(db, c1, _escrito(n))
        nota = (
            db.query(AuditLogRecord)
            .filter(AuditLogRecord.accion == respuesta_del_concepto.ACCION)
            .filter(AuditLogRecord.registro_id == r.glosa_id)
            .one()
        )
        assert (nota.campo, nota.valor_nuevo) == ("responde_concepto_id", str(c1.id))
        assert f"GL-{libro.id}" in nota.detalle and "PN-82" in nota.detalle


# ── 2. Las que ya salían aparte ──────────────────────────────────────────────


def _vieja(db, concepto, *, texto=None, hace_dias=3, dictamen=None, valor=None,
           etapa="INICIAL") -> GlosaRecord:  # fmt: skip
    """Una glosa como las que creaba «Analizar» antes del 23-11: aparte, sin enlace."""
    g = GlosaRecord(
        eps="SURA EPS",
        factura=FACTURA,
        codigo_glosa=concepto.codigo_glosa,
        valor_objetado=concepto.valor_objetado if valor is None else valor,
        etapa=etapa,
        estado="RESPONDIDA",
        texto_glosa_original=texto if texto is not None else _texto_de_la_caja(concepto),
        dictamen=dictamen or _escrito(0, "VIEJA"),
        creado_en=datetime.now(timezone.utc) - timedelta(days=hace_dias),
    )
    db.add(g)
    db.commit()
    return g


class TestLasQueYaSalianAparte:
    def test_se_ocultan_y_se_reutiliza_la_mas_nueva(self, db, libro):
        c1 = _conceptos(db, libro)[0]
        vieja, nueva = _vieja(db, c1, hace_dias=5), _vieja(db, c1, hace_dias=1)
        assert sorted(_ids_en_la_bandeja(db)) == sorted([libro.id, vieja.id, nueva.id])
        r = _analizar(db, c1, _escrito(9))
        assert r.glosa_id == nueva.id
        assert sorted(r.glosa_del_libro.ocultas) == sorted([vieja.id, nueva.id])
        assert _ids_en_la_bandeja(db) == [libro.id]
        for g in (vieja, nueva):
            db.refresh(g)
            assert g.estado == OCULTA and g.responde_concepto_id == c1.id
            nota = (
                db.query(AuditLogRecord)
                .filter(AuditLogRecord.accion == respuesta_del_concepto.ACCION)
                .filter(AuditLogRecord.registro_id == g.id)
                .one()
            )
            assert (nota.campo, nota.valor_anterior, nota.valor_nuevo) == (
                "estado",
                "RESPONDIDA",
                OCULTA,
            )

    def test_no_se_borra_ninguna(self, db, libro):
        c1 = _conceptos(db, libro)[0]
        _vieja(db, c1)
        _vieja(db, c1, hace_dias=1)
        antes = len(_de_la_factura(db))
        _analizar(db, c1, _escrito(1))
        assert len(_de_la_factura(db)) == antes  # la vieja se reescribe; ninguna se borra

    def test_con_otro_texto_y_otro_valor_no_se_toca(self, db, libro):
        """Otro texto y otro valor pueden ser otra glosa: no se adivina."""
        c1 = _conceptos(db, libro)[0]
        otra = _vieja(db, c1, texto="CL0101 - OTRO TEXTO ESCRITO A MANO", valor=99000.0)
        _analizar(db, c1, _escrito(1))
        db.refresh(otra)
        assert otra.estado == "RESPONDIDA" and otra.responde_concepto_id is None

    def test_con_otro_texto_y_el_mismo_valor_si(self, db, libro):
        """Ningún otro concepto tiene CL0101 por $210.100: es de este concepto.
        Así quedaron la #9475 y la #9477 de la HUS0000574652."""
        c1 = _conceptos(db, libro)[0]
        otra = _vieja(db, c1, texto="CL0101 - PEGADO A MANO EN ANALIZAR GLOSA")
        _analizar(db, c1, _escrito(1))
        db.refresh(otra)
        assert otra.estado == OCULTA and otra.responde_concepto_id == c1.id

    def test_una_respuesta_a_la_ratificacion_no_se_junta_con_la_primera(self, db, libro):
        c1 = _conceptos(db, libro)[0]
        ratificada = _vieja(db, c1, etapa="RATIFICACION")
        _analizar(db, c1, _escrito(1))
        db.refresh(ratificada)
        assert ratificada.estado == "RESPONDIDA" and ratificada.responde_concepto_id is None

    def test_con_dos_conceptos_iguales_espera_a_que_los_dos_tengan_respuesta(self, db, libro):
        """Las dos VDRL tienen el mismo código y el mismo valor: no se sabe de cuál
        era cada vieja. Con el primero contestado siguen a la vista; con los dos,
        sobran, sean de cuál sean."""
        c2, c3 = _conceptos(db, libro)[1:]
        viejas = [_vieja(db, c2, hace_dias=2), _vieja(db, c3, hace_dias=1)]
        r2 = _analizar(db, c2, _escrito(2))
        for v in viejas:
            db.refresh(v)
            assert v.estado == "RESPONDIDA" and v.responde_concepto_id is None
        r3 = _analizar(db, c3, _escrito(3))
        for v in viejas:
            db.refresh(v)
            assert v.estado == OCULTA
        assert r2.glosa_id != r3.glosa_id  # cada VDRL con la suya
        db.refresh(c2)
        db.refresh(c3)
        assert "NÚMERO 2" in c2.dictamen_html and "NÚMERO 3" in c3.dictamen_html

    def test_la_factura_de_sura_queda_una_sola_vez(self, db, libro):
        """Lo que había en el PC el 23-11 (consulta de Yesid): #9475 y #9477 del
        concepto 1 con etapa INICIAL; #9533 a #9535 del lote, con RESPUESTA. Se
        vuelve a analizar con «Analizar todos»: en la bandeja queda la del libro."""
        c1, c2, c3 = _conceptos(db, libro)
        _vieja(db, c1, texto="CL0101 - TEXTO PEGADO", hace_dias=6)
        _vieja(db, c1, texto="CL0101 - OTRO TEXTO PEGADO", hace_dias=5)
        _vieja(db, c1, etapa="RESPUESTA", hace_dias=1)
        _vieja(db, c2, etapa="RESPUESTA", hace_dias=1)
        _vieja(db, c3, etapa="RESPUESTA", hace_dias=1)
        assert len(_ids_en_la_bandeja(db)) == 6
        for c in (c1, c2, c3):
            _analizar(db, c, _escrito(1, c.oid_dgh))
        assert _ids_en_la_bandeja(db) == [libro.id]
        db.refresh(libro)
        assert libro.veredicto_radicar == "LISTO"

    def test_una_ya_radicada_en_la_eps_no_se_toca(self, db, libro):
        c1 = _conceptos(db, libro)[0]
        vieja = _vieja(db, c1)
        vieja.estado = "RADICADA_EN_EPS"
        db.commit()
        _analizar(db, c1, _escrito(1))
        db.refresh(vieja)
        assert vieja.estado == "RADICADA_EN_EPS" and vieja.responde_concepto_id is None


# ── 3. Lo que se cambia después pasa al concepto ─────────────────────────────


class TestLoQueSeCambiaDespues:
    def test_el_escrito_editado_pasa_al_concepto(self, db, libro):
        c1 = _conceptos(db, libro)[0]
        copia = db.get(GlosaRecord, _analizar(db, c1, _escrito(1)).glosa_id)
        copia.dictamen = _escrito(2, "EDITADO A MANO")
        db.commit()
        db.refresh(c1)
        assert "EDITADO A MANO" in c1.dictamen_html

    def test_restaurar_una_version_tambien(self, db, libro):
        from app.api.routers.versiones import guardar_version

        c1 = _conceptos(db, libro)[0]
        r1 = _analizar(db, c1, _escrito(1, "PRIMERA"))
        _analizar(db, c1, _escrito(2, "SEGUNDA"))
        guardar_version(db=db, glosa_id=r1.glosa_id, dictamen_html=_escrito(1, "PRIMERA"),
                        accion="RESTAURAR", autor_email=USUARIO.email)  # fmt: skip
        copia = db.get(GlosaRecord, r1.glosa_id)
        copia.dictamen = _escrito(1, "PRIMERA")
        db.commit()
        db.refresh(c1)
        assert "PRIMERA" in c1.dictamen_html

    def test_marcarla_respondida_no_la_saca_a_la_vista(self, db, libro):
        from app.services.workflow_service import WorkflowService

        c1 = _conceptos(db, libro)[0]
        copia = db.get(GlosaRecord, _analizar(db, c1, _escrito(1)).glosa_id)
        copia.workflow_state = "RADICADA"
        db.commit()
        ok, _ = WorkflowService.transicionar(copia, "RESPONDIDA", db=db)
        assert ok
        assert copia.estado == OCULTA
        assert _ids_en_la_bandeja(db) == [libro.id]


# ── 4. La glosa del libro, al día ────────────────────────────────────────────


class TestLaGlosaDelLibroAlDia:
    def test_con_un_concepto_sin_respuesta_sigue_sin_responder(self, db, libro):
        _analizar(db, _conceptos(db, libro)[0], _escrito(1))
        db.refresh(libro)
        assert libro.estado == "RADICADA"
        assert libro.veredicto_radicar == "NO_LISTO"
        assert "Concepto 2 (CL0801): todavía no tiene respuesta." in libro.veredicto_motivos

    def test_con_todos_contestados_queda_respondida_y_lista(self, db, libro):
        for c in _conceptos(db, libro):
            _analizar(db, c, _escrito(1, c.oid_dgh))
        db.refresh(libro)
        assert libro.estado == "RESPONDIDA"
        assert libro.veredicto_radicar == "LISTO"
        assert libro.veredicto_origen == respuesta_del_concepto.ORIGEN

    def test_un_concepto_no_listo_la_deja_no_lista_y_dice_cual(self, db, libro):
        c1, c2, c3 = _conceptos(db, libro)
        _analizar(db, c1, _escrito(1), bloqueado=True, motivos=["Cita un folio que no está"])
        _analizar(db, c2, _escrito(2))
        _analizar(db, c3, _escrito(3))
        db.refresh(libro)
        assert libro.veredicto_radicar == "NO_LISTO"
        assert "Concepto 1 (CL0101): Cita un folio que no está" in libro.veredicto_motivos

    def test_el_veredicto_se_lee_en_la_bandeja(self, db, libro):
        for c in _conceptos(db, libro):
            _analizar(db, c, _escrito(1, c.oid_dgh))
        (fila,) = bandeja_glosas.lista(db, COORDINADOR, alcance="todas", vista="todas", q=FACTURA)[
            "items"
        ]
        assert fila["veredicto"] == "LISTO"
        ficha = bandeja_glosas.ficha(db, COORDINADOR, libro.id)
        assert ficha["veredicto"]["estado"] == "LISTO"
        assert ficha["escrito"]["fuente"] == "los conceptos de la glosa"
        assert "RESPUESTA NÚMERO 1 70001" in ficha["escrito"]["texto"]

    def test_un_escrito_editado_ya_no_dice_listo(self, db, libro):
        copias = [_analizar(db, c, _escrito(1, c.oid_dgh)).glosa_id for c in _conceptos(db, libro)]
        copia = db.get(GlosaRecord, copias[0])
        copia.dictamen = _escrito(5, "EDITADO SIN CALIFICAR")
        db.commit()
        db.refresh(libro)
        assert libro.veredicto_radicar is None  # sin calificar: no se adivina

    def test_queda_a_nombre_del_gestor_que_la_contesto(self, db, libro):
        _analizar(db, _conceptos(db, libro)[0], _escrito(1))
        db.refresh(libro)
        assert libro.auditor_email == USUARIO.email

    def test_la_plata_de_la_glosa_del_libro_no_se_toca(self, db, libro):
        for c in _conceptos(db, libro):
            _analizar(db, c, _escrito(1, c.oid_dgh))
        db.refresh(libro)
        assert (libro.valor_objetado, libro.valor_aceptado or 0.0) == (263500.0, 0.0)

    def test_si_su_escrito_propio_es_mas_nuevo_manda_ese(self, db, libro):
        _analizar(db, _conceptos(db, libro)[0], _escrito(1))
        libro.dictamen = _escrito(7, "DE LA GLOSA ENTERA")
        libro.dictamen_generado_en = datetime.now(timezone.utc) + timedelta(minutes=5)
        db.commit()
        ficha = bandeja_glosas.ficha(db, COORDINADOR, libro.id)
        assert "DE LA GLOSA ENTERA" in ficha["escrito"]["texto"]


# ── 5. El renglón del DGH pegado ─────────────────────────────────────────────


class TestElRenglonDelDghPegado:
    def test_cuenta_como_su_concepto(self, db, libro):
        c1 = _conceptos(db, libro)[0]
        texto = f"CL0101\t{c1.oid_dgh}\tNO JUSTIFICA LA OBSERVACION\t210100"
        r = _analizar(db, c1, _escrito(1), concepto_id=False, texto=texto)
        assert db.get(GlosaRecord, r.glosa_id).responde_concepto_id == c1.id
        assert _ids_en_la_bandeja(db) == [libro.id]

    def test_con_otra_factura_no(self, db, libro):
        c1 = _conceptos(db, libro)[0]
        texto = f"CL0101\t{c1.oid_dgh}\tNO JUSTIFICA LA OBSERVACION\t210100"
        r = _analizar(db, c1, _escrito(1), concepto_id=False, texto=texto, factura="HUS0000990999")
        assert db.get(GlosaRecord, r.glosa_id).responde_concepto_id is None


# ── 6. Sin concepto, todo sigue igual ────────────────────────────────────────


def test_una_glosa_suelta_sigue_como_siempre(db, libro):
    c1 = _conceptos(db, libro)[0]
    r = _analizar(db, c1, _escrito(1), concepto_id=False, texto="TA0201 - TEXTO LIBRE")
    g = db.get(GlosaRecord, r.glosa_id)
    assert g.responde_concepto_id is None and g.estado != OCULTA
    assert r.glosa_del_libro is None


# ── 7. Los PDF ───────────────────────────────────────────────────────────────


class TestLosPdf:
    def test_el_consolidado_no_dice_que_falta_la_glosa_del_libro(self, db, libro):
        c1, c2, c3 = _conceptos(db, libro)
        en_el_papel = [
            db.get(GlosaRecord, _analizar(db, c, _escrito(1, c.oid_dgh)).glosa_id) for c in (c1, c2)
        ]
        faltan = respuesta_del_concepto.faltantes_del_consolidado(db, en_el_papel)
        assert [(f["codigo_glosa"], f["valor_objetado"]) for f in faltan] == [("CL0801", 26700.0)]

    def test_con_todos_no_falta_nada(self, db, libro):
        en_el_papel = [
            db.get(GlosaRecord, _analizar(db, c, _escrito(1, c.oid_dgh)).glosa_id)
            for c in _conceptos(db, libro)
        ]
        assert respuesta_del_concepto.faltantes_del_consolidado(db, en_el_papel) == []

    def test_las_viejas_cubren_su_concepto_por_codigo_y_valor(self, db, libro):
        """El consolidado que se pidió con glosas de antes (sin enlace)."""
        c1, c2, c3 = _conceptos(db, libro)
        viejas = [_vieja(db, c, texto=f"VIEJA {c.oid_dgh}") for c in (c1, c2, c3)]
        assert respuesta_del_concepto.faltantes_del_consolidado(db, viejas) == []
        faltan = respuesta_del_concepto.faltantes_del_consolidado(db, viejas[:2])
        assert [(f["codigo_glosa"], f["valor_objetado"]) for f in faltan] == [("CL0801", 26700.0)]

    def test_el_pdf_de_la_glosa_del_libro_trae_sus_conceptos(self, db, libro):
        import pymupdf

        from app.api.routers.glosas import descargar_dictamen_pdf_radicable

        for c in _conceptos(db, libro):
            _analizar(db, c, _escrito(1, c.oid_dgh))
        respuesta = descargar_dictamen_pdf_radicable(libro.id, db=db, current_user=USUARIO)

        async def _todo():
            return b"".join([parte async for parte in respuesta.body_iterator])

        datos = asyncio.run(_todo())
        doc = pymupdf.open("pdf", datos)
        texto = " ".join(p.get_text() for p in doc)
        assert doc.page_count >= 4  # la portada y un concepto por hoja
        assert "SEGUROS DE VIDA DE PRUEBA" in texto.upper()
        assert "NO RESPONDE" not in texto.upper()

    def test_las_hojas_llevan_la_entidad_de_la_glosa_del_libro(self, db, libro):
        c1 = _conceptos(db, libro)[0]
        copia = db.get(GlosaRecord, _analizar(db, c1, _escrito(1)).glosa_id)
        copia.eps = "SURA EPS"  # lo que traía el desplegable de Analizar
        db.commit()
        (hoja,) = respuesta_del_concepto.hojas_del_consolidado(db, [copia])
        assert hoja.eps == ENTIDAD and hoja.factura == FACTURA
        assert hoja.dictamen == copia.dictamen


# ── 8. La herramienta de PN-62 ───────────────────────────────────────────────


class TestLaHerramientaDePn62:
    def _pegada(self, db, concepto) -> GlosaRecord:
        g = GlosaRecord(
            eps=ENTIDAD,
            factura=FACTURA,
            codigo_glosa=concepto.codigo_glosa,
            valor_objetado=concepto.valor_objetado,
            etapa="INICIAL",
            estado="RESPONDIDA",
            texto_glosa_original=f"{concepto.codigo_glosa}\t{concepto.oid_dgh}\tMOTIVO\t1",
            dictamen=_escrito(4, "PEGADA"),
            dictamen_generado_en=datetime.now(timezone.utc),
        )
        db.add(g)
        db.commit()
        return g

    def test_unir_la_deja_enlazada_y_deshacer_la_suelta(self, db, libro):
        from app.services import concepto_en_su_glosa_del_libro as pn62

        c1 = _conceptos(db, libro)[0]
        g = self._pegada(db, c1)
        pn62.unir(db, quien="prueba")
        db.refresh(g)
        assert g.estado == OCULTA and g.responde_concepto_id == c1.id
        pn62.deshacer(db, quien="prueba")
        db.refresh(g)
        assert g.estado == "RESPONDIDA" and g.responde_concepto_id is None

    def test_unir_no_toca_la_glosa_del_libro(self, db, libro):
        """PN-62: «No se toca la glosa del libro»."""
        from app.services import concepto_en_su_glosa_del_libro as pn62

        self._pegada(db, _conceptos(db, libro)[0])
        pn62.unir(db, quien="prueba")
        db.refresh(libro)
        assert libro.estado == "RADICADA" and libro.veredicto_radicar is None


# ── 9. La pantalla ───────────────────────────────────────────────────────────


class TestLaPantalla:
    INDEX = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")
    BANDEJA = (RAIZ / "static" / "v2" / "v2-bandeja.js").read_text(encoding="utf-8")

    def test_el_resultado_dice_en_que_glosa_quedo(self):
        assert "+ pintarGlosaDelLibro(d.glosa_del_libro)" in self.INDEX
        assert "function pintarGlosaDelLibro(g)" in self.INDEX

    def test_el_lote_tambien(self):
        assert "lote-glosa-del-libro" in self.INDEX
        assert "r.completo && r.completo.glosa_del_libro" in self.INDEX

    def test_la_ficha_dice_que_es_lo_de_sus_conceptos(self):
        assert "ver.origen === 'CONCEPTOS'" in self.BANDEJA
