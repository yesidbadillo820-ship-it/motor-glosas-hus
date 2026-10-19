"""Defaults y overrides por env de los modelos Groq.

19-10-2026: Groq retiró para las claves gratis qwen/qwen3-32b (17-07-2026),
llama-3.3-70b-versatile y llama-3.1-8b-instant (16-08-2026), que eran los
respaldos 1, 2 y 3. La cadena quedó en

    openai/gpt-oss-120b (primario desde el 05-08-2026)
    → openai/gpt-oss-20b (fallback 1, el reemplazo que indica Groq)
    → vacío (fallback 2)
    → vacío (fallback 3)

Ver el comentario completo en app/core/config.py, el catálogo en
app/services/modelos_groq.py y la aplicación de la cadena en
GlosaService._llamar_groq_con_retry.
"""

from app.core.config import Settings, get_settings

_ENVS_GROQ = (
    "GROQ_MODEL",
    "GROQ_MODEL_FALLBACK_1",
    "GROQ_MODEL_FALLBACK_2",
    "GROQ_MODEL_FALLBACK_3",
)


def _settings_limpio(monkeypatch) -> Settings:
    """Settings sin interferencia de env vars del runner ni del .env local."""
    for var in _ENVS_GROQ:
        monkeypatch.delenv(var, raising=False)
    return Settings(_env_file=None)


class TestDefaultsModelosGroq:
    """Los 4 campos existen y traen la cadena de la ronda 8."""

    def test_primario_es_gpt_oss(self, monkeypatch):
        s = _settings_limpio(monkeypatch)
        assert (
            s.groq_model == "openai/gpt-oss-120b"
        )  # llama-4-scout salió del catálogo (05-08-2026)

    def test_primario_ya_no_es_llama_33(self, monkeypatch):
        # llama-3.3 pasó a fallback 3 (último recurso).
        s = _settings_limpio(monkeypatch)
        assert s.groq_model != "llama-3.3-70b-versatile"

    # 19-10-2026: estas tres pruebas esperaban qwen3-32b, llama-3.3-70b y
    # llama-3.1-8b, que Groq retiró. Ahora esperan lo vigente.
    def test_fallback_1_es_gpt_oss_20b(self, monkeypatch):
        s = _settings_limpio(monkeypatch)
        assert s.groq_model_fallback_1 == "openai/gpt-oss-20b"

    def test_fallback_2_va_vacio(self, monkeypatch):
        s = _settings_limpio(monkeypatch)
        assert s.groq_model_fallback_2 == ""

    def test_fallback_3_va_vacio(self, monkeypatch):
        s = _settings_limpio(monkeypatch)
        assert s.groq_model_fallback_3 == ""

    def test_cadena_sin_duplicados_por_default(self, monkeypatch):
        s = _settings_limpio(monkeypatch)
        cadena = [
            s.groq_model,
            s.groq_model_fallback_1,
            s.groq_model_fallback_2,
            s.groq_model_fallback_3,
        ]
        # Un renglón vacío no es un modelo repetido: es que no hay más.
        llenos = [m for m in cadena if m]
        assert len(llenos) == len(set(llenos))


class TestOverridePorEnv:
    """GROQ_MODEL sigue funcionando y los fallbacks también son env-overridables."""

    def test_groq_model_respeta_env(self, monkeypatch):
        monkeypatch.setenv("GROQ_MODEL", "modelo-custom-x")
        assert Settings(_env_file=None).groq_model == "modelo-custom-x"

    def test_fallback_1_respeta_env(self, monkeypatch):
        monkeypatch.setenv("GROQ_MODEL_FALLBACK_1", "fb1-custom")
        assert Settings(_env_file=None).groq_model_fallback_1 == "fb1-custom"

    def test_fallback_2_respeta_env(self, monkeypatch):
        monkeypatch.setenv("GROQ_MODEL_FALLBACK_2", "fb2-custom")
        assert Settings(_env_file=None).groq_model_fallback_2 == "fb2-custom"

    def test_get_settings_propaga_override(self, monkeypatch):
        monkeypatch.setenv("GROQ_MODEL", "modelo-via-get-settings")
        get_settings.cache_clear()
        try:
            assert get_settings().groq_model == "modelo-via-get-settings"
        finally:
            # No dejar cacheado un Settings construido con el env del test.
            get_settings.cache_clear()
