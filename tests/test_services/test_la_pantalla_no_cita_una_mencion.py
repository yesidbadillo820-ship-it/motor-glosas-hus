"""«Analizar glosa» no cita como soporte una página que solo lo menciona (MP-13).

La revisión en contra del 28-10-2026 encontró que la pantalla citaba como el
documento cualquier página que trajera su nombre, aunque fuera de paso:

- una evolución que dice «SE DA EGRESO. SE ENTREGA EPICRISIS Y FORMULA MEDICA»
  salía como «LA EPICRISIS OBRA EN EL ARCHIVO HEV_…, PÁGINA 3», y con eso se
  quitaba el «⛔ NO RADICAR … hace falta la epicrisis», cuando lo que decidió
  Yesid el 27-10 («Se quita, pero queda para revisar») fue para la página
  titulada EPICRISIS dentro del HEV;
- con el EPI y el HEV en Y:, ganaba el HEV, que va antes en el índice, y el EPI
  —la epicrisis— no se nombraba;
- «PACIENTE FIRMA CONSENTIMIENTO INFORMADO», «SE DILIGENCIA MIPRES» o «SEGUN
  ORDEN MEDICA» en una nota salían como el consentimiento, el MIPRES o la orden;
- «LA HISTORIA CLÍNICA» se citaba en el OPF o el PDX, porque cada hoja del HUS
  trae ese encabezado, aunque estuviera el HEV o aunque faltara.

Ahora, solo en la pantalla (el bot del Dispensario sigue igual):
- primero se busca en el archivo propio del documento según el índice de
  soportes (EPI, DQX, PDX, HAM, OPF) y, solo si ahí no está, en los demás;
- la historia clínica se nombra solo en el HEV;
- desde el 28-10 rige «Solo lo seguro» (Yesid): fuera de su archivo propio, un
  documento se nombra solo con su título y el CUPS de la glosa en la misma
  página. Hasta ese día la pantalla trataba de adivinar si el término era el
  título de la hoja («abre un renglón»), y las revisiones en contra mostraron
  que eso falla. La epicrisis del HEV es solo una pista.

También se prueba aquí lo demás que encontró esa revisión sobre el texto: la red
del MIPRES ya no contradice la frase de P-117, una frase que la IA deforma un
poco no se repite, y una frase con la forma de P-117 que nombra un archivo que
no está radicado en Y: frena el escrito sin tocarlo («Solo se nombra lo de Y:»,
Yesid, 27-10-2026; «Frenar, no corregir», 28-10-2026).

Los PDF se arman de verdad con PyMuPDF; los pacientes y los textos son inventados.
"""

from __future__ import annotations

import pytest

from app.services import ubicacion_soportes as us
from tests.test_services.test_la_pantalla_nombra_el_soporte_con_su_pagina import (  # noqa: F401
    _con_indice,
    _glosa,
    _motor,
    _pdf,
    _plano,
    _sin_cache_ni_banderas,
    _ubicar,
)

