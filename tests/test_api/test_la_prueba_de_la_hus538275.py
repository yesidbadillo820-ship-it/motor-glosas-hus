"""HUS0000538275, AU0601 de $804.000 (Dispensario): la prueba de Yesid del 06-10-2026.

El mismo concepto corrido tres veces: defender (GL-4958), aceptar $80.000
(GL-4959) y aceptar el total (GL-4960). Salieron cuatro defectos del motor, no
de la IA:

1. **La aceptación nombraba otro servicio.** Decía «CORRESPONDIENTE AL SERVICIO
   FACTURADO CONSULTA DE (CUPS FMQ943)», y lo glosado era «DRENAJE DE SILICONA
   X 19 FR SIN CONECTOR-REF: 2230». La descripción salía de los soportes (una
   «CONSULTA DE CONTROL…» de la historia clínica), cortada en «CON». Además,
   FMQ943 no está en el catálogo de CUPS.
2. **La aceptación total salió «NO LISTO PARA RADICAR».** El motivo era
   «Responde a otra cosa: no contesta lo que la entidad objeta», y se había
   medido sobre la defensa que la IA redactó y que el motor reemplazó por el
   texto de aceptación. Desde el 28-09, una aceptación no se bloquea por eso.
3. **La aceptación parcial salió «VALIDADO».** Traía dos citas por revisar que
   no estaban en el papel. Además dice que los $724.000 no aceptados «SE
   SUSTENTA[N] EN LA ARGUMENTACIÓN TÉCNICA Y JURÍDICA QUE SE ANEXA», y esa
   argumentación no va.
4. **La defensa le atribuía al Código Civil una cita de la Ley 100.** Una red
   del motor cambiaba «EL ART. 177 DE LA LEY 100» por «EL RÉGIMEN TARIFARIO Y
   CONTRACTUAL APLICABLE (PACTA SUNT SERVANDA — ART. 1602 C.C. Y ART. 871
   C.CO.)» y dejaba detrás la cita textual del art. 177: «LAS ENTIDADES
   PROMOTORAS DE SALUD SON LAS ENTIDADES RESPONSABLES DE LA AFILIACIÓN…».

El texto de la glosa es el que la caja de conceptos armó para ese renglón. Los
soportes se reemplazan por una frase de historia clínica inventada: lo que
importa es que nombra otro servicio.
"""

from __future__ import annotations

import asyncio
import re
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.routers import analizar as router
from app.database import Base
from app.models.schemas import GlosaInput, GlosaResult
from app.services.glosa_service import _neutralizar_art_177_relleno
from app.utils.parsers_glosa import _descripcion_servicio, _detectar_servicio_desde_texto

GLOSA = (
    "AU0601 - El número de dispositivos médicos que vienen relacionados en la factura "
    "de venta en salud presenta diferencia con lo autorizado, sin la debida "
    "justificación - CUPS FMQ943 - DRENAJE DE SILICONA X 19 FR SIN CONECTOR-REF: 2230 "
    "- Valor objetado: $ 804.000 - DRENAJE DE SILICONA NO SIEMPRE ES OBLIGATORIO NI "
    "RUTINARIO EN CIRUGÍAS PRIMARIAS SIMPLES"
)
SOPORTES = "EVOLUCION. PACIENTE ASISTE A CONSULTA DE CONTROL POR CIRUGIA PLASTICA"
FACTURA = "HUS0000538275"
EPS = "DISPENSARIO MEDICO"


def _texto(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or "")).strip()


# ── 1. El servicio que se acepta es el que la entidad glosó ──────────────────


