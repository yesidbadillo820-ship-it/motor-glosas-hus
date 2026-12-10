"""Preguntarle a los PDF de los soportes (P-80, MP-09, 19-10-2026).

Yesid: «le subo un pdf y le pregunto en donde dice que se le realiza el
procediendo y debe decir la fecha el medico y todo».

Lo que estas pruebas fijan:
  · Se lee el PDF ENTERO, página por página. El lector de siempre
    (`PdfService.extraer`) se salta el medio de un PDF de más de 4 páginas,
    justo donde suele estar la nota operatoria.
  · Python escoge las páginas que nombran lo preguntado, y sus vecinas.
  · Python comprueba cada hallazgo contra la página que nombra la IA: la cita
    inventada no se da por comprobada; la fecha y el médico que no están en
    esa página quedan vacíos. Lo que no aparece no se inventa.
  · Ante un 429 pasa al siguiente modelo; una respuesta vacía o rota da un
    aviso, no revienta. Al gestor nunca se le nombra el proveedor.
  · El registro del servidor solo lleva conteos: ni la pregunta ni el texto.

Y lo que fijó la revisión del 19-10 (cada clase nombra su hallazgo): la
respuesta nunca dice algo que el PDF no dice, y nunca dice «No aparece»
cuando no se leyó todo lo que podía tenerlo. Ante la duda, «para revisar» o
«incompleto».
"""

from __future__ import annotations

import asyncio
import json
import logging
import threading
import time
from io import BytesIO

import httpx
import pytest

from app.services import consulta_soportes as cs

PREGUNTA_DE_YESID = (
    "en donde dice que se le realiza el procediendo y debe decir la fecha el medico y todo"
)
PAGINA_QX = [
    "DESCRIPCION QUIRURGICA",
    "Fecha: 12/07/2026  Hora: 08:40",
    "Cirujano: DR. JUAN CARLOS PEREZ GOMEZ  Registro medico 12345",
    "Se realiza colecistectomia laparoscopica sin complicaciones.",
    "Sangrado escaso. Se deja dren subhepatico.",
    "Folio 59",
]
CITA_REAL = "Se realiza colecistectomía laparoscópica sin complicaciones"
# Lo que dice la página (sin tildes): eso es lo que se muestra.
CITA_EN_LA_PAGINA = "Se realiza colecistectomia laparoscopica sin complicaciones"
RELLENO = [
    f"Nota de enfermeria: control de signos vitales renglon {i}, sin novedades en el turno"
    for i in range(45)
]


def _pdf(paginas: list[list[str] | None]) -> bytes:
    """Un PDF de prueba. `None` es una página sin texto (como una escaneada)."""
    try:
        from reportlab.pdfgen import canvas
    except ImportError:  # pragma: no cover
        pytest.skip("reportlab no instalado")
    buf = BytesIO()
    c = canvas.Canvas(buf)
    for lineas in paginas:
        if lineas is None:
            c.rect(60, 300, 400, 300)  # un dibujo, sin una sola letra
        else:
            y = 800
            for linea in lineas:
                c.drawString(40, y, linea)
                y -= 15
        c.showPage()
    c.save()
    return buf.getvalue()


def _pagina_escaneada(pdf, encabezado: str) -> None:
    """Una página como la del escáner del hospital: una imagen que la tapa
    casi toda y, encima, un encabezado impreso en texto."""
    import pymupdf

    p = pdf.new_page()
    imagen = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 60, 80), 0)
    imagen.clear_with(230)
    p.insert_image(pymupdf.Rect(0, 40, p.rect.width, p.rect.height), pixmap=imagen)
    p.insert_text((30, 25), encabezado, fontsize=9)


ENCABEZADO_HUS = "E.S.E. HOSPITAL UNIVERSITARIO DE SANTANDER - HISTORIA CLINICA"


def _historia_de_10_paginas() -> bytes:
    """10 páginas; la descripción quirúrgica en la 6, en medio."""
    paginas: list[list[str] | None] = [RELLENO[:] for _ in range(10)]
    paginas[5] = PAGINA_QX
    return _pdf(paginas)


KARDEX = [
    f"Fecha 0{(i % 9) + 1}/05/2026 hora 08:{i:02d} ranitidina 50 mg IV aplicado por jefe"
    for i in range(50)
]


def _kardex(n: int, especiales: dict[int, list[str]] | None = None) -> bytes:
    """Una hoja de administración de medicamentos de `n` páginas densas
    (~3.300 letras cada una): todas dicen «Fecha», «hora» y «aplicado».
    `especiales` cambia el texto entero de alguna página."""
    paginas: list[list[str] | None] = [KARDEX[:] for _ in range(n)]
    for k, lineas in (especiales or {}).items():
        paginas[k - 1] = lineas
    return _pdf(paginas)


def _hallazgo(**k) -> dict:
    base = {
        "archivo": "HEV_HUS538275.pdf",
        "pagina": 6,
        "fecha": "12/07/2026",
        "medico": "DR. JUAN CARLOS PEREZ GOMEZ",
        "cita": CITA_REAL,
    }
    base.update(k)
    return base


def _contenido(hallazgos, encontrado: bool = True) -> str:
    return json.dumps(
        {"encontrado": encontrado, "respuesta": "frase de la IA", "hallazgos": hallazgos}
    )


@pytest.fixture
def ia(monkeypatch):
    """Groq simulado. `ia.respuestas` es la cola de lo que contesta: un texto
    (contenido 200), un número (código HTTP) o una excepción."""
    monkeypatch.setenv("GROQ_API_KEY", "gsk-prueba")
    from app.services import modelos_groq

    monkeypatch.setattr(
        modelos_groq, "cadena", lambda configurados: ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]
    )

    class _IA:
        respuestas: list = []
        llamadas: list = []

    estado = _IA()
    estado.respuestas = []
    estado.llamadas = []

    async def _post(self, url, **k):
        estado.llamadas.append(k["json"])
        r = estado.respuestas.pop(0) if estado.respuestas else ""
        if isinstance(r, Exception):
            raise r
        if isinstance(r, int):
            return httpx.Response(r, json={"error": "x"}, request=httpx.Request("POST", url))
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": r}}]},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", _post)
    return estado


@pytest.fixture
def ia_que_lee(monkeypatch):
    """Groq simulado que contesta con lo que de verdad ve: un hallazgo por
    cada página enviada que traiga la colecistectomía, con el rótulo exacto."""
    monkeypatch.setenv("GROQ_API_KEY", "gsk-prueba")
    from app.services import modelos_groq

    monkeypatch.setattr(modelos_groq, "cadena", lambda c: ["openai/gpt-oss-120b"])
    vistos: list[str] = []

    async def _post(self, url, **k):
        usuario = k["json"]["messages"][1]["content"]
        vistos.append(usuario)
        hallazgos = []
        for bloque in usuario.split("=== ARCHIVO ")[1:]:
            cabeza, _, cuerpo = bloque.partition(" ===\n")
            archivo, _, pagina = cabeza.partition(" — PÁG ")
            if "colecistectomia" in cuerpo.lower():
                hallazgos.append(
                    {
                        "archivo": archivo,
                        "pagina": int(pagina),
                        "fecha": "12/07/2026",
                        "medico": "DR. JUAN CARLOS PEREZ GOMEZ",
                        "cita": CITA_REAL,
                    }
                )
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": _contenido(hallazgos, bool(hallazgos))}}]},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", _post)
    return vistos


def _preguntar(pregunta: str, archivos, **k) -> dict:
    return asyncio.run(cs.preguntar_a_los_soportes(pregunta, archivos, **k))


def _elegidas(seleccion) -> list:
    """Las páginas elegidas (antes `escoger_paginas` devolvía una tupla)."""
    return seleccion.elegidas if hasattr(seleccion, "elegidas") else seleccion[0]


# ── 1. La lectura, página por página ────────────────────────────────────────


class TestLaLecturaPorPagina:
    def test_lee_la_pagina_del_medio_de_un_pdf_de_10(self):
        docs = asyncio.run(
            cs.leer_documentos([("HEV.pdf", _historia_de_10_paginas(), cs.ORIGEN_SUBIDO)])
        )
        assert len(docs[0].paginas) == 10
        assert "colecistectomia laparoscopica" in docs[0].planas[5]
        assert docs[0].sin_texto() == []

    def test_el_lector_de_siempre_si_se_salta_esa_pagina(self):
        """La trampa que obliga a tener este lector: con `PdfService.extraer`
        la nota operatoria de la página 6 nunca le llega a nadie."""
        from app.services.pdf_service import PdfService

        texto = asyncio.run(PdfService().extraer(_historia_de_10_paginas()))
        assert "colecistectomia" not in texto.lower()
        assert "OMITIDAS" in texto

    def test_las_paginas_escaneadas_se_dicen_con_su_numero(self, ia):
        datos = _pdf([PAGINA_QX, None, RELLENO[:5], None])
        ia.respuestas = [_contenido([_hallazgo(archivo="EPI.pdf", pagina=1)])]
        r = _preguntar(PREGUNTA_DE_YESID, [("EPI.pdf", datos, cs.ORIGEN_SUBIDO)])
        assert r["paginas_sin_texto"] == [{"archivo": "EPI.pdf", "paginas": [2, 4]}]
        assert r["encontrado"] is True

    def test_si_todo_es_escaneado_no_se_le_pregunta_a_la_ia(self, ia):
        r = _preguntar(PREGUNTA_DE_YESID, [("ESC.pdf", _pdf([None, None]), cs.ORIGEN_SUBIDO)])
        assert ia.llamadas == []
        assert r["estado"] == cs.ESTADO_SIN_RESPUESTA
        assert "escaneadas" in r["aviso"]
        assert r["paginas_sin_texto"] == [{"archivo": "ESC.pdf", "paginas": [1, 2]}]

    def test_un_pdf_danado_no_revienta_y_se_dice(self, ia):
        r = _preguntar(PREGUNTA_DE_YESID, [("roto.pdf", b"%PDF-1.4 basura", cs.ORIGEN_SUBIDO)])
        assert ia.llamadas == []
        assert r["soportes_omitidos"][0]["nombre_archivo"] == "roto.pdf"
        assert "no se pudo abrir" in r["soportes_omitidos"][0]["motivo"]

    def test_sin_documentos_no_se_le_pregunta_a_la_ia(self, ia):
        r = _preguntar(PREGUNTA_DE_YESID, [], aviso_previo="El servidor no tiene soportes.")
        assert ia.llamadas == []
        assert r["estado"] == cs.ESTADO_SIN_RESPUESTA
        assert r["aviso"] == "El servidor no tiene soportes."


# ── 2. Escoger las páginas ──────────────────────────────────────────────────


def _docs(*paginas_por_doc: list[list[str] | None]) -> list[cs.Documento]:
    return asyncio.run(
        cs.leer_documentos(
            [(f"D{i}.pdf", _pdf(p), cs.ORIGEN_SUBIDO) for i, p in enumerate(paginas_por_doc)]
        )
    )


class TestEscogerPaginas:
    def test_la_que_nombra_lo_preguntado_y_sus_vecinas(self):
        """Primero la que lo nombra y sus vecinas; lo que sobra del cupo se
        llena con las demás (revisión en contra del 19-10, hallazgo 20: antes
        quedaban por fuera sin contarse como no leídas)."""
        paginas: list[list[str] | None] = [RELLENO[:] for _ in range(10)]
        paginas[5] = PAGINA_QX
        sel = cs.escoger_paginas(_docs(paginas), PREGUNTA_DE_YESID)
        assert sel.hubo_aciertos is True
        assert {(0, 4), (0, 5), (0, 6)} <= set(sel.elegidas)
        assert sel.elegidas == [(0, 0), (0, 1), (0, 2), (0, 4), (0, 5), (0, 6)]
        assert sel.sin_ver == [(0, 3), (0, 7), (0, 8), (0, 9)]
        assert sel.por_fuera == [] and sel.recortadas == []

    def test_procediendo_mal_escrito_tambien_encuentra_la_cirugia(self):
        """Así lo escribió Yesid. «proced» dispara los sinónimos del
        procedimiento aunque la palabra no exista."""
        terminos = dict(cs.terminos_de_la_pregunta("donde se le hizo el procediendo"))
        assert "descripcion quirurgica" in terminos
        assert "procedimiento" in terminos

    def test_sin_tildes_ni_palabras_vacias(self):
        terminos = dict(cs.terminos_de_la_pregunta("¿Dónde aparece la EPICRISIS del paciente?"))
        assert "epicrisis" in terminos
        for vacia in ("donde", "aparece", "la", "del", "paciente"):
            assert vacia not in terminos

    def test_el_numero_de_la_pregunta_pesa_mas(self):
        terminos = dict(cs.terminos_de_la_pregunta("donde esta el CUPS 861105"))
        assert terminos["861105"] == 3.0

    def test_sin_aciertos_manda_las_primeras_por_turnos_y_lo_dice(self, ia):
        datos = _pdf([RELLENO[:5], RELLENO[:5], RELLENO[:5]])
        otro = _pdf([RELLENO[:5]])
        docs = asyncio.run(
            cs.leer_documentos(
                [("A.pdf", datos, cs.ORIGEN_SUBIDO), ("B.pdf", otro, cs.ORIGEN_SERVIDOR)]
            )
        )
        sel = cs.escoger_paginas(docs, "tomografia de torax con contraste")
        assert sel.hubo_aciertos is False
        assert (0, 0) in sel.elegidas and (1, 0) in sel.elegidas
        ia.respuestas = [_contenido([], encontrado=False)]
        r = _preguntar(
            "tomografia de torax con contraste",
            [("A.pdf", datos, cs.ORIGEN_SUBIDO), ("B.pdf", otro, cs.ORIGEN_SERVIDOR)],
        )
        assert "Ninguna página nombra lo que preguntó" in r["aviso"]
        assert "leyó todas las páginas con texto" in r["aviso"]
        # Se leyeron las 4 páginas: ahí sí se puede decir que no aparece.
        assert r["estado"] == cs.ESTADO_NO_APARECE
        assert r["respuesta"] == cs.NO_APARECE

    def test_respeta_el_tope_de_texto(self):
        largas = [[f"descripcion quirurgica {i} " + "x" * 90 for i in range(60)]] * 40
        docs = _docs(largas)
        sel = cs.escoger_paginas(docs, "descripcion quirurgica")
        assert len(cs.armar_texto(docs, sel)) <= cs.TOPE_TEXTO
        assert 0 < len(sel.elegidas) < 40

    def test_cada_pagina_lleva_su_rotulo(self):
        paginas: list[list[str] | None] = [RELLENO[:5], PAGINA_QX]
        docs = _docs(paginas)
        texto = cs.armar_texto(docs, [(0, 1)])
        assert texto.startswith("=== ARCHIVO D0.pdf — PÁG 2 ===")


# ── 3. Python comprueba lo que dice la IA ───────────────────────────────────


