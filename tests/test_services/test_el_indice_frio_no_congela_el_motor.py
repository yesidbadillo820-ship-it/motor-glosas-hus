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

Y, desde la revisión en contra del 14-10-2026:
  • la ruta /analizar se corre de verdad (antes solo se leía su código);
  • mientras se espera, la pantalla y el registro lo dicen;
  • la fecha del servicio sale del RIPS que ve el índice al día.

Nada de esto lee la red ni el índice real: cada prueba arma su carpeta de
soportes de juguete y guarda el índice en su propia carpeta temporal.

19-11-2026: el índice ya no se «enfría» a las 6 horas sino a las 26
(`HORAS_QUE_VALE_EL_INDICE`). Yesid veía que cada despliegue lo volvía a armar:
de día, cualquier análisis lo recorría entero y lo esperaba, y un despliegue a
mitad lo hacía empezar otra vez. Ahora de día está al día y frío solo queda si
el recorrido de la madrugada no se hizo. Lo que se prueba aquí sigue valiendo
para ese caso, y para el índice vacío. Lo del despliegue está en
`test_un_despliegue_no_rearma_el_indice.py`.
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


async def _analizar(monkeypatch, factura=FACTURA, con_rips=False):
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    if not con_rips:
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

    def test_el_auditor_forense_calienta_antes_de_preguntar(self):
        """El auditor forense le pregunta al índice sin condiciones, en su
        primera línea útil, y después llama a la IA: aquí basta comprobar que
        calienta el índice antes de esa pregunta. La ruta /analizar, que sí
        tiene una condición, se corre de verdad más abajo
        (`TestLaRutaAnalizarDeVerdad`, revisión del 14-10-2026)."""
        from pathlib import Path

        fuente = Path("app/api/routers/auditor_forense.py").read_text(encoding="utf-8")
        llamada = "await indice_caliente_sin_congelar("
        assert llamada in fuente
        assert fuente.index(llamada) < fuente.index("soportes = indexer.lookup(factura)")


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


# ── 6. La ruta /analizar, corrida de verdad (revisión del 14-10-2026) ────
#
# Las dos pruebas de arriba sobre /analizar y el auditor forense solo miran el
# ORDEN de dos textos dentro del código. La revisión del 14-10 cambió la
# condición de /analizar por `if (False):` —nunca se calentaba el índice— y la
# batería siguió en verde. Estas corren la ruta de verdad, hasta el momento en
# que le entrega el caso a la IA: si alguien borra o rompe esa llamada, el
# rescate de la factura y las demás preguntas vuelven a leer un índice frío (o
# vacío) y el escrito sale sin soportes, o el motor se congela.

GLOSA_CON_FACTURA = f"FACTURA {FACTURA} - {GLOSA}"


class _HastaLaIA(Exception):
    """Corta la ruta cuando ya le iba a pedir el escrito a la IA."""


def _ruta_analizar(monkeypatch, *, numero_factura, texto, trace_id=""):
    """`_analizar_impl` de verdad, sin IA ni share. Devuelve una corrutina que
    entrega lo que le llegó a la IA y los pasos que se narraron en pantalla."""
    from fastapi import HTTPException

    from app.api.routers import analizar as ruta
    from app.models.db import UsuarioRecord
    from app.services import progreso_analisis

    # El pre-pass forense llama a una IA de verdad: aquí no se prueba.
    monkeypatch.setenv("GLOSA_AUDITOR_FORENSE_PREPASS", "0")
    Sesion = _base_en_memoria(monkeypatch)
    recibido: dict = {"pasos": [], "contexto": None}

    async def analizar_falso(data, contexto_pdf, contratos, **k):
        recibido["contexto"] = contexto_pdf or ""
        raise _HastaLaIA()

    async def trabajo():
        cola = progreso_analisis.obtener_cola(trace_id) if trace_id else None
        db = Sesion()
        try:
            await ruta._analizar_impl(
                eps="NUEVA EPS",
                etapa="RESPUESTA A GLOSA",
                fecha_radicacion=None,
                fecha_recepcion=None,
                valor_aceptado="0",
                tabla_excel=texto,
                numero_factura=numero_factura,
                numero_radicado=None,
                tono=None,
                modo_respuesta=None,
                valor_aceptado_parcial=None,
                usar_pdf_nativo_soportes=None,
                trace_id=trace_id,
                archivos=None,
                db=db,
                service=SimpleNamespace(analizar=analizar_falso),
                current_user=UsuarioRecord(
                    id=1, email="auditor@hus.gov.co", nombre="Auditor", rol="AUDITOR", activo=1
                ),
            )
        except HTTPException:
            pass  # la ruta convierte el corte de arriba en un error 500: se esperaba
        finally:
            db.close()
            if cola is not None:
                while not cola.empty():
                    recibido["pasos"].append(cola.get_nowait())
                progreso_analisis.cerrar_cola(trace_id)
        assert recibido["contexto"] is not None, "la ruta no llegó hasta la IA"
        return recibido

    return trabajo


