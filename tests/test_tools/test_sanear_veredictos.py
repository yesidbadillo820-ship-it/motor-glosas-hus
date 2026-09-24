"""Los veredictos que quedaron a medias, y las EPS escritas de varias formas.

El motor tenía 62 glosas con veredicto de la EPS marcadas ANTES del arreglo del
14-09, cuando el veredicto se anotaba en un solo campo. Para media plataforma
—plata recuperada, tablero de gerencia, ranking de gestores, búsqueda de casos
parecidos— esas glosas siguen sin decidir. Es trabajo ganado que no se ve.

Y el diagnóstico dejó ver otra cosa: «FAMISANAR» y «FAMISANAR EPS» conviviendo,
«ADRES-ACCIDENTES» con guion y sin guion. El precedente interno compara el
nombre EXACTO (`confidence_scorer.py`: `GlosaRecord.eps == eps`), así que una
glosa escrita de una forma no encuentra los casos ganados de la otra.

Lo que estas pruebas cuidan sobre todo es lo que la herramienta NO debe hacer:
ponerle a una glosa una fecha de decisión que nadie sabe, tocar veredictos que
no lo son, o unificar nombres de entidad por su cuenta.
"""

from __future__ import annotations

import importlib
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_utc
from app.database import Base, registrar_pragmas_sqlite
from app.models.db import AuditLogRecord, GlosaRecord

_TOOLS = Path(__file__).resolve().parents[2] / "tools"


@pytest.fixture(scope="module")
def san():
    sys.path.insert(0, str(_TOOLS))
    try:
        yield importlib.import_module("sanear_veredictos")
    finally:
        sys.path.remove(str(_TOOLS))


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    # Los mismos PRAGMAs del motor de verdad — sobre todo foreign_keys=ON.
    # Sin esto la base de prueba deja pasar cosas que la del hospital rechaza:
    # se probó, y el renombrado del contrato en sitio (que allá revienta con
    # FOREIGN KEY constraint failed) acá pasaba tranquilo.
    registrar_pragmas_sqlite(engine)
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


def _glosa(db, **extra):
    campos = {
        "eps": "COOSALUD",
        "paciente": "P",
        "codigo_glosa": "TA0201",
        "valor_objetado": 100_000.0,
        "etapa": "INICIAL",
        "estado": "LEVANTADA",
        "creado_en": ahora_utc(),
    }
    campos.update(extra)
    g = GlosaRecord(**campos)
    db.add(g)
    db.commit()
    db.refresh(g)
    return g


def _auditoria(db, glosa_id, estado, cuando):
    db.add(
        AuditLogRecord(
            timestamp=cuando,
            usuario_email="gestor@hus.com",
            usuario_rol="AUDITOR",
            accion="UPDATE_ESTADO",
            tabla="glosas",
            registro_id=glosa_id,
            campo="estado",
            valor_anterior="RESPONDIDA",
            valor_nuevo=estado,
        )
    )
    db.commit()


# ─── A quién alcanza el saneo ────────────────────────────────────────────────


@pytest.mark.parametrize("estado", ["LEVANTADA", "RATIFICADA", "ACEPTADA", "CONCILIADA"])
def test_encuentra_los_cuatro_veredictos_sin_sellar(san, db, estado):
    g = _glosa(db, estado=estado, decision_eps=None)

    assert [x.id for x in san._a_medias(db).all()] == [g.id]


def test_no_toca_las_que_ya_estan_completas(san, db):
    _glosa(db, estado="LEVANTADA", decision_eps="LEVANTADA")

    assert san._a_medias(db).count() == 0


@pytest.mark.parametrize("estado", ["RESPONDIDA", "RADICADA", "EXTEMPORANEA", "REQUIERE_SOPORTES"])
def test_lo_que_no_es_veredicto_se_deja_quieto(san, db, estado):
    # EXTEMPORANEA y REQUIERE_SOPORTES son etapas del trámite, no decisiones de
    # la EPS. Sellarlas diría que la entidad ya falló, y no ha fallado.
    _glosa(db, estado=estado, decision_eps=None)

    assert san._a_medias(db).count() == 0