class TestLaComprobacion:
    def _r(self, ia, hallazgos: list[dict]) -> dict:
        ia.respuestas = [_contenido(hallazgos)]
        return _preguntar(
            PREGUNTA_DE_YESID,
            [("HEV_HUS538275.pdf", _historia_de_10_paginas(), cs.ORIGEN_SUBIDO)],
        )

    def test_el_hallazgo_real_queda_con_fecha_medico_y_folio(self, ia):
        r = self._r(ia, [_hallazgo()])
        assert r["encontrado"] is True and r["estado"] == cs.ESTADO_ENCONTRADO
        h = r["hallazgos"][0]
        assert (h["archivo"], h["pagina"], h["folio"]) == ("HEV_HUS538275.pdf", 6, 59)
        assert h["fecha"] == "12/07/2026"
        assert h["medico"] == "DR. JUAN CARLOS PEREZ GOMEZ"
        assert h["ubicacion"] == "pág. 6 del archivo · folio impreso 59"
        assert r["no_comprobados"] == 0
        assert r["para_revisar"] == [] and r["sin_comprobar"] == []
        assert "12/07/2026" in r["respuesta"] and "pág. 6" in r["respuesta"]

    def test_la_cita_inventada_no_se_da_por_comprobada(self, ia):
        r = self._r(ia, [_hallazgo(cita="Se realiza apendicectomía abierta con drenaje")])
        assert r["hallazgos"] == []
        assert r["no_comprobados"] == 1
        assert r["encontrado"] is False

    def test_fecha_y_medico_que_no_estan_en_la_pagina_quedan_vacios(self, ia):
        r = self._r(ia, [_hallazgo(fecha="01/01/2020", medico="Dra. María Inventada")])
        h = r["hallazgos"][0]
        assert h["fecha"] == "" and h["medico"] == ""
        assert h["cita"] == CITA_EN_LA_PAGINA
        assert "Inventada" not in r["respuesta"] and "2020" not in r["respuesta"]

    def test_la_cita_de_otra_pagina_no_vale(self, ia):
        """La cita existe, pero en la 6: si la IA dice la 5, no se comprueba."""
        r = self._r(ia, [_hallazgo(pagina=5)])
        assert r["hallazgos"] == [] and r["no_comprobados"] == 1

    def test_una_pagina_que_no_se_le_mostro_no_vale(self, ia):
        # La 9 no cabe (la IA ve las 5 a 7 y, con lo que sobra, las 1 a 3).
        r = self._r(ia, [_hallazgo(pagina=9, cita="control de signos vitales renglon 3")])
        assert r["hallazgos"] == [] and r["no_comprobados"] == 1
        assert r["sin_comprobar"][0]["motivo"] == "la inteligencia artificial no vio esa página"

    def test_un_archivo_que_no_existe_no_se_comprueba(self, ia):
        r = self._r(ia, [_hallazgo(archivo="OTRO.pdf")])
        assert r["hallazgos"] == [] and r["no_comprobados"] == 1

    def test_la_frase_de_la_ia_no_se_muestra(self, ia):
        r = self._r(ia, [_hallazgo()])
        assert "frase de la IA" not in json.dumps(r, ensure_ascii=False)

    def test_mayusculas_tildes_y_espacios_no_importan(self):
        plana = cs.normalizar("Se   realiza COLECISTECTOMÍA\nlaparoscópica")
        assert cs.cita_en_pagina("se realiza colecistectomia laparoscopica", plana)

    def test_cita_cortada_con_puntos_suspensivos(self):
        plana = cs.normalizar(" ".join(PAGINA_QX))
        assert cs.cita_en_pagina("Se realiza colecistectomia … se deja dren subhepatico", plana)
        assert not cs.cita_en_pagina("Se realiza colecistectomia … se deja sonda vesical", plana)

    def test_una_cita_de_dos_palabras_no_prueba_nada(self):
        assert not cs.cita_en_pagina("Fecha:", cs.normalizar(" ".join(PAGINA_QX)))

    def test_la_fecha_con_otro_separador(self):
        plana = cs.normalizar("Fecha: 12/07/2026")
        assert cs.fecha_en_pagina("12-07-2026", plana)
        assert not cs.fecha_en_pagina("13-07-2026", plana)

    def test_el_titulo_del_medico_no_estorba(self, ia):
        """El médico se muestra como está escrito en la página, con su
        título, aunque la IA lo escriba con tildes o con «Doctor»."""
        r = self._r(ia, [_hallazgo(medico="Dr. Juan Carlos Pérez Gómez")])
        assert r["hallazgos"][0]["medico"] == "DR. JUAN CARLOS PEREZ GOMEZ"
        r = self._r(ia, [_hallazgo(medico="Doctor Juan Carlos Perez Gomez")])
        assert r["hallazgos"][0]["medico"] == "DR. JUAN CARLOS PEREZ GOMEZ"

    @pytest.mark.parametrize(
        "texto,folio",
        [
            ("Folio 59", 59),
            ("FOLIO No. 12 - nota operatoria", 12),
            ("Página 1 de 3", None),  # la numeración del documento no es folio
            ("Hoja 2", None),
            ("Folio 3 ... Folio 4", None),  # dos: no se adivina
            ("sin numeración", None),
        ],
    )
    def test_el_folio_solo_si_esta_impreso(self, texto, folio):
        assert cs.folio_impreso(texto) == folio

    def test_sin_folio_impreso_es_la_pagina_del_archivo(self):
        assert cs.ubicacion(6, None) == "pág. 6 del archivo"


# ── 4. La pregunta a la IA ──────────────────────────────────────────────────


class TestLaIA:
    def _archivos(self):
        return [("HEV_HUS538275.pdf", _historia_de_10_paginas(), cs.ORIGEN_SUBIDO)]

    def test_lo_que_se_le_pide(self, ia):
        ia.respuestas = [_contenido([_hallazgo()])]
        _preguntar(PREGUNTA_DE_YESID, self._archivos())
        cuerpo = ia.llamadas[0]
        assert cuerpo["response_format"] == {"type": "json_object"}
        assert cuerpo["temperature"] == 0.0
        assert cuerpo["reasoning_effort"] == "low"
        sistema = cuerpo["messages"][0]["content"]
        assert "COPIADO LETRA POR LETRA" in sistema and '"encontrado": false' in sistema
        usuario = cuerpo["messages"][1]["content"]
        assert PREGUNTA_DE_YESID in usuario
        assert "=== ARCHIVO HEV_HUS538275.pdf — PÁG 6 ===" in usuario
        # No es el molde del dictamen: nada de «ESE HUS NO ACEPTA LA GLOSA».
        assert "NO ACEPTA" not in sistema

    def test_429_en_el_primero_pasa_al_segundo(self, ia):
        ia.respuestas = [429, _contenido([_hallazgo()])]
        r = _preguntar(PREGUNTA_DE_YESID, self._archivos())
        assert [c["model"] for c in ia.llamadas] == ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]
        assert r["encontrado"] is True
        assert r["modelo"] == "groq/openai/gpt-oss-20b"

    def test_429_en_los_dos_lo_dice_sin_nombrar_al_proveedor(self, ia):
        ia.respuestas = [429, 429]
        r = _preguntar(PREGUNTA_DE_YESID, self._archivos())
        assert r["estado"] == cs.ESTADO_SIN_RESPUESTA
        assert "límite de uso" in r["aviso"]
        assert r["modelo"] is None

    def test_json_envuelto_en_bloque_de_codigo_se_lee(self, ia):
        ia.respuestas = ["```json\n" + _contenido([_hallazgo()]) + "\n```"]
        r = _preguntar(PREGUNTA_DE_YESID, self._archivos())
        assert r["encontrado"] is True and len(r["hallazgos"]) == 1

    @pytest.mark.parametrize("contenido", ["", "{encontrado: tru", "No sé qué contestar."])
    def test_la_respuesta_vacia_o_rota_da_un_aviso(self, ia, contenido):
        ia.respuestas = [contenido, contenido]
        r = _preguntar(PREGUNTA_DE_YESID, self._archivos())
        assert r["estado"] == cs.ESTADO_SIN_RESPUESTA
        assert r["encontrado"] is False and r["hallazgos"] == []
        assert "no se pudo leer" in r["aviso"]

    def test_la_red_caida(self, ia):
        ia.respuestas = [httpx.ConnectError(""), httpx.ConnectError("")]
        r = _preguntar(PREGUNTA_DE_YESID, self._archivos())
        assert "No hubo conexión" in r["aviso"]

    def test_la_clave_rechazada_no_insiste(self, ia):
        ia.respuestas = [401, _contenido([_hallazgo()])]
        r = _preguntar(PREGUNTA_DE_YESID, self._archivos())
        assert len(ia.llamadas) == 1
        assert "rechazó la clave" in r["aviso"]

    def test_sin_clave_no_se_llama(self, ia, monkeypatch):
        monkeypatch.delenv("GROQ_API_KEY", raising=False)
        from app.core import config

        monkeypatch.setattr(config.get_settings(), "groq_api_key", "")
        r = _preguntar(PREGUNTA_DE_YESID, self._archivos())
        assert ia.llamadas == []
        assert "no está configurada" in r["aviso"]

    def test_si_la_ia_no_contesto_a_tiempo_lo_dice(self, ia):
        ia.respuestas = [httpx.ReadTimeout(""), httpx.ReadTimeout("")]
        r = _preguntar(PREGUNTA_DE_YESID, self._archivos())
        assert len(ia.llamadas) == 2
        assert "no contestó a tiempo" in r["aviso"]

    @pytest.mark.parametrize("motivo", sorted(cs.AVISOS_IA) + ["http_500"])
    def test_ningun_aviso_nombra_proveedor_ni_modelo(self, motivo):
        aviso = cs._aviso_de(motivo)
        for p in ("Groq", "GPT", "gpt", "Anthropic", "Claude", "Gemini", "modelo", "tokens"):
            assert p not in aviso, (motivo, p)


# ── 5. Privacidad ────────────────────────────────────────────────────────────


class TestPrivacidad:
    def test_el_registro_solo_lleva_conteos(self, ia, caplog):
        ia.respuestas = [_contenido([_hallazgo()])]
        pregunta = "¿Dónde dice que a MARÍA FERNANDA LÓPEZ le hicieron la cirugía?"
        with caplog.at_level(logging.DEBUG, logger="motor_glosas"):
            _preguntar(
                pregunta, [("HEV_HUS538275.pdf", _historia_de_10_paginas(), cs.ORIGEN_SUBIDO)]
            )
        registro = "\n".join(r.getMessage() for r in caplog.records)
        assert "[CONSULTA-SOPORTES]" in registro
        for prohibido in ("MARÍA", "LÓPEZ", "colecistectom", "PEREZ GOMEZ", "12/07/2026"):
            assert prohibido not in registro, prohibido

    def test_no_se_guarda_en_la_cache_del_forense(self, ia, monkeypatch):
        import app.services.auditor_forense as af

        def _no(*a, **k):  # pragma: no cover - si se llama, la prueba falla
            raise AssertionError("la consulta no se guarda en ninguna caché")

        monkeypatch.setattr(af, "_guardar_cache_forense", _no)
        ia.respuestas = [_contenido([_hallazgo()])]
        r = _preguntar(
            PREGUNTA_DE_YESID,
            [("HEV_HUS538275.pdf", _historia_de_10_paginas(), cs.ORIGEN_SUBIDO)],
        )
        assert r["encontrado"] is True


# ── 6. Los soportes del servidor de radicación ──────────────────────────────


class TestLosDelServidor:
    @pytest.fixture
    def servidor(self, tmp_path, monkeypatch):
        """Un expediente de juguete con su índice simulado."""
        import app.services.soportes_autodiscovery_service as sas

        hc = tmp_path / "HEV_HUS538275.pdf"
        hc.write_bytes(_historia_de_10_paginas())
        epi = tmp_path / "EPI_HUS538275.pdf"
        epi.write_bytes(_pdf([PAGINA_QX]))
        rips = tmp_path / "RIPS_HUS538275.json"
        rips.write_text("{}", encoding="utf-8")
        soportes = [
            {"ruta": str(hc), "tipo": "historia_clinica", "nombre_archivo": hc.name},
            {"ruta": str(epi), "tipo": "epicrisis", "nombre_archivo": epi.name},
            {"ruta": str(rips), "tipo": "rips", "nombre_archivo": rips.name},
        ]

        class _Indice:
            hilos: list[int] = []

            def lookup(self, factura, auto_rebuild=True):
                _Indice.hilos.append(threading.get_ident())
                return list(soportes) if "538275" in factura else []

        _Indice.hilos = []

        async def _caliente(al_esperar=None):
            return False

        indice = _Indice()
        monkeypatch.setattr(sas, "get_indexer", lambda: indice)
        monkeypatch.setattr(sas, "_indexer_singleton", indice)
        monkeypatch.setattr(sas, "indice_caliente_sin_congelar", _caliente)
        return {"soportes": soportes, "hc": hc, "indice": _Indice}

    def _traer(self, factura="HUS0000538275", cupo=10):
        return asyncio.run(cs.soportes_del_servidor(factura, cupo, 15_000_000, espera_s=10.0))

    def test_trae_los_pdf_y_dice_lo_que_no_abrio(self, servidor):
        s = self._traer()
        assert sorted(n for n, _ in s["documentos"]) == ["EPI_HUS538275.pdf", "HEV_HUS538275.pdf"]
        assert s["indexados"] == 3
        # El RIPS no puede traer lo que se pregunta: no deja la respuesta en
        # «incompleto» (revisión en contra del 19-10, hallazgo 19).
        assert s["omitidos"] == [
            {
                "nombre_archivo": "RIPS_HUS538275.json",
                "motivo": "no es un PDF",
                "podia_tenerlo": False,
            }
        ]
        assert s["sin_leer"] == ""
        # Sin la ruta del servidor en lo que se le devuelve al gestor.
        assert all("ruta" not in o for o in s["omitidos"])

    def test_el_mismo_archivo_subido_y_en_el_servidor_se_lee_una_vez(self, servidor, ia):
        """Antes se quitaba por NOMBRE (sin leerlo); ahora por CONTENIDO."""
        s = self._traer()
        subido = ("HEV_HUS538275.pdf", servidor["hc"].read_bytes(), cs.ORIGEN_SUBIDO, 0)
        ia.respuestas = [_contenido([_hallazgo()])]
        r = _preguntar(
            PREGUNTA_DE_YESID,
            [subido] + [(n, d, cs.ORIGEN_SERVIDOR) for n, d in s["documentos"]],
        )
        assert [(d["archivo"], d["origen"]) for d in r["documentos"]] == [
            ("HEV_HUS538275.pdf", "subido"),
            ("EPI_HUS538275.pdf", "servidor"),
        ]
        repetido = [o for o in r["soportes_omitidos"] if "mismo contenido" in o["motivo"]]
        assert [o["nombre_archivo"] for o in repetido] == ["HEV_HUS538275.pdf"]

    def test_con_el_cupo_lleno_no_abre_nada_y_lo_dice(self, servidor):
        s = self._traer(cupo=0)
        assert s["documentos"] == []
        assert {o["motivo"] for o in s["omitidos"]} == {"ya hay 10 documentos en la consulta"}

    def test_sin_soportes_lo_dice(self, servidor):
        s = self._traer(factura="HUS0000000001")
        assert s["documentos"] == [] and "no tiene soportes" in s["aviso"]

    def test_el_indice_frio_no_hace_esperar_mas_de_la_cuenta(self, servidor, monkeypatch):
        import app.services.soportes_autodiscovery_service as sas

        async def _eterno(al_esperar=None):
            await asyncio.sleep(60)

        monkeypatch.setattr(sas, "indice_caliente_sin_congelar", _eterno)
        s = asyncio.run(cs.soportes_del_servidor("HUS0000538275", 10, 15_000_000, espera_s=2.0))
        assert "se estaba actualizando" in s["aviso"]
        assert len(s["documentos"]) == 2  # con lo que el índice ya tenía


# ── Revisión del 19-10: lo que la respuesta nunca puede hacer ───────────────


def _doc(nombre: str, paginas: list[str]) -> cs.Documento:
    return cs.Documento(archivo=nombre, origen=cs.ORIGEN_SUBIDO, paginas=paginas)


class TestLaCitaSaleDeLaPagina:
    """Hallazgo 1: una cita «comprobada» podía decir lo contrario de la
    página (se cortaba el «NO», o se cosían pedazos lejanos con «...»)."""

    EVOLUCION = [
        "EVOLUCION MEDICA CIRUGIA GENERAL",
        "Fecha: 12/07/2026 08:30",
        "Paciente estable. NO se realiza colecistectomia",
        "laparoscopica, se reprograma por falta de sala.",
        "DR. JUAN CARLOS PEREZ GOMEZ RM 12345",
    ]

    def test_la_cita_sin_el_no_queda_para_revisar_con_el_contexto(self, ia):
        ia.respuestas = [
            _contenido(
                [
                    _hallazgo(
                        archivo="EVO.pdf", pagina=1, cita="se realiza colecistectomia laparoscopica"
                    )
                ]
            )
        ]
        r = _preguntar(
            "¿dónde dice que se le realizó el procedimiento, la fecha y el médico?",
            [("EVO.pdf", _pdf([self.EVOLUCION]), cs.ORIGEN_SUBIDO)],
        )
        assert r["estado"] == cs.ESTADO_PARA_REVISAR
        assert r["encontrado"] is False and r["hallazgos"] == []
        x = r["para_revisar"][0]
        assert x["contexto_antes"].endswith("NO")
        assert "«NO»" in x["motivo"]
        assert not r["respuesta"].startswith("Sí aparece")
        assert "Para revisar" in r["respuesta"]

    def test_se_solicita_o_pendiente_justo_antes_lo_pone_en_duda(self):
        pagina = "ORDEN MEDICA\nSe solicita colecistectomia laparoscopica, pendiente autorizacion."
        c = cs.ubicar_cita("colecistectomia laparoscopica pendiente autorizacion", pagina)
        assert c is not None and c.alerta == "solicita"

    def test_no_se_cosen_pedazos_lejanos(self):
        lejos = (
            "ORDEN MEDICA\nSe realiza valoracion por cirugia general. "
            + "Texto de relleno. " * 40
            + "Se solicita colecistectomia laparoscopica, pendiente autorizacion."
        )
        assert not cs.cita_en_pagina("Se realiza ... colecistectomia laparoscopica", lejos)
        cerca = "Se realiza colecistectomia por via laparoscopica sin complicaciones"
        assert cs.cita_en_pagina("Se realiza colecistectomia ... laparoscopica sin", cerca)

    def test_una_sola_palabra_larga_no_prueba_nada(self):
        assert not cs.cita_en_pagina("procedimiento", cs.normalizar("Sin procedimiento"))

    def test_con_bordes_de_palabra(self):
        assert not cs.cita_en_pagina(
            "realiza colecistectomia laparoscopica total",
            "se irrealiza colecistectomia laparoscopica total",
        )

    def test_una_coma_o_unos_dos_puntos_no_tumban_una_cita_verdadera(self):
        pagina = "Procedimiento realizado: Colecistectomía laparoscópica sin complicaciones"
        assert cs.cita_en_pagina("Procedimiento realizado Colecistectomia laparoscopica", pagina)

    def test_lo_que_se_muestra_es_el_texto_de_la_pagina_con_su_contexto(self, ia):
        ia.respuestas = [
            _contenido(
                [_hallazgo(cita="se realiza COLECISTECTOMÍA, laparoscópica sin complicaciones")]
            )
        ]
        r = _preguntar(
            PREGUNTA_DE_YESID,
            [("HEV_HUS538275.pdf", _historia_de_10_paginas(), cs.ORIGEN_SUBIDO)],
        )
        h = r["hallazgos"][0]
        assert h["cita"] == CITA_EN_LA_PAGINA
        assert h["contexto_antes"].endswith("Registro medico 12345")
        assert h["contexto_despues"].startswith(". Sangrado escaso")

    def test_otra_frase_antes_o_sin_complicaciones_despues_no_la_ponen_en_duda(self):
        pagina = "Paciente sin dolor. Se realiza colecistectomia laparoscopica sin complicaciones"
        c = cs.ubicar_cita("Se realiza colecistectomia laparoscopica", pagina)
        assert c is not None and c.alerta == ""

    def test_no_de_numero_no_es_una_negacion(self):
        pagina = "No. de autorizacion 778899 para colecistectomia laparoscopica"
        c = cs.ubicar_cita("No. de autorizacion 778899 para colecistectomia", pagina)
        assert c is not None and c.alerta == ""

    def test_si_esta_dos_veces_se_prefiere_donde_nada_la_contradice(self):
        pagina = (
            "Dia 1: NO se realiza colecistectomia laparoscopica por falta de sala.\n"
            "Dia 2: se realiza colecistectomia laparoscopica sin complicaciones."
        )
        c = cs.ubicar_cita("se realiza colecistectomia laparoscopica", pagina)
        assert c is not None and c.alerta == ""


