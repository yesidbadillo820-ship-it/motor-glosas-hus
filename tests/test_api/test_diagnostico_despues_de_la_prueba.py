"""«Diagnóstico» después de la prueba y error.

13-11-2026 (PN-37). Yesid: «arregla todo lo de sugerencias y todo lo que salga
en los botones que hacen falta». Lo que salió al probar «Diagnóstico», y aquí
se vigila que no vuelva:

- el gasto de la IA le contestaba también a coordinación, con los modelos y el
  correo de quien gastó (el proveedor y el modelo solo los ve administración);
- las fechas viajaban sin zona y la pantalla las corría 5 horas;
- las tarjetas hablaban en clave («build hace 0.8h», «Rate limit hit», «sin
  fallback»), de «vos» y de «tú» («esperá 60s», «Agrega clave», «cerrá»), y sin
  tildes («juridico», «dictamenes»);
- con Gemini sin crédito (así estaba el PC el 09-11) la tarjeta decía «Ping
  HTTP 402» y el texto crudo del proveedor.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import AICallRecord, EnvioCorreoRecord, UsuarioRecord

# «vos» y «tú»: en el motor se le habla de «usted» a quien lo usa.
DE_VOS_O_DE_TU = re.compile(
    r"\b(cerrá|volvé|reiniciá|esperá|cambiás|querés|podés|tenés|mirá|"
    r"cierres|agrega|revisa|tu balance|tus)\b",
    re.I,
)


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


def _persona(n: int, correo: str, nombre: str, rol: str) -> UsuarioRecord:
    return UsuarioRecord(id=n, email=correo, nombre=nombre, rol=rol, activo=1)


@pytest.fixture
def entrar(db_session):
    from app.api.deps import get_usuario_actual
    from app.main import app

    def _como(rol: str) -> TestClient:
        quien = _persona(90, f"{rol.lower()}@ejemplo.test", f"Cuenta {rol}", rol)
        app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
        app.dependency_overrides[get_usuario_actual] = lambda: quien
        return TestClient(app)

    yield _como
    app.dependency_overrides.clear()


# ─── El gasto de la IA ─────────────────────────────────────────────────────


def _llamada(db, **campos) -> AICallRecord:
    base = dict(
        creado_en=datetime.now(timezone.utc) - timedelta(days=2),
        proveedor="groq",
        modelo="modelo-de-prueba",
        input_tokens=1000,
        output_tokens=200,
        cost_usd=0.05,
    )
    base.update(campos)
    fila = AICallRecord(**base)
    db.add(fila)
    db.commit()
    return fila


@pytest.mark.parametrize("rol", ["COORDINADOR", "AUDITOR", "VIEWER"])
def test_el_gasto_de_la_ia_es_solo_de_administracion(entrar, rol):
    """Le contestaba a coordinación, con los modelos y los correos."""
    r = entrar(rol).get("/sistema/metricas-ia/billing-forense")
    assert r.status_code == 403


def test_el_gasto_dice_quien_por_su_nombre_y_la_hora_con_su_zona(entrar, db_session):
    db_session.add(_persona(1, "gestora@ejemplo.test", "Gestora de Prueba", "AUDITOR"))
    db_session.commit()
    _llamada(db_session, user_email="Gestora@ejemplo.test", cost_usd=0.30, glosa_id=7)
    _llamada(db_session, user_email="yanoesta@ejemplo.test", cost_usd=0.20)
    _llamada(db_session, user_email=None, cost_usd=0.10)

    r = entrar("SUPER_ADMIN").get("/sistema/metricas-ia/billing-forense", params={"dias": 30})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["total_calls"] == 3
    assert d["total_cost_usd"] == pytest.approx(0.60)
    assert d["cost_en_glosas"] == pytest.approx(0.30)
    caras = d["top_calls_caras"]
    assert [c["quien"] for c in caras] == ["Gestora de Prueba", "yanoesta", "el motor, solo"]
    assert all(c["creado_en"].endswith("+00:00") for c in caras)


def test_el_consejo_del_gasto_va_de_usted_y_con_tildes(entrar, db_session):
    _llamada(db_session)
    tip = entrar("SUPER_ADMIN").get("/sistema/metricas-ia/billing-forense").json()["tip"]
    assert not DE_VOS_O_DE_TU.search(tip), tip
    assert "más caras" in tip and "problematicas" not in tip


def test_el_gasto_sin_ninguna_llamada_no_revienta(entrar):
    d = entrar("SUPER_ADMIN").get("/sistema/metricas-ia/billing-forense").json()
    assert d["total_calls"] == 0 and d["top_calls_caras"] == []
    assert d["cost_promedio_call"] == 0


# ─── Correos enviados ──────────────────────────────────────────────────────


def test_los_correos_traen_la_fecha_con_su_zona(entrar, db_session):
    db_session.add(
        EnvioCorreoRecord(
            destinatario="gestora@ejemplo.test",
            asunto="Prueba",
            contexto="recepcion",
            aceptado=0,
            error="El servidor no tiene correo configurado",
            creado_en=datetime(2026, 11, 9, 20, 20, 50),
        )
    )
    db_session.commit()
    d = entrar("SUPER_ADMIN").get("/admin/correos-recientes").json()
    assert d["fallidos"] == 1
    assert d["envios"][0]["cuando"] == "2026-11-09T20:20:50+00:00"


# ─── Las tarjetas ──────────────────────────────────────────────────────────


class _SinBase:
    def query(self, *a, **k):
        raise RuntimeError("sin base")


def _tarjetas(monkeypatch, *, stats=None, db=None) -> dict:
    from app.api.deps import get_admin
    from app.api.routers import diagnostico
    from app.services import soportes_autodiscovery_service as svc

    class _Idx:
        def stats(self):
            return stats or {
                "facturas_indexadas": 6,
                "archivos_indexados": 31,
                "construyendo": False,
                "construido_hace_seg": 600,
            }

    monkeypatch.setattr(svc, "get_indexer", lambda: _Idx())
    diagnostico._PING_CACHE.clear()

    app = FastAPI()
    app.include_router(diagnostico.router)
    app.dependency_overrides[get_admin] = lambda: _persona(
        1, "a@ejemplo.test", "Admin", "SUPER_ADMIN"
    )
    app.dependency_overrides[get_db] = lambda: db or _SinBase()
    with TestClient(app) as c:
        r = c.get("/admin/diagnostico")
    assert r.status_code == 200, r.text
    return r.json()["secciones"]


@pytest.fixture
def sin_claves(monkeypatch):
    for nombre in ("ANTHROPIC_API_KEY", "GROQ_API_KEY", "GEMINI_API_KEY", "SENTRY_DSN"):
        monkeypatch.delenv(nombre, raising=False)
    monkeypatch.delenv("POSTHOG_API_KEY", raising=False)


@pytest.mark.parametrize(
    "segundos, dice",
    [
        (600, "La última revisión del servidor fue hace menos de una hora."),
        (9000, "La última revisión del servidor fue hace 2,5 horas."),
        (23 * 3600, "La última revisión del servidor fue hace 23,0 horas."),
    ],
)
def test_el_indice_de_soportes_dice_cuando_se_reviso_en_claro(
    monkeypatch, sin_claves, segundos, dice
):
    """Decía «6 facturas, 31 archivos, build hace 0.8h»."""
    s = _tarjetas(
        monkeypatch,
        stats={
            "facturas_indexadas": 6,
            "archivos_indexados": 31,
            "construyendo": False,
            "construido_hace_seg": segundos,
        },
    )["soportes_indexer"]
    assert s["estado"] == "ok"
    assert s["mensaje"] == "6 facturas y 31 archivos en el índice. " + dice


def test_sin_las_claves_las_tarjetas_dicen_que_falta_y_para_que_sirve(monkeypatch, sin_claves):
    s = _tarjetas(monkeypatch)
    assert s["groq"]["estado"] == "warning"
    assert s["groq"]["mensaje"].startswith("Falta la clave de Groq (GROQ_API_KEY")
    assert s["gemini"]["estado"] == "warning"
    assert s["gemini"]["mensaje"].startswith("Falta la clave de Gemini (GEMINI_API_KEY")
    assert "solo lee los PDF escaneados" in s["gemini"]["mensaje"]
    assert s["anthropic"]["estado"] == "error"
    for cual in ("groq", "gemini", "anthropic"):
        assert "fallback" not in s[cual]["mensaje"].lower()
        assert not DE_VOS_O_DE_TU.search(s[cual]["mensaje"]), s[cual]["mensaje"]


class _Respuesta:
    def __init__(self, codigo: int, cuerpo: dict | None = None, texto: str = ""):
        self.status_code = codigo
        self._cuerpo = cuerpo or {}
        self.text = texto or str(self._cuerpo)

    def json(self):
        return self._cuerpo


@pytest.mark.parametrize(
    "codigo, cuerpo, estado, dice",
    [
        (200, {}, "ok", "La clave sirve y Claude contestó."),
        (401, {}, "error", "Anthropic rechazó la clave (HTTP 401)"),
        (429, {}, "warning", "Anthropic pidió esperar: se llegó al límite de uso (HTTP 429)"),
        (529, {}, "warning", "Anthropic está saturado (HTTP 529). Es temporal."),
        (
            400,
            {"error": {"message": "Your credit balance is too low"}},
            "error",
            "La cuenta de Anthropic no tiene saldo.",
        ),
        (500, {}, "warning", "Anthropic contestó algo inesperado (HTTP 500)."),
    ],
)
def test_la_tarjeta_de_anthropic_habla_en_claro(
    monkeypatch, sin_claves, codigo, cuerpo, estado, dice
):
    """Decía «API key OK · ping exitoso», «Rate limit hit (429) — esperá 60s» y
    «Anthropic overloaded (529) — temporal»."""
    from app.api.routers import diagnostico

    monkeypatch.setenv("ANTHROPIC_API_KEY", "clave-de-mentira-para-la-prueba")
    monkeypatch.setattr(diagnostico, "postear_sync", lambda *a, **k: _Respuesta(codigo, cuerpo))
    s = _tarjetas(monkeypatch)["anthropic"]
    assert s["estado"] == estado
    assert dice in s["mensaje"], s["mensaje"]
    assert not DE_VOS_O_DE_TU.search(s["mensaje"]), s["mensaje"]
    for en_clave in ("ping", "Rate limit", "overloaded", "API key OK"):
        assert en_clave not in s["mensaje"], s["mensaje"]
    assert "clave-de-mentira" not in str(s), "la clave no viaja a la pantalla"
    assert s["data"]["clave"] == "CONFIGURADA"


def test_si_no_se_puede_probar_a_anthropic_se_dice(monkeypatch, sin_claves):
    from app.api.routers import diagnostico

    def _se_cae(*a, **k):
        raise OSError("[WinError 10054] conexión cerrada")

    monkeypatch.setenv("ANTHROPIC_API_KEY", "clave-de-mentira-para-la-prueba")
    monkeypatch.setattr(diagnostico, "postear_sync", _se_cae)
    s = _tarjetas(monkeypatch)["anthropic"]
    assert s["estado"] == "warning"
    assert s["mensaje"].startswith("No se pudo probar a Anthropic:")


@pytest.mark.parametrize(
    "codigo, estado, dice",
    [
        (200, "ok", "La clave sirve y Gemini ("),
        (402, "warning", "Gemini no tiene crédito (HTTP 402)."),
        (403, "error", "Gemini rechazó la clave (HTTP 403)"),
        (429, "warning", "Gemini pidió esperar: se llegó al límite del plan gratis (HTTP 429)"),
        (503, "warning", "Gemini contestó algo inesperado (HTTP 503)"),
    ],
)
def test_la_tarjeta_de_gemini_habla_en_claro(monkeypatch, sin_claves, codigo, estado, dice):
    """Con Gemini sin crédito (el PC, 09-11-2026) decía «Ping HTTP 402: {…}»."""
    import httpx

    class _Cliente:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def post(self, *a, **k):
            return _Respuesta(codigo, texto='{"error": "texto crudo del proveedor"}')

    monkeypatch.setenv("GEMINI_API_KEY", "clave-de-mentira-de-gemini")
    monkeypatch.setattr(httpx, "Client", _Cliente)
    s = _tarjetas(monkeypatch)["gemini"]
    assert s["estado"] == estado
    assert dice in s["mensaje"], s["mensaje"]
    assert not s["mensaje"].startswith("Ping")
    assert "Rate limit" not in s["mensaje"] and "tier" not in s["mensaje"]
    if codigo == 402:
        assert "solo de Claude" in s["mensaje"]
        assert "texto crudo" not in s["mensaje"], "sin crédito no hace falta el volcado"
    assert "clave-de-mentira" not in str(s)


def test_groq_con_clave_dice_principal_y_respaldo(monkeypatch, sin_claves):
    monkeypatch.setenv("GROQ_API_KEY", "clave-de-mentira-de-groq")
    s = _tarjetas(monkeypatch)["groq"]
    assert s["estado"] == "ok"
    assert s["mensaje"].startswith("La clave está configurada · Principal: ")
    assert "Fallback" not in s["mensaje"] and "fallback" not in s["mensaje"]
    assert "Primario" not in s["mensaje"]
    assert "clave-de-mentira" not in str(s)


def test_la_base_los_lotes_las_clausulas_y_la_carpeta_en_claro(
    monkeypatch, sin_claves, db_session, tmp_path
):
    monkeypatch.setenv("DATABASE_URL", "sqlite:///la-del-motor.db")
    monkeypatch.setenv("SOPORTES_ROOT", str(tmp_path))
    s = _tarjetas(monkeypatch, db=db_session)
    assert s["base_de_datos"]["mensaje"] == (
        "Base propia del motor (SQLite) conectada · 0 glosas, 0 cuentas y 0 contratos"
    )
    assert s["lotes_importacion"]["mensaje"] == (
        "0 importación(es) por lotes en los últimos 7 días; 0 procesándose ahora."
    )
    assert s["clausulas_contratos"]["mensaje"] == (
        "0 cláusulas guardadas; 0 contrato(s) tienen su PDF subido."
    )
    carpeta = s["volumen_fly"]["mensaje"]
    assert carpeta.startswith(f"El motor llega a la carpeta de los soportes ({tmp_path}). Quedan ")
    assert re.search(r"Quedan \d+,\d GB libres en ese disco\.$", carpeta), carpeta
    for texto in (v["mensaje"] for v in s.values()):
        assert "PROCESANDO" not in texto and "Volumen de datos montado" not in texto


def test_si_la_carpeta_de_soportes_no_existe_se_dice_donde_se_configura(
    monkeypatch, sin_claves, tmp_path
):
    monkeypatch.setenv("SOPORTES_ROOT", str(tmp_path / "no-existe"))
    s = _tarjetas(monkeypatch)["volumen_fly"]
    assert s["estado"] == "error"
    assert "No se llega a la carpeta de datos" in s["mensaje"]


# ─── La tarjeta «Motor» ────────────────────────────────────────────────────


def _motor(monkeypatch, vivos: list[dict], desajustes: list[dict] | None = None) -> dict:
    from app.services import motor_proceso as mp

    monkeypatch.setattr(mp, "motores_vivos", lambda: vivos)
    monkeypatch.setattr(mp, "claves_desajustadas", lambda *a, **k: desajustes or [])
    monkeypatch.setattr(
        mp,
        "claves_en_uso",
        lambda: {"groq": "", "anthropic": "", "gemini": "", "principal": "groq"},
    )
    return mp.estado_motor()


@pytest.mark.parametrize(
    "vivos, desajustes, estado",
    [
        (
            [
                {"pid": 1, "puerto": "8080", "soy_yo": True},
                {"pid": 2, "puerto": "8080", "soy_yo": False},
            ],
            None,
            "error",
        ),
        (
            [
                {"pid": 1, "puerto": "8080", "soy_yo": True},
                {"pid": 2, "puerto": "8000", "soy_yo": False},
            ],
            None,
            "warning",
        ),
        (
            [{"pid": 1, "puerto": "8080", "soy_yo": True}],
            [{"clave": "GROQ_API_KEY", "en_uso": "aaaa", "en_el_archivo": "bbbb"}],
            "error",
        ),
    ],
)
def test_la_tarjeta_del_motor_habla_de_usted(monkeypatch, vivos, desajustes, estado):
    """Decía «cerrá la ventana», «volvé a abrirla», «Cerrá el sobrante», «NO lo
    cierres» y «Si cambiás el archivo»."""
    est = _motor(monkeypatch, vivos, desajustes)
    assert est["estado"] == estado
    assert not DE_VOS_O_DE_TU.search(est["mensaje"]), est["mensaje"]


# ─── Estado de IAs ─────────────────────────────────────────────────────────


def test_lo_que_se_dice_de_cada_ia_va_con_tildes_y_en_claro(entrar, monkeypatch):
    for nombre in ("ANTHROPIC_API_KEY", "GROQ_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.delenv(nombre, raising=False)
    r = entrar("SUPER_ADMIN").get("/ia-status/proveedores")
    assert r.status_code == 200, r.text
    for p in r.json()["proveedores"]:
        textos = " ".join(str(p[k]) for k in ("rol", "fortaleza", "tier", "rate_limit"))
        for mal in (
            "dictamenes",
            "juridico",
            "redaccion",
            "creditos",
            "rapido",
            "fallback",
            "PRIMARIO",
            "Free",
            "RPM",
            "RPD",
            "bestial",
            "pdf_service",
        ):
            assert mal not in textos, f"{p['clave']}: «{mal}» en «{textos}»"
        assert "api_key_prefix" not in p or p["api_key_prefix"] is None
        assert p["clave"] in ("anthropic", "gemini", "groq")


def test_sin_claves_la_prueba_de_las_ia_no_sale_a_internet_y_lo_dice(entrar, monkeypatch):
    from app.core.config import get_settings

    cfg = get_settings()
    for campo in ("anthropic_api_key", "groq_api_key", "gemini_api_key"):
        monkeypatch.setattr(cfg, campo, "", raising=False)
    r = entrar("SUPER_ADMIN").get("/ia-status/health-check")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["todos_ok"] is False and d["alguno_ok"] is False
    for cual in ("anthropic", "gemini", "groq"):
        assert d["proveedores"][cual] == {"ok": False, "error": "no tiene clave configurada"}
