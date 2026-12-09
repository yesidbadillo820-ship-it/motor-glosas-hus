"""P-295 c (09-12-2026): el gate sigue revisando, y a Claude va solo el caso difícil.

Yesid, al contestar el informe de decisiones pendientes (G-73): «P-295: c). El gate sigue
revisando y solo el caso de verdad difícil va a Claude (PN-44). Mientras se construye, la
bandera se queda encendida, con tope de gasto de Anthropic en US$ 50 al mes.»

Lo que se cuida aquí:

1. Con la bandera, el gate ya no le hace caso a su enrutador: una glosa de FAMISANAR de
   $ 7 millones, que el enrutador llama «compleja», la escribe la cadena de siempre en
   los tres intentos. Va a Claude solo lo que llega pedido (`modelo_override_forzado`):
   el caso difícil que marca el análisis o la «IA de pago» del administrador.
2. El tope del mes (`gasto_de_claude`): se suma desde el primer día del mes en hora de
   Bogotá; con el tope alcanzado no sale ninguna llamada a Claude, y cada llamada que
   contesta queda anotada con lo que costó.
3. «IA de pago» con el tope alcanzado no se lanza callada con la IA gratis.
4. Diagnóstico dice cuánto va del mes.

Los nombres, las facturas y los valores son de juguete.
"""

from __future__ import annotations

from datetime import datetime, timezone

import httpx
import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import AICallRecord
from app.services import anthropic_endpoint as ep
from app.services import gasto_de_claude
from app.services.ia_router import enrutar
from app.services.quality_gate import QualityGateResult
from app.services.quality_gate_adapter import (
    CADENA_DE_SIEMPRE,
    ejecutar_con_quality_gate,
    modelos_del_gate,
)

_TEXTO = "TA0201 - Mayor valor cobrado por la consulta especializada, $ 7.700.000,00"


class _Servicio:
    """Lo justo de GlosaService: anota con qué modelo se le pidió cada escrito."""

    anthropic_key = "clave-de-juguete"
    anthropic_model = "claude-sonnet-5"
    groq = "cliente"

    def __init__(self):
        self.pedidos: list = []

    async def _llamar_ia(
        self, system, user, eps="", codigo="", modelo_override=None, bypass_cache=False
    ):
        self.pedidos.append(modelo_override)
        # Un escrito vacío nunca pasa las revisiones: el gate lo pide tres veces.
        return ("<argumento></argumento>", "groq/modelo-de-juguete")

    def _xml(self, tag, text, default=""):
        a, b = f"<{tag}>", f"</{tag}>"
        return text.split(a, 1)[1].split(b, 1)[0] if a in text and b in text else default


async def _correr(servicio, **extra) -> QualityGateResult:
    return await ejecutar_con_quality_gate(
        servicio=servicio,
        eps="FAMISANAR EPS",
        codigo_glosa="TA0201",
        valor_objetado="$ 7.700.000,00",
        texto_glosa=_TEXTO,
        system_prompt="system",
        user_prompt="user",
        proveedores_disponibles={"groq", "anthropic"},
        **extra,
    )


class TestElGateYaNoEscogeAClaude:
    def test_el_enrutador_la_llama_compleja(self):
        """Lo que cambió no es la opinión del enrutador: es que el gate ya no le hace caso."""
        decision = enrutar(
            eps="FAMISANAR EPS",
            valor=7_700_000,
            texto_glosa=_TEXTO,
            codigo_glosa="TA0201",
            proveedores_disponibles={"groq", "anthropic"},
        )
        assert (decision.complejidad, decision.modelo_recomendado) == ("COMPLEJA", "anthropic")

    def test_sin_pedirlo_nadie_los_tres_intentos_van_por_la_cadena_de_siempre(self):
        import asyncio

        servicio = _Servicio()
        resultado = asyncio.run(_correr(servicio))
        assert len(resultado.intentos) == 3, "el escrito vacío se pidió tres veces"
        assert servicio.pedidos == [None, None, None], "ninguno forzó a Claude"
        assert {i.modelo_solicitado for i in resultado.intentos} == {CADENA_DE_SIEMPRE}

    def test_el_caso_dificil_si_va_a_claude_primero(self):
        import asyncio

        servicio = _Servicio()
        resultado = asyncio.run(_correr(servicio, modelo_override_forzado="claude-sonnet-5"))
        assert servicio.pedidos[0] == "claude-sonnet-5"
        assert resultado.intentos[0].modelo_solicitado == "anthropic"
        # Si Claude no lo logra, el segundo intento lo escribe la cadena de siempre.
        assert servicio.pedidos[1] is None

    @pytest.mark.parametrize(
        "forzado, router, orden",
        [
            (None, ["anthropic", "groq"], ["groq"]),
            (None, ["groq", "anthropic"], ["groq"]),
            ("claude-sonnet-5", ["groq", "anthropic"], ["anthropic", "groq"]),
            ("claude-opus-4-7", ["anthropic", "groq"], ["anthropic", "groq"]),
        ],
    )
    def test_el_orden(self, forzado, router, orden):
        assert modelos_del_gate(forzado, router) == orden


