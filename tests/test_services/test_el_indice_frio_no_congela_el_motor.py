"""El índice de soportes frío ya no congela el motor — 14-10-2026.

El motor del hospital corre en UN solo proceso, con un solo hilo que atiende
todas las pantallas (el «event loop»). El índice de soportes del servidor de
radicación se «enfría» a las 6 horas de recorrido, y solo se vuelve a recorrer
solo a las 2 a. m. O sea: casi todo el día laboral está frío.

Cuando estaba frío, la primera glosa que preguntaba por sus soportes —en el
análisis de una glosa, o en el lote de la recepción— lo reconstruía AHÍ MISMO,
en ese único hilo. Medido con 20.000 archivos: 1,92 s con el motor quieto. En
el servidor real son 426.405 archivos al otro lado de la red: minutos. En ese
rato el motor no le contestaba a nadie —ni a /sistema/ocupacion—, el
autodespliegue lo daba por muerto («SINMOTOR») y lo reiniciaba, y la página se
caía detrás del túnel. Es lo que vio Yesid al descargar el Excel de la
recepción.

Lo que se prueba acá:
  • mientras el índice se reconstruye, el motor sigue atendiendo (un reloj que
    marca cada 50 ms sigue marcando);
  • varias glosas a la vez reconstruyen UNA sola vez;
  • con el índice caliente no se reconstruye nada;
  • lo que encuentra la consulta es lo mismo que antes: el escrito no puede
    quedar diciendo «no hay soportes» porque el índice estaba frío.

Nada de esto lee la red ni el índice real: cada prueba arma su carpeta de
soportes de juguete y guarda el índice en su propia carpeta temporal.
"""

from __future__ import annotations

import asyncio
import threading
import time
from types import SimpleNamespace

import pytest

import app.services.soportes_autodiscovery_service as sas
from app.services.soportes_autodiscovery_service import SoportesIndexer

DEMORA = 0.5  # lo que «tarda» el recorrido de juguete
FACTURA = "HUS548170"
OTRA_FACTURA = "HUS548171"


def _paquete(raiz, factura=FACTURA, eps="NUEVA EPS"):
    carpeta = (
        raiz
        / "8. AGOSTO 2026 - SOPORTES RADICACION"
        / eps
        / "SOFIA"
        / "ENV-232984-okdgh"
        / "SOPORTES"
        / factura
    )
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / f"FEV_900006037_{factura}.pdf").write_bytes(b"%PDF-1.4")
    (carpeta / f"HEV_900006037_{factura}.pdf").write_bytes(b"%PDF-1.4")
    return raiz


class _IndiceLento(SoportesIndexer):
    """El indexador de verdad, con un recorrido que tarda como el de la red.

    Anota en qué hilo corrió cada recorrido y cuándo empezó y terminó, para
    poder ver si el motor siguió atendiendo mientras tanto.
    """

    def __init__(self, raiz, demora=DEMORA):
        self.demora = demora
        self.recorridos: list[tuple[int, float, float]] = []
        self.intentos: list[int] = []
        super().__init__(raiz=str(raiz))

    def rebuild(self):
        self.intentos.append(threading.get_ident())
        return super().rebuild()

    def _recorrer_con_contenido(self, raiz):
        inicio = time.monotonic()
        time.sleep(self.demora)
        yield from SoportesIndexer._recorrer_con_contenido(raiz)
        self.recorridos.append((threading.get_ident(), inicio, time.monotonic()))


@pytest.fixture
def carpeta(tmp_path, monkeypatch):
    """Una carpeta de soportes de juguete y un índice guardado aparte."""
    monkeypatch.setenv("SOPORTES_INDICE_RUTA", str(tmp_path / "indice_de_prueba.json"))
    # Ninguna reconstrucción de otra prueba queda «en curso» para esta.
    monkeypatch.setattr(sas, "_calentando", None, raising=False)
    raiz = tmp_path / "radicacion"
    _paquete(raiz, FACTURA)
    _paquete(raiz, OTRA_FACTURA)
    return raiz


