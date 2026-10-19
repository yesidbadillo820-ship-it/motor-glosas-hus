"""«Automático», «Pensar a fondo» y el modelo escogido (MP-06, 19-10-2026).

Yesid: «P-77 - si». Quién escoge qué lo propuso Claude, para no chocar con la
regla del 06-10 (el proveedor y el modelo solo los ve el administrador):

- cualquier gestor: «Automático» o «Pensar a fondo»;
- solo el administrador: además, el modelo de la cadena de Groq.

«Pensar a fondo» manda `reasoning_effort: high` por `extra_body` (groq==0.13.1
no acepta el parámetro como argumento) solo en la llamada principal; nunca
manda el caso a Claude. Lo de siempre no cambia: ni lo que se le manda a Groq
ni la clave de la caché.
"""

from __future__ import annotations

import contextvars

import pytest

from app.services import preferencia_ia as pref
from tests.test_services.test_estres_ronda2_fixes import (  # noqa: F401 — fixture
    DICTAMEN_OK,
    GPT_OSS,
    svc_groq_f9,
)

CADENA = ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]


def _en_contexto_nuevo(fn, *a, **k):
    """Cada prueba en su contexto: lo fijado no se cuela a la siguiente."""
    return contextvars.copy_context().run(fn, *a, **k)


class TestLoQueSeFija:
    def test_por_defecto_es_lo_de_siempre(self):
        def _():
            assert pref.pensar_a_fondo() is False
            assert pref.modelo_escogido() == ""
            assert pref.para_la_clave() == "", "la caché de siempre sigue sirviendo"
            assert pref.ordenar_cadena(CADENA) == CADENA

        _en_contexto_nuevo(_)

    def test_el_gestor_puede_pedir_pensar_a_fondo_pero_no_el_modelo(self):
        def _():
            modo, modelo = pref.fijar(
                "profundo", "openai/gpt-oss-20b", es_admin=False, cadena=CADENA
            )
            assert (modo, modelo) == ("profundo", "")
            assert pref.pensar_a_fondo() and pref.modelo_escogido() == ""

        _en_contexto_nuevo(_)

    def test_el_administrador_escoge_el_modelo_y_va_primero(self):
        def _():
            pref.fijar(None, "openai/gpt-oss-20b", es_admin=True, cadena=CADENA)
            assert pref.ordenar_cadena(CADENA) == ["openai/gpt-oss-20b", "openai/gpt-oss-120b"]
            assert "m=openai/gpt-oss-20b" in pref.para_la_clave()

        _en_contexto_nuevo(_)

    @pytest.mark.parametrize("modelo", ["qwen/qwen3-32b", "llama-3.3-70b-versatile", "x"])
    def test_un_modelo_fuera_de_la_cadena_no_se_usa(self, modelo):
        def _():
            assert pref.fijar(None, modelo, es_admin=True, cadena=CADENA)[1] == ""

        _en_contexto_nuevo(_)

    @pytest.mark.parametrize("modo", ["", "rapido", "PROFUNDO ", None])
    def test_un_modo_desconocido_es_automatico(self, modo):
        def _():
            esperado = "profundo" if (modo or "").strip().lower() == "profundo" else "automatico"
            assert pref.fijar(modo, None, es_admin=False, cadena=CADENA)[0] == esperado

        _en_contexto_nuevo(_)


