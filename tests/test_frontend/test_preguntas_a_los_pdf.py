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


def _correr_guion(final: str, tmp_path: Path, antes: str = "") -> str:
    """Corre la guía y la caja (con el bloque nuevo) en Node, más `final`."""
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
        # 23-11-2026: DAN piensa mientras se pregunta (glosinPiensa, en la página);
        # aquí se anota cada llamada para poder mirarla.
        "var _dan = []; function glosinPiensa(si){ _dan.push(!!si); }\n"
    )
    guia = _trozo("var PA_GUIA = { i: 0, datos: {}, arrancada: false };", "// ─── CONTRATOS ───")
    caja = _trozo(MARCA_CAJA, MARCA_FIN)
    guion = tmp_path / "preguntas.js"
    guion.write_text(ayudas + guia + caja + antes + "\n" + final + "\n", encoding="utf-8")
    r = subprocess.run(
        ["node", str(guion)], capture_output=True, text=True, timeout=30, check=False
    )
    assert r.returncode == 0, f"La caja reventó:\n{r.stderr}"
    return r.stdout


def correr(expresion: str, tmp_path: Path, antes: str = "") -> str:
    """Corre la guía y la caja en Node y devuelve lo que imprime `expresion`."""
    return _correr_guion("process.stdout.write(String(" + expresion + "));", tmp_path, antes)


