"""«Cómo va cada entidad» de un libro de «Subir Excel» (01-12-2026, app/services/avance_del_libro.py).

Yesid, 01-12-2026: «dale, arranque con la 1 y la 2». La 1: la tabla «Por entidad»
decía qué sigue, pero no cómo va. Estas pruebas arman un libro con la forma del real
(los ayudantes de `test_entrada_unica.py`, sin datos de pacientes), lo corren como un
proceso de verdad y ponen en la base glosas en cada estado.
"""

from __future__ import annotations

import json
from datetime import datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import (
    ConceptoGlosaRecord,
    DictamenVersionRecord,
    EnvioFacturaRecord,
    GlosaRecord,
    ProcesoEntradaRecord,
    UsuarioRecord,
)
from app.services import avance_del_libro as av
from app.services import procesos_entrada
from tests.test_services.test_entrada_unica import COOSALUD, _concepto, _fila_inicial, _libro

VENCE = datetime(2030, 1, 31)
ESCRITO = "<p>El servicio se prestó y está soportado en la historia clínica, folio 12.</p>"
COORD = UsuarioRecord(
    id=7, email="coord@hus.test", nombre="Coordinación", rol="COORDINADOR", activo=1
)


@pytest.fixture
def db(monkeypatch, tmp_path):
    # Los libros guardados van a una carpeta de esta prueba: así borrar uno no le
    # quita el suyo a otra prueba que corre al mismo tiempo.
    monkeypatch.setenv("ENTRADA_UNICA_DIR", str(tmp_path))
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    fabrica = sessionmaker(bind=engine)
    monkeypatch.setattr(procesos_entrada, "fabrica_sesion", fabrica)
    s = fabrica()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


def _proceso(db, contenido) -> ProcesoEntradaRecord:
    p = procesos_entrada.crear(db, usuario=COORD, archivo_nombre="LIBRO.xlsx", contenido=contenido)
    procesos_entrada.correr(p.id, contenido)
    db.expire_all()
    return db.get(ProcesoEntradaRecord, p.id)


def _glosa(db, factura, consecutivo, *, eps="MUTUAL SER EPS", **campos) -> GlosaRecord:
    g = GlosaRecord(eps=eps, factura=factura, consecutivo_dgh=str(consecutivo), **campos)
    db.add(g)
    db.commit()
    return g


def _libro_de_mutual(*filas):
    return _libro(inicial=[_fila_inicial(f, c, v, VENCE) for f, c, v in filas])


def _de(resultado, entidad):
    return next(e for e in resultado["entidades"] if e["entidad"] == entidad)


# ── Las reglas, una por una ────────────────────────────────────────────────


@pytest.mark.parametrize(
    "estado, workflow, veredicto, con_escrito, grupo",
    [
        (None, "RADICADA_EN_EPS", None, False, "radicada"),
        ("ACEPTADA", "RADICADA_EN_EPS", None, False, "radicada"),  # radicada manda
        ("ACEPTADA", None, "LISTO", True, "cerrada"),
        ("LEVANTADA", "RESPONDIDA", None, True, "cerrada"),  # la entidad la levantó
        (None, "RESPONDIDA", "LISTO", True, "respondida"),
        (None, "conciliada ", None, False, "cerrada"),  # sin importar mayúsculas ni espacios
        # La ratificada de la hoja RATIFICADA: falta radicar su respuesta.
        ("RATIFICADA", "RADICADA", "LISTO", True, "listo"),
        ("RATIFICADA", "RADICADA", None, True, "sin_calificar"),
        ("RESPONDIDA", "RADICADA", "NO_LISTO", True, "no_listo"),  # PN-82: estado, no trabajo
        (None, "RADICADA", None, True, "sin_calificar"),
        (None, None, None, False, "sin_analizar"),
    ],
)
def test_cada_glosa_cae_en_un_solo_grupo_con_las_reglas_de_la_bandeja(
    estado, workflow, veredicto, con_escrito, grupo
):
    assert av.grupo_de(estado, workflow, veredicto, con_escrito) == grupo


def test_el_letrero_no_es_un_escrito():
    assert av.es_escrito(ESCRITO)
    assert not av.es_escrito("<p>PENDIENTE DE AN&Aacute;LISIS</p>")
    assert not av.es_escrito("REQUIERE SOPORTES — el gestor lo completa")
    assert not av.es_escrito("<p> &nbsp; </p>")
    assert not av.es_escrito(None)


def test_los_grupos_van_en_el_orden_del_trabajo_y_dicen_que_son():
    assert av.CLAVES == (
        "sin_importar",
        "sin_analizar",
        "sin_calificar",
        "no_listo",
        "listo",
        "respondida",
        "radicada",
        "cerrada",
    )
    assert all(g.nombre and g.explicacion.endswith(".") for g in av.GRUPOS)


# ── Contado sobre un proceso de verdad ─────────────────────────────────────


