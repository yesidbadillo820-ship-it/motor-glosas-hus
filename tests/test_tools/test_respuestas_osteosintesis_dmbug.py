"""No se le dice a la entidad que un insumo está en un anexo donde no está.

EL LOTE QUE LO ENSEÑÓ (17-09-2026). Once renglones del Dispensario Médico de
Bucaramanga, $4,2 millones objetados, con la orden de contestarlos todos con
una misma plantilla: «los valores facturados se encuentran soportados en el
ANEXO 09 de la Resolución 100 de 2026».

Cuatro de los once sí lo están, y al peso. Pero:

  · Cuatro son códigos FMQ —grapadora lineal, recarga, tijera de ultrasonido,
    reservorio J-VAC—. La Resolución 100 se titula «…para MATERIAL DE
    OSTEOSÍNTESIS» y su Anexo 09 trae 1.175 códigos, todos FMO. Ninguno FMQ.
  · Dos son un estudio de patología glosado porque no aparece interpretado en
    la evolución médica. Eso no se gana con un tarifario.
  · Uno llegó rotulado con el CUPS del procedimiento.

Decirle al Dispensario que la grapadora está en el Anexo 09 sería regalarle
la glosa: ellos tienen el anexo —se les envió por correo el 10 de marzo de
2026— y les basta abrirlo. Y de paso quedaría en duda la respuesta de los
cuatro que sí eran ciertos.

Estas pruebas existen para que el bot nunca escriba esa frase donde no
corresponde.
"""

from __future__ import annotations

import os

from tools.glosas_dispensario import respuestas_osteosintesis as bot

FIXTURE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "fixtures",
    "glosas_dmbug_osteosintesis_16092026.tsv",
)


def _casos():
    return [bot.clasificar(f) for f in bot.leer_export(FIXTURE)]


def _por_codigo(codigo):
    return [c for c in _casos() if c["codigo"] == codigo]


def test_el_lote_se_parte_en_cuatro_grupos_y_no_en_uno_solo():
    tipos = {}
    for c in _casos():
        tipos[c["tipo"]] = tipos.get(c["tipo"], 0) + 1
    assert tipos == {
        "TARIFA LISTADA": 4,
        "TARIFA POR VALOR": 1,
        "FUERA DEL ANEXO": 4,
        "OTRA CAUSAL": 2,
    }, tipos


def test_los_cuatro_de_osteosintesis_traen_el_precio_del_anexo():
    esperado = {
        "FMO01718": 5_339_200,
        "FMO01720": 3_183_700,
        "FMO00487": 349_000,
        "FMO01702": 36_300,
    }
    for codigo, precio in esperado.items():
        (caso,) = _por_codigo(codigo)
        assert caso["tipo"] == "TARIFA LISTADA"
        assert caso["facturado"] == precio
        assert caso["verificar"] == "", f"{codigo} no debería necesitar verificación"
        texto = bot.redactar(caso)
        assert "RESOLUCIÓN No. 100 DEL 6 DE MARZO DE 2026".upper() in texto
        assert "10 DE MARZO DE 2026" in texto
        assert "$" + f"{precio:,}".replace(",", ".") in texto


def test_un_insumo_que_no_es_osteosintesis_jamas_se_ampara_en_el_anexo_09():
    """El corazón de todo esto."""
    for codigo in ("FMQ5118", "FMQ5120", "FMQ1341", "FMQ3447"):
        (caso,) = _por_codigo(codigo)
        assert caso["tipo"] == "FUERA DEL ANEXO"
        texto = bot.redactar(caso).upper()
        assert "ANEXO No. 9".upper() not in texto, codigo
        assert "ANEXO 09" not in texto, codigo
        assert "RESOLUCIÓN No. 100".upper() not in texto, codigo
        assert "OSTEOSÍNTESIS" not in texto, codigo
        # Y lo que sí es cierto, sí va.
        assert "DECRETO 4747 DE 2007" in texto
        assert "RESOLUCIÓN 1885 DE 2024" in texto


def test_lo_que_va_sin_tarifa_queda_marcado_y_con_el_hueco_a_la_vista():
    for codigo in ("FMQ5118", "FMQ5120", "FMQ1341", "FMQ3447"):
        (caso,) = _por_codigo(codigo)
        assert caso["verificar"], codigo
        assert "Costos" in str(caso["verificar"])
        assert "[ANEXAR EL ACTO ADMINISTRATIVO" in bot.redactar(caso), (
            f"{codigo}: el hueco tiene que verse, para que nadie lo radique en blanco"
        )