# ─── El tope del mes ──────────────────────────────────────────────────────────


@pytest.fixture
def base(monkeypatch):
    """Una base en memoria, y `SessionLocal` apuntando a ella: así la cuenta del mes y la
    anotación de cada llamada usan esta base y no la del motor."""
    motor = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(motor)
    Sesion = sessionmaker(bind=motor)
    monkeypatch.setattr("app.database.SessionLocal", Sesion)
    yield Sesion
    motor.dispose()


def _gasto(Sesion, cuando: datetime, usd: float, proveedor: str = "anthropic") -> None:
    s = Sesion()
    s.add(AICallRecord(proveedor=proveedor, modelo="m", cost_usd=usd, creado_en=cuando))
    s.commit()
    s.close()


def _utc(*partes) -> datetime:
    return datetime(*partes, tzinfo=timezone.utc)


class TestLaCuentaDelMes:
    @pytest.mark.parametrize(
        "ahora, inicio",
        [
            # El 9 de diciembre, a mediodía: el mes empezó el 1.º a medianoche de Bogotá.
            (_utc(2026, 12, 9, 17), datetime(2026, 12, 1, 5)),
            # El 1.º de diciembre a las 3 a. m. UTC todavía es 30 de noviembre en Bogotá.
            (_utc(2026, 12, 1, 3), datetime(2026, 11, 1, 5)),
        ],
    )
    def test_el_mes_empieza_a_medianoche_de_bogota(self, ahora, inicio):
        assert gasto_de_claude.inicio_del_mes(ahora) == inicio

    def test_suma_solo_lo_de_claude_y_del_mes(self, base):
        _gasto(base, _utc(2026, 11, 30, 15), 9.0)  # noviembre
        _gasto(base, _utc(2026, 12, 1, 4, 59), 9.0)  # 30-11 a las 11:59 p. m. en Bogotá
        _gasto(base, _utc(2026, 12, 1, 5, 0), 1.25)  # 1.º de diciembre, medianoche
        _gasto(base, _utc(2026, 12, 8, 15), 2.5)
        _gasto(base, _utc(2026, 12, 8, 16), 7.0, proveedor="groq")
        estado = gasto_de_claude.estado_del_mes(ahora=_utc(2026, 12, 9, 17))
        assert estado == {
            "gastado_usd": 3.75,
            "tope_usd": 50.0,
            "alcanzado": False,
            "desde": "2026-12-01",
        }

    @pytest.mark.parametrize(
        "valor, tope",
        [("", 50.0), ("80", 80.0), ("12,5", 12.5), ("0", 0.0), ("mucho", 50.0), ("-3", 50.0)],
    )
    def test_el_tope_es_el_de_yesid_salvo_que_el_env_diga_otro(self, monkeypatch, valor, tope):
        monkeypatch.setenv(gasto_de_claude.VARIABLE_DEL_TOPE, valor)
        assert gasto_de_claude.tope_usd() == tope

    def test_con_tope_cero_no_sale_nada(self, base, monkeypatch):
        monkeypatch.setenv(gasto_de_claude.VARIABLE_DEL_TOPE, "0")
        assert gasto_de_claude.tope_alcanzado() is not None

    def test_si_la_base_no_contesta_la_llamada_sale(self, monkeypatch):
        def _sin_base():
            raise RuntimeError("la base no contesta")

        monkeypatch.setattr("app.database.SessionLocal", _sin_base)
        assert gasto_de_claude.tope_alcanzado() is None


