"""«Validar» (antes de radicar) cuenta los días de la ENTIDAD con la regla del motor (03-12-2026).

LO QUE PASABA. El botón «🛡️ Validar» de la página revisa el escrito antes de radicarlo. Uno
de sus avisos es «La glosa tiene N días hábiles (extemporánea) pero no se argumenta como
tal», y esos días también se le dicen a la IA que revisa. La ruta los sacaba de la columna
guardada `dias_restantes`: 20 menos ese número, o 25 si estaba en cero o por debajo.

Esa columna no siempre es lo que la ruta creía:
- una glosa importada guarda los días hasta el VENCE del libro. Con el VENCE ya pasado al
  importar (cero o negativo), la ruta decía «25 días hábiles (extemporánea)» de una glosa
  que la entidad formuló a los 7 días;
- una glosa analizada justo el día 20 guarda cero, y 20 días todavía es a tiempo;
- y de una extemporánea de verdad decía siempre «25», llegara a los 21 o a los 90.

Avisar «extemporánea» de una glosa que llegó a tiempo es invitar al gestor a alegar un
plazo que no se venció.

AHORA. Los días salen de `vencimiento_dinamico.dias_de_la_entidad`: lo que anotó la
recepción (`dias_radicacion_dgh`) o las dos fechas de la glosa, con la cuenta de «Analizar».
Sin el dato va 0, que para el validador es «no se sabe». Y, como en el revisor del dictamen,
no se le pide ese argumento a la glosa ratificada (MC-24), a la de una aseguradora o ARL ni
a la que el técnico marcó «NO APLICAR EXTEMPORANEIDAD» (MG-30).
"""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_utc
from app.database import Base, get_db
from app.models.db import GlosaRecord, UsuarioRecord
from app.services import vencimiento_dinamico as vd
from app.services.glosa_service import GlosaService

RADICADA = date(2026, 3, 2)  # lunes
ESCRITO = (
    "<p>" + ("La ESE HUS no acepta la glosa: el servicio se prestó y está soportado. " * 6) + "</p>"
)
AVISO = "días hábiles (extemporánea) pero no se argumenta como tal"


def a_los(dias: int) -> datetime:
    """El día en que se cumplen `dias` días hábiles desde RADICADA (con los festivos)."""
    dia = RADICADA
    for _ in range(400):
        if vd.dias_habiles_entre(RADICADA, dia) == dias:
            return datetime(dia.year, dia.month, dia.day, 10, 0)
        dia += timedelta(days=1)
    raise AssertionError(f"no hay un día a {dias} días hábiles")  # pragma: no cover


def el_dia(d: date) -> datetime:
    return datetime(d.year, d.month, d.day, 8, 0)


# ─── 1. La cuenta de la entidad ────────────────────────────────────────────


class TestLosDiasDeLaEntidad:
    def test_manda_lo_que_anoto_la_recepcion(self):
        g = SimpleNamespace(
            dias_radicacion_dgh=31,
            fecha_radicacion_factura=el_dia(RADICADA),
            fecha_recepcion=a_los(5),
        )
        assert vd.dias_de_la_entidad(g) == 31

    def test_sin_eso_se_cuentan_las_dos_fechas_como_en_analizar(self):
        g = SimpleNamespace(
            dias_radicacion_dgh=0,
            fecha_radicacion_factura=el_dia(RADICADA),
            fecha_recepcion=a_los(20),
        )
        assert vd.dias_de_la_entidad(g) == 20

    def test_el_documento_del_dgh_va_antes_que_la_recepcion(self):
        g = SimpleNamespace(
            dias_radicacion_dgh=None,
            fecha_radicacion_factura=el_dia(RADICADA),
            fecha_documento_dgh=a_los(9),
            fecha_recepcion=a_los(12),
        )
        assert vd.dias_de_la_entidad(g) == 9

    def test_sin_fechas_ni_anotacion_no_se_inventa(self):
        assert vd.dias_de_la_entidad(SimpleNamespace(dias_restantes=0)) is None
        solo_una = SimpleNamespace(fecha_recepcion=a_los(3), dias_restantes=4)
        assert vd.dias_de_la_entidad(solo_una) is None

    def test_el_numero_guardado_no_entra_en_esta_cuenta(self):
        """`dias_restantes` es otra cosa: no se usa ni como respaldo."""
        g = SimpleNamespace(dias_restantes=-5, dias_radicacion_dgh=0)
        assert vd.dias_de_la_entidad(g) is None

    def test_una_anotacion_que_no_es_numero_no_tumba_la_cuenta(self):
        g = SimpleNamespace(
            dias_radicacion_dgh="N/D",
            fecha_radicacion_factura=el_dia(RADICADA),
            fecha_recepcion=a_los(6),
        )
        assert vd.dias_de_la_entidad(g) == 6

    def test_la_radicacion_de_una_ratificada_no_mide_su_plazo(self):
        """MC-24: su recepción ya es la de la ratificación. Daría decenas de días."""
        g = SimpleNamespace(
            dias_radicacion_dgh=0,
            etapa_recepcion="RATIFICADA",
            fecha_radicacion_factura=el_dia(RADICADA),
            fecha_recepcion=a_los(36),
        )
        assert vd.dias_de_la_entidad(g) is None


