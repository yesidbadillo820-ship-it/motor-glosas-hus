"""Las copias viejas de la caja de conceptos se ocultan sin volver a analizar (30-11-2026, P-267).

POR QUÉ EXISTE. Yesid, a «¿Qué hago con ellas?» (224 copias que se contaban aparte de su
glosa del libro): «Ocultar las 168 (Recomendado)». Son las que el contador marca «Se
oculta». Se ocultan con su nota en «Auditoría» y se pueden deshacer, como con PN-62.

Con la factura inventada del contador (`test_copias_de_la_caja_de_conceptos.py`: ninguna
cifra, nombre ni texto es de un paciente) y otra factura más. Se comprueba:
  - cada copia sabe de cuál concepto es, y si hay dos conceptos así no se adivina;
  - el piloto oculta las de un solo concepto, y prefiere uno al que le pasa la respuesta;
  - el concepto sin respuesta recibe la de la copia más reciente; el que ya la tiene no
    se pisa;
  - lo que no es «Se oculta» (las gemelas y las demás) y la glosa del libro no se tocan;
  - lo que cambió entre la lectura y la escritura no se toca;
  - deshacer lo devuelve todo, salvo lo que alguien trabajó después;
  - la herramienta del PC: una opción a la vez, el piloto dice qué mirar, y sin opciones
    sigue sin cambiar nada.
"""

from __future__ import annotations

import sys
from datetime import datetime

import pytest

from app.models.db import AuditLogRecord, ConceptoGlosaRecord, GlosaRecord
from app.services import copias_de_la_caja_de_conceptos as copias
from app.services import ocultar_copias_de_la_caja as ocultar
from app.services import respuesta_del_concepto
from tests.test_services import test_copias_de_la_caja_de_conceptos as _base

# El caso del contador, sin repetirlo: su factura inventada, su glosa del libro con tres
# conceptos y sus copias (pytest encuentra los fixtures por su nombre en este módulo).
fabrica, db, caso = _base.fabrica, _base.db, _base.caso
FACTURA, RAIZ, _glosa = _base.FACTURA, _base.RAIZ, _base._glosa

QUIEN = "prueba:p267"
OTRA_FACTURA = "HUS0000990102"


def _escrito(letra: str) -> str:
    return (
        f"RESPUESTA {letra}: no se acepta la glosa. La estancia está justificada en la "
        f"historia clínica y en las notas de enfermería de cada día ({letra})."
    )


def _otra_factura(db, *, con_escrito: bool = True):
    """Otra factura con su glosa del libro, un concepto sin respuesta y una copia."""
    libro = _glosa(
        db,
        factura=OTRA_FACTURA,
        codigo_glosa="SO0101",
        valor_objetado=50000.0,
        estado="RADICADA",
        workflow_state="RADICADA",
        texto_glosa_original="",
    )
    concepto = ConceptoGlosaRecord(
        glosa_id=libro.id, oid_dgh="80101", factura=OTRA_FACTURA, codigo_glosa="SO0101",
        valor_objetado=50000.0,
    )  # fmt: skip
    db.add(concepto)
    db.commit()
    copia = _glosa(
        db,
        factura=OTRA_FACTURA,
        codigo_glosa="SO0101",
        valor_objetado=50000.0,
        texto_glosa_original="SO0101 - Soporte - Valor objetado: $ 50.000",
        dictamen=_escrito("OTRA") if con_escrito else None,
        dictamen_generado_en=datetime(2026, 11, 19, 10, 0) if con_escrito else None,
    )
    return libro, concepto, copia


def _por_glosa(diag: dict) -> dict[int, dict]:
    return {c["glosa_id"]: c for c in diag["lista"]}


def _notas(db, accion: str = ocultar.ACCION) -> list:
    return db.query(AuditLogRecord).filter(AuditLogRecord.accion == accion).all()


# ── Cuáles ───────────────────────────────────────────────────────────────────