class TestElPuntoUnicoCuidaLaPlata:
    @pytest.fixture
    def directo(self, monkeypatch):
        from app.core.config import get_settings

        monkeypatch.setattr(get_settings(), "ia_ruta_claude", "directo", raising=False)

    def test_con_el_tope_alcanzado_no_sale_ninguna_llamada(self, base, directo, monkeypatch):
        import asyncio

        monkeypatch.setenv(gasto_de_claude.VARIABLE_DEL_TOPE, "5")
        ahora = datetime.now(timezone.utc)
        _gasto(base, ahora, 5.0)

        async def _no_debe_salir(*a, **k):  # pragma: no cover
            raise AssertionError("con el tope alcanzado no sale nada a Anthropic")

        monkeypatch.setattr(httpx.AsyncClient, "post", _no_debe_salir)
        monkeypatch.setattr(httpx.Client, "post", _no_debe_salir)
        pedido = {"model": "claude-sonnet-5", "messages": []}
        r = asyncio.run(ep.postear_async(pedido, api_key="k", timeout=httpx.Timeout(5.0)))
        assert r.status_code == gasto_de_claude.CODIGO_DEL_TOPE == 402
        error = r.json()["error"]
        assert error["type"] == "tope_del_mes"
        assert "van US$ 5,00 y el tope es US$ 5,00 (P-295)" in error["message"]
        r2 = ep.postear_sync(pedido, api_key="k", timeout=httpx.Timeout(5.0))
        assert r2.status_code == 402
        with pytest.raises(httpx.HTTPStatusError):
            r2.raise_for_status()

    def test_cada_llamada_que_contesta_queda_anotada_con_lo_que_costo(
        self, base, directo, monkeypatch
    ):
        import asyncio

        respuestas = [
            httpx.Response(
                200,
                json={
                    "content": [{"type": "text", "text": "ok"}],
                    "usage": {"input_tokens": 1_000_000, "output_tokens": 0},
                },
            ),
            httpx.Response(529, json={"error": {"message": "overloaded"}}),
        ]

        async def _post(self, url, headers=None, json=None):
            return respuestas.pop(0)

        monkeypatch.setattr(httpx.AsyncClient, "post", _post)
        pedido = {"model": "claude-sonnet-4-6", "messages": []}
        asyncio.run(ep.postear_async(pedido, api_key="k", timeout=httpx.Timeout(5.0)))
        asyncio.run(ep.postear_async(pedido, api_key="k", timeout=httpx.Timeout(5.0)))
        s = base()
        filas = s.query(AICallRecord).all()
        s.close()
        assert len(filas) == 1, "la que no contestó no se cobra"
        assert (filas[0].proveedor, filas[0].modelo) == ("anthropic", "claude-sonnet-4-6")
        assert filas[0].input_tokens == 1_000_000
        assert filas[0].cost_usd == pytest.approx(3.0)  # la tarifa de Sonnet 4.6


class TestLaIaDePagoConElTope:
    def test_no_se_lanza_callada_con_la_ia_gratis(self, base, monkeypatch):
        from app.api.routers import analizar

        monkeypatch.setattr(analizar.cfg, "anthropic_api_key", "clave-de-juguete", raising=False)
        monkeypatch.setenv(gasto_de_claude.VARIABLE_DEL_TOPE, "1")
        _gasto(base, datetime.now(timezone.utc), 1.5)

        class _Admin:
            rol = "SUPER_ADMIN"

        with pytest.raises(HTTPException) as e:
            analizar._fijar_preferencia_ia("pago", None, _Admin(), "req", con_adjuntos=True)
        assert e.value.status_code == 409
        assert "Se llegó al tope de gasto de Claude" in e.value.detail
        assert "no se lanzó y no se gastó nada" in e.value.detail

    def test_automatico_sigue_como_siempre(self, base, monkeypatch):
        from app.api.routers import analizar

        monkeypatch.setenv(gasto_de_claude.VARIABLE_DEL_TOPE, "1")
        _gasto(base, datetime.now(timezone.utc), 1.5)

        class _Admin:
            rol = "SUPER_ADMIN"

        analizar._fijar_preferencia_ia("automatico", None, _Admin(), "req")


def test_diagnostico_dice_cuanto_va_del_mes():
    from pathlib import Path

    raiz = Path(__file__).resolve().parents[2]
    pagina = (raiz / "static" / "index.html").read_text(encoding="utf-8")
    assert "topeDelMesHtml(d.tope_del_mes)" in pagina
    assert "el tope de Yesid (P-295)" in pagina
    ruta = (raiz / "app" / "api" / "routers" / "sistema.py").read_text(encoding="utf-8")
    assert '"tope_del_mes": tope_del_mes' in ruta