@pytest.fixture
def indice_frio(carpeta, monkeypatch):
    idx = _IndiceLento(carpeta)
    assert not idx._esta_caliente(), "la prueba necesita el índice frío"
    monkeypatch.setattr(sas, "get_indexer", lambda: idx)
    return idx


async def _con_reloj(trabajo):
    """Corre `trabajo()` mientras un reloj marca cada 50 ms.

    Devuelve (resultado, marcas_del_reloj, hilo_del_motor). Si el motor se
    congela, el reloj deja de marcar.
    """
    marcas: list[float] = []
    parar = asyncio.Event()

    async def reloj():
        while not parar.is_set():
            marcas.append(time.monotonic())
            await asyncio.sleep(0.05)

    tarea = asyncio.create_task(reloj())
    await asyncio.sleep(0)
    try:
        resultado = await trabajo()
    finally:
        parar.set()
        await tarea
    return resultado, marcas, threading.get_ident()


def _marcas_durante(marcas, recorrido):
    """Las marcas del reloj que cayeron en plena reconstrucción."""
    _hilo, inicio, fin = recorrido
    return [m for m in marcas if inicio + 0.05 < m < fin - 0.05]


def _el_motor_siguio_atendiendo(idx, marcas, hilo_del_motor):
    assert len(idx.recorridos) == 1, f"se recorrió {len(idx.recorridos)} veces"
    recorrido = idx.recorridos[0]
    assert recorrido[0] != hilo_del_motor, (
        "el índice se reconstruyó en el hilo que atiende las pantallas"
    )
    durante = _marcas_durante(marcas, recorrido)
    assert len(durante) >= 3, (
        f"el motor se congeló mientras se reconstruía el índice: el reloj marcó "
        f"{len(durante)} veces en {recorrido[2] - recorrido[1]:.2f} s"
    )


# ── 1. El análisis de una glosa ──────────────────────────────────────────


GLOSA = (
    "SO0101 SE GLOSA LA ESTANCIA POR AUSENCIA DE LA EPICRISIS QUE LA SOPORTE. "
    "VALOR OBJETADO $ 72.000"
)


async def _analizar(monkeypatch, factura=FACTURA):
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)

    async def ia_falsa(self, system, user, eps="", codigo="", **k):
        return (
            "<paciente>N/A</paciente><argumento>ESE HUS NO ACEPTA LA GLOSA SO0101 POR "
            "$ 72.000, IMPUESTA POR AUSENCIA DE LA EPICRISIS QUE SOPORTA LA ESTANCIA. LA "
            "ESTANCIA FACTURADA CORRESPONDE A LOS DÍAS EN QUE EL PACIENTE PERMANECIÓ "
            "HOSPITALIZADO BAJO MANEJO MÉDICO, Y LA EPICRISIS DE LA ATENCIÓN HACE PARTE "
            "DE LOS SOPORTES DE LA FACTURA RADICADA, CONFORME A LA RESOLUCIÓN 2284 DE "
            "2023. POR LO ANTERIOR, LA ESTANCIA COBRADA SE ENCUENTRA DEBIDAMENTE "
            "JUSTIFICADA Y SOPORTADA. SE SOLICITA EL LEVANTAMIENTO TOTAL DE LA GLOSA Y "
            "EL PAGO DEL VALOR OBJETADO.</argumento>",
            "stub",
        )

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", ia_falsa)
    data = GlosaInput(
        eps="NUEVA EPS",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=GLOSA,
        valor_aceptado="0",
        numero_factura=factura,
    )
    return await gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={})


