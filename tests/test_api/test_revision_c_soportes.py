"""Lo que confirmó la tercera revisión en contra de MP-04 (19-10-2026).

MP-04 («P-75 - se suma», Yesid, 19-10): los PDF que sube el gestor se SUMAN a
los soportes del servidor de radicación que lee la IA. La tercera revisión
encontró siete defectos; aquí van con su número de la revisión:

18. La red que quita de la relación un documento «que no está entre los
    soportes» contaba como historia clínica cualquier tipo del índice que sea
    parte de ella: con una OPF o una HAM en el índice, que nadie leyó, el
    escrito decía anexar una historia clínica que no está. Del índice cuenta
    el tipo exacto, como en el aviso FALTA-SOPORTE.
19. La factura que el motor saca del texto (MP-07) no le llegaba al servicio:
    la red, FALTA-SOPORTE y la relación de soportes no veían el índice.
20. El rótulo de la copia decía «que va arriba» aunque el recorte hubiera
    dejado por fuera lo subido.
21. «De ese mismo tipo» dependía de que lo subido se llamara como los del
    servidor (HEV_…): «historia clinica 538275.pdf» no evitaba el OCR pagado.
22. El mismo escaneado subido con otro nombre se pagaba dos veces por OCR.
23. La nota a la IA de que un escaneado «no se pudo leer» iba al final de lo
    del servidor, y el recorte la quitaba.
24. Esa nota decía «no afirmes lo que dice» aunque el auditor forense sí
    hubiera recibido ese PDF y su mapa de folios fuera en el prompt.

Los textos son inventados, sin pacientes reales.
"""

from __future__ import annotations

import hashlib
import io

import pytest

from tests.test_api.test_revision_b_soportes import (
    EPI,
    FACTURA,
    FEV,
    HEV,
    LA_RELACION,
    ORDEN_CORTA,
    SO3401,
    _indice_de,
    _rotulos,
    _servidor,
)

TEXTO_FEV = "FACTURA ELECTRONICA DE VENTA HUS538275 ECOGRAFIA 881202 $85.000. " * 80
CTX_SOLO_FEV = (
    ORDEN_CORTA
    + f"\n\n═══ SOPORTE AUTO (FEV): {FEV} ═══\n\n"
    + "FACTURA ELECTRONICA HUS538275. " * 20
)
OPF = "OPF_900006037_HUS538275.pdf"
HAM = "HAM_900006037_HUS538275.pdf"
HAM_TIPO = "hoja_administracion_medicamentos"


def _resultado_simulado():
    from app.models.schemas import GlosaResult

    return GlosaResult(
        tipo="RESPUESTA RE9901",
        resumen="Defensa técnica",
        dictamen="<div>Dictamen</div>",
        codigo_glosa="SO3401",
        valor_objetado="$ 85.000",
        paciente="N/A",
        mensaje_tiempo="EN TÉRMINOS",
        color_tiempo="green",
        score=80.0,
        dias_restantes=10,
        modelo_ia="mock/test",
    )


def _analizar_por_la_ruta(client, servicio, numero_factura=FACTURA, texto=SO3401, files=None):
    """POST /analizar con `servicio` en lugar del GlosaService de verdad."""
    from app.api.deps import get_usuario_actual
    from app.api.routers import analizar as ruta
    from app.main import app
    from app.models.db import UsuarioRecord

    app.dependency_overrides[get_usuario_actual] = lambda: UsuarioRecord(
        id=1, email="auditor@hus.gov.co", nombre="Auditor", rol="AUDITOR", activo=1
    )
    app.dependency_overrides[ruta.get_glosa_service] = lambda: servicio
    try:
        return client.post(
            "/analizar",
            data={
                "eps": "NUEVA EPS",
                "etapa": "RESPUESTA",
                "valor_aceptado": "0",
                "tabla_excel": texto,
                "numero_factura": numero_factura,
            },
            files=files,
        )
    finally:
        app.dependency_overrides.pop(get_usuario_actual, None)
        app.dependency_overrides.pop(ruta.get_glosa_service, None)


