"""«IA de pago» para UN análisis, solo el administrador (17-11-2026).

Yesid, con 15 facturas reales del libro del día: «PASA ESTAS 15 POR LA IA DE PAGO
PARA QUE SU RESPUESTA SEA MAS CERTERA».

El motor ya le manda a Claude los casos complejos (más de $ 10 millones, 3 causales
o más…). A los demás no había cómo mandarlos: de las 15, 6 se iban por la IA
gratuita sin remedio. Con este modo el administrador lo pide, para ESE análisis,
desde «Analizar glosa».

Lo que cuidan estas pruebas:
- es plata: solo el administrador (regla del 06-10; G-24). Pedida por un gestor,
  no hace nada;
- va por el mismo camino del caso complejo (el modelo viaja en `modelo_override`),
  no es otra red sobre el escrito;
- sin la clave de Anthropic no se finge: la ruta contesta que no se puede;
- lo de siempre no cambia: sin pedirla, el caso simple sigue en Groq y la clave
  de la caché es la misma.
"""

from __future__ import annotations

import contextvars
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.services import preferencia_ia as pref
from tests.test_services.test_multi_codigo import (
    TEXTO_1_CODIGO,
    TEXTO_3_CODIGOS,
    _data,
    _preparar_entorno,
    _respuesta_stub,
)

CADENA = ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]
_CONTRATOS = {"FAMISANAR EPS": "CONTRATO 2026"}


def _en_contexto_nuevo(fn, *a, **k):
    """Cada prueba en su contexto: lo fijado no se cuela a la siguiente."""
    return contextvars.copy_context().run(fn, *a, **k)


class TestLoQueSeFija:
    def test_el_administrador_la_puede_pedir(self):
        def _():
            modo, modelo = pref.fijar("pago", None, es_admin=True, cadena=CADENA)
            assert (modo, modelo) == ("pago", "")
            assert pref.ia_de_pago() is True and pref.pensar_a_fondo() is False

        _en_contexto_nuevo(_)

    @pytest.mark.parametrize("como_llega", ["pago", "PAGO", " Pago "])
    def test_pedida_por_un_gestor_queda_en_automatico(self, como_llega):
        def _():
            modo, _modelo = pref.fijar(como_llega, None, es_admin=False, cadena=CADENA)
            assert modo == pref.AUTOMATICO
            assert pref.ia_de_pago() is False
            assert pref.para_la_clave() == "", "ni la caché se entera"

        _en_contexto_nuevo(_)

    def test_por_defecto_no_hay_ia_de_pago(self):
        def _():
            assert pref.ia_de_pago() is False
            pref.fijar("profundo", None, es_admin=True, cadena=CADENA)
            assert pref.ia_de_pago() is False, "«Pensar a fondo» no es «IA de pago»"

        _en_contexto_nuevo(_)

    def test_la_cache_distingue_lo_que_escribio_la_ia_de_pago(self):
        """Una respuesta guardada de Groq no le sirve a quien pidió (y va a pagar)
        la de Claude; y lo de siempre conserva su clave."""

        def _():
            assert pref.para_la_clave() == ""
            pref.fijar("pago", None, es_admin=True, cadena=CADENA)
            assert pref.para_la_clave() == "|pago"

        _en_contexto_nuevo(_)

    def test_despues_de_un_analisis_el_siguiente_vuelve_a_lo_de_siempre(self):
        def _():
            pref.fijar("pago", None, es_admin=True, cadena=CADENA)
            pref.fijar(None, None, es_admin=True, cadena=CADENA)
            assert pref.ia_de_pago() is False

        _en_contexto_nuevo(_)


# ── Con qué modelo se llama a la IA en un análisis de verdad ──────────────


def _espiar_la_ia(monkeypatch) -> list:
    """El `_llamar_ia` del motor, cambiado por uno que anota el modelo que se
    le pidió y contesta un escrito que pasa los validadores."""
    from app.services.glosa_service import GlosaService

    pedidos: list = []

    async def falsa(
        self,
        system,
        user,
        eps="",
        codigo="",
        modelo_override=None,
        temperature_override=None,
        bypass_cache=False,
    ):
        pedidos.append(modelo_override)
        return (_respuesta_stub(codigo), "stub-test")

    monkeypatch.setattr(GlosaService, "_llamar_ia", falsa)
    return pedidos


def _servicio(con_clave: bool = True, principal: str = "groq"):
    from app.services.glosa_service import GlosaService

    return GlosaService(
        groq_api_key=None,
        anthropic_api_key="sk-de-prueba" if con_clave else None,
        primary_ai=principal,
        anthropic_model="claude-sonnet-5",
    )