def test_cada_copia_que_se_oculta_sabe_su_concepto(db, caso):
    _, conceptos, g = caso
    por = _por_glosa(copias.diagnostico(db))
    assert por[g["se_oculta"].id]["concepto"] == conceptos[0].id
    for k in ("gemela_1", "gemela_2", "otro_valor", "otra_vuelta", "otro_codigo"):
        assert por[g[k].id]["concepto"] is None, k


def test_con_dos_conceptos_asi_en_la_factura_no_se_adivina(db, caso):
    """Otra glosa del libro de la misma factura con un CL0101 del mismo valor: la copia
    sigue siendo «Se oculta», pero no se sabe de cuál concepto es. No se toca."""
    _, _, g = caso
    libro2 = _glosa(db, codigo_glosa="CL0101", estado="RADICADA", texto_glosa_original="")
    db.add(
        ConceptoGlosaRecord(
            glosa_id=libro2.id, oid_dgh="70201", factura=FACTURA, codigo_glosa="CL0101",
            valor_objetado=210100.0,
        )
    )  # fmt: skip
    db.commit()
    d = copias.diagnostico(db)
    fila = _por_glosa(d)[g["se_oculta"].id]
    assert fila["clase"] == copias.SE_OCULTA and fila["concepto"] is None
    assert ocultar.cuentas(d)["sin_concepto"] == 1
    r = ocultar.ocultar(db, quien=QUIEN)
    assert r["ocultas"] == 0
    db.refresh(g["se_oculta"])
    assert g["se_oculta"].estado == "RESPONDIDA" and g["se_oculta"].responde_concepto_id is None


# ── Ocultar ──────────────────────────────────────────────────────────────────


def test_el_concepto_recibe_la_respuesta_mas_reciente(db, caso):
    libro, conceptos, g = caso
    vieja = g["se_oculta"]
    vieja.dictamen, vieja.dictamen_generado_en = _escrito("VIEJA"), datetime(2026, 11, 18, 8, 0)
    vieja.score = 61.0
    db.commit()
    nueva = _glosa(
        db,
        dictamen=_escrito("NUEVA"),
        dictamen_generado_en=datetime(2026, 11, 21, 15, 30),
        score=88.0,
        auditor_email="gestora@prueba",
    )
    estado_del_libro = (libro.estado, libro.dictamen, libro.valor_objetado)

    r = ocultar.ocultar(db, quien=QUIEN)

    assert r["ocultas"] == 2 and r["conceptos"] == 1 and r["respuestas"] == 1
    for copia in (vieja, nueva):
        db.refresh(copia)
        assert copia.estado == ocultar.OCULTA
        assert copia.responde_concepto_id == conceptos[0].id
    concepto = db.get(ConceptoGlosaRecord, conceptos[0].id)
    assert concepto.dictamen_html == _escrito("NUEVA")
    assert concepto.score == 88.0 and concepto.respondido_por == "gestora@prueba"
    assert concepto.respondido_en.replace(tzinfo=None) == datetime(2026, 11, 21, 15, 30)
    # La glosa del libro no se toca.
    db.refresh(libro)
    assert (libro.estado, libro.dictamen, libro.valor_objetado) == estado_del_libro
    # Las notas: una por copia y una del concepto, con quién lo hizo.
    notas = _notas(db)
    del_concepto = [n for n in notas if n.tabla == "conceptos_glosa"]
    assert len(del_concepto) == 1 and del_concepto[0].valor_nuevo == f"GL-{nueva.id}"
    de_glosas = {n.registro_id: n for n in notas if n.tabla == "glosas"}
    assert set(de_glosas) == {vieja.id, nueva.id}
    assert de_glosas[vieja.id].valor_anterior == "RESPONDIDA"
    assert ocultar.OTRA_MAS_RECIENTE.format(otra=nueva.id) in de_glosas[vieja.id].detalle
    assert ocultar.PASA_AL_CONCEPTO in de_glosas[nueva.id].detalle
    assert all(n.usuario_email == QUIEN and "P-267" in n.detalle for n in notas)