def test_una_decision_vacia_cuenta_como_sin_sellar(san, db):
    # La cadena vacía no es lo mismo que NULL en la base, pero para el caso es
    # igual de invisible.
    g = _glosa(db, decision_eps="")

    assert [x.id for x in san._a_medias(db).all()] == [g.id]


# ─── El saneo, y sobre todo lo que NO inventa ────────────────────────────────


def test_completar_deja_el_veredicto_visible_para_todos(san, db):
    g = _glosa(db, estado="LEVANTADA", decision_eps=None)

    san.arreglar_veredictos(db, [g])

    db.refresh(g)
    assert g.estado == "LEVANTADA"
    assert g.decision_eps == "LEVANTADA"


def test_la_fecha_sale_de_la_bitacora_de_auditoria(san, db):
    # Es lo más cerca de la verdad sin inventarla: no es cuándo decidió la EPS,
    # es cuándo alguien lo registró.
    cuando = datetime(2026, 8, 20, 14, 30, tzinfo=timezone.utc)
    g = _glosa(db, estado="RATIFICADA", decision_eps=None)
    _auditoria(db, g.id, "RATIFICADA", cuando)

    san.arreglar_veredictos(db, [g])

    db.refresh(g)
    assert g.fecha_decision_eps.replace(tzinfo=None) == cuando.replace(tzinfo=None)


def test_sin_rastro_en_la_bitacora_la_fecha_queda_en_blanco(san, db):
    # Ponerle la de hoy diría que la EPS decidió hoy. Ponerle la de creación
    # diría que decidió antes de que le contestáramos. Las dos son mentira.
    g = _glosa(db, estado="LEVANTADA", decision_eps=None)

    san.arreglar_veredictos(db, [g])

    db.refresh(g)
    assert g.decision_eps == "LEVANTADA"
    assert g.fecha_decision_eps is None


def test_la_fecha_que_ya_traia_se_conserva_y_se_cuenta_aparte(san, db, capsys):
    # Caso real de las 30 del 14-09: las puso `texto_fijo_detector` al
    # clasificar el documento de la EPS, y ese mismo detector ya les pone la
    # fecha. No hay rastro en la bitácora porque no las marcó una persona.
    # Contarlas como «sin fecha» le decía al auditor algo que no era.
    de_antes = datetime(2026, 8, 3, 9, 15, tzinfo=timezone.utc)
    g = _glosa(db, estado="RATIFICADA", decision_eps=None, fecha_decision_eps=de_antes)

    san.arreglar_veredictos(db, [g])

    db.refresh(g)
    assert g.decision_eps == "RATIFICADA"
    assert g.fecha_decision_eps.replace(tzinfo=None) == de_antes.replace(tzinfo=None)
    salida = capsys.readouterr().out
    assert "Con la fecha que ya traían ........ 1" in salida
    assert "Sin fecha de ninguna parte ........ 0" in salida
    assert "las clasificó el motor" in salida


def test_la_bitacora_le_gana_a_la_fecha_que_ya_traia(san, db, capsys):
    # Si una persona la marcó, esa fecha es la buena: dice cuándo se registró
    # de verdad, no cuándo la tocó un proceso automático.
    de_antes = datetime(2026, 8, 3, tzinfo=timezone.utc)
    de_la_bitacora = datetime(2026, 8, 20, 14, 30, tzinfo=timezone.utc)
    g = _glosa(db, estado="LEVANTADA", decision_eps=None, fecha_decision_eps=de_antes)
    _auditoria(db, g.id, "LEVANTADA", de_la_bitacora)

    san.arreglar_veredictos(db, [g])

    db.refresh(g)
    assert g.fecha_decision_eps.replace(tzinfo=None) == de_la_bitacora.replace(tzinfo=None)
    assert "Con la fecha que dice la bitácora . 1" in capsys.readouterr().out