def correr_async(cuerpo: str, tmp_path: Path, antes: str = ""):
    """Como `correr`, para lo que espera al servidor: `cuerpo` es el de una
    función async que termina en `return <algo>;`. Devuelve ese algo (JSON)."""
    final = (
        "(async function(){\n" + cuerpo + "\n})().then(function(r){"
        " process.stdout.write(JSON.stringify(r)); },"
        " function(e){ process.stderr.write(String(e && e.stack || e)); process.exit(1); });"
    )
    return json.loads(_correr_guion(final, tmp_path, antes))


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

    # Revisión en contra del 19-10 (clasif.js): glosas y observaciones de las
    # EPS que empiezan por «existe», «hay», «cuando», «como», «aparece»,
    # «que» o «indique», o que traen una pregunta de cortesía, se mandaban a
    # los PDF; y estas preguntas comunes iban a la guía de la glosa.
    @pytest.mark.parametrize(
        "texto",
        [
            "EXISTE DIFERENCIA ENTRE EL VALOR FACTURADO Y LA TARIFA PACTADA EN EL CONTRATO",
            "Hay cobro duplicado del procedimiento 890202 en la misma fecha",
            "CUANDO SE REVISA LA HISTORIA CLINICA NO SE EVIDENCIA LA NOTA OPERATORIA",
            "Como soporte no se anexa la epicrisis del paciente",
            "APARECE FACTURADO DOS VECES EL MISMO MEDICAMENTO",
            "Que no se evidencia orden médica para el procedimiento",
            "Indique por qué se cobra la estancia en UCI sin justificación",
            "EXISTE AUSENCIA TOTAL O PARCIAL DE SOPORTES. Se glosa CANULA no se reconoce",
            "Buen día, se glosa la factura HUS0000541440 por falta de autorización."
            " ¿Pueden enviar la respuesta antes del viernes?",
            # El código con 2 o 3 cifras, como lo reconoce el servidor
            # (`codigos_de_glosa`, \d{2,4}).
            "SO34 NO ANEXA SOPORTES ¿PORQUE?",
            "SO340 NO ANEXA SOPORTES",
            "ta0201 diferencia",
        ],
    )
    def test_las_glosas_de_las_eps_no_son_preguntas(self, tmp_path, texto):
        assert not _es_pregunta(texto, tmp_path), texto

    @pytest.mark.parametrize(
        "texto",
        [
            "Necesito saber en qué fecha se hizo la cirugía y qué médico la hizo",
            "Por favor, dígame dónde está la descripción quirúrgica",
            "Quiero saber si hay orden médica del TAC",
            "Hola, ¿dónde está la epicrisis",
            "DONDE ESTA LA DESCRIPCION QUIRURGICA DEL PACIENTE",
            "Existe la nota de enfermería del 12 de julio",
        ],
    )
    def test_las_preguntas_comunes_si(self, tmp_path, texto):
        assert _es_pregunta(texto, tmp_path), texto

    def test_el_modo_del_mas_pregunta_lo_que_no_trae_codigo(self, tmp_path):
        """Lo que la regla sola no reconoce («la fecha … y el médico …», sin
        signos) se pregunta con «+» → «Preguntarle a los PDF»."""
        assert (
            correr(
                "paDebePreguntar('la fecha de la cirugía y el médico que operó',"
                " {activa:true, apagada:false})",
                tmp_path,
            )
            == "true"
        )

    def test_con_un_codigo_es_glosa_aunque_el_modo_este_puesto(self, tmp_path):
        """Revisión en contra del 19-10: con el modo del «+» puesto, la glosa
        pegada después se mandaba a los PDF como pregunta y no se analizaba.
        Con un código de glosa, el texto es una glosa (antes esta prueba exigía
        lo contrario)."""
        assert (
            correr("paDebePreguntar('TA0201 tarifa', {activa:true, apagada:false})", tmp_path)
            == "false"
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
        assert 'data-pa-accion="modo-pregunta-no"' in h
        assert 'class="pa-pastilla' in h

    def test_cuando_lo_detecta_solo_lo_dice(self, tmp_path):
        h = correr(
            "paPastillaPreguntaHTML('¿dónde dice la fecha de la cirugía?', {activa:false, apagada:false})",
            tmp_path,
        )
        assert "Esto parece una pregunta a los soportes" in h and "es una glosa" in h
        assert 'data-pa-accion="modo-pregunta-no"' in h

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
        assert 'data-pa-accion="ver-pagina-subida" data-pa-dato="1" data-pa-dato2="6"' in h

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

    def test_sin_fecha_ni_medico_no_dice_que_no_aparecen(self, tmp_path):
        """Cambió a propósito (revisión en contra del 19-10, hallazgo 22): decía
        «no aparece en esa página» con la fecha y el médico escritos en la
        página. Vacío solo quiere decir que la IA no los dio."""
        h = _tarjeta(
            {"encontrado": True, "hallazgos": [dict(HALLAZGO, fecha="", medico="")]},
            tmp_path,
            {"subidos": ["HC_subida.pdf"]},
        )
        assert "no aparece en esa página" not in h
        assert "la inteligencia artificial no la dio: mírela con «Ver la página»" in h
        assert "la inteligencia artificial no lo dio: mírelo con «Ver la página»" in h

    def test_la_que_dio_la_ia_y_no_esta_escrita_asi(self, tmp_path):
        """Cambió a propósito (revisión c del 19-10, hallazgo 12): decía «no
        está escrita así en esa página», y el motor tampoco sabe eso (no
        reconoce toda forma de escribir una fecha, ni un apellido solo)."""
        sitio = dict(
            HALLAZGO, fecha="", medico="", fecha_sin_comprobar=True, medico_sin_comprobar=True
        )
        h = _tarjeta({"estado": "encontrado", "hallazgos": [sitio]}, tmp_path)
        assert "no aparece en esa página" not in h
        assert "no está escrit" not in h
        assert (
            "la que dio la inteligencia artificial no se pudo comprobar en esa página: mírela"
            " en el PDF" in h
        )
        assert "el que dio la inteligencia artificial no se pudo comprobar en esa página" in h
        # Lo que dijo la IA no se muestra: no está comprobado.
        assert "12/07/2026" not in h and "PEREZ GOMEZ" not in h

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
        assert "Se leyó 1 PDF: HC.pdf (10 págs., subido por usted)" in h
        # Cambió a propósito (servidor del 19-10, `paginas_leidas`): la IA vio
        # 3 de las páginas que se leyeron, no «de esas páginas» del PDF.
        assert "La inteligencia artificial vio 3 de las 10 páginas leídas." in h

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
        # La región viva es la caja de la respuesta (TestElTecladoYElLector).
        espera = correr("paPreguntaEsperaHTML(2, 'HUS<b>1')", tmp_path)
        assert "Se leen 2 PDF subidos" in espera and "HUS&lt;b&gt;1" in espera
        falta = correr("paPreguntaSinFuentesHTML()", tmp_path)
        assert "Subir soportes en PDF" in falta and "número de la factura" in falta

    def test_la_espera_con_un_solo_pdf_en_singular(self, tmp_path):
        assert "Se lee 1 PDF subido." in correr("paPreguntaEsperaHTML(1, '')", tmp_path)

    def test_lo_del_servidor_dice_de_que_factura_es(self, tmp_path):
        """Revisión en contra del 19-10: un hallazgo del servidor de radicación
        (de la factura que quedó en el campo) se veía igual que uno del PDF
        subido. La tarjeta dice de qué factura son."""
        h = _tarjeta(
            {
                "encontrado": True,
                "estado": "encontrado",
                "factura": "HUS0000541440",
                "hallazgos": [dict(HALLAZGO, archivo="HC_SERVIDOR.pdf", origen="servidor")],
                "documentos": [{"archivo": "HC_SERVIDOR.pdf", "paginas": 2, "origen": "servidor"}],
            },
            tmp_path,
        )
        assert h.count("servidor de radicación, factura HUS0000541440") == 2

    def test_sin_la_factura_del_servidor_usa_la_que_se_mando(self, tmp_path):
        h = _tarjeta(
            {
                "estado": "no_aparece",
                "documentos": [{"archivo": "HC.pdf", "paginas": 2, "origen": "servidor"}],
            },
            tmp_path,
            {"factura": "HUS<b>9"},
        )
        assert "servidor de radicación, factura HUS&lt;b&gt;9" in h

    def test_lo_subido_no_nombra_factura(self, tmp_path):
        h = _tarjeta(
            {
                "estado": "encontrado",
                "factura": "HUS0000541440",
                "hallazgos": [HALLAZGO],
                "documentos": [{"archivo": "HC_subida.pdf", "paginas": 9, "origen": "subido"}],
            },
            tmp_path,
            {"subidos": ["HC_subida.pdf"]},
        )
        assert "(subido por usted)" in h and "subido por usted, factura" not in h

    def test_sin_respuesta_no_dice_no_aparece(self, tmp_path):
        """«No aparece» solo si de verdad se leyó (la regla del propio código)."""
        h = _tarjeta(
            {
                "estado": "sin_respuesta",
                "documentos": [{"archivo": "HC.pdf", "paginas": 3, "origen": "subido"}],
            },
            tmp_path,
        )
        assert "No se pudo contestar." in h and "No aparece en los documentos" not in h

    def test_con_la_factura_escrita_no_se_le_pide_otra_vez(self, tmp_path):
        """Factura que el servidor no tiene: la tarjeta repetía «No hubo ningún
        PDF para leer» y le pedía escribir la factura que ya escribió."""
        h = _tarjeta(
            {
                "estado": "sin_respuesta",
                "respuesta": "No hubo ningún PDF para leer.",
                "aviso": "El servidor de radicación no tiene soportes de la factura HUS0000123456.",
                "factura": "HUS0000123456",
                "documentos": [],
            },
            tmp_path,
        )
        assert h.count("No hubo ningún PDF para leer") == 1
        assert "escriba la factura" not in h and "Suba los PDF con «+»" in h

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


class TestLaRespuestaNuevaDelServidor:
    """La respuesta de POST /consultas/soportes que dejó el arreglo del servidor
    (19-10, rama wip/p80-arreglos-servidor): dos estados nuevos, lo que queda
    para revisar a ojo, lo que no se pudo comprobar, el contexto de la cita,
    el puesto del PDF subido y cuántas páginas se leyeron de verdad."""

    SITIO = dict(
        HALLAZGO,
        archivo="HC.pdf (2)",
        nombre_archivo="HC.pdf",
        posicion_subido=1,
        contexto_antes="NOTA OPERATORIA:",
        contexto_despues="Paciente estable.",
    )

    def test_para_revisar_tiene_su_sello(self, tmp_path):
        h = _tarjeta({"estado": "para_revisar", "respuesta": ""}, tmp_path)
        assert "Para revisar a ojo" in h and "es-revisar" in h
        assert "Sin respuesta" not in h and ">No aparece<" not in h
        assert "no se pudo comprobar" in h  # la frase, si el servidor no la manda

    def test_incompleto_tiene_su_sello(self, tmp_path):
        h = _tarjeta(
            {
                "estado": "incompleto",
                "respuesta": "No apareció en las 12 páginas que leyó la inteligencia artificial,"
                " pero no se leyó todo lo que podía tenerlo.",
            },
            tmp_path,
        )
        assert "No se leyó todo" in h and "es-revisar" in h
        assert "Sin respuesta" not in h and ">No aparece<" not in h
        assert "No apareció en las 12 páginas" in h

    def test_incompleto_sin_frase_no_dice_no_aparece(self, tmp_path):
        h = _tarjeta({"estado": "incompleto"}, tmp_path)
        assert "quedaron páginas sin leer" in h and "No aparece en los documentos" not in h

    def test_lo_para_revisar_se_ve_con_su_motivo(self, tmp_path):
        h = _tarjeta(
            {
                "estado": "para_revisar",
                "respuesta": "Para revisar: «HC.pdf (2)», pág. 6, lo nombra.",
                "para_revisar": [
                    dict(self.SITIO, motivo="La página dice «no se realiza» justo antes.")
                ],
            },
            tmp_path,
            {"subidos": ["HC.pdf", "HC.pdf"]},
        )
        assert "Para revisar a ojo:" in h
        assert "La página dice «no se realiza» justo antes." in h
        assert "DR. JUAN CARLOS PEREZ GOMEZ" in h
        assert 'data-pa-accion="ver-pagina-subida" data-pa-dato="1" data-pa-dato2="6"' in h

    def test_lo_sin_comprobar_se_ve_marcado(self, tmp_path):
        h = _tarjeta(
            {
                "estado": "para_revisar",
                "no_comprobados": 2,
                "sin_comprobar": [
                    {
                        "archivo": "HC.pdf",
                        "pagina": 3,
                        "cita": "TEXTO QUE NO ESTA",
                        "motivo": "la cita no está escrita así en esa página",
                    },
                    {
                        "archivo": "",
                        "pagina": 0,
                        "cita": "otra cosa",
                        "motivo": "la inteligencia artificial no dijo en qué archivo ni en qué página",
                    },
                ],
                "documentos": [
                    {
                        "archivo": "HC.pdf",
                        "nombre_archivo": "HC.pdf",
                        "posicion_subido": 0,
                        "paginas": 9,
                        "paginas_leidas": 9,
                        "origen": "subido",
                    }
                ],
            },
            tmp_path,
            {"subidos": ["HC.pdf"]},
        )
        assert h.count("Sin comprobar") == 2
        assert "«TEXTO QUE NO ESTA»" in h and "la cita no está escrita así en esa página" in h
        assert "pág. 3 del archivo" in h
        # Se muestran, así que la nota vieja («no se muestran») no sale.
        assert "no se muestran" not in h
        # Se puede ir a mirar la página del PDF subido.
        assert 'data-pa-accion="ver-pagina-subida" data-pa-dato="0" data-pa-dato2="3"' in h

    def test_el_puesto_del_subido_manda_sobre_el_nombre(self, tmp_path):
        """Dos PDF subidos que se llaman igual: «Ver la página» abría siempre el
        primero."""
        h = _tarjeta(
            {"estado": "encontrado", "hallazgos": [self.SITIO]},
            tmp_path,
            {"subidos": ["HC.pdf", "HC.pdf"]},
        )
        assert 'data-pa-accion="ver-pagina-subida" data-pa-dato="1" data-pa-dato2="6"' in h
        sin_puesto = _tarjeta(
            {"estado": "encontrado", "hallazgos": [dict(self.SITIO, posicion_subido=None)]},
            tmp_path,
            {"subidos": ["HC.pdf", "HC.pdf"]},
        )
        assert "paVerPaginaSubida" not in sin_puesto

    def test_la_cita_va_con_lo_de_antes_y_lo_de_despues(self, tmp_path):
        h = _tarjeta({"estado": "encontrado", "hallazgos": [self.SITIO]}, tmp_path)
        cita = h.split('class="pa-resp-cita">', 1)[1].split("</blockquote>", 1)[0]
        assert cita.index("NOTA OPERATORIA:") < cita.index(HALLAZGO["cita"])
        assert cita.index(HALLAZGO["cita"]) < cita.index("Paciente estable.")
        assert "<b>" + HALLAZGO["cita"] + "</b>" in cita

    def test_dice_cuantas_paginas_se_leyeron_de_verdad(self, tmp_path):
        h = _tarjeta(
            {
                "estado": "incompleto",
                "documentos": [
                    {
                        "archivo": "KARDEX.pdf",
                        "paginas": 1200,
                        "paginas_leidas": 300,
                        "origen": "subido",
                    },
                    {"archivo": "HC.pdf", "paginas": 9, "paginas_leidas": 9, "origen": "subido"},
                ],
                "paginas_enviadas": 12,
            },
            tmp_path,
        )
        assert "KARDEX.pdf (se leyeron 300 de sus 1.200 págs., subido por usted)" in h
        assert "HC.pdf (9 págs., subido por usted)" in h
        assert "La inteligencia artificial vio 12 de las 309 páginas leídas." in h

    def test_lo_que_la_ia_no_vio_se_dice_si_la_frase_no_lo_dice(self, tmp_path):
        datos = {
            "hallazgos": [HALLAZGO],
            "paginas_por_fuera": [{"archivo": "KARDEX.pdf", "paginas": [7, 8, 9, 30]}],
            "paginas_recortadas": [{"archivo": "HC.pdf", "paginas": [2]}],
        }
        h = _tarjeta(dict(datos, estado="encontrado"), tmp_path)
        assert "<b>KARDEX.pdf</b>, págs. 7 a 9, 30" in h and "<b>HC.pdf</b>, pág. 2" in h
        # En «incompleto» y «para revisar», la frase del servidor ya lo dice.
        h = _tarjeta(dict(datos, estado="incompleto", hallazgos=[]), tmp_path)
        assert "KARDEX.pdf</b>, págs." not in h

    def test_escapa_lo_nuevo(self, tmp_path):
        malo = "<script>alert(1)</script><img src=x onerror=alert(2)>"
        h = _tarjeta(
            {
                "estado": "para_revisar",
                "respuesta": malo,
                "para_revisar": [
                    dict(self.SITIO, motivo=malo, contexto_antes=malo, contexto_despues=malo)
                ],
                "sin_comprobar": [{"archivo": malo, "pagina": 2, "cita": malo, "motivo": malo}],
                "paginas_por_fuera": [{"archivo": malo, "paginas": [1]}],
                "documentos": [
                    {"archivo": malo, "paginas": 3, "paginas_leidas": 2, "origen": "subido"}
                ],
            },
            tmp_path,
        )
        assert "<script>" not in h and "<img" not in h


class TestLoQueNoSeLeyoEnLaTarjeta:
    """Revisión en contra del 19-10 (segunda vuelta), hallazgos 19 y 20: los
    datos nuevos del servidor, en la tarjeta."""

    DQX = {
        "nombre_archivo": "DQX_900006037_HUS538275.pdf",
        "motivo": "solo caben 5 documentos por consulta",
        "podia_tenerlo": True,
    }
    RIPS = {"nombre_archivo": "RIPS.json", "motivo": "no es un PDF", "podia_tenerlo": False}
    INCOMPLETO = (
        "No apareció en las 6 páginas que leyó la inteligencia artificial, pero no se leyó todo"
        " lo que podía tenerlo: no se leyó 1 documento que podía tenerlo"
        " («DQX_900006037_HUS538275.pdf»: solo caben 5 documentos por consulta)."
    )

    def test_el_documento_que_podia_tenerlo_se_marca(self, tmp_path):
        h = _tarjeta(
            {"estado": "encontrado", "hallazgos": [HALLAZGO], "soportes_omitidos": [self.DQX]},
            tmp_path,
        )
        assert (
            "No se leyó <b>DQX_900006037_HUS538275.pdf</b>: solo caben 5 documentos por"
            " consulta. Podía tenerlo: revíselo a ojo." in h
        )

    def test_el_que_no_podia_no(self, tmp_path):
        h = _tarjeta({"estado": "no_aparece", "soportes_omitidos": [self.RIPS]}, tmp_path)
        assert "No se leyó <b>RIPS.json</b>: no es un PDF." in h and "Podía tenerlo" not in h

    def test_incompleto_lo_dice_una_vez(self, tmp_path):
        """La frase del servidor ya nombra el documento: abajo no se repite,
        y el RIPS (que no podía tenerlo) sí se dice."""
        h = _tarjeta(
            {
                "estado": "incompleto",
                "respuesta": self.INCOMPLETO,
                # El servidor marca los que la frase nombra (revisión c, hallazgos 7 y 15).
                "soportes_omitidos": [dict(self.DQX, en_la_frase=True), self.RIPS],
                "documentos": [{"archivo": "HC.pdf", "paginas": 6, "origen": "servidor"}],
                "paginas_enviadas": 6,
            },
            tmp_path,
        )
        assert "No se leyó todo" in h and ">No aparece<" not in h
        assert h.count("DQX_900006037_HUS538275.pdf") == 1
        assert "No se leyó <b>RIPS.json</b>: no es un PDF." in h
        assert "La inteligencia artificial vio 6 de las 6 páginas leídas." in h

    def test_las_paginas_que_lo_pueden_decir_con_otras_palabras(self, tmp_path):
        sin_ver = [{"archivo": "HC.pdf", "paginas": [6, 7, 8, 9, 12]}]
        h = _tarjeta(
            {
                "estado": "encontrado",
                "hallazgos": [HALLAZGO],
                "paginas_sin_ver_otras_palabras": sin_ver,
            },
            tmp_path,
        )
        assert (
            "No usan las palabras de la pregunta y la inteligencia artificial no las vio (pueden"
            " decirlo con otras): <b>HC.pdf</b>, págs. 6 a 9, 12." in h
        )
        # En «incompleto», la frase del servidor ya lo dice.
        h = _tarjeta({"estado": "incompleto", "paginas_sin_ver_otras_palabras": sin_ver}, tmp_path)
        assert "No usan las palabras de la pregunta" not in h

    def test_escapa_lo_nuevo(self, tmp_path):
        malo = "<script>alert(1)</script><img src=x onerror=alert(2)>"
        h = _tarjeta(
            {
                "estado": "encontrado",
                "hallazgos": [dict(HALLAZGO, fecha="", fecha_sin_comprobar=True)],
                "paginas_sin_ver_otras_palabras": [{"archivo": malo, "paginas": [1]}],
                "soportes_omitidos": [
                    {"nombre_archivo": malo, "motivo": malo, "podia_tenerlo": True}
                ],
            },
            tmp_path,
        )
        assert "<script>" not in h and "<img" not in h


# Una página de mentira para correr en Node lo que lee y escribe los campos de
# «Analizar glosa»: la caja, la factura, las fechas, los PDF, las pastillas, la
# flecha y la zona del resultado.
_PAGINA = r"""
var window = globalThis;
var _el = {};
function _nodo(id){
  var attrs = {}, clases = {};
  var n = {id: id || '', value: '', innerHTML: '', options: [], children: [], parentNode: null,
    disabled: false, _clics: 0,
    classList: {
      toggle: function(c, on){ if(on === undefined) on = !clases[c]; if(on) clases[c] = true; else delete clases[c]; },
      add: function(c){ clases[c] = true; }, remove: function(c){ delete clases[c]; },
      contains: function(c){ return !!clases[c]; }
    },
    getAttribute: function(k){ return (k in attrs) ? attrs[k] : null; },
    setAttribute: function(k, v){ attrs[k] = String(v); },
    removeAttribute: function(k){ delete attrs[k]; },
    focus: function(){ document.activeElement = n; },
    select: function(){ n._seleccion = true; },
    click: function(){ n._clics++; },
    scrollIntoView: function(){},
    contains: function(o){ while(o){ if(o === n) return true; o = o.parentNode; } return false; },
    insertBefore: function(c, ref){ var i = n.children.indexOf(ref); if(i < 0) n.children.push(c);
      else n.children.splice(i, 0, c); c.parentNode = n; if(c.id) _el[c.id] = c; return c; },
    removeChild: function(c){ var i = n.children.indexOf(c); if(i >= 0) n.children.splice(i, 1);
      c.parentNode = null; if(c.id && _el[c.id] === c) delete _el[c.id]; return c; },
    querySelector: function(){ return null; },
    insertAdjacentHTML: function(){}
  };
  Object.defineProperty(n, 'firstChild', {get: function(){ return n.children[0] || null; }});
  if(id) _el[id] = n;
  return n;
}
document.getElementById = function(id){ return _el[id] || null; };
document.createElement = function(){ return _nodo(''); };
document.activeElement = null;
function _normalizarParaMatch(s){ return String(s || '').toUpperCase().replace(/[^A-Z0-9 ]/g, ' ').replace(/\s+/g, ' ').trim(); }
function authH(){ return {}; }
var _avisos = [];
function toast(t){ _avisos.push(t); }
['f-glosa', 'f-factura', 'f-radicado', 'f-rad', 'f-rec', 'f-valacp', 'etapa-v', 'tono-v', 'pa-pastillas',
 'pa-chip-eps', 'pa-chip-eps-txt', 'btn-analizar', 'result-area', 'pa-pregunta-pastilla'].forEach(function(id){ _nodo(id); });
_nodo('eps-sel').options = [{value: 'OTRA / SIN DEFINIR'}, {value: 'COOSALUD'}, {value: 'DISPENSARIO MEDICO'}];
_el['eps-sel'].value = 'OTRA / SIN DEFINIR';
_el['f-valacp'].value = '0';
// El campo de los PDF: escribir '' en su value lo vacía, como en el navegador.
var _archivos = [];
var _pdf = _nodo('f-pdf');
Object.defineProperty(_pdf, 'files', {get: function(){ return _archivos; }, set: function(v){ _archivos = v; }});
Object.defineProperty(_pdf, 'value', {get: function(){ return ''; }, set: function(v){ if(v === '') _archivos = []; }});
function _subir(nombre){ _archivos = [new File(['%PDF-1.4'], nombre, {type: 'application/pdf'})]; }
// Sin el servidor de radicación (cada consulta queda en el registro de acceso).
paSoportesDelServidor = function(){};
// Lo que hace el navegador al escribir, borrar o pegar en la caja: el
// oninput de #f-glosa y después el «input» de paAjustarCajaPregunta.
function _caja(texto, tipo){
  _el['f-glosa'].value = texto;
  paCambioDeTexto({inputType: tipo});
  paPintarPastillas();
  paAjustarCajaPregunta();
}
function _pegar(t){ _caja(t, 'insertFromPaste'); }
function _vaciar(){ _caja('', 'deleteContentBackward'); }
function _teclear(t){ for(var i = 1; i <= t.length; i++) _caja(t.slice(0, i), 'insertText'); }
// Una glosa pegada, con su entidad, su factura, sus fechas y un PDF subido.
function _conGlosa(t){
  _pegar(t);
  _el['eps-sel'].value = 'COOSALUD';
  _el['f-factura'].value = 'HUS0000541440';
  _el['f-rad'].value = '2026-09-01'; _el['f-rec'].value = '2026-09-20';
  _subir('HC_PRUEBA.pdf');
  paPintarPastillas();
  _avisos = [];
}
// Como la deja abrir la #77 de Mis glosas: la caja vacía, para escoger un concepto.
function _abrirLa77(){
  _el['eps-sel'].value = 'COOSALUD';
  _el['f-factura'].value = 'HUS0000541440';
  _el['f-rad'].value = '2026-09-01'; _el['f-rec'].value = '2026-09-20';
  _el['f-glosa'].value = '';
  window._glosa_id_actual = 77;
  paPintarPastillas();
  _avisos = [];
}
function _estado(){
  return {pdfs: _archivos.length, factura: _el['f-factura'].value, frad: _el['f-rad'].value,
    eps: _el['eps-sel'].value, abierta: window._glosa_id_actual || null, avisos: _avisos,
    pregunta: paDebePreguntar()};
}
// El servidor de /consultas/soportes: cada prueba dice qué contesta.
var _llamadas = [];
var _contestar = function(){ return Promise.reject(new TypeError('sin red')); };
function fetch(url, op){
  var b = op && op.body;
  _llamadas.push({url: url, factura: b && b.get ? b.get('factura') : null,
    pregunta: b && b.get ? b.get('pregunta') : null, archivos: b && b.getAll ? b.getAll('archivos').length : 0});
  return _contestar(url, op);
}
function _json(d){ return Promise.resolve({ok: true, status: 200, json: function(){ return Promise.resolve(d); }}); }
"""

GLOSA = (
    "COOSALUD EPS. TA0201 DIFERENCIA EN EL VALOR DE LA CONSULTA. FACTURA HUS0000541440."
    " VALOR OBJETADO $ 85.000. SE OBJETA EL MAYOR VALOR COBRADO FRENTE A LA TARIFA PACTADA."
)
OTRA_GLOSA = (
    "DISPENSARIO MEDICO. SO3401 FALTA LA EPICRISIS DE LA ATENCION DE URGENCIAS DEL"
    " PACIENTE. VALOR $ 230.000"
)
PREGUNTA = "¿En dónde dice que se le realizó el procedimiento, la fecha y el médico?"


def _pagina(pasos: str, tmp_path: Path):
    """Corre `pasos` sobre la página de mentira y devuelve `_estado()`."""
    return json.loads(correr("JSON.stringify(_estado())", tmp_path, _PAGINA + pasos))


class TestLaPreguntaNoEsOtraGlosa:
    """Revisión en contra del 19-10 (hallazgos 1 y 4). Una pregunta a los PDF
    no es «otra glosa»: es sobre los PDF, la factura y la glosa abierta que ya
    están. Vaciar la caja tampoco decide nada: decide la GLOSA que llegue
    después, comparada con la última glosa que hubo (la regla del 19-10 de
    Yesid, COOSALUD encima del Dispensario, sigue)."""

    def test_vaciar_y_escribir_la_pregunta_no_quita_los_pdf(self, tmp_path):
        r = _pagina(
            f"_conGlosa({json.dumps(GLOSA)}); _vaciar(); _teclear({json.dumps(PREGUNTA)});",
            tmp_path,
        )
        assert r["pdfs"] == 1 and r["factura"] == "HUS0000541440" and r["eps"] == "COOSALUD"
        assert r["avisos"] == [] and r["pregunta"] is True

    def test_pegar_la_pregunta_encima_no_quita_nada_ni_avisa(self, tmp_path):
        r = _pagina(f"_conGlosa({json.dumps(GLOSA)}); _pegar({json.dumps(PREGUNTA)});", tmp_path)
        assert r["pdfs"] == 1 and r["factura"] == "HUS0000541440" and r["frad"] == "2026-09-01"
        assert r["avisos"] == []

    def test_la_pregunta_nombra_otra_factura_y_tampoco(self, tmp_path):
        r = _pagina(
            f"_conGlosa({json.dumps(GLOSA)});"
            " _pegar('¿Qué médico operó al paciente de la factura HUS0000999999?');",
            tmp_path,
        )
        assert r["pdfs"] == 1 and r["factura"] == "HUS0000541440" and r["avisos"] == []

    def test_con_la_glosa_abierta_preguntar_y_vaciar_no_la_suelta(self, tmp_path):
        r = _pagina(
            "_abrirLa77(); _teclear('¿Qué médico hizo la cirugía y en qué fecha?'); _vaciar();",
            tmp_path,
        )
        assert r["abierta"] == 77 and r["factura"] == "HUS0000541440"
        assert r["frad"] == "2026-09-01" and r["avisos"] == []

    def test_con_la_glosa_abierta_pegar_la_pregunta_no_la_suelta_ni_avisa_en_falso(self, tmp_path):
        r = _pagina(
            "_abrirLa77(); _pegar('¿Qué médico hizo la cirugía y en qué fecha?');", tmp_path
        )
        assert r["abierta"] == 77 and r["avisos"] == [] and r["pregunta"] is True

    def test_con_la_glosa_abierta_el_concepto_pegado_tras_la_pregunta_se_analiza(self, tmp_path):
        r = _pagina(
            "_abrirLa77(); _pegar('¿Qué médico hizo la cirugía y en qué fecha?');"
            " _pegar('TA0201 DIFERENCIA EN EL VALOR DE LA CONSULTA $ 85.000');",
            tmp_path,
        )
        assert r["abierta"] is None and r["factura"] == "HUS0000541440"
        assert r["avisos"] == ["Se analiza lo pegado"]

    def test_vaciar_y_pegar_otra_glosa_si_es_otra_glosa(self, tmp_path):
        r = _pagina(
            f"_conGlosa({json.dumps(GLOSA)}); _vaciar(); _pegar({json.dumps(OTRA_GLOSA)});",
            tmp_path,
        )
        assert r["pdfs"] == 0 and r["factura"] == "" and r["eps"] == "OTRA / SIN DEFINIR"
        assert r["avisos"] == ["Glosa nueva"]

    def test_vaciar_y_pegar_la_misma_glosa_no_quita_nada(self, tmp_path):
        r = _pagina(
            f"_conGlosa({json.dumps(GLOSA)}); _vaciar(); _pegar({json.dumps(GLOSA)});", tmp_path
        )
        assert r["pdfs"] == 1 and r["factura"] == "HUS0000541440" and r["avisos"] == []

    def test_tras_la_pregunta_otra_glosa_pegada_si_es_otra(self, tmp_path):
        r = _pagina(
            f"_conGlosa({json.dumps(GLOSA)}); _pegar({json.dumps(PREGUNTA)});"
            f" _pegar({json.dumps(OTRA_GLOSA)});",
            tmp_path,
        )
        assert r["pdfs"] == 0 and r["avisos"] == ["Glosa nueva"]

    def test_tras_la_pregunta_la_misma_glosa_pegada_no(self, tmp_path):
        r = _pagina(
            f"_conGlosa({json.dumps(GLOSA)}); _pegar({json.dumps(PREGUNTA)});"
            f" _pegar({json.dumps(GLOSA)});",
            tmp_path,
        )
        assert r["pdfs"] == 1 and r["avisos"] == []

    def test_otra_glosa_escrita_a_mano_se_decide_en_la_flecha(self, tmp_path):
        """Escribir no decide (una tecla no es otra glosa, 19-10): mientras se
        escribe no se quita nada; al tocar la flecha, si no es la glosa de
        antes, se quitan sus datos y se avisa."""
        mientras = _pagina(
            f"_conGlosa({json.dumps(GLOSA)}); _vaciar(); _teclear({json.dumps(OTRA_GLOSA)});",
            tmp_path,
        )
        assert mientras["pdfs"] == 1 and mientras["avisos"] == []
        r = _pagina(
            f"_conGlosa({json.dumps(GLOSA)}); _vaciar(); _teclear({json.dumps(OTRA_GLOSA)});"
            " paDecidirGlosaEscrita();",
            tmp_path,
        )
        assert r["pdfs"] == 0 and r["factura"] == "" and r["avisos"] == ["Glosa nueva"]

    def test_la_misma_glosa_escrita_otra_vez_no(self, tmp_path):
        r = _pagina(
            f"_conGlosa({json.dumps(GLOSA)}); _vaciar(); _teclear({json.dumps(GLOSA)});"
            " paDecidirGlosaEscrita();",
            tmp_path,
        )
        assert r["pdfs"] == 1 and r["avisos"] == []

    def test_corregir_la_glosa_sigue_sin_quitar_nada(self, tmp_path):
        r = _pagina(
            f"_conGlosa({json.dumps(GLOSA)});"
            f" _caja({json.dumps(GLOSA + ' Y LA OBSERVACION')}, 'insertText');"
            " paDecidirGlosaEscrita();",
            tmp_path,
        )
        assert r["pdfs"] == 1 and r["avisos"] == []

    def test_la_flecha_lo_decide_antes_de_la_guia(self):
        cuerpo = HTML.split("function paEnviar(){", 1)[1].split("\n}\n", 1)[0]
        pregunta = cuerpo.index("if(paDebePreguntar()) return paPreguntarALosSoportes();")
        decide = cuerpo.index("paDecidirGlosaEscrita();")
        assert pregunta < decide < cuerpo.index("if(window._glosa_id_actual){")
        assert decide < cuerpo.index("paQueFalta(")


class TestElModoDelMasSeApaga:
    """Revisión en contra del 19-10 (hallazgo 2): el modo «Preguntarle a los
    PDF» del «+» no se apagaba y la glosa pegada después se mandaba como
    pregunta, gastando un cupo de IA."""

    def test_pegar_una_glosa_lo_apaga(self, tmp_path):
        r = json.loads(
            correr(
                "JSON.stringify([PA_PREGUNTA.activa, paDebePreguntar(), _el['btn-analizar'].getAttribute('aria-label')])",
                tmp_path,
                _PAGINA
                + "paModoPregunta(true); _teclear('fecha de la cirugía');"
                + f" _vaciar(); _pegar({json.dumps(GLOSA)});",
            )
        )
        assert r == [False, False, "Analizar la glosa"]

    def test_olvidar_la_glosa_lo_apaga(self, tmp_path):
        r = correr(
            "PA_PREGUNTA.activa",
            tmp_path,
            _PAGINA + "paModoPregunta(true); paOlvidarLaGlosaAnterior();",
        )
        assert r == "false"

    def test_abrir_otra_glosa_de_mis_glosas_lo_apaga(self, tmp_path):
        """Y el botón lo dice, aunque las pastillas no cambien."""
        r = correr(
            "[PA_PREGUNTA.activa, _el['btn-analizar'].getAttribute('aria-label')].join()",
            tmp_path,
            _PAGINA + "paModoPregunta(true); _abrirLa77();",
        )
        assert r == "false,Analizar la glosa"

    def test_vaciar_la_caja_no_lo_apaga(self, tmp_path):
        """Vaciar la caja para escribir la siguiente pregunta no lo apaga: el
        gestor lo escogió y la pastilla lo dice."""
        r = correr(
            "PA_PREGUNTA.activa",
            tmp_path,
            _PAGINA + "paModoPregunta(true); _teclear('fecha de la cirugía'); _vaciar();",
        )
        assert r == "true"

    def test_con_una_glosa_en_la_caja_la_pastilla_no_dice_que_pregunta(self, tmp_path):
        h = correr(
            "paPastillaPreguntaHTML('TA0201 tarifa', {activa:true, apagada:false})", tmp_path
        )
        assert "escriba la pregunta" in h and 'data-pa-accion="modo-pregunta-no"' in h


class TestLaPreguntaVaALaFacturaQueNombra:
    """Revisión en contra del 19-10 (hallazgo 3): la factura que quedó en el
    campo, de la glosa anterior, ganaba sobre la que el gestor escribe en la
    pregunta. Un valor que el auditor da de forma explícita se usa tal cual."""

    def test_manda_la_de_la_pregunta(self, tmp_path):
        r = correr_async(
            "_contestar = function(){ return _json({estado:'no_aparece', documentos:[]}); };"
            "await paPreguntarALosSoportes(); return _llamadas[0];",
            tmp_path,
            _PAGINA
            + f"_conGlosa({json.dumps(GLOSA)});"
            + " _pegar('¿Qué médico operó al paciente de la factura HUS0000999999?');",
        )
        assert r["url"] == "/consultas/soportes" and r["factura"] == "HUS0000999999"
        assert r["archivos"] == 1

    def test_sin_factura_en_la_pregunta_la_del_campo(self, tmp_path):
        r = correr_async(
            "_contestar = function(){ return _json({estado:'no_aparece', documentos:[]}); };"
            "await paPreguntarALosSoportes(); return _llamadas[0].factura;",
            tmp_path,
            _PAGINA + f"_conGlosa({json.dumps(GLOSA)}); _pegar({json.dumps(PREGUNTA)});",
        )
        assert r == "HUS0000541440"

    def test_la_misma_factura_escrita_corta_va_como_la_del_campo(self, tmp_path):
        r = correr_async(
            "_contestar = function(){ return _json({estado:'no_aparece', documentos:[]}); };"
            "await paPreguntarALosSoportes(); return _llamadas[0].factura;",
            tmp_path,
            _PAGINA
            + f"_conGlosa({json.dumps(GLOSA)}); _pegar('¿Dónde está la epicrisis de la HUS541440?');",
        )
        assert r == "HUS0000541440"

    def test_la_pastilla_dice_la_factura_que_se_va_a_usar(self, tmp_path):
        h = correr(
            "_el['pa-pastillas'].innerHTML",
            tmp_path,
            _PAGINA
            + f"_conGlosa({json.dumps(GLOSA)});"
            + " _pegar('¿Qué médico operó al paciente de la factura HUS0000999999?');",
        )
        assert "HUS0000999999" in h and "HUS0000541440" not in h
        assert 'data-pa-accion="editar" data-pa-dato="factura"' not in h


class TestLaEsperaSeCancela:
    """Revisión en contra del 19-10 (hallazgo 6): «Nueva glosa» durante la
    espera dejaba la flecha bloqueada («Ya se está analizando») y la respuesta
    vieja aparecía encima de la glosa nueva."""

    CONTESTA_DESPUES = (
        "var _soltar = null;"
        "_contestar = function(url, op){ return new Promise(function(ok, mal){"
        "  _soltar = function(){ ok({ok:true, status:200, json:function(){"
        "    return Promise.resolve({estado:'encontrado', respuesta:'RESPUESTA VIEJA', hallazgos:[], documentos:[]}); }}); };"
        "  if(op && op.signal) op.signal.addEventListener('abort', function(){"
        "    var e = new Error('cancelada'); e.name = 'AbortError'; mal(e); });"
        "}); };"
    )

    def test_nueva_glosa_cancela_y_no_pinta_lo_viejo(self, tmp_path):
        r = correr_async(
            "var p = paPreguntarALosSoportes();"
            "var durante = _el['btn-analizar'].disabled;"
            "var espera = !!_el['pa-resp-pdf-caja'];"
            "paOlvidarLaGlosaAnterior();"  # lo que hace «Nueva glosa»
            "var tras = _el['btn-analizar'].disabled;"
            "if(_soltar) _soltar();"
            "await p;"
            "var c = _el['pa-resp-pdf-caja'];"
            "return {durante: durante, espera: espera, tras: tras, caja: c ? c.innerHTML : null,"
            " fin: _el['btn-analizar'].disabled};",
            tmp_path,
            _PAGINA
            + self.CONTESTA_DESPUES
            + f"_conGlosa({json.dumps(GLOSA)}); _pegar({json.dumps(PREGUNTA)});",
        )
        assert r["durante"] is True and r["espera"] is True
        assert r["tras"] is False, "la flecha seguía bloqueada"
        assert r["caja"] is None, "la respuesta vieja se pintó sobre la glosa nueva"
        assert r["fin"] is False

    def test_sin_cancelar_si_se_pinta(self, tmp_path):
        r = correr_async(
            "var p = paPreguntarALosSoportes(); _soltar(); await p;"
            "return [_el['pa-resp-pdf-caja'].innerHTML.indexOf('RESPUESTA VIEJA') >= 0,"
            " _el['btn-analizar'].disabled];",
            tmp_path,
            _PAGINA
            + self.CONTESTA_DESPUES
            + f"_conGlosa({json.dumps(GLOSA)}); _pegar({json.dumps(PREGUNTA)});",
        )
        assert r == [True, False]

    def test_nueva_glosa_olvida_la_glosa_anterior(self):
        cuerpo = HTML.split("function nuevaGlosa(){", 1)[1].split("\n}\n", 1)[0]
        assert "paOlvidarLaGlosaAnterior()" in cuerpo
        limpia = HTML.split("function paOlvidarLaGlosaAnterior(){", 1)[1].split("\n}\n", 1)[0]
        assert "paCancelarPregunta()" in limpia


class TestLoQueContestaElServidor:
    """Revisión en contra del 19-10 (hallazgo 8)."""

    def test_un_200_que_no_es_json_es_un_error_no_un_no_aparece(self, tmp_path):
        h = correr_async(
            "_contestar = function(){ return Promise.resolve({ok:true, status:200,"
            " json:function(){ return Promise.reject(new SyntaxError('no es JSON')); }}); };"
            "await paPreguntarALosSoportes(); return _el['pa-resp-pdf-caja'].innerHTML;",
            tmp_path,
            _PAGINA + f"_conGlosa({json.dumps(GLOSA)}); _pegar({json.dumps(PREGUNTA)});",
        )
        assert "no se pudo leer" in h and "Volver a intentar" in h
        assert "No aparece" not in h and "No hubo ningún PDF" not in h

    def test_la_red_caida_se_dice(self, tmp_path):
        h = correr_async(
            "await paPreguntarALosSoportes(); return _el['pa-resp-pdf-caja'].innerHTML;",
            tmp_path,
            _PAGINA + f"_conGlosa({json.dumps(GLOSA)}); _pegar({json.dumps(PREGUNTA)});",
        )
        assert "No se pudo conectar con el motor" in h


class TestDanPiensaMientrasPregunta:
    """23-11-2026. Yesid: «esta analizando la glosa pero no sale DAN pensando ni
    nada». DAN piensa mientras se espera la respuesta de los soportes, y deja de
    pensar al terminar, haya respuesta o se haya caído la red."""

    def test_con_respuesta(self, tmp_path):
        r = correr_async(
            "_contestar = function(){ return _json({estado:'no_aparece', documentos:[]}); };"
            "await paPreguntarALosSoportes(); return _dan;",
            tmp_path,
            _PAGINA + f"_conGlosa({json.dumps(GLOSA)}); _pegar({json.dumps(PREGUNTA)});",
        )
        assert r == [True, False]

    def test_con_la_red_caida(self, tmp_path):
        r = correr_async(
            "await paPreguntarALosSoportes(); return _dan;",
            tmp_path,
            _PAGINA + f"_conGlosa({json.dumps(GLOSA)}); _pegar({json.dumps(PREGUNTA)});",
        )
        assert r == [True, False]


class TestElTecladoYElLector:
    """Revisión en contra del 19-10 (hallazgos 9 y 12)."""

    def test_es_una_glosa_devuelve_el_foco_a_la_caja(self, tmp_path):
        r = correr(
            "document.activeElement === _el['f-glosa']",
            tmp_path,
            _PAGINA + "_pegar('¿dónde está la epicrisis?'); document.activeElement = null;"
            " paModoPregunta(false);",
        )
        assert r == "true"

    def test_es_una_glosa_repinta_las_pastillas_de_la_glosa(self, tmp_path):
        h = correr(
            "_el['pa-pastillas'].innerHTML",
            tmp_path,
            _PAGINA
            + "_pegar('¿Hay orden médica del TAC de la factura HUS0000541440?');"
            + " var antes = _el['pa-pastillas'].innerHTML;"
            + " if(antes.indexOf('Etapa:') >= 0) throw new Error('en modo pregunta no va la etapa');"
            + " paModoPregunta(false);",
        )
        assert "Etapa:" in h and "Faltan las fechas" in h

    def test_preguntarle_a_los_pdf_repinta_y_deja_escribir_encima(self, tmp_path):
        r = json.loads(
            correr(
                "JSON.stringify([_el['pa-pastillas'].innerHTML.indexOf('Etapa:'),"
                " !!_el['f-glosa']._seleccion, document.activeElement === _el['f-glosa']])",
                tmp_path,
                _PAGINA + "_pegar('DISPENSARIO MEDICO. FALTA LA EPICRISIS DEL PACIENTE');"
                " paModoPregunta(true);",
            )
        )
        assert r == [-1, True, True]

    def test_la_respuesta_cae_en_una_sola_region_viva(self, tmp_path):
        r = json.loads(
            correr(
                "JSON.stringify([_a === _el['pa-resp-pdf-caja'], _a.getAttribute('aria-live'),"
                " _a.innerHTML])",
                tmp_path,
                _PAGINA
                + "_paPintarRespuestaPdf('<p>espera</p>'); var _a = _el['pa-resp-pdf-caja'];"
                " _paPintarRespuestaPdf('<p>respuesta</p>');",
            )
        )
        assert r == [True, "polite", "<p>respuesta</p>"]

    def test_cerrar_devuelve_el_foco_a_la_caja(self, tmp_path):
        r = correr(
            "[document.activeElement === _el['f-glosa'], _el['pa-resp-pdf-caja'] === undefined].join()",
            tmp_path,
            _PAGINA + "_paPintarRespuestaPdf('<p>respuesta</p>');"
            " var _boton = _nodo(''); _boton.parentNode = _el['pa-resp-pdf-caja'];"
            " document.activeElement = _boton; paCerrarRespuestaPdf();",
        )
        assert r == "true,true"


class TestLaPreguntaNoSeVeComoGlosa:
    """Revisión en contra del 19-10 (hallazgos 10 y 11)."""

    def test_la_entidad_no_sale_en_rojo_con_una_pregunta(self, tmp_path):
        r = correr(
            "[_p, _el['pa-chip-eps'].classList.contains('pa-falta')].join()",
            tmp_path,
            _PAGINA
            + f"_pegar({json.dumps(OTRA_GLOSA)}); var _p = _el['pa-chip-eps'].classList.contains('pa-falta');"
            + " _vaciar(); _pegar('¿En dónde está la descripción quirúrgica del paciente?');",
        )
        assert r == "true,false"

    def test_con_pdf_subido_no_falta_la_factura(self, tmp_path):
        h = correr(
            "paPastillasHTML("
            + json.dumps({"texto": "¿dónde dice?", "pregunta": True, "pdfs": ["HC.pdf"]})
            + ")",
            tmp_path,
        )
        assert "Sin factura" not in h and "pa-falta" not in h and "HC.pdf" in h

    def test_sin_pdf_ni_factura_dice_que_hace_falta(self, tmp_path):
        h = correr(
            "paPastillasHTML(" + json.dumps({"texto": "¿dónde dice?", "pregunta": True}) + ")",
            tmp_path,
        )
        assert "pa-falta" in h and "súbalos con «+»" in h and "factura en la pregunta" in h

    def test_la_entidad_que_choca_no_se_ofrece_en_una_pregunta(self, tmp_path):
        h = correr(
            "paPastillasHTML("
            + json.dumps(
                {
                    "texto": "¿qué dice la autorización de COOSALUD?",
                    "pregunta": True,
                    "eps": "DISPENSARIO MEDICO",
                    "eps_en_texto": "COOSALUD",
                    "pdfs": ["HC.pdf"],
                }
            )
            + ")",
            tmp_path,
        )
        assert 'data-pa-accion="usar-entidad"' not in h

    def test_con_la_glosa_abierta_no_promete_rehacer_el_dictamen(self, tmp_path):
        h = correr(
            "paPastillasHTML("
            + json.dumps(
                {
                    "texto": "¿Qué médico hizo la cirugía?",
                    "glosa_abierta": 77,
                    "pregunta": True,
                    "factura": "HUS0000541440",
                }
            )
            + ")",
            tmp_path,
        )
        assert "rehace su dictamen" not in h
        assert "Glosa #77 abierta" in h and "le pregunta a los PDF" in h

    def test_el_recuadro_de_contrato_y_tarifa_no_sale_debajo_de_una_pregunta(self):
        cuerpo = HTML.split("async function paPreviewLive(){", 1)[1].split("\n}\n", 1)[0]
        i = cuerpo.index("paDebePreguntar(texto)")
        assert i < cuerpo.index("fetch('/analizar/preview'")
        # Ni cuando la glosa se cambió por una pregunta mientras contestaba.
        assert cuerpo.index("fetch('/analizar/preview'") < cuerpo.rindex("paDebePreguntar()")
        assert cuerpo.rindex("paDebePreguntar()") < cuerpo.index("paRenderPreview(d)")

    def test_un_nombre_largo_no_se_sale_de_la_tarjeta(self):
        regla = HTML.split(".pa-resp-pdf{", 1)[1].split("}", 1)[0]
        assert "overflow-wrap:anywhere" in regla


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
        assert 'data-pa-accion="preguntar-pdf"' in menu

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


# Las pastillas de verdad guardan los avisos que se les agregan, y se pueden
# buscar por su clase (la página de mentira de arriba los bota).
_AVISOS_DE_LAS_PASTILLAS = r"""
var _pp = _el['pa-pastillas'];
_pp.insertAdjacentHTML = function(donde, html){ _pp.children.push({html: html, parentNode: _pp, id: ''}); };
_pp.querySelector = function(sel){
  var re = new RegExp('class="(?:[^"]*\\s)?' + sel.slice(1) + '(?=[\\s"])');
  for(var i = 0; i < _pp.children.length; i++){ if(re.test(_pp.children[i].html)) return _pp.children[i]; }
  return null;
};
PA_SOPORTES['HUS0000541440'] = {estado: 'listo', total: 7};
function _avisosPdf(){ return _pp.children.map(function(c){ return c.html; }); }
"""


class TestElAvisoDelPdfEnModoPregunta:
    """Revisión en contra del 19-10, hallazgo 29: con una pregunta salía el
    aviso del análisis («empezando por los que pide la causal; la lista
    completa sí la recibe… mismo nombre no se lee dos veces»), que no es lo
    que hace /consultas/soportes."""

    def _avisos(self, pasos: str, tmp_path: Path) -> list[str]:
        return json.loads(
            correr(
                "JSON.stringify(_avisosPdf())", tmp_path, _PAGINA + _AVISOS_DE_LAS_PASTILLAS + pasos
            )
        )

    def test_con_una_pregunta_dice_lo_que_hace_la_pregunta(self, tmp_path):
        from app.services import consulta_soportes as cs

        avisos = self._avisos(
            "_el['f-factura'].value = 'HUS0000541440'; _subir('HC_PRUEBA.pdf');"
            f" _pegar({json.dumps(PREGUNTA)});",
            tmp_path,
        )
        assert len(avisos) == 1 and "pa-aviso-pdf-pregunta" in avisos[0]
        aviso = avisos[0]
        assert f"hasta {cs.MAX_DEL_SERVIDOR} de los 7" in aviso
        assert "la historia clínica primero" in aviso and "No se paga OCR" in aviso
        assert "si se llama igual pero es otro, se leen los dos" in aviso
        for falso in ("causal", "la lista completa", "mismo nombre"):
            assert falso not in aviso, falso

    def test_con_una_glosa_sigue_el_del_analisis(self, tmp_path):
        avisos = self._avisos(f"_conGlosa({json.dumps(GLOSA)});", tmp_path)
        assert len(avisos) == 1 and 'class="pa-aviso pa-aviso-pdf"' in avisos[0]
        assert "pide la causal" in avisos[0]

    def test_al_pasar_de_glosa_a_pregunta_se_cambia(self, tmp_path):
        avisos = self._avisos(
            f"_conGlosa({json.dumps(GLOSA)}); _pegar({json.dumps(PREGUNTA)});", tmp_path
        )
        assert len(avisos) == 1 and "pa-aviso-pdf-pregunta" in avisos[0]
        avisos = self._avisos(
            f"_conGlosa({json.dumps(GLOSA)}); _pegar({json.dumps(PREGUNTA)});"
            f" _pegar({json.dumps(GLOSA)});",
            tmp_path,
        )
        assert len(avisos) == 1 and "pide la causal" in avisos[0]


def test_con_una_sola_pagina_la_frase_no_dice_1_de_las_1():
    """«La inteligencia artificial vio 1 de las 1 página leída» (revisión del
    19-10): con una sola página se dice «la única página leída»."""
    cuerpo = HTML.split("function paRespuestaSoportesHTML", 1)[1][:20000]
    assert "vio la única página leída." in cuerpo
    assert "' página leída.'" not in cuerpo


# ── Revisión en contra c del 19-10 (tercera ronda) ──────────────────────────


class TestLosDocumentosQueLaFraseNoNombra:
    """Hallazgos 7 y 15: la frase del servidor nombra los primeros 6
    documentos sin leer que podían tenerlo y dice «y N más»; la tarjeta, en
    «incompleto» y «para revisar», no listaba ninguno, y del 7.º en adelante
    no salían en ninguna parte. Se arma la respuesta con las funciones de
    verdad del servidor y se pinta con la tarjeta de verdad."""

    @staticmethod
    def _del_servidor(dudosa: bool) -> dict:
        from app.services import consulta_soportes as cs

        doc = cs.Documento(
            archivo="EVO.pdf",
            origen=cs.ORIGEN_SUBIDO,
            paginas=["Evolucion medica: paciente estable, tolera via oral"],
        )
        omitidos = [
            {
                "nombre_archivo": f"ANX{k}_1.pdf",
                "motivo": "solo caben 5 documentos por consulta",
                "podia_tenerlo": True,
            }
            for k in range(1, 10)
        ]
        r = cs._resultado_base([doc], omitidos)
        r["paginas_enviadas"] = 1
        comp = cs.Comprobacion()
        if dudosa:
            comp.sin_comprobar.append(
                {"archivo": "EVO.pdf", "pagina": 1, "cita": "NO ESTA", "motivo": "x"}
            )
        cs._decidir(r, comp, dudosa, True)
        assert r["estado"] == ("para_revisar" if dudosa else "incompleto")
        return r

    @pytest.mark.parametrize("dudosa", [False, True])
    def test_la_tarjeta_nombra_todos(self, tmp_path, dudosa):
        h = _tarjeta(self._del_servidor(dudosa), tmp_path)
        assert "y 3 más, que se nombran abajo" in h
        for k in range(1, 7):
            # La frase (o el aviso) lo nombra; abajo no se repite.
            assert h.count(f"ANX{k}_1.pdf") == 1, k
        for k in range(7, 10):
            assert (
                f"No se leyó <b>ANX{k}_1.pdf</b>: solo caben 5 documentos por consulta."
                " Podía tenerlo: revíselo a ojo." in h
            ), k


class TestElAvisoCuentaLosDeLaFacturaQueSeVaALeer:
    """Hallazgo 16: con una pregunta que nombra otra factura, el aviso del PDF
    contaba los soportes de la factura del campo («hasta 5 de los 7»), y la
    pregunta iba a la otra."""

    OTRA = "¿En qué página de la factura HUS0000999999 está la descripción quirúrgica?"

    def _avisos(self, pasos: str, tmp_path: Path) -> list[str]:
        return json.loads(
            correr(
                "JSON.stringify(_avisosPdf())", tmp_path, _PAGINA + _AVISOS_DE_LAS_PASTILLAS + pasos
            )
        )

    def test_no_cuenta_los_de_la_factura_del_campo(self, tmp_path):
        avisos = self._avisos(
            "_el['f-factura'].value = 'HUS0000541440'; _subir('HC_PRUEBA.pdf');"
            f" _pegar({json.dumps(self.OTRA)});",
            tmp_path,
        )
        assert len(avisos) == 1 and "pa-aviso-pdf-pregunta" in avisos[0]
        assert "de los 7" not in avisos[0] and "HUS0000541440" not in avisos[0]
        assert "hasta 5 de los soportes de la factura HUS0000999999" in avisos[0]

    def test_si_esa_ya_se_busco_dice_cuantos_tiene(self, tmp_path):
        avisos = self._avisos(
            "PA_SOPORTES['HUS0000999999'] = {estado: 'listo', total: 2};"
            " _el['f-factura'].value = 'HUS0000541440'; _subir('HC_PRUEBA.pdf');"
            f" _pegar({json.dumps(self.OTRA)});",
            tmp_path,
        )
        assert len(avisos) == 1
        assert "hasta 5 de los 2 soportes de la factura HUS0000999999" in avisos[0]

    def test_sin_otra_factura_cuenta_los_del_campo(self, tmp_path):
        avisos = self._avisos(
            "_el['f-factura'].value = 'HUS0000541440'; _subir('HC_PRUEBA.pdf');"
            f" _pegar({json.dumps(PREGUNTA)});",
            tmp_path,
        )
        assert len(avisos) == 1
        assert "hasta 5 de los 7 soportes de la factura HUS0000541440" in avisos[0]


class TestSiLaIANoContestoNoVioNada:
    """Junto al hallazgo 17 de la revisión c: con la IA sin contestar, la
    tarjeta decía «La inteligencia artificial vio la única página leída»
    debajo de «llegó a su límite de uso por minuto». Se le mandaron, no las
    vio."""

    @pytest.mark.parametrize(
        "paginas,enviadas,frase",
        [
            (1, 1, "Se le mandó 1 página a la inteligencia artificial y no contestó."),
            (10, 4, "Se le mandaron 4 páginas a la inteligencia artificial y no contestó."),
        ],
    )
    def test_dice_que_se_le_mandaron(self, tmp_path, paginas, enviadas, frase):
        h = _tarjeta(
            {
                "estado": "sin_respuesta",
                "respuesta": "No se pudo contestar la pregunta en este momento.",
                "aviso": "Ninguna página nombra lo que preguntó. La inteligencia artificial llegó"
                " a su límite de uso por minuto.",
                "documentos": [{"archivo": "EVO.pdf", "paginas": paginas, "origen": "subido"}],
                "paginas_enviadas": enviadas,
            },
            tmp_path,
        )
        assert frase in h
        assert "La inteligencia artificial vio" not in h

    def test_si_contesto_sigue_diciendo_que_vio(self, tmp_path):
        h = _tarjeta(
            {
                "estado": "no_aparece",
                "documentos": [{"archivo": "EVO.pdf", "paginas": 1, "origen": "subido"}],
                "paginas_enviadas": 1,
            },
            tmp_path,
        )
        assert "La inteligencia artificial vio la única página leída." in h