def test_lo_que_no_se_oculta_sigue_a_la_vista(db, caso):
    _, _, g = caso
    ocultar.ocultar(db, quien=QUIEN)
    d = copias.diagnostico(db)
    por = _por_glosa(d)
    assert g["se_oculta"].id not in por
    for k in ("gemela_1", "gemela_2", "otro_valor", "otra_vuelta", "otro_codigo"):
        assert g[k].id in por, k
        assert db.get(GlosaRecord, g[k].id).responde_concepto_id is None
    assert d["por_clase"][copias.SE_OCULTA]["copias"] == 0
    assert d["copias"] == 5


def test_el_concepto_que_ya_tiene_respuesta_no_se_pisa(db, caso):
    _, conceptos, g = caso
    conceptos[0].dictamen_html = _escrito("DEL GESTOR")
    g["se_oculta"].dictamen = _escrito("DE LA COPIA")
    db.commit()
    r = ocultar.ocultar(db, quien=QUIEN)
    assert r["ocultas"] == 1 and r["respuestas"] == 0
    assert db.get(ConceptoGlosaRecord, conceptos[0].id).dictamen_html == _escrito("DEL GESTOR")
    nota = next(n for n in _notas(db) if n.registro_id == g["se_oculta"].id)
    assert ocultar.YA_TIENE in nota.detalle
    assert r["hechos"][0]["con_respuesta"] is True


def test_sin_escrito_se_oculta_igual_y_el_concepto_sigue_sin_respuesta(db, caso):
    _, conceptos, g = caso
    r = ocultar.ocultar(db, quien=QUIEN)
    assert r["ocultas"] == 1 and r["respuestas"] == 0
    assert r["hechos"][0]["con_respuesta"] is False
    assert not db.get(ConceptoGlosaRecord, conceptos[0].id).dictamen_html
    assert ocultar.SIN_ESCRITO in _notas(db)[0].detalle


def test_el_piloto_hace_un_solo_concepto_y_prefiere_uno_que_recibe_respuesta(db, caso):
    """La primera de la lista (CL0101, sin escrito) va antes que la de la otra factura,
    pero el piloto escoge la de la otra factura: así se mira también la respuesta que
    pasa al concepto."""
    _, _, g = caso
    _, concepto2, copia2 = _otra_factura(db)
    r = ocultar.ocultar(db, quien=QUIEN, solo_uno=True)
    assert r["conceptos"] == 1 and r["glosas"] == [copia2.id]
    h = r["hechos"][0]
    assert h["concepto_id"] == concepto2.id and h["respuesta_de"] == copia2.id
    assert h["factura"] == OTRA_FACTURA and h["con_respuesta"] is True
    assert r["quedan"] == 1
    db.refresh(g["se_oculta"])
    assert g["se_oculta"].responde_concepto_id is None


def test_lo_que_cambio_despues_de_leer_no_se_toca(db, caso, monkeypatch):
    """Entre la lista y la escritura, la copia se radicó en la entidad: ya no está en
    juego, y no se oculta."""
    _, _, g = caso
    vieja = copias.diagnostico(db)
    g["se_oculta"].estado = g["se_oculta"].workflow_state = "RADICADA_EN_EPS"
    db.commit()
    monkeypatch.setattr(copias, "diagnostico", lambda _db: vieja)
    assert ocultar.ocultar(db, quien=QUIEN)["ocultas"] == 0
    db.refresh(g["se_oculta"])
    assert g["se_oculta"].estado == "RADICADA_EN_EPS"
    assert not _notas(db)


def test_con_la_glosa_del_libro_cerrada_mientras_tanto_no_se_toca(db, caso, monkeypatch):
    libro, _, g = caso
    vieja = copias.diagnostico(db)
    libro.estado = libro.workflow_state = "RADICADA_EN_EPS"
    db.commit()
    monkeypatch.setattr(copias, "diagnostico", lambda _db: vieja)
    assert ocultar.ocultar(db, quien=QUIEN)["ocultas"] == 0
    assert db.get(GlosaRecord, g["se_oculta"].id).responde_concepto_id is None


# ── Deshacer ─────────────────────────────────────────────────────────────────