def test_cuenta_cada_glosa_del_libro_en_su_grupo(db):
    p = _proceso(
        db,
        _libro(
            inicial=[
                _fila_inicial("HUS0000000001", 101, 1000, VENCE),
                _fila_inicial("HUS0000000002", 102, 2000, VENCE),
                _fila_inicial("HUS0000000003", 103, 3000, VENCE),
                _fila_inicial("HUS0000000004", 104, 4000, VENCE),
                _fila_inicial("HUS0000000005", 105, 5000, VENCE),
                _fila_inicial("HUS0000000006", 106, 0, VENCE),  # factura en cero
                _fila_inicial("HUS0000000007", 107, 7000, VENCE, entidad=COOSALUD),
            ]
        ),
    )
    _glosa(db, "HUS0000000001", 101, workflow_state="RADICADA_EN_EPS")
    _glosa(db, "HUS0000000002", 102, veredicto_radicar="LISTO", dictamen=ESCRITO)
    _glosa(db, "HUS0000000003", 103, veredicto_radicar="NO_LISTO", dictamen=ESCRITO)
    _glosa(db, "HUS0000000004", 104, dictamen=ESCRITO)
    _glosa(db, "HUS0000000005", 105)
    # HUS0000000006 no entró al motor. La de COOSALUD, tampoco.

    a = av.avance(db, p)
    assert a["disponible"] is True and a["motivo"] is None
    mutual = _de(a, "MUTUAL SER EPS")
    assert mutual["glosas"] == 6 and mutual["valor"] == 15000
    assert mutual["cuentas"] == {
        "sin_importar": 1,
        "sin_analizar": 1,
        "sin_calificar": 1,
        "no_listo": 1,
        "listo": 1,
        "respondida": 0,
        "radicada": 1,
        "cerrada": 0,
    }
    assert mutual["valores"]["listo"] == 2000 and mutual["valores"]["sin_importar"] == 0
    coosalud = _de(a, "COOSALUD")
    assert coosalud["cuentas"]["sin_importar"] == 1
    assert a["total"]["glosas"] == 7 and a["total"]["cuentas"]["sin_importar"] == 2
    assert a["en_el_motor"] == 5
    # La entidad de más plata va primero, como en la tabla «Por entidad».
    assert [e["entidad"] for e in a["entidades"]] == [
        e["entidad"] for e in json.loads(p.resumen_json)["entidades"]
    ]
    assert [g["clave"] for g in a["grupos"]] == list(av.CLAVES)


def test_el_escrito_puede_estar_en_los_conceptos_o_en_una_version(db):
    p = _proceso(db, _libro_de_mutual(("HUS0000000011", 111, 100), ("HUS0000000012", 112, 100)))
    # PN-82: la respuesta del concepto queda en el concepto de la glosa del libro.
    g1 = _glosa(db, "HUS0000000011", 111, dictamen="<p>PENDIENTE DE ANÁLISIS</p>")
    db.add(ConceptoGlosaRecord(glosa_id=g1.id, factura="HUS0000000011", dictamen_html=ESCRITO))
    g2 = _glosa(db, "HUS0000000012", 112)
    db.add(DictamenVersionRecord(glosa_id=g2.id, dictamen_html=ESCRITO, accion="CREAR"))
    db.commit()
    cuentas = _de(av.avance(db, p), "MUTUAL SER EPS")["cuentas"]
    assert cuentas["sin_calificar"] == 2 and cuentas["sin_analizar"] == 0


def test_el_letrero_solo_no_cuenta_como_escrito(db):
    p = _proceso(db, _libro_de_mutual(("HUS0000000021", 121, 100)))
    _glosa(db, "HUS0000000021", 121, dictamen="<p>REQUIERE SOPORTES</p>")
    assert _de(av.avance(db, p), "MUTUAL SER EPS")["cuentas"]["sin_analizar"] == 1


def test_con_varias_en_la_base_cuenta_la_mas_adelantada_y_la_cerrada_no_tapa(db):
    p = _proceso(db, _libro_de_mutual(("HUS0000000031", 131, 100), ("HUS0000000032", 132, 100)))
    _glosa(db, "HUS0000000031", 131, veredicto_radicar="LISTO", dictamen=ESCRITO)
    _glosa(db, "HUS0000000031", 131, workflow_state="RADICADA_EN_EPS")
    # Una copia anulada no esconde la otra, que sigue sin escrito.
    _glosa(db, "HUS0000000032", 132, estado="ANULADA")
    _glosa(db, "HUS0000000032", 132)
    cuentas = _de(av.avance(db, p), "MUTUAL SER EPS")["cuentas"]
    assert cuentas["radicada"] == 1 and cuentas["sin_analizar"] == 1 and cuentas["cerrada"] == 0


def test_la_duplicada_oculta_no_cuenta(db):
    p = _proceso(db, _libro_de_mutual(("HUS0000000041", 141, 100)))
    _glosa(db, "HUS0000000041", 141, estado="DUPLICADA_OCULTA", workflow_state="RADICADA_EN_EPS")
    assert _de(av.avance(db, p), "MUTUAL SER EPS")["cuentas"]["sin_importar"] == 1


