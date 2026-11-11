"""Tests para app.services.dictamen_stale.

La detección por texto del dictamen es la pieza clave: dictámenes generados
antes de cargar contratos/tarifarios no tienen `dictamen_generado_en` y se
quedarían silenciosamente obsoletos sin esta detección.
"""

from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

# El módulo importa lazy de sqlalchemy/app.models.db; saltamos los tests que
# requieren BD real cuando sqlalchemy no está instalado.
sqlalchemy = pytest.importorskip("sqlalchemy")  # noqa: F841

from app.services.dictamen_stale import (  # noqa: E402
    _matchea_eps,
    _texto_dictamen_normalizado,
    _tokens_significativos,
    motivo_stale,
)


class _StubQuery:
    """Stub mínimo para emular .filter().limit().all() y .filter().filter().limit().all()."""

    def __init__(self, resultado):
        self._res = resultado

    def filter(self, *_a, **_kw):
        return self

    def limit(self, _n):
        return self

    def all(self):
        return self._res


class _StubDB:
    def __init__(self, tarifas):
        self._tarifas = tarifas

    def query(self, _model):
        return _StubQuery(self._tarifas)


def _glosa(
    dictamen: str,
    eps: str = "DISPENSARIO MEDICO BUCARAMANGA",
    generado: datetime | None = None,
    codigo_respuesta: str = "",
    codigo_glosa: str = "",
    etapa: str = "",
    dias_radicacion_dgh: int = 0,
) -> SimpleNamespace:
    return SimpleNamespace(
        id=1,
        eps=eps,
        dictamen=dictamen,
        dictamen_generado_en=generado,
        codigo_respuesta=codigo_respuesta,
        codigo_glosa=codigo_glosa,
        etapa=etapa,
        dias_radicacion_dgh=dias_radicacion_dgh,
    )


def _tarifa(eps: str, creado_en: datetime | None = None):
    return SimpleNamespace(
        eps=eps,
        activa=1,
        creado_en=creado_en or datetime(2026, 4, 28, tzinfo=timezone.utc),
    )


class TestTextoNormalizado:
    def test_quita_html(self):
        assert "PUNCION" in _texto_dictamen_normalizado("<p>Punción</p>")

    def test_colapsa_espacios(self):
        assert _texto_dictamen_normalizado("  hola\n  mundo  ") == "HOLA MUNDO"


class TestDetectaPorTexto:
    """Caso real: glosa #2511 / #2513 con dictamen viejo que dice 'no existe
    contrato' aunque el DMBUG ya está cargado."""

    def test_no_existe_contrato_con_tarifa_existente_es_stale(self):
        glosa = _glosa(
            "ESE HUS NO ACEPTA. NO EXISTE CONTRATO PACTADO ENTRE LAS PARTES.",
            generado=None,  # legado, sin timestamp
        )
        db = _StubDB([_tarifa("DISPENSARIO MEDICO DMBUG")])
        msg = motivo_stale(glosa, db)
        assert msg is not None
        assert "no" in msg.lower() and "contrato" in msg.lower()

    def test_no_existe_contrato_sin_tarifas_no_es_stale(self):
        # Si la EPS realmente no tiene contrato cargado, el dictamen es válido.
        glosa = _glosa("NO EXISTE CONTRATO PACTADO ENTRE LAS PARTES.")
        db = _StubDB([])  # sin tarifas
        assert motivo_stale(glosa, db) is None

    def test_dictamen_correcto_no_es_stale(self):
        glosa = _glosa("ESE HUS DEFIENDE CONFORME A LA TARIFA PACTADA EN EL CONTRATO.")
        db = _StubDB([_tarifa("DISPENSARIO MEDICO")])
        assert motivo_stale(glosa, db) is None

    def test_dictamen_vacio_no_es_stale(self):
        glosa = _glosa("", generado=datetime(2020, 1, 1, tzinfo=timezone.utc))
        db = _StubDB([_tarifa("DISPENSARIO MEDICO")])
        assert motivo_stale(glosa, db) is None

    def test_eps_distinta_no_dispara_stale(self):
        glosa = _glosa(
            "NO EXISTE CONTRATO PACTADO.",
            eps="FAMISANAR EPS",
        )
        # Hay tarifa pero para otra EPS
        db = _StubDB([_tarifa("DISPENSARIO MEDICO")])
        assert motivo_stale(glosa, db) is None