def _servicio_que_guarda_el_contexto():
    from unittest.mock import AsyncMock, MagicMock

    servicio = MagicMock()
    servicio.analizar = AsyncMock(return_value=_resultado_simulado())
    return servicio


def _motor_con_la_ia_de_mentiras(monkeypatch, escrito: str):
    """El GlosaService de verdad, con la IA de mentiras (como en la revisión b)."""
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        if k.get("llamada_corta"):
            return ("PUEDE_RADICAR: SI\nCALIDAD: 80\nRESUMEN: x\nHALLAZGOS:\n", "stub")
        return (f"<paciente>N/A</paciente><argumento>{escrito}</argumento>", "stub")

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    return gs.GlosaService(groq_api_key=None)


def _escrito(codigo: str) -> str:
    return (
        f"ESE HUS NO ACEPTA LA GLOSA {codigo} APLICADA POR CONCEPTO DE SOPORTES. "
        + LA_RELACION
        + f" EN ESE ORDEN DE IDEAS, SE SOLICITA RESPETUOSAMENTE EL LEVANTAMIENTO DE LA "
        f"GLOSA {codigo} Y EL RECONOCIMIENTO ÍNTEGRO DEL VALOR FACTURADO."
    )


# ── 18. Del índice cuenta el tipo exacto ────────────────────────────────────


class TestDelIndiceCuentaElTipoExacto:
    @pytest.mark.parametrize(
        "parte", ["otros_procedimientos", "hoja_administracion_medicamentos"], ids=["opf", "ham"]
    )
    def test_una_opf_o_una_ham_del_indice_no_es_la_historia(self, parte):
        from app.services.glosa_service import _borrar_documentos_no_aportados

        limpio, fuera = _borrar_documentos_no_aportados(
            LA_RELACION, CTX_SOLO_FEV, tipos_del_servidor={"factura_electronica", parte}
        )
        assert fuera == ["historia clínica"], "antes la daba por aportada"
        assert "LA HISTORIA CLÍNICA" not in limpio

    def test_la_epicrisis_del_indice_es_la_epicrisis_y_no_la_historia(self):
        from app.services.glosa_service import _borrar_documentos_no_aportados

        relacion = (
            "SE ANEXAN LA HISTORIA CLÍNICA, LA EPICRISIS, LA ORDEN MÉDICA Y LA FACTURA "
            "ELECTRÓNICA DEL SERVICIO."
        )
        limpio, fuera = _borrar_documentos_no_aportados(
            relacion, CTX_SOLO_FEV, tipos_del_servidor={"epicrisis"}
        )
        assert fuera == ["historia clínica"]
        assert "LA EPICRISIS, LA ORDEN MÉDICA" in limpio

    def test_la_historia_del_indice_cuenta_tambien_para_la_epicrisis(self):
        from app.services.glosa_service import _borrar_documentos_no_aportados

        relacion = "SE ANEXAN LA HISTORIA CLÍNICA, LA EPICRISIS, LA ORDEN MÉDICA Y LA FACTURA."
        assert _borrar_documentos_no_aportados(
            relacion, CTX_SOLO_FEV, tipos_del_servidor={"historia_clinica"}
        ) == (relacion, [])

    def test_la_hoja_leida_con_su_rotulo_sigue_como_el_13_10(self):
        """Lo que la IA sí leyó con su rótulo no cambia: esa equivalencia es del
        13-10, y si basta o no para decir «historia clínica» lo decide Yesid."""
        from app.services.glosa_service import _borrar_documentos_no_aportados

        ctx = CTX_SOLO_FEV + f"\n\n═══ SOPORTE AUTO (HAM): {HAM} ═══\n\n" + "DOSIS APLICADA. " * 40
        assert _borrar_documentos_no_aportados(LA_RELACION, ctx) == (LA_RELACION, [])

    @pytest.mark.parametrize("codigo", ["FA0201", "SO4201"])
    async def test_el_motor_completo_quita_la_historia_que_no_esta(self, monkeypatch, codigo):
        """Sin nada subido, el índice con la factura y una HAM escaneada que
        nadie leyó: el escrito salía radicable diciendo que anexaba la historia."""
        from app.models.schemas import GlosaInput

        servicio = _motor_con_la_ia_de_mentiras(monkeypatch, _escrito(codigo))
        _indice_de(
            monkeypatch,
            [
                {"nombre_archivo": FEV, "ruta": "/srv/" + FEV, "tipo": "factura_electronica"},
                {"nombre_archivo": HAM, "ruta": "/srv/" + HAM, "tipo": HAM_TIPO},
            ],
        )
        ctx = f"═══ SOPORTE AUTO (FEV): {FEV} ═══\n\n" + TEXTO_FEV
        data = GlosaInput(
            eps="NUEVA EPS",
            etapa="INICIAL",
            tabla_excel=f"{codigo} SOPORTES INCOMPLETOS. VALOR OBJETADO $85.000",
            valor_aceptado="0",
            numero_factura=FACTURA,
        )
        r = await servicio.analizar(data, ctx, contratos_db={})
        assert "LA HISTORIA CLÍNICA, LA ORDEN MÉDICA" not in (r.dictamen or "")
        assert any("no está entre los soportes" in c for c in (r.correcciones or []))


