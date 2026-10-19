"""El catálogo de modelos de Groq (app/services/modelos_groq.py).

19-10-2026. Groq retiró para las claves gratis qwen/qwen3-32b (17-07-2026),
llama-3.3-70b-versatile y llama-3.1-8b-instant (16-08-2026). La cadena del
motor era gpt-oss-120b → qwen3-32b → llama-3.3 → llama-3.1: un vivo y tres
muertos. Si el vivo daba 429, el motor probaba los tres muertos, terminaba en
«Ningún proveedor de IA respondió» y el aviso mostraba el error del último
muerto, no el 429. La pre-auditoría usaba llama-3.3 y daba ERROR siempre.

Estas pruebas no salen a internet: la consulta en vivo se reemplaza por una
falsa, y sin GROQ_API_KEY ni siquiera se intenta.
"""

from __future__ import annotations

import logging

import pytest

from app.core.config import Settings
from app.services import modelos_groq as mg

VIVO_120 = "openai/gpt-oss-120b"
VIVO_20 = "openai/gpt-oss-20b"


@pytest.fixture(autouse=True)
def _memoria_limpia():
    """Cada prueba arranca con el catálogo como al prender el motor."""
    mg._reiniciar_para_pruebas()
    yield
    mg._reiniciar_para_pruebas()


@pytest.fixture
def con_clave(monkeypatch):
    monkeypatch.setattr(mg, "_clave", lambda: "gsk_de_prueba")


def _settings_limpio(monkeypatch, **env) -> Settings:
    for var in (
        "GROQ_MODEL",
        "GROQ_MODEL_FALLBACK_1",
        "GROQ_MODEL_FALLBACK_2",
        "GROQ_MODEL_FALLBACK_3",
        "PREAUDITORIA_MODELO",
    ):
        monkeypatch.delenv(var, raising=False)
    for var, valor in env.items():
        monkeypatch.setenv(var, valor)
    return Settings(_env_file=None)


def _configurados(s: Settings) -> list[str]:
    return [s.groq_model, s.groq_model_fallback_1, s.groq_model_fallback_2, s.groq_model_fallback_3]


# ─── Lo que trae el código ──────────────────────────────────────────────────


class TestLosValoresPorDefectoEstanVivos:
    def test_ningun_modelo_por_defecto_esta_retirado(self, monkeypatch):
        s = _settings_limpio(monkeypatch)
        muertos = [m for m in _configurados(s) if m in mg.RETIRADOS]
        assert not muertos, f"config.py trae modelos que Groq ya retiró: {muertos}"

    def test_la_preauditoria_tampoco_usa_un_retirado(self, monkeypatch):
        s = _settings_limpio(monkeypatch)
        assert s.preauditoria_modelo
        assert s.preauditoria_modelo not in mg.RETIRADOS

    def test_hay_principal_y_respaldo_vigentes(self, monkeypatch):
        s = _settings_limpio(monkeypatch)
        assert mg.cadena(_configurados(s)) == [VIVO_120, VIVO_20]

    def test_el_catalogo_no_se_contradice(self):
        assert [m.id for m in mg.PREFERENCIA] == [VIVO_120, VIVO_20]
        assert not set(mg.IDS_PREFERENCIA) & set(mg.RETIRADOS)
        assert mg.RAPIDO in mg.IDS_PREFERENCIA
        assert all(m.nombre for m in mg.PREFERENCIA)

    def test_los_retirados_que_confirmo_groq(self):
        assert mg.RETIRADOS["qwen/qwen3-32b"] == "2026-07-17"
        assert mg.RETIRADOS["llama-3.3-70b-versatile"] == "2026-08-16"
        assert mg.RETIRADOS["llama-3.1-8b-instant"] == "2026-08-16"
        assert mg.RETIRADOS["meta-llama/llama-4-scout-17b-16e-instruct"] == "2026-07-17"


# ─── La cadena ──────────────────────────────────────────────────────────────


