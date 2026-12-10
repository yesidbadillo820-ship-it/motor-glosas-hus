"""Los PDF que sube el gestor se SUMAN a los soportes del servidor (MP-04).

Yesid, 19-10-2026: «P-75 - se suma». Antes, si lo subido traía más de 1.000
letras, `_extraer_soportes_del_servidor` devolvía vacío y la IA no leía nada
del servidor de radicación. Y aunque se sumara, el bloque de soportes del
prompt se cortaba desde el comienzo (12.000 letras en una glosa simple): con
un PDF subido grande, lo del servidor nunca llegaba. Ahora:

- se leen los dos, primero lo subido;
- un archivo que ya vino subido (mismo nombre) no se lee dos veces;
- el corte le guarda al servidor hasta el 40 % del cupo cuando hay PDF
  subidos; sin PDF subidos el corte es el de siempre.
"""

from __future__ import annotations

import pytest

import app.services.soportes_autodiscovery_service as sas
from app.services.glosa_ia_prompts import recortar_soportes_con_reparto

FACTURA = "HUS0000538275"
SUBIDO = "═══ DOCUMENTO: HC_SUBIDA.pdf ═══\n\n" + "historia subida por el gestor " * 120


@pytest.fixture
def servidor(monkeypatch, tmp_path):
    """Dos soportes en el servidor, con texto propio."""
    soportes = []
    for nombre, tipo in (("EPI_538275.pdf", "EPI"), ("HC_SUBIDA.pdf", "HEV")):
        ruta = tmp_path / nombre
        ruta.write_bytes(b"%PDF-1.4\n" + nombre.encode() * 50)
        soportes.append(
            {
                "nombre_archivo": nombre,
                "ruta": str(ruta),
                "tipo_codigo": tipo,
                "tipo": "epicrisis" if tipo == "EPI" else "historia_clinica",
            }
        )

    class _Indice:
        def lookup(self, factura, auto_rebuild=True):
            return soportes if factura == FACTURA else []

    monkeypatch.setattr(sas, "get_indexer", lambda: _Indice())

    async def _nativo(self, contenido):
        return "texto del servidor " * 60

    async def _con_ocr(self, contenido, **k):
        return await _nativo(self, contenido), "nativo"

    monkeypatch.setattr("app.services.pdf_service.PdfService.extraer", _nativo)
    monkeypatch.setattr("app.services.pdf_service.PdfService.extraer_con_ocr", _con_ocr)
    return soportes


class TestSeLeenLosDos:
    @pytest.mark.asyncio
    async def test_con_mas_de_mil_letras_subidas_el_servidor_igual_se_lee(self, servidor):
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        assert len(SUBIDO) > 1000
        contexto = await _extraer_soportes_del_servidor(FACTURA, SUBIDO, "t", codigo_glosa="CL0101")
        assert "SOPORTE AUTO (EPI): EPI_538275.pdf" in contexto, "antes salía vacío"

    @pytest.mark.asyncio
    async def test_lo_que_ya_vino_subido_no_se_lee_dos_veces(self, servidor):
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        contexto = await _extraer_soportes_del_servidor(FACTURA, SUBIDO, "t", codigo_glosa="CL0101")
        # Del servidor queda solo su rótulo, sin el texto: así se sabe que la
        # historia clínica sí está (segunda revisión en contra, 19-10).
        assert "(HEV): HC_SUBIDA.pdf ═══ (el mismo texto de «HC_SUBIDA.pdf»" in contexto
        assert contexto.count("texto del servidor") == 60, "solo el texto de la epicrisis"

    @pytest.mark.asyncio
    async def test_sin_nada_subido_sigue_igual(self, servidor):
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        contexto = await _extraer_soportes_del_servidor(FACTURA, "", "t", codigo_glosa="CL0101")
        assert contexto.count("═══ SOPORTE AUTO") == 2