class TestFechaYMedicoConBordes:
    """Hallazgo 2: «1/03/2026» pasaba con «11/03/2026» escrito, y «Rios» con
    «Barrios»; el nombre del paciente pasaba como médico."""

    PAGINA = (
        "DESCRIPCION QUIRURGICA\nFecha: 11/03/2026 08:45\n"
        "Cirujano: DR. JUAN CARLOS BARRIOS GOMEZ\n"
        "se realiza colecistectomia laparoscopica sin complicaciones"
    )

    @pytest.mark.parametrize(
        "fecha", ["1/03/2026", "11/03/20", "1/03/202", "08:4", "2026", "03/2026"]
    )
    def test_una_fecha_a_medias_o_dentro_de_otra_no_vale(self, fecha):
        assert not cs.fecha_en_pagina(fecha, cs.normalizar(self.PAGINA))

    @pytest.mark.parametrize("fecha", ["11/03/2026", "11-03-2026", "11/03/2026 08:45"])
    def test_la_fecha_completa_si(self, fecha):
        assert cs.fecha_en_pagina(fecha, self.PAGINA)

    def test_la_fecha_en_letras_tambien_con_bordes(self):
        pagina = "Fecha: 12 de marzo de 2026"
        assert not cs.fecha_en_pagina("2 de marzo de 2026", pagina)
        assert cs.ubicar_fecha("12 de Marzo de 2026", pagina) == "12 de marzo de 2026"

    def test_un_apellido_dentro_de_otro_no_es_el_medico(self):
        comp = cs.comprobar_hallazgos(
            [
                {
                    "archivo": "HC.pdf",
                    "pagina": 1,
                    "fecha": "1/03/2026",
                    "medico": "Dr. Rios",
                    "cita": "se realiza colecistectomia laparoscopica sin complicaciones",
                }
            ],
            [_doc("HC.pdf", [self.PAGINA])],
        )
        h = comp.hallazgos[0]
        assert h["fecha"] == "" and h["medico"] == ""
        frase = cs._frase_encontrado(comp)
        assert "Rios" not in frase and "1/03/2026" not in frase

    def test_el_paciente_no_es_el_medico(self):
        pagina = (
            "EPICRISIS\nPaciente: MARIA FERNANDA LOPEZ RUIZ\nFecha de ingreso: 01/03/2026\n"
            "Medico tratante: DR. PEDRO GOMEZ DIAZ"
        )
        assert cs.ubicar_medico("MARIA FERNANDA LOPEZ RUIZ", pagina) == ""
        assert cs.ubicar_medico("Pedro Gomez Diaz", pagina) == "DR. PEDRO GOMEZ DIAZ"

    def test_un_nombre_sin_marca_de_profesional_cerca_no_es_el_medico(self):
        pagina = (
            "EPICRISIS\nFamiliar responsable JORGE ENRIQUE DIAZ MORA telefono 3001234567\n"
            "Se realiza colecistectomia laparoscopica el dia 03/03/2026."
        )
        comp = cs.comprobar_hallazgos(
            [
                {
                    "archivo": "EPI.pdf",
                    "pagina": 1,
                    "medico": "JORGE ENRIQUE DIAZ MORA",
                    "cita": "Se realiza colecistectomia laparoscopica el dia",
                }
            ],
            [_doc("EPI.pdf", [pagina])],
        )
        assert comp.hallazgos[0]["medico"] == ""


class TestNoApareceSoloSiSeLeyoTodo:
    """Hallazgo 3: «No aparece en los documentos leídos» aunque la IA solo
    vio 5 de las 30 páginas que nombraban lo preguntado."""

    PREGUNTA = "¿dónde dice que se le aplicó la vacuna antitetánica y en qué fecha?"

    def test_con_candidatas_por_fuera_es_incompleto_y_dice_cuales(self, ia):
        """Cambió a propósito el 09-12-2026 (P-86, G-73): la pág. 27 dice
        «toxoide tetánico» y, con la lista de sinónimos médicos, es la que
        más pesa y entra primero. Antes quedaba entre las de por fuera. Las
        demás páginas del kárdex que nombran «aplicado» y «fecha» siguen sin
        caber, y la respuesta sigue diciendo cuáles."""
        datos = _kardex(30, {27: ["TOXOIDE TETANICO 0.5 ML IM aplicado en deltoides"] + KARDEX})
        ia.respuestas = [_contenido([], encontrado=False)]
        r = _preguntar(self.PREGUNTA, [("KARDEX.pdf", datos, cs.ORIGEN_SUBIDO)])
        assert r["estado"] == cs.ESTADO_INCOMPLETO
        assert r["respuesta"] != cs.NO_APARECE
        por_fuera = r["paginas_por_fuera"][0]
        assert por_fuera["archivo"] == "KARDEX.pdf" and 27 not in por_fuera["paginas"]
        assert len(por_fuera["paginas"]) + r["paginas_enviadas"] == 30
        assert "no alcanzaron a entrar" in r["respuesta"]
        assert "«KARDEX.pdf», págs." in r["respuesta"]

    def test_un_termino_que_sale_en_casi_todas_las_paginas_pesa_poco(self):
        tomografia = ["TOMOGRAFIA DE TORAX SIMPLE: parenquima pulmonar sin lesiones"] * 50
        docs = asyncio.run(
            cs.leer_documentos([("HC.pdf", _kardex(10, {10: tomografia}), cs.ORIGEN_SUBIDO)])
        )
        elegidas = _elegidas(cs.escoger_paginas(docs, "¿en qué fecha se hizo la tomografía?"))
        assert (0, 9) in elegidas

    def test_sin_aciertos_y_con_paginas_sin_leer_es_incompleto(self, ia):
        ia.respuestas = [_contenido([], encontrado=False)]
        r = _preguntar(
            "tomografia de torax con contraste",
            [("HC.pdf", _pdf([RELLENO[:] for _ in range(30)]), cs.ORIGEN_SUBIDO)],
        )
        assert r["estado"] == cs.ESTADO_INCOMPLETO
        assert "leyó solo las primeras" in r["respuesta"]
        assert "se leyeron solo las primeras páginas" in r["aviso"]

    def test_si_la_ia_leyo_todo_si_dice_no_aparece(self, ia):
        """Cambió a propósito (revisión en contra del 19-10, hallazgo 20): antes
        bastaba con leer todo lo que nombra lo preguntado, y la historia de 10
        páginas que no cabe entera salía «No aparece». Ahora hace falta que la
        IA haya visto todas las páginas con texto."""
        ia.respuestas = [_contenido([], encontrado=False)]
        corta = _pdf([RELLENO[:10], PAGINA_QX, RELLENO[:10]])
        r = _preguntar(PREGUNTA_DE_YESID, [("HEV.pdf", corta, cs.ORIGEN_SUBIDO)])
        assert r["paginas_enviadas"] == 3
        assert r["paginas_sin_ver_otras_palabras"] == []
        assert r["estado"] == cs.ESTADO_NO_APARECE
        assert r["respuesta"] == cs.NO_APARECE


class TestLasEscaneadasConEncabezado:
    """Hallazgo 4: una página escaneada con un encabezado impreso contaba
    como página con texto, y la respuesta era «No aparece»."""

    def test_se_dice_escaneada_y_no_dice_no_aparece(self, ia):
        pymupdf = pytest.importorskip("pymupdf")
        pdf = pymupdf.open()
        _pagina_escaneada(pdf, ENCABEZADO_HUS)
        r = _preguntar(
            "¿dónde dice que se le hizo el procedimiento?",
            [("HC_ESCANEADA.pdf", pdf.tobytes(), cs.ORIGEN_SUBIDO)],
        )
        assert r["paginas_sin_texto"] == [{"archivo": "HC_ESCANEADA.pdf", "paginas": [1]}]
        assert r["estado"] == cs.ESTADO_SIN_RESPUESTA
        assert "escaneados" in r["respuesta"] and "Revíselas a ojo" in r["aviso"]
        assert ia.llamadas == []

    def test_con_una_escaneada_y_sin_hallazgos_es_incompleto(self, ia):
        pymupdf = pytest.importorskip("pymupdf")
        pdf = pymupdf.open()
        p = pdf.new_page()
        p.insert_textbox(pymupdf.Rect(30, 30, 560, 800), "\n".join(RELLENO[:20]), fontsize=9)
        _pagina_escaneada(pdf, ENCABEZADO_HUS)
        ia.respuestas = [_contenido([], encontrado=False)]
        r = _preguntar(
            "¿dónde dice que se le hizo el procedimiento?",
            [("HC.pdf", pdf.tobytes(), cs.ORIGEN_SUBIDO)],
        )
        assert r["paginas_sin_texto"] == [{"archivo": "HC.pdf", "paginas": [2]}]
        assert r["estado"] == cs.ESTADO_INCOMPLETO
        assert "parecen escaneadas" in r["respuesta"] and "revíselas a ojo" in r["respuesta"]


class TestElMotorNoSeCongela:
    """Hallazgo 5: un PDF grande dejaba el hilo del motor bloqueado y el
    aviso le echaba la culpa a la IA, aunque nunca se le preguntó."""

    def test_normalizar_y_escoger_corren_fuera_del_hilo_del_motor(self, ia, monkeypatch):
        hilos: dict[str, set[int]] = {"normalizar": set(), "escoger": set()}
        normalizar, escoger = cs.normalizar, cs.escoger_paginas

        def _normalizar(texto):
            if len(str(texto or "")) > 300:
                hilos["normalizar"].add(threading.get_ident())
            return normalizar(texto)

        def _escoger(*a, **k):
            hilos["escoger"].add(threading.get_ident())
            return escoger(*a, **k)

        monkeypatch.setattr(cs, "normalizar", _normalizar)
        monkeypatch.setattr(cs, "escoger_paginas", _escoger)
        ia.respuestas = [_contenido([_hallazgo()])]

        async def _todo():
            return threading.get_ident(), await cs.preguntar_a_los_soportes(
                PREGUNTA_DE_YESID,
                [("HEV_HUS538275.pdf", _historia_de_10_paginas(), cs.ORIGEN_SUBIDO)],
            )

        hilo_del_motor, r = asyncio.run(_todo())
        assert r["encontrado"] is True
        assert hilos["normalizar"] and hilo_del_motor not in hilos["normalizar"]
        assert hilos["escoger"] and hilo_del_motor not in hilos["escoger"]

    def test_mas_paginas_que_el_tope_se_dice_y_no_es_no_aparece(self, ia, monkeypatch):
        monkeypatch.setattr(cs, "TOPE_PAGINAS", 5)
        ia.respuestas = [_contenido([], encontrado=False)]
        r = _preguntar(
            PREGUNTA_DE_YESID, [("HEV.pdf", _historia_de_10_paginas(), cs.ORIGEN_SUBIDO)]
        )
        assert r["paginas_sin_leer"] == [
            {"archivo": "HEV.pdf", "desde": 6, "hasta": 10, "motivo": cs.CORTE_TOPE}
        ]
        assert r["documentos"][0]["paginas"] == 10 and r["documentos"][0]["paginas_leidas"] == 5
        assert r["estado"] == cs.ESTADO_INCOMPLETO
        assert "no se alcanzaron a leer 5 páginas" in r["respuesta"]
        assert "«HEV.pdf», págs. 6 a 10" in r["respuesta"]

    def test_la_lectura_para_a_tiempo_para_dejarle_tiempo_a_la_ia(self, ia, monkeypatch):
        """Con el reloj de lectura vencido se lee solo la primera página, la
        IA alcanza a contestar y la respuesta dice que el resto no se leyó por
        tiempo."""
        monkeypatch.setattr(cs, "RESERVA_IA_S", 1000.0)
        monkeypatch.setattr(cs, "MINIMO_LECTURA_S", 0.0)
        ia.respuestas = [_contenido([], encontrado=False)]
        r = _preguntar(
            PREGUNTA_DE_YESID,
            [("HEV.pdf", _historia_de_10_paginas(), cs.ORIGEN_SUBIDO)],
            presupuesto_s=60.0,
        )
        assert len(ia.llamadas) == 1
        assert r["paginas_sin_leer"][0]["motivo"] == cs.CORTE_TIEMPO
        assert r["estado"] == cs.ESTADO_INCOMPLETO
        assert "muy grandes para leerlos a tiempo" in r["respuesta"]

    def test_si_no_alcanzo_a_preguntar_no_le_echa_la_culpa_a_la_ia(self, ia):
        ia.respuestas = [_contenido([_hallazgo()])]
        r = _preguntar(
            PREGUNTA_DE_YESID,
            [("HEV_HUS538275.pdf", _historia_de_10_paginas(), cs.ORIGEN_SUBIDO)],
            presupuesto_s=1.0,
        )
        assert ia.llamadas == []
        assert "No alcanzó el tiempo para preguntarle" in r["aviso"]
        assert "no contestó a tiempo" not in r["aviso"]

    def test_el_lector_para_cuando_se_vence_el_reloj(self):
        lectura = cs._leer_pdf(_historia_de_10_paginas(), 100, time.monotonic() - 1.0)
        assert (len(lectura.paginas), lectura.total, lectura.corte) == (1, 10, cs.CORTE_TIEMPO)


class TestLoQueLaIADijoNoSeVuelveNoAparece:
    """Hallazgo 6: la IA lo encontraba, la comprobación fallaba por una coma o
    por el nombre, y la respuesta era «No aparece»."""

    def _r(self, ia, contenido: str, nombre: str = "HEV_HUS538275.pdf") -> dict:
        ia.respuestas = [contenido]
        return _preguntar(
            PREGUNTA_DE_YESID, [(nombre, _historia_de_10_paginas(), cs.ORIGEN_SUBIDO)]
        )

    def test_la_ia_dijo_que_si_pero_no_dijo_donde(self, ia):
        r = self._r(ia, _contenido([], encontrado=True))
        assert r["estado"] == cs.ESTADO_PARA_REVISAR
        assert cs.NO_APARECE not in r["respuesta"]
        assert "no dijo en qué archivo" in r["respuesta"]

    def test_lo_que_no_se_pudo_comprobar_se_muestra_marcado(self, ia):
        cita = "Se realiza apendicectomía abierta con drenaje"
        r = self._r(ia, _contenido([_hallazgo(cita=cita)]))
        assert r["estado"] == cs.ESTADO_PARA_REVISAR
        assert cs.NO_APARECE not in r["respuesta"]
        assert r["sin_comprobar"] == [
            {
                "archivo": "HEV_HUS538275.pdf",
                "pagina": 6,
                "cita": cita,
                "motivo": "lo que copió no está escrito así en esa página",
            }
        ]
        assert "no se pudo comprobar" in r["respuesta"]

    @pytest.mark.parametrize("pagina", ["PÁG 6", 6.0, "6", "pág. 6"])
    def test_la_pagina_escrita_de_otra_forma(self, ia, pagina):
        r = self._r(ia, _contenido([_hallazgo(pagina=pagina)]))
        assert r["estado"] == cs.ESTADO_ENCONTRADO and r["hallazgos"][0]["pagina"] == 6

    def test_el_nombre_del_archivo_sin_tildes(self, ia):
        r = self._r(
            ia,
            _contenido([_hallazgo(archivo="Descripcion Quirurgica.pdf")]),
            nombre="Descripción Quirúrgica.pdf",
        )
        assert r["estado"] == cs.ESTADO_ENCONTRADO
        assert r["hallazgos"][0]["archivo"] == "Descripción Quirúrgica.pdf"

    def test_los_hallazgos_como_un_objeto_y_no_una_lista(self, ia):
        r = self._r(
            ia, json.dumps({"encontrado": True, "respuesta": "x", "hallazgos": _hallazgo()})
        )
        assert r["estado"] == cs.ESTADO_ENCONTRADO