class TestElAnalisisNoCongelaElMotor:
    def test_el_motor_sigue_atendiendo_mientras_se_calienta_el_indice(
        self, indice_frio, monkeypatch
    ):
        resultado, marcas, hilo = asyncio.run(_con_reloj(lambda: _analizar(monkeypatch)))
        _el_motor_siguio_atendiendo(indice_frio, marcas, hilo)
        assert resultado.dictamen

    def test_el_escrito_ve_los_soportes_que_hay(self, indice_frio, monkeypatch):
        """Calentarlo aparte no puede dejar al escrito sin soportes: la tabla de
        soportes nombra los archivos de la factura, no «no se encontró»."""
        resultado = asyncio.run(_analizar(monkeypatch))
        assert f"FEV_900006037_{FACTURA}.pdf" in (resultado.dictamen or "")
        assert "No se encontró el expediente" not in (resultado.dictamen or "")

    def test_sin_numero_de_factura_no_se_recorre_nada(self, indice_frio, monkeypatch):
        """Sin factura nadie le pregunta al índice: tampoco hay por qué
        calentarlo (antes tampoco se recorría)."""
        asyncio.run(_analizar(monkeypatch, factura=""))
        assert indice_frio.recorridos == []


# ── 2. El lote de la recepción ───────────────────────────────────────────


def _base_en_memoria(monkeypatch):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    import app.database as dbmod
    from app.database import Base
    from app.models import db as _modelos  # noqa: F401 — registra las tablas

    motor = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(motor)
    Sesion = sessionmaker(bind=motor)
    monkeypatch.setattr(dbmod, "SessionLocal", Sesion)
    return Sesion


def _glosa(Sesion, factura):
    from app.models.db import GlosaRecord

    db = Sesion()
    try:
        g = GlosaRecord(
            eps="NUEVA EPS",
            factura=factura,
            codigo_glosa="SO0101",
            valor_objetado=72000.0,
            estado="PENDIENTE",
            dictamen="",
            texto_glosa_original=GLOSA,
        )
        db.add(g)
        db.commit()
        return g.id
    finally:
        db.close()


@pytest.fixture
def lote(indice_frio, monkeypatch):
    """Dos glosas en la base y el análisis de la IA reemplazado por uno falso
    que anota lo que le llegó."""
    import app.services.auto_responder_service as ar
    import app.services.detector_requiere_soportes as det
    import app.services.glosa_service as gs
    import app.services.texto_fijo_detector as tfd

    Sesion = _base_en_memoria(monkeypatch)
    ids = [_glosa(Sesion, FACTURA), _glosa(Sesion, OTRA_FACTURA)]
    monkeypatch.setattr(det, "evaluar", lambda **k: {"requiere": False})
    monkeypatch.setattr(tfd, "aplicar_texto_fijo_si_corresponde", lambda g: None)
    # Las dos glosas tienen el mismo texto: sin esto la segunda copiaría la
    # respuesta de la primera («gemela») y nunca le preguntaría a la IA.
    monkeypatch.setattr(ar, "_AUTO_RESPONDER_REUSAR_GEMELOS", False)
    monkeypatch.setattr(ar, "_IA_SOLO_COMPLEJAS", False)
    textos: list[str] = []

    async def analizar_falso(self, data, contexto_pdf="", **k):
        textos.append(str(data.tabla_excel))
        return SimpleNamespace(
            dictamen="RESPUESTA DE PRUEBA " * 20, modelo_ia="stub", score=0.0, codigo_glosa=""
        )

    monkeypatch.setattr(gs.GlosaService, "analizar", analizar_falso)
    return SimpleNamespace(ids=ids, textos=textos, indice=indice_frio)


class TestElLoteNoCongelaElMotor:
    def test_el_motor_sigue_atendiendo_mientras_se_calienta_el_indice(self, lote):
        from app.services.auto_responder_service import procesar_lote

        resumen, marcas, hilo = asyncio.run(_con_reloj(lambda: procesar_lote(lote.ids)))
        _el_motor_siguio_atendiendo(lote.indice, marcas, hilo)
        assert resumen["respondidas"] == 2

    def test_dos_glosas_a_la_vez_reconstruyen_una_sola_vez(self, lote):
        from app.services.auto_responder_service import procesar_lote

        asyncio.run(procesar_lote(lote.ids))
        assert len(lote.indice.recorridos) == 1

    def test_la_ia_recibe_los_soportes_de_cada_factura(self, lote):
        """Lo que el lote le cuenta a la IA del expediente sale igual que antes."""
        from app.services.auto_responder_service import procesar_lote

        asyncio.run(procesar_lote(lote.ids))
        assert len(lote.textos) == 2
        for factura in (FACTURA, OTRA_FACTURA):
            texto = next(t for t in lote.textos if f"FEV_900006037_{factura}.pdf" in t)
            assert "[SOPORTES EN EXPEDIENTE]" in texto


