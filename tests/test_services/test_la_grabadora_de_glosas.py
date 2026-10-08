"""La grabadora de glosas y la repetición sin IA.

28-09-2026, decisión de Yesid («Sí, arranque ya»): el motor guarda en el PC,
por cada glosa, lo que recibió, lo que le mandó a la IA, lo que la IA contestó
y el escrito que salió. Con eso cada arreglo se repite contra las glosas reales
sin pagar la IA y sin pedirle al auditor que corra lotes.

Las pruebas van por el análisis de verdad (`GlosaService.analizar`, con sus
redes y su validador). Lo único simulado es el proveedor de IA, al fondo de la
cadena: así la grabadora ve lo mismo que vería en el PC.
"""

from __future__ import annotations

import sqlite3
import subprocess
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from app.services import grabadora_glosas as grab
from app.services import repeticion_glosas as rep

# 08-10-2026: CON_PARRAFO_Y_LA_OBJECION contesta también el «PROCEDIMIENTO
# AMBULATORIO» del CL0101. Sin eso, el reintento se la devuelve a la IA y estas
# pruebas, que son de la grabadora, verían llamadas que nadie pidió.
from tests.test_services.test_la_plantilla_cl_con_la_razon_clinica import (
    BANCO_HUS,
    CL0101,
    CL0101_GL4653,
    EPICRISIS,
)
from tests.test_services.test_la_plantilla_cl_con_la_razon_clinica import (
    CON_PARRAFO_Y_LA_OBJECION as CON_PARRAFO,
)

RAIZ = Path(__file__).resolve().parents[2]


@pytest.fixture
def archivo(tmp_path, monkeypatch) -> Path:
    ruta = tmp_path / "grabaciones.db"
    monkeypatch.setenv("GLOSA_GRABAR_GLOSAS", "1")
    monkeypatch.setenv("GLOSA_GRABACIONES_DB", str(ruta))
    return ruta