class TestElFolioImpreso:
    """Hallazgo 7: «ver el folio 12» o «Folio 3 de 15» se volvían «folio
    impreso»."""

    @pytest.mark.parametrize(
        "texto,folio",
        [
            ("Ver descripcion quirurgica en el folio 12 de la historia.", None),
            ("Folio 3 de 15", None),
            ("Se aplica FL 500 cc de lactato", None),
            ("Hoja de evolucion. Folio 59", 59),
            ("Folio: 59", 59),
            ("Fl. 12", 12),
            ("NOTA\nuno\ndos\ntres\nFolio 12\ncuatro\ncinco\nseis\nfin", None),
            # Revisión en contra del 19-10 (hallazgo 23): «FL 500 cc» al
            # comienzo del renglón es un frasco de líquidos, no el folio.
            ("KARDEX DE MEDICAMENTOS\nFL 500 cc lactato de ringer a 120 cc/h\nHora 08:00", None),
            ("NOTA DE ENFERMERIA\nLiquidos administrados\nFL 500 cc", None),
            ("LIQUIDOS\nFl. 500 ml SSN 0.9%", None),
            ("HOJA DE EVOLUCION\nPaciente estable\nFl. 12", 12),
        ],
    )
    def test_solo_el_rotulo_de_la_pagina(self, texto, folio):
        assert cs.folio_impreso(texto) == folio


class TestDosArchivosConElMismoNombre:
    """Hallazgo 8: dos soportes con el mismo nombre (radicado y vuelto a
    radicar): la cita se revisaba contra el que no era."""

    def _dos(self) -> list:
        primero = _pdf([RELLENO[:5]] * 6)
        return [
            ("HEV_HUS538275.pdf", primero, cs.ORIGEN_SERVIDOR),
            ("HEV_HUS538275.pdf", _historia_de_10_paginas(), cs.ORIGEN_SERVIDOR),
        ]

    def test_se_rotulan_distinto_y_se_comprueba_contra_el_correcto(self, ia_que_lee):
        r = _preguntar(PREGUNTA_DE_YESID, self._dos())
        assert [d["archivo"] for d in r["documentos"]] == [
            "HEV_HUS538275.pdf",
            "HEV_HUS538275.pdf (2)",
        ]
        assert "=== ARCHIVO HEV_HUS538275.pdf (2) — PÁG 6 ===" in ia_que_lee[0]
        assert r["estado"] == cs.ESTADO_ENCONTRADO
        h = r["hallazgos"][0]
        assert (h["archivo"], h["nombre_archivo"], h["pagina"]) == (
            "HEV_HUS538275.pdf (2)",
            "HEV_HUS538275.pdf",
            6,
        )

    def test_si_la_ia_le_quita_el_2_se_busca_en_el_otro_del_mismo_nombre(self, ia):
        ia.respuestas = [_contenido([_hallazgo()])]
        r = _preguntar(PREGUNTA_DE_YESID, self._dos())
        assert r["estado"] == cs.ESTADO_ENCONTRADO
        assert r["hallazgos"][0]["archivo"] == "HEV_HUS538275.pdf (2)"

    def test_el_mismo_archivo_dos_veces_se_lee_una_y_se_dice(self, ia):
        datos = _historia_de_10_paginas()
        ia.respuestas = [_contenido([_hallazgo()])]
        r = _preguntar(
            PREGUNTA_DE_YESID,
            [
                ("HEV_HUS538275.pdf", datos, cs.ORIGEN_SUBIDO, 0),
                ("copia.pdf", datos, cs.ORIGEN_SUBIDO, 1),
            ],
        )
        assert [d["archivo"] for d in r["documentos"]] == ["HEV_HUS538275.pdf"]
        assert r["documentos"][0]["posicion_subido"] == 0
        assert r["soportes_omitidos"] == [
            {
                "nombre_archivo": "copia.pdf",
                "motivo": (
                    "es el mismo archivo que «HEV_HUS538275.pdf» (mismo contenido): se leyó una "
                    "sola vez"
                ),
                # Su texto sí se leyó: no deja nada por fuera.
                "podia_tenerlo": False,
            }
        ]


class TestElIndiceQueSeEstaAbriendo:
    """Hallazgo 9: con el índice todavía sin abrir, la espera se cortaba y
    `get_indexer()` dejaba el hilo del motor esperando el candado."""

    def test_no_congela_el_motor_y_lo_dice(self, monkeypatch):
        import app.services.soportes_autodiscovery_service as sas

        class _Lento:
            def __init__(self):
                time.sleep(2.5)  # abrir el índice guardado en disco

            def _esta_caliente(self):
                return True

            def lookup(self, factura, auto_rebuild=True):
                return []

        monkeypatch.setattr(sas, "SoportesIndexer", _Lento)
        monkeypatch.setattr(sas, "_indexer_singleton", None)

        async def _todo():
            peor, corriendo = 0.0, True

            async def _latido():
                nonlocal peor
                while corriendo:
                    t = time.monotonic()
                    await asyncio.sleep(0.05)
                    peor = max(peor, time.monotonic() - t - 0.05)

            tarea = asyncio.create_task(_latido())
            s = await cs.soportes_del_servidor("HUS0000538275", 5, 15_000_000, espera_s=2.0)
            corriendo = False
            await tarea
            return s, peor

        s, peor = asyncio.run(_todo())
        assert peor < 0.5, f"el hilo del motor se quedó quieto {peor:.1f} s"
        assert "se está abriendo" in s["aviso"]
        assert s["documentos"] == []

    def test_la_consulta_al_indice_corre_fuera_del_hilo_del_motor(self, tmp_path, monkeypatch):
        import app.services.soportes_autodiscovery_service as sas

        hilos: list[int] = []

        class _Indice:
            def lookup(self, factura, auto_rebuild=True):
                hilos.append(threading.get_ident())
                return []

        async def _caliente(al_esperar=None):
            return False

        monkeypatch.setattr(sas, "get_indexer", lambda: _Indice())
        monkeypatch.setattr(sas, "indice_caliente_sin_congelar", _caliente)

        async def _todo():
            await cs.soportes_del_servidor("HUS0000538275", 5, 15_000_000, espera_s=5.0)
            return threading.get_ident()

        hilo_del_motor = asyncio.run(_todo())
        assert hilos and hilo_del_motor not in hilos


class TestLaPaginaLarga:
    """Hallazgo nuevo de la revisión: la página se escogía por su texto
    completo, pero a la IA le llegaban solo los primeros 5.000 caracteres."""

    @staticmethod
    def _hoja_densa() -> bytes:
        pymupdf = pytest.importorskip("pymupdf")
        notas = "".join(
            f"08:{i:02d} Enfermeria: paciente en sala, signos vitales estables, sin dolor, "
            "tolera via oral.\n"
            for i in range(70)
        )
        texto = (
            notas + "DESCRIPCION QUIRURGICA Fecha: 12/07/2026 Se realiza colecistectomia "
            "laparoscopica sin complicaciones. Cirujano DR PEREZ\n"
        )
        pdf = pymupdf.open()
        p = pdf.new_page(width=842, height=1191)  # A3, letra chica
        p.insert_textbox(pymupdf.Rect(20, 20, 822, 1171), texto, fontsize=7)
        return pdf.tobytes()

    def test_a_la_ia_le_llega_el_pedazo_donde_estan_los_terminos(self, ia):
        datos = self._hoja_densa()
        docs = asyncio.run(cs.leer_documentos([("HC.pdf", datos, cs.ORIGEN_SUBIDO)]))
        assert len(docs[0].paginas[0]) > cs.TOPE_POR_PAGINA
        assert docs[0].paginas[0].lower().find("colecistectomia") > cs.TOPE_POR_PAGINA
        ia.respuestas = [_contenido([], encontrado=False)]
        r = _preguntar(
            "¿dónde dice que se le hizo el procedimiento?", [("HC.pdf", datos, cs.ORIGEN_SUBIDO)]
        )
        enviado = ia.llamadas[0]["messages"][1]["content"]
        assert "colecistectomia laparoscopica" in enviado.lower()
        assert cs.NOTA_PEDAZO in enviado
        assert r["paginas_recortadas"] == [{"archivo": "HC.pdf", "paginas": [1]}]
        # La IA dijo que no y la página se leyó a medias: no es «no aparece».
        assert r["estado"] == cs.ESTADO_INCOMPLETO
        assert "leyó solo el pedazo" in r["respuesta"]

    def test_y_la_ia_que_lo_ve_lo_encuentra(self, ia_que_lee):
        r = _preguntar(
            "¿dónde dice que se le hizo el procedimiento?",
            [("HC.pdf", self._hoja_densa(), cs.ORIGEN_SUBIDO)],
        )
        assert r["estado"] == cs.ESTADO_ENCONTRADO
        assert r["hallazgos"][0]["cita"] == CITA_EN_LA_PAGINA


# ── Revisión en contra del 19-10 (segunda vuelta): hallazgos 18 a 24 ─────────


class TestLaDudaSeMiraEnTodaLaCita:
    """Hallazgo 18: solo se miraban las 3 palabras de antes y las 2 primeras
    de la cita. Una negación desde la tercera palabra, o escrita después de
    la cita, no contaba, y «NO REALIZADA, se cancela» salía «Comprobado»."""

    @pytest.mark.parametrize(
        "pagina,cita,alerta",
        [
            (
                "Paciente en quien no se realiza colecistectomia laparoscopica por inestabilidad.",
                "Paciente en quien no se realiza colecistectomia laparoscopica",
                "no",
            ),
            (
                "Se decide no realizar colecistectomia laparoscopica, manejo medico.",
                "Se decide no realizar colecistectomia laparoscopica",
                "no",
            ),
            (
                "Colecistectomia laparoscopica se suspende por falta de insumos en sala.",
                "Colecistectomia laparoscopica se suspende por falta de insumos",
                "suspende",
            ),
            (
                "Procedimiento: colecistectomia laparoscopica programada: NO REALIZADA, se cancela.",
                "Procedimiento: colecistectomia laparoscopica programada",
                "programada",
            ),
            # La negación DESPUÉS de la cita, en la misma frase.
            (
                "Procedimiento: colecistectomia laparoscopica de urgencia: NO REALIZADA, se cancela.",
                "Procedimiento: colecistectomia laparoscopica de urgencia",
                "NO",
            ),
            (
                "Se ordena colecistectomia laparoscopica para manana.",
                "Se ordena colecistectomia laparoscopica para manana",
                "ordena",
            ),
            # El consentimiento: «autorizo… para que me realice» no prueba que
            # se hizo.
            (
                "Yo autorizo al Dr. Perez para que me realice colecistectomia laparoscopica.",
                "para que me realice colecistectomia laparoscopica",
                "realice",
            ),
            (
                "Se autoriza colecistectomia laparoscopica por la EPS.",
                "Se autoriza colecistectomia laparoscopica por la EPS",
                "autoriza",
            ),
            # El renglón entero de la EVOLUCION de TestLaCitaSaleDeLaPagina.
            (
                "\n".join(TestLaCitaSaleDeLaPagina.EVOLUCION),
                "Paciente estable. NO se realiza colecistectomia laparoscopica",
                "NO",
            ),
        ],
    )
    def test_la_duda_dentro_o_despues_de_la_cita(self, pagina, cita, alerta):
        c = cs.ubicar_cita(cita, pagina)
        assert c is not None and c.alerta == alerta

    @pytest.mark.parametrize(
        "pagina,cita",
        [
            # «sin … ni …» es lo normal de una nota operatoria.
            (
                "Se realiza colecistectomia laparoscopica sin complicaciones ni sangrado.",
                "Se realiza colecistectomia laparoscopica sin complicaciones ni sangrado",
            ),
            (
                "Se realiza colecistectomia laparoscopica sin complicaciones ni sangrado.",
                "Se realiza colecistectomia laparoscopica",
            ),
            # El «No» de la frase siguiente es de otra cosa.
            (
                "Se realiza colecistectomia laparoscopica sin complicaciones. No se deja dren.",
                "Se realiza colecistectomia laparoscopica",
            ),
            # «No. de autorización» es un número, no un permiso.
            (
                "Autorizacion No. 778899 para colecistectomia laparoscopica",
                "Autorizacion No. 778899 para colecistectomia laparoscopica",
            ),
        ],
    )
    def test_lo_normal_no_se_pone_en_duda(self, pagina, cita):
        c = cs.ubicar_cita(cita, pagina)
        assert c is not None and c.alerta == ""

    def test_la_cita_fiel_al_papel_queda_para_revisar(self, ia):
        """Con la cita corta salía «Para revisar»; con el renglón entero (más
        fiel a la página) salía «Comprobado · Sí aparece»."""
        cita = "Paciente estable. NO se realiza colecistectomia laparoscopica"
        ia.respuestas = [_contenido([_hallazgo(archivo="EVO.pdf", pagina=1, cita=cita)])]
        r = _preguntar(
            "¿dónde dice que se le realizó el procedimiento, la fecha y el médico?",
            [("EVO.pdf", _pdf([TestLaCitaSaleDeLaPagina.EVOLUCION]), cs.ORIGEN_SUBIDO)],
        )
        assert r["estado"] == cs.ESTADO_PARA_REVISAR and r["hallazgos"] == []
        motivo = r["para_revisar"][0]["motivo"]
        assert "«NO»" in motivo and "en la cita o junto a ella" in motivo
        assert "justo antes o al comienzo" not in motivo
        assert not r["respuesta"].startswith("Sí aparece")

    def test_no_realizada_despues_de_la_cita_queda_para_revisar(self, ia):
        pagina = [
            "PROGRAMACION DE CIRUGIA",
            "Fecha: 12/07/2026",
            "Procedimiento: colecistectomia laparoscopica de urgencia: NO REALIZADA, se cancela.",
        ]
        cita = "Procedimiento: colecistectomia laparoscopica de urgencia"
        ia.respuestas = [_contenido([_hallazgo(archivo="QX.pdf", pagina=1, cita=cita)])]
        r = _preguntar(
            "¿dónde dice que se le realizó la colecistectomía?",
            [("QX.pdf", _pdf([pagina]), cs.ORIGEN_SUBIDO)],
        )
        assert r["estado"] == cs.ESTADO_PARA_REVISAR
        assert r["para_revisar"][0]["contexto_despues"].startswith(": NO REALIZADA")


class TestLosDocumentosQueNoSeLeyeron:
    """Hallazgo 19: «No aparece» aunque un PDF entero no se abrió (el 6.º
    del servidor, uno de más de 15 MB, uno dañado, uno que no es PDF, o el
    índice todavía abriéndose)."""

    PREGUNTA = "¿Dónde dice que se le hizo la colecistectomía?"
    NADA = [["EVOLUCION MEDICA", "Paciente estable, tolera via oral, sin dolor abdominal"]]

    def _r(self, ia, archivos=None, **k) -> dict:
        ia.respuestas = [_contenido([], encontrado=False)]
        return _preguntar(
            self.PREGUNTA, archivos or [("EVO.pdf", _pdf(self.NADA), cs.ORIGEN_SUBIDO)], **k
        )

    def test_el_que_no_cupo_deja_la_respuesta_incompleta_y_se_nombra(self, ia):
        r = self._r(
            ia,
            omitidos=[
                {
                    "nombre_archivo": "DQX_900006037_HUS538275.pdf",
                    "motivo": "solo caben 5 documentos por consulta",
                    "podia_tenerlo": True,
                }
            ],
        )
        assert r["estado"] == cs.ESTADO_INCOMPLETO
        assert "«DQX_900006037_HUS538275.pdf»: solo caben 5 documentos" in r["respuesta"]
        assert "no se leyó 1 documento que podía tenerlo" in r["respuesta"]
        # Ni la frase ni el aviso dicen que se leyó todo.
        assert "leyó todas las páginas" not in r["aviso"]

    @pytest.mark.parametrize(
        "motivo",
        ["pesa más de 15 MB", "no es un PDF", "no se pudo leer del servidor"],
    )
    def test_cualquier_documento_que_podia_tenerlo(self, ia, motivo):
        omitido = {"nombre_archivo": "DQX.pdf", "motivo": motivo, "podia_tenerlo": True}
        r = self._r(ia, omitidos=[omitido])
        assert r["estado"] == cs.ESTADO_INCOMPLETO and motivo in r["respuesta"]

    def test_un_omitido_sin_el_dato_cuenta_como_que_podia_tenerlo(self, ia):
        """El lado seguro: si quien llama no lo dice, cuenta."""
        r = self._r(ia, omitidos=[{"nombre_archivo": "X.pdf", "motivo": "otra razón"}])
        assert r["estado"] == cs.ESTADO_INCOMPLETO
        assert r["soportes_omitidos"][0]["podia_tenerlo"] is True

    def test_el_rips_no_la_deja_incompleta(self, ia):
        rips = {"nombre_archivo": "RIPS.json", "motivo": "no es un PDF", "podia_tenerlo": False}
        r = self._r(ia, omitidos=[rips])
        assert r["estado"] == cs.ESTADO_NO_APARECE

    def test_un_pdf_danado_al_lado_de_uno_bueno(self, ia):
        r = self._r(
            ia,
            [
                ("EVO.pdf", _pdf(self.NADA), cs.ORIGEN_SUBIDO),
                ("DQX_ROTO.pdf", b"%PDF-1.4 basura", cs.ORIGEN_SUBIDO),
            ],
        )
        assert r["estado"] == cs.ESTADO_INCOMPLETO
        assert "«DQX_ROTO.pdf»: no se pudo abrir" in r["respuesta"]
        roto = [o for o in r["soportes_omitidos"] if o["nombre_archivo"] == "DQX_ROTO.pdf"]
        assert roto[0]["podia_tenerlo"] is True

    def test_los_soportes_del_servidor_que_no_se_buscaron(self, ia):
        falta = (
            "los soportes de la factura HUS0000538275 en el servidor de radicación no se "
            "buscaron (el índice se estaba abriendo)"
        )
        r = self._r(ia, servidor_sin_leer=falta)
        assert r["estado"] == cs.ESTADO_INCOMPLETO
        assert falta in r["respuesta"]
        assert r["servidor_sin_leer"] == falta

    def test_si_lo_encuentra_igual_es_encontrado(self, ia):
        ia.respuestas = [_contenido([_hallazgo()])]
        r = _preguntar(
            PREGUNTA_DE_YESID,
            [("HEV_HUS538275.pdf", _historia_de_10_paginas(), cs.ORIGEN_SUBIDO)],
            omitidos=[{"nombre_archivo": "DQX.pdf", "motivo": "pesa más de 15 MB"}],
        )
        assert r["estado"] == cs.ESTADO_ENCONTRADO

    def test_sin_aciertos_no_dice_que_leyo_todo_si_falto_un_documento(self, ia):
        ia.respuestas = [_contenido([], encontrado=False)]
        r = _preguntar(
            "tomografia de torax con contraste",
            [("A.pdf", _pdf([RELLENO[:5]]), cs.ORIGEN_SUBIDO)],
            omitidos=[{"nombre_archivo": "TAC.pdf", "motivo": "pesa más de 15 MB"}],
        )
        assert r["estado"] == cs.ESTADO_INCOMPLETO
        assert "leyó todas las páginas con texto" not in r["aviso"]