# ── 3. Las demás rutas del motor que le preguntan al índice ──────────────


class TestLasDemasRutasDelMotor:
    def test_el_asistente_no_congela_el_motor(self, indice_frio):
        import json

        from app.services.asistente_maestro import execute_tool_asistente

        async def preguntar():
            return await execute_tool_asistente(
                "buscar_soportes_por_factura", {"factura": FACTURA}, None, None
            )

        respuesta, marcas, hilo = asyncio.run(_con_reloj(preguntar))
        _el_motor_siguio_atendiendo(indice_frio, marcas, hilo)
        assert json.loads(respuesta)["total"] == 2

    @pytest.mark.parametrize(
        "archivo, primera_pregunta",
        [
            (
                "app/api/routers/analizar.py",
                "_factura_del_texto = _factura_que_reconoce_el_servidor",
            ),
            ("app/api/routers/auditor_forense.py", "soportes = indexer.lookup(factura)"),
        ],
    )
    def test_la_ruta_calienta_antes_de_preguntar(self, archivo, primera_pregunta):
        """Rutas que no se pueden correr enteras en una prueba (piden usuario,
        archivos y la IA): se comprueba que calientan el índice antes de su
        primera pregunta."""
        from pathlib import Path

        fuente = Path(archivo).read_text(encoding="utf-8")
        assert "await indice_caliente_sin_congelar()" in fuente
        assert fuente.index("await indice_caliente_sin_congelar()") < fuente.index(primera_pregunta)


# ── 4. El ayudante que calienta el índice ────────────────────────────────


class TestElAyudante:
    def test_varias_glosas_a_la_vez_esperan_la_misma_reconstruccion(self, indice_frio):
        async def tres_a_la_vez():
            await asyncio.gather(*(sas.indice_caliente_sin_congelar() for _ in range(3)))

        asyncio.run(tres_a_la_vez())
        assert len(indice_frio.recorridos) == 1
        assert indice_frio._esta_caliente(), "alguna terminó antes de que el índice quedara listo"

    def test_la_que_llega_con_la_reconstruccion_a_medias_tambien_espera(self, indice_frio):
        """La carrera que mostró el lote: la reconstrucción que arrancó la
        primera glosa enciende «construyendo»; la segunda, al verla, no podía
        darse por servida y preguntar con el índice vacío."""

        async def escenario():
            primera = asyncio.create_task(sas.indice_caliente_sin_congelar())
            limite = time.monotonic() + 5
            while not indice_frio._construyendo and time.monotonic() < limite:
                await asyncio.sleep(0.01)
            assert indice_frio._construyendo, "la reconstrucción nunca arrancó"
            await sas.indice_caliente_sin_congelar()
            listo = bool(indice_frio.lookup(OTRA_FACTURA, auto_rebuild=False))
            await primera
            return listo

        assert asyncio.run(escenario()), "la segunda glosa preguntó antes de que terminara"
        assert len(indice_frio.recorridos) == 1

    def test_con_el_indice_caliente_no_se_reconstruye(self, indice_frio):
        indice_frio.rebuild()  # caliente, como después del turno de las 2 a. m.
        antes = len(indice_frio.recorridos)
        inicio = time.monotonic()
        asyncio.run(sas.indice_caliente_sin_congelar())
        assert len(indice_frio.recorridos) == antes
        assert time.monotonic() - inicio < DEMORA

    def test_con_una_reconstruccion_en_curso_no_se_espera(self, indice_frio):
        """Igual que la consulta: «todavía no sé» no hace esperar a nadie (y las
        mallas del escrito ya saben no decir «no hay» en ese caso)."""
        indice_frio._construyendo = True
        try:
            inicio = time.monotonic()
            asyncio.run(sas.indice_caliente_sin_congelar())
            assert time.monotonic() - inicio < DEMORA
            assert indice_frio.recorridos == []
        finally:
            indice_frio._construyendo = False

    def test_un_indice_de_mentiras_no_lo_tumba(self, monkeypatch):
        class _Falso:
            def lookup(self, factura, auto_rebuild=True):
                return []

        monkeypatch.setattr(sas, "get_indexer", lambda: _Falso())
        asyncio.run(sas.indice_caliente_sin_congelar())

    def test_sin_indice_no_lo_tumba(self, monkeypatch):
        def _explota():
            raise RuntimeError("el servidor de archivos no responde")

        monkeypatch.setattr(sas, "get_indexer", _explota)
        asyncio.run(sas.indice_caliente_sin_congelar())

    def test_lo_que_encuentra_la_consulta_es_lo_mismo_que_antes(self, carpeta, monkeypatch):
        """Antes: la consulta reconstruía sola y respondía. Ahora: se calienta
        aparte y se consulta. Mismos archivos, mismos datos, mismo orden."""
        monkeypatch.setenv("SOPORTES_INDICE_RUTA", str(carpeta.parent / "antes.json"))
        antes = _IndiceLento(carpeta, demora=0).lookup(FACTURA)

        monkeypatch.setenv("SOPORTES_INDICE_RUTA", str(carpeta.parent / "ahora.json"))
        ahora_idx = _IndiceLento(carpeta, demora=0)
        monkeypatch.setattr(sas, "get_indexer", lambda: ahora_idx)

        async def calentar_y_consultar():
            await sas.indice_caliente_sin_congelar()
            return ahora_idx.lookup(FACTURA)

        ahora = asyncio.run(calentar_y_consultar())
        assert antes and ahora == antes


