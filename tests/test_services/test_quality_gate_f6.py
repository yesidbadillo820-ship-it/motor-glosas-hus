"""F6 · el quality gate encendido, con red (plan único, 02-12-2026).

El plan: «encender QUALITY_GATE_ENABLED con red: primero en el PC, una semana, con el
costo medido. Ningún dictamen puede quedar peor; si el refinamiento falla, sale NO LISTO
con el motivo.» PU-10: «con la bandera y su reversa a mano».

Lo que se cuida:
  · con la bandera, el escrito que el gate no aprobó (ESCALAR_HUMANO) sale NO LISTO, con
    lo que no pasó: en el código principal y en las secciones de varios códigos;
  · sin la bandera, todo como antes: las secciones con el aviso de siempre, que no frena;
  · el aviso nunca llega al papel que se le manda a la entidad;
  · la reversa a mano: el archivo `data/quality_gate_apagado.txt` lo apaga sin reiniciar;
  · cada corrida del gate queda en `quality_gate_runs` (antes no la guardaba nadie), pero
    no las repeticiones de glosas grabadas, y si la base falla el análisis sigue.
"""

from __future__ import annotations

import pytest

from app.services import quality_gate_adapter as qga
from app.services.marcas_de_bloqueo import (
    MARCA_QUALITY_GATE_NO_APROBO,
    MARCAS_DE_BLOQUEO,
    MOTIVO_QUALITY_GATE_NO_APROBO,
    separar_datos_y_defectos,
)
from app.services.quality_gate import QualityGateResult
from app.services.quality_gate.orchestrator import IntentoGeneracion
from app.services.quality_gate.post_validator import PostCheckResult, PostValidationResult

ESCRITO = (
    '<div style="white-space:pre-wrap">LA ESE HUS NO ACEPTA LA GLOSA FA0101. '
    "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO INTEGRO.</div>"
)


def _revision(*fallas: tuple[str, str]) -> PostValidationResult:
    """Como la del post-validador de verdad: los checks y sus razones «[check] razón»."""
    checks = {
        f"check_{i}": PostCheckResult(ok=False, severidad=sev, razon=razon)
        for i, (sev, razon) in enumerate(fallas)
    }
    checks["cierre"] = PostCheckResult(ok=True)
    razones = [f"[{n}] {c.razon}" for n, c in checks.items() if not c.ok]
    return PostValidationResult(aprobado=False, checks=checks, razones_rechazo=razones, score=40)


def _no_aprobado(*fallas: tuple[str, str], texto="EL MEJOR INTENTO") -> QualityGateResult:
    intentos = [
        IntentoGeneracion(
            numero=1,
            modelo_solicitado="groq",
            modelo_usado="groq",
            texto="UNO",
            post_validation=_revision(("ERROR", "otra cosa del primero")),
        ),
        IntentoGeneracion(
            numero=2,
            modelo_solicitado="anthropic",
            modelo_usado="claude",
            texto=texto,
            post_validation=_revision(*fallas),
        ),
        IntentoGeneracion(
            numero=3,
            modelo_solicitado="anthropic",
            modelo_usado="claude",
            texto="TRES",
            error="se cayó",
        ),
    ]
    return QualityGateResult(
        estado="ESCALAR_HUMANO",
        dictamen_final=texto,
        modelo_final="claude",
        score_final=40,
        intentos=intentos,
    )


@pytest.fixture(autouse=True)
def _sin_reversa(tmp_path, monkeypatch):
    """Ninguna prueba ve el archivo de la reversa del PC: cada una pone el suyo."""
    monkeypatch.setattr(qga, "APAGADO_A_MANO", tmp_path / "quality_gate_apagado.txt")


# ── La marca y el recuadro ───────────────────────────────────────────────


def test_la_marca_frena_y_es_un_defecto_del_escrito():
    assert (MARCA_QUALITY_GATE_NO_APROBO, MOTIVO_QUALITY_GATE_NO_APROBO) in MARCAS_DE_BLOQUEO
    defectos, datos = separar_datos_y_defectos([MOTIVO_QUALITY_GATE_NO_APROBO])
    assert defectos == [MOTIVO_QUALITY_GATE_NO_APROBO] and datos == []


