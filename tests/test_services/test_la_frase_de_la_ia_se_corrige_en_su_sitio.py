"""La frase de ubicación que escribe la IA se corrige solo en su tramo (MP-13).

La segunda revisión en contra del 28-10-2026 encontró cuatro fallas en cómo
`con_las_citas` trata lo que escribe la IA con la forma de P-117 («… OBRA EN EL
ARCHIVO X, PÁGINA n, DE LOS SOPORTES RADICADOS CON LA FACTURA.»):

1. Al quitar una frase que no era un hallazgo de Y:, se iba la oración entera
   desde el punto anterior. «DE CONFORMIDAD CON EL ARTÍCULO 2.5.3.4.2.4 DEL
   DECRETO 780 DE 2016, LA EPICRISIS OBRA EN …» quedaba «… ARTÍCULO 2.5.3.4.2.»
   (otro artículo), y el fundamento de la Ley 1438 y la Res. 2284 desaparecía.
   Y una cita correcta con el nombre entre comillas o con guiones se borraba.
2. «Solo se nombra lo de Y:» dejaba pasar formas casi iguales con el PDF subido
   con el «+»: «PÁGINAS 3 Y 4», «PÁGINA N.° 3», sin la cola, «FOLIO 3 DEL
   ARCHIVO».
3. El «⛔ NO RADICAR» se quitaba aunque el escrito nombrara la hoja del HEV para
   otra cosa y nunca dijera que ahí está la epicrisis.
4. El freno «EL ESCRITO NO HABLA DE LO QUE LA ENTIDAD PIDIÓ» se callaba cuando se
   quitaba una frase, porque el párrafo del motor se medía antes de quitarla.

Ahora el tramo equivocado («LA EPICRISIS OBRA EN … FACTURA.») se cambia en su
sitio por la oración del motor, o se quita solo ese tramo; lo que va antes no se
toca. Se juzga por el archivo y la página, no por la forma exacta. El «NO
RADICAR» se quita solo si el escrito final dice que la epicrisis obra en esa
página. Y el freno lee el escrito sin lo que de verdad puso el motor.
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
EPI = "EPI_900006037_HUS600001.pdf"
HEV = "HEV_900006037_HUS600001.pdf"
SO_EPI = f"SO0101 | {FACTURA} | NUEVA EPS. NO SE ADJUNTA LA EPICRISIS. VALOR OBJETADO $500.000."
LA_BUENA = (
    "LA EPICRISIS OBRA EN EL ARCHIVO EPI_900006037_HUS600001.PDF, PÁGINA 1, DE LOS SOPORTES "
    "RADICADOS CON LA FACTURA."
)
CONTESTA = (
    "ESE HUS NO ACEPTA LA GLOSA SO0101. LA ENTIDAD OBJETA QUE NO SE ADJUNTA LA EPICRISIS; "
    "EL HOSPITAL NO COMPARTE ESA OBJECIÓN, PORQUE LA EPICRISIS DE LA ESTANCIA FUE RADICADA "
    "CON LA FACTURA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)


def _leidos(*archivos):
    return [(nombre, list(us.paginas_con_renglones(datos))) for nombre, datos in archivos]


def _u_epi(texto: str = SO_EPI) -> dict:
    return _ubicar(texto, texto[:6], _leidos((EPI, _pdf([ENC + "\nEPICRISIS\nRESUMEN"]))))


# ── 1. Solo el tramo de P-117; nunca lo que va antes ────────────────────────


class TestSoloElTramo:
    def test_el_articulo_con_puntos_no_se_corta(self):
        """1a de la sonda: la IA puso la página 2 y el motor halló la 1."""
        escrito = (
            "ESE HUS NO ACEPTA LA GLOSA SO0101. DE CONFORMIDAD CON EL ARTÍCULO 2.5.3.4.2.4 DEL "
            "DECRETO 780 DE 2016, LA EPICRISIS OBRA EN EL ARCHIVO EPI_900006037_HUS600001.PDF, "
            "PÁGINA 2, DE LOS SOPORTES RADICADOS CON LA FACTURA. SE SOLICITA EL LEVANTAMIENTO "
            "DE LA GLOSA."
        )
        texto, notas = us.con_las_citas(escrito, _u_epi())
        assert "ARTÍCULO 2.5.3.4.2.4 DEL DECRETO 780 DE 2016, " + LA_BUENA in texto
        assert "PÁGINA 2" not in texto
        assert texto.count("LA EPICRISIS OBRA EN") == 1
        assert any("página 2" in n and "página 1" in n for n in notas)

    def test_el_fundamento_legal_se_queda(self):
        """1b: la IA imita la frase con el PDF del «+» al final de su fundamento."""
        escrito = (
            "ESE HUS NO ACEPTA LA GLOSA SO0101. EN CUMPLIMIENTO DEL ARTÍCULO 57 DE LA LEY 1438 "
            "DE 2011 Y DEL ANEXO TÉCNICO 5 DE LA RESOLUCIÓN 2284 DE 2023, QUE EXIGEN QUE LA "
            "ESTANCIA SE SOPORTE CON LA EPICRISIS, LA EPICRISIS OBRA EN EL ARCHIVO SOPORTES.PDF, "
            "PÁGINA 3, DE LOS SOPORTES RADICADOS CON LA FACTURA. SE SOLICITA EL LEVANTAMIENTO "
            "DE LA GLOSA."
        )
        texto, _ = us.con_las_citas(escrito, _u_epi())
        assert "LEY 1438 DE 2011" in texto and "RESOLUCIÓN 2284 DE 2023" in texto
        assert "SE SOPORTE CON LA EPICRISIS, " + LA_BUENA in texto
        assert "SOPORTES.PDF" not in texto.upper()
        assert texto.count("LA EPICRISIS OBRA EN") == 1

    def test_la_oferta_de_mg02_en_la_misma_oracion_se_queda(self):
        """1c: lo que se ofrece va antes en la misma oración; el motor no halló nada."""
        u = _ubicar(
            "SO0101 NO SE ADJUNTA LA EPICRISIS NI EL REPORTE DE RESULTADO",
            "SO0101",
            _leidos((HEV, _pdf([ENC + "\nEVOLUCION\nESTABLE"]))),
        )
        escrito = (
            "ESE HUS NO ACEPTA LA GLOSA. EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD EL REPORTE "
            "DE RESULTADO, Y LA EPICRISIS OBRA EN EL ARCHIVO SOPORTES.PDF, PÁGINA 3, DE LOS "
            "SOPORTES RADICADOS CON LA FACTURA. SE SOLICITA LEVANTAR LA GLOSA."
        )
        texto, notas = us.con_las_citas(escrito, u)
        assert "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD EL REPORTE DE RESULTADO" in texto
        assert "SOPORTES.PDF" not in texto.upper()
        assert "SE SOLICITA LEVANTAR LA GLOSA." in texto
        assert any("SOPORTES.PDF" in n.upper() for n in notas)

    @pytest.mark.parametrize(
        "nombre",
        [
            '"EPI_900006037_HUS600001.PDF"',
            "EPI-900006037-HUS600001.PDF",
            "«EPI_900006037_HUS600001.PDF»",
            "EPI_900006037_HUS600001",
        ],
    )
    def test_la_cita_correcta_con_comillas_o_guiones_se_queda(self, nombre):
        """2a y 2b: es la del motor, escrita con comillas o con guiones."""
        frase = LA_BUENA.replace("EPI_900006037_HUS600001.PDF", nombre)
        escrito = "ESE HUS NO ACEPTA LA GLOSA. CONFORME A LA LEY 1438 DE 2011, " + frase
        texto, notas = us.con_las_citas(escrito + " SE SOLICITA LEVANTAR.", _u_epi())
        assert texto == escrito + " SE SOLICITA LEVANTAR."
        assert not any("Quité" in n or "Cambié" in n for n in notas)

    def test_el_archivo_comparable(self):
        base = us._archivo_comparable("EPI_900006037_HUS600001.pdf")
        for otro in (
            '"EPI_900006037_HUS600001.PDF"',
            "EPI-900006037-HUS600001.PDF",
            "epi 900006037 hus600001",
            "'EPI_900006037_HUS600001.pdf'",
        ):
            assert us._archivo_comparable(otro) == base, otro


# ── 2. Se juzga por el archivo, no por la forma ─────────────────────────────


class TestPorElArchivo:
    @pytest.mark.parametrize(
        "frase",
        [
            "LA EPICRISIS OBRA EN EL ARCHIVO SOPORTES.PDF, PÁGINAS 3 Y 4, DE LOS SOPORTES "
            "RADICADOS CON LA FACTURA.",
            "LA EPICRISIS OBRA EN EL ARCHIVO SOPORTES.PDF, PÁGINA N.° 3, DE LOS SOPORTES "
            "RADICADOS CON LA FACTURA.",
            "LA EPICRISIS OBRA EN EL ARCHIVO SOPORTES.PDF, PÁGINA 3.",
            "LA EPICRISIS OBRA EN EL FOLIO 3 DEL ARCHIVO SOPORTES.PDF, RADICADO CON LA FACTURA.",
        ],
    )
    def test_las_cuatro_formas_con_el_pdf_del_mas(self, frase):
        escrito = "ESE HUS NO ACEPTA LA GLOSA. CONFORME A LA LEY 1438 DE 2011, " + frase
        texto, notas = us.con_las_citas(escrito + " SE SOLICITA LEVANTAR LA GLOSA.", _u_epi())
        assert "SOPORTES.PDF" not in texto.upper()
        assert "CONFORME A LA LEY 1438 DE 2011, " + LA_BUENA in texto
        assert texto.count("LA EPICRISIS OBRA EN") == 1
        assert "SE SOLICITA LEVANTAR LA GLOSA." in texto

    def test_sin_hallazgo_se_quita_solo_el_tramo(self):
        """El motor no halló la epicrisis: el tramo se quita, lo de antes se queda."""
        u = _ubicar(SO_EPI, "SO0101", _leidos((HEV, _pdf([ENC + "\nEVOLUCION\nESTABLE"]))))
        escrito = (
            "ESE HUS NO ACEPTA LA GLOSA. DE CONFORMIDAD CON EL ARTÍCULO 2.5.3.4.2.4 DEL DECRETO "
            "780 DE 2016, LA EPICRISIS OBRA EN EL FOLIO 3 DEL ARCHIVO SOPORTES.PDF. SE SOLICITA "
            "LEVANTAR LA GLOSA."
        )
        texto, notas = us.con_las_citas(escrito, u)
        assert "ARTÍCULO 2.5.3.4.2.4 DEL DECRETO 780 DE 2016" in texto
        assert "SOPORTES.PDF" not in texto.upper()
        assert "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA EPICRISIS." in texto
        assert any(n.startswith("Quité") and "SOPORTES.PDF" in n.upper() for n in notas)

    def test_otra_mencion_de_un_archivo_que_no_esta_en_y_va_a_revise(self):
        escrito = (
            "ESE HUS NO ACEPTA LA GLOSA. TAL COMO CONSTA EN EL ARCHIVO SOPORTES.PDF, PÁGINA 3, EL "
            "PACIENTE EGRESÓ EN BUENAS CONDICIONES. " + LA_BUENA
        )
        texto, notas = us.con_las_citas(escrito, _u_epi())
        assert texto == escrito
        assert any("SOPORTES.PDF" in n.upper() and "antes de radicar" in n for n in notas)

    def test_otra_mencion_de_un_archivo_de_y_no_estorba(self):
        escrito = (
            "ESE HUS NO ACEPTA LA GLOSA. TAL COMO CONSTA EN EL ARCHIVO "
            "EPI_900006037_HUS600001.PDF, PÁGINA 1, EL PACIENTE EGRESÓ. " + LA_BUENA
        )
        texto, notas = us.con_las_citas(escrito, _u_epi())
        assert texto == escrito
        assert not any("no está entre los PDF radicados" in n for n in notas)


# ── 3. El «NO RADICAR» mira el documento, no solo el archivo y la página ───


def _u_hev_titulado() -> dict:
    hev = _pdf(
        [
            ENC + "\nNOTA DE INGRESO\nDOLOR ABDOMINAL",
            ENC + "\nEVOLUCION MEDICA\nESTABLE",
            ENC + "\nEVOLUCION MEDICA\nESTABLE",
            ENC + "\nEPICRISIS\nRESUMEN DEL EGRESO DEL PACIENTE",
        ]
    )
    return _ubicar(SO_EPI, "SO0101", _leidos((HEV, hev))), hev


OTRA_COSA = (
    "TAL COMO CONSTA EN EL ARCHIVO HEV_900006037_HUS600001.PDF, PÁGINA 4, EL PACIENTE EGRESÓ "
    "EN BUENAS CONDICIONES."
)
LA_DEL_HEV = (
    "LA EPICRISIS OBRA EN EL ARCHIVO HEV_900006037_HUS600001.PDF, PÁGINA 4, DE LOS SOPORTES "
    "RADICADOS CON LA FACTURA."
)


class TestElNoRadicarMiraElDocumento:
    def test_nombrar_la_hoja_para_otra_cosa_no_es_nombrar_la_epicrisis(self):
        u, _ = _u_hev_titulado()
        cita = us.cita_de(u, "LA EPICRISIS")
        assert not us._ya_lo_nombra(us._comparable("ESE HUS. " + OTRA_COSA), cita)
        assert us._ya_lo_nombra(us._comparable("ESE HUS. " + LA_DEL_HEV), cita)
        texto, _ = us.con_las_citas("ESE HUS NO ACEPTA. " + OTRA_COSA, u)
        assert LA_DEL_HEV in texto

    def test_lo_que_suple_exige_que_el_escrito_final_lo_diga(self):
        u, _ = _u_hev_titulado()
        assert set(us.lo_que_suple(u)) == {"epicrisis"}
        assert us.lo_que_suple(u, escrito="ESE HUS NO ACEPTA. " + OTRA_COSA) == {}
        html = "<p>ESE HUS NO ACEPTA.<br/>" + LA_DEL_HEV.lower() + "</p>"
        assert set(us.lo_que_suple(u, escrito=html)) == {"epicrisis"}

    async def test_f4_en_el_motor(self, monkeypatch, tmp_path):
        _, hev = _u_hev_titulado()
        _con_indice(monkeypatch, tmp_path, {FACTURA: [(HEV, "HEV", "historia_clinica", hev)]})
        respuesta = CONTESTA.replace("SE SOLICITA", OTRA_COSA + " SE SOLICITA")
        r = await _motor(monkeypatch, respuesta=respuesta).analizar(
            _glosa(texto=SO_EPI, factura=FACTURA), contexto_pdf="", contratos_db={}
        )
        d = _plano(r.dictamen).upper()
        tiene = LA_DEL_HEV in d
        assert tiene != ("NO RADICAR TODAVÍA" in d), "sin la oración, el NO RADICAR se queda"
        assert tiene

    async def test_si_la_oracion_no_llega_al_escrito_final_el_no_radicar_se_queda(
        self, monkeypatch, tmp_path
    ):
        """Una red de más adelante se lleva la oración: el escrito final ya no dice
        que la epicrisis obra ahí, y el «NO RADICAR» no se quita."""
        from app.services import glosa_service as gs

        _, hev = _u_hev_titulado()
        _con_indice(monkeypatch, tmp_path, {FACTURA: [(HEV, "HEV", "historia_clinica", hev)]})
        original = gs._normalizar_mayusculas_sostenidas

        def sin_la_oracion(texto, *a, **k):
            texto = str(texto).replace(LA_DEL_HEV, "").replace(LA_DEL_HEV.lower(), "")
            return original(texto, *a, **k)

        monkeypatch.setattr(gs, "_normalizar_mayusculas_sostenidas", sin_la_oracion)
        r = await _motor(monkeypatch, respuesta=CONTESTA).analizar(
            _glosa(texto=SO_EPI, factura=FACTURA), contexto_pdf="", contratos_db={}
        )
        d = _plano(r.dictamen).upper()
        assert LA_DEL_HEV not in d
        assert "NO RADICAR TODAVÍA" in d


# ── 4. El freno lee el escrito sin lo que de verdad puso el motor ──────────

OTRO_TEMA = (
    "ESE HUS NO ACEPTA LA GLOSA SO0101. LA TARIFA FACTURADA CORRESPONDE AL CONTRATO VIGENTE "
    "ENTRE LAS PARTES Y AL MANUAL TARIFARIO PACTADO, Y EL VALOR COBRADO NO SUPERA LO CONVENIDO. "
    "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)


async def _f5(monkeypatch, tmp_path, respuesta):
    epi = _pdf([ENC + "\nEPICRISIS\nRESUMEN DEL EGRESO"])
    _con_indice(monkeypatch, tmp_path, {FACTURA: [(EPI, "EPI", "epicrisis", epi)]})
    return await _motor(monkeypatch, respuesta=respuesta).analizar(
        _glosa(texto=SO_EPI, factura=FACTURA), contexto_pdf="", contratos_db={}
    )


class TestElFrenoNoSeCalla:
    async def test_f5a_otro_tema(self, monkeypatch, tmp_path):
        r = await _f5(monkeypatch, tmp_path, OTRO_TEMA)
        assert "NO HABLA DE LO QUE LA ENTIDAD PIDI" in _plano(r.dictamen).upper()

    async def test_f5b_otro_tema_con_una_frase_mal_atribuida(self, monkeypatch, tmp_path):
        respuesta = OTRO_TEMA.replace(
            "SE SOLICITA",
            "LA HISTORIA CLÍNICA OBRA EN EL ARCHIVO EPI_900006037_HUS600001.PDF, PÁGINA 1, DE "
            "LOS SOPORTES RADICADOS CON LA FACTURA. SE SOLICITA",
        )
        r = await _f5(monkeypatch, tmp_path, respuesta)
        d = _plano(r.dictamen).upper()
        assert "LA HISTORIA CLÍNICA OBRA EN" not in d
        assert "NO HABLA DE LO QUE LA ENTIDAD PIDI" in d

    def test_lo_puesto_se_mide_sobre_el_texto_limpio(self):
        u = _u_epi()
        escrito = (
            "ESE HUS NO ACEPTA LA GLOSA. LA HISTORIA CLÍNICA OBRA EN EL ARCHIVO "
            "EPI_900006037_HUS600001.PDF, PÁGINA 1, DE LOS SOPORTES RADICADOS CON LA FACTURA. "
            "SE SOLICITA LEVANTAR LA GLOSA."
        )
        texto, _, puesto = us.poner_las_citas(escrito, u)
        assert puesto == [LA_BUENA]
        assert us.sin_el_parrafo(texto, puesto).count("EPICRISIS") == 0