class TestElCorteLeDejaCupoAlServidor:
    SERVIDOR = (
        "\n\n═══ SOPORTE AUTO (EPI): EPI_538275.pdf ═══\n\n" + "epicrisis del servidor " * 600
    )

    def test_con_un_pdf_subido_grande_el_servidor_llega(self):
        grande = "═══ DOCUMENTO: HC.pdf ═══\n\n" + "subido " * 4000
        texto = recortar_soportes_con_reparto(grande + self.SERVIDOR, 12_000)
        assert len(texto) <= 12_200
        assert "SOPORTE AUTO (EPI)" in texto, "antes el corte desde el comienzo lo dejaba por fuera"
        assert texto.count("epicrisis del servidor") * len("epicrisis del servidor ") >= 4_000

    def test_si_lo_subido_es_corto_el_servidor_usa_el_resto(self):
        corto = "═══ DOCUMENTO: ORDEN.pdf ═══\n\norden médica corta"
        texto = recortar_soportes_con_reparto(corto + self.SERVIDOR, 12_000)
        assert texto.startswith("═══ DOCUMENTO: ORDEN.pdf")
        assert len(texto) >= 11_900

    def test_sin_pdf_subidos_el_corte_es_el_de_siempre(self):
        inventario = "SOPORTES QUE DE VERDAD OBRAN EN EL EXPEDIENTE: EPI\n"
        contexto = inventario + self.SERVIDOR
        assert recortar_soportes_con_reparto(contexto, 12_000) == contexto[:12_000].strip()

    def test_lo_que_cabe_no_se_toca(self):
        contexto = "═══ DOCUMENTO: A.pdf ═══\n\ncorto" + "\n\n═══ SOPORTE AUTO (EPI): B ═══\n\nx"
        assert recortar_soportes_con_reparto(contexto, 12_000) == contexto.strip()


# ── Lo que encontró la revisión en contra de MP-04 (19-10-2026) ──────────────
#
# 1. El reparto le cobraba a lo subido el mapa forense y el inventario, que van
#    antes: con el mapa de Groq y 25 soportes, de una orden médica de 50
#    renglones llegaban 30; con un mapa HTML largo, ninguno, ni el rótulo.
# 2. Con un PDF subido se pagaba OCR por los escaneados del servidor, y un
#    corte de red en ese OCR detenía la glosa (lo propuso Claude: no se paga).
#    La segunda revisión lo cambió el mismo 19-10: lo que pide la causal se
#    lee siempre, y el corte ya no detiene la glosa (test_revision_b_soportes).
# 3. La copia renombrada se leía dos veces, y el XML de respaldo entraba
#    aunque el gestor hubiera subido la factura.
# 4. El inventario decía «ni uno más» y dejaba por fuera lo subido.
# 5. El aviso de la pantalla prometía más de lo que hace el motor.

ORDEN = "═══ DOCUMENTO: ORDEN_MEDICA.pdf ═══\n\n" + (
    "ORDEN MEDICA FIRMADA POR EL MEDICO TRATANTE QUE ORDENA EL PROCEDIMIENTO.\n" * 50
)
SO3401 = "SO3401 FALTA ORDEN MEDICA DEL PROCEDIMIENTO. VALOR OBJETADO $85.000"
MAPA_HTML = (
    "═══ EVIDENCIA FORENSE (folios auditados de los soportes) ═══\n"
    + "• HISTORIA CLINICA FOLIO 3 (12/04/2026): registra la valoracion.\n" * 95
    + "═══ FIN EVIDENCIA FORENSE ═══\n\n"
)


def _mapa_de_groq() -> str:
    """Como lo arma `_analizar_impl` con el mapa de Groq (tope de 3.000)."""
    from app.services.auditor_forense import ENCABEZADO_MAPA_CON_TEXTO, _recortar_por_renglones

    evidencia = _recortar_por_renglones(
        "• PÁG 3: nota de evolucion registra la valoracion.\n" * 200, 3000
    )
    return f"{ENCABEZADO_MAPA_CON_TEXTO}\n{evidencia}\n═══ FIN EVIDENCIA FORENSE ═══\n\n"


def _soportes_auto(n: int) -> str:
    return "".join(
        f"\n\n═══ SOPORTE AUTO (EPI): EPI{k:02d}_900006037_HUS538275.pdf ═══\n\n"
        + "texto nativo del servidor con su evolucion y su epicrisis.\n" * 85
        for k in range(n)
    )


