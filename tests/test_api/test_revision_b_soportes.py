"""Lo que confirmó la segunda revisión en contra de MP-04 (19-10-2026).

MP-04 («P-75 - se suma», Yesid, 19-10): los PDF que sube el gestor se SUMAN a
los soportes del servidor de radicación que lee la IA. La segunda revisión
encontró que, como quedó, lo subido todavía le quitaba al servidor cosas que la
IA sí leía antes. Lo que se decidió el 19-10 y se prueba aquí (los números son
los de la revisión):

25. Lo que pide la causal se lee SIEMPRE, con OCR si está escaneado, como antes
    de MP-04, salvo que lo subido con texto ya sea de ese mismo tipo. La red que
    quita de la relación un documento «que no está entre los soportes» cuenta
    como aportado lo que está en el índice del servidor. Con lo subido con
    texto, el OCR del servidor tiene un tiempo máximo: si se pasa o se corta la
    red, el análisis sigue sin ese documento y lo dice.
26. Dos textos solo son copia si son el mismo texto entero: la página 1 de una
    historia de 12 no es la historia.
27. Lo que se salta por copia deja su rótulo con el tipo: la historia clínica
    sí está, aunque se haya subido con otro nombre.
28. El aviso de la pantalla ya no promete que no se paga lectura.
30. El « (1)» no vuelve copia a nadie: entre lo subido no se junta nada, y
    contra el servidor manda el texto.

Los PDF de la página 1 y de la historia de 12 se arman con reportlab y se leen
con el lector de verdad (`PdfService.extraer`). Los demás textos son inventados,
sin pacientes reales.
"""

from __future__ import annotations

import asyncio
import re

import pytest

import app.services.soportes_autodiscovery_service as sas

FACTURA = "HUS0000538275"
HEV = "HEV_900006037_HUS538275.pdf"
EPI = "EPI_900006037_HUS538275.pdf"
FEV = "FEV_900006037_HUS538275.pdf"
SO3401 = "SO3401 FALTA ORDEN MEDICA DEL PROCEDIMIENTO. VALOR OBJETADO $85.000"
# La orden médica de una página que sube el gestor: unas 600 letras con texto.
ORDEN_CORTA = "═══ DOCUMENTO: ORDEN_MEDICA.pdf ═══\n\n" + (
    "ORDEN MEDICA: SE ORDENA ECOGRAFIA 881202 POR EL MEDICO TRATANTE. " * 10
)
ORDEN_LARGA = "═══ DOCUMENTO: ORDEN_MEDICA.pdf ═══\n\n" + (
    "ORDEN MEDICA: SE ORDENA ECOGRAFIA 881202 POR EL MEDICO TRATANTE. " * 60
)
TEXTO_DEL_OCR = "EVOLUCION: PACIENTE CON ORDEN DE ECOGRAFIA 881202 REALIZADA EL 12/04/2026. " * 30
LA_RELACION = (
    "EL HOSPITAL ANEXA LA HISTORIA CLÍNICA, LA ORDEN MÉDICA Y LA FACTURA ELECTRÓNICA DEL SERVICIO."
)


def _indice_de(monkeypatch, soportes: list[dict]) -> None:
    class _Indice:
        def lookup(self, factura, auto_rebuild=True):
            return list(soportes) if str(factura).strip() == FACTURA else []

        def stats(self):
            return {"construyendo": False}

    monkeypatch.setattr(sas, "get_indexer", lambda: _Indice())


