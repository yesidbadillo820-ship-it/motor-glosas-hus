"""Cada glosa de soportes recibe la plantilla de su documento, y nunca una que
cite una norma ya derogada el día del servicio.

QUÉ PASÓ (28-10-2026, Yesid probó en «Analizar glosa» tres glosas de soportes
del Dispensario, GL-6847 a GL-6849). La ubicación del soporte salió bien (MP-13),
pero los tres escritos quedaron NO LISTO por el resto del texto:

1. Copiaban de la base del PC la SO-G01 y la SO-G02 viejas («ANEXO TÉCNICO No. 5
   DE LA RESOLUCIÓN 3047 DE 2008», «RES. 4331/2012», «RIPS JSON RES.
   2275/2023»), y el revisor de citas las frenaba: la atención era del
   10-09-2026. La SO-G01, la SO-G02 y la SO-G04 del propio repositorio también
   nombran la 3047, y el revisor también las frena.
2. A toda SO le llegaba primero la SO-G01 («HISTORIA CLÍNICA INTEGRAL
   APORTADA»), también a la fluoroscopia (SO0801) y a la osteotomía (SO5801). Y
   el recuadro decía que la SO0801 «exige la historia clínica y la epicrisis».

Yesid, 28-10-2026: «dale, arregla el 1 y el 2».
"""

from __future__ import annotations

import datetime
import json
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_utc
from app.database import Base
from app.models.db import PlantillaGoldRecord
from app.services.catalogo_glosas import SOPORTE_QUE_PIDE_LA_CAUSAL, soportes_que_pide
from app.services.few_shot_gold import obtener_ejemplos_gold
from app.services.soportes_autodiscovery_service import SoportesIndexer, _clasificar_archivo

RAIZ = Path(__file__).resolve().parents[2]
SEPTIEMBRE_2026 = datetime.date(2026, 9, 10)  # el RIPS de las tres glosas de Yesid
JUNIO_2025 = datetime.date(2025, 6, 1)  # la Res. 3047 todavía regía

# Las glosas de la prueba de Yesid, como se las dio Claude (sin el valor).
FLUOROSCOPIA = (
    "SO0801 - Ausencia o inconsistencia en soportes que evidencian la práctica del apoyo "
    "diagnóstico - NO SE EVIDENCIA SOPORTE QUE DEMUESTRE LA REALIZACIÓN DEL SERVICIO "
    "FACTURADO - CUPS 873501 - FLUOROSCOPIA COMO GUIA PARA PROCEDIMIENTOS"
)
OSTEOTOMIA = (
    "SO5801 - Ausencia o inconsistencia en soportes de procedimientos quirúrgicos o "
    "intervencionistas - NO SE EVIDENCIA SOPORTE QUE DEMUESTRE LA REALIZACIÓN DEL SERVICIO "
    "FACTURADO - CUPS 772905 - OSTEOTOMIA EN FALANGE DE DEDO DE PIE"
)
MEDICAMENTO = (
    "SO0701 - Ausencia o inconsistencia en la hoja de administración de medicamentos - "
    "NO SE EVIDENCIA SOPORTE QUE DEMUESTRE LA REALIZACIÓN DEL SERVICIO FACTURADO - "
    "CUPS 224249-2"
)
HISTORIA = "SO2101 - NO SE ADJUNTA LA HISTORIA CLINICA QUE SOPORTE LA ATENCION - CUPS 890202"

# La SO-G01 que guardaba la base del PC (scripts/banco_objeciones_glosas_hus.py,
# mayo de 2026): funda la defensa en la Res. 3047 y no dice que la sustituyeron.
SO_G01_VIEJA = (
    "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE PRESUNTA AUSENCIA DE SOPORTE EN HISTORIA "
    "CLÍNICA, DADO QUE LA HISTORIA CLÍNICA INTEGRAL DEL USUARIO FUE EFECTIVAMENTE REMITIDA "
    "COMO PARTE DE LOS SOPORTES DE LA CUENTA DE COBRO, EN CUMPLIMIENTO DE LA RESOLUCIÓN 1995 "
    "DE 1999 (PRINCIPIOS DE INTEGRALIDAD, SECUENCIALIDAD, RACIONALIDAD CIENTÍFICA Y "
    "OPORTUNIDAD), DE LA RESOLUCIÓN 839 DE 2017 Y DEL ANEXO TÉCNICO No. 5 DE LA RESOLUCIÓN "
    "3047 DE 2008. LA HISTORIA CLÍNICA CONSTITUYE UN DOCUMENTO ÚNICO E INDIVISIBLE CUYAS "
    "PARTES SON COMPLEMENTARIAS Y CONFORMAN UN TODO PROBATORIO INDIVISIBLE. SE SOLICITA EL "
    "LEVANTAMIENTO DE LA GLOSA Y EL PAGO ÍNTEGRO DE LO FACTURADO."
)