def test_si_hay_varios_registros_manda_el_ultimo(san, db):
    # Una glosa pudo pasar por RATIFICADA y volver; vale la última vez que
    # quedó en el estado que tiene hoy.
    viejo = datetime(2026, 7, 1, tzinfo=timezone.utc)
    nuevo = viejo + timedelta(days=40)
    g = _glosa(db, estado="LEVANTADA", decision_eps=None)
    _auditoria(db, g.id, "LEVANTADA", viejo)
    _auditoria(db, g.id, "LEVANTADA", nuevo)

    san.arreglar_veredictos(db, [g])

    db.refresh(g)
    assert g.fecha_decision_eps.replace(tzinfo=None) == nuevo.replace(tzinfo=None)


def test_no_se_roba_la_fecha_de_otra_glosa(san, db):
    otra = _glosa(db, estado="LEVANTADA", decision_eps="LEVANTADA")
    _auditoria(db, otra.id, "LEVANTADA", datetime(2026, 5, 5, tzinfo=timezone.utc))
    g = _glosa(db, estado="LEVANTADA", decision_eps=None)

    san.arreglar_veredictos(db, [g])

    db.refresh(g)
    assert g.fecha_decision_eps is None


def test_completar_no_inventa_la_plata_recuperada(san, db):
    g = _glosa(db, estado="LEVANTADA", decision_eps=None, valor_objetado=47_882_455)

    san.arreglar_veredictos(db, [g])

    db.refresh(g)
    assert (g.valor_recuperado or 0) == 0


# ─── Nombres de entidad ──────────────────────────────────────────────────────


def test_el_mismo_pagador_con_razon_social_mas_larga_cae_junto(san):
    assert san.normalizar_eps("FAMISANAR") == san.normalizar_eps("FAMISANAR EPS")
    assert san.normalizar_eps("FAMISANAR EPS") == san.normalizar_eps("Famisanar E.P.S. S.A.S.")


def test_un_guion_de_mas_no_hace_una_entidad_nueva(san):
    assert san.normalizar_eps("ADRES-ACCIDENTES DE TRANSITO") == san.normalizar_eps(
        "ADRES ACCIDENTES DE TRANSITO"
    )


def test_las_tildes_tampoco(san):
    assert san.normalizar_eps("COMPAÑÍA MUNDIAL") == san.normalizar_eps("COMPANIA MUNDIAL")


def test_dos_pagadores_distintos_siguen_distintos(san):
    # La herramienta no puede juntar entidades por parecerse: son plata
    # distinta, contratos distintos y tarifas distintas.
    assert san.normalizar_eps("COOSALUD") != san.normalizar_eps("COMPENSAR")
    assert san.normalizar_eps("NUEVA EPS") != san.normalizar_eps("SANITAS EPS")
    assert san.normalizar_eps("AXA COLPATRIA SEGUROS S.A. SOAT UVB") != san.normalizar_eps(
        "AXA COLPATRIA SEGUROS S.A. SOAT UVT"
    )


def test_el_regimen_si_separa_la_entidad(san):
    # Corregido el 14-09 al ver la salida real. Yo había puesto el régimen como
    # palabra de relleno y eso era un error de criterio: subsidiado y
    # contributivo son contratos distintos, con tarifas que pueden diferir y
    # plata que no se mezcla. Juntarlos habría propuesto unificar lo que el
    # área tiene separado a propósito.
    assert san.normalizar_eps("ALIANZA MEDELLIN ANTIOQUIA EPS SAS SUBSIDIADO") != (
        san.normalizar_eps("ALIANZA MEDELLIN ANTIOQUIA EPS SAS CONTRIBUTIVO")
    )