def _indice_de(monkeypatch, soportes: list[dict]) -> None:
    class _Indice:
        def lookup(self, factura, auto_rebuild=True):
            return soportes if factura == FACTURA else []

    monkeypatch.setattr(sas, "get_indexer", lambda: _Indice())


@pytest.fixture
def inventario_de_25(monkeypatch):
    """El inventario real (`_inventario_de_soportes`) de 25 soportes."""
    from app.api.routers.analizar import _inventario_de_soportes

    tipos = ["epicrisis", "historia_clinica", "factura_electronica", "otro"]
    _indice_de(
        monkeypatch,
        [
            {
                "nombre_archivo": f"SOP{k:02d}_900006037_HUS538275.pdf",
                "ruta": f"/srv/SOP{k:02d}.pdf",
                "tipo": tipos[k % 4],
            }
            for k in range(25)
        ],
    )
    return _inventario_de_soportes(FACTURA, "t")


def _prompt(contexto: str) -> str:
    """Glosa simple (tope de 12.000 letras para los soportes)."""
    from app.services.glosa_ia_prompts import build_user_prompt

    return build_user_prompt(
        texto_glosa=SO3401,
        contexto_pdf=contexto,
        codigo="SO3401",
        eps="NUEVA EPS",
        numero_factura=FACTURA,
        dias_habiles=5,
    )


class TestElRepartoNoLeCobraALoSubidoElMapaNiElInventario:
    """Hallazgo 1. El contexto se arma en el orden de `_analizar_impl`: mapa
    forense + inventario + lo subido + SOPORTE AUTO."""

    def test_con_el_mapa_de_groq_la_orden_llega_entera(self, inventario_de_25):
        contexto = _mapa_de_groq() + inventario_de_25 + "\n" + ORDEN + "\n\n" + _soportes_auto(3)
        prompt = _prompt(contexto)
        assert prompt.count("ORDEN MEDICA FIRMADA") == 50, "antes llegaban 30 de 50"
        assert "REGLA DE ESTE CASO" in prompt and "═══ FIN DEL INVENTARIO ═══" in prompt
        assert "═══ SOPORTE AUTO (EPI)" in prompt

    def test_con_un_mapa_html_largo_lo_subido_no_desaparece(self, inventario_de_25):
        contexto = MAPA_HTML + inventario_de_25 + "\n" + ORDEN + "\n\n" + _soportes_auto(3)
        prompt = _prompt(contexto)
        assert "═══ DOCUMENTO: ORDEN_MEDICA.pdf ═══" in prompt, "antes no llegaba ni el rótulo"
        assert prompt.count("ORDEN MEDICA FIRMADA") == 50
        # El inventario va entero; el que se recorta es el mapa, y lo dice.
        assert "REGLA DE ESTE CASO" in prompt and "═══ FIN DEL INVENTARIO ═══" in prompt
        assert "═══ FIN EVIDENCIA FORENSE ═══" in prompt
        assert "el mapa sigue" in prompt
        assert "═══ SOPORTE AUTO (EPI)" in prompt

    def test_el_mapa_que_cabe_no_se_toca(self, inventario_de_25):
        """Si todo cabe con el mapa entero, el mapa no se recorta."""
        contexto = MAPA_HTML + inventario_de_25 + "\n" + ORDEN
        assert recortar_soportes_con_reparto(contexto, 40_000) == contexto.strip()

    def test_el_aviso_de_lo_subido_solo_si_entro_algo(self):
        """Un inventario descomunal (y sin mapa que recortar) no deja lugar a lo
        subido: entonces no se dice «lo subido sigue»."""
        inventario = (
            "═══ SOPORTES QUE DE VERDAD OBRAN EN EL EXPEDIENTE ═══\n"
            + "  1. Anexo (ANX_900006037_HUS538275.pdf)\n" * 400
            + "═══ FIN DEL INVENTARIO ═══\n"
        )
        texto = recortar_soportes_con_reparto(inventario + "\n" + ORDEN + _soportes_auto(2), 12_000)
        assert "lo subido sigue" not in texto
        assert len(texto) <= 12_000

    def test_el_corte_no_parte_un_rotulo(self):
        grande = "═══ DOCUMENTO: HC.pdf ═══\n\n" + "subido " * 4000
        epi = "\n\n═══ SOPORTE AUTO (EPI): EPI_538275.pdf ═══\n\n"
        hev = "\n\n═══ SOPORTE AUTO (HEV): HEV_538275.pdf ═══\n\n"
        # El rótulo de la HEV queda justo donde caía el corte del servidor (4.800).
        relleno = "e" * (4_800 - len(epi) - 12)
        texto = recortar_soportes_con_reparto(grande + epi + relleno + hev + "h" * 5_000, 12_000)
        for renglon in texto.splitlines():
            if "═══" in renglon:
                assert renglon.count("═══") == 2, f"rótulo partido: {renglon!r}"
        assert "lo subido sigue" in texto