class TestLaRutaAnalizarDeVerdad:
    @pytest.mark.parametrize(
        "numero_factura, texto",
        [
            (FACTURA, GLOSA),  # el gestor escribió la factura
            ("", GLOSA_CON_FACTURA),  # la factura se rescata del texto de la glosa
        ],
        ids=["factura_en_el_campo", "factura_rescatada_del_texto"],
    )
    def test_el_motor_sigue_atendiendo_y_la_ia_ve_los_soportes(
        self, indice_frio, monkeypatch, numero_factura, texto
    ):
        trabajo = _ruta_analizar(monkeypatch, numero_factura=numero_factura, texto=texto)
        recibido, marcas, hilo = asyncio.run(_con_reloj(trabajo))
        _el_motor_siguio_atendiendo(indice_frio, marcas, hilo)
        # El rescate encontró la factura y el inventario verificado nombra sus
        # archivos: el escrito no queda diciendo «no hay soportes».
        assert "SOPORTES QUE DE VERDAD OBRAN EN EL EXPEDIENTE" in recibido["contexto"]
        assert f"para la factura {FACTURA}" in recibido["contexto"]
        assert f"FEV_900006037_{FACTURA}.pdf" in recibido["contexto"]

    def test_sin_factura_ni_numeros_no_se_recorre_nada(self, indice_frio, monkeypatch):
        """Nadie le va a preguntar al índice: no hay por qué recorrer el servidor."""
        texto = "SO0101 SE GLOSA LA ESTANCIA POR AUSENCIA DE LA EPICRISIS QUE LA SOPORTE."
        asyncio.run(_ruta_analizar(monkeypatch, numero_factura="", texto=texto)())
        assert indice_frio.recorridos == []
        assert indice_frio.intentos == []


# ── 7. Mientras se espera, la pantalla y el registro lo dicen ─────────────
#
# Revisión del 14-10-2026: la espera puede durar minutos y nadie avisaba que el
# motor seguía vivo (mandamiento 6). La narración en vivo se quedaba en «📄 Leí
# N soporte(s)…», y el canal de pasos en vivo se cierra solo tras 60 s sin
# novedades. El lote de la recepción tampoco dejaba rastro de por qué las
# glosas no avanzaban.


