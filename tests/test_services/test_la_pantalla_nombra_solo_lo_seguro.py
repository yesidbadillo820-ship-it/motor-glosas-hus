"""«Analizar glosa» nombra solo lo seguro y frena, sin corregir, la frase de la IA (MP-13).

Lo que decidió Yesid el 28-10-2026, después de tres rondas de revisión en contra
(`docs/DECISIONES_DEL_AUDITOR.md`, MP-13):

1. «Solo lo seguro». Un documento se nombra con su archivo y su página solo si
   (a) está en su propio archivo de la Res. 2284 (la epicrisis en el EPI, la
       descripción quirúrgica en el DQX, el resultado en el PDX, la orden en el
       OPF, la administración en el HAM; la historia clínica en el HEV), o
   (b) su título está en la misma página que el CUPS de la glosa, como el bot
       del Dispensario.
   Ya no se adivina si un renglón es el título de una hoja sin CUPS: las tres
   revisiones mostraron que eso falla con listas («2. EPICRISIS»), menciones
   («… FAMILIAR LLEVA» / «EPICRISIS») y campos. La epicrisis que solo está como
   hoja del HEV sale en la pantalla como pista («puede estar en el HEV, página
   n: revísela»), no en el escrito, y el «⛔ NO RADICAR … hace falta la
   epicrisis» se queda.
2. «Frenar, no corregir». Si la IA escribe una ubicación que el motor no halló
   en Y:, el motor no toca el texto: el escrito queda NO LISTO con la frase
   señalada. Corregirla en su sitio borró la petición y una norma (la tercera
   revisión, R4 y R4b).

Qué página se cita en el archivo propio, sin CUPS en la glosa o sin CUPS en la
página (lo propuso Claude): la primera que trae el título del documento, y si
ninguna lo trae, la página 1.

Los casos salen de las sondas de esa tercera revisión. Los PDF se arman de verdad
con PyMuPDF; los pacientes y los textos son inventados.

La sección 6 es de la cuarta revisión en contra (28-10): frases inventadas que el
freno dejaba pasar (el documento con una coma de por medio, la página abreviada,
la sección de un código adicional) y respuestas buenas que dejaba NO LISTO (el
folio del mapa forense, P-129; el HEV nombrado como la historia clínica).
"""

from __future__ import annotations

import pytest