def _servidor_con(monkeypatch, tmp_path, archivos, textos=None, ocr_falla=False):
    """Monta el servidor de radicación con `archivos` [(nombre, código, tipo)].

    `textos`: el texto propio de cada archivo («» = escaneado). Devuelve la
    lista de los nombres que pasaron por el OCR, que se cobra.
    """
    from app.services.pdf_service import ErrorOCR

    textos = dict(textos or {})
    soportes = []
    for nombre, codigo, tipo in archivos:
        ruta = tmp_path / nombre
        if nombre.lower().endswith(".pdf"):
            ruta.write_bytes(b"%PDF-1.4\n" + nombre.encode() + b"|" + b"x" * 200)
        else:
            ruta.write_text(textos.get(nombre, '{"usuarios": []}'), encoding="utf-8")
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
        if ocr_falla:
            raise ErrorOCR("OCR de Gemini cortado por red (ReadTimeout)")
        return "texto del OCR " * 50, "gemini-pdf"

    monkeypatch.setattr("app.services.pdf_service.PdfService.extraer", _nativo)
    monkeypatch.setattr("app.services.pdf_service.PdfService.extraer_con_ocr", _ocr)
    return con_ocr


HEV = "HEV_900006037_HUS538275.pdf"
EPI = "EPI_900006037_HUS538275.pdf"
FEV = "FEV_900006037_HUS538275.pdf"
XML = "AD0900006037HUS538275.xml"
# Un nombre que no dice qué es. Desde la tercera revisión en contra (19-10,
# hallazgo 21) «Historia clinica paciente.pdf» sí cuenta como historia clínica
# (test_revision_c_soportes.py).
HISTORIA_SUBIDA = "═══ DOCUMENTO: Soportes paciente.pdf ═══\n\n" + (
    "historia subida por el gestor " * 120
)


class TestElOcrDelServidorConLoSubido:
    """Hallazgo 2. Lo que propuso Claude el 19-10 (con lo subido con texto, del
    servidor no se paga OCR) le quitaba a la IA la historia escaneada que pide
    la causal. Decisión del 19-10, tras la segunda revisión: lo que pide la
    causal se lee siempre, como antes de MP-04, salvo que lo subido con texto
    ya sea de ese tipo, y un corte de red en ese OCR no detiene la glosa (más
    casos en test_revision_b_soportes.py)."""

    @pytest.mark.asyncio
    async def test_un_corte_en_el_ocr_del_servidor_no_detiene_la_glosa(self, monkeypatch, tmp_path):
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        con_ocr = _servidor_con(
            monkeypatch,
            tmp_path,
            [(HEV, "HEV", "historia_clinica"), (EPI, "EPI", "epicrisis")],
            textos={HEV: ""},
            ocr_falla=True,
        )
        # El OCR de la HEV se corta por red: antes la glosa quedaba detenida.
        contexto = await _extraer_soportes_del_servidor(
            FACTURA, HISTORIA_SUBIDA, "t", codigo_glosa="CL0101", con_lectura_de_pago=True
        )
        # «Soportes paciente.pdf» no dice que sea una historia clínica, y la
        # causal la pide.
        assert con_ocr == [HEV]
        assert "SOPORTE AUTO (EPI)" in contexto
        assert f"SOPORTE AUTO (HEV): {HEV}" not in contexto

    @pytest.mark.asyncio
    async def test_sin_nada_subido_el_ocr_sigue_como_antes(self, monkeypatch, tmp_path):
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        con_ocr = _servidor_con(
            monkeypatch, tmp_path, [(HEV, "HEV", "historia_clinica")], textos={HEV: ""}
        )
        contexto = await _extraer_soportes_del_servidor(
            FACTURA, "", "t", codigo_glosa="CL0101", con_lectura_de_pago=True
        )
        assert con_ocr == [HEV]
        assert "SOPORTE AUTO (HEV)" in contexto

    @pytest.mark.asyncio
    async def test_si_lo_subido_no_trae_texto_el_servidor_si_paga_el_ocr(
        self, monkeypatch, tmp_path
    ):
        """Lo subido escaneado y sin OCR no le quita al servidor lo de siempre."""
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        con_ocr = _servidor_con(
            monkeypatch, tmp_path, [(HEV, "HEV", "historia_clinica")], textos={HEV: ""}
        )
        escaneado = "═══ DOCUMENTO: escaneo.pdf ═══\n\n--- PÁG 1 ---\n--- PÁG 2 ---\n"
        contexto = await _extraer_soportes_del_servidor(
            FACTURA, escaneado, "t", codigo_glosa="CL0101", con_lectura_de_pago=True
        )
        assert con_ocr == [HEV]
        assert "SOPORTE AUTO (HEV)" in contexto