@pytest.fixture
def db():
    """El banco de soportes del repositorio, servido por usos como en el PC: la
    SO-G01 es la más usada."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    banco = json.loads((RAIZ / "data" / "plantillas_hus_base.json").read_text(encoding="utf-8"))
    so = [p for p in banco["plantillas"] if p["codigo_glosa"].startswith("SO")]
    for i, p in enumerate(so):
        s.add(
            PlantillaGoldRecord(
                eps="GENERICO",
                codigo_glosa=p["codigo_glosa"],
                tipo="PLANTILLA_HUS_BASE",
                titulo=p["titulo"],
                argumento=p["argumento"],
                usos=100 - i,
                activa=1,
                creado_en=ahora_utc(),
            )
        )
    s.commit()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


def _servidas(db, codigo: str, texto: str, dia=None) -> list[str]:
    por_id = {r.id: r.codigo_glosa for r in db.query(PlantillaGoldRecord).all()}
    ejemplos = obtener_ejemplos_gold(
        db, "DISPENSARIO MEDICO", codigo, texto_glosa=texto, primer_dia_del_servicio=dia
    )
    return [por_id.get(e["id"], e["fuente"]) for e in ejemplos]


class TestCadaGlosaRecibeLaPlantillaDeSuDocumento:
    def test_la_fluoroscopia_recibe_la_de_apoyo_diagnostico(self, db):
        assert _servidas(db, "SO0801", FLUOROSCOPIA, SEPTIEMBRE_2026) == ["SO-G08"]

    def test_la_hoja_de_administracion_recibe_la_suya(self, db):
        assert _servidas(db, "SO0701", MEDICAMENTO, SEPTIEMBRE_2026) == ["SO-G07"]

    def test_la_osteotomia_recibe_la_de_descripcion_quirurgica_si_la_3047_regia(self, db):
        assert _servidas(db, "SO5801", OSTEOTOMIA, JUNIO_2025) == ["SO-G04"]

    def test_la_de_historia_clinica_solo_si_la_glosa_habla_de_la_historia(self, db):
        for codigo, texto in (
            ("SO0801", FLUOROSCOPIA),
            ("SO5801", OSTEOTOMIA),
            ("SO0701", MEDICAMENTO),
        ):
            for dia in (None, JUNIO_2025, SEPTIEMBRE_2026):
                servidas = _servidas(db, codigo, texto, dia)
                assert "SO-G01" not in servidas and "SO-G10" not in servidas, (codigo, dia)
        assert "SO-G10" in _servidas(db, "SO2101", HISTORIA, SEPTIEMBRE_2026)


class TestNoSeSirveLaQueCitaUnaNormaDerogada:
    def test_la_de_descripcion_quirurgica_no_se_sirve_en_septiembre_de_2026(self, db):
        # Nombra la 3047 («QUE SUSTITUYÓ EL ANEXO TÉCNICO No. 5…») y el revisor de
        # citas la frena para una atención posterior al 01-04-2026.
        assert _servidas(db, "SO5801", OSTEOTOMIA, SEPTIEMBRE_2026) == []

    def test_la_vieja_de_la_base_del_pc_no_se_sirve(self, db):
        db.add(
            PlantillaGoldRecord(
                eps="GENERICO",
                codigo_glosa="SO-G01",
                tipo="PLANTILLA_HUS_BASE",
                titulo="HISTORIA CLÍNICA INTEGRAL APORTADA — RES. 1995/1999",
                argumento=SO_G01_VIEJA,
                usos=500,
                activa=1,
                creado_en=ahora_utc(),
            )
        )
        db.commit()
        vieja = db.query(PlantillaGoldRecord).filter_by(usos=500).one().id
        ids = [
            e["id"]
            for e in obtener_ejemplos_gold(
                db,
                "DISPENSARIO MEDICO",
                "SO2101",
                texto_glosa=HISTORIA,
                primer_dia_del_servicio=SEPTIEMBRE_2026,
            )
        ]
        assert vieja not in ids
        assert ids, "la SO-G10, que no cita la 3047, sí se sirve"

    def test_con_la_3047_vigente_la_vieja_si_se_sirve(self, db):
        db.add(
            PlantillaGoldRecord(
                eps="GENERICO",
                codigo_glosa="SO-G01",
                tipo="PLANTILLA_HUS_BASE",
                titulo="vieja",
                argumento=SO_G01_VIEJA,
                usos=500,
                activa=1,
                creado_en=ahora_utc(),
            )
        )
        db.commit()
        vieja = db.query(PlantillaGoldRecord).filter_by(usos=500).one().id
        for dia in (None, JUNIO_2025):
            ids = [
                e["id"]
                for e in obtener_ejemplos_gold(
                    db,
                    "DISPENSARIO MEDICO",
                    "SO2101",
                    texto_glosa=HISTORIA,
                    primer_dia_del_servicio=dia,
                )
            ]
            assert ids[0] == vieja, dia


class TestLaCausalPideSuDocumento:
    @pytest.mark.parametrize(
        "codigo,primero",
        [
            ("SO0601", "descripcion_quirurgica"),
            ("SO0701", "hoja_administracion_medicamentos"),
            ("SO0801", "pdx"),
            ("SO3701", "otros_procedimientos"),
            ("SO3901", "comprobante_recibido_cobro"),
            ("SO4001", "registro_anestesia"),
            ("SO4101", "descripcion_quirurgica"),
            ("SO5801", "descripcion_quirurgica"),
        ],
    )
    def test_primero_el_documento_de_la_causal(self, codigo, primero):
        assert soportes_que_pide(codigo)[0] == primero

    def test_la_sopa_de_la_familia_queda_para_las_demas(self):
        assert soportes_que_pide("SO0201") == ("historia_clinica", "epicrisis")
        # La de la epicrisis ya la pide en la regla de la familia (y la historia
        # se lee cuando falta: test_revision_b_soportes.py).
        assert soportes_que_pide("SO3401") == ("historia_clinica", "epicrisis")
        assert soportes_que_pide("SO4201") == ()

    def test_ningun_documento_sale_crudo_en_el_recuadro_ni_para_la_ia(self):
        from app.api.routers.analizar import _NOMBRE_DEL_SOPORTE
        from app.services.anexos_soportes import _COMO_SE_LLAMA

        tipos = {t for pedido in SOPORTE_QUE_PIDE_LA_CAUSAL.values() for t in pedido}
        assert tipos - set(_NOMBRE_DEL_SOPORTE) == set()
        assert tipos - set(_COMO_SE_LLAMA) == set()


class TestElIndexadorReconoceElDqxYElRan:
    def test_por_su_nombre(self):
        assert _clasificar_archivo("DQX_900006037_HUS568218.pdf") == (
            "DQX",
            "descripcion_quirurgica",
        )
        assert _clasificar_archivo("RAN_900006037_HUS568235.pdf") == ("RAN", "registro_anestesia")

    def test_el_indice_guardado_como_otro_se_corrige_al_arrancar(self, tmp_path, monkeypatch):
        env = tmp_path / "9.SEPTIEMBRE - SOPORTES RADICACION" / "DISPENSARIO" / "ENV-1-OK"
        env.mkdir(parents=True)
        (env / "DQX_900006037_HUS568218.pdf").write_text("x", encoding="utf-8")
        destino = tmp_path.parent / f"cache_{tmp_path.name}" / "soportes_indice.json"
        monkeypatch.setattr(SoportesIndexer, "_ruta_cache", lambda self: destino)
        SoportesIndexer(raiz=str(tmp_path), ttl_segundos=3600).rebuild()
        # Así quedó guardado el índice del PC antes de este cambio.
        datos = json.loads(destino.read_text(encoding="utf-8"))
        for filas in datos["indice"].values():
            for f in filas:
                f["tipo"], f["tipo_codigo"] = "otro", "OTRO"
        destino.write_text(json.dumps(datos), encoding="utf-8")

        reiniciado = SoportesIndexer(raiz=str(tmp_path), ttl_segundos=3600)
        tipos = {s["tipo"] for s in reiniciado.lookup("HUS0000568218", auto_rebuild=False)}
        assert tipos == {"descripcion_quirurgica"}