from app.services import ubicacion_soportes as us
from tests.test_services.test_la_pantalla_nombra_el_soporte_con_su_pagina import (  # noqa: F401
    _con_indice,
    _escaneado,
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
DQX = "DQX_900006037_HUS600001.pdf"
PDX = "PDX_900006037_HUS600001.pdf"
OPF = "OPF_900006037_HUS600001.pdf"
CUPS = "471101"
SO_EPI = f"SO0101 | {FACTURA} | NUEVA EPS. NO SE ADJUNTA LA EPICRISIS. VALOR OBJETADO $500.000."
CONTESTA = (
    "ESE HUS NO ACEPTA LA GLOSA SO0101. LA ENTIDAD OBJETA QUE NO SE ADJUNTA LA EPICRISIS; "
    "EL HOSPITAL NO COMPARTE ESA OBJECIÓN, PORQUE LA EPICRISIS DE LA ESTANCIA FUE RADICADA "
    "CON LA FACTURA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
LA_DEL_EPI = (
    "LA EPICRISIS OBRA EN EL ARCHIVO EPI_900006037_HUS600001.PDF, PÁGINA 1, DE LOS SOPORTES "
    "RADICADOS CON LA FACTURA."
)


def _leidos(*archivos: tuple[str, bytes]) -> list[tuple[str, list[str]]]:
    """Como las lee la pantalla, que es como las lee el bot (`paginas_planas`)."""
    return [(nombre, us.paginas_planas(datos)) for nombre, datos in archivos]


def _cita(u: dict, documento: str) -> dict:
    return next(c for c in u["citas"] if c["documento"] == documento)


def _epi() -> bytes:
    return _pdf([ENC + "\nEPICRISIS\nRESUMEN DEL EGRESO DEL PACIENTE"])


def _u_epi() -> dict:
    return _ubicar(SO_EPI, "SO0101", _leidos((EPI, _epi())))


# ── 1. La epicrisis del HEV no se nombra: es una pista ─────────────────────

# Lo que la regla del renglón citaba como «el título» y no lo era (sondas de la
# tercera revisión: listas numeradas, rótulos, menciones partidas, campos), y la
# página titulada de verdad: dentro del HEV, ninguna se nombra.
HOJAS_DEL_HEV = [
    "PLAN:\n1. FORMULA MEDICA\n2. EPICRISIS\n3. INCAPACIDAD",
    "SE ENTREGAN AL PACIENTE LOS SIGUIENTES DOCUMENTOS:\nB) EPICRISIS",
    "FORMULA MEDICA - EPICRISIS - INCAPACIDAD",
    "EGRESO A LAS 14 HORAS FAMILIAR LLEVA\nEPICRISIS",
    "EPICRISIS ......... NO",
    "EPICRISIS: PENDIENTE POR REALIZAR",
    "EPICRISIS\nRESUMEN DEL EGRESO DEL PACIENTE",
]


class TestLaEpicrisisDelHevEsUnaPista:
    @pytest.mark.parametrize("hoja", HOJAS_DEL_HEV)
    def test_no_se_nombra_y_va_la_pista(self, hoja):
        hev = _pdf([ENC + "\nNOTA DE INGRESO", ENC + "\nEVOLUCION\n" + hoja])
        c = _cita(_ubicar(SO_EPI, "SO0101", _leidos((HEV, hev))), "LA EPICRISIS")
        assert not c["hallado"]
        assert c["oracion"] == "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA EPICRISIS."
        assert c["pista"] == {"archivo": HEV, "paginas": [2]}

    def test_ni_con_el_cups_en_la_hoja(self):
        """La regla (b) no vale para la epicrisis dentro del HEV: Yesid la quiere
        como pista aunque la hoja nombre el CUPS."""
        hev = _pdf([ENC + f"\nEPICRISIS\nPROCEDIMIENTO {CUPS}"])
        c = _cita(_ubicar(SO_EPI, "SO0101", _leidos((HEV, hev)), CUPS), "LA EPICRISIS")
        assert not c["hallado"] and c["pista"]["paginas"] == [1]

    def test_la_pista_trae_hasta_cinco_paginas_en_su_orden(self):
        hojas = [
            ENC + ("\nEPICRISIS" if i in (2, 4, 6, 7, 8, 9, 11) else "\nEVOLUCION")
            for i in range(12)
        ]
        c = _cita(_ubicar(SO_EPI, "SO0101", _leidos((HEV, _pdf(hojas)))), "LA EPICRISIS")
        assert c["pista"]["paginas"] == [3, 5, 7, 8, 9]

    def test_sin_el_termino_no_hay_pista(self):
        hev = _pdf([ENC + "\nEVOLUCION\nESTABLE"])
        assert (
            _cita(_ubicar(SO_EPI, "SO0101", _leidos((HEV, hev))), "LA EPICRISIS")["pista"] is None
        )

    def test_la_pista_es_solo_de_la_epicrisis(self):
        hev = _pdf([ENC + "\nEVOLUCION\nPACIENTE FIRMA CONSENTIMIENTO INFORMADO"])
        texto = f"SO3401 | {FACTURA} | NUEVA EPS. NO ANEXA CONSENTIMIENTO INFORMADO."
        c = _cita(_ubicar(texto, "SO3401", _leidos((HEV, hev))), "EL CONSENTIMIENTO INFORMADO")
        assert not c["hallado"] and c["pista"] is None

    def test_con_el_epi_no_hace_falta_pista(self):
        hev = _pdf([ENC + "\nEPICRISIS"])
        c = _cita(_ubicar(SO_EPI, "SO0101", _leidos((HEV, hev), (EPI, _epi()))), "LA EPICRISIS")
        assert (c["archivo"], c["pagina"], c["pista"]) == (EPI, 1, None)

    def test_la_nota_revise_dice_donde_puede_estar(self):
        hev = _pdf([ENC + "\nINGRESO", ENC + "\nEPICRISIS", ENC + "\n2. EPICRISIS"])
        u = _ubicar(SO_EPI, "SO0101", _leidos((HEV, hev)))
        texto, notas = us.con_las_citas("ESE HUS NO ACEPTA LA GLOSA.", u)
        assert "HEV_" not in texto.upper()  # el escrito no la nombra
        revise = [n for n in notas if "antes de radicar" in n]
        assert len(revise) == 1
        assert f"Puede estar en el archivo {HEV}, páginas 2 y 3" in revise[0]


class TestElMotorConLaEpicrisisDelHev:
    @pytest.mark.parametrize("hoja", [HOJAS_DEL_HEV[0], HOJAS_DEL_HEV[-1]])
    async def test_el_no_radicar_se_queda(self, monkeypatch, tmp_path, hoja):
        """R1 de la tercera revisión («PLAN:» / «2. EPICRISIS») y la hoja titulada
        de verdad: el escrito la ofrece, el «NO RADICAR» se queda y la pista va a
        la pantalla."""
        hev = _pdf([ENC + "\nNOTA DE INGRESO", ENC + "\nEVOLUCION\n" + hoja])
        _con_indice(monkeypatch, tmp_path, {FACTURA: [(HEV, "HEV", "historia_clinica", hev)]})
        r = await _motor(monkeypatch, respuesta=CONTESTA).analizar(
            _glosa(texto=SO_EPI, factura=FACTURA), contexto_pdf="", contratos_db={}
        )
        d = _plano(r.dictamen).upper()
        assert "OBRA EN EL ARCHIVO HEV_" not in d
        assert "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA EPICRISIS" in d
        assert "NO RADICAR TODAVÍA" in d
        assert "Falta el soporte de la causal en el expediente" in (r.faltan_datos or [])
        cita = r.soportes_citados.citas[0]
        assert (cita.hallado, cita.pista.archivo, cita.pista.paginas) == (False, HEV, [2])
        assert any("Puede estar en el archivo" in c for c in r.correcciones or [])

    async def test_con_el_epi_se_nombra_y_no_hay_no_radicar(self, monkeypatch, tmp_path):
        _con_indice(monkeypatch, tmp_path, {FACTURA: [(EPI, "EPI", "epicrisis", _epi())]})
        r = await _motor(monkeypatch, respuesta=CONTESTA).analizar(
            _glosa(texto=SO_EPI, factura=FACTURA), contexto_pdf="", contratos_db={}
        )
        d = _plano(r.dictamen).upper()
        assert d.count(LA_DEL_EPI) == 1
        assert "NO RADICAR TODAVÍA" not in d
        assert not r.bloqueado_para_radicar, r.motivos_bloqueo


# ── 2. El archivo propio se nombra; fuera de él, solo con el CUPS ──────────


class TestElArchivoPropio:
    @pytest.mark.parametrize(
        "titulo",
        ["EPICRISIS", "EPICRISIS No. 000123", "EPICRISIS N° 123", "EPICRISIS Y CONCILIACION"],
    )
    def test_el_epi_con_su_titulo(self, titulo):
        """Títulos reales que la regla del renglón perdía (sonda_titulos_reales.py)."""
        epi = _pdf([ENC + "\nDX: J18.9 NEUMONIA, NO ESPECIFICADA", ENC + "\n" + titulo])
        c = _cita(_ubicar(SO_EPI, "SO0101", _leidos((EPI, epi))), "LA EPICRISIS")
        assert (c["archivo"], c["pagina"]) == (EPI, 2)
        assert c["como_se_hallo"] == "Título «EPICRISIS» en esa página"

    def test_el_epi_sin_su_titulo_se_cita_en_la_pagina_1(self):
        epi = _pdf(["RESUMEN DE LA ATENCION", "DIAGNOSTICOS", "PLAN DE EGRESO"])
        c = _cita(_ubicar(SO_EPI, "SO0101", _leidos((EPI, epi))), "LA EPICRISIS")
        assert (c["hallado"], c["archivo"], c["pagina"]) == (True, EPI, 1)
        assert c["como_se_hallo"] == (
            "Archivo EPI de la Res. 2284/2023: ninguna página trae el título, se cita la página 1"
        )

    def test_el_epi_escaneado_no_da_pagina(self):
        """P-126 sigue igual: sin capa de texto no hay página, ni la 1."""
        c = _cita(_ubicar(SO_EPI, "SO0101", _leidos((EPI, _escaneado()))), "LA EPICRISIS")
        assert not c["hallado"]

    @pytest.mark.parametrize(
        "nombre,texto,documento,termino",
        [
            (
                DQX,
                "NO APORTA LA DESCRIPCION QUIRURGICA",
                "LA DESCRIPCIÓN QUIRÚRGICA",
                "DESCRIPCION QUIRURGICA",
            ),
            (
                PDX,
                "NO APORTA EL REPORTE DE RESULTADO",
                "EL REPORTE DE RESULTADO",
                "REPORTE DE RESULTADO",
            ),
        ],
    )
    def test_dqx_y_pdx_con_y_sin_cups(self, nombre, texto, documento, termino):
        glosa = f"SO0101 | {FACTURA} | NUEVA EPS. {texto}."
        # Con el CUPS en una página sin título: esa página (la regla del bot).
        sin_titulo = _pdf(["INFORME", "TIEMPOS", f"PROCEDIMIENTO {CUPS}"])
        c = _cita(_ubicar(glosa, "SO0101", _leidos((nombre, sin_titulo)), CUPS), documento)
        assert (c["archivo"], c["pagina"]) == (nombre, 3)
        assert "la página nombra el CUPS" in c["como_se_hallo"]
        # Sin CUPS en la glosa: la primera página con el título.
        con_titulo = _pdf(["INFORME", termino, termino + " (CONTINUACION)"])
        c = _cita(_ubicar(glosa, "SO0101", _leidos((nombre, con_titulo))), documento)
        assert (c["archivo"], c["pagina"]) == (nombre, 2)
        # Con el CUPS en otra página que el título: gana el título, como en el bot.
        c = _cita(
            _ubicar(glosa, "SO0101", _leidos((nombre, _pdf([termino, f"X {CUPS}"]))), CUPS),
            documento,
        )
        assert c["pagina"] == 1
        # Ni título ni CUPS: la página 1.
        c = _cita(_ubicar(glosa, "SO0101", _leidos((nombre, _pdf(["A", "B"]))), CUPS), documento)
        assert (c["archivo"], c["pagina"]) == (nombre, 1)

    @pytest.mark.parametrize(
        "texto,documento,termino",
        [
            (
                "NO APORTA LA DESCRIPCION QUIRURGICA",
                "LA DESCRIPCIÓN QUIRÚRGICA",
                "DESCRIPCION QUIRURGICA",
            ),
            (
                "NO APORTA EL REPORTE DE RESULTADO",
                "EL REPORTE DE RESULTADO",
                "REPORTE DE RESULTADO",
            ),
        ],
    )
    def test_fuera_de_su_archivo_solo_con_el_cups_en_la_pagina(self, texto, documento, termino):
        glosa = f"SO0101 | {FACTURA} | NUEVA EPS. {texto}."
        con = _pdf([ENC + "\nINGRESO", ENC + f"\n{termino}\nSE REALIZA {CUPS}"])
        sin = _pdf([ENC + "\nINGRESO", ENC + f"\n{termino}\nSE REALIZA OTRO"])
        c = _cita(_ubicar(glosa, "SO0101", _leidos((HEV, con)), CUPS), documento)
        assert (c["archivo"], c["pagina"]) == (HEV, 2)
        assert not _cita(_ubicar(glosa, "SO0101", _leidos((HEV, sin)), CUPS), documento)["hallado"]
        # Sin CUPS en la glosa, nada fuera de su archivo.
        assert not _cita(_ubicar(glosa, "SO0101", _leidos((HEV, con))), documento)["hallado"]

    @pytest.mark.parametrize(
        "texto,documento,hoja",
        [
            (
                "NO ANEXA CONSENTIMIENTO INFORMADO",
                "EL CONSENTIMIENTO INFORMADO",
                "CONSENTIMIENTO INFORMADO",
            ),
            ("SIN FORMATO MIPRES", "EL FORMATO MIPRES", "MIPRES"),
        ],
    )
    def test_lo_que_no_tiene_archivo_propio(self, texto, documento, hoja):
        glosa = f"SO3401 | {FACTURA} | NUEVA EPS. {texto}."
        con = _pdf([ENC + "\nORDENES", ENC + f"\n{hoja}\nPROCEDIMIENTO {CUPS}"])
        sin = _pdf([ENC + "\nORDENES", ENC + f"\n{hoja}\nPROCEDIMIENTO"])
        c = _cita(_ubicar(glosa, "SO3401", _leidos((OPF, con)), CUPS), documento)
        assert (c["hallado"], c["archivo"], c["pagina"]) == (True, OPF, 2)
        c = _cita(_ubicar(glosa, "SO3401", _leidos((OPF, sin)), CUPS), documento)
        assert not c["hallado"] and c["oracion"].startswith(us.PONE_A_DISPOSICION)

    def test_la_epicrisis_en_otro_archivo_con_el_cups(self):
        """P-127: la hoja titulada EPICRISIS en un PDX, con el CUPS: es la regla del
        bot, y se nombra (el «NO RADICAR» lo decide el índice, abajo)."""
        pdx = _pdf(["RESULTADO", f"EPICRISIS\nPROCEDIMIENTO {CUPS}"])
        c = _cita(_ubicar(SO_EPI, "SO0101", _leidos((PDX, pdx)), CUPS), "LA EPICRISIS")
        assert (c["archivo"], c["pagina"]) == (PDX, 2)

    async def test_la_epicrisis_del_pdx_no_quita_el_no_radicar(self, monkeypatch, tmp_path):
        pdx = _pdf(["RESULTADO", f"EPICRISIS\nPROCEDIMIENTO {CUPS}"])
        _con_indice(monkeypatch, tmp_path, {FACTURA: [(PDX, "PDX", "pdx", pdx)]})
        texto = SO_EPI.replace("LA EPICRISIS.", f"LA EPICRISIS DEL PROCEDIMIENTO {CUPS} DEL 01-10.")
        r = await _motor(monkeypatch, respuesta=CONTESTA).analizar(
            _glosa(texto=texto, factura=FACTURA), contexto_pdf="", contratos_db={}
        )
        d = _plano(r.dictamen).upper()
        assert "LA EPICRISIS OBRA EN EL ARCHIVO PDX_900006037_HUS600001.PDF, PÁGINA 2" in d
        assert "NO RADICAR TODAVÍA" in d

    def test_el_bot_sigue_buscando_como_siempre(self):
        """El bot no usa la regla de la pantalla: su título vale sin el CUPS en
        cualquier archivo, como lo fijan sus pruebas con los PDF del lote."""
        hev = [(HEV, us.paginas_planas(_pdf([ENC + "\nSE APLICA SEGUN ORDEN MEDICA"])))]
        assert us.ubicar_en_los_pdf(("LA ORDEN MÉDICA",), hev)["LA ORDEN MÉDICA"]["pagina"] == 1
        u = _ubicar("SO0101 NO APORTA LA ORDEN MEDICA", "SO0101", hev)
        assert not _cita(u, "LA ORDEN MÉDICA")["hallado"]


# ── 3. Frenar, no corregir ─────────────────────────────────────────────────

R4 = (
    "TODA VEZ QUE LA EPICRISIS OBRA EN EL ARCHIVO SOPORTES.PDF, PÁGINA 3, DE LOS SOPORTES "
    "RADICADOS CON LA FACTURA, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA CONFORME AL ARTÍCULO "
    "57 DE LA LEY 1438 DE 2011."
)
R4B = (
    "LA EPICRISIS OBRA EN EL ARCHIVO EPI_900006037_HUS600001.PDF, PÁGINA 2, DONDE CONSTA QUE EL "
    "PACIENTE REQUIRIÓ HOSPITALIZACIÓN POR 5 DÍAS, EN CUMPLIMIENTO DEL ARTÍCULO 2.5.3.4.2.4 DEL "
    "DECRETO 780 DE 2016."
)

# Las que dan una ubicación que el motor no halló (con el EPI en Y:, la epicrisis
# en la página 1): sondas de la tercera revisión (sonda_frases.py, R4, R5, R7).
NO_HALLADAS = [
    R4,
    R4B,
    "LA EPICRISIS OBRA EN SOPORTES.PDF, PÁGINA 3, DE LOS SOPORTES RADICADOS CON LA FACTURA.",
    "LA EPICRISIS OBRA EN EL DOCUMENTO SOPORTES.PDF, PÁGINA 3.",
    "LA EPICRISIS OBRA EN LA PÁGINA 3 DEL PDF SOPORTES.PDF, RADICADO CON LA FACTURA.",
    "LA EPICRISIS OBRA A FOLIO 3 DE LOS SOPORTES RADICADOS CON LA FACTURA.",
    "LA EPICRISIS SE ENCUENTRA EN EL ARCHIVO EPI_900006037_HUS600001.PDF, PÁGINA 5.",
    "LA EPICRISIS REPOSA EN EL ARCHIVO EPI_900006037_HUS600001.PDF, FOLIO 5.",
    "LA EPICRISIS OBRA EN EL ARCHIVO SOPORTES.PDF, PÁGINAS 3 Y 4, DE LOS SOPORTES RADICADOS.",
    "LA EPICRISIS OBRA EN EL ARCHIVO SOPORTES.PDF, PÁGINA N.° 3, DE LOS SOPORTES RADICADOS.",
    "LA EPICRISIS OBRA EN EL FOLIO 3 DEL ARCHIVO SOPORTES.PDF, RADICADO CON LA FACTURA.",
    "LA EPICRISIS Y LA DESCRIPCIÓN QUIRÚRGICA OBRAN EN EL ARCHIVO EPI_900006037_HUS600001.PDF, "
    "PÁGINA 1, DE LOS SOPORTES RADICADOS CON LA FACTURA.",
    "LA EPICRISIS OBRA EN EL ARCHIVO EPI_900006037_HUS600001.PDF, PÁGINA 1, Y LA DESCRIPCIÓN "
    "QUIRÚRGICA OBRA EN EL ARCHIVO HEV_900006037_HUS600001.PDF, PÁGINA 2.",
    "LA HISTORIA CLÍNICA OBRA EN EL ARCHIVO EPI_900006037_HUS600001.PDF, PÁGINA 1, DE LOS "
    "SOPORTES RADICADOS CON LA FACTURA.",
    "AUNQUE LA ENTIDAD AFIRMA QUE NO SE ADJUNTÓ LA EPICRISIS, EN EL ARCHIVO "
    "HEV_900006037_HUS600001.PDF, PÁGINA 4, CONSTA EL EGRESO DEL PACIENTE.",
    "TAL COMO CONSTA EN EL ARCHIVO SOPORTES.PDF, EL PACIENTE EGRESÓ EN BUENAS CONDICIONES.",
    "SEGÚN CONSTA A FOLIO 25 DE LA HISTORIA CLÍNICA, EL PACIENTE EGRESÓ ESTABLE.",
]
# Las que sí son lo que halló el motor, o no dan ubicación.
HALLADAS = [
    LA_DEL_EPI,
    "DE CONFORMIDAD CON EL ARTÍCULO 2.5.3.4.2.4 DEL DECRETO 780 DE 2016, " + LA_DEL_EPI,
    "LA EPICRISIS OBRA EN EL ARCHIVO EPI 900006037 HUS600001, PÁG. 1, DE LOS SOPORTES.",
    "LA EPICRISIS OBRA EN EL FOLIO 1 DEL ARCHIVO EPI_900006037_HUS600001.PDF.",
    'LA EPICRISIS OBRA EN EL ARCHIVO "EPI-900006037-HUS600001.PDF", PÁGINA 1.',
    "LA EPICRISIS OBRA EN EL EXPEDIENTE CLÍNICO DEL PACIENTE.",
    "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA EPICRISIS.",
    "EL CONTRATO OBRA EN EL ARCHIVO DE LA ENTIDAD.",
    # Un folio sin archivo, de un papel que no es un soporte: no es una ubicación en Y:.
    "LA ENTIDAD LO DICE EN EL FOLIO 2 DE SU COMUNICACIÓN DEL 15-10-2026.",
]


class TestFrenarNoCorregir:
    @pytest.mark.parametrize("frase", NO_HALLADAS)
    def test_la_ubicacion_que_el_motor_no_hallo_se_senala(self, frase):
        escrito = "ESE HUS NO ACEPTA LA GLOSA SO0101. " + frase + " SE SOLICITA LEVANTAR LA GLOSA."
        assert [x["frase"] for x in us.ubicaciones_sin_hallar(escrito, _u_epi())] == [frase]

    @pytest.mark.parametrize("frase", HALLADAS)
    def test_lo_que_hallo_el_motor_no_frena(self, frase):
        escrito = "ESE HUS NO ACEPTA LA GLOSA SO0101. " + frase + " SE SOLICITA LEVANTAR LA GLOSA."
        assert us.ubicaciones_sin_hallar(escrito, _u_epi()) == []

    @pytest.mark.parametrize("frase", [R4, R4B])
    def test_el_texto_no_se_toca(self, frase):
        """La petición, la Ley 1438 y el artículo 2.5.3.4.2.4 se quedan: el motor
        no corrige, solo agrega su oración y la nota."""
        escrito = "ESE HUS NO ACEPTA LA GLOSA SO0101. " + frase
        texto, notas = us.con_las_citas(escrito, _u_epi())
        assert texto.startswith(escrito)
        assert LA_DEL_EPI in texto
        revise = [n for n in notas if n.startswith("Revise: la IA escribió una ubicación")]
        assert len(revise) == 1 and frase in revise[0] and "antes de radicar" in revise[0]
        assert "EPI_900006037_HUS600001.pdf, página 1" in revise[0]

    def test_sin_ubicacion_no_hay_nota(self):
        _, notas = us.con_las_citas("ESE HUS NO ACEPTA LA GLOSA. " + LA_DEL_EPI, _u_epi())
        assert not any(n.startswith("Revise: la IA") for n in notas)

    def test_el_aviso_frena_con_la_marca_que_ya_existia(self):
        from app.services.glosa_service import _bloqueos_para_radicar, _sin_la_voz_del_motor
        from app.services.marcas_de_bloqueo import MOTIVOS_QUE_SON_DATOS

        items = us.ubicaciones_sin_hallar("ESE HUS. " + R4, _u_epi())
        aviso = us.aviso_de_ubicaciones(items)
        assert aviso.startswith("⛔ CONFIRME ESTE DATO ANTES DE RADICAR:") and "\n" not in aviso
        motivos = _bloqueos_para_radicar("<p>ESE HUS.</p>\n\n" + aviso)
        assert motivos == ["El escrito da por cierto un dato que el motor no pudo confirmar"]
        assert motivos[0] not in MOTIVOS_QUE_SON_DATOS  # es NO LISTO, no un dato que falta
        assert "CONFIRME" not in _sin_la_voz_del_motor("ESE HUS.\n\n" + aviso)

    def test_si_una_red_quito_la_frase_no_se_frena(self):
        items = us.ubicaciones_sin_hallar("ESE HUS. " + R4, _u_epi())
        assert us.siguen_en_el_escrito(items, "<p>ESE HUS.<br/>" + R4.lower() + "</p>") == items
        assert us.siguen_en_el_escrito(items, "<p>ESE HUS. SE SOLICITA LEVANTAR.</p>") == []

    def test_sin_buscar_no_se_frena(self):
        assert us.ubicaciones_sin_hallar(R4, None) == []


class TestElMotorFrenaSinCorregir:
    async def _analizar(self, monkeypatch, tmp_path, respuesta):
        _con_indice(monkeypatch, tmp_path, {FACTURA: [(EPI, "EPI", "epicrisis", _epi())]})
        return await _motor(monkeypatch, respuesta=respuesta).analizar(
            _glosa(texto=SO_EPI, factura=FACTURA), contexto_pdf="", contratos_db={}
        )

    @pytest.mark.parametrize("frase", [R4, R4B])
    async def test_r4_la_peticion_y_la_norma_se_quedan(self, monkeypatch, tmp_path, frase):
        respuesta = CONTESTA.replace("SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.", frase)
        r = await self._analizar(monkeypatch, tmp_path, respuesta)
        d = _plano(r.dictamen).upper()
        if frase is R4:
            assert "SOPORTES.PDF, PÁGINA 3" in d
            assert "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA CONFORME AL ARTÍCULO 57" in d
            assert "LEY 1438 DE 2011" in d
        else:
            assert "DONDE CONSTA QUE EL PACIENTE REQUIRIÓ HOSPITALIZACIÓN" in d
            assert "ARTÍCULO 2.5.3.4.2.4 DEL DECRETO 780 DE 2016" in d
        assert LA_DEL_EPI in d
        assert "CONFIRME ESTE DATO ANTES DE RADICAR" in d
        assert r.bloqueado_para_radicar
        assert "El escrito da por cierto un dato que el motor no pudo confirmar" in (
            r.motivos_bloqueo or []
        )
        assert any(
            c.startswith("Revise: la IA escribió una ubicación que el motor no halló en Y:")
            for c in r.correcciones or []
        )

    async def test_la_frase_del_motor_escrita_por_la_ia_no_frena(self, monkeypatch, tmp_path):
        respuesta = CONTESTA.replace("SE SOLICITA", LA_DEL_EPI + " SE SOLICITA")
        r = await self._analizar(monkeypatch, tmp_path, respuesta)
        d = _plano(r.dictamen).upper()
        assert d.count(LA_DEL_EPI) == 1
        assert "CONFIRME ESTE DATO" not in d
        assert not r.bloqueado_para_radicar, r.motivos_bloqueo


# ── 4. El freno «no habla de lo que la entidad pidió» se mide después ─────

OTRO_TEMA = (
    "ESE HUS NO ACEPTA LA GLOSA SO0101. LA TARIFA FACTURADA CORRESPONDE AL CONTRATO VIGENTE "
    "ENTRE LAS PARTES Y AL MANUAL TARIFARIO PACTADO, Y EL VALOR COBRADO NO SUPERA LO CONVENIDO. "
    "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
MAL_ATRIBUIDA = (
    "LA HISTORIA CLÍNICA OBRA EN EL ARCHIVO EPI_900006037_HUS600001.PDF, PÁGINA 1, DE LOS "
    "SOPORTES RADICADOS CON LA FACTURA."
)


class TestElFrenoNoSeCalla:
    """La frase que pone el motor trae las palabras de la objeción («… LA
    EPICRISIS»): el freno lee el escrito sin lo que de verdad puso el motor
    (`poner_las_citas`), también cuando la IA escribió una ubicación de más."""

    async def test_otro_tema(self, monkeypatch, tmp_path):
        r = await TestElMotorFrenaSinCorregir()._analizar(monkeypatch, tmp_path, OTRO_TEMA)
        assert "NO HABLA DE LO QUE LA ENTIDAD PIDI" in _plano(r.dictamen).upper()

    async def test_otro_tema_con_una_frase_mal_atribuida(self, monkeypatch, tmp_path):
        respuesta = OTRO_TEMA.replace("SE SOLICITA", MAL_ATRIBUIDA + " SE SOLICITA")
        r = await TestElMotorFrenaSinCorregir()._analizar(monkeypatch, tmp_path, respuesta)
        d = _plano(r.dictamen).upper()
        assert MAL_ATRIBUIDA in d  # no se toca
        assert "NO HABLA DE LO QUE LA ENTIDAD PIDI" in d
        assert "CONFIRME ESTE DATO ANTES DE RADICAR" in d

    def test_lo_puesto_es_solo_la_oracion_del_motor(self):
        escrito = "ESE HUS NO ACEPTA LA GLOSA. " + MAL_ATRIBUIDA + " SE SOLICITA LEVANTAR LA GLOSA."
        texto, _, puesto = us.poner_las_citas(escrito, _u_epi())
        assert puesto == [LA_DEL_EPI]
        assert us.sin_el_parrafo(texto, puesto).count("EPICRISIS") == 0


# ── 5. La lectura de Y: es la plana del bot ────────────────────────────────


def test_la_pantalla_lee_los_pdf_como_el_bot(monkeypatch, tmp_path):
    """Sin la estructura de la página (`get_text("dict")`, 2,5 veces más cara):
    lo que guarda la lectura de Y: es `paginas_planas`, lo mismo que lee el bot."""
    hev = _pdf([ENC + "\nINGRESO", ENC + "\nEPICRISIS\nRESUMEN"])
    _con_indice(monkeypatch, tmp_path, {FACTURA: [(HEV, "HEV", "historia_clinica", hev)]})
    r = us.leer_los_radicados(FACTURA)
    assert r["leidos"] == [(HEV, us.paginas_planas(hev))]
    assert not hasattr(us, "paginas_con_renglones")


# ── 6. Cuarta revisión en contra del 28-10: lo que el freno no veía ───────
# Sondas: revision_fidelidad (M1, M2, M3, multi-código) y revision_regresiones
# (folio del mapa forense, el HEV que pide nombrar el bloque «NÓMBRELO»).

SO_EPI_Y_HC = (
    f"SO0101 | {FACTURA} | NUEVA EPS. NO SE ADJUNTA LA EPICRISIS NI LA HISTORIA CLINICA. "
    "VALOR OBJETADO $500.000."
)
HEV_DE_3 = [ENC + "\nEVOLUCION 1", ENC + "\nNOTA DE EGRESO\nFAMILIAR LLEVA EPICRISIS", ENC + "\nE3"]
DEL_EPI = "EPI_900006037_HUS600001.PDF"
DEL_HEV = "HEV_900006037_HUS600001.PDF"


def _u(texto: str, *archivos: tuple[str, bytes]) -> dict:
    u = _ubicar(texto, "SO0101", _leidos(*archivos))
    u["archivos_en_y"] = [n for n, _ in archivos]
    return u


def _frena(frase: str, u: dict, forense: frozenset = frozenset()) -> bool:
    escrito = "ESE HUS NO ACEPTA LA GLOSA SO0101. " + frase + " SE SOLICITA LEVANTAR LA GLOSA."
    return bool(us.ubicaciones_sin_hallar(escrito, u, forense))


class TestLoQueNombraLaFrase:
    """M1 y M3: el corte en la última coma no veía el documento («X, QUE OBRA EN…»)
    ni el que va detrás de la ubicación («EN EL ARCHIVO …, PÁGINA 1, OBRAN …»)."""

    @pytest.mark.parametrize(
        "frase",
        [
            f"LA EPICRISIS, QUE HACE PARTE DE LA HISTORIA CLÍNICA, OBRA EN EL ARCHIVO {DEL_HEV}, "
            "PÁGINA 1, DE LOS SOPORTES RADICADOS CON LA FACTURA.",
            f"EN EL ARCHIVO {DEL_HEV}, PÁGINA 1, OBRAN LA HISTORIA CLÍNICA Y LA EPICRISIS DEL "
            "PACIENTE.",
            f"LA EPICRISIS OBRA EN EL ARCHIVO {DEL_HEV}, PÁGINA 1, DE LOS SOPORTES RADICADOS.",
        ],
    )
    def test_m1_la_epicrisis_en_el_hev_frena(self, frase):
        u = _u(SO_EPI_Y_HC, (HEV, _pdf(HEV_DE_3)))
        assert _cita(u, "LA HISTORIA CLÍNICA")["pagina"] == 1
        assert _frena(frase, u)

    def test_m1_la_historia_clinica_en_el_hev_no_frena(self):
        u = _u(SO_EPI_Y_HC, (HEV, _pdf(HEV_DE_3)))
        frase = f"LA HISTORIA CLÍNICA OBRA EN EL ARCHIVO {DEL_HEV}, PÁGINA 1, DE LOS SOPORTES."
        assert not _frena(frase, u)

    @pytest.mark.parametrize(
        "frase",
        [
            f"LA DESCRIPCIÓN QUIRÚRGICA, QUE OBRA EN EL ARCHIVO {DEL_EPI}, PÁGINA 1, DA CUENTA "
            "DEL PROCEDIMIENTO REALIZADO.",
            f"LA DESCRIPCIÓN QUIRÚRGICA, DOCUMENTO QUE REPOSA EN EL ARCHIVO {DEL_EPI}, PÁGINA 1.",
            f"LA DESCRIPCIÓN QUIRÚRGICA OBRA EN EL ARCHIVO {DEL_EPI}, PÁGINA 1.",
        ],
    )
    def test_m3_la_descripcion_quirurgica_en_el_epi_frena(self, frase):
        texto = SO_EPI.replace("LA EPICRISIS.", "LA EPICRISIS NI LA DESCRIPCION QUIRURGICA.")
        assert _frena(frase, _u(texto, (EPI, _epi())))

    @pytest.mark.parametrize(
        "frase",
        [
            # Dos ubicaciones en la misma frase, las dos halladas.
            f"LA EPICRISIS OBRA EN EL ARCHIVO {DEL_EPI}, PÁGINA 1, Y LA HISTORIA CLÍNICA OBRA EN "
            f"EL ARCHIVO {DEL_HEV}, PÁGINA 1, DE LOS SOPORTES RADICADOS CON LA FACTURA.",
            # Abre con lo que pidió la entidad: el pedazo justo antes es el que manda.
            f"RESPECTO DE LA HISTORIA CLÍNICA Y LA EPICRISIS, LA EPICRISIS OBRA EN EL ARCHIVO "
            f"{DEL_EPI}, PÁGINA 1, DE LOS SOPORTES RADICADOS CON LA FACTURA.",
        ],
    )
    def test_lo_hallado_sigue_sin_frenar(self, frase):
        u = _u(SO_EPI_Y_HC, (EPI, _epi()), (HEV, _pdf(HEV_DE_3)))
        assert (
            _cita(u, "LA EPICRISIS")["archivo"],
            _cita(u, "LA HISTORIA CLÍNICA")["archivo"],
        ) == (
            EPI,
            HEV,
        )
        assert not _frena(frase, u)

    def test_dos_ubicaciones_una_mal_atribuida(self):
        u = _u(SO_EPI_Y_HC, (EPI, _epi()), (HEV, _pdf(HEV_DE_3)))
        frase = (
            f"LA EPICRISIS OBRA EN EL ARCHIVO {DEL_EPI}, PÁGINA 1, Y LA EPICRISIS TAMBIÉN EN EL "
            f"ARCHIVO {DEL_HEV}, PÁGINA 1."
        )
        assert _frena(frase, u)


class TestLaPaginaAbreviada:
    """M2: «FLS.», «PÁGS.», «FOLS.», «PAGS.», «FL.» y «PÁGINA NÚMERO n» pasaban sin freno,
    y el revisor de citas sí las reconoce (`extractor_folios._PALABRA_FOLIO`)."""

    @pytest.mark.parametrize(
        "pagina",
        ["FLS. 2 A 3", "PÁGS. 2 Y 3", "FOLS. 3", "PAGS. 3", "FL. 3", "PÁGINA NÚMERO 3", "PÁG 3"],
    )
    def test_la_que_no_hallo_el_motor_frena(self, pagina):
        frase = f"LA EPICRISIS OBRA EN EL ARCHIVO {DEL_EPI}, {pagina}, DE LOS SOPORTES RADICADOS."
        assert [x["frase"] for x in us.ubicaciones_sin_hallar("ESE HUS. " + frase, _u_epi())] == [
            frase
        ]

    @pytest.mark.parametrize("pagina", ["FLS. 1", "FL. 1", "PÁGS. 1", "PÁGINA NÚMERO 1"])
    def test_la_que_hallo_no_frena_y_no_se_repite(self, pagina):
        frase = f"LA EPICRISIS OBRA EN EL ARCHIVO {DEL_EPI}, {pagina}, DE LOS SOPORTES RADICADOS."
        escrito = "ESE HUS NO ACEPTA LA GLOSA SO0101. " + frase
        assert us.ubicaciones_sin_hallar(escrito, _u_epi()) == []
        assert us.parrafo_que_agrega(escrito, _u_epi()) == ""  # el motor no la repite

    def test_las_mismas_palabras_que_el_revisor_de_citas(self):
        from app.services.extractor_folios import _PATRON_FOLIO_CITADO

        for forma in (
            "FOLIO 3",
            "FOLIOS 3 Y 4",
            "FLS. 3",
            "FL. 3",
            "HOJA 3",
            "PÁGINA 3",
            "PÁGS. 3",
        ):
            assert _PATRON_FOLIO_CITADO.search(forma), forma
            assert us._RE_PAGINA.search(forma), forma


class TestElArchivoPropioSinPagina:
    """El bloque «EL SOPORTE QUE LE PIDEN YA ESTÁ EN EL EXPEDIENTE — NÓMBRELO» le pide
    a la IA nombrar el HEV como la historia clínica: eso es «Solo lo seguro» (a)."""

    def _u_pdx(self) -> dict:
        pdx = _pdf([ENC + "\nREPORTE DE RESULTADO\nEXAMEN 903841 GLUCOSA"])
        texto = f"SO2101 | {FACTURA} | NUEVA EPS. NO SE EVIDENCIA EL REPORTE DE RESULTADO."
        u = _ubicar(texto, "SO2101", _leidos((HEV, _pdf(HEV_DE_3)), (PDX, pdx)), "903841")
        u["archivos_en_y"] = [HEV, PDX]
        return u

    def test_la_historia_clinica_en_su_hev(self):
        frase = (
            f"ADEMÁS, LA HISTORIA CLÍNICA OBRA EN EL ARCHIVO {DEL_HEV}, RADICADO CON LA FACTURA."
        )
        assert not _frena(frase, self._u_pdx())

    @pytest.mark.parametrize("documento", ["LA DESCRIPCIÓN QUIRÚRGICA", "LA EPICRISIS"])
    def test_otro_documento_en_el_hev_sigue_frenando(self, documento):
        frase = f"{documento} OBRA EN EL ARCHIVO {DEL_HEV}, RADICADO CON LA FACTURA."
        assert _frena(frase, self._u_pdx())

    def test_un_archivo_que_no_esta_en_y_sigue_frenando(self):
        frase = "LA HISTORIA CLÍNICA OBRA EN EL ARCHIVO HEV_900006037_HUS999999.PDF, RADICADO."
        assert _frena(frase, self._u_pdx())


FORENSE = (
    "═══ EVIDENCIA FORENSE (folios auditados de los soportes) ═══\n"
    "FOLIO 47 — DESCRIPCIÓN QUIRÚRGICA DEL 12/03/2026: APENDICECTOMÍA (471101), "
    "CIRUJANO DR. JUAN PÉREZ.\n"
    "FOLIO 23 — NOTA DE EVOLUCIÓN DEL 10/10/2026: SIGNOS DE SEPSIS, REQUIERE UCI.\n"
    "═══ FIN EVIDENCIA FORENSE ═══\n"
)


class TestElFolioDelMapaForense:
    """La regla 8.septdecies le pide a la IA citar el folio que trae el mapa del
    auditor forense, que el motor arma leyendo los PDF de Y:. Eso no es una
    ubicación que el motor no halló (P-129)."""

    def test_los_folios_del_mapa(self):
        contexto = FORENSE + "═══ SOPORTE AUTO (HEV): x ═══\n--- PÁG 5 ---\nFOLIO 9 NOTA"
        assert us.folios_del_forense(contexto) == {47, 23}

    def test_no_cuentan_el_mapa_de_groq_ni_un_bloque_sin_cierre(self):
        from app.services.auditor_forense import ENCABEZADO_MAPA_CON_TEXTO

        groq = ENCABEZADO_MAPA_CON_TEXTO + "\nPÁG 47 — DESCRIPCIÓN\n═══ FIN EVIDENCIA FORENSE ═══\n"
        assert us.folios_del_forense(groq) == frozenset()
        sin_cierre = "═══ EVIDENCIA FORENSE (folios auditados de los soportes) ═══\nFOLIO 47\n"
        assert us.folios_del_forense(sin_cierre + "--- PÁG 3 ---") == frozenset()

    def test_el_folio_25_frena_solo_si_no_esta_en_el_mapa(self):
        frase = "SEGÚN CONSTA A FOLIO 25 DE LA HISTORIA CLÍNICA, EL PACIENTE EGRESÓ ESTABLE."
        assert _frena(frase, _u_epi())
        assert _frena(frase, _u_epi(), frozenset({23, 47}))
        assert not _frena(frase, _u_epi(), frozenset({25}))

    def test_con_el_archivo_no_vale_el_folio_del_mapa(self):
        """El mapa no dice de qué PDF es el folio: con el archivo, se juzga contra
        lo que halló el motor, como siempre."""
        frase = f"LA EPICRISIS OBRA EN EL ARCHIVO {DEL_EPI}, FOLIO 47, DE LOS SOPORTES RADICADOS."
        assert _frena(frase, _u_epi(), frozenset({47}))


class TestElMotorConLaCuartaRevision:
    def _dqx(self) -> bytes:
        return _pdf(
            [
                ENC + "\nHOJA DE INGRESO",
                ENC + "\nDESCRIPCION QUIRURGICA\nPROCEDIMIENTO 471101 APENDICECTOMIA",
                ENC + "\nNOTA POSTOPERATORIA",
            ]
        )

    @pytest.mark.parametrize(
        "caso",
        [
            (
                "SO0101 | HUS0000600001 | NUEVA EPS. NO APORTA LA DESCRIPCION QUIRURGICA DEL "
                "PROCEDIMIENTO 471101. VALOR OBJETADO $500.000.",
                "ESE HUS NO ACEPTA LA GLOSA SO0101. LA ENTIDAD OBJETA QUE NO SE APORTA LA "
                "DESCRIPCIÓN QUIRÚRGICA DEL PROCEDIMIENTO 471101; EL HOSPITAL NO COMPARTE ESA "
                "OBJECIÓN. EL PROCEDIMIENTO OBJETADO SE ENCUENTRA REGISTRADO EN LA DESCRIPCIÓN "
                "QUIRÚRGICA, FOLIO 47, DEL 12 DE MARZO DE 2026, REALIZADO POR EL DR. JUAN PÉREZ, "
                "LO CUAL DESVIRTÚA LA CAUSAL INVOCADA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.",
                "dqx",
            ),
            (
                "CL0101 | HUS0000600001 | NUEVA EPS. NO ES PERTINENTE LA ESTANCIA EN UCI SEGUN "
                "HISTORIA CLINICA. VALOR OBJETADO $500.000.",
                "ESE HUS NO ACEPTA LA GLOSA CL0101. LA ENTIDAD OBJETA LA PERTINENCIA DE LA "
                "ESTANCIA EN UCI; EL HOSPITAL NO COMPARTE ESA OBJECIÓN. SEGÚN LA NOTA DE "
                "EVOLUCIÓN DEL 10 DE OCTUBRE DE 2026, FOLIO 23 DE LA HISTORIA CLÍNICA, EL "
                "PACIENTE PRESENTABA SIGNOS DE SEPSIS Y REQUERÍA MANEJO EN UCI, LO QUE JUSTIFICA "
                "LA ESTANCIA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.",
                "hev",
            ),
        ],
        ids=["so_dqx_folio_47", "cl_hc_folio_23"],
    )
    async def test_el_folio_del_mapa_forense_no_frena(self, monkeypatch, tmp_path, caso):
        texto, respuesta, cual = caso
        hev = _pdf([ENC + f"\nEVOLUCION {i}" for i in range(1, 31)])
        archivo = (DQX, "DQX", "descripcion_quirurgica", self._dqx())
        if cual == "hev":
            archivo = (HEV, "HEV", "historia_clinica", hev)
        _con_indice(monkeypatch, tmp_path, {FACTURA: [archivo]})
        r = await _motor(monkeypatch, respuesta=respuesta).analizar(
            _glosa(texto=texto, factura=FACTURA), contexto_pdf=FORENSE, contratos_db={}
        )
        d = _plano(r.dictamen).upper()
        assert "FOLIO 47" in d or "FOLIO 23" in d  # el texto de la IA queda
        assert "CONFIRME ESTE DATO" not in d
        assert not r.bloqueado_para_radicar, r.motivos_bloqueo
        assert not any(c.startswith("Revise: la IA") for c in r.correcciones or [])

    async def test_el_hev_que_pide_nombrar_el_bloque_nombrelo(self, monkeypatch, tmp_path):
        pdx = _pdf([ENC + "\nREPORTE DE RESULTADO\nEXAMEN 903841 GLUCOSA EN SUERO"])
        _con_indice(
            monkeypatch,
            tmp_path,
            {
                FACTURA: [
                    (HEV, "HEV", "historia_clinica", _pdf(HEV_DE_3)),
                    (PDX, "PDX", "pdx", pdx),
                ]
            },
        )
        respuesta = (
            "ESE HUS NO ACEPTA LA GLOSA SO2101. LA ENTIDAD OBJETA QUE NO SE EVIDENCIA EL REPORTE "
            "DE RESULTADO DEL EXAMEN 903841; EL HOSPITAL NO COMPARTE ESA OBJECIÓN. EL REPORTE DE "
            f"RESULTADO OBRA EN EL ARCHIVO {PDX.upper()}, PÁGINA 1, DE LOS SOPORTES RADICADOS CON "
            f"LA FACTURA. ADEMÁS, LA HISTORIA CLÍNICA OBRA EN EL ARCHIVO {DEL_HEV}, RADICADO CON "
            "LA FACTURA, Y DA CUENTA DE LA ORDEN DEL EXAMEN. SE SOLICITA EL LEVANTAMIENTO DE LA "
            "GLOSA."
        )
        texto = (
            f"SO2101 | {FACTURA} | NUEVA EPS. NO SE EVIDENCIA EL REPORTE DE RESULTADO DEL "
            "903841. VALOR OBJETADO $500.000."
        )
        r = await _motor(monkeypatch, respuesta=respuesta).analizar(
            _glosa(texto=texto, factura=FACTURA), contexto_pdf="", contratos_db={}
        )
        d = _plano(r.dictamen).upper()
        assert f"LA HISTORIA CLÍNICA OBRA EN EL ARCHIVO {DEL_HEV}" in d
        assert "CONFIRME ESTE DATO" not in d
        assert not r.bloqueado_para_radicar, r.motivos_bloqueo


class TestLaSeccionDeUnCodigoAdicional:
    """La sección de un código adicional la escribe otra llamada a la IA. Su
    ubicación inventada sale NO LISTO, con el texto intacto."""

    PRINCIPAL = (
        "ESE HUS NO ACEPTA LA GLOSA SO0101. LA ENTIDAD OBJETA QUE NO SE ADJUNTA LA EPICRISIS; "
        "EL HOSPITAL NO COMPARTE ESA OBJECIÓN, PORQUE LA EPICRISIS DE LA ESTANCIA FUE RADICADA "
        "CON LA FACTURA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    TEXTO = (
        f"SO0101 | {FACTURA} | NUEVA EPS. NO SE ADJUNTA LA EPICRISIS. VALOR OBJETADO $500.000.\n"
        f"SO3401 | {FACTURA} | NUEVA EPS. NO SE ADJUNTA LA HISTORIA CLINICA. VALOR OBJETADO "
        "$200.000."
    )

    async def _analizar(self, monkeypatch, tmp_path, archivos, seccion):
        import app.services.dictamen_directo as dd
        import app.services.validador_dictamen as vd
        from app.services.glosa_service import GlosaService

        for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
            monkeypatch.delenv(v, raising=False)
        monkeypatch.setattr(vd, "detectar_defectos_criticos", lambda *a, **k: [])
        monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
        llamadas: list[str] = []

        async def fake(self, system, user, eps="", codigo="", **k):
            llamadas.append(str(codigo))
            cuerpo = seccion if str(codigo).startswith("SO34") else self_principal
            return (f"<paciente>N/A</paciente><argumento>{cuerpo}</argumento>", "stub")

        self_principal = self.PRINCIPAL
        monkeypatch.setattr(GlosaService, "_llamar_ia", fake)
        _con_indice(monkeypatch, tmp_path, {FACTURA: archivos})
        r = await GlosaService(groq_api_key=None).analizar(
            _glosa(texto=self.TEXTO, factura=FACTURA), contexto_pdf="", contratos_db={}
        )
        assert any(c.startswith("SO34") for c in llamadas)  # la sección la escribió la IA
        return r, _plano(r.dictamen).upper()

    @pytest.mark.parametrize(
        "cual,seccion",
        [
            (
                "epi",
                "ESE HUS NO ACEPTA LA GLOSA SO3401. LA ENTIDAD OBJETA QUE NO SE ADJUNTA LA "
                f"HISTORIA CLÍNICA. LA DESCRIPCIÓN QUIRÚRGICA OBRA EN EL ARCHIVO {DEL_EPI}, "
                "PÁGINA 3, DE LOS SOPORTES RADICADOS CON LA FACTURA. SE SOLICITA EL "
                "LEVANTAMIENTO DE LA GLOSA.",
            ),
            (
                "hev",
                "ESE HUS NO ACEPTA LA GLOSA SO3401. LA ENTIDAD OBJETA QUE NO SE ADJUNTA LA "
                f"HISTORIA CLÍNICA. LA EPICRISIS OBRA EN EL ARCHIVO {DEL_HEV}, PÁGINA 2, DE LOS "
                "SOPORTES RADICADOS CON LA FACTURA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.",
            ),
        ],
    )
    async def test_la_ubicacion_inventada_frena(self, monkeypatch, tmp_path, cual, seccion):
        epi = _pdf([ENC + "\nEPICRISIS\nRESUMEN DEL EGRESO", ENC + "\nCONTINUA", ENC + "\nFIN"])
        archivos = (
            [(EPI, "EPI", "epicrisis", epi)]
            if cual == "epi"
            else [(HEV, "HEV", "historia_clinica", _pdf(HEV_DE_3))]
        )
        r, d = await self._analizar(monkeypatch, tmp_path, archivos, seccion)
        frase = seccion.split(". ")[2]
        assert _plano(frase).upper() in d  # el motor no tocó el texto
        assert "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA" in d
        assert "CONFIRME ESTE DATO ANTES DE RADICAR" in d
        assert r.bloqueado_para_radicar
        assert any(
            c.startswith("Revise: la IA escribió una ubicación") and "PÁGINA" in c
            for c in r.correcciones or []
        )

    async def test_la_ubicacion_que_halla_su_codigo_no_frena(self, monkeypatch, tmp_path):
        """La sección se juzga también con lo que el motor halla para SU código: la
        historia clínica del SO3401 está en el HEV, página 1."""
        seccion = (
            "ESE HUS NO ACEPTA LA GLOSA SO3401. LA ENTIDAD OBJETA QUE NO SE ADJUNTA LA HISTORIA "
            f"CLÍNICA. LA HISTORIA CLÍNICA OBRA EN EL ARCHIVO {DEL_HEV}, PÁGINA 1, DE LOS "
            "SOPORTES RADICADOS CON LA FACTURA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        archivos = [(HEV, "HEV", "historia_clinica", _pdf(HEV_DE_3))]
        r, d = await self._analizar(monkeypatch, tmp_path, archivos, seccion)
        assert f"LA HISTORIA CLÍNICA OBRA EN EL ARCHIVO {DEL_HEV}, PÁGINA 1" in d
        assert "CONFIRME ESTE DATO" not in d
        assert "El escrito da por cierto un dato que el motor no pudo confirmar" not in (
            r.motivos_bloqueo or []
        )