class TestUnaCopiaNoSeLeeDosVeces:
    """Hallazgo 3: ni por el nombre con otra forma ni por el mismo texto. Lo
    que se salta deja solo su rótulo, sin el texto (segunda revisión, 19-10)."""

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "subido",
        [
            "hev_900006037_hus538275.PDF",
            "HEV_900006037_HUS538275.pdf.pdf",  # Windows con la extensión escondida
            # «HEV_… (1).pdf» ya no es copia por el nombre: solo si trae el
            # mismo texto (segunda revisión; test_revision_b_soportes.py).
            "HEV_900006037_HUS538275",
        ],
    )
    async def test_el_mismo_nombre_con_otra_forma(self, monkeypatch, tmp_path, subido):
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        _servidor_con(monkeypatch, tmp_path, [(HEV, "HEV", "historia_clinica")])
        contexto = await _extraer_soportes_del_servidor(
            FACTURA, f"═══ DOCUMENTO: {subido} ═══\n\n" + "otro texto " * 100, "t", "CL0101"
        )
        assert contexto.strip() == (
            f"═══ SOPORTE AUTO (HEV): {HEV} ═══ (el mismo texto de «{subido}», que va arriba)"
        )

    @pytest.mark.asyncio
    async def test_el_mismo_texto_con_otro_nombre(self, monkeypatch, tmp_path):
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        texto_hev = "EVOLUCION MEDICA\n--- PÁG 1 ---\n" + "paciente estable, se da egreso. " * 80
        _servidor_con(
            monkeypatch,
            tmp_path,
            [(HEV, "HEV", "historia_clinica"), (EPI, "EPI", "epicrisis")],
            textos={HEV: texto_hev},
        )
        # El mismo documento, con otro nombre, otras mayúsculas y otros espacios.
        subido = "═══ DOCUMENTO: historia del paciente.pdf ═══\n\n" + texto_hev.upper().replace(
            "ESTABLE, ", "ESTABLE ,\n   "
        )
        contexto = await _extraer_soportes_del_servidor(FACTURA, subido, "t", "CL0101")
        assert "paciente estable" not in contexto, "antes se leía otra vez"
        assert "(el mismo texto de «historia del paciente.pdf»" in contexto
        assert "SOPORTE AUTO (EPI)" in contexto

    @pytest.mark.asyncio
    async def test_el_mismo_membrete_no_hace_una_copia(self, monkeypatch, tmp_path):
        """Dos documentos del mismo paciente empiezan igual (membrete del HUS y
        datos del paciente): eso solo no los vuelve el mismo."""
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        membrete = (
            "E.S.E. HOSPITAL UNIVERSITARIO DE SANTANDER NIT 900006037-4 "
            "PACIENTE CC 1098000000 FECHA DE INGRESO 12/04/2026 SERVICIO URGENCIAS "
        ) * 3
        _servidor_con(
            monkeypatch,
            tmp_path,
            [(EPI, "EPI", "epicrisis")],
            textos={EPI: membrete + "EPICRISIS: egreso por mejoria clinica. " * 40},
        )
        subido = (
            "═══ DOCUMENTO: orden.pdf ═══\n\n" + membrete + "ORDEN MEDICA del procedimiento. " * 40
        )
        contexto = await _extraer_soportes_del_servidor(FACTURA, subido, "t", "CL0101")
        assert "SOPORTE AUTO (EPI)" in contexto

    @pytest.mark.asyncio
    async def test_un_rips_con_el_numero_de_la_factura_no_es_copia_del_pdf(
        self, monkeypatch, tmp_path
    ):
        """El servidor nombra el RIPS y el XML solo con el número de la factura.
        Un PDF subido con ese mismo número no es el RIPS: «sin importar la
        extensión» vale entre PDF."""
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        _servidor_con(
            monkeypatch,
            tmp_path,
            [("HUS538275.json", "RIPS", "rips")],
            textos={"HUS538275.json": '{"usuarios": [{"consultas": []}]}'},
        )
        subido = "═══ DOCUMENTO: HUS538275.pdf ═══\n\n" + "cuenta de cobro " * 100
        contexto = await _extraer_soportes_del_servidor(FACTURA, subido, "t", "FA0301")
        assert "SOPORTE AUTO (RIPS): HUS538275.json" in contexto


