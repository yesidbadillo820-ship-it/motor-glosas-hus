"""«Analizar glosa» nombra el soporte con su archivo y su página (MP-13).

Yesid, 27-10-2026: «sí, también quiero que la pantalla nombre el archivo y la
página». Rige lo que él escogió para el bot del Dispensario (P-117):

- el soporte se NOMBRA en el escrito, con la página del PDF contada desde 1:
  «<DOCUMENTO> OBRA EN EL ARCHIVO <ARCHIVO>, PÁGINA <n>, DE LOS SOPORTES
  RADICADOS CON LA FACTURA.»;
- si no se halla, va la frase de MG-02 («EL HOSPITAL PONE A DISPOSICIÓN DE LA
  ENTIDAD …») y la glosa queda para revisar.

Ese mismo día decidió otras dos cosas, que también se prueban aquí:
- «Solo se nombra lo de Y:»: la frase solo sale con los PDF radicados en el
  servidor (el índice de soportes). Un PDF subido con el «+» no se nombra con
  archivo y página.
- La epicrisis que es una página titulada EPICRISIS dentro del HEV, sin archivo
  EPI: «Se quita, pero queda para revisar». El escrito la nombra en esa página
  sin el «⛔ NO RADICAR TODAVÍA … hace falta la epicrisis», y la glosa queda
  marcada para revisar esa página antes de radicar.

La búsqueda es la misma del bot (`ubicacion_soportes.ubicar_en_los_pdf`), con el
catálogo de la pantalla. Los PDF se arman de verdad con PyMuPDF; los pacientes
y los textos son inventados.
"""

from __future__ import annotations

import asyncio
import os

import pytest

import app.services.soportes_autodiscovery_service as sas
from app.services import ubicacion_soportes as us