async def _analizar(texto, modo, *, es_admin, con_clave=True, principal="groq"):
    try:
        pref.fijar(modo, None, es_admin=es_admin, cadena=CADENA)
        return await _servicio(con_clave, principal).analizar(_data(texto), contratos_db=_CONTRATOS)
    finally:
        pref.fijar(None, None, es_admin=False, cadena=CADENA)


class TestQuienEscribe:
    """`TEXTO_1_CODIGO` es un caso simple: una causal, $ 7.700. Sin pedirlo, lo
    escribe Groq (`modelo_override=None`)."""

    @pytest.mark.asyncio
    async def test_lo_de_siempre_el_caso_simple_va_por_groq(self, monkeypatch):
        _preparar_entorno(monkeypatch)
        pedidos = _espiar_la_ia(monkeypatch)
        await _analizar(TEXTO_1_CODIGO, None, es_admin=True)
        assert pedidos and pedidos[0] is None

    @pytest.mark.asyncio
    async def test_con_ia_de_pago_el_caso_simple_lo_escribe_claude(self, monkeypatch):
        _preparar_entorno(monkeypatch)
        pedidos = _espiar_la_ia(monkeypatch)
        r = await _analizar(TEXTO_1_CODIGO, "pago", es_admin=True)
        assert pedidos[0] == "claude-sonnet-5", pedidos
        assert "SE SOLICITA EL LEVANTAMIENTO" in r.dictamen

    @pytest.mark.asyncio
    async def test_un_gestor_que_la_pide_no_gasta(self, monkeypatch):
        _preparar_entorno(monkeypatch)
        pedidos = _espiar_la_ia(monkeypatch)
        await _analizar(TEXTO_1_CODIGO, "pago", es_admin=False)
        assert pedidos and all(m is None for m in pedidos)

    @pytest.mark.asyncio
    async def test_sin_la_clave_el_motor_no_inventa_el_modelo(self, monkeypatch):
        """La ruta ya lo niega antes (`_fijar_preferencia_ia`); si aun así
        llegara, el motor sigue con lo de siempre y no nombra a Claude."""
        _preparar_entorno(monkeypatch)
        pedidos = _espiar_la_ia(monkeypatch)
        await _analizar(TEXTO_1_CODIGO, "pago", es_admin=True, con_clave=False)
        assert pedidos and all(m is None for m in pedidos)

    @pytest.mark.asyncio
    async def test_el_caso_complejo_ya_iba_a_claude_y_sigue_igual(self, monkeypatch):
        """Tres causales: lo manda el enrutador de siempre. Pedir «IA de pago»
        encima no le cambia el modelo."""
        _preparar_entorno(monkeypatch)
        sin_pedir = _espiar_la_ia(monkeypatch)
        await _analizar(TEXTO_3_CODIGOS, None, es_admin=True)
        pidiendo = _espiar_la_ia(monkeypatch)
        await _analizar(TEXTO_3_CODIGOS, "pago", es_admin=True)
        assert sin_pedir[0] == pidiendo[0] == "claude-sonnet-5"

    @pytest.mark.asyncio
    async def test_el_haiku_de_los_casos_livianos_sube_a_sonnet(self, monkeypatch):
        """Con Anthropic de principal, el caso liviano va al modelo barato. Quien
        pidió «IA de pago» para que la respuesta sea más certera recibe el de
        siempre de los casos complejos."""
        _preparar_entorno(monkeypatch)
        liviano = _espiar_la_ia(monkeypatch)
        await _analizar(TEXTO_1_CODIGO, None, es_admin=True, principal="anthropic")
        assert "haiku" in str(liviano[0])
        pidiendo = _espiar_la_ia(monkeypatch)
        await _analizar(TEXTO_1_CODIGO, "pago", es_admin=True, principal="anthropic")
        assert pidiendo[0] == "claude-sonnet-5"


# ── La ruta: quién la puede pedir y qué pasa sin la clave ─────────────────