class TestLaCadena:
    def test_un_retirado_del_env_no_entra(self, monkeypatch):
        s = _settings_limpio(monkeypatch, GROQ_MODEL_FALLBACK_2="llama-3.3-70b-versatile")
        cadena = mg.cadena(_configurados(s))
        assert "llama-3.3-70b-versatile" not in cadena
        assert cadena == [VIVO_120, VIVO_20]

    def test_el_env_de_agosto_no_deja_un_solo_modelo(self, monkeypatch):
        """El .env.example del 19-08 traía tres retirados detrás del principal.
        Quitarlos dejaba un solo modelo: el problema de origen."""
        s = _settings_limpio(
            monkeypatch,
            GROQ_MODEL=VIVO_120,
            GROQ_MODEL_FALLBACK_1="qwen/qwen3-32b",
            GROQ_MODEL_FALLBACK_2="llama-3.3-70b-versatile",
            GROQ_MODEL_FALLBACK_3="llama-3.1-8b-instant",
        )
        assert mg.cadena(_configurados(s)) == [VIVO_120, VIVO_20]

    def test_cadena_vacia_usa_la_preferencia(self):
        assert mg.cadena([]) == list(mg.IDS_PREFERENCIA)
        assert mg.cadena(["", None, "  "]) == list(mg.IDS_PREFERENCIA)

    def test_solo_retirados_usa_la_preferencia(self):
        assert mg.cadena(["qwen/qwen3-32b", "llama-3.1-8b-instant"]) == list(mg.IDS_PREFERENCIA)

    def test_los_duplicados_salen(self):
        assert mg.cadena([VIVO_20, VIVO_20, VIVO_120, VIVO_20]) == [VIVO_20, VIVO_120]

    def test_lo_configurado_que_sirve_se_respeta_tal_cual(self):
        """Nada descartado = nada agregado, aunque sea un solo modelo."""
        assert mg.cadena(["modelo-x", "modelo-x"]) == ["modelo-x"]

    @pytest.mark.parametrize(
        "configurados",
        [
            [],
            ["modelo-x"],
            ["qwen/qwen3-32b", "modelo-y"],
            [VIVO_20, "llama-3.3-70b-versatile", ""],
        ],
    )
    def test_nunca_agrega_algo_que_no_este_configurado_o_en_preferencia(self, configurados):
        permitidos = set(configurados) | set(mg.IDS_PREFERENCIA)
        assert set(mg.cadena(configurados)) <= permitidos

    def test_el_descarte_se_avisa_una_sola_vez(self, caplog):
        caplog.set_level(logging.WARNING, logger="motor_glosas")
        for _ in range(5):
            mg.cadena([VIVO_120, "qwen/qwen3-32b"])
        avisos = [r for r in caplog.records if "qwen/qwen3-32b queda fuera" in r.getMessage()]
        assert len(avisos) == 1
        assert "17-07-2026" in avisos[0].getMessage()

    def test_el_servicio_de_glosas_pasa_por_el_catalogo(self, monkeypatch):
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        from app.services.glosa_service import GlosaService

        svc = GlosaService(
            groq_api_key="gsk_test",
            groq_model=VIVO_120,
            groq_model_fallback_1="qwen/qwen3-32b",
            groq_model_fallback_2="llama-3.3-70b-versatile",
            groq_model_fallback_3="llama-3.1-8b-instant",
        )
        assert svc._modelos_groq() == [VIVO_120, VIVO_20]


# ─── La comprobación en vivo ────────────────────────────────────────────────


