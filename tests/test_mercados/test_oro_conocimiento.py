"""La base de conocimiento: completa, con fuente, y con los hallazgos que la sostienen."""

from __future__ import annotations

from mercados.oro import conocimiento

MEDIDAS_CONOCIDAS = {
    "factor:dolar",
    "factor:tasa_real",
    "factor:inflacion_esperada",
    "factor:vix",
    "cot",
    "volatilidad",
    "precio_real",
    "tras_maximo",
    "refugio_panico",
    "meses",
    "estrategias",
    "estrategia:retroceso",
    "estrategia:ruptura",
    "estrategia:cruce",
    "estrategia:rsi_macd",
    "estrategia:enero_febrero",
    "riesgo:tamano",
    "riesgo:movimientos",
    "riesgo:plan",
    "regimen",
}


def test_la_base_esta_completa():
    assert conocimiento.revisar() == []
    fichas = conocimiento.fichas()
    assert len(fichas) >= 45
    assert len({f.id for f in fichas}) == len(fichas)


def test_cada_medida_citada_existe_en_el_bot():
    for f in conocimiento.fichas():
        if f.medida:
            assert f.medida in MEDIDAS_CONOCIDAS, f"{f.id}: medida «{f.medida}» desconocida"


def test_estan_los_ocho_documentos_del_pedido_con_su_advertencia():
    docs = {d["archivo"]: d for d in conocimiento.documentos()}
    assert set(docs) == {
        "ORO.docx",
        "Comercio.docx",
        "ES.docx",
        "c-mo-operar-oro.pdf",
        "Understanding-Gold-ESP.pdf",
        "Tesina-variables-relevantes-y-modelo-Tesina.pdf",
        "T658.152 P153.pdf",
        "T-UIDE-1459.pdf",
    }
    assert "Delaware" in docs["ORO.docx"]["ojo"]  # la traducción automática defectuosa
    assert "idéntico" in docs["c-mo-operar-oro.pdf"]["ojo"]  # vino dos veces


def test_las_fichas_de_los_pdf_del_paquete_traen_pagina():
    pdf_del_paquete = {
        d["archivo"] for d in conocimiento.documentos() if d["archivo"].endswith(".pdf")
    }
    for f in conocimiento.fichas():
        if any(pdf in f.documento for pdf in pdf_del_paquete):
            assert f.pagina, f"{f.id} cita un PDF del paquete sin decir la página"


def test_quedan_escritos_los_hallazgos_que_se_verificaron():
    r07 = conocimiento.por_id("R07")
    assert "72,9 %" in r07.comprobacion and "8 USD" in r07.comprobacion
    assert "45 %" in conocimiento.por_id("F07").afirmacion
    # La frase vieja de la Superfinanciera no se repite como si fuera cierta hoy.
    assert "ya no es exacta" in conocimiento.por_id("R08").comprobacion


def test_la_busqueda_encuentra_la_ficha_de_los_dos_niveles():
    ids = [
        f.id for f in conocimiento.buscar("¿por qué baja el oro si los bancos centrales compran?")
    ]
    assert "F09" in ids
    assert conocimiento.buscar("zzzz qqqq") == []


def test_la_cita_lleva_la_pagina_solo_si_es_numero():
    assert conocimiento.por_id("F01").cita.endswith("pág. 2")
    assert "pág." not in conocimiento.por_id("F02").cita  # «sección …», no un número