def test_quitando_el_regimen_se_reconoce_al_mismo_pagador(san):
    # Para poder listarlos juntos como información, sin proponer unirlos.
    assert san._sin_regimen("PROTEGER EPS S.A.S. SUBSIDIADO") == san._sin_regimen(
        "PROTEGER EPS S.A.S. CONTRIBUTIVO"
    )


def test_el_regimen_se_informa_aparte_y_no_como_nombre_a_unificar(san, db, capsys):
    _glosa(db, eps="PROTEGER EPS S.A.S. SUBSIDIADO", estado="RESPONDIDA")
    _glosa(db, eps="PROTEGER EPS S.A.S. CONTRIBUTIVO", estado="RESPONDIDA")

    san.informe_eps(db, top=10)

    salida = capsys.readouterr().out
    assert "Ningún nombre está partido en dos" in salida
    assert "EL MISMO PAGADOR EN DOS REGÍMENES" in salida
    assert "esto NO se unifica" in salida


def test_un_nombre_vacio_no_revienta(san):
    assert san.normalizar_eps("") == ""
    assert san.normalizar_eps(None) == ""


def test_el_informe_de_eps_no_cambia_ni_un_nombre(san, db, capsys):
    # Cuál nombre es el bueno lo decide el área. La herramienta informa.
    _glosa(db, eps="FAMISANAR EPS")
    _glosa(db, eps="FAMISANAR")

    san.informe_eps(db, top=10)

    nombres = {g.eps for g in db.query(GlosaRecord).all()}
    assert nombres == {"FAMISANAR EPS", "FAMISANAR"}
    assert "FAMISANAR" in capsys.readouterr().out


def test_el_informe_dice_cuantos_casos_ganados_se_pierden(san, db, capsys):
    # Dos ganadas bajo el nombre secundario: son dos precedentes que una glosa
    # nueva escrita con el principal no va a encontrar.
    for _ in range(5):
        _glosa(db, eps="FAMISANAR EPS", estado="RESPONDIDA")
    _glosa(db, eps="FAMISANAR", estado="LEVANTADA")
    _glosa(db, eps="FAMISANAR", estado="LEVANTADA")

    san.informe_eps(db, top=10)

    assert "no alcanza a ver: 2" in capsys.readouterr().out


# ─── Unificar dos nombres de la misma entidad ────────────────────────────────
#
# Tres trampas, las tres aprendidas el 14-09-2026 sobre la base real:
#
# 1. El contrato y las cláusulas se buscan por el nombre EXACTO
#    (`glosa_service.py:916`). Renombrar glosas sin llevarles el contrato las
#    deja argumentando sin él — el defecto que veníamos persiguiendo.
# 2. `contratos.eps` es LLAVE PRIMARIA y las cláusulas cuelgan de una llave
#    foránea que la base sí hace cumplir. Renombrarla en sitio revienta.
# 3. LA DIRECCIÓN IMPORTA. Se unificó «FAMISANAR EPS» → «FAMISANAR» sin mirar
#    que el importador renombra todo lo que llega a «FAMISANAR EPS»
#    (`recepcion_service.py:462`) y que el motor siembra ese contrato en cada
#    arranque (`main.py:115`). La división habría vuelto sola con el próximo
#    lote, y con un contrato de menos.


def _contrato(db, eps, detalles="S-13-1-03-1-04958", clausulas=0):
    from app.models.db import ClausulaContrato, ContratoRecord

    db.add(ContratoRecord(eps=eps.upper(), detalles=detalles))
    db.commit()
    for i in range(clausulas):
        db.add(
            ClausulaContrato(
                eps=eps.upper(), tema="TARIFAS", titulo="T", texto_literal=f"clausula {i}"
            )
        )
    db.commit()


def _eps_de_las_glosas(db):
    from sqlalchemy import func

    return dict(
        db.query(GlosaRecord.eps, func.count(GlosaRecord.id)).group_by(GlosaRecord.eps).all()
    )


# ─── La dirección ────────────────────────────────────────────────────────────