FACTURA = "HUS0000600001"
ENC = "E.S.E. HOSPITAL UNIVERSITARIO DE SANTANDER\nHISTORIA CLINICA\nPACIENTE: XXXX"
HEV = "HEV_900006037_HUS600001.pdf"
EPI = "EPI_900006037_HUS600001.pdf"
OPF = "OPF_900006037_HUS600001.pdf"
PDX = "PDX_900006037_HUS600001.pdf"
SO_EPI = f"SO0101 | {FACTURA} | NUEVA EPS. NO SE ADJUNTA LA EPICRISIS. VALOR OBJETADO $500.000."
CONTESTA = (
    "ESE HUS NO ACEPTA LA GLOSA SO0101. LA ENTIDAD OBJETA QUE NO SE ADJUNTA LA EPICRISIS; "
    "EL HOSPITAL NO COMPARTE ESA OBJECIÓN, PORQUE LA EPICRISIS DE LA ESTANCIA FUE RADICADA "
    "CON LA FACTURA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
LA_DEL_EPI = (
    "LA EPICRISIS OBRA EN EL ARCHIVO EPI_900006037_HUS600001.PDF, PÁGINA 1, DE LOS "
    "SOPORTES RADICADOS CON LA FACTURA."
)


def _leidos(*archivos: tuple[str, bytes]) -> list[tuple[str, list[str]]]:
    """Las páginas como las lee la pantalla, que es como las lee el bot."""
    return [(nombre, us.paginas_planas(datos)) for nombre, datos in archivos]


def _hev(*extra: str) -> bytes:
    """Un HEV con el encabezado del HUS en cada hoja y tres menciones de paso."""
    return _pdf(
        [
            ENC + "\nNOTA DE INGRESO\nPACIENTE CON DOLOR ABDOMINAL",
            ENC + "\nEVOLUCION MEDICA\nSE EXPLICA PROCEDIMIENTO; PACIENTE FIRMA CONSENTIMIENTO "
            "INFORMADO",
            ENC + "\nEVOLUCION MEDICA\nSE DA EGRESO. SE ENTREGA EPICRISIS Y FORMULA MEDICA",
            *extra,
        ]
    )


def _epi() -> bytes:
    return _pdf([ENC + "\nEPICRISIS\nRESUMEN DEL EGRESO DEL PACIENTE"])


def _cita(u: dict, documento: str) -> dict:
    return next(c for c in u["citas"] if c["documento"] == documento)


# ── 1. Una mención de paso no es el documento ───────────────────────────────


class TestUnaMencionNoEsElDocumento:
    def test_la_epicrisis_que_solo_nombra_la_nota_de_egreso(self):
        u = _ubicar(SO_EPI, "SO0101", _leidos((HEV, _hev())))
        assert not _cita(u, "LA EPICRISIS")["hallado"]

    @pytest.mark.parametrize(
        "glosa,documento,nota",
        [
            (
                "SO3401 NO ANEXA CONSENTIMIENTO INFORMADO",
                "EL CONSENTIMIENTO INFORMADO",
                "SE EXPLICA PROCEDIMIENTO; PACIENTE FIRMA CONSENTIMIENTO INFORMADO",
            ),
            ("FA0102 SIN FORMATO MIPRES", "EL FORMATO MIPRES", "SE DILIGENCIA MIPRES"),
            ("SO0101 NO APORTA LA ORDEN MEDICA", "LA ORDEN MÉDICA", "SE APLICA SEGUN ORDEN MEDICA"),
        ],
    )
    def test_una_nota_que_lo_nombra_no_es_ese_documento(self, glosa, documento, nota):
        hev = _pdf([ENC + "\nEVOLUCION MEDICA\n" + nota])
        u = _ubicar(glosa, glosa[:6], _leidos((HEV, hev)))
        assert not _cita(u, documento)["hallado"], documento

    def test_ni_la_pagina_titulada_del_hev_se_nombra(self):
        """La mención en la 3 y la página titulada EPICRISIS en la 4. Desde «Solo lo
        seguro» (28-10) ninguna se nombra: las dos van en la pista, sin adivinar
        cuál es el título."""
        hev = _hev(ENC + "\nEPICRISIS\nRESUMEN DEL EGRESO DEL PACIENTE")
        c = _cita(_ubicar(SO_EPI, "SO0101", _leidos((HEV, hev))), "LA EPICRISIS")
        assert not c["hallado"]
        assert c["pista"] == {"archivo": HEV, "paginas": [3, 4]}

    def test_el_titulo_que_abre_la_hoja_tambien_cuenta(self):
        epi = _pdf(["EPICRISIS\nRESUMEN DEL EGRESO"])
        c = _cita(_ubicar(SO_EPI, "SO0101", _leidos((EPI, epi))), "LA EPICRISIS")
        assert (c["archivo"], c["pagina"]) == (EPI, 1)

    def test_el_bot_sigue_buscando_como_siempre(self):
        """El catálogo y la búsqueda del bot no cambian: allá cuenta cualquier página
        que traiga el término (sus pruebas lo fijan con PDF reales del lote)."""
        leidos = [(HEV, us.paginas_planas(_hev()))]
        h = us.ubicar_en_los_pdf(("LA ORDEN MÉDICA",), leidos)
        assert h["LA ORDEN MÉDICA"]["pagina"] == 3


# ── 2. Primero el archivo propio del documento ──────────────────────────────


class TestPrimeroElArchivoPropio:
    def test_con_el_epi_y_el_hev_se_cita_el_epi(self):
        """El índice pone el HEV antes que el EPI. Aunque el HEV traiga también una
        página titulada EPICRISIS, la epicrisis es el EPI."""
        hev = _hev(ENC + "\nEPICRISIS\nCOPIA")
        u = _ubicar(SO_EPI, "SO0101", _leidos((HEV, hev), (EPI, _epi())))
        c = _cita(u, "LA EPICRISIS")
        assert (c["archivo"], c["pagina"]) == (EPI, 1)
        assert c["tipo"] == "epicrisis" and c["pista"] is None

    def test_sin_el_epi_el_hev_es_solo_pista(self):
        hev = _hev(ENC + "\nEPICRISIS\nRESUMEN")
        c = _cita(_ubicar(SO_EPI, "SO0101", _leidos((HEV, hev))), "LA EPICRISIS")
        assert (c["hallado"], c["pista"]["archivo"], c["pista"]["paginas"]) == (False, HEV, [3, 4])

    def test_la_historia_clinica_es_el_hev_aunque_el_cups_este_en_otro(self):
        texto = "CL0201 NO PERTINENTE EL HEMOGRAMA 902210 SEGUN HISTORIA CLINICA"
        leidos = _leidos(
            (HEV, _hev()),
            (OPF, _pdf([ENC + "\nORDENES\nHEMOGRAMA 902210"])),
            (PDX, _pdf([ENC + "\nLABORATORIO\nHEMOGRAMA 902210 NORMAL"])),
        )
        c = _cita(_ubicar(texto, "CL0201", leidos, "902210"), "LA HISTORIA CLÍNICA")
        assert (c["archivo"], c["pagina"], c["tipo"]) == (HEV, 1, "historia_clinica")

    def test_sin_hev_la_historia_clinica_no_se_halla(self):
        texto = "SO4101 NO ANEXA HISTORIA CLINICA DEL HEMOGRAMA 902210"
        leidos = _leidos(
            (OPF, _pdf([ENC + "\nORDENES\nHEMOGRAMA 902210"])),
            (PDX, _pdf([ENC + "\nLABORATORIO\nHEMOGRAMA 902210 NORMAL"])),
        )
        c = _cita(_ubicar(texto, "SO4101", leidos, "902210"), "LA HISTORIA CLÍNICA")
        assert not c["hallado"]


# ── 3. El motor entero, con la IA simulada ─────────────────────────────────


class TestElMotor:
    async def test_con_el_epi_y_el_hev_el_escrito_nombra_el_epi(self, monkeypatch, tmp_path):
        _con_indice(
            monkeypatch,
            tmp_path,
            {
                FACTURA: [
                    (HEV, "HEV", "historia_clinica", _hev()),
                    (EPI, "EPI", "epicrisis", _epi()),
                ]
            },
        )
        r = await _motor(monkeypatch, respuesta=CONTESTA).analizar(
            _glosa(texto=SO_EPI, factura=FACTURA), contexto_pdf="", contratos_db={}
        )
        d = _plano(r.dictamen).upper()
        assert d.count(LA_DEL_EPI) == 1
        assert "HEV_900006037_HUS600001.PDF, PÁGINA" not in d

    async def test_la_mencion_en_el_hev_no_quita_el_no_radicar(self, monkeypatch, tmp_path):
        _con_indice(monkeypatch, tmp_path, {FACTURA: [(HEV, "HEV", "historia_clinica", _hev())]})
        r = await _motor(monkeypatch, respuesta=CONTESTA).analizar(
            _glosa(texto=SO_EPI, factura=FACTURA), contexto_pdf="", contratos_db={}
        )
        d = _plano(r.dictamen).upper()
        assert "NO RADICAR TODAVÍA" in d
        assert "OBRA EN EL ARCHIVO" not in d
        assert "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA EPICRISIS" in d
        assert not any("título" in c.lower() for c in r.correcciones or [])

    async def test_con_la_pagina_titulada_va_la_pista(self, monkeypatch, tmp_path):
        """Yesid, 28-10: la epicrisis que solo está como hoja del HEV sale en la
        pantalla como pista, no en el escrito, y el «NO RADICAR» se queda."""
        hev = _hev(ENC + "\nEPICRISIS\nRESUMEN DEL EGRESO DEL PACIENTE")
        _con_indice(monkeypatch, tmp_path, {FACTURA: [(HEV, "HEV", "historia_clinica", hev)]})
        r = await _motor(monkeypatch, respuesta=CONTESTA).analizar(
            _glosa(texto=SO_EPI, factura=FACTURA), contexto_pdf="", contratos_db={}
        )
        d = _plano(r.dictamen).upper()
        assert "OBRA EN EL ARCHIVO HEV_" not in d
        assert "NO RADICAR TODAVÍA" in d
        revise = [c for c in r.correcciones or [] if "antes de radicar" in c]
        assert any("HEV_900006037_HUS600001.pdf, páginas 3 y 4" in c for c in revise), revise
        assert not any(c.startswith("Nombré") for c in r.correcciones or [])
        cita = r.soportes_citados.citas[0]
        assert (cita.hallado, cita.tipo, cita.pista.paginas) == (False, "epicrisis", [3, 4])

    async def test_el_consentimiento_mencionado_se_ofrece(self, monkeypatch, tmp_path):
        _con_indice(monkeypatch, tmp_path, {FACTURA: [(HEV, "HEV", "historia_clinica", _hev())]})
        texto = (
            f"SO3401 | {FACTURA} | NUEVA EPS. NO ANEXA CONSENTIMIENTO INFORMADO. VALOR $800.000."
        )
        r = await _motor(monkeypatch).analizar(
            _glosa(texto=texto, factura=FACTURA), contexto_pdf="", contratos_db={}
        )
        d = _plano(r.dictamen).upper()
        assert "OBRA EN EL ARCHIVO" not in d
        assert "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD EL CONSENTIMIENTO INFORMADO" in d
        assert any("antes de radicar" in c for c in r.correcciones or [])

    async def test_la_historia_clinica_del_cl_es_el_hev(self, monkeypatch, tmp_path):
        _con_indice(
            monkeypatch,
            tmp_path,
            {
                FACTURA: [
                    (HEV, "HEV", "historia_clinica", _hev()),
                    (
                        OPF,
                        "OPF",
                        "otros_procedimientos",
                        _pdf([ENC + "\nORDENES\nHEMOGRAMA 902210"]),
                    ),
                ]
            },
        )
        texto = (
            f"CL0201 | {FACTURA} | FAMISANAR. NO PERTINENTE EL HEMOGRAMA 902210 SEGUN HISTORIA "
            "CLINICA. VALOR OBJETADO $30.000."
        )
        r = await _motor(monkeypatch).analizar(
            _glosa(texto=texto, factura=FACTURA), contexto_pdf="", contratos_db={}
        )
        d = _plano(r.dictamen).upper()
        assert "LA HISTORIA CLÍNICA OBRA EN EL ARCHIVO HEV_900006037_HUS600001.PDF" in d
        assert "OPF_900006037_HUS600001.PDF, PÁGINA" not in d

    async def test_sin_hev_no_dice_que_la_historia_obra_en_el_opf(self, monkeypatch, tmp_path):
        _con_indice(
            monkeypatch,
            tmp_path,
            {
                FACTURA: [
                    (
                        OPF,
                        "OPF",
                        "otros_procedimientos",
                        _pdf([ENC + "\nORDENES\nHEMOGRAMA 902210"]),
                    ),
                    (PDX, "PDX", "pdx", _pdf([ENC + "\nLABORATORIO\nHEMOGRAMA 902210"])),
                ]
            },
        )
        texto = (
            f"SO4101 | {FACTURA} | FAMISANAR. NO ANEXA HISTORIA CLINICA DEL HEMOGRAMA 902210. "
            "VALOR $30.000."
        )
        r = await _motor(monkeypatch).analizar(
            _glosa(texto=texto, factura=FACTURA), contexto_pdf="", contratos_db={}
        )
        d = _plano(r.dictamen).upper()
        assert "LA HISTORIA CLÍNICA OBRA EN EL ARCHIVO" not in d
        assert "PONE A DISPOSICIÓN DE LA ENTIDAD LA HISTORIA CLÍNICA" in d


# ── 4. La red del MIPRES no contradice la frase de P-117 ───────────────────

FA_MIPRES = (
    f"FA0102 | {FACTURA} | NUEVA EPS. MEDICAMENTO NO PBS RITUXIMAB SIN FORMATO MIPRES. "
    "VALOR OBJETADO $4.000.000."
)
# El MIPRES no tiene archivo propio: se nombra solo con su título y el CUPS de la
# glosa en la misma página («Solo lo seguro», 28-10).
CUPS_MIPRES = "999103"
FA_MIPRES_CUPS = FA_MIPRES.replace("RITUXIMAB", f"RITUXIMAB {CUPS_MIPRES}")
EVADE = (
    "ESE HUS NO ACEPTA LA GLOSA FA0102. NO EXISTE EVIDENCIA SUFICIENTE EN LOS SOPORTES LEÍDOS "
    "PARA AFIRMAR MÁS. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)


class TestElMipres:
    async def test_hallado_en_y_se_nombra_y_no_se_promete(self, monkeypatch, tmp_path):
        opf = _pdf(
            [
                ENC + "\nORDENES MEDICAS\nRITUXIMAB 500 MG",
                ENC + f"\nMIPRES\nNO PBS RITUXIMAB {CUPS_MIPRES}",
            ]
        )
        _con_indice(monkeypatch, tmp_path, {FACTURA: [(OPF, "OPF", "otros_procedimientos", opf)]})
        r = await _motor(monkeypatch, respuesta=EVADE).analizar(
            _glosa(texto=FA_MIPRES_CUPS, factura=FACTURA), contexto_pdf="", contratos_db={}
        )
        d = _plano(r.dictamen).upper()
        assert (
            d.count("EL FORMATO MIPRES OBRA EN EL ARCHIVO OPF_900006037_HUS600001.PDF, PÁGINA 2")
            == 1
        )
        assert "APORTARÁ" not in d
        assert "PONE A DISPOSICIÓN DE LA ENTIDAD EL FORMATO MIPRES" not in d

    async def test_sin_el_cups_en_la_pagina_no_se_nombra(self, monkeypatch, tmp_path):
        """La hoja titulada MIPRES sin el CUPS de la glosa: no es seguro, se ofrece."""
        opf = _pdf([ENC + "\nORDENES MEDICAS\nRITUXIMAB 500 MG", ENC + "\nMIPRES\nNO PBS"])
        _con_indice(monkeypatch, tmp_path, {FACTURA: [(OPF, "OPF", "otros_procedimientos", opf)]})
        r = await _motor(monkeypatch, respuesta=EVADE).analizar(
            _glosa(texto=FA_MIPRES_CUPS, factura=FACTURA), contexto_pdf="", contratos_db={}
        )
        d = _plano(r.dictamen).upper()
        assert "EL FORMATO MIPRES OBRA EN EL ARCHIVO" not in d
        assert d.count("PONE A DISPOSICIÓN DE LA ENTIDAD EL FORMATO MIPRES") == 1

    async def test_sin_hallar_se_ofrece_una_sola_vez(self, monkeypatch, tmp_path):
        opf = _pdf([ENC + "\nORDENES MEDICAS\nRITUXIMAB 500 MG"])
        _con_indice(monkeypatch, tmp_path, {FACTURA: [(OPF, "OPF", "otros_procedimientos", opf)]})
        r = await _motor(monkeypatch, respuesta=EVADE).analizar(
            _glosa(texto=FA_MIPRES, factura=FACTURA), contexto_pdf="", contratos_db={}
        )
        d = _plano(r.dictamen).upper()
        assert "APORTARÁ" not in d
        assert d.count("PONE A DISPOSICIÓN DE LA ENTIDAD EL FORMATO MIPRES") == 1

    async def test_subido_con_el_mas_no_se_dice_que_obra(self, monkeypatch, tmp_path):
        hev = _pdf([ENC + "\nEVOLUCION\nSE INICIA RITUXIMAB"])
        _con_indice(monkeypatch, tmp_path, {FACTURA: [(HEV, "HEV", "historia_clinica", hev)]})
        r = await _motor(monkeypatch, respuesta=EVADE).analizar(
            _glosa(texto=FA_MIPRES, factura=FACTURA),
            contexto_pdf="═══ DOCUMENTO: mipres.pdf ═══\nFORMATO MIPRES NO PBS RITUXIMAB",
            contratos_db={},
            pdfs_raw_para_multimodal=[("mipres.pdf", _pdf(["FORMATO MIPRES"]))],
        )
        d = _plano(r.dictamen).upper()
        assert "OBRA ENTRE LOS SOPORTES DE ESTA RESPUESTA" not in d
        assert d.count("PONE A DISPOSICIÓN DE LA ENTIDAD EL FORMATO MIPRES") == 1

    def test_sin_el_dato_la_red_queda_igual(self):
        from app.services import reglas_casos_fno as R

        assert "APORTARÁ" in R.parrafo_mipres(False)
        assert "OBRA ENTRE LOS SOPORTES DE ESTA RESPUESTA" in R.parrafo_mipres(True)


# ── 5. Una frase que la IA deforma un poco no se repite ────────────────────


def _u_epi_de_12() -> dict:
    paginas = [ENC + f"\nHOJA {i}" for i in range(1, 13)]
    paginas[6] = ENC + "\nEPICRISIS\nRESUMEN DEL EGRESO"
    return _ubicar(SO_EPI, "SO0101", _leidos((EPI, _pdf(paginas))))


class TestLaFraseDeformadaNoSeRepite:
    @pytest.mark.parametrize(
        "frase",
        [
            "LA EPICRISIS OBRA EN EL ARCHIVO EPI 900006037 HUS600001, PÁGINA 7, DE LOS SOPORTES "
            "RADICADOS CON LA FACTURA.",
            "LA EPICRISIS OBRA EN EL ARCHIVO EPI_900006037_HUS600001.PDF, PÁG. 7, DE LOS SOPORTES "
            "RADICADOS CON LA FACTURA.",
            "LA EPICRISIS OBRA EN EL FOLIO 7 DEL ARCHIVO EPI_900006037_HUS600001.PDF.",
            "la epicrisis obra en el archivo epi_900006037_hus600001.pdf, página 7, de los "
            "soportes radicados con la factura.",
        ],
    )
    def test_ya_esta_nombrada(self, frase):
        escrito = "ESE HUS NO ACEPTA LA GLOSA. " + frase + " SE SOLICITA LEVANTAR LA GLOSA."
        texto, _ = us.con_las_citas(escrito, _u_epi_de_12())
        assert texto == escrito

    def test_con_otra_pagina_si_se_pone_la_buena(self):
        escrito = (
            "ESE HUS NO ACEPTA. LA EPICRISIS OBRA EN EL FOLIO 1 DEL ARCHIVO "
            "EPI_900006037_HUS600001.PDF."
        )
        texto, _ = us.con_las_citas(escrito, _u_epi_de_12())
        assert "PÁGINA 7, DE LOS SOPORTES RADICADOS CON LA FACTURA." in texto


# ── 6. «Solo se nombra lo de Y:» también para lo que escribe la IA ─────────


class TestSoloSeNombraLoDeY:
    """Lo que escribe la IA con un archivo que no está en Y: no se quita: frena
    (Yesid, 28-10-2026: «Frenar, no corregir»)."""

    SUBIDO = (
        "LA EPICRISIS OBRA EN EL ARCHIVO SOPORTES.PDF, PÁGINA 3, DE LOS SOPORTES RADICADOS CON "
        "LA FACTURA."
    )

    def test_la_frase_de_un_archivo_que_no_esta_en_y_se_queda_y_se_senala(self):
        u = _ubicar(SO_EPI, "SO0101", _leidos((HEV, _hev())))
        escrito = "ESE HUS NO ACEPTA LA GLOSA. " + self.SUBIDO + " SE SOLICITA LEVANTAR LA GLOSA."
        texto, notas = us.con_las_citas(escrito, u)
        assert texto.startswith(escrito)
        assert [x["frase"] for x in us.ubicaciones_sin_hallar(escrito, u)] == [self.SUBIDO]
        assert any(
            n.startswith("Revise: la IA escribió una ubicación que el motor no halló en Y:")
            and "SOPORTES.PDF" in n
            and "antes de radicar" in n
            for n in notas
        )

    def test_un_documento_que_el_motor_no_hallo_ahi_tambien_frena(self):
        """La IA imita la forma con un archivo de Y:, para un documento que el motor
        no halló ahí: no es una cita del motor. Se queda, y frena."""
        u = _ubicar(
            f"SO0101 | {FACTURA} | NUEVA EPS. NO SE ADJUNTA LA EPICRISIS NI LA ORDEN MEDICA.",
            "SO0101",
            _leidos((EPI, _epi())),
        )
        falsa = (
            "LA ORDEN MÉDICA OBRA EN EL ARCHIVO EPI_900006037_HUS600001.PDF, PÁGINA 2, DE LOS "
            "SOPORTES RADICADOS CON LA FACTURA."
        )
        texto, _ = us.con_las_citas("ESE HUS NO ACEPTA. " + falsa, u)
        assert falsa in texto
        assert LA_DEL_EPI in texto
        assert [x["frase"] for x in us.ubicaciones_sin_hallar("ESE HUS NO ACEPTA. " + falsa, u)]

    def test_la_del_motor_se_queda_y_no_frena(self):
        u = _ubicar(SO_EPI, "SO0101", _leidos((EPI, _epi())))
        escrito = "ESE HUS NO ACEPTA. " + LA_DEL_EPI
        texto, notas = us.con_las_citas(escrito, u)
        assert texto == escrito
        assert us.ubicaciones_sin_hallar(escrito, u) == []
        assert not any(n.startswith("Revise: la IA") for n in notas)

    async def test_en_el_motor(self, monkeypatch, tmp_path):
        _con_indice(monkeypatch, tmp_path, {FACTURA: []})
        respuesta = CONTESTA.replace("SE SOLICITA", self.SUBIDO + " SE SOLICITA")
        r = await _motor(monkeypatch, respuesta=respuesta).analizar(
            _glosa(texto=SO_EPI, factura=FACTURA),
            contexto_pdf="═══ DOCUMENTO: soportes.pdf ═══\nEPICRISIS DEL PACIENTE",
            contratos_db={},
            pdfs_raw_para_multimodal=[("soportes.pdf", _pdf(["A", "B", "EPICRISIS"]))],
        )
        d = _plano(r.dictamen).upper()
        assert "SOPORTES.PDF, PÁGINA 3" in d  # el motor no tocó lo que escribió la IA
        assert "CONFIRME ESTE DATO ANTES DE RADICAR" in d
        assert r.bloqueado_para_radicar
        assert "El escrito da por cierto un dato que el motor no pudo confirmar" in (
            r.motivos_bloqueo or []
        )


# ── 7. El tipo de cada documento es el del índice de soportes ──────────────


def test_el_tipo_de_cada_documento_es_el_del_indice():
    """`SoporteCitado.tipo` se compara en la pantalla con lo que exige la causal,
    que está en los tipos del índice: tienen que ser los mismos."""
    from app.services.soportes_autodiscovery_service import TIPOS_SOPORTE, _clasificar_archivo

    for documento, tipo in us.TIPO_DEL_INDICE.items():
        prefijos = us.ARCHIVOS_PROPIOS_DE_LA_PANTALLA[documento]
        assert {TIPOS_SOPORTE[p] for p in prefijos} == {tipo}, documento
    for nombre in (HEV, EPI, OPF, PDX, "HEV 900006037 HUS600001.pdf", "epi_1_hus1.pdf"):
        prefijo = _clasificar_archivo(nombre)[0]
        assert us.es_del_tipo(nombre, (prefijo,))
    assert not us.es_del_tipo("HEVOLUCION.pdf", ("HEV",))


# ── 8. Sin leer ningún PDF, la nota no dice «no se halló» ──────────────────


@pytest.mark.parametrize(
    "radicados",
    [us._vacio(us.SE_ESTA_ARMANDO), us._vacio(us.NO_SE_PUDO_CONSULTAR), us.sin_leer()],
)
def test_sin_buscar_la_nota_no_dice_que_no_se_hallo(radicados):
    """«Todavía no sé» no es «no está» (09-09-2026): con el índice armándose, el
    servidor caído o el tiempo agotado no se buscó en ningún PDF."""
    u = us.ubicar_para_la_pantalla(SO_EPI, "SO0101", radicados)
    texto, notas = us.con_las_citas("ESE HUS NO ACEPTA LA GLOSA.", u)
    assert "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA EPICRISIS." in texto
    revise = [n for n in notas if "antes de radicar" in n]
    assert len(revise) == 1
    assert "No se pudo buscar LA EPICRISIS" in revise[0] and "No se halló" not in revise[0]
    assert str(radicados["motivo"]) in revise[0]