class TestLaListaEnVivo:
    def test_sin_el_120b_en_vivo_la_cadena_salta_al_20b(self, con_clave):
        assert mg.verificar_ahora(lambda clave: {VIVO_20: True, "whisper-large-v3": True}) == (
            "EN_VIVO"
        )
        assert mg.cadena([VIVO_120, VIVO_20, "", ""]) == [VIVO_20]

    def test_un_modelo_marcado_inactivo_tambien_sale(self, con_clave):
        mg.verificar_ahora(lambda clave: {VIVO_120: False, VIVO_20: True})
        assert mg.cadena([VIVO_120, VIVO_20]) == [VIVO_20]
        res = mg.resolver([VIVO_120, VIVO_20])
        assert (VIVO_120, "Groq no lo tiene activo en la lista en vivo.") in res.descartados

    def test_con_la_consulta_caida_se_usa_la_lista_del_codigo(self, con_clave):
        def caida(clave):
            raise ConnectionError("sin red")

        assert mg.verificar_ahora(caida) == "FALLO"
        assert mg.cadena([VIVO_120, VIVO_20]) == [VIVO_120, VIVO_20]
        est = mg.estado()
        assert est["verificacion"] == "FALLO"
        assert "sin red" in est["error"]
        assert est["activos"] is None

    def test_una_lista_vacia_cuenta_como_fallo(self, con_clave, monkeypatch):
        class _Resp:
            status_code = 200
            text = ""

            def json(self):
                return {"data": []}

        import httpx

        monkeypatch.setattr(httpx, "get", lambda *a, **k: _Resp())
        assert mg.verificar_ahora() == "FALLO"
        assert mg.cadena([VIVO_120]) == [VIVO_120]

    def test_la_respuesta_real_de_groq_se_lee(self, con_clave, monkeypatch):
        """La forma de `GET /openai/v1/models` (campos id y active)."""
        vistos: dict = {}

        class _Resp:
            status_code = 200
            text = ""

            def json(self):
                return {
                    "object": "list",
                    "data": [
                        {"id": VIVO_120, "object": "model", "active": True},
                        {"id": VIVO_20, "object": "model", "active": False},
                    ],
                }

        def _get(url, headers=None, timeout=None):
            vistos.update(url=url, headers=headers, timeout=timeout)
            return _Resp()

        import httpx

        monkeypatch.setattr(httpx, "get", _get)
        assert mg.verificar_ahora() == "EN_VIVO"
        assert vistos["url"] == "https://api.groq.com/openai/v1/models"
        assert vistos["headers"]["Authorization"] == "Bearer gsk_de_prueba"
        assert vistos["timeout"].read == mg.TECHO_S
        assert mg.cadena([VIVO_120, VIVO_20]) == [VIVO_120]

    def test_sin_clave_no_se_intenta(self, monkeypatch):
        monkeypatch.setattr(mg, "_clave", lambda: "")
        monkeypatch.setattr(mg, "_automatico_permitido", lambda: True)
        llamadas: list[str] = []
        hilos: list[object] = []
        monkeypatch.setattr(mg.threading, "Thread", lambda *a, **k: hilos.append(k))

        assert mg.verificar_ahora(lambda clave: llamadas.append(clave) or {}) == "SIN_VERIFICAR"
        assert mg.programar_verificacion() is False
        assert llamadas == []
        assert hilos == []

    def test_en_las_pruebas_la_consulta_automatica_no_sale(self):
        """La batería nunca sale a internet, aunque alguien ponga una clave."""
        assert mg._automatico_permitido() is False

    def test_la_consulta_va_en_un_hilo_y_no_se_repite_antes_de_tiempo(self, con_clave, monkeypatch):
        monkeypatch.setattr(mg, "_automatico_permitido", lambda: True)
        lanzados: list[dict] = []

        class _HiloFalso:
            def __init__(self, target=None, name=None, daemon=None):
                lanzados.append({"target": target, "name": name, "daemon": daemon})

            def start(self):
                pass

        monkeypatch.setattr(mg.threading, "Thread", _HiloFalso)
        reloj = [1000.0]
        monkeypatch.setattr(mg.time, "monotonic", lambda: reloj[0])

        assert mg.programar_verificacion() is True
        assert lanzados[0]["daemon"] is True
        # Mientras corre, no se lanza otra.
        assert mg.programar_verificacion() is False
        # Sale bien: la próxima es a las 6 h.
        mg.verificar_ahora(lambda clave: {VIVO_120: True, VIVO_20: True})
        reloj[0] += mg.CADA_S - 1
        assert mg.programar_verificacion() is False
        reloj[0] += 2
        assert mg.programar_verificacion() is True
        # Sale mal: la próxima es a los 30 min.
        mg.verificar_ahora(lambda clave: (_ for _ in ()).throw(TimeoutError("lento")))
        reloj[0] += mg.REINTENTO_S - 1
        assert mg.programar_verificacion() is False
        reloj[0] += 2
        assert mg.programar_verificacion() is True
        assert len(lanzados) == 3