class TestLoQueNoLeyoElServidor:
    """Hallazgo 19, del lado del servidor: cada omitido dice si podía
    tenerlo, y cuando no se buscó o no se pudo leer, se dice."""

    @pytest.fixture
    def indice(self, tmp_path, monkeypatch):
        import app.services.soportes_autodiscovery_service as sas

        def guardar(nombre, tipo, datos=None):
            p = tmp_path / nombre
            p.write_bytes(datos if datos is not None else _pdf([RELLENO[:5]]))
            return {"ruta": str(p), "tipo": tipo, "nombre_archivo": nombre}

        soportes = [
            guardar("HEV_900006037_HUS538275.pdf", "historia_clinica"),
            guardar("HAU_900006037_HUS538275.pdf", "hoja_atencion_urgencias"),
            guardar("EPI_900006037_HUS538275.pdf", "epicrisis"),
            guardar("HAM_900006037_HUS538275.pdf", "hoja_administracion_medicamentos"),
            guardar("FEV_900006037_HUS538275.pdf", "factura_electronica"),
            guardar("DQX_900006037_HUS538275.pdf", "otro", _pdf([PAGINA_QX])),
            guardar("RIPS_900006037_HUS538275.json", "rips", b"{}"),
            guardar("FEV_900006037_HUS538275.xml", "factura_electronica", b"<xml/>"),
            guardar("ESCANEO_HUS538275.tif", "otro", b"II*\x00"),
        ]

        class _Indice:
            def lookup(self, factura, auto_rebuild=True):
                return list(soportes)

        async def _caliente(al_esperar=None):
            return False

        monkeypatch.setattr(sas, "get_indexer", lambda: _Indice())
        monkeypatch.setattr(sas, "_indexer_singleton", _Indice())
        monkeypatch.setattr(sas, "indice_caliente_sin_congelar", _caliente)
        return soportes

    def _traer(self, cupo=10, max_bytes=15_000_000):
        return asyncio.run(cs.soportes_del_servidor("HUS0000538275", cupo, max_bytes, 10.0))

    def test_cada_omitido_dice_si_podia_tenerlo(self, indice):
        s = self._traer()
        podia = {o["nombre_archivo"]: o["podia_tenerlo"] for o in s["omitidos"]}
        assert podia == {
            # El 6.º PDF: la descripción quirúrgica no cupo.
            "DQX_900006037_HUS538275.pdf": True,
            "RIPS_900006037_HUS538275.json": False,
            # La factura en XML es la de la DIAN.
            "FEV_900006037_HUS538275.xml": False,
            # Un escaneado guardado como imagen sí puede tenerlo.
            "ESCANEO_HUS538275.tif": True,
        }
        assert s["sin_leer"] == ""

    def test_con_el_cupo_lleno_tambien(self, indice):
        s = self._traer(cupo=0)
        podia = {o["nombre_archivo"]: o["podia_tenerlo"] for o in s["omitidos"]}
        assert podia["HEV_900006037_HUS538275.pdf"] is True
        assert podia["RIPS_900006037_HUS538275.json"] is False

    def test_el_que_pesa_mucho_podia_tenerlo(self, indice):
        s = self._traer(max_bytes=10)
        pesados = [o for o in s["omitidos"] if "15 MB" in o["motivo"]]
        assert pesados and all(o["podia_tenerlo"] for o in pesados)

    def test_el_indice_que_se_esta_abriendo_lo_dice_como_falta(self, monkeypatch):
        import app.services.soportes_autodiscovery_service as sas

        async def _eterno(al_esperar=None):
            await asyncio.sleep(60)

        monkeypatch.setattr(sas, "indice_caliente_sin_congelar", _eterno)
        monkeypatch.setattr(sas, "_indexer_singleton", None)
        s = asyncio.run(cs.soportes_del_servidor("HUS0000538275", 10, 15_000_000, espera_s=2.0))
        assert "se está abriendo" in s["aviso"]
        assert "no se buscaron" in s["sin_leer"] and "HUS0000538275" in s["sin_leer"]

    def test_el_indice_caido_lo_dice_como_falta(self, monkeypatch):
        import app.services.soportes_autodiscovery_service as sas

        class _Roto:
            def lookup(self, factura, auto_rebuild=True):
                raise OSError("sin red")

        async def _caliente(al_esperar=None):
            return False

        monkeypatch.setattr(sas, "get_indexer", lambda: _Roto())
        monkeypatch.setattr(sas, "indice_caliente_sin_congelar", _caliente)
        s = asyncio.run(cs.soportes_del_servidor("HUS0000538275", 10, 15_000_000, espera_s=2.0))
        assert "No se pudo consultar" in s["aviso"] and s["sin_leer"]


# Lo mismo con otras palabras que la lista de sinónimos médicos no tiene (la
# vacuna de tétanos y difteria del adulto se anota «Td adulto»). Desde P-86
# (09-12-2026) el «toxoide tetánico» ya se encuentra; el aviso de las páginas
# sin ver se sigue probando con lo que la lista no cubre.
OTRAS_PALABRAS_FUERA_DE_LA_LISTA = "Se administra Td adulto 0.5 ml IM en deltoides izquierdo"


def _historia_p86(
    otras_palabras: str = "Se administra toxoide tetanico 0.5 ml IM en deltoides izquierdo",
) -> bytes:
    """El caso de P-86: 12 páginas que no caben enteras; la pág. 2 dice
    «vacunación» y la pág. 10, «toxoide tetánico» (lo mismo con otras
    palabras), o lo que se le pase."""
    rell = [
        f"Nota de evolucion: paciente en manejo por cirugia general, renglon {i} sin novedad"
        for i in range(45)
    ]
    paginas: list[list[str] | None] = [rell[:] for _ in range(12)]
    paginas[1] = [
        "HISTORIA CLINICA - ANTECEDENTES",
        "Inmunizaciones: refiere vacunacion completa para la edad",
    ] + rell[:40]
    paginas[9] = ["NOTA DE ENFERMERIA", otras_palabras] + rell[:40]
    return _pdf(paginas)


class TestLasQueLoDicenConOtrasPalabras:
    """Hallazgo 20 (P-86): las páginas que no traen las palabras de la
    pregunta nunca contaban como no leídas, y salía «No aparece».

    Desde el 09-12-2026 la pág. 10 de estas pruebas dice «Td adulto» y no
    «toxoide tetánico»: lo segundo ya lo encuentra la lista de sinónimos
    médicos (`test_los_sinonimos_medicos.py`), y el aviso se sigue probando
    con lo que la lista no tiene."""

    PREGUNTA = "¿Dónde se aplicó la vacuna antitetánica?"

    def test_el_cupo_que_sobra_se_llena_con_las_demas(self):
        docs = asyncio.run(
            cs.leer_documentos(
                [("HC.pdf", _historia_p86(OTRAS_PALABRAS_FUERA_DE_LA_LISTA), cs.ORIGEN_SUBIDO)]
            )
        )
        sel = cs.escoger_paginas(docs, self.PREGUNTA)
        assert sel.hubo_aciertos and {(0, 0), (0, 1), (0, 2)} <= set(sel.elegidas)
        assert len(sel.elegidas) > 3  # antes iban solo la candidata y sus vecinas
        assert len(cs.armar_texto(docs, sel)) <= cs.TOPE_TEXTO
        assert (0, 9) in sel.sin_ver
        assert set(sel.elegidas).isdisjoint(sel.sin_ver)
        assert len(sel.elegidas) + len(sel.sin_ver) + len(sel.por_fuera) == 12

    def test_si_quedan_paginas_sin_ver_es_incompleto_y_lo_dice(self, ia):
        ia.respuestas = [_contenido([], encontrado=False)]
        r = _preguntar(
            self.PREGUNTA,
            [("HC.pdf", _historia_p86(OTRAS_PALABRAS_FUERA_DE_LA_LISTA), cs.ORIGEN_SUBIDO)],
        )
        assert r["estado"] == cs.ESTADO_INCOMPLETO
        assert r["respuesta"] != cs.NO_APARECE
        sin_ver = r["paginas_sin_ver_otras_palabras"]
        assert sin_ver and sin_ver[0]["archivo"] == "HC.pdf" and 10 in sin_ver[0]["paginas"]
        assert "con otras palabras" in r["respuesta"]
        assert "«HC.pdf», págs." in r["respuesta"]
        assert r["paginas_enviadas"] + len(sin_ver[0]["paginas"]) == 12

    def test_la_historia_de_10_paginas_que_no_cabe_ya_no_es_no_aparece(self, ia):
        """Lo que fijaba test_si_la_ia_leyo_todo_lo_que_lo_nombra_si_dice_no_aparece."""
        ia.respuestas = [_contenido([], encontrado=False)]
        r = _preguntar(
            PREGUNTA_DE_YESID, [("HEV.pdf", _historia_de_10_paginas(), cs.ORIGEN_SUBIDO)]
        )
        assert r["estado"] == cs.ESTADO_INCOMPLETO
        assert r["paginas_sin_ver_otras_palabras"] == [
            {"archivo": "HEV.pdf", "paginas": [4, 8, 9, 10]}
        ]

    def test_lo_que_se_llena_va_entero(self):
        """De una página que no nombra lo preguntado no hay «pedazo donde se
        nombra»: o va entera o queda sin ver. Cambió a propósito (revisión c
        del 19-10, hallazgo 13): la larga va entera si cabe en lo que queda
        del cupo; antes quedaba sin ver aunque sobrara casi todo."""
        larga = [f"renglon {i} " + "x" * 90 for i in range(70)]  # más de TOPE_POR_PAGINA
        docs = _docs([larga, RELLENO[:5], RELLENO[:5], PAGINA_QX])
        assert len(docs[0].paginas[0]) > cs.TOPE_POR_PAGINA
        sel = cs.escoger_paginas(docs, PREGUNTA_DE_YESID)
        assert sel.elegidas == [(0, 0), (0, 1), (0, 2), (0, 3)]
        assert sel.pedazos[(0, 0)] == docs[0].paginas[0].strip()
        assert sel.recortadas == [] and sel.sin_ver == []
        # Si no cabe en lo que queda del cupo, queda sin ver: nunca un pedazo.
        sel = cs.escoger_paginas(docs, PREGUNTA_DE_YESID, tope=3_000)
        assert sel.elegidas == [(0, 1), (0, 2), (0, 3)]
        assert sel.recortadas == [] and sel.sin_ver == [(0, 0)]


def _escaneada_con_marco(encabezado: list[str], pie: list[str], paginas: int = 3) -> bytes:
    """El escáner de gestión documental: cada hoja es una imagen y, encima,
    un encabezado y un pie de texto."""
    pymupdf = pytest.importorskip("pymupdf")
    pdf = pymupdf.open()
    for k in range(1, paginas + 1):
        p = pdf.new_page()
        imagen = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 60, 80), 0)
        imagen.clear_with(230)
        p.insert_image(pymupdf.Rect(0, 60, p.rect.width, p.rect.height - 60), pixmap=imagen)
        y = 15
        for linea in encabezado:
            p.insert_text((20, y), linea, fontsize=7)
            y += 10
        y = p.rect.height - 40
        for linea in pie:
            p.insert_text((20, y), linea.format(k=k), fontsize=7)
            y += 10
    return pdf.tobytes()


ENCABEZADO_LARGO = [
    "E.S.E. HOSPITAL UNIVERSITARIO DE SANTANDER  NIT 900006037-4  HISTORIA CLINICA - DESCRIPCION "
    "QUIRURGICA",
    "Paciente: JOSEFINA ARDILA PEREZ  Documento: CC 63333333  EPS: NUEVA EPS SA  Regimen: "
    "CONTRIBUTIVO",
    "Servicio: CIRUGIA GENERAL  Cama: 405B  Ingreso: 3454545  Fecha ingreso: 10/07/2026",
]
PIE_LARGO = [
    "Medico tratante: JUAN CARLOS PEREZ GOMEZ  Especialidad: CIRUGIA GENERAL",
    "Documento digitalizado por gestion documental  Radicado 2026-000123  Impreso por CARTERA01  "
    "Pagina {k} de 3",
]


def _fondo_con_texto(caja: tuple[float, float, float, float], lineas: list[str]) -> bytes:
    """Una página toda tapada por una imagen, con texto encima en `caja`."""
    pymupdf = pytest.importorskip("pymupdf")
    pdf = pymupdf.open()
    p = pdf.new_page()
    imagen = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 60, 80), 0)
    imagen.clear_with(240)
    p.insert_image(p.rect, pixmap=imagen)
    p.insert_textbox(pymupdf.Rect(*caja), "\n".join(lineas), fontsize=9)
    return pdf.tobytes()


class TestLaEscaneadaConEncabezadoYPieLargos:
    """Hallazgo 21: con 300 letras o más de encabezado y pie, la escaneada
    contaba como leída y salía «No aparece»."""

    PREGUNTA = "¿Dónde dice que se le hizo la colecistectomía y qué cirujano?"

    def test_el_marco_pasa_de_300_letras(self):
        pymupdf = pytest.importorskip("pymupdf")
        with pymupdf.open(stream=_escaneada_con_marco(ENCABEZADO_LARGO, PIE_LARGO)) as pdf:
            assert cs._letras(pdf[0].get_text()) >= cs.MAX_LETRAS_ESCANEADA

    def test_cuenta_como_escaneada(self, ia):
        datos = _escaneada_con_marco(ENCABEZADO_LARGO, PIE_LARGO)
        r = _preguntar(self.PREGUNTA, [("DQX_ESCANEADA.pdf", datos, cs.ORIGEN_SUBIDO)])
        assert r["paginas_sin_texto"] == [{"archivo": "DQX_ESCANEADA.pdf", "paginas": [1, 2, 3]}]
        assert r["estado"] == cs.ESTADO_SIN_RESPUESTA and ia.llamadas == []
        assert "escaneados" in r["respuesta"]

    def test_el_sello_encima_de_una_imagen_de_toda_la_hoja_tambien(self):
        """El escáner que deja la imagen de toda la hoja y el sello de texto
        encima de ella, arriba y abajo."""
        datos = _fondo_con_texto((20, 10, 580, 100), ENCABEZADO_LARGO + PIE_LARGO)
        docs = asyncio.run(cs.leer_documentos([("ESC.pdf", datos, cs.ORIGEN_SUBIDO)]))
        assert docs[0].letras[0] >= cs.MAX_LETRAS_ESCANEADA
        assert docs[0].escaneadas == {1}

    def test_al_lado_de_una_de_texto_es_incompleto(self, ia):
        ia.respuestas = [_contenido([], encontrado=False)]
        r = _preguntar(
            self.PREGUNTA,
            [
                ("EVO.pdf", _pdf([RELLENO[:10]]), cs.ORIGEN_SUBIDO),
                ("DQX.pdf", _escaneada_con_marco(ENCABEZADO_LARGO, PIE_LARGO), cs.ORIGEN_SUBIDO),
            ],
        )
        assert r["estado"] == cs.ESTADO_INCOMPLETO
        assert "parecen escaneadas" in r["respuesta"]

    def test_un_formato_con_fondo_de_imagen_y_el_texto_en_el_cuerpo_no_es_escaneado(self):
        """El formato con el logo de fondo: la imagen tapa la hoja, pero el
        texto está en el cuerpo de la página."""
        lineas = [f"Nota de evolucion: paciente estable, tolera via oral {i}" for i in range(12)]
        datos = _fondo_con_texto((40, 250, 560, 600), lineas)
        docs = asyncio.run(cs.leer_documentos([("NOTA.pdf", datos, cs.ORIGEN_SUBIDO)]))
        assert docs[0].letras[0] >= cs.MAX_LETRAS_ESCANEADA
        assert docs[0].escaneadas == set() and docs[0].con_texto(0)

    def test_un_escaneado_con_ocr_si_se_lee(self):
        """El texto del OCR va encima de la imagen, en toda la hoja."""
        datos = _fondo_con_texto((40, 40, 560, 800), RELLENO)
        docs = asyncio.run(cs.leer_documentos([("OCR.pdf", datos, cs.ORIGEN_SUBIDO)]))
        assert docs[0].escaneadas == set() and docs[0].con_texto(0)