@pytest.fixture
def motor(monkeypatch):
    """El motor de verdad con un proveedor de IA simulado que contesta en orden."""
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    from app.services import glosa_service as gs

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    for v in ("ANTHROPIC_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: list(BANCO_HUS))
    # Sin caché: cada prueba ve llamar al proveedor.
    monkeypatch.setattr(gs, "_buscar_cache_ia_db", lambda *a, **k: None)
    monkeypatch.setattr(gs, "_guardar_cache_ia_db", lambda *a, **k: None)
    gs._CACHE_IA.clear()

    class Motor:
        respuestas: list[str] = []
        pedidas: list[str] = []

        def servicio(self):
            svc = gs.GlosaService(groq_api_key="clave-de-prueba", primary_ai="groq")

            async def proveedor(system, user, llamada_corta=False):
                self.pedidas.append(user)
                texto = self.respuestas[min(len(self.pedidas), len(self.respuestas)) - 1]
                return f"<paciente>N/A</paciente><argumento>{texto}</argumento>", "groq/prueba"

            svc._llamar_groq_con_retry = proveedor
            return svc

        async def analizar(self, svc=None, **extra):
            from app.models.schemas import GlosaInput

            data = GlosaInput(
                eps="DISPENSARIO MEDICO",
                etapa="RESPUESTA A GLOSA",
                tabla_excel=CL0101,
                valor_aceptado="0",
                numero_factura="HUS0000538275",
                fecha_radicacion=date(2026, 7, 20),
            )
            svc = svc or self.servicio()
            resultado = await svc.analizar(data, contexto_pdf=EPICRISIS, contratos_db={}, **extra)
            # La grabación se escribe en un hilo aparte, sin frenar el análisis.
            grab.esperar_grabaciones()
            return resultado

    return Motor()


class TestGraba:
    @pytest.mark.asyncio
    async def test_lo_que_entro_lo_que_contesto_la_ia_y_el_escrito(self, archivo, motor):
        motor.respuestas = [CON_PARRAFO]
        resultado = await motor.analizar()
        ids = grab.buscar(archivo)
        assert len(ids) == 1
        g = grab.cargar(ids[0], archivo)
        assert g.factura == "HUS0000538275"
        assert g.codigo_glosa == "CL0101"
        assert g.entradas["contexto_pdf"] == EPICRISIS
        assert g.entradas["data"]["tabla_excel"] == CL0101
        assert [(ll.rol, ll.tipo) for ll in g.llamadas] == [("principal", "texto")]
        assert "SEGÚN LA EPICRISIS" in g.llamadas[0].respuesta
        assert "PLANTILLA(S) JURÍDICA(S) BASE" in g.llamadas[0].user
        assert g.llamadas[0].modelo == "groq/prueba"
        assert g.resultado["dictamen"] == resultado.dictamen
        assert g.version_motor, "cada glosa grabada dice con qué código salió"

    @pytest.mark.asyncio
    async def test_el_reintento_queda_con_su_papel(self, archivo, motor):
        # La copia pura de la plantilla dispara el reintento (regla ④ del CL).
        motor.respuestas = [CL0101_GL4653, CON_PARRAFO]
        await motor.analizar()
        g = grab.cargar(grab.buscar(archivo)[0], archivo)
        assert [ll.rol for ll in g.llamadas] == ["principal", "reintento"]
        assert "Agrega ANTES del cierre un párrafo" in g.llamadas[1].user

    @pytest.mark.asyncio
    async def test_si_la_ia_no_responde_no_se_graba_nada(self, archivo, motor):
        from app.services.glosa_service import IANoDisponibleError

        svc = motor.servicio()

        async def caido(*a, **k):
            raise RuntimeError("sin conexión")

        svc._llamar_groq_con_retry = caido
        with pytest.raises(IANoDisponibleError):
            await motor.analizar(svc)
        assert grab.buscar(archivo) == []

    @pytest.mark.asyncio
    async def test_apagada_no_graba(self, archivo, motor, monkeypatch):
        monkeypatch.setenv("GLOSA_GRABAR_GLOSAS", "0")
        motor.respuestas = [CON_PARRAFO]
        await motor.analizar()
        assert not archivo.exists()

    @pytest.mark.asyncio
    async def test_si_no_se_puede_escribir_el_escrito_sale_igual(
        self, tmp_path, monkeypatch, motor
    ):
        monkeypatch.setenv("GLOSA_GRABAR_GLOSAS", "1")
        # Una carpeta donde debería ir el archivo: SQLite no puede abrirla.
        monkeypatch.setenv("GLOSA_GRABACIONES_DB", str(tmp_path))
        motor.respuestas = [CON_PARRAFO]
        resultado = await motor.analizar()
        assert "SEGÚN LA EPICRISIS" in resultado.dictamen

    def test_en_las_pruebas_va_apagada(self):
        assert not grab.grabacion_activa()


class TestLoQueEntroSeCopiaAntes:
    @pytest.mark.asyncio
    async def test_el_analisis_no_le_cambia_lo_grabado(self, archivo):
        """analizar corrige la EPS sobre el mismo objeto; la repetición necesita
        la que llegó, no la que quedó."""
        from app.models.schemas import GlosaInput, GlosaResult

        class Servicio:
            @grab.grabar_analisis
            async def analizar(self, data, contexto_pdf="", contratos_db=None, **k):
                data.eps = "SALUD TOTAL EPS"
                return GlosaResult(
                    tipo="t",
                    resumen="r",
                    dictamen="<p>d</p>",
                    codigo_glosa="SO0101",
                    valor_objetado="$ 1",
                    paciente="N/A",
                    mensaje_tiempo="",
                    color_tiempo="green",
                )

        data = GlosaInput(eps="DISPENSARIO MEDICO", etapa="RESPUESTA", tabla_excel="SO0101 x")
        await Servicio().analizar(data)
        grab.esperar_grabaciones()
        g = grab.cargar(grab.buscar(archivo)[0], archivo)
        assert g.entradas["data"]["eps"] == "DISPENSARIO MEDICO"

    @pytest.mark.asyncio
    async def test_el_analisis_no_espera_a_que_se_escriba(self, archivo, monkeypatch):
        """Revisión del 28-09: un corte de tiempo justo mientras se escribía la
        grabación se llevaba el escrito ya terminado. Ahora el análisis
        devuelve su escrito aunque la escritura siga en fila."""
        import threading

        from app.models.schemas import GlosaInput, GlosaResult

        suelta = threading.Event()
        guardar_de_verdad = grab.guardar

        def guardar_lento(*a, **k):
            suelta.wait(10)
            return guardar_de_verdad(*a, **k)

        monkeypatch.setattr(grab, "guardar", guardar_lento)

        class Servicio:
            @grab.grabar_analisis
            async def analizar(self, data, **k):
                return GlosaResult(
                    tipo="t",
                    resumen="r",
                    dictamen="<p>listo</p>",
                    codigo_glosa="SO0101",
                    valor_objetado="$ 1",
                    paciente="N/A",
                    mensaje_tiempo="",
                    color_tiempo="green",
                )

        data = GlosaInput(eps="DISPENSARIO MEDICO", etapa="RESPUESTA", tabla_excel="SO0101 x")
        import asyncio

        resultado = await asyncio.wait_for(Servicio().analizar(data), 2)
        assert resultado.dictamen == "<p>listo</p>"
        suelta.set()
        grab.esperar_grabaciones()
        assert len(grab.buscar(archivo)) == 1

    def test_no_pierde_fechas_ni_decimales(self):
        original = {
            "valor": Decimal("438400.50"),
            "vigencia": date(2026, 1, 1),
            "par": (1, "a"),
            "texto": "x",
            "nada": None,
        }
        assert grab._de_marcado(grab._a_json(original)) == original

    def test_la_glosa_vuelve_con_sus_fechas(self):
        from app.models.schemas import GlosaInput

        data = GlosaInput(
            eps="DISPENSARIO MEDICO",
            etapa="RESPUESTA",
            tabla_excel="SO0101 x",
            fecha_radicacion=date(2026, 7, 20),
        )
        g = grab.GlosaGrabada(
            id=1,
            creado_en="",
            version_motor="",
            factura="",
            codigo_glosa="",
            eps="",
            modelo_ia="",
            entradas={"data": data.model_dump(mode="json"), "clase_data": "GlosaInput"},
            llamadas=[],
            resultado={},
        )
        args = grab.argumentos_para_repetir(g, [])
        assert args["data"].fecha_radicacion == date(2026, 7, 20)
        assert args["pdfs_raw_para_multimodal"] is None


class TestLlamadasAnidadas:
    @pytest.mark.asyncio
    async def test_la_llamada_de_adentro_no_se_anota_dos_veces(self):
        """La de los PDF se llama a sí misma para reintentar sin el modelo
        pedido: lo que cuenta es la llamada que hizo el análisis."""

        class S:
            @grab.llamada_grabable("pdf")
            async def pdf(self, system, user, reintento=True):
                if reintento:
                    return await self.pdf(system, user, reintento=False)
                return "respuesta", "modelo"

        sesion = grab.Sesion(modo="grabar")
        token = grab._SESION.set(sesion)
        try:
            await S().pdf("sys", "usr")
        finally:
            grab._SESION.reset(token)
        assert [(ll.tipo, ll.respuesta) for ll in sesion.llamadas] == [("pdf", "respuesta")]


class TestLaCadenaDeLosPdf:
    @pytest.mark.asyncio
    async def test_es_una_sola_llamada_y_la_repeticion_no_llama_a_gemini(self, monkeypatch):
        """Revisión del 28-09. El parche de los PDF (Anthropic → Gemini PDF →
        Gemini imágenes) reemplazaba la función envuelta por una sin envolver:
        la glosa grabada guardaba solo el fallo de Anthropic y, al repetirla,
        se llamaba a Gemini DE VERDAD con los PDF del paciente."""
        from app.services import glosa_service as gs
        from app.services import pdf_fallback_patch

        pdf_fallback_patch.apply()
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        svc = gs.GlosaService(groq_api_key=None, anthropic_api_key=None)
        a_gemini: list[dict] = []

        class GeminiFalso:
            async def completar_con_retry(self, **k):
                a_gemini.append(k)
                return "ESCRITO DE GEMINI", "gemini/prueba"

        svc.gemini = GeminiFalso()
        pdfs = [("EPI.pdf", b"%PDF-1.4 epicrisis")]
        sesion = grab.Sesion(modo="grabar")
        token = grab._SESION.set(sesion)
        try:
            texto, _ = await svc._llamar_anthropic_multimodal("sys", "usr", pdfs)
        finally:
            grab._SESION.reset(token)
        assert texto == "ESCRITO DE GEMINI"
        assert [(ll.rol, ll.tipo, ll.respuesta, ll.error) for ll in sesion.llamadas] == [
            ("principal", "pdf", "ESCRITO DE GEMINI", "")
        ]

        bloqueadas: list[str] = []
        rep.bloquear_la_ia(svc, bloqueadas)
        with grab.repitiendo(sesion.llamadas):
            texto, _ = await svc._llamar_anthropic_multimodal("sys", "usr", pdfs)
        assert texto == "ESCRITO DE GEMINI"
        assert len(a_gemini) == 1, "la repetición llamó a Gemini de verdad"
        assert bloqueadas == []

    def test_el_cliente_de_gemini_bloqueado_sigue_existiendo(self):
        """Bloqueado pero presente: el motor sigue por el mismo camino que en el PC."""
        import asyncio

        from types import SimpleNamespace

        svc = SimpleNamespace(gemini=object(), gemini_dictamen=None)
        bloqueadas: list[str] = []
        rep.bloquear_la_ia(svc, bloqueadas)
        assert svc.gemini and svc.gemini_dictamen is None
        with pytest.raises(rep.LlamadaBloqueada):
            asyncio.run(svc.gemini.completar_con_retry(system="s", user="u"))
        assert bloqueadas == ["gemini.completar_con_retry"]


class TestPdfYLimpieza:
    def _una(self, ruta: Path, pdfs=()) -> int:
        entradas = {"data": {"numero_factura": "HUS1"}, "pdfs": list(pdfs)}
        return grab.guardar(entradas, [], {"dictamen": "x" * 10}, ruta=ruta)

    def test_el_mismo_pdf_se_guarda_una_vez(self, tmp_path):
        ruta = tmp_path / "g.db"
        pdf = ("EPI.pdf", b"%PDF-1.4 epicrisis")
        a, b = self._una(ruta, [pdf]), self._una(ruta, [pdf])
        assert grab.pdfs_de(a, ruta) == [pdf] == grab.pdfs_de(b, ruta)
        with sqlite3.connect(ruta) as con:
            assert con.execute("SELECT COUNT(*) FROM pdf_grabado").fetchone()[0] == 1

    def test_cada_glosa_conserva_el_nombre_con_que_subio_el_pdf(self, tmp_path):
        """El escrito puede citar el archivo por su nombre: con el nombre de otra
        glosa, la repetición diría que cambió (revisión del 28-09)."""
        ruta = tmp_path / "g.db"
        a = self._una(ruta, [("EPICRISIS.pdf", b"%PDF misma")])
        b = self._una(ruta, [("HUS0000538275_EPI.pdf", b"%PDF misma")])
        assert grab.pdfs_de(a, ruta) == [("EPICRISIS.pdf", b"%PDF misma")]
        assert grab.pdfs_de(b, ruta) == [("HUS0000538275_EPI.pdf", b"%PDF misma")]

    def test_el_pdf_muy_grande_queda_anotado_pero_no_guardado(self, tmp_path, monkeypatch):
        monkeypatch.setattr(grab, "TOPE_PDF_MB", 0)
        ruta = tmp_path / "g.db"
        gid = self._una(ruta, [("HC.pdf", b"%PDF grande")])
        g = grab.cargar(gid, ruta)
        assert g.entradas["pdfs"][0]["nombre"] == "HC.pdf"
        assert g.entradas["pdfs"][0]["guardado"] is False
        assert grab.pdfs_de(gid, ruta) == []

    def test_lo_viejo_se_borra(self, tmp_path, monkeypatch):
        ruta = tmp_path / "g.db"
        vieja, nueva = self._una(ruta, [("A.pdf", b"a")]), self._una(ruta)
        with sqlite3.connect(ruta) as con:
            con.execute(
                "UPDATE glosa_grabada SET creado_en = '2020-01-01T00:00:00+00:00' WHERE id = ?",
                (vieja,),
            )
        monkeypatch.setenv("GLOSA_GRABACIONES_DIAS", "120")
        with grab._conexion(ruta) as con:
            grab._purgar_si_toca(con, forzar=True)
        assert grab.buscar(ruta) == [nueva]
        with sqlite3.connect(ruta) as con:
            assert con.execute("SELECT COUNT(*) FROM pdf_grabado").fetchone()[0] == 0

    def test_si_pasa_del_tope_se_va_lo_mas_viejo(self, tmp_path, monkeypatch):
        import os

        ruta = tmp_path / "g.db"
        # Relleno que no se comprime: cada glosa pesa más de medio mega.
        ids = [
            grab.guardar({"data": {}, "pdfs": []}, [], {"r": os.urandom(400_000).hex()}, ruta=ruta)
            for _ in range(4)
        ]
        monkeypatch.setenv("GLOSA_GRABACIONES_MAX_MB", "1")
        with grab._conexion(ruta) as con:
            grab._purgar_si_toca(con, forzar=True)
            assert grab._bytes_guardados(con) <= 1024 * 1024
        quedan = grab.buscar(ruta)
        assert quedan and quedan == ids[-len(quedan) :], "se fue lo más nuevo, no lo más viejo"

    def test_buscar_por_factura_con_o_sin_ceros(self, tmp_path):
        ruta = tmp_path / "g.db"
        gid = grab.guardar(
            {"data": {"numero_factura": "HUS0000538275"}, "pdfs": []}, [], {}, ruta=ruta
        )
        grab.guardar({"data": {"numero_factura": "HUS0000549506"}, "pdfs": []}, [], {}, ruta=ruta)
        otra = grab.guardar(
            {"data": {"numero_factura": "HUS0001538275"}, "pdfs": []}, [], {}, ruta=ruta
        )
        assert grab.buscar(ruta, factura="538275") == [gid]
        assert grab.buscar(ruta, factura="HUS0000538275") == [gid]
        assert grab.buscar(ruta, factura="1538275") == [otra]

    def test_no_sale_del_pc(self):
        """Lleva texto clínico: ni el archivo ni los resúmenes se versionan."""
        for ruta in (
            "data/grabaciones_glosas.db",
            "data/grabaciones_glosas.db-wal",
            "data/repeticiones/repeticion_20260928_120000.txt",
        ):
            r = subprocess.run(
                ["git", "check-ignore", "-q", ruta], cwd=RAIZ, capture_output=True, check=False
            )
            assert r.returncode == 0, f"{ruta} no está en .gitignore"


class TestElPapelDeCadaLlamada:
    def _sesion(self, *llamadas):
        return grab.Sesion(modo="repetir", llamadas=list(llamadas))

    def test_la_respuesta_del_reintento_no_contesta_el_refinamiento(self):
        s = self._sesion(
            grab.Llamada("principal", "texto", "s", "u", respuesta="uno"),
            grab.Llamada("reintento", "texto", "s", "u2", respuesta="dos"),
        )
        assert s.responder("principal", "texto", "s", "u") == ("uno", "")
        with pytest.raises(grab.SinRespuestaGrabada):
            s.responder("refinamiento", "texto", "s", "u3")
        assert s.faltaron == [("refinamiento", "texto")]
        assert [ll.rol for ll in s.sobrantes()] == ["reintento"]

    def test_la_principal_de_los_pdf_sirve_para_la_de_texto(self):
        s = self._sesion(grab.Llamada("principal", "pdf", "s", "u", respuesta="con pdf"))
        assert s.responder("principal", "texto", "s", "u")[0] == "con pdf"

    def test_la_que_fallo_vuelve_a_fallar_y_sigue_la_siguiente(self):
        s = self._sesion(
            grab.Llamada("principal", "pdf", "s", "u", error="RuntimeError: HTTP 529"),
            grab.Llamada("principal", "texto", "s", "u", respuesta="texto"),
        )
        with pytest.raises(grab.RespuestaGrabadaConError):
            s.responder("principal", "pdf", "s", "u")
        assert s.responder("principal", "texto", "s", "u")[0] == "texto"

    def test_en_varios_codigos_cada_seccion_recibe_la_suya(self):
        """Revisión del 28-09: la principal se grabó con los PDF y la sección
        del segundo código con texto. Si hoy la principal va por texto, no
        puede llevarse la respuesta de la sección."""
        s = self._sesion(
            grab.Llamada("principal", "pdf", "s", "PRINCIPAL", respuesta="la principal"),
            grab.Llamada("principal", "texto", "s", "SECCION 2", respuesta="la sección 2"),
        )
        assert s.responder("principal", "texto", "s", "PRINCIPAL")[0] == "la principal"
        assert s.responder("principal", "texto", "s", "SECCION 2")[0] == "la sección 2"
        assert s.prompts_distintos == 0

    def test_cuenta_cuando_el_prompt_de_hoy_no_es_el_grabado(self):
        s = self._sesion(grab.Llamada("principal", "texto", "s", "u", respuesta="r"))
        s.responder("principal", "texto", "s", "u CAMBIADO")
        assert s.prompts_distintos == 1


class TestRepite:
    async def _grabada(self, archivo, motor, respuestas):
        motor.respuestas = respuestas
        await motor.analizar()
        return grab.cargar(grab.buscar(archivo)[-1], archivo)

    def _sin_ia(self, motor):
        svc = motor.servicio()
        bloqueadas: list[str] = []
        rep.bloquear_la_ia(svc, bloqueadas)
        return svc, bloqueadas

    @pytest.mark.asyncio
    async def test_sin_cambios_sale_igual_y_sin_llamar_a_la_ia(self, archivo, motor):
        g = await self._grabada(archivo, motor, [CL0101_GL4653, CON_PARRAFO])
        pedidas = len(motor.pedidas)
        svc, bloqueadas = self._sin_ia(motor)
        r = await rep.repetir_una(svc, g, ruta=archivo)
        assert r.estado == rep.IGUAL, (r.detalle, r.diferencias)
        assert len(motor.pedidas) == pedidas, "la repetición llamó al proveedor"
        assert bloqueadas == [] and r.faltaron == [] and r.sobraron == []
        assert grab.buscar(archivo) == [g.id], "la repetición no se graba a sí misma"

    @pytest.mark.asyncio
    async def test_ve_lo_que_cambia_el_codigo(self, archivo, motor, monkeypatch):
        from app.services import glosa_service as gs

        g = await self._grabada(archivo, motor, [CON_PARRAFO])
        original = gs._con_guiones_normales
        monkeypatch.setattr(
            gs,
            "_con_guiones_normales",
            lambda t: original(t).replace(
                "SE SOLICITA EL LEVANTAMIENTO", "SE SOLICITA EL LEVANTAMIENTO TOTAL"
            ),
        )
        svc, _ = self._sin_ia(motor)
        r = await rep.repetir_una(svc, g, ruta=archivo)
        assert r.estado == rep.CAMBIO
        assert any(d.startswith("+") and "LEVANTAMIENTO TOTAL" in d.upper() for d in r.diferencias)

    @pytest.mark.asyncio
    async def test_si_el_codigo_pide_otra_llamada_no_se_pudo(self, archivo, motor, monkeypatch):
        """La grabada salió sin reintento. Si el código de hoy lo pide, la
        repetición no puede saber qué contestaría la IA: hay que correrla."""
        import app.services.validador_dictamen as vd

        g = await self._grabada(archivo, motor, [CON_PARRAFO])
        monkeypatch.setattr(
            vd,
            "detectar_defectos_criticos",
            lambda *a, **k: [
                {
                    "regla": "valor_no_textual",
                    "mensaje": "El escrito no trae el valor objetado.",
                    "sugerencia": "Incluye textualmente $ 438.400 en el escrito.",
                }
            ],
        )
        svc, bloqueadas = self._sin_ia(motor)
        r = await rep.repetir_una(svc, g, ruta=archivo)
        assert r.estado == rep.NO_SE_PUDO
        assert r.faltaron == ["reintento"]
        assert "hay que correrla de verdad" in r.detalle
        assert bloqueadas == []

    def test_si_algo_llama_directo_al_proveedor_se_bloquea(self, motor):
        import asyncio

        svc, bloqueadas = self._sin_ia(motor)
        with pytest.raises(rep.LlamadaBloqueada):
            asyncio.run(svc._llamar_groq_con_retry("s", "u"))
        assert bloqueadas == ["_llamar_groq_con_retry"]


class TestComparar:
    def _r(self):
        return rep.Repeticion(
            glosa_id=1,
            factura="HUS1",
            codigo="CL0101",
            eps="X",
            grabada_el="2026-09-28",
            version_grabada="abc",
            estado="",
        )

    def test_un_bloqueo_nuevo_es_peor(self):
        viejo = {"dictamen": "<p>ESCRITO.</p>"}
        nuevo = {"dictamen": "<p>ESCRITO. LA CIFRA DEL ESCRITO NO ES LA DE LA GLOSA.</p>"}
        assert rep.comparar(viejo, nuevo, self._r()).estado == rep.PEOR

    def test_que_se_vaya_un_bloqueo_no_es_mejor_sino_cambio(self):
        """Puede ser el arreglo o un control que se rompió: lo decide una persona."""
        viejo = {"dictamen": "<p>ESCRITO. LA CIFRA DEL ESCRITO NO ES LA DE LA GLOSA.</p>"}
        nuevo = {"dictamen": "<p>ESCRITO.</p>"}
        r = rep.comparar(viejo, nuevo, self._r())
        assert r.estado == rep.CAMBIO
        assert r.bloqueos_que_se_fueron and "se fue el bloqueo" in rep.resumen([r], "abc")

    @staticmethod
    def _graves(n: int) -> dict:
        return {"issues": [{"severidad": "ALTA", "tipo": "T", "cita": f"c{i}"} for i in range(n)]}

    def test_bajar_de_dos_graves_a_uno_no_es_peor(self):
        """El bloqueo de las citas lleva la cuenta en el texto: comparado como
        texto, bajar de 2 a 1 parecía un bloqueo nuevo (revisión del 28-09)."""
        viejo = {"dictamen": "<p>A.</p>", "verificacion_citas": self._graves(2)}
        nuevo = {"dictamen": "<p>A.</p>", "verificacion_citas": self._graves(1)}
        r = rep.comparar(viejo, nuevo, self._r())
        assert r.estado == rep.CAMBIO and (r.graves_antes, r.graves_ahora) == (2, 1)
        assert rep.comparar(nuevo, viejo, self._r()).estado == rep.PEOR

    def test_un_aviso_nuevo_de_citas_es_peor(self):
        aviso = {"issues": [{"severidad": "MEDIA", "tipo": "CITA"}]}
        viejo = {"dictamen": "<p>A.</p>", "verificacion_citas": {"issues": []}}
        nuevo = {"dictamen": "<p>A.</p>", "verificacion_citas": aviso}
        r = rep.comparar(viejo, nuevo, self._r())
        assert r.estado == rep.PEOR and len(r.hallazgos_nuevos) == 1

    def test_cambiar_un_hallazgo_por_otro_es_peor_aunque_la_cuenta_sea_igual(self):
        antes = {"issues": [{"severidad": "MEDIA", "tipo": "CITA", "cita": "LEY 100"}]}
        ahora = {"issues": [{"severidad": "MEDIA", "tipo": "CITA", "cita": "DECRETO 441"}]}
        viejo = {"dictamen": "<p>A.</p>", "verificacion_citas": antes}
        nuevo = {"dictamen": "<p>A.</p>", "verificacion_citas": ahora}
        assert rep.comparar(viejo, nuevo, self._r()).estado == rep.PEOR

    def test_la_plata_que_decide_el_motor_tambien_se_compara(self):
        viejo = {"dictamen": "<p>A.</p>", "accion_ia": "DEFENDER", "valor_aceptar_ia": 0}
        nuevo = {"dictamen": "<p>A.</p>", "accion_ia": "ACEPTAR", "valor_aceptar_ia": 438400}
        r = rep.comparar(viejo, nuevo, self._r())
        assert r.estado == rep.CAMBIO
        assert "accion_ia: DEFENDER → ACEPTAR" in r.decisiones

    def test_un_aviso_bajo_no_cuenta(self):
        bajo = {"issues": [{"severidad": "BAJA"}]}
        viejo = {"dictamen": "<p>A.</p>"}
        nuevo = {"dictamen": "<p>A.</p>", "verificacion_citas": bajo}
        assert rep.comparar(viejo, nuevo, self._r()).estado == rep.IGUAL

    def test_el_nombre_en_otro_orden_y_con_tildes_tambien_se_quita(self):
        """Revisión del 28-09: el campo dice «PEREZ GOMEZ ANA MARIA» y el
        escrito «ANA MARÍA PÉREZ GÓMEZ, CC 63.456.789»."""
        texto = rep.sin_paciente(
            "+ LA PACIENTE ANA MARÍA PÉREZ GÓMEZ, CC 63.456.789, HC 998877, INGRESÓ EL "
            "12-07-2026 POR $ 438.400.",
            ["PEREZ GOMEZ ANA MARIA"],
        )
        for pedazo in ("ANA", "MARÍA", "PÉREZ", "GÓMEZ", "63.456.789", "998877"):
            assert pedazo not in texto
        assert "12-07-2026" in texto and "$ 438.400" in texto

    def test_sin_nombre_reconocido_igual_se_quitan_los_documentos(self):
        texto = rep.sin_paciente("CC 1098765432 DEL USUARIO", ["NO IDENTIFICADO"])
        assert "1098765432" not in texto
        assert "IDENTIFICADO" not in texto.replace("NO IDENTIFICADO", "")

    def test_el_informe_no_lleva_el_nombre_del_paciente(self):
        viejo = {
            "dictamen": "<p>DEFENSA TÉCNICA: PEREZ GOMEZ ANA</p>",
            "paciente": "PEREZ GOMEZ ANA",
        }
        nuevo = {
            "dictamen": "<p>DEFENSA TÉCNICA: PEREZ GOMEZ ANA</p><p>LA PACIENTE PEREZ GOMEZ ANA.</p>",
            "paciente": "PEREZ GOMEZ ANA",
        }
        r = rep.comparar(viejo, nuevo, self._r())
        texto = rep.resumen([r], "abc123")
        assert "PEREZ" not in texto.upper()
        assert "<PACIENTE>" in texto


class TestLaHerramienta:
    @pytest.fixture(autouse=True)
    def _entorno_de_vuelta(self, monkeypatch):
        """La herramienta apaga la analítica y el auditor pre-IA para todo el
        proceso; en las pruebas se devuelve el entorno como estaba."""
        for nombre, valor in (
            ("GLOSA_GRABAR_GLOSAS", "0"),
            ("MULTI_AGENT_HABILITADO", "0"),
            ("POSTHOG_API_KEY", ""),
        ):
            monkeypatch.setenv(nombre, valor)

    @pytest.mark.asyncio
    async def test_de_punta_a_punta(self, archivo, motor, tmp_path, capsys):
        import asyncio

        from tools import repetir_glosas_grabadas as herramienta

        motor.respuestas = [CON_PARRAFO]
        await motor.analizar()
        svc = motor.servicio()
        salida = tmp_path / "informes"
        codigo = await asyncio.to_thread(
            herramienta.main,
            ["--archivo", str(archivo), "--salida", str(salida)],
            svc,
        )
        texto = capsys.readouterr().out
        assert codigo == 0, texto
        assert "Iguales: 1" in texto
        assert "[1/1]" in texto, "la herramienta avisa que sigue viva glosa por glosa"
        informes = list(salida.glob("repeticion_*.txt"))
        assert len(informes) == 1

    def test_contar(self, archivo, capsys):
        from tools import repetir_glosas_grabadas as herramienta

        grab.guardar({"data": {"numero_factura": "HUS1"}, "pdfs": []}, [], {}, ruta=archivo)
        assert herramienta.main(["--contar", "--archivo", str(archivo)]) == 0
        assert "Glosas grabadas: 1" in capsys.readouterr().out

    def test_sin_nada_grabado_lo_dice(self, tmp_path, capsys):
        from tools import repetir_glosas_grabadas as herramienta

        assert herramienta.main(["--archivo", str(tmp_path / "no.db")]) == 0
        assert "No hay glosas grabadas" in capsys.readouterr().out

    @pytest.mark.asyncio
    async def test_una_grabacion_danada_no_tumba_la_corrida(self, archivo, motor, tmp_path, capsys):
        import asyncio

        from tools import repetir_glosas_grabadas as herramienta

        motor.respuestas = [CON_PARRAFO]
        await motor.analizar()
        danada = grab.guardar({"data": {}, "pdfs": []}, [], {}, ruta=archivo)
        with sqlite3.connect(archivo) as con:
            con.execute("UPDATE glosa_grabada SET entradas = X'00' WHERE id = ?", (danada,))
        codigo = await asyncio.to_thread(
            herramienta.main,
            ["--archivo", str(archivo), "--salida", str(tmp_path)],
            motor.servicio(),
        )
        texto = capsys.readouterr().out
        assert codigo == 1
        assert "Iguales: 1" in texto and "No se pudieron repetir: 1" in texto
        assert "No se pudo leer la grabación" in texto

    def test_el_bot_de_doble_clic(self):
        bot = (RAIZ / "tools" / "REPETIR_GLOSAS_GRABADAS.cmd").read_bytes()
        assert b"\r\n" in bot and b"\n" not in bot.replace(b"\r\n", b"")
        texto = bot.decode("ascii")
        assert "sesion normal" in texto
        assert "venv\\Scripts\\python.exe" in texto
        assert "tools\\repetir_glosas_grabadas.py %*" in texto
        # La misma configuración del motor, y el código de salida hacia afuera.
        assert 'in (".env") do set "%%a=%%b"' in texto
        assert "exit /b %CODIGO%" in texto