# ── 19. La factura sacada del texto le llega al servicio ────────────────────


class TestLaFacturaDelTextoLlegaAlServicio:
    TEXTO = f"{FACTURA}\t{SO3401}"

    def test_el_servicio_recibe_la_factura_rescatada(self, client, monkeypatch, tmp_path):
        monkeypatch.setenv("GLOSA_AUDITOR_FORENSE_PREPASS", "0")
        _servidor(
            monkeypatch,
            tmp_path,
            [(HEV, "HEV", "historia_clinica"), (FEV, "FEV", "factura_electronica")],
        )
        servicio = _servicio_que_guarda_el_contexto()
        resp = _analizar_por_la_ruta(client, servicio, numero_factura="", texto=self.TEXTO)
        assert resp.status_code == 200, resp.text
        data = servicio.analizar.call_args.args[0]
        assert data.numero_factura == FACTURA, "antes llegaba vacía"

    def test_campo_vacio_y_campo_lleno_dan_lo_mismo(self, client, monkeypatch, tmp_path):
        """El HEV escaneado no se pudo leer (se cortó la red) y el gestor subió
        la orden. Con el campo vacío, la red no veía el índice: quitaba «LA
        HISTORIA CLÍNICA» y «Revisado» decía a la vez que el HEV está y que no."""
        from app.api.routers import analizar as ruta

        monkeypatch.setenv("GLOSA_AUDITOR_FORENSE_PREPASS", "0")
        _servidor(
            monkeypatch,
            tmp_path,
            [(HEV, "HEV", "historia_clinica"), (FEV, "FEV", "factura_electronica")],
            textos={HEV: ""},
            ocr="corte",
        )

        async def _lo_subido(archivos, req_id, capturar_raw=False, **k):
            return ORDEN_CORTA, 1, None

        monkeypatch.setattr(ruta, "_extraer_pdfs", _lo_subido)
        servicio = _motor_con_la_ia_de_mentiras(monkeypatch, _escrito("SO3401"))
        salidas = []
        for campo in (FACTURA, ""):
            resp = _analizar_por_la_ruta(client, servicio, numero_factura=campo, texto=self.TEXTO)
            assert resp.status_code == 200, resp.text
            salidas.append(resp.json())
        lleno, vacio = salidas
        assert "LA HISTORIA CLÍNICA, LA ORDEN MÉDICA" in lleno["dictamen"]
        assert "LA HISTORIA CLÍNICA, LA ORDEN MÉDICA" in vacio["dictamen"]
        assert not any("no está entre los soportes" in c for c in vacio["correcciones"])
        assert sorted(vacio["correcciones"]) == sorted(lleno["correcciones"])


# ── 20. El rótulo de la copia no dice «que va arriba» si lo subido no cupo ──