class TestMatcheaEps:
    """Matching permisivo por tokens — caso real DMBUG vs nombre del plan EPS."""

    def test_dispensario_bucaramanga_matchea_dmbug(self):
        # Glosa trae el plan EPS oficial; tarifa cargada con nombre comercial.
        assert _matchea_eps(
            "U220311 - DIRECCION DE SANIDAD EJERCITO - DISPENSARIO MEDICO BUCARAMANG",
            "DISPENSARIO MEDICO DMBUG",
        )

    def test_fomag_matchea_fondo_magisterio(self):
        assert _matchea_eps("FOMAG", "FOMAG")
        assert _matchea_eps("FONDO PRESTACIONES MAGISTERIO FOMAG", "FOMAG MAGISTERIO")

    def test_eps_completamente_distintas_no_matchean(self):
        assert not _matchea_eps("FAMISANAR EPS", "SANITAS EPS")
        assert not _matchea_eps("NUEVA EPS", "COMPENSAR")

    def test_token_unico_no_basta(self):
        # Solo "EPS" en común no debería contar (es stopword)
        assert not _matchea_eps("FAMISANAR EPS", "OTRA COSA EPS")

    def test_sigla_unica_matchea_si_aparece_en_el_otro(self):
        # Tarifa cargada con un solo token significativo (sigla DMBUG)
        # matchea contra eps que contenga esa sigla en cualquier parte
        assert _matchea_eps("DISPENSARIO MEDICO DMBUG BUCARAMANGA", "DMBUG")
        assert _matchea_eps("FOMAG MAGISTERIO", "FOMAG")

    def test_tokens_significativos_filtra_stopwords(self):
        toks = _tokens_significativos("DIRECCION DE SANIDAD EJERCITO")
        assert "EJERCITO" in toks
        assert "DIRECCION" not in toks  # stopword


class TestTextoCanonicoMecanico:
    """Caso glosa #2484: extemporánea con texto LLM-suavizado en lugar
    del texto fijo canónico HUS. Detección debe forzar regeneración."""

    def test_extemporanea_con_texto_no_canonico_es_stale(self):
        glosa = _glosa(
            dictamen=(
                "ESE HUS RESPETUOSAMENTE NO ACEPTA LA GLOSA POR CONSIDERARLA "
                "EXTEMPORÁNEA. CONFORME AL MARCO CONTRACTUAL VIGENTE..."
            ),
            dias_radicacion_dgh=21,
        )
        db = _StubDB([])
        msg = motivo_stale(glosa, db)
        assert msg is not None
        assert "extemporánea" in msg.lower() or "extemporanea" in msg.lower()

    def test_extemporanea_con_texto_canonico_no_es_stale(self):
        glosa = _glosa(
            dictamen=(
                "ESE HUS NO ACEPTA GLOSA EXTEMPORANEA. AL HABERSE SUPERADO "
                "EL PLAZO LEGAL DE 20 DIAS HABILES..."
            ),
            dias_radicacion_dgh=21,
        )
        db = _StubDB([])
        assert motivo_stale(glosa, db) is None

    def test_ratificada_con_texto_no_canonico_es_stale(self):
        glosa = _glosa(
            dictamen=(
                "ESE HUS NO ACEPTA LA RATIFICACIÓN DE LA GLOSA Y MANTIENE "
                "LA RESPUESTA DADA EN EL TRÁMITE..."
            ),
            etapa="RESPUESTA A RATIFICACION",
        )
        db = _StubDB([])
        msg = motivo_stale(glosa, db)
        assert msg is not None
        assert "ratificac" in msg.lower()

    def test_ratificada_con_texto_canonico_no_es_stale(self):
        glosa = _glosa(
            dictamen=(
                "ESE HUS NO ACEPTA GLOSA RATIFICADA; SE MANTIENE LA "
                "RESPUESTA DADA EN TRAMITE DE LA GLOSA INICIAL..."
            ),
            etapa="RATIFICACION",
        )
        db = _StubDB([])
        assert motivo_stale(glosa, db) is None

    def test_dentro_de_terminos_no_aplica_check(self):
        # Glosa NO extemporánea (<20 días) no debe forzar texto canónico.
        glosa = _glosa(
            dictamen="ARGUMENTO DEFENSIVO TÉCNICO ESTÁNDAR.",
            dias_radicacion_dgh=10,
        )
        db = _StubDB([])
        assert motivo_stale(glosa, db) is None


