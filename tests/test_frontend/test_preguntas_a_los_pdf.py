"""Preguntarle a los PDF desde la caja de «Analizar glosa» (P-80, MP-09).

Yesid, 19-10-2026: «debe el motor tambien permitir en ese mismo consultas,
ejemplo le subo un pdf y le pregunto en donde dice que se le realiza el
procediendo y debe decir la fecha el medico y todo».

Estas pruebas EJECUTAN con Node las funciones del bloque «PREGUNTAS A LOS
PDF» (dentro del tramo de la caja estilo Claude), como
`test_analizar_como_claude.py`: si una pregunta se toma por glosa, termina en
/analizar/async y queda una glosa basura en Mis glosas; si la tarjeta no
escapa la cita, un PDF con marcado HTML se ejecuta en la sesión del gestor.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
HTML = (RAIZ / "static" / "index.html").read_text(encoding="utf-8")

MARCA_BLOQUE = "// ─── PREGUNTAS A LOS PDF (P-80, 19-10-2026) ───"
MARCA_CAJA = "// ─── ANALIZAR AL ESTILO CLAUDE (19-10-2026) ───"
MARCA_FIN = "// ─── CONTRATOS · Metadatos enriquecidos"
PROVEEDORES = ("Groq", "groq", "gpt-oss", "Claude", "Anthropic", "Gemini", "tokens")


def _trozo(ini: str, fin: str) -> str:
    i = HTML.index(ini)
    return HTML[i : HTML.index(fin, i)]


def correr(expresion: str, tmp_path: Path, antes: str = "") -> str:
    """Corre la guía y la caja (con el bloque nuevo) en Node."""
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    ayudas = (
        # El escHtml que gana en la página (el segundo de index.html) no trata
        # null: la tarjeta usa _paE, que sí.
        "function escHtml(s){return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;')"
        ".replace(/>/g,'&gt;').replace(/\"/g,'&quot;');}\n"
        "function fmtCOP(n){return '$ ' + Number(n||0).toLocaleString('es-CO');}\n"
        "var document = {addEventListener:function(){}, getElementById:function(){return null;},"
        " querySelector:function(){return null;}, querySelectorAll:function(){return [];}};\n"
        "var window = {};\n"
    )
    guia = _trozo("var PA_GUIA = { i: 0, datos: {}, arrancada: false };", "// ─── CONTRATOS ───")
    caja = _trozo(MARCA_CAJA, MARCA_FIN)
    guion = tmp_path / "preguntas.js"
    guion.write_text(
        ayudas + guia + caja + antes + "\nprocess.stdout.write(String(" + expresion + "));\n",
        encoding="utf-8",
    )
    r = subprocess.run(
        ["node", str(guion)], capture_output=True, text=True, timeout=30, check=False
    )
    assert r.returncode == 0, f"La caja reventó:\n{r.stderr}"
    return r.stdout


def _es_pregunta(texto: str, tmp_path: Path) -> bool:
    return correr("paEsPregunta(" + json.dumps(texto, ensure_ascii=False) + ")", tmp_path) == "true"


def _tarjeta(datos: dict, tmp_path: Path, op: dict | None = None) -> str:
    return correr(
        "paRespuestaSoportesHTML("
        + json.dumps(datos, ensure_ascii=False)
        + ", "
        + json.dumps(op or {}, ensure_ascii=False)
        + ")",
        tmp_path,
    )


GLOSA_LARGA = (
    "SE GLOSA LA FACTURA HUS0000541440 POR CUANTO NO SE EVIDENCIA EN LOS SOPORTES "
    "ALLEGADOS LA DESCRIPCION QUIRURGICA DEL PROCEDIMIENTO FACTURADO, NI EL REGISTRO "
    "DE ANESTESIA, NI LA HOJA DE GASTOS DE SALA DE CIRUGIA. TENIENDO EN CUENTA LO "
    "ANTERIOR SE SOLICITA AL PRESTADOR ALLEGAR LOS SOPORTES QUE JUSTIFIQUEN EL COBRO "
    "DE LOS SERVICIOS PRESTADOS, DE ACUERDO CON LO ESTABLECIDO EN LA RESOLUCION 2284 DE "
    "2023 Y EL MANUAL UNICO DE GLOSAS, DEVOLUCIONES Y RESPUESTAS. VALOR OBJETADO "
    "$ 1.250.000. ¿POR QUE SE COBRA EL PROCEDIMIENTO SIN EL SOPORTE QUE LO ACREDITE?"
)


class TestEsPregunta:
    @pytest.mark.parametrize(
        "texto",
        [
            "¿dónde dice que se le hizo el procedimiento?",
            "en donde dice que se le realiza el procediendo y debe decir la fecha el medico y todo",
            "¿Qué médico operó? factura HUS0000541440",
            "Muéstreme la epicrisis",
            "quién firmó la nota operatoria",
            "Hay orden médica del TAC",
            "¿En qué fecha ingresó por urgencias",
            "la fecha de la cirugía?",
        ],
    )
    def test_lo_que_si_es_pregunta(self, tmp_path, texto):
        assert _es_pregunta(texto, tmp_path), texto

    @pytest.mark.parametrize(
        "texto",
        [
            "TA0201 ¿por qué glosan?",
            "¿por qué glosan el so3401?",
            "TA08 01 TARIFAS ¿cuál es la diferencia?",
            "SE GLOSA EL PROCEDIMIENTO POR FALTA DE AUTORIZACION",
            GLOSA_LARGA,  # sin código, pero de más de 500 caracteres
            "CL0101 ESTANCIA PROLONGADA SIN JUSTIFICACION CLINICA",
            "¿y?",
            "",
        ],
    )
    def test_lo_que_no(self, tmp_path, texto):
        assert not _es_pregunta(texto, tmp_path), texto

    def test_la_glosa_larga_mide_mas_de_500(self):
        assert len(GLOSA_LARGA) >= 500

    def test_el_modo_del_mas_manda_aunque_parezca_glosa(self, tmp_path):
        assert (
            correr("paDebePreguntar('TA0201 tarifa', {activa:true, apagada:false})", tmp_path)
            == "true"
        )

    def test_es_una_glosa_apaga_lo_que_detecto_solo(self, tmp_path):
        assert (
            correr(
                "paDebePreguntar('¿dónde está la epicrisis?', {activa:false, apagada:true})",
                tmp_path,
            )
            == "false"
        )
        assert (
            correr(
                "paDebePreguntar('¿dónde está la epicrisis?', {activa:false, apagada:false})",
                tmp_path,
            )
            == "true"
        )


class TestLaPastilla:
    def test_en_modo_pregunta_se_ve_y_se_vuelve_a_glosa(self, tmp_path):
        h = correr("paPastillaPreguntaHTML('', {activa:true, apagada:false})", tmp_path)
        assert "Pregunta a los soportes" in h and "es una glosa" in h
        assert 'onclick="paModoPregunta(false)"' in h
        assert 'class="pa-pastilla' in h

    def test_cuando_lo_detecta_solo_lo_dice(self, tmp_path):
        h = correr(
            "paPastillaPreguntaHTML('¿dónde dice la fecha de la cirugía?', {activa:false, apagada:false})",
            tmp_path,
        )
        assert "Esto parece una pregunta a los soportes" in h and "es una glosa" in h
        assert 'onclick="paModoPregunta(false)"' in h

    def test_con_una_glosa_no_hay_pastilla(self, tmp_path):
        assert (
            correr(
                "paPastillaPreguntaHTML('TA0201 diferencia en tarifa', {activa:false})", tmp_path
            )
            == ""
        )

    CAJA_CON_PREGUNTA = (
        "var _caja = {value:'¿dónde está la epicrisis?', getAttribute:function(){return '';},"
        " setAttribute:function(){}, focus:function(){}};\n"
        "document.getElementById = function(id){ return id === 'f-glosa' ? _caja : null; };\n"
    )

    def test_volver_a_glosa_con_un_clic(self, tmp_path):
        """Con «es una glosa», la flecha analiza la glosa aunque el texto
        parezca una pregunta."""
        estado = correr(
            "(paModoPregunta(true), paModoPregunta(false),"
            " JSON.stringify([PA_PREGUNTA, paDebePreguntar()]))",
            tmp_path,
            self.CAJA_CON_PREGUNTA,
        )
        assert json.loads(estado) == [{"activa": False, "apagada": True}, False]

    def test_al_vaciar_la_caja_vuelve_a_detectar_sola(self, tmp_path):
        estado = correr(
            "(paModoPregunta(false), _caja.value = '', paAjustarCajaPregunta(),"
            " _caja.value = '¿dónde está la epicrisis?', paDebePreguntar())",
            tmp_path,
            self.CAJA_CON_PREGUNTA,
        )
        assert estado == "true"


HALLAZGO = {
    "archivo": "HC_subida.pdf",
    "pagina": 6,
    "folio": 59,
    "ubicacion": "pág. 6 del archivo · folio impreso 59",
    "fecha": "12/07/2026",
    "medico": "DR. JUAN CARLOS PEREZ GOMEZ",
    "cita": "Se realiza colecistectomía laparoscópica sin complicaciones",
    "origen": "subido",
}


class TestLaTarjeta:
    def test_escapa_lo_que_viene_del_pdf(self, tmp_path):
        malo = "<script>alert(1)</script><img src=x onerror=alert(2)>"
        h = _tarjeta(
            {
                "encontrado": True,
                "estado": "encontrado",
                "respuesta": malo,
                "aviso": malo,
                "hallazgos": [dict(HALLAZGO, cita=malo, archivo=malo, medico=malo, fecha=malo)],
                "paginas_sin_texto": [{"archivo": malo, "paginas": [2]}],
                "soportes_omitidos": [{"nombre_archivo": malo, "motivo": malo}],
                "documentos": [{"archivo": malo, "paginas": 3, "origen": "subido"}],
            },
            tmp_path,
            {"subidos": [malo], "pregunta": malo},
        )
        assert "<script>" not in h and "<img" not in h
        assert "&lt;script&gt;alert(1)&lt;/script&gt;" in h

    def test_dice_donde_la_fecha_el_medico_y_la_cita(self, tmp_path):
        h = _tarjeta(
            {
                "encontrado": True,
                "estado": "encontrado",
                "respuesta": "Sí aparece",
                "hallazgos": [HALLAZGO],
            },
            tmp_path,
            {"subidos": ["otro.pdf", "HC_subida.pdf"]},
        )
        assert "pág. 6 del archivo · folio impreso 59" in h
        assert "12/07/2026" in h and "DR. JUAN CARLOS PEREZ GOMEZ" in h
        assert "«Se realiza colecistectomía laparoscópica sin complicaciones»" in h
        assert "Comprobado en el texto del PDF" in h
        # «Ver la página» abre el PDF subido (el segundo) en la página 6.
        assert 'onclick="paVerPaginaSubida(1,6)"' in h

    def test_lo_del_servidor_no_ofrece_abrir_un_archivo_que_no_esta(self, tmp_path):
        h = _tarjeta(
            {
                "encontrado": True,
                "estado": "encontrado",
                "hallazgos": [dict(HALLAZGO, origen="servidor")],
            },
            tmp_path,
            {"subidos": ["HC_subida.pdf"]},
        )
        assert "paVerPaginaSubida" not in h
        assert "servidor de radicación" in h

    def test_sin_fecha_ni_medico_lo_dice(self, tmp_path):
        h = _tarjeta(
            {"encontrado": True, "hallazgos": [dict(HALLAZGO, fecha="", medico="")]}, tmp_path
        )
        assert h.count("no aparece en esa página") == 2

    def test_si_la_ia_no_contesto_no_dice_no_aparece(self, tmp_path):
        h = _tarjeta(
            {
                "encontrado": False,
                "estado": "sin_respuesta",
                "respuesta": "No se pudo contestar.",
                "aviso": "La inteligencia artificial llegó a su límite de uso por minuto.",
            },
            tmp_path,
        )
        assert "Sin respuesta" in h and ">No aparece<" not in h
        assert "límite de uso por minuto" in h

    def test_no_aparece_cuando_de_verdad_se_leyo(self, tmp_path):
        h = _tarjeta(
            {
                "encontrado": False,
                "estado": "no_aparece",
                "respuesta": "No aparece en los documentos leídos.",
                "documentos": [{"archivo": "HC.pdf", "paginas": 10, "origen": "subido"}],
                "paginas_enviadas": 3,
            },
            tmp_path,
        )
        assert ">No aparece<" in h
        assert "Se leyeron 1 PDF: HC.pdf (10 págs., subido por usted)" in h
        assert "vio 3 de esas páginas" in h

    def test_dice_las_paginas_escaneadas_y_lo_no_comprobado(self, tmp_path):
        h = _tarjeta(
            {
                "encontrado": False,
                "estado": "no_aparece",
                "no_comprobados": 2,
                "paginas_sin_texto": [{"archivo": "ESC.pdf", "paginas": [2, 3, 4, 9]}],
                "soportes_omitidos": [{"nombre_archivo": "RIPS.json", "motivo": "no es un PDF"}],
            },
            tmp_path,
        )
        assert "págs. 2 a 4, 9" in h
        assert "2 hallazgos que dio la inteligencia artificial no se pudieron comprobar" in h
        assert "No se leyó <b>RIPS.json</b>: no es un PDF." in h

    def test_al_gestor_no_se_le_nombra_proveedor_ni_modelo(self, tmp_path):
        h = _tarjeta(
            {
                "encontrado": True,
                "estado": "encontrado",
                "hallazgos": [HALLAZGO],
                "modelo": "groq/openai/gpt-oss-120b",
            },
            tmp_path,
            {"admin": False},
        )
        for p in PROVEEDORES:
            assert p not in h, p

    def test_al_administrador_si(self, tmp_path):
        h = _tarjeta(
            {"encontrado": True, "hallazgos": [HALLAZGO], "modelo": "groq/openai/gpt-oss-120b"},
            tmp_path,
            {"admin": True},
        )
        assert "groq/openai/gpt-oss-120b" in h

    def test_sin_pdf_lo_dice(self, tmp_path):
        h = _tarjeta({"encontrado": False, "estado": "sin_respuesta", "documentos": []}, tmp_path)
        assert "No hubo ningún PDF para leer" in h

    def test_la_espera_y_lo_que_falta(self, tmp_path):
        espera = correr("paPreguntaEsperaHTML(2, 'HUS<b>1')", tmp_path)
        assert "2 PDF subidos" in espera and "HUS&lt;b&gt;1" in espera and 'role="status"' in espera
        falta = correr("paPreguntaSinFuentesHTML()", tmp_path)
        assert "Subir soportes en PDF" in falta and "número de la factura" in falta

    @pytest.mark.parametrize(
        "estado,trae",
        [
            (401, "Su sesión venció"),
            (403, "rol de auditor"),
            (429, "Espere un minuto"),
            (504, "tardó demasiado"),
            (422, "Para preguntar hace falta un PDF"),
            (500, "error 500"),
        ],
    )
    def test_el_error_en_palabras_del_gestor(self, tmp_path, estado, trae):
        detalle = (
            "Para preguntar hace falta un PDF o el número de la factura." if estado == 422 else None
        )
        motivo = correr(
            f"paPreguntaMotivo({estado}, {json.dumps(detalle, ensure_ascii=False)})", tmp_path
        )
        assert trae in motivo

    def test_el_error_escapa_el_detalle(self, tmp_path):
        h = correr("paPreguntaErrorHTML('<script>x</script>')", tmp_path)
        assert "<script>" not in h and "Volver a intentar" in h


class TestEnElCodigo:
    def test_el_bloque_esta_en_el_tramo_que_prueba_node(self):
        i_caja, i_bloque, i_fin = (
            HTML.index(MARCA_CAJA),
            HTML.index(MARCA_BLOQUE),
            HTML.index(MARCA_FIN),
        )
        assert i_caja < i_bloque < i_fin
        assert HTML.count(MARCA_BLOQUE) == 1

    def test_la_flecha_pregunta_antes_que_nada_mas(self):
        """Una sola línea, justo después de frenar si ya hay un análisis: así
        una pregunta no pide la entidad, las fechas, la etapa ni el valor."""
        cuerpo = HTML.split("function paEnviar(){", 1)[1].split("\n}\n", 1)[0]
        linea = "if(paDebePreguntar()) return paPreguntarALosSoportes();"
        assert cuerpo.count(linea) == 1
        assert cuerpo.index("Ya se está analizando") < cuerpo.index(linea)
        # Antes de la glosa abierta (que desde MP-08 pregunta el valor).
        assert cuerpo.index(linea) < cuerpo.index("if(window._glosa_id_actual){")
        assert cuerpo.index(linea) < cuerpo.index("paQueFalta(")

    def test_la_pregunta_no_analiza_ni_guarda_una_glosa(self):
        cuerpo = HTML.split("async function paPreguntarALosSoportes(){", 1)[1].split("\n}\n", 1)[0]
        assert "fetch('/consultas/soportes'" in cuerpo
        assert "/analizar" not in cuerpo
        assert not re.search(r"\banalizar\(", cuerpo)
        assert "renderResult" not in cuerpo

    def test_el_mas_trae_preguntarle_a_los_pdf(self):
        menu = HTML.split('id="pa-menu-mas"', 1)[1].split('id="pa-menu-modelo"', 1)[0]
        assert "Preguntarle a los PDF" in menu
        assert "paModoPregunta(true);" in menu

    def test_la_pastilla_tiene_su_lugar_junto_a_las_demas(self):
        panel = HTML.split('id="pa-caja"', 1)[1]
        assert panel.index('id="pa-pregunta-pastilla"') < panel.index('id="pa-pastillas"')

    def test_ver_la_pagina_abre_el_pdf_subido_en_esa_pagina(self):
        cuerpo = HTML.split("function paVerPaginaSubida(i, pagina){", 1)[1].split("\n}\n", 1)[0]
        assert "URL.createObjectURL(f)" in cuerpo and "'#page='" in cuerpo


def test_nueva_glosa_apaga_el_modo_pregunta():
    """«Nueva glosa» vuelve a la caja de glosas (lo dejó pendiente el que construyó P-80)."""
    html = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(
        encoding="utf-8"
    )
    cuerpo = html.split("function nuevaGlosa(){", 1)[1].split("\n}\n", 1)[0]
    assert "PA_PREGUNTA.activa = false; PA_PREGUNTA.apagada = false;" in cuerpo