class TestElXmlDeRespaldoNoEntraSiSeSubioLaFactura:
    """Hallazgo 3 (el XML). Decisión de Yesid del 28-09: el XML de la factura es
    el respaldo, «solo si su PDF no se pudo leer»."""

    @pytest.fixture(autouse=True)
    def _xml_con_renglones(self, monkeypatch):
        import app.services.factura_xml as fx

        monkeypatch.setattr(
            fx,
            "resumen_de_la_factura_xml",
            lambda ruta, maximo, factura=None: "RENGLON 890201 CONSULTA $35.000",
        )

    @pytest.mark.asyncio
    async def test_la_factura_subida_con_el_mismo_nombre(self, monkeypatch, tmp_path):
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        _servidor_con(
            monkeypatch,
            tmp_path,
            [(FEV, "FEV", "factura_electronica"), (XML, "AD", "factura_electronica")],
        )
        subido = f"═══ DOCUMENTO: {FEV} ═══\n\n" + "factura subida " * 200
        contexto = await _extraer_soportes_del_servidor(FACTURA, subido, "t", "TA0801")
        assert XML not in contexto, "antes entraba el XML de respaldo"

    @pytest.mark.asyncio
    async def test_la_factura_subida_sin_su_pdf_en_el_servidor(self, monkeypatch, tmp_path):
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        _servidor_con(monkeypatch, tmp_path, [(XML, "AD", "factura_electronica")])
        subido = "═══ DOCUMENTO: FEV_900006037_HUS538275 (2).pdf ═══\n\n" + "factura " * 200
        contexto = await _extraer_soportes_del_servidor(FACTURA, subido, "t", "TA0801")
        assert XML not in contexto

    @pytest.mark.asyncio
    async def test_si_la_factura_subida_no_trae_texto_el_xml_si_entra(self, monkeypatch, tmp_path):
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        _servidor_con(
            monkeypatch,
            tmp_path,
            [(FEV, "FEV", "factura_electronica"), (XML, "AD", "factura_electronica")],
        )
        subido = f"═══ DOCUMENTO: {FEV} ═══\n\n"
        contexto = await _extraer_soportes_del_servidor(FACTURA, subido, "t", "TA0801")
        assert f"SOPORTE AUTO (AD): {XML}" in contexto

    @pytest.mark.asyncio
    async def test_sin_nada_subido_el_xml_no_entra_si_la_factura_se_leyo(
        self, monkeypatch, tmp_path
    ):
        from app.api.routers.analizar import _extraer_soportes_del_servidor

        _servidor_con(
            monkeypatch,
            tmp_path,
            [(FEV, "FEV", "factura_electronica"), (XML, "AD", "factura_electronica")],
        )
        contexto = await _extraer_soportes_del_servidor(FACTURA, "", "t", "TA0801")
        assert f"SOPORTE AUTO (FEV): {FEV}" in contexto
        assert XML not in contexto