FACTURA = "HUS0000549506"
OTRA = "HUS0000568235"
EPI = "EPI_900006037_HUS549506.pdf"
HEV = "HEV_900006037_HUS549506.pdf"
FEV = "FEV_900006037_HUS549506.pdf"
DQX = "DQX_900006037_HUS568235.pdf"
SO_EPICRISIS = (
    "SO0101 | HUS0000549506 | NUEVA EPS. NO SE ADJUNTA LA EPICRISIS. VALOR OBJETADO $500.000."
)
CONTESTA = (
    "ESE HUS NO ACEPTA LA GLOSA SO0101. LA ENTIDAD OBJETA QUE NO SE ADJUNTA LA EPICRISIS; "
    "EL HOSPITAL NO COMPARTE ESA OBJECIÓN, PORQUE LA EPICRISIS DE LA ESTANCIA FUE RADICADA "
    "CON LA FACTURA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)


def _pdf(paginas: list[str]) -> bytes:
    """Un PDF de verdad, con un renglón por cada texto de cada página."""
    import pymupdf

    doc = pymupdf.open()
    for texto in paginas:
        pagina = doc.new_page()
        for k, renglon in enumerate(str(texto).split("\n")):
            pagina.insert_text((72, 100 + 14 * k), renglon)
    datos = doc.tobytes()
    doc.close()
    return datos


def _escaneado(n: int = 2) -> bytes:
    """Un PDF sin capa de texto (como uno escaneado): páginas en blanco."""
    import pymupdf

    doc = pymupdf.open()
    for _ in range(n):
        doc.new_page()
    datos = doc.tobytes()
    doc.close()
    return datos


def _epi_de_12(pagina_de_la_epicrisis: int = 7) -> bytes:
    paginas = [f"HOJA {i} EVOLUCION DEL PACIENTE" for i in range(1, 13)]
    paginas[pagina_de_la_epicrisis - 1] = "EPICRISIS\nRESUMEN DEL EGRESO DEL PACIENTE"
    return _pdf(paginas)


class _Indice:
    """El índice de Y: de mentiras: {factura: [(nombre, código, tipo, bytes)]}."""

    def __init__(self, tmp_path, por_factura, construyendo=False):
        self.consultas: list[str] = []
        self.construyendo = construyendo
        self._por: dict[str, list[dict]] = {}
        for factura, archivos in por_factura.items():
            filas = []
            for nombre, codigo, tipo, datos in archivos:
                ruta = tmp_path / factura / nombre
                ruta.parent.mkdir(parents=True, exist_ok=True)
                ruta.write_bytes(datos)
                filas.append(
                    {
                        "nombre_archivo": nombre,
                        "ruta": str(ruta),
                        "tipo_codigo": codigo,
                        "tipo": tipo,
                        "extension": ruta.suffix.lower().lstrip("."),
                        "tamano_kb": max(1, len(datos) // 1024),
                        "fecha_mod": 1.0,
                    }
                )
            self._por[factura] = filas

    def lookup(self, factura, auto_rebuild=True):
        self.consultas.append(str(factura))
        return [dict(f) for f in self._por.get(str(factura).strip(), [])]

    def stats(self):
        return {"construyendo": self.construyendo}


@pytest.fixture(autouse=True)
def _sin_cache_ni_banderas(monkeypatch):
    us.limpiar_cache()
    for v in (
        "GLOSA_NOMBRAR_SOPORTES",
        "GLOSA_NOMBRAR_SOPORTES_MAX_PDF",
        "GLOSA_NOMBRAR_SOPORTES_SEGUNDOS",
    ):
        monkeypatch.delenv(v, raising=False)
    yield
    us.limpiar_cache()


def _con_indice(monkeypatch, tmp_path, por_factura, construyendo=False) -> _Indice:
    indice = _Indice(tmp_path, por_factura, construyendo=construyendo)
    monkeypatch.setattr(sas, "get_indexer", lambda: indice)

    async def _ya_caliente(*a, **k):
        return False

    monkeypatch.setattr(sas, "indice_caliente_sin_congelar", _ya_caliente)
    return indice


# ── 1. Qué documento busca la pantalla ──────────────────────────────────────


class TestQueDocumentoBusca:
    def test_la_epicrisis_que_echa_de_menos(self):
        assert us.documentos_que_busca_la_pantalla(SO_EPICRISIS, "SO0101") == (
            ("LA EPICRISIS",),
            False,
            False,
        )

    def test_la_nota_operatoria_es_la_descripcion_quirurgica(self):
        docs, alternativos, exige = us.documentos_que_busca_la_pantalla(
            "SO0101 NO APORTA LA NOTA OPERATORIA", "SO0101"
        )
        assert docs == ("LA DESCRIPCIÓN QUIRÚRGICA",)
        assert (alternativos, exige) == (False, False)

    def test_una_so_sin_documento_nombrado_busca_el_soporte_generico(self):
        assert us.documentos_que_busca_la_pantalla(
            "SO0101 FALTA SOPORTE DEL PROCEDIMIENTO 471101", "SO0101"
        ) == (us.SOPORTE_GENERICO, True, True)

    @pytest.mark.parametrize(
        "codigo,texto",
        [
            ("SO4201", "SO4201 AUSENCIA DE LISTA DE PRECIOS"),
            ("SO6101", "SO6101 CAMPOS DEL RIPS CON INCONSISTENCIAS"),
        ],
    )
    def test_la_lista_de_precios_y_el_rips_no_son_el_soporte_generico(self, codigo, texto):
        """Una SO4201 pide la lista de precios, no una descripción quirúrgica; la
        SO6101 es del RIPS, que no tiene página."""
        assert us.documentos_que_busca_la_pantalla(texto, codigo) == ()

    def test_una_glosa_de_tarifa_no_busca_nada(self):
        assert us.documentos_que_busca_la_pantalla("TA0201 MAYOR VALOR COBRADO", "TA0201") == ()

    @pytest.mark.parametrize("texto", ["FA0101 FACTURA ELECTRONICA SIN CUV", "FA0101 LOS RIPS"])
    def test_la_factura_y_los_rips_no_disparan_nada(self, texto):
        assert us.documentos_que_busca_la_pantalla(texto, "FA0101") == ()

    def test_hay_que_buscar(self):
        assert us.hay_que_buscar(SO_EPICRISIS)
        assert us.hay_que_buscar("SO3401 FALTA SOPORTE")
        assert not us.hay_que_buscar("TA0201 MAYOR VALOR COBRADO SEGUN CONTRATO")

    def test_el_catalogo_de_la_pantalla_trae_los_del_bot_igual(self):
        for documento, terminos in us.TERMINOS_DE_LOS_DOCUMENTOS.items():
            assert us.DOCUMENTOS_DE_LA_PANTALLA[documento] == terminos
        assert "LA FACTURA" not in us.DOCUMENTOS_DE_LA_PANTALLA
        assert "LOS RIPS" not in us.DOCUMENTOS_DE_LA_PANTALLA


# ── 2. La búsqueda con el catálogo de la pantalla ──────────────────────────


def _leidos(*archivos: tuple[str, bytes]) -> list[tuple[str, list[str]]]:
    """Las páginas como las lee la pantalla (`leer_los_radicados`): con renglones."""
    return [(nombre, us.paginas_con_renglones(datos)) for nombre, datos in archivos]


def _ubicar(texto, codigo, leidos, cups=""):
    radicados = {
        "leidos": leidos,
        "en_el_servidor": len(leidos),
        "sin_texto": 0,
        "sin_leer": 0,
        "motivo": None,
    }
    return us.ubicar_para_la_pantalla(texto, codigo, radicados, cups)


class TestLaBusqueda:
    def test_gana_la_pagina_con_el_titulo_y_el_cups(self):
        hev = _pdf(["DESCRIPCION QUIRURGICA 471101", "DESCRIPCION QUIRURGICA 471102"])
        u = _ubicar(
            "SO0101 NO APORTA LA DESCRIPCION QUIRURGICA", "SO0101", _leidos((HEV, hev)), "471102"
        )
        assert (u["citas"][0]["archivo"], u["citas"][0]["pagina"]) == (HEV, 2)

    def test_el_dqx_llena_el_hueco(self):
        """El título en la página 1 y el CUPS en la 3: el tipo de archivo de la
        Res. 2284/2023 dice qué documento es (lo mismo del bot)."""
        dqx = _pdf(["DESCRIPCION QUIRURGICA", "TIEMPOS", "PROCEDIMIENTO 772905"])
        u = _ubicar("SO0101 FALTA SOPORTE DEL 772905", "SO0101", _leidos((DQX, dqx)), "772905")
        cita = u["citas"][0]
        assert (cita["documento"], cita["archivo"], cita["pagina"]) == (
            "LA DESCRIPCIÓN QUIRÚRGICA",
            DQX,
            3,
        )
        assert "Res. 2284/2023" in cita["como_se_hallo"]

    def test_los_insumos_de_una_hoja_de_gasto_no_son_la_descripcion(self):
        dqx = _pdf(["DESCRIPCION QUIRURGICA 999999", "HOJA DE GASTO", "INSUMO 772905"])
        u = _ubicar(
            "SO0101 NO APORTA LA DESCRIPCION QUIRURGICA", "SO0101", _leidos((DQX, dqx)), "772905"
        )
        # Por título (página 1), no por la página de insumos (la 3).
        assert u["citas"][0]["pagina"] == 1

    def test_un_escaneado_no_da_pagina(self):
        u = _ubicar(SO_EPICRISIS, "SO0101", _leidos((EPI, _escaneado())))
        assert u["citas"] == [
            {
                "documento": "LA EPICRISIS",
                "tipo": "epicrisis",
                "hallado": False,
                "para_revisar": False,
                "archivo": None,
                "pagina": None,
                "como_se_hallo": None,
                "oracion": "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA EPICRISIS.",
            }
        ]

    def test_el_generico_sin_cups_no_cita_nada(self):
        dqx = _pdf(["DESCRIPCION QUIRURGICA"])
        assert us.ubicar_en_los_pdf(us.SOPORTE_GENERICO, _leidos((DQX, dqx)), "", exige=True) == {}
        u = _ubicar("SO0101 FALTA SOPORTE", "SO0101", _leidos((DQX, dqx)), "")
        assert [c["documento"] for c in u["citas"]] == [us.SOPORTE_ESPECIFICO]
        assert not u["citas"][0]["hallado"]

    def test_lo_que_no_pide_documentos_da_none(self):
        assert _ubicar("TA0201 MAYOR VALOR", "TA0201", _leidos((EPI, _epi_de_12()))) is None
        assert us.ubicar_para_la_pantalla(SO_EPICRISIS, "SO0101", None, "") is None


# ── 3. La lectura de los PDF radicados en Y: ───────────────────────────────


class TestLeerLosRadicados:
    def test_solo_pdf_sin_repetidos_y_primero_los_de_la_factura(self, monkeypatch, tmp_path):
        compartido = "XML_LOTE_ENV12.pdf"
        _con_indice(
            monkeypatch,
            tmp_path,
            {
                FACTURA: [
                    (compartido, "XML", "xml_cufe", _pdf(["LOTE"])),
                    (FEV, "FEV", "factura_electronica", _pdf(["FACTURA ELECTRONICA"])),
                    ("RIPS_549506.json", "RIPS", "rips", b"{}"),
                    (EPI, "EPI", "epicrisis", _epi_de_12()),
                ]
            },
        )
        # El índice puede traer el mismo archivo dos veces (GL-4677).
        indice = sas.get_indexer()
        indice._por[FACTURA].append(dict(indice._por[FACTURA][-1]))
        r = us.leer_los_radicados(FACTURA)
        assert [n for n, _ in r["leidos"]] == [FEV, EPI, compartido]
        assert r["en_el_servidor"] == 3
        assert r["motivo"] is None

    def test_el_tope_de_archivos_y_el_de_tamano(self, monkeypatch, tmp_path):
        archivos = [
            (f"HEV_{i}_HUS549506.pdf", "HEV", "historia_clinica", _pdf([f"HOJA {i}"]))
            for i in range(4)
        ]
        indice = _con_indice(monkeypatch, tmp_path, {FACTURA: archivos})
        # El de 20 MB no se abre: el tamaño lo dice el índice.
        indice._por[FACTURA][0]["tamano_kb"] = 20 * 1024
        abiertos: list[str] = []
        original = us._planas_en_cache

        def _contando(ruta, tamano_kb, fecha_mod, **k):
            abiertos.append(os.path.basename(ruta))
            return original(ruta, tamano_kb, fecha_mod, **k)

        monkeypatch.setattr(us, "_planas_en_cache", _contando)
        monkeypatch.setenv("GLOSA_NOMBRAR_SOPORTES_MAX_PDF", "3")
        r = us.leer_los_radicados(FACTURA)
        assert "HEV_0_HUS549506.pdf" not in abiertos
        assert abiertos == ["HEV_1_HUS549506.pdf", "HEV_2_HUS549506.pdf"]
        assert r["sin_leer"] == 2
        assert "2 de 4" in r["motivo"]

    def test_el_tope_de_tiempo_dice_cuantos_se_leyeron(self, monkeypatch, tmp_path):
        archivos = [
            (f"HEV_{i}_HUS549506.pdf", "HEV", "historia_clinica", _pdf([f"HOJA {i}"]))
            for i in range(5)
        ]
        _con_indice(monkeypatch, tmp_path, {FACTURA: archivos})
        # Un share que tarda 4 s por archivo, con el reloj simulado: con el tope de
        # 10 s se leen 3 (a los 0, 4 y 8 s) y el cuarto ya no se abre.
        ahora = [0.0]
        original = us._planas_en_cache

        def _lento(ruta, tamano_kb, fecha_mod, **k):
            planas = original(ruta, tamano_kb, fecha_mod, **k)
            ahora[0] += 4.0
            return planas

        monkeypatch.setattr(us, "_planas_en_cache", _lento)
        r = us.leer_los_radicados(FACTURA, reloj=lambda: ahora[0])
        assert len(r["leidos"]) == 3
        assert r["sin_leer"] == 2
        assert "3 de 5" in r["motivo"] and "tiempo" in r["motivo"]

    def test_la_cache_no_vuelve_a_leer_el_mismo_pdf(self, monkeypatch, tmp_path):
        _con_indice(monkeypatch, tmp_path, {FACTURA: [(EPI, "EPI", "epicrisis", _epi_de_12())]})
        lecturas: list[str] = []
        original = us._leer_bytes

        def _contando(ruta, **k):
            lecturas.append(ruta)
            return original(ruta, **k)

        monkeypatch.setattr(us, "_leer_bytes", _contando)
        primera = us.leer_los_radicados(FACTURA)
        segunda = us.leer_los_radicados(FACTURA)
        assert len(lecturas) == 1
        assert primera["leidos"] == segunda["leidos"]

    def test_si_el_indice_se_esta_armando_todavia_no_se_sabe(self, monkeypatch, tmp_path):
        _con_indice(monkeypatch, tmp_path, {}, construyendo=True)
        r = us.leer_los_radicados(FACTURA)
        assert r["leidos"] == []
        assert "todavía no se sabe" in r["motivo"]

    def test_un_archivo_que_no_se_puede_abrir(self, monkeypatch, tmp_path):
        _con_indice(monkeypatch, tmp_path, {FACTURA: [(EPI, "EPI", "epicrisis", _epi_de_12())]})

        def _red_caida(ruta, **k):
            raise OSError("la red se cayó")

        monkeypatch.setattr(us, "_leer_bytes", _red_caida)
        r = us.leer_los_radicados(FACTURA)
        assert r["leidos"] == [] and r["sin_leer"] == 1
        assert "no se pudo abrir" in r["motivo"]

    def test_un_escaneado_cuenta_como_sin_texto(self, monkeypatch, tmp_path):
        _con_indice(monkeypatch, tmp_path, {FACTURA: [(EPI, "EPI", "epicrisis", _escaneado())]})
        r = us.leer_los_radicados(FACTURA)
        assert (r["leidos"], r["sin_texto"], r["sin_leer"]) == ([], 1, 0)

    def test_sin_servidor_no_revienta(self, monkeypatch):
        def _caido():
            raise RuntimeError("sin índice")

        monkeypatch.setattr(sas, "get_indexer", _caido)
        r = us.leer_los_radicados(FACTURA)
        assert r["leidos"] == [] and "No se pudo consultar" in r["motivo"]


# ── 4. Las frases ───────────────────────────────────────────────────────────


class TestLasFrases:
    def test_la_frase_de_p117(self):
        h = {"archivo": DQX, "pagina": 3}
        assert us.oracion_de_un_hallazgo("LA DESCRIPCIÓN QUIRÚRGICA", h) == (
            "LA DESCRIPCIÓN QUIRÚRGICA OBRA EN EL ARCHIVO DQX_900006037_HUS568235.PDF, "
            "PÁGINA 3, DE LOS SOPORTES RADICADOS CON LA FACTURA."
        )
        assert us.oracion_de_un_hallazgo("LAS NOTAS DE ENFERMERÍA", h).startswith(
            "LAS NOTAS DE ENFERMERÍA OBRAN EN EL ARCHIVO"
        )

    def test_la_frase_de_mg02_es_la_del_motor(self):
        from app.services import glosa_ia_prompts

        assert us.PONE_A_DISPOSICION == glosa_ia_prompts._PONE_A_DISPOSICION

    def test_la_pagina_hallada_es_evidencia_del_revisor_de_citas(self):
        from app.services.extractor_folios import folios_inventados

        u = _ubicar(SO_EPICRISIS, "SO0101", _leidos((EPI, _epi_de_12())))
        oracion = u["citas"][0]["oracion"]
        assert folios_inventados(oracion, "texto sin marcas") == [7]
        assert folios_inventados(oracion, "texto\n" + us.paginas_como_evidencia(u)) == []

    def test_lo_que_se_le_dice_a_la_ia(self):
        u = _ubicar(SO_EPICRISIS, "SO0101", _leidos((EPI, _epi_de_12())))
        instruccion = us.instruccion_para_la_ia(u)
        assert u["citas"][0]["oracion"] in instruccion
        assert "TAL CUAL" in instruccion


class TestConLasCitas:
    HALLADA = (
        "LA EPICRISIS OBRA EN EL ARCHIVO EPI_900006037_HUS549506.PDF, PÁGINA 7, DE LOS "
        "SOPORTES RADICADOS CON LA FACTURA."
    )

    def _u(self, epi=None):
        return _ubicar(SO_EPICRISIS, "SO0101", _leidos((EPI, epi or _epi_de_12())))

    def test_se_agrega_si_falta(self):
        texto, notas = us.con_las_citas("ESE HUS NO ACEPTA LA GLOSA.", self._u())
        assert texto.count(self.HALLADA) == 1
        assert any("EPI_900006037_HUS549506.pdf, página 7" in n for n in notas)
        assert not any("antes de radicar" in n for n in notas)

    def test_no_se_duplica(self):
        escrito = "ESE HUS NO ACEPTA LA GLOSA. " + self.HALLADA
        texto, _ = us.con_las_citas(escrito, self._u())
        assert texto == escrito

    def test_sin_el_pdf_tambien_vale(self):
        """La IA puede escribir el nombre sin «.PDF»: ya está nombrado."""
        escrito = (
            "ESE HUS NO ACEPTA. LA EPICRISIS OBRA EN EL ARCHIVO EPI_900006037_HUS549506, "
            "PÁGINA 7, DE LOS SOPORTES RADICADOS CON LA FACTURA."
        )
        texto, _ = us.con_las_citas(escrito, self._u())
        assert texto == escrito

    def test_lo_no_hallado_se_ofrece_y_queda_para_revisar(self):
        u = self._u(_escaneado())
        texto, notas = us.con_las_citas("ESE HUS NO ACEPTA LA GLOSA.", u)
        assert "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA EPICRISIS." in texto
        assert "PÁGINA" not in texto
        revise = [n for n in notas if "antes de radicar" in n]
        assert len(revise) == 1 and "LA EPICRISIS" in revise[0]

    def test_si_ya_lo_ofrece_no_se_repite(self):
        u = self._u(_escaneado())
        escrito = "ESE HUS NO ACEPTA. EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA EPICRISIS."
        texto, _ = us.con_las_citas(escrito, u)
        assert texto == escrito

    def test_si_ofrece_lo_que_si_esta_queda_para_revisar(self):
        escrito = "ESE HUS NO ACEPTA. EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA EPICRISIS."
        texto, notas = us.con_las_citas(escrito, self._u())
        assert self.HALLADA in texto
        assert any("quite el ofrecimiento antes de radicar" in n for n in notas)

    def test_va_antes_de_la_peticion(self):
        def _antes(arg, parrafo):
            return parrafo + " " + arg

        texto, _ = us.con_las_citas("SE SOLICITA LEVANTAR LA GLOSA.", self._u(), poner=_antes)
        assert texto.startswith(self.HALLADA)


# ── 5. El motor entero, con la IA simulada ─────────────────────────────────


def _motor(monkeypatch, respuesta=None, capturas=None):
    import app.services.dictamen_directo as dd
    import app.services.validador_dictamen as vd
    from app.services.glosa_service import GlosaService

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(vd, "detectar_defectos_criticos", lambda *a, **k: [])
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)

    async def fake(self, system, user, eps="", codigo="", **k):
        if capturas is not None:
            capturas.append(system)
        cuerpo = respuesta or ("ESE HUS NO ACEPTA LA GLOSA POR SOPORTES. " * 6)
        return (f"<paciente>N/A</paciente><argumento>{cuerpo}</argumento>", "stub")

    monkeypatch.setattr(GlosaService, "_llamar_ia", fake)
    return GlosaService(groq_api_key=None)


def _glosa(texto=SO_EPICRISIS, factura=FACTURA, **k):
    from app.models.schemas import GlosaInput

    return GlosaInput(
        eps="NUEVA EPS",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=texto,
        valor_aceptado="0",
        numero_factura=factura,
        **k,
    )


def _folios_inventados(r) -> list:
    return [
        i
        for i in ((r.verificacion_citas or {}).get("issues") or [])
        if i.get("tipo") == "FOLIO_INVENTADO"
    ]


def _plano(texto: str) -> str:
    return " ".join(str(texto or "").split())


class TestElMotorLoNombra:
    async def test_la_epicrisis_de_la_pagina_7(self, monkeypatch, tmp_path):
        _con_indice(monkeypatch, tmp_path, {FACTURA: [(EPI, "EPI", "epicrisis", _epi_de_12())]})
        capturas: list[str] = []
        # Un escrito que sí contesta: el freno «Responde a otra cosa» juzga lo
        # que escribe la IA, no la frase que pone el motor.
        servicio = _motor(monkeypatch, respuesta=CONTESTA, capturas=capturas)
        r = await servicio.analizar(
            _glosa(), contexto_pdf="═══ SOPORTE AUTO (EPI): x ═══\nHOJA 1", contratos_db={}
        )
        oracion = (
            "LA EPICRISIS OBRA EN EL ARCHIVO EPI_900006037_HUS549506.PDF, PÁGINA 7, DE LOS "
            "SOPORTES RADICADOS CON LA FACTURA."
        )
        d = _plano(r.dictamen).upper()
        assert d.count(oracion) == 1
        assert "ÍNTEGRAMENTE VISIBLE" not in d and "ARCHIVO ADJUNTO" not in d
        assert not r.bloqueado_para_radicar, r.motivos_bloqueo
        assert _folios_inventados(r) == []
        cita = r.soportes_citados.citas[0]
        assert (cita.documento, cita.archivo, cita.pagina, cita.hallado) == (
            "LA EPICRISIS",
            EPI,
            7,
            True,
        )
        assert any("EPI_900006037_HUS549506.pdf, página 7" in c for c in r.correcciones or [])
        assert any(oracion in s for s in capturas), "la IA no recibió la oración"

    async def test_no_hallado_va_mg02_y_queda_para_revisar(self, monkeypatch, tmp_path):
        _con_indice(monkeypatch, tmp_path, {FACTURA: [(EPI, "EPI", "epicrisis", _escaneado())]})
        r = await _motor(monkeypatch).analizar(_glosa(), contexto_pdf="", contratos_db={})
        d = _plano(r.dictamen).upper()
        assert "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA EPICRISIS" in d
        assert "OBRA EN EL ARCHIVO" not in d
        assert any("antes de radicar" in c and "LA EPICRISIS" in c for c in r.correcciones or [])
        cita = r.soportes_citados.citas[0]
        assert (cita.hallado, cita.pagina) == (False, None)
        assert r.soportes_citados.pdf_sin_texto == 1

    async def test_si_la_ia_ya_la_escribio_no_se_duplica(self, monkeypatch, tmp_path):
        _con_indice(monkeypatch, tmp_path, {FACTURA: [(EPI, "EPI", "epicrisis", _epi_de_12())]})
        oracion = (
            "LA EPICRISIS OBRA EN EL ARCHIVO EPI_900006037_HUS549506.PDF, PÁGINA 7, DE LOS "
            "SOPORTES RADICADOS CON LA FACTURA."
        )
        respuesta = "ESE HUS NO ACEPTA LA GLOSA POR SOPORTES. " * 5 + oracion
        r = await _motor(monkeypatch, respuesta=respuesta).analizar(
            _glosa(), contexto_pdf="", contratos_db={}
        )
        assert _plano(r.dictamen).upper().count(oracion) == 1

    async def test_si_la_ia_ofrece_lo_que_esta_queda_para_revisar(self, monkeypatch, tmp_path):
        _con_indice(monkeypatch, tmp_path, {FACTURA: [(EPI, "EPI", "epicrisis", _epi_de_12())]})
        respuesta = (
            "ESE HUS NO ACEPTA LA GLOSA POR SOPORTES. " * 5
            + "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA EPICRISIS."
        )
        r = await _motor(monkeypatch, respuesta=respuesta).analizar(
            _glosa(), contexto_pdf="", contratos_db={}
        )
        assert any("quite el ofrecimiento antes de radicar" in c for c in r.correcciones or [])

    async def test_lo_subido_con_el_mas_no_se_nombra_solo_lo_de_y(self, monkeypatch, tmp_path):
        """Yesid, 27-10-2026: «Solo se nombra lo de Y:». El PDF subido se sigue
        leyendo para el análisis, pero la frase de P-117 dice «DE LOS SOPORTES
        RADICADOS CON LA FACTURA» y ese no se radicó con la factura."""
        _con_indice(monkeypatch, tmp_path, {FACTURA: []})
        r = await _motor(monkeypatch).analizar(
            _glosa(),
            contexto_pdf="═══ DOCUMENTO: soportes.pdf ═══\nEPICRISIS DEL PACIENTE",
            contratos_db={},
            pdfs_raw_para_multimodal=[("soportes.pdf", _epi_de_12(3))],
        )
        d = _plano(r.dictamen).upper()
        assert "OBRA EN EL ARCHIVO" not in d
        assert "SOPORTES.PDF, PÁGINA" not in d
        assert all(not c.hallado for c in r.soportes_citados.citas)

    async def test_sin_factura_no_se_consulta_el_servidor(self, monkeypatch, tmp_path):
        indice = _con_indice(monkeypatch, tmp_path, {})
        leidas: list[str] = []
        monkeypatch.setattr(us, "leer_los_radicados", lambda f, **k: leidas.append(f) or {})
        r = await _motor(monkeypatch).analizar(
            _glosa(factura=None), contexto_pdf="", contratos_db={}
        )
        assert r.soportes_citados is None
        assert leidas == []
        assert "" not in indice.consultas

    async def test_con_el_interruptor_apagado_nada(self, monkeypatch, tmp_path):
        _con_indice(monkeypatch, tmp_path, {FACTURA: [(EPI, "EPI", "epicrisis", _epi_de_12())]})
        monkeypatch.setenv("GLOSA_NOMBRAR_SOPORTES", "0")
        leidas: list[str] = []
        monkeypatch.setattr(us, "leer_los_radicados", lambda f, **k: leidas.append(f) or {})
        r = await _motor(monkeypatch).analizar(_glosa(), contexto_pdf="", contratos_db={})
        assert r.soportes_citados is None and leidas == []
        assert "OBRA EN EL ARCHIVO" not in _plano(r.dictamen).upper()

    async def test_el_texto_fijo_no_cambia(self, monkeypatch, tmp_path):
        """La extemporánea (texto fijo) no pasa por la rama de la IA."""
        from datetime import date

        _con_indice(monkeypatch, tmp_path, {FACTURA: [(EPI, "EPI", "epicrisis", _epi_de_12())]})
        glosa = _glosa(fecha_radicacion=date(2026, 1, 5), fecha_recepcion=date(2026, 4, 20))
        r = await _motor(monkeypatch).analizar(glosa, contexto_pdf="", contratos_db={})
        assert r.modelo_ia == "texto_fijo", r.modelo_ia
        assert r.soportes_citados is None
        assert "OBRA EN EL ARCHIVO" not in _plano(r.dictamen).upper()

    async def test_dos_glosas_a_la_vez_no_se_cruzan(self, monkeypatch, tmp_path):
        """Se lee antes del primer `self.`: un lote analiza varias glosas a la vez
        con el MISMO servicio."""
        dqx = _pdf(["DESCRIPCION QUIRURGICA", "PROCEDIMIENTO 772905"])
        _con_indice(
            monkeypatch,
            tmp_path,
            {
                FACTURA: [(EPI, "EPI", "epicrisis", _epi_de_12())],
                OTRA: [(DQX, "DQX", "otro", dqx)],
            },
        )
        servicio = _motor(monkeypatch)
        a, b = await asyncio.gather(
            servicio.analizar(_glosa(), contexto_pdf="", contratos_db={}),
            servicio.analizar(
                _glosa(
                    texto="SO0101 | HUS0000568235 | NUEVA EPS. NO APORTA LA NOTA OPERATORIA "
                    "DEL 772905. VALOR OBJETADO $300.000.",
                    factura=OTRA,
                ),
                contexto_pdf="",
                contratos_db={},
            ),
        )
        assert [c.archivo for c in a.soportes_citados.citas] == [EPI]
        assert [c.archivo for c in b.soportes_citados.citas] == [DQX]
        assert "DQX_" not in a.dictamen.upper() and "EPI_" not in b.dictamen.upper()


class TestLaEpicrisisDentroDelHev:
    """Yesid, 27-10-2026: «Se quita, pero queda para revisar»."""

    async def test_se_nombra_sin_el_no_radicar_y_queda_para_revisar(self, monkeypatch, tmp_path):
        hev = _pdf(
            [
                "HISTORIA CLINICA\nINGRESO",
                "HISTORIA CLINICA\nEVOLUCION",
                "HISTORIA CLINICA\nEPICRISIS",
            ]
        )
        _con_indice(monkeypatch, tmp_path, {FACTURA: [(HEV, "HEV", "historia_clinica", hev)]})
        r = await _motor(monkeypatch).analizar(_glosa(), contexto_pdf="", contratos_db={})
        d = _plano(r.dictamen).upper()
        assert (
            "LA EPICRISIS OBRA EN EL ARCHIVO HEV_900006037_HUS549506.PDF, PÁGINA 3, DE LOS "
            "SOPORTES RADICADOS CON LA FACTURA." in d
        )
        assert "NO RADICAR TODAVÍA" not in d
        revise = [c for c in r.correcciones or [] if "antes de radicar" in c]
        assert any("HEV_900006037_HUS549506.pdf" in c and "página 3" in c for c in revise)

    async def test_sin_esa_pagina_el_no_radicar_sigue(self, monkeypatch, tmp_path):
        hev = _pdf(["HISTORIA CLINICA\nINGRESO", "HISTORIA CLINICA\nEVOLUCION"])
        _con_indice(monkeypatch, tmp_path, {FACTURA: [(HEV, "HEV", "historia_clinica", hev)]})
        r = await _motor(monkeypatch).analizar(_glosa(), contexto_pdf="", contratos_db={})
        assert "NO RADICAR TODAVÍA" in _plano(r.dictamen).upper()

    def test_solo_el_hev_suple_la_epicrisis(self):
        """Yesid decidió la página dentro del HEV (el archivo de historia clínica,
        como lo clasifica el índice: «HEV_» o «HEV »). En otro archivo —un
        resultado, una descripción quirúrgica— no lo decidió: ahí sigue como
        antes, salen las dos cosas y el auditor decide (mandamiento 9)."""
        epicrisis = _pdf(["RESULTADO", "EPICRISIS"])
        for nombre in (HEV, "HEV 900006037 HUS549506.pdf", "hev_900006037_hus549506.pdf"):
            u = _ubicar(SO_EPICRISIS, "SO0101", _leidos((nombre, epicrisis)))
            assert set(us.lo_que_suple(u)) == {"epicrisis"}, nombre
        for nombre in ("PDX_900006037_HUS549506.pdf", "HEVOLUCION.pdf", EPI):
            u = _ubicar(SO_EPICRISIS, "SO0101", _leidos((nombre, epicrisis)))
            assert u["citas"][0]["hallado"]
            assert us.lo_que_suple(u) == {}, nombre

    async def test_en_otro_archivo_el_no_radicar_sigue(self, monkeypatch, tmp_path):
        pdx = "PDX_900006037_HUS549506.pdf"
        _con_indice(
            monkeypatch,
            tmp_path,
            {FACTURA: [(pdx, "PDX", "pdx", _pdf(["RESULTADO", "EPICRISIS"]))]},
        )
        r = await _motor(monkeypatch).analizar(_glosa(), contexto_pdf="", contratos_db={})
        d = _plano(r.dictamen).upper()
        assert "LA EPICRISIS OBRA EN EL ARCHIVO PDX_900006037_HUS549506.PDF, PÁGINA 2" in d
        assert "NO RADICAR TODAVÍA" in d

    def test_el_panel_tampoco_dice_que_falta(self, monkeypatch, tmp_path):
        from app.api.routers.analizar import _evidencia_de_los_soportes

        _con_indice(
            monkeypatch,
            tmp_path,
            {FACTURA: [(HEV, "HEV", "historia_clinica", _pdf(["EPICRISIS"]))]},
        )
        sin = _evidencia_de_los_soportes(None, FACTURA, "SO0101", "")
        assert sin["faltan"]
        u = _ubicar(SO_EPICRISIS, "SO0101", _leidos((HEV, _pdf(["EPICRISIS"]))))
        con = _evidencia_de_los_soportes(None, FACTURA, "SO0101", "", suplidos=us.lo_que_suple(u))
        assert con["faltan"] == []


class TestLaFraseDelMotorNoTapaLosFrenos:
    """El freno «Responde a otra cosa» juzga lo que escribió la IA.

    Revisión del 27-10 (batería entera): la frase que agrega el motor («… PONE A
    DISPOSICIÓN DE LA ENTIDAD LA EPICRISIS») trae las palabras de la objeción, y
    un escrito que se iba por otro lado salía LISTO. La frase sigue en el
    escrito, pero el freno lee el escrito sin ella.
    """

    def test_sin_el_parrafo_del_motor(self):
        u = _ubicar(SO_EPICRISIS, "SO0101", _leidos((EPI, _escaneado())))
        escrito = "ESE HUS NO ACEPTA. EL SERVICIO SE PRESTÓ CON CALIDAD."
        parrafo = us.parrafo_que_agrega(escrito, u)
        assert parrafo == "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA EPICRISIS."
        texto, _ = us.con_las_citas(escrito, u)
        assert us.sin_el_parrafo(texto, parrafo).strip() == escrito
        # En minúscula y con otros espacios también se quita.
        assert (
            "EPICRISIS"
            not in us.sin_el_parrafo(
                escrito + " el hospital  pone a disposición de la entidad la epicrisis.", parrafo
            ).upper()
        )
        assert us.parrafo_que_agrega(texto, u) == ""

    async def test_un_escrito_que_no_contesta_sigue_no_listo(self, monkeypatch, tmp_path):
        _con_indice(monkeypatch, tmp_path, {FACTURA: [(EPI, "EPI", "epicrisis", _escaneado())]})
        otro = (
            "ESE HUS NO ACEPTA LA GLOSA SO0101. EL SERVICIO SE PRESTÓ CON CALIDAD Y "
            "OPORTUNIDAD. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        r = await _motor(monkeypatch, respuesta=otro).analizar(
            _glosa(), contexto_pdf="", contratos_db={}
        )
        d = _plano(r.dictamen).upper()
        assert "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA EPICRISIS" in d
        assert r.bloqueado_para_radicar
        assert "Responde a otra cosa: no contesta lo que la entidad objeta" in (
            r.motivos_bloqueo or []
        )