class TestElServicioAceptadoEsElGlosado:
    def test_nombra_el_drenaje_y_no_una_consulta(self):
        frase = _descripcion_servicio("AU0601", GLOSA, SOPORTES)
        assert frase == (
            "AL SERVICIO FACTURADO DRENAJE DE SILICONA X 19 FR SIN CONECTOR-REF: 2230 "
            "(CÓDIGO FMQ943)"
        )
        assert "CONSULTA" not in frase

    def test_los_soportes_no_ponen_el_servicio(self):
        """La historia clínica nombra muchos servicios: no se adivina cuál."""
        assert _detectar_servicio_desde_texto("TA0201 - valor objetado 85000", SOPORTES) is None

    def test_el_corte_es_por_palabra_entera(self):
        """«CONTROL» no se corta en «CON»."""
        detectado = _detectar_servicio_desde_texto("TA0201 - CONSULTA DE CONTROL 890302", "")
        assert detectado and detectado.startswith("CONSULTA DE CONTROL")

    def test_cups_solo_si_esta_en_el_catalogo(self):
        assert "(CÓDIGO FMQ943)" in _descripcion_servicio("AU0601", GLOSA, "")
        detectado = _detectar_servicio_desde_texto("SO0201 - 890201 CONSULTA DE URGENCIAS", "")
        assert detectado and "CUPS 890201" in detectado


# ── 2 y 3. El veredicto es el del papel que se entrega ───────────────────────


def _resultado_de_la_ia() -> GlosaResult:
    """Lo que dejaba la defensa de la IA antes de que se reemplazara."""
    return GlosaResult(
        tipo="RESPUESTA RE9901",
        resumen="defensa",
        dictamen="<p>ESE HUS NO ACEPTA LA GLOSA AU0601. DEFENSA DE LA IA.</p>",
        codigo_glosa="AU0601",
        valor_objetado="$ 804.000",
        paciente="P",
        mensaje_tiempo="",
        color_tiempo="",
        bloqueado_para_radicar=True,
        motivos_bloqueo=["Responde a otra cosa: no contesta lo que la entidad objeta"],
        verificacion_citas={"verificado": True, "total_citas": 39, "issues": []},
        correcciones=["OJO: la entidad objeta otra cosa. Contéstelo antes de radicar."],
        riesgo_ratificacion={"nivel": "ALTO"},
        confianza={"score": 0.69, "nivel": "medio"},
        auto_pilot={"accion": "INTERVENIR"},
    )


def _persistir(valor_aceptado: str) -> GlosaResult:
    motor = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=motor)
    db = sessionmaker(bind=motor, autoflush=False, autocommit=False)()
    data = GlosaInput(
        eps=EPS,
        etapa="INICIAL",
        tabla_excel=GLOSA,
        numero_factura=FACTURA,
        valor_aceptado=valor_aceptado,
    )
    usuario = SimpleNamespace(id=1, email="prueba@prueba.local", nombre="PRUEBA", rol="AUDITOR")
    try:
        return asyncio.run(
            router._persistir_y_responder(
                db,
                _resultado_de_la_ia(),
                EPS,
                "INICIAL",
                valor_aceptado,
                GLOSA,
                SOPORTES,
                FACTURA,
                None,
                data,
                usuario,
                "prueba-538275",
            )
        )
    finally:
        db.close()


class TestLaAceptacionTotal:
    """GL-4960: aceptó los $804.000 y salió «NO LISTO»."""

    @pytest.fixture(scope="class")
    def r(self):
        return _persistir("804000")

    def test_no_queda_bloqueada_por_la_defensa_que_se_boto(self, r):
        assert r.bloqueado_para_radicar is False
        assert r.motivos_bloqueo == []

    def test_las_citas_son_las_del_papel(self, r):
        assert r.verificacion_citas and r.verificacion_citas.get("total_citas") == 0

    def test_sin_los_recuadros_de_la_defensa(self, r):
        assert r.riesgo_ratificacion is None
        assert r.confianza is None
        assert r.auto_pilot is None
        assert not r.correcciones

    def test_el_papel_nombra_lo_glosado(self, r):
        texto = _texto(r.dictamen)
        assert "ESE HUS ACEPTA GLOSA TOTAL POR VALOR DE $804.000" in texto
        assert "DRENAJE DE SILICONA X 19 FR SIN CONECTOR-REF: 2230 (CÓDIGO FMQ943)" in texto
        assert "CONSULTA DE" not in texto