class TestReIncorrecto:
    """Caso real: glosas TA con RE9602 cuando hay contrato pactado.
    El código correcto sería RE9901 (defensa con subsanación contractual)."""

    def test_RE9602_con_contrato_es_stale(self):
        glosa = _glosa(
            "ESE HUS DEFIENDE LA TARIFA FACTURADA EN $100.000.",
            codigo_respuesta="RE9602",
            codigo_glosa="TA0201",
        )
        db = _StubDB([_tarifa("DISPENSARIO MEDICO DMBUG")])
        msg = motivo_stale(glosa, db)
        assert msg is not None
        assert "RE9602" in msg
        assert "RE9901" in msg

    def test_RE9602_sin_contrato_no_es_stale(self):
        # Sin contrato pactado, RE9602 es correcto.
        glosa = _glosa(
            "ESE HUS DEFIENDE.",
            codigo_respuesta="RE9602",
            codigo_glosa="TA0201",
        )
        db = _StubDB([])
        assert motivo_stale(glosa, db) is None

    def test_RE9602_glosa_no_TA_no_aplica(self):
        # El check de RE9602 incorrecto solo aplica para TA*. Otros tipos
        # pueden usar RE9602 legítimamente.
        glosa = _glosa(
            "ESE HUS DEFIENDE.",
            codigo_respuesta="RE9602",
            codigo_glosa="FA0203",
        )
        db = _StubDB([_tarifa("DISPENSARIO MEDICO")])
        assert motivo_stale(glosa, db) is None

    def test_RE9901_no_dispara_stale(self):
        # RE9901 es correcto cuando hay contrato, no debe marcarse stale.
        glosa = _glosa(
            "ESE HUS DEFIENDE CON CONTRATO PACTADO.",
            codigo_respuesta="RE9901",
            codigo_glosa="TA0201",
        )
        db = _StubDB([_tarifa("DISPENSARIO MEDICO")])
        assert motivo_stale(glosa, db) is None


class TestTerceroNombre:
    def test_match_via_tercero_cuando_eps_oficial_no_matchea(self):
        # eps oficial muy formal, tarifa cargada con el tercero comercial
        glosa = _glosa(
            "ESE HUS NO ACEPTA. NO EXISTE CONTRATO PACTADO ENTRE LAS PARTES.",
            eps="U220311 - DIRECCION DE SANIDAD EJERCITO",
        )
        # Ningún token significativo común con la tarifa
        # pero el tercero_nombre sí matchea
        glosa.tercero_nombre = "DISPENSARIO MEDICO BUCARAMANGA"
        db = _StubDB([_tarifa("DISPENSARIO MEDICO DMBUG")])
        assert motivo_stale(glosa, db) is not None


