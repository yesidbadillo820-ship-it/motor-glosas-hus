"""El aviso «NO SE IDENTIFICÓ LA ENTIDAD PAGADORA» se vuelve a mirar cuando el escrito es
de una persona (17-12-2026, HUS0000582761 del Dispensario, glosa #10113).

«Analizar todos» mandó el CL0101, el primer concepto, sin la entidad: el desplegable
todavía no tenía la lista. Eso se arregló en la página el 16-12
(`tests/test_frontend/test_la_entidad_espera_la_lista.py`). El análisis dejó al final del
dictamen, como párrafo suelto y por fuera del escrito, «⚠ REVISAR ANTES DE RADICAR: NO SE
IDENTIFICÓ LA ENTIDAD PAGADORA». Se le pegó el escrito de la médica con
`tools/pegar_escritos_en_el_motor.py`, y el 17-12 la prueba sin cambios seguía diciendo:

    CL0101 … NO LISTO → NO LISTO (ya estaba así) · No se sabe a qué entidad se le responde

El escrito ya era el de la médica y la factura sí dice cuál es la entidad: para quitar el
aviso había que volver a analizar, con la IA. Ahora el aviso se vuelve a mirar. Sale si el
escrito es de una persona y la entidad se sabe (la de la glosa o, si quedó «OTRA / SIN
DEFINIR», la de su factura). Con un escrito de la IA se queda.

Factura inventada: ninguna cifra, nombre ni texto es de un paciente.
"""

from __future__ import annotations

import asyncio
import importlib
import json
import sys
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.routers import analizar as router_analizar
from app.database import Base
from app.models.db import ConceptoGlosaRecord, GlosaRecord
from app.models.schemas import GlosaInput, GlosaResult
from app.services import escrito_cambiado as ec
from app.services import respuesta_del_concepto as rdc
from app.services import veredicto_guardado as vg
from app.services.catalogo_eps import es_una_entidad
from app.services.escrito_del_dictamen import escrito_del_dictamen

RAIZ = Path(__file__).resolve().parents[2]
if str(RAIZ / "tools") not in sys.path:
    sys.path.insert(0, str(RAIZ / "tools"))
herramienta = importlib.import_module("pegar_escritos_en_el_motor")

FACTURA = "HUS0000990761"
DISPENSARIO = "DISPENSARIO MEDICO BUCARAMANGA"
SIN_DEFINIR = "OTRA / SIN DEFINIR"
USUARIO = SimpleNamespace(id=7, email="gestor@prueba.local", nombre="GESTOR", rol="AUDITOR")
MOTIVO = "No se sabe a qué entidad se le responde"