def _servidor(monkeypatch, tmp_path, archivos, textos=None, ocr="bien"):
    """El servidor de radicación con `archivos` [(nombre, código, tipo)].

    `textos`: el texto propio de cada PDF («» = escaneado). `ocr`: lo que hace
    el OCR, que se cobra: «bien», «corte» (se corta la red) o «lento» (no
    termina). Devuelve la lista de los nombres que pasaron por el OCR.
    """
    from app.services.pdf_service import ErrorOCR

    textos = dict(textos or {})
    soportes = []
    for nombre, codigo, tipo in archivos:
        ruta = tmp_path / nombre
        ruta.write_bytes(b"%PDF-1.4\n" + nombre.encode() + b"|" + b"x" * 200)
        soportes.append(
            {"nombre_archivo": nombre, "ruta": str(ruta), "tipo_codigo": codigo, "tipo": tipo}
        )
    _indice_de(monkeypatch, soportes)

    def _nombre(contenido: bytes) -> str:
        return contenido[9:].split(b"|", 1)[0].decode()

    async def _nativo(self, contenido):
        nombre = _nombre(contenido)
        return textos.get(nombre, f"{nombre}: " + "texto propio del servidor. " * 40)

    con_ocr: list[str] = []

    async def _ocr(self, contenido, **k):
        texto = await _nativo(self, contenido)
        if len(texto) >= 300:
            return texto, "nativo"
        # P-87: sin la lectura de pago, solo lo que el PDF ya trae (como el real).
        if k.get("con_pago") is False:
            return texto, "vacio"
        con_ocr.append(_nombre(contenido))
        if ocr == "corte":
            raise ErrorOCR("OCR de Gemini cortado por red (ReadTimeout)")
        if ocr == "lento":
            await asyncio.sleep(5)
        return TEXTO_DEL_OCR, "gemini-pdf"

    monkeypatch.setattr("app.services.pdf_service.PdfService.extraer", _nativo)
    monkeypatch.setattr("app.services.pdf_service.PdfService.extraer_con_ocr", _ocr)
    return con_ocr


def _rotulos(contexto: str) -> list[str]:
    return re.findall(r"═══ SOPORTE AUTO \(([^)]*)\)", contexto)


# ── 25. Lo que pide la causal se lee siempre ────────────────────────────────


class TestLoQuePideLaCausalSeLeeSiempre:
    """SO3401 pide la historia clínica y la epicrisis. Antes de MP-04, con lo
    subido de menos de 1.000 letras, el HEV escaneado sí pasaba por el OCR; con
    MP-04, bastaba una orden de 300 letras para que no se leyera."""

    @pytest.mark.parametrize("subido", [ORDEN_CORTA, ORDEN_LARGA], ids=["600_letras", "3600"])
    async def test_con_una_orden_subida_la_historia_escaneada_si_se_lee(
        self, monkeypatch, tmp_path, subido
    ):
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        con_ocr = _servidor(
            monkeypatch,
            tmp_path,
            [(HEV, "HEV", "historia_clinica"), (FEV, "FEV", "factura_electronica")],
            textos={HEV: ""},
        )
        contexto = await _extraer_soportes_del_servidor(
            FACTURA, subido, "t", "SO3401", con_lectura_de_pago=True
        )
        assert con_ocr == [HEV], "antes no se pagaba y la IA no leía la historia"
        assert _rotulos(contexto) == ["HEV", "FEV"]
        assert "PACIENTE CON ORDEN DE ECOGRAFIA" in contexto

    async def test_si_lo_subido_ya_es_de_ese_tipo_no_se_paga_otra_vez(self, monkeypatch, tmp_path):
        """La excepción: el gestor ya subió una historia clínica con texto."""
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        con_ocr = _servidor(
            monkeypatch,
            tmp_path,
            [(HEV, "HEV", "historia_clinica"), (EPI, "EPI", "epicrisis")],
            textos={HEV: ""},
        )
        subido = "═══ DOCUMENTO: HEV_900006037_HUS538275_ingreso.pdf ═══\n\n" + (
            "NOTA DE INGRESO: PACIENTE CON DOLOR ABDOMINAL. " * 30
        )
        contexto = await _extraer_soportes_del_servidor(FACTURA, subido, "t", "SO3401")
        assert con_ocr == []
        assert _rotulos(contexto) == ["EPI"]

    async def test_lo_que_la_causal_no_pide_sigue_sin_ocr(self, monkeypatch, tmp_path):
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        opf = "OPF_900006037_HUS538275.pdf"
        con_ocr = _servidor(
            monkeypatch,
            tmp_path,
            [(HEV, "HEV", "historia_clinica"), (opf, "OPF", "otros_procedimientos")],
            textos={opf: ""},
        )
        contexto = await _extraer_soportes_del_servidor(FACTURA, ORDEN_CORTA, "t", "SO3401")
        assert con_ocr == []
        assert _rotulos(contexto) == ["HEV"]


