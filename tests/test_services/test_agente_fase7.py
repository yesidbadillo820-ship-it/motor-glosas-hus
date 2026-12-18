"""Fase 7 del agente de IA (18-12-2026): lo que le faltaba frente al prompt maestro.

Yesid preguntó «de lo que le había pedido ya está todo hecho?» y faltaban cinco cosas del
«PROMPT MAESTRO — AGENTE DE IA DEL MOTOR DE GLOSAS HUS»:

1. El tono, fijo en el código del agente («conciliador»). Sección 11: «debe ser configurable
   si el sistema ya tiene preferencias de tono; no fijes “conciliador/defender” en el código
   del agente». Ahora sale de `AGENTE_TONO` o, si no, del mismo tono con que re-analiza el
   motor. El agente siempre defiende (MG-25): eso no se configura.
2. La clave de idempotencia (sección 18): «repetir la misma petición devuelve el mismo
   trabajo, no crea otro». Cabecera `Idempotency-Key`; la pantalla la manda.
3. La ruta `POST /agente/glosas/{glosa_id}/analizar` (sección 17), por detrás.
4. Los tokens de cada paso (sección 3.13): los de Claude y los de Groq.
5. El redactor no recibía lo que el agente comprobó (sección 11): ahora lo recibe, del
   argumento más fuerte al más débil, y el análisis de siempre no cambia.
"""

from __future__ import annotations

import asyncio
import inspect
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core import cuenta_de_tokens
from app.database import Base, registrar_pragmas_sqlite
from app.models.db import AgentePasoRecord, AgenteTrabajoRecord, GlosaRecord, UsuarioRecord
from app.services.agente import argumentos, config, ejecutor, herramientas, orquestador, repositorio
from app.services.agente.modelos import Argumento

RAIZ = Path(__file__).resolve().parents[2]
RESPUESTA = "<p>" + "ESE HUS NO ACEPTA LA GLOSA Y SUSTENTA SU RESPUESTA. " * 8 + "</p>"
COORDINACION = "coordinacion@prueba.local"
OTRA = "otra@prueba.local"


# ─── El entorno ──────────────────────────────────────────────────────────────────