def _foto(db) -> tuple:
    glosas = sorted(
        (x.id, x.estado, x.responde_concepto_id, x.dictamen) for x in db.query(GlosaRecord).all()
    )
    conceptos = sorted(
        (c.id, c.dictamen_html, c.score, c.respondido_por)
        for c in db.query(ConceptoGlosaRecord).all()
    )
    return glosas, conceptos


def test_deshacer_lo_devuelve_todo(db, caso):
    _, _, g = caso
    g["se_oculta"].dictamen = _escrito("DE LA COPIA")
    db.commit()
    _otra_factura(db)
    antes = _foto(db)
    cuenta_antes = copias.diagnostico(db)["copias"]

    r = ocultar.ocultar(db, quien=QUIEN)
    assert r["ocultas"] == 2 and r["respuestas"] == 2
    d = ocultar.deshacer(db, quien=QUIEN)

    assert d == {"devueltas": 2, "respuestas_soltadas": 2, "no_se_tocan": 0}
    db.expire_all()
    assert _foto(db) == antes
    assert copias.diagnostico(db)["copias"] == cuenta_antes
    assert len(_notas(db, ocultar.ACCION_DESHECHA)) == 4
    # Otra vez no devuelve nada: ya se devolvió.
    assert ocultar.deshacer(db, quien=QUIEN)["devueltas"] == 0


def test_deshacer_no_devuelve_la_que_se_volvio_a_analizar(db, caso):
    """Después de ocultarlas, alguien volvió a analizar el concepto: «Analizar» reescribe
    la más nueva de las copias enlazadas (PN-82) y deja su nota. Esa ya es la respuesta
    del concepto: no se devuelve, y el concepto no suelta su escrito nuevo. La otra copia
    sí vuelve."""
    _, conceptos, g = caso
    nueva = _glosa(
        db, dictamen=_escrito("DE LA COPIA"), dictamen_generado_en=datetime(2026, 11, 21, 15, 30)
    )
    assert ocultar.ocultar(db, quien=QUIEN)["ocultas"] == 2

    concepto = db.get(ConceptoGlosaRecord, conceptos[0].id)
    reescrita = respuesta_del_concepto.glosa_que_lo_contesta(db, concepto)
    assert reescrita.id == nueva.id
    reescrita.dictamen = _escrito("DEL NUEVO ANALISIS")
    reescrita.dictamen_generado_en = datetime(2026, 12, 1, 9, 0)
    respuesta_del_concepto.entregar(db, reescrita, concepto, quien="gestora@prueba")

    d = ocultar.deshacer(db, quien=QUIEN)
    assert d == {"devueltas": 1, "respuestas_soltadas": 0, "no_se_tocan": 1}
    db.expire_all()
    assert db.get(GlosaRecord, nueva.id).estado == ocultar.OCULTA
    assert db.get(GlosaRecord, g["se_oculta"].id).estado == "RESPONDIDA"
    assert db.get(ConceptoGlosaRecord, concepto.id).dictamen_html == _escrito("DEL NUEVO ANALISIS")


def test_deshacer_no_suelta_el_escrito_que_alguien_cambio(db, caso):
    _, conceptos, g = caso
    g["se_oculta"].dictamen = _escrito("DE LA COPIA")
    db.commit()
    ocultar.ocultar(db, quien=QUIEN)
    concepto = db.get(ConceptoGlosaRecord, conceptos[0].id)
    concepto.dictamen_html = _escrito("CORREGIDO A MANO")
    db.commit()
    d = ocultar.deshacer(db, quien=QUIEN)
    assert d["devueltas"] == 1 and d["respuestas_soltadas"] == 0
    assert db.get(ConceptoGlosaRecord, concepto.id).dictamen_html == _escrito("CORREGIDO A MANO")


