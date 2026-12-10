"""Las rutas que llaman a la IA tienen tope por minuto (Fase 3.4 de la auditoría, 07-12-2026).

Yesid auditó el motor el 07-12-2026 (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, hallazgo
4.8): «Las rutas caras —las que llaman a la IA o generan exportaciones— no tienen tope
propio. Un bucle en una pestaña puede gastar cuota de Groq o Anthropic sin freno». El
plan, punto 3.4: «Una pestaña en bucle no puede quemar la cuota del día».

Algunas ya tenían el cupo diario por persona (`_cupo_ia`), pero ninguna tope por minuto.
Desde el 07-12 lo tienen, por persona (`app/core/rate_limit.py`):

- «Analizar» y su camino asíncrono, «Re-analizar» y reintentar una fila del lote: 60;
- «Refinar», el chat de la glosa, el asistente y la búsqueda: 30;
- el texto de una imagen: 20;
- generar un lote, el masivo, probar los proveedores de IA y su revisión de salud: 6.

La guardia de abajo no deja entrar una ruta nueva que llame a la IA sin su tope.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import UsuarioRecord

ROUTERS = Path(__file__).resolve().parents[2] / "app" / "api" / "routers"

#: Cada ruta que llama a la IA y su tope por minuto.
TOPES = {
    ("analizar.py", "analizar"): "60/minute",
    ("analizar.py", "analizar_async"): "60/minute",
    ("analizar.py", "analizar_masivo"): "6/minute",
    ("glosas.py", "reanalizar_glosa"): "60/minute",
    ("glosas.py", "retry_fila_lote"): "60/minute",
    ("glosas.py", "refinar_dictamen_endpoint"): "30/minute",
    ("glosas.py", "generar_lote"): "6/minute",
    ("chat_glosa.py", "enviar_mensaje"): "30/minute",
    ("asistente_maestro.py", "asistente_chat"): "30/minute",
    ("busqueda_semantica.py", "buscar"): "30/minute",
    ("vida.py", "ocr_imagen"): "20/minute",
    ("gobierno_ia.py", "probar_proveedores"): "6/minute",
    ("ia_status.py", "health_check"): "6/minute",
}

# Lo que delata, sin dudas, una llamada a la IA dentro del cuerpo de una ruta.
_LLAMA_A_LA_IA = re.compile(
    r"_llamar_ia\(|refinar_dictamen\(|GeminiService\(|groq_con_retry\(|\.analizar\(|"
    r"_analizar_impl\("
)


def _rutas() -> dict[tuple[str, str], tuple[list[str], str]]:
    """Cada función de ruta: sus decoradores y su cuerpo."""
    salida = {}
    for archivo in sorted(ROUTERS.glob("*.py")):
        fuente = archivo.read_text(encoding="utf-8")
        lineas = fuente.splitlines()
        for nodo in ast.walk(ast.parse(fuente)):
            if not isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            decoradores = [ast.get_source_segment(fuente, d) or "" for d in nodo.decorator_list]
            if not any(re.match(r"router\.(get|post|put|patch|delete)\(", d) for d in decoradores):
                continue
            cuerpo = "\n".join(lineas[nodo.lineno - 1 : nodo.end_lineno])
            salida[(archivo.name, nodo.name)] = (decoradores, cuerpo)
    return salida


def _tope(decoradores: list[str]) -> str:
    for d in decoradores:
        m = re.match(r'limiter\.limit\(\s*"([^"]+)"', d)
        if m:
            return m.group(1)
    return ""


class TestCadaRutaDeIATieneSuTope:
    @pytest.mark.parametrize("ruta, tope", sorted(TOPES.items()))
    def test_tiene_el_tope(self, ruta, tope):
        rutas = _rutas()
        assert ruta in rutas, f"ya no existe la ruta {ruta}"
        decoradores, _ = rutas[ruta]
        assert _tope(decoradores) == tope

    def test_ninguna_ruta_nueva_llama_a_la_ia_sin_tope(self):
        """Si alguien agrega una ruta que llama a la IA, tiene que llevar su tope (y
        entrar en la lista de arriba)."""
        sin_tope = sorted(
            f"{archivo} · {funcion}"
            for (archivo, funcion), (decoradores, cuerpo) in _rutas().items()
            if _LLAMA_A_LA_IA.search(cuerpo) and not _tope(decoradores)
        )
        assert not sin_tope, f"Rutas que llaman a la IA sin tope por minuto: {sin_tope}"

    def test_el_tope_lleva_la_peticion(self):
        """El tope necesita la petición (`request`) en la firma: sin ella, el motor ni
        arranca con esa ruta."""
        for (archivo, funcion), (_, cuerpo) in _rutas().items():
            if (archivo, funcion) in TOPES:
                firma = cuerpo.split("):", 1)[0]
                assert re.search(r"\brequest\s*:", firma), f"{archivo} · {funcion}"


@pytest.fixture
def client():
    from app.api.deps import get_coordinador_o_admin, get_usuario_actual
    from app.main import app

    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    usuario = UsuarioRecord(id=7, email="coordinacion@hus.gov.co", rol="COORDINADOR", activo=1)
    app.dependency_overrides[get_db] = lambda: iter([s]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: usuario
    app.dependency_overrides[get_coordinador_o_admin] = lambda: usuario
    try:
        with TestClient(app) as c:
            yield c
    finally:
        app.dependency_overrides.clear()
        s.close()
        engine.dispose()


def test_el_tope_si_frena(client):
    """Probar los proveedores de IA, seis veces por minuto: la séptima ya no llega a la
    IA, responde 429."""
    respuestas = [client.get("/gobierno-ia/probar-proveedores").status_code for _ in range(7)]
    assert all(r != 429 for r in respuestas[:6]), respuestas
    assert respuestas[6] == 429, respuestas