@pytest.fixture
def Sesion(tmp_path):
    eng = create_engine(
        f"sqlite:///{tmp_path / 'agente7.db'}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )
    registrar_pragmas_sqlite(eng)
    Base.metadata.create_all(eng)
    fabrica = sessionmaker(bind=eng, autocommit=False, autoflush=False)
    s = fabrica()
    s.add_all(
        [
            UsuarioRecord(
                email=COORDINACION,
                nombre="Coordinación de prueba",
                rol="COORDINADOR",
                activo=1,
                must_change_password=0,
            ),
            UsuarioRecord(
                email=OTRA,
                nombre="Otra persona",
                rol="COORDINADOR",
                activo=1,
                must_change_password=0,
            ),
        ]
    )
    s.commit()
    s.close()
    yield fabrica
    eng.dispose()


def _usuario(Sesion, email=COORDINACION) -> UsuarioRecord:
    s = Sesion()
    try:
        u = s.query(UsuarioRecord).filter(UsuarioRecord.email == email).one()
        s.expunge(u)
        return u
    finally:
        s.close()


def _crear_glosa(Sesion, **kw) -> int:
    campos = dict(
        eps="ENTIDAD FICTICIA",
        factura="HUS000123456",
        codigo_glosa="TA0201",
        valor_objetado=120000.0,
        valor_aceptado=0.0,
        etapa="RESPUESTA A GLOSA",
        estado="RADICADA",
        workflow_state="RADICADA",
        dictamen=None,
        texto_glosa_original="TA0201 TARIFAS: SE OBJETA EL MAYOR VALOR DE LA CONSULTA 890201.",
        auditor_email=COORDINACION,
        fecha_recepcion=datetime.now(timezone.utc),
    )
    campos.update(kw)
    s = Sesion()
    try:
        g = GlosaRecord(**campos)
        s.add(g)
        s.commit()
        return g.id
    finally:
        s.close()


def _con_soportes(monkeypatch):
    monkeypatch.setattr(
        orquestador,
        "revisar_soportes",
        lambda _db, _g: {
            "estado": "listo",
            "total": 2,
            "exigidos": 1,
            "citados": 0,
            "exige": ["la historia clínica"],
            "tipos": ["historia_clinica", "rips"],
            "construyendo": False,
            "motivo": None,
            "sin_servidor": None,
        },
    )


def _analisis(monkeypatch, *, tokens=None):
    """El re-análisis del motor, de mentira y en modo borrador. Con `tokens`, como si el
    análisis hubiera hablado con Claude (lo que suma `gasto_de_claude.anotar`)."""
    llamadas = []

    async def _impl(glosa_id, peticion, db, _usuario, **kwargs):
        llamadas.append({"peticion": peticion, **kwargs})
        if tokens:
            cuenta_de_tokens.sumar(*tokens)
        g = db.get(GlosaRecord, glosa_id)
        g.dictamen = RESPUESTA
        g.modelo_ia = "modelo-de-prueba"
        g.estado = "RESPONDIDA"
        g.workflow_state = "BORRADOR"
        from app.services import veredicto_guardado

        veredicto_guardado.guardar(
            g,
            SimpleNamespace(
                bloqueado_para_radicar=False,
                motivos_bloqueo=[],
                faltan_datos=[],
                soportes_citados=None,
            ),
            RESPUESTA,
        )
        return {"glosa_id": glosa_id, "modelo_ia": "modelo-de-prueba", "tono": peticion.tono}

    import app.api.routers.glosas as glosas_router

    monkeypatch.setattr(glosas_router, "_reanalizar_impl", _impl)
    return llamadas


def _preparar(Sesion, gid, *, email=COORDINACION, clave=None):
    s = Sesion()
    try:
        return asyncio.run(orquestador.preparar_glosa(s, gid, _usuario(Sesion, email), clave=clave))
    finally:
        s.close()


# ─── 1. El tono ─────────────────────────────────────────────────────────────────


class TestElTono:
    def test_sin_configurar_es_el_mismo_del_re_analisis(self, monkeypatch):
        from app.api.routers.glosas import ReanalizarRequest

        monkeypatch.delenv("AGENTE_TONO", raising=False)
        assert config.tono() == ReanalizarRequest.model_fields["tono"].default

    @pytest.mark.parametrize("valor", ["firme", "NEUTRAL", " conciliador "])
    def test_se_configura_con_agente_tono(self, monkeypatch, valor):
        monkeypatch.setenv("AGENTE_TONO", valor)
        assert config.tono() == valor.strip().lower()

    def test_un_tono_que_el_motor_no_tiene_no_cuenta(self, monkeypatch):
        monkeypatch.setenv("AGENTE_TONO", "agresivo")
        assert config.tono() in config.TONOS
        assert config.tono() != "agresivo"

    def test_el_codigo_del_agente_ya_no_fija_el_tono(self):
        fuente = inspect.getsource(herramientas.redactar_dictamen)
        assert 'tono="conciliador"' not in fuente
        assert "config.tono()" in fuente

    def test_el_agente_siempre_defiende(self):
        """MG-25: «NADA SE ACEPTA A MENOS QUE YO LE DE AL MOTOR QUE SE ACEPTA»."""
        assert config.MODO_RESPUESTA == "defender"

    def test_el_redactor_recibe_el_tono_y_el_plan(self, monkeypatch):
        monkeypatch.setenv("AGENTE_TONO", "firme")
        llamadas = []

        async def _impl(glosa_id, peticion, db, usuario, **kwargs):
            llamadas.append((peticion, kwargs))
            return {"tono": peticion.tono}

        import app.api.routers.glosas as glosas_router

        monkeypatch.setattr(glosas_router, "_reanalizar_impl", _impl)
        ctx = SimpleNamespace(glosa=SimpleNamespace(id=7), db=None, usuario=None)
        r = asyncio.run(herramientas.redactar_dictamen(ctx, plan="  EL PLAN  "))
        peticion, kwargs = llamadas[0]
        assert peticion.tono == "firme"
        assert peticion.modo_respuesta == "defender"
        assert kwargs["modo_borrador"] is True
        assert kwargs["plan_del_agente"] == "EL PLAN"
        assert herramientas._resumen_redaccion(r)["tono"] == "firme"

    def test_sin_plan_va_none(self, monkeypatch):
        llamadas = []

        async def _impl(glosa_id, peticion, db, usuario, **kwargs):
            llamadas.append(kwargs)
            return {}

        import app.api.routers.glosas as glosas_router

        monkeypatch.setattr(glosas_router, "_reanalizar_impl", _impl)
        ctx = SimpleNamespace(glosa=SimpleNamespace(id=7), db=None, usuario=None)
        asyncio.run(herramientas.redactar_dictamen(ctx))
        assert llamadas[0]["plan_del_agente"] is None


# ─── 4. Los tokens de cada paso ──────────────────────────────────────────────────


class TestLosTokens:
    def test_la_cuenta_suma_lo_que_corre_adentro(self):
        with cuenta_de_tokens.contar_tokens() as cuenta:
            cuenta_de_tokens.sumar(100, 20)
            cuenta_de_tokens.sumar(50, 5)
        assert cuenta == {"entrada": 150, "salida": 25, "llamadas": 2}
        assert cuenta_de_tokens.de_la_cuenta(cuenta) == (150, 25)

    def test_fuera_de_una_cuenta_no_pasa_nada(self):
        cuenta_de_tokens.sumar(100, 20)  # no revienta ni suma en ninguna parte

    def test_sin_llamadas_queda_sin_dato_no_en_cero(self):
        with cuenta_de_tokens.contar_tokens() as cuenta:
            pass
        assert cuenta_de_tokens.de_la_cuenta(cuenta) == (None, None)

    def test_la_cuenta_viaja_a_una_tarea_que_nace_adentro(self):
        async def _ia():
            cuenta_de_tokens.sumar(7, 3)

        async def _correr():
            with cuenta_de_tokens.contar_tokens() as cuenta:
                await asyncio.wait_for(_ia(), 5)
            return cuenta

        assert cuenta_de_tokens.de_la_cuenta(asyncio.run(_correr())) == (7, 3)

    def test_dos_cuentas_a_la_vez_no_se_mezclan(self):
        async def _trabajo(n):
            with cuenta_de_tokens.contar_tokens() as cuenta:
                await asyncio.sleep(0)
                cuenta_de_tokens.sumar(n, n)
                await asyncio.sleep(0)
            return cuenta_de_tokens.de_la_cuenta(cuenta)

        async def _los_dos():
            return await asyncio.gather(_trabajo(10), _trabajo(20))

        assert asyncio.run(_los_dos()) == [(10, 10), (20, 20)]

    def test_lo_anotado_de_claude_entra_a_la_cuenta(self, monkeypatch):
        from app.services import gasto_de_claude

        respuesta = SimpleNamespace(
            status_code=200,
            json=lambda: {
                "usage": {
                    "input_tokens": 1000,
                    "cache_creation_input_tokens": 200,
                    "cache_read_input_tokens": 300,
                    "output_tokens": 400,
                }
            },
        )
        with cuenta_de_tokens.contar_tokens() as cuenta:
            gasto_de_claude.anotar({"model": "claude-de-prueba"}, respuesta, 10)
        assert cuenta_de_tokens.de_la_cuenta(cuenta) == (1500, 400)

    def test_lo_que_gasta_groq_tambien_entra(self, monkeypatch):
        """Groq es la IA principal del motor: sin esto, el paso quedaba sin dato."""
        import app.services.glosa_service as gs

        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        monkeypatch.setattr(gs, "_buscar_cache_ia_db", lambda clave: None)
        monkeypatch.setattr(gs, "_guardar_cache_ia_db", lambda *a, **k: None)
        svc = gs.GlosaService(groq_api_key="gsk_test", anthropic_api_key=None, primary_ai="groq")

        class _Completions:
            async def create(self, **kwargs):
                return SimpleNamespace(
                    choices=[
                        SimpleNamespace(
                            message=SimpleNamespace(
                                content="<argumento>NO SE ACEPTA LA GLOSA.</argumento>"
                            ),
                            finish_reason="stop",
                        )
                    ],
                    usage=SimpleNamespace(prompt_tokens=900, completion_tokens=150),
                )

        svc.groq = SimpleNamespace(chat=SimpleNamespace(completions=_Completions()))

        async def _correr():
            with cuenta_de_tokens.contar_tokens() as cuenta:
                await svc._llamar_groq_con_retry("sys", "user")
            return cuenta

        assert cuenta_de_tokens.de_la_cuenta(asyncio.run(_correr())) == (900, 150)

    def test_el_paso_del_borrador_guarda_sus_tokens(self, Sesion, monkeypatch):
        gid = _crear_glosa(Sesion)
        _con_soportes(monkeypatch)
        _analisis(monkeypatch, tokens=(1200, 300))
        _preparar(Sesion, gid)
        s = Sesion()
        try:
            pasos = {
                p.herramienta: p
                for p in s.query(AgentePasoRecord).order_by(AgentePasoRecord.orden).all()
            }
        finally:
            s.close()
        assert pasos["redactar_dictamen"].tokens_entrada == 1200
        assert pasos["redactar_dictamen"].tokens_salida == 300
        # Los pasos que no llaman a la IA quedan sin dato, no en cero.
        assert pasos["leer_glosa"].tokens_entrada is None

    def test_el_ejecutor_anota_none_si_nadie_hablo_con_claude(self):
        paso = {}

        class _Falso(ejecutor.Ejecutor):
            def __init__(self):
                self.pasos = []
                self._volcados = 0

        e = _Falso()
        e._anotar("leer_glosa", None, {}, "ok", 0.0, resultado=None, cuenta={"llamadas": 0})
        paso = e.pasos[-1]
        assert paso["tokens_entrada"] is None and paso["tokens_salida"] is None


# ─── 2. La clave de idempotencia ─────────────────────────────────────────────────


class TestLaClave:
    def test_el_mismo_pedido_devuelve_el_mismo_trabajo(self, Sesion, monkeypatch):
        gid = _crear_glosa(Sesion)
        _con_soportes(monkeypatch)
        llamadas = _analisis(monkeypatch)
        primero = _preparar(Sesion, gid, clave="pedido-de-prueba-1")
        trabajo_id = primero["resultado"]["trabajo_id"]
        segundo = _preparar(Sesion, gid, clave="pedido-de-prueba-1")
        assert segundo["repetida"] is True
        assert segundo["estado"] == "repetida"
        assert segundo["resultado"]["trabajo_id"] == trabajo_id
        assert len(llamadas) == 1, "no vuelve a gastar la IA"
        s = Sesion()
        try:
            assert s.query(AgenteTrabajoRecord).count() == 1
        finally:
            s.close()

    def test_mientras_corre_dice_que_ya_esta_corriendo(self, Sesion):
        gid = _crear_glosa(Sesion)
        s = Sesion()
        try:
            g = s.get(GlosaRecord, gid)
            t = repositorio.reclamar(
                s, g, _usuario(Sesion), modo="asistido", clave="pedido-en-curso-1"
            )
            r = orquestador._lo_ya_pedido(s, _usuario(Sesion), "pedido-en-curso-1")
        finally:
            s.close()
        assert r["estado"] == "en_curso"
        assert r["resultado"]["trabajo_id"] == t.id

    def test_la_clave_de_otra_persona_no_le_devuelve_nada(self, Sesion):
        gid = _crear_glosa(Sesion)
        s = Sesion()
        try:
            g = s.get(GlosaRecord, gid)
            repositorio.reclamar(s, g, _usuario(Sesion), modo="asistido", clave="pedido-ajeno-1")
            assert repositorio.el_de_la_clave(s, _usuario(Sesion, OTRA), "pedido-ajeno-1") is None
            assert repositorio.el_de_la_clave(s, _usuario(Sesion), None) is None
        finally:
            s.close()

    def test_sin_clave_todo_sigue_como_antes(self, Sesion, monkeypatch):
        gid = _crear_glosa(Sesion)
        _con_soportes(monkeypatch)
        _analisis(monkeypatch)
        r = _preparar(Sesion, gid)
        assert "repetida" not in r
        s = Sesion()
        try:
            assert s.query(AgenteTrabajoRecord).one().clave_idempotencia is None
        finally:
            s.close()

    def test_siguiente_repetido_no_toma_otra_glosa(self, Sesion, monkeypatch):
        a = _crear_glosa(Sesion, factura="HUS000000111")
        b = _crear_glosa(Sesion, factura="HUS000000222")
        _con_soportes(monkeypatch)
        llamadas = _analisis(monkeypatch)
        usuario = _usuario(Sesion)

        def _siguiente(clave):
            s = Sesion()
            try:
                return asyncio.run(orquestador.preparar_siguiente(s, usuario, clave=clave))
            finally:
                s.close()

        primero = _siguiente("siguiente-de-prueba-1")
        segundo = _siguiente("siguiente-de-prueba-1")
        assert segundo["repetida"] is True
        assert segundo["glosa_id"] == primero["glosa_id"]
        assert len(llamadas) == 1
        tercero = _siguiente("siguiente-de-prueba-2")
        assert {primero["glosa_id"], tercero["glosa_id"]} == {a, b}

    def test_dos_pedidos_iguales_a_la_vez_dan_un_solo_trabajo(self, Sesion, monkeypatch):
        """El mismo pedido llegó dos veces casi a la vez: el otro ya guardó su trabajo con
        esa clave y el índice único frena este. Contesta con ese trabajo, no con «ya hay un
        trabajo preparando esta glosa», y «siguiente» no sigue con la próxima glosa."""
        a = _crear_glosa(Sesion, factura="HUS000000555")
        b = _crear_glosa(Sesion, factura="HUS000000666")
        _con_soportes(monkeypatch)
        llamadas = _analisis(monkeypatch)
        usuario = _usuario(Sesion)
        clave = "a-la-vez-0001"
        s = Sesion()
        try:
            primero = repositorio.reclamar(
                s, s.get(GlosaRecord, a), usuario, modo="asistido", clave=clave
            )
            primero_id = primero.id
            # Sin la mirada del principio (el otro aún no había guardado su trabajo).
            una = asyncio.run(orquestador._preparar_glosa(s, b, usuario, clave=clave))
            original = orquestador._lo_ya_pedido
            vistas = []

            def la_primera_no_lo_ve(*args):
                vistas.append(args)
                return None if len(vistas) == 1 else original(*args)

            monkeypatch.setattr(orquestador, "_lo_ya_pedido", la_primera_no_lo_ve)
            siguiente = asyncio.run(orquestador.preparar_siguiente(s, usuario, clave=clave))
            assert s.query(AgenteTrabajoRecord).count() == 1
        finally:
            s.close()
        for r in (una, siguiente):
            assert r["repetida"] is True
            assert r["resultado"]["trabajo_id"] == primero_id
        assert llamadas == [], "no gasta la IA"

    def test_la_base_no_deja_repetir_la_clave_de_una_persona(self, Sesion):
        a = _crear_glosa(Sesion, factura="HUS000000333")
        b = _crear_glosa(Sesion, factura="HUS000000444")
        s = Sesion()
        try:
            u = _usuario(Sesion)
            assert repositorio.reclamar(
                s, s.get(GlosaRecord, a), u, modo="asistido", clave="k-0001"
            )
            assert (
                repositorio.reclamar(s, s.get(GlosaRecord, b), u, modo="asistido", clave="k-0001")
                is None
            )
        finally:
            s.close()

    def test_la_migracion_agrega_la_columna_y_su_indice(self):
        texto = (
            RAIZ / "alembic/versions/agente_clave_18122026_clave_de_idempotencia.py"
        ).read_text(encoding="utf-8")
        assert (
            'down_revision: Union[str, Sequence[str], None] = "agente_lotes_entidad_18122026"'
            in texto
        )
        assert "clave_idempotencia" in texto and "ux_agente_trabajos_clave" in texto


# ─── 3. La ruta del prompt maestro y la cabecera ────────────────────────────────


class TestLasRutas:
    def test_la_ruta_analizar_existe_y_es_la_misma_de_preparar(self):
        from app.api.routers import agente_bandeja as rutas

        caminos = {r.path: r.endpoint for r in rutas.router_glosas.routes}
        assert caminos == {"/agente/glosas/{glosa_id:int}/analizar": rutas.preparar_glosa}

    def test_la_ruta_analizar_corre_por_detras(self):
        from app.core.por_detras import RUTAS_SIEMPRE_POR_DETRAS

        assert RUTAS_SIEMPRE_POR_DETRAS["POST"].match("/agente/glosas/123/analizar")
        assert not RUTAS_SIEMPRE_POR_DETRAS["POST"].match("/agente/glosas/123")

    def test_la_ruta_esta_incluida_en_el_motor(self):
        from app.main import app

        assert any(
            getattr(r, "path", "") == "/agente/glosas/{glosa_id:int}/analizar" for r in app.routes
        )

    @pytest.mark.parametrize("ruta", ["preparar_siguiente", "preparar_glosa"])
    def test_las_dos_rutas_reciben_la_clave(self, ruta):
        from app.api.routers import agente_bandeja as rutas

        parametro = inspect.signature(getattr(rutas, ruta)).parameters["clave"]
        assert parametro.default.alias == "Idempotency-Key"

    def test_la_pantalla_manda_la_clave_y_usa_la_ruta_nueva(self):
        js = (RAIZ / "static/v2/v2-agente.js").read_text(encoding="utf-8")
        assert "'Idempotency-Key'" in js
        assert "'/agente/glosas/' + id + '/analizar'" in js
        # La clave se cambia cuando el motor contesta; si no contestó, se guarda.
        assert "delete claves[accion]" in js
        base = (RAIZ / "static/v2/v2-base.js").read_text(encoding="utf-8")
        assert "opts.cabeceras" in base


# ─── 5. Lo que recibe el redactor ────────────────────────────────────────────────


def _argumento(tesis, fuerza="alta"):
    return Argumento(
        tesis=tesis,
        eje="juridico",
        fuerza=fuerza,
        riesgo="bajo",
        contraargumento_eps="Dirá otra cosa.",
        respuesta_al_contraargumento="Se le responde.",
    )


class TestElPlanParaElRedactor:
    def test_las_tesis_van_en_orden_con_su_fuerza(self):
        texto = argumentos.para_el_redactor(
            [_argumento("Lo facturado es lo pactado."), _argumento("Hay precedente.", "baja")]
        )
        assert texto.startswith("LO QUE EL AGENTE YA COMPROBÓ")
        assert "1. Lo facturado es lo pactado. (fuerza alta)" in texto
        assert "2. Hay precedente. (fuerza baja)" in texto
        assert "no lo contradiga" in texto

    def test_sin_argumentos_no_hay_plan(self):
        assert argumentos.para_el_redactor([]) == ""
        assert argumentos.para_el_redactor([_argumento("   ")]) == ""

    def test_se_corta_en_renglones_enteros(self):
        largo = [_argumento("X" * 600 + f" tesis {i}.") for i in range(10)]
        texto = argumentos.para_el_redactor(largo)
        assert len(texto) <= argumentos.TOPE_PARA_EL_REDACTOR
        assert texto.endswith(")")  # el último renglón quedó entero

    def test_el_orquestador_se_lo_pasa_al_redactor(self, Sesion, monkeypatch):
        gid = _crear_glosa(Sesion)
        _con_soportes(monkeypatch)
        llamadas = _analisis(monkeypatch)
        monkeypatch.setattr(argumentos, "para_el_redactor", lambda lista: "PLAN DE PRUEBA")
        _preparar(Sesion, gid)
        assert llamadas[0]["plan_del_agente"] == "PLAN DE PRUEBA"

    def test_el_analisis_lo_pone_al_final_del_pedido_y_sin_el_no_cambia(self, monkeypatch):
        from tests.test_services.test_la_cobertura_del_plan_de_beneficios import glosa_med

        glosa = glosa_med(
            "20004032-4",
            "BICARBONATO DE SODIO TAB X 500 MG",
            "BICARBONATO DE SODIO (PRC) TABLETA POR 500MG",
        )
        plan = "LO QUE EL AGENTE YA COMPROBÓ CON LAS FUENTES DEL MOTOR\n1. Tesis de prueba."
        _r, con_plan = _motor(monkeypatch, glosa, plan=plan)
        _r, sin_plan = _motor(monkeypatch, glosa, plan=None)
        assert con_plan and sin_plan, "esta glosa la escribe la IA"
        assert con_plan[0][1].rstrip().endswith("1. Tesis de prueba.")
        assert "LO QUE EL AGENTE YA COMPROBÓ" not in sin_plan[0][1]
        assert con_plan[0][1].replace("\n\n" + plan, "") == sin_plan[0][1]


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


def _motor(monkeypatch, glosa: str, *, plan):
    """[(system, user)] del análisis completo con la IA de mentira (como en
    `test_la_ia_recibe_lo_que_encontro_el_motor.py`)."""
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.multi_codigo as mc
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput
    from app.services.quality_gate.orchestrator import QualityGateResult

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    momento = datetime(2026, 10, 2, 8, 0)
    rips = SimpleNamespace(
        primera_fecha=momento, fecha_ingreso=momento, tipo_atencion="AMBULATORIO"
    )
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: rips)
    monkeypatch.setattr(gs, "_primera_fecha_del_rips", lambda data: momento)
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    monkeypatch.setattr(mc, "registrar_estadistica_qg", lambda r: None)
    llamadas: list[tuple[str, str]] = []
    escrito = (
        "ESE HUS NO ACEPTA LA GLOSA. EL HOSPITAL VERIFICARÁ LA CONDICIÓN CON LA ENTIDAD EN "
        "LA MESA DE CONCILIACIÓN. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        llamadas.append((system, user))
        return (f"<accion>DEFENDER_TOTAL</accion><argumento>{escrito}</argumento>", "stub")

    async def fake_qg(**kwargs):
        llamadas.append((kwargs.get("system_prompt", ""), kwargs.get("user_prompt", "")))
        return QualityGateResult(estado="APROBADO", dictamen_final=escrito, score_final=90)

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    data = GlosaInput(
        eps="FAMISANAR EPS",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS0000999946",
        fecha_radicacion="2026-11-10",
        plan_del_agente=plan,
    )
    r = asyncio.run(gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={}))
    return r, llamadas