# Como lo deja el análisis: un párrafo suelto, sin etiquetas, al final del dictamen.
AVISO_DEL_ANALISIS = (
    "\n\n⚠ REVISAR ANTES DE RADICAR: NO SE IDENTIFICÓ LA ENTIDAD PAGADORA (quedó como "
    "«OTRA / SIN DEFINIR»). Sin saber quién es, no se puede afirmar qué contrato rige ni "
    "qué tarifa se pactó: confirme la entidad antes de radicar."
)
ESCRITO_IA = (
    "ESE HUS NO ACEPTA LA GLOSA CL0101 INTERPUESTA POR LA ENTIDAD RESPONSABLE DE PAGO A LA "
    "INTERNACION EN LA UNIDAD DE CUIDADO INTENSIVO. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
ESCRITO_DE_LA_MEDICA = (
    "ESE HUS NO ACEPTA LA GLOSA CL0101 A LA INTERNACION EN LA UNIDAD DE CUIDADO INTENSIVO. LA "
    "INTERNACION ESTUVO JUSTIFICADA POR LA CONDICION DEL PACIENTE AL INGRESO, Y SE SOLICITA EL "
    "LEVANTAMIENTO DE LA GLOSA."
)


def _dictamen(escrito: str, cola: str = "") -> str:
    """Con el <div> del escrito y la nota del final, como los arma el análisis."""
    return (
        '<div class="dictamen"><b>ARGUMENTACIÓN JURÍDICA</b>'
        '<div style="font-size:12px;line-height:1.9;color:#334155;white-space:pre-wrap;">'
        f"{escrito}</div></div>"
        '\n        <div style="margin-top:15px;padding:12px;background:#fef2f2;">'
        "<b>Nota:</b> Generado con asistencia de IA. Verificar antes de radicar ante la EPS."
        "</div>" + cola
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


def _libro(db, entidad: str = DISPENSARIO) -> GlosaRecord:
    g = GlosaRecord(
        eps=entidad,
        tercero_nombre=entidad,
        factura=FACTURA,
        numero_radicado="199761",
        codigo_glosa="CL0101",
        valor_objetado=1200000.0,
        etapa="INICIAL",
        estado="RADICADA",
        workflow_state="RADICADA",
        fecha_recepcion=datetime(2026, 12, 10),
    )
    db.add(g)
    db.commit()
    db.add(
        ConceptoGlosaRecord(
            glosa_id=g.id,
            factura=FACTURA,
            codigo_glosa="CL0101",
            nombre_glosa="Pertinencia",
            cups_codigo="S12101",
            cups_descripcion="INTERNACION EN UNIDAD DE CUIDADO INTENSIVO ADULTOS",
            valor_objetado=1200000.0,
            observacion_eps="NO SE JUSTIFICA LA INTERNACION EN CUIDADO INTENSIVO",
        )
    )
    db.commit()
    return g


def _analizado_sin_entidad(db, libro: GlosaRecord) -> GlosaRecord:
    """El CL0101 por el camino de guardado de verdad, con la entidad que mandó la página
    aquel día: «OTRA / SIN DEFINIR». El dictamen trae el aviso del análisis."""
    concepto = db.query(ConceptoGlosaRecord).filter_by(glosa_id=libro.id).one()
    resultado = GlosaResult(
        tipo="RESPUESTA RE9901",
        resumen="defensa",
        dictamen=_dictamen(ESCRITO_IA, AVISO_DEL_ANALISIS),
        codigo_glosa="CL0101",
        valor_objetado="$ 1.200.000",
        paciente="",
        mensaje_tiempo="",
        color_tiempo="",
        verificacion_citas={"verificado": True, "total_citas": 0, "issues": []},
    )
    texto = "CL0101 - Pertinencia - Valor objetado: $ 1.200.000 - NO SE JUSTIFICA LA INTERNACION"
    data = GlosaInput(
        eps=SIN_DEFINIR, etapa="INICIAL", tabla_excel=texto, numero_factura=FACTURA,
        valor_aceptado="0",
    )  # fmt: skip
    r = asyncio.run(
        router_analizar._persistir_y_responder(
            db, resultado, SIN_DEFINIR, "INICIAL", "0", texto, "", FACTURA, None, data, USUARIO,
            "prueba-entidad", concepto_id=str(concepto.id),
        )
    )  # fmt: skip
    g = db.get(GlosaRecord, r.glosa_id)
    # Como quedó en el PC: NO LISTO, con el motivo del aviso.
    g.veredicto_radicar = vg.NO_LISTO
    g.veredicto_motivos = json.dumps([MOTIVO], ensure_ascii=False)
    db.commit()
    return g


def _datos(texto: str = ESCRITO_DE_LA_MEDICA) -> dict:
    return {
        "factura": FACTURA,
        "glosa": None,
        "escritos": [{"codigo": "CL0101", "texto": texto, "observacion": ""}],
    }


def _la_respuesta(db, libro) -> GlosaRecord:
    concepto = db.query(ConceptoGlosaRecord).filter_by(glosa_id=libro.id).one()
    g = rdc.copias_de(db, [concepto])[concepto.id]
    db.refresh(g)
    return g


@pytest.fixture()
def caso(db):
    libro = _libro(db)
    return SimpleNamespace(libro=libro, respuesta=_analizado_sin_entidad(db, libro))


class TestElCasoDeLa582761:
    def test_el_analisis_quedo_sin_entidad_y_frenado(self, db, caso):
        assert not es_una_entidad(caso.respuesta.eps), caso.respuesta.eps
        assert ec.MARCA_ENTIDAD_SIN_IDENTIFICAR in caso.respuesta.dictamen
        assert caso.respuesta.veredicto_radicar == vg.NO_LISTO

    def test_la_entidad_sale_de_la_factura(self, db, caso):
        assert ec.entidad_de_la_glosa(caso.respuesta) == DISPENSARIO

    def test_el_ensayo_dice_que_queda_listo_y_por_que(self, db, caso):
        resultados, _ = herramienta.pegar(db, _datos(), aplicar=False)
        (r,) = resultados
        assert (r.que_hace, r.antes, r.despues) == ("pega", "NO LISTO", "LISTO"), r
        assert DISPENSARIO in r.nota and "no se identificó la entidad" in r.nota
        # El ensayo no guarda nada.
        assert ec.MARCA_ENTIDAD_SIN_IDENTIFICAR in _la_respuesta(db, caso.libro).dictamen

    def test_aplicar_lo_deja_listo_y_sin_el_aviso(self, db, caso):
        resultados, _ = herramienta.pegar(db, _datos(), aplicar=True)
        assert resultados[0].despues == "LISTO"
        g = _la_respuesta(db, caso.libro)
        assert ec.MARCA_ENTIDAD_SIN_IDENTIFICAR not in g.dictamen
        assert escrito_del_dictamen(g.dictamen).strip() == ESCRITO_DE_LA_MEDICA
        assert g.veredicto_radicar == vg.LISTO
        assert g.veredicto_origen == ec.ORIGEN_A_MANO
        # La nota del final del dictamen se queda: solo salió el aviso de la entidad.
        assert "Generado con asistencia de IA" in g.dictamen

    def test_el_escrito_que_ya_estaba_pegado_tambien(self, db, caso):
        """Lo del 17-12: el escrito de la médica ya estaba (lo pegó la herramienta el
        16-12) y seguía NO LISTO con el aviso. La prueba decía «ya estaba así»."""
        g = caso.respuesta
        g.dictamen = _dictamen(ESCRITO_DE_LA_MEDICA, AVISO_DEL_ANALISIS)
        g.veredicto_radicar = vg.NO_LISTO
        g.veredicto_origen = ec.ORIGEN_A_MANO
        db.commit()
        (r,), _ = herramienta.pegar(db, _datos(), aplicar=False)
        assert (r.que_hace, r.antes, r.despues) == ("revisa", "NO LISTO", "LISTO"), r
        (r,), _ = herramienta.pegar(db, _datos(), aplicar=True)
        assert r.despues == "LISTO"
        g = _la_respuesta(db, caso.libro)
        assert ec.MARCA_ENTIDAD_SIN_IDENTIFICAR not in g.dictamen
        assert g.veredicto_radicar == vg.LISTO
        # Y la segunda vez ya no hay nada que hacer.
        (r,), _ = herramienta.pegar(db, _datos(), aplicar=True)
        assert r.que_hace == "nada"

    def test_el_aviso_era_lo_unico_que_lo_frenaba(self, db, caso):
        """Con el escrito de la médica, lo único que lo dejaba NO LISTO era el aviso:
        revisado como si fuera de la IA, sale ese motivo y ningún otro."""
        nuevo = _dictamen(ESCRITO_DE_LA_MEDICA, AVISO_DEL_ANALISIS)
        g = caso.respuesta
        revision = ec.revisar(g, nuevo, dictamen_anterior=g.dictamen, de_una_persona=False)
        assert revision.motivos == [MOTIVO], revision.motivos


class TestCuandoElAvisoSeQueda:
    def test_con_el_escrito_de_la_ia(self, db, caso):
        """La recalificación antes de enviar (`frenos_de_hoy`) no dice quién escribió: se
        mira la glosa. El escrito es el que la IA escribió sin saber la entidad."""
        g = caso.respuesta
        assert g.veredicto_origen != ec.ORIGEN_A_MANO
        revision = ec.revisar(g, g.dictamen, dictamen_anterior=g.dictamen)
        assert MOTIVO in revision.motivos
        assert ec.MARCA_ENTIDAD_SIN_IDENTIFICAR in revision.dictamen
        assert revision.notas == []

    def test_refinar_no_lo_quita(self, db, caso):
        """«Refinar» lo escribe la IA, aunque el escrito de antes fuera de una persona."""
        g = caso.respuesta
        g.veredicto_origen = ec.ORIGEN_A_MANO
        db.commit()
        nuevo = _dictamen(ESCRITO_DE_LA_MEDICA, AVISO_DEL_ANALISIS)
        revision = ec.revisar(g, nuevo, dictamen_anterior=g.dictamen, de_una_persona=False)
        assert MOTIVO in revision.motivos

    def test_si_la_factura_tampoco_sabe_la_entidad(self, db):
        libro = _libro(db, entidad=SIN_DEFINIR)
        _analizado_sin_entidad(db, libro)
        (r,), _ = herramienta.pegar(db, _datos(), aplicar=False)
        assert r.despues == "NO LISTO"
        assert MOTIVO in r.motivos
        assert r.nota == ""


class TestLaEntidad:
    def test_la_de_la_glosa_manda(self, db, caso):
        caso.respuesta.eps = "OTRA ENTIDAD DE PRUEBA S.A.S."
        db.commit()
        assert ec.entidad_de_la_glosa(caso.respuesta) == "OTRA ENTIDAD DE PRUEBA S.A.S."

    def test_lo_que_no_es_un_renglon_de_la_base(self):
        vista = SimpleNamespace(eps=SIN_DEFINIR, responde_concepto_id=5)
        assert ec.entidad_de_la_glosa(vista) == ""
        assert ec.entidad_de_la_glosa(SimpleNamespace(eps=DISPENSARIO)) == DISPENSARIO

    @pytest.mark.parametrize(
        "nombre",
        ["", None, "OTRA", "SIN DEFINIR", "otra / sin definir", "OTRA/SIN DEFINIR",
         "ENTIDAD PAGADORA SIN IDENTIFICAR"],
    )  # fmt: skip
    def test_lo_que_no_es_una_entidad(self, nombre):
        assert not es_una_entidad(nombre)

    @pytest.mark.parametrize("nombre", [DISPENSARIO, "FAMISANAR EPS", "NUEVA EPS"])
    def test_lo_que_si(self, nombre):
        assert es_una_entidad(nombre)


class TestSoloSaleEseAviso:
    def test_el_parrafo_suelto_sale_y_lo_demas_queda(self):
        otro = "\n\n⛔ NO RADICAR TODAVÍA: falta un soporte de la causal en el expediente."
        antes = _dictamen(ESCRITO_DE_LA_MEDICA, AVISO_DEL_ANALISIS + otro)
        despues = ec.sin_el_aviso_de_la_entidad(antes)
        assert ec.MARCA_ENTIDAD_SIN_IDENTIFICAR not in despues
        assert "⛔ NO RADICAR TODAVÍA" in despues
        assert despues == _dictamen(ESCRITO_DE_LA_MEDICA, otro)

    def test_en_un_recuadro_tambien(self):
        recuadro = (
            '<div class="aviso-no-radicar" style="display:block;">⚠ REVISAR ANTES DE '
            "RADICAR: NO SE IDENTIFICÓ LA ENTIDAD PAGADORA (quedó como «OTRA / SIN "
            "DEFINIR»).</div>"
        )
        despues = ec.sin_el_aviso_de_la_entidad(_dictamen(ESCRITO_DE_LA_MEDICA, recuadro))
        assert despues == _dictamen(ESCRITO_DE_LA_MEDICA)

    def test_el_escrito_que_lo_nombra_no_se_toca(self):
        """Si el escrito mismo dice la frase, se queda: solo sale el aviso del motor."""
        escrito = ESCRITO_DE_LA_MEDICA + " NO SE IDENTIFICÓ LA ENTIDAD PAGADORA EN EL SOPORTE."
        antes = _dictamen(escrito)
        assert ec.sin_el_aviso_de_la_entidad(antes) == antes


class TestConElDictamenQueArmaElAnalisis:
    """El aviso, tal como lo deja el análisis de verdad (con una IA de prueba), sale con
    `sin_el_aviso_de_la_entidad` y lo demás del dictamen se queda."""

    def test_sale_el_aviso_y_queda_el_escrito(self, monkeypatch):
        import app.services.dictamen_directo as dd
        import app.services.few_shot_gold as fsg
        import app.services.glosa_service as gs

        for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
            monkeypatch.delenv(v, raising=False)
        monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
        monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
        monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)

        async def ia_de_prueba(self, system, user, eps="", codigo="", **k):
            return f"<paciente>N/A</paciente><argumento>{ESCRITO_IA}</argumento>", "prueba"

        monkeypatch.setattr(gs.GlosaService, "_llamar_ia", ia_de_prueba)
        data = GlosaInput(
            eps=SIN_DEFINIR,
            etapa="RESPUESTA A GLOSA",
            tabla_excel="CL0101 NO SE JUSTIFICA LA INTERNACION. VALOR OBJETADO $ 1.200.000",
            valor_aceptado="0",
            numero_factura=FACTURA,
        )
        resultado = asyncio.run(gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={}))
        dictamen = resultado.dictamen or ""
        assert ec.MARCA_ENTIDAD_SIN_IDENTIFICAR in dictamen
        limpio = ec.sin_el_aviso_de_la_entidad(dictamen)
        assert ec.MARCA_ENTIDAD_SIN_IDENTIFICAR not in limpio
        assert escrito_del_dictamen(limpio) == escrito_del_dictamen(dictamen)
        # Solo salió ese párrafo.
        assert len(dictamen) - len(limpio) < 400