def test_el_renglon_con_el_cups_del_procedimiento_se_responde_pero_marcado():
    (caso,) = _por_codigo("814712")
    assert caso["tipo"] == "TARIFA POR VALOR"
    assert caso["facturado"] == 5_369_500
    assert caso["ficha"]["codigo"] == "FMO01684"
    assert "descripción quirúrgica" in str(caso["verificar"])
    assert "CONFIRMÁ" in str(caso["verificar"])
    texto = bot.redactar(caso)
    assert "FMO01684 — SUTURAS MENISCALES" in texto
    assert "PESO POR PESO" in texto


def test_la_patologia_no_se_contesta_con_el_tarifario():
    casos = _por_codigo("898201")
    assert len(casos) == 2, "El estudio viene facturado dos veces en la misma factura"
    for caso in casos:
        assert caso["tipo"] == "OTRA CAUSAL"
        texto = bot.redactar(caso)
        assert texto.startswith("SIN RESPUESTA AUTOMÁTICA")
        assert "LEVANTAMIENTO TOTAL" not in texto, (
            "Un texto que pide levantamiento se radica. Este no se puede radicar."
        )
        assert "interpretó" in texto or "INTERPRETACIÓN" in texto


def test_cuando_el_porcentaje_no_cuadra_se_avisa_en_vez_de_deducir():
    """FMQ5118: la entidad escribe 30 % y $494.155 no es el 30 % de nada entero."""
    (caso,) = _por_codigo("FMQ5118")
    assert caso["porcentaje"] == 30
    assert caso["facturado"] is None, "No se deduce un valor facturado que no cierra"
    assert "no es el 30 %" in str(caso["verificar"])
    # Los otros tres del 30 % sí cierran, y ahí sí se dice cuánto se facturó.
    assert _por_codigo("FMQ5120")[0]["facturado"] == 2_319_200
    assert _por_codigo("FMQ1341")[0]["facturado"] == 2_808_700
    assert _por_codigo("FMQ3447")[0]["facturado"] == 804_000


def test_el_porcentaje_se_lee_como_lo_escribe_cada_auditor():
    assert bot.porcentaje_objetado("SE GLOSA EL 25 PORCIENTO DISPOSITIVO MEDICO") == 25
    assert bot.porcentaje_objetado("SE OBJETA EL 30% DE SU PRECIO FACTURADO") == 30
    assert bot.porcentaje_objetado("SE OBJETA EL 30 POR CIENTO") == 30
    assert bot.porcentaje_objetado("SIN PORCENTAJE") is None
    assert bot.porcentaje_objetado("") is None
    assert bot.porcentaje_objetado(None) is None
    # 0 % y 150 % no son porcentajes de una glosa.
    assert bot.porcentaje_objetado("EL 0 %") is None
    assert bot.porcentaje_objetado("EL 150 %") is None


def test_se_reconoce_de_que_va_la_observacion():
    assert bot.es_de_este_lote("NO SOPORTADO CON FACTURA DE COMPRA")
    assert bot.es_de_este_lote("NO SE EVIDENCIA FRA DE COMPRA Y COTIZACIÓN")
    assert bot.es_de_este_lote("CON SOBRECOSTO EN ATENCION SIN CONTRATO")
    assert bot.es_de_este_lote("AUSENCIA DE LISTA DE PRECIOS")
    assert not bot.es_de_este_lote(
        "SE OBJETA ESTUDIO DE HISTOCITOPATOLOGIA NO SOPORTADO EN HISTORIA CLINICA"
    )
    assert not bot.es_de_este_lote("")


def test_la_plata_del_lote_cuadra_con_lo_que_reporto_la_entidad():
    total = sum(int(c["valor_objetado"] or 0) for c in _casos())
    assert total == 6_225_078, total
    defendible = sum(
        int(c["valor_objetado"] or 0)
        for c in _casos()
        if c["tipo"] in ("TARIFA LISTADA", "TARIFA POR VALOR")
    )
    assert defendible == 3_569_425, defendible


def test_los_entregables_salen_con_las_columnas_que_pidio_el_area(tmp_path):
    filas = bot.a_filas(_casos())
    csv_ = tmp_path / "r.csv"
    md_ = tmp_path / "r.md"
    bot.escribir_csv(filas, str(csv_))
    bot.escribir_markdown(filas, str(md_))
    cabecera = csv_.read_text(encoding="utf-8-sig").splitlines()[0]
    for col in ("Número de Factura", "Código del Insumo Glosado", "Respuesta Generada"):
        assert col in cabecera
    texto_md = md_.read_text(encoding="utf-8")
    assert texto_md.count("\n") == len(filas) + 2
    assert "\n" not in texto_md.split("\n")[3].replace("\n", "")
    assert len(filas) == 11


def test_ninguna_fila_se_pierde_ni_se_inventa():
    """Regla 5 del proyecto: el archivo lleva el 100 % de los renglones."""
    leidas = bot.leer_export(FIXTURE)
    assert len(leidas) == 11
    assert len(bot.a_filas(_casos())) == 11