class TestLaEsperaSeAvisa:
    def test_la_pantalla_dice_que_se_esta_actualizando_el_indice(self, indice_frio, monkeypatch):
        monkeypatch.setattr(sas, "_AVISO_CADA_S", 0.1, raising=False)
        trabajo = _ruta_analizar(
            monkeypatch, numero_factura=FACTURA, texto=GLOSA, trace_id="prueba-indice-frio"
        )
        recibido = asyncio.run(trabajo())
        etapas = [p["etapa"] for p in recibido["pasos"]]
        assert "indice_soportes" in etapas, f"la pantalla no lo supo: {etapas}"
        # Después de leer los PDF y antes de buscar la tarifa, que es cuando pasa.
        assert etapas.index("pdfs_extraidos") < etapas.index("indice_soportes")
        assert etapas.index("indice_soportes") < etapas.index("tarifa_lookup")
        # Y sigue avisando mientras dura (el canal se cierra tras 60 s mudo).
        assert etapas.count("indice_soportes") >= 3, etapas

    def test_con_el_indice_caliente_no_hay_aviso(self, indice_frio, monkeypatch):
        indice_frio.rebuild()
        trabajo = _ruta_analizar(
            monkeypatch, numero_factura=FACTURA, texto=GLOSA, trace_id="prueba-indice-caliente"
        )
        recibido = asyncio.run(trabajo())
        assert "indice_soportes" not in [p["etapa"] for p in recibido["pasos"]]

    def test_la_narracion_de_la_pantalla_conoce_el_paso(self):
        from pathlib import Path

        html = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(
            encoding="utf-8"
        )
        assert "indice_soportes: function" in html
        assert "el motor sigue atendiendo" in html

    def test_el_ayudante_avisa_al_empezar_y_mientras_espera(self, indice_frio, monkeypatch):
        monkeypatch.setattr(sas, "_AVISO_CADA_S", 0.1, raising=False)
        avisos: list[int] = []
        espero = asyncio.run(sas.indice_caliente_sin_congelar(al_esperar=avisos.append))
        assert espero is True
        assert avisos and avisos[0] == 0
        assert len(avisos) >= 3, avisos  # 0,5 s de recorrido, un aviso cada 0,1 s

    def test_el_ayudante_no_avisa_si_no_espera(self, indice_frio):
        indice_frio.rebuild()
        avisos: list[int] = []
        espero = asyncio.run(sas.indice_caliente_sin_congelar(al_esperar=avisos.append))
        assert espero is False
        assert avisos == []

    def test_un_aviso_que_falla_no_tumba_la_espera(self, indice_frio):
        def _revienta(_segundos):
            raise RuntimeError("la pantalla ya se cerró")

        espero = asyncio.run(sas.indice_caliente_sin_congelar(al_esperar=_revienta))
        assert espero is True
        assert indice_frio._esta_caliente()

    def test_el_lote_deja_rastro_de_la_espera(self, lote, caplog):
        import logging

        from app.services.auto_responder_service import procesar_lote

        with caplog.at_level(logging.INFO):
            asyncio.run(procesar_lote(lote.ids))
        for glosa_id in lote.ids:
            assert f"glosa={glosa_id} espera" in caplog.text, caplog.text[-2000:]


# ── 8. La fecha del servicio sale del índice al día (revisión del 14-10) ──
#
# Cambio de comportamiento que el primer informe no declaró: la fecha del
# servicio sacada del RIPS se leía antes con el índice FRÍO (esa consulta usa
# `auto_rebuild=False` y va antes de todo). Ahora el índice se calienta primero,
# y un RIPS radicado después del último recorrido sí fija la fecha del
# servicio, igual que ya lo veían las consultas siguientes del mismo análisis.
# Con esa fecha se escogen el contrato, la tarifa y la vigencia de las normas.


def _rips_json(carpeta, factura=FACTURA, ingreso="2026-04-02 07:30"):
    import json

    ruta = carpeta / f"RIPS_900006037_{factura}.json"
    ruta.write_text(
        json.dumps(
            {
                "numFactura": factura,
                "usuarios": [
                    {
                        "tipoDocumentoIdentificacion": "CC",
                        "numDocumentoIdentificacion": "1",
                        "codSexo": "F",
                        "servicios": {
                            "hospitalizacion": [
                                {"fechaInicioAtencion": ingreso, "fechaEgreso": "2026-04-03 10:00"}
                            ]
                        },
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    return ruta


class TestLaFechaDelRipsSaleDelIndiceAlDia:
    def test_un_rips_que_llego_despues_del_ultimo_recorrido_fija_la_fecha(
        self, carpeta, monkeypatch
    ):
        from app.services import rips_fechas_atencion as rfa

        idx = _IndiceLento(carpeta, demora=0.05)
        idx.rebuild()  # el recorrido de las 2 a. m. de ayer
        # En la mañana facturación radica el RIPS de la factura…
        expediente = next(carpeta.rglob(f"FEV_900006037_{FACTURA}.pdf")).parent
        rips = _rips_json(expediente)
        # …y el recorrido de esta madrugada no se hizo (el motor estaba
        # apagado): el índice tiene más de 26 h y está frío.
        idx._construido_en -= 27 * 3600
        assert not idx._esta_caliente()
        monkeypatch.setattr(sas, "get_indexer", lambda: idx)
        rfa._olvidar_lo_leido()
        try:
            resultado = asyncio.run(_analizar(monkeypatch, con_rips=True))
        finally:
            rfa._olvidar_lo_leido()
        revisado = " ".join(resultado.correcciones or [])
        assert "RIPS del expediente" in revisado, revisado
        assert rips.name in revisado
        assert "02-04-2026" in revisado