class TestElOcrDelServidorNoDetieneLaGlosa:
    """Con lo subido con texto, el OCR del servidor no deja la glosa detenida:
    si se corta la red o pasa del tiempo máximo, sigue sin ese documento y lo
    dice. Sin nada subido con texto rige el cortacircuito del 03-09."""

    async def test_si_se_corta_la_red_sigue_sin_ese_documento_y_lo_dice(
        self, monkeypatch, tmp_path
    ):
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        con_ocr = _servidor(
            monkeypatch,
            tmp_path,
            [(HEV, "HEV", "historia_clinica"), (FEV, "FEV", "factura_electronica")],
            textos={HEV: ""},
            ocr="corte",
        )
        avisos: list[str] = []
        no_leidos: list[tuple[str, str]] = []
        contexto = await _extraer_soportes_del_servidor(
            FACTURA,
            ORDEN_CORTA,
            "t",
            "SO3401",
            avisos=avisos,
            no_leidos=no_leidos,
            con_lectura_de_pago=True,
        )
        assert con_ocr == [HEV]
        assert _rotulos(contexto) == ["FEV"]
        # A la IA: está en el expediente, pero su texto no se leyó. Desde la
        # tercera revisión (hallazgo 23) la nota la pone la ruta en el
        # inventario, que el recorte no quita: aquí solo se informa.
        assert no_leidos == [(HEV, "se cortó la red")]
        # Al gestor, en «Revisado».
        assert len(avisos) == 1
        assert HEV in avisos[0] and "se cortó la red" in avisos[0]
        assert "antes de radicar" in avisos[0]

    async def test_si_pasa_del_tiempo_maximo_sigue_sin_ese_documento(self, monkeypatch, tmp_path):
        from app.api.routers import analizar as ruta

        _servidor(
            monkeypatch,
            tmp_path,
            [(HEV, "HEV", "historia_clinica"), (FEV, "FEV", "factura_electronica")],
            textos={HEV: ""},
            ocr="lento",
        )
        monkeypatch.setattr(ruta, "_ESPERA_MAXIMA_OCR_DEL_SERVIDOR_S", 0.05, raising=False)
        avisos: list[str] = []
        contexto = await asyncio.wait_for(
            ruta._extraer_soportes_del_servidor(
                FACTURA, ORDEN_CORTA, "t", "SO3401", avisos=avisos, con_lectura_de_pago=True
            ),
            timeout=3,
        )
        assert _rotulos(contexto) == ["FEV"]
        assert len(avisos) == 1 and HEV in avisos[0] and "segundos" in avisos[0]

    async def test_el_tope_es_de_un_minuto(self):
        from app.api.routers.analizar import _ESPERA_MAXIMA_OCR_DEL_SERVIDOR_S

        assert _ESPERA_MAXIMA_OCR_DEL_SERVIDOR_S == 60.0

    async def test_sin_nada_subido_con_texto_el_corte_detiene_la_glosa_como_antes(
        self, monkeypatch, tmp_path
    ):
        from app.api.routers.analizar import _extraer_soportes_del_servidor
        from app.services.pdf_service import ErrorOCR

        _servidor(
            monkeypatch, tmp_path, [(HEV, "HEV", "historia_clinica")], textos={HEV: ""}, ocr="corte"
        )
        with pytest.raises(ErrorOCR):
            await _extraer_soportes_del_servidor(
                FACTURA, "", "t", "SO3401", avisos=[], con_lectura_de_pago=True
            )

    def test_la_ruta_responde_y_el_aviso_sale_en_revisado(self, client, monkeypatch, tmp_path):
        # P-87: la lectura de pago del servidor es del caso difícil; esta prueba mira ese camino.
        monkeypatch.setattr("app.api.routers.analizar._se_ve_dificil", lambda *a, **k: True)
        from unittest.mock import AsyncMock, MagicMock

        from app.api.deps import get_usuario_actual
        from app.api.routers import analizar as ruta
        from app.main import app
        from app.models.db import UsuarioRecord
        from app.models.schemas import GlosaResult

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
        servicio = MagicMock()
        servicio.analizar = AsyncMock(
            return_value=GlosaResult(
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
        )
        app.dependency_overrides[get_usuario_actual] = lambda: UsuarioRecord(
            id=1, email="auditor@hus.gov.co", nombre="Auditor", rol="AUDITOR", activo=1
        )
        app.dependency_overrides[ruta.get_glosa_service] = lambda: servicio
        try:
            resp = client.post(
                "/analizar",
                data={
                    "eps": "NUEVA EPS",
                    "etapa": "RESPUESTA",
                    "valor_aceptado": "0",
                    "tabla_excel": SO3401,
                    "numero_factura": FACTURA,
                },
            )
        finally:
            app.dependency_overrides.pop(get_usuario_actual, None)
            app.dependency_overrides.pop(ruta.get_glosa_service, None)
        assert resp.status_code == 200, resp.text
        assert any(HEV in c and "no se pudo leer" in c for c in resp.json()["correcciones"])


class TestLaRedCuentaLoQueEstaEnElServidor:
    """`_borrar_documentos_no_aportados` solo miraba los rótulos del contexto.
    El HEV que no se leyó (o que vino subido con otro nombre) no tiene rótulo,
    y la red le quitaba «LA HISTORIA CLÍNICA,» al escrito con un aviso falso,
    aunque el inventario y el prompt le decían a la IA que sí está."""

    CTX_SIN_HEV = (
        ORDEN_CORTA
        + f"\n\n═══ SOPORTE AUTO (FEV): {FEV} ═══\n\n"
        + "FACTURA ELECTRONICA DE VENTA HUS538275. " * 20
    )

    def test_la_historia_que_esta_en_el_indice_no_se_borra(self):
        from app.services.glosa_service import _borrar_documentos_no_aportados

        assert _borrar_documentos_no_aportados(
            LA_RELACION, self.CTX_SIN_HEV, tipos_del_servidor={"historia_clinica"}
        ) == (LA_RELACION, [])

    def test_sin_el_indice_sigue_quitando_lo_que_no_esta(self):
        from app.services.glosa_service import _borrar_documentos_no_aportados

        limpio, fuera = _borrar_documentos_no_aportados(
            LA_RELACION, self.CTX_SIN_HEV, tipos_del_servidor={"factura_electronica"}
        )
        assert fuera == ["historia clínica"]
        assert "LA HISTORIA CLÍNICA" not in limpio

    def test_los_tipos_salen_del_mismo_indice_que_el_soporte_que_piden(self, monkeypatch):
        from app.services.anexos_soportes import (
            el_soporte_que_piden_y_donde_esta,
            tipos_en_el_expediente,
        )

        _indice_de(
            monkeypatch,
            [
                {"nombre_archivo": HEV, "ruta": "/srv/" + HEV, "tipo": "historia_clinica"},
                {"nombre_archivo": FEV, "ruta": "/srv/" + FEV, "tipo": "factura_electronica"},
            ],
        )
        assert tipos_en_el_expediente(FACTURA) == {"historia_clinica", "factura_electronica"}
        assert tipos_en_el_expediente("") == frozenset()
        assert tipos_en_el_expediente("HUS0000000001") == frozenset()
        # El mismo cruce que le ordena a la IA nombrar el HEV.
        assert f"archivo «{HEV}»" in el_soporte_que_piden_y_donde_esta("SO3401", FACTURA)

    def test_sin_indice_no_cuenta_nada(self, monkeypatch):
        from app.services.anexos_soportes import tipos_en_el_expediente

        def _roto():
            raise RuntimeError("índice no disponible")

        monkeypatch.setattr(sas, "get_indexer", _roto)
        assert tipos_en_el_expediente(FACTURA) == frozenset()

    @pytest.mark.parametrize(
        "con_hev, se_borra", [(True, False), (False, True)], ids=["hev_en_el_indice", "sin_hev"]
    )
    async def test_el_motor_completo_no_borra_la_historia_que_esta(
        self, monkeypatch, con_hev, se_borra
    ):
        """Por el motor de verdad, con la IA de mentiras: el escrito nombra la
        historia clínica y el HEV del servidor no llegó con rótulo."""
        import app.services.dictamen_directo as dd
        import app.services.few_shot_gold as fsg
        import app.services.glosa_service as gs
        from app.models.schemas import GlosaInput

        for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
            monkeypatch.delenv(v, raising=False)
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
        monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
        monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
        monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
        soportes = [{"nombre_archivo": FEV, "ruta": "/srv/" + FEV, "tipo": "factura_electronica"}]
        if con_hev:
            soportes.insert(
                0, {"nombre_archivo": HEV, "ruta": "/srv/" + HEV, "tipo": "historia_clinica"}
            )
        _indice_de(monkeypatch, soportes)
        escrito = (
            "ESE HUS NO ACEPTA LA GLOSA SO3401 APLICADA POR CONCEPTO DE SOPORTES. "
            + LA_RELACION
            + " EN ESE ORDEN DE IDEAS, SE SOLICITA RESPETUOSAMENTE EL LEVANTAMIENTO DE LA "
            "GLOSA SO3401 Y EL RECONOCIMIENTO ÍNTEGRO DEL VALOR FACTURADO."
        )

        async def fake_ia(self, system, user, eps="", codigo="", **k):
            if k.get("llamada_corta"):
                return ("PUEDE_RADICAR: SI\nCALIDAD: 80\nRESUMEN: x\nHALLAZGOS:\n", "stub")
            return (f"<paciente>N/A</paciente><argumento>{escrito}</argumento>", "stub")

        monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
        data = GlosaInput(
            eps="NUEVA EPS",
            etapa="INICIAL",
            tabla_excel=SO3401,
            valor_aceptado="0",
            numero_factura=FACTURA,
        )
        r = await gs.GlosaService(groq_api_key=None).analizar(
            data, TestLaRedCuentaLoQueEstaEnElServidor.CTX_SIN_HEV, contratos_db={}
        )
        aviso = any("no está entre los soportes" in c for c in (r.correcciones or []))
        assert aviso is se_borra
        assert ("LA HISTORIA CLÍNICA, LA ORDEN MÉDICA" in (r.dictamen or "")) is not se_borra


# ── 26. Un extracto no es una copia ─────────────────────────────────────────


def _historia_de_12(carpeta) -> tuple[bytes, bytes]:
    """(la historia de 12 páginas, su página 1 sola), como PDF de verdad."""
    from io import BytesIO

    pytest.importorskip("reportlab")
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas

    def _pagina(c, n):
        t = c.beginText(40, 750)
        t.textLine("E.S.E. HOSPITAL UNIVERSITARIO DE SANTANDER - HISTORIA CLINICA")
        t.textLine(f"FACTURA HUS538275  INGRESO 778899  PAGINA {n}")
        if n == 1:
            renglones = [
                "NOTA DE INGRESO 11/04/2026: PACIENTE DE 54 ANOS CON DOLOR ABDOMINAL AGUDO,",
                "SE SOLICITA VALORACION POR CIRUGIA GENERAL Y ECOGRAFIA DE ABDOMEN TOTAL.",
            ] * 14
        else:
            renglones = [
                f"EVOLUCION DIA {n}: PACIENTE ESTABLE, TOLERA VIA ORAL, SE CONTINUA MANEJO.",
                f"NOTA DE ENFERMERIA {n}: SIGNOS VITALES DENTRO DE LIMITES NORMALES.",
            ] * 14
        for renglon in renglones:
            t.textLine(renglon)
        c.drawText(t)
        c.showPage()

    pdfs = []
    for paginas in (range(1, 13), range(1, 2)):
        buf = BytesIO()
        c = canvas.Canvas(buf, pagesize=letter)
        for n in paginas:
            _pagina(c, n)
        c.save()
        pdfs.append(buf.getvalue())
    return pdfs[0], pdfs[1]


class TestUnExtractoNoEsUnaCopia:
    async def test_la_pagina_1_de_una_historia_de_12_no_es_la_historia(self, monkeypatch, tmp_path):
        """El gestor sube solo la página 1 (sacada con la caja de herramientas PDF).
        Antes la huella miraba las primeras 1.500 letras, que son las de la
        página 1, y la historia completa del servidor se descartaba como copia."""
        from app.api.routers.analizar import _extraer_soportes_del_servidor
        from app.services.pdf_service import PdfService

        completa, pagina_1 = _historia_de_12(tmp_path)
        ruta = tmp_path / HEV
        ruta.write_bytes(completa)
        _indice_de(
            monkeypatch,
            [
                {
                    "nombre_archivo": HEV,
                    "ruta": str(ruta),
                    "tipo_codigo": "HEV",
                    "tipo": "historia_clinica",
                }
            ],
        )
        texto_1 = await PdfService().extraer(pagina_1)
        subido = "═══ DOCUMENTO: ingreso.pdf ═══\n\n" + texto_1
        contexto = await _extraer_soportes_del_servidor(FACTURA, subido, "t", "SO3401")
        assert _rotulos(contexto) == ["HEV"], "antes no llegaba nada del servidor"
        assert "EVOLUCION DIA 2" in contexto

    async def test_la_misma_historia_entera_con_otro_nombre_si_es_copia(
        self, monkeypatch, tmp_path
    ):
        from app.api.routers.analizar import _extraer_soportes_del_servidor
        from app.services.pdf_service import PdfService

        completa, _ = _historia_de_12(tmp_path)
        ruta = tmp_path / HEV
        ruta.write_bytes(completa)
        _indice_de(
            monkeypatch,
            [
                {
                    "nombre_archivo": HEV,
                    "ruta": str(ruta),
                    "tipo_codigo": "HEV",
                    "tipo": "historia_clinica",
                }
            ],
        )
        subido = "═══ DOCUMENTO: Soportes 538275.pdf ═══\n\n" + await PdfService().extraer(completa)
        contexto = await _extraer_soportes_del_servidor(FACTURA, subido, "t", "SO3401")
        assert "EVOLUCION DIA" not in contexto, "el mismo texto no se lee dos veces"


# ── 27. La copia deja su rótulo con el tipo ─────────────────────────────────

TEXTO_HEV = "EVOLUCION MEDICA: PACIENTE CON DOLOR ABDOMINAL, SE REALIZA ECOGRAFIA 881202. " * 30


class TestLaCopiaDejaSuRotulo:
    async def test_la_historia_subida_con_otro_nombre_deja_el_rotulo_hev(
        self, monkeypatch, tmp_path
    ):
        from app.api.routers.analizar import _extraer_soportes_del_servidor
        from app.services.glosa_service import _borrar_documentos_no_aportados

        _servidor(
            monkeypatch,
            tmp_path,
            [(HEV, "HEV", "historia_clinica"), (FEV, "FEV", "factura_electronica")],
            textos={HEV: TEXTO_HEV},
        )
        subido = "═══ DOCUMENTO: Soportes 538275.pdf ═══\n\n" + TEXTO_HEV
        auto = await _extraer_soportes_del_servidor(FACTURA, subido, "t", "SO3401")
        assert (
            f"═══ SOPORTE AUTO (HEV): {HEV} ═══ (el mismo texto de «Soportes 538275.pdf», "
            "que va arriba)"
        ) in auto
        assert auto.count("EVOLUCION MEDICA") == 0, "el texto no se repite"
        assert _rotulos(auto) == ["HEV", "FEV"]
        # La red, con el contexto como lo arma `_analizar_impl` y sin el índice.
        assert _borrar_documentos_no_aportados(LA_RELACION, subido + "\n\n" + auto) == (
            LA_RELACION,
            [],
        )

    async def test_la_misma_historia_con_el_mismo_nombre_tambien(self, monkeypatch, tmp_path):
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        _servidor(monkeypatch, tmp_path, [(HEV, "HEV", "historia_clinica")])
        subido = f"═══ DOCUMENTO: {HEV.lower()} ═══\n\n" + TEXTO_HEV
        auto = await _extraer_soportes_del_servidor(FACTURA, subido, "t", "SO3401")
        assert f"═══ SOPORTE AUTO (HEV): {HEV} ═══ (el mismo texto de «{HEV.lower()}»" in auto
        assert "texto propio del servidor" not in auto

    async def test_lo_subido_sin_texto_no_deja_rotulo(self, monkeypatch, tmp_path):
        """Si lo subido no trajo texto, la IA no recibió nada: no se dice que sí."""
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        _servidor(monkeypatch, tmp_path, [(HEV, "HEV", "historia_clinica")])
        subido = f"═══ DOCUMENTO: {HEV} ═══\n\n--- PÁG 1 ---\n"
        auto = await _extraer_soportes_del_servidor(FACTURA, subido, "t", "SO3401")
        assert "el mismo texto de" not in auto

    def test_el_rotulo_no_se_parte_al_recortar(self):
        from app.services.glosa_ia_prompts import recortar_soportes_con_reparto

        rotulo = f"═══ SOPORTE AUTO (HEV): {HEV} ═══ (el mismo texto de «X.pdf», que va arriba)"
        contexto = (
            "═══ DOCUMENTO: X.pdf ═══\n\n"
            + "subido " * 4000
            + f"\n\n{rotulo}\n\n═══ SOPORTE AUTO (EPI): {EPI} ═══\n\n"
            + "epicrisis " * 900
        )
        texto = recortar_soportes_con_reparto(contexto, 12_000)
        assert rotulo in texto
        for renglon in texto.splitlines():
            if "═══" in renglon:
                assert renglon.count("═══") == 2, f"rótulo partido: {renglon!r}"


# ── 28. El aviso de la pantalla no promete que no se paga ───────────────────


class TestElAvisoNoPrometeQueNoSePaga:
    @staticmethod
    def _aviso() -> str:
        from pathlib import Path

        html = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(
            encoding="utf-8"
        )
        i = html.index('class="pa-aviso pa-aviso-pdf"')
        return html[i : html.index("</div>", i)]

    def test_no_dice_que_no_se_paga(self):
        aviso = self._aviso()
        assert "no se les paga" not in aviso
        assert "no se paga" not in aviso

    def test_dice_cuando_se_paga_la_lectura(self):
        aviso = self._aviso()
        assert "pide la causal" in aviso and "OCR" in aviso
        assert "mismo tipo" in aviso
        assert "auditor forense" in aviso and "escaneados incluidos" in aviso
        assert "se paga" in aviso


# ── 30. El « (1)» no vuelve copia a nadie ───────────────────────────────────


class TestElUnoEntreParentesis:
    def test_dos_subidos_que_el_navegador_llamo_igual_se_nombran_los_dos(self, monkeypatch):
        """«soporte.pdf» (una autorización) y «soporte (1).pdf» (una orden),
        bajados del mismo portal. La IA recibió los dos: el inventario los nombra
        a los dos."""
        from app.api.routers.analizar import _inventario_de_soportes

        _indice_de(
            monkeypatch,
            [
                {"nombre_archivo": HEV, "ruta": "/srv/" + HEV, "tipo": "historia_clinica"},
                {"nombre_archivo": EPI, "ruta": "/srv/" + EPI, "tipo": "epicrisis"},
                {"nombre_archivo": FEV, "ruta": "/srv/" + FEV, "tipo": "factura_electronica"},
            ],
        )
        texto = _inventario_de_soportes(FACTURA, "t", adjuntados=["soporte.pdf", "soporte (1).pdf"])
        assert "soporte.pdf (adjuntado" in texto
        assert "soporte (1).pdf (adjuntado" in texto
        assert "Son estos 5" in texto
        assert "los 2 PDF que el gestor adjuntó" in texto

    async def test_otra_epicrisis_con_uno_entre_parentesis_si_se_lee(self, monkeypatch, tmp_path):
        """En el servidor, la epicrisis y la corregida guardada como «(1)». El
        gestor sube la primera con su nombre: la corregida es otra y se lee."""
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        epi_1 = "EPI_900006037_HUS538275 (1).pdf"
        original = "EPICRISIS ORIGINAL DEL 12/04/2026. " * 30
        _servidor(
            monkeypatch,
            tmp_path,
            [(EPI, "EPI", "epicrisis"), (epi_1, "EPI", "epicrisis")],
            textos={EPI: original, epi_1: "EPICRISIS CORREGIDA CON NOTA DEL CIRUJANO. " * 30},
        )
        subido = f"═══ DOCUMENTO: {EPI} ═══\n\n" + original
        contexto = await _extraer_soportes_del_servidor(FACTURA, subido, "t", "SO3401")
        assert "EPICRISIS CORREGIDA" in contexto, "antes la «(1)» se tomaba por copia"
        assert "EPICRISIS ORIGINAL" not in contexto

    async def test_la_copia_con_uno_entre_parentesis_y_el_mismo_texto_no_se_repite(
        self, monkeypatch, tmp_path
    ):
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        _servidor(
            monkeypatch, tmp_path, [(HEV, "HEV", "historia_clinica")], textos={HEV: TEXTO_HEV}
        )
        subido = "═══ DOCUMENTO: HEV_900006037_HUS538275 (1).pdf ═══\n\n" + TEXTO_HEV
        contexto = await _extraer_soportes_del_servidor(FACTURA, subido, "t", "SO3401")
        assert "EVOLUCION MEDICA" not in contexto
        assert f"SOPORTE AUTO (HEV): {HEV} ═══ (el mismo texto de" in contexto