class TestLaFechaDeLaPaginaPorSuValor:
    """Hallazgo 22: la fecha escrita de otra forma («12 de julio de 2026»
    contra «12/07/2026») se borraba y la tarjeta decía «no aparece en esa
    página»."""

    PAGINA = "\n".join(
        [
            "DESCRIPCION QUIRURGICA",
            "Fecha: 12/07/2026  Hora: 08:40",
            "Cirujano: DR. JUAN CARLOS PEREZ GOMEZ  Registro medico 12345",
            "Se realiza colecistectomia laparoscopica sin complicaciones.",
            "Sangrado escaso.",
        ]
    )

    @pytest.mark.parametrize(
        "fecha", ["12 de julio de 2026", "2026-07-12", "12/07/26", "12 jul 2026", "12/7/2026"]
    )
    def test_la_misma_fecha_escrita_de_otra_forma_sale_como_en_la_pagina(self, fecha):
        assert cs.ubicar_fecha(fecha, self.PAGINA) == "12/07/2026"

    @pytest.mark.parametrize("fecha", ["13 de julio de 2026", "2026-12-07", "12/07/2025"])
    def test_otra_fecha_no(self, fecha):
        assert cs.ubicar_fecha(fecha, self.PAGINA) == ""

    def test_la_fecha_en_letras_de_la_pagina(self):
        pagina = "Fecha de la cirugia: 12 de Julio de 2026"
        assert cs.ubicar_fecha("12/07/2026", pagina) == "12 de Julio de 2026"

    def _h(self, fecha: str, medico: str) -> dict:
        comp = cs.comprobar_hallazgos(
            [
                {
                    "archivo": "DQX.pdf",
                    "pagina": 1,
                    "fecha": fecha,
                    "medico": medico,
                    "cita": "Se realiza colecistectomia laparoscopica sin complicaciones",
                }
            ],
            [_doc("DQX.pdf", [self.PAGINA])],
        )
        return comp.hallazgos[0]

    def test_dice_si_la_ia_lo_dio_y_no_se_pudo_comprobar(self):
        h = self._h("01/01/2020", "Dr. Pérez")
        assert h["fecha"] == "" and h["fecha_sin_comprobar"] is True
        assert h["medico"] == "" and h["medico_sin_comprobar"] is True

    @pytest.mark.parametrize(
        "fecha,medico", [("", ""), ("no registra", "No aparece"), ("N/A", "-")]
    )
    def test_o_si_la_ia_no_lo_dio(self, fecha, medico):
        h = self._h(fecha, medico)
        assert h["fecha_sin_comprobar"] is False and h["medico_sin_comprobar"] is False

    def test_lo_comprobado_no_queda_sin_comprobar(self):
        h = self._h("12 de julio de 2026", "Juan Carlos Pérez Gómez")
        assert h["fecha"] == "12/07/2026" and h["fecha_sin_comprobar"] is False
        assert h["medico"] == "DR. JUAN CARLOS PEREZ GOMEZ" and h["medico_sin_comprobar"] is False

    def test_el_contexto_de_antes_no_parte_la_fecha(self):
        """Contaba 80 letras hacia atrás y mostraba «2026 Hora: 08:40 …»."""
        antes = self._h("", "")["contexto_antes"]
        assert antes.startswith("12/07/2026"), antes

    @pytest.mark.parametrize("relleno", range(25, 85))
    def test_ni_una_hora_ni_un_codigo(self, relleno):
        """Con cada largo de relleno, las 80 letras de antes caen en otro
        punto del renglón: nunca a mitad de la fecha, la hora o el código."""
        pagina = (
            "Ingreso 10/07/2026 Hora 08:40 RM HUS0000538275 " + "y" * relleno + "\n"
            "Se realiza colecistectomia laparoscopica sin complicaciones."
        )
        ws = cs.palabras(pagina)
        c = cs.ubicar_cita("Se realiza colecistectomia laparoscopica", pagina, ws)
        antes, _, despues = cs._con_contexto(pagina, ws, c)
        enteras = pagina.split()
        assert not antes or antes.split(" ", 1)[0] in enteras, antes
        assert not despues or despues.rsplit(" ", 1)[-1] in enteras, despues


class TestElPdfConClave:
    """Hallazgo 24: un PDF con clave de apertura se decía «sin texto (parecen
    escaneadas)», no «no se pudo abrir: tiene clave»."""

    PREGUNTA = "¿Dónde dice que se le hizo la colecistectomía?"

    @staticmethod
    def _con_clave() -> bytes:
        pymupdf = pytest.importorskip("pymupdf")
        d = pymupdf.open(stream=_pdf([PAGINA_QX, RELLENO[:5]]), filetype="pdf")
        return d.tobytes(
            encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="clave123", owner_pw="dueno456"
        )

    def test_solo_se_dice_que_tiene_clave(self, ia):
        r = _preguntar(self.PREGUNTA, [("DQX_CON_CLAVE.pdf", self._con_clave(), cs.ORIGEN_SUBIDO)])
        assert ia.llamadas == []
        assert r["paginas_sin_texto"] == []
        assert r["respuesta"] == "Ninguno de los PDF se pudo abrir."
        o = r["soportes_omitidos"][0]
        assert o["nombre_archivo"] == "DQX_CON_CLAVE.pdf" and "tiene clave" in o["motivo"]
        assert o["podia_tenerlo"] is True
        assert "escanead" not in json.dumps(r, ensure_ascii=False)

    def test_al_lado_de_uno_normal_es_incompleto_por_la_clave(self, ia):
        ia.respuestas = [_contenido([], encontrado=False)]
        r = _preguntar(
            self.PREGUNTA,
            [
                ("EVO.pdf", _pdf([RELLENO[:5]]), cs.ORIGEN_SUBIDO),
                ("DQX_CON_CLAVE.pdf", self._con_clave(), cs.ORIGEN_SUBIDO),
            ],
        )
        assert r["estado"] == cs.ESTADO_INCOMPLETO
        assert "tiene clave" in r["respuesta"] and "escaneadas" not in r["respuesta"]
        assert r["paginas_sin_texto"] == []

    def test_con_solo_clave_de_propietario_se_lee(self):
        pymupdf = pytest.importorskip("pymupdf")
        d = pymupdf.open(stream=_pdf([PAGINA_QX]), filetype="pdf")
        datos = d.tobytes(
            encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="dueno456", permissions=0
        )
        docs = asyncio.run(cs.leer_documentos([("QX.pdf", datos, cs.ORIGEN_SUBIDO)]))
        assert docs[0].abierto and "colecistectomia" in docs[0].planas[0]


# ── Revisión en contra c del 19-10 (tercera ronda) ──────────────────────────
# Estas reglas (escaneada, duda, «podía tenerlo») van por su tercera ronda:
# las clases de arriba (rondas 1 y 2) siguen corriendo junto con estas, para
# que un arreglo no tumbe otro.

NOTA_CORTA = [
    "HOSPITAL UNIVERSITARIO DE SANTANDER - DESCRIPCION QUIRURGICA",
    "Paciente: XXXX  Historia: 123456  Fecha: 12/07/2026",
    "Procedimiento realizado: COLECISTECTOMIA LAPAROSCOPICA",
    "Se realiza colecistectomia laparoscopica sin complicaciones, sangrado minimo.",
    "Se extrae vesicula por puerto umbilical. Hemostasia adecuada. Cierre por planos.",
    "Diagnostico postoperatorio: colelitiasis. Plan: traslado a recuperacion, analgesia.",
]
FIRMA = ["DR. JUAN CARLOS PEREZ GOMEZ", "Cirujano general - RM 123456"]
INFORME_ARRIBA = [
    "INFORME DE COLONOSCOPIA - HOSPITAL UNIVERSITARIO DE SANTANDER",
    "Paciente: XXXX Historia 123456 Fecha 12/07/2026",
    "Medico: DR. JUAN CARLOS PEREZ GOMEZ - Gastroenterologo",
    "Indicacion: sangrado digestivo bajo. Preparacion adecuada Boston 8.",
    "Sedacion: propofol por anestesiologia. Equipo: Olympus CF-HQ190.",
]
INFORME_ABAJO = [
    "Hallazgos: se realiza polipectomia con asa fria de polipo sesil de 8 mm en colon sigmoide.",
    "Conclusion: colonoscopia total con polipectomia. Se envia a patologia.",
]
FOTOS = [(20, 200, 297, 450), (298, 200, 575, 450), (20, 451, 297, 700), (298, 451, 575, 700)]


def _texto_sobre_imagen(
    arriba: list[str],
    abajo: list[str],
    *,
    fondo: bool = True,
    fotos: list[tuple[int, int, int, int]] | None = None,
) -> bytes:
    """Una página de TEXTO con una imagen grande: un membrete de toda la hoja
    (`fondo`) o fotos en el medio (`fotos`); la nota (o el encabezado) arriba
    y la firma (o la conclusión) abajo. El cuerpo de la página no tiene
    texto: así salía «escaneada»."""
    pymupdf = pytest.importorskip("pymupdf")
    pdf = pymupdf.open()
    p = pdf.new_page(width=595, height=842)
    imagen = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 60, 80), 0)
    imagen.clear_with(245)
    if fondo:
        p.insert_image(p.rect, pixmap=imagen, overlay=False)
    for caja in fotos or []:
        p.insert_image(pymupdf.Rect(*caja), pixmap=imagen, keep_proportion=False)
    for k, linea in enumerate(arriba):
        p.insert_text((40, 110 + 14 * k), linea, fontsize=10)
    for k, linea in enumerate(abajo):
        p.insert_text((40, 720 + 14 * k), linea, fontsize=10)
    return pdf.tobytes()


def _girada(datos: bytes, grados: int) -> bytes:
    pymupdf = pytest.importorskip("pymupdf")
    pdf = pymupdf.open(stream=datos, filetype="pdf")
    for p in pdf:
        p.set_rotation(grados)
    return pdf.tobytes()


def _marco_medido(encabezado: int, pie: int, puntos: int) -> bytes:
    """El marco del escáner de gestión documental: la hoja es una imagen y,
    encima, `encabezado` renglones arriba y `pie` abajo, de `puntos`."""
    pymupdf = pytest.importorskip("pymupdf")
    pdf = pymupdf.open()
    p = pdf.new_page(width=595, height=842)
    imagen = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 60, 80), 0)
    imagen.clear_with(230)
    p.insert_image(p.rect, pixmap=imagen)
    renglon = (
        "Paciente: MARIA FERNANDA LOPEZ RUIZ CC 1098765432 EPS NUEVA EPS Servicio CIRUGIA "
        "GENERAL Cama 412"
    )
    for k in range(encabezado):
        p.insert_text((20, 15 + k * puntos * 1.25), renglon, fontsize=puntos)
    for k in range(pie):
        p.insert_text((20, 827 - (pie - 1 - k) * puntos * 1.25), renglon, fontsize=puntos)
    return pdf.tobytes()


def _leida(nombre: str, datos: bytes) -> cs.Documento:
    return asyncio.run(cs.leer_documentos([(nombre, datos, cs.ORIGEN_SUBIDO)]))[0]


class TestLaPaginaDeTextoConUnaImagenGrande:
    """Revisión c, hallazgo 8: una nota corta impresa sobre un membrete de
    toda la hoja, o un informe con fotos en el medio, tienen el texto arriba
    y abajo, como el marco del escáner, y salían «escaneadas»: la IA nunca
    veía la nota y la tarjeta decía que la página no tiene texto. Lo que las
    separa es cuánto de la hoja cubre su texto."""

    PREGUNTA = "¿Dónde dice que se le realizó la colecistectomía, la fecha y el médico?"

    def test_la_nota_sobre_un_membrete_de_toda_la_hoja_no_es_escaneada(self):
        doc = _leida("DQX.pdf", _texto_sobre_imagen(NOTA_CORTA, FIRMA))
        assert doc.letras[0] >= cs.MAX_LETRAS_ESCANEADA
        assert doc.escaneadas == set() and doc.con_texto(0)

    def test_con_la_firma_pegada_a_la_nota_tampoco(self):
        doc = _leida("DQX.pdf", _texto_sobre_imagen(NOTA_CORTA + [""] + FIRMA, []))
        assert doc.escaneadas == set() and doc.con_texto(0)

    def test_el_informe_con_fotos_en_el_medio_no_es_escaneado(self):
        datos = _texto_sobre_imagen(INFORME_ARRIBA, INFORME_ABAJO, fondo=False, fotos=FOTOS)
        pymupdf = pytest.importorskip("pymupdf")
        with pymupdf.open(stream=datos) as pdf:
            assert cs._tapado_por_imagenes(pdf[0]) > cs.MIN_TAPADO_POR_IMAGEN
        doc = _leida("COLONOSCOPIA.pdf", datos)
        assert doc.letras[0] >= cs.MAX_LETRAS_ESCANEADA
        assert doc.escaneadas == set() and doc.con_texto(0)

    def test_la_ia_ve_la_nota_y_la_encuentra(self, ia):
        cita = "Se realiza colecistectomia laparoscopica sin complicaciones"
        ia.respuestas = [_contenido([_hallazgo(archivo="DQX.pdf", pagina=1, cita=cita)])]
        r = _preguntar(
            self.PREGUNTA, [("DQX.pdf", _texto_sobre_imagen(NOTA_CORTA, FIRMA), "subido")]
        )
        assert r["paginas_sin_texto"] == []
        assert r["estado"] == cs.ESTADO_ENCONTRADO, r["respuesta"]
        assert "colecistectomia" in ia.llamadas[0]["messages"][1]["content"]
        assert r["respuesta"].startswith("Sí aparece en «DQX.pdf», pág. 1 del archivo")

    @pytest.mark.parametrize(
        "encabezado,pie,puntos",
        [(3, 2, 7), (3, 2, 8), (3, 2, 9), (4, 1, 9), (4, 2, 8), (5, 1, 8), (5, 2, 8)],
    )
    def test_el_marco_del_escaner_sigue_siendo_escaneada(self, encabezado, pie, puntos):
        """El lado del umbral que no se puede perder (ronda 2, hallazgo 21): el
        encabezado y el pie de gestión documental, medidos."""
        doc = _leida("ESC.pdf", _marco_medido(encabezado, pie, puntos))
        assert doc.letras[0] >= cs.MAX_LETRAS_ESCANEADA
        assert doc.escaneadas == {1}


class TestLaPaginaGirada:
    """Revisión c, hallazgo 14: con /Rotate 90 o 270, el alto y el área se
    medían en la página girada y las palabras y las imágenes venían sin
    girar: la misma página pasaba de «de texto» a «escaneada»."""

    @staticmethod
    def _pagina() -> bytes:
        pymupdf = pytest.importorskip("pymupdf")
        pdf = pymupdf.open()
        p = pdf.new_page(width=595, height=842)
        imagen = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 60, 80), 0)
        imagen.clear_with(245)
        p.insert_image(p.rect, pixmap=imagen, overlay=False)
        for k in range(18):
            p.insert_text(
                (40, 470 + 18 * k),
                f"Renglon {k}: se realiza colecistectomia laparoscopica, evolucion estable.",
                fontsize=9,
            )
        return pdf.tobytes()

    @pytest.mark.parametrize("grados", [0, 90, 180, 270])
    def test_girada_sigue_siendo_de_texto(self, grados):
        doc = _leida("HC.pdf", _girada(self._pagina(), grados))
        assert doc.escaneadas == set() and doc.con_texto(0)

    @pytest.mark.parametrize("grados", [90, 270])
    def test_el_escaneado_girado_sigue_siendo_escaneado(self, grados):
        datos = _girada(_escaneada_con_marco(ENCABEZADO_LARGO, PIE_LARGO, paginas=1), grados)
        doc = _leida("ESC.pdf", datos)
        assert doc.letras[0] >= cs.MAX_LETRAS_ESCANEADA
        assert doc.escaneadas == {1}


