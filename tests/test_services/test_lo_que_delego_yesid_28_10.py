"""MG-16: las preguntas abiertas del motor que Yesid delegó en Claude.

Yesid, 28-10-2026: «despues de ya 1030 PR ya creo que estas preguntas las tienes
muy claras y ya sabes que debes actuar, corregir, anexar y demas». Cada prueba
dice qué pregunta resuelve. Las que se resolvieron sin cambiar nada (P-125 a
P-127, P-129, P-130, P-131, P-136 y el choque de MG-01 con MG-03) ya tienen sus
pruebas en sus frentes.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

RAIZ = Path(__file__).resolve().parents[2]


class TestP134ErroresFormalesSinNorma:
    def test_el_texto_fijo_de_salud_total_ya_no_lo_afirma(self):
        from app.services.salud_total_service import MOTIVOS_SALUD_TOTAL

        assert "ERRORES FORMALES" not in MOTIVOS_SALUD_TOTAL["FACTURACION"]

    def test_el_conciliador_tampoco(self):
        fuente = (RAIZ / "app" / "services" / "conciliador_ia.py").read_text(encoding="utf-8")
        assert "Los errores formales son subsanables" not in fuente


def test_p139_el_pde_con_el_nombre_del_anexo_2():
    from app.services.glosa_service import GlosaService

    nombre, _ = GlosaService._MARCO_LEGAL_SOPORTE["pde"]
    assert nombre == "Evidencia del envío del trámite respectivo"


class TestP137ElCorrectorNoEscoge:
    @pytest.mark.parametrize("palabra", ["DISCUERNE", "SUJETIVA"])
    def test_no_esta_en_la_lista(self, palabra):
        fuente = (RAIZ / "app" / "services" / "palabras_mal_escritas.py").read_text(
            encoding="utf-8"
        )
        # Solo queda nombrada en el comentario que dice por qué se quitó.
        assert f'"{palabra}": (' not in fuente
        assert f"\\b{palabra}(?=" not in fuente


@pytest.fixture
def db():
    from app.core.tz import ahora_utc
    from app.database import Base
    from app.models.db import PlantillaGoldRecord

    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    banco = json.loads((RAIZ / "data" / "plantillas_hus_base.json").read_text(encoding="utf-8"))
    for i, p in enumerate(x for x in banco["plantillas"] if x["codigo_glosa"].startswith("SO")):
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


class TestP138LoRetiradoDelBanco:
    def test_la_so_g01_del_archivo_ya_no_lo_trae(self):
        banco = json.loads((RAIZ / "data" / "plantillas_hus_base.json").read_text(encoding="utf-8"))
        so_g01 = next(p for p in banco["plantillas"] if p["codigo_glosa"] == "SO-G01")
        assert "SC-1990" not in so_g01["argumento"]
        assert "DISTINTA A LA REVISADA" not in so_g01["argumento"]
        assert so_g01["argumento"].endswith("PAGO ÍNTEGRO DE LO FACTURADO.")

    def test_ni_la_so_g09_ni_la_so_g01_vieja_se_sirven(self, db):
        from app.core.tz import ahora_utc
        from app.models.db import PlantillaGoldRecord
        from app.services.few_shot_gold import obtener_ejemplos_gold

        vieja = (
            "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE PRESUNTA AUSENCIA DE SOPORTE EN HISTORIA "
            "CLÍNICA, DADO QUE LA HISTORIA CLÍNICA INTEGRAL DEL USUARIO FUE REMITIDA. EL SOPORTE "
            "ESPECÍFICO QUE ECHA DE MENOS LA AUDITORÍA SE ENCUENTRA EFECTIVAMENTE INCORPORADO EN "
            "LOS ARCHIVOS APORTADOS EN FOLIO/SECCIÓN DISTINTA A LA REVISADA. SE SUGIERE LA "
            "VERIFICACIÓN INTEGRAL DEL EXPEDIENTE (CSJ — SC-1990 DE 2024). SE SOLICITA EL "
            "LEVANTAMIENTO DE LA GLOSA Y EL PAGO ÍNTEGRO DE LO FACTURADO."
        )
        db.add(
            PlantillaGoldRecord(
                eps="GENERICO",
                codigo_glosa="SO-G01",
                tipo="PLANTILLA_HUS_BASE",
                titulo="la de la base del PC",
                argumento=vieja,
                usos=900,
                activa=1,
                creado_en=ahora_utc(),
            )
        )
        db.commit()
        glosa = "SO2101 - OBJECION GENERICA: NO SE ADJUNTA LA HISTORIA CLINICA - CARGA DE LA PRUEBA"
        servidas = [
            e["argumento"]
            for e in obtener_ejemplos_gold(db, "NUEVA EPS", "SO2101", texto_glosa=glosa)
        ]
        assert servidas, "las demás de su documento sí se sirven"
        assert not any("SC-1990" in a or "DISTINTA A LA REVISADA" in a for a in servidas)


class TestP128LaUbicacionSinBuscarEnY:
    def test_frena_la_forma_de_p117(self):
        from app.services.ubicacion_soportes import ubicaciones_sin_buscar

        texto = (
            "ESE HUS NO ACEPTA LA GLOSA CL0101. LA EPICRISIS OBRA EN EL ARCHIVO "
            "HEV_900006037_HUS568218.PDF, PÁGINA 2, DE LOS SOPORTES RADICADOS CON LA FACTURA. "
            "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        items = ubicaciones_sin_buscar(texto)
        assert len(items) == 1
        assert "HEV_900006037_HUS568218.PDF, PÁGINA 2" in items[0]["lugar"]

    @pytest.mark.parametrize(
        "texto",
        [
            "SEGÚN EL FOLIO 25 DE LA HISTORIA CLÍNICA, EL PACIENTE PERMANECIÓ HOSPITALIZADO.",
            "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA EPICRISIS.",
        ],
    )
    def test_un_folio_suelto_o_el_ofrecimiento_no(self, texto):
        from app.services.ubicacion_soportes import ubicaciones_sin_buscar

        assert ubicaciones_sin_buscar(texto) == []

    def test_el_aviso_dice_que_no_se_comprobo(self):
        from app.services.marcas_de_bloqueo import MARCAS_DE_BLOQUEO
        from app.services.ubicacion_soportes import aviso_de_ubicaciones

        aviso = aviso_de_ubicaciones(
            [{"frase": "LA EPICRISIS OBRA…", "lugar": "x"}], sin_buscar=True
        )
        assert "no lo comprobó" in aviso
        assert any(m in aviso for m, _ in MARCAS_DE_BLOQUEO)
