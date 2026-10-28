"""Un título no es una mención partida en renglones (MP-13, segunda revisión).

La segunda revisión en contra del 28-10-2026 encontró que la regla «el término
abre un renglón» dejaba pasar menciones, y que el escrito decía que el documento
OBRA donde no está:

- una nota de egreso escrita como párrafo («… SE ENTREGA EPICRISIS, FORMULA
  MEDICA …») el PDF la parte por el ancho de la caja, y en 32 de 225 anchos y
  letras «EPICRISIS» quedaba al comienzo de un renglón. El escrito decía «LA
  EPICRISIS OBRA EN EL ARCHIVO HEV_…, PÁGINA 3» y se quitaba el «⛔ NO RADICAR»;
- un campo «EPICRISIS: PENDIENTE POR REALIZAR», «CONSENTIMIENTO INFORMADO: NO
  FIRMADO» o «MIPRES: PENDIENTE DE DILIGENCIAR» se citaba como el documento, y en
  el MIPRES la red del Caso N pedía además levantar la glosa;
- y al revés, títulos de verdad se bloqueaban: partidos en dos renglones,
  «HISTORIA CLINICA - EPICRISIS» o «1. EPICRISIS».

Ahora la pantalla lee la estructura de la página (bloques, renglones, tamaño de
letra y negrilla de PyMuPDF): un renglón que sigue el párrafo del anterior se le
junta, y solo es título un renglón que sea el término, o el término con un
calificativo corto, sin «:», sin coma y sin verbo. El bot del Dispensario no usa
esta regla y sigue igual.

Y el MIPRES hallado fuera de un archivo propio (el índice no tiene uno para el
MIPRES) va «para revisar», como la epicrisis del HEV: el párrafo del Caso N no
pide levantar la glosa con base en una página que nadie miró.

Los PDF se arman de verdad con PyMuPDF; los pacientes y los textos son inventados.
"""

from __future__ import annotations