class TestElInventarioNombraLoSubido:
    """Hallazgo 4: el inventario no puede decir «ni uno más» y callar lo que
    subió el gestor."""

    @pytest.fixture
    def tres_del_servidor(self, monkeypatch):
        _indice_de(
            monkeypatch,
            [
                {"nombre_archivo": HEV, "ruta": "/srv/" + HEV, "tipo": "historia_clinica"},
                {"nombre_archivo": EPI, "ruta": "/srv/" + EPI, "tipo": "epicrisis"},
                {"nombre_archivo": FEV, "ruta": "/srv/" + FEV, "tipo": "factura_electronica"},
            ],
        )

    def test_los_nombra_y_los_cuenta(self, tres_del_servidor):
        from app.api.routers.analizar import _inventario_de_soportes

        texto = _inventario_de_soportes(FACTURA, "t", adjuntados=["ORDEN_MEDICA.pdf"])
        assert "ORDEN_MEDICA.pdf" in texto
        assert "Son estos 3, ni uno más" not in texto
        assert "Son estos 4" in texto
        assert texto.index("ORDEN_MEDICA.pdf") < texto.index("REGLA DE ESTE CASO")

    def test_lo_subido_que_ya_esta_en_la_lista_no_se_repite(self, tres_del_servidor):
        from app.api.routers.analizar import _inventario_de_soportes

        texto = _inventario_de_soportes(FACTURA, "t", adjuntados=[HEV.lower()])
        assert texto.lower().count(HEV.lower()) == 1
        assert "Son estos 3, ni uno más" in texto

    def test_sin_nada_subido_queda_como_antes(self, tres_del_servidor):
        from app.api.routers.analizar import _inventario_de_soportes

        sin_nada = _inventario_de_soportes(FACTURA, "t")
        assert sin_nada == _inventario_de_soportes(FACTURA, "t", adjuntados=[])
        assert "Son estos 3, ni uno más" in sin_nada

    def test_la_ruta_le_pasa_al_inventario_lo_que_subio_el_gestor(
        self, client, monkeypatch, tres_del_servidor
    ):
        from unittest.mock import AsyncMock, MagicMock

        from app.api.deps import get_usuario_actual
        from app.api.routers import analizar as ruta
        from app.main import app
        from app.models.db import UsuarioRecord
        from app.models.schemas import GlosaResult

        monkeypatch.setenv("GLOSA_AUDITOR_FORENSE_PREPASS", "0")

        async def _lo_subido(archivos, req_id, capturar_raw=False, **k):
            return ORDEN, 1, None

        async def _sin_share(*a, **k):
            return ""

        monkeypatch.setattr(ruta, "_extraer_pdfs", _lo_subido)
        monkeypatch.setattr(ruta, "_extraer_soportes_del_servidor", _sin_share)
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
        contexto = servicio.analizar.call_args.args[1]
        inventario = contexto.split("═══ FIN DEL INVENTARIO ═══")[0]
        assert "SOPORTES QUE DE VERDAD OBRAN EN EL EXPEDIENTE" in inventario
        assert "ORDEN_MEDICA.pdf" in inventario


class TestElAvisoDeLaPantallaDiceLoQueHaceElMotor:
    """Hallazgo 5. El aviso salía con el total del índice («se suma a los 23
    soportes del servidor») y el motor lee el texto de a lo sumo 5."""

    @staticmethod
    def _aviso() -> str:
        from pathlib import Path

        html = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(
            encoding="utf-8"
        )
        i = html.index('class="pa-aviso pa-aviso-pdf"')
        return html[i : html.index("</div>", i)]

    def test_dice_cuantos_lee_y_en_que_orden(self):
        from app.api.routers.analizar import MAX_SOPORTES_AUTO

        aviso = self._aviso()
        assert f"hasta {MAX_SOPORTES_AUTO}" in aviso
        assert "pide la causal" in aviso
        assert "primero lo suyo" in aviso
        assert "la lista completa" in aviso
        assert "OCR" in aviso
        assert "la IA lee primero lo suyo y después los del servidor" not in aviso