class TestElRotuloDeLaCopiaNoMiente:
    @staticmethod
    def _contexto(largos: list[int]) -> str:
        from app.api.routers.analizar import _rotulo_de_la_copia

        subidos = [f"orden_{i}.pdf" for i in range(len(largos) - 1)] + ["Soportes 538275.pdf"]
        partes = [
            f"═══ DOCUMENTO: {n} ═══\n\n" + ("renglon de lo subido numero tal. " * (largo // 33))
            for n, largo in zip(subidos, largos)
        ]
        return (
            "\n\n".join(partes)
            + "\n\n"
            + _rotulo_de_la_copia("HEV", HEV, "Soportes 538275.pdf")
            + f"\n\n═══ SOPORTE AUTO (FEV): {FEV} ═══\n\n"
            + TEXTO_FEV[:5000]
        )

    def test_si_lo_subido_no_cupo_no_dice_que_va_arriba(self):
        from app.services.glosa_ia_prompts import recortar_soportes_con_reparto

        texto = recortar_soportes_con_reparto(
            self._contexto([13_304, 13_204, 13_204, 4_322]), 40_000
        )
        assert "═══ DOCUMENTO: Soportes 538275.pdf ═══" not in texto
        assert "que va arriba" not in texto, "antes decía que el texto iba arriba"
        # El rótulo sigue, con su tipo: el HEV sí está en el expediente.
        assert f"═══ SOPORTE AUTO (HEV): {HEV} ═══" in texto
        assert "«Soportes 538275.pdf»" in texto and "no cupo" in texto

    def test_si_lo_subido_cupo_el_rotulo_queda_igual(self):
        from app.api.routers.analizar import _rotulo_de_la_copia
        from app.services.glosa_ia_prompts import recortar_soportes_con_reparto

        texto = recortar_soportes_con_reparto(self._contexto([32_000, 1_500]), 40_000)
        assert "═══ DOCUMENTO: Soportes 538275.pdf ═══" in texto
        assert _rotulo_de_la_copia("HEV", HEV, "Soportes 538275.pdf").strip() in texto


# ── 21. «De ese mismo tipo» también por las palabras del nombre ─────────────


class TestElTipoDeLoSubidoPorSuNombre:
    @pytest.mark.parametrize(
        "subido, pagados",
        [
            ("historia clinica 538275.pdf", [EPI]),
            ("HC_538275.pdf", [EPI]),
            ("epicrisis 538275.pdf", [HEV]),
            ("HEV_900006037_HUS538275_ingreso.pdf", [EPI]),
            # Un nombre que no dice qué es: se paga lo de siempre.
            ("Soportes 538275.pdf", [HEV, EPI]),
        ],
    )
    async def test_no_se_paga_el_ocr_del_tipo_que_ya_subio(
        self, monkeypatch, tmp_path, subido, pagados
    ):
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        con_ocr = _servidor(
            monkeypatch,
            tmp_path,
            [(HEV, "HEV", "historia_clinica"), (EPI, "EPI", "epicrisis")],
            textos={HEV: "", EPI: ""},
        )
        texto = f"═══ DOCUMENTO: {subido} ═══\n\n" + "NOTA MEDICA DEL GESTOR. " * 40
        await _extraer_soportes_del_servidor(
            FACTURA, texto, "t", "SO3401", con_lectura_de_pago=True
        )
        assert con_ocr == pagados

    def test_hc_con_guion_bajo_es_historia_clinica(self):
        from app.services.extractor_folios import _clase_del_soporte

        assert _clase_del_soporte("HC_538275.pdf") == "historia_clinica"
        assert _clase_del_soporte("HCX_538275.pdf") is None


# ── 22. El mismo escaneado con otro nombre no se paga dos veces ─────────────


class TestElMismoArchivoNoSePagaDosVeces:
    async def test_los_mismos_bytes_no_pasan_otra_vez_por_el_ocr(self, monkeypatch, tmp_path):
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        con_ocr = _servidor(
            monkeypatch,
            tmp_path,
            [(HEV, "HEV", "historia_clinica"), (FEV, "FEV", "factura_electronica")],
            textos={HEV: ""},
        )
        bytes_del_hev = (tmp_path / HEV).read_bytes()
        subido = "═══ DOCUMENTO: Soportes 538275.pdf ═══\n\n" + "EVOLUCION DEL OCR. " * 60
        contexto = await _extraer_soportes_del_servidor(
            FACTURA,
            subido,
            "t",
            "SO3401",
            huellas_de_lo_subido={hashlib.sha256(bytes_del_hev).hexdigest(): "Soportes 538275.pdf"},
        )
        assert con_ocr == [], "antes se volvía a pagar el OCR del HEV"
        assert (
            f"═══ SOPORTE AUTO (HEV): {HEV} ═══ (el mismo texto de «Soportes 538275.pdf»"
            in contexto
        )
        assert _rotulos(contexto) == ["HEV", "FEV"]

    async def test_lo_subido_sin_texto_no_cuenta_como_copia(self, monkeypatch, tmp_path):
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        con_ocr = _servidor(
            monkeypatch, tmp_path, [(HEV, "HEV", "historia_clinica")], textos={HEV: ""}
        )
        bytes_del_hev = (tmp_path / HEV).read_bytes()
        subido = "═══ DOCUMENTO: Soportes 538275.pdf ═══\n\n--- PÁG 1 ---\n"
        await _extraer_soportes_del_servidor(
            FACTURA,
            subido,
            "t",
            "SO3401",
            huellas_de_lo_subido={hashlib.sha256(bytes_del_hev).hexdigest(): "Soportes 538275.pdf"},
            con_lectura_de_pago=True,
        )
        assert con_ocr == [HEV]

    def test_la_ruta_le_pasa_las_huellas_de_lo_subido(self, client, monkeypatch, tmp_path):
        monkeypatch.setenv("GLOSA_AUDITOR_FORENSE_PREPASS", "0")
        con_ocr = _servidor(
            monkeypatch,
            tmp_path,
            [(HEV, "HEV", "historia_clinica"), (FEV, "FEV", "factura_electronica")],
            textos={HEV: ""},
        )
        bytes_del_hev = (tmp_path / HEV).read_bytes()
        servicio = _servicio_que_guarda_el_contexto()
        resp = _analizar_por_la_ruta(
            client,
            servicio,
            files=[
                ("archivos", ("Soportes 538275.pdf", io.BytesIO(bytes_del_hev), "application/pdf"))
            ],
        )
        assert resp.status_code == 200, resp.text
        assert con_ocr == [HEV], "una vez, la de lo subido"
        contexto = servicio.analizar.call_args.args[1]
        assert f"(HEV): {HEV} ═══ (el mismo texto de «Soportes 538275.pdf»" in contexto


# ── 23. La nota de lo que no se leyó va donde el recorte no la quita ────────

ORDEN_DE_7000 = "═══ DOCUMENTO: ORDEN_MEDICA.pdf ═══\n\n" + (
    "ORDEN MEDICA: SE ORDENA ECOGRAFIA 881202 POR EL MEDICO TRATANTE. " * 105
)


class TestLaNotaDeLoNoLeidoLlegaALaIA:
    def test_con_lo_subido_largo_la_nota_sobrevive_al_recorte(self, client, monkeypatch, tmp_path):
        # P-87: la lectura de pago del servidor es del caso difícil; esta prueba mira ese camino.
        monkeypatch.setattr("app.api.routers.analizar._se_ve_dificil", lambda *a, **k: True)
        from app.api.routers import analizar as ruta
        from app.services.glosa_ia_prompts import recortar_soportes_con_reparto

        monkeypatch.setenv("GLOSA_AUDITOR_FORENSE_PREPASS", "0")
        _servidor(
            monkeypatch,
            tmp_path,
            [(HEV, "HEV", "historia_clinica"), (FEV, "FEV", "factura_electronica")],
            textos={HEV: "", FEV: TEXTO_FEV},
            ocr="corte",
        )

        async def _lo_subido(archivos, req_id, capturar_raw=False, **k):
            return ORDEN_DE_7000, 1, None

        monkeypatch.setattr(ruta, "_extraer_pdfs", _lo_subido)
        servicio = _servicio_que_guarda_el_contexto()
        resp = _analizar_por_la_ruta(client, servicio)
        assert resp.status_code == 200, resp.text
        contexto = servicio.analizar.call_args.args[1]
        prompt = recortar_soportes_con_reparto(contexto, 12_000)
        assert f"no se pudo leer el texto de «{HEV}»" in prompt, "antes el recorte la quitaba"
        # Una sola vez, y en el inventario.
        assert contexto.count(f"no se pudo leer el texto de «{HEV}»") == 1
        inventario = contexto.split("═══ FIN DEL INVENTARIO ═══")[0]
        assert f"no se pudo leer el texto de «{HEV}»" in inventario
        assert any(HEV in c and "no se pudo leer" in c for c in resp.json()["correcciones"])


# ── 24. Si el auditor forense sí recibió ese PDF, la nota lo dice ───────────


class TestLaNotaSabeQueElForenseLoLeyo:
    @staticmethod
    def _correr(client, monkeypatch, tmp_path, respaldo_texto: bool):
        import app.services.auditor_forense as af
        from app.api.routers import analizar as ruta

        monkeypatch.setenv("GLOSA_AUDITOR_FORENSE_PREPASS", "1")
        _servidor(
            monkeypatch,
            tmp_path,
            [(HEV, "HEV", "historia_clinica"), (FEV, "FEV", "factura_electronica")],
            textos={HEV: ""},
            ocr="lento",
        )
        monkeypatch.setattr(ruta, "_ESPERA_MAXIMA_OCR_DEL_SERVIDOR_S", 0.05, raising=False)

        async def _lo_subido(archivos, req_id, capturar_raw=False, **k):
            return ORDEN_CORTA, 1, None

        recibidos: list[str] = []

        async def _forense(factura, texto_glosa, pdfs_raw=None, contexto_pdf_texto="", **k):
            recibidos.extend(n for n, _b in pdfs_raw or [])
            r = {"evidencia": f"{HEV} — FOLIO 3 — 12/04/2026 — nota de ingreso", "error": None}
            if respaldo_texto:
                r.update(respaldo_texto=True, error="sin conexión")
            return {**r, "cache_hit": False, "modelo": "mock"}

        monkeypatch.setattr(ruta, "_extraer_pdfs", _lo_subido)
        monkeypatch.setattr(af, "evidencia_para_dictamen", _forense)
        servicio = _servicio_que_guarda_el_contexto()
        resp = _analizar_por_la_ruta(client, servicio)
        assert resp.status_code == 200, resp.text
        return recibidos, servicio.analizar.call_args.args[1], resp.json()["correcciones"]

    def test_la_nota_y_el_aviso_dicen_que_el_forense_lo_recibio(
        self, client, monkeypatch, tmp_path
    ):
        # P-87: la lectura de pago del servidor es del caso difícil; esta prueba mira ese camino.
        monkeypatch.setattr("app.api.routers.analizar._se_ve_dificil", lambda *a, **k: True)
        recibidos, contexto, correcciones = self._correr(client, monkeypatch, tmp_path, False)
        assert HEV in recibidos
        nota = contexto[contexto.index(f"no se pudo leer el texto de «{HEV}»") :].split(")")[0]
        assert "no afirmes lo que dice" not in nota, "antes chocaba con el mapa de folios"
        assert "auditor forense" in nota
        aviso = next(c for c in correcciones if HEV in c and "no se pudo leer" in c)
        assert "auditor forense" in aviso
        assert "sin el texto de ese documento" not in aviso

    def test_con_el_mapa_de_groq_la_nota_queda_como_antes(self, client, monkeypatch, tmp_path):
        """El mapa que arma Groq sale del texto: no leyó el escaneado."""
        # P-87: la lectura de pago del servidor es del caso difícil; esta prueba mira ese camino.
        monkeypatch.setattr("app.api.routers.analizar._se_ve_dificil", lambda *a, **k: True)
        _recibidos, contexto, correcciones = self._correr(client, monkeypatch, tmp_path, True)
        nota = contexto[contexto.index(f"no se pudo leer el texto de «{HEV}»") :].split(")")[0]
        assert "no afirmes lo que dice" in nota
        aviso = next(c for c in correcciones if HEV in c and "no se pudo leer" in c)
        assert "sin el texto de ese documento" in aviso