# ── 5. La consulta, dentro del hilo del motor, nunca reconstruye ─────────


class TestLaConsultaDentroDelMotorNoReconstruye:
    """La red de seguridad: si alguna ruta nueva pregunta sin calentar antes,
    responde con lo que ya hay en vez de congelar el motor."""

    def test_lookup_dentro_del_motor_no_reconstruye_alli(self, indice_frio):
        async def consultar():
            return threading.get_ident(), indice_frio.lookup(FACTURA)

        inicio = time.monotonic()
        hilo, _ = asyncio.run(consultar())
        assert time.monotonic() - inicio < DEMORA
        assert hilo not in indice_frio.intentos

    def test_buscar_dentro_del_motor_tampoco(self, indice_frio):
        async def buscar():
            return threading.get_ident(), indice_frio.buscar("548170")

        hilo, _ = asyncio.run(buscar())
        assert hilo not in indice_frio.intentos

    def test_fuera_del_motor_sigue_reconstruyendo_como_antes(self, indice_frio):
        """Las pantallas «normales» (hilos aparte) y los programas de consola
        no cambian: si está frío, se reconstruye y se responde."""
        encontrados = indice_frio.lookup(FACTURA)
        assert len(indice_frio.recorridos) == 1
        assert {s["tipo_codigo"] for s in encontrados} == {"FEV", "HEV"}

    def test_si_el_recorrido_falla_no_se_reintenta_dentro_del_motor(
        self, carpeta, tmp_path, monkeypatch
    ):
        """Servidor de archivos caído: el recorrido falla y el índice sigue
        frío. Antes, cada consulta del análisis volvía a intentarlo en el hilo
        del motor (en Windows, preguntar por una carpeta de red caída puede
        tardar); ahora el intento va aparte y las consultas no repiten."""
        idx = _IndiceLento(carpeta)
        idx.raiz = tmp_path / "servidor_caido"
        monkeypatch.setattr(sas, "get_indexer", lambda: idx)

        async def analizar_con_el_servidor_caido():
            await sas.indice_caliente_sin_congelar()
            for _ in range(5):
                idx.lookup(FACTURA)
            return threading.get_ident()

        hilo = asyncio.run(analizar_con_el_servidor_caido())
        assert idx.intentos, "nadie intentó calentar el índice"
        assert hilo not in idx.intentos