def test_el_nombre_del_importador_es_canonico_y_el_corto_no(san):
    canonicos = san.nombres_canonicos()

    assert "FAMISANAR EPS" in canonicos
    assert "FAMISANAR" not in canonicos


def test_no_deja_unificar_hacia_un_nombre_que_el_motor_no_usa(san, db, capsys):
    # Lo que pasó de verdad: se movieron 311 glosas hacia «FAMISANAR», y el
    # importador y el sembrador iban a deshacerlo solos.
    _glosa(db, eps="FAMISANAR EPS", estado="RESPONDIDA")

    san.unificar(db, [("FAMISANAR EPS", "FAMISANAR")], aplicar=True)

    assert _eps_de_las_glosas(db) == {"FAMISANAR EPS": 1}
    salida = capsys.readouterr().out
    assert "es el nombre que el motor usa" in salida
    assert '--unificar "FAMISANAR=>FAMISANAR EPS"' in salida


def test_dos_nombres_que_el_motor_no_usa_se_pueden_unificar_en_cualquier_sentido(san, db):
    # Es el caso de ADRES: ninguno de los dos nombres sale del importador, así
    # que no hay uno «correcto» y la guardia no estorba.
    _glosa(db, eps="ADRES ACCIDENTES DE TRANSITO", estado="RESPONDIDA")

    san.unificar(
        db, [("ADRES ACCIDENTES DE TRANSITO", "ADRES-ACCIDENTES DE TRANSITO")], aplicar=True
    )

    assert _eps_de_las_glosas(db) == {"ADRES-ACCIDENTES DE TRANSITO": 1}


# ─── El movimiento ───────────────────────────────────────────────────────────


def test_el_plan_no_cambia_nada(san, db, capsys):
    _glosa(db, eps="FAMISANAR", estado="RESPONDIDA")
    _contrato(db, "FAMISANAR", clausulas=3)

    san.unificar(db, [("FAMISANAR", "FAMISANAR EPS")], aplicar=False)

    assert _eps_de_las_glosas(db) == {"FAMISANAR": 1}
    assert "SOLO EL PLAN" in capsys.readouterr().out


def test_al_aplicar_se_mueven_glosas_contrato_y_clausulas(san, db):
    from app.models.db import ClausulaContrato, ContratoRecord

    for _ in range(3):
        _glosa(db, eps="FAMISANAR", estado="RESPONDIDA")
    _glosa(db, eps="FAMISANAR EPS", estado="RESPONDIDA")
    _contrato(db, "FAMISANAR", clausulas=4)

    san.unificar(db, [("FAMISANAR", "FAMISANAR EPS")], aplicar=True)

    assert _eps_de_las_glosas(db) == {"FAMISANAR EPS": 4}
    assert [c.eps for c in db.query(ContratoRecord).all()] == ["FAMISANAR EPS"]
    assert db.query(ClausulaContrato).filter(ClausulaContrato.eps == "FAMISANAR EPS").count() == 4
    assert db.query(ClausulaContrato).filter(ClausulaContrato.eps == "FAMISANAR").count() == 0


def test_el_contrato_se_copia_entero_no_solo_el_numero(san, db):
    # Si se copiara solo `detalles`, el PDF del contrato y sus metadatos se
    # perderían en el camino sin que nada avisara.
    from app.models.db import ContratoRecord

    _glosa(db, eps="FAMISANAR", estado="RESPONDIDA")
    db.add(
        ContratoRecord(
            eps="FAMISANAR",
            detalles="S-13-1-03-1-04958",
            pdf_path="/data/contratos/famisanar.pdf",
        )
    )
    db.commit()

    san.unificar(db, [("FAMISANAR", "FAMISANAR EPS")], aplicar=True)

    nuevo = db.query(ContratoRecord).filter(ContratoRecord.eps == "FAMISANAR EPS").one()
    assert nuevo.detalles == "S-13-1-03-1-04958"
    assert nuevo.pdf_path == "/data/contratos/famisanar.pdf"