class TestElCampoDeAbajoNoTumbaLaCita:
    """Revisión c, hallazgo 9: en una descripción quirúrgica por campos, el
    «No» de «Complicaciones: No» (o «Cama No: 305») en el renglón de abajo
    ponía en duda una cita verdadera."""

    @pytest.mark.parametrize(
        "pagina,cita",
        [
            (
                "DESCRIPCION QUIRURGICA\nHallazgos: vesicula escleroatrofica\n"
                "Descripcion: se realiza colecistectomia laparoscopica con tecnica americana\n"
                "Complicaciones: No\nSangrado: 50 cc\n",
                "se realiza colecistectomia laparoscopica con tecnica americana",
            ),
            (
                "PROCEDIMIENTO REALIZADO: COLECISTECTOMIA POR LAPAROSCOPIA\nCOMPLICACIONES: NO\n"
                "TIPO DE ANESTESIA: GENERAL\n",
                "PROCEDIMIENTO REALIZADO: COLECISTECTOMIA POR LAPAROSCOPIA",
            ),
            (
                "Se realiza colecistectomia laparoscopica sin complicaciones\nCama No: 305\n",
                "Se realiza colecistectomia laparoscopica sin complicaciones",
            ),
            # «No: 305» es un número, también en el mismo renglón.
            (
                "Se realiza colecistectomia laparoscopica en sala Cama No: 305",
                "Se realiza colecistectomia laparoscopica",
            ),
        ],
    )
    def test_el_rotulo_de_otro_campo_corta(self, pagina, cita):
        c = cs.ubicar_cita(cita, pagina)
        assert c is not None and c.alerta == ""

    @pytest.mark.parametrize(
        "pagina,cita,alerta",
        [
            # Un renglón cualquiera no corta: el texto en mayúsculas parte la
            # frase donde le cabe (ronda 2, hallazgo 18).
            (
                "PROCEDIMIENTO: COLECISTECTOMIA LAPAROSCOPICA DE URGENCIA\nNO REALIZADA, SE CANCELA.",
                "PROCEDIMIENTO: COLECISTECTOMIA LAPAROSCOPICA DE URGENCIA",
                "NO",
            ),
            (
                "Procedimiento: colecistectomia laparoscopica de urgencia:\nNO REALIZADA, se cancela.",
                "Procedimiento: colecistectomia laparoscopica de urgencia",
                "NO",
            ),
            # Las palabras del rótulo sí se miran: «NO REALIZADA:» no es el
            # valor de otro campo.
            (
                "PROCEDIMIENTO: COLECISTECTOMIA LAPAROSCOPICA DE URGENCIA\n"
                "NO REALIZADA: FALTA DE SALA",
                "PROCEDIMIENTO: COLECISTECTOMIA LAPAROSCOPICA DE URGENCIA",
                "NO",
            ),
            (
                "Se realiza colecistectomia laparoscopica total\nSuspendida: por falta de sala",
                "Se realiza colecistectomia laparoscopica total",
                "Suspendida",
            ),
            # Sin rótulo, el renglón de abajo puede ser de la misma frase: el
            # lado seguro es «para revisar».
            (
                "Se realiza colecistectomia laparoscopica sin complicaciones\n"
                "Pendiente reporte de patologia\n",
                "Se realiza colecistectomia laparoscopica sin complicaciones",
                "Pendiente",
            ),
        ],
    )
    def test_lo_que_no_es_otro_campo_sigue_contando(self, pagina, cita, alerta):
        c = cs.ubicar_cita(cita, pagina)
        assert c is not None and c.alerta == alerta

    def test_de_punta_a_punta_sale_comprobado(self, ia):
        pagina = [
            "DESCRIPCION QUIRURGICA",
            "Fecha: 12/07/2026",
            "Cirujano: DR. JUAN CARLOS PEREZ GOMEZ",
            "Descripcion: se realiza colecistectomia laparoscopica con tecnica americana",
            "Complicaciones: No",
            "Sangrado: 50 cc",
        ]
        cita = "se realiza colecistectomia laparoscopica con tecnica americana"
        ia.respuestas = [_contenido([_hallazgo(archivo="DQX.pdf", pagina=1, cita=cita)])]
        r = _preguntar(
            "¿Dónde dice que se le hizo la colecistectomía?",
            [("DQX.pdf", _pdf([pagina]), cs.ORIGEN_SUBIDO)],
        )
        assert r["estado"] == cs.ESTADO_ENCONTRADO and r["para_revisar"] == []


class TestSinRealizarSiEsDuda:
    """Revisión c, hallazgo 11: dentro de la cita «sin» nunca contaba, y «se
    da de alta SIN REALIZAR la colecistectomía» salía «Comprobado · Sí
    aparece». El «sin» que no cuenta es el de «sin complicaciones»."""

    @pytest.mark.parametrize(
        "pagina,cita,alerta",
        [
            (
                "EPICRISIS: paciente quien se da de alta sin realizar colecistectomia "
                "laparoscopica por falta de sala.",
                "se da de alta sin realizar colecistectomia laparoscopica",
                "sin realizar",
            ),
            (
                "Se da de alta SIN REALIZARSE colecistectomia laparoscopica por falta de sala.",
                "Se da de alta SIN REALIZARSE colecistectomia laparoscopica",
                "SIN REALIZARSE",
            ),
            (
                "Egresa sin practicar colecistectomia laparoscopica por decision del paciente.",
                "Egresa sin practicar colecistectomia laparoscopica",
                "sin practicar",
            ),
            (
                "Egresa sin haber realizado colecistectomia laparoscopica por falta de sala.",
                "Egresa sin haber realizado colecistectomia laparoscopica",
                "sin haber realizado",
            ),
        ],
    )
    def test_sin_hacer_el_procedimiento_es_duda(self, pagina, cita, alerta):
        c = cs.ubicar_cita(cita, pagina)
        assert c is not None and c.alerta == alerta

    @pytest.mark.parametrize(
        "pagina,cita",
        [
            (
                "Se realiza colecistectomia laparoscopica sin presentar complicaciones.",
                "Se realiza colecistectomia laparoscopica sin presentar complicaciones",
            ),
            (
                "Se realiza colecistectomia laparoscopica sin complicaciones ni sangrado.",
                "Se realiza colecistectomia laparoscopica sin complicaciones ni sangrado",
            ),
            (
                "Se realiza colecistectomia laparoscopica sin novedad, se deja dren.",
                "Se realiza colecistectomia laparoscopica sin novedad",
            ),
        ],
    )
    def test_sin_complicaciones_sigue_sin_contar(self, pagina, cita):
        c = cs.ubicar_cita(cita, pagina)
        assert c is not None and c.alerta == ""

    def test_de_punta_a_punta_queda_para_revisar(self, ia):
        pagina = [
            "EPICRISIS",
            "Fecha: 12/07/2026",
            "Paciente quien se da de alta sin realizar colecistectomia laparoscopica.",
            "DR. JUAN CARLOS PEREZ GOMEZ RM 12345",
        ]
        cita = "se da de alta sin realizar colecistectomia laparoscopica"
        ia.respuestas = [_contenido([_hallazgo(archivo="EPI.pdf", pagina=1, cita=cita)])]
        r = _preguntar(
            "¿Dónde dice que se le hizo la colecistectomía?",
            [("EPI.pdf", _pdf([pagina]), cs.ORIGEN_SUBIDO)],
        )
        assert r["estado"] == cs.ESTADO_PARA_REVISAR and r["hallazgos"] == []
        assert "«sin realizar»" in r["para_revisar"][0]["motivo"]
        assert not r["respuesta"].startswith("Sí aparece")


class TestLosArchivosDeDatosNoPodianTenerlo:
    """Revisión c, hallazgo 10: el ResultadosMSPS_…_CUV.json (está en la
    carpeta de cada factura) y el FURIPS .txt contaban como «podía tenerlo»,
    y casi ninguna pregunta con el servidor podía salir «No aparece»."""

    @pytest.fixture
    def indice(self, tmp_path, monkeypatch):
        import app.services.soportes_autodiscovery_service as sas

        def guardar(nombre, tipo, datos):
            p = tmp_path / nombre
            p.write_bytes(datos)
            return {"ruta": str(p), "tipo": tipo, "nombre_archivo": nombre}

        soportes = [
            guardar("HEV_900006037_HUS0000538275.pdf", "historia_clinica", _pdf([RELLENO[:5]])),
            guardar("ResultadosMSPS_HUS0000538275_ID39685_A_CUV.json", "resultados_msps", b"{}"),
            guardar("FURIPS168001007.txt", "furips", b"1|2|3"),
            guardar("ESCANEO_HUS538275.tif", "otro", b"II*\x00"),
        ]

        class _Indice:
            def lookup(self, factura, auto_rebuild=True):
                return list(soportes)

        async def _caliente(al_esperar=None):
            return False

        monkeypatch.setattr(sas, "get_indexer", lambda: _Indice())
        monkeypatch.setattr(sas, "_indexer_singleton", _Indice())
        monkeypatch.setattr(sas, "indice_caliente_sin_congelar", _caliente)
        return soportes

    def _traer(self):
        return asyncio.run(cs.soportes_del_servidor("HUS0000538275", 10, 15_000_000, 10.0))

    def test_el_cuv_y_el_furips_plano_no(self, indice):
        podia = {o["nombre_archivo"]: o["podia_tenerlo"] for o in self._traer()["omitidos"]}
        assert podia == {
            "ResultadosMSPS_HUS0000538275_ID39685_A_CUV.json": False,
            "FURIPS168001007.txt": False,
            # El escaneado guardado como imagen sí (ronda 2, hallazgo 19).
            "ESCANEO_HUS538275.tif": True,
        }

    def test_leido_el_hev_entero_sale_no_aparece(self, indice, ia):
        s = self._traer()
        s["omitidos"] = [o for o in s["omitidos"] if not o["nombre_archivo"].endswith(".tif")]
        ia.respuestas = [_contenido([], encontrado=False)]
        r = _preguntar(
            "¿Dónde dice que se le hizo la colecistectomía?",
            [(n, d, cs.ORIGEN_SERVIDOR) for n, d in s["documentos"]],
            omitidos=s["omitidos"],
        )
        assert r["estado"] == cs.ESTADO_NO_APARECE, r["respuesta"]


class TestLaFechaYElMedicoQueLaIACopio:
    """Revisión c, hallazgo 12: la fecha con el mes primero («julio 12 de
    2026», copiada tal cual de la página) salía «sin comprobar», y «No se
    menciona» o «No consta en la página» contaban como un médico que dio la
    IA."""

    PAGINA = (
        "Bucaramanga, julio 12 de 2026\nDESCRIPCION QUIRURGICA\n"
        "Se realiza colecistectomia laparoscopica sin complicaciones\nFirma: Dr. Pérez"
    )

    @pytest.mark.parametrize(
        "fecha", ["julio 12 de 2026", "Julio 12, 2026", "jul. 12 2026", "12/07/2026"]
    )
    def test_el_mes_primero(self, fecha):
        assert cs.ubicar_fecha(fecha, self.PAGINA) == "julio 12 de 2026"

    def test_otra_fecha_con_el_mes_primero_no(self):
        assert cs.ubicar_fecha("julio 13 de 2026", self.PAGINA) == ""
        assert cs.ubicar_fecha("agosto 12 de 2026", self.PAGINA) == ""

    @pytest.mark.parametrize(
        "medico", ["No se menciona", "No consta en la página", "Información no disponible"]
    )
    def test_lo_que_dice_la_ia_cuando_no_lo_tiene_no_es_un_medico(self, medico):
        doc = _doc("QX.pdf", [self.PAGINA])
        h = _hallazgo(archivo="QX.pdf", pagina=1, fecha="julio 12 de 2026", medico=medico)
        x = cs.comprobar_hallazgos([h], [doc]).hallazgos[0]
        assert x["fecha"] == "julio 12 de 2026" and x["fecha_sin_comprobar"] is False
        assert x["medico"] == "" and x["medico_sin_comprobar"] is False

    def test_un_apellido_solo_sigue_sin_comprobar(self):
        """El motor pide nombre y apellido: «Dr. Pérez» no se da por
        comprobado (la tarjeta dice «no se pudo comprobar», no que no está)."""
        doc = _doc("QX.pdf", [self.PAGINA])
        h = _hallazgo(archivo="QX.pdf", pagina=1, medico="Dr. Pérez")
        x = cs.comprobar_hallazgos([h], [doc]).hallazgos[0]
        assert x["medico"] == "" and x["medico_sin_comprobar"] is True


class TestLaPaginaLargaQueCabeEnElRelleno:
    """Revisión c, hallazgo 13: una página de más de 5.000 letras nunca
    entraba en el relleno aunque sobrara el cupo, y un PDF que cabía entero
    salía «incompleto», con «pregunte solo con el PDF que lo trae» aunque
    había uno solo."""

    PREGUNTA = "¿Dónde está la colecistectomía?"

    @staticmethod
    def _paginas() -> list[list[str]]:
        qx = ["DESCRIPCION QUIRURGICA. Se realiza colecistectomia laparoscopica."] * 16
        enfermeria = ["Nota de enfermeria: paciente en recuperacion, signos vitales estables."] * 20
        larga = [
            f"Evolucion medica del dia siguiente {i}: paciente estable, tolera via oral, herida "
            "limpia y seca, sin signos de infeccion."
            for i in range(50)
        ]
        return [qx, enfermeria, larga]

    def test_cabe_entera_y_la_ia_la_ve(self):
        docs = asyncio.run(cs.leer_documentos([("HC.pdf", _pdf(self._paginas()), "subido")]))
        assert len(docs[0].paginas[2]) > cs.TOPE_POR_PAGINA
        sel = cs.escoger_paginas(docs, self.PREGUNTA)
        assert sel.elegidas == [(0, 0), (0, 1), (0, 2)]
        assert sel.sin_ver == [] and sel.recortadas == []
        assert sel.pedazos[(0, 2)] == docs[0].paginas[2].strip()
        assert cs.NOTA_PEDAZO not in cs.armar_texto(docs, sel)

    def test_si_la_ia_dice_que_no_es_no_aparece(self, ia):
        ia.respuestas = [_contenido([], encontrado=False)]
        r = _preguntar(self.PREGUNTA, [("HC.pdf", _pdf(self._paginas()), cs.ORIGEN_SUBIDO)])
        assert r["estado"] == cs.ESTADO_NO_APARECE and r["paginas_enviadas"] == 3

    def test_con_un_solo_pdf_no_le_pide_preguntar_solo_con_el_que_lo_trae(self, ia):
        datos = _kardex(30, {27: ["TOXOIDE TETANICO 0.5 ML IM aplicado en deltoides"] + KARDEX})
        pregunta = TestNoApareceSoloSiSeLeyoTodo.PREGUNTA
        ia.respuestas = [_contenido([], encontrado=False)]
        r = _preguntar(pregunta, [("KARDEX.pdf", datos, cs.ORIGEN_SUBIDO)])
        assert r["estado"] == cs.ESTADO_INCOMPLETO
        assert "Pregunte con más detalle" in r["respuesta"]
        assert "solo con el PDF que lo trae" not in r["respuesta"]
        ia.respuestas = [_contenido([], encontrado=False)]
        r = _preguntar(
            pregunta,
            [
                ("KARDEX.pdf", datos, cs.ORIGEN_SUBIDO),
                ("EVO.pdf", _pdf([RELLENO[:5]]), cs.ORIGEN_SUBIDO),
            ],
        )
        assert "o pregunte solo con el PDF que lo trae." in r["respuesta"]


class TestSiLaIANoContestaNoLeyoNada:
    """Revisión c, hallazgo 17: «la inteligencia artificial leyó todas las
    páginas con texto» salía al lado de «La inteligencia artificial no
    respondió»: el aviso se armaba antes de preguntarle."""

    PREGUNTA = "tomografia de torax con contraste"

    @pytest.mark.parametrize("falla", [[429, 429], [413, 413], [500, 500]])
    def test_sin_respuesta_no_dice_que_leyo(self, ia, falla):
        ia.respuestas = list(falla)
        r = _preguntar(self.PREGUNTA, [("A.pdf", _pdf([RELLENO[:5]]), cs.ORIGEN_SUBIDO)])
        assert r["estado"] == cs.ESTADO_SIN_RESPUESTA
        assert "leyó todas las páginas" not in r["aviso"]
        assert r["aviso"].startswith("Ninguna página nombra lo que preguntó. La inteligencia")

    def test_si_contesta_si_lo_dice(self, ia):
        ia.respuestas = [_contenido([], encontrado=False)]
        r = _preguntar(self.PREGUNTA, [("A.pdf", _pdf([RELLENO[:5]]), cs.ORIGEN_SUBIDO)])
        assert r["estado"] == cs.ESTADO_NO_APARECE
        assert (
            "Ninguna página nombra lo que preguntó: la inteligencia artificial leyó todas las "
            "páginas con texto." in r["aviso"]
        )


class TestLosDocumentosQueLaFraseNoAlcanzaANombrar:
    """Revisión c, hallazgos 7 y 15: la frase nombra los primeros 6
    documentos sin leer que podían tenerlo y dice «y N más»; la tarjeta no
    listaba ninguno, y del 7.º en adelante no salían en ninguna parte. Ahora
    el servidor marca los que la frase nombra (`en_la_frase`) y la tarjeta
    lista los demás."""

    OMITIDOS = [
        {"nombre_archivo": f"ANX{k}.pdf", "motivo": "solo caben 5 documentos por consulta"}
        for k in range(1, 9)
    ] + [{"nombre_archivo": "RIPS.json", "motivo": "no es un PDF", "podia_tenerlo": False}]

    def test_incompleto_marca_los_que_nombra(self, ia):
        ia.respuestas = [_contenido([], encontrado=False)]
        r = _preguntar(
            "¿Dónde dice que se le hizo la colecistectomía?",
            [("EVO.pdf", _pdf([RELLENO[:5]]), cs.ORIGEN_SUBIDO)],
            omitidos=[dict(o) for o in self.OMITIDOS],
        )
        assert r["estado"] == cs.ESTADO_INCOMPLETO
        assert "«ANX6.pdf»" in r["respuesta"] and "«ANX7.pdf»" not in r["respuesta"]
        assert "y 2 más, que se nombran abajo" in r["respuesta"]
        marcas = {o["nombre_archivo"]: o.get("en_la_frase", False) for o in r["soportes_omitidos"]}
        assert marcas == {
            **{f"ANX{k}.pdf": True for k in range(1, 7)},
            "ANX7.pdf": False,
            "ANX8.pdf": False,
            "RIPS.json": False,
        }

    def test_para_revisar_tambien(self, ia):
        ia.respuestas = [_contenido([_hallazgo(archivo="EVO.pdf", pagina=1, cita="NO ESTA")])]
        r = _preguntar(
            "¿Dónde dice que se le hizo la colecistectomía?",
            [("EVO.pdf", _pdf([RELLENO[:5]]), cs.ORIGEN_SUBIDO)],
            omitidos=[dict(o) for o in self.OMITIDOS],
        )
        assert r["estado"] == cs.ESTADO_PARA_REVISAR
        assert "y 2 más, que se nombran abajo" in r["aviso"]
        nombrados = [o["nombre_archivo"] for o in r["soportes_omitidos"] if o.get("en_la_frase")]
        assert nombrados == [f"ANX{k}.pdf" for k in range(1, 7)]

    def test_encontrado_no_marca_nada(self, ia):
        ia.respuestas = [_contenido([_hallazgo()])]
        r = _preguntar(
            PREGUNTA_DE_YESID,
            [("HEV_HUS538275.pdf", _historia_de_10_paginas(), cs.ORIGEN_SUBIDO)],
            omitidos=[dict(o) for o in self.OMITIDOS],
        )
        assert r["estado"] == cs.ESTADO_ENCONTRADO
        assert not any(o.get("en_la_frase") for o in r["soportes_omitidos"])


