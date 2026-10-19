"""Preguntarle a los PDF de los soportes (P-80, MP-09, 19-10-2026).

Yesid: «le subo un pdf y le pregunto en donde dice que se le realiza el
procediendo y debe decir la fecha el medico y todo».

Lo que estas pruebas fijan:
  · Se lee el PDF ENTERO, página por página. El lector de siempre
    (`PdfService.extraer`) se salta el medio de un PDF de más de 4 páginas,
    justo donde suele estar la nota operatoria.
  · Python escoge las páginas que nombran lo preguntado, y sus vecinas.
  · Python comprueba cada hallazgo contra la página que nombra la IA: la cita
    inventada se descarta; la fecha y el médico que no están en esa página
    quedan vacíos. Lo que no aparece no se inventa.
  · Ante un 429 pasa al siguiente modelo; una respuesta vacía o rota da un
    aviso, no revienta. Al gestor nunca se le nombra el proveedor.
  · El registro del servidor solo lleva conteos: ni la pregunta ni el texto.
"""

from __future__ import annotations

import asyncio
import json
import logging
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


def _historia_de_10_paginas() -> bytes:
    """10 páginas; la descripción quirúrgica en la 6, en medio."""
    paginas: list[list[str] | None] = [RELLENO[:] for _ in range(10)]
    paginas[5] = PAGINA_QX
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


def _contenido(hallazgos: list[dict], encontrado: bool = True) -> str:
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


def _preguntar(pregunta: str, archivos, **k) -> dict:
    return asyncio.run(cs.preguntar_a_los_soportes(pregunta, archivos, **k))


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
        paginas: list[list[str] | None] = [RELLENO[:] for _ in range(10)]
        paginas[5] = PAGINA_QX
        elegidas, hubo = cs.escoger_paginas(_docs(paginas), PREGUNTA_DE_YESID)
        assert hubo is True
        assert elegidas == [(0, 4), (0, 5), (0, 6)]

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
        elegidas, hubo = cs.escoger_paginas(docs, "tomografia de torax con contraste")
        assert hubo is False
        assert (0, 0) in elegidas and (1, 0) in elegidas
        ia.respuestas = [_contenido([], encontrado=False)]
        r = _preguntar(
            "tomografia de torax con contraste",
            [("A.pdf", datos, cs.ORIGEN_SUBIDO), ("B.pdf", otro, cs.ORIGEN_SERVIDOR)],
        )
        assert "Ninguna página nombra lo que preguntó" in r["aviso"]
        assert r["estado"] == cs.ESTADO_NO_APARECE
        assert r["respuesta"] == cs.NO_APARECE

    def test_respeta_el_tope_de_texto(self):
        largas = [[f"descripcion quirurgica {i} " + "x" * 90 for i in range(60)]] * 40
        docs = _docs(largas)
        elegidas, _ = cs.escoger_paginas(docs, "descripcion quirurgica")
        assert len(cs.armar_texto(docs, elegidas)) <= cs.TOPE_TEXTO
        assert 0 < len(elegidas) < 40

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
        assert "12/07/2026" in r["respuesta"] and "pág. 6" in r["respuesta"]

    def test_la_cita_inventada_se_descarta(self, ia):
        r = self._r(ia, [_hallazgo(cita="Se realiza apendicectomía abierta con drenaje")])
        assert r["hallazgos"] == []
        assert r["no_comprobados"] == 1
        assert r["encontrado"] is False
        assert "No se pudo comprobar" in r["respuesta"]
        assert cs.NO_APARECE in r["respuesta"]

    def test_fecha_y_medico_que_no_estan_en_la_pagina_quedan_vacios(self, ia):
        r = self._r(ia, [_hallazgo(fecha="01/01/2020", medico="Dra. María Inventada")])
        h = r["hallazgos"][0]
        assert h["fecha"] == "" and h["medico"] == ""
        assert h["cita"] == CITA_REAL
        assert "Inventada" not in r["respuesta"] and "2020" not in r["respuesta"]

    def test_la_cita_de_otra_pagina_no_vale(self, ia):
        """La cita existe, pero en la 6: si la IA dice la 5, se descarta."""
        r = self._r(ia, [_hallazgo(pagina=5)])
        assert r["hallazgos"] == [] and r["no_comprobados"] == 1

    def test_una_pagina_que_no_se_le_mostro_no_vale(self, ia):
        r = self._r(ia, [_hallazgo(pagina=1, cita="control de signos vitales renglon 3")])
        assert r["hallazgos"] == [] and r["no_comprobados"] == 1

    def test_un_archivo_que_no_existe_se_descarta(self, ia):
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
        r = self._r(ia, [_hallazgo(medico="Dr. Juan Carlos Pérez Gómez")])
        assert r["hallazgos"][0]["medico"] == "Dr. Juan Carlos Pérez Gómez"
        r = self._r(ia, [_hallazgo(medico="Doctor Juan Carlos Perez Gomez")])
        assert r["hallazgos"][0]["medico"] == "Juan Carlos Perez Gomez"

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

    def test_sin_tiempo_no_se_pregunta(self, ia):
        ia.respuestas = [_contenido([_hallazgo()])]
        r = _preguntar(PREGUNTA_DE_YESID, self._archivos(), presupuesto_s=1.0)
        assert ia.llamadas == []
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
            def lookup(self, factura, auto_rebuild=True):
                return list(soportes) if "538275" in factura else []

        async def _caliente(al_esperar=None):
            return False

        monkeypatch.setattr(sas, "get_indexer", lambda: _Indice())
        monkeypatch.setattr(sas, "indice_caliente_sin_congelar", _caliente)
        return soportes

    def _traer(self, factura="HUS0000538275", ya=(), cupo=10):
        return asyncio.run(
            cs.soportes_del_servidor(factura, set(ya), cupo, 15_000_000, espera_s=10.0)
        )

    def test_trae_los_pdf_y_dice_lo_que_no_abrio(self, servidor):
        s = self._traer()
        assert sorted(n for n, _ in s["documentos"]) == ["EPI_HUS538275.pdf", "HEV_HUS538275.pdf"]
        assert s["indexados"] == 3
        assert s["omitidos"] == [
            {"nombre_archivo": "RIPS_HUS538275.json", "motivo": "no es un PDF"}
        ]
        # Sin la ruta del servidor en lo que se le devuelve al gestor.
        assert all("ruta" not in o for o in s["omitidos"])

    def test_no_repite_lo_que_ya_vino_subido(self, servidor):
        s = self._traer(ya={"hev_hus538275.PDF"})
        assert [n for n, _ in s["documentos"]] == ["EPI_HUS538275.pdf"]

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
        s = asyncio.run(
            cs.soportes_del_servidor("HUS0000538275", set(), 10, 15_000_000, espera_s=2.0)
        )
        assert "se estaba actualizando" in s["aviso"]
        assert len(s["documentos"]) == 2  # con lo que el índice ya tenía