def _fijar_en_la_ruta(
    monkeypatch,
    modo,
    rol,
    clave="sk-de-prueba",
    sin_soportes=None,
    con_adjuntos=False,
    factura="HUS0000548170",
    factura_sin_soportes=False,
):
    """`sin_soportes`: lo que contesta el sistema al preguntar por la carpeta de
    soportes (None: el motor la alcanza). `factura_sin_soportes`: el archivo de
    soportes dice que esa factura no tiene ninguno (PN-57). Devuelve cuántas
    veces se preguntó por la carpeta."""
    from app.api.routers import analizar as ruta

    cfg = SimpleNamespace(
        groq_model=CADENA[0],
        groq_model_fallback_1=CADENA[1],
        groq_model_fallback_2="",
        groq_model_fallback_3="",
        anthropic_api_key=clave,
    )
    preguntas = []
    monkeypatch.setattr(ruta, "cfg", cfg)
    monkeypatch.setattr(
        ruta, "_por_que_no_alcanza_los_soportes", lambda: preguntas.append(1) or sin_soportes
    )
    monkeypatch.setattr(ruta, "_la_factura_no_tiene_soportes", lambda f: factura_sin_soportes)
    ruta._fijar_preferencia_ia(
        modo, None, SimpleNamespace(rol=rol), "prueba", con_adjuntos, factura
    )
    return len(preguntas)


class TestLaRuta:
    def test_el_administrador_con_clave_la_deja_fijada(self, monkeypatch):
        def _():
            _fijar_en_la_ruta(monkeypatch, "pago", "SUPER_ADMIN")
            assert pref.ia_de_pago() is True

        _en_contexto_nuevo(_)

    @pytest.mark.parametrize("rol", ["AUDITOR", "COORDINADOR", "VIEWER", ""])
    def test_los_demas_roles_no(self, monkeypatch, rol):
        """Ni coordinación: el gasto en IA es del administrador (06-10)."""

        def _():
            _fijar_en_la_ruta(monkeypatch, "pago", rol)
            assert pref.ia_de_pago() is False

        _en_contexto_nuevo(_)

    def test_sin_la_clave_no_se_lanza_y_lo_dice(self, monkeypatch):
        def _():
            with pytest.raises(HTTPException) as e:
                _fijar_en_la_ruta(monkeypatch, "pago", "SUPER_ADMIN", clave="")
            assert e.value.status_code == 409
            assert "no tiene configurada la IA de pago" in e.value.detail
            assert "no se lanzó" in e.value.detail
            assert pref.ia_de_pago() is False

        _en_contexto_nuevo(_)

    def test_sin_la_clave_un_gestor_que_la_pide_sigue_analizando(self, monkeypatch):
        """El aviso de la clave es para quien podía pedirla. Al gestor no se le
        frena el análisis por una opción que no es suya."""

        def _():
            _fijar_en_la_ruta(monkeypatch, "pago", "AUDITOR", clave="")
            assert pref.ia_de_pago() is False

        _en_contexto_nuevo(_)


WINDOWS = "Windows contestó: El nombre de la cuenta destino es incorrecto."


class TestSinSoportesALaVistaNoSeGasta:
    """18-11-2026 (PN-44). Yesid, al preguntarle si el motor frena la IA de
    pago cuando no alcanza el servidor: «solo se debe aplicar el concepto de
    pago cuando sea un caso super complicado o dicifil de analizar y se necesita
    que vea el soporte y saque un buen concepto». Ese día el servidor no
    contestaba y los análisis seguían saliendo sin leer los soportes."""

    def test_sin_alcanzar_el_servidor_no_se_lanza_y_dice_que_no_se_gasto(self, monkeypatch):
        def _():
            with pytest.raises(HTTPException) as e:
                _fijar_en_la_ruta(monkeypatch, "pago", "SUPER_ADMIN", sin_soportes=WINDOWS)
            assert e.value.status_code == 424
            assert e.value.detail == (
                "El análisis con la IA de pago no se lanzó y no se gastó nada. El motor no "
                "alcanza el servidor de soportes en este momento, y la IA de pago es para que "
                f"lea los soportes del caso. {WINDOWS} Adjunte los PDF del caso o espere a que "
                "el servidor conteste. Con «Automático» el análisis sale como siempre."
            )
            assert pref.ia_de_pago() is False

        _en_contexto_nuevo(_)

    def test_si_la_carpeta_sencillamente_no_esta_tampoco_y_no_deja_un_hueco(self, monkeypatch):
        def _():
            with pytest.raises(HTTPException) as e:
                _fijar_en_la_ruta(monkeypatch, "pago", "SUPER_ADMIN", sin_soportes="")
            assert e.value.status_code == 424
            assert "lea los soportes del caso. Adjunte los PDF del caso" in e.value.detail

        _en_contexto_nuevo(_)

    def test_con_los_pdf_adjuntos_a_mano_si_se_lanza(self, monkeypatch):
        """El soporte que va a leer es el que adjuntó el gestor: no se le
        pregunta nada al servidor."""

        def _():
            veces = _fijar_en_la_ruta(
                monkeypatch, "pago", "SUPER_ADMIN", sin_soportes=WINDOWS, con_adjuntos=True
            )
            assert pref.ia_de_pago() is True and veces == 0

        _en_contexto_nuevo(_)

    def test_con_el_servidor_bien_se_lanza_y_se_pregunta_una_sola_vez(self, monkeypatch):
        def _():
            assert _fijar_en_la_ruta(monkeypatch, "pago", "SUPER_ADMIN") == 1
            assert pref.ia_de_pago() is True

        _en_contexto_nuevo(_)

    @pytest.mark.parametrize("modo", ["automatico", "profundo", None, ""])
    def test_lo_de_siempre_no_le_pregunta_nada_al_servidor(self, monkeypatch, modo):
        """El freno es de la IA de pago. Un análisis corriente no hace un viaje
        de más al servidor ni se frena: lo dice después, en «Revisado»."""

        def _():
            assert _fijar_en_la_ruta(monkeypatch, modo, "SUPER_ADMIN", sin_soportes=WINDOWS) == 0

        _en_contexto_nuevo(_)

    @pytest.mark.parametrize("rol", ["AUDITOR", "COORDINADOR"])
    def test_a_quien_no_puede_pedirla_no_se_le_frena_el_analisis(self, monkeypatch, rol):
        def _():
            veces = _fijar_en_la_ruta(monkeypatch, "pago", rol, sin_soportes=WINDOWS)
            assert veces == 0 and pref.ia_de_pago() is False

        _en_contexto_nuevo(_)

    def test_primero_se_dice_lo_de_la_clave(self, monkeypatch):
        """Sin la clave no hay IA de pago: no se pregunta por el servidor."""

        def _():
            with pytest.raises(HTTPException) as e:
                _fijar_en_la_ruta(
                    monkeypatch, "pago", "SUPER_ADMIN", clave="", sin_soportes=WINDOWS
                )
            assert e.value.status_code == 409

        _en_contexto_nuevo(_)