# ─── 2. La ruta: qué días le pasa al validador ─────────────────────────────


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


class _ValidadorDePrueba:
    """En el lugar de GlosaService: anota lo que la ruta le pasa, sin llamar a la IA."""

    visto: dict = {}

    def __init__(self, **_):
        pass

    async def validar_pre_radicacion(self, **datos):
        type(self).visto = datos
        return {
            "puede_radicar": True,
            "score_calidad": 100,
            "hallazgos": [],
            "resumen": "Sin observaciones",
            "errores": 0,
            "warnings": 0,
        }


@pytest.fixture
def cliente(db, monkeypatch):
    from app.api.deps import get_usuario_actual
    from app.api.routers import glosas as ruta
    from app.main import app

    monkeypatch.setattr(ruta, "GlosaService", _ValidadorDePrueba)
    _ValidadorDePrueba.visto = {}
    usuario = UsuarioRecord(id=1, email="coordinacion@hus.com", rol="COORDINADOR", activo=1)
    app.dependency_overrides[get_db] = lambda: iter([db]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def glosa(db, **datos):
    base = dict(
        id=1,
        eps="NUEVA EPS",
        paciente="X",
        codigo_glosa="TA0201",
        factura="HUS0000000001",
        valor_objetado=1_000_000,
        etapa="RESPUESTA A GLOSA",
        estado="RESPONDIDA",
        dictamen=ESCRITO,
        creado_en=ahora_utc(),
        dias_restantes=0,
    )
    base.update(datos)
    g = GlosaRecord(**base)
    db.add(g)
    db.commit()
    return g


def dias_que_recibe_el_validador(cliente) -> int:
    r = cliente.post("/glosas/1/validar")
    assert r.status_code == 200, r.text
    return _ValidadorDePrueba.visto["dias_habiles"]


class TestLaRuta:
    def test_importada_con_el_vence_pasado_no_es_extemporanea(self, db, cliente):
        """Guardaba −5 (el VENCE del libro ya había pasado): la ruta decía 25 días."""
        glosa(db, dias_restantes=-5, dias_radicacion_dgh=7)
        assert dias_que_recibe_el_validador(cliente) == 7

    def test_importada_extemporanea_dice_sus_dias(self, db, cliente):
        """Guardaba 3 (faltaban 3 días para el VENCE): la ruta decía 17, «a tiempo»."""
        glosa(db, dias_restantes=3, dias_radicacion_dgh=31)
        assert dias_que_recibe_el_validador(cliente) == 31

    def test_analizada_justo_el_dia_20_esta_a_tiempo(self, db, cliente):
        """«Analizar» guarda 0 el día 20 y también después: la ruta decía 25."""
        glosa(
            db,
            dias_restantes=0,
            fecha_radicacion_factura=el_dia(RADICADA),
            fecha_recepcion=a_los(20),
        )
        assert dias_que_recibe_el_validador(cliente) == 20

    def test_analizada_extemporanea_dice_los_dias_de_verdad(self, db, cliente):
        glosa(
            db,
            dias_restantes=0,
            fecha_radicacion_factura=el_dia(RADICADA),
            fecha_recepcion=a_los(23),
        )
        assert dias_que_recibe_el_validador(cliente) == 23

    def test_sin_el_dato_no_se_afirma_nada(self, db, cliente):
        """Sin fechas ni anotación de la recepción: antes, «25 días (extemporánea)»."""
        glosa(db, dias_restantes=0)
        assert dias_que_recibe_el_validador(cliente) == 0

    @pytest.mark.parametrize(
        "datos",
        [
            {"etapa_recepcion": "RATIFICADA"},  # MC-24: su escrito es el de ratificada
            {"observacion_tecnico": "NO APLICAR EXTEMPORANEIDAD"},  # lo pidió el técnico
            {"eps": "POSITIVA COMPAÑIA DE SEGUROS"},  # MG-30: aseguradora
            {"eps": "SURA EPS", "tercero_nombre": "ARL SURA"},  # la ARL guardada como EPS
        ],
    )
    def test_a_quien_no_se_le_alega_no_se_le_pide_el_argumento(self, db, cliente, datos):
        glosa(db, dias_radicacion_dgh=40, **datos)
        assert dias_que_recibe_el_validador(cliente) == 0

    def test_sin_escrito_no_hay_que_validar(self, db, cliente):
        glosa(db, dictamen=None, dias_radicacion_dgh=40)
        assert cliente.post("/glosas/1/validar").status_code == 400


# ─── 3. El validador: el aviso y lo que se le dice a la IA ─────────────────


def _validar(dias: int, *, con_ia: bool = False, eps: str = "NUEVA EPS", escrito: str = ESCRITO):
    servicio = GlosaService(groq_api_key=None, anthropic_api_key=None, primary_ai="groq")
    preguntado = {}
    if con_ia:
        servicio.anthropic_key = "clave-de-prueba"

        async def ia_de_prueba(sistema, usuario, **_):
            preguntado["usuario"] = usuario
            return "PUEDE_RADICAR: SI\nCALIDAD: 90\nRESUMEN: Sólido\nHALLAZGOS:\n", "prueba"

        servicio._llamar_ia = ia_de_prueba
    resultado = asyncio.run(
        servicio.validar_pre_radicacion(
            dictamen_html=escrito,
            eps=eps,
            codigo_glosa="TA0201",
            valor_objetado=1_000_000,
            numero_factura="HUS0000000001",
            dias_habiles=dias,
        )
    )
    return resultado, preguntado.get("usuario", "")


class TestElValidador:
    def test_avisa_la_extemporanea_sin_argumentar_con_sus_dias(self):
        resultado, _ = _validar(31)
        avisos = [h["mensaje"] for h in resultado["hallazgos"] if AVISO in h["mensaje"]]
        assert avisos == ["La glosa tiene 31 " + AVISO]

    @pytest.mark.parametrize("dias", [0, 7, 20])
    def test_a_tiempo_o_sin_dato_no_avisa(self, dias):
        resultado, _ = _validar(dias)
        assert not [h for h in resultado["hallazgos"] if AVISO in h["mensaje"]]

    def test_si_el_escrito_ya_lo_argumenta_no_avisa(self):
        resultado, _ = _validar(31, escrito=ESCRITO + "<p>La glosa es extemporánea.</p>")
        assert not [h for h in resultado["hallazgos"] if AVISO in h["mensaje"]]

    def test_a_la_ia_se_le_dice_de_quien_son_los_dias(self):
        _, pregunta = _validar(31, con_ia=True)
        assert (
            "Días hábiles que tardó la entidad en glosar: 31 (más de 20 es extemporánea)"
            in pregunta
        )

    def test_sin_el_dato_la_ia_no_recibe_un_cero(self):
        _, pregunta = _validar(0, con_ia=True)
        assert "Días hábiles que tardó la entidad en glosar: sin dato" in pregunta
        assert "Días hábiles: 0" not in pregunta and "glosar: 0" not in pregunta