import pymupdf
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
ENC = ["E.S.E. HOSPITAL UNIVERSITARIO DE SANTANDER", "HISTORIA CLINICA", "PACIENTE: XXXX"]
HEV = "HEV_900006037_HUS600001.pdf"
EPI = "EPI_900006037_HUS600001.pdf"
OPF = "OPF_900006037_HUS600001.pdf"
DQX = "DQX_900006037_HUS600001.pdf"
SO_EPI = f"SO0101 | {FACTURA} | NUEVA EPS. NO SE ADJUNTA LA EPICRISIS. VALOR OBJETADO $500.000."
CONTESTA = (
    "ESE HUS NO ACEPTA LA GLOSA SO0101. LA ENTIDAD OBJETA QUE NO SE ADJUNTA LA EPICRISIS; "
    "EL HOSPITAL NO COMPARTE ESA OBJECIÓN, PORQUE LA EPICRISIS DE LA ESTANCIA FUE RADICADA "
    "CON LA FACTURA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
NOTA_EGRESO = (
    "PACIENTE EN ACEPTABLES CONDICIONES GENERALES, AFEBRIL, HIDRATADO, TOLERANDO LA VIA ORAL, "
    "SIN SIGNOS DE DIFICULTAD RESPIRATORIA. SE DA EGRESO HOSPITALARIO CON RECOMENDACIONES Y "
    "SIGNOS DE ALARMA. SE ENTREGA EPICRISIS, FORMULA MEDICA Y ORDENES DE CONTROL POR CONSULTA "
    "EXTERNA DE CIRUGIA GENERAL EN 8 DIAS."
)
# Las tres notas de la sonda de la revisión (sonda_tasa.py).
NOTAS = [
    "PACIENTE EN ACEPTABLES CONDICIONES GENERALES, AFEBRIL, HIDRATADO, TOLERANDO LA VIA ORAL, "
    "SIN SIGNOS DE DIFICULTAD RESPIRATORIA. SE DA EGRESO HOSPITALARIO CON RECOMENDACIONES Y "
    "SIGNOS DE ALARMA. SE ENTREGA EPICRISIS, FORMULA MEDICA Y ORDENES DE CONTROL POR CONSULTA "
    "EXTERNA.",
    "SE REVISA PACIENTE CON FAMILIAR, SE EXPLICA ESTADO ACTUAL Y PLAN DE MANEJO, SE DEJA "
    "PENDIENTE EPICRISIS PARA MAÑANA POR CIERRE DEL SISTEMA, CONTINUA IGUAL MANEJO.",
    "NOTA DE ENFERMERIA: SE ENTREGA AL PACIENTE Y AL FAMILIAR LA EPICRISIS Y LA FORMULA DE "
    "MEDICAMENTOS, SE RETIRA ACCESO VENOSO PERIFERICO SIN COMPLICACIONES, SALE POR SUS "
    "PROPIOS MEDIOS.",
]


def _hoja_con_parrafo(doc, titulo: str, parrafo: str, ancho: float, tam: float = 9) -> None:
    """Una hoja como las del HUS: el encabezado, el título de la nota y la nota como
    un párrafo que el PDF parte en renglones por el ancho de la caja."""
    p = doc.new_page()
    y = 60
    for r in ENC + [titulo]:
        p.insert_text((72, y), r, fontsize=tam)
        y += 14
    assert p.insert_textbox(pymupdf.Rect(72, y, 72 + ancho, y + 400), parrafo, fontsize=tam) >= 0


def _parrafo(titulo: str, parrafo: str, ancho: float, tam: float = 9) -> bytes:
    doc = pymupdf.open()
    _hoja_con_parrafo(doc, titulo, parrafo, ancho, tam)
    datos = doc.tobytes()
    doc.close()
    return datos


def _renglones(renglones: list[tuple[float, float, str]], tam: float = 9, **k) -> bytes:
    """Una hoja con cada texto donde se dice (x, y), como la arma un formulario."""
    doc = pymupdf.open()
    p = doc.new_page()
    for x, y, t in renglones:
        p.insert_text((x, y), t, fontsize=tam, **k)
    datos = doc.tobytes()
    doc.close()
    return datos


def _leidos(*archivos: tuple[str, bytes]) -> list[tuple[str, list[str]]]:
    return [(nombre, list(us.paginas_con_renglones(datos))) for nombre, datos in archivos]


def _cita(u: dict, documento: str) -> dict:
    return next(c for c in u["citas"] if c["documento"] == documento)


# ── 1. Una mención partida en renglones no es un título ────────────────────


class TestElParrafoPartido:
    @pytest.mark.parametrize("ancho", range(300, 481, 5))
    def test_la_nota_de_egreso_en_cualquier_ancho(self, ancho):
        """La sonda de la revisión: con la regla vieja salía en 5 de estos 37 anchos
        (300, 305, 385, 390 y 395 puntos)."""
        datos = _parrafo("EVOLUCION MEDICA", NOTA_EGRESO, ancho)
        u = _ubicar(SO_EPI, "SO0101", _leidos((HEV, datos)))
        assert not _cita(u, "LA EPICRISIS")["hallado"]

    def test_ninguna_de_las_225_combinaciones(self):
        """La otra sonda: tres notas, tres tamaños de letra, 25 anchos. Con la regla
        vieja la mención abría un renglón en 32 de 225 (un 14 %)."""
        pasan = []
        for k, nota in enumerate(NOTAS):
            for tam in (7, 8, 9):
                for ancho in range(300, 541, 10):
                    doc = pymupdf.open()
                    p = doc.new_page()
                    p.insert_text((72, 60), "HISTORIA CLINICA", fontsize=tam)
                    p.insert_textbox(pymupdf.Rect(72, 80, 72 + ancho, 600), nota, fontsize=tam)
                    planas = us.paginas_con_renglones(doc.tobytes())
                    doc.close()
                    if us.primera_pagina(planas, ("EPICRISIS",), como_titulo=True):
                        pasan.append((k, tam, ancho))
        assert pasan == []

    def test_el_parrafo_queda_en_un_solo_renglon(self):
        """Lo que lee la pantalla: el párrafo partido vuelve a ser uno; el
        encabezado y el título de la nota siguen cada uno en su renglón."""
        renglones = us.paginas_con_renglones(_parrafo("EVOLUCION MEDICA", NOTA_EGRESO, 300))[0]
        assert renglones.split("\n") == ENC + ["EVOLUCION MEDICA", NOTA_EGRESO.replace("Ñ", "N")]

    def test_sin_los_saltos_es_el_mismo_texto_de_siempre(self):
        """Sin los saltos de renglón, la página es la misma que lee el bot."""
        for datos in (
            _parrafo("EVOLUCION MEDICA", NOTA_EGRESO, 300),
            _pdf(["\n".join(ENC) + "\nEPICRISIS\nRESUMEN DEL EGRESO"]),
            _renglones([(72, 60, ENC[0]), (250, 74, "DESCRIPCION"), (250, 88, "QUIRURGICA")]),
        ):
            con = us.paginas_con_renglones(datos)
            assert [p.replace("\n", " ") for p in con] == us.paginas_planas(datos)

    def test_una_lista_que_sigue_a_un_verbo_no_es_un_titulo(self):
        """«SE ENTREGA» y debajo «EPICRISIS», con salto a mano: la frase sigue."""
        for tam in (9, 11):  # en bloques aparte (9) y en el mismo bloque (11)
            datos = _renglones(
                [(72, 60, ENC[0]), (72, 74, "SE ENTREGA"), (72, 88, "EPICRISIS"), (72, 102, "FIN")],
                tam=tam,
            )
            u = _ubicar(SO_EPI, "SO0101", _leidos((HEV, datos)))
            assert not _cita(u, "LA EPICRISIS")["hallado"], tam


class TestUnCampoNoEsUnTitulo:
    @pytest.mark.parametrize(
        "glosa,documento,archivo,renglon",
        [
            (SO_EPI, "LA EPICRISIS", HEV, "EPICRISIS: PENDIENTE POR REALIZAR"),
            (SO_EPI, "LA EPICRISIS", HEV, "EPICRISIS PENDIENTE"),
            (
                "SO3401 NO ANEXA CONSENTIMIENTO INFORMADO",
                "EL CONSENTIMIENTO INFORMADO",
                HEV,
                "CONSENTIMIENTO INFORMADO: NO FIRMADO, FAMILIAR AUSENTE",
            ),
            (
                "FA0102 MEDICAMENTO NO PBS SIN FORMATO MIPRES",
                "EL FORMATO MIPRES",
                OPF,
                "MIPRES: PENDIENTE DE DILIGENCIAR",
            ),
            (
                "FA0102 MEDICAMENTO NO PBS SIN FORMATO MIPRES",
                "EL FORMATO MIPRES",
                OPF,
                "MIPRES No. 20261001123456789",
            ),
            (SO_EPI, "LA EPICRISIS", HEV, "EPICRISIS Y FORMULA MEDICA"),
        ],
    )
    def test_el_campo_no_se_cita(self, glosa, documento, archivo, renglon):
        datos = _renglones(
            [(72, 60, ENC[0]), (72, 74, ENC[1]), (72, 88, "LISTA DE CHEQUEO"), (72, 102, renglon)]
        )
        u = _ubicar(glosa, glosa[:6], _leidos((archivo, datos)))
        assert not _cita(u, documento)["hallado"], renglon


# ── 2. Los títulos de verdad sí cuentan ─────────────────────────────────────


class TestLosTitulosDeVerdad:
    @pytest.mark.parametrize(
        "documento,glosa,renglones",
        [
            (
                "LA DESCRIPCIÓN QUIRÚRGICA",
                "SO0101 NO APORTA LA DESCRIPCION QUIRURGICA",
                [
                    (72, 60, ENC[0]),
                    (250, 74, "DESCRIPCION"),
                    (250, 88, "QUIRURGICA"),
                    (72, 102, "CIRUJANO: X"),
                ],
            ),
            (
                "EL CONSENTIMIENTO INFORMADO",
                "SO3401 NO ANEXA CONSENTIMIENTO INFORMADO",
                [
                    (72, 60, ENC[0]),
                    (200, 74, "CONSENTIMIENTO"),
                    (200, 88, "INFORMADO PARA PROCEDIMIENTO QUIRURGICO"),
                ],
            ),
            (
                "LA EPICRISIS",
                SO_EPI,
                [(72, 60, ENC[0]), (72, 74, "HISTORIA CLINICA - EPICRISIS"), (72, 88, "RESUMEN")],
            ),
            ("LA EPICRISIS", SO_EPI, [(72, 60, ENC[0]), (72, 74, "1. EPICRISIS")]),
            ("LA EPICRISIS", SO_EPI, [(72, 60, ENC[0]), (72, 74, "EPICRISIS DE EGRESO")]),
            ("LA EPICRISIS", SO_EPI, [(72, 60, ENC[0]), (72, 74, "Epicrísis")]),
            (
                "LA EPICRISIS",
                SO_EPI,
                [(72, 60, ENC[0]), (420, 60, "EPICRISIS"), (72, 80, "RESUMEN")],
            ),
        ],
    )
    def test_se_halla(self, documento, glosa, renglones):
        for tam in (9, 11):
            archivo = EPI if documento == "LA EPICRISIS" else HEV
            u = _ubicar(glosa, glosa[:6], _leidos((archivo, _renglones(renglones, tam=tam))))
            assert _cita(u, documento)["hallado"], (renglones, tam)

    def test_el_titulo_en_negrilla_despues_de_una_frase_sin_punto(self):
        """El título se ve distinto (negrilla, letra más grande): no sigue la frase."""
        doc = pymupdf.open()
        p = doc.new_page()
        p.insert_text((72, 60), "SE DA SALIDA AL PACIENTE", fontsize=11)
        p.insert_text((72, 74), "EPICRISIS", fontsize=14, fontname="hebo")
        p.insert_text((72, 90), "RESUMEN DEL EGRESO", fontsize=11)
        datos = doc.tobytes()
        doc.close()
        u = _ubicar(SO_EPI, "SO0101", _leidos((EPI, datos)))
        assert _cita(u, "LA EPICRISIS")["hallado"]

    def test_el_titulo_de_los_formularios_de_prueba(self):
        """El encabezado del HUS y el título en el mismo bloque, como arman las
        demás pruebas: «PACIENTE: XXXX» es un campo completo, el título no lo sigue."""
        u = _ubicar(
            SO_EPI, "SO0101", _leidos((EPI, _pdf(["\n".join(ENC) + "\nEPICRISIS\nRESUMEN"])))
        )
        assert (_cita(u, "LA EPICRISIS")["hallado"], _cita(u, "LA EPICRISIS")["pagina"]) == (
            True,
            1,
        )

    def test_el_bot_no_usa_esta_regla(self):
        """El bot busca en `paginas_planas`, sin renglones, como siempre: allá
        cuenta la mención (sus pruebas lo fijan con PDF reales del lote)."""
        datos = _parrafo("EVOLUCION MEDICA", NOTA_EGRESO, 300)
        h = us.ubicar_en_los_pdf(("LA ORDEN MÉDICA",), [(HEV, us.paginas_planas(datos))])
        assert h["LA ORDEN MÉDICA"]["pagina"] == 1


# ── 3. El motor entero, con la IA simulada ─────────────────────────────────


def _hev_evolucion_impresa(ancho: float = 300) -> bytes:
    """Un HEV de 3 hojas; la nota de egreso, impresa como párrafo, en la 3."""
    doc = pymupdf.open()
    _hoja_con_parrafo(doc, "NOTA DE INGRESO", "PACIENTE CON DOLOR ABDOMINAL DE 3 DIAS.", ancho)
    _hoja_con_parrafo(doc, "EVOLUCION MEDICA", "PACIENTE ESTABLE, CONTINUA MANEJO.", ancho)
    _hoja_con_parrafo(doc, "EVOLUCION MEDICA", NOTA_EGRESO, ancho)
    datos = doc.tobytes()
    doc.close()
    return datos


class TestElMotor:
    async def test_f1_la_mencion_partida_no_quita_el_no_radicar(self, monkeypatch, tmp_path):
        _con_indice(
            monkeypatch,
            tmp_path,
            {FACTURA: [(HEV, "HEV", "historia_clinica", _hev_evolucion_impresa())]},
        )
        r = await _motor(monkeypatch, respuesta=CONTESTA).analizar(
            _glosa(texto=SO_EPI, factura=FACTURA), contexto_pdf="", contratos_db={}
        )
        d = _plano(r.dictamen).upper()
        assert "OBRA EN EL ARCHIVO HEV_" not in d
        assert "NO RADICAR TODAVÍA" in d
        assert "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA EPICRISIS" in d

    async def test_f2_el_consentimiento_no_firmado_se_ofrece(self, monkeypatch, tmp_path):
        hev = _pdf(
            [
                "\n".join(ENC)
                + "\nNOTA PREQUIRURGICA\nCONSENTIMIENTO INFORMADO: NO FIRMADO, FAMILIAR AUSENTE"
            ]
        )
        _con_indice(monkeypatch, tmp_path, {FACTURA: [(HEV, "HEV", "historia_clinica", hev)]})
        texto = (
            f"SO3401 | {FACTURA} | NUEVA EPS. NO ANEXA CONSENTIMIENTO INFORMADO. VALOR $800.000."
        )
        r = await _motor(monkeypatch).analizar(
            _glosa(texto=texto, factura=FACTURA), contexto_pdf="", contratos_db={}
        )
        d = _plano(r.dictamen).upper()
        assert "EL CONSENTIMIENTO INFORMADO OBRA EN EL ARCHIVO" not in d
        assert "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD EL CONSENTIMIENTO INFORMADO" in d
        assert not any(c.startswith("Nombré") for c in r.correcciones or [])


# ── 4. El MIPRES hallado fuera de un archivo propio va para revisar ────────

FA_MIPRES = (
    f"FA0102 | {FACTURA} | NUEVA EPS. MEDICAMENTO NO PBS RITUXIMAB SIN FORMATO MIPRES. "
    "VALOR OBJETADO $4.000.000."
)
EVADE = (
    "ESE HUS NO ACEPTA LA GLOSA FA0102. NO EXISTE EVIDENCIA SUFICIENTE EN LOS SOPORTES LEÍDOS "
    "PARA AFIRMAR MÁS. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)


def _parrafo_mipres(d: str) -> str:
    """El párrafo del Caso N, hasta donde acaba su bloque en el dictamen."""
    i = d.find("EN CUANTO A LA OBJECIÓN POR EL FORMATO MIPRES")
    assert i >= 0, d
    fin = d.find("</", i)
    return d[i : fin if fin > i else i + 600]


class TestElMipres:
    async def test_f3_el_mipres_pendiente_no_se_cita(self, monkeypatch, tmp_path):
        opf = _pdf(
            [
                ENC[0]
                + "\nFORMULA MEDICA\nRITUXIMAB 500 MG IV DOSIS UNICA\nMIPRES: PENDIENTE DE DILIGENCIAR"
            ]
        )
        _con_indice(monkeypatch, tmp_path, {FACTURA: [(OPF, "OPF", "otros_procedimientos", opf)]})
        r = await _motor(monkeypatch, respuesta=EVADE).analizar(
            _glosa(texto=FA_MIPRES, factura=FACTURA), contexto_pdf="", contratos_db={}
        )
        d = _plano(r.dictamen).upper()
        assert "EL FORMATO MIPRES OBRA EN EL ARCHIVO" not in d
        assert "SE SOLICITA LEVANTAR LA GLOSA" not in _parrafo_mipres(d)
        assert d.count("PONE A DISPOSICIÓN DE LA ENTIDAD EL FORMATO MIPRES") == 1

    def test_la_cita_del_mipres_fuera_de_su_archivo_va_para_revisar(self):
        opf = _pdf([ENC[0] + "\nORDENES MEDICAS\nRITUXIMAB", ENC[0] + "\nMIPRES\nNO PBS RITUXIMAB"])
        u = _ubicar(FA_MIPRES, "FA0102", _leidos((OPF, opf)))
        c = _cita(u, "EL FORMATO MIPRES")
        assert (c["hallado"], c["archivo"], c["pagina"], c["para_revisar"]) == (True, OPF, 2, True)
        assert us.lo_que_suple(u) == {}  # no suple ningún soporte de la causal
        _, notas = us.con_las_citas(EVADE, u)
        assert not any(n.startswith("Nombré") for n in notas)
        revise = [n for n in notas if "OPF_900006037_HUS600001.pdf, página 2" in n]
        assert len(revise) == 1
        assert "historia clínica" not in revise[0]
        assert "no pide levantar la glosa" in revise[0]

    async def test_el_parrafo_no_pide_levantar_con_esa_pagina(self, monkeypatch, tmp_path):
        opf = _pdf([ENC[0] + "\nORDENES MEDICAS\nRITUXIMAB", ENC[0] + "\nMIPRES\nNO PBS RITUXIMAB"])
        _con_indice(monkeypatch, tmp_path, {FACTURA: [(OPF, "OPF", "otros_procedimientos", opf)]})
        r = await _motor(monkeypatch, respuesta=EVADE).analizar(
            _glosa(texto=FA_MIPRES, factura=FACTURA), contexto_pdf="", contratos_db={}
        )
        d = _plano(r.dictamen).upper()
        parrafo = _parrafo_mipres(d)
        assert (
            "EL FORMATO MIPRES OBRA EN EL ARCHIVO OPF_900006037_HUS600001.PDF, PÁGINA 2" in parrafo
        )
        assert "LEVANTAR LA GLOSA" not in parrafo
        assert "APORTARÁ" not in d
        assert r.soportes_citados.citas[0].para_revisar
        assert any("no pide levantar la glosa" in c for c in r.correcciones or [])

    def test_la_red_sin_para_revisar_queda_igual(self):
        from app.services import reglas_casos_fno as R

        oracion = "EL FORMATO MIPRES OBRA EN EL ARCHIVO X.PDF, PÁGINA 1, DE LOS SOPORTES RADICADOS CON LA FACTURA."
        assert R.parrafo_mipres(False, oracion=oracion, hallado=True).endswith(
            "POR LO ANTERIOR, SE SOLICITA LEVANTAR LA GLOSA."
        )
        revisar = R.parrafo_mipres(False, oracion=oracion, hallado=True, para_revisar=True)
        assert oracion in revisar and "LEVANTAR" not in revisar