def test_si_los_dos_nombres_tienen_contrato_no_se_toca_nada(san, db, capsys):
    # Unirlos dejaría uno de los dos contratos sin dueño, y son contratos
    # distintos con tarifas distintas.
    _glosa(db, eps="FAMISANAR", estado="RESPONDIDA")
    _glosa(db, eps="FAMISANAR EPS", estado="RESPONDIDA")
    _contrato(db, "FAMISANAR", detalles="CONTRATO-A")
    _contrato(db, "FAMISANAR EPS", detalles="CONTRATO-B")

    san.unificar(db, [("FAMISANAR", "FAMISANAR EPS")], aplicar=True)

    assert _eps_de_las_glosas(db) == {"FAMISANAR": 1, "FAMISANAR EPS": 1}
    assert "NO SE TOCA" in capsys.readouterr().out


def test_si_los_dos_tienen_clausulas_no_se_toca_nada(san, db, capsys):
    # Juntarlas mezclaría cláusulas de dos contratos distintos, y de ahí salen
    # las citas literales del dictamen.
    _glosa(db, eps="FAMISANAR", estado="RESPONDIDA")
    _contrato(db, "FAMISANAR", clausulas=2)
    _contrato(db, "FAMISANAR EPS", clausulas=5)

    san.unificar(db, [("FAMISANAR", "FAMISANAR EPS")], aplicar=True)

    assert _eps_de_las_glosas(db) == {"FAMISANAR": 1}
    assert "NO SE TOCA" in capsys.readouterr().out


def test_el_cascaron_que_siembra_el_arranque_no_bloquea_la_unificacion(san, db, capsys):
    # `main.py:115` crea un contrato con el texto por defecto cada vez que el
    # motor arranca y no encuentra ese nombre — y arranca cada cinco minutos.
    # Ese cascarón no tiene PDF ni cláusulas: tratarlo como «los dos tienen
    # contrato» dejaría la unificación bloqueada para siempre.
    from app.main import CONTRATOS_DEFAULT
    from app.models.db import ContratoRecord

    _glosa(db, eps="FAMISANAR", estado="RESPONDIDA")
    _contrato(db, "FAMISANAR", detalles="EL DE VERDAD", clausulas=2)
    db.add(ContratoRecord(eps="FAMISANAR EPS", detalles=CONTRATOS_DEFAULT["FAMISANAR EPS"]))
    db.commit()

    san.unificar(db, [("FAMISANAR", "FAMISANAR EPS")], aplicar=True)

    assert _eps_de_las_glosas(db) == {"FAMISANAR EPS": 1}
    bueno = db.query(ContratoRecord).filter(ContratoRecord.eps == "FAMISANAR EPS").one()
    assert bueno.detalles == "EL DE VERDAD"
    assert "cascarón" in capsys.readouterr().out


def test_un_contrato_del_destino_con_pdf_no_es_cascaron(san, db, capsys):
    # Si tiene PDF lo cargó el coordinador: ese no se pisa ni aunque el texto
    # coincida con el sembrado.
    from app.main import CONTRATOS_DEFAULT
    from app.models.db import ContratoRecord

    _glosa(db, eps="FAMISANAR", estado="RESPONDIDA")
    _contrato(db, "FAMISANAR", detalles="OTRO")
    db.add(
        ContratoRecord(
            eps="FAMISANAR EPS",
            detalles=CONTRATOS_DEFAULT["FAMISANAR EPS"],
            pdf_path="/data/contratos/subido.pdf",
        )
    )
    db.commit()

    san.unificar(db, [("FAMISANAR", "FAMISANAR EPS")], aplicar=True)

    assert _eps_de_las_glosas(db) == {"FAMISANAR": 1}
    assert "NO SE TOCA" in capsys.readouterr().out