class TestLaPreguntaAlServidor:
    """`_por_que_no_alcanza_los_soportes`: None si lo alcanza; si no, lo que
    contestó el sistema."""

    def _preguntar(self, monkeypatch, raiz):
        import app.services.soportes_autodiscovery_service as sas
        from app.api.routers import analizar as ruta

        monkeypatch.setattr(sas, "get_indexer", lambda: SimpleNamespace(raiz=raiz))
        return ruta._por_que_no_alcanza_los_soportes()

    def test_con_la_carpeta_a_la_vista(self, monkeypatch, tmp_path):
        assert self._preguntar(monkeypatch, tmp_path) is None

    def test_con_el_servidor_sin_contestar(self, monkeypatch, tmp_path):
        from tests._servidor_caido import tumbar_el_servidor

        tumbar_el_servidor(monkeypatch, tmp_path)
        assert self._preguntar(monkeypatch, tmp_path) == WINDOWS

    def test_con_la_carpeta_que_no_existe(self, monkeypatch, tmp_path):
        assert self._preguntar(monkeypatch, tmp_path / "no_esta") == ""

    def test_sin_indice_no_se_frena_por_lo_que_no_se_pudo_preguntar(self, monkeypatch):
        import app.services.soportes_autodiscovery_service as sas
        from app.api.routers import analizar as ruta

        def sin_indice():
            raise RuntimeError("sin índice")

        monkeypatch.setattr(sas, "get_indexer", sin_indice)
        assert ruta._por_que_no_alcanza_los_soportes() is None


class TestLoQueSabeLaPantalla:
    def test_el_administrador_sabe_si_puede_pedirla(self):
        from app.services.estado_ia_modelos import armar_estado

        base = dict(
            primary_ai="groq",
            groq_api_key="gsk-x",
            groq_model=CADENA[0],
            groq_model_fallback_1="",
            groq_model_fallback_2="",
            groq_model_fallback_3="",
            gemini_api_key="",
        )
        con = armar_estado("SUPER_ADMIN", SimpleNamespace(**base, anthropic_api_key="sk-x"))
        sin = armar_estado("SUPER_ADMIN", SimpleNamespace(**base, anthropic_api_key=""))
        assert con.detalle.pago_disponible is True
        assert sin.detalle.pago_disponible is False

    def test_el_gestor_no_recibe_nada_de_eso(self):
        from app.services.estado_ia_modelos import armar_estado

        cfg = SimpleNamespace(
            primary_ai="groq",
            groq_api_key="gsk-x",
            groq_model=CADENA[0],
            groq_model_fallback_1="",
            groq_model_fallback_2="",
            groq_model_fallback_3="",
            gemini_api_key="",
            anthropic_api_key="sk-x",
        )
        assert armar_estado("AUDITOR", cfg).detalle is None