def test_el_recuadro_deja_no_listo_y_dice_lo_que_no_paso():
    from app.services.glosa_service import _bloqueos_para_radicar

    r = _no_aprobado(
        ("ERROR", "El escrito cita un contrato de otra EPS <ANEXO 9>"),
        ("WARN", "no usa los datos clínicos"),
    )
    recuadro = qga.recuadro_no_aprobado(r)
    assert MARCA_QUALITY_GATE_NO_APROBO in recuadro
    assert "3 veces" in recuadro and "40 de 100" in recuadro
    assert "&lt;ANEXO 9&gt;" in recuadro  # lo del gate va escapado
    assert "datos clínicos" not in recuadro  # un aviso (WARN) no es lo que lo frenó
    assert "otra cosa del primero" not in recuadro  # es del intento que no se entregó
    assert MOTIVO_QUALITY_GATE_NO_APROBO in _bloqueos_para_radicar(ESCRITO + recuadro)


def test_el_papel_de_la_entidad_no_lleva_el_recuadro():
    from app.utils.html_a_texto import quitar_cuadros_de_trabajo

    # Las palabras con que el papel reconoce el escrito no pueden quedar en el recuadro.
    r = _no_aprobado(("ERROR", "La argumentación no menciona el código glosa FA0101"))
    papel = quitar_cuadros_de_trabajo(ESCRITO + qga.recuadro_no_aprobado(r))
    assert "SE SOLICITA EL LEVANTAMIENTO" in papel
    assert MARCA_QUALITY_GATE_NO_APROBO.lower() not in papel.lower()
    assert "no menciona" not in papel


def test_lo_que_no_paso_es_del_escrito_que_se_entrego():
    r = _no_aprobado(("ERROR", "cifra inventada"), ("WARN", "aviso"))
    assert qga.errores_del_escrito_entregado(r) == ["cifra inventada"]
    r.dictamen_final = "OTRO TEXTO"  # sin coincidencia: el último intento revisado
    assert qga.errores_del_escrito_entregado(r) == ["cifra inventada"]
    assert qga.errores_del_escrito_entregado(QualityGateResult(estado="ESCALAR_HUMANO")) == []
    vacio = qga.recuadro_no_aprobado(QualityGateResult(estado="ESCALAR_HUMANO"))
    assert "El gate no dijo qué revisión falló" in vacio and "0 veces" in vacio


# ── La bandera y la reversa a mano ───────────────────────────────────────


def test_la_bandera_enciende_y_el_archivo_lo_apaga_sin_reiniciar(monkeypatch):
    monkeypatch.setenv("QUALITY_GATE_ENABLED", "1")
    monkeypatch.delenv("QUALITY_GATE_ROLLOUT_PCT", raising=False)
    assert qga.es_quality_gate_activo() and qga.debe_usar_quality_gate()
    qga.APAGADO_A_MANO.write_text("lo apagó Yesid", encoding="utf-8")
    assert not qga.es_quality_gate_activo() and not qga.debe_usar_quality_gate()
    qga.APAGADO_A_MANO.unlink()
    assert qga.es_quality_gate_activo()


def test_sin_la_bandera_el_archivo_no_lo_enciende(monkeypatch):
    monkeypatch.delenv("QUALITY_GATE_ENABLED", raising=False)
    assert not qga.es_quality_gate_activo()
    assert not qga.apagado_a_mano()


def test_la_guia_dice_como_se_enciende_y_como_se_apaga():
    from pathlib import Path

    guia = (Path(__file__).resolve().parents[2] / "docs" / "QUALITY_GATE_F6.md").read_text(
        encoding="utf-8"
    )
    assert "QUALITY_GATE_ENABLED=1" in guia and "QUALITY_GATE_ENABLED=0" in guia
    assert "data\\quality_gate_apagado.txt" in guia
    assert qga.APAGADO_A_MANO.name in guia
    assert MARCA_QUALITY_GATE_NO_APROBO in guia
    assert "MEDIR_QUALITY_GATE.cmd" in guia


def test_la_reversa_vive_en_data_del_motor():
    import importlib

    import app.services.quality_gate_adapter as fresco

    ruta = importlib.reload(fresco).APAGADO_A_MANO
    assert ruta.name == "quality_gate_apagado.txt" and ruta.parent.name == "data"
    assert (ruta.parents[1] / "app" / "services" / "quality_gate_adapter.py").exists()


# ── Cada corrida queda guardada ──────────────────────────────────────────