class TestPorFecha:
    """El candado por fecha: tarifas de la entidad cargadas después del escrito.

    11-11-2026 (P-194). Desde ese día el contestado automático también anota la
    fecha del escrito, así que este candado alcanza a muchas más glosas. Antes
    de eso se le quitó un falso aviso: un texto fijo (extemporánea o ratificada)
    no cita ninguna tarifa, y cargar un tarifario no lo desactualiza. Sin esta
    salvedad, cada cargue de tarifas habría frenado la radicación de todas las
    extemporáneas y ratificadas de esa entidad."""

    ANTES = datetime(2026, 4, 1, tzinfo=timezone.utc)

    def test_tarifas_cargadas_despues_del_escrito_lo_dejan_desactualizado(self):
        glosa = _glosa(
            dictamen="ESE HUS NO ACEPTA LA GLOSA: LA TARIFA COBRADA ES LA PACTADA.",
            generado=self.ANTES,
            codigo_glosa="TA0201",
        )
        msg = motivo_stale(glosa, _StubDB([_tarifa("DISPENSARIO MEDICO BUCARAMANGA")]))
        assert msg is not None and "tarifas nuevas cargadas el 28/04/2026" in msg

    def test_sin_tarifas_nuevas_el_escrito_sigue_vigente(self):
        glosa = _glosa(
            dictamen="ESE HUS NO ACEPTA LA GLOSA: LA TARIFA COBRADA ES LA PACTADA.",
            generado=self.ANTES,
            codigo_glosa="TA0201",
        )
        assert motivo_stale(glosa, _StubDB([])) is None

    def test_tarifas_de_otra_entidad_no_lo_tocan(self):
        glosa = _glosa(
            dictamen="ESE HUS NO ACEPTA LA GLOSA: LA TARIFA COBRADA ES LA PACTADA.",
            generado=self.ANTES,
        )
        assert motivo_stale(glosa, _StubDB([_tarifa("OTRA ENTIDAD DISTINTA")])) is None

    def test_sin_fecha_no_se_revisa_por_fecha(self):
        glosa = _glosa(
            dictamen="ESE HUS NO ACEPTA LA GLOSA: LA TARIFA COBRADA ES LA PACTADA.",
            generado=None,
        )
        assert motivo_stale(glosa, _StubDB([_tarifa("DISPENSARIO MEDICO BUCARAMANGA")])) is None

    def test_el_texto_fijo_de_una_extemporanea_no_se_desactualiza_por_tarifas(self):
        glosa = _glosa(
            dictamen=(
                "ESE HUS NO ACEPTA GLOSA EXTEMPORÁNEA. AL HABERSE SUPERADO EL "
                "PLAZO LEGAL DE 20 DÍAS HÁBILES, OPERA LA ACEPTACIÓN TÁCITA."
            ),
            generado=self.ANTES,
            dias_radicacion_dgh=27,
        )
        assert motivo_stale(glosa, _StubDB([_tarifa("DISPENSARIO MEDICO BUCARAMANGA")])) is None

    def test_el_texto_fijo_de_una_ratificada_no_se_desactualiza_por_tarifas(self):
        glosa = _glosa(
            dictamen=(
                "ESE HUS NO ACEPTA GLOSA RATIFICADA; SE MANTIENE LA RESPUESTA "
                "DADA EN TRÁMITE DE LA GLOSA INICIAL."
            ),
            generado=self.ANTES,
            etapa="RATIFICACION",
        )
        assert motivo_stale(glosa, _StubDB([_tarifa("DISPENSARIO MEDICO BUCARAMANGA")])) is None

    def test_el_texto_fijo_que_niega_el_contrato_si_se_revisa(self):
        # La salvedad es solo para el candado por fecha. Si el escrito dice que
        # no hay contrato y sí lo hay, sigue avisando (regla del texto).
        glosa = _glosa(
            dictamen=(
                "ESE HUS NO ACEPTA GLOSA EXTEMPORÁNEA. ADEMÁS, NO EXISTE "
                "CONTRATO PACTADO ENTRE LAS PARTES."
            ),
            generado=self.ANTES,
            dias_radicacion_dgh=27,
        )
        msg = motivo_stale(glosa, _StubDB([_tarifa("DISPENSARIO MEDICO BUCARAMANGA")]))
        assert msg is not None and "NO existe contrato" in msg