# ── Revisión en contra d del 19-10 (cuarta ronda) ───────────────────────────
# Las clases de las rondas 1, 2 y c siguen corriendo junto con estas, para
# que un arreglo no tumbe otro.


class TestElRotuloDelProcedimientoNoCorta:
    """Revisión d, hallazgo 5: el renglón de abajo se cortaba en los dos
    puntos de cualquier rótulo, y «Estado: CANCELADA», «Realizado: NO»,
    «PLAN: NO se realiza» o «Nota: no se realiza» dejaban la cita
    «Comprobado · Sí aparece». Solo corta el rótulo de OTRO tema
    («Complicaciones:», «Drenes:», «Cama No:»)."""

    @pytest.mark.parametrize(
        "pagina,cita,alerta",
        [
            (
                "Procedimiento: COLECISTECTOMIA LAPAROSCOPICA CON COLANGIOGRAFIA\n"
                "Estado: CANCELADA\nMotivo: falta de sala\n",
                "Procedimiento: COLECISTECTOMIA LAPAROSCOPICA CON COLANGIOGRAFIA",
                "CANCELADA",
            ),
            (
                "Procedimiento: COLECISTECTOMIA LAPAROSCOPICA CON COLANGIOGRAFIA\n"
                "Realizado: NO\nCausa: paciente no asiste\n",
                "COLECISTECTOMIA LAPAROSCOPICA CON COLANGIOGRAFIA",
                "NO",
            ),
            (
                "ANALISIS: Paciente con colecistitis aguda, se considera colecistectomia "
                "laparoscopica de urgencia\nPLAN: NO se realiza cirugia por falta de sala\n",
                "se considera colecistectomia laparoscopica de urgencia",
                "NO",
            ),
            (
                "Cirugia: colecistectomia laparoscopica por colelitiasis sintomatica\n"
                "Nota: no se realiza, se reprograma\n",
                "colecistectomia laparoscopica por colelitiasis sintomatica",
                "no",
            ),
        ],
    )
    def test_el_rotulo_del_procedimiento_sigue_poniendo_en_duda(self, pagina, cita, alerta):
        c = cs.ubicar_cita(cita, pagina)
        assert c is not None and c.alerta == alerta

    @pytest.mark.parametrize(
        "rotulo",
        [
            "Complicaciones: No",
            "Sangrado: No",
            "Drenes: No",
            "Dren: No",
            "Cama No: 305",
            "Biopsia: No",
            "Patologia: No",
            "Muestras: No",
            "Transfusion: No",
            "Conversion: No",
            "Profilaxis antibiotica: No",
            "Antibiotico: No",
            "Alergias: No",
            "Implantes: No",
            "Recuento de gasas: No",
            "Hemoderivados: No",
            "Diuresis: No",
            "Liquidos: No",
        ],
    )
    def test_el_rotulo_de_otro_tema_sigue_cortando(self, rotulo):
        pagina = (
            "Descripcion: se realiza colecistectomia laparoscopica con tecnica americana\n"
            f"{rotulo}\nTipo de anestesia: general\n"
        )
        c = cs.ubicar_cita("se realiza colecistectomia laparoscopica con tecnica americana", pagina)
        assert c is not None and c.alerta == ""

    def test_de_punta_a_punta_queda_para_revisar(self, ia):
        pagina = [
            "PROGRAMACION DE CIRUGIA",
            "Fecha: 12/07/2026",
            "Medico: DR. JUAN CARLOS PEREZ GOMEZ - Cirujano general",
            "Procedimiento: COLECISTECTOMIA LAPAROSCOPICA CON COLANGIOGRAFIA",
            "Estado: CANCELADA",
            "Motivo: falta de sala",
        ]
        cita = "Procedimiento: COLECISTECTOMIA LAPAROSCOPICA CON COLANGIOGRAFIA"
        ia.respuestas = [_contenido([_hallazgo(archivo="HC.pdf", pagina=1, cita=cita)])]
        r = _preguntar(
            "¿Dónde dice que se le hizo la colecistectomía?",
            [("HC.pdf", _pdf([pagina]), cs.ORIGEN_SUBIDO)],
        )
        assert r["estado"] == cs.ESTADO_PARA_REVISAR and r["hallazgos"] == []
        assert "«CANCELADA»" in r["para_revisar"][0]["motivo"]
        assert not r["respuesta"].startswith("Sí aparece")


class TestElCampoDeArribaNoTumbaLaCita:
    """Revisión d, hallazgo 7: el arreglo de la ronda c (hallazgo 9) solo
    cubría el renglón de abajo. Las 3 palabras de antes de la cita subían al
    renglón de arriba, y el «No» de «Conversion: No» ponía en duda la
    descripción quirúrgica."""

    @pytest.mark.parametrize(
        "pagina,cita",
        [
            (
                "Hallazgos: vesicula escleroatrofica con calculos\nConversion: No\n"
                "Descripcion: se realiza colecistectomia laparoscopica con tecnica americana\n"
                "Complicaciones: No\nSangrado: 50 cc\n",
                "se realiza colecistectomia laparoscopica con tecnica americana",
            ),
            (
                "Drenes: No\n"
                "Descripcion: se realiza colecistectomia laparoscopica con tecnica americana\n",
                "Descripcion: se realiza colecistectomia laparoscopica con tecnica americana",
            ),
            (
                "Profilaxis antibiotica: Si\nTransfusion: No\n"
                "Procedimiento realizado: COLECISTECTOMIA POR LAPAROSCOPIA\n",
                "Procedimiento realizado: COLECISTECTOMIA POR LAPAROSCOPIA",
            ),
            (
                "Cama No: 305\nProcedimiento realizado: COLECISTECTOMIA POR LAPAROSCOPIA\n",
                "Procedimiento realizado: COLECISTECTOMIA POR LAPAROSCOPIA",
            ),
        ],
    )
    def test_el_rotulo_de_otro_tema_de_arriba_corta(self, pagina, cita):
        c = cs.ubicar_cita(cita, pagina)
        assert c is not None and c.alerta == ""

    @pytest.mark.parametrize(
        "pagina,cita,alerta",
        [
            # El rótulo de arriba es del propio procedimiento: sigue contando.
            (
                "Realizado: No\n"
                "Procedimiento: colecistectomia laparoscopica con tecnica americana\n",
                "Procedimiento: colecistectomia laparoscopica con tecnica americana",
                "No",
            ),
            (
                "Estado: cancelado\n"
                "Procedimiento: colecistectomia laparoscopica con tecnica americana\n",
                "Procedimiento: colecistectomia laparoscopica con tecnica americana",
                "cancelado",
            ),
            # Sin rótulo, el renglón de arriba puede ser de la misma frase.
            (
                "PACIENTE A QUIEN NO\nSE REALIZA COLECISTECTOMIA LAPAROSCOPICA POR FALTA DE SALA\n",
                "SE REALIZA COLECISTECTOMIA LAPAROSCOPICA",
                "NO",
            ),
        ],
    )
    def test_lo_que_no_es_otro_tema_sigue_contando(self, pagina, cita, alerta):
        c = cs.ubicar_cita(cita, pagina)
        assert c is not None and c.alerta == alerta

    def test_de_punta_a_punta_sale_comprobado(self, ia):
        pagina = [
            "DESCRIPCION QUIRURGICA",
            "Fecha: 12/07/2026",
            "Cirujano: DR. JUAN CARLOS PEREZ GOMEZ",
            "Hallazgos: vesicula escleroatrofica con calculos",
            "Conversion: No",
            "Descripcion: se realiza colecistectomia laparoscopica con tecnica americana",
            "Complicaciones: No",
            "Sangrado: 50 cc",
        ]
        cita = "se realiza colecistectomia laparoscopica con tecnica americana"
        ia.respuestas = [_contenido([_hallazgo(archivo="DQX.pdf", pagina=1, cita=cita)])]
        r = _preguntar(
            "¿Dónde dice que se le hizo la colecistectomía?",
            [("DQX.pdf", _pdf([pagina]), cs.ORIGEN_SUBIDO)],
        )
        assert r["estado"] == cs.ESTADO_ENCONTRADO and r["para_revisar"] == []


def _con_encima(datos: bytes, dibujar) -> bytes:
    """El mismo PDF con algo más escrito encima de cada hoja."""
    pymupdf = pytest.importorskip("pymupdf")
    pdf = pymupdf.open(stream=datos, filetype="pdf")
    for p in pdf:
        dibujar(p)
    return pdf.tobytes()


def _sello_vertical(texto: str, puntos: float = 8):
    """Un rótulo girado 90° en el margen derecho (el radicado, «copia
    fiel»)."""

    def dibujar(p):
        p.insert_text((585, 600), texto, fontsize=puntos, rotate=90)

    return dibujar


def _marca_de_agua(texto: str, puntos: float = 48):
    """Una marca de agua en diagonal, a 45°."""

    def dibujar(p):
        import pymupdf

        centro = pymupdf.Point(150, 600)
        p.insert_text(
            centro, texto, fontsize=puntos, morph=(centro, pymupdf.Matrix(45)), color=(0.8,) * 3
        )

    return dibujar


SELLOS = {
    "radicado vertical": _sello_vertical("Radicado 2026-000123"),
    "copia fiel vertical": _sello_vertical("ESE HUS - Copia fiel del original"),
    "marca de agua": _marca_de_agua("COPIA CONTROLADA"),
    # Con más de 36 letras en la franja del medio, el sello pesaba en el
    # cuerpo de la página (más del 10 % de sus letras).
    "firma electronica vertical": _sello_vertical(
        "Documento firmado electronicamente por JUAN CARLOS PEREZ GOMEZ"
    ),
}


class TestElTextoGiradoNoHaceDeTextoAUnEscaneado:
    """Revisión d, hallazgo 6: el alto del texto sumaba la caja de cada
    palabra, y la de un texto girado es tan alta como la palabra es larga.
    Un sello vertical o una marca de agua en diagonal llevaban la medida del
    6 % a más del 15 %, y la hoja escaneada salía «de texto»: «No aparece»
    con 3 páginas sin leer. Ahora solo se miden los renglones horizontales."""

    PREGUNTA = "¿Dónde dice que se le hizo la colecistectomía y qué cirujano?"

    @pytest.mark.parametrize("sello", list(SELLOS))
    def test_el_escaneado_con_sello_sigue_siendo_escaneado(self, sello):
        datos = _con_encima(_escaneada_con_marco(ENCABEZADO_LARGO, PIE_LARGO), SELLOS[sello])
        doc = _leida("DQX.pdf", datos)
        assert doc.letras[0] >= cs.MAX_LETRAS_ESCANEADA
        assert doc.escaneadas == {1, 2, 3}

    @pytest.mark.parametrize("sello", list(SELLOS))
    def test_el_marco_corto_con_sello_tambien(self, sello):
        """Con menos de 300 letras (un renglón de encabezado) también."""
        pymupdf = pytest.importorskip("pymupdf")
        pdf = pymupdf.open()
        _pagina_escaneada(pdf, ENCABEZADO_HUS)
        doc = _leida("ESC.pdf", _con_encima(pdf.tobytes(), SELLOS[sello]))
        assert doc.letras[0] < cs.MAX_LETRAS_ESCANEADA
        assert doc.escaneadas == {1}

    @pytest.mark.parametrize("sello", list(SELLOS))
    def test_al_lado_de_una_de_texto_es_incompleto(self, ia, sello):
        ia.respuestas = [_contenido([], encontrado=False)]
        datos = _con_encima(_escaneada_con_marco(ENCABEZADO_LARGO, PIE_LARGO), SELLOS[sello])
        r = _preguntar(
            self.PREGUNTA,
            [
                ("EVO.pdf", _pdf([RELLENO[:10]]), cs.ORIGEN_SUBIDO),
                ("DQX.pdf", datos, cs.ORIGEN_SUBIDO),
            ],
        )
        assert r["paginas_sin_texto"] == [{"archivo": "DQX.pdf", "paginas": [1, 2, 3]}]
        assert r["estado"] == cs.ESTADO_INCOMPLETO
        assert "parecen escaneadas" in r["respuesta"]

    @pytest.mark.parametrize("grados", [0, 90, 270])
    def test_la_pagina_de_texto_mide_lo_mismo(self, grados):
        """El texto de verdad sí se mide, también en la hoja con /Rotate."""
        pymupdf = pytest.importorskip("pymupdf")
        datos = _girada(TestLaPaginaGirada._pagina(), grados)
        with pymupdf.open(stream=datos) as pdf:
            assert cs._alto_del_texto(pdf[0]) >= cs.MIN_ALTO_DEL_TEXTO

    def test_la_nota_sobre_un_membrete_con_sello_sigue_siendo_de_texto(self):
        datos = _con_encima(_texto_sobre_imagen(NOTA_CORTA, FIRMA), SELLOS["radicado vertical"])
        doc = _leida("DQX.pdf", datos)
        assert doc.escaneadas == set() and doc.con_texto(0)


REGISTRO_INTRAOPERATORIO = [
    "REGISTRO INTRAOPERATORIO",
    "Fecha: 12/07/2026  Hora inicio: 08:40",
    "Procedimiento realizado: Colecistectomia laparoscopica",
    "Cirujano: DR. JUAN CARLOS PEREZ GOMEZ",
    "Anestesia: General",
    "Complicaciones: Ninguna",
    "Sangrado: 50 cc",
    "Hora fin: 09:55",
    "Destino: Recuperacion",
]


def _hoja_sobre_plantilla(lineas: list[str], *, desde: float = 150, paso: float = 22) -> bytes:
    """Una hoja de texto corta impresa sobre una plantilla de imagen de toda
    la hoja (el logo de fondo)."""
    pymupdf = pytest.importorskip("pymupdf")
    pdf = pymupdf.open()
    p = pdf.new_page(width=595, height=842)
    imagen = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 60, 80), 0)
    imagen.clear_with(245)
    p.insert_image(p.rect, pixmap=imagen, overlay=False)
    for k, linea in enumerate(lineas):
        p.insert_text((60, desde + paso * k), linea, fontsize=11)
    return pdf.tobytes()


class TestLaHojaCortaSobreUnaPlantilla:
    """Revisión d, hallazgo 8: con menos de 300 letras, la hoja salía
    escaneada apenas la imagen tapaba más de la mitad, sin mirar dónde está
    el texto ni cuánto cubre. Un registro intraoperatorio de 9 renglones
    sobre el logo de fondo nunca llegaba a la IA."""

    PREGUNTA = "¿Dónde dice que se le hizo la colecistectomía y qué cirujano?"

    def test_el_registro_sobre_la_plantilla_es_de_texto(self):
        doc = _leida("REG.pdf", _hoja_sobre_plantilla(REGISTRO_INTRAOPERATORIO))
        assert cs.MIN_LETRAS_PAGINA <= doc.letras[0] < cs.MAX_LETRAS_ESCANEADA
        assert doc.escaneadas == set() and doc.con_texto(0)

    def test_la_ia_lo_ve_y_lo_encuentra(self, ia):
        cita = "Procedimiento realizado: Colecistectomia laparoscopica"
        ia.respuestas = [_contenido([_hallazgo(archivo="REG.pdf", pagina=1, cita=cita)])]
        r = _preguntar(
            self.PREGUNTA,
            [("REG.pdf", _hoja_sobre_plantilla(REGISTRO_INTRAOPERATORIO), cs.ORIGEN_SUBIDO)],
        )
        assert r["paginas_sin_texto"] == []
        assert "Colecistectomia" in ia.llamadas[0]["messages"][1]["content"]
        assert r["estado"] == cs.ESTADO_ENCONTRADO, r["respuesta"]

    def test_pocos_renglones_siguen_siendo_escaneada(self):
        """4 renglones cubren lo que un marco: el lado seguro."""
        doc = _leida("REG.pdf", _hoja_sobre_plantilla(REGISTRO_INTRAOPERATORIO[:4]))
        assert doc.escaneadas == {1}

    def test_el_texto_solo_arriba_sigue_siendo_escaneada(self):
        """Los 9 renglones en el encabezado: nada en el cuerpo."""
        doc = _leida("REG.pdf", _hoja_sobre_plantilla(REGISTRO_INTRAOPERATORIO, desde=20, paso=20))
        assert doc.escaneadas == {1}

    def test_un_sello_en_el_medio_sigue_siendo_escaneada(self):
        datos = _hoja_sobre_plantilla(["RECIBIDO 12/07/2026", "VENTANILLA UNICA HUS"], desde=420)
        doc = _leida("ESC.pdf", datos)
        assert doc.escaneadas == {1}