class _Servicio:
    anthropic_key = None
    anthropic_model = None
    groq = "stub"

    async def _llamar_ia(
        self, system, user, eps="", codigo="", modelo_override=None, bypass_cache=False
    ):
        return ("<argumento>LA ESE HUS NO ACEPTA LA GLOSA.</argumento>", "stub")

    def _xml(self, tag, text, default=""):
        return default


@pytest.fixture
def corridas():
    """Las corridas que guarda el motor en la base de las pruebas."""
    from app.database import SessionLocal, engine
    from app.models.db import Base, QualityGateRunRecord

    Base.metadata.create_all(bind=engine, tables=[QualityGateRunRecord.__table__])

    def contar(origen: str):
        db = SessionLocal()
        try:
            return (
                db.query(QualityGateRunRecord)
                .filter(QualityGateRunRecord.creado_por == origen)
                .order_by(QualityGateRunRecord.id)
                .all()
            )
        finally:
            db.close()

    return contar


async def _correr(monkeypatch, origen: str, resultado: QualityGateResult) -> QualityGateResult:
    async def fake_orquestador(**_kw):
        return resultado

    monkeypatch.setattr(qga, "ejecutar_quality_gate", fake_orquestador)
    return await qga.ejecutar_con_quality_gate(
        servicio=_Servicio(),
        eps="EPS DE PRUEBA",
        codigo_glosa="FA0101",
        valor_objetado="7700",
        texto_glosa="FA0101 FALTA SOPORTE",
        system_prompt="s",
        user_prompt="u",
        origen=origen,
    )


async def test_cada_corrida_queda_en_la_base(monkeypatch, corridas):
    origen = "prueba-f6-guarda"
    r = await _correr(monkeypatch, origen, _no_aprobado(("ERROR", "cifra inventada")))
    assert r.estado == "ESCALAR_HUMANO"
    filas = corridas(origen)
    assert len(filas) == 1
    f = filas[0]
    assert (f.estado, f.score_final, f.n_intentos, f.codigo_glosa, f.eps) == (
        "ESCALAR_HUMANO",
        40,
        3,
        "FA0101",
        "EPS DE PRUEBA",
    )
    assert f.tiempo_ms is not None and f.tiempo_ms >= 0
    assert "cifra inventada" in (f.razones_rechazo or "")


async def test_la_repeticion_de_una_grabada_no_es_una_corrida(monkeypatch, corridas):
    from app.services import grabadora_glosas as grab

    origen = "prueba-f6-repeticion"
    with grab.repitiendo([]):
        assert grab.repitiendo_una_grabada()
        await _correr(monkeypatch, origen, _no_aprobado(("ERROR", "x")))
    assert not grab.repitiendo_una_grabada()
    assert corridas(origen) == []


async def test_si_la_base_falla_el_analisis_sigue(monkeypatch, caplog):
    import app.database as base

    def _sin_base():
        raise RuntimeError("base caída")

    monkeypatch.setattr(base, "SessionLocal", _sin_base)
    r = await _correr(monkeypatch, "prueba-f6-sin-base", _no_aprobado(("ERROR", "x")))
    assert r.estado == "ESCALAR_HUMANO"
    assert "no se pudo guardar la corrida" in caplog.text


# ── El análisis completo, con la bandera y sin ella ──────────────────────


def _entorno(monkeypatch, bandera: bool):
    from tests.test_services.test_multi_codigo import _instalar_stub_ia, _preparar_entorno

    _preparar_entorno(monkeypatch)
    _instalar_stub_ia(monkeypatch, [])
    if bandera:
        monkeypatch.setenv("QUALITY_GATE_ENABLED", "1")


def _gate_falso(estado_por_codigo: dict[str, str]):
    from tests.test_services.test_multi_codigo import _respuesta_stub

    async def fake(**kw):
        codigo = kw["codigo_glosa"]
        estado = estado_por_codigo.get(codigo, "APROBADO")
        texto = _respuesta_stub(codigo).split("<argumento>")[1].split("</argumento>")[0]
        if estado == "APROBADO":
            return QualityGateResult(
                estado="APROBADO", dictamen_final=texto, modelo_final="stub", score_final=95
            )
        return _no_aprobado(
            ("ERROR", f"la sección del {codigo} trae una cifra inventada"), texto=texto
        )

    return fake


