"""Fase 1 del agente de IA (17-12-2026): el núcleo. El registro de herramientas, el
ejecutor, las herramientas de lectura, la evidencia, el planificador, el resultado para
Cartera y el flujo completo hasta la bandeja de aprobación, sin nada externo.

SQLite en archivo y sesión sin autoflush, como el motor. Datos de juguete: el paciente de
prueba se llama «JUAN PEREZ GOMEZ» para comprobar que no aparece en lo que se guarda.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, registrar_pragmas_sqlite
from app.models.db import (
    AgenteEvidenciaRecord,
    AgentePasoRecord,
    AgenteTrabajoRecord,
    ConceptoGlosaRecord,
    GlosaRecord,
    UsuarioRecord,
)
from app.services.agente import (
    config,
    evidencia,
    herramientas,
    informe,
    orquestador,
    planificador,
    privacidad,
)
from app.services.agente.ejecutor import (
    Ejecutor,
    HerramientaNoPermitida,
    HerramientaNoRegistrada,
    TopeDePasos,
)
from app.services.agente.modelos import FacturaLeida, GlosaLeida, MotivoEps
from app.services.auto_pilot_worker import ESTADO_CUARENTENA

RESPUESTA = "<p>" + "ESE HUS NO ACEPTA LA GLOSA Y SUSTENTA SU RESPUESTA. " * 8 + "</p>"
PACIENTE = "JUAN PEREZ GOMEZ"
COORDINACION = "coordinacion@prueba.local"
AUDITORA = "auditora@prueba.local"


@pytest.fixture
def Sesion(tmp_path):
    eng = create_engine(
        f"sqlite:///{tmp_path / 'nucleo.db'}",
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
                email=AUDITORA,
                nombre="Auditora de prueba",
                rol="AUDITOR",
                activo=1,
                must_change_password=0,
            ),
        ]
    )
    s.commit()
    s.close()
    yield fabrica
    eng.dispose()


def _usuario(Sesion, email=COORDINACION):
    s = Sesion()
    try:
        u = s.query(UsuarioRecord).filter(UsuarioRecord.email == email).one()
        s.expunge(u)
        return u
    finally:
        s.close()


def _crear_glosa(Sesion, conceptos=(("TA0201", "890201", "CONSULTA", 120000.0),), **kw) -> int:
    campos = dict(
        eps="ENTIDAD FICTICIA",
        paciente=PACIENTE,
        factura="HUS000123456",
        codigo_glosa="TA0201",
        valor_objetado=120000.0,
        valor_aceptado=0.0,
        etapa="RESPUESTA A GLOSA",
        estado="RADICADA",
        workflow_state="RADICADA",
        texto_glosa_original="TA0201 TARIFAS: SE OBJETA EL MAYOR VALOR. SE RECONOCE $ 45.000.",
        auditor_email=COORDINACION,
        fecha_recepcion=datetime.now(timezone.utc),
    )
    campos.update(kw)
    s = Sesion()
    try:
        g = GlosaRecord(**campos)
        s.add(g)
        s.flush()
        for codigo, cups, servicio, valor in conceptos:
            s.add(
                ConceptoGlosaRecord(
                    glosa_id=g.id,
                    factura=g.factura,
                    codigo_glosa=codigo,
                    cups_codigo=cups,
                    cups_descripcion=servicio,
                    valor_objetado=valor,
                    observacion_eps="SE OBJETA EL VALOR",
                )
            )
        s.commit()
        return g.id
    finally:
        s.close()


def _revision(estado="listo", total=2, tipos=("historia_clinica", "factura_electronica")):
    return {
        "estado": estado,
        "total": total,
        "exigidos": 1,
        "citados": 0,
        "exige": [],
        "tipos": list(tipos),
        "construyendo": estado == "construyendo",
        "motivo": None,
        "sin_servidor": None,
    }


def _analisis(monkeypatch, *, dictamen=RESPUESTA, citas=None):
    llamadas = []

    async def _impl(glosa_id, _peticion, db, _usuario, **kwargs):
        llamadas.append(kwargs)
        assert kwargs.get("modo_borrador") is True
        g = db.get(GlosaRecord, glosa_id)
        g.dictamen = dictamen
        g.modelo_ia = "modelo-de-prueba"
        g.confianza_score = 87.0
        g.codigo_respuesta = "RE9901"
        from app.services import veredicto_guardado

        veredicto_guardado.guardar(
            g,
            SimpleNamespace(
                bloqueado_para_radicar=False,
                motivos_bloqueo=[],
                faltan_datos=[],
                soportes_citados={"citas": citas or []},
            ),
            dictamen,
        )
        return {"glosa_id": glosa_id, "soportes_leidos": 2, "soportes_en_el_indice": 2}

    import app.api.routers.glosas as glosas_router

    monkeypatch.setattr(glosas_router, "_reanalizar_impl", _impl)
    return llamadas


def _sin_ia(monkeypatch):
    async def _no(*_a, **_k):  # pragma: no cover — no debe llegar
        raise AssertionError("no debe llamar a la IA")

    import app.api.routers.glosas as glosas_router

    monkeypatch.setattr(glosas_router, "_reanalizar_impl", _no)


def _preparar(Sesion, gid, email=COORDINACION):
    s = Sesion()
    try:
        return asyncio.run(orquestador.preparar_glosa(s, gid, _usuario(Sesion, email)))
    finally:
        s.close()


def _filas(Sesion, modelo, gid=None):
    s = Sesion()
    try:
        q = s.query(modelo)
        if gid is not None and hasattr(modelo, "glosa_id"):
            q = q.filter(modelo.glosa_id == gid)
        filas = q.order_by(modelo.id).all()
        for f in filas:
            s.expunge(f)
        return filas
    finally:
        s.close()


def _contexto(Sesion, gid):
    s = Sesion()
    g = s.get(GlosaRecord, gid)
    return s, herramientas.Contexto(db=s, glosa=g, usuario=_usuario(Sesion), trabajo_id=1)


# ─── El registro de herramientas ─────────────────────────────────────────────────


def test_el_registro_tiene_las_herramientas_del_flujo_con_su_efecto():
    efectos = {n: h.efecto for n, h in herramientas.REGISTRO.items()}
    for nombre, _motivo in planificador.PASOS:
        assert nombre in efectos, nombre
    assert efectos["guardar_borrador"] == "escritura"
    assert efectos["redactar_dictamen"] == "borrador"
    assert [n for n, e in efectos.items() if e == "escritura"] == ["guardar_borrador"]
    assert not (set(efectos) & herramientas.PROHIBIDAS)


def test_no_se_registra_una_herramienta_prohibida_ni_se_pisa_una_existente():
    with pytest.raises(ValueError):
        herramientas.registrar(
            herramientas.Herramienta(nombre="enviar_correo", descripcion="x", funcion=print)
        )
    with pytest.raises(ValueError):
        herramientas.registrar(
            herramientas.Herramienta(nombre="leer_glosa", descripcion="x", funcion=print)
        )
    # La misma función otra vez (un módulo que se vuelve a cargar) no es pisarla.
    original = herramientas.REGISTRO["leer_glosa"]
    assert herramientas.registrar(original) is original


# ─── El ejecutor ─────────────────────────────────────────────────────────────────


def _ejecutor(**kw):
    return Ejecutor(herramientas.Contexto(db=None, glosa=None, usuario=None, trabajo_id=7), **kw)


def test_el_ejecutor_no_corre_lo_que_no_esta_registrado():
    e = _ejecutor()
    with pytest.raises(HerramientaNoRegistrada):
        asyncio.run(e.correr("radicar_en_el_portal"))
    assert e.pasos[0]["estado"] == "negado"


def test_el_ejecutor_no_escribe_sin_permiso(monkeypatch):
    llamadas = []
    monkeypatch.setitem(
        herramientas.REGISTRO,
        "escribe_de_prueba",
        herramientas.Herramienta(
            nombre="escribe_de_prueba",
            descripcion="x",
            funcion=lambda ctx: llamadas.append(1),
            efecto="escritura",
        ),
    )
    e = _ejecutor()
    with pytest.raises(HerramientaNoPermitida):
        asyncio.run(e.correr("escribe_de_prueba"))
    assert llamadas == []
    e.permitir_escritura = True
    asyncio.run(e.correr("escribe_de_prueba"))
    assert llamadas == [1]


def test_el_ejecutor_tiene_tope_de_pasos(monkeypatch):
    monkeypatch.setitem(
        herramientas.REGISTRO,
        "lee_de_prueba",
        herramientas.Herramienta(nombre="lee_de_prueba", descripcion="x", funcion=lambda c: 1),
    )
    e = _ejecutor(tope=2)
    asyncio.run(e.correr("lee_de_prueba"))
    asyncio.run(e.correr("lee_de_prueba"))
    with pytest.raises(TopeDePasos):
        asyncio.run(e.correr("lee_de_prueba"))


def test_el_ejecutor_corta_una_herramienta_asincrona_que_se_demora(monkeypatch):
    async def _lenta(ctx):
        await asyncio.sleep(5)

    monkeypatch.setitem(
        herramientas.REGISTRO,
        "lenta",
        herramientas.Herramienta(
            nombre="lenta", descripcion="x", funcion=_lenta, efecto="borrador", tiempo_max_s=0.05
        ),
    )
    e = _ejecutor()
    with pytest.raises(asyncio.TimeoutError):
        asyncio.run(e.correr("lenta"))
    assert e.pasos[-1]["estado"] == "tiempo"


def test_el_ejecutor_reintenta_las_lecturas_y_no_el_borrador(monkeypatch):
    veces = {"lectura": 0, "borrador": 0}

    def _falla_una_vez(ctx):
        veces["lectura"] += 1
        if veces["lectura"] == 1:
            raise OSError(r"\\Prime\soportes\JUAN_PEREZ.pdf no contestó")
        return "bien"

    async def _borrador(ctx):
        veces["borrador"] += 1
        raise RuntimeError("la IA no contestó")

    monkeypatch.setitem(
        herramientas.REGISTRO,
        "lee_mal",
        herramientas.Herramienta(
            nombre="lee_mal", descripcion="x", funcion=_falla_una_vez, reintentos=1
        ),
    )
    monkeypatch.setitem(
        herramientas.REGISTRO,
        "borra_mal",
        herramientas.Herramienta(
            nombre="borra_mal", descripcion="x", funcion=_borrador, efecto="borrador", reintentos=3
        ),
    )
    e = _ejecutor()
    assert asyncio.run(e.correr("lee_mal")) == "bien"
    assert [p["estado"] for p in e.pasos] == ["error", "ok"]
    # El error se anota con su tipo, sin la ruta ni el nombre del archivo (A7).
    assert e.pasos[0]["error_mensaje"] == "OSError"
    with pytest.raises(RuntimeError):
        asyncio.run(e.correr("borra_mal"))
    assert veces["borrador"] == 1


def test_el_paso_guarda_la_huella_y_un_resumen_sin_textos(monkeypatch):
    monkeypatch.setitem(
        herramientas.REGISTRO,
        "con_texto",
        herramientas.Herramienta(
            nombre="con_texto",
            descripcion="x",
            funcion=lambda ctx, nota, n: {"largo": len(nota)},
            resumir=lambda r: {"largo": r["largo"]},
        ),
    )
    e = _ejecutor()
    nota = f"Nota larga que nombra a {PACIENTE} y su historia clínica completa."
    asyncio.run(e.correr("con_texto", nota=nota, n=3))
    paso = e.pasos[0]
    canonico = json.dumps({"n": 3, "nota": nota}, ensure_ascii=False, sort_keys=True)
    assert paso["argumentos_hash"] == hashlib.sha256(canonico.encode("utf-8")).hexdigest()
    assert "PEREZ" not in paso["argumentos_resumen"]
    assert json.loads(paso["argumentos_resumen"]) == {"n": 3, "nota": "<str>"}
    assert json.loads(paso["resultado_resumen"]) == {"largo": len(nota)}


def test_un_error_http_del_motor_se_anota_sin_rutas(monkeypatch):
    def _http(ctx):
        raise HTTPException(422, r"No se pudo leer D:\SOPORTES\HC_JUAN.pdf")

    monkeypatch.setitem(
        herramientas.REGISTRO,
        "http_mal",
        herramientas.Herramienta(nombre="http_mal", descripcion="x", funcion=_http),
    )
    e = _ejecutor()
    with pytest.raises(HTTPException):
        asyncio.run(e.correr("http_mal"))
    assert "HC_JUAN" not in e.pasos[0]["error_mensaje"]
    assert "[ruta]" in e.pasos[0]["error_mensaje"]


def test_volcar_pasa_cada_paso_una_sola_vez(Sesion, monkeypatch):
    monkeypatch.setitem(
        herramientas.REGISTRO,
        "lee_de_prueba",
        herramientas.Herramienta(nombre="lee_de_prueba", descripcion="x", funcion=lambda c: 1),
    )
    e = _ejecutor()
    asyncio.run(e.correr("lee_de_prueba"))
    s = Sesion()
    try:
        assert e.volcar(s) == 1
        assert e.volcar(s) == 0
        asyncio.run(e.correr("lee_de_prueba"))
        assert e.volcar(s) == 1
        s.commit()
        assert s.query(AgentePasoRecord).filter_by(trabajo_id=7).count() == 2
    finally:
        s.close()


# ─── Las herramientas de lectura ─────────────────────────────────────────────────


def test_leer_glosa_no_trae_al_paciente_ni_el_escrito(Sesion):
    gid = _crear_glosa(
        Sesion,
        conceptos=(("TA0201", "890201", "CONSULTA", 70000.0), ("SO2101", "", "SOPORTE", 50000.0)),
        dictamen=RESPUESTA,
    )
    s, ctx = _contexto(Sesion, gid)
    try:
        leida = herramientas.leer_glosa(ctx)
    finally:
        s.close()
    assert leida.causales == ["TA0201", "SO2101"]
    assert leida.familia == "TA"
    assert leida.tiene_escrito_real is True
    assert leida.tiene_texto_de_la_glosa is True
    assert "PEREZ" not in leida.model_dump_json()
    assert "NO ACEPTA" not in leida.model_dump_json()


def test_leer_factura_suma_los_conceptos_y_dice_lo_que_no_tiene(Sesion):
    gid = _crear_glosa(
        Sesion,
        conceptos=(
            ("TA0201", "890201", "CONSULTA", 70000.0),
            ("TA0201", "890202", "OTRA", 50000.0),
        ),
    )
    s, ctx = _contexto(Sesion, gid)
    try:
        factura = herramientas.leer_factura(ctx)
        motivo = herramientas.analizar_motivo_eps(ctx)
    finally:
        s.close()
    assert len(factura.conceptos) == 2
    assert factura.total_objetado_conceptos == 120000.0
    assert "las fechas de atención" in factura.sin_dato
    assert "el valor de la factura" in factura.sin_dato
    assert motivo.valor_reconocido


# ─── La evidencia ────────────────────────────────────────────────────────────────


def test_la_evidencia_no_guarda_al_paciente_ni_archivos():
    r = evidencia.Registro(paciente=PACIENTE)
    assert r.agregar(tipo="soporte", fuente="La historia clínica", pagina=3, verificada=True)
    assert r.agregar(tipo="soporte", fuente="La historia de Juan Pérez") is None
    assert r.agregar(tipo="soporte", fuente="HC_123.pdf") is None
    assert r.agregar(tipo="soporte", fuente=r"D:\SOPORTES\HC") is None
    assert r.agregar(tipo="inventado", fuente="x") is None
    assert r.agregar(tipo="norma", fuente="x", cita_textual="y" * 501) is None
    assert r.rechazadas == [
        "nombra_al_paciente",
        "ruta_o_archivo",
        "ruta_o_archivo",
        "formato",
        "formato",
    ]
    assert len(r.items) == 1


def test_nombra_al_paciente_con_dos_de_sus_palabras_y_no_con_una():
    assert privacidad.nombra_al_paciente("Paciente Pérez Gómez, 45 años", PACIENTE)
    assert not privacidad.nombra_al_paciente("Clínica San Juan de Dios", PACIENTE)
    assert not privacidad.nombra_al_paciente("cualquier cosa", None)


def test_la_evidencia_de_la_glosa_dice_si_los_conceptos_cuadran():
    glosa = GlosaLeida(glosa_id=1, causales=["TA0201"], valor_objetado=120000.0)
    r = evidencia.Registro()
    evidencia.de_la_glosa(
        r,
        glosa,
        FacturaLeida(conceptos=[{"valor_objetado": 100000.0}], total_objetado_conceptos=100000.0),
    )
    assert r.items[0].tipo == "hecho_glosa" and "$ 120.000" in r.items[0].afirmacion_que_sustenta
    assert r.items[1].tipo == "calculo" and "NO cuadran" in r.items[1].afirmacion_que_sustenta


def test_la_evidencia_de_las_citas_dice_si_se_hallaron():
    r = evidencia.Registro(paciente=PACIENTE)
    evidencia.de_las_citas(
        r,
        {
            "citas": [
                {"documento": "la historia clínica", "pagina": 3, "hallado": True},
                {"documento": "la epicrisis", "pagina": None, "hallado": False},
                {"documento": "la historia de Juan Perez", "pagina": 1, "hallado": True},
            ]
        },
    )
    assert [(e.pagina, e.verificada) for e in r.items] == [(3, True), (None, False)]
    assert r.rechazadas == ["nombra_al_paciente"]


# ─── El planificador ─────────────────────────────────────────────────────────────


def _leida(**kw):
    datos = dict(
        glosa_id=1,
        causales=["CL0101"],
        familia="CL",
        valor_objetado=100.0,
        tiene_texto_de_la_glosa=True,
    )
    datos.update(kw)
    return GlosaLeida(**datos)


@pytest.mark.parametrize(
    "cambios",
    [
        {"causales": [], "familia": ""},
        {"tiene_texto_de_la_glosa": False},
        {"valor_objetado": 0.0},
    ],
)
def test_el_plan_no_sigue_sin_los_datos_minimos(cambios):
    plan = planificador.armar_plan(_leida(**cambios), FacturaLeida(), MotivoEps())
    assert plan.datos_suficientes is False
    assert any(f.bloquea and f.tipo == "dato" for f in plan.faltantes)


def test_una_devolucion_en_cero_si_sigue():
    plan = planificador.armar_plan(
        _leida(causales=["DE5601"], familia="DE", valor_objetado=0.0), FacturaLeida(), MotivoEps()
    )
    assert plan.datos_suficientes is True


def test_el_plan_dice_que_soporte_pide_la_causal_y_si_esta():
    plan = planificador.armar_plan(_leida(), FacturaLeida(), MotivoEps())
    con = planificador.con_los_soportes(plan, _revision(tipos=("historia_clinica",)))
    assert con.soportes_que_pide == ["historia_clinica", "epicrisis"]
    assert not [f for f in con.faltantes if f.tipo == "soporte"]
    sin = planificador.con_los_soportes(plan, _revision(tipos=("rips",)))
    (falta,) = [f for f in sin.faltantes if f.tipo == "soporte"]
    assert falta.bloquea is False and "historia clínica" in falta.descripcion
    lista = planificador.con_los_soportes(
        planificador.armar_plan(
            _leida(causales=["SO4201"], familia="SO"), FacturaLeida(), MotivoEps()
        ),
        _revision(),
    )
    assert any("lista de precios" in f.descripcion for f in lista.faltantes)


# ─── El flujo completo ───────────────────────────────────────────────────────────


def test_el_flujo_completo_deja_pasos_evidencia_y_un_resultado_para_cartera(Sesion, monkeypatch):
    gid = _crear_glosa(Sesion)
    monkeypatch.setattr(orquestador, "revisar_soportes", lambda _db, _g: _revision())
    _analisis(
        monkeypatch,
        citas=[
            {
                "documento": "la factura electrónica",
                "archivo": "FEV.pdf",
                "pagina": 1,
                "hallado": True,
            },
            {
                "documento": f"la historia de {PACIENTE}",
                "archivo": "HC.pdf",
                "pagina": 2,
                "hallado": True,
            },
        ],
    )

    res = _preparar(Sesion, gid)

    assert res["estado"] == "lista_para_revision"
    resultado = res["resultado"]
    assert resultado["borrador_listo"] is True and resultado["puede_radicar"] is False
    assert resultado["mensaje"].endswith(informe.NADA_EXTERNO)
    assert informe.NADA_EXTERNO in resultado["resumen"]
    assert "TA0201" in resultado["resumen"] and "$ 120.000" in resultado["resumen"]
    assert resultado["verificacion"]["veredicto"] == "LISTO"
    assert resultado["siguiente_paso"].startswith("Revise el borrador")
    # Los pasos, en el orden del plan (Fase 2: con las fuentes y la revisión de citas).
    assert [p["herramienta"] for p in resultado["pasos"]] == [h for h, _ in planificador.PASOS]
    tipos = [e["tipo"] for e in resultado["evidencia"]]
    assert tipos.count("hecho_glosa") == 1 and tipos.count("calculo") == 1
    assert "PEREZ" not in json.dumps(resultado, ensure_ascii=False)

    (t,) = _filas(Sesion, AgenteTrabajoRecord, gid)
    assert t.estado == "ESPERANDO_APROBACION"
    pasos = [p for p in _filas(Sesion, AgentePasoRecord) if p.trabajo_id == t.id]
    assert [p.herramienta for p in pasos] == [p["herramienta"] for p in resultado["pasos"]]
    assert all(p.estado == "ok" for p in pasos)
    evidencias = [e for e in _filas(Sesion, AgenteEvidenciaRecord) if e.trabajo_id == t.id]
    assert len(evidencias) == len(resultado["evidencia"])
    assert all("PEREZ" not in (e.afirmacion_que_sustenta + e.fuente) for e in evidencias)
    # La cita que nombraba al paciente no entró.
    assert any(e.pagina == 1 and e.verificada for e in evidencias)
    assert not any(e.pagina == 2 for e in evidencias)
    guardada = json.loads(t.resultado_json)
    assert guardada["resumen"] == resultado["resumen"]
    assert "NO ACEPTA" not in t.resultado_json and "PEREZ" not in t.resultado_json

    s = Sesion()
    try:
        g = s.get(GlosaRecord, gid)
        assert g.workflow_state == ESTADO_CUARENTENA and g.estado == "RADICADA"
    finally:
        s.close()


def test_sin_datos_minimos_no_hay_ia_y_siguiente_no_la_retoma(Sesion, monkeypatch):
    gid = _crear_glosa(Sesion, conceptos=(), texto_glosa_original=None)
    monkeypatch.setattr(orquestador, "revisar_soportes", lambda _db, _g: _revision())
    _sin_ia(monkeypatch)

    res = _preparar(Sesion, gid)

    assert res["estado"] == "datos_insuficientes"
    assert any(f["bloquea"] for f in res["resultado"]["faltantes"])
    assert res["resultado"]["siguiente_paso"].startswith("Complete los datos")
    (t,) = _filas(Sesion, AgenteTrabajoRecord, gid)
    assert t.estado == "ESPERANDO_DATOS" and t.error_codigo == "DATOS_INSUFICIENTES"
    s = Sesion()
    try:
        assert gid not in [g.id for g in orquestador.candidatas(s, _usuario(Sesion))]
    finally:
        s.close()


def test_el_agente_no_toca_nada_externo():
    """Nada externo se ejecuta solo (criterio de salida de la Fase 1): el paquete del agente
    no nombra el envío de correos, la radicación, los robots ni los servidores.

    Desde la Fase 4, la radicación con una aprobación humana vive en un solo módulo,
    `radicacion.py`, el único que nombra el libro de radicación y el robot de la ventana;
    `test_agente_fase4_aprobacion` comprueba que el robot solo se pide después de gastar
    una aprobación.

    Desde la Fase 6 (18-12-2026, G-81), el correo de la entidad sale de un solo módulo,
    `lote_por_entidad.py`, y solo con el clic del gestor (`enviar`);
    `test_agente_fase6_lote_por_entidad` comprueba que armar y preparar el lote no envían
    nada. Ningún otro módulo del agente nombra el correo."""
    raiz = Path(__file__).resolve().parents[2] / "app" / "services" / "agente"
    prohibido = (
        "envio_de_la_respuesta",
        "correo_glosas",
        "smtplib",
        "radicacion_eps",
        "robot_desde_la_ventana",
        "radicar_facturas",
        "playwright",
    )
    permitido = {
        "radicacion.py": {"radicacion_eps", "robot_desde_la_ventana"},
        "lote_por_entidad.py": {"envio_de_la_respuesta", "radicacion_eps"},
    }
    for archivo in raiz.glob("*.py"):
        texto = archivo.read_text(encoding="utf-8")
        for nombre in prohibido:
            if nombre in permitido.get(archivo.name, set()):
                continue
            assert nombre not in texto, f"{archivo.name} nombra {nombre}"


def test_el_tope_de_pasos_alcanza_para_el_flujo():
    assert len(planificador.PASOS) <= config.TOPE_PASOS