@pytest.mark.parametrize("tabla", ["glosas", "historial"])
def test_deshacer_mira_las_notas_de_las_dos_tablas_de_la_glosa(db, caso, tabla):
    """Las notas sobre una glosa se guardan con «glosas» o con «historial». Una nota de
    otra acción, más nueva que la de P-267, en cualquiera de las dos, frena el deshacer.
    Una nota más vieja no lo frena."""
    _, _, g = caso
    copia = g["se_oculta"]
    db.add(AuditLogRecord(accion="NOTA_DE_ANTES", tabla=tabla, registro_id=copia.id))
    db.commit()
    ocultar.ocultar(db, quien=QUIEN)
    db.add(AuditLogRecord(accion="RECALIFICAR_FRENOS_DE_HOY", tabla=tabla, registro_id=copia.id))
    db.commit()
    d = ocultar.deshacer(db, quien=QUIEN)
    assert d == {"devueltas": 0, "respuestas_soltadas": 0, "no_se_tocan": 1}
    db.refresh(copia)
    assert copia.estado == ocultar.OCULTA


def test_una_nota_de_antes_no_frena_el_deshacer(db, caso):
    _, _, g = caso
    db.add(AuditLogRecord(accion="NOTA_DE_ANTES", tabla="historial", registro_id=g["se_oculta"].id))
    db.commit()
    ocultar.ocultar(db, quien=QUIEN)
    assert ocultar.deshacer(db, quien=QUIEN)["devueltas"] == 1


# ── La herramienta del PC ────────────────────────────────────────────────────


@pytest.fixture()
def herramienta(fabrica, monkeypatch):
    import app.database

    sys.path.insert(0, str(RAIZ / "tools"))
    import copias_de_la_caja_de_conceptos as h

    monkeypatch.setattr(app.database, "SessionLocal", lambda: fabrica())
    return h


def test_la_herramienta_una_opcion_a_la_vez(db, caso, herramienta, tmp_path, capsys):
    assert herramienta.main(["--piloto", "--arreglar", "--lista", str(tmp_path / "l.xlsx")]) == 2
    assert "No se cambió nada" in capsys.readouterr().out
    assert not _notas(db)


def test_sin_opciones_cuenta_y_dice_cuantas_se_pueden_ocultar(
    db, caso, herramienta, tmp_path, capsys
):
    from openpyxl import load_workbook

    lista = tmp_path / "lista.xlsx"
    assert herramienta.main(["--lista", str(lista)]) == 0
    salida = capsys.readouterr().out
    assert "Se pueden ocultar sin volver a analizar (P-267): 1" in salida
    assert "--piloto" in salida and "Solo se leyó" in salida
    assert not _notas(db)
    filas = list(load_workbook(lista).active.iter_rows(values_only=True))
    assert filas[0][-1] == "CONCEPTO QUE CONTESTA"
    _, conceptos, g = caso
    fila = next(f for f in filas[1:] if f[0] == f"GL-{g['se_oculta'].id}")
    assert fila[-1] == conceptos[0].id


def test_el_piloto_dice_que_mirar_y_deshacer_lo_devuelve(db, caso, herramienta, tmp_path, capsys):
    _, _, g = caso
    _, concepto2, copia2 = _otra_factura(db)
    lista = str(tmp_path / "lista.xlsx")
    assert herramienta.main(["--piloto", "--lista", lista]) == 0
    salida = capsys.readouterr().out
    assert f"Piloto: GL-{copia2.id}, del concepto {concepto2.id} (SO0101)" in salida
    assert OTRA_FACTURA in salida and "(✓)" in salida
    assert "Faltan por ocultar: 1" in salida
    db.expire_all()
    assert db.get(GlosaRecord, copia2.id).estado == ocultar.OCULTA

    assert herramienta.main(["--deshacer"]) == 0
    assert "Copias que vuelven a contarse aparte: 1" in capsys.readouterr().out
    db.expire_all()
    assert db.get(GlosaRecord, copia2.id).estado == "RESPONDIDA"


def test_arreglar_las_oculta_todas(db, caso, herramienta, tmp_path, capsys):
    _otra_factura(db)
    assert herramienta.main(["--arreglar", "--lista", str(tmp_path / "l.xlsx")]) == 0
    salida = capsys.readouterr().out
    assert "Copias que dejan de contarse aparte: 2" in salida
    assert "Se pueden ocultar sin volver a analizar (P-267): 0" in salida