class TestLaAceptacionParcial:
    """GL-4959: aceptó $80.000 y salió «VALIDADO» prometiendo una argumentación
    que no trae. Desde la decisión de Yesid del 06-10 el servicio arma la
    parcial con su defensa (`test_la_parcial_lleva_su_defensa.py`); esto es lo
    que pasa cuando el papel llega sin ella, como el de aquí."""

    @pytest.fixture(scope="class")
    def r(self):
        return _persistir("80000")

    def test_queda_no_lista_con_el_motivo_verdadero(self, r):
        assert r.bloqueado_para_radicar is True
        assert r.motivos_bloqueo == [
            "Dice que la parte no aceptada ($724.000) se sustenta en una argumentación "
            "que se anexa, y esa argumentación no va en el escrito"
        ]

    def test_el_aviso_dice_que_hacer(self, r):
        """Uno solo, el de la parte no aceptada; el de la defensa ya no va."""
        assert len(r.correcciones) == 1
        assert r.correcciones[0].startswith("OJO:")
        assert "($724.000)" in r.correcciones[0]
        assert "antes de radicar" in r.correcciones[0]

    def test_las_citas_son_las_del_papel(self, r):
        assert r.verificacion_citas and r.verificacion_citas.get("total_citas") == 0


class TestLaDefensaNoSeToca:
    def test_sin_valor_aceptado_el_veredicto_sigue_siendo_el_de_la_ia(self):
        r = _persistir("0")
        assert r.bloqueado_para_radicar is True
        assert r.motivos_bloqueo == ["Responde a otra cosa: no contesta lo que la entidad objeta"]


# ── 4. La red del art. 177 no le atribuye la cita a otra norma ───────────────


def _parrafo(referencia: str) -> str:
    return (
        "<p>ADEMÁS, EL DECRETO 1795 DE 2000 REGULA EL SUBSISTEMA DE SALUD DE LAS FUERZAS "
        "MILITARES Y LA RESOLUCIÓN 2284/2023 DEL MINISTERIO DE SALUD ESTABLECE LAS CAUSALES "
        f"DE GLOSA DE MANERA TAXATIVA. POR ÚLTIMO, {referencia} DISPONE QUE «LAS ENTIDADES "
        "PROMOTORAS DE SALUD SON LAS ENTIDADES RESPONSABLES DE LA AFILIACIÓN…». EN ESE ORDEN "
        "DE IDEAS, SE SOLICITA RESPETUOSAMENTE EL LEVANTAMIENTO DE LA GLOSA AU0601.</p>"
    )


@pytest.mark.parametrize(
    "referencia",
    [
        "EL ARTÍCULO 177 DE LA LEY 100 DE 1993",
        "EL ART. 177 DE LA LEY 100/1993",
        "EL ARTICULO 177 LEY 100",
    ],
)
def test_la_oracion_con_la_cita_textual_se_va_entera(referencia):
    salida = _neutralizar_art_177_relleno(_parrafo(referencia), GLOSA, "AU0601")
    assert "ENTIDADES PROMOTORAS DE SALUD" not in salida
    assert "PACTA SUNT SERVANDA" not in salida
    assert "MANERA TAXATIVA. EN ESE ORDEN DE IDEAS" in salida


def test_sin_cita_textual_se_cambia_la_referencia_como_antes():
    entrada = (
        "<p>LA TARIFA SE RIGE POR EL MANUAL PACTADO, CONFORME AL ART. 177 DE LA LEY "
        "100/1993. SE SOLICITA EL LEVANTAMIENTO.</p>"
    )
    salida = _neutralizar_art_177_relleno(entrada, GLOSA, "AU0601")
    assert "PACTA SUNT SERVANDA" in salida
    assert "177" not in salida