# ─── El aviso dice la primera causa ────────────────────────────────────────


class _Msg:
    def __init__(self, content):
        self.content = content


class _Choice:
    def __init__(self, content):
        self.message = _Msg(content)
        self.finish_reason = "stop"


class _Resp:
    def __init__(self, content):
        self.choices = [_Choice(content)]


class _GroqFalso:
    def __init__(self, por_modelo: dict):
        self.por_modelo = por_modelo
        self.llamadas: list[str] = []
        self.chat = self
        self.completions = self

    async def create(self, **kwargs):
        self.llamadas.append(kwargs["model"])
        accion = self.por_modelo[kwargs["model"]]
        if isinstance(accion, Exception):
            raise accion
        return _Resp(accion)


class TestElAvisoDiceLaPrimeraCausa:
    @pytest.mark.asyncio
    async def test_el_429_del_principal_no_lo_tapa_el_respaldo(self, monkeypatch):
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)

        async def _sin_espera(_s):
            return None

        monkeypatch.setattr("app.services.glosa_service.asyncio.sleep", _sin_espera)
        from app.services.glosa_service import GlosaService

        svc = GlosaService(groq_api_key="gsk_test", anthropic_api_key=None, primary_ai="groq")
        svc.groq = _GroqFalso(
            {
                VIVO_120: RuntimeError("Error code: 429 - Rate limit reached for model"),
                VIVO_20: RuntimeError(
                    "Error code: 404 - The model `x` does not exist (model_not_found)"
                ),
            }
        )
        with pytest.raises(Exception) as e:
            await svc._llamar_groq_con_retry("sys", "user", max_intentos=1)
        assert "429" in str(e.value)
        assert svc.groq.llamadas == [VIVO_120, VIVO_20]

    @pytest.mark.asyncio
    async def test_el_mensaje_al_auditor_dice_limite_de_uso(self, monkeypatch):
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        monkeypatch.setattr("app.services.glosa_service._buscar_cache_ia_db", lambda clave: None)
        monkeypatch.setattr("app.services.glosa_service._guardar_cache_ia_db", lambda *a, **k: None)

        async def _sin_espera(_s):
            return None

        monkeypatch.setattr("app.services.glosa_service.asyncio.sleep", _sin_espera)
        from app.services.glosa_service import GlosaService, IANoDisponibleError

        svc = GlosaService(groq_api_key="gsk_test", anthropic_api_key=None, primary_ai="groq")
        svc.groq = _GroqFalso(
            {
                VIVO_120: RuntimeError("Error code: 429 - Rate limit reached"),
                VIVO_20: RuntimeError("Error code: 404 - model_not_found"),
            }
        )
        with pytest.raises(IANoDisponibleError) as e:
            await svc._llamar_ia("sys", "glosa única del caso 19-10 primera causa")
        assert "límite de uso" in str(e.value)


# ─── Nadie más escribe un retirado como valor ──────────────────────────────


def test_ningun_archivo_usa_un_modelo_retirado_como_valor():
    """19-10-2026: diez sitios tenían `getattr(cfg, "groq_model_fallback_3",
    "llama-3.3-70b-versatile")`. Nombrarlo en un comentario está bien; usarlo
    como valor, no. La única lista de retirados es la del catálogo."""
    import ast
    from pathlib import Path

    raiz = Path(__file__).resolve().parents[2]
    catalogo = raiz / "app" / "services" / "modelos_groq.py"
    malos: list[str] = []
    for carpeta in ("app", "tools"):
        for ruta in (raiz / carpeta).rglob("*.py"):
            if ruta == catalogo:
                continue
            try:
                arbol = ast.parse(ruta.read_text(encoding="utf-8"))
            except (SyntaxError, UnicodeDecodeError):
                continue
            for nodo in ast.walk(arbol):
                if (
                    isinstance(nodo, ast.Constant)
                    and isinstance(nodo.value, str)
                    and nodo.value.strip() in mg.RETIRADOS
                ):
                    malos.append(f"{ruta.relative_to(raiz)}:{nodo.lineno} {nodo.value!r}")
    assert not malos, "modelos retirados usados como valor:\n" + "\n".join(malos)