def test_la_factura_que_el_robot_envio_completa_cuenta_radicada(db):
    p = _proceso(db, _libro_de_mutual(("HUS0000000051", 151, 100), ("HUS0000000052", 152, 100)))
    _glosa(db, "HUS0000000051", 151, veredicto_radicar="LISTO", dictamen=ESCRITO)
    _glosa(db, "HUS0000000052", 152, veredicto_radicar="LISTO", dictamen=ESCRITO)
    db.add(EnvioFacturaRecord(entidad="MUTUAL SER EPS", factura="HUS0000000051", estado="ENVIADA"))
    # A medias no es radicada: unas glosas quedaron sin llenar en el portal.
    db.add(
        EnvioFacturaRecord(
            entidad="MUTUAL SER EPS", factura="HUS0000000052", estado="ENVIADA_PARCIALMENTE"
        )
    )
    db.commit()
    cuentas = _de(av.avance(db, p), "MUTUAL SER EPS")["cuentas"]
    assert cuentas["radicada"] == 1 and cuentas["listo"] == 1


def test_sin_lista_de_cartera_cuenta_por_los_conceptos_de_dgh(db):
    p = _proceso(
        db,
        _libro(
            inicial=None,
            conceptos=[
                _concepto("HUS0000000061", 161, "TA0201", "A1", 300, 1000),
                _concepto("HUS0000000061", 161, "TA0201", "A2", 200, 1000),
            ],
        ),
    )
    a = av.avance(db, p)
    (e,) = a["entidades"]
    assert e["glosas"] == 1 and e["valor"] == 500 and e["cuentas"]["sin_importar"] == 1


def test_no_cambia_ninguna_glosa(db):
    p = _proceso(db, _libro_de_mutual(("HUS0000000071", 171, 100)))
    g = _glosa(db, "HUS0000000071", 171, dictamen=ESCRITO)
    antes = (g.estado, g.workflow_state, g.veredicto_radicar, g.dictamen)
    av.avance(db, p)
    db.refresh(g)
    assert (g.estado, g.workflow_state, g.veredicto_radicar, g.dictamen) == antes


# ── Los procesos de antes, sin la lista guardada ───────────────────────────


def _como_uno_viejo(db, p) -> None:
    r = json.loads(p.resumen_json)
    del r["glosas_del_libro"]
    p.resumen_json = json.dumps(r)
    db.commit()


def test_un_proceso_viejo_lee_el_libro_guardado_una_sola_vez(db):
    p = _proceso(db, _libro_de_mutual(("HUS0000000081", 181, 100)))
    assert "glosas_del_libro" in json.loads(p.resumen_json)
    _como_uno_viejo(db, p)
    a = av.avance(db, p)
    assert a["disponible"] and a["total"]["glosas"] == 1
    guardado = json.loads(p.resumen_json)["glosas_del_libro"]
    assert guardado == {"MUTUAL SER EPS": [["HUS0000000081", "181", 100]]}
    # Ya guardadas, no hace falta el libro.
    procesos_entrada.ruta_del_libro(p).unlink()
    assert av.avance(db, p)["total"]["glosas"] == 1


def test_sin_el_libro_guardado_lo_dice_y_no_inventa(db):
    p = _proceso(db, _libro_de_mutual(("HUS0000000091", 191, 100)))
    _como_uno_viejo(db, p)
    procesos_entrada.ruta_del_libro(p).unlink()
    a = av.avance(db, p)
    assert a["disponible"] is False
    assert "ya no está guardado" in a["motivo"] and p.codigo in a["motivo"]
    assert a["entidades"] == [] and a["total"] is None


def test_un_libro_guardado_dañado_lo_dice(db):
    p = _proceso(db, _libro_de_mutual(("HUS0000000092", 192, 100)))
    _como_uno_viejo(db, p)
    procesos_entrada.ruta_del_libro(p).write_bytes(b"esto no es un Excel")
    a = av.avance(db, p)
    assert a["disponible"] is False and "no se pudo leer" in a["motivo"]


def test_no_escribe_en_un_proceso_que_todavia_revisa(db):
    contenido = _libro_de_mutual(("HUS0000000093", 193, 100))
    p = procesos_entrada.crear(db, usuario=COORD, archivo_nombre="LIBRO.xlsx", contenido=contenido)
    with pytest.raises(av.SinElLibro, match="todavía no terminó"):
        av.glosas_del_proceso(db, p)
    db.refresh(p)
    assert p.resumen_json is None


def test_la_pantalla_del_proceso_no_carga_la_lista_de_glosas(db):
    p = _proceso(db, _libro_de_mutual(("HUS0000000094", 194, 100)))
    d = procesos_entrada.detalle(db, p)
    assert "glosas_del_libro" not in d["resultado"]