async def _analizar(texto: str):
    from tests.test_services.test_multi_codigo import _CONTRATOS, _data, _servicio

    return await _servicio().analizar(_data(texto), contratos_db=_CONTRATOS)


async def test_con_la_bandera_el_escrito_no_aprobado_sale_no_listo(monkeypatch):
    from app.services.glosa_service import _bloqueos_para_radicar
    from tests.test_services.test_multi_codigo import TEXTO_1_CODIGO

    _entorno(monkeypatch, bandera=True)
    monkeypatch.setattr(qga, "ejecutar_con_quality_gate", _gate_falso({"FA0101": "ESCALAR"}))
    r = await _analizar(TEXTO_1_CODIGO)
    assert MARCA_QUALITY_GATE_NO_APROBO in r.dictamen
    assert "la sección del FA0101 trae una cifra inventada" in r.dictamen
    assert any("el quality gate no aprobó el escrito" in c for c in r.correcciones)
    assert MOTIVO_QUALITY_GATE_NO_APROBO in _bloqueos_para_radicar(r.dictamen, r.verificacion_citas)


async def test_con_la_bandera_el_escrito_aprobado_no_lleva_el_freno(monkeypatch):
    from tests.test_services.test_multi_codigo import TEXTO_1_CODIGO

    _entorno(monkeypatch, bandera=True)
    monkeypatch.setattr(qga, "ejecutar_con_quality_gate", _gate_falso({}))
    r = await _analizar(TEXTO_1_CODIGO)
    assert MARCA_QUALITY_GATE_NO_APROBO not in r.dictamen


async def test_varios_codigos_con_la_bandera_la_seccion_no_aprobada_frena(monkeypatch):
    from app.services import multi_codigo as mc
    from app.services.glosa_service import _bloqueos_para_radicar
    from tests.test_services.test_multi_codigo import TEXTO_3_CODIGOS

    _entorno(monkeypatch, bandera=True)
    falso = _gate_falso({"TA0201": "ESCALAR"})
    monkeypatch.setattr(qga, "ejecutar_con_quality_gate", falso)
    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", falso)
    r = await _analizar(TEXTO_3_CODIGOS)
    assert f"{MARCA_QUALITY_GATE_NO_APROBO} — sección del TA0201" in r.dictamen
    assert "REVISAR ESTE BLOQUE" not in r.dictamen
    assert MOTIVO_QUALITY_GATE_NO_APROBO in _bloqueos_para_radicar(r.dictamen, r.verificacion_citas)


async def test_varios_codigos_sin_la_bandera_queda_como_antes(monkeypatch):
    from app.services import multi_codigo as mc
    from app.services.glosa_service import _bloqueos_para_radicar
    from tests.test_services.test_multi_codigo import TEXTO_3_CODIGOS

    _entorno(monkeypatch, bandera=False)
    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", _gate_falso({"TA0201": "ESCALAR"}))
    r = await _analizar(TEXTO_3_CODIGOS)
    assert "REVISAR ESTE BLOQUE — escalado por Quality Gate (score=40)" in r.dictamen
    assert MARCA_QUALITY_GATE_NO_APROBO not in r.dictamen
    assert MOTIVO_QUALITY_GATE_NO_APROBO not in _bloqueos_para_radicar(
        r.dictamen, r.verificacion_citas
    )


async def test_con_el_archivo_de_la_reversa_vuelve_todo_como_antes(monkeypatch):
    from app.services import multi_codigo as mc
    from tests.test_services.test_multi_codigo import TEXTO_3_CODIGOS

    _entorno(monkeypatch, bandera=True)
    qga.APAGADO_A_MANO.write_text("apagado", encoding="utf-8")
    llamadas_principal: list[str] = []

    async def principal_no_deberia(**kw):
        llamadas_principal.append(kw["codigo_glosa"])
        raise AssertionError("con la reversa, el principal no pasa por el gate")

    monkeypatch.setattr(qga, "ejecutar_con_quality_gate", principal_no_deberia)
    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", _gate_falso({"TA0201": "ESCALAR"}))
    r = await _analizar(TEXTO_3_CODIGOS)
    assert llamadas_principal == []
    assert "REVISAR ESTE BLOQUE — escalado por Quality Gate (score=40)" in r.dictamen
    assert MARCA_QUALITY_GATE_NO_APROBO not in r.dictamen