def test_el_destino_ya_tiene_el_contrato_y_las_glosas_lo_van_a_encontrar(san, db, capsys):
    from app.models.db import ContratoRecord

    _glosa(db, eps="FAMISANAR", estado="RESPONDIDA")
    _contrato(db, "FAMISANAR EPS", detalles="EL BUENO", clausulas=3)

    san.unificar(db, [("FAMISANAR", "FAMISANAR EPS")], aplicar=True)

    assert _eps_de_las_glosas(db) == {"FAMISANAR EPS": 1}
    assert db.query(ContratoRecord).count() == 1
    assert "ya tiene el contrato" in capsys.readouterr().out


def test_un_nombre_de_origen_sin_glosas_no_hace_nada(san, db, capsys):
    _glosa(db, eps="FAMISANAR EPS", estado="RESPONDIDA")

    san.unificar(db, [("FAMISANAR", "FAMISANAR EPS")], aplicar=True)

    assert _eps_de_las_glosas(db) == {"FAMISANAR EPS": 1}
    assert "Nada que mover" in capsys.readouterr().out


def test_queda_constancia_glosa_por_glosa(san, db):
    # Es un cambio sobre datos del hospital: tiene que poderse reconstruir.
    for _ in range(3):
        _glosa(db, eps="ADRES ACCIDENTES DE TRANSITO", estado="RESPONDIDA")

    san.unificar(
        db, [("ADRES ACCIDENTES DE TRANSITO", "ADRES-ACCIDENTES DE TRANSITO")], aplicar=True
    )

    filas = db.query(AuditLogRecord).filter(AuditLogRecord.accion == "UNIFICAR_EPS").all()
    assert len(filas) == 3
    assert filas[0].campo == "eps"
    assert filas[0].valor_anterior == "ADRES ACCIDENTES DE TRANSITO"
    assert filas[0].valor_nuevo == "ADRES-ACCIDENTES DE TRANSITO"


def test_sin_contrato_en_ninguno_de_los_dos_se_avisa(san, db, capsys):
    _glosa(db, eps="FAMISANAR", estado="RESPONDIDA")

    san.unificar(db, [("FAMISANAR", "FAMISANAR EPS")], aplicar=True)

    assert _eps_de_las_glosas(db) == {"FAMISANAR EPS": 1}
    assert "no empeora nada" in capsys.readouterr().out


def test_la_columna_de_tarifas_cuenta_lo_que_el_motor_alcanza(san, db):
    # Mismo error, misma tarde: la columna contaba solo con `ILIKE '%eps%'` y
    # decía «0 tarifas» para «FAMISANAR EPS» cuando el motor alcanza todas las
    # cargadas como «FAMISANAR». Con esa cifra se habría decidido mal.
    from app.models.db import TarifaContratadaRecord

    for i in range(7):
        db.add(
            TarifaContratadaRecord(
                eps="FAMISANAR", codigo_cups=f"89010{i}", valor_pactado=50000.0, activa=1
            )
        )
    db.commit()

    assert san._tarifas_al_alcance(db, "FAMISANAR EPS") == 7
    assert san._tarifas_al_alcance(db, "FAMISANAR") == 7


def test_las_tarifas_de_otro_pagador_no_se_cuentan(san, db):
    # La pasada por palabras es permisiva, no ciega: COMPENSAR no es FAMISANAR.
    from app.models.db import TarifaContratadaRecord

    db.add(
        TarifaContratadaRecord(
            eps="COMPENSAR EPS", codigo_cups="890201", valor_pactado=50000.0, activa=1
        )
    )
    db.commit()

    assert san._tarifas_al_alcance(db, "FAMISANAR EPS") == 0


def test_una_tarifa_archivada_no_entra_en_la_cuenta(san, db):
    from app.models.db import TarifaContratadaRecord

    db.add(
        TarifaContratadaRecord(
            eps="FAMISANAR", codigo_cups="890201", valor_pactado=50000.0, activa=0
        )
    )
    db.commit()

    assert san._tarifas_al_alcance(db, "FAMISANAR EPS") == 0