class TestLoQueRecibeGroq:
    @pytest.mark.asyncio
    async def test_pensar_a_fondo_va_por_extra_body(self, svc_groq_f9):  # noqa: F811
        svc = svc_groq_f9({GPT_OSS: DICTAMEN_OK}, groq_model=GPT_OSS)
        pref.fijar("profundo", None, es_admin=False, cadena=CADENA)
        try:
            await svc._llamar_groq_con_retry("sys", "user")
        finally:
            pref.fijar(None, None, es_admin=False, cadena=CADENA)
        (kwargs,) = svc.groq.kwargs_llamadas
        assert kwargs["extra_body"] == {"reasoning_effort": "high"}
        assert "reasoning_effort" not in kwargs, "groq==0.13.1 lo rechaza como argumento"

    @pytest.mark.asyncio
    async def test_las_llamadas_cortas_no_piensan_a_fondo(self, svc_groq_f9):  # noqa: F811
        svc = svc_groq_f9({GPT_OSS: DICTAMEN_OK}, groq_model=GPT_OSS)
        pref.fijar("profundo", None, es_admin=False, cadena=CADENA)
        try:
            await svc._llamar_groq_con_retry("sys", "user", llamada_corta=True)
        finally:
            pref.fijar(None, None, es_admin=False, cadena=CADENA)
        (kwargs,) = svc.groq.kwargs_llamadas
        assert "extra_body" not in kwargs

    @pytest.mark.asyncio
    async def test_automatico_no_cambia_lo_de_siempre(self, svc_groq_f9):  # noqa: F811
        svc = svc_groq_f9({GPT_OSS: DICTAMEN_OK}, groq_model=GPT_OSS)
        pref.fijar(None, None, es_admin=False, cadena=CADENA)
        await svc._llamar_groq_con_retry("sys", "user")
        (kwargs,) = svc.groq.kwargs_llamadas
        assert "extra_body" not in kwargs

    @pytest.mark.asyncio
    async def test_si_la_api_lo_rechaza_se_sigue_sin_el(self, svc_groq_f9):  # noqa: F811
        rechazo = Exception("Error code: 400 - reasoning_effort is not supported")
        svc = svc_groq_f9({GPT_OSS: [rechazo, DICTAMEN_OK]}, groq_model=GPT_OSS)
        pref.fijar("profundo", None, es_admin=False, cadena=CADENA)
        try:
            content, _ = await svc._llamar_groq_con_retry("sys", "user")
        finally:
            pref.fijar(None, None, es_admin=False, cadena=CADENA)
        assert content == DICTAMEN_OK
        primero, segundo = svc.groq.kwargs_llamadas
        assert "extra_body" in primero and "extra_body" not in segundo

    @pytest.mark.asyncio
    async def test_el_modelo_escogido_va_primero(self, svc_groq_f9):  # noqa: F811
        svc = svc_groq_f9(
            {GPT_OSS: DICTAMEN_OK, "openai/gpt-oss-20b": DICTAMEN_OK},
            groq_model=GPT_OSS,
            groq_model_fallback_1="openai/gpt-oss-20b",
        )
        pref.fijar(None, "openai/gpt-oss-20b", es_admin=True, cadena=CADENA)
        try:
            _, modelo = await svc._llamar_groq_con_retry("sys", "user")
        finally:
            pref.fijar(None, None, es_admin=False, cadena=CADENA)
        assert modelo == "groq/openai/gpt-oss-20b"
        assert svc.groq.modelos_llamados == ["openai/gpt-oss-20b"]


class TestLaRuta:
    def test_solo_el_administrador_escoge_el_modelo(self):
        from types import SimpleNamespace

        from app.api.routers.analizar import _fijar_preferencia_ia

        def _(rol):
            _fijar_preferencia_ia(
                "profundo", "openai/gpt-oss-20b", SimpleNamespace(rol=rol), "prueba"
            )
            return pref.pensar_a_fondo(), pref.modelo_escogido()

        assert _en_contexto_nuevo(_, "AUDITOR") == (True, "")
        assert _en_contexto_nuevo(_, "SUPER_ADMIN") == (True, "openai/gpt-oss-20b")

    def test_la_clave_de_la_cache_lo_distingue(self):
        from pathlib import Path

        fuente = Path("app/services/glosa_service.py").read_text(encoding="utf-8")
        trozo = fuente.split("clave_cache = hashlib.sha256(", 1)[1][:400]
        assert "_pref_clave.para_la_clave()" in trozo
